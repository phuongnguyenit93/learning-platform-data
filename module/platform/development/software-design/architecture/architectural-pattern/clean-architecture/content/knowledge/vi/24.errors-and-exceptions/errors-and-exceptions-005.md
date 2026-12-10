# Giữ thông báo người dùng, bản địa hóa và chi tiết debug đúng ranh giới

## 1. Một lỗi có nhiều cách diễn đạt, nhưng chỉ nên có một ý nghĩa

Khi người học đăng ký một khóa học đã đóng, hệ thống cần làm ba việc khác nhau:

1. **Chính sách ứng dụng** xác định thao tác bị từ chối vì khóa học không nhận đăng ký.
2. **Giao diện** diễn đạt kết quả thành câu dễ hiểu theo ngôn ngữ người dùng.
3. **Hệ thống vận hành** ghi nhận đủ thông tin kỹ thuật để nhóm phát triển tìm nguyên nhân khi có lỗi bất ngờ.

Ba việc này không nên bị trộn vào một chuỗi `Error.message`. Nếu use case ném `new Error("Khóa học đã đóng")`, core đã chứa ngôn ngữ hiển thị. Nếu API trả thẳng `error.stack`, hệ thống có thể làm lộ đường dẫn, câu SQL, tên service hoặc dữ liệu nhạy cảm. Nếu UI tự suy đoán từ exception text, thay đổi câu chữ có thể làm hỏng logic.

Trong Clean Architecture, **core mô tả kết quả và ý nghĩa của lỗi; presentation adapter chọn cách nói; logging/observability ở outer layer giữ chi tiết chẩn đoán**. Mã lỗi ổn định nối các ranh giới mà không buộc chúng dùng chung một câu thông báo.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt kết quả nghiệp vụ dự kiến với exception bất ngờ.
2. Biểu diễn lỗi ứng dụng bằng kiểu dữ liệu ổn định thay vì chuỗi thông báo.
3. Bản địa hóa thông báo tại UI hoặc presentation adapter.
4. Trả error code an toàn cho client và không phát tán stack trace.
5. Ghi log có cấu trúc với correlation/request ID và kiểm soát dữ liệu nhạy cảm.
6. Kiểm thử riêng use case, mapping HTTP, bản dịch và xử lý lỗi bất ngờ.

## 2. Phân loại lỗi trước khi quyết định cách xử lý

Không phải mọi tình huống không thành công đều là exception. Hãy phân loại theo ý nghĩa và nơi có thể xử lý:

| Loại | Ví dụ | Cách biểu diễn thường phù hợp |
| --- | --- | --- |
| **Input không hợp lệ** | Thiếu `courseId`, ngày sai định dạng | Adapter trả 400 với field issue có mã ổn định |
| **Kết quả nghiệp vụ dự kiến** | Khóa học đã đóng, đã ghi danh | Use case trả typed result/failure |
| **Không được phép** | Actor không có quyền ghi danh | Security/application boundary trả 401/403 theo chính sách |
| **Tài nguyên không tồn tại** | Không tìm thấy khóa học | Typed result hoặc lỗi ứng dụng đã định nghĩa |
| **Lỗi hạ tầng có thể nhận diện** | Database tạm không truy cập được | Adapter/error boundary phân loại; thường trả 503 hoặc 500 |
| **Lỗi bất ngờ/lỗi lập trình** | Null không dự kiến, invariant bị phá, bug | Exception đi tới centralized error handler; log chẩn đoán, trả lỗi chung |

Một quy tắc hữu ích: **nếu tình huống là một nhánh bình thường mà use case phải quyết định, hãy biểu diễn nó như kết quả có kiểu**. Dành exception cho luồng không thể tiếp tục bình thường hoặc lỗi kỹ thuật cần xử lý ở boundary.

Ví dụ, “khóa học đã đóng” là điều kiện nghiệp vụ có thể xảy ra trong vận hành thường ngày. Không cần tạo stack trace mỗi lần học viên gặp tình huống đó. Ngược lại, database connection bị reset là lỗi kỹ thuật; use case không nên giả vờ rằng khóa học không tồn tại.

