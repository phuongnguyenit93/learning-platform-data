# Hủy công việc theo action hủy hoặc thay đổi ngữ cảnh

Người dùng đang xem sản phẩm **P-101**. Ứng dụng phát một action để gọi HTTP lấy chi tiết; khi yêu cầu còn chạy, người dùng chọn **P-202**, bấm **Hủy tải**, chuyển sang workspace khác hoặc đăng xuất. Nếu Effect vẫn chấp nhận response P-101, màn hình có thể hiển thị sai sản phẩm, một nút loading có thể không tắt, hoặc dữ liệu của phiên cũ xuất hiện trong phiên mới.

Để tránh điều đó, cần trả lời **hai câu hỏi riêng biệt**:

1. **Công việc bất đồng bộ nào phải dừng?** Một HTTP GET theo entity, một timer retry, một chuỗi polling hay toàn bộ yêu cầu của một phiên?
2. **Kết quả nào còn được phép cập nhật state?** Dù đã cố gắng hủy ở client, reducer vẫn phải kiểm tra danh tính yêu cầu và ngữ cảnh hiện hành trước khi nhận outcome.

Bài học **“Hủy công việc theo action hủy hoặc thay đổi ngữ cảnh”** thuộc chương **NgRx Effects** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, điều phối dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử chuyển đổi trạng thái. Ở đây ta thiết kế hủy theo **action có chủ đích**, **ngữ cảnh nghiệp vụ** và **vòng đời owner**, rồi kiểm thử cả network teardown lẫn bất biến reducer.

Bài bao gồm ví dụ **Angular standalone + NgRx Store/Effects + HttpClient + RxJS + Signals**. Tên file trong các khối mã chỉ mô tả cách tổ chức một feature thực tế; toàn bộ phần học được trình bày trong tài liệu Markdown này.

## 1. Kết quả cần đạt

Sau khi học, bạn có thể:

1. Phân biệt **thay yêu cầu cũ** bằng switchMap, **hủy theo action** bằng takeUntil, **hủy theo scope** khi logout/đổi workspace và **hủy theo owner** khi một injector bị destroy.
2. Xác định đúng **requestId**, **entity key**, **contextId/session generation** và lý do hủy để không cancel nhầm những yêu cầu độc lập.
3. Viết một NgRx Effect xử lý **Load Requested → Success/Failure**, đồng thời dừng khi có **Cancel Requested**, **Context Changed** hoặc **Session Closed**.
4. Hiểu vì sao **unsubscribe** giúp dừng việc quan sát/có thể abort HTTP nhưng **không cam kết rollback server**.
5. Giữ reducer thuần, bất biến, tránh nhận response trễ bằng **requestId + contextId + entityId**.
6. Phân biệt **canceled**, **failed**, **completed** và **stale ignored**, không dùng finalize để báo thành công.
7. Chọn đúng **switchMap, mergeMap, concatMap, exhaustMap**, nhận diện lỗi đặt takeUntil sai cấp và luồng ngầm vẫn sống.
8. Thiết kế policy cho **hai entity chạy song song**, thao tác ghi, polling, retry/backoff và navigation.
9. Kiểm thử HTTP cancellation, chuyển ngữ cảnh, kết quả muộn, lỗi không giết Effect và giới hạn của HttpTestingController.

## 2. Hủy công việc không phải một thao tác duy nhất

Từ “hủy” có nhiều nghĩa tùy boundary:

| Boundary | Điều ngừng lại | Điều KHÔNG được bảo đảm |
| --- | --- | --- |
| **RxJS unsubscribe** | Consumer ngừng nhận giá trị; teardown của nguồn được gọi | Server chưa xử lý thao tác |
| **HttpClient Observable unsubscribe** | Angular HTTP backend có thể abort request đang pending | Server chưa nhận/giao dịch đã rollback |
| **switchMap thay inner** | Inner Observable cũ bị unsubscribe khi outer có emission mới | Mọi công việc khác cùng app đều phải dừng |
| **takeUntil(cancel$)** | Source trước takeUntil bị unsubscribe khi notifier phát | Reducer tự trở về idle nếu không có action cập nhật |
| **Reducer nhận Cancel Requested** | Trạng thái có thể chuyển canceled/idle | HTTP tự ngừng nếu Effect không nghe action |
| **Session reset** | Data cũ bị xóa theo policy và các Effects có thể dừng | Cache khác hoặc backend cũng được xóa nếu chưa lập hợp đồng |
| **DestroyRef / owner teardown** | Subscription/resource thuộc owner được dọn | App-wide NgRx Effect bắt buộc sống theo component |

**Kết luận:** đúng cancellation có ít nhất **hai lớp**: Effect dừng công việc, reducer cấm kết quả cũ ghi đè state. Với dữ liệu nhạy cảm còn cần reset/cache invalidation theo session.

### Tình huống mẫu

~~~text
t=0     action LoadRequested(P-101, requestId=11, context=shop-A)
t=100   HTTP P-101 vẫn pending
t=120   action LoadRequested(P-202, requestId=12, context=shop-A)
t=120   Effect unsubscribe request 11; reducer loading request 12
t=190   HTTP P-202 trả product, reducer success request 12
t=220   callback từ nguồn không hợp tác hủy của request 11
        -> reducer phải bỏ vì ID/ngữ cảnh không còn hiện hành
~~~

Nếu ở t=120 là **ContextChanged(shop-B)** nhưng không có LoadRequested mới, **chỉ switchMap trên LoadRequested không hủy được P-101**. Đó là lý do cần action hủy/ngữ cảnh được nghe riêng qua **takeUntil**.

## 3. Ma trận chọn chính sách cancellation

| Tình huống | Nguyên tắc ưu tiên | Công cụ |
| --- | --- | --- |
| Một ô search, kết quả mới nhất thắng | Hủy truy vấn cũ khi query mới đến | **switchMap** |
| Người dùng bấm **Cancel** mà không có query mới | Dừng source hiện hành theo action hủy | **takeUntil(cancel$)** |
| Đăng xuất/đổi tenant | Dừng mọi việc thuộc scope và xóa dữ liệu cũ | Action session + Effect teardown + reducer reset |
| Hai thẻ P-1/P-2 cùng cần dữ liệu | Không để P-2 hủy P-1 | mergeMap hoặc lanes theo key |
| Refresh P-1 khi đang tải P-1 | Theo policy dedup/replace/queue **của P-1** | Per-key switchMap/registry |
| Ngăn double-click lưu form | Quyết định bỏ/lần lượt hóa, không tự rollback | exhaustMap hoặc concatMap tùy nghiệp vụ |
| Polling thuộc một workspace | Dừng cả timer và HTTP khi workspace đổi | takeUntil ở đúng cấp / switchMap context |
| Component bị destroy nhưng Effect app-wide còn tồn tại | Không phụ thuộc duy nhất vào component destroy | Action kết thúc scope hoặc feature lifetime rõ |
| HTTP 503 rồi người dùng Retry | Retry là lượt logic mới nếu user click | requestId mới, action Retry/Load Requested |
| HTTP timeout hoặc retry delay | Hủy cả công việc đang chờ và timer | teardown bao quanh retry/backoff |

Không có một toán tử RxJS thay thế toàn bộ các quyết định nghiệp vụ này. **Action chỉ diễn tả sự kiện; Effect phải chọn policy theo loại công việc**.

## 4. Ba danh tính để cancel chính xác

Ta cần phân biệt:

~~~text
entityId   = "P-101"       // dữ liệu nào
requestId  = 11            // lượt yêu cầu nào của entity ấy
contextId  = "shop-A"      // workspace / phiên dữ liệu nào
~~~

**entityId** không đủ vì P-101 có thể được refresh hai lần. **requestId** không đủ nếu service tạo lại counter sau login hoặc data thuộc workspace khác. **contextId** không đủ nếu nhiều entity cùng workspace chạy song song.

Trong một feature **chỉ có một chi tiết hiện hành**, khi người dùng chọn P-202 thì P-101 cần dừng. Nhưng trong dashboard **hai thẻ tồn tại độc lập**, P-202 không được hủy P-101. Hai trường hợp cần hai chính sách khác nhau dù cùng backend GET sản phẩm.

### Một số bất biến nên ghi trước khi code

- **CancelRequested** của request 11 không được hủy request 12 đang tải cùng sản phẩm.
- **ContextChanged(shop-B)** làm toàn bộ công việc thuộc shop-A mất quyền ghi.
- **SessionClosed** khiến data private của phiên cũ không còn hiển thị.
- **LoadSucceeded** chỉ hợp lệ nếu state còn loading và **requestId, entityId, contextId** đều khớp.
- **Success** không thể được suy ra từ việc Observable đã teardown.
- Hủy theo thao tác UI và báo lỗi server là **hai outcome khác nghĩa**.

## 5. Action contract: hủy được mô tả thành một sự kiện có danh tính

Ta dùng một ví dụ **Product Detail** có duy nhất một item đang được hiển thị. Action Load Requested thay thế yêu cầu trước; Cancel Requested được người dùng phát ra rõ ràng; Context Changed có thể đến từ router/workspace selector; Session Closed đến từ session owner.

~~~typescript
// product.model.ts
export type Product = {
  id: string;
  name: string;
  price: number;
};

export type ProductFailure = {
  code: 'NETWORK' | 'NOT_FOUND' | 'SERVER' | 'UNKNOWN';
  message: string;
};
~~~

~~~typescript
// product.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';

import type {
  Product,
  ProductFailure,
} from './product.model';

export type LoadIdentity = {
  id: string;
  contextId: string;
  requestId: number;
};

export const ProductPageActions = createActionGroup({
  source: 'Product Page',
  events: {
    'Load Requested': props<LoadIdentity>(),
    'Cancel Requested': props<LoadIdentity>(),
    'Context Changed': props<{ contextId: string }>(),
    'Session Closed': emptyProps(),
  },
});

export const ProductApiActions = createActionGroup({
  source: 'Product API',
  events: {
    'Load Succeeded': props<
      LoadIdentity & { product: Product }
    >(),
    'Load Failed': props<
      LoadIdentity & { failure: ProductFailure }
    >(),
  },
});
~~~

**Các action mang ý nghĩa khác nhau:**

| Action | Ý nghĩa | State mong đợi |
| --- | --- | --- |
| **Load Requested** | Bắt đầu lượt mới hoặc refresh | loading của identity mới |
| **Cancel Requested** | User cố ý bỏ đúng lượt đang chạy | canceled hoặc idle của identity ấy |
| **Context Changed** | Đổi owner dữ liệu | xóa state hiện hành theo context mới |
| **Session Closed** | Kết thúc quyền dùng dữ liệu hiện tại | reset state và hủy tác vụ |
| **Load Succeeded** | Backend trả DTO hợp lệ | success nếu identity vẫn hiện hành |
| **Load Failed** | GET kết thúc với lỗi thật | error nếu identity vẫn hiện hành |

**Không nên tự động phát Load Failed khi người dùng Cancel.** Nếu UI cần thông báo “Đã hủy”, state có thể có nhánh **canceled** hoặc một UI event riêng; đó không phải lỗi mạng.

### Ai cấp requestId?

Một facade/command service cấp ID đơn điệu trong phạm vi app/session:

~~~typescript
// request-ids.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class RequestIds {
  private value = 0;

  next(): number {
    return ++this.value;
  }
}
~~~

Đây là ID nội bộ dành cho **guard state transition**, không phải mã giao dịch hay định danh tracing toàn hệ thống. Nếu dữ liệu thuộc nhiều tab, SSR request hay máy khác, cần mô hình correlation/tenant scope phù hợp hơn. **Không mã hóa email/token vào requestId hoặc contextId**.

## 6. Reducer: hủy trạng thái và bỏ outcome đến muộn

Một reducer thuần có thể chuyển state sang canceled khi nhận đúng **Cancel Requested**, reset trên Context Changed/Session Closed và từ chối mọi response không còn hợp lệ.

~~~typescript
// product.state.ts
import type {
  LoadIdentity,
} from './product.actions';
import type {
  Product,
  ProductFailure,
} from './product.model';

export type ProductRequest =
  | { status: 'idle' }
  | { status: 'loading'; identity: LoadIdentity }
  | {
      status: 'success';
      identity: LoadIdentity;
      product: Product;
    }
  | {
      status: 'error';
      identity: LoadIdentity;
      failure: ProductFailure;
    }
  | {
      status: 'canceled';
      identity: LoadIdentity;
    };

