# Quản lý callback, listener và timer nằm ngoài Observable

Trong Angular, `AsyncPipe`, `toSignal` và `takeUntilDestroyed` giúp quản lý nhiều subscription RxJS rất thuận tiện. Nhưng một ứng dụng còn có các tài nguyên **không được tạo từ Observable**: callback của SDK, `addEventListener` thủ công, `setTimeout`, `setInterval`, `ResizeObserver`, WebSocket, kết nối hoặc tiến trình bất đồng bộ tự viết.

**Hủy subscription không tự động dọn mọi tài nguyên mà một component đã từng tạo.** Điều quan trọng là biết **ai sở hữu tài nguyên**, **nó được tạo lúc nào** và **hàm dọn dẹp nào chắc chắn chạy khi phạm vi sở hữu kết thúc**. Nếu tài nguyên được đưa vào Observable với *teardown* đúng cách, unsubscribe có thể dọn tài nguyên đó. Nếu nó nằm ngoài pipeline, phải nối nó với vòng đời Angular hoặc một cơ chế hủy có chủ đích.

Bài học thuộc chương **Vòng đời đăng ký** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy công việc lỗi thời và kiểm thử các chuyển trạng thái. Phạm vi của bài này tập trung vào **callback, listener và timer nằm ngoài Observable** — nơi dễ xuất hiện rò rỉ tài nguyên và cập nhật giao diện sau khi component đã bị hủy.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt vòng đời **subscription** với vòng đời **tài nguyên bên ngoài** như DOM listener, timer, observer và SDK callback.
- Chọn cách dọn phù hợp: `DestroyRef.onDestroy`, `ngOnDestroy`, teardown trong `new Observable`, `fromEvent`, `fromEventPattern` hoặc `effect(onCleanup)`.
- Chuyển một API callback thành Observable có hàm đăng ký/hủy **đối xứng**, để unsubscribe thực sự giải phóng tài nguyên.
- Hiểu vì sao `takeUntilDestroyed` đặt **sau** higher-order operator thường cần thiết để hủy cả inner subscription.
- Phòng tránh đăng ký lặp, callback giữ tham chiếu component, timer treo và truy cập API trình duyệt khi render trên server.
- Viết kiểm thử xác minh listener được tháo, timer dừng và callback không tiếp tục sửa state sau khi component bị destroy.

## 1. Ranh giới vòng đời: thứ nào được Angular hoặc RxJS quản lý?

Xem ba đoạn mã tưởng như tương tự:

~~~ts
// A. RxJS subscription được nối với vòng đời Angular.
fromEvent(button, 'click').pipe(
  takeUntilDestroyed(destroyRef),
).subscribe(() => handleClick());

// B. DOM listener được tạo thủ công.
button.addEventListener('click', handleClick);

// C. Timer được tạo thủ công.
const id = setInterval(refreshClock, 1000);
~~~

Ở A, `fromEvent` biết cách tháo DOM listener khi subscription kết thúc; `takeUntilDestroyed` cung cấp tín hiệu kết thúc subscription theo `DestroyRef`. Như vậy, **vòng đời listener đã được nối vào vòng đời subscription**.

Ở B và C, không có Subscription nào sở hữu listener hoặc timer. Thêm `takeUntilDestroyed` ở một luồng RxJS **không liên quan** sẽ không tháo listener B hoặc dừng timer C. Phải gọi `removeEventListener` và `clearInterval`, hoặc chuyển chúng thành nguồn có teardown đúng.

| Tài nguyên | Tạo bằng | Dọn bằng | Ai chịu trách nhiệm? |
| --- | --- | --- | --- |
| Observable từ `fromEvent` | `fromEvent(target, type)` + subscribe | Unsubscribe (nếu `fromEvent` là nguồn còn sống) | Chủ sở hữu subscription |
| DOM listener thủ công | `addEventListener` | `removeEventListener` với đúng callback/options liên quan | Mã đã đăng ký listener |
| Timer một lần | `setTimeout` | `clearTimeout` khi không muốn callback chạy nữa | Mã đã tạo timer |
| Timer lặp | `setInterval` | `clearInterval` | Mã đã tạo timer |
| `ResizeObserver` | `new ResizeObserver(...)` + `observe` | `unobserve` đối tượng cần bỏ hoặc `disconnect` toàn bộ | Mã đã tạo observer |
| `MutationObserver` | `new MutationObserver(...)` + `observe` | `disconnect` | Mã đã tạo observer |
| SDK callback | `sdk.on(handler)` / `subscribe(handler)` | `sdk.off(handler)` / hàm dispose do SDK trả về | Mã đăng ký callback |
| `effect` của Angular | `effect(...)` trong injection context | Angular hủy effect theo context; `onCleanup` dọn tài nguyên từng lượt chạy | Effect và context sở hữu nó |
| Custom Observable | `new Observable(subscriber => ...)` | Hàm teardown do factory trả về | Tác giả nguồn Observable |
| HTTP qua `HttpClient` | Subscribe vào HTTP Observable | Unsubscribe/hủy request ở client theo backend | Subscriber và pipeline |

**Nguyên tắc sở hữu:** *Ai tạo tài nguyên, người đó phải chỉ rõ cách dọn; ai quyết định vòng đời của chủ sở hữu, người đó phải bảo đảm cleanup được kích hoạt.*

### 1.1. Đừng đánh đồng complete, error và unsubscribe

Trong RxJS, subscription có thể kết thúc khi nguồn **complete**, khi nguồn **error**, hoặc khi người tiêu thụ gọi **unsubscribe**. `finalize` của pipeline chạy ở cả ba tình huống.

Nhưng DOM listener tạo bằng `addEventListener` **không tự có thông báo complete**. Timer tạo bằng `setInterval` cũng không tự dừng vì một Observable HTTP khác đã hoàn tất. Việc liên kết hai vòng đời phải được **viết ra bằng teardown** hoặc **hook destroy của Angular**.

~~~mermaid
flowchart TD
  A[Component tạo tài nguyên] --> B{Tài nguyên thuộc Observable?}
  B -->|Có, có teardown| C[Subscribe]
  C --> D[AsyncPipe / toSignal / takeUntilDestroyed]
  D --> E[Unsubscribe khi hết vòng đời]
  E --> F[Teardown dọn listener hoặc timer]
  B -->|Không| G[Đăng ký DestroyRef.onDestroy]
  G --> H[removeEventListener / clearTimeout / clearInterval / disconnect]