## 3. Tách ba loại thông tin lỗi

| Thông tin | Mục đích | Ví dụ | Ai sở hữu? |
| --- | --- | --- | --- |
| **Error kind/code** | Máy và các lớp ứng dụng hiểu cùng một ý nghĩa | `COURSE_CLOSED` | Application contract |
| **User-facing message** | Giúp người dùng hiểu và biết bước tiếp theo | “Khóa học hiện không nhận đăng ký.” | UI/presentation và translation catalog |
| **Diagnostic detail** | Tìm nguyên nhân, tái hiện và sửa lỗi | Exception class, stack, dependency, trace ID | Logging/observability ở outer layer |

Không dùng một câu thông báo làm định danh lỗi. Câu chữ có thể thay đổi, dịch hoặc rút gọn; code cần ổn định để client xử lý.

~~~mermaid
flowchart TD
  Request["HTTP request"] --> Adapter["Inbound adapter<br/>parse/authenticate"]
  Adapter --> UC["Use case"]
  UC --> Result{"Kết quả"}
  Result -->|"Business failure"| Code["Typed failure code"]
  Result -->|"Success"| Success["Success response"]
  Result -->|"Unexpected exception"| Handler["Central error handler"]
  Code --> Mapper["HTTP/presentation mapper"]
  Mapper --> UI["UI dịch code theo locale"]
  Handler --> Log["Structured diagnostic log<br/>requestId + exception"]
  Handler --> Safe["Generic safe error response"]
~~~

Sơ đồ thể hiện hai đường khác nhau: lỗi nghiệp vụ dự kiến đi theo kết quả có kiểu; exception bất ngờ đi tới error handler tập trung. Cả hai đều không cần đưa chi tiết debug vào nội dung hiển thị.

## 4. Core trả failure code, không trả câu dịch

Ví dụ use case đăng ký khóa học. Core cần diễn đạt “không tìm thấy”, “khóa học không nhận đăng ký” và “đã đăng ký”:

~~~ts
// src/core/application/register-enrollment.ts
export type RegisterFailure =
  | { kind: "course_not_found" }
  | { kind: "enrollment_closed" }
  | { kind: "already_enrolled" };

export type RegisterResult =
  | { ok: true; enrollmentId: string }
  | { ok: false; failure: RegisterFailure };

export interface CourseReader {
  findById(courseId: string): Promise<{
    id: string;
    status: "draft" | "open" | "closed";
  } | null>;
}

export interface EnrollmentWriter {
  create(input: {
    courseId: string;
    learnerId: string;
  }): Promise<
    | { kind: "created"; enrollmentId: string }
    | { kind: "already_exists" }
  >;
}

export class RegisterEnrollment {
  constructor(
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentWriter,
  ) {}

  async execute(command: {
    courseId: string;
    learnerId: string;
  }): Promise<RegisterResult> {
    const course = await this.courses.findById(command.courseId);
    if (!course) {
      return { ok: false, failure: { kind: "course_not_found" } };
    }
    if (course.status !== "open") {
      return { ok: false, failure: { kind: "enrollment_closed" } };
    }

    const outcome = await this.enrollments.create(command);
    if (outcome.kind === "already_exists") {
      return { ok: false, failure: { kind: "already_enrolled" } };
    }
    return { ok: true, enrollmentId: outcome.enrollmentId };
  }
}
~~~

Adapter cần trả ID của enrollment vừa tạo; nếu unique constraint tương ứng với cặp `courseId + learnerId` bị vi phạm, adapter có thể ánh xạ chính xác thành `already_exists`. Điều quan trọng là core trả **failure kind**, không trả câu thông báo hoặc key của một thư viện i18n.

Nếu một thao tác dự kiến có nhiều kết quả, union type giúp compiler yêu cầu xử lý đủ nhánh. Không nên biến mọi lỗi thành `{ ok: false, message: string }` vì caller lại phải phân tích chuỗi.

### 4.1. Không bắt và chuyển mọi exception thành business failure

