# Viết Observable tùy chỉnh chỉ khi cần quản lý nguồn đặc biệt

## 1. Mục tiêu: chỉ tự tạo nguồn khi có trách nhiệm quản lý nguồn

Trong Angular Reactive Programming, `Observable` là một cách biểu diễn các giá trị xuất hiện theo thời gian. RxJS cung cấp sẵn nhiều hàm tạo nguồn như `of`, `from`, `fromEvent`, `timer`, `interval`, `defer`; Angular còn có `HttpClient` trả về Observable và các công cụ nối với Signals như `toObservable()`, `toSignal()`. Phần lớn luồng dữ liệu ứng dụng có thể xây dựng bằng những API này cùng các toán tử `map`, `filter`, `switchMap`, `catchError`.

Lệnh `new Observable<T>(subscriber => { ... })` là một công cụ ở mức thấp hơn: **tự xác định cách bắt đầu phát giá trị, cách báo lỗi hoặc kết thúc, và cách giải phóng tài nguyên khi ngừng theo dõi**. Công cụ này hữu ích khi phải nối với một nguồn đặc biệt mà RxJS chưa có cách bao bọc thuận tiện, ví dụ một API tạo đối tượng quan sát riêng và yêu cầu gọi `disconnect()` để giải phóng.

Vì vậy, tiêu chí không phải “luồng có phức tạp không?” mà là: **luồng có cần tự sở hữu vòng đời của nguồn bên ngoài hay không?** Nếu chỉ muốn biến đổi, lọc, kết hợp hoặc điều phối một Observable đã tồn tại, hãy ưu tiên các toán tử RxJS.

Sau bài học, bạn sẽ có thể:

1. Nhận ra khi nào nên dùng API RxJS có sẵn và khi nào cần viết Observable tùy chỉnh.
2. Giải thích vai trò của `subscribe`, `next`, `error`, `complete` và hàm dọn dẹp (*teardown*).
3. Viết một adapter `ResizeObserver` có đầy đủ việc khởi tạo, phát giá trị, xử lý lỗi và `disconnect()`.
4. Dùng adapter trong component Angular, dọn subscription khi component bị hủy và phân biệt yêu cầu hủy với hoàn tất.
5. Kiểm thử việc tạo nguồn khi đăng ký, phát đúng dữ liệu và giải phóng tài nguyên, kể cả khi callback đến muộn.

## 2. Tình huống nào thực sự cần `new Observable()`?

Hãy bắt đầu bằng câu hỏi: **“Tôi đã có một Observable chưa?”** Nếu câu trả lời là có, phần lớn trường hợp nên tiếp tục bằng `pipe()`.

| Đầu vào hoặc nhu cầu | Cách tiếp cận nên thử trước | Vì sao chưa cần Observable tùy chỉnh? |
| --- | --- | --- |
| Một hoặc nhiều giá trị có sẵn | `of(value)`, `from(iterable)` | RxJS đã biết cách phát các giá trị này. |
| Promise hoặc nguồn có thể chuyển đổi | `from(promise)`, thường kết hợp `defer()` nếu cần khởi tạo lúc đăng ký | Không phải tự xử lý `next/error/complete` cho Promise. |
| Sự kiện DOM | `fromEvent(element, 'click')` | Thêm và gỡ event listener đã được bao bọc sẵn. |
| Callback có cặp đăng ký/hủy đăng ký | `fromEventPattern(addHandler, removeHandler)` | Phần dọn handler đã có cơ chế chuyên dụng. |
| HTTP qua Angular | `HttpClient.get/post/...` | API trả về Observable có cơ chế hủy đăng ký. |
| Định kỳ hoặc chờ thời gian | `timer`, `interval` | RxJS tự quản lý bộ hẹn giờ theo subscription. |
| Tìm kiếm khi từ khóa thay đổi | `switchMap` trên luồng từ khóa | Đây là bài toán phối hợp các Observable, không phải tạo nguồn mới. |
| Dữ liệu từ Angular Signal | `toObservable(signal)` | Angular đã cung cấp cầu nối từ Signal. |
| Nguồn ngoài cần **khởi tạo một tài nguyên riêng**, nhận callback và **đóng tài nguyên đúng vòng đời** | Cân nhắc `new Observable()` | Cần định nghĩa rõ các bước thiết lập, phát, lỗi và teardown. |

Ví dụ, một ứng dụng có yêu cầu “nhân đôi mọi số từ luồng hiện có” không cần tự tạo nguồn:

