# Xây dựng feature state machine với loading, success, error và cancel

Một feature Angular tải dữ liệu thường bắt đầu bằng vài cờ: `loading = true`, `error = null`, `data = []`. Khi có người dùng chọn đối tượng mới, nhấn **Hủy**, retry sau lỗi, hoặc chuyển tenant trước khi HTTP trả về, những cờ ấy nhanh chóng có thể mô tả các trạng thái mâu thuẫn: `loading=true` cùng `error` cũ; kết quả của yêu cầu đã hủy vẫn xuất hiện; hoặc dữ liệu tenant A còn được hiển thị dưới tenant B.

Bài thực hành này xây dựng một **state machine** nhỏ nhưng đầy đủ, rồi nối nó với **Angular Signals, RxJS, HttpClient và giao diện `OnPush`**. Các trạng thái `idle`, `loading`, `success`, `error` và `cancelled` là các trường hợp loại trừ nhau. Các event có nghĩa nghiệp vụ quyết định khi nào được chuyển; RxJS xử lý HTTP và hủy subscription, còn reducer thuần quyết định **kết quả nào còn được phép ghi vào state**.

Bài thuộc chương **Thực hành tổng hợp** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Nội dung chính là làm ra **một feature chạy được và có thể kiểm thử theo hợp đồng**, không phải chỉ chép một operator vào component.

Các tên thiết bị, tenant, mã yêu cầu, giá và API là **dữ liệu học tập giả lập**; không phản ánh hệ thống hoặc dữ liệu thật. Code dùng Angular standalone, Signals và RxJS 7 theo cấu trúc hiện đại. Khi áp dụng vào sản phẩm, cần kiểm tra phiên bản Angular/RxJS và hợp đồng API thực tế.

## 1. Mục tiêu đầu ra

Sau khi hoàn tất lab, bạn phải có thể:

1. Viết một **bảng chuyển trạng thái** cho tải dữ liệu, lỗi, hủy, retry, chọn đối tượng khác và đổi phiên.
2. Định nghĩa state bằng **discriminated union** thay vì các cờ boolean có thể mâu thuẫn.
3. Tách **draft input**, **trạng thái request hiện hành**, **event/command**, **HTTP side effect** và **view model**.
4. Xây dựng một **hàm transition thuần** để unit test mọi đường đi, kể cả event không hợp lệ.
5. Dùng Signal làm **state hiện hành**, Subject làm **dòng command không được phép mất event**.
6. Dùng `switchMap` cho chính sách **latest wins** của GET; Cancel chủ động phải unsubscribe request hiện hành.
7. Bảo vệ reducer bằng `requestId + scopeEpoch` để chặn response cũ dù có đường callback không hủy được.
8. Chuyển HTTP success, 404, 503 và response sai cấu trúc thành trạng thái có kiểu.
9. Chứng minh **cancel khác error**, và **HTTP success nhưng unavailable** vẫn là success về mặt truy vấn.
10. Kiểm thử reducer, RxJS concurrency, số HTTP request, hủy, đổi tenant và DOM `OnPush`.
11. Biết khi nào chuyển mô hình sang NgRx Store/Effects/Selectors mà vẫn giữ hợp đồng transition.
12. Có một bộ acceptance criteria, các bước chạy tay và bài tập tự đối chiếu.

## 2. Bối cảnh và yêu cầu của feature

Một người dùng đã được xác minh muốn xem **báo giá tham khảo và tình trạng sẵn sàng** của một thiết bị trước khi gửi yêu cầu thuê.

| Dữ kiện học tập | Giá trị | Vai trò |
|---|---|---|
| User A | `U-01` | Người đang đăng nhập |
| Tenant A | `T-10` | Scope hiện hành |
| Epoch A | `7` | Thế hệ xác minh phiên |
| Thiết bị đầu tiên | `E-14` | Xe đạp địa hình |
| Giá server trả | 60.000 VND/ngày | Thuộc response, không tự đặt ở client |
| Thiết bị thứ hai | `E-31` | Ống kính, có thể đang unavailable |
| User B | `U-02` | Người đăng nhập sau A |
| Tenant B | `T-20` | Scope khác A |
| Epoch B | `8` | Thế hệ phiên mới |
| Thiết bị B | `E-42` | Máy khoan |
| Giá server trả B | 85.000 VND/ngày | Chỉ dùng cho response của B |

Một GET được giả lập:

```http
GET /api/tenants/T-10/equipment/E-14/quote
```

Response thành công:

```json
{
  "equipmentId": "E-14",
  "tenantId": "T-10",
  "dailyPriceVnd": 60000,
  "availability": "available"
}
```

**Không có thao tác thuê thật trong lab.** GET chỉ xem thông tin, vì vậy hủy subscription có thể được dùng để bỏ kết quả không còn cần. Nếu thay bằng POST đặt thuê, không được bê nguyên `switchMap` và giả định unsubscribe đã rollback giao dịch server.

### Danh sách hành vi bắt buộc

- **Chưa tải:** `idle`, không có data/response cũ.
- **Nhấn Tải:** `loading`, ghi rõ thiết bị và `requestId`.
- **HTTP thành công:** `success` và lưu quote đã được xác thực runtime.
- **HTTP lỗi:** `error` có mã lỗi, vẫn biết cần retry thiết bị nào.
- **Nhấn Hủy khi đang tải:** `cancelled`, HTTP client bị unsubscribe; không tự coi đây là HTTP error.
- **Nhấn Tải đối tượng mới trước khi request cũ xong:** hủy GET cũ, chỉ request mới được commit.
- **Retry:** mở **một lần GET mới** với `requestId` mới; không retry vô hạn hoặc lặp submit bất ngờ.
- **Logout/đổi tenant:** reset thành `idle` và chặn mọi outcome của epoch/tenant cũ.
- **Tải thành công nhưng unavailable:** vẫn là `success`, với `availability='unavailable'` do server trả.

## 3. Vẽ state machine trước khi viết component

```mermaid
stateDiagram-v2
  [*] --> idle
  idle --> loading: loadRequested hợp lệ
  loading --> success: loadSucceeded đúng request/epoch
  loading --> error: loadFailed đúng request/epoch
  loading --> cancelled: cancelRequested đúng request
  loading --> loading: loadRequested mới (thay GET cũ)
  success --> loading: loadRequested
  error --> loading: retry / loadRequested
  cancelled --> loading: loadRequested
  idle --> idle: logout/scope reset
  success --> idle: sessionChanged
  loading --> idle: sessionChanged
  error --> idle: sessionChanged
  cancelled --> idle: sessionChanged
```

Đồ thị không vẽ những event **bị từ chối**: ví dụ `cancelRequested` ở `idle` hoặc `loadSucceeded` không khớp request hiện hành thì reducer giữ nguyên state.

### Bảng transition chính thức

| Phase trước | Event | Điều kiện | Phase sau |
|---|---|---|---|
| Bất kỳ | `scopeChanged` | Epoch mới lớn hơn | `idle`; thay scope |
| `idle/success/error/cancelled` | `loadRequested` | Đã xác minh session, mã thiết bị hợp lệ | `loading` |
| `loading` | `loadRequested` mới | Request ID mới, scope đúng | `loading` mới; GET cũ bị thay |
| `loading` | `loadSucceeded` | Cùng epoch, request ID, tenant, equipment | `success` |
| `loading` | `loadFailed` | Cùng epoch và request ID | `error` |
| `loading` | `cancelRequested` | Cùng epoch và request ID | `cancelled` |
| `idle/error/success/cancelled` | `cancelRequested` | Không còn request tải | Giữ nguyên |
| Bất kỳ | `loadSucceeded/loadFailed` cũ | Sai epoch hoặc request ID | Giữ nguyên |
| Bất kỳ | `loadRequested` | Chưa xác minh scope hoặc ID không hợp lệ | Giữ nguyên |

**Chính sách rõ ràng:** một feature chỉ giữ **một GET quan tâm tại một thời điểm**. Nếu người dùng chọn E-42 trong khi đang tải E-14, E-42 **thay** E-14. Chọn `switchMap` vì đây là GET latest-wins, không phải vì nó luôn nhanh hơn `concatMap` hay `exhaustMap`.

## 4. Phân biệt năm trạng thái và những trường hợp dễ hiểu sai

| Phase | Ý nghĩa | Phải chứa | Không được chứa |
|---|---|---|---|
| `idle` | Chưa có request cần xem | Không bắt buộc payload | Quote của tenant trước |
| `loading` | Có một GET hiện hành | equipmentId, requestId | Quote được coi là kết quả mới |
| `success` | Backend trả quote hợp lệ | equipmentId, requestId, quote | HTTP error đang active |
| `error` | GET thất bại/chưa lấy được quote | equipmentId, requestId, errorCode | Quote giả như success |
| `cancelled` | Client đã chủ động ngừng quan tâm GET | equipmentId, requestId, reason | Ngầm hiểu là server rollback |

**Cancel khác Error:** bấm Hủy là quyết định từ UI hoặc feature, không nhất thiết là lỗi HTTP. Nếu `catchError` nhận một lỗi sau khi request đã bị hủy, state guard vẫn phải từ chối outcome cũ.

**Success khác Available:** một quote hợp lệ có `availability='unavailable'` vẫn chứng minh GET thành công. UI cần hiển thị “Thiết bị chưa sẵn sàng”, không chuyển `error` vì không có thiết bị.

**Không có data khác data rỗng:** Lab tải một quote nên không dùng array rỗng cho `idle`. Với feature danh sách, `success([])` là thành công với danh sách rỗng; `idle` là chưa tải.

## 5. Tổ chức lớp code và quyền sở hữu state

```text
Feature shell / Component OnPush
    │       │
    │       └── Signals: draft equipment ID, VM
    │
    ▼
EquipmentQuoteFacade  (component-scoped provider)
    │
    ├── Pure transition(currentState, event) → nextState
    │
    ├── Subject<Command> → switchMap → HTTP GET
    │                               └── outcome event → transition
    │
    └── verifiedSession$ → scopeChanged + cancel GET cũ
                              │
                              ▼
EquipmentQuoteApi (HttpClient + runtime parser)
```

Chia thành các đơn vị có thể test độc lập:

1. `models.ts`: kiểu state, event, quote.
2. `machine.ts`: reducer thuần và validation.
3. `api.ts`: HTTP GET và parse response.
4. `facade.ts`: Signal state, command stream, scope và subscription lifecycle.
5. `component.ts`: template đọc VM và phát intent.
6. `*.spec.ts`: test từng tầng và một luồng tích hợp.

Tên file là **gợi ý khi triển khai trong project riêng**, không phải yêu cầu tạo thêm file từ bài Markdown này. Mọi mảnh code phía dưới thuộc cùng một feature giả định.

## 6. Session phải đến từ nguồn đã được xác minh

Các thao tác tải dữ liệu riêng của tenant cần một snapshot auth có **epoch** để nhận diện phiên:

```ts
// equipment-quote.models.ts
export interface SessionContext {
  readonly userId: string;
  readonly tenantId: string;
}

export interface VerifiedSession {
  readonly epoch: number;
  readonly context: SessionContext | null;
}

export const signedOutSession: VerifiedSession = {
  epoch: 0,
  context: null,
};

export const sessionA: VerifiedSession = {
  epoch: 7,
  context: { userId: 'U-01', tenantId: 'T-10' },
};

export const sessionB: VerifiedSession = {
  epoch: 8,
  context: { userId: 'U-02', tenantId: 'T-20' },
};
```

`VerifiedSession` phải do auth/session adapter **đã xác minh** phát; không coi user nhập một tenant ID tùy ý là bằng chứng có quyền. Epoch tăng khi logout, đổi user/tenant, hoặc đăng nhập lại cùng tài khoản; A → B → A là ba thế hệ, không thể chỉ so `tenantId`.

### Điểm nối DI

```ts
// verified-session.token.ts
import { InjectionToken } from '@angular/core';
import { Observable } from 'rxjs';

export const VERIFIED_SESSION$ =
  new InjectionToken<Observable<VerifiedSession>>(
    'Current verified session snapshots',
  );
```

Trong sản phẩm, provider này được nối với một nguồn session **thật**, có giá trị hiện hành (ví dụ Observable dựa trên auth state selector). Trong lab tests, `BehaviorSubject` giả lập nguồn ấy. Không tự tạo một `AuthService` “luôn đăng nhập” để né bài toán scope; backend vẫn phải thực thi authorization.

## 7. Domain model: kiểu dữ liệu khiến trạng thái sai khó biểu diễn

```ts
// equipment-quote.models.ts (tiếp)
export interface EquipmentQuote {
  readonly tenantId: string;
  readonly equipmentId: string;
  readonly dailyPriceVnd: number;
  readonly availability: 'available' | 'unavailable';
}

export type LoadErrorCode =
  | 'NOT_FOUND'
  | 'NETWORK_OR_SERVER'
  | 'INVALID_RESPONSE';

export type QuotePhase =
  | { readonly kind: 'idle' }
  | {
      readonly kind: 'loading';
      readonly equipmentId: string;
      readonly requestId: string;
    }
  | {
      readonly kind: 'success';
      readonly equipmentId: string;
      readonly requestId: string;
      readonly quote: EquipmentQuote;
    }
  | {
      readonly kind: 'error';
      readonly equipmentId: string;
      readonly requestId: string;
      readonly code: LoadErrorCode;
    }
  | {
      readonly kind: 'cancelled';
      readonly equipmentId: string;
      readonly requestId: string;
      readonly reason: 'user';
    };

export interface QuoteFeatureState {
  readonly epoch: number;
  readonly context: SessionContext | null;
  readonly phase: QuotePhase;
}

export const initialQuoteState: QuoteFeatureState = {
  epoch: 0,
  context: null,
  phase: { kind: 'idle' },
};
```

Trong `QuotePhase`, `quote` chỉ tồn tại ở nhánh `success`, `code` chỉ tồn tại ở `error`, `reason` chỉ tồn tại ở `cancelled`. Vì vậy một màn hình không thể vô tình lấy `state.phase.quote` khi đang loading mà không có phép thu hẹp kiểu.

### Không sao chép dữ liệu sensitive sang nhiều nhánh

Khi chuyển từ `success` sang `loading`, model này **không giữ quote cũ**. Đây là chính sách đơn giản cho lab vì hiển thị kết quả tenant cũ trong lượt tải mới dễ gây nhầm. Một sản phẩm có chủ đích “stale while revalidate” có thể dùng state phức tạp hơn, nhưng phải gắn data với **scope + query đã áp dụng**, và không bao giờ giữ dữ liệu khi quyền đã thay đổi.

## 8. Event union: mô tả những điều đã xảy ra

Hãy phân biệt **command cần thực hiện** với **event xác nhận kết quả**:

```ts
// equipment-quote.machine.ts
export type QuoteEvent =
  | {
      readonly type: 'scopeChanged';
      readonly session: VerifiedSession;
    }
  | {
      readonly type: 'loadRequested';
      readonly epoch: number;
      readonly equipmentId: string;
      readonly requestId: string;
    }
  | {
      readonly type: 'loadSucceeded';
      readonly epoch: number;
      readonly requestId: string;
      readonly quote: EquipmentQuote;
    }
  | {
      readonly type: 'loadFailed';
      readonly epoch: number;
      readonly requestId: string;
      readonly code: LoadErrorCode;
    }
  | {
      readonly type: 'cancelRequested';
      readonly epoch: number;
      readonly requestId: string;
    };
```

Ý nghĩa:

- `scopeChanged` là sự kiện do **auth/session adapter đã xác minh** phát.
- `loadRequested` cho reducer biết user muốn bắt đầu **một lượt tải cụ thể**.
- `loadSucceeded` nói một GET đã trả kết quả hợp lệ; chưa được phép commit nếu request đó không còn hiện hành.
- `loadFailed` nói GET thất bại với mã lỗi rõ ràng; không dùng `'cancelled'` để mã hóa lỗi mạng.
- `cancelRequested` thể hiện user muốn **ngừng quan tâm đến GET**, không khẳng định server thực hiện nghiệp vụ hủy.

`requestId` là **định danh nội bộ cho một lượt tải**. Với GET trong lab, một bộ đếm cục bộ theo facade là đủ để phân biệt các request song song hoặc đến muộn; **đây không phải idempotency key toàn cục** và không dùng làm khóa bảo đảm POST không trùng.

