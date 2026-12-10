# Repository như abstraction truy cập đối tượng miền và gateway như cổng tương tác

Một mục tiêu quan trọng của **Clean Architecture** là để Entity và Use Case diễn đạt nghiệp vụ mà không cần biết dữ liệu đang được lưu ở PostgreSQL, MongoDB, file, bộ nhớ hay một hệ thống ở xa. Tương tự, Use Case cần kiểm tra nội dung, thanh toán hoặc gửi thông báo mà không nhất thiết biết tên SDK và cách gọi HTTP của nhà cung cấp.

Hai loại abstraction thường được dùng để thực hiện mục tiêu này là **Repository** và **Gateway**.

- **Repository** cung cấp một cách truy cập, khôi phục và lưu các **đối tượng hoặc aggregate miền** như thể ứng dụng đang làm việc với một tập hợp các đối tượng nghiệp vụ.
- **Gateway** cung cấp một cổng giao tiếp với **một năng lực hoặc hệ thống bên ngoài**, chẳng hạn kiểm duyệt nội dung, thanh toán, gửi thông báo hoặc lấy tỷ giá, và trả về những kết quả mà phía sử dụng hiểu được.

Trong một số tài liệu, “gateway” là tên tổng quát cho mọi interface hướng ra ngoài, nên repository cũng có thể được xem là **một loại gateway chuyên biệt về lưu trữ đối tượng miền**. Bài này dùng cách phân biệt mang tính thực hành: **Repository thiên về persistence của mô hình miền; Gateway thiên về tương tác với năng lực ngoài**. Không coi đây là hai loại bất biến và không đánh giá kiến trúc chỉ qua hậu tố tên lớp.

Bài thuộc chương **Repository và Gateway** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Theo mục tiêu của module, người học áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; thiết kế Entity, Use Case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

**Sau bài này, người học có thể:** nhận biết khác biệt giữa Repository và Gateway; thiết kế port theo nhu cầu Use Case; phân bổ quyền sở hữu interface và implementation; xây dựng adapter ánh xạ dữ liệu; và đánh giá nhất quán, lỗi, side effect, testability cùng các anti-pattern thường gặp.

## 1. Vấn đề: Use Case bị kéo theo chi tiết hạ tầng

Giả sử người quản trị muốn **công bố khóa học**. Trước khi công bố, hệ thống phải xác minh Course đủ bài học và được một dịch vụ kiểm duyệt chấp thuận; sau đó lưu trạng thái mới.

Một phiên bản thiếu ranh giới có thể trông như sau:

~~~typescript
// PHẢN VÍ DỤ: Use Case gắn vào ORM và HTTP provider.
class PublishCourse {
  constructor(
    private readonly prisma: PrismaClient,
    private readonly moderationHttp: ThirdPartyModerationClient
  ) {}

  async execute(courseId: string) {
    const row = await this.prisma.course.findUnique({
      where: { id: courseId },
      include: { lessons: true }
    });

    if (!row || row.lessons.length === 0) {
      return { failed: true };
    }

    const review = await this.moderationHttp.post("/review", {
      external_course_key: row.id,
      body_text: row.title
    });

    if (review.data.status === "approved") {
      await this.prisma.course.update({
        where: { id: courseId },
        data: { publication_state: "live" }
      });
    }
  }
}
~~~

Vấn đề không chỉ ở độ dài:

1. Use Case biết các kiểu ORM, quan hệ `include`, tên cột `publication_state`.
2. Use Case biết endpoint `/review` và trạng thái `approved` của nhà cung cấp.
3. Quy tắc “khóa học phải có bài học” đang được kiểm tra trên row, thay vì được bảo vệ bởi một đối tượng miền có hành vi.
4. Lỗi provider hoặc database có thể bị trộn vào kết quả nghiệp vụ “không được công bố”.
5. Chuyển ORM hoặc provider sẽ đòi sửa lớp điều phối nghiệp vụ.
6. Khó viết unit test Use Case nếu phải dựng mock cho API ORM và SDK chi tiết.
7. Hai request đồng thời có thể cùng kiểm tra rồi cập nhật mà không bảo vệ xung đột phiên bản.

**Vấn đề cốt lõi:** Use Case đang làm việc trực tiếp với *cách hệ thống khác vận hành*, thay vì giao tiếp bằng các *năng lực và đối tượng miền mà bản thân nó cần*.

## 2. Repository là gì?

**Repository** là abstraction cho việc **truy cập đối tượng miền theo danh tính hoặc tiêu chí có ý nghĩa với miền**, rồi lưu những thay đổi của đối tượng đó. Nó tạo cảm giác Use Case đang tương tác với các đối tượng trong một tập hợp nghiệp vụ, chứ không với câu SQL, collection document hay ORM model.

Ví dụ:

~~~typescript
export interface CourseRepository {
  findById(courseId: string): Promise<LoadedCourse | null>;

  save(
    course: Course,
    expectedVersion: number
  ): Promise<"SAVED" | "VERSION_CONFLICT">;
}
~~~

Interface mô tả **điều Use Case cần**:

- Lấy Course theo định danh.
- Lưu phiên bản mới, với điều kiện trạng thái chưa bị thay đổi đồng thời.

Nó **không** tiết lộ:

- Bảng `courses`, tên cột hoặc phép `JOIN`.
- `Prisma.CourseGetPayload`, `EntityManager`, MongoDB collection.
- Chuỗi kết nối, driver, isolation level hoặc cơ chế cache.
- HTTP request, JSON response hoặc một SDK.

### Repository thường gắn với Aggregate Root

Trong mô hình DDD, Repository thường được thiết kế cho **Aggregate Root**, chẳng hạn `Course` quản lý bài học và trạng thái công bố. Nó giúp nạp và lưu một đơn vị nhất quán.

Không nhất thiết tạo Repository riêng cho **mọi bảng** hay mọi lớp dữ liệu. Ví dụ nếu `Lesson` là Entity con trong aggregate `Course` và chỉ được sửa thông qua Course, việc tạo `LessonRepository` công khai để caller sửa Lesson độc lập có thể phá vỡ bất biến của Course.

**Repository không phải bản sao có tên đẹp hơn của ORM.** Nó phục vụ một abstraction miền, có ranh giới thay đổi và hợp đồng nhất quán rõ.

## 3. Gateway là gì?

**Gateway** là abstraction cho **tương tác với một năng lực hoặc hệ thống bên ngoài** theo ngôn ngữ mà Use Case cần. Nó có thể đọc thông tin, yêu cầu hành động, hoặc trả kết quả từ một hệ thống khác.

Ví dụ:

~~~typescript
export type ContentReviewDecision =
  | "APPROVED"
  | "REJECTED"
  | "MANUAL_REVIEW";

export interface ContentReviewGateway {
  checkForPublication(
    material: CourseReviewMaterial
  ): Promise<ContentReviewDecision>;
}
~~~

Use Case chỉ quan tâm **“nội dung có được duyệt để công bố không?”**. Nó không cần biết:

- URL `https://provider.example/review`.
- Tên field `external_course_key`.
- Mã trạng thái `"allow"`, `"block"`, `"human_queue"` của provider.
- Token, circuit breaker, retry, rate limit hoặc HTTP client.
- Cách provider triển khai thuật toán kiểm duyệt.

Gateway có thể đại diện cho thanh toán, gửi email, nhận diện người dùng, tìm kiếm bên ngoài, tính cước vận chuyển, clock, message broker hoặc các dịch vụ khác. Không phải Gateway nào cũng có side effect: Gateway kiểm tra nội dung trong ví dụ được thiết kế như một **cổng truy vấn/đánh giá**, dù một provider thật có thể ghi log hoặc tính phí cho lời gọi.

### Repository và Gateway có thể trùng vùng khái niệm

