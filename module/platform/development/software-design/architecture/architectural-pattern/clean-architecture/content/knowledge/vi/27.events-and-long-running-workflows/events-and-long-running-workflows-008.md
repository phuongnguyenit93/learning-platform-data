# Thiết kế hành động bù trừ và theo dõi trạng thái nhất quán cuối cùng

## 1. Khi một workflow không thể hoàn tất trong một transaction

Học viên đăng ký khóa học có thể đi qua nhiều hệ thống: giữ chỗ, thu tiền, xác nhận Enrollment và gửi biên nhận. Mỗi hệ thống có database và transaction riêng. Nếu giữ chỗ thành công nhưng thanh toán thất bại, ứng dụng cần giải phóng chỗ. Nếu đã thu tiền nhưng không thể xác nhận Enrollment, cần hoàn tiền và giải phóng chỗ.

Không thể mở một database transaction duy nhất xuyên suốt nhiều dịch vụ trong nhiều phút. Thay vào đó, workflow thực hiện các **local transaction** và dùng **hành động bù trừ (compensation)** để xử lý khi một bước sau thất bại. Trạng thái giữa các hệ thống có thể tạm thời chưa đồng nhất; mục tiêu là đưa quy trình đến một kết quả cuối cùng đã được định nghĩa và có thể quan sát.

Trong **Clean Architecture**, Application sở hữu điều phối workflow và trạng thái tiến trình; Domain định nghĩa các hành động nghiệp vụ hợp lệ; outbound adapter gọi payment/seat service và lưu trạng thái/outbox. Domain không gọi API hoàn tiền hoặc message broker trực tiếp.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt rollback transaction với compensation trong Saga.
2. Thiết kế kế hoạch bù trừ theo các bước đã thực sự hoàn tất.
3. Theo dõi trạng thái workflow bền vững qua nhiều local transaction.
4. Xử lý retry, duplicate event, timeout và kết quả chưa xác định.
5. Biết khi nào cần compensation, forward recovery hoặc can thiệp thủ công.
6. Công bố trạng thái nhất quán cuối cùng mà không hứa hẹn sai về tính nguyên tử.
7. Kiểm thử failure path, compensation và khả năng phục hồi sau crash.

## 2. Rollback và compensation là hai cơ chế khác nhau

| | Rollback | Compensation |
| --- | --- | --- |
| Phạm vi | Một transaction cục bộ | Một hoặc nhiều transaction đã commit |
| Thời điểm | Trước khi transaction kết thúc | Sau khi một hay nhiều bước đã thành công |
| Cơ chế | Database khôi phục thay đổi chưa commit | Thực hiện hành động nghiệp vụ mới để giảm/đảo tác động trước đó |
| Tính nguyên tử | Do transaction manager của database bảo đảm trong phạm vi transaction | Không nguyên tử toàn cục; có thể thất bại và phải retry |
| Ví dụ | Ghi Enrollment lỗi thì rollback insert | Đã thu tiền thì tạo giao dịch hoàn tiền |

Compensation không phải là “undo” hoàn hảo. Một khoản tiền đã capture có thể được hoàn lại bằng một giao dịch refund mới; lịch sử charge vẫn tồn tại. Một email đã gửi không thể thu hồi; có thể gửi thông báo đính chính. Một ghế đã giữ có thể được giải phóng, nhưng chỗ đó có thể đã được người khác đặt sau đó.

Vì vậy, thiết kế Saga phải xác định **ý nghĩa nghiệp vụ của việc bù trừ**, điều kiện thực hiện, khả năng thất bại và kết quả khi không thể khôi phục đầy đủ.

## 3. Ví dụ: đăng ký khóa học qua nhiều dịch vụ

Giả sử quy trình gồm:

1. Giữ một chỗ trong khóa học.
2. Thu tiền học phí.
3. Xác nhận Enrollment trong hệ thống học tập.
4. Gửi biên nhận.

Kế hoạch xử lý lỗi:

| Bước thất bại | Việc đã thành công | Hành động tiếp theo |
| --- | --- | --- |
| Giữ chỗ | Chưa có side effect trước đó | Từ chối đăng ký |
| Thu tiền | Đã giữ chỗ | Giải phóng chỗ |
| Xác nhận Enrollment | Đã giữ chỗ và thu tiền | Hoàn tiền, sau đó giải phóng chỗ |
| Gửi biên nhận | Enrollment đã xác nhận | Retry gửi biên nhận; không hủy đăng ký chỉ vì email lỗi |