export type ProductFeatureState = {
  contextId: string | null;
  request: ProductRequest;
};

export const initialProductState: ProductFeatureState = {
  contextId: null,
  request: { status: 'idle' },
};
~~~

~~~typescript
// product.reducer.ts
import {
  createFeature,
  createReducer,
  on,
} from '@ngrx/store';

import {
  ProductApiActions,
  ProductPageActions,
} from './product.actions';
import type { LoadIdentity } from './product.actions';
import {
  initialProductState,
} from './product.state';
import type {
  ProductFeatureState,
} from './product.state';

function isSameIdentity(
  a: LoadIdentity,
  b: LoadIdentity,
): boolean {
  return (
    a.id === b.id &&
    a.contextId === b.contextId &&
    a.requestId === b.requestId
  );
}

function isActive(
  state: ProductFeatureState,
  identity: LoadIdentity,
): boolean {
  return (
    state.request.status === 'loading' &&
    state.contextId === identity.contextId &&
    isSameIdentity(state.request.identity, identity)
  );
}

export const productReducer = createReducer(
  initialProductState,

  on(ProductPageActions.contextChanged, (
    _state,
    { contextId },
  ): ProductFeatureState => ({
    contextId,
    request: { status: 'idle' },
  })),

  on(ProductPageActions.loadRequested, (
    state,
    identity,
  ): ProductFeatureState => {
    if (state.contextId !== identity.contextId) {
      // Action thuộc context khác: không cấp quyền ghi.
      return state;
    }

    return {
      ...state,
      request: {
        status: 'loading',
        identity: {
          id: identity.id,
          contextId: identity.contextId,
          requestId: identity.requestId,
        },
      },
    };
  }),

  on(ProductPageActions.cancelRequested, (
    state,
    identity,
  ): ProductFeatureState => {
    if (!isActive(state, identity)) return state;

    return {
      ...state,
      request: {
        status: 'canceled',
        identity: state.request.identity,
      },
    };
  }),

  on(ProductApiActions.loadSucceeded, (
    state,
    { product, ...identity },
  ): ProductFeatureState => {
    if (!isActive(state, identity)) return state;

    return {
      ...state,
      request: {
        status: 'success',
        identity,
        product,
      },
    };
  }),

  on(ProductApiActions.loadFailed, (
    state,
    { failure, ...identity },
  ): ProductFeatureState => {
    if (!isActive(state, identity)) return state;

    return {
      ...state,
      request: {
        status: 'error',
        identity,
        failure,
      },
    };
  }),

  on(ProductPageActions.sessionClosed, (): ProductFeatureState => ({
    contextId: null,
    request: { status: 'idle' },
  })),
);

export const productFeature = createFeature({
  name: 'productDetail',
  reducer: productReducer,
});
~~~

**Bất biến trọng tâm:** không có action outcome nào được chấp nhận khi request đã **canceled**, **success**, **error**, hoặc context đã đổi. Tức là cả callback đến trễ và outcome bị phát hai lần đều không thay đổi state sau khi đã có terminal outcome.

Đoạn reducer ưu tiên dễ học: action **Context Changed** reset mọi trạng thái của product detail. Với cache theo nhiều key hoặc snapshot user cần giữ qua navigation, có thể thay chính sách reset, nhưng **phải giữ việc phân vùng theo context và chặn stale outcomes**.

### Điều kiện lộ ra một bug tiềm ẩn

Nếu reducer từ chối **Load Requested** vì sai contextId nhưng Effect vẫn tự gọi HTTP cho action đó, ta có một công việc **không có owner state hợp lệ**. Vì vậy, facade/Effect cần validate input hoặc Effect có thể kiểm tra current Store trước khi gọi HTTP. Các ví dụ tiếp theo giả định caller dispatch **Context Changed** trước **Load Requested** thuộc context mới; mục kiểm thử sẽ bao phủ trường hợp lệch ngữ cảnh.

## 7. Facade điều phối lựa chọn, hủy và session

Component nên phát **ý định** qua một boundary chung thay vì tự chế requestId ở nhiều nơi.

~~~typescript
// product.facade.ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';

import { ProductPageActions } from './product.actions';
import type { LoadIdentity } from './product.actions';
import { RequestIds } from './request-ids';

@Injectable()
export class ProductFacade {
  private readonly store = inject(Store);
  private readonly ids = inject(RequestIds);

  private contextId: string | null = null;
  private active: LoadIdentity | null = null;

  changeContext(contextId: string): void {
    if (this.contextId === contextId) return;

    this.contextId = contextId;
    this.active = null;

    this.store.dispatch(
      ProductPageActions.contextChanged({ contextId }),
    );
  }

  load(id: string): void {
    if (!this.contextId || !id.trim()) return;

    const identity: LoadIdentity = {
      id: id.trim(),
      contextId: this.contextId,
      requestId: this.ids.next(),
    };

    this.active = identity;
    this.store.dispatch(
      ProductPageActions.loadRequested(identity),
    );
  }

  cancel(): void {
    if (!this.active) return;

    const identity = this.active;
    this.active = null;

    this.store.dispatch(
      ProductPageActions.cancelRequested(identity),
    );
  }

  closeSession(): void {
    this.active = null;
    this.contextId = null;
    this.store.dispatch(ProductPageActions.sessionClosed());
  }
}
~~~

**Giới hạn có chủ đích:** trường **active** trong facade ghi lại *lượt cuối được yêu cầu*, không phải chứng cứ request còn pending; nó có thể vẫn giữ identity sau khi HTTP đã success/error. Reducer sẽ bỏ **Cancel Requested** gửi cho một request không còn loading. Trong hệ thống lớn, có thể đọc **select current request** từ Store để tránh trạng thái duplicate, hoặc thiết kế riêng **cancelCurrent()** lấy identity từ selector. Nếu nhiều consumer có quyền dispatch, phải thống nhất một owner, không tạo nhiều facade instances quản cùng slice bằng state local mâu thuẫn.

**SessionClosed** chỉ được phát khi session owner thực sự kết thúc phiên. Việc một component đóng popover hoặc đi sang trang khác không mặc định đồng nghĩa user logout.


## 8. API boundary và error mapping: hủy GET nhưng không che giấu lỗi thật

NgRx Effect không cần biết cấu trúc chi tiết của HttpClient ở mọi nơi. Một API service trả Observable dữ liệu:

~~~typescript
// product.api.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
  HttpErrorResponse,
} from '@angular/common/http';
import type {
  Product,
  ProductFailure,
} from './product.model';

@Injectable({ providedIn: 'root' })
export class ProductApi {
  private readonly http = inject(HttpClient);

  getById(id: string, contextId: string) {
    return this.http.get<Product>(
      '/api/products/' + encodeURIComponent(id),
      {
        // Chỉ là ví dụ định tuyến context trên client:
        // server vẫn PHẢI xác thực quyền với context.
        params: { workspace: contextId },
      },
    );
  }
}

export function toSafeProductFailure(
  error: unknown,
): ProductFailure {
  if (!(error instanceof HttpErrorResponse)) {
    return {
      code: 'UNKNOWN',
      message: 'Không thể tải thông tin sản phẩm.',
    };
  }

  if (error.status === 0) {
    return {
      code: 'NETWORK',
      message: 'Không thể kết nối tới máy chủ.',
    };
  }

  if (error.status === 404) {
    return {
      code: 'NOT_FOUND',
      message: 'Không tìm thấy sản phẩm.',
    };
  }

  if (error.status >= 500) {
    return {
      code: 'SERVER',
      message: 'Máy chủ đang gặp sự cố.',
    };
  }

  return {
    code: 'UNKNOWN',
    message: 'Không thể tải thông tin sản phẩm.',
  };
}
~~~

Không đưa thẳng **HttpErrorResponse** hay response body vào action. Một lỗi từ proxy có thể chứa URL, stack trace, thông tin backend không phù hợp để render/log. **ProductFailure** là plain object có mã hữu hạn và thông điệp an toàn.

### Một contextId do client gửi không chứng minh quyền

Vì contextId có thể lấy từ URL hoặc state client, backend phải **xác thực session và kiểm tra quyền truy cập sản phẩm theo workspace**. NgRx reducer chặn dữ liệu lạc ngữ cảnh vì tính nhất quán UX, không phải thay cơ chế phân quyền server.

## 9. Effect chính: switchMap kết hợp takeUntil theo action hủy

Ta cần đồng thời thỏa ba điều kiện:

1. **Load Requested mới** thay HTTP của Load Requested cũ trong màn hình chỉ có một item hiện hành.
2. **Cancel Requested** chỉ hủy đúng lượt mà user định hủy, không hủy request mới đã thay thế.
3. **Context Changed** và **Session Closed** hủy mọi request thuộc màn hình/ngữ cảnh trước, ngay cả khi không có Load Requested tiếp theo.

### 9.1. Chặn công việc không có owner state trước khi gửi HTTP

NgRx Effects quan sát action sau khi reducer xử lý. Ta có thể đọc một snapshot của feature state để tránh gọi HTTP cho **Load Requested** mà reducer từ chối vì context không khớp.

~~~typescript
// product.effects.ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';

import {
  catchError,
  filter,
  map,
  of,
  switchMap,
  takeUntil,
  withLatestFrom,
} from 'rxjs';

import {
  ProductApiActions,
  ProductPageActions,
} from './product.actions';
import type { LoadIdentity } from './product.actions';
import { productFeature } from './product.reducer';
import {
  ProductApi,
  toSafeProductFailure,
} from './product.api';

function sameLoad(
  a: LoadIdentity,
  b: LoadIdentity,
): boolean {
  return (
    a.id === b.id &&
    a.contextId === b.contextId &&
    a.requestId === b.requestId
  );
}

@Injectable()
export class ProductDetailEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(ProductApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ProductPageActions.loadRequested),

      // Store đã nhận action và reducer đã cập nhật trạng thái.
      withLatestFrom(
        this.store.select(productFeature.selectRequest),
        this.store.select(productFeature.selectContextId),
      ),

      // Không khởi tạo một GET cho action đã bị reducer bỏ.
      filter(([identity, request, contextId]) =>
        request.status === 'loading' &&
        contextId === identity.contextId &&
        sameLoad(request.identity, identity),
      ),

      // Một detail đang xem: load mới thay load cũ.
      switchMap(([identity]) => {
        const stop$ = this.actions$.pipe(
          ofType(
            ProductPageActions.cancelRequested,
            ProductPageActions.contextChanged,
            ProductPageActions.sessionClosed,
          ),

          filter((action) => {
            if (
              action.type ===
              ProductPageActions.cancelRequested.type
            ) {
              // Đóng đúng một lượt, không hủy nhầm lượt mới.
              return sameLoad(action, identity);
            }

            // Đổi context hoặc logout: hủy mọi lượt cũ.
            return true;
          }),
        );

        return this.api.getById(
          identity.id,
          identity.contextId,
        ).pipe(
          map((product) =>
            ProductApiActions.loadSucceeded({
              ...identity,
              product,
            }),
          ),

          // Catch trong inner để lỗi GET không giết Effect.
          catchError((error: unknown) =>
            of(ProductApiActions.loadFailed({
              ...identity,
              failure: toSafeProductFailure(error),
            })),
          ),

          // Phải đứng trên INNER HTTP (sau catchError).
          takeUntil(stop$),
        );
      }),
    ),
  );
}
~~~

**Vì sao cần cả ba nhánh?**

- **switchMap** cho logic *latest load wins*: khi một Load Requested hợp lệ mới đến, inner của lần trước được unsubscribe.
- **takeUntil(stop$)** cho *explicit cancel/context teardown* không cần có load mới. Notifier theo dõi **Cancel Requested**, **Context Changed**, **Session Closed** trong thời gian GET đang hoạt động.
- **Reducer** từ chối outcome không còn khớp state hiện hành, kể cả khi một nguồn khác không hợp tác hủy.

**Nếu chỉ dùng switchMap**, người dùng bấm **Cancel** hoặc logout mà không phát Load Requested mới sẽ không tự làm inner HTTP ngừng. **Nếu chỉ dùng takeUntil** nhưng không phát action hủy khi chọn item mới, HTTP của item cũ có thể tiếp tục chạy và tiêu thụ tài nguyên.

### 9.2. Thứ tự các operator tạo khác biệt

