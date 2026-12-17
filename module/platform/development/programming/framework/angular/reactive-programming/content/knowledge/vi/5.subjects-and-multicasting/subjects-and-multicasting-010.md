# So sánh Subject, BehaviorSubject và Signal theo nhu cầu sử dụng

Trong Angular, một thao tác có thể đồng thời tạo ra **sự kiện** và làm thay đổi **trạng thái**. Khi người dùng gửi một đơn hàng, ứng dụng cần biết *sự kiện “đơn hàng đã gửi” vừa xảy ra* để phát thông báo; đồng thời, giao diện cần biết *hiện có bao nhiêu đơn hàng đang mở* để cập nhật huy hiệu ở thanh điều hướng. Hai nhu cầu này giống nhau ở chỗ đều “phản ứng với thay đổi”, nhưng không nên được mô hình hóa giống hệt nhau.

Ba công cụ thường được cân nhắc là:

- **`Subject<T>` của RxJS**: điểm phát và nhận các **sự kiện mới**. Subscriber chỉ nhận các lần phát diễn ra từ khi họ bắt đầu lắng nghe.
- **`BehaviorSubject<T>` của RxJS**: một Subject có **giá trị hiện tại bắt buộc được khởi tạo**; subscriber mới nhận ngay giá trị hiện tại trong lúc nguồn còn hoạt động.
- **`Signal<T>` của Angular**: đại diện cho **giá trị trạng thái hiện tại** được đọc đồng bộ bằng `signal()`; Angular tự theo dõi nơi đọc để cập nhật phần giao diện hoặc giá trị suy ra.

Bài này thuộc chương **Subject và multicast** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**, nơi chúng ta tổ chức trạng thái và luồng sự kiện bằng Signals, RxJS và NgRx; phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Mục tiêu không phải chọn một công cụ dùng cho mọi tình huống mà là **phân biệt rõ loại dữ liệu, quyền sở hữu và vòng đời** trước khi triển khai.

Sau khi học, bạn sẽ xác định được nên dùng công cụ nào để: phát sự kiện tức thời, lưu giá trị mới nhất, đưa trạng thái lên template Angular, liên kết Observable và Signal, chia sẻ state giữa các component, và kiểm thử việc subscriber đến trước hoặc sau một lần phát.

## 1. Phân biệt “điều vừa xảy ra” với “giá trị hiện tại”

Hãy trả lời hai câu hỏi khác nhau:

1. **Điều gì vừa xảy ra?** Ví dụ: “Người dùng bấm gửi”, “Kết nối vừa bị ngắt”, “File vừa tải xong”. Một sự kiện chỉ có ý nghĩa ở thời điểm phát sinh; người đăng ký muộn thường không cần nghe lại toàn bộ sự kiện cũ.
2. **Hiện trạng là gì?** Ví dụ: “Giỏ hàng hiện có ba món”, “Chế độ tối đang bật”, “Đơn hàng đang ở trạng thái xử lý”. Component xuất hiện sau vẫn cần biết ngay trạng thái đang có, ngay cả khi nó bỏ lỡ những thay đổi trước đó.