Bảng này là **chính sách nghiệp vụ**, không phải quy tắc kỹ thuật áp dụng cho mọi hệ thống. Ví dụ, nếu sản phẩm cho phép ghi nợ rồi xác nhận sau, có thể chọn forward recovery thay vì refund. Hãy quyết định theo hợp đồng với người dùng, pháp lý và khả năng của các dịch vụ phụ thuộc.

### 3.1. Luồng thành công và luồng bù trừ

~~~mermaid
flowchart TD
  A["Bắt đầu Saga"] --> B["Giữ chỗ"]
  B -->|Thành công| C["Thu tiền"]
  B -->|Thất bại| R["REJECTED"]
  C -->|Thành công| D["Xác nhận Enrollment"]
  C -->|Thất bại| X["Giải phóng chỗ"]
  D -->|Thành công| E["COMPLETED"]
  D -->|Thất bại| F["Hoàn tiền"]
  F -->|Thành công| X
  F -->|Thất bại / hết retry| M["REQUIRES_ATTENTION"]
  X -->|Thành công| G["COMPENSATED"]
  X -->|Thất bại / hết retry| M
  E --> H["Gửi biên nhận theo retry riêng"]
~~~

Thông báo biên nhận là công việc hậu xử lý. Nếu nó thất bại, Enrollment vẫn có thể ở trạng thái COMPLETED; trạng thái thông báo được theo dõi riêng. Không đảo ngược một giao dịch hợp lệ chỉ vì một side effect không thiết yếu bị lỗi.

## 4. Saga và vị trí của nó trong Clean Architecture

**Saga** là một chuỗi local transaction, trong đó mỗi bước có kết quả và chính sách tiếp tục/bù trừ. Có hai cách điều phối thường gặp:

- **Orchestration:** một Process Manager/Saga Coordinator giữ trạng thái và phát command cho từng bước.
- **Choreography:** các participant phản ứng với event của nhau; không có coordinator trung tâm điều khiển mọi bước.

Với workflow có nhiều nhánh bù trừ, timeout và trạng thái cần hiển thị, orchestration thường dễ quan sát hơn. Choreography phù hợp với luồng đơn giản, ít nhánh; khi nhiều subscriber tự phát thêm event, quan hệ nhân quả có thể khó lần theo.

~~~mermaid
flowchart TB
  IN["HTTP / CLI / Message Adapter"]
  UC["Application Use Case"]
  SM["Registration Saga / Process Manager"]
  STORE["Workflow State + Inbox + Outbox"]
  WORKER["Command Dispatcher"]
  SEAT["Seat Service Adapter"]
  PAY["Payment Service Adapter"]
  ENR["Enrollment Repository"]
  IN --> UC
  UC --> SM
  SM --> STORE
  STORE --> WORKER
  WORKER --> SEAT
  WORKER --> PAY
  WORKER --> ENR
  SEAT --> STORE
  PAY --> STORE
  ENR --> STORE
~~~

Application định nghĩa port và state transition. Adapter triển khai persistence, broker, scheduler và API client. Mỗi service bên ngoài chỉ được gọi qua interface do phía trong sở hữu.

## 5. Mô hình trạng thái workflow bền vững

Không giữ tiến trình Saga chỉ trong memory của request hoặc worker. Process có thể restart, message có thể giao lại, và workflow có thể kéo dài nhiều giờ. Hãy lưu trạng thái đủ để tiếp tục từ điểm đã commit.

~~~ts
// src/application/registration-saga-state.ts
export type SagaStatus =
  | "RUNNING"
  | "COMPENSATING"
  | "COMPLETED"
  | "REJECTED"
  | "COMPENSATED"
  | "REQUIRES_ATTENTION";

export type StepStatus =
  | "PENDING"
  | "SUCCEEDED"
  | "FAILED"
  | "UNKNOWN"
  | "COMPENSATED";

export type StepRecord = Readonly<{
  status: StepStatus;
  attempts: number;
  idempotencyKey: string;
  externalReference?: string;
  lastErrorCode?: string;
  nextRetryAt?: string;
  updatedAt: string;
}>;

export type RegistrationSagaState = Readonly<{
  sagaId: string;
  enrollmentId: string;
  tenantId: string;
  status: SagaStatus;
  version: number;
  reserveSeat: StepRecord;
  capturePayment: StepRecord;
  confirmEnrollment: StepRecord;
  refundPayment: StepRecord;
  releaseSeat: StepRecord;
  failureCode?: string;
  createdAt: string;
  updatedAt: string;
}>;
~~~

