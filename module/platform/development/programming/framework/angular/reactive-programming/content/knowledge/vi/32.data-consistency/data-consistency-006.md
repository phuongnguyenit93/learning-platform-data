# Quản lý deduplication cho thao tác người dùng hoặc action lặp

Người học bấm **Ghi danh khóa học** hai lần vì trang phản hồi chậm. Thành phần Angular có thể phát hai sự kiện click, NgRx Store có thể nhận hai action `Submit Clicked`, và một Effect có thể gửi hai HTTP POST. Nếu mạng mất kết nối sau khi server đã ghi danh thành công, người học lại bấm **Thử lại**. Trường hợp này còn khó hơn double-click: **client không biết lệnh đầu đã được server thực thi hay chưa**.

Để giữ dữ liệu nhất quán, phải phân biệt ít nhất ba vấn đề:

- **Chặn thao tác lặp ở UI:** giảm hai click vô tình thành một lần gửi khi đang xử lý.
- **Điều phối stream và action:** quyết định xử lý, bỏ qua, xếp hàng hay thay thế các intent trong RxJS/NgRx.
- **Idempotency ở backend:** hai lần gửi **cùng một lệnh nghiệp vụ** không được tạo hai lần ghi danh, kể cả khi request đến từ tab khác, retry hay service instance khác.

Không một operator RxJS nào tự cung cấp đầy đủ ba bảo đảm trên. `debounceTime`, `distinctUntilChanged`, `exhaustMap` và `switchMap` có tác dụng **khác nhau**. Đặc biệt, unsubscribe khỏi một POST **không chứng minh** backend đã rollback giao dịch.

Bài **“Quản lý deduplication cho thao tác người dùng hoặc action lặp”** thuộc chương **Nhất quán dữ liệu** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module nghiên cứu cách tổ chức trạng thái và luồng sự kiện Angular với **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ và bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Bài tập trung vào thiết kế sự kiện có ý nghĩa, khóa định danh lệnh, trạng thái kết quả và cách chứng minh deduplication qua kiểm thử.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện **event lặp**, **action lặp**, **request trùng**, **retry cùng lệnh** và **intent mới có payload giống nhau**.
2. Xác định lúc nào `distinctUntilChanged`, `debounceTime`, `throttleTime`, `auditTime` hoặc `exhaustMap` phù hợp và lúc nào chúng làm mất thao tác hợp lệ.
3. Thiết kế `intentId`/`commandId` ổn định xuyên các lần retry của **cùng một command**, không tái sử dụng nó cho command khác.
4. Dùng NgRx Actions, Reducer, Effect và Angular `OnPush`/`Store.selectSignal` để ngăn double-submit ở **một owner** mà không đánh đồng UI click với API result.
5. Phân biệt `success`, `rejected` và **`outcomeUnknown`** khi mạng lỗi trong lệnh có side effect.
6. Hiểu vì sao hai Effect instances, nhiều tab và retry sau reload có thể bỏ qua guard phía client, và vì sao backend cần idempotency + unique constraint.
7. Xây dựng hợp đồng idempotency key theo identity, operation, payload fingerprint, thời hạn và chính sách xử lý đồng thời.
8. Kiểm thử request được phát bao nhiêu lần, action nào được reducer chấp nhận và hệ thống có tạo duplicate record hay không.
9. Bảo vệ luồng GET trước response stale theo `requestId` mà không nhầm tính năng này với deduplication của POST.
10. Thiết lập quy tắc logging, monitoring và test để phát hiện double registration hoặc các retry không chắc kết quả.

## 1. Phân loại “trùng” theo ngữ nghĩa, không chỉ so chuỗi JSON

Xét ba sự kiện:

~~~text
T1  User click Ghi danh khóa A
T2  User double-click Ghi danh khóa A (cùng mong muốn)
T3  User cố ý ghi danh khóa A cho một đợt học khác ở thời gian sau
~~~

T1 và T2 có thể là **cùng một user intent**. T3 có thể là một intent mới hợp lệ dù payload cùng chứa `courseId=A`. Nếu hệ thống “dedupe mãi mãi mọi action có courseId=A”, nó sẽ ngăn cả thao tác T3.

| Loại trùng | Ví dụ | Khóa nhận diện | Ranh giới |
| --- | --- | --- | --- |
| DOM event lặp | Double-click nút | Handler đang pending / cùng form owner | Một component |
| Giá trị input lặp liên tiếp | Route `A, A` hoặc query `angular, angular` | Equality của giá trị liên tiếp | Một Observable subscription |
| Action lặp cùng intent | Hai `Submit Clicked` cho một lần ghi danh | `intentId`, owner | Store/Effect |
| HTTP request cùng command | Retry POST sau timeout | `Idempotency-Key` + identity + operation | Server |
| Dữ liệu domain trùng | Hai enrollment cùng user và khóa cùng kỳ | Domain unique key | Database |
| Response cũ/stale | GET A1 trả sau GET A2 | `requestId`/revision | Điểm commit state |
| Intent hợp lệ mới có payload giống | Gửi khảo sát lần hai ở phiên khác | Intent ID mới | Không nên bị chặn nhầm |

### Dedupe và idempotency không đồng nghĩa

- **Deduplication:** nhận diện những bản sao của cùng một sự kiện/công việc rồi tránh xử lý dư theo một chính sách.
- **Idempotency:** lặp **cùng một phép toán được định danh** không tạo thêm hiệu ứng nghiệp vụ ngoài ý định. Ví dụ, retry một enrollment với cùng command ID trả cùng kết quả đã ghi nhận.
- **Debounce/throttle:** kiểm soát tần suất **phát event**, có thể bỏ thao tác; không tự bảo đảm side effect chỉ xảy ra một lần.
- **Concurrency control:** quyết định lúc nào nhiều công việc được chạy cùng lúc; cũng không tự bảo đảm kết quả ở database là duy nhất.

**“Exactly once” end-to-end không xuất hiện chỉ vì dùng `exhaustMap`.** Trong mạng phân tán, client có thể không nhận được response dù server đã commit. Một thiết kế an toàn dùng **at-least-once delivery + idempotent processing** hoặc một giao thức tương đương, cùng constraint tại nguồn sự thật.

## 2. Chọn đúng ranh giới deduplication

~~~mermaid
flowchart LR
    UI["DOM click / form submit"]
    ACT["UI action intentId"]
    FX["NgRx Effect + RxJS"]
    HTTP["HTTP POST + Idempotency-Key"]
    API["API handler"]
    IDEM["Atomic idempotency record"]
    DB["Enrollment unique constraint"]
    RESULT["API outcome"]
    STORE["Reducer + selectors"]
    UI --> ACT
    ACT --> FX
    FX --> HTTP
    HTTP --> API
    API --> IDEM
    IDEM --> DB
    API --> RESULT
    RESULT --> FX
    FX --> STORE
~~~

### Những gì từng tầng bảo vệ được

| Tầng | Có thể bảo đảm trong phạm vi của nó | Không thể tự bảo đảm |
| --- | --- | --- |
| Nút disable khi loading | Người dùng không bấm thêm từ nút đang disable | Action từ nơi khác, reload/tab khác |
| Guard trong click handler | Không dispatch thêm trong cùng component instance | Hai component instances khác |
| `exhaustMap` | Không subscribe inner mới khi inner cũ đang active **trong cùng Effect subscription** | Effect thứ hai, retry sau complete, backend commit |
| Reducer kiểm tra `intentId` | Kết quả sai attempt không đổi UI state | Server không tạo duplicate record |
| Idempotency key API | Retry cùng logical command có thể nhận lại cùng kết quả | Command khác key, logic backend sai |
| Unique constraint database | Không tồn tại hai row có cùng domain uniqueness | Tự chọn command nào có hiệu lực hoặc response nào mới |

Các lớp **bổ sung**, không thay thế nhau. UI guard cải thiện trải nghiệm; Effect quản lý concurrency; backend là nơi duy nhất có thể áp dụng invariant cho mọi client.

## 3. Bốn mục tiêu thường bị nhập nhằng

Hãy xác định mục tiêu trước khi chọn operator:

1. **Giảm HTTP GET thừa:** nếu route/query không đổi, có thể bỏ input lặp liên tiếp và chia sẻ in-flight GET.
2. **Không gửi hai POST vì double-click:** dùng disable/guard và một operator như `exhaustMap` trong owner phù hợp.
3. **Retry một POST không nhân đôi side effect:** cần stable idempotency key và backend có cơ chế thực thi/cached outcome.
4. **Không để response GET cũ ghi đè state:** dùng `switchMap` và/hoặc guard `requestId`, vấn đề này là **freshness/correlation**, không phải dedupe command.

Nếu lẫn mục tiêu 2 với 4 rồi đổi `exhaustMap` thành `switchMap` cho mọi POST, UI có thể chỉ thấy response mới nhất nhưng **server đã thực thi cả hai yêu cầu**.

## 4. RxJS distinctUntilChanged: bỏ các giá trị *liên tiếp* tương đương

~~~typescript
import {
  distinctUntilChanged, from
} from 'rxjs';

const values: string[] = [];
from(['A', 'A', 'B', 'A', 'A']).pipe(
  distinctUntilChanged()
).subscribe(value => values.push(value));

console.log(values); // ['A', 'B', 'A']
~~~

`distinctUntilChanged` so giá trị hiện tại với **giá trị đã phát trước đó** theo equality comparator. Nó **không giữ một tập mọi giá trị đã từng gặp**:

~~~text
Nguồn: A — A — B — A — A
Phát:  A —     B — A
~~~

Điều này hợp lý với `route.paramMap`: route vẫn A, lần emit lại A không có lý do gọi thêm GET. Nhưng nếu người dùng bấm **Tải lại A**, một lần input A nữa có chủ đích; đặt `distinctUntilChanged` lên **luồng retry chung** sẽ chặn thao tác hợp lệ.

### Object equality mặc định là theo reference

~~~typescript
import { Subject, distinctUntilChanged } from 'rxjs';

const source = new Subject<{ courseId: string }>();
const out: string[] = [];

source.pipe(
  distinctUntilChanged()
).subscribe(value => out.push(value.courseId));

source.next({ courseId: 'A' });
source.next({ courseId: 'A' });
console.log(out); // ['A', 'A'] vì hai object khác reference.
~~~

Muốn so nội dung, truyền comparator **cho những field thực sự định nghĩa equality**:

~~~typescript
source.pipe(
  distinctUntilChanged(
    (a, b) => a.courseId === b.courseId
  )
);
~~~

**Không dùng `JSON.stringify(a) === JSON.stringify(b)` một cách vô điều kiện**: thứ tự key, dữ liệu không serializable và chi phí stringification có thể làm equality sai hoặc đắt. Quan trọng hơn, hai action `Submit Clicked` có cùng `courseId` **không nhất thiết** thuộc cùng một intent; so payload không thay được `intentId`.

## 5. debounce, throttle, audit: giảm tần suất không phải idempotency

Các operator thời gian có mục tiêu khác nhau:

| Operator | Hành vi điển hình | Phù hợp | Rủi ro với submit |
| --- | --- | --- | --- |
| `debounceTime(300)` | Đợi 300 ms không có event rồi phát **giá trị cuối** | Tìm kiếm theo gõ phím | Có thể trì hoãn hoặc bỏ intent |
| `throttleTime(300)` | Phát trước, bỏ input trong cửa sổ mặc định | Chặn event tốc độ cao | Một lệnh gửi thật thứ hai bị bỏ nếu đến sớm |
| `auditTime(300)` | Cuối mỗi cửa sổ phát **giá trị gần nhất** | Thống kê/scroll | Có thể giữ lệnh khác, không phải duplicate |
| `distinctUntilChanged` | Loại giá trị **liên tiếp** theo equality | Route/query | Có thể chặn retry cùng ID |
| `exhaustMap` | Khi inner còn chạy, bỏ input mới | Submit đơn cho một form | Sau khi inner kết thúc vẫn nhận lại action trùng |

Ví dụ đúng cho tìm kiếm:

~~~typescript
import {
  debounceTime, distinctUntilChanged,
  map, switchMap
} from 'rxjs';

const results$ = searchControl.valueChanges.pipe(
  map(text => text.trim().toLocaleLowerCase('vi')),
  debounceTime(300),
  distinctUntilChanged(),
  switchMap(query => api.search(query))
);
~~~

Trong snippet, `searchControl` và `api.search` là hai phụ thuộc của component/service đã được định nghĩa trong ứng dụng; đây là ví dụ về pipeline, không phải chương trình độc lập. `debounceTime` và `distinctUntilChanged` giảm GET thừa khi nhập query.

**Nhưng có một chi tiết timing:** nếu `debounceTime` nằm **trước** `switchMap`, thay input ngay lúc GET cũ đang chạy **chưa hủy GET cũ** cho đến khi debounce emit giá trị mới. Nếu cần vô hiệu hóa request cũ ngay khi người dùng đổi input, dùng outer `switchMap` bọc `timer(300)` hoặc cơ chế cancellation rõ ràng:

~~~typescript
import { switchMap, timer } from 'rxjs';

const immediateCancel$ = query$.pipe(
  switchMap(query =>
    timer(300).pipe(
      switchMap(() => api.search(query))
    )
  )
);
~~~

Tối ưu GET theo query không phải hợp đồng để dedupe POST. Với POST, không thể chỉ chọn một cửa sổ 300 ms rồi bảo đảm sẽ không tạo hai record.

## 6. Quyết định concurrency trước khi thêm deduplication

| Toán tử | Khi A đang chạy, B đến | Hợp với |
| --- | --- | --- |
| `switchMap` | Unsubscribe A, bắt đầu B | GET mới nhất theo route/query |
| `exhaustMap` | B bị bỏ trong lúc A pending | Một submit đang xử lý |
| `concatMap` | B xếp hàng sau A | Các command cần đúng thứ tự |
| `mergeMap` | A và B cùng chạy | Công việc độc lập, có correlation |

