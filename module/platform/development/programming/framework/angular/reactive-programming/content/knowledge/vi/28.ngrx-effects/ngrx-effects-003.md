# Chọn switchMap, concatMap, mergeMap và exhaustMap theo ý nghĩa action

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ, tác vụ bất đồng bộ, kiểm soát đăng ký, hủy request cũ và kiểm thử các chuyển đổi trạng thái. Với **NgRx Effects**, một quyết định rất dễ ảnh hưởng tính đúng của nghiệp vụ là chọn toán tử nào để chuyển một action thành HTTP request hoặc tác vụ khác: `switchMap`, `concatMap`, `mergeMap` hay `exhaustMap`.

Đây **không chỉ là câu hỏi tối ưu hiệu năng**. Lựa chọn toán tử thể hiện chính sách nghiệp vụ:

- Khi tìm kiếm theo từ khóa mới, thường chỉ cần **kết quả mới nhất**: `switchMap`.
- Khi mỗi lần lưu bản nháp phải được thực hiện **theo thứ tự**, cần **xếp hàng**: `concatMap`.
- Khi tải dữ liệu cho nhiều sản phẩm **độc lập**, có thể **chạy song song**, giới hạn concurrency: `mergeMap`.
- Khi người dùng nhấn nút gửi lặp và ứng dụng chỉ muốn **một tác vụ đang chạy**, có thể **bỏ lần nhấn mới trong khi bận**: `exhaustMap`.

Chọn sai có thể làm mất command, ghi đè kết quả mới bằng response cũ, gửi request trùng hoặc khiến nút Lưu báo trạng thái không khớp tác vụ HTTP thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích luồng **actions$ → ofType → higher-order mapping → action kết quả** trong NgRx Effect.
2. So sánh chính xác bốn toán tử về **cancellation, queue, concurrency, bỏ qua sự kiện và thứ tự kết quả**.
3. Phân loại action theo **ý nghĩa nghiệp vụ** trước khi chọn toán tử, thay vì mặc định sử dụng `switchMap` cho mọi HTTP.
4. Viết Effects typed cho search latest-only, save tuần tự, tải song song có giới hạn và thao tác tránh nhấn trùng.
5. Đặt `catchError` **bên trong inner Observable** để lỗi một request không làm chết cả luồng action.
6. Phân biệt việc **unsubscribe ở client** với **server đã/không commit**, cũng như vai trò của ACK, idempotency và revision.
7. Nhận diện khác biệt giữa **action được dispatch**, **action thực sự được Effect nhận xử lý** và **action server xác nhận thành công**.
8. Kiểm thử chiến lược xử lý bằng **TestScheduler/marble**, **HttpTestingController** và các chuỗi action đến gần nhau.
9. Xác định đúng scope của concurrency: một Effect instance, từng key/entity hay toàn tính năng; tránh nghẽn hoặc bỏ sai command.

## 2. Bốn toán tử đều xử lý Observable lồng nhau

NgRx cung cấp `Actions` — luồng các action được dispatch. Một Effect thường lọc các action có liên quan bằng `ofType` rồi biến mỗi action thành một Observable bất đồng bộ (ví dụ `http.get(...)`). Sau đó phải quyết định **điều gì xảy ra nếu action mới đến khi tác vụ cũ chưa hoàn thành**.

```text
actions$:
   ── A ───── B ─────────── C ───────────────>
        │       │             │
        ▼       ▼             ▼
      HTTP A   HTTP B        HTTP C
          \       |           /
           \      |          /
            └── flattening ─┘
                    │
                    ▼
         Success/Failure actions
```

`switchMap`, `concatMap`, `mergeMap` và `exhaustMap` cùng nhận hàm **project** tạo inner Observable từ action, nhưng **khác chiến lược subscribe vào các inner Observable**.

Một hình thức chung:

```ts
// Fragment trong một class Effect đã inject actions$ và http:
// Actions → lọc sự kiện → inner HTTP → Success/Failure action.
this.actions$.pipe(
  ofType(searchRequested),
  switchMap(({ query, requestId }) =>
    this.http.get<readonly ProductDto[]>('/api/products', {
      params: { q: query }
    }).pipe(
      map(items => searchSucceeded({ query, requestId, items })),
      catchError(() => of(searchFailed({
        query, requestId, message: 'Không thể tải dữ liệu'
      })))
    )
  )
);
```

Đoạn này là **fragment**, dùng `searchRequested`/`searchSucceeded`/`searchFailed` và kiểu `ProductDto` cùng các imports `ofType`, `switchMap`, `map`, `catchError`, `of` được định nghĩa đầy đủ ở mục 7. Nó minh họa **outer action stream** và inner HTTP; code Effect dùng được trực tiếp trong `workflow.effects.ts` ở mục 7.2.

## 3. Bảng quyết định bốn toán tử

| Toán tử | Khi action B đến lúc A đang chạy | Thứ tự kết quả | Phù hợp với |
| --- | --- | --- | --- |
| `switchMap` | **Unsubscribe A**, theo B. | Chỉ inner hiện hành được theo dõi; không phải queue. | GET theo route/query mới, latest-only. |
| `concatMap` | **Xếp B vào hàng đợi**, đợi A hoàn thành. | Theo thứ tự nhận action, nếu từng inner hoàn thành. | Command bắt buộc xử lý đủ theo thứ tự, lưu từng bước. |
| `mergeMap` | **Subscribe B ngay** nếu còn slot concurrency. | Có thể **đảo thứ tự** theo thời gian response. | Tác vụ độc lập, prefetch, batch có giới hạn song song. |
| `exhaustMap` | **Bỏ B** trong khi A còn active. | Chỉ các tác vụ được nhận; không queue các action bị bỏ. | Chống nhấn Submit lặp, chỉ một thao tác đang chạy. |

Một câu hỏi nhanh có ích:

> **Nếu action B đến trước khi tác vụ A hoàn thành, A và B có còn cần được xử lý không?**

| Câu trả lời nghiệp vụ | Toán tử thường phù hợp |
| --- | --- |
| “A đã lỗi thời, chỉ quan tâm B.” | `switchMap` |
| “Cả A và B đều bắt buộc, theo đúng thứ tự.” | `concatMap` |
| “Cả A và B đều cần, nhưng độc lập.” | `mergeMap` |
| “A đang chạy; B chỉ là lần nhấn dư, có thể bỏ.” | `exhaustMap` |

**Chú ý:** Không có toán tử nào tự bảo đảm command đã được backend thực hiện đúng **một lần**. Chúng chỉ quy định **đăng ký, xếp hàng, bỏ qua và hủy subscription trong RxJS**. Bảo đảm phía server là một hợp đồng khác.

## 4. Hiểu bằng dòng thời gian

Giả sử action A đến ở thời điểm 1, action B ở thời điểm 3. Mỗi inner task cần **3 đơn vị thời gian** để phát kết quả và hoàn thành ở đơn vị tiếp theo.

### 4.1. `switchMap` — A lỗi thời

```text
Action:    ─A─B──────|
HTTP A:    ─────x        (bị unsubscribe trước khi phát x)
HTTP B:      ───B|
Output:    ──────B───|
```

Khi B đến, `switchMap` unsubscribe inner A rồi subscribe B. Kết quả A **không phát tiếp qua pipeline này**. Ví dụ phù hợp: tìm sản phẩm theo từ khóa “bà” rồi sửa thành “bàn”.

Không nên diễn giải “hủy A” thành **server chắc chắn không xử lý A**. Với GET, bỏ kết quả cũ thường không gây tác hại về dữ liệu; với POST thanh toán, điều đó là một giả định nguy hiểm.

### 4.2. `concatMap` — không bỏ A, không bỏ B

```text
Action:    ─A─B──────|
HTTP A:    ────A|
HTTP B:         ───B|
Output:    ────A───B─|
```

Ngay khi B đến, B **được xếp hàng**. Chỉ khi inner A complete thì inner B mới bắt đầu. Dùng khi các thao tác phải đi theo thứ tự trong cùng pipeline, ví dụ lưu các bước chỉnh sửa của một hồ sơ theo thứ tự.

Nếu inner A **không bao giờ complete** (WebSocket/polling vô hạn), B sẽ bị kẹt trong hàng đợi. Nếu action đến nhanh hơn tốc độ xử lý, queue có thể tăng trong bộ nhớ. `concatMap` không phải durable queue sống qua reload.

### 4.3. `mergeMap` — A và B song song

```text
Action:    ─A─B──────|
HTTP A:    ────A|
HTTP B:      ────B|
Output:    ────A─B───|
```

`mergeMap` subscribe A và B cùng lúc, nên **kết quả có thể đến theo bất kỳ thứ tự nào**. Nếu B nhanh hơn A, kết quả B có thể phát trước A. Phù hợp khi cập nhật/tải dữ liệu độc lập theo khóa; cần trả kết quả gắn ID để reducer biết entity nào được cập nhật.

Mặc định `mergeMap` có thể cho số lượng inner đang chạy lớn; hãy truyền tham số **concurrency** nếu batch lớn hoặc backend có giới hạn.

### 4.4. `exhaustMap` — bỏ B khi A đang chạy

```text
Action:    ─A─B──────|
HTTP A:    ────A|
HTTP B:      (không được subscribe)
Output:    ────A─────|
```

Trong lúc A chưa complete, `exhaustMap` **bỏ** B, không lưu B vào hàng đợi để chạy sau. Khi A đã complete, một action C đến **sau đó** mới được chấp nhận.

Đây là cơ chế chống thao tác trùng ở client **trong một Effect instance**. Nó không ngăn hai tab, hai thiết bị hay một request retry từ bên ngoài tạo command trùng trên server.

## 5. Chọn theo ý nghĩa action, không theo HTTP method đơn thuần

Một bảng quy tắc “GET dùng switchMap, POST dùng concatMap” quá đơn giản. Cần xem **mối quan hệ giữa hai action** và **điều gì được phép bỏ**.

| Action/luồng | Chính sách nên cân nhắc | Vì sao |
| --- | --- | --- |
| `SearchQueryChanged` | `switchMap` | Query cũ lỗi thời khi query mới được chấp nhận. |
| `RouteProductChanged` | `switchMap` | Chỉ hiển thị product đang chọn; GET trước không nên ghi đè. |
| `SaveDraftRequested` có mỗi lần đều phải lưu | `concatMap` | Giữ tất cả command theo thứ tự. |
| `UploadImageRequested` cho các file độc lập | `mergeMap(..., N)` | Tải song song có giới hạn; kết quả gắn file ID. |
| `PrefetchProductRequested` cho nhiều ID | `mergeMap(..., N)` | Độc lập và có thể hoàn tất đảo thứ tự. |
| `CheckoutRequested` do click lặp cùng đơn | `exhaustMap` hoặc UI guard | Bỏ click dư trong lúc đang xử lý. |
| `CheckoutRequested` cho **hai đơn khác nhau** | Không dùng một `exhaustMap` toàn cục mặc định | Không được bỏ đơn thứ hai chỉ vì đơn thứ nhất còn chạy. |
| `SaveTaskRequested` cần mọi edit nhưng entity khác nhau độc lập | `groupBy` theo ID + `concatMap` trong từng nhóm, hoặc queue theo entity | Tuần tự trong cùng key, vẫn song song giữa key khác. |
| Polling hoặc WebSocket vô hạn | Thiết kế teardown/owner riêng | `concatMap`/`exhaustMap` có thể giữ inner mãi, chặn event tiếp theo. |

Nếu một luồng action chứa cả `taskId=1` và `taskId=2`, một `concatMap` ở cấp toàn Effect sẽ **xếp hàng cả hai**, dù chúng độc lập. Một `exhaustMap` ở cùng cấp có thể **bỏ task 2** chỉ vì task 1 bận. Muốn concurrency theo **từng entity**, phải thiết kế policy theo key, chứ không chỉ thay tên toán tử.

## 6. Ranh giới ngữ nghĩa: “requested”, “accepted”, “succeeded”