~~~

## 2. Listener DOM: dùng binding của Angular trước khi tự đăng ký

Đối với sự kiện bình thường trong template, cách đơn giản nhất là dùng binding của Angular:

~~~html
<button type="button" (click)="save()">Lưu</button>
<input (input)="onInput($event)" />
~~~

Angular sở hữu việc đăng ký và dọn listener tương ứng với view. Không cần thêm `addEventListener` và cũng không cần `takeUntilDestroyed` chỉ để xử lý click đã khai báo trong template.

Các trường hợp có thể cần listener thủ công: một element được tạo động ngoài template, listener trên tài nguyên bên ngoài, tích hợp SDK, hoặc luồng sự kiện cần dùng toán tử RxJS như `throttleTime`, `switchMap` và `takeUntilDestroyed`.

### 2.1. Lỗi phổ biến: đăng ký callback và tháo bằng hàm khác

~~~ts
// Sai: hai arrow function là hai object hàm khác nhau.
window.addEventListener('resize', () => updateLayout());

window.removeEventListener('resize', () => updateLayout());
~~~

`removeEventListener` không thể nhận diện listener đã đăng ký nếu truyền một callback khác. Kết quả: listener vẫn còn. Ngoài callback và type, giá trị **capture** trong options cũng phải phù hợp khi tháo listener.

Cách đúng là giữ **cùng một tham chiếu hàm** và dọn vào đúng vòng đời:

~~~ts
const onResize = () => updateLayout();

window.addEventListener('resize', onResize);

// Khi không còn cần listener:
window.removeEventListener('resize', onResize);
~~~

Đoạn này chỉ minh họa tính đối xứng; trong Angular cần bảo đảm phần tháo chạy khi component bị destroy, hoặc khi scope sử dụng listener kết thúc.

### 2.2. Dùng `fromEvent` để listener thuộc về Subscription

Ví dụ này nhận click từ một element trong component và đếm số lần:

~~~ts
import {
  AfterViewInit,
  Component,
  DestroyRef,
  ElementRef,
  ViewChild,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { fromEvent } from 'rxjs';

@Component({
  selector: 'app-click-counter',
  standalone: true,
  template: `
    <button #actionButton type="button">Thao tác</button>
    <p>Đã nhấn: {{ clicks() }}</p>
  `,
})
export class ClickCounterComponent implements AfterViewInit {
  @ViewChild('actionButton', { static: true })
  private button!: ElementRef<HTMLButtonElement>;

  private readonly destroyRef = inject(DestroyRef);
  readonly clicks = signal(0);

  ngAfterViewInit(): void {
    fromEvent<MouseEvent>(
      this.button.nativeElement,
      'click',
    ).pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(() => {
      this.clicks.update(value => value + 1);
    });
  }
}
~~~

Ở đây:

1. `fromEvent` đăng ký listener khi có subscription.
2. `takeUntilDestroyed(this.destroyRef)` gắn subscription vào vòng đời component; phải truyền `DestroyRef` tường minh vì `ngAfterViewInit` không phải ngữ cảnh gọi `inject()` trực tiếp.
3. Khi component bị hủy, subscription được dừng; nguồn `fromEvent` tháo listener khỏi button.
4. `clicks` là **state mới nhất** để template hiển thị; mỗi click vẫn được xử lý như một event.

**Không nên dùng cả `(click)` trong template lẫn `fromEvent(button, 'click')` cho cùng một nghiệp vụ** nếu không chủ ý muốn hai handler, vì một click có thể làm side effect chạy hai lần.

## 3. `DestroyRef.onDestroy`: dọn tài nguyên không thuộc Observable

`DestroyRef` là API Angular dùng để đăng ký callback chạy khi ngữ cảnh sở hữu nó bị destroy. Nó đặc biệt phù hợp với timer, observer, listener thủ công và các đối tượng có phương thức `dispose`/`disconnect`.

Ví dụ đơn giản dùng một interval trong component:

~~~ts
import {
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-runtime-counter',
  standalone: true,
  template: `<p>Thời gian đang mở: {{ seconds() }} giây</p>`,
})
export class RuntimeCounterComponent {
  private readonly destroyRef = inject(DestroyRef);
  readonly seconds = signal(0);

  constructor() {
    const intervalId = setInterval(() => {
      this.seconds.update(value => value + 1);
    }, 1000);

    this.destroyRef.onDestroy(() => {
      clearInterval(intervalId);
    });
  }
}
~~~

Vì interval được tạo bằng JavaScript thông thường, **chính `clearInterval`** mới dừng timer. Angular không thể tự biết interval nào thuộc component. `onDestroy` tạo cầu nối giữa timer đó và vòng đời component.

Mẫu tương đương có thể thực hiện bằng `OnDestroy`:

~~~ts
import { Component, OnDestroy } from '@angular/core';

@Component({
  selector: 'app-legacy-timer',
  standalone: true,
  template: `<p>Timer đang chạy</p>`,
})
export class LegacyTimerComponent implements OnDestroy {
  private readonly intervalId = setInterval(() => {
    // Công việc lặp.
  }, 1000);

  ngOnDestroy(): void {
    clearInterval(this.intervalId);
  }
}
~~~

Cả hai cách đều hợp lệ. `DestroyRef` thuận tiện khi cần đăng ký cleanup sát với nơi tạo tài nguyên hoặc truyền vòng đời xuống một hàm tiện ích. `ngOnDestroy` phù hợp khi class muốn quản lý tập trung các tài nguyên đã tạo.

**Lưu ý phạm vi:** `DestroyRef` lấy trong component được hủy khi **component đó** bị hủy. Nếu inject `DestroyRef` trong một service `providedIn: 'root'`, vòng đời của nó thường gắn với injector gốc, **không** phải với màn hình đang gọi service. Một listener thuộc một màn hình phải được dọn theo vòng đời màn hình, không nên chỉ trông chờ root service bị destroy.

## 4. Ví dụ hoàn chỉnh: `ResizeObserver` và `setTimeout` trong component

Giả sử màn hình hiển thị chiều rộng của một panel và có nút cập nhật thông báo sau nửa giây. Đây là hai loại tài nguyên **không đến từ RxJS**:

- `ResizeObserver` đăng ký một callback đo kích thước phần tử.
- `setTimeout` đăng ký một callback chạy sau khoảng trễ.

Nếu người dùng rời trang trước khi timeout chạy, ta không muốn callback truy cập component đã bị hủy. Nếu observer vẫn còn quan sát element, nó có thể giữ tham chiếu không cần thiết và tiếp tục gọi code.

