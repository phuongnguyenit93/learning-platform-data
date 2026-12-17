# Thiết kế action hoặc command theo sự kiện có ý nghĩa nghiệp vụ

Trong ứng dụng cho thuê thiết bị, một người dùng nhập số ngày thuê rồi nhấn **“Gửi yêu cầu thuê”**. Ở cấp giao diện, đó là một cú click; ở cấp nghiệp vụ, đó là **ý định gửi một yêu cầu thuê cụ thể**. Một thời gian sau, API có thể xác nhận đã tạo yêu cầu, từ chối do thiết bị không còn sẵn, hoặc gặp lỗi kết nối. Nếu chỉ mô hình hóa toàn bộ quá trình bằng những lệnh chung chung như `setLoading(true)`, `setData(response)` hay `updateState({ ... })`, chúng ta đánh mất câu trả lời quan trọng nhất: **điều gì đã được yêu cầu, điều gì thực sự xảy ra và điều gì được phép xảy ra tiếp theo?**

Bài thuộc chương **Thiết kế trạng thái** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng tới tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề ở đây là **đặt tên, cấu trúc và điều phối action/command theo sự kiện có ý nghĩa nghiệp vụ**, để một màn hình reactive có thể giải thích và kiểm thử được hành vi của chính nó.

Tình huống xuyên suốt: người dùng chọn thiết bị `E-14`, chọn `3` ngày thuê và gửi yêu cầu. Backend có thể trả biên nhận `R-101`. Các mã này chỉ là dữ liệu học tập; ví dụ không giả định một đơn hàng thật. Khi xây ứng dụng thực, **server** phải kiểm tra quyền của tài khoản, tính khả dụng, giới hạn số ngày và tính duy nhất của yêu cầu. Các đoạn mã TypeScript dùng Angular Signals, RxJS 7 và kiểu phân biệt bằng trường `kind`; khi dùng `HttpClient`, ứng dụng phải cấu hình `provideHttpClient()`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **state**, **ý định (command)**, **sự kiện đã xảy ra (event/fact)** và **action trong NgRx**.
2. Đặt tên action/command bằng ngôn ngữ nghiệp vụ thay vì thao tác kỹ thuật như `SET_DATA` hoặc `UPDATE_FLAG`.
3. Thiết kế payload có đủ bối cảnh: ID thực thể, số liệu đầu vào, mã tương quan và phiên/ngữ cảnh đang xử lý.
4. Mô hình hóa kết quả của một command bằng các event `started/succeeded/failed` và state union không chứa tổ hợp vô nghĩa.
5. Viết hàm chuyển trạng thái **thuần, có guard**, rồi dùng cùng tư duy với Signals facade hoặc NgRx reducer.
6. Chọn `exhaustMap`, `concatMap`, `switchMap` hoặc `mergeMap` theo **chính sách nghiệp vụ**, không theo thói quen.
7. Nhận biết sự khác biệt giữa **state snapshot** và **mỗi lần người dùng phát lệnh**; tránh làm mất command qua Signal stabilization.
8. Xử lý phản hồi cũ, retry, idempotency, scope/epoch và ranh giới bảo mật.
9. Kiểm thử tên sự kiện, thứ tự phát, transition, số request, cancellation và các trường hợp bị chặn.

## 2. Từ tương tác UI đến nghiệp vụ: bốn lớp cần phân biệt

Một hành động có thể được diễn đạt ở nhiều mức. Hãy nhìn cùng một tình huống qua bốn lớp:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **UI event** | Người dùng đã tương tác với thành phần nào? | Nút `click`, input `valueChanges`, chọn tab |
| **Command (ý định)** | Hệ thống được yêu cầu làm gì? | `SubmitRentalRequest` cho thiết bị E-14, 3 ngày |
| **Outcome/event (sự kiện thực tế)** | Kết quả gì đã được ghi nhận? | `RentalRequestSubmitted` với biên nhận R-101, hoặc `SubmissionFailed` |
| **State** | Hệ thống hiện đang biết điều gì? | `editing`, `submitting`, `submitted`, `failure` |

```mermaid
flowchart TD
  A[UI: nhấn Gửi yêu cầu thuê] --> B[Command: SubmitRentalRequest]
  B --> C{Kiểm tra ý định tại client}
  C -->|Không hợp lệ| D[UI validation, không gửi HTTP]
  C -->|Hợp lệ| E[RxJS: gửi command qua HttpClient]
  E --> F{Kết quả}
  F -->|Backend xác nhận| G[Event: SubmissionSucceeded]
  F -->|Lỗi/từ chối| H[Event: SubmissionFailed]
  G --> I[Reducer: state submitted]
  H --> J[Reducer: state failure]
  I --> K[Template đọc VM]
  J --> K
```

Sơ đồ không khẳng định mọi hệ thống phải có một lớp riêng cho từng ô. Một component nhỏ có thể xử lý UI event và tạo command; một facade có thể giữ luồng điều phối và state. Điều quan trọng là **ngữ nghĩa được giữ lại**.

### Command và event không đồng nghĩa

- **Command** diễn đạt một yêu cầu hướng tới tương lai: “Hãy gửi yêu cầu thuê thiết bị này”. Nó có thể bị từ chối, thất bại hoặc chưa được xử lý.
- **Event/fact** diễn đạt điều đã được ghi nhận: “Yêu cầu đã được máy chủ xác nhận”. Không được đặt tên một sự kiện `Submitted` ngay tại thời điểm vừa click, vì lúc đó nghiệp vụ chưa thành công.
- **State** diễn đạt ảnh chụp hiện tại từ những thay đổi đã có, chứ không phải hàng đợi tự nhiên của mọi lệnh.
- **NgRx action** là thông điệp được `Store.dispatch(...)` phát vào hệ thống NgRx. Nó có thể đại diện **command** (ví dụ `Submit Requested`), **event** (`Submit Succeeded`) hoặc thông báo UI khác. Tên kiểu thư viện không tự quyết định ngữ nghĩa nghiệp vụ.

Trong tài liệu này, tên `Submitted` chỉ dùng cho **kết quả thành công đã được API xác nhận**; tên `SubmitRequested` dùng cho ý định. Tên chính xác là một phần của hợp đồng hệ thống, không chỉ là sở thích phong cách viết.

## 3. Đặt tên theo động từ và kết quả nghiệp vụ

Một action/command tốt phải cho người đọc hiểu điều xảy ra mà không cần mở mã reducer. So sánh:

| Tên quá kỹ thuật hoặc mơ hồ | Tên diễn đạt nghiệp vụ rõ hơn | Vì sao tốt hơn |
|---|---|---|
| `SET_LOADING` | `RentalSubmissionStarted` | Biết đây là pha gửi yêu cầu thuê |
| `UPDATE_STATE` | `RentalDraftChanged` | Biết phần nghiệp vụ nào thay đổi |
| `SAVE_CLICKED` | `SubmitRentalRequestRequested` | Không buộc domain phụ thuộc nút |
| `SET_RESPONSE` | `RentalRequestSubmitted` | Chỉ dùng sau khi có xác nhận thành công |
| `SET_ERROR` | `RentalSubmissionFailed` | Biết lỗi thuộc hoạt động nào |
| `RESET_ALL` | `RentalComposerResetForSession` | Có lý do reset và phạm vi |
| `DELETE_ITEM` | `RentalRequestCancellationRequested` | Phân biệt yêu cầu hủy nghiệp vụ với xóa dữ liệu UI |

**Không phải mọi `click` đều đáng thành action toàn hệ thống.** Nút mở tooltip, bật accordion hay đổi màu tạm thời có thể chỉ thay Signal cục bộ. Khi một tương tác **khởi phát nghiệp vụ, thay đổi dữ liệu chia sẻ, tạo request hoặc cần kiểm toán**, command/action có ý nghĩa hơn.

Trường hợp tên dễ gây ngộ nhận:

```ts
// Không nên gọi điều này là 'rentalSubmitted':
submitButton.addEventListener('click', () => {
  // API còn chưa phản hồi.
});

// Ý định vừa được phát:
// SubmitRentalRequestRequested { equipmentId, days, commandId }

// Sự kiện sau xác nhận:
// RentalRequestSubmitted { commandId, receiptId }
```

Tên command thường ở dạng **động từ yêu cầu**: `SubmitRentalRequest`, `CancelRentalRequest`, `ApproveRentalRequest`. Tên sự kiện kết quả thường ở dạng **việc đã xảy ra**: `RentalRequestSubmitted`, `RentalRequestCancelled`, `RentalRequestApproved`. Trong NgRx, có thể dùng các nhãn như `[Rental Request Page] Submit Requested` và `[Rental API] Submit Succeeded` để chỉ rõ nguồn phát.

## 4. Mỗi loại command phải có một ý nghĩa nghiệp vụ xác định

Một form cho thuê có thể tạo nhiều ý định:

1. **Chỉnh sửa bản nháp**: đổi thiết bị/số ngày — thường là state cục bộ, chưa tác động server.
2. **Gửi yêu cầu thuê**: một command có payload là snapshot đã được kiểm tra.
3. **Yêu cầu hủy yêu cầu thuê**: command khác, có điều kiện chỉ được hủy khi trạng thái server cho phép.
4. **Làm mới danh sách**: command chỉ đọc dữ liệu, có thể thay thế lượt trước.
5. **Đăng xuất hoặc đổi tenant**: một thay đổi ngữ cảnh khiến dữ liệu, yêu cầu và callback cũ không còn quyền cập nhật màn hình mới.

Không gom tất cả vào một action:

```ts
// Mẫu cần tránh:
type UniversalAction = {
  type: 'CHANGE';
  key: string;
  value: unknown;
};
```

Action kiểu trên buộc mọi reducer/effect phải diễn giải chuỗi `key` và `unknown`; compiler không giúp đảm bảo `ApproveRentalRequest` luôn mang đúng `requestId` hay `SubmitRentalRequest` có `rentalDays` hợp lệ.

Thay vào đó, dùng discriminated union:

```ts
type RentalCommand =
  | {
      readonly kind: 'rental.submit.requested';
      readonly commandId: string;
      readonly equipmentId: string;
      readonly rentalDays: number;
      readonly scopeEpoch: number;
    }
  | {
      readonly kind: 'rental.cancel.requested';
      readonly commandId: string;
      readonly requestId: string;
      readonly reason: string;
      readonly scopeEpoch: number;
    };
```

Hai command có **tên và payload khác nhau**, phản ánh quy tắc khác nhau. Một hàm chỉ xử lý submit có thể thu hẹp kiểu bằng `command.kind` rồi truy cập `equipmentId` và `rentalDays` mà không ép kiểu.

### Command không phải một cấu trúc dữ liệu UI “đang có”

Nếu form giữ `equipmentId` và `rentalDays`, command phải **chụp giá trị tại thời điểm gửi**:

```ts
const command: RentalCommand = {
  kind: 'rental.submit.requested',
  commandId: 'cmd-101',
  equipmentId: 'E-14',
  rentalDays: 3,
  scopeEpoch: 7,
};
```

Đừng giữ tham chiếu tới form mutable rồi đợi `switchMap` hoặc HTTP mới đọc giá trị; người dùng có thể đổi form trong lúc lệnh chờ. Payload là **snapshot của ý định**; những cập nhật về sau cần được thể hiện bằng một command mới hoặc quy tắc chỉnh sửa/hủy riêng.

## 5. Bối cảnh và correlation ID là một phần của hợp đồng

Trong ứng dụng bất đồng bộ, tên sự kiện thôi chưa đủ. Một kết quả `Submitted` cần biết nó thuộc **lượt gửi nào** và **scope nào**.

| Field | Mục đích | Không nên dùng để suy ra |
|---|---|---|
| `commandId` | Ghép request với phản hồi; tránh kết quả cũ cập nhật state mới | Không mặc nhiên là khóa chống trùng trên server |
| `equipmentId` | Thiết bị được yêu cầu thuê | Không tự chứng minh user có quyền với thiết bị |
| `rentalDays` | Dữ kiện nghiệp vụ phải kiểm tra | Không tự đảm bảo backend đã chấp nhận số ngày |
| `scopeEpoch` | Phân biệt các lượt ngữ cảnh trong client, kể cả A → B → A | Không phải access token/session ID của backend |
| `receiptId` | ID yêu cầu được backend xác nhận khi thành công | Không được tự bịa lúc click |
| `reasonCode` | Nhóm lỗi dành cho UI và retry policy | Không nên là chuỗi lỗi nội bộ/stack trace |

Nếu retry có nguy cơ gửi lại một POST mà backend đã xử lý nhưng client chưa nhận response, cần **idempotency key** được backend hỗ trợ. Có thể dùng một ID command duy nhất cho *một ý định nghiệp vụ*, giữ nguyên ID qua retry của cùng ý định; nhưng điều đó chỉ chống tạo trùng khi server thật sự lưu và kiểm tra khóa theo scope thích hợp. Một bộ đếm cục bộ `cmd-1` trong component **không đủ** để làm khóa idempotency xuyên tab/phiên.

Khi gửi qua network hoặc log, tránh chứa mật khẩu, access token, dữ liệu cá nhân không cần thiết. Command chỉ nên mang dữ liệu cần thực hiện nghiệp vụ; server tự đọc quyền từ session tin cậy.

## 6. Thiết kế state trước khi viết luồng xử lý

Một command không nên tự ghi dữ liệu vào nhiều biến rời rạc. Hãy định nghĩa một union cho **pha của một lần gửi** rồi quy định transition.

```ts
interface RentalDraft {
  readonly equipmentId: string;
  readonly rentalDays: number;
}

type SubmissionStatus =
  | { readonly kind: 'idle' }
  | {
      readonly kind: 'pending';
      readonly commandId: string;
      readonly scopeEpoch: number;
    }
  | {
      readonly kind: 'succeeded';
      readonly commandId: string;
      readonly receiptId: string;
    }
  | {
      readonly kind: 'failed';
      readonly commandId: string;
      readonly reasonCode: 'TECHNICAL' | 'REJECTED';
    };

interface RentalComposerState {
  readonly scopeEpoch: number;
  readonly draft: RentalDraft;
  readonly submission: SubmissionStatus;
}

function initialComposerState(scopeEpoch: number): RentalComposerState {
  return {
    scopeEpoch,
    draft: { equipmentId: '', rentalDays: 1 },
    submission: { kind: 'idle' },
  };
}
```

Ưu điểm của `SubmissionStatus` là **mỗi pha có đúng những field cần thiết**: ở `pending` có `commandId`; ở `succeeded` mới có `receiptId`; ở `failed` có mã lỗi có thể xử lý. Không có trạng thái “`isLoading = true`, `isSuccess = true`, `errorMessage != null`” mâu thuẫn.

Ở đây, `draft` được giữ bên cạnh trạng thái gửi để vẫn có thể hiển thị lại giá trị sau lỗi. Quy tắc bên dưới sẽ không cho sửa bản nháp trong khi đang gửi, nên snapshot command và bản nháp không lệch nhau. Một sản phẩm cho phép chỉnh form khi request còn chạy phải thiết kế rõ thêm `draftRevision` hoặc một bản ghi command snapshot riêng.

### Trạng thái hợp lệ và các transition

| Từ trạng thái | Tín hiệu | Sang trạng thái | Quy tắc |
|---|---|---|---|
| `idle` | `DraftChanged` | `idle` | Thay snapshot nháp hợp lệ, không gọi API |
| `idle` | `SubmitRequested` được chấp nhận | `pending` | Lưu ID command và epoch |
| `pending` | `SubmitSucceeded` đúng ID/epoch | `succeeded` | Lưu receipt từ server |
| `pending` | `SubmitFailed` đúng ID/epoch | `failed` | Lưu reason code, giữ draft |
| `pending` | Người dùng nhấn Submit lần hai | Giữ `pending` | Ví dụ này bỏ lượt lặp, không tạo POST thứ hai |
| Bất kỳ | `ScopeChanged` epoch mới | `idle` của scope mới | Reset draft, không chấp nhận phản hồi scope cũ |
| `pending` | `SubmitSucceeded` ID cũ | Giữ `pending` | Không công bố kết quả sai lượt |
| `succeeded` | Submit lại không có intent mới | Giữ `succeeded` | Không gửi trùng yêu cầu |

**Một state transition không nhất thiết là một side effect.** Hàm reducer có thể nhận sự kiện kết quả và tạo state mới; **HTTP** thuộc tầng điều phối effect/command handler, không nằm trong reducer hoặc `computed`.

## 7. Tách sự kiện kết quả ra khỏi lệnh gửi

Một event nội bộ cho UI/facade có thể biểu diễn bằng union:

```ts
type ComposerEvent =
  | { readonly kind: 'draft.changed'; readonly draft: RentalDraft }
  | {
      readonly kind: 'submission.started';
      readonly commandId: string;
      readonly scopeEpoch: number;
    }
  | {
      readonly kind: 'submission.succeeded';
      readonly commandId: string;
      readonly scopeEpoch: number;
      readonly receiptId: string;
    }
  | {
      readonly kind: 'submission.failed';
      readonly commandId: string;
      readonly scopeEpoch: number;
      readonly reasonCode: 'TECHNICAL' | 'REJECTED';
    }
  | { readonly kind: 'scope.reset'; readonly scopeEpoch: number };
```

Trong thiết kế này `submission.started` là **sự kiện quy trình nội bộ**: bộ xử lý đã nhận command hợp lệ và bắt đầu pha gửi. Nó **không** đồng nghĩa backend đã tạo yêu cầu. `submission.succeeded` chỉ được phát sau khi HTTP trả kết quả đã parse/validate, hoặc một nguồn đáng tin cậy khác xác nhận nghiệp vụ.

Việc dùng từ `event` không có nghĩa mọi event nội bộ đều là **domain event bền vững**. `draft.changed` thường chỉ cần tồn tại trong component; sự kiện `RentalRequestSubmitted` có thể đáng ghi log nghiệp vụ ở backend. Xác định rõ loại thông điệp khi thiết kế hệ thống lớn.

## 8. Hàm chuyển trạng thái thuần: state chỉ đổi khi event hợp lệ

Một reducer có thể được viết như hàm `reduceComposer(state, event)`. Nó **không gọi HTTP**, không đọc thời gian hiện tại, không tự sinh ID và không `subscribe()`. Khi event đến, reducer kiểm tra trạng thái rồi trả về **một state mới** hoặc giữ nguyên state cũ.

```ts
function reduceComposer(
  state: RentalComposerState,
  event: ComposerEvent,
): RentalComposerState {
  switch (event.kind) {
    case 'scope.reset':
      return event.scopeEpoch > state.scopeEpoch
        ? initialComposerState(event.scopeEpoch)
        : state;

    case 'draft.changed':
      // Không cho thay payload đang gửi hoặc một yêu cầu đã xác nhận.
      if (state.submission.kind !== 'idle'
        && state.submission.kind !== 'failed') {
        return state;
      }
      return {
        ...state,
        draft: { ...event.draft },
        submission: { kind: 'idle' },
      };

    case 'submission.started':
      if (event.scopeEpoch !== state.scopeEpoch
        || state.submission.kind !== 'idle') {
        return state;
      }
      return {
        ...state,
        submission: {
          kind: 'pending',
          commandId: event.commandId,
          scopeEpoch: event.scopeEpoch,
        },
      };

    case 'submission.succeeded':
      if (event.scopeEpoch !== state.scopeEpoch
        || state.submission.kind !== 'pending'
        || state.submission.commandId !== event.commandId) {
        return state; // Kết quả lỗi thời không có quyền commit.
      }
      return {
        ...state,
        submission: {
          kind: 'succeeded',
          commandId: event.commandId,
          receiptId: event.receiptId,
        },
      };

    case 'submission.failed':
      if (event.scopeEpoch !== state.scopeEpoch
        || state.submission.kind !== 'pending'
        || state.submission.commandId !== event.commandId) {
        return state;
      }
      return {
        ...state,
        submission: {
          kind: 'failed',
          commandId: event.commandId,
          reasonCode: event.reasonCode,
        },
      };

    default:
      return assertNever(event);
  }
}

function assertNever(value: never): never {
  throw new Error('Unknown event');
}
```

Các kiểu `RentalComposerState` và `ComposerEvent` đã được định nghĩa ở mục 6–7. `assertNever` dùng đặc tính exhaustiveness của TypeScript: nếu thêm một loại event mới mà quên xử lý trong `switch`, compiler có thể báo lỗi thay vì lặng lẽ bỏ qua.

### Vì sao guard thuộc reducer?

Giả sử command A gửi ở epoch 7, người dùng chuyển tenant sang epoch 8, rồi response A mới tới. Dù tầng RxJS có teardown, một SDK khác hoặc callback đã thoát khỏi vòng đời subscription vẫn có thể cố phát `submission.succeeded` của A. Reducer đọc `event.scopeEpoch !== state.scopeEpoch` và **từ chối** kết quả đó. Guard là lớp bảo vệ logic state, không thay thế việc hủy tài nguyên.

Tương tự, nếu đang xử lý `cmd-102` mà callback `cmd-101` mới trả về, `commandId` không khớp nên state không bị ghi đè. So mỗi `equipmentId` là chưa đủ: hai lượt gửi cho cùng thiết bị vẫn là hai command khác nhau.

### Cần kiểm tra trước khi phát `submission.started`

