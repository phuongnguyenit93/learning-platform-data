# Thiết kế API từ nhu cầu khách hàng và ánh xạ vào khả năng của ứng dụng

## 1. Bắt đầu từ công việc người dùng cần hoàn thành

Một nền tảng học tập có thể cung cấp màn hình danh sách khóa học, chi tiết khóa học, đăng ký, lịch học và lịch sử ghi danh. Nếu bắt đầu thiết kế API bằng cách biến từng màn hình thành một endpoint, API dễ bị khóa chặt vào một giao diện cụ thể. Khi có ứng dụng di động, đối tác hoặc quy trình tự động mới, cùng một nghiệp vụ có thể phải được triển khai lại ở nhiều nơi.

**API là hợp đồng giữa một consumer và khả năng của ứng dụng.** Consumer có thể là giao diện web, ứng dụng di động, hệ thống đối tác hoặc một dịch vụ khác. Hợp đồng tốt diễn đạt được việc consumer muốn làm, dữ liệu cần trao đổi, quyền được phép và kết quả có thể xảy ra.

Trong **Clean Architecture**, API thường đi vào qua một inbound adapter như HTTP controller hoặc GraphQL resolver. Adapter chuyển giao thức bên ngoài thành input của Application Use Case. Use Case điều phối chính sách nghiệp vụ và gọi các output port cần thiết. Domain bảo vệ invariant. Chiều phụ thuộc mã nguồn vẫn hướng vào trong theo **Dependency Rule**.

Ví dụ xuyên suốt bài học: một học viên đã xác thực muốn đăng ký khóa học, xem trạng thái ghi danh và hủy đăng ký khi còn được phép. Ta sẽ đi từ nhu cầu này đến contract HTTP, Use Case, DTO, presenter và kiểm thử.

### Kết quả học tập

Sau bài học, người học có thể:

1. Khai thác actor, mục tiêu, hành trình và điều kiện chấp nhận trước khi thiết kế endpoint.
2. Ánh xạ nhu cầu khách hàng vào khả năng Application và chọn ranh giới API phù hợp.
3. Phân biệt public API contract, HTTP DTO, Application input/output model và Domain Entity.
4. Thiết kế endpoint, method, status code, pagination, versioning và idempotency có chủ đích.
5. Chuyển request thành Use Case input, lấy danh tính từ authentication boundary và không tin dữ liệu client tự khai.
6. Trả response DTO có allowlist, ánh xạ lỗi nhất quán và không làm lộ chi tiết nội bộ.
7. Kiểm thử Application, HTTP adapter, contract, authorization và tích hợp với dependency thật.

## 2. Khám phá nhu cầu trước khi đặt tên endpoint

Không nên bắt đầu bằng câu hỏi “cần bao nhiêu API?”. Hãy xác định:

- **Ai** đang sử dụng? Học viên, giảng viên, nhân viên hỗ trợ hay hệ thống đối tác?
- **Muốn hoàn thành việc gì?** Tìm khóa học, đăng ký, xem trạng thái, hủy hoặc tải lịch sử?
- **Điều kiện nào phải đúng?** Còn chỗ, khóa học đang mở, học viên đủ điều kiện, thời hạn hủy chưa kết thúc?
- **Dữ liệu nào được phép thấy/sửa?** Phạm vi tenant, quyền của actor và dữ liệu nhạy cảm.
- **Kết quả và lỗi nào có thể xảy ra?** Thành công, trùng đăng ký, hết chỗ, không tìm thấy, không đủ quyền hay dependency tạm thời lỗi?
- **Consumer cần mức phản hồi nào?** Đồng bộ ngay, chấp nhận xử lý bất đồng bộ, hay nhận sự kiện sau đó?

### 2.1. Dùng hành trình và điều kiện chấp nhận

| Actor và mục tiêu | Hành động | Điều kiện chấp nhận |
| --- | --- | --- |
| Học viên tìm khóa phù hợp | Xem danh sách khóa học đang mở | Kết quả có phân trang; chỉ hiển thị khóa được phép công bố |
| Học viên đăng ký khóa học | Gửi yêu cầu đăng ký | Chỉ tạo một đăng ký cho cùng học viên/khóa; không vượt số chỗ |
| Học viên kiểm tra ghi danh | Xem một Enrollment | Chỉ thấy dữ liệu thuộc tenant và tài khoản đã xác thực |
| Học viên hủy ghi danh | Yêu cầu hủy | Chỉ hủy nếu trạng thái và thời hạn cho phép |
| Hệ thống đối tác đồng bộ | Tra cứu thay đổi | Có định danh ổn định, pagination hoặc cơ chế đồng bộ phù hợp |

Điều kiện chấp nhận giúp phát hiện yêu cầu phi chức năng và tình huống lỗi trước khi chốt contract. Ví dụ “đăng ký không trùng” không chỉ là thông báo lỗi trên giao diện; đó là invariant phải được Application và database cùng bảo vệ.

### 2.2. Phân biệt customer, consumer và user

- **Customer** là người hoặc tổ chức nhận giá trị từ sản phẩm.
- **User/actor** là người thực hiện hành động và có danh tính/quyền cụ thể.
- **API consumer** là thành phần kỹ thuật gọi API thay mặt user hoặc hệ thống của customer.

Một API đối tác có thể được gọi bởi backend của đối tác thay mặt nhiều học viên. Không nên mặc định mỗi request đều là một trình duyệt hay một người dùng cuối. Contract cần xác định **caller identity**, **actor context** và **authorization scope** riêng khi cần.