Một `CustomerRepository` có thể được hiện thực bằng API của một hệ thống CRM bên ngoài; khi đó repository vẫn trả về đối tượng miền dù implementation là HTTP. Ngược lại, một `FraudScoreGateway` có thể được hiện thực bằng một bảng nội bộ. **Phân loại theo hợp đồng và nhu cầu phía sử dụng, không chỉ theo giao thức hoặc vị trí máy chủ.**

## 4. So sánh Repository và Gateway

| Khía cạnh | Repository | Gateway |
| --- | --- | --- |
| **Câu hỏi chính** | “Lấy/lưu đối tượng miền này thế nào?” | “Yêu cầu năng lực ngoài này thế nào?” |
| **Ngữ nghĩa port** | Tập hợp Aggregate/Entity, identity, persistence | Năng lực/công việc, request/response có nghĩa với Use Case |
| **Ví dụ** | `CourseRepository.findById(id)` | `ContentReviewGateway.checkForPublication(data)` |
| **Kết quả thường gặp** | Aggregate, version, trạng thái lưu/xung đột | Quyết định kiểm duyệt, kết quả thanh toán, thông báo đã nhận |
| **Implementation thường gặp** | SQL/ORM/NoSQL/file/in-memory adapter | REST/SOAP/gRPC/SDK/queue/legacy adapter |
| **Dạng lỗi** | Không tìm thấy, conflict, lỗi lưu trữ | Từ chối nghiệp vụ, timeout, unknown status, lỗi tích hợp |
| **Ranh giới nhất quán** | Aggregate và transaction khi ghi | Một lời gọi hoặc workflow giữa hệ thống |
| **Dễ sai nhất** | Trả ORM model hoặc CRUD quá rộng | Rò DTO/exception provider vào Use Case |
| **Kiểm thử** | Contract với storage implementation; test concurrent updates | Contract/translator test với provider; retry/idempotency nếu có |

Điểm chung quan trọng hơn tên gọi: **cả hai đều có thể là Output Port do phía trong định nghĩa, với implementation thuộc adapter phía ngoài**.

## 5. Dependency Rule và quyền sở hữu port

Trong Clean Architecture, **mã nguồn phải phụ thuộc hướng vào chính sách phía trong**. Application được phép dùng Domain; adapter được phép import Application/Domain để triển khai contract. Domain và Use Case không được import ORM hoặc provider SDK.

~~~mermaid
flowchart TB
    HTTP["HTTP / CLI Controller<br/>Input Adapter"] --> UC["PublishCourse<br/>Use Case"]
    UC --> ENTITY["Course<br/>Domain Entity"]
    UC --> REPO["CourseRepository<br/>Output Port"]
    UC --> GATE["ContentReviewGateway<br/>Output Port"]
    DB["SQL CourseRepository Adapter"] --> REPO
    DB --> ENTITY
    PROVIDER["Moderation Provider Adapter"] --> GATE
    MAIN["Composition Root"] --> UC
    MAIN --> DB
    MAIN --> PROVIDER
~~~

*Mũi tên biểu diễn phụ thuộc mã nguồn.* Tại runtime, lời gọi `repository.findById()` được dispatch đến SQL adapter; điều này **không** tạo ra import từ Use Case đến SQL adapter.

### Ai định nghĩa interface?

Một lựa chọn thực hành thường hợp lý:

- **Repository interface** thuộc Domain hoặc Application, tùy mô hình và người sử dụng. Nếu đó là abstraction nền tảng cho truy cập aggregate, một số dự án đặt trong Domain. Nếu chỉ một Use Case cần một thao tác cụ thể, Application có thể sở hữu interface hẹp.
- **Gateway interface** thường thuộc Application khi nó diễn tả năng lực Use Case cần, ví dụ `ContentReviewGateway`. Một domain policy thuần có thể nhận dữ liệu miền do Gateway cung cấp mà không biết provider.
- **Implementation** thuộc adapter/infrastructure và import interface phía trong.
- **Composition root** biết cả Use Case lẫn các implementation cụ thể để nối chúng.

Không nên áp dụng quy tắc máy móc “repository bắt buộc nằm ở Domain, gateway bắt buộc nằm ở Application”. Tiêu chí là **ai sử dụng hợp đồng, nó bảo vệ chính sách nào, và hướng import có đúng không**.

## 6. Thiết kế port theo nhu cầu bên sử dụng, không theo API nhà cung cấp

Một port tốt là **consumer-owned contract**: phía sử dụng quyết định ngôn ngữ và thao tác cần thiết.

Không nên thiết kế Gateway bằng cách sao chép SDK:

~~~typescript
// PHẢN VÍ DỤ: đưa nguyên API provider vào Application.
interface BadModerationGateway {
  post(path: string, body: unknown): Promise<ProviderHttpResponse>;
  get(path: string): Promise<ProviderHttpResponse>;
  configureApiKey(key: string): void;
}
~~~

Use Case vẫn phải biết route, payload, token và format response. Một lớp như vậy chỉ che giấu tên HTTP client, không đảo ngược phụ thuộc ngữ nghĩa.

Tốt hơn:

~~~typescript
export interface ContentReviewGateway {
  checkForPublication(
    material: CourseReviewMaterial
  ): Promise<ContentReviewDecision>;
}
~~~

Tương tự, một Repository không cần bê toàn bộ ORM ra interface:

~~~typescript
// PHẢN VÍ DỤ: port quá rộng và lộ kiểu công nghệ.
interface GenericRepository<T> {
  findMany(options: Prisma.FindManyArgs): Promise<T[]>;
  executeRaw(query: string): Promise<unknown[]>;
  include(relation: string): GenericRepository<T>;
  save(t: T): Promise<void>;
}
~~~

Nếu Use Case chỉ cần Course theo ID và lưu với version, một interface hẹp dễ hiểu và ít lý do thay đổi hơn.

## 7. Entity trong ví dụ: Course tự bảo vệ khả năng công bố

Giả sử nghiệp vụ có các quy tắc:

1. Chỉ Course còn ở trạng thái `DRAFT` mới chuyển sang `PUBLISHED`.
2. Course phải có ít nhất một bài học hợp lệ.
3. Một kết quả kiểm duyệt `APPROVED` là điều kiện bắt buộc để hoàn tất công bố.
4. Caller không được tự ghi lại trường status để bỏ qua quy tắc.

Ví dụ TypeScript:

~~~typescript
// domain/Course.ts
export type CourseStatus = "DRAFT" | "PUBLISHED" | "ARCHIVED";
export type ContentReviewDecision =
  | "APPROVED"
  | "REJECTED"
  | "MANUAL_REVIEW";

export type PublicationReadiness =
  | "READY"
  | "NOT_DRAFT"
  | "NO_LESSONS";

export type CourseSnapshot = Readonly<{
  id: string;
  title: string;
  status: CourseStatus;
  lessonIds: readonly string[];
}>;

export type CourseReviewMaterial = Readonly<{
  courseId: string;
  title: string;
  lessonIds: readonly string[];
}>;

export class Course {
  #status: CourseStatus;
  readonly #lessonIds: readonly string[];

  constructor(
    readonly id: string,
    readonly title: string,
    status: CourseStatus,
    lessonIds: readonly string[]
  ) {
    if (!id.trim() || !title.trim()) {
      throw new Error("INVALID_COURSE_ID_OR_TITLE");
    }
    if (!["DRAFT", "PUBLISHED", "ARCHIVED"].includes(status)) {
      throw new Error("INVALID_COURSE_STATUS");
    }
    if (lessonIds.some(id => !id.trim()) ||
        new Set(lessonIds).size !== lessonIds.length) {
      throw new Error("INVALID_LESSON_IDS");
    }
    if (status === "PUBLISHED" && lessonIds.length === 0) {
      throw new Error("PUBLISHED_COURSE_WITHOUT_LESSONS");
    }

    this.#status = status;
    this.#lessonIds = Object.freeze([...lessonIds]);
  }