Reducer ở trên giả định event `submission.started` chỉ do **handler đã chấp nhận một command có đầu vào hợp lệ** phát. Không nên coi `started` là bước xác nhận backend. Quy tắc nghiệp vụ tối thiểu có thể đặt trong một hàm thuần:

```ts
function validateDraft(draft: RentalDraft): string | null {
  if (draft.equipmentId.trim().length === 0) {
    return 'Bạn phải chọn một thiết bị.';
  }
  if (!Number.isInteger(draft.rentalDays)
    || draft.rentalDays < 1
    || draft.rentalDays > 30) {
    return 'Số ngày thuê phải là số nguyên từ 1 đến 30.';
  }
  return null;
}
```

Giới hạn 1–30 ngày chỉ là quy tắc **của ví dụ học tập**, không phải quy định chung của Rental App hay mọi hệ thống cho thuê. Backend phải kiểm tra lại rule thực tế và tình trạng thiết bị tại thời điểm nhận yêu cầu. Frontend validation chỉ cải thiện UX, không chứng minh command đã hợp lệ ở server.

## 9. Command handler: ranh giới giữa reducer và side effect

Hãy giữ các trách nhiệm:

```text
Người dùng / component
    │
    ├─ thay bản nháp → DraftChanged → reducer thuần → state
    │
    └─ nhấn Gửi
         ├─ validate snapshot
         ├─ tạo SubmitRentalRequest command
         └─ command handler / RxJS pipeline
              ├─ SubmissionStarted
              ├─ HttpClient POST
              ├─ SubmissionSucceeded hoặc SubmissionFailed
              └─ reducer thuần → state → Signals/template
```

Một **command handler** có thể trả Observable event, Promise kết quả hoặc dispatch action NgRx. Nó chịu trách nhiệm quản lý tác vụ bất đồng bộ và chuyển kết quả thành thông điệp có kiểu. Reducer thì chỉ áp dụng thông điệp lên state.

Ví dụ data-access service độc lập:

```ts
// rental-request-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map } from 'rxjs';

type SubmitRentalCommand = Extract<
  RentalCommand,
  { kind: 'rental.submit.requested' }
>;

interface RentalReceipt {
  readonly receiptId: string;
}

function parseReceipt(value: unknown): RentalReceipt {
  if (typeof value !== 'object' || value === null) {
    throw new Error('Biên nhận không đúng định dạng');
  }
  const raw = value as Record<string, unknown>;
  if (typeof raw['receiptId'] !== 'string'
    || raw['receiptId'].trim().length === 0) {
    throw new Error('Thiếu mã biên nhận');
  }
  return { receiptId: raw['receiptId'] };
}

@Injectable({ providedIn: 'root' })
export class RentalRequestApiService {
  private readonly http = inject(HttpClient);

  submit(command: SubmitRentalCommand): Observable<RentalReceipt> {
    return this.http.post<unknown>('/api/rental-requests', {
      equipmentId: command.equipmentId,
      rentalDays: command.rentalDays,
    }, {
      // Header minh họa cho tracing/correlation phía server.
      // Không tự tạo idempotency nếu backend không hỗ trợ.
      headers: { 'X-Client-Command-Id': command.commandId },
    }).pipe(
      map(parseReceipt),
    );
  }
}
```

API service **không subscribe** và không tự đổi `RentalComposerState`. Caller quyết định hủy, retry và xử lý kết quả. `http.post<unknown>` + `parseReceipt` nhắc rằng generic TypeScript không tự validate JSON nhận từ backend. Backend cũng phải từ chối ID thiết bị không hợp lệ, số ngày thuê trái quy tắc hoặc thao tác không được phép.

`X-Client-Command-Id` trong ví dụ chỉ là header tương quan có tên do ứng dụng quy ước; **server phải được cấu hình hiểu nó** nếu muốn lưu vào log. Header này không tự biến POST thành idempotent.

## 10. Angular facade: Signal giữ state, Subject giữ từng command

Một trường hợp hợp lý với **state-management service ở phạm vi trang** là: Signal chứa snapshot hiện tại, một `Subject` mang từng lần người dùng gửi command, RxJS thực hiện HTTP và reducer thuần áp dụng outcome.

```ts
// rental-composer.facade.ts
import {
  DestroyRef,
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  BehaviorSubject,
  Subject,
  catchError,
  concat,
  exhaustMap,
  filter,
  map,
  of,
  switchMap,
} from 'rxjs';
import { HttpErrorResponse } from '@angular/common/http';

function classifyFailure(error: unknown): 'TECHNICAL' | 'REJECTED' {
  // Ví dụ: xung đột trạng thái thiết bị do server từ chối.
  if (error instanceof HttpErrorResponse && error.status === 409) {
    return 'REJECTED';
  }
  return 'TECHNICAL';
}

// TECHNICAL là nhóm fallback của ví dụ (network, 5xx,
// response sai hợp đồng...). Production nên phân loại chi tiết hơn.

@Injectable()
export class RentalComposerFacade {
  private readonly api = inject(RentalRequestApiService);
  private readonly destroyRef = inject(DestroyRef);

  // Tăng epoch khi auth/tenant context đã được xác minh thay đổi.
  private readonly scopeEpoch$ = new BehaviorSubject<number>(0);
  private readonly submitCommands = new Subject<SubmitRentalCommand>();
  private readonly writableState = signal(initialComposerState(0));
  private readonly activeScope = signal(false);
  private sequence = 0;

  readonly state = this.writableState.asReadonly();
  readonly canEdit = computed(() => {
    const status = this.state().submission.kind;
    return this.activeScope()
      && (status === 'idle' || status === 'failed');
  });
  readonly canSubmit = computed(() => {
    const current = this.state();
    return this.activeScope()
      && current.submission.kind === 'idle'
      && validateDraft(current.draft) === null;
  });
  readonly validationMessage = computed(() =>
    validateDraft(this.state().draft)
  );

  constructor() {
    this.scopeEpoch$.pipe(
      // Scope mới hủy nguyên nhánh command/HTTP của scope cũ.
      switchMap(scopeEpoch =>
        this.submitCommands.pipe(
          filter(command => command.scopeEpoch === scopeEpoch),
          // Bỏ lượt nhấn lặp trong khi một POST đang diễn ra.
          exhaustMap(command => concat(
            of<ComposerEvent>({
              kind: 'submission.started',
              commandId: command.commandId,
              scopeEpoch,
            }),
            this.api.submit(command).pipe(
              map((receipt): ComposerEvent => ({
                kind: 'submission.succeeded',
                commandId: command.commandId,
                scopeEpoch,
                receiptId: receipt.receiptId,
              })),
              catchError(error => of<ComposerEvent>({
                kind: 'submission.failed',
                commandId: command.commandId,
                scopeEpoch,
                reasonCode: classifyFailure(error),
              })),
            ),
          )),
        ),
      ),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(event => {
      this.writableState.update(state => reduceComposer(state, event));
    });
  }

  changeDraft(next: RentalDraft): void {
    if (!this.activeScope()) return;
    this.writableState.update(state =>
      reduceComposer(state, {
        kind: 'draft.changed',
        draft: {
          equipmentId: next.equipmentId,
          rentalDays: next.rentalDays,
        },
      })
    );
  }

  submit(): void {
    const current = this.state();
    if (!this.activeScope()
      || current.submission.kind !== 'idle'
      || validateDraft(current.draft) !== null) {
      return;
    }

    // ID này chỉ phân biệt lệnh trong một instance facade;
    // chưa đủ làm idempotency key toàn hệ thống.
    const command: SubmitRentalCommand = {
      kind: 'rental.submit.requested',
      commandId: 'local-' + ++this.sequence,
      equipmentId: current.draft.equipmentId.trim(),
      rentalDays: current.draft.rentalDays,
      scopeEpoch: current.scopeEpoch,
    };

    // Subject đã có subscriber kể từ constructor.
    this.submitCommands.next(command);
  }

  changeVerifiedScope(nextEpoch: number): void {
    if (!Number.isInteger(nextEpoch)
      || nextEpoch <= this.scopeEpoch$.value) {
      return;
    }

    // Nguồn auth xác nhận scope mới hợp lệ.
    this.activeScope.set(true);
    // Đầu tiên chặn view render dữ liệu có epoch cũ.
    this.writableState.set(initialComposerState(nextEpoch));
    // Sau đó phát đồng bộ để RxJS ngắt HTTP của scope trước.
    this.scopeEpoch$.next(nextEpoch);
  }

  signOut(nextEpoch: number): void {
    if (!Number.isInteger(nextEpoch)
      || nextEpoch <= this.scopeEpoch$.value) {
      return;
    }
    // Khóa mọi command của màn hình trước khi phát scope mới.
    this.activeScope.set(false);
    this.writableState.set(initialComposerState(nextEpoch));
    this.scopeEpoch$.next(nextEpoch);
  }
}
```

### Tại sao ví dụ cần cả Signal và Subject?

`state` là **snapshot hiện tại**. Template có thể đọc `state()`, `canSubmit()`, `validationMessage()` bằng cách gọi Signal, không cần tự `subscribe()`.

`submitCommands` là **dòng command**, mỗi lần `next(command)` có ý nghĩa nghiệp vụ độc lập. Nó không phải “số lệnh gần nhất” để render. Nếu dùng:

```ts
const clickCount = signal(0);
const clickCount$ = toObservable(clickCount);
clickCount.update(n => n + 1);
clickCount.update(n => n + 1);
```

thì `toObservable` có thể **hợp nhất các lần `set()/update()` đồng bộ** và chỉ phát giá trị ổn định mới nhất. Nó không phải log ghi đầy đủ mỗi lần nhấn. Với command buộc phải xử lý từng lần, dùng `Subject`, event stream/action hoặc hệ thống queue rõ ràng; không chuyển một Signal qua Observable chỉ để mô phỏng hàng đợi lệnh.

### Tại sao có hai tầng chuyển nguồn?

Tầng ngoài `scopeEpoch$.pipe(switchMap(...))` xử lý **đổi ngữ cảnh**, kể cả khi component chưa bị destroy. Tầng trong `exhaustMap(command => ...)` xử lý **lặp lại lệnh submit trong cùng ngữ cảnh**. Hai tầng giải quyết hai yêu cầu độc lập:

| Tầng | Chính sách |
|---|---|
| `switchMap` theo scope | Hủy HTTP của scope cũ khi user/tenant/phiên đổi |
| `exhaustMap` theo submit | Không tạo thêm HTTP khi đang gửi một lệnh submit |
| `takeUntilDestroyed` | Dọn toàn pipeline khi injector sở hữu facade bị destroy |
| Guard reducer `commandId + epoch` | Từ chối outcome lỗi thời nếu callback khác vẫn cố commit |

