# Lựa chọn trả kết quả trực tiếp hoặc gọi output boundary theo nhu cầu

## 1. Vấn đề thiết kế

Trong **Clean Architecture**, use case thuộc tầng chính sách ứng dụng, còn HTTP controller, CLI, presenter, cơ sở dữ liệu và framework thuộc những vòng bên ngoài. **Dependency Rule** yêu cầu các tham chiếu mã nguồn đi từ ngoài vào trong. Nhưng khi use case xử lý xong, nó phải đưa kết quả cho người gọi bằng cách nào?

Có hai phương án thường gặp:

1. **Trả kết quả trực tiếp:** phương thức use case trả về một response model/DTO hoặc một kiểu kết quả có phân biệt thành công và thất bại nghiệp vụ. Controller hoặc presenter bên ngoài nhận kết quả đó và chuyển thành HTTP JSON, ViewModel hay văn bản CLI.
2. **Gọi output boundary:** use case giữ một tham chiếu đến **interface do tầng ứng dụng định nghĩa**. Khi xử lý xong, use case gọi phương thức của interface; presenter phía ngoài triển khai interface đó và chuyển dữ liệu thành biểu diễn thích hợp.

Cả hai phương án **đều có thể tuân thủ Dependency Rule**. Sự khác nhau nằm ở giao thức phối hợp giữa use case và phía trình bày, mức độ đảo chiều điều khiển, nhu cầu mở rộng và chi phí thiết kế. **Không có quy tắc rằng mọi use case trong Clean Architecture đều bắt buộc có một class presenter hoặc output interface riêng.**

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **input port**, **output boundary/output port cho presenter** và **outbound gateway port** cho database/dịch vụ ngoài.
- Giải thích vì sao trả một DTO trung lập với framework không phá Dependency Rule.
- Thiết kế hai phương án cho cùng một use case mà core không import HTTP, ORM hay UI.
- Lựa chọn phương án theo nhu cầu hiện tại: mức đơn giản, kênh trình bày, xử lý nhiều kiểu kết quả, vòng đời presenter và yêu cầu bất đồng bộ.
- Kiểm thử riêng chính sách nghiệp vụ, hợp đồng output và việc chuyển đổi dữ liệu ở adapter.

## 2. Làm rõ thuật ngữ: không phải port nào cũng giống nhau

Một hệ thống có thể có nhiều ranh giới và interface, nhưng cần biết **ai gọi ai và ai sở hữu kiểu dữ liệu**.

| Thành phần | Vai trò | Hướng gọi lúc chạy | Hướng phụ thuộc mã nguồn |
| --- | --- | --- | --- |
| **Input port / input boundary** | Công bố thao tác mà ứng dụng hỗ trợ | Controller → use case | Adapter bên ngoài → định nghĩa ở ứng dụng |
| **Input command** | Dữ liệu đầu vào của tác vụ | Controller chuyển vào use case | Kiểu ứng dụng, không chứa HTTP request |
| **Response model / output DTO** | Dữ liệu kết quả trung lập với giao thức | Use case trả hoặc chuyển cho presenter | Kiểu do ứng dụng sở hữu |
| **Output boundary cho presenter** | Hợp đồng để use case gửi kết quả cần trình bày | Use case → presenter cụ thể ở runtime | Use case → interface bên trong ← presenter ngoài |
| **Outbound gateway port** | Hợp đồng để lấy/lưu dữ liệu, gọi thanh toán, gửi sự kiện | Use case → repository/gateway adapter ở runtime | Use case → interface bên trong ← adapter ngoài |
| **Composition root** | Tạo implementation và nối dependency | Lắp ghép trước khi thực thi | Được phép biết cả use case và adapter |

**Input boundary** không nhất thiết phải là một interface trong mọi ngôn ngữ. Một class `CheckCertificateEligibility` có phương thức `execute(command)` cũng có thể là API ứng dụng mà controller gọi. Khi cần nhiều implementation, kiểm thử phụ thuộc hoặc áp dụng phong cách Clean Architecture đầy đủ, có thể tách interface input port; đó là quyết định thiết kế.

**Output boundary** trong bài này là giao diện cho **presenter** nhận kết quả. Nó khác với **gateway port** như `ProgressReader`: cả hai đều do vòng trong sở hữu, nhưng output boundary nói về **trình bày kết quả**, còn gateway nói về **năng lực bên ngoài cần thiết để thực hiện use case**.

## 3. Hai phương án nhìn trên sơ đồ

### 3.1. Phương án A — trả kết quả trực tiếp

~~~mermaid
flowchart LR
  Request["HTTP / CLI"] --> Controller["Controller / input adapter"]
  Controller -->|"execute(command)"| UC["Use case"]
  UC -->|"trả EligibilityResult"| Controller
  Controller --> Mapper["Presenter / response mapper"]
  Mapper --> Request
  UC -->|"gọi qua port"| Reader["ProgressReader (interface trong core)"]
  Sql["SQL adapter"] -.->|"implements"| Reader
  Sql --> Database[("Database")]
~~~

Use case không import controller hay mapper. Nó chỉ trả một kiểu **EligibilityResult** do chính ứng dụng định nghĩa. Mã của controller phụ thuộc vào kiểu kết quả đó để chọn cách trình bày. Luồng trả giá trị qua stack gọi hàm **không tạo một phụ thuộc import từ core ra UI**.

### 3.2. Phương án B — gọi output boundary

~~~mermaid
flowchart LR
  Request["HTTP / CLI"] --> Controller["Controller / input adapter"]
  Controller -->|"execute(command)"| UC["Use case"]
  UC -->|"presentFound / presentNotFound"| Port["EligibilityOutputBoundary<br/>interface trong core"]
  Presenter["HTTP / CLI Presenter"] -.->|"implements"| Port
  Presenter --> Request
  UC --> Reader["ProgressReader<br/>gateway port trong core"]
  Sql["SQL adapter"] -.->|"implements"| Reader
  Sql --> Database[("Database")]
~~~