~~~ts
import {
  AfterViewInit,
  Component,
  DestroyRef,
  ElementRef,
  PLATFORM_ID,
  ViewChild,
  inject,
  signal,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

@Component({
  selector: 'app-panel-measurement',
  standalone: true,
  template: `
    <section #panel>
      <p>
        Chiều rộng:
        {{ width() === null ? 'Chưa đo' : width() + ' px' }}
      </p>

      <button type="button" (click)="scheduleNotice()">
        Thông báo sau 500 ms
      </button>

      <p role="status">{{ notice() }}</p>
    </section>
  `,
})
export class PanelMeasurementComponent implements AfterViewInit {
  @ViewChild('panel', { static: true })
  private panel!: ElementRef<HTMLElement>;

  private readonly destroyRef = inject(DestroyRef);
  private readonly platformId = inject(PLATFORM_ID);

  readonly width = signal<number | null>(null);
  readonly notice = signal('');

  private observer: ResizeObserver | null = null;
  private timeoutId: ReturnType<typeof setTimeout> | null = null;

  constructor() {
    // Đăng ký cleanup ngay từ lúc component được tạo.
    this.destroyRef.onDestroy(() => {
      this.observer?.disconnect();
      this.observer = null;

      if (this.timeoutId !== null) {
        clearTimeout(this.timeoutId);
        this.timeoutId = null;
      }
    });
  }

  ngAfterViewInit(): void {
    if (
      !isPlatformBrowser(this.platformId) ||
      typeof ResizeObserver === 'undefined'
    ) {
      return;
    }

    this.observer = new ResizeObserver(entries => {
      if (this.destroyRef.destroyed) return;

      const first = entries[0];
      if (!first) return;

      this.width.set(Math.round(first.contentRect.width));
    });

    this.observer.observe(this.panel.nativeElement);
  }

  scheduleNotice(): void {
    if (!isPlatformBrowser(this.platformId)) return;

    // Chỉ giữ một thông báo đang chờ.
    if (this.timeoutId !== null) {
      clearTimeout(this.timeoutId);
    }

    this.timeoutId = setTimeout(() => {
      this.timeoutId = null;

      if (this.destroyRef.destroyed) return;
      this.notice.set('Đã hoàn tất thời gian chờ.');
    }, 500);
  }
}
~~~

### 4.1. Phân tích trách nhiệm cleanup

- **Observer được tạo trong `ngAfterViewInit`**, sau khi `@ViewChild` có element. Cleanup được đăng ký sớm trong constructor, vì thế vẫn an toàn nếu observer chưa được tạo.
- **`disconnect()`** dừng việc theo dõi tất cả target của observer. Nếu một observer dùng chung nhiều target, có thể dùng `unobserve(element)` để tháo từng target; với observer chỉ thuộc panel này, `disconnect` rõ ràng hơn.
- **`clearTimeout`** loại bỏ timer còn chờ khi có timeout mới hoặc khi component bị hủy. Việc gán `timeoutId = null` sau callback giúp state quản lý timer nhất quán.
- **`destroyRef.destroyed`** là guard bổ sung cho callback bất đồng bộ có thể xuất hiện sát thời điểm destroy; guard **không thay thế** việc gọi `disconnect` hoặc `clearTimeout`.
- **`isPlatformBrowser`** tránh gọi API chỉ có trong trình duyệt khi Angular render trên server. Kiểm tra `typeof ResizeObserver` còn xử lý môi trường trình duyệt không hỗ trợ API này.

**Điểm giới hạn:** `clearTimeout` dừng callback **chưa được chạy**, không thể đảo ngược tác động phụ của callback đã chạy. `disconnect` cũng không hoàn tác logic đã thực thi trước khi disconnect.

### 4.2. Khi observer phát quá nhiều lần

`ResizeObserver` có thể được gọi thường xuyên trong giai đoạn đổi layout. Chỉ cập nhật Signal khi kích thước thực sự thay đổi sau khi làm tròn, hoặc thêm chính sách throttle/debounce nếu việc cập nhật tốn tài nguyên. Đặc biệt tránh trong callback observer lại sửa layout theo cách gây vòng thay đổi kích thước không kết thúc.

Nếu đăng ký callback bên ngoài Angular zone để tối ưu hiệu năng, cần kiểm tra cách đưa thay đổi về Angular và khả năng hiển thị theo cấu hình change detection của ứng dụng. **Đừng tối ưu zone trước khi có vấn đề thực tế**; phần thiết yếu của bài này vẫn là vòng đời đăng ký và dọn tài nguyên.

## 5. Timer: `setTimeout`, `setInterval` và nguồn RxJS

Timer JavaScript thường tạo một mã định danh để dọn:

~~~ts
let timeoutId: ReturnType<typeof setTimeout> | null = null;

function schedule(): void {
  if (timeoutId !== null) clearTimeout(timeoutId);

  timeoutId = setTimeout(() => {
    timeoutId = null;
    console.log('Chạy một lần');
  }, 300);
}

function cancel(): void {
  if (timeoutId !== null) {
    clearTimeout(timeoutId);
    timeoutId = null;
  }
}
~~~

Với interval, cần `clearInterval`, không phải chỉ đổi cờ ở component:

~~~ts
const intervalId = setInterval(() => {
  console.log('Lặp lại');
}, 1000);

// Khi không cần nữa:
clearInterval(intervalId);
~~~

### 5.1. Dùng RxJS `timer`/`interval` để lấy teardown sẵn có

~~~ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval, timer } from 'rxjs';

// Ví dụ nằm trong component có injection context:
private readonly destroyRef = inject(DestroyRef);

startTimer(): void {
  timer(500).pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(() => this.showNotice());

  interval(1000).pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(() => this.updateClock());
}
~~~

Ở đây, RxJS điều phối timer nội bộ. Khi subscription kết thúc, scheduler/timer mà nguồn sở hữu được hủy tương ứng.

**Nhưng `startTimer()` gọi nhiều lần sẽ tạo nhiều subscription/timer độc lập.** `takeUntilDestroyed` chỉ giúp dọn **tất cả khi component bị hủy**, không tự bảo đảm “chỉ có một timer đang chạy trong lúc component còn sống”. Nếu cần chỉ một timer mới nhất, nên giữ Subscription và unsubscribe trước khi tạo mới, hoặc đưa event yêu cầu vào `switchMap(() => timer(500))`.

