# takeUntilDestroyed cùng ngữ cảnh hoặc owner hủy phù hợp

Một component Angular có thể rời khỏi màn hình trong khi vẫn còn nhận dữ liệu từ **FormControl.valueChanges**, **router events**, **interval**, WebSocket hoặc một HTTP request chưa hoàn tất. Nếu subscription vẫn sống sau khi UI không còn sử dụng nó, callback có thể tiếp tục chạy, giữ tham chiếu tới component, tạo tác dụng phụ hoặc tiêu thụ tài nguyên không cần thiết.

**takeUntilDestroyed** trong **@angular/core/rxjs-interop** giúp buộc vòng đời của một RxJS subscription vào một **DestroyRef** của Angular. Điểm quan trọng không chỉ là thêm một toán tử “tự unsubscribe”, mà là **chọn đúng owner**: component, directive, service được cung cấp tại component, hay service cấp ứng dụng. Một DestroyRef sống lâu hơn công việc cần hủy không giải quyết đúng bài toán; đặt toán tử ở sai vị trí trong luồng bậc cao cũng có thể để lại inner Observable đang hoạt động.

Bài này thuộc chương **Vòng đời đăng ký** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng tới tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy request cũ và kiểm thử chuyển đổi trạng thái. Vì vậy, ta sẽ liên hệ takeUntilDestroyed với **HttpClient**, **switchMap**, **toSignal**, **AsyncPipe**, dịch vụ có scope khác nhau và các ca kiểm thử teardown.

Sau bài học, bạn có thể:

- Giải thích **subscription**, **teardown**, **complete**, **error**, **unsubscribe** và phạm vi hoạt động của **DestroyRef**.
- Phân biệt cách dùng **takeUntilDestroyed()** không đối số khi có *injection context* với **takeUntilDestroyed(destroyRef)** khi gọi ngoài ngữ cảnh đó.
- Lựa chọn **owner hủy phù hợp** cho component, directive, service và tác vụ có vòng đời ngắn hơn component.
- Đặt takeUntilDestroyed đúng vị trí khi kết hợp **switchMap**, **mergeMap**, **concatMap** hoặc **exhaustMap**.
- Không nhầm “component bị destroy” với “HTTP mới thay HTTP cũ” hoặc “tác vụ thành công”.
- Kiểm thử việc ngừng subscription, hủy HTTP còn chạy và không cập nhật state đã hết hiệu lực.

## 1. Bài toán gốc: Ai sở hữu subscription?

Khi gọi **subscribe()**, RxJS trả về một **Subscription**. Subscription đại diện cho vòng đời đang quan sát nguồn; gọi **unsubscribe()** yêu cầu chấm dứt quan sát và thực hiện **teardown** mà nguồn/toán tử đã đăng ký.

~~~typescript
import { interval } from 'rxjs';

const subscription = interval(1000).subscribe((value) => {
  console.log('Tick', value);
});

// Khi không còn cần theo dõi:
subscription.unsubscribe();
~~~

Với **interval**, teardown ngừng timer. Với **fromEvent**, teardown có thể gỡ listener. Với **HttpClient**, hủy subscription của request đang chạy thường kích hoạt việc abort ở phía client. Tuy nhiên, **unsubscribe không bảo đảm đảo ngược hành động mà server đã thực hiện**, và cũng không tự phát thông báo **complete** tới subscriber như một kết quả thành công.

Trong UI, câu hỏi cần trả lời là:

> Công việc này còn có ý nghĩa tới thời điểm nào, và **đối tượng nào biết chính xác thời điểm đó**?

Nếu một subscription phục vụ riêng màn hình sản phẩm, **component** thường là owner đúng. Nếu phục vụ một hộp thoại có vòng đời riêng, owner có thể là component của hộp thoại. Nếu kết nối nền của toàn ứng dụng phải tồn tại qua nhiều trang, owner của component ngắn hạn là sai; service hoặc một phiên làm việc có thể phù hợp hơn.

### Ba nguyên nhân kết thúc khác nhau

| Sự kiện | Ý nghĩa | Thường xảy ra khi |
| --- | --- | --- |
| Nguồn **complete** | Nguồn kết thúc bình thường theo giao thức Observable | HTTP trả body, **take(1)** nhận giá trị, nguồn hữu hạn xong |
| Nguồn **error** | Nguồn kết thúc vì lỗi | HTTP lỗi, toán tử phát error |
| Subscriber **unsubscribe** | Bên nhận không còn quan sát; nguồn được yêu cầu teardown | Component destroy, đổi truy vấn với **switchMap**, người dùng bấm hủy |

**finalize** của RxJS chạy khi subscription tương ứng kết thúc bởi cả ba nguyên nhân, nên không được dùng callback finalize để phát action **success**. Cần xác định kết quả nghiệp vụ từ dữ liệu hợp lệ và kênh lỗi riêng.

## 2. DestroyRef và injection context là gì?

**DestroyRef** là API Angular cho phép đăng ký callback chạy khi ngữ cảnh sở hữu nó bị phá hủy. Có thể nhận DestroyRef bằng **inject(DestroyRef)** trong một *injection context* hợp lệ.

Ví dụ một component standalone:

~~~typescript
import {
  Component,
  DestroyRef,
  inject,
} from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-example',
  template: '<p>Ví dụ vòng đời</p>',
})
export class ExampleComponent {
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    this.destroyRef.onDestroy(() => {
      console.log('Component owner bị hủy');
    });
  }
}
~~~

Callback thuộc về **DestroyRef được inject**, không thuộc về biến đặt tên gì. Với component, DestroyRef thường có vòng đời của chính component/view. Với service, vòng đời phụ thuộc vào **injector đã tạo service**; không thể suy ra rằng mọi service sẽ bị destroy cùng component gọi nó.

**Injection context** là khoảng code mà Angular cho phép gọi **inject()** để lấy dependency, ví dụ lúc khởi tạo trường instance của component/service do Angular tạo hoặc trong constructor. Một callback lifecycle như **ngOnInit()**, handler click hoặc callback của timer **không tự trở thành injection context** chỉ vì nó nằm trong component.

### Sơ đồ ownership

~~~mermaid
flowchart TB
    A["Root / Environment Injector"] --> B["Service providedIn: root"]
    A --> C["Component A"]
    A --> D["Component B"]
    C --> E["Component-scoped Service A"]
    D --> F["Component-scoped Service B"]
    C --> G["View/Directive thuộc A"]
    B --> H["Subscription sống theo root"]
    E --> I["Subscription sống theo injector của A"]
    G --> J["Subscription sống theo view/directive"]
~~~

Sơ đồ mô tả **vòng đời khái niệm**: component con/service ở cùng một view không phải lúc nào cũng có cùng chính xác DestroyRef. Điều cần kiểm tra là **DestroyRef của owner thực tế được inject hoặc truyền vào**, thay vì chỉ nhìn tên lớp.

## 3. Cú pháp takeUntilDestroyed: không đối số và truyền DestroyRef

Angular cung cấp toán tử **takeUntilDestroyed<T>(destroyRef?: DestroyRef)** trong **@angular/core/rxjs-interop**.

### Trường hợp A — Gọi khi đang ở injection context

~~~typescript
import { Component, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval } from 'rxjs';

@Component({
  standalone: true,
  selector: 'app-clock',
  template: '<p>Tick: {{ ticks() }}</p>',
})
export class ClockComponent {
  readonly ticks = signal(0);

  constructor() {
    interval(1000).pipe(
      takeUntilDestroyed(),
    ).subscribe(() => {
      this.ticks.update((count) => count + 1);
    });
  }
}
~~~

Trong **constructor**, Angular đang tạo component và có injection context. **takeUntilDestroyed()** có thể tự inject DestroyRef tương ứng. Khi component bị destroy, subscription sẽ kết thúc nhờ toán tử, và timer được dọn.

Một cách tương đương là tạo Observable ở **field initializer** chạy trong injection context:

~~~typescript
readonly ticks$ = interval(1000).pipe(takeUntilDestroyed());
~~~