## 9. Hàm guard: outcome phải thuộc request đang tải

Trước khi giảm state, xác định chính xác khi nào một HTTP outcome được chấp nhận:

```ts
type LoadingFeatureState = QuoteFeatureState & {
  readonly context: SessionContext;
  readonly phase: Extract<QuotePhase, { kind: 'loading' }>;
};

function isLoadingFor(
  state: QuoteFeatureState,
  epoch: number,
  requestId: string,
): state is LoadingFeatureState {
  return state.context !== null
    && state.epoch === epoch
    && state.phase.kind === 'loading'
    && state.phase.requestId === requestId;
}

function matchesCurrentQuote(
  state: LoadingFeatureState,
  quote: EquipmentQuote,
): boolean {
  return quote.tenantId === state.context.tenantId
    && quote.equipmentId === state.phase.equipmentId
    && Number.isSafeInteger(quote.dailyPriceVnd)
    && quote.dailyPriceVnd >= 0
    && (
      quote.availability === 'available'
      || quote.availability === 'unavailable'
    );
}
```

Chỉ so `equipmentId` **không đủ**: hai lần tải E-14 có thể là hai request khác nhau; chỉ so `tenantId` **không đủ**: user có thể logout và login lại cùng tenant. Bộ ba **`epoch + requestId + current phase`** giúp từ chối các kết quả thuộc phiên hoặc lượt tải khác.

`matchesCurrentQuote` kiểm tra cả tenant và thiết bị trả về, cộng với số tiền hợp lệ. Đây là một lớp phòng vệ ngay tại reducer; API parser ở phần sau cũng cần runtime validation.

## 10. Reducer thuần: thực thi đúng state machine

```ts
// equipment-quote.machine.ts (tiếp)
function assertNever(value: never): never {
  throw new Error('Unhandled event: ' + String(value));
}

export function reduceQuoteFeature(
  state: QuoteFeatureState,
  event: QuoteEvent,
): QuoteFeatureState {
  switch (event.type) {
    case 'scopeChanged': {
      const { epoch, context } = event.session;

      // Chỉ auth adapter được phát epoch mới có ý nghĩa.
      // Reject thông báo bị đảo thứ tự, trùng hoặc không hợp lệ.
      if (!Number.isSafeInteger(epoch) || epoch <= state.epoch) {
        return state;
      }

      return {
        epoch,
        context,
        phase: { kind: 'idle' },
      };
    }

    case 'loadRequested': {
      const equipmentId = event.equipmentId.trim();
      if (state.context === null
        || state.epoch !== event.epoch
        || equipmentId.length === 0
        || event.requestId.trim().length === 0) {
        return state;
      }

      // Không phát lại cùng identity khi nó đã là request hiện hành.
      if (state.phase.kind === 'loading'
        && state.phase.requestId === event.requestId) {
        return state;
      }

      return {
        ...state,
        phase: {
          kind: 'loading',
          equipmentId,
          requestId: event.requestId,
        },
      };
    }

    case 'loadSucceeded': {
      if (!isLoadingFor(state, event.epoch, event.requestId)) {
        return state;
      }

      if (!matchesCurrentQuote(state, event.quote)) {
        return {
          ...state,
          phase: {
            kind: 'error',
            equipmentId: state.phase.equipmentId,
            requestId: event.requestId,
            code: 'INVALID_RESPONSE',
          },
        };
      }

      return {
        ...state,
        phase: {
          kind: 'success',
          equipmentId: state.phase.equipmentId,
          requestId: event.requestId,
          quote: event.quote,
        },
      };
    }

    case 'loadFailed': {
      if (!isLoadingFor(state, event.epoch, event.requestId)) {
        return state;
      }

      return {
        ...state,
        phase: {
          kind: 'error',
          equipmentId: state.phase.equipmentId,
          requestId: event.requestId,
          code: event.code,
        },
      };
    }

    case 'cancelRequested': {
      if (!isLoadingFor(state, event.epoch, event.requestId)) {
        return state;
      }

      return {
        ...state,
        phase: {
          kind: 'cancelled',
          equipmentId: state.phase.equipmentId,
          requestId: event.requestId,
          reason: 'user',
        },
      };
    }

    default:
      return assertNever(event);
  }
}
```

### Tại sao reducer trả lại cùng reference khi event sai?

Nếu event cũ không được chấp nhận, reducer trả chính `state`, thay vì tạo `{...state}` không cần thiết. Điều này bảo toàn tính thuần, giúp Signal equality mặc định và các computed/selectors không phải cập nhật vì một transition không thực sự xảy ra.

**Reducer không làm side effect:** không có `HttpClient`, `subscribe`, `Date.now()`, UUID factory hoặc Router. Cùng `state` và `event` phải cho cùng kết quả. Tất cả network orchestration nằm ở facade.

## 11. Thử transition bằng tay với một timeline xác định

```ts
let state = initialQuoteState;

state = reduceQuoteFeature(state, {
  type: 'scopeChanged',
  session: sessionA,
});
// state.phase.kind === 'idle', state.epoch === 7.

state = reduceQuoteFeature(state, {
  type: 'loadRequested',
  epoch: 7,
  equipmentId: 'E-14',
  requestId: 'load-1',
});
// state.phase.kind === 'loading'.

state = reduceQuoteFeature(state, {
  type: 'loadSucceeded',
  epoch: 7,
  requestId: 'load-1',
  quote: {
    tenantId: 'T-10',
    equipmentId: 'E-14',
    dailyPriceVnd: 60000,
    availability: 'available',
  },
});
// state.phase.kind === 'success'.
```

Tại mỗi bước, inspect **phase, requestId, epoch và payload**. Chỉ assert `success` cuối cùng sẽ bỏ sót việc state có từng vào loading hay không.

### Cùng request nhưng kết quả đến sau Cancel

```ts
let pending = reduceQuoteFeature(
  {
    epoch: 7,
    context: sessionA.context,
    phase: { kind: 'idle' },
  },
  {
    type: 'loadRequested',
    epoch: 7,
    equipmentId: 'E-14',
    requestId: 'load-1',
  },
);

pending = reduceQuoteFeature(pending, {
  type: 'cancelRequested',
  epoch: 7,
  requestId: 'load-1',
});
// pending.phase.kind === 'cancelled'.

const late = reduceQuoteFeature(pending, {
  type: 'loadSucceeded',
  epoch: 7,
  requestId: 'load-1',
  quote: {
    tenantId: 'T-10',
    equipmentId: 'E-14',
    dailyPriceVnd: 60000,
    availability: 'available',
  },
});

// late === pending: result bị chặn vì không còn ở loading.
```

Thao tác hủy subscription vẫn cần được thực hiện ở RxJS; reducer guard là lớp bảo vệ thứ hai khi outcome cũ được dispatch từ một đường khác hoặc callback không hỗ trợ cancel.

## 12. View model dẫn xuất thay vì nhân bản cờ

State machine là dữ liệu gốc. UI không nên giữ thêm `isLoading`, `isError` hoặc `result` mutable độc lập. Tạo VM thuần từ state và draft:

```ts
// equipment-quote.vm.ts
export interface QuoteVm {
  readonly phase: QuotePhase['kind'];
  readonly draftEquipmentId: string;
  readonly appliedEquipmentId: string | null;
  readonly scopeEpoch: number | null;
  readonly canLoad: boolean;
  readonly canCancel: boolean;
  readonly canRetry: boolean;
  readonly busy: boolean;
  readonly quote: EquipmentQuote | null;
  readonly errorMessage: string | null;
  readonly cancelledMessage: string | null;
}

export function selectQuoteVm(
  state: QuoteFeatureState,
  draftId: string,
): QuoteVm {
  const phase = state.phase;
  const appliedEquipmentId = phase.kind === 'idle'
    ? null
    : phase.equipmentId;

  const errorMessage = phase.kind !== 'error'
    ? null
    : phase.code === 'NOT_FOUND'
      ? 'Không tìm thấy thiết bị trong phạm vi hiện tại.'
      : phase.code === 'INVALID_RESPONSE'
        ? 'Dữ liệu trả về không đúng định dạng.'
        : 'Không thể tải thông tin. Có thể thử lại.';

  return {
    phase: phase.kind,
    draftEquipmentId: draftId,
    appliedEquipmentId,
    scopeEpoch: state.context === null ? null : state.epoch,
    canLoad: state.context !== null && draftId.trim().length > 0,
    canCancel: phase.kind === 'loading',
    canRetry: state.context !== null && phase.kind === 'error',
    busy: phase.kind === 'loading',
    quote: phase.kind === 'success' ? phase.quote : null,
    errorMessage,
    cancelledMessage: phase.kind === 'cancelled'
      ? 'Đã dừng tải ở phía ứng dụng.'
      : null,
  };
}
```

Ở VM, `canLoad` có thể vẫn là `true` trong phase loading **nếu draft hợp lệ**. Điều này là chủ đích: người dùng có thể thay mã thiết bị và yêu cầu một GET mới (latest-wins). Nút **Hủy tải** xuất hiện khi `canCancel=true`. Nếu sản phẩm muốn khóa Load trong lúc loading, phải đổi policy và test lại, không chỉ thêm thuộc tính `disabled` vào template.

Đổi `draftId` chưa tự tải HTTP và không tự biến quote cũ thành kết quả của draft mới. `appliedEquipmentId` luôn cho UI biết **quote đang hiển thị thuộc mã nào**.

## 13. Hợp đồng cancel: người dùng, chuyển request, chuyển scope

Ba trường hợp dễ bị gộp sai:

| Tình huống | Lý do unsubscribe | State mong muốn |
|---|---|---|
| Người dùng bấm **Hủy** | Không muốn tiếp tục GET hiện hành | `cancelled` có `reason:'user'` |
| Người dùng tải **E-42** thay E-14 | E-14 không còn là query cần quan tâm | `loading` E-42, **không thoáng `cancelled` của E-14** |
| Auth đổi T-10 → T-20 | Scope cũ không còn được phép hiển thị | `idle` theo epoch mới, **không giữ quote cũ** |

Không dispatch một `loadFailed` khi người dùng hủy và cũng không phát `loadCancelled` cho mọi `switchMap` unsubscribe. Nếu dùng `finalize` để theo dõi cleanup, nhớ rằng nó chạy cả khi complete, error và unsubscribe; **không coi mọi finalize là hủy từ người dùng**.

## 14. Lý do dùng Subject cho command, Signal cho state

Signals biểu diễn **giá trị hiện hành** và có thể gom nhiều lần ghi trước khi effect ổn định. Bài này cần xử lý mỗi lệnh Load/Cancel theo thứ tự thực tế, nên dùng `Subject`:

```ts
// equipment-quote.commands.ts
export type QuoteWorkCommand =
  | {
      readonly kind: 'load';
      readonly epoch: number;
      readonly scope: SessionContext;
      readonly equipmentId: string;
      readonly requestId: string;
    }
  | { readonly kind: 'stop' };
```

`QuoteWorkCommand` là tín hiệu cho pipeline RxJS, **không phải state lưu trong Signal**. Trong facade, lệnh được đưa qua `Subject<QuoteWorkCommand>`. `switchMap` nhận `stop` và trả `EMPTY` để unsubscribe GET đang active.

### Tại sao không dùng `toObservable(loadCommandSignal)`?

Nếu gọi `set(loadCommandA)`, `set(loadCommandB)` liên tiếp trước stabilization, Observable có thể chỉ thấy command B. Với command (đặc biệt là POST hoặc thao tác không được phép mất), đây là semantics sai. `Subject`/NgRx Actions lưu thứ tự event thích hợp hơn; dùng Signal cho state/VM dẫn xuất.

## 15. HTTP API: đọc `unknown`, validate dữ liệu trước khi lưu

Không nên viết `http.get<EquipmentQuote>()` rồi tin rằng TypeScript đã kiểm tra JSON. Generic chỉ cho compiler biết **kiểu dữ liệu được kỳ vọng**; server có thể trả thiếu field, nhầm tenant, sai giá hoặc trạng thái không nằm trong union.

```ts
// equipment-quote.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map } from 'rxjs';

export class QuoteContractError extends Error {
  constructor() {
    super('Equipment quote response does not match the request');
    this.name = 'QuoteContractError';
  }
}

function parseQuote(
  raw: unknown,
  scope: SessionContext,
  equipmentId: string,
): EquipmentQuote {
  if (typeof raw !== 'object' || raw === null) {
    throw new QuoteContractError();
  }

  const value = raw as Record<string, unknown>;
  const returnedTenant = value['tenantId'];
  const returnedEquipment = value['equipmentId'];
  const dailyPrice = value['dailyPriceVnd'];
  const availability = value['availability'];

  if (typeof returnedTenant !== 'string'
    || returnedTenant !== scope.tenantId
    || typeof returnedEquipment !== 'string'
    || returnedEquipment !== equipmentId
    || typeof dailyPrice !== 'number'
    || !Number.isSafeInteger(dailyPrice)
    || dailyPrice < 0
    || (
      availability !== 'available'
      && availability !== 'unavailable'
    )) {
    throw new QuoteContractError();
  }

  return {
    tenantId: returnedTenant,
    equipmentId: returnedEquipment,
    dailyPriceVnd: dailyPrice,
    availability,
  };
}

@Injectable({ providedIn: 'root' })
export class EquipmentQuoteApi {
  private readonly http = inject(HttpClient);

  getQuote(
    scope: SessionContext,
    equipmentId: string,
  ): Observable<EquipmentQuote> {
    const url =
      '/api/tenants/' + encodeURIComponent(scope.tenantId)
      + '/equipment/' + encodeURIComponent(equipmentId) + '/quote';

    return this.http.get<unknown>(url).pipe(
      map(raw => parseQuote(raw, scope, equipmentId)),
    );
  }
}
```

Parser xác nhận **tenant trả về trùng tenant đã request**, `equipmentId` trùng ID được chọn, số tiền là số nguyên không âm và `availability` hợp lệ. Nó không thể chứng minh user được phép truy cập tenant: **backend phải xác thực quyền theo session/token**, không tin đường dẫn do client gửi.

### HTTP errors thành mã lỗi có kiểu

```ts
// equipment-quote.api.ts (tiếp)
import { HttpErrorResponse } from '@angular/common/http';

export function toLoadErrorCode(error: unknown): LoadErrorCode {
  if (error instanceof QuoteContractError) {
    return 'INVALID_RESPONSE';
  }

  if (error instanceof HttpErrorResponse && error.status === 404) {
    return 'NOT_FOUND';
  }

  return 'NETWORK_OR_SERVER';
}
```

Ở đây 404 được hiển thị là “không tìm thấy trong phạm vi hiện tại”, không suy ra lý do bảo mật hay trạng thái tồn kho. HTTP 401/403 phải được xử lý theo auth/permission policy của sản phẩm; không khuyến khích retry vô hạn để vượt qua lỗi quyền.

### Thành công về HTTP không đồng nghĩa “thiết bị sẵn sàng”

```json
{
  "equipmentId": "E-31",
  "tenantId": "T-10",
  "dailyPriceVnd": 45000,
  "availability": "unavailable"
}
```

Response này hợp lệ và dẫn đến `phase.kind === 'success'`. UI sẽ giải thích “chưa sẵn sàng”, không tự biến thành error hay gửi một yêu cầu thuê mới.

## 16. Facade: tạo một owner cho state và command stream

Facade được provide theo **component/feature shell**, không ở root nếu state nhạy cảm phụ thuộc user/tenant. Trong ví dụ, một facade instance có một state Signal, một Subject command và hai subscriptions được dọn bởi `DestroyRef`.

