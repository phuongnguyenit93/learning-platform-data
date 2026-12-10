# Kiểm tra định dạng, dữ liệu bắt buộc và giới hạn kích thước tại adapter đầu vào

## 1. Adapter đầu vào là hàng rào đầu tiên của ứng dụng

Trong Clean Architecture, adapter đầu vào nhận dữ liệu từ HTTP, CLI, message broker hoặc một giao diện khác rồi chuyển nó thành input mà use case hiểu. Dữ liệu bên ngoài luôn cần được xem là **chưa đáng tin cậy**: field có thể thiếu, sai kiểu, sai định dạng, quá dài, quá lớn hoặc đến từ một nguồn không được phép.

Adapter cần binding, parsing và kiểm tra hợp đồng trước khi gọi use case. Ví dụ, endpoint ghi danh khóa học có thể nhận:

~~~http
POST /api/courses/CLEAN-101/enrollments
Content-Type: application/json
Authorization: Bearer <token>

{
  "startDate": "2026-12-15",
  "note": "Tôi muốn tham gia lớp học buổi tối."
}
~~~

Trước khi chuyển thành command, adapter cần bảo đảm:

- `courseId` có mặt ở path và đúng định dạng ID công bố.
- Người gọi đã được xác thực; `learnerId` lấy từ principal tin cậy.
- Body là JSON object đúng cấu trúc.
- `startDate` là field bắt buộc, có kiểu string và đúng định dạng ngày.
- `note` nếu có phải là string và nằm trong giới hạn độ dài.
- Toàn bộ request nằm trong giới hạn kích thước cho phép.

Những kiểm tra này bảo vệ **hợp đồng đầu vào và tài nguyên hệ thống**. Chúng không thay thế chính sách miền như khóa học có đang mở ghi danh hay ngày yêu cầu có nằm trong thời gian ghi danh không.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt binding, parsing, validation cấu trúc/định dạng và quyết định nghiệp vụ.
2. Kiểm tra field bắt buộc, kiểu dữ liệu, format, độ dài và kích thước request tại inbound adapter.
3. Giới hạn payload trước khi tiêu thụ quá nhiều bộ nhớ hoặc CPU.
4. Chuyển lỗi đầu vào thành response ổn định mà không làm lộ dữ liệu nhạy cảm.
5. Chuyển dữ liệu đã kiểm tra thành command và Value Object cho use case.
6. Viết unit test cho parser/controller và test tích hợp cho middleware giới hạn request.

## 2. Phân biệt validation theo từng tầng

Từ “validation” thường được dùng cho nhiều loại kiểm tra. Đặt chúng đúng tầng giúp controller không trở thành nơi chứa toàn bộ chính sách.

| Công việc | Câu hỏi | Ví dụ | Vị trí phù hợp |
| --- | --- | --- | --- |
| **Binding** | Dữ liệu đến từ đâu? | Lấy `courseId` từ path, `startDate` từ body, actor từ principal | Inbound adapter |
| **Parsing** | Chuyển representation thành kiểu nào? | Chuỗi ngày thành `LocalDate`, query string thành số nguyên | Adapter/Value Object |
| **Validation hợp đồng** | Request có đúng schema và giới hạn đã công bố? | Field bắt buộc, kiểu, pattern, độ dài, số phần tử | Inbound adapter/schema validator |
| **Invariant miền** | Giá trị có thể tồn tại hợp lệ trong domain không? | Ngày lịch có thật, số tiền không âm, số bài hoàn thành không vượt tổng | Value Object/entity |
| **Quyết định nghiệp vụ** | Tác vụ có được phép thực hiện theo trạng thái hiện tại? | Khóa học đã mở ghi danh, người học đủ điều kiện, còn chỗ | Use case/domain |
| **Authorization** | Actor có quyền làm việc này trên tài nguyên? | Người học chỉ xem/ghi danh trong phạm vi được phép | Security adapter và application policy theo yêu cầu |

Ví dụ với `startDate = "2026-02-30"`:

- Adapter kiểm tra trường tồn tại, là string và có hình thức `YYYY-MM-DD`.
- Value Object kiểm tra đó có phải ngày lịch thực hay không.
- Use case/domain kiểm tra ngày có nằm trong cửa sổ ghi danh không.

Đây là ba câu hỏi khác nhau. Một chuỗi đúng format chưa chắc là ngày hợp lệ; một ngày hợp lệ chưa chắc được phép theo chính sách của khóa học.

**TypeScript type không phải runtime validation.** Khai báo `type RequestBody = { startDate: string }` không bảo đảm client gửi đúng object. JSON parse ra `unknown`; adapter phải kiểm tra trước khi ép kiểu hoặc tạo command.