Nếu chỉ định nghĩa **ticks$** mà chưa có ai subscribe, chưa có timer chạy; toán tử chỉ cung cấp quy tắc kết thúc cho các subscription khi được tạo.

### Trường hợp B — Gọi trong ngOnInit hoặc method thông thường

~~~typescript
import {
  Component,
  DestroyRef,
  OnInit,
  inject,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval } from 'rxjs';

@Component({
  standalone: true,
  selector: 'app-clock-on-init',
  template: '<p>Tick: {{ ticks }}</p>',
})
export class ClockOnInitComponent implements OnInit {
  private readonly destroyRef = inject(DestroyRef);
  ticks = 0;

  ngOnInit(): void {
    interval(1000).pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(() => {
      this.ticks++;
    });
  }
}
~~~

**ngOnInit() không mặc định là injection context**, nên gọi **takeUntilDestroyed()** ở đó **không truyền đối số** có thể dẫn tới lỗi Angular dạng **NG0203: inject() must be called from an injection context**.

Cách an toàn là lấy DestroyRef ở **field initializer/constructor**, rồi **truyền tường minh** cho takeUntilDestroyed trong ngOnInit, event handler, callback hoặc method service.

### Một điều dễ hiểu sai

Việc tạo đối tượng Observable trong constructor **không bắt buộc** mọi nơi subscribe vào nó phải có injection context. **takeUntilDestroyed()** cần injection context tại **thời điểm gọi hàm tạo toán tử** để lấy DestroyRef. Một khi đã có DestroyRef hợp lệ, subscription có thể được tạo sau theo vòng đời đó.

**Không dùng runInInjectionContext chỉ để né việc truyền DestroyRef** khi code của bạn đơn giản có thể nhận DestroyRef tường minh. Việc đưa ngữ cảnh inject vào một method tùy ý khiến quan hệ ownership khó nhìn hơn nếu không có lý do cụ thể.

## 4. Chọn đúng owner: component, directive hay service?

Cùng một câu **takeUntilDestroyed()** có ý nghĩa khác nhau tùy nơi DestroyRef được lấy.

| Nơi tạo subscription | DestroyRef thường gắn với | Có phù hợp khi? | Nguy cơ nếu chọn sai |
| --- | --- | --- | --- |
| Component | Component/view đó | Quan sát form, router, event hoặc HTTP dành riêng màn hình | Nếu component sống lâu nhưng tác vụ cần hủy sớm, owner vẫn quá rộng |
| Directive | View/directive đó | Quan sát DOM hoặc host event của directive | Không nên dùng owner khác sống lâu hơn directive |
| Service trong **providers: [Service]** của component | Injector phù hợp với provider cấp component | Tài nguyên chỉ phục vụ instance component đó | Cần bảo đảm service không được chia sẻ ngoài phạm vi dự kiến |
| Service **providedIn: 'root'** | Injector/root của ứng dụng | Kết nối hoặc tài nguyên có chủ đích sống toàn ứng dụng | Destroy component **không** làm DestroyRef của root service bị hủy |
| Một phiên công việc độc lập | Cần owner hoặc tín hiệu hủy phiên riêng | Request mới thay request cũ, người dùng bấm Cancel | Chỉ gắn vào component không đủ để hủy phiên sớm |

Vòng đời service gắn với **nơi Angular cung cấp và tạo instance**. Một service được khai báo **providedIn: 'root'** vẫn là singleton cấp root dù được inject từ component có vòng đời ngắn. Ngược lại, một service nằm trong **providers** của component được tạo trong phạm vi injector cấp component và có thể dọn tài nguyên khi injector đó bị destroy.

### Ví dụ service root không thể đoán được component đã rời đi

~~~typescript
import { Injectable } from '@angular/core';
import { interval } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Injectable({ providedIn: 'root' })
export class AppHeartbeatService {
  constructor() {
    interval(1000).pipe(
      takeUntilDestroyed(),
    ).subscribe(() => {
      console.log('Heartbeat cấp ứng dụng');
    });
  }
}
~~~

Code này hợp lệ nếu **heartbeat thực sự cần sống suốt phiên ứng dụng** và việc khởi tạo service có chủ đích. Nhưng nếu component A inject service rồi rời màn hình, **heartbeat không tự dừng**, vì DestroyRef của service root không bị phá hủy cùng component A.

Nếu heartbeat chỉ dùng để hiển thị trên component A, subscription nên được tạo ở A và dùng **DestroyRef của A**, hoặc service được cung cấp theo vòng đời component.

### Hướng thiết kế phổ biến

**Service có thể trả Observable mà không subscribe**. Component là nơi tiêu thụ và sở hữu subscription:

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export type Product = { id: number; name: string };

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  find(query: string): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>('/api/products', {
      params: { q: query },
    });
  }
}
~~~

Đây là service root **không sở hữu subscription của component**. Nó tạo nguồn theo từng lời gọi, nhưng component quyết định khi nào subscribe, khi nào hủy. Cách này giữ ranh giới vòng đời rõ ràng và tránh biến một API thuần dữ liệu thành singleton giữ nhiều subscription không có owner phù hợp.

## 5. Ví dụ Angular hoàn chỉnh: FormControl, HTTP và owner component

Yêu cầu:

1. Người dùng nhập từ khóa và kết quả tìm kiếm được cập nhật.
2. Khi nhập từ khóa mới, bỏ request cũ bằng **switchMap**.
3. Khi component bị hủy, dọn **toàn bộ subscription**, kể cả HTTP đang chạy.
4. Trạng thái **loading/success/empty/error** phải thuộc về truy vấn hiện hành.

Ví dụ dưới đây dùng **ReactiveFormsModule**, **HttpClient** và **Signals**. Giả định ứng dụng đã có **provideHttpClient()** trong providers và **ProductsApi** ở phần trước.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
  timer,
} from 'rxjs';
import { ProductsApi } from './products-api';
import type { Product } from './products-api';

type SearchState =
  | { status: 'idle' }
  | { status: 'loading'; query: string }
  | {
      status: 'success';
      query: string;
      products: readonly Product[];
    }
  | { status: 'empty'; query: string }
  | { status: 'error'; query: string; message: string };

