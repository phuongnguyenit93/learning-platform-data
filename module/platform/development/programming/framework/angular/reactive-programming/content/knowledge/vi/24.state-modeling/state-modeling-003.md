# Mô hình hóa state machine cho luồng có nhiều bước

Một ứng dụng Angular cho phép người dùng tạo yêu cầu dịch vụ qua các bước: **nhập thông tin → xác minh điều kiện → xem lại → gửi yêu cầu → nhận kết quả**. Trong lúc xác minh, người dùng có thể quay lại sửa dữ liệu. Khi đã gửi yêu cầu, HTTP có thể thất bại vì mất mạng mặc dù backend đã nhận và xử lý. Nếu chỉ dùng những boolean độc lập như `isEditing`, `isVerifying`, `canSubmit`, `hasError` và `isDone`, rất dễ xuất hiện những tổ hợp vô lý: vừa “đang xác minh” vừa “đã hoàn tất”, hoặc cho phép gửi khi thông tin mới sửa **chưa được xác minh lại**.

**State machine (máy trạng thái)** giải quyết vấn đề bằng cách mô tả: hệ thống đang ở **trạng thái hợp lệ nào**, **sự kiện nào có thể xảy ra**, **điều kiện nào cho phép chuyển**, và **tác vụ bất đồng bộ nào phải bắt đầu/dừng**. Nó đặc biệt hữu ích trong Angular Reactive Programming khi Signals biểu diễn state hiện hành, RxJS điều phối tác vụ, và NgRx tổ chức sự kiện ở phạm vi rộng.

Bài thuộc chương **Thiết kế trạng thái**, module **ANGULAR_REACTIVE_PROGRAMMING**, với mục tiêu tổ chức trạng thái và luồng sự kiện bằng Angular Signals, RxJS, NgRx; phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **state**, **event**, **transition**, **guard**, **command/side effect** và **invariant** của một finite state machine.
2. Chuyển một quy trình nhiều bước thành sơ đồ trạng thái và bảng chuyển trạng thái có thể kiểm thử.
3. Dùng TypeScript **discriminated union** để loại bớt các tổ hợp state bất hợp lệ ngay từ mô hình dữ liệu.
4. Viết hàm `transition(state, event)` thuần, trả **state kế tiếp và command cần thực thi**, không tự gọi HTTP trong reducer.
5. Ngăn click liên tiếp hoặc sự kiện sai thứ tự gây chuyển trạng thái không hợp lệ.
6. Dùng `attemptId` để bỏ qua response lỗi thời và unsubscribe tác vụ xác minh khi người dùng quay lại.
7. Phân biệt **hủy một truy vấn xác minh** với **hủy một lệnh ghi có thể đã được backend thực thi**.
8. Tổ chức thử lại lệnh gửi bằng một **khóa idempotency** do backend chấp nhận, không phát sinh lệnh ghi trùng.
9. Dùng Angular Signals cho state hiện tại, `computed` cho khả năng thao tác, RxJS cho request và NgRx khi phạm vi workflow rộng.
10. Kiểm thử máy trạng thái bằng bảng dữ kiện thuần và `HttpTestingController`, bao gồm phản hồi chậm, thất bại, retry, reset và teardown.

## 2. Từ “nhiều màn hình” đến một mô hình trạng thái

State machine không đồng nghĩa một thư viện riêng. Về mặt khái niệm, nó gồm:

| Khái niệm | Câu hỏi | Ví dụ trong quy trình |
| --- | --- | --- |
| **State** | Hiện đang ở giai đoạn nào, dữ liệu hợp lệ kèm theo là gì? | `editing`, `verifying`, `review`, `submitting` |
| **Event** | Điều gì vừa xảy ra? | `CONTINUE`, `VERIFY_OK`, `BACK` |
| **Transition** | Từ state hiện tại và event, state tiếp theo là gì? | `editing + CONTINUE → verifying` |
| **Guard** | Điều kiện nào phải đúng mới cho phép chuyển? | Tên/email hợp lệ trước khi xác minh |
| **Command/Effect** | Cần làm gì ngoài mô hình thuần? | HTTP `verify`, HTTP `submit`, unsubscribe |
| **Invariant** | Điều gì phải luôn đúng? | `review` chỉ có token xác minh gắn với bản nháp đã kiểm tra |
| **Terminal state** | Khi nào luồng đã hoàn tất? | `done` có biên nhận do backend trả |

Một **event** là chuyện đã xảy ra, chẳng hạn `VERIFY_OK`; **command** là yêu cầu thực hiện việc gì đó, chẳng hạn `VERIFY`. Không nên lẫn “đã xác minh thành công” với “hãy bắt đầu xác minh”.

### 2.1. Vì sao nhiều boolean dễ sai?

```ts
// Anti-pattern: những cờ có thể đồng thời mâu thuẫn.
readonly isEditing = signal(true);
readonly isVerifying = signal(false);
readonly isReviewing = signal(false);
readonly isSubmitting = signal(false);
readonly isDone = signal(false);
readonly hasError = signal(false);
```

Sáu boolean cho phép tới `2^6 = 64` tổ hợp, trong khi nghiệp vụ chỉ cần một số ít trạng thái hợp lệ. Người viết handler phải nhớ bật/tắt từng cờ đúng thứ tự. Một callback HTTP cũ có thể đặt `isReviewing=true` sau khi user đã quay lại sửa dữ liệu.

Thay vào đó, một union có `tag` cho phép **chỉ một giai đoạn chính** tồn tại ở một thời điểm. Các trạng thái phụ như focus của input hoặc dialog trợ giúp có thể được quản lý riêng nếu không quyết định quy trình nghiệp vụ; không cần đưa mọi chi tiết UI vào máy trạng thái.

### 2.2. Không phải mọi thứ đều cần một state machine

| Tình huống | Công cụ thường hợp lý |
| --- | --- |
| Công tắc mở/đóng đơn giản | `signal<boolean>` |
| Tính nhãn hoặc số tiền từ nhiều Signal | `computed` |
| Một HTTP tải danh sách với loading/error | State union `idle/loading/ready/error` |
| Quy trình nhiều bước có điều kiện, quay lại, retry và thao tác ghi | **State machine** |
| Mỗi click phải được xử lý đủ, có hàng đợi | Event stream/NgRx action + chính sách concurrency |
| Quy trình kéo dài qua ngày, qua thiết bị hoặc cần khôi phục sau crash | State machine **kèm lưu trữ workflow phía backend** |

Một state machine trong bộ nhớ component **không tự trở thành workflow bền vững**. Nếu tác vụ phải tiếp tục sau reload hoặc trên nhiều thiết bị, backend cần lưu trạng thái và bảo vệ transition của chính nó.

## 3. Ví dụ xuyên suốt: tạo yêu cầu dịch vụ

Người dùng cần nhập:

- `fullName`: tên người yêu cầu.
- `email`: email liên hệ.
- `plan`: gói `basic` hoặc `plus`.

Sau khi nhập hợp lệ, ứng dụng hỏi backend xem yêu cầu có đủ điều kiện. Backend trả về một `verificationId` gắn với đúng bản nháp được xác minh. Người dùng xem lại rồi xác nhận gửi; backend trả `receiptId` khi đã chấp nhận yêu cầu.

**Giả định backend của ví dụ:** `verificationId` là token gắn với người dùng, dữ liệu đã kiểm tra và một ý định gửi cụ thể. Endpoint gửi hỗ trợ **idempotency theo token này**: retry cùng token/payload không được tạo yêu cầu trùng, và có cách đối chiếu kết quả khi response cũ bị mất. Đây là **hợp đồng cần triển khai và kiểm thử ở backend**, không phải điều Angular bảo đảm.

### 3.1. Các trạng thái hợp lệ

| State | Dữ liệu kèm theo | Người dùng có thể làm gì? |
| --- | --- | --- |
| `editing` | Bản nháp; danh sách lỗi cục bộ | Sửa dữ liệu, bấm Tiếp tục |
| `verifying` | Bản nháp cố định; `attemptId` | Quay lại (hủy xác minh phía client) |
| `verifyFailed` | Bản nháp; lý do thất bại | Thử xác minh lại hoặc sửa bản nháp |
| `review` | Bản nháp; `verificationId` | Xem lại, quay lại sửa, xác nhận |
| `submitting` | Bản nháp; `verificationId`; `attemptId` | Chờ; không cho sửa hoặc gửi thêm |
| `submitFailed` | Bản nháp; `verificationId`; thông báo | Thử lại **cùng ý định gửi** hoặc kiểm tra trạng thái server |
| `done` | Bản nháp; `receiptId` | Xem biên nhận, bắt đầu yêu cầu mới |

Tách `verifyFailed` khỏi `submitFailed` là quan trọng. Lỗi xác minh có thể dẫn đến sửa dữ liệu; lỗi gửi có thể xảy ra **sau khi backend đã ghi thành công** nên không được mặc nhiên cho tạo một ý định gửi mới.

### 3.2. Sơ đồ chuyển trạng thái

```mermaid
stateDiagram-v2
    [*] --> editing
    editing --> editing: CHANGE / validation local
    editing --> verifying: CONTINUE [draft hợp lệ] / VERIFY
    verifying --> review: VERIFY_OK [đúng attemptId]
    verifying --> verifyFailed: VERIFY_FAILED [đúng attemptId]
    verifying --> editing: BACK / CANCEL_VERIFY
    verifyFailed --> verifying: RETRY_VERIFY / VERIFY
    verifyFailed --> editing: BACK
    review --> editing: BACK / bỏ verificationId
    review --> submitting: CONFIRM / SUBMIT
    submitting --> done: SUBMIT_OK [đúng attemptId]
    submitting --> submitFailed: SUBMIT_FAILED [đúng attemptId]
    submitFailed --> submitting: RETRY_SUBMIT / SUBMIT cùng verificationId
    done --> editing: NEW_REQUEST
```

Đường `editing → verifying` có guard kiểm tra dữ liệu cục bộ. Những event đến không đúng state hoặc sai `attemptId` là **no-op** (không chuyển và không phát command), hoặc được ghi log như một sự kiện bị từ chối ở lớp telemetry. Không tự động đưa mọi lỗi về `editing`, vì điều đó có thể đánh mất thông tin để retry an toàn.

## 4. Mô hình dữ liệu bằng discriminated union

### 4.1. Bản nháp và dữ liệu khởi tạo

```ts
export type Plan = 'basic' | 'plus';

export type Draft = Readonly<{
  fullName: string;
  email: string;
  plan: Plan;
}>;

export const EMPTY_DRAFT: Draft = {
  fullName: '',
  email: '',
  plan: 'basic',
};
```

`Readonly` giúp ngăn thay đổi thuộc tính ở vị trí đã được TypeScript kiểm tra. Nó **không deep-freeze đối tượng tại runtime**; handler phải tạo object mới khi sửa dữ liệu và không để consumer mutate qua alias.

### 4.2. Union của bảy trạng thái

