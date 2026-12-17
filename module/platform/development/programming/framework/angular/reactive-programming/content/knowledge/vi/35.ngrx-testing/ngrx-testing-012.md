# Thiết kế test cho chuỗi chuyển trạng thái nghiệp vụ hoàn chỉnh

Một bài test NgRx có thể chứng minh reducer nhận `submitRequested` và đặt `isLoading = true`. Một bài test khác có thể chứng minh Effect gọi API rồi phát `submitSucceeded`. Cả hai đều xanh, nhưng **quy trình người dùng vẫn có thể sai**: nhấn Gửi hai lần tạo hai yêu cầu thuê; một phản hồi cũ của tenant A xuất hiện sau khi chuyển sang tenant B; retry sau timeout tạo giao dịch trùng; hoặc component hiện “Gửi thành công” dù server mới chỉ ghi nhận yêu cầu ở trạng thái chờ duyệt.

Để tránh những lỗ hổng ấy, bài này thiết kế test cho **một chuỗi chuyển trạng thái nghiệp vụ từ đầu đến cuối**:

```text
Đã xác minh phiên
    → Chỉnh bản nháp yêu cầu thuê
    → Kiểm tra hợp lệ
    → Gửi yêu cầu (HTTP POST)
    ├─ Thành công → Nhận mã yêu cầu, trạng thái chờ duyệt
    └─ Thất bại  → Hiện lỗi → Thử lại cùng idempotency key

Đổi user/tenant giữa chừng:
    → Reset state hiện tại
    → Không được hiển thị kết quả đến muộn của scope cũ
```

Bài thuộc chương **Kiểm thử NgRx** của module **ANGULAR_REACTIVE_PROGRAMMING**, nơi tổ chức trạng thái và luồng sự kiện Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm là **kiểm thử hợp đồng của cả workflow**, từ Actions/Reducers đến Effects, Selectors, DI và giao diện, chứ không xem mỗi assertion rời rạc là bằng chứng đầy đủ.

Mọi ID, tenant, đơn giá, mã yêu cầu và số tiền sau đây là **dữ liệu học tập minh họa**, không phải dữ liệu nội bộ hay giao dịch thực. Code giả định Angular standalone, NgRx Store/Effects, RxJS, TypeScript strict và Jasmine-style tests. Đối chiếu API với phiên bản Angular/NgRx thực tế của dự án trước khi áp dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Biến yêu cầu sản phẩm thành **state machine** và bảng chuyển trạng thái có điều kiện.
2. Phân biệt **event người dùng**, **business command**, **state**, **HTTP side effect** và **server acknowledgement**.
3. Tạo Actions có metadata `operationId` và `epoch` để nhận diện một lần gửi.
4. Viết reducer thuần chặn chuyển trạng thái không hợp lệ và kết quả đến muộn.
5. Dùng selector ghép VM phản ánh đúng editing/submitting/submitted/failed.
6. Chọn concurrency policy cho **POST tạo yêu cầu** mà không nhầm hủy subscription với rollback giao dịch.
7. Viết unit tests cho reducer, projector/selector và Effects bằng fake Actions/MockStore.
8. Viết integration tests với **reducer và Effects thật**, mô phỏng HTTP và kiểm tra toàn chuỗi.
9. Chứng minh **double-click không tạo hai POST**, retry dùng cùng idempotency key và scope cũ không ghi vào phiên mới.
10. Kiểm thử Angular `OnPush` qua MockStore và qua Store thật ở đúng tầng.
11. Phân biệt cancellation của GET với tình huống POST có thể đã được backend xử lý.
12. Thiết kế ma trận hồi quy, điều kiện thất bại, teardown, ranh giới bảo mật và bài tập tự đối chiếu.

## 2. Ca nghiệp vụ: tạo một yêu cầu thuê thiết bị

Người dùng `U-01` đang ở tenant `T-10` muốn thuê thiết bị `E-14` trong **3 ngày**. Màn hình có biểu mẫu chọn thiết bị, số ngày, nút Gửi và vùng thông báo trạng thái.

| Dữ kiện | Giá trị minh họa | Vai trò |
|---|---|---|
| User | `U-01` | Chủ thể đăng nhập đã được xác minh |
| Tenant | `T-10` | Phạm vi dữ liệu |
| Epoch phiên | `7` | Thế hệ phiên, tăng khi đổi user/tenant/logout |
| Thiết bị | `E-14` | Thiết bị được chọn |
| Số ngày thuê | `3` | Giá trị nhập hợp lệ từ 1 đến 30 |
| Operation ID | `intent-700` | Định danh ổn định cho **một ý định tạo yêu cầu** |
| Receipt ID do server trả | `R-700` | Định danh yêu cầu đã được backend ghi nhận |
| Giá minh họa | 60.000 VND/ngày | Chỉ giúp kiểm tra fixture |
| Tổng server trả | 180.000 VND | Giá trị từ backend, không tính thay quyền server |
| Trạng thái server | `pending` | **Chờ duyệt**, chưa phải đã được chấp thuận |

Khi API thành công, ứng dụng hiển thị “Đã gửi yêu cầu R-700, đang chờ duyệt”, không hiển thị “Đã được duyệt”. Khi lỗi mạng/timeout, frontend **không được suy** rằng backend chắc chắn chưa tạo yêu cầu.

### Các đường đi phải kiểm chứng

- **Happy path:** mở phiên → nhập E-14/3 ngày → Gửi → submitting → POST trả R-700 → submitted.
- **Nhập sai:** số ngày 0 hoặc không có thiết bị → nút Gửi bị khóa, reducer không vào submitting.
- **Double-click:** hai command Gửi gần nhau → chỉ một operation đang được xử lý; không tạo POST thứ hai.
- **Lỗi/retry:** POST lỗi mạng → failed → retry **cùng `intent-700`** → backend trả R-700.
- **Đổi scope:** POST tenant T-10 đang chờ → chuyển tenant T-20, epoch 8 → kết quả T-10 đến muộn không được commit.
- **Lựa chọn mới:** khi một yêu cầu đã submitted, muốn tạo yêu cầu khác phải bắt đầu **ý định mới**, với operation ID mới.

Các ca này là các **kịch bản kiểm thử độc lập**. Không cộng hai receipt hoặc hai tổng tiền từ những test khác nhau thành một giao dịch.

## 3. Hợp đồng “hoàn chỉnh” không phải một danh sách actions

Một chuỗi chuyển trạng thái nghiệp vụ gồm ít nhất sáu ranh giới:

```mermaid
flowchart LR
  U["UI event"] --> A["NgRx Action"]
  A --> R["Reducer: state mới"]
  A --> E["Effect: HTTP POST"]
  E --> O["Outcome action"]
  O --> R
  R --> S["Selector: VM"]
  S --> V["OnPush / AsyncPipe"]
  E --> B["Backend"]
```

| Ranh giới | Hợp đồng cần test | Không tự chứng minh |
|---|---|---|
| UI → Action | Đúng payload, epoch, operation ID | API đã ghi giao dịch |
| Action → Reducer | State mới đúng, invalid transitions bị từ chối | HTTP đã được gọi |
| Action → Effect | Chỉ command hợp lệ mở HTTP | Reducer đã bảo vệ mọi stale outcome |
| HTTP → Outcome | Response/error chuyển action đúng | UI đã render đúng |
| Outcome → Reducer | Chỉ outcome hiện hành được commit | Backend đã kiểm tra quyền |
| State → Selector → UI | Đúng loading, error, receipt, nút thao tác | Request ngoài client không còn tiếp tục |

**Bài test chỉ gọi reducer** không kiểm chứng network. **Bài test chỉ gọi Effect** không kiểm chứng đầy đủ state transition. **MockStore component test** kiểm chứng UI đọc đúng contract, nhưng nếu selector thật nối sai feature key thì mock có thể che lỗi ấy. Vì vậy cần **nhiều tầng kiểm thử có mục đích riêng** và ít nhất một test đi qua toàn bộ luồng.

## 4. Mô hình state machine và transition matrix

Ta cố ý dùng **discriminated union**, không duy trì đồng thời `isSubmitting`, `isFailed`, `isSuccess` và `error` có thể mâu thuẫn.

```text
                    sessionChanged(active)
                           │
                           ▼
idle ◄── sessionChanged(null) ── editing
                                   │ valid submit
                                   ▼
                               submitting
                               /       \\
                     API error           API success
                          ▼                 ▼
                        failed           submitted
                          │                 │
                       retry             startAnother
                          │                 │
                          └──► submitting   └──► editing

sessionChanged(new epoch) từ bất kỳ phase:
    → editing của scope mới hoặc idle khi logout.
```

| Phase hiện hành | Action | Điều kiện | Phase tiếp theo |
|---|---|---|---|
| `idle` | `sessionChanged(active)` | Epoch lớn hơn | `editing` với draft rỗng |
| `editing` | `draftChanged` | Cùng scope | `editing` với draft mới |
| `editing` | `submitRequested` | Draft hợp lệ, epoch đúng | `submitting` |
| `editing` | `submitRequested` | Draft sai | Giữ nguyên `editing` |
| `submitting` | `submitRequested` lần nữa | Đang có operation | Giữ nguyên |
| `submitting` | `submitSucceeded` | Đúng operation/epoch và receipt | `submitted` |
| `submitting` | `submitFailed` | Đúng operation/epoch | `failed` |
| `failed` | `retryRequested` | Đúng operation ID và epoch | `submitting` với **cùng ID** |
| `submitted` hoặc `failed` | `startAnother` | Người dùng quyết định tạo ý định khác | `editing` |
| Bất kỳ | `sessionChanged` | Epoch mới lớn hơn | Reset sang `editing/idle` |
| Bất kỳ | Outcome scope/operation cũ | Không khớp | **Giữ nguyên state** |

**Điều cố ý không có trong matrix:** một action `cancelHttp` tự chuyển đơn server sang “đã hủy”. **Hủy yêu cầu thuê đã ghi nhận** là một nghiệp vụ backend khác, cần action/API/receipt riêng. Unsubscribe POST không phải yêu cầu backend hủy giao dịch.

## 5. Domain model: draft, receipt, scope và phase

```ts
// rental-flow.models.ts
export interface SessionContext {
  readonly userId: string;
  readonly tenantId: string;
}

export interface RentalDraft {
  readonly equipmentId: string | null;
  readonly days: number;
}

export type RentalFlowError =
  | 'NETWORK_OR_SERVER'
  | 'INVALID_RESPONSE';

export interface RentalReceipt {
  readonly requestId: string;
  readonly tenantId: string;
  readonly equipmentId: string;
  readonly days: number;
  readonly totalVnd: number;
  readonly status: 'pending';
}

export type RentalFlowPhase =
  | { readonly kind: 'idle' }
  | { readonly kind: 'editing'; readonly draft: RentalDraft }
  | {
      readonly kind: 'submitting';
      readonly draft: RentalDraft;
      readonly operationId: string;
    }
  | {
      readonly kind: 'submitted';
      readonly receipt: RentalReceipt;
      readonly operationId: string;
    }
  | {
      readonly kind: 'failed';
      readonly draft: RentalDraft;
      readonly operationId: string;
      readonly code: RentalFlowError;
    };

export interface RentalFlowState {
  readonly epoch: number;
  readonly context: SessionContext | null;
  readonly phase: RentalFlowPhase;
}

export const emptyDraft: RentalDraft = {
  equipmentId: null,
  days: 1,
};

export const initialRentalFlowState: RentalFlowState = {
  epoch: 0,
  context: null,
  phase: { kind: 'idle' },
};
```

**Epoch** tăng mỗi khi hệ thống xác minh một ngữ cảnh khác, kể cả A → B → A hoặc logout rồi đăng nhập lại cùng user. Đây là correlation token ở client; **không phải bằng chứng quyền**. Backend vẫn phải xác thực session/tenant cho từng thao tác.

`operationId` đại diện một **ý định tạo yêu cầu**, khác `requestId` do backend trả. Một lần retry do timeout cần dùng lại `operationId` để backend có thể **idempotently** trả cùng một kết quả nếu đã tạo trước đó. Không tự tạo key mới cho mỗi lần retry của cùng intent.

## 6. Validation có thể test độc lập

```ts
// rental-flow.validation.ts
export type DraftError =
  | 'MISSING_EQUIPMENT'
  | 'INVALID_DAYS'
  | null;

export function validateDraft(draft: RentalDraft): DraftError {
  if (draft.equipmentId === null || draft.equipmentId.trim() === '') {
    return 'MISSING_EQUIPMENT';
  }

  if (!Number.isInteger(draft.days)
    || draft.days < 1
    || draft.days > 30) {
    return 'INVALID_DAYS';
  }

  return null;
}
```

Quy tắc “1–30 ngày” là giả định học tập để minh họa **gating**. Không đẩy `draft.days = 0` vào HTTP rồi hy vọng server tự sửa. Ngược lại, valid ở UI **không đủ**: backend phải kiểm tra giới hạn, tính giá, quyền thiết bị và khả năng cho thuê.

### Bất biến sẽ được dùng trong mọi test

1. Không có context → chỉ `idle`, không thể submit.
2. Chỉ có **một `submitting` phase** cho một scope tại một thời điểm.
3. Kết quả phải khớp **epoch + operationId**; không commit outcome lỗi thời.
4. Chỉ state `submitted` chứa `RentalReceipt` đã được backend xác nhận.
5. `failed` giữ cùng `operationId` cho retry, không mặc nhiên giả định POST chưa xảy ra.
6. State không lưu `totalVnd` tính từ một giá client nếu backend là nguồn giá có thẩm quyền.

## 7. Actions: đặt tên theo sự kiện và có correlation metadata

```ts
// rental-flow.actions.ts
import { createActionGroup, emptyProps, props } from '@ngrx/store';

export const RentalFlowActions = createActionGroup({
  source: 'Rental Flow',
  events: {
    'Session Changed': props<{
      epoch: number;
      context: SessionContext | null;
    }>(),
    'Draft Changed': props<{ draft: RentalDraft }>(),
    'Submit Requested': props<{
      epoch: number;
      operationId: string;
    }>(),
    'Retry Requested': props<{
      epoch: number;
      operationId: string;
    }>(),
    'Submit Succeeded': props<{
      epoch: number;
      operationId: string;
      receipt: RentalReceipt;
    }>(),
    'Submit Failed': props<{
      epoch: number;
      operationId: string;
      code: RentalFlowError;
    }>(),
    'Start Another': emptyProps(),
  },
});
```

