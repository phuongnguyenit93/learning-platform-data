# Thiết kế payload tối thiểu nhưng đủ để tái dựng quyết định

Một người dùng mở trang đặt vé sự kiện **EVT-7**, chọn **3 vé** và thấy tổng ước tính **360.000 VND**. Sau đó họ đổi sang sự kiện **EVT-8**. Trong lúc màn hình EVT-8 đang tải, response tồn kho của EVT-7 bất ngờ đến muộn. Nếu action chỉ chứa `{quantity: 3}`, hoặc action kết quả API chỉ chứa `{available: 7}`, reducer có thể không xác định được **vé nào được chọn, dữ liệu thuộc request nào, và có nên chấp nhận response hay không**.

Một giải pháp dễ mắc ở chiều ngược lại là dispatch toàn bộ `FormGroup`, object `HttpResponse`, nội dung mọi sản phẩm, giá trị tính sẵn, timestamps và access token trong mỗi action “cho chắc”. Payload lớn nhưng vẫn có thể **thiếu thông tin quan trọng**, đồng thời tạo rủi ro bảo mật, dữ liệu mâu thuẫn và khó kiểm thử.

Mục tiêu của thiết kế tốt là **payload tối thiểu nhưng đủ để tái dựng quyết định**: reducer có thể tính trạng thái mới từ **state trước đó + action hiện tại**, với mọi dữ kiện cần thiết đã hiện diện, không phải đọc HTTP, đồng hồ, Router, random hay biến toàn cục ẩn. Nếu cần kiểm tra một quyết định nhiều tháng sau, ta còn phải xem xét **phiên bản quy tắc, dữ kiện từ server và tính toàn vẹn của nhật ký**, chứ không chỉ phát lại action trong DevTools.

Bài này thuộc chương **Action và reducer** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trong phạm vi module — tổ chức trạng thái và sự kiện của Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, hủy request cũ, quản lý subscription và kiểm thử chuyển đổi trạng thái — bài tập trung vào **thiết kế ranh giới dữ liệu của action**, khả năng dự đoán của reducer, tương quan request và cách kiểm thử.

> **Giả định:** dùng các API NgRx Store/Effects hiện đại như `createActionGroup`, `props`, `createReducer`, `on`, `createFeature` và Angular `Store.selectSignal`. Đề bài không cung cấp version `@ngrx/*`/`@angular/*` của dự án, nên kiểm tra sự tương thích trước khi áp dụng nguyên mã. Giá vé, mã sự kiện, giới hạn vé và response API trong bài là dữ kiện **minh họa**, không đại diện chính sách của một nhà cung cấp thật. Không đưa dữ liệu riêng tư vào action chỉ vì ví dụ cần lưu vết.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **intent/action từ UI**, **sự kiện kết quả có dữ kiện từ server**, **state đang giữ** và **derived data ở selector**.
2. Giải thích công thức `nextState = reducer(previousState, action)`; xác định những phụ thuộc ngầm làm reducer không tái lập được.
3. Chọn payload dựa vào **quyết định mà reducer phải đưa ra**, không theo kiểu “copy tất cả object hiện có”.
4. Nhận biết dữ liệu **đã có trong state**, dữ liệu **phải mang trong action**, và dữ liệu **có thể dẫn xuất**.
5. Phân biệt `eventId`/entity key, `viewId`/owner, `requestId`/correlation, `revision`/server version và `sessionGeneration`/auth boundary.
6. Viết `createActionGroup` với payload typed, tên action rõ nguồn và không nhúng instance service/DOM/FormControl/Observable.
7. Viết reducer bất biến, thuần, có guard stale response, guard thao tác từ view cũ và validation nghiệp vụ.
8. Tính tổng tiền, số chỗ còn lại và khả năng tiếp tục bằng selector, không lưu lại mọi phép tính vào action/reducer state.
9. Xây dựng Effect chuyển HTTP thành action kết quả chỉ chứa **dữ kiện tối thiểu được xác thực**, hủy request theo đúng owner.
10. Biết giới hạn của replay: **cùng initial state + cùng action theo thứ tự + cùng reducer/rule version** mới có thể tái dựng cùng state.
11. Phân biệt replay NgRx/DevTools với **event sourcing/audit pháp lý** và việc re-run HTTP side effect.
12. Viết test về payload contract, state transition, idempotence theo ngữ nghĩa, race A/B, đóng view, dữ liệu từ server, deterministic replay và đổi phiên.

## 2. “Tái dựng quyết định” thực sự có hai cấp độ

### 2.1. Cấp độ 1: tái tính state trong một phiên chạy

Reducer NgRx là hàm:

```text
state[n + 1] = reducer(state[n], action[n])
```

Nếu cho cùng `state[n]` và cùng `action[n]`, với **cùng implementation quy tắc**, reducer phải tạo ra kết quả tương đương. Ví dụ:

```text
State trước:
  eventId = EVT-7
  availableSeats = 7
  unitPriceVnd = 120000
  selectedCount = 1
  status = ready

Action:
  [Seat Page] Selection Changed
  { viewId: "V1", quantity: 3 }

Quyết định:
  V1 là view hiện hành?
  Status ready?
  3 là số nguyên trong [0, min(4, 7)]?
  -> Chấp nhận selectedCount = 3.

Selector:
  remaining = 7 - 3 = 4
  estimatedTotalVnd = 3 * 120000 = 360000
```

Để quyết định trên tái lập được, **không cần** đặt `remaining=4`, `estimatedTotalVnd=360000` hay cả object form vào action. Vì chúng đã có thể tính từ state mới và quy tắc hiện hành. Nhưng **phải có** `quantity=3`, vì đó là giá trị mới do người dùng chọn; reducer không thể đoán số lượng này từ state trước đó.

### 2.2. Cấp độ 2: giải thích quyết định lịch sử

Giả sử giới hạn vé tối đa từ **4** đổi thành **6** sau một bản release. Nếu tháng trước user chọn `quantity=5`, reducer cũ sẽ từ chối, còn reducer mới có thể chấp nhận dù phát lại **cùng action**.

Do đó, **tái dựng lịch sử chính xác** còn cần ít nhất:

- Snapshot hoặc diễn tiến state đầu vào đáng tin.
- Chuỗi action/event đầy đủ, **đúng thứ tự** và theo cùng phạm vi phiên.
- Phiên bản **reducer/quy tắc nghiệp vụ** dùng tại thời điểm ra quyết định.
- Dữ kiện bên ngoài có tác động: tồn kho, bảng giá, quyền, tỷ giá, kết quả API, thời gian nghiệp vụ.
- Cách làm tròn số, timezone và quy định xử lý xung đột nếu chúng ảnh hưởng kết quả.
- Nguồn và tính toàn vẹn của bằng chứng nếu dùng để đối soát/audit.

**NgRx action log không tự động là event-sourcing log hoặc sổ kiểm toán bền vững.** DevTools chủ yếu hỗ trợ chẩn đoán trong một runtime. Việc tái phát action cũng **không đồng nghĩa an toàn để gửi lại side effect HTTP**, nhất là thao tác thanh toán.

### 2.3. Minh họa ranh giới kiến trúc

```mermaid
flowchart TD
  USER["Người dùng chọn số vé"] --> ACT["Action: viewId + quantity"]
  ACT --> RED["Reducer: state trước + action"]
  STOCK["Availability Loaded: facts từ server"] --> RED
  RED --> STATE["Store: state mới"]
  STATE --> SEL["Selector: remaining, estimate, canContinue"]
  SEL --> UI["Template / selectSignal"]
  OPEN["Opened: eventId + viewId + requestId"] --> EFF["Effect"]
  EFF --> HTTP["GET availability"]
  HTTP --> STOCK
  VERSION["Rule version + initial state"] -.-> REPLAY["Replay lịch sử có điều kiện"]
  ACT -.-> REPLAY
  STOCK -.-> REPLAY
```

## 3. Quy trình chọn payload: hỏi reducer cần biết gì

Đừng bắt đầu bằng việc copy UI model vào action. Hãy trả lời tuần tự:

1. **Quyết định nào phải được thực hiện?** Đổi số vé, nhận kết quả tải, reset khi view đóng, lưu một đơn?
2. **Ai là nguồn của dữ kiện?** Người dùng chọn quantity; backend trả availability/price/revision; Router xác định eventId; owner tạo requestId.
3. **State hiện tại đã có gì?** Nếu có unit price từ action tải trước đó, không cần gửi lại giá trong mỗi action chọn số lượng.
4. **Có thể có hai nguồn cùng phát action?** Nếu có hai view hoặc request overlap, cần ID/scope để tránh action cũ tác động lên view mới.
5. **Cần phân biệt thời điểm/phiên bản không?** Chỉ mang timestamp, expected revision, correlation ID khi quyết định hoặc kiểm toán thực sự dùng.
6. **Có thể dẫn xuất gì?** `remaining`, `total`, `canContinue` thuộc selector/computed; không nhân bản vào payload.
7. **Dữ liệu nào không được phép đưa vào action?** Password, token, raw HTTP headers, DOM/FormControl, Observable, hoặc PII không cần thiết.
8. **Nếu log thiếu một action thì sao?** Reducer không thể “tái dựng” một diễn tiến không được ghi đầy đủ; không che lấp điều này bằng action payload to hơn.

### 3.1. Bảng câu hỏi với ví dụ chọn vé