## 3. Xác định hợp đồng request trước khi viết controller

Với endpoint ghi danh trong bài:

| Vị trí | Field | Quy tắc đầu vào |
| --- | --- | --- |
| Path | `courseId` | Bắt buộc; 3–64 ký tự; chữ in hoa, số và dấu gạch nối; không nhận chuỗi rỗng |
| Principal | `learnerId` | Bắt buộc; lấy từ middleware xác thực, không lấy từ body |
| JSON body | `startDate` | Bắt buộc; string theo `YYYY-MM-DD`; ngày lịch phải tồn tại |
| JSON body | `note` | Tùy chọn; string tối đa 500 ký tự Unicode |
| HTTP body | Toàn payload | Tối đa 16 KiB sau khi giải nén |
| HTTP header | Content-Type | Phải là `application/json` cho endpoint này |

Hợp đồng cũng cần quyết định **field không biết có được phép hay không**. Trong ví dụ, parser từ chối field lạ. Cách này phát hiện lỗi chính tả như `startdate` và tránh vô tình chấp nhận field nhạy cảm mà server không hỗ trợ. Một API khác có thể bỏ qua field lạ để tăng khả năng tương thích, nhưng phải chọn rõ và kiểm thử hành vi đó.

Không tự động chuyển mọi giá trị sang kiểu mong muốn. Ví dụ `"7"` không nhất thiết tương đương số `7`; ép kiểu ngầm có thể làm hợp đồng mơ hồ. Hãy chỉ hỗ trợ coercion nếu API công bố rõ.

## 4. Giới hạn kích thước phải được áp dụng trước khi xử lý sâu

Validation field sau khi đã parse JSON không đủ để chống request quá lớn. Một body nhiều megabyte có thể tiêu thụ bộ nhớ trước khi controller bắt đầu chạy. Cần giới hạn ở **proxy/gateway và HTTP server/body parser**, sau đó mới kiểm tra từng field.

### 4.1. Các giới hạn nên xác định

| Thành phần | Ví dụ giới hạn | Mục đích |
| --- | --- | --- |
| Request body | 16 KiB cho endpoint JSON nhỏ | Hạn chế bộ nhớ và chi phí parse |
| Chuỗi `note` | 500 ký tự Unicode | Bảo vệ hợp đồng và giới hạn lưu trữ |
| Path/query | Giới hạn độ dài URL và từng query parameter | Tránh input cực dài |
| Pagination | `limit` từ 1 đến 50 | Tránh query và response quá lớn |
| Array | Tối đa 100 phần tử nếu hợp đồng cần | Giới hạn số object cần kiểm tra |
| Header | Giới hạn tổng kích thước và số lượng header tại server/proxy | Tránh request header quá lớn |
| Upload | Giới hạn byte, loại file và số file khi streaming | Tránh tải file lớn vào memory |
| Nested JSON | Giới hạn độ sâu/số node nếu parser/schema hỗ trợ | Tránh cấu trúc lồng nhau gây tốn CPU/stack |

Các con số trên là **giá trị minh họa**. Hãy chọn theo nghiệp vụ, hạ tầng và tải thực tế; một endpoint upload video cần giới hạn khác endpoint ghi danh.

### 4.2. Không chỉ tin Content-Length

`Content-Length` có thể thiếu hoặc không đáng tin trong một số kiểu truyền. Server phải áp giới hạn trên **số byte thực tế đọc từ stream**. Nếu hỗ trợ compression, cần quan tâm kích thước sau giải nén vì một payload nhỏ có thể nở thành dữ liệu lớn.

Đối với multipart/file upload, nên stream tới storage tạm hoặc object storage với giới hạn byte, không đọc toàn bộ file vào RAM rồi mới kiểm tra. Kiểm tra extension hoặc MIME do client gửi không chứng minh nội dung file an toàn; khi cần, phải kiểm tra signature/nội dung ở adapter chuyên biệt.

### 4.3. Middleware HTTP là nơi phù hợp cho giới hạn toàn request

Ví dụ Express:

~~~ts
import express from "express";

const app = express();
const apiRouter = express.Router();

// Body parser giới hạn kích thước trước khi controller xử lý.
app.use(express.json({
  limit: "16kb",
  strict: true,
}));

const requireJsonContentType: express.RequestHandler = (req, res, next) => {
  if (!req.is("application/json")) {
    return res.status(415).json({
      error: { code: "UNSUPPORTED_MEDIA_TYPE" },
    });
  }
  next();
};

// Handler adapter này được tạo ở composition root.
declare const createEnrollmentHandler: express.RequestHandler;

// Chỉ endpoint nhận JSON mới yêu cầu Content-Type này.
apiRouter.post(
  "/courses/:courseId/enrollments",
  requireJsonContentType,
  createEnrollmentHandler,
);
app.use("/api", apiRouter);