`createActionGroup` tạo các action creators `sessionChanged`, `draftChanged`, `submitRequested`, `retryRequested`, `submitSucceeded`, `submitFailed`, `startAnother`. Hai outcome có **`epoch` và `operationId`** để reducer xác định chúng còn thuộc yêu cầu hiện hành hay không.

Chỗ phát `sessionChanged` phải là **auth/session adapter đã xác minh**, không cho một component tự ý tăng epoch rồi tự coi đã được cấp quyền. Với `submitRequested`, tầng UI tạo operation ID khó trùng (ví dụ UUID) **một lần cho một ý định**; reducer và Effect không tạo lại ID mỗi lần nhận response.

### Lệnh gửi lần đầu khác retry

- `submitRequested` chỉ có nghĩa khi phase là `editing` và draft hợp lệ.
- `retryRequested` chỉ có nghĩa khi phase là `failed` và **ID đúng với lần thất bại**.
- `startAnother` mở một bản nháp mới sau `submitted/failed`, cho phép user khởi tạo **ý định mới**; không dùng nó để ngụy trang retry timeout.

Trong hệ thống thật, có thể thêm command `retryAfterReconciliation` hoặc màn hình tra cứu receipt theo idempotency key khi backend trả timeout. Không cần giả định UI tự biết một POST đã thất bại vĩnh viễn chỉ từ một lỗi mạng.

## 8. Reducer thuần: chặn invalid transitions

```ts
// rental-flow.reducer.ts
import { createReducer, on } from '@ngrx/store';

function currentSubmission(
  state: RentalFlowState,
  epoch: number,
  operationId: string,
): state is RentalFlowState & {
  phase: Extract<RentalFlowPhase, { kind: 'submitting' }>;
} {
  return state.context !== null
    && state.epoch === epoch
    && state.phase.kind === 'submitting'
    && state.phase.operationId === operationId;
}

export const rentalFlowReducer = createReducer(
  initialRentalFlowState,

  on(RentalFlowActions.sessionChanged, (state, { epoch, context }) => {
    // Epoch phải tăng để A → B → A vẫn tạo scope generation mới.
    if (!Number.isSafeInteger(epoch) || epoch <= state.epoch) {
      return state;
    }
    return {
      epoch,
      context,
      phase: context === null
        ? { kind: 'idle' as const }
        : {
            kind: 'editing' as const,
            draft: { ...emptyDraft },
          },
    };
  }),

  on(RentalFlowActions.draftChanged, (state, { draft }) =>
    state.context !== null && state.phase.kind === 'editing'
      ? { ...state, phase: { kind: 'editing' as const, draft } }
      : state,
  ),

  on(RentalFlowActions.submitRequested,
    (state, { epoch, operationId }) => {
      if (state.context === null
        || state.epoch !== epoch
        || state.phase.kind !== 'editing'
        || operationId.trim() === ''
        || validateDraft(state.phase.draft) !== null) {
        return state;
      }

      return {
        ...state,
        phase: {
          kind: 'submitting' as const,
          draft: state.phase.draft,
          operationId,
        },
      };
    },
  ),

  on(RentalFlowActions.retryRequested,
    (state, { epoch, operationId }) => {
      if (state.context === null
        || state.epoch !== epoch
        || state.phase.kind !== 'failed'
        || state.phase.operationId !== operationId) {
        return state;
      }

      return {
        ...state,
        phase: {
          kind: 'submitting' as const,
          draft: state.phase.draft,
          operationId, // Quan trọng: dùng lại key của intent cũ.
        },
      };
    },
  ),

  on(RentalFlowActions.submitSucceeded,
    (state, { epoch, operationId, receipt }) => {
      if (!currentSubmission(state, epoch, operationId)) {
        return state;
      }

      const validReceipt =
        receipt.requestId.trim().length > 0
        && receipt.status === 'pending'
        && receipt.tenantId === state.context!.tenantId
        && receipt.equipmentId === state.phase.draft.equipmentId
        && receipt.days === state.phase.draft.days
        && Number.isSafeInteger(receipt.totalVnd)
        && receipt.totalVnd >= 0;

      if (!validReceipt) {
        return {
          ...state,
          phase: {
            kind: 'failed' as const,
            draft: state.phase.draft,
            operationId,
            code: 'INVALID_RESPONSE' as const,
          },
        };
      }

      return {
        ...state,
        phase: {
          kind: 'submitted' as const,
          receipt,
          operationId,
        },
      };
    },
  ),

  on(RentalFlowActions.submitFailed,
    (state, { epoch, operationId, code }) =>
      currentSubmission(state, epoch, operationId)
        ? {
            ...state,
            phase: {
              kind: 'failed' as const,
              draft: state.phase.draft,
              operationId,
              code,
            },
          }
        : state,
  ),

  on(RentalFlowActions.startAnother, state =>
    state.context !== null
    && (state.phase.kind === 'submitted'
      || state.phase.kind === 'failed')
      ? {
          ...state,
          phase: {
            kind: 'editing' as const,
            draft: { ...emptyDraft },
          },
        }
      : state,
  ),
);
```

**Quan trọng:** Reducer không subscribe, không gọi HTTP, không sinh UUID và không đọc thời gian thực. Cùng state + action phải cho cùng state mới. Khi chặn một action không hợp lệ, code **trả chính object state cũ**, giúp selectors không phát thêm do một object được clone vô ích.

`currentSubmission` là **type guard**, giúp TypeScript hiểu `state.phase` thuộc nhánh `submitting` trong block xác nhận outcome. Việc kiểm tra receipt ngay ở reducer là hàng rào thứ hai bên cạnh parser của API; không cho một response sai tenant/thiết bị trở thành state `submitted`.

### Đừng coi `submitted` là `approved`

Nhánh `submitted` chỉ có nghĩa backend đã trả **receipt trạng thái `pending`**. Một nghiệp vụ duyệt, từ chối hoặc hủy yêu cầu đã ghi sẽ phải có **Actions/Effects/Reducers riêng**, có thể được kiểm thử bằng kỹ thuật cùng bài. Không suy backend phê duyệt yêu cầu từ một POST tạo thành công.

## 9. Selector: một view model ổn định và có ý nghĩa

```ts
// rental-flow.selectors.ts
import { createFeatureSelector, createSelector } from '@ngrx/store';

export interface RentalFlowVm {
  readonly kind: RentalFlowPhase['kind'];
  readonly scopeEpoch: number | null;
  readonly draft: RentalDraft | null;
  readonly validationError: DraftError;
  readonly canSubmit: boolean;
  readonly canRetry: boolean;
  readonly canStartAnother: boolean;
  readonly busy: boolean;
  readonly operationId: string | null;
  readonly receipt: RentalReceipt | null;
  readonly errorMessage: string | null;
}

export const selectRentalFlowState =
  createFeatureSelector<RentalFlowState>('rentalFlow');

export const selectFlowPhase = createSelector(
  selectRentalFlowState,
  state => state.phase,
);

export const selectSessionContext = createSelector(
  selectRentalFlowState,
  state => state.context,
);

export const selectScopeEpoch = createSelector(
  selectRentalFlowState,
  state => state.epoch,
);

export const selectRentalFlowVm = createSelector(
  selectFlowPhase,
  selectSessionContext,
  selectScopeEpoch,
  (phase, context, epoch): RentalFlowVm => {
    const draft = phase.kind === 'editing'
      || phase.kind === 'submitting'
      || phase.kind === 'failed'
      ? phase.draft
      : null;

    const validationError = draft === null
      ? null
      : validateDraft(draft);

    return {
      kind: phase.kind,
      scopeEpoch: context === null ? null : epoch,
      draft,
      validationError,
      canSubmit: context !== null
        && phase.kind === 'editing'
        && validationError === null,
      canRetry: context !== null && phase.kind === 'failed',
      canStartAnother: context !== null
        && (phase.kind === 'submitted' || phase.kind === 'failed'),
      busy: phase.kind === 'submitting',
      operationId: phase.kind === 'submitting'
        || phase.kind === 'submitted'
        || phase.kind === 'failed'
        ? phase.operationId
        : null,
      receipt: phase.kind === 'submitted' ? phase.receipt : null,
      errorMessage: phase.kind === 'failed'
        ? phase.code === 'INVALID_RESPONSE'
          ? 'Dữ liệu xác nhận từ máy chủ không hợp lệ.'
          : 'Không thể xác nhận kết quả gửi. Hãy thử lại an toàn.'
        : null,
    };
  },
);
```

VM không lưu một `isLoading` mutable riêng. `busy`, `canSubmit`, `canRetry` và `errorMessage` được **dẫn xuất từ discriminated union**. Khi phase là `failed`, UI vẫn có draft và operation ID để retry; khi phase là `submitted`, VM dùng **receipt backend** và không còn cho nút Gửi cùng intent.

### Hai loại test selector khác nhau

```ts
// Projector test: truyền lần lượt phase, context, epoch.
const vm = selectRentalFlowVm.projector(
  { kind: 'editing', draft: { equipmentId: 'E-14', days: 3 } },
  { userId: 'U-01', tenantId: 'T-10' },
  7,
);

// Composition test: truyền root state thật.
const rootState = { rentalFlow: initialRentalFlowState };
const vmFromRoot = selectRentalFlowVm(rootState);
```

`projector(...)` chỉ kiểm tra phép tính VM; gọi `selectRentalFlowVm(rootState)` còn kiểm tra **tên feature key**, thứ tự input selectors và memoization. `projector` **không** kiểm thử wrapper memoization, nên không được suy nó có/không cache chỉ từ việc gọi projector nhiều lần.

## 10. API adapter: chỉ nhận receipt đã qua kiểm tra runtime

NgRx Effect nên điều phối Observable từ API, nhưng **không tự parse JSON tùy tiện ở từng effect**. Đặt kiểm tra dữ liệu vào data-access service có thể test riêng:

```ts
// rental-requests.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpHeaders } from '@angular/common/http';
import { Observable, map } from 'rxjs';

export class RentalContractError extends Error {
  constructor() {
    super('Rental receipt does not match the submitted request');
    this.name = 'RentalContractError';
  }
}

function parseReceipt(
  raw: unknown,
  context: SessionContext,
  draft: RentalDraft,
): RentalReceipt {
  if (typeof raw !== 'object' || raw === null) {
    throw new RentalContractError();
  }
  const value = raw as Record<string, unknown>;
  const requestId = value['requestId'];
  const tenantId = value['tenantId'];
  const equipmentId = value['equipmentId'];
  const days = value['days'];
  const totalVnd = value['totalVnd'];
  const status = value['status'];

  if (typeof requestId !== 'string' || requestId.trim() === ''
    || typeof tenantId !== 'string'
    || tenantId !== context.tenantId
    || typeof equipmentId !== 'string'
    || equipmentId !== draft.equipmentId
    || typeof days !== 'number'
    || days !== draft.days
    || typeof totalVnd !== 'number'
    || !Number.isSafeInteger(totalVnd)
    || totalVnd < 0
    || status !== 'pending') {
    throw new RentalContractError();
  }

  return {
    requestId,
    tenantId,
    equipmentId,
    days,
    totalVnd,
    status: 'pending',
  };
}

@Injectable({ providedIn: 'root' })
export class RentalRequestsApi {
  private readonly http = inject(HttpClient);

  create(
    context: SessionContext,
    draft: RentalDraft,
    operationId: string,
  ): Observable<RentalReceipt> {
    const url =
      '/api/tenants/' + encodeURIComponent(context.tenantId)
      + '/rental-requests';

    const headers = new HttpHeaders().set(
      'Idempotency-Key',
      operationId,
    );

    return this.http.post<unknown>(
      url,
      { equipmentId: draft.equipmentId, days: draft.days },
      { headers },
    ).pipe(
      map(raw => parseReceipt(raw, context, draft)),
    );
  }
}
```

API contract trong ví dụ yêu cầu backend hỗ trợ **idempotency key**, đảm bảo retry cùng một key cho cùng intent không tạo hai yêu cầu. Nếu backend chưa có cơ chế ấy, frontend không thể tự hứa retry POST là an toàn. Hãy phối hợp backend để định nghĩa thời hạn key, phạm vi tenant/user, cách trả kết quả của request trùng, và cách tra cứu giao dịch sau timeout.

`parseReceipt` kiểm tra đúng tenant, thiết bị, số ngày, trạng thái và tiền không âm. Đây là **runtime contract validation**, khác với `http.post<RentalReceipt>()` vốn chỉ là type assertion lúc compile. Giá trong receipt có thẩm quyền từ backend; client không gửi tổng tiền tự tính làm nguồn quyết định.

## 11. Effect: giữ correlation và concurrency của POST

Khi xử lý **POST tạo yêu cầu**, không dùng `switchMap` chỉ vì luồng có nhiều actions. Nếu user bấm Gửi lần hai, unsubscribe POST đầu **không bảo đảm server chưa tạo yêu cầu**. Ta chặn duplicate ở reducer bằng phase/operation ID, bảo vệ ở backend bằng idempotency key, rồi để Effect xử lý những command đã được chấp nhận.

