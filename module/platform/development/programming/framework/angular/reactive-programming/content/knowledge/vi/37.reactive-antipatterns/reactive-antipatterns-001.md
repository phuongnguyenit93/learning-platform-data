# Nested subscribe và mất quyền điều phối lỗi hoặc hủy

> **Chương:** Mẫu và lỗi thường gặp  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một người dùng mở trang chi tiết sản phẩm P42. Angular gửi một HTTP GET để tải sản phẩm; ngay sau đó người dùng chuyển sang P41. Nếu component viết `route.paramMap.subscribe(... http.get(...).subscribe(...))`, GET P42 có thể tiếp tục chạy và trả về **sau** GET P41. Giao diện thoáng hiện P41, rồi bị dữ liệu P42 ghi đè. Khi user rời trang, subscription theo route đã dừng nhưng HTTP bên trong vẫn có thể tồn tại; một lỗi HTTP có thể thoát ra khỏi error boundary mà developer tưởng mình đã gắn ở outer stream.

Đây là một **anti-pattern về quyền sở hữu công việc bất đồng bộ**, không chỉ là chuyện code nhiều mức thụt dòng. Bản chất vấn đề là: mỗi lời gọi `subscribe()` tự tạo **một subscription độc lập**; nếu bạn tạo subscription thứ hai bên trong callback của subscription thứ nhất mà không nối quyền sở hữu, RxJS không tự hiểu “inner là con cần hủy khi outer hủy”.

Trong bài này ta xây **một pipeline điều phối duy nhất** bằng các higher-order operators như `switchMap`, `concatMap`, `mergeMap` và `exhaustMap`; đặt `catchError`, `finalize`, `takeUntilDestroyed` đúng biên; đồng thời phân biệt read-only GET với write command không thể rollback chỉ bằng unsubscribe. Ví dụ trải từ route, search form, submit, Angular Signals đến NgRx Effects, kèm TestScheduler/HttpTestingController và bài tập có đáp án.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **Observable**, **Subscription**, higher-order Observable và operator flattening.
2. Giải thích vì sao subscription trong callback của subscription khác thường mất liên kết hủy/lỗi/completion.
3. Tái hiện stale response khi chuyển route, gõ search hoặc thay tenant.
4. Chọn `switchMap` / `concatMap` / `mergeMap` / `exhaustMap` theo **quy tắc nghiệp vụ**, không theo thuộc lòng operator.
5. Thiết kế pipeline chỉ có một lần subscribe tại owner boundary, hoặc dùng `AsyncPipe` / `toSignal` tự quản lifecycle.
6. Đặt `catchError` **bên trong** work cần cô lập lỗi; biết khi nào lỗi nên thoát để dừng toàn workflow.
7. Đặt `takeUntilDestroyed`, `takeUntil` và `finalize` để cả inner HTTP/subscription được cleanup.
8. Kiểm tra việc unsubscribe không đồng nghĩa server hủy một POST/PUT đã nhận; sử dụng operation ID, idempotency và đối soát nếu cần.
9. Viết Angular/NgRx ví dụ có trạng thái loading/success/error rõ và không cho kết quả cũ ghi đè.
10. Kiểm thử **subscription history, canceled HTTP, error recovery và scope isolation** bằng RxJS TestScheduler, TestBed và HttpTestingController.

## 1. Nhận diện nested subscribe: hình dạng và ý nghĩa thực

### 1.1. Ví dụ tối giản

~~~ts
source$.subscribe(id => {
  api.getById(id).subscribe(item => {
    render(item);
  });
});
~~~

Ở đây:

- `source$` là **outer Observable** — có thể phát nhiều ID.
- `api.getById(id)` tạo **inner Observable** — trong Angular thường là `HttpClient.get`.
- Mỗi lần outer phát ID, callback tạo **một inner subscription mới**.
- Tham chiếu trả về từ `api.getById(id).subscribe(...)` bị bỏ đi; outer subscription **không tự sở hữu** nó.

Nếu source phát 10 ID, có thể có 10 HTTP subscriptions chạy song song, tất cả đều có quyền gọi `render` khi nhận response. Không có một quy tắc “ID mới nhất thắng” hay “làm từng ID theo thứ tự” nào được thể hiện.

### 1.2. Sơ đồ hai vùng lifecycle bị tách rời

~~~mermaid
flowchart TD
  O["source$ / outer subscription"] --> C["outer next callback"]
  C --> I1["inner subscribe for ID A"]
  C --> I2["inner subscribe for ID B"]
  C --> I3["inner subscribe for ID C"]
  I1 --> R["render"]
  I2 --> R
  I3 --> R
  X["outer.unsubscribe()"] -.-> O
  X -. "không tự hủy" .-> I1
  X -. "không tự hủy" .-> I2
  X -. "không tự hủy" .-> I3
~~~

Đường nét đứt nhấn mạnh **không có ownership tự động** từ outer đến các inner subscriptions tự tạo. Có thể tự dùng `Subscription.add` để nối quan hệ, nhưng như vậy vẫn phải tự xây scheduling/error/race policy; một higher-order operator thường mô hình hóa yêu cầu tốt hơn.

### 1.3. Một `subscribe` tại biên không phải tội

Ví dụ sau không phải nested subscribe:

~~~ts
this.route.paramMap.pipe(
  map(params => params.get('id')),
  filter((id): id is string => id !== null),
  distinctUntilChanged(),
  switchMap(id => this.api.getById(id)),
  takeUntilDestroyed(this.destroyRef)
).subscribe(product => {
  this.product.set(product);
});
~~~

Đây là **một** subscription tại component lifecycle boundary; `switchMap` làm owner của inner. Nếu template có thể dùng `AsyncPipe` hoặc `toSignal` thì còn có thể bỏ hẳn manual subscribe. Một manual subscribe **có lý do rõ** (analytics, imperative integration, command handler) vẫn hợp lệ.

### 1.4. Đừng nhầm `map` với `switchMap`

~~~ts
const nested$: Observable<Observable<Product>> =
  ids$.pipe(map(id => api.getById(id)));
~~~

`map` ở đây tạo Observable của các Observables, **chưa subscribe inner**. Để nhận `Product`, cần flatten:

~~~ts
const latestProduct$: Observable<Product> =
  ids$.pipe(switchMap(id => api.getById(id)));
~~~

Lựa chọn *operator flattening nào* quyết định số inner còn active và khi nào công việc được bắt đầu/hủy/đợi.

## 2. Observable không phải Subscription: phân biệt quyền sở hữu

### 2.1. Observable mô tả công việc, Subscription kích hoạt công việc

~~~ts
const request$ = this.http.get<Product>('/api/products/P42');
// Chưa có subscription: với HttpClient GET thông thường,
// request chưa được gửi chỉ bằng việc tạo Observable.

const sub = request$.subscribe(product => {
  console.log(product.id);
});

sub.unsubscribe();
~~~

Một `HttpClient.get` thông thường là **cold Observable**. Mỗi subscription có thể khởi tạo request HTTP riêng; hai lời gọi `subscribe()` lên cùng `request$` thường tạo **hai request**, nếu không có multicasting/sharing theo thiết kế.

### 2.2. Outer subscription hoàn tất không đồng nghĩa inner tự hoàn tất

~~~ts
of('P42').subscribe(id => {
  interval(1000).subscribe(value => {
    console.log(id, value);
  });
});
~~~

`of('P42')` phát một giá trị rồi complete ngay; `interval(1000)` ở inner **vẫn tiếp tục** cho đến khi inner được unsubscribe hoặc process kết thúc. Completion không đi qua mối quan hệ owner mà lập trình viên tưởng có.

Đây là ví dụ minh họa leak — **không chạy trong component production**.

### 2.3. Outer error không tự bắt inner error

~~~ts
outer$.pipe(
  catchError(() => of('fallback'))
).subscribe(id => {
  api.getById(id).subscribe({
    next: item => render(item)
    // Inner không có error handler.
  });
});
~~~

`catchError` của outer chỉ xử lý lỗi **thuộc outer pipeline**. Lỗi HTTP xảy ra trong **một subscription khác**, không được outer `catchError` ấy bao bọc; nó có thể thành unhandled error qua RxJS/global handler.

Điểm cốt lõi không phải “nested subscribe luôn không bắt lỗi được”; lập trình viên **có thể** gắn inner `error`. Nhưng với nhiều inner subscriptions, mỗi cái cần policy riêng, và một lỗi có thể để các inner khác tiếp tục chạy hoặc làm trạng thái UI mâu thuẫn.

### 2.4. Unsubscribe và teardown là hai mặt của ownership

Khi bạn viết:

~~~ts
const sub = source$.subscribe(...);
sub.unsubscribe();
~~~

RxJS thực thi teardown của **subscription đó và các teardown được gắn trực tiếp vào nó**. Inner subscription tạo độc lập mà không được gắn bằng `add` không tự trở thành con.

Ngược lại, higher-order operator (ví dụ `switchMap`) tạo và quản lý inner subscriptions như một phần của **cùng chuỗi subscription**. Vì thế unsubscribe chuỗi ở cuối có thể hủy cả work bên trong.

## 3. Ba quyền điều phối thường mất

| Quyền điều phối | Nested subscribe thường thiếu | Pipeline flattening cung cấp |
| --- | --- | --- |
| **Cạnh tranh/thứ tự** | Mỗi outer emission khởi động inner không kiểm soát | Chọn latest, FIFO, song song hoặc drop-while-busy |
| **Lỗi** | Inner error không truyền về outer error boundary | Inner `catchError` hoặc propagation có chủ đích |
| **Hủy/cleanup** | Outer teardown không hủy các inner tạo độc lập | Operator quản lý inner theo source/lifecycle |

### 3.1. Nhìn theo timeline chứ không theo thứ tự dòng code

~~~text
t0: route phát P42; GET(P42) bắt đầu (response mất 800ms).
t1: route phát P41; GET(P41) bắt đầu (response mất 100ms).
t2: GET(P41) trả; render P41.
t3: GET(P42) trả; render P42.    ← Kết quả sai màn hiện hành.
~~~

Trong nested subscribe, hai GET đều có quyền render. Chỉ nhìn code theo thứ tự từ trên xuống sẽ không nhìn ra thứ tự arrival đảo.

### 3.2. Vì sao gọi `takeUntilDestroyed` ở outer chưa đủ?

~~~ts
this.route.paramMap.pipe(
  takeUntilDestroyed(this.destroyRef)
).subscribe(params => {
  this.api.getById(params.get('id')!).subscribe(product => {
    this.product.set(product);
  });
});
~~~

Khi component bị destroy, `takeUntilDestroyed` kết thúc **outer subscription**. Các inner `subscribe` tự tạo không được kết nối vẫn có thể nhận response; callback có thể cập nhật state sau khi view không còn.

Chuyển `takeUntilDestroyed` sang **chuỗi đã flatten** mới tạo đúng cancellation boundary:

~~~ts
this.route.paramMap.pipe(
  map(params => params.get('id')),
  filter((id): id is string => !!id),
  distinctUntilChanged(),
  switchMap(id => this.api.getById(id)),
  takeUntilDestroyed(this.destroyRef)
).subscribe(product => {
  this.product.set(product);
});
~~~

### 3.3. Tác dụng phụ bị lặp còn nguy hiểm hơn render stale

Hai subscriptions lên một cold HTTP POST có thể gửi **hai lệnh ghi**, không chỉ hiện kết quả trễ:

~~~ts
const save$ = this.http.post('/api/payments', command);
save$.subscribe();
save$.subscribe(); // Có thể tạo thêm một POST.
~~~

Không xem `subscribe()` như “đăng ký observer thuần” đối với cold side-effectful source. Mỗi subscription có thể kích hoạt lại work. Dùng **một owner command** và server idempotency nếu nghiệp vụ cần chống duplicate.

## 4. Mini-trace lỗi: nested subscribe giữa route và HTTP

Giả sử URL ban đầu là `/products/P42` rồi user chuyển ngay sang `/products/P41`.

~~~ts
// Anti-pattern trong component Angular.
constructor() {
  this.route.paramMap.subscribe(params => {
    const id = params.get('id');
    if (!id) return;

    this.loading.set(true);
    this.api.getById(id).subscribe({
      next: product => {
        this.product.set(product);
        this.loading.set(false);
      },
      error: () => {
        this.error.set('Không tải được.');
        this.loading.set(false);
      }
    });
  });
}
~~~

Code trên đã có handler lỗi **cho từng GET**, nhưng vẫn có ít nhất bốn vấn đề:

1. GET P42 không bị hủy khi route chuyển P41.
2. P42 có thể về sau P41 và ghi đè `product`.
3. `loading=false` của request cũ có thể tắt spinner trong lúc request mới còn pending.
4. Lifecycle của component không sở hữu những HTTP subscriptions đã tạo.

Gắn thêm `takeUntilDestroyed` vào outer có thể giải quyết route listener leak, **không** giải quyết vấn đề 1–4 của inner. Muốn chính sách *latest route wins*, dùng `switchMap` và state chuyển đổi nhất quán.

## 5. Bốn flattening operators: chọn bằng câu hỏi nghiệp vụ

Các operator `switchMap`, `concatMap`, `mergeMap` và `exhaustMap` đều biến **outer emissions thành inner Observables và flatten kết quả vào một stream duy nhất**, nhưng khác nhau về việc chấp nhận, xếp hàng, hủy hoặc chạy song song.

| Operator | Outer phát khi inner đang chạy | Dùng khi nào? | Hệ quả cần chấp nhận |
| --- | --- | --- | --- |
| `switchMap` | Unsubscribe inner trước, bắt đầu inner mới | **Mới nhất thắng**: route ID, autocomplete, bộ lọc | Result cũ bị bỏ, request đọc có thể bị hủy |
| `concatMap` | Xếp event mới vào hàng đợi, chờ theo thứ tự | **Mọi command phải được xử lý tuần tự**: upload steps, ordered writes | Queue có thể dài; một command chậm chặn các command sau |
| `mergeMap` | Chạy inner đồng thời; có thể giới hạn concurrency | **Các công việc độc lập**: tải nhiều ảnh/IDs | Result về đảo thứ tự; cần key/version guard khi cùng entity |
| `exhaustMap` | Bỏ event mới cho tới khi inner hoàn tất | **Bỏ click trùng lúc bận**: submit một form, refresh không overlap | Các intent xảy ra lúc bận **bị mất theo chủ đích** |

### 5.1. Nhìn theo cùng một chuỗi sự kiện

Outer phát A, B, C trong lúc request A chưa xong:

~~~text
switchMap:  A bắt đầu → B hủy A → C hủy B → giữ C
concatMap:  A hoàn tất → B hoàn tất → C hoàn tất
mergeMap:   A, B, C có thể chạy đồng thời; result nào xong trước phát trước
exhaustMap: A bắt đầu; bỏ B và C nếu chúng đến khi A pending
~~~

**Không có operator nào “tốt nhất” cho mọi trường hợp.** Một `exhaustMap` toàn cục có thể bỏ việc lưu đơn hàng B vì đơn A đang xử lý. Một `switchMap` trên POST có thể unsubscribe request cũ nhưng server vẫn commit, khiến UI không biết kết quả.

### 5.2. Hệ quả của `complete` và lỗi inner

`concatMap` phải đợi inner **complete** để chuyển sang công việc trong queue. Nếu inner không bao giờ complete (ví dụ WebSocket hoặc interval lâu sống), các event sau có thể chờ mãi. `exhaustMap` cũng bỏ mọi event tiếp theo nếu inner không complete. `mergeMap` với inner lâu sống có thể tạo ngày càng nhiều subscriptions nếu outer tiếp tục phát.

Khi một inner lỗi mà **không được xử lý bên trong**, lỗi thường lan lên output và có thể kết thúc cả pipeline. Vì vậy câu hỏi **“lỗi một request có nên kết thúc toàn workflow?”** phải được trả lời trước khi đặt `catchError`.

### 5.3. Quy tắc đọc tên operator theo domain

- “Chỉ kết quả lựa chọn **mới nhất** còn hợp lệ” → `switchMap`.
- “Mọi thao tác phải được hoàn tất **đúng thứ tự**” → `concatMap`.
- “Mỗi tác vụ **độc lập**, có giới hạn tải” → `mergeMap(project, concurrency)`.
- “Đang gửi thì **bỏ click lặp**” → `exhaustMap`.

Nếu yêu cầu là “latest **per product ID** nhưng đồng thời giữa nhiều IDs”, một operator toàn cục không đủ; cần phân tách concurrency theo key và test lifetime của từng nhóm.