Trong NgRx, action `CheckoutRequested` thể hiện **người dùng yêu cầu**; chưa chắc Effect đã nhận xử lý nếu có `exhaustMap`. Action `CheckoutStarted` hoặc `CheckoutAccepted` thể hiện **Effect đã nhận và bắt đầu task**. Chỉ `CheckoutSucceeded` sau ACK từ backend mới có thể dùng làm bằng chứng server xác nhận theo hợp đồng API.

```text
Click Submit → CheckoutRequested
                   │
             exhaustMap đang bận?
              ├─ Có  → bỏ click mới (không phát Started)
              └─ Không
                   │
                   ▼
             CheckoutStarted
                   │
                 HTTP POST
              ┌────┴─────┐
              ▼          ▼
           Success     Failure
              │          │
              ▼          ▼
      CheckoutSucceeded CheckoutFailed
```

Nếu reducer đặt `loading=true` ngay với **mọi** `CheckoutRequested`, một click **bị `exhaustMap` bỏ** vẫn có thể sửa UI loading/commandId như thể nó đã bắt đầu. Hãy mô hình hóa **đúng sự kiện** mà state cần đại diện, ví dụ cập nhật `saving` khi `CheckoutStarted` thực sự phát ra; hoặc ngăn dispatch lặp ở command boundary.

Tương tự, với `concatMap`, một `SaveRequested` mới có thể **đang xếp hàng**, chưa phải **HTTP đang chạy**. Nếu UI cần hiển thị “đang chờ” khác “đang lưu”, phải có state/pending queue count phù hợp chứ không gộp tất cả vào một boolean.

## 7. Hợp đồng API và action creators cho bốn tình huống

Ví dụ xuyên suốt giả định ứng dụng có những API sau:

```text
GET   /api/products?q=<query>          → ProductDto[]
GET   /api/products/:productId        → ProductDto
PATCH /api/drafts/:draftId            → { revision }
POST  /api/checkouts                  → { receiptId }

Các request PATCH/POST cần kiểm tra quyền ở backend.
Checkout có Idempotency-Key do backend hỗ trợ theo hợp đồng API.
```

Đây là **API giả định để dạy toán tử**, không phải một API Angular/NgRx cung cấp sẵn. Dữ liệu được chuyển thành plain action payload; không dispatch nguyên `HttpErrorResponse` hoặc `Subscription` vào Store.

### 7.1. Types và actions

```ts
// workflow.actions.ts
import { createAction, props } from '@ngrx/store';

export interface ProductDto {
  readonly id: string;
  readonly name: string;
  readonly priceVnd: number;
}

export interface DraftChanges {
  readonly title: string;
  readonly note: string;
}

// 1. Latest-only search.
export const searchRequested = createAction(
  '[Search Page] Search Requested',
  props<{ query: string; requestId: string }>()
);
export const searchSucceeded = createAction(
  '[Search API] Search Succeeded',
  props<{
    query: string;
    requestId: string;
    items: readonly ProductDto[];
  }>()
);
export const searchFailed = createAction(
  '[Search API] Search Failed',
  props<{ query: string; requestId: string; message: string }>()
);

// 2. Save queue: mọi request được nhận vào queue cần được thử.
export const saveDraftRequested = createAction(
  '[Draft Editor] Save Requested',
  props<{
    draftId: string;
    commandId: string;
    changes: DraftChanges;
  }>()
);
export const saveDraftSucceeded = createAction(
  '[Draft API] Save Succeeded',
  props<{
    draftId: string;
    commandId: string;
    revision: string;
  }>()
);
export const saveDraftFailed = createAction(
  '[Draft API] Save Failed',
  props<{
    draftId: string;
    commandId: string;
    message: string;
  }>()
);

// 3. Prefetch các product độc lập.
export const prefetchProductRequested = createAction(
  '[Products Page] Prefetch Requested',
  props<{ productId: string }>()
);
export const prefetchProductSucceeded = createAction(
  '[Products API] Prefetch Succeeded',
  props<{ productId: string; product: ProductDto }>()
);
export const prefetchProductFailed = createAction(
  '[Products API] Prefetch Failed',
  props<{ productId: string; message: string }>()
);

// 4. Chặn nhấn checkout trùng khi đang xử lý.
export const checkoutRequested = createAction(
  '[Cart Page] Checkout Requested',
  props<{ cartId: string; commandId: string }>()
);
export const checkoutStarted = createAction(
  '[Checkout API] Checkout Started',
  props<{ cartId: string; commandId: string }>()
);
export const checkoutSucceeded = createAction(
  '[Checkout API] Checkout Succeeded',
  props<{
    cartId: string;
    commandId: string;
    receiptId: string;
  }>()
);
export const checkoutFailed = createAction(
  '[Checkout API] Checkout Failed',
  props<{
    cartId: string;
    commandId: string;
    message: string;
  }>()
);
```

**Chính sách ID:** `requestId` định danh lượt search; `commandId` định danh một **ý định ghi**. Nếu retry cùng một checkout vì timeout không rõ kết quả, cần **tái sử dụng idempotency key của cùng logical operation** theo hợp đồng server, không tạo một operation mới mỗi lần nhấn Retry rồi hy vọng không nhân đôi đơn hàng.

### 7.2. Effects đầy đủ, bốn toán tử độc lập

```ts
// workflow.effects.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, concat, concatMap, exhaustMap,
  map, mergeMap, of, switchMap
} from 'rxjs';
import {
  ProductDto,
  checkoutFailed, checkoutRequested, checkoutStarted,
  checkoutSucceeded, prefetchProductFailed,
  prefetchProductRequested, prefetchProductSucceeded,
  saveDraftFailed, saveDraftRequested, saveDraftSucceeded,
  searchFailed, searchRequested, searchSucceeded
} from './workflow.actions';

interface SaveDraftReply {
  readonly revision: string;
}

interface CheckoutReply {
  readonly receiptId: string;
}

@Injectable()
export class WorkflowEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  // SWITCHMAP: GET mới khiến GET cũ không còn cần thiết.
  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(searchRequested),
    switchMap(({ query, requestId }) =>
      this.http.get<readonly ProductDto[]>('/api/products', {
        params: { q: query }
      }).pipe(
        map(items => searchSucceeded({ query, requestId, items })),
        catchError(() => of(searchFailed({
          query, requestId,
          message: 'Không thể tìm sản phẩm'
        })))
      )
    )
  ));

  // CONCATMAP: ghi tuần tự toàn bộ command được xếp hàng.
  readonly saveDraft$ = createEffect(() => this.actions$.pipe(
    ofType(saveDraftRequested),
    concatMap(({ draftId, commandId, changes }) =>
      this.http.patch<SaveDraftReply>(
        '/api/drafts/' + encodeURIComponent(draftId),
        changes
      ).pipe(
        map(reply => saveDraftSucceeded({
          draftId, commandId, revision: reply.revision
        })),
        catchError(() => of(saveDraftFailed({
          draftId, commandId,
          message: 'Không lưu được bản nháp'
        })))
      )
    )
  ));

  // MERGEMAP: tối đa 3 product được tải song song.
  readonly prefetch$ = createEffect(() => this.actions$.pipe(
    ofType(prefetchProductRequested),
    mergeMap(({ productId }) =>
      this.http.get<ProductDto>(
        '/api/products/' + encodeURIComponent(productId)
      ).pipe(
        map(product => prefetchProductSucceeded({
          productId, product
        })),
        catchError(() => of(prefetchProductFailed({
          productId,
          message: 'Không tải được chi tiết sản phẩm'
        })))
      ),
      3
    )
  ));

  // EXHAUSTMAP: bỏ click mới trong lúc checkout chưa xong.
  readonly checkout$ = createEffect(() => this.actions$.pipe(
    ofType(checkoutRequested),
    exhaustMap(({ cartId, commandId }) =>
      concat(
        // Chỉ phát Started sau khi request được exhaustMap nhận.
        of(checkoutStarted({ cartId, commandId })),
        this.http.post<CheckoutReply>(
          '/api/checkouts',
          { cartId },
          { headers: { 'Idempotency-Key': commandId } }
        ).pipe(
          map(reply => checkoutSucceeded({
            cartId, commandId, receiptId: reply.receiptId
          })),
          catchError(() => of(checkoutFailed({
            cartId, commandId,
            message: 'Không hoàn tất checkout'
          })))
        )
      )
    )
  ));
}
```

**Bốn luồng không chồng chức năng:** mỗi Effect lọc một nhóm action request khác nhau. `search$` xử lý latest-only; `saveDraft$` chạy hàng đợi; `prefetch$` giới hạn ba inner cùng lúc; `checkout$` chỉ nhận một tác vụ tại một thời điểm. `catchError` được đặt **trong từng inner**, chuyển lỗi thành action dữ liệu thuần và cho phép outer `actions$` tiếp tục hoạt động.

**Lưu ý mô hình:** Ở đoạn `saveDraft$`, tất cả draft ID **chia sẻ một hàng đợi toàn cục của Effect instance**. Nếu hai draft khác nhau có thể lưu độc lập, cấu trúc này an toàn về thứ tự nhưng có thể không cần thiết chờ nhau; xem mục về concurrency theo key. `checkout$` cũng chặn mọi checkout đang được xử lý bởi **cùng Effect instance**; policy này chỉ phù hợp khi nghiệp vụ thực sự có một checkout owner tại một thời điểm.

### 7.3. Đăng ký Effects và Store

Trong ứng dụng standalone, cấu hình điển hình:

```ts
// app.config.ts — cấu hình tối giản
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { WorkflowEffects } from './workflow.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideEffects(WorkflowEffects)
  ]
};
```

`provideStore()` ở đây tạo root Store tối giản cho ví dụ Effect; khi thực tế cần đọc trạng thái, phải **đăng ký reducer/feature** ở đúng key, ví dụ `provideStore({ search: searchReducer })`. Nếu ứng dụng có router, auth hoặc interceptor, thêm chúng ở cấu hình thích hợp; ví dụ không mặc định bỏ qua phân quyền backend.

## 8. `switchMap`: tìm kiếm latest-only và request lỗi thời

Một search box có thể phát nhiều query rất nhanh:

```text
Action                      Inner HTTP                 Kết quả dùng
search("ba", r1)            GET ?q=ba (đang chờ)       —
search("bàn", r2)           hủy subscription GET r1   —
                            GET ?q=bàn                 success r2
```

Khi `searchRequested` thứ hai đến, Effect dùng `switchMap` ngắt subscription GET cũ. Với `HttpClient`, việc ngắt một request chưa hoàn thành thường cho phép browser hủy truyền tải; nhưng **không thể từ đó suy ra server chưa hề nhận request**.

### 8.1. Reducer nên kiểm tra requestId khi nhiều nguồn có thể phát kết quả

Trong code có nhiều Effects hoặc cache, một success cũ vẫn có thể được dispatch từ **một nguồn khác**. Vì vậy có thể bảo vệ read model bằng request key/id:

```ts
// search.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  ProductDto, searchFailed,
  searchRequested, searchSucceeded
} from './workflow.actions';

export type SearchState =
  | { readonly status: 'idle' }
  | {
      readonly status: 'loading';
      readonly query: string;
      readonly requestId: string;
    }
  | {
      readonly status: 'success';
      readonly query: string;
      readonly requestId: string;
      readonly items: readonly ProductDto[];
    }
  | {
      readonly status: 'error';
      readonly query: string;
      readonly requestId: string;
      readonly message: string;
    };

export const initialSearchState: SearchState = {
  status: 'idle'
};

export const searchReducer = createReducer(
  initialSearchState,

  on(searchRequested, (_state, {
    query, requestId
  }): SearchState => ({
    status: 'loading', query, requestId
  })),

  on(searchSucceeded, (state, {
    query, requestId, items
  }): SearchState => {
    if (
      state.status !== 'loading' ||
      state.requestId !== requestId ||
      state.query !== query
    ) return state;
    return {
      status: 'success',
      query, requestId,
      items: items.map(item => ({ ...item }))
    };
  }),

  on(searchFailed, (state, {
    query, requestId, message
  }): SearchState => {
    if (
      state.status !== 'loading' ||
      state.requestId !== requestId ||
      state.query !== query
    ) return state;
    return {
      status: 'error', query, requestId, message
    };
  })
);
```

