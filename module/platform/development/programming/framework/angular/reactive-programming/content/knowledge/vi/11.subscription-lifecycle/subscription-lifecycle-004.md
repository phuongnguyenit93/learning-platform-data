# DestroyRef và trách nhiệm dọn dẹp của component hoặc service

Một trang Angular có thể tạo subscription đến `Router.events`, lắng nghe `FormControl.valueChanges`, gọi API qua `HttpClient`, mở WebSocket, chạy timer hoặc đăng ký listener với API của trình duyệt. Nếu trang đã bị hủy nhưng các công việc này vẫn giữ tài nguyên và tiếp tục cập nhật đối tượng cũ, ứng dụng có thể xuất hiện callback trùng lặp, kết quả lỗi thời, memory leak hoặc hành vi khó kiểm soát.

Angular cung cấp **`DestroyRef`** để đăng ký hàm dọn dẹp theo **phạm vi injector/ngữ cảnh sở hữu**. Cùng với `takeUntilDestroyed`, `AsyncPipe` và `toSignal`, chúng ta có thể gắn tài nguyên vào đúng vòng đời mà không cần tự tạo một Subject `destroy$` trong mọi component.

Bài thuộc chương **Vòng đời đăng ký** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng đến việc tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Ở đây câu hỏi trọng tâm là:

> **Ai sở hữu subscription hoặc tài nguyên, ai có trách nhiệm dọn nó, và chính xác khi nào owner bị hủy?**

Sau khi học, bạn sẽ có thể:

- Phân biệt `complete`, `error`, `unsubscribe` và callback dọn dẹp.
- Hiểu `DestroyRef.onDestroy()`, `DestroyRef.destroyed` và phạm vi injection.
- Dùng `takeUntilDestroyed` đúng trong component, directive và service.
- Chọn `AsyncPipe`, `toSignal` hoặc subscription thủ công theo nhu cầu.
- Dọn timer, event listener, observer, WebSocket hoặc tác vụ Promise ngoài RxJS.
- Phân biệt service `providedIn: 'root'` với service được cung cấp trong component.
- Kiểm thử việc không còn nhận sự kiện khi owner đã bị hủy.

## 1. Mô hình trách nhiệm: tài nguyên thuộc về ai?

Một tài nguyên được tạo để phục vụ **một component** thì thường nên chấm dứt khi component đó bị hủy. Một kết nối được chủ ý chia sẻ bởi **toàn ứng dụng** có thể sống cùng root injector. Sai lầm phổ biến không nằm ở việc nguồn là Observable lâu dài, mà ở chỗ **chọn sai phạm vi sở hữu của subscription**.

Ví dụ một trang danh sách đơn hàng có:

- `Router.events`: nguồn sự kiện do Router sở hữu, tiếp tục hoạt động qua nhiều lần chuyển trang.
- Subscription của `OrdersPageComponent` vào `Router.events`: chỉ cần khi trang này đang hiển thị.
- `HttpClient.get('/api/orders')`: yêu cầu mạng được trang khởi tạo, có thể hoàn tất sớm hoặc cần hủy khi người dùng rời trang.
- WebSocket thông báo dùng chung giữa nhiều màn hình: có thể do service cấp root sở hữu.
- Bộ đếm trên giao diện: có thể là Signal cục bộ và tự biến mất cùng component.

~~~mermaid
flowchart TD
    R["Root EnvironmentInjector"] --> RS["Service cấp root
    có thể sống suốt ứng dụng"]
    R --> C["Component instance"]
    C --> D["DestroyRef của component"]
    C --> CS["Service trong providers của component"]
    CS --> SD["DestroyRef của service theo injector sở hữu"]
    D --> L["Subscription / timer / listener của component"]
    SD --> P["Kết nối hoặc tác vụ do service scoped sở hữu"]

    X["Component bị hủy"] --> D
    X --> SD
    D --> CL["Teardown tài nguyên thuộc component"]
    SD --> SL["Teardown tài nguyên thuộc service scoped"]
    X -. "Không mặc nhiên hủy root service" .-> RS
~~~

Sơ đồ nhấn mạnh rằng **nguồn phát** và **subscription của consumer** có thể có hai vòng đời khác nhau. Khi component ngừng lắng nghe `Router.events`, Router không bị hủy: những component khác vẫn có thể nhận navigation events.

### Bảng xác định owner

| Tài nguyên | Owner hợp lý | Thời điểm dọn thường gặp |
|---|---|---|
| Subscription để hiển thị route hiện tại trên một trang | Component/directive | Khi trang bị hủy |
| Subscription tạo bởi `AsyncPipe` | View có `AsyncPipe` | Khi view bị hủy hoặc đổi Observable tham chiếu |
| Subscription tạo bởi `toSignal` mặc định | Injection context khởi tạo | Khi context ấy bị hủy |
| Timer cập nhật đồng hồ chỉ của một widget | Widget component hoặc service được cung cấp cho widget | Khi widget bị hủy |
| Event listener ngoài template Angular | Đối tượng tạo listener | Khi đối tượng đó không còn cần listener |
| Kết nối WebSocket dùng chung toàn ứng dụng | Service cấp root, nếu chủ đích như vậy | Khi ứng dụng/injector root kết thúc hoặc khi chính sách kết nối dừng |
| Effect NgRx đăng ký ở phạm vi ứng dụng | NgRx runtime / injector phù hợp | Theo vòng đời Effect/injector, không theo từng trang đơn lẻ |
| HTTP request tìm kiếm | Pipeline/consumer đang cần kết quả | Khi request xong, bị thay bởi truy vấn mới hoặc consumer bị hủy |

**Nguyên tắc:** không chỉ hỏi “Observable này có `complete` không?”; hãy hỏi thêm “subscription này còn có ích khi owner không tồn tại không?”. Một Observable hữu hạn có thể vẫn đang chờ mạng lúc người dùng rời màn hình. Ngược lại, một nguồn sự kiện dài hạn cấp root có thể sống có chủ đích mà không phải memory leak.

## 2. DestroyRef là gì và được gắn với phạm vi nào?

`DestroyRef` là API Angular dùng để đăng ký callback dọn dẹp khi **ngữ cảnh mà nó được inject** bị hủy. Hai thành phần quan trọng:

- `destroyRef.onDestroy(callback)`: đăng ký callback được gọi khi owner bị hủy. Hàm này trả về một hàm **hủy đăng ký callback** nếu không còn cần callback ấy nữa.
- `destroyRef.destroyed`: cờ boolean cho biết ngữ cảnh sở hữu đã bị hủy hay chưa, hữu ích để ngăn xử lý kết quả bất đồng bộ đến muộn.

~~~typescript
import { Component, DestroyRef, inject, signal } from '@angular/core';

@Component({
  selector: 'app-clock',
  standalone: true,
  template: `<p>Đã chạy {{ seconds() }} giây</p>`,
})
export class ClockComponent {
  private readonly destroyRef = inject(DestroyRef);
  readonly seconds = signal(0);

  constructor() {
    const timer = setInterval(() => {
      this.seconds.update((value) => value + 1);
    }, 1000);

    this.destroyRef.onDestroy(() => {
      clearInterval(timer);
    });
  }
}
~~~

Trong ví dụ, timer do component tạo. Khi instance component bị hủy, callback đã đăng ký với `DestroyRef` sẽ gọi `clearInterval(timer)`. Nếu bỏ cleanup, timer vẫn có thể tiếp tục chạy và giữ tham chiếu đến component cũ.

`DestroyRef` không chỉ dành cho RxJS. Nó làm việc với **bất kỳ tài nguyên nào có cơ chế cleanup**, như timer, observer, listener, connection hoặc controller. Tuy nhiên, `DestroyRef` **không tự dò tìm** mọi tài nguyên được tạo trong component: bạn phải kết nối đúng callback hoặc dùng API Angular vốn đã quản lý vòng đời tự động.

### onDestroy trả về hàm unregister, không phải hàm cleanup trực tiếp

~~~typescript
import { Component, DestroyRef, inject } from '@angular/core';

@Component({
  selector: 'app-cleanup-demo',
  standalone: true,
  template: `<p>Minh họa đăng ký cleanup</p>`,
})
export class CleanupDemoComponent {
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    const unregister = this.destroyRef.onDestroy(() => {
      console.log('Được gọi nếu callback còn đăng ký lúc hủy');
    });

    // Nếu tự quản lý tài nguyên xong sớm và không còn cần callback:
    // unregister();
  }
}
~~~

