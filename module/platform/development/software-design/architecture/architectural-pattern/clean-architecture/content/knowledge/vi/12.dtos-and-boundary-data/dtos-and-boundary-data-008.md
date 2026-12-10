# Tiến hóa hợp đồng dữ liệu và đánh giá chi phí của việc sao chép model

## 1. Tại sao một thay đổi JSON nhỏ có thể làm đổi cả hệ thống?

Trong Clean Architecture, **chính sách nghiệp vụ** ở entity và use case cần độc lập với giao diện, database và framework theo **Dependency Rule**. Nhưng dữ liệu luôn đi qua các ranh giới: JSON từ client, input command vào use case, entity trong domain, bản ghi ORM/SQL, output của application và response cho từng API.

Một quyết định ban đầu có vẻ tiết kiệm là dùng **một class `Course` duy nhất** cho tất cả các nơi: ORM trả về `Course`, controller serialize `Course`, UI hiển thị `Course`. Khi đổi schema DB, cần thêm trường nội bộ hoặc thay tên JSON, cả ba nơi có thể bị ảnh hưởng. Đặc biệt, trường không dành cho client như `internalNote` hoặc `costPrice` có nguy cơ bị lộ nếu serialize nguyên object.

Ngược lại, tách `DatabaseCourseRow`, `Course`, `CourseOfferOutput`, `CourseOfferV1Response` và `CourseOfferV2Response` tạo ra nhiều cấu trúc gần giống nhau. Chúng cần **mapper, test, tài liệu và cập nhật khi hợp đồng đổi**. Vì vậy câu hỏi thiết kế không phải “càng nhiều DTO càng sạch”, mà là:

> Ở ranh giới nào việc sao chép/chuyển đổi model tạo ra **giá trị cô lập thay đổi**, và ở ranh giới nào nó chỉ nhân đôi cùng một ý nghĩa mà không giảm rủi ro?

Bài học này tập trung vào **tiến hóa hợp đồng dữ liệu** cùng **chi phí bảo trì và runtime của việc tạo nhiều model**, trong bối cảnh thiết kế entity, use case, boundary, adapter và composition root của Clean Architecture.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **entity/value object**, **input/output DTO**, **persistence model**, **transport contract** và **event schema**.
- Quyết định ai sở hữu schema ở từng boundary, đâu là thay đổi tương thích và đâu là thay đổi phá vỡ hợp đồng.
- Áp dụng tiến trình **expand → migrate → contract** để chuyển API v1 sang v2 mà không bắt client cập nhật đồng thời.
- Thiết kế mapper giữ nguyên ngữ nghĩa về tiền, ngày giờ, null, enum và dữ liệu nhạy cảm.
- Đánh giá định tính, định lượng và bằng kiểm thử chi phí **copy model** so với nguy cơ coupling.
- Viết unit test cho use case, mapper, adapter và contract để phát hiện lỗi tiến hóa dữ liệu.

## 2. DTO và các loại model: cùng trường dữ liệu chưa chắc cùng trách nhiệm

**Data Transfer Object (DTO)** là cấu trúc dùng để vận chuyển dữ liệu qua một ranh giới. DTO thường không chứa hành vi nghiệp vụ; ý nghĩa của nó phụ thuộc vào **ranh giới nào** và **ai sở hữu hợp đồng**. Một `record`/interface đơn giản không tự trở thành DTO “chuẩn Clean Architecture” chỉ nhờ tên đuôi `Dto`.

| Kiểu dữ liệu | Chủ sở hữu hợp lý | Lý do thay đổi | Không nên chứa |
| --- | --- | --- | --- |
| **Domain entity/value object** | Domain/core | Bất biến, hành vi, khái niệm và quy tắc nghiệp vụ | HTTP status, JSON field, ORM annotation nếu yêu cầu core độc lập hạ tầng |
| **Input command/request model** | Application/use case | Thao tác nghiệp vụ yêu cầu dữ kiện mới | `Express.Request`, `HttpServletRequest`, kiểu SDK transport |
| **Output DTO/response model của use case** | Application/use case | Kết quả nghiệp vụ cần công bố cho caller | CSS, locale, response headers, SQL row |
| **Persistence row/ORM model** | Persistence adapter | Cột, index, liên kết và cách lưu trữ | Quy tắc quyền hoặc quyết định nghiệp vụ bị chép lệch |
| **HTTP/GraphQL response schema** | API/interface adapter hoặc hợp đồng công bố | Phiên bản public API và nhu cầu client | Tự động lộ mọi thuộc tính entity |
| **Integration event/message schema** | Hợp đồng tích hợp có owner rõ ràng | Tương thích với consumer và vòng đời sự kiện | Tham chiếu object mutable của tiến trình hiện tại |

**Hai model có hình dạng giống nhau không nhất thiết là trùng lặp vô ích.** Chúng có thể mang **mức độ ổn định và quyền sở hữu khác nhau**. Ví dụ, `courseId` của domain có thể là Value Object, `course_id` trong JSON là string, còn `course_id` trong database là cột UUID hoặc VARCHAR.

Ngược lại, nếu hai package do **cùng một nhóm sở hữu**, luôn thay đổi cùng nhau, không có nhu cầu phiên bản hay mapping riêng, việc tạo hai kiểu gần như bằng nhau có thể chỉ thêm chi phí. Phải phân biệt **đổi representation** với **đổi ý nghĩa nghiệp vụ**.

## 3. Ranh giới dữ liệu và hướng phụ thuộc

~~~mermaid
flowchart LR
    Client["HTTP client"] --> Http["HTTP adapter<br/>V1/V2 DTO + mapper"]
    Http -->|"GetOfferCommand"| UC["GetCourseOffer use case<br/>Application"]
    UC --> Domain["Course / Money<br/>Domain policy"]
    UC -->|"CourseOfferOutput"| Http
    UC --> Port["CourseReader port<br/>Application/core sở hữu"]
    Adapter["SQL adapter<br/>Row mapper"] -.->|"implements"| Port
    Adapter --> DB[("Database")]
    Root["Composition root"] -.-> UC
    Root -.-> Adapter
    Root -.-> Http
~~~

Trong sơ đồ:

