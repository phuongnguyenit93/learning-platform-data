# Xác định bên sở hữu nguồn, subscription và quyền hủy

Trong ứng dụng Angular, dữ liệu có thể xuất phát từ `signal`, biểu mẫu, URL, HTTP, WebSocket hoặc NgRx Store. Các nguồn này có vòng đời khác nhau. Một luồng chạy đúng khi dữ liệu đến chưa chắc đã đúng khi người dùng đổi màn hình, nhập nhanh, gửi yêu cầu liên tiếp hoặc rời ứng dụng. Để thiết kế luồng phản ứng an toàn, cần xác định rõ **ai sở hữu nguồn**, **ai sở hữu subscription** và **điều kiện nào khiến công việc đang chạy phải dừng**.

Bài học thuộc chương **Mô hình luồng dữ liệu**, trong phạm vi tổ chức trạng thái và sự kiện của Angular bằng **Signals, RxJS và NgRx**. Ta sẽ dùng cùng một cách suy luận cho dữ liệu đồng bộ và bất đồng bộ, rồi áp dụng vào việc hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt chủ sở hữu dữ liệu, chủ sở hữu nguồn phát, chủ sở hữu subscription và bên quyết định hủy.
2. Xác định vòng đời của `signal`, `Observable`, HTTP request, sự kiện UI và luồng NgRx.
3. Chọn `AsyncPipe`, `toSignal`, `takeUntilDestroyed` hoặc cơ chế quản lý của NgRx theo đúng nơi tiêu thụ dữ liệu.
4. Dùng `switchMap` và tín hiệu hủy tường minh để ngăn kết quả của yêu cầu lỗi thời làm thay đổi trạng thái.
5. Kiểm thử thời điểm đăng ký, hủy đăng ký, hủy HTTP và các trạng thái `loading`, `ready`, `error`.

## 2. Bốn câu hỏi phải trả lời trước khi nối luồng

Hãy hình dung trang chi tiết đơn hàng lấy `id` từ URL và gửi HTTP để tải dữ liệu. Người dùng mở đơn `A`, rồi chuyển ngay sang đơn `B` trước khi `A` trả về. Nếu chỉ viết “nhận `id` rồi gọi API”, thiết kế vẫn thiếu các hợp đồng quan trọng:

| Câu hỏi | Ý nghĩa | Ví dụ trang chi tiết |
| --- | --- | --- |
| **Ai sở hữu dữ liệu?** | Thành phần nào là nguồn sự thật (*source of truth*) và có quyền cập nhật trạng thái? | URL sở hữu `id` hiện tại; API/backend sở hữu dữ liệu bền vững của đơn; component hoặc NgRx Store sở hữu trạng thái hiển thị. |
| **Ai sở hữu nguồn phát?** | Ai tạo và quản lý đối tượng phát sự kiện, giá trị hoặc kết quả? | Angular Router quản lý `ActivatedRoute.paramMap`; `OrdersApi` tạo Observable của HTTP request. |
| **Ai sở hữu subscription?** | Ai bắt đầu lắng nghe và chịu trách nhiệm kết thúc việc lắng nghe? | `AsyncPipe` ở template, hoặc `toSignal` trong injection context, hoặc một subscription tường minh của component. |
| **Ai có quyền hủy, khi nào?** | Sự kiện nào làm cho kết quả tương lai không còn hợp lệ, và hủy đến tầng nào? | `id` đổi thì `switchMap` hủy request trước; component bị hủy thì consumer ngừng đăng ký. |

**Quyền hủy** ở đây là trách nhiệm kỹ thuật gắn với vòng đời và tính hợp lệ của kết quả, không phải phân quyền người dùng. Bên sở hữu dữ liệu và bên sở hữu subscription có thể khác nhau. Ví dụ, component chỉ đọc `store.select(...)`; nó không sở hữu vòng đời của toàn bộ NgRx Store.

### Phân biệt nguồn lạnh và nguồn nóng

- **Cold Observable** thường bắt đầu công việc riêng cho từng subscription. `HttpClient.get()` là ví dụ điển hình: tạo Observable chưa đồng nghĩa gửi request; khi có subscription thì request được thực hiện. Hai subscription độc lập có thể tạo hai request.
- **Hot Observable** có nguồn phát tồn tại độc lập với một subscriber cụ thể: `FormControl.valueChanges`, sự kiện router, luồng từ socket đã được chia sẻ, các selector của Store. Bỏ subscription của một component thường chỉ ngắt người nghe đó; nguồn chung có thể vẫn hoạt động.
- **Signal** là nơi đọc giá trị hiện tại và theo dõi phụ thuộc phản ứng. Đọc một signal hoặc `computed` không tạo `Subscription` RxJS cần `unsubscribe()` thủ công. Tuy nhiên, `effect`, `toSignal` và các cầu nối sang Observable vẫn có vòng đời cần quản lý.