Tại runtime, use case có thể gọi một phương thức mà presenter bên ngoài thực thi. **Tuy vậy, use case chỉ import interface do chính core khai báo**, không import class HTTP presenter. Hướng gọi đi ra ngoài và hướng phụ thuộc mã nguồn đi vào trong không mâu thuẫn.

**Lưu ý:** các sơ đồ cho thấy thành phần và quan hệ logic, không yêu cầu tách controller, use case, presenter thành các tiến trình hoặc microservice. Chúng có thể chạy trong cùng một ứng dụng.

## 4. Ví dụ xuyên suốt: kiểm tra điều kiện nhận chứng chỉ

Một nền tảng học tập cho học viên kiểm tra khả năng nhận chứng chỉ cuối khóa. Dữ liệu nghiệp vụ gồm:

- Tổng số học phần và số học phần đã hoàn thành.
- Điểm cuối khóa, có thể **chưa được ghi nhận**.
- Học viên và khóa học tương ứng.

Quy tắc minh họa:

1. Hoàn thành **toàn bộ** học phần.
2. Có điểm cuối khóa hợp lệ và đạt **tối thiểu 80/100**.
3. Nếu không đủ điều kiện, trả các **mã lý do nghiệp vụ**; không xây dựng câu tiếng Việt, HTTP status hay giao diện trong core.
4. Nếu không tìm thấy dữ liệu học tập của chính học viên, trả một kết quả `not_found`.

Mục tiêu ở đây là **đọc và đánh giá điều kiện**, không cấp chứng chỉ hoặc ghi dữ liệu. Cả hai phương án output sẽ dùng **cùng chính sách** và **cùng gateway port** để thấy rõ chỗ chúng khác nhau.

### 4.1. Mô hình và chính sách dùng chung

File minh họa **src/core/check-certificate-eligibility.ts**:

~~~ts
export type Progress = Readonly<{
  courseId: string;
  learnerId: string;
  totalModules: number;
  completedModules: number;
  finalScore: number | null;
}>;

export interface ProgressReader {
  // Truy vấn đã được giới hạn theo cả khóa học và học viên.
  findByCourseAndLearner(
    courseId: string,
    learnerId: string,
  ): Promise<Progress | null>;
}

export type CheckEligibilityInput = Readonly<{
  courseId: string;
  learnerId: string;
}>;

export type IneligibilityReason =
  | "MODULES_INCOMPLETE"
  | "SCORE_NOT_RECORDED"
  | "SCORE_TOO_LOW";

export type EligibilityResult =
  | Readonly<{
      kind: "found";
      courseId: string;
      eligible: boolean;
      reasonCodes: readonly IneligibilityReason[];
    }>
  | Readonly<{
      kind: "not_found";
      courseId: string;
    }>;

export class InvalidProgressError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

// Chính sách thuần: không đọc DB, không gọi HTTP, không format UI.
export function evaluateEligibility(progress: Progress): {
  eligible: boolean;
  reasonCodes: readonly IneligibilityReason[];
} {
  if (
    !Number.isSafeInteger(progress.totalModules) ||
    progress.totalModules < 1 ||
    !Number.isSafeInteger(progress.completedModules) ||
    progress.completedModules < 0 ||
    progress.completedModules > progress.totalModules
  ) {
    throw new InvalidProgressError("INVALID_MODULE_PROGRESS");
  }

  if (
    progress.finalScore !== null &&
    (!Number.isInteger(progress.finalScore) ||
      progress.finalScore < 0 ||
      progress.finalScore > 100)
  ) {
    throw new InvalidProgressError("INVALID_FINAL_SCORE");
  }

  const reasons: IneligibilityReason[] = [];
  if (progress.completedModules !== progress.totalModules) {
    reasons.push("MODULES_INCOMPLETE");
  }
  if (progress.finalScore === null) {
    reasons.push("SCORE_NOT_RECORDED");
  } else if (progress.finalScore < 80) {
    reasons.push("SCORE_TOO_LOW");
  }

  return {
    eligible: reasons.length === 0,
    reasonCodes: reasons,
  };
}
~~~

Điểm cần chú ý:

- `ProgressReader` là **gateway port**. Adapter database có thể triển khai nó, nhưng entity/use case không biết bảng, cột, ORM hoặc SQL.
- `EligibilityResult` là **output model**. Nhánh `kind` thể hiện kết quả nghiệp vụ, không phải mã HTTP.
- Các mã lý do cố định giúp adapter web có thể dịch thành tiếng Việt, tiếng Anh hoặc nhãn UI mà không đưa logic hiển thị vào core.
- Bất biến như `completedModules <= totalModules` được kiểm tra trong chính sách. Adapter vẫn phải parse dữ liệu ngoài an toàn; không nên để bản ghi hỏng âm thầm trở thành kết quả hợp lệ.
- Thông tin `learnerId` phải đến từ cơ chế nhận diện đáng tin cậy ở tầng input, không lấy tùy tiện từ trường body do client tự khai.

## 5. Phương án A: use case trả trực tiếp EligibilityResult

File minh họa **src/core/eligibility-direct.ts**:

~~~ts
import {
  evaluateEligibility,
  InvalidProgressError,
  type CheckEligibilityInput,
  type EligibilityResult,
  type ProgressReader,
} from "./check-certificate-eligibility";

export class CheckEligibilityDirect {
  constructor(private readonly progress: ProgressReader) {}

  async execute(
    input: CheckEligibilityInput,
  ): Promise<EligibilityResult> {
    const record = await this.progress.findByCourseAndLearner(
      input.courseId,
      input.learnerId,
    );
    if (!record) {
      return { kind: "not_found", courseId: input.courseId };
    }

    // Không dùng một bản ghi vô tình thuộc học viên/khóa khác.
    if (
      record.courseId !== input.courseId ||
      record.learnerId !== input.learnerId
    ) {
      throw new InvalidProgressError("MISMATCHED_PROGRESS_IDENTITY");
    }

    const decision = evaluateEligibility(record);
    return {
      kind: "found",
      courseId: record.courseId,
      eligible: decision.eligible,
      reasonCodes: decision.reasonCodes,
    };
  }
}
~~~