Không viết:

~~~ts
try {
  return await repository.create(command);
} catch {
  return { ok: false, failure: { kind: "already_enrolled" } };
}
~~~

Nếu database đang mất kết nối, kết quả “đã đăng ký” là sai. Chỉ chuyển một lỗi kỹ thuật thành kết quả nghiệp vụ khi adapter có bằng chứng chắc chắn về nguyên nhân, chẳng hạn unique constraint tương ứng với cặp `courseId + learnerId` bị vi phạm. Các lỗi còn lại cần được giữ nguyên hoặc phân loại thành lỗi hạ tầng có chủ đích.

## 5. Bản địa hóa thuộc presentation boundary

Core không nên import `i18next`, đọc `Accept-Language`, gọi `t("course.closed")` hoặc lưu câu tiếng Việt trong entity. Cùng một failure code có thể được trình bày bằng nhiều ngôn ngữ:

~~~ts
// src/presentation/messages.ts
export type Locale = "vi" | "en";
export type PublicErrorCode =
  | "COURSE_NOT_FOUND"
  | "ENROLLMENT_CLOSED"
  | "ALREADY_ENROLLED"
  | "UNEXPECTED_ERROR";

const messages: Record<
  Locale,
  Record<PublicErrorCode, string>
> = {
  vi: {
    COURSE_NOT_FOUND: "Không tìm thấy khóa học.",
    ENROLLMENT_CLOSED: "Khóa học hiện không nhận đăng ký.",
    ALREADY_ENROLLED: "Bạn đã đăng ký khóa học này.",
    UNEXPECTED_ERROR: "Đã có lỗi xảy ra. Vui lòng thử lại sau.",
  },
  en: {
    COURSE_NOT_FOUND: "The course could not be found.",
    ENROLLMENT_CLOSED: "Enrollment for this course is closed.",
    ALREADY_ENROLLED: "You are already enrolled in this course.",
    UNEXPECTED_ERROR: "Something went wrong. Please try again later.",
  },
};

export function errorMessage(
  code: PublicErrorCode,
  locale: Locale,
): string {
  return messages[locale][code] ?? messages.vi.UNEXPECTED_ERROR;
}
~~~

Ở ví dụ này, UI/presentation adapter sở hữu translation catalog. Trong sản phẩm lớn, catalog thường được đưa vào hệ thống i18n có hỗ trợ pluralization, interpolation, fallback locale và quản lý bản dịch. Vẫn giữ nguyên nguyên tắc: **core không phụ thuộc công cụ dịch**.

### 5.1. Chọn locale có kiểm soát

Locale có thể đến từ thiết lập tài khoản, tùy chọn ứng dụng hoặc `Accept-Language`. Không đưa một chuỗi bất kỳ từ header vào làm key dịch. Chọn một locale trong danh sách hỗ trợ và có fallback:

~~~ts
type Locale = "vi" | "en";

export function chooseLocale(
  preferred: string | undefined,
): Locale {
  const normalized = preferred?.trim().toLowerCase();
  if (normalized === "en" || normalized?.startsWith("en-")) {
    return "en";
  }
  return "vi";
}
~~~

Đây là cách đơn giản hóa cho ví dụ. Production nên dùng parser `Accept-Language` hiểu quality value (`q=`), thứ tự ưu tiên và wildcard; đồng thời ưu tiên locale mà người dùng đã chọn trong tài khoản nếu sản phẩm có chính sách đó.

### 5.2. Chỉ dịch nội dung dành cho người dùng

Một thông báo tốt thường:

- Nêu điều gì đã xảy ra bằng từ ngữ trung tính.
- Hướng dẫn bước tiếp theo khi có thể.
- Không đổ lỗi hoặc đưa tên bảng, class, endpoint hay nhà cung cấp.
- Không chứa stack trace, SQL, secret, token hoặc dữ liệu cá nhân của người khác.

Ví dụ:

| Tình huống | Thông báo phù hợp | Không nên hiển thị |
| --- | --- | --- |
| Khóa học đã đóng | “Khóa học hiện không nhận đăng ký.” | `EnrollmentClosedException at RegisterEnrollment.ts:42` |
| Hết phiên đăng nhập | “Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.” | `JWT signature validation failed` |
| Lỗi máy chủ | “Đã có lỗi xảy ra. Mã tham chiếu: req-...” | `ECONNRESET db-prod-02:5432` |
| Dữ liệu không hợp lệ | “Ngày bắt đầu không hợp lệ.” | Toàn bộ request body người dùng gửi |

Thông báo “thử lại sau” chỉ phù hợp khi thao tác có thể thử lại an toàn. Với thanh toán hoặc tạo đơn, UI cần nói rõ trạng thái chưa xác định và khuyến khích kiểm tra trạng thái trước khi gửi lại nếu hệ thống chưa có idempotency.

## 6. API trả code ổn định; UI quyết định câu chữ

Một API phục vụ nhiều client có thể trả error envelope gọn:

~~~json
{
  "error": {
    "code": "ENROLLMENT_CLOSED",
    "requestId": "req_01J..."
  }
}
~~~

`code` là hợp đồng máy có thể xử lý; `requestId` giúp hỗ trợ tìm log. UI dùng catalog bản dịch của mình để hiển thị. Cách này tránh yêu cầu server và mọi client phải phát hành cùng một bộ ngôn ngữ.

Nếu sản phẩm cần API trả thông báo đã dịch (ví dụ client rất mỏng hoặc email do server render), presentation adapter có thể thêm `message` theo locale đã thương lượng. **Không thay thế code bằng message**; consumer vẫn nên dựa vào code để xử lý.

Ví dụ HTTP mapper:

~~~ts
// src/adapters/http/register-error-mapper.ts
import type { RegisterFailure } from
  "../../core/application/register-enrollment";

export type PublicFailure = Readonly<{
  status: number;
  code:
    | "COURSE_NOT_FOUND"
    | "ENROLLMENT_CLOSED"
    | "ALREADY_ENROLLED";
}>;

export function toPublicFailure(
  failure: RegisterFailure,
): PublicFailure {
  switch (failure.kind) {
    case "course_not_found":
      return { status: 404, code: "COURSE_NOT_FOUND" };
    case "enrollment_closed":
      return { status: 409, code: "ENROLLMENT_CLOSED" };
    case "already_enrolled":
      return { status: 409, code: "ALREADY_ENROLLED" };
    default: {
      const exhaustive: never = failure;
      return exhaustive;
    }
  }
}
~~~

Controller gọi use case rồi chuyển failure thành status/code. Nó không sửa failure thành câu dịch và không phân tích `Error.message`.

### 6.1. Error response không phải nơi chứa debug detail

Một response công khai nên giới hạn ở:

- HTTP status và error code ổn định.
- Field issues đã được allowlist nếu lỗi validation.
- Request/correlation ID để người dùng gửi cho bộ phận hỗ trợ.
- Thông báo an toàn nếu API có yêu cầu trả localized message.

Không trả `error.message`, `error.stack`, SQL, tên bảng, hostname nội bộ, file path, credential, request header hoặc payload thô. Cũng không đưa trực tiếp exception object vào JSON serializer.

## 7. Exception bất ngờ được xử lý tập trung

Expected failure đã được use case trả dưới dạng kết quả. Exception bất ngờ đi tới một **centralized error handler** ở inbound adapter. Handler chịu trách nhiệm ghi log và tạo response chung:

~~~ts
// src/adapters/http/error-handler.ts
export interface StructuredLogger {
  error(
    fields: Readonly<Record<string, unknown>>,
    message: string,
  ): void;
}

export type ErrorContext = Readonly<{
  requestId: string;
  routeTemplate: string;
}>;

export type SafeErrorResponse = Readonly<{
  status: 500;
  body: {
    error: {
      code: "UNEXPECTED_ERROR";
      requestId: string;
    };
  };
}>;