### 5.2. Timer trong Angular `effect`: dùng `onCleanup`

Angular Signal `effect` có thể tạo timer dựa trên một Signal điều khiển. Khi effect chạy lại, timer cũ phải được dừng **trước khi tạo timer mới**; khi effect bị hủy, timer còn lại cũng phải dừng.

~~~ts
import {
  Component,
  effect,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-pulse',
  standalone: true,
  template: `
    <button (click)="enabled.set(!enabled())">
      {{ enabled() ? 'Tạm dừng' : 'Bắt đầu' }}
    </button>
    <p>Đã đếm: {{ ticks() }}</p>
  `,
})
export class PulseComponent {
  readonly enabled = signal(false);
  readonly ticks = signal(0);

  constructor() {
    effect(onCleanup => {
      if (!this.enabled()) return;

      const id = setInterval(() => {
        this.ticks.update(value => value + 1);
      }, 1000);

      onCleanup(() => clearInterval(id));
    });
  }
}
~~~

`effect` theo dõi `enabled()`. Khi state chuyển từ bật sang tắt, effect được chạy lại và cleanup của lần chạy cũ dừng interval. Khi component bị hủy, effect tạo trong injection context của nó mặc định cũng được destroy; cleanup của lượt chạy cuối được gọi.

**Phân biệt hai tầng cleanup:**

- `onCleanup` trong `effect`: dọn tài nguyên **trước mỗi lượt effect chạy lại và khi effect bị hủy**.
- `DestroyRef.onDestroy`: dọn tài nguyên **khi scope sở hữu bị hủy**.

Nếu effect thay đổi cấu hình nhiều lần trong khi component vẫn sống, chỉ dọn ở `onDestroy` là chưa đủ: bạn có thể tích lũy nhiều timer từ các lượt effect cũ. Ngược lại, nếu một timer không liên quan tới dependency của effect, `DestroyRef.onDestroy` có thể là cách đơn giản hơn.

## 6. Bọc callback của SDK thành Observable có teardown

Một thư viện bên ngoài có thể có API dạng:

~~~ts
interface SelectionSdk {
  onSelected(handler: (id: string) => void): void;
  offSelected(handler: (id: string) => void): void;
}
~~~

Nếu ta đăng ký một callback nhưng không gọi `offSelected` khi component bị hủy, SDK có thể tiếp tục giữ callback. Closure callback đó có thể còn giữ tham chiếu tới component, Signal, DOM hoặc service.

### 6.1. Cách rõ ràng nhất: tự tạo một Observable

~~~ts
import { Observable } from 'rxjs';

function selectionChanges$(sdk: SelectionSdk): Observable<string> {
  return new Observable<string>(subscriber => {
    const handler = (id: string) => {
      subscriber.next(id);
    };

    sdk.onSelected(handler);

    // RxJS gọi teardown này khi subscription kết thúc.
    return () => {
      sdk.offSelected(handler);
    };
  });
}
~~~

Sau đó sử dụng trong component:

~~~ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

// Ví dụ dùng bên trong component đã inject sdk:
private readonly destroyRef = inject(DestroyRef);

listenSelection(): void {
  selectionChanges$(this.sdk).pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(id => this.selectedId.set(id));
}
~~~

Hành vi quan trọng:

1. Khi chưa có subscriber, `onSelected` **chưa được gọi**; mỗi subscription tạo một `handler` riêng.
2. Khi subscribe, SDK nhận handler và bắt đầu gọi callback khi có selection.
3. Khi unsubscribe, RxJS gọi hàm trả về để `offSelected` chính handler đó.
4. Khi component destroy, `takeUntilDestroyed` unsubscribe; vì vậy callback SDK được tháo.

Nếu SDK yêu cầu trả về một đối tượng có `dispose()` hoặc một hàm unsubscribe, có thể trả về hàm teardown gọi đúng API đó. Nếu SDK **không cung cấp cách hủy đăng ký**, chỉ bỏ qua callback sau destroy không nhất thiết giải phóng tham chiếu; cần tìm hợp đồng shutdown/destroy SDK thích hợp.

### 6.2. Dùng `fromEventPattern` khi API có cặp add/remove

~~~ts
import { fromEventPattern } from 'rxjs';

const selected$ = fromEventPattern<string>(
  handler => sdk.onSelected(handler),
  handler => sdk.offSelected(handler),
);
~~~

`fromEventPattern` nhận hàm **addHandler** và **removeHandler**, rồi dùng cùng handler khi thêm và xóa. Nó thích hợp với callback API không phải DOM EventTarget. Với event DOM tiêu chuẩn, `fromEvent` thường đơn giản hơn.

**Cần hiểu callback signature:** SDK có thể truyền nhiều tham số, hoặc `on` trả về token/đối tượng subscription cần cung cấp cho `off`. Khi đó phải viết hàm chuyển đổi và teardown theo **hợp đồng thực tế của SDK**, không đoán rằng mọi thư viện đều hỗ trợ `off(event, handler)`.

### 6.3. Callback đến sau khi unsubscribe thì sao?

Một API bất đồng bộ có thể đã xếp callback vào hàng đợi trước khi `offSelected` được gọi. Để tăng độ an toàn, callback có thể kiểm tra `subscriber.closed`:

~~~ts
return new Observable<string>(subscriber => {
  const handler = (id: string) => {
    if (!subscriber.closed) {
      subscriber.next(id);
    }
  };

  sdk.onSelected(handler);
  return () => sdk.offSelected(handler);
});
~~~

Tuy nhiên, `subscriber.closed` **không thay thế tháo callback**. Nếu SDK vẫn giữ handler, bộ nhớ và tài nguyên có thể vẫn bị giữ dù handler không tiếp tục phát dữ liệu.

## 7. Callback bất đồng bộ và `AbortController`

Các nguồn Promise hoặc `fetch` không tự trở thành “có thể hủy” chỉ vì được bọc bằng `from(promise)`. Khi Promise đã bắt đầu, unsubscribe thường chỉ ngừng chuyển kết quả tới subscriber; công việc phía sau Promise có thể vẫn chạy.

Nếu dùng `fetch`, có thể xây Observable có teardown gọi `AbortController.abort()`:

~~~ts
import { Observable } from 'rxjs';

interface Profile {
  id: string;
  displayName: string;
}

