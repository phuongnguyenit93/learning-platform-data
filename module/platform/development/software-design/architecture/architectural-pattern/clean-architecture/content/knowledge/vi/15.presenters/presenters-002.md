# Phân biệt output model với view model và response DTO

Trong Clean Architecture, một Use Case có thể trả kết quả **“học viên đang ghi danh khóa học X, đã hoàn thành 3/8 bài học và đóng học phí Y”**. Nhưng kết quả đó không nhất thiết phải giống dữ liệu mà giao diện web hiển thị hoặc JSON mà HTTP API công bố.

Ba khái niệm dễ bị gộp nhầm là:

- **Output Model (mô hình đầu ra của Use Case):** diễn đạt kết quả của mục tiêu ứng dụng bằng ngôn ngữ ổn định đối với nghiệp vụ.
- **View Model (mô hình dành cho hiển thị):** chuẩn bị dữ liệu để một màn hình hoặc thành phần UI sử dụng dễ dàng, gồm nhãn, định dạng, trạng thái hiển thị và thông tin hỗ trợ truy cập.
- **Response DTO (đối tượng truyền dữ liệu phản hồi):** hình dạng dữ liệu được công bố qua một giao thức hoặc hợp đồng bên ngoài, ví dụ JSON của REST API phiên bản 1.

**Chúng có thể mang cùng thông tin nhưng thuộc các trách nhiệm khác nhau.** Nhầm lẫn sẽ khiến Use Case phải biết HTTP status, locale, CSS hoặc SDK UI; hoặc khiến API vô tình thay đổi mỗi khi thiết kế màn hình thay đổi.

Bài thuộc chương **Presenter**, trong module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Mục tiêu chung của module là vận dụng Clean Architecture theo **Dependency Rule** để tách Entity và Use Case khỏi UI, cơ sở dữ liệu và framework; thiết kế boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi hơn.

**Mục tiêu bài học:** xác định quyền sở hữu và nhiệm vụ của từng mô hình; thiết kế Presenter không làm rò thông tin trình bày vào lõi; chọn cách chuyển đổi dữ liệu đúng boundary; kiểm thử giao diện dữ liệu và đánh giá khi nào cần tách hoặc có thể dùng chung kiểu.

## 1. Ba loại mô hình, ba câu hỏi khác nhau

| Mô hình | Câu hỏi nó trả lời | Thường được sở hữu bởi | Ví dụ |
| --- | --- | --- | --- |
| **Use Case Output Model** | “Use Case vừa đạt kết quả gì, với những dữ liệu nào cần công bố cho bên gọi?” | Application | `status: "ACTIVE"`, `completedLessons: 3`, `feeMinorUnits: 450000` |
| **View Model** | “Màn hình cần gì để hiển thị và tương tác đúng?” | Presenter/UI adapter | `statusText: "Đang học"`, `progressText: "3/8 bài học"`, `showCancelButton: true` |
| **Response DTO** | “API hoặc giao thức công bố cấu trúc và định dạng nào cho consumer?” | HTTP/GraphQL/message output adapter | `status: "active"`, `enrolledAt: "2026-01-01T00:00:00.000Z"` |
| **Domain Model** *(để đối chiếu)* | “Trạng thái nào hợp lệ và quy tắc nào chi phối vòng đời?” | Domain | Entity `Enrollment`, phương thức `canCancel()` |
| **Request DTO / Use Case Input** *(để đối chiếu)* | “Đầu vào từ giao thức là gì; Use Case cần gì để thực hiện mục tiêu?” | Input adapter / application | `req.params.id` → `GetEnrollmentInput.enrollmentId` |

Nếu cả ba lớp cùng dùng `string` hoặc cùng có `enrollmentId`, chúng vẫn có **lý do thay đổi** khác nhau:

- Nghiệp vụ bổ sung trạng thái tạm khóa → Domain hoặc Output Model có thể phải đổi.
- Nhà thiết kế UI muốn hiển thị nhãn “Đang tham gia” thay cho “Đang học” → View Model hoặc từ điển ngôn ngữ đổi.
- API v2 đổi `enrolledAt` thành `enrollmentDateTime` → Response DTO của v2 đổi, không buộc Use Case đổi.
- Database đổi cột thời điểm → Persistence adapter đổi, không buộc cả ba đầu ra đổi.

**Nguyên tắc:** mô hình dữ liệu nên thay đổi cùng với **trách nhiệm mà nó phục vụ**, không bị kéo theo những thay đổi ở vòng ngoài không liên quan.

## 2. Phân biệt thông qua sơ đồ ranh giới

~~~mermaid
flowchart LR
    IN["HTTP / CLI / UI Input Adapter"] --> UC["GetEnrollmentSummary<br/>Use Case"]
    UC --> DOM["Enrollment Entity<br/>Domain Model"]
    UC --> OUT["EnrollmentSummaryOutput<br/>Application"]
    OUT --> WEB["Web Presenter"]
    OUT --> API["HTTP Presenter"]
    WEB --> VM["ReceiptViewModel<br/>UI-ready"]
    API --> DTO["EnrollmentResponseDto<br/>API contract"]
    VM --> UI["Screen / Component"]
    DTO --> CLIENT["REST Client"]
~~~

Sơ đồ thể hiện **đường chuyển dữ liệu**. Để bảo vệ Dependency Rule:

- Use Case và Domain **không import** `ReceiptViewModel`, `EnrollmentResponseDto`, HTML/CSS, HTTP framework hay locale formatter.
- Web Presenter và HTTP Presenter ở vòng ngoài **được phép biết** kiểu output của application.
- Một màn hình có thể dùng trực tiếp View Model; REST API gửi Response DTO qua một serializer phù hợp.
- Use Case có thể được gọi từ hai adapter mà không phải có hai cách diễn giải quy tắc ghi danh.

**Presenter** không nhất thiết là một lớp có tên `Presenter`. Nó có thể là một hàm mapper, một lớp chuyển đổi hoặc đối tượng triển khai output boundary. Nhiệm vụ là **chuyển kết quả ứng dụng sang hình thức mà một consumer cần**.

## 3. Output Model: ngôn ngữ của một kết quả ứng dụng

Use Case Output Model thường diễn đạt:

1. Mục tiêu đã thành công hay bị từ chối như thế nào.
2. Những thông tin bên gọi cần để tiếp tục quy trình hoặc trình bày.
3. Các dữ liệu giữ được ý nghĩa khi thay HTTP bằng CLI, mobile hoặc một entry point khác.
4. Không chứa thông tin không được phép công bố cho tác nhân đang gọi.

Ví dụ:

~~~typescript
// application/GetEnrollmentSummary.ts
export type EnrollmentSummaryOutput = Readonly<{
  enrollmentId: string;
  courseId: string;
  courseTitle: string;
  status: "ACTIVE" | "CANCELLED";
  completedLessons: number;
  totalLessons: number;
  feeMinorUnits: number;
  feeCurrency: "VND" | "USD";
  enrolledAtEpochMs: number;
  allowedActions: ReadonlyArray<"CANCEL">;
}>;

export type GetEnrollmentSummaryResult =
  | Readonly<{ kind: "SUCCESS"; output: EnrollmentSummaryOutput }>
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "FORBIDDEN" }>
  | Readonly<{ kind: "INVALID_INPUT" }>;
~~~

`feeMinorUnits` là số tiền theo đơn vị nhỏ nhất đã thống nhất, không phải chuỗi đã định dạng. `enrolledAtEpochMs` là thời điểm tính từ Unix epoch (milliseconds), không phải dòng chữ ngày giờ theo ngôn ngữ người dùng. `status` là trạng thái miền mà tác vụ cần phân biệt, không phải tên màu sắc hoặc biểu tượng.

**Một output có thể có lỗi thay vì dữ liệu thành công.** Trong ví dụ, `GetEnrollmentSummaryResult` là kết quả của tác vụ, còn `EnrollmentSummaryOutput` là phần dữ liệu khi thành công. Phân biệt này giúp presenter ánh xạ lỗi thành thông báo UI hoặc HTTP status mà không buộc Use Case trả mã 404 hay chuỗi “Không tìm thấy”.

### Những thứ không nên xuất hiện trong Output Model

~~~typescript
// PHẢN VÍ DỤ: output application chứa chi tiết presentation/transport.
type BadEnrollmentOutput = {
  html: string;
  cssClass: "text-green-500" | "text-red-500";
  toastMessageVi: string;
  httpStatusCode: number;
  expressResponse: unknown;
  prismaEnrollment: unknown;
};
~~~