```ts
import { map, Observable } from 'rxjs';

function doubleValues(source$: Observable<number>): Observable<number> {
  return source$.pipe(map(value => value * 2));
}
```

Cách làm sau tạo thêm một lớp đăng ký nhưng không giải quyết nhu cầu quản lý nguồn mới:

```ts
// KHÔNG KHUYẾN KHÍCH: đăng ký lồng nhau và không trả về teardown.
function doubleValuesBad(source$: Observable<number>) {
  return new Observable<number>(subscriber => {
    source$.subscribe(value => subscriber.next(value * 2));
  });
}
```

Ở `doubleValuesBad`, hủy đăng ký ở Observable ngoài **không tự động hủy** subscription bên trong, vì hàm khởi tạo không trả về nó hoặc một hàm dọn dẹp. Viết lại bằng `pipe(map(...))` vừa đúng ý định vừa giữ nguyên việc chuyển lỗi, hoàn thành và hủy đăng ký của chuỗi.

Ngay cả khi bổ sung `return source$.subscribe(...)` vào ví dụ trên, lớp `new Observable()` vẫn dư thừa vì `map()` đã giải quyết bài toán. Đừng bao bọc lại `HttpClient.get()` chỉ để “biến nó thành Observable”: nó vốn đã là Observable.

## 3. Hợp đồng của một Observable tùy chỉnh

Xem mẫu tối giản:

```ts
import { Observable } from 'rxjs';

const source$ = new Observable<number>(subscriber => {
  console.log('Bắt đầu nguồn');
  subscriber.next(1);
  subscriber.next(2);

  return () => {
    console.log('Dọn nguồn');
  };
});

// Chưa có "Bắt đầu nguồn": mới khai báo, chưa đăng ký.
const subscription = source$.subscribe({
  next: value => console.log('Giá trị:', value),
  error: error => console.error('Lỗi:', error),
  complete: () => console.log('Đã hoàn thành'),
});

subscription.unsubscribe();
```

Trong ví dụ này:

- Hàm truyền cho `new Observable(...)` được thực thi khi có người `subscribe()`. Đây là **producer**: phần tạo ra dữ liệu hoặc kết nối với nguồn bên ngoài.
- `subscriber.next(value)` gửi một giá trị đến người đăng ký; có thể gọi nhiều lần.
- `subscriber.error(error)` báo lỗi kết thúc luồng. Sau lỗi, không có thêm `next` hay `complete` hợp lệ từ subscription đó.
- `subscriber.complete()` kết thúc luồng thành công. Không được gọi tiếp `next` sau khi hoàn thành.
- Hàm `return () => { ... }` là **teardown**. RxJS gọi nó khi subscription ngừng hoạt động do `unsubscribe()`, `complete()` hoặc `error()`. Nếu producer tạo event listener, timer, đối tượng quan sát hoặc kết nối, teardown phải giải phóng chúng.

Ví dụ không tự gọi `complete()`, vì nó mô phỏng một nguồn có thể tiếp tục phát. Do đó `subscription.unsubscribe()` là thao tác kết thúc việc theo dõi ở phía subscriber và kích hoạt teardown. **Hủy đăng ký không phát một thông báo `complete` cho người quan sát.** Đây là hai khái niệm khác nhau.

### Một subscription là một hợp đồng vòng đời

```mermaid
flowchart TD
    A["Tạo đối tượng Observable"] --> B["subscribe()"]
    B --> C["Khởi tạo nguồn bên ngoài"]
    C --> D["next(value) 0..n lần"]
    D --> E{"Điều gì xảy ra?"}
    E -->|"Nguồn hoàn thành"| F["complete()"]
    E -->|"Nguồn gặp lỗi"| G["error(err)"]
    E -->|"Người dùng ngừng theo dõi"| H["unsubscribe()"]
    F --> I["Teardown"]
    G --> I
    H --> I
```

Với nguồn hữu hạn như một HTTP request, luồng thường `complete` sau kết quả. Với nguồn vô hạn như kích thước phần tử thay đổi, nguồn có thể không tự hoàn thành cho đến khi subscriber không còn cần dữ liệu nữa. Vì vậy **teardown không phải phần tùy chọn** khi tự tạo Observable sở hữu tài nguyên.

### Cold và hot: đừng nhầm với đồng bộ và bất đồng bộ

Mỗi lần gọi `subscribe()` lên Observable được tạo trực tiếp bằng `new Observable()` ở trên, hàm producer thường chạy lại: nguồn là **cold** theo nghĩa khởi tạo công việc cho mỗi subscriber. Nếu có hai subscriber, chúng có thể tạo ra hai tài nguyên độc lập.

