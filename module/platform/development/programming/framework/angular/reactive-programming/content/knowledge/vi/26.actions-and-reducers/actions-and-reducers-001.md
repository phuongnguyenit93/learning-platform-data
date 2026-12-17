# Đặt tên action theo nguồn và sự kiện xảy ra

Trong Angular dùng NgRx, một nút **“Gửi yêu cầu thuê”** có thể khiến component dispatch action, Effect gọi API, reducer chuyển trạng thái sang đang gửi, và cuối cùng API trả về biên nhận hoặc lỗi. Nếu mọi thông điệp đều mang tên `SAVE_DATA`, `SET_LOADING` hay `UPDATE_REQUEST`, người đọc action log sẽ không biết **ai phát thông điệp**, **điều gì vừa xảy ra** và **nghiệp vụ đã thành công hay chưa**.

Quy ước tên action **`[Nguồn phát] Sự kiện`** giải quyết chính vấn đề này. Ví dụ, `[Rental Request Page] Submit Requested` nói rằng trang đã yêu cầu gửi; `[Rental Requests API] Submission Succeeded` nói rằng một yêu cầu đã nhận kết quả thành công từ API. Hai thông điệp đều liên quan “gửi”, nhưng **không được đổi tên thành cùng một sự kiện**.

Bài thuộc chương **Action và reducer** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module học cách tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Ở đây ta tập trung vào **cách đặt tên NgRx action theo nguồn và sự kiện đã được ghi nhận**, đồng thời dùng những tên đó để nối component, reducer, Effect và tests thành một luồng có thể kiểm tra.

Ví dụ xuyên suốt: trên màn hình yêu cầu thuê thiết bị, người dùng chọn **`E-14`**, nhập **`3` ngày thuê**, rồi bấm Gửi. API có thể trả biên nhận **`R-101`**, trả lỗi từ chối, hoặc mất kết nối. Đây là tình huống học tập minh họa, không phải một hợp đồng thuê thật. Các đoạn code dùng TypeScript `strict`, Angular standalone, NgRx Store/Effects, Signals và RxJS. Nếu chạy ví dụ HTTP, ứng dụng cần cấu hình `provideHttpClient()` cùng `provideStore()/provideEffects()` hoặc cách đăng ký NgRx tương ứng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của **nguồn (source)** và **sự kiện (event)** trong tên một NgRx action.
2. Phân biệt tên mô tả **ý định được phát** với tên mô tả **kết quả nghiệp vụ đã xác nhận**.
3. Đặt tên action nhất quán cho **Page, Dialog, Form, API, Session** và những nguồn khác mà không gắn action với reducer tiêu thụ.
4. Khai báo action bằng `createActionGroup`, `props` và sử dụng các creator được sinh ra đúng kiểu.
5. Chọn payload có thể serialize, đủ định danh cho thao tác và đối chiếu kết quả bất đồng bộ.
6. Viết reducer thuần dựa trên action có ý nghĩa và guard ngăn kết quả cũ ghi đè state mới.
7. Viết Effect biến action yêu cầu thành action kết quả, bắt lỗi trong luồng HTTP mà không làm ngừng hệ thống.
8. Biết lúc nào state cục bộ nên dùng `signal` hoặc `computed` thay vì đưa mọi cú click lên Store.
9. Đọc action trace, viết unit test và integration test xác minh đúng **tên, nguồn, thứ tự và payload**.

## 2. Một thao tác người dùng có nhiều sự kiện ở nhiều nguồn

Một button click không đồng nghĩa yêu cầu thuê đã được chấp thuận:

```mermaid
flowchart TD
  A["Rental Request Page: người dùng bấm Gửi"] --> B["[Rental Request Page] Submit Requested"]
  B --> C["Reducer: submission = pending"]
  B --> D["Effect: POST /api/rental-requests"]
  D --> E{API trả kết quả}
  E -->|Biên nhận hợp lệ| F["[Rental Requests API] Submission Succeeded"]
  E -->|Bị từ chối/lỗi| G["[Rental Requests API] Submission Failed"]
  F --> H["Reducer: submitted + receiptId"]
  G --> I["Reducer: failed + reasonCode"]
  C --> J["Store selector / Signal"]
  H --> J
  I --> J
  J --> K["Angular template"]
```

Ba câu hỏi tách biệt:

- **Nguồn nào biết sự kiện?** Trang biết người dùng đã gửi ý định; API adapter biết request nhận phản hồi; Session service biết người dùng đã đăng xuất.
- **Điều gì thật sự đã xảy ra ở nguồn ấy?** “Submit requested” là **yêu cầu đã phát**; “Submission succeeded” là **API xác nhận thành công**; “Signed out” là **phiên đã được xác nhận kết thúc** theo hợp đồng ứng dụng.
- **Ai cần phản ứng?** Reducer, Effect, logger và selector có thể cùng quan tâm một action. Nhưng **người tiêu thụ không phải nguồn đặt tên**.

Một action có thể được reducer xử lý và Effect theo dõi cùng lúc. Điều đó không làm tên action chuyển thành `[Reducer] Update State` hoặc `[Effect] Call API`: tên vẫn nói về **nguồn phát và sự kiện**.

## 3. Cú pháp `[Source] Event` trong NgRx

Action trong Store là một object có thuộc tính `type`. NgRx dùng chuỗi kiểu thường theo mẫu:

```text
[Source] Event
  │       │
  │       └── Sự kiện/ý định được ghi nhận tại nguồn ấy
  └────────── Nơi hoặc tác nhân phát action
```

Ví dụ:

```ts
{
  type: '[Rental Request Page] Submit Requested',
  commandId: 'cmd-101',
  equipmentId: 'E-14',
  rentalDays: 3,
  scopeEpoch: 7,
}
```

Trong đó:

- `[Rental Request Page]` định danh **nguồn phát** action. Nó không có nghĩa action chỉ được sử dụng bởi một reducer của trang đó.
- `Submit Requested` nói rằng **một yêu cầu gửi đã được tạo**. Nó không khẳng định backend đã tạo đơn.
- `commandId`, `equipmentId`, `rentalDays`, `scopeEpoch` là **payload có kiểu**; chúng không phải thành phần của chuỗi `type`.

**Không có yêu cầu cú pháp** rằng mọi action của NgRx đều phải theo mẫu này mới chạy được. Nhưng đó là quy ước rất hữu ích để log dễ đọc, truy nguồn gốc sự kiện và giữ ngữ nghĩa khi ứng dụng lớn dần.

### Phân biệt tên hiển thị trong DevTools và tên hàm action creator

Với `createActionGroup`, một event tên `'Submit Requested'` thường sinh creator `submitRequested`:

```ts
RentalRequestPageActions.submitRequested({
  commandId: 'cmd-101',
  equipmentId: 'E-14',
  rentalDays: 3,
  scopeEpoch: 7,
});
// type: '[Rental Request Page] Submit Requested'
```

`submitRequested` là **tên hàm TypeScript**; `'[Rental Request Page] Submit Requested'` là **giá trị `type` của action**. Khi xem Redux DevTools, unit tests hoặc log, phải biết mình đang kiểm tra cái nào.

## 4. Chọn nguồn phát đúng, không đặt theo nơi tiếp nhận

Nguồn trả lời: **“Sự kiện được quan sát/phát ở đâu?”**, không phải “Reducer nào cập nhật state?” hay “API nào sẽ được gọi?”.

| Nguồn | Khi nào phù hợp | Action minh họa |
|---|---|---|
| `Rental Request Page` | Người dùng thao tác trên trang tạo yêu cầu | `[Rental Request Page] Submit Requested` |
| `Rental Request Form` | Một form con độc lập phát sự kiện đã chuẩn hóa | `[Rental Request Form] Draft Changed` |
| `Cancel Rental Dialog` | Người dùng xác nhận trong hộp thoại hủy | `[Cancel Rental Dialog] Cancellation Confirmed` |
| `Rental Requests API` | HTTP trả kết quả/đã được adapter xác thực | `[Rental Requests API] Submission Succeeded` |
| `Session` | Hệ thống phiên công bố kết thúc phiên | `[Session] Signed Out` |
| `Rental Notifications` | Nguồn thông báo thời gian thực nhận thông điệp | `[Rental Notifications] Request Status Received` |

**Cùng một intent có thể đến từ nhiều nơi.** Nếu trang danh sách và dialog chi tiết đều cho phép hủy, có thể có hai action nguồn UI riêng:

```text
[Rental Requests Page] Cancellation Requested
[Rental Detail Dialog] Cancellation Requested
```