Đặt **takeUntil(stop$)** ở **trong inner HTTP** như trên giúp notifier unsubscribe đúng GET đang chạy. Với một pipeline tổng quát có toán tử tạo inner (switchMap, mergeMap, concatMap, exhaustMap), cần phân biệt **hủy outer action stream** với **hủy inner work**.

Sai hoặc thiếu an toàn khi muốn hủy tất cả inner đang chạy:

~~~typescript
// Không đủ để dừng mọi inner khi outer chỉ COMPLETE.
actions$.pipe(
  takeUntil(stop$),
  mergeMap((action) =>
    api.getById(action.id, action.contextId),
  ),
);
~~~

Khi outer complete, **mergeMap** có thể tiếp tục đợi inner đang chạy hoàn thành thay vì unsubscribe chúng. Muốn stop hủy cả chuỗi (outer + tất cả inner), có thể đặt **takeUntil ở sau mergeMap**:

~~~typescript
actions$.pipe(
  mergeMap((action) =>
    api.getById(action.id, action.contextId),
  ),
  takeUntil(stop$),
);
~~~

**Nhưng:** một **Effect app-wide** không nên tự hoàn tất vĩnh viễn khi có một action Cancel hoặc logout, nếu sau đó còn phải xử lý session mới. Đặt takeUntil(stop$) ngoài cùng của toàn Effect khiến Effect kết thúc và **không tự đăng ký trở lại**. Trong ví dụ chính, takeUntil nằm ở **inner work** để Effect tiếp tục nghe Load Requested mới sau hủy.

### 9.3. Sự kiện hủy không tự sinh outcome action

Khi **takeUntil** phát, Observable inner bị unsubscribe, không tự phát Load Failed hoặc Load Succeeded. **Reducer đã trực tiếp xử lý Cancel Requested, Context Changed hoặc Session Closed** nên state không còn loading. Cách này tránh phát thêm một action teardown có thể chạy *sau* một Load Requested mới và vô tình ghi sai state.

Nếu nghiệp vụ cần **canceled acknowledgment** từ data layer, dùng action riêng có identity, reducer guard và policy rõ. Không suy diễn user đã bấm hủy chỉ từ việc HTTP không emit.

## 10. Timeline với nhiều nguồn hủy

### 10.1. Người dùng bấm Cancel trong lúc GET pending

~~~text
t0   ContextChanged(shop-A)    -> state idle, context shop-A
t1   LoadRequested(P-1, id=11) -> state loading, HTTP GET bắt đầu
t2   CancelRequested(P-1,11)  -> state canceled
t2   stop$ emit               -> HTTP GET unsubscribe
t3   Lỗi/callback cũ (nếu vẫn xuất hiện) -> reducer ignored
~~~

Ở t2, **UI có thể hiển thị “Đã hủy tải”** thay vì “Không thể kết nối”. Cancellation do thao tác user không phải lỗi server; monitoring cũng không nên báo incident 500 cho nó.

### 10.2. Người dùng chọn item khác

~~~text
t0   LoadRequested(P-1, 11) -> GET P-1 đang chạy
t1   LoadRequested(P-2, 12) -> switchMap unsubscribe P-1
t1   Reducer loading P-2
t2   P-2 thành công          -> success P-2
~~~

Không cần phát **CancelRequested(P-1,11)** bổ sung nếu policy **Load Requested mới tự thay lượt trước** đã rõ. Nếu cần đo nguyên nhân hủy trong telemetry, thêm logic instrumentation có reason **superseded**, không đồng nhất nó với hành động người dùng bấm Cancel.

### 10.3. User cancel lượt cũ sau khi lượt mới bắt đầu

~~~text
t0   LoadRequested(P-1, id=11)
t1   LoadRequested(P-1, id=12) -> GET 11 đã bị thay
t2   CancelRequested(P-1, id=11) -> KHÔNG hủy GET 12
t3   GET 12 thành công -> success đúng lượt
~~~

**stop$ so đủ identity** giúp tránh một race UI: nút Cancel từ request cũ, dialog đóng muộn hoặc event trễ không được hủy lượt mới chỉ vì entityId giống nhau.

### 10.4. Đổi workspace mà không tải item mới

~~~text
t0   ContextChanged(shop-A)
t1   LoadRequested(P-1, 11, shop-A)
t2   ContextChanged(shop-B) -> reducer idle ở shop-B
t2   stop$ hủy GET thuộc shop-A
t3   Không có Load Requested mới
~~~

Nếu chỉ có switchMap trên Load Requested, GET shop-A có thể tiếp tục. Vì vậy **Context Changed cần được nghe như cancellation event riêng**, kể cả khi UI chưa quyết định tải dữ liệu gì ở shop-B.

### 10.5. Logout

~~~text
t0   LoadRequested(P-1,11,shop-A)
t1   SessionClosed -> contextId=null, state idle, xóa DTO
t1   Effect stop$ unsubscribe GET
t2   Session mới chỉ được phép đọc/tải dữ liệu mới
~~~

**Ghi chú bảo mật:** reset một feature không tự xóa mọi cache HTTP hoặc dữ liệu các feature khác. Session owner cần phát reset hoặc invalidation tới toàn bộ nơi lưu data user-scoped; backend vẫn quyết định quyền truy cập thật.

## 11. Chọn operator theo semantics nghiệp vụ

| Operator | A đang chạy, B đến | Điểm mạnh | Rủi ro nếu dùng sai |
| --- | --- | --- | --- |
| **switchMap** | Unsubscribe A, chạy B | Search/detail một selection | Hủy nhầm request độc lập hoặc mutation |
| **mergeMap** | A và B chạy song song | Nhiều entity/side effect độc lập | Phải quản race, concurrency và cancel theo key |
| **concatMap** | Đợi A xong mới bắt đầu B | Thực hiện lệnh theo thứ tự | Queue dài, công việc cũ làm B chờ |
| **exhaustMap** | B bị bỏ khi A đang chạy | Chặn double-click/submit lặp khi policy cho phép | B là ý định quan trọng nhưng bị bỏ |
| **takeUntil** | Hủy khi notifier phát | Cancel, logout, context scope | Dùng sai cấp làm Effect chết hoặc inner còn sống |
| **takeUntilDestroyed** | Hủy theo Angular DI owner | Subscription của component/scoped service | Không thay cancel theo action trong root Effect |

**Không có toán tử nào là “đúng cho mọi Effect”.** Đặt semantics trước, chọn toán tử sau. Nếu cần yêu cầu A và B phải đồng thời, **global switchMap sai** ngay cả khi code ngắn và “không có memory leak”.


## 12. Nhiều entity độc lập: cancel đúng key thay vì global switchMap

Một dashboard đồng thời hiển thị thẻ **P-1** và **P-2**. Người dùng đóng P-1 nhưng P-2 vẫn phải tải tiếp. **ProductDetailEffects** ở phần 9 cố ý dùng một selection hiện hành, nên **không được dùng nguyên xi** cho dashboard.

### 12.1. Thiết kế state theo key

~~~typescript
type CardLoadState =
  | { status: 'idle' }
  | { status: 'loading'; requestId: number }
  | {
      status: 'success';
      requestId: number;
      product: Product;
    }
  | {
      status: 'error';
      requestId: number;
      message: string;
    };

type CardsFeatureState = {
  contextId: string | null;
  byId: Readonly<Record<string, CardLoadState>>;
};

// Trạng thái ví dụ:
// byId['P-1'] = {status:'loading', requestId:11}
// byId['P-2'] = {status:'success', requestId:12, product:...}
~~~

Mỗi action outcome cần **id + requestId + contextId**. Reducer chỉ sửa **bucket của đúng id** và chỉ khi requestId là lượt đang chờ. Response P-1 không được thay loading, error hoặc product P-2.

### 12.2. Action contract cho nhiều thẻ

~~~typescript
// cards.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';
import type { Product } from './product.model';

export type CardIdentity = {
  id: string;
  contextId: string;
  requestId: number;
};

export const CardsActions = createActionGroup({
  source: 'Product Cards',
  events: {
    'Load Requested': props<CardIdentity>(),
    'Cancel Requested': props<CardIdentity>(),
    'Context Changed': props<{ contextId: string }>(),
    'Session Closed': emptyProps(),
    'Load Succeeded': props<
      CardIdentity & { product: Product }
    >(),
    'Load Failed': props<
      CardIdentity & { message: string }
    >(),
  },
});
~~~

### 12.3. mergeMap chạy song song, takeUntil chọn đúng request

~~~typescript
// cards.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  catchError,
  filter,
  map,
  mergeMap,
  of,
  takeUntil,
} from 'rxjs';

import { CardsActions } from './cards.actions';
import type { CardIdentity } from './cards.actions';
import { ProductApi } from './product.api';

function sameCardRequest(
  a: CardIdentity,
  b: CardIdentity,
): boolean {
  return (
    a.id === b.id &&
    a.contextId === b.contextId &&
    a.requestId === b.requestId
  );
}

@Injectable()
export class CardsEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(ProductApi);

  readonly loadCards$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CardsActions.loadRequested),

      // P-1 và P-2 được phép chạy song song.
      mergeMap((identity) => {
        const stop$ = this.actions$.pipe(
          ofType(
            CardsActions.loadRequested,
            CardsActions.cancelRequested,
            CardsActions.contextChanged,
            CardsActions.sessionClosed,
          ),
          filter((action) => {
            if (
              action.type === CardsActions.loadRequested.type
            ) {
              // Refresh cùng key thay lượt cũ. Key khác độc lập.
              return (
                action.id === identity.id &&
                action.contextId === identity.contextId &&
                action.requestId !== identity.requestId
              );
            }

            if (
              action.type === CardsActions.cancelRequested.type
            ) {
              return sameCardRequest(action, identity);
            }

            // Đổi workspace/logout hủy mọi thẻ context cũ.
            return true;
          }),
        );

        return this.api.getById(
          identity.id,
          identity.contextId,
        ).pipe(
          map((product) =>
            CardsActions.loadSucceeded({
              ...identity,
              product,
            }),
          ),
          catchError(() =>
            of(CardsActions.loadFailed({
              ...identity,
              message: 'Không tải được thẻ sản phẩm.',
            })),
          ),
          takeUntil(stop$),
        );
      }),
    ),
  );
}
~~~

**Điều kiện thiết kế** cho Effect này:

- **P-1 và P-2** chạy song song vì mergeMap tạo các inner độc lập.
- **CancelRequested(P-1,11)** chỉ unsubscribe inner có cùng identity, không ảnh hưởng P-2.
- **LoadRequested(P-1,13)** dừng inner P-1 với requestId 11, còn P-2 chạy tiếp.
- **ContextChanged/SessionClosed** hủy mọi inner cũ đang chạy.
- Reducer **byId[id]** phải từ chối outcome cũ, reset bucket khi context thay đổi và xóa data user-scoped khi logout.

**Ví dụ trên tập trung vào Effect.** Nó chưa bao gồm reducer/dashboard state hoàn chỉnh hoặc dedup trường hợp cùng một action phát hai lần với **chính requestId**. Producer phải cấp ID duy nhất, reducer phải kiểm tra requestId, và dashboard có thể cần concurrency limit.

### 12.4. Vì sao một CancelRequested không được hủy mọi thứ?

Sai:

~~~typescript
mergeMap((identity) =>
  api.getById(identity.id, identity.contextId).pipe(
    takeUntil(
      actions$.pipe(
        ofType(CardsActions.cancelRequested),
      ),
    ),
  ),
);
~~~

Chỉ cần đóng P-1, **mọi inner** có cùng notifier sẽ unsubscribe, bao gồm P-2. Cần **filter theo entity + requestId + context** cho cancellation của từng request.

### 12.5. Trường hợp cần deduplicate thay vì replace

Hai widget cùng hiển thị **P-1** và đều gọi Load Requested. Nếu muốn dùng chung một HTTP GET:

- Dùng **shared data service/query cache** với key theo contextId và entityId, có TTL/refCount phù hợp.
- Hoặc tạo **request registry theo key** quản consumer và in-flight subscription.
- Hoặc dùng **groupBy theo key** với lane switchMap/dedup, đồng thời quản thời gian sống của group.

**groupBy không phải cache miễn phí.** Nếu mỗi entity từng xuất hiện tạo group sống đến khi outer Actions stream complete, số group có thể tăng trong ứng dụng sống lâu. Cần duration/eviction/cancellation policy; **hoàn tất outer grouped Observable không tự bảo đảm hủy inner đang chạy** nếu takeUntil đặt sai cấp.