// Error handler đặt sau route để ánh xạ lỗi parser/size.
const bodyParserErrorHandler: express.ErrorRequestHandler =
  (error, _req, res, next) => {
  const parserError = error as { type?: string };

  if (parserError.type === "entity.too.large") {
    return res.status(413).json({
      error: { code: "REQUEST_TOO_LARGE" },
    });
  }
  if (parserError.type === "entity.parse.failed") {
    return res.status(400).json({
      error: { code: "MALFORMED_JSON" },
    });
  }
  return next(error);
};
app.use(bodyParserErrorHandler);
~~~

Đây là ví dụ Express; kiểu khai báo middleware có thể cần bổ sung theo phiên bản và cấu hình TypeScript của dự án. Route vẫn cần kiểm tra Content-Type, schema và các giới hạn field. **Body limit không thay thế validation từng field.**

Nếu framework có schema validation tích hợp, có thể dùng JSON Schema, Ajv, Zod hoặc Valibot. Dù dùng thư viện nào, hãy giữ schema ở inbound adapter và chuyển dữ liệu hợp lệ sang command/application type; không để core phụ thuộc thư viện HTTP validation.

## 5. Tạo Value Object cho ngày lịch

Adapter kiểm tra format, còn Value Object bảo vệ tính hợp lệ của ngày ở phía domain. Điều này quan trọng vì use case có thể được gọi từ CLI hoặc message consumer không đi qua HTTP parser.

File minh họa `src/core/domain/local-date.ts`:

~~~ts
export class InvalidLocalDateError extends Error {
  constructor() {
    super("INVALID_LOCAL_DATE");
  }
}

export class LocalDate {
  private constructor(readonly iso: string) {}

  static fromIso(value: string): LocalDate {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
      throw new InvalidLocalDateError();
    }

    const parsed = new Date(`${value}T00:00:00.000Z`);
    if (
      !Number.isFinite(parsed.getTime()) ||
      parsed.toISOString().slice(0, 10) !== value
    ) {
      throw new InvalidLocalDateError();
    }
    return new LocalDate(value);
  }

  isBefore(other: LocalDate): boolean {
    return this.iso < other.iso;
  }

  isAfter(other: LocalDate): boolean {
    return this.iso > other.iso;
  }
}
~~~

Với chuỗi chuẩn hóa `YYYY-MM-DD` đã được xác nhận là ngày lịch hợp lệ, so sánh theo thứ tự từ điển tương ứng với thứ tự ngày. Không dùng cách này cho ngày giờ có timezone hoặc format khác.

Value Object không thay thế việc kiểm tra schema của request: adapter vẫn cần trả lỗi field `startDate` rõ ràng khi client gửi số, object hoặc chuỗi sai format. Value Object đảm bảo bất biến cho mọi caller của core.

## 6. Parser ở inbound adapter: từ unknown thành command

Parser không nên trả trực tiếp object JSON cho use case. Nó kiểm tra các nguồn dữ liệu, thu thập lỗi theo field và chỉ tạo command khi tất cả điều kiện đầu vào đạt.

File minh họa `src/adapters/http/create-enrollment-input.ts`:

~~~ts
import { LocalDate, InvalidLocalDateError } from
  "../../core/domain/local-date";
import type { CreateEnrollmentCommand } from
  "../../core/application/create-enrollment";

export type ValidationIssue = Readonly<{
  path: string;
  code:
    | "REQUIRED"
    | "INVALID_TYPE"
    | "INVALID_FORMAT"
    | "INVALID_DATE"
    | "OUT_OF_RANGE"
    | "UNKNOWN_FIELD";
}>;

export type ParseResult =
  | { kind: "ok"; command: CreateEnrollmentCommand }
  | { kind: "unauthenticated" }
  | { kind: "invalid"; issues: readonly ValidationIssue[] };
export type ParseFailure = Exclude<ParseResult, { kind: "ok" }>;

export type IncomingRequest = Readonly<{
  params: unknown;
  body: unknown;
  principal?: Readonly<{ learnerId?: unknown }>;
}>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