Version hỗ trợ optimistic concurrency. Attempts, externalReference và lastErrorCode giúp worker tiếp tục/reconcile và vận hành điều tra. Không nhất thiết mọi dự án cần đúng các field trên; chọn theo khả năng phục hồi và audit cần thiết.

### 5.1. Ý nghĩa các trạng thái

| Trạng thái | Ý nghĩa |
| --- | --- |
| RUNNING | Các bước tiến đang được thực hiện |
| COMPENSATING | Mục tiêu ban đầu không thể tiếp tục; đang thực hiện các hành động bù trừ |
| COMPLETED | Kết quả nghiệp vụ chính đã hoàn tất |
| REJECTED | Bị từ chối trước khi có side effect cần bù trừ |
| COMPENSATED | Các side effect cần bù trừ đã được xử lý theo chính sách |
| REQUIRES_ATTENTION | Tự phục hồi đã hết giới hạn hoặc cần quyết định của con người |

Không dùng một cờ success duy nhất để đại diện cho cả workflow. COMPENSATED không có nghĩa là đăng ký thành công; nó có nghĩa hệ thống đã xử lý các tác động của một quy trình thất bại. Nếu refund đang chờ nhà cung cấp, workflow vẫn ở COMPENSATING chứ chưa được đánh dấu COMPENSATED.

## 6. Xác định compensation theo bước đã hoàn tất

Khi bước xác nhận Enrollment thất bại một cách chắc chắn, Saga biết:

- Chỗ đã được giữ.
- Tiền đã được capture.
- Enrollment chưa được xác nhận.

Vì vậy kế hoạch bù trừ là **refund trước, release seat sau**. Nếu refund chưa thành công, không nên giải phóng chỗ và báo quy trình đã được bù trừ hoàn tất; chính sách có thể yêu cầu giữ chỗ trong một khoảng thời gian hoặc chuyển sang xử lý thủ công.

~~~ts
// src/application/registration-saga-transitions.ts
import type { RegistrationSagaState } from "./registration-saga-state";

export type SagaCommand =
  | { type: "REFUND_PAYMENT"; sagaId: string; idempotencyKey: string }
  | { type: "RELEASE_SEAT"; sagaId: string; idempotencyKey: string };

export type Transition = Readonly<{
  state: RegistrationSagaState;
  commands: readonly SagaCommand[];
}>;

export function onEnrollmentConfirmationFailed(
  state: RegistrationSagaState,
  reason: string,
  now: string,
): Transition {
  if (
    state.status !== "RUNNING" ||
    state.confirmEnrollment.status !== "FAILED" ||
    state.capturePayment.status !== "SUCCEEDED" ||
    state.reserveSeat.status !== "SUCCEEDED"
  ) {
    return { state, commands: [] };
  }

  const next: RegistrationSagaState = {
    ...state,
    status: "COMPENSATING",
    failureCode: reason,
    refundPayment: {
      ...state.refundPayment,
      status: "PENDING",
      updatedAt: now,
    },
    version: state.version + 1,
    updatedAt: now,
  };

  return {
    state: next,
    commands: [{
      type: "REFUND_PAYMENT",
      sagaId: state.sagaId,
      idempotencyKey: state.refundPayment.idempotencyKey,
    }],
  };
}

export function onRefundSucceeded(
  state: RegistrationSagaState,
  now: string,
): Transition {
  if (
    state.status !== "COMPENSATING" ||
    state.reserveSeat.status !== "SUCCEEDED" ||
    state.capturePayment.status !== "SUCCEEDED" ||
    state.confirmEnrollment.status !== "FAILED" ||
    state.refundPayment.status !== "PENDING"
  ) {
    return { state, commands: [] };
  }

  const next: RegistrationSagaState = {
    ...state,
    refundPayment: {
      ...state.refundPayment,
      status: "SUCCEEDED",
      updatedAt: now,
    },
    releaseSeat: {
      ...state.releaseSeat,
      status: "PENDING",
      updatedAt: now,
    },
    version: state.version + 1,
    updatedAt: now,
  };

  return {
    state: next,
    commands: [{
      type: "RELEASE_SEAT",
      sagaId: state.sagaId,
      idempotencyKey: state.releaseSeat.idempotencyKey,
    }],
  };
}

export function onReleaseSeatSucceeded(
  state: RegistrationSagaState,
  now: string,
): Transition {
  if (
    state.status !== "COMPENSATING" ||
    state.refundPayment.status !== "SUCCEEDED" ||
    state.releaseSeat.status !== "PENDING"
  ) {
    return { state, commands: [] };
  }

  return {
    state: {
      ...state,
      status: "COMPENSATED",
      releaseSeat: {
        ...state.releaseSeat,
        status: "COMPENSATED",
        updatedAt: now,
      },
      version: state.version + 1,
      updatedAt: now,
    },
    commands: [],
  };
}
~~~