  publicationReadiness(): PublicationReadiness {
    if (this.#status !== "DRAFT") return "NOT_DRAFT";
    if (this.#lessonIds.length === 0) return "NO_LESSONS";
    return "READY";
  }

  materialForReview(): CourseReviewMaterial {
    return Object.freeze({
      courseId: this.id,
      title: this.title,
      lessonIds: Object.freeze([...this.#lessonIds])
    });
  }

  publish(review: ContentReviewDecision): void {
    if (this.publicationReadiness() !== "READY") {
      throw new Error("COURSE_NOT_READY_FOR_PUBLICATION");
    }
    if (review !== "APPROVED") {
      throw new Error("COURSE_REVIEW_NOT_APPROVED");
    }
    this.#status = "PUBLISHED";
  }

  snapshot(): CourseSnapshot {
    return Object.freeze({
      id: this.id,
      title: this.title,
      status: this.#status,
      lessonIds: Object.freeze([...this.#lessonIds])
    });
  }
}
~~~

**Đặt trách nhiệm đúng chỗ:**

- Course sở hữu status và collection bài học, nên kiểm tra trạng thái DRAFT và danh sách không rỗng.
- Course chỉ chấp nhận chuyển sang PUBLISHED khi được cung cấp quyết định đã chấp thuận.
- Entity không tự gọi HTTP provider, không giữ API key và không biết ORM.
- `CourseReviewMaterial` là dữ liệu miền cần cho chính sách kiểm duyệt, không phải request JSON của provider.
- Tại bước application, Use Case phải lấy kết quả từ Gateway đáng tin cậy; Entity không thể tự xác minh một giá trị `"APPROVED"` đến từ provider nào chỉ qua type.

**Giới hạn mô hình minh họa:** kiểm duyệt bên ngoài có thể dựa trên nội dung đầy đủ của bài học, không chỉ danh sách ID. Trong hệ thống thực, port sẽ nhận snapshot hoặc tài liệu cần kiểm tra theo hợp đồng provider đã được chuyển đổi, đồng thời cần cân nhắc quyền riêng tư dữ liệu.

## 8. Repository port: tải aggregate kèm version và lưu có điều kiện

Repository được phía trong định nghĩa:

~~~typescript
// application/ports/CourseRepository.ts
import { Course } from "../../domain/Course";

export type LoadedCourse = Readonly<{
  course: Course;
  version: number;
}>;

export type SaveCourseOutcome =
  | "SAVED"
  | "VERSION_CONFLICT";

export interface CourseRepository {
  findById(courseId: string): Promise<LoadedCourse | null>;

  save(
    course: Course,
    expectedVersion: number
  ): Promise<SaveCourseOutcome>;
}
~~~

Tại sao cần `version`? Vì hai người quản trị có thể cùng tải Course khi status còn DRAFT. Nếu một request đã cập nhật, request khác không nên ghi đè snapshot cũ một cách im lặng.

`VERSION_CONFLICT` là kết quả có nghĩa với Use Case. Nó không bắt Use Case biết database dùng khóa hàng, conditional update hay optimistic locking.

**Chú ý về contract:** `findById()` trả `null` khi không tìm thấy, không trả một Course rỗng tự tạo. `save()` phải bảo vệ expectedVersion tại thời điểm ghi. Khi bản ghi bị xóa giữa lúc đọc và ghi, adapter cũng phải quy định trả conflict hay một kết quả riêng; không được giả thành `SAVED`.

## 9. Gateway port: kiểm duyệt nội dung bằng ngôn ngữ application

~~~typescript
// application/ports/ContentReviewGateway.ts
import {
  ContentReviewDecision,
  CourseReviewMaterial
} from "../../domain/Course";

export interface ContentReviewGateway {
  checkForPublication(
    material: CourseReviewMaterial
  ): Promise<ContentReviewDecision>;
}
~~~

Vì port dùng các kiểu phía trong nên Gateway implementation phải **dịch** request/response provider thành ngôn ngữ của ứng dụng.

- `APPROVED`: provider đã chấp thuận theo contract đã xác minh.
- `REJECTED`: nội dung bị từ chối theo chính sách kiểm duyệt.
- `MANUAL_REVIEW`: cần đánh giá thủ công; không được suy ra đã chấp thuận.

**Lỗi kết nối hoặc trạng thái response không hiểu được không nên bị tự động đổi thành `REJECTED`**. Đây là lỗi hệ thống hoặc kết quả không xác định, khác một kết luận kiểm duyệt tiêu cực. Use Case có thể chọn trả trạng thái “chưa xử lý được” hoặc để error boundary điều phối retry.

## 10. Use Case sử dụng cả Repository và Gateway

Use Case công bố Course cần một Repository để truy cập aggregate và một Gateway để xin đánh giá nội dung. Trình tự hợp lý là:

1. Kiểm tra input.
2. Nạp Course qua Repository.
3. Kiểm tra readiness của Entity trước khi gọi dịch vụ ngoài.
4. Gọi Gateway chỉ khi Course đủ điều kiện sơ bộ.
5. Nếu provider không chấp thuận, dừng trước thao tác ghi.
6. Nếu chấp thuận, yêu cầu Entity chuyển trạng thái.
7. Lưu qua Repository với version đã đọc; xử lý conflict.
8. Trả kết quả ứng dụng, không trả SDK response.

~~~typescript
// application/PublishCourse.ts
import { CourseRepository } from "./ports/CourseRepository";
import { ContentReviewGateway } from "./ports/ContentReviewGateway";

export type PublishCourseInput = Readonly<{
  courseId: string;
}>;

export type PublishCourseResult =
  | Readonly<{ kind: "PUBLISHED" }>
  | Readonly<{
      kind: "REJECTED";
      reason:
        | "INVALID_INPUT"
        | "COURSE_NOT_FOUND"
        | "COURSE_NOT_DRAFT"
        | "COURSE_HAS_NO_LESSONS"
        | "CONTENT_REJECTED"
        | "MANUAL_REVIEW"
        | "VERSION_CONFLICT";
    }>;

export class PublishCourse {
  constructor(
    private readonly courses: CourseRepository,
    private readonly review: ContentReviewGateway
  ) {}

  async execute(input: PublishCourseInput): Promise<PublishCourseResult> {
    if (!input.courseId.trim()) {
      return { kind: "REJECTED", reason: "INVALID_INPUT" };
    }

    const loaded = await this.courses.findById(input.courseId);
    if (!loaded) {
      return { kind: "REJECTED", reason: "COURSE_NOT_FOUND" };
    }

    const course = loaded.course;
    const readiness = course.publicationReadiness();

    if (readiness === "NOT_DRAFT") {
      return { kind: "REJECTED", reason: "COURSE_NOT_DRAFT" };
    }
    if (readiness === "NO_LESSONS") {
      return { kind: "REJECTED", reason: "COURSE_HAS_NO_LESSONS" };
    }

    const decision = await this.review.checkForPublication(
      course.materialForReview()
    );

    if (decision === "REJECTED") {
      return { kind: "REJECTED", reason: "CONTENT_REJECTED" };
    }
    if (decision === "MANUAL_REVIEW") {
      return { kind: "REJECTED", reason: "MANUAL_REVIEW" };
    }

    course.publish(decision);

    const saved = await this.courses.save(course, loaded.version);
    if (saved === "VERSION_CONFLICT") {
      return { kind: "REJECTED", reason: "VERSION_CONFLICT" };
    }

    return { kind: "PUBLISHED" };
  }
}
~~~

**Quan sát:** Use Case biết `CourseRepository`, `ContentReviewGateway` và các kiểu Domain, nhưng không biết SQL, HTTP, SDK hay cụ thể provider kiểm duyệt nào.

Ví dụ cố ý không trình bày một giải pháp authorization hoàn chỉnh. Một endpoint công bố khóa học thực tế phải xác thực actor và kiểm tra quyền công bố theo chính sách ứng dụng trước khi thao tác; không được dựa vào việc client tự khai quyền. Một điểm quan trọng khác: nếu provider kiểm duyệt thay đổi quyết định sau thời điểm kiểm tra, ứng dụng phải xác định chính sách công bố/lưu trữ phiên bản đánh giá phù hợp.

### Mỗi bước có thể thất bại theo loại khác nhau

| Bước | Kết quả dự kiến | Khi thất bại |
| --- | --- | --- |
| `findById` | Course + version hoặc null | Null → `COURSE_NOT_FOUND`; lỗi kết nối là lỗi kỹ thuật |
| `publicationReadiness` | READY/NOT_DRAFT/NO_LESSONS | Từ chối sớm, không gọi Gateway hoặc save |
| `checkForPublication` | APPROVED/REJECTED/MANUAL_REVIEW | REJECTED/REVIEW là kết quả nghiệp vụ; timeout là lỗi tích hợp |
| `course.publish` | Thay đổi trạng thái trong bộ nhớ | Domain invariant phải được giữ |
| `save(expectedVersion)` | SAVED/VERSION_CONFLICT | Conflict có nghĩa với ứng dụng; lỗi commit không xác định cần xử lý khác |

Sau `course.publish()`, trạng thái **trong bộ nhớ** đã đổi trước khi `save()`. Nếu save thất bại, object chưa được commit bền vững; Use Case không trả PUBLISHED. Với các thao tác phụ thuộc nhiều nơi hoặc gửi sự kiện, cần cơ chế transaction/outbox/idempotency thích hợp; không suy ra database luôn rollback toàn bộ tác dụng ngoài.

## 11. Persistence adapter ánh xạ từ SQL Row sang Entity

Repository implementation biết cả schema cơ sở dữ liệu và Domain Entity, nên **mapper nằm ở persistence adapter**.

Giả sử Course được lưu trong một bảng với các cột:

| SQL column | Domain | Quy ước ví dụ |
| --- | --- | --- |
| `course_id` | `Course.id` | Chuỗi ID |
| `title` | `Course.title` | Tiêu đề |
| `publication_state` | `CourseStatus` | `draft/published/archived` |
| `lesson_ids` | Danh sách ID bài học | Mảng JSON hợp lệ |
| `version` | Concurrency metadata | Số nguyên không âm |

~~~typescript
// adapters/persistence/CourseRowMapper.ts
import {
  Course, CourseStatus, CourseSnapshot
} from "../../domain/Course";

export type CourseRow = Readonly<{
  course_id: string;
  title: string;
  publication_state: string;
  lesson_ids: unknown;
  version: number;
}>;

export class InvalidCourseRow extends Error {
  constructor() {
    super("INVALID_PERSISTED_COURSE");
  }
}

function toDomainStatus(raw: string): CourseStatus {
  switch (raw) {
    case "draft": return "DRAFT";
    case "published": return "PUBLISHED";
    case "archived": return "ARCHIVED";
    default: throw new InvalidCourseRow();
  }
}

export function rowToCourse(row: CourseRow): Course {
  if (typeof row.course_id !== "string" ||
      typeof row.title !== "string" ||
      typeof row.publication_state !== "string" ||
      !Number.isSafeInteger(row.version) ||
      row.version < 0 ||
      !Array.isArray(row.lesson_ids) ||
      !row.lesson_ids.every(id => typeof id === "string")) {
    throw new InvalidCourseRow();
  }

  return new Course(
    row.course_id,
    row.title,
    toDomainStatus(row.publication_state),
    row.lesson_ids
  );
}

function neverStatus(_status: never): never {
  throw new InvalidCourseRow();
}

export function statusToRow(
  status: CourseSnapshot["status"]
): "draft" | "published" | "archived" {
  switch (status) {
    case "DRAFT": return "draft";
    case "PUBLISHED": return "published";
    case "ARCHIVED": return "archived";
    default: return neverStatus(status);
  }
}
~~~

**Tại sao không đưa `CourseRow` vào Domain?** Vì tên cột và định dạng JSONB là cơ chế lưu trữ. Database thay đổi schema không có nghĩa định nghĩa nghiệp vụ của Course phải thay.

Ở code thật, `row.lesson_ids` nên được decode từ dữ liệu runtime chưa tin cậy; nếu driver trả JSON string thay vì array, adapter phải parse theo contract của driver. Constructor Course tiếp tục kiểm tra ID rỗng, trùng và invariant bất kể row đã qua mapper.

## 12. SQL Repository implementation và optimistic concurrency

~~~typescript
// adapters/persistence/SqlCourseRepository.ts
import {
  CourseRepository,
  LoadedCourse,
  SaveCourseOutcome
} from "../../application/ports/CourseRepository";
import { Course } from "../../domain/Course";
import {
  CourseRow, rowToCourse, statusToRow
} from "./CourseRowMapper";

interface DatabaseClient {
  oneOrNone<T>(
    statement: string,
    values: readonly unknown[]
  ): Promise<T | null>;

  execute(
    statement: string,
    values: readonly unknown[]
  ): Promise<{ rowCount: number }>;
}

export class SqlCourseRepository implements CourseRepository {
  constructor(private readonly db: DatabaseClient) {}

  async findById(courseId: string): Promise<LoadedCourse | null> {
    const row = await this.db.oneOrNone<CourseRow>(
      "SELECT course_id, title, publication_state, " +
      "lesson_ids, version FROM courses WHERE course_id = $1",
      [courseId]
    );

    if (!row) return null;
    return {
      course: rowToCourse(row),
      version: row.version
    };
  }

  async save(
    course: Course,
    expectedVersion: number
  ): Promise<SaveCourseOutcome> {
    const value = course.snapshot();

    const result = await this.db.execute(
      "UPDATE courses " +
      "SET title = $2, publication_state = $3, lesson_ids = $4::jsonb, " +
      "version = version + 1 " +
      "WHERE course_id = $1 AND version = $5",
      [
        value.id,
        value.title,
        statusToRow(value.status),
        JSON.stringify(value.lessonIds),
        expectedVersion
      ]
    );

    return result.rowCount === 1
      ? "SAVED"
      : "VERSION_CONFLICT";
  }
}
~~~

Trong ví dụ, `save()` là conditional update; nếu bản ghi không tồn tại hoặc version đã khác, không cập nhật hàng nào. Port quy ước gộp những trường hợp này thành `VERSION_CONFLICT` sau khi đã từng load Course; một hệ thống cần phân biệt “bị xóa” và “có xung đột” nên thêm outcome riêng hoặc một bước kiểm tra có bảo đảm phù hợp.

Các chi tiết kỹ thuật quan trọng:

- Query sử dụng **tham số** thay vì ghép ID vào chuỗi SQL.
- `rowToCourse()` chuyển schema sang Entity; không trả ORM model hoặc DB row cho Use Case.
- `statusToRow()` liệt kê mọi trạng thái, có exhaustive check bằng `never`; enum mới không bị ngầm đổi thành archived.
- `version = version + 1 WHERE version = expectedVersion` ngăn ghi đè snapshot cũ trong trường hợp tranh chấp thông thường.
- Mã SQL minh họa giả định `lesson_ids` là JSONB array và `DatabaseClient` có kết quả `rowCount`. Cú pháp thực tế tùy database/driver.

**Không phải mọi repository chỉ cần một UPDATE.** Nếu một aggregate lưu qua nhiều bảng, cần transaction để bảo vệ tính nhất quán của toàn bộ aggregate. Những thao tác khác như xuất bản và ghi outbox event có thể cần Unit of Work/transaction port để commit cùng nhau.

### Version conflict không tự giải quyết mọi cuộc đua

Khi hai request cùng tải version 8, request đầu save thành version 9, request sau nhận `VERSION_CONFLICT`. Đó là tín hiệu để tải lại/đối chiếu; **không tự động retry mọi Use Case** vì provider bên ngoài có thể đã được gọi và quy tắc miền phải được đánh giá lại.

## 13. Gateway adapter phiên dịch provider DTO sang kết quả miền

Giả sử một nhà cung cấp kiểm duyệt có response riêng:

~~~json
{
  "review_id": "rev-704",
  "decision": "allow"
}
~~~

Trong ví dụ, provider có ba mã:

| Provider decision | Port decision | Nghĩa giả định đã được xác nhận |
| --- | --- | --- |
| `allow` | `APPROVED` | Cho phép công bố |
| `block` | `REJECTED` | Nội dung không đạt |
| `human_queue` | `MANUAL_REVIEW` | Chờ kiểm tra thủ công |

**Không được suy diễn rằng một provider thật sử dụng đúng các mã này.** Adapter phải dựa trên hợp đồng thực tế và theo dõi khi bên ngoài thay đổi phiên bản.

~~~typescript
// adapters/moderation/ReviewProviderTranslator.ts
import {
  ContentReviewDecision,
  CourseReviewMaterial
} from "../../domain/Course";

export type ReviewProviderRequest = Readonly<{
  external_course_key: string;
  text_to_review: string;
  lesson_identifiers: readonly string[];
}>;

export function toProviderRequest(
  material: CourseReviewMaterial
): ReviewProviderRequest {
  return {
    external_course_key: material.courseId,
    text_to_review: material.title,
    lesson_identifiers: material.lessonIds
  };
}

export class ProviderContractError extends Error {
  constructor() {
    super("UNSUPPORTED_MODERATION_PROVIDER_RESPONSE");
  }
}

export function fromProviderResponse(
  value: unknown
): ContentReviewDecision {
  if (value === null || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new ProviderContractError();
  }

  const dto = value as Record<string, unknown>;
  if (typeof dto.review_id !== "string" ||
      !dto.review_id.trim()) {
    throw new ProviderContractError();
  }

  switch (dto.decision) {
    case "allow": return "APPROVED";
    case "block": return "REJECTED";
    case "human_queue": return "MANUAL_REVIEW";
    default: throw new ProviderContractError();
  }
}
~~~

Translator bảo đảm **kết quả có nghĩa với application**, không đưa `ProviderHttpResponse` hoặc các trạng thái mơ hồ vào Use Case.

### Adapter gọi HTTP/SDK cụ thể

~~~typescript
// adapters/moderation/HttpContentReviewGateway.ts
import {
  ContentReviewGateway
} from "../../application/ports/ContentReviewGateway";
import {
  ContentReviewDecision,
  CourseReviewMaterial
} from "../../domain/Course";
import {
  ReviewProviderRequest,
  toProviderRequest,
  fromProviderResponse
} from "./ReviewProviderTranslator";

interface ReviewProviderClient {
  review(
    input: ReviewProviderRequest
  ): Promise<unknown>;
}

export class HttpContentReviewGateway implements ContentReviewGateway {
  constructor(private readonly client: ReviewProviderClient) {}

  async checkForPublication(
    material: CourseReviewMaterial
  ): Promise<ContentReviewDecision> {
    const externalRequest = toProviderRequest(material);
    const response = await this.client.review(externalRequest);
    return fromProviderResponse(response);
  }
}
~~~

Tương tự Repository, **Gateway implementation ở ngoài biết cả contract phía trong và giao thức/provider phía ngoài**. Use Case không import `ReviewProviderClient`.

Lỗi mạng có thể được adapter bao thành `ReviewGatewayUnavailable` hoặc giữ một lỗi kỹ thuật phù hợp; không nên tự đổi lỗi đó thành `REJECTED`. Nếu provider có thể lưu kết quả đánh giá theo version nội dung, port nên thể hiện yêu cầu về **snapshot/version** để không dùng quyết định của bản tài liệu cũ cho Course đã thay đổi.

## 14. Composition Root lắp ghép các adapter

Sau khi đã định nghĩa port và implementation, tầng ngoài cùng chịu trách nhiệm tạo đối tượng và nối chúng:

~~~typescript
// main/compositionRoot.ts — mã minh họa
import { PublishCourse } from "../application/PublishCourse";
import { SqlCourseRepository } from "../adapters/persistence/SqlCourseRepository";
import { HttpContentReviewGateway } from "../adapters/moderation/HttpContentReviewGateway";

// Các factory là chi tiết khởi động, không thuộc mã domain.
const sqlClient = createDatabaseClient(configuration.database);
const providerClient = createReviewProviderClient(configuration.moderation);

const courses = new SqlCourseRepository(sqlClient);
const review = new HttpContentReviewGateway(providerClient);

const publishCourse = new PublishCourse(courses, review);
registerPublishRoute(httpRouter, publishCourse);
~~~

Các hàm `createDatabaseClient`, `createReviewProviderClient`, `registerPublishRoute` và `configuration` là placeholder của bootstrap thực, không phải định nghĩa TypeScript chạy độc lập.

**Composition Root được phép biết chi tiết** để cấu hình Dependency Injection. Sự tồn tại của một constructor dependency không buộc application phải phụ thuộc vào công nghệ cụ thể.

Có thể thay `SqlCourseRepository` bằng một implementation file/in-memory hoặc `HttpContentReviewGateway` bằng sandbox gateway cho test mà không sửa mã Use Case.

## 15. Repository không đồng nghĩa tất cả truy vấn đều phải nạp Aggregate

Một lỗi thường gặp là thiết kế Repository với hàng chục phương thức để phục vụ mọi màn hình báo cáo:

~~~typescript
interface OvergrownCourseRepository {
  findById(id: string): Promise<Course | null>;
  listHomePageCards(): Promise<Course[]>;
  listTopTenCoursesWithTeachers(): Promise<Course[]>;
  exportMonthlyRevenue(): Promise<Course[]>;
  getDashboards(): Promise<Course[]>;
  // ...nhiều truy vấn không cần aggregate đầy đủ
}
~~~

Một trang danh sách khóa học thường chỉ cần ID, tên, mô tả ngắn, giá và số người học. Nạp một aggregate có toàn bộ bài học, quan hệ, invariant và phiên bản chỉ để render thẻ có thể gây chi phí không cần thiết.

Khi phù hợp, định nghĩa một **query/read port** riêng:

~~~typescript
// application/queries/CourseCatalogReader.ts
export type CourseCard = Readonly<{
  courseId: string;
  title: string;
  enrolledCount: number;
}>;

export interface CourseCatalogReader {
  listPublished(
    offset: number,
    limit: number
  ): Promise<ReadonlyArray<CourseCard>>;
}
~~~

Sự khác biệt:

- `CourseRepository` phục vụ **tải/lưu aggregate** để thực hiện chính sách và bảo vệ bất biến.
- `CourseCatalogReader` phục vụ **projection tối ưu cho mục đích đọc**.

Đây là một dạng tách truy vấn và thao tác cập nhật; **không bắt buộc phải dùng CQRS đầy đủ**, event sourcing hoặc hai database. Adapter đọc có thể chạy SQL projection từ cùng một database.

### Lựa chọn theo mục tiêu, không theo tên bảng

Một API thống kê doanh thu có thể cần `RevenueReportReader` trả số liệu tổng hợp; ép nó thành `CourseRepository.getRevenue()` làm loãng ranh giới nghiệp vụ. Ngược lại, một Use Case sửa Course cần aggregate thật, không nên cập nhật trực tiếp DTO của bảng báo cáo rồi bỏ qua bất biến.

## 16. Transaction và ranh giới Aggregate

Repository abstraction không có nghĩa database tự động làm mọi thao tác nguyên tử. Cần xác định **đơn vị nhất quán**.

Ví dụ lưu một Course gồm các bài học trải trên nhiều bảng:

~~~text
BEGIN TRANSACTION
  UPDATE courses SET status = ...
  UPDATE course_lessons SET ...
  INSERT INTO domain_event_outbox ...
COMMIT
~~~

Nếu đây là một thao tác nghiệp vụ duy nhất, nó có thể cần commit đồng thời. Một Repository implementation có thể đảm bảo transaction cho việc lưu aggregate của chính nó; nếu nhiều repository hay thêm outbox tham gia, có thể cần **Unit of Work / Transaction Boundary** do phía trong diễn đạt và adapter hiện thực.

Không nên chuyển kiểu `Prisma.TransactionClient`, `SQLConnection` hoặc `DbContext` vào Use Case chỉ để nó gọi `begin/commit`. Hãy định nghĩa **năng lực nguyên tử mà Use Case cần**, ví dụ:

~~~typescript
export interface CoursePublicationCommitter {
  // Một thao tác nghiệp vụ nguyên tử:
  // lưu Course nếu version phù hợp và ghi event ra outbox.
  commitPublishedCourse(
    course: Course,
    expectedVersion: number,
    event: CoursePublished
  ): Promise<"SAVED" | "VERSION_CONFLICT">;
}
~~~

Đây là một **port chuyên biệt cho transaction/workflow**, không thay thế mọi Repository. Use Case có thể dùng nó khi cần đồng bộ Course và event, thay vì tạo một transaction SQL xuyên sang API kiểm duyệt.

**Cẩn trọng:** không có transaction chung giữa database và provider HTTP trong ví dụ. Duyệt nội dung bên ngoài rồi lưu Course có thể gặp lỗi lưu sau khi provider đã ghi một bản review. Nếu provider có side effect đáng kể, cần idempotency và chiến lược đối soát; đừng giả định rollback DB hủy được lời gọi provider.

## 17. Gateway có side effect: timeout, idempotency và outbox

Gateway có thể chỉ đọc hoặc yêu cầu tác dụng phụ. Hai loại này cần hợp đồng khác nhau.

**Gateway đọc/đánh giá:** `ContentReviewGateway.checkForPublication()` trả kết quả đánh giá. Vẫn có thể timeout hoặc trả trạng thái không nhận diện.

**Gateway có tác dụng phụ:** `PaymentGateway.capture()`, `EmailGateway.sendConfirmation()`, `SearchIndexGateway.upsert()`, `MessagePublisher.publish()` có thể tạo thay đổi bên ngoài.

Nếu Use Case làm:

~~~typescript
await paymentGateway.capture(paymentId, amount);
await orderRepository.save(order);
~~~

và `save()` thất bại, khoản thanh toán **có thể đã bị thu**. Nếu đảo thứ tự thì lại có trường hợp Order đã ghi nhưng charge thất bại.

Những thao tác này cần thiết kế rõ:

- **Idempotency key** ổn định theo cùng một ý định khi retry.
- Kết quả `SUCCEEDED/DECLINED/PENDING/UNKNOWN` theo ngữ nghĩa thật; không gộp mọi exception thành DECLINED.
- **Outbox** khi cần phát thông báo/sự kiện sau một commit bền vững.
- **Saga/compensation** khi nhiều hệ thống có trạng thái không thể rollback đồng thời.
- Giới hạn retry, backoff, timeout và đối soát bằng request ID.
- Không hứa “exactly once” chỉ vì có queue; consumer/provider cần cơ chế deduplicate thích hợp.

Ví dụ cổng thanh toán theo nhu cầu nghiệp vụ:

~~~typescript
export type CaptureResult =
  | Readonly<{ kind: "CAPTURED"; providerReference: string }>
  | Readonly<{ kind: "DECLINED"; reason: "INSUFFICIENT_FUNDS" | "OTHER" }>
  | Readonly<{ kind: "PENDING"; providerReference: string }>;

export interface PaymentCaptureGateway {
  capture(input: Readonly<{
    paymentId: string;
    idempotencyKey: string;
    amountMinor: number;
    currency: "VND" | "USD";
  }>): Promise<CaptureResult>;
}
~~~

Port chỉ mô tả **kết quả mà Use Case phải phân biệt**, không mô phỏng toàn bộ SDK. Timeout sau lời gọi có thể mang kết quả chưa biết, cần tra cứu provider theo idempotency key thay vì tự tạo capture mới.

## 18. Cách đặt tên và thiết kế method

Dùng tên thể hiện **đối tượng miền** hoặc **năng lực được yêu cầu**.

| Tên tốt theo nhu cầu | Tên có dấu hiệu phụ thuộc công nghệ | Lý do |
| --- | --- | --- |
| `CourseRepository.findById(id)` | `CourseDao.selectByPrimaryKey(id)` trong application | Repository nói về aggregate |
| `CourseRepository.save(course, version)` | `updateCourseTable(row)` trong Use Case | Chi tiết row thuộc adapter |
| `ContentReviewGateway.checkForPublication(material)` | `postReviewJson(url, body)` | Ngôn ngữ miền, không phải HTTP |
| `PaymentCaptureGateway.capture(command)` | `stripe.charges.create(params)` | Không gắn nhà cung cấp |
| `CourseCatalogReader.listPublished(page)` | `db.executeRawSql(query)` | Query port theo mục đích đọc |
| `NotificationGateway.sendEnrollmentConfirmed(event)` | `smtp.sendMail(rawMessage)` | Use Case không biết giao thức SMTP |

Không phải tên `DAO` luôn sai hay `Repository` luôn đúng. Một DAO ở infrastructure có thể phù hợp nếu đó là API nội bộ của adapter. Sai lầm xảy ra khi **mã chính sách bị buộc biết những từ ngữ hoặc kiểu riêng của cơ chế lưu trữ**.

### Interface Segregation cho port

Nếu một Use Case chỉ cần `findById`, không nên buộc nó nhận một interface 40 phương thức với dependency không liên quan. Các port hẹp giúp:

- Test bằng fake dễ hơn.
- Thay implementation theo từng năng lực.
- Hạn chế thay đổi dây chuyền.
- Dễ phát hiện Use Case đang cần quá nhiều chức năng ngoài phạm vi mục tiêu.

Tuy nhiên, tách thành hàng trăm interface một-method không tự động tốt hơn. Nên giữ **độ kết dính theo khả năng nghiệp vụ** và cấu trúc dễ điều hướng.

## 19. Cache, performance và N+1 không được làm rò implementation

Repository che giấu công nghệ lưu trữ, nhưng không xóa các vấn đề hiệu năng:

- Một Use Case tải từng Lesson trong vòng lặp có thể tạo N+1 queries.
- Tải toàn bộ aggregate lớn chỉ để xem tên khóa học làm tốn thời gian/bộ nhớ.
- Dùng cache dữ liệu thay đổi nhanh mà không có chính sách invalidation có thể trả trạng thái cũ.
- Transaction dài qua nhiều tác vụ bên ngoài có thể khóa tài nguyên không cần thiết.
- Retry Gateway không giới hạn có thể tăng tải và gây side effect lặp.

Hướng xử lý phù hợp:

1. Thiết kế các phương thức truy vấn theo **mục đích dùng** (ví dụ batch load hoặc projection) nhưng không đưa SQL vào signature.
2. Dùng query/read port riêng cho báo cáo hoặc danh sách lớn.
3. Nêu rõ nhất quán mong muốn: mạnh cho lệnh ghi bất biến, eventual cho read model nếu chấp nhận được.
4. Đặt cache, pagination, timeout và batching trong adapter hoặc contract phía trong nếu ảnh hưởng ngữ nghĩa kết quả.
5. Đo lường với integration/performance test thay vì tự tạo generic Repository có quá nhiều tùy chọn ORM.

**Dependency Inversion không đồng nghĩa che mọi chi tiết hiệu năng.** Use Case có thể cần nêu “cần đọc batch 100 khóa học” hoặc “cần snapshot mới nhất”; port biểu đạt nhu cầu đó mà không tiết lộ công cụ thực hiện.

## 20. Kiểm thử Use Case với fake Repository và fake Gateway

Tách Repository và Gateway giúp test **luồng quyết định** mà không cần PostgreSQL hay HTTP provider.

### 20.1. Fixture dùng lại trong các test

~~~typescript
// tests/PublishCourse.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";
import { PublishCourse } from "../application/PublishCourse";
import {
  CourseRepository
} from "../application/ports/CourseRepository";
import {
  ContentReviewGateway
} from "../application/ports/ContentReviewGateway";

function fixture(
  course: Course | null,
  reviewDecision: "APPROVED" | "REJECTED" | "MANUAL_REVIEW"
) {
  const calls: string[] = [];
  const repository: CourseRepository = {
    findById: async () => {
      calls.push("find");
      return course === null ? null : { course, version: 7 };
    },
    save: async () => {
      calls.push("save");
      return "SAVED";
    }
  };

  const review: ContentReviewGateway = {
    checkForPublication: async () => {
      calls.push("review");
      return reviewDecision;
    }
  };

  return {
    useCase: new PublishCourse(repository, review),
    calls
  };
}
~~~

### 20.2. Không gọi Gateway hoặc ghi khi Course chưa sẵn sàng

~~~typescript
test("khóa học không có bài học dừng trước I/O kiểm duyệt", async () => {
  const course = new Course("c1", "Kiến trúc", "DRAFT", []);
  const { useCase, calls } = fixture(course, "APPROVED");

  const result = await useCase.execute({ courseId: "c1" });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "COURSE_HAS_NO_LESSONS"
  });
  assert.deepEqual(calls, ["find"]);
});
~~~

Test chứng minh Use Case kiểm tra Domain readiness trước khi gọi provider, tránh lời gọi không cần thiết hoặc tính phí kiểm duyệt.

### 20.3. Gateway từ chối: tuyệt đối không save

~~~typescript
test("review bị từ chối thì không ghi Course", async () => {
  const course = new Course(
    "c1", "Kiến trúc", "DRAFT", ["lesson-1"]
  );
  const { useCase, calls } = fixture(course, "REJECTED");

  const result = await useCase.execute({ courseId: "c1" });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "CONTENT_REJECTED"
  });
  assert.deepEqual(calls, ["find", "review"]);
  assert.equal(course.snapshot().status, "DRAFT");
});
~~~

### 20.4. Thành công: đọc, kiểm duyệt, lưu đúng thứ tự

~~~typescript
test("review APPROVED mới lưu Course đã PUBLISHED", async () => {
  const course = new Course(
    "c1", "Kiến trúc", "DRAFT", ["lesson-1"]
  );
  const { useCase, calls } = fixture(course, "APPROVED");

  const result = await useCase.execute({ courseId: "c1" });

  assert.deepEqual(result, { kind: "PUBLISHED" });
  assert.deepEqual(calls, ["find", "review", "save"]);
  assert.equal(course.snapshot().status, "PUBLISHED");
});
~~~

Ở đây fake Repository không mô phỏng commit thật. Test khẳng định orchestration, **không** chứng minh SQL transaction hoặc xung đột phiên bản được xử lý đúng trong production.

### 20.5. Version conflict: không báo thành công

~~~typescript
test("version conflict được trả rõ dù đã qua review", async () => {
  const course = new Course(
    "c1", "Kiến trúc", "DRAFT", ["lesson-1"]
  );

  const repository: CourseRepository = {
    findById: async () => ({ course, version: 7 }),
    save: async () => "VERSION_CONFLICT"
  };

  const review: ContentReviewGateway = {
    checkForPublication: async () => "APPROVED"
  };

  const result = await new PublishCourse(
    repository, review
  ).execute({ courseId: "c1" });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "VERSION_CONFLICT"
  });
});
~~~