Những trường này có các lý do thay đổi không thuộc nhiệm vụ nghiệp vụ: thiết kế CSS, ngôn ngữ, framework và database. Chúng nên ở adapter nếu thực sự cần.

**Không có nghĩa output phải cực kỳ tối giản.** Nếu nhiều consumer đều cần thông tin tiến độ hoặc được phép hủy, output có thể công bố dữ liệu đó theo hợp đồng ứng dụng rõ ràng. Nhưng nó không nên quy định cách vẽ một nút hoặc định dạng tiền.

## 4. View Model: dữ liệu đã chuẩn bị cho một màn hình

View Model trả lời: **“Component cần dữ liệu hiển thị nào, với trạng thái trình bày nào, để render mà không phải biết nghiệp vụ hoặc format phức tạp?”**

Ví dụ một màn hình chi tiết ghi danh có thể cần:

~~~typescript
// adapters/web/ReceiptViewModel.ts
export type ReceiptViewModel = Readonly<{
  heading: string;
  statusText: string;
  statusTone: "positive" | "muted";
  progressText: string;
  progressPercent: number;
  progressAriaLabel: string;
  feeText: string;
  enrolledAtText: string;
  showCancelButton: boolean;
  cancelButtonLabel: string;
}>;
~~~

Đây là **mô hình phục vụ màn hình**, không phải mô hình để tính quy tắc ghi danh. Một số trường được phái sinh chỉ để trình bày:

- `progressText`: “3/8 bài học”.
- `progressPercent`: 37.5 để đưa vào progress bar, nếu tổng lớn hơn 0.
- `statusTone`: nhóm ý nghĩa thị giác “positive/muted”; UI quyết định màu thực tế.
- `feeText`: giá tiền đã định dạng theo locale và currency.
- `enrolledAtText`: ngày giờ theo múi giờ của người xem.
- `progressAriaLabel`: chuỗi hỗ trợ accessibility cho progress bar.

**View Model không phải một Entity mới.** Nó không cần lưu trạng thái nghiệp vụ, tạo transaction hay tự quyết định ghi danh có được hủy. Thông tin `showCancelButton` chỉ phản ánh **quyền/hành động được Use Case công bố**; server phải kiểm tra lại điều kiện và quyền khi nhận lệnh hủy thật.

### View Model khác UI component

Một View Model là **dữ liệu hoặc state dành cho hiển thị**. Component thực hiện render và xử lý tương tác. View Model có thể giúp component không phải lặp lại:

~~~typescript
// Ví dụ concept:
const heading = viewModel.heading;
const statusLabel = viewModel.statusText;
const canShowCancel = viewModel.showCancelButton;
~~~

Không bắt buộc View Model có cấu trúc cụ thể hoặc dùng framework MVVM. Trong React, Vue, Angular, server-side template hoặc CLI TUI, nó vẫn là một mô hình dữ liệu trình bày.

## 5. Response DTO: hợp đồng mà client bên ngoài nhìn thấy

Response DTO thuộc **giao thức và phiên bản API**. Nó được thiết kế cho consumer bên ngoài, không nhất thiết cho một màn hình cụ thể.

Ví dụ HTTP API v1 có hợp đồng:

~~~json
{
  "enrollmentId": "enr-42",
  "course": {
    "id": "course-arch",
    "title": "Clean Architecture"
  },
  "state": "active",
  "progress": {
    "completed": 3,
    "total": 8
  },
  "fee": {
    "amountMinor": 450000,
    "currency": "VND"
  },
  "enrolledAt": "2026-01-01T00:00:00.000Z",
  "allowedActions": ["cancel"]
}
~~~

Hợp đồng này có những quyết định thuộc API:

- `state` là chữ thường thay vì enum chữ hoa của domain.
- Trường `course` là object lồng nhau thay vì hai field top-level.
- `enrolledAt` ở dạng ISO 8601 UTC, không phải ngày giờ theo locale.
- `fee` truyền số nguyên minor units và currency, không truyền chuỗi “450.000 ₫”.
- `allowedActions` thể hiện khả năng ứng dụng đã xác định, không chỉ trang trí cho một nút cụ thể.

**Response DTO có thể được nhiều loại client tiêu thụ.** Mobile muốn hiển thị ngày theo tiếng Việt, web tiếng Anh muốn hiện giờ theo múi giờ khác; cùng một Response DTO có thể đủ cho cả hai vì nó giữ thông tin trung lập ở cấp hợp đồng API.

Một API khác, ví dụ BFF (*Backend for Frontend*), có thể chủ động gửi dữ liệu đã chuẩn bị theo một màn hình cụ thể. Trong trường hợp đó, Response DTO và View Model có thể trùng cấu trúc. Quyết định dựa trên phạm vi consumer và cam kết version, không phải quy tắc bắt buộc hai lớp phải khác nhau.

## 6. Ví dụ xuyên suốt: xem một lượt ghi danh

Ta xây dựng luồng đọc **GetEnrollmentSummary**. Người dùng đã đăng nhập muốn xem thông tin ghi danh của chính mình. Quy tắc đơn giản trong ví dụ:

- Chỉ người học sở hữu Enrollment mới được xem.
- Enrollment có trạng thái ACTIVE hoặc CANCELLED.
- Tiến độ không âm, và không vượt tổng số bài học.
- Người học chỉ có thể yêu cầu hủy khi Enrollment còn ACTIVE.
- Kết quả ứng dụng không chứa dữ liệu cá nhân dư thừa.
- Màn hình web có thể định dạng theo ngôn ngữ/múi giờ; REST API trả hợp đồng ổn định theo version.

~~~mermaid
sequenceDiagram
    participant Client
    participant Controller as HTTP Controller
    participant UseCase as GetEnrollmentSummary
    participant Store as Repository Port
    participant Domain as Enrollment
    participant Presenter as Presenter
    Client->>Controller: GET /enrollments/enr-42
    Controller->>UseCase: execute(enrollmentId, actorId)
    UseCase->>Store: findById(enrollmentId)
    Store-->>UseCase: Enrollment
    UseCase->>Domain: canBeViewedBy / canCancel
    Domain-->>UseCase: Domain decisions
    UseCase-->>Controller: GetEnrollmentSummaryResult
    Controller->>Presenter: map(result)
    Presenter-->>Controller: Response DTO hoặc View Model
    Controller-->>Client: HTTP response
~~~

Sơ đồ đơn giản hóa hướng gọi khi runtime. Repository implementation nằm ở adapter; bên trong chỉ biết port. Presenter trong ví dụ này được gọi sau khi Use Case trả result, nhưng bài sẽ phân tích thêm một kiểu thiết kế khác ở mục sau: **Use Case gọi một Output Boundary do application sở hữu**.

## 7. Domain Model giữ trạng thái và bất biến

~~~typescript
// domain/Enrollment.ts
export type EnrollmentStatus = "ACTIVE" | "CANCELLED";
export type Currency = "VND" | "USD";

export class Enrollment {
  constructor(
    readonly id: string,
    readonly learnerId: string,
    readonly courseId: string,
    private readonly state: EnrollmentStatus,
    readonly completedLessons: number,
    readonly totalLessons: number,
    readonly feeMinorUnits: number,
    readonly feeCurrency: Currency,
    readonly enrolledAtEpochMs: number
  ) {
    if (![id, learnerId, courseId].every(
      value => typeof value === "string" && value.trim().length > 0
    )) {
      throw new Error("INVALID_ENROLLMENT_ID");
    }

    if (state !== "ACTIVE" && state !== "CANCELLED") {
      throw new Error("INVALID_ENROLLMENT_STATUS");
    }

    if (!Number.isSafeInteger(totalLessons) || totalLessons < 0 ||
        !Number.isSafeInteger(completedLessons) ||
        completedLessons < 0 ||
        completedLessons > totalLessons) {
      throw new Error("INVALID_PROGRESS");
    }

    if (!Number.isSafeInteger(feeMinorUnits) ||
        feeMinorUnits < 0 ||
        (feeCurrency !== "VND" && feeCurrency !== "USD")) {
      throw new Error("INVALID_FEE");
    }

    if (!Number.isSafeInteger(enrolledAtEpochMs) ||
        enrolledAtEpochMs < 0) {
      throw new Error("INVALID_ENROLLED_AT");
    }
  }

  currentStatus(): EnrollmentStatus {
    return this.state;
  }