Gọi `unregister()` chỉ **gỡ callback khỏi danh sách dọn dẹp**; nó **không thay bạn thực hiện việc đóng timer, socket hoặc listener**. Với tài nguyên còn hoạt động, chỉ unregister mà không cleanup có thể gây rò rỉ. Thông thường không cần gọi unregister trừ khi có lý do cụ thể.

### Nên inject ở đâu?

Dùng `inject(DestroyRef)` trong field initializer hoặc constructor của một class đang được Angular tạo trong **injection context**. Nếu code chạy trong lifecycle hook như `ngOnInit()`, hãy lưu `DestroyRef` đã inject trước đó rồi truyền vào API cần dùng, thay vì giả định hook vẫn là injection context.

## 3. DestroyRef của component khác DestroyRef của service cấp root

`DestroyRef` gắn với **nơi nó được inject**. Trong component/directive, callback gắn với vòng đời instance đó. Trong service, phạm vi được quyết định bởi **injector cung cấp instance service**.

| Cách cung cấp service | Phạm vi instance | Ý nghĩa của `DestroyRef` trong service |
|---|---|---|
| `@Injectable({ providedIn: 'root' })` | Thường dùng chung ở root injector | Thường chỉ hủy khi injector root/ứng dụng kết thúc |
| `@Component({ providers: [MyService] })` | Instance được cung cấp cho component và cây con thích hợp | Dọn cùng phạm vi injector của component đó |
| Providers ở route | Theo `EnvironmentInjector`/phạm vi route tương ứng | Phụ thuộc vòng đời injector route và chính sách router; không được suy đơn giản là hủy sau mọi lần điều hướng |
| Service ở injector dùng chung khác | Theo phạm vi injector tạo instance | Dọn khi injector đó thực sự bị hủy |

**Bẫy đặc biệt:** đưa `takeUntilDestroyed()` vào root service **không** có nghĩa mọi component subscribe vào Observable của service sẽ tự dừng khi từng component bị hủy. `DestroyRef` của root service thuộc root scope; nó không biết vòng đời của từng consumer.

Ví dụ service dùng root scope (lưu ý `takeUntilDestroyed` thuộc `@angular/core/rxjs-interop`, còn `interval` thuộc `rxjs`):

~~~typescript
import { DestroyRef, Injectable, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class RootHeartbeatService {
  private readonly destroyRef = inject(DestroyRef);

  // Subscription dưới đây gắn với root service, không phải mỗi trang.
  readonly ticks$ = interval(1000).pipe(
    takeUntilDestroyed(this.destroyRef)
  );
}
~~~

`ticks$` ở đây chưa tự có subscription chỉ vì được khai báo. Khi một component subscribe vào nó, `takeUntilDestroyed(this.destroyRef)` sẽ chỉ tự complete khi **DestroyRef của root service** bị hủy, không phải khi component subscribe bị hủy. Vì thế **consumer vẫn nên tự quản lý subscription theo vòng đời của mình**.

Chỉ có một nguồn root sống lâu **không mặc nhiên là lỗi**. Nó đúng khi hệ thống cố ý duy trì kết nối hoặc luồng dữ liệu toàn ứng dụng. Vấn đề là phải phân biệt vòng đời root với vòng đời component.

## 4. takeUntilDestroyed: gắn subscription RxJS vào DestroyRef

Angular cung cấp toán tử `takeUntilDestroyed` trong `@angular/core/rxjs-interop`. Nó giúp Observable của consumer kết thúc khi context được chỉ định bị hủy:

~~~typescript
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

someObservable$.pipe(
  takeUntilDestroyed(destroyRef)
).subscribe((value) => {
  // Xử lý khi owner còn tồn tại.
});
~~~

Đây là cách viết minh họa khi đã có `someObservable$` và `destroyRef` hợp lệ; trong component thực tế cần lấy `DestroyRef` từ `inject(DestroyRef)`. Khi owner bị hủy, `takeUntilDestroyed` làm **subscription downstream hoàn tất theo cơ chế RxJS**, kéo theo teardown của subscription phía nguồn.

### Ví dụ Angular đầy đủ: chỉ theo dõi Router khi component còn sống

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  inject,
  signal,
} from '@angular/core';
import { NavigationEnd, Router } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { filter, map } from 'rxjs';