@Component({
  standalone: true,
  selector: 'app-products-search',
  imports: [ReactiveFormsModule],
  templateUrl: './products-search.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProductsSearchComponent {
  private readonly api = inject(ProductsApi);
  private readonly destroyRef = inject(DestroyRef);

  readonly query = new FormControl('', { nonNullable: true });

  readonly state = signal<SearchState>({ status: 'idle' });

  constructor() {
    this.query.valueChanges.pipe(
      map((value) => value.trim()),
      distinctUntilChanged(),

      // Có từ khóa mới là hủy ngay timer/HTTP của từ khóa cũ.
      switchMap((query) => {
        if (query === '') {
          return of<SearchState>({ status: 'idle' });
        }

        return timer(250).pipe(
          switchMap(() =>
            this.api.find(query).pipe(
              map((products): SearchState =>
                products.length > 0
                  ? { status: 'success', query, products }
                  : { status: 'empty', query },
              ),
              catchError(() =>
                of<SearchState>({
                  status: 'error',
                  query,
                  message: 'Không tải được danh sách sản phẩm.',
                }),
              ),
            ),
          ),
          startWith({ status: 'loading', query } as SearchState),
        );
      }),

      // Đặt SAU switchMap: hủy cả subscription và inner đang chạy.
      takeUntilDestroyed(this.destroyRef),
    ).subscribe((nextState) => this.state.set(nextState));
  }
}
~~~

Template:

~~~html
<label for="query">Tìm sản phẩm</label>
<input id="query" type="search" [formControl]="query" />

@let view = state();

@switch (view.status) {
  @case ('idle') {
    <p>Nhập từ khóa để tìm.</p>
  }
  @case ('loading') {
    <p role="status">Đang tìm theo "{{ view.query }}"...</p>
  }
  @case ('success') {
    <ul>
      @for (product of view.products; track product.id) {
        <li>{{ product.name }}</li>
      }
    </ul>
  }
  @case ('empty') {
    <p>Không có kết quả phù hợp.</p>
  }
  @case ('error') {
    <p role="alert">{{ view.message }}</p>
  }
}
~~~

**Phân chia trách nhiệm:**

- **FormControl.valueChanges** cung cấp nhiều sự kiện; đây thường là luồng sống theo component, không tự hoàn tất sau một lần nhập.
- **switchMap** là cơ chế **hủy ý định cũ ngay khi ý định mới tới**; **timer(250)** nằm bên trong để vẫn trì hoãn gửi HTTP.
- **HttpClient** trả Observable cold, mỗi subscription bắt đầu request; hủy subscription đang chạy có thể abort HTTP ở client.
- **startWith** chuyển ngay sang loading của truy vấn mới; **map/catchError** định nghĩa success, empty, error.
- **Signal** là nguồn trạng thái hiện thời mà template đọc đồng bộ.
- **takeUntilDestroyed(this.destroyRef)** gắn toàn bộ chuỗi vào vòng đời component, thay vì chỉ gắn việc hủy vào một HTTP cụ thể.

**Lưu ý UX:** trạng thái loading ở đây bao gồm cả **250 ms chờ trước HTTP**. Nếu giao diện cần phân biệt thời gian chờ debounce và request đang chạy, có thể bổ sung **waiting** và **loading** riêng. Điều này không thay đổi quy tắc ownership.

### Vì sao không đặt takeUntilDestroyed vào riêng mỗi HTTP?

Nếu chỉ bọc HTTP bên trong mà không dọn subscription của **valueChanges**, sau khi component bị destroy, luồng sự kiện ngoài có thể còn được đăng ký. Tùy nguồn, việc đó giữ reference và tạo công việc về sau. Khi quản lý một subscription thủ công, đặt takeUntilDestroyed ở **cuối chuỗi kết quả** giúp bao phủ toàn bộ.

Nếu mỗi inner có tài nguyên riêng cần cleanup, có thể thêm **finalize** ngay trong inner. Nhưng callback finalize chạy cả khi thành công, lỗi và bị hủy, nên không được dùng nó để xác nhận thành công nghiệp vụ.


## 6. Sai vị trí trong luồng bậc cao: takeUntilDestroyed trước switchMap

Đây là lỗi quan trọng nhất khi quản lý vòng đời với **switchMap**:

~~~typescript
// KHÔNG NÊN: hủy outer nhưng inner có thể còn tiếp tục.
this.query.valueChanges.pipe(
  takeUntilDestroyed(this.destroyRef),
  switchMap((query) => this.api.find(query)),
).subscribe((items) => {
  this.results.set(items);
});
~~~

Khi component bị destroy:

1. **takeUntilDestroyed** gửi tín hiệu hoàn tất xuống phần luồng **sau nó**, vì notifier phá hủy đã phát.
2. **switchMap** thấy **outer source hoàn tất**.
3. Nhưng theo hợp đồng **switchMap**, outer complete không nhất thiết hủy inner hiện hành; nó có thể **chờ inner complete** trước khi hoàn tất kết quả.
4. HTTP inner chưa xong có thể vẫn được subscribe và callback **results.set(...)** có thể chạy sau khi component đã bị destroy.

Điều này không mâu thuẫn với việc switchMap **hủy inner cũ khi outer phát một giá trị mới**. **Outer next** và **outer complete** là hai sự kiện khác nhau. Khi có truy vấn B, switchMap hủy inner A; nhưng khi outer complete, nó không mặc định coi đó là yêu cầu hủy inner cuối.

### Vị trí đúng để hủy cả chuỗi

~~~typescript
this.query.valueChanges.pipe(
  switchMap((query) => this.api.find(query)),
  takeUntilDestroyed(this.destroyRef),
).subscribe((items) => {
  this.results.set(items);
});
~~~

Ở đây, **takeUntilDestroyed** nằm **sau switchMap**. Khi destroy xảy ra, nó ngừng subscription **toàn bộ chuỗi kết quả**, kéo theo unsubscribe đối với outer **và** inner HTTP đang hoạt động.

~~~text
Sơ đồ lỗi:
valueChanges ── takeUntilDestroyed ── switchMap ── subscribe
                     │                      │
 destroy ──> outer complete               inner có thể đợi hoàn tất

Sơ đồ đúng:
valueChanges ── switchMap ── takeUntilDestroyed ── subscribe
                                  │
 destroy ──> unsubscribe toàn bộ subscription, gồm inner
~~~

### Liên hệ concatMap, mergeMap và exhaustMap

Các toán tử flattening quản lý inner khác nhau:

| Toán tử | Khi outer phát giá trị mới | Khi outer complete | Vì sao vị trí hủy quan trọng? |
| --- | --- | --- | --- |
| **switchMap** | Hủy inner cũ, chuyển sang inner mới | Có thể đợi inner hiện hành xong | Inner HTTP cuối có thể sống sau destroy nếu chỉ complete outer |
| **concatMap** | Xếp hàng công việc, xử lý lần lượt | Có thể xử lý hết hàng đợi và các inner còn lại | Công việc còn trong queue có thể tiếp tục |
| **mergeMap** | Cho nhiều inner hoạt động đồng thời | Đợi các inner còn sống xong | Nhiều inner có thể tiếp tục sau destroy |
| **exhaustMap** | Bỏ giá trị mới khi inner hiện hành đang chạy | Có thể đợi inner hiện hành xong | Inner đang chạy vẫn chưa được hủy |

Với subscription thủ công, **đặt takeUntilDestroyed ở cuối chuỗi kết quả sau các toán tử tạo inner** là một nguyên tắc thực dụng và an toàn. Không nhất thiết nó phải là toán tử *cuối cùng* trong mọi biểu thức, nhưng nó phải **bao phủ phạm vi chứa các công việc cần hủy**. Các toán tử được đặt *sau nó* cũng có thể thay đổi hợp đồng hoàn tất/đăng ký, nên cần hiểu toàn bộ chuỗi.

**Ngoại lệ có chủ đích:** nếu bạn thực sự muốn outer ngừng nhận việc mới nhưng để công việc đang chạy kết thúc (ví dụ một giao dịch phải hoàn tất), đó là một chính sách nghiệp vụ khác. Không coi chính sách đó là cleanup mặc định của component.

## 7. Hủy vì component chết khác với hủy một phiên công việc

**takeUntilDestroyed** trả lời câu hỏi: **Owner Angular này còn tồn tại không?** Nó không tự giải quyết việc một tác vụ cần dừng khi **từ khóa đổi**, **người dùng bấm Hủy**, **hết phiên đăng nhập**, **đóng panel** trong khi component cha vẫn sống hoặc **timeout**.

Đó là các **điều kiện hủy nghiệp vụ** cần được mô hình hóa riêng.

| Tín hiệu hủy | Owner phù hợp | Cơ chế thường dùng |
| --- | --- | --- |
| Component/directive bị destroy | DestroyRef của component/directive | **takeUntilDestroyed(destroyRef)** |
| Người dùng nhập truy vấn mới | Ý định tìm kiếm hiện hành | **switchMap** |
| Người dùng bấm Cancel | Phiên tải đang chạy | **takeUntil(cancel$)**, hủy subscription có chủ đích, hoặc action canceled |
| Màn hình con/panel đóng nhưng component cha còn | Panel hoặc session của panel | DestroyRef của panel, hoặc notifier đóng panel |
| Người dùng logout trong khi app vẫn chạy | Session đăng nhập | Notifier/action logout, reset session và hủy request liên quan |
| Hết deadline | Phiên tác vụ | **timeout**, deadline hoặc tín hiệu hủy độc lập |
| Tác vụ thành công | Hợp đồng nguồn Observable | **next** hợp lệ và **complete**, không phải destroy |

### Kết hợp owner và tín hiệu hủy phiên

Giả sử một component tải báo cáo và có nút **Hủy**. Component vẫn tồn tại sau khi hủy; vì thế chỉ dùng DestroyRef là **không đủ**. Bạn cần một notifier theo **phiên**.

~~~typescript
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { Subject, finalize, takeUntil } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ReportsApi } from './reports-api';

