# Lựa chọn presenter riêng hoặc ánh xạ trực tiếp cho API đơn giản

Trong **Clean Architecture**, Presenter chuyển kết quả của Use Case thành hình dạng mà một bên tiêu thụ cần: JSON response cho REST API, dữ liệu để render màn hình, bảng cho CLI hoặc thông điệp của một kênh khác. Nhiệm vụ ấy quan trọng, nhưng **không bắt buộc mọi endpoint phải có một class Presenter riêng**.

Với API rất đơn giản, một phép ánh xạ tường minh ngay trong HTTP adapter có thể đủ rõ, dễ kiểm thử và không tạo thêm lớp trung gian. Khi hợp đồng trả về phức tạp hơn, nhiều màn hình/kênh sử dụng chung Use Case, hoặc định dạng và xử lý lỗi có lý do thay đổi riêng, **Presenter độc lập** sẽ giúp cô lập những thay đổi đó khỏi Controller và Application.

Đây là bài thuộc chương **Presenter** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Module hướng tới áp dụng Clean Architecture để tách Entity, Use Case, boundary, adapter và composition root khỏi giao diện, database và framework theo **Dependency Rule**, từ đó dễ thay đổi công nghệ và kiểm thử phụ thuộc. Chủ đề cụ thể của bài là **“Lựa chọn presenter riêng hoặc ánh xạ trực tiếp cho API đơn giản”**; không có ghi chú phạm vi bổ sung.

**Thông điệp chính:** chọn **mức độ tách Presenter dựa trên số trách nhiệm và lý do thay đổi**, không dựa trên số lượng class mà sơ đồ mẫu có. Dù chọn cách nào, **Use Case vẫn trả kết quả ứng dụng**, không phụ thuộc HTTP response, UI framework hoặc định dạng trình bày.

## 1. Hai lựa chọn hợp lệ, một nguyên tắc không đổi

Có thể triển khai cùng một API theo hai cách.

**Cách A — Ánh xạ trực tiếp tại adapter:**

~~~text
HTTP Request
  → Controller / Input Adapter
  → GetPublishedCourse Use Case
  → GetPublishedCourseResult
  → Hàm map nhỏ trong Controller / HTTP Adapter
  → HTTP Response DTO
~~~

**Cách B — Presenter riêng:**

~~~text
HTTP Request
  → Controller / Input Adapter
  → GetPublishedCourse Use Case
  → GetPublishedCourseResult
  → CourseHttpPresenter
  → HTTP Response DTO
~~~

Cả hai cách đều có thể đúng nếu bảo đảm:

1. Use Case không import `Request`, `Response`, HTTP status, JSON serializer hoặc Presenter cụ thể.
2. Tầng ngoài biết kiểu output do Application sở hữu và chuyển nó thành dữ liệu của kênh ngoài.
3. Logic nghiệp vụ như quyền truy cập, trạng thái được phép, tính học phí và bất biến miền không được chuyển sang Presenter.
4. Không trả thẳng Domain Entity hoặc ORM object cho client chỉ vì nó serialize được.
5. Có kiểm soát rõ ràng **trường nào được công bố** trong response.

**“Ánh xạ trực tiếp” không có nghĩa bỏ qua trách nhiệm trình bày.** Nó chỉ có nghĩa trách nhiệm đó đủ đơn giản để đặt gần Controller thay vì tạo một module/class Presenter riêng.

## 2. Phân biệt Output Model, Response DTO và View Model trước khi quyết định

| Mô hình | Người sở hữu thường gặp | Ý nghĩa | Ví dụ |
| --- | --- | --- | --- |
| **Use Case Output Model** | Application | Kết quả có nghĩa với mục tiêu ứng dụng | `courseId`, `level: "BASIC"`, `publishedAtEpochMs` |
| **Response DTO** | HTTP/GraphQL/message adapter | Hợp đồng dữ liệu công bố qua một giao thức | `id`, `level: "beginner"`, `publishedAt` ISO 8601 |
| **View Model** | Presenter/UI adapter | Dữ liệu đã sẵn sàng cho một màn hình | `levelText: "Cơ bản"`, `publishedDateText`, `lessonCountLabel` |
| **Domain Model** | Domain | Đối tượng có identity, invariant và hành vi | `Course.isPublic()` |
| **ORM Model / Row** | Persistence adapter | Biểu diễn để truy vấn/lưu bền vững | `publication_state`, `published_at_ms` |

Các model có thể cùng vài field, nhưng **lý do thay đổi khác nhau**:

- API đổi `publishedAt` sang cấu trúc khác: Response DTO thay đổi.
- Giao diện chuyển từ tiếng Việt sang tiếng Anh: View Model hoặc formatter thay đổi.
- Chính sách “khóa học nào được công khai” thay đổi: Domain/Application thay đổi.
- Database đổi từ SQL sang document store: Persistence adapter thay đổi.

Presenter riêng hữu ích khi cần bảo vệ các lý do thay đổi khác nhau. Nếu các output trùng ngữ nghĩa, chỉ có một consumer và không có format đáng kể, **một phép map thuần ở adapter cũng hoàn toàn chấp nhận được**.

## 3. Dependency Rule không yêu cầu một class Presenter cho mọi endpoint

~~~mermaid
flowchart TB
    CONTROLLER["HTTP Controller<br/>Input Adapter"] --> APP["GetPublishedCourse<br/>Use Case + Output Model"]
    APP --> DOMAIN["Course<br/>Domain Entity"]
    APP --> PORT["CourseReader<br/>Output Port"]
    DB["Persistence Adapter"] --> PORT
    DB --> DOMAIN
    PRESENT["HTTP Presenter<br/>hoặc map trực tiếp"] --> APP
    CONTROLLER --> PRESENT
    ROOT["Composition Root"] --> CONTROLLER
    ROOT --> DB
    ROOT --> APP
~~~

**Mũi tên thể hiện phụ thuộc mã nguồn.** Khi Use Case gọi Repository port ở runtime, implementation phía ngoài thực hiện truy vấn; điều đó không đổi hướng import.

Điều phải tránh:

~~~typescript
// PHẢN VÍ DỤ: Use Case biết HTTP response.
export class GetPublishedCourse {
  async execute(input: Input): Promise<Express.Response> {
    // ...
  }
}
~~~

hoặc:

~~~typescript
// PHẢN VÍ DỤ: Application import Presenter cụ thể.
import { CourseHttpPresenter } from "../adapters/http/CourseHttpPresenter";
~~~

Cách đúng: **Use Case xuất một Result/Output trung lập**. Controller có thể tự map kết quả hoặc nhờ Presenter ở vòng ngoài. Nếu dùng Output Boundary interface do Application sở hữu, implementation Presenter vẫn ở vòng ngoài (xem mục 16).

**Nguyên tắc quyết định là vị trí phụ thuộc, không phải tên file.** Hàm `toCourseResponseDto()` đặt trong HTTP adapter vẫn là một thao tác trình bày dù không tồn tại lớp `CoursePresenter`.

## 4. Khi nào ánh xạ trực tiếp là lựa chọn tốt?

Một API thường phù hợp với direct mapping khi có phần lớn đặc điểm sau:

- **Một kênh đầu ra duy nhất**, ví dụ một endpoint REST.
- Dữ liệu đầu ra ít trường, có cấu trúc dễ hiểu và ổn định.
- Ít hoặc không có khác biệt định dạng; không cần locale, timezone hoặc view-specific labels phức tạp.
- Chỉ vài trường hợp kết quả có thể phân biệt, như `FOUND / NOT_FOUND / INVALID_INPUT`.
- Không có nhiều phiên bản API hoặc consumer dùng hợp đồng khác nhau.
- Controller vẫn ngắn và có thể đọc hết logic ánh xạ mà không bị phân tán trách nhiệm.
- Phép chuyển đổi không lặp lại trên nhiều endpoint.