@Component({
  selector: 'app-route-indicator',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>Đường dẫn gần nhất: {{ currentUrl() }}</p>`,
})
export class RouteIndicatorComponent implements OnInit {
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  readonly currentUrl = signal(this.router.url);

  ngOnInit(): void {
    this.router.events.pipe(
      filter(
        (event): event is NavigationEnd =>
          event instanceof NavigationEnd
      ),
      map((event) => event.urlAfterRedirects),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe((url) => {
      this.currentUrl.set(url);
    });
  }
}
~~~

`Router.events` sống qua nhiều lần điều hướng; component chỉ cần lắng nghe trong vòng đời của chính nó. `takeUntilDestroyed(this.destroyRef)` bảo đảm subscription này ngừng khi component bị hủy, nhưng không đóng Router hay ảnh hưởng đến consumer khác.

**Vì sao truyền `DestroyRef` tường minh?** `ngOnInit()` không phải nơi có thể mặc nhiên gọi `inject()` không tham số. Toán tử `takeUntilDestroyed()` có thể tự inject `DestroyRef` khi được tạo trong injection context, ví dụ field initializer hoặc constructor; gọi bên trong `ngOnInit()` thì truyền ref giúp tránh lỗi không có injection context.

### Không cần tạo destroy$ Subject cho mọi component

Mẫu RxJS cũ thường dùng:

~~~typescript
import { Subject, takeUntil } from 'rxjs';

private readonly destroyed$ = new Subject<void>();

ngOnInit(): void {
  this.events$.pipe(
    takeUntil(this.destroyed$)
  ).subscribe(...);
}

ngOnDestroy(): void {
  this.destroyed$.next();
  this.destroyed$.complete();
}
~~~

Đây là **phác thảo phần thân class**, không phải component đầy đủ. Cách cũ vẫn có thể hoạt động, nhưng cần khai báo Subject, phát tín hiệu và complete đúng nơi. `takeUntilDestroyed` diễn đạt trực tiếp ý định “đến khi Angular hủy owner” và thường giảm mã thủ công. Nếu làm việc ngoài Angular injection context hoặc cần một tín hiệu kết thúc nghiệp vụ khác với hủy owner, `takeUntil` vẫn có giá trị riêng.

## 5. Complete, error, unsubscribe và finalize không giống nhau

Để thiết kế cleanup chính xác, cần hiểu bốn đường đi:

| Tình huống | Nguồn/cơ chế nào gây ra? | Subscription còn hoạt động? | Callback `complete` của observer có chạy? |
|---|---|---|---|
| `source.complete()` | Producer kết thúc bình thường | Không | Có |
| `source.error(err)` | Producer kết thúc do lỗi | Không | Không, chạy callback `error` nếu có |
| `subscription.unsubscribe()` | Consumer chủ động dừng | Không | **Không** tự gọi `complete` của observer |
| `takeUntilDestroyed(destroyRef)` khi owner bị hủy | Toán tử nhận tín hiệu hủy và complete downstream | Không | **Có**, vì toán tử hoàn tất Observable downstream |

Với cả complete, error hoặc unsubscribe, logic teardown được đăng ký với subscription sẽ được gọi. Toán tử `finalize` chạy khi subscription **kết thúc vì bất kỳ lý do nào trong ba đường đi**; nó không phải dấu hiệu request thành công.

~~~typescript
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { finalize, interval } from 'rxjs';

@Component({
  selector: 'app-rx-tick',
  standalone: true,
  template: `<p>Tick: {{ tick() }}</p>`,
})
export class RxTickComponent {
  private readonly destroyRef = inject(DestroyRef);
  readonly tick = signal(0);

  constructor() {
    interval(1000).pipe(
      finalize(() => console.log('Đã dọn subscription')),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe((value) => this.tick.set(value));
  }
}
~~~

Khi owner bị hủy, `takeUntilDestroyed` dẫn đến unsubscribe nguồn, và `finalize` được chạy. `inject(DestroyRef)` ở đây được thực thi trong field initializer của component, nơi có injection context hợp lệ.

Một pipeline HTTP hoàn tất bình thường **không cần** unsubscribe lần nữa để giải phóng subscription. Tuy vậy, nếu component bị hủy **trước khi HTTP trả lời**, gắn request vào lifecycle vẫn rất hữu ích.

## 6. Ưu tiên AsyncPipe cho dữ liệu Observable trên template

Khi chỉ cần hiển thị dữ liệu Observable, Angular `AsyncPipe` thường là lựa chọn đơn giản nhất. Nó quản lý subscribe/unsubscribe và đánh dấu view để cập nhật khi có dữ liệu.

~~~typescript
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';

interface Customer {
  id: number;
  name: string;
}

@Component({
  selector: 'app-customer-preview',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (customer$ | async; as customer) {
      <p>{{ customer.name }} (#{{ customer.id }})</p>
    } @else {
      <p>Đang tải khách hàng...</p>
    }
  `,
})
export class CustomerPreviewComponent {
  private readonly http = inject(HttpClient);

  readonly customer$ =
    this.http.get<Customer>('/api/customers/42');
}
~~~

Ứng dụng cần khai báo `provideHttpClient()` trong application providers. `HttpClient.get()` ở chế độ body bình thường thường phát một giá trị rồi complete hoặc error. `AsyncPipe` vẫn có ích khi view bị hủy trước lúc phản hồi: nó unsubscribe, từ đó Angular HTTP có thể hủy request đang chờ phía client.

**Lưu ý:** template ví dụ chưa xử lý nhánh lỗi rõ ràng; ứng dụng thực nên chuyển lỗi sang state `loading/success/error` hoặc hiển thị thông báo. `AsyncPipe` không thay thế chính sách xử lý lỗi nghiệp vụ.

Một Observable HTTP cold có thể gửi **request riêng cho từng subscription**. Đừng lặp `customer$ | async` ở nhiều chỗ mà không chủ ý nếu việc đó gây subscribe lặp; có thể tạo một điểm tiêu thụ như ví dụ, hoặc dùng chiến lược chia sẻ/cache phù hợp.

## 7. toSignal: Observable được dọn theo injection context

Trong Angular hiện đại, nếu giao diện cần **giá trị hiện tại dưới dạng Signal**, `toSignal(source$)` là ranh giới chuyển từ Observable sang Signals.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';