export function handleUnexpectedError(
  error: unknown,
  context: ErrorContext,
  logger: StructuredLogger,
): SafeErrorResponse {
  const normalized = error instanceof Error
    ? error
    : new Error("A non-Error value was thrown");

  logger.error(
    {
      err: normalized,
      requestId: context.requestId,
      routeTemplate: context.routeTemplate,
    },
    "Unhandled request failure",
  );

  return {
    status: 500,
    body: {
      error: {
        code: "UNEXPECTED_ERROR",
        requestId: context.requestId,
      },
    },
  };
}
~~~

Ví dụ trả response chung nhưng log giữ exception object cho hệ thống log xử lý stack. Trong production, logger cần serializer/redaction phù hợp; exception message và stack đôi khi cũng chứa query, token hoặc dữ liệu do provider trả về. Không log toàn bộ request body/header theo mặc định.

Ví dụ handler trên chọn 500 cho exception không phân loại. Nếu một inbound boundary nhận diện được lỗi phụ thuộc tạm thời theo một hợp đồng an toàn, nó có thể ánh xạ sang 503; không nên kiểm tra chuỗi `error.message` để đoán loại lỗi hoặc import exception class riêng của driver vào core.

### 7.1. Không bắt exception quá sớm

Không cần bọc mọi dòng trong use case bằng `try/catch` chỉ để log rồi `throw error` lại. Làm vậy tạo nhiều log trùng và trộn trách nhiệm. Chỉ bắt exception tại nơi có thể:

- Chuyển một lỗi kỹ thuật đã biết thành kết quả/hợp đồng phù hợp.
- Thực hiện cleanup hoặc compensation cần thiết.
- Bổ sung context có giá trị mà không làm lộ dữ liệu.
- Thay đổi cách phục hồi hoặc retry theo chính sách rõ ràng.

Nếu không có hành động xử lý cụ thể, để exception nổi lên centralized handler. Với Express 5, lỗi từ async handler được chuyển tới error middleware theo cơ chế framework; với Express 4 cần wrapper/forward promise rejection rõ ràng. Các framework khác cũng có pipeline tương đương.

## 8. Structured logging, correlation ID và redaction

Một log hữu ích cần cho biết **điều gì xảy ra, ở request nào, tại boundary nào**, mà không ghi tràn dữ liệu người dùng.

Ví dụ log có cấu trúc:

~~~json
{
  "level": "error",
  "event": "request.unhandled_failure",
  "requestId": "req_01J...",
  "routeTemplate": "POST /api/courses/:courseId/enrollments",
  "errorName": "DatabaseUnavailableError",
  "dependency": "enrollment-store",
  "traceId": "trace_...",
  "message": "Enrollment persistence failed"
}
~~~

Đây là ví dụ đã lược bỏ chi tiết stack; log thực tế có thể lưu stack ở hệ thống được phân quyền. `requestId` nên được tạo tại edge hoặc server nếu chưa có. Nếu nhận ID từ client, cần kiểm tra định dạng/độ dài và không dùng giá trị tùy ý làm nhãn metric có cardinality không giới hạn.

### 8.1. Những dữ liệu không nên log mặc định

- `Authorization`, cookie, session ID, access/refresh token, API key.
- Mật khẩu, OTP, thông tin thanh toán và secret.
- Toàn bộ request/response body nếu chứa dữ liệu cá nhân hoặc nội dung học viên.
- Dữ liệu định danh không cần thiết cho chẩn đoán.
- Raw SQL có bind value nhạy cảm hoặc response nguyên bản từ provider.

Ưu tiên log route template thay cho URL đầy đủ nếu URL có token hoặc dữ liệu nhạy cảm; dùng ID nội bộ đã được phép hoặc pseudonymous identifier khi cần tương quan. Cấu hình redaction ở logger và gateway, nhưng **không xem redaction là lý do để log mọi thứ**.

### 8.2. Log, metric và trace phục vụ câu hỏi khác nhau

| Công cụ | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Log** | Một request cụ thể đã xảy ra điều gì? | Exception, requestId, dependency |
| **Metric** | Vấn đề xảy ra thường xuyên đến mức nào? | Số 5xx, latency, timeout rate |
| **Trace** | Thời gian và quan hệ giữa các service ra sao? | HTTP → use case → database |