```ts
// rental-flow.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Store } from '@ngrx/store';
import { concatLatestFrom } from '@ngrx/operators';
import {
  EMPTY,
  catchError,
  defer,
  filter,
  finalize,
  map,
  mergeMap,
  of,
} from 'rxjs';

function isCurrentOperation(
  state: RentalFlowState,
  epoch: number,
  operationId: string,
): boolean {
  return state.context !== null
    && state.epoch === epoch
    && state.phase.kind === 'submitting'
    && state.phase.operationId === operationId;
}

@Injectable()
export class RentalFlowEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(RentalRequestsApi);
  // Chặn hai event trùng operationId khi cùng POST vẫn đang chạy.
  private readonly inFlight = new Set<string>();

  readonly submit$ = createEffect(() =>
    this.actions$.pipe(
      ofType(
        RentalFlowActions.submitRequested,
        RentalFlowActions.retryRequested,
      ),

      // Reducer đã xử lý action trước khi Effect nhận state hiện hành.
      concatLatestFrom(() => this.store.select(selectRentalFlowState)),
      filter(([action, state]) =>
        isCurrentOperation(state, action.epoch, action.operationId)
      ),

      mergeMap(([action, state]) => {
        const phase = state.phase;
        const context = state.context;
        if (phase.kind !== 'submitting' || context === null) {
          return EMPTY;
        }

        const key = action.epoch + ':' + action.operationId;
        if (this.inFlight.has(key)) return EMPTY;
        this.inFlight.add(key);

        // defer bảo đảm lỗi đồng bộ khi tạo API Observable cũng đi qua
        // catchError/finalize và không để key bị mắc mãi trong Set.
        return defer(() => this.api.create(
          context, phase.draft, action.operationId,
        )).pipe(
          map(receipt => RentalFlowActions.submitSucceeded({
            epoch: action.epoch,
            operationId: action.operationId,
            receipt,
          })),
          catchError((error: unknown) => of(
            RentalFlowActions.submitFailed({
              epoch: action.epoch,
              operationId: action.operationId,
              code: error instanceof RentalContractError
                ? 'INVALID_RESPONSE'
                : 'NETWORK_OR_SERVER',
            })
          )),
          finalize(() => { this.inFlight.delete(key); }),
        );
      }),

      // Sau response, scope/operation có thể đã đổi.
      // Không dispatch outcome nhạy cảm thuộc scope cũ.
      concatLatestFrom(() => this.store.select(selectRentalFlowState)),
      filter(([outcome, state]) =>
        isCurrentOperation(
          state,
          outcome.epoch,
          outcome.operationId,
        )
      ),
      map(([outcome]) => outcome),
    ),
  );
}
```

### Vì sao `mergeMap` mà không phải `switchMap` hoặc `exhaustMap` toàn cục?

- Reducer chỉ nhận một `submitting` operation trong một scope; Effect còn dùng **`inFlight`** để từ chối nhiều command cùng `epoch:operationId` khi POST còn đang chạy.
- Sau khi scope A được thay bằng B, POST A vẫn có thể tiếp tục ở server. Effect cho phép **B mở một operation riêng** mà không bắt buộc đợi A kết thúc.
- `mergeMap` cho phép các POST khác scope đang active cùng tồn tại; **outcome filter + reducer guard** chặn A ghi nhầm vào B.
- Dùng một `exhaustMap` toàn cục có thể làm **B bị bỏ** vì A đang pending; dùng `switchMap` có thể unsubscribe A rồi tạo kỳ vọng sai về việc server hủy giao dịch.
- `concatMap` toàn cục tuần tự hóa A/B, cũng có thể trì hoãn ý định mới của scope B vì một POST cũ đang treo.

**Điều kiện để `mergeMap` an toàn trong mô hình này:** action submit/retry phải thực sự đi qua reducer, operation hiện hành có ID khớp, `inFlight` được giải phóng khi API observable kết thúc và backend có idempotency. `Set` là trạng thái điều phối **cục bộ trong Effect**, không phải trạng thái nghiệp vụ hiển thị; nó phải được test ở ranh giới Effect thật. Nếu request không bao giờ kết thúc, cần chính sách timeout/reconciliation riêng. Đây không phải lời khuyên dùng `mergeMap` cho mọi POST.

### Bắt lỗi ở inner để luồng Actions tiếp tục sống

`catchError` nằm trên Observable API của **từng lần submit**, chuyển thành `submitFailed` thay vì giết effect dài hạn. Sau một lỗi, `retryRequested` vẫn có thể được xử lý. Nếu đặt `catchError` ở ngoài toàn bộ pipeline và trả `EMPTY`, Effect có nguy cơ hoàn tất và không nhận command tiếp theo.

### Hai lớp bảo vệ cho outcome cũ

Effect kiểm tra scope/operation **trước khi dispatch outcome**. Reducer lại kiểm tra **khi action được reduce**. Cả hai hữu ích:

1. Không cần phát một action chứa receipt cũ vào Store/DevTools sau logout nếu scope đã đổi.
2. Nếu outcome vẫn được dispatch từ một nguồn khác hoặc có race giữa hai bước, reducer không được commit sai.

Đừng dùng `epoch` client để thay thế kiểm tra quyền server. Một request POST đã tới backend có thể tạo giao dịch dù client đã logout hoặc unsubscribe; cần API reconciliation/idempotency khi user quay lại.

## 12. Registration và DI: một effect instance, một nguồn state

Với standalone Angular, một cấu hình root tối thiểu để chạy bài:

```ts
// app.config.ts — minh họa providers
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ rentalFlow: rentalFlowReducer }),
    provideEffects(RentalFlowEffects),
  ],
};
```

Trong dự án lớn, nếu đã có root Store, feature có thể đăng ký qua `provideState` và `provideEffects` ở ranh giới phù hợp; không đăng ký cùng feature state nhiều lần hoặc tạo hai Effects instances vô tình phát hai POST.

**Khác với ComponentStore:** NgRx Store/Effects ở đây thường là một nguồn state/action-centric dùng chung theo phạm vi DI đã cấu hình. Angular component chỉ dispatch event và đọc selectors; không giữ thêm bản sao mutable của toàn `RentalFlowState`.

## 13. Component OnPush: event → action, selector → view

```ts
// operation-id.factory.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class OperationIdFactory {
  next(): string {
    // Cần runtime hỗ trợ Web Crypto / secure context.
    return crypto.randomUUID();
  }
}
```

Nếu dự án có SSR hoặc môi trường không hỗ trợ `crypto.randomUUID()`, thay implementation factory phù hợp và test nó ở lớp riêng. **Không dùng `Date.now()` đơn lẻ** làm idempotency key của giao dịch thật.

```ts
// rental-flow.component.ts
import { AsyncPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';

@Component({
  selector: 'app-rental-flow',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm$ | async; as vm) {
      <section>
        @if (vm.kind === 'editing' && vm.draft; as draft) {
          <label for="equipment">Mã thiết bị</label>
          <input
            #equipment id="equipment"
            [value]="draft.equipmentId ?? ''"
            (change)="changeDraft(equipment.value, draft.days)"
          />

          <label for="days">Số ngày</label>
          <input #days id="days" type="number" min="1" max="30"
            [value]="draft.days"
            (change)="changeDraft(draft.equipmentId, +days.value)"
          />

          @if (vm.validationError; as problem) {
            <p role="status">Dữ liệu chưa hợp lệ: {{ problem }}</p>
          }
          <button type="button"
            [disabled]="!vm.canSubmit"
            (click)="submit(vm)">Gửi yêu cầu</button>
        }

        @if (vm.busy) {
          <p role="status">Đang gửi yêu cầu...</p>
        }

        @if (vm.kind === 'failed') {
          <p role="alert">{{ vm.errorMessage }}</p>
          <button type="button"
            [disabled]="!vm.canRetry"
            (click)="retry(vm)">Thử lại</button>
          <button type="button" (click)="startAnother()">
            Tạo ý định mới
          </button>
        }

        @if (vm.receipt; as receipt) {
          <p>
            Đã gửi {{ receipt.requestId }};
            trạng thái: chờ duyệt;
            tổng: {{ receipt.totalVnd }} VND.
          </p>
          <button type="button" (click)="startAnother()">
            Tạo yêu cầu khác
          </button>
        }
      </section>
    }
  `,
})
export class RentalFlowComponent {
  private readonly store = inject(Store);
  private readonly operationIds = inject(OperationIdFactory);

  readonly vm$ = this.store.select(selectRentalFlowVm);

  changeDraft(equipmentId: string | null, days: number): void {
    this.store.dispatch(RentalFlowActions.draftChanged({
      draft: { equipmentId, days },
    }));
  }

  submit(vm: RentalFlowVm): void {
    if (!vm.canSubmit || vm.scopeEpoch === null) return;

    this.store.dispatch(RentalFlowActions.submitRequested({
      epoch: vm.scopeEpoch,
      operationId: this.operationIds.next(),
    }));
  }

  retry(vm: RentalFlowVm): void {
    if (!vm.canRetry
      || vm.scopeEpoch === null
      || vm.operationId === null) return;

    this.store.dispatch(RentalFlowActions.retryRequested({
      epoch: vm.scopeEpoch,
      operationId: vm.operationId, // Không tạo key mới.
    }));
  }

  startAnother(): void {
    this.store.dispatch(RentalFlowActions.startAnother());
  }
}
```

Component đọc **một `vm$`** qua `AsyncPipe`; `OnPush` nhận emission mới từ Store selector và view được đánh dấu cần kiểm tra. Event handlers dispatch Actions, không tự gọi POST hoặc cập nhật `phase` trực tiếp. Auth/session adapter bên ngoài là nơi phát `sessionChanged` sau xác minh.

**Đoạn template dùng Angular block syntax `@if/@else` theo phiên bản hỗ trợ**; khi đưa vào dự án thực phải kiểm tra cú pháp template compiler, imports và control bindings. Dù đổi sang Signals bằng `Store.selectSignal` (nếu NgRx version hỗ trợ), **nguồn state vẫn là NgRx Store**, không cần tạo một store writable thứ hai.

## 14. Chiến lược test: đi từ phép tính thuần đến full workflow

Trước khi viết assertion, chia yêu cầu thành các tầng:

| Tầng | Công cụ | Điều nó chứng minh | Điều nó không chứng minh |
|---|---|---|---|
| Domain validation | Unit test thường | Draft hợp lệ/không hợp lệ | Reducer dùng validator đúng |
| Reducer | `rentalFlowReducer(state,action)` | Bảng chuyển trạng thái, guard, bất biến | HTTP hoặc Actions pipeline |
| Selector projector | `selectRentalFlowVm.projector` | VM đúng theo phase/context/epoch | Feature key và memoization |
| Full selector | `selectRentalFlowVm(root)` | Wiring các input selectors | Component dùng selector đúng |
| Effect isolated | `provideMockActions`, `provideMockStore` | Command → API call → outcome, lỗi/correlation | Reducer thật chặn duplicate |
| Store + Effect | `provideStore`, `provideEffects` + API fake | Chuỗi action/reducer/effect/selector thật | URL, JSON parser, HTTP headers |
| HTTP adapter | `HttpTestingController` | Method, URL, body, key, parse/error | Backend đã thực hiện giao dịch/quyền |
| Full client integration | Store + Effect + HTTP testing | Chuỗi từ command tới response và VM | Backend production |
| UI wiring | MockStore + TestBed/OnPush | Template, click, action payload | Reducer và API thật |
| UI integration | TestBed + Store/Effects | Người dùng nhìn đúng chuỗi state | Hệ thống ngoài client |

**Ít nhất một integration test phải dùng reducer và Effects thật.** Nếu chỉ `overrideSelector` để bắt UI ở phase `submitted`, cả test đều có thể xanh ngay cả khi action `submitSucceeded` không bao giờ được dispatch hoặc reducer thực tế không chuyển phase.

### Kịch bản phải có từ trước khi code

```text
Scenario H: epoch 7, E-14 x 3 ngày, intent-700
  editing → submitting → submitted R-700 (pending)

Scenario V: draft.days = 0
  editing → submitRequested → editing; API calls = 0

Scenario D: hai submit khác ID khi request đầu pending
  submitting(intent-700) vẫn là submitting(intent-700); API calls = 1

Scenario R: lỗi HTTP/timeout của intent-700
  failed(intent-700) → retry(intent-700) → submitted R-700

Scenario S: epoch 7/T-10 pending → epoch 8/T-20
  outcome từ T-10 đến muộn không ảnh hưởng T-20
```

## 15. Fixtures chung và dữ liệu độc lập

Đặt fixtures trong **test file của bài** (hoặc test utilities của dự án, nếu được phép ở quy trình triển khai thật), không phụ thuộc database, network hoặc đồng hồ thực.

```ts
// rental-flow.fixtures.ts — dữ liệu chỉ dùng trong tests
export const sessionA: SessionContext = {
  userId: 'U-01',
  tenantId: 'T-10',
};

export const sessionB: SessionContext = {
  userId: 'U-02',
  tenantId: 'T-20',
};

export const draftA: RentalDraft = {
  equipmentId: 'E-14',
  days: 3,
};

export const draftB: RentalDraft = {
  equipmentId: 'E-42',
  days: 2,
};

export const receiptA: RentalReceipt = {
  requestId: 'R-700',
  tenantId: 'T-10',
  equipmentId: 'E-14',
  days: 3,
  totalVnd: 180000,
  status: 'pending',
};

export const receiptB: RentalReceipt = {
  requestId: 'R-800',
  tenantId: 'T-20',
  equipmentId: 'E-42',
  days: 2,
  totalVnd: 170000,
  status: 'pending',
};

export function editingA(): RentalFlowState {
  return {
    epoch: 7,
    context: sessionA,
    phase: { kind: 'editing', draft: draftA },
  };
}

export function submittingA(): RentalFlowState {
  return {
    epoch: 7,
    context: sessionA,
    phase: {
      kind: 'submitting',
      draft: draftA,
      operationId: 'intent-700',
    },
  };
}