```ts
// equipment-quote.facade.ts
import {
  DestroyRef,
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { EMPTY, Subject, catchError, map, of, switchMap } from 'rxjs';

@Injectable()
export class EquipmentQuoteFacade {
  private readonly api = inject(EquipmentQuoteApi);
  private readonly verifiedSession$ = inject(VERIFIED_SESSION$);
  private readonly destroyRef = inject(DestroyRef);

  private readonly _state = signal<QuoteFeatureState>(
    initialQuoteState
  );
  private readonly _draftId = signal('');
  private readonly commands$ = new Subject<QuoteWorkCommand>();
  private sequence = 0;

  readonly state = this._state.asReadonly();
  readonly draftId = this._draftId.asReadonly();
  readonly vm = computed(() =>
    selectQuoteVm(this._state(), this._draftId())
  );

  constructor() {
    // Lắng nghe command TRƯỚC khi chấp nhận tương tác.
    this.commands$.pipe(
      switchMap(command => {
        if (command.kind === 'stop') return EMPTY;

        return this.api.getQuote(
          command.scope,
          command.equipmentId,
        ).pipe(
          map((quote): QuoteEvent => ({
            type: 'loadSucceeded',
            epoch: command.epoch,
            requestId: command.requestId,
            quote,
          })),
          catchError((error: unknown) => of<QuoteEvent>({
            type: 'loadFailed',
            epoch: command.epoch,
            requestId: command.requestId,
            code: toLoadErrorCode(error),
          })),
        );
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(event => {
      this._state.update(current => reduceQuoteFeature(current, event));
    });

    // Source có current snapshot từ auth adapter.
    this.verifiedSession$.pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(session => {
      const current = this._state();
      const next = reduceQuoteFeature(current, {
        type: 'scopeChanged',
        session,
      });

      if (next !== current) {
        // Reset state NGAY khi scope mới đã được xác minh.
        this._state.set(next);
        this._draftId.set('');

        // switchMap nhận stop và unsubscribe GET scope cũ.
        this.commands$.next({ kind: 'stop' });
      }
    });
  }

  setDraftEquipmentId(value: string): void {
    this._draftId.set(value);
  }

  load(): void {
    this.startLoad(this._draftId());
  }

  retry(): void {
    const phase = this._state().phase;
    if (phase.kind === 'error') {
      this.startLoad(phase.equipmentId);
    }
  }

  cancel(): void {
    const current = this._state();
    if (current.phase.kind !== 'loading') return;

    const next = reduceQuoteFeature(current, {
      type: 'cancelRequested',
      epoch: current.epoch,
      requestId: current.phase.requestId,
    });

    if (next !== current) {
      this._state.set(next);
      this.commands$.next({ kind: 'stop' });
    }
  }

  private startLoad(rawId: string): void {
    const current = this._state();
    const equipmentId = rawId.trim();
    if (current.context === null || equipmentId.length === 0) {
      return;
    }

    // Chỉ cần unique theo facade instance cho một GET.
    // Không sử dụng làm global idempotency key.
    const requestId = 'load-' + (++this.sequence);
    const event: QuoteEvent = {
      type: 'loadRequested',
      epoch: current.epoch,
      equipmentId,
      requestId,
    };
    const next = reduceQuoteFeature(current, event);
    if (next === current) return;

    this._state.set(next); // loading xảy ra đồng bộ.
    this.commands$.next({
      kind: 'load',
      epoch: current.epoch,
      scope: current.context,
      equipmentId,
      requestId,
    });
  }
}
```

### Bốn quyết định khó thấy trong 20 dòng đầu

1. `commands$` được subscribe **trước** `verifiedSession$`, để khi auth phát một session đồng bộ thì đã có người xử lý lệnh `stop`.
2. `scopeChanged` được reduce **trước khi** phát `stop`: ngay khi auth đổi, state không còn payload scope cũ, kể cả nếu callback nào đó chạy trong khoảng unsubscribe.
3. `load()` cập nhật `loading` **trước khi** phát command. Nếu API trả đồng bộ trong fake test, outcome vẫn thấy đúng `phase.kind='loading'`.
4. `catchError` nằm **trên từng HTTP inner observable**, nên một request 503 không kết thúc subscription lâu dài tới `commands$`.

**Giới hạn quan trọng:** Mô hình này giả định `verifiedSession$` phát thông báo đổi scope đúng lúc, từ auth adapter đáng tin. Nếu nguồn scope đi qua một bridge có stabilization bất đồng bộ, ví dụ `toObservable(authSignal)`, cancellation ở đây chỉ bắt đầu khi Observable phát scope mới. Dữ liệu nhạy cảm đòi hỏi thêm guard ở auth/state layer để không render sai trong khoảng trễ đó.

## 17. Vì sao Cancel dừng HTTP thật ở phía client?

Trong facade:

```ts
// Lược đồ pipeline:
commands$.pipe(
  switchMap(command =>
    command.kind === 'stop'
      ? EMPTY
      : api.getQuote(command.scope, command.equipmentId)
  ),
);
```

`switchMap` unsubscribe **inner Observable cũ** trước khi subscribe inner mới. Khi nhận `{kind:'stop'}`, inner mới là `EMPTY`, nên GET cũ bị unsubscribe và không còn subscriber nhận response. `HttpClient` có cơ chế teardown cho request bị unsubscribe; test HTTP sẽ xác minh bằng `TestRequest.cancelled`.

**Không tự suy server rollback.** Dù client đã hủy nhận GET, backend có thể đã xử lý hoặc tiếp tục công việc. Đặc biệt nếu đổi sang POST tạo đơn thuê, quyết định concurrency/retry/idempotency phải thiết kế lại theo nghiệp vụ.

### Tại sao không cần `takeUntil(cancel$)` ở inner?

`switchMap` trên stream chứa **cả Load và Stop** đã là một cơ chế cancellation đầy đủ cho bài này. Thêm notifier riêng không sai nếu contract yêu cầu, nhưng làm tăng số đường điều phối, dễ có hai tín hiệu cancel cạnh tranh. Chọn một cơ chế rõ, test tương ứng và tránh dispatch success từ `finalize`.

## 18. Thời điểm thay đổi state và thời điểm HTTP gửi đi

```text
T0: state idle, auth T-10/epoch7
T1: setDraftEquipmentId('E-14')
    - draft Signal cập nhật ngay, chưa có GET

T2: facade.load()
    - reduce(loadRequested) → loading(load-1)
    - commands$.next(load) → switchMap subscribe GET E-14

T3: user bấm Cancel trong khi GET còn pending
    - reduce(cancelRequested) → cancelled(load-1)
    - commands$.next(stop) → unsubscribe GET E-14

T4: SDK cũ hoặc code ngoài RxJS phát late loadSucceeded(load-1)
    - reducer kiểm tra loading + epoch + requestId
    - state vẫn cancelled, không nhận quote cũ

T5: user nhấn Load lại
    - loadRequested(load-2) → loading
    - GET E-14 mới
```

Tại T3, **Cancel state được ghi đồng bộ** trước unsubscribe. Chúng ta không đợi một HTTP error để chuyển sang cancelled. Tại T4, test có thể đưa một event cũ vào reducer thuần để chứng minh guard, nhưng không cố `flush` một HTTP request đã bị hủy trong `HttpTestingController`.

## 19. Component standalone và template `OnPush`

```ts
// equipment-quote.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-equipment-quote',
  standalone: true,
  providers: [EquipmentQuoteFacade],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      <h2>Xem báo giá thiết bị</h2>

      <label for="equipment-id">Mã thiết bị</label>
      <input
        #equipmentId
        id="equipment-id"
        type="text"
        [value]="facade.draftId()"
        (input)="facade.setDraftEquipmentId(equipmentId.value)"
      />

      <button
        type="button"
        [disabled]="!facade.vm().canLoad"
        (click)="facade.load()">
        Tải báo giá
      </button>

      @if (facade.vm(); as vm) {
        @switch (vm.phase) {
          @case ('idle') {
            <p role="status">Chưa có lượt tải.</p>
          }

          @case ('loading') {
            <p role="status">
              Đang tải {{ vm.appliedEquipmentId }}...
            </p>
            <button type="button"
              [disabled]="!vm.canCancel"
              (click)="facade.cancel()">
              Hủy tải
            </button>
          }

          @case ('success') {
            @if (vm.quote; as quote) {
              <p>Thiết bị: {{ quote.equipmentId }}</p>
              <p>Giá/ngày: {{ quote.dailyPriceVnd }} VND</p>
              @if (quote.availability === 'available') {
                <p>Thiết bị đang sẵn sàng.</p>
              } @else {
                <p>Thiết bị chưa sẵn sàng.</p>
              }
            }
          }

          @case ('error') {
            <p role="alert">{{ vm.errorMessage }}</p>
            <button type="button"
              [disabled]="!vm.canRetry"
              (click)="facade.retry()">
              Thử lại
            </button>
          }

          @case ('cancelled') {
            <p role="status">{{ vm.cancelledMessage }}</p>
          }
        }
      }
    </section>
  `,
})
export class EquipmentQuoteComponent {
  readonly facade = inject(EquipmentQuoteFacade);
}
```

`OnPush` đọc Signal `vm()` và `draftId()`; Angular theo dõi các dependency này khi template được kiểm tra. Test DOM cần `fixture.detectChanges()` hoặc cơ chế synchronization tương đương sau khi state thay đổi. Component không subscribe HTTP thủ công, không giữ một `lastQuote` riêng, và không tự chuyển phase sang success khi người dùng click.

### Vị trí provider quyết định vòng đời

Trong ví dụ `providers: [EquipmentQuoteFacade]` làm facade sống theo component. Khi component bị destroy, `takeUntilDestroyed` hủy subscriptions và GET đang active sẽ mất consumer. Nếu nhiều child panels cần **cùng một state machine**, hãy provide facade ở **feature shell cha** thay vì mỗi child, và giữ auth scope/invalidation độc lập với route lifetime.

## 20. Chuẩn bị fixture có thể đối chiếu bằng tay

```ts
// equipment-quote.fixtures.ts
export const quoteA: EquipmentQuote = {
  tenantId: 'T-10',
  equipmentId: 'E-14',
  dailyPriceVnd: 60000,
  availability: 'available',
};

export const quoteUnavailable: EquipmentQuote = {
  tenantId: 'T-10',
  equipmentId: 'E-31',
  dailyPriceVnd: 45000,
  availability: 'unavailable',
};

export const quoteB: EquipmentQuote = {
  tenantId: 'T-20',
  equipmentId: 'E-42',
  dailyPriceVnd: 85000,
  availability: 'available',
};

export function loadingA(): QuoteFeatureState {
  return {
    epoch: 7,
    context: sessionA.context,
    phase: {
      kind: 'loading',
      equipmentId: 'E-14',
      requestId: 'load-1',
    },
  };
}