Không nhét request ID duy nhất vào metric label vì tạo quá nhiều series. Dùng metric có nhãn giới hạn như route template, status class, dependency và environment.

## 9. UI xử lý lỗi bằng code, không bằng exception text

Client nên có một danh sách mã lỗi được biết và một fallback cho code mới/chưa hỗ trợ:

File minh họa `src/ui/error-message.ts`:

~~~ts
// Ví dụ ở web/mobile presentation layer.
type UiErrorCode =
  | "COURSE_NOT_FOUND"
  | "ENROLLMENT_CLOSED"
  | "ALREADY_ENROLLED"
  | "UNEXPECTED_ERROR";

const uiMessages = {
  vi: {
    COURSE_NOT_FOUND: "Không tìm thấy khóa học.",
    ENROLLMENT_CLOSED: "Khóa học hiện không nhận đăng ký.",
    ALREADY_ENROLLED: "Bạn đã đăng ký khóa học này.",
    UNEXPECTED_ERROR: "Đã có lỗi xảy ra. Vui lòng thử lại sau.",
  },
  en: {
    COURSE_NOT_FOUND: "The course could not be found.",
    ENROLLMENT_CLOSED: "Enrollment for this course is closed.",
    ALREADY_ENROLLED: "You are already enrolled in this course.",
    UNEXPECTED_ERROR: "Something went wrong. Please try again later.",
  },
} satisfies Record<"vi" | "en", Record<UiErrorCode, string>>;

export function messageForApiError(
  code: string,
  locale: "vi" | "en",
): string {
  if (Object.prototype.hasOwnProperty.call(uiMessages[locale], code)) {
    return uiMessages[locale][code as UiErrorCode];
  }
  return uiMessages[locale].UNEXPECTED_ERROR;
}
~~~

Trong ứng dụng thật, `code` từ mạng phải được parse từ `unknown`, không ép kiểu mù. Nếu API trả code mới mà client cũ chưa biết, UI vẫn hiển thị fallback thay vì trống hoặc crash.

Một component React có thể hiển thị:

~~~tsx
function EnrollmentError({
  code,
  locale,
}: {
  code: string;
  locale: "vi" | "en";
}) {
  return (
    <div role="alert">
      <p>{messageForApiError(code, locale)}</p>
      {code === "UNEXPECTED_ERROR" && (
        <p>Hãy cung cấp mã yêu cầu cho bộ phận hỗ trợ.</p>
      )}
    </div>
  );
}
~~~

Không render stack trace hoặc `error.message` từ server. Nếu UI muốn hiển thị hành động tiếp theo (đăng nhập lại, chọn khóa khác, thử lại), hãy quyết định từ code/metadata có kiểu thay vì so khớp câu dịch.

## 10. Kiểm thử: giữ code ổn định và ngăn rò debug

### 10.1. Unit test use case không phụ thuộc locale

~~~ts
import { describe, expect, it } from "vitest";
import { RegisterEnrollment } from
  "../src/core/application/register-enrollment";

describe("RegisterEnrollment", () => {
  it("trả failure có kiểu khi khóa học đã đóng", async () => {
    const useCase = new RegisterEnrollment(
      {
        async findById() {
          return { id: "CLEAN-101", status: "closed" as const };
        },
      },
      {
        async create() {
          return {
            kind: "created" as const,
            enrollmentId: "enr-1",
          };
        },
      },
    );

    await expect(useCase.execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
    })).resolves.toEqual({
      ok: false,
      failure: { kind: "enrollment_closed" },
    });
  });
});
~~~

Test chỉ kiểm tra quyết định ứng dụng; không cần khởi tạo translation catalog hay HTTP framework.

### 10.2. Test mapping và bản địa hóa

~~~ts
import { describe, expect, it } from "vitest";
import { errorMessage } from "../src/presentation/messages";
import { messageForApiError } from "../src/ui/error-message";
import { toPublicFailure } from
  "../src/adapters/http/register-error-mapper";