**Cùng payload không đồng nghĩa cùng intent.** Với form gửi lệnh, `exhaustMap` có thể bỏ input B **dù B khác A**, vì nó không xét equality payload mà chỉ xét **inner có đang active**. Nếu ứng dụng có nhiều course enrollment khác nhau đồng thời, đặt một `exhaustMap` toàn cục trên mọi submit có thể làm mất một yêu cầu hợp lệ. Khi đó nên phân vùng stream **theo form/owner**, hoặc dùng `mergeMap` với khóa in-flight theo intent và backend idempotency.

## 7. Chọn một tình huống nghiệp vụ để thiết kế end-to-end

Ta dùng chức năng **Ghi danh khóa học**. Một người học ghi danh một khóa trong một kỳ học; nếu click hai lần hoặc retry cùng một yêu cầu, backend phải tránh tạo hai bản ghi.

### Hợp đồng giả định của ví dụ

~~~text
POST /api/enrollments
Header: Idempotency-Key: <commandId>
Body:
{
  "courseId": "course-101",
  "termId": "2027-S1"
}

Response 201/200 khi server đã ghi danh:
{
  "enrollmentId": "enr-9001",
  "courseId": "course-101",
  "termId": "2027-S1"
}
~~~

**Giả định quan trọng:** `201/200` với body hợp lệ là xác nhận thao tác ghi danh đã commit; `202 Accepted` cho một job đang chạy cần action `Accepted/Queued` riêng, không gọi ngay là `Succeeded`. Backend dùng thông tin **người dùng đã xác thực** từ session/token để xác định người ghi danh; không tin một `userId` tự do trong body.

Khóa domain trong ví dụ là:

~~~text
(tenantId, authenticatedUserId, courseId, termId)
~~~

Điều này có nghĩa cùng một người học không được có hai bản ghi ghi danh trong **cùng kỳ**. Nếu một sản phẩm cho phép nhiều enrollment trong cùng kỳ theo session/section, domain key phải bổ sung đúng `sectionId`; không được áp một constraint sai làm mất thao tác hợp lệ.

### Hai ID mang nghĩa khác nhau

- `commandId`: ID của **một lệnh Ghi danh** do client tạo; **giữ nguyên khi retry** cùng lệnh sau timeout/unknown outcome.
- `enrollmentId`: ID bản ghi domain được server xác nhận đã tạo; có thể không tồn tại trước response.

Một người học bấm lặp trong cùng intent phải dùng **cùng commandId** nếu request được gửi lại. Nếu người học thực sự tạo một command mới, cần commandId mới, ngay cả khi payload tình cờ giống; domain unique constraint sẽ quyết định liệu nghiệp vụ có cho thêm record hay trả “đã ghi danh”.

## 8. State machine: không đồng nhất network error với server rejection

Một POST có side effect nên phân biệt **kết quả không chắc chắn**:

~~~typescript
// enrollment.models.ts
export interface EnrollmentRequest {
  readonly courseId: string;
  readonly termId: string;
}

export interface EnrollmentConfirmed {
  readonly enrollmentId: string;
  readonly courseId: string;
  readonly termId: string;
}

export type SubmitStatus =
  | 'idle'
  | 'submitting'
  | 'success'
  | 'rejected'
  | 'outcomeUnknown';

export interface EnrollmentState {
  readonly activeCommandId: string | null;
  readonly activeRequest: EnrollmentRequest | null;
  readonly status: SubmitStatus;
  readonly confirmed: EnrollmentConfirmed | null;
  readonly message: string | null;
}

export const initialEnrollmentState: EnrollmentState = {
  activeCommandId: null,
  activeRequest: null,
  status: 'idle',
  confirmed: null,
  message: null
};
~~~

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Submitting: User Submit / commandId mới
    Submitting --> Success: API xác nhận commit
    Submitting --> Rejected: API xác nhận từ chối, không commit
    Submitting --> Unknown: Mất kết nối / outcome chưa biết
    Unknown --> Submitting: Retry cùng commandId sau đối soát
    Unknown --> Success: Backend tra cứu xác nhận đã commit
    Unknown --> Rejected: Backend xác nhận đã từ chối
    Rejected --> Idle: Sửa input / tạo intent mới
    Success --> [*]: Hoàn thành ghi danh
~~~

**Không gọi timeout POST là “server chưa tạo record”.** Trình duyệt có thể mất response sau khi transaction đã commit. Trạng thái `outcomeUnknown` là lời nhắc **đối soát với backend** (tra cứu bằng command key/domain status hoặc retry an toàn nếu API hỗ trợ idempotency) trước khi kết luận.

### Các trường hợp HTTP

| Quan sát của client | State dự kiến | Điều cần hỏi backend |
| --- | --- | --- |
| 201/200 + xác nhận commit đúng schema | `success` | Hợp đồng response đã khẳng định commit chưa? |
| 422 với lỗi validation có cam kết không commit | `rejected` | Response có thật sự là từ chối cuối cùng? |
| HTTP 409 conflict | Tùy mã lỗi domain | Trùng command key, phiên bản conflict hay đã ghi danh? |
| HTTP status 0/connection lost | `outcomeUnknown` | Request có đến server và commit không? |
| 408 timeout hoặc 5xx | Thường `outcomeUnknown` đối với mutation | Có thể server đã commit trước khi response lỗi? |
| 202 Accepted | `queued/accepted` (nếu dùng job) | Job khi nào hoàn tất và tra cứu bằng ID nào? |

Mỗi hệ thống cần hợp đồng API cụ thể. Chỉ gán `rejected` cho lỗi mà server **khẳng định yêu cầu chưa được áp dụng**. Với lỗi chưa rõ, tránh gửi **command ID mới** một cách mù quáng vì có thể tạo duplicate side effect.

## 9. Đặt tên action theo nguồn và giữ commandId xuyên retry

NgRx **không tự loại action giống nhau**. Nếu hai nơi dispatch `Submit Clicked`, Store xử lý cả hai action theo mặc định. Vì thế action cần diễn đạt rõ intent, outcome và correlation:

~~~typescript
// enrollment.actions.ts
import {
  createActionGroup, props
} from '@ngrx/store';
import {
  EnrollmentRequest, EnrollmentConfirmed
} from './enrollment.models';

export const EnrollmentPageActions = createActionGroup({
  source: 'Enrollment Page',
  events: {
    'Submit Clicked': props<{
      request: EnrollmentRequest;
      commandId: string;
    }>(),
    'Retry Unknown Clicked': props<{
      request: EnrollmentRequest;
      commandId: string;
    }>()
  }
});

export const EnrollmentApiActions = createActionGroup({
  source: 'Enrollment API',
  events: {
    'Submit Started': props<{
      request: EnrollmentRequest;
      commandId: string;
    }>(),
    'Submit Succeeded': props<{
      request: EnrollmentRequest;
      commandId: string;
      confirmed: EnrollmentConfirmed;
    }>(),
    'Submit Rejected': props<{
      request: EnrollmentRequest;
      commandId: string;
      message: string;
    }>(),
    'Submit Outcome Unknown': props<{
      request: EnrollmentRequest;
      commandId: string;
      message: string;
    }>()
  }
});
~~~

Ý nghĩa:

- `Submit Clicked` do UI phát, **chưa khẳng định** HTTP đã bắt đầu.
- `Submit Started` do Effect phát khi nhận lệnh để xử lý; vẫn chưa chứng minh server đã nhận lệnh.
- `Submit Succeeded` chỉ được phát khi API xác nhận kết quả ghi danh theo hợp đồng.
- `Submit Rejected` diễn đạt server đã từ chối một lệnh **không commit**.
- `Submit Outcome Unknown` diễn đạt client chưa đủ bằng chứng về commit; không phải synonym của “không thành công”.

### Bảng identity cho ba tình huống

| Tình huống | `commandId` nên thế nào? | Lý do |
| --- | --- | --- |
| Double-click khi lần đầu còn pending | Không tạo thêm command nếu UI chặn; nếu request vẫn lặp thì phải cùng logical ID | Một intent |
| Mất mạng, người dùng thử lại **đúng cùng yêu cầu** | **Giữ nguyên** commandId | Backend nhận ra retry |
| Người dùng đổi course/term hoặc tạo một giao dịch mới | **Tạo ID mới** | Đã là ý định nghiệp vụ khác |

Nếu người dùng đổi payload nhưng tái sử dụng cùng key, backend đúng thiết kế phải báo conflict (same key, different fingerprint), **không im lặng thực thi request mới**.

## 10. Sinh commandId có chất lượng phù hợp với API

Một ví dụ browser-side:

~~~typescript
// command-ids.service.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class CommandIds {
  create(): string {
    // Browser secure context; ở SSR hoặc test có thể cần adapter.
    return crypto.randomUUID();
  }
}
~~~

`crypto.randomUUID()` tạo UUID phù hợp cho việc phân biệt command trong môi trường browser hỗ trợ Web Crypto ở secure context. Nếu app chạy SSR, môi trường không có API này, hoặc cần tính ổn định xuyên quá trình reload, hãy **tiêm adapter tạo ID phù hợp nền tảng** và lưu commandId pending cùng payload theo chính sách an toàn. **Đừng** dùng bộ đếm `1,2,3` reset mỗi tab làm idempotency key có phạm vi toàn hệ thống.

Command ID **không phải authorization token**: backend vẫn phải xác thực người dùng, kiểm tra quyền ghi danh, quota và hạn đăng ký. Đừng công bố key của người khác làm cách truy xuất status mà không kiểm tra identity.

### Giữ ID và payload nhất quán khi mất kết nối

Với một lệnh chưa rõ outcome, client cần biết:

~~~typescript
interface PendingEnrollmentCommand {
  readonly commandId: string;
  readonly request: EnrollmentRequest;
  readonly createdAtUtc: string;
}
~~~

Có thể giữ dữ liệu này trong state của feature khi app còn sống; nếu product bắt buộc khôi phục sau reload, dùng một cơ chế persistence được kiểm soát **phạm vi user/tenant** và TTL. Khi đăng xuất/chuyển tenant, không được dùng command của account cũ. Chỉ lưu thông tin cần thiết, không lưu token hoặc nội dung nhạy cảm vô thời hạn.

## 11. HTTP adapter gửi Idempotency-Key và kiểm tra response

~~~typescript
// enrollments-api.service.ts
import {
  HttpClient, HttpErrorResponse,
  HttpHeaders
} from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { map, Observable } from 'rxjs';
import {
  EnrollmentRequest, EnrollmentConfirmed
} from './enrollment.models';

function decodeConfirmed(
  raw: unknown,
  request: EnrollmentRequest
): EnrollmentConfirmed {
  if (!raw || typeof raw !== 'object') {
    throw new Error('Enrollment response không phải object');
  }

  const value = raw as Record<string, unknown>;
  const enrollmentId = value['enrollmentId'];
  const courseId = value['courseId'];
  const termId = value['termId'];

  if (typeof enrollmentId !== 'string' ||
      enrollmentId.trim() === '' ||
      courseId !== request.courseId ||
      termId !== request.termId) {
    throw new Error('Enrollment response sai schema hoặc sai identity');
  }

  return {
    enrollmentId,
    courseId: request.courseId,
    termId: request.termId
  };
}

@Injectable({ providedIn: 'root' })
export class EnrollmentsApi {
  private readonly http = inject(HttpClient);

  submit(
    request: EnrollmentRequest,
    commandId: string
  ): Observable<EnrollmentConfirmed> {
    const headers = new HttpHeaders({
      'Idempotency-Key': commandId
    });

    return this.http.post<unknown>(
      '/api/enrollments',
      request,
      { headers }
    ).pipe(
      map(raw => decodeConfirmed(raw, request))
    );
  }
}

export function isDefinitiveRejection(error: unknown): boolean {
  // Chỉ minh họa hợp đồng giả định: status 422 có nghĩa
  // server từ chối do validation và KHÔNG ghi enrollment.
  return error instanceof HttpErrorResponse &&
    error.status === 422;
}
~~~

**Lưu ý:** header `Idempotency-Key` là một giao thức giả định của API ví dụ; nó **không tự có semantics idempotent** chỉ vì browser gửi header. Backend phải định nghĩa, lưu và thực thi khóa này an toàn. Response `HttpClient.post<unknown>` được decode runtime để tránh ghi dữ liệu sai identity.

### Vì sao decoder error được phân loại là unknown?

Giả sử server trả HTTP 201 và đã commit, nhưng JSON thiếu `enrollmentId`; decoder ném lỗi. Client không thể suy từ lỗi decode ra “server chưa ghi danh”. Nếu Effect nhận decoder error, nó phải xem đây là **kết quả chưa được xác minh** và dùng truy vấn trạng thái/idempotency để giải quyết, không tự ý tạo command ID mới.

## 12. Effect: exhaustMap bảo vệ một luồng submit đơn

Với một form ghi danh tại một thời điểm, `exhaustMap` bảo đảm action lặp khi HTTP còn pending không bắt đầu một HTTP mới **trong chính Effect instance**.

~~~typescript
// enrollment.effects.ts
import { inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Action } from '@ngrx/store';
import {
  catchError, concat, exhaustMap,
  map, Observable, of
} from 'rxjs';
import {
  EnrollmentPageActions, EnrollmentApiActions
} from './enrollment.actions';
import {
  EnrollmentsApi, isDefinitiveRejection
} from './enrollments-api.service';