export function successA(): QuoteFeatureState {
  return {
    epoch: 7,
    context: sessionA.context,
    phase: {
      kind: 'success',
      equipmentId: 'E-14',
      requestId: 'load-1',
      quote: quoteA,
    },
  };
}
```

Mỗi fixture có đầy đủ `tenantId/equipmentId` để test **mismatch** mà không phải giả định từ tên biến. Giá 60.000, 45.000 và 85.000 VND/ngày là **ba giá riêng cho ba thiết bị**, không có phép cộng nào cần thực hiện trong workflow xem quote.

### Định nghĩa “đã hoàn tất lab”

Một implementation chỉ được xem là đạt khi có:

- Reducer chặn stale outcome và cancel sai request.
- Facade xử lý retry, latest-wins GET, stop, scope reset, teardown.
- HTTP parser từ chối response không khớp scope.
- DOM phân biệt `success/unavailable`, `error` và `cancelled`.
- Tests xác nhận **GET count, cancellation, HTTP status, scope epoch và request ID**, không chỉ text hiển thị.

## 21. Unit test reducer: happy path qua ba bước

```ts
// equipment-quote.machine.spec.ts
describe('quote state machine', () => {
  it('idle → loading → success với đúng request', () => {
    let state = initialQuoteState;

    state = reduceQuoteFeature(state, {
      type: 'scopeChanged',
      session: sessionA,
    });
    expect(state.epoch).toBe(7);
    expect(state.phase).toEqual({ kind: 'idle' });
    expect(state.context).toEqual(sessionA.context);

    state = reduceQuoteFeature(state, {
      type: 'loadRequested',
      epoch: 7,
      equipmentId: ' E-14 ',
      requestId: 'load-1',
    });
    expect(state.phase).toEqual({
      kind: 'loading',
      equipmentId: 'E-14',
      requestId: 'load-1',
    });

    state = reduceQuoteFeature(state, {
      type: 'loadSucceeded',
      epoch: 7,
      requestId: 'load-1',
      quote: quoteA,
    });
    expect(state.phase).toEqual({
      kind: 'success',
      equipmentId: 'E-14',
      requestId: 'load-1',
      quote: quoteA,
    });
  });

  it('HTTP success với unavailable vẫn là success', () => {
    const pending: QuoteFeatureState = {
      epoch: 7,
      context: sessionA.context,
      phase: {
        kind: 'loading',
        equipmentId: 'E-31',
        requestId: 'load-2',
      },
    };

    const finalState = reduceQuoteFeature(pending, {
      type: 'loadSucceeded',
      epoch: 7,
      requestId: 'load-2',
      quote: quoteUnavailable,
    });
    expect(finalState.phase.kind).toBe('success');
    if (finalState.phase.kind === 'success') {
      expect(finalState.phase.quote.availability)
        .toBe('unavailable');
    }
  });
});
```

**Một test theo chuỗi** kiểm tra rằng reducer không chấp nhận `loadSucceeded` từ `idle` nhưng chấp nhận nó sau khi request tương ứng đã vào `loading`.

## 22. Unit test reducer: lỗi và retry là hai lượt tải

```ts
describe('error transition', () => {
  it('loading → error, loadRequested mới → loading', () => {
    const failed = reduceQuoteFeature(loadingA(), {
      type: 'loadFailed',
      epoch: 7,
      requestId: 'load-1',
      code: 'NETWORK_OR_SERVER',
    });
    expect(failed.phase).toEqual({
      kind: 'error',
      equipmentId: 'E-14',
      requestId: 'load-1',
      code: 'NETWORK_OR_SERVER',
    });

    const retrying = reduceQuoteFeature(failed, {
      type: 'loadRequested',
      epoch: 7,
      requestId: 'load-2',
      equipmentId: 'E-14',
    });
    expect(retrying.phase).toEqual({
      kind: 'loading',
      equipmentId: 'E-14',
      requestId: 'load-2',
    });

    const recovered = reduceQuoteFeature(retrying, {
      type: 'loadSucceeded',
      epoch: 7,
      requestId: 'load-2',
      quote: quoteA,
    });
    expect(recovered.phase.kind).toBe('success');
  });

  it('không trả error cho request đã bị thay thế', () => {
    const second = reduceQuoteFeature(loadingA(), {
      type: 'loadRequested',
      epoch: 7,
      requestId: 'load-2',
      equipmentId: 'E-31',
    });

    const staleFailure = reduceQuoteFeature(second, {
      type: 'loadFailed',
      epoch: 7,
      requestId: 'load-1',
      code: 'NETWORK_OR_SERVER',
    });
    expect(staleFailure).toBe(second);
    expect(staleFailure.phase).toEqual({
      kind: 'loading',
      equipmentId: 'E-31',
      requestId: 'load-2',
    });
  });
});
```

**Retry của GET** dùng `requestId` mới vì nó là **lượt tải mới**. Điều này khác với POST tạo đơn thuê cần backend idempotency key cố định cho một ý định giao dịch. Không trộn hai loại định danh.

## 23. Unit test reducer: Cancel và late response

```ts
describe('cancel transition', () => {
  it('loading → cancelled theo yêu cầu user', () => {
    const cancelled = reduceQuoteFeature(loadingA(), {
      type: 'cancelRequested',
      epoch: 7,
      requestId: 'load-1',
    });

    expect(cancelled.phase).toEqual({
      kind: 'cancelled',
      equipmentId: 'E-14',
      requestId: 'load-1',
      reason: 'user',
    });
  });

  it('late success sau Cancel không được commit', () => {
    const cancelled = reduceQuoteFeature(loadingA(), {
      type: 'cancelRequested',
      epoch: 7,
      requestId: 'load-1',
    });
    const staleSuccess = reduceQuoteFeature(cancelled, {
      type: 'loadSucceeded',
      epoch: 7,
      requestId: 'load-1',
      quote: quoteA,
    });
    expect(staleSuccess).toBe(cancelled);
  });

  it('late error sau Cancel cũng không được ghi đè', () => {
    const cancelled = reduceQuoteFeature(loadingA(), {
      type: 'cancelRequested',
      epoch: 7,
      requestId: 'load-1',
    });
    const staleError = reduceQuoteFeature(cancelled, {
      type: 'loadFailed',
      epoch: 7,
      requestId: 'load-1',
      code: 'NOT_FOUND',
    });
    expect(staleError).toBe(cancelled);
  });

  it('Cancel tại idle hoặc success không thay đổi state', () => {
    const idle: QuoteFeatureState = {
      epoch: 7,
      context: sessionA.context,
      phase: { kind: 'idle' },
    };
    const cancelEvent: QuoteEvent = {
      type: 'cancelRequested',
      epoch: 7,
      requestId: 'load-1',
    };
    expect(reduceQuoteFeature(idle, cancelEvent)).toBe(idle);
    const succeeded = successA();
    expect(reduceQuoteFeature(succeeded, cancelEvent))
      .toBe(succeeded);
  });
});
```

**Lưu ý:** `successA()` tạo một object mới mỗi lần gọi. Muốn kiểm tra reducer trả về **đúng reference cũ** khi action bị bỏ qua, hãy giữ `const succeeded = successA()` và so với biến ấy, không gọi fixture factory lần thứ hai.

## 24. Unit test reducer: đổi user/tenant phải reset dữ liệu

```ts
describe('scope transitions', () => {
  it('success A → session B: idle và không chứa quote A', () => {
    const changed = reduceQuoteFeature(successA(), {
      type: 'scopeChanged',
      session: sessionB,
    });
    expect(changed.epoch).toBe(8);
    expect(changed.context).toEqual(sessionB.context);
    expect(changed.phase).toEqual({ kind: 'idle' });
  });

  it('request A không được commit sau khi scope đã sang B', () => {
    const changed = reduceQuoteFeature(loadingA(), {
      type: 'scopeChanged',
      session: sessionB,
    });
    const stale = reduceQuoteFeature(changed, {
      type: 'loadSucceeded',
      epoch: 7,
      requestId: 'load-1',
      quote: quoteA,
    });
    expect(stale).toBe(changed);
  });

  it('epoch cũ/trùng không được reset scope mới', () => {
    const current: QuoteFeatureState = {
      epoch: 8,
      context: sessionB.context,
      phase: { kind: 'idle' },
    };
    for (const epoch of [7, 8, -1, Number.NaN]) {
      const ignored = reduceQuoteFeature(current, {
        type: 'scopeChanged',
        session: { epoch, context: sessionA.context },
      });
      expect(ignored).toBe(current);
    }
  });

  it('A → B → A vẫn tạo phiên mới khác epoch', () => {
    const b = reduceQuoteFeature(successA(), {
      type: 'scopeChanged',
      session: sessionB,
    });
    const newA = reduceQuoteFeature(b, {
      type: 'scopeChanged',
      session: { epoch: 9, context: sessionA.context },
    });
    expect(newA.phase.kind).toBe('idle');
    expect(newA.epoch).toBe(9);

    const oldResponse = reduceQuoteFeature(newA, {
      type: 'loadSucceeded',
      epoch: 7,
      requestId: 'load-1',
      quote: quoteA,
    });
    expect(oldResponse).toBe(newA);
  });
});
```

Ở ví dụ test `A → B → A`, nguồn auth giả cấp `epoch9` khi quay lại A. **Tenant giống cũ không có nghĩa response cũ còn hợp lệ**. Nếu thật sự có logout xen giữa, epoch phải tăng thêm một lần nữa cho logout.

## 25. Test các event không hợp lệ và response sai scope

```ts
describe('invalid events', () => {
  it('không load khi chưa xác minh scope', () => {
    const after = reduceQuoteFeature(initialQuoteState, {
      type: 'loadRequested',
      epoch: 0,
      equipmentId: 'E-14',
      requestId: 'load-1',
    });
    expect(after).toBe(initialQuoteState);
  });

  it('không load equipment ID rỗng hoặc request ID rỗng', () => {
    const idle: QuoteFeatureState = {
      epoch: 7,
      context: sessionA.context,
      phase: { kind: 'idle' },
    };
    expect(reduceQuoteFeature(idle, {
      type: 'loadRequested',
      epoch: 7,
      equipmentId: '  ',
      requestId: 'load-1',
    })).toBe(idle);

    expect(reduceQuoteFeature(idle, {
      type: 'loadRequested',
      epoch: 7,
      equipmentId: 'E-14',
      requestId: '',
    })).toBe(idle);
  });

  it('reject success thiếu quyền trùng tenant và mã thiết bị', () => {
    const wrongTenant = reduceQuoteFeature(loadingA(), {
      type: 'loadSucceeded',
      epoch: 7,
      requestId: 'load-1',
      quote: { ...quoteA, tenantId: 'T-20' },
    });
    expect(wrongTenant.phase.kind).toBe('error');
    if (wrongTenant.phase.kind === 'error') {
      expect(wrongTenant.phase.code).toBe('INVALID_RESPONSE');
    }

    const wrongEquipment = reduceQuoteFeature(loadingA(), {
      type: 'loadSucceeded',
      epoch: 7,
      requestId: 'load-1',
      quote: { ...quoteA, equipmentId: 'E-99' },
    });
    expect(wrongEquipment.phase.kind).toBe('error');
  });
});
```

**Tầng nào chịu trách nhiệm?** Reducer từ chối outcome dù caller cố dispatch trực tiếp. API parser từ chối JSON sai trước khi phát `loadSucceeded`. Backend phải kiểm tra quyền và trả đúng dữ liệu theo user/session thật. Cả ba tầng có mục tiêu khác nhau.

## 26. Test view model: nút hiển thị đúng theo phase

```ts
describe('selectQuoteVm', () => {
  it('idle đã login chỉ cho Load khi draft hợp lệ', () => {
    const idle: QuoteFeatureState = {
      epoch: 7,
      context: sessionA.context,
      phase: { kind: 'idle' },
    };
    expect(selectQuoteVm(idle, '').canLoad).toBeFalse();
    expect(selectQuoteVm(idle, ' E-14 ').canLoad).toBeTrue();
    expect(selectQuoteVm(idle, ' E-14 ').canCancel).toBeFalse();
  });

  it('loading cho Cancel, không có quote giả', () => {
    const vm = selectQuoteVm(loadingA(), 'E-31');
    expect(vm.phase).toBe('loading');
    expect(vm.canCancel).toBeTrue();
    expect(vm.busy).toBeTrue();
    expect(vm.quote).toBeNull();
    expect(vm.appliedEquipmentId).toBe('E-14');
    expect(vm.draftEquipmentId).toBe('E-31');
  });

  it('error cho Retry và message, cancelled không hiện error', () => {
    const failed = reduceQuoteFeature(loadingA(), {
      type: 'loadFailed',
      epoch: 7,
      requestId: 'load-1',
      code: 'NOT_FOUND',
    });
    const errorVm = selectQuoteVm(failed, 'E-14');
    expect(errorVm.canRetry).toBeTrue();
    expect(errorVm.errorMessage).toContain('Không tìm thấy');

    const cancelled = reduceQuoteFeature(loadingA(), {
      type: 'cancelRequested',
      epoch: 7,
      requestId: 'load-1',
    });
    const cancelVm = selectQuoteVm(cancelled, 'E-14');
    expect(cancelVm.canRetry).toBeFalse();
    expect(cancelVm.errorMessage).toBeNull();
    expect(cancelVm.cancelledMessage).toContain('Đã dừng');
  });

  it('logout không còn nút Load/Retry hoặc quote', () => {
    const signedOut = reduceQuoteFeature(successA(), {
      type: 'scopeChanged',
      session: { epoch: 8, context: null },
    });
    const vm = selectQuoteVm(signedOut, 'E-14');
    expect(vm.scopeEpoch).toBeNull();
    expect(vm.canLoad).toBeFalse();
    expect(vm.canRetry).toBeFalse();
    expect(vm.quote).toBeNull();
  });
});
```

Đây là **pure projector test** cho VM. Nó không có HTTP, Angular fixture hay change detection. Nếu state machine đúng nhưng DOM vẫn hiển thị quote sau logout, cần test component wiring riêng, không sửa projector test cho giống lỗi template.

## 27. Kiểm thử RxJS `switchMap` bằng virtual time

Trước khi test HttpClient, nên chứng minh chính sách `latest wins` trên một Observable thuần. Khi command B đến, `switchMap` unsubscribe inner A.

```ts
// quote-command-timing.spec.ts
import { EMPTY, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

function makeScheduler(): TestScheduler {
  return new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
}

describe('latest-wins GET policy', () => {
  it('request B hủy subscription A trước khi A phát', () => {
    const scheduler = makeScheduler();

    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions,
    }) => {
      const commands$ = hot('-a--b------|', {
        a: 'A',
        b: 'B',
      });
      const slowA$ = cold('-----x|', { x: 'old A' });
      const fastB$ = cold('--y|', { y: 'new B' });

      const result$ = commands$.pipe(
        switchMap(command =>
          command === 'A' ? slowA$ : fastB$
        ),
      );

      expectObservable(result$).toBe('------y----|', {
        y: 'new B',
      });
      expectSubscriptions(slowA$.subscriptions).toBe('-^--!');
      expectSubscriptions(fastB$.subscriptions).toBe('----^--!');
    });
  });

  it('stop command không phát kết quả cũ', () => {
    const scheduler = makeScheduler();

    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions,
    }) => {
      const commands$ = hot('-a--c------|', {
        a: 'load',
        c: 'stop',
      });
      const request$ = cold('-----x|', {
        x: 'late response',
      });

      const result$ = commands$.pipe(
        switchMap(command =>
          command === 'stop' ? EMPTY : request$
        ),
      );

      expectObservable(result$).toBe('-----------|');
      expectSubscriptions(request$.subscriptions)
        .toBe('-^--!');
    });
  });
});
```

Giải nghĩa test đầu:

- Command A tại frame 1; nếu không bị hủy, A sẽ phát ở frame 6.
- Command B tại frame 4; `switchMap` ngắt A ở frame 4.
- B phát ở frame 6; chỉ `'new B'` xuất hiện.
- Outer command hoàn tất ở frame 11, sau khi inner B đã hoàn tất.

Test thứ hai có `stop` ở frame 4, trước response A ở frame 6; pipeline không phát `next` nào, chỉ complete khi command source complete ở frame 11.

**Phạm vi chứng minh:** Đây là hành vi RxJS `switchMap` với nguồn cold giả. Nó không chứng minh `HttpClient` hủy một `XMLHttpRequest`/`fetch` cụ thể; test đó thuộc `HttpTestingController`. `TestScheduler.run` cũng không tự điều khiển Angular Signal effects.

## 28. Kiểm thử HTTP adapter: URL, parse và response sai

```ts
// equipment-quote.api.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('EquipmentQuoteApi', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        EquipmentQuoteApi,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('GET đúng path, nhận quote hợp lệ của T-10', () => {
    const api = TestBed.inject(EquipmentQuoteApi);
    const http = TestBed.inject(HttpTestingController);
    const received: EquipmentQuote[] = [];

    const sub = api.getQuote(sessionA.context!, 'E-14')
      .subscribe(quote => received.push(quote));

    const request = http.expectOne(
      '/api/tenants/T-10/equipment/E-14/quote'
    );
    expect(request.request.method).toBe('GET');
    request.flush(quoteA);

    expect(received).toEqual([quoteA]);
    sub.unsubscribe();
    http.verify();
  });

  it('response chứa tenant khác bị loại bởi parser', () => {
    const api = TestBed.inject(EquipmentQuoteApi);
    const http = TestBed.inject(HttpTestingController);
    let caught: unknown;

    api.getQuote(sessionA.context!, 'E-14').subscribe({
      error: error => { caught = error; },
    });

    http.expectOne(
      '/api/tenants/T-10/equipment/E-14/quote'
    ).flush({ ...quoteA, tenantId: 'T-20' });

    expect(caught instanceof QuoteContractError).toBeTrue();
    http.verify();
  });

  it('response có giá âm, sai ID hoặc sai availability bị loại', () => {
    const invalid = [
      { ...quoteA, dailyPriceVnd: -1 },
      { ...quoteA, equipmentId: 'E-99' },
      { ...quoteA, availability: 'unknown' },
    ];

    for (const payload of invalid) {
      const api = TestBed.inject(EquipmentQuoteApi);
      const http = TestBed.inject(HttpTestingController);
      let caught: unknown;
      api.getQuote(sessionA.context!, 'E-14').subscribe({
        error: err => { caught = err; },
      });
      http.expectOne(
        '/api/tenants/T-10/equipment/E-14/quote'
      ).flush(payload);
      expect(caught instanceof QuoteContractError).toBeTrue();
      http.verify();
    }
  });
});
```

`sessionA.context!` ở đây là non-null assertion cho **fixture đã được khai báo có context**; runtime product phải đi qua facade/auth guard, không bỏ kiểm tra scope chỉ vì TypeScript cho phép `!`.

### Xác nhận 404 không phải parser error

```ts
it('HTTP 404 được phân loại NOT_FOUND', () => {
  const http = TestBed.inject(HttpTestingController);
  const api = TestBed.inject(EquipmentQuoteApi);
  let code: LoadErrorCode | undefined;

  api.getQuote(sessionA.context!, 'E-99').subscribe({
    error: error => { code = toLoadErrorCode(error); },
  });
  http.expectOne('/api/tenants/T-10/equipment/E-99/quote')
    .flush({ message: 'Not found' }, {
      status: 404,
      statusText: 'Not Found',
    });

  expect(code).toBe('NOT_FOUND');
  http.verify();
});
```

Đây là mảnh test bổ sung nằm trong `describe('EquipmentQuoteApi')` ở trên. Một response 200 có JSON sai shape phải thành `INVALID_RESPONSE`; 404 thành `NOT_FOUND`; 503/transport errors thành `NETWORK_OR_SERVER` theo chính sách đã chọn.

## 29. Thiết lập `TestBed` để test facade thật

Không mock `EquipmentQuoteFacade` trong bộ test này. Dùng **facade thật, API thật, HttpClient testing** và nguồn auth giả để kiểm tra toàn chuỗi state → command → GET → outcome:

```ts
// equipment-quote.facade.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { BehaviorSubject } from 'rxjs';