Đoạn code minh họa các transition thuần; thời gian được truyền vào để dễ kiểm thử và có thể lấy từ Clock của Application. Trong production, state transition phải kiểm tra version/step correlation khi lưu. Handler chỉ phát command tiếp theo khi trạng thái hiện tại đúng. Message cũ hoặc đến sai thứ tự không được tự ý làm workflow lùi trạng thái.

Sau khi release seat thành công, transition tiếp theo đánh dấu releaseSeat = COMPENSATED và status = COMPENSATED. Nếu release thất bại tạm thời, vẫn giữ COMPENSATING, tăng attempt và lên lịch retry.

Mỗi lần thử bù trừ cần lưu attempt, error code và nextRetryAt. Dùng exponential backoff có jitter và một deadline nghiệp vụ; không retry vô hạn. Khi hết retry hoặc quá deadline, chuyển REQUIRES_ATTENTION, giữ lại step đang lỗi và tạo cảnh báo/case cho nhân viên. Việc nhân viên xử lý tiếp phải là thao tác có audit; chỉ đóng Saga sau khi đối chiếu trạng thái thật ở provider và hệ thống nội bộ.

## 7. Compensation phải có tính idempotent

Command bù trừ có thể được giao nhiều lần do timeout, crash hoặc broker redelivery. Mỗi thao tác cần một idempotency key ổn định, ví dụ:

- saga-123:reserve-seat
- saga-123:capture-payment
- saga-123:refund-payment
- saga-123:release-seat

Không tạo idempotency key mới cho mỗi lần retry cùng một thao tác. Payment provider và seat service cần lưu kết quả theo key hoặc cung cấp API tra cứu để lần gọi lại không tạo refund/release trùng.

### 7.1. Compensation là hành động nghiệp vụ mới

| Forward action | Compensation có thể có | Giới hạn |
| --- | --- | --- |
| Giữ chỗ | Giải phóng chỗ | Chỗ có thể đã hết hạn hoặc được phân bổ lại |
| Capture payment | Refund payment | Refund có thể pending, thất bại hoặc cần xử lý ngân hàng |
| Tạo Enrollment | Hủy Enrollment | Có thể cần lưu lịch sử, không xóa bản ghi |
| Gửi email | Không thể thu hồi email | Gửi thông báo đính chính nếu cần |
| Cấp quyền truy cập | Thu hồi quyền | Người dùng có thể đã truy cập dữ liệu trước khi thu hồi |

Không giả định mỗi bước đều có phép đảo ngược. Với hành động không thể bù trừ, cần chọn một trong các phương án:

- **Forward recovery:** tiếp tục hoàn tất quy trình theo một đường đi hợp lệ khác.
- **Compensating communication:** gửi thông báo đính chính hoặc hướng dẫn.
- **Manual intervention:** tạo công việc cho nhân viên xử lý.
- **Business acceptance:** ghi nhận tác động không thể đảo ngược và áp dụng chính sách đã công bố.

## 8. Xử lý timeout và kết quả chưa xác định

Timeout không đồng nghĩa thao tác thất bại. Ví dụ worker gọi payment provider để capture tiền, provider đã capture thành công nhưng phản hồi bị mất. Nếu Saga coi timeout là thất bại rồi gửi refund, nó có thể hoàn tiền cho một giao dịch mà state nội bộ chưa ghi nhận; nếu retry capture với key mới, có thể thu tiền hai lần.

Quy trình an toàn:

1. Gọi provider với idempotency key ổn định.
2. Nếu timeout, đánh dấu step là UNKNOWN; chưa được coi là FAILED.
3. Query provider theo idempotency key hoặc external reference.
4. Nếu provider xác nhận đã thành công, ghi nhận SUCCEEDED và tiếp tục.
5. Nếu provider xác nhận chưa thực hiện, retry cùng key theo policy.
6. Nếu vẫn không xác định được, giữ workflow chờ hoặc chuyển REQUIRES_ATTENTION; không tự suy đoán kết quả.

Đặc biệt với compensation, phải tra cứu kết quả trước khi gửi lại nếu provider không bảo đảm idempotency. Một refund đã thành công nhưng phản hồi bị mất không được tạo thành refund thứ hai.

## 9. Lưu state và command trong cùng local transaction