function loadProfile$(): Observable<Profile> {
  return new Observable<Profile>(subscriber => {
    const controller = new AbortController();

    fetch('/api/profile', {
      signal: controller.signal,
    })
      .then(response => {
        if (!response.ok) {
          throw new Error('HTTP ' + response.status);
        }
        return response.json() as Promise<Profile>;
      })
      .then(profile => {
        if (subscriber.closed) return;

        subscriber.next(profile);
        subscriber.complete();
      })
      .catch(error => {
        if (!subscriber.closed) {
          subscriber.error(error);
        }
      });

    return () => controller.abort();
  });
}
~~~

Khi subscriber unsubscribe trước khi `fetch` hoàn tất, teardown gọi `abort()`. Một `AbortError` phát sinh trong Promise có thể bị bắt ở `catch`; việc kiểm tra `subscriber.closed` tránh phát error vào subscriber đã dừng.

Ví dụ này minh họa nguyên tắc **nguồn tạo ra công việc thì phải sở hữu việc hủy công việc đó**. Với phần lớn HTTP trong Angular, nên ưu tiên `HttpClient` và lifecycle RxJS, vì `HttpClient` đã cung cấp Observable có cơ chế hủy request phía client khi unsubscribe.

**Giới hạn:** Hủy ở client không bảo đảm máy chủ đã hủy thao tác. Với POST tạo tài nguyên, thanh toán hoặc upload, backend có thể đã nhận và xử lý. Muốn tránh ghi trùng khi retry, cần idempotency/operation ID hoặc hợp đồng xác nhận phía server. Đây là một vấn đề nghiệp vụ **khác** với việc dọn callback ở component.

## 8. Dynamic listener: khi target đổi, listener cũ cũng phải biến mất

Không phải listener nào cũng tồn tại tới khi component destroy. Một màn hình có thể chuyển giữa hai element hoặc hai phiên kết nối, và listener của target cũ phải được tháo **ngay lúc đổi target**.

Ví dụ nguồn phát những element cần lắng nghe:

~~~ts
import {
  Subject,
  fromEvent,
  switchMap,
} from 'rxjs';

const targetChanges$ = new Subject<EventTarget>();

const clickEvents$ = targetChanges$.pipe(
  switchMap(target => fromEvent(target, 'click')),
);
~~~

Ở mỗi emission mới của `targetChanges$`, `switchMap` unsubscribe inner `fromEvent` cũ. Vì nguồn `fromEvent` có teardown, DOM listener của target cũ được tháo trước khi subscribe vào target mới.

Trong component Angular:

~~~ts
this.targetChanges$.pipe(
  switchMap(target => fromEvent(target, 'click')),
  takeUntilDestroyed(this.destroyRef),
).subscribe(() => this.handleClick());
~~~

Đặt `takeUntilDestroyed` **sau `switchMap`** rất quan trọng: khi component destroy, unsubscribe diễn ra trên **toàn chuỗi**, bao gồm cả inner listener đang hoạt động.

### 8.1. Cạm bẫy: đặt `takeUntilDestroyed` trước `switchMap`

~~~ts
// Không phù hợp nếu inner là nguồn không tự complete:
this.targetChanges$.pipe(
  takeUntilDestroyed(this.destroyRef),
  switchMap(target => fromEvent(target, 'click')),
).subscribe(() => this.handleClick());
~~~

Khi `takeUntilDestroyed` ở trước `switchMap` phát tín hiệu complete cho outer, `switchMap` có thể **chờ inner đang hoạt động hoàn tất**. Nhưng `fromEvent` thường không tự complete, nên inner listener có thể tiếp tục sống. Đây là lý do nên đặt toán tử lifecycle ở **cuối pipeline sau các toán tử tạo inner** khi mục tiêu là dọn toàn bộ công việc của component.

Quy tắc này không có nghĩa `takeUntilDestroyed` luôn phải ở cuối mọi biểu thức RxJS trong mọi trường hợp. Nó nhắc rằng cần xác định **chính xác phần chuỗi mà subscription dừng đang sở hữu**; với higher-order stream, kiểm thử việc inner có được unsubscribe thật hay không.

### 8.2. Phân biệt thay target với complete của outer

`switchMap` hủy inner trước khi chuyển sang inner mới. Nhưng nếu outer chỉ `complete`, inner hiện hành có thể vẫn tiếp tục tới khi chính nó hoàn tất; chỉ khi unsubscribe toàn pipeline, nó mới chắc chắn được dọn ngay. Một `Subject` outer complete không phải lệnh dọn listener đang nằm trong inner không hoàn tất.

## 9. SSR, hydration và API chỉ có trong trình duyệt

Khi Angular có server-side rendering (SSR), các đối tượng như `window`, `document` và `ResizeObserver` không mặc định tồn tại trong môi trường server.

Không nên gọi trực tiếp:

~~~ts
// Dễ lỗi trong SSR nếu chạy tại server:
window.addEventListener('scroll', onScroll);
~~~

Một cách an toàn hơn là chỉ tạo listener khi đang ở trình duyệt:

~~~ts
import { isPlatformBrowser } from '@angular/common';
import { DestroyRef, PLATFORM_ID, inject } from '@angular/core';

private readonly platformId = inject(PLATFORM_ID);
private readonly destroyRef = inject(DestroyRef);

attachBrowserListener(): void {
  if (!isPlatformBrowser(this.platformId)) return;

  const onScroll = () => this.handleScroll();

  window.addEventListener('scroll', onScroll, { passive: true });

  this.destroyRef.onDestroy(() => {
    window.removeEventListener('scroll', onScroll);
  });
}
~~~

Ở đây, `attachBrowserListener()` là method minh họa trong một component/service; cần gọi nó đúng một lần trong vòng đời dự kiến. Nếu có thể gọi nhiều lần, nên lưu và gọi hàm dọn cũ trước khi đăng ký mới. Việc tháo dùng cùng callback và mặc định `capture: false`, phù hợp với cách thêm listener ở trên.

Nhiều thao tác trực tiếp với DOM nên chạy **sau khi view đã sẵn sàng**, chẳng hạn `ngAfterViewInit` hoặc một callback render thích hợp. Nhưng callback render không thay thế cleanup; listener/observer vẫn cần được tháo khi không còn dùng.

**Hydration:** tránh tự ý sửa DOM server-rendered trước khi Angular hoàn tất giai đoạn khôi phục tương tác. Hãy dùng Angular template/binding và API lifecycle phù hợp; chỉ dùng DOM API trực tiếp khi thật sự cần tích hợp ngoài hệ thống template.