`BehaviorSubject.next` phát scope mới tới subscriber đồng bộ. `changeVerifiedScope` được gọi từ một nguồn auth/tenant đã xác minh, **không** để người dùng tùy ý chọn epoch làm bằng chứng quyền truy cập. Khi dùng một Signal và `toObservable` làm nguồn scope thay vì BehaviorSubject, việc phát emission có thể theo lịch effect của Angular, không nhất thiết ngay tại dòng `set()`; cần cân nhắc và kiểm thử thời điểm hủy.

`activeScope` là cờ nội bộ của façade để **không tạo command khi chưa được auth xác nhận hoặc sau sign-out**. `signOut(nextEpoch)` reset state, khóa thao tác và ngắt request cũ theo cùng outer `switchMap`; bản thân phương thức này **không phải thao tác logout thật với identity provider/backend**. Trong ứng dụng, adapter auth phải gọi đúng phương thức khi phiên không còn hợp lệ, xóa cache nhạy cảm và điều hướng theo chính sách. Backend vẫn là nơi quyết định quyền thực hiện POST.

### Hạn chế có chủ ý của ví dụ

`exhaustMap` hợp lý cho **một form gửi yêu cầu tại một thời điểm**. Nó **bỏ** các command mới đến trong lúc inner còn chạy, không tạo hàng đợi. Nếu hai lệnh là hai giao dịch khác nhau **đều phải xử lý**, không dùng chính sách này. Ngoài ra, một POST có thể đã được backend xử lý dù subscription client bị hủy vì đổi scope; không xem `switchMap` là rollback.

Đoạn `commandId = 'local-' + sequence` chỉ phục vụ **correlation bên trong instance**, không có tính duy nhất toàn hệ thống. Muốn retry an toàn qua refresh/tab/phiên, cần bộ tạo khóa thích hợp, lưu khóa của một ý định và backend hỗ trợ idempotency. Thực tế có thể dùng UUID qua một service tạo ID phù hợp môi trường, không giả định bộ đếm cục bộ đủ.

## 11. Template Angular: hiển thị state, không phát fact giả

Component chỉ chuyển input thành cập nhật bản nháp và chuyển nút Submit thành command. Nó không tự `subscribe()` HTTP, không gán `status = 'succeeded'` sau khi click, cũng không đọc trực tiếp `HttpClient` trong template.

```ts
// rental-composer.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-rental-composer',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [RentalComposerFacade],
  templateUrl: './rental-composer.component.html',
})
export class RentalComposerComponent {
  readonly facade = inject(RentalComposerFacade);

  setEquipmentId(id: string): void {
    this.facade.changeDraft({
      ...this.facade.state().draft,
      equipmentId: id,
    });
  }

  setRentalDays(raw: string): void {
    this.facade.changeDraft({
      ...this.facade.state().draft,
      rentalDays: raw === '' ? 0 : Number(raw),
    });
  }
}
```

```html
<!-- rental-composer.component.html -->
@if (facade.state(); as vm) {
  <section aria-label="Yêu cầu thuê thiết bị">
    <label for="equipment">Mã thiết bị</label>
    <input
      #equipment
      id="equipment"
      type="text"
      [value]="vm.draft.equipmentId"
      [disabled]="!facade.canEdit()"
      (input)="setEquipmentId(equipment.value)"
    />

    <label for="days">Số ngày thuê</label>
    <input
      #days
      id="days"
      type="number"
      min="1"
      max="30"
      step="1"
      [value]="vm.draft.rentalDays"
      [disabled]="!facade.canEdit()"
      (input)="setRentalDays(days.value)"
    />

    @if (facade.validationMessage(); as message) {
      <p role="alert">{{ message }}</p>
    }

    <button
      type="button"
      [disabled]="!facade.canSubmit()"
      (click)="facade.submit()"
    >
      Gửi yêu cầu thuê
    </button>

    @if (vm.submission.kind === 'pending') {
      <p role="status">Đang gửi yêu cầu...</p>
    } @else if (vm.submission.kind === 'succeeded') {
      <p role="status">
        Đã tạo yêu cầu: {{ vm.submission.receiptId }}
      </p>
    } @else if (vm.submission.kind === 'failed') {
      <p role="alert">
        Không thể xác nhận yêu cầu ({{ vm.submission.reasonCode }}).
      </p>
    }
  </section>
}
```

Template đọc Signals `state()`, `canEdit()`, `canSubmit()` và `validationMessage()`. Với `OnPush`, Angular theo dõi những Signal được đọc rồi kiểm tra view khi cần. **Không suy rằng một lệnh `signal.set()` luôn cập nhật DOM đồng bộ trong cùng call stack**; kiểm thử template phải dùng lượt kiểm tra/ổn định phù hợp.

Trong ví dụ này là các input HTML thường, không dùng `formControlName`. Với **Reactive Forms**, nên dùng `FormControl`/`FormGroup` để sở hữu dữ liệu input, kiểm tra validity rồi dựng một `SubmitRentalCommand` từ snapshot có kiểu. Không tạo thêm Signal lưu bản sao form mà không có nhu cầu; chọn một nguồn sự thật cho draft.

`[disabled]` ở đây chỉ quyết định trải nghiệm người dùng. **Không phải bảo mật.** Client có thể gọi `facade.submit()` trực tiếp; facade phải kiểm tra state/draft, và backend phải kiểm tra lại toàn bộ điều kiện. Nếu chưa được xác thực, trang phải được quản lý bởi luồng auth/scope và không cho phép command qua tầng ứng dụng; chỉ kiểm tra nút disabled không đủ.

## 12. Chọn `switchMap`, `exhaustMap`, `concatMap` hay `mergeMap` từ chính sách nghiệp vụ

Toán tử flatten của RxJS quyết định điều gì xảy ra khi **command mới xuất hiện trước khi công việc trước hoàn tất**. Không tồn tại một toán tử mặc định đúng cho mọi loại command.

| Tình huống | Chính sách mong muốn | Operator thường phù hợp | Điều phải kiểm tra |
|---|---|---|---|
| Tìm thiết bị theo từ khóa | Chỉ kết quả truy vấn mới nhất còn ý nghĩa | `switchMap` | Hủy khi **outer phát**, không nhất thiết ngay lúc người dùng gõ |
| Người dùng gửi một form và nhấn Submit lặp | Không gửi thêm khi đang có một request | `exhaustMap` | Command thứ hai bị **bỏ**, không xếp hàng |
| Hai lệnh cập nhật độc lập phải thực hiện đủ, theo thứ tự | Không được mất lệnh, tuần tự hóa | `concatMap` | Hàng đợi ở bộ nhớ có thể dài; lỗi phải được xử lý theo từng inner |
| Nhiều tác vụ đọc độc lập có thể chạy song song | Cho phép đồng thời | `mergeMap` | Giới hạn concurrency và xác định cách ghép kết quả theo ID |
| Đổi user/tenant, dữ liệu scope cũ không còn hợp lệ | Dừng nguồn thuộc scope trước | `switchMap` ở **outer scope** | Reset state/cache và guard epoch nữa |
| Hủy một hợp đồng đã gửi lên backend | Cần phản hồi xác nhận hủy thật | Command nghiệp vụ riêng | Unsubscribe HTTP **không** đồng nghĩa nghiệp vụ đã hủy |

### Bốn luồng mang thông điệp khác nhau

```ts
// readQuery$: Observable<SearchCriteria>
const newestSearch$ = readQuery$.pipe(
  switchMap(criteria => api.search(criteria))
);

// submitCommands$: Observable<SubmitRentalCommand>
const singleSubmission$ = submitCommands$.pipe(
  exhaustMap(command => api.submit(command))
);

// saveCommands$: Observable<SaveDraftCommand>
const orderedWrites$ = saveCommands$.pipe(
  concatMap(command => api.saveDraft(command))
);

// independentReads$: Observable<ReadDeviceCommand>
const parallelReads$ = independentReads$.pipe(
  mergeMap(command => api.loadDevice(command.equipmentId), 4)
);
```

Đoạn này là **bảng phác thảo**: các nguồn `readQuery$`, `submitCommands$`, `saveCommands$`, `independentReads$`, những API/kiểu tương ứng và toán tử phải được khai báo/import trong ứng dụng. Để một pipeline dài hạn tiếp tục hoạt động sau lỗi HTTP, đặt `catchError` **bên trong từng inner** và chuyển lỗi thành một outcome có kiểu. Nếu để HTTP error đi ra outer mà không bắt, cả luồng command có thể kết thúc.

Với một `exhaustMap` dùng chung **toàn bộ hệ thống**, việc gửi thiết bị A có thể chặn nhầm lệnh gửi thiết bị B. Nếu nghiệp vụ yêu cầu mỗi thiết bị một hàng đợi độc lập, cần thiết kế **phân vùng command theo entity** hoặc bộ quản lý công việc riêng; không chỉ thay `exhaustMap` toàn cục bằng `mergeMap` rồi bỏ qua các ràng buộc cạnh tranh.

### Debounce chỉ hợp lý khi có thể bỏ trạng thái trung gian

Với tìm kiếm từ khóa, người dùng có thể gõ `x → xe → xe đạp` và chỉ cần kết quả cho `xe đạp`. `debounceTime` có thể giúp giảm request. Nhưng hai lần nhấn “Gửi yêu cầu thuê” là **hai sự kiện**; dùng `debounceTime` trên stream command có thể làm mất một ý định mà nghiệp vụ phải ghi nhận. Trước khi debounce/drop một event, phải trả lời: **việc bỏ qua có được phép theo hợp đồng nghiệp vụ không?**

## 13. Retry, idempotency và kết quả không chắc chắn

Một lần timeout HTTP **không chứng minh backend chưa tạo yêu cầu**. Ví dụ:

```text
Client gửi Submit(cmd-101)
  → backend tạo yêu cầu R-101
  → response bị mất trên đường về
  → client nhận network error
  → người dùng nhấn lại
  → có nguy cơ tạo R-102 nếu server không chống trùng
```

Đây là lý do thiết kế command cần có **danh tính của một ý định**, không chỉ của một lần kết nối HTTP.

### Phân biệt retry và yêu cầu mới

- **Retry cùng ý định:** cùng `commandId` hoặc idempotency key, cùng dữ liệu nghiệp vụ, để hỏi/tiếp tục việc chưa biết kết quả. Điều này chỉ an toàn nếu backend hỗ trợ deduplication và có chính sách hết hạn khóa rõ ràng.
- **Tạo yêu cầu mới:** một command khác với ID khác; người dùng thực sự có ý định tạo một yêu cầu thứ hai.
- **Sửa draft rồi gửi lại:** có thể là một ý định mới. Không dùng cùng idempotency key với payload đã thay đổi vì server có thể coi đây là xung đột.
- **Hủy yêu cầu đã gửi:** một command riêng (`CancelRentalRequest`), có thể phải dùng `receiptId`/`requestId` mà backend đã xác nhận.