export function enrollmentSubmitFlow(
  actions$: Observable<Action>,
  api: EnrollmentsApi
): Observable<Action> {
  return actions$.pipe(
    ofType(
      EnrollmentPageActions.submitClicked,
      EnrollmentPageActions.retryUnknownClicked
    ),
    exhaustMap(({ request, commandId }) =>
      concat(
        of(EnrollmentApiActions.submitStarted({
          request, commandId
        })),
        api.submit(request, commandId).pipe(
          map(confirmed =>
            EnrollmentApiActions.submitSucceeded({
              request, commandId, confirmed
            })
          ),
          catchError((error: unknown) => of(
            isDefinitiveRejection(error)
              ? EnrollmentApiActions.submitRejected({
                  request,
                  commandId,
                  message: 'Đăng ký không hợp lệ.'
                })
              : EnrollmentApiActions.submitOutcomeUnknown({
                  request,
                  commandId,
                  message:
                    'Chưa xác minh được kết quả ghi danh. ' +
                    'Hãy kiểm tra trạng thái trước khi gửi lệnh mới.'
                })
          ))
        )
      )
    )
  );
}

export const enrollmentSubmitEffect = createEffect(
  (
    actions$ = inject(Actions),
    api = inject(EnrollmentsApi)
  ) => enrollmentSubmitFlow(actions$, api),
  { functional: true }
);
~~~

**Luồng emission:** `concat(of(Started), api.submit(...))` phát `Started` trước khi subscribe vào HTTP cold Observable. Reducer có thể chuyển `status` sang `submitting` trước response. Khi lỗi xảy ra, `catchError` **nằm bên trong mỗi HTTP inner**, nên outer `actions$` vẫn nghe lệnh thử lại.

### Không chặn tất cả action có payload giống nhau

Mục đích `exhaustMap` ở đây là **không xử lý action mới khi đang có lệnh pending**, bất kể body giống hay khác. Điều này phù hợp **một form owner chỉ được chạy một command**; không phù hợp một Effect toàn cục phải xử lý nhiều form độc lập đồng thời. Khi scope thay đổi, phải thay mô hình điều phối, không dựa vào `exhaustMap` toàn cục để chống duplicate cho từng khóa.

### Mốc thời gian chính xác

~~~text
t0   UI Submit Clicked(command-1)
t1   Effect emit Submit Started(command-1)
t2   HTTP POST command-1 subscribed, pending...
t3   UI Submit Clicked(command-2) tới cùng Effect
     → exhaustMap bỏ action command-2, không gọi HTTP thứ hai
t4   HTTP command-1 trả 201
t5   Effect emit Submit Succeeded(command-1)
t6   Một Submit Clicked khác có thể được Effect nhận
     → vì inner cũ đã complete
~~~

Sau t6, **`exhaustMap` không giữ lịch sử** đã gửi `command-1`. UI guard, trạng thái domain và backend idempotency mới quyết định liệu POST tiếp theo có được thực thi hoặc trả kết quả cũ.

## 13. Reducer: chỉ nhận kết quả của command hiện hành

Reducer không gọi HTTP và không tạo command ID. Nó chuyển trạng thái theo **action result được Effect phát**:

~~~typescript
// enrollment.reducer.ts
import {
  createReducer, on
} from '@ngrx/store';
import { EnrollmentApiActions } from './enrollment.actions';
import {
  EnrollmentState, EnrollmentRequest,
  initialEnrollmentState
} from './enrollment.models';

function sameRequest(
  a: EnrollmentRequest | null,
  b: EnrollmentRequest
): boolean {
  return a !== null &&
    a.courseId === b.courseId &&
    a.termId === b.termId;
}

function isCurrent(
  state: EnrollmentState,
  commandId: string,
  request: EnrollmentRequest
): boolean {
  return state.status === 'submitting' &&
    state.activeCommandId === commandId &&
    sameRequest(state.activeRequest, request);
}

export const enrollmentReducer = createReducer(
  initialEnrollmentState,
  on(EnrollmentApiActions.submitStarted,
    (state, { commandId, request }): EnrollmentState => {
      // Một Effect/owner hợp lệ chỉ có một command active.
      // Từ chối Started cạnh tranh từ writer khác khi pending.
      if (state.status === 'submitting') return state;

      // Sau một success, hành vi ghi danh lại cùng course/term
      // phải có policy nghiệp vụ riêng, không reset thành loading.
      if (state.status === 'success' &&
          sameRequest(state.activeRequest, request)) {
        return state;
      }

      // Trong tình huống unknown, retry chính request cũ
      // PHẢI dùng lại commandId, không tạo command mới.
      if (state.status === 'outcomeUnknown' &&
          sameRequest(state.activeRequest, request) &&
          state.activeCommandId !== commandId) {
        return state;
      }

      return {
        ...state,
        activeCommandId: commandId,
        activeRequest: { ...request },
        status: 'submitting',
        confirmed: null,
        message: null
      };
    }
  ),
  on(EnrollmentApiActions.submitSucceeded,
    (state, { commandId, request, confirmed }): EnrollmentState => {
      if (!isCurrent(state, commandId, request) ||
          confirmed.courseId !== request.courseId ||
          confirmed.termId !== request.termId) {
        return state;
      }
      return {
        ...state,
        status: 'success',
        confirmed,
        message: null
      };
    }
  ),
  on(EnrollmentApiActions.submitRejected,
    (state, { commandId, request, message }): EnrollmentState =>
      isCurrent(state, commandId, request)
        ? {
            ...state,
            status: 'rejected',
            confirmed: null,
            message
          }
        : state
  ),
  on(EnrollmentApiActions.submitOutcomeUnknown,
    (state, { commandId, request, message }): EnrollmentState =>
      isCurrent(state, commandId, request)
        ? {
            ...state,
            status: 'outcomeUnknown',
            confirmed: null,
            message
          }
        : state
  )
);
~~~

`EnrollmentPageActions` được import để nhấn mạnh nguồn UI nhưng không có `on(Page.submitClicked)` trong reducer. Đây là một quyết định **có chủ đích**: nếu reducer chuyển sang pending theo **mọi click** trong khi `exhaustMap` bỏ click thứ hai, một active command ID mới có thể thay ID của request thực đang chạy và khiến success của request thứ nhất bị bỏ nhầm.

**Cảnh báo quan trọng:** reducer bỏ `Started` **không ngăn Effect gửi HTTP**. Nếu có một Effect khác độc lập hoặc một action lặp đến sau request đã complete, backend vẫn phải thực thi idempotency/domain unique constraint. Reducer guard bảo vệ **UI state**, không thay thế ranh giới ghi vào database.

### Khi nào reset state?

Ví dụ không tự reset trạng thái `success` khi có thêm click cùng course/term, vì đã có một enrollment được xác nhận. Một nút “Ghi danh khóa khác” hoặc thay course/term phải có một action **Reset/New Intent** với policy rõ; nếu đang ở `outcomeUnknown`, **không reset command ID cho cùng yêu cầu chưa được đối soát**.

## 14. Selectors: một state canonical, nhiều trạng thái hiển thị

~~~typescript
// enrollment.selectors.ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import { EnrollmentState } from './enrollment.models';

export const selectEnrollment =
  createFeatureSelector<EnrollmentState>('enrollment');

export const selectSubmitStatus = createSelector(
  selectEnrollment,
  state => state.status
);

export const selectSubmitting = createSelector(
  selectSubmitStatus,
  status => status === 'submitting'
);

export const selectCanStartNewIntent = createSelector(
  selectSubmitStatus,
  status => status === 'idle' || status === 'rejected'
);

export const selectCanRetryUnknown = createSelector(
  selectEnrollment,
  state => state.status === 'outcomeUnknown' &&
    state.activeCommandId !== null &&
    state.activeRequest !== null
);
~~~

Đừng lưu thêm writable `isSubmitting` cạnh `status`: hai giá trị có thể mâu thuẫn khi retry hay response lỗi. Selectors được memoize để Angular `Store.selectSignal`/`AsyncPipe` đọc derived state; selectors **không dispatch action**, không tạo commandId và không gọi HTTP.

## 15. Component OnPush: chặn double-click, giữ commandId khi chưa rõ kết quả

~~~typescript
// enrollment-form.component.ts
import {
  ChangeDetectionStrategy, Component, inject, input
} from '@angular/core';
import { Store } from '@ngrx/store';
import { CommandIds } from './command-ids.service';
import { EnrollmentPageActions } from './enrollment.actions';
import {
  selectEnrollment
} from './enrollment.selectors';

