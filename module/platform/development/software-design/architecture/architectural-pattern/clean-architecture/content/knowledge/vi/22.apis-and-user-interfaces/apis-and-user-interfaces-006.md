# Tiến hóa phiên bản API mà không bắt buộc đổi model nghiệp vụ

## 1. Thay hợp đồng API không đồng nghĩa thay chính sách nghiệp vụ

Một hệ thống học tập phát hành API cho website, ứng dụng di động và các đối tác. Sau một thời gian, nhóm sản phẩm muốn thay tên trường, nhóm dữ liệu rõ hơn và bổ sung thông tin phục vụ giao diện mới. Những thay đổi này có thể **phá vỡ client đang dùng JSON cũ** dù nghiệp vụ bên trong vẫn chỉ là “xem tiến độ học tập”.

Một cách xử lý dễ gây ghép chặt là sửa entity `LearningProgress` thành `LearningProgressV2`, thêm `if (apiVersion === "v1")` vào use case hoặc buộc repository trả đúng hình dạng JSON của endpoint. Khi đó một thay đổi của API lại kéo theo thay đổi core, đi ngược mục tiêu của **Clean Architecture**: tách chính sách nghiệp vụ khỏi interface, database và framework theo **Dependency Rule**.

Thay vào đó, nên phân biệt:

- **Model nghiệp vụ:** đối tượng, giá trị, bất biến và quyết định trong domain.
- **Hợp đồng ứng dụng:** command/result của use case, trung lập với HTTP hoặc giao diện.
- **Hợp đồng API:** route, request/response schema, status code, error code, header, định dạng dữ liệu và chính sách tương thích.
- **ViewModel của giao diện:** cách hiển thị màu sắc, nhãn, định dạng, bố cục và tương tác với người dùng.

Nếu chỉ cách **biểu diễn hoặc tổ chức dữ liệu trên đường truyền** thay đổi, các phiên bản API có thể dùng **cùng một use case và cùng model miền** qua những adapter riêng.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân loại thay đổi API theo hợp đồng transport hay chính sách nghiệp vụ.
2. Triển khai hai phiên bản API trên một use case mà không cho core import kiểu HTTP/JSON phiên bản.
3. Phân biệt thay đổi tương thích, thay đổi phá vỡ hợp đồng và thay đổi ngữ nghĩa dù schema vẫn giống.
4. Xây dựng lộ trình phát hành song song, di chuyển client và ngừng phiên bản cũ có kiểm soát.
5. Kiểm thử mapping, authorization, error contract, consumer compatibility và UI adapter.

## 2. API là một boundary, không phải domain model

~~~mermaid
flowchart LR
  Mobile["Mobile client v1"] --> Route1["HTTP v1 controller"]
  Web["Web client v2"] --> Route2["HTTP v2 controller"]
  Route1 --> Mapper1["V1 response mapper"]
  Route2 --> Mapper2["V2 response mapper"]
  Route1 --> UC["GetLearningProgress use case"]
  Route2 --> UC
  UC --> Policy["Domain policy"]
  UC --> Port["ProgressReader port"]
  SQL["SQL adapter"] -.->|"implements"| Port
  SQL --> DB[("Database")]
~~~

**Hướng gọi lúc chạy:** client → controller → use case → gateway adapter; kết quả quay ngược qua mapper của từng phiên bản. **Hướng phụ thuộc mã nguồn:** controller/mapper import kiểu ứng dụng; SQL adapter triển khai port của core; core không import framework, route, schema OpenAPI hoặc DTO v1/v2.

Trong kiến trúc này, `GET /api/v1/...` và `GET /api/v2/...` là **hai hợp đồng giao tiếp**, không mặc nhiên là hai hệ nghiệp vụ. Composition root có thể tạo cùng một instance use case và nối nó với hai controller.

| Thành phần | Quyết định gì? | Ví dụ |
| --- | --- | --- |
| **Domain policy** | Một tiến độ có hợp lệ và hoàn thành hay chưa | `0 <= completedLessons <= totalLessons` |
| **Application use case** | Lấy tiến độ của đúng học viên, trả kết quả nghiệp vụ | `GetLearningProgress.execute(command)` |
| **HTTP v1 adapter** | Cấu trúc JSON cũ và error envelope cũ | `completed`, `total`, `finished` |
| **HTTP v2 adapter** | JSON nhóm theo đối tượng và tên trường mới | `lessons.completed`, `phase` |
| **UI adapter** | Nhãn, bố cục, i18n và trạng thái hiển thị | “Đang học”, thanh tiến độ |
| **Composition root** | Gắn route với đúng controller/use case | `/v1` và `/v2` |

**Ranh giới nằm ở quyền sở hữu hợp đồng.** Domain không nên mang tên `finishedV1` hay `progressJsonV2` chỉ để đáp ứng hai client.

## 3. Ví dụ xuyên suốt: API xem tiến độ học tập

Một người học xem tiến độ của chính mình trong khóa `CLEAN-101`. Dữ liệu nguồn:

- Tổng số bài học: 8.
- Số bài học đã hoàn thành: 7.
- Trạng thái: chưa bắt đầu, đang học hoặc hoàn thành.

API v1 đã được ứng dụng di động sử dụng:

~~~http
GET /api/v1/me/courses/CLEAN-101/progress
Authorization: Bearer <token>
~~~

~~~json
{
  "course_id": "CLEAN-101",
  "completed": 7,
  "total": 8,
  "finished": false
}
~~~

Nhóm giao diện mới muốn một response có cấu trúc rõ hơn, bổ sung `remaining` và trạng thái chi tiết. API v2:

~~~http
GET /api/v2/me/courses/CLEAN-101/progress
Authorization: Bearer <token>
~~~

~~~json
{
  "course": { "id": "CLEAN-101" },
  "lessons": {
    "completed": 7,
    "total": 8,
    "remaining": 1
  },
  "phase": "in_progress"
}
~~~

**Quy tắc nghiệp vụ không thay đổi.** Cùng một tiến độ 7/8 sinh hai cách biểu diễn:

- V1 ưu tiên `finished: boolean` do client cũ đã dùng.
- V2 cho phép giao diện hiển thị “chưa bắt đầu”, “đang học”, “hoàn thành” mà không suy đoán dựa trên nhiều field.

V1 không bị xóa hoặc đổi `finished` thành `phase` tại chính endpoint cũ. **Đổi tên hoặc đổi cấu trúc field là breaking change đối với consumer dùng hợp đồng cũ.**

### 3.1. Giới hạn nghiệp vụ để ví dụ rõ ràng

Trong ví dụ, một khóa học hợp lệ có ít nhất một bài học và `completedLessons` là số nguyên từ 0 đến `totalLessons`. Khi bằng 0, tiến độ là `not_started`; khi bằng tổng, là `completed`; còn lại là `in_progress`.

Đây là **quy tắc miền minh họa**. Nếu sản phẩm thật có khóa học không chứa bài học, học phần tùy chọn, bài được miễn hoặc điều kiện cấp chứng chỉ độc lập số bài đã hoàn tất, phải mô hình hóa quy tắc đó riêng; không được đưa chính sách mới vào mapper v2.

## 4. Core duy trì một chính sách và một use case

### 4.1. Model và hàm chính sách không chứa tên trường API

File minh họa `src/core/learning-progress.ts`:

~~~ts
export type ProgressRecord = Readonly<{
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
}>;

export type ProgressPhase =
  | "not_started"
  | "in_progress"
  | "completed";

// Snapshot ở application boundary, không phải HTTP response.
export type ProgressSummary = Readonly<{
  courseId: string;
  completedLessons: number;
  totalLessons: number;
  remainingLessons: number;
  phase: ProgressPhase;
}>;

export class InvalidProgressError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export function summarizeProgress(
  record: ProgressRecord,
): ProgressSummary {
  if (
    !record.courseId.trim() ||
    !record.learnerId.trim() ||
    !Number.isSafeInteger(record.totalLessons) ||
    record.totalLessons < 1 ||
    !Number.isSafeInteger(record.completedLessons) ||
    record.completedLessons < 0 ||
    record.completedLessons > record.totalLessons
  ) {
    throw new InvalidProgressError("INVALID_PROGRESS_STATE");
  }

  const { completedLessons, totalLessons } = record;
  const phase: ProgressPhase = completedLessons === 0
    ? "not_started"
    : completedLessons === totalLessons
      ? "completed"
      : "in_progress";

  return {
    courseId: record.courseId,
    completedLessons,
    totalLessons,
    remainingLessons: totalLessons - completedLessons,
    phase,
  };
}
~~~

Hàm này không biết response JSON v1/v2. Nó có thể được kiểm thử độc lập và tái sử dụng cho HTTP, CLI hoặc worker. `ProgressSummary` là một **output model thuộc ứng dụng**, có thể ổn định ngay cả khi API ngoài thay đổi nhiều phiên bản.

### 4.2. Input port và gateway port

File minh họa `src/core/get-learning-progress.ts`:

~~~ts
import {
  InvalidProgressError,
  summarizeProgress,
  type ProgressRecord,
  type ProgressSummary,
} from "./learning-progress";

export type GetProgressCommand = Readonly<{
  courseId: string;
  learnerId: string;
}>;

export type GetProgressResult =
  | Readonly<{ kind: "found"; progress: ProgressSummary }>
  | Readonly<{ kind: "not_found" }>;

export interface GetProgressInputPort {
  execute(command: GetProgressCommand): Promise<GetProgressResult>;
}

export interface ProgressReader {
  findForLearner(
    courseId: string,
    learnerId: string,
  ): Promise<ProgressRecord | null>;
}

export class GetLearningProgress implements GetProgressInputPort {
  constructor(private readonly reader: ProgressReader) {}

  async execute(command: GetProgressCommand): Promise<GetProgressResult> {
    if (!command.courseId.trim() || !command.learnerId.trim()) {
      throw new InvalidProgressError("INVALID_PROGRESS_COMMAND");
    }

    const record = await this.reader.findForLearner(
      command.courseId,
      command.learnerId,
    );
    if (!record) return { kind: "not_found" };

    if (
      record.courseId !== command.courseId ||
      record.learnerId !== command.learnerId
    ) {
      throw new InvalidProgressError("MISMATCHED_PROGRESS_IDENTITY");
    }

    return {
      kind: "found",
      progress: summarizeProgress(record),
    };
  }
}
~~~

Điểm cần lưu ý:

- `GetLearningProgress` không nhận `apiVersion`; cùng một use case trả kết quả cho cả v1 và v2.
- `learnerId` phải đến từ principal đáng tin cậy của inbound adapter, không lấy từ body do client tự khai.
- `ProgressReader` là port do core sở hữu; SQL adapter phải truy vấn theo **cả khóa học và học viên** để không trả dữ liệu của người khác.
- `not_found` chỉ diễn tả không có tiến độ người dùng được phép nhìn thấy. Database timeout phải là lỗi hạ tầng riêng, không biến thành `not_found`.
- Việc bắt dữ liệu không nhất quán là trách nhiệm bảo vệ core và adapter; không cho mapper tự sửa số bài hoàn thành thành một giá trị khác.