1. Client giao tiếp qua **API contract**. HTTP adapter parse input và tạo command của use case.
2. Use case dùng **port do phía ứng dụng sở hữu** để đọc Course rồi áp dụng chính sách.
3. Persistence adapter chuyển database row thành entity. Entity không cần biết tên cột.
4. Use case tạo **CourseOfferOutput** trung lập giao thức.
5. HTTP adapter tạo response v1 hoặc v2 từ cùng output, không buộc core biết phiên bản URL hay JSON.

**Hướng dữ liệu khi chạy và hướng import mã nguồn không phải cùng một thứ.** Dữ liệu có thể đi từ SQL qua adapter vào core rồi ra HTTP; Dependency Rule vẫn đúng nếu mã core không import adapter, ORM hoặc API schema ở vòng ngoài.

### Ba chỗ dễ nhầm

- **Input DTO khác HTTP request:** `GetOfferCommand` chỉ cần `courseId`; `req.params`, headers và principal thuộc adapter.
- **Output DTO không phải entity:** use case có thể chỉ công bố học phí và số chỗ; không công bố trạng thái nội bộ, ghi chú vận hành hoặc trường tính giá vốn.
- **V1/V2 response không phải hai domain:** thay tên trường, đơn vị biểu diễn hoặc cách nhóm dữ liệu ngoài API **không tự tạo một quy tắc nghiệp vụ mới**.

## 4. Tình huống xuyên suốt: API xem học phí của khóa học

Giả sử endpoint v1 đã được các ứng dụng học viên dùng:

~~~http
GET /v1/courses/CLEAN-101/offer
~~~

Response minh họa:

~~~json
{
  "course_id": "CLEAN-101",
  "title": "Clean Architecture",
  "price_vnd": "125000",
  "seats_left": 12
}
~~~

Vì cần hỗ trợ nhiều loại tiền ở phần trình bày và nhóm dữ kiện rõ hơn, sản phẩm bổ sung **API v2**:

~~~http
GET /v2/courses/CLEAN-101/offer
~~~

~~~json
{
  "course_id": "CLEAN-101",
  "title": "Clean Architecture",
  "price": {
    "amount_minor": "125000",
    "currency": "VND"
  },
  "availability": {
    "remaining": 12,
    "state": "available"
  }
}
~~~

Ở đây v2 đổi **hình thức biểu diễn API**, không thay chính sách giá của domain: ví dụ vẫn chỉ có tiền VND, số nguyên đồng. Việc dùng field `currency` **không có nghĩa domain đã tự hỗ trợ quy đổi nhiều loại tiền**. Khi nghiệp vụ thực sự cho phép giao dịch với nhiều currency, cần thay đổi model/chính sách và adapter một cách có chủ đích.

Yêu cầu thay đổi:

- Client cũ vẫn gọi v1 và nhận `price_vnd`, `seats_left`.
- Client mới gọi v2 và nhận `price`, `availability`.
- Cả hai đều dùng **cùng một use case**, cùng dữ liệu nguồn và cùng bất biến nghiệp vụ.
- Không thêm `v1PriceVnd` hoặc `v2PriceObject` vào entity chỉ để làm vừa lòng giao diện.
- Không lộ `internalNote` hay dữ liệu vận hành của khóa học.

## 5. Domain và use case: giữ hợp đồng ổn định tại vòng trong

Đoạn mã sau dùng **TypeScript** minh họa. `bigint` biểu diễn số nguyên đồng VND, tránh mất chính xác khi số lớn; nó là kiểu của **runtime/application**, không phải kiểu JSON. Adapter phải chủ động chuyển sang chuỗi thập phân khi trả API.

File minh họa **src/core/get-course-offer.ts**:

~~~ts
export type Course = Readonly<{
  id: string;
  title: string;
  tuitionVnd: bigint;
  capacity: number;
  confirmedCount: number;
  status: "draft" | "published";
  internalNote: string | null; // Không xuất ra public API.
}>;

export interface CourseReader {
  findById(id: string): Promise<Course | null>;
}

export type GetOfferCommand = Readonly<{ courseId: string }>;

// Hợp đồng output của application: không phụ thuộc HTTP v1/v2.
export type CourseOfferOutput = Readonly<{
  courseId: string;
  title: string;
  tuitionVnd: bigint;
  seatsRemaining: number;
}>;

export class InvalidCourseStateError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export function toOfferSnapshot(course: Course): CourseOfferOutput {
  if (course.tuitionVnd < 0n) {
    throw new InvalidCourseStateError("NEGATIVE_TUITION");
  }
  if (
    !Number.isSafeInteger(course.capacity) ||
    !Number.isSafeInteger(course.confirmedCount) ||
    course.capacity < 0 ||
    course.confirmedCount < 0 ||
    course.confirmedCount > course.capacity
  ) {
    throw new InvalidCourseStateError("INVALID_SEAT_COUNT");
  }
  return {
    courseId: course.id,
    title: course.title,
    tuitionVnd: course.tuitionVnd,
    seatsRemaining: course.capacity - course.confirmedCount,
  };
}

export class GetCourseOffer {
  constructor(private readonly courses: CourseReader) {}

  async execute(
    command: GetOfferCommand,
  ): Promise<CourseOfferOutput | null> {
    const courseId = command.courseId.trim();
    if (!courseId) {
      throw new InvalidCourseStateError("INVALID_COURSE_ID");
    }
    const course = await this.courses.findById(courseId);

    // Không công bố khóa học chưa phát hành.
    if (!course || course.status !== "published") {
      return null;
    }
    return toOfferSnapshot(course);
  }
}
~~~

Lý do tách **CourseOfferOutput** khỏi **Course**:

- Output chỉ chứa dữ liệu cần để hiển thị báo giá, loại bỏ `internalNote`.
- Entity chứa `status` để thực thi quy tắc công bố; output không cần cho client biết trạng thái nội bộ khi chỉ các khóa published được hiển thị.
- Use case có thể thêm quy tắc quyền xem mà không đưa mã HTTP 403/404 vào core.
- API v1/v2 có thể phát triển độc lập mà không sửa chữ ký `CourseReader` hoặc domain entity.

Ở ví dụ này, `null` nghĩa **không có khóa học công khai để trả** (không tồn tại hoặc là bản nháp). Database timeout **không được** đổi thành `null`, vì điều đó sẽ che giấu một lỗi hạ tầng thành kết quả nghiệp vụ “không tìm thấy”.