Invariant của read model: **success/error chỉ được chốt cho requestId/query đang ở trạng thái loading**. Nếu r1 lỗi sau khi r2 đã bắt đầu, reducer sẽ no-op; error r1 không thể biến UI r2 thành error.

Điều quan trọng là **cancellation của inner Observable** và **kiểm tra khóa trong reducer** giải quyết hai ranh giới khác nhau. Cancellation bảo vệ pipeline của Effect; guard bảo vệ Store khi có action kết quả đến từ nguồn khác hoặc sai thứ tự.

### 8.2. Đừng nhầm kết quả theo từ khóa với mọi event gõ phím

Nếu tìm kiếm có `debounceTime(250)` ở input, người dùng có thể đã gõ query mới nhưng action `searchRequested` của query mới **chưa phát**. Trong khoảng đó, success của query cũ vẫn có thể đến. Cần định nghĩa UX: có thể giữ kết quả cũ như **stale-while-revalidate** có nhãn, hoặc có một Signal/Store field cho **query đang nhập** và không hiển thị result của query khác như current.

`switchMap` chỉ hủy khi **outer stream thật sự phát giá trị mới**, không đọc được ý định chưa được chuyển thành event.

## 9. `concatMap`: tuần tự hóa command bắt buộc theo thứ tự

Giả sử người dùng lưu ba bản chỉnh sửa:

```text
Save A: title="Bản 1"  ──> PATCH A ─────────────────┐
Save B: title="Bản 2"  ──> chờ trong queue          │
Save C: title="Bản 3"  ──> chờ trong queue          │
                                                     ▼
                                PATCH A complete → PATCH B
                                                    │
                                                    ▼
                                PATCH B complete → PATCH C
```

`concatMap` giữ các action tới trong khi inner trước chưa hoàn thành **bên trong pipeline đang sống**. Với `HttpClient.patch` thông thường, một request hoàn thành sau khi nhận response hoặc lỗi; vì vậy queue có thể tiến lên.

### 9.1. Vì sao `mergeMap` không luôn phù hợp cho save?

Nếu cả A và B cùng gửi đến một draft với body hoàn chỉnh, backend có thể xử lý B trước A:

```text
t0 PATCH A "Bản 1"  ──> server xử lý chậm
t1 PATCH B "Bản 2"  ──> server xử lý nhanh, commit "Bản 2"
t2 PATCH A hoàn tất ──> commit "Bản 1"
```

Kết quả cuối trên backend **có thể là bản cũ**, dù trên UI người dùng đã lưu bản mới nhất. `concatMap` tuần tự hóa subscription trong **Effect instance**, giảm rủi ro đảo thứ tự do hai request mà **chính Effect đó** phát ra; nó không tuần tự hóa lệnh từ nhiều tab, máy hoặc client khác.

Để ngăn mất cập nhật trong hệ thống có nhiều editor, backend nên hỗ trợ **revision/ETag, If-Match hoặc optimistic concurrency**. Nếu mỗi PATCH được tạo từ cùng revision cũ, một lệnh có thể bị server từ chối sau khi lệnh trước thành công; queue RxJS không tự cập nhật revision của payload đang chờ.

### 9.2. Điều gì xảy ra khi PATCH A thất bại?

Trong `WorkflowEffects.saveDraft$`, lỗi A được đổi thành `saveDraftFailed` bởi `catchError` **ở trong inner PATCH**. Inner phát failure rồi complete; `concatMap` có thể tiếp tục PATCH B.

Nếu bỏ `catchError`:

```ts
// MẪU SAI CHO MỤC TIÊU "lỗi một request, vẫn xử lý request sau":
this.actions$.pipe(
  ofType(saveDraftRequested),
  concatMap(action =>
    this.http.patch('/api/drafts/' + action.draftId, action.changes)
  )
);
```

Khi inner phát error, toàn pipeline có thể error và subscription Effect không xử lý các action còn lại theo ý muốn. NgRx có cơ chế xử lý lỗi/resubscription ở một số cấu hình, nhưng **không nên dựa vào nó như chiến lược retry/giữ queue nghiệp vụ**. Phải quyết định lỗi A có cho B tiếp tục không và biến lỗi thành action rõ ràng.

### 9.3. ConcatMap không phải durable queue

Queue nội bộ chỉ tồn tại khi Observable/Effect còn subscribe. Nếu người dùng reload trang, app bị tắt hoặc feature bị destroy, những action đang chờ có thể biến mất. Với nghiệp vụ bắt buộc xử lý **mọi command kể cả offline/reload**, cần queue bền vững và quy trình ACK/retry/idempotency riêng.

Nếu người dùng gõ mỗi ký tự đều dispatch `saveDraftRequested` và request mất một giây, queue có thể dài hơn nhiều so với nhu cầu. Khi chính sách thực tế là **chỉ lưu bản cuối**, hãy thiết kế debounce/coalescing hoặc autosave có version; không chọn `concatMap` chỉ vì “save là PATCH” rồi đưa mọi keystroke vào queue.

### 9.4. Kiểm thử thứ tự subscription

Với action A và B gửi liên tiếp, test cần xác nhận **chưa có PATCH B trước khi A complete**, không chỉ kết quả cuối:

```text
dispatch A → expect PATCH A
dispatch B → expectNone PATCH B
flush PATCH A
           → expect PATCH B
flush PATCH B
           → nhận Success(A), Success(B)
```

Nếu A lỗi, flush error cho A, rồi kỳ vọng **Failure(A)** và PATCH B vẫn bắt đầu. Đây là kiểm thử điều kiện quan trọng nhất của `concatMap` trong nghiệp vụ này.

## 10. `mergeMap`: công việc độc lập, kết quả có thể đảo thứ tự

Giả sử trang sản phẩm cần prefetch 12 sản phẩm để mở nhanh modal chi tiết. Chúng **không phụ thuộc nhau**, nhưng gửi cả 12 GET cùng lúc có thể gây quá tải mạng/server.

```ts
mergeMap(({ productId }) =>
  this.http.get<ProductDto>(
    '/api/products/' + encodeURIComponent(productId)
  ),
  3 // Tối đa 3 inner subscription đang active.
)
```

Đây là **trích đoạn bên trong Effect**; ví dụ đầy đủ ở mục 7.2 còn chuyển response/error thành NgRx actions. Với `concurrency = 3`, khi ba GET đầu còn active, action thứ tư được **đợi tới khi còn slot** thay vì bị bỏ; khi một GET complete, request tiếp theo bắt đầu.

### 10.1. Kết quả phải gắn key

```text
Prefetch p-7 ─── GET chậm ─────────────────── Success(p-7)
Prefetch p-8 ─── GET nhanh ── Success(p-8)

Success(p-8) có thể đến trước Success(p-7).
```

Không được ghi kết quả vào một `currentProduct` duy nhất dựa trên **thứ tự request đã gửi**. Action `prefetchProductSucceeded({ productId, product })` mang productId rõ, cho phép reducer cập nhật đúng entity:

```ts
// prefetch.reducer.ts — ví dụ read model keyed.
import { createReducer, on } from '@ngrx/store';
import {
  ProductDto, prefetchProductSucceeded
} from './workflow.actions';

export interface ProductsState {
  readonly byId: Readonly<Record<string, ProductDto>>;
}

const initialProductsState: ProductsState = { byId: {} };

export const productsReducer = createReducer(
  initialProductsState,
  on(prefetchProductSucceeded, (state, {
    productId, product
  }): ProductsState => ({
    ...state,
    byId: {
      ...state.byId,
      [productId]: { ...product }
    }
  }))
);
```

Code này giả định backend trả product đúng ID được yêu cầu và quyền xem đã được xác thực. Với API quan trọng, nên **validate `product.id === productId`**, scope user/tenant và version trước khi cập nhật. Kết quả của một product đến nhanh/chậm không ảnh hưởng index của product khác; nhưng **hai request cùng productId** vẫn có thể có race.

### 10.2. `mergeMap` không tự dedupe theo ID

Nếu dispatch `prefetchProductRequested({productId:'p-7'})` ba lần, Effect có thể tạo ba GET cho p-7. Một response cũ đến sau có thể ghi đè response mới nếu reducer không có version/key guard. Các lựa chọn tùy yêu cầu:

- Kiểm tra cache/in-flight per key trước khi dispatch.
- Có repository chia sẻ request theo ID bằng `Map<key, Observable<T>>` và invalidation.
- Dùng per-key generation/revision trong action và reducer nếu cần latest-only **cho từng ID**.
- Dùng `groupBy` với chính sách và vòng đời được kiểm soát (xem mục 12).

`mergeMap` giải quyết **concurrency**, không tự giải quyết **identity, cache hay freshness**.

### 10.3. Concurrency hữu hạn không ngăn queue tăng mãi

Khi `mergeMap(project, 3)` đã có ba inner active, action mới được đợi ở buffer của operator. Nếu actions đến nhanh hơn tốc độ hoàn thành lâu dài, **bộ đệm vẫn có thể tăng**. Cần cân nhắc pagination, debounce, hủy feature khi không dùng, backpressure ở UI hoặc hạn chế đầu vào.

Nếu inner là nguồn vô hạn, slot sẽ không được giải phóng khi nó không complete. Phải dùng `takeUntil`/teardown hoặc chọn mô hình stream lâu dài chuyên biệt.

## 11. `exhaustMap`: chống action lặp, nhưng phải chấp nhận bỏ action

Một nút Checkout dễ bị nhấn hai lần khi mạng chậm. Với một **checkout owner duy nhất**, `exhaustMap` có thể làm:

```text
t0 CheckoutRequested(order-A, c1) → Accepted → HTTP POST A đang chạy
t1 CheckoutRequested(order-A, c2) → BỎ (không enqueue)
t2 HTTP A trả ACK                → CheckoutSucceeded(c1)
t3 CheckoutRequested(order-B, c3) → ĐƯỢC NHẬN nếu task cũ complete
```

**Đặc tính cần ghi nhớ:** Bị bỏ tức là **không có HTTP và không có success/failure tương ứng cho c2**. Nếu nghiệp vụ phải xử lý c2, `exhaustMap` là lựa chọn sai.

### 11.1. Vì sao phát `CheckoutStarted` bên trong inner?

Code mục 7.2 dùng:

```ts
exhaustMap(({ cartId, commandId }) =>
  concat(
    of(checkoutStarted({ cartId, commandId })),
    this.http.post<CheckoutReply>(
      '/api/checkouts',
      { cartId },
      { headers: { 'Idempotency-Key': commandId } }
    ).pipe(
      map(reply => checkoutSucceeded({
        cartId, commandId, receiptId: reply.receiptId
      })),
      catchError(() => of(checkoutFailed({
        cartId, commandId,
        message: 'Không hoàn tất checkout'
      })))
    )
  )
)
```

Đây là **fragment của effect checkout** có đầy đủ imports trong `workflow.effects.ts`. Vì `checkoutStarted` nằm **bên trong** project của `exhaustMap`, nó chỉ phát cho action thực sự được nhận. Nếu một reducer chuyển `saving=true` trên tất cả `checkoutRequested`, lần click bị bỏ vẫn thay UI; đó là sự lệch ngữ nghĩa cần tránh.

### 11.2. Checkout reducer minh họa action lifecycle