## 3. Ánh xạ nhu cầu thành Application capabilities

Một nhu cầu của khách hàng không nhất thiết tương ứng một endpoint, và một endpoint cũng không nhất thiết tương ứng đúng một Use Case nội bộ. API là hợp đồng bên ngoài; Application Use Case là đơn vị điều phối hành vi bên trong.

| Nhu cầu | API capability có thể cung cấp | Application capability |
| --- | --- | --- |
| Xem khóa học đang mở | GET /v1/courses | ListOpenCourses |
| Đăng ký khóa học | POST /v1/enrollments | RegisterLearner |
| Xem một đăng ký | GET /v1/enrollments/{id} | ViewEnrollment |
| Hủy đăng ký | POST /v1/enrollments/{id}/cancellation | CancelEnrollment |

Khi hai endpoint cần cùng một chính sách, có thể dùng chung Domain policy hoặc một phần Application service phù hợp. Không nên gộp nhiều hành động không liên quan vào một Use Case tổng quát chỉ vì chúng xuất hiện trên cùng màn hình.

### 3.1. Tách nhu cầu khỏi cách trình bày của UI

Một màn hình “Tổng quan khóa học” có thể cần tên khóa, lịch, giảng viên, trạng thái đăng ký và số chỗ. Không có nghĩa phải tạo một Use Case Domain tên RenderCourseDashboard chứa toàn bộ logic truy vấn của màn hình.

Có hai lựa chọn:

- API capability theo tài nguyên/nghiệp vụ để nhiều consumer có thể kết hợp.
- **Read/query capability** hoặc Backend-for-Frontend (BFF) khi một giao diện thực sự cần tổng hợp dữ liệu từ nhiều nguồn và có nhu cầu trình bày riêng.

BFF có thể điều chỉnh payload cho web/mobile, nhưng các quy tắc như đủ điều kiện đăng ký, số chỗ và quyền hủy vẫn thuộc Application/Domain. BFF không được trở thành nơi thứ hai thực thi chính sách nghiệp vụ.

## 4. Đặt API ở đúng ranh giới Clean Architecture

Quy ước **A → B** trong sơ đồ là **mã nguồn A phụ thuộc vào B**.

~~~mermaid
flowchart TB
  subgraph OUT["Frameworks và Interface Adapters"]
    CLIENT["Web / Mobile / Partner"]
    HTTP["HTTP Controller"]
    DTO["Request / Response DTO"]
    PRES["Presenter / Error Mapper"]
    DB["Database Adapter"]
  end
  subgraph APP["Application"]
    UC["RegisterLearner Use Case"]
    PORT["EnrollmentRepository Port"]
    INPUT["RegisterEnrollment Input"]
    OUTPUT["RegisterEnrollment Output"]
  end
  subgraph DOMAIN["Domain"]
    POLICY["Enrollment Policy"]
    ENTITY["Enrollment Entity"]
  end
  CLIENT --> HTTP
  HTTP --> DTO
  HTTP --> UC
  HTTP --> PRES
  UC --> INPUT
  UC --> OUTPUT
  UC --> PORT
  UC --> POLICY
  POLICY --> ENTITY
  DB --> PORT
~~~

Luồng thực thi đi từ client qua controller đến Use Case, nhưng chiều phụ thuộc mã nguồn không đảo ngược: controller import Application contract; adapter database hiện thực port phía trong. **Domain không import HTTP status code, Express Request/Response, JSON schema hoặc OpenAPI generator.**

### 4.1. Trách nhiệm của từng thành phần

| Thành phần | Trách nhiệm |
| --- | --- |
| HTTP Controller | Đọc request, lấy actor đã xác thực, kiểm tra hình dạng đầu vào và gọi Use Case |
| Request DTO/schema | Định nghĩa cấu trúc dữ liệu bên ngoài và validation cú pháp |
| Application Use Case | Điều phối hành động và chính sách ứng dụng |
| Domain | Bảo vệ invariant và quy tắc nghiệp vụ |
| Output model | Diễn đạt kết quả Application cần công bố cho adapter |
| Presenter/Response DTO | Chọn trường, định dạng và tên trường của API |
| Error mapper | Chuyển lỗi có nghĩa thành HTTP contract ổn định |
| Composition Root | Lắp controller, Use Case, adapter và cấu hình |

Controller nên mỏng, nhưng không phải “không có logic nào”: parse, validate cú pháp, ánh xạ giao thức và authorization boundary là trách nhiệm hợp lệ của inbound adapter. Điều không nên nằm trong controller là **quyết định nghiệp vụ** như tự tính số chỗ còn lại hoặc tự xác nhận một Enrollment.

## 5. Thiết kế REST contract từ hành động người dùng

Một API REST dễ hiểu thường biểu diễn **resource** bằng danh từ, dùng HTTP method để thể hiện loại thao tác và dùng status code để mô tả kết quả.

| Nhu cầu | Method và path | Ý nghĩa |
| --- | --- | --- |
| Tìm khóa học | GET /v1/courses?status=OPEN&limit=20 | Đọc danh sách |
| Đăng ký khóa học | POST /v1/enrollments | Tạo một Enrollment |
| Xem đăng ký | GET /v1/enrollments/{enrollmentId} | Đọc một Enrollment trong scope |
| Hủy đăng ký | POST /v1/enrollments/{enrollmentId}/cancellation | Thực hiện hành động hủy có chính sách |