## 10. Vòng đời service, NgRx Effect và callback cấp ứng dụng

Một service được khai báo `providedIn: 'root'` thường sống trong vòng đời root injector. Nếu nó đăng ký WebSocket listener hoặc SDK callback lúc khởi tạo, callback có thể tồn tại lâu **theo đúng thiết kế**. Điều đó không mặc nhiên là memory leak nếu ứng dụng thật sự cần kết nối toàn cục.

Tuy nhiên, nếu service root đăng ký callback cho **mỗi lần component mở** mà không có cách tháo tương ứng, các callback có thể tích lũy qua các lần điều hướng.

| Chủ sở hữu | Vòng đời hợp lý | Cách dọn |
| --- | --- | --- |
| Component hiển thị | Từ lúc view cần listener đến lúc component destroy | `DestroyRef` của component hoặc subscription có `takeUntilDestroyed` |
| Một feature instance | Khi feature instance được tạo tới khi instance bị hủy | Provider ở component/feature; cleanup theo injector tương ứng |
| Service root quản lý kết nối toàn cục | Suốt vòng đời ứng dụng hoặc phiên đăng nhập đã định nghĩa | API `disconnect`/logout hoặc destroy root injector |
| NgRx Effect lâu dài | Theo lifetime effect/feature đã đăng ký | Phải thiết kế lifecycle và teardown của nguồn bên ngoài, không dựa vào component |
| Một lần tải dữ liệu | Từ subscribe tới complete/error/unsubscribe | Teardown của Observable; `HttpClient` thường đảm nhiệm hủy ở client |

Với **NgRx Effects**, nếu effect sử dụng `fromEvent` hoặc custom Observable có teardown, việc hủy subscription của effect sẽ dọn nguồn theo hợp đồng Observable. Nhưng effect ở cấp ứng dụng có thể vẫn đang hoạt động khi một component đóng. Không nên đặt listener chỉ có ý nghĩa trong một component vào effect root mà không có cơ chế start/stop hoặc scope rõ.

**Signals** giữ state, nhưng không tự dọn tài nguyên ngoài hệ thống reactive. Ví dụ, một Signal giữ `isConnected` không đóng WebSocket chỉ vì giá trị chuyển thành `false`; phải gọi `close()` theo chính sách kết nối. Ngược lại, `effect(onCleanup)` có thể buộc vòng đời tài nguyên vào từng lần state thay đổi nếu đó là thiết kế phù hợp.

## 11. Các dạng rò rỉ và sai lầm thường gặp

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Rời trang rồi quay lại, một click chạy handler hai lần | Mỗi lần vào tạo thêm listener/subscription | Đăng ký một lần mỗi owner; cleanup đúng lúc |
| Component đã hủy nhưng console vẫn log định kỳ | `setInterval` chưa được `clearInterval` | `DestroyRef.onDestroy` hoặc `interval` có unsubscribe |
| SDK tiếp tục gọi component cũ | Thiếu `off`/`dispose`, closure còn giữ tham chiếu | Trả về teardown đúng từ wrapper Observable |
| `removeEventListener` không có tác dụng | Truyền callback mới hoặc sai capture | Giữ tham chiếu handler đã đăng ký |
| Chuyển target mà click target cũ vẫn hoạt động | Chỉ quản lý destroy, không dọn khi target đổi | `switchMap` với `fromEvent` hoặc dispose theo target |
| Timer mới tạo nhưng timer cũ vẫn chạy | Chỉ dọn khi component destroy | Dọn lúc thay timer; `effect(onCleanup)` hoặc `switchMap` |
| Tháo outer subscription nhưng inner listener còn sống | `takeUntilDestroyed` đặt trước flattening operator | Đặt lifecycle sau higher-order operator; test inner teardown |
| SSR báo `window is not defined` | Tạo listener trình duyệt khi render server | `isPlatformBrowser`, chọn thời điểm tạo phù hợp |
| Dùng `toSignal` đọc state rồi nghĩ callback SDK sẽ tự dừng | SDK callback tồn tại ngoài nguồn Observable | Bọc SDK bằng Observable có teardown hoặc đăng ký `DestroyRef` riêng |
| Callback vẫn được gọi sát sau destroy | Công việc đã lên hàng trước cleanup | Guard `destroyRef.destroyed` như lớp bảo vệ bổ sung, vẫn phải dọn resource |
| Root service giữ callback của một màn hình đã biến mất | Sai phạm vi sở hữu | Đưa owner về component/feature hoặc cung cấp API unlisten |
| `finalize` có chạy nhưng timer ngoài luồng vẫn còn | Timer chưa hề được nối với subscription | Đưa timer vào teardown hoặc dọn bằng hook destroy |

### 11.1. `finalize` không có quyền năng tự động

~~~ts
someRequest$.pipe(
  finalize(() => console.log('Request đã kết thúc')),
).subscribe();
~~~

`finalize` chạy khi subscription của `someRequest$` kết thúc. Nếu trước đó code đã tạo `setInterval` **ở một chỗ khác**, callback finalize trên không tự dừng interval. Muốn dùng `finalize` để dọn timer, phải **có tham chiếu tới timer** và viết rõ `clearInterval(id)`; đồng thời phải bảo đảm vòng đời subscription thực sự bao trùm toàn bộ thời gian cần giữ timer.

### 11.2. Thêm nhiều cleanup callback có sao không?

Một component có thể gọi `destroyRef.onDestroy` nhiều lần để dọn các resource khác nhau. Điều đó hợp lệ nếu mỗi resource chỉ tạo một lần. Nhưng nếu mỗi lần nhấn nút lại gọi hàm `attach()` và thêm một listener cùng callback mà không dọn trước đó, sự phức tạp và các resource tồn tại song song vẫn có thể tăng. **Cleanup lúc destroy không thay thế cleanup lúc “thay thế phiên làm việc”**.

## 12. Kiểm thử teardown để chứng minh không rò listener

Kiểm thử không chỉ nên khẳng định “khi còn sống thì nhận được event”, mà cần khẳng định **sau khi unsubscribe/destroy thì không còn nhận** và **SDK/DOM đã tháo đúng callback**.

### 12.1. Test một nguồn callback bên ngoài có teardown

~~~ts
import { Observable } from 'rxjs';

class FakeSdk {
  private readonly handlers = new Set<(value: string) => void>();

  onSelected(handler: (value: string) => void): void {
    this.handlers.add(handler);
  }