describe('EquipmentQuoteFacade integration', () => {
  let auth$: BehaviorSubject<VerifiedSession>;
  let facade: EquipmentQuoteFacade;
  let http: HttpTestingController;

  beforeEach(() => {
    auth$ = new BehaviorSubject<VerifiedSession>(
      signedOutSession
    );

    TestBed.configureTestingModule({
      providers: [
        EquipmentQuoteFacade,
        EquipmentQuoteApi,
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: VERIFIED_SESSION$,
          useValue: auth$.asObservable(),
        },
      ],
    });

    facade = TestBed.inject(EquipmentQuoteFacade);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    // Những test cancel phải assert pending.cancelled === true.
    http.verify({ ignoreCancelled: true });
    auth$.complete();
  });

  // Đặt các it(...) ở mục 30–36 vào trong describe này.
});
```

**Vì sao không dùng `fakeAsync` cho mọi test?** Một `Subject` command phát đồng bộ, `switchMap` subscribe HTTP ngay, và `HttpTestingController.flush` điều khiển response. Không có timer cần đợi; dùng `setTimeout` thật chỉ làm test chậm và flaky. Khi thêm `debounceTime(300)` về sau, viết test timing riêng bằng virtual time.

## 30. Integration test: Load tạo đúng một GET và cập nhật success

```ts
it('Load E-14: idle → loading → success', () => {
  // Khi chưa có verified scope, không có quyền gửi request.
  facade.setDraftEquipmentId('E-14');
  facade.load();
  http.expectNone(req => req.url.includes('/quote'));
  expect(facade.vm().phase).toBe('idle');
  expect(facade.vm().canLoad).toBeFalse();

  auth$.next(sessionA);
  expect(facade.state().epoch).toBe(7);
  expect(facade.vm().phase).toBe('idle');
  // Scope mới làm sạch draft, nên nhập lại theo scope mới.
  facade.setDraftEquipmentId(' E-14 ');
  facade.load();

  expect(facade.vm().phase).toBe('loading');
  expect(facade.vm().busy).toBeTrue();
  expect(facade.vm().appliedEquipmentId).toBe('E-14');
  expect(facade.state().phase.kind).toBe('loading');

  const request = http.expectOne(
    '/api/tenants/T-10/equipment/E-14/quote'
  );
  expect(request.request.method).toBe('GET');
  request.flush(quoteA);

  const vm = facade.vm();
  expect(vm.phase).toBe('success');
  expect(vm.busy).toBeFalse();
  expect(vm.canCancel).toBeFalse();
  expect(vm.quote).toEqual(quoteA);
  expect(vm.quote?.dailyPriceVnd).toBe(60000);
});
```

`load()` được gọi trước auth nhưng không tạo GET. Sau khi auth phát session A, action đúng scope mở một GET với đúng thiết bị; chỉ **response hợp lệ** mới làm VM thành `success`.

### Kiểm tra server trả unavailable

```ts
it('GET success với unavailable không chuyển thành error', () => {
  auth$.next(sessionA);
  facade.setDraftEquipmentId('E-31');
  facade.load();

  http.expectOne('/api/tenants/T-10/equipment/E-31/quote')
    .flush(quoteUnavailable);

  expect(facade.vm().phase).toBe('success');
  expect(facade.vm().quote?.availability).toBe('unavailable');
  expect(facade.vm().errorMessage).toBeNull();
});
```

Lab dùng **giá/ngày** do server trả. Không nhân giá này với số ngày để kết luận “đã thuê”, vì feature chỉ tải thông tin thiết bị chứ không tạo giao dịch.

## 31. Integration test: Cancel phải hủy GET và giữ `cancelled`

```ts
it('bấm Cancel lúc pending: request cancelled, không báo error', () => {
  auth$.next(sessionA);
  facade.setDraftEquipmentId('E-14');
  facade.load();

  const pending = http.expectOne(
    '/api/tenants/T-10/equipment/E-14/quote'
  );
  expect(pending.cancelled).toBeFalse();
  expect(facade.vm().phase).toBe('loading');

  facade.cancel();

  expect(pending.cancelled).toBeTrue();
  expect(facade.vm().phase).toBe('cancelled');
  expect(facade.vm().errorMessage).toBeNull();
  expect(facade.vm().canRetry).toBeFalse();
  expect(facade.vm().cancelledMessage).toContain('Đã dừng');

  // Cancel thêm lần nữa không phải một transition mới.
  const stateAfterCancel = facade.state();
  facade.cancel();
  expect(facade.state()).toBe(stateAfterCancel);

  // Người dùng có thể chủ động tải lại cùng mã.
  facade.load();
  expect(facade.vm().phase).toBe('loading');
  http.expectOne('/api/tenants/T-10/equipment/E-14/quote')
    .flush(quoteA);
  expect(facade.vm().phase).toBe('success');
});
```

`pending.cancelled === true` là bằng chứng **HttpClient đã bị unsubscribe**. Không gọi `pending.flush(quoteA)` sau khi đã hủy để giả lập late result; reducer test ở mục 23 đã kiểm tra đường nhận outcome cũ.

### Những assertion dễ thiếu

Nếu test chỉ kiểm tra nút “Hủy” đã biến mất, một implementation sai vẫn có thể để GET chạy và commit success. Test cần xác minh đồng thời:

1. Request bị unsubscribe tại HttpClient.
2. State chuyển sang `cancelled` ngay trong lệnh `cancel()`.
3. `errorMessage` không xuất hiện vì đây không phải HTTP failure.
4. Một lần Load mới sau Cancel có thể hoàn tất bình thường.

## 32. Integration test: tải E-31 phải thay GET E-14

```ts
it('chọn mã mới: hủy GET cũ và chỉ nhận kết quả request mới', () => {
  auth$.next(sessionA);

  facade.setDraftEquipmentId('E-14');
  facade.load();
  const first = http.expectOne(
    '/api/tenants/T-10/equipment/E-14/quote'
  );
  expect(first.cancelled).toBeFalse();
  expect(facade.state().phase.kind).toBe('loading');

  facade.setDraftEquipmentId('E-31');
  facade.load();
  expect(first.cancelled).toBeTrue();

  const current = facade.state().phase;
  expect(current.kind).toBe('loading');
  if (current.kind === 'loading') {
    expect(current.equipmentId).toBe('E-31');
    expect(current.requestId).toBe('load-2');
  }

  const second = http.expectOne(
    '/api/tenants/T-10/equipment/E-31/quote'
  );
  second.flush(quoteUnavailable);

  expect(facade.vm().phase).toBe('success');
  expect(facade.vm().quote).toEqual(quoteUnavailable);
  expect(facade.vm().appliedEquipmentId).toBe('E-31');
});
```

Tại đây **không xuất hiện `cancelled` trên VM** cho E-14: Cancel do user bấm và “hủy request cũ vì đã có request mới” là hai chuyển trạng thái khác nhau. Ngay sau `facade.load()` thứ hai, VM là `loading` E-31.

### Double-click cùng ID thì sao?

Policy lab là **mỗi Load hợp lệ tạo một GET mới**, kể cả cùng E-14. `switchMap` hủy GET trước, mở GET sau. Đây là quy tắc “refresh latest wins”, không phải một lỗi duplicate POST. Nếu UX muốn chặn double-click ngay khi đang loading cùng ID, thêm guard trong `startLoad` và kiểm thử số GET chỉ một; nếu muốn debounce nhập liệu, đặt một Observable debounce **trước lệnh GET**, không dựa vào Signals stabilization như một timer 300 ms.

## 33. Integration test: HTTP 503 → error → retry → success

```ts
it('HTTP 503 không làm chết command stream; retry có requestId mới', () => {
  auth$.next(sessionA);
  facade.setDraftEquipmentId('E-14');
  facade.load();

  const first = http.expectOne(
    '/api/tenants/T-10/equipment/E-14/quote'
  );
  first.flush(
    { message: 'Service unavailable' },
    { status: 503, statusText: 'Service Unavailable' },
  );

  const errorState = facade.state();
  expect(errorState.phase.kind).toBe('error');
  if (errorState.phase.kind === 'error') {
    expect(errorState.phase.requestId).toBe('load-1');
    expect(errorState.phase.code).toBe('NETWORK_OR_SERVER');
  }
  expect(facade.vm().canRetry).toBeTrue();
  expect(facade.vm().busy).toBeFalse();

  // Đổi draft không được làm Retry âm thầm tải thiết bị khác.
  facade.setDraftEquipmentId('E-31');
  facade.retry();

  const second = http.expectOne(
    '/api/tenants/T-10/equipment/E-14/quote'
  );
  expect(facade.state().phase.kind).toBe('loading');
  if (facade.state().phase.kind === 'loading') {
    expect(facade.state().phase.requestId).toBe('load-2');
  }

  second.flush(quoteA);
  expect(facade.vm().phase).toBe('success');
  expect(facade.vm().quote).toEqual(quoteA);
  expect(facade.vm().appliedEquipmentId).toBe('E-14');
  expect(facade.vm().draftEquipmentId).toBe('E-31');
});
```

**Retry dùng thiết bị của request lỗi**, không dùng draft người dùng vừa gõ mà chưa nhấn Load. Muốn tải E-31, user nhấn **Tải báo giá**; muốn retry GET E-14 đã lỗi, user nhấn **Thử lại**. Hai intent khác nhau được model rõ ràng.

Với GET, retry tạo **`requestId` mới**. Không cần idempotency key cố định như POST tạo đơn thuê; nếu API GET có side effect trái hợp đồng, phải sửa API/architecture trước.

## 34. Integration test: 404, response sai cấu trúc và unavailable

```ts
it('404 hiển thị NOT_FOUND, không thành cancelled', () => {
  auth$.next(sessionA);
  facade.setDraftEquipmentId('E-99');
  facade.load();

  http.expectOne('/api/tenants/T-10/equipment/E-99/quote')
    .flush({ message: 'Not found' }, {
      status: 404,
      statusText: 'Not Found',
    });

  expect(facade.vm().phase).toBe('error');
  expect(facade.vm().errorMessage).toContain('Không tìm thấy');
  expect(facade.vm().cancelledMessage).toBeNull();
});

it('JSON 200 trả tenant sai thành INVALID_RESPONSE', () => {
  auth$.next(sessionA);
  facade.setDraftEquipmentId('E-14');
  facade.load();

  http.expectOne('/api/tenants/T-10/equipment/E-14/quote')
    .flush({ ...quoteA, tenantId: 'T-20' });

  const phase = facade.state().phase;
  expect(phase.kind).toBe('error');
  if (phase.kind === 'error') {
    expect(phase.code).toBe('INVALID_RESPONSE');
  }
  expect(facade.vm().quote).toBeNull();
});
```

Trong ca 404, frontend không tự phán đoán user không có quyền; backend có thể cố ý trả cùng một status cho “không tồn tại” và “không có quyền xem”. Với ca response 200 sai tenant, parser chặn trước khi outcome success được tạo. Không cần tin dữ liệu chỉ vì HTTP status là 200.

## 35. Integration test: đổi tenant khi GET A pending

```ts
it('auth chuyển T-10 → T-20: hủy GET A và reset VM', () => {
  auth$.next(sessionA);
  facade.setDraftEquipmentId('E-14');
  facade.load();

  const pendingA = http.expectOne(
    '/api/tenants/T-10/equipment/E-14/quote'
  );
  expect(facade.vm().phase).toBe('loading');

  auth$.next(sessionB);
  expect(pendingA.cancelled).toBeTrue();
  expect(facade.state().epoch).toBe(8);
  expect(facade.vm().phase).toBe('idle');
  expect(facade.vm().draftEquipmentId).toBe('');
  expect(facade.vm().quote).toBeNull();
  expect(facade.vm().canCancel).toBeFalse();

  facade.setDraftEquipmentId('E-42');
  facade.load();
  const requestB = http.expectOne(
    '/api/tenants/T-20/equipment/E-42/quote'
  );
  expect(facade.vm().phase).toBe('loading');

  requestB.flush(quoteB);
  expect(facade.vm().phase).toBe('success');
  expect(facade.vm().quote?.tenantId).toBe('T-20');
  expect(facade.vm().quote?.equipmentId).toBe('E-42');
  expect(facade.vm().quote?.dailyPriceVnd).toBe(85000);
});
```

**Điều test không chứng minh:** Backend đã rollback GET của A, hoặc server chắc chắn không xử lý nó. Test chỉ xác minh **client unsubscribe** và state hiện hành thuộc B. Với SDK không hủy được callback, cần unit test reducer stale outcome (mục 24) và guard tại tầng commit tương ứng.

## 36. Integration test: logout và A → B → A

```ts
it('logout xóa kết quả success và chặn tải khi signed-out', () => {
  auth$.next(sessionA);
  facade.setDraftEquipmentId('E-14');
  facade.load();
  http.expectOne('/api/tenants/T-10/equipment/E-14/quote')
    .flush(quoteA);
  expect(facade.vm().phase).toBe('success');

  auth$.next({ epoch: 8, context: null });
  expect(facade.vm().phase).toBe('idle');
  expect(facade.vm().quote).toBeNull();
  expect(facade.vm().scopeEpoch).toBeNull();
  expect(facade.vm().draftEquipmentId).toBe('');

  facade.setDraftEquipmentId('E-14');
  facade.load();
  http.expectNone(req => req.url.includes('/quote'));
  expect(facade.vm().phase).toBe('idle');
});

it('quay về A ở epoch mới không replay quote A phiên cũ', () => {
  auth$.next(sessionA); // epoch 7
  facade.setDraftEquipmentId('E-14');
  facade.load();
  http.expectOne('/api/tenants/T-10/equipment/E-14/quote')
    .flush(quoteA);
  expect(facade.vm().phase).toBe('success');

  auth$.next(sessionB); // epoch 8
  facade.setDraftEquipmentId('E-42');
  facade.load();
  http.expectOne('/api/tenants/T-20/equipment/E-42/quote')
    .flush(quoteB);

  auth$.next({ epoch: 9, context: sessionA.context });
  expect(facade.vm().phase).toBe('idle');
  expect(facade.vm().quote).toBeNull();

  facade.setDraftEquipmentId('E-14');
  facade.load();
  const fresh = http.expectOne(
    '/api/tenants/T-10/equipment/E-14/quote'
  );
  fresh.flush({ ...quoteA, availability: 'unavailable' });
  expect(facade.vm().quote?.availability).toBe('unavailable');
  expect(facade.state().epoch).toBe(9);
});
```

Lần A thứ hai trong test **không dùng quote A của epoch 7**; response mới cho biết thiết bị đã không còn sẵn sàng. Một `shareReplay` cache không phân vùng theo scope hoặc một Store chưa reset có thể hiển thị quote cũ dù test HTTP từng request riêng đều xanh.

## 37. Test command stream vẫn hoạt động sau nhiều lượt Cancel/lỗi

Một lỗi phổ biến là đặt `catchError` sai vị trí khiến **cả Observable command** complete sau một HTTP 503; mọi click về sau không được xử lý.

```ts
it('cancel → load → HTTP error → retry → success vẫn cùng facade', () => {
  auth$.next(sessionA);
  facade.setDraftEquipmentId('E-14');
  facade.load();
  const first = http.expectOne(
    '/api/tenants/T-10/equipment/E-14/quote'
  );

  facade.cancel();
  expect(first.cancelled).toBeTrue();
  expect(facade.vm().phase).toBe('cancelled');

  facade.load();
  http.expectOne('/api/tenants/T-10/equipment/E-14/quote')
    .flush(
      { message: 'temporary outage' },
      { status: 503, statusText: 'Service Unavailable' },
    );
  expect(facade.vm().phase).toBe('error');

  facade.retry();
  http.expectOne('/api/tenants/T-10/equipment/E-14/quote')
    .flush(quoteA);
  expect(facade.vm().phase).toBe('success');
});
```

Đây là một **chuỗi kiểm thử tính sống** của command processor: Cancel không giết Subject, lỗi HTTP không giết stream, và retry vẫn mở GET với state mới. Nó khác với test một lần `loadSucceeded` đơn lẻ.

## 38. DOM integration test: `OnPush` phản ánh state thật

Một component test chỉ `spyOn(facade,'load')` có thể chứng minh button gọi method, nhưng chưa chứng minh HTML thay đổi sau GET. Dùng component, facade, HttpClient và auth fake thật:

```ts
// equipment-quote.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { BehaviorSubject } from 'rxjs';