Không nên đặt URL theo tên class như /v1/RegisterLearnerUseCase hoặc /v1/PrismaEnrollment. Những tên này để lộ cấu trúc triển khai và làm public contract phụ thuộc refactor nội bộ.

### 5.1. Ví dụ request/response

Đăng ký khóa học:

~~~http
POST /v1/enrollments
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 7f0d...client-generated-key
~~~

~~~json
{
  "courseId": "4b3f6e1a-9f80-4e2a-a02d-3a9b19e3c201"
}
~~~

Response khi tạo mới:

~~~http
HTTP/1.1 201 Created
Location: /v1/enrollments/8d84f...
Content-Type: application/json
~~~

~~~json
{
  "enrollmentId": "8d84f...",
  "courseId": "4b3f6e1a-9f80-4e2a-a02d-3a9b19e3c201",
  "status": "PENDING",
  "createdAt": "2026-12-10T08:30:00.000Z"
}
~~~

**Không đưa tenantId hoặc learnerId vào body chỉ để server biết ai đang gọi.** Hai giá trị đó phải đến từ identity context đã xác thực. Nếu một quản trị viên được phép đăng ký thay người khác, đó là một capability và quyền riêng, với contract và authorization policy được thiết kế rõ.

### 5.2. Khi nào dùng POST, PUT, PATCH?

- **POST** thường tạo resource hoặc thực hiện một command không có semantics thay thế toàn bộ resource.
- **PUT** thường thay thế representation tại URI đã biết và có semantics idempotent.
- **PATCH** thay đổi một phần representation; cần định nghĩa rõ cách xử lý field thiếu, null và validation.

Một hành động nghiệp vụ như hủy ghi danh có thể được biểu diễn bằng POST /enrollments/{id}/cancellation nếu đây là command có điều kiện và có kết quả nghiệp vụ riêng. Cũng có thể dùng PATCH trạng thái nếu contract thật sự định nghĩa cập nhật trạng thái trực tiếp. Chọn một cách nhất quán, tránh cho client tự ghi status CANCELLED khi chuyển trạng thái phải qua policy.

### 5.3. Không thiết kế endpoint theo mọi thao tác nội bộ

Không cần endpoint cho mỗi repository method hoặc mỗi cột. findByTenantAndLearner là chi tiết truy vấn; nhu cầu bên ngoài là “xem đăng ký của tôi”. API nên thể hiện capability có ý nghĩa, trong khi adapter có thể đổi cách truy vấn mà không đổi contract.

## 6. Request DTO khác Application Input và Domain Entity

Ba kiểu dữ liệu này có thể chứa một số trường giống nhau, nhưng phục vụ ba ranh giới khác nhau:

| Kiểu | Ví dụ trường | Ai sở hữu? |
| --- | --- | --- |
| HTTP Request DTO | courseId | Inbound API adapter |
| Application Input | courseId, tenantId, learnerId, idempotencyKey | Application |
| Domain Entity | id, courseId, learnerId, status, hành vi chuyển trạng thái | Domain |

Request DTO phản ánh contract bên ngoài. Application Input phản ánh dữ liệu Use Case cần để thực hiện công việc. Domain Entity bảo vệ trạng thái và invariant. Không nên truyền nguyên req hoặc ORM record qua các ranh giới.

### 6.1. Validation theo đúng lớp

- **Cú pháp/shape:** JSON hợp lệ, field bắt buộc, UUID đúng định dạng, giới hạn độ dài. Thường được kiểm tra ở inbound adapter.
- **Ngữ nghĩa ứng dụng:** actor có quyền thực hiện capability, resource có nằm trong tenant không. Application và authorization policy phối hợp.
- **Invariant nghiệp vụ:** còn chỗ, khóa học đang mở, trạng thái cho phép chuyển. Domain và Application bảo vệ.
- **Toàn vẹn lưu trữ:** unique constraint, foreign key, transaction. Database adapter/database bảo vệ thêm trước concurrency.

Validation ở controller không thay thế validation trong Domain hoặc constraint trong database. Client có thể bỏ qua UI và gọi API trực tiếp.

### 6.2. Ví dụ controller chuyển request thành Use Case input

~~~ts
// src/adapters/http/register-enrollment-controller.ts
import { z } from "zod";

const RegisterEnrollmentRequest = z.object({
  courseId: z.string().uuid(),
}).strict();

type AuthenticatedActor = Readonly<{
  tenantId: string;
  learnerId: string;
}>;

type RegisterLearner = {
  execute(input: {
    tenantId: string;
    learnerId: string;
    courseId: string;
    idempotencyKey: string | null;
  }): Promise<{
    enrollmentId: string;
    courseId: string;
    status: "PENDING";
    createdAt: string;
    replayed: boolean;
  }>;
};

export function registerEnrollmentController(
  useCase: RegisterLearner,
) {
  return async (req: any, res: any, next: (error: unknown) => void) => {
    try {
      const body = RegisterEnrollmentRequest.parse(req.body);
      const actor = res.locals.actor as AuthenticatedActor;

      const result = await useCase.execute({
        tenantId: actor.tenantId,
        learnerId: actor.learnerId,
        courseId: body.courseId,
        idempotencyKey: req.get("Idempotency-Key") ?? null,
      });

      res.status(result.replayed ? 200 : 201)
        .location("/v1/enrollments/" + encodeURIComponent(result.enrollmentId))
        .json({
          enrollmentId: result.enrollmentId,
          courseId: result.courseId,
          status: result.status,
          createdAt: result.createdAt,
        });
    } catch (error) {
      next(error);
    }
  };
}
~~~