  canBeViewedBy(actorId: string): boolean {
    // Chính sách ví dụ: chỉ người học sở hữu được xem.
    return actorId === this.learnerId;
  }

  canCancel(): boolean {
    return this.state === "ACTIVE";
  }
}
~~~

Ở đây **Domain Model không chứa** `statusText`, CSS class, HTTP status hoặc cách định dạng tiền. Domain chỉ chịu trách nhiệm trạng thái hợp lệ và những quyết định thuộc Enrollment.

Ví dụ dùng hai currency minh họa; hệ thống thực phải định nghĩa rõ minor units, phạm vi số, thuế và cách lưu tiền theo chính sách sản phẩm. Tương tự, quy tắc “chủ sở hữu được xem” có thể cần domain policy phân quyền phức tạp hơn, nhưng không vì thế chuyển logic phân quyền sang Presenter.

## 8. Use Case tạo Output Model sau khi kiểm tra quyền

~~~typescript
// application/GetEnrollmentSummary.ts
import {
  Enrollment, EnrollmentStatus, Currency
} from "../domain/Enrollment";

export type GetEnrollmentSummaryInput = Readonly<{
  enrollmentId: string;
  actorId: string;
}>;

export type EnrollmentSummaryOutput = Readonly<{
  enrollmentId: string;
  courseId: string;
  courseTitle: string;
  status: EnrollmentStatus;
  completedLessons: number;
  totalLessons: number;
  feeMinorUnits: number;
  feeCurrency: Currency;
  enrolledAtEpochMs: number;
  allowedActions: ReadonlyArray<"CANCEL">;
}>;

export type GetEnrollmentSummaryResult =
  | Readonly<{ kind: "SUCCESS"; output: EnrollmentSummaryOutput }>
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "FORBIDDEN" }>
  | Readonly<{ kind: "INVALID_INPUT" }>;

export interface EnrollmentReader {
  findById(id: string): Promise<Enrollment | null>;
}

export interface CourseTitleReader {
  findTitleById(courseId: string): Promise<string | null>;
}

export class GetEnrollmentSummary {
  constructor(
    private readonly enrollments: EnrollmentReader,
    private readonly courses: CourseTitleReader
  ) {}

  async execute(
    input: GetEnrollmentSummaryInput
  ): Promise<GetEnrollmentSummaryResult> {
    if (!input.enrollmentId.trim() || !input.actorId.trim()) {
      return { kind: "INVALID_INPUT" };
    }

    const enrollment = await this.enrollments.findById(
      input.enrollmentId
    );

    if (!enrollment) {
      return { kind: "NOT_FOUND" };
    }

    if (!enrollment.canBeViewedBy(input.actorId)) {
      return { kind: "FORBIDDEN" };
    }

    // Chỉ tải dữ liệu khóa học sau kiểm tra quyền xem Enrollment.
    const courseTitle = await this.courses.findTitleById(
      enrollment.courseId
    );

    if (courseTitle === null) {
      return { kind: "NOT_FOUND" };
    }

    const allowedActions: ReadonlyArray<"CANCEL"> =
      enrollment.canCancel() ? ["CANCEL"] : [];

    return {
      kind: "SUCCESS",
      output: {
        enrollmentId: enrollment.id,
        courseId: enrollment.courseId,
        courseTitle,
        status: enrollment.currentStatus(),
        completedLessons: enrollment.completedLessons,
        totalLessons: enrollment.totalLessons,
        feeMinorUnits: enrollment.feeMinorUnits,
        feeCurrency: enrollment.feeCurrency,
        enrolledAtEpochMs: enrollment.enrolledAtEpochMs,
        allowedActions
      }
    };
  }
}
~~~

Những điểm cần quan sát:

1. **Actor ID** được cung cấp từ ngữ cảnh xác thực của entry point; không chấp nhận học viên khác tự khai để xem Enrollment.
2. **Kiểm tra quyền** xảy ra trước khi nạp thông tin Course; không cung cấp dữ liệu trái quyền.
3. **Output không lộ learnerId**, vì consumer chỉ cần thông tin ghi danh đã được phép xem.
4. **Allowed actions** xuất phát từ quyết định của domain, không từ màu sắc hoặc trạng thái UI.
5. **Tác vụ không định dạng tiền/ngày hoặc dịch chuỗi**; nó trả dữ liệu trung lập.
6. Khi không tồn tại hoặc không được phép, Use Case trả **kết quả ứng dụng**, không HTTP status.

Khi có thao tác hủy thật, Use Case hủy phải kiểm tra quyền và trạng thái một lần nữa tại thời điểm ghi; `allowedActions` trong output chỉ là thông tin hỗ trợ trải nghiệm người dùng, **không phải bằng chứng ủy quyền vĩnh viễn**.

### Với Use Case chỉ đọc có cần nạp cả Entity?

Không bắt buộc. Nếu một truy vấn chỉ cần projection, application có thể định nghĩa một read port trả dữ liệu thuần thích hợp. Ví dụ nạp Entity ở đây để minh họa mối quan hệ giữa Domain Model và Output Model. Quyết định đọc projection hay aggregate nên dựa trên chính sách cần kiểm tra, hiệu năng và ranh giới nhất quán.

## 9. Presenter cho HTTP Response DTO

HTTP adapter phải bảo vệ hợp đồng công khai của API. Nó nhận **Application Result**, chuyển branch thành HTTP status và data thành DTO đã công bố.

~~~typescript
// adapters/http/EnrollmentResponsePresenter.ts
import {
  EnrollmentSummaryOutput,
  GetEnrollmentSummaryResult
} from "../../application/GetEnrollmentSummary";

export type EnrollmentHttpResponseDto = Readonly<{
  enrollmentId: string;
  course: Readonly<{ id: string; title: string }>;
  state: "active" | "cancelled";
  progress: Readonly<{ completed: number; total: number }>;
  fee: Readonly<{ amountMinor: number; currency: "VND" | "USD" }>;
  enrolledAt: string;
  allowedActions: ReadonlyArray<"cancel">;
}>;

export type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

function unreachable(value: never): never {
  throw new Error("UNRECOGNIZED_ENROLLMENT_STATUS");
}

function toApiState(
  status: EnrollmentSummaryOutput["status"]
): EnrollmentHttpResponseDto["state"] {
  switch (status) {
    case "ACTIVE": return "active";
    case "CANCELLED": return "cancelled";
    default: return unreachable(status);
  }
}

export function toEnrollmentResponseDto(
  output: EnrollmentSummaryOutput
): EnrollmentHttpResponseDto {
  return {
    enrollmentId: output.enrollmentId,
    course: {
      id: output.courseId,
      title: output.courseTitle
    },
    state: toApiState(output.status),
    progress: {
      completed: output.completedLessons,
      total: output.totalLessons
    },
    fee: {
      amountMinor: output.feeMinorUnits,
      currency: output.feeCurrency
    },
    enrolledAt: new Date(output.enrolledAtEpochMs).toISOString(),
    allowedActions: output.allowedActions.map(
      (action): "cancel" =>
        action === "CANCEL" ? "cancel" : unreachable(action)
    )
  };
}

export function presentEnrollmentHttp(
  result: GetEnrollmentSummaryResult
): HttpResponse {
  switch (result.kind) {
    case "SUCCESS":
      return {
        status: 200,
        body: toEnrollmentResponseDto(result.output)
      };

    case "INVALID_INPUT":
      return {
        status: 400,
        body: { code: "INVALID_INPUT" }
      };

    case "NOT_FOUND":
    case "FORBIDDEN":
      // Ví dụ chọn 404 cho cả hai để hạn chế lộ sự tồn tại.
      return {
        status: 404,
        body: { code: "ENROLLMENT_NOT_FOUND" }
      };

    default:
      return unreachable(result);
  }
}
~~~

Ở đây có **hai cấp chuyển đổi**:

- `EnrollmentSummaryOutput → EnrollmentHttpResponseDto`: đổi tên trường, cấu trúc, enum, thời gian và hành động theo hợp đồng API.
- `GetEnrollmentSummaryResult → HttpResponse`: chọn HTTP status và error body cho từng kết quả ứng dụng.

Việc gộp `NOT_FOUND` và `FORBIDDEN` thành 404 là **quyết định của hợp đồng API minh họa nhằm giảm rò rỉ thông tin**. Một API nội bộ khác có thể chọn 403. Use Case vẫn giữ hai kết quả tách biệt để chính sách và quan sát không bị mất ngữ nghĩa.