Sau đó Effect hoặc facade có thể chuyển cả hai thành một command xử lý chung, hoặc một nguồn nghiệp vụ chung có contract ổn định. **Đừng ép hai nguồn UI khác nhau đều giả vờ là `[Rental Requests Page]`** chỉ để tái sử dụng một action creator. Cần cân nhắc mức độ chia sẻ: action diễn đạt fact nghiệp vụ dùng chung thường phù hợp hơn tên gắn component.

Ngược lại, không nên đặt source quá chi tiết đến mức tên action đổi mỗi lần tái cấu trúc file, CSS hoặc cây component. `[RequestCardButton] Clicked` thường yếu hơn `[Rental Requests Page] Cancellation Requested` vì cái sau phản ánh ý nghĩa và phạm vi ổn định.

## 5. “Sự kiện xảy ra” không có nghĩa mọi action đều là kết quả cuối cùng

Trong event-oriented naming, phần `Event` cần trung thực về **điều nguồn đó biết tại thời điểm dispatch**.

| Thời điểm | Tên phù hợp | Tên dễ gây hiểu sai |
|---|---|---|
| Người dùng nhấn Gửi; input đã qua validation cục bộ | `Submit Requested` | `Submission Succeeded` |
| Người dùng chọn thiết bị | `Equipment Selected` | `Equipment Saved` |
| Form phát nội dung mới | `Rental Days Changed` | `Rental Validated By Server` |
| HTTP bắt đầu theo một command | `Submission Started` (nếu cần một action riêng) | `Rental Request Created` |
| API xác nhận tạo yêu cầu và trả biên nhận | `Submission Succeeded` | `Submit Button Clicked` |
| API trả lỗi/từ chối | `Submission Failed` hoặc mã chuyên biệt hơn | `Submission Cancelled` |
| Hệ thống xác nhận logout | `Signed Out` | `Logout Button Clicked` khi chưa hoàn tất logout |

Một `Submit Requested` có thể được gọi là **command-like action**: sự kiện xảy ra là *ý định gửi đã được phát*, không phải *nghiệp vụ đã hoàn thành*. Đây vẫn là tên đúng ngữ nghĩa khi nguồn thực sự ghi nhận yêu cầu.

### Phân biệt sự kiện UI và sự kiện domain

`[Rental Request Page] Submit Button Clicked` hoàn toàn trung thực nếu hệ thống thực sự cần ghi nhận click. Nhưng phần lớn luồng nghiệp vụ cần biết **ý định gửi yêu cầu thuê**, không phải cấu trúc DOM của trang; `Submit Requested` giúp handler tái sử dụng và test dễ hơn.

`[Rental Requests API] Submission Succeeded` diễn đạt kết quả từ lớp tương tác API. Nếu hệ thống có **domain event đã được backend ghi bền vững** như `RentalRequestCreated`, cần phân biệt nó với `Submission Succeeded` của client; hai tên không tự động tương đương trong các hệ thống có job bất đồng bộ, xử lý chờ duyệt hoặc eventual consistency.

Lỗi kỹ thuật cũng cần đặt tên chính xác. Một timeout không chứng minh backend chưa tạo yêu cầu. Action `Submission Failed` trong ví dụ chỉ nghĩa **lượt gửi từ client không nhận được xác nhận thành công**; nếu bài toán cần khẳng định trạng thái nghiệp vụ, hãy tách `Submission Rejected` và `Submission Outcome Unknown`. Đừng gọi một trường hợp chưa rõ là “đã hủy” hoặc “chắc chắn thất bại”.

## 6. Những tên nên tránh và tên thay thế

| Tên mơ hồ/kỹ thuật | Thay bằng tên thể hiện nguồn và fact | Lợi ích |
|---|---|---|
| `SAVE` | `[Rental Request Page] Submit Requested` | Rõ ý định đang phát |
| `SAVE_SUCCESS` | `[Rental Requests API] Submission Succeeded` | Thành công thuộc API, không phải click |
| `SET_ERROR` | `[Rental Requests API] Submission Failed` | Có loại tác vụ đang thất bại |
| `SET_LOADING` | `[Rental Request Page] Submit Requested` rồi reducer suy ra `pending` | Không cần command để thay một cờ kỹ thuật |
| `UPDATE_STATE` | `[Rental Request Form] Rental Days Changed` | Diễn đạt nguồn thay đổi |
| `LOAD_DATA` | `[Rental Requests Page] Refresh Requested` | Rõ vì sao cần tải lại |
| `GET_DATA_SUCCESS` | `[Rental Requests API] Requests Loaded` | Rõ đối tượng nào đã tải |
| `LOGOUT` | `[Account Menu] Sign Out Requested` | Chưa nói logout đã hoàn tất |
| `LOGOUT_SUCCESS` | `[Session] Signed Out` | Sự kiện sau khi phiên được xác nhận kết thúc |
| `RESET_STORE` | `[Session] Context Changed` | Reducer tự quyết định reset state vì lý do nghiệp vụ |
| `DELETE_ITEM` | `[Rental Detail Dialog] Cancellation Confirmed` | Không nhầm xóa UI với hủy nghiệp vụ |

Không cần thay **mọi** tên action có chữ `Load` thành `Loaded`. `Load Requested` là một ý định hợp lệ, còn `Loaded` là kết quả. Từ ngữ nên phản ánh **thứ tự sự kiện thực tế**.

### Quy ước ngữ pháp

Một team có thể thống nhất:

- **Nguồn:** danh từ riêng có thể hiểu được, ví dụ `Rental Request Page`, `Rental Requests API`, `Session`.
- **Ý định UI:** động từ + `Requested`, `Selected`, `Changed`, `Confirmed` tùy hành vi.
- **Kết quả:** quá khứ như `Loaded`, `Created`, `Succeeded`, `Failed`, `Rejected`.
- **Kiểu chuỗi:** giữ `[Source] Event` nhất quán; không trộn `[RENTAL_PAGE] SUBMIT`, `rental/save` và `saveSuccess` trên cùng feature mà không có lý do.

“Quy ước” cần được áp dụng ở cấp **toàn bộ action catalog** của feature; nếu team đã có chuẩn khác nhưng vẫn diễn đạt đúng nguồn và fact, quan trọng nhất là tính rõ ràng và nhất quán, không phải một chuỗi từ cố định.

## 7. `createActionGroup`: khai báo theo nguồn

NgRx cung cấp `createActionGroup` để gom các action có **cùng nguồn**. Một file action có thể chứa nhiều group cho các nguồn khác nhau; **không gom mọi thông điệp của một feature vào một source giả chỉ vì tiện quản lý file**.

```ts
// rental-request.actions.ts
import { createActionGroup, props } from '@ngrx/store';

export type SubmissionFailureCode =
  | 'REJECTED'
  | 'TECHNICAL';

export const RentalRequestPageActions = createActionGroup({
  source: 'Rental Request Page',
  events: {
    'Equipment Selected': props<{ equipmentId: string }>(),
    'Rental Days Changed': props<{ rentalDays: number }>(),
    'Submit Requested': props<{
      commandId: string;
      equipmentId: string;
      rentalDays: number;
      scopeEpoch: number;
    }>(),
  },
});

export const RentalRequestsApiActions = createActionGroup({
  source: 'Rental Requests API',
  events: {
    'Submission Succeeded': props<{
      commandId: string;
      scopeEpoch: number;
      receiptId: string;
    }>(),
    'Submission Failed': props<{
      commandId: string;
      scopeEpoch: number;
      reasonCode: SubmissionFailureCode;
    }>(),
  },
});

export const SessionActions = createActionGroup({
  source: 'Session',
  events: {
    'Context Changed': props<{ scopeEpoch: number }>(),
    'Signed Out': props<{ scopeEpoch: number }>(),
  },
});
```

Những type tương ứng:

```ts
const requested = RentalRequestPageActions.submitRequested({
  commandId: 'cmd-101',
  equipmentId: 'E-14',
  rentalDays: 3,
  scopeEpoch: 7,
});

console.log(requested.type);
// '[Rental Request Page] Submit Requested'

const succeeded = RentalRequestsApiActions.submissionSucceeded({
  commandId: 'cmd-101',
  scopeEpoch: 7,
  receiptId: 'R-101',
});
// type: '[Rental Requests API] Submission Succeeded'
```