## 13. Hủy khi ngữ cảnh đổi: URL, workspace và user session

“Ngữ cảnh” không chỉ là **route param**. Một request có thể phụ thuộc:

- **Route productId**: chuyển từ P-1 sang P-2.
- **Workspace/tenant**: cùng P-1 nhưng data/price/permission khác.
- **User session**: user A logout, B login.
- **Language/locale/currency**: cùng entity nhưng response khác.
- **Active filters**: kết quả search cũ không còn được hiển thị.
- **Permission generation**: quyền bị thu hồi khi route vẫn tồn tại.

### 13.1. Khái niệm scope generation

~~~text
Session generation S-1:
    workspace=shop-A
    product=P-1
    requestId=101
        |
        | logout / context transition
        v
Session generation S-2:
    workspace=shop-B
    product=P-1
    requestId=102
~~~

Cùng id sản phẩm **P-1** không đồng nghĩa cùng dữ liệu. Với state/cache có quyền riêng tư, nên có **scope/session generation** hoặc reset đủ mạnh để không dùng response S-1 cho S-2.

### 13.2. Không hủy mù quáng khi Router NavigationStart

Người dùng bấm link mới có thể phát **NavigationStart** nhưng navigation sau đó bị guard từ chối, redirect hoặc thay thế. Nếu hủy mọi HTTP tại NavigationStart, bạn có thể hủy dữ liệu của **route vẫn đang hiển thị** vì cuối cùng người dùng không rời trang.

Nên chọn sự kiện phản ánh **ngữ cảnh đã được commit**:

- **ActivatedRoute.paramMap/queryParamMap** khi Router đã đưa tham số mới tới route.
- Action **Workspace Changed** sau khi ứng dụng thật sự chọn workspace mới.
- **Session Closed** do session owner phát sau quyết định kết thúc phiên.
- Một **route/feature exit event** có policy rõ khi cần hủy ngay khi rời feature.

Nếu muốn hủy ngay khi bắt đầu điều hướng, phải có policy cho **navigation canceled/rolled back**; không giả định mọi NavigationStart thành công.

### 13.3. Quyền truy cập vẫn thuộc backend

Khi chuyển shop-A → shop-B, reducer/Effect cần tránh lộ data shop-A trong view B. Nhưng việc user sửa contextId ở client rồi gửi **workspace=shop-B** không đủ để được đọc data shop-B. **Server phải xác thực session và authorization theo mỗi API**.


## 14. Kết hợp Router, NgRx và Angular Signals

Component có thể phản ứng với **ActivatedRoute.paramMap** và service chọn workspace để dispatch context/load actions. Store.selectSignal giúp render trạng thái, còn **takeUntilDestroyed** quản subscription vào params.

### 14.1. WorkspaceContext service tối giản

~~~typescript
// workspace-context.service.ts
import { Injectable } from '@angular/core';
import { BehaviorSubject } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class WorkspaceContext {
  private readonly currentSubject =
    new BehaviorSubject<string>('shop-A');

  readonly contextId$ = this.currentSubject.asObservable();

  select(contextId: string): void {
    if (contextId && this.currentSubject.value !== contextId) {
      this.currentSubject.next(contextId);
    }
  }
}
~~~

Service chỉ minh họa luồng đổi context. Ứng dụng thật có thể lấy context từ session store, Router hoặc Signal; cần policy về quyền và privacy. Không mặc định một workspace ID từ URL là đáng tin.

### 14.2. Component nối route, workspace và facade

~~~typescript
// product-detail.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  combineLatest,
  distinctUntilChanged,
  map,
} from 'rxjs';

import { WorkspaceContext } from './workspace-context.service';
import { ProductFacade } from './product.facade';
import { productFeature } from './product.reducer';

@Component({
  standalone: true,
  selector: 'app-product-detail',
  providers: [ProductFacade],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './product-detail.html',
})
export class ProductDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly workspace = inject(WorkspaceContext);
  private readonly facade = inject(ProductFacade);
  private readonly store = inject(Store);
  private readonly destroyRef = inject(DestroyRef);

  readonly request = this.store.selectSignal(
    productFeature.selectRequest,
  );

  constructor() {
    combineLatest([
      this.route.paramMap,
      this.workspace.contextId$,
    ]).pipe(
      map(([params, contextId]) => ({
        id: params.get('id'),
        contextId,
      })),
      distinctUntilChanged(
        (before, after) =>
          before.id === after.id &&
          before.contextId === after.contextId,
      ),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(({ id, contextId }) => {
      this.facade.changeContext(contextId);

      if (id) {
        this.facade.load(id);
      }
    });

    // Chỉ cancel khi policy nói request thuộc riêng view này.
    this.destroyRef.onDestroy(() => {
      this.facade.cancel();
    });
  }

  cancel(): void {
    this.facade.cancel();
  }
}
~~~

~~~html
@let current = request();

@switch (current.status) {
  @case ('idle') {
    <p>Chưa tải sản phẩm.</p>
  }
  @case ('loading') {
    <p role="status">Đang tải sản phẩm...</p>
    <button type="button" (click)="cancel()">Hủy tải</button>
  }
  @case ('canceled') {
    <p>Đã hủy tải sản phẩm.</p>
  }
  @case ('error') {
    <p role="alert">{{ current.failure.message }}</p>
  }
  @case ('success') {
    <h1>{{ current.product.name }}</h1>
    <p>Giá: {{ current.product.price }}</p>
  }
}
~~~

**takeUntilDestroyed trong component dọn subscription quan sát route/workspace**, không tự hủy HTTP của NgRx Effect app-wide. Ví dụ phát **Cancel Requested** khi component destroy vì policy nói request này thuộc view. Nếu feature cần một request tiếp tục để phục vụ consumer khác, không cancel trên onDestroy; quản quyền sở hữu ở data layer chia sẻ.

**Caveat khi có nhiều instance component:** ProductFacade được cung cấp theo component nhưng productFeature vẫn là một **shared NgRx slice**. Hai ProductDetail cùng render có thể giẫm selection. Cần state theo instanceId hoặc scoped data store nếu nhiều panel độc lập. Khai báo providers: [ProductFacade] không tạo hai NgRx Store độc lập.

### 14.3. Vì sao không dùng Angular Signal effect để tự sửa Store?

Không cần một Signal effect để theo dõi request selector rồi dispatch **Load Succeeded** hoặc copy result vào WritableSignal khác. **Reducer là owner của kết quả**, component đọc selector; UI callback chỉ phát intent.

Nếu dùng Angular effect để đồng bộ Router Signal sang action, phải chống vòng lặp **Store → Signal effect → Store** và hiểu thời điểm effect được chạy. Boundary **route params → action** đơn hướng thường dễ kiểm thử hơn.

## 15. Retry, backoff và hủy cả timer chờ

Giả sử GET thất bại với lỗi mạng/503 và Effect retry có giới hạn. User bấm Cancel khi đang **đợi 500 ms trước lần retry**. Hủy phải cắt cả **retry timer**, không chỉ GET trước đó.

### 15.1. Retry có chọn lọc cho GET

~~~typescript
import { HttpErrorResponse } from '@angular/common/http';
import {
  retry,
  throwError,
  timer,
} from 'rxjs';

function transientRetry<T>() {
  return retry<T>({
    count: 2,

    delay: (error: unknown, retryIndex: number) => {
      const transient =
        error instanceof HttpErrorResponse &&
        (
          error.status === 0 ||
          error.status === 429 ||
          error.status >= 500
        );

      if (!transient) {
        return throwError(() => error);
      }

      const waitMs = Math.min(
        250 * Math.pow(2, retryIndex - 1),
        2000,
      );

      return timer(waitMs);
    },
  });
}
~~~

Đây là helper minh họa cho **GET idempotent**, tối đa **2 retries sau lần đầu** = **3 HTTP attempts** khi các lượt trước đều lỗi. Hai retries không nhất thiết tương đương 3 action Load Requested; đó có thể là một logical load với nhiều network attempts.

### 15.2. Đặt takeUntil sau retry để bao trùm delay

~~~typescript
return api.getById(id, contextId).pipe(
  transientRetry<Product>(),

  map((product) =>
    ProductApiActions.loadSucceeded({
      id,
      contextId,
      requestId,
      product,
    }),
  ),

  catchError((raw) =>
    of(ProductApiActions.loadFailed({
      id,
      contextId,
      requestId,
      failure: toSafeProductFailure(raw),
    })),
  ),

  // Bao trùm GET và timer của retry.
  takeUntil(stop$),
);
~~~

Khi stop$ phát trong lúc HTTP đang pending hoặc timer đang chờ, subscription được teardown và không mở attempt mới. Nếu chỉ hủy một inner GET nhưng **timer hoặc queue** nằm bên ngoài vẫn sống, work có thể tiếp tục về sau.

**Chú ý:** helper transientRetry ở trên chỉ retry với HttpErrorResponse có status phù hợp. Với production cần jitter, giới hạn tổng thời gian, kiểm soát 429 Retry-After theo hợp đồng backend, cũng như xem xét network công cộng/mạng di động. Không retry tự động HTTP mutation chỉ vì code mẫu GET có retry.

### 15.3. Timeout, retry và cancel là các chính sách khác nhau

- **timeout** giới hạn thời gian chờ một attempt hoặc toàn logical work tùy vị trí trong pipeline.
- **retry** quyết định loại lỗi và số lần thử lại.
- **takeUntil** cắt work khi business context kết thúc.
- **catchError** chuyển lỗi cuối cùng còn lại thành failure action.

Không đặt retry vô hạn trong route guard, resolver hoặc NgRx Effect mà không có cancellation policy; người dùng có thể mắc kẹt loading.

## 16. Polling và stream dài: dừng cả vòng lặp khi context kết thúc

Polling thường tạo luồng timer rồi mở HTTP nhiều lần. Nếu chỉ hủy HTTP lượt đang chạy nhưng để timer tiếp tục, vài giây sau lại có GET mới.

### 16.1. Poll dữ liệu mỗi 5 giây

~~~typescript
import {
  EMPTY,
  catchError,
  exhaustMap,
  takeUntil,
  timer,
} from 'rxjs';

// api, id, contextId, stop$ do feature owner cung cấp.
const polling$ = timer(0, 5000).pipe(
  // Không mở GET mới nếu GET trước chưa xong.
  exhaustMap(() =>
    api.getById(id, contextId).pipe(
      catchError(() => EMPTY),
    ),
  ),

  // Sau exhaustMap: hủy cả timer và HTTP hiện hành.
  takeUntil(stop$),
);
~~~

Đoạn này bỏ qua lỗi của một tick và tiếp tục polling. Ứng dụng thật có thể cần state **offline/degraded**, exponential backoff, ngừng sau nhiều lần lỗi, dừng khi document không visible và giới hạn tải backend.

### 16.2. Chọn flattening operator đúng cho polling

- **switchMap** trên timer sẽ hủy GET nếu GET mất hơn 5 giây; mạng chậm có thể không bao giờ lấy được kết quả.
- **mergeMap** có thể làm nhiều GET polling chồng nhau.
- **concatMap** xếp tick vào hàng; khi server chậm, queue có thể tăng.
- **exhaustMap** bỏ tick mới khi GET trước còn chạy, thường là một policy hợp lý.
- **takeUntil sau exhaustMap** dừng timer và inner đang mở khi context kết thúc.

### 16.3. WebSocket và stream không tự hoàn tất

Với WebSocket hoặc event stream lâu dài, Effect cần subscription theo context và **takeUntil** ở boundary đúng. Không chờ nguồn tự complete. Nếu socket được **share giữa nhiều feature**, cancel của một consumer không được đóng kết nối mà consumer khác vẫn cần; data service cần ownership hoặc ref counting rõ.


## 17. finalize và telemetry: teardown khác failure, khác success

Một Observable có thể kết thúc theo nhiều đường:

~~~text
HTTP phát Product rồi complete   -> SUCCESS
HTTP phát error                  -> FAILURE (được catchError)
CancelRequested                  -> UNSUBSCRIBE / CANCELED
LoadRequested mới                -> UNSUBSCRIBE / SUPERSEDED
ContextChanged / SessionClosed   -> UNSUBSCRIBE / SCOPE ENDED
Owner injector destroyed         -> UNSUBSCRIBE theo owner lifetime
~~~