Một transition thường vừa cập nhật workflow state, vừa cần phát command tiếp theo. Nếu cập nhật state thành công nhưng process crash trước khi publish command, Saga bị kẹt. Nếu publish command trước khi lưu state, worker có thể xử lý command khi Saga chưa ghi nhận bước đó.

Hãy ghi **workflow state + outbox command + inbox receipt** trong cùng local transaction:

~~~mermaid
sequenceDiagram
  participant B as Broker
  participant H as Result Handler
  participant DB as Local Database
  participant O as Outbox Dispatcher
  B->>H: PaymentRefunded(eventId)
  H->>DB: Begin transaction
  H->>DB: Check inbox / deduplicate
  H->>DB: Update Saga state
  H->>DB: Insert ReleaseSeat command into outbox
  H->>DB: Record inbox eventId
  H->>DB: Commit
  O->>DB: Claim pending command
  O->>B: Publish ReleaseSeat
~~~

Các bước:

1. Kiểm tra eventId đã được xử lý chưa.
2. Tải Saga state và kiểm tra step/version hiện tại.
3. Tính transition và command tiếp theo.
4. Lưu state có optimistic concurrency.
5. Ghi command vào outbox và inbox receipt trong cùng transaction.
6. Commit; dispatcher giao command theo at-least-once.

Nếu transaction rollback, cả state transition, inbox receipt và command đều không được commit. Nếu publish bị lặp, worker nhận lại cùng command ID/idempotency key và xử lý an toàn.

Việc kiểm tra inbox phải chống race condition. Một cặp worker có thể cùng đọc thấy event chưa tồn tại rồi cùng xử lý. Dùng unique constraint trên (consumerId, eventId) và thao tác insert/claim nguyên tử trong transaction; nếu insert bị conflict thì coi event là duplicate. Không thực hiện check-then-insert tách rời transaction.

Khi lưu state, dùng compare-and-swap theo version. Nếu expected version không còn khớp, rollback transaction, tải state mới và đánh giá lại event; không ghi đè transition của worker khác.

## 10. Theo dõi trạng thái nhất quán cuối cùng

Người dùng và nhân viên vận hành cần biết workflow đang ở đâu. Đừng chỉ trả HTTP 202 rồi để client đoán. Cung cấp một trạng thái có ý nghĩa và được cập nhật từ state bền vững.

~~~ts
export type RegistrationProgress = Readonly<{
  sagaId: string;
  enrollmentId: string;
  status:
    | "PROCESSING"
    | "COMPLETED"
    | "REJECTED"
    | "COMPENSATING"
    | "COMPENSATED"
    | "REQUIRES_ATTENTION";
  currentStep?: string;
  lastUpdatedAt: string;
  nextRetryAt?: string;
  publicMessageCode: string;
}>;
~~~

Mapping trạng thái nội bộ sang trạng thái công khai:

| Trạng thái nội bộ | Hiển thị cho người dùng | Hành động |
| --- | --- | --- |
| RUNNING | Đang xử lý đăng ký | Có thể tải lại trạng thái |
| COMPLETED | Đăng ký thành công | Hiển thị Enrollment |
| REJECTED | Không thể đăng ký | Hiển thị lý do nghiệp vụ an toàn |
| COMPENSATING | Đang xử lý giao dịch liên quan | Không yêu cầu gửi lại command |
| COMPENSATED | Đăng ký không hoàn tất; các bước bù trừ đã xử lý | Hiển thị kết quả và hướng dẫn |
| REQUIRES_ATTENTION | Cần bộ phận hỗ trợ xử lý | Cung cấp mã tham chiếu |

currentStep, error code nội bộ, provider reference và retry detail có thể nhạy cảm; public API chỉ nên trả các field đã được cho phép. Nhân viên vận hành có thể có một projection riêng với thông tin chẩn đoán và audit.

### 10.1. Nhất quán cuối cùng không có nghĩa là nhất quán tức thì

Trong thời gian Saga chạy, Seat Service có thể đã giữ chỗ trong khi Enrollment Service chưa xác nhận. Đây là trạng thái trung gian được chấp nhận nếu nghiệp vụ đã định nghĩa rõ:

- Những trạng thái trung gian nào được phép tồn tại?
- Mỗi reservation có TTL bao lâu?
- Người dùng nhìn thấy “đang xử lý” trong bao lâu?
- Khi nào workflow retry, bù trừ hoặc chuyển nhân viên?
- Điều kiện nào cho phép công bố COMPLETED hoặc COMPENSATED?