Các creator tự bổ sung `type` vào object action. TypeScript kiểm tra payload theo `props`: thiếu `receiptId` khi gọi `submissionSucceeded` hoặc thêm field không phù hợp tại object literal sẽ bị compiler phát hiện. Với dữ liệu nhận từ backend, vẫn cần kiểm tra JSON thực tế vì **kiểu TypeScript không tự validate runtime**.

Không tạo hai action với **cùng chuỗi `type`** nhưng hợp đồng payload khác nhau. Action type phải giúp Store, Effects và DevTools nhận diện ổn định một loại sự kiện. Nếu hai nguồn khác nhau cùng xảy ra “Refresh Requested”, hãy dùng hai source phân biệt hoặc thiết kế một nguồn chung thật sự có nghĩa.

## 8. Payload phải kể đủ câu chuyện, nhưng không chứa cả state

Tên action giải thích **loại sự kiện**; payload giải thích **sự kiện cụ thể**.

```ts
RentalRequestPageActions.submitRequested({
  commandId: 'cmd-101',
  equipmentId: 'E-14',
  rentalDays: 3,
  scopeEpoch: 7,
});
```

Payload này đủ biết một lệnh gửi yêu cầu thuê nào đã được phát. Không cần truyền nguyên `FormGroup`, `HttpClient`, `Subscription`, một phần tử DOM hoặc cả global state:

```ts
// Không nên:
// dispatch({
//   type: '[Rental Request Page] Submit Requested',
//   form: this.form,         // có methods và state mutable
//   http: this.http,         // service, không phải dữ liệu sự kiện
//   element: buttonElement, // DOM không serializable
//   fullStore: entireState, // dữ liệu dư và dễ trở nên lỗi thời
// });
```

| Trường | Vì sao cần | Lưu ý |
|---|---|---|
| `commandId` | Ghép outcome API với intent tương ứng | Chỉ là correlation nếu backend không hỗ trợ idempotency |
| `equipmentId` | Chỉ thực thể cần thuê | Không tự chứng minh quyền truy cập |
| `rentalDays` | Snapshot số ngày ở thời điểm gửi | Client và backend đều cần kiểm tra giới hạn |
| `scopeEpoch` | Phân biệt lượt phiên/ngữ cảnh trong ứng dụng | Không phải token xác thực |
| `receiptId` trong success | Backend đã trả biên nhận | Không tự sinh ở component khi click |
| `reasonCode` trong failure | Cho UI chọn thông báo/cách xử lý | Không chuyển nguyên exception hoặc stack trace vào action |

**Chụp snapshot tại thời điểm dispatch.** Nếu Effect phải tự đọc lại ô nhập từ component sau một khoảng chờ, người dùng có thể đã sửa form, khiến payload được gửi không còn là điều họ yêu cầu lúc click. Ngược lại, nếu một thao tác chỉ là `Rental Days Changed`, action đó chỉ cần giá trị mới của trường liên quan, không phải cả form.

Đối với dữ liệu nhạy cảm, không đưa access token, mật khẩu hoặc thông tin không cần thiết vào Store actions vì chúng có thể xuất hiện trong DevTools/log. Authorization của backend phải lấy từ phiên đáng tin cậy và kiểm tra từng request, không dựa vào `scopeEpoch` hoặc ID do client gửi.

## 9. State model giúp kiểm tra action có kể đúng sự kiện hay không

Từ một tên action tốt, ta có thể dự đoán reducer được phép làm gì. `Submit Requested` có thể chuyển pha sang **pending**, không được tự sinh biên nhận; `Submission Succeeded` chỉ hợp lệ khi tương ứng một command đang pending.

```ts
// rental-request.state.ts
export interface RentalDraft {
  readonly equipmentId: string;
  readonly rentalDays: number;
}

export type SubmissionState =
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
      readonly reasonCode: SubmissionFailureCode;
    };

export interface RentalRequestState {
  readonly scopeEpoch: number;
  readonly sessionActive: boolean;
  readonly draft: RentalDraft;
  readonly submission: SubmissionState;
}

export const initialRentalState: RentalRequestState = {
  scopeEpoch: 0,
  sessionActive: false,
  draft: { equipmentId: '', rentalDays: 1 },
  submission: { kind: 'idle' },
};

export function validRentalDraft(draft: RentalDraft): boolean {
  return draft.equipmentId.trim().length > 0
    && Number.isInteger(draft.rentalDays)
    && draft.rentalDays >= 1
    && draft.rentalDays <= 30;
}
```

Quy tắc **1–30 ngày** chỉ dành cho ví dụ học tập. Backend cần kiểm tra lại giới hạn thực tế cùng quyền với thiết bị và tình trạng sẵn sàng. `SubmissionState` là **discriminated union**: ở `pending` có ID command; ở `succeeded` có biên nhận; ở `failed` có lý do; `idle` không mang dữ liệu của lượt trước.

### Ma trận action → ý nghĩa → transition

| Action | Nguồn | Thay đổi state nào? |
|---|---|---|
| `Equipment Selected` | Page | Thay `draft.equipmentId` nếu người dùng được chỉnh |
| `Rental Days Changed` | Page | Thay `draft.rentalDays` nếu người dùng được chỉnh |
| `Submit Requested` | Page | Nếu hợp lệ: `idle → pending` với command ID |
| `Submission Succeeded` | API | Nếu ID/epoch khớp pending: `pending → succeeded` |
| `Submission Failed` | API | Nếu ID/epoch khớp pending: `pending → failed` |
| `Context Changed` | Session | Xóa draft và state của epoch trước |
| `Signed Out` | Session | Reset state theo epoch mới; đồng thời Effect hủy nguồn cũ |

Chỉ action có tên **`Submission Succeeded`** mới được đưa receipt mới vào `SubmissionState.succeeded`. Nếu component có thể dispatch một action cùng ý nghĩa tại thời điểm click, mô hình đã **đặt sai ranh giới sự thật**.

## 10. Reducer: không đổi tên action thành lệnh ghi state

`createReducer` nhận những action đã khai báo. Reducer là một **hàm thuần**: không gọi HTTP, không phát thông điệp mới, không sinh ID ngẫu nhiên và không mutate state cũ.

```ts
// rental-request.reducer.ts
import { createReducer, on } from '@ngrx/store';

function resetForScope(
  epoch: number,
  sessionActive: boolean,
): RentalRequestState {
  return { ...initialRentalState, scopeEpoch: epoch, sessionActive };
}

function canEdit(state: RentalRequestState): boolean {
  return state.sessionActive
    && (state.submission.kind === 'idle'
      || state.submission.kind === 'failed');
}

export const rentalRequestReducer = createReducer(
  initialRentalState,

  on(RentalRequestPageActions.equipmentSelected,
    (state, { equipmentId }) => {
      if (!canEdit(state)) return state;
      return {
        ...state,
        draft: { ...state.draft, equipmentId },
        submission: { kind: 'idle' },
      };
    }
  ),

  on(RentalRequestPageActions.rentalDaysChanged,
    (state, { rentalDays }) => {
      if (!canEdit(state)) return state;
      return {
        ...state,
        draft: { ...state.draft, rentalDays },
        submission: { kind: 'idle' },
      };
    }
  ),

  on(RentalRequestPageActions.submitRequested, (state, action) => {
    const draft: RentalDraft = {
      equipmentId: action.equipmentId,
      rentalDays: action.rentalDays,
    };

    if (action.scopeEpoch !== state.scopeEpoch
      || !state.sessionActive
      || state.submission.kind !== 'idle'
      || !validRentalDraft(draft)
      || draft.equipmentId !== state.draft.equipmentId
      || draft.rentalDays !== state.draft.rentalDays) {
      return state;
    }

    return {
      ...state,
      submission: {
        kind: 'pending',
        commandId: action.commandId,
        scopeEpoch: action.scopeEpoch,
      },
    };
  }),

  on(RentalRequestsApiActions.submissionSucceeded, (state, action) => {
    const s = state.submission;
    if (s.kind !== 'pending'
      || action.scopeEpoch !== state.scopeEpoch
      || s.scopeEpoch !== action.scopeEpoch
      || s.commandId !== action.commandId) {
      return state;
    }

    return {
      ...state,
      submission: {
        kind: 'succeeded',
        commandId: action.commandId,
        receiptId: action.receiptId,
      },
    };
  }),

  on(RentalRequestsApiActions.submissionFailed, (state, action) => {
    const s = state.submission;
    if (s.kind !== 'pending'
      || action.scopeEpoch !== state.scopeEpoch
      || s.scopeEpoch !== action.scopeEpoch
      || s.commandId !== action.commandId) {
      return state;
    }

    return {
      ...state,
      submission: {
        kind: 'failed',
        commandId: action.commandId,
        reasonCode: action.reasonCode,
      },
    };
  }),

  on(SessionActions.contextChanged, (state, { scopeEpoch }) =>
    scopeEpoch > state.scopeEpoch
      ? resetForScope(scopeEpoch, true)
      : state
  ),

  on(SessionActions.signedOut, (state, { scopeEpoch }) =>
    scopeEpoch > state.scopeEpoch
      ? resetForScope(scopeEpoch, false)
      : state
  ),
);
```