describe("error presentation", () => {
  it("giữ mã HTTP ổn định cho enrollment_closed", () => {
    expect(toPublicFailure({ kind: "enrollment_closed" })).toEqual({
      status: 409,
      code: "ENROLLMENT_CLOSED",
    });
  });

  it("dịch cùng một code theo locale", () => {
    expect(errorMessage("ENROLLMENT_CLOSED", "vi"))
      .toBe("Khóa học hiện không nhận đăng ký.");
    expect(errorMessage("ENROLLMENT_CLOSED", "en"))
      .toBe("Enrollment for this course is closed.");
  });

  it("dùng thông báo chung khi client gặp code chưa biết", () => {
    expect(messageForApiError("NEW_SERVER_ERROR", "vi"))
      .toBe("Đã có lỗi xảy ra. Vui lòng thử lại sau.");
  });
});
~~~

Nếu translation catalog được quản lý bởi thư viện i18n, test tương đương có thể kiểm tra key và fallback locale thay vì import object trực tiếp.

### 10.3. Test unexpected exception không lộ stack ra response

~~~ts
import { describe, expect, it, vi } from "vitest";
import { handleUnexpectedError } from
  "../src/adapters/http/error-handler";

describe("handleUnexpectedError", () => {
  it("log lỗi nội bộ nhưng trả response an toàn", () => {
    const logger = { error: vi.fn() };
    const internalError = new Error("SQL password=secret-value");

    const response = handleUnexpectedError(
      internalError,
      {
        requestId: "req-123",
        routeTemplate: "POST /api/courses/:courseId/enrollments",
      },
      logger,
    );

    expect(response).toEqual({
      status: 500,
      body: {
        error: {
          code: "UNEXPECTED_ERROR",
          requestId: "req-123",
        },
      },
    });

    const serializedResponse = JSON.stringify(response);
    expect(serializedResponse).not.toContain("SQL password");
    expect(serializedResponse).not.toContain("secret-value");
    expect(serializedResponse).not.toContain("stack");
    expect(logger.error).toHaveBeenCalledTimes(1);
  });
});
~~~

Test trên chứng minh response không chứa chi tiết exception. Nó không chứng minh logger đã redaction mọi secret; cần test cấu hình serializer/redaction của logger riêng bằng dữ liệu mẫu, đồng thời kiểm tra quyền truy cập và retention của hệ thống log.

### 10.4. Integration test qua HTTP boundary

Kiểm thử endpoint thật nên xác minh:

- Business failure trả đúng status và public error code.
- Accept-Language/locale hoặc UI locale cho ra thông báo mong muốn nếu server chịu trách nhiệm dịch.
- Exception từ repository trả 500/503 theo chính sách, có request ID và không chứa stack.
- Log có correlation ID và exception class, nhưng không có authorization header hoặc body nhạy cảm.
- Client không biết code mới vẫn hiển thị fallback.

Đừng chỉ test hàm mapper. Middleware, async error forwarding, response serializer và logging plugin là các phần có thể thay đổi hành vi ở runtime.

## 11. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Dùng câu `Error.message` làm mã lỗi | Đổi câu chữ hoặc dịch làm hỏng client | Dùng typed failure/public code |
| Core chứa câu tiếng Việt/tiếng Anh | Domain phụ thuộc presentation và locale | Dịch tại UI/presentation |
| Dùng exception cho mọi kết quả nghiệp vụ | Control flow khó đọc, log nhiễu | Dùng result union cho expected failures |
| Bắt mọi exception rồi trả “không tìm thấy” | Che lỗi database/network thành kết quả sai | Phân loại và chỉ chuyển lỗi có bằng chứng |
| Trả stack trace cho client | Lộ cấu trúc nội bộ và dữ liệu nhạy cảm | Generic response + request ID |
| Log toàn bộ request | Có thể lưu token, PII và nội dung riêng tư | Structured logging, allowlist và redaction |
| Dịch lỗi ở repository | Persistence adapter biết ngôn ngữ UI | Trả kết quả kỹ thuật/ứng dụng có kiểu |
| UI so khớp message để chọn hành động | Thay đổi bản dịch làm sai logic | Dựa vào error code ổn định |
| Ghi log cùng một exception ở mọi tầng | Nhiều bản ghi trùng, khó điều tra | Log tại boundary có đủ context |
| Chỉ test thông báo tiếng Việt | Không bảo vệ code/status và fallback | Test code, mapping, locale và unknown code |