Use case làm ba việc thuộc trách nhiệm application: **đọc dữ liệu**, **gọi chính sách**, **tạo output DTO trung lập**. Không cần interface presenter vì chưa có nhu cầu về callback, lifecycle hay nhiều bước trình bày bên trong use case.

Một số ưu điểm rõ ràng:

- API dễ đọc: `const result = await useCase.execute(command)`.
- Caller quyết định gọi presenter nào, chuyển đổi ra sao và xử lý thời điểm trả response.
- Unit test dễ khẳng định **kết quả và mã lý do** bằng phép so sánh giá trị.
- Không cần tạo presenter có trạng thái hoặc quản lý vòng đời của presenter.

**Không được nhầm phương án trả trực tiếp với việc trả đối tượng HTTP từ use case.** Trả `EligibilityResult` thuộc core là hợp lệ; trả `Response` của Express, `HttpStatus` hoặc một ViewModel gắn component giao diện từ core có thể vi phạm hướng phụ thuộc mong muốn.

## 6. Presenter/mapper bên ngoài khi dùng phương án trả trực tiếp

Trong ví dụ, HTTP API trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "course_id": "CLEAN-101",
  "eligible": false,
  "reasons": ["MODULES_INCOMPLETE", "SCORE_TOO_LOW"]
}
~~~

Đây là **hợp đồng HTTP**, không phải bản thân đối tượng `EligibilityResult`.

### 6.1. Chuyển input và output ở HTTP adapter

File minh họa **src/adapters/http/eligibility-http.ts**:

~~~ts
import type {
  CheckEligibilityInput,
  EligibilityResult,
} from "../../core/check-certificate-eligibility";

export type HttpRequest = Readonly<{
  params: Readonly<{ courseId?: string }>;
  // Principal được middleware xác thực tạo ra.
  principal?: Readonly<{ learnerId: string }>;
}>;

export type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

type ParsedRequest =
  | { kind: "ok"; command: CheckEligibilityInput }
  | { kind: "error"; response: HttpResponse };

export function parseEligibilityRequest(
  req: HttpRequest,
): ParsedRequest {
  if (!req.principal?.learnerId) {
    return {
      kind: "error",
      response: { status: 401, body: { error: "UNAUTHENTICATED" } },
    };
  }
  const courseId = req.params.courseId?.trim();
  if (!courseId) {
    return {
      kind: "error",
      response: { status: 400, body: { error: "MISSING_COURSE_ID" } },
    };
  }
  return {
    kind: "ok",
    command: { courseId, learnerId: req.principal.learnerId },
  };
}

export function eligibilityToHttp(
  result: EligibilityResult,
): HttpResponse {
  if (result.kind === "not_found") {
    return {
      status: 404,
      body: { error: "PROGRESS_NOT_FOUND" },
    };
  }
  return {
    status: 200,
    body: {
      course_id: result.courseId,
      eligible: result.eligible,
      reasons: [...result.reasonCodes],
    },
  };
}
~~~

Controller nhận request của framework, ánh xạ nó qua cấu trúc adapter đã kiểm tra và gọi use case. File minh họa **src/adapters/http/direct-eligibility-handler.ts**:

~~~ts
import { CheckEligibilityDirect } from "../../core/eligibility-direct";
import {
  eligibilityToHttp,
  parseEligibilityRequest,
  type HttpRequest,
  type HttpResponse,
} from "./eligibility-http";

export class DirectEligibilityHandler {
  constructor(private readonly useCase: CheckEligibilityDirect) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    const parsed = parseEligibilityRequest(request);
    if (parsed.kind === "error") return parsed.response;

    const result = await this.useCase.execute(parsed.command);
    return eligibilityToHttp(result);
  }
}
~~~

Ví dụ **cố ý để lỗi hạ tầng ngoài dự kiến nổi lên** cho lớp middleware/exception handler ở ranh giới HTTP xử lý có log, correlation ID và phản hồi 5xx an toàn. Không nên biến database timeout thành `not_found` hoặc `eligible=false`, bởi đó là hai kết quả nghiệp vụ khác với **không thể xác minh**.

### 6.2. Một kết quả có thể đi tới nhiều kênh

Nếu cần CLI, ta có thể viết một **CLI presenter** riêng:

~~~ts
import type { EligibilityResult } from "../../core/check-certificate-eligibility";

export function eligibilityToCli(result: EligibilityResult): string {
  if (result.kind === "not_found") {
    return "Không tìm thấy tiến độ khóa học.";
  }
  if (result.eligible) {
    return "Học viên đã đủ điều kiện nhận chứng chỉ.";
  }
  return "Chưa đủ điều kiện: " + result.reasonCodes.join(", ");
}
~~~

Cùng một output model trung lập có thể được trình bày dưới HTTP JSON, CLI, GraphQL hoặc UI mà **không bắt buộc phải chuyển sang phương án callback**. Việc có nhiều kênh hiển thị tự nó chưa phải lý do quyết định phải dùng output boundary.

## 7. Phương án B: use case gọi output boundary

Ở phong cách Clean Architecture với **Interactor → Output Boundary → Presenter**, use case không trả output DTO cho controller để controller tự xử lý; thay vào đó, interactor thông báo kết quả qua một **output interface**.

File minh họa **src/core/eligibility-presented.ts**:

~~~ts
import {
  evaluateEligibility,
  InvalidProgressError,
  type CheckEligibilityInput,
  type EligibilityResult,
  type ProgressReader,
} from "./check-certificate-eligibility";

type Found = Extract<EligibilityResult, { kind: "found" }>;
type NotFound = Extract<EligibilityResult, { kind: "not_found" }>;

// Hợp đồng do ứng dụng sở hữu, không import class presenter.
export interface EligibilityOutputBoundary {
  presentFound(result: Found): void;
  presentNotFound(result: NotFound): void;
}