```ts
export type FailureReason = 'rejected' | 'network';

export type FlowState =
  | Readonly<{
      tag: 'editing';
      draft: Draft;
      issues: readonly string[];
    }>
  | Readonly<{
      tag: 'verifying';
      draft: Draft;
      attemptId: number;
    }>
  | Readonly<{
      tag: 'verifyFailed';
      draft: Draft;
      reason: FailureReason;
    }>
  | Readonly<{
      tag: 'review';
      draft: Draft;
      verificationId: string;
    }>
  | Readonly<{
      tag: 'submitting';
      draft: Draft;
      verificationId: string;
      attemptId: number;
    }>
  | Readonly<{
      tag: 'submitFailed';
      draft: Draft;
      verificationId: string;
      reason: 'network';
    }>
  | Readonly<{
      tag: 'done';
      draft: Draft;
      receiptId: string;
    }>;

export function initialFlowState(): FlowState {
  return {
    tag: 'editing',
    draft: { ...EMPTY_DRAFT },
    issues: [],
  };
}
```

Ở `editing` không có `receiptId`; ở `done` không có `attemptId` đang chạy. Muốn dùng `state.verificationId`, TypeScript buộc code kiểm tra state thuộc nhánh có trường đó. Cách này loại bỏ nhiều điều kiện giả kiểu `if (isDone && verificationId == null)`.

### 4.3. Snapshot: sửa dữ liệu sẽ làm mất hiệu lực xác minh

Khi user ở `review` và bấm Quay lại, state mới là `editing` **không mang `verificationId`**. Nếu user sửa email, phải xác minh lại từ đầu trước khi có quyền xác nhận.

Đây là một invariant mạnh hơn việc lưu `isVerified=true` riêng biệt: không có đường hợp lệ từ `editing` tới `submitting` mà không đi qua `verifying → review`.

**Lưu ý bảo mật:** Token xác minh trong state client không tự tạo quyền truy cập. Backend phải ràng buộc token với tài khoản, bản nháp, hạn dùng và tính duy nhất của ý định gửi; không tin payload/token chỉ vì client nói rằng nó đang ở `review`.

## 5. Event và command phải được tách rời

### 5.1. Event mô tả sự kiện đã xảy ra

```ts
export type FlowEvent =
  | Readonly<{ type: 'CHANGE'; patch: Partial<Draft> }>
  | Readonly<{ type: 'CONTINUE'; attemptId: number }>
  | Readonly<{ type: 'BACK' }>
  | Readonly<{ type: 'RETRY_VERIFY'; attemptId: number }>
  | Readonly<{
      type: 'VERIFY_OK';
      attemptId: number;
      verificationId: string;
    }>
  | Readonly<{
      type: 'VERIFY_FAILED';
      attemptId: number;
      reason: FailureReason;
    }>
  | Readonly<{ type: 'CONFIRM'; attemptId: number }>
  | Readonly<{
      type: 'SUBMIT_OK';
      attemptId: number;
      receiptId: string;
    }>
  | Readonly<{
      type: 'SUBMIT_FAILED';
      attemptId: number;
      reason: 'network';
    }>
  | Readonly<{ type: 'RETRY_SUBMIT'; attemptId: number }>
  | Readonly<{ type: 'NEW_REQUEST' }>;
```

`attemptId` là **mã thứ tự của một lần thử ở client**, không phải khóa idempotency và không được dùng làm bằng chứng bảo mật. Nó giúp so khớp event trả về với lần request đang được state machine chờ.

### 5.2. Command chỉ được phát khi transition được chấp nhận

```ts
export type FlowCommand =
  | Readonly<{
      type: 'VERIFY';
      attemptId: number;
      draft: Draft;
    }>
  | Readonly<{ type: 'CANCEL_VERIFY' }>
  | Readonly<{
      type: 'SUBMIT';
      attemptId: number;
      draft: Draft;
      verificationId: string;
    }>;

export type Decision = Readonly<{
  state: FlowState;
  commands: readonly FlowCommand[];
}>;
```

Sơ đồ luồng:

```mermaid
flowchart LR
    UI[UI event] --> EV[FlowEvent]
    HTTP[HTTP outcome] --> EV
    EV --> RED[transition: pure reducer]
    S[FlowState hiện tại] --> RED
    RED --> NS[FlowState tiếp theo]
    RED --> CMD[FlowCommand]
    NS --> SIG[Angular Signal]
    CMD --> ADAPTER[Effect runner / RxJS]
    ADAPTER --> API[HTTP]
    API --> HTTP
```

Lợi ích: **reducer không thể tự gọi HTTP mỗi khi bị đọc**, và một transition không hợp lệ không tạo command. Đây là cách tránh tình huống một `computed`/`effect` vô tình phát request nhiều lần vì dependency được cập nhật.

## 6. Guard và quy tắc chuyển trạng thái

### 6.1. Validator cục bộ là hàm thuần

```ts
export function validateDraft(draft: Draft): readonly string[] {
  const issues: string[] = [];

  if (draft.fullName.trim().length < 3) {
    issues.push('Tên cần ít nhất 3 ký tự.');
  }

  // Quy tắc minh họa cho UI; backend phải validate đầy đủ.
  const email = draft.email.trim();
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    issues.push('Email không hợp lệ.');
  }

  if (draft.plan !== 'basic' && draft.plan !== 'plus') {
    issues.push('Gói dịch vụ không hợp lệ.');
  }

  return issues;
}
```

Regex email trên **không phải bộ xác thực địa chỉ email chuẩn đầy đủ**; chỉ dùng cho kiểm tra UX tối thiểu. Server cần kiểm tra lại kiểu dữ liệu, email, quyền, giới hạn và điều kiện nghiệp vụ thật.

### 6.2. Bảng transition trọng tâm

| State hiện tại | Event | Guard | State kế tiếp | Command |
| --- | --- | --- | --- | --- |
| `editing` | `CHANGE` | Luôn chấp nhận patch hợp lệ theo contract | `editing` với draft mới | Không |
| `editing` | `CONTINUE` | Draft invalid | `editing` với `issues` | Không |
| `editing` | `CONTINUE` | Draft valid | `verifying` với attempt ID | `VERIFY` |
| `verifying` | `VERIFY_OK` | Attempt khớp, token không rỗng | `review` | Không |
| `verifying` | `VERIFY_FAILED` | Attempt khớp | `verifyFailed` | Không |
| `verifying` | `BACK` | Luôn | `editing` | `CANCEL_VERIFY` |
| `verifyFailed` | `RETRY_VERIFY` | Luôn | `verifying` mới | `VERIFY` |
| `verifyFailed` | `BACK` | Luôn | `editing` | Không |
| `review` | `BACK` | Luôn | `editing`, bỏ token | Không |
| `review` | `CONFIRM` | Có token hợp lệ trong state | `submitting` | `SUBMIT` |
| `submitting` | `SUBMIT_OK` | Attempt khớp, receipt không rỗng | `done` | Không |
| `submitting` | `SUBMIT_FAILED` | Attempt khớp | `submitFailed` | Không |
| `submitFailed` | `RETRY_SUBMIT` | Dùng lại verificationId | `submitting` mới | `SUBMIT` |
| `done` | `NEW_REQUEST` | Luôn | `editing` với draft mặc định | Không |
| Bất kỳ state khác | Event không được phép hoặc attempt cũ | Không đạt | **Giữ nguyên** | **Không** |

Trong ví dụ này, `SUBMIT_FAILED` biểu diễn **không nhận được xác nhận thành công đáng tin cậy**, thường là lỗi mạng hoặc 5xx. Nó **không** khẳng định backend chưa tạo yêu cầu. Vì vậy giao diện giữ token và chỉ retry với cùng ý định, không cho sửa draft ngay như thể submission chưa từng xảy ra.

## 7. Viết reducer thuần: transition trả state và command

Hàm dưới đây là lõi mô hình. Nó không cần Angular, không gọi HTTP, không truy cập đồng hồ, và có thể kiểm thử bằng Jasmine/Vitest tùy dự án.

```ts
export function transition(
  state: FlowState,
  event: FlowEvent,
): Decision {
  const unchanged = (): Decision => ({
    state,
    commands: [],
  });

  switch (event.type) {
    case 'CHANGE': {
      if (state.tag !== 'editing') return unchanged();

      const draft: Draft = {
        ...state.draft,
        ...event.patch,
      };

      return {
        state: { tag: 'editing', draft, issues: [] },
        commands: [],
      };
    }

    case 'CONTINUE': {
      if (state.tag !== 'editing') return unchanged();

      const issues = validateDraft(state.draft);
      if (issues.length > 0) {
        return {
          state: { ...state, issues },
          commands: [],
        };
      }

      return {
        state: {
          tag: 'verifying',
          draft: state.draft,
          attemptId: event.attemptId,
        },
        commands: [{
          type: 'VERIFY',
          attemptId: event.attemptId,
          draft: state.draft,
        }],
      };
    }

    case 'BACK': {
      if (state.tag === 'verifying') {
        return {
          state: {
            tag: 'editing',
            draft: state.draft,
            issues: [],
          },
          commands: [{ type: 'CANCEL_VERIFY' }],
        };
      }

      if (state.tag === 'review' ||
          state.tag === 'verifyFailed') {
        return {
          state: {
            tag: 'editing',
            draft: state.draft,
            issues: [],
          },
          commands: [],
        };
      }

      // Không BACK trong submitting/submitFailed/done.
      return unchanged();
    }

    case 'RETRY_VERIFY': {
      if (state.tag !== 'verifyFailed') return unchanged();

      return {
        state: {
          tag: 'verifying',
          draft: state.draft,
          attemptId: event.attemptId,
        },
        commands: [{
          type: 'VERIFY',
          attemptId: event.attemptId,
          draft: state.draft,
        }],
      };
    }

    case 'VERIFY_OK': {
      if (state.tag !== 'verifying' ||
          state.attemptId !== event.attemptId ||
          !event.verificationId.trim()) {
        return unchanged();
      }

      return {
        state: {
          tag: 'review',
          draft: state.draft,
          verificationId: event.verificationId,
        },
        commands: [],
      };
    }

    case 'VERIFY_FAILED': {
      if (state.tag !== 'verifying' ||
          state.attemptId !== event.attemptId) {
        return unchanged();
      }

      return {
        state: {
          tag: 'verifyFailed',
          draft: state.draft,
          reason: event.reason,
        },
        commands: [],
      };
    }

    case 'CONFIRM': {
      if (state.tag !== 'review') return unchanged();

      return {
        state: {
          tag: 'submitting',
          draft: state.draft,
          verificationId: state.verificationId,
          attemptId: event.attemptId,
        },
        commands: [{
          type: 'SUBMIT',
          attemptId: event.attemptId,
          draft: state.draft,
          verificationId: state.verificationId,
        }],
      };
    }

    case 'SUBMIT_OK': {
      if (state.tag !== 'submitting' ||
          state.attemptId !== event.attemptId ||
          !event.receiptId.trim()) {
        return unchanged();
      }

      return {
        state: {
          tag: 'done',
          draft: state.draft,
          receiptId: event.receiptId,
        },
        commands: [],
      };
    }

    case 'SUBMIT_FAILED': {
      if (state.tag !== 'submitting' ||
          state.attemptId !== event.attemptId) {
        return unchanged();
      }

      return {
        state: {
          tag: 'submitFailed',
          draft: state.draft,
          verificationId: state.verificationId,
          reason: event.reason,
        },
        commands: [],
      };
    }

    case 'RETRY_SUBMIT': {
      if (state.tag !== 'submitFailed') return unchanged();

      return {
        state: {
          tag: 'submitting',
          draft: state.draft,
          verificationId: state.verificationId,
          attemptId: event.attemptId,
        },
        commands: [{
          type: 'SUBMIT',
          attemptId: event.attemptId,
          draft: state.draft,
          // Quan trọng: retry cùng verificationId.
          verificationId: state.verificationId,
        }],
      };
    }

    case 'NEW_REQUEST': {
      if (state.tag !== 'done') return unchanged();
      return { state: initialFlowState(), commands: [] };
    }
  }

  // Kiểm tra exhaustiveness khi thêm một FlowEvent mới.
  const _unhandled: never = event;
  return _unhandled;
}
```