**Không** bắt mọi exception từ database hoặc formatter rồi map thành `404`. Lỗi hạ tầng, payload lỗi và bất biến bị phá có đường xử lý vận hành khác với “không tồn tại”.

## 10. Presenter cho View Model của giao diện web

Web Presenter có cùng đầu vào `EnrollmentSummaryOutput` nhưng mục tiêu khác: **chuẩn bị dữ liệu mà component có thể render trực tiếp**.

~~~typescript
// adapters/web/ReceiptViewPresenter.ts
import {
  EnrollmentSummaryOutput
} from "../../application/GetEnrollmentSummary";

export type ReceiptViewModel = Readonly<{
  heading: string;
  statusText: string;
  statusTone: "positive" | "muted";
  progressText: string;
  progressPercent: number;
  progressAriaLabel: string;
  feeText: string;
  enrolledAtText: string;
  showCancelButton: boolean;
  cancelButtonLabel: string;
}>;

export type ReceiptLocale = "vi-VN" | "en-US";

export type PresentationOptions = Readonly<{
  locale: ReceiptLocale;
  timeZone: string;
}>;

function formatFee(
  minorUnits: number,
  currency: "VND" | "USD",
  locale: ReceiptLocale
): string {
  // Quy ước giới hạn trong ví dụ:
  // VND có 0 chữ số minor, USD có 2 chữ số minor.
  const divisor = currency === "VND" ? 1 : 100;
  const majorUnits = minorUnits / divisor;

  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency
  }).format(majorUnits);
}

export function toReceiptViewModel(
  output: EnrollmentSummaryOutput,
  options: PresentationOptions
): ReceiptViewModel {
  const isVietnamese = options.locale === "vi-VN";
  const active = output.status === "ACTIVE";
  const progressPercent = output.totalLessons === 0
    ? 0
    : (output.completedLessons / output.totalLessons) * 100;

  const progressText = isVietnamese
    ? output.completedLessons + "/" +
      output.totalLessons + " bài học"
    : output.completedLessons + "/" +
      output.totalLessons + " lessons";

  const formattedDate = new Intl.DateTimeFormat(options.locale, {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: options.timeZone
  }).format(new Date(output.enrolledAtEpochMs));

  return {
    heading: output.courseTitle,
    statusText: isVietnamese
      ? (active ? "Đang học" : "Đã hủy")
      : (active ? "Active" : "Cancelled"),
    statusTone: active ? "positive" : "muted",
    progressText,
    progressPercent,
    progressAriaLabel: isVietnamese
      ? "Tiến độ: " + progressText
      : "Progress: " + progressText,
    feeText: formatFee(
      output.feeMinorUnits,
      output.feeCurrency,
      options.locale
    ),
    enrolledAtText: formattedDate,
    showCancelButton: output.allowedActions.includes("CANCEL"),
    cancelButtonLabel: isVietnamese
      ? "Hủy ghi danh"
      : "Cancel enrollment"
  };
}
~~~

Trong ví dụ này:

- **Ngôn ngữ** và **múi giờ** là lựa chọn trình bày do caller truyền vào.
- `statusTone` giúp màn hình chọn kiểu hiển thị, nhưng không bắt Use Case biết màu sắc.
- `progressPercent` là phép tính cho progress bar, không thay đổi chính sách số bài đã hoàn thành.
- `showCancelButton` chỉ hiển thị quyền thao tác đã được Use Case công bố; trình duyệt không quyết định quyền hủy.
- `feeText` được format theo currency; output application vẫn giữ `feeMinorUnits`.

**Giới hạn về tiền:** cách chia minor units thành đơn vị chính trong ví dụ chỉ hỗ trợ VND/USD và số tiền nhỏ trong miền `Number.isSafeInteger`. Với nhiều currency, giá trị lớn hoặc yêu cầu kế toán, cần bảng minor units chính xác, decimal/bigint và formatter phù hợp. Không mặc định mọi currency đều chia 100.

**Giới hạn về ngày giờ:** múi giờ phải là tên được runtime hỗ trợ; adapter có thể validate/fallback có chủ đích. Không để application phụ thuộc vào múi giờ mặc định của server để biểu diễn một instant.

### View Model không nhất thiết lưu trữ

Một Presenter có thể tạo View Model mỗi lần render. Không cần lưu View Model vào database như một aggregate. Khi UI có state tương tác (loading, error, editing), mô hình state có thể bọc View Model; nhưng các state đó vẫn thuộc **presentation**, không phải Domain.

## 11. Cùng một output, hai kết quả rất khác nhau

Giả sử Use Case trả:

~~~typescript
const output = {
  enrollmentId: "enr-42",
  courseId: "course-arch",
  courseTitle: "Clean Architecture",
  status: "ACTIVE",
  completedLessons: 3,
  totalLessons: 8,
  feeMinorUnits: 450000,
  feeCurrency: "VND",
  enrolledAtEpochMs: 1767225600000,
  allowedActions: ["CANCEL"]
} as const;
~~~

Với HTTP Presenter, kết quả mang dữ liệu hợp đồng:

~~~json
{
  "enrollmentId": "enr-42",
  "course": {
    "id": "course-arch",
    "title": "Clean Architecture"
  },
  "state": "active",
  "progress": {
    "completed": 3,
    "total": 8
  },
  "fee": {
    "amountMinor": 450000,
    "currency": "VND"
  },
  "enrolledAt": "2026-01-01T00:00:00.000Z",
  "allowedActions": ["cancel"]
}
~~~

Với Web Presenter ở locale `vi-VN`, người dùng có thể thấy những giá trị hiển thị tương ứng:

~~~text
Clean Architecture
Trạng thái: Đang học
Tiến độ: 3/8 bài học
Học phí: 450.000 ₫
Ngày ghi danh: thời gian đã định dạng theo múi giờ của người xem
Nút hành động: Hủy ghi danh
~~~

Các dữ liệu này có cùng nguồn nhưng không có cùng hợp đồng: client API có thể dùng ISO timestamp để tự định dạng; màn hình web muốn label và accessibility text; Use Case không cần biết những điều đó.

**Đừng xem ví dụ UI là chuỗi output cố định.** Cách dấu cách, dấu phân tách tiền và hiển thị ngày phụ thuộc locale, ICU/runtime và yêu cầu thiết kế. Test các ý nghĩa và các cấu trúc ổn định thay vì cố định mọi dấu cách Unicode.

## 12. Controller, Presenter và View Component không cùng một việc

Dù tất cả ở vòng ngoài, chúng có thể được phân chia để giảm trách nhiệm:

| Thành phần | Trách nhiệm chính | Không nên tự làm |
| --- | --- | --- |
| **Controller / Input Adapter** | Nhận request, parse input, xác thực nguồn, gọi Use Case | Tự tính quy tắc nghiệp vụ hoặc tự cập nhật DB |
| **Use Case / Interactor** | Điều phối mục tiêu người dùng, bảo vệ quyền/điều kiện, tạo Output | Tạo HTML, HTTP status, CSS class |
| **Presenter / Output Adapter** | Chuyển Output thành View Model hoặc Response DTO, ánh xạ lỗi cho kênh | Tự cấp quyền, gọi repository để “sửa dữ liệu” |
| **View Component** | Render View Model, nhận tương tác, tạo event/lệnh | Lặp lại policy Domain hoặc tin flag UI làm quyền thật |
| **Persistence Adapter** | Thực thi port đọc/ghi, chuyển row ↔ Entity | Chọn màu, ngôn ngữ, nhãn UI |

Trong ứng dụng nhỏ, Controller và Presenter có thể được tổ chức trong cùng một file/hàm nếu logic ngắn và rõ. Tách class không phải mục tiêu tự thân; điều cần giữ là **Use Case không chứa trách nhiệm trình bày và mã ngoài không phá invariant phía trong**.

### Presenter có được gọi domain service không?

Thông thường Presenter **chỉ nhận kết quả đã được Use Case quyết định**. Nếu Presenter phải lấy một `Enrollment` từ repository rồi tự tính `canCancel()`, kiến trúc có dấu hiệu đặt sai trách nhiệm. Use Case nên công bố `allowedActions` hoặc một khả năng đã được chính sách xác nhận.

Presenter có thể tính **số để vẽ biểu đồ, định dạng chữ, gắn nhãn** từ những dữ liệu đã được công bố; đó là xử lý trình bày, không phải chính sách có tác dụng phụ.

## 13. Hai cách triển khai Output Boundary