  offSelected(handler: (value: string) => void): void {
    this.handlers.delete(handler);
  }

  emit(value: string): void {
    for (const handler of this.handlers) {
      handler(value);
    }
  }

  get listenerCount(): number {
    return this.handlers.size;
  }
}

const sdk = new FakeSdk();

const selected$ = new Observable<string>(subscriber => {
  const handler = (value: string) => subscriber.next(value);
  sdk.onSelected(handler);

  return () => sdk.offSelected(handler);
});

const first: string[] = [];
const second: string[] = [];

const subA = selected$.subscribe(value => first.push(value));
const subB = selected$.subscribe(value => second.push(value));

expect(sdk.listenerCount).toBe(2);

sdk.emit('A');
expect(first).toEqual(['A']);
expect(second).toEqual(['A']);

subA.unsubscribe();
expect(sdk.listenerCount).toBe(1);

sdk.emit('B');
expect(first).toEqual(['A']);
expect(second).toEqual(['A', 'B']);

subB.unsubscribe();
expect(sdk.listenerCount).toBe(0);
~~~

Test này chứng minh ba điều:

1. Mỗi subscription gắn một callback đúng theo hợp đồng nguồn cold.
2. Khi một subscription kết thúc, **chỉ callback của subscription đó** được tháo.
3. Khi không còn subscriber, SDK không còn giữ callback của ví dụ.

Trong ứng dụng thực tế, một SDK có thể tự chia sẻ connection hoặc chỉ cho phép một listener. Khi đó cần adapter phù hợp với hợp đồng đó; không sao chép mù quáng mô hình một subscription = một listener.

### 12.2. Test Angular: timer dừng sau khi component destroy

~~~ts
import {
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import {
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';

@Component({
  standalone: true,
  template: `<p>{{ count() }}</p>`,
})
class TestTimerComponent {
  private readonly destroyRef = inject(DestroyRef);
  readonly count = signal(0);

  constructor() {
    const id = setInterval(() => {
      this.count.update(value => value + 1);
    }, 1000);

    this.destroyRef.onDestroy(() => clearInterval(id));
  }
}

it('dừng interval khi component bị hủy', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [TestTimerComponent],
  });

  const fixture = TestBed.createComponent(TestTimerComponent);
  const instance = fixture.componentInstance;

  tick(2000);
  expect(instance.count()).toBe(2);

  fixture.destroy();

  tick(3000);
  expect(instance.count()).toBe(2);
}));
~~~

Kiểm thử chủ động trôi thời gian bằng `fakeAsync`/`tick`. Sau `fixture.destroy()`, interval đã được dừng nên count không tăng nữa. Nếu bỏ `clearInterval`, timer có thể tiếp tục chạy và test phát hiện resource không được dọn (hoặc xuất hiện periodic timer còn pending).

### 12.3. Test listener chuyển target

~~~ts
import { Subject, fromEvent, switchMap } from 'rxjs';

const first = new EventTarget();
const second = new EventTarget();
const targets = new Subject<EventTarget>();

let clicks = 0;

const subscription = targets.pipe(
  switchMap(target => fromEvent(target, 'ping')),
).subscribe(() => {
  clicks += 1;
});

targets.next(first);
first.dispatchEvent(new Event('ping'));
expect(clicks).toBe(1);

targets.next(second); // Listener first được tháo.
first.dispatchEvent(new Event('ping'));
expect(clicks).toBe(1);

second.dispatchEvent(new Event('ping'));
expect(clicks).toBe(2);

subscription.unsubscribe();

second.dispatchEvent(new Event('ping'));
expect(clicks).toBe(2);
~~~

Ví dụ này cần môi trường test có DOM API `EventTarget`/`Event`, như browser hoặc test runner có DOM giả lập. Nó chứng minh **hai ranh giới cleanup**: khi đổi target bằng `switchMap` và khi kết thúc toàn subscription bằng `unsubscribe`.

### 12.4. Danh sách kiểm thử nên có trong dự án

| Tình huống | Điều cần xác minh |
| --- | --- |
| Mount component rồi destroy | Listener/observer/timer bị tháo và không còn callback mới |
| Mount–destroy–mount nhiều lần | Số listener không tăng dần; mỗi event được xử lý đúng số lượt |
| Hai component instance cùng tồn tại | Hủy một instance không vô tình tháo resource của instance kia |
| Thay target hoặc đổi cấu hình effect | Resource cũ bị dọn **trước** khi resource mới hoạt động |
| Callback SDK đến sát thời điểm destroy | Không cập nhật component đã hủy; có teardown thật |
| HTTP bị hủy do `switchMap` | Inner teardown chạy; không ghi kết quả cũ vào UI |
| Server-side rendering | Không truy cập API browser trước khi có guard |
| Component destroy khi có timeout chờ | Timer không làm state thay đổi sau destroy |
| Root service/feature service | Vòng đời callback đúng **scope đã chọn** |
| Subscribe lặp từ cùng method | Không tạo thêm listener ngoài ý định hoặc có dispose rõ |

Với resource bên thứ ba, có thể dùng mock cung cấp `listenerCount` hoặc spy trên `off`/`dispose`. Điều quan trọng là kiểm thử **tài nguyên đã được giải phóng**, không chỉ kiểm tra một cờ `destroyed` được đặt thành `true`.

## 13. Checklist trước khi hoàn thành một tích hợp

Hãy đi theo thứ tự sau:

1. **Chỉ ra người sở hữu:** component, feature service, root service hay một lần công việc?
2. **Xác định lúc tạo resource:** constructor, sau render, subscription time hay mỗi lần state đổi?
3. **Xác định lúc phải dọn:** khi component destroy, khi target thay đổi, khi request kết thúc, khi logout hay khi effect chạy lại?
4. **Ghi rõ hàm teardown:** `removeEventListener`, `clearTimeout`, `clearInterval`, `disconnect`, `off`, `dispose`, `abort`...
5. **Nối vào vòng đời:** `DestroyRef.onDestroy`, `ngOnDestroy`, teardown của `new Observable`, `effect(onCleanup)` hoặc subscription có `takeUntilDestroyed`.
6. **Kiểm soát đăng ký lặp:** chỉ tạo một lần hoặc hủy phiên cũ trước khi thay thế.
7. **Kiểm tra môi trường chạy:** DOM browser-only, SSR, hydration và vòng đời injector.
8. **Viết test dọn resource:** sau destroy/unsubscribe, callback không còn được gọi và số listener/timer không còn tăng.