@Component({
  standalone: true,
  selector: 'app-report',
  templateUrl: './report.html',
})
export class ReportComponent {
  private readonly api = inject(ReportsApi);
  private readonly destroyRef = inject(DestroyRef);

  private cancelCurrent?: Subject<void>;
  readonly status = signal<'idle' | 'loading' | 'success' | 'error' | 'canceled'>(
    'idle',
  );

  start(): void {
    // Phiên mới thay phiên cũ: hủy phiên cũ trước.
    this.cancel();

    const cancel$ = new Subject<void>();
    this.cancelCurrent = cancel$;
    this.status.set('loading');

    this.api.load().pipe(
      takeUntil(cancel$),
      finalize(() => {
        if (this.cancelCurrent === cancel$) {
          this.cancelCurrent = undefined;
        }
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe({
      next: () => this.status.set('success'),
      error: () => this.status.set('error'),
    });
  }

  cancel(): void {
    const cancel$ = this.cancelCurrent;
    if (!cancel$) return;

    this.status.set('canceled');
    cancel$.next();
    cancel$.complete();
    this.cancelCurrent = undefined;
  }
}
~~~

Template cho ví dụ:

~~~html
<button type="button" (click)="start()">Tải báo cáo</button>
<button type="button" (click)="cancel()">Hủy</button>
<p role="status">Trạng thái: {{ status() }}</p>
~~~

**Giả định:** **ReportsApi.load()** trả một Observable **một kết quả thành công rồi complete**, như một HttpClient request thông thường. Trong ứng dụng thực tế, cần khai báo **ReportsApi** và cân nhắc cách hiển thị kết quả. Ví dụ chỉ tập trung phân biệt hủy phiên với hủy component.

Có hai lưu ý:

- **takeUntil(cancel$)** làm luồng downstream **complete** khi cancel$ phát. Vì thế **không dispatch success trong complete handler**; ví dụ chỉ chuyển sang success khi nhận **next** hợp lệ của API.
- Nếu component bị destroy, **takeUntilDestroyed** vẫn hủy subscription ngay cả khi chưa có thao tác cancel. Nếu hủy phiên bằng nút Cancel, component vẫn có thể bắt đầu phiên mới.

Nếu API có thể phát **nhiều giá trị trung gian**, không dùng mọi next để báo success. Khi đó hãy phát một **kết quả cuối có status success** hoặc xử lý completion theo một giao thức nghiệp vụ rõ ràng. Tương tự, nếu API có thể **complete rỗng**, không có next success; UI cần quy tắc riêng để tránh trạng thái loading bị giữ mãi.

### Rủi ro bất đồng bộ trong phiên mới

Nếu một phiên cũ bị hủy, **finalize** của nó vẫn chạy. Đừng để finalizer cũ đặt **status = idle** sau khi phiên mới đã chuyển sang loading. Có thể dùng **requestId** hoặc so sánh **identity của cancel$** như trong ví dụ để chỉ cleanup tài nguyên thuộc phiên đang sở hữu.

Với luồng ý định mới-thắng-cũ, **switchMap** thường giúp tránh nhiều thao tác imperative và giảm nguy cơ kết quả cũ ghi đè kết quả mới.

## 8. Service có vòng đời đúng: provider trong component

Nếu một service chủ động giữ subscription vì nó phục vụ một khu vực UI duy nhất, cách rõ ràng là cung cấp nó tại component. Ví dụ một service polling được tạo khi component mở và dừng khi component bị hủy.

~~~typescript
import {
  DestroyRef,
  Injectable,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { catchError, exhaustMap, of, timer } from 'rxjs';

type StatusSnapshot = {
  activeJobs: number;
};

@Injectable()
export class PanelStatusStore {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  readonly snapshot = signal<StatusSnapshot | null>(null);

  constructor() {
    timer(0, 5000).pipe(
      // Nếu request cũ chưa xong, bỏ tick polling mới.
      exhaustMap(() =>
        this.http.get<StatusSnapshot>('/api/status').pipe(
          catchError(() => of(null)),
        ),
      ),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe((value) => {
      this.snapshot.set(value);
    });
  }
}
~~~

Component sở hữu service:

~~~typescript
import { Component, inject } from '@angular/core';
import { PanelStatusStore } from './panel-status-store';

@Component({
  standalone: true,
  selector: 'app-status-panel',
  providers: [PanelStatusStore],
  templateUrl: './status-panel.html',
})
export class StatusPanelComponent {
  readonly store = inject(PanelStatusStore);
}
~~~

~~~html
@if (store.snapshot(); as status) {
  <p>Đang chạy {{ status.activeJobs }} công việc</p>
} @else {
  <p>Chưa có dữ liệu trạng thái</p>
}
~~~

Khi một **StatusPanelComponent** được tạo, Angular tạo một **PanelStatusStore** trong phạm vi provider của component. Store bắt đầu polling; khi component/injector sở hữu store bị destroy, DestroyRef tương ứng kích hoạt **takeUntilDestroyed**, giải phóng subscription tổng hợp và HTTP đang chạy.

Trong ví dụ, **catchError** nằm bên trong HTTP của từng tick nên một lần lỗi không giết vòng polling bên ngoài. **exhaustMap** bỏ tick mới khi request cũ chưa hoàn tất; đây là quyết định nghiệp vụ phù hợp với polling không muốn chồng lấn. Nếu phải chắc chắn có một poll ngay sau mỗi lần xong, cần thiết kế nhịp khác thay vì chỉ dùng exhaustMap.

**Không đổi @Injectable() thành providedIn: 'root' mà vẫn mặc định vòng đời như cũ.** Khi đó store có thể trở thành singleton và subscription của nó chỉ kết thúc khi root injector bị destroy, dù panel đã rời màn hình. Cần lựa chọn phạm vi provider dựa trên **vòng đời dữ liệu và tài nguyên**, không chỉ tiện inject.

## 9. AsyncPipe và toSignal: khi không cần subscribe thủ công

**takeUntilDestroyed** đặc biệt hữu ích khi bạn **thực sự cần subscribe thủ công** để thực hiện một side effect. Nhưng trong Angular, nhiều subscription cho **dữ liệu hiển thị** đã có owner rõ ràng qua binding.

### AsyncPipe

~~~typescript
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { ProductsApi } from './products-api';

@Component({
  standalone: true,
  selector: 'app-products-panel',
  imports: [AsyncPipe],
  templateUrl: './products-panel.html',
})
export class ProductsPanelComponent {
  private readonly api = inject(ProductsApi);
  readonly products$ = this.api.find('angular');
}
~~~

~~~html
@if (products$ | async; as products) {
  <p>{{ products.length }} sản phẩm</p>
}
~~~

**AsyncPipe** subscribe Observable khi view dùng giá trị, cập nhật view khi có emission, và unsubscribe khi view/binding bị hủy hoặc nguồn của binding thay đổi. Đối với trường hợp chỉ hiển thị dữ liệu, không cần vừa dùng AsyncPipe vừa tự subscribe cùng một HTTP Observable cold — việc đó có thể tạo hai request.

### toSignal

~~~typescript
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ProductsApi } from './products-api';

@Component({
  standalone: true,
  selector: 'app-products-signal',
  templateUrl: './products-signal.html',
})
export class ProductsSignalComponent {
  private readonly api = inject(ProductsApi);

  readonly products = toSignal(this.api.find('angular'));
}
~~~

~~~html
<p>Số sản phẩm: {{ products()?.length ?? 'Đang tải...' }}</p>
~~~

**toSignal** tạo subscription để cập nhật Signal và tự quản lý vòng đời theo injection context phù hợp khi dùng cách mặc định. Nếu Observable chưa phát ngay, Signal có thể chứa **undefined**; ví dụ template đã xử lý bằng dấu **?** và **??**.

Với nguồn HTTP có khả năng error, nên **catchError** và chuyển lỗi thành **trạng thái có kiểu** trước khi chuyển sang Signal, hoặc chủ động xác định cách xử lý lỗi của toSignal. Không coi **toSignal** là bằng chứng request chắc chắn thành công.

**Lưu ý:** tùy chọn **manualCleanup** của toSignal thay đổi chính sách tự dọn của nó. Không bật tùy chọn đó chỉ để “đỡ phải truyền DestroyRef” nếu nguồn là luồng lâu dài và owner cần giải phóng tài nguyên.

### So sánh lựa chọn

| Cách tiêu thụ | Owner chính | Dùng khi |
| --- | --- | --- |
| **AsyncPipe** | View/binding Angular | Template tiêu thụ Observable trực tiếp |
| **toSignal** | Injection context hoặc chính sách cleanup cấu hình | Template muốn đọc Signal đồng bộ từ Observable |
| **subscribe() + takeUntilDestroyed** | DestroyRef truyền hoặc được inject | Side effect cần subscribe thủ công |
| **Service giữ subscription sống dài** | Injector của service hoặc session được thiết kế | Kết nối nền, cache/polling dùng chung có owner rõ ràng |

Dùng **toSignal** và **AsyncPipe** không có nghĩa không cần quan tâm **switchMap** hoặc hủy request cũ. Chúng giải quyết **hủy subscription khi binding/component chết**; chính sách thay thế yêu cầu theo truy vấn vẫn là trách nhiệm của luồng sự kiện.


## 10. Nguồn chia sẻ: hủy consumer không nhất thiết dừng upstream

Một Observable dùng chung có thể có **nhiều subscriber**. Nếu một component hủy subscription của nó, các component khác vẫn có thể cần dữ liệu, nên **upstream không nhất thiết bị hủy**. Phải phân biệt vòng đời của **consumer** với vòng đời của **nguồn chia sẻ**.

Ví dụ service root chia sẻ một HTTP Observable:

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { shareReplay } from 'rxjs';
import type { Product } from './products-api';

@Injectable({ providedIn: 'root' })
export class SharedProductsService {
  private readonly http = inject(HttpClient);

  readonly products$ = this.http.get<readonly Product[]>(
    '/api/products',
  ).pipe(
    shareReplay({
      bufferSize: 1,
      refCount: true,
    }),
  );
}
~~~

Giả sử A và B cùng subscribe vào **products$**. Với **refCount: true**, trước khi nguồn hoàn tất, nếu A rời màn hình nhưng B vẫn còn subscribe, nguồn HTTP dùng chung vẫn có consumer nên thường tiếp tục. Nếu **tất cả consumer rời đi trước khi nguồn hoàn tất**, upstream có thể bị unsubscribe, khiến request HTTP bị hủy ở client.

Nếu HTTP đã complete và kết quả được shareReplay cache, người đăng ký đến sau có thể nhận kết quả được giữ lại ngay mà không bắt đầu request mới. **refCount: true không tự định nghĩa chính sách hết hạn cache sau complete**; dữ liệu có thể trở nên cũ. Muốn refresh sau khi server thay đổi, cần thiết kế cache invalidation, trigger làm mới hoặc thay Observable.

Nếu dùng **refCount: false**, sau khi upstream bắt đầu, nó có thể tiếp tục ngay cả khi mọi consumer unsubscribe, tùy nguồn và cấu hình chia sẻ. Điều đó có thể phù hợp với công việc cần hoàn tất một lần, nhưng không phù hợp nếu chỉ nên tồn tại khi màn hình còn mở.

### Owner của loading cũng phải rõ

Nếu component A unsubscribe trong khi component B còn dùng chung nguồn, **finalize của subscription ở A vẫn chạy**, nhưng việc đó không chứng minh upstream đã hoàn tất. Đừng để finalizer của A xóa một cờ **globalLoading** đang mô tả nguồn dùng chung.

Có thể chọn một trong hai cách:

- **Trạng thái tải theo consumer**: mỗi component hiển thị loading cho nhu cầu của chính nó, hủy state khi component rời đi.
- **Trạng thái tải theo nguồn chia sẻ**: store/service quản lý trạng thái upstream và nhiều consumer đọc chung; vòng đời store và cache phải được định nghĩa.

Với yêu cầu trạng thái dùng chung toàn ứng dụng, một store bằng **Signals/NgRx** thường dễ kiểm soát hơn việc để mỗi component viết nhiều subscribe và nhiều cờ loading lên cùng một singleton.

## 11. NgRx Effect và DestroyRef: khác vòng đời component

NgRx Effect thường được đăng ký tại injector tương ứng (nhiều ứng dụng đăng ký ở root hoặc một phạm vi feature). **Subscription của Effect không mặc định kết thúc khi một component cụ thể bị destroy**. Vì vậy, dùng **takeUntilDestroyed()** với DestroyRef của một effect/service cấp root không phải cách để tự hủy request khi người dùng rời một màn hình con.

Trong Effect, nên biểu đạt **chính sách hủy thuộc nghiệp vụ**: action mới thay request cũ, action cancel hoặc logout hủy phiên; vòng đời cung cấp Effect giải quyết việc dọn khi phạm vi Effect thực sự bị destroy.

Ví dụ action cho một lượt tải sản phẩm:

~~~typescript
import { createAction, props } from '@ngrx/store';

export type Product = { id: string; name: string };

export const loadProduct = createAction(
  '[Product Page] Load',
  props<{ id: string }>(),
);

export const cancelProductLoad = createAction('[Product Page] Cancel Load');

export const productLoaded = createAction(
  '[Product API] Loaded',
  props<{ product: Product }>(),
);

export const productLoadFailed = createAction(
  '[Product API] Load Failed',
  props<{ message: string }>(),
);
~~~

Effect minh họa:

~~~typescript
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { HttpClient } from '@angular/common/http';
import { catchError, map, of, switchMap, takeUntil } from 'rxjs';
import {
  cancelProductLoad,
  loadProduct,
  productLoaded,
  productLoadFailed,
} from './product.actions';
import type { Product } from './product.actions';

@Injectable()
export class ProductEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(loadProduct),
      switchMap(({ id }) =>
        this.http.get<Product>(
          '/api/products/' + encodeURIComponent(id),
        ).pipe(
          map((product) => productLoaded({ product })),
          catchError(() =>
            of(productLoadFailed({
              message: 'Không tải được sản phẩm',
            })),
          ),
          takeUntil(this.actions$.pipe(ofType(cancelProductLoad))),
        ),
      ),
    ),
  );
}
~~~

Trong ví dụ:

- Một **loadProduct** mới khiến **switchMap** hủy inner tải trước, nếu còn chạy.
- **cancelProductLoad** khiến inner hiện hành complete sớm qua **takeUntil**; Effect outer vẫn sống để xử lý action load tiếp theo.
- Component được destroy **không tự dispatch cancelProductLoad**. Nếu nghiệp vụ yêu cầu hủy khi rời trang, cần phát action tương ứng theo cơ chế lifecycle/navigation phù hợp hoặc dùng phạm vi feature có owner rõ ràng.
- **productLoaded** chỉ được phát khi HTTP trả product hợp lệ. Hủy không phát success; lỗi được chuyển thành **productLoadFailed**.
- Nếu ứng dụng cần thực thi đầy đủ nhiều thao tác ghi, chính sách switchMap mới-thắng-cũ có thể không phù hợp; cần chọn flattening operator theo nghiệp vụ.

Với các action mang requestId, reducer có thể kiểm tra ID của response trước khi cập nhật state, giúp phòng kết quả muộn của nguồn bên ngoài không hủy được. DestroyRef và phép kiểm requestId xử lý **hai vấn đề khác nhau**: một bên là vòng đời owner, bên kia là tính hợp lệ của dữ liệu theo phiên.

## 12. Đừng nhầm ngừng quan sát với thành công: complete/finalize/teardown

Cần phân biệt **hoàn tất nghiệp vụ** và **subscription bị dọn**.

~~~typescript
import { finalize, interval } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

const subscription = interval(1000).pipe(
  finalize(() => console.log('Teardown đã chạy')),
  takeUntilDestroyed(destroyRef),
).subscribe({
  complete: () => console.log('Subscription downstream complete'),
});
~~~

Đây là **đoạn minh họa**: **destroyRef** phải là một DestroyRef hợp lệ lấy từ owner. Khi DestroyRef bị destroy, takeUntilDestroyed dùng cơ chế tương tự **takeUntil**; nó có thể làm **complete handler ở downstream** chạy, đồng thời unsubscribe nguồn interval và chạy finalize.

Điều này khác với gọi **subscription.unsubscribe()** trực tiếp: unsubscribe chủ động không tự gửi **complete** cho observer đã bị unsubscribe. Nhưng **cả hai** đều có thể chạy callback **finalize** của subscription tương ứng.

**Không viết:**

~~~typescript
source$.pipe(
  takeUntilDestroyed(this.destroyRef),
).subscribe({
  complete: () => this.store.dispatch(jobSucceeded()),
});
~~~

Nếu component bị destroy trước khi công việc hoàn tất, complete có thể được kích hoạt bởi chính cơ chế hủy của takeUntilDestroyed; dispatch success lúc đó là sai. Ngoài ra, một Observable có thể complete mà **không phát kết quả hợp lệ**.

**Thiết kế tốt hơn:** nguồn/chuỗi chuyển kết quả hợp lệ sang state success ở **next**, lỗi ở **error/catchError**, và giữ **cancel** là trạng thái riêng nếu nghiệp vụ cần. Dùng finalize để dọn các nguồn tài nguyên, ghi số liệu teardown hoặc giải phóng bộ đếm request.

### Mẫu teardown của Observable tự viết

Khi tạo một nguồn bằng **new Observable**, phải trả hàm cleanup nếu nguồn tạo tài nguyên sống lâu:

~~~typescript
import { Observable } from 'rxjs';

function fromWindowResize(): Observable<UIEvent> {
  return new Observable<UIEvent>((subscriber) => {
    const handler = (event: UIEvent) => subscriber.next(event);

    window.addEventListener('resize', handler);

    return () => {
      window.removeEventListener('resize', handler);
    };
  });
}
~~~

Nếu component subscribe vào nguồn này với takeUntilDestroyed, khi owner bị hủy RxJS gọi teardown và gỡ listener. Nếu nguồn quên trả teardown, takeUntilDestroyed có thể ngừng đưa giá trị tới subscriber đã đóng, nhưng **không tự biết cách gỡ listener hoặc dừng một tác vụ bên ngoài**.

Với DOM, thường ưu tiên **fromEvent** thay vì tự bọc listener thủ công. Với HTTP, dùng **HttpClient** của Angular thay vì viết lại hủy request nếu không có yêu cầu đặc biệt.

## 13. Kiểm thử ownership: sau destroy không còn observer

Một test tốt phải xác minh **hành vi sau khi owner bị hủy**, không chỉ xác minh một callback cleanup từng chạy. Ví dụ component nhỏ nhận sự kiện bằng Subject để kiểm tra teardown đồng bộ, không cần đợi timer:

~~~typescript
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

@Component({
  standalone: true,
  selector: 'app-counter-test-host',
  template: '',
})
export class CounterTestHostComponent {
  private readonly destroyRef = inject(DestroyRef);
  readonly events = new Subject<void>();
  readonly received = signal(0);