### 7.1. Những tính chất quan trọng của reducer

- **Deterministic:** với cùng `state` và `event`, luôn trả cùng `Decision`.
- **Không side effect:** không gọi HTTP, không subscribe, không mutate tham số.
- **Không gọi VERIFY trên event trùng:** ở `verifying`, một `CONTINUE` thứ hai bị bỏ qua.
- **Guard kết quả:** response xác minh/gửi chỉ hợp lệ khi state đang chờ **đúng `attemptId`**.
- **Giữ verification token khi retry submit:** giảm nguy cơ tạo hai yêu cầu backend từ cùng một ý định.
- **Vô hiệu hóa token sau khi quay lại sửa:** `BACK` từ `review` chuyển sang `editing`, không có `verificationId`.
- **Không tự reset sau lỗi submit:** một lỗi mạng không chứng minh backend chưa commit.

### 7.2. Vì sao attempt ID và verification ID không được đánh đồng?

| ID | Ai cấp? | Dùng để làm gì? | Có thể dùng thay cho khóa idempotency backend? |
| --- | --- | --- | --- |
| `attemptId` | Facade client tăng theo phiên | Bỏ qua outcome cũ của request đang chạy | **Không**; số thứ tự local có thể trùng sau reload |
| `verificationId` | Backend sau xác minh | Liên kết bản nháp đã kiểm tra với một ý định submit | **Có nếu backend quy định**, xác thực và đảm bảo idempotency |
| `receiptId` | Backend sau submit thành công | Xác nhận yêu cầu đã được ghi nhận | Không phải attempt ID |
| `draft` snapshot | Client, backend cần xác thực lại | Payload gắn với token xác minh | Không phải bằng chứng quyền |

Nếu backend **không** hỗ trợ idempotency theo `verificationId`, phải thiết kế một khóa idempotency khác và giữ nó ổn định trên mọi retry. Không suy từ tên biến trong TypeScript rằng hệ thống server đã chống ghi trùng.

## 8. HTTP boundary: mapping outcome thành event, không đưa response thẳng vào state

### 8.1. API service

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export type VerificationResponse =
  | Readonly<{
      accepted: true;
      verificationId: string;
    }>
  | Readonly<{
      accepted: false;
      reason: 'not-eligible';
    }>;

export type SubmissionResponse = Readonly<{
  receiptId: string;
}>;

@Injectable({ providedIn: 'root' })
export class RequestWizardApi {
  private readonly http = inject(HttpClient);

  verify(draft: Draft): Observable<VerificationResponse> {
    return this.http.post<VerificationResponse>(
      '/api/service-requests/verify',
      draft,
    );
  }

  submit(
    draft: Draft,
    verificationId: string,
  ): Observable<SubmissionResponse> {
    return this.http.post<SubmissionResponse>(
      '/api/service-requests',
      {
        draft,
        verificationId,
      },
    );
  }
}
```

Các endpoint và contract là **giả định để học**. Ứng dụng thật phải cấu hình `provideHttpClient()`, xác thực user, kiểm tra schema response và triển khai idempotency/authorization phía backend. Không chỉ tin kiểu generic TypeScript vì JSON từ mạng vẫn là dữ liệu không đáng tin cậy.

### 8.2. Mapping kết quả xác minh

Một response `accepted:false` không phải HTTP transport error; nó là **kết quả nghiệp vụ xác minh thất bại**. Mô hình chuyển nó thành `VERIFY_FAILED(reason:'rejected')`. Một lỗi network hoặc 503 có thể thành `VERIFY_FAILED(reason:'network')`. Cả hai dẫn tới `verifyFailed` nhưng UI có thông báo khác nhau:

| Kết quả API | Event | State |
| --- | --- | --- |
| HTTP 200, `accepted:true`, token hợp lệ | `VERIFY_OK` | `review` |
| HTTP 200, `accepted:false` | `VERIFY_FAILED(rejected)` | `verifyFailed` |
| Network/HTTP 503 | `VERIFY_FAILED(network)` | `verifyFailed` |
| Response từ attempt cũ | Event bị guard từ chối | State hiện hành giữ nguyên |

Sự phân biệt giúp không hiển thị “Không đủ điều kiện” chỉ vì người dùng mất mạng. Nhưng không đưa trực tiếp stack trace/chi tiết backend nhạy cảm vào thông báo công khai.

## 9. Angular facade: Signal giữ state, command runner làm side effect

Ví dụ này dùng một `@Injectable()` được provide tại host component. Facade giữ một state machine đang hoạt động trong phạm vi màn hình và thực thi command bằng subscription có owner rõ ràng.

```ts
import {
  DestroyRef,
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';
import {
  Subscription,
  catchError,
  map,
  of,
  take,
} from 'rxjs';

// Draft, FlowState, FlowEvent, FlowCommand, RequestWizardApi,
// transition, initialFlowState và các response type đã được
// khai báo/import trong feature.

@Injectable()
export class RequestWizardFacade {
  private readonly api = inject(RequestWizardApi);
  private readonly destroyRef = inject(DestroyRef);

  private readonly machine = signal<FlowState>(
    initialFlowState(),
  );
  readonly state = this.machine.asReadonly();

  readonly canContinue = computed(() => {
    const state = this.state();
    return state.tag === 'editing' &&
      validateDraft(state.draft).length === 0;
  });

  readonly busy = computed(() => {
    const tag = this.state().tag;
    return tag === 'verifying' || tag === 'submitting';
  });

  private nextAttemptId = 0;
  private verifySub?: Subscription;
  private submitSub?: Subscription;

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.verifySub?.unsubscribe();
      this.submitSub?.unsubscribe();
    });
  }

  change(patch: Partial<Draft>): void {
    this.send({ type: 'CHANGE', patch });
  }

  continue(): void {
    this.send({
      type: 'CONTINUE',
      attemptId: ++this.nextAttemptId,
    });
  }

  back(): void {
    this.send({ type: 'BACK' });
  }

  retryVerification(): void {
    this.send({
      type: 'RETRY_VERIFY',
      attemptId: ++this.nextAttemptId,
    });
  }

  confirm(): void {
    this.send({
      type: 'CONFIRM',
      attemptId: ++this.nextAttemptId,
    });
  }

  retrySubmission(): void {
    this.send({
      type: 'RETRY_SUBMIT',
      attemptId: ++this.nextAttemptId,
    });
  }

  newRequest(): void {
    this.send({ type: 'NEW_REQUEST' });
  }

  private send(event: FlowEvent): void {
    const previous = this.machine();
    const decision = transition(previous, event);

    // State phải được cập nhật TRƯỚC khi thực thi side effect.
    // Điều này giữ đúng thứ tự ngay cả khi API mock phát đồng bộ.
    if (decision.state !== previous) {
      this.machine.set(decision.state);
    }

    for (const command of decision.commands) {
      this.execute(command);
    }
  }

  private execute(command: FlowCommand): void {
    switch (command.type) {
      case 'CANCEL_VERIFY':
        this.verifySub?.unsubscribe();
        return;

      case 'VERIFY':
        this.startVerification(command);
        return;

      case 'SUBMIT':
        this.startSubmission(command);
        return;
    }
  }

  private startVerification(
    command: Extract<FlowCommand, { type: 'VERIFY' }>,
  ): void {
    // An toàn ngay cả khi owner vô tình còn sub cũ.
    this.verifySub?.unsubscribe();

    this.verifySub = this.api.verify(command.draft).pipe(
      take(1),
      map((response): FlowEvent => {
        if (response.accepted) {
          if (typeof response.verificationId !== 'string' ||
              !response.verificationId.trim()) {
            // Response không thể dùng làm bằng chứng đã xác minh.
            return {
              type: 'VERIFY_FAILED',
              attemptId: command.attemptId,
              reason: 'network',
            };
          }

          return {
            type: 'VERIFY_OK',
            attemptId: command.attemptId,
            verificationId: response.verificationId,
          };
        }

        return {
          type: 'VERIFY_FAILED',
          attemptId: command.attemptId,
          reason: 'rejected',
        };
      }),
      catchError(() => of<FlowEvent>({
        type: 'VERIFY_FAILED',
        attemptId: command.attemptId,
        reason: 'network',
      })),
    ).subscribe(event => this.send(event));
  }

  private startSubmission(
    command: Extract<FlowCommand, { type: 'SUBMIT' }>,
  ): void {
    // Các lần retry dùng cùng verificationId nhưng attemptId mới.
    this.submitSub?.unsubscribe();

    this.submitSub = this.api.submit(
      command.draft,
      command.verificationId,
    ).pipe(
      take(1),
      map((response): FlowEvent =>
        typeof response.receiptId === 'string' &&
        response.receiptId.trim()
          ? {
              type: 'SUBMIT_OK',
              attemptId: command.attemptId,
              receiptId: response.receiptId,
            }
          : {
              // Không có biên nhận đáng tin cậy: chưa thể coi done.
              type: 'SUBMIT_FAILED',
              attemptId: command.attemptId,
              reason: 'network',
            },
      ),
      catchError(() => of<FlowEvent>({
        type: 'SUBMIT_FAILED',
        attemptId: command.attemptId,
        reason: 'network',
      })),
    ).subscribe(event => this.send(event));
  }
}
```

### 9.1. Quyền sở hữu của từng phần

| Thành phần | Phạm vi | Nhiệm vụ |
| --- | --- | --- |
| `machine: WritableSignal<FlowState>` | Private trong facade | Giữ **state hiện tại duy nhất** |
| `state = machine.asReadonly()` | Public | Cho template/consumer đọc, không trực tiếp ghi |
| `transition(...)` | Hàm thuần | Quyết định state và command |
| `verifySub` | Một phiên xác minh | Có thể hủy khi Back hoặc bị thay |
| `submitSub` | Một phiên submit | Dọn khi owner destroy; backend có thể vẫn xử lý |
| `attemptId` | Bộ đếm cục bộ | Bảo vệ outcome cũ |
| `verificationId` | Backend | Liên kết và idempotency của submission theo contract |
| `canContinue`/`busy` | `computed` | Dữ liệu UI dẫn xuất, không phải state nguồn |

**Điểm quan trọng:** facade không dùng `effect(() => api.verify(state().draft).subscribe(...))`. Nếu đưa HTTP vào effect theo dữ liệu đọc động, các lần effect chạy lại có thể khởi động request không đúng ý định; hơn nữa cần quản lý cleanup của inner subscription rất cẩn thận. Mô hình hiện tại chỉ thực hiện HTTP khi reducer **phát command hợp lệ**.

### 9.2. Vì sao update state trước khi chạy command?

Nếu API mock dùng `of(...)`, response có thể được phát **đồng bộ lúc subscribe**. Khi đó outcome `VERIFY_OK` gọi lại `send` ngay. Nếu facade chưa đặt state `verifying` trước lúc subscribe, reducer sẽ thấy `editing` và từ chối một kết quả hoàn toàn hợp lệ.

Thứ tự đúng:

1. Transition nhận `CONTINUE`.
2. Ghi state mới `verifying(attemptId=1)`.
3. Chạy `VERIFY`.
4. HTTP response hoặc mock sync tạo `VERIFY_OK(1)`.
5. Reducer nhìn thấy `verifying(1)` và chuyển sang `review`.

### 9.3. Có cần `unsubscribe` khi một HTTP đã complete?

HTTP Observable bình thường complete sau response; subscription đóng và tài nguyên được dọn. Lưu `verifySub`/`submitSub` ở đây vẫn hữu ích để:

- Hủy khi user `BACK` trong lúc xác minh đang chờ.
- Dọn khi component/facade bị destroy.
- Chống một API implementation không còn là HTTP đơn lần mà là Observable dài hạn.

`take(1)` làm contract “mỗi lần request chỉ lấy một kết quả” rõ ràng. Nếu API giả lập phát nhiều giá trị rồi không complete, consumer vẫn kết thúc sau giá trị đầu; điều đó không thay thế việc xác thực schema response.

### 9.4. Giới hạn khi submit chưa có kết quả

Nếu người dùng rời view trong lúc `submitting`, subscription client bị unsubscribe theo `DestroyRef`. **Backend có thể đã commit**. Khi người dùng quay lại, một facade mới sẽ khởi tạo ở `editing` theo ví dụ bộ nhớ cục bộ, nên **không biết** ý định cũ đã thành công hay chưa.

Với quy trình có ý nghĩa kinh tế/pháp lý, production phải lưu `verificationId`/intent và trạng thái server ở một owner bền vững, cung cấp endpoint kiểm tra trạng thái, và khôi phục workflow thay vì khởi động từ đầu một cách mù quáng. Ví dụ này minh họa state machine **trong một phiên giao diện**, không tự cam kết exactly-once xuyên reload.

## 10. Tạo component nhiều bước từ state machine

Angular template chỉ đọc một state hiện hành. Các nút gọi command ở facade; không tự set `tag` từ template.

```ts
import { Component, inject } from '@angular/core';