Ví dụ API `GET /courses/:courseId` chỉ trả ID, tên, trình độ, số bài học và thời điểm công bố. Controller có thể gọi Use Case và tạo một object JSON có các trường được chọn **rõ ràng**.

**Không nên hiểu “đơn giản” chỉ bằng số trường.** Hai field có ngữ nghĩa khó như `amount` và `currency` vẫn có thể đòi converter/formatter riêng. Ngược lại, 12 trường thuần có thể map tường minh khá dễ nếu không có nhiều biến thể.

## 5. Khi nào Presenter riêng bắt đầu tạo giá trị?

Nên cân nhắc Presenter độc lập nếu có một hoặc nhiều dấu hiệu:

1. **Nhiều dạng đầu ra**: REST, GraphQL, web View Model, mobile BFF hoặc CLI.
2. **Định dạng đáng kể**: đơn vị tiền, timezone, locale, accessibility labels, số thập phân và độ chính xác.
3. **Nhiều nhánh kết quả**: thành công một phần, pending, đã hoàn tất, bị từ chối, xung đột, chưa xác định kết quả.
4. **API version hóa**: v1/v2 có tên trường và enum khác, cần kiểm thử hợp đồng.
5. **Dữ liệu nhạy cảm hoặc visibility policy**: cần whitelist output và kiểm tra những trường được phép công bố theo hợp đồng.
6. **Trùng lặp ở nhiều Controller**: cùng một Output Model đang được map giống nhau ở nhiều nơi.
7. **Controller trở nên khó đọc**: parsing input, gọi Use Case, mapping output, format tiền/ngày và error handling trộn trong một hàm.
8. **Nhóm phụ trách UI/API thay đổi độc lập với nhóm Domain**: việc tách giúp khoanh vùng review và test.
9. **Thay đổi UI diễn ra thường xuyên**: labels, tone, placeholder và dạng progress của từng màn hình không nên lọt vào Application.
10. **Cần test riêng việc trình bày** mà không khởi động HTTP server hay chạy Use Case.

Presenter riêng có thể đơn giản là **một pure function** `presentCourse(result)`. Không bắt buộc dùng class, dependency injection hoặc một interface mỗi lần chỉ trả một object.

## 6. Bảng quyết định: chọn theo chi phí thay đổi

| Tình huống | Lựa chọn khởi đầu hợp lý | Khi nào xem xét tách |
| --- | --- | --- |
| Health check trả `{ healthy: true }` | Ánh xạ trực tiếp hoặc dùng kiểu thuần chung | Khi endpoint cần version hoặc nhiều shape |
| GET một Course public, 5 trường | Ánh xạ trực tiếp với whitelist field | Khi thêm nhiều consumer/formatters |
| POST tạo Enrollment, trả ID | Direct mapping + mã trạng thái rõ | Khi lỗi/workflow, version hoặc response phức tạp |
| GET chi tiết học phí theo locale | Presenter riêng hoặc formatter module rõ | Ngay khi tiền/timezone/phân quyền đáng kể |
| Trang dashboard có nhãn, badges, accessibility | View Presenter riêng | Thường từ đầu nếu state UI phong phú |
| REST v1/v2 dùng chung một Use Case | Presenter/mapper theo version | Khi có hợp đồng version thực sự khác |
| CLI và HTTP trả cùng output ứng dụng | Adapter/presenter riêng theo kênh | Khi kênh có format khác |
| API trả trực tiếp nhiều ORM relations | **Phải tách domain/output khỏi ORM**; cách map tùy độ phức tạp | Không được trả ORM entity dù endpoint đơn giản |

Bảng này không phải tiêu chuẩn bắt buộc. **Mục tiêu là giảm coupling và tổng chi phí thay đổi**, không tối đa hóa số lượng lớp.

## 7. Ví dụ xuyên suốt: API xem khóa học đã công bố

Giả sử nền tảng học tập có endpoint:

~~~http
GET /courses/course-42
Accept: application/json
~~~

Hợp đồng API v1:

~~~json
{
  "id": "course-42",
  "title": "Clean Architecture",
  "level": "beginner",
  "lessons": { "total": 8 },
  "publishedAt": "2026-01-01T00:00:00.000Z"
}
~~~

Các quy tắc minh họa:

- Chỉ khóa học ở trạng thái `PUBLISHED` mới được xuất hiện trong API công khai.
- Khóa học đã công bố phải có ít nhất một bài học và thời điểm công bố hợp lệ.
- Use Case trả dữ liệu trung lập, không trả tên JSON field hay HTTP status.
- Presenter/controller chuyển `level: "BASIC"` thành mã public `"beginner"`.
- ORM và database schema không được lộ vào output.
- Khi khóa học không tồn tại hoặc chưa công bố, consumer nhận kết quả không tìm thấy theo contract, không biết lý do nội bộ.

Sơ đồ đường đi:

~~~mermaid
sequenceDiagram
    participant Client
    participant HTTP as Controller
    participant UC as GetPublishedCourse
    participant Repo as CourseReader port
    participant Adapter as Persistence Adapter
    participant Domain as Course Entity
    Client->>HTTP: GET /courses/course-42
    HTTP->>UC: execute({courseId})
    UC->>Repo: findById(courseId)
    Repo->>Adapter: runtime dispatch
    Adapter-->>UC: Course hoặc null
    UC->>Domain: publicSummary()
    Domain-->>UC: Summary hoặc null
    UC-->>HTTP: GetPublishedCourseResult
    HTTP->>HTTP: Map trực tiếp hoặc gọi Presenter
    HTTP-->>Client: JSON response
~~~

Trong sơ đồ, lời gọi adapter qua port chỉ là minh họa runtime; mã nguồn Repository port do phía trong sở hữu và adapter import để triển khai.

## 8. Domain Model: bất biến không thuộc Presenter

~~~typescript
// domain/Course.ts
export type CourseLevel =
  | "BASIC"
  | "INTERMEDIATE"
  | "ADVANCED";

export type CourseStatus = "DRAFT" | "PUBLISHED";

export type PublicCourseSummary = Readonly<{
  id: string;
  title: string;
  level: CourseLevel;
  lessonCount: number;
  publishedAtEpochMs: number;
}>;

export class Course {
  readonly #lessonIds: readonly string[];

  constructor(
    readonly id: string,
    readonly title: string,
    readonly level: CourseLevel,
    private readonly status: CourseStatus,
    lessonIds: readonly string[],
    private readonly publishedAtEpochMs: number | null
  ) {
    if (![id, title].every(
      value => typeof value === "string" && value.trim().length > 0
    )) {
      throw new Error("INVALID_COURSE_ID_OR_TITLE");
    }

    if (!["BASIC", "INTERMEDIATE", "ADVANCED"].includes(level)) {
      throw new Error("INVALID_COURSE_LEVEL");
    }

    if (status !== "DRAFT" && status !== "PUBLISHED") {
      throw new Error("INVALID_COURSE_STATUS");
    }

    if (lessonIds.some(
      lessonId => typeof lessonId !== "string" ||
                  lessonId.trim().length === 0
    ) || new Set(lessonIds).size !== lessonIds.length) {
      throw new Error("INVALID_LESSON_IDS");
    }

    if (status === "PUBLISHED" &&
        (lessonIds.length === 0 ||
         publishedAtEpochMs === null)) {
      throw new Error("INVALID_PUBLISHED_COURSE");
    }

    if (publishedAtEpochMs !== null &&
        (!Number.isSafeInteger(publishedAtEpochMs) ||
         publishedAtEpochMs < 0)) {
      throw new Error("INVALID_PUBLICATION_TIME");
    }

    this.#lessonIds = Object.freeze([...lessonIds]);
  }