  constructor() {
    this.events.pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(() => {
      this.received.update((value) => value + 1);
    });
  }
}
~~~

Jasmine test:

~~~typescript
import { TestBed } from '@angular/core/testing';
import { CounterTestHostComponent } from './counter-test-host';

describe('Owner của subscription', () => {
  it('không nhận sự kiện sau khi component destroy', () => {
    const fixture = TestBed.createComponent(CounterTestHostComponent);
    const component = fixture.componentInstance;

    component.events.next();
    expect(component.received()).toBe(1);

    fixture.destroy();

    component.events.next();
    expect(component.received()).toBe(1);
    expect(component.events.observed).toBeFalse();
  });
});
~~~

Sau **fixture.destroy()**, subscription tới events đã được dọn. Việc giữ biến **component** trong test để thử phát thêm event không có nghĩa component vẫn còn được Angular quản lý trong view. Kiểm tra trên giúp thấy subscriber đã biến mất và không còn side effect.

### Kiểm thử HTTP inner có bị hủy ngay khi destroy?

Test tiếp theo mô phỏng HTTP còn đang chạy trong một **switchMap**, với takeUntilDestroyed nằm **sau** switchMap.

~~~typescript
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, switchMap } from 'rxjs';

@Component({
  standalone: true,
  selector: 'app-search-test-host',
  template: '',
})
export class SearchTestHostComponent {
  private readonly destroyRef = inject(DestroyRef);
  private readonly http = inject(HttpClient);