export class CheckEligibilityPresented {
  constructor(
    private readonly progress: ProgressReader,
    private readonly output: EligibilityOutputBoundary,
  ) {}

  async execute(input: CheckEligibilityInput): Promise<void> {
    const record = await this.progress.findByCourseAndLearner(
      input.courseId,
      input.learnerId,
    );
    if (!record) {
      this.output.presentNotFound({
        kind: "not_found",
        courseId: input.courseId,
      });
      return;
    }
    if (
      record.courseId !== input.courseId ||
      record.learnerId !== input.learnerId
    ) {
      throw new InvalidProgressError("MISMATCHED_PROGRESS_IDENTITY");
    }

    const decision = evaluateEligibility(record);
    this.output.presentFound({
      kind: "found",
      courseId: record.courseId,
      eligible: decision.eligible,
      reasonCodes: decision.reasonCodes,
    });
  }
}
~~~

**Điểm khác với phương án A:** phương thức `execute` trả `Promise<void>`. Việc tạo output vẫn do use case quyết định, nhưng **điểm tiếp nhận** là một interface ở tầng ứng dụng. Hai phương thức `presentFound` và `presentNotFound` thể hiện các nhánh kết quả; chúng **không chứa HTTP 200/404 hoặc nội dung hiển thị**.

Một biến thể hợp lệ khác chỉ cần một phương thức `present(result: EligibilityResult)`. Nếu interface có quá nhiều phương thức như `presentFound`, `presentMissing`, `presentInvalid`, `presentLoading` mà không có khác biệt thực chất về ngữ nghĩa, nên cân nhắc thu gọn để tránh bề mặt hợp đồng lớn không cần thiết.

### 7.1. Presenter triển khai output boundary

File minh họa **src/adapters/http/eligibility-http-presenter.ts**:

~~~ts
import type { EligibilityOutputBoundary } from
  "../../core/eligibility-presented";
import type { EligibilityResult } from
  "../../core/check-certificate-eligibility";
import {
  eligibilityToHttp,
  type HttpResponse,
} from "./eligibility-http";

type Found = Extract<EligibilityResult, { kind: "found" }>;
type NotFound = Extract<EligibilityResult, { kind: "not_found" }>;

export class EligibilityHttpPresenter implements EligibilityOutputBoundary {
  private current: HttpResponse | null = null;

  presentFound(result: Found): void {
    this.assign(eligibilityToHttp(result));
  }

  presentNotFound(result: NotFound): void {
    this.assign(eligibilityToHttp(result));
  }

  private assign(response: HttpResponse): void {
    if (this.current !== null) {
      throw new Error("PRESENTER_ALREADY_USED");
    }
    this.current = response;
  }

  response(): HttpResponse {
    if (this.current === null) {
      throw new Error("PRESENTER_NOT_CALLED");
    }
    return this.current;
  }
}
~~~

Presenter ở vòng ngoài import interface của core và hàm ánh xạ HTTP; core không import presenter. Đây chính là **Dependency Inversion**. Hợp đồng cho phép presenter lưu output thành response, cập nhật một ViewModel hoặc thực hiện chuyển đổi khác, miễn không làm sai quyết định nghiệp vụ.

### 7.2. Vòng đời và điểm lắp ghép

Đoạn pseudocode sau cho thấy composition root có thể tạo **presenter mới cho mỗi request**:

~~~ts
import { CheckEligibilityPresented } from "../core/eligibility-presented";
import type { ProgressReader } from "../core/check-certificate-eligibility";
import { EligibilityHttpPresenter } from
  "../adapters/http/eligibility-http-presenter";
import {
  parseEligibilityRequest,
  type HttpRequest,
  type HttpResponse,
} from "../adapters/http/eligibility-http";

// progressReader là implementation port được khởi tạo ở bootstrap.
export async function handleWithOutputBoundary(
  req: HttpRequest,
  progressReader: ProgressReader,
): Promise<HttpResponse> {
  const parsed = parseEligibilityRequest(req);
  if (parsed.kind === "error") return parsed.response;

  const presenter = new EligibilityHttpPresenter();
  const interactor = new CheckEligibilityPresented(
    progressReader,
    presenter,
  );

  await interactor.execute(parsed.command);
  return presenter.response();
}
~~~

**Cảnh báo về concurrency:** không tạo một singleton `EligibilityHttpPresenter` có trường `current` rồi dùng chung cho mọi HTTP request. Hai request đồng thời có thể ghi đè hoặc lấy nhầm ViewModel của nhau. Trong ví dụ, **mỗi lời gọi tạo một presenter riêng**, nên dữ liệu response không bị chia sẻ.

Đối với UI dài hạn hoặc presenter có trạng thái, cần quyết định rõ phạm vi và cơ chế đồng bộ. Một cách khác là tạo output boundary thuần, không giữ trạng thái, hoặc truyền presenter ở từng lần `execute(command, output)` khi phù hợp với kiến trúc; lựa chọn nào cũng phải giữ interface do phía ứng dụng sở hữu.

## 8. So sánh ưu điểm và chi phí giữa hai phương án

| Tiêu chí | Trả kết quả trực tiếp | Gọi output boundary |
| --- | --- | --- |
| Hình thức API | `result = await execute(command)` | `await execute(command)`, kết quả được đưa tới presenter |
| Phụ thuộc mã nguồn hợp lệ | Adapter import use case/output DTO của core | Adapter implements output interface của core; core tham chiếu interface |
| Số đối tượng/hợp đồng | Ít hơn; thường chỉ cần DTO/result type | Thêm output interface, implementation và lắp ghép |
| Kiểm thử use case | Assert kết quả trực tiếp | Dùng fake/spy output boundary để assert lời gọi và dữ liệu |
| Tách trình bày | Mapper/presenter được gọi sau khi use case trả | Presenter được gọi trong quá trình use case thực thi |
| Nhiều kênh HTTP/CLI/UI | Tạo nhiều mapper cho cùng DTO | Tạo nhiều presenter cùng triển khai output boundary |
| Nhiều nhánh kết quả | Có thể dùng discriminated union/Result | Có thể dùng nhiều phương thức hoặc một phương thức nhận Result |
| Luồng dữ liệu/lifecycle | Dễ theo dõi bằng return/await | Cần làm rõ thời điểm callback, lỗi, vòng đời presenter |
| Thực thi đồng thời | Không có state presenter chung nếu chỉ return | Presenter mutable dùng chung có nguy cơ lẫn kết quả |
| Độ phù hợp | Tác vụ request-response thông thường, output đơn giản | Kiến trúc muốn explicit output contract, callback, nhiều bước phát output |