Phân loại nóng/lạnh là đặc tính của **cách triển khai nguồn cụ thể**, không chỉ của kiểu `Observable`. Một `Observable` có thể được chia sẻ bằng `shareReplay`; WebSocket cũng có thể được bọc để kết nối khi subscriber đầu tiên xuất hiện và đóng khi người cuối cùng rời đi.

## 3. Bảng xác định quyền sở hữu trong Angular

| Luồng | Nguồn/sự thật do ai sở hữu? | Subscription do ai giữ? | Điểm kết thúc hoặc hủy cần thiết |
| --- | --- | --- | --- |
| `signal` cục bộ, `computed` | Component/service khai báo và cập nhật signal | Không có subscription RxJS khi chỉ đọc signal | Hủy component/service theo scope; tránh tạo `effect` không cần thiết. |
| `FormControl.valueChanges` | `FormControl` phát các thay đổi | `AsyncPipe`, `toSignal` hoặc component có `subscribe()` | Component bị hủy; luồng HTTP phía sau còn có thể bị hủy khi nhập giá trị mới. |
| `ActivatedRoute.paramMap` | Router/route đang hoạt động | Consumer của trang | Khi rời trang; khi tham số đổi, hủy tác vụ lệ thuộc `id` cũ. |
| `HttpClient.get(...)` | `HttpClient` cung cấp Observable cho request được tạo theo nhu cầu | Consumer hoặc operator như `switchMap` đăng ký inner Observable | Unsubscribe để kết thúc quan tâm và thường hủy request phía client; không bảo đảm server đã ngừng xử lý. |
| Socket chia sẻ qua service | Service quản lý kết nối | Component chỉ sở hữu subscription nghe thông điệp; service sở hữu kết nối | Component rời đi thì bỏ người nghe; service đóng kết nối theo vòng đời/điều kiện riêng. |
| `store.select(...)`, `store.selectSignal(...)` | NgRx Store sở hữu trạng thái ứng dụng | `AsyncPipe`/`toSignal` nếu là Observable; selector signal được đọc trực tiếp | Component ngừng tiêu thụ khi bị hủy; không hủy Store chỉ vì một màn hình đóng. |
| NgRx Effect | NgRx quản lý việc đăng ký luồng effect trong phạm vi đăng ký effect | NgRx runtime; effect quản lý inner HTTP qua operator | Action mới, action đóng trang hoặc điều kiện nghiệp vụ làm inner task hết hiệu lực. |

Có thể ghi hợp đồng vòng đời cho mỗi luồng dưới dạng:

```text
Nguồn: router.paramMap
Giá trị khóa: orderId hiện tại
Chủ sở hữu state hiển thị: OrderDetailComponent
Consumer: template dùng AsyncPipe
Tạo tác vụ: khi orderId hợp lệ thay đổi
Hủy tác vụ cũ: ngay khi orderId mới xuất hiện
Hủy consumer: khi view/component bị hủy
Quy tắc chấp nhận kết quả: chỉ kết quả của orderId còn hiệu lực
```

Nếu không trả lời được một trong các dòng này, cần làm rõ thiết kế trước khi thêm `subscribe()`.

## 4. Ví dụ chính: URL đổi thì hủy yêu cầu cũ

Giả sử `OrdersApi.getById(id)` trả `Observable<Order>`. Trạng thái màn hình nên được mô hình hóa thành các trường hợp phân biệt rõ ràng, thay vì ba biến độc lập `isLoading`, `error` và `order` có thể rơi vào tổ hợp mâu thuẫn.

```ts
type Order = { id: string; name: string };

type DetailState =
  | { status: 'missing' }
  | { status: 'loading' }
  | { status: 'ready'; order: Order }
  | { status: 'error'; message: string };
```

Trong component, biến đổi `id` thành một luồng trạng thái duy nhất:

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Observable, of } from 'rxjs';
import {
  catchError,
  distinctUntilChanged,
  map,
  shareReplay,
  startWith,
  switchMap,
} from 'rxjs/operators';