## 5. Hai response contract nằm ở HTTP adapter

File minh họa `src/adapters/http/progress-contracts.ts`:

~~~ts
import type { ProgressSummary } from
  "../../core/learning-progress";

export type ProgressV1Response = Readonly<{
  course_id: string;
  completed: number;
  total: number;
  finished: boolean;
}>;

export type ProgressV2Response = Readonly<{
  course: Readonly<{ id: string }>;
  lessons: Readonly<{
    completed: number;
    total: number;
    remaining: number;
  }>;
  phase: "not_started" | "in_progress" | "completed";
}>;

export function toProgressV1(
  progress: ProgressSummary,
): ProgressV1Response {
  return {
    course_id: progress.courseId,
    completed: progress.completedLessons,
    total: progress.totalLessons,
    finished: progress.phase === "completed",
  };
}

export function toProgressV2(
  progress: ProgressSummary,
): ProgressV2Response {
  return {
    course: { id: progress.courseId },
    lessons: {
      completed: progress.completedLessons,
      total: progress.totalLessons,
      remaining: progress.remainingLessons,
    },
    phase: progress.phase,
  };
}
~~~

**Chỗ duy nhất biết các tên field v1/v2 là outer adapter.** Đổi `finished` thành `phase` hoặc nhóm `lessons` không yêu cầu sửa `summarizeProgress` hay `GetLearningProgress`. Một client cũ có thể tiếp tục dùng v1 trong khi client mới dùng v2.

Mapper có thể chuyển tên và cấu trúc, nhưng **không nên quyết định lại chính sách**. Chẳng hạn đổi quy tắc hoàn thành thành “đạt 80% bài học” trong `toProgressV2` sẽ khiến hai client nhận kết luận nghiệp vụ khác nhau cho cùng một khóa học. Nếu chính sách thật thay đổi, hãy cập nhật chính sách core bằng yêu cầu nghiệp vụ, không che giấu nó trong version mapper.

## 6. HTTP controller chọn hợp đồng, không chọn chính sách

File minh họa `src/adapters/http/progress-controller.ts`:

~~~ts
import type { GetProgressInputPort } from
  "../../core/get-learning-progress";
import {
  toProgressV1,
  toProgressV2,
} from "./progress-contracts";

export type ApiVersion = "v1" | "v2";

export type HttpRequest = Readonly<{
  params: Readonly<{ courseId?: unknown }>;
  principal?: Readonly<{ learnerId: string }>;
}>;

export type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

function errorResponse(
  version: ApiVersion,
  status: number,
  code: string,
): HttpResponse {
  return version === "v1"
    ? { status, body: { error: code } }
    : { status, body: { error: { code } } };
}

export class ProgressController {
  constructor(
    private readonly useCase: GetProgressInputPort,
    private readonly version: ApiVersion,
  ) {}

  async handle(req: HttpRequest): Promise<HttpResponse> {
    const learnerId = req.principal?.learnerId.trim();
    if (!learnerId) {
      return errorResponse(this.version, 401, "UNAUTHENTICATED");
    }

    if (typeof req.params.courseId !== "string") {
      return errorResponse(this.version, 400, "INVALID_COURSE_ID");
    }
    const courseId = req.params.courseId.trim();
    if (!courseId) {
      return errorResponse(this.version, 400, "INVALID_COURSE_ID");
    }

    const result = await this.useCase.execute({ courseId, learnerId });
    if (result.kind === "not_found") {
      return errorResponse(this.version, 404, "PROGRESS_NOT_FOUND");
    }

    return {
      status: 200,
      body: this.version === "v1"
        ? toProgressV1(result.progress)
        : toProgressV2(result.progress),
    };
  }
}
~~~

Các lựa chọn như 400, 401, 404 và error envelope là **hợp đồng HTTP** trong ví dụ. Core chỉ có `found/not_found`. Không bắt mọi exception rồi trả 404: nếu `ProgressReader` mất kết nối database, middleware xử lý lỗi ở ranh giới HTTP phải ghi log an toàn và trả lỗi máy chủ phù hợp.

Một dự án có thể tạo `ProgressV1Controller` và `ProgressV2Controller` riêng nếu request/response protocol khác biệt lớn. Ví dụ này dùng **một controller nhận version được cố định khi wiring**, không truyền version vào use case. Khi khác biệt tăng, tách controller cũng không buộc tách chính sách nghiệp vụ.

### 6.1. Composition root lắp cùng input port cho hai route

File minh họa `src/bootstrap/progress-routes.ts`:

~~~ts
import { GetLearningProgress } from "../core/get-learning-progress";
import { SqlProgressReader } from "../adapters/sql-progress-reader";
import { ProgressController } from "../adapters/http/progress-controller";

export function buildProgressRoutes(db: ProgressDbClient) {
  const reader = new SqlProgressReader(db);
  const useCase = new GetLearningProgress(reader);

  return {
    v1: new ProgressController(useCase, "v1"),
    v2: new ProgressController(useCase, "v2"),
  };
}

// HTTP framework router ở outer layer:
// GET /api/v1/me/courses/:courseId/progress → routes.v1.handle(req)
// GET /api/v2/me/courses/:courseId/progress → routes.v2.handle(req)
~~~

`ProgressDbClient` và `SqlProgressReader` là concrete infrastructure contracts/implementations giả định đã có tại outer layer. Đoạn wiring mô tả dependency graph, không phải một project biên dịch độc lập. Adapter SQL phải lọc theo `courseId` và `learnerId`, không chỉ lọc ở controller hoặc UI:

~~~sql
SELECT course_id, learner_id, completed_lessons, total_lessons
FROM learning_progress
WHERE course_id = :course_id
  AND learner_id = :learner_id;
~~~

Biến `:course_id` và `:learner_id` phải được truyền dưới dạng bound parameters theo driver thực, không nối thẳng chuỗi từ request. Query trên là minh họa hợp đồng truy xuất, không thay thế kiểm soát phân quyền ở use case/hạ tầng khi hệ có nhiều tổ chức hoặc vai trò truy cập khác nhau.

## 7. API version được định danh thế nào?

Không có cách versioning duy nhất phù hợp mọi API. Cần chọn một quy ước có thể tài liệu hóa và vận hành đồng nhất.

| Chiến lược | Ví dụ minh họa | Ưu điểm | Cần lưu ý |
| --- | --- | --- | --- |
| **URI path** | `/api/v1/... `, `/api/v2/...` | Rõ ràng khi debug, route và cache thường dễ phân biệt | URL thay khi chuyển phiên bản |
| **Media type negotiation** | `Accept: application/vnd.learning.progress.v2+json` | Giữ URI tài nguyên, mô tả representation | Client/proxy/cache phải xử lý `Accept` và `Vary` đúng |
| **Header phiên bản riêng** | `API-Version: 2` | Không đổi path | Phải thống nhất với gateway/cache, logging và tooling |
| **Thay đổi cộng dồn không tách phiên bản** | Giữ v1, thêm field tùy chọn | Giảm số endpoint song song | Chỉ an toàn khi thực sự tương thích với consumer |

Trong bài, ta chọn **URI version** vì hai shape JSON khác nhau và cần hỗ trợ ứng dụng di động cập nhật không đồng thời.

**Version của API không đồng nhất với version của ứng dụng, database schema hoặc domain.** Một lần deploy có thể phục vụ cả v1/v2. Ngược lại, cùng v1 có thể được bảo trì nhiều lần mà vẫn giữ hợp đồng tương thích.

### 7.1. Không gắn version vào entity

~~~ts
// Tránh đưa lựa chọn transport vào domain:
class LearningProgress {
  toApiV1Json() { /* ... */ }
  toApiV2Json() { /* ... */ }
}
~~~

Domain entity có trách nhiệm bảo vệ chính sách và bất biến, không phải quyết định HTTP media type hoặc JSON field. Các hàm `toProgressV1`, `toProgressV2` được đặt ở adapter để client có thể phát triển độc lập.

## 8. Tương thích: thay đổi schema và thay đổi ngữ nghĩa

**Backward compatibility** ở đây nghĩa là consumer đang hoạt động theo hợp đồng cũ vẫn nhận và xử lý đúng response khi provider thay đổi. Đánh giá phải căn cứ cả **schema và ngữ nghĩa**, không chỉ việc JSON có parse được.

| Thay đổi | Mức rủi ro với consumer cũ | Lý do |
| --- | --- | --- |
| Thêm field response tùy chọn | Thường thấp nhưng không bảo đảm | Một số client dùng strict decoding và từ chối field lạ |
| Xóa/đổi tên `finished` | Cao, **breaking** | Client cũ vẫn đọc field đó |
| Đổi `finished: boolean` thành `phase: string` | **Breaking** | Thay tên, kiểu và tập giá trị |
| Đổi `completed` từ number sang string | **Breaking** | Client có kiểm tra kiểu, phép tính và serialization riêng |
| Giữ tên field nhưng đổi nghĩa hoặc đơn vị | **Breaking về ngữ nghĩa** | Client hiển thị/tính toán sai dù vẫn parse được |
| Thêm giá trị enum phase mới | Có thể breaking | Client có switch xử lý exhaustive |
| Đổi `null` thành thiếu field | Có thể breaking | `null`, `undefined` và absent mang nghĩa khác nhau |
| Thêm field bắt buộc vào request | Thường breaking | Client cũ không gửi dữ liệu |
| Đổi status/error code hoặc retry semantics | Có thể breaking | Client có nhánh hiển thị, retry hoặc xử lý lỗi cố định |
| Đổi pagination/sort/cursor | Có thể breaking | Client có thể mất/trùng dữ liệu giữa trang |

Một số thay đổi không chạm schema vẫn có thể phá client: đổi mặc định sắp xếp, bỏ phân biệt 404/403, thay cách giới hạn rate limit hoặc bỏ hỗ trợ một dạng input từng được chấp nhận. Vì vậy **contract bao gồm hành vi quan sát được**, không chỉ các interface TypeScript.

### 8.1. Khi nào thay đổi buộc sửa model nghiệp vụ?

Không cần sửa core khi chỉ:

- Đổi tên field transport, nhóm object, chuyển camelCase ↔ snake_case.
- Dịch nhãn giao diện hoặc điều chỉnh bố cục.
- Thêm endpoint/route mới cho cùng output.
- Thay JSON error envelope ở adapter mà vẫn giữ ngữ nghĩa lỗi.

Cần xem xét sửa core khi yêu cầu thay đổi **quy tắc hoặc dữ kiện mà use case thực sự cần**, chẳng hạn:

- Khóa học được hoàn thành khi vượt một ngưỡng phần trăm mới.
- Bổ sung miễn trừ bài học hoặc tính trọng số khác nhau.
- Thêm quyền xem tiến độ của người quản lý theo vai trò nghiệp vụ mới.
- Một tác vụ mới cần tính “được cấp chứng chỉ hay chưa” theo chính sách riêng.