| Trường | Payload ở bước nào? | Vì sao? |
| --- | --- | --- |
| `eventId` | `Opened` và API outcome | Xác định entity mà request/response thuộc về |
| `viewId` | `Opened`, `Closed`, `Selection Changed` và API outcome | Không để callback của view cũ tác động đến view hiện hành |
| `requestId` | `Opened` và API outcome | Chặn response muộn hoặc kết quả của request trước |
| `quantity` | `Selection Changed` | Dữ kiện mới người dùng chọn; không có trong state trước |
| `availableSeats` | `Availability Loaded` | Dữ kiện thực tế do server xác nhận |
| `unitPriceVnd` | `Availability Loaded` | Dữ kiện thực tế để tính estimate hiện hành |
| `revision` | `Availability Loaded` | Phiên bản tồn kho/quote cho đối soát; không tự tạo trong reducer |
| `remainingSeats` | **Không cần action** | Tính `availableSeats - selectedCount` |
| `estimatedTotalVnd` | **Không cần action** | Tính `selectedCount × unitPriceVnd` |
| `status='loading'` | **Không cần payload** | Reducer biết phải đặt loading khi nhận `Opened` |
| `errorCode` | `Availability Failed` | Outcome khác nhau nếu mạng lỗi, bị từ chối quyền, response sai schema |
| `HttpResponse` toàn bộ | Không | Thừa headers/body/metadata, chứa dữ liệu không cần và có nguy cơ riêng tư |
| `accessToken` | Không | Thông tin nhạy cảm, không cần cho reducer; auth xử lý ở tầng thích hợp |

### 3.2. “Tối thiểu” không có nghĩa càng ít field càng tốt

Action `{quantity: 3}` là nhỏ nhưng **không đủ** nếu người dùng có thể chuyển view trong lúc event cũ còn tồn tại. Action `{viewId:'V1',quantity:3}` lớn hơn một chút nhưng cho phép reducer nhận biết event tới từ owner hiện hành. Ngược lại, nếu feature bảo đảm tuyệt đối chỉ có một view sống và không có action muộn từ owner khác, `viewId` có thể là field thừa. **Độ tối thiểu phụ thuộc invariant và concurrency contract**; không tồn tại một payload tối ưu cho mọi ứng dụng.

### 3.3. Đầu vào khác kết quả quyết định

`Selection Changed` là ý định từ UI; nó **có thể bị reducer bỏ qua** vì không hợp lệ. Nếu một hệ thống thực sự cần lưu lịch sử “đã chấp nhận” và “đã từ chối”, cần event outcome khác ở boundary đáng tin với `accepted/rejected` và lý do/policy version, chứ không suy chỉ từ việc action intent được dispatch.

## 4. Những payload nhỏ sai và lớn sai

### 4.1. Quá ít: thiếu entity/owner

```ts
// PHẢN VÍ DỤ khi nhiều view hoặc event cũ có thể xuất hiện:
export const chooseSeats = createAction(
  '[Seat Page] Choose Seats',
  props<{ quantity: number }>()
);
```

Nếu view V1 vừa bị đóng và V2 đã mở, một callback V1 gửi `quantity=3` có thể vô tình đổi lựa chọn của V2. Cần ID nhận diện owner, hoặc một kiến trúc scope riêng cho mỗi instance.

### 4.2. Quá nhiều: copy cả view model

```ts
// PHẢN VÍ DỤ: derived fields thừa và có thể mâu thuẫn.
chooseSeats({
  eventId: 'EVT-7',
  viewId: 'V1',
  quantity: 3,
  availableSeats: 7,
  remainingSeats: 4,
  unitPriceVnd: 120_000,
  estimatedTotalVnd: 360_000,
  canContinue: true,
  loading: false
});
```

Nếu giá cập nhật, action có thể mang `quantity=3` nhưng `estimatedTotalVnd` cũ. Reducer phải chọn tin field nào, làm quy tắc phân tán. **Chỉ mang nguồn mới cần thiết**, để selector tính dữ liệu dẫn xuất.

### 4.3. Mơ hồ: `Set State` với object `Partial` tự do

```ts
// PHẢN VÍ DỤ: không rõ ai được sửa field nào.
export const patchFeature = createAction(
  '[Feature] Patch State',
  props<{ patch: Partial<SeatState> }>()
);
```

Một consumer có thể dispatch `patch:{status:'ready'}` dù chưa có tồn kho. Một consumer khác set `selectedCount:1000`. Tên action không biểu đạt **sự kiện nghiệp vụ**, làm invariants nằm ngoài reducer.

### 4.4. Phụ thuộc ẩn: đọc thời gian trong reducer

```ts
// PHẢN VÍ DỤ:
on(SeatPageActions.opened, (state, action) => ({
  ...state,
  openedAt: Date.now()
}));
```

Cùng action/state vào hai thời điểm khác nhau sinh output khác nhau. Nếu timestamp **thật sự tham gia quyết định** (ví dụ coupon hết hạn), tạo timestamp đáng tin ở boundary và đưa vào action, hoặc xử lý quyền/giờ ở backend rồi phát **outcome** có dữ kiện đã xác thực.

### 4.5. Trùng nghĩa: `delta` và `absoluteQuantity` cùng một action

```ts
// KHÓ ĐỊNH NGHĨA: tăng 1 hay đặt thành 3?
quantityChanged({
  delta: 1,
  absoluteQuantity: 3
});
```

Chọn một hợp đồng:

- **`quantitySet({quantity:3})`**: người dùng chọn số lượng cuối, phù hợp UI input; lặp lại cùng action trên cùng state thường không đổi thêm.
- **`quantityIncremented({delta:1})`**: command tăng thêm, thích hợp khi mỗi lần click là event phải xử lý; lặp lại action có thể tăng hai lần nếu không có deduplication.

Không trộn hai ý nghĩa rồi tự đoán. Nếu delta command phải được xử lý **exactly once** qua mạng, cần ID giao dịch/idempotency phía server, không chỉ reducer.

### 4.6. Sai dữ liệu: action giữ instance từ framework

```ts
// PHẢN VÍ DỤ: không nên dispatch đối tượng sống của Angular/HTTP.
dispatchAction({
  form: this.form,
  event: mouseEvent,
  subscription: this.socketSubscription,
  response: httpResponse,
  accessToken: token
});
```

Những object này mang behavior/reference, khó serializable, có thể rò dữ liệu và khiến replay phụ thuộc runtime. Trích **primitive, array/object immutable có kiểu** mà reducer cần. HTTP response phải được chuyển thành domain facts ở effect/API adapter.

## 5. Dữ kiện và invariant cho ví dụ xuyên suốt

Giả sử trang chọn vé chỉ quản lý **một sự kiện đang mở trong một feature Store**. Mỗi component instance có một `viewId`, mỗi lần tải mới có `requestId`. Khi mở sự kiện mới, selection cũ **bị reset**; đây là một quyết định UX minh họa, không phải Angular tự động làm vậy.

### 5.1. Luật của bài

- Số vé khả dụng `availableSeats` là **số nguyên không âm** do backend cung cấp.
- Giá `unitPriceVnd` là **số nguyên VND không âm** từ backend.
- Một lượt chọn tối đa **4 vé**. Nếu available nhỏ hơn 4, giới hạn bằng available.
- Người dùng có thể chọn từ **0** đến giới hạn. Chọn 0 là hợp lệ về state nhưng **không thể tiếp tục đặt vé**.
- Một action chọn số lượng chỉ được xử lý nếu `viewId` đúng, trạng thái `ready` và số lượng hợp lệ.
- Khi request đang loading, số vé và giá chưa được biết: không hiển thị tổng như thể đã có quote.
- Nếu GET thất bại, hiển thị lỗi phân loại và chấp nhận một lần mở/tải mới sau đó.
- Không coi giá UI là giá cuối đã chốt. Đặt vé thật phải kiểm tra tồn kho/giá/quyền và dùng transaction/idempotency trên server.

### 5.2. State tối thiểu cho các quyết định đó

```ts
// seat.model.ts
export type SeatStatus = 'idle' | 'loading' | 'ready' | 'error';

export type AvailabilityErrorCode =
  | 'network'
  | 'forbidden'
  | 'invalid_response';

export interface SeatState {
  readonly status: SeatStatus;
  readonly eventId: string | null;
  readonly viewId: string | null;
  readonly activeRequestId: string | null;
  readonly availableSeats: number | null;
  readonly unitPriceVnd: number | null;
  readonly inventoryRevision: string | null;
  readonly selectedCount: number;
  readonly errorCode: AvailabilityErrorCode | null;
}

export const MAX_TICKETS_PER_ORDER = 4;

export const initialSeatState: SeatState = {
  status: 'idle',
  eventId: null,
  viewId: null,
  activeRequestId: null,
  availableSeats: null,
  unitPriceVnd: null,
  inventoryRevision: null,
  selectedCount: 0,
  errorCode: null
};
```

### 5.3. Vì sao có ba ID khác nhau?

| ID | Câu hỏi | Thời gian sống |
| --- | --- | --- |
| `eventId` | Dữ liệu/quote thuộc sự kiện nào? | Theo entity nghiệp vụ |
| `viewId` | UI instance nào sở hữu lần mở này? | Từ tạo view đến destroy view |
| `requestId` | Response thuộc lần GET cụ thể nào? | Từ request tới outcome/cancel |
| `inventoryRevision` | Dữ kiện tồn kho từ server đang là phiên bản nào? | Theo phiên bản tài nguyên backend |

`requestId` và `viewId` **không thay thế** `inventoryRevision`. Một request mới có thể nhận cùng revision; hai request khác nhau có thể trả các revision khác nhau. `inventoryRevision` là dữ kiện backend phục vụ đối soát, còn requestId giúp reducer bỏ outcome cũ.

Nếu hệ thống chỉ có một view và một request chưa từng overlap, có thể giảm bớt ID; nhưng ở bài này ta **cố tình cho phép navigation và response bất đồng bộ**, nên các ID có vai trò rõ.

## 6. Khai báo action với `createActionGroup`

Tách action theo **nguồn phát**: trang UI gửi yêu cầu/selection/close; API adapter/effect báo dữ kiện thành công hoặc lỗi.