Một lưu ý quan trọng: object `course` ở fake vẫn mang state PUBLISHED sau khi `publish()`, nhưng **đó không chứng minh dữ liệu bền vững đã được ghi**. Khi conflict, không nên dùng object đó như snapshot đã commit; cần tải lại aggregate từ Repository trước khi tiếp tục.

## 21. Integration và contract test cho implementation

Unit test Use Case với fake chỉ kiểm tra hành vi ứng dụng. Cần những kiểm thử khác cho mỗi adapter.

### Repository integration test

Kiểm tra với database test hoặc transaction fixture:

- Row hợp lệ được ánh xạ thành Course đúng, kể cả trạng thái và danh sách bài học.
- Row không hợp lệ bị từ chối; không tự tạo Course với trạng thái sai.
- `save(course, expectedVersion)` chỉ cập nhật nếu version khớp.
- Hai request dùng cùng version: tối đa một request ghi thành công.
- Khi aggregate trải nhiều bảng, toàn bộ thay đổi được commit/rollback nhất quán.
- Unique constraint và foreign key quan trọng được áp dụng khi ghi.
- Mapping enum/JSON/schema mới không làm sai dữ liệu cũ.

Một mẫu contract test theo hành vi:

~~~typescript
async function assertRepositoryVersionContract(
  repository: CourseRepository,
  seededId: string
) {
  const first = await repository.findById(seededId);
  const second = await repository.findById(seededId);

  assert.ok(first);
  assert.ok(second);

  first.course.publish("APPROVED");
  assert.equal(
    await repository.save(first.course, first.version),
    "SAVED"
  );

  second.course.publish("APPROVED");
  assert.equal(
    await repository.save(second.course, second.version),
    "VERSION_CONFLICT"
  );
}
~~~