~~~mermaid
flowchart TD
    UI["Người dùng gửi đơn"] --> E["Sự kiện: OrderSubmitted"]
    UI --> S["Trạng thái: openOrderCount"]
    E --> O["Subscriber đang nghe
    phát thông báo / analytics"]
    S --> V["Component mở sau
    phải đọc được số lượng hiện tại"]
    O -. "Subject thích hợp cho sự kiện
    ngắn hạn" .-> E
    V -. "BehaviorSubject hoặc Signal
    thích hợp cho state" .-> S
~~~

Một **sự kiện** có thể làm thay đổi **trạng thái**, nhưng việc ghi nhận sự kiện và việc lưu state là hai trách nhiệm khác nhau. Nếu dùng một `Subject<number>` thuần túy làm nơi giữ số đơn hiện có, component mở sau có thể không biết con số hiện tại. Ngược lại, nếu dùng một Signal làm “hàng đợi sự kiện”, các cập nhật nhanh có thể bị quan sát như giá trị cuối thay vì mỗi sự kiện riêng biệt.

## 2. Bảng so sánh tổng quan

| Tiêu chí | `Subject<T>` | `BehaviorSubject<T>` | Angular `Signal<T>` |
|---|---|---|---|
| Khái niệm chính | Nguồn phát các sự kiện/giá trị đến nhiều subscriber | Subject có **state hiện tại** và phát state đó cho subscriber mới | Giá trị phản ứng hiện tại với phụ thuộc được Angular theo dõi |
| Cách tạo | `new Subject<T>()` | `new BehaviorSubject<T>(initialValue)` | `signal<T>(initialValue)` |
| Có cần giá trị ban đầu? | Không | **Có** | **Có** với writable `signal()` |
| Gửi thay đổi | `next(value)` | `next(value)` | `set(value)` / `update(fn)` |
| Đọc giá trị hiện tại trực tiếp | Không có API current value | `getValue()` / `value`, khi nguồn ở trạng thái phù hợp | Gọi `mySignal()` |
| Subscriber đến muộn | Không nhận các `next` trước đó | Nhận ngay giá trị hiện tại nếu Subject đang hoạt động | Đọc giá trị hiện tại ngay tại thời điểm gọi |
| Nhiều người cùng quan sát | Có, Subject là nguồn **multicast** | Có, do kế thừa Subject | Có nhiều consumer theo dõi **phụ thuộc**, không dùng API subscribe kiểu RxJS |
| `complete` / `error` | Có | Có | Không có kênh complete/error mặc định |
| Có subscription RxJS cần quản lý? | Có | Có | Không khi chỉ đọc Signal; interop/`effect` có vòng đời riêng |
| Toán tử như `debounceTime`, `switchMap` | Dùng trực tiếp qua `pipe(...)` | Dùng trực tiếp qua `pipe(...)` | Dùng `toObservable` hoặc một luồng RxJS khác khi cần |
| Phù hợp nhất | Sự kiện cần truyền cho người đang lắng nghe | Trạng thái đang chia sẻ trong luồng Observable | Trạng thái đồng bộ, dữ liệu suy ra và template Angular |

**Nhấn mạnh:** cả `Subject` lẫn `BehaviorSubject` đều thuộc RxJS và vừa là `Observable` vừa là `Observer` theo cách sử dụng của RxJS. `Signal` thuộc hệ thống phản ứng của Angular; nó không phải một lớp con của `Observable` và không có `next()`/`subscribe()`/`complete()` theo hợp đồng RxJS.

## 3. Subject: truyền sự kiện hiện tại đến nhiều subscriber

`Subject<T>` cho phép nhiều subscriber quan sát **cùng một lần phát** từ nguồn Subject.

~~~typescript
import { Subject } from 'rxjs';

const submitted$ = new Subject<string>();

submitted$.next('order-001'); // Chưa có subscriber -> không ai nhận.

const subscriptionA = submitted$.subscribe((id) => {
  console.log('A:', id);
});

submitted$.next('order-002'); // A nhận order-002.

const subscriptionB = submitted$.subscribe((id) => {
  console.log('B:', id);
});

submitted$.next('order-003');
// A nhận order-003.
// B nhận order-003.

subscriptionA.unsubscribe();
subscriptionB.unsubscribe();
submitted$.complete();
~~~

Lưu ý hai thời điểm:

- `order-001` được gửi **trước khi có người subscribe** nên không có subscriber nào nhận sự kiện đó. `Subject` không lưu lịch sử để phát lại cho người đến muộn.
- Khi A và B cùng subscribe, một lần `next('order-003')` được chuyển đến **cả hai**. Đây là tính chất multicast: nhiều observer cùng nhận sự kiện do một nguồn phát.

Sơ đồ thời gian:

~~~text
Thời gian ------------------------------------------------------->

Subject:     001------002----------003---------004
                 A subscribe ^         A unsubscribe ^
                               B subscribe ^
A nhận:                002----------003
B nhận:                             003---------004

Subscriber đến sau không được phát lại 001 hoặc 002.
~~~

Sơ đồ minh họa quy tắc phát, không phải output của đoạn code phía trên.

### Subject phù hợp với loại dữ liệu nào?

Ví dụ điển hình là một **kênh thông báo sự kiện** mà consumer đang hoạt động có thể phản hồi:

~~~typescript
import { Injectable } from '@angular/core';
import { Subject } from 'rxjs';

export interface OrderSubmittedEvent {
  orderId: string;
  submittedAt: string;
}

@Injectable({ providedIn: 'root' })
export class OrderEvents {
  private readonly submittedSubject =
    new Subject<OrderSubmittedEvent>();

  // Consumer chỉ được đọc và subscribe.
  readonly submitted$ = this.submittedSubject.asObservable();

  notifySubmitted(event: OrderSubmittedEvent): void {
    this.submittedSubject.next(event);
  }
}
~~~

Các component/service đang lắng nghe `submitted$` có thể thực hiện thao tác riêng khi sự kiện mới tới. Service giữ quyền gọi `next()`; bên ngoài chỉ thấy Observable thông qua `asObservable()`, tránh trường hợp consumer tự ý phát sự kiện.

**Giới hạn quan trọng:** Subject không phải message queue có đảm bảo giao nhận. Nếu một consumer được tạo sau lúc `notifySubmitted()`, nó bỏ lỡ sự kiện trước đó. Do đó, **không dùng Subject thuần làm bản ghi nghiệp vụ quan trọng** hoặc cách duy nhất lưu trạng thái mà màn hình mở sau phải truy cập. Sự kiện cần lưu bền vững phải do cơ chế lưu trữ/kiến trúc phù hợp đảm nhiệm.

### Subject phát đồng bộ theo mặc định

Một lần `subject.next(value)` thường gọi các observer hiện đăng ký ngay trong cùng call stack, trừ khi pipeline có toán tử lập lịch bất đồng bộ. Vì thế, một subscriber có logic nặng hoặc có tác động phụ có thể ảnh hưởng đến thời gian xử lý của lần phát. Nếu cần phối hợp thời gian, kết hợp luồng hoặc hủy tác vụ cũ, hãy dùng toán tử RxJS ở đúng nơi và có chính sách xử lý lỗi rõ ràng.

## 4. BehaviorSubject: nguồn sự kiện có giá trị hiện tại

`BehaviorSubject<T>` mở rộng `Subject<T>` bằng cách **giữ một giá trị hiện tại**. Khi tạo, bạn phải truyền giá trị ban đầu. Subscriber mới vào một `BehaviorSubject` đang hoạt động sẽ **nhận ngay giá trị hiện tại**, kể cả nếu chưa có lần gọi `next()` nào.

~~~typescript
import { BehaviorSubject } from 'rxjs';

const count$ = new BehaviorSubject<number>(0);

const subA = count$.subscribe((value) =>
  console.log('A:', value)
);
// A nhận 0 ngay lúc subscribe.

count$.next(1); // A nhận 1.
count$.next(2); // A nhận 2.

const subB = count$.subscribe((value) =>
  console.log('B:', value)
);
// B nhận 2 ngay lúc subscribe, không nhận lại 0 và 1.

count$.next(3); // A và B cùng nhận 3.

console.log(count$.getValue()); // 3.

subA.unsubscribe();
subB.unsubscribe();
count$.complete();
~~~

Điểm khác biệt với Subject thông thường nằm ở **giá trị đầu tiên của subscriber đến muộn**: người đó nhận giá trị hiện tại `2` ngay khi subscribe. Điều này rất hữu ích với bộ lọc chia sẻ, trạng thái đăng nhập, giỏ hàng hoặc số lượng thông báo đang mở.

~~~text
Thời gian -------------------------------------------------------->

BehaviorSubject(0): 0-------1-------2----------3---------|
                      A subscribe ^       B subscribe ^
A nhận:               0-------1-------2----------3
B nhận:                                      2----3
                                B nhận ngay current=2 khi subscribe.
~~~

### Giá trị khởi tạo là quyết định nghiệp vụ

`new BehaviorSubject<User | null>(null)` có thể hợp lệ khi `null` nghĩa là “chưa có người dùng đăng nhập”. Nhưng **“chưa tải thông tin người dùng”** và **“đã tải nhưng không có người dùng”** là hai trạng thái khác nhau. Gộp chúng thành `null` có thể khiến UI hiểu sai.

Khi cần phân biệt tải/chưa tải/lỗi, hãy dùng kiểu trạng thái rõ ràng:

~~~typescript
interface User {
  id: string;
  name: string;
}

type SessionState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'authenticated'; user: User }
  | { status: 'anonymous' }
  | { status: 'error'; message: string };

const session$ = new BehaviorSubject<SessionState>({
  status: 'idle',
});

session$.next({ status: 'loading' });
// Sau khi API trả kết quả:
// session$.next({ status: 'authenticated', user: { id: 'u1', name: 'An' } });
~~~

Giá trị ban đầu cần **có ý nghĩa**, không chọn tùy tiện chỉ để thỏa constructor. Nếu chưa có giá trị đầu tiên có ý nghĩa và cũng không muốn seed giả, có thể cân nhắc `ReplaySubject(1)` hoặc một pipeline Observable phù hợp; tuy nhiên, `ReplaySubject(1)` không có hợp đồng “cần giá trị khởi tạo” như BehaviorSubject.

### Không phải kho lịch sử

BehaviorSubject chỉ giữ **giá trị mới nhất**, không lưu danh sách toàn bộ giá trị từng phát. Nếu subscriber đến sau lúc state biến đổi 0 → 1 → 2, nó nhận `2` và các cập nhật tương lai; nó không được phát lại `0` và `1`. Nếu cần nhật ký sự kiện hay audit, phải xây hệ thống ghi log hoặc state history riêng.

### Lưu ý về completion và error

Khi Subject đang hoạt động, subscriber mới nhận current value. Nhưng **sau khi `BehaviorSubject` đã `complete()`**, subscriber mới thường nhận thông báo complete mà **không được phát lại giá trị cuối như một subscriber đến trong lúc hoạt động**. Sau `error()`, subscriber mới nhận lỗi. Nếu yêu cầu là phát lại giá trị cuối cho người đến muộn cả sau khi nguồn kết thúc, hãy xem xét `ReplaySubject(1)` hoặc thiết kế cache riêng.

Không gọi `complete()`/`error()` lên một state service có vòng đời dài chỉ để biểu diễn “tải xong” hay “API lỗi”. Làm vậy có thể **đóng luôn kênh cập nhật state**. Nên dùng trạng thái `success/error` như dữ liệu `next(...)`, và chỉ hoàn tất Subject khi vòng đời nguồn thật sự chấm dứt.

## 5. Signal: giá trị hiện tại và phụ thuộc phản ứng của Angular

Angular `signal()` tạo một **WritableSignal**. Đọc bằng cách gọi hàm; ghi qua `set()` hoặc `update()`. `computed()` suy ra giá trị từ một hoặc nhiều Signal khác, tự theo dõi phụ thuộc.

~~~typescript
import { computed, signal } from '@angular/core';

const openOrders = signal(0);
const hasOpenOrders = computed(() => openOrders() > 0);
const badgeText = computed(() =>
  hasOpenOrders() ? String(openOrders()) : 'Không có đơn mới'
);

console.log(openOrders());   // 0.
console.log(badgeText());    // "Không có đơn mới".

openOrders.set(2);

console.log(openOrders());   // 2.
console.log(badgeText());    // "2".

openOrders.update((current) => current + 1);
console.log(badgeText());    // "3".
~~~

Một Signal là **giá trị có thể đọc tại thời điểm hiện tại**, không cần thực hiện `subscribe()` chỉ để đọc. Trong template, Angular biết những Signal nào đã được đọc và cập nhật phần hiển thị phụ thuộc khi dữ liệu thay đổi:

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-order-counter',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="addOrder()">Thêm đơn</button>
    <button type="button" (click)="closeOrder()">Đóng một đơn</button>

    <p>Đang mở: {{ openOrders() }}</p>
    <p>{{ label() }}</p>
  `,
})
export class OrderCounterComponent {
  readonly openOrders = signal(0);

  readonly label = computed(() =>
    this.openOrders() === 0
      ? 'Đã xử lý hết đơn'
      : 'Còn đơn cần xử lý'
  );

  addOrder(): void {
    this.openOrders.update((count) => count + 1);
  }

  closeOrder(): void {
    this.openOrders.update((count) => Math.max(0, count - 1));
  }
}
~~~

`computed` là giá trị suy ra theo phụ thuộc, không phải nơi chủ động gọi API. Nó được tính khi cần đọc và có cơ chế ghi nhớ giá trị theo thay đổi phụ thuộc. Nếu việc ghi số đơn làm thay đổi nội dung `label()`, không cần tạo thêm một biến mutable rồi tự đồng bộ.

### Signal không thay thế luồng sự kiện

Signal **không có** `next()`, `complete()` hay kênh `error()` kiểu RxJS. Khi hai lần `set()` diễn ra nhanh, consumer chỉ đọc giá trị hiện tại có thể thấy **giá trị cuối cùng**. Cơ chế `effect()` của Angular được lập lịch để chạy cùng quá trình change detection và không phải bảo đảm gọi từng sự kiện `set()` theo kiểu nhật ký. Vì vậy, **đừng dùng Signal đơn lẻ như hàng đợi sự kiện cần xử lý đủ từng mục**.

Để biểu diễn lỗi/tải/thành công trong Signal, thường mô hình hóa thành **dữ liệu**:

~~~typescript
type LoadState<T> =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; value: T }
  | { status: 'error'; message: string };

const orderList = signal<LoadState<string[]>>({ status: 'idle' });

orderList.set({ status: 'loading' });
orderList.set({ status: 'success', value: ['O-1', 'O-2'] });
~~~

### Đọc và ghi có chủ sở hữu rõ ràng

Trong một service, nên giữ writable Signal ở chế độ private, chỉ công khai Signal chỉ đọc:

~~~typescript
import { Injectable, computed, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class OpenOrderState {
  private readonly countState = signal(0);

  readonly count = this.countState.asReadonly();
  readonly hasOpenOrders = computed(() => this.count() > 0);

  addOne(): void {
    this.countState.update((count) => count + 1);
  }

  closeOne(): void {
    this.countState.update((count) => Math.max(0, count - 1));
  }
}
~~~

`asReadonly()` ngăn consumer gọi `set()/update()` trực tiếp trên API được công khai. Nhưng đó là **readonly ở cấp Signal**, không phải deep freeze dữ liệu: object hoặc mảng bên trong vẫn có thể bị đột biến qua tham chiếu nếu không kiểm soát. Luôn cập nhật state phức tạp theo hướng bất biến để giữ phụ thuộc rõ ràng.

## 6. Cùng một nhu cầu: state chia sẻ bằng BehaviorSubject hoặc Signal

Giả sử badge “Đơn đang mở” nằm ở thanh điều hướng, còn chức năng tạo/đóng đơn nằm ở nhiều trang. Khi một trang tăng số đơn, badge ở trang khác phải nhận **giá trị hiện tại** ngay cả khi nó vừa được tạo sau đó.

Có ít nhất hai cách hợp lệ, tùy lớp tiêu thụ hiện tại của ứng dụng. **Chọn một nơi sở hữu trạng thái**; hai đoạn service sau là **hai phương án thay thế**, không nên chạy song song như hai nguồn chân lý cho cùng con số.

### Phương án A: service BehaviorSubject

~~~typescript
import { Injectable } from '@angular/core';
import { BehaviorSubject, distinctUntilChanged } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class OrderCountRxService {
  private readonly countSubject = new BehaviorSubject<number>(0);

  readonly count$ = this.countSubject.asObservable().pipe(
    distinctUntilChanged()
  );

  addOne(): void {
    this.countSubject.next(this.countSubject.getValue() + 1);
  }

  closeOne(): void {
    const current = this.countSubject.getValue();
    this.countSubject.next(Math.max(0, current - 1));
  }
}
~~~

Một component có thể hiển thị qua `AsyncPipe`:

~~~typescript
import { AsyncPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { OrderCountRxService } from './order-count-rx.service';

@Component({
  selector: 'app-rx-order-badge',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<span>Đơn đang mở: {{ orders.count$ | async }}</span>`,
})
export class RxOrderBadgeComponent {
  readonly orders = inject(OrderCountRxService);
}
~~~