Không có cột nào **luôn tốt hơn**. Một codebase nhỏ dùng return DTO có thể sạch và dễ bảo trì hơn việc tạo presenter cho mọi use case; một ứng dụng có yêu cầu output phức tạp có thể hưởng lợi từ việc làm rõ output boundary ngay từ đầu.

### 8.1. Khi nào ưu tiên trả trực tiếp?

- Một lần thực thi tạo **một kết quả cuối cùng**.
- Caller đã có sẵn cơ chế mapping HTTP, GraphQL hoặc CLI.
- Kết quả được mô hình hóa rõ bằng **DTO/Result union** trung lập.
- Cần dễ đọc, dễ kiểm thử và hạn chế số lượng interface/đối tượng.
- Không có nhu cầu đặc thù về notification nhiều giai đoạn hoặc presenter lifecycle.

### 8.2. Khi nào cân nhắc output boundary?

- Dự án theo phong cách **Interactor/Presenter** nhất quán, muốn use case diễn đạt rõ nơi gửi output.
- Cần **đa dạng hành vi phản hồi** được định nghĩa như hợp đồng application: presentFound, presentNotFound, presentValidationFailure.
- Có nhu cầu **phát nhiều thông báo theo tiến trình xử lý**, mặc dù phải thiết kế cụ thể semantics, backpressure và lỗi.
- Cần presenter chuyên trách chuyển output thành một ViewModel phức tạp, được gắn vào dependency graph của use case.
- Cần kiểm tra tương tác giữa interactor và output boundary như một phần của hợp đồng.

**Chú ý:** nhiều ViewModel hoặc nhiều kênh hiển thị **không bắt buộc** kéo theo output boundary; các mapper độc lập sau giá trị trả về cũng có thể giải quyết. Ngược lại, một hệ thống dùng output boundary không mặc nhiên tách được controller khỏi mọi vấn đề lifecycle hoặc giao thức.

## 9. Xử lý lỗi: không đưa HTTP vào chính sách

Đối với kết quả nghiệp vụ, có hai kỹ thuật thông dụng:

1. **Kết quả có phân biệt nhánh** như `{kind: "found"} | {kind: "not_found"}`; caller hoặc presenter chuyển nhánh sang giao thức.
2. **Exception có mã nghiệp vụ** hoặc Result/Either kiểu `Success | Failure`; cần thống nhất cách ứng dụng phân biệt thất bại dự kiến với lỗi hạ tầng.

Khi dùng **return DTO**, use case có thể trả `{kind:"not_found"}`. Khi dùng **output boundary**, use case có thể gọi `presentNotFound(...)`. **Cả hai đều có thể biểu diễn cùng một kết quả nghiệp vụ**, không cần gắn trực tiếp HTTP 404 vào core.

| Trạng thái | Ở core | HTTP adapter có thể ánh xạ |
| --- | --- | --- |
| Có tiến độ, đủ điều kiện | `found`, `eligible: true` | 200, JSON chứa kết quả |
| Có tiến độ, chưa đủ điều kiện | `found`, `eligible: false`, mã lý do | 200, JSON chứa lý do |
| Không tìm thấy tiến độ | `not_found` | 404 |
| Không có principal đã xác thực | Chưa gọi use case | 401 tại ranh giới HTTP/auth |
| Dữ liệu lưu trữ vi phạm invariant | `InvalidProgressError` | Lỗi máy chủ có log/giám sát |
| Database timeout, mất kết nối | Lỗi adapter/hạ tầng | 5xx có kiểm soát, không giả vờ là chưa đủ điều kiện |

**Điểm quan trọng:** ở ví dụ này, “chưa đủ điều kiện” là **một kết quả hợp lệ** của tác vụ kiểm tra, không phải một exception; lỗi kết nối database là **thất bại kỹ thuật** chứ không phải `eligible=false`. Một presenter không được biến lỗi kỹ thuật thành thông báo “học viên không đạt” khi trạng thái thật chưa được xác minh.

### 9.1. Lỗi phát sinh ngay trong presenter

Khi output boundary được gọi, presenter cũng có thể thất bại: ví dụ serialize dữ liệu không hỗ trợ, ViewModel vi phạm giả định hoặc kênh phát output đã đóng. Hợp đồng cần xác định:

- Nếu presenter đồng bộ ném exception, lỗi có được truyền lên caller của use case không?
- Nếu phương thức presenter cần I/O bất đồng bộ, interface có phải khai báo `Promise<void>` và use case **await** lời gọi đó không?
- Nếu kết quả đã được gửi một phần, có thể retry hay không? Có nguy cơ gửi trùng hay không?

Không nên viết `void output.present(...)` với một Promise rồi “bỏ quên” lỗi bất đồng bộ. Trong ví dụ trên, output chỉ xây dựng một HTTP response trong bộ nhớ, vì vậy phương thức `void` đồng bộ là đủ.

## 10. Tránh lẫn trách nhiệm presenter với quyết định nghiệp vụ

Presenter có thể xử lý:

- Đổi `courseId` thành trường JSON `course_id`, đổi tên nhánh kết quả.
- Dịch mã `MODULES_INCOMPLETE` thành câu hiển thị theo locale.
- Chọn HTTP status, GraphQL field, CLI exit code theo hợp đồng giao thức.
- Chuyển số/ngày sang đơn vị và format dành cho người dùng.
- Tạo ViewModel có nhãn, thứ tự hiển thị, trạng thái hiển thị.