**Giới hạn:** việc đếm `confirmedCount` cho một màn hình có thể dùng read model theo nhu cầu. Nếu dữ liệu số chỗ được dùng để **cam kết giữ chỗ**, use case ghi danh phải có kiểm soát cạnh tranh/transaction riêng. Một DTO số chỗ hiển thị không tự bảo đảm còn chỗ khi người dùng bấm đăng ký.

## 6. Persistence adapter: từ database row thành model miền

Giả sử hệ thống đang dùng bảng có các cột mang tên kỹ thuật:

~~~text
course_id, display_name, tuition_vnd_minor,
seat_capacity, confirmed_enrollments, publication_state, staff_note
~~~

Các cột này không được trở thành một phần của `CourseReader` do core sở hữu. File minh họa **src/adapters/persistence/sql-course-reader.ts**:

~~~ts
import type {
  Course,
  CourseReader,
} from "../../core/get-course-offer";

type CourseRow = Readonly<{
  course_id: string;
  display_name: string;
  tuition_vnd_minor: string; // DECIMAL/BIGINT chuyển thành chuỗi.
  seat_capacity: number;
  confirmed_enrollments: number;
  publication_state: string;
  staff_note: string | null;
}>;

// Driver cụ thể sẽ triển khai API này ở tầng infrastructure.
export interface CourseRowClient {
  fetchCourseRow(id: string): Promise<CourseRow | null>;
}

function rowToDomain(row: CourseRow): Course {
  if (!/^(0|[1-9][0-9]*)$/.test(row.tuition_vnd_minor)) {
    throw new Error("INVALID_DB_TUITION");
  }
  if (
    row.publication_state !== "D" &&
    row.publication_state !== "P"
  ) {
    throw new Error("UNKNOWN_DB_PUBLICATION_STATE");
  }
  return {
    id: row.course_id,
    title: row.display_name,
    tuitionVnd: BigInt(row.tuition_vnd_minor),
    capacity: row.seat_capacity,
    confirmedCount: row.confirmed_enrollments,
    status: row.publication_state === "P" ? "published" : "draft",
    internalNote: row.staff_note,
  };
}

export class SqlCourseReader implements CourseReader {
  constructor(private readonly db: CourseRowClient) {}

  async findById(id: string): Promise<Course | null> {
    const row = await this.db.fetchCourseRow(id);
    return row ? rowToDomain(row) : null;
  }
}
~~~

Mapper `rowToDomain` là nơi chuyển **`snake_case` → tên trường miền**, trạng thái `"P"/"D"` → enum domain và chuỗi tiền → `bigint`. Nó **từ chối trạng thái lạ**, thay vì đoán đó là bản nháp hoặc cho phép public tùy tiện. Những bất biến sâu hơn được `toOfferSnapshot` bảo vệ trong core.

**Chú ý về tính đúng:** `CourseRow` trong ví dụ mô tả dữ liệu đã đọc từ database qua client. Ở hệ thống thật, dữ liệu trả về từ driver vẫn cần được kiểm chứng tại ranh giới; annotation TypeScript không phải runtime validation. Nếu hệ lưu trữ cho phép `NULL` hoặc số vượt giới hạn an toàn, mapper phải kiểm tra và xử lý theo hợp đồng, không ép kiểu một cách mù quáng.

## 7. HTTP adapter sở hữu response contract v1/v2

File minh họa **src/adapters/http/course-offer-contracts.ts**:

~~~ts
import type { CourseOfferOutput } from
  "../../core/get-course-offer";

export type CourseOfferV1Response = Readonly<{
  course_id: string;
  title: string;
  price_vnd: string;
  seats_left: number;
}>;

export type CourseOfferV2Response = Readonly<{
  course_id: string;
  title: string;
  price: Readonly<{
    amount_minor: string;
    currency: "VND";
  }>;
  availability: Readonly<{
    remaining: number;
    state: "available" | "full";
  }>;
}>;

// Cùng output nghiệp vụ, hai schema JSON độc lập phiên bản.
export function toV1Response(
  offer: CourseOfferOutput,
): CourseOfferV1Response {
  return {
    course_id: offer.courseId,
    title: offer.title,
    price_vnd: offer.tuitionVnd.toString(),
    seats_left: offer.seatsRemaining,
  };
}

export function toV2Response(
  offer: CourseOfferOutput,
): CourseOfferV2Response {
  return {
    course_id: offer.courseId,
    title: offer.title,
    price: {
      amount_minor: offer.tuitionVnd.toString(),
      currency: "VND",
    },
    availability: {
      remaining: offer.seatsRemaining,
      state: offer.seatsRemaining > 0 ? "available" : "full",
    },
  };
}
~~~

Đổi **`price_vnd` thành `price.amount_minor`** là thay đổi breaking nếu thực hiện ngay trên endpoint v1 mà client cũ chỉ đọc `price_vnd`. Ở đây ta dùng **hai contract song song** trong cùng một giai đoạn để cho client có thời gian cập nhật.

Lưu ý phân biệt:

- `tuitionVnd: bigint` là **kiểu output trong tiến trình**. Đây không phải dữ liệu JSON serializable trực tiếp.
- `price_vnd: string` và `price.amount_minor: string` là **wire representation** có định nghĩa rõ: chuỗi số nguyên không âm, đơn vị đồng VND ở ví dụ.
- `availability.state` là biểu diễn thân thiện cho client, suy ra từ `seatsRemaining`. Nó **không phải kết luận cho phép đăng ký** nếu còn những quy tắc về quyền học viên, thời gian mở lớp hoặc giữ chỗ.
- Đừng serialize thẳng `Course` qua `JSON.stringify`, vì `bigint` không được hỗ trợ trực tiếp và các trường nội bộ có thể bị lộ.

### 7.1. Controller lựa chọn mapper, không thay chính sách

File minh họa **src/adapters/http/course-offer-controller.ts**:

~~~ts
import { GetCourseOffer } from "../../core/get-course-offer";
import {
  toV1Response,
  toV2Response,
  type CourseOfferV1Response,
  type CourseOfferV2Response,
} from "./course-offer-contracts";