// RequestWizardFacade và Plan cần được import từ feature tương ứng.

@Component({
  selector: 'app-request-wizard',
  standalone: true,
  providers: [RequestWizardFacade],
  template: `
    <section aria-label="Tạo yêu cầu dịch vụ">
      @if (flow.state(); as state) {
        @switch (state.tag) {
          @case ('editing') {
            <h2>Bước 1: Nhập thông tin</h2>

            <label for="full-name">Họ tên</label>
            <input
              id="full-name"
              [value]="state.draft.fullName"
              (input)="onFullName($event)"
            />

            <label for="email">Email</label>
            <input
              id="email"
              type="email"
              [value]="state.draft.email"
              (input)="onEmail($event)"
            />

            <label for="plan">Gói dịch vụ</label>
            <select
              id="plan"
              [value]="state.draft.plan"
              (change)="onPlan($event)"
            >
              <option value="basic">Cơ bản</option>
              <option value="plus">Nâng cao</option>
            </select>

            @for (issue of state.issues; track $index) {
              <p role="alert">{{ issue }}</p>
            }

            <button
              type="button"
              [disabled]="!flow.canContinue()"
              (click)="flow.continue()"
            >
              Tiếp tục
            </button>
          }

          @case ('verifying') {
            <h2>Bước 2: Đang xác minh</h2>
            <p>Hệ thống đang kiểm tra điều kiện.</p>
            <button type="button" (click)="flow.back()">
              Quay lại sửa
            </button>
          }

          @case ('verifyFailed') {
            <h2>Không xác minh được</h2>
            <p>
              {{ state.reason === 'rejected'
                ? 'Thông tin chưa đủ điều kiện.'
                : 'Không kết nối được hệ thống kiểm tra.' }}
            </p>
            <button type="button" (click)="flow.retryVerification()">
              Thử xác minh lại
            </button>
            <button type="button" (click)="flow.back()">
              Sửa thông tin
            </button>
          }

          @case ('review') {
            <h2>Bước 3: Xem lại</h2>
            <p>Họ tên: {{ state.draft.fullName }}</p>
            <p>Email: {{ state.draft.email }}</p>
            <p>Gói: {{ state.draft.plan }}</p>
            <button type="button" (click)="flow.back()">
              Quay lại sửa
            </button>
            <button type="button" (click)="flow.confirm()">
              Xác nhận gửi
            </button>
          }

          @case ('submitting') {
            <h2>Bước 4: Đang gửi</h2>
            <p>Không gửi lại khi hệ thống chưa xác nhận.</p>
          }

          @case ('submitFailed') {
            <h2>Chưa nhận được xác nhận gửi</h2>
            <p>Yêu cầu có thể đã được xử lý. Thử lại an toàn
               với cùng mã xác minh hoặc kiểm tra trạng thái.</p>
            <button type="button" (click)="flow.retrySubmission()">
              Thử lại cùng yêu cầu
            </button>
          }

          @case ('done') {
            <h2>Hoàn tất</h2>
            <p>Biên nhận: {{ state.receiptId }}</p>
            <button type="button" (click)="flow.newRequest()">
              Tạo yêu cầu mới
            </button>
          }
        }
      }
    </section>
  `,
})
export class RequestWizardComponent {
  readonly flow = inject(RequestWizardFacade);

  onFullName(event: Event): void {
    this.flow.change({
      fullName: (event.target as HTMLInputElement).value,
    });
  }

  onEmail(event: Event): void {
    this.flow.change({
      email: (event.target as HTMLInputElement).value,
    });
  }

  onPlan(event: Event): void {
    const raw = (event.target as HTMLSelectElement).value;
    const plan: Plan = raw === 'plus' ? 'plus' : 'basic';
    this.flow.change({ plan });
  }
}
```

Code sử dụng Angular control flow `@if`/`@switch`/`@for`. Các state được TypeScript narrowing theo `tag`; template không đọc field chỉ tồn tại ở state khác. `track $index` ở danh sách **thông báo lỗi ngắn** chỉ là lựa chọn đơn giản; với danh sách entity có thể sắp xếp, cần track ID ổn định.

### 10.1. Điều kiện disabled của nút và guard ở reducer

`[disabled]="!flow.canContinue()"` hỗ trợ trải nghiệm nhưng **không thay** guard `validateDraft` trong `transition`. Test có thể gọi `flow.continue()` trực tiếp hoặc một event được phát trước khi DOM cập nhật. Reducer vẫn phải từ chối tạo `VERIFY` khi draft không hợp lệ.

### 10.2. Vì sao không cho Back ở `submitting`?

Một request ghi đã được gửi có thể đã commit, kể cả khi chưa nhận response. Nếu cho quay về sửa rồi tạo submit mới mà không đối chiếu intent, backend có thể nhận **hai yêu cầu**.

Trong UI thật, có thể cho người dùng đóng màn hình, nhưng phải làm rõ “đóng view” khác “hủy giao dịch”. Để hỗ trợ “Hủy yêu cầu” thực sự, cần **API hủy có kết quả và trạng thái backend** như một transition nghiệp vụ riêng; `unsubscribe()` phía client không đủ.

## 11. Kiểm tra invariant thay vì chỉ kiểm tra “đã tới bước cuối”

Máy trạng thái đúng cần giữ những tính chất **ở mọi thời điểm**, không chỉ có đường thành công.

### 11.1. Invariant cần có

| Mã | Invariant | Cách bảo vệ |
| --- | --- | --- |
| I1 | Chỉ có **một giai đoạn chính** hiện hành | `FlowState` union theo `tag` |
| I2 | `review` luôn có bản nháp và token xác minh | Kiểu `review` bắt buộc `verificationId` |
| I3 | Bản nháp không sửa trong `verifying`/`review`/`submitting` | `CHANGE` chỉ hợp lệ ở `editing` |
| I4 | Không thể từ `editing` gửi trực tiếp | `CONFIRM` chỉ hợp lệ ở `review` |
| I5 | Không có hai request xác minh đồng thời do click Tiếp tục lặp | `CONTINUE` thứ hai tại `verifying` là no-op |
| I6 | Response xác minh cũ không mở khóa bước review mới | So khớp `attemptId` |
| I7 | Quay lại từ review làm mất quyền xác nhận của bản nháp đã sửa | `BACK` loại `verificationId` |
| I8 | Submit chỉ có một attempt active trong một instance | `CONFIRM` chỉ hợp lệ ở `review` |
| I9 | Retry sau lỗi submit giữ nguyên ý định gửi | `verificationId` không đổi |
| I10 | `done` chỉ nhận từ `SUBMIT_OK` hợp lệ | Guard state, attempt và `receiptId` |
| I11 | Event không hợp lệ không khởi chạy tác vụ | `commands=[]` khi no-op |
| I12 | Cleanup của view không giả định backend đã rollback | Contract server và reconciliation riêng |

**Bất biến khác với UI disable.** Một button disabled có thể giúp người dùng tránh thao tác không hợp lệ, nhưng code, test, browser automation hoặc event được gửi trễ vẫn có thể gọi handler. Cần guard ở reducer/owner và xác thực nghiệp vụ ở backend.

### 11.2. State machine không loại bỏ mọi trạng thái phụ

Có thể giữ các state giao diện độc lập, chẳng hạn:

```ts
readonly helpOpen = signal(false);
readonly selectedLanguage = signal<'vi' | 'en'>('vi');
```

Nếu trạng thái này không làm thay đổi luật transition, không cần đưa chúng vào union chính. Ngược lại, khi một điều kiện UI quyết định **được phép xác nhận/gửi hay không** (ví dụ cần chấp thuận điều khoản), điều kiện đó phải nằm trong guard đáng tin cậy chứ không chỉ là cờ để đổi màu nút.

Đối với quy trình có nhiều nhánh song song thực sự, như upload file đồng thời với xác minh, có thể dùng **state machine phân cấp/orthogonal regions** hoặc state con có status riêng. Không nên nhân tất cả tổ hợp thành hàng chục tên `uploadingAndVerifyingAndSaving...` nếu các trục được quản lý độc lập.

## 12. Kiểm thử reducer thuần: chuyển trạng thái bằng sự kiện, không cần TestBed

Ưu điểm lớn của `transition` thuần là test có thể kiểm tra **đúng một bước** mà không phụ thuộc HTTP, Angular change detection, Promise hay timer.

### 12.1. Chuẩn bị dữ liệu test có kiểm soát

```ts
const VALID_DRAFT: Draft = {
  fullName: 'An Nguyen',
  email: 'an@example.test',
  plan: 'basic',
};

function editing(draft: Draft = VALID_DRAFT): FlowState {
  return {
    tag: 'editing',
    draft: { ...draft },
    issues: [],
  };
}