*Giả định của test:* Course đã được seed ở DRAFT với ít nhất một bài học và test có môi trường lưu trữ cô lập. Không chạy function này tự phát trong production.

### Gateway contract/integration test

Kiểm tra:

- Adapter map đầy đủ ba quyết định đã được provider định nghĩa.
- Unknown status hoặc JSON sai **không** biến thành APPROVED.
- Timeout/network error có kết quả được xử lý theo hợp đồng; không gộp với REJECTED.
- Nội dung gửi provider đúng đơn vị/định dạng và tuân thủ quyền riêng tư dữ liệu.
- Idempotency/retry nếu provider có side effect, với request key ổn định.
- Hợp đồng mới của provider được kiểm tra bằng fixture/sandbox khi thích hợp.

~~~typescript
// tests/ReviewProviderTranslator.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  fromProviderResponse,
  ProviderContractError
} from "../adapters/moderation/ReviewProviderTranslator";

test("mã allow được dịch thành APPROVED", () => {
  assert.equal(
    fromProviderResponse({
      review_id: "rev-1",
      decision: "allow"
    }),
    "APPROVED"
  );
});

test("mã chưa biết không được hiểu là APPROVED", () => {
  assert.throws(
    () => fromProviderResponse({
      review_id: "rev-2",
      decision: "maybe"
    }),
    ProviderContractError
  );
});
~~~