export function failedA(): RentalFlowState {
  return {
    epoch: 7,
    context: sessionA,
    phase: {
      kind: 'failed',
      draft: draftA,
      operationId: 'intent-700',
      code: 'NETWORK_OR_SERVER',
    },
  };
}
```

Giá trị **180.000 = 60.000 × 3** và **170.000 = 85.000 × 2** chỉ giúp người học kiểm tra tính nhất quán của fixtures. Trong phần mềm thật, **server là nguồn trả receipt và tổng giá**; test không được giả lập client là bên quyết định giá đã được tính đúng.

## 16. Unit test validation: biên hợp lệ và không hợp lệ

```ts
describe('validateDraft', () => {
  it('cho phép E-14 thuê 3 ngày', () => {
    expect(validateDraft(draftA)).toBeNull();
  });

  it('từ chối thiếu mã thiết bị', () => {
    expect(validateDraft({
      equipmentId: null,
      days: 3,
    })).toBe('MISSING_EQUIPMENT');
    expect(validateDraft({
      equipmentId: '   ',
      days: 3,
    })).toBe('MISSING_EQUIPMENT');
  });

  it('từ chối số ngày 0, âm, phân số và quá 30', () => {
    for (const days of [0, -1, 2.5, 31, Number.NaN]) {
      expect(validateDraft({
        equipmentId: 'E-14',
        days,
      })).toBe('INVALID_DAYS');
    }
  });

  it('cho phép biên 1 và 30 ngày', () => {
    expect(validateDraft({
      equipmentId: 'E-14',
      days: 1,
    })).toBeNull();
    expect(validateDraft({
      equipmentId: 'E-14',
      days: 30,
    })).toBeNull();
  });
});
```

Unit test này chứng minh **validation function**, không chứng minh reducer đã thật sự gọi `validateDraft`. Vì vậy cần một test reducer kiểm tra action `submitRequested` với draft sai không được vào `submitting`.

## 17. Reducer test: chuỗi thành công từ trạng thái ban đầu

```ts
// rental-flow.reducer.spec.ts
describe('rentalFlowReducer — happy path', () => {
  it('idle → editing → submitting → submitted', () => {
    let state = initialRentalFlowState;
    expect(state.phase.kind).toBe('idle');

    state = rentalFlowReducer(
      state,
      RentalFlowActions.sessionChanged({
        epoch: 7,
        context: sessionA,
      }),
    );
    expect(state.epoch).toBe(7);
    expect(state.context).toEqual(sessionA);
    expect(state.phase).toEqual({
      kind: 'editing',
      draft: emptyDraft,
    });

    state = rentalFlowReducer(
      state,
      RentalFlowActions.draftChanged({ draft: draftA }),
    );
    expect(state.phase).toEqual({
      kind: 'editing',
      draft: draftA,
    });

    state = rentalFlowReducer(
      state,
      RentalFlowActions.submitRequested({
        epoch: 7,
        operationId: 'intent-700',
      }),
    );
    expect(state.phase).toEqual({
      kind: 'submitting',
      draft: draftA,
      operationId: 'intent-700',
    });

    state = rentalFlowReducer(
      state,
      RentalFlowActions.submitSucceeded({
        epoch: 7,
        operationId: 'intent-700',
        receipt: receiptA,
      }),
    );

    expect(state.phase).toEqual({
      kind: 'submitted',
      receipt: receiptA,
      operationId: 'intent-700',
    });
    expect(state.context).toBe(sessionA);
  });

  it('không thể submit lần nữa sau submitted', () => {
    const submitted = rentalFlowReducer(
      submittingA(),
      RentalFlowActions.submitSucceeded({
        epoch: 7,
        operationId: 'intent-700',
        receipt: receiptA,
      }),
    );

    const ignored = rentalFlowReducer(
      submitted,
      RentalFlowActions.submitRequested({
        epoch: 7,
        operationId: 'intent-701',
      }),
    );
    expect(ignored).toBe(submitted);

    const another = rentalFlowReducer(
      submitted,
      RentalFlowActions.startAnother(),
    );
    expect(another.phase).toEqual({
      kind: 'editing',
      draft: emptyDraft,
    });
  });
});
```

**Điểm khác với test một action đơn:** Một chuỗi mô phỏng đầy đủ bước trước tạo ra state cho bước sau. Nếu action `submitSucceeded` chỉ thành công khi state đã ở `submitting` với ID đúng, test dùng thẳng initial state rồi dispatch `submitSucceeded` phải **bị từ chối**, không coi đó là lỗi.

## 18. Reducer test: chặn draft sai và double-click

```ts
describe('rentalFlowReducer — invalid events', () => {
  it('draft.days=0 không chuyển sang submitting', () => {
    const invalid: RentalFlowState = {
      ...editingA(),
      phase: {
        kind: 'editing',
        draft: { equipmentId: 'E-14', days: 0 },
      },
    };

    const after = rentalFlowReducer(
      invalid,
      RentalFlowActions.submitRequested({
        epoch: 7,
        operationId: 'intent-700',
      }),
    );
    expect(after).toBe(invalid);
    expect(after.phase.kind).toBe('editing');
  });

  it('bỏ submit trùng trong cùng operation đang pending', () => {
    const first = rentalFlowReducer(
      editingA(),
      RentalFlowActions.submitRequested({
        epoch: 7,
        operationId: 'intent-700',
      }),
    );
    expect(first.phase.kind).toBe('submitting');

    const second = rentalFlowReducer(
      first,
      RentalFlowActions.submitRequested({
        epoch: 7,
        operationId: 'intent-701',
      }),
    );
    expect(second).toBe(first);
  });

  it('không đổi draft khi đang gửi', () => {
    const before = submittingA();
    const after = rentalFlowReducer(
      before,
      RentalFlowActions.draftChanged({ draft: draftB }),
    );
    expect(after).toBe(before);
  });

  it('submit từ idle và sai epoch đều bị bỏ', () => {
    const action = RentalFlowActions.submitRequested({
      epoch: 7,
      operationId: 'intent-700',
    });

    expect(rentalFlowReducer(initialRentalFlowState, action))
      .toBe(initialRentalFlowState);
    expect(rentalFlowReducer(editingA(), {
      ...action,
      epoch: 6,
    })).toEqual(editingA());
  });
});
```

**Reducer test chặn double-click chưa chứng minh số POST bằng một.** Nếu Effect vẫn lắng nghe cả hai action mà không kiểm tra state đã chấp nhận command nào, nó vẫn có thể mở hai HTTP request. Test phải kiểm tra **real Store + Effect** ở mục 23.

## 19. Reducer test: lỗi, retry cùng key và kết quả đến muộn

```ts
describe('rentalFlowReducer — error and retry', () => {
  it('failed giữ draft và idempotency key cho retry', () => {
    const failed = rentalFlowReducer(
      submittingA(),
      RentalFlowActions.submitFailed({
        epoch: 7,
        operationId: 'intent-700',
        code: 'NETWORK_OR_SERVER',
      }),
    );

    expect(failed.phase).toEqual({
      kind: 'failed',
      draft: draftA,
      operationId: 'intent-700',
      code: 'NETWORK_OR_SERVER',
    });

    // Thử đổi sang key mới không phải retry hợp lệ.
    const wrongRetry = rentalFlowReducer(
      failed,
      RentalFlowActions.retryRequested({
        epoch: 7,
        operationId: 'intent-999',
      }),
    );
    expect(wrongRetry).toBe(failed);

    const retried = rentalFlowReducer(
      failed,
      RentalFlowActions.retryRequested({
        epoch: 7,
        operationId: 'intent-700',
      }),
    );
    expect(retried.phase).toEqual({
      kind: 'submitting',
      draft: draftA,
      operationId: 'intent-700',
    });
  });

  it('bỏ outcome sai operationId', () => {
    const before = submittingA();
    const after = rentalFlowReducer(
      before,
      RentalFlowActions.submitSucceeded({
        epoch: 7,
        operationId: 'intent-OLD',
        receipt: receiptA,
      }),
    );
    expect(after).toBe(before);
  });

  it('receipt sai tenant không trở thành submitted', () => {
    const forged = {
      ...receiptA,
      tenantId: 'T-20',
    };

    const after = rentalFlowReducer(
      submittingA(),
      RentalFlowActions.submitSucceeded({
        epoch: 7,
        operationId: 'intent-700',
        receipt: forged,
      }),
    );
    expect(after.phase.kind).toBe('failed');
    if (after.phase.kind === 'failed') {
      expect(after.phase.code).toBe('INVALID_RESPONSE');
    }
  });
});
```

Test `receipt sai tenant` đặt một **outcome chủ động giả** vào reducer; ở luồng HTTP bình thường, API parser cũng phải từ chối JSON sai. Hai test thuộc **hai ranh giới khác nhau**: decoder server response và state reducer.

## 20. Reducer test: đổi user/tenant khi POST đang chờ

Đây là test chống lỗi **stale response** không thể bỏ khi một feature giữ dữ liệu nhiều người dùng.

```ts
describe('rentalFlowReducer — scope isolation', () => {
  it('reset khi chuyển tenant, bỏ outcome thuộc epoch cũ', () => {
    const pendingA = submittingA();

    const switched = rentalFlowReducer(
      pendingA,
      RentalFlowActions.sessionChanged({
        epoch: 8,
        context: sessionB,
      }),
    );
    expect(switched.epoch).toBe(8);
    expect(switched.context).toBe(sessionB);
    expect(switched.phase).toEqual({
      kind: 'editing',
      draft: emptyDraft,
    });

    const lateA = rentalFlowReducer(
      switched,
      RentalFlowActions.submitSucceeded({
        epoch: 7,
        operationId: 'intent-700',
        receipt: receiptA,
      }),
    );
    expect(lateA).toBe(switched);

    // Quay lại tenant A vẫn phải là epoch MỚI.
    const backToA = rentalFlowReducer(
      switched,
      RentalFlowActions.sessionChanged({
        epoch: 9,
        context: sessionA,
      }),
    );
    const lateAgain = rentalFlowReducer(
      backToA,
      RentalFlowActions.submitSucceeded({
        epoch: 7,
        operationId: 'intent-700',
        receipt: receiptA,
      }),
    );
    expect(lateAgain).toBe(backToA);
  });

  it('logout đưa phase về idle và chặn retry cũ', () => {
    const signedOut = rentalFlowReducer(
      failedA(),
      RentalFlowActions.sessionChanged({
        epoch: 8,
        context: null,
      }),
    );
    expect(signedOut.phase).toEqual({ kind: 'idle' });
    expect(signedOut.context).toBeNull();

    const after = rentalFlowReducer(
      signedOut,
      RentalFlowActions.retryRequested({
        epoch: 7,
        operationId: 'intent-700',
      }),
    );
    expect(after).toBe(signedOut);
  });

  it('không quay lui epoch theo một event trễ', () => {
    const current = editingA();
    const outdated = rentalFlowReducer(
      current,
      RentalFlowActions.sessionChanged({
        epoch: 6,
        context: sessionB,
      }),
    );
    expect(outdated).toBe(current);
  });
});
```

**Ý nghĩa chính:** `sessionChanged` reset state với epoch tăng, không chỉ `userId`. Nếu user U-01 đăng xuất rồi đăng nhập lại cùng `tenantId`, kết quả từ phiên cũ vẫn phải bị loại. Test này **không tự chứng minh** backend đã hủy POST A; nó chỉ xác minh frontend không commit receipt sai scope.

## 21. Test selector projector và tổ hợp VM

Sau khi reducer đúng, xác minh các state được chuyển thành những điều UI cần. Vì `selectRentalFlowVm` dùng ba input selectors theo thứ tự `phase`, `context`, `epoch`, projector test gọi đúng ba arguments ấy.

```ts
describe('selectRentalFlowVm projector', () => {
  it('editing hợp lệ cho phép submit, chưa có receipt', () => {
    const vm = selectRentalFlowVm.projector(
      { kind: 'editing', draft: draftA },
      sessionA,
      7,
    );
    expect(vm.kind).toBe('editing');
    expect(vm.canSubmit).toBeTrue();
    expect(vm.canRetry).toBeFalse();
    expect(vm.busy).toBeFalse();
    expect(vm.receipt).toBeNull();
    expect(vm.scopeEpoch).toBe(7);
  });

  it('submitting khóa nút Gửi nhưng chưa coi là thành công', () => {
    const vm = selectRentalFlowVm.projector(
      {
        kind: 'submitting',
        draft: draftA,
        operationId: 'intent-700',
      },
      sessionA,
      7,
    );
    expect(vm.busy).toBeTrue();
    expect(vm.canSubmit).toBeFalse();
    expect(vm.receipt).toBeNull();
    expect(vm.errorMessage).toBeNull();
  });

  it('failed chỉ cho retry và dùng operation ID cũ', () => {
    const vm = selectRentalFlowVm.projector(
      failedA().phase,
      sessionA,
      7,
    );
    expect(vm.kind).toBe('failed');
    expect(vm.canRetry).toBeTrue();
    expect(vm.canSubmit).toBeFalse();
    expect(vm.operationId).toBe('intent-700');
    expect(vm.errorMessage).toContain('thử lại');
  });

  it('submitted chỉ hiện receipt pending từ backend', () => {
    const vm = selectRentalFlowVm.projector(
      {
        kind: 'submitted',
        operationId: 'intent-700',
        receipt: receiptA,
      },
      sessionA,
      7,
    );
    expect(vm.receipt?.requestId).toBe('R-700');
    expect(vm.receipt?.totalVnd).toBe(180000);
    expect(vm.receipt?.status).toBe('pending');
    expect(vm.canSubmit).toBeFalse();
    expect(vm.canStartAnother).toBeTrue();
  });

  it('idle sau logout không có quyền submit', () => {
    const vm = selectRentalFlowVm.projector(
      { kind: 'idle' },
      null,
      8,
    );
    expect(vm.scopeEpoch).toBeNull();
    expect(vm.draft).toBeNull();
    expect(vm.canSubmit).toBeFalse();
    expect(vm.canRetry).toBeFalse();
  });
});
```

### Test full selector với root state thật

```ts
describe('selectRentalFlowVm composition', () => {
  it('lấy đúng phase/context/epoch từ feature key', () => {
    const root = { rentalFlow: submittingA() };
    const vm = selectRentalFlowVm(root);

    expect(vm.kind).toBe('submitting');
    expect(vm.scopeEpoch).toBe(7);
    expect(vm.operationId).toBe('intent-700');
    expect(vm.draft).toEqual(draftA);
  });

  it('memoize khi những input selectors không đổi', () => {
    const state = editingA();
    const root1 = {
      rentalFlow: state,
      preferences: { theme: 'light' as const },
    };
    const root2 = {
      ...root1,
      preferences: { theme: 'dark' as const },
    };

    const first = selectRentalFlowVm(root1);
    const second = selectRentalFlowVm(root2);

    expect(second).toBe(first);
  });
});
```

Projector test kiểm tra **công thức VM**. Full selector test bắt lỗi tên key `rentalFlow`, thứ tự input và memoization. Không tạo một `MockStore` chỉ để kiểm tra projector thuần, vì điều đó làm test chậm và che nguồn lỗi.

## 22. Isolated Effect tests với `provideMockActions`

Ở tầng này ta **không chạy reducer thật**. Cần cung cấp `MockStore` trong trạng thái `submitting` để giả lập điều kiện reducer đã chấp nhận command; sau đó kiểm tra Effect gọi API với đúng context/draft/key và phát action nào.

```ts
// rental-flow.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { provideMockStore } from '@ngrx/store/testing';
import { provideMockActions } from '@ngrx/effects/testing';
import { Subject, of, throwError } from 'rxjs';