Ví dụ giả định authentication middleware đã xác minh token và gắn res.locals.actor. Trong production, cần validate runtime actor, không dựa vào TypeScript cast để xác minh danh tính. req/res chỉ xuất hiện trong adapter; Use Case nhận một object thuần.

**IdempotencyKey là một phần của Application input** khi hành vi chống lặp là cam kết của Use Case. HTTP adapter lấy nó từ header và chuyển vào; Use Case không cần biết tên header.

## 7. Application Use Case biểu diễn capability

Một Use Case không cần biết HTTP method, URL, JSON hoặc mã status. Ví dụ:

~~~ts
// src/application/register-learner.ts
export type RegisterLearnerInput = Readonly<{
  tenantId: string;
  learnerId: string;
  courseId: string;
  idempotencyKey: string | null;
}>;

export type RegisterLearnerOutput = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: "PENDING";
  createdAt: string;
  replayed: boolean;
}>;

export interface RegisterLearner {
  execute(input: RegisterLearnerInput): Promise<RegisterLearnerOutput>;
}
~~~

Implementation thực tế sẽ dùng Repository/transaction ports, Domain Entity và policy để tạo Enrollment an toàn. Đoạn code trên định nghĩa **input/output contract của Application**; nó không yêu cầu API response phải trùng hoàn toàn với output model.

### 7.1. Không trả Domain Entity trực tiếp

Domain Entity có thể chứa:

- Value Object, phương thức và invariant.
- Dữ liệu nội bộ phục vụ quyết định nghiệp vụ.
- Trường không được phép công bố.

Nếu controller serialize trực tiếp Entity, thay đổi Domain có thể làm thay đổi API ngoài ý muốn. Hãy trả Application Output hoặc Presenter DTO có **allowlist trường công bố**. Đây cũng là cơ hội tránh lộ tenantId, learnerId, audit metadata hoặc persistence version.

### 7.2. Một API có thể phối hợp nhiều Use Case

Một HTTP request có thể cần một Application capability chuyên biệt để đọc tổng hợp dữ liệu. Không nên gọi lần lượt nhiều Use Case từ controller rồi tự quyết định business flow ở đó. Nếu có một quy trình nghiệp vụ gồm nhiều bước, tạo Use Case điều phối; nếu chỉ là màn hình tổng hợp, tạo query/read capability phù hợp.

## 8. Presenter và Response DTO giữ public contract ổn định

Presenter ánh xạ Application Output thành representation bên ngoài:

~~~ts
// src/adapters/http/enrollment-presenter.ts
export type EnrollmentResponse = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: "PENDING" | "CONFIRMED" | "CANCELLED";
  createdAt: string;
}>;

export function toEnrollmentResponse(input: {
  enrollmentId: string;
  courseId: string;
  status: "PENDING" | "CONFIRMED";
  createdAt: string;
}): EnrollmentResponse {
  return {
    enrollmentId: input.enrollmentId,
    courseId: input.courseId,
    status: input.status,
    createdAt: input.createdAt,
  };
}
~~~

Presenter có thể:

- Đổi tên field nội bộ thành tên contract dễ hiểu.
- Chọn định dạng timestamp, tiền và enum.
- Ẩn trường nội bộ/nhạy cảm.
- Bổ sung link hoặc metadata pagination.
- Giữ tương thích với client cũ khi output model nội bộ đổi.

**Không đặt chính sách nghiệp vụ trong Presenter.** Ví dụ Presenter không được tự đổi trạng thái PENDING thành CONFIRMED vì UI muốn hiển thị “đã ghi danh”.

### 8.1. Không dùng response DTO làm database model

Database có thể lưu created_at, version, tenant_id, learner_id, audit columns. Public API có thể chỉ trả enrollmentId, courseId, status, createdAt. Sự khác biệt là có chủ ý; không cần để API phản chiếu schema database.

## 9. Lỗi API là một phần của contract

Consumer cần biết một lỗi có thể xử lý như thế nào. Không trả nguyên exception, stack trace, SQL error hoặc message của SDK ra public response.

| Tình huống | HTTP status có thể dùng | Consumer nên làm gì? |
| --- | ---: | --- |
| JSON sai cú pháp/field không hợp lệ | 400 | Sửa request |
| Chưa xác thực | 401 | Đăng nhập hoặc làm mới token |
| Đã xác thực nhưng không có quyền | 403 | Không thử hành động trái quyền |
| Không tìm thấy trong phạm vi được phép | 404 | Kiểm tra resource/route |
| Trạng thái hiện tại xung đột với hành động | 409 | Tải lại trạng thái và quyết định |
| Vượt rate limit | 429 | Chờ theo Retry-After nếu có |
| Dependency bắt buộc tạm không khả dụng | 503 | Retry có giới hạn theo contract |

Một số hệ thống chọn **422** cho nội dung hợp lệ về cú pháp nhưng không xử lý được về ngữ nghĩa. Điều quan trọng là tài liệu API phải chọn quy ước nhất quán và client có thể dựa vào đó.

### 9.1. Ví dụ Problem Details

Có thể dùng định dạng Problem Details theo RFC 9457:

~~~json
{
  "type": "https://api.example.com/problems/course-full",
  "title": "Không thể đăng ký khóa học",
  "status": 409,
  "detail": "Khóa học hiện không còn chỗ.",
  "instance": "/v1/enrollments",
  "code": "COURSE_FULL"
}
~~~

type, title, status, detail, instance là các trường của Problem Details; code là extension do API công bố. Không đưa tên class, stack trace, SQL constraint nội bộ hoặc thông tin của actor khác vào detail.

### 9.2. Error mapper nằm ở inbound adapter

~~~ts
// src/adapters/http/http-error-mapper.ts
type ApplicationError =
  | { code: "COURSE_FULL" }
  | { code: "DEPENDENCY_UNAVAILABLE" };

export function toHttpProblem(error: ApplicationError) {
  if (error.code === "COURSE_FULL") {
    return {
      status: 409,
      body: {
        type: "https://api.example.com/problems/course-full",
        title: "Không thể đăng ký khóa học",
        status: 409,
        code: "COURSE_FULL",
      },
    };
  }

  return {
    status: 503,
    body: {
      type: "https://api.example.com/problems/dependency-unavailable",
      title: "Dịch vụ tạm thời không khả dụng",
      status: 503,
      code: "DEPENDENCY_UNAVAILABLE",
    },
  };
}
~~~

Đoạn code chỉ minh họa ý tưởng. Trong hệ thống thực, nên dùng error type/code có cấu trúc; có middleware xử lý validation, authentication, authorization và logging; lỗi không nhận diện được trả 500 với correlation ID. Không ghi thông tin nhạy cảm vào response.

## 10. Idempotency, retry và cập nhật đồng thời

Client có thể gửi lại POST vì mất mạng hoặc timeout, dù server đã tạo Enrollment. Nếu mỗi lần retry tạo một đăng ký mới hoặc trừ thêm chỗ, API không an toàn khi mạng không ổn định.

### 10.1. Idempotency key

Với thao tác tạo có side effect, API có thể hỗ trợ header Idempotency-Key. Contract cần xác định:

- Key được scope theo tenant/actor và capability nào.
- Cùng key, cùng request: trả lại kết quả đã ghi nhận.
- Cùng key nhưng payload khác: trả lỗi conflict.
- Key được lưu bền vững trong bao lâu.
- Kết quả và thay đổi nghiệp vụ được commit nguyên tử ra sao.

Một header tự nó không làm request idempotent. Application/persistence phải lưu và kiểm tra key bằng cơ chế an toàn trước concurrency. Nếu không cần hỗ trợ replay, hãy công bố semantics rõ thay vì nhận header nhưng bỏ qua.

### 10.2. Idempotency không thay thế invariant

Hai client có thể gửi hai key khác nhau cho cùng học viên và khóa học. Unique constraint theo **business key** vẫn cần ngăn đăng ký trùng. Idempotency key xử lý việc một client gửi lại cùng một command; unique constraint bảo vệ quy tắc nghiệp vụ giữa nhiều command.

### 10.3. Version và concurrency

Khi API cho phép cập nhật một resource, có thể dùng version/ETag và If-Match để ngăn client ghi đè trạng thái mới bằng dữ liệu cũ. Nếu precondition không khớp, trả **412 Precondition Failed** theo contract. Nếu xung đột nghiệp vụ không gắn với HTTP conditional request, 409 có thể phù hợp hơn.

Không để client tự gửi version rồi tin nó; adapter/database phải thực hiện conditional update atomically.

## 11. Pagination, filtering và sorting là contract công khai

API danh sách nên công bố:

- Bộ lọc nào được hỗ trợ và kiểu dữ liệu hợp lệ.
- Thứ tự mặc định và các giá trị sort được phép.
- Giới hạn limit tối đa.
- Cách consumer tiếp tục trang tiếp theo.
- Hành vi khi dữ liệu thay đổi trong lúc consumer phân trang.

Ví dụ:

~~~http
GET /v1/enrollments?status=CONFIRMED&limit=20&cursor=eyJ...
~~~

~~~json
{
  "items": [
    {
      "enrollmentId": "enr-101",
      "courseId": "course-8",
      "status": "CONFIRMED"
    }
  ],
  "page": {
    "nextCursor": "eyJ...",
    "hasMore": true
  }
}
~~~

Cursor nên **opaque** với client và gắn với sort/filter cần thiết. Dùng thứ tự ổn định, ví dụ createdAt DESC, id DESC, để tránh trùng hoặc bỏ sót khi nhiều bản ghi có cùng timestamp. Không cho client truyền tên cột SQL hoặc expression tùy ý làm sort.

Offset pagination có thể phù hợp cho tập nhỏ hoặc trang nhảy số, nhưng chi phí và độ ổn định giảm khi dữ liệu lớn/thay đổi liên tục. Chọn theo hành vi consumer thay vì mặc định một kiểu cho mọi API.

## 12. Versioning và thay đổi tương thích

Public API là hợp đồng mà client có thể triển khai chậm hơn server. Một thay đổi nội bộ không nên tự động làm hỏng consumer.

### 12.1. Thường tương thích khi

- Thêm một field response tùy chọn mà client cũ bỏ qua được.
- Thêm một endpoint mới.
- Thêm một query filter tùy chọn có default an toàn.
- Thêm một error code mới nếu client có nhánh fallback cho lỗi chưa biết.

### 12.2. Có thể breaking khi