export function parseCreateEnrollmentInput(
  request: IncomingRequest,
): ParseResult {
  const learnerId = request.principal?.learnerId;
  if (typeof learnerId !== "string" || !learnerId.trim()) {
    return { kind: "unauthenticated" };
  }

  const issues: ValidationIssue[] = [];
  const params = isRecord(request.params) ? request.params : {};
  const rawCourseId = params.courseId;
  let courseId = "";

  if (typeof rawCourseId !== "string") {
    issues.push({ path: "params.courseId", code: "REQUIRED" });
  } else {
    courseId = rawCourseId.trim();
    if (!/^[A-Z0-9][A-Z0-9-]{2,63}$/.test(courseId)) {
      issues.push({
        path: "params.courseId",
        code: "INVALID_FORMAT",
      });
    }
  }

  if (!isRecord(request.body)) {
    issues.push({ path: "body", code: "INVALID_TYPE" });
    return { kind: "invalid", issues };
  }

  const allowedFields = new Set(["startDate", "note"]);
  for (const key of Object.keys(request.body)) {
    if (!allowedFields.has(key)) {
      issues.push({
        path: `body.${key}`,
        code: "UNKNOWN_FIELD",
      });
    }
  }

  let startDate: LocalDate | undefined;
  const rawStartDate = request.body.startDate;
  if (rawStartDate === undefined) {
    issues.push({ path: "body.startDate", code: "REQUIRED" });
  } else if (typeof rawStartDate !== "string") {
    issues.push({ path: "body.startDate", code: "INVALID_TYPE" });
  } else if (!/^\d{4}-\d{2}-\d{2}$/.test(rawStartDate)) {
    issues.push({ path: "body.startDate", code: "INVALID_FORMAT" });
  } else {
    try {
      startDate = LocalDate.fromIso(rawStartDate);
    } catch (error) {
      if (error instanceof InvalidLocalDateError) {
        issues.push({ path: "body.startDate", code: "INVALID_DATE" });
      } else {
        throw error;
      }
    }
  }

  let note: string | undefined;
  const rawNote = request.body.note;
  if (rawNote !== undefined) {
    if (typeof rawNote !== "string") {
      issues.push({ path: "body.note", code: "INVALID_TYPE" });
    } else {
      note = rawNote.trim();
      if (Array.from(note).length > 500) {
        issues.push({ path: "body.note", code: "OUT_OF_RANGE" });
      }
      if (!note) note = undefined;
    }
  }

  if (issues.length > 0 || !startDate) {
    return { kind: "invalid", issues };
  }

  return {
    kind: "ok",
    command: {
      courseId,
      learnerId: learnerId.trim(),
      startDate,
      ...(note ? { note } : {}),
    },
  };
}
~~~

Những quyết định quan trọng trong parser:

- Body có kiểu `unknown`; chỉ sau `isRecord` mới được đọc field.
- `learnerId` đến từ principal; field cùng tên trong body bị từ chối như field lạ.
- Parser thu thập nhiều lỗi độc lập thay vì dừng ở lỗi đầu tiên, nhưng không cố tiếp tục khi body không phải object.
- `Array.from(note).length` đếm code point Unicode, tránh cắt đôi một surrogate pair. Nếu database/API quy định giới hạn byte hoặc grapheme cluster, phải dùng đúng đơn vị đó và ghi rõ trong hợp đồng.
- `LocalDate.fromIso` bảo vệ ngày lịch; parser chuyển lỗi đó thành lỗi field.
- Không đưa raw input vào error response, tránh phản chiếu dữ liệu nhạy cảm.

Parser là adapter code, không phải nơi kiểm tra khóa học có mở ghi danh hay không.

## 7. Controller ánh xạ lỗi đầu vào thành HTTP response

File minh họa `src/adapters/http/create-enrollment-controller.ts`:

~~~ts
import type { ParseFailure } from "./create-enrollment-input";
import type { CreateEnrollmentInputPort } from
  "../../core/application/create-enrollment";
import { parseCreateEnrollmentInput } from
  "./create-enrollment-input";

export type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

function parseFailureToHttp(result: ParseFailure): HttpResponse {
  if (result.kind === "unauthenticated") {
    return {
      status: 401,
      body: { error: { code: "UNAUTHENTICATED" } },
    };
  }
  if (result.kind === "invalid") {
    return {
      status: 400,
      body: {
        error: {
          code: "INVALID_REQUEST",
          issues: result.issues,
        },
      },
    };
  }
  throw new Error("EXPECTED_PARSE_FAILURE");
}

export class CreateEnrollmentController {
  constructor(private readonly useCase: CreateEnrollmentInputPort) {}

  async handle(request: Parameters<
    typeof parseCreateEnrollmentInput
  >[0]): Promise<HttpResponse> {
    const parsed = parseCreateEnrollmentInput(request);
    if (parsed.kind !== "ok") return parseFailureToHttp(parsed);

    const result = await this.useCase.execute(parsed.command);
    switch (result.kind) {
      case "created":
        return {
          status: 201,
          body: { enrollmentId: result.enrollmentId },
        };
      case "course_not_found":
        return {
          status: 404,
          body: { error: { code: "COURSE_NOT_FOUND" } },
        };
      case "outside_enrollment_window":
        return {
          status: 422,
          body: { error: { code: "OUTSIDE_ENROLLMENT_WINDOW" } },
        };
      case "course_not_open":
        return {
          status: 409,
          body: { error: { code: "COURSE_NOT_OPEN" } },
        };
      case "already_exists":
        return {
          status: 409,
          body: { error: { code: "ALREADY_REGISTERED" } },
        };
      default: {
        const exhaustive: never = result;
        return exhaustive;
      }
    }
  }
}
~~~