**finalize()** chạy khi source complete, error hoặc unsubscribe. Do đó, không phát hành động success chỉ vì finalize chạy:

~~~typescript
// SAI: finalize không chứng minh đã load thành công.
let wasSuccessful = false;

const source$ = api.getById(id, contextId).pipe(
  finalize(() => {
    // Khi cancel/error cũng chạy, nên flag này có thể SAI.
    wasSuccessful = true;
  }),
);
~~~

Một user cancel cũng làm finalize chạy; nếu phát Load Succeeded tại đây, state sẽ bị báo thành công dù không có data.

### 17.1. Instrument theo terminal outcome

Nếu cần đếm cancellation, có thể đặt flag nội bộ trong inner work để phân biệt đã có outcome với unsubscribe trước outcome:

~~~typescript
// Một biến thể của inner HTTP trong Effect, không dùng đồng thời
// với Effect chính nếu không có chủ đích.
let emittedOutcome = false;

return api.getById(id, contextId).pipe(
  map((product) => {
    emittedOutcome = true;

    return ProductApiActions.loadSucceeded({
      id,
      contextId,
      requestId,
      product,
    });
  }),

  catchError((error) => {
    emittedOutcome = true;

    return of(ProductApiActions.loadFailed({
      id,
      contextId,
      requestId,
      failure: toSafeProductFailure(error),
    }));
  }),

  takeUntil(stop$),

  finalize(() => {
    if (!emittedOutcome) {
      monitoring.record({
        operation: 'product-detail',
        outcome: 'canceled',
        requestId,
      });
    }
  }),
);
~~~

**Giới hạn:** ví dụ biết đã dừng **trước khi emit outcome**, không tự biết nguyên nhân là bấm Cancel, superseded hay logout. Không báo “user canceled” nếu thật ra component destroy.

Đây là **telemetry side effect**, không phải business state. Monitoring adapter nên không throw và chỉ ghi metadata cho phép, không ghi raw Product hoặc thông tin khách hàng.

### 17.2. Client cancellation không phải transaction rollback

Trường **TestRequest.cancelled** của HttpTestingController chỉ chứng minh client đã unsubscribe ở testing backend. Nó không chứng minh POST chưa tới server. Với thao tác có hiệu lực như **checkout, payment hoặc cancel order**, cần:

- **Idempotency key** để tránh server thực hiện hai lần.
- **Transaction status endpoint** hoặc acknowledgment đáng tin cậy.
- **Compensation/reconciliation** khi client không nhận kết quả.
- Operator đúng semantics: exhaustMap nếu bỏ lần submit trùng, concatMap nếu phải đủ lượt theo thứ tự.

## 18. Vòng đời Effects và owner NgRx feature

NgRx Store/Effects thường sống theo **application hoặc feature provider scope**, khác với subscription trong component. Angular takeUntilDestroyed dọn subscription thuộc injection context mà nó được dùng, không tự quyết định khi nào business request cần dừng theo workspace/route.

### 18.1. Standalone provider setup

~~~typescript
// app.config.ts
import type { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { routes } from './app.routes';

export const appConfig: ApplicationConfig = {
  providers: [
    provideRouter(routes),
    provideHttpClient(),
    provideStore(),
    provideEffects(),
  ],
};
~~~

~~~typescript
// app.routes.ts
import type { Routes } from '@angular/router';
import { provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { productFeature } from './product.reducer';
import { ProductDetailEffects } from './product.effects';
import { ProductDetailComponent } from './product-detail.component';

export const routes: Routes = [
  {
    path: 'products/:id',
    providers: [
      provideState(productFeature),
      provideEffects(ProductDetailEffects),
    ],
    component: ProductDetailComponent,
  },
];
~~~

**provideStore()** khởi tạo root Store. **provideState(productFeature)** đăng ký slice tên **productDetail**, không tạo store độc lập cho từng instance component. **provideEffects(ProductDetailEffects)** đăng ký Effect theo feature provider scope.

### 18.2. Route-level provider không tự reset state khi đổi URL

Route injector có thể được giữ/tái sử dụng; lazy route providers có lifetime khác component. Không suy diễn **rời URL → state đã xóa → request đã hủy**. Nếu cần cancel khi rời view, phát **Cancel Requested** hoặc **Feature Left** từ owner phù hợp. Nếu muốn giữ cache qua navigation, đặt data owner ở phạm vi rộng hơn và dùng selection state riêng.

### 18.3. Không kết thúc Effect vĩnh viễn khi chỉ muốn cancel một GET

~~~typescript
// SAI: một CancelRequested có thể làm outer Effect complete.
readonly load$ = createEffect(() =>
  actions$.pipe(
    ofType(ProductPageActions.loadRequested),
    switchMap((action) => api.getById(
      action.id,
      action.contextId,
    )),
    takeUntil(
      actions$.pipe(
        ofType(ProductPageActions.cancelRequested),
      ),
    ),
  ),
);
~~~

Vì **takeUntil** ở ngoài cùng, sau Cancel Effect có thể complete và không nhận Load Requested trong tương lai. Giữ outer action stream sống, **takeUntil bên trong inner work**.

### 18.4. Đăng xuất cần reset data và hủy công việc cùng lúc

~~~text
Session owner phát SessionClosed
      |
      +-- reducer -> state idle + xóa Product private
      |
      +-- ProductDetailEffects stop$ -> unsubscribe HTTP
      |
      +-- data cache khác -> invalidate/clear theo session
      |
      +-- UI -> chuyển login nếu policy yêu cầu
~~~

Điều này khác chỉ hủy subscription route.paramMap trong component. Nếu user A logout và B login cùng tab, không để DTO của A tái xuất hiện từ Store/cache/outcome trễ.


## 19. Anti-pattern khi cancel theo action

| Dấu hiệu | Sai lầm | Cách sửa |
| --- | --- | --- |
| Bấm Cancel mà GET vẫn chạy | Effect chỉ có switchMap | takeUntil(cancel action) ở inner |
| Sau Cancel không load được nữa | takeUntil nằm ở outer Effect | Chỉ hủy inner work |
| Cancel A hủy cả B | Notifier không filter key/requestId | So id, requestId, contextId |
| Load B hủy A dù hai thẻ cần song song | Global switchMap | Per-key lanes/mergeMap |
| Cùng key refresh nhận data cũ | Không có requestId guard | Reducer chỉ nhận current request |
| Logout vẫn thấy data trước | Chỉ reset hoặc chỉ unsubscribe | Reset + cancel + stale guard |
| HTTP 500 khiến Effect ngừng | catchError ở ngoài, stream complete | Catch trong inner HTTP |
| Cancel hiện “Server error” | Teardown giả thành failed | Canceled hoặc idle riêng |
| Spinner không tắt sau Cancel | Reducer không xử lý action Cancel | Cập nhật request status |
| Polling sống sau logout | Chỉ hủy một GET | takeUntil toàn timer+flattening |
| Retry timer mở GET sau hủy | takeUntil đặt dưới cấp timer | takeUntil sau retry pipeline |
| Route reuse hiển thị ID cũ | Đọc snapshot một lần | paramMap phản ứng |
| Raw HttpErrorResponse vào Store | Payload không ổn định/nhạy cảm | Safe failure DTO |
| Cancel POST tưởng chưa commit | Nhầm unsubscribe với rollback | Idempotency và status check |
| URL contextId được xem là quyền | Client có thể sửa URL | Backend authorization |
| Cache leak sau đổi tenant | Không phân vùng/xóa cache | Session owner reset data |
| groupBy giữ mọi key từng thấy | Không quản duration | Eviction/group lifetime policy |
| Hai Provider cùng đăng ký Effect | GET bị nhân đôi | Đăng ký một owner rõ |
| Component destroy nhưng Effect tiếp tục | Nhầm DI lifecycle với business lifecycle | Action cancel theo owner policy |
| Logout xong requestId được dùng lại | Lượt cũ có thể trùng identity | ID generation/session scope rõ |

### Quy trình debug nhanh

1. Action **Load Requested** có đúng id/contextId/requestId?
2. Reducer có chuyển **loading** cho identity hợp lệ?
3. Effect có được provide, đang lắng nghe, gọi đúng API?
4. Action **Cancel Requested/Context Changed** đã thực sự phát?
5. Notifier stop$ lọc đúng identity hay hủy mọi request?
6. HttpTestingController cho **TestRequest.cancelled** true sau cancel?
7. Reducer đã về canceled/idle hay vẫn loading?
8. Nếu callback tới muộn, reducer từ chối bằng requestId/contextId chưa?
9. Có retry timer/polling outer nào vẫn chạy?
10. Sau Cancel/HTTP error, Effect còn nhận Load Requested mới?
11. Logout có clear những cache/session state liên quan?
12. Telemetry có phân biệt **canceled/failed/success**?

## 20. Những giới hạn của cancellation

Một thiết kế tốt cần các bất biến:

- **Safety:** response cũ không bao giờ ghi thành state hiện hành.
- **Isolation:** cancel entity A không phá công việc hoặc state B.
- **Liveness:** sau cancel/failure user vẫn có thể load lại.
- **Resource cleanup:** work bị bỏ không giữ socket/timer/subscription không cần thiết.
- **Session privacy:** logout/đổi tenant không render data phiên cũ.
- **Observability:** không nhầm cancel với lỗi mạng/server.

**Không phải mọi nguồn đều hủy được vật lý.** Observable của HttpClient có teardown; Promise đã bắt đầu không thể bị làm cho “chưa resolve”; native fetch tự viết cần **AbortController** để chủ động abort nếu muốn.

~~~typescript
// Promise đã khởi chạy không tự dừng chỉ vì RxJS unsubscribe.
const task = fetch('/api/products/P-1');

// Muốn abort native fetch, cấp signal TRƯỚC khi gọi:
const controller = new AbortController();

const taskWithAbort = fetch('/api/products/P-1', {
  signal: controller.signal,
});

// Khi user hủy hoặc owner hết vòng đời:
controller.abort();
~~~

Đây là ví dụ **native fetch**; không cần thêm khi đang dùng Angular **HttpClient Observable** có cơ chế unsubscribe. AbortController giúp abort ở client nhưng không cam kết backend chưa thực thi.

### Teardown vs logical state

~~~text
Một công việc bị hủy ở tầng kỹ thuật
        |
        +-- Client có thể ngừng nhận Observable
        |
        +-- Backend có thể vẫn đang chạy
        |
        +-- Reducer PHẢI ngăn stale result ghi state
        |
        +-- UI cần trạng thái canceled/idle theo policy
        |
        +-- Telemetry có thể ghi canceled, không ghi failed
~~~

Nếu một nguồn phát giá trị sau unsubscribe bất chấp hợp đồng RxJS chuẩn, ứng dụng nên coi đó là nguồn không đáng tin và đặt **guard ở boundary cập nhật state**, không phó mặc cho cancellation.


## 21. Unit test reducer: kết quả cũ không thể ghi state

Các test reducer không cần Angular TestBed hay backend. Reducer là hàm thuần: **state + action → state mới**.

### 21.1. Load và Cancel đúng lượt

~~~typescript
// product.reducer.spec.ts
import { productReducer } from './product.reducer';
import { initialProductState } from './product.state';
import {
  ProductApiActions,
  ProductPageActions,
} from './product.actions';

const A = {
  id: 'P-1',
  contextId: 'shop-A',
  requestId: 11,
};

it('cancel hiện hành làm state canceled', () => {
  const context = productReducer(
    initialProductState,
    ProductPageActions.contextChanged({
      contextId: 'shop-A',
    }),
  );

  const loading = productReducer(
    context,
    ProductPageActions.loadRequested(A),
  );

  expect(loading.request).toEqual({
    status: 'loading',
    identity: A,
  });

  const canceled = productReducer(
    loading,
    ProductPageActions.cancelRequested(A),
  );

  expect(canceled.request.status).toBe('canceled');
});
~~~

Một reducer chỉ hiển thị spinner theo một boolean loading không phân biệt người dùng cancel với HTTP thất bại. Union state giữ được ý nghĩa của thao tác.

### 21.2. Late success không hồi sinh state đã cancel

~~~typescript
it('bỏ response đến sau Cancel Requested', () => {
  const context = productReducer(
    initialProductState,
    ProductPageActions.contextChanged({
      contextId: 'shop-A',
    }),
  );

  const loading = productReducer(
    context,
    ProductPageActions.loadRequested(A),
  );

  const canceled = productReducer(
    loading,
    ProductPageActions.cancelRequested(A),
  );

  // Mô phỏng nguồn không hợp tác cancellation hoặc action trễ.
  const late = productReducer(
    canceled,
    ProductApiActions.loadSucceeded({
      ...A,
      product: {
        id: 'P-1',
        name: 'Dữ liệu đã cũ',
        price: 10,
      },
    }),
  );

  expect(late).toBe(canceled);
  expect(late.request.status).toBe('canceled');
});
~~~

**Bảo vệ state bằng reducer khác với hủy HTTP**: test này chỉ chứng minh late outcome bị bỏ, còn Effect phải được kiểm thử riêng để chứng minh request unsubscribe.

### 21.3. Cancel lượt 11 không hủy lượt 12

~~~typescript
it('Cancel cũ không tác động request mới cùng ID', () => {
  const context = productReducer(
    initialProductState,
    ProductPageActions.contextChanged({
      contextId: 'shop-A',
    }),
  );

  const first = productReducer(
    context,
    ProductPageActions.loadRequested(A),
  );

  const B = { ...A, requestId: 12 };

  const second = productReducer(
    first,
    ProductPageActions.loadRequested(B),
  );

  const lateCancel = productReducer(
    second,
    ProductPageActions.cancelRequested(A),
  );

  expect(lateCancel).toBe(second);

  if (lateCancel.request.status === 'loading') {
    expect(lateCancel.request.identity.requestId).toBe(12);
  }
});
~~~

**Nếu chỉ so id P-1**, một nút hủy cũ có thể làm mất quyền hiển thị của GET mới cùng sản phẩm.

### 21.4. Đổi workspace xóa state context cũ

~~~typescript
it('Context Changed làm outcome của context cũ vô hiệu', () => {
  const first = productReducer(
    initialProductState,
    ProductPageActions.contextChanged({
      contextId: 'shop-A',
    }),
  );

  const loading = productReducer(
    first,
    ProductPageActions.loadRequested(A),
  );

  const changed = productReducer(
    loading,
    ProductPageActions.contextChanged({
      contextId: 'shop-B',
    }),
  );

  expect(changed.contextId).toBe('shop-B');
  expect(changed.request.status).toBe('idle');

  const stale = productReducer(
    changed,
    ProductApiActions.loadSucceeded({
      ...A,
      product: {
        id: 'P-1',
        name: 'Bản shop-A',
        price: 30,
      },
    }),
  );

  expect(stale).toBe(changed);
});
~~~

Một sản phẩm cùng ID ở hai workspace không có nghĩa có thể dùng chung data. **Context ID** là một phần của quyền ghi state.

### 21.5. SessionClosed xóa result ngay cả khi đã success

~~~typescript
it('logout xóa dữ liệu của session hiện tại', () => {
  const context = productReducer(
    initialProductState,
    ProductPageActions.contextChanged({
      contextId: 'shop-A',
    }),
  );

  const loading = productReducer(
    context,
    ProductPageActions.loadRequested(A),
  );

  const success = productReducer(
    loading,
    ProductApiActions.loadSucceeded({
      ...A,
      product: {
        id: 'P-1',
        name: 'Private Product',
        price: 99,
      },
    }),
  );

  const cleared = productReducer(
    success,
    ProductPageActions.sessionClosed(),
  );

  expect(cleared.contextId).toBeNull();
  expect(cleared.request.status).toBe('idle');
});
~~~

NgRx reset không xóa bản copy data trong cache service khác. Muốn bảo đảm session privacy, cần kiểm tra mọi tầng lưu dữ liệu liên quan.

### 21.6. HTTP error và canceled là hai state khác nhau

~~~typescript
it('lỗi HTTP thật tạo error, không phải canceled', () => {
  const context = productReducer(
    initialProductState,
    ProductPageActions.contextChanged({
      contextId: 'shop-A',
    }),
  );

  const loading = productReducer(
    context,
    ProductPageActions.loadRequested(A),
  );

  const failed = productReducer(
    loading,
    ProductApiActions.loadFailed({
      ...A,
      failure: {
        code: 'SERVER',
        message: 'Máy chủ đang gặp sự cố.',
      },
    }),
  );

  expect(failed.request.status).toBe('error');

  const lateCancel = productReducer(
    failed,
    ProductPageActions.cancelRequested(A),
  );

  expect(lateCancel).toBe(failed);
});
~~~

Cancel đến sau khi HTTP đã kết thúc lỗi không được tự biến error thành canceled nếu policy muốn hiển thị lỗi thật đã xảy ra. Reducer guard **isActive** giúp đảm bảo điều đó.


## 22. Kiểm thử HTTP Effect bằng TestBed + HttpTestingController

Phần này kiểm tra **action → reducer → Effect → HttpClient → outcome → reducer**. Không cần gọi backend thật.

### 22.1. Test setup

~~~typescript
// product.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import {
  Store,
  provideStore,
  provideState,
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { productFeature } from './product.reducer';
import { ProductDetailEffects } from './product.effects';
import { ProductFacade } from './product.facade';
import {
  ProductPageActions,
} from './product.actions';

describe('ProductDetailEffects cancellation', () => {
  let store: Store;
  let facade: ProductFacade;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(productFeature),
        provideEffects(ProductDetailEffects),
        provideHttpClient(),
        provideHttpClientTesting(),
        ProductFacade,
      ],
    });

    store = TestBed.inject(Store);
    facade = TestBed.inject(ProductFacade);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  // Các test sau là ca độc lập.
});
~~~