describe('RentalFlowEffects isolated', () => {
  let actions$: Subject<Action>;
  let effects: RentalFlowEffects;
  let api: jasmine.SpyObj<RentalRequestsApi>;

  beforeEach(() => {
    actions$ = new Subject<Action>();
    api = jasmine.createSpyObj<RentalRequestsApi>(
      'RentalRequestsApi',
      ['create'],
    );

    TestBed.configureTestingModule({
      providers: [
        RentalFlowEffects,
        provideMockActions(() => actions$),
        provideMockStore({
          initialState: { rentalFlow: submittingA() },
        }),
        { provide: RentalRequestsApi, useValue: api },
      ],
    });

    effects = TestBed.inject(RentalFlowEffects);
  });

  afterEach(() => {
    actions$.complete();
  });

  it('submit -> API -> submitSucceeded với cùng epoch/key', () => {
    api.create.and.returnValue(of(receiptA));
    const emitted: Action[] = [];
    const subscription = effects.submit$.subscribe(action => {
      emitted.push(action);
    });

    actions$.next(RentalFlowActions.submitRequested({
      epoch: 7,
      operationId: 'intent-700',
    }));

    expect(api.create).toHaveBeenCalledOnceWith(
      sessionA,
      draftA,
      'intent-700',
    );
    expect(emitted).toEqual([
      RentalFlowActions.submitSucceeded({
        epoch: 7,
        operationId: 'intent-700',
        receipt: receiptA,
      }),
    ]);

    subscription.unsubscribe();
  });

  it('HTTP lỗi -> submitFailed, không ném error ra effect', () => {
    api.create.and.returnValue(
      throwError(() => new Error('timeout')),
    );
    const emitted: Action[] = [];
    const subscription = effects.submit$.subscribe(action => {
      emitted.push(action);
    });

    actions$.next(RentalFlowActions.submitRequested({
      epoch: 7,
      operationId: 'intent-700',
    }));

    expect(emitted).toEqual([
      RentalFlowActions.submitFailed({
        epoch: 7,
        operationId: 'intent-700',
        code: 'NETWORK_OR_SERVER',
      }),
    ]);
    subscription.unsubscribe();
  });

  it('không gọi API nếu mock state chưa nhận operation ID', () => {
    api.create.and.returnValue(of(receiptA));
    const emitted: Action[] = [];
    const subscription = effects.submit$.subscribe(a => emitted.push(a));

    actions$.next(RentalFlowActions.submitRequested({
      epoch: 7,
      operationId: 'intent-WRONG',
    }));

    expect(api.create).not.toHaveBeenCalled();
    expect(emitted).toEqual([]);
    subscription.unsubscribe();
  });
});
```

**Cạm bẫy của MockStore:** `actions$.next(...)` ở test này không thật sự chạy reducer. Vì thế MockStore vẫn là `submittingA()` cho đến khi test tự đổi state. Không thể dựa vào test này để kết luận **hai lần bấm Gửi** chỉ gây một POST: vì mock không áp dụng transition, nó có thể chấp nhận hai actions cùng ID theo một trạng thái đóng băng. Kiểm tra duplicate phải dùng **reducer thật + Effect thật**.

`provideMockActions` giúp mock Actions stream, còn `provideMockStore` tạo Store state/selector giả. Đây là lựa chọn tốt để thử **mapping/error** của Effect trong cô lập, không phải một môi trường nghiệp vụ “tự động giống production”.

## 23. Real Store + Effect test: double-click chỉ một POST

Đây là test quan trọng vượt ra khỏi các unit tests riêng rẽ. Ta đăng ký **reducer và Effect thật**, chỉ fake API:

```ts
// rental-flow.integration.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideStore, Store } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { Subject } from 'rxjs';

describe('RentalFlow integration — real Store and Effects', () => {
  let store: Store;
  let api: jasmine.SpyObj<RentalRequestsApi>;

  beforeEach(() => {
    api = jasmine.createSpyObj<RentalRequestsApi>(
      'RentalRequestsApi',
      ['create'],
    );

    TestBed.configureTestingModule({
      providers: [
        provideStore({ rentalFlow: rentalFlowReducer }),
        provideEffects(RentalFlowEffects),
        { provide: RentalRequestsApi, useValue: api },
      ],
    });

    store = TestBed.inject(Store);
  });

  it('một intent pending: hai submit, chỉ một API call', () => {
    const pending = new Subject<RentalReceipt>();
    api.create.and.returnValue(pending.asObservable());

    let latest!: RentalFlowVm;
    const subscription = store.select(selectRentalFlowVm)
      .subscribe(vm => { latest = vm; });

    store.dispatch(RentalFlowActions.sessionChanged({
      epoch: 7, context: sessionA,
    }));
    store.dispatch(RentalFlowActions.draftChanged({
      draft: draftA,
    }));
    expect(latest.canSubmit).toBeTrue();

    store.dispatch(RentalFlowActions.submitRequested({
      epoch: 7, operationId: 'intent-700',
    }));
    expect(latest.kind).toBe('submitting');
    expect(latest.busy).toBeTrue();
    expect(api.create).toHaveBeenCalledOnceWith(
      sessionA, draftA, 'intent-700',
    );

    // Cùng ID lặp lại cũng phải bị chặn tại Effect.
    store.dispatch(RentalFlowActions.submitRequested({
      epoch: 7, operationId: 'intent-700',
    }));
    store.dispatch(RentalFlowActions.submitRequested({
      epoch: 7, operationId: 'intent-701',
    }));
    expect(api.create.calls.count()).toBe(1);
    expect(latest.operationId).toBe('intent-700');

    pending.next(receiptA);
    pending.complete();

    expect(latest.kind).toBe('submitted');
    expect(latest.receipt?.requestId).toBe('R-700');
    expect(latest.receipt?.status).toBe('pending');
    expect(latest.busy).toBeFalse();

    subscription.unsubscribe();
  });
});
```

### Tại sao test này mạnh hơn test reducer và Effect riêng?

Test thực sự dispatch hai `submitRequested` qua **Actions/Reducer/Effects cùng tồn tại**. Reducer chấp nhận operation đầu, từ chối operation thứ hai; Effect kiểm tra operation hiện hành trước khi gọi API. Assertion `api.create.calls.count() === 1` chứng minh không phát POST đôi **ở client** trong ca này.

Nó vẫn không chứng minh backend đã tạo chính xác một bản ghi trên mọi retry/timeout. Điều đó phụ thuộc **idempotency key server-side** và cần backend contract/integration tests.

### Test từ UI draft sai đến Effect: không mở POST

```ts
it('người dùng nhập days=0 thì reducer và Effect đều không gửi', () => {
  let latest!: RentalFlowVm;
  const subscription = store.select(selectRentalFlowVm)
    .subscribe(vm => { latest = vm; });

  store.dispatch(RentalFlowActions.sessionChanged({
    epoch: 7, context: sessionA,
  }));
  store.dispatch(RentalFlowActions.draftChanged({
    draft: { equipmentId: 'E-14', days: 0 },
  }));
  expect(latest.validationError).toBe('INVALID_DAYS');
  expect(latest.canSubmit).toBeFalse();

  // Một caller khác vẫn có thể dispatch thẳng action;
  // reducer/effect phải tự giữ invariant, không chỉ khóa button.
  store.dispatch(RentalFlowActions.submitRequested({
    epoch: 7, operationId: 'intent-700',
  }));

  expect(latest.kind).toBe('editing');
  expect(api.create).not.toHaveBeenCalled();
  subscription.unsubscribe();
});
```

Test này nằm trong `describe` ở mục 23. Nó kiểm tra cả **validation → reducer gating → Effect không phát request**, kể cả khi action đã được dispatch trực tiếp. Khóa nút trong template là UX, không phải lớp bảo vệ duy nhất.

## 24. Real Store + Effect test: lỗi rồi retry giữ cùng ID

Ở đây hai lần gọi API là **hai lần thử của cùng một intent**, không phải hai yêu cầu thuê khác nhau.

```ts
it('failed → retry cùng operationId → submitted', () => {
  api.create.and.returnValues(
    throwError(() => new Error('connection timeout')),
    of(receiptA),
  );

  let latest!: RentalFlowVm;
  const subscription = store.select(selectRentalFlowVm)
    .subscribe(vm => { latest = vm; });

  store.dispatch(RentalFlowActions.sessionChanged({
    epoch: 7, context: sessionA,
  }));
  store.dispatch(RentalFlowActions.draftChanged({ draft: draftA }));
  store.dispatch(RentalFlowActions.submitRequested({
    epoch: 7, operationId: 'intent-700',
  }));

  expect(latest.kind).toBe('failed');
  expect(latest.canRetry).toBeTrue();
  expect(latest.operationId).toBe('intent-700');
  expect(latest.errorMessage).toContain('thử lại');

  store.dispatch(RentalFlowActions.retryRequested({
    epoch: 7, operationId: 'intent-700',
  }));

  expect(api.create.calls.count()).toBe(2);
  const firstArgs = api.create.calls.argsFor(0);
  const secondArgs = api.create.calls.argsFor(1);
  expect(firstArgs[2]).toBe('intent-700');
  expect(secondArgs[2]).toBe('intent-700');
  expect(firstArgs[1]).toEqual(draftA);
  expect(secondArgs[1]).toEqual(draftA);

  expect(latest.kind).toBe('submitted');
  expect(latest.receipt?.requestId).toBe('R-700');
  subscription.unsubscribe();
});
```

Đây là test integration nằm **trong `describe` và setup ở mục 23**. Import `of/throwError` từ `rxjs` khi dùng file test này. Nếu chuyển retry sang operation ID mới một cách vô tình, assertion so `argsFor(0)[2]` với `argsFor(1)[2]` sẽ bắt được.

**Về nghiệp vụ:** Một lỗi timeout có thể xảy ra *sau khi backend đã tạo R-700*. Test giả lập API retry trả cùng receipt; backend thực tế **phải** định nghĩa idempotency đủ mạnh mới đảm bảo điều đó.

### Kiểm thử nhấn Retry hai lần cùng key khi lần retry đang chạy

```ts
it('retry double-click không mở hai POST trong cùng lượt retry', () => {
  const pendingRetry = new Subject<RentalReceipt>();
  api.create.and.returnValues(
    throwError(() => new Error('timeout')),
    pendingRetry.asObservable(),
  );

  let latest!: RentalFlowVm;
  const subscription = store.select(selectRentalFlowVm)
    .subscribe(vm => { latest = vm; });

  store.dispatch(RentalFlowActions.sessionChanged({
    epoch: 7, context: sessionA,
  }));
  store.dispatch(RentalFlowActions.draftChanged({ draft: draftA }));
  store.dispatch(RentalFlowActions.submitRequested({
    epoch: 7, operationId: 'intent-700',
  }));
  expect(latest.kind).toBe('failed');

  const retry = RentalFlowActions.retryRequested({
    epoch: 7, operationId: 'intent-700',
  });
  store.dispatch(retry);
  store.dispatch(retry); // Cùng ID nhưng API vẫn pending.

  expect(latest.kind).toBe('submitting');
  expect(api.create.calls.count()).toBe(2); // 1 submit + 1 retry.
  expect(api.create.calls.argsFor(0)[2]).toBe('intent-700');
  expect(api.create.calls.argsFor(1)[2]).toBe('intent-700');

  pendingRetry.next(receiptA);
  pendingRetry.complete();
  expect(latest.kind).toBe('submitted');
  subscription.unsubscribe();
});
```

Nếu Effect chỉ kiểm tra `phase.kind === 'submitting'` và cùng operation ID mà **không có in-flight gate**, action Retry thứ hai vẫn có thể qua filter vì reducer giữ state `submitting` có cùng key; khi đó client tạo POST thứ ba. Đây là lý do **hợp đồng “một lần thử đang chạy” phải được test xuyên reducer + Effect**, không thể chỉ suy từ từng unit test.

## 25. Real Store + Effect test: hai scope có POST cùng pending

Một `exhaustMap` toàn cục dễ bỏ lỡ command của tenant B khi tenant A còn pending. Test dưới đây nhằm chứng minh **B không bị khóa bởi A**, đồng thời B không nhìn thấy kết quả cũ.

```ts
it('scope B được gửi khi POST A còn pending; outcome A bị bỏ', () => {
  const pendingA = new Subject<RentalReceipt>();
  const pendingB = new Subject<RentalReceipt>();
  api.create.and.returnValues(
    pendingA.asObservable(),
    pendingB.asObservable(),
  );

  let latest!: RentalFlowVm;
  const subscription = store.select(selectRentalFlowVm)
    .subscribe(vm => { latest = vm; });

  store.dispatch(RentalFlowActions.sessionChanged({
    epoch: 7, context: sessionA,
  }));
  store.dispatch(RentalFlowActions.draftChanged({ draft: draftA }));
  store.dispatch(RentalFlowActions.submitRequested({
    epoch: 7, operationId: 'intent-700',
  }));
  expect(api.create.calls.count()).toBe(1);

  store.dispatch(RentalFlowActions.sessionChanged({
    epoch: 8, context: sessionB,
  }));
  expect(latest.kind).toBe('editing');
  expect(latest.scopeEpoch).toBe(8);
  expect(latest.receipt).toBeNull();

  store.dispatch(RentalFlowActions.draftChanged({ draft: draftB }));
  store.dispatch(RentalFlowActions.submitRequested({
    epoch: 8, operationId: 'intent-800',
  }));
  expect(api.create.calls.count()).toBe(2);
  expect(latest.kind).toBe('submitting');
  expect(latest.operationId).toBe('intent-800');

  // A hoàn tất trễ; Effect filter chặn outcome cũ.
  pendingA.next(receiptA);
  pendingA.complete();
  expect(latest.kind).toBe('submitting');
  expect(latest.scopeEpoch).toBe(8);
  expect(latest.operationId).toBe('intent-800');
  expect(latest.receipt).toBeNull();

  pendingB.next(receiptB);
  pendingB.complete();
  expect(latest.kind).toBe('submitted');
  expect(latest.receipt?.requestId).toBe('R-800');
  expect(latest.receipt?.tenantId).toBe('T-20');

  subscription.unsubscribe();
});
```

Kết quả kỳ vọng: **hai API calls** cho **hai intent thuộc hai scope khác nhau**, không phải double-click của một intent. POST A không nhất thiết đã bị hủy hoặc rollback; trong ví dụ A có thể hoàn thành ở backend, nhưng frontend phiên B **không được nhận receipt A**.

### Một đường kiểm thử nữa: logout khi pending

```ts
it('logout reset VM, không được retry hoặc submit khi không có scope', () => {
  const pending = new Subject<RentalReceipt>();
  api.create.and.returnValue(pending.asObservable());

  let latest!: RentalFlowVm;
  const subscription = store.select(selectRentalFlowVm)
    .subscribe(vm => { latest = vm; });

  store.dispatch(RentalFlowActions.sessionChanged({
    epoch: 7, context: sessionA,
  }));
  store.dispatch(RentalFlowActions.draftChanged({ draft: draftA }));
  store.dispatch(RentalFlowActions.submitRequested({
    epoch: 7, operationId: 'intent-700',
  }));
  expect(api.create.calls.count()).toBe(1);

  store.dispatch(RentalFlowActions.sessionChanged({
    epoch: 8, context: null,
  }));
  expect(latest.kind).toBe('idle');
  expect(latest.canSubmit).toBeFalse();
  expect(latest.canRetry).toBeFalse();
  expect(latest.receipt).toBeNull();

  store.dispatch(RentalFlowActions.retryRequested({
    epoch: 7, operationId: 'intent-700',
  }));
  expect(api.create.calls.count()).toBe(1);

  pending.next(receiptA);
  pending.complete();
  expect(latest.kind).toBe('idle');
  expect(latest.receipt).toBeNull();

  subscription.unsubscribe();
});
```

Trong ứng dụng thật, auth/session service cần phát logout event có epoch tăng; reset local Store không thay cho invalidate cache khác hoặc kiểm tra quyền trên backend. Test này chỉ chứng minh **Store/Effect hiện tại bảo vệ scope**.

## 26. HTTP adapter test: body, idempotency header và receipt

Effect integration với API fake ở mục 23–25 **không xác minh actual HTTP request**. Thử riêng `RentalRequestsApi`:

```ts
// rental-requests.api.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('RentalRequestsApi', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        RentalRequestsApi,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('POST đúng tenant/draft/idempotency key', () => {
    const api = TestBed.inject(RentalRequestsApi);
    const http = TestBed.inject(HttpTestingController);
    let received: RentalReceipt | undefined;

    const subscription = api.create(
      sessionA,
      draftA,
      'intent-700',
    ).subscribe(receipt => { received = receipt; });

    const request = http.expectOne(
      '/api/tenants/T-10/rental-requests',
    );
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({
      equipmentId: 'E-14',
      days: 3,
    });
    expect(request.request.headers.get('Idempotency-Key'))
      .toBe('intent-700');

    request.flush(receiptA);
    expect(received).toEqual(receiptA);

    subscription.unsubscribe();
    http.verify();
  });

  it('receipt sai tenant bị từ chối ngay ở parser', () => {
    const api = TestBed.inject(RentalRequestsApi);
    const http = TestBed.inject(HttpTestingController);
    let failure: unknown;

    api.create(
      sessionA,
      draftA,
      'intent-700',
    ).subscribe({
      error: err => { failure = err; },
    });

    http.expectOne(
      '/api/tenants/T-10/rental-requests',
    ).flush({
      ...receiptA,
      tenantId: 'T-20',
    });

    expect(failure instanceof RentalContractError).toBeTrue();
    http.verify();
  });

  it('receipt sai số tiền/thiết bị không được thành công', () => {
    const api = TestBed.inject(RentalRequestsApi);
    const http = TestBed.inject(HttpTestingController);
    let failure: unknown;

    api.create(sessionA, draftA, 'intent-700')
      .subscribe({ error: err => { failure = err; } });

    http.expectOne(
      '/api/tenants/T-10/rental-requests',
    ).flush({
      ...receiptA,
      equipmentId: 'E-99',
      totalVnd: -1,
    });

    expect(failure instanceof RentalContractError).toBeTrue();
    http.verify();
  });
});
```

`HttpTestingController` kiểm tra **client HTTP behavior**; nó không chứng minh server ghi đúng một bản ghi, tính giá đúng theo bảng giá sản phẩm, hoặc ngăn cross-tenant access. Muốn bảo đảm các điều ấy, cần backend/integration/contract tests của API thật.

## 27. Full client integration: Action → Store → Effect → HTTP → VM

Đây là bài test sát **chuỗi nghiệp vụ hoàn chỉnh phía client** nhất trong bài: không mock Effect và không mock selector. Chỉ `HttpTestingController` đóng vai network.

```ts
// rental-flow.full-http.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideStore, Store } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('RentalFlow full client integration', () => {
  let store: Store;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({ rentalFlow: rentalFlowReducer }),
        provideEffects(RentalFlowEffects),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  it('editing → submitting → receipt pending qua HTTP thật phía client', () => {
    let latest!: RentalFlowVm;
    const subscription = store.select(selectRentalFlowVm)
      .subscribe(vm => { latest = vm; });

    store.dispatch(RentalFlowActions.sessionChanged({
      epoch: 7, context: sessionA,
    }));
    store.dispatch(RentalFlowActions.draftChanged({
      draft: draftA,
    }));
    expect(latest.canSubmit).toBeTrue();

    store.dispatch(RentalFlowActions.submitRequested({
      epoch: 7, operationId: 'intent-700',
    }));
    expect(latest.kind).toBe('submitting');
    expect(latest.busy).toBeTrue();

    const request = http.expectOne(
      '/api/tenants/T-10/rental-requests',
    );
    expect(request.request.method).toBe('POST');
    expect(request.request.headers.get('Idempotency-Key'))
      .toBe('intent-700');
    expect(request.request.body).toEqual({
      equipmentId: 'E-14', days: 3,
    });

    request.flush(receiptA);
    expect(latest.kind).toBe('submitted');
    expect(latest.receipt?.requestId).toBe('R-700');
    expect(latest.receipt?.status).toBe('pending');
    expect(latest.receipt?.totalVnd).toBe(180000);
    expect(latest.canSubmit).toBeFalse();

    subscription.unsubscribe();
  });

  it('HTTP 503 → failed → retry giữ nguyên Idempotency-Key', () => {
    let latest!: RentalFlowVm;
    const subscription = store.select(selectRentalFlowVm)
      .subscribe(vm => { latest = vm; });

    store.dispatch(RentalFlowActions.sessionChanged({
      epoch: 7, context: sessionA,
    }));
    store.dispatch(RentalFlowActions.draftChanged({ draft: draftA }));
    store.dispatch(RentalFlowActions.submitRequested({
      epoch: 7, operationId: 'intent-700',
    }));

    const first = http.expectOne(
      '/api/tenants/T-10/rental-requests',
    );
    first.flush(
      { message: 'timeout' },
      { status: 503, statusText: 'Service Unavailable' },
    );
    expect(latest.kind).toBe('failed');
    expect(latest.canRetry).toBeTrue();

    store.dispatch(RentalFlowActions.retryRequested({
      epoch: 7, operationId: 'intent-700',
    }));
    expect(latest.kind).toBe('submitting');
    const second = http.expectOne(
      '/api/tenants/T-10/rental-requests',
    );

    expect(first.request.headers.get('Idempotency-Key'))
      .toBe('intent-700');
    expect(second.request.headers.get('Idempotency-Key'))
      .toBe('intent-700');
    second.flush(receiptA);
    expect(latest.kind).toBe('submitted');
    expect(latest.receipt?.requestId).toBe('R-700');

    subscription.unsubscribe();
  });

  it('invalid receipt → failed INVALID_RESPONSE, không success', () => {
    let latest!: RentalFlowVm;
    const subscription = store.select(selectRentalFlowVm)
      .subscribe(vm => { latest = vm; });

    store.dispatch(RentalFlowActions.sessionChanged({
      epoch: 7, context: sessionA,
    }));
    store.dispatch(RentalFlowActions.draftChanged({ draft: draftA }));
    store.dispatch(RentalFlowActions.submitRequested({
      epoch: 7, operationId: 'intent-700',
    }));

    http.expectOne('/api/tenants/T-10/rental-requests').flush({
      ...receiptA,
      tenantId: 'T-20',
    });
    expect(latest.kind).toBe('failed');
    expect(latest.receipt).toBeNull();
    expect(latest.errorMessage).toContain('không hợp lệ');

    subscription.unsubscribe();
  });
});
```

Mỗi test tạo TestBed mới, không dùng chung Store instance hoặc `epoch` giữa các test. `http.verify()` chỉ chắc chắn rằng không còn **unmatched HTTP request** trong mock controller, chứ không phải phép kiểm tra transaction backend.

### Đừng dùng `ignoreCancelled: true` để giấu POST tồn đọng

Với GET search, test có thể có một request đã bị hủy có chủ đích và dùng `http.verify({ignoreCancelled:true})`. Nhưng ở flow POST này, **không giả định một request bị hủy nghĩa là nghiệp vụ được hoàn tác**. Nếu test có POST pending, cần quyết định rõ muốn flush, error, timeout hay chấp nhận đang pending; không đặt flag bỏ qua mọi cancelled request để che vấn đề lifecycle.

## 28. MockStore component test: UI có dispatch đúng action không?

Tầng này chỉ kiểm tra **component dùng đúng selector contract và phát đúng action**. Ta chủ động cung cấp VM giả để tách component khỏi reducer/HTTP.

```ts
// rental-flow.component.mock.spec.ts
import { TestBed } from '@angular/core/testing';
import { MockStore, provideMockStore } from '@ngrx/store/testing';