Đừng trả “thành công” chỉ vì command đã được gửi. Chỉ công bố COMPLETED khi bước nghiệp vụ cuối cùng đã được xác nhận và state đã commit.

Nhất quán cuối cùng không tự xuất hiện chỉ vì dùng Saga. Nó phụ thuộc vào việc message được giao lại, provider có thể tra cứu/idempotent, compensation có thể hoàn tất hoặc có quy trình can thiệp thủ công, và các invariant được giữ trong suốt thời gian chờ. Hãy nêu rõ giới hạn thời gian và kết quả nếu một dependency không bao giờ phục hồi.

### 10.2. Theo dõi và cảnh báo

Theo dõi các chỉ số:

- Số Saga theo từng status và tuổi của workflow.
- Số bước retry, số compensation thất bại và số workflow REQUIRES_ATTENTION.
- Tuổi outbox pending và độ trễ từ event đến transition.
- Tỷ lệ timeout/unknown outcome theo dependency.
- Thời gian trung bình từ bắt đầu đến COMPLETED/COMPENSATED.

Mỗi log/event vận hành nên có sagaId, correlationId, step, attempt và error code đã chuẩn hóa. Không ghi token, dữ liệu thanh toán nhạy cảm hoặc toàn bộ payload cá nhân.

## 11. Khi nào bù trừ, khi nào forward recovery?

| Tình huống | Hướng xử lý thường phù hợp |
| --- | --- |
| Payment thất bại sau khi giữ chỗ | Release seat |
| Enrollment confirmation thất bại sau capture | Refund rồi release seat, theo chính sách |
| Email provider tạm lỗi sau khi Enrollment hoàn tất | Retry email riêng |
| Refund provider timeout, chưa rõ kết quả | Reconcile theo idempotency key trước |
| Refund bị từ chối vĩnh viễn | REQUIRES_ATTENTION và xử lý thủ công/forward recovery |
| Một bước không thể đảo ngược đã xảy ra | Đánh giá compensating communication hoặc business recovery |

Compensation không phải phản ứng mặc định cho mọi lỗi kỹ thuật. Nếu một dependency tạm ngừng nhưng trạng thái vẫn có thể tiếp tục an toàn, retry/forward recovery có thể phù hợp hơn. Ngược lại, nếu điều kiện nghiệp vụ không thể đạt được nữa, tiếp tục chạy các bước tiến có thể làm tăng side effect không mong muốn.

## 12. Kiểm thử Saga và compensation

Kiểm thử phải bao phủ cả đường thành công, lỗi ở từng bước, duplicate delivery, timeout chưa rõ kết quả và lỗi ngay trong compensation.

| Loại test | Điều cần xác nhận |
| --- | --- |
| State transition unit | Mỗi event hợp lệ tạo state/command đúng; event sai trạng thái không tạo side effect |
| Compensation unit | Chỉ bù trừ các bước đã thành công và theo đúng thứ tự |
| Idempotency test | Retry command không capture/refund/release hai lần |
| Workflow integration | State và outbox command cùng commit hoặc cùng rollback |
| Recovery test | Restart worker tiếp tục từ state đã lưu |
| Unknown outcome test | Timeout dẫn đến reconciliation, không tự kết luận thất bại |
| Operational test | Retry hết hạn chuyển đúng REQUIRES_ATTENTION và có audit |

### 12.1. Unit test: refund trước, release seat sau

~~~ts
import { it, expect } from "vitest";
import {
  onEnrollmentConfirmationFailed,
  onRefundSucceeded,
  onReleaseSeatSucceeded,
} from "../src/application/registration-saga-transitions";
import type {
  RegistrationSagaState,
  SagaStatus,
  StepRecord,
  StepStatus,
} from "../src/application/registration-saga-state";

function makeSagaState(overrides: {
  status?: SagaStatus;
  reserveSeat?: StepStatus;
  capturePayment?: StepStatus;
  confirmEnrollment?: StepStatus;
  refundPayment?: StepStatus;
  releaseSeat?: StepStatus;
} = {}): RegistrationSagaState {
  const now = "2026-12-10T10:00:00.000Z";
  const step = (name: string, status: StepStatus = "PENDING"): StepRecord => ({
    status,
    attempts: status === "SUCCEEDED" ? 1 : 0,
    idempotencyKey: "saga-123:" + name,
    updatedAt: now,
  });
  return {
    sagaId: "saga-123",
    enrollmentId: "enr-123",
    tenantId: "school-1",
    status: overrides.status ?? "RUNNING",
    version: 4,
    reserveSeat: step("reserve-seat", overrides.reserveSeat ?? "PENDING"),
    capturePayment: step("capture-payment", overrides.capturePayment ?? "PENDING"),
    confirmEnrollment: step("confirm-enrollment", overrides.confirmEnrollment ?? "PENDING"),
    refundPayment: step("refund-payment", overrides.refundPayment ?? "PENDING"),
    releaseSeat: step("release-seat", overrides.releaseSeat ?? "PENDING"),
    createdAt: now,
    updatedAt: now,
  };
}