```ts
// checkout.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  checkoutFailed, checkoutStarted, checkoutSucceeded
} from './workflow.actions';

export type CheckoutState =
  | { readonly status: 'idle' }
  | {
      readonly status: 'working';
      readonly cartId: string;
      readonly commandId: string;
    }
  | {
      readonly status: 'succeeded';
      readonly cartId: string;
      readonly commandId: string;
      readonly receiptId: string;
    }
  | {
      readonly status: 'failed';
      readonly cartId: string;
      readonly commandId: string;
      readonly message: string;
    };

export const checkoutReducer = createReducer<CheckoutState>(
  { status: 'idle' },

  on(checkoutStarted, (_state, {
    cartId, commandId
  }): CheckoutState => ({
    status: 'working', cartId, commandId
  })),

  on(checkoutSucceeded, (state, {
    cartId, commandId, receiptId
  }): CheckoutState => {
    if (
      state.status !== 'working' ||
      state.cartId !== cartId ||
      state.commandId !== commandId
    ) return state;
    return {
      status: 'succeeded',
      cartId, commandId, receiptId
    };
  }),

  on(checkoutFailed, (state, {
    cartId, commandId, message
  }): CheckoutState => {
    if (
      state.status !== 'working' ||
      state.cartId !== cartId ||
      state.commandId !== commandId
    ) return state;
    return {
      status: 'failed',
      cartId, commandId, message
    };
  })
);
```

Reducer giữ **một checkout hiện hành**. Nó giả định chỉ một Effect instance có quyền phát Started theo chính sách `exhaustMap`. Nếu feature hỗ trợ nhiều checkout theo cartId, state và Effect cần **phân vùng theo key**; không thể dùng reducer một slot rồi cho nhiều checkout song song mà vẫn mong tất cả hiển thị đúng.

### 11.3. `exhaustMap` không thay idempotency phía server

Giả sử client đã gửi POST checkout, server commit rồi mạng bị mất ACK. Client nhận timeout và user nhấn lại sau khi inner error/completed. `exhaustMap` lúc này **có thể chấp nhận** lần nhấn tiếp theo. Nếu mỗi lần retry tạo một `commandId`/idempotency key mới, backend có thể tạo **hai đơn hàng**.

Với thao tác nhạy cảm, hợp đồng API cần:

- Một idempotency key ổn định cho **cùng logical operation**.
- Server lưu kết quả/ACK theo key trong thời hạn hợp lý và phát lại kết quả khi nhận retry trùng.
- Kiểm tra nội dung body tương ứng cùng key; không cho tái sử dụng key để đặt đơn khác.
- Cơ chế tra cứu trạng thái đơn nếu client không rõ request đầu đã commit hay chưa.

Không dùng `retry(3)` vô điều kiện cho POST/checkout khi server chưa hỗ trợ an toàn theo idempotency.

### 11.4. Khi nào không nên dùng `exhaustMap`?

- Hai lần click là **hai yêu cầu khác nhau** phải được xử lý (ví dụ gửi hai tệp khác nhau).
- Nút mới có payload khác mà người dùng kỳ vọng thực hiện sau lần cũ.
- Một Effect toàn cục xử lý nhiều giỏ/tenant nhưng chỉ được phép bỏ click trùng **trong cùng cartId**.
- Inner không complete, khiến mọi action tiếp theo bị bỏ mãi.

Trong các trường hợp đó, chọn queue, concurrency theo key hoặc guard/dedup ở command boundary phù hợp hơn.

## 12. Phạm vi concurrency: theo Effect instance hay theo key?

Một điểm dễ bị bỏ qua là bốn toán tử **không tự biết “hai action này thuộc hai entity khác nhau”**. Chúng nhìn thấy **một outer Observable** mà bạn đưa vào.

Ví dụ Effect xử lý tất cả `saveDraftRequested`:

```text
save(draft-1, A) ──────────────────────┐
save(draft-2, B) ──────┐               │
save(draft-1, C) ──────┼───────────────┤
                       ▼               ▼
       Một concatMap trên toàn Effect:
             A → B → C   (tuần tự TOÀN CỤC)

       Policy mong muốn có thể là:
           draft-1: A → C
           draft-2: B       (độc lập, chạy song song)
```

| Scope | Điều đảm bảo | Rủi ro nếu chọn sai |
| --- | --- | --- |
| Một Effect cho tất cả action | Toán tử áp dụng lên mọi action đã lọc. | `exhaustMap` bỏ thao tác của entity khác; `concatMap` gây nghẽn không cần thiết. |
| Một owner theo route/feature | Concurrency chỉ trong vòng đời owner. | Feature dispose có thể hủy tác vụ mà nghiệp vụ muốn tiếp tục. |
| Một queue theo `entityId` | Tuần tự **trong cùng ID**, các ID khác có thể độc lập. | Phải thiết kế lifecycle/cleanup cho map of queues hoặc grouped streams. |
| Một queue toàn app có persistence | Có thể xử lý khi view đóng/reload nếu hạ tầng phù hợp. | Phức tạp hơn RxJS memory queue; cần ACK, retry, dedup, ordering. |

### 12.1. Khi nào cần `groupBy`?

RxJS có `groupBy` để tạo các inner streams theo key, sau đó có thể dùng:

```text
actions$ -- ofType(saveRequested)
           │
           ▼
      groupBy(draftId)
        ├─ draft-1 stream → concatMap(save) ─┐
        ├─ draft-2 stream → concatMap(save) ─┼─ mergeMap kết quả
        └─ draft-3 stream → concatMap(save) ─┘
```

Đây là **sơ đồ kiến trúc**, không phải một đoạn `groupBy` production hoàn chỉnh. Trong một Effect sống lâu, các group có thể tồn tại lâu và giữ state theo ID; cần **duration selector/cleanup**, giới hạn group đang active và bảo đảm không tạo hai queue đồng thời cho cùng key khi group cũ chưa flush xong. Một cách khác là một facade/queue service quản lý `Map<draftId, queue>` có lifecycle rõ.

Không tự giải quyết concurrency theo key bằng cách đặt `switchMap` trên toàn bộ action stream: điều đó sẽ **hủy cả công việc của entity khác** khi action mới đến.

### 12.2. Search cũng có scope

Nếu cả **hai ô tìm kiếm độc lập** trong cùng ứng dụng cùng dispatch `searchRequested` vào một Effect `switchMap` toàn cục, query từ ô B sẽ hủy GET của ô A. Nếu hành vi mong muốn là mỗi ô tìm kiếm độc lập, cần:

- Hai state owners/effect scopes tương ứng, hoặc
- Action mang `searchScopeId` và xử lý concurrency theo scope, hoặc
- Một repository API với stream theo key/consumer phù hợp.

Không chỉ thêm `scopeId` vào action rồi giữ nguyên một `switchMap` toàn cục: toán tử vẫn **hủy toàn bộ inner trước** khi nhận action mới bất kể key. Key cần ảnh hưởng **chính cấu trúc pipeline/owner**.

## 13. Lỗi trong inner, vị trí `catchError` và vòng đời Effect

Một Effect thường cần sống qua nhiều lần request, kể cả khi một request bị 500, timeout hoặc thiếu mạng.

### 13.1. `catchError` đặt ngoài có thể kết thúc outer stream

```ts
// MẪU DỄ SAI: catchError ở ngoài higher-order operator.
createEffect(() => this.actions$.pipe(
  ofType(searchRequested),
  switchMap(({ query }) =>
    this.http.get('/api/products', { params: { q: query } })
  ),
  catchError(() => of(searchFailed({
    query: '',
    requestId: '',
    message: 'Lỗi HTTP'
  })))
));
```

Nếu inner GET phát error, `catchError` ngoài có thể thay **toàn bộ observable Effect** bằng `of(failure)`. Observable đó complete sau khi phát failure; những action mới có thể không được xử lý theo hợp đồng dự kiến. NgRx có thể có error handler/resubscription trong một số trường hợp, nhưng **không nên dùng việc phục hồi outer stream như chính sách nghiệp vụ mặc định**.

### 13.2. `catchError` trong inner cô lập lỗi từng request

```ts
// MẪU ĐÚNG: mỗi request được chuyển thành success/failure action.
createEffect(() => this.actions$.pipe(
  ofType(searchRequested),
  switchMap(({ query, requestId }) =>
    this.http.get<readonly ProductDto[]>('/api/products', {
      params: { q: query }
    }).pipe(
      map(items => searchSucceeded({ query, requestId, items })),
      catchError(() => of(searchFailed({
        query, requestId, message: 'Không tải được sản phẩm'
      })))
    )
  )
));
```

Hai đoạn trên là **fragments của class Effect**; `this.actions$`, `this.http` và action creators có trong các file mục 7. Hành vi quan trọng: một request lỗi thành **failure action của chính request đó**; inner complete để lần action tiếp theo vẫn hoạt động. Với `concatMap`, đây cũng là điều kiện cần để hàng đợi tiến tiếp sau một failure.

### 13.3. `finalize` chạy cả khi bị hủy — không phải success

```ts
import { finalize, tap } from 'rxjs';

// Fragment được đặt trong project của switchMap hoặc concatMap.
const request$ = this.http.get<readonly ProductDto[]>(
  '/api/products',
  { params: { q: query } }
).pipe(
  tap(() => console.log('HTTP phát một response thành công')),
  finalize(() => console.log('Inner kết thúc hoặc bị unsubscribe'))
);
```

`finalize` chạy khi Observable **complete**, **error** hoặc bị **unsubscribe**. Với `switchMap`, khi query mới đến, GET cũ bị hủy và callback `finalize` cũng chạy. **Không dùng `finalize` để dispatch `SaveSucceeded`** hoặc đánh dấu backend đã commit.

Với telemetry cần phân biệt success/error/cancel, hãy ghi trạng thái thông qua `tap({next,error})` và finalize (đồng thời kiểm soát dữ liệu nhạy cảm), hoặc theo dõi các action success/failure và cancellation event đúng scope. Đừng để logging/analytics làm thay đổi state nghiệp vụ ngay trong selector.

### 13.4. Retry phải theo hợp đồng tác vụ

| Loại lỗi / tác vụ | Chính sách |
| --- | --- |
| GET search thất bại tạm thời | Có thể retry có giới hạn/backoff, nhưng query mới phải có thể hủy GET cũ. |
| GET bị 404 theo hợp đồng | Thường hiển thị not found; không retry vô hạn. |
| PATCH validation 422 | Hiển thị lỗi, thường không retry tự động cùng payload. |
| PATCH timeout không rõ server commit | Phải xét idempotency/revision/đối chiếu server trước khi retry. |
| POST thanh toán | Cần idempotency key và cơ chế tra cứu kết quả; không chỉ `retry(3)`. |

Đặt `retry` ở đúng inner nếu nghiệp vụ cho phép. Nếu retry không giới hạn làm inner không complete, `concatMap` có thể nghẽn queue còn `exhaustMap` có thể bỏ mọi click mới trong thời gian dài.

## 14. Gắn read model NgRx với Angular Signals

Sau khi Effect phát action kết quả và reducer cập nhật Store, component chỉ cần **đọc** qua selector Signal và **dispatch** action mô tả ý định.

Trước hết, tạo selector trả về **array kết quả** từ union state:

```ts
// search.selectors.ts
import { createFeatureSelector, createSelector } from '@ngrx/store';
import { ProductDto } from './workflow.actions';
import { SearchState } from './search.reducer';

export const selectSearchState =
  createFeatureSelector<SearchState>('search');

export const selectSearchItems = createSelector(
  selectSearchState,
  (state): readonly ProductDto[] =>
    state.status === 'success' ? state.items : []
);
```

Component đọc `SearchState` và `ProductDto[]` qua hai selector khác nhau:

```ts
// search-page.component.ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { searchRequested } from './workflow.actions';
import {
  selectSearchItems, selectSearchState
} from './search.selectors';

@Component({
  selector: 'app-search-page',
  standalone: true,
  template: `
    <label>
      Từ khóa
      <input type="text" (input)="onInput($event)" />
    </label>

    @switch (view().status) {
      @case ('idle') {
        <p>Nhập từ khóa để bắt đầu.</p>
      }
      @case ('loading') {
        <p role="status">Đang tìm sản phẩm...</p>
      }
      @case ('error') {
        <p role="alert">Không tải được kết quả.</p>
      }
      @case ('success') {
        @for (item of results(); track item.id) {
          <p>{{ item.name }}</p>
        } @empty {
          <p>Không tìm thấy sản phẩm.</p>
        }
      }
    }
  `
})
export class SearchPageComponent {
  private readonly store = inject(Store);
  private serial = 0;

  readonly view = this.store.selectSignal(selectSearchState);
  readonly results = this.store.selectSignal(selectSearchItems);

  onInput(event: Event): void {
    const query = (event.target as HTMLInputElement).value.trim();
    this.store.dispatch(searchRequested({
      query,
      requestId: 'search-page-' + (++this.serial)
    }));
  }
}
```