Có ít nhất hai cách thông dụng để kết nối Use Case với Presenter. Cả hai có thể tuân theo Dependency Rule.

### Cách A — Use Case trả Result/Output, adapter gọi Presenter

Đây là cách xuyên suốt bài:

~~~typescript
// HTTP adapter — minh họa hướng gọi.
const result = await useCase.execute({
  actorId: authenticatedPrincipal.learnerId,
  enrollmentId: request.params.enrollmentId
});

const httpResponse = presentEnrollmentHttp(result);
return httpResponse;
~~~

**Ưu điểm:** đơn giản, dễ test, không cần giữ trạng thái Presenter; phù hợp với REST API và các Use Case trả một kết quả.

**Lưu ý:** adapter gọi Presenter, **không phải Use Case import Presenter**. Use Case chỉ trả dữ liệu ứng dụng.

### Cách B — Use Case gọi Output Boundary phía trong

Một số cách trình bày Clean Architecture để **Output Port/Output Boundary interface** ở application; Presenter ở vòng ngoài triển khai interface đó.

~~~typescript
// application/output/GetEnrollmentOutputBoundary.ts
import {
  GetEnrollmentSummaryResult
} from "../GetEnrollmentSummary";

export interface GetEnrollmentOutputBoundary {
  present(result: GetEnrollmentSummaryResult): void;
}
~~~

Interactor có thể nhận boundary trong constructor và chuyển kết quả đến đó:

~~~typescript
// application/GetEnrollmentInteractorWithBoundary.ts
// Biến thể minh họa, không dùng đồng thời
// với phiên bản execute() trả result ở mục 8.
import {
  EnrollmentReader,
  GetEnrollmentSummaryInput,
  GetEnrollmentSummaryResult
} from "./GetEnrollmentSummary";
import {
  GetEnrollmentOutputBoundary
} from "./output/GetEnrollmentOutputBoundary";

export class GetEnrollmentInteractorWithBoundary {
  constructor(
    private readonly reader: EnrollmentReader,
    private readonly output: GetEnrollmentOutputBoundary
  ) {}

  async execute(input: GetEnrollmentSummaryInput): Promise<void> {
    // Đọc dữ liệu, áp dụng quy tắc, tạo result trong application.
    const result: GetEnrollmentSummaryResult =
      await this.computeResult(input);

    this.output.present(result);
  }

  private async computeResult(
    _input: GetEnrollmentSummaryInput
  ): Promise<GetEnrollmentSummaryResult> {
    // Placeholder minh họa: production triển khai chính sách
    // tương đương GetEnrollmentSummary ở mục 8.
    return { kind: "NOT_FOUND" };
  }
}
~~~

Presenter triển khai interface được phía trong sở hữu:

~~~typescript
// adapters/http/HttpEnrollmentPresenter.ts
import {
  GetEnrollmentOutputBoundary
} from "../../application/output/GetEnrollmentOutputBoundary";
import {
  GetEnrollmentSummaryResult
} from "../../application/GetEnrollmentSummary";
import {
  HttpResponse,
  presentEnrollmentHttp
} from "./EnrollmentResponsePresenter";

export class HttpEnrollmentPresenter
  implements GetEnrollmentOutputBoundary {
  private response: HttpResponse | null = null;

  present(result: GetEnrollmentSummaryResult): void {
    this.response = presentEnrollmentHttp(result);
  }

  getResponse(): HttpResponse {
    if (this.response === null) {
      throw new Error("PRESENTER_NOT_READY");
    }
    return this.response;
  }
}
~~~

**Chiều import vẫn đúng:** application chỉ biết `GetEnrollmentOutputBoundary`, còn lớp `HttpEnrollmentPresenter` biết cả boundary đó và HTTP DTO. Ở runtime, Use Case gọi một interface mà implementation bên ngoài thực hiện.

**Cẩn thận về vòng đời Presenter:** nếu Presenter giữ response trong field, không dùng một instance chia sẻ cho nhiều HTTP request đồng thời mà không có cơ chế cách ly. Có thể tạo Presenter theo request hoặc dùng mô hình trả result thuần để tránh shared mutable state.

Hai cách trên là **lựa chọn thiết kế thay thế**, không phải yêu cầu cùng lúc vừa trả Result vừa gọi Presenter. Đừng tạo hai nguồn sự thật cho cùng một kết quả.

## 14. Phân biệt Output Port cho Presenter và Output Port cho I/O

Trong Clean Architecture, thuật ngữ “output port” đôi khi dùng cho những hợp đồng khác nhau:

1. **Output Boundary của Use Case:** cho phép Use Case giao kết quả ra Presenter, ví dụ `GetEnrollmentOutputBoundary.present(result)`.
2. **Secondary port để lấy/lưu dữ liệu:** năng lực Use Case cần từ ngoài, ví dụ `EnrollmentReader.findById()` hoặc `EnrollmentWriter.save()`.

Cả hai đều là **interface do phía trong định nghĩa** với implementation có thể nằm ngoài, nhưng chức năng khác nhau.

| Output Boundary đến Presenter | Secondary Port đến Database/Provider |
| --- | --- |
| Chuyển kết quả một Use Case sang cơ chế trình bày | Cung cấp thông tin/tác dụng phụ cho quy trình |
| Phương thức `present(result)` | Phương thức `findById(id)`, `save(entity)` |
| Implementation thường là HTTP/Web/CLI Presenter | Implementation thường là SQL/SDK adapter |
| Có thể được thay bằng mô hình Use Case trả result | Thường cần để đảo chiều phụ thuộc I/O |

Chỉ dựa trên tên “output port” mà cho Presenter quyền thao tác database là hiểu sai trách nhiệm. Presenter không nên tự đi tìm thông tin miền còn thiếu; hãy thiết kế Output Model đầy đủ theo mục tiêu mà Use Case đã xác định.

## 15. Lỗi và trạng thái hiển thị: ứng dụng quyết định nghĩa, UI quyết định cách kể

Use Case có thể trả:

~~~typescript
type GetEnrollmentSummaryResult =
  | { kind: "SUCCESS"; output: EnrollmentSummaryOutput }
  | { kind: "NOT_FOUND" }
  | { kind: "FORBIDDEN" }
  | { kind: "INVALID_INPUT" };
~~~

Web Presenter có thể chuyển sang state hiển thị:

~~~typescript
// adapters/web/ReceiptScreenPresenter.ts
import {
  GetEnrollmentSummaryResult
} from "../../application/GetEnrollmentSummary";
import {
  ReceiptViewModel,
  PresentationOptions,
  toReceiptViewModel
} from "./ReceiptViewPresenter";

export type ReceiptScreenState =
  | Readonly<{ kind: "READY"; view: ReceiptViewModel }>
  | Readonly<{ kind: "EMPTY"; message: string }>
  | Readonly<{ kind: "ERROR"; message: string }>;

export function presentReceiptScreen(
  result: GetEnrollmentSummaryResult,
  options: PresentationOptions
): ReceiptScreenState {
  const vi = options.locale === "vi-VN";

  switch (result.kind) {
    case "SUCCESS":
      return {
        kind: "READY",
        view: toReceiptViewModel(result.output, options)
      };

    case "NOT_FOUND":
    case "FORBIDDEN":
      return {
        kind: "EMPTY",
        message: vi
          ? "Không tìm thấy thông tin ghi danh."
          : "Enrollment not found."
      };

    case "INVALID_INPUT":
      return {
        kind: "ERROR",
        message: vi
          ? "Yêu cầu không hợp lệ."
          : "Invalid request."
      };

    default: {
      const exhaustive: never = result;
      throw new Error("UNKNOWN_RESULT: " + exhaustive);
    }
  }
}
~~~

**“Không tìm thấy”** có thể là thông điệp chung cho cả `NOT_FOUND` và `FORBIDDEN` nhằm hạn chế tiết lộ tài nguyên. Presenter quyết định cách kể cho consumer, nhưng không thay đổi kết luận của Use Case.

Lỗi hạ tầng (database unavailable, timeout), lỗi ngữ nghĩa data hoặc lỗi lập trình chưa được biểu diễn trong union cần đường xử lý khác: error boundary, logging/correlation ID, retry có kiểm soát và thông báo chung. Không chuyển mọi exception thành `NOT_FOUND` chỉ để UI tiếp tục render.

### Loading state không thuộc Use Case Output

`LOADING`, `REFRESHING`, `RETRYING` thường thuộc view state trong khi request đang chạy, chứ không phải một trạng thái miền của Enrollment. UI có thể giữ:

~~~typescript
type AsyncReceiptState =
  | { phase: "LOADING" }
  | { phase: "READY"; view: ReceiptViewModel }
  | { phase: "FAILED"; message: string };
~~~

Tuy nhiên, nếu workflow nghiệp vụ thật sự có trạng thái `PAYMENT_PENDING` hay `APPROVAL_PENDING`, đó lại là kết quả nghiệp vụ cần được mô hình hóa trong domain/application, không chỉ là spinner của UI.

## 16. Localization, timezone và đơn vị tiền: ai sở hữu?

Các lựa chọn định dạng thường thuộc Presenter vì phụ thuộc vào cách người dùng nhìn thấy dữ liệu:

| Dữ liệu của Output Model | Presenter có thể tạo | Lưu ý |
| --- | --- | --- |
| `enrolledAtEpochMs` | “01/01/2026”, “Jan 1, 2026”, giờ địa phương | Chỉ format sau khi biết locale/timezone |
| `feeMinorUnits` + `feeCurrency` | “450.000 ₫” hoặc “₫450,000” | Minor units/currency phải đúng trước khi format |
| `status: ACTIVE` | “Đang học”, “Active” | Dịch nhãn không phải đổi trạng thái |
| `completedLessons/totalLessons` | “3/8 bài học”, progress bar 37.5% | Xử lý tổng bằng 0; UI không tự quyết định “đủ điều kiện” |
| `allowedActions: ["CANCEL"]` | Hiển thị nút “Hủy ghi danh” | Server kiểm tra lại khi thao tác thật |
| `error: NOT_FOUND` | Text, icon, empty state | Không chuyển lỗi kỹ thuật thành lỗi nghiệp vụ |

**Một quy tắc ranh giới quan trọng:** định dạng **không được thay đổi ý nghĩa tiền hoặc thời gian**. Domain và application cần quy định chính xác đơn vị giá trị. Presenter chỉ chuyển biểu diễn.

### Cẩn thận với timezone

Một ngày học theo lịch địa phương (“ngày 10 tháng 12”) **không phải** một instant UTC. Nếu nghiệp vụ dùng LocalDate, output nên biểu diễn loại giá trị đó rõ ràng thay vì cố đổi thành epoch milliseconds. Presenter không thể sửa sai nếu Use Case đã đánh mất ngữ nghĩa thời gian.

### Cẩn thận với phép làm tròn

Phần trăm hiển thị có thể làm tròn để vẽ progress bar, nhưng hệ thống không được dùng số đã làm tròn đó để quyết định học viên đủ điều kiện nhận chứng chỉ. Quy tắc tốt nghiệp cần sử dụng dữ liệu/chính sách miền gốc, không dựa trên View Model.

## 17. API version và nhiều kênh trình bày

Một Use Case có thể được dùng bởi:

- REST API v1 và v2.
- Màn hình web responsive.
- Mobile application.
- CLI nội bộ.
- Một export CSV.
- Message consumer/producer.

Tùy kênh, Presenter tạo output khác nhau mà **không đòi Use Case tự biết những định dạng đó**.

~~~mermaid
flowchart TB
    UC["GetEnrollmentSummary Use Case"] --> OUT["EnrollmentSummaryOutput"]
    OUT --> WEB["Web Presenter"]
    OUT --> V1["REST v1 Presenter"]
    OUT --> V2["REST v2 Presenter"]
    OUT --> CLI["CLI Presenter"]
    WEB --> VM["View Model"]
    V1 --> D1["Response DTO v1"]
    V2 --> D2["Response DTO v2"]
    CLI --> TXT["Text / table"]
~~~

Ví dụ v1 công bố `state: "active"` và v2 công bố `lifecycle: { code: "ACTIVE" }`. Nếu ngữ nghĩa kết quả không đổi, thêm mapper v2 ở output adapter; **không thêm `apiVersion` vào Domain Entity chỉ vì response khác cấu trúc**.

Một sự thay đổi **ý nghĩa nghiệp vụ** lại khác: nếu thêm trạng thái `SUSPENDED`, có thể Domain và Use Case Output cần hiểu trạng thái mới; adapter từng version phải xác định cách biểu diễn an toàn thay vì ép trạng thái mới thành ACTIVE để giữ API cũ.

### View Model theo từng trải nghiệm

Một trang dashboard có thể chỉ cần tên khóa học, trạng thái và % hoàn thành. Một trang chi tiết cần học phí, thời điểm ghi danh và quyền hủy. Chúng có thể sử dụng hai View Model khác nhau, hoặc hai Use Case đầu ra khác nhau nếu mục tiêu truy vấn khác nhau.

**Không cần một View Model khổng lồ** chứa field tùy chọn của mọi trang. Tập trung theo màn hình và lý do thay đổi giúp giảm coupling presentation.

## 18. Khi nào có thể dùng chung Output Model và Response DTO?

Không phải dự án nào cũng cần một class riêng cho mỗi tầng. Một Use Case rất đơn giản có thể trả:

~~~typescript
type HealthCheckOutput = Readonly<{
  healthy: boolean;
}>;
~~~

Nếu HTTP API chỉ trả `{ "healthy": true }` và không có yêu cầu version/mapping độc lập, việc dùng lại một kiểu dữ liệu thuần có thể là quyết định thực dụng.

**Điều kiện đáng cân nhắc để dùng chung:**

- Hợp đồng thật sự cùng ngữ nghĩa, không chỉ trùng tên trường tạm thời.
- Không có kiểu thuộc HTTP framework, ORM hoặc UI trong application.
- Không có dữ liệu nhạy cảm bị đưa ra ngoài do tái sử dụng.
- Không cần format đặc thù (ngày, số tiền, enum) hoặc hỗ trợ nhiều API version.
- Nhóm chấp nhận rằng thay một kiểu có thể ảnh hưởng cả hai consumer.

**Tách rõ thường có lợi khi:**

- Dữ liệu response là API công khai có version và chính sách tương thích.
- Mỗi màn hình có locale/timezone, nhãn, trạng thái hiển thị khác nhau.
- Một output phục vụ nhiều transport hoặc nhiều consumer.
- Cần che/đổi tên trường, kiểm tra quyền thấy hoặc bảo vệ dữ liệu riêng tư.
- Contract bên ngoài thay đổi nhanh hơn chính sách Use Case.

**Đừng tạo mapper chỉ vì sơ đồ có ba hộp**, nhưng cũng đừng tiết kiệm một hàm mapping bằng cách để application import `Express.Response` hay kiểu do giao diện sở hữu.

## 19. Những lỗi thiết kế thường gặp

| Dấu hiệu | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Use Case trả HTTP status/JSON response | Application gắn với transport | Trả Result/Output trung lập, HTTP presenter quyết định status/body |
| Output Model có `statusColor`/CSS class | Thay UI buộc sửa Use Case | Presenter tạo metadata hiển thị |
| Trả nguyên Entity/ORM object cho client | Rò dữ liệu, serialization bất ngờ, coupling | Tạo output rõ rồi map Response DTO |
| Presenter tự gọi repository để “bổ sung thông tin” | Quy trình và quyền bị rải rác | Use Case/port quyết định dữ liệu cần có |
| Presenter tính quyền hủy bằng vài field UI | Bypass hoặc nhân bản policy | Domain/Application công bố hành động được phép |
| REST v1 đổi field theo yêu cầu một màn hình | Phá contract nhiều client | Tách View Model và Response DTO theo consumer |
| Mọi màn hình dùng một View Model khổng lồ | Field tùy chọn, thay đổi dây chuyền | View Model theo màn hình/mục tiêu |
| Dùng Date.toLocaleString không chọn timezone | Output khác nhau theo môi trường | Locale/timezone tường minh |
| Định dạng Money bằng cách chia 100 cho mọi currency | Sai số tiền | Công bố minor units/decimal contract; format theo currency |
| Mọi lỗi bị presenter đổi thành “không tìm thấy” | Che sự cố và sai trạng thái | Phân loại lỗi domain/application/infrastructure |
| Presenter giữ response mutable trong singleton | Trộn kết quả giữa request | Presenter theo request hoặc pure function |
| Tạo vô số DTO/VM trùng nhau không có ranh giới thật | Overengineering | Cân nhắc dùng chung kiểu thuần có chủ đích |
| Output đẩy toàn bộ formatting vào client và mỗi màn hình tự lặp | Hiển thị không nhất quán | Presenter/formatters dùng chung theo kênh |