  publicSummary(): PublicCourseSummary | null {
    if (this.status !== "PUBLISHED" ||
        this.publishedAtEpochMs === null) {
      return null;
    }

    return Object.freeze({
      id: this.id,
      title: this.title,
      level: this.level,
      lessonCount: this.#lessonIds.length,
      publishedAtEpochMs: this.publishedAtEpochMs
    });
  }
}
~~~

Đây là một Domain Entity **minh họa**, có đủ trạng thái và hành vi để phân biệt chính sách công khai khỏi định dạng response. Quy tắc một Course PUBLISHED phải có ít nhất một bài học chỉ đúng cho ví dụ; hệ thống thực cần mô hình hóa invariant phù hợp.

Course không có phương thức `toHttpJson()`, `toResponseDto()` hoặc `formatLevelLabel()`. Nếu sau này API đổi tên field từ `id` sang `courseId`, **Domain không phải sửa**.

## 9. Application Input và Output: trung lập với HTTP

~~~typescript
// application/GetPublishedCourse.ts
import { Course, CourseLevel } from "../domain/Course";

export type GetPublishedCourseInput = Readonly<{
  courseId: string;
}>;

export type PublishedCourseOutput = Readonly<{
  courseId: string;
  title: string;
  level: CourseLevel;
  lessonCount: number;
  publishedAtEpochMs: number;
}>;

export type GetPublishedCourseResult =
  | Readonly<{
      kind: "FOUND";
      output: PublishedCourseOutput;
    }>
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "INVALID_INPUT" }>;

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export class GetPublishedCourse {
  constructor(private readonly courses: CourseReader) {}

  async execute(
    input: GetPublishedCourseInput
  ): Promise<GetPublishedCourseResult> {
    if (typeof input.courseId !== "string" ||
        !input.courseId.trim()) {
      return { kind: "INVALID_INPUT" };
    }

    const course = await this.courses.findById(
      input.courseId.trim()
    );

    if (course === null) {
      return { kind: "NOT_FOUND" };
    }

    const summary = course.publicSummary();
    if (summary === null) {
      // Không tiết lộ một khóa học chưa công bố có tồn tại.
      return { kind: "NOT_FOUND" };
    }

    return {
      kind: "FOUND",
      output: {
        courseId: summary.id,
        title: summary.title,
        level: summary.level,
        lessonCount: summary.lessonCount,
        publishedAtEpochMs: summary.publishedAtEpochMs
      }
    };
  }
}
~~~

**Điều Use Case quyết định:** khóa học không tồn tại hoặc không được công khai đều có kết quả `NOT_FOUND`; thông tin trong output là những gì tác vụ được phép công bố.

**Điều Use Case không quyết định:** HTTP 200/404/400, tên trường public `id` và `publishedAt`, ISO 8601 hoặc nhãn “Cơ bản”. Những việc ấy thuộc adapter/Presenter.

**Vì sao dùng Entity ở ví dụ?** Để nhấn mạnh việc điều kiện công bố là chính sách miền. Với truy vấn chỉ đọc có yêu cầu hiệu năng cao, Application có thể định nghĩa read port trả **projection đã lọc đúng theo contract**, thay vì luôn nạp Aggregate đầy đủ. Cả hai không làm thay đổi quy tắc về vị trí Presenter.

## 10. Lựa chọn A: map trực tiếp trong HTTP Controller

Với endpoint v1 nhỏ, ta có thể chuyển kết quả ngay trong HTTP adapter.

~~~typescript
// adapters/http/GetCourseController.ts
import {
  GetPublishedCourse,
  PublishedCourseOutput
} from "../../application/GetPublishedCourse";

export type CourseHttpResponseDto = Readonly<{
  id: string;
  title: string;
  level: "beginner" | "intermediate" | "advanced";
  lessons: Readonly<{ total: number }>;
  publishedAt: string;
}>;

type HttpRequest = Readonly<{
  params: Readonly<{ courseId?: unknown }>;
}>;

export type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

function toHttpLevel(
  level: PublishedCourseOutput["level"]
): CourseHttpResponseDto["level"] {
  switch (level) {
    case "BASIC": return "beginner";
    case "INTERMEDIATE": return "intermediate";
    case "ADVANCED": return "advanced";
    default: {
      const neverLevel: never = level;
      throw new Error("UNMAPPED_COURSE_LEVEL: " + neverLevel);
    }
  }
}

function toCourseHttpDto(
  output: PublishedCourseOutput
): CourseHttpResponseDto {
  return {
    id: output.courseId,
    title: output.title,
    level: toHttpLevel(output.level),
    lessons: { total: output.lessonCount },
    publishedAt: new Date(
      output.publishedAtEpochMs
    ).toISOString()
  };
}

export async function getCourseHttp(
  request: HttpRequest,
  useCase: GetPublishedCourse
): Promise<HttpResponse> {
  if (typeof request.params.courseId !== "string") {
    return { status: 400, body: { code: "INVALID_COURSE_ID" } };
  }

  const result = await useCase.execute({
    courseId: request.params.courseId
  });

  switch (result.kind) {
    case "FOUND":
      return { status: 200, body: toCourseHttpDto(result.output) };
    case "NOT_FOUND":
      return { status: 404, body: { code: "COURSE_NOT_FOUND" } };
    case "INVALID_INPUT":
      return { status: 400, body: { code: "INVALID_COURSE_ID" } };
  }
}
~~~

Một số điểm cần thấy rõ:

- `CourseHttpResponseDto` thuộc HTTP adapter; không bị application import.
- `toCourseHttpDto()` là một **hàm trình bày nhỏ**, dù không được đặt trong class Presenter.
- `toHttpLevel()` ánh xạ enum có chủ đích, không ép kiểu `as string`.
- Controller chỉ biết kết quả ứng dụng và chọn cấu trúc response.
- Một lỗi kỹ thuật từ Repository **không** bị nuốt rồi biến thành 404; error boundary bên ngoài phải xử lý riêng.
- Trường không có trong DTO sẽ không được công bố. Không dùng `{ ...course }` để trả mọi property của Entity.

**Điều gì làm ví dụ này vẫn “đơn giản”?** Chỉ có một response v1, ít enum và một timestamp; Controller đủ ngắn để hiểu toàn bộ luồng. Nếu thêm locale, nhiều phiên bản response và nhiều màn hình, nên cân nhắc tách.

### Direct mapping không có nghĩa Application trả HTTP object

Vẫn là cấu trúc:

~~~text
Use Case → GetPublishedCourseResult (application)
HTTP adapter → { status, body } (HTTP)
~~~

Không bao giờ cần đổi Use Case thành `execute(): Promise<HttpResponse>` chỉ để giảm một phép map.

## 11. Ưu và nhược điểm của ánh xạ trực tiếp

**Ưu điểm:**

- Ít file/class/abstraction phải đọc để hiểu một API nhỏ.
- Khởi đầu nhanh, dễ tìm nơi tạo response.
- Ít boilerplate, đặc biệt nếu dùng hàm thuần và Result union.
- Dễ viết test endpoint và test mapping tại một vị trí.
- Vẫn đúng Dependency Rule nếu chỉ map ở HTTP adapter.

**Giới hạn:**

- Dễ làm Controller phình to khi business flow và presentation cùng lớn.
- Mapping lặp lại nếu nhiều endpoint trả cùng dữ liệu.
- Thay đổi API version có thể yêu cầu sửa nhiều Controller.
- Định dạng tiền/ngày/locale trong nhiều handler dễ không nhất quán.
- Logic phân loại lỗi có thể bị copy rồi sai lệch giữa các endpoint.
- Unit test cho mapping khó tách riêng nếu nó gắn chặt với routing/framework.