Mã trạng thái trong ví dụ là một lựa chọn hợp đồng:

- **400 Bad Request:** body sai cú pháp/shape, thiếu field hoặc sai định dạng.
- **401 Unauthorized:** không có principal hợp lệ.
- **413 Content Too Large:** request vượt giới hạn body.
- **415 Unsupported Media Type:** endpoint yêu cầu JSON nhưng client gửi media type khác.
- **422 Unprocessable Content:** request đúng cấu trúc nhưng vi phạm điều kiện nghiệp vụ có thể diễn đạt cho client.
- **409 Conflict:** trạng thái tài nguyên hiện tại xung đột với yêu cầu.

Một API có thể chọn quy ước khác; điều quan trọng là tài liệu hóa và giữ nhất quán. Lỗi database, network hoặc exception không dự kiến phải đi tới error handler chung và thường trả 5xx, không giả làm lỗi validation.

## 8. Validation schema bằng thư viện hay parser thủ công?

Một thư viện schema có thể rút gọn code và cung cấp type inference. Ví dụ dùng Zod ở adapter:

~~~ts
import { z } from "zod";

const createEnrollmentSchema = z.object({
  startDate: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
  note: z.string()
    .refine(value => Array.from(value).length <= 500)
    .optional(),
}).strict();

type CreateEnrollmentBody = z.infer<typeof createEnrollmentSchema>;
~~~

Schema này kiểm tra kiểu, format hình thức, độ dài và từ chối field lạ. Nó **chưa chứng minh ngày là ngày lịch thực**, chưa kiểm tra quyền, thời gian ghi danh hay số chỗ. Có thể refine ngày hoặc tạo Value Object sau parse, nhưng bất biến miền vẫn phải được core bảo vệ.

| Cách làm | Phù hợp khi | Điểm cần chú ý |
| --- | --- | --- |
| Parser thủ công | Hợp đồng nhỏ, cần kiểm soát chi tiết mapping | Dễ lặp logic nếu có nhiều endpoint |
| JSON Schema/Ajv | Nhiều route, schema công khai hoặc codegen | Giữ schema ở adapter; quản lý format/strictness |
| Zod/Valibot | TypeScript cần runtime schema và type inference | Không để type của thư viện rò vào domain |
| Framework model binding | Framework có pipeline validation rõ | Biết chính xác lỗi xảy ra trước/sau controller và cách map response |

Tránh chạy hai validator có quy tắc khác nhau trên cùng field. Chọn một nguồn định nghĩa hợp đồng, rồi bổ sung Value Object/domain policy ở đúng tầng.

## 9. Không nhầm validation với authentication và authorization

Ba việc này có liên hệ nhưng khác nhau:

- **Validation:** request có đúng cấu trúc, kiểu, định dạng và giới hạn không?
- **Authentication:** ai đang gửi request?
- **Authorization:** actor đó có quyền thực hiện thao tác trên tài nguyên này không?

Ví dụ `learnerId` trong body có format hợp lệ vẫn không chứng minh người gọi sở hữu danh tính đó. Adapter phải lấy actor từ principal do authentication middleware tạo. Use case/policy cần kiểm tra quyền truy cập tài nguyên theo yêu cầu nghiệp vụ.

Validation cũng không ngăn mass assignment nếu controller truyền nguyên body vào ORM. Hãy **allowlist field** và tạo command có đúng các thuộc tính use case cần. Không bind trực tiếp các field như `role`, `isAdmin`, `acceptedCount` hoặc `paymentStatus` từ client nếu đó là trạng thái do server sở hữu.

## 10. Test parser và controller bằng Vitest

### 10.1. Test field bắt buộc, format và kiểu

File minh họa `test/create-enrollment-input.test.ts`:

~~~ts
import { describe, expect, it } from "vitest";
import { parseCreateEnrollmentInput } from
  "../src/adapters/http/create-enrollment-input";

const validRequest = {
  params: { courseId: "CLEAN-101" },
  principal: { learnerId: "learner-7" },
  body: {
    startDate: "2026-12-15",
    note: "Lớp buổi tối",
  },
};