## 6. Refactor route → HTTP: một chuỗi, một owner

### 6.1. Hợp đồng API và ViewModel

Ta dùng ví dụ trang sản phẩm. Để bài học tự chứa, định nghĩa một model và API nhỏ:

~~~ts
// product-api.service.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export interface Product {
  id: string;
  name: string;
  revision: number;
}

export type ProductDetailsVm =
  | { kind: 'idle' }
  | { kind: 'loading'; productId: string }
  | { kind: 'ready'; product: Product }
  | { kind: 'error'; productId: string; message: string };

@Injectable({ providedIn: 'root' })
export class ProductApi {
  private readonly http = inject(HttpClient);

  getById(productId: string): Observable<Product> {
    return this.http.get<Product>(
      '/api/products/' + encodeURIComponent(productId)
    );
  }
}
~~~

Một ứng dụng production còn cần **runtime validation**, scope/authorization và revision contract ở chỗ thích hợp; generic `HttpClient.get<Product>` chỉ khai báo type, không kiểm tra JSON runtime.

### 6.2. Angular standalone component dùng `AsyncPipe`

~~~ts
// product-details.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { ActivatedRoute } from '@angular/router';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

@Component({
  selector: 'app-product-details',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm$ | async; as vm) {
      @switch (vm.kind) {
        @case ('idle') {
          <p>Chưa chọn sản phẩm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải {{ vm.productId }}...</p>
        }
        @case ('ready') {
          <h1>{{ vm.product.name }}</h1>
          <p>Revision: {{ vm.product.revision }}</p>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
        }
      }
    }
  `
})
export class ProductDetailsComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(ProductApi);

  readonly vm$ = this.route.paramMap.pipe(
    map(params => (params.get('id') ?? '').trim()),
    distinctUntilChanged(),
    switchMap(id => {
      if (!id) {
        return of<ProductDetailsVm>({ kind: 'idle' });
      }

      return this.api.getById(id).pipe(
        map((product): ProductDetailsVm => ({
          kind: 'ready',
          product
        })),
        catchError(() => of<ProductDetailsVm>({
          kind: 'error',
          productId: id,
          message: 'Không tải được thông tin sản phẩm.'
        })),
        startWith({
          kind: 'loading',
          productId: id
        } as ProductDetailsVm)
      );
    })
  );
}
~~~

Ở đây **không có manual `subscribe()`** trong component:

1. `AsyncPipe` subscribe `vm$` khi template cần đọc và unsubscribe khi view bị destroy.
2. `switchMap` subscribe GET của ID hiện hành và unsubscribe GET cũ khi ID đổi.
3. `startWith(loading)` cung cấp một trạng thái loading gắn với chính request ID ấy.
4. `catchError` **bên trong** cho lỗi GET thành một ViewModel, không làm stream route chết.
5. `distinctUntilChanged` tránh reload nếu route phát lại đúng ID cũ, theo policy đang chọn.

Nếu cần manual refresh cùng ID, đừng dựa trên duplicate route params; thêm một trigger reload riêng và mô hình hóa lần load mới một cách tường minh.

### 6.3. Timeline sau khi chuyển sang `switchMap`

~~~text
t0: route P42 → emit loading(P42), GET(P42) bắt đầu.
t1: route P41 → GET(P42) unsubscribe,
                 emit loading(P41), GET(P41) bắt đầu.
t2: GET(P41) hoàn tất → ready(P41).
t3: HTTP response P42 cũ không còn observer của chain này.
Final: UI vẫn là P41.
~~~

Trong phần lớn Angular HttpClient backends, unsubscribe GET còn có thể yêu cầu hủy kết nối client; test có thể xác nhận subscription/request cancellation. Nhưng **server có thể đã xử lý request**, và cancellation client không phải một transactional rollback.

### 6.4. Tại sao ViewModel union tốt hơn ba biến độc lập?

Code nested subscribe cũ thường có:

~~~ts
readonly product = signal<Product | null>(null);
readonly loading = signal(false);
readonly error = signal<string | null>(null);
~~~

Ba writable Signals độc lập có thể rơi vào trạng thái `loading=false, error!=null, product!=null` khó hiểu khi nhiều response race. Một `ProductDetailsVm` union cho template **một snapshot hợp lệ** mỗi lần emission: loading, ready hoặc error. Nếu app có stale-while-revalidate, hãy định nghĩa một nhánh `ready {refreshing:boolean}` với invariant rõ, thay vì lẫn dữ liệu cũ vào trường dùng cho request mới.

### 6.5. Trường hợp đổi ID rồi quay lại ID cũ

Với trace P42 → P41 → P42, `distinctUntilChanged` không bỏ lần P42 cuối vì giá trị ngay trước đó là P41. GET(P42) mới được tạo. Nếu API cần cache dữ liệu per ID, có thể thêm layer cache riêng có invalidation/version contract; **đừng** biến nested subscribe thành “cache tự nhiên” do request cũ vẫn còn chạy.

### 6.6. Những điều `switchMap` chưa tự bảo đảm

`switchMap` bảo vệ **một chuỗi subscriber** theo latest ID; nó không kiểm tra:

- Payload GET có đúng `product.id===id` hay không.
- Product có đúng tenant/auth scope hay không.
- Revision có mới hơn state nhận từ WebSocket hoặc polling hay không.
- Một producer khác có thể dispatch dữ liệu P42 vào global Store hay không.

Khi nhiều producer cùng cập nhật NgRx EntityState, còn cần reducer guard dựa trên **scope, ID, revision/tombstone**; `switchMap` chỉ là một lớp điều phối request.

## 7. Search form: debounce và latest-result policy

Autocomplete là nơi nested subscribe rất dễ tạo UI “nhảy về query cũ”:

~~~ts
// Anti-pattern:
this.searchControl.valueChanges.subscribe(term => {
  this.api.search(term).subscribe(results => {
    this.results.set(results);
  });
});
~~~

Người dùng gõ “ang” rồi “angular”; response cho “ang” có thể về sau “angular”. Ngoài ra mỗi phím tạo một HTTP request nếu không debounce.

### 7.1. API và ViewModel cho search

~~~ts
import { HttpClient } from '@angular/common/http';
import { FormControl } from '@angular/forms';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface SearchResult {
  id: string;
  title: string;
}

type SearchVm =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | {
      kind: 'ready';
      query: string;
      items: readonly SearchResult[];
    }
  | { kind: 'error'; query: string; message: string };

// Fragment trong component (api là service đã inject).
readonly searchControl = new FormControl('', {
  nonNullable: true
});

readonly searchVm$ = this.searchControl.valueChanges.pipe(
  startWith(this.searchControl.value),
  map(value => value.trim()),
  debounceTime(250),
  distinctUntilChanged(),
  switchMap(query => {
    if (!query) {
      return of<SearchVm>({ kind: 'idle' });
    }
    return this.api.search(query).pipe(
      map((items): SearchVm => ({
        kind: 'ready',
        query,
        items
      })),
      catchError(() => of<SearchVm>({
        kind: 'error',
        query,
        message: 'Không thể tìm kiếm.'
      })),
      startWith({
        kind: 'loading',
        query
      } as SearchVm)
    );
  })
);
~~~

Đoạn trên dùng một API giả định `search(query): Observable<SearchResult[]>` do ứng dụng cung cấp. Nó thuộc cùng phương pháp với ProductApi, không phải method mặc định của Angular.

### 7.2. Vì sao thứ tự operator quan trọng?

- `startWith(control.value)` đầu chuỗi phát cả query hiện tại khi subscriber bắt đầu.
- `map(trim)` và `distinctUntilChanged` tránh search nhiều lần vì các khoảng trắng tương đương.
- `debounceTime(250)` chờ user tạm dừng nhập; nó **không phải** cơ chế ngăn stale response.
- `switchMap` hủy inner request của query trước khi query mới (sau debounce) xuất hiện.
- `catchError` trong inner biến lỗi của một lần tìm kiếm thành kết quả UI, để lần nhập sau vẫn hoạt động.

**Điểm tinh tế:** Với debounce đặt **trước** `switchMap`, sau khi user gõ query mới nhưng trước khi hết 250 ms, inner request cũ **chưa bị hủy**. Nếu yêu cầu cực nghiêm “không bao giờ render kết quả query trước ngay từ phím mới đầu tiên”, hãy điều chỉnh pipeline/UI guard theo raw query (ví dụ reset/hủy ngay theo raw event và debounce bên trong inner). Không tuyên bố cách đặt operator hiện tại bảo đảm hủy ngay khi phím được nhấn.

### 7.3. Anti-pattern: `of(query).pipe(debounceTime(...))` không phải delay

~~~ts
// Không dùng pattern này để trì hoãn một giá trị đơn lẻ:
of(query).pipe(debounceTime(250));
~~~

`of(query)` phát một giá trị rồi **complete đồng bộ**. Trong RxJS, `debounceTime` có thể flush giá trị còn pending ngay khi source complete, vì vậy chuỗi này **không đảm bảo đợi đủ 250 ms**. Muốn hủy ngay khi raw query đổi nhưng chỉ gửi GET sau một khoảng yên lặng, dùng `switchMap` ngoài cùng trên raw event và `timer(250)` bên trong như mục 7.4.

### 7.4. Biến thể đúng: raw query đổi là cancel, đợi timer rồi search

~~~ts
import { timer } from 'rxjs';

readonly immediateCancelVm$ =
  this.searchControl.valueChanges.pipe(
    startWith(this.searchControl.value),
    map(query => query.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (!query) return of<SearchVm>({ kind: 'idle' });

      return timer(250).pipe(
        switchMap(() =>
          this.api.search(query).pipe(
            map((items): SearchVm => ({
              kind: 'ready',
              query,
              items
            })),
            catchError(() => of<SearchVm>({
              kind: 'error',
              query,
              message: 'Không thể tìm kiếm.'
            }))
          )
        ),
        startWith({
          kind: 'loading',
          query
        } as SearchVm)
      );
    })
  );
~~~

Khi raw query đổi, `switchMap` ngoài cùng unsubscribe cả **timer cũ và HTTP cũ ngay**; sau 250 ms mới phát request của query mới. Đây là chiến lược tốt hơn nếu UI phải ẩn/hủy kết quả cũ tức thì. Nếu muốn loading chỉ hiện sau debounce, tách state “đang gõ” và “đang tải” hoặc chuyển `startWith` vào inner HTTP phase; đó là quyết định UX, không phải một operator thần kỳ.

## 8. `catchError`: đặt trong inner hay ngoài flattening?

Một trong những lỗi khó phát hiện nhất sau khi “sửa nested subscribe” là vẫn đặt error handler ở vị trí khiến toàn chuỗi ngừng nhận intents sau một lỗi tạm thời.

### 8.1. `catchError` ngoài `switchMap`: cả workflow có thể kết thúc

~~~ts
const vm$ = selectedId$.pipe(
  switchMap(id => api.getById(id)),
  catchError(() => of(null))
);
~~~

Khi GET của ID đầu tiên lỗi:

1. Lỗi inner đi qua `switchMap` lên output.
2. `catchError` ngoài cùng thay **toàn bộ pipeline** bằng `of(null)`.
3. `of(null)` phát một giá trị rồi complete.
4. Subscription không còn nghe `selectedId$` để chạy GET cho ID sau.

Điều này có thể **đúng nếu** chính sách là “một lỗi fatal dừng hẳn session”, nhưng thường **sai** với autocomplete, route details hay polling cần phục hồi.

### 8.2. `catchError` trong inner: cô lập lỗi từng request

~~~ts
const vm$ = selectedId$.pipe(
  switchMap(id =>
    api.getById(id).pipe(
      map(product => ({
        kind: 'ready' as const,
        product
      })),
      catchError(() => of({
        kind: 'error' as const,
        productId: id
      }))
    )
  )
);
~~~

Khi GET(P42) lỗi, inner cho ra một error ViewModel rồi complete. **Outer `selectedId$` vẫn sống**; một lần chọn P41 sau đó tạo GET mới.

### 8.3. Lỗi dữ liệu sai shape không nhất thiết là network error

Ngay cả HTTP 200 cũng có thể chứa JSON thiếu ID/revision. Ở ranh giới API, parse/validate payload trước khi phát result domain; nếu không hợp lệ, trả error ViewModel hoặc action lỗi **theo từng request**. Không dùng `as Product` làm bằng chứng runtime dữ liệu an toàn.

Ví dụ:

~~~ts
function parseProduct(raw: unknown): Product {
  if (!raw || typeof raw !== 'object') {
    throw new Error('Invalid product payload');
  }
  const data = raw as Record<string, unknown>;
  if (typeof data['id'] !== 'string' ||
      typeof data['name'] !== 'string' ||
      typeof data['revision'] !== 'number' ||
      !Number.isSafeInteger(data['revision']) ||
      data['revision'] < 0) {
    throw new Error('Invalid product fields');
  }
  return {
    id: data['id'],
    name: data['name'],
    revision: data['revision']
  };
}
~~~

Khi `map(parseProduct)` nằm **bên trong** GET inner trước `catchError`, lỗi validate được biến thành một result có nghĩa và không kết thúc outer route stream.

### 8.4. Cần tách “lỗi có thể phục hồi” và “lỗi bắt buộc kết thúc”

| Loại lỗi | Chính sách thường hợp lý |
| --- | --- |
| HTTP 503 cho một search | Inner error ViewModel, cho query mới tiếp tục |
| HTTP 404 cho một product | Hiển thị missing/error theo server contract, cho route khác tiếp tục |
| Access revoked/401 | Thoát phiên, xóa cache nhạy cảm, điều phối auth riêng |
| JSON không khớp schema | Báo protocol error, log redacted diagnostics; không đưa payload xấu vào Store |
| Lỗi programmer/invariant không thể phục hồi | Có thể propagate để test/supervisor phát hiện, không im lặng nuốt |
| POST timeout sau khi server nhận | Outcome **unconfirmed**, không tự tuyên bố failed/rollback |

Không dùng `catchError(() => EMPTY)` cho mọi lỗi một cách mù quáng; nó có thể giấu lỗi và khiến UI không có thông báo, trong khi business request không thành công.

### 8.5. Có thể dùng `retry` ở inner, nhưng phải cân nhắc idempotency

~~~ts
selectedId$.pipe(
  switchMap(id =>
    api.getById(id).pipe(
      retry({ count: 2, delay: 200 }),
      catchError(() => of(null))
    )
  )
);
~~~

Với GET read-only, retry có giới hạn có thể chấp nhận được. Dù vậy, cần phân loại 4xx/5xx, rate limits, backoff/jitter theo nhu cầu; code minh họa chỉ nêu vị trí. Với POST có side effects, retry tự động có thể tạo tác vụ trùng **nếu server không có idempotency contract**.

## 9. Lifecycle: `takeUntilDestroyed` phải sở hữu cả inner

### 9.1. Một cái bẫy về vị trí operator

Hai pipeline sau **không tương đương về teardown** khi outer được hoàn tất:

~~~ts
// Trường hợp A: takeUntilDestroyed ở ngoài trước switchMap.
source$.pipe(
  takeUntilDestroyed(this.destroyRef),
  switchMap(id => api.getById(id))
).subscribe(...);

// Trường hợp B: takeUntilDestroyed sau switchMap.
source$.pipe(
  switchMap(id => api.getById(id)),
  takeUntilDestroyed(this.destroyRef)
).subscribe(...);
~~~

Khi DestroyRef kích hoạt:

- Trong **A**, outer bị complete, nhưng `switchMap` có thể **đợi inner hiện hành hoàn tất** trước khi output complete. Inner dài hạn có thể sống tiếp.
- Trong **B**, subscription tới output của `switchMap` được unsubscribe trực tiếp, khiến cả outer và inner hiện hành teardown.

Đó là lý do với mục tiêu hủy **toàn bộ work của component**, nên đặt `takeUntilDestroyed` ở **cuối chuỗi xử lý** (sau flattening) hoặc thiết kế ownership tương đương.

### 9.2. Cần import đúng public API

~~~ts
import {
  DestroyRef,
  Component,
  inject
} from '@angular/core';
import {
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';
import {
  switchMap
} from 'rxjs';

@Component({
  standalone: true,
  template: `<p>Kiểm thử lifecycle</p>`
})
export class OwnedDetailComponent {
  private readonly destroyRef = inject(DestroyRef);
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(ProductApi);

  constructor() {
    this.route.paramMap.pipe(
      map(params => params.get('id')),
      filter((id): id is string => id !== null && !!id.trim()),
      distinctUntilChanged(),
      switchMap(id => this.api.getById(id)),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe({
      next: product => this.handleProduct(product),
      error: err => this.handleFatalError(err)
    });
  }

  private handleProduct(product: Product): void {
    // Side effect có owner component.
  }

  private handleFatalError(_err: unknown): void {
    // Error policy của outer boundary.
  }
}
~~~

Ví dụ là một **manual subscription có owner đúng**, không có nested subscribe. Trong file thực tế cần import thêm `ActivatedRoute`, `map/filter/distinctUntilChanged` và các types đúng module; các import ở các mục trước cung cấp patterns tương ứng.

### 9.3. Subscription manual vẫn có chỗ đứng

Một integration bắt buộc gọi API imperative bên ngoài template có thể cần một cuối chuỗi `subscribe()`:

~~~ts
this.auditEvents$.pipe(
  takeUntilDestroyed(this.destroyRef)
).subscribe(event => {
  externalReporter.record(event);
});
~~~

Đó là hợp lệ nếu `externalReporter.record` là side effect có contract và lifetime rõ. Không cần biến mọi Observable thành Signal nếu consumer cuối cùng là một imperative gateway; quan trọng là **không mở thêm work bí mật** bên trong callback.

### 9.4. `Subscription.add` giải quyết được hủy, chưa giải quyết policy

~~~ts
const parent = new Subscription();

const outer = source$.subscribe(id => {
  const inner = api.getById(id).subscribe(...);
  parent.add(inner);
});
parent.add(outer);

// Khi parent.unsubscribe(), các inner đã add bị hủy.
~~~

Pattern này **có thể** nối quyền teardown, nhưng vẫn để mọi GET bắt đầu song song, không tự chọn latest/FIFO, không gom error handling, và parent có thể tích lũy references đến nhiều inner subscriptions. Dùng flattening operator phù hợp thường rõ hơn cả về code lẫn yêu cầu nghiệp vụ.

### 9.5. DestroyRef, `AsyncPipe` và `toSignal` là các owner khác nhau

| Consumer | Ownership thông dụng | Điều cần kiểm tra |
| --- | --- | --- |
| Template `AsyncPipe` | View/template subscription | View destroy hủy chuỗi đã flatten |
| `toSignal(observable$)` | Injection context/injector | Lifecycle và error behavior của interop |
| Manual `subscribe` trong component | `takeUntilDestroyed` hoặc Subscription teardown | Hủy cả inner, không chỉ outer |
| NgRx Effect | Root/feature Effects service | Không vô tình giữ work từ scope/tenant cũ |
| Root service có stream chung | Service/injector lifetime | Component destroy không hủy root-owned stream |

Component bị destroy **không tự động** dừng một NgRx root Effect đang xử lý action mà component đã phát. Phải thiết kế state/scope/operation admission đúng.

## 10. `finalize`: trạng thái kết thúc của request hay toàn pipeline?

`finalize` chạy khi Observable **complete, error hoặc bị unsubscribe**. Đặt nó ở đâu quyết định nó mô tả **một request** hay **toàn bộ luồng**.

### 10.1. `finalize` trong inner

~~~ts
routeId$.pipe(
  switchMap(id =>
    api.getById(id).pipe(
      finalize(() => {
        console.log('GET finished/cancelled:', id);
      })
    )
  )
);
~~~

Khi chuyển P42 → P41, cleanup GET P42 gọi `finalize` của **P42**, dù P42 chưa trả response. Đây là nơi phù hợp để log request lifetime hoặc release resource **thuộc riêng request**.

### 10.2. `finalize` ngoài `switchMap`

~~~ts
routeId$.pipe(
  switchMap(id => api.getById(id)),
  finalize(() => {
    console.log('Whole route stream terminated');
  })
);
~~~

Ở đây outer `finalize` chỉ chạy khi **cả chuỗi** hoàn tất/error/unsubscribe, ví dụ khi component destroy, không chạy sau mỗi GET success.

### 10.3. Tránh cờ loading toàn cục bị request cũ tắt nhầm

~~~ts
// Có thể gây flash sai nếu một shared flag bị nhiều
// request khác nhau cùng set/unset.
switchMap(id =>
  api.getById(id).pipe(
    finalize(() => this.loading.set(false))
  )
);
~~~

Khi ID đổi, old inner bị unsubscribe và `finalize` của nó chạy ngay; nó có thể tắt loading trong lúc **GET mới sắp bắt đầu**. Với route/search nên phát một **discriminated ViewModel** gắn với current ID như mục 6; nếu cần loading counter cho nhiều tác vụ độc lập, quản lý **request IDs/counter** và chỉ clear đúng owner.

### 10.4. `finalize` không biểu thị success

`finalize` được gọi khi request **bị hủy** cũng như khi response thành công. Không dùng:

~~~ts
finalize(() => {
  this.saved.set(true); // Sai: canceled/error cũng chạy.
})
~~~

Tách `next/success`, `error` và `finalize` cho ba ý nghĩa khác nhau. Với write command, cancellation không phải bằng chứng server rollback; status `unconfirmed` có thể cần thiết.

## 11. Save command: `concatMap` khi phải giữ thứ tự

Không phải mọi sự kiện outer là “giá trị mới nhất của trạng thái”. Hai lần user nhấn “Thêm mục vào hàng đợi xuất bản” có thể là **hai công việc riêng** phải được gửi theo thứ tự. Dùng `switchMap` cho POST sẽ unsubscribe công việc thứ nhất khi công việc thứ hai đến; server vẫn có thể xử lý POST thứ nhất mà UI không biết.

### 11.1. Anti-pattern: nested subscribe làm thứ tự ngoài tầm kiểm soát

~~~ts
saveClicks$.subscribe(command => {
  this.http.post('/api/jobs', command).subscribe({
    next: () => this.showSaved(command.id),
    error: () => this.showError(command.id)
  });
});
~~~

Nếu hai POST bắt đầu gần nhau, backend xử lý hoàn tất có thể đảo thứ tự. Inner error không đi theo outer và `saveClicks$` complete không hủy các POST đã tạo.

### 11.2. Chụp snapshot command trước khi đưa vào queue

~~~ts
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';

export interface SaveNoteCommand {
  operationId: string;
  noteId: string;
  text: string;
  expectedRevision: number;
}

export interface SaveNoteReply {
  operationId: string;
  noteId: string;
  committedRevision: number;
}

// Port để bài học không phụ thuộc implementation transport.
@Injectable()
export abstract class NotesApi {
  abstract save(
    command: SaveNoteCommand
  ): Observable<SaveNoteReply>;
}
~~~

Các field command phải là **snapshot tại thời điểm intent được ghi nhận**; không giữ tham chiếu tới một FormGroup mutable rồi đọc ở thời điểm request được dequeue. Nếu queue có ba lệnh, mỗi lệnh phải mang đúng text/revision của chính nó. `operationId` cần được backend hiểu nếu muốn chống duplicate write khi retry.

### 11.3. Pipeline một subscription với `concatMap`

~~~ts
import {
  Component,
  DestroyRef,
  inject,
  signal
} from '@angular/core';
import {
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';
import {
  Subject,
  catchError,
  concatMap,
  map,
  of,
  startWith
} from 'rxjs';

type SaveVm =
  | { kind: 'idle' }
  | { kind: 'saving'; operationId: string }
  | { kind: 'saved'; reply: SaveNoteReply }
  | {
      kind: 'unconfirmed';
      operationId: string;
      message: string;
    };

@Component({
  standalone: true,
  template: `
    <button type="button" (click)="enqueueSave()">
      Xếp lưu
    </button>
    <p role="status">{{ saveState().kind }}</p>
  `
})
export class NoteQueueComponent {
  private readonly api = inject(NotesApi);
  private readonly destroyRef = inject(DestroyRef);
  private readonly commands = new Subject<SaveNoteCommand>();
  private sequence = 0;
  readonly saveState = signal<SaveVm>({ kind: 'idle' });

  constructor() {
    this.commands.pipe(
      concatMap(command =>
        this.api.save(command).pipe(
          map((reply): SaveVm => ({
            kind: 'saved',
            reply
          })),
          // Không tự khẳng định server đã rollback nếu
          // network timeout hoặc connection bị mất.
          catchError(() => of<SaveVm>({
            kind: 'unconfirmed',
            operationId: command.operationId,
            message: 'Cần đối soát kết quả lưu.'
          })),
          startWith({
            kind: 'saving',
            operationId: command.operationId
          } as SaveVm)
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(result => this.saveState.set(result));
  }

  enqueueSave(): void {
    this.sequence += 1;
    const command: SaveNoteCommand = {
      operationId: 'demo-' + this.sequence,
      noteId: 'N42',
      text: 'Nội dung snapshot tại lần bấm ' + this.sequence,
      expectedRevision: this.sequence - 1
    };
    this.commands.next(command);
  }
}
~~~

Đoạn `expectedRevision = sequence - 1` chỉ là **dữ kiện minh họa cho chuỗi tác vụ trong bài**, **không phải** cách tính server revision trong production. Trong hệ thống thật, revision phải lấy từ authoritative state/server acknowledgement; nếu hai commands được xếp hàng khi revision cũ chưa được xác nhận, cần chiến lược command chaining/rebase hoặc dừng queue khi conflict.

### 11.4. Ba quyết định mà `concatMap` không tự làm

1. **Admission:** command nào được phép enqueue (form validation, auth, double-click, giới hạn queue).
2. **Error policy:** lỗi 409 conflict có nên dừng queue để rebase? Lỗi HTTP timeout nên đánh dấu unconfirmed hay tự retry? `catchError` inner ở ví dụ **cho phép queue tiếp tục** — chỉ phù hợp nếu domain chấp nhận điều đó.
3. **Durability:** khi component destroy, `takeUntilDestroyed` hủy cả subscription và queue pending. Nếu command phải tiếp tục sau khi UI rời trang, owner nên là root-level command service/store/background process, không phải component.

Trong nhiều hệ thống tài chính/đơn hàng, **không nên** dùng component-local `concatMap` rồi mặc định “các command sẽ được lưu bền” — nếu browser đóng, queue memory biến mất. Dùng backend durable queue và idempotency khi yêu cầu như vậy.

### 11.5. `concatMap` đảm bảo thứ tự *subscription*, không đảm bảo transaction server

Trong client Observable, request B không được subscribe trước khi A inner complete. Nhưng việc server đã commit hay chưa sau HTTP timeout vẫn không chắc nếu server không cung cấp xác nhận đáng tin. Đừng tự suy “A lỗi kết nối nên B có thể chạy và dữ liệu chắc không đổi”. Business policy cần được viết rõ ngoài operator.

## 12. Submit form: `exhaustMap` khi click lặp phải bị bỏ

Một form chỉ cho phép **một lần submit đang xử lý**. Nếu user double-click, nghiệp vụ muốn bỏ event thứ hai, không xếp hàng hai POST. Đây là nơi `exhaustMap` có nghĩa.

### 12.1. Command snapshot và handler chỉ mô tả intent

~~~ts
import { FormControl, FormGroup } from '@angular/forms';
import {
  Subject,
  catchError,
  exhaustMap,
  map,
  of,
  startWith
} from 'rxjs';

interface SubmitProfileCommand {
  operationId: string;
  displayName: string;
}

type SubmitVm =
  | { kind: 'idle' }
  | { kind: 'sending'; operationId: string }
  | { kind: 'accepted'; operationId: string }
  | {
      kind: 'unconfirmed';
      operationId: string;
      message: string;
    };

// Fragment của một component có api.submitProfile(command):
readonly form = new FormGroup({
  displayName: new FormControl('', {
    nonNullable: true
  })
});

private readonly submits = new Subject<SubmitProfileCommand>();
private operationSeq = 0;
readonly submitVm = signal<SubmitVm>({ kind: 'idle' });

constructor() {
  this.submits.pipe(
    exhaustMap(command =>
      this.api.submitProfile(command).pipe(
        map((): SubmitVm => ({
          kind: 'accepted',
          operationId: command.operationId
        })),
        catchError(() => of<SubmitVm>({
          kind: 'unconfirmed',
          operationId: command.operationId,
          message: 'Chưa xác minh được kết quả submit.'
        })),
        startWith({
          kind: 'sending',
          operationId: command.operationId
        } as SubmitVm)
      )
    ),
    takeUntilDestroyed(this.destroyRef)
  ).subscribe(vm => this.submitVm.set(vm));
}

submit(): void {
  if (this.form.invalid || !this.form.controls.displayName.value.trim()) {
    return;
  }
  this.operationSeq += 1;
  this.submits.next({
    operationId: 'profile-' + this.operationSeq,
    displayName: this.form.controls.displayName.value.trim()
  });
}
~~~

Đây là **component fragment**: trong file thực tế cần định nghĩa/inject `api`, `destroyRef`, các imports và template `(ngSubmit)="submit()"`. Không phải một class Angular standalone hoàn chỉnh. Ngữ nghĩa quan trọng là: handler `submit()` chỉ validate/snapshot/emit intent; subscription pipeline sở hữu work và cleanup.

### 12.2. Truy vết double-click

~~~text
t0: Submit op-1 → HTTP POST bắt đầu.
t1: Submit op-2 khi op-1 pending → exhaustMap bỏ op-2.
t2: Server response op-1 → emit accepted(op-1).
t3: Submit op-3 sau op-1 complete → POST op-3 bắt đầu.
~~~

Với operator này, **op-2 không được enqueue hay gửi**. Đó là chủ đích, không phải một lỗi không thấy response. Nếu mọi lần user click phải được xử lý, `exhaustMap` là **sai**; cân nhắc `concatMap` hoặc hàng đợi domain.

### 12.3. Global `exhaustMap` trong NgRx có thể bỏ thao tác của entity khác

Nếu một Effect nghe `saveRequested({noteId})` của **toàn bộ ứng dụng** rồi dùng `exhaustMap`, khi đang lưu N41 nó có thể bỏ lệnh lưu N42 dù hai note độc lập. Phải xác định **phạm vi “đang bận”**:

~~~text
Busy theo một form/component:
  exhaustMap là lựa chọn hợp lý cho double-click.

Busy theo từng noteId:
  cần coordinator theo key, mỗi key một policy.

Busy toàn app:
  chỉ dùng exhaustMap nếu domain thật sự loại trừ toàn cục.
~~~

Không dùng `groupBy` trên key vô hạn một cách tùy tiện mà không có cleanup/eviction, vì bản thân các groups cũng có lifetime và tài nguyên.

### 12.4. Button `disabled` là UX, không thay operator policy

~~~html
<button
  type="submit"
  [disabled]="form.invalid || submitVm().kind === 'sending'">
  Gửi
</button>
~~~

Disabled giúp user biết đang bận và giảm click trùng trong UI, nhưng event có thể phát từ code khác. `exhaustMap` là admission policy trong stream; backend vẫn cần idempotency nếu duplicate request có thể được gửi bởi retries, tab khác hoặc network replay.

## 13. Nhiều GET độc lập: `mergeMap` có giới hạn concurrency

Nếu user muốn tải thumbnail cho 20 sản phẩm độc lập, latest-wins theo một ID là sai: `switchMap` sẽ hủy những GET trước và chỉ giữ item cuối. Nếu mỗi item phải được xử lý, dùng `mergeMap` với giới hạn số request chạy đồng thời.

### 13.1. Anti-pattern nested subscribe dạng fan-out

~~~ts
productIds$.subscribe(ids => {
  ids.forEach(id => {
    this.api.getById(id).subscribe(product => {
      this.cache.update(items => [...items, product]);
    });
  });
});
~~~

Mỗi lần outer phát một mảng, có thể tạo hàng loạt GET không giới hạn; một request lỗi không có policy chung, và mảng ID mới có thể làm requests cũ tiếp tục đổ vào cache.

### 13.2. `from(ids) + mergeMap(project, 3)`

~~~ts
import {
  catchError,
  from,
  map,
  mergeMap,
  of,
  toArray
} from 'rxjs';

type ProductLoadResult =
  | { kind: 'ok'; product: Product }
  | { kind: 'error'; productId: string };

function loadMany(
  api: ProductApi,
  ids: readonly string[]
) {
  return from(ids).pipe(
    mergeMap(
      id => api.getById(id).pipe(
        map((product): ProductLoadResult => ({
          kind: 'ok',
          product
        })),
        catchError(() => of<ProductLoadResult>({
          kind: 'error',
          productId: id
        }))
      ),
      3 // Tối đa ba inner subscriptions cùng lúc.
    ),
    toArray()
  );
}
~~~

Một lỗi của P41 được biến thành `{kind:'error',productId:'P41'}`, để P42 và P43 vẫn tải. `toArray()` phát một mảng khi **tất cả inner hoàn tất**; thứ tự của mảng là **thứ tự completion**, không nhất thiết trùng thứ tự `ids`.

Nếu UI cần giữ thứ tự input, lưu index trong kết quả rồi sort/mapping lại theo index. Nếu chỉ cần cập nhật dần khi mỗi item tải xong, **bỏ `toArray()`**, dùng stream of per-item results.

### 13.3. Một outer mảng thay đổi có thể cần `switchMap` bọc `mergeMap`

Khi productIds list A không còn phù hợp sau khi người dùng đổi filter, có thể dùng:

~~~ts
const results$ = productIds$.pipe(
  switchMap(ids =>
    from(ids).pipe(
      mergeMap(
        id => api.getById(id).pipe(
          catchError(() => EMPTY)
        ),
        3
      )
    )
  )
);
~~~

Ở **mức danh sách**: `switchMap` hủy toàn bộ fan-out cũ khi list đổi. Ở **mức từng item trong list hiện hành**: `mergeMap(...,3)` cho chạy tối đa 3 GET song song. Ví dụ này bỏ lỗi per item bằng `EMPTY` chỉ để minh họa composition; sản phẩm thật nên phát error result có ID như mục 13.2 để tránh im lặng mất item.

### 13.4. Không dùng `mergeMap` mù cho các lần cập nhật cùng entity

Hai PUT cùng jobId có thể cạnh tranh và response đến đảo thứ tự. `mergeMap` chỉ đúng nếu domain bảo đảm các tasks độc lập hoặc đã có version/idempotency/conflict resolution tương ứng. Parallelism nên dựa trên **key và semantic**, không phải mọi request đều độc lập chỉ vì API trả Observable.

## 14. Nhiều phụ thuộc đồng bộ: `combineLatest` và `withLatestFrom` thay callback lồng nhau

Nested subscribe không chỉ xuất hiện ở HTTP; nó còn xuất hiện khi component subscribe một stream để lấy “giá trị mới nhất” của một stream khác:

~~~ts
// Anti-pattern: mỗi routeId tạo thêm một auth subscription.
this.routeId$.subscribe(productId => {
  this.tenantId$.subscribe(tenantId => {
    this.api.getForTenant(tenantId, productId).subscribe(...);
  });
});
~~~

Sau ba lần route thay đổi, bạn có thể có **ba subscriptions tenantId**; một lần tenant đổi tạo ba GET, kể cả với các route IDs cũ.

### 14.1. Cả route và tenant thay đổi đều cần tải lại

~~~ts
import {
  combineLatest,
  distinctUntilChanged,
  filter,
  map,
  switchMap
} from 'rxjs';

const context$ = combineLatest([
  this.routeId$,
  this.tenantId$
]).pipe(
  filter(([productId, tenantId]) =>
    !!productId && !!tenantId
  ),
  map(([productId, tenantId]) => ({
    productId,
    tenantId
  })),
  distinctUntilChanged((a, b) =>
    a.productId === b.productId &&
    a.tenantId === b.tenantId
  )
);

const product$ = context$.pipe(
  switchMap(({ tenantId, productId }) =>
    this.api.getForTenant(tenantId, productId)
  )
);
~~~

Khi **một trong hai nguồn** thay đổi và cả hai đã emit, `combineLatest` phát context mới; `switchMap` hủy GET trước. Cả hai nguồn phải có giá trị đầu vào; nếu tenant ban đầu chưa emit, `combineLatest` chờ. Nếu cần xử lý logout khi tenant null, **đừng filter bỏ null** rồi giữ UI cũ vô thời hạn; nên phát một ViewModel `unauthorized/idle` để hủy request cũ và xóa dữ liệu nhạy cảm.

### 14.2. Một click là trigger chính, tenant chỉ là snapshot phụ

Nếu nghiệp vụ là “chỉ khi user nhấn Reload mới tải”, không muốn tenant update **tự động** tạo request, dùng `withLatestFrom`/`concatLatestFrom`:

~~~ts
const reload$ = this.reloadClicks$.pipe(
  withLatestFrom(this.tenantId$, this.routeId$),
  switchMap(([, tenantId, productId]) =>
    this.api.getForTenant(tenantId, productId)
  )
);
~~~

`withLatestFrom` chỉ phát khi **reloadClicks$** emit và các stream phụ đã có latest values. Một thay đổi tenant riêng lẻ **không trigger GET**. Tuy nhiên, nếu tenant đổi trong lúc GET pending, pipeline trên **không tự cancel** request cũ — hãy có scope invalidation/cancel trigger hoặc kết hợp tenant context thành nguồn cancellation riêng khi yêu cầu bảo mật đòi hỏi.

### 14.3. NgRx `concatLatestFrom` lấy Store state sau action mà không subscribe thủ công

Trong một NgRx Effect:

~~~ts
readonly reload$ = createEffect(() =>
  this.actions$.pipe(
    ofType(productsReloadRequested),
    concatLatestFrom(() =>
      this.store.select(selectSelectedProductId)
    ),
    filter(([, id]) => !!id),
    switchMap(([, id]) =>
      this.api.getById(id!).pipe(
        map(product => productsLoadSucceeded({ product })),
        catchError(() => of(productsLoadFailed({
          productId: id!,
          message: 'Không tải được.'
        })))
      )
    )
  )
);
~~~

Đoạn này minh họa **operator composition**; `productsReloadRequested`, `selectSelectedProductId` và action results là các định danh giả định được feature định nghĩa. Ở mục 16 ta sẽ có một ví dụ NgRx actions/effect đầy đủ hơn, tránh dùng non-null assertion và có request correlation.

## 15. Signals + RxJS interop: đừng tạo subscription trong `effect()` một cách mù

Angular Signals hữu ích cho state đồng bộ; RxJS phù hợp với luồng bất đồng bộ có cancellation, errors, queuing và concurrency. Một anti-pattern mới là thay nested subscribe trong route bằng nested subscribe trong Signal effect:

~~~ts
// Anti-pattern: mỗi lần selectedId đổi lại tạo một subscription.
effect(() => {
  const id = this.selectedId();
  this.api.getById(id).subscribe(product => {
    this.product.set(product);
  });
});
~~~

Đoạn này vẫn có **cùng lỗi ownership**: mỗi lần effect rerun có thể mở một GET mới; nếu không đăng ký cleanup của lần chạy trước, GET cũ vẫn có thể trả dữ liệu.

### 15.1. Nếu cần effect thực sự, phải dùng `onCleanup`

~~~ts
effect(onCleanup => {
  const id = this.selectedId();
  const sub = this.api.getById(id).subscribe({
    next: product => this.product.set(product),
    error: () => this.error.set('Không tải được.')
  });

  onCleanup(() => sub.unsubscribe());
});
~~~

`onCleanup` được gọi trước lần rerun và khi effect destroy, nối lifetime inner subscription với lần effect execution. Pattern này **có thể** đúng cho những integrations imperative bắt buộc. Nhưng nó vẫn phải tự giải quyết state loading/error, tenant, validation và error recovery; với HTTP latest-wins, chuyển thành một RxJS pipeline rõ ràng thường dễ test hơn.

### 15.2. `toObservable(signal) → switchMap(...) → toSignal(...)`

~~~ts
import {
  Component,
  inject,
  signal
} from '@angular/core';
import {
  toObservable,
  toSignal
} from '@angular/core/rxjs-interop';
import {
  catchError,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

@Component({
  standalone: true,
  template: `
    @let current = details();
    @switch (current.kind) {
      @case ('idle') {
        <p>Chưa chọn.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải...</p>
      }
      @case ('ready') {
        <h2>{{ current.product.name }}</h2>
      }
      @case ('error') {
        <p role="alert">{{ current.message }}</p>
      }
    }
  `
})
export class SignalDetailsComponent {
  private readonly api = inject(ProductApi);
  readonly selectedId = signal('');

  readonly details = toSignal(
    toObservable(this.selectedId).pipe(
      switchMap(id => {
        if (!id.trim()) {
          return of<ProductDetailsVm>({ kind: 'idle' });
        }
        return this.api.getById(id).pipe(
          map((product): ProductDetailsVm => ({
            kind: 'ready',
            product
          })),
          catchError(() => of<ProductDetailsVm>({
            kind: 'error',
            productId: id,
            message: 'Không thể tải sản phẩm.'
          })),
          startWith({
            kind: 'loading',
            productId: id
          } as ProductDetailsVm)
        );
      })
    ),
    { initialValue: { kind: 'idle' } as ProductDetailsVm }
  );
}
~~~

Ở đây component không gọi `subscribe()`; `toSignal` tạo/sở hữu subscription của Observable trong Angular injection context. `switchMap` hủy inner GET cũ khi `toObservable` phát ID mới. `catchError` inner bảo vệ stream trước lỗi HTTP; nếu một lỗi thoát ra ngoài `toSignal`, việc đọc Signal sau đó có thể ném lỗi tùy contract của API.

### 15.3. `toObservable` không cam kết phát mọi write trung gian

~~~ts
selectedId.set('P41');
selectedId.set('P42');
selectedId.set('P43');
~~~

Nếu ba writes xảy ra trước khi Angular ổn định effect của `toObservable`, Observable có thể chỉ quan sát giá trị mới nhất, **không** phát đủ P41, P42, P43. Điều này thường phù hợp “latest selected ID wins”, nhưng **không** phù hợp nếu mỗi write đại diện cho một command độc lập cần xử lý.

Với command/event không được mất, dùng `Subject<Command>`, NgRx Action, event handler/queue service có owner rõ thay vì sử dụng một writable Signal như event bus.

### 15.4. Tránh hai nguồn state ghi vào nhau

~~~ts
// Anti-pattern: Observable từ Signal cập nhật lại chính Signal
// mà nó theo dõi, có nguy cơ feedback loop.
toObservable(this.query).subscribe(text => {
  this.query.set(text.trim());
});
~~~

Chuẩn hóa query ở **event handler** hoặc computed, rồi chuyển intent sang stream. Effect/Observable dùng để thực hiện tác vụ, không phải để lặp lại mirror writes giữa các mutable stores.

### 15.5. Nếu cần retry, đặt nó ở request scope

~~~ts
toObservable(this.selectedId).pipe(
  switchMap(id =>
    this.api.getById(id).pipe(
      retry({ count: 1, delay: 200 }),
      catchError(() => of(null))
    )
  )
);
~~~

Khi selectedId đổi, `switchMap` unsubscribe cả retry đang pending của ID cũ; không cho một retry P41 giữ quyền ghi vào view của P42. Ví dụ này minh họa GET đọc; với POST không được tự lặp retry nếu chưa có server idempotency.

## 16. NgRx Effects: làm phẳng theo Actions và guard trước khi cancel

Nested subscribe trong NgRx Effects thường là lỗi nghiêm trọng vì Effect phải trả về **Observable<Action>** để NgRx quản lý subscription, lỗi và action dispatch.

### 16.1. Anti-pattern Effects subscribe HTTP bên trong `tap`

~~~ts
// Không làm:
readonly load$ = createEffect(() =>
  this.actions$.pipe(
    ofType(productLoadRequested),
    tap(action => {
      this.api.getById(action.productId).subscribe(
        product => this.store.dispatch(
          productLoadSucceeded({ product })
        )
      );
    })
  ),
  { dispatch: false }
);
~~~

`tap` chỉ thực hiện một side effect đồng bộ khi action đi qua, còn inner HTTP subscription tồn tại ngoài Effect output. NgRx không nhìn thấy completion/errors của request, không thể áp dụng cancellation policy ở pipeline và test Effect khó quan sát result action một cách chính xác.

### 16.2. Action model có correlation

~~~ts
// product.actions.ts
import { createAction, props } from '@ngrx/store';

export const productLoadRequested = createAction(
  '[Product Details] Load Requested',
  props<{
    scopeId: string;
    productId: string;
    requestId: string;
  }>()
);

export const productLoadSucceeded = createAction(
  '[Product API] Load Succeeded',
  props<{
    scopeId: string;
    requestId: string;
    product: Product;
  }>()
);

export const productLoadFailed = createAction(
  '[Product API] Load Failed',
  props<{
    scopeId: string;
    requestId: string;
    productId: string;
    message: string;
  }>()
);
~~~

`scopeId` phân biệt tenant/session lifetime; `requestId` phân biệt hai lần load cùng product ID; `productId` xác nhận intent. Các IDs không thay thế authorization ở backend; chúng giúp reducer và Effect loại bỏ results không còn phù hợp.

### 16.3. Guard admission **trước** `switchMap`

~~~ts
// Một selector của feature trả yêu cầu đang active:
interface ActiveProductRequest {
  scopeId: string;
  productId: string;
  requestId: string;
}

// Giả sử selectActiveProductRequest đã được feature định nghĩa
// và reducer set nó khi chấp nhận Load Requested.
readonly load$ = createEffect(() =>
  this.actions$.pipe(
    ofType(productLoadRequested),
    concatLatestFrom(() =>
      this.store.select(selectActiveProductRequest)
    ),
    filter(([action, active]) =>
      !!action.scopeId.trim() &&
      !!action.productId.trim() &&
      !!action.requestId.trim() &&
      active !== null &&
      active.scopeId === action.scopeId &&
      active.productId === action.productId &&
      active.requestId === action.requestId
    ),
    switchMap(([action]) =>
      this.api.getById(action.productId).pipe(
        map(product => productLoadSucceeded({
          scopeId: action.scopeId,
          requestId: action.requestId,
          product
        })),
        catchError(() => of(productLoadFailed({
          scopeId: action.scopeId,
          requestId: action.requestId,
          productId: action.productId,
          message: 'Không tải được sản phẩm.'
        })))
      )
    )
  )
);
~~~

Mục đích của `concatLatestFrom`: đọc state do reducer đã chấp nhận để kiểm tra action mới **thực sự là request hiện hành**. Nếu một action invalid chạy qua `switchMap` rồi mới bị loại ở trong inner, nó **vẫn có thể hủy GET đúng đang chạy**. Guard phải chạy **trước** flattening.

Đây là **fragment bên trong `@Injectable() ProductsEffects`**; cần inject `Actions`, `Store`, `ProductApi` và import `concatLatestFrom` từ `@ngrx/operators`. Action reducer và selector `selectActiveProductRequest` là một phần feature state chưa được mô tả toàn bộ ở fragment này. Production cần kiểm tra thêm tenant auth, response product.id, revision và tombstones.

### 16.4. Một active detail pane khác với nhiều panes

Global `switchMap` trong Effect phù hợp nếu ứng dụng chỉ có **một active product details view**. Nếu dashboard có hai panes A/B, user mở P41 ở A rồi P42 ở B, global `switchMap` sẽ hủy A sai yêu cầu. Khi đó:

- View request state phải key theo `paneId`.
- Cancel/reload policy áp dụng theo từng pane.
- Result action mang `paneId,requestId,scopeId,productId`.
- Reducer chỉ áp dụng result cho đúng pane/request; shared entity cache vẫn merge theo revision.

Không thay global `switchMap` bằng global `mergeMap` rồi bỏ request ID; cùng một pane vẫn có thể nhận result cũ sau result mới.

### 16.5. Cần reducer guard ngay cả khi Effect đã cancel

Unsubscribe GET cũ ngăn observer của **Effect pipeline ấy** nhận kết quả. Nhưng một producer khác (push, polling, cache hydration), hoặc một action result đến muộn từ nguồn khác vẫn có thể dispatch. NgRx reducer cần kiểm:

~~~text
result.scopeId == activeScopeId
result.requestId == currentDetailRequestId
result.product.id == currentDetailProductId
result.product.revision >= currentEntityRevision
và không bị tombstone/authorization chặn
~~~

Điều kiện revision bằng nhau phải có contract riêng: nếu payload khác ở cùng revision, đó có thể là protocol conflict, **không** được giải quyết bằng “đến sau thắng”.

## 17. Double subscription và `shareReplay`: một anti-pattern khác cần tách riêng

Nested subscribe không phải cách duy nhất tạo duplicate HTTP. Một cold Observable được subscribe hai lần cũng có thể gửi hai request:

~~~ts
const product$ = this.api.getById('P42');

product$.subscribe(product => this.audit(product));
product$.subscribe(product => this.render(product));
// Thường là hai HTTP GET riêng.
~~~

Điều này xuất hiện khi một component dùng `AsyncPipe` trong nhiều nơi, đồng thời một service khác manual subscribe vào cùng pipeline.

### 17.1. Khi thật sự cần chia sẻ một execution

~~~ts
import { shareReplay } from 'rxjs';

const sharedProduct$ = this.api.getById('P42').pipe(
  shareReplay({
    bufferSize: 1,
    refCount: true
  })
);
~~~

Nhiều subscribers **cùng lúc** có thể chia sẻ một upstream subscription và nhận latest emitted value. Nhưng:

- `shareReplay` **không** thay `switchMap` khi selected ID đổi.
- `shareReplay` **không** tự quyết định cache invalidation, auth scope hay freshness.
- Một HTTP hoàn tất có thể để replayed value trong Observable instance; config/owner lifetime phải phù hợp.
- Nếu app đã dùng NgRx EntityState làm canonical cache, không cần tạo một `shareReplay` cache riêng cho mọi selector mà không có lý do.

### 17.2. Multicasting không phải cancellation policy

~~~ts
routeId$.pipe(
  mergeMap(id => api.getById(id)),
  shareReplay({ bufferSize: 1, refCount: true })
);
~~~

Đoạn trên có thể giảm duplicate subscriptions vào **cùng pipeline** nhưng `mergeMap` vẫn cho GET của ID cũ và mới chạy song song. Khi result cũ đến sau, subscriber vẫn có thể thấy stale product. Muốn *latest route wins*, cần `switchMap`.

### 17.3. Đừng tạo Observable share mới trong mỗi lần getter được gọi

~~~ts
// Anti-pattern: mỗi lần gọi getter tạo một shared pipeline khác.
get data$() {
  return this.api.getById('P42').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
~~~

Nếu component/template gọi getter nhiều lần, các `shareReplay` instances đó **không chia sẻ với nhau**. Hãy tạo stable field/facade cache với owner và invalidation rõ, hoặc tận dụng Store selectors thay vì dùng getter tạo observable nóng không quản lý.

## 18. Dấu hiệu đang mất quyền điều phối

### 18.1. Tìm dấu hiệu trong code review

Những chuỗi sau đáng kiểm tra:

~~~text
.subscribe(value => api.call(value).subscribe(...))
.subscribe(() => another$.subscribe(...))
effect(() => api.call(signal()).subscribe(...))
actions$.pipe(tap(a => api.call(a).subscribe(...)))
forEach(id => http.get(id).subscribe(...))
source$.subscribe(v => setTimeout(...))
~~~

Không phải mọi callback đều sai; vấn đề là callback **bắt đầu công việc async mà owner hiện hành không còn quyền điều phối**. Một callback chỉ gọi hàm đồng bộ, thuần hoặc imperative side effect có lifetime rõ có thể hoàn toàn hợp lệ.

### 18.2. Bốn câu hỏi về mỗi inner work

1. **Ai có thể hủy nó?** Chuyển route, component destroy, logout, người dùng bấm Cancel?
2. **Lỗi đi đâu?** Hiển thị error cho đúng request hay làm chết cả workflow?
3. **Kết quả nào thắng?** Latest, FIFO, tất cả, hay drop-while-busy?
4. **Có tác động server không thể hủy không?** GET, POST, payment, upload, WebSocket, background job?

Nếu không trả lời được bằng code và tests, kiến trúc đang có nguy cơ nested-subscription-like dù không còn chữ `subscribe` lồng nhau.

### 18.3. Trace matrix với một inner request

| Event xảy ra khi GET(P42) pending | Chính sách latest-route đúng | Nested subscribe không liên kết |
| --- | --- | --- |
| Route đổi P41 | Unsubscribe GET(P42), bắt đầu GET(P41) | Cả hai có thể chạy |
| P42 HTTP 503 | Error(P42); route tiếp tục sống | Inner error có thể unhandled |
| Component destroy | Unsubscribe outer+inner | Outer có thể dừng, inner còn |
| Route P42 phát lại không đổi | `distinctUntilChanged` bỏ request trùng nếu policy vậy | Thường GET mới vô điều kiện |
| User logout/chuyển tenant | Ngừng/đối soát scope cũ và xóa cache nhạy cảm | Callback cũ có thể chạm Store mới |
| P42 phản hồi sau P41 | Không render P42 | Có thể ghi đè P41 |
| HTTP client hủy nhưng server vẫn xử lý | Không nhận result cũ; không kết luận rollback | Có thể nhận hoặc không, tùy subscription |

### 18.4. Trạng thái UI phải gắn với request hiện hành

Một shared `loading:boolean` không có request identity là nguồn race:

~~~text
Request A start: loading=true
Request B start: loading=true
Request A finally: loading=false  ← B vẫn đang chạy!
Request B finish: loading=false
~~~

Giải pháp thường là:

- ViewModel union của latest request như mục 6.
- Request ID và reducer/view owner guard.
- Per-key pending flags nếu nhiều công việc độc lập.
- Count active tasks nếu UI cần loading toàn cục cho nhiều requests song song, tăng/giảm nhất quán theo ID và teardown.

Không cố sửa bằng `setTimeout` trì hoãn `loading=false`; chỉ làm race khó thấy hơn.

## 19. Chọn ownership theo cấp ứng dụng

### 19.1. Component-owned work

Ví dụ search input hoặc route details chỉ tồn tại khi component còn mount:

~~~text
Owner = component/view
Input = route param / form control
Policy = latest-wins
Output = ViewModel Observable/Signal
Teardown = AsyncPipe, toSignal hoặc takeUntilDestroyed cuối chain
~~~

Nếu component destroy, pending GET không cần tiếp tục phục vụ UI.

### 19.2. Feature-owned work

NgRx Effects có thể chạy ngoài component. Một action có thể còn trong pipeline khi user chuyển route. Feature phải quản lý:

~~~text
Owner = feature/root Effects service
Input = Actions + current scoped state
Policy = per requestId/pane/tenant
Output = typed result Actions
Teardown = effect lifecycle, scope cancel, reducer stale guard
~~~

Không giả định `fixture.destroy()` hoặc component destroy tự unsubscribe root Effect.

### 19.3. Backend-owned work

Payment, video render, deployment hoặc upload lâu sống có thể tiếp tục sau khi user rời tab:

~~~text
Owner = server operation/service
Input = operation ID + idempotency key + validated command
Policy = server-acknowledged, status query, cancel endpoint nếu có
Output = accepted/rejected/unconfirmed/completed
Client subscription = chỉ quan sát, có thể reconnect
~~~

Với trường hợp này, không dùng `switchMap` để giả định client unsubscribe là rollback business transaction. Cần một giao thức operation rõ ràng.

### 19.4. Không xóa sạch domain state mỗi khi HTTP lỗi

Nếu một GET refresh lỗi nhưng user đang xem cached Product rev9, UI có thể giữ cached data với `refreshing=false` và error/stale warning theo domain policy; không nhất thiết set product=null. Ngược lại, khi scope/permission đổi, cần bỏ dữ liệu nhạy cảm ngay. Error handling phải phân biệt **network error** với **auth revoke**.

### 19.5. Khi không dùng flattening operator?

Một Observable thuần đổi dữ liệu đồng bộ:

~~~ts
const names$ = products$.pipe(
  map(products => products.map(p => p.name))
);
~~~

Không cần `switchMap`. Nếu business rule là “liên tục kết hợp hai state streams”, dùng `combineLatest`. Nếu cần pure derived Signal, dùng `computed`. Flattening operators dành cho tình huống **outer value sinh một Observable work mới**.

## 20. Thiết kế kiểm thử: kiểm cái gì để chứng minh không còn nested subscribe?

Một snapshot DOM cuối đúng **chưa đủ** để chứng minh kiến trúc đã loại bỏ inner subscriptions sai lifecycle. Request P42 có thể vẫn tiếp tục nhưng tình cờ trả trước P41 trong test, nên bug race chưa được kích hoạt.

### 20.1. Ma trận theo ranh giới

| Mục tiêu | Loại test phù hợp | Assertion chính |
| --- | --- | --- |
| `switchMap` hủy inner cũ | RxJS TestScheduler marble | `expectSubscriptions(old$.subscriptions)` |
| `concatMap` xếp hàng | TestScheduler/Subject controlled | API B chỉ được subscribe sau khi A hoàn tất |
| `mergeMap` concurrency limit | Controlled Subjects + active counter | Max active ≤ giới hạn |
| `exhaustMap` bỏ click khi bận | Controlled Subject + spy | Click B không gọi API |
| Inner `catchError` giữ outer sống | Marble stream có lỗi rồi event mới | Có error result và success result sau đó |
| Component đổi route | TestBed + HttpTestingController | GET cũ `cancelled=true`, DOM thuộc ID mới |
| Destroy component | Component fixture/HTTP test | Pending GET canceled, không còn callback |
| Effect nhận action và trả action result | NgRx MockActions/Effect unit | Typed output action; recover sau lỗi |
| Reducer từ chối stale request | Pure reducer unit | `requestId/scopeId` guard |
| Backend write có idempotency | Backend integration/contract | Repeated operation ID không tạo duplicate commit |
| UI loading/error states | Angular component test | Không để request cũ tắt loading của request mới |

### 20.2. Mô hình một trace bất đồng bộ

Mỗi test cần nói rõ:

~~~text
Given: selected ID, active scope, pending requests, observed state.
When: outer event nào đến lúc nào, inner nào hoàn tất/lỗi.
Then: subscription nào còn active, result nào được emit, UI/Store state nào hợp lệ.
~~~

Đặc biệt có giá trị là **hai thứ tự completion đối nghịch**:

~~~text
Case A: GET(P42) hoàn tất trước khi route đổi P41.
Case B: route đổi P41 trước khi GET(P42) hoàn tất.
~~~

Một chương trình chỉ test Case A có thể che stale response bug của Case B.

### 20.3. Dùng cold/hot marbles đúng nghĩa

Trong RxJS TestScheduler:

- Outer route/actions stream thường mô phỏng bằng **hot Observable**.
- Mỗi HTTP request có thể mô phỏng bằng **cold Observable** khởi đầu khi được subscribe.
- `expectSubscriptions` kiểm trực tiếp thời điểm subscribe/unsubscribe.
- `expectObservable` kiểm emissions; không thay thế subscription assertion.

Chỉ kiểm cuối stream phát P41 mà không kiểm P42 đã unsubscribe vẫn có thể bỏ sót leak nếu một side effect khác còn lắng nghe GET P42.

## 21. RxJS TestScheduler: chứng minh hủy, phục hồi và admission

Các ví dụ ở mục này dùng Jasmine-style `expect`; Jest/Vitest có thể dùng matcher tương ứng. TestScheduler chạy bằng virtual time và không yêu cầu HTTP hay Angular TestBed khi đối tượng test chỉ là operator composition.

### 21.1. Marble test: `switchMap` hủy GET A khi B tới

~~~ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('switchMap unsubscribe request cũ đúng thời điểm', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    // A phát frame 1, B phát frame 5, outer complete frame 10.
    const ids$ = hot('-a---b----|', {
      a: 'P42',
      b: 'P41'
    });

    // A cần 7 frames để trả: bị hủy khi B tới.
    const getA$ = cold('-------x|', { x: 'P42 result' });
    // B cần 2 frames để trả.
    const getB$ = cold('--y|', { y: 'P41 result' });

    const output$ = ids$.pipe(
      switchMap(id => id === 'P42' ? getA$ : getB$)
    );

    expectObservable(output$).toBe('-------y--|', {
      y: 'P41 result'
    });

    expectSubscriptions(getA$.subscriptions).toBe('-^---!');
    expectSubscriptions(getB$.subscriptions).toBe('-----^--!');
  });
});
~~~

Đọc biểu đồ:

~~~text
frame 1:  subscribe GET(P42).
frame 5:  route P41 -> unsubscribe GET(P42), subscribe GET(P41).
frame 7:  GET(P41) phát y.
frame 8:  GET(P41) complete.
frame 10: outer complete; output complete.
~~~

**Điểm chứng minh:** GET P42 có teardown ở frame 5, trước khi scheduled result x ở frame 8. Đây là bằng chứng sâu hơn một assertion “UI cuối cùng hiện P41”.

### 21.2. Marble test: inner `catchError` giữ route stream sống

~~~ts
import {
  catchError,
  of,
  switchMap
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('lỗi A không chặn event B đến sau', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const ids$ = hot('-a---b------|', {
      a: 'P42',
      b: 'P41'
    });
    const failA$ = cold('--#', undefined, new Error('503'));
    const okB$ = cold('--x|', { x: 'P41 ready' });

    const output$ = ids$.pipe(
      switchMap(id =>
        (id === 'P42' ? failA$ : okB$).pipe(
          catchError(() => of('error:' + id))
        )
      )
    );

    expectObservable(output$).toBe('---e---s----|', {
      e: 'error:P42',
      s: 'P41 ready'
    });
  });
});
~~~

Nếu chuyển `catchError` **ra ngoài** `switchMap` để trả `of('fallback')`, output có thể complete ngay sau fallback của P42 và không bao giờ xử lý P41. Test này đặt lỗi A trước event B để kiểm **recoverability** một cách tường minh.

### 21.3. Test vị trí `takeUntil` trước và sau `switchMap`

~~~ts
import {
  Subject,
  switchMap,
  takeUntil
} from 'rxjs';

it('takeUntil ở cuối hủy inner, ở trước chỉ complete outer', () => {
  const start1$ = new Subject<string>();
  const destroy1$ = new Subject<void>();
  const inner1$ = new Subject<number>();
  const unsafe: number[] = [];

  const unsafeSub = start1$.pipe(
    takeUntil(destroy1$),
    switchMap(() => inner1$)
  ).subscribe(value => unsafe.push(value));

  start1$.next('P42');
  destroy1$.next();
  inner1$.next(10);
  expect(unsafe).toEqual([10]); // Inner vẫn sống.
  unsafeSub.unsubscribe();

  const start2$ = new Subject<string>();
  const destroy2$ = new Subject<void>();
  const inner2$ = new Subject<number>();
  const safe: number[] = [];

  const safeSub = start2$.pipe(
    switchMap(() => inner2$),
    takeUntil(destroy2$)
  ).subscribe(value => safe.push(value));

  start2$.next('P42');
  destroy2$.next();
  inner2$.next(10);
  expect(safe).toEqual([]); // Inner đã bị unsubscribe.
  safeSub.unsubscribe();
});
~~~

Ở đây `takeUntil` có semantics hủy tương tự tình huống dùng `takeUntilDestroyed`. Test tránh đồng hồ và HTTP, kiểm trực tiếp **subscriber còn active hay không**.

### 21.4. Test `exhaustMap` bỏ sự kiện khi bận

~~~ts
import {
  Subject,
  exhaustMap
} from 'rxjs';

it('exhaustMap bỏ submit thứ hai trong khi thứ nhất pending', () => {
  const submit$ = new Subject<string>();
  const firstResponse$ = new Subject<string>();
  const secondResponse$ = new Subject<string>();
  let apiCalls = 0;
  const responses: string[] = [];

  const sub = submit$.pipe(
    exhaustMap(() => {
      apiCalls += 1;
      return apiCalls === 1
        ? firstResponse$
        : secondResponse$;
    })
  ).subscribe(result => responses.push(result));

  submit$.next('op-1'); // API call 1.
  submit$.next('op-2'); // Bị bỏ, không gọi API.
  expect(apiCalls).toBe(1);

  firstResponse$.next('saved-1');
  firstResponse$.complete();
  submit$.next('op-3'); // API call 2.
  secondResponse$.next('saved-3');
  secondResponse$.complete();

  expect(apiCalls).toBe(2);
  expect(responses).toEqual(['saved-1', 'saved-3']);
  sub.unsubscribe();
});
~~~

Test này chứng minh **drop-while-busy**, không chỉ kiểm nút disabled. Nếu op-2 là một lệnh độc lập bắt buộc được xử lý, test expected ấy cho thấy `exhaustMap` không phù hợp.

### 21.5. Test `concatMap` không bắt đầu B trước A complete

~~~ts
import {
  Subject,
  concatMap
} from 'rxjs';

it('concatMap chờ A complete rồi mới subscribe B', () => {
  const commands$ = new Subject<string>();
  const a$ = new Subject<string>();
  const b$ = new Subject<string>();
  const started: string[] = [];
  const results: string[] = [];

  const sub = commands$.pipe(
    concatMap(command => {
      started.push(command);
      return command === 'A' ? a$ : b$;
    })
  ).subscribe(value => results.push(value));

  commands$.next('A');
  commands$.next('B');
  expect(started).toEqual(['A']);

  a$.next('A-done');
  expect(started).toEqual(['A']);
  a$.complete();
  expect(started).toEqual(['A', 'B']);

  b$.next('B-done');
  b$.complete();
  expect(results).toEqual(['A-done', 'B-done']);

  sub.unsubscribe();
});
~~~

Nếu A inner không complete thì B **chưa** được bắt đầu. Với unbounded command source và A chậm, queue có thể tăng, vì thế cần policy backpressure/bounded queues ở những domain phù hợp.

## 22. Angular integration: `HttpTestingController` chứng minh GET cũ bị cancel

Các marble tests kiểm operator composition. Để chứng minh **Angular component thật** sở hữu subscription và HttpClient teardown khi đổi route hoặc destroy, dùng TestBed + HttpTestingController.

### 22.1. Setup test với fake `ActivatedRoute.paramMap`

~~~ts
// product-details.component.spec.ts
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { provideHttpClient } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import {
  ActivatedRoute,
  convertToParamMap,
  ParamMap
} from '@angular/router';
import { BehaviorSubject } from 'rxjs';

let routeParams: BehaviorSubject<ParamMap>;
let httpMock: HttpTestingController;

beforeEach(async () => {
  routeParams = new BehaviorSubject<ParamMap>(
    convertToParamMap({ id: 'P42' })
  );

  await TestBed.configureTestingModule({
    imports: [ProductDetailsComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      {
        provide: ActivatedRoute,
        useValue: { paramMap: routeParams.asObservable() }
      }
    ]
  }).compileComponents();

  httpMock = TestBed.inject(HttpTestingController);
});

afterEach(() => {
  httpMock.verify({ ignoreCancelled: true });
  routeParams.complete();
});
~~~

`ProductDetailsComponent` dùng `AsyncPipe` và `switchMap` như mục 6. Test **không** cần Router điều hướng thật: dependency consumer chỉ dùng `ActivatedRoute.paramMap`, nên một current-state stream có thể điều khiển là đủ.

### 22.2. Đổi P42 → P41: request cũ canceled, UI đúng

~~~ts
it('hủy GET P42 khi route chuyển P41', async () => {
  const fixture = TestBed.createComponent(
    ProductDetailsComponent
  );
  fixture.detectChanges(); // AsyncPipe subscribe.

  const oldGet = httpMock.expectOne('/api/products/P42');
  expect(oldGet.request.method).toBe('GET');

  routeParams.next(convertToParamMap({ id: 'P41' }));
  fixture.detectChanges();

  const currentGet = httpMock.expectOne(
    '/api/products/P41'
  );
  expect(oldGet.cancelled).toBeTrue();

  currentGet.flush({
    id: 'P41',
    name: 'Sách Angular',
    revision: 4
  });
  await fixture.whenStable();
  fixture.detectChanges();

  expect(fixture.nativeElement.querySelector('h1')
    .textContent.trim()).toBe('Sách Angular');
  expect(fixture.nativeElement.textContent)
    .not.toContain('P42');
});
~~~

Assertion `oldGet.cancelled===true` kiểm trực tiếp HttpClient cancellation. Nếu code đổi về nested subscribe, request P42 sẽ **không** nằm dưới AsyncPipe/outer teardown và test này thất bại, ngay cả khi DOM tình cờ hiện P41 đúng ở thời điểm check.

### 22.3. HTTP 503 không giết route stream

~~~ts
it('P42 lỗi rồi đổi P41 vẫn tải được', async () => {
  const fixture = TestBed.createComponent(
    ProductDetailsComponent
  );
  fixture.detectChanges();

  httpMock.expectOne('/api/products/P42').flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );
  await fixture.whenStable();
  fixture.detectChanges();

  expect(
    fixture.nativeElement
      .querySelector('[role="alert"]')
      .textContent
  ).toContain('Không tải được');

  routeParams.next(convertToParamMap({ id: 'P41' }));
  fixture.detectChanges();

  httpMock.expectOne('/api/products/P41').flush({
    id: 'P41',
    name: 'Sách Angular',
    revision: 4
  });
  await fixture.whenStable();
  fixture.detectChanges();

  expect(fixture.nativeElement.querySelector('h1')
    .textContent.trim()).toBe('Sách Angular');
});
~~~

Test bắt lỗi **vị trí `catchError`**: nếu GET 503 làm chết whole `vm$`, đổi route sang P41 sẽ không gửi HTTP mới.

### 22.4. Destroy fixture hủy GET pending

~~~ts
it('destroy component dọn subscription HTTP đang chờ', () => {
  const fixture = TestBed.createComponent(
    ProductDetailsComponent
  );
  fixture.detectChanges();

  const request = httpMock.expectOne('/api/products/P42');
  expect(request.cancelled).toBeFalse();

  fixture.destroy();

  expect(request.cancelled).toBeTrue();
});
~~~

`AsyncPipe` sở hữu subscription của component template, nên destroy hủy chain `switchMap` và inner GET. Nếu thay bằng manual `subscribe()` không cleanup hoặc nested subscribe tách rời, test này giúp phát hiện leak.

### 22.5. Route phát trùng ID không gửi GET thứ hai

~~~ts
it('không reload khi cùng ID được phát lại', () => {
  const fixture = TestBed.createComponent(
    ProductDetailsComponent
  );
  fixture.detectChanges();
  const first = httpMock.expectOne('/api/products/P42');

  routeParams.next(convertToParamMap({ id: 'P42' }));
  fixture.detectChanges();

  httpMock.expectNone('/api/products/P42');
  first.flush({
    id: 'P42',
    name: 'Sách RxJS',
    revision: 7
  });
});
~~~

Policy này do `distinctUntilChanged()` trên ID. Nếu product details cần refresh khi route query param đổi nhưng ID giữ nguyên, phải thêm đúng query param vào context key hoặc một reload intent riêng; không bỏ test chỉ vì một navigation khác không reload.

### 22.6. Chuyển sang ID rỗng hủy GET và về idle

~~~ts
it('route mất ID hủy GET cũ và render idle', async () => {
  const fixture = TestBed.createComponent(
    ProductDetailsComponent
  );
  fixture.detectChanges();
  const old = httpMock.expectOne('/api/products/P42');

  routeParams.next(convertToParamMap({ id: '' }));
  fixture.detectChanges();

  expect(old.cancelled).toBeTrue();
  await fixture.whenStable();
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent)
    .toContain('Chưa chọn sản phẩm');
});
~~~

Trạng thái idle là **một emission mới**; không `filter` ID rỗng trước `switchMap` rồi giữ request và view P42 cũ chạy mãi.

### 22.7. Thứ tự cấp response và chờ stability

Khi dùng HttpTestingController:

~~~text
fixture.detectChanges() → tạo subscription HTTP.
httpMock.expectOne()   → xác nhận request.
httpMock.flush()       → cung cấp response cho request.
await fixture.whenStable() / fixture.detectChanges()
                     → đồng bộ ViewModel và template.
~~~

Không cần chờ một khoảng `setTimeout(100)`. Tránh `whenStable()` trước khi mock HTTP được cấp response nếu test environment đang theo dõi pending request ấy; test có thể treo vì chính nó chưa hoàn tất work.

### 22.8. HttpTestingController không kiểm backend rollback

Test `request.cancelled=true` chứng minh client unsubscribe. Với GET read-only, đây là bằng chứng hữu ích. Với POST, server có thể đã nhận và commit trước khi client unsubscribe; cần backend idempotency/status reconciliation tests. Không báo “transaction đã bị hủy thành công” chỉ từ Angular HttpTestingController.

## 23. NgRx Effect tests: lỗi, sự kiện rác và ranh giới Store

Khi code đã refactor sang `createEffect(() => actions$.pipe(... switchMap(...)))`, cần kiểm tra **Effect output** và subscription behavior; không chỉ kiểm tra reducer hoặc spy dispatch từ component.

### 23.1. Test Effect với `provideMockActions` + `MockStore`

Giả định feature đã định nghĩa class `ProductsEffects` với `load$` theo mục 16, selector `selectActiveProductRequest` và Actions tương ứng.

~~~ts
import { TestBed } from '@angular/core/testing';
import { provideMockActions } from '@ngrx/effects/testing';
import { MockStore, provideMockStore } from '@ngrx/store/testing';
import { Action } from '@ngrx/store';
import { Subject } from 'rxjs';

it('action invalid không hủy GET hợp lệ đang chạy', () => {
  const actions$ = new Subject<Action>();
  const get$ = new Subject<Product>();
  const fakeApi = {
    getById: jasmine.createSpy('getById')
      .and.returnValue(get$.asObservable())
  };

  TestBed.configureTestingModule({
    providers: [
      ProductsEffects,
      provideMockActions(() => actions$.asObservable()),
      provideMockStore({
        selectors: [{
          selector: selectActiveProductRequest,
          value: {
            scopeId: 'S1',
            productId: 'P42',
            requestId: 'R1'
          } as ActiveProductRequest
        }]
      }),
      { provide: ProductApi, useValue: fakeApi }
    ]
  });

  const effects = TestBed.inject(ProductsEffects);
  const emitted: Action[] = [];
  const subscription = effects.load$.subscribe(action => {
    emitted.push(action);
  });

  actions$.next(productLoadRequested({
    scopeId: 'S1',
    productId: 'P42',
    requestId: 'R1'
  }));

  // Reducer/selector không thừa nhận action rỗng này;
  // nó bị filter trước switchMap, nên không cancel R1.
  actions$.next(productLoadRequested({
    scopeId: 'S1',
    productId: '',
    requestId: 'invalid'
  }));

  expect(fakeApi.getById).toHaveBeenCalledTimes(1);

  get$.next({ id: 'P42', name: 'Sách RxJS', revision: 7 });
  get$.complete();

  expect(emitted).toEqual([
    productLoadSucceeded({
      scopeId: 'S1',
      requestId: 'R1',
      product: {
        id: 'P42',
        name: 'Sách RxJS',
        revision: 7
      }
    })
  ]);

  subscription.unsubscribe();
  actions$.complete();
});
~~~

Test này **không** chạy reducer thật; `MockStore` cung cấp selector output tượng trưng cho request đã được nhận. Nó chứng minh **Effect admission**: action invalid không khởi động request mới và không hủy request R1. Để chứng minh reducer thực sự giữ active request R1, cần pure reducer test hoặc feature integration riêng.

### 23.2. Error recovery: inner lỗi rồi request tiếp vẫn thành công

~~~ts
import { of, Subject, throwError } from 'rxjs';
import { Action } from '@ngrx/store';

it('Effect sống sau một lỗi HTTP được xử lý ở inner', () => {
  const actions$ = new Subject<Action>();
  let calls = 0;
  const fakeApi = {
    getById: (_id: string) => {
      calls += 1;
      return calls === 1
        ? throwError(() => new Error('HTTP 503'))
        : of({ id: 'P42', name: 'Sách RxJS', revision: 7 });
    }
  };

  TestBed.configureTestingModule({
    providers: [
      ProductsEffects,
      provideMockActions(() => actions$.asObservable()),
      provideMockStore({
        selectors: [{
          selector: selectActiveProductRequest,
          value: {
            scopeId: 'S1',
            productId: 'P42',
            requestId: 'R1'
          } as ActiveProductRequest
        }]
      }),
      { provide: ProductApi, useValue: fakeApi }
    ]
  });

  const effects = TestBed.inject(ProductsEffects);
  const emitted: Action[] = [];
  const sub = effects.load$.subscribe(a => emitted.push(a));
  const valid = productLoadRequested({
    scopeId: 'S1',
    productId: 'P42',
    requestId: 'R1'
  });

  actions$.next(valid);
  actions$.next(valid);

  expect(calls).toBe(2);
  expect(emitted[0]).toEqual(productLoadFailed({
    scopeId: 'S1',
    requestId: 'R1',
    productId: 'P42',
    message: 'Không tải được sản phẩm.'
  }));
  expect(emitted[1]).toEqual(productLoadSucceeded({
    scopeId: 'S1',
    requestId: 'R1',
    product: { id: 'P42', name: 'Sách RxJS', revision: 7 }
  }));

  sub.unsubscribe();
  actions$.complete();
});
~~~

**Giới hạn của test:** vì cùng requestId R1 được gửi hai lần, ví dụ chỉ kiểm việc stream còn sống sau lỗi. Trong production, một retry có thể cần **requestId mới** và reducer admission tương ứng; hãy cập nhật selector mock để phản ánh current request nếu test cần phân biệt hai intents độc lập.

### 23.3. Effect testing không thay real Store/HTTP integration

Test Effect trên có:

~~~text
Action input = fake Subject
Current state = MockStore selector
API response = fake Observable
Effect mapping/cancellation = real pipeline
Result action = captured Observable
~~~

Nó không chứng minh reducer đã set `selectActiveProductRequest` trước Effects, không chứng minh HttpClient URL/header, và không chứng minh stale result từ producer khác bị reducer từ chối. Một số ít integration tests với `provideStore`, `provideEffects`, `HttpTestingController` và scope switch cần bổ sung trong feature thật.

### 23.4. Chọn tầng test nào cho bug nào?

| Bug | Test tối thiểu hữu ích |
| --- | --- |
| Outer `catchError` làm stream chết | Marble / Effect test hai intents |
| `takeUntilDestroyed` trước `switchMap` để inner sống | Subject teardown test / component destroy+HTTP |
| GET P42 trả muộn và ghi đè P41 | TestScheduler subscription + Angular HTTP |
| Global `exhaustMap` bỏ lệnh khác ID | Effect test hai IDs và pending response |
| Entity rev7 ghi đè rev9 | Reducer version guard unit |
| Tenant T1 response nhập cache T2 | Pure reducer scope test + integration |
| POST timeout nhưng server đã commit | Backend operation reconciliation contract |
| Duplicate cold HTTP subscriptions | `HttpTestingController.match` hoặc request count |
| Effect action invalid hủy request đúng | Effect admission test trước `switchMap` |

Test result cuối “ready P41” chưa đủ nếu chủ đề đang kiểm **hủy**. Khi đó phải đo subscription/HTTP cancellation trực tiếp.

## 24. Anti-patterns và cách thay thế: bảng review nhanh

| Dấu hiệu | Nguy cơ | Thay thế/kiểm tra |
| --- | --- | --- |
| `outer.subscribe(v => inner.subscribe(...))` | Inner tách quyền hủy, lỗi, thứ tự | `switchMap/concatMap/mergeMap/exhaustMap` |
| Chỉ gắn `takeUntilDestroyed` ở outer subscribe | Inner tự tạo vẫn sống | Flatten, đặt teardown ở cuối chain |
| `takeUntilDestroyed` trước `switchMap` | Outer complete có thể còn inner active | Teardown sau flattening |
| `catchError` ngoài `switchMap` cho mỗi search | Một lỗi có thể kết thúc cả search stream | Inner catchError nếu retryable |
| Không có error handler của inner | HTTP error có thể unhandled | Flatten, typed error result |
| Outer complete được coi là đã cleanup mọi HTTP | Inner subscriptions có owner độc lập | Test unsubscribe/teardown |
| `switchMap` cho mọi POST | Client cancel nhưng server có thể commit | Domain-specific queue/idempotency |
| `mergeMap` cho mọi PUT cùng entity | Response/writes cạnh tranh | Serialize/version/conditional write |
| `concatMap` với WebSocket inner không complete | Queue giữ mãi những events sau | Dùng lifetime/coordinator phù hợp |
| `exhaustMap` toàn app cho mọi save | Drop commands của entity khác | Per-key policy hoặc mergeMap phù hợp |
| `concatMap` queue không giới hạn | Memory/backpressure khi server chậm | Bounded queue/admission policy |
| `mergeMap` fan-out không concurrency cap | Quá nhiều HTTP requests | `mergeMap(project, N)` |
| `map(id => http.get(id))` mà không flatten | Observable của Observables | Higher-order flatten |
| `combineLatest` bị thay bằng nested subscribe | Mỗi emission tạo thêm subscription | combineLatest + flatten |
| `withLatestFrom` khi tenant đổi phải cancel ngay | Tenant đổi không trigger output | combineLatest/scope cancellation |
| Lọc route ID rỗng trước `switchMap` | Không hủy request cũ, giữ stale UI | Emit idle/cancel từ chính switchMap |
| `debounceTime` ngoài `switchMap` mà cần cancel tức thời | Old GET còn active trong debounce | switchMap raw query → timer → GET |
| `of(query).pipe(debounceTime(...))` để delay single value | Source complete đồng bộ có thể flush ngay | `timer(ms).pipe(switchMap(...))` |
| Loading shared boolean + per-request `finalize(false)` | Old request tắt spinner của new request | Request-scoped ViewModel/counter |
| `finalize(() => saved=true)` | Canceled/error bị coi success | Success/error/unconfirmed riêng |
| `effect(() => api.get(...).subscribe())` không cleanup | Mỗi rerun tạo HTTP độc lập | `onCleanup` hoặc RxJS interop |
| Writable Signal làm bus cho từng command | Writes có thể coalesce | Subject/NgRx actions/command queue |
| `toObservable` bị coi phát mọi write sync | Có thể chỉ emit latest after stabilization | Test Signal scheduler; dùng event stream |
| NgRx Effect `tap(... subscribe(...))` | Result/lifecycle ngoài Effect | Effect trả Observable<Action> |
| NgRx Effect invalid action đi vào `switchMap` | Hủy request hợp lệ | Filter admission trước flatten |
| Một `switchMap` toàn cục cho hai detail panes | Pane B hủy GET pane A | Scope concurrency theo pane ID |
| `Subscription.add` được coi như thay operator | Chỉ nối teardown, không có ordering policy | Operator theo domain + tests |
| `shareReplay` được coi là fix stale response | Chỉ sharing, không cancellation policy | switchMap + cache versioning |
| `shareReplay` trong getter tạo mới mỗi lần | Không thực sự chia sẻ | Stable field/Store cache |
| Hai `subscribe` cùng cold HTTP | Gửi hai requests | Một owner; share có chủ đích |
| Không validate response id/scope/revision | Data cũ/nhầm tenant vào Store | Runtime validation + reducer guards |
| Chỉ assert UI cuối đúng | Không phát hiện inner leak | TestScheduler/HTTP cancellation |
| Test chờ `setTimeout(100)` | Flaky theo CI/runner | Controlled Subjects/HTTP/Angular stabilization |
| Dùng `catchError(() => EMPTY)` cho mọi error | UI im lặng, mất thao tác | Typed error result và policy |
| HTTP timeout tự đánh dấu write thất bại chắc chắn | Server có thể commit | Unconfirmed + operation lookup |

### 24.1. Mẫu review ngắn cho một đoạn code khó đọc

Khi thấy:

~~~ts
outer$.subscribe(value =>
  api.work(value).subscribe(result =>
    another$.subscribe(other =>
      updateState(result, other)
    )
  )
);
~~~

Đừng vội đổi toàn bộ thành `switchMap` theo máy móc. Hỏi lần lượt:

1. `another$` là một stream **state current value**, hay một công việc mới phải đợi?
2. `work(value)` có thể hủy an toàn không (GET hay POST)?
3. Khi outer phát value mới, work cũ phải **hủy, xếp hàng, chạy song song hay bị bỏ**?
4. Khi `another$` thay đổi, có cần cập nhật lại kết quả đang có không?
5. Lỗi nào được chuyển thành ViewModel, lỗi nào cần abort/đối soát?
6. Ai quản lý component/feature/server lifetime?

Từ câu trả lời mới chọn composition:

~~~text
Latest ID + HTTP GET:
  outer$.pipe(switchMap(id => api.get(id)))

Command phải xử lý tuần tự:
  commands$.pipe(concatMap(cmd => api.save(cmd)))

Các work độc lập:
  items$.pipe(mergeMap(item => api.load(item), maxConcurrency))

Double-submit bỏ lần bấm khi đang xử lý:
  clicks$.pipe(exhaustMap(() => api.submit()))

Context thay đổi và phải load lại:
  combineLatest([routeId$, tenantId$]).pipe(switchMap(...))
~~~

### 24.2. Dấu hiệu không phải nested subscribe nhưng vẫn sai ownership

Một pipeline có thể không có nested subscribe mà vẫn có leak:

~~~ts
source$.pipe(
  mergeMap(id => interval(1000)) // Inner không complete.
);
~~~

Nếu outer phát nhiều ID, `mergeMap` có thể giữ nhiều intervals dài hạn. Cần policy và teardown rõ. Ngược lại, một subscribe bên trong effect có `onCleanup` đúng có thể an toàn về lifetime, dù đôi khi ít idiomatic hơn RxJS composition. **Đánh giá behavior, không chỉ tìm regex.**

### 24.3. Tránh refactor thay đổi semantics

Nếu code cũ **cố tình gửi tất cả đơn hàng**, thay thành `switchMap` sẽ thay đổi nghiệp vụ từ “tất cả” thành “chỉ lệnh cuối”. Nếu code cũ **chỉ cần kết quả search mới nhất**, thay thành `concatMap` có thể khiến UI chờ một hàng dài kết quả không còn liên quan.

Trước khi merge refactor, ghi acceptance tests về:

- Số requests phải bắt đầu.
- Thứ tự nhận/subscribe.
- Request nào được phép cancel.
- Error có ngăn request sau không.
- Component/scope destroy hủy work nào.
- Những thao tác server đã bắt đầu cần đối soát ra sao.

## 25. Bài tập thực hành

Mỗi bài **độc lập**, không mang subscription, route ID hay HTTP response từ bài trước sang bài sau. Nếu không ghi khác, các HTTP GET là read-only cold Observables, không có caching tự động; HTTP POST có thể đã được backend xử lý dù client unsubscribe. Các giả định thời gian và dữ liệu được cho ngay trong từng bài.

### 25.1. Bài A — Route nhanh và stale response

Component dùng:

~~~ts
routeId$.subscribe(id => {
  api.getById(id).subscribe(product => {
    screen.set(product);
  });
});
~~~

Timeline:

~~~text
t=0ms:  route P42, GET(P42) bắt đầu.
t=50ms: route P41, GET(P41) bắt đầu.
t=90ms: GET(P41) trả P41/rev4.
t=300ms: GET(P42) trả P42/rev7.
~~~

**Yêu cầu:** UI cuối cùng sẽ hiện gì trong code hiện tại? Operator nào sửa đúng yêu cầu “route mới nhất thắng”? Inner nào phải bị unsubscribe lúc t=50? Vì sao chỉ thêm `takeUntilDestroyed` ở outer chưa đủ?

### 25.2. Bài B — Lỗi 503 rồi chọn route khác

Một route stream phát P42 ở t0, P41 ở t200. GET P42 trả 503 tại t50; GET P41 sẽ thành công nếu được bắt đầu. Xét hai thiết kế:

~~~ts
// Thiết kế 1
routeId$.pipe(
  switchMap(id => api.getById(id)),
  catchError(() => of(null))
);

// Thiết kế 2
routeId$.pipe(
  switchMap(id => api.getById(id).pipe(
    catchError(() => of(null))
  ))
);
~~~

**Yêu cầu:** thiết kế nào có khả năng tạo GET(P41) ở t200? Vì sao? Nếu mục tiêu chỉ là hiện lỗi cho đúng ID và cho route mới tiếp tục, bạn sửa output ViewModel thế nào?

### 25.3. Bài C — Outer đã dừng, inner vẫn sống

~~~ts
const destroy$ = new Subject<void>();
const source$ = new Subject<string>();
const inner$ = new Subject<number>();

source$.pipe(
  takeUntil(destroy$),
  switchMap(() => inner$)
).subscribe(value => logs.push(value));

source$.next('P42');
destroy$.next();
inner$.next(99);
~~~

**Yêu cầu:** `logs` có thể nhận 99 không? Đổi thứ tự operator thế nào để 99 không được nhận? Có cần gọi `inner$.complete()` để thay thế cancellation đúng không?

### 25.4. Bài D — Chọn operator theo domain

Chọn `switchMap`, `concatMap`, `mergeMap` hoặc `exhaustMap` cho từng tình huống độc lập:

1. Chỉ hiển thị kết quả autocomplete của query hiện hành.
2. Gửi ba lệnh chỉnh sửa tài liệu, phải theo thứ tự A → B → C, không lệnh nào bị bỏ.
3. Tải metadata cho 50 IDs độc lập, tối đa 4 request cùng lúc.
4. Form đăng ký không cho gửi duplicate khi POST thứ nhất pending.
5. Timer polling mỗi 10 giây, request cũ 15 giây mới xong; không muốn overlap và có cursor catch-up.
6. Hai tab chi tiết độc lập A và B cần load song song, nhưng mỗi tab chỉ giữ selection mới nhất của chính nó.

**Yêu cầu:** giải thích vì sao một operator toàn cục có thể không đủ cho case 6.

### 25.5. Bài E — Search debounce và hủy chưa tức thời

Pipeline:

~~~ts
rawQuery$.pipe(
  debounceTime(250),
  distinctUntilChanged(),
  switchMap(query => api.search(query))
);
~~~

Timeline:

~~~text
t=0ms:   user nhập "ang".
t=250ms: "ang" qua debounce → GET(ang) bắt đầu.
t=300ms: user tiếp tục gõ "angular".
t=400ms: GET(ang) trả.
t=550ms: "angular" qua debounce → GET(angular) bắt đầu.
t=650ms: GET(angular) trả.
~~~

**Yêu cầu:** GET(ang) có còn active từ t300 tới t400 không? Có thể render kết quả “ang” ở t400 dù ô nhập đã là “angular” không? Viết skeleton thay thế để hủy GET cũ ngay t300 nhưng vẫn chỉ gửi GET mới sau 250 ms.

### 25.6. Bài F — Save queue và timeout không xác định

Một user bấm “Save” ba lần tạo commands A, B, C. Backend yêu cầu thực thi theo thứ tự. A được gửi ở t0, response timeout ở t500 nhưng backend **có thể đã commit**; B và C đang xếp hàng.

**Yêu cầu:** nên dùng operator nào cho serialization? `catchError` nên đặt ở đâu nếu muốn stream còn sống? Có được tự báo “A thất bại chắc chắn, gửi B ngay” không? Cần fields/protocol nào để đối soát/không nhân đôi write? Nếu component bị destroy, queue in-memory có còn bền không?

### 25.7. Bài G — Double-click và `exhaustMap`

~~~text
t=0ms:  submit op1; POST mất 300ms.
t=10ms: submit op2.
t=300ms: op1 complete thành công.
t=400ms: submit op3.
~~~

**Yêu cầu:** với `exhaustMap`, có bao nhiêu POST được gửi và với IDs nào? Nếu business yêu cầu **cả ba** được gửi theo thứ tự, nên thay operator nào? Vì sao disabled button không đủ bảo vệ duplicate server writes?

### 25.8. Bài H — Signal effect và subscription rò rỉ

~~~ts
effect(() => {
  const id = selectedId();
  api.getById(id).subscribe(product => {
    current.set(product);
  });
});
~~~

`selectedId` đổi P42 → P41 khi GET P42 còn pending.

**Yêu cầu:** đây có phải nested-subscription-like dù không có outer `subscribe()`? Cần `onCleanup` thế nào? Viết một phương án dùng `toObservable(selectedId) → switchMap → toSignal`. Nếu Signal được set P41, P42, P43 liên tục trước khi ổn định, có chắc cả ba requests đều được gửi không?

### 25.9. Bài I — NgRx action rác hủy request hợp lệ

Effect dùng:

~~~ts
actions$.pipe(
  ofType(productLoadRequested),
  switchMap(action => {
    if (!action.productId) return EMPTY;
    return api.getById(action.productId);
  })
);
~~~

Timeline:

~~~text
t0:  LoadRequested(scope S1, P42, R1), GET P42 pending.
t10: LoadRequested(scope S1, productId="", requestId=bad).
t20: Nếu GET P42 vẫn được subscribe thì nó trả P42.
~~~

**Yêu cầu:** GET P42 có bị hủy ở t10 không? Vì sao `if (!productId) return EMPTY` nằm bên trong `switchMap` là quá muộn? Chỉ ra guard nên đặt trước flattening, và những fields reducer cũng phải xác minh.

### 25.10. Bài J — Thiết kế bộ kiểm thử cho refactor

Một feature cũ có:

~~~text
route ID -> nested GET -> UI
submit click -> nested POST -> toast
search text -> nested GET -> result list
NgRx Effects -> tap(...subscribe HTTP...)
~~~

Sau refactor, team chỉ có một test “màn hình cuối hiện đúng tên” và muốn tuyên bố đã loại toàn bộ race/leak.

**Yêu cầu:**

1. Nêu ít nhất **sáu** assertion/test cases về cancellation, error recovery, concurrency và teardown.
2. Chọn cấp test cho route GET, operator semantics, NgRx Effect và server write idempotency.
3. Đề xuất cách tái hiện bug response về đảo thứ tự mà **không dùng sleep**.
4. Phân biệt kết quả cần kiểm ở client với điều phải chứng minh bằng backend contract.
5. Giải thích vì sao `shareReplay` hoặc việc gom mọi request vào `mergeMap` không phải giải pháp tổng quát cho nested subscribe.

## 26. Lời giải và tự đối chiếu

### 26.1. Đáp án bài A — Latest route phải hủy GET cũ

Ở code nested subscribe ban đầu:

| Mốc | Active requests | Màn hình |
| --- | --- | --- |
| t0 route P42 | GET P42 | Chưa có kết quả |
| t50 route P41 | GET P42 và GET P41 | Chưa có kết quả |
| t90 GET P41 trả | GET P42 còn pending | P41/rev4 |
| t300 GET P42 trả | Không còn request | **P42/rev7 — sai route** |

Refactor:

~~~ts
const product$ = routeId$.pipe(
  distinctUntilChanged(),
  switchMap(id => api.getById(id))
);
~~~

`switchMap` unsubscribe GET P42 tại **t50**, trước khi result P42 ở t300. UI cuối giữ P41. Nếu chỉ thêm `takeUntilDestroyed` cho **outer** nested subscribe, GET P42 vẫn không bị cancel khi ID đổi; `takeUntilDestroyed` cũng chỉ liên quan component destroy, không phải tự động latest-route policy.

**Test phù hợp:** TestScheduler `expectSubscriptions(old$.subscriptions)` và HttpTestingController `oldGet.cancelled===true`.

### 26.2. Đáp án bài B — Inner catch để lỗi không giết route stream

**Thiết kế 1:** P42 lỗi t50 làm lỗi propagate ra output `switchMap`; outer `catchError` thay **whole stream** bằng `of(null)` rồi complete. P41 đến t200 **không được xử lý**.

**Thiết kế 2:** Error P42 được catch trong GET inner và biến thành `null`; outer `routeId$` tiếp tục chờ P41, đến t200 tạo GET(P41). Vì UI cần thông tin lỗi theo ID, một union tốt hơn `null`:

~~~ts
const vm$ = routeId$.pipe(
  switchMap(id =>
    api.getById(id).pipe(
      map((product): ProductDetailsVm => ({
        kind: 'ready',
        product
      })),
      catchError(() => of<ProductDetailsVm>({
        kind: 'error',
        productId: id,
        message: 'GET thất bại.'
      })),
      startWith({
        kind: 'loading',
        productId: id
      } as ProductDetailsVm)
    )
  )
);
~~~

Nếu auth bị thu hồi (401/403 theo API contract), có thể cần hủy phiên và xóa dữ liệu nhạy cảm theo một workflow khác, không gộp bừa với HTTP 503 retryable.

### 26.3. Đáp án bài C — Upstream takeUntil không đủ

`logs` **có thể nhận 99** vì:

1. `source$.next('P42')` làm `switchMap` subscribe `inner$`.
2. `destroy$.next()` làm `takeUntil(destroy$)` upstream **complete** outer source.
3. `switchMap` vẫn đợi inner hiện hành kết thúc nếu không có direct unsubscribe downstream.
4. `inner$.next(99)` vẫn có thể phát vào subscriber.

Sửa:

~~~ts
source$.pipe(
  switchMap(() => inner$),
  takeUntil(destroy$)
).subscribe(value => logs.push(value));
~~~

Sau khi `destroy$` emit, toàn bộ chain bao gồm inner bị unsubscribe; 99 không xuất hiện. Không nên yêu cầu `inner$.complete()` để “chữa” cancellation khi component destroy — một WebSocket/interval có thể không bao giờ complete. Dùng teardown đúng owner.

### 26.4. Đáp án bài D — Quyết định operator theo business

| Case | Operator/chính sách | Lý do |
| --- | --- | --- |
| 1. Autocomplete latest query | `switchMap` | Query mới hủy request cũ |
| 2. Ba lệnh sửa tài liệu theo thứ tự | `concatMap` | Mọi command được xử lý FIFO |
| 3. 50 GET độc lập, tối đa 4 đồng thời | `mergeMap(project, 4)` | Chạy song song có giới hạn |
| 4. Form chống submit trùng | `exhaustMap` | Bỏ click khi request pending |
| 5. Poll timer có cursor catch-up, không overlap | `exhaustMap` | Tick trong lúc pending bị bỏ; lần sau catch-up |
| 6. Hai detail panes | **`switchMap` trong từng pane owner/key** | A và B không được hủy nhau |

Một `switchMap` toàn cục cho case 6 làm panel B hủy GET A, dù A vẫn cần kết quả. Một `mergeMap` toàn cục không quản latest selection **trong cùng pane**. Cần `paneId/requestId` trong state, per-pane coordinator có cleanup và reducer result guards.

### 26.5. Đáp án bài E — Debounce không cancel request cũ tức thì

Với pipeline gốc:

~~~text
t250: GET(ang) bắt đầu.
t300: raw query angular, chưa qua debounce.
t400: GET(ang) vẫn active và có thể emit kết quả "ang".
t550: angular qua debounce, switchMap mới cancel previous
      nếu request cũ còn pending, rồi GET(angular) bắt đầu.
t650: GET(angular) trả.
~~~

Vậy **có thể render kết quả “ang” ở t400** dù input đã là “angular”. Nếu UX yêu cầu không hiển thị một result của query khác raw input hiện hành, đặt `switchMap` **trên raw query** trước một `timer` delay:

~~~ts
const search$ = rawQuery$.pipe(
  map(value => value.trim()),
  distinctUntilChanged(),
  switchMap(query => {
    if (!query) return of<SearchVm>({ kind: 'idle' });

    return timer(250).pipe(
      switchMap(() =>
        api.search(query).pipe(
          map((items): SearchVm => ({
            kind: 'ready',
            query,
            items
          })),
          catchError(() => of<SearchVm>({
            kind: 'error',
            query,
            message: 'Không tìm được.'
          }))
        )
      )
    );
  })
);
~~~

Ngay t300, outer `switchMap` unsubscribe inner đang xử lý GET(ang) và bắt đầu timer cho angular; chỉ tới t550 mới gửi GET(angular). Không dùng `of(query).pipe(debounceTime(250))` để delay một giá trị đơn lẻ có source complete đồng bộ, vì completion có thể phát giá trị trước hạn.

### 26.6. Đáp án bài F — Serialize không giải quyết unknown write outcome

**Operator:** `concatMap` để request B chỉ bắt đầu khi inner của A kết thúc theo client Observable, rồi C sau B.

**Error handler:** nếu có thể phục hồi theo business, đặt `catchError` **trong** mỗi `api.save(command)`; đừng để một HTTP error làm chết whole commands stream. Nhưng trong tình huống A timeout **không rõ đã commit**, “A chắc thất bại, cứ gửi B” là kết luận không được phép.

Cần:

- `operationId`/Idempotency-Key được backend chấp nhận.
- Expected revision/conditional write nếu thứ tự data quan trọng.
- Trạng thái `requested/accepted/rejected/unconfirmed`.
- Endpoint tra cứu operation/result hoặc server replay/event có correlation.
- Policy **pause/reconcile/rebase** queue khi A unconfirmed hoặc 409 conflict, thay vì tự cho tất cả lệnh tiếp tục.

Một `concatMap` nằm trong component chỉ giữ queue **trong bộ nhớ client**. Khi component destroy/browser đóng, queued commands có thể bị hủy hoặc mất. Nếu cần durable writes, phải dùng owner/service/backend queue phù hợp.

### 26.7. Đáp án bài G — Hai POST với exhaustMap

Với `exhaustMap`:

| Mốc | Action |
| --- | --- |
| t0 op1 | Bắt đầu POST op1 |
| t10 op2 | **Bị bỏ**, không gửi |
| t300 op1 complete | Cho phép submit mới |
| t400 op3 | Bắt đầu POST op3 |

Tổng số POST: **2**, lần lượt **op1 và op3**. Nếu domain yêu cầu cả op1, op2, op3 đều được gửi đúng thứ tự, dùng `concatMap` và policy admission/queue phù hợp.

Disabled button chỉ là UI affordance: một lệnh vẫn có thể phát từ keyboard handler, code, tab khác, retry hoặc network. Cần idempotency ở server nếu duplicate write có hậu quả đáng kể.

### 26.8. Đáp án bài H — Signal effect vẫn có subscription ownership

**Có**, đây là nested-subscription-like: Angular effect được rerun khi `selectedId` đổi nhưng `api.getById(id).subscribe(...)` cũ không được nối teardown vào rerun.

Một cách sửa bắt buộc cleanup:

~~~ts
effect(onCleanup => {
  const id = selectedId();
  const sub = api.getById(id).subscribe({
    next: product => current.set(product)
  });
  onCleanup(() => sub.unsubscribe());
});
~~~

Một cách declarative hơn:

~~~ts
const current = toSignal(
  toObservable(selectedId).pipe(
    switchMap(id =>
      api.getById(id).pipe(
        catchError(() => of(null))
      )
    )
  ),
  { initialValue: null as Product | null }
);
~~~

Trong code thực, `toObservable/toSignal` phải được tạo trong injection context hợp lệ, hoặc truyền injector theo public API; component sở hữu subscription interop. Nếu selectedId được set P41/P42/P43 liên tiếp trước khi Angular ổn định, **không thể khẳng định cả ba request đều bắt đầu**: Signals/toObservable có thể coalesce intermediate values. Nếu đó là ba commands độc lập, dùng event stream/queue thay Signal.

### 26.9. Đáp án bài I — Invalid action vẫn hủy khi nằm trong switchMap

Tại t10, action invalid đi vào `switchMap`. Operator unsubscribe GET P42 hiện hành **trước khi** gọi project callback cho action mới. Callback thấy `productId=''` và trả `EMPTY`, nhưng lúc đó GET P42 đã bị hủy. Vì vậy t20 không có result P42 qua pipeline này.

Đúng:

~~~ts
actions$.pipe(
  ofType(productLoadRequested),
  filter(action =>
    !!action.scopeId.trim() &&
    !!action.productId.trim() &&
    !!action.requestId.trim()
  ),
  // Có thể thêm concatLatestFrom với accepted current request.
  switchMap(action => api.getById(action.productId))
);
~~~

Nếu reducer có thể từ chối action dù field không rỗng (scope cũ, requestId không current), Effect cũng phải kiểm **admission theo state hiện hành trước switchMap**. Reducer cần guard result: `scopeId,productId,requestId` đúng view, authorization, revision/tombstone. Hủy GET không thay thế bảo vệ state trước action từ producer khác.

### 26.10. Đáp án bài J — Test phải chứng minh lifetime, không chỉ UI cuối

Một ma trận kiểm thử:

| Yêu cầu | Tool/cấp | Assertion |
| --- | --- | --- |
| Route mới hủy GET cũ | TestScheduler + HTTP TestBed | `expectSubscriptions(old$)` / `oldGet.cancelled=true` |
| GET P42 chậm trả sau P41 | Angular HTTP TestBed | DOM vẫn P41, P42 unsubscribed |
| HTTP 503 không làm chết route | TestScheduler hoặc HTTP TestBed | Error(P42), sau đó vẫn GET/Ready(P41) |
| Component destroy | TestBed fixture | Pending GET canceled, không callback muộn |
| `concatMap` tuần tự | Controlled Subjects | B chưa được subscribe khi A pending |
| `exhaustMap` chống click trùng | Controlled Subject + spy | op2 không gọi API khi op1 pending |
| `mergeMap` giới hạn | Controlled HTTP/Subject count | Concurrent requests tối đa N |
| Invalid NgRx action | MockActions + MockStore Effect | Không cancel request đang hợp lệ |
| Result từ tenant cũ | Reducer + feature integration | Scope cũ không ghi state hiện tại |
| POST retry/idempotency | Backend contract/integration | Cùng operationId không commit trùng |

**Tái hiện race không sleep:** dùng RxJS `TestScheduler` với marble frames hoặc `Subject`/`HttpTestingController` giữ GET A pending, khởi động B, rồi chủ động flush B trước A. Test subscription hủy và state cuối.

**Client có thể chứng minh:** subscription đã unsubscribe, HTTP TestRequest được marked canceled, action/result UI đúng, pending flags không bị request cũ sửa. **Backend phải chứng minh:** POST/idempotency/transaction status, authorization và behavior khi request đã tới server.

`shareReplay` chỉ cho phép chia sẻ một upstream Observable; nó **không** lựa chọn latest request hoặc thứ tự command. `mergeMap` giữ mọi inner hoạt động song song; nó có thể làm stale response và concurrent writes trầm trọng hơn. Cả hai không thay thế việc chọn **đúng flattening policy cho domain**.

## 27. Checklist review: quyền điều phối lỗi, hủy và thứ tự

### 27.1. Checklist về kiến trúc và ownership

| Câu hỏi review | Điều kiện đạt |
| --- | --- |
| **Có `subscribe` bên trong callback `subscribe` khác không?** | Nếu có, giải thích lifetime hoặc refactor flatten |
| **Có `effect(() => api(...).subscribe())` không?** | Dùng `onCleanup` đúng hoặc chuyển RxJS interop |
| **Ai sở hữu subscription cuối?** | Component/AsyncPipe/toSignal/feature service rõ |
| **Owner hủy work theo sự kiện nào?** | Route change, destroy, logout, cancel hoặc app lifetime |
| **Có inner không bao giờ complete?** | WebSocket/interval có stop/teardown riêng |
| **Có tạo hai subscriptions lên cold HTTP không?** | Không trùng request ngoài chủ đích |
| **Có `shareReplay` ở đúng lifetime không?** | Không lấy sharing làm cancellation/cache version policy |
| **Có tenant/request scope?** | Old scope không thể ghi vào state mới |
| **Component destroy có thật sự hủy GET không?** | Test `cancelled/subscription teardown` |
| **NgRx root Effect có đúng feature lifetime không?** | Không ngầm phụ thuộc component destroy |

### 27.2. Checklist về concurrency operator

| Câu hỏi review | Điều kiện đạt |
| --- | --- |
| **Latest-wins có dùng `switchMap` đúng scope không?** | Old GET bị cancel; không hủy pane độc lập |
| **FIFO command cần `concatMap`?** | Không bỏ lệnh, có queue/backpressure policy |
| **Parallel work dùng `mergeMap`?** | Entities độc lập và concurrency cap |
| **Drop-while-busy dùng `exhaustMap`?** | Bỏ event là chủ đích nghiệp vụ |
| **Operator global có làm mất per-key work không?** | Xác định scope theo pane/entity/form |
| **Inner có complete để concat/exhaust tiếp tục không?** | Có, hoặc có stop condition tường minh |
| **Search debounce hủy khi nào?** | Biết raw-query vs debounced-query cancellation |
| **Có nested map → Observable<Observable> không?** | Flatten đúng type/value |
| **Hai streams phụ thuộc nhau đúng trigger semantics?** | `combineLatest` vs `withLatestFrom` theo ý định |
| **Có quản request-count/cursor/queue limit không?** | Không nhân work vô hạn |

### 27.3. Checklist về lỗi, trạng thái và write safety

| Câu hỏi review | Điều kiện đạt |
| --- | --- |
| **Lỗi một GET có kết thúc route/search không?** | Chỉ khi domain cố ý |
| **`catchError` có đúng vị trí inner không?** | Workflow recoverable vẫn nghe outer |
| **Lỗi fatal có bị nuốt vào `EMPTY` không?** | Có error policy rõ |
| **`finalize` có bị xem nhầm là success không?** | Complete/error/cancel phân biệt |
| **Loading có gắn current request không?** | Old finalize không tắt new spinner |
| **Có dùng ViewModel union thay flags rời rạc khi phù hợp?** | Loading/ready/error/missing không mâu thuẫn |
| **HTTP 200 payload có được validate không?** | ID/tenant/revision đúng domain |
| **Unsubscribe POST có bị hiểu là rollback không?** | Không; unknown outcome được đối soát |
| **Write retry có idempotency không?** | Backend operation ID, expected revision/status lookup |
| **Command snapshot có immutable không?** | Không đọc mutable form state khi dequeue |
| **Auth revoke có xóa dữ liệu nhạy cảm không?** | Không coi như network 503 thông thường |

### 27.4. Checklist về kiểm thử

| Câu hỏi review | Điều kiện đạt |
| --- | --- |
| **Đã test A result về sau B result chưa?** | Không stale overwrite |
| **Đã assert old inner unsubscribe chưa?** | TestScheduler subscriptions hoặc HTTP canceled |
| **Đã test outer lỗi rồi event sau không?** | Inner error không làm chết workflow |
| **Đã test component destroy khi GET pending chưa?** | Teardown đúng |
| **Đã test `takeUntil` trước/sau flatten chưa?** | Không để inner sống sau destroy |
| **Đã test invalid NgRx action trước `switchMap` chưa?** | Không hủy request hợp lệ |
| **Đã test `concatMap` queue và `exhaustMap` drop chưa?** | Ordering/admission đúng |
| **Đã test concurrency max chưa?** | Không vượt N |
| **Đã test HTTP error/retry/cancel với client backend chưa?** | Controlled responses, no sleeps |
| **Đã test reducer scope/version guard chưa?** | Kênh khác không hồi sinh stale state |
| **Đã test backend idempotency cho writes chưa?** | Client cancel không bị nhầm rollback |
| **Đã cleanup mocks/subscriptions/fake timers chưa?** | Suite không rò state sang test khác |

### 27.5. Bản mô tả refactor cho pull request

~~~text
Problem:
  Nested subscriptions across route/search/HTTP caused races,
  detached error handling and leaked inner work.

Consumer semantics:
  Product route -> latest selected ID wins.
  Search query -> debounce then latest result wins;
                  cancel timing based on raw query policy.
  Save commands -> FIFO only if all writes must complete.
  Form submit -> drop duplicates while in flight.
  Independent downloads -> bounded parallelism.

Ownership:
  Template results use AsyncPipe / toSignal.
  Manual imperative integration uses takeUntilDestroyed
  AFTER flattening and appropriate cleanup.
  NgRx Effects return Observable<Action>.

Errors:
  Inner catchError keeps recoverable outer stream alive.
  Fatal/auth errors have explicit stop/reset policy.
  finalize is cleanup, not success.

Cancellation:
  switchMap unsubscribes stale GET.
  Client unsubscribe of POST is not server rollback.
  Scope/requestId/revision guards protect shared Store.

Testing:
  TestScheduler expectSubscriptions for old inner.
  HttpTestingController oldGet.cancelled true.
  Error A then new event B still succeeds.
  Destroy teardown, queue/exhaust/concurrency semantics.
  Backend operation/idempotency tests for writes.
~~~

### 27.6. Bốn câu hỏi để nhớ nhanh

1. **Outer phát lần mới thì inner cũ phải làm gì?** Hủy, xếp hàng, chạy song song hay bỏ event mới? Chọn đúng flattening operator.
2. **Một inner lỗi thì stream ngoài còn được sống không?** Đặt `catchError` ở boundary thể hiện đúng chính sách.
3. **Ai có quyền hủy work và lúc nào?** Kết nối teardown của **cả chuỗi**, không chỉ outer listener; kiểm tra component/feature/server owner.
4. **Client hủy request có đồng nghĩa nghiệp vụ bị hủy không?** Không với server-side writes chưa có acknowledgement; cần idempotency và đối soát.

**Kết luận:** Nested subscribe là dấu hiệu cho thấy code thường đã tách **quyền điều phối thứ tự, lỗi và hủy** ra khỏi một subscription owner có thể kiểm soát. Một lời gọi `outer.subscribe(() => inner.subscribe(...))` có thể khiến GET cũ ghi đè GET mới, HTTP error thoát khỏi outer `catchError`, và inner tiếp tục chạy sau khi outer/component đã dừng. Cách sửa **không phải** máy móc thay mọi nested subscribe bằng `switchMap`: phải quyết định semantics nghiệp vụ. `switchMap` phục vụ latest-wins, `concatMap` cho FIFO, `mergeMap` cho work độc lập có concurrency cap, `exhaustMap` cho drop-while-busy. Đặt `catchError` trong inner để lỗi recoverable không làm chết toàn workflow; đặt lifecycle teardown sau flattening để thật sự hủy inner; phân biệt `finalize` với success và client unsubscribe với server rollback. Trong Angular, `AsyncPipe`/`toSignal`/`takeUntilDestroyed` giúp xác định owner; trong NgRx, Effects phải trả Observable<Action> và kiểm admission trước khi một action mới có thể hủy request cũ. Cuối cùng, **kiểm thử subscription cancellation, error recovery, request count, stale result và lifecycle** bằng marble tests/HttpTestingController mới chứng minh refactor đã xử lý tận gốc anti-pattern — không chỉ làm cho file code ít indent hơn.