### Architecture test

Ngăn import sai chiều:

~~~text
domain/
  allowed: domain/
  forbidden: application/, adapters/, orm/, http/, sdk/

application/
  allowed: application/, domain/
  forbidden: adapters/, orm/, http/, sdk/

adapters/
  allowed: application/, domain/, adapter-local dependencies

main/
  allowed: application/, domain/, adapters/, frameworks/
~~~

Có thể dùng linter hoặc công cụ kiểm tra dependency theo stack dự án. Việc file mang tên Repository không tự chứng minh hướng import là đúng.

## 22. Những hiểu lầm và anti-pattern thường gặp

| Mùi thiết kế | Vì sao nguy hiểm | Hướng sửa |
| --- | --- | --- |
| Entity trực tiếp gọi SQL hoặc SDK | Domain gắn hạ tầng, vi phạm Dependency Rule | Gọi qua Use Case và port phù hợp |
| Use Case nhận `PrismaClient` | Quy trình bị ràng buộc ORM | Nhận Repository abstraction hẹp |
| Repository trả nguyên ORM row | Rò database schema, proxy/lazy loading | Mapper tại persistence adapter, trả Entity/contract phía trong |
| Generic Repository có mọi filter/include/raw SQL | Port phản ánh ORM chứ không phản ánh nghiệp vụ | Tách aggregate repo và query port theo nhu cầu |
| Repository cho phép sửa child Entity ngoài Aggregate Root | Phá invariant ranh giới aggregate | Lưu/thay đổi qua root hoặc tái thiết kế aggregate |
| Gateway chỉ là wrapper HTTP `post(url, body)` | Use Case vẫn biết provider contract | Định nghĩa method theo năng lực miền |
| Gateway trả thẳng SDK response | Lộ enum/exception phụ thuộc provider | Translator/anti-corruption adapter |
| Provider timeout bị map thành từ chối nghiệp vụ | Báo sai trạng thái, retry sai | Phân biệt unknown outcome và rejection |
| Trả `null` khi DB lỗi | Không phân biệt không tìm thấy và không truy cập được | Typed error/kết quả lỗi rõ |
| Save không bảo vệ concurrent update | Lost update, ghi đè trạng thái | Expected version/transaction phù hợp |
| Gửi email trước khi commit Course | Có thông báo thành công dù DB thất bại | Outbox hoặc workflow sau commit |
| Port đặt trong infrastructure và application import nó | Phụ thuộc sai chiều | Interface thuộc phía sử dụng, adapter implement |
| Cứ có bảng là tạo Repository | Phân mảnh aggregate, coupling schema | Repository theo aggregate/thao tác cần thiết |
| Mọi read đều phải trả aggregate đầy đủ | N+1 và tải graph lớn | Query/read port trả projection |
| Fake repository quá đơn giản rồi cho rằng transaction đúng | Test bỏ qua race/constraint | Integration và concurrency tests |