Sự kiện người dùng hoặc callback từ thiết bị lại là các hiện tượng xảy ra ngoài ứng dụng theo thời gian; chúng không nhất thiết được tạo lại cho mỗi subscriber. Một adapter có thể gắn **mỗi subscriber với cùng nguồn sự kiện ngoài**, đồng thời vẫn tạo một listener hoặc một đối tượng quan sát mới trên mỗi subscription.

**Cold/hot trả lời câu hỏi công việc có được khởi tạo/chia sẻ giữa các subscriber không.** **Đồng bộ/bất đồng bộ trả lời câu hỏi giá trị phát ra khi nào.** Hai cặp khái niệm này không thể hoán đổi cho nhau: Observable có thể phát đồng bộ ngay trong `subscribe()` hoặc phát bất đồng bộ qua callback sau đó.

## 4. Nguồn đặc biệt: theo dõi kích thước phần tử bằng `ResizeObserver`

Giả sử một component Angular cần biết chiều rộng và chiều cao thật của một khung nội dung. Thay đổi kích thước có thể đến từ layout, CSS, thay đổi nội dung hoặc kích thước cửa sổ. Chỉ lắng nghe `window.resize` là chưa đủ.

API trình duyệt `ResizeObserver` cho phép:

1. Tạo một đối tượng `new ResizeObserver(callback)`.
2. Gọi `observe(element)` để theo dõi phần tử.
3. Nhận các `ResizeObserverEntry` qua callback khi kích thước thay đổi.
4. Gọi `disconnect()` khi không cần theo dõi nữa.

Nguồn này có **đối tượng quan sát riêng và vòng đời rõ ràng**. Đây là ví dụ thích hợp để viết Observable tùy chỉnh: adapter biến việc cấp phát và đóng tài nguyên thành hợp đồng subscription.

### Xác định hợp đồng trước khi triển khai

| Khía cạnh | Quyết định |
| --- | --- |
| Đầu vào | Một `Element` DOM cần quan sát. |
| Dữ liệu phát ra | `{ width, height }` lấy từ `contentRect` của đúng phần tử. |
| Thời điểm tạo nguồn | Khi có người `subscribe()`. |
| Số lượng giá trị | Nhiều lần, mỗi khi callback báo thay đổi phù hợp. |
| Thành công/kết thúc | Không tự `complete()` trong khi đang quan sát; ngừng theo dõi khi unsubscribe. |
| Lỗi | Báo lỗi khi không tạo/không thể bắt đầu quan sát. |
| Teardown | Gọi `disconnect()` để không giữ tham chiếu và không tiếp tục quan sát. |
| Kiểm thử | Có thể thay hàm tạo observer thật bằng một factory giả lập. |

### Mã adapter hoàn chỉnh

Tạo một tệp TypeScript trong ứng dụng, ví dụ `observe-element-size.ts`:

```ts
import { Observable } from 'rxjs';

export interface ElementSize {
  readonly width: number;
  readonly height: number;
}

// Adapter chỉ cần hai thao tác để quản lý vòng đời.
type ResizeObserverHandle =
  Pick<ResizeObserver, 'observe' | 'disconnect'>;

export type ResizeObserverFactory = (
  callback: ResizeObserverCallback,
) => ResizeObserverHandle;

export function observeElementSize$(
  element: Element,
  createObserver: ResizeObserverFactory =
    callback => new ResizeObserver(callback),
): Observable<ElementSize> {
  return new Observable<ElementSize>(subscriber => {
    let observer: ResizeObserverHandle | undefined;

    try {
      observer = createObserver(entries => {
        if (subscriber.closed) {
          return;
        }

        for (const entry of entries) {
          if (entry.target !== element) {
            continue;
          }

          subscriber.next({
            width: entry.contentRect.width,
            height: entry.contentRect.height,
          });
        }
      });

      observer.observe(element);
    } catch (error) {
      // Nếu quan sát chưa bắt đầu được, đóng tài nguyên đã tạo.
      observer?.disconnect();
      subscriber.error(error);
      return;
    }

    // RxJS chạy teardown khi unsubscribe/error/complete.
    return () => {
      observer?.disconnect();
    };
  });
}
```

Ở mức ý nghĩa, producer thực hiện ba bước:

1. **Acquire:** khi có subscription, tạo `ResizeObserver` và đăng ký quan sát `element`.
2. **Adapt:** mỗi callback có entry phù hợp được biến thành `subscriber.next({ width, height })`.
3. **Release:** khi subscription kết thúc, ngắt quan sát bằng `disconnect()`.

Kiểu `ResizeObserverFactory` cho phép thay đối tượng trình duyệt thật bằng một đối tượng giả trong kiểm thử. Trong ứng dụng thông thường, không cần truyền factory; tham số mặc định sẽ tạo `ResizeObserver` thật.

Điều kiện `subscriber.closed` là lớp bảo vệ rõ nghĩa khi callback đến muộn. RxJS cũng chặn các lệnh `next()` sau khi subscription đóng, nhưng kiểm tra này giúp tránh tính toán hoặc xử lý callback không cần thiết. Điều kiện `entry.target === element` bảo đảm adapter không phát dữ liệu của một đối tượng khác nếu callback nhận nhiều entry.

Khối `try/catch` làm rõ việc không tạo được observer hoặc `observe()` gặp lỗi sẽ được chuyển thành kênh `error`. Nếu `observe()` đã tạo một phần tài nguyên rồi ném lỗi, nhánh `catch` vẫn cố `disconnect()`. Trong trường hợp nguồn không thể hoạt động (chẳng hạn môi trường không có `ResizeObserver`), subscriber có thể nhận lỗi và quyết định hiển thị thông báo hoặc xử lý phương án thay thế.

**Không có `subscriber.complete()` là có chủ đích**: việc theo dõi kích thước không có mốc hoàn tất tự nhiên. Đừng gọi `complete()` sau lần phát đầu nếu yêu cầu nghiệp vụ là tiếp tục theo dõi các thay đổi.

## 5. Dùng Observable tùy chỉnh trong Angular và quản lý vòng đời

Giả sử component hiển thị kích thước của chính khung `section`. Kỹ thuật phù hợp là khởi tạo subscription khi phần tử đã có trong view, cập nhật Signal để template đọc và tự động hủy khi component bị phá hủy.

Ví dụ sau dùng `takeUntilDestroyed()` với `DestroyRef`. Ứng dụng sử dụng Angular có cú pháp `@if`; `observeElementSize$` và `ElementSize` được import từ adapter ở phần trước:

```ts
import { isPlatformBrowser } from '@angular/common';
import {
  AfterViewInit,
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  inject,
  PLATFORM_ID,
  signal,
  ViewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { distinctUntilChanged } from 'rxjs';
import {
  ElementSize,
  observeElementSize$,
} from './observe-element-size';

@Component({
  selector: 'app-observed-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section #panel class="panel">
      <h2>Khung nội dung</h2>

      @if (error(); as message) {
        <p role="alert">{{ message }}</p>
      } @else {
        @if (size(); as measured) {
          <p>
            Rộng {{ measured.width }} px,
            cao {{ measured.height }} px
          </p>
        } @else {
          <p role="status">Đang đo kích thước...</p>
        }
      }
    </section>
  `,
})
export class ObservedPanelComponent implements AfterViewInit {
  @ViewChild('panel', { static: true })
  panel!: ElementRef<HTMLElement>;

  private readonly destroyRef = inject(DestroyRef);
  private readonly platformId = inject(PLATFORM_ID);

  readonly size = signal<ElementSize | null>(null);
  readonly error = signal<string | null>(null);