describe('RentalFlowComponent with MockStore', () => {
  it('click Gửi phát action có operationId từ factory', async () => {
    const vm = selectRentalFlowVm.projector(
      { kind: 'editing', draft: draftA },
      sessionA,
      7,
    );

    await TestBed.configureTestingModule({
      imports: [RentalFlowComponent],
      providers: [
        provideMockStore({
          selectors: [
            { selector: selectRentalFlowVm, value: vm },
          ],
        }),
        {
          provide: OperationIdFactory,
          useValue: { next: () => 'intent-700' },
        },
      ],
    }).compileComponents();

    const store = TestBed.inject(MockStore);
    const dispatch = spyOn(store, 'dispatch');
    const fixture = TestBed.createComponent(RentalFlowComponent);
    fixture.detectChanges();

    const buttons = Array.from(
      (fixture.nativeElement as HTMLElement)
        .querySelectorAll('button')
    );
    const submit = buttons.find(b =>
      b.textContent?.includes('Gửi yêu cầu')
    );
    expect(submit).toBeDefined();
    expect(submit?.disabled).toBeFalse();
    submit!.click();

    expect(dispatch).toHaveBeenCalledOnceWith(
      RentalFlowActions.submitRequested({
        epoch: 7,
        operationId: 'intent-700',
      }),
    );
    fixture.destroy();
  });

  it('failed hiển thị Retry và dispatch lại cùng key', async () => {
    const vm = selectRentalFlowVm.projector(
      failedA().phase,
      sessionA,
      7,
    );

    await TestBed.configureTestingModule({
      imports: [RentalFlowComponent],
      providers: [
        provideMockStore({
          selectors: [
            { selector: selectRentalFlowVm, value: vm },
          ],
        }),
        {
          provide: OperationIdFactory,
          useValue: {
            next: () => {
              throw new Error('Retry must not allocate a new key');
            },
          },
        },
      ],
    }).compileComponents();

    const store = TestBed.inject(MockStore);
    const dispatch = spyOn(store, 'dispatch');
    const fixture = TestBed.createComponent(RentalFlowComponent);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Không thể xác nhận');
    const retry = Array.from(root.querySelectorAll('button')).find(
      b => b.textContent?.includes('Thử lại')
    );
    expect(retry).toBeDefined();
    retry!.click();

    expect(dispatch).toHaveBeenCalledOnceWith(
      RentalFlowActions.retryRequested({
        epoch: 7,
        operationId: 'intent-700',
      }),
    );
    fixture.destroy();
  });
});
```

**Ý nghĩa giới hạn:** MockStore đang phát VM giả; test không chứng minh selector thật đã đọc được scope hay reducer đã cập nhật sau click. Nhưng nó là cách kiểm tra UI **không tự sinh key mới khi Retry**, nút bị khóa đúng và event từ DOM đi vào action creator.

## 29. DOM integration với Store và Effect thật

Để thử user nhìn thấy cả chuỗi, dùng component thật, reducer thật, Effect thật và API fake điều khiển bằng `Subject`. Không cần một HTTP test thứ hai trong cùng spec DOM nếu ranh giới HTTP đã được kiểm tra ở mục 27.

```ts
// rental-flow.component.integration.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideStore, Store } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { Subject } from 'rxjs';