  readonly queries = new Subject<string>();
  readonly lastResults = signal<readonly string[]>([]);

  constructor() {
    this.queries.pipe(
      switchMap((query) =>
        this.http.get<string[]>('/api/search', {
          params: { q: query },
        }),
      ),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe((results) => {
      this.lastResults.set(results);
    });
  }
}
~~~

Test:

~~~typescript
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { SearchTestHostComponent } from './search-test-host';

describe('Hủy HTTP khi owner bị destroy', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('hủy request cũ khi query thay và request mới khi destroy', () => {
    const fixture = TestBed.createComponent(SearchTestHostComponent);
    const component = fixture.componentInstance;
    const http = TestBed.inject(HttpTestingController);

    component.queries.next('a');

    const requestA = http.expectOne(
      (request) =>
        request.url === '/api/search' &&
        request.params.get('q') === 'a',
    );

    component.queries.next('b');
    expect(requestA.cancelled).toBeTrue();

    const requestB = http.expectOne(
      (request) =>
        request.url === '/api/search' &&
        request.params.get('q') === 'b',
    );

    fixture.destroy();

    expect(requestB.cancelled).toBeTrue();
    expect(component.lastResults()).toEqual([]);

    http.verify({ ignoreCancelled: true });
  });
});
~~~

**HttpTestingController** cho phép kiểm tra request ở phía client đã bị unsubscribe/canceled; nó **không chứng minh** rằng một server thực đã hoàn tác công việc. Test này xác nhận hai quy tắc độc lập: **switchMap** hủy request A khi query B tới; **takeUntilDestroyed** hủy request B khi component bị destroy.

### Kiểm thử bug đặt sai vị trí

Tạo một biến thể của SearchTestHostComponent với chuỗi **queries.pipe(takeUntilDestroyed(destroyRef), switchMap(...))**. Khi fixture destroy giữa lúc request B đang chờ:

- Request B **có thể không bị hủy ngay**, vì switchMap chỉ thấy outer complete.
- Inner có thể tiếp tục chờ response, và nếu response tới sau, subscriber ngoài có thể nhận dữ liệu.
- Nếu inner là nguồn không hoàn tất, chuỗi có thể còn sống lâu hơn owner.

Test chính xác ranh giới này hữu ích hơn chỉ đếm rằng một lời gọi **takeUntilDestroyed** đã xuất hiện trong code.


## 14. Các tình huống cần suy xét thêm

### 14.1. HTTP đã complete có còn cần takeUntilDestroyed không?

Một **HttpClient.get()** nhận body thông thường phát một response rồi complete, nên subscription sẽ tự kết thúc nếu request thành công; khi lỗi, nó kết thúc bằng error. Vì vậy, đối với **một** request độc lập đã hoàn tất, thêm takeUntilDestroyed không giải quyết một subscription đang sống mãi.

Tuy nhiên, nếu component rời đi **trước khi request trả về**, takeUntilDestroyed giúp hủy subscription và hạn chế callback muộn. Nó càng quan trọng khi HTTP nằm trong **valueChanges**, route events hoặc luồng có khả năng kéo dài. Vì vậy, nên xem **vòng đời của toàn chuỗi** thay vì chỉ nhìn bản thân HTTP có hoàn tất không.