describe('EquipmentQuoteComponent OnPush integration', () => {
  let auth$: BehaviorSubject<VerifiedSession>;

  beforeEach(async () => {
    auth$ = new BehaviorSubject<VerifiedSession>(
      signedOutSession
    );

    await TestBed.configureTestingModule({
      imports: [EquipmentQuoteComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: VERIFIED_SESSION$,
          useValue: auth$.asObservable(),
        },
      ],
    }).compileComponents();
  });

  afterEach(() => {
    auth$.complete();
  });

  it('click Load hiển thị loading, response hiển thị success',
     async () => {
    const fixture = TestBed.createComponent(EquipmentQuoteComponent);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const htmlText = () => root.textContent ?? '';
    expect(htmlText()).toContain('Chưa có lượt tải');

    auth$.next(sessionA);
    fixture.detectChanges();

    const input = root.querySelector<HTMLInputElement>('#equipment-id');
    expect(input).not.toBeNull();
    input!.value = 'E-14';
    input!.dispatchEvent(new Event('input', { bubbles: true }));
    fixture.detectChanges();

    const buttons = Array.from(root.querySelectorAll('button'));
    const loadButton = buttons.find(
      b => b.textContent?.includes('Tải báo giá')
    );
    expect(loadButton?.disabled).toBeFalse();
    loadButton!.click();
    fixture.detectChanges();

    expect(htmlText()).toContain('Đang tải E-14');
    expect(htmlText()).toContain('Hủy tải');
    const request = http.expectOne(
      '/api/tenants/T-10/equipment/E-14/quote'
    );
    request.flush(quoteA);

    await fixture.whenStable();
    fixture.detectChanges();
    expect(htmlText()).toContain('Thiết bị: E-14');
    expect(htmlText()).toContain('60000 VND');
    expect(htmlText()).toContain('đang sẵn sàng');
    expect(htmlText()).not.toContain('Đang tải E-14');

    fixture.destroy();
    http.verify();
  });
});
```

Trong TestBed, `fixture.detectChanges()` là một cách chủ động kiểm tra view `OnPush`. `fixture.whenStable()` cho phép Angular hoàn tất những việc còn pending được framework theo dõi; nó **không phải một timer tùy ý** và không chứng minh network thật đã hoàn tất nếu test chưa `flush` response.

## 39. DOM test: Cancel hiện thông báo riêng, không hiện HTTP error

```ts
it('click Cancel: GET client hủy và DOM chỉ hiện cancelled',
   async () => {
  const fixture = TestBed.createComponent(EquipmentQuoteComponent);
  const http = TestBed.inject(HttpTestingController);
  const facade = fixture.debugElement.injector.get(EquipmentQuoteFacade);

  fixture.detectChanges();
  auth$.next(sessionA);
  facade.setDraftEquipmentId('E-14');
  facade.load();
  fixture.detectChanges();

  const pending = http.expectOne(
    '/api/tenants/T-10/equipment/E-14/quote'
  );
  const root = fixture.nativeElement as HTMLElement;
  const cancelButton = Array.from(root.querySelectorAll('button'))
    .find(b => b.textContent?.includes('Hủy tải'));
  expect(cancelButton).toBeDefined();
  cancelButton!.click();
  await fixture.whenStable();
  fixture.detectChanges();

  expect(pending.cancelled).toBeTrue();
  expect(root.textContent).toContain('Đã dừng tải');
  expect(root.textContent).not.toContain('Không thể tải thông tin');
  expect(root.textContent).not.toContain('Thiết bị: E-14');
  expect(facade.vm().phase).toBe('cancelled');

  fixture.destroy();
  http.verify({ ignoreCancelled: true });
});
```

Đặt test này trong cùng `describe` với phần cấu hình `TestBed` ở mục 38. Nếu component chuyển `cancelled` thành `error` hoặc giữ lại quote cũ, test sẽ thất bại ngay ở DOM.

### Logout phải xóa quote khỏi DOM

```ts
it('logout sau success không giữ giá E-14 trên UI', async () => {
  const fixture = TestBed.createComponent(EquipmentQuoteComponent);
  const http = TestBed.inject(HttpTestingController);
  const facade = fixture.debugElement.injector.get(EquipmentQuoteFacade);

  fixture.detectChanges();
  auth$.next(sessionA);
  facade.setDraftEquipmentId('E-14');
  facade.load();
  http.expectOne('/api/tenants/T-10/equipment/E-14/quote')
    .flush(quoteA);
  await fixture.whenStable();
  fixture.detectChanges();

  const text = () =>
    (fixture.nativeElement as HTMLElement).textContent ?? '';
  expect(text()).toContain('60000 VND');

  auth$.next({ epoch: 8, context: null });
  await fixture.whenStable();
  fixture.detectChanges();
  expect(text()).toContain('Chưa có lượt tải');
  expect(text()).not.toContain('60000 VND');
  expect(facade.vm().quote).toBeNull();

  fixture.destroy();
  http.verify();
});
```

**Thấy DOM không có E-14** là một kiểm tra quyền hiển thị hữu ích, nhưng chưa đủ để chứng minh backend không gửi data A hoặc các caches khác đã được xóa. Feature thật cần bao phủ những nơi lưu dữ liệu ngoài facade nếu có.

## 40. Component destroy khi GET pending: ai sở hữu cancellation?

```ts
it('destroy component unsubscribe GET đang pending', () => {
  const fixture = TestBed.createComponent(EquipmentQuoteComponent);
  const http = TestBed.inject(HttpTestingController);
  const facade = fixture.debugElement.injector.get(EquipmentQuoteFacade);

  fixture.detectChanges();
  auth$.next(sessionA);
  facade.setDraftEquipmentId('E-14');
  facade.load();

  const pending = http.expectOne(
    '/api/tenants/T-10/equipment/E-14/quote'
  );
  expect(pending.cancelled).toBeFalse();
  fixture.destroy();
  expect(pending.cancelled).toBeTrue();
  http.verify({ ignoreCancelled: true });
});
```

**Điều kiện để test này đúng:** facade được provide tại component như mục 19, không có nơi khác subscribe vào cùng GET; `takeUntilDestroyed` gắn subscription với `DestroyRef` đúng owner. Nếu chuyển facade sang root service, destroy component con không nhất thiết hủy facade hoặc request. **Vị trí DI provider là một phần của hợp đồng**, không phải chi tiết triển khai tùy ý.

## 41. Quan sát các phase theo đúng thứ tự

Snapshot cuối `success` chưa chứng minh UI từng vào `loading`. Ta có thể theo dõi Signal tại các thời điểm có chủ đích trong một integration test:

```ts
it('trace idle → loading → error → loading → success', () => {
  auth$.next(sessionA);
  const phases: QuotePhase['kind'][] = [
    facade.vm().phase,
  ];
  facade.setDraftEquipmentId('E-14');
  facade.load();
  phases.push(facade.vm().phase);

  http.expectOne('/api/tenants/T-10/equipment/E-14/quote')
    .flush({ message: 'Temporary outage' }, {
      status: 503,
      statusText: 'Service Unavailable',
    });
  phases.push(facade.vm().phase);

  facade.retry();
  phases.push(facade.vm().phase);
  http.expectOne('/api/tenants/T-10/equipment/E-14/quote')
    .flush(quoteA);
  phases.push(facade.vm().phase);

  expect(phases).toEqual([
    'idle',
    'loading',
    'error',
    'loading',
    'success',
  ]);
});
```

Ở đây ta **chủ động chụp state sau từng action**, thay vì giả vờ Signal là event log được replay. Nếu dùng NgRx Actions/Reducers, test có thể ghi chuỗi actions hoặc select phase emissions; vẫn nên phân biệt giữa **event trace** và **current state**.

## 42. Thay đổi chính sách concurrency: trước hết sửa hợp đồng

Lab chọn latest-wins cho GET quote. Nhưng nhiều feature khác cần policy khác:

| Nhu cầu | Operator hay gặp | Ý nghĩa |
|---|---|---|
| Tìm kiếm khi user đổi query | `switchMap` | Bỏ kết quả GET cũ khi query mới |
| Chặn submit lặp khi đang tạo đơn | `exhaustMap` hoặc gate riêng | Không mở thao tác ghi trùng vì double-click |
| Đồng bộ các lệnh phải giữ thứ tự | `concatMap` | Xử lý lần lượt theo thứ tự đến |
| Nhiều công việc độc lập, có giới hạn concurrency | `mergeMap` có concurrency policy | Cho phép nhiều công việc tồn tại song song |

**Không đổi `switchMap` thành `exhaustMap` chỉ để test “hết hai request”.** Với UI này, người dùng chọn E-31 khi E-14 còn tải thì E-31 phải được ưu tiên. `exhaustMap` sẽ bỏ lệnh E-31, tạo UI sai. Ngược lại, POST tạo hợp đồng thuê không thể dùng GET latest-wins vì unsubscribe không bảo đảm backend chưa ghi.

### Debounce nhập liệu khác Cancel

Nếu muốn **auto-load sau khi user ngừng gõ 300 ms**, nên thiết kế một input Observable với `debounceTime(300)` trước khi tạo command Load. Nhưng nút Cancel phải có hiệu lực **ngay**, không chờ debounce. Đừng đưa Cancel vào cùng một debounce chung khiến người dùng bấm Hủy nhưng HTTP vẫn chạy thêm 300 ms.

## 43. Mở rộng sang NgRx: giữ state machine, thay owner

Khi cùng workflow cần nhiều route, các bảng điều khiển hoặc DevTools, có thể chuyển state owner từ một facade Signal cục bộ sang **NgRx Store**. Không nên viết lại toàn bộ luật transition chỉ vì đổi công nghệ state. Reducer thuần `reduceQuoteFeature` vẫn có thể được dùng làm lõi cho `createReducer`.

| Thành phần lab Signals | Bản tương ứng NgRx | Điều phải giữ |
|---|---|---|
| `signal<QuoteFeatureState>` | Feature slice trong Store | Một nguồn state có kiểu |
| `reduceQuoteFeature` | NgRx reducer handlers | Guard epoch/request ID |
| `Subject<QuoteWorkCommand>` | Actions stream/accepted transitions | Không bỏ các command hợp lệ |
| `switchMap` trong facade | NgRx Effect | GET latest-wins, Cancel/Scope stop |
| `computed(selectQuoteVm)` | NgRx Selector/Store.selectSignal | VM dẫn xuất, không nhân bản cờ |
| `takeUntilDestroyed` | Effect provider lifecycle | Owner/teardown đúng scope |
| `VERIFIED_SESSION$` | Auth adapter dispatch scope change | Scope được xác minh |

Điều quan trọng không phải dùng Signals *hay* NgRx, mà là **state phải biểu diễn các phase hợp lệ và side effects phải tuân thủ cùng transition contract**.

## 44. NgRx action group và reducer dùng lại transition thuần

```ts
// equipment-quote.ngrx.ts — phương án thay thế facade Signal
import { createActionGroup, props } from '@ngrx/store';
import { createReducer, on } from '@ngrx/store';

export const QuoteNgRxActions = createActionGroup({
  source: 'Equipment Quote',
  events: {
    'Scope Changed': props<{ session: VerifiedSession }>(),
    'Load Requested': props<{
      epoch: number;
      equipmentId: string;
      requestId: string;
    }>(),
    'Cancel Requested': props<{
      epoch: number;
      requestId: string;
    }>(),
    'Load Succeeded': props<{
      epoch: number;
      requestId: string;
      quote: EquipmentQuote;
    }>(),
    'Load Failed': props<{
      epoch: number;
      requestId: string;
      code: LoadErrorCode;
    }>(),
  },
});

export const quoteNgRxReducer = createReducer(
  initialQuoteState,
  on(QuoteNgRxActions.scopeChanged,
    (state, { session }) => reduceQuoteFeature(state, {
      type: 'scopeChanged',
      session,
    })),
  on(QuoteNgRxActions.loadRequested,
    (state, { epoch, equipmentId, requestId }) =>
      reduceQuoteFeature(state, {
        type: 'loadRequested',
        epoch, equipmentId, requestId,
      })),
  on(QuoteNgRxActions.cancelRequested,
    (state, { epoch, requestId }) => reduceQuoteFeature(state, {
      type: 'cancelRequested',
      epoch, requestId,
    })),
  on(QuoteNgRxActions.loadSucceeded,
    (state, { epoch, requestId, quote }) =>
      reduceQuoteFeature(state, {
        type: 'loadSucceeded',
        epoch, requestId, quote,
      })),
  on(QuoteNgRxActions.loadFailed,
    (state, { epoch, requestId, code }) =>
      reduceQuoteFeature(state, {
        type: 'loadFailed',
        epoch, requestId, code,
      })),
);
```

Mỗi action handler chỉ chuyển **event có kiểu** về reducer thuần. Cách này giữ test của `reduceQuoteFeature` làm nguồn chân lý, đồng thời cho phép integration test kiểm tra NgRx feature key/Effects.

### Không để UI tự xác minh scope

Chỉ **auth adapter đã xác minh** mới dispatch `scopeChanged`; component tải quote không được phát một `session` tùy ý để tự nhận quyền tenant. NgRx reducer/Effect vẫn không thay thế kiểm tra quyền backend.

## 45. NgRx Effect từ **state đã được chấp nhận**, không từ action bị từ chối

Một cạm bẫy là Effect lắng nghe `loadRequested` rồi `switchMap` ngay. Khi reducer từ chối một action không hợp lệ, Effect vẫn thấy action ấy và có thể hủy GET hợp lệ đang chạy. Cần một **ranh giới giữa command được gửi và state transition đã được chấp nhận**.

Một phương án phù hợp với feature GET này là **quan sát request đang `loading` trong Store**, chỉ bắt đầu GET khi identity request hiện hành thay đổi:

```ts
// equipment-quote.ngrx.effects.ts
import { Injectable, inject } from '@angular/core';
import { createEffect } from '@ngrx/effects';
import { createFeatureSelector, Store } from '@ngrx/store';
import {
  EMPTY,
  catchError,
  distinctUntilChanged,
  map,
  of,
  switchMap,
} from 'rxjs';

export const selectQuoteFeatureState =
  createFeatureSelector<QuoteFeatureState>('equipmentQuote');

interface ActiveQuoteRequest {
  readonly epoch: number;
  readonly scope: SessionContext;
  readonly equipmentId: string;
  readonly requestId: string;
}

function selectActiveRequest(
  state: QuoteFeatureState,
): ActiveQuoteRequest | null {
  if (state.context === null || state.phase.kind !== 'loading') {
    return null;
  }
  return {
    epoch: state.epoch,
    scope: state.context,
    equipmentId: state.phase.equipmentId,
    requestId: state.phase.requestId,
  };
}

function sameActiveRequest(
  a: ActiveQuoteRequest | null,
  b: ActiveQuoteRequest | null,
): boolean {
  if (a === null || b === null) return a === b;
  return a.epoch === b.epoch
    && a.requestId === b.requestId
    && a.scope.tenantId === b.scope.tenantId
    && a.equipmentId === b.equipmentId;
}

@Injectable()
export class QuoteStateDrivenEffects {
  private readonly store = inject(Store);
  private readonly api = inject(EquipmentQuoteApi);

  readonly load$ = createEffect(() =>
    this.store.select(selectQuoteFeatureState).pipe(
      map(selectActiveRequest),
      distinctUntilChanged(sameActiveRequest),
      switchMap(request => {
        if (request === null) return EMPTY;

        return this.api.getQuote(
          request.scope,
          request.equipmentId,
        ).pipe(
          map(quote => QuoteNgRxActions.loadSucceeded({
            epoch: request.epoch,
            requestId: request.requestId,
            quote,
          })),
          catchError((error: unknown) => of(
            QuoteNgRxActions.loadFailed({
              epoch: request.epoch,
              requestId: request.requestId,
              code: toLoadErrorCode(error),
            })
          )),
        );
      }),
    ),
  );
}
```

**Nguyên lý:** Effect không bắt đầu GET chỉ vì một action `loadRequested` được gửi. Nó bắt đầu khi reducer đã đưa state vào **`loading(epoch, requestId, equipmentId)` khác trước**. Vì vậy:

- `loadRequested` sai epoch bị reducer bỏ → active request không đổi → không hủy GET hiện hành.
- `cancelRequested` hợp lệ → state thành `cancelled` → active request trở về `null` → `switchMap` unsubscribe GET.
- `scopeChanged` hợp lệ → state về `idle` → hủy GET cũ.
- `loadFailed/loadSucceeded` đúng request → state rời `loading` → không còn active subscription.
- Một `loadRequested` mới hợp lệ → request identity thay đổi → `switchMap` thay GET cũ.

**Đây là một lựa chọn orchestration dựa trên Store state, không phải mẫu bắt buộc cho mọi NgRx Effect.** Với command mang side effect có ý nghĩa giao dịch không được mất, hoặc state được hydrate về `loading` mà không muốn tự phát HTTP, cần thiết kế command/Effect policy khác. Lab dùng **GET có thể hủy** nên cách quan sát `loading` phù hợp.

### Registration minh họa

```ts
// app.config.ts — nếu chọn biến thể NgRx thay cho facade Signal.
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideHttpClient } from '@angular/common/http';