describe("parseCreateEnrollmentInput", () => {
  it("chuyển request hợp lệ thành command", () => {
    const result = parseCreateEnrollmentInput(validRequest);
    expect(result.kind).toBe("ok");
    if (result.kind !== "ok") throw new Error("EXPECTED_VALID_INPUT");

    expect(result.command).toMatchObject({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
      startDate: { iso: "2026-12-15" },
      note: "Lớp buổi tối",
    });
  });

  it("báo field bắt buộc khi thiếu startDate", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      body: { note: "Lớp buổi tối" },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "body.startDate", code: "REQUIRED" }],
    });
  });

  it("từ chối kiểu không phải string", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      body: { startDate: 20261215 },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "body.startDate", code: "INVALID_TYPE" }],
    });
  });

  it("từ chối courseId không đúng format", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      params: { courseId: "course/101" },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "params.courseId", code: "INVALID_FORMAT" }],
    });
  });

  it("từ chối format ngày sai", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      body: { startDate: "15/12/2026" },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "body.startDate", code: "INVALID_FORMAT" }],
    });
  });

  it("từ chối ngày không tồn tại", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      body: { startDate: "2026-02-30" },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "body.startDate", code: "INVALID_DATE" }],
    });
  });

  it("từ chối note vượt 500 ký tự Unicode", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      body: {
        startDate: "2026-12-15",
        note: "😀".repeat(501),
      },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "body.note", code: "OUT_OF_RANGE" }],
    });
  });

  it("từ chối field lạ thay vì mass-assign", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      body: {
        startDate: "2026-12-15",
        isAdmin: true,
      },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "body.isAdmin", code: "UNKNOWN_FIELD" }],
    });
  });

  it("không lấy learnerId do client gửi trong body", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      body: {
        startDate: "2026-12-15",
        learnerId: "another-user",
      },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "body.learnerId", code: "UNKNOWN_FIELD" }],
    });
  });

  it("trả unauthenticated khi thiếu principal", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      principal: undefined,
    });
    expect(result).toEqual({ kind: "unauthenticated" });
  });
});
~~~

### 10.2. Test controller không gọi use case khi input sai

~~~ts
import { describe, expect, it, vi } from "vitest";
import { CreateEnrollmentController } from
  "../src/adapters/http/create-enrollment-controller";

describe("CreateEnrollmentController", () => {
  it("trả 400 và không gọi use case khi thiếu startDate", async () => {
    const execute = vi.fn(async () => ({
      kind: "created" as const,
      enrollmentId: "enr-1",
    }));
    const controller = new CreateEnrollmentController({ execute });

    const response = await controller.handle({
      params: { courseId: "CLEAN-101" },
      principal: { learnerId: "learner-7" },
      body: {},
    });

    expect(response.status).toBe(400);
    expect(response.body).toMatchObject({
      error: { code: "INVALID_REQUEST" },
    });
    expect(execute).not.toHaveBeenCalled();
  });

  it("trả 401 trước khi gọi use case khi chưa xác thực", async () => {
    const execute = vi.fn(async () => ({
      kind: "created" as const,
      enrollmentId: "enr-1",
    }));
    const controller = new CreateEnrollmentController({ execute });

    const response = await controller.handle({
      params: { courseId: "CLEAN-101" },
      body: { startDate: "2026-12-15" },
    });

    expect(response.status).toBe(401);
    expect(execute).not.toHaveBeenCalled();
  });
});
~~~

### 10.3. Test middleware giới hạn body

Unit test parser không chứng minh HTTP server từ chối payload lớn trước khi parse. Cần integration test gửi request thực qua server test:

~~~ts
// Pseudocode theo phong cách Supertest; server test phải bật
// express.json({ limit: "16kb", strict: true }).
it("trả 413 khi JSON body vượt giới hạn", async () => {
  const response = await request(app)
    .post("/api/courses/CLEAN-101/enrollments")
    .set("Content-Type", "application/json")
    .send({ startDate: "2026-12-15", note: "x".repeat(20_000) });

  expect(response.status).toBe(413);
  expect(response.body).toEqual({
    error: { code: "REQUEST_TOO_LARGE" },
  });
});
~~~

Đây là test tích hợp minh họa, cần server test và middleware error handler được cấu hình như ứng dụng. Bổ sung test cho JSON malformed (400), media type sai (415), query limit quá lớn, multipart upload vượt giới hạn và compressed payload nếu hệ thống hỗ trợ.

## 11. Validation ở adapter không thay thế invariant của use case

Giả sử `startDate` là ngày lịch hợp lệ và nằm trong giới hạn API. Khóa học có thể vẫn chưa mở ghi danh vào ngày đó. Đây là quyết định nghiệp vụ.

File minh họa `src/core/application/create-enrollment.ts`:

~~~ts
import type { LocalDate } from "../domain/local-date";