Với ví dụ façade ở mục 10, trạng thái `failed` cho phép sửa draft và trở lại `idle`; đây **không phải retry idempotent** của lần gửi trước. Trong ứng dụng thực, khi lỗi mạng khiến kết quả gửi không chắc chắn, có thể:

1. Giữ `commandId` và payload của lần submit trong một state riêng.
2. Tra cứu trạng thái command ở server bằng ID tương quan nếu API hỗ trợ.
3. Retry với **cùng idempotency key** và cùng payload khi server cam kết quy tắc đó.
4. Chỉ tạo command mới sau khi người dùng thực sự xác nhận một ý định mới.

Một idempotency key nên được tạo bởi một bộ sinh ID thích hợp, ví dụ UUID từ nguồn ngẫu nhiên an toàn trong môi trường hỗ trợ, và được gắn với một **ý định nghiệp vụ**. Không dùng epoch/client sequence thuần túy làm bảo đảm duy nhất toàn hệ thống. Server phải gắn khóa với user/tenant, loại nghiệp vụ, payload hợp lệ và thời hạn lưu kết quả.

### Phân biệt “thất bại xác nhận” với “nghiệp vụ bị từ chối”

Trong facade tối giản, `submission.failed` có nghĩa **lần thử gửi của client không đem lại một biên nhận được xác nhận**. Nó không khẳng định backend chưa tạo yêu cầu. Mã `TECHNICAL` gộp một số lỗi kỹ thuật (mạng, HTTP 5xx, response sai hợp đồng) để giữ ví dụ ngắn; đây **không phải một phép chẩn đoán rằng đường truyền mạng chắc chắn hỏng**.

Khi thiết kế event có độ chính xác cao hơn, nên tách ba kết quả:

- **`RentalSubmissionRejected`:** backend trả một quyết định từ chối có ý nghĩa nghiệp vụ rõ ràng, ví dụ không còn thiết bị để thuê.
- **`RentalSubmissionOutcomeUnknown`:** timeout, mất kết nối hoặc một tình huống client không thể xác nhận backend đã xử lý đến đâu; UI cần tra cứu trạng thái hoặc retry bằng idempotency key phù hợp.
- **`RentalRequestSubmitted`:** backend xác nhận đã tạo yêu cầu và trả biên nhận đáng tin cậy.

Chỉ `RentalRequestSubmitted` mới là **fact về nghiệp vụ đã hoàn tất**. Một lỗi đường truyền là fact rằng *client không nhận được kết quả*, không nhất thiết là fact rằng *đơn thuê chưa được tạo*. Đây là lý do tên action/event phải mô tả đúng điều đã biết, tránh suy diễn từ cơ chế kỹ thuật sang kết quả nghiệp vụ.

### Cơ chế hủy của RxJS không phải sự kiện hủy nghiệp vụ

`switchMap` gọi unsubscribe inner cũ; một HTTP đang gửi có thể bị abort ở client. Nhưng backend có thể đã nhận và xử lý POST. Vì vậy **`SubmissionCancelled` không nên được phát chỉ vì `unsubscribe()` xảy ra**. Khi nghiệp vụ hỗ trợ hủy đơn, hãy thiết kế một command hủy riêng và chờ xác nhận server để phát event tương ứng.

## 14. Đổi ngữ cảnh: command của scope cũ không được cập nhật scope mới

Một command được phát khi user thuộc tenant A có thể đang chờ HTTP lúc user chuyển sang tenant B. Các lớp bảo vệ phải phối hợp:

```text
Epoch 7 / Tenant A:
  SubmitRentalRequest(commandId=cmd-101, equipmentId=E-14)
  → POST đang chạy

Người dùng chuyển Tenant B, epoch tăng lên 8:
  → phát scope change
  → reset draft/submission state
  → unsubscribe HTTP/command handler của epoch 7
  → không cho outcome epoch 7 cập nhật state epoch 8

Nếu callback A vẫn đến muộn:
  SubmissionSucceeded(cmd-101, epoch=7)
  → reducer kiểm tra epoch
  → bỏ qua, không render kết quả A dưới Tenant B
```

**Hủy và guard không thay cho nhau.** Cancellation giảm công việc không còn cần thiết; guard bảo vệ state ngay cả khi một Promise/SDK callback không thể thực sự bị hủy. Ngoài ra, cache chứa dữ liệu tenant A cũng phải được vô hiệu hóa theo chính sách quyền; reset UI không làm `shareReplay` hay Map cache của service root tự xóa.

`scopeEpoch` chỉ là **số phiên bản của ngữ cảnh client**. Backend vẫn phải xác thực token/session, đối chiếu quyền đối với `equipmentId`, tenant, số ngày thuê và kiểm soát thao tác ghi. Không tin `scopeEpoch` hay `tenantId` do client gửi là bằng chứng phân quyền.

### Điểm cần chú ý với NgRx và effect chạy dài hạn

Một reducer có guard `epoch` vẫn chưa đủ nếu Effect vẫn giữ `exhaustMap` đang bận ở tenant A: nó có thể **bỏ luôn command của tenant B** trong lúc A chưa kết thúc. Vì vậy, với nguồn command sống qua nhiều phiên, tầng effect cần lắng nghe **thay đổi scope ở outer pipeline** để teardown inner cũ và mở lại chính sách concurrency cho scope mới. Phần NgRx bên dưới minh họa cách thực hiện điều đó.

## 15. NgRx: action là envelope, ý nghĩa nghiệp vụ nằm trong contract

NgRx đặt tên thông điệp là **action**. Một action `Submit Requested` là **command-like** (ý định), còn `Submit Succeeded` là **event-like** (kết quả). Không nên xem mọi action là “việc đã xảy ra thành công” hay mọi action đều cần side effect.

```ts
// rental.actions.ts
import { createActionGroup, props } from '@ngrx/store';

export const RentalPageActions = createActionGroup({
  source: 'Rental Request Page',
  events: {
    'Draft Changed': props<{ draft: RentalDraft }>(),
    'Submit Requested': props<{ command: SubmitRentalCommand }>(),
    'Scope Changed': props<{ scopeEpoch: number }>(),
  },
});

export const RentalApiActions = createActionGroup({
  source: 'Rental API',
  events: {
    'Submission Succeeded': props<{
      commandId: string;
      scopeEpoch: number;
      receiptId: string;
    }>(),
    'Submission Failed': props<{
      commandId: string;
      scopeEpoch: number;
      reasonCode: 'TECHNICAL' | 'REJECTED';
    }>(),
  },
});
```

NgRx tạo các action creator có type ổn định như `RentalPageActions.submitRequested(...)` và `RentalApiActions.submissionSucceeded(...)`. `source` cho biết nguồn logic, không buộc event vào tên component cụ thể đến mức một sự kiện nghiệp vụ không thể được tái sử dụng. Nếu ứng dụng chia action theo miền thay vì trang, có thể chọn nguồn khác như `Rental Command` — quan trọng là quy ước nhất quán.

### Reducer: áp dụng action qua cùng transition thuần

```ts
// rental.reducer.ts
import { createReducer, on } from '@ngrx/store';

export const rentalComposerReducer = createReducer(
  initialComposerState(0),

  on(RentalPageActions.scopeChanged, (state, { scopeEpoch }) =>
    reduceComposer(state, { kind: 'scope.reset', scopeEpoch })
  ),

  on(RentalPageActions.draftChanged, (state, { draft }) =>
    reduceComposer(state, { kind: 'draft.changed', draft })
  ),

  on(RentalPageActions.submitRequested, (state, { command }) =>
    reduceComposer(state, {
      kind: 'submission.started',
      commandId: command.commandId,
      scopeEpoch: command.scopeEpoch,
    })
  ),

  on(RentalApiActions.submissionSucceeded,
    (state, { commandId, scopeEpoch, receiptId }) =>
      reduceComposer(state, {
        kind: 'submission.succeeded',
        commandId,
        scopeEpoch,
        receiptId,
      })
  ),

  on(RentalApiActions.submissionFailed,
    (state, { commandId, scopeEpoch, reasonCode }) =>
      reduceComposer(state, {
        kind: 'submission.failed',
        commandId,
        scopeEpoch,
        reasonCode,
      })
  ),
);
```

Reducer không gọi HTTP, không truy cập browser API và không sinh `commandId`. Trong kiến trúc NgRx, **action `submitRequested` chỉ nên được dispatch sau khi input được kiểm tra đủ để bắt đầu gửi**. Nếu muốn lưu trạng thái validation failure trong Store, hãy dùng transition/event rõ ràng thay vì lén sửa state trong Effect.

### Effects: biến command thành outcome, có cancellation theo scope

```ts
// rental.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Store } from '@ngrx/store';
import {
  catchError,
  distinctUntilChanged,
  exhaustMap,
  filter,
  map,
  of,
  switchMap,
} from 'rxjs';

// selectRentalScopeEpoch là selector trả number thuộc scope hiện hành.
@Injectable()
export class RentalEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(RentalRequestApiService);

  readonly submit$ = createEffect(() =>
    this.store.select(selectRentalScopeEpoch).pipe(
      distinctUntilChanged(),
      switchMap(scopeEpoch =>
        this.actions$.pipe(
          ofType(RentalPageActions.submitRequested),
          filter(({ command }) => command.scopeEpoch === scopeEpoch),
          exhaustMap(({ command }) => this.api.submit(command).pipe(
            map(receipt => RentalApiActions.submissionSucceeded({
              commandId: command.commandId,
              scopeEpoch,
              receiptId: receipt.receiptId,
            })),
            catchError(error => of(
              RentalApiActions.submissionFailed({
                commandId: command.commandId,
                scopeEpoch,
                reasonCode: classifyFailure(error),
              })
            )),
          )),
        ),
      ),
    )
  );
}
```

`selectRentalScopeEpoch` phải được tạo từ cùng nguồn state mà reducer dùng, và cập nhật khi ứng dụng xác minh đổi user/tenant/phiên. Khi selector phát epoch mới, `switchMap` hủy subscription tới inner scope trước, còn `exhaustMap` của scope mới bắt đầu trạng thái rảnh. Đây là thiết kế **chống command cũ chiếm chỗ command mới**, ngoài việc reducer từ chối kết quả trễ.

Một ứng dụng có thể triển khai Effect đơn giản hơn nếu vòng đời feature luôn bị destroy khi logout; nhưng đừng tự giả định Store/Effect được phá hủy cùng component. Cần thiết kế theo vòng đời thật của app. Với action gửi hợp đồng có thể đã được backend xử lý, cancellation ở client **không phải** nghiệp vụ hoàn tác; xem mục 13.

### Component dùng Store mà không nhân đôi nguồn state