**Bảng chọn nhanh:**

| Bài toán | Hướng triển khai |
| --- | --- |
| Button/input có sẵn trong template | Angular event binding, không cần DOM listener thủ công |
| DOM event cần toán tử RxJS | `fromEvent` → operators → `takeUntilDestroyed` |
| Timer phụ thuộc vào Signal và thay đổi khi state đổi | `effect(onCleanup)` |
| Timer/observer tạo thủ công theo vòng đời component | `DestroyRef.onDestroy` hoặc `ngOnDestroy` |
| SDK có `on/off` | `new Observable` với teardown hoặc `fromEventPattern` |
| Người dùng đổi target kết nối | `switchMap` để hủy inner nguồn cũ, đặt cleanup cả chuỗi đúng chỗ |
| Dùng fetch tùy biến cần hủy | `AbortController` bên trong nguồn có teardown |
| HTTP Angular thông thường | `HttpClient` + RxJS + lifecycle của subscription |
| Nguồn sống toàn ứng dụng | Service/effect có lifetime rõ và API shutdown nếu cần |

## 14. Bài tập tự luyện

**Bài 1 — Tìm rò rỉ.** Component đăng ký `window.addEventListener('resize', () => this.measure())` trong constructor, sau đó gọi `window.removeEventListener('resize', () => this.measure())` ở `ngOnDestroy`. Giải thích tại sao listener có thể không được tháo và sửa bằng cách giữ tham chiếu handler. Thêm một lưu ý về SSR.

**Bài 2 — Timer ngoài Observable.** Một component chạy `setInterval` mỗi giây để cập nhật đồng hồ; nó đồng thời có một HTTP Observable được `toSignal` quản lý. Hỏi việc destroy `toSignal` có tự dừng interval không? Chọn một cách cleanup đúng và đề xuất kiểm thử `fakeAsync`.

**Bài 3 — SDK callback.** Một thư viện phát `onSelected(handler)` và có `offSelected(handler)`. Hãy bọc nó thành `Observable<string>` có teardown. Với hai subscriber, sau khi unsubscribe một subscriber, listener còn lại có nên tiếp tục nhận event không? Cần kiểm tra số listener ra sao?

**Bài 4 — Dynamic listener.** Màn hình chuyển giữa hai phần tử DOM A và B. Khi chọn B, click A không còn phải được xử lý. Viết pipeline `switchMap(target => fromEvent(target, 'click'))` và giải thích vị trí nên đặt `takeUntilDestroyed` để hủy cả inner listener khi component bị hủy.

**Bài 5 — Effect và timer.** Một Angular `effect` đọc Signal `enabled()`. Khi bật, nó tạo interval; khi tắt, interval phải dừng **ngay cả khi component chưa destroy**. Nêu vì sao chỉ dùng `DestroyRef.onDestroy` chưa đủ và viết ví dụ dùng `onCleanup`.

**Bài 6 — Vòng đời root service.** Một service `providedIn: 'root'` đăng ký callback theo từng component mở trang. Mỗi component sau đó bị destroy, nhưng callback vẫn sống. Vì sao `DestroyRef` của service không phải vòng đời đúng? Đề xuất cách chuyển quyền sở hữu về component hoặc cung cấp hàm unsubscribe riêng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Hai arrow function là hai tham chiếu khác nhau nên không cùng listener. Giữ `const onResize = () => this.measure()` làm field và dùng đúng field khi add/remove; dùng guard browser để tránh `window` trên server.
2. Không. Interval độc lập với Observable HTTP. Dùng `DestroyRef.onDestroy(() => clearInterval(id))`, hoặc thay bằng RxJS `interval` có subscription được dọn. Test tăng count khi tick trước destroy và đứng yên sau destroy.
3. Trong factory `new Observable`, tạo handler một lần, gọi `sdk.onSelected(handler)` rồi `return () => sdk.offSelected(handler)`. Hai subscription là hai handler riêng nếu thiết kế theo nguồn cold; unsubscribe một subscriber không được ảnh hưởng handler còn lại.
4. `targets$.pipe(switchMap(target => fromEvent(target, 'click')), takeUntilDestroyed(destroyRef))`. `switchMap` tháo A khi B đến; `takeUntilDestroyed` ở cuối hủy cả inner hiện hành khi component destroy.
5. `onDestroy` chỉ chạy khi scope kết thúc; effect có thể chạy lại nhiều lần trước đó. Dùng `effect(onCleanup => { if (!enabled()) return; const id = setInterval(...); onCleanup(() => clearInterval(id)); })`.
6. Root service thường sống tới hết ứng dụng. Listener chỉ thuộc một màn hình phải dùng `DestroyRef` của màn hình, hoặc method `subscribeForView(...)` trả hàm dispose để component gọi lúc destroy.

</details>

## Ghi nhớ

- **Subscription teardown chỉ dọn được tài nguyên đã được nối vào subscription đó.** Tài nguyên ngoài Observable phải có owner và cleanup riêng.
- **`DestroyRef.onDestroy`** phù hợp với callback, timer, observer tạo thủ công theo vòng đời component/service; **`effect(onCleanup)`** phù hợp khi resource cần dọn mỗi lần effect chạy lại.
- **`fromEvent` và `fromEventPattern`** tạo nguồn có thể unsubscribe; **custom Observable** phải trả về teardown đúng theo API tài nguyên.
- **Giữ đúng tham chiếu callback**, tránh tạo arrow function mới khi tháo listener; không đăng ký trùng ngoài ý định.
- **Higher-order stream cần dọn cả inner**: khi listener động nằm trong `switchMap`, đặt `takeUntilDestroyed` sau operator này để unsubscribe toàn chuỗi khi destroy.
- **SSR và vòng đời injector là một phần của thiết kế**: bảo vệ API browser, và không dùng vòng đời root service để thay cho vòng đời component.
- **Kiểm thử cleanup là bắt buộc**: không chỉ assert handler được gọi khi sống, mà còn phải chứng minh timer/listener dừng sau khi scope kết thúc.

Một hệ thống phản ứng đáng tin cậy không chỉ biết **khi nào bắt đầu lắng nghe**, mà còn biết chính xác **khi nào phải ngừng lắng nghe và ai có trách nhiệm dọn tài nguyên**. Khi mỗi callback, listener và timer có vòng đời rõ ràng, việc kết hợp Angular Signals, RxJS và NgRx trở nên dễ dự đoán, dễ kiểm thử và ít rò rỉ hơn.