`AsyncPipe` subscribe/unsubscribe theo vòng đời view. Khi badge được tạo muộn, BehaviorSubject ngay lập tức gửi current value. `distinctUntilChanged()` tránh chuyển tiếp các giá trị liên tiếp bằng nhau, rất hữu ích nếu state được cập nhật lặp lại; mặc định nó so sánh bằng `===`, nên với object/mảng cần chú ý tham chiếu hoặc hàm so sánh phù hợp.

### Phương án B: service dùng Angular Signals

~~~typescript
import { Injectable, computed, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class OrderCountSignalService {
  private readonly countState = signal(0);

  readonly count = this.countState.asReadonly();
  readonly badgeText = computed(() => String(this.count()));

  addOne(): void {
    this.countState.update((current) => current + 1);
  }

  closeOne(): void {
    this.countState.update((current) => Math.max(0, current - 1));
  }
}
~~~

Đọc trực tiếp trong component:

~~~typescript
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { OrderCountSignalService } from './order-count-signal.service';

@Component({
  selector: 'app-signal-order-badge',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<span>Đơn đang mở: {{ orders.count() }}</span>`,
})
export class SignalOrderBadgeComponent {
  readonly orders = inject(OrderCountSignalService);
}
~~~

Không cần tạo subscription RxJS cho lượt đọc `orders.count()`. Với service `providedIn: 'root'`, các component dùng cùng một instance trong injector ứng dụng; nếu cung cấp service ở `providers` của từng component, mỗi instance có state riêng. **Phạm vi dependency injection quyết định phạm vi chia sẻ**, không phải chỉ tên “Subject” hay “Signal”.

### Phương án nào tốt hơn?

- Nếu state đang phục vụ các pipeline RxJS phức tạp hoặc ứng dụng hiện có nhiều consumer Observable, `BehaviorSubject` là lựa chọn tự nhiên và dễ tích hợp.
- Nếu cần một giá trị trạng thái đồng bộ cho template Angular cùng nhiều dữ liệu `computed`, Signal thường đơn giản hơn.
- Nếu cần đồng thời cả hai API, nên **chỉ định nguồn sở hữu duy nhất**, rồi chuyển đổi sang kiểu còn lại tại ranh giới tiêu thụ. Tránh giữ một BehaviorSubject và một writable Signal độc lập để cập nhật thủ công cùng con số.

## 7. Multicast, hot/cold và vì sao không phải cứ có Subject là cache

Trong RxJS, các nguồn **cold** thường bắt đầu công việc riêng cho mỗi subscription; một `HttpClient.get()` thông thường là ví dụ: hai lần subscribe có thể tạo **hai HTTP request**. Một `Subject` là nguồn **hot/multicast**: nhiều subscriber quan sát những giá trị mà cùng một đối tượng Subject phát.

~~~mermaid
flowchart TD
    A["Nguồn cold: HTTP / request"] -->|"subscribe A"| B["Request riêng A"]
    A -->|"subscribe B"| C["Request riêng B"]

    S["Nguồn hot: Subject"] -->|"next(value)"| X["Một lần phát"]
    X --> OA["Subscriber A"]
    X --> OB["Subscriber B"]

    H["BehaviorSubject"] -->|"current value"| L["Subscriber mới"]
    G["Signal"] -->|"đọc trạng thái"| V["Template / computed"]
~~~

Điểm cần phân biệt:

- **Subject** không tự phát request HTTP, không lưu cache và không phát lại dữ liệu cũ cho subscriber đến muộn.
- **BehaviorSubject** phát giá trị hiện tại khi subscriber mới đến, nhưng việc có hay không **chạy lại HTTP** vẫn phụ thuộc vào code lấy dữ liệu.
- **Signal** cung cấp state hiện tại cho những nơi đọc nó; bản thân Signal không quy định chính sách tải, refresh hoặc cache server.
- **`shareReplay(...)`** là toán tử RxJS có thể chia sẻ một subscription nguồn và giữ lại một số giá trị để phát cho subscriber sau. Đây là cơ chế khác với việc bạn tự tạo một BehaviorSubject làm state store.

Ví dụ có hai điểm tiêu thụ cùng gọi một cold HTTP Observable:

~~~typescript
import { HttpClient } from '@angular/common/http';
import { shareReplay } from 'rxjs';

interface Account {
  id: string;
  email: string;
}

// Giả định http đã được inject, và cùng một account$ được tái sử dụng:
const account$ = http.get<Account>('/api/account').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
~~~

`shareReplay` có thể giúp nhiều subscriber dùng cùng lần tải đang diễn ra và nhận lại giá trị đã cache. Tuy nhiên, chính sách cache/refresh, xử lý lỗi, refCount và vòng đời của service cần được xác định theo nghiệp vụ. **Không thay thế mọi Observable HTTP bằng BehaviorSubject hoặc `shareReplay(1)` theo thói quen.**

Một khác biệt tinh tế: nếu subscribe riêng vào `subject$.pipe(switchMap(...))` ở hai nơi, mỗi subscriber vẫn có **pipeline biến đổi riêng**; một sự kiện nguồn có thể tạo hai lời gọi API ở hai pipeline. Multicast ở **đầu nguồn** không tự đồng nghĩa tất cả tác động phụ phía sau đã được chia sẻ.

## 8. Liên thông RxJS và Signals: chỉ có một nguồn chân lý

Angular có các tiện ích trong `@angular/core/rxjs-interop` để đưa Observable vào thế giới Signals và ngược lại.

### Từ BehaviorSubject sang Signal với `toSignal`

Nếu nguồn là BehaviorSubject đang hoạt động, nó phát giá trị hiện tại **đồng bộ khi subscribe**. Có thể dùng `requireSync: true`:

~~~typescript
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { OrderCountRxService } from './order-count-rx.service';

@Component({
  selector: 'app-rx-state-as-signal',
  standalone: true,
  template: `<span>Đơn đang mở: {{ count() }}</span>`,
})
export class RxStateAsSignalComponent {
  private readonly service = inject(OrderCountRxService);

  readonly count = toSignal(this.service.count$, {
    requireSync: true,
  });
}
~~~

Ở đây `count()` có kiểu `number`, không cần thêm `undefined` ban đầu, vì BehaviorSubject đảm bảo phát ngay trong subscription. **Chỉ dùng `requireSync: true` khi có bảo đảm thực tế**. Một `Subject` trống hoặc `HttpClient.get()` bất đồng bộ không thỏa điều kiện này.

Với Observable chưa chắc phát ngay, cung cấp giá trị khởi tạo hoặc xử lý `undefined`:

~~~typescript
// Giả định changes$ là Observable<number> có thể phát muộn.
const value = toSignal(changes$, { initialValue: 0 });
~~~

`toSignal` subscribe vào Observable ngay khi được tạo, và thông thường tự dọn subscription theo injection context sở hữu nó. Không gọi `toSignal` nhiều lần trên cùng nguồn ở mỗi lần render hoặc trong hàm gọi từ template; mỗi lần tạo có thể tạo subscription mới. Nếu nguồn báo `error` mà chưa được chuyển thành dữ liệu trạng thái, việc đọc Signal kết quả có thể ném lỗi; hãy xử lý lỗi trong luồng RxJS hoặc mô hình hóa thành `LoadState`.

### Từ Signal sang Observable với `toObservable`

Khi cần dùng `debounceTime`, `switchMap` hoặc các toán tử điều phối theo thời gian, chuyển Signal thành Observable:

~~~typescript
import { Component, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

interface Product {
  id: number;
  name: string;
}

type SearchState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; items: Product[] }
  | { status: 'error'; message: string };

@Component({
  selector: 'app-product-search',
  standalone: true,
  template: `
    <input
      type="search"
      [value]="query()"
      (input)="changeQuery($event)"
      aria-label="Tìm sản phẩm"
    />
    @switch (result().status) {
      @case ('idle') { <p>Nhập từ khóa để bắt đầu.</p> }
      @case ('loading') { <p>Đang tải...</p> }
      @case ('success') { <p>Đã tải kết quả.</p> }
      @case ('error') { <p>Không thể tải dữ liệu.</p> }
    }
  `,
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);

  readonly query = signal('');

  readonly result = toSignal(
    toObservable(this.query).pipe(
      map((query) => query.trim()),
      debounceTime(250),
      distinctUntilChanged(),
      switchMap((query) => {
        if (query.length === 0) {
          return of<SearchState>({ status: 'idle' });
        }

        return this.http.get<Product[]>('/api/products', {
          params: { q: query },
        }).pipe(
          map((items): SearchState => ({
            status: 'success',
            items,
          })),
          // startWith đặt bên trong request để báo loading khi request bắt đầu.
          startWith({ status: 'loading' } as SearchState),
          catchError(() =>
            of<SearchState>({
              status: 'error',
              message: 'Tải sản phẩm thất bại.',
            })
          )
        );
      })
    ),
    { initialValue: { status: 'idle' } as SearchState }
  );

  changeQuery(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }
}
~~~

Giả định backend cung cấp `GET /api/products?q=...` trả mảng sản phẩm; ứng dụng cần cấu hình `provideHttpClient()`. Điểm quan trọng trong ví dụ là **Signal sở hữu từ khóa**, **RxJS điều phối request**, **Signal kết quả giữ state mới nhất để template đọc**. Không cần đồng thời đặt thêm một BehaviorSubject writable cho cùng từ khóa hoặc kết quả.

**Lưu ý về thời gian:** `toObservable(signal)` dùng cơ chế effect để đưa giá trị Signal vào luồng RxJS. Các cập nhật Signal liên tiếp trước khi Angular ổn định có thể được gộp thành giá trị cuối; nó không phải kênh ghi lại từng lần `set()`. Đồng thời, `switchMap` chỉ hủy request cũ khi từ khóa mới đi đến toán tử, tức sau `debounceTime` trong ví dụ; nếu phải ẩn ngay dữ liệu cũ khi bắt đầu gõ, cần chính sách trạng thái bổ sung.

## 9. Vòng đời, completion và error khác nhau thế nào?

### Subject và BehaviorSubject

Với RxJS:

- `subscribe()` tạo một quan hệ lắng nghe. Consumer thường phải quản lý teardown, trừ khi nguồn tự complete/error hoặc dùng cơ chế Angular như `AsyncPipe`/`takeUntilDestroyed()`.
- `next()` phát dữ liệu. Cả Subject và BehaviorSubject có thể phát liên tục mà **không tự complete**.
- `complete()` đóng kênh bình thường; `error()` đóng kênh do lỗi. Một lần đóng kênh không có nghĩa là chỉ “state hiện tại đã hoàn tất tải”.
- Sau `unsubscribe()` từ một consumer, consumer đó không còn nhận `next`, nhưng các consumer khác vẫn có thể tiếp tục nếu nguồn còn hoạt động.

### Signal

Signal không có subscription RxJS được tạo **chỉ bởi thao tác đọc `count()`**. Angular tự theo dõi phụ thuộc của template/`computed`. `effect()` có vòng đời gắn với ngữ cảnh tạo và được dọn tương ứng; không nên dùng `effect()` chỉ để sao chép liên tục một giá trị sang một writable Signal khác khi có thể dùng `computed()`.

### Trong Angular, chọn cách tiêu thụ phù hợp

| Mục đích | Cách thường dùng | Ai quản lý vòng đời |
|---|---|---|
| Render một Observable trên template | `AsyncPipe` | Angular tự subscribe/unsubscribe cùng view |
| Biến Observable thành Signal | `toSignal(...)` | Theo injection context mặc định |
| Side effect thật sự cần `subscribe()` trong component | `pipe(takeUntilDestroyed(...)).subscribe(...)` | Angular dọn khi component bị hủy |
| Render một Signal | `{{ count() }}` | Theo dõi phụ thuộc của Angular, không tạo subscription RxJS thủ công |
| Gửi sự kiện một lần | `subject.next(event)` | Chủ sở hữu nguồn quản lý việc phát; consumer quản lý teardown |
| Cập nhật state | `behaviorSubject.next(state)` hoặc `signal.set(state)` | Service/store giữ quyền cập nhật |

Với service `providedIn: 'root'`, một Subject có thể sống suốt vòng đời ứng dụng. Điều đó **không mặc nhiên là memory leak**. Rò rỉ xuất hiện khi các subscription hoặc tài nguyên vẫn được giữ dù consumer không còn cần; vì vậy hãy gắn vòng đời với nơi tiêu thụ thật sự.

### Tương tác với request HTTP

Một `HttpClient.get()` thường là Observable cold, phát một body response rồi complete. Khi một lần phát từ Subject kích hoạt `switchMap(() => http.get(...))`, điều quan trọng là **ngữ nghĩa toán tử**:

- `switchMap` hủy subscription của request cũ khi sự kiện mới đến; hợp với tìm kiếm chỉ cần kết quả mới nhất.
- `concatMap` xếp hàng; hợp với thao tác cần giữ thứ tự.
- `exhaustMap` bỏ qua lần kích hoạt tiếp theo cho đến khi công việc trước xong; thường hữu ích với nút gửi tránh double submit.
- `mergeMap` có thể chạy song song; hợp với thao tác độc lập.

Unsubscribe HTTP thường khiến Angular cố gắng hủy request ở phía client nhưng không đảm bảo server ngừng xử lý lệnh đã nhận. Các thao tác ghi dữ liệu quan trọng cần thêm quy tắc chống trùng và nhất quán ở backend.

## 10. Tránh đột biến state và các cập nhật dư thừa

Khi dùng `BehaviorSubject<State>` hoặc `Signal<State>` với object/mảng, nên tạo **tham chiếu mới**:

~~~typescript
import { BehaviorSubject } from 'rxjs';
import { signal } from '@angular/core';

interface Todo {
  id: string;
  done: boolean;
}

const todos$ = new BehaviorSubject<Todo[]>([]);
const todos = signal<Todo[]>([]);

const newTodo: Todo = { id: 't1', done: false };

// BehaviorSubject: phát một mảng mới.
todos$.next([...todos$.getValue(), newTodo]);

// Signal: cập nhật một mảng mới.
todos.update((current) => [...current, newTodo]);
~~~

Tránh các cách như `todos().push(newTodo)` hoặc `todos$.getValue().push(newTodo)` rồi kỳ vọng cơ chế theo dõi thay đổi hoạt động đúng. `BehaviorSubject` phát khi gọi `next`, nhưng việc tái sử dụng tham chiếu có thể bị `distinctUntilChanged` hoặc các lớp memoization chặn; Signal mặc định xét tính bằng nhau theo tham chiếu/`Object.is`, nên đột biến tại chỗ có thể không được phát hiện.

Cũng cần phân biệt **duplicate state** với **repeated event**. Một sự kiện “người dùng bấm nút” có thể hợp lệ khi xảy ra hai lần y hệt nhau; dùng `distinctUntilChanged` một cách máy móc trên stream sự kiện có thể vô tình loại bỏ lần bấm thứ hai. Với state, việc bỏ qua giá trị liên tiếp bằng nhau thường là điều mong muốn.

## 11. Liên hệ NgRx: khi cần quy tắc cập nhật trạng thái

Với một hoặc vài component, service dùng BehaviorSubject hay Signal thường là đủ. Khi nhiều tính năng cùng thay đổi state, ứng dụng có thể cần:

- **Nguồn state tập trung** và quyền cập nhật được quản lý rõ.
- **Action nghiệp vụ**, reducer hoặc method riêng để diễn đạt nguyên nhân thay đổi.
- **Selector/computed** cho các dữ liệu suy ra.
- **Effect/RxJS** để gọi API, xử lý lỗi, hủy request cũ và phối hợp luồng bất đồng bộ.

NgRx hỗ trợ nhiều cách tổ chức:

1. **`@ngrx/store`**: state thay đổi qua action và reducer; consumer đọc bằng `store.select(...)` hoặc `store.selectSignal(...)`. Selector Observable có tính “phát state mới” nhưng quyền cập nhật được quyết định bởi Store.
2. **`@ngrx/signals` SignalStore**: đóng gói state, computed và các method dựa trên Signals; có thể tích hợp RxJS cho luồng bất đồng bộ.

Không nên diễn giải NgRx đơn giản là “một BehaviorSubject lớn” hoặc “một Signal lớn”. Phần có giá trị của NgRx là **quy ước về quyền sở hữu, cập nhật và kiểm thử state**. Sự kiện nghiệp vụ cần lưu vết có thể được mô hình hóa bằng action; state hiển thị được đọc qua selector/Signal; một Subject tự do phát khắp ứng dụng không thay thế những quy ước đó.

## 12. Ma trận quyết định khi lựa chọn

| Tình huống cụ thể | Lựa chọn gợi ý | Giải thích |
|---|---|---|
| Một nút gửi yêu cầu phát sự kiện để consumer hiện có phản hồi | `Subject<Event>` | Consumer đến muộn không cần nhận lại sự kiện đã qua |
| Bộ đếm đơn hàng được nhiều component RxJS cùng theo dõi | `BehaviorSubject<number>` trong service | Có current value, subscriber mới nhận ngay |
| Bộ đếm hoặc trạng thái tab trong component Angular | `signal()` + `computed()` | Đọc đồng bộ trên template, không cần tự subscribe |
| Service Angular chia sẻ state và nhiều computed cho template | Signal readonly qua service | Rõ nguồn dữ liệu, thuận tiện cho Angular |
| Muốn dùng một BehaviorSubject sẵn có trong template Signals | `toSignal(source$, { requireSync: true })` nếu bảo đảm sync | Chuyển tại ranh giới, giữ nguyên chủ sở hữu |
| Chỉ có Signal nhưng cần debounce và hủy HTTP cũ | `toObservable(signal)` + toán tử RxJS | Phân biệt state hiện tại và công việc theo thời gian |
| Muốn nhớ một giá trị cuối cho subscriber đến sau mà không có seed ban đầu | Cân nhắc `ReplaySubject(1)` | Không bắt buộc initialValue, khác BehaviorSubject |
| Muốn nhiều subscriber dùng chung một HTTP request/cache | `shareReplay(...)` hoặc caching service có chủ đích | Vấn đề là chia sẻ subscription và dữ liệu, không phải event bus |
| Nhiều route có quyền cập nhật cùng dữ liệu nghiệp vụ phức tạp | NgRx Store/SignalStore khi đủ nhu cầu | Quy tắc cập nhật và selectors rõ ràng |
| Cần xử lý mọi sự kiện bấm, kể cả các sự kiện giống nhau | Subject hoặc nguồn RxJS tương ứng | Không loại bỏ sự kiện hợp lệ chỉ vì cùng payload |

Câu hỏi thực hành nhanh là: **Consumer xuất hiện muộn cần nhận ngay giá trị hiện tại, hay chỉ nhận sự kiện xảy ra từ lúc nó lắng nghe?** Nếu cần current state, nghiêng về BehaviorSubject hoặc Signal; nếu cần sự kiện mới, nghiêng về Subject. Sau đó xét tiếp: state có cần các toán tử RxJS không, được dùng trong template Angular ra sao, và phạm vi sở hữu là component hay toàn ứng dụng.

## 13. Những nhầm lẫn thường gặp

| Triệu chứng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Component mở sau không hiển thị tổng đơn hiện có | Dùng `Subject<number>` cho state; sự kiện cũ đã mất | Dùng BehaviorSubject/Signal hoặc đọc state từ Store |
| UI hiển thị “không đăng nhập” trước khi API kiểm tra phiên | Khởi tạo BehaviorSubject bằng `null` mà không phân biệt chưa tải | Dùng union state `idle/loading/authenticated/anonymous/error` |
| Một sự kiện bấm hai lần chỉ xử lý một lần | Dùng `distinctUntilChanged` trên event stream | Chỉ khử trùng sự kiện nếu nghiệp vụ thực sự yêu cầu |
| Sau một lần lỗi API, state service không còn phát nữa | Gọi `subject.error(error)` để báo lỗi HTTP | Giữ subject hoạt động, phát state lỗi bằng `next` |
| View bị rò rỉ hoặc xử lý event trùng | Subscribe thủ công rồi không teardown | `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` |
| Dữ liệu object/mảng đổi nhưng computed/template không cập nhật như mong đợi | Đột biến object và giữ lại tham chiếu | Cập nhật bất biến, tạo mảng/object mới |
| Sau khi convert Signal sang Observable, bỏ lỡ các lần `set` liên tiếp | Giả định `toObservable` là nhật ký mọi thao tác | Dùng nguồn sự kiện riêng cho các sự kiện cần đủ từng lần |
| Mọi nơi đều có quyền gọi `next()` vào Subject chung | Lộ writable Subject | Giữ Subject private; public `asObservable()` và method có tên |
| Gọi HTTP hai lần dù dùng chung một Subject | Hai pipeline xử lý độc lập cùng kích hoạt HTTP | Xác định điểm chia sẻ subscription hoặc cache hợp lý |
| Tạo BehaviorSubject và Signal song song, hai nơi tự sửa cùng dữ liệu | Có hai nguồn chân lý | Chọn một state owner rồi chuyển đổi ở lớp tiêu thụ |

## 14. Kiểm thử lựa chọn và thời điểm phát

Việc lựa chọn công cụ nên được xác minh bằng **hành vi quan sát được**: subscriber đến sớm/muộn, giá trị đầu, các cập nhật tiếp theo và teardown.

### Kiểm thử RxJS Subject và BehaviorSubject

~~~typescript
import { BehaviorSubject, Subject } from 'rxjs';

describe('Subject và BehaviorSubject', () => {
  it('Subject không phát lại giá trị trước khi subscribe', () => {
    const source = new Subject<number>();
    const values: number[] = [];

    source.next(1);
    const subscription = source.subscribe((value) => values.push(value));
    source.next(2);

    expect(values).toEqual([2]);
    subscription.unsubscribe();
    source.complete();
  });

  it('Subject multicast giá trị cho hai subscribers đang nghe', () => {
    const source = new Subject<string>();
    const valuesA: string[] = [];
    const valuesB: string[] = [];

    const subA = source.subscribe((value) => valuesA.push(value));
    const subB = source.subscribe((value) => valuesB.push(value));
    source.next('submitted');

    expect(valuesA).toEqual(['submitted']);
    expect(valuesB).toEqual(['submitted']);

    subA.unsubscribe();
    subB.unsubscribe();
    source.complete();
  });

  it('BehaviorSubject gửi giá trị hiện tại cho subscriber muộn', () => {
    const source = new BehaviorSubject<number>(0);
    source.next(5);

    const values: number[] = [];
    const subscription = source.subscribe((value) => values.push(value));

    expect(values).toEqual([5]); // Nhận đồng bộ khi subscribe.

    source.next(6);
    expect(values).toEqual([5, 6]);
    expect(source.getValue()).toBe(6);

    subscription.unsubscribe();
    source.complete();
  });

  it('BehaviorSubject đã complete không phát lại current cho subscriber mới', () => {
    const source = new BehaviorSubject<number>(1);
    source.next(2);
    source.complete();

    const values: number[] = [];
    let completed = false;

    source.subscribe({
      next: (value) => values.push(value),
      complete: () => { completed = true; },
    });

    expect(values).toEqual([]);
    expect(completed).toBeTrue();
  });
});
~~~

### Kiểm thử Signal trong Angular

~~~typescript
import { computed, signal } from '@angular/core';

describe('Angular Signal', () => {
  it('đọc đồng bộ state hiện tại và giá trị computed', () => {
    const count = signal(1);
    const doubled = computed(() => count() * 2);

    expect(count()).toBe(1);
    expect(doubled()).toBe(2);

    count.update((value) => value + 2);

    expect(count()).toBe(3);
    expect(doubled()).toBe(6);
  });

  it('giữ một nguồn truth duy nhất', () => {
    const items = signal<string[]>([]);
    const count = computed(() => items().length);

    items.update((current) => [...current, 'order-001']);

    expect(items()).toEqual(['order-001']);
    expect(count()).toBe(1);
  });
});
~~~

Với `toSignal` hoặc `toObservable`, nên dùng Angular `TestBed`/injection context để tạo instance đúng vòng đời; khi có `effect` hay đồng bộ hóa bất đồng bộ, cần cơ chế flush/đợi ổn định phù hợp phiên bản Angular đang dùng. Với luồng tìm kiếm chứa `debounceTime`/`switchMap`, kiểm thử thêm trường hợp request A chưa hoàn tất đã có B, bảo đảm chỉ state từ B được đưa lên UI. Trường hợp có HTTP có thể dùng `HttpTestingController`; trường hợp timing thuần RxJS có thể dùng `TestScheduler`.

## 15. Bài thực hành: chọn công cụ cho trang quản lý đơn hàng

Một ứng dụng Angular có ba khu vực:

1. **Thanh điều hướng:** hiển thị `openOrderCount`, xuất hiện trong nhiều route. Người dùng đi thẳng vào route bất kỳ vẫn phải thấy đúng số đơn ngay khi khu vực này được tạo.
2. **Nút “Gửi đơn”:** khi gửi thành công, nơi đang lắng nghe cần hiển thị thông báo “Đã gửi đơn O-001”. Thông báo ấy không cần tự phát lại cho component được tạo vài phút sau.
3. **Ô tìm đơn hàng:** người dùng gõ liên tục; ứng dụng debounce 300 ms, gọi API, chỉ quan tâm kết quả của truy vấn mới nhất. Giao diện thể hiện `idle/loading/success/error`.

**Yêu cầu:**

- Chọn Subject, BehaviorSubject hay Signal cho mỗi phần và giải thích theo nhu cầu *sự kiện* hay *current state*.
- Nếu số đơn đang mở được một service sở hữu, hãy đề xuất API public để các component chỉ **đọc**, còn cập nhật phải đi qua method có tên.
- Với phần tìm kiếm, hãy chỉ ra vai trò của `debounceTime`, `switchMap` và `toSignal` hoặc `AsyncPipe`.
- Nêu các kiểm thử cần có cho component đến muộn, thông báo trùng, lỗi HTTP và hủy khi rời route.
- Giải thích vì sao không nên cho cả `BehaviorSubject<number>` và `signal<number>` đều writable độc lập để lưu `openOrderCount`.

### Gợi ý tự đối chiếu

**Thanh điều hướng:** đây là state; dùng BehaviorSubject nếu nhiều lớp Observable đang phụ thuộc, hoặc một readonly Signal từ service nếu UI Angular chủ yếu đọc đồng bộ. Với BehaviorSubject, service giữ `private countSubject` và public `count$`; với Signal, service giữ `private countState` và public `count = countState.asReadonly()`. Cả hai đều cần method như `increment()` hoặc `refreshFromApi()` để đảm bảo chỉ một bên sở hữu logic thay đổi.

**Thông báo gửi đơn:** đây là event; `Subject<OrderSubmittedEvent>` là lựa chọn hợp lý khi chỉ consumer đang đăng ký mới cần nhận. Không dùng Subject làm bản ghi duy nhất của việc đơn hàng đã được lưu. Nếu người dùng bấm gửi hai lần mà backend tạo hai đơn khác nhau, hai event có thể đều hợp lệ; không tự lọc bớt bằng `distinctUntilChanged` nếu nghiệp vụ không yêu cầu.

**Tìm kiếm:** dữ liệu UI như từ khóa hiện tại có thể ở Signal hoặc FormControl; dùng RxJS để debounce và `switchMap` gọi HTTP. Có thể chuyển kết quả thành Signal bằng `toSignal` hoặc đọc Observable bằng `AsyncPipe`. Xử lý lỗi bên trong request để nguồn tìm kiếm không chết sau một lần lỗi.

**Kiểm thử:** subscriber đến muộn vẫn thấy current count; subscriber Subject đến muộn không nhận lại thông báo cũ; kết quả request A không ghi đè B; sau lỗi API, tìm kiếm C vẫn hoạt động; view bị hủy thì subscription dài hạn được dọn. Hai nguồn writable độc lập cho cùng một state dễ lệch nhau vì không có cam kết cập nhật nguyên tử giữa chúng.

## 16. Checklist thiết kế trước khi chọn

- Dữ liệu đang mô tả **một sự kiện mới** hay **giá trị hiện tại**?
- Component xuất hiện sau có cần nhận ngay dữ liệu hiện tại không?
- Có giá trị ban đầu hợp lệ cho BehaviorSubject/Signal không, hay cần biểu diễn `loading`/`unknown`?
- State thuộc một component, một route hay toàn ứng dụng? Phạm vi injector có đúng với nhu cầu chia sẻ không?
- Consumer cần RxJS operators như debounce, retry, switchMap, combineLatest không?
- Template chỉ cần đọc giá trị hiện tại hay phải xử lý từng sự kiện theo thứ tự?
- Chủ sở hữu state có giữ quyền `next()/set()/update()`, còn consumer chỉ có API đọc không?
- Có cơ chế dọn subscription với nguồn dài hạn chưa?
- Có tránh sửa object/mảng tại chỗ và tránh nhân đôi nguồn chân lý không?
- Đã kiểm thử subscriber đến muộn, dữ liệu rỗng, lỗi và request cạnh tranh chưa?

Chọn **Subject cho luồng sự kiện khi chỉ cần thông báo mới**, **BehaviorSubject cho state cần current value dưới dạng Observable**, và **Signal cho state đồng bộ được Angular theo dõi trực tiếp**. Khi ứng dụng phát triển, có thể kết hợp các công cụ này qua ranh giới chuyển đổi rõ ràng, hoặc đưa state phức tạp vào NgRx Store/SignalStore để kiểm soát quyền sở hữu và luồng cập nhật.

### Tài liệu tham khảo

- [RxJS — Subject](https://rxjs.dev/guide/subject)
- [RxJS — BehaviorSubject](https://rxjs.dev/api/index/class/BehaviorSubject)
- [RxJS — ReplaySubject](https://rxjs.dev/api/index/class/ReplaySubject)
- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — RxJS interop với Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — RxJS interop: toSignal](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Forms](https://angular.dev/guide/forms/reactive-forms)
- [NgRx — Store](https://ngrx.io/guide/store)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)