**Đánh giá đúng vấn đề:** Controller có khoảng vài phép gán field không phải code smell tự thân. Nhưng Controller **đồng thời làm nhiều việc có lý do thay đổi độc lập** là dấu hiệu nên tách.

## 12. Những tín hiệu cụ thể để trích Presenter khỏi Controller

Giả sử API tăng trưởng:

- JSON v2 đổi `lessons.total` thành `learning.lessonsCount`.
- Mobile BFF cần `levelText` tiếng Việt hoặc tiếng Anh.
- Thời điểm công bố phải hiển thị theo timezone người xem.
- Một trường bị rút khỏi response vì quyền truy cập.
- Các nhánh lỗi `NOT_FOUND / FORBIDDEN / CONFLICT / PENDING` có contract riêng.
- Kết quả được sử dụng ở cả REST và GraphQL.
- Kiểm thử endpoint trở nên nặng chỉ để xác minh một phép format.

Lúc đó có thể **trích nguyên logic map đang hoạt động** sang một module `CourseHttpPresenter` mà không chạm vào Use Case. Đó là cách refactor tăng dần, không cần mở rộng toàn bộ kiến trúc.

~~~mermaid
flowchart TD
    A["Controller có vài dòng mapping"] --> Q{"Có thêm lý do thay đổi?"}
    Q -- "Chưa" --> KEEP["Giữ direct mapping rõ ràng"]
    Q -- "Nhiều version / locale / format / test" --> EXTRACT["Trích pure Presenter"]
    EXTRACT --> P["CourseHttpPresenter"]
    P --> TEST["Unit tests presenter"]
    TEST --> REUSE["Controller mỏng, contract ổn định"]
~~~

**Điểm quan trọng:** Presenter mới **nhận GetPublishedCourseResult hoặc PublishedCourseOutput**, không nhận ORM entity, SQL row hoặc một đối tượng Domain đang có lazy proxy.

## 13. Lựa chọn B: Presenter HTTP riêng dưới dạng pure function/class

Ta tách logic từ mục 10 thành module nhận Result và trả HTTP response. Không cần sửa Application hoặc Domain.

~~~typescript
// adapters/http/CourseHttpPresenter.ts
import {
  GetPublishedCourseResult,
  PublishedCourseOutput
} from "../../application/GetPublishedCourse";

export type CourseResponseDtoV1 = Readonly<{
  id: string;
  title: string;
  level: "beginner" | "intermediate" | "advanced";
  lessons: Readonly<{ total: number }>;
  publishedAt: string;
}>;

export type CourseHttpResult = Readonly<{
  status: number;
  body: unknown;
}>;

function unreachable(value: never): never {
  throw new Error("UNSUPPORTED_PRESENTATION_VALUE: " + value);
}

function levelToPublic(
  level: PublishedCourseOutput["level"]
): CourseResponseDtoV1["level"] {
  switch (level) {
    case "BASIC": return "beginner";
    case "INTERMEDIATE": return "intermediate";
    case "ADVANCED": return "advanced";
    default: return unreachable(level);
  }
}

export function toCourseResponseV1(
  output: PublishedCourseOutput
): CourseResponseDtoV1 {
  return {
    id: output.courseId,
    title: output.title,
    level: levelToPublic(output.level),
    lessons: { total: output.lessonCount },
    publishedAt: new Date(output.publishedAtEpochMs).toISOString()
  };
}

export class CourseHttpPresenter {
  present(result: GetPublishedCourseResult): CourseHttpResult {
    switch (result.kind) {
      case "FOUND":
        return {
          status: 200,
          body: toCourseResponseV1(result.output)
        };
      case "NOT_FOUND":
        return {
          status: 404,
          body: { code: "COURSE_NOT_FOUND" }
        };
      case "INVALID_INPUT":
        return {
          status: 400,
          body: { code: "INVALID_COURSE_ID" }
        };
      default:
        return unreachable(result);
    }
  }
}
~~~

Controller giờ chỉ còn phần giao tiếp:

~~~typescript
// adapters/http/GetCourseControllerWithPresenter.ts
import {
  GetPublishedCourse
} from "../../application/GetPublishedCourse";
import {
  CourseHttpPresenter,
  CourseHttpResult
} from "./CourseHttpPresenter";

type Request = Readonly<{
  params: Readonly<{ courseId?: unknown }>;
}>;

export class GetCourseControllerWithPresenter {
  constructor(
    private readonly useCase: GetPublishedCourse,
    private readonly presenter: CourseHttpPresenter
  ) {}

  async handle(req: Request): Promise<CourseHttpResult> {
    if (typeof req.params.courseId !== "string") {
      return {
        status: 400,
        body: { code: "INVALID_COURSE_ID" }
      };
    }

    const result = await this.useCase.execute({
      courseId: req.params.courseId
    });

    return this.presenter.present(result);
  }
}
~~~

**Ở đây vẫn có một phép mapping input/error sơ bộ trong Controller.** Đó không phải lỗi: Controller chịu trách nhiệm parse request từ giao thức. Nếu nhóm muốn gom mọi HTTP error shape vào một formatter chung, có thể chia sẻ helper **ở HTTP adapter**, không buộc Use Case biết HTTP status.

### Class hay function?

Cả hai đều hợp lý:

~~~typescript
// Một pure function cũng có thể đóng vai Presenter.
export function presentCourseHttp(
  result: GetPublishedCourseResult
): CourseHttpResult {
  return new CourseHttpPresenter().present(result);
}
~~~

Nếu Presenter không có state và không cần dependency như locale/clock/formatter, dùng pure function có thể đơn giản hơn. Class hữu ích khi cần cấu hình hoặc triển khai một Output Boundary rõ ràng. **Không cần tạo interface chỉ để bọc một pure function có đúng một nơi sử dụng.**

## 14. Vì sao Presenter riêng giúp tách lý do thay đổi?

Khi API thêm v2:

~~~json
{
  "course": {
    "id": "course-42",
    "name": "Clean Architecture"
  },
  "difficulty": { "code": "BASIC" },
  "learning": { "lessonsCount": 8 },
  "publication": {
    "timestamp": "2026-01-01T00:00:00.000Z"
  }
}
~~~

Presenter v2 có thể nhận **cùng PublishedCourseOutput** và map thành cấu trúc khác:

~~~typescript
// adapters/http/CourseResponseV2Mapper.ts
import {
  PublishedCourseOutput
} from "../../application/GetPublishedCourse";

export type CourseResponseDtoV2 = Readonly<{
  course: Readonly<{ id: string; name: string }>;
  difficulty: Readonly<{
    code: "BASIC" | "INTERMEDIATE" | "ADVANCED";
  }>;
  learning: Readonly<{ lessonsCount: number }>;
  publication: Readonly<{ timestamp: string }>;
}>;

export function toCourseResponseV2(
  output: PublishedCourseOutput
): CourseResponseDtoV2 {
  return {
    course: {
      id: output.courseId,
      name: output.title
    },
    difficulty: { code: output.level },
    learning: { lessonsCount: output.lessonCount },
    publication: {
      timestamp: new Date(
        output.publishedAtEpochMs
      ).toISOString()
    }
  };
}
~~~

Use Case và Domain không cần thêm `apiVersion` chỉ để phục vụ hai tên field. Router hoặc API adapter chọn Presenter theo version.

**Lưu ý:** nếu v2 thay đổi **ý nghĩa nghiệp vụ**, ví dụ chỉ công khai khóa học sau khi kiểm duyệt bản mới, thay đổi có thể cần vào Domain/Use Case. Presenter không được tự chế chính sách “đã duyệt” từ vài field chỉ để giữ response tương thích.

## 15. Ví dụ thứ hai: View Model theo ngôn ngữ và timezone