```ts
// seat.actions.ts
import {
  createActionGroup,
  props
} from '@ngrx/store';
import { AvailabilityErrorCode } from './seat.model';

export const SeatPageActions = createActionGroup({
  source: 'Seat Page',
  events: {
    'Opened': props<{
      eventId: string;
      viewId: string;
      requestId: string;
    }>(),
    'Selection Changed': props<{
      viewId: string;
      quantity: number;
    }>(),
    'Closed': props<{
      viewId: string;
    }>()
  }
});

export const SeatApiActions = createActionGroup({
  source: 'Seat API',
  events: {
    'Availability Loaded': props<{
      eventId: string;
      viewId: string;
      requestId: string;
      availableSeats: number;
      unitPriceVnd: number;
      revision: string;
    }>(),
    'Availability Failed': props<{
      eventId: string;
      viewId: string;
      requestId: string;
      errorCode: AvailabilityErrorCode;
    }>()
  }
});
```

### 6.1. Ví dụ các action được tạo

```ts
SeatPageActions.opened({
  eventId: 'EVT-7',
  viewId: 'V1',
  requestId: 'A'
});

SeatApiActions.availabilityLoaded({
  eventId: 'EVT-7',
  viewId: 'V1',
  requestId: 'A',
  availableSeats: 7,
  unitPriceVnd: 120_000,
  revision: 'R5'
});

SeatPageActions.selectionChanged({
  viewId: 'V1',
  quantity: 3
});

SeatPageActions.closed({ viewId: 'V1' });
```

Phần lớn action chỉ mang vài field. Khi `Availability Loaded` cần nhiều field hơn `Selection Changed`, đó là vì **response chứa dữ kiện mới của hệ thống bên ngoài**, không phải vì ta muốn copy cả UI.

### 6.2. Action contract phải đủ để xử lý ở reducer hiện tại

Reducer không được gọi `router.url` để biết `eventId` hay `inject(AuthService)` để suy request thuộc ai. Thông tin cần cho quyết định phải ở state/action; nếu thông tin đến từ auth cần được phản ánh bằng **session scope/action đáng tin** trước khi reducer xử lý.

### 6.3. Đặt tên event khác đặt tên setter

Tên `[Seat Page] Selection Changed` mô tả điều đã được yêu cầu từ UI, còn `[Seat API] Availability Loaded` mô tả outcome từ external source. Tránh các tên chung như `Set Seat State` hoặc `Patch Current Screen`; chúng không nói rõ có nên kiểm tra viewId, giới hạn số vé hay revision.

## 7. Reducer: kiểm tra đủ dữ kiện, không thực hiện IO

```ts
// seat.reducer.ts
import { createReducer, on } from '@ngrx/store';
import { SeatApiActions, SeatPageActions } from './seat.actions';
import {
  MAX_TICKETS_PER_ORDER,
  SeatState,
  initialSeatState
} from './seat.model';

export const seatReducer = createReducer(
  initialSeatState,

  on(
    SeatPageActions.opened,
    (_state, { eventId, viewId, requestId }): SeatState => ({
      ...initialSeatState,
      status: 'loading',
      eventId,
      viewId,
      activeRequestId: requestId
    })
  ),

  on(
    SeatApiActions.availabilityLoaded,
    (
      state,
      {
        eventId,
        viewId,
        requestId,
        availableSeats,
        unitPriceVnd,
        revision
      }
    ): SeatState => {
      if (
        state.status !== 'loading' ||
        state.eventId !== eventId ||
        state.viewId !== viewId ||
        state.activeRequestId !== requestId
      ) {
        return state; // Outcome không còn thuộc request hiện hành.
      }

      if (
        !Number.isSafeInteger(availableSeats) ||
        availableSeats < 0 ||
        !Number.isSafeInteger(unitPriceVnd) ||
        unitPriceVnd < 0 ||
        revision.length === 0
      ) {
        return {
          ...state,
          status: 'error',
          activeRequestId: null,
          errorCode: 'invalid_response'
        };
      }

      return {
        ...state,
        status: 'ready',
        activeRequestId: null,
        availableSeats,
        unitPriceVnd,
        inventoryRevision: revision,
        selectedCount: 0,
        errorCode: null
      };
    }
  ),

  on(
    SeatApiActions.availabilityFailed,
    (
      state,
      { eventId, viewId, requestId, errorCode }
    ): SeatState => {
      if (
        state.status !== 'loading' ||
        state.eventId !== eventId ||
        state.viewId !== viewId ||
        state.activeRequestId !== requestId
      ) {
        return state;
      }

      return {
        ...state,
        status: 'error',
        activeRequestId: null,
        errorCode
      };
    }
  ),

  on(
    SeatPageActions.selectionChanged,
    (state, { viewId, quantity }): SeatState => {
      if (
        state.status !== 'ready' ||
        state.viewId !== viewId ||
        state.availableSeats === null ||
        !Number.isSafeInteger(quantity) ||
        quantity < 0 ||
        quantity > Math.min(
          MAX_TICKETS_PER_ORDER,
          state.availableSeats
        )
      ) {
        return state; // Không nhận lựa chọn sai owner/quy tắc.
      }

      if (state.selectedCount === quantity) {
        return state; // Không tạo object mới nếu không đổi.
      }

      return {
        ...state,
        selectedCount: quantity
      };
    }
  ),

  on(
    SeatPageActions.closed,
    (state, { viewId }): SeatState =>
      state.viewId === viewId ? initialSeatState : state
  )
);
```

### 7.1. Mỗi nhánh dùng đúng nguồn của dữ kiện

- **Opened:** nhận eventId/viewId/requestId; tự đặt `loading` vì đó là logic của reducer. Không cần action mang `loading:true`.
- **Availability Loaded:** nhận các **facts từ server**, kiểm tra correlation trước khi áp dụng. Nó không tự query HTTP hay giá.
- **Availability Failed:** giữ nguyên id của event/view để UI hiển thị lỗi trong phạm vi đó; mã lỗi được tạo tại adapter.
- **Selection Changed:** chỉ nhận `viewId` và `quantity`. Mọi dữ kiện khác đọc từ **state đã được reducer xây dựng trước**.
- **Closed:** chỉ nhận `viewId`, tránh một callback destroy cũ đóng view mới.

Reducer không tạo requestId ngẫu nhiên, không gọi đồng hồ, không đọc Router hay mutate state trước đó. Mọi kết quả là phép tính đồng bộ từ input.

### 7.2. Vì sao kiểm tra `Number.isSafeInteger`?

Chỉ khai báo `quantity: number` **không bảo vệ runtime** trước payload cast sai hoặc code ở ranh giới JSON. Ngay cả trong TypeScript, `NaN`, `Infinity` và số thập phân đều có type `number`. Phép tính tiền với quantity sai có thể thành `NaN` hoặc số vượt giới hạn an toàn.

Trong ứng dụng thật cần validate **ở boundary nhận dữ liệu**, đặc biệt trước khi dispatch API action, và vẫn nên bảo vệ những invariant quan trọng tại reducer. Backend là nơi quyết định có thể giữ chỗ thực tế hay không.

### 7.3. Không tạo action “Selection Rejected” trong reducer

Reducer **chỉ trả state**; nó không dispatch action khác. Trong ví dụ, lựa chọn không hợp lệ được bỏ qua và UI có thể disabled/hiển thị validation dựa trên selector. Nếu nghiệp vụ bắt buộc hiển thị “vì sao chọn 5 bị từ chối”, có hai thiết kế rõ ràng:

1. State có field `selectionError` và reducer trả error khi nhận action sai; khi ấy payload vẫn chỉ cần quantity/viewId.
2. Một coordinator/validation layer phát **action outcome** `Selection Rejected` có reason code, để reducer lưu kết quả.

Không gọi `store.dispatch` trong reducer, không tự tạo event audit từ một side effect ẩn. Nếu cần phân tích từ chối trong quá khứ, phải lưu outcome này **ở nơi có trách nhiệm**.

## 8. Selector giữ giá trị dẫn xuất ngoài payload

State giữ `availableSeats`, `selectedCount` và `unitPriceVnd` — đủ để tính remaining, estimated total, khả năng tiếp tục:

```ts
// seat.selectors.ts
import { createFeature, createSelector } from '@ngrx/store';
import { seatReducer } from './seat.reducer';
import { MAX_TICKETS_PER_ORDER } from './seat.model';

export const seatFeature = createFeature({
  name: 'seatSelection',
  reducer: seatReducer
});

export const selectSeatVm = createSelector(
  seatFeature.selectSeatSelectionState,
  state => {
    const ready = state.status === 'ready';
    const remaining = ready && state.availableSeats !== null
      ? state.availableSeats - state.selectedCount
      : null;

    const estimatedTotalVnd = ready &&
      state.unitPriceVnd !== null
        ? state.selectedCount * state.unitPriceVnd
        : null;

    const maxSelectable = ready &&
      state.availableSeats !== null
        ? Math.min(MAX_TICKETS_PER_ORDER, state.availableSeats)
        : 0;

    return {
      status: state.status,
      eventId: state.eventId,
      quantity: state.selectedCount,
      remaining,
      maxSelectable,
      estimatedTotalVnd,
      inventoryRevision: state.inventoryRevision,
      errorCode: state.errorCode,
      canContinue:
        ready &&
        state.selectedCount > 0 &&
        state.selectedCount <= maxSelectable
    };
  }
);
```

### 8.1. Vì sao không lưu `remaining` và `total` vào state?

Nếu reducer nhận một action làm `selectedCount` từ 2 thành 3 mà quên cập nhật `remaining`, Store có thể chứa `selectedCount=3` nhưng `remaining` vẫn tương ứng 2. Một selector thuần giúp toàn bộ giá trị dẫn xuất được tính từ cùng state snapshot.

**Selector memoization không phải HTTP cache.** Nó tránh tính lại projector khi input selector không đổi theo quy tắc memoization, nhưng không lưu dữ liệu server với TTL, không quản lý auth scope và không xác định giá còn hợp lệ.

### 8.2. Tổng ước tính không phải receipt chính thức

Ví dụ `3 × 120.000 = 360.000 VND`. Nếu server cập nhật giá hoặc tồn kho sau action `Availability Loaded`, estimate của client có thể cũ. Khi đặt vé thật, gửi lựa chọn, ID nghiệp vụ, revision/expected version theo API contract; **backend phải tái xác nhận** giá, số chỗ và quyền, phát receipt mới.