@Component({
  selector: 'app-filter-value',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input [formControl]="filter" aria-label="Bộ lọc" />
    <p>{{ label() }}</p>
  `,
})
export class FilterValueComponent {
  readonly filter = new FormControl('', { nonNullable: true });

  readonly currentFilter = toSignal(this.filter.valueChanges, {
    initialValue: this.filter.value,
  });

  readonly label = computed(() =>
    this.currentFilter().trim() === ''
      ? 'Chưa lọc'
      : 'Đang lọc: ' + this.currentFilter()
  );
}
~~~

`toSignal` subscribe ngay khi được khởi tạo và mặc định dùng injection context để tự dọn subscription khi context đó bị hủy. `computed` tự theo dõi phụ thuộc Signal; không cần `unsubscribe()` chỉ để đọc nó từ template.

Có ba điều không được nhầm:

1. **Initial value:** `valueChanges` có thể chưa phát khi component vừa tạo; `initialValue` giúp Signal có giá trị hợp lệ trước emission đầu tiên.
2. **Không tạo lặp:** mỗi lần gọi `toSignal` có thể tạo subscription mới. Thường nên tạo một lần trên field/constructor và tái sử dụng Signal.
3. **Phạm vi:** nếu `toSignal` được tạo bên trong root service, nó thường gắn với root injector, **không tự dọn khi một component tiêu thụ service bị hủy**.

`toSignal` có tùy chọn `manualCleanup`, cho phép không dùng cleanup tự động theo DestroyRef. Chỉ dùng khi có chủ đích (ví dụ nguồn được biết sẽ tự complete), vì người dùng API này chịu trách nhiệm bảo đảm không giữ subscription ngoài vòng đời cần thiết. Ngoài ra, `requireSync: true` chỉ phù hợp với nguồn bảo đảm phát giá trị đồng bộ khi subscribe (chẳng hạn BehaviorSubject đang hoạt động); không nên đặt tùy tiện cho HTTP hoặc `valueChanges`.

### Signals không tự quản lý mọi resource

Một `signal()` giữ state chỉ là một giá trị phản ứng; nó không tự mở hoặc đóng WebSocket, timer hay event listener. Nếu code bên ngoài tạo resource và gọi `signal.set(...)` khi có dữ liệu, **vòng đời resource đó vẫn cần chủ sở hữu rõ ràng**.

## 8. Service trong providers của component: ví dụ vòng đời đúng phạm vi

Giả sử mỗi trang dashboard có một đồng hồ refresh riêng. Nếu đồng hồ chỉ phục vụ đúng trang đó, có thể tạo một service **cấp component**, để timer của service chấm dứt cùng trang.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  Injectable,
  inject,
  signal,
} from '@angular/core';

@Injectable()
export class WidgetClockService {
  private readonly destroyRef = inject(DestroyRef);
  readonly elapsedSeconds = signal(0);

  constructor() {
    const timer = setInterval(() => {
      this.elapsedSeconds.update((value) => value + 1);
    }, 1000);

    this.destroyRef.onDestroy(() => clearInterval(timer));
  }
}

@Component({
  selector: 'app-widget-dashboard',
  standalone: true,
  providers: [WidgetClockService],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>Đã mở {{ clock.elapsedSeconds() }} giây</p>`,
})
export class WidgetDashboardComponent {
  readonly clock = inject(WidgetClockService);
}
~~~

Điểm cốt lõi là `providers: [WidgetClockService]`: Angular tạo instance theo phạm vi component thay vì dùng singleton root. Khi component bị hủy, service scoped ấy cũng được dọn, callback `clearInterval` được gọi.

Nếu đổi service thành `@Injectable({ providedIn: 'root' })` và bỏ `providers` ở component, timer có thể sống đến cuối ứng dụng. Điều đó đúng **nếu** timer là một tài nguyên dùng chung toàn ứng dụng; sai nếu mỗi lần vào trang tạo một timer cần được hủy khi rời trang.

Trong ứng dụng hỗ trợ SSR, cần cân nhắc những tác vụ browser-only hoặc timer dài hạn; ví dụ dùng timer chỉ để minh họa quyền sở hữu, không mặc nhiên phù hợp với mọi môi trường server rendering.

### ngOnDestroy vẫn hợp lệ; DestroyRef là lựa chọn bổ sung theo ngữ cảnh

Angular vẫn hỗ trợ lifecycle hook `ngOnDestroy()` trong component, directive và service được quản lý theo injector. Với code cũ hoặc trường hợp cần một nơi tập trung dọn nhiều tài nguyên, cách này vẫn hợp lệ:

~~~typescript
import { Component, OnDestroy, signal } from '@angular/core';
import { Subscription, interval } from 'rxjs';

@Component({
  selector: 'app-legacy-counter',
  standalone: true,
  template: `<p>{{ ticks() }}</p>`,
})
export class LegacyCounterComponent implements OnDestroy {
  private readonly subscriptions = new Subscription();
  readonly ticks = signal(0);

  constructor() {
    this.subscriptions.add(
      interval(1000).subscribe((tick) => this.ticks.set(tick))
    );
  }

  ngOnDestroy(): void {
    this.subscriptions.unsubscribe();
  }
}
~~~

`Subscription.add(...)` giúp gom nhiều subscription/teardown; gọi `unsubscribe()` trên nhóm sẽ dọn các thành viên. Tuy nhiên, với RxJS trong Angular hiện đại, `takeUntilDestroyed` thường ngắn hơn và khó bỏ sót hơn. Không cần dùng đồng thời cả hai cách cho cùng một subscription trừ khi có lý do kỹ thuật rõ ràng.

## 9. Dọn tài nguyên ngoài Observable bằng onDestroy

Không phải tài nguyên nào cũng do RxJS quản lý. Những API như `setInterval`, `ResizeObserver`, `MutationObserver`, WebSocket, event listener thủ công hoặc một controller hủy có thể có cơ chế dọn dẹp riêng.

### Event listener: giữ hàm unlisten và đăng ký cleanup

Khi dùng `Renderer2.listen`, Angular trả về một hàm để tháo listener. Ta có thể giao hàm đó cho `DestroyRef`.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  Renderer2,
  inject,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-click-counter',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>Số lượt click trong vùng: {{ clicks() }}</p>`,
})
export class ClickCounterComponent {
  private readonly destroyRef = inject(DestroyRef);
  private readonly renderer = inject(Renderer2);
  private readonly host = inject(ElementRef<HTMLElement>);

  readonly clicks = signal(0);

  constructor() {
    const unlisten = this.renderer.listen(
      this.host.nativeElement,
      'click',
      () => this.clicks.update((count) => count + 1)
    );

    this.destroyRef.onDestroy(unlisten);
  }
}
~~~

Khi component bị hủy, callback `unlisten` chạy và bỏ listener. Một listener được khai báo trực tiếp qua binding template Angular như `(click)="..."` đã do Angular quản lý; **không cần** thêm `Renderer2.listen` chỉ để thay cách bind sự kiện có sẵn.

### ResizeObserver: chỉ tạo và dọn trong môi trường browser phù hợp