it("yêu cầu refund trước khi giải phóng chỗ", () => {
  const state = makeSagaState({
    status: "RUNNING",
    reserveSeat: "SUCCEEDED",
    capturePayment: "SUCCEEDED",
    confirmEnrollment: "FAILED",
  });

  const first = onEnrollmentConfirmationFailed(
    state,
    "ENROLLMENT_CONFIRMATION_FAILED",
    "2026-12-10T10:00:00.000Z",
  );

  expect(first.state.status).toBe("COMPENSATING");
  expect(first.commands.map((command) => command.type))
    .toEqual(["REFUND_PAYMENT"]);

  const second = onRefundSucceeded(
    first.state,
    "2026-12-10T10:01:00.000Z",
  );
  expect(second.state.refundPayment.status).toBe("SUCCEEDED");
  expect(second.commands.map((command) => command.type))
    .toEqual(["RELEASE_SEAT"]);
});
~~~

makeSagaState là fixture test tạo các StepRecord với idempotency key cố định. Test này kiểm tra thứ tự transition; cần thêm test cho trạng thái sai, duplicate result và release seat thất bại.

### 12.2. Unit test: duplicate result không phát command mới

~~~ts
it("không phát lại compensation khi refund đã thành công", () => {
  const state = makeSagaState({
    status: "COMPENSATING",
    reserveSeat: "SUCCEEDED",
    capturePayment: "SUCCEEDED",
    confirmEnrollment: "FAILED",
    refundPayment: "SUCCEEDED",
  });

  const result = onRefundSucceeded(state, "2026-12-10T10:01:00.000Z");
  expect(result.commands).toEqual([]);
  expect(result.state).toBe(state);
});

it("chỉ đánh dấu COMPENSATED sau khi refund và release seat thành công", () => {
  const state = makeSagaState({
    status: "COMPENSATING",
    reserveSeat: "SUCCEEDED",
    capturePayment: "SUCCEEDED",
    confirmEnrollment: "FAILED",
    refundPayment: "SUCCEEDED",
    releaseSeat: "PENDING",
  });

  const result = onReleaseSeatSucceeded(
    state,
    "2026-12-10T10:02:00.000Z",
  );
  expect(result.state.status).toBe("COMPENSATED");
  expect(result.state.releaseSeat.status).toBe("COMPENSATED");
  expect(result.commands).toEqual([]);
});
~~~

Trong implementation, handler nên deduplicate theo eventId trong inbox và kiểm tra step state. Kiểm tra trạng thái là lớp bảo vệ bổ sung nếu cùng một kết quả đến với messageId khác.

### 12.3. Integration test: atomic state và outbox

Với database thật:

1. Bắt đầu transaction xử lý PaymentRefunded.
2. Cập nhật refundPayment thành SUCCEEDED.
3. Ghi command ReleaseSeat vào outbox.
4. Cố ý làm bước lưu inbox thất bại.
5. Xác nhận cả state update và outbox command đều rollback.
6. Gửi lại event; xác nhận transition được thực hiện một lần và command được lưu.

### 12.4. Recovery test: crash sau khi provider đã xử lý

Giả lập payment provider đã capture nhưng worker crash trước khi ghi nhận kết quả. Khi worker chạy lại:

- Gửi lại cùng idempotency key hoặc query provider.
- Nhận đúng external transaction reference cũ.
- Ghi step thành SUCCEEDED một lần.
- Chỉ phát command tiếp theo theo state đã lưu.

Không chỉ mock provider trả success ngay; test cần mô phỏng timeout sau side effect để xác nhận logic reconciliation.