type ApiVersion = "v1" | "v2";
type ApiBody =
  | CourseOfferV1Response
  | CourseOfferV2Response
  | Readonly<{ error: string }>;

export type HttpResult = Readonly<{
  status: number;
  body: ApiBody;
}>;

export class CourseOfferHttpController {
  constructor(private readonly useCase: GetCourseOffer) {}

  async handle(
    version: ApiVersion,
    rawCourseId: string | undefined,
  ): Promise<HttpResult> {
    const courseId = rawCourseId?.trim();
    if (!courseId) {
      return {
        status: 400,
        body: { error: "MISSING_COURSE_ID" },
      };
    }

    const offer = await this.useCase.execute({ courseId });
    if (!offer) {
      return { status: 404, body: { error: "COURSE_NOT_FOUND" } };
    }

    return {
      status: 200,
      body: version === "v1"
        ? toV1Response(offer)
        : toV2Response(offer),
    };
  }
}
~~~

Route registration ở composition root có thể trỏ `GET /v1/courses/:id/offer` và `GET /v2/courses/:id/offer` đến cùng controller với tham số version tương ứng. Controller không xử lý transaction hay truy cập ORM. Lỗi hạ tầng ngoài dự kiến cần middleware/bộ xử lý lỗi ở ranh giới ngoài ghi log và chuyển thành phản hồi 5xx an toàn; **không** tự biến timeout thành 404.

## 8. Thay đổi hợp đồng nào an toàn, thay đổi nào có thể phá vỡ client?

Một thay đổi được gọi là **tương thích** nếu những client hợp lệ đang hoạt động theo hợp đồng cũ vẫn hiểu và xử lý đúng kết quả sau thay đổi. Đánh giá tương thích phải xét **ngữ nghĩa và hành vi client**, không chỉ kiểm tra JSON còn parse được.

| Thay đổi | Đánh giá thực tế | Rủi ro |
| --- | --- | --- |
| Thêm field response mới **tùy chọn** | Thường tương thích nếu client cho phép bỏ qua field lạ | Client có validator nghiêm ngặt có thể từ chối |
| Thêm field **bắt buộc** vào request | Thường breaking | Client cũ không gửi field đó |
| Đổi tên hoặc xóa `price_vnd` | Breaking với client đọc tên cũ | Truy cập field cũ trả undefined hoặc lỗi |
| Đổi `price_vnd` từ string sang number | Có thể breaking | Kiểu dữ liệu, độ chính xác và validation thay đổi |
| Đổi đơn vị tiền từ đồng sang nghìn đồng nhưng giữ tên field | **Breaking về ngữ nghĩa** dù schema giữ nguyên | Client tính/hiển thị tiền sai |
| Thêm giá trị mới vào enum response | Có thể breaking với client xử lý exhaustive | Switch không có nhánh dự phòng |
| Đổi `null` thành thiếu field hoặc ngược lại | Có thể breaking | Phân biệt “chưa biết”, “không có” và “không gửi” |
| Thêm status code hoặc error code mới | Cần đánh giá với consumer | Client retry/hiển thị sai nếu giả định danh sách đóng |
| Đổi timezone hoặc timestamp format | Có thể breaking | Sai ngày hết hạn, sai diễn giải offset |
| Chuyển pagination offset sang cursor | Thường breaking ở request/response | Client cũ không biết cách lấy trang kế |
| Thêm cột riêng trong database | Thường chỉ ảnh hưởng persistence adapter | Không cần đổi public API nếu ownership tách đúng |

Không thể phân loại tuyệt đối chỉ dựa vào thao tác “thêm trường” hoặc “đổi tên”: một consumer có thể dùng **strict schema**, hoặc một trường “tùy chọn” thực tế lại mang nghĩa bắt buộc đối với một luồng nghiệp vụ. Vì vậy cần **contract test và thông tin consumer thực**.

### 8.1. Tiến hóa input request khác output response

Đối với **request**, nếu thêm trường mới và đặt default, client cũ có thể tiếp tục gọi; nhưng default phải hợp lệ theo nghiệp vụ, không được chọn bừa. Đối với **response**, một trường mới thường ít rủi ro nếu client không coi schema là tập đóng. Với **event**, consumer cũ có thể xử lý lại thông điệp hoặc nhận muộn hơn; chính sách versioning và độ dài giai đoạn tương thích có thể khác HTTP.

**Không nhầm “có thể parse” với “dùng được an toàn”**. Ví dụ v1 và v2 đều dùng chuỗi `"125000"`, nhưng nếu một phiên bản hiểu giá trị là **đồng**, phiên bản kia hiểu là **xu**, các hệ sẽ tính tiền sai dù kiểu JSON không thay đổi.

## 9. Kế hoạch triển khai: expand → migrate → contract

Khi cần thay public API hoặc schema được nhiều thành phần sử dụng, tránh cập nhật đồng loạt và hy vọng client/server phát hành cùng thời điểm.

~~~mermaid
sequenceDiagram
    participant Team as API provider
    participant Old as Client v1
    participant New as Client v2
    Team->>Team: Expand: thêm schema & mapper v2
    Old->>Team: GET /v1/... (vẫn hoạt động)
    New->>Team: GET /v2/...
    Team-->>Old: V1 response
    Team-->>New: V2 response
    Note over Old,New: Migrate: triển khai client mới theo từng nhóm
    Team->>Team: Theo dõi traffic / lỗi / phiên bản còn dùng
    Team->>Team: Contract: dừng v1 theo chính sách đã công bố
~~~

### Giai đoạn 1 — Expand (mở rộng tương thích)

- Giữ endpoint và response v1 hoạt động.
- Thêm response DTO v2 và mapper `toV2Response`, dùng **cùng use case output**.
- Viết test cho cả hai phiên bản; xác nhận dữ liệu tiền không bị thay đơn vị hoặc mất chính xác.
- Nếu cùng phát triển database, có thể thêm cột mới tùy chọn hoặc cấu trúc mới mà reader cũ vẫn đọc được; chưa xóa cột cũ.

### Giai đoạn 2 — Migrate (chuyển dần consumer)