~~~typescript
import {
  AfterViewInit,
  Component,
  DestroyRef,
  ElementRef,
  PLATFORM_ID,
  inject,
  signal,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

@Component({
  selector: 'app-width-reader',
  standalone: true,
  template: `<p>Rộng khoảng {{ width() }} px</p>`,
})
export class WidthReaderComponent implements AfterViewInit {
  private readonly destroyRef = inject(DestroyRef);
  private readonly host = inject(ElementRef<HTMLElement>);
  private readonly platformId = inject(PLATFORM_ID);

  readonly width = signal(0);

  ngAfterViewInit(): void {
    if (!isPlatformBrowser(this.platformId)
        || typeof ResizeObserver === 'undefined') {
      return;
    }

    const observer = new ResizeObserver((entries) => {
      const first = entries[0];

      if (!this.destroyRef.destroyed && first) {
        this.width.set(first.contentRect.width);
      }
    });

    observer.observe(this.host.nativeElement);
    this.destroyRef.onDestroy(() => observer.disconnect());
  }
}
~~~

Ví dụ kiểm tra browser trước khi dùng `ResizeObserver` vì API này không bảo đảm tồn tại ở mọi môi trường SSR hoặc test. Callback dọn `disconnect()` là trách nhiệm của component tạo observer.

### WebSocket: đóng kết nối theo phạm vi sở hữu

~~~typescript
import { DestroyRef, Injectable, inject } from '@angular/core';

@Injectable()
export class PageSocket {
  private readonly destroyRef = inject(DestroyRef);
  private socket: WebSocket | null = null;

  connect(url: string): void {
    if (this.socket) {
      this.socket.close();
    }

    this.socket = new WebSocket(url);
  }

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.socket?.close(1000, 'Owner destroyed');
      this.socket = null;
    });
  }
}
~~~

`PageSocket` có thể được cung cấp trong `providers` của một component nếu kết nối chỉ phục vụ trang đó. Ví dụ chỉ phác thảo quản lý quyền sở hữu; ứng dụng thực cần kiểm tra WebSocket có sẵn trong browser, xử lý `open/message/error/close`, reconnect, xác thực và không gửi dữ liệu nhạy cảm qua URL không an toàn.

Nếu kết nối dùng chung toàn ứng dụng, một root service có thể sở hữu nó. **Root DestroyRef chỉ xử lý lúc root injector bị hủy**; trường hợp đăng xuất hoặc đổi workspace có thể cần gọi `disconnect()` tường minh theo nghiệp vụ, thay vì chờ ứng dụng kết thúc.

## 10. effect của Signals có cơ chế cleanup riêng

Angular `effect()` không phải Observable, nhưng một effect có thể tạo tài nguyên tạm thời. Callback của effect nhận một hàm đăng ký `onCleanup`, dùng để dọn tài nguyên **trước khi effect chạy lại** và **khi effect bị hủy**.

~~~typescript
import {
  Component,
  effect,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-adjustable-clock',
  standalone: true,
  template: `
    <p>Đếm: {{ ticks() }}</p>
    <button type="button" (click)="setIntervalMs(500)">
      Nhanh
    </button>
    <button type="button" (click)="setIntervalMs(2000)">
      Chậm
    </button>
  `,
})
export class AdjustableClockComponent {
  readonly intervalMs = signal(1000);
  readonly ticks = signal(0);

  constructor() {
    effect((onCleanup) => {
      // Mỗi lần intervalMs thay đổi, effect sẽ lập lịch chạy lại.
      const delay = this.intervalMs();

      const timer = setInterval(() => {
        this.ticks.update((value) => value + 1);
      }, delay);

      // Dọn timer cũ trước lần chạy tiếp và khi effect bị hủy.
      onCleanup(() => clearInterval(timer));
    });
  }

  setIntervalMs(value: number): void {
    this.intervalMs.set(value);
  }
}
~~~

Đoạn code trên cần hiểu đúng hai cơ chế:

- `onCleanup` của `effect` được gọi trước lần effect **chạy lại** do phụ thuộc thay đổi, **và** khi effect bị hủy.
- `DestroyRef.onDestroy` được gọi khi **owner bị hủy**, không tự gọi lại mỗi khi một Signal thay đổi.

Vì vậy khi tài nguyên phụ thuộc vào một tham số phản ứng như `intervalMs()`, cleanup **mỗi lần chạy lại** là phần thiết kế quan trọng. Nếu chỉ thêm `DestroyRef.onDestroy(clearInterval)` cho timer đầu tiên mà bỏ qua các lần thay đổi, có thể để lại nhiều timer cũ hoạt động.

`effect()` được Angular quản lý theo injection context thông thường. Không tạo effect thủ công trong vòng lặp render hoặc dùng effect để sao chép state khi có thể biểu diễn dữ liệu suy ra bằng `computed()`. Với effect cấu hình `manualCleanup`, chủ sở hữu cần bảo đảm gọi `EffectRef.destroy()` theo chính sách đã chọn.

## 11. Async/await và Promise: guard khác với cancel

Một Promise không có API `unsubscribe()` của RxJS. Khi component khởi động một Promise, việc Angular hủy component **không tự hủy mọi công việc đứng sau Promise đó**.

Ví dụ sau dùng `fetch` và `AbortController` trong môi trường browser, kết hợp với `DestroyRef` để vừa cố gắng hủy I/O đang chờ, vừa ngăn cập nhật state khi component đã bị hủy:

~~~typescript
import {
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';

interface Profile {
  id: string;
  displayName: string;
}

type ProfileState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; value: Profile }
  | { status: 'error' };

@Component({
  selector: 'app-profile-reader',
  standalone: true,
  template: `
    <button type="button" (click)="load()">Tải hồ sơ</button>
    <p>Trạng thái: {{ state().status }}</p>
  `,
})
export class ProfileReaderComponent {
  private readonly destroyRef = inject(DestroyRef);
  private readonly controller = new AbortController();

  readonly state = signal<ProfileState>({ status: 'idle' });

  constructor() {
    this.destroyRef.onDestroy(() => this.controller.abort());
  }

  async load(): Promise<void> {
    if (this.destroyRef.destroyed) {
      return;
    }

    this.state.set({ status: 'loading' });

    try {
      const response = await fetch('/api/profile', {
        signal: this.controller.signal,
      });

      if (!response.ok) {
        throw new Error('HTTP ' + response.status);
      }

      const profile = await response.json() as Profile;

      // Promise đã hoàn tất nhưng component có thể không còn sống.
      if (this.destroyRef.destroyed) {
        return;
      }

      this.state.set({
        status: 'success',
        value: profile,
      });
    } catch {
      if (!this.destroyRef.destroyed) {
        this.state.set({ status: 'error' });
      }
    }
  }
}
~~~

Đây là ví dụ tối giản một controller theo vòng đời component; nếu cần nhiều lượt `load()` với chính sách hủy request cũ, phải thiết kế controller riêng cho từng request hoặc lựa chọn pipeline RxJS có `switchMap`.

**Phân biệt hai công việc:**

1. `controller.abort()` yêu cầu nguồn `fetch` dừng I/O đang chờ, khi giao thức cho phép.
2. `destroyRef.destroyed` kiểm tra **liệu còn được cập nhật state của owner hay không** sau một điểm `await`.

Kiểm tra `destroyed` không tự hủy một request. Ngược lại, abort không đủ để đảm bảo mọi continuation bất đồng bộ đã được ngăn, nhất là khi một phần công việc đã hoàn thành.