```ts
import { Component, computed, inject } from '@angular/core';
import { Store } from '@ngrx/store';

// selectRentalComposerState là selector đã được khai báo cho feature.
@Component({
  standalone: true,
  selector: 'app-rental-ngrx-summary',
  template: '<p>Trạng thái: {{ status() }}</p>',
})
export class RentalNgrxSummaryComponent {
  private readonly store = inject(Store);
  readonly composer = this.store.selectSignal(selectRentalComposerState);
  readonly status = computed(() => this.composer().submission.kind);
}
```

`selectSignal` trả Signal trực tiếp từ Store; không cần `toObservable → map → toSignal` chỉ để lấy `submission.kind`. Nếu đã chọn NgRx Store là nguồn sự thật cho state nghiệp vụ, không tạo một `WritableSignal<RentalComposerState>` song song rồi cố đồng bộ hai phía bằng `effect`. Facade **hoặc** NgRx có thể sở hữu state; lựa chọn phụ thuộc phạm vi chia sẻ, độ phức tạp và yêu cầu kiểm toán.

## 16. Những thuộc tính của một action/command dễ kiểm thử

Khi review một command mới, có thể dùng các câu hỏi sau:

| Thuộc tính | Câu hỏi đánh giá | Ví dụ |
|---|---|---|
| **Tên có nghĩa** | Có mô tả được ý định mà không cần biết UI? | `SubmitRentalRequest`, không phải `CLICK_BUTTON` |
| **Payload đủ** | Handler có cần đi đọc một form mutable khác không? | Snapshot `equipmentId`, `rentalDays` |
| **Ranh giới quyền** | Ai được phép phát command, server kiểm tra gì? | Kiểm tra user và thiết bị tại backend |
| **Danh tính** | Response nào thuộc command nào? | `commandId` có mặt trong outcome |
| **Scope** | Kết quả có thể đến sau logout/chuyển tenant không? | `scopeEpoch` và guard |
| **Đầu ra** | Có phân biệt request accepted, confirmed và failed? | `started/succeeded/failed` |
| **Concurrency** | Nếu có hai command cùng lúc thì bỏ, xếp hàng hay chạy song song? | `exhaustMap`/`concatMap`/`mergeMap` |
| **Retry** | Một lần timeout có được gửi lại không? | Idempotency key hoặc tra cứu trạng thái |
| **Vòng đời** | Ai unsubscribe khi component/scope bị destroy? | `takeUntilDestroyed`, outer `switchMap` |
| **Kiểm thử** | Có chứng minh trạng thái sai không thể được commit? | Guard `commandId + epoch` |

Từng loại action không nhất thiết có **mọi trường**. Một `DraftChanged` cục bộ không cần UUID toàn hệ thống; còn lệnh chuyển tiền hoặc tạo hợp đồng có thể cần correlation ID, idempotency key và audit metadata nghiêm ngặt hơn. Thiết kế vừa đủ, nhưng đừng bỏ các trường quyết định tính đúng của nghiệp vụ.

### Tránh truyền nguyên response/error không có hợp đồng

```ts
// Không nên phát vào Store:
// {
//   type: '[API] Failed',
//   error: HttpErrorResponse,
//   request: XMLHttpRequest,
//   formGroup: FormGroup,
// }
```

Những object đó có thể không serializable, mang thông tin nội bộ không cần thiết hoặc phụ thuộc framework/network. Action có thể diễn đạt **reason code**, ID và thông điệp đã được chuẩn hóa:

```ts
type SubmissionFailure = Readonly<{
  commandId: string;
  scopeEpoch: number;
  reasonCode: 'TECHNICAL' | 'REJECTED';
}>;
```

Khi cần thông tin debug, ghi log qua tầng logging riêng, có lọc dữ liệu nhạy cảm. Không dùng action toàn hệ thống làm nơi nhồi stack trace, token, raw request hoặc các đối tượng `Subscription`.

## 17. Event có nghĩa khác với “đã thay đổi một thuộc tính”

Xét màn hình duyệt yêu cầu thuê. Một action `setStatus('approved')` có thể tạo state trông giống đã duyệt, nhưng chưa thể hiện:

- Ai được quyền duyệt?
- Yêu cầu ở trạng thái nào mới được duyệt?
- Có đang chờ API xác nhận không?
- Khi server từ chối do yêu cầu đã bị hủy, UI phải làm gì?
- Có cần ghi lại thời điểm duyệt hoặc người duyệt ở backend?

Một luồng có nghĩa nghiệp vụ:

```text
ApproveRentalRequestRequested { requestId, commandId }
  → kiểm tra điều kiện ở client để phản hồi sớm
  → gọi API có xác thực/ủy quyền
  → RentalRequestApproved { requestId, commandId, approvedAt }
      hoặc RentalApprovalRejected { requestId, commandId, reasonCode }
  → cập nhật state từ outcome được xác nhận
```

Nếu sản phẩm hỗ trợ optimistic update (hiện “đã duyệt” trước response), cần thêm **trạng thái đang chờ xác nhận và chính sách rollback/reconciliation**. Không lặng lẽ dùng một fact `Approved` giả để biểu diễn việc UI lạc quan. Khi backend trả kết quả khác, state cần có đường phục hồi.

### Command không bắt buộc phải trở thành HTTP

Một command như `SelectEquipmentForComparison` có thể chỉ cập nhật state cục bộ. Nếu nghiệp vụ cần giới hạn tối đa ba thiết bị so sánh, có thể đưa guard đó vào reducer mà không gọi API:

```ts
interface ComparisonState {
  readonly selectedIds: readonly string[];
}

type ComparisonCommand =
  | { readonly kind: 'comparison.add'; readonly equipmentId: string }
  | { readonly kind: 'comparison.remove'; readonly equipmentId: string };

function reduceComparison(
  state: ComparisonState,
  command: ComparisonCommand,
): ComparisonState {
  if (command.kind === 'comparison.remove') {
    return {
      selectedIds: state.selectedIds.filter(
        id => id !== command.equipmentId
      ),
    };
  }

  const ids = state.selectedIds;
  if (ids.includes(command.equipmentId) || ids.length >= 3) {
    return state;
  }
  return {
    selectedIds: [...ids, command.equipmentId],
  };
}
```

Đây là **command cục bộ với xử lý đồng bộ**. Không cần RxJS hay `toSignal` chỉ để làm thêm/bớt một ID. Nếu đã lưu trong Signal, có thể gọi `selected.update(current => reduceComparison(current, command))`; nếu dùng NgRx, gọi reducer tương tự từ action. Quy tắc tối đa ba thiết bị là dữ kiện của ví dụ, không phải giới hạn cố định của mọi ứng dụng.

## 18. Unit test cho transition: xác nhận đúng cả điều được phép và điều bị từ chối

Hàm thuần `reduceComposer` là nơi rẻ nhất để kiểm thử business transitions. Không cần `TestBed`, HTTP hay timer để kiểm tra logic thuần.

### 18.1. Dòng thành công hợp lệ

```ts
describe('reduceComposer', () => {
  it('từ draft qua pending tới succeeded đúng command', () => {
    let state = initialComposerState(7);

    state = reduceComposer(state, {
      kind: 'draft.changed',
      draft: { equipmentId: 'E-14', rentalDays: 3 },
    });
    expect(state.draft).toEqual({
      equipmentId: 'E-14', rentalDays: 3,
    });

    state = reduceComposer(state, {
      kind: 'submission.started',
      commandId: 'cmd-101',
      scopeEpoch: 7,
    });
    expect(state.submission.kind).toBe('pending');

    state = reduceComposer(state, {
      kind: 'submission.succeeded',
      commandId: 'cmd-101',
      scopeEpoch: 7,
      receiptId: 'R-101',
    });
    expect(state.submission).toEqual({
      kind: 'succeeded',
      commandId: 'cmd-101',
      receiptId: 'R-101',
    });
  });

  it('bỏ kết quả có commandId khác', () => {
    const pending = reduceComposer(initialComposerState(7), {
      kind: 'submission.started',
      commandId: 'cmd-102',
      scopeEpoch: 7,
    });

    const actual = reduceComposer(pending, {
      kind: 'submission.succeeded',
      commandId: 'cmd-101',
      scopeEpoch: 7,
      receiptId: 'R-OLD',
    });

    expect(actual).toBe(pending); // Giữ nguyên reference state.
    expect(actual.submission.kind).toBe('pending');
  });

  it('reset scope và từ chối kết quả epoch cũ', () => {
    let state = reduceComposer(initialComposerState(7), {
      kind: 'submission.started',
      commandId: 'cmd-101',
      scopeEpoch: 7,
    });

    state = reduceComposer(state, {
      kind: 'scope.reset', scopeEpoch: 8,
    });
    expect(state.scopeEpoch).toBe(8);
    expect(state.submission.kind).toBe('idle');
    expect(state.draft.equipmentId).toBe('');

    const afterStale = reduceComposer(state, {
      kind: 'submission.succeeded',
      commandId: 'cmd-101',
      scopeEpoch: 7,
      receiptId: 'R-OLD',
    });
    expect(afterStale).toBe(state);
  });
});
```

Với một reducer trả lại đúng reference cũ khi event không hợp lệ, Signal/Store có cơ hội tránh thông báo/render không cần thiết. Điều này không có nghĩa **mọi reducer** bắt buộc phải dùng reference equality như logic nghiệp vụ; điều đúng ở đây là **state không thay đổi** khi sự kiện không còn quyền áp dụng.

### 18.2. Kiểm thử validation trước command

```ts
describe('validateDraft', () => {
  it('không chấp nhận thiết bị rỗng hoặc số ngày không hợp lệ', () => {
    expect(validateDraft({ equipmentId: '', rentalDays: 3 }))
      .not.toBeNull();
    expect(validateDraft({ equipmentId: 'E-14', rentalDays: 0 }))
      .not.toBeNull();
    expect(validateDraft({ equipmentId: 'E-14', rentalDays: 31 }))
      .not.toBeNull();
    expect(validateDraft({ equipmentId: 'E-14', rentalDays: 2.5 }))
      .not.toBeNull();
    expect(validateDraft({ equipmentId: 'E-14', rentalDays: 3 }))
      .toBeNull();
  });
});
```

Các test validation giúp chứng minh **không phát command HTTP với input cục bộ không hợp lệ**. Backend vẫn phải kiểm tra mọi yêu cầu vì người dùng có thể gọi API mà không thông qua form Angular.

## 19. Kiểm thử concurrency bằng `TestScheduler`

Để chứng minh `exhaustMap` thật sự **bỏ lượt gửi B khi A đang chạy**, có thể tách chính sách flatten khỏi Angular và dùng thời gian ảo RxJS.