- Xóa hoặc đổi tên field.
- Đổi kiểu dữ liệu hoặc ý nghĩa của field.
- Thay enum theo cách client cũ không hiểu.
- Đổi status code hoặc semantics của thao tác.
- Thay điều kiện authorization hoặc pagination mà không công bố.
- Biến một field tùy chọn thành bắt buộc trong request cũ.

Có thể version bằng path (/v1, /v2) hoặc media type/header. Chọn một chiến lược phù hợp với hệ sinh thái consumer, công bố thời gian hỗ trợ và quy trình deprecation. **Không cần tạo version mới cho mọi thay đổi nội bộ**; trước hết hãy thiết kế contract tương thích.

### 12.3. Contract và OpenAPI

OpenAPI/schema là tài liệu máy đọc được về endpoint, request, response, security scheme, status code và ví dụ. Nên:

- Tạo từ contract có review hoặc kiểm tra contract với implementation.
- Công bố field bắt buộc/tùy chọn, nullable, format, enum và giới hạn.
- Đưa lỗi và authorization vào tài liệu, không chỉ mô tả happy path.
- So sánh schema trong CI để phát hiện breaking change.
- Sinh client SDK nếu phù hợp, nhưng không để generated client model trở thành Domain Entity.

## 13. API và giao diện người dùng: cùng capability, khác cách trình bày

Một web UI có thể cần danh sách, tổng tiền và trạng thái để hiển thị một màn hình; mobile app có thể cần payload nhỏ hơn; partner API cần paging và stable contract. Các consumer có thể dùng cùng Application capabilities với adapter/presenter riêng.

### 13.1. Khi nào cần BFF?

BFF phù hợp khi:

- Web và mobile có nhu cầu tổng hợp hoặc tối ưu payload khác nhau.
- UI cần kết hợp nhiều service/read model để giảm số round trip.
- Một giao diện cần contract riêng mà không nên làm phức tạp public partner API.

BFF nên tập trung **composition, formatting và giao tiếp**. Các quy tắc như “chỉ hủy trước hạn” vẫn phải ở Use Case/Domain để mọi giao diện tuân thủ giống nhau.

### 13.2. Không để API phản chiếu component tree

Tên component như EnrollmentCard, CourseHeader hoặc DashboardTab không phải lúc nào cũng là resource/API capability. Nếu endpoint bị đặt theo cấu trúc UI, việc thay layout có thể buộc thay API. Hãy thiết kế theo **task, resource và contract ổn định**; thêm BFF khi lợi ích thực sự rõ.

## 14. Bảo mật là một phần của API design

API phải giả định caller có thể bỏ qua UI và gửi request tùy ý.

- **Authentication:** xác minh token/session/API credential ở inbound boundary.
- **Authorization:** kiểm tra actor có quyền với đúng resource và hành động.
- **Tenant isolation:** scope truy vấn theo tenant; không tin tenantId client tự gửi.
- **Object-level access:** kiểm tra learner/resource ownership, không chỉ kiểm tra role chung.
- **Input validation:** giới hạn kích thước body, định dạng ID, độ dài chuỗi, filter và pagination.
- **Mass assignment:** chỉ nhận field được allowlist; không spread toàn bộ request body vào entity/update ORM.
- **Rate limiting:** bảo vệ login, tìm kiếm và command dễ bị lạm dụng.
- **Data minimization:** response chỉ chứa trường consumer cần và được phép thấy.
- **Transport/secrets:** dùng TLS và không ghi token/secret vào log.

Một API có endpoint đúng nhưng không có authorization theo object/tenant vẫn có thể cho phép người dùng đọc Enrollment của người khác.

## 15. Kiểm thử theo ranh giới

Không một loại test nào chứng minh mọi phần của API. Hãy đặt mỗi assertion ở tầng có thể chứng minh nó.

| Loại test | Kiểm tra điều gì? | Thường thay thế gì? |
| --- | --- | --- |
| Domain unit | Invariant và chuyển trạng thái | Không thay Domain policy |
| Application unit | Use Case gọi port và xử lý kết quả/lỗi | Fake các outbound ports |
| Controller/HTTP adapter test | Parse, auth context, status, response mapping | Stub Use Case hoặc dùng Application thật tùy mục tiêu |
| Contract test | Request/response/schema và semantics công bố | Có thể chạy trên adapter thật và consumer contract |
| Database/Gateway integration | SQL, transaction, timeout, response validation | Dùng DB test/stub server hoặc sandbox |
| E2E | Luồng xuyên HTTP, auth, Use Case và dependency | Môi trường tích hợp cô lập |
| Architecture test | Chiều phụ thuộc import | Không thay test hành vi |

### 15.1. Unit test Application với fake port

~~~ts
import { it, expect } from "vitest";

type RegisterInput = {
  tenantId: string;
  learnerId: string;
  courseId: string;
  idempotencyKey: string | null;
};

type RegisterOutput = {
  enrollmentId: string;
  courseId: string;
  status: "PENDING";
  createdAt: string;
  replayed: boolean;
};

interface RegistrationTransaction {
  registerAtomically(input: RegisterInput): Promise<RegisterOutput>;
}

class RegisterLearnerUseCase {
  constructor(private readonly transaction: RegistrationTransaction) {}

  execute(input: RegisterInput) {
    return this.transaction.registerAtomically(input);
  }
}