function makeReview(
  attemptId = 11,
  verificationId = 'V-11',
): FlowState {
  const started = transition(editing(), {
    type: 'CONTINUE',
    attemptId,
  });

  return transition(started.state, {
    type: 'VERIFY_OK',
    attemptId,
    verificationId,
  }).state;
}
```

Dữ liệu sử dụng domain `example.test` dành cho ví dụ, không phải một email người dùng thật. Từ đây có thể gọi các ca test riêng mà không phải dựng full component.

### 12.2. Input invalid không tạo command

```ts
describe('Request flow reducer', () => {
  it('không cho qua bước xác minh nếu draft invalid', () => {
    const state = editing({
      fullName: 'An',
      email: 'sai-email',
      plan: 'basic',
    });

    const decision = transition(state, {
      type: 'CONTINUE',
      attemptId: 1,
    });

    expect(decision.state.tag).toBe('editing');
    expect(decision.commands).toEqual([]);

    if (decision.state.tag === 'editing') {
      expect(decision.state.issues.length).toBeGreaterThan(0);
    }
  });
});
```

Test này quan trọng hơn chỉ assert `canContinue()===false` của component, vì nó chứng minh bản thân lõi transition không phát `VERIFY` nếu input không đạt.

### 12.3. Input hợp lệ tạo chính xác một command xác minh

```ts
it('đi từ editing sang verifying và phát đúng command', () => {
  const start = editing();

  const first = transition(start, {
    type: 'CONTINUE',
    attemptId: 7,
  });

  expect(first.state.tag).toBe('verifying');
  expect(first.commands).toEqual([{
    type: 'VERIFY',
    attemptId: 7,
    draft: VALID_DRAFT,
  }]);

  const duplicated = transition(first.state, {
    type: 'CONTINUE',
    attemptId: 8,
  });

  expect(duplicated.state).toBe(first.state);
  expect(duplicated.commands).toEqual([]);
});
```

Việc so sánh tham chiếu `toBe(first.state)` nhấn mạnh lựa chọn no-op trong reducer trả lại đúng object hiện tại. Nếu ứng dụng có log event riêng, no-op vẫn có thể tạo telemetry; nhưng **không phát lại command HTTP**.

### 12.4. Phản hồi cũ không được mở bước review

```ts
it('bỏ qua VERIFY_OK sai attemptId', () => {
  const waiting = transition(editing(), {
    type: 'CONTINUE',
    attemptId: 102,
  }).state;

  const stale = transition(waiting, {
    type: 'VERIFY_OK',
    attemptId: 101,
    verificationId: 'V-CU',
  });

  expect(stale.state).toBe(waiting);
  expect(stale.commands).toEqual([]);

  const accepted = transition(waiting, {
    type: 'VERIFY_OK',
    attemptId: 102,
    verificationId: 'V-MOI',
  });

  expect(accepted.state.tag).toBe('review');
  if (accepted.state.tag === 'review') {
    expect(accepted.state.verificationId).toBe('V-MOI');
  }
});
```

Đây là kiểm thử **logic** khi một event outcome lỗi thời được chuyển tới reducer. Với `HttpClient` đã bị unsubscribe, testing backend thường không cho `flush` lại request đã cancel; vì vậy test reducer là nơi phù hợp để **tiêm một sự kiện đến muộn có chủ đích**.

### 12.5. Quay lại khi đang xác minh phải phát lệnh hủy

```ts
it('BACK trong verifying chuyển editing và phát CANCEL_VERIFY', () => {
  const waiting = transition(editing(), {
    type: 'CONTINUE',
    attemptId: 9,
  }).state;

  const back = transition(waiting, { type: 'BACK' });

  expect(back.state.tag).toBe('editing');
  expect(back.commands).toEqual([{ type: 'CANCEL_VERIFY' }]);
});
```

Hàm reducer không tự gọi `unsubscribe()`: nó chỉ yêu cầu side-effect runner hủy. Integration test ở mục 13 sẽ kiểm tra **request thật bị hủy**.

### 12.6. Quay lại từ review làm mất token

```ts
it('BACK từ review phải xác minh lại trước khi submit', () => {
  const review = makeReview();
  const back = transition(review, { type: 'BACK' });

  expect(back.state.tag).toBe('editing');

  const illegal = transition(back.state, {
    type: 'CONFIRM',
    attemptId: 22,
  });

  expect(illegal.state).toBe(back.state);
  expect(illegal.commands).toEqual([]);

  const changed = transition(back.state, {
    type: 'CHANGE',
    patch: { plan: 'plus' },
  });

  expect(changed.state.tag).toBe('editing');
  if (changed.state.tag === 'editing') {
    expect(changed.state.draft.plan).toBe('plus');
  }

  // Token cũ không còn nằm trong state sau BACK.
});
```

Nếu chỉ lưu một boolean `isVerified` bên ngoài draft, dễ quên reset nó khi quay lại, tạo đường vòng gửi dữ liệu chưa kiểm tra. Union buộc người dùng đi lại qua `CONTINUE → VERIFY_OK`.

### 12.7. Retry submit phải giữ cùng verificationId

```ts
it('retry sau lỗi submit giữ token/idempotency key', () => {
  const review = makeReview(5, 'V-5');

  const submitting = transition(review, {
    type: 'CONFIRM',
    attemptId: 21,
  });

  const failed = transition(submitting.state, {
    type: 'SUBMIT_FAILED',
    attemptId: 21,
    reason: 'network',
  });

  expect(failed.state.tag).toBe('submitFailed');

  const retried = transition(failed.state, {
    type: 'RETRY_SUBMIT',
    attemptId: 22,
  });

  expect(retried.state.tag).toBe('submitting');
  expect(retried.commands).toEqual([{
    type: 'SUBMIT',
    attemptId: 22,
    draft: VALID_DRAFT,
    verificationId: 'V-5',
  }]);
});
```

Cùng token qua retry chỉ là **điều kiện cần** để chống ghi trùng; backend phải nhận diện token, liên kết đúng payload và trả kết quả idempotent theo hợp đồng đã định nghĩa.

### 12.8. Không thể sửa khi đang submit, không thể reset tùy tiện

```ts
it('giữ nguyên state khi nhận event không được phép', () => {
  const review = makeReview();

  const submitting = transition(review, {
    type: 'CONFIRM',
    attemptId: 31,
  }).state;

  const change = transition(submitting, {
    type: 'CHANGE',
    patch: { email: 'new@example.test' },
  });

  const back = transition(submitting, { type: 'BACK' });
  const reset = transition(submitting, { type: 'NEW_REQUEST' });

  expect(change.state).toBe(submitting);
  expect(back.state).toBe(submitting);
  expect(reset.state).toBe(submitting);

  expect(change.commands).toEqual([]);
  expect(back.commands).toEqual([]);
  expect(reset.commands).toEqual([]);
});
```

Không dùng `NEW_REQUEST` trước khi biết outcome gửi. Nếu backend cung cấp luồng hủy/truy vấn trạng thái đáng tin cậy, hãy thêm event/guard mới, không đi tắt bằng cách set `tag='editing'`.

### 12.9. Thành công hoàn tất và yêu cầu mới

```ts
it('chỉ SUBMIT_OK đúng attempt mới tạo done', () => {
  const review = makeReview();
  const waiting = transition(review, {
    type: 'CONFIRM',
    attemptId: 40,
  }).state;

  const stale = transition(waiting, {
    type: 'SUBMIT_OK',
    attemptId: 39,
    receiptId: 'R-CU',
  });

  expect(stale.state).toBe(waiting);

  const accepted = transition(waiting, {
    type: 'SUBMIT_OK',
    attemptId: 40,
    receiptId: 'R-40',
  });

  expect(accepted.state.tag).toBe('done');

  const fresh = transition(accepted.state, {
    type: 'NEW_REQUEST',
  });

  expect(fresh.state).toEqual(initialFlowState());
  expect(fresh.commands).toEqual([]);
});
```

Tập test này có thể mở rộng thành bảng-driven test với từng cặp `state × event`. Đừng chỉ thử **đường thành công**; những event bị từ chối thường là nơi xảy ra bug race và double-submit.

## 13. Kiểm thử integration: reducer, facade và HTTP cùng hoạt động

Ở mức integration, cần chứng minh side effect runner thực thi đúng command, `HttpTestingController` nhìn thấy đúng request, và `DestroyRef`/`BACK` dọn subscription thật.

### 13.1. Thiết lập TestBed

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

// RequestWizardFacade và các type đã được import từ feature.
describe('RequestWizardFacade HTTP transitions', () => {
  let facade: RequestWizardFacade;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        RequestWizardFacade,
      ],
    });

    facade = TestBed.inject(RequestWizardFacade);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  function fillValidDraft(): void {
    facade.change({
      fullName: 'An Nguyen',
      email: 'an@example.test',
      plan: 'basic',
    });
  }

  function expectVerify() {
    return http.expectOne(request =>
      request.method === 'POST' &&
      request.url === '/api/service-requests/verify',
    );
  }

  function expectSubmit() {
    return http.expectOne(request =>
      request.method === 'POST' &&
      request.url === '/api/service-requests',
    );
  }

  // Những test ở 13.2–13.7 đặt trong describe này.
});
```

Thứ tự `provideHttpClient()` rồi `provideHttpClientTesting()` là quan trọng để test backend thay thế HTTP transport. Nếu feature có interceptor, cần cung cấp cấu hình cần thiết và assert các header/params/body theo contract thực tế.

### 13.2. Draft invalid không tạo HTTP

```ts
it('không phát VERIFY nếu draft chưa hợp lệ', () => {
  facade.continue();

  expect(facade.state().tag).toBe('editing');
  http.expectNone(request =>
    request.url === '/api/service-requests/verify',
  );

  if (facade.state().tag === 'editing') {
    expect(facade.state().issues.length).toBeGreaterThan(0);
  }
});
```

Đừng chỉ kiểm tra button “Tiếp tục” disabled trong template. Test gọi thẳng facade để chứng minh guard nghiệp vụ nằm trong reducer.

### 13.3. Submit không được bắt đầu trước VERIFY_OK

```ts
it('xác minh pending không thể gửi yêu cầu', () => {
  fillValidDraft();
  facade.continue();

  const request = expectVerify();

  expect(facade.state().tag).toBe('verifying');

  facade.confirm(); // Sai state -> no-op.
  http.expectNone(req =>
    req.url === '/api/service-requests',
  );

  request.flush({
    accepted: true,
    verificationId: 'V-101',
  });

  expect(facade.state().tag).toBe('review');

  facade.confirm();
  const submit = expectSubmit();

  expect(submit.request.body).toEqual({
    draft: {
      fullName: 'An Nguyen',
      email: 'an@example.test',
      plan: 'basic',
    },
    verificationId: 'V-101',
  });

  submit.flush({ receiptId: 'R-101' });

  expect(facade.state().tag).toBe('done');
});
```

Ta kiểm tra **cả đường cấm** (`CONFIRM` khi đang verifying không tạo HTTP) lẫn đường được phép (`CONFIRM` sau `VERIFY_OK` tạo một submission với token đúng).

### 13.4. Bấm Tiếp tục hai lần không tạo hai HTTP

```ts
it('bấm Continue lặp khi verifying không duplicate request', () => {
  fillValidDraft();

  facade.continue();
  facade.continue();

  // expectOne thất bại nếu có 0 hoặc hơn 1 request phù hợp.
  const request = expectVerify();
  expect(facade.state().tag).toBe('verifying');

  request.flush({
    accepted: true,
    verificationId: 'V-102',
  });

  expect(facade.state().tag).toBe('review');
});
```