@Component({
  selector: 'app-order-detail',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (state$ | async; as state) {
      @switch (state.status) {
        @case ('missing') { <p>Thiếu mã đơn hàng.</p> }
        @case ('loading') { <p>Đang tải...</p> }
        @case ('ready') { <h2>{{ state.order.name }}</h2> }
        @case ('error') { <p>{{ state.message }}</p> }
      }
    }
  `,
})
export class OrderDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(OrdersApi);

  readonly state$: Observable<DetailState> = this.route.paramMap.pipe(
    map(params => params.get('id')),
    distinctUntilChanged(),
    switchMap(id => {
      if (!id) {
        return of<DetailState>({ status: 'missing' });
      }

      return this.api.getById(id).pipe(
        map(order => ({ status: 'ready', order } as DetailState)),
        catchError(() => of<DetailState>({
          status: 'error',
          message: 'Không tải được đơn hàng.',
        })),
        startWith({ status: 'loading' } as DetailState),
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

`OrdersApi` là service cung cấp phương thức `getById`; phần triển khai API không quan trọng đối với hợp đồng hủy, miễn phương thức trả về Observable của request đang được xét.

Diễn tiến khi người dùng chuyển nhanh giữa hai đơn:

| Thời điểm | Sự kiện | Subscription/request | State phát ra |
| --- | --- | --- | --- |
| `t0` | Mở URL có `id=A` | `AsyncPipe` đăng ký `state$`; HTTP `A` bắt đầu | `loading` cho `A` |
| `t1` | Đổi URL sang `id=B`, `A` chưa trả về | `switchMap` hủy inner subscription của `A`, đăng ký request `B` | `loading` cho `B` |
| `t2` | `B` trả về thành công | Kết quả `B` được phát đến template | `ready` với đơn `B` |
| `t3` | Component bị hủy | `AsyncPipe` unsubscribe; `shareReplay(refCount: true)` ngắt upstream nếu không còn consumer | Không cập nhật view đã hủy |

Trong trường hợp `A` trả về sau `t1`, kết quả của inner stream đã bị hủy không còn đi vào `state$`. `switchMap` giải quyết chính sách **chỉ giữ yêu cầu mới nhất**. Khi `B` bắt đầu, `startWith` phát `loading` ngay, nên UI không tiếp tục hiển thị đơn `A` như thể đó là dữ liệu hiện tại. `catchError` nằm **bên trong** `switchMap`: lỗi của một lần gọi API biến thành state `error`, còn luồng `paramMap` vẫn sẵn sàng nhận `id` tiếp theo.

`shareReplay({ bufferSize: 1, refCount: true })` chia sẻ kết quả nếu có nhiều consumer đồng thời và ngắt subscription nguồn khi consumer cuối cùng rời đi. Trong ví dụ chỉ có một `AsyncPipe`, nên nó là lựa chọn có ích nhưng không bắt buộc. Tránh dùng `shareReplay` với vòng đời cache không được xác định rõ: một kết nối hoặc tác vụ được giữ lại ngoài ý muốn có thể tiếp tục chạy sau khi view biến mất.

```mermaid
flowchart TD
    A[Router phát id] --> B{Có id hợp lệ?}
    B -->|Không| C[State: missing]
    B -->|Có| D[switchMap tạo HTTP request]
    D --> E[State: loading]
    D --> F{Kết quả request hiện tại}
    F -->|Thành công| G[State: ready]
    F -->|Lỗi| H[State: error]
    A -. id mới .-> I[Hủy inner request trước]
    I -.-> D
    J[AsyncPipe bị hủy] --> K[Unsubscribe state$]
    K -. khi hết consumer .-> L[Ngắt upstream và request đang chạy]
```

**Giới hạn của hủy:** Unsubscribe một request Angular `HttpClient` thường hủy hoạt động HTTP ở client, nhưng không cam kết backend chưa nhận hoặc chưa xử lý request đó. Với thao tác ghi dữ liệu như thanh toán hay tạo đơn, cần thêm cơ chế nghiệp vụ như khóa chống gửi trùng, idempotency key hoặc kiểm tra trạng thái trên server. Không dùng `switchMap` như bảo đảm hoàn tác một lệnh đã gửi.

## 5. Chọn ai giữ subscription

### 5.1. Template đọc Observable: ưu tiên `AsyncPipe`

Nếu dữ liệu chỉ để render, để template sở hữu subscription qua `AsyncPipe`. Pipe tự đăng ký, cập nhật view, unsubscribe khi view bị hủy và đổi subscription khi tham chiếu Observable thay đổi. Giữ việc tạo luồng ở component/service, hạn chế `subscribe()` chỉ để gán một giá trị lên template.

### 5.2. Template đọc Signal: dùng `toSignal` ở injection context

Khi UI đã dùng Signals, có thể chuyển **cùng một luồng trạng thái** sang signal:

```ts
import { toSignal } from '@angular/core/rxjs-interop';

// Đặt trong component, tại field initializer có injection context.
readonly state = toSignal(this.state$, {
  initialValue: { status: 'loading' } as DetailState,
});

// Template tương ứng đọc state(), thay cho state$ | async.
```

`toSignal` **subscribe ngay lúc được gọi**, không đợi tới lần đầu template đọc `state()`. Theo mặc định, subscription được dọn khi injection context chứa nó bị hủy. Vì vậy, hãy tạo cầu nối một lần ở vị trí có vòng đời rõ ràng; không gọi `toSignal(...)` lặp lại trong `computed`, getter hoặc mỗi lần xử lý sự kiện. `computed` chỉ nên dẫn xuất giá trị đồng bộ từ signal; nó không cần `unsubscribe()`.

`effect` được Angular quản lý theo scope của nơi tạo. Khi effect có tài nguyên như timer, listener hoặc request thủ công, dùng callback `onCleanup` để dọn tài nguyên trước lần chạy tiếp theo hoặc khi effect bị hủy. Với tác vụ HTTP phụ thuộc nhiều sự kiện và yêu cầu “latest wins”, luồng `switchMap` thường diễn đạt quyền hủy rõ hơn một chuỗi lệnh bất đồng bộ tự viết trong `effect`.

### 5.3. Phải làm side effect bằng `subscribe()`: component tự dọn

Một subscription tường minh có thể hợp lý cho hành động không phải render, chẳng hạn nhận thông báo và gọi dịch vụ âm thanh. Khi đó component sở hữu việc lắng nghe:

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

private readonly destroyRef = inject(DestroyRef);

startNotifications(): void {
  this.notifications.messages$.pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(message => this.sound.play(message));
}
```

Ví dụ chỉ gọi `startNotifications()` **một lần** trong vòng đời component. `takeUntilDestroyed(this.destroyRef)` đóng subscription khi component bị hủy; nó không ngăn tạo subscription trùng nếu phương thức được gọi nhiều lần. Nếu service `notifications` giữ socket dùng chung, service vẫn phải tự xác định khi nào đóng socket. Component không nên tùy tiện ngắt kết nối của những consumer khác.

### 5.4. Có NgRx: Store và Effect mang trách nhiệm khác nhau

Trong kiến trúc NgRx, Store sở hữu trạng thái dùng chung; component dispatch action và đọc selector. Effect nhận action, điều phối tác vụ bên ngoài và dispatch action kết quả. Không gọi `.subscribe()` thủ công bên trong `createEffect` để “kích hoạt” HTTP.

```ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { of } from 'rxjs';
import { catchError, map, switchMap, takeUntil } from 'rxjs/operators';

@Injectable()
export class OrderEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(OrdersApi);

  readonly load$ = createEffect(() => this.actions$.pipe(
    ofType(OrderPageActions.entered),
    switchMap(({ id }) => this.api.getById(id).pipe(
      map(order => OrderApiActions.loaded({ order })),
      catchError(() => of(OrderApiActions.loadFailed({
        message: 'Không tải được đơn hàng.',
      }))),
      takeUntil(this.actions$.pipe(ofType(OrderPageActions.left))),
    )),
  ));
}
```

Đoạn code giả định các action `entered`, `left`, `loaded`, `loadFailed` và `OrdersApi` đã được định nghĩa trong feature. NgRx runtime quản lý subscription của luồng Effect theo vòng đời đăng ký Effect. `switchMap` hủy request cũ khi có `entered` mới; `takeUntil(...left)` hủy request còn chạy khi có action rời trang. Reducer quyết định cập nhật Store từ các action thành công/thất bại. Đừng nhầm việc component bị hủy với việc Effect tự động hủy request: một Effect đăng ký ở cấp rộng có thể vẫn tồn tại sau khi màn hình đóng, nên action `left` có ý nghĩa thực tế.

Các thao tác khác cần chính sách khác: `concatMap` khi phải xử lý lần lượt và giữ đủ từng tác vụ; `mergeMap` khi các tác vụ độc lập có thể chạy song song; `exhaustMap` khi phải bỏ qua trigger mới trong lúc tác vụ hiện tại còn chạy. Chọn operator theo **quyền hủy và quy tắc nghiệp vụ**, không chọn chỉ vì một ví dụ trên mạng dùng nó.

## 6. Các lỗi thiết kế thường gặp

| Cách làm dễ lỗi | Hậu quả | Cách sửa theo quyền sở hữu |
| --- | --- | --- |
| `route.paramMap.subscribe(id => api.getById(id).subscribe(...))` | Subscription lồng nhau; request cũ có thể ghi đè request mới; khó theo dõi dọn dẹp. | Dùng `switchMap` và một consumer có vòng đời xác định. |
| `subscribe()` trong component nhưng không unsubscribe với luồng dài hạn | Component có thể tiếp tục nhận sự kiện sau khi rời trang. | `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed`. |
| Dùng `takeUntilDestroyed` rồi tưởng mọi request cũ đã được hủy khi input đổi | Nó chỉ gắn việc hủy với destroy của context; trong lúc component còn sống request cũ vẫn có thể hoàn tất. | Thêm `switchMap` hoặc chính sách hủy theo thay đổi đầu vào. |
| Dùng `switchMap` cho mọi lệnh ghi | Những lệnh cần hoàn tất có thể bị unsubscribe khi lệnh mới đến; nghiệp vụ phía server vẫn có thể chạy. | Chọn `concatMap`, `exhaustMap`, `mergeMap` và bảo vệ phía server theo yêu cầu. |
| Dùng cờ `isCurrent` để bỏ qua kết quả cũ nhưng không hủy nguồn | UI có thể đúng nhưng request/timer vẫn tiêu tốn tài nguyên. | Hủy inner subscription nếu nguồn hỗ trợ; giữ kiểm tra phiên bản khi API không thể hủy. |
| `catchError` bao ngoài cùng của `paramMap.pipe(switchMap(...))` rồi kết thúc luồng | Sau lỗi đầu tiên, subscription có thể hoàn tất và không nhận `id` mới. | Bắt lỗi trong inner request, chuyển lỗi thành state. |
| Nhiều `subscribe()` cho cùng HTTP Observable lạnh | Có thể phát sinh nhiều HTTP request ngoài ý muốn. | Một consumer, hoặc chia sẻ có chủ đích với vòng đời cache rõ ràng. |
| Component gọi `socket.close()` khi destroy dù socket được dùng chung | Phá kết nối của consumer khác. | Service sở hữu socket quyết định đóng khi không còn nhu cầu hoặc theo scope của service. |

## 7. Kiểm thử hủy và chuyển đổi trạng thái

Kiểm thử không chỉ cần xác nhận “cuối cùng hiện đơn `B`”. Cần kiểm tra **đúng thời điểm** việc hủy xảy ra và luồng còn tiếp tục hoạt động sau lỗi. Với HTTP của Angular, `HttpTestingController` cho phép giữ một request ở trạng thái chưa trả về rồi quan sát nó bị hủy.

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { Subject, switchMap } from 'rxjs';

describe('quyền hủy của switchMap', () => {
  let http: HttpClient;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpClient);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('hủy HTTP của A khi B đến và chỉ nhận B', () => {
    const ids$ = new Subject<string>();
    const received: string[] = [];
    const subscription = ids$.pipe(
      switchMap(id => http.get<{ id: string }>(`/api/orders/${id}`)),
    ).subscribe(order => received.push(order.id));

    ids$.next('A');
    const requestA = httpMock.expectOne('/api/orders/A');

    ids$.next('B');
    expect(requestA.cancelled).toBeTrue();
    const requestB = httpMock.expectOne('/api/orders/B');
    requestB.flush({ id: 'B' });

    expect(received).toEqual(['B']);
    subscription.unsubscribe();
  });
});
```

Đây là bài kiểm thử đơn vị cho **cơ chế hủy inner HTTP**. Với component `OrderDetailComponent`, cần bổ sung kiểm thử tương tác route và template để xác nhận chuỗi trạng thái thực tế:

1. `id=A` phát `loading`; chưa cho request `A` hoàn thành.
2. Đổi sang `id=B`: request `A` bị hủy và state mới lập tức là `loading`, không còn hiển thị nội dung `A`.
3. Trả dữ liệu `B`: state chuyển `ready(B)`; không có `ready(A)` sau khi đã chuyển sang `B`.
4. Cho request hiện tại lỗi: state chuyển `error`; đổi sang `id=C` vẫn nhận `loading` rồi `ready(C)`.
5. Hủy fixture/component khi request đang chờ: subscription của consumer ngừng, request có thể bị hủy; không có cập nhật state lên view đã bị hủy.

Nếu test các operator nhiều mốc thời gian, có thể dùng `TestScheduler` với marble test để xác minh thứ tự phát và thời điểm unsubscribe. Luôn phân biệt hai khẳng định: **client ngừng lắng nghe/hủy request** có thể kiểm chứng tại Angular; **server đã hoàn tác thao tác** không được suy ra từ cùng bài test.

## 8. Bài thực hành: thiết kế hợp đồng trước khi viết code

Một trang tìm kiếm sản phẩm có ô nhập `query`, hiển thị kết quả từ API. Người dùng gõ `ang`, tiếp tục thành `angular`, rồi rời trang. Kết quả của `ang` đến chậm hơn kết quả của `angular`. Hệ thống còn dùng NgRx Store cho giỏ hàng, và một socket thông báo số lượng tin nhắn mới ở thanh điều hướng.

**Yêu cầu:**

1. Với mỗi nguồn `query`, HTTP tìm kiếm, giỏ hàng và socket, xác định chủ sở hữu dữ liệu/nguồn, consumer và điều kiện hủy.
2. Chọn operator xử lý sự kiện nhập liệu nếu chỉ muốn hiển thị kết quả của từ khóa mới nhất. Xác định có nên dùng operator đó cho thao tác “thêm vào giỏ hàng” hay không.
3. Mô tả state cần có khi tìm kiếm đang chạy, thành công, không có kết quả và thất bại. Viết ít nhất ba trường hợp kiểm thử về hủy và chuyển state.

**Gợi ý tự đối chiếu:** `FormControl` sở hữu thay đổi đầu vào; một luồng `valueChanges` có thể dùng `debounceTime`, `distinctUntilChanged`, `switchMap` để tạo HTTP và chuyển thành state. View giữ subscription qua `AsyncPipe` hoặc `toSignal`; khi `query` mới đến, request trước mất hiệu lực. NgRx Store là chủ trạng thái giỏ hàng và phải xử lý mọi hành động cập nhật theo nghiệp vụ, không tự động “latest wins”. Service thông báo sở hữu socket chia sẻ; thanh điều hướng chỉ sở hữu phần lắng nghe của mình. Trạng thái tìm kiếm có thể biểu diễn thành union `idle | loading | ready(items) | error`, trong đó `ready([])` là kết quả thành công nhưng rỗng, khác với lỗi mạng.

## 9. Checklist khi review một luồng phản ứng

- [ ] Đã ghi rõ nguồn sự thật, nơi phát sự kiện và bên được phép cập nhật state.
- [ ] Đã xác định nguồn nóng/lạnh và subscription có kích hoạt công việc mới hay không.
- [ ] Mỗi subscription có chủ sở hữu và điểm kết thúc theo vòng đời rõ ràng.
- [ ] Đã quy định lúc nào kết quả cũ hết hiệu lực: đổi `id`, đổi `query`, rời trang hay action hủy.
- [ ] Đã chọn `switchMap`/`concatMap`/`mergeMap`/`exhaustMap` theo đúng ngữ nghĩa tác vụ.
- [ ] Lỗi một request được chuyển thành state mà không vô tình làm chết cả luồng sự kiện dài hạn.
- [ ] Đã phân biệt ngắt consumer với đóng nguồn dùng chung và với hoàn tác tác vụ trên server.
- [ ] Có kiểm thử đổi đầu vào nhanh, request lỗi, kết quả đến trễ và hủy component.

**Nguyên tắc ghi nhớ:** Với mỗi mũi tên trong sơ đồ dữ liệu, hãy hỏi “ai bắt đầu lắng nghe?”, “ai được kết thúc việc lắng nghe?” và “kết quả nào còn hợp lệ khi đầu vào đã đổi?”. Trả lời được ba câu hỏi đó giúp Signals, RxJS và NgRx phối hợp mà không tạo ra subscription mồ côi hoặc trạng thái lỗi thời.