```ts
import { concatMap, exhaustMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('command concurrency', () => {
  const makeScheduler = () =>
    new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

  it('exhaustMap bỏ command B trong khi A chưa hoàn tất', () => {
    makeScheduler().run(({ cold, expectObservable }) => {
      const commands = cold('a-b-------|', {
        a: 'A',
        b: 'B',
      });

      const results = commands.pipe(
        exhaustMap(id => cold('----x|', { x: id })),
      );

      expectObservable(results).toBe('----a-----|', { a: 'A' });
      // A phát ở frame 0, kết quả ở frame 4;
      // B đến ở frame 2 nên bị bỏ.
    });
  });

  it('concatMap xếp hàng command B và xử lý sau A', () => {
    makeScheduler().run(({ cold, expectObservable }) => {
      const commands = cold('a-b-------|', {
        a: 'A',
        b: 'B',
      });

      const results = commands.pipe(
        concatMap(id => cold('----x|', { x: id })),
      );

      expectObservable(results).toBe('----a----b|', {
        a: 'A',
        b: 'B',
      });
      // B không bị mất; chỉ chờ A kết thúc.
    });
  });
});
```

Các marble này kiểm tra **semantics của RxJS**, không khẳng định backend đã hoàn thành một giao dịch thật. Đó là lý do unit test reducer, marble test và integration test HTTP phải bổ sung cho nhau: cùng một tính năng nhưng những ranh giới cần bảo đảm khác nhau.

Với `switchMap`, cần test unsubscribe của inner cũ bằng `expectSubscriptions`; với `mergeMap`, cần test khả năng kết quả đến không đúng thứ tự tạo lệnh. Nếu chỉ nhìn state cuối, có thể bỏ sót trường hợp một command bị gửi thừa hoặc bị nuốt mà không ai nhận ra.

## 20. Integration test: một lần submit tương ứng một request

Với façade Angular ở mục 10, `HttpTestingController` giúp kiểm tra command đã trở thành **HTTP request nào**, payload thực sự gửi đi là gì và state sau phản hồi có đúng không.

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('RentalComposerFacade', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        RentalRequestApiService,
        RentalComposerFacade,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('chỉ gửi một POST khi bấm Submit lặp trong lúc pending', () => {
    const facade = TestBed.inject(RentalComposerFacade);
    const http = TestBed.inject(HttpTestingController);

    facade.changeVerifiedScope(7);
    facade.changeDraft({ equipmentId: 'E-14', rentalDays: 3 });
    expect(facade.canSubmit()).toBeTrue();

    facade.submit();
    expect(facade.state().submission.kind).toBe('pending');

    const request = http.expectOne(req =>
      req.url === '/api/rental-requests'
      && req.method === 'POST'
    );
    expect(request.request.body).toEqual({
      equipmentId: 'E-14',
      rentalDays: 3,
    });
    expect(request.request.headers.has('X-Client-Command-Id'))
      .toBeTrue();

    facade.submit(); // Guard không tạo command mới khi pending.
    http.expectNone('/api/rental-requests');

    request.flush({ receiptId: 'R-101' });
    expect(facade.state().submission).toEqual({
      kind: 'succeeded',
      commandId: 'local-1',
      receiptId: 'R-101',
    });

    facade.submit(); // Trạng thái succeeded không tự gửi lại.
    http.expectNone('/api/rental-requests');
    http.verify();
  });

  it('không gửi command với số ngày trái quy tắc', () => {
    const facade = TestBed.inject(RentalComposerFacade);
    const http = TestBed.inject(HttpTestingController);

    facade.changeVerifiedScope(7);
    facade.changeDraft({ equipmentId: 'E-14', rentalDays: 0 });
    expect(facade.canSubmit()).toBeFalse();

    facade.submit();
    expect(facade.state().submission.kind).toBe('idle');
    http.expectNone('/api/rental-requests');
    http.verify();
  });

  it('lỗi HTTP là failed, không phải succeeded', () => {
    const facade = TestBed.inject(RentalComposerFacade);
    const http = TestBed.inject(HttpTestingController);

    facade.changeVerifiedScope(7);
    facade.changeDraft({ equipmentId: 'E-14', rentalDays: 3 });
    facade.submit();

    const request = http.expectOne('/api/rental-requests');
    request.flush(
      { message: 'Thiết bị đã được thuê' },
      { status: 409, statusText: 'Conflict' },
    );

    expect(facade.state().submission).toEqual({
      kind: 'failed',
      commandId: 'local-1',
      reasonCode: 'REJECTED',
    });
    expect(facade.canSubmit()).toBeFalse();
    http.verify();
  });
});
```

**Hai lưu ý khi đọc test:**

- Sau `http.expectOne(...)`, request đã được lấy khỏi danh sách các request **chưa được match** của `HttpTestingController`; `expectNone` tiếp theo chỉ tìm request mới chưa được match, nên có thể dùng để phát hiện POST dư trong ví dụ. Nó không dùng để chứng minh request cũ đã hoàn thành trước lúc `flush()`.
- `commandId = 'local-1'` chỉ do bộ đếm của **một instance facade** ở mục 10 tạo. Không dùng assertion này để khẳng định ID đủ duy nhất cho sản phẩm hoặc việc retry qua các phiên.

### Thử nghiệm scope change khi request chưa hoàn tất

```ts
it('ngắt HTTP scope cũ và không công bố kết quả sai epoch', () => {
  const facade = TestBed.inject(RentalComposerFacade);
  const http = TestBed.inject(HttpTestingController);

  facade.changeVerifiedScope(7);
  facade.changeDraft({ equipmentId: 'E-14', rentalDays: 3 });
  facade.submit();
  const oldRequest = http.expectOne('/api/rental-requests');

  facade.changeVerifiedScope(8);

  expect(oldRequest.cancelled).toBeTrue();
  expect(facade.state().scopeEpoch).toBe(8);
  expect(facade.state().submission.kind).toBe('idle');
  expect(facade.state().draft.equipmentId).toBe('');

  // Scope mới có thể nhận command mới, không bị exhaustMap cũ chiếm chỗ.
  facade.changeDraft({ equipmentId: 'E-15', rentalDays: 2 });
  facade.submit();
  const newRequest = http.expectOne('/api/rental-requests');
  expect(newRequest.request.body).toEqual({
    equipmentId: 'E-15',
    rentalDays: 2,
  });
  newRequest.flush({ receiptId: 'R-202' });

  const actual = facade.state();
  expect(actual.scopeEpoch).toBe(8);
  expect(actual.submission.kind).toBe('succeeded');
  if (actual.submission.kind === 'succeeded') {
    expect(actual.submission.receiptId).toBe('R-202');
  }

  http.verify({ ignoreCancelled: true });
});

it('không phát lệnh khi chưa xác minh scope hoặc sau sign-out', () => {
  const facade = TestBed.inject(RentalComposerFacade);
  const http = TestBed.inject(HttpTestingController);

  facade.changeDraft({ equipmentId: 'E-14', rentalDays: 3 });
  expect(facade.state().draft.equipmentId).toBe('');
  expect(facade.canSubmit()).toBeFalse();
  facade.submit();
  http.expectNone('/api/rental-requests');

  facade.changeVerifiedScope(7);
  facade.changeDraft({ equipmentId: 'E-14', rentalDays: 3 });
  facade.submit();
  const pending = http.expectOne('/api/rental-requests');

  // Logout thực tế do auth adapter thực hiện; signOut chỉ reset local.
  facade.signOut(8);
  expect(pending.cancelled).toBeTrue();
  expect(facade.state().scopeEpoch).toBe(8);
  expect(facade.state().submission.kind).toBe('idle');
  expect(facade.canEdit()).toBeFalse();

  facade.changeDraft({ equipmentId: 'E-15', rentalDays: 2 });
  facade.submit();
  http.expectNone('/api/rental-requests');
  http.verify({ ignoreCancelled: true });
});
```

Test này nằm trong cùng `describe` và dùng chung cấu hình `beforeEach` ở phần trước. `oldRequest.cancelled === true` xác nhận **HTTP subscription phía client** đã bị hủy; **không** khẳng định backend đã rollback POST hay chưa bao giờ nhận yêu cầu. Reducer còn cần unit test guard epoch ở mục 18 để xử lý những callback ngoài RxJS.

## 21. Test template `OnPush`: click chỉ tạo intent, response mới tạo success

Integration test ở mức component giúp kiểm tra đường đi **input → command → API → state → DOM**.

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('RentalComposerComponent', () => {
  it('hiển thị đang gửi trước, biên nhận chỉ sau HTTP success', async () => {
    await TestBed.configureTestingModule({
      imports: [RentalComposerComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();

    const fixture = TestBed.createComponent(RentalComposerComponent);
    const http = TestBed.inject(HttpTestingController);
    fixture.componentInstance.facade.changeVerifiedScope(7);
    fixture.detectChanges();

    const element = fixture.nativeElement as HTMLElement;
    const equipment = element.querySelector('#equipment') as HTMLInputElement;
    const days = element.querySelector('#days') as HTMLInputElement;
    const submit = element.querySelector('button') as HTMLButtonElement;
    const content = () => element.textContent ?? '';

    equipment.value = 'E-14';
    equipment.dispatchEvent(new Event('input', { bubbles: true }));
    days.value = '3';
    days.dispatchEvent(new Event('input', { bubbles: true }));
    fixture.detectChanges();

    expect(submit.disabled).toBeFalse();
    submit.click();
    fixture.detectChanges();

    expect(content()).toContain('Đang gửi yêu cầu');
    expect(content()).not.toContain('R-101');

    const request = http.expectOne('/api/rental-requests');
    expect(request.request.body).toEqual({
      equipmentId: 'E-14',
      rentalDays: 3,
    });
    request.flush({ receiptId: 'R-101' });

    await fixture.whenStable();
    fixture.detectChanges();
    expect(content()).toContain('Đã tạo yêu cầu: R-101');

    fixture.destroy();
    http.verify();
  });
});
```

Test chứng minh **nút click không tự hiển thị “đã thành công”** trước khi API trả biên nhận. Component dùng `ChangeDetectionStrategy.OnPush`; việc đọc Signal trong template giúp Angular biết view cần được kiểm tra khi state đổi. `fixture.detectChanges()/whenStable()` đồng bộ lượt render thay vì đoán DOM phải thay đổi ngay tại dòng `submit()`.