**Thứ tự provider:** provideHttpClient() trước provideHttpClientTesting() để testing backend thay HTTP thật. TestBed sở hữu Store/Effect trong suite; destroy một component khác không tự chứng minh teardown của Effect tại TestBed scope.

### 22.2. User Cancel hủy HTTP và cập nhật state

~~~typescript
it('Cancel Requested dừng GET đang pending', () => {
  facade.changeContext('shop-A');
  facade.load('P-1');

  const view = store.selectSignal(
    productFeature.selectRequest,
  );

  expect(view().status).toBe('loading');

  const req = http.expectOne(
    (r) =>
      r.url === '/api/products/P-1' &&
      r.params.get('workspace') === 'shop-A',
  );

  expect(req.cancelled).toBeFalse();

  facade.cancel();

  expect(req.cancelled).toBeTrue();
  expect(view().status).toBe('canceled');
});
~~~

**Bất biến đôi:** client HTTP đã unsubscribe và reducer chuyển trạng thái. Chỉ kiểm tra canceled trong Store không chứng minh network được dọn; chỉ kiểm tra TestRequest.cancelled không chứng minh UI đã ngừng loading.

### 22.3. Load B thay A

~~~typescript
it('Load mới thay GET cũ và nhận dữ liệu mới', () => {
  facade.changeContext('shop-A');

  facade.load('P-1');

  const oldRequest = http.expectOne(
    (r) => r.url === '/api/products/P-1',
  );

  facade.load('P-2');

  expect(oldRequest.cancelled).toBeTrue();

  const newRequest = http.expectOne(
    (r) => r.url === '/api/products/P-2',
  );

  newRequest.flush({
    id: 'P-2',
    name: 'Sản phẩm mới',
    price: 200,
  });

  const result = store.selectSignal(
    productFeature.selectRequest,
  )();

  expect(result.status).toBe('success');

  if (result.status === 'success') {
    expect(result.product.id).toBe('P-2');
  }
});
~~~

### 22.4. Cancel rồi Load lại: outer Effect không được chết

~~~typescript
it('sau Cancel vẫn có thể Load Requested', () => {
  facade.changeContext('shop-A');

  facade.load('P-1');

  const first = http.expectOne(
    (r) => r.url === '/api/products/P-1',
  );

  facade.cancel();

  expect(first.cancelled).toBeTrue();

  facade.load('P-2');

  const next = http.expectOne(
    (r) => r.url === '/api/products/P-2',
  );

  next.flush({
    id: 'P-2',
    name: 'Khôi phục',
    price: 80,
  });

  const state = store.selectSignal(
    productFeature.selectRequest,
  )();

  expect(state.status).toBe('success');
});
~~~

Cancellation đúng phải **dừng lượt hiện hành**, không vô hiệu hóa khả năng xử lý action mới trong cùng phiên.

### 22.5. Cancel ID cũ không hủy ID mới

~~~typescript
it('Cancel cũ không hủy cùng product được refresh', () => {
  facade.changeContext('shop-A');

  const old = {
    id: 'P-1',
    contextId: 'shop-A',
    requestId: 101,
  };

  const newer = {
    ...old,
    requestId: 102,
  };

  store.dispatch(ProductPageActions.loadRequested(old));

  const oldHttp = http.expectOne(
    (r) => r.url === '/api/products/P-1',
  );

  store.dispatch(ProductPageActions.loadRequested(newer));

  expect(oldHttp.cancelled).toBeTrue();

  const newHttp = http.expectOne(
    (r) => r.url === '/api/products/P-1',
  );

  // Cancel của old KHÔNG khớp stop$ của newer.
  store.dispatch(ProductPageActions.cancelRequested(old));

  expect(newHttp.cancelled).toBeFalse();

  newHttp.flush({
    id: 'P-1',
    name: 'Bản mới',
    price: 90,
  });

  const state = store.selectSignal(
    productFeature.selectRequest,
  )();

  expect(state.status).toBe('success');
});
~~~

Trong production, requestId do RequestIds service cấp; test tạo ID cố định để tái hiện race một cách xác định.

### 22.6. Context Changed dừng GET cũ dù chưa yêu cầu GET mới

~~~typescript
it('Context Changed hủy GET thuộc workspace cũ', () => {
  facade.changeContext('shop-A');
  facade.load('P-1');

  const oldHttp = http.expectOne(
    (r) => r.params.get('workspace') === 'shop-A',
  );

  // Chỉ đổi context, không gọi load mới ngay.
  facade.changeContext('shop-B');

  expect(oldHttp.cancelled).toBeTrue();

  const state = store.selectSignal(
    productFeature.selectRequest,
  )();

  expect(state.status).toBe('idle');

  facade.load('P-1');

  const newHttp = http.expectOne(
    (r) =>
      r.url === '/api/products/P-1' &&
      r.params.get('workspace') === 'shop-B',
  );

  newHttp.flush({
    id: 'P-1',
    name: 'Bản của shop-B',
    price: 70,
  });

  const next = store.selectSignal(
    productFeature.selectRequest,
  )();

  expect(next.status).toBe('success');
});
~~~

Đây là test phát hiện lỗi **chỉ switchMap trên Load Requested**: nếu không có stop$ nghe Context Changed, HTTP shop-A vẫn pending dù người dùng đã đổi workspace.

### 22.7. SessionClosed dừng GET và xóa state

~~~typescript
it('SessionClosed xóa state và dừng request', () => {
  facade.changeContext('shop-A');
  facade.load('P-1');

  const pending = http.expectOne(
    (r) => r.url === '/api/products/P-1',
  );

  facade.closeSession();

  expect(pending.cancelled).toBeTrue();

  const state = store.selectSignal(
    productFeature.selectProductDetailState,
  )();

  expect(state.contextId).toBeNull();
  expect(state.request.status).toBe('idle');
});
~~~

**Lưu ý tên selector:** createFeature tự tạo selector cho feature và field, nhưng tên của selector feature-root tùy cách export của phiên bản NgRx. Trong ví dụ này, nếu generated root selector có tên khác, nên dùng một selector public tự định nghĩa hoặc kiểm tra tên generated thực tế của productFeature trong dự án. Các field selectors như selectRequest và selectContextId đã được dùng xuyên bài.

### 22.8. HTTP 500 không giết Effect

~~~typescript
it('sau HTTP error vẫn xử lý Load Requested mới', () => {
  facade.changeContext('shop-A');
  facade.load('P-1');

  const failing = http.expectOne(
    (r) => r.url === '/api/products/P-1',
  );

  failing.flush(
    { message: 'Server failure' },
    { status: 500, statusText: 'Server Error' },
  );

  const view = store.selectSignal(
    productFeature.selectRequest,
  );

  expect(view().status).toBe('error');

  facade.load('P-2');

  const next = http.expectOne(
    (r) => r.url === '/api/products/P-2',
  );

  next.flush({
    id: 'P-2',
    name: 'Recovered',
    price: 30,
  });

  expect(view().status).toBe('success');
});
~~~