## 9. Effect: đưa dữ kiện bên ngoài thành action có chứng cứ

Reducer không được tự gọi HTTP. Effect là nơi nhận `Opened`, gọi API, validate response runtime, biến kết quả thành `Availability Loaded` hoặc `Availability Failed`.

### 9.1. API adapter đọc dữ liệu mà chưa tin ngay

```ts
// seat.api.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
  HttpErrorResponse
} from '@angular/common/http';
import { Observable } from 'rxjs';
import { AvailabilityErrorCode } from './seat.model';

export interface AvailabilityDto {
  availableSeats: number;
  unitPriceVnd: number;
  revision: string;
}

@Injectable({ providedIn: 'root' })
export class SeatAvailabilityApi {
  private readonly http = inject(HttpClient);

  load(eventId: string): Observable<unknown> {
    return this.http.get<unknown>(
      '/api/events/' +
        encodeURIComponent(eventId) +
        '/availability'
    );
  }
}

export function validateAvailability(raw: unknown): AvailabilityDto {
  if (typeof raw !== 'object' || raw === null) {
    throw new Error('invalid_response');
  }

  const record = raw as Record<string, unknown>;
  const available = record['availableSeats'];
  const price = record['unitPriceVnd'];
  const revision = record['revision'];

  if (
    typeof available !== 'number' ||
    !Number.isSafeInteger(available) ||
    available < 0 ||
    typeof price !== 'number' ||
    !Number.isSafeInteger(price) ||
    price < 0 ||
    typeof revision !== 'string' ||
    revision.length === 0
  ) {
    throw new Error('invalid_response');
  }

  return {
    availableSeats: available,
    unitPriceVnd: price,
    revision
  };
}

export function classifyAvailabilityError(
  error: unknown
): AvailabilityErrorCode {
  if (
    error instanceof Error &&
    error.message === 'invalid_response'
  ) {
    return 'invalid_response';
  }

  if (
    error instanceof HttpErrorResponse &&
    error.status === 403
  ) {
    return 'forbidden';
  }

  return 'network';
}
```

`HttpClient.get<SomeType>()` chỉ khai báo kiểu mong đợi ở TypeScript, **không validate JSON runtime**. Vì action outcome sẽ quyết định state/giá hiển thị, đoạn trên kiểm tra tối thiểu schema và số nguyên trước khi dispatch.

Ví dụ cố tình dùng `errorCode` dạng enum, không đưa raw `HttpErrorResponse` (headers, URL, internal error body) vào Store. Nếu hệ thống cần error details phục vụ UI, có thể chuẩn hóa thêm field an toàn theo hợp đồng.

### 9.2. Effect xử lý latest-only và đóng đúng view

```ts
// seat.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType
} from '@ngrx/effects';
import {
  catchError,
  filter,
  map,
  of,
  switchMap,
  takeUntil
} from 'rxjs';
import { SeatApiActions, SeatPageActions } from './seat.actions';
import {
  SeatAvailabilityApi,
  classifyAvailabilityError,
  validateAvailability
} from './seat.api';

@Injectable()
export class SeatEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(SeatAvailabilityApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(SeatPageActions.opened),
      switchMap(({ eventId, viewId, requestId }) =>
        this.api.load(eventId).pipe(
          map(raw => {
            const facts = validateAvailability(raw);

            return SeatApiActions.availabilityLoaded({
              eventId,
              viewId,
              requestId,
              availableSeats: facts.availableSeats,
              unitPriceVnd: facts.unitPriceVnd,
              revision: facts.revision
            });
          }),
          catchError(error =>
            of(SeatApiActions.availabilityFailed({
              eventId,
              viewId,
              requestId,
              errorCode: classifyAvailabilityError(error)
            }))
          ),
          takeUntil(
            this.actions$.pipe(
              ofType(SeatPageActions.closed),
              filter(close => close.viewId === viewId)
            )
          )
        )
      )
    )
  );
}
```

Giải thích vòng đời:

1. `Opened(EVT-7,V1,A)` làm reducer chuyển sang loading A; Effect subscribe GET A.
2. `Opened(EVT-8,V2,B)` đến khi A còn chạy: `switchMap` unsubscribe A, chạy GET B.
3. `Closed(V1)` tới muộn **không hủy GET B**, vì `takeUntil` bên trong lọc đúng `viewId`.
4. `Closed(V2)` sẽ đóng GET B nếu vẫn đang chạy, ngay cả khi không mở view mới.
5. Nếu GET lỗi, `catchError` nằm **trong inner**, chuyển lỗi thành action và để outer Actions stream tiếp tục nhận lần mở mới.
6. Action loaded mang dữ liệu **đã validate**; reducer vẫn guard ID/scope để phòng outcome cũ từ nguồn khác.

**Caveat quan trọng:** `switchMap` ở đây dùng với GET **đọc tình trạng còn vé**, không phải POST đặt vé. Hủy subscription POST phía client **không có nghĩa backend đã rollback**; thao tác ghi cần policy riêng (`concatMap`/`mergeMap`/`exhaustMap`) cùng idempotency và xác nhận server.

### 9.3. Nguồn facts phải thật sự đáng tin

Không phát `Availability Loaded` bằng cách đọc DOM hoặc query param rồi gán nhãn “API”. Trong frontend, bất kỳ action nào cũng có thể bị dispatch bởi code khác; reducer guard giúp state nhất quán nhưng **không tạo ra bảo mật server**. Với quyết định thanh toán/giữ vé, backend phải xác thực session, permission, tồn kho và giá trước khi commit.

## 10. Nối Store với Angular Signals mà không thêm nguồn writable

### 10.1. Đăng ký providers

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import {
  provideStore,
  provideState
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { seatFeature } from './seat.selectors';
import { SeatEffects } from './seat.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideState(seatFeature),
    provideEffects(SeatEffects)
  ]
};
```

Đây là phương án đăng ký feature trong root application. Với state theo route/flow, có thể đăng ký `provideState`/`provideEffects` trong `Route.providers` đúng phiên bản NgRx, nhưng phải kiểm tra route injector retention và hủy/reset khi flow hoặc phiên đăng nhập kết thúc. **Route component destroy không luôn đồng nghĩa route injector đã destroy.**

### 10.2. Sinh ID ở boundary, không phải reducer

Để ví dụ có thể kiểm thử xác định, dùng bộ cấp ID trong app runtime:

```ts
// local-sequence-ids.ts — chỉ dùng minh họa trong một app runtime.
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class LocalSequenceIds {
  private counter = 0;

  next(prefix: string): string {
    this.counter += 1;
    return prefix + '-' + this.counter;
  }
}
```

ID này **không đảm bảo duy nhất giữa tab, thiết bị hoặc nhiều lần chạy app**. Nó đủ cho ví dụ correlation trong một runtime và dễ mock khi test. Với API tạo đơn/idempotency thật, dùng ID có hợp đồng tạo và xác minh đủ mạnh ở boundary; không lấy `Math.random()` trong reducer để tự “hoàn thiện payload”.

### 10.3. Component chỉ dispatch ý định và select state

```ts
// seat-page.component.ts
import {
  Component,
  OnDestroy,
  OnInit,
  inject,
  input
} from '@angular/core';
import { Store } from '@ngrx/store';
import { SeatPageActions } from './seat.actions';
import { selectSeatVm } from './seat.selectors';
import { LocalSequenceIds } from './local-sequence-ids';

@Component({
  selector: 'app-seat-page',
  standalone: true,
  template: `
    @if (vm(); as current) {
      <h2>Sự kiện: {{ current.eventId }}</h2>

      @if (current.status === 'loading') {
        <p>Đang kiểm tra số vé còn lại...</p>
      } @else if (current.status === 'error') {
        <p role="alert">Không lấy được thông tin vé.</p>
      } @else if (current.status === 'ready') {
        <p>Còn {{ current.remaining }} vé sau lựa chọn.</p>
        <p>Tối đa chọn {{ current.maxSelectable }} vé.</p>
        <p>Tổng ước tính:
          {{ current.estimatedTotalVnd }} VND
        </p>

        <button (click)="choose(1)">1 vé</button>
        <button (click)="choose(2)">2 vé</button>
        <button (click)="choose(3)">3 vé</button>
        <button (click)="choose(4)">4 vé</button>
        <button [disabled]="!current.canContinue">
          Tiếp tục
        </button>
      } @else {
        <p>Chưa chọn sự kiện.</p>
      }
    }
  `
})
export class SeatPageComponent implements OnInit, OnDestroy {
  private readonly store = inject(Store);
  private readonly ids = inject(LocalSequenceIds);

  readonly eventId = input.required<string>();
  readonly vm = this.store.selectSignal(selectSeatVm);

  private readonly viewId = this.ids.next('view');

  ngOnInit(): void {
    this.store.dispatch(SeatPageActions.opened({
      eventId: this.eventId(),
      viewId: this.viewId,
      requestId: this.ids.next('request')
    }));
  }

  choose(quantity: number): void {
    this.store.dispatch(SeatPageActions.selectionChanged({
      viewId: this.viewId,
      quantity
    }));
  }

