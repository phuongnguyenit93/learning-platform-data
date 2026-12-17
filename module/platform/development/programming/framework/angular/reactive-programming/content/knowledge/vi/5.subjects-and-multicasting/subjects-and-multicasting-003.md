# ReplaySubject và kiểm soát số lượng, thời gian lưu giá trị

## 1. ReplaySubject giải quyết vấn đề gì?

Trong ứng dụng Angular, có những sự kiện hoặc giá trị được tạo ra **trước khi component bắt đầu lắng nghe**. Ví dụ, một service phát thông báo khi ứng dụng vừa khởi động nhưng bảng lịch sử thông báo chỉ xuất hiện khi người dùng mở menu. Nếu service dùng `Subject` thông thường, subscriber mới chỉ nhận **những lần phát sau khi đăng ký**; các thông báo trước đó đã trôi qua.

`ReplaySubject<T>` là một loại Subject của RxJS vừa **multicast** dữ liệu tới nhiều subscriber hiện tại, vừa **phát lại một phần lịch sử** cho subscriber đến muộn. Lịch sử này được kiểm soát bằng hai giới hạn:

- **`bufferSize`:** lưu tối đa bao nhiêu giá trị để phát lại.
- **`windowTime`:** chỉ phát lại giá trị được nhận trong khoảng thời gian gần đây bao lâu, tính bằng mili giây.

Hai giới hạn được áp dụng **đồng thời**: một giá trị chỉ được phát lại nếu vẫn nằm trong tập giá trị gần nhất và còn trong khoảng thời gian được phép.

Đối với module **ANGULAR_REACTIVE_PROGRAMMING**, mục tiêu không chỉ là dùng đúng constructor mà còn là hiểu sự khác biệt giữa sự kiện đang diễn ra, trạng thái hiện hành và dữ liệu đã được giữ trong bộ đệm. Điều này ảnh hưởng trực tiếp đến việc chia sẻ luồng RxJS giữa các component Angular, quản lý subscription, tránh giữ dữ liệu quá lâu, hủy luồng cũ và kiểm thử chuyển đổi theo thời gian.

Sau bài học, bạn cần làm được:

1. Giải thích vì sao subscriber đến muộn nhận được giá trị cũ từ `ReplaySubject`, còn `Subject` thông thường thì không.
2. Dự đoán những giá trị được replay khi thay đổi `bufferSize`, `windowTime` và thời điểm subscribe.
3. Chọn bộ đệm hữu hạn phù hợp với yêu cầu, tránh lưu lịch sử không giới hạn.
4. Phân biệt `ReplaySubject`, `BehaviorSubject` và `shareReplay` trong ứng dụng Angular.
5. Kiểm thử việc phát lại và hết hạn bằng đồng hồ giả, không phụ thuộc vào `setTimeout` thực.

## 2. Từ Subject đến cơ chế multicast và replay

Một `Subject<T>` có cả hai vai trò:

- **Observer:** nơi ghi dữ liệu bằng `next(value)`, báo lỗi bằng `error(err)` hoặc kết thúc bằng `complete()`.
- **Observable:** nơi những consumer đăng ký để nhận dữ liệu, thường qua `subscribe()` hoặc `asObservable()`.

Khi gọi `next(10)`, Subject phát giá trị 10 tới **các subscriber đang hoạt động**. Những subscriber đăng ký sau lời gọi đó không nhận lại 10.

`ReplaySubject` bổ sung một bộ đệm: nó ghi nhớ những giá trị mới nhận phù hợp với chính sách lưu trữ, rồi phát lại bộ đệm cho subscriber mới trước khi chuyển sang các giá trị tiếp theo.

### Ví dụ so sánh trực tiếp

```ts
import { ReplaySubject, Subject } from 'rxjs';

const plain$ = new Subject<number>();
plain$.next(10);
plain$.next(20);

plain$.subscribe(value => console.log('Subject:', value));
plain$.next(30); // Subject: 30

const replay$ = new ReplaySubject<number>(2);
replay$.next(10);
replay$.next(20);
replay$.next(30);

replay$.subscribe(value => console.log('Replay:', value));
// Replay: 20
// Replay: 30

replay$.next(40);
// Replay: 40
```

Với `ReplaySubject<number>(2)`, khi subscriber đến sau giá trị 30, chỉ hai giá trị gần nhất là 20 và 30 còn trong bộ đệm. Giá trị 40 xuất hiện **sau khi đăng ký**, nên được phát như mọi giá trị trực tiếp khác.