Nếu dùng `firstValueFrom(http.get(...))` trong một hàm `async`, Promise trả về không có `unsubscribe()` để component gọi. Có thể kết hợp một pipeline Observable với `takeUntilDestroyed` trước khi chuyển, nhưng nếu owner bị hủy trước khi có giá trị, `firstValueFrom` có thể reject `EmptyError` khi pipeline complete rỗng. Hãy xử lý đường đi này rõ ràng; với UI cần dữ liệu liên tục, thường nên giữ Observable/Signal thay vì chuyển sớm thành Promise.

## 12. HTTP trong Angular: hủy theo hai chiều độc lập

Một luồng tìm kiếm có **hai nguyên nhân cần hủy**:

1. Người dùng nhập từ khóa mới; request cũ không còn là nguồn kết quả phù hợp.
2. Component bị hủy; mọi request chỉ phục vụ component này không còn người tiêu thụ.

`switchMap` giúp giải quyết nguyên nhân thứ nhất. `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` giải quyết nguyên nhân thứ hai.

~~~mermaid
flowchart LR
    F["FormControl.valueChanges"] --> D["debounceTime"]
    D --> S["switchMap"]
    S --> A["HTTP request A"]
    S --> B["HTTP request B"]
    A -. "B đến: unsubscribe A" .-> S
    B --> U["Observable trạng thái UI"]
    U --> L["toSignal / AsyncPipe"]
    X["Component destroyed"] -. "unsubscribe toàn pipeline" .-> L
~~~

Ví dụ code ngắn dùng subscription chủ động để minh họa cả hai điểm dừng:

~~~typescript
import {
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

interface Item {
  id: number;
  name: string;
}

type SearchState =
  | { status: 'loading' }
  | { status: 'success'; items: Item[] }
  | { status: 'error' };

@Component({
  selector: 'app-search-owner',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="query" aria-label="Từ khóa tìm kiếm" />
    <p>Trạng thái: {{ state().status }}</p>
  `,
})
export class SearchOwnerComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  readonly query = new FormControl('', { nonNullable: true });
  readonly state = signal<SearchState>({ status: 'loading' });

  constructor() {
    this.query.valueChanges.pipe(
      startWith(this.query.value),
      debounceTime(300),
      distinctUntilChanged(),
      switchMap((query) =>
        this.http.get<Item[]>('/api/items', {
          params: { q: query.trim() },
        }).pipe(
          map((items): SearchState => ({
            status: 'success',
            items,
          })),
          startWith<SearchState>({ status: 'loading' }),
          catchError(() =>
            of<SearchState>({ status: 'error' })
          )
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe((nextState) => {
      this.state.set(nextState);
    });
  }
}
~~~

Ví dụ tập trung vào vòng đời, nên template chỉ hiển thị trạng thái và ô nhập, chưa liệt kê kết quả chi tiết. Ứng dụng cần cấu hình `provideHttpClient()` và backend `GET /api/items?q=...` phù hợp.

Khi `query` đổi, một giá trị mới sau debounce đến `switchMap` sẽ hủy subscription request trước rồi chuyển sang request mới. Khi component bị hủy, `takeUntilDestroyed` đóng subscription ngoài, kéo theo teardown của inner đang hoạt động. **Lưu ý:** do debounce đứng trước `switchMap`, request cũ chỉ được hủy khi từ khóa mới đi đến `switchMap`, không nhất thiết ngay ký tự đầu người dùng gõ.

Với `HttpClient`, unsubscribe thường khiến phía client hủy request đang chờ. Nó **không đảm bảo backend ngừng xử lý một giao dịch ghi đã được nhận**. Những thao tác như thanh toán hoặc tạo đơn phải dùng chính sách chống trùng, phiên bản hóa hoặc transaction phù hợp, thay vì dựa vào unsubscribe để hoàn tác.

## 13. Signals và NgRx: ai quản lý phần nào?

### Signals không cần unsubscribe chỉ để đọc

Khi một component có `signal()` và `computed()`, đọc `counter()` trong template không tạo subscription RxJS thủ công cần dọn. Angular theo dõi dependency theo cơ chế Signals. Tuy vậy, nếu bạn dùng timer, WebSocket hoặc Observable để **đổ dữ liệu vào Signal**, nguồn dữ liệu bên ngoài vẫn phải có teardown.

`toSignal` là cầu nối tự quản lý subscription theo context mặc định, còn `toObservable` tạo luồng khi cần dùng toán tử RxJS. Không nên tạo một `toSignal` mới mỗi lần gọi hàm từ template.

### NgRx Store và Effects thường có vòng đời dài hơn một trang

NgRx Store giúp sở hữu state chia sẻ và các thay đổi qua reducer; selector Observable hoặc `Store.selectSignal(...)` giúp đọc trạng thái. NgRx Effect lắng nghe luồng action và thường sống theo phạm vi đăng ký Effect/injector, có thể dài hơn nhiều trang.

- Component dùng `store.select(selector)` và subscribe thủ công thì **component** quản lý subscription của consumer ấy, ví dụ bằng `takeUntilDestroyed(componentDestroyRef)`.
- Nếu component chỉ hiển thị selector, `AsyncPipe` hoặc `Store.selectSignal(...)` thường giảm nhu cầu subscription thủ công.
- Effect đăng ký ở phạm vi root không nên được giả định sẽ dừng khi **một route component** bị hủy. Nếu request gắn với một trang cụ thể, cần thiết kế action hủy, chuyển phạm vi Effect hoặc thêm chính sách xử lý kết quả lỗi thời.
- NgRx SignalStore được cung cấp ở component sẽ có vòng đời khác SignalStore cung cấp ở root. Không có công cụ nào tự chọn đúng phạm vi thay bạn.

Một ví dụ chọn cách đọc state phù hợp:

~~~typescript
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';

// selectOpenOrderCount là selector do ứng dụng định nghĩa.
import { selectOpenOrderCount } from './order.selectors';

@Component({
  selector: 'app-open-order-badge',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<span>Số đơn mở: {{ count() }}</span>`,
})
export class OpenOrderBadgeComponent {
  readonly count = inject(Store).selectSignal(selectOpenOrderCount);
}
~~~

Đoạn code không cần `subscribe()` hoặc `takeUntilDestroyed` chỉ để đọc `count()` trong template. Nếu có tác động phụ như đo analytics cho mỗi emission, cần subscription/effect có owner và cleanup rõ ràng, không dùng `computed` chỉ để chạy side effect.

## 14. Kiểm thử DestroyRef và teardown theo component

Với Angular TestBed, có thể kiểm tra rằng một subscription còn hoạt động trước khi fixture bị hủy và ngừng nhận sự kiện sau `fixture.destroy()`.

### Test một subscriber gắn với component

~~~typescript
import {
  Component,
  DestroyRef,
  Injectable,
  OnInit,
  inject,
  signal,
} from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

@Injectable()
class TestEvents {
  private readonly inputSubject = new Subject<number>();
  readonly input$ = this.inputSubject.asObservable();

  emit(value: number): void {
    this.inputSubject.next(value);
  }
}

@Component({
  selector: 'app-test-listener',
  standalone: true,
  providers: [TestEvents],
  template: `<p>{{ latest() }}</p>`,
})
class TestListenerComponent implements OnInit {
  readonly events = inject(TestEvents);
  private readonly destroyRef = inject(DestroyRef);

  readonly latest = signal(-1);

  ngOnInit(): void {
    this.events.input$.pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe((value) => {
      this.latest.set(value);
    });
  }
}

describe('subscription cleanup', () => {
  it('không nhận thêm sự kiện sau khi component bị hủy', () => {
    const fixture = TestBed.createComponent(TestListenerComponent);
    fixture.detectChanges(); // Chạy ngOnInit, tạo subscription.

    const instance = fixture.componentInstance;

    instance.events.emit(10);
    expect(instance.latest()).toBe(10);

    fixture.destroy();

    // Nguồn Subject vẫn có thể next, nhưng consumer đã dừng.
    instance.events.emit(20);
    expect(instance.latest()).toBe(10);
  });
});
~~~

Test này không phụ thuộc thời gian thực. Nó minh họa rằng khi component bị hủy, subscription của component ngừng nghe, dù Subject mà ta giữ tham chiếu vẫn có thể phát giá trị.

### Test callback cleanup của service cấp component

~~~typescript
import {
  Component,
  DestroyRef,
  Injectable,
  inject,
} from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Injectable()
class TrackedResource {
  readonly released = jasmine.createSpy('released');

  constructor() {
    inject(DestroyRef).onDestroy(() => this.released());
  }
}

@Component({
  selector: 'app-resource-host',
  standalone: true,
  providers: [TrackedResource],
  template: `<p>Resource host</p>`,
})
class ResourceHostComponent {
  readonly resource = inject(TrackedResource);
}

describe('DestroyRef trong service scoped', () => {
  it('dọn service khi component owner bị hủy', () => {
    const fixture = TestBed.createComponent(ResourceHostComponent);
    const resource = fixture.componentInstance.resource;

    expect(resource.released).not.toHaveBeenCalled();

    fixture.destroy();

    expect(resource.released).toHaveBeenCalledTimes(1);
  });
});
~~~

Đây là test minh họa Jasmine trong môi trường Angular TestBed đã được cấu hình. Khi dự án dùng runner/assertion khác, điều chỉnh cú pháp test tương ứng.

### Các nhánh cần kiểm thử thêm

| Kịch bản | Điều cần xác minh |
|---|---|
| Component bị hủy trước khi HTTP trả response | Consumer không còn nhận response; request có thể đánh dấu canceled ở lớp HTTP testing |
| `Router.events` tiếp tục phát sau khi component bị hủy | Component cũ không cập nhật Signal/không thực hiện side effect |
| Timer được tạo bởi service cấp component | `clearInterval` được gọi khi fixture bị hủy |
| `effect` thay đổi tham số phụ thuộc | Cleanup timer cũ chạy trước khi effect tạo timer mới |
| `toSignal` từ luồng dài hạn | Không giữ subscription sau khi injection context bị hủy theo chế độ mặc định |
| Root service vẫn sống khi route component biến mất | Không gán nhầm vòng đời root với component |
| Promise hoàn tất sau khi component bị hủy | Guard `destroyRef.destroyed` ngăn cập nhật state cũ |
| Nguồn HTTP lỗi rồi có truy vấn mới | Pipeline tiếp tục nếu `catchError` được đặt ở đúng inner |
| `finalize` chạy sau unsubscribe | Chứng minh teardown, không suy ra request thành công |

Để kiểm thử RxJS timing thuần túy, dùng `TestScheduler`; với HTTP Angular, dùng `HttpTestingController` để kiểm soát thứ tự và response. **Không cần chạy một server thật** chỉ để kiểm thử quyền sở hữu subscription và DestroyRef.

## 15. Các lỗi thiết kế thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Rời trang nhưng console vẫn in dữ liệu route cũ | Subscription dài hạn trong component chưa cleanup | `AsyncPipe`/`toSignal`/`takeUntilDestroyed(componentRef)` |
| Có nhiều callback cho một sự kiện sau khi quay lại trang vài lần | Mỗi lần tạo component lại subscribe, subscription cũ vẫn còn | Gắn subscription với vòng đời mỗi component |
| Root service có `takeUntilDestroyed` nhưng component vẫn leak | Ref gắn với root, không với consumer component | Component tự unsubscribe hoặc dùng `AsyncPipe` |
| `takeUntilDestroyed()` báo lỗi injection context trong `ngOnInit` | Không truyền ref và gọi bên ngoài injection context | Inject `DestroyRef` vào field/constructor rồi truyền tường minh |
| WebSocket không đóng khi rời trang | Socket do component-scoped owner tạo nhưng thiếu cleanup | `onDestroy(() => socket.close())`; xác định owner phù hợp |
| Timer vẫn chạy sau khi Signal đổi cấu hình | Chỉ cleanup khi component destroy, không cleanup khi effect rerun | Dùng `effect(onCleanup)` cho resource phụ thuộc |
| Signal cục bộ vẫn bị set sau khi component hủy | Promise callback trả muộn hoặc subscription leak | Cancel nguồn khi có thể, guard `destroyed` ở continuation |
| Bỏ `unsubscribe` sau HTTP nên nghĩ chắc chắn leak | HTTP body thông thường complete tự nhiên | Quan tâm request pending khi view bị hủy; không dọn hai lần không cần thiết |
| `finalize` chạy nên UI báo “Lưu thành công” | `finalize` chạy cả khi lỗi hoặc unsubscribe | Phân biệt state `success/error/canceled` theo kết quả thật |
| `onDestroy` đã đăng ký nhưng gọi `unregister()` rồi bỏ quên tài nguyên | Unregister chỉ gỡ callback | Dọn tài nguyên trực tiếp hoặc giữ callback |
| Hủy listener khi route thay đổi nhưng đây là kết nối dùng chung | Owner quá ngắn, ảnh hưởng consumer khác | Đặt resource ở service có phạm vi sống phù hợp |
| Có lỗi API một lần thì subscription chính dừng mãi | `catchError` đặt ngoài pipeline dài hạn | Cân nhắc bắt lỗi trong inner và mô hình hóa state |
| Hủy HTTP mà backend vẫn ghi dữ liệu | Đồng nhất client cancellation với rollback | Thiết kế idempotency/versioning phía server |

**Dấu hiệu cần kiểm tra không chỉ là memory usage:** callback tăng theo số lần điều hướng, timer chạy ngầm, WebSocket nhân đôi, request lặp, sự kiện bị xử lý nhiều lần và cập nhật state của một view đã biến mất đều có thể chỉ ra sự sai lệch giữa **resource lifetime** và **owner lifetime**.

## 16. Bài thực hành: quyết định ai dọn resource

Xét một ứng dụng Angular bán hàng có các thành phần độc lập:

1. `OrderDetailComponent` subscribe `Router.events` để cập nhật breadcrumb của trang chi tiết.
2. `OrderFilterComponent` dùng `FormControl.valueChanges` lọc danh sách trên template.
3. `GlobalNotificationService` cung cấp WebSocket thông báo cho thanh điều hướng và nhiều route, được đăng ký ở root.
4. `StockChartComponent` tạo `ResizeObserver` để tính chiều rộng biểu đồ.
5. `OrderSearchComponent` gọi HTTP liên tục theo từ khóa, chỉ quan tâm kết quả mới nhất.
6. `ReportWidgetComponent` có Signal `intervalMs` và muốn thay đổi timer khi người dùng đổi tốc độ refresh.
7. Một hàm `async` gọi API, sau đó cập nhật Signal của component khi Promise resolve.

**Yêu cầu:**

- Xác định owner và thời điểm dọn tài nguyên của từng trường hợp.
- Với `OrderDetailComponent`, viết đường dùng `DestroyRef` và `takeUntilDestroyed` không cần Subject `destroy$`.
- Với `OrderFilterComponent`, chọn `AsyncPipe` hay `toSignal` nếu template chỉ đọc giá trị lọc; giải thích.
- Với WebSocket root, route bị hủy có nên đóng kết nối không? Nếu người dùng đăng xuất thì sao?
- Với `StockChartComponent`, nên dùng API cleanup nào của `ResizeObserver`?
- Với tìm kiếm HTTP, phân biệt vai trò của `switchMap` và `takeUntilDestroyed`.
- Với timer phụ thuộc `intervalMs`, chọn `DestroyRef.onDestroy` hay `effect(onCleanup)`, và vì sao?
- Với Promise trả về sau khi rời route, nên xử lý thế nào?
- Đề xuất ba kiểm thử teardown quan trọng.

### Gợi ý tự đối chiếu

`OrderDetailComponent` sở hữu subscription, không sở hữu Router: lấy `DestroyRef` qua `inject(DestroyRef)`, rồi dùng `router.events.pipe(takeUntilDestroyed(destroyRef))` để dừng khi component bị hủy. `OrderFilterComponent` có thể dùng `AsyncPipe` cho Observable hoặc `toSignal` nếu muốn có giá trị đồng bộ dễ suy ra; không subscribe thủ công chỉ để render.

WebSocket của root service thường **không nên bị đóng mỗi lần rời route**, vì nhiều consumer dùng chung. Tuy nhiên, **đăng xuất** là một sự kiện nghiệp vụ có thể yêu cầu `disconnect()` và xóa thông tin phiên ngay cả khi root injector chưa bị hủy.

`ResizeObserver` cần `disconnect()` khi không còn quan sát. Với tìm kiếm, `switchMap` thay request lỗi thời khi từ khóa mới đến, còn `takeUntilDestroyed` dọn cả pipeline khi component bị hủy. Với timer đổi tốc độ, `effect(onCleanup)` dọn timer cũ trước khi tạo timer mới và khi effect bị hủy; chỉ `onDestroy` là chưa đủ cho mỗi lần đổi interval.

Promise cần được **hủy công việc nguồn khi có cơ chế hủy** và kiểm tra `destroyRef.destroyed` trước khi cập nhật state sau `await`. Ba test có giá trị là: component không nhận `Router.events` sau `fixture.destroy()`; service cấp component gọi `disconnect()/clearInterval()` đúng một lần; request tìm kiếm đang chờ bị unsubscribe khi view bị hủy hoặc khi từ khóa mới thay thế nó.

## 17. Checklist trước khi kết thúc thiết kế

- [ ] Ai tạo resource và ai cần resource? Có một **owner** rõ ràng chưa?
- [ ] Scope của owner là component, route, service cấp component hay root?
- [ ] Với consumer Observable dài hạn, đã dùng `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` phù hợp chưa?
- [ ] Nếu gọi `takeUntilDestroyed()` ngoài injection context, đã truyền `DestroyRef` tường minh chưa?
- [ ] Service `providedIn: 'root'` có đang vô tình được xem là component-scoped không?
- [ ] Ngoài RxJS, listener/observer/timer/socket có callback cleanup qua `onDestroy` chưa?
- [ ] Với `effect` tạo resource theo dependency, đã cleanup **mỗi lần effect chạy lại** chưa?
- [ ] Với Promise, đã có cancel khi nguồn hỗ trợ và guard `destroyed` khi callback về muộn chưa?
- [ ] Khi HTTP bị unsubscribe, đã tránh giả định backend luôn rollback chưa?
- [ ] Đã kiểm thử không còn callback sau destroy, cleanup đúng số lần và không có subscription nhân đôi chưa?

**Nguyên tắc ghi nhớ:** `DestroyRef` không phải công cụ “dọn mọi thứ tự động”; nó là **mốc vòng đời** để resource owner đăng ký cleanup. `takeUntilDestroyed` nối mốc ấy với RxJS; `AsyncPipe` và `toSignal` có cơ chế quản lý subscription theo ngữ cảnh; `effect(onCleanup)` xử lý tài nguyên mỗi lần hiệu ứng phản ứng chạy lại. Khi phân biệt đúng **component ownership**, **service ownership** và **root injector lifetime**, ứng dụng Angular sẽ giảm rò rỉ và tránh xử lý dữ liệu sau khi nơi tiêu thụ đã biến mất.

### Tài liệu tham khảo

- [Angular — DestroyRef API](https://angular.dev/api/core/DestroyRef)
- [Angular — Unsubscribing with takeUntilDestroyed](https://angular.dev/ecosystem/rxjs-interop/take-until-destroyed)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Lifecycle hooks](https://angular.dev/guide/components/lifecycle)
- [Angular — Signals và effect cleanup](https://angular.dev/guide/signals)
- [Angular — Hierarchical dependency injection](https://angular.dev/guide/di/hierarchical-dependency-injection)
- [Angular — HttpClient](https://angular.dev/guide/http/making-requests)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [RxJS — Subscription](https://rxjs.dev/guide/subscription)
- [RxJS — finalize](https://rxjs.dev/api/operators/finalize)
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController)
- [MDN — ResizeObserver](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserver)
- [NgRx — Effects](https://ngrx.io/guide/effects)