`results()` là mảng, phù hợp với `@for`; `view()` là union state, phù hợp với `@switch`. `createFeatureSelector('search')` yêu cầu Store đăng ký đúng reducer key `search`, ví dụ `provideStore({ search: searchReducer })`.

### 14.1. Đừng tạo nguồn state thứ hai chỉ để render

`SearchState` là nguồn sự thật của read model trong Store. Không cần thêm `products = signal([])` ở component rồi dùng `effect` để chép Store vào Signal này. `store.selectSignal(selectSearchItems)` đã cung cấp Signal chỉ đọc phù hợp.

Nếu dùng `toSignal(store.select(...))`, subscription cũng có thể hoạt động, nhưng khi đã có `selectSignal` thì thường không cần thêm một bridge nữa. Với các Observable ngoài Store như route params hoặc HTTP service riêng, `toObservable`/`toSignal` vẫn là công cụ hữu ích theo scope.

### 14.2. Debounce và trạng thái query

Component ở trên dispatch mỗi input event để minh họa `switchMap` rõ nhất; ứng dụng thực thường muốn debounce để giảm GET. Có thể dùng một Signal cho text đang gõ, chuyển sang RxJS bằng `toObservable`, `debounceTime` và dispatch `searchRequested` ở command boundary với owner lifecycle thích hợp.

Nếu cần hiển thị query hiện đang nhập ngay trong khoảng debounce, hãy tách **draft query** (local input state) khỏi **request query** (Store). Đừng đồng nhất “người dùng đã gõ” với “HTTP GET đã bắt đầu”.

## 15. Marble testing: chứng minh chính xác bốn chiến lược

Các sơ đồ ở mục 4 có thể được biến thành test **thời gian ảo** bằng `TestScheduler`. Với outer action:

```text
-a-b------|

a đến ở frame 1, b ở frame 3, outer complete ở frame 10.
Mỗi inner cold task: ---x|

inner phát x sau 3 frame tính từ lúc subscribe,
complete sau 4 frame.
```

Ta muốn kiểm tra các output:

| Toán tử | Output marble | Ý nghĩa |
| --- | --- | --- |
| `switchMap` | `------b---|` | A bị hủy; chỉ B phát kết quả ở frame 6. |
| `concatMap` | `----a---b-|` | A ở frame 4, B phải đợi rồi phát frame 8. |
| `mergeMap` | `----a-b---|` | A phát frame 4, B phát frame 6 khi chạy song song. |
| `exhaustMap` | `----a-----|` | B đến khi A active nên bị bỏ. |

### 15.1. Một bộ test TypeScript cho cả bốn

```ts
// flattening-operators.spec.ts
import { TestScheduler } from 'rxjs/testing';
import {
  concatMap, exhaustMap, mergeMap, switchMap
} from 'rxjs';

describe('Higher-order mapping semantics', () => {
  let scheduler: TestScheduler;

  beforeEach(() => {
    scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
  });

  it('switchMap chỉ giữ inner mới nhất', () => {
    scheduler.run(({ hot, cold, expectObservable }) => {
      const events$ = hot('-a-b------|', {
        a: 'a', b: 'b'
      });
      const task = (key: string) =>
        cold('---x|', { x: key.toUpperCase() });

      const result$ = events$.pipe(switchMap(task));
      expectObservable(result$).toBe(
        '------b---|',
        { b: 'B' }
      );
    });
  });

  it('concatMap giữ thứ tự và đợi inner trước hoàn thành', () => {
    scheduler.run(({ hot, cold, expectObservable }) => {
      const events$ = hot('-a-b------|', {
        a: 'a', b: 'b'
      });
      const task = (key: string) =>
        cold('---x|', { x: key.toUpperCase() });

      const result$ = events$.pipe(concatMap(task));
      expectObservable(result$).toBe(
        '----a---b-|',
        { a: 'A', b: 'B' }
      );
    });
  });

  it('mergeMap cho các inner chạy song song', () => {
    scheduler.run(({ hot, cold, expectObservable }) => {
      const events$ = hot('-a-b------|', {
        a: 'a', b: 'b'
      });
      const task = (key: string) =>
        cold('---x|', { x: key.toUpperCase() });

      const result$ = events$.pipe(mergeMap(task));
      expectObservable(result$).toBe(
        '----a-b---|',
        { a: 'A', b: 'B' }
      );
    });
  });

  it('exhaustMap bỏ event khi inner còn active', () => {
    scheduler.run(({ hot, cold, expectObservable }) => {
      const events$ = hot('-a-b------|', {
        a: 'a', b: 'b'
      });
      const task = (key: string) =>
        cold('---x|', { x: key.toUpperCase() });

      const result$ = events$.pipe(exhaustMap(task));
      expectObservable(result$).toBe(
        '----a-----|',
        { a: 'A' }
      );
    });
  });
});
```

Những test này **không phụ thuộc Angular DI, NgRx Store hoặc HTTP network**. Chúng chỉ kiểm tra **semantics của toán tử** khi outer phát hai giá trị gần nhau. Vì vậy lỗi chọn `mergeMap` thay vì `switchMap` hoặc `exhaustMap` sẽ lộ ngay trong chuỗi output.

### 15.2. Điều mà marble output chưa chứng minh

Marble output chỉ chứng minh giá trị phát theo thời gian trong một Observable:

- Nó không chứng minh HTTP request đã được browser abort.
- Nó không chứng minh server có hoặc không commit.
- Nó không kiểm tra reducer cập nhật entity đúng key.
- Nó không phân biệt một HTTP lỗi 500 với validation 422, trừ khi test mô phỏng lỗi và action failure.
- Nó không chứng minh trạng thái UI của component vẫn đúng sau logout, route change hay nhiều Effect instances.

Do đó tiếp tục dùng `HttpTestingController` để kiểm tra subscription HTTP và test reducer để kiểm tra bất biến Store.

## 16. Kiểm thử Effects với `HttpTestingController`

Để test **các Effect riêng lẻ** mà không dựng cả ứng dụng, dùng `provideMockActions` để chủ động phát action vào Effect, sau đó subscribe vào output action stream và bắt request bằng `HttpTestingController`.

### 16.1. Setup chung cho bốn effects

```ts
// workflow.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { Subject, Subscription } from 'rxjs';
import { WorkflowEffects } from './workflow.effects';
import {
  checkoutRequested, checkoutStarted, checkoutSucceeded,
  prefetchProductRequested, prefetchProductSucceeded,
  saveDraftFailed, saveDraftRequested, saveDraftSucceeded,
  searchRequested, searchSucceeded
} from './workflow.actions';

describe('WorkflowEffects', () => {
  let actions$: Subject<Action>;
  let effects: WorkflowEffects;
  let http: HttpTestingController;
  let subscriptions: Subscription[];

  beforeEach(() => {
    actions$ = new Subject<Action>();
    subscriptions = [];

    TestBed.configureTestingModule({
      providers: [
        WorkflowEffects,
        provideMockActions(() => actions$),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    effects = TestBed.inject(WorkflowEffects);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    for (const subscription of subscriptions) {
      subscription.unsubscribe();
    }
    actions$.complete();
    http.verify({ ignoreCancelled: true });
  });

  it('switchMap: query B hủy GET A', () => {
    const emitted: Action[] = [];
    subscriptions.push(
      effects.search$.subscribe(action => emitted.push(action))
    );

    actions$.next(searchRequested({
      query: 'ghế', requestId: 'r1'
    }));
    const oldGet = http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/products' &&
      req.params.get('q') === 'ghế'
    );

    actions$.next(searchRequested({
      query: 'bàn', requestId: 'r2'
    }));
    expect(oldGet.cancelled).toBeTrue();

    const newGet = http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/products' &&
      req.params.get('q') === 'bàn'
    );
    newGet.flush([
      { id: 'p-2', name: 'Bàn', priceVnd: 500_000 }
    ]);

    expect(emitted).toEqual([
      searchSucceeded({
        query: 'bàn',
        requestId: 'r2',
        items: [
          { id: 'p-2', name: 'Bàn', priceVnd: 500_000 }
        ]
      })
    ]);
    // Không flush oldGet: request đã bị hủy.
  });

  it('concatMap: PATCH B chỉ bắt đầu sau khi PATCH A xong', () => {
    const emitted: Action[] = [];
    subscriptions.push(
      effects.saveDraft$.subscribe(action => emitted.push(action))
    );

    actions$.next(saveDraftRequested({
      draftId: 'd-1', commandId: 'c1',
      changes: { title: 'A', note: '' }
    }));
    const first = http.expectOne(req =>
      req.method === 'PATCH' &&
      req.url === '/api/drafts/d-1'
    );

    actions$.next(saveDraftRequested({
      draftId: 'd-1', commandId: 'c2',
      changes: { title: 'B', note: '' }
    }));

    // Còn A đang chờ, B chưa tạo HTTP request.
    http.expectNone(req =>
      req.method === 'PATCH' &&
      req.url === '/api/drafts/d-1'
    );

    first.flush({ revision: 'r1' });
    const second = http.expectOne(req =>
      req.method === 'PATCH' &&
      req.url === '/api/drafts/d-1'
    );
    expect(second.request.body.title).toBe('B');
    second.flush({ revision: 'r2' });

    expect(emitted).toEqual([
      saveDraftSucceeded({
        draftId: 'd-1', commandId: 'c1', revision: 'r1'
      }),
      saveDraftSucceeded({
        draftId: 'd-1', commandId: 'c2', revision: 'r2'
      })
    ]);
  });

  it('concatMap: lỗi A không chặn PATCH B', () => {
    const emitted: Action[] = [];
    subscriptions.push(
      effects.saveDraft$.subscribe(action => emitted.push(action))
    );

    actions$.next(saveDraftRequested({
      draftId: 'd-1', commandId: 'c1',
      changes: { title: 'A', note: '' }
    }));
    const first = http.expectOne('/api/drafts/d-1');
    actions$.next(saveDraftRequested({
      draftId: 'd-1', commandId: 'c2',
      changes: { title: 'B', note: '' }
    }));

    first.flush('Server error', {
      status: 503,
      statusText: 'Service Unavailable'
    });

    const second = http.expectOne('/api/drafts/d-1');
    second.flush({ revision: 'r2' });

    expect(emitted).toEqual([
      saveDraftFailed({
        draftId: 'd-1', commandId: 'c1',
        message: 'Không lưu được bản nháp'
      }),
      saveDraftSucceeded({
        draftId: 'd-1', commandId: 'c2', revision: 'r2'
      })
    ]);
  });

  it('mergeMap(...,3): request thứ 4 chờ một slot', () => {
    const emitted: Action[] = [];
    subscriptions.push(
      effects.prefetch$.subscribe(action => emitted.push(action))
    );

    for (const id of ['p-1', 'p-2', 'p-3', 'p-4']) {
      actions$.next(prefetchProductRequested({ productId: id }));
    }

    const first = http.expectOne('/api/products/p-1');
    const second = http.expectOne('/api/products/p-2');
    const third = http.expectOne('/api/products/p-3');
    http.expectNone('/api/products/p-4');

    // B về trước A: nhường slot cho request thứ 4.
    second.flush({
      id: 'p-2', name: 'Ghế', priceVnd: 200_000
    });
    const fourth = http.expectOne('/api/products/p-4');

    fourth.flush({
      id: 'p-4', name: 'Đèn', priceVnd: 300_000
    });
    first.flush({
      id: 'p-1', name: 'Bàn', priceVnd: 500_000
    });
    third.flush({
      id: 'p-3', name: 'Tủ', priceVnd: 700_000
    });

    const ids = emitted.map(action =>
      (action as ReturnType<typeof prefetchProductSucceeded>).productId
    );
    expect(ids).toEqual(['p-2', 'p-4', 'p-1', 'p-3']);
  });

  it('exhaustMap: click thứ hai khi đang checkout bị bỏ', () => {
    const emitted: Action[] = [];
    subscriptions.push(
      effects.checkout$.subscribe(action => emitted.push(action))
    );

    actions$.next(checkoutRequested({
      cartId: 'cart-1', commandId: 'c1'
    }));
    expect(emitted).toEqual([
      checkoutStarted({ cartId: 'cart-1', commandId: 'c1' })
    ]);

    const first = http.expectOne(req =>
      req.method === 'POST' &&
      req.url === '/api/checkouts'
    );
    expect(first.request.headers.get('Idempotency-Key'))
      .toBe('c1');

    actions$.next(checkoutRequested({
      cartId: 'cart-1', commandId: 'c2'
    }));
    // Request c2 không tạo thêm HTTP; không phát Started(c2).
    http.expectNone(req =>
      req.url === '/api/checkouts' &&
      req.method === 'POST'
    );
    expect(emitted.length).toBe(1);

    first.flush({ receiptId: 'receipt-1' });
    expect(emitted).toEqual([
      checkoutStarted({ cartId: 'cart-1', commandId: 'c1' }),
      checkoutSucceeded({
        cartId: 'cart-1', commandId: 'c1',
        receiptId: 'receipt-1'
      })
    ]);

    // Sau khi inner complete, một yêu cầu mới được chấp nhận.
    actions$.next(checkoutRequested({
      cartId: 'cart-2', commandId: 'c3'
    }));
    http.expectOne('/api/checkouts')
      .flush({ receiptId: 'receipt-2' });
    expect(emitted.some(action =>
      action.type === checkoutStarted.type
    )).toBeTrue();
    expect(emitted.length).toBe(4); // Started/Success cho c1 và c3.
  });
});
```