## 22. Những lỗi thiết kế thường gặp

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| Log chỉ có `SET_STATE`, không biết người dùng đã yêu cầu gì | Action mô tả thao tác kỹ thuật thay vì nghiệp vụ | Đặt tên theo ý định/kết quả và chủ thể |
| Vừa click đã hiện “Đã gửi thành công” | Gọi `SubmitSucceeded` trước khi backend xác nhận | Phân biệt `Requested/Started` với `Succeeded` |
| Đổi form trong khi HTTP chờ làm request dùng giá trị mới | Handler đọc từ form mutable muộn | Chụp payload bất biến khi phát command |
| Hai lần click tạo hai yêu cầu trùng | Không có chính sách concurrency hoặc khóa UI | Chọn `exhaustMap` / guard / idempotency server theo nghiệp vụ |
| Hai lệnh quan trọng bị mất | Dùng `switchMap`, `exhaustMap` hoặc debounce sai mục đích | Dùng `concatMap` hoặc queue bền vững nếu mọi lệnh phải thực hiện |
| Response A ghi đè state của command B | Không mang ID tương quan qua outcome | Kiểm tra `commandId` khi reducer commit |
| A → B → A khiến kết quả A cũ hiện ở A mới | Chỉ so entity/tenant ID | Gắn `scopeEpoch`/request generation |
| Logout nhưng request cũ vẫn chiếm `exhaustMap` | Chỉ reset reducer, không teardown Effect | `switchMap` theo scope ở outer pipeline |
| `Subject.next` trước khi có subscriber làm mất command | Subject không lưu lịch sử | Thiết lập subscription trước, hoặc queue phù hợp |
| `toObservable(signal)` bỏ command trung gian | Signal phản ánh giá trị hiện tại, không log mọi `set` | Dùng event stream/action cho từng lệnh |
| HTTP lỗi khiến luồng command ngừng | `catchError` nằm ngoài outer stream dài hạn | Bắt lỗi trong từng inner và trả outcome có kiểu |
| Timeout được hiểu là chắc chắn chưa tạo đơn | Không phân biệt lỗi network với kết quả server chưa biết | Reconcile/idempotency key, không gửi lại mù quáng |
| `unsubscribe()` bị coi là đã hủy hợp đồng | Nhầm dừng nghe với hủy nghiệp vụ | Thiết kế command hủy riêng được server xác nhận |
| Reducer tự gọi `HttpClient` | Trộn transition và side effect | Reducer thuần, Effect/handler xử lý IO |
| Event chứa nguyên `HttpErrorResponse`/form object | Thông điệp khó serialize, có thể chứa dữ liệu dư | Map sang reason code và payload tối thiểu |
| Component vừa có Signal state vừa có NgRx state giống nhau | Hai nguồn sự thật phải đồng bộ thủ công | Chọn một chủ sở hữu, dùng selector/computed dẫn xuất |
| Dùng client `tenantId` làm bằng chứng quyền truy cập | Nhầm context UI với phân quyền | Backend xác thực và kiểm tra quyền mỗi command |
| Retry cùng ý định nhưng tạo ID mới liên tục | Thiếu hợp đồng idempotency | Giữ key của ý định khi retry và backend phải hỗ trợ |

### Checklist review một command mới

Trước khi merge, có thể kiểm tra theo trình tự:

1. **Đây là state hay command?** Nếu chỉ là số lượng/sort/filter từ state hiện tại, một Signal + `computed` có thể đủ.
2. **Tên có ngữ nghĩa không?** Có phân biệt yêu cầu, đang xử lý và kết quả đã được xác nhận?
3. **Payload đủ để tái hiện ý định không?** Có phải đọc lại form mutable hay một biến toàn cục về sau?
4. **Chính sách concurrency là gì?** Bỏ, xếp hàng, song song hay hủy lượt cũ?
5. **Quy tắc đúng/sai nằm ở đâu?** Validator frontend để UX; backend kiểm tra quyền và bất biến nghiệp vụ.
6. **Ai sở hữu scope và subscription?** Khi rời route hoặc logout, nguồn cũ được hủy thế nào?
7. **Outcome nào được phép commit?** Có `commandId`, `scopeEpoch` và guard tương ứng?
8. **Nếu response bị mất nhưng POST thành công thì sao?** Có cơ chế reconcile/idempotency không?
9. **Có test cả điều được phép và bị chặn?** Không chỉ kiểm tra kết quả “happy path”.

## 23. Bài tập thực hành: thiết kế luồng yêu cầu thuê

Một màn hình cho thuê thiết bị có các dữ kiện độc lập sau:

| Dữ kiện | Giá trị minh họa |
|---|---|
| Thiết bị | `E-14` |
| Số ngày thuê | `3` |
| Quy tắc client cho số ngày | Số nguyên từ 1 đến 30 |
| Epoch của scope hiện tại | `7` |
| Command ID lượt đầu | `cmd-101` |
| Biên nhận khi backend xác nhận | `R-101` |

Khi người dùng nhấn “Gửi yêu cầu thuê”, API có thể trả thành công với biên nhận, `409 Conflict` vì thiết bị không còn sẵn hoặc timeout không rõ backend đã nhận lệnh chưa. Người dùng cũng có thể chuyển sang scope epoch 8 khi request epoch 7 đang chạy.

**Phần A — Mô hình thông điệp**

1. Đặt tên và khai báo kiểu `SubmitRentalCommand` với `equipmentId`, `rentalDays`, `commandId`, `scopeEpoch`. Vì sao nên chụp snapshot khi người dùng nhấn nút?
2. Phân biệt bốn thông điệp `DraftChanged`, `SubmitRequested`, `SubmissionStarted`, `SubmissionSucceeded`. Thông điệp nào chỉ có thể phát sau khi backend xác nhận biên nhận?
3. Thiết kế `SubmissionFailed` với `reasonCode` có kiểu. Vì sao không lưu nguyên `HttpErrorResponse` vào NgRx Store?
4. Viết một state union phân biệt `idle/pending/succeeded/failed`. Bảo đảm state `pending` có ID lệnh, `succeeded` có biên nhận, và state `idle` không mang receipt của lượt trước.
5. Viết transition table và reducer thuần có guard đúng `commandId + epoch`.

**Phần B — Điều phối RxJS theo nghiệp vụ**

6. Người dùng nhấn Submit A rồi nhấn lại B trong lúc A vẫn chờ. Nếu sản phẩm yêu cầu chỉ một lệnh gửi tại một thời điểm, chọn toán tử nào? B bị bỏ hay xếp hàng?
7. Nếu sản phẩm thật sự yêu cầu ghi nhận **cả A và B** như hai giao dịch riêng, đổi toán tử nào và cần bổ sung cơ chế nhận diện/giới hạn hàng đợi ra sao?
8. Người dùng đổi thành phố để **tìm thiết bị** và chỉ muốn kết quả mới nhất. Toán tử nào phù hợp hơn, và vì sao không áp dụng cùng chính sách ấy máy móc cho POST thuê?
9. Một HTTP 409 xảy ra khi submit. Hãy phát outcome hợp lệ và cập nhật state. Trong pipeline dài hạn, đặt `catchError` ở đâu để lần command tiếp theo vẫn được xử lý?
10. Timeout xảy ra sau khi server đã tạo `R-101` nhưng response bị mất. Có được phát `SubmissionSucceeded` không? Có nên tạo ngay một command với idempotency key mới? Nêu kế hoạch tra cứu/tránh trùng.

**Phần C — Scope, NgRx và kiểm thử**

11. Trong lúc `cmd-101` epoch 7 đang chạy, user chuyển scope sang epoch 8. Những thao tác nào cần thực hiện đối với HTTP, state cục bộ và cached data?
12. Callback của `cmd-101` về muộn trong epoch 8. Chứng minh reducer phải giữ nguyên state, kể cả khi client cancellation không thực sự hủy được callback bên ngoài.
13. Dùng `createActionGroup` đặt tên các action `Submit Requested`, `Submission Succeeded`, `Submission Failed`. Tách reducer thuần khỏi Effect gọi HTTP.
14. Vì sao chỉ có reducer reset trên action `Scope Changed` chưa đủ nếu Effect vẫn dùng `exhaustMap` đang xử lý scope cũ?
15. Viết test thuần cho `idle → pending → succeeded`, test bỏ response sai `commandId` và epoch, test HTTP chỉ tạo một request khi nhấn lặp.
16. Dùng `TestScheduler` so sánh `exhaustMap` và `concatMap` với hai command A/B đến gần nhau.

### Đáp án định hướng

**Một ý định hợp lệ:** từ bản nháp `E-14`, `3` ngày, tạo `SubmitRentalRequest` mang `commandId='cmd-101'`, `scopeEpoch=7`. Handler phát `SubmissionStarted` và gọi HTTP. Chỉ sau khi server xác nhận biên nhận `R-101`, kết quả mới là `SubmissionSucceeded(commandId='cmd-101', receiptId='R-101')`; reducer chuyển sang `succeeded`.

**Khi nhấn lặp:** `exhaustMap` bỏ B trong lúc A còn đang chạy; `concatMap` xếp B chờ và xử lý lần lượt. Cả hai không đồng nghĩa chống trùng phía backend. Với tìm kiếm chỉ cần điều kiện mới nhất, `switchMap` phù hợp nhưng nó không tự hoàn tác POST đã gửi.

**Khi lỗi:** HTTP 409 có thể được chuẩn hóa thành `REJECTED`; lỗi ngoài mạng hoặc payload không đúng cần chính sách phân loại khác trong production. Timeout không chứng minh backend chưa thành công, nên cần query trạng thái command/idempotency trước khi tạo một ý định mới. Không hiển thị “Đã tạo yêu cầu” nếu chưa có xác nhận tin cậy.

**Khi đổi scope:** epoch 8 khiến state của epoch 7 được reset, HTTP thuộc scope cũ bị unsubscribe theo outer `switchMap`, cache theo scope cũ phải được xử lý, và mọi outcome mang epoch 7 bị reducer bỏ qua. Khi test, `HttpTestingController.cancelled` chứng minh cancellation phía client, không chứng minh backend đã rollback.

## 24. Ghi nhớ

**Action/command tốt nói lên ý nghĩa nghiệp vụ, không chỉ mô tả việc gán state.** Hãy phân biệt UI event, command yêu cầu thực hiện, event kết quả đã xảy ra và state hiện tại. Đặt tên theo ngôn ngữ nghiệp vụ, chụp payload tại thời điểm phát lệnh, giữ correlation ID để ghép outcome và kiểm tra scope khi dữ liệu bất đồng bộ trả về.

**Reducer và `computed` phải xử lý dữ liệu thuần; HTTP và side effect thuộc handler/Effect.** Dùng RxJS để quyết định yêu cầu nào được hủy, bỏ, xếp hàng hoặc chạy song song; không dùng một toán tử cho mọi nghiệp vụ. Dùng `Subject` hay NgRx actions cho những lệnh cần ghi nhận từng lần, còn Signal thể hiện state hiện tại và giá trị dẫn xuất.

Cuối cùng, một POST bị unsubscribe có thể vẫn thành công trên server; retry cần hợp đồng idempotency/reconciliation. Kiểm thử phải chứng minh cả **transition hợp lệ, event lỗi thời bị từ chối, số request thật, thứ tự command và dữ liệu nào còn được phép cập nhật UI sau đổi phiên**. Khi những điều đó rõ ràng, hệ thống reactive có thể phát triển mà vẫn giữ được ngữ nghĩa của hành vi người dùng và tính đúng của state.