- Phát hành client mới dùng v2, có khả năng xử lý error code, kiểu field và trạng thái mới.
- Theo dõi tỷ lệ gọi v1/v2, lỗi parse, lỗi 4xx/5xx liên quan chuyển đổi và consumer không được quản lý trực tiếp.
- Nếu thay database schema, dùng backfill và **dual-read/dual-write có thời hạn** khi thật sự cần; tránh chạy hai nguồn dữ liệu không có quy tắc xác định nguồn thẩm quyền.
- Với event, cân nhắc phát hai schema có version hoặc event envelope có version theo hợp đồng; consumer xác nhận tương thích trước khi bỏ schema cũ.

### Giai đoạn 3 — Contract (thu hẹp sau khi đã an toàn)

- Chỉ xóa v1 khi hết thời hạn hỗ trợ đã công bố, theo chính sách hợp đồng và bằng chứng client đã di chuyển hoặc có ngoại lệ được giải quyết.
- Xóa mapper, DTO và route v1 cùng test tương ứng khi không còn được hỗ trợ.
- Nếu dữ liệu đã được migrate, xóa cột cũ theo quy trình database an toàn sau khi không còn reader/writer cũ.

**Không xóa một field ngay sau khi “code mới chạy thành công”**: nhiều mobile client cập nhật trễ, consumer bên thứ ba hoặc worker đang chạy phiên bản cũ có thể còn hoạt động. Thời gian tương thích phải dựa trên thực tế triển khai, không phải khoảng thời gian giả định.

### Quyền sở hữu phiên bản

API provider sở hữu **hợp đồng public** và lịch hỗ trợ; consumer cung cấp nhu cầu tương thích và contract tests. Database adapter sở hữu ánh xạ giữa schema lưu trữ với core. Chính sách nghiệp vụ chỉ thay đổi khi **ý nghĩa nghiệp vụ** thay đổi, không phải khi một client thích tên field khác.

## 10. Chi phí của sao chép model: cần nhìn cả ba loại

Việc tạo thêm DTO/mapper tạo ra chi phí thực, nhưng **không phải mọi chi phí đều nằm ở CPU**.

### 10.1. Chi phí phát triển và bảo trì

Một yêu cầu như thêm `validUntil` vào hợp đồng có thể đòi cập nhật nhiều vị trí:

- Domain/value object nếu khái niệm đó thuộc nghiệp vụ.
- Use case command/output khi tác vụ cần công bố dữ kiện mới.
- Persistence mapper nếu dữ liệu lưu trữ thay đổi.
- HTTP v1/v2 mapper nếu hợp đồng cho phép công bố field.
- Serialization schema, tài liệu OpenAPI/AsyncAPI, validation và test.

Tuy nhiên, việc phải sửa **đúng những boundary chịu tác động** là có chủ đích. Ví dụ thêm `staff_note` vào database **không nên** buộc đổi public API. Một mapping rõ ràng giúp phát hiện nơi cần xác nhận quyền công bố dữ liệu; dùng chung một model có thể khiến chi phí thay đổi **bị che giấu** và phát sinh sau khi triển khai.

### 10.2. Chi phí runtime: phân biệt shallow copy, mapping và serialization

| Hành động | Tính chất chi phí | Ví dụ |
| --- | --- | --- |
| Gán lại tham chiếu object | Thường không sao chép toàn bộ dữ liệu | `const b = a` |
| Spread/shallow copy | Tạo object mới, sao chép các thuộc tính ở một mức; object lồng vẫn dùng tham chiếu | `const dto = { ...row }` |
| Mapping có chọn lọc | Tạo object mới và chuyển đổi các field được chọn | `tuitionVnd.toString()` |
| Deep copy | Có thể cấp phát nhiều object và duyệt các cấu trúc lồng nhau | Sao chép cây lớn, array hàng nghìn phần tử |
| Serialization/deserialization | Duyệt dữ liệu để chuyển sang JSON/bytes và khôi phục | HTTP, message broker, cache |
| Truyền qua mạng/database | Có độ trễ, I/O và độ lớn payload riêng | Query SQL, REST response |

Đừng nói “4 DTO nghĩa là sao chép 4 lần toàn bộ byte” nếu code chỉ tạo vài object nhỏ với các primitive hoặc tham chiếu. Cũng không nên nói mapper “miễn phí”: với danh sách rất lớn, mapping từng item có thể tạo nhiều object và gây áp lực GC.

Một mô hình chi phí tư duy:

~~~text
Tổng thời gian một request
≈ parse input + đọc dữ liệu + tính chính sách
  + tổng thời gian các mapper + serialize output + I/O

Bộ nhớ sống tại một thời điểm
≈ các object nguồn còn giữ + các object trung gian còn giữ
  + output/payload được giữ đồng thời
~~~

Đây là **mô hình phân rã**, không phải phép tính benchmark. Để khẳng định mapper gây chậm cần đo trên dữ liệu và runtime thật: kích thước object, số bản ghi, tần suất request, CPU profile, allocation rate và GC pause. Cần phân biệt thời gian mapping với I/O mạng hoặc database thường chiếm ưu thế ở nhiều hệ.

### 10.3. Chi phí ghép chặt và rủi ro — thường khó nhìn thấy ngay

Nếu chia sẻ cùng một ORM entity xuyên HTTP và core:

- Đổi schema DB có thể kéo theo API contract.
- Mã ngoài biết cột nội bộ, việc refactor khó hơn.
- Field mới có thể bị serialize công khai vô tình.
- Unit test phải dựng ORM hoặc object theo shape của driver.
- Việc hỗ trợ v1/v2 có thể dẫn tới logic điều kiện version ngay trong entity.

Chi phí này **không tăng trực tiếp theo số object cấp phát**, mà tăng theo số phía bị ảnh hưởng mỗi lần sửa, rủi ro regression và công sức phối hợp giữa nhóm/consumer.

## 11. Đánh giá bằng ma trận lựa chọn, không bằng số lượng lớp