Những guard có dụng ý:

1. **Nguồn Page chỉ thay draft khi được phép.** Ở `pending/succeeded`, việc người dùng phát `Rental Days Changed` không tự làm biến đổi payload đã gửi.
2. **`Submit Requested` chỉ đưa state sang `pending`** khi có scope đang hoạt động, draft hợp lệ và payload đúng snapshot hiện tại. Nó **không** ghi biên nhận.
3. **`Submission Succeeded` và `Submission Failed`** chỉ áp dụng nếu `commandId` **và** `scopeEpoch` khớp lượt pending đang xử lý.
4. **`Session Context Changed`/`Signed Out`** reset theo epoch tăng. Response mang epoch cũ không được commit khi người dùng chuyển A → B → A.
5. Action không còn hợp lệ trả lại **chính state cũ**, giúp tránh phát các thay đổi giả qua selector và làm tests dễ diễn giải.

**Lưu ý về logout:** `sessionActive` là cờ phản ánh **kết quả mà nguồn Session đã xác minh**. `Context Changed` trong ví dụ nghĩa là ngữ cảnh hoạt động mới đã được xác thực; `Signed Out` là phiên đã kết thúc. Bộ lọc trong reducer/selector/Effect chặn thao tác UI sau sign-out, nhưng **không** tự xác minh danh tính, thu hồi token hoặc thay thế route guard và quyền backend. Nếu ứng dụng đã có auth feature state, có thể đọc selector auth hiện hành thay vì nhân đôi trạng thái phiên; ví dụ giữ cờ để trình bày hợp đồng trong một reducer độc lập.

### Thứ tự phản hồi không quyết định state đúng nếu có correlation

Giả sử `cmd-101` đã gửi trong epoch 7, người dùng chuyển sang epoch 8 rồi `cmd-101` mới trả `Submission Succeeded`. Reducer từ chối vì epoch khác. Tương tự, nếu đang chờ `cmd-102` ở epoch 7 mà outcome của `cmd-101` đến, reducer cũng từ chối dù cùng thiết bị.

Tên action **`[Rental Requests API] Submission Succeeded`** cho biết kết quả thuộc nguồn API; payload `commandId`/`scopeEpoch` cho biết **lượt nào** được phép cập nhật. Không suy “succeeded” nghĩa là kết quả luôn có hiệu lực cho mọi state hiện tại.

## 11. Selectors và Signals đọc state, không phát action để tính giá trị

NgRx selector dẫn xuất state; bản thân nó không phải sự kiện:

```ts
// rental-request.selectors.ts
import {
  createFeatureSelector,
  createSelector,
} from '@ngrx/store';

export const selectRentalRequestState =
  createFeatureSelector<RentalRequestState>('rentalRequest');

export const selectSubmission = createSelector(
  selectRentalRequestState,
  state => state.submission,
);

export const selectCanSubmit = createSelector(
  selectRentalRequestState,
  state => state.sessionActive
    && state.submission.kind === 'idle'
    && validRentalDraft(state.draft),
);

export const selectReceiptId = createSelector(
  selectSubmission,
  state => state.kind === 'succeeded' ? state.receiptId : null,
);
```

Các selector này không cần action như `[Rental Selector] Set Can Submit`; `canSubmit` là **giá trị dẫn xuất**, không phải fact mới xảy ra. Component có thể dùng `store.select(selectCanSubmit) | async` hoặc `store.selectSignal(selectCanSubmit)` tùy thiết kế.

Nếu hành vi chỉ là thay tab, lọc danh sách nhỏ trong một component, hãy cân nhắc `signal` và `computed` cục bộ. Không phải mọi state UI đều cần `dispatch` để được xem là “reactive”. Khi một state thật sự được nhiều feature sử dụng, hoặc thay đổi có ý nghĩa nghiệp vụ cần được ghi lại, action/store có giá trị hơn.

## 12. Data-access service: kết quả API không đồng nghĩa một object action

Lớp truy cập HTTP chỉ trả dữ liệu hoặc lỗi. Effect mới chuyển kết quả ấy thành **action thuộc source API**.

```ts
// rental-requests-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map } from 'rxjs';

export interface RentalReceipt {
  readonly receiptId: string;
}

function parseRentalReceipt(payload: unknown): RentalReceipt {
  if (typeof payload !== 'object' || payload === null) {
    throw new Error('Biên nhận không đúng định dạng');
  }
  const data = payload as Record<string, unknown>;
  const receiptId = data['receiptId'];

  if (typeof receiptId !== 'string' || receiptId.trim() === '') {
    throw new Error('Thiếu receiptId');
  }
  return { receiptId };
}

@Injectable({ providedIn: 'root' })
export class RentalRequestsApiService {
  private readonly http = inject(HttpClient);

  submit(command: Readonly<{
    commandId: string;
    equipmentId: string;
    rentalDays: number;
  }>): Observable<RentalReceipt> {
    return this.http.post<unknown>('/api/rental-requests', {
      equipmentId: command.equipmentId,
      rentalDays: command.rentalDays,
    }, {
      headers: { 'X-Client-Command-Id': command.commandId },
    }).pipe(
      map(parseRentalReceipt),
    );
  }
}
```

Ở đây HTTP body chỉ chứa dữ liệu mà endpoint cần. Header `X-Client-Command-Id` là minh họa cho **correlation**; nó không tự làm POST idempotent nếu backend không hỗ trợ. `http.post<unknown>` + parser ở biên tránh giả định generic TypeScript đã xác minh JSON thật.

`RentalRequestsApiService` **không dispatch action và không `subscribe()` bên trong**. Nếu service tự dispatch `Submission Succeeded` khi vừa bắt đầu gọi HTTP, source API bị gắn fact sai. Nếu nhiều feature dùng chung adapter, Effect hoặc tầng điều phối cần giữ rõ action nào phát từ nguồn API và payload nào tương ứng với intent của feature đang chờ.

## 13. Effect: từ Page intent tới API outcome

Effect nghe action `[Rental Request Page] Submit Requested`, gọi service và phát một action kết quả có nguồn `[Rental Requests API]`.

```ts
// rental-request.effects.ts
import { Injectable, inject } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Store } from '@ngrx/store';
import {
  catchError,
  exhaustMap,
  filter,
  map,
  of,
  takeUntil,
  withLatestFrom,
} from 'rxjs';

function classifyFailure(error: unknown): SubmissionFailureCode {
  if (error instanceof HttpErrorResponse && error.status === 409) {
    return 'REJECTED';
  }
  return 'TECHNICAL';
}

@Injectable()
export class RentalRequestEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(RentalRequestsApiService);

  readonly submit$ = createEffect(() => this.actions$.pipe(
    ofType(RentalRequestPageActions.submitRequested),
    withLatestFrom(this.store.select(selectRentalRequestState)),
    filter(([action, state]) =>
      state.sessionActive
      && action.scopeEpoch === state.scopeEpoch
      && state.submission.kind === 'pending'
      && state.submission.commandId === action.commandId
    ),
    exhaustMap(([action]) =>
      this.api.submit(action).pipe(
        map(receipt => RentalRequestsApiActions.submissionSucceeded({
          commandId: action.commandId,
          scopeEpoch: action.scopeEpoch,
          receiptId: receipt.receiptId,
        })),
        catchError(error => of(
          RentalRequestsApiActions.submissionFailed({
            commandId: action.commandId,
            scopeEpoch: action.scopeEpoch,
            reasonCode: classifyFailure(error),
          })
        )),
        takeUntil(this.actions$.pipe(
          ofType(SessionActions.contextChanged, SessionActions.signedOut)
        )),
      )
    ),
  ));
}
```

Phân tích:

- `ofType` sử dụng **action creator** chứ không cần viết lại chuỗi `type` bằng tay, giảm lỗi gõ và hỗ trợ typed payload.
- `withLatestFrom(store.select(...))` kiểm tra reducer đã chấp nhận action vào state `pending`. Trong luồng NgRx thông thường, Effect thấy action sau khi reducer xử lý; điều kiện này ngăn một action bị reducer từ chối vẫn tạo HTTP.
- `exhaustMap` bỏ lượt submit mới trong khi một POST đang xử lý. Đây là **chính sách ví dụ** cho một form gửi một yêu cầu tại một thời điểm; không dùng nó nếu mọi lệnh đều bắt buộc được xử lý.
- `catchError` nằm **trong inner POST**, biến lỗi thành `Submission Failed` thay vì kết thúc nguồn Effect dài hạn.
- `takeUntil` nghe action của Session để unsubscribe HTTP khi ngữ cảnh đổi. Điều này bảo vệ tài nguyên phía client nhưng không bảo đảm backend chưa xử lý POST.

**Quan trọng:** Nếu một request HTTP được backend chấp nhận nhưng response bị mất, `Submission Failed` với mã `TECHNICAL` không được hiểu là “chắc chắn chưa tạo đơn”. UI cần cơ chế tra cứu trạng thái/idempotency trước khi gửi lại một ý định mới. Nếu team muốn ngữ nghĩa chính xác hơn, đặt tên hành động như `Submission Outcome Unknown` cho lỗi không thể xác định kết quả và thiết kế reducer khác.

### Vì sao reducer guard và Effect guard đều có ích?

Reducer guard ngăn state chuyển sang `pending` sai điều kiện hoặc nhận outcome cũ. Effect guard ngăn request được gửi nếu action intent không được reducer chấp nhận. Cả hai **không thay** kiểm tra quyền ở backend. Trong hệ thống lớn, có thể đưa rule vào selector/validation service thuần được tái sử dụng để tránh hai phiên bản logic khác nhau.

Chú ý thứ tự sự kiện khi logout: Session action reset reducer trước/sau lúc Effect nhận action theo lịch NgRx; `takeUntil` vẫn là ranh giới hủy inner, và outcome có `scopeEpoch` để reducer từ chối kết quả không còn thuộc session. Không suy rằng unsubscribe nghĩa là transaction backend đã bị rollback.

## 14. Component dispatch đúng sự kiện, không tự “báo thành công”

Với NgRx `selectSignal`, component Angular có thể đọc state qua Signal và chỉ dispatch action khi người dùng tạo ý định.

```ts
// rental-request-page.component.ts
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';

@Component({
  standalone: true,
  selector: 'app-rental-request-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="equipment">Thiết bị</label>
    <input #equipment id="equipment"
           [value]="state().draft.equipmentId"
           (input)="selectEquipment(equipment.value)" />

    <label for="days">Số ngày thuê</label>
    <input #days id="days" type="number"
           [value]="state().draft.rentalDays"
           (input)="setDays(days.value)" />

    <button type="button" [disabled]="!canSubmit()"
            (click)="submit()">Gửi yêu cầu</button>

    @if (state().submission.kind === 'pending') {
      <p role="status">Đang gửi yêu cầu...</p>
    }
    @if (receiptId(); as receipt) {
      <p role="status">Đã xác nhận biên nhận: {{ receipt }}</p>
    }
  `,
})
export class RentalRequestPageComponent {
  private readonly store = inject(Store);
  private localSequence = 0;

  readonly state = this.store.selectSignal(selectRentalRequestState);
  readonly canSubmit = this.store.selectSignal(selectCanSubmit);
  readonly receiptId = this.store.selectSignal(selectReceiptId);

  selectEquipment(equipmentId: string): void {
    this.store.dispatch(
      RentalRequestPageActions.equipmentSelected({ equipmentId })
    );
  }

  setDays(raw: string): void {
    this.store.dispatch(RentalRequestPageActions.rentalDaysChanged({
      rentalDays: raw === '' ? 0 : Number(raw),
    }));
  }