Nếu chỉ v2 muốn có **nội dung nghiệp vụ mới**, đừng tự tính ở mapper để giữ giả vờ rằng core không cần thay đổi. Có thể tạo use case mới hoặc mở rộng application model đúng theo yêu cầu.

## 9. UI và client adapter cũng cần ranh giới rõ

Client không nên dùng JSON response như một entity nghiệp vụ có thể thay đổi tùy ý. Phía giao diện thường có **API client/transport adapter** và **ViewModel** của riêng nó:

~~~mermaid
flowchart LR
  API["V2 JSON response"] --> Client["API client / decoder"]
  Client --> VM["ProgressViewModel"]
  VM --> UI["React / mobile / CLI view"]
  UI --> User["Người học"]
~~~

Client adapter có thể kiểm tra shape của dữ liệu nhận được, chuyển field thành ViewModel ổn định và quyết định cách hiển thị. Ví dụ trong một web client dùng v2:

~~~ts
import type { ProgressV2Response } from
  "./generated-api-types";

type ProgressViewModel = Readonly<{
  heading: string;
  subtitle: string;
  isFinished: boolean;
}>;

function toProgressViewModel(
  data: ProgressV2Response,
  locale: "vi" | "en",
): ProgressViewModel {
  const labels = {
    vi: { done: "Hoàn thành", active: "Đang học", new: "Chưa bắt đầu" },
    en: { done: "Completed", active: "In progress", new: "Not started" },
  }[locale];

  const subtitle = data.phase === "completed"
    ? labels.done
    : data.phase === "not_started"
      ? labels.new
      : labels.active;

  return {
    heading: locale === "vi" ? "Tiến độ khóa học" : "Course progress",
    subtitle,
    isFinished: data.phase === "completed",
  };
}
~~~

Đây là **quyết định trình bày**: dịch trạng thái nghiệp vụ thành nhãn người dùng. UI không được tự định nghĩa lại rằng 7/8 bài học là `completed` chỉ để hiển thị màu xanh. Khi chuyển v1 → v2, UI adapter/decoder có thể thay đổi trong khi domain phía server giữ nguyên.

### 9.1. Những vấn đề thường bị bỏ sót ở client

- Mobile app có thể được cập nhật chậm; không giả định tất cả client dùng v2 ngay sau khi server deploy.
- Browser cache, CDN, proxy và client-side cache phải phân biệt phiên bản/hợp đồng; tránh trả nhầm v1 JSON cho decoder v2.
- Generated types từ OpenAPI/GraphQL giúp phát hiện sai tên trường lúc build, nhưng **không thay thế runtime validation** cho payload từ mạng.
- Nhãn tiếng Việt, định dạng ngày/tiền, màn hình trống và accessibility thuộc UI; không để domain phát ra text hard-coded theo từng locale.
- UI cần nhánh xử lý 401/404/5xx và trạng thái đang tải, không suy diễn “không có tiến độ” từ mọi lỗi mạng.

## 10. Bảo mật và lỗi phải nhất quán xuyên phiên bản

Versioning không được tạo một đường vòng bỏ qua authentication/authorization.

Trong ví dụ `/me`, danh tính `learnerId` đến từ principal đã xác thực. V1 và v2 đều gọi `GetLearningProgress` với cặp `courseId + learnerId`. Không endpoint nào nhận `learnerId` từ JSON body để cho phép đọc tiến độ người khác.

| Tình huống | Core/application | V1 HTTP | V2 HTTP |
| --- | --- | --- | --- |
| Có tiến độ | `found` | 200 với V1 JSON | 200 với V2 JSON |
| Không có tiến độ được phép thấy | `not_found` | 404, `{"error":"PROGRESS_NOT_FOUND"}` | 404, error object chứa code |
| Chưa xác thực | Chưa gọi use case | 401, error string | 401, error object |
| Thiếu course ID | Chưa gọi use case | 400, error string | 400, error object |
| Database timeout | Lỗi infrastructure | 5xx qua handler chung | 5xx qua handler chung |

Khi version lỗi có format khác nhau, **mã lỗi ổn định và ý nghĩa lỗi** vẫn cần nhất quán hoặc được ghi rõ trong tài liệu migration. Không làm lộ stack trace, SQL, thông tin khóa học của học viên khác hoặc dữ liệu nhạy cảm trong bất kỳ version nào.

**Lưu ý:** việc gom không tồn tại và không có quyền thành 404 có thể là lựa chọn bảo mật để tránh suy đoán tài nguyên; nếu API yêu cầu 403 theo chính sách, hãy mô hình hóa và tài liệu hóa rõ, nhưng đừng thay đổi tùy tiện chỉ ở v2.

## 11. Phát hành phiên bản mới theo vòng đời rõ ràng

Một thay đổi breaking nên có kế hoạch triển khai và kết thúc hỗ trợ, không chỉ thêm route `/v2` rồi để v1 tồn tại mãi không có owner.

### Giai đoạn A — Expand

1. Giữ nguyên response, status và error contract v1.
2. Thêm V2 schema/mapper/controller và tài liệu với ví dụ request/response.
3. Kiểm thử cả hai phiên bản trên cùng một snapshot nghiệp vụ.
4. Deploy server hỗ trợ đồng thời v1/v2 **trước khi** phát hành client chỉ hiểu v2.

### Giai đoạn B — Migrate