## 23. Checklist thiết kế Repository/Gateway

Trước khi hoàn thành một Use Case phụ thuộc dữ liệu ngoài, hãy kiểm:

- [ ] Có thể giải thích **Repository làm việc với đối tượng miền nào**, thường theo Aggregate Root.
- [ ] Có thể giải thích **Gateway cung cấp năng lực nào** mà Use Case cần.
- [ ] Interface được định nghĩa ở phía trong và theo nhu cầu consumer, không mirror SDK/ORM.
- [ ] Use Case không import SQL row, HTTP response, provider DTO hoặc framework concrete type.
- [ ] Adapter chuyển dữ liệu ngoài thành kiểu và kết quả có nghĩa cho Use Case.
- [ ] `findById` phân biệt không tìm thấy với lỗi storage; `save` có kết quả/contract rõ.
- [ ] Domain Entity vẫn bảo vệ invariant và không cấp quyền sửa public state tùy ý.
- [ ] Transaction/aggregate/version được xác định theo yêu cầu nhất quán.
- [ ] Lỗi kỹ thuật, rejection và unknown outcome không bị trộn làm một.
- [ ] Với Gateway có side effect, đã xét idempotency, retry, outbox/compensation.
- [ ] Có query port/projection nếu màn hình không cần cả aggregate.
- [ ] Mapper không cho provider enum mới đi vào miền dưới dạng hợp lệ giả.
- [ ] Có fake test cho Use Case và integration/contract test cho adapter quan trọng.
- [ ] Composition root lắp implementation; mã lõi không tạo ORM/SDK trực tiếp.
- [ ] Có architecture test hoặc lint rule chặn import sai chiều.