Một màn hình web muốn hiển thị:

~~~text
Clean Architecture
Trình độ: Cơ bản
Số bài học: 8 bài học
Ngày công bố: [ngày đã định dạng theo múi giờ người xem]
~~~

Đây không còn là dữ liệu giao thức API trung lập nữa mà là **dữ liệu sẵn sàng cho UI**.

~~~typescript
// adapters/web/CoursePagePresenter.ts
import {
  PublishedCourseOutput
} from "../../application/GetPublishedCourse";

export type CoursePageViewModel = Readonly<{
  heading: string;
  levelLabel: string;
  lessonsLabel: string;
  publishedDateLabel: string;
}>;

export type PresentationOptions = Readonly<{
  locale: "vi-VN" | "en-US";
  timeZone: string;
}>;

function levelLabel(
  level: PublishedCourseOutput["level"],
  locale: PresentationOptions["locale"]
): string {
  const vi = locale === "vi-VN";

  switch (level) {
    case "BASIC": return vi ? "Cơ bản" : "Beginner";
    case "INTERMEDIATE": return vi ? "Trung cấp" : "Intermediate";
    case "ADVANCED": return vi ? "Nâng cao" : "Advanced";
    default: {
      const neverLevel: never = level;
      throw new Error("UNKNOWN_LEVEL: " + neverLevel);
    }
  }
}

export function toCoursePageViewModel(
  output: PublishedCourseOutput,
  options: PresentationOptions
): CoursePageViewModel {
  const vi = options.locale === "vi-VN";
  const date = new Date(output.publishedAtEpochMs);

  return {
    heading: output.title,
    levelLabel: levelLabel(output.level, options.locale),
    lessonsLabel: vi
      ? output.lessonCount + " bài học"
      : output.lessonCount + " lessons",
    publishedDateLabel: new Intl.DateTimeFormat(
      options.locale,
      {
        dateStyle: "medium",
        timeZone: options.timeZone
      }
    ).format(date)
  };
}
~~~

**Điều cần giữ:** `PublishedCourseOutput` vẫn chứa timestamp dạng giá trị; View Presenter xử lý locale/timezone. Không yêu cầu Domain Entity trả chuỗi “01/01/2026” hoặc “Jan 1, 2026”.

**Độ tin cậy của timezone:** caller phải cung cấp mã timezone đã được kiểm tra hoặc chọn fallback có chủ đích; timezone không hợp lệ có thể khiến formatter ném `RangeError`. Không tự dựa vào timezone của server khi hợp đồng hiển thị theo người dùng.

### Nếu web nhận JSON từ REST API thì sao?

Web app có thể chỉ thấy **Response DTO**, không gọi Use Case Output trực tiếp. Khi đó mapping `Response DTO → View Model` diễn ra **trong client/UI adapter**, vẫn ở phía ngoài. Không buộc một service backend phải lộ Output Model application cho browser chỉ để dùng chung code Presenter.

## 16. Một biến thể khác: Use Case gọi Output Boundary interface

Một cách diễn đạt kinh điển của Clean Architecture là đặt **Output Boundary interface** ở Application; Presenter ở adapter implement interface đó. Đây là **lựa chọn thiết kế khác** với cách `execute()` trả Result.

~~~typescript
// application/output/GetCourseOutputBoundary.ts
import {
  GetPublishedCourseResult
} from "../GetPublishedCourse";

export interface GetCourseOutputBoundary {
  present(result: GetPublishedCourseResult): void;
}
~~~

Một Presenter HTTP có thể triển khai interface:

~~~typescript
// adapters/http/BoundaryCoursePresenter.ts
import {
  GetCourseOutputBoundary
} from "../../application/output/GetCourseOutputBoundary";
import {
  GetPublishedCourseResult
} from "../../application/GetPublishedCourse";
import {
  CourseHttpPresenter,
  CourseHttpResult
} from "./CourseHttpPresenter";

export class BoundaryCoursePresenter
  implements GetCourseOutputBoundary {
  private response: CourseHttpResult | null = null;
  private readonly mapper = new CourseHttpPresenter();

  present(result: GetPublishedCourseResult): void {
    this.response = this.mapper.present(result);
  }

  getResponse(): CourseHttpResult {
    if (this.response === null) {
      throw new Error("PRESENTER_NOT_READY");
    }
    return this.response;
  }
}
~~~

Interactor biến thể nhận `GetCourseOutputBoundary` và gọi `present(result)` thay vì trả Result; **application chỉ biết interface phía trong**, không import lớp triển khai bên ngoài.

**Lựa chọn này có hữu ích khi nào?** Khi dự án đã dùng kiểu Output Boundary cho nhiều Use Case, hoặc Presenter cần tham gia vào flow điều khiển theo thiết kế cụ thể.

**Cẩn thận với state:** Presenter có field `response` không nên là singleton dùng chung giữa nhiều HTTP request đồng thời; mỗi request cần một instance hoặc cách cách ly state rõ ràng. Nếu chỉ có một kết quả đồng bộ và không cần trạng thái, **Use Case trả Result + pure mapping** thường đơn giản hơn.

Không cần cùng một Use Case vừa trả Result vừa gọi Presenter chỉ để “đủ các lớp” của một sơ đồ. Hai cách này là **các biến thể**, nên chọn một làm nguồn sự thật.

## 17. Quản lý các nhánh lỗi: Controller, Presenter và Error Boundary

Một endpoint không chỉ có happy path. Cần xác định **ai diễn giải từng loại thất bại**.

| Loại kết quả/lỗi | Vị trí quyết định | Cách biểu diễn ví dụ |
| --- | --- | --- |
| Input thiếu/sai kiểu | Input Adapter | HTTP 400, code `INVALID_COURSE_ID` |
| Course không tìm thấy | Use Case trả `NOT_FOUND` | Presenter/Controller map HTTP 404 |
| Course chưa công bố | Domain/Application quyết định không công khai | API có thể chủ động trả cùng 404 để tránh lộ |
| Conflict khi cập nhật | Use Case/Repository port kết luận | Adapter map 409 nếu API contract quy định |
| Quy trình còn xử lý | Application trả trạng thái nghiệp vụ | API có thể dùng 202/200 theo hợp đồng cụ thể |
| Database mất kết nối | Infrastructure error boundary | HTTP 5xx/503, log/correlation, không giả thành 404 |
| Output format lỗi | Presenter/Adapter error | Lỗi tích hợp hoặc lập trình; không nuốt âm thầm |
| Authentication | Auth middleware/adapter + policy trong | HTTP 401/403 hoặc 404 theo quyền và chống enumeration |

**Tách Presenter không thay đổi nguyên tắc:** Use Case trả mã có nghĩa theo nghiệp vụ; output adapter chọn HTTP status và cấu trúc body. Một Presenter không được tự cập nhật database hoặc gọi provider thanh toán để “hoàn tất” tác vụ.

### Không bắt mọi exception rồi trả “không tìm thấy”

~~~typescript
// PHẢN VÍ DỤ
try {
  return await getCourseHttp(request, useCase);
} catch {
  return { status: 404, body: { code: "COURSE_NOT_FOUND" } };
}
~~~

Nếu database lỗi, client sẽ nhận thông tin sai. Hãy xử lý lỗi hệ thống ở **error boundary** với logging, correlation ID và thông điệp an toàn, không tiết lộ stack trace hoặc connection string.

### Exhaustive mapping tránh bỏ sót trạng thái mới

Trong TypeScript, discriminated union và `never` giúp compiler cảnh báo khi thêm branch mới mà Presenter chưa xử lý. Khi Use Case bổ sung `REQUIRES_REVIEW`, Presenter phải quyết định contract công bố; không nên mặc định coi nó là `FOUND` hoặc `NOT_FOUND`.