1. Phát hành web/mobile client v2 theo đợt, có khả năng rollback.
2. Theo dõi request count theo version, client/app version, error rate và lỗi decode.
3. Kiểm tra các consumer ngoài nhóm phát triển, app di động cũ và job chạy định kỳ.
4. Duy trì contract tests v1 khi v1 còn được hỗ trợ.
5. Ghi chú migration: tên field cũ/mới, kiểu và ngữ nghĩa, error envelope, những điểm cần kiểm tra lại.

### Giai đoạn C — Deprecate và retire

1. Thông báo v1 **deprecated** khi đã có phương án chuyển sang v2.
2. Công bố mốc ngừng hỗ trợ và cách liên hệ, phù hợp chính sách tương thích đã cam kết.
3. Xác minh bằng telemetry và thông tin consumer; 0 request trong một khoảng ngắn **không chắc** chứng minh không còn người dùng.
4. Chỉ sau khi đủ điều kiện, gỡ route/mapper/schema/test v1 theo quy trình change management.

~~~mermaid
flowchart LR
  Old["V1 chỉ đang phục vụ"] --> Expand["V1 + V2 hoạt động"]
  Expand --> Migrate["Client chuyển từng đợt"]
  Migrate --> Deprecate["Công bố v1 deprecated"]
  Deprecate --> Retire["Ngừng v1 theo cam kết"]
~~~

Không có thời hạn chung bắt buộc cho mọi sản phẩm. Với ứng dụng di động, consumer B2B hoặc tích hợp offline, thời gian di chuyển có thể dài hơn web client do đội ngũ tự quản lý.

### 11.1. Cần quan sát những gì?

| Tín hiệu | Tác dụng |
| --- | --- |
| Lưu lượng theo v1/v2 và client version | Biết ai còn sử dụng hợp đồng cũ |
| Lỗi decode và validation phía client | Phát hiện thay đổi phá schema |
| Tỷ lệ 4xx/5xx theo version | Phát hiện sai mapping hoặc auth khác nhau |
| p95 latency/payload size | Kiểm tra v2 có gây chi phí ngoài dự kiến |
| Contract test và integration test | Bảo vệ semantics khi refactor adapter |
| Danh sách consumer còn dùng v1 | Ra quyết định thời điểm sunset có căn cứ |

Không ghi bearer token, thông tin định danh nhạy cảm hoặc toàn bộ body tiến độ vào log. Sử dụng metric gắn nhãn version với cardinality có kiểm soát.

## 12. Kiểm thử tách chính sách khỏi hợp đồng API

Các ví dụ dưới đây dùng **Vitest** trong một dự án TypeScript đã cấu hình phù hợp. Mục tiêu là cho thấy kiểm thử có thể tách thành ba lớp: chính sách/use case, mapper hợp đồng, HTTP adapter.

### 12.1. Domain và use case chỉ có một bộ kiểm thử

File minh họa `test/get-learning-progress.test.ts`:

~~~ts
import { describe, expect, it } from "vitest";
import {
  GetLearningProgress,
  type ProgressReader,
} from "../src/core/get-learning-progress";
import {
  summarizeProgress,
  type ProgressRecord,
} from "../src/core/learning-progress";

const record: ProgressRecord = {
  courseId: "CLEAN-101",
  learnerId: "learner-7",
  completedLessons: 7,
  totalLessons: 8,
};

describe("core progress policy", () => {
  it("tính trạng thái và số bài còn lại nhất quán", () => {
    expect(summarizeProgress(record)).toEqual({
      courseId: "CLEAN-101",
      completedLessons: 7,
      totalLessons: 8,
      remainingLessons: 1,
      phase: "in_progress",
    });
  });

  it("từ chối dữ liệu hoàn thành vượt tổng số bài", () => {
    expect(() => summarizeProgress({
      ...record,
      completedLessons: 9,
    })).toThrow("INVALID_PROGRESS_STATE");
  });

  it("truy vấn đúng học viên và không biết API version", async () => {
    const reader: ProgressReader = {
      async findForLearner(courseId, learnerId) {
        if (courseId !== record.courseId || learnerId !== record.learnerId) {
          return null;
        }
        return record;
      },
    };
    const useCase = new GetLearningProgress(reader);

    await expect(useCase.execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
    })).resolves.toEqual({
      kind: "found",
      progress: summarizeProgress(record),
    });
  });
});
~~~

Không cần `progressV1Test` và `progressV2Test` cho cùng quy tắc miền. Một bộ test chính sách dùng chung sẽ bảo vệ cả hai giao diện.

### 12.2. Contract tests khóa chặt hai representation

File minh họa `test/progress-contracts.test.ts`:

~~~ts
import { describe, expect, it } from "vitest";
import {
  toProgressV1,
  toProgressV2,
} from "../src/adapters/http/progress-contracts";
import type { ProgressSummary } from "../src/core/learning-progress";

const summary: ProgressSummary = {
  courseId: "CLEAN-101",
  completedLessons: 7,
  totalLessons: 8,
  remainingLessons: 1,
  phase: "in_progress",
};

describe("published progress contracts", () => {
  it("giữ đúng shape v1 cho mobile client cũ", () => {
    expect(toProgressV1(summary)).toEqual({
      course_id: "CLEAN-101",
      completed: 7,
      total: 8,
      finished: false,
    });
  });

  it("trả v2 với phase và số bài còn lại", () => {
    expect(toProgressV2(summary)).toEqual({
      course: { id: "CLEAN-101" },
      lessons: { completed: 7, total: 8, remaining: 1 },
      phase: "in_progress",
    });
  });

  it("v1 vẫn giữ finished=true khi hoàn thành", () => {
    expect(toProgressV1({
      ...summary,
      completedLessons: 8,
      remainingLessons: 0,
      phase: "completed",
    }).finished).toBe(true);
  });

  it("hai representation đều serialize được thành JSON", () => {
    expect(() => JSON.stringify(toProgressV1(summary))).not.toThrow();
    expect(() => JSON.stringify(toProgressV2(summary))).not.toThrow();
  });
});
~~~