**catchError đặt trong inner HTTP** giúp một lượt lỗi không complete outer Effect. Người dùng có thể thử lại bằng Load Requested mới.

### 22.9. Action thuộc sai context không tạo GET

~~~typescript
it('Load Requested sai context bị từ chối trước HTTP', () => {
  facade.changeContext('shop-B');

  store.dispatch(ProductPageActions.loadRequested({
    id: 'P-1',
    contextId: 'shop-A',
    requestId: 100,
  }));

  // Reducer từ chối và withLatestFrom/filter không cho Effect GET.
  http.expectNone(
    (r) => r.url === '/api/products/P-1',
  );

  const state = store.selectSignal(
    productFeature.selectRequest,
  )();

  expect(state.status).toBe('idle');
});
~~~

Test này kiểm tra **không tạo công việc không có owner hợp lệ**. Nếu bỏ filter đọc Store ở Effect, reducer vẫn từ chối action nhưng HttpClient có thể vẫn gọi GET không cần thiết.


### 22.10. Multi-key: Cancel P-1 không hủy P-2

Test riêng **CardsEffects** ở phần 12 không cần reducer để kiểm tra chính sách HTTP theo key; chỉ cần Store phát actions và Effects tạo HTTP.

~~~typescript
// cards.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { Store, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { CardsActions } from './cards.actions';
import { CardsEffects } from './cards.effects';