**Replay không đồng nghĩa gọi lại nguồn dữ liệu.** Nếu một service giữ sẵn một `ReplaySubject` và phát dữ liệu vào đó, subscriber mới nhận bản phát lại từ bộ nhớ của Subject. Điều này khác việc tạo một HTTP request mới cho mỗi subscription của Observable lạnh (*cold Observable*).

## 3. Đọc đúng constructor và hai điều kiện giới hạn

Trong RxJS 7, hình thức sử dụng là:

```ts
import { ReplaySubject } from 'rxjs';

const subject = new ReplaySubject<string>(
  3,       // bufferSize: tối đa 3 giá trị
  10_000,  // windowTime: tối đa 10 giây tuổi khi được replay
);
```

Các tham số:

| Tham số | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `bufferSize` | Giới hạn **số giá trị gần nhất** được giữ để replay. | `3`: nhiều nhất ba giá trị còn hiệu lực. |
| `windowTime` | Giới hạn **độ tuổi** của giá trị tính từ lúc gọi `next()`, đơn vị mili giây. | `10_000`: trong vòng 10 giây gần đây. |
| Tham số thứ ba | Bộ cung cấp thời gian (*timestamp provider*) dùng để xác định “hiện tại”; chủ yếu hữu ích khi kiểm thử. | `{ now: () => clockMs }`. |

Khi chỉ truyền một tham số, ví dụ `new ReplaySubject<string>(3)`, số lượng bị giới hạn là 3 còn thời gian mặc định không bị giới hạn. Khi không truyền tham số nào, cả `bufferSize` và `windowTime` đều mặc định là `Infinity`. Vì thế:

```ts
const risky$ = new ReplaySubject<string>();
// Mọi lần next() có thể được giữ lại suốt vòng đời của Subject.

const lastValue$ = new ReplaySubject<string>(1);
// Tối đa một giá trị, không tự hết hạn theo thời gian.

const recentEvents$ = new ReplaySubject<string>(5, 30_000);
// Nhiều nhất 5 giá trị được phát trong 30 giây gần đây.
```

Đối với luồng sống lâu như thông báo, trạng thái phiên làm việc hoặc các sự kiện thiết bị, **tránh bộ đệm không giới hạn** nếu không có lý do rõ ràng. Mỗi giá trị có thể giữ tham chiếu tới object, mảng lớn hoặc dữ liệu nhạy cảm. Bộ đệm nhỏ, có thời gian hết hạn là một cơ chế giới hạn **khả năng lưu giữ/replay**, không thay thế mọi quy tắc dọn bộ nhớ hoặc quyền truy cập dữ liệu.

### Một giá trị cần thỏa mãn cả hai điều kiện

Giả sử `new ReplaySubject<string>(2, 1_000)`, có ba lần phát:

| Thời điểm phát | Giá trị | Thời điểm hết hạn theo tuổi |
| --- | --- | --- |
| `t = 0 ms` | A | `t = 1.000 ms` |
| `t = 200 ms` | B | `t = 1.200 ms` |
| `t = 500 ms` | C | `t = 1.500 ms` |

Vì `bufferSize = 2`, khi phát C thì A bị loại khỏi lịch sử dù A chưa đủ 1.000 ms tuổi. Kết quả cho subscriber đến muộn:

| Thời điểm subscriber mới đăng ký | Các giá trị được replay | Giải thích |
| --- | --- | --- |
| `t = 600 ms` | B, C | Hai giá trị gần nhất, đều còn hạn. |
| `t = 1.250 ms` | C | B đã quá 1.000 ms tuổi; C còn hạn. |
| `t = 1.600 ms` | Không có giá trị | C cũng đã hết hạn. |

Subscriber đến muộn chỉ nhận lịch sử **đang còn hợp lệ tại thời điểm đăng ký**. Nếu một giá trị mới D được phát sau đó, subscriber đang hoạt động vẫn nhận D theo luồng trực tiếp.

### Minh họa theo dòng thời gian

```text
Thời gian (ms)      0          200            500     600      1250      1600
Producer            A -------- B ------------ C -------|---------|---------|
windowTime       mỗi giá trị có tuổi tối đa 1000 ms
bufferSize       chỉ giữ tối đa hai giá trị mới nhất

Subscriber X @600:     replay B, C -> tiếp tục nghe các giá trị mới
Subscriber Y @1250:    replay C    -> tiếp tục nghe các giá trị mới
Subscriber Z @1600:    không replay -> vẫn có thể nhận giá trị mới
```

**Chi tiết thường bị hiểu sai:** `windowTime` không tự tạo một timer để phát lệnh “xóa giá trị” tới tất cả subscriber khi giá trị hết hạn. Nó giới hạn phần lịch sử có thể replay; dữ liệu hết hạn được loại khỏi bộ đệm khi Subject xử lý lần `next()` hoặc một subscription mới theo cơ chế RxJS. Một màn hình đã nhận B trước đây không tự nhận sự kiện “B hết hạn” chỉ vì đồng hồ vượt 1.200 ms.