So sánh object bằng `toEqual` phát hiện **field thiếu, dư hoặc bị đổi** trong mapper. Nhưng test do provider tự viết chưa chứng minh mọi client xử lý được. Với hợp đồng công khai, cần kết hợp schema validation, integration test qua HTTP thực và **consumer-driven contract tests** hoặc test từ SDK/client đã phát hành.

### 12.3. Controller tests bảo vệ quyền và error semantics

File minh họa `test/progress-controller.test.ts`:

~~~ts
import { describe, expect, it, vi } from "vitest";
import { ProgressController } from
  "../src/adapters/http/progress-controller";
import type { GetProgressInputPort } from
  "../src/core/get-learning-progress";

const command = {
  courseId: "CLEAN-101",
  learnerId: "learner-7",
};
const request = {
  params: { courseId: "CLEAN-101" },
  principal: { learnerId: "learner-7" },
};

describe("progress HTTP controllers", () => {
  it("v1 lấy learner ID từ principal và giữ shape cũ", async () => {
    const execute = vi.fn(async () => ({
      kind: "found" as const,
      progress: {
        courseId: "CLEAN-101",
        completedLessons: 7,
        totalLessons: 8,
        remainingLessons: 1,
        phase: "in_progress" as const,
      },
    }));
    const useCase: GetProgressInputPort = { execute };
    const controller = new ProgressController(useCase, "v1");

    expect(await controller.handle(request)).toEqual({
      status: 200,
      body: {
        course_id: "CLEAN-101",
        completed: 7,
        total: 8,
        finished: false,
      },
    });
    expect(execute).toHaveBeenCalledWith(command);
  });

  it("chưa xác thực thì không gọi use case", async () => {
    const execute = vi.fn();
    const controller = new ProgressController({ execute }, "v2");

    expect(await controller.handle({
      params: { courseId: "CLEAN-101" },
    })).toEqual({
      status: 401,
      body: { error: { code: "UNAUTHENTICATED" } },
    });
    expect(execute).not.toHaveBeenCalled();
  });

  it("not_found có envelope khác nhau nhưng cùng ý nghĩa", async () => {
    const useCase: GetProgressInputPort = {
      async execute() { return { kind: "not_found" }; },
    };

    expect(await new ProgressController(useCase, "v1")
      .handle(request)).toEqual({
      status: 404,
      body: { error: "PROGRESS_NOT_FOUND" },
    });
    expect(await new ProgressController(useCase, "v2")
      .handle(request)).toEqual({
      status: 404,
      body: { error: { code: "PROGRESS_NOT_FOUND" } },
    });
  });
});
~~~

Những test này không thay thế kiểm thử authentication middleware, SQL query filter, route wiring, cache hoặc HTTP serialization thực. Các phần đó cần **integration/end-to-end test** ở ranh giới adapter.

## 13. Các tình huống nâng cao khi vận hành nhiều API version

### 13.1. Một endpoint v2 cần dữ liệu mới nhưng vẫn giữ chính sách cũ

Nếu v2 cần thêm `lastActivityAt` để UI hiển thị “Hoạt động gần nhất”, có thể cần thêm dữ kiện vào query port/application output và mapper v2, nhưng **không nhất thiết đổi bất biến domain**. Phân biệt rõ:

- Thêm dữ liệu đọc/hiển thị: có thể sửa projection/use case output.
- Thêm quyết định nghiệp vụ: cần thay đổi chính sách ở core.

Đừng vội tạo `LearningProgressV2` trong domain chỉ vì API có field mới. Ngược lại, không nên cho mapper tự gọi database để bù dữ kiện thiếu mà không có hợp đồng rõ ràng; hãy thiết kế read query/port phù hợp.

### 13.2. Phiên bản API và phiên bản sự kiện không giống nhau

Một hệ thống có thể có HTTP v1/v2 và message `LearningProgressChanged` với schema riêng. Đừng gắn event schema với HTTP response vì consumer bất đồng bộ có vòng đời, thứ tự, replay và độ trễ khác. Mỗi hợp đồng cần owner và chính sách tương thích riêng.

### 13.3. Đồng bộ frontend/backend không tạo bảo đảm cho client ngoài

Ngay cả khi website do một nhóm kiểm soát có thể deploy cùng backend, ứng dụng di động, job nền hoặc bên thứ ba không cập nhật tức thì. Đánh giá phiên bản phải dựa trên **danh sách consumer thực tế**, không chỉ frontend mới nhất trong repository.

### 13.4. Nếu hệ thống đã dùng GraphQL

GraphQL thường ưu tiên **phát triển schema theo trường** và đánh dấu deprecated thay vì nhân bản toàn bộ endpoint. Tuy vậy, đổi nghĩa field, xóa field hoặc thêm enum value vẫn cần kế hoạch tương thích. Nguyên tắc ranh giới vẫn giữ nguyên: resolver/adapter chuyển request/response, không ép entity domain biết schema GraphQL.

## 14. Sai lầm thường gặp