**Vì sao subscribe trực tiếp Effect output?** Bộ test dùng `provideMockActions` nên ta tự phát action bằng `actions$.next(...)`. Đăng ký vào từng Observable Effect cho phép kiểm tra chính những actions Effect **sẽ dispatch** trong ứng dụng thật. Test này không tự khởi tạo reducer/Store; đó là lựa chọn có chủ đích để **cô lập chính sách flattening**.

Trong các assertions `HttpTestingController.expectOne(...)`, request đã được **match** không còn nằm trong danh sách request chưa match; vì thế `expectNone` sau khi bắt request A có thể kiểm tra rằng B chưa phát ra thêm request. `verify({ ignoreCancelled: true })` kiểm tra còn request chưa xử lý nào hay không sau test. Cần thêm một test reducer riêng để xác nhận actions kết quả cập nhật đúng state.

### 16.2. Cần phân biệt “không có GET mới” và “bị cancel”

Với `switchMap`, bài test khẳng định **oldGet.cancelled===true**. Với `exhaustMap`, bài test khẳng định **không có POST thứ hai** và không có `Started(c2)` khi A đang chạy. Với `concatMap`, bài test khẳng định **B chưa tồn tại trước ACK A**, rồi xuất hiện sau A. Với `mergeMap`, bài test khẳng định **ba request cùng tồn tại và request thứ tư chỉ bắt đầu khi có slot**.

Bốn assertion này tương ứng với bốn **hợp đồng khác nhau**. Nếu chỉ assert một `Success` cuối cùng, nhiều lựa chọn toán tử sai vẫn có thể tình cờ cho kết quả cuối tương tự trong trường hợp mạng thuận lợi.

## 17. Tình huống khó: một chính sách operator không giải quyết mọi race

### 17.1. Latest-only GET và PUT/PATCH có thể sống ở hai owners khác nhau

Một trang detail theo route có thể sử dụng:

```text
ActivatedRoute.productId → switchMap(GET detail)

Click Save → dispatch SaveRequested
             └─ Effect save có ACK riêng

SaveSucceeded(productId) → invalidate cache/detail
                           └─ detail watcher refetch
```

Nếu người dùng chuyển từ product A sang B trong lúc PATCH A đang chạy, phần **GET detail** có thể hủy request A để không hiển thị sai dữ liệu. Nhưng **PATCH A** không nhất thiết được phép hủy: nó có thể phải tiếp tục trong service/Effect có owner dài hơn view.

Đừng gom cả hai vào một `switchMap` duy nhất chỉ vì chúng đều liên quan productId. Phân biệt **ý nghĩa action** và lifecycle từng loại request là trọng tâm.

### 17.2. Duplicate request và caching

`switchMap` không phải cache. Khi người dùng chọn lại product 7, một GET có thể được gửi mới ngay cả khi response trước đã có. `mergeMap` cũng không chia sẻ hai GET cùng key. Với dữ liệu đọc cần cache, thêm repository theo key/`shareReplay`/TTL/invalidation thích hợp.

Tuy nhiên cache có thể làm response tồn tại lâu: một `shareReplay({bufferSize:1,refCount:true})` trên HTTP đã complete **không phải TTL**. Sau mutation, phải invalidate key và kích hoạt watcher refetch nếu UI đang mở cần bản mới.

### 17.3. `switchMap` latest-only không bảo đảm mọi nguồn kết quả đều bị guard

Khi Effect có `switchMap`, inner cũ của chính pipeline đó được unsubscribe. Nhưng một **Effect khác**, cache service hoặc callback đã tạo ngoài pipeline vẫn có thể dispatch `SearchSucceeded` cũ. Vì thế reducer ví dụ kiểm tra `requestId/query`; không viết một reducer luôn `state = action.items` mà bỏ qua khóa.

### 17.4. `exhaustMap` giữ inner active lâu hơn mong đợi

Nếu checkout Observable chứa một `interval` để polling và không được complete, `exhaustMap` có thể **bỏ mọi checkout mới**. Nếu cần polling kết quả sau POST, thiết kế rõ điểm hoàn tất của **command** và owner polling riêng, hoặc dùng `takeUntil`/timeout có điều kiện. Không vô tình gộp command và một stream không kết thúc vào cùng inner có chính sách exhaust.

### 17.5. `concatMap` tuần tự ở client không có nghĩa serializable transaction ở server

Ngay cả khi PATCH A complete trước khi gửi PATCH B, một client khác có thể gửi PATCH C cùng thời điểm. Backend phải quyết định conflict/revision/transaction. Nếu API eventual-consistency, GET sau ACK có thể chưa phản ánh commit. Hãy tách **order của HTTP subscriptions** khỏi **consistency ở database**.

### 17.6. `mergeMap` giới hạn concurrency theo pipeline, không theo server cluster

`mergeMap(project, 3)` giới hạn tối đa ba inner subscription hoạt động trong một Effect instance. Nếu ứng dụng có nhiều tab, nhiều người dùng hoặc nhiều Effect instances, tổng concurrency thực tế trên backend **lớn hơn ba**. Backend vẫn cần quota/rate limit; client concurrency chỉ là một phần điều phối.

## 18. Bảng chẩn đoán sai lầm phổ biến

| Triệu chứng | Khả năng đã chọn sai | Cách sửa hoặc kiểm tra |
| --- | --- | --- |
| Kết quả search cũ ghi đè search mới. | `mergeMap` cho latest-only GET, thiếu request key guard. | `switchMap` + requestId/query guard. |
| Sửa hồ sơ hai lần, chỉ lệnh cuối được Effect xử lý. | `switchMap` cho hai save commands bắt buộc. | `concatMap`/command queue theo nghiệp vụ. |
| Nhiều POST cùng một draft commit đảo thứ tự. | `mergeMap` cho writes có quan hệ thứ tự. | Tuần tự theo draft ID; server revision. |
| Click hai lần tạo hai đơn hàng. | `mergeMap` hoặc subscribe trực tiếp nhiều lần cho một thao tác. | Guard/`exhaustMap` + server idempotency. |
| Nhấn Submit lần hai nhưng không có bất kỳ phản hồi nào. | `exhaustMap` bỏ action trong khi inner active. | Thiết kế UI disable, phát Started/Rejected hoặc đổi policy nếu cần queue. |
| Submit cho cart B bị bỏ vì cart A đang chạy. | `exhaustMap` toàn Effect, không phân scope. | Per-cart owner/queue hoặc thay policy. |
| Save cho draft B chờ draft A lâu bất thường. | `concatMap` toàn Effect. | Queue theo draft key nếu độc lập. |
| Batch prefetch gây quá nhiều GET cùng lúc. | `mergeMap` không giới hạn concurrency. | `mergeMap(project, N)` và input/backpressure policy. |
| Batch prefetch kẹt ở ba request đầu. | Inner không complete hoặc timeout vô hạn. | Teardown/timeout, không dùng stream vô hạn làm batch inner. |
| Error 500 làm những action sau không còn xử lý. | `catchError` ở outer hoặc inner error không được chuyển thành action. | Catch trong inner, trả Failure action. |
| Lỗi PATCH A chặn luôn PATCH B đang chờ. | `concatMap` inner error thoát ra outer. | `catchError` trong inner; quyết định error policy. |
| UI báo SaveSucceeded khi người dùng rời route. | Dùng `finalize` làm dấu hiệu success. | Chỉ Success từ ACK/response; finalize dùng cho cleanup. |
| Checkout báo loading cho click đã bị bỏ. | Reducer xử lý mọi Requested thay vì Accepted/Started. | Cập nhật phase khi Effect nhận request. |
| `shareReplay` nhưng vẫn gửi nhiều GET. | Mỗi lần tạo Observable instance mới. | Repository cache theo key/owner đúng scope. |
| Retry POST tạo giao dịch trùng. | Mỗi retry có commandId/idempotency key mới. | Cùng logical operation dùng key ổn định do server hỗ trợ. |
| Response product ID A ghi vào entity B. | Dùng một current slot, không gắn key khi merge. | Success action có ID/owner; reducer keyed. |
| Test pass nhưng operator vẫn sai. | Chỉ test state cuối, không test request start/cancel/drop. | Marble + HttpTestingController với thứ tự và request count. |
| Logout vẫn nhận response của phiên trước. | Effect/root owner chưa hủy, thiếu scope trong action. | Teardown/logout trigger, key theo user/tenant và reducer guard. |
| Effect cứ tạo request dù không còn màn hình. | Scope của Effect dài hơn UI. | Xác định owner và cancellation policy rõ. |

### 18.1. Nhận diện hai câu hỏi độc lập

Khi review một Effect, nên hỏi:

**Câu 1.** Toán tử này có xử lý đúng **quan hệ giữa các action** không? (B có thay A, phải xếp sau A, độc lập với A, hay là click dư?)

**Câu 2.** Result action có đủ thông tin để **reducer xác nhận đó là kết quả hợp lệ của state hiện hành** không? (ID, requestId, scope, revision, accepted command?)

Trả lời đúng câu 1 nhưng bỏ qua câu 2 vẫn có thể tạo UI sai. Ngược lại, reducer guard đúng không có nghĩa pipeline tránh được request dư, queue nghẽn hoặc command bị mất.

## 19. Tự ra quyết định theo nghiệp vụ

Hãy xem các tình huống và chọn một chính sách, kèm lý do và phần còn thiếu:

| Tình huống | Phương án thường hợp lý | Điều kiện bổ sung |
| --- | --- | --- |
| Người dùng đổi tab sản phẩm liên tục. | `switchMap` GET theo tab hiện tại. | View key/route scope đúng. |
| Người dùng gõ tìm kiếm, cần giảm request. | Debounce input rồi `switchMap` GET. | Query mới phải cancel kết quả cũ, UI tránh stale. |
| Mỗi thay đổi trong một log cần ghi đúng thứ tự. | `concatMap`. | Bảo đảm lệnh đầu complete, queue/ACK policy. |
| Save hai entity khác nhau độc lập. | `mergeMap` hoặc queue **theo entity**. | Keyed reducer và concurrency limit. |
| Tải ảnh preview cho 30 ID. | `mergeMap(..., 4)` chẳng hạn. | Dedupe/cache, giới hạn băng thông, không assume order. |
| Nút Checkout của một flow bị double-click. | Guard/`exhaustMap`. | Idempotency key ở server; có Started/ACK rõ. |
| Hai checkout từ hai flow khác nhau phải thực hiện đủ. | `mergeMap`/`concatMap` theo yêu cầu; không exhaust toàn cục. | Phân scope cart, giới hạn concurrency. |
| Auto-save form khi người dùng gõ liên tục. | Phụ thuộc chính sách: debounce latest-only hoặc queue lưu tuần tự. | Nếu ghi phải hoàn tất, đừng dùng `switchMap` như GET; có revision/ACK. |
| Đồng bộ batch có cả PUT và GET. | Không quyết định theo HTTP verb đơn lẻ. | Xác định dependency, idempotency, retry, ordering. |
| Logout khi GET của phiên cũ còn chờ. | Hủy/loại kết quả cũ theo scope. | Reset Store, key user/tenant, lifecycle owner. |

### 19.1. Case: autosave không có một đáp án duy nhất

Hai ứng dụng cùng có “tự động lưu bản nháp”, nhưng khác yêu cầu:

**Ứng dụng A:** Mỗi thay đổi đã dispatch là một event phải lưu server theo thứ tự. `concatMap` hợp lý, song cần bảo đảm queue không mất khi offline nếu thật sự bắt buộc.

**Ứng dụng B:** Chỉ quan tâm bản nháp cuối cùng, các trạng thái trung gian có thể gộp. Có thể debounce/coalesce input trước khi phát command và gửi snapshot mới nhất. Nhưng **đừng chỉ dùng `switchMap` cho PATCH** rồi khẳng định backend chưa từng nhận snapshot cũ: việc client abort không bảo đảm rollback. Có thể phải dùng sequence/revision và một protocol ghi an toàn.

Vì thế “autosave dùng toán tử nào?” **không thể trả lời đúng chỉ từ từ *autosave***. Cần biết được phép bỏ intent nào và server xử lý conflict ra sao.

## 20. Bài tập thực hành

Các bài tập dùng bốn toán tử và các action trong `workflow.actions.ts`. Hãy giải thích **vì sao** một toán tử phù hợp, không chỉ ghi tên toán tử.

### Bài 1 — Chọn toán tử từ bốn câu hỏi

Với từng yêu cầu sau, chọn toán tử phù hợp và diễn giải điều gì xảy ra nếu action B đến khi A đang chạy:

1. Tìm kiếm chỉ hiển thị query mới nhất.
2. Lưu từng bước của một workflow mà không được bỏ bước.
3. Tải danh mục chi tiết của nhiều sản phẩm độc lập.
4. Chống nhấn Submit lặp trong cùng checkout.

### Bài 2 — Đọc marble

Outer có hai event:

```text
-a-b------|
```

Mỗi inner:

```text
---x|
```

Hãy vẽ output của `switchMap`, `concatMap`, `mergeMap` và `exhaustMap`, giải thích vì sao event b bị bỏ ở một toán tử nhưng được xếp hàng ở toán tử khác.

### Bài 3 — GET A bị hủy khi route đổi

Người dùng đang xem product A, GET A chưa hoàn thành. Họ chuyển tới product B và GET B bắt đầu. Nếu A trả muộn hơn B, làm sao không cho response A cập nhật view B? `switchMap` bảo vệ điều gì? Trong trường hợp nào cần thêm requestId/generation guard trong reducer?

### Bài 4 — PATCH không được bỏ

Người dùng lưu bản nháp “Bản 1”, sau đó “Bản 2”; nghiệp vụ yêu cầu cả hai command được thử theo thứ tự. Một Effect đang dùng `switchMap`. Hãy giải thích vì sao sai và viết ý tưởng sửa bằng `concatMap`.

### Bài 5 — Lỗi A và hàng đợi B

Effect dùng `concatMap` cho `SaveRequested`. PATCH A trả 503, PATCH B đang chờ. Nếu `catchError` đặt ở ngoài `concatMap`, điều gì có thể xảy ra? Đặt `catchError` thế nào để phát `SaveFailed(A)` rồi tiếp tục PATCH B?

### Bài 6 — Hai request độc lập với `mergeMap`

Trang prefetch product IDs p-1, p-2, p-3. GET p-2 hoàn thành trước p-1. Có nên đưa response p-2 vào “slot thứ hai” dựa trên thứ tự phát action không? Action success cần chứa key nào để reducer cập nhật đúng entity?

### Bài 7 — Concurrency bằng 2

`mergeMap(project, 2)` nhận bốn action A, B, C, D khi cả A và B còn chạy. C và D có bị bỏ không? Chúng bắt đầu khi nào? Nếu A không bao giờ complete, điều gì xảy ra với slot đó?

### Bài 8 — `exhaustMap` và click đôi

Người dùng click Checkout lần thứ nhất, HTTP POST chưa trả. Họ click tiếp lần thứ hai. Lần nhấn nào tạo HTTP? Có nên phát `CheckoutStarted` cho cả hai lần nhấn? Vì sao `CheckoutRequested` và `CheckoutStarted` là hai sự kiện khác nhau?

### Bài 9 — Hai giỏ khác nhau

Cùng một Effect `exhaustMap` xử lý `CheckoutRequested(cart-1)` và `CheckoutRequested(cart-2)`. Cart-1 vẫn đang thực hiện, cart-2 đến. Kết quả nào bị bỏ? Nếu nghiệp vụ bắt buộc xử lý cả hai, bạn thay đổi điều gì trong policy/owner?

### Bài 10 — Idempotency khi timeout

Server đã tạo đơn hàng cho `commandId=c1` nhưng response ACK bị mất. Client cho rằng request lỗi và người dùng nhấn Retry. `exhaustMap` có tự ngăn được đơn trùng sau khi inner cũ đã complete/error không? Backend cần hỗ trợ gì?

### Bài 11 — `finalize` có phải ACK?

Một developer viết:

```ts
http.post('/api/checkouts', body).pipe(
  finalize(() => store.dispatch(checkoutSucceeded({
    cartId, commandId, receiptId: 'unknown'
  })))
);
```

Hãy chỉ ra lỗi logic. `finalize` chạy trong những trường hợp nào? Chuyển `CheckoutSucceeded` sang vị trí đúng.

### Bài 12 — Error boundary

So sánh:

```ts
// Phương án A:
actions$.pipe(
  ofType(searchRequested),
  switchMap(a => http.get('/api/products', {
    params: { q: a.query }
  })),
  catchError(() => of(failedAction))
);

// Phương án B:
actions$.pipe(
  ofType(searchRequested),
  switchMap(a => http.get('/api/products', {
    params: { q: a.query }
  }).pipe(
    catchError(() => of(failedAction))
  ))
);
```

Phương án nào giữ outer action stream tiếp tục hoạt động khi một GET lỗi? Cần điều gì nữa để Effect trả về action phù hợp cho request A/B?

### Bài 13 — Scope của `switchMap`

Hai ô tìm kiếm độc lập cùng dispatch `searchRequested` vào **một Effect `switchMap`**. Query B của ô thứ hai có hủy query A của ô thứ nhất không? Chỉ thêm `searchScopeId` vào action có đủ không? Đề xuất thiết kế owner/partition hợp lý.

### Bài 14 — Scope của `concatMap`

Ứng dụng có hai draft độc lập, draft-1 cần tuần tự A→C và draft-2 cần thực hiện B không phụ thuộc. Một `concatMap` toàn Effect xử lý A→B→C. Lợi/hại là gì? Phác thảo chính sách queue **theo draft ID** và vấn đề cleanup cần lưu ý.

### Bài 15 — Test `switchMap` bằng HTTP

Với `provideMockActions` và `HttpTestingController`:

1. Dispatch `searchRequested('ghế', 'r1')`.
2. Bắt GET đầu tiên nhưng chưa flush.
3. Dispatch `searchRequested('bàn', 'r2')`.
4. Assert `oldGet.cancelled===true`.
5. Flush GET thứ hai, kiểm tra chỉ có `SearchSucceeded(r2)`.

Vì sao không gọi `oldGet.flush(...)` ở bước cuối?

### Bài 16 — Test `concatMap` bằng HTTP

Dispatch `SaveRequested(A)`, giữ PATCH A đang chờ; dispatch `SaveRequested(B)`. Viết các assertion chứng minh **PATCH B chưa được tạo** trước khi A hoàn thành, và **xuất hiện sau** khi flush A. Thử lại trường hợp A lỗi 503.

### Bài 17 — Test `mergeMap` với ba slot

Dispatch prefetch cho p-1, p-2, p-3, p-4. Dùng `mergeMap(..., 3)`. Hãy kiểm tra p-4 chưa có GET khi ba request đầu còn chờ; sau khi p-2 hoàn thành, p-4 bắt đầu. Nếu p-4 trả trước p-1, action success cần bảo toàn thông tin nào?

### Bài 18 — Test `exhaustMap` với Started

Subscribe `checkout$`, dispatch `c1`, sau đó `c2` khi HTTP c1 chưa hoàn thành. Hãy kiểm tra không có POST c2 và không có `CheckoutStarted(c2)`. Flush c1, gửi `c3`; kiểm tra c3 được nhận.

### Bài 19 — Kết hợp Signals, Store và Effects

Một component dùng `store.selectSignal(selectSearchItems)` và nhập query bằng input event. Hãy chỉ ra:

- Ai sở hữu state hiện hành?
- Ai sở hữu HTTP subscription?
- Những field nào là derived selector, không cần một writable Signal thứ hai?
- Khi dùng `debounceTime`, kết quả query cũ có thể còn xuất hiện trong khoảng chờ không?

### Bài 20 — Chọn policy cho autosave

Hai nhóm sản phẩm yêu cầu autosave khác nhau:

- **Nhóm A:** Mọi lệnh chỉnh sửa là một sự kiện cần ghi lại theo thứ tự.
- **Nhóm B:** Chỉ quan tâm snapshot cuối, có thể bỏ trạng thái trung gian.

Hãy đề xuất policy cho mỗi nhóm và giải thích vì sao dù ở nhóm B, `switchMap` trên PATCH **không tự bảo đảm** server chỉ commit snapshot cuối.

### Bài 21 — Kết quả GET bị cache cũ

Một Effect dùng `switchMap` GET chi tiết, nhưng repository trả Observable `shareReplay(1)` đã complete cho cùng product. Sau PATCH thành công, điều gì sẽ xảy ra nếu không invalidate cache key? Cần thêm cơ chế nào để active view nhận dữ liệu mới?

### Bài 22 — Action “Success” không hợp lệ

Reducer cập nhật `saving=true` với `CheckoutRequested`, trong khi Effect dùng `exhaustMap` và bỏ request thứ hai. Hãy mô tả state sai có thể xuất hiện và sửa bằng `CheckoutStarted`/`Succeeded`/`Failed`. Nếu có nhiều cartId phải xử lý song song, model Store cần thay đổi thế nào?

### Bài 23 — Không gọi `switchMap` cho mọi trường hợp

Một đội phát triển có guideline “mọi HTTP trong Effect bắt buộc dùng `switchMap` vì đây là toán tử mới nhất”. Hãy phản biện bằng ít nhất ba ví dụ có mất command hoặc sai nghiệp vụ, và nêu cách chọn toán tử theo action semantics.

### Bài 24 — Viết checklist review

Viết checklist ngắn để review một Effect có HTTP: action intent, concurrency scope, cancellation semantics, error isolation, request key/version, idempotency, Store state, security, test request count và teardown.

## 21. Hướng dẫn đáp án và giải thích

<details>
<summary>Mở gợi ý đáp án cho 24 bài tập</summary>