~~~typescript
// Nguồn HTTP hữu hạn, nhưng component có thể bị hủy trước response.
this.http.get<Product>('/api/products/7').pipe(
  takeUntilDestroyed(this.destroyRef),
).subscribe((product) => {
  this.selectedProduct.set(product);
});
~~~

Một lưu ý: Nếu HTTP thực hiện lệnh ghi như **POST thanh toán**, unsubscribe ở client không đảm bảo server chưa thực hiện giao dịch. Quy tắc idempotency hoặc xác nhận kết quả từ server vẫn là trách nhiệm nghiệp vụ.

### 14.2. Promise và callback không tự tuân theo takeUntilDestroyed

Một Promise tạo từ **fetch()** đã bắt đầu không bị hủy chỉ vì một Observable wrapper không còn subscriber:

~~~typescript
import { from } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

const pending = fetch('/api/products');

from(pending).pipe(
  takeUntilDestroyed(this.destroyRef),
).subscribe();
~~~

**Unsubscribe** khỏi Observable tạo bởi **from(Promise)** không tự abort yêu cầu fetch đã chạy. Nếu bắt buộc dừng request ở client, cần gắn **AbortController** vào vòng đời nguồn hoặc dùng **HttpClient** có cơ chế teardown phù hợp.

Với callback API, cần hàm **removeListener/dispose** tương ứng; nếu không có hàm dọn tài nguyên, takeUntilDestroyed chỉ ngăn observer đã đóng nhận thông báo, không tự thu hồi các tài nguyên nằm ngoài Observable.

### 14.3. Service nhận lời gọi từ component không tự sở hữu component

Hãy xét một service root:

~~~typescript
import { Injectable } from '@angular/core';
import { interval } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Injectable({ providedIn: 'root' })
export class MistakenOwnerService {
  beginForCurrentPage(): void {
    interval(1000).pipe(
      takeUntilDestroyed(), // Không có injection context hợp lệ ở method này!
    ).subscribe(console.log);
  }
}
~~~

Nếu **beginForCurrentPage()** được gọi từ handler click hoặc ngOnInit của component, service method không tự có injection context, và lời gọi **takeUntilDestroyed()** không đối số có thể lỗi NG0203. Kể cả nếu bạn sửa bằng cách inject DestroyRef của root service trong field initializer rồi truyền vào, **vòng đời vẫn là root**, không phải component hiện tại.

Hai thiết kế rõ ràng hơn:

1. Cho service **trả về Observable**, để component tiêu thụ với **takeUntilDestroyed(DestroyRef của component)**.
2. Nếu service cần chủ động quản lý subscription phục vụ đúng một component, cung cấp service tại component và dùng DestroyRef của service scope đó.

Khi bắt buộc truyền owner vào một helper, hãy truyền **DestroyRef tường minh** và đặt tên thể hiện phạm vi:

~~~typescript
import { DestroyRef } from '@angular/core';
import { Observable } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

export function untilOwnerDestroyed<T>(
  source$: Observable<T>,
  owner: DestroyRef,
): Observable<T> {
  return source$.pipe(takeUntilDestroyed(owner));
}
~~~

Helper này không tự đoán owner. Code gọi nó phải quyết định đúng **DestroyRef nào có quyền hủy**.

### 14.4. Điều kiện hiển thị thay đổi nhưng component chưa destroy

Một component cha có thể tồn tại trong khi nhánh giao diện **@if** ẩn/hiện liên tục. Nếu component cha tạo subscription riêng với DestroyRef của **cha**, subscription không tự kết thúc chỉ vì nhánh @if biến mất.

Nếu mục đích là chỉ cập nhật khi nhánh đang hiển thị, có thể dùng **AsyncPipe** bên trong nhánh, vì view/binding đó có vòng đời ngắn hơn:

~~~html
@if (detailsOpen()) {
  @if (details$ | async; as details) {
    <app-details [data]="details" />
  }
}
~~~

Khi nhánh bị gỡ, AsyncPipe trong nhánh hủy đăng ký tương ứng. Nếu nguồn **shareReplay** được chia sẻ với nơi khác, upstream có thể vẫn tiếp tục vì vẫn còn consumer. Nếu UI dùng component con riêng, DestroyRef của component con là owner phù hợp cho subscription thủ công của nó.

### 14.5. Subscribe lồng nhau làm ownership khó kiểm soát

~~~typescript
// Khó quản lý: subscription inner được tạo thủ công.
outer$.pipe(
  takeUntilDestroyed(this.destroyRef),
).subscribe((id) => {
  this.api.find(id).subscribe((items) => {
    this.items.set(items);
  });
});
~~~

Ở đây, takeUntilDestroyed chỉ trực tiếp gắn vào **outer subscription**. Mỗi **subscribe bên trong callback** tạo một subscription độc lập, không tự nằm trong chuỗi teardown của outer. Khi component bị destroy, các inner HTTP có thể vẫn chạy.

Thay bằng:

~~~typescript
outer$.pipe(
  switchMap((id) => this.api.find(id)),
  takeUntilDestroyed(this.destroyRef),
).subscribe((items) => {
  this.items.set(items);
});
~~~

**switchMap** khiến inner thuộc cấu trúc subscription tổng hợp, và takeUntilDestroyed ở ngoài bao phủ cả hai. Nếu nghiệp vụ cần xếp hàng thay vì hủy cũ, có thể dùng **concatMap**; nếu cần chạy song song, dùng **mergeMap** và quản lý concurrency/kết quả phù hợp.

### 14.6. Dùng DestroyRef.onDestroy trực tiếp cho tài nguyên ngoài RxJS

Không phải mọi tài nguyên đều là Observable. Khi cần dọn một API thuần callback hoặc timer tự tạo, **onDestroy** cũng có thể gắn trực tiếp với owner:

~~~typescript
import { Component, DestroyRef, inject } from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-manual-listener',
  template: '<p>Đã đăng ký sự kiện resize</p>',
})
export class ManualListenerComponent {
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    const handler = () => console.log('Cửa sổ thay đổi kích thước');

    window.addEventListener('resize', handler);

    this.destroyRef.onDestroy(() => {
      window.removeEventListener('resize', handler);
    });
  }
}
~~~

Ví dụ chỉ chạy trong **trình duyệt**, nơi có **window**. Với Angular SSR, cần kiểm tra môi trường trước khi truy cập DOM; trong nhiều trường hợp **fromEvent** và quản lý subscription theo DestroyRef thuận tiện hơn.

**takeUntilDestroyed** không có nhiệm vụ thay thế mọi loại cleanup. Nó là cầu nối chuyên biệt giữa **RxJS subscription** và **vòng đời Angular**.

## 15. Bảng quyết định nhanh khi chọn owner và vị trí toán tử

| Tình huống | Owner hoặc chính sách | Vị trí triển khai |
| --- | --- | --- |
| Component theo dõi form | DestroyRef của component | Sau các toán tử xử lý inner, trước subscribe thủ công |
| Directive theo dõi host event | DestroyRef của directive | Trên chuỗi sự kiện directive sở hữu |
| Component chỉ hiển thị HTTP Observable | AsyncPipe hoặc toSignal | Binding; thường không cần subscribe thủ công |
| Service polling chỉ phục vụ panel | Service cung cấp tại panel/component | takeUntilDestroyed với DestroyRef của service |
| Root service lưu kết nối nền | Root injector hoặc session cụ thể | Không hủy vì một component rời đi |
| Mỗi lần tìm kiếm thay request cũ | Ý định query hiện hành | switchMap; thêm hủy owner Angular ở chuỗi ngoài |
| Nút Cancel trong component còn sống | Phiên tác vụ | takeUntil(cancel$), explicit unsubscribe hoặc action canceled |
| Stream được chia sẻ cho nhiều component | Phân biệt owner upstream và từng consumer | shareReplay/refCount hoặc store; cleanup từng consumer riêng |
| Effect NgRx cấp root | Effect owner và action nghiệp vụ | switchMap/takeUntil(action cancel), không dựa vào component DestroyRef |
| HTTP cần kiểm soát lúc rời trang | DestroyRef của component | Dọn subscription đang chạy, không suy ra server rollback |
| Code gọi trong ngOnInit/handler | DestroyRef đã inject sẵn | takeUntilDestroyed(destroyRef) truyền tường minh |
| Nguồn đã hoàn tất đồng bộ | Không còn tài nguyên đang hoạt động | Không cần hủy thêm, nhưng mô hình owner vẫn nên rõ ràng |

