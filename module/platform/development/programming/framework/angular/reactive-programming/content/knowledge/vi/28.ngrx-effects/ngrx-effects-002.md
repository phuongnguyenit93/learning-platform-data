# Lọc action bằng ofType và ánh xạ thành công việc bất đồng bộ

> **Chương:** NgRx Effects  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Trong Angular, một nút bấm có thể tạo action; action đó khiến ứng dụng gọi HTTP, lắng nghe socket, lưu bản nháp hoặc tải tài nguyên. **NgRx Effects** là nơi điều phối những side effects như vậy mà không đưa HTTP vào reducer hay template. Hai bước nền tảng là **lọc đúng loại action bằng `ofType`** và **biến action đã chọn thành một công việc bất đồng bộ có kết quả rõ ràng**.

Một luồng tìm kiếm thường có dạng:

~~~text
Người dùng nhập "angular"
  → [Search] Requested { query, requestId }
  → ofType(searchRequested) chọn action
  → switchMap gọi HTTP GET
  → [Search API] Succeeded { requestId, products }
     hoặc [Search API] Failed { requestId, message }
  → reducer cập nhật state nếu response thuộc request hiện hành
  → selector / Signal / template hiển thị
~~~

Không phải mỗi action đều cần HTTP, và không phải mỗi HTTP đều có cùng chính sách hủy. Bài này tập trung vào ranh giới **action → Effect → async work → result action**, đặc biệt là điều gì xảy ra khi action đến nhanh, request lỗi, hoặc result của tác vụ cũ đến muộn.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích vai trò của `Actions`, `ofType`, `createEffect`, reducer, selectors và API service.
2. Viết `ofType(actionCreator)` có type safety, phân biệt lọc theo **loại action** với kiểm tra payload/ngữ cảnh.
3. Dùng `map` và higher-order mapping như `switchMap`, `concatMap`, `mergeMap`, `exhaustMap` đúng vai trò.
4. Thiết kế action yêu cầu, thành công, lỗi và trạng thái chưa xác định theo nguồn chứng cứ thực sự.
5. Giữ outer action stream sống sau lỗi HTTP bằng vị trí `catchError` thích hợp.
6. Hủy tác vụ tìm kiếm cũ khi có query mới **hoặc khi người dùng xóa query**, và chặn result cũ bằng `requestId`.
7. Phân biệt unsubscribe phía client với hủy hoặc rollback thao tác ghi trên server.
8. Tạo ViewModel từ selectors/Signals mà không dispatch các action chỉ để bật loading, xóa lỗi hay tính lại count.
9. Kiểm thử Effect và reducer bằng TestScheduler, mock Actions, HttpTestingController và assertions về request count/cancellation.

## 1. Effects nằm ở đâu trong kiến trúc?

NgRx thường tách nhiệm vụ:

| Thành phần | Trách nhiệm | Không nên làm |
| --- | --- | --- |
| **Component / FormControl** | Nhận tương tác, đọc state, dispatch intent | Gọi HTTP và tự sửa Store bằng nhiều setter actions |
| **Action** | Mô tả intent hoặc event có nghĩa, mang payload | Chứa Observable/DOM event/đối tượng mutable không cần thiết |
| **Reducer** | Đồng bộ: `state + action → state mới`, thuần và immutable | Gọi HTTP, router, toast, timer |
| **Effect** | Quan sát action, phối hợp công việc bên ngoài và phát action kết quả | Tự mutate state; suy success từ request vừa gửi |
| **API service** | HTTP adapter, endpoint, serialization, typed responses | Quyết định template hiển thị spinner nào |
| **Selector / Signal ViewModel** | Tính giá trị dẫn xuất để render | Dispatch action hoặc gọi HTTP mỗi lần tính lại |

~~~mermaid
flowchart LR
    UI["Component / Form"] -->|"dispatch Requested"| A["Actions stream"]
    A -->|"ofType"| E["NgRx Effect"]
    E -->|"switchMap / concatMap / ... "| API["HTTP / WebSocket service"]
    API -->|"result"| E
    E -->|"Succeeded / Failed"| A
    A --> R["Reducer"]
    R --> S["Store state"]
    S --> SEL["Selector / Signal"]
    SEL --> UI
~~~

Sơ đồ chỉ ranh giới trách nhiệm, không nói reducers chạy sau Effects. Trong cách vận hành NgRx Store tiêu chuẩn, action được xử lý bởi reducer và Effect quan sát luồng action sau khi state được giảm; khi Effect cần state mới, vẫn phải dùng selector đúng scope và kiểm tra điều kiện chấp nhận.

### 1.1. Một click không tự đồng nghĩa thành công

~~~ts
save(): void {
  this.store.dispatch(profileSaveRequested({ draft: this.draft() }));
  // Không dispatch profileSaveSucceeded ở đây!
}
~~~

`Requested` là **ý định**. `Succeeded` là **bằng chứng đã có kết quả** từ API hoặc domain source. Nếu HTTP timeout sau khi gửi một PUT, có thể không biết server đã ghi hay chưa; không được tự suy đó là success hay failure chắc chắn.

### 1.2. Effect không phải “reducer bất đồng bộ”

Reducer có thể đồng bộ chuyển state `idle → loading` khi nhận `searchRequested`. Effect không cần phát một action `setLoading(true)` riêng. Khi HTTP phát kết quả, Effect dispatch `searchSucceeded` hoặc `searchFailed`; reducer chuyển sang phase tương ứng.

**Điểm phân biệt:** reducer là hàm quyết định state; Effect là pipeline RxJS điều phối thế giới bên ngoài.

## 2. `Actions` và `ofType`: chọn đúng sự kiện đầu vào

Trong NgRx, `Actions` là một Observable các action được dispatch. Effect thường inject `Actions` rồi lọc theo loại:

~~~ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { map } from 'rxjs';

@Injectable()
export class ExampleEffects {
  private readonly actions$ = inject(Actions);

  readonly example$ = createEffect(() =>
    this.actions$.pipe(
      ofType(searchRequested),
      map(action => searchObserved({
        query: action.query
      }))
    )
  );
}
~~~

Đây là **mảnh minh họa**: `searchRequested` và `searchObserved` được giả định đã có action creators. Cách `map` trên không gọi HTTP; nó chỉ tạo một action đồng bộ khác. Trong thực tế, phát `searchObserved` chỉ để lặp lại cùng intent thường **không cần**; phần dưới sẽ thay bằng request HTTP thật sự.

### 2.1. `ofType` lọc theo `action.type`

~~~ts
import { createAction, props } from '@ngrx/store';

export const searchRequested = createAction(
  '[Products Page] Search Requested',
  props<{ query: string; requestId: string }>()
);

export const searchCleared = createAction(
  '[Products Page] Search Cleared'
);
~~~

`ofType(searchRequested)` chỉ cho phép action có đúng type của `searchRequested` đi tiếp. Các action không khớp bị bỏ khỏi **pipeline Effect này**; chúng không bị xóa khỏi Store và vẫn có thể được reducer/Effect khác xử lý.

Về logic lọc, ý tưởng gần giống:

~~~ts
const matched = action.type === searchRequested.type;
~~~

Nhưng dùng action creator trong `ofType` còn giúp TypeScript **thu hẹp type** của action phát ra, biết action đó có `query` và `requestId`.

### 2.2. Lọc nhiều loại action

~~~ts
this.actions$.pipe(
  ofType(searchRequested, searchCleared),
  // Action có thể là một trong hai loại,
  // cần phân nhánh nếu đọc payload đặc thù.
);
~~~

Đây là cách phù hợp khi cả **query mới** và **xóa query** đều phải ảnh hưởng tới cùng một request pipeline, chẳng hạn đều khiến request trước đó bị unsubscribe.

### 2.3. `ofType` không kiểm tra tính đúng đắn của payload

`ofType(searchRequested)` vẫn cho phép:

~~~ts
searchRequested({ query: '   ', requestId: '' })
~~~

vì type khớp. Nếu pipeline cần query không rỗng hoặc request ID hợp lệ, phải có policy ở handler, reducer hoặc lớp kiểm tra riêng:

~~~ts
this.actions$.pipe(
  ofType(searchRequested),
  filter(action =>
    action.query.trim().length > 0 &&
    action.requestId.trim().length > 0
  )
);
~~~

**Không đồng nhất action type matching với validation, authorization hay admission.** Với request từ UI không đáng tin cậy, backend vẫn phải kiểm tra các ràng buộc bảo mật và dữ liệu.

### 2.4. Dùng action creator thay vì chuỗi type rải rác

~~~ts
// Thường nên dùng action creator:
ofType(searchRequested)

// NgRx cũng cho lọc theo type string trong một số API,
// nhưng dễ mất thu hẹp kiểu nếu dùng chuỗi tùy ý.
ofType('[Products Page] Search Requested')
~~~

Action creator giúp thống nhất tên action, payload types và refactor. Type string vẫn hữu ích cho tương thích hoặc integration đặc biệt, nhưng không nên tạo nhiều bản sao tên action trong code ứng dụng.

### 2.5. `ofType` chỉ chọn *khi nào*, operator phía sau quyết định *làm gì*

~~~ts
this.actions$.pipe(
  ofType(searchRequested),  // chọn intent
  switchMap(action =>       // chọn concurrency, chuyển intent thành work
    this.api.search(action.query).pipe(
      map(products =>
        searchSucceeded({
          query: action.query,
          requestId: action.requestId,
          products
        })
      )
    )
  )
);
~~~

Trong đoạn này, `ofType` **không tự gọi HTTP** và `switchMap` **không tự biết đó là tìm kiếm**. Hành vi đúng được tạo bởi hợp đồng action, API service và lựa chọn operator.

## 3. `map` khác `switchMap`: dữ liệu đồng bộ và công việc bất đồng bộ

Một nhầm lẫn phổ biến là dùng `map` để tạo Observable lồng Observable:

~~~ts
// Anti-pattern: mỗi emission trở thành một Observable,
// Effect không nhận kết quả của HTTP mà nhận "hộp Observable".
this.actions$.pipe(
  ofType(searchRequested),
  map(action => this.api.search(action.query))
);
~~~

Kiểu khái niệm của dòng trên là:

~~~text
Actions: Observable<SearchRequested>
   map(action => api.search(...))
Result: Observable<Observable<Product[]>>
~~~

Một Effect có `dispatch:true` mặc định cần phát **action object** (sau khi HTTP hoàn tất/phát dữ liệu), không phải một `Observable<Product[]>` lồng bên trong. Muốn chuyển từ action sang một Observable mới và **gộp các emission bên trong** vào output, cần flattening operator:

~~~ts
this.actions$.pipe(
  ofType(searchRequested),
  switchMap(action =>
    this.api.search(action.query).pipe(
      map(products => searchSucceeded({
        requestId: action.requestId,
        query: action.query,
        products
      }))
    )
  )
);
~~~

Ở đây có **hai cấp ánh xạ**:

1. `switchMap`: từ action → Observable HTTP, quản lý subscription của các HTTP cạnh tranh.
2. `map` bên trong: từ dữ liệu `Product[]` → action `Search Succeeded`.

### 3.1. Một ví dụ không cần async

Nếu event chỉ cần được biến thành dữ liệu dẫn xuất cho một Observable cục bộ:

~~~ts
const upperCaseQuery$ = query$.pipe(
  map(query => query.trim().toUpperCase())
);
~~~

Không dùng `switchMap` vì mapper trả **string**, không trả Observable mới. Trong NgRx, nếu phép tính này chính là cập nhật state đồng bộ, **reducer hoặc selector** có thể còn đúng chỗ hơn một Effect phát action phụ.

### 3.2. Một ví dụ cần flattening

~~~ts
const products$ = query$.pipe(
  switchMap(query => api.search(query))
);
~~~

`api.search(query)` trả Observable, nên cần operator quyết định việc xử lý **nhiều query gần nhau**. Với tìm kiếm latest wins, `switchMap` hợp lý; với lệnh ghi cần xử lý tuần tự, có thể cần `concatMap`.

### 3.3. `subscribe` lồng bên trong Effect không phải mặc định tốt

~~~ts
// Anti-pattern: subscribe tự quản lý bên trong pipeline.
readonly search$ = createEffect(() =>
  this.actions$.pipe(
    ofType(searchRequested),
    tap(action => {
      this.api.search(action.query).subscribe(products => {
        this.store.dispatch(searchSucceeded({
          requestId: action.requestId,
          query: action.query,
          products
        }));
      });
    })
  ),
  { dispatch: false }
);
~~~

Đoạn này tạo subscription thủ công cho mỗi request; khó kiểm soát hủy yêu cầu cũ, error/complete và lifetime của HTTP. Viết dưới dạng `switchMap(...map(...))` làm **cancellation và error boundary hiện rõ ngay trong operator chain**.

### 3.4. Cold Observable và số lần thực thi

Angular `HttpClient` trả Observable **cold**: mỗi subscription thường kích hoạt một request HTTP mới. Nếu cùng một intent bị xử lý bởi hai Effects đều gọi cùng endpoint, hoặc code tự subscribe hai lần mà không chia sẻ nguồn đúng cách, có thể có **hai request**.