  ngOnDestroy(): void {
    this.store.dispatch(SeatPageActions.closed({
      viewId: this.viewId
    }));
  }
}
```

**Giả định minh họa:** input `eventId` đã được parent/Router cấp trước `ngOnInit` và không đổi trong suốt đời component. Nếu Angular reuse **cùng component instance khi `eventId` input/route param đổi**, một lần `ngOnInit` là chưa đủ; cần coordinator theo dõi thay đổi ID và phát `Opened` với requestId mới, đồng thời đặt quy tắc reset rõ ràng. Không tạo một `effect` tự dispatch vòng lại chính selector.

`Store.selectSignal(selectSeatVm)` là **Signal đọc state trong Store**, không phải state writable thứ hai. Các giá trị `remaining`/`estimatedTotalVnd` không cần `signal.set()` từ component.

### 10.4. Component đóng rồi action cũ mới đến

Nếu view V1 bị destroy và view V2 đã mở, `Closed(V1)` tới muộn không reset state V2 do reducer so `viewId`; `takeUntil` của request V2 cũng chỉ nghe `Closed(V2)`. Đây là một ví dụ **một field viewId có giá trị hơn hàng chục field derived** vì nó cho phép ra quyết định đúng tại ranh giới lifecycle.

## 11. Timeline: payload có đủ để chặn race và tái dựng không?

Dữ kiện bài thực hành:

- Sự kiện EVT-7: response **availableSeats=7**, **unitPriceVnd=120.000**, `revision='R5'`.
- Sự kiện EVT-8: response **availableSeats=2**, **unitPriceVnd=150.000**, `revision='R2'`.
- Mỗi lần chọn tối đa **4 vé**; chọn 5 bị từ chối trong bất kỳ sự kiện nào của demo.
- V1 và V2 là hai owner khác nhau; A và B là hai request ID khác nhau.

### 11.1. Chuỗi action

| Mốc | Action | Quyết định reducer | Output derived |
| --- | --- | --- | --- |
| T0 | State initial | idle, không có view | Không có tổng |
| T1 | Opened(EVT-7,V1,A) | loading A | Không có tổng |
| T2 | Availability Loaded(EVT-7,V1,A,7,120000,R5) | ready EVT-7, selected=0 | max=4; remaining=7; estimate=0 |
| T3 | Selection Changed(V1,3) | Chấp nhận 3 | remaining=4; estimate=360.000 VND |
| T4 | Selection Changed(V1,5) | Bỏ qua vì quá 4 | Giữ remaining=4, estimate=360.000 |
| T5 | Opened(EVT-8,V2,B) | loading B; reset selection cũ | Không có tổng |
| T6 | Availability Loaded(EVT-7,V1,A,7,120000,R5) đến muộn | Bỏ vì ID/owner/event không khớp | Vẫn loading B |
| T7 | Closed(V1) đến muộn | Bỏ vì V1 không phải owner V2 | Vẫn loading B |
| T8 | Availability Loaded(EVT-8,V2,B,2,150000,R2) | ready EVT-8 | max=2; remaining=2; estimate=0 |
| T9 | Selection Changed(V2,2) | Chấp nhận 2 | remaining=0; estimate=300.000 VND |
| T10 | Closed(V2) | idle, xóa state view | Không có tổng |

### 11.2. Tại sao action T6 phải mang requestId và scope?

Nếu action chỉ mang `availableSeats=7`, reducer ở T6 không biết dữ liệu từ EVT-7 hay EVT-8. Nếu chỉ mang `eventId` nhưng hai GET của **cùng event** chạy nối tiếp, response cũ vẫn có thể được nhận nhầm. `requestId` cho phép so với `activeRequestId`, còn `viewId` tránh sự kiện của owner cũ can thiệp owner mới.

Từng field cần được giải thích bằng **race mà nó loại trừ**. Không thêm “metadata để dành” không có consumer hay invariant cụ thể.

### 11.3. Một sơ đồ quyết định đủ và thiếu

```mermaid
flowchart TD
  A["Action Selection Changed"] --> B{"viewId == state.viewId?"}
  B -->|Không| IGN["Trả state cũ"]
  B -->|Có| C{"status == ready?"}
  C -->|Không| IGN
  C -->|Có| D{"quantity nguyên, từ 0 đến min(4, available)?"}
  D -->|Không| IGN
  D -->|Có| E{"quantity == selectedCount?"}
  E -->|Có| IGN
  E -->|Không| F["Copy state, cập nhật selectedCount"]
  F --> SEL["Selector tính remaining/total"]
```

Mọi quyết định trong sơ đồ chỉ dùng **state và action**. Nếu một cạnh phải đọc `Date.now`, `window.location` hoặc HTTP response trực tiếp, payload/state chưa thể hiện đủ đầu vào hoặc trách nhiệm đang ở sai tầng.

## 12. Tính xác định: đồng hồ, random, quy tắc và nguồn ngoài

### 12.1. Không đưa dữ kiện ẩn vào reducer

```ts
// PHẢN VÍ DỤ:
const applyPromotion = (state: CartState, action: Action) => {
  const now = Date.now();
  const currentRate = window.localStorage.getItem('rate');
  return calculatePromo(state, action, now, currentRate);
};
```

Nếu `rate` hay thời điểm ảnh hưởng quyết định, hãy phát event/action từ boundary có dữ kiện đáng tin, ví dụ `PromotionPolicyLoaded({ruleVersion,validUntilIso,rateBps})`. Reducer nhận facts đó vào state rồi tính theo một quy tắc versioned, **không tự fetch policy**.

### 12.2. Timestamp cần mang đúng nghĩa

| Field | Nên ở đâu? | Vì sao? |
| --- | --- | --- |
| `requestId` | Action bắt đầu request và outcome | Tương quan response |
| `requestedAtMs` | Chỉ khi UX/logic cần | Không cần cho mọi action |
| `serverAcceptedAt` | Action outcome được server xác thực | Thời gian authoritative khi nghiệp vụ yêu cầu |
| `expiresAt` | Event/response có chính sách hết hạn | Có thể cần so với một `clockTick`/event hiện hành được đưa qua action |
| `Date.now()` gọi trong reducer | **Tránh** | Làm mất tính xác định |
| `Math.random()` gọi trong reducer | **Tránh** | Không tái dựng được output |
| `new Date()` trong selector | **Tránh nếu ảnh hưởng output** | Selector không còn thuần theo input |

Với quy tắc “giảm giá chỉ còn hiệu lực đến 17:00”, một timestamp từ **browser client** không phải bằng chứng thời gian server. Nếu cần audit/phân quyền giá, backend xác nhận hết hạn và phát outcome; UI có thể hiển thị đếm ngược dựa trên clock signal riêng nhưng không thay quyết định server.

### 12.3. Rule version thực sự phải tham gia xử lý

Chỉ thêm `policyVersion:'v1'` vào action mà reducer **bỏ qua** nó không làm replay chính xác qua bản release. Nếu lịch sử cần tái dựng quyết định v1, hệ thống phải có:

- Cách chọn đúng **version của rule engine** hoặc snapshot quyết định từ nguồn authoritative.
- Inputs theo đúng schema ở version ấy.
- Migration có version và kiểm chứng khi schema action đổi.
- Quy tắc làm tròn, timezone, dữ kiện server và xử lý conflict tương ứng.
- Kho lưu bền vững, có kiểm soát quyền và tính toàn vẹn nếu phục vụ audit.

NgRx Store **không mặc nhiên cung cấp hệ thống event sourcing**. Không xây tính năng “replay order history” bằng cách cứ dispatch lại mọi action cũ và chạy Effects, vì có thể gửi lại mutation thực tế.

## 13. Command, domain event và outcome: không đánh tráo nguồn sự thật

### 13.1. Intent khác fact đã xảy ra

```text
[Seat Page] Selection Changed {quantity:3}
  = UI muốn chọn 3 (local intent).

[Seat API] Availability Loaded {availableSeats:7,...}
  = adapter đã đọc dữ liệu hiện hành từ backend.

[Booking API] Reservation Confirmed {reservationId,...}
  = backend xác nhận giao dịch theo contract của nó.
```

Trong demo, chọn 3 vé **không tự đặt chỗ**; nó chỉ thay đổi bản nháp. Action `Selection Changed` không phải bằng chứng server giữ 3 ghế. Đặt giữ chỗ thực tế cần request và receipt backend với idempotency/concurrency control.

### 13.2. Dữ liệu server nào phải đưa vào outcome?

Khi reducer cần tái dựng state sau khi HTTP đã kết thúc, action phải mang **facts mà reducer phải dùng**, không phải khiến reducer tự gọi `api.getCurrentPrice()`. Ví dụ:

```ts
// Kết quả server đã validate:
SeatApiActions.availabilityLoaded({
  eventId: 'EVT-7',
  viewId: 'V1',
  requestId: 'A',
  availableSeats: 7,
  unitPriceVnd: 120_000,
  revision: 'R5'
});
```

Nếu chỉ mang `{requestId:'A', success:true}`, reducer **không biết số chỗ và giá mới**, nên sẽ phải đọc một biến/service ngoài. Payload đó là nhỏ nhưng **thiếu**.

### 13.3. Một response có cả fields không dùng thì sao?

Nếu API còn trả banner URL, media metadata, tên admin, headers, debug info hoặc permission matrix nhưng reducer hiện chỉ dùng availability/price/revision, hãy **chọn lọc** tại API adapter/Effect. Đừng serialise toàn response vào action để “sau này có thể cần”.

Khi feature thay đổi và có consumer mới thực sự cần dữ kiện khác, **tiến hóa schema action** theo version và test migration; không suy rằng payload chứa “mọi thứ” là bảo hiểm dài hạn.

### 13.4. Partial patch là không đủ để diễn tả một quyết định nghiệp vụ

```ts
// PHẢN VÍ DỤ: reducer không biết quan hệ các trường.
updateState({ patch: { selectedCount: 3 } });