| Cách tổ chức | Khi có thể phù hợp | Lợi ích | Điểm phải trả giá |
| --- | --- | --- | --- |
| Một model chung cho domain và public API | Prototype nhỏ, không có dữ liệu nhạy cảm, hợp đồng thay đổi cùng nhau | Ít mapper và code | Coupling cao, khó tiến hóa độc lập |
| Domain model + một output DTO và một mapper | Use case cần biểu diễn ổn định, API đơn giản | Giữ chính sách khỏi UI, ít lớp | Mỗi lần đổi output cần sửa mapper |
| Domain + application output + contract v1/v2 | Public API có consumer phát hành lệch nhịp | Tương thích phiên bản, khoanh vùng thay đổi | Hai mapper/schema, thời hạn hỗ trợ và nhiều test |
| Domain + DTO riêng cho mỗi boundary/consumer | Nhiều bounded context, dữ liệu nhạy cảm, giao thức khác nhau | Ownership rõ, giảm lộ chi tiết | Nhiều chuyển đổi, dễ trùng quy tắc nếu tổ chức kém |
| Generated transport models + mapper vào domain | API/event schema công bố, codegen có quản lý | Giảm lỗi cú pháp schema, contract rõ | Không nên cho generated class chi phối domain |

### Khi nào nên sao chép model?

Nên ưu tiên **model riêng + explicit mapper** khi ít nhất một điều sau đúng:

1. Hai phía có **chủ sở hữu và chu kỳ thay đổi khác nhau**.
2. Hợp đồng public cần hỗ trợ **nhiều phiên bản** hoặc nhiều consumer.
3. Representation khác nhau về **tên, đơn vị, null, enum, ngày giờ, định dạng số**.
4. Có trường nhạy cảm hoặc dữ liệu nội bộ không được phép đi qua boundary.
5. Một phía do **framework/ORM/SDK sinh kiểu**, phía kia là mô hình nghiệp vụ cần ổn định.
6. Cần kiểm thử contract hoặc thay adapter mà không thay chính sách.

Có thể **không tạo thêm bản sao** nếu dữ liệu thực sự cùng ngữ nghĩa, cùng owner, không có ranh giới thay đổi độc lập và mapper chỉ là phép copy vô nghĩa. Thậm chí khi cần hai kiểu vì ranh giới package, chúng có thể tái sử dụng **kiểu giá trị nhỏ, bất biến và có owner rõ ràng**; tránh chia sẻ class hạ tầng để tiết kiệm vài dòng mapping.

### Tránh thiết kế quá tay

Một use case nhỏ chỉ trả `{courseId, eligible}` có thể dùng output DTO đó trực tiếp ở adapter nếu nó đã trung lập giao thức. Không cần chuỗi `CoreResponse → ApplicationResponse → TransportResponse → ApiPresenterResponse` nếu mọi bước chỉ đổi tên cùng một field mà không có khác biệt ownership, schema hay ý nghĩa.

Ngược lại, nếu hệ thống thật sự có HTTP v1, HTTP v2, integration event v3 và bảng SQL legacy thì việc tồn tại **nhiều model gần giống nhau** có thể là cái giá hợp lý để bảo vệ tính độc lập.

## 12. Kiểm thử use case và mapper qua từng phiên bản

Các ví dụ dưới đây dùng **Vitest** trong dự án TypeScript đã cài đặt và cấu hình phù hợp. Mục tiêu là tách test theo ranh giới; các đoạn minh họa không phải một repository có script build hoàn chỉnh.

### 12.1. Test chính sách output, không cần HTTP hay database thật

File minh họa **test/get-course-offer.test.ts**:

~~~ts
import { describe, expect, it } from "vitest";
import {
  GetCourseOffer,
  type Course,
  type CourseReader,
} from "../src/core/get-course-offer";

const course: Course = {
  id: "CLEAN-101",
  title: "Clean Architecture",
  tuitionVnd: 125_000n,
  capacity: 30,
  confirmedCount: 18,
  status: "published",
  internalNote: "Chỉ dành cho nhân viên vận hành",
};

function reader(value: Course | null): CourseReader {
  return {
    async findById(id) {
      return value?.id === id ? { ...value } : null;
    },
  };
}

describe("GetCourseOffer", () => {
  it("trả output DTO chỉ chứa dữ kiện công khai", async () => {
    const result = await new GetCourseOffer(reader(course))
      .execute({ courseId: "CLEAN-101" });

    expect(result).toEqual({
      courseId: "CLEAN-101",
      title: "Clean Architecture",
      tuitionVnd: 125_000n,
      seatsRemaining: 12,
    });
    expect(result).not.toHaveProperty("internalNote");
    expect(result).not.toHaveProperty("status");
  });

  it("không công bố bản nháp", async () => {
    const result = await new GetCourseOffer(
      reader({ ...course, status: "draft" }),
    ).execute({ courseId: "CLEAN-101" });
    expect(result).toBeNull();
  });

  it("không che giấu dữ liệu sức chứa sai", async () => {
    await expect(new GetCourseOffer(reader({
      ...course,
      confirmedCount: 31,
    })).execute({ courseId: "CLEAN-101" }))
      .rejects.toThrow("INVALID_SEAT_COUNT");
  });
});
~~~

Test này xác nhận use case **không xuất entity nguyên vẹn**. Khi API v1/v2 thay đổi cách biểu diễn, các test của use case vẫn giữ nguyên nếu chính sách và application output chưa thay đổi.

### 12.2. Test contract v1 và v2 riêng

File minh họa **test/course-offer-contracts.test.ts**:

~~~ts
import { describe, expect, it } from "vitest";
import {
  toV1Response,
  toV2Response,
} from "../src/adapters/http/course-offer-contracts";

const offer = {
  courseId: "CLEAN-101",
  title: "Clean Architecture",
  tuitionVnd: 125_000n,
  seatsRemaining: 12,
} as const;

describe("course offer API contracts", () => {
  it("giữ nguyên schema v1 cho client cũ", () => {
    expect(toV1Response(offer)).toEqual({
      course_id: "CLEAN-101",
      title: "Clean Architecture",
      price_vnd: "125000",
      seats_left: 12,
    });
  });

  it("tạo schema v2 từ cùng một output", () => {
    expect(toV2Response(offer)).toEqual({
      course_id: "CLEAN-101",
      title: "Clean Architecture",
      price: { amount_minor: "125000", currency: "VND" },
      availability: { remaining: 12, state: "available" },
    });
  });

  it("v2 phản ánh trạng thái hết chỗ", () => {
    expect(toV2Response({ ...offer, seatsRemaining: 0 })
      .availability.state).toBe("full");
  });

  it("chuỗi tiền không bị làm tròn về number", () => {
    const huge = 9_007_199_254_740_993n;
    expect(toV2Response({ ...offer, tuitionVnd: huge })
      .price.amount_minor).toBe("9007199254740993");
  });

  it("mỗi response đều là JSON serializable", () => {
    expect(() => JSON.stringify(toV1Response(offer))).not.toThrow();
    expect(() => JSON.stringify(toV2Response(offer))).not.toThrow();
  });
});
~~~