@Component({
  selector: 'app-enrollment-form',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>Khóa học: {{ courseId() }}</p>
    <p>Kỳ học: {{ termId() }}</p>

    <button
      type="button"
      [disabled]="
        state().status === 'submitting' ||
        state().status === 'success' ||
        state().status === 'outcomeUnknown'
      "
      (click)="submit()"
    >
      {{ state().status === 'submitting'
          ? 'Đang ghi danh...'
          : 'Ghi danh' }}
    </button>

    @if (state().status === 'success') {
      <p role="status">
        Đã ghi danh: {{ state().confirmed?.enrollmentId }}
      </p>
    }

    @if (state().status === 'rejected') {
      <p role="alert">{{ state().message }}</p>
    }

    @if (state().status === 'outcomeUnknown') {
      <p role="alert">{{ state().message }}</p>
      <p>Hãy kiểm tra trạng thái ghi danh trước khi tạo lệnh mới.</p>
      <button type="button" (click)="retryUnknown()">
        Thử lại cùng mã lệnh
      </button>
    }
  `
})
export class EnrollmentFormComponent {
  readonly courseId = input.required<string>();
  readonly termId = input.required<string>();

  private readonly store = inject(Store);
  private readonly ids = inject(CommandIds);
  readonly state = this.store.selectSignal(selectEnrollment);

  submit(): void {
    const status = this.state().status;
    if (status !== 'idle' && status !== 'rejected') return;

    const request = {
      courseId: this.courseId(),
      termId: this.termId()
    };

    this.store.dispatch(EnrollmentPageActions.submitClicked({
      request,
      commandId: this.ids.create()
    }));
  }

  retryUnknown(): void {
    const state = this.state();
    if (state.status !== 'outcomeUnknown' ||
        !state.activeCommandId ||
        !state.activeRequest) return;

    // Không retry một pending command của course/term khác.
    if (state.activeRequest.courseId !== this.courseId() ||
        state.activeRequest.termId !== this.termId()) return;

    // Chỉ dùng hành động này khi backend hỗ trợ idempotent
    // retry và/hoặc cơ chế đối soát theo key.
    this.store.dispatch(
      EnrollmentPageActions.retryUnknownClicked({
        request: state.activeRequest,
        commandId: state.activeCommandId
      })
    );
  }
}
~~~

**Hai biện pháp khác nhau:**

1. `[disabled]` và guard `submit()` giảm event UI được gửi trong cùng component.
2. `exhaustMap` bỏ các input Effect chồng nhau, kể cả khi một nguồn khác dispatch action trước khi nút disable cập nhật.

Nhưng component không thể bảo vệ khi một tab khác, retry sau reload, một Effect duplicate hoặc một HTTP client độc lập cùng gửi request. **Vì vậy backend vẫn cần idempotency.**

### Kết quả chưa rõ không nên lặng lẽ chuyển thành “thử lại mới”

Khi `outcomeUnknown`, nút `submit()` bị khóa; `retryUnknown()` chỉ tái sử dụng **đúng request và commandId**. Đây là ví dụ chỉ phù hợp khi API hỗ trợ replay theo key. Nếu sản phẩm không có idempotency/reconciliation endpoint, tốt hơn hiển thị hướng dẫn kiểm tra trạng thái ghi danh và không hứa rằng resend POST an toàn.

### Nếu courseId/termId thay đổi trong cùng component thì sao?

Ví dụ giả định một form owner chỉ phục vụ một ý định ở một thời điểm. Nếu người dùng có thể chuyển course/term khi command đang pending/unknown, phải:

- Giữ pending command độc lập với route selection.
- Hiển thị đúng kết quả theo `activeRequest`, không gắn enrollment A lên UI của B.
- Có action hoặc scope feature cho **intent mới**, không xóa command unknown cũ trước khi đối soát.
- Với nhiều form đồng thời, tách state theo `ownerId`/commandId; không dùng một `EnrollmentState` singleton cho mọi panel.

## 16. Khai báo Store/Effects đúng một lần

~~~typescript
// app.config.ts — ví dụ app standalone tối thiểu
import { ApplicationConfig } from '@angular/core';
import {
  provideHttpClient
} from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { enrollmentReducer } from './enrollment.reducer';
import { enrollmentSubmitEffect } from './enrollment.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ enrollment: enrollmentReducer }),
    provideEffects({ enrollmentSubmitEffect })
  ]
};
~~~

**Không đăng ký cùng Effect hai lần** ở root và feature providers nếu hai instances cùng nghe một global `Actions` stream rồi mỗi instance tự gửi POST. Hai Effects có hai `exhaustMap` độc lập, nên một `Submit Clicked` có thể tạo hai HTTP requests **mặc dù mỗi instance tự tin mình chỉ nhận một**. Dedupe phải được kiểm tra theo **số HTTP thực**, không chỉ theo số input mỗi instance.

### Vì sao action `Started` không nên được phát từ click handler?

Người dùng click chỉ là intent. Effect mới biết lúc nào một inner được chọn/khởi động. Nếu UI phát `Started` trước khi `exhaustMap` bỏ command khác, reducer có thể hiển thị lệnh **không được gửi**, rồi bỏ nhầm success của lệnh thật. Phải giữ ranh giới rõ:

~~~text
UI:     Submit Clicked(command-1)
Effect: Submit Started(command-1)    (chỉ cho input được chọn)
HTTP:   POST (Idempotency-Key=command-1)
Effect: Submit Succeeded/Rejected/Outcome Unknown(command-1)
Store:  Reducer commit nếu đúng command hiện hành
~~~

## 17. Hai lần dispatch cùng action không được coi là “chỉ xảy ra một lần”

Giả sử code:

~~~typescript
store.dispatch(
  EnrollmentPageActions.submitClicked({
    request: { courseId: 'A', termId: '2027-S1' },
    commandId: 'cmd-1'
  })
);
store.dispatch(
  EnrollmentPageActions.submitClicked({
    request: { courseId: 'A', termId: '2027-S1' },
    commandId: 'cmd-1'
  })
);
~~~

NgRx Store không tự có lịch sử event ID để loại lần dispatch thứ hai. Reducer thấy **cả hai actions**; Effect cũng có thể nhận cả hai. `exhaustMap` bỏ lần thứ hai **chỉ khi inner của lần đầu còn active**.

Nếu HTTP lần đầu trả đồng bộ từ mock, hoặc từ cache thành công rất nhanh trước action thứ hai, `exhaustMap` có thể cho cả hai lần qua. **Backend idempotency key** mới bảo vệ hai request cùng command được gửi ở các thời điểm khác nhau.

### Dùng distinctUntilChanged cho action là nguy hiểm

~~~typescript
// PHẢN VÍ DỤ: dedupe action bằng courseId vĩnh viễn
// trong chuỗi các event liên tiếp sẽ chặn retry hợp lệ.
actions$.pipe(
  ofType(EnrollmentPageActions.submitClicked),
  distinctUntilChanged(
    (a, b) => a.request.courseId === b.request.courseId
  )
);
~~~

Một command mới cho cùng Course ở kỳ khác sẽ bị nhầm là duplicate; một retry hợp lệ của command cũ cũng có thể bị loại khi cần đối soát. Nếu muốn dedupe, dùng **identity có ý nghĩa** (`commandId + owner + payload fingerprint`) và window/lifecycle đúng, không chỉ so `courseId`.

## 18. Dedupe in-flight theo *khóa*: không chặn nhầm công việc độc lập

Một danh sách có hai card A và B, mỗi card có nút ghi danh riêng. Khi A đang pending, user vẫn có thể muốn ghi danh B. Nếu tất cả actions đi vào một `exhaustMap` toàn cục, B bị **bỏ**.

### Thiết kế theo phạm vi owner

~~~text
Form A (owner=A) → độc lập command A1
Form B (owner=B) → độc lập command B1
Backend             → idempotency theo user+operation+commandId
Database            → uniqueness theo user+course+term
~~~

Các lựa chọn:

- Component-scoped SignalStore cho mỗi form hoặc row; mỗi store có một `exhaustMap` riêng.
- NgRx Effect dùng một map in-flight theo `commandId` hoặc **domain owner key** có dọn tài nguyên, nếu cần điều phối đa luồng trên cùng một service.
- `mergeMap` cho các command độc lập, kết hợp request/command correlation và backend idempotency.
- `concatMap` khi **thực sự** muốn xếp hàng toàn bộ commands, chấp nhận độ trễ do head-of-line blocking.

**Không chọn khóa dedupe chỉ vì hai JSON body giống nhau**. Với hai lệnh ghi danh cho **khác người dùng**, cùng course/term nhưng khác identity, chúng là hai giao dịch hợp lệ. Với GET, query key cũng cần bao gồm tenant/user/locale khi những giá trị ấy làm dữ liệu trả về khác nhau.

### Map in-flight cần cleanup và giới hạn

Nếu xây một `Map<commandId, Observable<Result>>` để chia sẻ các request đang chạy:

~~~typescript
// Pseudocode về vòng đời, không phải một cache implementation đầy đủ:
// if (inFlight.has(commandId)) return inFlight.get(commandId);
// const shared = api.submit(request, commandId).pipe(
//   finalize(() => inFlight.delete(commandId)),
//   shareReplay({ bufferSize: 1, refCount: true })
// );
// inFlight.set(commandId, shared);
// return shared;
~~~

Điểm khó:

1. Nếu chưa subscriber nào subscribe, việc giữ Observable trong map không đồng nghĩa HTTP đã chạy.
2. Nếu `finalize` xảy ra do unsubscribe cuối cùng, bạn có thể xóa entry rồi vô tình tạo request mới cho cùng command khi retry — server vẫn phải idempotent.
3. Nếu không bao giờ xóa entry hoặc cache mọi ID đã thấy, memory tăng vô hạn.
4. Nếu hai nơi cùng tạo entry trước khi map được cập nhật (đa process, nhiều tab), map local không xử lý được race hệ thống.
5. Một GET đã chia sẻ bằng `shareReplay` không đồng nghĩa response sẽ tự stale/refetch đúng thời hạn.

**Ưu tiên giải pháp đơn giản:** một form → một owner/Effect; nhiều command độc lập → thiết kế correlation rõ. Chỉ thêm shared in-flight map khi đã xác định vấn đề thực và có test lifecycle. Không biến map client thành “nguồn đảm bảo exactly-once”.

## 19. Idempotency ở API: định nghĩa khóa theo principal, operation và fingerprint

Khi POST tới backend:

~~~text
Authorization: Bearer <access token>
Idempotency-Key: 8a18bccc-9e6e-41cc-a7f1-bb0029f775af
POST /api/enrollments
Body: {"courseId":"course-101","termId":"2027-S1"}
~~~

Ở đây access token chỉ minh họa một request có xác thực; **không ghi token thật vào logs, tests hoặc bài thực hành**. Backend xác định `tenantId` và `userId` từ principal đã xác thực, **không lấy userId từ header tự khai báo**.

Một record idempotency tối thiểu có thể dùng:

~~~typescript
interface IdempotencyRecord {
  readonly tenantId: string;
  readonly authenticatedUserId: string;
  readonly operation: 'CreateEnrollment';
  readonly commandId: string;
  readonly requestFingerprint: string;
  readonly state: 'inProgress' | 'committed' | 'rejected';
  readonly responseCode: number | null;
  readonly responseBody: unknown;
  readonly createdAtUtc: string;
  readonly expiresAtUtc: string;
}
~~~

### Điều kiện nhận diện cùng command

~~~text
same logical command khi:
  tenantId                 giống
  authenticatedUserId      giống
  operation                giống
  commandId                giống
  request fingerprint      giống
~~~

Nếu `commandId` giống nhưng fingerprint khác, đó **không phải** một retry đúng yêu cầu cũ. Backend trả conflict (ví dụ HTTP 409 với error code rõ) và không thực thi payload mới. Nếu commandId khác nhưng domain uniqueness trùng, backend áp chính sách **already enrolled** riêng (trả enrollment hiện tại hoặc domain 409), chứ không tạo hai row.

### Fingerprint phải ổn định

~~~typescript
// Minh họa canonical logical fields trước khi hash ở backend:
function canonicalEnrollmentRequest(
  request: EnrollmentRequest
): readonly [string, string, string] {
  return [
    'CreateEnrollment:v1',
    request.courseId,
    request.termId
  ];
}

// Ví dụ về cùng yêu cầu được canonicalize:
// JSON.stringify(canonicalEnrollmentRequest(request))
// Sau đó hash bằng thuật toán/backend utility được kiểm soát.
~~~

Không dùng object JSON raw với thứ tự key bất kỳ làm tiêu chuẩn chắc chắn; không hash các field vận chuyển không liên quan (như timestamp nhận HTTP hoặc header trace thay đổi theo retry). Ngược lại, **phải** đưa vào fingerprint mọi field có thể làm thay đổi side effect. Việc “đơn giản hóa” bỏ `termId` có thể khiến ghi danh hai kỳ học khác nhau bị coi là cùng lệnh.

**Không dùng fingerprint làm secret.** Nó là công cụ so sánh payload; nếu gồm thông tin có entropy thấp, tránh phát tán hash ra telemetry công khai nơi có thể suy đoán dữ liệu.

## 20. Xử lý đồng thời: read-then-write không đủ

Phản ví dụ backend:

~~~text
Request R1                         Request R2
SELECT idem WHERE key = K → none
                                   SELECT idem WHERE key = K → none
INSERT enrollment A
                                   INSERT enrollment A
INSERT idem key K
                                   INSERT idem key K
~~~

Hai request cùng đến có thể cùng thấy **chưa có key** trước khi cùng ghi. Đoạn code kiểu:

~~~typescript
// PHẢN VÍ DỤ — không an toàn giữa nhiều backend instances.
if (!(await existsKey(commandId))) {
  await createEnrollment(request);
  await rememberKey(commandId);
}
~~~

không đủ nếu không có **atomic claim/unique constraint/transaction**. Một `Set` trong memory của Node process cũng không bảo vệ được nhiều replicas, crash/restart hoặc nhiều vùng triển khai.

### Schema SQL minh họa

~~~sql
-- SQL minh họa; tên cột/kiểu cần phù hợp DB thực tế.
CREATE TABLE enrollment_requests (
  tenant_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  operation TEXT NOT NULL,
  command_id TEXT NOT NULL,
  request_fingerprint TEXT NOT NULL,
  outcome TEXT NOT NULL,
  enrollment_id TEXT,
  response_code INTEGER,
  response_body_json TEXT,
  created_at_utc TIMESTAMP NOT NULL,
  expires_at_utc TIMESTAMP NOT NULL,
  PRIMARY KEY (tenant_id, user_id, operation, command_id)
);

CREATE TABLE enrollments (
  enrollment_id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  term_id TEXT NOT NULL,
  UNIQUE (tenant_id, user_id, course_id, term_id)
);
~~~

**Hai uniqueness khác nhau:**

1. `enrollment_requests` bảo vệ **cùng command key** không được claim hai lần trong cùng principal/operation.
2. `enrollments` bảo vệ **domain invariant** rằng một user không có hai enrollment cho cùng course/term, kể cả nếu client vô tình dùng hai command IDs khác nhau.

Nếu domain cho phép ghi danh nhiều nhóm học trong cùng khóa/kỳ, unique key phải thêm `sectionId` hay trường phù hợp; constraint ví dụ **không tự đúng cho mọi sản phẩm**.

### Thuật toán atomic ở tầng server

~~~text
BEGIN TRANSACTION;

1. Lấy principal tenantId, userId từ auth đã verify.
2. Validate request và quyền ghi danh.
3. Claim command key K bằng unique constraint / atomic insert.

4. Nếu K đã tồn tại:
   a. So fingerprint.
      - Khác payload → trả conflict, KHÔNG thay operation.
   b. Nếu committed → trả cùng outcome đã ghi.
   c. Nếu rejected → trả cùng rejection theo hợp đồng.
   d. Nếu inProgress → đợi, hoặc trả pending/retry-after;
      KHÔNG chạy một transaction enrollment thứ hai.

5. Nếu K mới:
   a. Thực thi quy tắc domain (capacity, window, permissions).
   b. Tạo enrollment với unique domain key.
   c. Lưu outcome + enrollmentId + response metadata cho K.
   d. Commit CÙNG transaction nếu DB hỗ trợ.

COMMIT;
Return outcome tương ứng.
~~~

Đây là **thuật toán**, không phải đoạn SQL chạy nguyên xi: thao tác xử lý key đã tồn tại phải có lock/atomic compare-and-set và thứ tự transaction chuẩn theo database cụ thể. Không đủ chỉ viết `BEGIN/COMMIT` xung quanh một code path rồi đọc dữ liệu không khóa trong môi trường nhiều transactions.

### Trường hợp hai request cùng key đến thật sự đồng thời

~~~mermaid
sequenceDiagram
    participant C1 as Client request R1
    participant C2 as Client request R2
    participant I as Idempotency boundary
    participant DB as Database
    C1->>I: POST K / payload P
    C2->>I: POST K / payload P
    I->>DB: Claim K atomically (R1)
    DB-->>I: K claimed by R1
    I->>DB: Create enrollment + store outcome
    Note over I,DB: Transaction/unique constraint
    DB-->>I: COMMITTED enrollment E
    I-->>C1: 201 E
    I-->>C2: Replay E after wait or retry
~~~

**Giới hạn sơ đồ:** R2 có thể nhận `409/202 in-progress` và phải retry theo `Retry-After` hoặc polling; không nhất thiết server giữ R2 chờ R1 kết thúc. Điều bắt buộc là **không thực thi side effect thứ hai** với cùng key.

## 21. Replay response: khi nào trả kết quả cũ?

Khi command K đã `committed`, một request có cùng identity/operation/fingerprint nên được trả lại **kết quả đã ghi nhận theo hợp đồng**:

~~~text
POST K lần 1:
  201 { enrollmentId: "enr-9001", ... }

POST K lần 2 (retry):
  200 hoặc 201 theo API contract
  { enrollmentId: "enr-9001", ... }   ← cùng domain outcome
~~~

Không bắt buộc status code phải giống 100% trong mọi API, nhưng semantics phải rõ và client có thể đọc kết quả xác nhận mà không tạo bản ghi thứ hai.

### Những trường hợp phải có chính sách riêng

- **In progress:** server có thể chặn request, trả pending hoặc yêu cầu retry; tránh tạo command song song.
- **Rejected:** nếu đã ghi nhận một rejection cuối cùng, định nghĩa có replay rejection hay cho phép lệnh mới theo ID mới sau khi sửa dữ liệu.
- **Server crash:** transaction chưa commit phải rollback hoặc phục hồi/đối soát; không được để một key `inProgress` mồ côi vô thời hạn.
- **External side effects:** gửi email, tạo hóa đơn hoặc gọi một nhà cung cấp ngoài DB không tự atomically commit cùng transaction; cần outbox, saga hoặc idempotency của provider.
- **Retention:** bản ghi key hết hạn sau TTL, nhưng request muộn còn có thể xuất hiện; domain unique constraint vẫn cần hoạt động độc lập.

### Không coi HTTP 500 là “chắc chắn chưa thực hiện”

Ví dụ:

~~~text
Server insert enrollment E và COMMIT.
Server chuẩn bị response 201.
Kết nối đứt / reverse proxy trả 502.
Client thấy lỗi mạng.
~~~

Client thấy `HttpErrorResponse` nhưng enrollment **đã tồn tại**. Retry **cùng commandId** với backend idempotent cho phép client nhận lại E. Gửi command ID mới sau mỗi lỗi mạng có thể dẫn đến lỗi domain hoặc side effect lặp ở hệ thống không có constraint.

## 22. TTL, scope và dữ liệu thay đổi theo thời gian

Một cửa sổ dedupe có giới hạn thời gian là quyết định hệ thống, không phải thuộc tính cố định của `Idempotency-Key`:

~~~text
createdAt = 2026-12-16T09:00:00Z
expiresAt = createdAt + thời hạn do API công bố
~~~

Không tự mặc định một số giờ/ngày chuẩn cho mọi sản phẩm. Thời hạn phải phù hợp thời gian retry tối đa, trạng thái đối soát và giới hạn lưu trữ. Nếu client retry **sau khi key hết hạn**, backend có thể coi key là mới; **unique domain constraint** vẫn bảo vệ invariant ghi danh trùng (nếu invariant được thiết kế đúng).

### Scope cần được thiết kế rõ

| Thành phần | Vì sao cần |
| --- | --- |
| Authenticated tenant/user | Hai người dùng khác nhau có thể cùng tạo commandId giống nhau |
| Operation | `CreateEnrollment` và `CancelEnrollment` không nên dùng chung không gian key |
| Payload fingerprint | Cùng key không được lén dùng cho payload khác |
| Expiry/retention | Kiểm soát bộ nhớ/lưu trữ và chính sách retry |
| Domain unique key | Bảo vệ invariant dù command ID thay đổi |
| Audit/trace ID tách biệt | Dùng để điều tra, không nhầm với identity command |

**Logout / đổi tài khoản:** một pending command thuộc account A không được tự retry bằng account B. Backend phải kiểm tra principal; client cần reset/partition local pending state theo identity trước khi khôi phục.

## 23. Deduplication ở backend không thay concurrency control nghiệp vụ

Một người học ghi danh khóa A và B với **hai command IDs hợp lệ**; cả hai có thể được thực thi đồng thời. Nếu khóa A/B cùng tranh một chỗ cuối trong một lớp có capacity giới hạn, idempotency theo command ID **không đủ** để bảo vệ giới hạn chỗ.

Backend cần thêm:

- Transaction/isolation hoặc concurrency primitive cho sức chứa/quota.
- Unique constraint và kiểm tra business invariant trên record authoritative.
- Version/ETag khi có cập nhật cạnh tranh.
- Chính sách retry cho deadlock/serialization failures có giới hạn.

Deduplication chỉ trả lời “đây có phải **lặp lại cùng command** không?”, không thay mọi kiểm soát nhất quán liên quan **nhiều command khác nhau**.

## 24. GET sharing khác POST idempotency

Với GET danh sách, hai component cùng muốn đọc `/api/courses` có thể chia sẻ một **in-flight Observable**:

~~~typescript
// Ví dụ trong service được inject; một request đang chạy
// được nhiều subscribers chia sẻ.
import { shareReplay } from 'rxjs';

const sharedCourses$ = http.get<readonly CourseSummary[]>(
  '/api/courses'
).pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
~~~

Trong đó `CourseSummary` là DTO đã định nghĩa trong module thực, snippet chỉ minh họa semantics chia sẻ. Các subscriber dùng **cùng instance `sharedCourses$`** có thể chia sẻ một upstream HTTP. Nhưng nếu mỗi lần gọi method lại **tạo Observable mới**, `shareReplay` đặt trong method không tự gom chúng thành một request.

### Vì sao GET cache vẫn cần query key/freshness?

Nếu endpoint thay đổi theo tenant, user, locale, filter hoặc page:

~~~text
GET /api/courses?page=1&sort=recent
GET /api/courses?page=2&sort=recent
GET /api/courses?page=1&sort=title
~~~

thì không thể dùng một cache key chung cho mọi request. Khi dữ liệu server thay đổi, cached GET phải có invalidation, TTL hoặc revalidation; `shareReplay` không tự biết server đã có bản mới.

**Không dùng một GET sharing cache để giải quyết POST idempotency:** share một HTTP Observable trong cùng tab không ngăn request duplicate từ tab khác hoặc sau reload. Ngược lại, idempotency key API không tự giải quyết GET stale và thứ tự response trên UI.

## 25. Kiểm thử action và reducer theo ý nghĩa command

Trước khi test HTTP, hãy kiểm tra các state transitions thuần. Test này không cần Angular TestBed hay backend.

~~~typescript
// enrollment.reducer.spec.ts
import {
  EnrollmentApiActions, EnrollmentPageActions
} from './enrollment.actions';
import {
  enrollmentReducer
} from './enrollment.reducer';
import {
  initialEnrollmentState
} from './enrollment.models';

const request = {
  courseId: 'course-101',
  termId: '2027-S1'
};
const confirmed = {
  enrollmentId: 'enr-9001',
  ...request
};

describe('enrollmentReducer', () => {
  it('click UI không tự tạo trạng thái API Started', () => {
    const state = enrollmentReducer(
      initialEnrollmentState,
      EnrollmentPageActions.submitClicked({
        request, commandId: 'cmd-1'
      })
    );

    expect(state).toBe(initialEnrollmentState);
    expect(state.status).toBe('idle');
    expect(state.confirmed).toBeNull();
  });

  it('Started → Succeeded chỉ ghi đúng command', () => {
    const started = enrollmentReducer(
      initialEnrollmentState,
      EnrollmentApiActions.submitStarted({
        request, commandId: 'cmd-1'
      })
    );

    expect(started.status).toBe('submitting');
    expect(started.activeCommandId).toBe('cmd-1');
    expect(started.confirmed).toBeNull();

    const stale = enrollmentReducer(
      started,
      EnrollmentApiActions.submitSucceeded({
        request, commandId: 'cmd-old', confirmed
      })
    );
    expect(stale).toBe(started);

    const accepted = enrollmentReducer(
      started,
      EnrollmentApiActions.submitSucceeded({
        request, commandId: 'cmd-1', confirmed
      })
    );
    expect(accepted.status).toBe('success');
    expect(accepted.confirmed).toEqual(confirmed);
    expect(started.status).toBe('submitting');
    expect(initialEnrollmentState.status).toBe('idle');
  });

  it('Started cạnh tranh không làm mất correlation của request cũ', () => {
    const started = enrollmentReducer(
      initialEnrollmentState,
      EnrollmentApiActions.submitStarted({
        request, commandId: 'cmd-1'
      })
    );
    const another = enrollmentReducer(
      started,
      EnrollmentApiActions.submitStarted({
        request, commandId: 'cmd-2'
      })
    );

    expect(another).toBe(started);
    expect(another.activeCommandId).toBe('cmd-1');
  });

  it('unknown retry phải giữ nguyên ID, không đổi payload', () => {
    const started = enrollmentReducer(
      initialEnrollmentState,
      EnrollmentApiActions.submitStarted({
        request, commandId: 'cmd-1'
      })
    );
    const unknown = enrollmentReducer(
      started,
      EnrollmentApiActions.submitOutcomeUnknown({
        request,
        commandId: 'cmd-1',
        message: 'Chưa rõ commit.'
      })
    );
    expect(unknown.status).toBe('outcomeUnknown');

    const wrongNewId = enrollmentReducer(
      unknown,
      EnrollmentApiActions.submitStarted({
        request,
        commandId: 'cmd-2'
      })
    );
    expect(wrongNewId).toBe(unknown);

    const correctRetry = enrollmentReducer(
      unknown,
      EnrollmentApiActions.submitStarted({
        request, commandId: 'cmd-1'
      })
    );
    expect(correctRetry.status).toBe('submitting');
    expect(correctRetry.activeCommandId).toBe('cmd-1');
  });

  it('result thứ hai sau success không đổi terminal outcome', () => {
    let state = enrollmentReducer(
      initialEnrollmentState,
      EnrollmentApiActions.submitStarted({
        request, commandId: 'cmd-1'
      })
    );
    state = enrollmentReducer(
      state,
      EnrollmentApiActions.submitSucceeded({
        request, commandId: 'cmd-1', confirmed
      })
    );

    const duplicate = enrollmentReducer(
      state,
      EnrollmentApiActions.submitOutcomeUnknown({
        request,
        commandId: 'cmd-1',
        message: 'Timeout cũ tới sau success.'
      })
    );
    expect(duplicate).toBe(state);
    expect(duplicate.status).toBe('success');
  });
});
~~~

**Giới hạn test:** reducer test chứng minh điểm ghi **state phía client** có correlation đúng, không chứng minh database đã có đúng một enrollment. Khi reducer bỏ một `Started` thứ hai, một Effect khác **có thể đã gửi HTTP**; chỉ kiểm thử end-to-end/idempotency server mới chứng minh side effect không lặp.

## 26. Effect test: double action trong lúc POST pending

Sử dụng `HttpTestingController` để giữ HTTP ở trạng thái pending và dispatch hai action. Chúng ta quan sát có **một** request ở **một** Effect subscription.

~~~typescript
// enrollment.effects.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { Subject } from 'rxjs';
import {
  EnrollmentPageActions, EnrollmentApiActions
} from './enrollment.actions';
import { enrollmentSubmitFlow } from './enrollment.effects';
import { EnrollmentsApi } from './enrollments-api.service';

describe('enrollmentSubmitFlow', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  const request = {
    courseId: 'course-101',
    termId: '2027-S1'
  };
  const confirmed = {
    enrollmentId: 'enr-9001',
    ...request
  };

  it('hai action khi pending chỉ tạo một POST trong một Effect', () => {
    const api = TestBed.inject(EnrollmentsApi);
    const testing = TestBed.inject(HttpTestingController);
    const actions$ = new Subject<Action>();
    const emitted: Action[] = [];
    const subscription = enrollmentSubmitFlow(actions$, api)
      .subscribe(action => emitted.push(action));

    actions$.next(EnrollmentPageActions.submitClicked({
      request, commandId: 'cmd-1'
    }));

    expect(emitted.map(action => action.type)).toEqual([
      EnrollmentApiActions.submitStarted.type
    ]);

    const first = testing.expectOne(req =>
      req.url === '/api/enrollments' &&
      req.method === 'POST'
    );
    expect(first.request.headers.get('Idempotency-Key'))
      .toBe('cmd-1');
    expect(first.request.body).toEqual(request);

    // Ngay lúc POST đầu còn pending, action lặp tới.
    actions$.next(EnrollmentPageActions.submitClicked({
      request,
      commandId: 'cmd-2' // Thậm chí ID mới cũng bị exhaustMap bỏ.
    }));
    testing.expectNone('/api/enrollments');
    expect(emitted.length).toBe(1);

    first.flush(confirmed);
    expect(emitted.map(action => action.type)).toEqual([
      EnrollmentApiActions.submitStarted.type,
      EnrollmentApiActions.submitSucceeded.type
    ]);
    const succeeded = emitted[1] as ReturnType<
      typeof EnrollmentApiActions.submitSucceeded
    >;
    expect(succeeded.commandId).toBe('cmd-1');
    expect(succeeded.confirmed.enrollmentId).toBe('enr-9001');

    subscription.unsubscribe();
    testing.verify();
  });

  it('HTTP 422 đã xác nhận từ chối → Rejected', () => {
    const api = TestBed.inject(EnrollmentsApi);
    const testing = TestBed.inject(HttpTestingController);
    const actions$ = new Subject<Action>();
    const emitted: Action[] = [];
    const subscription = enrollmentSubmitFlow(actions$, api)
      .subscribe(action => emitted.push(action));

    actions$.next(EnrollmentPageActions.submitClicked({
      request, commandId: 'cmd-1'
    }));
    testing.expectOne('/api/enrollments').flush(
      { code: 'ENROLLMENT_CLOSED' },
      { status: 422, statusText: 'Unprocessable Entity' }
    );

    expect(emitted[1].type)
      .toBe(EnrollmentApiActions.submitRejected.type);
    subscription.unsubscribe();
    testing.verify();
  });

  it('HTTP 502 → Outcome Unknown, retry giữ nguyên header key', () => {
    const api = TestBed.inject(EnrollmentsApi);
    const testing = TestBed.inject(HttpTestingController);
    const actions$ = new Subject<Action>();
    const emitted: Action[] = [];
    const subscription = enrollmentSubmitFlow(actions$, api)
      .subscribe(action => emitted.push(action));

    actions$.next(EnrollmentPageActions.submitClicked({
      request, commandId: 'cmd-stable'
    }));
    const first = testing.expectOne('/api/enrollments');
    expect(first.request.headers.get('Idempotency-Key'))
      .toBe('cmd-stable');
    first.flush('Bad Gateway', {
      status: 502, statusText: 'Bad Gateway'
    });

    expect(emitted[1].type)
      .toBe(EnrollmentApiActions.submitOutcomeUnknown.type);

    // Đây là retry của CÙNG lệnh, không tạo commandId mới.
    actions$.next(EnrollmentPageActions.retryUnknownClicked({
      request, commandId: 'cmd-stable'
    }));
    const second = testing.expectOne('/api/enrollments');
    expect(second.request.headers.get('Idempotency-Key'))
      .toBe('cmd-stable');
    expect(second.request.body).toEqual(first.request.body);

    second.flush(confirmed);
    expect(emitted.map(action => action.type)).toEqual([
      EnrollmentApiActions.submitStarted.type,
      EnrollmentApiActions.submitOutcomeUnknown.type,
      EnrollmentApiActions.submitStarted.type,
      EnrollmentApiActions.submitSucceeded.type
    ]);
    subscription.unsubscribe();
    testing.verify();
  });

  it('HTTP 200 body sai identity không thành success giả', () => {
    const api = TestBed.inject(EnrollmentsApi);
    const testing = TestBed.inject(HttpTestingController);
    const actions$ = new Subject<Action>();
    const emitted: Action[] = [];
    const subscription = enrollmentSubmitFlow(actions$, api)
      .subscribe(action => emitted.push(action));

    actions$.next(EnrollmentPageActions.submitClicked({
      request, commandId: 'cmd-1'
    }));
    testing.expectOne('/api/enrollments').flush({
      enrollmentId: 'enr-x',
      courseId: 'khac',
      termId: request.termId
    });

    // Dữ liệu response sai có thể xuất hiện SAU khi server
    // đã commit; vì thế coi là unknown, không phải rejected.
    expect(emitted[1].type)
      .toBe(EnrollmentApiActions.submitOutcomeUnknown.type);
    subscription.unsubscribe();
    testing.verify();
  });
});
~~~

**Quan sát cần rút ra:** `exhaustMap` chặn **công việc chồng trong một Effect**, còn lỗi HTTP chưa rõ commit được phân loại `outcomeUnknown`. Trong test retry, cùng command ID xuất hiện trên **hai HTTP attempts**; đây không phải bug. Mục tiêu là server thực thi **một logical command** và trả lại outcome hợp lệ.

## 27. Test sau khi inner complete: exhaustMap không nhớ command cũ

~~~typescript
// Spec bổ sung trong describe của enrollment.effects.spec.ts
it('sau complete, action cùng commandId có thể tạo HTTP mới', () => {
  const api = TestBed.inject(EnrollmentsApi);
  const testing = TestBed.inject(HttpTestingController);
  const actions$ = new Subject<Action>();
  const emitted: Action[] = [];
  const sub = enrollmentSubmitFlow(actions$, api)
    .subscribe(action => emitted.push(action));

  const click = EnrollmentPageActions.submitClicked({
    request, commandId: 'cmd-1'
  });

  actions$.next(click);
  testing.expectOne('/api/enrollments').flush(confirmed);
  expect(emitted[1].type)
    .toBe(EnrollmentApiActions.submitSucceeded.type);

  // Effect operator không lưu lịch sử completed keys.
  actions$.next(click);
  const replayRequest = testing.expectOne('/api/enrollments');
  expect(replayRequest.request.headers.get('Idempotency-Key'))
    .toBe('cmd-1');

  // Giả lập response backend idempotent: cùng enrollmentId.
  replayRequest.flush(confirmed);
  expect(emitted.map(action => action.type)).toEqual([
    EnrollmentApiActions.submitStarted.type,
    EnrollmentApiActions.submitSucceeded.type,
    EnrollmentApiActions.submitStarted.type,
    EnrollmentApiActions.submitSucceeded.type
  ]);

  sub.unsubscribe();
  testing.verify();
});
~~~

Test này **không mô phỏng backend thật**: `flush(confirmed)` do test chủ động cấp dữ liệu. Nó chứng minh limitation ở phía client (`exhaustMap` không cache outcome đã complete), đồng thời cho thấy điều cần kiểm chứng ở integration test: **backend trả lại cùng enrollment ID và không insert record thứ hai** khi key trùng.

## 28. Test hai Effect instances: vì sao frontend-only guard chưa đủ?

Khi vô tình đăng ký cùng Effect hai lần, **mỗi instance** có inner `exhaustMap` riêng. Một action UI có thể dẫn đến hai HTTP requests.

~~~typescript
it('hai subscriptions Effect độc lập có thể gửi hai POST', () => {
  const api = TestBed.inject(EnrollmentsApi);
  const testing = TestBed.inject(HttpTestingController);
  const actions$ = new Subject<Action>();

  const sub1 = enrollmentSubmitFlow(actions$, api)
    .subscribe();
  const sub2 = enrollmentSubmitFlow(actions$, api)
    .subscribe();

  actions$.next(EnrollmentPageActions.submitClicked({
    request, commandId: 'cmd-shared'
  }));

  const requests = testing.match('/api/enrollments');
  expect(requests.length).toBe(2);
  for (const req of requests) {
    expect(req.request.headers.get('Idempotency-Key'))
      .toBe('cmd-shared');
    req.flush(confirmed);
  }

  sub1.unsubscribe();
  sub2.unsubscribe();
  testing.verify();
});
~~~

Đây là test **có chủ đích tạo hai Effect subscriptions** để mô phỏng lỗi wiring. Nó **không phải** cấu hình nên dùng. Khi code production bị duplicate registration, cần sửa providers, và **backend idempotency vẫn phải giữ** để bảo vệ invariant trong lúc lỗi còn xảy ra hoặc từ các nguồn ngoài UI.

## 29. Cùng bài toán với NgRx SignalStore và rxMethod

Nếu form ghi danh có state **chỉ thuộc một component**, một `SignalStore` component-scoped có thể đơn giản hơn Global Store + Actions + Effects. Nhưng vẫn phải giữ `commandId` và backend idempotency:

~~~typescript
// enrollment-signal.store.ts — kiến trúc THAY THẾ,
// không cài đồng thời với Global Store cho cùng form.
import { computed, inject } from '@angular/core';
import {
  patchState, signalStore,
  withComputed, withMethods, withState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import { EMPTY, exhaustMap, pipe } from 'rxjs';
import {
  EnrollmentRequest,
  EnrollmentState,
  initialEnrollmentState
} from './enrollment.models';
import {
  EnrollmentsApi,
  isDefinitiveRejection
} from './enrollments-api.service';

interface SubmitCommand {
  readonly request: EnrollmentRequest;
  readonly commandId: string;
}

export const EnrollmentSignalStore = signalStore(
  withState<EnrollmentState>(initialEnrollmentState),

  withComputed(({ status }) => ({
    isSubmitting: computed(() => status() === 'submitting'),
    canRetry: computed(() => status() === 'outcomeUnknown')
  })),

  withMethods((store, api = inject(EnrollmentsApi)) => ({
    submit: rxMethod<SubmitCommand>(
      pipe(
        exhaustMap(({ request, commandId }) => {
          if (store.status() === 'success') {
            return EMPTY; // Đã hoàn thành form owner này.
          }
          if (store.status() === 'outcomeUnknown' &&
              store.activeCommandId() !== commandId) {
            return EMPTY; // Không retry unknown bằng ID mới.
          }

          patchState(store, {
            activeCommandId: commandId,
            activeRequest: { ...request },
            status: 'submitting',
            confirmed: null,
            message: null
          });

          return api.submit(request, commandId).pipe(
            tapResponse({
              next: confirmed => {
                if (store.status() !== 'submitting' ||
                    store.activeCommandId() !== commandId) return;
                patchState(store, {
                  status: 'success',
                  confirmed,
                  message: null
                });
              },
              error: (error: unknown) => {
                if (store.status() !== 'submitting' ||
                    store.activeCommandId() !== commandId) return;
                patchState(store, {
                  status: isDefinitiveRejection(error)
                    ? 'rejected'
                    : 'outcomeUnknown',
                  confirmed: null,
                  message: isDefinitiveRejection(error)
                    ? 'Đăng ký không hợp lệ.'
                    : 'Chưa rõ kết quả ghi danh.'
                });
              }
            })
          );
        })
      )
    )
  }))
);
~~~

Component dùng:

~~~typescript
// Ví dụ minh họa trong component sở hữu provider:
// @Component({ providers: [EnrollmentSignalStore], ... })
const store = inject(EnrollmentSignalStore);
store.submit({
  request: { courseId: 'course-101', termId: '2027-S1' },
  commandId: 'stable-command-id'
});
console.log(store.isSubmitting()); // Signal.
~~~

Đoạn này là **snippet minh họa trong Angular injection context**, không phải một script tự gọi `inject` ở top-level ngoài DI. Khi dùng thật, ID đến từ `CommandIds` hoặc pending command đã được lưu; không hard-code một ID dùng lại cho mọi request.

**Các khác biệt quan trọng:**

- `rxMethod` nhận input và dùng `exhaustMap`; không trả Promise với enrollment result để `await`.
- `tapResponse` chuyển success/error thành `patchState` và giữ method sống sau lỗi.
- Store component-scoped giảm nguy cơ form B hủy/chặn command form A; nhưng không bảo vệ nhiều tabs hoặc backend replicas.
- Nếu muốn nhiều course/term trong cùng store instance, phải có owner key và state phù hợp, không dùng `status==='success'` của lệnh A để vô tình chặn B.
- **Chỉ dùng một canonical writer** cho UI feature: không để cả Global NgRx Effect lẫn SignalStore cùng thực thi `submit` và gọi hai POST cho một intent.

## 30. Kiểm thử tích hợp backend: bằng chứng “một bản ghi” nằm ở database

Các test `HttpTestingController` ở mục 26–28 chỉ điều khiển response giả. Chúng **không** chạy transaction SQL, unique constraint hoặc nhiều server instances. Để xác nhận idempotency thật, cần integration test trên database/backend phù hợp.

### Ma trận backend cần được kiểm tra

| Ca | Kích thích | Kết quả backend đúng |
| --- | --- | --- |
| Retry cùng key, cùng payload | POST K hai lần tuần tự | Cùng domain outcome, một enrollment |
| Hai request cùng key đồng thời | POST K từ hai connections | Một side effect, request còn lại chờ/replay/pending |
| Cùng key, payload khác | POST K với course khác | Conflict rõ, không tạo lệnh mới |
| Hai key khác, cùng domain key | POST K1/K2 cho cùng user/course/term | Unique domain constraint bảo vệ một enrollment |
| Cùng string key, khác principal | User A/B đều dùng K | Không trộn response hoặc data giữa hai account |
| Timeout sau server COMMIT | Cắt response đầu, retry K | Trả enrollment đã tạo, không thêm row |
| 422 validation có cam kết không commit | Payload không hợp lệ | Không có enrollment, contract rejected rõ |
| Server crash trước COMMIT | Interrupt transaction | Rollback hoặc recovery nhất quán, không orphan lâu dài |
| Key hết TTL | Retry cũ sau retention | Chính sách công bố; domain unique constraint vẫn áp dụng |
| External side effect lỗi | DB commit nhưng email/job fail | Outbox/retry riêng không nhân đôi enrollment |

### Integration test dạng pseudocode

~~~typescript
// PSEUDOCODE — cần HTTP test client, DB test fixture
// và transaction thật của backend trước khi chạy.

it('hai POST cùng key đồng thời chỉ tạo một enrollment', async () => {
  const commandId = 'integration-command-1';
  const body = {
    courseId: 'course-101',
    termId: '2027-S1'
  };

  const [r1, r2] = await Promise.all([
    apiAsUser('user-7').post('/api/enrollments', body, {
      headers: { 'Idempotency-Key': commandId }
    }),
    apiAsUser('user-7').post('/api/enrollments', body, {
      headers: { 'Idempotency-Key': commandId }
    })
  ]);

  // Nếu API trả in-progress, test sẽ polling/retry theo hợp đồng.
  const confirmed1 = await resolveAuthoritativeOutcome(r1, commandId);
  const confirmed2 = await resolveAuthoritativeOutcome(r2, commandId);

  expect(confirmed1.enrollmentId).toBe(confirmed2.enrollmentId);

  const rows = await db.enrollments.find({
    tenantId: 'tenant-1',
    userId: 'user-7',
    courseId: 'course-101',
    termId: '2027-S1'
  });
  expect(rows.length).toBe(1);
});
~~~

Trong snippet, `apiAsUser`, `resolveAuthoritativeOutcome` và `db.enrollments.find` là **test harness giả định** của backend; không phải API Angular/NgRx có sẵn. Cần tự triển khai theo server đang dùng, seed dữ liệu và dọn database test. Để kiểm tra concurrency thật, chạy nhiều kết nối/transactions độc lập, không chỉ dispatch hai Promise vào một mock function được serialize sẵn.

### Test khác principal không được đọc nhầm cached response

~~~text
User A gửi POST commandId=K → enrollment EA
User B gửi POST commandId=K → enrollment EB (nếu cả hai được phép)

Expected:
  EA khác EB theo identity/domain
  B không thể lấy cached response của A
  Backend permission + idempotency scope cùng được áp dụng
~~~

Nếu key idempotency chỉ gồm `commandId` toàn cục mà không kiểm tra principal, lỗi có thể trở thành **rò rỉ dữ liệu giữa tài khoản**. Test này vừa kiểm tra nhất quán vừa kiểm tra isolation.

## 31. GET action lặp và GET response stale là hai bài toán riêng

Để tránh trộn thuật ngữ, xét route A → A → B → A:

~~~text
t0   Router phát A
t1   Router emit A lần nữa do navigation event
t2   User chuyển B
t3   User quay lại A
~~~

Đối với route-only GET:

~~~typescript
const routeId$ = route.paramMap.pipe(
  map(params => params.get('id')),
  filter((id): id is string => id !== null),
  distinctUntilChanged()
);

const detail$ = routeId$.pipe(
  switchMap(id => api.getById(id))
);
~~~

`distinctUntilChanged` bỏ event t1 do cùng ID liền kề; t3 vẫn là A **mới** vì trước đó là B. `switchMap` hủy GET cũ khi B/A mới tới. Tuy nhiên, nếu có một callback khác ngoài pipeline phát response A1 sau A2, client cần `requestId`/version guard ở điểm cập nhật state.

### Không đặt dedup trên request ID theo cách làm mất retry

Với một nút **Refresh**, người dùng có thể cố ý tải lại A dù route không đổi. Nếu gộp refresh và route vào một Observable rồi đặt `distinctUntilChanged` theo `courseId` trên toàn pipeline, refresh A có thể bị bỏ. Thiết kế đúng thường phân biệt:

~~~text
Router selection A    → bỏ event A lặp vô nghĩa
User Refresh A         → luôn tạo request attempt mới
HTTP result A/request2 → chỉ ghi nếu attempt hiện hành
~~~

**Dedupe input lặp không đồng nghĩa cache response**; và **freshness guard không đồng nghĩa idempotency backend**. Ba khái niệm dùng cùng một từ “trùng” nhưng khác lifecycle/identity.

## 32. Action lặp do effect/subscription/lifecycle

Nếu một click sinh hai GET hoặc hai POST, đừng ngay lập tức thêm `debounceTime` để che triệu chứng. Hãy tìm nơi duplicate phát sinh:

~~~mermaid
flowchart TB
    CLICK["Một click"]
    A1["Component dispatch 1 lần?"]
    A2["Store action có 1 hay 2 bản?"]
    E1["Effect được đăng ký bao nhiêu lần?"]
    H1["HTTP subscriptions có bao nhiêu?"]
    S1["Server nhận cùng key hay hai key?"]
    DB1["Database có duplicate domain row?"]
    CLICK --> A1
    A1 --> A2
    A2 --> E1
    E1 --> H1
    H1 --> S1
    S1 --> DB1
~~~

### Trình tự chẩn đoán

1. **UI:** Có cả `(click)` và `(ngSubmit)` cùng gọi handler không? Một nút trong form có `type="submit"` vô tình tạo submit event song song?
2. **Action:** NgRx DevTools thấy một hay hai `Submit Clicked`? Chúng có cùng `commandId` không?
3. **Effect:** Có root + feature providers đăng ký cùng Effect? Có hai subscriptions vào cùng `Actions`?
4. **HTTP:** Network tab ghi mấy POST thật? Chúng có cùng header idempotency? Interceptor có retry tự động không?
5. **Server:** Hai requests từ cùng browser hay hai tabs? Backend đã claim key atomically chưa?
6. **Database:** Unique constraint đúng domain key chưa, có replication/transaction race không?
7. **Outcome:** Người dùng có nhận cùng enrollment ID hoặc một pending response hợp lý không?

**Sửa tại nguồn lỗi:** nếu hai DOM handlers cùng dispatch, sửa template/handler; nếu hai Effects cùng nghe, sửa providers; nếu backend thiếu uniqueness, bổ sung database invariant. `throttleTime(500)` chỉ có thể che triệu chứng ở một client và sẽ bỏ thao tác hợp lệ khác.

## 33. Kiểm thử UI: guard chỉ hạn chế click trong owner

Component test không gửi HTTP; nó chứng minh logic của `EnrollmentFormComponent` phát action đúng theo **state đang đọc**, không tự phát API result.

~~~typescript
// enrollment-form.component.spec.ts
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Action, Store } from '@ngrx/store';
import {
  EnrollmentFormComponent
} from './enrollment-form.component';
import {
  EnrollmentPageActions, EnrollmentApiActions
} from './enrollment.actions';
import {
  EnrollmentState, initialEnrollmentState
} from './enrollment.models';
import { CommandIds } from './command-ids.service';

it('không dispatch click mới khi pending; retry unknown giữ key', () => {
  const request = {
    courseId: 'course-101',
    termId: '2027-S1'
  };
  const state = signal<EnrollmentState>(initialEnrollmentState);
  const dispatched: Action[] = [];
  let sequence = 0;

  const fakeStore = {
    selectSignal: () => state.asReadonly(),
    dispatch: (action: Action) => {
      dispatched.push(action);
    }
  };

  TestBed.configureTestingModule({
    imports: [EnrollmentFormComponent],
    providers: [
      { provide: Store, useValue: fakeStore },
      {
        provide: CommandIds,
        useValue: {
          create: () => 'cmd-' + String(++sequence)
        }
      }
    ]
  });

  const fixture = TestBed.createComponent(
    EnrollmentFormComponent
  );
  fixture.componentRef.setInput('courseId', request.courseId);
  fixture.componentRef.setInput('termId', request.termId);
  fixture.detectChanges();

  fixture.componentInstance.submit();
  expect(dispatched[0]).toEqual(
    EnrollmentPageActions.submitClicked({
      request, commandId: 'cmd-1'
    })
  );

  // Giả lập Effect đã phát Started, Store chuyển pending.
  state.set({
    ...initialEnrollmentState,
    status: 'submitting',
    activeCommandId: 'cmd-1',
    activeRequest: request
  });
  fixture.detectChanges();

  fixture.componentInstance.submit();
  expect(dispatched.length).toBe(1);
  expect(sequence).toBe(1); // Không tạo ID mới.

  // Mất kết nối, kết quả chưa được xác minh.
  state.set({
    ...state(),
    status: 'outcomeUnknown',
    message: 'Chưa rõ kết quả.'
  });
  fixture.detectChanges();
  fixture.componentInstance.submit();
  expect(dispatched.length).toBe(1);

  fixture.componentInstance.retryUnknown();
  expect(dispatched[1]).toEqual(
    EnrollmentPageActions.retryUnknownClicked({
      request,
      commandId: 'cmd-1'
    })
  );
  expect(sequence).toBe(1);
  expect(dispatched.some(action =>
    action.type === EnrollmentApiActions.submitSucceeded.type
  )).toBeFalse();

  fixture.destroy();
});
~~~

**Phạm vi chứng minh:** test chỉ kiểm tra handler và nguồn action UI khi state đã được đưa vào `submitting/outcomeUnknown`. Nó **không chứng minh** hai DOM events tới trước khi state kịp cập nhật sẽ bị chặn; `exhaustMap` test ở mục 26 bảo vệ cửa sổ đó trong Effect subscription. Backend vẫn phải xử lý request trùng xuyên phiên.

## 34. TestScheduler: phân biệt “bỏ khi pending” với “bỏ mãi mãi”

Có thể dùng marble test để quan sát trực tiếp việc `exhaustMap` bỏ một input B lúc inner A đang chạy, nhưng nhận C khi A đã complete.

~~~typescript
// enrollment-stream.spec.ts
import { exhaustMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('exhaustMap timeline', () => {
  it('bỏ B khi A active và nhận C sau khi A complete', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions
    }) => {
      // A frame 0, B frame 2, C frame 6.
      const clicks$ = hot('a-b---c---|', {
        a: 'A',
        b: 'B',
        c: 'C'
      });
      // Mỗi inner emit ở frame +4 và complete ở frame +5.
      const request$ = cold('----x|', { x: 'OK' });

      const results$ = clicks$.pipe(
        exhaustMap(() => request$)
      );

      expectObservable(results$).toBe('----x-----x|', {
        x: 'OK'
      });
      expectSubscriptions(request$.subscriptions).toBe([
        '^----!',       // A: subscribe 0, complete 5.
        '------^----!'  // C: subscribe 6, complete 11.
      ]);
    });
  });
});
~~~

Marble chứng minh operator behavior theo **thời gian ảo**, không chứng minh backend thực thi một domain side effect đúng một lần. Đặc biệt sau frame 5, operator đã sẵn sàng nhận lệnh mới; nếu C cố ý mới, không được “dedupe” nó chỉ vì body giống A.

### distinctUntilChanged và retry

~~~typescript
import { distinctUntilChanged, from, toArray } from 'rxjs';

it('distinctUntilChanged vẫn cho phép A-B-A', done => {
  from(['A', 'A', 'B', 'A']).pipe(
    distinctUntilChanged(),
    toArray()
  ).subscribe(actual => {
    expect(actual).toEqual(['A', 'B', 'A']);
    done();
  });
});
~~~

Test cho thấy `distinctUntilChanged` **không** tạo kho lịch sử ID. Nó hợp lý khi nguồn là route selection, nhưng không được dùng làm bảo đảm “một người học chỉ ghi danh một lần”.

## 35. Optimistic UI: deduplication và rollback không đồng nghĩa

Một form có thể muốn báo trạng thái tạm ngay khi click, trước HTTP:

~~~text
UI Submit Clicked
→ state optimistic: ghi danh đang chờ xác nhận
→ HTTP POST
→ server đã commit? / từ chối? / outcome chưa rõ?
~~~

**Không phát `EnrollmentApiActions.submitSucceeded` từ click handler** chỉ để hiện dấu ✓. Đó là lời khẳng định sai về server. Nếu UI cần lạc quan, hãy định nghĩa rõ state `optimistic/pending`, giữ baseline và command ID để giải quyết khi server trả về.

### Tại sao rollback snapshot cũ có thể làm mất cập nhật mới?

~~~text
t0  UI optimistic apply command A
t1  UI optimistic apply command B
t2  Command A failed
t3  rollback cả snapshot trước A
    → vô tình xóa thay đổi của B
~~~

Phải gắn optimistic update với **commandId** và xác định phạm vi field/entity mà nó sở hữu, sau đó rollback/merge theo revision hoặc chính sách domain. Với enrollment không thể tùy tiện “undo” một lệnh đã commit chỉ bằng UI rollback: nếu muốn hủy ghi danh, đó là một **command nghiệp vụ riêng** có quyền/điều kiện riêng.

### Khi outcomeUnknown

Nếu client đã hiển thị optimistic enrollment nhưng response timeout, UI phải nêu **“chưa xác minh”**, không đổi thành “đã ghi danh” hay “chưa ghi danh” một cách chắc chắn. Cần đối soát với endpoint status có quyền truy cập hoặc retry đúng `Idempotency-Key` được backend công bố.

## 36. Theo dõi deduplication trong log và metrics mà không lộ dữ liệu

Một trace hữu ích có thể có:

~~~text
source=EnrollmentPage
event=SubmitClicked
commandId=cmd-7
operation=CreateEnrollment
courseRef=course-101
owner=form-1
timestamp=...

source=EnrollmentEffect
event=SubmitStarted
commandId=cmd-7

source=EnrollmentAPI
event=IdempotencyReplay
commandId=cmd-7
enrollmentRef=enr-9001
~~~

Trong production, **không log raw access token, cookie, thông tin thanh toán, request/response body nhạy cảm hoặc PII**. Dữ liệu `courseRef`/`userId` cũng phải được xem xét theo chính sách logging của tổ chức; có thể dùng ID đã pseudonymize, giới hạn retention và quyền truy cập.

### Metrics để phát hiện sự cố

| Metric/biến cố | Ý nghĩa gợi ý |
| --- | --- |
| `ui_submit_intents` | Bao nhiêu yêu cầu từ UI được phát |
| `effect_started_requests` | Bao nhiêu attempt được Effect thực sự bắt đầu |
| `http_post_attempts` | Bao nhiêu POST được HttpClient subscribe |
| `server_idempotency_hit` | Bao nhiêu request trùng command key được replay/chặn |
| `server_idempotency_conflict` | Cùng key nhưng payload fingerprint khác |
| `enrollment_domain_conflict` | Hai command IDs cùng tranh một domain uniqueness |
| `outcome_unknown` | Bao nhiêu lần client chưa xác minh được commit |
| `reconcile_success` | Bao nhiêu unknown được đối soát thành công |

Sự khác biệt giữa số UI clicks và HTTP attempts có thể là chủ ý do `exhaustMap`, nhưng cũng có thể là bug nếu nhiều forms độc lập đang bị chặn bởi một Effect singleton. Vì thế metrics phải có **owner/operation context** và được diễn giải theo đúng thiết kế.

### Những dấu hiệu bất thường

- Một UI action dẫn đến hai `Submit Started` từ hai Effect instances.
- Cùng `commandId` có payload fingerprint khác.
- Nhiều `outcomeUnknown` nhưng không có workflow đối soát.
- Retry với command ID mới ngay sau lỗi mạng.
- Domain unique constraint báo vi phạm thường xuyên vì UI luôn tạo lệnh mới cho cùng enrollment.
- Lượng idempotency records tăng không giới hạn vì không có retention.

Không nên tự động “fix” mọi chỉ số bằng cách thêm throttle ở UI. Trước tiên xác định **tầng nào sinh duplicate** và **tầng nào phải giữ invariant**.

## 37. Phân biệt rate limiting và deduplication

Backend idempotency trả lại cùng outcome cho **cùng logical command**; rate limiting kiểm soát số lượng yêu cầu mỗi principal, IP, app key hoặc endpoint trong một khoảng thời gian:

~~~text
Một user gửi 10.000 commands với 10.000 keys khác nhau:
  Idempotency có thể thấy tất cả đều là commands khác nhau.
  Rate limiting / abuse protection vẫn phải bảo vệ hệ thống.
~~~

Ngược lại, rate limiter có thể trả 429 cho retry hợp lệ của một command, và client cần retry theo hợp đồng `Retry-After` **vẫn với commandId cũ**. Không tạo command ID mới chỉ để vượt rate limit. Hai cơ chế có mục đích khác nhau và phải cùng tồn tại khi sản phẩm yêu cầu.

## 38. Định nghĩa “một lần” phải gắn domain và thời hạn

Một câu hỏi thiết kế hữu ích:

> “Mỗi user chỉ được ghi danh khóa A **một lần**” — một lần **trong kỳ nào**, **theo account nào**, và **cho section nào**?

Nếu không trả lời, một constraint tưởng là chống trùng có thể **cấm thao tác hợp lệ**: khóa A có thể mở đợt 2027-S1 và 2027-S2; một học viên có thể được phép tham gia cả hai. Còn hai request gửi cho cùng 2027-S1 có thể phải trả cùng enrollment hoặc báo đã ghi danh.

**Dedupe key không bao giờ chỉ là một chi tiết kỹ thuật.** Nó mã hóa ranh giới nghiệp vụ về việc hai hành động được coi là **cùng một** hay **hai hành động khác nhau**.

## 39. Checklist code review cho deduplication

Trước khi duyệt một luồng user action/NgRx Effect có side effect:

1. **Định nghĩa duplicate:** Hai event được xem là cùng intent dựa trên field nào? Có xét user/tenant/operation/thời điểm không?
2. **Không chặn nhầm:** Một payload giống nhau có thể là intent mới hợp lệ không?
3. **UI guards:** Form submit có cả `(click)` lẫn `(ngSubmit)` cùng dispatch không? Nút được disable khi pending không?
4. **Nguồn action:** UI dispatch intent, Effect/API dispatch Started/Success/Rejected/Unknown, không nhầm một click là success?
5. **Effect scope:** `exhaustMap` đang bảo vệ một form hay chặn cả nhiều owners độc lập?
6. **Lỗi duplicate Effect:** Providers có đăng ký Effect hai lần không? HTTP thật được gọi bao nhiêu lần?
7. **Operator:** `distinctUntilChanged`/`debounceTime` có chặn nhầm retry hoặc chỉ trì hoãn việc hủy request?
8. **Command ID:** Mỗi logical command có key riêng? Retry đúng yêu cầu có dùng **cùng** key?
9. **HTTP:** Header idempotency được gửi và body được validate runtime?
10. **Outcome:** 422 thực sự không commit? 502/timeout được ghi `outcomeUnknown` thay vì giả định rollback?
11. **Reducer:** Kết quả sai command ID/payload có bị từ chối tại điểm ghi state?
12. **Backend claim:** Có atomic unique insert/lock/transaction, không chỉ `SELECT then INSERT`?
13. **Domain invariant:** Có constraint theo user/course/term/section đúng yêu cầu sản phẩm?
14. **Payload conflict:** Cùng key nhưng khác fingerprint có trả lỗi, không âm thầm thực thi?
15. **Replay:** Sau commit cùng key trả cùng domain outcome; response cache có phân vùng principal?
16. **Concurrency:** Hai request đồng thời cùng key có tạo một side effect và có policy pending rõ?
17. **TTL:** Thời hạn lưu key đủ để retry/đối soát? Sau expiry domain invariant còn bảo vệ?
18. **External systems:** Các side effects ngoài DB có idempotency/outbox/saga khi cần?
19. **Recovery:** Khi reload/mất kết nối có khôi phục đúng pending command dưới đúng identity không?
20. **Tests:** Bao phủ double-click, 5xx unknown, retry cùng key, two Effects, same key different payload, concurrent backend calls và DB row count?
21. **Observability:** Có trace/metrics cho idempotency hit/conflict nhưng không lộ token, PII, raw payload?
22. **Bảo mật:** Backend không dùng client-generated commandId thay cho authorization hoặc rate limiting?

### Một review comment mẫu

~~~text
Nhận xét: exhaustMap ở Effect giúp bỏ Submit Clicked thứ hai
khi request đầu còn pending, nhưng chưa bảo vệ retry sau khi
request đã complete hoặc gửi từ tab khác.

Cần: Idempotency-Key ổn định cho cùng command, atomic claim
ở backend và unique constraint (tenant,user,course,term).
HTTP 5xx/timeout của POST nên vào trạng thái outcomeUnknown,
được đối soát bằng chính command ID cũ.
~~~

## 40. Bài tập tổng hợp: ghi danh không trùng khi double-click và retry

### Dữ kiện

Một người học đã đăng nhập:

~~~text
tenantId        = tenant-1
authenticatedId = learner-7
courseId        = course-101
termId          = 2027-S1
operation       = CreateEnrollment
~~~

API `POST /api/enrollments` nhận `Idempotency-Key` và body:

~~~json
{
  "courseId": "course-101",
  "termId": "2027-S1"
}
~~~

Backend quy định một người học **chỉ có một enrollment cho mỗi course/term**. ID enrollment do server tạo.

### Timeline có lỗi mạng

~~~text
T0  UI Submit Clicked(commandId=K1)
T1  Effect bắt đầu HTTP POST K1, đang pending.

T2  Người học bấm thêm lần nữa.
    UI có thể phát Submit Clicked(K2) do bug double-click.
    Effect exhaustMap đang bận K1.

T3  Backend COMMIT enrollment E1 cho K1.
    Gateway/network trả HTTP 502, client không nhận response 201.

T4  Effect phát Outcome Unknown(K1).
    UI hiển thị "chưa xác minh được kết quả".

T5  Người học chọn retry đúng lệnh, dùng lại K1.
    Backend thấy key K1 đã committed và trả enrollment E1.

T6  Một tab khác của cùng learner gửi command mới K3
    cùng courseId + termId.
    Backend áp domain unique key.
~~~

### Phần A — Phân tích từng mốc

Hãy trả lời:

1. Sau T0, UI đã có bằng chứng server ghi danh thành công chưa?
2. Sau T2, trong **một Effect instance** đang pending, action K2 có gây POST mới không?
3. T3 trả 502 có chứng minh “server không ghi danh” không?
4. T4 nên là `Rejected`, `Succeeded` hay `OutcomeUnknown`?
5. T5 phải dùng K1 hay tạo K4? Vì sao?
6. T6 có được tạo enrollment E2 cùng domain key không?
7. Nếu hai Effect instances cùng đăng ký, câu trả lời ở T2 có còn đúng cho toàn hệ thống không?
8. Nếu K1 bị dùng lại với `termId=2027-S2`, backend nên làm gì?

### Phần B — Viết RxJS/NgRx

- Tạo hai action groups cho Page và API outcomes.
- Tạo `EnrollmentState` với `idle/submitting/success/rejected/outcomeUnknown` và `activeCommandId`.
- Implement Effect dùng `exhaustMap` cho một form owner, phát `Started` trước HTTP rồi `Succeeded/Rejected/OutcomeUnknown` sau response.
- Đặt `catchError` **bên trong inner** để lệnh sau vẫn hoạt động.
- Viết reducer chỉ chấp nhận kết quả khớp `commandId` và request.
- Viết Angular `OnPush` component chỉ dispatch UI intents, không dispatch API result từ click.
- Dùng cùng command ID khi retry unknown; tạo ID mới khi người dùng thực sự tạo yêu cầu khác.

### Phần C — Test

1. Test `Submit Clicked(K1)` khi HTTP pending, `Submit Clicked(K2)` không tạo POST thứ hai trong một Effect.
2. Flush lỗi 502, xác nhận `OutcomeUnknown(K1)`.
3. Gửi retry K1, xác nhận header/body không đổi.
4. Flush xác nhận E1, kiểm tra reducer chuyển `success` đúng command.
5. Tạo hai Effect subscriptions, chứng minh một action **có thể** sinh hai POST từ các subscriptions độc lập.
6. Trong integration test backend, gửi đồng thời hai POST K1, xác nhận một enrollment.
7. Gửi K1 với payload khác, xác nhận conflict.
8. Gửi K3 cùng domain user/course/term, xác nhận vẫn **một** row.
9. Test user B dùng chuỗi key K1 không được lấy enrollment E1 của user A.

### Phần D — Sửa thiết kế lỗi

Mã ban đầu:

~~~typescript
// PHẢN VÍ DỤ: trộn nhầm dedupe, cancel và retry.
const submit$ = click$.pipe(
  debounceTime(300),
  distinctUntilChanged((a, b) =>
    a.courseId === b.courseId
  ),
  switchMap(course =>
    http.post('/api/enrollments', {
      courseId: course.courseId
    })
  )
);
~~~

Nhận xét:

- `click$`, `http` là input/adapter giả định, snippet cố tình sai để phân tích.
- Không có `termId`, `commandId` hoặc `Idempotency-Key`.
- `debounceTime` có thể bỏ intent khác nếu tới sớm; `distinctUntilChanged` chặn retry cùng course.
- `switchMap` unsubscribe POST trước khi biết server đã commit hay chưa.
- Không có outcome unknown, error recovery, reducer correlation và domain uniqueness.

Hãy viết lại ở đúng phạm vi, **không chỉ đổi một operator rồi cho rằng đã xong**.

## 41. Đáp án tự đối chiếu

### Quyết định tại từng mốc

| Mốc | Kết luận |
| --- | --- |
| T0 | Chỉ có user intent; chưa có API success |
| T1 | Một Effect đã bắt đầu attempt K1 |
| T2 | Trong cùng `exhaustMap` đang pending, K2 bị bỏ; nếu Effect duplicate vẫn có nguy cơ POST khác |
| T3 | Server đã COMMIT E1 theo giả định; client thấy 502 nên **không biết** kết quả |
| T4 | `OutcomeUnknown(K1)` là lựa chọn đúng |
| T5 | Retry **K1**, cùng payload; backend replay E1 |
| T6 | K3 là command khác, nhưng domain unique constraint ngăn E2 trùng |
| K1 + payload khác | Conflict, không tái diễn giải key cũ thành command mới |

Với mô hình API ví dụ, hai request POST cùng K1 có thể được **gửi nhiều hơn một lần** do retry. Điều cần giữ là **một enrollment domain được tạo**, không phải ép Network tab luôn có chính xác một POST trong mọi hoàn cảnh.

### Định lượng kết quả

~~~text
UI intents:
  K1 + K2(double click) + K1(retry) + K3(tab khác)

HTTP attempts của Effect instance ban đầu:
  K1 lần đầu
  K1 retry (sau unknown)
  K2 bị bỏ lúc K1 pending

Backend domain records cho learner-7/course-101/2027-S1:
  1 enrollment: E1
~~~

Nếu tab khác K3 được phép gọi API, backend có thể trả “đã ghi danh” hoặc replay domain E1 theo hợp đồng riêng, nhưng **không tạo E2**. Không được suy ra response status cố định nếu đề bài chưa quy định.

### Trả lời câu hỏi phân biệt toán tử

`debounceTime` phù hợp query gõ phím; `distinctUntilChanged` phù hợp loại **giá trị liên tiếp** vô nghĩa; `exhaustMap` phù hợp chặn **concurrent submissions trong một owner**; `switchMap` phù hợp latest-only GET; `Idempotency-Key` cùng atomic server processing bảo vệ retry POST; domain unique constraint bảo vệ **một invariant của dữ liệu**. Mỗi thứ xử lý một câu hỏi khác nhau.

## 42. Câu hỏi tự đánh giá

### 1. Hai action có payload giống hệt nhau có luôn là duplicate?

Không. Cùng payload có thể là hai intent hợp lệ ở các thời điểm/owner khác nhau. Cần xác định command ID, phạm vi nghiệp vụ và điều kiện domain.

### 2. `distinctUntilChanged` có ngăn A → B → A không?

Không. Nó bỏ các giá trị liền kề tương đương; sau B, một A mới vẫn được phát. Ngược lại, hai lần tải A liên tiếp do **nút Refresh** có thể bị loại nếu đặt operator sai nguồn.

### 3. `exhaustMap` đã đủ ngăn hai enrollment trùng?

Không. Nó chỉ bỏ input trong một inner đang active của **một subscription**. Khi inner complete, action sau vẫn chạy; nhiều instances/tabs/backend requests độc lập vẫn tồn tại.

### 4. Tại sao timeout POST không phải là rejected?

Vì client không biết server đã nhận/commit hay chưa. Cần trạng thái unknown và đối soát, hoặc retry an toàn bằng cùng key khi backend hỗ trợ.

### 5. Retry có được tạo commandId mới?

Nếu retry **cùng logical command**, không. Phải tái sử dụng ID và payload. Một business intent khác mới có ID mới.

### 6. Cùng key nhưng body khác thì sao?

Backend phải phát hiện fingerprint conflict; không tự coi body mới là retry đúng. Tùy hợp đồng có thể trả HTTP 409 với code rõ, không thực thi side effect mới.

### 7. Unique idempotency key và unique enrollment key khác nhau thế nào?

Unique idempotency key chống **xử lý lặp cùng command**; unique enrollment key chống **hai records vi phạm domain invariant**, kể cả do hai command IDs khác nhau.

### 8. `shareReplay` có bảo đảm POST exactly-once không?

Không. Nó có thể chia sẻ một Observable trong cùng process/source instance, nhưng không bảo vệ request từ tabs/instances khác, và không thực hiện server transaction hay domain constraint.

### 9. Sau khi idempotency key hết TTL, điều gì xảy ra?

Backend có thể không còn nhớ key cũ nên retry bị coi như request mới, tùy contract. Domain unique constraint và quy trình đối soát phải được thiết kế độc lập.

### 10. Khi backend đã commit nhưng email thông báo lỗi, có rollback enrollment không?

Không tự động. Email là external side effect; có thể cần transactional outbox/job retry với ID riêng. Business quyết định hủy hay giữ enrollment, không dựa vào việc gửi email thành công để suy rằng transaction database chưa commit.

## 43. Tài liệu tham khảo

- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged): loại giá trị liên tiếp theo comparator.
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime), [throttleTime](https://rxjs.dev/api/operators/throttleTime), [auditTime](https://rxjs.dev/api/operators/auditTime): điều khiển tần suất event.
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap), [switchMap](https://rxjs.dev/api/operators/switchMap), [concatMap](https://rxjs.dev/api/operators/concatMap): điều phối inner subscriptions.
- [NgRx — Actions](https://ngrx.io/guide/store/actions): action creators và nguồn sự kiện.
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers): pure state transitions và immutable updates.
- [NgRx — Effects](https://ngrx.io/guide/effects): quản lý side effects và phát API outcome actions.
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): derived state cho UI.
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): `withState`, `withMethods` và reactive methods.
- [Angular — HTTP Requests](https://angular.dev/guide/http/making-requests): `HttpClient` và error/cancellation.
- [Angular — HTTP Testing](https://angular.dev/guide/http/testing): `HttpTestingController` và mock responses.
- [Angular — Signals](https://angular.dev/guide/signals): reactive state và `computed`.
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html): phương thức HTTP, idempotent semantics và status codes.
- [OWASP — API Security Top 10](https://owasp.org/API-Security/): xác thực, ủy quyền và các biện pháp bảo vệ API; idempotency không thay authentication/rate limiting.

## Tổng kết

**Quản lý deduplication cho thao tác người dùng hoặc action lặp** là bài toán chọn **đúng identity và đúng ranh giới**. `distinctUntilChanged` lọc input giống nhau liên tiếp, `debounceTime` giảm request tìm kiếm, `exhaustMap` không nhận thêm công việc khi một inner đang chạy; chúng giúp quản lý stream nhưng **không thể tự bảo đảm POST chỉ tạo một side effect**. Với lệnh ghi dữ liệu, giữ `commandId` ổn định qua các lần retry, phân biệt `success/rejected/outcomeUnknown` và để **backend kiểm tra idempotency key bằng thao tác atomic**, đồng thời áp **unique constraint đúng domain**. Reducer bảo vệ state trước action stale; backend bảo vệ record trước request trùng; kiểm thử từng tầng xác nhận giới hạn của mỗi biện pháp. Khi client không nhận response, **đừng suy từ unsubscribe hoặc HTTP lỗi rằng transaction đã rollback**: hãy đối soát cùng lệnh và trả người dùng một trạng thái trung thực.