Không có một công thức chỉ cần thêm **takeUntilDestroyed()** vào bất kỳ vị trí nào rồi quên đi. Bạn cần xác định **ngữ cảnh lấy DestroyRef**, **subscription nào có thể sống lâu**, và **điểm hủy nào đúng với nghiệp vụ**.

## 16. Bài tập tình huống

### Tình huống A — Chọn vòng đời cho service

Có một singleton **AnalyticsService** khai báo **providedIn: 'root'**. Một component chi tiết sản phẩm gọi service để bắt đầu theo dõi vị trí cuộn trên trang. Service subscribe và dùng **takeUntilDestroyed()** lấy DestroyRef của chính nó.

**Yêu cầu:** Khi component chi tiết bị destroy, subscription có chắc kết thúc không? Đề xuất cách thiết kế để chỉ theo dõi cuộn trong vòng đời màn hình.

**Tự đối chiếu:** Không chắc, vì DestroyRef của root service có thể sống suốt ứng dụng. Cho service trả Observable rồi component subscribe với DestroyRef của mình, hoặc cung cấp một service quản lý listener tại component. Chọn owner phải dựa trên nơi tài nguyên cần chấm dứt, không dựa trên nơi viết code.

### Tình huống B — Hủy sai cấp khi switchMap

Một component có:

~~~typescript
this.filters.valueChanges.pipe(
  takeUntilDestroyed(this.destroyRef),
  switchMap((filters) => this.api.load(filters)),
).subscribe((data) => this.state.set(data));
~~~

**Yêu cầu:** Giải thích vì sao khi destroy giữa HTTP đang chạy, request cuối có thể vẫn hoạt động. Sửa cấu trúc chuỗi.

**Tự đối chiếu:** takeUntilDestroyed trước switchMap khiến **outer complete**, còn switchMap có thể đợi inner hiện hành hoàn tất. Sửa thành **valueChanges.pipe(switchMap(...), takeUntilDestroyed(this.destroyRef))** để hủy subscription toàn chuỗi. Sau đó kiểm tra bằng HttpTestingController rằng request đang chạy có **cancelled = true** sau destroy.

### Tình huống C — Ngoài injection context

Đồng nghiệp viết đoạn này trong **ngOnInit()**:

~~~typescript
ngOnInit() {
  this.events$.pipe(
    takeUntilDestroyed(),
  ).subscribe(...);
}
~~~

**Yêu cầu:** Vấn đề là gì? Sửa thế nào khi muốn hủy theo vòng đời component?

**Tự đối chiếu:** ngOnInit không tự có injection context; takeUntilDestroyed() không đối số cần inject DestroyRef và có thể báo NG0203. Lấy **private readonly destroyRef = inject(DestroyRef)** ở field initializer/constructor rồi gọi **takeUntilDestroyed(this.destroyRef)** trong ngOnInit.

### Tình huống D — Root store dùng chung cho hai consumer

A và B cùng subscribe vào HTTP Observable được **shareReplay({ bufferSize: 1, refCount: true })** trong root service. A rời trang khi HTTP chưa hoàn tất, B vẫn đang chờ.

**Yêu cầu:** HTTP có nhất thiết phải bị abort không? Khi nào upstream có thể được hủy? Vì sao không nên đặt **globalLoading=false** trong finalize của consumer A?

**Tự đối chiếu:** Không. B vẫn là consumer của shared upstream nên HTTP thường tiếp tục. Nếu mọi subscriber rời đi trước khi nguồn complete, refCount có thể hủy upstream. Finalize A chỉ báo A đã rời, không chứng minh nguồn dùng chung đã hoàn tất.

### Tình huống E — Complete do hủy không phải success

Một developer viết:

~~~typescript
job$.pipe(
  takeUntilDestroyed(this.destroyRef),
).subscribe({
  complete: () => this.status.set('success'),
});
~~~

**Yêu cầu:** Điều gì xảy ra nếu component bị destroy trước khi job phát kết quả? Cách biểu diễn đúng một job có **success**, **error**, **canceled** là gì?

**Tự đối chiếu:** takeUntilDestroyed có thể làm downstream complete khi owner bị destroy, khiến callback complete đặt success sai. Tạo trạng thái có kiểu và chuyển sang success chỉ khi có kết quả cuối hợp lệ; lỗi vào nhánh error; hủy là trạng thái hoặc sự kiện riêng nếu cần theo dõi, không coi complete của subscription là bằng chứng giao dịch đã thành công.

### Tình huống F — Luồng dài sống qua component

Một service cấp ứng dụng phải nhận sự kiện kết nối từ server ngay cả khi người dùng đi qua nhiều route.

**Yêu cầu:** Có nên buộc subscription của service vào DestroyRef của một component bất kỳ không? Nếu logout phải dừng luồng nhưng root injector vẫn còn, cần thêm cơ chế nào?

**Tự đối chiếu:** Không. Một component ngắn hạn không phải owner đúng của kết nối toàn ứng dụng. Service/session quản lý kết nối theo vòng đời phù hợp; khi logout, dùng action/notifier hủy phiên, close WebSocket hoặc giải phóng tài nguyên liên quan. DestroyRef root chỉ dọn khi app/injector root kết thúc, không tự phát hiện logout.

## 17. Checklist áp dụng takeUntilDestroyed

Trước khi viết hoặc review một chuỗi RxJS trong Angular, hãy trả lời:

1. **Ai sở hữu subscription này?** Component, directive, service cấp component, root service hay phiên công việc?
2. **DestroyRef được inject ở đâu?** Nó có đúng vòng đời mong muốn không?
3. **Lời gọi takeUntilDestroyed() không đối số có nằm trong injection context hợp lệ không?** Nếu không, đã truyền DestroyRef tường minh chưa?
4. Subscription là **đăng ký thủ công**, hay đã được **AsyncPipe/toSignal** quản lý?
5. Có **switchMap/mergeMap/concatMap/exhaustMap** không? takeUntilDestroyed có bao phủ **cả inner** cần dọn không?
6. Khi component bị destroy, tất cả timer, listener và HTTP đang hoạt động có teardown đúng không?
7. Có điều kiện **hủy sớm hơn destroy** như query mới, hủy nút, đóng panel, logout hoặc deadline không?
8. Nếu nguồn dùng chung, hủy một consumer có được phân biệt với hủy upstream không?
9. Có dùng **complete/finalize** để đánh dấu **success** sai trong trường hợp hủy không?
10. Khi có yêu cầu mới, kết quả cũ có thể cập nhật state hiện hành không? Có cần **switchMap** hoặc **requestId** không?
11. Nếu nguồn là Promise/callback, đã có **AbortController/dispose** của API gốc khi cần chưa?
12. Nếu HTTP đã đến server, ứng dụng có đang giả định sai rằng unsubscribe sẽ hoàn tác thao tác ghi không?
13. Test có bao phủ **destroy khi inner còn chạy**, đăng ký muộn, response lỗi, thay truy vấn và vòng đời service scope không?
14. Khi kiểm thử sau destroy, đã xác minh **không có side effect** và **request bị hủy** thay vì chỉ kiểm tra một log cleanup chưa?

**takeUntilDestroyed chỉ đúng khi DestroyRef thuộc đúng owner và toán tử bao phủ đúng subscription cần dọn.** Trong Angular, hãy để **Signals/NgRx** định nghĩa trạng thái nghiệp vụ, **RxJS** điều phối luồng và hủy yêu cầu theo ý định, còn **DestroyRef** giải phóng subscription theo vòng đời Angular. Khi ba trách nhiệm này được tách bạch, ứng dụng vừa tránh tài nguyên sống quá lâu, vừa không nhầm việc hủy với việc hoàn tất thành công.