// DIỄN ĐẠT RÕ:
SeatPageActions.selectionChanged({
  viewId: 'V1',
  quantity: 3
});
```

Action thứ hai nói rõ **điều gì xảy ra và từ owner nào**. Reducer có thể kiểm tra hết điều kiện trước khi thay đổi state, thay vì cho phép consumer sửa trực tiếp field nội bộ.

## 14. Idempotence, trùng action và trật tự action

### 14.1. Action “đặt bằng” và “cộng thêm” khác nhau

Với state `selectedCount=2`:

| Action | Lần thứ nhất | Gửi trùng lần thứ hai | Ý nghĩa |
| --- | --- | --- | --- |
| `Set Quantity {quantity:3}` | 3 | Vẫn 3 | Thường idempotent nếu context không đổi |
| `Add Quantity {delta:1}` | 3 | 4 | Cần dedup nếu chỉ có một logical command |
| `Increment Clicked` | 3 | 4 | Mỗi click là một event, không được giả định trùng |
| `Reservation Confirmed {reservationId}` | Cập nhật theo receipt | Cần guard ID để tránh áp dụng lại | Outcome từ server |

Đừng “đổi mọi event sang absolute value” chỉ để dễ test nếu nghiệp vụ có ý nghĩa **từng delta phải được áp dụng**. Với delta, action cần đủ dữ kiện phân biệt hai lần click thật với một lần retry/truyền trùng, ví dụ `commandId` và policy dedup phù hợp. Một reducer giữ set ID đã xử lý có thể dedup trong memory, nhưng không thay thế unique constraint/idempotency của backend.

### 14.2. Thứ tự quyết định state

```text
A: Set Quantity 2
B: Set Quantity 3
=> selectedCount cuối = 3.

B: Set Quantity 3
A: Set Quantity 2
=> selectedCount cuối = 2.
```

Action stream có thứ tự trong một Store runtime, nhưng giữa tab, thiết bị, worker, server hoặc mạng không có một tổng thứ tự toàn cầu mặc định. Nếu nguồn phân tán có thể tới sai thứ tự, phải có version/sequence/expectedRevision hoặc chính sách merge được thiết kế.

### 14.3. `requestId` không tự giải quyết race của write

Trong ví dụ GET availability, `requestId` giúp reducer bỏ response cũ. Với mutation POST đặt vé, nếu request A đã được server commit, client không thể “hủy thành công nghiệp vụ” chỉ vì response A bị ignore bởi requestId khác. Backend cần idempotency key, optimistic concurrency/transaction, receipt và phương án đối soát trạng thái unknown.

### 14.4. Hai action độc lập hay một action nguyên tử?

Nếu một lựa chọn phải đổi **vùng giao hàng, thành phố và delivery** như một quyết định duy nhất, phát ba action riêng có thể để lộ state trung gian không hợp lệ cho selector/effect. Có thể phát một action `ShippingRegionSelected({region})`, để reducer **từ state hiện tại** reset city/delivery theo policy, hoặc dùng một action `ShippingPreferencesApplied({region,city,delivery})` khi đó thực sự là một bộ inputs được user chấp nhận cùng lúc. Payload nên phản ánh **đơn vị quyết định**, không số control của form.

## 15. Cách kiểm thử tính đầy đủ payload và replay

### 15.1. Test reducer với dữ kiện cụ thể

```ts
// seat.reducer.spec.ts
import { SeatApiActions, SeatPageActions } from './seat.actions';
import { seatReducer } from './seat.reducer';
import { initialSeatState } from './seat.model';

const openedV1 = SeatPageActions.opened({
  eventId: 'EVT-7',
  viewId: 'V1',
  requestId: 'A'
});

const loadedV1 = SeatApiActions.availabilityLoaded({
  eventId: 'EVT-7',
  viewId: 'V1',
  requestId: 'A',
  availableSeats: 7,
  unitPriceVnd: 120_000,
  revision: 'R5'
});

describe('seatReducer', () => {
  it('Opened chỉ cần event/view/request ID', () => {
    const next = seatReducer(initialSeatState, openedV1);

    expect(next.status).toBe('loading');
    expect(next.eventId).toBe('EVT-7');
    expect(next.viewId).toBe('V1');
    expect(next.activeRequestId).toBe('A');
    expect(next.availableSeats).toBeNull();
  });

  it('API facts và selection tạo state đúng', () => {
    const loading = seatReducer(initialSeatState, openedV1);
    const ready = seatReducer(loading, loadedV1);

    expect(ready.status).toBe('ready');
    expect(ready.availableSeats).toBe(7);
    expect(ready.unitPriceVnd).toBe(120_000);
    expect(ready.inventoryRevision).toBe('R5');
    expect(ready.selectedCount).toBe(0);

    const selected = seatReducer(
      ready,
      SeatPageActions.selectionChanged({
        viewId: 'V1',
        quantity: 3
      })
    );

    expect(selected.selectedCount).toBe(3);
    expect(ready.selectedCount).toBe(0); // Bất biến.
  });

  it('Bỏ qua quantity không hợp lệ và action trùng', () => {
    const ready = seatReducer(
      seatReducer(initialSeatState, openedV1),
      loadedV1
    );
    const selected = seatReducer(
      ready,
      SeatPageActions.selectionChanged({
        viewId: 'V1', quantity: 3
      })
    );

    const tooMany = seatReducer(
      selected,
      SeatPageActions.selectionChanged({
        viewId: 'V1', quantity: 5
      })
    );
    const repeated = seatReducer(
      selected,
      SeatPageActions.selectionChanged({
        viewId: 'V1', quantity: 3
      })
    );

    expect(tooMany).toBe(selected);
    expect(repeated).toBe(selected);
    expect(seatReducer(
      selected,
      SeatPageActions.selectionChanged({
        viewId: 'V1', quantity: Number.NaN
      })
    )).toBe(selected);
  });

  it('Bỏ API response của request cũ', () => {
    const afterA = seatReducer(initialSeatState, openedV1);
    const afterB = seatReducer(
      afterA,
      SeatPageActions.opened({
        eventId: 'EVT-8',
        viewId: 'V2',
        requestId: 'B'
      })
    );

    const stale = seatReducer(afterB, loadedV1);

    expect(stale).toBe(afterB);
    expect(stale.eventId).toBe('EVT-8');
    expect(stale.status).toBe('loading');
  });

  it('Closed(V1) không hủy view V2', () => {
    const afterB = seatReducer(
      seatReducer(initialSeatState, openedV1),
      SeatPageActions.opened({
        eventId: 'EVT-8',
        viewId: 'V2',
        requestId: 'B'
      })
    );

    expect(seatReducer(
      afterB,
      SeatPageActions.closed({ viewId: 'V1' })
    )).toBe(afterB);

    expect(seatReducer(
      afterB,
      SeatPageActions.closed({ viewId: 'V2' })
    )).toEqual(initialSeatState);
  });
});
```

### 15.2. Test “same inputs → same output”

```ts
import { Action } from '@ngrx/store';
import { SeatState, initialSeatState } from './seat.model';

function replay(
  events: readonly Action[],
  start: SeatState = initialSeatState
): SeatState {
  let state = start;

  for (const action of events) {
    state = seatReducer(state, action);
  }

  return state;
}

it('replay cùng state/actions cho cùng kết quả', () => {
  const history: Action[] = [
    openedV1,
    loadedV1,
    SeatPageActions.selectionChanged({
      viewId: 'V1',
      quantity: 3
    })
  ];

  const first = replay(history);
  const second = replay(history);

  expect(first).toEqual(second);
  expect(first.status).toBe('ready');
  expect(first.selectedCount).toBe(3);
  expect(first.unitPriceVnd).toBe(120_000);
});
```

Test này **không chứng minh đã lưu đủ lịch sử trên disk** hoặc chạy lại dưới version reducer khác mà vẫn giống. Nó chỉ kiểm tra tính thuần/deterministic của đường reducer đã cung cấp. Một test mạnh hơn có thể thêm action của nguồn khác, trạng thái khởi tạo tùy chỉnh và đóng view/đổi phiên.

### 15.3. Kiểm tra không mutate object cũ

```ts
it('không sửa state trước', () => {
  const loading = seatReducer(initialSeatState, openedV1);

  const beforeSnapshot = { ...loading };
  const ready = seatReducer(loading, loadedV1);

  expect(loading).toEqual(beforeSnapshot);
  expect(ready).not.toBe(loading);
  expect(loading.status).toBe('loading');
});
```

Trong CI có thể bật NgRx runtime checks cho immutability/serializability theo cấu hình phiên bản, nhưng vẫn phải viết test quy tắc nghiệp vụ. Một reducer có thể thuần và vẫn **sai vì payload thiếu scope**.

## 16. Test selector: dữ liệu dẫn xuất không cần có trong action

```ts
// seat.selectors.spec.ts
import { selectSeatVm } from './seat.selectors';

it('remaining, estimate và canContinue chỉ từ state', () => {
  const state = seatReducer(
    seatReducer(
      seatReducer(initialSeatState, openedV1),
      loadedV1
    ),
    SeatPageActions.selectionChanged({
      viewId: 'V1',
      quantity: 3
    })
  );

  // Projector nhận một SeatState vì selector có một input.
  const vm = selectSeatVm.projector(state);

  expect(vm.status).toBe('ready');
  expect(vm.remaining).toBe(4);
  expect(vm.estimatedTotalVnd).toBe(360_000);
  expect(vm.maxSelectable).toBe(4);
  expect(vm.canContinue).toBeTrue();
});

it('loading không giả có quote', () => {
  const state = seatReducer(initialSeatState, openedV1);
  const vm = selectSeatVm.projector(state);

  expect(vm.remaining).toBeNull();
  expect(vm.estimatedTotalVnd).toBeNull();
  expect(vm.canContinue).toBeFalse();
});

it('sold out là ready nhưng không thể tiếp tục', () => {
  const loading = seatReducer(initialSeatState, openedV1);
  const ready = seatReducer(
    loading,
    SeatApiActions.availabilityLoaded({
      eventId: 'EVT-7',
      viewId: 'V1',
      requestId: 'A',
      availableSeats: 0,
      unitPriceVnd: 120_000,
      revision: 'R6'
    })
  );

  const vm = selectSeatVm.projector(ready);

  expect(ready.status).toBe('ready');
  expect(vm.maxSelectable).toBe(0);
  expect(vm.remaining).toBe(0);
  expect(vm.canContinue).toBeFalse();
});
```

`createSelector`/`selectSignal` xử lý phần đọc/derived; không đẩy `remaining` trở lại reducer action để có test dễ hơn. Một field derived có thể được kiểm chứng độc lập bằng projector.

## 17. Test Effect: response từ nguồn ngoài phải thuộc đúng request

Một fake API có thể điều khiển `next`/`error` và đo teardown. Không cần HTTP server thật để chứng minh `switchMap` + `takeUntil` giữ ranh giới.

### 17.1. Fake Observable ghi nhận subscription

```ts
import { Observable, Subject } from 'rxjs';
import { SeatAvailabilityApi } from './seat.api';