export type Course = Readonly<{
  id: string;
  status: "draft" | "published" | "closed";
  opensOn: LocalDate;
  closesOn: LocalDate;
}>;

export interface CourseReader {
  findById(id: string): Promise<Course | null>;
}

export interface EnrollmentWriter {
  create(input: {
    courseId: string;
    learnerId: string;
    startDate: LocalDate;
    note?: string;
  }): Promise<"created" | "already_exists">;
}

export type CreateEnrollmentResult =
  | { kind: "created" }
  | { kind: "course_not_found" }
  | { kind: "course_not_open" }
  | { kind: "outside_enrollment_window" }
  | { kind: "already_exists" };

export type CreateEnrollmentCommand = Readonly<{
  courseId: string;
  learnerId: string;
  startDate: LocalDate;
  note?: string;
}>;

export interface CreateEnrollmentInputPort {
  execute(command: CreateEnrollmentCommand): Promise<CreateEnrollmentResult>;
}

export class CreateEnrollment implements CreateEnrollmentInputPort {
  constructor(
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentWriter,
  ) {}

  async execute(command: CreateEnrollmentCommand): Promise<CreateEnrollmentResult> {
    const course = await this.courses.findById(command.courseId);
    if (!course) return { kind: "course_not_found" };
    if (course.status !== "published") return { kind: "course_not_open" };
    if (
      command.startDate.isBefore(course.opensOn) ||
      command.startDate.isAfter(course.closesOn)
    ) {
      return { kind: "outside_enrollment_window" };
    }

    const created = await this.enrollments.create({
      ...command,
      courseId: course.id,
    });
    return created === "created"
      ? { kind: "created" }
      : { kind: "already_exists" };
  }
}
~~~

Use case bảo vệ chính sách dù caller là HTTP, CLI hay message consumer. Adapter đảm bảo dữ liệu đúng hợp đồng; domain/use case vẫn xác minh điều kiện nghiệp vụ. Adapter không được tự kết luận `published` hoặc tự kiểm tra cửa sổ ghi danh dựa trên một bản dữ liệu có thể cũ.

Adapter triển khai `EnrollmentWriter.create` cần bảo vệ đăng ký trùng bằng unique constraint hoặc thao tác ghi nguyên tử. Chỉ query kiểm tra “đã tồn tại chưa?” trước khi insert là chưa đủ khi hai request chạy đồng thời.

### 11.1. Test use case cho điều kiện nghiệp vụ

~~~ts
import { expect, it, vi } from "vitest";
import { LocalDate } from "../src/core/domain/local-date";
import { CreateEnrollment } from
  "../src/core/application/create-enrollment";

it("từ chối ngày ngoài cửa sổ ghi danh dù format hợp lệ", async () => {
  const create = vi.fn(async () => "created" as const);
  const useCase = new CreateEnrollment(
    {
      async findById() {
        return {
          id: "CLEAN-101",
          status: "published" as const,
          opensOn: LocalDate.fromIso("2026-12-01"),
          closesOn: LocalDate.fromIso("2026-12-20"),
        };
      },
    },
    { create },
  );

  const result = await useCase.execute({
    courseId: "CLEAN-101",
    learnerId: "learner-7",
    startDate: LocalDate.fromIso("2026-12-21"),
  });

  expect(result).toEqual({ kind: "outside_enrollment_window" });
  expect(create).not.toHaveBeenCalled();
});
~~~

Test này tách rõ hai điều: parser có thể chấp nhận `2026-12-21` là một ngày hợp lệ, nhưng use case từ chối vì chính sách ghi danh đóng vào ngày 20.

## 12. Các lỗi thường gặp

| Sai lầm | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Tin TypeScript interface là runtime validation | JSON có thể sai shape/kiểu | Nhận body là `unknown`, parse bằng schema |
| Chỉ kiểm tra sau khi parse JSON | Payload lớn đã tiêu thụ tài nguyên | Body limit ở proxy/server/parser |
| Chỉ kiểm tra Content-Length | Header có thể thiếu/sai; compression làm thay đổi kích thước | Đếm byte thực tế và kiểm tra sau giải nén |
| Dùng regex thay cho kiểm tra ngày lịch | `2026-02-30` vẫn qua regex | Parse qua Value Object |
| Ép kiểu chuỗi sang số tự động | Input mơ hồ, chấp nhận ngoài hợp đồng | Kiểm tra kiểu và parse tường minh |
| Truyền nguyên body vào ORM | Mass assignment và lộ field nội bộ | Allowlist, tạo command cụ thể |
| Nhận actor ID từ body | Có thể giả danh người khác | Lấy principal từ authentication adapter |
| Đặt quy tắc nghiệp vụ trong controller | CLI/worker có thể bỏ qua | Bảo vệ trong use case/domain |
| Trả toàn bộ exception trong response | Lộ SQL, stack trace, dữ liệu nhạy cảm | Error code ổn định, log có kiểm soát |
| Biến timeout/database error thành 400 | Che lỗi hệ thống thành lỗi client | Phân loại lỗi input, domain và infrastructure |
| Chỉ unit test parser | Không biết body limit có hoạt động ở server | Thêm integration test qua HTTP |