Presenter **không nên**:

- Tự đổi ngưỡng điểm từ 80 thành 70 hoặc quyết định học phần nào cần hoàn thành.
- Đọc database để “xác minh lại” điều kiện mà use case đã quyết định, trừ một yêu cầu mới được mô hình hóa rõ.
- Tự ghi kết quả cấp chứng chỉ hoặc phát event nghiệp vụ chỉ vì màn hình cần thông báo.
- Dùng response mapping để che giấu dữ liệu sai, ví dụ biến `finalScore=null` thành điểm 0 rồi tuyên bố học viên trượt.

**Quy tắc phân định:** chính sách quyết định **đủ điều kiện hay không**; presenter quyết định **diễn đạt kết quả đó như thế nào cho một kênh**. Nếu yêu cầu thay đổi biểu diễn HTTP mà buộc sửa công thức đánh giá điều kiện, ranh giới có thể đã bị đặt sai.

## 11. Kiểm thử hai phương án và các adapter

### 11.1. Test use case trả trực tiếp

File minh họa **test/eligibility-direct.test.ts**, dùng Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import { CheckEligibilityDirect } from "../src/core/eligibility-direct";
import type {
  Progress,
  ProgressReader,
} from "../src/core/check-certificate-eligibility";

const stored: Progress = {
  courseId: "CLEAN-101",
  learnerId: "learner-7",
  totalModules: 8,
  completedModules: 7,
  finalScore: 75,
};

function reader(progress: Progress | null): ProgressReader {
  return {
    async findByCourseAndLearner(courseId, learnerId) {
      if (!progress) return null;
      if (
        progress.courseId !== courseId ||
        progress.learnerId !== learnerId
      ) {
        return null;
      }
      return { ...progress };
    },
  };
}

const command = {
  courseId: "CLEAN-101",
  learnerId: "learner-7",
};

describe("CheckEligibilityDirect", () => {
  it("trả hai lý do nghiệp vụ khi chưa hoàn thành và điểm thấp", async () => {
    const useCase = new CheckEligibilityDirect(reader(stored));
    await expect(useCase.execute(command)).resolves.toEqual({
      kind: "found",
      courseId: "CLEAN-101",
      eligible: false,
      reasonCodes: ["MODULES_INCOMPLETE", "SCORE_TOO_LOW"],
    });
  });

  it("trả đủ điều kiện khi hoàn tất và điểm đạt", async () => {
    const useCase = new CheckEligibilityDirect(
      reader({ ...stored, completedModules: 8, finalScore: 80 }),
    );
    await expect(useCase.execute(command)).resolves.toEqual({
      kind: "found",
      courseId: "CLEAN-101",
      eligible: true,
      reasonCodes: [],
    });
  });

  it("phân biệt chưa có điểm với điểm thấp", async () => {
    const useCase = new CheckEligibilityDirect(
      reader({ ...stored, finalScore: null }),
    );
    const result = await useCase.execute(command);
    expect(result).toMatchObject({
      kind: "found",
      reasonCodes: ["MODULES_INCOMPLETE", "SCORE_NOT_RECORDED"],
    });
  });

  it("trả not_found khi repository không có dữ liệu", async () => {
    const useCase = new CheckEligibilityDirect(reader(null));
    await expect(useCase.execute(command)).resolves.toEqual({
      kind: "not_found",
      courseId: "CLEAN-101",
    });
  });
});
~~~

Các test kiểm tra **output DTO theo giá trị** và quy tắc miền mà không phải tạo HTTP server, presenter hoặc database. Có thể bổ sung test riêng cho `evaluateEligibility` để chứng minh từ chối số học phần/điểm bất hợp lệ.

### 11.2. Test use case gọi output boundary bằng spy

File minh họa **test/eligibility-presented.test.ts**:

~~~ts
import { describe, expect, it, vi } from "vitest";
import {
  CheckEligibilityPresented,
  type EligibilityOutputBoundary,
} from "../src/core/eligibility-presented";
import type {
  ProgressReader,
} from "../src/core/check-certificate-eligibility";

const foundProgress: ProgressReader = {
  async findByCourseAndLearner(courseId, learnerId) {
    return {
      courseId,
      learnerId,
      totalModules: 4,
      completedModules: 4,
      finalScore: 93,
    };
  },
};

describe("CheckEligibilityPresented", () => {
  it("gọi presentFound với dữ kiện nghiệp vụ", async () => {
    const output: EligibilityOutputBoundary = {
      presentFound: vi.fn(),
      presentNotFound: vi.fn(),
    };
    const useCase = new CheckEligibilityPresented(foundProgress, output);

    await useCase.execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
    });

    expect(output.presentFound).toHaveBeenCalledWith({
      kind: "found",
      courseId: "CLEAN-101",
      eligible: true,
      reasonCodes: [],
    });
    expect(output.presentNotFound).not.toHaveBeenCalled();
  });

  it("gọi presentNotFound khi tiến độ không tồn tại", async () => {
    const output: EligibilityOutputBoundary = {
      presentFound: vi.fn(),
      presentNotFound: vi.fn(),
    };
    const none: ProgressReader = {
      async findByCourseAndLearner() {
        return null;
      },
    };
    await new CheckEligibilityPresented(none, output).execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
    });

    expect(output.presentNotFound).toHaveBeenCalledWith({
      kind: "not_found",
      courseId: "CLEAN-101",
    });
    expect(output.presentFound).not.toHaveBeenCalled();
  });
});
~~~

Hai kiểu test bảo vệ những hợp đồng khác nhau: phương án A cần assert **giá trị trả về**; phương án B cần assert **lời gọi output port**. Đừng viết một test có spy nhưng không xác nhận dữ liệu được chuyển cho presenter.

### 11.3. Test mapper/presenter độc lập

~~~ts
import { expect, it } from "vitest";
import { eligibilityToHttp } from
  "../src/adapters/http/eligibility-http";