it('Cancel card P-1 không hủy HTTP của P-2', () => {
  TestBed.configureTestingModule({
    providers: [
      provideStore(),
      provideEffects(CardsEffects),
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  const a = {
    id: 'P-1',
    contextId: 'shop-A',
    requestId: 1,
  };

  const b = {
    id: 'P-2',
    contextId: 'shop-A',
    requestId: 2,
  };

  store.dispatch(CardsActions.loadRequested(a));
  store.dispatch(CardsActions.loadRequested(b));

  const reqA = http.expectOne(
    (r) => r.url === '/api/products/P-1',
  );

  const reqB = http.expectOne(
    (r) => r.url === '/api/products/P-2',
  );

  store.dispatch(CardsActions.cancelRequested(a));

  expect(reqA.cancelled).toBeTrue();
  expect(reqB.cancelled).toBeFalse();

  reqB.flush({
    id: 'P-2',
    name: 'Đang được dùng',
    price: 60,
  });

  http.verify({ ignoreCancelled: true });
});
~~~

**Test này kiểm tra HTTP ownership, không kiểm tra kết quả reducer của CardsFeatureState**, vì reducer/dashboard Store chưa được triển khai đầy đủ trong ví dụ CardsEffects. Khi tạo feature thật, bổ sung reducer tests xác minh **byId[P-1]** và **byId[P-2]** không bị ghi đè lẫn nhau.



## 23. TestScheduler: chứng minh thời điểm hủy với marble tests

HttpTestingController kiểm tra GET đã được unsubscribe, nhưng một số luồng như timer, debounce, retry delay hoặc polling dễ kiểm chứng hơn bằng **RxJS TestScheduler** với thời gian ảo.

### 23.1. takeUntil hủy trước khi source phát

~~~typescript
import { TestScheduler } from 'rxjs/testing';
import { takeUntil } from 'rxjs';

describe('RxJS cancellation timing', () => {
  let scheduler: TestScheduler;

  beforeEach(() => {
    scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
  });

  it('cancel notifier dừng source trước khi có data', () => {
    scheduler.run(({
      cold,
      hot,
      expectObservable,
      expectSubscriptions,
    }) => {
      const source = cold('-----v|', {
        v: 'product',
      });

      // Cancel phát tại frame 2, data dự kiến frame 5.
      const cancel = hot('--c---|');

      const output = source.pipe(takeUntil(cancel));

      expectObservable(output).toBe('--|');

      // Source subscribe tại frame 0, unsubscribe tại frame 2.
      expectSubscriptions(source.subscriptions).toBe('^-!');
    });
  });
});
~~~

Đây là test của **semantics RxJS** tách khỏi NgRx. Nó chứng minh notifier phát giá trị thì source bị dừng trước emission dự kiến. Bằng thời gian ảo, test không phải ngủ/chờ số mili-giây thực.

### 23.2. switchMap bỏ inner của lựa chọn cũ

~~~typescript
import { switchMap } from 'rxjs';

it('switchMap chỉ phát kết quả của lựa chọn mới', () => {
  scheduler.run(({ cold, hot, expectObservable }) => {
    const selections = hot('a---b------|', {
      a: 'A',
      b: 'B',
    });

    const work = (id: string) =>
      cold('-----v|', { v: id });

    const output = selections.pipe(
      switchMap(work),
    );

    // A được chọn frame 0, B frame 4.
    // Kết quả A dự kiến frame 5 nhưng bị hủy frame 4.
    // Kết quả B ở frame 9, stream complete frame 11.
    expectObservable(output).toBe('---------v-|', {
      v: 'B',
    });
  });
});
~~~

Từ timeline này, ta hiểu vì sao user đổi item nhanh không nên thấy kết quả của item cũ. Nhưng đó mới là tính chất của **switchMap**: reducer vẫn cần requestId guard nếu nguồn khác có thể dispatch outcome trễ.

### 23.3. Notifier complete mà không emit không hủy

~~~typescript
it('takeUntil chỉ dừng khi notifier NEXT, không phải complete', () => {
  scheduler.run(({ cold, hot, expectObservable }) => {
    const work = cold('-----v|', { v: 'done' });
    const silentNotifier = hot('---|');

    expectObservable(
      work.pipe(takeUntil(silentNotifier)),
    ).toBe('-----v|', { v: 'done' });
  });
});
~~~

Nếu một **CancelRequested** được map thành **EMPTY** hoặc một notifier chỉ complete mà không next, **takeUntil không nhận tín hiệu hủy**. Notifier cần phát ít nhất một emission khi điều kiện hủy đúng. Cũng cần lưu ý **takeUntil** sẽ hủy khi notifier phát **bất kỳ giá trị nào**, kể cả false; phải filter trước nếu boolean false nghĩa là chưa hủy.

### 23.4. Không lạm dụng marble tests

Dùng TestScheduler cho **operator timing** và logic phức tạp; dùng **HttpTestingController** để chứng minh HttpClient/Effect unsubscribe; dùng **unit reducer tests** để chứng minh stale result không ghi state; dùng **RouterTestingHarness** khi cancellation phụ thuộc navigation/route reuse. Không một loại test nào chứng minh đầy đủ tất cả boundary.

## 24. Bài tập tình huống và tự đối chiếu

Mỗi bài tập dưới đây là một tình huống độc lập; không cộng dồn số liệu hoặc state giữa các bài.

### Bài tập A — Cancel mà không có load mới

Effect chỉ có **actions$.pipe(ofType(loadRequested), switchMap(HTTP))**. User bấm Cancel trong khi GET còn pending, nhưng không phát Load Requested mới.

**Yêu cầu:** Vì sao GET vẫn chạy? Sửa ở đâu?

**Tự đối chiếu:** switchMap chỉ thay inner khi outer có Load Requested mới. Action Cancel không đi qua stream được lọc bởi ofType(loadRequested). Thêm **takeUntil(actions$.pipe(ofType(cancelRequested), filter đúng requestId))** trong inner HTTP; reducer nhận Cancel để chuyển canceled/idle.

### Bài tập B — takeUntil đặt sai cấp

Effect viết **actions$.pipe(ofType(loadRequested), switchMap(HTTP), takeUntil(cancel$))**. User Cancel một lần rồi nhấn Load lại.

**Yêu cầu:** Hành vi sai và cách sửa?

**Tự đối chiếu:** takeUntil ngoài cùng có thể làm **Effect hoàn tất vĩnh viễn**. Đưa takeUntil vào **inner Observable** bên trong switchMap để chỉ hủy lượt GET. Test Load sau Cancel để xác nhận Effect còn hoạt động.

### Bài tập C — Cancel cũ sau refresh cùng entity

~~~text
LoadRequested(P-1, requestId=7)
LoadRequested(P-1, requestId=8)
CancelRequested(P-1, requestId=7)
~~~

**Yêu cầu:** Lượt nào bị hủy? Lượt 8 có được tiếp tục không?

**Tự đối chiếu:** switchMap đã hủy lượt 7 khi lượt 8 tới. Action Cancel của lượt 7 không được hủy lượt 8; stop$ phải so **id, contextId và requestId**. Reducer cũng phải bỏ Cancel cũ.

### Bài tập D — Hai thẻ entity chạy song song

Dashboard mở P-1 và P-2. User đóng P-1 trong khi P-2 đang tải.

**Yêu cầu:** Vì sao global switchMap hoặc takeUntil(cancelRequested) không lọc là sai?

**Tự đối chiếu:** Global switchMap làm P-2 thay P-1 dù hai thẻ cùng cần dữ liệu; notifier cancel chung khiến đóng P-1 cũng hủy P-2. Dùng **state theo entity key**, mergeMap hoặc keyed lanes, và stop$ chỉ hủy identity phù hợp.

### Bài tập E — Đổi workspace không tạo load mới

User đang tải P-1 ở shop-A rồi chọn shop-B, nhưng chưa mở sản phẩm nào.

**Yêu cầu:** Tại sao chỉ switchMap trên Load Requested không đủ?

**Tự đối chiếu:** Không có Load Requested mới để kích hoạt switchMap; GET shop-A vẫn pending. Nghe **Context Changed** trong takeUntil của inner và reset state shop-A ngay khi context được commit.

### Bài tập F — Logout giữa lúc GET pending

User A logout khi API đang chạy, user B login ở cùng tab.

**Yêu cầu:** Hai lớp bảo vệ bắt buộc và một lớp bảo mật bổ sung là gì?

**Tự đối chiếu:** Effect **unsubscribe request cũ**, reducer **reset và từ chối outcome stale bằng identity/generation**. Cache user-scoped phải được clear/phân vùng, và server tiếp tục kiểm tra quyền theo từng request.

### Bài tập G — Lỗi HTTP bị ghi thành canceled

Một GET trả 500 nhưng UI hiện “Đã hủy” vì developer dựa trên finalize() để phát action Cancelled.

**Yêu cầu:** Vì sao sai và sửa thế nào?

**Tự đối chiếu:** finalize chạy cả complete, error và unsubscribe. HTTP error cần **catchError → Load Failed**, còn cancellation có semantics riêng từ action hủy hoặc telemetry trước terminal outcome; không gọi finalize thành bằng chứng user cancel.

### Bài tập H — Retry timer sống sau Cancel

GET lỗi 503, pipeline đang chờ retry 500 ms. User cancel nhưng sau 500 ms một GET mới vẫn mở.

**Yêu cầu:** Operator đang sai cấp ra sao?

**Tự đối chiếu:** Hủy chưa bao trùm **retry delay timer**. Đặt takeUntil(stop$) **sau retry** trong cùng inner logical work; kiểm thử bằng virtual time hoặc HTTP request counts.

### Bài tập I — Polling bị chồng request

Timer phát mỗi 5 giây, một GET mất 8 giây, code dùng mergeMap.

**Yêu cầu:** Rủi ro và toán tử thay thế?

**Tự đối chiếu:** Tại mốc 5 giây, GET mới mở khi GET trước chưa hoàn tất, tạo overlap. Với policy bỏ tick khi đang tải, dùng **exhaustMap**. Dùng takeUntil sau exhaustMap để dừng cả timer lẫn inner khi logout.

### Bài tập J — Mutation thanh toán bị cancel

User nhấn Pay hai lần; Effect dùng switchMap để chỉ giữ POST thứ hai.

**Yêu cầu:** Có thể coi POST đầu đã rollback không?

**Tự đối chiếu:** Không. Unsubscribe client không đảm bảo server chưa xử lý. Cần **idempotency key**, chặn duplicate/queue theo nghiệp vụ và endpoint kiểm tra trạng thái transaction. Không bê chính sách GET latest-wins sang thao tác thanh toán.

### Bài tập K — Router NavigationStart bị cancel

User click tới route khác, Router phát NavigationStart nhưng guard từ chối. Effect đã hủy GET của route hiện hành ngay tại NavigationStart.

**Yêu cầu:** Hành vi bất ngờ gì xảy ra?

**Tự đối chiếu:** Người dùng vẫn ở route cũ nhưng GET bị hủy. Nên hủy dựa trên **ngữ cảnh đã commit** hoặc có cơ chế khôi phục khi navigation bị cancel; không coi mọi NavigationStart là route leave thành công.

### Bài tập L — Action sai context vẫn gọi HTTP

State context là shop-B, nhưng một widget cũ dispatch Load Requested với context shop-A. Reducer bỏ action nhưng Effect vẫn gọi GET.

**Yêu cầu:** Tại sao và chặn ở đâu?

**Tự đối chiếu:** Reducer và Effect là hai consumer khác nhau của action. Reducer guard không tự ngăn Effect làm side effect. Validate caller/facade, và trong Effect kiểm tra **Store current state/identity** trước khi mở HTTP. API server vẫn phải phân quyền.

### Bài tập M — Hủy một request và đếm metrics

Hệ thống có **100 logical loads**, trong đó **75 success, 15 HTTP failures, 10 canceled**.

**Yêu cầu:** Tính failure rate trên terminal outcomes và cancellation rate trên toàn bộ loads.

**Tự đối chiếu:** Terminal outcomes có **75 + 15 = 90**; failure rate **15/90 ≈ 16,67%**. Cancellation rate **10/100 = 10%**. Nếu tính failure trên mọi started loads thì **15/100 = 15%**. Cần ghi mẫu số rõ, không trộn canceled vào server failures.

### Bài tập N — Observable notifier chỉ complete

Notifier cancel$ dùng **EMPTY**, source HTTP chờ phản hồi.

**Yêu cầu:** takeUntil có hủy không?

**Tự đối chiếu:** Không, vì EMPTY complete mà không phát value. takeUntil yêu cầu notifier **next** để unsubscribe source. Với boolean cancel flags, cần filter true trước takeUntil.

### Bài tập O — Owner lifecycle sai

ProductFacade được provide tại component, nhưng ProductDetailEffects được provide ở root. Component destroy, subscription paramMap được takeUntilDestroyed hủy, HTTP vẫn chạy.

**Yêu cầu:** Vì sao? Sửa ở đâu?

**Tự đối chiếu:** **Param subscription và HTTP Effect có hai owner khác nhau**. Component phải phát Cancel Requested nếu request thuộc view, hoặc feature owner phải kết thúc scope đúng cách. Không đặt niềm tin rằng takeUntilDestroyed của paramMap tự dọn một root Effect.


## 25. Quy trình thiết kế cancellation trước khi viết Effect

Một nhóm có thể tránh phần lớn bug bằng một bảng contract đơn giản. Trước khi dùng switchMap hay takeUntil, hãy mô tả:

| Câu hỏi | Ví dụ một detail page | Ví dụ dashboard nhiều thẻ |
| --- | --- | --- |
| **Key của công việc?** | Một selected product hiện hành | ContextId + entityId |
| **Request identity?** | Context + product + requestId | Context + entity + requestId |
| **Thế nào là “mới hơn”?** | Load Requested mới | Load mới cho cùng entity |
| **Cancel nào được quyền hủy?** | User cancel đúng request | Cancel theo một card/ID |
| **Khi context đổi?** | Hủy mọi GET cũ, reset view | Hủy các GET của context cũ |
| **Khi user logout?** | Xóa state và abort pending | Xóa mọi bucket + abort toàn scope |
| **Có retry?** | Có giới hạn cho GET 0/429/5xx | Theo từng key, không flood backend |
| **Nếu HTTP lỗi?** | Error của request hiện hành | Error chỉ bucket của key liên quan |
| **Nếu result cũ đến muộn?** | Reducer bỏ bằng identity | Mỗi bucket có requestId guard |
| **Owner sống bao lâu?** | Route/detail view hoặc feature | Dashboard feature/cache |
| **Có được share nguồn?** | Thường không | Có thể, nếu nhiều consumer một key |

### Flowchart chọn chính sách

~~~mermaid
flowchart TD
    A["Bắt đầu một async work"] --> B{"Nhiều key cần chạy song song?"}
    B -->|Không| C["Một current selection: switchMap"]
    B -->|Có| D["Per-key lanes / mergeMap"]
    C --> E{"Có Cancel/Logout/Context Changed?"}
    D --> E
    E -->|Có| F["Inner takeUntil với notifier lọc đúng scope"]
    E -->|Không| G["Teardown theo operation/owner đã chọn"]
    F --> H["Reducer guard requestId + context + key"]
    G --> H
    H --> I{"Có retry/polling?"}
    I -->|Có| J["Hủy cả timer, delay và HTTP"]
    I -->|Không| K["Test state + HTTP + late outcomes"]
    J --> K
~~~

### Một mẫu điều phối có thể dùng lại

~~~text
Event source (UI / Router / Session)
          |
          v
Action: Requested / Canceled / Context Changed / Session Closed
          |
          +---- Reducer: state transition + stale guard
          |
          +---- Effect:
                  filter action hợp lệ
                  chọn policy switchMap hoặc mergeMap
                  bắt đầu HttpClient Observable
                  catchError -> Failed action
                  takeUntil(cancel$ theo identity/scope)
          |
          v
Store.selectSignal -> Angular template

Test ba lớp:
  (1) Reducer: đúng state?
  (2) HTTP: request nào đã unsubscribe?
  (3) Timeline: Effect còn sống và không nhận result cũ?
~~~

Mẫu này hữu ích ngay cả khi không dùng NgRx: một service Signals kết hợp RxJS vẫn cần **identity, cancellation policy và owner**, chỉ khác nơi lưu state và hình thức command.

## 26. Checklist trước khi đưa Effect cancellation vào production

### Identity và ngữ cảnh

1. Request đang chạy thuộc **entity/query/key** nào?
2. Có **requestId/generation** phân biệt hai lượt liên tiếp cùng key không?
3. **contextId/session/tenant** có ảnh hưởng data và quyền truy cập không?
4. Cancel Requested có **đủ danh tính** để không hủy nhầm lượt mới không?
5. Context Changed được phát khi **ngữ cảnh đã thực sự đổi**, thay vì mọi NavigationStart chưa chắc thành công không?
6. RequestId có thể bị tái sử dụng trong khi Store/cache cũ còn sống không?

### Operator và teardown

7. Đã chọn **switchMap** khi một selection mới phải thay selection cũ chưa?
8. Nếu nhiều key độc lập, có tránh **global switchMap** và dùng policy theo key không?
9. **takeUntil** có nằm trên inner work đúng phạm vi, thay vì complete outer Effect vĩnh viễn không?
10. Stop notifier có **phát value** khi cancel, không chỉ complete rỗng không?
11. Notifier có filter đúng **key/requestId/contextId** với targeted cancellation không?
12. Session Closed/Context Changed có dừng request dù không có Load Requested mới không?
13. Retry timer/backoff có bị unsubscribe khi cancel không?
14. Polling timer và inner HTTP có được dọn đồng thời không?
15. Nếu groupBy per-key, có quản **duration/eviction** và inner teardown không?
16. Effect có bị provide trùng hoặc tạo subscription thủ công không kiểm soát không?

### State và lỗi

17. Reducer có chuyển canceled/idle tương ứng action hủy, thay vì giữ loading mãi không?
18. Reducer có so **đúng entityId + contextId + requestId** trước khi nhận outcome không?
19. Lỗi HTTP được map thành failure action **an toàn và serializable** chưa?
20. **catchError ở inner** để Effect vẫn hoạt động sau 500 chưa?
21. Có tránh dùng **finalize để phát success/failure** chỉ dựa vào teardown không?
22. Canceled, failed, completed và stale ignored có semantics riêng trong UI/telemetry không?
23. Có phân biệt success rỗng với error không?
24. Sau cancel, user có thể Load lại và Effect vẫn lắng nghe action không?

### Vòng đời và bảo mật

25. **takeUntilDestroyed** của component có bị nhầm là hủy một NgRx Effect app-wide không?
26. Nếu component rời view, owner nào quyết định request tiếp tục hay hủy?
27. Khi logout/đổi tenant, có dọn **Store + HTTP + cache user-scoped** không?
28. Backend có kiểm tra **authorization** cho từng workspace/entity, không tin contextId client không?
29. Với SSR/hydration, có tránh cross-request cache/state leakage không?
30. Với POST/mutation, có idempotency/reconciliation thay vì giả định cancel = rollback không?

### Kiểm thử và observability

31. Test reducer có chứng minh **late success sau cancel bị bỏ** không?
32. Test có chứng minh **cancel ID cũ không hủy ID mới** không?
33. Test có chứng minh **Load B chỉ hủy A khi policy single selection** không?
34. Test multi-key có chứng minh **cancel A không tác động B** không?
35. Test HttpTestingController có kiểm tra **TestRequest.cancelled** sau action cancel/context/logout không?
36. Test có xác nhận **canceled state khác server error** không?
37. Test có chạy **Cancel → Load lại**, tránh Effect complete vĩnh viễn không?
38. Test có xác nhận **HTTP 500 → Load lại → success** không?
39. Test có xác nhận action sai context **không tạo HTTP** không?
40. TestScheduler có kiểm tra **retry delay/timer cancellation** khi logic timing phức tạp không?
41. Telemetry có phân biệt cancel reason khi đã biết, không suy diễn lý do từ finalize không?
42. Monitoring có tránh raw Product, token, request headers và PII không?
43. Có tính đúng mẫu số **network attempts / logical loads / canceled operations** không?
44. Có kiểm tra **deep link, route reuse, logout trong lúc pending** theo Angular Router thật không?

## 27. Kết luận: hủy đúng công việc và khóa quyền ghi của kết quả cũ

Trong NgRx Effects, **hủy công việc** không đơn giản là thêm một toán tử vào cuối pipeline. Thiết kế cần biết **ai bắt đầu work, key nào đang được xử lý, action nào có quyền hủy và context nào vẫn còn hiệu lực**.

~~~text
LoadRequested(id, contextId, requestId)
           |
           v
     Reducer -> loading
           |
           v
      Effect validates current identity
           |
           +-- switchMap: load mới thay lượt cũ
           |
           +-- takeUntil:
                 CancelRequested đúng identity
                 ContextChanged
                 SessionClosed
           |
           v
     HttpClient / retry / polling
           |
      +----+-------------------------+
      |                              |
      v                              v
    Success / Error                 Unsubscribe
      |                              |
      v                              v
  Succeeded/Failed action       Không giả là lỗi
      |
      v
  Reducer guard: requestId + key + contextId
      |
      +-- khớp -> cập nhật đúng state
      |
      +-- stale -> giữ state hiện tại
           |
           v
   Store.selectSignal -> Angular UI
~~~

Hãy nhớ bốn quy tắc:

1. **switchMap** phù hợp khi **yêu cầu mới thay yêu cầu cũ** của cùng một selection, không phải mặc định cho mọi entity.
2. **takeUntil trên inner** phù hợp khi có **action hủy, logout hoặc context change** cần dừng công việc mà không kết thúc toàn bộ Effect.
3. **Reducer guard theo identity** là lớp bảo vệ cuối cùng khi kết quả đến muộn hoặc nguồn không hợp tác hủy.
4. **Cancellation khác failure và khác transaction rollback**; UI, telemetry và backend phải thể hiện đúng ranh giới ấy.

**Signals** phục vụ đọc state trong Angular component, **RxJS** xác định lifecycle công việc, còn **NgRx actions/reducers/Effects** giữ hợp đồng thay đổi và kiểm thử được. Phần quan trọng nhất là **cancel đúng việc, ở đúng scope, và không cho kết quả cũ làm thay đổi ngữ cảnh hiện hành**.

### Tài liệu chính thức để đối chiếu theo phiên bản

- [NgRx Effects](https://ngrx.io/guide/effects)
- [NgRx Store Actions](https://ngrx.io/guide/store/actions)
- [NgRx Store Reducers](https://ngrx.io/guide/store/reducers)
- [Angular HttpClient](https://angular.dev/guide/http)
- [Angular HTTP Testing](https://angular.dev/guide/http/testing)
- [Angular RxJS interop](https://angular.dev/ecosystem/rxjs-interop)
- [RxJS operators](https://rxjs.dev/guide/operators)

**Phạm vi bước viết:** Bài này giải thích kiến trúc và cung cấp mã kiểm thử minh họa. Việc chạy test tích hợp và vòng **Content QA chuyên môn** được thực hiện ở bước kiểm tra sau, không được coi là đã chạy trong bước viết Markdown này.


