  submit(): void {
    if (!this.canSubmit()) return;
    const snapshot = this.state();
    this.store.dispatch(RentalRequestPageActions.submitRequested({
      commandId: 'demo-' + ++this.localSequence,
      scopeEpoch: snapshot.scopeEpoch,
      equipmentId: snapshot.draft.equipmentId,
      rentalDays: snapshot.draft.rentalDays,
    }));
  }
}
```

Trong mẫu này, `OnPush` kết hợp `selectSignal` để template đọc state đồng bộ; khi Store cập nhật, các consumer của Signal được đánh dấu cần kiểm tra theo Angular. Không cần phát `[Rental Request Page] Set Can Submit` mỗi lần số ngày thay đổi: selector dẫn xuất nó từ state hiện tại.

`localSequence` chỉ là mã demo đủ cho một lần chạy của component. Nếu có nhiều tab, nhiều instance trang hay yêu cầu retry an toàn, hãy dùng một **command ID generator** theo hợp đồng và idempotency key do backend hỗ trợ; đừng coi `demo-1` là định danh toàn hệ thống.

**Lưu ý về an toàn:** Khi logout, button disabled hay `scopeEpoch` không phải kiểm tra quyền. Một app thật cần selector auth/route guard phù hợp để chặn submit từ UI, các action của Session phải được phát sau khi auth xác minh thay đổi, và backend phải quyết định quyền thao tác. Component ở đây tập trung minh họa **tên và thời điểm action**.

## 15. Test tên action và payload: kiểm tra đúng contract

Tên action là **giao diện giao tiếp** giữa component, Store, Effect, DevTools và tests. Nếu tên gây hiểu sai hoặc payload không đầy đủ, hệ thống có thể chạy nhưng khó xác định lỗi khi theo dõi log.

```ts
// rental-request.actions.spec.ts
describe('Rental action names', () => {
  it('đặt nguồn Page cho ý định vừa phát', () => {
    const action = RentalRequestPageActions.submitRequested({
      commandId: 'cmd-101',
      equipmentId: 'E-14',
      rentalDays: 3,
      scopeEpoch: 7,
    });

    expect(action.type).toBe(
      '[Rental Request Page] Submit Requested'
    );
    expect(action.commandId).toBe('cmd-101');
    expect(action.equipmentId).toBe('E-14');
    expect(action.rentalDays).toBe(3);
  });

  it('đặt nguồn API cho fact đã có biên nhận', () => {
    const action = RentalRequestsApiActions.submissionSucceeded({
      commandId: 'cmd-101',
      scopeEpoch: 7,
      receiptId: 'R-101',
    });

    expect(action.type).toBe(
      '[Rental Requests API] Submission Succeeded'
    );
    expect(action.receiptId).toBe('R-101');
  });

  it('đặt nguồn Session cho sự kiện logout đã xác minh', () => {
    const action = SessionActions.signedOut({ scopeEpoch: 8 });
    expect(action.type).toBe('[Session] Signed Out');
  });
});
```

Những test này có thể chạy **không cần `TestBed` hay HTTP** vì action creator là hàm thuần tạo object. Chúng hữu ích khi cả hệ thống phụ thuộc một quy ước action type hoặc có tooling dựa vào type. Nhưng đừng chỉ test chuỗi `type` rồi bỏ các transition quan trọng: action tên đúng mà reducer xử lý sai vẫn gây lỗi.

### Tên action có phải là schema bền vững không?

Trong NgRx Store thông thường, một action sống trong runtime ứng dụng và không nhất thiết là thông điệp được lưu bền vững. Nhưng nếu một phần mềm đã dùng action types trong logging, replay, analytics, event bridge hoặc persisted state, **đổi tên có thể ảnh hưởng bên ngoài code**. Trước khi đổi từ `[Rental Request Page] Submit Requested` sang nguồn mới, cần kiểm tra những consumer ấy và chính sách phiên bản nếu có.

Trong nội bộ code, dùng action creator với `ofType` và `on` tốt hơn việc so chuỗi hardcode ở nhiều nơi. Nếu nhóm đổi tên một event qua `createActionGroup`, TypeScript và tests sẽ giúp phát hiện các chỗ cần cập nhật.

## 16. Unit test reducer: action đã xảy ra không có nghĩa state luôn phải đổi

Reducer cần phản ứng **theo quy tắc hiện hành**, không phải cứ thấy `Submission Succeeded` là ghi biên nhận vào bất kỳ state nào.

```ts
// rental-request.reducer.spec.ts
describe('rentalRequestReducer', () => {
  function readyState(): RentalRequestState {
    let state = rentalRequestReducer(
      undefined,
      SessionActions.contextChanged({ scopeEpoch: 7 }),
    );
    state = rentalRequestReducer(
      state,
      RentalRequestPageActions.equipmentSelected({
        equipmentId: 'E-14',
      }),
    );
    return rentalRequestReducer(
      state,
      RentalRequestPageActions.rentalDaysChanged({ rentalDays: 3 }),
    );
  }

  function requested(): ReturnType<
    typeof RentalRequestPageActions.submitRequested
  > {
    return RentalRequestPageActions.submitRequested({
      commandId: 'cmd-101',
      equipmentId: 'E-14',
      rentalDays: 3,
      scopeEpoch: 7,
    });
  }

  it('Page Submit Requested chỉ chuyển sang pending', () => {
    const state = rentalRequestReducer(readyState(), requested());
    expect(state.submission).toEqual({
      kind: 'pending',
      commandId: 'cmd-101',
      scopeEpoch: 7,
    });
    // Chưa có receiptId trước phản hồi API.
  });

  it('API Succeeded đúng ID mới tạo state đã thành công', () => {
    const pending = rentalRequestReducer(readyState(), requested());
    const succeeded = rentalRequestReducer(
      pending,
      RentalRequestsApiActions.submissionSucceeded({
        commandId: 'cmd-101',
        scopeEpoch: 7,
        receiptId: 'R-101',
      }),
    );
    expect(succeeded.submission).toEqual({
      kind: 'succeeded',
      commandId: 'cmd-101',
      receiptId: 'R-101',
    });
  });

  it('bỏ outcome API có command ID không khớp', () => {
    const pending = rentalRequestReducer(readyState(), requested());
    const afterOld = rentalRequestReducer(
      pending,
      RentalRequestsApiActions.submissionSucceeded({
        commandId: 'cmd-old',
        scopeEpoch: 7,
        receiptId: 'R-OLD',
      }),
    );
    expect(afterOld).toBe(pending);
  });

  it('đổi phiên reset state và chặn outcome của phiên trước', () => {
    const pending = rentalRequestReducer(readyState(), requested());
    const afterContext = rentalRequestReducer(
      pending,
      SessionActions.contextChanged({ scopeEpoch: 8 }),
    );
    expect(afterContext.scopeEpoch).toBe(8);
    expect(afterContext.submission.kind).toBe('idle');
    expect(afterContext.draft.equipmentId).toBe('');

    const late = rentalRequestReducer(
      afterContext,
      RentalRequestsApiActions.submissionSucceeded({
        commandId: 'cmd-101',
        scopeEpoch: 7,
        receiptId: 'R-OLD',
      }),
    );
    expect(late).toBe(afterContext);
  });

  it('Signed Out khóa thao tác, không tự chấp nhận submit mới', () => {
    const afterSignOut = rentalRequestReducer(
      readyState(),
      SessionActions.signedOut({ scopeEpoch: 8 }),
    );
    expect(afterSignOut.sessionActive).toBeFalse();
    expect(afterSignOut.draft.equipmentId).toBe('');

    const afterSelection = rentalRequestReducer(
      afterSignOut,
      RentalRequestPageActions.equipmentSelected({
        equipmentId: 'E-14',
      }),
    );
    expect(afterSelection).toBe(afterSignOut);

    const afterSubmit = rentalRequestReducer(
      afterSignOut,
      RentalRequestPageActions.submitRequested({
        commandId: 'cmd-late',
        equipmentId: 'E-14',
        rentalDays: 3,
        scopeEpoch: 8,
      }),
    );
    expect(afterSubmit).toBe(afterSignOut);
  });

  it('từ chối submit với số ngày không hợp lệ', () => {
    const ready = readyState();
    const invalid = rentalRequestReducer(
      ready,
      RentalRequestPageActions.submitRequested({
        commandId: 'cmd-102',
        equipmentId: 'E-14',
        rentalDays: 0,
        scopeEpoch: 7,
      }),
    );
    expect(invalid).toBe(ready);
  });
});
```

Các phép so `toBe(pending)` và `toBe(ready)` xác nhận reducer **giữ nguyên tham chiếu** khi event không được phép áp dụng. Điều đó phù hợp với update bất biến và giúp memoized selectors tránh tính lại không cần thiết. Nó không chứng minh HTTP đã bị hủy; cancellation thuộc Effect.

### Kiểm thử source và reducer theo hai mục tiêu

Test `action.type` ở mục 15 xác nhận **thông điệp có tên chính xác**. Test reducer ở đây xác nhận **thông điệp đó có hậu quả đúng trong state hiện tại**. Cần cả hai khi action naming là một chuẩn của dự án: tên đúng không thể chữa logic sai, còn logic chạy đúng với tên `SET_DATA` vẫn gây khó khăn khi trace.

## 17. Kiểm thử Effect: ý định trang trở thành kết quả từ API

Ta có thể test Effect bằng cách giả lập `Actions` và `Store` thay vì cần một trình duyệt hoặc một server thật. Ví dụ sau dùng utilities từ `@ngrx/effects/testing` và `@ngrx/store/testing` để kiểm tra **nguồn action kết quả**.

```ts
// rental-request.effects.spec.ts
import { Action } from '@ngrx/store';
import { TestBed } from '@angular/core/testing';
import { provideMockActions } from '@ngrx/effects/testing';
import { provideMockStore } from '@ngrx/store/testing';
import { Observable, Subject } from 'rxjs';

describe('RentalRequestEffects', () => {
  it('nhận Submit Requested rồi phát API Submission Succeeded', () => {
    const actions = new Subject<Action>();
    const httpResult = new Subject<RentalReceipt>();
    const pendingState: RentalRequestState = {
      scopeEpoch: 7,
      sessionActive: true,
      draft: { equipmentId: 'E-14', rentalDays: 3 },
      submission: {
        kind: 'pending',
        commandId: 'cmd-101',
        scopeEpoch: 7,
      },
    };
    const api = {
      submit: jasmine.createSpy('submit').and.returnValue(
        httpResult.asObservable()
      ),
    };

    TestBed.configureTestingModule({
      providers: [
        RentalRequestEffects,
        provideMockActions(() => actions.asObservable()),
        provideMockStore({
          selectors: [{
            selector: selectRentalRequestState,
            value: pendingState,
          }],
        }),
        { provide: RentalRequestsApiService, useValue: api },
      ],
    });

    const effects = TestBed.inject(RentalRequestEffects);
    const output: Action[] = [];
    const subscription = effects.submit$.subscribe(a => output.push(a));

    actions.next(RentalRequestPageActions.submitRequested({
      commandId: 'cmd-101',
      equipmentId: 'E-14',
      rentalDays: 3,
      scopeEpoch: 7,
    }));

    expect(api.submit).toHaveBeenCalledTimes(1);
    expect(output).toEqual([]); // Chưa có response API.

    httpResult.next({ receiptId: 'R-101' });
    httpResult.complete();

    expect(output).toEqual([
      RentalRequestsApiActions.submissionSucceeded({
        commandId: 'cmd-101',
        scopeEpoch: 7,
        receiptId: 'R-101',
      }),
    ]);
    expect(output[0].type).toBe(
      '[Rental Requests API] Submission Succeeded'
    );

    subscription.unsubscribe();
    actions.complete();
  });
});
```

**Bộ test không tự dispatch action API vào Store**: nó subscribe trực tiếp `effects.submit$` và kiểm tra output. Trong ứng dụng chạy NgRx thật, Effects runtime dispatch output đó vào Store; reducer nhận `Submission Succeeded` từ source API. Test này tập trung kiểm chứng **quy tắc đặt tên và nguồn của output**, không thay thế test reducer.

### Khi logout phải teardown inner cũ

Một test riêng có thể dùng `Observable` với hàm teardown để xác minh điều kiện `takeUntil`:

```ts
const actions = new Subject<Action>();
let teardownCount = 0;

const api = {
  submit: () => new Observable<RentalReceipt>(() => {
    return () => { teardownCount++; };
  }),
};

// Thiết lập RentalRequestEffects với actions, api và MockStore có
// pendingState đúng commandId/epoch như test trên.
// Sau khi subscribe effects.submit$:
actions.next(RentalRequestPageActions.submitRequested({
  commandId: 'cmd-101',
  equipmentId: 'E-14',
  rentalDays: 3,
  scopeEpoch: 7,
}));
actions.next(SessionActions.signedOut({ scopeEpoch: 8 }));
expect(teardownCount).toBe(1);
```

Đoạn thứ hai là **phần trọng tâm của một test khác**, dùng chung cách tạo TestBed ở trên; cần thực hiện setup/subscribe Effect trước khi phát action. Khi user đăng xuất, `takeUntil` unsubscribe inner. Nhưng một POST có thể đã tới server, vì vậy `teardownCount = 1` chỉ chứng minh client dừng subscription, **không chứng minh server rollback**.

Một điều kiện cần test thêm là Effect **không gọi API** khi `Submit Requested` không được reducer chấp nhận: cung cấp MockStore state `idle` hoặc `scopeEpoch` khác, rồi phát action; `withLatestFrom` + `filter` phải ngăn `api.submit`. Điều đó giúp tránh tình huống reducer không đổi state nhưng Effect vẫn tạo side effect.

## 18. Đọc action trace như một câu chuyện nghiệp vụ

Một trace dễ hiểu trong DevTools có thể trông như sau:

```text
[Session] Context Changed
  { scopeEpoch: 7 }