## 12. Quy trình thiết kế lỗi cho một use case

1. **Liệt kê kết quả dự kiến:** điều kiện nghiệp vụ nào có thể xảy ra bình thường?
2. **Định nghĩa typed result/failure:** dùng union type hoặc result object, không dùng message làm logic.
3. **Giữ exception cho điều bất ngờ:** lỗi hạ tầng, lỗi lập trình và tình huống không thể tiếp tục.
4. **Ánh xạ tại inbound adapter:** application failure → HTTP status/public code; exception → centralized handler.
5. **Chọn nơi bản địa hóa:** UI client hoặc presentation adapter, có whitelist locale và fallback.
6. **Định nghĩa response an toàn:** code, field issues đã lọc, request ID và thông báo nếu cần.
7. **Ghi log có cấu trúc:** exception, route template, request/trace ID, dependency; redaction dữ liệu nhạy cảm.
8. **Kiểm thử các boundary:** use case, mapper, translations, unexpected handler và HTTP integration.

### Checklist review

- Core có trả ý nghĩa lỗi thay vì câu thông báo?
- Expected business failure có bị dùng exception không cần thiết?
- Lỗi database/network có bị giả thành lỗi nghiệp vụ không?
- Error code có ổn định và được tài liệu hóa cho consumer?
- UI dịch theo locale hỗ trợ và có fallback cho code mới?
- Response có loại bỏ stack, SQL, path, hostname và secret?
- Log có request/correlation ID và route template hữu ích?
- Logger có redaction và giới hạn quyền truy cập/retention?
- Có tránh log token, mật khẩu, payment data và raw body?
- Có test cả expected failure, localization, unexpected exception và response không rò debug?

## 13. Bài tập vận dụng

**Tình huống A — Khóa học đã đóng:** Use case trả `enrollment_closed`. Thiết kế HTTP code, thông báo tiếng Việt/Anh và hành vi UI mà không đưa chuỗi dịch vào core.

**Tình huống B — Database timeout:** Repository ném lỗi kết nối. Vì sao không trả `course_not_found`? Thông tin nào cần log và response công khai nên chứa gì?

**Tình huống C — Client gặp error code mới:** Ứng dụng di động cũ chưa biết `ENROLLMENT_REQUIRES_APPROVAL`. Thiết kế fallback sao cho UI không crash và vẫn giữ được request ID.

**Tình huống D — Secret xuất hiện trong exception message:** Một SDK đưa token vào lỗi. Làm sao giảm nguy cơ secret đi vào log và bảo đảm nó không xuất hiện trong response?

**Gợi ý:** (A) failure code ổn định, 409 và translation catalog; (B) giữ lỗi hạ tầng, log có kiểm soát và trả lỗi chung 500/503; (C) unknown code → thông báo chung, không suy đoán từ message; (D) cấu hình redaction/serializer, lọc context và không serialize exception ra response.

## 14. Kết luận

**Thông báo người dùng, mã lỗi và chi tiết debug phục vụ ba mục đích khác nhau.** Domain/use case nên mô tả kết quả nghiệp vụ bằng kiểu dữ liệu ổn định; UI/presentation adapter dịch mã đó thành câu phù hợp locale; centralized error handler ghi nhận exception bất ngờ với correlation ID và trả response an toàn.

Giữ ranh giới này giúp thay câu chữ, thêm ngôn ngữ hoặc thay framework mà không sửa chính sách nghiệp vụ. Đồng thời, client có hợp đồng lỗi ổn định để xử lý, còn đội phát triển có log đủ hữu ích để điều tra mà không phải phơi bày chi tiết nội bộ cho người dùng.