## 13. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi compensation là rollback toàn cục | Giả định sai về tính nguyên tử | Xem compensation là giao dịch nghiệp vụ mới |
| Bù trừ mọi bước kể cả bước chưa thành công | Tạo side effect không cần thiết | Dựa trên step state đã xác nhận |
| Retry với idempotency key mới | Capture/refund/release trùng | Key ổn định theo Saga và operation |
| Timeout được coi là thất bại chắc chắn | Bù trừ sai hoặc tạo giao dịch trùng | Reconcile trạng thái provider |
| Không lưu Saga state | Crash làm mất tiến trình | Persist state, inbox và outbox |
| Chỉ ghi state rồi publish command ngoài transaction | Saga có thể bị kẹt | State + outbox trong cùng local transaction |
| Báo COMPENSATED ngay khi bắt đầu refund | Trạng thái công khai sai | Chỉ terminal sau khi mọi compensation cần thiết hoàn tất |
| Compensation lỗi thì bỏ qua | Tác động dang dở không ai xử lý | Retry có giới hạn, alert và manual recovery |
| Hủy Enrollment vì gửi email lỗi | Bù trừ sai phạm vi | Theo dõi notification riêng |
| Công bố COMPLETED khi mới enqueue command | Người dùng thấy thành công quá sớm | Chờ kết quả bước nghiệp vụ cuối cùng |

## 14. Checklist review

- [ ] Mỗi bước forward có local transaction và kết quả được ghi bền vững.
- [ ] Compensation được định nghĩa theo ý nghĩa nghiệp vụ, không giả định là inverse hoàn hảo.
- [ ] Chỉ bù trừ các bước đã được xác nhận thành công.
- [ ] Thứ tự bù trừ và điều kiện dừng được ghi rõ.
- [ ] Bước không thể bù trừ có forward recovery/manual policy.
- [ ] Saga state, inbox receipt và command outbox được lưu nguyên tử.
- [ ] Mỗi operation có idempotency key ổn định qua retry.
- [ ] Timeout/unknown outcome được reconcile trước khi quyết định bù trừ.
- [ ] State transition kiểm tra version, step và event correlation.
- [ ] Retry có backoff, giới hạn, deadline và dead-letter/manual handling.
- [ ] COMPLETED/COMPENSATED chỉ được công bố sau khi điều kiện terminal thực sự đạt.
- [ ] Notification không thiết yếu có trạng thái và retry riêng.
- [ ] Có audit, correlation ID, metric và cảnh báo workflow quá hạn.
- [ ] Unit, integration và recovery tests bao phủ compensation failure và crash.

## 15. Bài tập thực hành

Một nền tảng khóa học có quy trình: giữ chỗ → thu tiền → xác nhận Enrollment → gửi biên nhận. Hiện tại code chỉ gọi tuần tự bốn API; nếu bước thứ ba lỗi, hệ thống trả HTTP 500 nhưng không lưu bước trước đã thành công.

**Yêu cầu:**

1. Thiết kế Saga state với status tổng thể và trạng thái từng bước.
2. Viết forward flow và compensation plan cho lỗi ở bước thu tiền và xác nhận Enrollment.
3. Giải thích vì sao email thất bại không nhất thiết phải hủy Enrollment.
4. Thiết kế idempotency key cho capture, refund và release seat.
5. Xử lý trường hợp payment provider timeout sau khi đã capture.
6. Thiết kế state + inbox + outbox transaction cho mỗi kết quả bước.
7. Định nghĩa public status API cho PROCESSING, COMPLETED, COMPENSATING, COMPENSATED và REQUIRES_ATTENTION.
8. Viết unit tests cho thứ tự compensation và duplicate result.
9. Viết integration/recovery tests cho rollback state/outbox và crash sau external side effect.
10. Xác định metric, alert và quy trình nhân viên xử lý refund không thể hoàn tất.

**Gợi ý tự đánh giá:** hệ thống phải biết bước nào đã xảy ra trước khi bù trừ. Một timeout có thể che giấu thành công; phải reconcile trước khi retry hoặc refund. Trạng thái nhất quán cuối cùng chỉ được công bố khi các điều kiện nghiệp vụ đã đạt, còn workflow cần hỗ trợ phải được hiển thị rõ.

## 16. Tổng kết

**Compensation là hành động nghiệp vụ mới để xử lý tác động của các bước đã commit; nó không phải rollback nguyên tử trên nhiều dịch vụ.** Saga cần lưu trạng thái từng bước, kế hoạch bù trừ, idempotency key và kết quả retry để có thể tiếp tục sau crash.

Nhất quán cuối cùng đạt được khi workflow đi đến kết quả nghiệp vụ đã định nghĩa: COMPLETED, REJECTED hoặc COMPENSATED; nếu không thể tự phục hồi, trạng thái phải thể hiện REQUIRES_ATTENTION. Với state machine bền vững, state/outbox/inbox transaction, reconciliation cho kết quả chưa xác định và test failure path, Application có thể điều phối workflow dài hạn mà vẫn giữ **Dependency Rule** của Clean Architecture.