  ngAfterViewInit(): void {
    // Tránh truy cập API chỉ có trong trình duyệt khi SSR.
    if (!isPlatformBrowser(this.platformId)) {
      return;
    }

    observeElementSize$(this.panel.nativeElement).pipe(
      distinctUntilChanged(
        (a, b) => a.width === b.width && a.height === b.height,
      ),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe({
      next: value => this.size.set(value),
      error: () => this.error.set('Không thể theo dõi kích thước.'),
    });
  }
}
```

Luồng lúc chạy:

```mermaid
flowchart LR
    D["DOM element"] --> O["ResizeObserver"]
    O --> A["observeElementSize$"]
    A --> DI["distinctUntilChanged"]
    DI --> S["size Signal"]
    S --> V["Angular template"]
    X["DestroyRef: component bị hủy"] --> U["Hủy subscription"]
    U --> C["disconnect()"]
    C --> O
```

- `ngAfterViewInit()` phù hợp để lấy `ElementRef` cho phần tử trong view. Cần cân nhắc vòng đời khác nếu phần tử nằm trong nhánh điều kiện có thể xuất hiện/biến mất.
- `isPlatformBrowser()` tránh khởi tạo API trình duyệt trong quá trình render phía máy chủ (SSR).
- `distinctUntilChanged()` bỏ các lần phát có cùng kích thước như giá trị trước đó, giúp tránh cập nhật Signal khi không cần thiết.
- `takeUntilDestroyed(this.destroyRef)` nối vòng đời subscription với component. Vì lời gọi nằm trong `ngAfterViewInit()`, truyền `DestroyRef` một cách tường minh là lựa chọn rõ ràng.
- `subscribe({ next, error })` tại đây là biên có chủ đích: nhận dữ liệu từ API quan sát bên ngoài và cập nhật trạng thái giao diện. Với Observable đã sẵn dùng trực tiếp trong template, `async` pipe là lựa chọn khác giúp Angular tự quản lý subscription.

Không cần một Signal `isObserving` cập nhật thủ công nếu giao diện không sử dụng. Đừng thêm biến trạng thái chỉ để theo dõi điều mà vòng đời component và Observable đã quản lý.

### Không tự giải quyết vấn đề bằng một lần `subscribe()` trôi nổi

Nếu viết:

```ts
// Thiếu chính sách hủy: có thể tiếp tục quan sát sau khi component đã hủy.
observeElementSize$(element).subscribe(size => console.log(size));
```

thì việc bỏ tham chiếu component không đồng nghĩa nguồn đã dừng. Đối tượng quan sát có thể còn giữ callback và DOM element. Sự kiện cuối cùng cần đưa vào thiết kế **không chỉ là “nhận dữ liệu” mà còn là “không ai cần dữ liệu này nữa”**.

Trong Angular, có thể giải quyết bằng `async` pipe, `toSignal()` trong injection context hợp lệ hoặc `takeUntilDestroyed()`. Chọn một biên tiêu thụ rõ ràng; không cần lồng nhiều subscription chỉ để đổi loại dữ liệu.

## 6. Mỗi người đăng ký có một nguồn hay cùng dùng một nguồn?

Với adapter phía trên, **mỗi lần subscribe tạo một `ResizeObserver` mới**:

```ts
const size$ = observeElementSize$(element);

const first = size$.subscribe(size => console.log('A:', size));
const second = size$.subscribe(size => console.log('B:', size));

// Có hai ResizeObserver độc lập.
first.unsubscribe();
second.unsubscribe();
```

Đây là hành vi rõ ràng và an toàn nếu mỗi consumer sở hữu vòng đời riêng. Nhưng đôi khi cả nhiều vùng giao diện đều cần kích thước của **cùng một phần tử trong cùng một phạm vi tồn tại** và không muốn tạo hai observer. Khi đó có thể chia sẻ subscription:

```ts
import { shareReplay } from 'rxjs';

const sharedSize$ = observeElementSize$(element).pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

`shareReplay({ bufferSize: 1, refCount: true })` giúp các subscriber đồng thời chia sẻ một subscription bên dưới và người đăng ký mới có thể nhận kích thước gần nhất đã được phát. Khi subscriber cuối cùng rời đi, `refCount: true` cho phép hủy subscription xuống nguồn, từ đó chạy `disconnect()`.

Tuy vậy, **không bật chia sẻ theo thói quen**:

- Nếu từng subscriber cần quan sát tài nguyên khác nhau thì không được chia sẻ chúng thành một.
- Nếu dùng cache trong một service sống lâu, phải xác định rõ vòng đời của phần tử và ai sở hữu service. Cache một Observable gắn với DOM element đã hủy có thể giữ dữ liệu hoặc tham chiếu cũ.
- Nếu chỉ có một consumer, chia sẻ không đem lại ích lợi đáng kể.

Việc lựa chọn cold/share nằm ở **hợp đồng tài nguyên**: một người đăng ký cần một nguồn riêng, hay nhiều người đăng ký cùng dùng một nguồn được quản lý tập trung?

## 7. Kênh lỗi, kết thúc và hủy: ba trường hợp khác nhau

| Tình huống | Ý nghĩa | Có gọi teardown? | Có gọi callback `complete`? |
| --- | --- | --- | --- |
| Producer gọi `subscriber.complete()` | Nguồn hoàn thành thành công | Có | Có |
| Producer gọi `subscriber.error(err)` | Nguồn kết thúc do lỗi | Có | Không |
| Consumer gọi `subscription.unsubscribe()` | Consumer không muốn theo dõi nữa | Có | Không |

Teardown nên **an toàn và không phụ thuộc** vào việc nguồn dừng vì lý do nào. Với adapter `ResizeObserver`, `disconnect()` là thao tác thích hợp để gọi khi hủy; không nên gửi một `next()` giả để báo rằng đã hủy.

### Lỗi xảy ra ngoài hàm tạo nguồn

Một API bên ngoài có thể báo lỗi bất đồng bộ qua callback, ví dụ SDK gửi `onError`. Nếu tự viết adapter, khi đó cần gọi `subscriber.error(err)` rồi để RxJS kích hoạt teardown. `try/catch` bao quanh thao tác `observe()` **chỉ** xử lý các lỗi đồng bộ phát sinh trong lúc tạo nguồn; nó không tự bắt mọi lỗi trong những callback bất đồng bộ về sau.

Tương tự, nếu subscriber gọi `unsubscribe()`, adapter không thể bảo đảm tác vụ đã khởi động trên máy chủ bị hoàn tác. Nó chỉ bảo đảm **phần tài nguyên mà adapter thực sự sở hữu** được giải phóng theo hợp đồng. Ví dụ `switchMap` với `HttpClient` có thể hủy đăng ký yêu cầu cũ ở phía client, nhưng không suy ra máy chủ chắc chắn chưa xử lý yêu cầu đó.

### Thời điểm nào cần `complete()`?

Ví dụ đối với một SDK chỉ phát đúng một kết quả:

```ts
// Ví dụ cấu trúc: khi API chỉ có một kết quả cuối.
const oneResult$ = new Observable<number>(subscriber => {
  subscriber.next(42);
  subscriber.complete();
  return () => {
    // Dọn phần tài nguyên nếu có.
  };
});
```

Nguồn này là hữu hạn, khác với `ResizeObserver` phát theo các lần thay đổi kích thước. Nếu đầu vào vốn là Promise, giá trị tĩnh hay HTTP đã có Observable, vẫn nên dùng `from()`, `of()` hoặc `HttpClient` thay vì viết wrapper như trên.

## 8. Dùng đúng toán tử trước khi cân nhắc tự viết nguồn

### 8.1. API add/remove handler có thể dùng `fromEventPattern`

Giả sử một SDK cho phép đăng ký callback và trả về mã đăng ký:

```ts
import { fromEventPattern } from 'rxjs';

// Giả định SDK có subscribe(handler) -> token
// và unsubscribe(token). "Update" là kiểu dữ liệu sự kiện.
const updates$ = fromEventPattern<Update>(
  handler => sdk.subscribe(handler),
  (_handler, token) => sdk.unsubscribe(token),
);
```

`fromEventPattern` đã biết cách gọi hàm thêm handler khi đăng ký và hàm gỡ handler khi hủy, kể cả trường hợp SDK trả về token. Không cần viết `new Observable()` chỉ để gọi cặp `subscribe/unsubscribe` này. Nếu SDK bắt buộc khởi tạo đối tượng kết nối phức tạp, có trạng thái riêng và chính sách đóng đặc thù, adapter tùy chỉnh mới có thể cần thiết.

### 8.2. Tạo Promise lúc đăng ký bằng `defer`

```ts
import { defer, from } from 'rxjs';

function loadProfile(): Promise<Profile> {
  return fetch('/api/profile').then(response => {
    if (!response.ok) {
      throw new Error('Không tải được hồ sơ');
    }
    return response.json() as Promise<Profile>;
  });
}

const profile$ = defer(() => from(loadProfile()));
```

`defer()` khiến việc gọi `loadProfile()` chỉ diễn ra khi có subscription. Nếu bạn viết `from(loadProfile())` ngay lúc khai báo, Promise đã được tạo và công việc bên trong có thể bắt đầu trước khi có subscriber.

Nhưng **`unsubscribe()` khỏi một Promise không tự hủy việc `fetch()` đã bắt đầu**. Nếu cần hủy yêu cầu mạng, nên dùng API có cơ chế hủy thích hợp như `HttpClient`, `fromFetch` hoặc một luồng được thiết kế với `AbortController`. Chỉ tự viết Observable khi thực sự cần quản lý vòng đời đặc biệt mà những API có sẵn không giải quyết được.

### 8.3. Khi dữ liệu đã là Observable, xử lý bằng toán tử

Giả sử người dùng gõ từ khóa tìm kiếm:

```ts
const results$ = query$.pipe(
  distinctUntilChanged(),
  switchMap(query =>
    http.get<Product[]>('/api/products', {
      params: { q: query },
    }),
  ),
);
```

`switchMap` ở đây bảo đảm kết quả từ Observable bên trong trước đó không tiếp tục được phát tới subscriber hiện tại sau khi có truy vấn mới. Đây là điều phối **các nguồn Observable có sẵn**; không cần viết một Observable tùy chỉnh cho mỗi lần tìm kiếm.

Khi áp dụng vào giao diện thực tế, cần bổ sung trạng thái `loading/success/error` và quyết định khoảng chờ nhập liệu. Ví dụ này chỉ làm rõ việc lựa chọn công cụ; `Product`, `query$` và `http` là các giá trị được cung cấp từ ứng dụng.

## 9. Kiểm thử adapter theo vòng đời nguồn

Một adapter tự viết có thể phát đúng dữ liệu trong tình huống thông thường nhưng vẫn rò tài nguyên nếu quên teardown. Vì vậy phải kiểm tra **thời điểm tạo nguồn, dữ liệu phát, lỗi và giải phóng**, không chỉ kiểm tra phần hiển thị Angular.

Thiết kế `ResizeObserverFactory` ở phần 4 giúp thay API trình duyệt bằng đối tượng giả ngay trong kiểm thử:

```ts
// Ví dụ dùng cú pháp expect của Jasmine hoặc Jest,
// trong môi trường kiểm thử có DOM.
import {
  ElementSize,
  observeElementSize$,
  ResizeObserverFactory,
} from './observe-element-size';

describe('observeElementSize$', () => {
  it('chỉ tạo observer khi subscribe và disconnect khi unsubscribe', () => {
    const element = document.createElement('div');
    let emit!: ResizeObserverCallback;
    let observeCount = 0;
    let disconnectCount = 0;

    const fakeFactory: ResizeObserverFactory = callback => {
      emit = callback;

      return {
        observe: target => {
          expect(target).toBe(element);
          observeCount += 1;
        },
        disconnect: () => {
          disconnectCount += 1;
        },
      };
    };

    const sizes: ElementSize[] = [];
    const source$ = observeElementSize$(element, fakeFactory);

    // Chỉ khai báo Observable chưa tạo observer.
    expect(observeCount).toBe(0);

    const subscription = source$.subscribe(value => sizes.push(value));
    expect(observeCount).toBe(1);

    emit(
      [{
        target: element,
        contentRect: { width: 320, height: 180 },
      } as ResizeObserverEntry],
      {} as ResizeObserver,
    );
    expect(sizes).toEqual([{ width: 320, height: 180 }]);

    subscription.unsubscribe();
    expect(disconnectCount).toBe(1);

    // Callback "đến muộn" sau khi đã hủy không thay đổi kết quả.
    emit(
      [{
        target: element,
        contentRect: { width: 500, height: 200 },
      } as ResizeObserverEntry],
      {} as ResizeObserver,
    );
    expect(sizes).toEqual([{ width: 320, height: 180 }]);
  });
});
```

Bài kiểm thử này không cần API `ResizeObserver` thực. Chúng ta tự gọi callback đã giữ trong fake factory để kiểm soát dữ liệu đến ở thời điểm nào. Việc truyền `{} as ResizeObserver` và ép kiểu entry trong test là để tạo fixture tối giản; trong ứng dụng thật, trình duyệt cung cấp các đối tượng đầy đủ.

Các trường hợp nên bổ sung khi phát triển adapter dùng thật:

| Ca kiểm thử | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Không có subscription | Chỉ gọi `observeElementSize$()` | Chưa tạo observer hay gọi `observe()`. |
| Hai subscription độc lập | Hai người đăng ký cùng Observable chưa được chia sẻ | Mỗi subscription có một observer riêng. |
| Entry không đúng target | Callback chứa entry của phần tử khác | Không phát kích thước không liên quan. |
| Nhiều thay đổi | Callback phát nhiều kích thước hợp lệ | Nhận các giá trị theo thứ tự callback. |
| Bắt đầu quan sát thất bại | Factory hoặc `observe()` ném lỗi | Gửi `error` và dọn observer đã tạo được. |
| Hủy đăng ký | Gọi `unsubscribe()` | `disconnect()` được gọi; không nhận thêm giá trị. |
| Component bị hủy | `takeUntilDestroyed()` phát tín hiệu kết thúc | Subscription đóng và observer bị `disconnect()`. |
| Dùng `shareReplay` có `refCount` | Hai subscriber; lần lượt hủy từng người | Nguồn bên dưới chỉ bị ngắt khi subscriber cuối cùng rời đi. |

Đối với luồng thời gian như tìm kiếm HTTP, dùng HTTP test backend hoặc `TestScheduler` của RxJS để kiểm thử thứ tự phát, hủy và phản hồi đến trễ. Nhưng bản thân adapter quan sát kích thước có thể kiểm thử hoàn toàn bằng callback giả, không cần hẹn giờ.

## 10. Bài tập thực hành

**Bối cảnh:** Bạn phát triển một dashboard Angular có thẻ biểu đồ cần chuyển từ bố cục hai cột sang một cột khi chiều rộng vùng chứa nhỏ hơn 600 px. Dữ liệu chiều rộng phải lấy từ `ResizeObserver` của chính thẻ biểu đồ; thay đổi kích thước vùng chứa có thể không tạo sự kiện `window.resize`.

**Yêu cầu:**

1. Dùng `observeElementSize$()` trong bài để phát chiều rộng và chiều cao của vùng chứa; không đặt `new ResizeObserver()` trực tiếp trong nhiều component.
2. Trong component, dùng Signal hoặc Observable để suy ra `isCompact = width < 600`. Không duy trì thủ công nhiều cờ cùng thể hiện một điều kiện.
3. Đảm bảo khi component bị hủy, tài nguyên quan sát được giải phóng bằng `takeUntilDestroyed()`, `async` pipe hoặc cơ chế vòng đời thích hợp.
4. Viết test giả lập lần lượt các kích thước `800 × 400`, `550 × 400`, `620 × 400`, sau đó xác nhận chế độ bố cục thay đổi theo `false → true → false`.
5. Gọi `unsubscribe()` rồi giả lập callback tiếp theo; bảo đảm không cập nhật Signal hoặc state đã không còn consumer.
6. Giải thích lý do bạn dùng `new Observable()` tại **ranh giới `ResizeObserver`**, nhưng dùng `map()` hoặc `computed()` cho `isCompact`.

**Gợi ý:** nếu đã có `size = signal<ElementSize | null>(null)`, tạo `isCompact = computed(() => (size()?.width ?? Infinity) < 600)`. Giá trị `Infinity` ở đây chỉ thể hiện lựa chọn giao diện “chưa đo thì chưa thu gọn”; ứng dụng thật có thể chọn một trạng thái “chưa biết” riêng nếu việc đo kích thước quyết định hành vi quan trọng.

**Tự đối chiếu:** Khi người dùng rời khỏi dashboard, hỏi xem đoạn code nào chắc chắn gọi `disconnect()`. Khi có 3 nơi cùng đọc kích thước của một phần tử, hỏi liệu có cần 3 observer hay một Observable chia sẻ với `refCount`. Khi chỉ muốn chuyển `width` thành `isCompact`, hỏi liệu có lý do nào để khởi tạo thêm Observable hay tài nguyên mới không.

## 11. Quy tắc ra quyết định

Trước khi dùng `new Observable()`, hãy đi lần lượt qua năm câu hỏi:

1. **Đã có nguồn Observable hay chưa?** Nếu có, thử `pipe()` và các toán tử trước.
2. **RxJS hoặc Angular đã có công cụ tạo nguồn tương ứng chưa?** Xem xét `fromEvent`, `fromEventPattern`, `from`, `defer`, `HttpClient`, `toObservable` và các API khác.
3. **Có một tài nguyên bên ngoài phải tự mở và tự đóng theo subscription không?** Ví dụ một đối tượng quan sát, kết nối hoặc API đặc thù có cặp thao tác khởi tạo/giải phóng.
4. **Hợp đồng phát và dừng đã rõ chưa?** Cần biết khi nào `next`, `error`, `complete`; có thể hủy gì; callback đến muộn phải xử lý ra sao.
5. **Có kiểm thử được teardown không?** Phải chứng minh được việc bỏ đăng ký thực sự giải phóng tài nguyên mà adapter sở hữu.

Chỉ khi nguồn có yêu cầu quản lý đặc biệt và các công cụ sẵn có không diễn đạt rõ vòng đời đó, Observable tùy chỉnh mới đem lại giá trị. Phần lớn logic Angular còn lại nên sử dụng **Signals để giữ và suy ra trạng thái đồng bộ, RxJS để kết hợp các luồng và xử lý bất đồng bộ, NgRx khi cần quy trình cập nhật trạng thái dùng chung có thể truy vết**. Observable tùy chỉnh là lớp kết nối nguồn ngoài vào mô hình phản ứng, không phải cách mặc định để viết mọi phép biến đổi dữ liệu.