it("chuyển đúng actor và course vào transaction port", async () => {
  const calls: RegisterInput[] = [];
  const useCase = new RegisterLearnerUseCase({
    registerAtomically: async (command) => {
      calls.push(command);
      return {
        enrollmentId: "enr-1",
        courseId: "course-1",
        status: "PENDING",
        createdAt: "2026-12-10T08:30:00.000Z",
        replayed: false,
      };
    },
  });

  await useCase.execute({
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    idempotencyKey: "request-1",
  });

  expect(calls).toEqual([{
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    idempotencyKey: "request-1",
  }]);
});
~~~

Đây là **mẫu tối giản** cho Use Case có transaction port; trong dự án thật, test cần import Use Case thực thay vì định nghĩa lớp minh họa ngay trong test. Test xác minh orchestration, không chứng minh database thực thi unique constraint.

### 15.2. HTTP adapter test kiểm tra DTO và status

~~~ts
import { it, expect, vi } from "vitest";
import request from "supertest";
import express from "express";
import { registerEnrollmentController } from
  "../src/adapters/http/register-enrollment-controller";

it("chuyển request hợp lệ thành input và trả 201", async () => {
  const execute = vi.fn().mockResolvedValue({
    enrollmentId: "enr-1",
    courseId: "course-1",
    status: "PENDING",
    createdAt: "2026-12-10T08:30:00.000Z",
    replayed: false,
  });
  const app = express();
  app.use(express.json());
  app.use((_req, res, next) => {
    // Test-only authentication stub; không dùng ở production.
    res.locals.actor = {
      tenantId: "school-1",
      learnerId: "learner-1",
    };
    next();
  });
  app.post(
    "/v1/enrollments",
    registerEnrollmentController({ execute }),
  );

  const response = await request(app)
    .post("/v1/enrollments")
    .set("Idempotency-Key", "request-1")
    .send({ courseId: "4b3f6e1a-9f80-4e2a-a02d-3a9b19e3c201" });

  expect(response.status).toBe(201);
  expect(response.body).toEqual({
    enrollmentId: "enr-1",
    courseId: "course-1",
    status: "PENDING",
    createdAt: "2026-12-10T08:30:00.000Z",
  });
  expect(execute).toHaveBeenCalledWith({
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "4b3f6e1a-9f80-4e2a-a02d-3a9b19e3c201",
    idempotencyKey: "request-1",
  });
});
~~~

Test này stub authentication context nên **không chứng minh token được xác minh thật**. Nó kiểm tra adapter chuyển dữ liệu đã xác thực sang Use Case và tạo response đúng contract.

### 15.3. Test validation và không gọi Use Case khi input sai

~~~ts
it("từ chối courseId không hợp lệ trước khi gọi Use Case", async () => {
  const execute = vi.fn();
  const app = express();
  app.use(express.json());
  app.use((_req, res, next) => {
    res.locals.actor = {
      tenantId: "school-1",
      learnerId: "learner-1",
    };
    next();
  });
  app.post(
    "/v1/enrollments",
    registerEnrollmentController({ execute }),
  );
  app.use((error: unknown, _req: unknown, res: any, _next: unknown) => {
    res.status(400).json({ code: "INVALID_REQUEST" });
  });

  const response = await request(app)
    .post("/v1/enrollments")
    .send({ courseId: "not-a-uuid" });

  expect(response.status).toBe(400);
  expect(execute).not.toHaveBeenCalled();
});
~~~

### 15.4. Integration test bắt buộc cho dữ liệu và concurrency

Với đăng ký khóa học, cần test trên database test thật để xác minh:

- Hai request cùng học viên/khóa không tạo hai Enrollment.
- Hai học viên tranh chỗ cuối chỉ một người được đăng ký.
- Tenant khác không thể đọc resource.
- Unique constraint và transaction rollback hoạt động trên engine triển khai.
- Idempotency key replay trả kết quả nhất quán, không trừ chỗ lần hai.

Không dùng in-memory fake để tuyên bố đã kiểm tra ACID, locking hoặc constraint của PostgreSQL.

## 16. Một số phản ví dụ khi thiết kế API

| Sai lầm | Vấn đề | Hướng sửa |
| --- | --- | --- |
| Đặt endpoint theo tên Use Case/class | Public contract phụ thuộc code nội bộ | Đặt theo resource/capability |
| Dùng request body làm Domain Entity | Client có thể gửi field nội bộ hoặc trạng thái trái phép | Request DTO allowlist và mapping |
| Tin tenantId/learnerId từ client | Có nguy cơ truy cập chéo tenant/object | Lấy actor từ auth context đã xác minh |
| Controller tự tính số chỗ rồi ghi DB | Bypass chính sách và concurrency | Use Case/Domain + transaction adapter |
| Trả ORM row hoặc Domain Entity trực tiếp | Lộ field, khóa API vào persistence/domain | Presenter/Response DTO |
| Mọi lỗi đều trả 200 với success=false | Client khó retry và cache đúng semantics | HTTP status và error contract nhất quán |
| Retry POST mà không có idempotency | Có thể tạo side effect lặp | Idempotency contract + persistence |
| Thêm field bắt buộc vào request hiện có | Breaking change cho client cũ | Versioning hoặc thiết kế tương thích |
| API phản chiếu component tree | Thay UI làm thay API | Resource/capability ổn định, BFF khi cần |
| Chỉ test happy path | Không thấy auth, conflict, timeout, lỗi validation | Test matrix theo boundary |