Nếu test chỉ đếm một lần gọi method component, vẫn có thể bỏ sót side effect chạy nhiều lần trong effect/subscription khác. `expectOne` chứng minh testing backend nhận đúng **một HTTP** tại mốc đó.

### 13.5. Quay lại khi verify đang chờ hủy request

```ts
it('BACK hủy request verify đang pending', () => {
  fillValidDraft();
  facade.continue();

  const requestA = expectVerify();
  expect(requestA.cancelled).toBeFalse();

  facade.back();

  expect(facade.state().tag).toBe('editing');
  expect(requestA.cancelled).toBeTrue();

  // Không flush một TestRequest đã bị cancel.
  facade.change({ plan: 'plus' });
  facade.continue();

  const requestB = expectVerify();
  expect(requestB.request.body.plan).toBe('plus');

  requestB.flush({
    accepted: true,
    verificationId: 'V-PLUS',
  });

  expect(facade.state().tag).toBe('review');
});
```

`TestRequest.cancelled` chứng minh **unsubscribe ở client**. Không chứng minh backend đã dừng kiểm tra A; request A có thể đã được server nhận trước khi client hủy. `attemptId` guard còn giúp loại các callback bị phát sai từ một adapter khác ngoài HTTP.

### 13.6. Xác minh bị từ chối rồi người dùng sửa

```ts
it('reject rồi Back vẫn cho sửa và xác minh lại', () => {
  fillValidDraft();
  facade.continue();

  expectVerify().flush({
    accepted: false,
    reason: 'not-eligible',
  });

  expect(facade.state().tag).toBe('verifyFailed');

  facade.back();
  facade.change({ email: 'new@example.test' });

  facade.continue();
  const next = expectVerify();

  expect(next.request.body.email).toBe('new@example.test');

  next.flush({
    accepted: true,
    verificationId: 'V-NEW',
  });

  expect(facade.state().tag).toBe('review');
});
```

Test này chứng minh từ lỗi xác minh quay về sửa dữ liệu được, nhưng **không giữ token cũ**. Một cách triển khai chỉ dùng cờ `verified=true` rất dễ quên reset sau Back.

### 13.7. Submit lỗi, retry cùng token, kết quả không nhân đôi

```ts
it('retry submit sau HTTP 503 vẫn dùng cùng verificationId', () => {
  fillValidDraft();
  facade.continue();

  expectVerify().flush({
    accepted: true,
    verificationId: 'V-IDEMPOTENT',
  });

  facade.confirm();

  const first = expectSubmit();
  expect(first.request.body.verificationId).toBe('V-IDEMPOTENT');

  first.flush(
    { message: 'Temporary failure' },
    { status: 503, statusText: 'Service Unavailable' },
  );

  expect(facade.state().tag).toBe('submitFailed');

  facade.retrySubmission();

  const second = expectSubmit();
  expect(second.request.body).toEqual(first.request.body);

  second.flush({ receiptId: 'R-201' });

  expect(facade.state().tag).toBe('done');
  if (facade.state().tag === 'done') {
    expect(facade.state().receiptId).toBe('R-201');
  }
});
```

Ở đây test client chứng minh **cùng payload/token** qua retry. Nó **không chứng minh backend idempotent**; cần integration/contract test phía server với hai HTTP thực cùng token, bao gồm tình huống response đầu bị mất sau khi ghi dữ liệu.

### 13.8. HTTP 200 nhưng response thiếu token hoặc biên nhận

Ngay cả khi HTTP 200, response có thể sai schema hoặc không cung cấp ID hợp lệ. Nếu adapter phát `VERIFY_OK` thiếu `verificationId` và reducer chỉ no-op, workflow có nguy cơ **kẹt ở verifying**. Facade ở mục 9 chủ động map response xác minh thiếu token thành `VERIFY_FAILED`; tương tự, submit thiếu biên nhận chuyển sang `SUBMIT_FAILED` thay vì coi là done.

```ts
it('không kẹt verifying khi response thiếu verificationId', () => {
  fillValidDraft();
  facade.continue();

  expectVerify().flush({
    accepted: true,
    verificationId: '',
  });

  expect(facade.state().tag).toBe('verifyFailed');
  http.expectNone(req =>
    req.url === '/api/service-requests',
  );
});

it('không coi submit thành công nếu thiếu receiptId', () => {
  fillValidDraft();
  facade.continue();

  expectVerify().flush({
    accepted: true,
    verificationId: 'V-KEEP',
  });

  facade.confirm();
  expectSubmit().flush({ receiptId: '' });

  expect(facade.state().tag).toBe('submitFailed');

  facade.retrySubmission();
  const retry = expectSubmit();
  expect(retry.request.body.verificationId).toBe('V-KEEP');
  retry.flush({ receiptId: 'R-KEEP' });

  expect(facade.state().tag).toBe('done');
});
```

Để đơn giản, ví dụ dùng `reason:'network'` như một lý do chung cho tình huống **không nhận được kết luận đáng tin cậy**, bao gồm response thiếu trường bắt buộc. Trong hệ thống production, nên tách rõ lỗi transport, HTTP, schema và lỗi nghiệp vụ (chẳng hạn `'invalid-response'`) để telemetry, retry và thông báo phù hợp.

## 14. Kiểm thử toàn bộ component và các chuyển đổi do DOM

Pure reducer test đúng chuyển trạng thái. HTTP facade test đúng command. Một integration test với component kiểm tra thêm:

- Nút nào xuất hiện theo `state.tag`.
- Input thực phát `CHANGE` và state mới được render.
- Khi pending, nút xác nhận chưa có; khi review, nút xác nhận mới xuất hiện.
- Sau `done`, hiển thị receipt đã được backend trả.
- Mỗi host component có facade riêng nếu `providers: [RequestWizardFacade]` được đặt ở host.

### 14.1. Test luồng người dùng từ input tới biên nhận

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

it('UI đi qua edit -> verify -> review -> submit -> done', () => {
  TestBed.configureTestingModule({
    imports: [RequestWizardComponent],
    providers: [provideHttpClient(), provideHttpClientTesting()],
  });

  const fixture = TestBed.createComponent(RequestWizardComponent);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();

  function enter(id: string, text: string): void {
    const input = fixture.nativeElement.querySelector(
      '#' + id,
    ) as HTMLInputElement;

    input.value = text;
    input.dispatchEvent(new Event('input', { bubbles: true }));
    fixture.detectChanges();
  }

  enter('full-name', 'An Nguyen');
  enter('email', 'an@example.test');

  const next = [...fixture.nativeElement.querySelectorAll('button')]
    .find((button: HTMLButtonElement) =>
      button.textContent?.includes('Tiếp tục'),
    ) as HTMLButtonElement;

  expect(next.disabled).toBeFalse();
  next.click();
  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Đang xác minh');

  http.expectOne('/api/service-requests/verify').flush({
    accepted: true,
    verificationId: 'V-301',
  });
  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Bước 3: Xem lại');

  const confirm = [...fixture.nativeElement.querySelectorAll('button')]
    .find((button: HTMLButtonElement) =>
      button.textContent?.includes('Xác nhận gửi'),
    ) as HTMLButtonElement;

  confirm.click();
  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Đang gửi');

  http.expectOne('/api/service-requests').flush({
    receiptId: 'R-301',
  });
  fixture.detectChanges();

  expect(fixture.nativeElement.textContent).toContain('R-301');

  fixture.destroy();
  http.verify();
});
```

Đây là ví dụ Jasmine/Angular TestBed trên môi trường có DOM. Trên hệ thống SSR/zoneless, chọn cơ chế ổn định change detection phù hợp; với component state sử dụng Signals được cập nhật đồng bộ trong facade, `fixture.detectChanges()` cho phép template phản ánh giá trị mới trong test.

### 14.2. Kiểm tra teardown theo đúng owner

```ts
it('destroy host đóng subscription verify đang chờ', () => {
  TestBed.configureTestingModule({
    imports: [RequestWizardComponent],
    providers: [provideHttpClient(), provideHttpClientTesting()],
  });

  const fixture = TestBed.createComponent(RequestWizardComponent);
  const http = TestBed.inject(HttpTestingController);
  const facade = fixture.componentInstance.flow;

  facade.change({
    fullName: 'An Nguyen',
    email: 'an@example.test',
    plan: 'basic',
  });
  facade.continue();

  const pending = http.expectOne(
    '/api/service-requests/verify',
  );

  fixture.destroy();

  expect(pending.cancelled).toBeTrue();
  http.verify();
});
```

Vì facade được provide tại host component nên `DestroyRef` của facade được hủy theo injector host. Nếu chuyển facade thành `providedIn:'root'`, một `fixture.destroy()` của component **không còn đồng nghĩa hủy root service**; test phải phản ánh lại owner thực tế.

### 14.3. Không nên thử flush response trên request đã cancel

Khi `BACK` khiến Angular unsubscribe `HttpClient`, `TestRequest.cancelled` có thể là `true`. Kiểm thử không nên gọi `flush` lên chính request đó để chứng minh “response cũ về sau”; testing backend có thể không cho flush request cancelled. Hãy:

1. Assert request A cancelled trong integration test.
2. Tiêm outcome A lỗi thời trực tiếp vào **reducer thuần** để kiểm tra guard `attemptId`.
3. Nếu cần thử thứ tự mạng đảo chiều giữa **hai request thực sự còn hoạt động**, sử dụng một luồng `mergeMap` có hai request song song và `flush(B)` trước `flush(A)`; đó là kịch bản concurrency khác.

## 15. RxJS là bộ điều phối command, không thay thế mô hình state

Facade ở mục 9 tự sở hữu hai subscription. Với workflow phức tạp, có thể chuyển execution của command sang RxJS mà vẫn giữ **reducer thuần**.

### 15.1. Dùng `switchMap` để thay phiên VERIFY

Một pattern là một Subject dành riêng cho việc **bắt đầu hoặc hủy phiên xác minh**, không dùng `toObservable(state)` để suy từng command.

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  EMPTY,
  Subject,
  catchError,
  map,
  of,
  switchMap,
  take,
} from 'rxjs';

type VerifyCommand = Extract<FlowCommand, { type: 'VERIFY' }>;

// Snippet đặt trong một coordinator class đã có api và dispatch(event).
private readonly destroyRef = inject(DestroyRef);
private readonly verifyRequests = new Subject<VerifyCommand | null>();

constructor() {
  this.verifyRequests.pipe(
    switchMap(command => {
      if (command === null) return EMPTY; // Hủy inner hiện tại.

      return this.api.verify(command.draft).pipe(
        take(1),
        map((response): FlowEvent =>
          response.accepted
            ? {
                type: 'VERIFY_OK',
                attemptId: command.attemptId,
                verificationId: response.verificationId,
              }
            : {
                type: 'VERIFY_FAILED',
                attemptId: command.attemptId,
                reason: 'rejected',
              },
        ),
        catchError(() => of<FlowEvent>({
          type: 'VERIFY_FAILED',
          attemptId: command.attemptId,
          reason: 'network',
        })),
      );
    }),
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(event => this.dispatch(event));
}

startVerify(command: VerifyCommand): void {
  this.verifyRequests.next(command);
}

cancelVerify(): void {
  this.verifyRequests.next(null);
}
```