Không coi `ofType` là cơ chế chống trùng. Nó chỉ lọc loại action; chống double-submit cần UI guard, state admission, flattening policy, correlation và có khi cả idempotency trên backend.

## 4. Thiết kế actions và state cho một luồng tìm kiếm

Chúng ta xây một màn hình tìm sản phẩm với các yêu cầu:

- Người dùng nhập chuỗi tìm kiếm vào FormControl.
- Chỉ phát yêu cầu khi query đã trim và qua debounce.
- Khi query A đang tải mà người dùng chuyển sang B, kết quả A không được hiển thị.
- Khi người dùng xóa query, **GET đang chạy bị hủy ở client**; trạng thái về idle.
- Mỗi yêu cầu có `requestId` để reducer có thể bỏ result không còn hiện hành, kể cả khi đến từ một nguồn phụ hoặc replay.
- HTTP success trả mảng rỗng là **success-empty**, không phải error.
- HTTP lỗi khiến state thành error nhưng người dùng vẫn có thể tìm lại.
- Không dispatch riêng action `Set Loading True`, `Clear Error`, `Set Count`.

### 4.1. Model và action creators

~~~ts
// product-search.actions.ts
import { createAction, props } from '@ngrx/store';

export interface Product {
  id: string;
  name: string;
  priceCents: number;
}

export const searchRequested = createAction(
  '[Products Page] Search Requested',
  props<{ query: string; requestId: string }>()
);

export const searchCleared = createAction(
  '[Products Page] Search Cleared'
);

export const searchSucceeded = createAction(
  '[Products API] Search Succeeded',
  props<{
    query: string;
    requestId: string;
    products: readonly Product[];
  }>()
);

export const searchFailed = createAction(
  '[Products API] Search Failed',
  props<{
    query: string;
    requestId: string;
    message: string;
  }>()
);
~~~

`searchRequested` diễn tả một truy vấn có chủ đích; `searchCleared` là sự kiện độc lập có thể làm dừng pipeline; hai event kết quả đến từ API. Một search result từ server **không được** biến thành `searchSucceeded` trước khi HTTP thật sự trả lời.

### 4.2. Discriminated union cho SearchState

~~~ts
// product-search.reducer.ts
export type ProductSearchState =
  | { kind: 'idle' }
  | {
      kind: 'loading';
      query: string;
      requestId: string;
    }
  | {
      kind: 'success';
      query: string;
      requestId: string;
      products: readonly Product[];
    }
  | {
      kind: 'error';
      query: string;
      requestId: string;
      message: string;
    };

export const initialProductSearchState: ProductSearchState = {
  kind: 'idle'
};
~~~

State này ngăn các tổ hợp như `isLoading=true` nhưng `errorMessage` vẫn là lỗi cũ hoặc `isSuccess=true` cùng `isError=true`. Template sẽ xử lý phase bằng `kind`.

### 4.3. Reducer: action mới quyết định state ngay lập tức

~~~ts
import { createReducer, on } from '@ngrx/store';

export const productSearchReducer = createReducer(
  initialProductSearchState,

  on(searchRequested, (
    state,
    { query, requestId }
  ): ProductSearchState => {
    const normalized = query.trim();
    if (!normalized || !requestId.trim()) {
      return state;
    }

    return {
      kind: 'loading',
      query: normalized,
      requestId
    };
  }),

  on(searchCleared, (): ProductSearchState =>
    ({ kind: 'idle' })
  ),

  on(searchSucceeded, (
    state,
    { query, requestId, products }
  ): ProductSearchState => {
    if (state.kind !== 'loading' ||
        state.requestId !== requestId ||
        state.query !== query.trim()) {
      return state;
    }

    return {
      kind: 'success',
      query: state.query,
      requestId,
      products: [...products]
    };
  }),

  on(searchFailed, (
    state,
    { query, requestId, message }
  ): ProductSearchState => {
    if (state.kind !== 'loading' ||
        state.requestId !== requestId ||
        state.query !== query.trim()) {
      return state;
    }

    return {
      kind: 'error',
      query: state.query,
      requestId,
      message
    };
  })
);
~~~

Một `Search Requested` đủ để đặt `loading` và loại bỏ error cũ **trong cùng transition**. Một `Search Cleared` đủ để về idle. Result phải khớp query và `requestId` đang chờ; action đến muộn trả lại **state cũ**, không ghi đè.

`products: [...products]` tạo mảng riêng để không giữ một reference có thể bị mutate bên ngoài. Với object Product nested, code production có thể cần DTO validation/immutable policy sâu hơn.

### 4.4. Giải thích vì sao cần cả `switchMap` và guard reducer

`switchMap` bảo vệ **một pipeline Effect**: query mới unsubscribe inner cũ. Nhưng không bảo đảm mọi nơi khác trong app chỉ có một nguồn result; có thể một adapter khác dispatch result từ cache, retry layer hoặc replay. Guard `requestId` trong reducer giúp state vẫn **không nhận event không đúng operation hiện hành**.

Hai cơ chế bổ sung nhau:

| Bảo vệ | Tầng | Điều kiểm soát |
| --- | --- | --- |
| `switchMap` | RxJS Effect | Subscription HTTP cũ không còn phát kết quả vào pipeline này |
| `requestId` guard | Pure reducer | Bất kỳ result action sai operation nào cũng không đổi state |
| Backend | Server | Authorization, dữ liệu sản phẩm và hạn chế request thật |

## 5. API service và Effect hoàn chỉnh

### 5.1. Service trả Observable, không dispatch Store

~~~ts
// product-search.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ProductSearchApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<Product[]> {
    return this.http.get<Product[]>('/api/products', {
      params: { q: query }
    });
  }
}
~~~

API adapter chịu trách nhiệm endpoint, method, params và DTO. Nó **không** biết khi nào spinner bật hoặc action nào nên dispatch. Code này minh họa API trả thẳng mảng sản phẩm; nếu API trả phân trang, lỗi validation hay metadata, cần model tương ứng thay vì ép kiểu mảng.

### 5.2. Effect: `ofType` chọn intent, `switchMap` gọi GET

~~~ts
// product-search.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError,
  EMPTY,
  map,
  of,
  switchMap
} from 'rxjs';

function searchErrorMessage(_error: unknown): string {
  // Không đưa nguyên thông tin backend nhạy cảm ra giao diện.
  return 'Không tải được sản phẩm. Vui lòng thử lại.';
}

@Injectable()
export class ProductSearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(ProductSearchApi);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(searchRequested, searchCleared),

      switchMap(action => {
        if (action.type === searchCleared.type) {
          // EMPTY hoàn thành inner ngay, nhưng switchMap đã
          // unsubscribe HTTP đang chạy trước khi vào nhánh này.
          return EMPTY;
        }

        const query = action.query.trim();
        const requestId = action.requestId;
        if (!query || !requestId.trim()) return EMPTY;

        return this.api.search(query).pipe(
          map(products =>
            searchSucceeded({
              query,
              requestId,
              products
            })
          ),
          catchError((error: unknown) =>
            of(searchFailed({
              query,
              requestId,
              message: searchErrorMessage(error)
            }))
          )
        );
      })
    )
  );
}
~~~

**Đây là lõi bài học:**

1. `Actions` phát các action của ứng dụng.
2. `ofType(searchRequested, searchCleared)` chỉ nhận hai loại liên quan tới search.
3. `switchMap` thay subscription cũ khi có **bất kỳ action nào trong hai loại**.
4. Nếu query bị xóa, inner mới là `EMPTY`; HTTP cũ đã bị unsubscribe, không phát `Succeeded` vào Effect này.
5. Nếu có query hợp lệ, Effect gọi `api.search(query)`.
6. Response được `map` thành `Search Succeeded`; lỗi HTTP được `catchError` trong inner thành `Search Failed`.
7. Reducer xác nhận result khớp `requestId` hiện hành trước khi cập nhật state.

### 5.3. Lỗi tinh vi: chỉ nghe `searchRequested` thì không hủy khi xóa

Nếu Effect viết:

~~~ts
this.actions$.pipe(
  ofType(searchRequested),
  switchMap(action => this.api.search(action.query))
);
~~~

và handler khi query rỗng **chỉ dispatch `searchCleared`**, thì `searchCleared` không đi qua Effect. Không có emission mới vào `switchMap`, nên HTTP cũ **không bị unsubscribe chỉ vì reducer đã về idle**.

Reducer guard request ID có thể vẫn chặn result cũ ghi vào state, nhưng HTTP tiếp tục tiêu tốn tài nguyên không cần thiết. Nghe cả `searchCleared` trong cùng pipeline là cách rõ ràng để thể hiện policy “query trống thì dừng việc tìm kiếm hiện tại”.

### 5.4. Vị trí `catchError` giữ Effect tiếp tục hoạt động

Với mã đúng:

~~~ts
this.actions$.pipe(
  ofType(searchRequested),
  switchMap(action =>
    this.api.search(action.query).pipe(
      map(products => searchSucceeded({
        query: action.query,
        requestId: action.requestId,
        products
      })),
      catchError(() => of(searchFailed({
        query: action.query,
        requestId: action.requestId,
        message: 'Không tìm kiếm được.'
      })))
    )
  )
);
~~~

HTTP inner có thể error, nhưng `catchError` thay **inner** bằng một action lỗi rồi hoàn tất inner đó. **Outer Actions stream vẫn sống** và có thể xử lý query tiếp theo.

Ngược lại:

~~~ts
// Anti-pattern: một HTTP error có thể khiến cả effect stream
// chuyển sang Observable thay thế rồi hoàn tất.
this.actions$.pipe(
  ofType(searchRequested),
  switchMap(action => this.api.search(action.query)),
  catchError(() => of(searchFailed({
    query: '?',
    requestId: '?',
    message: 'Lỗi.'
  })))
);
~~~

Sau khi stream bị thay bằng một `of(...)` rồi complete, những action mới sẽ không tiếp tục đi qua **chính pipeline RxJS này**. NgRx có cơ chế xử lý lỗi Effects ở các cấu hình thông thường, nhưng không nên dựa vào việc tự resubscribe để khôi phục ý nghĩa và state; **bắt lỗi đúng phạm vi inner** là cách dễ kiểm chứng hơn.

### 5.5. `EMPTY` là hành vi hủy nguồn hiện hành, không phải action success

Với `searchCleared`, Effect trả `EMPTY` chứ không dispatch `searchSucceeded({products:[]})`. Query rỗng thể hiện **idle**, khác với một HTTP tìm kiếm hợp lệ trả mảng rỗng (success-empty). Reducer xử lý `searchCleared` trực tiếp; không cần Effect phát lại một action reset.

## 6. Selector và Angular component hoàn chỉnh

### 6.1. Selector biến state thành thông tin hiển thị

~~~ts
// product-search.selectors.ts
import {
  createFeatureSelector,
  createSelector
} from '@ngrx/store';

export const selectProductSearch =
  createFeatureSelector<ProductSearchState>('productSearch');

export const selectProductSearchVm = createSelector(
  selectProductSearch,
  state => ({
    kind: state.kind,
    products:
      state.kind === 'success' ? state.products : [] as readonly Product[],
    count:
      state.kind === 'success' ? state.products.length : 0,
    loading: state.kind === 'loading',
    message:
      state.kind === 'error' ? state.message :
      state.kind === 'success' && state.products.length === 0
        ? 'Không tìm thấy sản phẩm.'
        : null
  })
);
~~~

`count` và `loading` là giá trị **dẫn xuất**, không phải nguồn sự thật thứ hai. Không cần `setCount`, `setSpinnerVisible` hay `clearError` actions. Với mảng empty, `kind='success'` vẫn khác `kind='error'`.

### 6.2. Component dùng Reactive Forms để nhận query, Store để đọc kết quả