class FakeAvailabilityApi {
  readonly started: string[] = [];
  readonly stopped: string[] = [];

  private readonly sources = new Map<string, Subject<unknown>>();

  load(eventId: string): Observable<unknown> {
    return new Observable<unknown>(subscriber => {
      this.started.push(eventId);

      const inner = this.source(eventId).subscribe(subscriber);

      return () => {
        this.stopped.push(eventId);
        inner.unsubscribe();
      };
    });
  }

  emit(eventId: string, data: unknown): void {
    this.source(eventId).next(data);
  }

  fail(eventId: string): void {
    this.source(eventId).error(new Error('network-failed'));
  }

  private source(eventId: string): Subject<unknown> {
    let source = this.sources.get(eventId);

    if (!source) {
      source = new Subject<unknown>();
      this.sources.set(eventId, source);
    }

    return source;
  }
}
```

Fake này dành cho test **mỗi eventId một lần request**. Vì `Subject` sau `error/complete` không thể reuse như lượt mới, test retry nhiều request cho **cùng eventId** nên dùng queue Subject theo attempt ID thay vì map một Subject vĩnh viễn.

### 17.2. Test B thắng A, close cũ không hủy B

```ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Subject } from 'rxjs';
import { SeatEffects } from './seat.effects';
import { SeatApiActions, SeatPageActions } from './seat.actions';
import { SeatAvailabilityApi } from './seat.api';

it('Opened B hủy A; Closed V1 không hủy B', () => {
  const actions$ = new Subject<Action>();
  const api = new FakeAvailabilityApi();

  TestBed.configureTestingModule({
    providers: [
      SeatEffects,
      provideMockActions(() => actions$),
      { provide: SeatAvailabilityApi, useValue: api }
    ]
  });

  const effects = TestBed.inject(SeatEffects);
  const outcomes: Action[] = [];
  const sub = effects.load$.subscribe(a => outcomes.push(a));

  actions$.next(SeatPageActions.opened({
    eventId: 'EVT-7',
    viewId: 'V1',
    requestId: 'A'
  }));

  actions$.next(SeatPageActions.opened({
    eventId: 'EVT-8',
    viewId: 'V2',
    requestId: 'B'
  }));

  expect(api.started).toEqual(['EVT-7', 'EVT-8']);
  expect(api.stopped).toContain('EVT-7');

  actions$.next(SeatPageActions.closed({ viewId: 'V1' }));

  api.emit('EVT-7', {
    availableSeats: 7,
    unitPriceVnd: 120_000,
    revision: 'R5'
  });
  api.emit('EVT-8', {
    availableSeats: 2,
    unitPriceVnd: 150_000,
    revision: 'R2'
  });

  expect(outcomes).toEqual([
    SeatApiActions.availabilityLoaded({
      eventId: 'EVT-8',
      viewId: 'V2',
      requestId: 'B',
      availableSeats: 2,
      unitPriceVnd: 150_000,
      revision: 'R2'
    })
  ]);

  actions$.next(SeatPageActions.closed({ viewId: 'V2' }));
  expect(api.stopped).toContain('EVT-8');

  sub.unsubscribe();
});
```

### 17.3. Response sai schema thành failure có mã

```ts
it('Không đưa dữ kiện sai schema vào loaded action', () => {
  const actions$ = new Subject<Action>();
  const api = new FakeAvailabilityApi();

  TestBed.configureTestingModule({
    providers: [
      SeatEffects,
      provideMockActions(() => actions$),
      { provide: SeatAvailabilityApi, useValue: api }
    ]
  });

  const outcomes: Action[] = [];
  const sub = TestBed.inject(SeatEffects).load$
    .subscribe(action => outcomes.push(action));

  actions$.next(SeatPageActions.opened({
    eventId: 'EVT-7',
    viewId: 'V1',
    requestId: 'A'
  }));

  api.emit('EVT-7', {
    availableSeats: -2,
    unitPriceVnd: 'free',
    revision: ''
  });

  expect(outcomes).toEqual([
    SeatApiActions.availabilityFailed({
      eventId: 'EVT-7',
      viewId: 'V1',
      requestId: 'A',
      errorCode: 'invalid_response'
    })
  ]);

  sub.unsubscribe();
});
```

Bài test chứng minh **boundary Effect chuyển từ unknown JSON thành action có contract**. Reducer vẫn có guard phòng dữ kiện sai lọt qua code khác.

### 17.4. Test HTTP cancellation ở client

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

it('Opened B hủy GET A trong HttpClient', () => {
  const actions$ = new Subject<Action>();

  TestBed.configureTestingModule({
    providers: [
      SeatEffects,
      SeatAvailabilityApi,
      provideMockActions(() => actions$),
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const effects = TestBed.inject(SeatEffects);
  const httpMock = TestBed.inject(HttpTestingController);
  const output: Action[] = [];
  const sub = effects.load$.subscribe(action => output.push(action));

  actions$.next(SeatPageActions.opened({
    eventId: 'EVT-7',
    viewId: 'V1',
    requestId: 'A'
  }));

  const reqA = httpMock.expectOne(r =>
    r.method === 'GET' &&
    r.url === '/api/events/EVT-7/availability'
  );

  actions$.next(SeatPageActions.opened({
    eventId: 'EVT-8',
    viewId: 'V2',
    requestId: 'B'
  }));

  expect(reqA.cancelled).toBeTrue();

  const reqB = httpMock.expectOne(r =>
    r.method === 'GET' &&
    r.url === '/api/events/EVT-8/availability'
  );

  reqB.flush({
    availableSeats: 2,
    unitPriceVnd: 150_000,
    revision: 'R2'
  });

  expect(output).toEqual([
    SeatApiActions.availabilityLoaded({
      eventId: 'EVT-8',
      viewId: 'V2',
      requestId: 'B',
      availableSeats: 2,
      unitPriceVnd: 150_000,
      revision: 'R2'
    })
  ]);

  sub.unsubscribe();
  httpMock.verify({ ignoreCancelled: true });
});
```

`HttpTestingController.expectOne(predicate)` truyền **HttpRequest** vào predicate (`r.method`/`r.url`); object sau khi match là **TestRequest** (`reqA.cancelled`/`reqB.flush`). Test này xác nhận client subscription GET A đã bị hủy, không chứng minh backend đã dừng xử lý. Với POST giữ chỗ, kết luận hoàn tác giao dịch từ client cancellation sẽ là sai.

## 18. Tăng độ khó: session scope, rule version và dữ kiện audit

### 18.1. Hai người dùng trong một SPA runtime

Nếu Store đặt ở root, user A logout rồi B login có thể dùng lại **cùng Store instance**. Các action của A nằm trong history/debug, response A có thể tới muộn và cache A có thể còn sống.

Đối với dữ liệu cá nhân, action/state có thể cần `sessionGeneration` hoặc một opaque scope ID **không chứa secret**. Khi logout:

1. Dispatch reset state private ngay, không giữ giá/chi tiết riêng của A trong view B.
2. Hủy/đóng các HTTP và WebSocket của scope A, hoặc bảo đảm output cũ không được chấp nhận.
3. Invalidate cache key theo auth scope, tăng generation để ngăn in-flight cache write cũ.
4. Reducer chỉ nhận outcome khớp generation/requestId/scope hiện hành.
5. Backend tiếp tục phân quyền — state guard không thay thế bảo mật.

Nếu một action `Availability Loaded` có `eventId`/`requestId` nhưng không có session scope trong một feature dùng cho **nhiều account**, nó có thể vẫn thiếu dữ kiện để chặn cross-user race. Độ tối thiểu thay đổi theo security invariant.

### 18.2. Chính sách giá và khả năng tái dựng lịch sử

| Câu hỏi | Chỉ replay reducer đủ? | Cần gì thêm? |
| --- | --- | --- |
| Vì sao UI hiển thị 360.000 VND lúc chọn 3 vé? | Có, nếu đã có state/loaded action đúng và rule giống | Availability Loaded với đơn giá 120.000 |
| Vì sao 5 vé không được chấp nhận ở bản v1? | Chỉ nếu replay **rule v1** | Giới hạn 4, policy version, action và state |
| Giá server đã chốt cho booking là bao nhiêu? | **Không** chỉ từ estimate client | Receipt authoritative, version/quote ID |
| Có thực sự giữ 3 chỗ trong kho không? | **Không** | Giao dịch server/đối soát tồn kho |
| User A có quyền đặt EVT-7 không? | **Không** chỉ từ frontend action | Authz logs và decision của backend |
| Vì sao response cũ A bị bỏ? | Có thể từ state + ID tương quan | Chuỗi action đúng thứ tự và guard của reducer |

**Payload tối thiểu đủ cho reducer hiện tại** khác với **bằng chứng đủ cho audit nghiệp vụ lâu dài**. Khi yêu cầu audit mạnh hơn, không nhồi hết vào mọi NgRx action; thiết kế tầng ghi nhận sự kiện/receipt đáng tin riêng, có schema/version, quyền truy cập và retention policy.

### 18.3. Không replay HTTP bằng cách dispatch lại action intent

```text
Phát lại [Seat Page] Opened
    -> Effect có thể gọi GET lại và nhận tồn kho mới.
Phát lại [Booking Page] Submit Requested
    -> Effect có thể gửi POST mới với tác dụng thật.
```

Muốn replay thuần, chạy **reducer** trên recorded actions/outcomes trong một môi trường không chạy Effect, hoặc sử dụng snapshot/event-sourcing engine phù hợp. Khi làm forensic/history, không “làm lại đơn hàng” chỉ để xem reducer thay đổi ra sao.