Đoạn này là **biến thể thay cho `verifySub` của facade**, không ghép cả hai cơ chế vào cùng một instance. `dispatch` là method coordinator gọi reducer/owner; snippet minh họa cách giữ `switchMap` là owner của inner request.

**Điểm quan trọng:** `takeUntilDestroyed` đặt **sau `switchMap`** nên khi owner destroy, cả subscription tới outer Subject và inner HTTP hiện hành bị unsubscribe. Nếu đặt trước `switchMap`, việc outer complete không nhất thiết hủy ngay inner đang hoạt động.

### 15.2. Chọn operator theo ý nghĩa command

| Loại command | Operator/chiến lược | Điều cần kiểm thử |
| --- | --- | --- |
| Xác minh draft mới thay draft cũ | `switchMap` | Hủy xác minh A khi B bắt đầu hoặc Back |
| Làm mới màn hình, tránh refresh chồng | `exhaustMap` | Bị bỏ qua khi đang có request |
| Gửi nhiều nhiệm vụ độc lập và phải giữ thứ tự | `concatMap` | Không mở B trước khi A hoàn tất |
| Xử lý nhiều nhiệm vụ song song độc lập | `mergeMap` giới hạn concurrency | Response có thể đảo thứ tự, reducer phải có key |
| Submit một intent có rủi ro commit backend | Guard state + idempotency + reconciliation | Double-click, retry sau mất response, không ghi trùng |

Với submit nhiều bước, **không đủ** chỉ thay `mergeMap` bằng `switchMap` hoặc `exhaustMap`. Cần quyết định nghiệp vụ: lệnh ghi có thể chạy đến đâu, retry có an toàn không, và kết quả nào của backend là có thẩm quyền.

### 15.3. Vì sao không biến từng trạng thái Signal thành event command?

```ts
// Không dùng state change như nhật ký command.
const state$ = toObservable(this.machine);
```

`toObservable` phản ánh state Signal **sau khi Angular ổn định**, không bảo đảm phát mọi giá trị trung gian của nhiều lần `set` đồng bộ. Nếu quy trình bắt buộc phát command đúng một lần cho mỗi transition được chấp nhận, hãy phát command từ **kết quả gọi reducer** hoặc dùng action stream. State Signal chỉ dùng để đọc snapshot hiện tại cho UI.

Một click không phải một snapshot lâu dài; cùng một nút có thể được bấm hai lần với payload giống nhau, trong khi `signal.set(sameValue)` không tự trở thành hai sự kiện.

## 16. Kết hợp Reactive Forms và Signals theo một nguồn sự thật

Ví dụ UI ở mục 10 gửi event `CHANGE` cho từng input và giữ draft trong state machine. Với biểu mẫu phức tạp có validators, `dirty`, `touched`, `pending` và `updateOn`, Angular `FormGroup` thường phù hợp hơn để làm **owner của draft đang nhập**.

### 16.1. Hai kiến trúc đều hợp lệ, không nên ghép bừa

| Kiến trúc | Owner bản nháp khi nhập | Machine nhận gì? |
| --- | --- | --- |
| **A: Machine owns draft** (ví dụ chính) | `editing.draft` trong `FlowState` | `CHANGE(patch)` trên mỗi tương tác |
| **B: Reactive Form owns draft** | `FormGroup` | Snapshot đã validate tại event `CONTINUE`; machine sở hữu snapshot cố định khi verifying/review |

Ở kiến trúc B, cần **điều chỉnh kiểu và reducer** tương ứng: state `editing` có thể không cần bản sao writable của draft; event `CONTINUE` mang `draft: form.getRawValue()` sau khi `form.valid`, còn `verifying`/`review` giữ bản nháp snapshot đã xác nhận. Không lưu hai bản draft rồi dùng hai effect để đồng bộ qua lại.

### 16.2. Ví dụ lấy snapshot tại bước tiếp tục

```ts
import { FormControl, FormGroup, Validators } from '@angular/forms';

const form = new FormGroup({
  fullName: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.minLength(3)],
  }),
  email: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.email],
  }),
  plan: new FormControl<Plan>('basic', {
    nonNullable: true,
  }),
});

function submitDraftForVerification(): Draft | null {
  form.markAllAsTouched();

  // PENDING cũng phải bị chặn.
  if (form.status !== 'VALID') return null;

  return { ...form.getRawValue() };
}
```

Hàm này trả **snapshot** để event `CONTINUE_WITH_DRAFT` của kiến trúc B xử lý; nó không tương ứng trực tiếp với `CONTINUE` của reducer chính nếu chưa chỉnh mô hình. Phân biệt rõ hai kiến trúc giúp tránh trạng thái `form.value` mới nhưng `machine.draft` vẫn cũ.

### 16.3. Khi form có async validator

Nếu `FormGroup.pending===true`, người dùng chưa thể chuyển sang bước xác minh cuối cùng chỉ dựa vào `!form.invalid`, vì lúc pending cả `valid` và `invalid` có thể false. Guard đúng:

```ts
if (form.status !== 'VALID') {
  // Ở PENDING/INVALID/DISABLED: không phát CONTINUE.
  return;
}
```

Validation của form ở client và xác minh nghiệp vụ tại server là **hai tầng**. Ngay cả khi form VALID, backend vẫn kiểm tra điều kiện trong `VERIFY`; không được dùng `FormGroup.valid` thay cho token xác minh do backend cấp.

## 17. NgRx: state machine trong reducer, HTTP trong Effect

Nếu workflow cần chia sẻ qua nhiều màn hình, có history/telemetry, nhiều actor hoặc yêu cầu truy xuất actions, có thể đưa state và events vào NgRx Store.

### 17.1. Một cách tổ chức

```text
Người dùng
  -> NgRx action (draftChanged / continueRequested / backRequested)
  -> reducer tính FlowState tiếp theo
  -> Effect nhận command/action được chấp nhận
  -> HTTP outcome (verifySucceeded / verifyFailed / submitSucceeded)
  -> reducer kiểm tra state và attemptId
  -> selector dựng view model
```

Trong NgRx, phải bảo đảm **Effect không gọi HTTP chỉ vì action `continueRequested` xuất hiện nếu reducer đã từ chối transition**. Có thể dùng một tầng điều phối phát action command riêng sau khi guard được chấp nhận, hoặc cho Effect chọn state mới/đối chiếu `attemptId` và chỉ gọi HTTP khi state tương ứng đang verifying. Không đơn giản “mọi CONTINUE action đều tạo verify HTTP”.

### 17.2. Sketch Effect có cancellation

```ts
// Sketch: action creators và state selector của feature
// cần được khai báo theo quy ước NgRx của dự án.
// imports ví dụ: Actions, createEffect, ofType, Store,
// switchMap, takeUntil, catchError, map, of.

readonly verify$ = createEffect(() => this.actions$.pipe(
  ofType(verifyCommandIssued),
  switchMap(({ attemptId, draft }) =>
    this.api.verify(draft).pipe(
      map(response =>
        response.accepted
          ? verifySucceeded({
              attemptId,
              verificationId: response.verificationId,
            })
          : verifyFailed({ attemptId, reason: 'rejected' }),
      ),
      catchError(() => of(
        verifyFailed({ attemptId, reason: 'network' }),
      )),
      takeUntil(this.actions$.pipe(
        ofType(verifyCancelled),
      )),
    ),
  ),
));
```

**Giới hạn của sketch:** `verifyCommandIssued` là action **chỉ phát sau khi reducer/điều phối chấp nhận chuyển sang verifying**. `verifyCancelled` phát khi người dùng Back khỏi phiên đang verify. Nếu nhiều workflow song song, phải key cancellation theo `flowId/attemptId`, không dùng một action cancel chung để hủy nhầm tất cả. Với root Effects, cần thêm quy tắc dọn khi logout/đổi phiên.

### 17.3. Reducer vẫn cần guard outcome cũ

Ngay cả khi `switchMap` đã unsubscribe inner A, một action success cũ có thể đến từ cache, action tái phát, thao tác thủ công hoặc side effect khác. Reducer vẫn kiểm tra:

```ts
if (state.tag !== 'verifying' ||
    event.attemptId !== state.attemptId) {
  return state;
}
```

NgRx Effect quyết định **tác vụ bất đồng bộ nào còn hoạt động**; reducer quyết định **outcome nào được chấp nhận vào state**. Hai tầng phòng vệ bổ sung nhau, không trùng vai trò.

### 17.4. Lưu state machine trong Store không đồng nghĩa workflow bền vững

Một Store ở client có thể mất state khi reload. Nếu nghiệp vụ cần tiếp tục trên thiết bị khác hoặc sau crash, backend nên lưu workflow state, version và lịch sử transition quan trọng. Client Store trở thành cache của workflow đã được backend xác nhận; hydration phải xử lý version/permission, không phục hồi mù quáng một `submitting` cũ rồi tự tạo lại POST mới.

## 18. Race, retry, bảo mật và khả năng khôi phục

### 18.1. Thứ tự response không quyết định thứ tự chấp nhận state

Giả sử A và B được xác minh ở hai phiên khác nhau:

```text
A: attemptId = 101    --HTTP pending----(trả muộn)-->
                       \
B: attemptId = 102       ----HTTP----(trả sớm)-->

Máy trạng thái hiện tại: verifying(attemptId=102)

VERIFY_OK(101) -> không đổi state
VERIFY_OK(102) -> review với token của B
```

Ở integration test có cancellation, request A thường đã bị unsubscribe và không nên flush lại. Ở unit test reducer, ta có thể tạo outcome 101 và 102 theo thứ tự bất kỳ để chứng minh guard. Nếu nhiều workflow độc lập có thể chạy cùng lúc, `attemptId` cần kết hợp với **flow instance ID** để không nhầm giữa hai phiên.

### 18.2. Retry lệnh ghi: khi HTTP 503 không đồng nghĩa chưa commit

Một timeline có thể xảy ra:

```text
t0: client POST /service-requests {verificationId:'V-5'}
t1: backend ghi request thành công với receipt R-5
t2: mạng mất response -> client nhận error
t3: client state submitFailed
t4: user retry với cùng verificationId='V-5'
t5: backend nhận diện cùng ý định, trả receipt R-5
```

Nếu backend không có idempotency, t4 có thể ghi request thứ hai. Vì vậy **`retry`/`switchMap`/`unsubscribe` phía Angular không đủ**. Với thao tác quan trọng, cần:

- Khóa idempotency bền vững do backend chấp nhận.
- Mapping khóa tới đúng người dùng và payload, có thời hạn/retention rõ ràng.
- Cách tra `status` theo intent/token sau timeout.
- Phản hồi nhất quán cho retry cùng ý định.
- Không tự động tạo token mới khi người dùng chỉ muốn “Thử lại”.
- Backend áp dụng transaction, uniqueness và authorization phù hợp.

### 18.3. Khi nào cho phép Back/Cancel trong bước gửi?

Có ba khái niệm khác nhau:

| Hành động | Client có thể làm? | Có nghĩa backend bị hủy? |
| --- | --- | --- |
| Đóng màn hình | Có, hủy subscription view | **Không** |
| Ngừng chờ response của HTTP | Có thể unsubscribe | **Không** |
| Hủy giao dịch/yêu cầu đã gửi | Chỉ khi API/domain hỗ trợ | Cần outcome xác nhận từ backend |