| Sai lầm | Vì sao gây hại? | Cách cải thiện |
| --- | --- | --- |
| Đặt `if (version === "v2")` trong entity/use case | Core phụ thuộc transport | Chọn mapper/controller theo version ở outer layer |
| Đổi tên field ngay tại v1 | Client cũ có thể hỏng | Thêm v2 hoặc migration tương thích có kiểm chứng |
| Tạo hai bản chính sách miền v1/v2 chỉ vì JSON khác | Logic lặp và dễ lệch kết quả | Dùng chung core, tách transport DTO |
| Trả thẳng ORM entity làm HTTP JSON | Rò chi tiết persistence, field nội bộ | Output model + allowlist mapper |
| Mặc định thêm field luôn tương thích | Strict clients có thể không chấp nhận | Consumer contract test và theo dõi decoder |
| Đổi ngữ nghĩa `finished` mà không đổi tên/version | Client hiểu sai dù schema giữ nguyên | Xử lý như breaking semantic change |
| API v2 bỏ qua authorization của v1 | Lộ dữ liệu học viên | Dùng cùng chính sách truy cập và principal đáng tin cậy |
| Trả `not_found` khi database timeout | Che lỗi hạ tầng thành kết quả nghiệp vụ | Phân loại lỗi và dùng HTTP exception handler |
| Xóa v1 khi web mới đã chạy | Mobile/consumer cũ còn phụ thuộc | Telemetry, lịch deprecation và sunset |
| Không thử error response, chỉ thử 200 | Client lỗi ở nhánh thất bại | Test cả status, error code, auth và retry semantics |

## 15. Quy trình ra quyết định và checklist

Khi có yêu cầu “ra API v2”, hãy lần lượt hỏi:

1. **Điều gì đổi?** Chỉ tên field/format, dữ liệu hiển thị mới, hay quy tắc nghiệp vụ mới?
2. **Ai dùng v1?** Web, mobile, CLI, backend khác, đối tác hay job định kỳ?
3. **Có breaking change không?** Xét request, response, enum, null, lỗi, pagination, thứ tự và ngữ nghĩa.
4. **Core có cần đổi không?** Nếu chỉ đổi representation, giữ nguyên domain/use case; nếu đổi chính sách, đặt thay đổi trong core.
5. **Boundary nào sở hữu version?** HTTP mapper/controller, OpenAPI schema và API client ở outer layer.
6. **Có chạy v1/v2 song song được không?** Lắp cùng use case cho hai route, tách mapping và contract test.
7. **Bảo mật và lỗi có nhất quán không?** Principal, authorization, resource visibility, 4xx/5xx và dữ liệu nhạy cảm.
8. **Client chuyển thế nào?** Phát hành server trước, di chuyển từng nhóm, có telemetry và rollback.
9. **Khi nào được ngừng v1?** Có owner, thông báo, bằng chứng consumer đã di chuyển và thời hạn hỗ trợ rõ.

### Checklist review

- Domain có import kiểu HTTP, UI framework hoặc DTO có tên `V1/V2` không?
- Mọi phiên bản gọi cùng chính sách nghiệp vụ khi hành vi không đổi?
- Output DTO của application có trung lập giao thức?
- V1 có giữ nguyên shape, kiểu và ngữ nghĩa đã công bố?
- V2 có mapper rõ ràng, không tự đưa quy tắc mới vào tầng trình bày?
- API client có xử lý đầy đủ error branches và schema runtime không?
- Có contract tests cho cả v1/v2, tích hợp HTTP và consumer quan trọng?
- Cache, logging, metrics, tài liệu và lịch hỗ trợ có phân biệt phiên bản?
- Không client nào bị buộc cập nhật cùng lúc với server khi chưa có thỏa thuận?

### Câu hỏi vận dụng

1. API v1 trả `finished: false`; v2 muốn trả `phase: "in_progress"`. Cần sửa domain không?
2. Một client dùng strict JSON decoder. Thêm trường tùy chọn vào response v1 có luôn an toàn không?
3. V2 cần thêm số bài học được miễn theo chính sách mới. Mapper có được tự tính từ JSON không?
4. Vì sao `/api/v2/me/...` không được lấy `learnerId` từ body do client cung cấp?
5. Client v2 đã deploy cho web nhưng 30% mobile vẫn gọi v1. Có thể xóa route v1 ngay không?
6. Hai phiên bản trả status 404 nhưng error envelope khác nhau. Cần test những gì?

**Gợi ý:** (1) không, nếu chỉ đổi biểu diễn; (2) không, phải kiểm tra consumer; (3) cần xác định chính sách/dữ kiện ở core; (4) bảo vệ quyền và chống giả danh; (5) chưa, cần lịch hỗ trợ và migration; (6) status, mã lỗi, shape, auth và client behavior.

## 16. Kết luận

**Tiến hóa API là tiến hóa hợp đồng giao tiếp**, không mặc nhiên là tiến hóa model nghiệp vụ. Khi nhu cầu chỉ là đổi tên trường, nhóm JSON, response envelope hoặc cách giao diện trình bày, hãy giữ chính sách ở domain/use case và tạo mapper/controller phiên bản ở vòng ngoài. Cùng một input port có thể phục vụ nhiều API version mà không vi phạm Dependency Rule.

Khi có thay đổi breaking, cần bảo vệ consumer đang dùng v1 bằng hợp đồng tương thích, test, phát hành song song, telemetry và quy trình deprecation/sunset rõ ràng. Chỉ sửa model miền khi **ý nghĩa nghiệp vụ hoặc invariant thật sự thay đổi**. Cách tách này cho phép nâng cấp API và UI độc lập, giảm trùng lặp chính sách và giữ hệ thống Clean Architecture dễ kiểm thử, dễ tái cấu trúc khi công nghệ và nhu cầu giao diện thay đổi.