## 18. Bảo mật: Presenter riêng không tự tạo quyền truy cập

Một ngộ nhận thường gặp: “Có Presenter rồi thì dữ liệu sẽ an toàn”. Thực tế Presenter có thể giúp **whitelist field**, nhưng **authorization thuộc Domain/Application policy** và nơi xác thực danh tính.

Ví dụ:

~~~typescript
// PHẢN VÍ DỤ: lộ tất cả field nội bộ của Entity.
return { status: 200, body: { ...course } };
~~~

Nguy cơ:

- Mới thêm `ownerEmail`, `isDraft`, `internalNote` vào Entity thì JSON response cũng vô tình có thêm.
- ORM object có lazy relation hoặc thông tin kỹ thuật bị serialize.
- Client có thể suy ra tài nguyên chưa công bố hoặc dữ liệu không được phép xem.
- Response contract thay đổi không chủ đích mỗi lần Domain thay.

Thay vào đó, dù direct hay Presenter riêng, hãy **chọn field một cách tường minh**:

~~~typescript
return {
  id: output.courseId,
  title: output.title,
  level: levelToPublic(output.level)
  // Các trường khác chỉ thêm khi contract cho phép.
};
~~~

Trong ví dụ khóa học công khai, Use Case chỉ trả `FOUND` nếu Course đã PUBLISHED. Presenter không nên tự truy vấn Entity để tính lại quyền công khai.

**Không dùng flag UI làm quyền thật.** Nếu View Model hiển thị `showEnrollButton: true`, Use Case ghi danh vẫn phải kiểm tra lại authorization, trạng thái và capacity tại thời điểm commit.

## 19. Hợp đồng API và versioning quyết định nơi thay đổi

API là một **hợp đồng với consumer**, không nhất thiết phản ánh mọi chi tiết của Output Model. Thay đổi sau đây có thể cần kế hoạch version:

- Đổi tên field `id` → `courseId`.
- Đổi `publishedAt` ISO string → Unix epoch integer.
- Chuyển `level` từ string thành object.
- Đổi ý nghĩa `lessonCount` từ “tổng bài học” sang “bài học công khai”.
- Thêm trường nhạy cảm hoặc thay hành vi khi null/absent.
- Thay enum hoặc mã lỗi.

Presenter riêng theo version giúp giữ v1 ổn định:

~~~text
GetPublishedCourseResult
   ├── CourseResponseV1Mapper → HTTP /v1/courses
   ├── CourseResponseV2Mapper → HTTP /v2/courses
   └── CoursePagePresenter     → Web View Model
~~~

Nếu vẫn chỉ có một API ổn định, việc tạo sẵn `V1PresenterFactory`, `V2PresenterRegistry` và một hierarchy abstract chỉ để dự phòng có thể tăng chi phí mà chưa mang lại lợi ích.

**Nguyên tắc tăng trưởng:** bắt đầu với ranh giới đúng, trích Presenter khi thấy lý do thay đổi thực tế; không đợi tới khi Controller đã chứa vài trăm dòng.

## 20. Hiệu năng: lớp Presenter không phải điểm nghẽn mặc định

Một vài phép ánh xạ object và format string trong một Presenter thường nhỏ so với truy vấn database hoặc lời gọi mạng. Nhưng vẫn có những vấn đề cần thiết kế:

1. **N+1 ở Presenter:** không cho Presenter truy cập ORM relation hoặc gọi Repository để tải dữ liệu còn thiếu.
2. **Collection lớn:** với response hàng nghìn item, tránh nạp toàn bộ Aggregate khi chỉ cần projection.
3. **Streaming:** khi xuất CSV/NDJSON/large export, có thể dùng output adapter xử lý dòng dữ liệu theo lô thay vì dựng một View Model khổng lồ.
4. **Formatter tốn chi phí:** với dữ liệu rất nhiều, có thể tái sử dụng `Intl.DateTimeFormat` được cấu hình một lần ở Presenter hoặc formatter service an toàn.
5. **Đồng thời:** pure Presenter có thể dùng lại giữa requests; Presenter giữ state mutable theo request cần cách ly.
6. **Caching:** cache Response DTO phải cân nhắc version, permission, locale/timezone và dữ liệu mới; không cache lẫn giữa actor.
7. **Payload size:** Presenter chỉ công bố trường cần thiết, không serialize toàn bộ object graph.

**Không có công thức “nhiều Presenter sẽ chậm”.** Tối ưu dựa trên đo lường, nhưng giữ ranh giới giúp dễ thay đổi cách truyền/hiển thị mà không sửa chính sách.

## 21. Kiểm thử direct mapping mà không dựng framework thật

Với Controller ở mục 10, ta có thể truyền một Use Case với fake CourseReader, không cần khởi động HTTP server hoặc SQL database.

~~~typescript
// tests/GetCourseController.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";
import {
  GetPublishedCourse
} from "../application/GetPublishedCourse";
import {
  getCourseHttp
} from "../adapters/http/GetCourseController";

function publishedCourse(): Course {
  return new Course(
    "course-42",
    "Clean Architecture",
    "BASIC",
    "PUBLISHED",
    ["lesson-1", "lesson-2"],
    1767225600000
  );
}

test("direct mapping trả field và format đã cam kết", async () => {
  const useCase = new GetPublishedCourse({
    findById: async () => publishedCourse()
  });

  const response = await getCourseHttp({
    params: { courseId: "course-42" }
  }, useCase);

  assert.deepEqual(response, {
    status: 200,
    body: {
      id: "course-42",
      title: "Clean Architecture",
      level: "beginner",
      lessons: { total: 2 },
      publishedAt: "2026-01-01T00:00:00.000Z"
    }
  });
});

test("course DRAFT không bị lộ cho public", async () => {
  const useCase = new GetPublishedCourse({
    findById: async () => new Course(
      "course-42",
      "Draft Course",
      "BASIC",
      "DRAFT",
      [],
      null
    )
  });

  const response = await getCourseHttp({
    params: { courseId: "course-42" }
  }, useCase);

  assert.deepEqual(response, {
    status: 404,
    body: { code: "COURSE_NOT_FOUND" }
  });
});
~~~

Đây là test cho một **đường đi đơn giản Use Case → direct mapper**. Nó xác minh shape, enum, timestamp và việc không trả dữ liệu DRAFT. Không cần tạo Presenter interface chỉ để viết test này.

**Giới hạn:** fake Repository không chứng minh adapter SQL/ORM thật trả Course hợp lệ; cần integration test cho persistence riêng.

## 22. Kiểm thử Presenter riêng mà không chạy Use Case

Một khi logic đã được trích sang `CourseHttpPresenter`, có thể kiểm thử chuyển đổi hoàn toàn độc lập:

~~~typescript
// tests/CourseHttpPresenter.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  CourseHttpPresenter
} from "../adapters/http/CourseHttpPresenter";

test("Presenter map Result FOUND đúng HTTP DTO", () => {
  const response = new CourseHttpPresenter().present({
    kind: "FOUND",
    output: {
      courseId: "course-42",
      title: "Clean Architecture",
      level: "INTERMEDIATE",
      lessonCount: 8,
      publishedAtEpochMs: 1767225600000
    }
  });

  assert.deepEqual(response, {
    status: 200,
    body: {
      id: "course-42",
      title: "Clean Architecture",
      level: "intermediate",
      lessons: { total: 8 },
      publishedAt: "2026-01-01T00:00:00.000Z"
    }
  });
});

test("Presenter map lỗi expected thành contract", () => {
  const presenter = new CourseHttpPresenter();

  assert.deepEqual(
    presenter.present({ kind: "NOT_FOUND" }),
    { status: 404, body: { code: "COURSE_NOT_FOUND" } }
  );

  assert.deepEqual(
    presenter.present({ kind: "INVALID_INPUT" }),
    { status: 400, body: { code: "INVALID_COURSE_ID" } }
  );
});
~~~