## 4. Thứ tự sự kiện và phạm vi replay

`ReplaySubject` thực hiện hai việc khác nhau:

1. Khi producer gọi `next(value)`, giá trị được đưa vào chính sách bộ đệm và gửi tới các subscriber hiện tại.
2. Khi subscriber mới gọi `subscribe()`, Subject phát lại các giá trị còn trong bộ đệm theo **thứ tự từ cũ đến mới**, sau đó subscriber nhận giá trị tương lai.

```mermaid
sequenceDiagram
    participant P as Producer
    participant R as ReplaySubject(2)
    participant A as Subscriber A
    participant B as Subscriber B
    P->>R: next(10)
    P->>R: next(20)
    A->>R: subscribe()
    R-->>A: 10 (replay)
    R-->>A: 20 (replay)
    P->>R: next(30)
    R-->>A: 30 (live)
    B->>R: subscribe()
    R-->>B: 20 (replay)
    R-->>B: 30 (replay)
    P->>R: next(40)
    R-->>A: 40 (live)
    R-->>B: 40 (live)
```

Một điểm quan trọng trong Angular là **multicast có thể nhân lên các tác dụng phụ ở consumer**. Nếu hai component độc lập cùng `subscribe()`, cả hai có thể nhận lại cùng thông báo lịch sử. Nếu callback của chúng gọi điều hướng, gửi lệnh thanh toán hoặc ghi dữ liệu, một sự kiện cũ có thể kích hoạt hành động nhiều lần.

Vì vậy nên dùng ReplaySubject để phát lại **dữ liệu cần được tái dựng**, chẳng hạn danh sách thông báo, mẫu đo gần nhất hoặc kết quả đã tải. Không nên dùng nó làm kênh mặc định cho **mệnh lệnh chỉ được thực thi một lần**, như “chuyển sang trang khác”, “gửi đơn hàng” hay “mở hộp thoại một lần”. Đối với các lệnh đó, Subject thông thường, một cơ chế xử lý event có xác nhận, hoặc state machine phù hợp hơn tùy yêu cầu.

## 5. Lưu ý về complete(), error() và subscriber đến sau

`ReplaySubject` có thể dừng luồng giống các Observable khác. Tuy nhiên, **sự kiện kết thúc không nhất thiết làm biến mất phần lịch sử còn trong bộ đệm**.

```ts
import { ReplaySubject } from 'rxjs';

const history$ = new ReplaySubject<number>(2);
history$.next(1);
history$.next(2);
history$.next(3);
history$.complete();

history$.subscribe({
  next: value => console.log('value:', value),
  complete: () => console.log('done'),
});
// value: 2
// value: 3
// done
```

Với `error(err)`, một subscriber đến sau cũng có thể nhận những giá trị còn được replay **rồi mới nhận lỗi**. Với `windowTime` hữu hạn, phần giá trị quá hạn sẽ không được replay, ngay cả khi Subject đã hoàn tất.

Phân biệt ba thao tác:

- `complete()`: producer tuyên bố **nguồn kết thúc thành công**; các subscriber được báo `complete` sau những giá trị phù hợp.
- `error(err)`: producer tuyên bố **nguồn kết thúc vì lỗi**; subscriber nhận `error`.
- `unsubscribe()`: một consumer ngừng theo dõi. Hành động này **không phát sự kiện complete()**, không tự xóa bộ đệm chung và không đóng Subject cho các consumer khác.

Một Subject được giữ trong service lâu sống vẫn có thể giữ các giá trị đã phát, kể cả khi không còn subscriber. Cần quyết định vòng đời service và chính sách loại bỏ dữ liệu khi thiết kế.

## 6. Ví dụ Angular: lịch sử thông báo ngắn hạn

Xét giao diện có nút mở danh sách thông báo. Một số thông báo có thể phát trước khi popup được tạo. Yêu cầu:

- Khi popup mở, nó thấy tối đa **5 thông báo gần nhất trong 30 giây**.
- Khi popup đang mở, thông báo mới xuất hiện ngay.
- Chỉ service được phép phát vào Subject; component chỉ được đọc Observable.
- Không để một subscriber mới có thể gọi `next()` hoặc `complete()` làm ảnh hưởng toàn ứng dụng.

### Service sở hữu ReplaySubject