## 13. Quy trình xây dựng validation cho endpoint mới

1. **Định nghĩa hợp đồng:** path, query, header, body, field bắt buộc/tùy chọn, kiểu và semantics.
2. **Đặt giới hạn tài nguyên:** body byte, URL/header, field length, array size, pagination, upload.
3. **Cấu hình server/proxy:** từ chối payload lớn và content type không phù hợp trước khi controller xử lý.
4. **Bind dữ liệu đúng nguồn:** actor từ principal, ID từ path, dữ liệu nghiệp vụ từ body/query.
5. **Parse từ `unknown`:** kiểm tra object/array, field allowlist, kiểu, format và giới hạn.
6. **Tạo Value Object:** bảo vệ invariant cơ bản của giá trị ở core để mọi adapter đều được bảo vệ.
7. **Tạo command:** chỉ chứa field use case cần; không truyền nguyên request/DTO transport.
8. **Thực thi chính sách:** use case/domain kiểm tra trạng thái và điều kiện nghiệp vụ hiện tại.
9. **Ánh xạ lỗi:** 400/401/413/415/422/409/5xx theo hợp đồng rõ ràng.
10. **Kiểm thử:** parser, controller, use case, middleware body limit và HTTP integration.

### Checklist review

- Body được xem là `unknown` cho tới khi runtime validation thành công?
- Có giới hạn byte trước khi parse và giới hạn field sau khi parse?
- Content-Type, malformed JSON, body rỗng và field lạ được xử lý rõ?
- Có kiểm tra kiểu/format mà không coercion ngoài hợp đồng?
- Giới hạn ký tự dùng đúng đơn vị: code point, byte hay grapheme?
- Actor/tenant lấy từ nguồn tin cậy và authorization được kiểm tra riêng?
- Parser tạo command allowlist thay vì truyền nguyên request?
- Value Object/domain vẫn bảo vệ invariant khi caller không đi qua HTTP?
- Error response không lộ raw value, stack trace, SQL hoặc secret?
- Có integration test chứng minh request vượt giới hạn bị từ chối?

## 14. Câu hỏi vận dụng

1. Request có `startDate: "2026-02-30"`. Regex format qua nhưng ngày không tồn tại. Tầng nào chịu trách nhiệm từ chối?
2. Body chỉ có 5 KiB nhưng chứa một chuỗi `note` dài 4.000 ký tự. Vì sao body limit không thay thế giới hạn field?
3. Client gửi `learnerId` hợp lệ trong JSON body. Vì sao adapter vẫn phải từ chối hoặc bỏ qua field này?
4. Một ngày hợp lệ nhưng nằm ngoài thời gian ghi danh. Đây là lỗi format hay quyết định nghiệp vụ?
5. Tại sao không thể chỉ kiểm tra `Content-Length` để giới hạn payload?
6. Nếu parser unit test đạt, cần test gì để chứng minh server thực sự trả 413 trước khi controller chạy?

**Gợi ý:** (1) Value Object kiểm tra ngày lịch; (2) giới hạn body kiểm soát tổng tài nguyên, giới hạn field bảo vệ hợp đồng riêng; (3) actor lấy từ principal tin cậy; (4) chính sách use case/domain; (5) header có thể thiếu/sai và payload nén có thể nở; (6) integration test gửi body lớn qua HTTP server đã cấu hình middleware.

## 15. Kết luận

Inbound adapter cần kiểm tra **nguồn dữ liệu, cấu trúc, kiểu, format và giới hạn kích thước** trước khi chuyển request thành command. Giới hạn body phải được áp dụng ở proxy/server/parser trước khi tiêu thụ tài nguyên; giới hạn field được kiểm tra sau parse. Dữ liệu ngày, tiền và định danh có thể tiếp tục được bảo vệ bằng Value Object để giữ invariant cho mọi loại caller.

Clean Architecture giữ phần kiểm tra hợp đồng ở adapter, còn quy tắc và quyết định nghiệp vụ ở domain/use case. Khi phân biệt đúng hai tầng, controller không phình thành nơi chứa chính sách, core không phụ thuộc HTTP/schema library và mọi đường vào hệ thống đều có thể được kiểm thử theo boundary tương ứng.