Ưu điểm của Presenter riêng là test **hợp đồng trình bày** mà không phụ thuộc fake Repository, route params hoặc framework.

### Kiểm thử View Model theo locale

~~~typescript
// tests/CoursePagePresenter.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  toCoursePageViewModel
} from "../adapters/web/CoursePagePresenter";

test("web View Model dùng nhãn vi-VN", () => {
  const view = toCoursePageViewModel({
    courseId: "course-42",
    title: "Clean Architecture",
    level: "BASIC",
    lessonCount: 8,
    publishedAtEpochMs: 1767225600000
  }, {
    locale: "vi-VN",
    timeZone: "Asia/Ho_Chi_Minh"
  });

  assert.equal(view.heading, "Clean Architecture");
  assert.equal(view.levelLabel, "Cơ bản");
  assert.equal(view.lessonsLabel, "8 bài học");
  assert.ok(view.publishedDateLabel.length > 0);
});
~~~

Chỉ nên assert chính xác toàn bộ chuỗi ngày nếu ứng dụng **thật sự yêu cầu định dạng cố định** và runtime ICU/timezone đã được kiểm soát. Cách trình bày locale có thể khác dấu cách hoặc ký tự Unicode giữa các môi trường.

## 23. Contract test và architecture test bổ sung cho unit test

Unit test Presenter giúp phát hiện sai mapping, nhưng không thay thế các kiểm tra khác:

| Loại test | Điều bảo vệ |
| --- | --- |
| **Use Case unit test** | Chính sách hiển thị công khai, quyền, lựa chọn Output |
| **Direct mapping / Presenter unit test** | Field whitelist, enum, format, lỗi expected |
| **HTTP integration test** | Parser, router, authentication, serializer và status |
| **Consumer contract test** | OpenAPI/JSON Schema v1/v2 và tương thích client |
| **Domain unit test** | Bất biến Course, không công khai DRAFT |
| **Persistence integration test** | ORM/SQL mapping, schema, dữ liệu sai, concurrency |
| **Architecture test** | Application/Domain không import adapter, ORM hoặc HTTP framework |
| **UI/component test** | View Model hiển thị đúng, i18n, accessibility |

Một architecture rule khái niệm:

~~~text
domain/
  ALLOW → domain/
  FORBID → application/, adapters/, orm/, http/, ui/

application/
  ALLOW → application/, domain/
  FORBID → adapters/, orm/, http/, ui/

adapters/http/
  ALLOW → application/, domain/, HTTP framework

adapters/web/
  ALLOW → application/, presentation-local types

main/
  ALLOW → application/, domain/, adapters/, frameworks/
~~~

Có thể dùng dependency-cruiser, ESLint import restrictions, ArchUnit hoặc công cụ tương đương phù hợp với ngôn ngữ.

**Tách Presenter không tự chứng minh Dependency Rule.** Nếu Use Case import `CourseHttpPresenter`, vẫn là phụ thuộc ngược. Nếu mapping trực tiếp nằm ở Controller mà Application hoàn toàn độc lập HTTP, ranh giới vẫn có thể đúng.

## 24. Các anti-pattern cần tránh ở cả hai lựa chọn

| Dấu hiệu | Rủi ro | Cách điều chỉnh |
| --- | --- | --- |
| Tạo một class Presenter cho mọi `{ id }` response | Boilerplate mà ít giá trị | Direct mapping nếu chỉ một hợp đồng |
| Dồn format phức tạp vào Controller quá lớn | Khó test, khó version, dễ copy/paste | Trích Presenter/formatter riêng |
| Use Case trả `Express.Response` | Phụ thuộc framework, khó tái sử dụng | Trả Result/Output trung lập |
| Trả nguyên Entity hoặc ORM model vì “API đơn giản” | Rò data, coupling, lazy proxy | DTO whitelist rõ, dù chỉ vài field |
| Presenter gọi Repository để “lấy thêm thông tin” | Phân tán policy, I/O trong trình bày | Use Case Output đủ dữ liệu được phép |
| Presenter tự quyết định actor có thể ghi danh | Nhân bản/bypass authorization | Domain/Application quyết định, command kiểm lại |
| HTTP Presenter chứa giá tiền đã làm tròn để tính học phí | Sai quy tắc tiền | Format từ giá trị domain/VO có contract |
| Dùng timestamp không xác định timezone | Client hiểu sai thời điểm | ISO/epoch và timezone rõ ở adapter |
| Mọi lỗi bị map thành 404 | Che lỗi DB và trạng thái không xác định | Tách expected result và infrastructure error |
| Dùng một Presenter mutable singleton | Kết quả request trộn lẫn | Pure function hoặc instance/request |
| Dùng chung Response DTO v1 và View Model có i18n | Khó giữ hợp đồng API ổn định | Phân biệt contract theo consumer |
| Tạo generic BasePresenter nhiều cấp thừa kế | Abstraction khó hiểu | Pure mapper có tên theo trách nhiệm |
| Copy mapping enum giữa 8 Controller | Sai lệch khi thêm enum mới | Trích translator/presenter có test |
| Chờ tới khi Controller 500 dòng mới tách | Refactor rủi ro, test khó | Tách khi xuất hiện lý do đổi độc lập |

**Quan trọng:** Anti-pattern không nằm ở việc “ít class” hay “nhiều class”; nó nằm ở **lý do thay đổi bị đặt sai tầng**.

## 25. Lộ trình refactor: từ direct mapping đến Presenter riêng

Không cần viết lại Use Case khi Controller lớn dần.

1. **Giữ một test contract cho response hiện tại.** Ghi nhận chính xác field, enum, HTTP status, null/absent và format timestamp.
2. **Xác định khối mapping thuần** đang nằm trong Controller, tách khỏi input validation và lệnh gọi Use Case.
3. **Trích hàm `toCourseResponseDto()`** cùng type Response DTO tại HTTP adapter.
4. **Chuyển nhánh kết quả sang hàm hoặc class `present()`** nếu status/error mapping cũng đã phức tạp.
5. **Cập nhật Controller chỉ gọi Use Case rồi Presenter.** Không đổi output của Application chỉ vì cấu trúc API.
6. **Viết Presenter unit tests** từ các cases sẵn có; giữ HTTP integration/consumer contract tests.
7. **Đưa formatters dùng chung vào module presentation** khi thực sự có nhiều kênh/endpoint dùng.
8. **Tách theo version** nếu có v1/v2 với contract khác; không làm Domain biết version.
9. **Kiểm tra kiến trúc và hiệu năng**: không query trong Presenter, không truyền ORM object, không shared mutable state.
10. **Dừng tại mức độ đủ**: không tự sinh factory/hierarchy nếu không có nhu cầu.

~~~mermaid
flowchart LR
    A["Controller<br/>call Use Case + map trực tiếp"] --> B["Tách pure mapper"]
    B --> C["Dedicated Presenter<br/>khi logic tăng"]
    C --> D["Presenters theo API version / View<br/>nếu có consumer khác"]
    A -. "Không có lý do mới thì giữ nguyên" .-> A
~~~

**Mục tiêu không phải luôn đi tới D.** Một dự án có thể dừng ở A mãi nếu trách nhiệm nhỏ và hợp đồng ổn định.

## 26. Checklist để chọn thiết kế trong code review