## 20. Kiểm thử Use Case và Presenter độc lập

Khả năng **test Use Case mà không tạo UI** và **test Presenter mà không chạy Use Case/DB** là một tiêu chí ranh giới tốt.

### 20.1. Test Use Case không trả dữ liệu trái quyền

~~~typescript
// tests/GetEnrollmentSummary.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Enrollment } from "../domain/Enrollment";
import { GetEnrollmentSummary } from "../application/GetEnrollmentSummary";

function sampleEnrollment() {
  return new Enrollment(
    "enr-42", "learner-1", "course-arch",
    "ACTIVE", 3, 8, 450000, "VND", 1767225600000
  );
}

test("actor khác người học không nhận output", async () => {
  let courseLookupCount = 0;

  const useCase = new GetEnrollmentSummary(
    { findById: async () => sampleEnrollment() },
    {
      findTitleById: async () => {
        courseLookupCount++;
        return "Clean Architecture";
      }
    }
  );

  const result = await useCase.execute({
    enrollmentId: "enr-42",
    actorId: "learner-other"
  });

  assert.deepEqual(result, { kind: "FORBIDDEN" });
  assert.equal(courseLookupCount, 0);
});

test("Use Case tạo output không chứa learnerId", async () => {
  const useCase = new GetEnrollmentSummary(
    { findById: async () => sampleEnrollment() },
    { findTitleById: async () => "Clean Architecture" }
  );

  const result = await useCase.execute({
    enrollmentId: "enr-42",
    actorId: "learner-1"
  });

  assert.equal(result.kind, "SUCCESS");
  if (result.kind === "SUCCESS") {
    assert.equal(result.output.status, "ACTIVE");
    assert.equal(result.output.completedLessons, 3);
    assert.deepEqual(result.output.allowedActions, ["CANCEL"]);
    assert.equal("learnerId" in result.output, false);
  }
});
~~~

Test trên tập trung vào **quyền và thông tin của Use Case**; không có HTTP status, `Intl.NumberFormat` hay database thật. Điều này giúp phân biệt lỗi chính sách với lỗi trình bày.

### 20.2. Test HTTP Presenter chuyển đúng hợp đồng

~~~typescript
// tests/EnrollmentResponsePresenter.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  presentEnrollmentHttp
} from "../adapters/http/EnrollmentResponsePresenter";

test("HTTP Presenter trả DTO và ISO date đúng", () => {
  const result = presentEnrollmentHttp({
    kind: "SUCCESS",
    output: {
      enrollmentId: "enr-42",
      courseId: "course-arch",
      courseTitle: "Clean Architecture",
      status: "ACTIVE",
      completedLessons: 3,
      totalLessons: 8,
      feeMinorUnits: 450000,
      feeCurrency: "VND",
      enrolledAtEpochMs: 1767225600000,
      allowedActions: ["CANCEL"]
    }
  });

  assert.equal(result.status, 200);
  assert.deepEqual(result.body, {
    enrollmentId: "enr-42",
    course: {
      id: "course-arch",
      title: "Clean Architecture"
    },
    state: "active",
    progress: { completed: 3, total: 8 },
    fee: { amountMinor: 450000, currency: "VND" },
    enrolledAt: "2026-01-01T00:00:00.000Z",
    allowedActions: ["cancel"]
  });
});

test("HTTP Presenter không lộ khác biệt FORBIDDEN / NOT_FOUND", () => {
  assert.deepEqual(
    presentEnrollmentHttp({ kind: "FORBIDDEN" }),
    presentEnrollmentHttp({ kind: "NOT_FOUND" })
  );
});
~~~

Test HTTP DTO nên bảo vệ **tên trường, trạng thái và định dạng được cam kết**. Nếu có API version, chạy contract tests cho từng version thay vì chỉ kiểm tra object nội bộ.

### 20.3. Test Web Presenter cho ngôn ngữ và khả năng hiển thị

~~~typescript
// tests/ReceiptViewPresenter.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  toReceiptViewModel
} from "../adapters/web/ReceiptViewPresenter";

test("vi-VN tạo nhãn và quyền hiển thị đúng", () => {
  const view = toReceiptViewModel({
    enrollmentId: "enr-42",
    courseId: "course-arch",
    courseTitle: "Clean Architecture",
    status: "ACTIVE",
    completedLessons: 3,
    totalLessons: 8,
    feeMinorUnits: 450000,
    feeCurrency: "VND",
    enrolledAtEpochMs: 1767225600000,
    allowedActions: ["CANCEL"]
  }, {
    locale: "vi-VN",
    timeZone: "Asia/Ho_Chi_Minh"
  });

  assert.equal(view.heading, "Clean Architecture");
  assert.equal(view.statusText, "Đang học");
  assert.equal(view.progressText, "3/8 bài học");
  assert.equal(view.progressPercent, 37.5);
  assert.equal(view.showCancelButton, true);
  assert.equal(view.cancelButtonLabel, "Hủy ghi danh");
  assert.ok(view.feeText.length > 0);
  assert.ok(view.enrolledAtText.length > 0);
});
~~~

Tại sao không assert toàn bộ chuỗi ngày/tiền? Vì định dạng có thể khác chút ít theo phiên bản ICU và ký tự khoảng trắng Unicode. Nếu sản phẩm yêu cầu chính xác từng ký tự, hãy dùng snapshot/golden test hoặc formatter với contract ổn định và môi trường runtime cố định.

### 20.4. Test thay đổi business status có được xử lý exhaustive?

Khi Domain bổ sung `SUSPENDED`, TypeScript nên cảnh báo ở các phép chuyển enum sử dụng `never`. Ở runtime, test bằng contract fixture cũng nên kiểm tra trạng thái không nhận diện **không bị giả thành ACTIVE**.

Presenter có thể hiển thị trạng thái không hỗ trợ bằng một nhánh lỗi an toàn, nhưng không nên tự quyết định “SUSPENDED nghĩa là ACTIVE” để tránh sửa UI.

## 21. Kiểm thử kiến trúc và lỗi tích hợp

Unit test mapper chỉ chứng minh kết quả ánh xạ với dữ liệu mẫu. Để bảo vệ Clean Architecture qua refactor, nên kết hợp:

| Loại kiểm thử | Điều được bảo vệ |
| --- | --- |
| **Use Case unit test** | Quyền, policy, chọn dữ liệu cần xuất |
| **Presenter unit test** | Nhãn, định dạng, lựa chọn field, mapping lỗi |
| **Response contract test** | JSON schema, enum, tương thích API version |
| **Component/UI test** | View Model render đúng, accessibility, hành động |
| **Integration test** | HTTP endpoint dùng đúng parser, authentication, serialization |
| **Architecture test** | Domain/Application không import adapters/HTTP/UI framework |

Một kiểm tra import ở mức khái niệm:

~~~text
domain/
  allowed: domain/
  forbidden: application/, adapters/, ui/, http/, orm/

application/
  allowed: application/, domain/
  forbidden: adapters/, ui/, http/, orm/

adapters/http/
  allowed: application/, domain/, HTTP contract

adapters/web/
  allowed: application/, presentation-local types

main/
  allowed: application/, adapters/, frameworks/
~~~

Có thể hiện thực bằng linter, dependency-cruiser, ArchUnit hoặc công cụ tương đương tùy ngôn ngữ. Tên thư mục không tự bảo vệ hướng import; cần quy tắc và review.

## 22. Refactor khi Use Case đang trả dữ liệu UI trực tiếp

Xét mã legacy:

~~~typescript
// PHẢN VÍ DỤ: policy và presentation trộn chung.
async function getEnrollment(request: Express.Request) {
  const row = await prisma.enrollment.findUnique(/* ... */);

  return {
    status: row.status === "ACTIVE" ? "Đang học" : "Đã hủy",
    statusClassName: "text-green-500",
    joinedAt: new Date(row.enrolledAt).toLocaleDateString(),
    amountText: row.amount.toLocaleString("vi-VN") + " ₫"
  };
}
~~~

Code này bị ảnh hưởng đồng thời bởi HTTP, ORM, chính sách, ngôn ngữ và CSS. Khi thêm API mobile, thay ORM hoặc đổi ngôn ngữ, cùng một hàm phải sửa.

Lộ trình sửa tăng dần:

1. **Ghi nhận contract hiện tại bằng test**: nhãn trạng thái, field, lỗi và các tình huống nhạy cảm.
2. **Đưa truy vấn vào repository port và persistence adapter**: Use Case không import ORM.
3. **Đưa quyền và quyết định nghiệp vụ vào Entity/Use Case**: chỉ lấy dữ liệu mà actor được xem.
4. **Định nghĩa Output Model trung lập**: trạng thái, số bài, số tiền và thời điểm dưới dạng có ý nghĩa.
5. **Tạo Presenter cho web**: đưa label, tiền, thời gian và tone vào View Model.
6. **Tạo Response DTO cho API** nếu kênh/contract cần dạng khác; giữ khả năng version độc lập.
7. **Đưa format theo locale/timezone vào adapter**, không dùng môi trường server ngầm định.
8. **Kiểm thử từng ranh giới** và dùng architecture test ngăn import ngược tái xuất hiện.

~~~mermaid
flowchart TD
    LEGACY["Một hàm trộn HTTP + ORM + UI + nghiệp vụ"] --> SPLIT["Tách trách nhiệm"]
    SPLIT --> DOMAIN["Entity / Policy"]
    SPLIT --> UC["Use Case + Output"]
    SPLIT --> REP["Persistence Adapter"]
    UC --> WEB["Web Presenter → View Model"]
    UC --> API["HTTP Presenter → Response DTO"]
~~~

Không bắt buộc tái cấu trúc toàn bộ ứng dụng một lần. Mỗi boundary tách rõ giúp test độc lập và giảm tác động dây chuyền của thay đổi sau này.

## 23. Các tình huống vận dụng

**A.** Use Case trả `status: "ACTIVE"` và màn hình tiếng Việt muốn hiển thị “Đang học”. Có nên đổi Output Model thành chuỗi tiếng Việt?

**Đáp án:** Không, nếu chuỗi chỉ là nhãn hiển thị. Web Presenter dùng locale để tạo `statusText`; Use Case giữ mã trạng thái có nghĩa với ứng dụng.

**B.** REST API công khai dùng `enrolledAt` ISO 8601, còn mobile muốn hiển thị “Hôm qua, 08:30”. Nên chuyển ở đâu?

**Gợi ý:** API tiếp tục cung cấp timestamp theo contract; mobile/Web Presenter tạo nhãn tương đối theo locale, timezone và clock. Nếu API là BFF phục vụ riêng mobile, response DTO có thể được thiết kế gần View Model nhưng phải công bố hợp đồng rõ.

**C.** Output Model đã có `allowedActions: []` nhưng UI muốn hiện nút hủy vì status ACTIVE. UI có nên tự cho phép?

**Đáp án:** Không. Không có action nghĩa là Use Case không công bố quyền đó trong snapshot hiện tại. UI không nên tự nhân bản chính sách; lệnh hủy trên server vẫn cần kiểm tra quyền tại thời điểm thực thi.

**D.** Để tiết kiệm thời gian, controller trả thẳng object ORM có đầy đủ field. Vì sao nguy hiểm?

**Đáp án:** Có thể lộ dữ liệu nhạy cảm, buộc API phụ thuộc schema, serializer hoạt động bất ngờ với proxy/lazy loading và khiến thay đổi ORM phá client. Nên tạo Output và Response DTO có chủ đích.

**E.** Trong một Health Check chỉ trả `{ healthy: true }`, có cần ba class Output, View Model, Response DTO?

**Đáp án:** Không nhất thiết. Nếu cùng ngữ nghĩa và không có boundary gây coupling, có thể dùng kiểu thuần chung. Tách khi quyền sở hữu hoặc lý do thay đổi khác nhau.

**F.** Một Presenter format tiền bằng cách chia 100 cho mọi currency. Vấn đề là gì?

**Đáp án:** Các currency có số chữ số đơn vị nhỏ khác nhau, và định nghĩa miền có thể dùng đơn vị riêng. Presenter phải dựa trên contract minor units/decimal rõ ràng, không đoán.

**G.** Presenter gọi repository để lấy email học viên khi Use Case Output chưa có. Nên xử lý ra sao?

**Gợi ý:** Nếu consumer thật sự được phép xem email, thiết kế Use Case và quyền truy cập để cung cấp đúng dữ liệu; Presenter không nên tự tải dữ liệu nhạy cảm và bypass chính sách.

**H.** Use Case trả `FORBIDDEN`, HTTP Presenter trả 404. Có phải Presenter đã “thay” quyết định nghiệp vụ?

**Đáp án:** Không nếu đây là chính sách công bố của HTTP API nhằm tránh tiết lộ sự tồn tại tài nguyên. Use Case vẫn giữ nhánh FORBIDDEN; adapter quyết định cách trình bày an toàn cho consumer.

**I.** Hai HTTP request cùng dùng một Presenter singleton có field `lastResponse`. Có rủi ro không?

**Đáp án:** Có. Kết quả có thể ghi đè giữa request đồng thời. Dùng pure presenter hoặc instance theo request, trừ khi có cơ chế đồng bộ và cách ly được thiết kế rõ.

**J.** API v2 đổi cấu trúc JSON từ `courseId` thành `course: { id }`. Domain Entity có cần đổi không?

**Đáp án:** Không nếu nghiệp vụ không đổi. Đổi Response DTO/mapper của version v2; kiểm tra consumer contract, không buộc mã miền biết version API.

## 24. Checklist dành cho code review

- [ ] Phân biệt được **Use Case Output**, **View Model**, **Response DTO** và **Domain Model**.
- [ ] Output Model có dữ liệu và kết quả theo ý nghĩa ứng dụng, không chứa HTTP/UI/ORM.
- [ ] View Model chứa dữ liệu hiển thị, định dạng và trạng thái UI, không chứa chính sách tự cấp quyền.
- [ ] Response DTO theo contract được version hóa/phê duyệt và không ngầm lộ toàn bộ Entity.
- [ ] Presenter ở phía được phép biết Output Model và kiểu đích; giữ hướng phụ thuộc đúng.
- [ ] Dữ liệu nhạy cảm được lọc trước khi công bố, có kiểm tra actor/quyền ở phía trong.
- [ ] Không dùng `showButton` hoặc UI flag để thay kiểm tra authorization trên server.
- [ ] Locale, timezone, tiền tệ và làm tròn có hợp đồng cụ thể, không phụ thuộc máy chủ ngẫu nhiên.
- [ ] Lỗi nghiệp vụ, không tìm thấy, bị từ chối và lỗi hạ tầng không bị gộp sai nghĩa.
- [ ] Không dùng Presenter state mutable dùng chung giữa nhiều request nếu không cách ly.
- [ ] Trường hợp Output/Response trùng nhau được dùng chung **có chủ đích**, không gây chiều import sai.
- [ ] Test Use Case độc lập UI, test Presenter độc lập DB, có contract test cho API.
- [ ] Có architecture test hoặc quy tắc review chống import từ trong ra ngoài.

## 25. Tổng kết

**Output Model, View Model và Response DTO không phải ba tên gọi cho cùng một object.** Chúng trả lời những câu hỏi khác nhau:

- **Output Model**: Use Case đã đạt điều gì và công bố dữ liệu nào theo hợp đồng ứng dụng.
- **View Model**: màn hình cần nhãn, định dạng, trạng thái hiển thị và thông tin tương tác nào.
- **Response DTO**: API/transport gửi chính xác các trường và định dạng nào cho consumer bên ngoài.
- **Presenter**: nơi chuyển dữ liệu ứng dụng thành model của kênh trình bày, ở vòng ngoài hoặc triển khai Output Boundary do phía trong định nghĩa.
- **Domain Model**: chủ thể của các bất biến và quyết định nghiệp vụ; không biết CSS, HTTP status hay JSON schema.

Theo **Dependency Rule**, Presenter được phép phụ thuộc vào Output Model của Use Case; Use Case không nên import Presenter hay UI framework. Một số ứng dụng nhỏ có thể dùng chung kiểu thuần khi ngữ nghĩa và quyền sở hữu thực sự tương thích. Nhưng khi cần version API, nhiều giao diện, bảo mật dữ liệu, localization hoặc format theo locale, ranh giới riêng giúp thay đổi an toàn hơn.

Trước khi thiết kế dữ liệu trả về, hãy hỏi: **“Đây là kết quả mà ứng dụng muốn công bố, là dữ liệu đã sẵn sàng cho một màn hình, hay là hợp đồng phản hồi của một giao thức?”** Trả lời rõ câu hỏi đó giúp Presenter giữ vai trò chuyển đổi, thay vì kéo chính sách nghiệp vụ vào UI hoặc đẩy chi tiết hiển thị vào lõi.