import { EligibilityHttpPresenter } from
  "../src/adapters/http/eligibility-http-presenter";

it("HTTP mapper chuyển kết quả nghiệp vụ thành giao thức", () => {
  expect(eligibilityToHttp({
    kind: "not_found",
    courseId: "CLEAN-101",
  })).toEqual({
    status: 404,
    body: { error: "PROGRESS_NOT_FOUND" },
  });
});

it("presenter giữ response riêng và không nhận lần thứ hai", () => {
  const presenter = new EligibilityHttpPresenter();
  presenter.presentFound({
    kind: "found",
    courseId: "CLEAN-101",
    eligible: true,
    reasonCodes: [],
  });

  expect(presenter.response()).toEqual({
    status: 200,
    body: {
      course_id: "CLEAN-101",
      eligible: true,
      reasons: [],
    },
  });
  expect(() => presenter.presentNotFound({
    kind: "not_found",
    courseId: "CLEAN-101",
  })).toThrow("PRESENTER_ALREADY_USED");
});
~~~

Trong dự án TypeScript đã cài Vitest, có thể chạy các file test đã đặt tương ứng bằng **npx vitest run**. Các đoạn mã của bài là ví dụ để ghép vào dự án phù hợp, chưa phải một repository có cấu hình build hoàn chỉnh.

Các kiểm thử trên không chứng minh câu SQL đúng, dữ liệu của repository đã được phân quyền hoặc HTTP server xử lý đúng middleware. Các điều đó thuộc **adapter integration test/contract test và end-to-end test**. Nên có thêm kiểm thử xem adapter chỉ trả tiến độ thuộc đúng học viên đã xác thực.

## 12. Những tình huống nâng cao

### 12.1. Streaming, tiến độ xử lý và kết quả nhiều giai đoạn

Với tác vụ import hàng nghìn bản ghi, output có thể gồm `started`, các thông báo `progress` và `finished`. Output boundary cho phép định nghĩa các phương thức như **onProgress/onCompleted**, nhưng cần mô tả rõ:

- Các callback có được gọi nhiều lần hay không, theo thứ tự nào?
- Callbacks đồng bộ hay trả `Promise<void>`? Ai await và xử lý lỗi?
- Làm thế nào để dừng khi client hủy yêu cầu, hoặc khi kênh nhận không theo kịp?
- Tiến độ có phải **sự kiện nghiệp vụ cần lưu bền vững** hay chỉ là thông tin trình bày?

Không nhất thiết dùng callback. Có thể trả **AsyncIterable**, stream kết quả, hoặc trả một job ID rồi dùng API truy vấn trạng thái. Quyết định thuộc ngữ nghĩa use case và giới hạn runtime; tránh bắt một request HTTP giữ kết nối lâu khi tác vụ thực sự nên chạy nền.

### 12.2. Presenter không phải event publisher

Output boundary nhằm **trình bày kết quả tác vụ**. Nếu use case cần phát một sự kiện `CertificateIssued` cho hệ khác, đó là **outbound event port** có semantics giao hàng, retry và nhất quán riêng. Đừng gửi domain event qua presenter chỉ vì cả hai đều là “đưa thông tin ra ngoài”.

Tương tự, một màn hình hiển thị lỗi không phải là cơ chế bù trừ transaction. Tính nhất quán được xử lý tại use case/port/storage hoặc quy trình nghiệp vụ, không phải bằng việc presenter đổi nhãn lỗi.

### 12.3. Input port không tự giải quyết authorization

Một interface input boundary chỉ nêu `execute(command)`; nó không tự chứng minh caller có quyền. Trong ví dụ, HTTP adapter cung cấp `learnerId` từ principal đã xác thực và repository tìm theo cặp course/learner. Nếu còn các kênh khác như CLI, background worker hoặc message consumer, mỗi kênh phải cung cấp **ngữ cảnh chủ thể đáng tin cậy** và use case bảo vệ những quyền nghiệp vụ cần thiết.

Không dùng UI ẩn nút “Xem chứng chỉ” như biện pháp duy nhất bảo vệ dữ liệu học viên.

### 12.4. Cấu trúc kết quả quá đặc thù giao diện

Ví dụ về thiết kế dễ gây coupling:

~~~ts
// Không nên nằm trong core nếu đây chỉ là nhu cầu của màn hình web.
type WebOnlyEligibilityResult = {
  httpStatus: 200 | 404;
  cssBadgeClass: string;
  toastVietnameseMessage: string;
  reactComponentProps: unknown;
};
~~~

Thay đổi UI hoặc ngôn ngữ sẽ buộc sửa use case. Output DTO nên giữ ý nghĩa nghiệp vụ như `eligible` và `reasonCodes`; adapter chọn CSS, i18n, HTTP status, field JSON hay UI component.

## 13. Lỗi thường gặp khi chọn output strategy

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Tạo presenter interface cho mọi use case đơn giản | Nhiều lớp và vòng đời khó theo dõi | Cân nhắc trả DTO trực tiếp khi chỉ có một kết quả |
| Trả `Express.Response` hoặc `HttpResponse` từ core | Core phụ thuộc giao thức bên ngoài | Trả output DTO; mapping ở HTTP adapter |
| Gọi class presenter cụ thể từ use case | Vi phạm hướng phụ thuộc mã nguồn | Khai báo output boundary trong core |
| Interface output chứa `setHttpStatus`, `showToast`, `setCssClass` | Chính sách gắn giao diện cụ thể | Đặt tên thao tác theo kết quả ứng dụng, không theo công nghệ |
| Presenter singleton chứa mutable response | Dữ liệu giữa request có thể bị lẫn | Tạo presenter theo request hoặc dùng implementation không giữ state |
| Output boundary trả Promise nhưng use case không await | Lỗi bất đồng bộ bị bỏ qua, kết quả gửi thiếu | Nêu semantics async trong interface và await đúng |
| Coi database timeout là kết quả `not_found` | Hệ thống trả thông tin sai và che lỗi vận hành | Phân biệt kết quả nghiệp vụ với lỗi hạ tầng |
| Presenter tự kiểm tra ngưỡng điểm hoặc cập nhật trạng thái | Quy tắc bị chia nhỏ, kênh khác có thể bỏ qua | Đặt chính sách tại entity/domain/use case |
| Cho rằng nhiều kênh trình bày bắt buộc cần output port | Over-engineering dù mapper đã đáp ứng | So sánh return DTO với callback theo nhu cầu cụ thể |
| Dùng output port cho sự kiện nghiệp vụ bền vững | Mất semantics retry, persistence và outbox | Tách output boundary khỏi event gateway |