describe('RentalFlowComponent full UI transition', () => {
  it('Gửi → loading → receipt pending hiển thị trong DOM',
     async () => {
    const pending = new Subject<RentalReceipt>();
    const api = {
      create: jasmine.createSpy('create')
        .and.returnValue(pending.asObservable()),
    };

    await TestBed.configureTestingModule({
      imports: [RentalFlowComponent],
      providers: [
        provideStore({ rentalFlow: rentalFlowReducer }),
        provideEffects(RentalFlowEffects),
        { provide: RentalRequestsApi, useValue: api },
        {
          provide: OperationIdFactory,
          useValue: { next: () => 'intent-700' },
        },
      ],
    }).compileComponents();

    const store = TestBed.inject(Store);
    store.dispatch(RentalFlowActions.sessionChanged({
      epoch: 7, context: sessionA,
    }));
    store.dispatch(RentalFlowActions.draftChanged({ draft: draftA }));

    const fixture = TestBed.createComponent(RentalFlowComponent);
    fixture.detectChanges();
    await fixture.whenStable();

    const root = fixture.nativeElement as HTMLElement;
    const text = () => root.textContent ?? '';
    const sendButton = Array.from(root.querySelectorAll('button'))
      .find(b => b.textContent?.includes('Gửi yêu cầu'));
    expect(sendButton).toBeDefined();
    expect(sendButton?.disabled).toBeFalse();
    sendButton!.click();
    fixture.detectChanges();

    expect(text()).toContain('Đang gửi yêu cầu');
    expect(api.create).toHaveBeenCalledTimes(1);

    pending.next(receiptA);
    pending.complete();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(text()).toContain('Đã gửi R-700');
    expect(text()).toContain('chờ duyệt');
    expect(text()).toContain('180000');
    expect(text()).not.toContain('Đang gửi yêu cầu');

    fixture.destroy();
  });
});
```

Test xác minh **OnPush/AsyncPipe, template binding và DOM** nhận đúng trạng thái từ Store thật. Test không tự điều khiển thời gian mạng: `Subject` chỉ phát `receipt` khi test gọi `next`. Nếu cần test animation/timer/retry delay, dùng thêm công cụ thời gian ảo tương ứng thay vì chờ `setTimeout` thật.

## 30. Kiểm thử **thứ tự** của state transitions, không chỉ snapshot cuối

Một integration test chỉ assert `latest.kind === 'submitted'` vẫn có thể bỏ sót việc state **chưa bao giờ hiển thị loading**. Với UI, thứ tự của các phase quan trọng: user cần biết request đang gửi, không nhìn thấy success sớm.

```ts
it('phát chuỗi phase idle → editing → submitting → submitted',
   () => {
  const pending = new Subject<RentalReceipt>();
  api.create.and.returnValue(pending.asObservable());

  const kinds: RentalFlowPhase['kind'][] = [];
  const subscription = store.select(selectRentalFlowVm)
    .subscribe(vm => {
      // Bỏ emission cùng kind liên tiếp do thay đổi draft,
      // nhưng vẫn ghi nhận mọi chuyển phase thực sự.
      if (kinds[kinds.length - 1] !== vm.kind) {
        kinds.push(vm.kind);
      }
    });

  store.dispatch(RentalFlowActions.sessionChanged({
    epoch: 7, context: sessionA,
  }));
  store.dispatch(RentalFlowActions.draftChanged({ draft: draftA }));
  store.dispatch(RentalFlowActions.submitRequested({
    epoch: 7, operationId: 'intent-700',
  }));

  expect(kinds).toEqual(['idle', 'editing', 'submitting']);
  pending.next(receiptA);
  pending.complete();
  expect(kinds).toEqual([
    'idle', 'editing', 'submitting', 'submitted',
  ]);

  subscription.unsubscribe();
});
```

Test này nằm trong `describe` integration có Store/Effect/API fake ở mục 23. `Subject` giữ POST pending để ta có một thời điểm rõ ràng kiểm tra `submitting` trước success.

### Vì sao không nhất thiết assert mọi emission của một selector?

Người dùng sửa draft hai lần trong phase `editing` có thể làm selector VM phát hai object `kind:'editing'` khác nhau. Nếu hợp đồng test là **chuỗi phase nghiệp vụ**, chỉ cần bỏ những phase trùng liên tiếp khi thu thập trace. Nếu hợp đồng là kiểm thử **nội dung draft sau từng event**, hãy assert riêng các giá trị VM, đừng lọc chúng mất.

### Audit trace khác với dữ liệu trong state

NgRx Actions stream lưu vết loại sự kiện theo thời gian; Store state là **snapshot hiện hành**. Không cần thêm một mảng `history` vào state production chỉ để làm test trace, trừ khi sản phẩm thật có yêu cầu lịch sử/audit. Khi cần audit thật, backend phải lưu dấu vết có kiểm soát và bảo mật; NgRx DevTools không thay thế hệ thống audit.

## 31. Những bất biến nên kiểm tra xuyên nhiều actions

Một bộ test tốt không chỉ nhìn từng transition riêng mà còn kiểm tra **bất biến áp dụng ở mọi bước**.

Ví dụ hàm assertion cho một state:

```ts
function expectRentalStateInvariant(state: RentalFlowState): void {
  if (state.context === null) {
    expect(state.phase.kind).toBe('idle');
    return;
  }

  if (state.phase.kind === 'submitting') {
    expect(state.phase.operationId.trim()).not.toBe('');
    expect(validateDraft(state.phase.draft)).toBeNull();
  }

  if (state.phase.kind === 'submitted') {
    const receipt = state.phase.receipt;
    expect(receipt.status).toBe('pending');
    expect(receipt.tenantId).toBe(state.context.tenantId);
    expect(receipt.requestId.trim()).not.toBe('');
  }

  if (state.phase.kind === 'failed') {
    expect(state.phase.operationId.trim()).not.toBe('');
    expect(state.phase.code).toMatch(
      /^(NETWORK_OR_SERVER|INVALID_RESPONSE)$/
    );
  }
}
```

Áp dụng ở một chuỗi reducer thuần:

```ts
it('giữ invariant sau mọi action hợp lệ và bị từ chối', () => {
  const actions = [
    RentalFlowActions.sessionChanged({
      epoch: 7, context: sessionA,
    }),
    RentalFlowActions.draftChanged({ draft: draftA }),
    RentalFlowActions.submitRequested({
      epoch: 7, operationId: 'intent-700',
    }),
    RentalFlowActions.submitRequested({
      epoch: 7, operationId: 'intent-701',
    }),
    RentalFlowActions.submitSucceeded({
      epoch: 7,
      operationId: 'intent-700',
      receipt: receiptA,
    }),
    RentalFlowActions.sessionChanged({
      epoch: 8, context: null,
    }),
    RentalFlowActions.submitSucceeded({
      epoch: 7,
      operationId: 'intent-700',
      receipt: receiptA,
    }),
  ];

  let state = initialRentalFlowState;
  expectRentalStateInvariant(state);
  for (const action of actions) {
    state = rentalFlowReducer(state, action);
    expectRentalStateInvariant(state);
  }
});
```

Với dự án lớn, có thể dùng property-based testing để sinh nhiều chuỗi actions có kiểm soát và kiểm tra invariant. Nhưng **fixtures có chủ đích cho race, retry, scope và double-click vẫn cần thiết**: random generator không bảo đảm gặp đúng kịch bản nguy hiểm trong mọi lần chạy CI.

## 32. Những giới hạn của kiểm thử phía client

### A. Một lỗi mạng không đủ kết luận giao dịch thất bại

Một HTTP 503 hoặc timeout có thể xảy ra **trước** hoặc **sau** khi backend ghi yêu cầu. Cùng UI phase `failed` có nghĩa “client chưa xác nhận được kết quả”, không phải “server chắc chắn chưa ghi”.

Vì vậy, hợp đồng của nút Retry:

1. Dùng lại **cùng operation ID** cho cùng intent.
2. Backend nhận `Idempotency-Key` và tra cứu/hoàn trả cùng kết quả theo contract.
3. Nếu backend không thể xác nhận trạng thái key, UI nên có đường **tra cứu trạng thái yêu cầu** trước khi phát một lệnh tạo mới.
4. Không coi unsubscribe, timeout hoặc logout là một nghiệp vụ hủy đã được backend chấp thuận.

### B. Đổi tenant cần làm nhiều hơn reset một slice

Reducer đã reset `RentalFlowState`, nhưng ứng dụng thật có thể còn:

- Cache HTTP/shared Observable `shareReplay` ở root service.
- NgRx Entity cache từ feature khác.
- Local storage/IndexedDB lưu draft hoặc receipt.
- Các Promise/SDK callbacks không hỗ trợ cancellation.
- Component được Router reuse hoặc giữ lại trong route cache.

Những tầng ấy cần **scoping/invalidation/teardown** riêng. Test reducer bảo vệ kết quả đến muộn **trong slice này**; không đồng nghĩa mọi cache toàn ứng dụng đã sạch.

### C. Action payload và log có thể chứa dữ liệu nhạy cảm

`submitSucceeded` mang receipt; NgRx DevTools hoặc logging có thể lưu các action/state snapshots. Trong production, tránh log token, địa chỉ, giấy tờ, thông tin thanh toán hoặc dữ liệu cá nhân ngoài mục đích cần thiết. Tính đúng của workflow bao gồm **không để lộ dữ liệu giữa phiên**, không chỉ chặn render sai.

### D. Server authorization không được thay bằng `epoch`

Client epoch/operationId là các công cụ **correlation**, không phải bằng chứng người dùng được phép tạo yêu cầu cho tenant `T-10`. Backend phải kiểm tra session, tenant membership, equipment availability và quy tắc giá. Kiểm thử HTTP giả trong Angular **không thể chứng minh** những kiểm tra ấy; cần backend unit/integration/contract tests.

## 33. Khi nào dùng marble tests cho workflow NgRx?

Trong bài này, concurrency được kiểm tra qua `Subject` và real Store/Effect vì các câu hỏi then chốt là “action nào được chấp nhận”, “API call xảy ra bao nhiêu lần” và “scope nào được hiển thị”.

Khi Effect có lịch phức tạp hơn, ví dụ:

- Debounce click tìm kiếm `300 ms`.
- Retry GET với backoff.
- Timeout cho một request read.
- Chờ đủ hai nguồn xác minh trước khi dispatch.
- `switchMap/concatMap/exhaustMap` có thứ tự không hiển nhiên.

thì `TestScheduler.run()` giúp kiểm thử **timing RxJS** không phụ thuộc timer thật. Nhưng một marble test chỉ thấy Actions nguồn và output của Effect chưa tự chứng minh reducer đã đổi phase hay UI hiển thị đúng.

### Đừng dùng thời gian ảo để “xác nhận” idempotency backend

Ngay cả khi một marble test chứng minh chỉ có một subscription vào Observable trong một cửa sổ thời gian, nó **không chứng minh backend chỉ tạo một yêu cầu** khi có retry sau timeout. Hợp đồng idempotency phải được kiểm thử với backend hoặc API contract đáng tin cậy. Tách **network subscription count** khỏi **server transaction count**.

### Nếu bổ sung timeout vào POST

Ví dụ `timeout({first: 10000})` có thể giúp UI rời `submitting` khi mất kết nối, nhưng timeout sẽ unsubscribe HTTP client **mà không hủy chắc chắn giao dịch server**. Test phải xác nhận phase `failed`, operation ID còn nguyên cho reconciliation/retry và không tạo operation ID mới chỉ vì timeout. Không gọi kết quả ấy là “đã hủy đơn”.

## 34. Lỗi thường gặp khi thiết kế test workflow NgRx

| Dấu hiệu | Vì sao nguy hiểm | Test/giải pháp phù hợp |
|---|---|---|
| Test reducer chỉ có `submitRequested → loading` | Chưa biết success/error/retry | Dùng chuỗi transitions H/R |
| Test chỉ assert state cuối `submitted` | Không biết có pha submitting | Ghi trace phases bằng Subject giữ HTTP pending |
| Test Effect với `of(receipt)` rồi suy UI loading đã hiện | Response đồng bộ có thể vượt qua loading trước render | Tách state test và DOM test với HTTP pending |
| Chỉ dùng MockStore cho toàn feature | Bỏ qua reducer và selector thật | Thêm real Store + Effects integration |
| MockStore giữ phase submitting rồi phát hai action cùng ID | Mock không cập nhật reducer | Test duplicate bằng real Store/Effects |
| Effect lọc theo `phase.kind` nhưng không chặn retry cùng ID đang chạy | Lặp POST trong lúc pending | `inFlight` gate và test Retry double-click |
| Dùng `switchMap` cho POST tạo đơn | Unsubscribe không hoàn tác server | Chọn concurrency theo business intent |
| Dùng `exhaustMap` toàn cục cho mọi tenant | POST A pending chặn B | Test A/B cùng lúc và scope isolation |
| Dùng `concatMap` toàn cục nhưng không chủ đích queue | Tenant B phải đợi request A treo | Thiết kế lane theo scope hoặc policy có chủ đích |
| Tạo operation ID mới mỗi lần Retry | Backend có thể tạo giao dịch trùng | Assert key của submit và retry bằng nhau |
| Tạo key bằng timestamp dễ trùng | Không bảo đảm định danh một intent | Factory UUID/collision-resistant và test boundary |
| Cho `submitSucceeded` được reduce từ idle | Không kiểm tra transition | Guard `submitting + epoch + operationId` |
| Chỉ so `operationId`, không so epoch | Lặp key sau logout có thể ghép nhầm scope | Test A → B → A khác epoch |
| Chỉ reset slice, không invalidate cache root | Dữ liệu phiên cũ có thể quay lại | Có test cache/session riêng |
| Receipt sai tenant vẫn trở thành submitted | Lộ hoặc trộn dữ liệu phiên | API parser và reducer guard |
| Client tính tiền rồi coi là giá được chấp nhận | Giá có thẩm quyền từ backend | Test receipt server và backend price rules |
| Nhận `status: pending` nhưng UI hiện “Đã duyệt” | Đồng nhất tạo và phê duyệt | Test DOM hiển thị chờ duyệt |
| Lỗi 503 được hiểu là server chưa tạo đơn | Network ambiguity | Retry cùng idempotency key + reconciliation |
| Test HTTP chỉ assert URL | Bỏ sót body và key | `HttpTestingController` kiểm tra cả header/body |
| Test HTTP chỉ assert dữ liệu JSON đã ép kiểu | Generic không validate runtime | Parser `unknown` + invalid response test |
| Chỉ test positive validation | Không thấy số ngày 0/31/NaN | Test boundary table |
| Test thấy `api.create` gọi một lần rồi coi idempotency hoàn tất | Client call ≠ server transaction | Backend contract tests |
| Projector test xanh nhưng feature key sai | `projector` bỏ qua input selectors | Full selector test với root state |
| Test `toBe` mọi object output | Ràng buộc implementation memoization quá mức | Test value contract trước, ref contract khi cần |
| `setTimeout` thật để đợi HTTP fake | Flaky và chậm CI | Subject/HttpTestingController/TestScheduler phù hợp |
| Không unsubscribe test subscription | Tests có thể leak hoặc ảnh hưởng lẫn nhau | Dùng teardown, `fixture.destroy()`, complete Subjects |
| Lưu nhiều test intents trong một tổng tiền | Trộn ca độc lập | Đối chiếu receipt của từng scenario riêng |
| Logout được dispatch từ component tùy ý | Client event không được xác minh | Auth/session adapter phát epoch đáng tin |
| Log receipt/token không hạn chế | Rủi ro quyền riêng tư | Redaction và audit có kiểm soát |

### Anti-pattern: “hai test xanh nghĩa là workflow đúng”

```ts
// Test 1: chỉ kiểm tra reducer.
expect(
  rentalFlowReducer(editingA(), RentalFlowActions.submitRequested({
    epoch: 7, operationId: 'intent-700',
  })).phase.kind
).toBe('submitting');