[Rental Request Page] Equipment Selected
  { equipmentId: "E-14" }

[Rental Request Page] Rental Days Changed
  { rentalDays: 3 }

[Rental Request Page] Submit Requested
  { commandId: "cmd-101", equipmentId: "E-14",
    rentalDays: 3, scopeEpoch: 7 }

[Rental Requests API] Submission Succeeded
  { commandId: "cmd-101", scopeEpoch: 7, receiptId: "R-101" }
```

Chỉ đọc log, một người không viết component đó vẫn có thể trả lời: **Trang nào phát ý định? Thiết bị và thời hạn nào? Backend đã xác nhận chưa? Kết quả thuộc lượt nào?**

Nếu log chỉ có:

```text
SET_DATA
SET_DAYS
SAVE
SET_LOADING
SET_RESULT
```

thì người đọc phải mở từng reducer để đoán. Tên action có chất lượng là **một hình thức documentation của luồng sự kiện**, đặc biệt hữu ích khi nhiều feature cùng nghe một action hoặc khi cần điều tra lỗi race condition.

### Cẩn thận khi dựa vào thứ tự log

Một số action được dispatch đồng bộ từ event handler; Effect có thể phát output bất đồng bộ. Không nên suy rằng hai action đứng cạnh nhau trong log chắc chắn cùng một command. Ví dụ nhiều lượt submit hoặc nhiều component có thể đan xen; **`commandId` và `scopeEpoch`** mới là khóa ghép outcome. Nếu một yêu cầu được backend chấp thuận nhưng phản hồi mất, trace chỉ có `Submission Failed/TECHNICAL` cũng không khẳng định yêu cầu không tồn tại trên server.

Vì action payload có thể xuất hiện trong DevTools, remote logging hoặc telemetry, **không log access token hoặc dữ liệu cá nhân không cần thiết**. Khi phân tích lỗi production, cần có chính sách redaction và giới hạn quyền truy cập log.

## 19. Thiết kế source cho feature lớn mà không tạo một “action tổng”

Một feature có thể có trang danh sách, trang chi tiết, hộp thoại hủy, đồng bộ dữ liệu nền và API. Không cần tạo một nguồn giả như `[Rental Feature]` cho **mọi** action, vì như thế mất thông tin về nơi sự kiện phát sinh.

### Source nên ổn định theo trách nhiệm

Ví dụ:

```text
[Rental Requests Page] Refresh Requested
[Rental Requests API] Requests Loaded
[Rental Requests API] Requests Load Failed

[Rental Request Page] Submit Requested
[Rental Requests API] Submission Succeeded
[Rental Requests API] Submission Failed

[Cancel Rental Dialog] Cancellation Confirmed
[Rental Requests API] Cancellation Succeeded
[Rental Requests API] Cancellation Failed

[Session] Context Changed
[Session] Signed Out
```

Cách phân nhóm cho thấy hai nguồn UI khác nhau có thể cùng tác động lên **cùng một domain entity**, còn một API adapter có thể trả về nhiều loại outcome. Một reducer cho danh sách thuê có thể xử lý `Requests Loaded` và `Cancellation Succeeded`; một Effect có thể nghe `Submit Requested`; điều đó không làm thay nguồn của các action.

Trong thực tế, cũng có thể dùng nguồn `[Rental Requests Effects]` khi chính **Effect** tạo ra một sự kiện nội bộ không trực tiếp phản ánh phản hồi từ API. Tuy nhiên, nếu action đại diện cho kết quả API, `[Rental Requests API]` thường giải thích nguồn dữ liệu tốt hơn. Hãy chọn source dựa trên **tác nhân thực sự biết sự kiện**, không chọn theo nơi thuận tiện nhất để lưu file TypeScript.

### Những tên dễ trùng

```ts
// Hai nguồn khác nhau có thể cùng sự kiện 'Refresh Requested'.
export const ListPageActions = createActionGroup({
  source: 'Rental Requests Page',
  events: { 'Refresh Requested': props<{ query: string }>() },
});