Khi đổi v2 sau này, test v1 là **hàng rào chống regression** trong thời gian v1 còn được hỗ trợ. Tuy nhiên, test so sánh object này chỉ kiểm tra mapper **do provider triển khai**, chưa chứng minh mọi consumer đang hiểu đúng schema; có thể bổ sung OpenAPI/schema validation hoặc consumer-driven contract tests.

### 12.3. Test persistence mapping và dữ liệu bất thường

File minh họa **test/sql-course-reader.test.ts**:

~~~ts
import { expect, it } from "vitest";
import {
  SqlCourseReader,
  type CourseRowClient,
} from "../src/adapters/persistence/sql-course-reader";

it("chuyển row legacy sang Course trung lập SQL", async () => {
  const db: CourseRowClient = {
    async fetchCourseRow(id) {
      expect(id).toBe("CLEAN-101");
      return {
        course_id: id,
        display_name: "Clean Architecture",
        tuition_vnd_minor: "125000",
        seat_capacity: 30,
        confirmed_enrollments: 18,
        publication_state: "P",
        staff_note: "private",
      };
    },
  };
  const course = await new SqlCourseReader(db).findById("CLEAN-101");

  expect(course).toMatchObject({
    id: "CLEAN-101",
    tuitionVnd: 125_000n,
    confirmedCount: 18,
    status: "published",
  });
});

it("không tự quy enum lạ về một trạng thái mặc định", async () => {
  const db: CourseRowClient = {
    async fetchCourseRow(id) {
      return {
        course_id: id,
        display_name: "Clean Architecture",
        tuition_vnd_minor: "125000",
        seat_capacity: 30,
        confirmed_enrollments: 18,
        publication_state: "ARCHIVED", // Chưa có mapping chính thức.
        staff_note: null,
      };
    },
  };
  await expect(new SqlCourseReader(db).findById("CLEAN-101"))
    .rejects.toThrow("UNKNOWN_DB_PUBLICATION_STATE");
});
~~~

Đó là **adapter unit test** với fake client. Để chứng minh câu truy vấn, kiểu dữ liệu của driver, schema, transaction hoặc quyền truy cập thật đúng, vẫn cần **integration test với database**.

### 12.4. Thêm contract test và khả năng phối hợp triển khai

Với API công khai hoặc tích hợp quan trọng, nên kiểm tra:

- **Schema response v1/v2:** required/optional fields, kiểu số/chuỗi, enum, null semantics.
- **Consumer contract:** các trường mà ứng dụng học viên thực sự cần, khả năng bỏ qua field mới và xử lý error code.
- **Serialization round-trip:** dữ liệu lớn, ký tự Unicode, timezone, decimal và ID không mất ý nghĩa.
- **Backwards compatibility test:** phiên bản client cũ đọc được provider mới theo thời hạn hỗ trợ.
- **Database migration test:** phiên bản app cũ/mới đọc ghi được trong giai đoạn expand/migrate.
- **Failure test:** payload sai schema không âm thầm thành dữ liệu hợp lệ; lỗi database khác với `not_found`.

Từ một nguồn schema công bố có thể sinh kiểu TypeScript cho transport để giảm sai tên trường. **Không để kiểu do OpenAPI/ORM sinh trở thành entity domain chỉ vì nó đã tồn tại**; vẫn có thể cần mapper giữ ngữ nghĩa và tránh coupling.

## 13. Những lỗi thường gặp khi copy/tiến hóa model

| Sai lầm | Hệ quả | Hướng điều chỉnh |
| --- | --- | --- |
| Serialize nguyên ORM entity | Lộ trường riêng tư, API phụ thuộc schema DB | Tạo output rõ ràng và mapper chỉ chọn field được phép |
| Để domain import `V2ApiResponse` | Đổi hợp đồng web làm core đổi theo | Application output trung lập và HTTP mapper ở ngoài |
| Giữ `price_vnd` nhưng thay nghĩa từ đồng sang nghìn đồng | Client tính tiền sai, lỗi khó phát hiện | Đặt tên/đơn vị/version rõ; kiểm thử ngữ nghĩa |
| Đổi string thành number khi truyền tiền lớn | Mất chính xác số nguyên | Decimal string hoặc representation có giới hạn chính xác được quy định |
| Đổi `null` thành `undefined`/field thiếu ngầm | Nhầm trạng thái chưa biết với không có | Quy định null/omitted/optional trong schema |
| Ép enum mới thành trạng thái cũ mặc định | Che giấu thay đổi nghiệp vụ, có thể công bố sai | Từ chối hoặc mapping có quyết định tương thích rõ |
| Chỉ đổi API schema, không đổi consumer test | Không phát hiện client cũ bị hỏng | Contract test v1/v2, kiểm tra consumer thực |
| Sinh thêm DTO ở mọi layer theo thói quen | Trùng code và logic mapping không cần thiết | Giữ DTO ở boundary có ownership/thay đổi độc lập |
| Dùng chung một kiểu cho hai bounded context vì các field giống nhau | Coupling và phụ thuộc ngữ nghĩa giữa các nhóm | Anti-corruption mapping sang kiểu do context sử dụng sở hữu |
| Copy toàn bộ entity lớn cho một response nhỏ | Cấp phát, serialize và rủi ro dữ liệu không cần thiết | Chọn field, dùng projection/pagination và đo hiệu năng |
| Xóa field v1 khi client mới vừa được phát hành | Client cũ, mobile/offline worker bị lỗi | Expand → migrate → contract, quan sát rollout |
| Dùng mapping để “chữa” invariant nghiệp vụ sai | Domain nhận trạng thái giả được che lỗi | Validator ở boundary và bất biến trong domain |