## 19. Bài thực hành: thiết kế payload để trả lời bốn câu hỏi

Một trang Angular/NgRx cho phép chọn vé trên **một sự kiện đang mở**. Quy tắc:

- Tối đa **4 vé/lượt**, không vượt `availableSeats` backend trả.
- Giá chỉ là **ước tính** theo `selectedCount × unitPriceVnd` (VND nguyên).
- Mỗi view có `viewId`; mỗi request có `requestId`.
- Backend trả `availableSeats`, `unitPriceVnd`, `revision`; user chọn một số lượng nguyên.
- Nếu response không khớp `eventId`, `viewId` hoặc `requestId` active thì reducer phải bỏ qua.
- View V1 có thể close **sau khi** V2 đã open.
- Policy v1 giới hạn 4 vé; giả sử policy v2 sau này giới hạn 6 vé.

### 19.1. Dữ kiện action stream

| Mốc | Sự kiện |
| --- | --- |
| T0 | State ban đầu `idle` |
| T1 | `Opened({eventId:'EVT-7',viewId:'V1',requestId:'A'})` |
| T2 | `Availability Loaded(EVT-7,V1,A,availableSeats:7,unitPriceVnd:120000,revision:'R5')` |
| T3 | `Selection Changed({viewId:'V1',quantity:3})` |
| T4 | `Selection Changed({viewId:'V1',quantity:5})` |
| T5 | `Opened({eventId:'EVT-8',viewId:'V2',requestId:'B'})` |
| T6 | Outcome cũ `Availability Loaded(EVT-7,V1,A,7,120000,R5)` |
| T7 | `Closed({viewId:'V1'})` tới muộn |
| T8 | `Availability Loaded(EVT-8,V2,B,availableSeats:2,unitPriceVnd:150000,revision:'R2')` |
| T9 | `Selection Changed({viewId:'V2',quantity:2})` |
| T10 | `Closed({viewId:'V2'})` |

### 19.2. Câu hỏi

1. Giải thích vì sao action `Selection Changed` không cần mang `remaining`, `total` hoặc `unitPriceVnd`.
2. Trong ngữ cảnh có view cũ, vì sao chỉ `{quantity:3}` là không đủ? `viewId` giải quyết điều gì?
3. Phân biệt vai trò `eventId`, `viewId`, `requestId` và `revision`; nếu tất cả đều gọi là `id` thì sai thế nào?
4. Ở T3, số vé còn lại và tổng ước tính là bao nhiêu?
5. T4 có đổi state không? Nếu nâng rule v1 lên v2, điều gì có thể khác khi replay?
6. Ở T5–T7, state của V2 có bị response/close của V1 ghi đè không?
7. Ở T8–T9, `maxSelectable`, `remaining`, `estimatedTotalVnd` và `canContinue` là gì?
8. Chỉ rõ action nào là **UI intent**, action nào là **facts từ server** và action nào biểu diễn **view lifecycle**.
9. Viết typed `createActionGroup` và reducer bảo vệ view/request ID, immutable, không dùng `Date.now`/HTTP.
10. Viết selector tính tổng, số chỗ còn lại và flag tiếp tục mà không lưu chúng trong Store.
11. Viết test replay cùng initial state/actions và test response A muộn, closed V1 muộn.
12. Nếu backend trả dữ liệu sai schema hoặc giá âm, nên dispatch outcome gì?
13. Nếu yêu cầu chứng minh **giá chính thức** và **quyết định từ chối 5 vé của tháng trước**, chỉ action log hiện tại đã đủ chưa?
14. Nếu user A logout, B login trong cùng SPA runtime, có cần thêm scope/generation hoặc chính sách clear/invalidation nào?
15. Nếu action là lệnh **POST giữ vé thật** chứ không phải selection local, vì sao không được dùng `switchMap` và tin rằng request cũ đã bị rollback?

### 19.3. Tự đối chiếu

**T3:** sau `Availability Loaded(EVT-7)`, available=7, price=120.000. Chọn 3 hợp lệ vì `3 ≤ min(4,7)`. `remaining=7−3=4`, `estimatedTotalVnd=3×120.000=360.000 VND`.

**T4:** chọn 5 vượt giới hạn 4, reducer trả nguyên state; estimated vẫn **360.000 VND**. Nếu rule v2 cho 6 vé, cùng action `quantity=5` có thể được nhận khi availability vẫn 7. Vì vậy replay lịch sử qua **khác rule version** không được hứa giống nếu không lưu/chạy đúng policy cũ hoặc lưu outcome authoritative.

**T5–T7:** Opened EVT-8/V2/B thay state thành loading B. Outcome EVT-7/V1/A bị bỏ ở T6 vì cả request/owner/event không khớp; Closed(V1) ở T7 không đóng V2. View V2 vẫn loading, chưa có quote.

**T8:** EVT-8 available=2, unitPrice=150.000, selected=0. `maxSelectable=min(4,2)=2`, `remaining=2`, estimated=0, `canContinue=false`.

**T9:** chọn 2 hợp lệ. `remaining=2−2=0`, `estimatedTotalVnd=2×150.000=300.000 VND`, `canContinue=true`. Việc còn lại 0 sau lựa chọn **không đồng nghĩa đã đặt chỗ thành công**; backend chưa nhận reservation mutation.

**T10:** Closed(V2) đúng owner → state về idle. Các field facts về giá/tồn kho trước đó không còn thuộc view hiện hành.

**Payload:** `Selection Changed` cần `viewId` và `quantity`; `Availability Loaded` cần `eventId/viewId/requestId/availableSeats/unitPriceVnd/revision`; `Closed` cần `viewId`; `Opened` cần `eventId/viewId/requestId`. `remaining`, `maxSelectable`, `estimatedTotalVnd`, `canContinue` là selector derived.

**Dữ kiện bên ngoài:** với API body sai, adapter phải phát `Availability Failed({errorCode:'invalid_response',...})`, không đưa raw response vào Store. Với audit quyết định quá khứ, thêm policy version, nguồn facts authoritative và lịch sử bền vững có kiểm soát; không chỉ rely vào NgRx DevTools.

**Bộ test:** kiểm tra action payload fields, pure reducer, same-input replay, stale response, stale close, quá giới hạn, selector estimate, Effect cancel A, HTTP error và cleanup. Nếu auth scope đổi, Store/cache phải reset, request cũ bị cancel/guard, không để response A cập nhật UI của B.

## 20. Checklist review và tài liệu đối chiếu

### 20.1. Checklist cho mỗi action

- Tên action mô tả **nguồn và sự kiện** hay chỉ là một “setter” mơ hồ?
- Reducer cần quyết định gì, và mỗi field payload có được giải thích bằng một nhánh quyết định cụ thể?
- Dữ liệu đã có trong state có bị copy lại không cần thiết vào mỗi action?
- Những giá trị tính được từ state (remaining, total, flags) có được chuyển sang selector?
- Nếu có request đồng thời, action outcome có `entityId`/`requestId`/owner scope đủ để bỏ response cũ?
- Nếu state dùng chung giữa account/tenant, có auth generation và reset/cache invalidation?
- Timestamp/random/Router/API có bị đọc ẩn trong reducer thay vì truyền facts qua action?
- Payload có immutable/serializable theo yêu cầu, không chứa FormControl/DOM/Subscription/token?
- Dữ liệu HTTP có được validate, chuẩn hóa, loại bỏ trường nhạy cảm trước khi dispatch?
- Có phân biệt `quantitySet` với `deltaIncrement` và chính sách xử lý action trùng?
- Một action có biểu diễn **một đơn vị quyết định** hay làm lộ state trung gian không hợp lệ?
- Reducer có kiểm tra giá trị runtime sai như `NaN`/`Infinity`/âm/decimal?
- Có để HTTP write commit phụ thuộc reducer “tính tổng” trên client không? Backend vẫn phải kiểm tra?
- Replay có dùng cùng initial state, action order, rule version và authoritative facts?
- Có ai đang giả định **NgRx DevTools = audit log/event sourcing bền vững** không?
- Khi cần kiểm toán lịch sử, đã thiết kế policy version/schema migration/retention/đảm bảo tính toàn vẹn riêng?
- Test có bao phủ stale API outcome, đóng view muộn, logout và race giữa các owner?
- Có test selector độc lập thay vì nhồi derived values vào action cho tiện test?
- Đã kiểm tra NgRx/Angular version và phạm vi provider của Store/Effect đúng với vòng đời state?

### 20.2. Tài liệu chính thức

- [NgRx — Tổng quan Store, Actions, Reducers, Selectors](https://ngrx.io/guide/store).
- [NgRx — Actions](https://ngrx.io/guide/store/actions).
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers).
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors).
- [NgRx — Feature Creators](https://ngrx.io/guide/store/feature-creators).
- [NgRx — Effects](https://ngrx.io/guide/effects).
- [NgRx — Testing Effects](https://ngrx.io/guide/effects/testing).
- [NgRx — Reducer return type và mutation safeguards](https://ngrx.io/guide/eslint-plugin/rules/on-function-explicit-return-type).
- [Angular — Signals](https://angular.dev/guide/signals).
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests).
- [Angular — HTTP testing](https://angular.dev/guide/http/testing).

**Ghi nhớ:** payload action **không cần chứa mọi dữ liệu đang hiển thị**, nhưng phải chứa **những dữ kiện mới và thông tin nhận diện cần thiết** để reducer chọn đúng nhánh dựa trên state hiện tại. Trong một feature có request/owner overlap, `viewId`/`requestId` có thể quan trọng hơn cả chục field derived; dữ kiện server như `availableSeats`, `unitPriceVnd` và `revision` phải đi từ adapter đáng tin vào outcome. Reducer giữ thuần, selector tính projection, Effect xử lý IO và cancellation. Cuối cùng, **replay cùng state trong một version** khác với **chứng minh quyết định lịch sử**: việc thứ hai còn cần rule version, facts authoritative và log bền vững có kiểm soát.