## 17. Quy trình thiết kế API có thể review

1. **Ghi actor và công việc:** ai gọi, thay mặt ai, mục tiêu và bối cảnh.
2. **Viết acceptance criteria:** thành công, từ chối, lỗi và quyền dữ liệu.
3. **Xác định capability Application:** hành động nào cần điều phối và chính sách nào được dùng.
4. **Chọn resource/operation:** method, path, query, request/response và status.
5. **Thiết kế ranh giới dữ liệu:** request DTO, Application input/output, Domain model và presenter.
6. **Định nghĩa security:** authentication, authorization, tenant/object scoping, rate limit và dữ liệu được phép trả.
7. **Định nghĩa reliability:** idempotency, pagination, concurrency, timeout và retry.
8. **Công bố contract:** OpenAPI, examples, error schema, compatibility/deprecation.
9. **Viết test theo tầng:** unit, HTTP adapter, contract, integration, security và architecture.
10. **Review với consumer:** xác nhận consumer có thể hoàn thành công việc mà không cần hiểu nội bộ ứng dụng.

## 18. Checklist review API và UI boundary

- [ ] API bắt nguồn từ actor, customer journey và acceptance criteria rõ ràng.
- [ ] Endpoint biểu diễn resource/capability ổn định, không phản chiếu class hoặc component UI.
- [ ] HTTP controller là inbound adapter, chuyển request thành Application input.
- [ ] Request DTO được allowlist và validate runtime.
- [ ] Actor/tenant đến từ authentication boundary đã xác minh; không tin dữ liệu client tự khai.
- [ ] Application/Domain không import HTTP framework, JSON schema hoặc status code.
- [ ] Business rule không nằm trong controller, BFF hoặc presenter.
- [ ] Response DTO chỉ công bố trường được phép, không trả raw ORM/Domain object.
- [ ] Error contract có status/code ổn định và không lộ stack/SQL/secrets.
- [ ] Có semantics rõ cho pagination, sorting, idempotency và concurrency nếu cần.
- [ ] Breaking changes được quản lý qua version/deprecation và kiểm tra contract.
- [ ] OpenAPI mô tả cả lỗi, security và giới hạn input/output.
- [ ] Có unit, adapter, contract và integration tests phù hợp với từng bảo đảm.
- [ ] Test tenant/object authorization và không rò dữ liệu giữa actor.

## 19. Bài tập thực hành

Một nền tảng học tập có giao diện web và mobile. Người học muốn tìm khóa học, đăng ký, xem trạng thái và hủy trước thời hạn. Hệ thống hiện có một endpoint duy nhất nhận toàn bộ form:

~~~json
{
  "action": "register",
  "learnerId": "learner-1",
  "tenantId": "school-1",
  "courseId": "course-1",
  "status": "CONFIRMED",
  "availableSeats": 0
}
~~~

**Yêu cầu:**

1. Phân tích actor, consumer, mục tiêu và acceptance criteria cho bốn hành trình.
2. Chỉ ra field nào client không được tự quyết định hoặc gửi làm nguồn tin cậy; giải thích vì sao.
3. Thiết kế các API capability cho list course, register, view enrollment và cancel.
4. Tách Request DTO, Application Input/Output, Domain Entity và Response DTO.
5. Viết controller chuyển actor đã xác thực và request DTO thành Use Case input.
6. Thiết kế error mapping cho invalid input, unauthenticated, forbidden, not found, course full, duplicate request và dependency unavailable.
7. Đề xuất idempotency semantics cho POST register; phân biệt idempotency key với unique business constraint.
8. Chọn cursor hay offset pagination cho lịch sử ghi danh; xác định stable ordering.
9. Thiết kế cách thêm một field response mà không làm client cũ hỏng; nêu một thay đổi cần version mới.
10. Viết unit test Application, HTTP adapter test và database integration test cho race/tenant isolation.
11. Đánh giá có cần BFF riêng cho web/mobile không; chỉ ra logic nào vẫn phải nằm trong Use Case/Domain.

**Gợi ý tự đánh giá:** API phải diễn đạt nhu cầu của consumer; learnerId, tenantId, status và availableSeats không được tin từ form như nguồn quyết định. Use Case thực thi chính sách; controller chỉ chuyển đổi giao thức; presenter kiểm soát response. Unit test bằng fake không thay cho integration test về constraint và concurrency.

## 20. Tổng kết

**Thiết kế API từ nhu cầu khách hàng** bắt đầu bằng actor, công việc, điều kiện chấp nhận và dữ liệu được phép. Những nhu cầu đó được ánh xạ vào các Application capabilities; HTTP/GraphQL/UI adapter chỉ chuyển đổi giao thức và representation. Request DTO, Application input/output, Domain Entity và Response DTO có ranh giới riêng để thay đổi public contract mà không làm chính sách nghiệp vụ phụ thuộc framework hoặc schema lưu trữ.

Một API bền vững có resource và operation dễ hiểu, authorization theo actor/tenant, error semantics rõ, pagination/idempotency/concurrency phù hợp và quy trình versioning được công bố. Kiểm thử cần đi qua từng ranh giới: unit test bảo vệ chính sách, adapter/contract test bảo vệ giao thức, integration test bảo vệ dữ liệu và concurrency. Nhờ vậy, nhiều giao diện và consumer có thể sử dụng cùng năng lực ứng dụng mà vẫn giữ **Dependency Rule** và tính nhất quán của nghiệp vụ.