- [ ] Use Case trả Result/Output **không chứa HTTP status, CSS, JSON serializer hoặc ORM type**.
- [ ] Domain Entity bảo vệ invariant, không có phương thức `toHttpJson()` để phục vụ một endpoint.
- [ ] Direct mapping nằm trong HTTP adapter, không bị đưa vào Application.
- [ ] Response DTO whitelist field rõ, không serialize spread nguyên Entity.
- [ ] Chỉ có một kênh/phiên bản, logic nhỏ và không lặp? **Cân nhắc direct mapping.**
- [ ] Có nhiều nhánh error/format/consumer hoặc controller phình? **Cân nhắc Presenter riêng.**
- [ ] Nếu Presenter riêng, hợp đồng nhận là Use Case Output/Result, không phải ORM row.
- [ ] Presenter không tự phân quyền hoặc thực hiện tác dụng phụ nghiệp vụ.
- [ ] Locale/timezone/currency có ngữ nghĩa và nguồn dữ liệu rõ.
- [ ] Lỗi expected được ánh xạ rõ; lỗi hạ tầng không bị nuốt.
- [ ] Enum/Result union mới gây cảnh báo hoặc test failure nếu chưa map.
- [ ] API version có contract riêng khi cần, không kéo version vào Domain.
- [ ] Pure Presenter có thể test độc lập; Presenter giữ state phải cách ly theo request.
- [ ] Có contract/integration tests bảo vệ hành vi ngoài, không chỉ unit test.
- [ ] Quy tắc import chặn phụ thuộc từ trong ra ngoài.
- [ ] Không tạo class/hierarchy chỉ để đạt số lớp trong sơ đồ kiến trúc.

## 27. Bài tập vận dụng

**A.** Health check chỉ trả `{ healthy: true }` và không có nhiều phiên bản. Có nhất thiết phải tạo `HealthCheckPresenter`, `HealthCheckPresenterInterface` và `HealthCheckViewModel`?

**Đáp án:** Không. Direct mapping hoặc dùng chung một kiểu dữ liệu thuần có chủ đích có thể đủ. Điều quan trọng là không khiến Application phụ thuộc HTTP framework.

**B.** Controller của endpoint chi tiết khóa học gồm 10 phép ánh xạ field đơn giản. Đã là vi phạm Clean Architecture chưa?

**Đáp án:** Không. Nếu chúng thuộc HTTP adapter, không chứa chính sách miền, có whitelist và dễ test, vẫn hợp lệ. Tách khi có lý do thay đổi độc lập thực sự.

**C.** API bắt đầu hỗ trợ v1 và v2 với hai cấu trúc response khác nhau, nhưng Use Case không đổi. Nên thiết kế ra sao?

**Đáp án:** Dùng mapper/Presenter riêng cho từng API contract ở vòng ngoài, gọi chung một Use Case Output. Không cần thêm `apiVersion` vào Entity.

**D.** Web UI muốn “Cơ bản” còn API trả mã `"beginner"`. Có nên để Use Case trả cả hai chuỗi?

**Đáp án:** Không nếu đây là các lựa chọn trình bày. Use Case trả `"BASIC"` có ý nghĩa với ứng dụng; Web Presenter map nhãn, HTTP adapter map enum public.

**E.** Presenter mới có một method `present()` nhưng gọi Repository để lấy học phí, rồi tính chiết khấu. Trách nhiệm có đúng không?

**Đáp án:** Không. Đây là dữ liệu/chính sách nghiệp vụ cần được Use Case phối hợp và Domain quyết định. Presenter nên nhận output đã hợp lệ, sau đó định dạng thành chuỗi.

**F.** Use Case trả `NOT_FOUND`, HTTP Presenter trả 404. Nhưng khi DB timeout, middleware cũng trả 404. Vấn đề nằm ở đâu?

**Đáp án:** Middleware/error boundary đã nhầm lỗi kỹ thuật với kết quả dự kiến. Timeout không phải không tìm thấy; cần phân loại lỗi và phản hồi/log an toàn theo hợp đồng.

**G.** Controller trực tiếp trả `{ ...courseEntity }`. API ít field và vẫn chạy. Có nên giữ?

**Đáp án:** Không. Spread Entity có thể lộ field nội bộ và coupling với thay đổi Domain/ORM. Dùng output từ Use Case và projection field tường minh, dù không tạo Presenter class.

**H.** Một Presenter singleton giữ `lastResponse` và được dùng cho 50 request đồng thời. Có thể gặp lỗi gì?

**Đáp án:** Trạng thái response có thể bị ghi đè hoặc trộn giữa request. Dùng pure function, immutable data hoặc instance theo request.

**I.** Một Presenter cần định dạng 10.000 timestamp cho export. Cần chuyển format vào Domain để nhanh hơn không?

**Đáp án:** Không. Có thể tối ưu formatter hoặc streaming ở output adapter và đo hiệu năng. Domain không nên biết locale hoặc định dạng xuất file.

**J.** Có ba endpoint gần như giống nhau, mỗi Controller copy cùng logic chuyển enum và lỗi. Nên làm gì?

**Đáp án:** Trích hàm/Presenter chung ở phía được phép biết các output models và HTTP contract, rồi viết test. Không chuyển sang Application nếu nó chứa mã HTTP.

**K.** Trong dự án dùng Output Boundary interface, Presenter giữ state nhưng một instance được tạo riêng cho mỗi request. Có nhất thiết chuyển sang pure return không?

**Đáp án:** Không. Output Boundary + Presenter per-request có thể tuân Dependency Rule. Chọn theo consistency với kiến trúc dự án và tránh dùng hai cơ chế kết quả đồng thời.

**L.** API response chỉ thêm một trường `canEnroll`. Đây là format UI hay kết luận nghiệp vụ?

**Gợi ý:** Phải xác định nghĩa. Nếu đó là quyền/điều kiện ghi danh của học viên cụ thể, Domain/Application cần quyết định sau khi xét đủ điều kiện. Presenter chỉ đổi tên/biểu diễn. Nếu chỉ có nghĩa “hiển thị nút khám phá” thì là logic presentation, nhưng không được dùng nó để cấp quyền thật.

## 28. Tổng kết

Có hai lựa chọn hợp lệ trong Clean Architecture:

- **Ánh xạ trực tiếp trong adapter** phù hợp khi response ngắn, hợp đồng đơn giản, ít nhánh kết quả và chỉ có một kênh. Controller vẫn phải chuyển rõ Use Case Output sang Response DTO, không trả thẳng Entity/ORM object.
- **Presenter riêng** hữu ích khi mapping, enum, lỗi, locale, version API, visibility hoặc UI state tạo nhiều lý do thay đổi và cần test độc lập.
- **Presenter riêng không nhất thiết là class.** Pure function hoặc mapper module thường đủ; Output Boundary interface là một biến thể khi kiến trúc dự án cần.
- **Dependency Rule giữ nguyên ở cả hai cách:** Domain/Application không import HTTP framework, Presenter hay DTO của vòng ngoài.
- **Không chuyển chính sách miền sang Presenter.** Nó không nên tự quyết định phân quyền, trạng thái được phép hay tính tiền nghiệp vụ; chỉ diễn giải kết quả đã được Application công bố.
- **Kiểm thử theo ranh giới:** Use Case tests bảo vệ chính sách; direct mapping/Presenter tests bảo vệ shape; contract tests giữ ổn định API; architecture tests chặn import ngược.
- **Tăng độ phức tạp có chủ đích:** có thể bắt đầu trực tiếp, trích mapper/presenter khi xuất hiện lý do thay đổi thực tế, không tạo kiến trúc thừa ngay từ đầu.

Câu hỏi quyết định trước mỗi endpoint là: **“Phần trình bày ở đây chỉ là vài phép đổi field có thể hiểu ngay, hay đã có trách nhiệm và lý do thay đổi đủ độc lập để cần Presenter riêng?”** Trả lời theo ranh giới, khả năng kiểm thử và chi phí thay đổi sẽ giúp giữ API đơn giản mà không đánh đổi Clean Architecture.