export const DashboardActions = createActionGroup({
  source: 'Rental Dashboard',
  events: { 'Refresh Requested': props<{ period: string }>() },
});
```

Hai `type` là `[Rental Requests Page] Refresh Requested` và `[Rental Dashboard] Refresh Requested`; payload khác nhau nhưng **không va chạm** vì source khác nhau. Ngược lại, hai `createActionGroup` khác file nhưng cùng source và event sẽ tạo cùng chuỗi `type`, khiến `ofType` và `on` không thể phân biệt chỉ từ type. Hãy duy trì danh mục action của feature và kiểm tra trùng type trong tests/linting nếu hệ thống lớn.

### Khi nào nên tạo action nguồn chung?

Nếu cả Page và Dialog đều muốn **gửi một command dùng chung**, có hai lựa chọn hợp lệ:

1. Giữ action UI theo từng nguồn rồi điều phối chúng về một handler chung. Lúc trace, biết người dùng bắt đầu ở đâu.
2. Tạo một action ở tầng command/domain nguồn chung như `[Rental Command] Cancellation Requested`, và quy ước adapter Page/Dialog sẽ dispatch nó sau khi xác nhận ý định. Lúc trace, không có nguồn UI riêng nhưng contract nghiệp vụ ổn định hơn.

Không có một đáp án bắt buộc cho mọi team. Điều bắt buộc là **không nói sai nguồn**, không lẫn “đã phát yêu cầu” với “đã hủy thành công”, và không tạo nhiều action đồng nghĩa chỉ vì một số component khác tên.

## 20. Lỗi thường gặp khi đặt tên action

| Dấu hiệu | Sai lầm | Cách cải thiện |
|---|---|---|
| Action log toàn `SET_*`, `UPDATE_*` | Tên mô tả cách reducer ghi state | Đặt theo điều nguồn vừa ghi nhận |
| `[Reducer] Set Loading` | Dùng nơi tiêu thụ làm source | Đặt `[Page] Submit Requested`, reducer suy ra pending |
| `[Effect] Call API` | Kể chi tiết triển khai thay vì sự kiện | Dùng tên intent nghiệp vụ `Submit Requested` |
| Click đã dispatch `Succeeded` | Trộn ý định với kết quả xác nhận | Tách Page Requested và API Succeeded |
| HTTP 409 đặt tên `Cancelled` | Nhầm server từ chối với hủy nghiệp vụ | `Submission Failed/Rejected` đúng contract |
| Timeout đặt tên `Definitely Not Created` | Suy diễn kết quả backend từ lỗi mạng | Thiết kế trạng thái outcome unknown hoặc reconciliation |
| Source là tên class UI quá nhỏ | Tên đổi khi refactor component | Chọn Page/Dialog/Form theo trách nhiệm ổn định |
| Source là tên feature quá rộng cho mọi action | Không biết ai phát thông điệp | Phân nhóm Page, API, Session, notification |
| Hai group tạo trùng `'[X] Y'` | Va chạm `type` dù payload khác | Duy trì action catalog, không trùng type |
| Action chứa nguyên `FormGroup` | Payload mutable, khó serialize | Chụp trường nghiệp vụ cần thiết |
| Action API success thiếu `commandId` | Không ghép được response khi request đan xen | Mang correlation ID từ intent đến outcome |
| API action thành công không mang epoch | Kết quả phiên cũ có thể ghi state mới | Gắn generation/scope tag và reducer guard |
| Reducer tự `http.post()` khi nhận action | Trộn transition và side effect | Đưa IO sang Effect hoặc handler |
| Một lỗi HTTP làm stream Effect hoàn tất | `catchError` sai phạm vi | Bắt lỗi trong inner HTTP |
| Logout reset state nhưng Effect còn chạy | Reset dữ liệu khác việc hủy subscription | Ngắt inner theo Session event |
| Nút disabled nhưng vẫn có thể dispatch từ code | Tưởng trạng thái UI là cơ chế quyền | Guard hợp lý ở client, kiểm tra quyền ở backend |
| Thêm action để cập nhật từng computed | Đưa phép tính thuần thành side effect | Selector/Signal `computed` dẫn xuất trực tiếp |
| Dùng một action `ALL_CHANGED` cho nhiều event | Mất phân loại nguồn và ngữ nghĩa | Discriminated action types rõ nguồn/fact |

### Checklist code review

Khi một action mới được đề xuất, thử đọc nguyên tên `[Source] Event` **mà không mở code**. Nếu không biết ai phát và điều gì thực sự đã xảy ra, hãy đặt lại tên. Sau đó kiểm tra: payload có đủ nhưng không thừa không; response có correlation ID không; reducer có guard state/scope không; Effect xử lý lỗi và teardown ra sao; DevTools có thể giúp người khác hiểu sequence không.

**Không cần biến mọi click thành Store action.** Action có ích khi việc xảy ra quan trọng đối với nghiệp vụ, nhiều consumer, cần xử lý async hoặc cần quan sát/debug ở cấp ứng dụng. Một accordion mở/đóng đơn giản, màu giao diện hoặc biến lọc tạm thời thường nên được giữ ở local state bằng Signal.

## 21. Bài tập thực hành: đổi tên và triển khai action cho yêu cầu thuê

Một dự án Angular có màn hình **Rental Request Page**. Người dùng chọn thiết bị **`E-14`**, nhập **`3` ngày thuê** rồi phát một ý định gửi yêu cầu với `commandId = 'cmd-101'` và `scopeEpoch = 7`. Backend có thể trả `receiptId = 'R-101'`, trả HTTP 409 hoặc mất kết nối. Ở một thao tác độc lập, hệ thống Session có thể chuyển sang epoch 8 và kết thúc phiên.

Các tên action cũ:

```text
SET_EQUIPMENT
SET_DAYS
SAVE
SET_LOADING
SAVE_SUCCESS
SET_ERROR
LOGOUT
```

### Phần A — Đổi tên theo nguồn và sự kiện

1. Đổi mỗi tên action cũ thành chuỗi **`[Source] Event`** phản ánh đúng nơi phát: trang, API hay Session. Nêu rõ khi nào `SAVE_SUCCESS` được phép phát.
2. Với click vào nút Gửi, chọn giữa `Submit Button Clicked` và `Submit Requested`. Cả hai diễn đạt điều gì; cách nào phù hợp hơn nếu handler có thể được dùng lại ngoài button?
3. Xác định các action nào chỉ mang payload của form, action nào cần `commandId` và `scopeEpoch`, action nào mới có `receiptId`.
4. Nếu người dùng nhấn “Đăng xuất”, phân biệt `[Account Menu] Sign Out Requested` với `[Session] Signed Out`. Vì sao không phát `Signed Out` ngay khi click nếu auth chưa kết thúc?

### Phần B — NgRx và reactive state

5. Dùng `createActionGroup` khai báo `RentalRequestPageActions`, `RentalRequestsApiActions` và `SessionActions` như bài; viết action creator calls với các dữ kiện trên.
6. Tạo state union `idle/pending/succeeded/failed`. Reducer chỉ được chuyển sang `succeeded` khi nhận action nguồn API với đúng `commandId`/`scopeEpoch`.
7. Viết Effect nghe `submitRequested`, gọi API, rồi phát một action `submissionSucceeded` hoặc `submissionFailed`. Giải thích vì sao `catchError` nằm trong inner request.
8. Một `Submit Requested` có input `rentalDays = 0` được dispatch do code gọi trực tiếp dù nút UI disabled. Reducer và Effect nên làm gì? Backend vẫn phải kiểm tra điều gì?
9. Khi đang gửi A, người dùng bấm Gửi thêm lần nữa. Với một form chỉ cho phép một yêu cầu đang xử lý, chọn `exhaustMap` hay `concatMap`? Nếu hai lệnh là hai giao dịch đều bắt buộc thực hiện, chính sách có đổi không?
10. Khi epoch 8 được công bố, action success có `commandId = 'cmd-101'` và epoch 7 đến muộn. Reducer phải trả gì? Effect cần làm gì với HTTP của epoch 7?

### Phần C — Kiểm thử và diễn giải log

11. Viết test `action.type` cho `Submit Requested`, `Submission Succeeded` và `Signed Out`; giải thích khác nhau giữa tên creator `submitRequested` và chuỗi `type`.
12. Viết test `idle → pending → succeeded` và test response sai `commandId` không đổi state.
13. Dùng `provideMockActions` và `provideMockStore` test Effect: khi API chưa phát, chưa có `Submission Succeeded`; sau khi API phát `R-101`, output đúng source và payload.
14. Viết test Effect không gọi API khi state hiện tại là `signed-out` hoặc command có epoch cũ.
15. Xét hai nguồn UI `Rental Requests Page` và `Rental Dashboard` đều cần refresh. Có nên dùng cùng chuỗi `type` cho payload khác nhau không? Thiết kế nguồn sao cho trace phân biệt được.
16. Một POST timeout sau khi backend đã tạo `R-101`. Action kết quả nên mô tả điều client **biết chắc**, không khẳng định điều chưa biết. Đề xuất cách tránh tạo đơn trùng nếu retry.

### Đáp án định hướng

| Điều xảy ra | Tên action định hướng |
|---|---|
| Người dùng chọn E-14 | `[Rental Request Page] Equipment Selected` |
| Người dùng đổi số ngày thành 3 | `[Rental Request Page] Rental Days Changed` |
| Trang phát ý định gửi | `[Rental Request Page] Submit Requested` |
| API xác nhận biên nhận R-101 | `[Rental Requests API] Submission Succeeded` |
| API từ chối hoặc client không xác nhận được | `[Rental Requests API] Submission Failed` với reason code, hoặc tách loại outcome rõ hơn |
| Session xác nhận ngữ cảnh mới | `[Session] Context Changed` |
| Session xác nhận đã kết thúc | `[Session] Signed Out` |

`Submit Requested` mang snapshot `E-14`, `3` ngày, `cmd-101`, epoch 7. Reducer chuyển **idle → pending**, chưa có biên nhận. Khi Effect nhận `R-101` hợp lệ, nó phát `Submission Succeeded` cùng `cmd-101`/epoch 7; reducer mới chuyển sang **succeeded**. Nếu chỉ có HTTP 409, có thể dùng mã `REJECTED`; nếu mất kết nối, client chưa biết nghiệp vụ đã được backend xử lý hay chưa và cần cơ chế tra cứu/idempotency theo hợp đồng.

Khi Session chuyển epoch 8, reducer reset và từ chối success epoch 7; Effect unsubscribe HTTP cũ để tránh lãng phí tài nguyên. Việc này **không phải hoàn tác giao dịch server**. Action từ hai UI source khác nhau nên có `type` phân biệt khi không thật sự là một nguồn chung. Nếu một action bị reducer từ chối nhưng Effect vẫn gọi API, hãy bổ sung guard/validation tại đầu pipeline Effect, không chỉ ở button disabled.

## 22. Ghi nhớ

**Tên NgRx action nên trả lời được “nguồn nào vừa ghi nhận sự kiện gì?”** Quy ước `[Source] Event` giúp DevTools, reducer và Effect trở thành một câu chuyện nghiệp vụ dễ hiểu: trang phát **Submit Requested**, API phát **Submission Succeeded/Failed**, Session phát **Context Changed/Signed Out**. Nguồn là nơi **phát hoặc biết sự kiện**, không phải reducer nào sẽ xử lý nó.

Đừng đặt tên `Succeeded` cho một click chưa được API xác nhận. Đừng dùng `SET_LOADING` để che mất ý định tạo ra trạng thái loading. Khai báo `createActionGroup` theo nguồn, mang payload đủ định danh nhưng không chứa object framework/secret; reducer thuần áp dụng transition có guard `commandId + scopeEpoch`, Effect điều phối HTTP và phát kết quả đúng nguồn, selector hoặc Signal `computed` dẫn xuất trạng thái để hiển thị.

Cuối cùng, **một action đúng tên chưa bảo đảm quy trình đúng**: cần kiểm thử cả `type`, payload, transition, cancellation, lỗi và kết quả đến muộn. Khi tên action, hợp đồng payload và chính sách xử lý nhất quán, việc mở rộng Angular reactive state với RxJS và NgRx sẽ bớt phụ thuộc vào đoán ý từ những tên kỹ thuật mơ hồ.