// Test 2: chỉ kiểm tra API fake.
api.create.and.returnValue(of(receiptA));
```

Hai dòng trên chưa chứng minh:

- Effect có **thực sự chỉ nhận** operation được reducer chấp nhận?
- Double-click khi request pending có tạo hai POST không?
- Response A đến muộn có bị lọc khi đang ở B?
- Lỗi 503 có thể retry và giữ đúng key không?
- UI có dùng selector đang đọc đúng feature key không?

Vì vậy phải có **at least one complete integration scenario**. Unit tests giúp khoanh vùng, integration tests chứng minh các ranh giới nối đúng.

## 35. Checklist kiểm thử trước khi merge feature

Một pull request thay đổi workflow tạo yêu cầu thuê nên có bảng kiểm:

| Hạng mục | Điều kiện đạt | Dấu hiệu chặn merge |
|---|---|---|
| **Draft** | Thiếu thiết bị hoặc days sai không vào submitting | POST vẫn được mở với days=0 |
| **Phase transitions** | editing → submitting → submitted/failed | Success xuất hiện trước khi API response |
| **Double-click** | Một operation in-flight chỉ mở một API subscription | Có 2 POST cho một intent |
| **Retry** | Cùng operation ID + draft | Tạo key mới trên timeout retry |
| **Outcome guard** | Sai epoch/operation không đổi state | Receipt cũ hiện trong scope mới |
| **Contract parser** | Receipt tenant/equipment/days/price hợp lệ | Coi sai tenant là success |
| **UI semantics** | `pending` hiển thị “chờ duyệt” | UI hiển thị “đã được duyệt” |
| **HTTP** | Đúng method/path/body/idempotency header | Header thiếu, body sai |
| **Selector** | VM đúng mọi phase, không có cờ mâu thuẫn | `canSubmit=true` khi submitting |
| **Failure recovery** | Effect tiếp tục xử lý sau lỗi | Một lỗi làm luồng Effect chết |
| **DI/scope** | Một Store/Effects owner theo cấu hình | Hai Effects instances phát POST đôi |
| **Data privacy** | Logout xóa state view, cache có chính sách | Hiện dữ liệu tenant A dưới tenant B |
| **Backend** | Auth, idempotency và price logic được test riêng | Client test bị dùng thay cho backend test |
| **Teardown** | Test dọn subscription, request theo lifecycle | Test liên quan nhau hoặc leak |

**Không cần bỏ hết workflow vào một test khổng lồ.** Nên tổ chức tests theo module nhỏ và giữ một **trục kiểm thử E2E phía client** có khả năng phát hiện lỗi phối hợp. Khi một assertion thất bại, người bảo trì biết lỗi thuộc validation, reducer, Effect, API, selector hay DOM.

### Tiêu chí đặt tên test

Đặt tên theo **hành vi quan sát được**: “retry giữ idempotency key”, “outcome tenant A không ghi vào tenant B”, “hai click trước receipt chỉ có một POST”. Tránh tên “effect works” hoặc “reducer test 1”: khi CI đỏ, chúng không nói điều gì đã vỡ.

## 36. Bài tập thực hành: kiểm thử chuỗi tạo yêu cầu thuê

Bạn đang bổ sung màn hình tạo yêu cầu thuê thiết bị cho một ứng dụng Angular dùng NgRx Store + Effects. Các dữ kiện học tập là:

| Thông tin | Ca A | Ca B |
|---|---|---|
| User | U-01 | U-02 |
| Tenant | T-10 | T-20 |
| Epoch | 7 | 8 |
| Thiết bị | E-14 | E-42 |
| Số ngày | 3 | 2 |
| Giá minh họa VND/ngày | 60.000 | 85.000 |
| Intent operation ID | intent-700 | intent-800 |
| Receipt server | R-700 | R-800 |
| Tổng server trả VND | 180.000 | 170.000 |
| Trạng thái server | pending | pending |

**Không gộp Ca A và Ca B** thành một lần gửi. Đây là hai intent thuộc hai scope khác nhau, dùng để kiểm tra lỗi stale result và concurrency.

### Phần A — Mô hình hóa và reducer

1. Viết `RentalDraft`, `SessionContext`, `RentalReceipt` và `RentalFlowPhase` dạng union; chỉ ra trạng thái nào được giữ draft/receipt.
2. Lập transition table cho `idle`, `editing`, `submitting`, `failed`, `submitted` với `sessionChanged`, `submitRequested`, `submitSucceeded`, `submitFailed`, `retryRequested`, `startAnother`.
3. Vì sao không nên dùng ba boolean `loading/success/error` độc lập nếu đã có phase union?
4. Tạo validation cho mã thiết bị rỗng, `days=0`, `days=31`, `days=2.5`, `days=3`.
5. Viết reducer test theo chuỗi `idle → editing → submitting → submitted` cho Ca A, có assertion mỗi bước.
6. Khi hai `submitRequested` với ID `intent-700` và `intent-701` đến trong lúc phase `submitting`, reducer phải làm gì?
7. Dispatch `submitSucceeded(epoch=7, operationId='intent-OLD')` khi state đang chờ `intent-700`. Có được đổi sang `submitted` không?
8. POST lỗi, state `failed(intent-700)`. `retryRequested(intent-999)` và `retryRequested(intent-700)` khác gì?
9. Scope chuyển sang epoch 8/T-20, rồi outcome epoch 7/T-10 đến. Vì sao chỉ so `userId` hoặc `tenantId` chưa đủ?
10. Receipt có `tenantId='T-20'` khi client đang submit dưới T-10; reducer và parser phải xử lý ra sao?

### Phần B — Effects và idempotency

11. Chọn concurrency operator cho POST tạo yêu cầu. Vì sao `switchMap` không chứng minh server rollback một POST đã unsubscribe?
12. Giải thích vì sao `exhaustMap` toàn cục có thể gây lỗi khi POST A đang pending mà tenant B bắt đầu một intent riêng.
13. Viết effect nhận `submitRequested/retryRequested` và chỉ gọi API khi state đang chấp nhận đúng operation/epoch.
14. Thêm cơ chế in-flight dedupe theo `epoch:operationId`. Viết test hai Retry cùng key trước HTTP response.
15. HTTP timeout của `intent-700`: retry nên dùng key mới hay key cũ? Tại sao cần backend idempotency?
16. `submitFailed` được bắt bằng `catchError` ở đâu để effect vẫn nghe lần retry tiếp theo?
17. Một POST A hoàn thành khi state đã sang epoch B. Effect có nên dispatch receipt A không? Reducer phải bảo vệ thế nào nếu action ấy vẫn được gửi?

### Phần C — Selector, VM, API và DOM

18. Viết `selectRentalFlowVm` bằng input selectors cho phase/context/epoch. Khi `submitting`, giá trị `busy/canSubmit/receipt` là gì?
19. Khi `failed`, VM cần giữ thông tin nào để nút Retry không tạo intent mới?
20. Khi `submitted`, UI nên hiển thị trạng thái nào của R-700? Vì sao không được hiện “đã duyệt”?
21. Viết `projector` unit test cho editing valid, failed và submitted. Viết thêm test gọi full selector với root state.
22. Viết test MockStore cho click Gửi: có đúng `operationId` từ factory và `epoch=7` không?
23. Viết test MockStore cho Retry: chứng minh factory không được gọi để tạo key khác.
24. Dùng `HttpTestingController` assert POST tới `/api/tenants/T-10/rental-requests`, body E-14/3 ngày và header `Idempotency-Key=intent-700`.
25. Mock server trả receipt của T-20 trong request T-10. Điều gì phải xảy ra ở parser và VM?
26. Viết DOM test `OnPush`: trước `Subject.next` phải hiện “Đang gửi”, sau response R-700 phải hiện “chờ duyệt”.

### Phần D — Complete workflow và kịch bản biên

27. Thiết kế integration test dùng reducer thật + Effect thật + API fake để chứng minh hai click Gửi trước response chỉ gây **một** API call.
28. Viết test 503 → failed → retry cùng idempotency key → submitted. Có bao nhiêu **lần thử HTTP** và bao nhiêu **ý định nghiệp vụ**?
29. Giả lập POST A pending, chuyển sang B, mở POST B, rồi cho A trả trước B. State sau từng response phải là gì?
30. Logout khi A còn pending. Test nào chứng minh user không thể retry với epoch cũ? Có được kết luận server đã hủy POST A không?
31. Viết test trace phase gồm `idle → editing → submitting → submitted`; vì sao cần loại bỏ emissions cùng phase liên tiếp nếu test chỉ theo dõi phase?
32. Nêu ba tình huống mà MockStore tests có thể xanh nhưng production workflow vẫn sai.
33. Đề xuất test backend tối thiểu để chứng minh idempotency của key `intent-700` và quyền tenant.
34. Nếu ứng dụng có cache root service và Router reuse, vì sao chỉ test `sessionChanged` reducer là chưa đủ để bảo vệ dữ liệu user?

## 37. Đáp án tự đối chiếu

**State machine (1–10):** `idle` không có context; `editing` có draft; `submitting` có draft + operation ID; `failed` giữ draft + cùng key để retry; `submitted` giữ receipt backend. Cả `draftChanged` lẫn `submitRequested` sai điều kiện phải bị từ chối. `days=3` hợp lệ; `0`, `31` và `2.5` không hợp lệ. Chỉ outcome khớp **epoch + operation ID + submitting phase** mới được ghi. Receipt sai tenant phải bị từ chối; không được nâng lên `submitted`.

**Effect/idempotency (11–17):** `mergeMap` với state guard và in-flight gate theo `epoch:operationId` phù hợp ví dụ vì A/B ở hai scope có thể tiến hành song song; không phải cứ POST là dùng `mergeMap`. `switchMap` chỉ unsubscribe client, không hủy chắc chắn giao dịch server; `exhaustMap` toàn cục có thể bỏ B khi A còn pending. Hai Retry cùng key trước response phải mở **một** request retry, không phải hai. Lần thử sau timeout dùng lại **intent-700**, có backend idempotency/reconciliation. `catchError` xử lý **inner request** để action stream sống. Outcome A sau khi sang B bị Effect lọc và reducer guard nếu vẫn tới Store.

**VM/UI (18–26):** Khi submitting, `busy=true`, `canSubmit=false`, `receipt=null`. Khi failed, `canRetry=true` và `operationId='intent-700'`. Khi submitted R-700 có `status='pending'`, UI chỉ nói “Đã gửi, chờ duyệt”. HTTP request phải là **POST** đúng path tenant, body `{equipmentId:'E-14',days:3}` và header `Idempotency-Key: intent-700`. Response T-20 trong request T-10 không được thành công. MockStore chỉ thử dispatch/template, còn integration test dùng real Store/Effects mới xác minh toàn chuỗi.

**Complete workflow (27–34):** Double-click cùng intent khi đang pending tạo **một API call**. Với ca lỗi rồi retry, có **hai lần thử HTTP** dùng cùng `intent-700` nhưng vẫn là **một ý định tạo yêu cầu**. Ca A và B cùng pending có **hai API calls hợp lệ của hai scope khác nhau**; A đến muộn không đổi VM B, còn B success cho R-800/T-20. Logout làm UI idle, chặn command epoch 7; nó **không chứng minh backend đã hủy POST A**. Trace phase chỉ loại emissions trùng khi mục tiêu là thứ tự phase, còn kiểm tra draft cần test nội dung đầy đủ. Backend tests phải kiểm tra token/tenant authorization và idempotency khi gửi cùng key lặp, kể cả timeout/retry; cache root và Router reuse cần kiểm thử invalidation riêng.

### Tự kiểm tra phép tính trong fixtures

| Ca | Phép nhân minh họa | Tổng receipt server trong test |
|---|---:|---:|
| A: E-14 trong 3 ngày | 60.000 × 3 | **180.000 VND** |
| B: E-42 trong 2 ngày | 85.000 × 2 | **170.000 VND** |

Những phép nhân chỉ là **kiểm tra dữ liệu học tập nhất quán**, không thay thế giá do server xác định. Các ca A/B là **hai request độc lập**; không lấy 180.000 + 170.000 làm một “giá trị đơn” của workflow nào.

## 38. Ghi nhớ

**Kiểm thử một chuỗi chuyển trạng thái nghiệp vụ hoàn chỉnh** phải bắt đầu từ state machine và invariant, không bắt đầu từ việc mock toàn bộ selector để lấy một DOM snapshot xanh. Với NgRx, hãy kiểm tra **validation → Action → Reducer → Effect → API → Outcome → Reducer → Selector → UI**, và thêm ít nhất một integration test đi xuyên các ranh giới ấy.

Một flow POST đặc biệt cần kiểm tra **double-click, timeout/retry với cùng idempotency key, stale outcome theo epoch/operation ID và receipt có nguồn từ backend**. Không nhầm unsubscribe client với rollback giao dịch; không cho phép dữ liệu tenant cũ hiện trong phiên mới; không coi `submitted/pending` là đã được duyệt.

Cuối cùng, dùng **unit tests** để khoanh vùng lỗi nhanh, **MockStore** để thử UI consumer contract, **real Store/Effects** để thử hành vi phối hợp và **HttpTestingController** để thử HTTP client thật. Cả bộ test client vẫn cần được bổ sung bằng **backend authorization/idempotency tests** trước khi kết luận workflow an toàn trong production.