```ts
import { Injectable } from '@angular/core';
import { ReplaySubject } from 'rxjs';

export interface UiNotice {
  readonly id: number;
  readonly message: string;
  readonly createdAt: number;
}

@Injectable({ providedIn: 'root' })
export class NoticeBus {
  private readonly noticeSubject =
    new ReplaySubject<UiNotice>(5, 30_000);

  private nextId = 0;

  // Consumer chỉ nhìn thấy giao diện Observable.
  readonly notices$ = this.noticeSubject.asObservable();

  publish(message: string): void {
    this.noticeSubject.next({
      id: ++this.nextId,
      message,
      createdAt: Date.now(),
    });
  }
}
```

`new ReplaySubject<UiNotice>(5, 30_000)` chỉ giới hạn **lịch sử phát lại** cho subscriber mới; nó không quyết định có được phép phát thông báo nào, ai có quyền xem thông báo, hoặc một component phải hiển thị bao lâu sau khi đã nhận dữ liệu.

`createdAt` trong giá trị giúp hiển thị/kiểm toán thời điểm thông báo được tạo. **`windowTime` của ReplaySubject dựa trên thời điểm giá trị đi qua `next()`**, không dựa trên trường `createdAt`. Nếu service nhập dữ liệu từ nguồn khác với dấu thời gian cũ, cần tự xác định quy tắc lọc theo thời gian nghiệp vụ.

### Component đọc thông báo bằng async pipe

Mỗi lần component được tạo, nó đăng ký và nhận những thông báo còn hợp lệ. Dùng `scan()` để xây dựng danh sách hiển thị từ các emission, đồng thời giới hạn danh sách hiển thị ở 5 mục:

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { scan, startWith } from 'rxjs';
import { NoticeBus, UiNotice } from './notice-bus';