**Bài 1.** Search latest-only → `switchMap`: B thay A. Workflow bắt buộc đầy đủ và đúng thứ tự → `concatMap`: B chờ A. Prefetch độc lập → `mergeMap`: A/B chạy song song; kết quả có thể đảo. Chống click trùng trong một task → `exhaustMap`: B bị bỏ khi A active.

**Bài 2.** Với outer `-a-b------|` và inner `---x|`: `switchMap` cho `------b---|`; `concatMap` cho `----a---b-|`; `mergeMap` cho `----a-b---|`; `exhaustMap` cho `----a-----|`. Khác nhau ở hủy, xếp hàng, song song hoặc bỏ inner mới.

**Bài 3.** Đặt GET theo route key dưới `switchMap`, khi key B phát thì unsubscribe GET A. Response A không được cập nhật view qua pipeline đã hủy. Khi có nhiều nguồn success action hoặc Store có thể nhận kết quả khác ngoài Effect này, gắn requestId/key và chỉ nhận kết quả khớp state hiện hành.

**Bài 4.** `switchMap` hủy subscription PATCH A khi B đến, dù server có thể vẫn xử lý A. Dùng `concatMap(action => http.patch(...).pipe(map(success), catchError(failure)))` nếu hai command phải được thử tuần tự. Backend vẫn cần revision/ACK khi có nhiều editor.

**Bài 5.** `catchError` ngoài có thể làm outer pipeline bị thay và complete, làm mất hành vi queue mong muốn. Đặt `catchError` **trong `http.patch(...).pipe(...)`**, trả `of(SaveFailed(A))` để inner A complete, sau đó `concatMap` bắt đầu B.

**Bài 6.** Không gán kết quả theo thứ tự dispatch hay vị trí mảng tùy ý: response p-2 đến trước phải cập nhật **entity p-2**. Action success cần `productId` và DTO có ID/phiên bản; reducer keyed cập nhật đúng dictionary entry.

**Bài 7.** Với concurrency=2, A/B chạy trước, C/D **chờ**, không bị bỏ. Khi A hoặc B complete, action tiếp theo chiếm slot. Nếu A không bao giờ complete, slot A bị chiếm mãi; còn một slot có thể tiến nhưng throughput giảm và queue có thể tích lũy.

**Bài 8.** Chỉ click đầu tạo HTTP khi inner còn active. Click thứ hai bị `exhaustMap` bỏ, không nên phát `CheckoutStarted` cho nó. `Requested` diễn tả intent user, `Started` chỉ phát khi Effect thực sự nhận task.

**Bài 9.** `exhaustMap` toàn Effect bỏ checkout của cart-2 khi cart-1 active, dù nghiệp vụ có thể yêu cầu cả hai. Có thể chọn `mergeMap` cho hai command độc lập (giới hạn concurrency), `concatMap` nếu bắt buộc tuần tự, hoặc tạo owner/queue theo cart ID.

**Bài 10.** Không. Sau khi inner hoàn thành hoặc error, `exhaustMap` có thể nhận retry. Server cần idempotency key ổn định cho **cùng logical checkout**, lưu và trả lại ACK/result khi nhận retry trùng, bảo vệ payload tương ứng và hỗ trợ tra cứu trạng thái khi timeout.

**Bài 11.** `finalize` chạy cả khi complete, error hoặc unsubscribe/cancel. Nếu dispatch Success trong finalize, một request đã bị hủy hoặc lỗi cũng bị báo thành công. `CheckoutSucceeded` chỉ nên được phát từ **HTTP response/ACK thành công**, chẳng hạn `map(reply => checkoutSucceeded({..., receiptId:reply.receiptId}))`.

**Bài 12.** B giữ outer stream: xử lý error **bên trong** GET inner. A có thể thay toàn bộ stream bằng `of(failedAction)` và complete. Với Effect thực, cần map response thành `SearchSucceeded({query,requestId,items})` và error thành `SearchFailed({query,requestId,message})`, không chỉ phát nguyên response.

**Bài 13.** Có, `switchMap` toàn Effect hủy inner A khi B đến dù khác ô. Chỉ thêm scope ID vào action **không đủ**, cần phân chia pipeline/Effect theo scope hoặc owner per search, và Store keyed theo scope. Với `groupBy`, phải xử lý cleanup/duration để không leak.

**Bài 14.** `concatMap` toàn Effect giữ thứ tự A→B→C nhưng làm draft-2 chờ không cần thiết. Queue theo `draftId` cho A→C và B độc lập, cần ranh giới dispose, giới hạn số nhóm, cleanup khi logout/feature end, và backend concurrency/version khi có nhiều client.

**Bài 15.** `HttpTestingController` dùng `oldGet.cancelled` xác nhận GET A bị unsubscribe. Sau B flush, chỉ cần `SearchSucceeded(r2)`. Không gọi `oldGet.flush(...)` vì request đã cancel; test backend giả không cho flush một `TestRequest` đã bị hủy.

**Bài 16.** Bắt `first=http.expectOne(PATCH A)`; dispatch B; assert `http.expectNone(PATCH B)`; flush A; bắt PATCH B; flush B; kiểm tra Success(A), Success(B) theo thứ tự. Khi A lỗi 503, inner `catchError` phát Failure(A), B vẫn được bắt bằng `expectOne`.

**Bài 17.** Bắt ba GET p-1,p-2,p-3; assert `expectNone(p-4)`; flush p-2; bắt p-4; flush p-4, p-1, p-3 tùy thứ tự. Action success luôn có `productId` để reducer cập nhật đúng entity, không dựa vào thứ tự response.

**Bài 18.** `checkout$` phát Started(c1) rồi chờ HTTP. Dispatch c2 không làm phát thêm Started/POST. Flush c1 để inner complete; dispatch c3 sẽ được nhận, tạo Started(c3) và POST tương ứng. Test cần kiểm tra cả **request count** và **output action types/commandId**.

**Bài 19.** Store là nguồn của `SearchState`; Effect sở hữu HTTP subscription; component đọc `selectSearchItems`/`selectSearchState` qua `selectSignal`. Không copy items sang writable Signal mới. Trong thời gian debounce, query input mới chưa dispatch nên success query cũ có thể đến; cần phân biệt draft query với request query trong UI.

**Bài 20.** Nhóm A cần `concatMap`/queue theo key, ACK và policy khi offline. Nhóm B có thể debounce/coalesce snapshot trước khi gửi, nhưng hủy subscription PATCH bằng `switchMap` không chứng minh server chưa commit snapshot cũ. Có thể cần revision/If-Match, sequence và server-side reconciliation.

**Bài 21.** Nếu cache giữ GET đã complete và chưa invalidated, Effect subscribe lại có thể nhận **giá trị cũ từ cache** ngay. Cần invalidate key sau mutation success, phát tín hiệu tới active watchers/refetch và có policy TTL/revision phù hợp; `switchMap` chỉ thay nguồn, không tự làm cache “mới”.

**Bài 22.** Requested(c2) bị bỏ nhưng reducer vẫn đặt `saving=true` hoặc ghi `commandId=c2`, trong khi thực tế chỉ c1 đang chạy. Hãy cập nhật phase trên `CheckoutStarted(c1)` và chốt Success/Failure đúng commandId. Nếu nhiều cart chạy độc lập, Store phải keyed theo cart/command và Effect phân vùng concurrency thích hợp.

**Bài 23.** `switchMap` sai cho (1) lưu mọi edit theo thứ tự, (2) checkout không được bỏ command, (3) prefetch nhiều product độc lập cần mọi kết quả. Lựa chọn thay thế là `concatMap`, `exhaustMap` có điều kiện hoặc `mergeMap`, kèm idempotency/ACK/scope. Chọn theo “B đến lúc A chạy thì A có còn phải xử lý?”.

**Bài 24.** Một checklist hợp lý: hành động biểu diễn gì; B có được bỏ không; phạm vi là toàn Effect hay per key; inner có complete không; error có được catch trong inner không; action kết quả có requestId/entityId/version không; POST có idempotency/ACK không; Store có state Requested/Started/Success/Failure đúng không; data payload có plain/không nhạy cảm không; có test marble, cancellation, số request, queue, teardown và lỗi không làm chết outer không.

</details>

## 22. Checklist review NgRx Effect

1. **Ý nghĩa action:** Tên action biểu diễn **ý định**, **đã được nhận xử lý** hay **server đã xác nhận**? Có nhầm Requested với Succeeded không?
2. **Quan hệ A/B:** Nếu action B đến khi A active, A có bị coi lỗi thời, phải hoàn tất, có thể chạy song song hay B là click dư?
3. **Lựa chọn flattening:** `switchMap`, `concatMap`, `mergeMap`, `exhaustMap` đã khớp quan hệ A/B chưa?
4. **Phạm vi:** Operator xử lý tất cả action trong Effect hay cần phân vùng theo user/tenant/draftId/cartId/searchScope?
5. **Lỗi:** `catchError` có nằm ở inner để outer tiếp tục? Error action có plain message/status/code và không chứa `HttpErrorResponse` runtime không?
6. **Lifecycle:** Inner có complete không? Nếu không, queue hoặc exhaust có thể kẹt? Effect sống theo feature/root hay component?
7. **GET latest-only:** `switchMap` có hủy GET cũ và reducer guard theo requestId/key để tránh stale result từ nguồn khác không?
8. **Writes:** PATCH/POST có ACK, revision/conflict handling, idempotency key và chính sách retry an toàn chưa?
9. **Concurrency limit:** `mergeMap` có giới hạn số request phù hợp; `concatMap` có thể backlog; `exhaustMap` có đang bỏ những command không được phép bỏ?
10. **State UI:** Có phân biệt queued/started/succeeded/failed nếu nghiệp vụ cần? Click bị exhaust bỏ có làm UI báo sai phase không?
11. **Store:** Action success chứa entity/request key và reducer cập nhật immutable đúng object? Có state source trùng giữa Store và local writable Signals không?
12. **Cache:** Có nhu cầu chia sẻ GET theo key, invalidation sau mutation và refresh watcher đang mở không? Đừng nhầm `switchMap` với cache.
13. **Auth và bảo mật:** Backend kiểm tra quyền; logout/đổi tenant dừng hoặc loại response phiên cũ; actions không đưa secret vào DevTools/logging.
14. **Test thời gian:** Có marble test chứng minh cancellation/queue/concurrency/drop đúng kịch bản A/B không?
15. **Test HTTP:** `HttpTestingController` xác nhận request bắt đầu khi nào, có bị cancel không, có bao nhiêu request, và result/failure action tương ứng không?
16. **Tác vụ quan trọng:** Nếu view đóng, reload/offline hoặc nhiều tab, có cần durable queue/ACK/server dedup thay vì chỉ trông vào một toán tử trong RAM không?

## 23. Tổng kết

**Chọn `switchMap`, `concatMap`, `mergeMap` và `exhaustMap` theo ý nghĩa action** là quyết định về **độ mới, thứ tự, song song và quyền bỏ qua công việc**. Với NgRx Effects, hãy bắt đầu bằng câu hỏi: *“Nếu B đến khi A đang chạy, A và B cần được xử lý thế nào?”* — sau đó chọn toán tử, xác định phạm vi concurrency và viết test chứng minh hành vi đó.

Trong hệ thống Angular phản ứng, **Effects/RxJS** sở hữu I/O và chính sách subscription; **reducers/NgRx Store** lưu state immutable và xác nhận result action theo key/phiên bản; **selectors/Signals** dẫn xuất trạng thái cho UI. `switchMap` không cam kết rollback request đã gửi, `concatMap` không thay thế durable queue, `mergeMap` không tự đảm bảo thứ tự hay dedup, và `exhaustMap` không thay server idempotency. Khi mỗi action có hợp đồng **Requested → Started/Queued → Success/Failure** phù hợp, cùng kiểm thử marble, HTTP và bất biến state, ứng dụng có thể tránh hủy nhầm command, xử lý kết quả lỗi thời và giữ luồng sự kiện nhất quán.