~~~ts
// product-search.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Store } from '@ngrx/store';
import {
  debounceTime,
  distinctUntilChanged,
  map,
  startWith
} from 'rxjs';

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="product-query">Tìm sản phẩm</label>
    <input id="product-query"
           type="search"
           [formControl]="queryControl" />

    @let view = vm();

    @if (view.loading) {
      <p role="status">Đang tìm kiếm...</p>
    }

    @if (view.message) {
      @if (view.kind === 'error') {
        <p role="alert">{{ view.message }}</p>
      } @else {
        <p role="status">{{ view.message }}</p>
      }
    }

    @if (view.kind === 'success') {
      <p>Có {{ view.count }} sản phẩm.</p>
      <ul>
        @for (product of view.products; track product.id) {
          <li>{{ product.name }}</li>
        }
      </ul>
    }
  `
})
export class ProductSearchComponent {
  private readonly store = inject(Store);
  private readonly destroyRef = inject(DestroyRef);
  private sequence = 0;

  readonly queryControl = new FormControl('', {
    nonNullable: true
  });

  readonly vm = this.store.selectSignal(selectProductSearchVm);

  constructor() {
    this.queryControl.valueChanges.pipe(
      startWith(this.queryControl.value),
      map(value => value.trim()),
      debounceTime(250),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(query => {
      if (!query) {
        this.store.dispatch(searchCleared());
        return;
      }

      this.store.dispatch(searchRequested({
        query,
        // ID demo chỉ duy nhất trong instance component.
        requestId: 'search-' + (++this.sequence)
      }));
    });
  }
}
~~~

**Giải thích trách nhiệm:**

- `FormControl` sở hữu giá trị người dùng đang gõ.
- `debounceTime(250)` giảm request khi user nhập liên tục; `distinctUntilChanged` bỏ truy vấn chuẩn hóa trùng nhau liên tiếp.
- `subscribe` ở đây chỉ **chuyển intent từ FormControl thành action**, không tự subscribe HTTP; `takeUntilDestroyed` cleanup subscription khi component destroy.
- `Store` sở hữu kết quả search; `vm` là Signal chỉ đọc từ memoized selector.
- `Effects` điều phối GET; `switchMap` xử lý latest wins.

**Chú ý về scope và ID:** bộ đếm `sequence` là ví dụ cho một instance. Nếu nhiều component cùng dispatch vào **cùng feature Store** hoặc state sống qua route/SSR/hydration, cần request ID đủ duy nhất theo owner/session và chính sách reset rõ. Không mặc định một bộ đếm cục bộ bảo đảm uniqueness toàn ứng dụng.

### 6.3. Điều gì xảy ra khi người dùng nhập nhanh?

Giả sử sau debounce, các action thực sự được phát như sau:

~~~text
t=0 ms:   Search Requested("ang", requestId=s1)
          Effect bắt đầu GET "ang"
t=60 ms:  Search Requested("angular", requestId=s2)
          switchMap unsubscribe GET s1
          Effect bắt đầu GET "angular"
t=130 ms: Search Succeeded(s2, products=[P1,P2])
          Reducer chuyển sang success s2
t=170 ms: Một result action s1 đến từ adapter khác
          Reducer so requestId s1 != active s2 -> bỏ
~~~

Store không được hiển thị kết quả query cũ ở bước cuối. Nếu HTTP s1 đã bị unsubscribe qua `switchMap`, Effect này bình thường không phát result s1 nữa; guard reducer vẫn là tuyến bảo vệ bổ sung với các nguồn action khác.

### 6.4. Một nuance: debounce cũng ảnh hưởng thời điểm hủy

Vì component dispatch `searchRequested` **sau debounce**, GET cũ có thể vẫn chạy trong lúc user đang gõ query mới nhưng chưa đủ 250 ms. Đó là policy hợp lý nếu UI chỉ coi query mới có hiệu lực sau debounce.

Nếu yêu cầu UX là **ngay khi input đổi phải hủy request cũ**, cần một trigger hủy riêng xuất hiện tức thì, hoặc chuyển pipeline tìm kiếm trực tiếp vào một feature service nhận `valueChanges` và debounce **sau khi hủy**. Không thể kỳ vọng `switchMap` phản ứng với DOM input chưa trở thành emission trong Actions stream.

Trong một sản phẩm có kết quả rất nhạy với query đang hiển thị, có thể chọn cách hiển thị “đang chỉnh truy vấn” riêng trong local state để không khiến kết quả cũ bị hiểu nhầm là kết quả của text vừa gõ.

### 6.5. Đăng ký Store và Effects

Ví dụ cấu hình một ứng dụng standalone:

~~~ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideEffects } from '@ngrx/effects';
import { provideStore } from '@ngrx/store';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({
      productSearch: productSearchReducer
    }),
    provideEffects(ProductSearchEffects)
  ]
};
~~~

`provideStore` đăng ký reducer dưới key `productSearch` phù hợp `createFeatureSelector('productSearch')`. `provideEffects` kích hoạt Effect để subscription với Actions được quản lý bởi NgRx. Trong ứng dụng dùng lazy feature, có thể đăng ký reducer/effects ở route/feature scope bằng API phù hợp; không đăng ký trùng cùng một Effect ở nhiều scopes nếu không muốn side effects chạy lặp.

**Không gọi `effects.search$.subscribe()` thủ công.** NgRx sở hữu vòng đời effects đã đăng ký; tạo subscription thêm ở component có thể khiến công việc chạy trùng.

## 7. Bốn higher-order operators và chính sách nghiệp vụ

`ofType` chỉ chọn **loại action**; flattening operator quyết định cách xử lý khi **nhiều action cùng loại đến trong lúc một inner task đang chạy**.

| Operator | Khi action mới đến trong lúc inner cũ pending | Ví dụ phù hợp | Cảnh báo |
| --- | --- | --- | --- |
| `switchMap` | Unsubscribe inner cũ, dùng inner mới | GET tìm kiếm latest wins | Không coi unsubscribe là rollback PUT |
| `concatMap` | Đưa công việc mới vào hàng đợi | Ghi thay đổi phải xử lý theo thứ tự | Queue có thể tăng, độ trễ lâu |
| `mergeMap` | Cho phép nhiều inner chạy song song | Upload/GET nhiều entity độc lập | Kết quả có thể đến sai thứ tự; cần correlation |
| `exhaustMap` | Bỏ action mới khi inner còn chạy | Chặn double-submit trong một editor | Có thể bỏ mất command hợp lệ khác entity |

### 7.1. `switchMap`: chính sách latest query wins

~~~ts
readonly search$ = createEffect(() =>
  this.actions$.pipe(
    ofType(searchRequested),
    switchMap(action =>
      this.api.search(action.query).pipe(
        map(products =>
          searchSucceeded({
            query: action.query,
            requestId: action.requestId,
            products
          })
        ),
        catchError(() =>
          of(searchFailed({
            query: action.query,
            requestId: action.requestId,
            message: 'Tải dữ liệu thất bại.'
          }))
        )
      )
    )
  )
);
~~~

Đây là phiên bản rút gọn **chỉ xử lý query mới**, không hủy khi searchCleared; bản đầy đủ ở mục 5 mới đáp ứng cả việc xóa query.

### 7.2. `concatMap`: xử lý các lệnh ghi tuần tự khi cần giữ tất cả

~~~ts
readonly saveChanges$ = createEffect(() =>
  this.actions$.pipe(
    ofType(changeSaveRequested),
    concatMap(action =>
      this.api.saveChange(action.change).pipe(
        map(response => changeSaveSucceeded({
          operationId: action.operationId,
          revision: response.revision
        })),
        catchError(() =>
          of(changeSaveUnconfirmed({
            operationId: action.operationId
          }))
        )
      )
    )
  )
);
~~~

Ví dụ giả định các action/API của một **command queue** đã có, và backend có quy tắc ghi tuần tự phù hợp. Nếu request A cho kết quả `unconfirmed`, hàng đợi vẫn có thể chạy B ngay sau đó với `concatMap`; điều này **không mặc nhiên an toàn**. Với các ghi có phụ thuộc và side effect, queue owner có thể phải **dừng và đối soát A** trước khi chấp nhận B. Chọn operator không thay thế business protocol.

### 7.3. `mergeMap`: công việc độc lập được chạy song song

~~~ts
readonly productDetails$ = createEffect(() =>
  this.actions$.pipe(
    ofType(productDetailsRequested),
    mergeMap(action =>
      this.api.getDetails(action.productId).pipe(
        map(details => productDetailsSucceeded({
          productId: action.productId,
          details
        })),
        catchError(() =>
          of(productDetailsFailed({
            productId: action.productId
          }))
        )
      ),
      4 // Tối đa 4 inner subscriptions đồng thời.
    )
  )
);
~~~

Hai sản phẩm khác nhau có thể được tải song song; reducer nên lưu theo `productId`. Nếu cùng `productId` phát hai request, response cũ vẫn có thể đến sau mới; cần correlation/version hoặc in-flight per key policy nếu latest wins được yêu cầu.

### 7.4. `exhaustMap`: chặn submit trùng trong một scope

~~~ts
readonly saveProfile$ = createEffect(() =>
  this.actions$.pipe(
    ofType(profileSaveAccepted),
    exhaustMap(action =>
      this.api.saveProfile(action.profileId, action.draft).pipe(
        map(result => profileSaveSucceeded({
          operationId: action.operationId,
          revision: result.revision
        })),
        catchError(() =>
          of(profileSaveUnconfirmed({
            operationId: action.operationId
          }))
        )
      )
    )
  )
);
~~~

Các action/API trong snippet là **hợp đồng giả định**; từ `Accepted` mang ý nghĩa command đã qua admission guard. Nếu stream phục vụ **nhiều profile độc lập**, một `exhaustMap` toàn cục sẽ bỏ action của B khi A pending; đó có thể là bug. Với một editor thực sự chỉ nhận một save mỗi lần, policy này thường dễ hiểu.

### 7.5. Không suy operator đúng từ tên action

Tên `Save Requested` không đủ để chọn `exhaustMap`; phải trả lời:

- Có được bỏ command mới khi đang bận không?
- Có cần lưu mọi command theo đúng thứ tự không?
- Các commands có độc lập giữa các entity không?
- Request cũ bị unsubscribe có thể vẫn commit phía server không?
- Có version/operation ID, idempotency key hay conflict handling không?

Nếu nghiệp vụ đổi từ “chỉ lần nhấn đầu tiên” sang “mọi thay đổi phải được ghi”, cần đổi policy/concurrency và tests, không chỉ thay một operator.

## 8. Đọc thêm state trong Effect: `concatLatestFrom` và tính nhất quán

Đôi khi action chỉ nói **đã yêu cầu refresh**, trong khi tham số hiện hành nằm ở Store. Effect có thể kết hợp action với selector:

~~~ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import { Store } from '@ngrx/store';
import { catchError, filter, map, of, switchMap } from 'rxjs';

@Injectable()
export class RefreshEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(ProductSearchApi);

  readonly refresh$ = createEffect(() =>
    this.actions$.pipe(
      ofType(productsRefreshRequested),
      concatLatestFrom(() =>
        this.store.select(selectCurrentSearchQuery)
      ),
      filter(([action, query]) => query.trim().length > 0),
      switchMap(([action, query]) =>
        this.api.search(query).pipe(
          map(products =>
            productsRefreshSucceeded({
              requestId: action.requestId,
              query,
              products
            })
          ),
          catchError(() => of(
            productsRefreshFailed({
              requestId: action.requestId,
              query
            })
          ))
        )
      )
    )
  );
}
~~~

Đây là ví dụ **bổ sung** cho một feature khác đã định nghĩa `productsRefreshRequested`, `selectCurrentSearchQuery` và action kết quả; không đăng ký đồng thời với Effect ở mục 5 cho cùng một command rồi gây hai request.

### 8.1. Vai trò của `concatLatestFrom`

`concatLatestFrom` được NgRx cung cấp để lấy giá trị từ selector/Observable khi **source action phát**, theo kiểu lazy factory. Nó giúp tránh việc subscribe vào nguồn phụ quá sớm trong các trường hợp thích hợp, và giữ một cặp `[action, latestValue]` để Effect quyết định công việc.

Lưu ý: nguồn phụ phải có giá trị phù hợp lúc action đến. Store selectors thường có snapshot đồng bộ; một HTTP Observable cold chưa phát **không phải** nguồn latest-value tốt nếu Effect cần chờ nó. Khi cần thực hiện HTTP trước rồi xử lý result, hãy dùng flattening operator cho chính HTTP đó.

### 8.2. Lấy state lúc xử lý khác với snapshot lúc người dùng ra lệnh

Giả sử người dùng click Lưu draft A nhưng Effect sau đó mới đọc một FormGroup mutable hoặc Signal được user sửa thành B:

~~~ts
// Anti-pattern: Effect phụ thuộc state mutable ở thời điểm muộn.
ofType(saveRequested),
switchMap(() => this.api.save(this.form.getRawValue()))
~~~

HTTP có thể gửi **B thay vì A**, trái ý định đã phát. Với command ghi, tốt hơn action mang **snapshot bất biến tại thời điểm chấp nhận**:

~~~ts
this.store.dispatch(profileSaveRequested({
  operationId,
  profileId,
  draft: {
    displayName: this.form.controls.displayName.value,
    email: this.form.controls.email.value
  }
}));
~~~

Effect dùng `action.draft`. Reducer dùng `operationId` để khớp result. Nếu action chứa dữ liệu nhạy cảm, cần giới hạn/log redaction; không đưa nguyên token hoặc credential vào Store.

### 8.3. Action đã được reducer chấp nhận chưa?

NgRx reducer có thể từ chối một command bằng cách trả state cũ, chẳng hạn user bấm Lưu khi đang saving. Nhưng Effect vẫn nhìn thấy **action được dispatch**. Nếu Effect chỉ lắng nghe `ofType(saveRequested)` rồi gọi API, có thể gửi request **dù reducer đã từ chối**.

Một lựa chọn là kiểm tra active operation sau reducer:

~~~ts
this.actions$.pipe(
  ofType(profileSaveRequested),
  concatLatestFrom(() => this.store.select(selectActiveSave)),
  filter(([action, save]) =>
    save.kind === 'saving' &&
    save.operationId === action.operationId &&
    save.profileId === action.profileId
  ),
  exhaustMap(([action]) =>
    this.api.update(
      action.profileId,
      action.draft,
      action.operationId
    ).pipe(
      map(result => profileSaveSucceeded({
        operationId: action.operationId,
        profileId: action.profileId,
        revision: result.revision
      })),
      catchError(() => of(profileSaveUnconfirmed({
        operationId: action.operationId,
        profileId: action.profileId
      })))
    )
  )
);
~~~

Đoạn trên là **fragment của một workflow khác**; các actions, selector và API đã được giả định tồn tại. Nó minh họa kiểm tra **admission** chứ không thay thế state machine hoàn chỉnh.

### 8.4. Reducer và Effect phải thống nhất scope concurrency

Một lỗi khó thấy:

~~~text
op A: reducer đặt saving=A, Effect bắt đầu HTTP A.
op B: reducer đặt saving=B, nhưng exhaustMap bỏ HTTP B.
Result A: reducer thấy active=B, bỏ success của A.
State cuối: saving=B mãi, dù không có HTTP B.
~~~

Đây là lý do guard “một operation đang chạy” phải đồng nhất giữa reducer và Effect, hoặc có action `Save Accepted/Started` thật sự phát từ coordinator khi công việc được nhận.

Khi nhiều entities có thể hoạt động đồng thời, state và Effect cần policy **per entity**, không một `exhaustMap` toàn cục. Việc giảm số action không tự khắc phục race này.

### 8.5. Không dùng selector để tự kích hoạt side effect

Selector là pure function, không phù hợp để gọi API hoặc dispatch. Nếu query đổi phải tải lại dữ liệu, có thể để component phát `Search Requested` dựa trên FormControl, hoặc một Effect điều phối theo action query change. Không dùng:

~~~ts
// Anti-pattern: đọc selector mà lại tạo side effect.
export const selectSearchVm = createSelector(
  selectSearchState,
  state => {
    api.load(state.query); // Không làm việc này trong projector!
    return toVm(state);
  }
);
~~~

Projector có thể chạy lại nhiều lần hoặc được memoize; không có bảo đảm mỗi lần tính lại tương ứng một công việc HTTP duy nhất.

## 9. Lỗi, hoàn tất và hủy subscription

### 9.1. HTTP có thể phát next rồi complete, hoặc error

Với Angular HttpClient GET thông thường:

~~~text
GET thành công:  subscribe → next(body) → complete
GET lỗi:         subscribe → error(HttpErrorResponse)
Client cancel:   subscribe → unsubscribe
~~~

Ba đường đó có **ý nghĩa khác nhau**. Chỉ response success phù hợp mới tạo `searchSucceeded`; một error được chuyển thành `searchFailed`; unsubscribe do query mới/route destroy **không phải Search Succeeded** và cũng không tự chứng minh backend ghi thất bại.

### 9.2. `catchError` là một phần của hợp đồng Effect

~~~ts
switchMap(action =>
  this.api.search(action.query).pipe(
    map(products => searchSucceeded({
      requestId: action.requestId,
      query: action.query,
      products
    })),
    catchError(error =>
      of(searchFailed({
        requestId: action.requestId,
        query: action.query,
        message: publicMessage(error)
      }))
    )
  )
)
~~~

`catchError` trong inner giúp stream ngoài vẫn nhận action tiếp theo sau lỗi; nó cũng giữ context `requestId/query` để reducer biết result thuộc lần nào.

Nếu dùng:

~~~ts
catchError(() => EMPTY)
~~~

thì lỗi bị bỏ qua và **không có action kết quả**. Nếu reducer đã đặt `loading` từ `searchRequested`, UI có thể ở loading mãi. Bỏ lỗi có chủ đích chỉ hợp lý nếu state owner có đường transition khác được đảm bảo.

### 9.3. `finalize` chạy cả khi bị hủy

~~~ts
return this.api.search(action.query).pipe(
  finalize(() => {
    // Cleanup/metrics về subscription.
    // Không coi đây là bằng chứng HTTP success.
  })
);
~~~

`finalize` chạy trên complete, error **và unsubscribe**. Vì vậy:

~~~ts
// Anti-pattern: tạo "success" cả khi request bị switchMap hủy.
finalize(() => this.store.dispatch(searchSucceeded(...)))
~~~

không hợp lệ. Nếu cần chỉ ra kết quả từ API, dùng `map(response => successAction)` và `catchError(error => failureAction)`; nếu cần cleanup tài nguyên, dùng `finalize` đúng nhiệm vụ.

### 9.4. Vì sao HTTP error không nên tự động phá Effect toàn cục

Effect có tuổi thọ dài trong feature/application. Một lỗi tạm thời không có nghĩa không bao giờ được tìm kiếm lại. Bắt lỗi theo **mỗi request inner** giúp:

~~~text
Search Requested A → HTTP error → Search Failed A
Search Requested B → HTTP success → Search Succeeded B
~~~

Với WebSocket hay interval lâu sống, lỗi nguồn có thể cần reconnect/backoff và trạng thái connection riêng, không tự dùng một HTTP search error policy cho mọi loại side effect.

### 9.5. Retry: GET khác POST/PUT

`retry` có thể hữu ích với GET idempotent khi server chịu được tải và có policy timeout/backoff giới hạn. Nhưng:

~~~ts
// Rủi ro với thao tác ghi nếu server không có idempotency.
this.http.post('/api/payments', command).pipe(
  retry(3)
);
~~~

có thể tạo side effect trùng nếu request trước đã commit nhưng response bị mất. Với thao tác ghi, cần logical operation ID, server deduplication/version hoặc đối soát trước khi retry; RxJS không tự bảo đảm exactly-once trên backend.

### 9.6. Timeout của GET và việc phân biệt success-empty

Một search GET có thể trả `[]` hợp lệ khi không tìm thấy gì; action `searchSucceeded({products:[]})` là đúng. Nhưng timeout/network error không được map thành `searchSucceeded({products:[]})` vì nó nói sai rằng API đã trả kết quả hợp lệ.

Trạng thái ViewModel nên phân biệt:

| Sự kiện | State | Thông điệp |
| --- | --- | --- |
| Chưa nhập query | idle | Không nhất thiết có thông điệp |
| GET pending | loading | Đang tìm kiếm |
| GET trả 0 sản phẩm | success, products=[] | Không tìm thấy |
| GET trả N sản phẩm | success, products length=N | Danh sách |
| GET lỗi | error | Không tải được, thử lại |
| Query cleared khi GET pending | idle | Không nhận result của query cũ |

Không tạo action `setLoading(false)` riêng sau success/error vì reducer đã đổi phase trong một bước.

## 10. Side effects không dispatch action: toast, router và telemetry

Mặc định, `createEffect` tạo Effect **có dispatch**, nên Observable đầu ra cần phát action hợp lệ. Một số side effect chỉ cần thực thi hành động ngoài mà **không tạo action mới**.

### 10.1. Effect `dispatch:false`

~~~ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { tap } from 'rxjs';

@Injectable()
export class SearchNotificationsEffects {
  private readonly actions$ = inject(Actions);
  private readonly notifications = inject(NotificationService);

  readonly showError$ = createEffect(
    () => this.actions$.pipe(
      ofType(searchFailed),
      tap(({ message }) =>
        this.notifications.showError(message)
      )
    ),
    { dispatch: false }
  );
}
~~~

`NotificationService` là service của ứng dụng, được provide riêng. `dispatch:false` nói rõ emission của Effect này **không được đưa ngược trở lại Store như action**. Không cần phát `Show Error Toast Requested` rồi để một Effect khác chỉ lặp lại đúng việc gọi notification service, trừ khi thông báo là một workflow độc lập cần queue/audit/deduplication.

### 10.2. Navigation chỉ sau event đã được xác nhận

Với lệnh lưu có `Save and Close`, không điều hướng ngay sau `saveRequested` nếu yêu cầu chỉ đóng editor sau khi server lưu thành công. Một Effect có thể nghe `saveSucceeded` rồi navigate, nhưng phải kiểm tra **operation ID/current route** để success cũ không đóng một editor khác đã mở sau đó.

### 10.3. Không gọi `dispatch` thủ công từ bên trong `tap` của dispatching Effect

~~~ts
// Anti-pattern: vừa dispatch thủ công vừa trả action từ Effect.
this.actions$.pipe(
  ofType(searchRequested),
  tap(action => this.store.dispatch(searchStarted({ ...action }))),
  switchMap(/* ... */)
);
~~~

Một đường dispatch rõ qua Observable output dễ test hơn. Nếu cần trạng thái loading đồng bộ với Request, reducer xử lý `searchRequested`; không cần `searchStarted` chỉ để set flag.

### 10.4. Không lộ dữ liệu nhạy cảm trong logs

Actions có thể được ghi vào NgRx DevTools hoặc telemetry tùy cấu hình. Không đưa nguyên access token, password, thông tin thanh toán hoặc hồ sơ cá nhân vào action không cần thiết. Payload nên có những field thật sự cần cho transition/Effect; cấu hình redaction, quyền xem log, retention và môi trường phù hợp.

Với search query cũng cần cân nhắc query có thể chứa dữ liệu nhạy cảm; không mặc định logging toàn bộ query production là an toàn.

## 11. Unit test: `ofType` và reducer tách biệt

Trước khi dựng Angular TestBed/HTTP, hãy kiểm tra các phép biến đổi **thuần**. Có hai câu hỏi khác nhau:

1. `ofType` cho những action nào đi qua pipeline?
2. Reducer có giữ invariant khi nhận request/result không đúng bối cảnh?

### 11.1. Test `ofType` chọn action theo type

~~~ts
import { map } from 'rxjs';
import { ofType } from '@ngrx/effects';
import { TestScheduler } from 'rxjs/testing';

it('chỉ nhận Search Requested trong effect filter', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const actions$ = hot('-a-b-c-|', {
      a: searchCleared(),
      b: searchRequested({
        query: 'Angular',
        requestId: 'r1'
      }),
      c: searchFailed({
        query: 'A',
        requestId: 'old',
        message: 'Lỗi.'
      })
    });

    const selected$ = actions$.pipe(
      ofType(searchRequested),
      map(action => action.query)
    );

    expectObservable(selected$).toBe('---b---|', {
      b: 'Angular'
    });
  });
});
~~~

Ở thời điểm a và c, action không khớp type nên không có emission trong pipeline này. `ofType` **không** hủy hoặc thay đổi chính các action đó; reducer/Effect khác vẫn có thể nhận chúng.

### 11.2. Reducer nhận request và result đúng ID

~~~ts
describe('productSearchReducer', () => {
  const products: Product[] = [
    { id: 'P1', name: 'Angular Book', priceCents: 10000 }
  ];

  it('Requested chuyển idle sang loading mà không cần setter khác', () => {
    const state = productSearchReducer(
      initialProductSearchState,
      searchRequested({
        query: ' Angular ',
        requestId: 'r1'
      })
    );

    expect(state).toEqual({
      kind: 'loading',
      query: 'Angular',
      requestId: 'r1'
    });
  });

  it('chỉ result đúng requestId và query được chấp nhận', () => {
    const loading: ProductSearchState = {
      kind: 'loading',
      query: 'Angular',
      requestId: 'r2'
    };

    const stale = productSearchReducer(
      loading,
      searchSucceeded({
        query: 'Angular',
        requestId: 'r1',
        products
      })
    );
    expect(stale).toBe(loading); // Giữ đúng state reference.

    const wrongQuery = productSearchReducer(
      loading,
      searchSucceeded({
        query: 'RxJS',
        requestId: 'r2',
        products
      })
    );
    expect(wrongQuery).toBe(loading);

    const right = productSearchReducer(
      loading,
      searchSucceeded({
        query: 'Angular',
        requestId: 'r2',
        products
      })
    );

    expect(right).toEqual({
      kind: 'success',
      query: 'Angular',
      requestId: 'r2',
      products
    });
  });
});
~~~

`requestId` còn có ích khi có **hai truy vấn bằng cùng chuỗi text** được gửi ở các thời điểm khác nhau: kiểm tra query không đủ để phân biệt lần cũ và lần mới.

### 11.3. Search cleared khiến result cũ không thể hồi sinh state

~~~ts
it('sau Search Cleared, result cũ không ghi đè idle', () => {
  const loading: ProductSearchState = {
    kind: 'loading',
    query: 'Angular',
    requestId: 'r1'
  };

  const cleared = productSearchReducer(
    loading,
    searchCleared()
  );
  expect(cleared).toEqual({ kind: 'idle' });

  const late = productSearchReducer(
    cleared,
    searchSucceeded({
      query: 'Angular',
      requestId: 'r1',
      products: [
        { id: 'P1', name: 'Angular Book', priceCents: 10000 }
      ]
    })
  );

  expect(late).toBe(cleared);
});
~~~

Test này chứng minh **invariant của Store**. Nó không chứng minh HTTP đã bị unsubscribe; cần integration test riêng cho Effect.

### 11.4. Success rỗng khác error

~~~ts
it('HTTP trả [] phải là success với count 0', () => {
  const loading: ProductSearchState = {
    kind: 'loading',
    query: 'nonexistent',
    requestId: 'r1'
  };

  const success = productSearchReducer(
    loading,
    searchSucceeded({
      query: 'nonexistent',
      requestId: 'r1',
      products: []
    })
  );

  expect(success.kind).toBe('success');
  const vm = selectProductSearchVm.projector(success);
  expect(vm.count).toBe(0);
  expect(vm.message).toBe('Không tìm thấy sản phẩm.');
});
~~~

Nếu mapper biến `[]` thành lỗi hoặc tạo một action `Search Failed`, giao diện sẽ đánh đồng “đã tìm nhưng không thấy” với “không thể kết nối API”.

## 12. Marble test: operator quyết định thứ tự và cancellation

`TestScheduler` mô phỏng thời gian RxJS. Nó đặc biệt phù hợp khi cần chứng minh `switchMap` đã unsubscribe HTTP cũ **trước khi nó phát response**.

### 12.1. `switchMap` chỉ cho B thắng, unsubscribe A

~~~ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('query B hủy subscription A trong pipeline', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const queries$ = hot('-a-b-----|', {
      a: 'A',
      b: 'B'
    });

    const a$ = cold('----x|', { x: 'A-result' });
    const b$ = cold('--y|', { y: 'B-result' });

    const results$ = queries$.pipe(
      switchMap(query => query === 'A' ? a$ : b$)
    );

    expectObservable(results$).toBe('-----y---|', {
      y: 'B-result'
    });
    expectSubscriptions(a$.subscriptions).toBe('-^-!');
    expectSubscriptions(b$.subscriptions).toBe('---^--!');
  });
});
~~~

Marble trong ví dụ:

- A đến frame 1, subscription A bắt đầu.
- B đến frame 3, `switchMap` unsubscribe A **trước emission dự kiến của A ở frame 5**.
- B phát kết quả ở frame 5 và được chuyển tiếp.
- Outer stream kết thúc ở frame 9 sau khi inner B đã hoàn tất.

Vì test kiểm tra cả `expectSubscriptions`, nó chứng minh chính sách **hủy subscription**, không chỉ kết quả cuối hiển thị.

### 12.2. Khi query bị xóa, `EMPTY` cắt subscription cũ

~~~ts
import { EMPTY, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('Clear trigger dừng GET A mà không phát result giả', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const triggers$ = hot('-a-c----|', {
      a: { kind: 'search' as const },
      c: { kind: 'clear' as const }
    });
    const http$ = cold('----p|', { p: 'old-product' });

    const results$ = triggers$.pipe(
      switchMap(trigger =>
        trigger.kind === 'clear' ? EMPTY : http$
      )
    );

    expectObservable(results$).toBe('--------|');
    expectSubscriptions(http$.subscriptions).toBe('-^-!');
  });
});
~~~

`clear` ở frame 3 khiến request từ frame 1 bị unsubscribe. Không có result nào được phát; reducer nhận action `Search Cleared` từ Store để về `idle`.

### 12.3. Lỗi request A không kết thúc outer; request B vẫn chạy

~~~ts
import { catchError, map, of, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('catchError inner cho phép request B sau khi A lỗi', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const queries$ = hot('-a---b---|', {
      a: 'A',
      b: 'B'
    });

    const result$ = queries$.pipe(
      switchMap(query => {
        const http$ = query === 'A'
          ? cold('--#', undefined, new Error('network'))
          : cold('--x|', { x: 'B' });

        return http$.pipe(
          map(value => 'success:' + value),
          catchError(() => of('error:' + query))
        );
      })
    );

    expectObservable(result$).toBe('---f---s-|', {
      f: 'error:A',
      s: 'success:B'
    });
  });
});
~~~

Lỗi A xảy ra ở frame 3 và được chuyển thành một result lỗi; B đến ở frame 5 rồi success ở frame 7. Nếu để lỗi A thoát ra outer stream, B có thể không được xử lý bởi pipeline như mong muốn.

### 12.4. `exhaustMap`: bỏ B khi A pending

~~~ts
import { exhaustMap, map } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('chỉ nhận operation mới khi inner trước đã kết thúc', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  const accepted: string[] = [];

  scheduler.run(({ hot, cold, expectObservable }) => {
    const actions$ = hot('-a-b----c------|', {
      a: 'A',
      b: 'B',
      c: 'C'
    });

    const completed$ = actions$.pipe(
      exhaustMap(operationId => {
        accepted.push(operationId);
        return cold('---r|').pipe(
          map(() => operationId)
        );
      })
    );

    expectObservable(completed$).toBe('----a------c---|', {
      a: 'A',
      c: 'C'
    });
  });

  expect(accepted).toEqual(['A', 'C']);
});
~~~

B đến trong lúc A pending và bị bỏ; C tới sau A hoàn tất nên được xử lý. Test chỉ chứng minh **operator semantics**. Muốn bảo đảm NgRx không giữ state `saving=B` sau khi Effect bỏ B, cần thêm test reducer/admission và HTTP integration.

### 12.5. Marble test không chứng minh server rollback

`expectSubscriptions` xác minh việc unsubscribe trong RxJS. Ngay cả khi unsubscribe HTTP PUT, test **không thể suy ra** backend đã hủy transaction. Với GET không gây side effect, latest wins thường hợp lý; với payment/order/PUT, cần backend contract, idempotency và đối soát riêng.

## 13. Integration test: NgRx Effect thật và HttpTestingController

Test ở cấp này kiểm tra được **action được dispatch, Effect được kích hoạt, request HTTP có đúng URL/params, và reducer có cập nhật state đúng**. Nó không chỉ kiểm tra một projector thuần.

### 13.1. Cấu hình TestBed

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { Store, provideStore } from '@ngrx/store';

function configureSearchTestBed(): {
  store: Store;
  httpMock: HttpTestingController;
} {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideStore({
        productSearch: productSearchReducer
      }),
      provideEffects(ProductSearchEffects)
    ]
  });

  return {
    store: TestBed.inject(Store),
    httpMock: TestBed.inject(HttpTestingController)
  };
}
~~~

Provider `provideHttpClientTesting()` phải được khai báo sau `provideHttpClient()` trong cấu hình này. Mỗi test sử dụng TestBed riêng, không chia sẻ một Store còn state từ test khác.

### 13.2. Request đúng param; success cập nhật reducer

~~~ts
it('Requested tạo đúng GET, response tạo Success', () => {
  const { store, httpMock } = configureSearchTestBed();
  const current = store.selectSignal(selectProductSearch);

  store.dispatch(searchRequested({
    query: 'Angular',
    requestId: 'r1'
  }));

  expect(current()).toEqual({
    kind: 'loading',
    query: 'Angular',
    requestId: 'r1'
  });

  const request = httpMock.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/products' &&
    req.params.get('q') === 'Angular'
  );

  request.flush([
    { id: 'P1', name: 'Angular Book', priceCents: 10000 },
    { id: 'P2', name: 'RxJS Guide', priceCents: 15000 }
  ]);

  const after = current();
  expect(after.kind).toBe('success');
  if (after.kind === 'success') {
    expect(after.products.length).toBe(2);
  }

  httpMock.verify();
});
~~~

Một lần dispatch `searchRequested` tạo **một GET**; không phải dispatch thêm `Set Loading`, `Clear Error` hoặc `Set Count`. Biến `after` giữ cùng một snapshot để TypeScript thu hẹp discriminated union khi đọc `products`.

### 13.3. Query B hủy A và chỉ B có thể xuất hiện

~~~ts
it('request B hủy HTTP A và reducer chỉ nhận B', () => {
  const { store, httpMock } = configureSearchTestBed();
  const current = store.selectSignal(selectProductSearch);

  store.dispatch(searchRequested({
    query: 'A',
    requestId: 'r-A'
  }));
  const a = httpMock.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'A'
  );
  expect(a.cancelled).toBeFalse();

  store.dispatch(searchRequested({
    query: 'B',
    requestId: 'r-B'
  }));
  const b = httpMock.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'B'
  );

  expect(a.cancelled).toBeTrue();
  expect(current()).toEqual({
    kind: 'loading',
    query: 'B',
    requestId: 'r-B'
  });

  b.flush([{ id: 'P-B', name: 'Product B', priceCents: 700 }]);

  const final = current();
  expect(final.kind).toBe('success');
  if (final.kind === 'success') {
    expect(final.query).toBe('B');
    expect(final.products[0].id).toBe('P-B');
  }

  // Giả lập một result action cũ từ nguồn khác/replay.
  store.dispatch(searchSucceeded({
    query: 'A',
    requestId: 'r-A',
    products: [
      { id: 'P-A', name: 'Old A', priceCents: 1 }
    ]
  }));
  expect(current()).toBe(final);

  httpMock.verify({ ignoreCancelled: true });
});
~~~

Test chứng minh **hai tuyến bảo vệ**: `switchMap` unsubscribe HTTP A và reducer bỏ một `Search Succeeded A` đến muộn. `httpMock.verify({ignoreCancelled:true})` cho phép bỏ qua một request đã bị client hủy trong phép xác minh cuối.

### 13.4. Xóa query khi GET pending phải hủy HTTP

~~~ts
it('Search Cleared hủy GET cũ và trở về idle', () => {
  const { store, httpMock } = configureSearchTestBed();
  const current = store.selectSignal(selectProductSearch);

  store.dispatch(searchRequested({
    query: 'Angular',
    requestId: 'r1'
  }));

  const request = httpMock.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'Angular'
  );

  store.dispatch(searchCleared());

  expect(request.cancelled).toBeTrue();
  expect(current()).toEqual({ kind: 'idle' });

  // Không có Search Succeeded giả mang products=[].
  httpMock.verify({ ignoreCancelled: true });
});
~~~

Nếu Effect chỉ `ofType(searchRequested)`, assertion `request.cancelled === true` sẽ không đúng khi chỉ có `searchCleared` được dispatch. Do đó test này bắt được **lỗi thiết kế cancellation mà test reducer riêng không bắt được**.

### 13.5. HTTP lỗi vẫn cho phép tìm lại, và [] vẫn là success

~~~ts
it('lỗi A không kết thúc Effect, search B rỗng vẫn success', () => {
  const { store, httpMock } = configureSearchTestBed();
  const current = store.selectSignal(selectProductSearch);

  store.dispatch(searchRequested({
    query: 'A',
    requestId: 'rA'
  }));
  const a = httpMock.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'A'
  );
  a.flush(
    { message: 'server unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  const failed = current();
  expect(failed.kind).toBe('error');
  if (failed.kind === 'error') {
    expect(failed.requestId).toBe('rA');
  }

  store.dispatch(searchRequested({
    query: 'B',
    requestId: 'rB'
  }));
  const b = httpMock.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'B'
  );
  b.flush([]);

  const result = current();
  expect(result.kind).toBe('success');
  if (result.kind === 'success') {
    expect(result.products).toEqual([]);
  }
  httpMock.verify();
});
~~~

HTTP 503 được map thành `Search Failed A`, nhưng Effect còn sống để xử lý B. API B trả `[]` thì state là success-empty, không phải lỗi.

### 13.6. Action không hợp lệ không được sinh HTTP

~~~ts
it('query rỗng bị guard và không gọi API', () => {
  const { store, httpMock } = configureSearchTestBed();

  store.dispatch(searchRequested({
    query: '   ',
    requestId: 'r-empty'
  }));

  httpMock.expectNone(req =>
    req.url === '/api/products'
  );
  httpMock.verify();
});
~~~

Reducer và Effect đều có policy không nhận query đã trim thành rỗng. Đây không phải authorization hoặc validation bảo mật cuối cùng; API vẫn phải kiểm tra input của chính nó.

### 13.7. Test destroy và lifetime

Với HTTP do một Effect cung cấp ở root/application scope, chỉ hủy component **không tự hủy Effect**. NgRx Effect vẫn có thể theo dõi request và cập nhật Store nếu feature owner vẫn sống. Với route-scoped Effects, provider lifecycle và subscription management có thể khác, nên test phải gắn với **scope thật của ứng dụng**.

Trong ví dụ component mục 6, `takeUntilDestroyed` cleanup subscription từ `FormControl.valueChanges` đến dispatch, nhưng không bảo đảm xóa một GET đã được dispatch trước đó. Nếu product yêu cầu rời trang thì dừng GET, cần một **route/feature exit event** được xử lý trong cùng cancellation pipeline, hoặc destroy đúng owner feature theo kiến trúc. Không nhầm cleanup subscription của form với cleanup HTTP do Effect quản lý.

## 14. Kiểm thử nhiều nguồn và NgRx Effects theo từng ranh giới

### 14.1. Vì sao không nên chỉ mock API success?

Nếu chỉ test:

~~~ts
api.search.and.returnValue(of([]));
~~~

thì request hoàn tất đồng bộ, test không thể nhìn thấy hành vi khi query B đến **trong lúc A còn pending**. Với cancellation và concurrency, cần cold Observable bị trì hoãn trong TestScheduler hoặc HTTP request chưa `flush()` trong HttpTestingController.

### 14.2. Chọn cấp test đúng mục tiêu

| Điều cần chứng minh | Mức test | Assertion quan trọng |
| --- | --- | --- |
| `ofType` chọn đúng action | TestScheduler với action stream | Emission chỉ khi type khớp |
| Reducer giữ request hiện hành | Pure unit test | Result sai `requestId` trả cùng state |
| Selector count/empty | Projector unit test | Count từ products, không action setter |
| `switchMap` unsubscribe A khi B đến | Marble subscriptions | A kết thúc tại thời điểm B |
| Search Cleared dừng GET | NgRx + HttpTestingController | `request.cancelled === true` |
| HTTP success tạo action result | Effect/integration | State success sau `flush` |
| HTTP error không giết Effect | Integration | A error rồi B vẫn success |
| Double-submit không gọi PUT B | Reducer admission + Effect/HTTP test | API count/correlation |
| Request backend có quyền không | Backend contract test | 401/403, không lộ dữ liệu |
| POST timeout có an toàn để retry không | Backend/idempotency test | Không double-commit |
| Component destroy cleanup form subscription | Angular fixture test | Không dispatch từ form sau destroy |

### 14.3. Mock `Actions` và testing Effects trực tiếp

NgRx cung cấp công cụ testing để dựng `Actions` giả, ví dụ `provideMockActions` ở `@ngrx/effects/testing`. Một test có thể inject Effect với nguồn actions điều khiển bởi TestScheduler và API fake trả cold Observables. Lợi ích là cô lập **pipeline ofType/switchMap/catchError** khỏi reducer.

Test integration ở mục 13 lại có lợi ích khác: phát hiện reducer guard và Effect không thống nhất, provider đăng ký thiếu hoặc HTTP request trùng. Hai mức test bổ sung nhau, không nhất thiết lặp mọi case ở cả hai.

### 14.4. Không dựa vào screenshot để kết luận đã hủy request

UI sau query B có thể hiển thị đúng B **ngay cả khi GET A vẫn chạy âm thầm**. Test phải đo request cancellation hoặc subscription history. Ngược lại, một HTTP đã bị unsubscribe không bảo đảm logic backend hoàn toàn dừng, đặc biệt với thao tác ghi.

## 15. Tình huống nâng cao: nhiều loại action trong cùng một Effect

`ofType` có thể lọc nhiều loại action, nhưng sau đó cần quyết định **từng loại kích hoạt công việc nào**. Không nên gộp các action chỉ vì chúng đều liên quan đến một feature.

### 15.1. Query mới và Clear cùng tác động tới một request slot

Đây là lý do ví dụ mục 5 dùng:

~~~ts
this.actions$.pipe(
  ofType(searchRequested, searchCleared),
  switchMap(action => {
    if (action.type === searchCleared.type) {
      return EMPTY;
    }
    return this.api.search(action.query).pipe(/* result mapping */);
  })
);
~~~

`searchCleared` không gọi GET, nhưng nó là **tín hiệu thay thế inner cũ**. Cách viết phản ánh ràng buộc nghiệp vụ “mỗi thời điểm chỉ theo dõi một search active”.

### 15.2. Query mới, Clear và rời trang

Nếu store tồn tại ở app scope, một request có thể còn chạy sau khi người dùng rời trang. Feature có thể định nghĩa `searchPageLeft`:

~~~ts
export const searchPageLeft = createAction(
  '[Products Page] Left'
);
~~~

Khi đó Effect:

~~~ts
readonly search$ = createEffect(() =>
  this.actions$.pipe(
    ofType(searchRequested, searchCleared, searchPageLeft),
    switchMap(action => {
      if (action.type === searchCleared.type ||
          action.type === searchPageLeft.type) {
        return EMPTY; // Thay thế và hủy GET cũ phía client.
      }
      return this.api.search(action.query).pipe(
        map(products => searchSucceeded({
          query: action.query,
          requestId: action.requestId,
          products
        })),
        catchError(() => of(searchFailed({
          query: action.query,
          requestId: action.requestId,
          message: 'Không tìm kiếm được.'
        })))
      );
    })
  )
);
~~~

Reducer cũng phải xử lý `searchPageLeft` theo policy, ví dụ chuyển về idle hoặc xóa dữ liệu nhạy cảm của route. **Đăng ký thêm action vào `ofType` không tự reset Store**; ngược lại, reset Store mà quên Effect có thể khiến request vẫn chạy.

Nếu state và Effect được provide cùng một route injector có vòng đời phù hợp, route exit có thể hủy Effect subscription khi provider bị giải phóng. Cần kiểm thử lifecycle đúng theo cấu hình dự án thay vì giả định mọi Effect đều root-scope.

### 15.3. Logout hoặc đổi tenant không chỉ là “query mới”

Khi user logout hoặc chuyển tenant, kết quả tìm kiếm cũ có thể không còn được phép hiển thị. Tầng owner phải:

- Hủy subscription đang dùng context cũ hoặc làm result cũ vô hiệu.
- Reset/invalidate Store/cache theo auth context.
- Bảo đảm backend kiểm tra quyền trên từng HTTP.
- Không tái sử dụng cache key thiếu user/tenant/permission nếu chúng ảnh hưởng dữ liệu.

Một `Search Cleared` bình thường có thể đủ cho UI query, nhưng chưa đủ cho **toàn bộ bảo mật/tenant reset**. Đừng ép logic auth vào một action search generic khi đó là event domain độc lập.

### 15.4. `ofType` với nhiều result actions dùng chung side effect

Một notification Effect có thể lắng nghe nhiều event lỗi:

~~~ts
readonly showFailures$ = createEffect(
  () => this.actions$.pipe(
    ofType(searchFailed, productDetailsFailed),
    tap(action => {
      // Phân biệt payload hai action theo type.
      const message = action.type === searchFailed.type
        ? action.message
        : 'Không tải được chi tiết sản phẩm.';
      this.notifications.showError(message);
    })
  ),
  { dispatch: false }
);
~~~

NgRx `ofType(a,b)` giúp type của output là union phù hợp. Không truy cập `action.message` một cách vô điều kiện nếu một loại trong union không có field đó.

### 15.5. Khi nào tách thành nhiều Effects?

Nên tách khi chúng có:

- Side effect khác hẳn nhau.
- Concurrency policy khác nhau.
- Vòng đời hoặc owner khác nhau.
- Error handling khác nhau.
- Mục tiêu test và trách nhiệm độc lập.

Ví dụ `Search Requested` gọi GET và `Product Saved` ghi analytics có thể là **hai Effects khác nhau**, dù cùng feature. Việc tách không phải vì một Effect “quá dài” đơn thuần, mà vì có **hai luồng side effect có semantic khác nhau**.

## 16. Những anti-pattern khi lọc action và gọi async work

| Anti-pattern | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Không dùng `ofType`, Effect phản ứng với mọi action | Gọi API ngoài ý định, vòng lặp | Lọc đúng action creators |
| Dùng string type rải rác khi đã có action creators | Dễ sai tên/type payload | `ofType(actionCreator)` |
| Coi `ofType` là validation payload | Empty/invalid input vẫn đi qua | Guard query/requestId và API schema |
| `map(action => http.get(...))` trong dispatching Effect | Observable lồng Observable, không phát action result | Dùng flattening operator + inner `map` |
| `subscribe` lồng trong `tap` | Subscription không do operator sở hữu | Trả Observable trong `switchMap/mergeMap/...` |
| `catchError` ở ngoài long-lived action pipeline | Một lỗi có thể kết thúc cả Effect stream | Catch trong request inner |
| `catchError(() => EMPTY)` không có state transition | UI kẹt loading | Phát Failed hoặc policy khác rõ |
| `finalize` dispatch Succeeded | Unsubscribe/error cũng chạy finalize | Success chỉ từ response hợp lệ |
| Effect phát `Set Loading True` cho request | Action noise; state trung gian | Reducer xử lý Requested |
| Effect phát action trung gian để bắt đầu Effect khác | Action choreography, khó trace | Nghe trực tiếp action có nghĩa |
| `searchCleared` chỉ reset reducer, không tới switchMap | GET cũ tiếp tục chạy | Cho clear vào cùng cancellation pipeline |
| Xóa query được biểu diễn như success mảng rỗng | Lẫn idle và success-empty | Event Search Cleared riêng |
| Bỏ `requestId` trong result | Result cũ/khác nguồn có thể ghi đè mới | Correlation và reducer guard |
| `switchMap` cho POST ghi như GET | Client unsubscribe không rollback server | Operation ID/idempotency/concurrency policy |
| `exhaustMap` toàn cục cho nhiều entity độc lập | Bỏ mất command khác entity | Scope theo key hoặc owner |
| `concatMap` queue ghi mà không xử lý unknown outcome | Operation sau chạy khi trước chưa rõ | Dừng/đối soát theo contract |
| `mergeMap` không giới hạn khi bùng nổ events | Quá tải mạng/bộ nhớ | Concurrency limit, backpressure, policy |
| Lấy FormGroup mutable muộn từ Effect | Payload gửi khác snapshot lúc click | Action mang immutable snapshot |
| Reducer từ chối command nhưng Effect vẫn gọi API | UI và side effect lệch nhau | Admission guard/Accepted event |
| Selector gọi HTTP/dispatch | Side effect phụ thuộc memoization | Pure selector, side effect ở Effect |
| Component subscribe thủ công `effects.search$` | Có thể chạy lặp Effect | `provideEffects` quản lý |
| Dùng `toSignal` để che nested subscribe | Vẫn còn side effect/race | Sửa pipeline RxJS trước |
| API adapter vừa gọi HTTP vừa dispatch Store | Coupling service với UI state | API trả Observable; Effect map action |
| Không kiểm thử canceled request | UI đúng nhưng GET cũ còn chạy | TestScheduler subscriptions/HttpTestingController |
| Test API chỉ `of(result)` đồng bộ | Không phát hiện race khi request pending | Cold delayed/HTTP flush có kiểm soát |
| Dùng status 200 như bằng chứng toàn bộ workflow xong | Có thể chỉ là accepted/start | Phân biệt event theo backend contract |
| Retry POST/PUT tùy tiện | Có thể duplicate side effect | Idempotency/đối soát và version |
| Log toàn bộ action payload | Dữ liệu cá nhân/secret lộ trong DevTools | Redaction, environment, retention |

### 16.1. Một checklist nhanh để review Effect

Đọc một Effect theo đúng thứ tự:

~~~text
Nguồn action nào?      ofType(...)
Ngữ cảnh nào?           filter / concatLatestFrom / correlation
Concurrency gì?         switchMap / concatMap / mergeMap / exhaustMap
I/O ở đâu?              service trả Observable
Success thành gì?       map(response => Succeeded(...))
Lỗi thành gì?           catchError(inner => Failed/Unconfirmed)
Cleanup ra sao?         lifecycle / cancel trigger / provider scope
State đổi ở đâu?        reducer, không phải tap/set
UI đọc ở đâu?           selector / Signal / AsyncPipe
~~~

Nếu không trả lời được một dòng, Effect có thể thiếu trách nhiệm rõ hoặc đang che một giả định nghiệp vụ quan trọng.

### 16.2. Không áp dụng “mỗi click chỉ một action” cho mọi workflow

Một click gửi lệnh là một event; server xác nhận kết quả là event khác, không phải action thừa. Action không phải biến setter nhưng cũng không phải “khóa toàn bộ workflow trong một event duy nhất”. Với thanh toán, gửi đơn hàng, import hay upload nhiều giai đoạn, cần giữ các mốc được xác minh độc lập.

### 16.3. Lọc đúng action không đủ nếu cùng action được emit từ nhiều sources

Hai component cùng dispatch `searchRequested` nhưng dùng chung Store có thể cạnh tranh một `switchMap`. Nếu thiết kế cần hai bảng tìm kiếm độc lập trên cùng trang, phải đưa `searchPaneId` vào action/state hoặc dùng hai owner feature-scoped. Lúc ấy reducer guard cần **theo pane ID và request ID**, không chỉ một trường `requestId` toàn cục.

Một `ofType(searchRequested)` toàn app không tự biết ý định nào thuộc pane A hay pane B; correlation là trách nhiệm của event model.

## 17. Bài tập thực hành

Mỗi bài dưới đây **độc lập**, trừ các bước nối tiếp được ghi trong cùng bài. Các sơ đồ thời gian cho biết **action đã thực sự phát ra** (sau debounce nếu có), không phải từng phím gõ chưa thành action. Dùng định nghĩa `ProductSearchState` và reducer/Effect của mục 4–5, trừ khi bài nói về một workflow khác.

### 17.1. Bài A — `ofType` nhận những action nào?

Một Effect dùng:

~~~ts
actions$.pipe(
  ofType(searchRequested),
  map(action => action.query)
);
~~~

Chuỗi action theo thứ tự:

| Thứ tự | Action |
| --- | --- |
| 1 | `searchCleared()` |
| 2 | `searchRequested({query:'Angular',requestId:'r1'})` |
| 3 | `searchFailed({query:'Old',requestId:'r0',message:'Error'})` |
| 4 | `searchRequested({query:'RxJS',requestId:'r2'})` |
| 5 | Một action feature khác: `cartItemAdded(...)` |

**Yêu cầu:** liệt kê emissions của pipeline, chỉ ra action nào bị `ofType` bỏ khỏi pipeline này, và giải thích tại sao những action bị lọc **không bị xóa khỏi Store**. Nếu cần Effect còn phản ứng với `searchCleared` để hủy request cũ, phải sửa gì?

### 17.2. Bài B — `map` và `switchMap` có cùng tác dụng không?

Cho `api.search(query): Observable<Product[]>`. Một developer viết:

~~~ts
const result$ = actions$.pipe(
  ofType(searchRequested),
  map(action => api.search(action.query))
);
~~~

**Yêu cầu:**

1. Kiểu khái niệm của `result$` là gì?
2. Vì sao Effect `dispatch:true` không thể dùng các emission ấy như action?
3. Viết lại thành `switchMap` với `map` bên trong để phát `searchSucceeded`.
4. Đặt `catchError` ở đâu để lỗi GET A không làm Effect bỏ qua GET B?
5. Có nên thay bằng `tap(() => api.search(...).subscribe(...))` không?

### 17.3. Bài C — Query mới, query rỗng và kết quả cũ

State ban đầu idle. Các mốc sau là **action đã dispatch**:

| Thời gian | Event |
| --- | --- |
| 0 ms | `searchRequested({query:'A',requestId:'rA'})`, GET A pending |
| 20 ms | `searchRequested({query:'B',requestId:'rB'})`, GET B pending |
| 50 ms | `searchCleared()` |
| 80 ms | Một adapter khác dispatch `searchSucceeded({query:'A',requestId:'rA',products:[P1]})` |

**Yêu cầu:**

1. Khi B đến, subscription nào bị hủy?
2. Khi Clear đến, subscription nào bị hủy?
3. State sau từng mốc là gì?
4. Action success A lúc 80 ms có được cập nhật Store không?
5. Nếu Effect chỉ dùng `ofType(searchRequested)`, GET B có bị unsubscribe khi Clear đến không?
6. Vì sao không phát `searchSucceeded({products:[]})` thay cho `searchCleared`?

### 17.4. Bài D — HTTP success rỗng và HTTP error

Truy vấn `Q1` nhận response HTTP 200 với mảng `[]`. Sau đó truy vấn `Q2` nhận HTTP 503. Sau đó `Q3` nhận HTTP 200 với hai sản phẩm. Các request đến **tuần tự sau khi request trước hoàn tất**, không có cancellation giữa chúng.

**Yêu cầu:** viết result action và state hợp lệ của từng lần, `count` tương ứng, và xác định nếu `catchError` đặt ngoài `switchMap` thì nguy cơ gì với Q3.

### 17.5. Bài E — Chọn operator theo ngữ nghĩa

Chọn `switchMap/concatMap/mergeMap/exhaustMap` cho năm workflow:

- **E1:** Người dùng nhập từ khóa; chỉ kết quả query cuối cần hiển thị.
- **E2:** Một editor chỉ cho phép một lần bấm Lưu khi HTTP save đang chạy; click tiếp bị coi là trùng.
- **E3:** Tải chi tiết của bốn sản phẩm độc lập, được phép chạy song song nhưng giới hạn tối đa 2 request cùng lúc.
- **E4:** Các lệnh cập nhật thứ tự cần xử lý tuần tự và không được bỏ bất kỳ lệnh nào.
- **E5:** Xử lý nhiều profile A/B song song, nhưng không có hai PUT cho cùng profile A cùng lúc.

**Yêu cầu:** chọn operator/policy cho từng case. Trường hợp nào không thể giải quyết chính xác chỉ với một operator duy nhất áp dụng toàn stream?

### 17.6. Bài F — `concatLatestFrom`, snapshot và admission

Một form profile hiện có bản nháp A. User nhấn Lưu A, sau đó sửa form thành B trước khi Effect gọi HTTP. Developer không đưa snapshot vào action mà dùng:

~~~ts
actions$.pipe(
  ofType(profileSaveRequested),
  switchMap(() => api.save(form.getRawValue()))
);
~~~

**Yêu cầu:**

1. Payload HTTP có nguy cơ là A hay B?
2. Nên đưa dữ liệu nào vào `profileSaveRequested`?
3. Khi nào `concatLatestFrom(() => store.select(...))` là phù hợp hơn việc bỏ snapshot vào action?
4. Nếu reducer từ chối request B vì đang saving A, Effect chỉ `ofType(profileSaveRequested)` có tự biết B bị từ chối không?
5. Nếu một `exhaustMap` bỏ B nhưng reducer đã đặt `saving=B`, UI có thể gặp lỗi nào?

### 17.7. Bài G — Hai profile độc lập

Một admin page mở editor A và B. Cả hai được phép lưu **cùng lúc**. Mỗi editor có thể chặn click trùng trong lúc đang lưu **cùng profile**. Action:

~~~ts
profileSaveRequested({
  profileId: string,
  operationId: string,
  draft: ProfileDraft
});
~~~

Timeline:

~~~text
t=0:  Save Requested(profile=A, op=A1)
t=20: Save Requested(profile=B, op=B1)
t=40: Save Requested(profile=A, op=A2)
t=100: HTTP B1 trả success
t=200: HTTP A1 trả success
~~~

**Yêu cầu:** một `exhaustMap` toàn cục sẽ gửi những HTTP nào? Vì sao sai yêu cầu? Thiết kế scope state và concurrency đúng; event A2 nên được xử lý thế nào nếu policy bỏ click trùng? Cần ít nhất ba test nào?

### 17.8. Bài H — Non-dispatching Effect và sự kiện mới

Một trang cần:

- Hiện toast khi Search Failed.
- Điều hướng sau khi Profile Save Succeeded được xác nhận.
- Hiện spinner khi Search Requested.
- Xóa lỗi cũ khi Search Requested.
- Ghi audit khi Payment Authorized từ server.

**Yêu cầu:** hành vi nào thường xử lý bằng reducer/selector; hành vi nào có thể dùng `createEffect(..., {dispatch:false})`; trường hợp nào cần một action domain riêng từ backend; tại sao không dispatch `Payment Authorized` khi người dùng vừa click Thanh toán?

### 17.9. Bài I — Chọn đúng cấp kiểm thử

Ghép mỗi yêu cầu với **pure reducer test**, **marble test**, **NgRx + HttpTestingController**, **Angular component test** hoặc **backend integration test**:

1. `ofType` chỉ nhận Search Requested.
2. Search Cleared làm GET đang pending bị `cancelled=true`.
3. Search Succeeded sai `requestId` không cập nhật state.
4. Lỗi GET A rồi GET B vẫn thành công.
5. `switchMap` unsubscribe A khi B đến.
6. Component nhập query, debounce rồi mới dispatch.
7. Server ngăn một payment bị charge hai lần khi response đầu mất.
8. Rời route có dừng Effect/HTTP theo provider scope mong muốn không?

Nêu assertion quan trọng thay vì chỉ viết “test pass”.

### 17.10. Bài J — Refactor một Effect sai

Một Effect hiện tại:

~~~ts
readonly search$ = createEffect(() =>
  this.actions$.pipe(
    ofType(searchRequested),
    tap(() => this.store.dispatch(setLoading({ value: true }))),
    map(action => this.api.search(action.query)),
    catchError(() => of(
      searchFailed({
        query: '?',
        requestId: '?',
        message: 'Lỗi.'
      })
    ))
  )
);
~~~

**Yêu cầu:**

1. Liệt kê tối thiểu **bốn lỗi** hoặc điểm thiếu trách nhiệm trong pipeline.
2. Viết kiến trúc đúng ở mức hành động/reducer/Effect, không cần chép lại toàn bộ file.
3. Giải thích tại sao phải thêm `searchCleared` vào cancellation pipeline nếu UX yêu cầu xóa query thì hủy GET.
4. Viết một bảng test tối thiểu cho: latest wins, clear cancel, HTTP error recovery, stale result guard và empty success.
5. Có cần một action `searchFinished` để tắt loading sau mọi trường hợp không?

## 18. Gợi ý đáp án và tự đối chiếu

### 18.1. Đáp án bài A — Lọc theo type

`ofType(searchRequested)` cho đúng **hai emissions**:

~~~text
Angular
RxJS
~~~

Nó bỏ `searchCleared`, `searchFailed` và `cartItemAdded` **khỏi pipeline này**. Các action ấy vẫn đã được dispatch vào Store, nên các reducers và Effects khác có thể xử lý bình thường.

Nếu Clear cần hủy GET hiện hành, đổi sang:

~~~ts
ofType(searchRequested, searchCleared),
switchMap(action =>
  action.type === searchCleared.type
    ? EMPTY
    : api.search(action.query).pipe(
        map(products => searchSucceeded({
          query: action.query,
          requestId: action.requestId,
          products
        })),
        catchError(() => of(searchFailed({
          query: action.query,
          requestId: action.requestId,
          message: 'Không tìm được sản phẩm.'
        })))
      )
)
~~~

`ofType` chọn input; `switchMap` quyết định thay inner. Khi Clear đến, nó unsubscribe GET cũ, đồng thời reducer xử lý Clear để state trở về idle.

### 18.2. Đáp án bài B — Observable lồng Observable

1. `map(action => api.search(...))` tạo kiểu khái niệm `Observable<Observable<Product[]>>`.
2. Effect mặc định dispatch output như action, trong khi output trên là **một Observable object**, không phải `searchSucceeded/searchFailed`.
3. Dùng `switchMap` để subscribe inner, rồi `map(products => searchSucceeded({...}))` bên trong để tạo action result.
4. Đặt `catchError` **bên trong** inner HTTP để lỗi A trở thành `searchFailed(A)` và outer Actions tiếp tục nhận B.
5. Không nên dùng nested `subscribe` trong `tap`; việc đó tách request khỏi chính sách hủy/error/complete và làm nhiều subscriptions khó quản lý.

Một skeleton đúng:

~~~ts
actions$.pipe(
  ofType(searchRequested),
  switchMap(action =>
    api.search(action.query).pipe(
      map(products => searchSucceeded({
        query: action.query,
        requestId: action.requestId,
        products
      })),
      catchError(() => of(searchFailed({
        query: action.query,
        requestId: action.requestId,
        message: 'Không tìm kiếm được.'
      })))
    )
  )
);
~~~

Nếu còn yêu cầu Clear, bổ sung `searchCleared` vào `ofType` và branch trả `EMPTY` như bài A.

### 18.3. Đáp án bài C — A/B/Clear

| Thời gian | Xử lý Effect | SearchState sau reducer |
| --- | --- | --- |
| 0 ms | Bắt đầu GET A | loading, query A, requestId rA |
| 20 ms | Unsubscribe GET A, bắt đầu GET B | loading, query B, requestId rB |
| 50 ms | Unsubscribe GET B, inner Clear = EMPTY | idle |
| 80 ms | Một action Succeeded A từ adapter khác | Vẫn idle, do không có request active rA |

Nếu Effect chỉ lọc `searchRequested`, Clear không đi vào `switchMap` nên **GET B không tự hủy** dù reducer đã về idle; đây là lỗi của cancellation policy. Reducer guard có thể giữ UI đúng nhưng network còn chạy.

Không biến Clear thành success-empty: `idle` nghĩa người dùng không yêu cầu tìm nữa; `success,products=[]` nghĩa server đã thực hiện query hợp lệ nhưng không có kết quả.

### 18.4. Đáp án bài D — Success rỗng, lỗi và phục hồi

| Query | Kết quả HTTP | Action result | State | Count |
| --- | --- | --- | --- | ---: |
| Q1 | 200, `[]` | `Search Succeeded(Q1,[])` | success-empty | 0 |
| Q2 | 503 | `Search Failed(Q2,message)` | error | 0 theo ViewModel mẫu |
| Q3 | 200, 2 products | `Search Succeeded(Q3,[P1,P2])` | success | 2 |

Count 0 ở trạng thái error chỉ là giá trị **hiển thị mặc định của ViewModel mẫu**; không được diễn giải là backend đã trả kết quả rỗng cho Q2.

Nếu `catchError` được đặt ở ngoài `switchMap` rồi trả `of(Search Failed)`, outer pipeline có thể complete sau lỗi Q2 và không xử lý Q3. Bắt lỗi inner bảo đảm công việc sau vẫn được nhận.

### 18.5. Đáp án bài E — Chọn operator

| Trường hợp | Lựa chọn | Lý do |
| --- | --- | --- |
| E1. Search latest wins | `switchMap` | Thay request cũ, chỉ lấy kết quả query mới |
| E2. Một editor chặn double-submit | `exhaustMap` cùng admission guard | Bỏ click mới khi save đang pending |
| E3. Bốn GET độc lập, tối đa 2 đồng thời | `mergeMap(project, 2)` | Chạy song song có giới hạn |
| E4. Ghi thay đổi bắt buộc tuần tự | `concatMap` + queue policy | Không bỏ command, giữ thứ tự |
| E5. A/B độc lập, A/A không trùng | **Concurrency theo profileId** | Một operator trên toàn stream thường không đủ |

Với E4, nếu lệnh ghi đầu tiên có kết quả chưa xác định, chỉ có `concatMap` **chưa giải quyết** việc có nên gửi lệnh sau trước khi đối soát. Với E5, có thể dùng grouping hoặc operation owner per key; cần lifecycle cleanup và correlation ID.

### 18.6. Đáp án bài F — Snapshot/admission

1. Code đọc `form.getRawValue()` ở thời điểm Effect chạy; nếu người dùng đã sửa, HTTP có thể gửi **B thay vì A**, trái ý định khi click.
2. `profileSaveRequested` nên mang `profileId`, `operationId` và **immutable snapshot của draft A** (cùng expected revision nếu server yêu cầu).
3. `concatLatestFrom` phù hợp để đọc **context hiện hành từ Store** khi action đến, ví dụ selected account/feature setting hoặc để xác minh active operation. Nó không thay thế snapshot command khi nghiệp vụ yêu cầu giá trị tại thời điểm user ra lệnh.
4. Không. `ofType` vẫn nhận action B được dispatch dù reducer có thể trả state cũ. Effect cần cùng admission rule/active operation selector hoặc action Accepted thực sự.
5. Nếu reducer đặt `saving=B` còn `exhaustMap` bỏ HTTP B, UI có thể **kẹt mãi** ở saving B; result A có thể bị reducer guard loại vì operation không còn khớp.

Do đó reducer và Effect phải thống nhất điều kiện tiếp nhận command, không chỉ chọn operator theo thói quen.

### 18.7. Đáp án bài G — Per-entity concurrency

Một `exhaustMap` toàn cục nhận **HTTP A1**, bỏ B1 vì A còn pending và bỏ A2 vì A còn pending. Như vậy **B không được lưu**, sai yêu cầu cho phép A/B độc lập.

Thiết kế đúng:

- State map theo `profileId`, mỗi key giữ phase và `activeOperationId`.
- Với A1 pending, command A2 bị chặn hoặc xếp hàng theo policy của A.
- B1 được chấp nhận và HTTP B chạy đồng thời với A1.
- Reducer nhận result theo `profileId/operationId/revision`; result A cũ không làm mất trạng thái của B.
- Adapter/Effect có concurrency theo key hoặc các command owners per profile; không tạo group subscriptions vô hạn mà không có cleanup.

Ba tests tối thiểu: **A1 và B1 đều tạo HTTP**, **A2 không tạo HTTP khi A1 pending** theo policy, và **result stale của A không được ghi đè operation A mới**. Nên thêm test logout/tenant đổi nếu Store scope kéo dài qua phiên đăng nhập.

### 18.8. Đáp án bài H — Reducer, Effect và event độc lập

| Hành vi | Nơi thường phù hợp | Vì sao |
| --- | --- | --- |
| Toast sau Search Failed | ViewModel hoặc `createEffect(...,{dispatch:false})` | Phản hồi presentation từ event đã có |
| Navigate sau Save Succeeded | Effect không dispatch hoặc component phản ứng với state đúng operation | Chỉ đi sau success đã xác nhận |
| Hiện spinner khi Search Requested | Reducer/selector | Từ `kind:'loading'`, không cần action khác |
| Xóa lỗi cũ khi Search Requested | Reducer | State union loading không chứa error cũ |
| Audit Payment Authorized | Event API/adapter thật + telemetry Effect | Có mốc nghiệp vụ với bằng chứng server |

Không phát `Payment Authorized` từ click vì đó mới là yêu cầu thanh toán. Payment backend có thể từ chối, timeout hoặc kết quả chưa xác định. Nếu phát action “authorized” sớm, UI/audit có thể ghi nhận sự kiện **chưa hề được xác minh**.

### 18.9. Đáp án bài I — Ma trận kiểm thử

| Yêu cầu | Mức test phù hợp | Assertion quan trọng |
| --- | --- | --- |
| 1. `ofType` chọn Requested | Marble/Actions unit | Chỉ Requested phát ra sau filter |
| 2. Clear cancel GET | NgRx + HttpTestingController | `request.cancelled===true`, state idle |
| 3. Stale requestId | Pure reducer unit | Trả **cùng state reference** với result sai |
| 4. A error, B success | Effect+HTTP integration hoặc marble | Lỗi A phát Failed; B vẫn được xử lý |
| 5. switchMap unsubscribe A | TestScheduler subscriptions | A unsub tại frame B đến |
| 6. Debounce của component | Angular component test với `fakeAsync/tick` hoặc scheduler | Không dispatch trước ngưỡng, chỉ latest normalized query |
| 7. Payment double-charge | Backend integration/contract | Hai request cùng operation ID không gây hai lần charge |
| 8. Rời route và cleanup | Angular route/provider integration + HTTP test | Subscription ở đúng scope được hủy theo policy |

Một test reducer không chứng minh HTTP đã bị hủy; một test HTTP client cancel không chứng minh server rollback. Mỗi test phải gắn với **điều mà tầng đó thực sự kiểm soát**.

### 18.10. Đáp án bài J — Refactor Effect

Các lỗi/thiếu sót:

1. `setLoading` bị dispatch trong `tap` như action setter kỹ thuật; reducer nên chuyển loading trực tiếp từ `searchRequested`.
2. `map(action => api.search(...))` tạo **Observable lồng**, không tạo result action.
3. Không có `searchSucceeded` khi HTTP trả dữ liệu.
4. `catchError` ở ngoài flattening và không giữ query/requestId thật; có thể kết thúc Effect hoặc tạo error action không tương ứng request.
5. Không có cancellation khi query mới đến theo đúng operator, vì đang dùng `map` chứ không phải `switchMap`.
6. Không xử lý `searchCleared`, nên không chủ động hủy HTTP khi query rỗng.
7. Không có cơ chế chống result stale bằng request ID ở reducer nếu phần state cũng chưa triển khai.

Thiết kế đúng:

~~~text
Search Requested(query,requestId)
  → reducer: loading(query,requestId)
  → Effect ofType(Requested, Cleared) + switchMap
      ↳ Requested → API GET → map Succeeded / catchError inner Failed
      ↳ Cleared → EMPTY (unsub GET hiện hành)
Search Cleared
  → reducer: idle
Search Succeeded/Failed
  → reducer: chỉ chấp nhận đúng active requestId/query
Selector
  → loading, count, message từ state nguồn
~~~

Bảng test tối thiểu:

| Case | Assertion |
| --- | --- |
| A rồi B | HTTP A canceled, chỉ success B được nhận |
| Clear khi A pending | HTTP A canceled, state idle |
| A HTTP error rồi B | Failed A, sau đó Success B, Effect còn sống |
| Result A từ adapter đến sau B | Reducer giữ state B |
| GET trả [] | `kind='success'`, count 0, không phải error |

Không cần action `searchFinished` chỉ để tắt loading. Reducer xử lý `searchSucceeded` và `searchFailed` đã chuyển phase; `searchCleared` đưa về idle. Một action `Search Finished` chỉ hợp lý nếu có sự kiện domain riêng thực sự cần được tiêu thụ và tên/nguồn chứng cứ rõ, **không phải thay thế `finalize` như một “always success”**.

## 19. Checklist review trước khi merge một NgRx Effect

| Câu hỏi kiểm tra | Điều mong muốn |
| --- | --- |
| **Effect nghe nguồn nào?** | Inject `Actions`; không subscribe thủ công Effect output |
| **`ofType` đã đúng action creators chưa?** | Chỉ tác động khi event liên quan xảy ra |
| **Có nhiều action types trong cùng stream không?** | Xử lý đúng từng nhánh/payload union |
| **Action chứa payload gì?** | Đủ query/entity ID/request ID; không lạm dụng data nhạy cảm |
| **Chỉ `ofType` đã đủ validate chưa?** | Không; có guard shape, context và API authorization |
| **Có dùng `map` nhầm để trả Observable không?** | Dùng higher-order flattening operator khi cần I/O |
| **Chọn operator dựa trên gì?** | Latest wins/queue/parallel/drop theo nghiệp vụ |
| **Có yêu cầu hủy khi query rỗng không?** | Clear cũng đến cùng cancellation pipeline |
| **Có cần hủy khi rời route hoặc logout không?** | Có event/provider scope hoặc lifecycle rõ ràng |
| **Một input mới có đến Effect trước debounce không?** | Phân biệt raw input timing và dispatched action timing |
| **Có double-submit không?** | Admission guard + correct operator + backend idempotency |
| **Có nhiều entity độc lập không?** | Scope state/concurrency theo key, không dùng exhaustMap toàn cục mù |
| **HTTP service có trả Observable đúng loại không?** | Effect subscribe qua flattening, không nested subscribe |
| **HTTP result map thành action nào?** | Succeeded chỉ từ response hợp lệ; Failed từ lỗi cụ thể |
| **HTTP trả [] có được xem như lỗi không?** | Không; success-empty khác error |
| **`catchError` đặt ở đâu?** | Trong inner khi outer phải tiếp tục lắng nghe |
| **Có dùng `EMPTY` để nuốt lỗi không?** | Nếu có, owner khác phải xử lý state để không kẹt loading |
| **Có dùng `finalize` để phát success không?** | Không; finalize còn chạy khi unsubscribe |
| **Retry có phù hợp loại request không?** | GET có thể retry theo policy; write cần idempotency/đối soát |
| **Reducer có gọi HTTP hoặc sửa mutable object không?** | Không; immutable pure transition |
| **Result action có correlation không?** | requestId/entityId/operationId, revision khi cần |
| **Reducer có guard result cũ không?** | Chỉ cập nhật nếu active context khớp |
| **Effect có gọi HTTP cho action reducer từ chối không?** | Có admission policy nhất quán |
| **Selector có lưu count/loading bản sao không?** | Dẫn xuất từ state nguồn |
| **Có dùng Signals/AsyncPipe đúng vai trò không?** | Render ViewModel; không sửa đồng thời nhiều sources |
| **Có Effect `dispatch:false` không?** | Chỉ cho side effect không cần action mới |
| **Toast/navigation có trùng hành động không?** | Có correlation/scope; không phản ứng với result cũ |
| **Có đăng ký Effect hai lần không?** | Không; provider đúng application/feature scope |
| **Lỗi connection có bị coi là domain failure không?** | Phân biệt transport và nghiệp vụ |
| **Người dùng đổi tenant/user thì sao?** | Cancel/reset/invalidate đúng context và backend kiểm tra quyền |
| **Có test cancellation không?** | TestScheduler subscriptions/HttpTestingController.cancelled |
| **Có test recovery sau lỗi không?** | A error rồi B success trong cùng Effect |
| **Có test invalid/stale result không?** | Reducer giữ same reference khi result sai |
| **Có test backend contract không?** | Permission, idempotency, version, response schema |

### 19.1. Mẫu review Effect ngắn cho pull request

~~~text
Feature: Product Search
Input actions:
  Search Requested(query, requestId)
  Search Cleared
State owner:
  NgRx productSearch reducer
Concurrency:
  switchMap, latest query wins
Cancellation:
  Request mới hoặc Search Cleared unsubscribe GET cũ
API:
  ProductSearchApi.search(query) -> Observable<Product[]>
Results:
  Search Succeeded(query,requestId,products)
  Search Failed(query,requestId,message)
Error boundary:
  catchError trong HTTP inner
Invariant:
  Result chỉ cập nhật khi requestId và query khớp loading
UI:
  selectProductSearchVm qua selectSignal
Tests:
  ofType filter, reducer stale result, marble subscriptions,
  GET params, clear cancel, error recovery, success-empty
Scope:
  Demo một search pane; app nhiều pane phải thêm paneId/owner riêng
~~~

Mẫu này làm rõ **ofType chọn gì**, **operator giữ hay hủy gì** và **result nào được reducer nhận**. Nếu reviewer phải tìm trong nhiều Effects mới biết tại sao HTTP bị hủy, nên cân nhắc gom hoặc đặt lại boundary theo một owner dễ theo dõi hơn.

### 19.2. Bốn câu hỏi tự kiểm tra cuối bài

1. **Loại action nào được lắng nghe?** → `ofType(...)`.
2. **Khi hai action gần nhau thì công việc nào thắng?** → Higher-order operator và scope.
3. **Sau HTTP response/error, sự kiện nào xuất hiện?** → `map` result action, `catchError` inner.
4. **Response ấy có còn thuộc trạng thái hiện hành không?** → Guard trong reducer bằng query/request/entity/operation ID.

**Kết luận:** Lọc action bằng `ofType` là bước đầu của một NgRx Effect, không phải toàn bộ luồng bất đồng bộ. Sau khi chọn đúng intent, hãy chuyển action thành Observable công việc bằng operator có concurrency phù hợp, đổi response thành **action kết quả có nghĩa**, xử lý lỗi ở đúng ranh giới và để reducer quyết định state hợp lệ. Với tìm kiếm, `switchMap` giúp hủy GET cũ khi query mới hoặc Clear đến; `requestId` giúp reducer chặn kết quả đến muộn; selectors/Signals trình bày loading, success-empty và error mà không tạo hàng loạt setter actions. Với thao tác ghi, phải cân nhắc order, admission, idempotency, kết quả chưa xác định và backend consistency — không lấy client unsubscribe làm bằng chứng rollback. Kiểm thử thuần, marble subscriptions và HttpTestingController cho phép chứng minh **cả việc nào được thực hiện, việc nào bị hủy và state nào thực sự được phép xuất hiện**.