### 13.1. Không nhân đôi quy tắc nghiệp vụ trong mapper

Mapper chuyển `tuition_vnd_minor` thành `tuitionVnd`, nhưng **không nên tự giảm 10% học phí** chỉ vì UI cần hiển thị khuyến mãi. Nếu chính sách giá thay đổi, quy tắc ấy phải được xử lý trong entity/domain service/use case phù hợp, rồi mapper trình bày **kết quả đã được quyết định**.

Tương tự, nếu một field là số chỗ còn lại, việc tính từ `capacity - confirmedCount` có thể nằm ở domain/application như ví dụ, nhưng không nên chép phép tính ở mapper v1, mapper v2 và CLI presenter. Sự trùng lặp **quy tắc** nguy hiểm hơn sự trùng lặp vài dòng **chuyển đổi biểu diễn**.

### 13.2. Sự khác nhau giữa DTO immutable và object chỉ đọc trên TypeScript

`Readonly<T>` ở TypeScript **không tự tạo immutable runtime**. Nếu output chứa array hoặc object lồng, mapper có thể giữ chung tham chiếu rồi bị một consumer sửa dữ liệu ngoài ý muốn. Với snapshot cần ổn định, dùng value object bất biến, copy array khi tạo DTO, và tránh chuyển thẳng entity mutable ra adapter.

Đối với các response nhiều tầng, việc copy **theo nhu cầu ownership** quan trọng hơn việc deep clone mọi thứ. Deep clone đối tượng lớn không có yêu cầu bất biến rõ ràng vừa tốn chi phí vừa có thể làm mất ngữ nghĩa của `Date`, `Map`, `BigInt` hoặc class instance.

## 14. Bảng quyết định nhanh và checklist tái cấu trúc

Khi có một yêu cầu đổi dữ liệu, hỏi lần lượt:

1. **Ai sở hữu ngữ nghĩa?** Nếu thay đổi quy tắc giá hoặc điều kiện đăng ký, sửa chính sách domain/application. Nếu chỉ đổi tên field JSON, sửa adapter.
2. **Đây là ranh giới gì?** HTTP, event, database, giữa bounded context hay đơn thuần trong cùng module?
3. **Hai phía có thể phát hành lệch phiên bản không?** Nếu có, coi đó là hợp đồng versioned và có kế hoạch chuyển đổi.
4. **Có dữ liệu nào không được đi qua boundary?** Chỉ tạo output dựa trên allowlist cần thiết, không serialize object nội bộ.
5. **Mapper có làm đổi ý nghĩa không?** Kiểm tra tiền/đơn vị, enum, null, thời gian, pagination, phân quyền.
6. **Cần bao nhiêu model?** Giữ những model bảo vệ ownership, tránh bản sao chỉ khác tên lớp mà không khác nhiệm vụ.
7. **Giá của copy có đáng kể không?** Nếu nghi ngờ, đo latency, CPU, allocation và payload trên dữ liệu thật; tối ưu những điểm nóng thay vì bỏ boundary khắp hệ thống.
8. **Có kiểm thử tương thích không?** Schema/contract v1, v2; unit test mapping; integration test lưu trữ; smoke test rollout.
9. **Có kế hoạch gỡ hợp đồng cũ không?** Xác định owner, telemetry, thời hạn, consumer chưa di chuyển và rollback.

### Bài tập tình huống

**Tình huống A:** ORM thêm `internalCostVnd` để phục vụ kế toán. HTTP controller đang serialize trực tiếp ORM entity. Những rủi ro gì xuất hiện? Ranh giới nào nên bổ sung?

**Tình huống B:** Client cũ đọc `price_vnd: "125000"`; API mới muốn `price: {amount_minor:"125000",currency:"VND"}`. Bạn sẽ thay field tại v1 hay mở hợp đồng mới? Cần kiểm thử gì?

**Tình huống C:** Trong một module nội bộ, `CourseOfferOutput` và kiểu trả về cho CLI giống nhau hoàn toàn, cùng nhóm phát hành. Có bắt buộc sao chép thành hai class riêng không?

**Tình huống D:** Developer thấy mapper sử dụng 12% CPU ở một endpoint trả 100.000 bản ghi. Có nên cho endpoint trả thẳng domain entity không? Cần đo và cân nhắc điều gì?

**Tình huống E:** Cột DB `publication_state` có thêm giá trị `ARCHIVED`, nhưng mapper hiện tại coi mọi giá trị khác `P` là `draft`. Vì sao nguy hiểm và cần sửa theo nguyên tắc nào?

**Gợi ý:** (A) nguy cơ lộ dữ liệu và ghép API với persistence, cần output DTO/allowlist; (B) giữ v1 và thêm v2 cùng contract tests/rollout; (C) không nếu không có ranh giới thay đổi riêng; (D) đo allocation/serialization/I/O, tối ưu projection/stream/pagination trước khi xóa boundary; (E) trạng thái mới phải có chính sách mapping tường minh hoặc báo lỗi, không âm thầm biến nghĩa.

## 15. Kết luận

**DTO và dữ liệu biên** là công cụ bảo vệ ranh giới thay đổi, không phải mục tiêu tạo thật nhiều class. Một hợp đồng có thể tiến hóa an toàn khi xác định rõ **chủ sở hữu, ngữ nghĩa, schema, thời hạn tương thích** và cách chuyển từ phiên bản cũ sang mới. Trong Clean Architecture, domain và use case giữ kiểu dữ liệu biểu diễn chính sách, còn adapter thực hiện chuyển đổi với SQL, HTTP, SDK hoặc các bounded context khác.

Chi phí copy model cần đánh giá trên **hai mặt song song**: chi phí tạo/duy trì mapper và cấp phát/serialize ở runtime, so với chi phí coupling, mất tương thích, lộ dữ liệu hoặc thay đổi lan rộng. Lựa chọn tốt là **copy có chủ đích ở những boundary thật sự cần ổn định độc lập**, tái sử dụng hợp đồng khi ngữ nghĩa và ownership trùng nhau, kiểm thử phiên bản trước khi triển khai, và đo hiệu năng thay vì phỏng đoán. Nhờ đó hệ thống giữ được Dependency Rule mà vẫn đủ đơn giản để phát triển và tái cấu trúc lâu dài.