## 24. Tình huống vận dụng

**A.** Use Case cần tải Course theo ID, gọi `course.publish()` rồi lưu. Interface phù hợp hơn là `CourseRepository` hay `HttpGateway.post(url, body)`?

*Đáp án:* `CourseRepository` vì Use Case cần truy cập và lưu aggregate, không cần biết URL hoặc storage.

**B.** Hệ thống phải gọi một dịch vụ kiểm duyệt có response `{ "decision": "human_queue" }`. Use Case nên import provider DTO và tự phân tích không?

*Đáp án:* Không. Gateway adapter nên translate thành `MANUAL_REVIEW` theo hợp đồng, để Use Case chỉ biết một quyết định có nghĩa. Nếu provider thay đổi trạng thái, adapter phải phát hiện rõ.

**C.** Có thể tạo Repository implementation dùng HTTP API của một hệ thống CRM không?

*Đáp án:* Có. Repository được nhận diện theo **abstraction đối tượng miền**, không theo việc implementation dùng SQL hay HTTP. Nhưng cần cân nhắc consistency, identity và contract của nguồn dữ liệu từ xa.

**D.** Một `CourseRepository` có 50 phương thức thống kê dashboard, nhiều phương thức trả nguyên Aggregate Course. Có nên tách không?

*Gợi ý:* Xem lại trách nhiệm. Các truy vấn read-only có thể chuyển thành `CourseCatalogReader` hoặc report query port trả projection; Repository giữ tập thao tác cần cho aggregate.

**E.** Hai request tải Course version 3 rồi đều công bố. Một request ghi thành công, request sau nhận conflict. Có nên tự động retry phần provider review với một request ID mới?

*Đáp án:* Không mặc định. Cần tải lại, kiểm tra Course đã publish chưa, xác định bản review có hiệu lực với snapshot mới không và chỉ retry theo hợp đồng/idempotency của provider.

**F.** Use Case tạo `new PrismaClient()` trong constructor, nhưng mọi method đều trả đối tượng Domain. Đã tuân Dependency Rule chưa?

*Đáp án:* Chưa. Use Case vẫn phụ thuộc concrete ORM. Phải đưa implementation ra adapter/composition root và inject interface phía trong.

**G.** Gateway thanh toán có response timeout sau request capture. Có nên trả `DECLINED` rồi cho client thanh toán lại?

*Đáp án:* Không. Capture có thể đã thành công. Cần cơ chế tra trạng thái/idempotency và một kết quả chưa xác định phù hợp; không tạo giao dịch mới vô điều kiện.

**H.** Nếu `CourseRepository.save()` đã commit nhưng gửi email thất bại, có nên trả “khóa học chưa được công bố”?

*Đáp án:* Không nếu dữ liệu Course đã commit. Nên tách kết quả công bố bền vững với trạng thái phát thông báo; dùng outbox/worker và retry thích hợp.

**I.** Có bắt buộc interface `CourseRepository` nằm trong `domain/` chứ không thể trong `application/`?

*Đáp án:* Không. Có nhiều cách tổ chức hợp lệ. Quan trọng là interface do phía trong sở hữu theo nhu cầu chính sách, và adapter phía ngoài phụ thuộc vào interface đó.

**J.** Một màn hình cần 20 CourseCard, nhưng Repository luôn nạp danh sách Lesson, Enrollment và Payment của từng Course. Cải tiến thế nào?

*Đáp án:* Cân nhắc read/query port với projection, pagination/batching và truy vấn phù hợp. Không buộc mọi nhu cầu đọc phải nạp Aggregate đầy đủ.

## 25. Kết luận

**Repository** và **Gateway** đều giúp đảo chiều phụ thuộc, nhưng nhấn mạnh những trách nhiệm khác nhau:

- **Repository** cung cấp abstraction **truy cập/lưu đối tượng miền**, thường gắn với Aggregate Root và nhu cầu nhất quán của vòng đời Entity.
- **Gateway** cung cấp abstraction **tương tác với năng lực/hệ thống bên ngoài**, trả kết quả theo ngôn ngữ mà Use Case cần.
- **Cả hai interface** nên được phía trong sở hữu theo nhu cầu của bên sử dụng; implementation thuộc persistence/integration adapter và được lắp ở composition root.
- **Repository implementation** chuyển ORM/SQL row thành Entity, bảo vệ mapping, version, transaction và unique constraints theo hợp đồng.
- **Gateway implementation** chuyển provider DTO/enum/lỗi thành kết quả nghiệp vụ, kiểm soát timeout, retry và idempotency khi cần.
- **Query/read ports** có thể trả projection để tránh dùng aggregate cho mọi màn hình.
- **Kiểm thử** tách việc điều phối Use Case khỏi độ đúng của adapter, đồng thời bảo vệ Dependency Rule bằng quy tắc import.

Hãy tự hỏi trước khi tạo một interface: **“Use Case đang cần một tập hợp đối tượng miền có thể truy cập/lưu, hay đang cần một năng lực từ hệ thống bên ngoài?”** Trả lời rõ câu hỏi đó — và để phía sử dụng sở hữu hợp đồng — giúp Repository và Gateway thực sự cách ly thay đổi, thay vì chỉ đổi tên một ORM hoặc SDK.