Ví dụ chính không có `BACK` từ `submitting` để tránh gây ảo tưởng “quay lại là chưa gửi”. Nếu sản phẩm cần chức năng hủy, hãy bổ sung các trạng thái như `cancelling`, `cancelled` và `cancelFailed`, cùng endpoint/domain guard chứ không chỉ set state bằng client.

### 18.4. Version và cập nhật đồng thời

Nếu nhiều tab/trình duyệt cùng sửa một hồ sơ, `attemptId` local không đủ đảm bảo không có race backend. Cần `version`/ETag hoặc optimistic concurrency phía server:

```text
Client A đọc workflow version 4.
Client B cập nhật lên version 5.
Client A gửi lệnh với version 4.
Backend từ chối conflict hoặc yêu cầu đọc lại trước khi chuyển.
```

Client nên có state `conflict` hoặc một đường tái tải/reconcile rõ, không ép state từ version cũ tiến thẳng qua guard địa phương. Với quy trình có bước pháp lý/tài chính, điều kiện chuyển phải được server xác nhận.

### 18.5. Logging và telemetry

Nên log sự kiện **được chấp nhận và bị từ chối** có chủ đích:

```ts
type TransitionLog = Readonly<{
  previousTag: FlowState['tag'];
  eventType: FlowEvent['type'];
  nextTag: FlowState['tag'];
  accepted: boolean;
  attemptId?: number;
}>;
```

Đừng ghi email, token xác minh hay payload nhạy cảm vào console/telemetry nếu không cần; đặc biệt không lưu token idempotency trong analytics không kiểm soát quyền. Chỉ log metadata và một correlation ID phù hợp; với dữ liệu audit quan trọng cần lưu bền vững bên server.

### 18.6. Quản lý thời gian và timeout

Nếu verify có thể treo, một pipeline có thể thêm `timeout` để chuyển sang `verifyFailed`:

```ts
import { timeout } from 'rxjs';

const verified$ = api.verify(draft).pipe(
  timeout({ first: 10_000 }),
);
```

`timeout` ngắt subscription khi hết thời gian mà chưa nhận emission và phát lỗi để chuyển thành event `VERIFY_FAILED(network)`. Nếu muốn retry tự động, phải giới hạn số lần/độ trễ và giữ `attemptId`/business semantics. Test bằng `fakeAsync` hoặc scheduler ảo, không dùng `setTimeout` ngoài đời.

## 19. Bài thực hành: xác minh, quay lại, retry và outcome muộn

Tình huống: người dùng tạo yêu cầu dịch vụ với bản nháp ban đầu rỗng, chọn gói basic hoặc plus. API xác minh trả token backend; API gửi yêu cầu sử dụng token đó để nhận diện **một ý định ghi**.

### 19.1. Dữ kiện của bài toán

| Mốc logic | Sự kiện | Dữ kiện | Kỳ vọng cần suy luận |
| --- | --- | --- | --- |
| `t0` | Khởi tạo | Draft rỗng, plan basic | `editing` |
| `t1` | `CONTINUE(100)` | Draft chưa hợp lệ | Ở lại `editing`, không VERIFY |
| `t2` | `CHANGE` | name An Nguyen, email an@example.test | `editing`, draft hợp lệ |
| `t3` | `CONTINUE(101)` | API A pending | `verifying(101)`, một VERIFY |
| `t4` | `BACK` | A vẫn chờ | `editing`, CANCEL_VERIFY A |
| `t5` | `CHANGE` plan plus rồi `CONTINUE(102)` | API B pending | `verifying(102)` |
| `t6` | Outcome cũ `VERIFY_OK(101, V-OLD)` được mô phỏng ở reducer | Không thuộc attempt đang chờ | State không đổi |
| `t7` | `VERIFY_OK(102, V-PLUS)` | Backend xác minh B thành công | `review` với V-PLUS |
| `t8` | `BACK` rồi `CONTINUE(103)` | Muốn kiểm tra lại sau khi rời review | `verifying(103)`, token cũ không còn trong state |
| `t9` | `VERIFY_OK(103, V-FINAL)` | Xác minh lại thành công | `review` với V-FINAL |
| `t10` | `CONFIRM(104)` | POST S1 pending | `submitting(104)` với V-FINAL |
| `t11` | `SUBMIT_FAILED(104)` | Mất response/HTTP 503 | `submitFailed`, vẫn giữ V-FINAL |
| `t12` | `RETRY_SUBMIT(105)` | POST S2 cùng V-FINAL | `submitting(105)` |
| `t13` | `SUBMIT_OK(105, R-77)` | Backend trả biên nhận | `done` với R-77 |
| `t14` | Outcome cũ `SUBMIT_OK(104, R-CU)` được mô phỏng | Không thuộc attempt hiện hành | Không thay `done` |

`t6` và `t14` là **event chủ động tiêm vào reducer để kiểm thử guard**; **không** yêu cầu flush một HTTP request đã bị cancel trong `HttpTestingController`. Tất cả mốc là logic events, không giả định thời gian thực hoặc scheduler cụ thể.

### 19.2. Yêu cầu thực hành

1. Dựng sơ đồ FSM với đầy đủ bảy trạng thái, guard và đường retry/hủy được phép.
2. Định nghĩa `FlowState` bằng union và `FlowEvent` có `attemptId` ở mọi HTTP outcome.
3. Viết `validateDraft` thuần. Chứng minh `CONTINUE(100)` với bản nháp rỗng không tạo command.
4. Viết reducer `transition` không làm side effect; trả `Decision` với `commands`.
5. Ở `t3` và `t5`, xác định những `VERIFY` được phép mở, và vì sao `BACK` ở `t4` phải unsubscribe A.
6. Ở `t6`, chứng minh outcome của attempt 101 không đổi `verifying(102)`.
7. Ở `t8`, chứng minh token V-PLUS bị loại khỏi state sau khi quay lại sửa/đi qua editing.
8. Ở `t11–t13`, chứng minh retry S2 dùng lại **V-FINAL** và outcome thành công mang `receiptId=R-77`.
9. Viết test pure cho click tiếp tục lặp, event sai state, outcome cũ, token sau Back và retry submit.
10. Dùng Angular `HttpTestingController` kiểm tra số HTTP, `TestRequest.cancelled` khi Back, response xác minh, HTTP 503 khi submit và POST retry cùng token.
11. Tạo component đọc `state()` theo `tag` và chỉ hiện thao tác hợp lệ. Test từ DOM: nhập dữ liệu, Next, review, Confirm, done.
12. Giải thích rủi ro nếu trình duyệt reload giữa `submitting` và vì sao hệ thống thật cần API tra cứu trạng thái của intent đã gửi.

### 19.3. Gợi ý tự đối chiếu

- `t1` không có HTTP vì guard cục bộ từ chối draft rỗng.
- `t3` phát một `VERIFY(101)`. `t4` chuyển về editing và phát `CANCEL_VERIFY`; `TestRequest.cancelled` phải thành true ở phía client.
- `t5` với plan plus phát `VERIFY(102)`. `VERIFY_OK(101)` đến sau bị từ chối do attempt ID không khớp.
- `t7` chuyển sang review với token V-PLUS; `CONFIRM` chỉ hợp lệ từ review, không từ editing/verifying.
- `t8` Back từ review loại token. Sau `CONTINUE(103)`, phải xác minh lại dù draft chưa thay đổi.
- `t9` token mới là V-FINAL. `CONFIRM(104)` tạo đúng một `SUBMIT`.
- `t11` lỗi mạng không chứng minh backend chưa commit; `submitFailed` giữ V-FINAL.
- `t12` `RETRY_SUBMIT(105)` phát `SUBMIT` với cùng draft và V-FINAL, chỉ attempt local thay đổi.
- `t13` backend trả R-77; state `done`. Outcome từ attempt 104 ở `t14` không làm thay biên nhận.
- Nếu user bấm Confirm lần hai khi `submitting`, reducer phải no-op và không mở POST mới.
- `attemptId` chặn callback cũ ở client; **idempotency backend** mới bảo vệ ghi trùng qua retry/reload.

## 20. Checklist review state machine đa bước

- [ ] Đã liệt kê đầy đủ các giai đoạn chính, các event và đường chuyển hợp lệ.
- [ ] Dùng discriminated union thay cho nhiều boolean độc lập gây tổ hợp mâu thuẫn.
- [ ] Mỗi state chỉ chứa dữ liệu có nghĩa ở state đó; token/receipt không tồn tại tùy tiện ở mọi nhánh.
- [ ] Có guard cục bộ và validation nghiệp vụ từ backend; không coi frontend validation là bảo mật.
- [ ] Reducer/transition là hàm thuần, deterministic, không gọi HTTP hoặc mutate state.
- [ ] Event không hợp lệ và click lặp không tạo thêm command/request.
- [ ] Command HTTP chỉ được thực hiện sau transition được chấp nhận.
- [ ] State mới được ghi trước khi chạy command có thể phát response đồng bộ trong test.
- [ ] Outcome có attempt ID và chỉ được chấp nhận khi state còn chờ đúng attempt.
- [ ] `BACK` trong lúc xác minh unsubscribe request cũ; test kiểm tra `cancelled`.
- [ ] `BACK` từ review loại token xác minh; sửa draft phải xác minh lại.
- [ ] Submit không thể được gọi từ editing/verifying/verifyFailed.
- [ ] Retry submit giữ cùng ý định/idempotency key; backend có contract chống ghi trùng.
- [ ] Không coi unsubscribe POST là backend rollback.
- [ ] Có cách reconcile trạng thái server khi response submit không rõ hoặc view bị destroy/reload.
- [ ] `Signal` giữ snapshot hiện hành; không dựa vào `toObservable(state)` để phát mọi command.
- [ ] RxJS `switchMap`/`concatMap`/`exhaustMap` chọn theo semantics nghiệp vụ và cleanup đúng phạm vi.
- [ ] Nếu dùng Reactive Forms, đã chỉ định nguồn sự thật cho draft và chặn đi tiếp khi `PENDING`.
- [ ] Nếu dùng NgRx, Effect chỉ chạy sau khi transition hợp lệ và reducer vẫn guard outcome.
- [ ] Test bao gồm transition hợp lệ, chuyển bị từ chối, retry, out-of-order event, teardown và UI theo state.
- [ ] Dữ liệu/token nhạy cảm không bị rò qua log, URL hoặc cache sai phạm vi.
- [ ] Nếu workflow cần tồn tại lâu dài, state/version được lưu và xác thực ở backend.

**Ghi nhớ:** State machine cho luồng nhiều bước không chỉ là một biến `currentStep`. Nó là **hợp đồng về trạng thái hợp lệ, event, guard và side effect**. Mô hình hóa bằng TypeScript union, giữ `transition` thuần, phát command từ transition được chấp nhận, dùng Signals cho snapshot UI và RxJS cho tác vụ bất đồng bộ. Kiểm tra `attemptId` để bỏ qua outcome cũ; giữ idempotency key khi retry thao tác ghi; và nhớ rằng hủy subscription phía Angular **không** hủy được một giao dịch backend đã commit. Khi những quy tắc ấy có test, workflow nhiều bước mới đáng tin cậy trước thao tác nhanh, HTTP chậm, lỗi mạng và điều hướng bất ngờ.