@Component({
  selector: 'app-notice-history',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Thông báo gần đây</h2>
    @if (recentNotices$ | async; as notices) {
      <ul>
        @for (notice of notices; track notice.id) {
          <li>{{ notice.message }}</li>
        } @empty {
          <li>Chưa có thông báo gần đây.</li>
        }
      </ul>
    }
  `,
})
export class NoticeHistoryComponent {
  private readonly bus = inject(NoticeBus);

  readonly recentNotices$ = this.bus.notices$.pipe(
    scan(
      (current, incoming) => [...current.slice(-4), incoming],
      [] as UiNotice[],
    ),
    startWith([] as UiNotice[]),
  );
}
```

Phân tích vòng đời:

1. `NoticeBus` có thể được tạo trước component. Nó phát các thông báo trong lúc component chưa có mặt.
2. Khi `NoticeHistoryComponent` xuất hiện, `async` pipe đăng ký `recentNotices$`. ReplaySubject phát lại tối đa 5 mục còn hạn, đồng bộ với thời điểm subscribe.
3. `scan()` tích lũy các lần phát thành danh sách và giữ tối đa 5 mục, tránh mảng hiển thị tăng không giới hạn. `startWith([])` cho giao diện một giá trị khởi tạo.
4. Khi component bị hủy, `async` pipe tự hủy subscription của component.
5. Service vẫn sở hữu ReplaySubject và vẫn có thể nhận thông báo từ nơi khác; việc hủy một consumer **không xóa lịch sử chung**.

**Cảnh báo về thời gian hiển thị:** danh sách `scan()` ở trên được cập nhật khi có emission mới. Nếu một thông báo đã xuất hiện trong popup rồi 30 giây trôi qua mà **không có sự kiện mới**, dòng đó vẫn còn trên màn hình. Đây là chủ đích của ví dụ: `windowTime` quản lý khả năng phát lại tới subscriber mới, không tự tạo đồng hồ xóa các mục UI. Nếu nghiệp vụ yêu cầu “thông báo biến mất đúng sau 30 giây kể từ khi phát”, phải bổ sung một luồng thời gian/logic loại bỏ riêng và có kiểm thử. Đừng suy ra chức năng đó từ constructor `ReplaySubject(5, 30_000)`.

### Khi Angular cần giá trị cuối thay vì toàn bộ lịch sử

Nếu một component chỉ hiển thị **thông báo gần nhất**, có thể đưa `notices$` vào Signal:

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NoticeBus, UiNotice } from './notice-bus';

@Component({
  selector: 'app-latest-notice',
  standalone: true,
  template: `
    @if (latestNotice(); as notice) {
      <p>{{ notice.message }}</p>
    } @else {
      <p>Chưa có thông báo.</p>
    }
  `,
})
export class LatestNoticeComponent {
  private readonly bus = inject(NoticeBus);

  readonly latestNotice = toSignal(this.bus.notices$, {
    initialValue: null as UiNotice | null,
  });
}
```

`toSignal()` quản lý subscription theo vòng đời injection context thông thường và cung cấp **giá trị cuối cùng đã nhận** cho template. Nó không thay thế `scan()` nếu giao diện cần danh sách. Không nên dùng `requireSync: true` cho một ReplaySubject có thể chưa từng phát hoặc đã hết hạn toàn bộ lịch sử: subscriber mới khi ấy không được bảo đảm sẽ nhận giá trị ngay.

## 7. ReplaySubject khác gì BehaviorSubject và Subject?

| Loại | Giá trị ban đầu bắt buộc? | Subscriber mới nhận gì? | Khi phù hợp |
| --- | --- | --- | --- |
| `Subject<T>` | Không | Không nhận lịch sử; chỉ nhận các giá trị tương lai. | Sự kiện mà người đến sau không cần thực hiện lại. |
| `BehaviorSubject<T>` | Có, truyền vào constructor. | Giá trị hiện tại gần nhất khi Subject còn hoạt động, thường là trạng thái UI. | Giữ một trạng thái có giá trị khởi đầu rõ ràng. |
| `ReplaySubject<T>` | Không | Tối đa N giá trị còn hạn trong bộ đệm; có thể là 0, 1 hoặc nhiều giá trị. | Lịch sử ngắn hạn, dữ liệu dành cho subscriber đến muộn. |

Một khác biệt thực tế:

```ts
import { BehaviorSubject, ReplaySubject } from 'rxjs';

const loading$ = new BehaviorSubject<boolean>(false);
loading$.subscribe(value => console.log(value));
// false, vì đã có giá trị khởi tạo.

const result$ = new ReplaySubject<string>(1);
result$.subscribe(value => console.log(value));
// Chưa in gì: ReplaySubject chưa nhận next().

result$.next('Sẵn sàng');
// Sẵn sàng
```

`ReplaySubject(1)` **không tương đương hoàn toàn** với `BehaviorSubject(initialValue)`. Nó không yêu cầu giá trị ban đầu, có thể không phát đồng bộ cho subscriber mới, và có thể giới hạn tuổi bằng `windowTime`. `BehaviorSubject` diễn tả một trạng thái hiện hành có điểm xuất phát, còn `ReplaySubject` diễn tả lịch sử các lần phát.

Trong Angular hiện đại, `signal(initialValue)` thường là lựa chọn gọn cho trạng thái đồng bộ cục bộ hoặc trạng thái service dễ biểu diễn bằng giá trị hiện hành. Chỉ thêm Subject khi cần một **luồng Observable có nhiều người đăng ký hoặc phát lại lịch sử**. Không phải mọi biến trạng thái đều cần đưa qua ReplaySubject.

## 8. ReplaySubject thủ công hay shareReplay?

Một tình huống phổ biến là có một Observable **lạnh** từ `HttpClient` và nhiều component cùng cần kết quả. Nếu gọi `subscribe()` độc lập lên cùng Observable HTTP, mỗi subscription thường khởi động một yêu cầu riêng. Để chia sẻ một subscription nguồn và phát lại kết quả cho subscriber đến sau, RxJS có toán tử `shareReplay()`.

```ts
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { shareReplay } from 'rxjs';

export interface AppSettings {
  readonly locale: string;
  readonly pageSize: number;
}

@Injectable({ providedIn: 'root' })
export class SettingsService {
  private readonly http = inject(HttpClient);

  readonly settings$ = this.http.get<AppSettings>('/api/settings').pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

Ở ví dụ này:

- `shareReplay({ bufferSize: 1, refCount: true })` chia sẻ nguồn giữa các subscriber và phát lại một giá trị cuối cùng, phù hợp với dữ liệu cấu hình cùng dùng trong nhiều component.
- Khi tất cả subscriber rời đi **trong lúc nguồn còn chạy**, `refCount: true` có thể khiến subscription nguồn bị hủy; với `HttpClient`, hủy subscription thường cũng hủy request phía client.
- Sau khi nguồn hoàn thành, `shareReplay` có thể vẫn giữ kết quả đã cache cho subscriber đến sau. **`refCount: true` không phải chính sách tự động hết hạn cache sau một khoảng thời gian**.
- Nếu cấu hình cần làm mới sau thao tác lưu, đăng xuất hoặc thay đổi tài khoản, service phải có cơ chế tạo lại luồng hoặc vô hiệu hóa dữ liệu cache thích hợp với nghiệp vụ. Không dựa vào `shareReplay(1)` để tự nhận biết dữ liệu đã cũ.

So sánh mục đích:

| Tình huống | Ưu tiên |
| --- | --- |
| Service **chủ động** phát sự kiện ở nhiều thời điểm bằng `next()` | `ReplaySubject` với phạm vi và giới hạn bộ đệm rõ ràng. |
| Có sẵn một Observable nguồn và muốn nhiều consumer cùng nhận dữ liệu, kể cả consumer đăng ký sau | `shareReplay` trên Observable nguồn. |
| Chỉ cần giá trị state hiện hành trong một component | `signal()` hoặc một cơ chế trạng thái hiện hành thích hợp. |
| Thao tác tìm kiếm chỉ kết quả **truy vấn mới nhất** có hiệu lực | `switchMap`/luồng điều phối yêu cầu; việc replay không thay thế hủy yêu cầu cũ. |

**Không dùng ReplaySubject như một cách ngẫu nhiên để bọc HTTP:**

```ts
// Mẫu khó quản lý vòng đời: tự subscribe và đẩy kết quả vào Subject.
const cache = new ReplaySubject<Product[]>(1);
http.get<Product[]>('/api/products').subscribe(cache);
```

Mã trên nối nguồn với một Subject bằng subscription ngầm mà không nêu rõ ai hủy, khi nào tải lại, xử lý lỗi/complete ra sao. Nếu chỉ cần chia sẻ kết quả của Observable đã có, `shareReplay` thường biểu diễn đúng ý định hơn. Nếu chủ động quản lý cache có cập nhật từng phần, invalidation, phiên người dùng hoặc nhiều nguồn dữ liệu, cần thiết kế cơ chế quản lý trạng thái tường minh.

## 9. Các giới hạn bộ nhớ và vòng đời cần hiểu đúng

### Giới hạn giá trị không có nghĩa tự hủy Subject

`ReplaySubject(5, 30_000)` giữ khả năng phát lại không quá năm giá trị còn trong cửa sổ thời gian. Nó **không** có nghĩa:

- Subject bị `complete()` sau 30 giây.
- Subscription hiện tại tự `unsubscribe()` sau 30 giây.
- Mọi màn hình đã nhận giá trị đều tự xóa giá trị đó.
- Có một tiến trình chạy định kỳ chỉ để xóa bộ đệm đúng tại thời điểm hết hạn.
- Những object từng được component/service khác giữ tham chiếu đều được giải phóng.

RxJS cắt tỉa bộ đệm khi xử lý giá trị mới hoặc subscription mới; việc hết hạn chỉ đảm bảo các giá trị cũ không còn được replay ở thời điểm đánh giá. Khi không có hoạt động, dữ liệu hết hạn có thể vẫn còn trong cấu trúc lưu trữ cho tới lần cắt tỉa tiếp theo hoặc khi chính Subject không còn được tham chiếu. Nếu cần hạn lưu giữ bộ nhớ nghiêm ngặt theo đồng hồ, hãy thiết kế cơ chế dọn riêng.

### Lựa chọn bufferSize theo đặc tính dữ liệu

Ví dụ các lựa chọn giả định:

| Nguồn | Gợi ý giới hạn | Lý do |
| --- | --- | --- |
| Trạng thái đồng bộ cuối cùng từ sự kiện | `bufferSize = 1`, thời gian tùy nhu cầu | Subscriber mới chỉ cần bản cập nhật mới nhất. |
| Thông báo nhỏ để người dùng mở menu sau đó | `bufferSize = 5`, `windowTime = 30_000` | Giới hạn số và độ tuổi thông báo. |
| Số đo cảm biến phát 100 lần/giây | `bufferSize` rất nhỏ hoặc chỉ lấy mẫu mới nhất | 1.000 giá trị có thể chỉ đại diện cho 10 giây nhưng vẫn tiêu thụ bộ nhớ và gây burst replay. |
| Danh sách object lớn hoặc dữ liệu nhạy cảm | Cân nhắc không replay hoặc lưu thông tin rút gọn | Giới hạn N không ngăn một object riêng lẻ rất lớn bị giữ lại. |

Các con số là **minh họa thiết kế**, không phải mặc định tối ưu cho mọi dự án. Nếu một subscriber đến muộn chỉ cần *trạng thái hiện hành*, hãy cân nhắc Signals/BehaviorSubject hoặc nguồn state chuẩn hóa. Nếu nghiệp vụ đòi lịch sử đầy đủ, dài hạn và truy vấn theo người dùng, một cơ chế lưu trữ chuyên dụng thường hợp lý hơn bộ đệm trong bộ nhớ.

### Multicast và quản lý quyền sở hữu

Service nên giữ Subject ở chế độ `private` và công khai `asObservable()`. Điều này giúp các component không thể vô tình gọi `next()`, `error()` hoặc `complete()` lên luồng chung.

Khi dùng service `providedIn: 'root'`, vòng đời service thường kéo dài theo ứng dụng. Điều đó làm chính sách bộ đệm đặc biệt quan trọng: việc component dùng `async` pipe và hủy đăng ký đúng vòng đời **không xóa ReplaySubject của service**.

Nếu Subject chứa dữ liệu riêng theo người dùng, cần thiết kế rõ hành vi khi đổi tài khoản/đăng xuất. Một ReplaySubject được tái sử dụng không tự biết ranh giới phiên. Việc giới hạn `windowTime` không thay thế logic hủy lịch sử khi chuyển người dùng hoặc xóa dữ liệu theo nghiệp vụ.

## 10. Kiểm thử số lượng và thời gian bằng đồng hồ giả

Kiểm thử thời gian bằng `setTimeout` thật khiến test chậm và dễ sai do thời gian chạy của máy. Đối với kiểm thử logic replay, có thể truyền một đối tượng cung cấp `now()` làm tham số thứ ba cho `ReplaySubject` (RxJS 7).

### Test có thể chạy bằng Jasmine hoặc Jest

```ts
import { ReplaySubject } from 'rxjs';

describe('ReplaySubject giới hạn theo số lượng và thời gian', () => {
  it('replay hai giá trị mới nhất còn trong 1000 ms', () => {
    let nowMs = 0;
    const clock = { now: () => nowMs };

    const events$ = new ReplaySubject<string>(2, 1_000, clock);
    events$.next('A'); // t = 0

    nowMs = 200;
    events$.next('B');

    nowMs = 500;
    events$.next('C'); // A bị loại vì bufferSize = 2

    nowMs = 600;
    const first: string[] = [];
    const sub1 = events$.subscribe(value => first.push(value));
    expect(first).toEqual(['B', 'C']);
    sub1.unsubscribe();

    nowMs = 1_250;
    const second: string[] = [];
    const sub2 = events$.subscribe(value => second.push(value));
    expect(second).toEqual(['C']); // B hết hạn ở t = 1200
    sub2.unsubscribe();

    nowMs = 1_600;
    const third: string[] = [];
    const sub3 = events$.subscribe(value => third.push(value));
    expect(third).toEqual([]); // C hết hạn ở t = 1500

    events$.next('D');
    expect(third).toEqual(['D']); // nhận trực tiếp giá trị mới
    sub3.unsubscribe();
  });

  it('replay dữ liệu còn giữ rồi báo complete', () => {
    const events$ = new ReplaySubject<number>(2);
    events$.next(1);
    events$.next(2);
    events$.next(3);
    events$.complete();

    const received: string[] = [];
    events$.subscribe({
      next: value => received.push(String(value)),
      complete: () => received.push('complete'),
    });

    expect(received).toEqual(['2', '3', 'complete']);
  });
});
```

Các ca đầu tiên chứng minh đồng thời:

1. Giới hạn số lượng loại A khi có giá trị C.
2. Cửa sổ thời gian loại B ở `t = 1.250 ms` dù chỉ còn hai giá trị được tính.
3. Ở `t = 1.600 ms` không còn giá trị lịch sử, nhưng subscriber vẫn có thể nhận D khi producer tiếp tục `next()`.
4. Subscriber tự `unsubscribe()` không ảnh hưởng tới việc một subscriber mới có thể đăng ký và nhận dữ liệu từ Subject chung.

Trong môi trường Angular có `TestBed`, có thể bổ sung test tạo/hủy component để xác minh `async` pipe không còn cập nhật vào component sau khi hủy. Với các dòng dữ liệu mà thứ tự phát liên quan đến yêu cầu HTTP, hãy dùng HTTP test backend hoặc `TestScheduler` để kiểm soát thời gian thay vì suy luận từ độ trễ mạng ngẫu nhiên.

### Các ca biên nên xét

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Subject chưa gọi `next()` | Subscriber mới không nhận giá trị, trừ khi producer phát tiếp. |
| `bufferSize = 1`, phát nhiều giá trị | Chỉ giá trị mới nhất còn hiệu lực được replay. |
| `bufferSize = 3`, chỉ phát 2 giá trị | Replay cả 2 giá trị nếu chưa hết hạn. |
| Giá trị ở đúng biên hết hạn theo đồng hồ | Bị xem là hết hạn ở ngưỡng; test nên dùng thời điểm rõ ràng quanh ngưỡng. |
| Có subscriber trước khi phát | Subscriber nhận giá trị trực tiếp; lịch sử chủ yếu hữu ích cho người đăng ký sau. |
| Producer `complete()` | Subscriber muộn nhận giá trị còn hiệu lực rồi `complete`. |
| Producer `error(err)` | Subscriber muộn nhận giá trị còn hiệu lực rồi lỗi. |
| Subscriber đầu tiên `unsubscribe()` | Các subscriber khác vẫn hoạt động; Subject không tự kết thúc. |
| Component bị destroy | Subscription của component đóng; service và buffer có vòng đời riêng. |

Không chỉ kiểm thử kết quả mảng. Nếu một giá trị cũ có thể kích hoạt tác dụng phụ, hãy kiểm tra **liệu subscriber đến muộn có vô tình thực hiện lại hành động hay không**. Đây là kiểm thử phù hợp khi chọn ReplaySubject cho một bus sự kiện.

## 11. Bài tập ứng dụng

**Bối cảnh:** Ứng dụng Angular có một service phát sự kiện trạng thái tải dữ liệu của bảng điều khiển. Mỗi sự kiện có `sourceId`, `status` và `createdAt`. Nút “Xem sự kiện gần đây” chỉ mở một popup khi được nhấn; popup cần xem tối đa 4 sự kiện phát trong 20 giây gần nhất, đồng thời tiếp tục nhận sự kiện mới.

**Nhiệm vụ:**

1. Khai báo một `ReplaySubject<DashboardEvent>(4, 20_000)` trong service; giữ nó ở phạm vi `private` và công khai Observable chỉ đọc.
2. Phát 6 sự kiện với thời gian giả lập, rồi chỉ ra khi popup được tạo những sự kiện nào còn trong bộ đệm. Tính theo **cả số lượng lẫn tuổi**, không chỉ một giới hạn.
3. Dùng `async` pipe hoặc `toSignal()` cùng phép tích lũy có giới hạn để hiển thị lịch sử. Giải thích điều gì xảy ra với mục UI đã hiển thị nếu quá 20 giây mà không có phát mới.
4. Viết test với một `clock.now()` giả để kiểm tra subscriber đăng ký trước và sau thời điểm hết hạn.
5. Tạo hai subscriber đồng thời, hủy một subscriber và xác nhận subscriber còn lại vẫn nhận sự kiện tiếp theo.
6. Giải thích vì sao popup lịch sử có thể dùng `ReplaySubject` nhưng nút “Thực thi lại thao tác gửi dữ liệu” không nên nghe một bus có replay mà không có cơ chế kiểm soát thực thi trùng.

**Tự đối chiếu:** Hãy trả lời bốn câu hỏi trước khi hoàn thiện giải pháp:

- Khi không có subscriber nào, Subject có còn giữ giá trị không?
- Khi subscriber mới đến, bộ đệm giới hạn bởi những điều kiện nào?
- Việc `unsubscribe()` ở popup có làm lịch sử trong service biến mất không?
- Nếu muốn mọi sự kiện biến mất khỏi giao diện đúng sau 20 giây, phải xây thêm cơ chế gì?

## 12. Ghi nhớ

1. **ReplaySubject multicast và replay.** Các subscriber hiện tại nhận `next()`; subscriber đến muộn nhận lịch sử còn hợp lệ trước khi nhận dữ liệu mới.
2. **`bufferSize` và `windowTime` là hai giới hạn độc lập được áp dụng đồng thời.** `bufferSize` giới hạn số lượng, `windowTime` giới hạn độ tuổi tại thời điểm replay.
3. **Mặc định không giới hạn có thể giữ dữ liệu lâu và tốn bộ nhớ.** Với nguồn sống lâu, chủ động chọn bộ đệm nhỏ và vòng đời phù hợp.
4. **Hết hạn replay không tự xóa UI hoặc đóng subscription.** Nếu cần TTL thực sự trong danh sách hiển thị, phải thiết kế thêm luồng thời gian và phép lọc.
5. **`ReplaySubject(1)` không thay thế hoàn toàn `BehaviorSubject`.** Một luồng chưa phát có thể không có dữ liệu đồng bộ cho subscriber mới.
6. **`shareReplay` phù hợp để chia sẻ Observable nguồn hiện có; `ReplaySubject` phù hợp khi service chủ động phát sự kiện.** Cả hai đều cần chính sách cache và vô hiệu hóa dữ liệu rõ ràng.
7. **Replay dữ liệu, thận trọng với lệnh có tác dụng phụ.** Giá trị cũ được phát lại có thể khiến consumer thực hiện lại hành động.
8. **Kiểm thử bằng đồng hồ giả và nhiều subscriber.** Đừng dựa vào chờ thời gian thật để xác nhận giới hạn tuổi, và luôn kiểm tra vòng đời consumer riêng với vòng đời Subject.