## 14. Cách ra quyết định và tái cấu trúc

Với một use case mới, có thể dùng quy trình:

1. **Viết output model bằng ngôn ngữ nghiệp vụ.** Ví dụ `eligible`, `reasonCodes`, `kind`; không ghi HTTP status, CSS hay SDK types.
2. **Xác định số lần xuất kết quả:** một kết quả cuối cùng hay nhiều bước thông báo? Cần đồng bộ, streaming hay tác vụ nền?
3. **Bắt đầu bằng phương án đơn giản nhất đáp ứng hợp đồng.** Thường là return DTO/Result union cho request-response thông thường.
4. **Đánh giá output boundary nếu có nhu cầu cụ thể:** contract callback ở application, presenter composition, nhiều điểm xuất hoặc quy ước kiến trúc đã được thống nhất.
5. **Giữ chiều import đúng:** cả input/output model và interface do phía ứng dụng sở hữu; implementation presenter và HTTP mapper ở ngoài.
6. **Định nghĩa lỗi và vòng đời:** not_found khác timeout; presenter có state cần instance theo request; callback async phải có cách await và xử lý thất bại.
7. **Kiểm thử theo đúng hình thức:** result value test cho return; output spy cho boundary; mapper/presenter test cho giao thức; integration test cho repository.
8. **Kiểm tra thay đổi trong tương lai:** thêm CLI, thay React bằng giao diện khác hoặc đổi database có làm sửa chính sách nghiệp vụ không? Nếu có, xem lại ranh giới.

### Chuyển từ trả trực tiếp sang output boundary

Nếu một use case ban đầu trả kết quả nhưng về sau cần presenter callback:

1. **Giữ nguyên response model** đã kiểm chứng và các test chính sách.
2. Tạo `EligibilityOutputBoundary` trong tầng application, chỉ biểu diễn kết quả mà application biết.
3. Thay đoạn `return result` bằng `output.present...(result)` tại ranh giới cần thiết.
4. Chuyển mapper hiện có vào presenter adapter hoặc gọi lại mapper từ presenter, tránh nhân đôi quy tắc trình bày.
5. Tạo và inject presenter tại composition root với vòng đời phù hợp, cập nhật test use case thành assert lời gọi output.
6. Kiểm tra xem thay đổi về async/lỗi/transaction có xuất hiện không; không coi việc đổi kiểu trả về là một refactor hoàn toàn không ảnh hưởng hành vi.

Chiều ngược lại cũng hợp lệ nếu output boundary dần trở nên hình thức: use case có thể trả output DTO, caller dùng presenter mapper bên ngoài, miễn không đưa HTTP/UI types trở lại core.

## 15. Câu hỏi vận dụng

1. Một use case trả `{kind:"found", eligible:false, reasonCodes:["SCORE_TOO_LOW"]}`. Đây có phải là vi phạm Dependency Rule chỉ vì dữ liệu chảy từ use case về controller không?
2. Nếu ứng dụng có giao diện web và CLI, có bắt buộc tạo output boundary không? Có phương án đơn giản nào khác?
3. Presenter nào được phép đổi `SCORE_TOO_LOW` thành thông điệp tiếng Việt? Presenter có được đổi ngưỡng điểm từ 80 thành 70 không?
4. Nếu `CheckEligibilityPresented` dùng chung một presenter có trường `currentResponse` giữa nhiều request đồng thời, rủi ro là gì?
5. Khi không thể kết nối database, nên trả `not_found`, `eligible=false` hay lỗi hạ tầng? Vì sao?
6. Khi cần phát event `CertificateIssued` đáng tin cậy đến hệ thống khác, có nên tận dụng output boundary của UI làm cơ chế phát event không?
7. Nếu output boundary định nghĩa `present(result): Promise<void>`, use case cần xử lý lời gọi bất đồng bộ như thế nào?

**Gợi ý:** (1) không; dữ liệu return không đồng nghĩa core import controller; (2) không, hai mapper từ cùng DTO cũng đủ; (3) presenter chỉ dịch/format, không thay chính sách; (4) lẫn dữ liệu và lỗi concurrency; (5) lỗi hạ tầng cần được nhận diện riêng; (6) không, dùng outbound event port với semantics giao hàng; (7) await Promise và xác định cách truyền lỗi/lifecycle.

## 16. Kết luận

**Trả kết quả trực tiếp** và **gọi output boundary** đều là cách hợp lệ để đưa kết quả use case ra phía ngoài của Clean Architecture. Điều quyết định tính sạch của ranh giới không phải là mũi tên trả dữ liệu hay số lượng interface, mà là **kiểu/hợp đồng nào thuộc chính sách, mã nguồn phụ thuộc theo chiều nào, và nơi nào chịu trách nhiệm diễn đạt kết quả thành giao thức hoặc giao diện**.

Với use case một kết quả, **return DTO/Result union** thường rõ ràng và dễ kiểm thử. Khi có nhu cầu về presenter callback hoặc hợp đồng output rõ ràng giữa interactor và presenter, **output boundary do core sở hữu** là lựa chọn có cơ sở. Dù chọn cách nào, hãy giữ domain/use case độc lập HTTP, database và framework, để controller/adapter chuyển đổi dữ liệu và composition root lắp dependency. Nhờ đó, hệ thống vừa bảo vệ được **Dependency Rule**, vừa tránh thêm abstraction không mang lại giá trị thực tế.