export const quoteProviders = [
  provideHttpClient(),
  provideStore({
    equipmentQuote: quoteNgRxReducer,
  }),
  provideEffects(QuoteStateDrivenEffects),
];
```

Không đăng ký cả facade cũ và Effect mới cùng gọi API cho một event. **Chọn một owner side effect** để tránh hai GET ngoài dự kiến.

## 46. Test tối thiểu cho biến thể NgRx

Khi dùng NgRx, **đừng chỉ test selector projector bằng MockStore** rồi suy toàn workflow đã đúng. Tạo ít nhất một integration test với reducer và Effect thật:

```ts
// quote.ngrx.integration.spec.ts — test skeleton hoàn chỉnh cho GET
import { TestBed } from '@angular/core/testing';
import { provideStore, Store } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('NgRx quote state-driven effect', () => {
  it('action sai epoch không được cancel request đang chạy', () => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({ equipmentQuote: quoteNgRxReducer }),
        provideEffects(QuoteStateDrivenEffects),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    const store = TestBed.inject(Store);
    const http = TestBed.inject(HttpTestingController);

    store.dispatch(QuoteNgRxActions.scopeChanged({
      session: sessionA,
    }));
    store.dispatch(QuoteNgRxActions.loadRequested({
      epoch: 7,
      equipmentId: 'E-14',
      requestId: 'ngrx-1',
    }));
    const pending = http.expectOne(
      '/api/tenants/T-10/equipment/E-14/quote'
    );
    expect(pending.cancelled).toBeFalse();

    // Reducer từ chối: epoch=6 không thuộc session 7.
    store.dispatch(QuoteNgRxActions.loadRequested({
      epoch: 6,
      equipmentId: 'E-31',
      requestId: 'ngrx-OLD',
    }));
    expect(pending.cancelled).toBeFalse();
    http.expectNone('/api/tenants/T-10/equipment/E-31/quote');

    pending.flush(quoteA);
    http.verify();
  });
});
```

Một test bổ sung cần kiểm tra `QuoteNgRxActions.cancelRequested` hợp lệ chuyển state về `cancelled` và làm `pending.cancelled === true`, tương tự facade test mục 31. Hãy kiểm tra register Effects chỉ một lần, vì hai Effect instances có thể tạo hai GET mặc dù reducer chỉ có một state.

## 47. Tách trách nhiệm kiểm thử của Signals, RxJS và NgRx

| Điều cần chứng minh | Lớp nên test | Công cụ |
|---|---|---|
| Transition hợp lệ, chặn stale result | Reducer thuần | Unit test thường |
| `computed(vm)` đúng theo phase/draft | VM projector | Unit test thường |
| Latest-wins và Stop | RxJS pipeline | `TestScheduler.run()` |
| HTTP request URL/response parser/cancel | API/Facade integration | `HttpTestingController` |
| `Signal` đọc state ngay sau method | Facade | `TestBed` + assertion đồng bộ |
| `OnPush` hiển thị loading/error/cancelled | Component | `fixture.detectChanges()` |
| Scope A/B và logout | Auth + facade/store | `BehaviorSubject`/NgRx real Store |
| NgRx accepted transition điều khiển Effect | NgRx integration | `provideStore`, `provideEffects` |
| Server thật từ chối truy cập tenant khác | Backend | Authorization integration test |
| Backend đã rollback một nghiệp vụ ghi | API contract/transaction | Backend tests, không phải client GET test |

**Không có một loại mock tự chứng minh tất cả.** TestScheduler không điều khiển lịch Angular Signals; `HttpTestingController` không xác minh quyền server; MockStore không thực thi reducer thật; DOM test đơn lẻ dễ bỏ sót request còn active.

## 48. Những chống mẫu dễ xuất hiện khi làm lab

| Chống mẫu | Lỗi tiềm ẩn | Cách sửa |
|---|---|---|
| State có `loading`, `success`, `error` ba boolean độc lập | Có thể cùng đúng | Dùng union `QuotePhase` |
| Dùng `quote=null` làm cả loading/error/cancel | Không biết nguyên nhân | Phase tường minh có payload riêng |
| Click Load rồi set `success` ngay | UI báo thành công trước server | Chỉ `loadSucceeded` sau response hợp lệ |
| Cancel biến thành `loadFailed` | User tưởng HTTP lỗi | Event `cancelRequested` → `cancelled` |
| Hủy `subscribe` nhưng không đổi state | UI kẹt loading | Reduce Cancel đồng bộ trước stop |
| Chỉ đổi state thành cancelled nhưng không unsubscribe HTTP | GET tiếp tục tốn tài nguyên | `commands$.next(stop)` và test `cancelled` của request |
| Dùng `finalize` để luôn dispatch cancelled | Complete/error bị nhầm là cancel | Finalize chỉ cleanup/metrics, phân biệt event origin |
| Dùng `catchError` ngoài cùng `commands$` | Một lỗi HTTP làm chết cả command processor | Catch trong inner `api.getQuote` |
| Dùng `mergeMap` cho GET latest-wins | Response A có thể ghi đè B | `switchMap` + ID guard |
| Dùng `concatMap` cho Load khi user chọn đối tượng mới | B phải đợi A | Chọn concurrency theo UX |
| Dùng `exhaustMap` cho Load mới | Lệnh B bị bỏ khi A đang pending | Latest-wins GET dùng `switchMap` |
| Đổi Signal command liên tiếp và mong nhận mọi event | `toObservable` có stabilization | Dùng `Subject`/NgRx Actions cho command |
| Chỉ so `equipmentId` của response | Request cũ cùng ID ghi vào request mới | So `requestId + epoch + loading` |
| Chỉ so tenant ID khi A → B → A | Dữ liệu phiên cũ được reuse | Tăng epoch mỗi lần đổi phiên |
| Cache `shareReplay` tại root không xét scope | Quote user cũ lộ sang user mới | Invalidate/cache theo quyền hoặc không cache |
| Success quote có `availability='unavailable'` bị đổi thành error | Trộn trạng thái tải với quy tắc sẵn sàng | `success` chứa availability riêng |
| JSON typed bằng generic được xem là đã validate | Sai tenant/giá vẫn vào state | `http.get<unknown>` và parser runtime |
| Dùng HTTP GET để tính toán giao dịch thuê thật | Không có backend authority về total/availability | Dùng API nghiệp vụ riêng được xác thực |
| Retry sau lỗi lấy draft mới thay vì request lỗi | Click Retry tải sai thiết bị | Retry dùng `phase.equipmentId` |
| Nhấn Cancel sau success vẫn ghi cancelled | Không còn request cần hủy | Guard chỉ từ `loading` |
| Logout chỉ ẩn component, giữ state ở singleton root | Route sau thấy quote A | Scope reset, DI owner và cache invalidation |
| Chỉ `switchMap` mà không guard callback SDK ngoài Observable | Late callback commit sai | Guard epoch/request ID tại nơi ghi state |
| Component tạo `subscribe()` trong `ngOnInit` mà không cleanup | Leak, GET còn chạy sau destroy | Facade owner + `takeUntilDestroyed` |
| Test chỉ kiểm tra final success | Không thấy loading/cancellation | Assert phase trace và request cancellation |
| Test với `of(quote)` rồi suy HTTP cancel đúng | Fake đồng bộ không có pending request | Dùng `HttpTestingController` và `Subject` |
| MockStore mọi thứ, không chạy reducer thật | Actions bị từ chối vẫn có thể gọi API | Real Store/Effects integration |
| Test gọi `setTimeout(500)` chờ HTTP giả | Flaky, chậm CI | `HttpTestingController.flush` và virtual time |
| Unsubscribe GET được hiểu backend đã rollback | Sai bản chất cancellation client | Tách client teardown khỏi server transaction |

### Mô hình hóa lỗi sớm hơn thay vì sửa nhiều if

Hãy hỏi “điều này có thể xảy ra không?” mỗi khi thêm một thuộc tính:

```ts
// Chống mẫu: nhiều cờ độc lập.
interface LooseState {
  loading: boolean;
  success: boolean;
  error: string | null;
  cancelled: boolean;
  quote: EquipmentQuote | null;
}
```

Với kiểu trên, TypeScript không ngăn `loading:true`, `success:true`, `cancelled:true` cùng lúc. Discriminated union làm nhiều tổ hợp vô nghĩa **không thể được tạo mà không vi phạm type**.

## 49. Cách debug khi một test chuyển trạng thái thất bại

Đừng sửa expected cho giống actual trước khi hiểu contract. Dùng thứ tự:

1. **Source of truth:** `state.phase.kind` có đúng không ngay sau event? Nếu sai, xem `reduceQuoteFeature`.
2. **Identity:** Kiểm tra `epoch`, `requestId` và `equipmentId` của cả current state và outcome.
3. **Command:** Có `commands$.next(load/stop)` sau reducer accepted không?
4. **RxJS operator:** `switchMap` đã unsubscribe inner cũ chưa? Dùng `TestScheduler` nếu cần timeline.
5. **HTTP:** `HttpTestingController.expectOne` có thấy đúng URL/method không? Response có được `flush` không?
6. **Parser:** HTTP 200 có thật sự hợp lệ theo `parseQuote`? Sai tenant có phải `INVALID_RESPONSE` không?
7. **Outcome:** `catchError` ở inner có chuyển lỗi đúng code không? Command stream còn sống không?
8. **VM:** `selectQuoteVm` có giữ đúng applied ID và ẩn quote ở error/cancel không?
9. **DOM:** `fixture.detectChanges()` đã chạy sau state update chưa? `OnPush` đọc Signal đúng owner không?
10. **Auth/DI:** Facade có phải instance của feature đang test? `VERIFIED_SESSION$` đã phát epoch mong muốn chưa?

### Bốn dấu hiệu race cần ưu tiên

| Triệu chứng trong UI/test | Giả thuyết | Test xác minh |
|---|---|---|
| Sau Cancel vẫn hiện success | Late outcome không bị guard | Reducer stale test và HTTP cancellation |
| Đổi E-14 → E-31 nhưng hiện E-14 | mergeMap hoặc không so request ID | Switch test + requestId assertion |
| Sau logout vẫn thấy 60.000 VND | State/cache chưa reset | Scope reducer + DOM logout test |
| HTTP 503 làm nút Retry không hoạt động | Outer Observable đã complete | Error recovery integration chain |

Đừng thêm `delay(1)` hoặc `setTimeout(0)` để “né race” nếu nguồn logic vẫn sai. Phần lớn những trường hợp trên cần sửa **ownership và transition guard**, không cần làm timer chậm hơn.

## 50. Kiểm thử invariant qua một chuỗi events

Một state machine có thể được kiểm tra không chỉ từng đường đi mà bằng những **bất biến luôn đúng**:

```ts
export function assertQuoteInvariant(
  state: QuoteFeatureState,
): void {
  if (state.context === null) {
    expect(state.phase.kind).toBe('idle');
  }

  if (state.phase.kind === 'loading') {
    expect(state.context).not.toBeNull();
    expect(state.phase.equipmentId.trim()).not.toBe('');
    expect(state.phase.requestId.trim()).not.toBe('');
  }

  if (state.phase.kind === 'success') {
    expect(state.context).not.toBeNull();
    expect(state.phase.quote.equipmentId)
      .toBe(state.phase.equipmentId);
    expect(state.phase.quote.tenantId)
      .toBe(state.context?.tenantId);
  }

  if (state.phase.kind === 'cancelled') {
    expect(state.phase.reason).toBe('user');
  }
}
```

Test một chuỗi gồm event hợp lệ và event cũ:

```ts
it('mọi bước đều giữ invariant', () => {
  const steps: QuoteEvent[] = [
    { type: 'scopeChanged', session: sessionA },
    {
      type: 'loadRequested',
      epoch: 7,
      equipmentId: 'E-14',
      requestId: 'load-1',
    },
    {
      type: 'cancelRequested',
      epoch: 7,
      requestId: 'load-1',
    },
    {
      type: 'loadSucceeded', // Stale, phải bị bỏ.
      epoch: 7,
      requestId: 'load-1',
      quote: quoteA,
    },
    {
      type: 'loadRequested',
      epoch: 7,
      equipmentId: 'E-31',
      requestId: 'load-2',
    },
    {
      type: 'loadSucceeded',
      epoch: 7,
      requestId: 'load-2',
      quote: quoteUnavailable,
    },
    { type: 'scopeChanged', session: sessionB },
    {
      type: 'loadSucceeded', // Stale từ A.
      epoch: 7,
      requestId: 'load-2',
      quote: quoteUnavailable,
    },
  ];

  let state = initialQuoteState;
  assertQuoteInvariant(state);
  for (const event of steps) {
    state = reduceQuoteFeature(state, event);
    assertQuoteInvariant(state);
  }

  expect(state.epoch).toBe(8);
  expect(state.phase.kind).toBe('idle');
});
```

Test invariant không thay thế các test concurrency HTTP: nó chứng minh reducer không tạo tổ hợp sai khi nhận event, nhưng không chứng minh RxJS đã gửi/cancel request đúng lúc.

## 51. Quy trình thực hiện lab từ file rỗng

Nếu dựng một dự án Angular sandbox mới, làm theo thứ tự sau:

| Bước | Việc cần làm | Tiêu chí qua bước |
|---|---|---|
| 1 | Định nghĩa `SessionContext`, `VerifiedSession` | Có epoch tăng, context có thể null |
| 2 | Định nghĩa `EquipmentQuote`, `QuotePhase` union | Không có cờ trạng thái mâu thuẫn |
| 3 | Định nghĩa `QuoteEvent` | Có Load/Success/Fail/Cancel/Scope |
| 4 | Viết `reduceQuoteFeature` | Pure tests 21–25 đạt |
| 5 | Viết `selectQuoteVm` | VM tests 26 đạt |
| 6 | Viết `EquipmentQuoteApi` + parser | HTTP adapter tests 28 đạt |
| 7 | Viết facade với `Subject` + `switchMap` | API chỉ được gọi sau scope+Load |
| 8 | Nối auth stream qua token | Scope đổi reset state, cancel pending |
| 9 | Viết standalone `OnPush` component | DOM đọc VM, không gọi API trực tiếp |
| 10 | Viết latest-wins/cancel tests | Request cũ `cancelled=true` |
| 11 | Viết error/retry tests | 503/404/parser error; retry hoạt động |
| 12 | Viết logout/scope tests | Không replay quote tenant cũ |
| 13 | Viết DOM và destroy tests | Giao diện không giữ success sau logout |
| 14 | Nếu cần, chuyển sang NgRx | Real Store/Effect tests giữ invariants |

**Không thêm `shareReplay`, retry backoff hoặc cache trước khi cơ bản đạt.** Cache/phân tán state là tối ưu sau, không thay thế hợp đồng “state nào được phép tồn tại”.

### Test runner và phiên bản Angular

Các test dùng Jasmine-style assertions (`toBeTrue`, `toEqual`, `toContain`) và `TestBed`. Nếu dự án dùng Jest/Vitest, cần đổi test helpers/matchers cho tương thích. Các Angular API như standalone components, block template `@if` và `takeUntilDestroyed` cần phiên bản hỗ trợ. Bài trình bày **hợp đồng cần kiểm chứng**; việc chạy build/test thực tế phải diễn ra trong project có dependency và cấu hình cụ thể.

## 52. Acceptance criteria của feature

| ID | Khi | Phải quan sát được |
|---|---|---|
| AC-01 | Chưa xác minh user/tenant | Không có GET, `idle`, nút Load bị khóa |
| AC-02 | Đăng nhập T-10/epoch7, chọn E-14 rồi Load | `loading` tức thì, một GET E-14 |
| AC-03 | E-14 trả quote hợp lệ | `success`, hiển thị 60.000 VND/ngày |
| AC-04 | E-31 trả `unavailable` | Vẫn `success`, UI nói chưa sẵn sàng |
| AC-05 | E-14 đang pending, user bấm Cancel | `cancelled`, GET client bị unsubscribe |
| AC-06 | Late success/error của request đã cancel | Reducer giữ nguyên `cancelled` |
| AC-07 | E-14 đang pending, user Load E-31 | Hủy E-14, `loading` E-31, không hiện success A |
| AC-08 | GET trả 404 | `error/NOT_FOUND`, có Retry |
| AC-09 | GET trả 503 | `error/NETWORK_OR_SERVER`, Retry mới hoạt động |
| AC-10 | Response sai tenant/ID/giá/status | `error/INVALID_RESPONSE`, không có quote |
| AC-11 | Logout sau success | `idle`, không hiện data trước |
| AC-12 | Auth T-10 → T-20 giữa GET | Hủy GET cũ, state T-20 không nhận quote A |
| AC-13 | A→B→A với epoch mới | Không reuse request/quote từ epoch cũ |
| AC-14 | Component bị destroy với GET pending | HTTP client bị unsubscribe |
| AC-15 | Lỗi rồi retry nhiều lần | Command stream tiếp tục sống |
| AC-16 | Nếu chuyển sang NgRx | Action bị từ chối không hủy GET đang active |

Một bài làm **chưa đạt** nếu tất cả screenshot DOM trông đúng nhưng `HttpTestingController` vẫn thấy GET cũ active hoặc response tenant cũ có thể ghi vào state mới.

## 53. Bài tập thực hành: hoàn thiện state machine của chính bạn

Mỗi phần bên dưới là một **kịch bản độc lập**. Hãy làm trước khi xem đáp án ở mục 54. Mã thiết bị/tenant/epoch là dữ liệu giả để luyện tư duy state và flow, không phải một danh sách giao dịch phải cộng dồn.

### Dữ liệu áp dụng cho bài tập

| Ký hiệu | Session | Thiết bị | Server response |
|---|---|---|---|
| A | U-01/T-10, epoch 7 | E-14 | Giá 60.000 VND/ngày, available |
| A2 | U-01/T-10, epoch 7 | E-31 | Giá 45.000 VND/ngày, unavailable |
| B | U-02/T-20, epoch 8 | E-42 | Giá 85.000 VND/ngày, available |
| Logout | context null, epoch 8 | Không có | Không được tải quote |
| B sau logout | U-02/T-20, epoch 9 | E-42 | Giá 85.000 VND/ngày, available |

**Chú ý:** B/epoch8 là ca **đổi tenant trực tiếp A→B**. “Logout epoch8 rồi login B epoch9” là ca khác. Không gán cùng epoch cho hai lần thay đổi scope trong cùng một kịch bản.

### Phần A — Thiết kế kiểu và transition (câu 1–9)

1. Định nghĩa `QuotePhase` với `idle/loading/success/error/cancelled`. Chỉ ra nhánh nào có `quote`, nhánh nào có `code`, nhánh nào có `reason`.
2. Vì sao `isLoading`, `isSuccess`, `isCancelled` ba boolean độc lập là một thiết kế yếu?
3. Đặt tên event nghiệp vụ cho việc bắt đầu tải, thành công, lỗi, user hủy và scope đổi. Có cần event “SET_ALL_STATE” không?
4. Từ initial state chưa có context, dispatch `loadRequested(epoch=0,requestId='load-1',equipmentId='E-14')`. State phải thế nào?
5. Auth phát A epoch7. Sau đó Load E-14 với `requestId='load-1'`. Những field nào phải có trong loading state?
6. Trong loading E-14/load-1, nhận `loadSucceeded(epoch=7,requestId='load-1',quoteA)`. Phase mới và quote là gì?
7. Từ loading E-14/load-1, nhận `cancelRequested` đúng ID. Phase mới là gì? Nếu Cancel lần nữa thì sao?
8. Đang cancelled, nhận late success/error của load-1. Reducer phải xử lý thế nào? Vì sao?
9. Response success có `availability='unavailable'` nhưng HTTP 200/JSON hợp lệ. Đây là `error` hay `success`?

### Phần B — Lỗi, retry và chọn thiết bị mới (câu 10–17)

10. GET E-14 trả 404. Nên có mã lỗi và thông báo UI nào?
11. GET E-14 trả 503. `catchError` nên nằm ở inner hay outer pipeline? Vì sao?
12. Từ `error(E-14,load-1)`, user nhấn Retry. `requestId` mới nên là gì? Draft đang là E-31 có thay đổi mục tiêu retry không?
13. Khi đang `loading(E-14,load-1)`, user nhấn Tải E-31 với `load-2`. State phải chuyển thành gì, và GET nào bị unsubscribe?
14. HTTP E-14 trả success sau khi state đã vào `loading(E-31,load-2)`. Nó có được commit không?
15. Tại sao không dùng `exhaustMap` cho việc tải thiết bị mới trong ca 13?
16. Nếu người dùng bấm Tải E-14 hai lần liên tiếp, policy lab tạo mấy GET attempts? Điều này có giống duplicate POST không?
17. Nếu muốn auto-load sau 300 ms ngừng gõ, đặt `debounceTime(300)` ở đâu để nút Cancel vẫn có hiệu lực tức thì?

### Phần C — Scope và dữ liệu nhạy cảm (câu 18–24)

18. E-14 thuộc T-10 đang pending, auth chuyển trực tiếp sang T-20/epoch8. VM sau đổi scope phải là gì?
19. Nếu callback E-14 đến muộn mang `epoch7/requestId='load-1'` khi B đã active, reducer phải làm gì?
20. User ở T-10/epoch7 đã tải quote 60.000 VND/ngày, sau đó logout epoch8. Có được giữ `quote` trong VM không?
21. Sau logout epoch8, B đăng nhập epoch9. Vì sao một cache chỉ key theo tenant hoặc request ID cũ có thể không đủ?
22. User A→B→A với epoch7→8→9. Vì sao phải coi lần quay lại A là scope mới dù cùng tenant ID?
23. Response JSON trả `tenantId='T-20'` trong GET T-10 có HTTP 200. Parser và reducer xử lý thế nào?
24. Epoch client có thể thay cho backend authorization không? Vì sao?

### Phần D — Test đồng bộ, RxJS và HTTP (câu 25–32)

25. Viết marble test với command A ở frame1, B ở frame4, A nếu không hủy sẽ phát frame6, B phát frame6. Chỉ emission nào được nhận?
26. Viết `expectSubscriptions` chứng minh A unsubscribe tại frame4. Kết quả `Request.cancelled` trong test HttpClient tương ứng phải thế nào?
27. Viết test Cancel: trong khi GET pending, `facade.cancel()` phải đổi phase và hủy request theo thứ tự nào?
28. Viết test 503 → error → retry → success. Vì sao test này chứng minh luồng command còn sống?
29. Viết unit test đưa stale `loadSucceeded` vào reducer sau Cancel. Vì sao không nên dùng `HttpTestingController.flush` trên request đã bị cancel để làm điều đó?
30. Viết test `fixture.destroy()` trong khi GET pending. Khi nào expectation `pending.cancelled=true` là hợp lệ?
31. Viết test `OnPush` với dữ liệu E-31/unavailable. HTML phải nói gì và không được nói gì?
32. Phân biệt ba test: reducer thuần, `TestScheduler.run`, và `HttpTestingController`. Mỗi test chứng minh hợp đồng nào?

### Phần E — Kiến trúc và mở rộng (câu 33–40)

33. Vì sao dùng Signal cho current state nhưng dùng Subject/NgRx Actions cho command lặp?
34. NgRx Effect lắng nghe mọi `loadRequested` trực tiếp qua `switchMap` có thể gây gì nếu reducer bỏ một action sai epoch?
35. Mô tả cách quan sát active `loading` state trong Store để chỉ GET khi transition được chấp nhận.
36. Khi chuyển facade từ component-scoped sang root-scoped, cần viết lại những test vòng đời/cache nào?
37. Nếu GET trả valid quote nhưng thiết bị không còn sẵn sàng, UI có nên tự phát POST đặt thuê không?
38. Với API trả Promise hoặc callback không hủy được, chỉ dùng `switchMap` có đủ để chặn stale commit không?
39. Nếu thêm `shareReplay` cho quote theo user/tenant, cần hỏi những gì về key, epoch, logout và completion?
40. Nêu một điều không thể chứng minh chỉ với Angular client tests: quyền backend, giao dịch đã rollback hoặc tổng giá thuê chính thức.

### Bài mở rộng tự chọn

Thiết kế thêm một event `refreshRequested` cho **cùng thiết bị sau success**, một màn hình hiển thị `lastUpdated` theo thời gian do backend trả, và một test quyền dữ liệu khi session đổi trong lúc refresh. Không gọi `Date.now()` ngay trong reducer; timestamp là **input của event/response**, có thể được kiểm thử xác định.

## 54. Đáp án và tiêu chí tự đối chiếu

### A — Transition và kiểu state

1. `quote` chỉ ở `success`, `code` chỉ ở `error`, `reason` chỉ ở `cancelled`; `idle` không chứa quote. Các nhánh được phân biệt bằng `kind`.
2. Nhiều booleans cho phép tổ hợp vô nghĩa như `loading=true,success=true,cancelled=true`; discriminated union giới hạn các tổ hợp hợp lệ.
3. `loadRequested`, `loadSucceeded`, `loadFailed`, `cancelRequested`, `scopeChanged` mang payload theo nghiệp vụ. Không cần `SET_ALL_STATE` vì nó bỏ qua transition guard và làm event thiếu ý nghĩa.
4. Vẫn `initialQuoteState` với `context:null`, `phase:idle`; không tạo GET vì chưa có verified scope.
5. Phase `loading` cần `equipmentId='E-14'`, `requestId='load-1'`. State ngoài phase giữ `epoch=7` và context T-10.
6. Phase `success` chứa `quoteA` với E-14/T-10/60.000 VND/ngày, `availability='available'`.
7. Chuyển sang `cancelled(E-14,load-1,reason:'user')`; Cancel lần hai giữ nguyên reference state.
8. Giữ nguyên cancelled vì outcome chỉ được nhận khi phase còn `loading` và khớp epoch/request ID.
9. Vẫn là `success` vì HTTP và dữ liệu quote hợp lệ; availability là một trường nghiệp vụ độc lập.

### B — Error, retry và latest wins

10. `error/NOT_FOUND`, UI “Không tìm thấy thiết bị trong phạm vi hiện tại”; không tự suy quyền bị cấm từ 404.
11. `catchError` nằm **trong Observable HTTP của từng lệnh**, chuyển lỗi thành `loadFailed` để Subject command chính vẫn tiếp tục nhận sự kiện.
12. Retry của GET là **một request mới**, ví dụ `load-2`. Nó dùng `phase.equipmentId='E-14'` dù draft đã đổi sang E-31; chọn E-31 cần nút Load riêng.
13. Chuyển thẳng thành `loading(E-31,load-2)`; `switchMap` unsubscribe GET E-14/load-1.
14. Không. State hiện hành chỉ nhận outcome `requestId='load-2'`; load-1 là stale.
15. `exhaustMap` bỏ Load E-31 trong khi GET E-14 đang pending, trái yêu cầu mới nhất được ưu tiên.
16. Theo policy lab, **hai GET attempts** cho hai click Load; request thứ hai thay request thứ nhất. Đây là GET idempotent-style read, không phải hai POST tạo giao dịch.
17. Debounce luồng typing/autosearch **trước khi tạo Load command**; Cancel đi qua nhánh event riêng và không bị debounce.

### C — Session isolation và response

18. Về `idle` ở epoch8/context T-20, draft được xóa, `quote=null`, GET T-10 bị unsubscribe.
19. Reducer trả cùng state do epoch/request/phase không còn khớp; không được hiển thị E-14 của A cho B.
20. Không. Logout reset phase `idle` và VM không còn quote, dù GET A từng thành công.
21. Logout/đăng nhập là thay đổi quyền theo **thế hệ phiên**, không chỉ tên resource. Cache phải invalidate hoặc key theo verified scope/epoch, không replay kết quả thuộc phiên khác.
22. Epoch9 là thế hệ khác epoch7 dù tenant ID bằng nhau; role, giá, availability có thể đã thay đổi.
23. `parseQuote` ném `QuoteContractError`, facade chuyển thành `error/INVALID_RESPONSE`; reducer cũng kiểm tra tenant/thiết bị nếu một outcome bị dispatch trực tiếp.
24. Không. Epoch giúp correlation ở client; server vẫn phải xác minh user, tenant và quyền truy cập từng API.

### D — Lịch RxJS, HTTP và DOM

25. Chỉ emission của **B tại frame6**. A phải bị unsubscribe frame4 trước khi A kịp emit.
26. Với A subscribe frame1, unsubscribe frame4: `'-^--!'`. HTTP client mock của A phải có `pendingA.cancelled === true` khi bị thay/Cancel.
27. `reduce(cancelRequested)` cập nhật `cancelled` **đồng bộ**, sau đó phát `stop` vào command stream để `switchMap` unsubscribe HTTP. Không chờ catchError tạo `cancelled`.
28. Nếu sau 503 còn retry và success, `catchError` đã không làm outer command stream complete; hai GET là hai lượt tải, không phải hai giao dịch.
29. Unit test reducer có thể chủ động dispatch outcome cũ vào state cancelled để kiểm tra guard. Request đã bị `HttpTestingController` cancel không phải nguồn hợp lệ để `flush` dữ liệu đến subscriber cũ.
30. Nếu facade scoped tại component và không có consumer khác, `DestroyRef` teardown + `takeUntilDestroyed` làm GET bị unsubscribe; root singleton không có bảo đảm ấy khi child destroy.
31. DOM hiển thị **“Thiết bị chưa sẵn sàng”**, vẫn là `success`; không hiện thông báo lỗi HTTP hoặc “đang sẵn sàng”.
32. Reducer test khẳng định luật transition; TestScheduler kiểm tra timing/subscription của toán tử; HttpTestingController kiểm tra GET thật ở client, status, parser và cancellation.

### E — Quyết định kiến trúc

33. Signal lưu snapshot state; Subject/Actions lưu **sự kiện theo thứ tự**, không bị stabilization gom mất những command liên tiếp.
34. Một action bị reducer từ chối vẫn vào Effects stream; nếu Effect `switchMap` ngay, nó có thể unsubscribe GET hợp lệ. Phải kiểm tra trạng thái đã chấp nhận hoặc thiết kế lane command gate.
35. Map Store state sang `ActiveQuoteRequest | null`, `distinctUntilChanged` theo epoch/request ID, rồi `switchMap` GET khi request active đổi; `null` hủy GET khi Cancel/Scope/Success/Error.
36. Cần kiểm tra component destroy, auth logout, root cache và subscriber còn sống; một root service có thể tiếp tục request ngay cả khi view đóng.
37. Không. Đây chỉ là feature xem quote. Nghiệp vụ tạo đơn thuê phải có command/POST/authorization/idempotency riêng.
38. Không nhất thiết. Unsubscribe chỉ ngừng nhận từ chain được quản lý; callback ngoài RxJS có thể còn hoạt động. Cần guard epoch/request ID ngay tại điểm commit.
39. Cache cần verified user/tenant/epoch, query, thời điểm invalidation/logout/role change, completion semantics và owner; `shareReplay` không tự giải quyết bảo mật.
40. Angular client tests không chứng minh quyền ở backend hay rollback một giao dịch đã tới server. Giá chính thức phải được backend tính/xác nhận theo contract nghiệp vụ.

### Bảng nghiệm thu theo ba tình huống độc lập

| Tình huống | Kết quả hợp lệ | Kết quả không được phép |
|---|---|---|
| T-10/epoch7 tải E-14, nhận HTTP 200 | `success`, E-14, 60.000 VND/ngày | `error` vì thiết bị đang available |
| T-10/epoch7 Cancel E-14 trước response | `cancelled`, không có quote | Late `success` ghi đè |
| T-10/epoch7 → T-20/epoch8 giữa GET | `idle` B, GET A cancel; B có thể tải E-42 85.000 VND/ngày | B hiển thị quote của T-10 |

Không cộng **60.000 + 85.000** thành tổng đơn thuê: hai giá thuộc hai **snapshot ở hai tenant**. Không tính “số request thành công” bằng cách cộng các bài tập độc lập.

## 55. Ghi nhớ và tiêu chí hoàn thành

Một feature reactive đáng tin cậy không bắt đầu từ `isLoading` rời rạc, mà từ **state machine có các transition được phép**. Trong lab này, `idle`, `loading`, `success`, `error` và `cancelled` là năm trạng thái loại trừ nhau; quote chỉ tồn tại ở success, còn Cancel không bị giả làm HTTP error.

**Signal giữ state hiện hành, Subject/NgRx Actions giữ command, `switchMap` điều phối GET latest-wins, reducer quyết định outcome nào được commit.** Request ID và session epoch giúp chặn kết quả đến muộn, còn `DestroyRef` giới hạn subscription theo owner. Với dữ liệu có quyền, logout hoặc đổi tenant phải xóa state thuộc scope cũ; backend luôn là nơi xác thực quyền thật.

Đánh giá bài làm bằng **unit tests của reducer/VM, TestScheduler của concurrency, HttpTestingController cho GET và cancellation, TestBed cho `OnPush`/lifecycle**, cùng một test tích hợp đi qua chuỗi Load → loading → success/error/cancel. Nếu chuyển sang NgRx, giữ lại transition contract và xác nhận Effect chỉ chạy với request đã được Store chấp nhận. Đó là cách xây dựng feature mà **giá trị, thời điểm và vòng đời** cùng đúng.
