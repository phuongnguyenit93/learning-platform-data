# Phân biệt nhu cầu đọc projection với nhu cầu tải mô hình miền để thay đổi

## 1. Một dữ liệu, hai nhu cầu rất khác nhau

Trong **Clean Architecture**, repository và gateway là các cơ chế truy cập dữ liệu hoặc dịch vụ bên ngoài thông qua **port do phía chính sách sở hữu**. Các adapter triển khai port bằng SQL, ORM, HTTP hoặc một công nghệ cụ thể. Nhờ **Dependency Rule**, entity và use case không cần biết dữ liệu được lưu hay lấy từ đâu.

Nhưng không phải thao tác nào cần truy cập dữ liệu cũng nên **tải một entity/aggregate đầy đủ**. Xét hai yêu cầu trên nền tảng học tập:

1. **Xem danh sách khóa học:** hiển thị tên, học phí và số chỗ còn lại của các khóa đã công bố. Người dùng không thay đổi trạng thái nghiệp vụ.
2. **Đổi sức chứa khóa học:** người quản lý giảm từ 30 xuống 25 chỗ. Hệ thống phải bảo đảm không giảm xuống dưới số chỗ đã được chấp nhận và không sửa một khóa học đã lưu trữ.

Yêu cầu thứ nhất thường cần một **read projection**: cấu trúc dữ liệu chỉ gồm các trường hữu ích cho màn hình/truy vấn. Yêu cầu thứ hai cần **mô hình miền** để thực hiện hành vi và bảo vệ bất biến trước khi lưu thay đổi.

Nếu dùng cùng một đường đi `load entity → gọi hàng loạt quan hệ → map sang DTO` cho mọi màn hình danh sách, hệ thống có thể đọc nhiều dữ liệu và cấp phát nhiều object không cần thiết. Nếu ngược lại dùng một DTO danh sách chỉ có `capacity`, `acceptedCount` để sửa trực tiếp database, ta có thể bỏ qua quy tắc nghiệp vụ hoặc làm mất cập nhật khi có nhiều thao tác đồng thời.

**Câu hỏi thiết kế trọng tâm:** use case này chỉ **quan sát một góc nhìn dữ liệu**, hay cần **ra quyết định thay đổi trạng thái được bảo vệ bằng bất biến**?

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **read projection**, **domain entity/aggregate**, **repository** và **gateway port**.
- Chọn kiểu dữ liệu trả về đúng với nhu cầu query hay command.
- Thiết kế cặp port đọc/ghi theo ngôn ngữ use case mà không lộ ORM hoặc SQL.
- Hiểu vì sao projection có thể được tối ưu bằng `SELECT`, `JOIN`, index, cache và pagination nhưng không dùng thay aggregate khi cập nhật nghiệp vụ.
- Bảo vệ thay đổi bằng domain invariant, transaction, unique constraint và **optimistic concurrency**.
- Kiểm thử độc lập quy tắc miền, read mapper và khả năng lưu an toàn khi concurrent requests.

## 2. Khái niệm nền tảng

| Khái niệm | Mục tiêu | Thường chứa | Không nên mặc định |
| --- | --- | --- | --- |
| **Read projection / read model** | Trả dữ liệu đúng góc nhìn của một truy vấn | Các field hiển thị, số tổng hợp, trạng thái đã ánh xạ | Có đầy đủ hành vi hay bất biến của aggregate |
| **Domain entity** | Biểu diễn một đối tượng có identity và vòng đời | Trạng thái, hành vi, quy tắc và định danh | Trùng với SQL row hoặc JSON response |
| **Aggregate** | Bảo vệ một nhóm bất biến trong ranh giới nhất quán | Aggregate root và trạng thái cần kiểm tra khi thay đổi | Cứ có nhiều table là một aggregate, hoặc một aggregate = một table |
| **Repository cho aggregate** | Tái dựng và lưu đối tượng miền theo identity/transaction | `findById`, `save` hoặc thao tác ghi có ngữ nghĩa | Phải trả ORM entity hoặc hỗ trợ mọi kiểu truy vấn báo cáo |
| **Query/read gateway** | Cung cấp dữ liệu được tối ưu cho một use case đọc | `listPublished`, `findSummary`, `search` | Phải tái dựng toàn bộ domain model |
| **Outbound gateway khác** | Dùng năng lực ngoài ứng dụng | Payment client, mail sender, pricing API | Mặc định là repository của database |

**Repository** thường là một abstraction mô phỏng tập hợp entity/aggregate theo identity. **Gateway** là tên tổng quát cho năng lực bên ngoài mà ứng dụng cần; một query port chuyên biệt cũng có thể được gọi là read repository. Tên gọi ít quan trọng hơn **hợp đồng, quyền sở hữu và bảo đảm hành vi**.

### 2.1. Projection không đồng nghĩa “dữ liệu không cần kiểm tra”

Projection vẫn cần bảo vệ các điều kiện của request và kết quả: chỉ cho phép nhìn khóa học đã công bố, chỉ trả dữ liệu thuộc tenant/người dùng được phép, không lộ ghi chú nội bộ, không chuyển tiền lớn sang số floating-point làm mất chính xác. Chỉ vì truy vấn là read-only **không có nghĩa không còn chính sách nghiệp vụ hoặc bảo mật**.

Điều khác biệt là projection **không được dùng như một aggregate có quyền thực hiện thay đổi trạng thái** nếu nó thiếu dữ kiện và hành vi bảo vệ bất biến.

## 3. CQS, CQRS và Clean Architecture liên hệ thế nào?

**Command–Query Separation (CQS)** phân biệt thao tác thay đổi trạng thái với thao tác quan sát:

- **Query** hỏi “trạng thái hiện tại/trang danh sách là gì?” và, theo hợp đồng thông thường, không gây thay đổi nghiệp vụ.
- **Command** yêu cầu “hãy đổi sức chứa/đăng ký khóa học”; kết quả phải tuân thủ invariant và được ghi nhận một cách an toàn.

**CQRS (Command Query Responsibility Segregation)** mở rộng tư tưởng này ở mức mô hình hoặc thành phần: read side và write side có thể dùng cấu trúc khác nhau. Nhưng **dùng projection cho query và aggregate cho command không buộc phải triển khai hai microservice hoặc hai database**.

~~~mermaid
flowchart TB
  Client["HTTP / CLI"]
  Client --> Query["BrowseCourses use case<br/>chỉ đọc"]
  Client --> Command["ChangeCapacity use case<br/>thay đổi nghiệp vụ"]

  subgraph Core["Application & Domain — vòng trong"]
    Query --> ReadPort["PublishedCourseCards port"]
    Command --> WritePort["CourseOfferingRepository port"]
    Command --> Domain["CourseOffering aggregate"]
  end

  subgraph Outer["Interface adapters & infrastructure — vòng ngoài"]
    ReadAdapter["SQL projection adapter"]
    WriteAdapter["SQL aggregate adapter"]
  end

  ReadAdapter -. "implements" .-> ReadPort
  WriteAdapter -. "implements" .-> WritePort
  ReadAdapter --> DB[("Cùng một database cũng được")]
  WriteAdapter --> DB
~~~

Ở runtime, use case gọi qua port đến adapter. Ở cấp import, **adapter phụ thuộc vào port ở vòng trong**, không có chuyện `CourseOffering` import ORM, framework hoặc SQL adapter.

Khi lượng đọc tăng, projection có thể được phục vụ từ replica/cache/read database riêng. Khi đó có thêm yêu cầu về **độ mới dữ liệu, event delivery, giám sát độ trễ và tương thích schema**; bản thân việc tạo DTO không tự động tạo một hệ CQRS phân tán.

## 4. Chọn đường đi theo trách nhiệm nghiệp vụ

| Câu hỏi | Đọc projection | Tải aggregate để thay đổi |
| --- | --- | --- |
| Mục tiêu | Trả nhanh dữ liệu cần hiển thị/tổng hợp | Ra quyết định và cập nhật trạng thái hợp lệ |
| Kiểu trả về | DTO/query result chuyên biệt | Entity/aggregate có hành vi miền |
| Các trường cần có | Chỉ trường cần cho màn hình hoặc báo cáo | Tất cả dữ kiện cần để bảo vệ invariant liên quan |
| Nơi áp dụng quy tắc | Use case đọc + query predicate/access policy | Entity/domain service + use case/transaction |
| Kỹ thuật SQL thường dùng | `SELECT` có projection, filter, sort, pagination, aggregate | Load theo identity, khóa/version, update có điều kiện |
| Tính nhất quán | Có thể chấp nhận trễ theo yêu cầu | Cần bảo đảm tại commit đối với bất biến |
| Thử nghiệm chính | Mapping, filter, phân quyền, thứ tự, độ mới và phân trang | Invariant, rollback, optimistic lock, cạnh tranh |
| Có nên lưu DTO lại? | **Không**, nếu DTO chỉ là góc nhìn đọc | Dùng hành vi của aggregate rồi lưu qua port phù hợp |

**Quy tắc nhanh:** nếu chỉ cần một danh sách `title + tuition + seatsRemaining`, đừng tải cả lịch sử ghi danh và aggregate graph. Nếu cần thay đổi `capacity`, đừng chỉ dựa vào DTO danh sách; cần biết ít nhất **trạng thái khóa học, số chỗ đã nhận và version** cùng mọi invariant liên quan.

## 5. Ví dụ xuyên suốt: danh sách khóa học và đổi sức chứa

Ta giả định sản phẩm có những quy tắc **minh họa**, không phải yêu cầu chung cho mọi nền tảng:

1. Khóa học có `courseId`, tên, học phí tính bằng **đồng VND nguyên** và trạng thái `draft/published/archived`.
2. Chỉ các khóa học `published` được xuất hiện trong danh sách công khai.
3. `0 <= acceptedCount <= capacity` phải đúng tại các điểm commit.
4. Không sửa sức chứa khóa học `archived`.
5. Sức chứa mới phải là số nguyên không âm và **không nhỏ hơn số chỗ đã nhận**.
6. Các cập nhật cạnh tranh lên khóa học không được ghi đè nhau; dùng **version** trên aggregate cùng kiểm soát ở database.

Trên màn hình công khai:

~~~json
[
  {
    "course_id": "CLEAN-101",
    "title": "Clean Architecture",
    "fee_vnd": "500000",
    "seats_remaining": 8
  }
]
~~~

Màn hình này không cần biết `status` vì truy vấn đã lọc published; không cần `version`, `acceptedCount` hay mọi entity `Enrollment`. Ngược lại, lệnh quản trị:

~~~http
PATCH /admin/courses/CLEAN-101/capacity
Content-Type: application/json

{ "capacity": 25 }
~~~

phải kiểm tra **quyền của người quản lý**, **trạng thái của CourseOffering**, **acceptedCount** và **version/concurrency**. Nó không được dùng kết quả của API danh sách làm “nguồn sự thật” để ghi thay đổi.

## 6. Query side: định nghĩa projection ở application

File minh họa **src/core/application/browse-courses.ts**:

~~~ts
// DTO chỉ phục vụ một góc nhìn đọc, không phải entity miền.
export type CourseCard = Readonly<{
  courseId: string;
  title: string;
  feeVnd: string;          // Chuỗi số nguyên đồng VND.
  seatsRemaining: number;
}>;

export type BrowseCoursesQuery = Readonly<{
  limit: number;
  afterCourseId: string | null;
}>;

// Outbound read port do phía use case sở hữu.
export interface PublishedCourseCards {
  listPublished(
    query: BrowseCoursesQuery,
  ): Promise<readonly CourseCard[]>;
}

export class InvalidCourseQueryError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export class BrowseCourses {
  constructor(private readonly cards: PublishedCourseCards) {}

  async execute(
    query: BrowseCoursesQuery,
  ): Promise<readonly CourseCard[]> {
    // Bảo vệ hợp đồng của use case; controller cũng có thể
    // kiểm tra format ở HTTP boundary trước khi gọi tới đây.
    if (
      !Number.isSafeInteger(query.limit) ||
      query.limit < 1 ||
      query.limit > 50
    ) {
      throw new InvalidCourseQueryError("INVALID_PAGE_SIZE");
    }
    if (
      query.afterCourseId !== null &&
      !query.afterCourseId.trim()
    ) {
      throw new InvalidCourseQueryError("INVALID_CURSOR");
    }
    return this.cards.listPublished(query);
  }
}
~~~

Đây là kiểu read port có mục tiêu rõ ràng: `listPublished` có **hợp đồng chỉ trả những khóa công khai**. Nó không có `save`, `delete` hoặc `getAggregate`.

**Điểm cần chú ý:**

- `CourseCard` là kiểu của application boundary, không phải class do ORM sinh.
- Tiền được biểu diễn bằng chuỗi số nguyên để tránh mất chính xác qua giao thức; trong domain tính toán tiền có thể dùng `bigint`/Money Value Object.
- `afterCourseId` giúp ví dụ dùng **keyset pagination** có thứ tự ổn định theo ID; adapter phải dùng query parameter đã bind, không nối chuỗi SQL.
- Giới hạn 50 item giảm nguy cơ trả response khổng lồ. Giá trị giới hạn cần phù hợp nhu cầu sản phẩm.
- Nếu ứng dụng đa tenant hoặc có quyền truy cập cá nhân, port phải nhận context đáng tin cậy và adapter thực thi bộ lọc tương ứng; không đọc toàn bộ rồi chỉ ẩn ở UI.

### 6.1. Adapter SQL chỉ chọn các field cần thiết

File minh họa **src/adapters/persistence/sql-published-course-cards.ts**:

~~~ts
import type {
  BrowseCoursesQuery,
  CourseCard,
  PublishedCourseCards,
} from "../../core/application/browse-courses";

// Row phục vụ truy vấn này, không phải ORM entity đầy đủ.
type CourseCardRow = Readonly<{
  course_id: string;
  title: string;
  tuition_vnd_minor: string;
  seats_remaining: number;
}>;

export interface CourseCardSqlClient {
  selectPublishedCards(
    query: BrowseCoursesQuery,
  ): Promise<readonly CourseCardRow[]>;
}

function toCourseCard(row: CourseCardRow): CourseCard {
  if (!/^(0|[1-9][0-9]*)$/.test(row.tuition_vnd_minor)) {
    throw new Error("INVALID_COURSE_PRICE_ROW");
  }
  if (
    !Number.isSafeInteger(row.seats_remaining) ||
    row.seats_remaining < 0
  ) {
    throw new Error("INVALID_REMAINING_SEATS_ROW");
  }
  return {
    courseId: row.course_id,
    title: row.title,
    feeVnd: row.tuition_vnd_minor,
    seatsRemaining: row.seats_remaining,
  };
}

export class SqlPublishedCourseCards implements PublishedCourseCards {
  constructor(private readonly sql: CourseCardSqlClient) {}

  async listPublished(
    query: BrowseCoursesQuery,
  ): Promise<readonly CourseCard[]> {
    const rows = await this.sql.selectPublishedCards(query);
    return rows.map(toCourseCard);
  }
}
~~~

Ví dụ ý tưởng truy vấn mà `CourseCardSqlClient` thực hiện:

~~~sql
SELECT
    c.course_id,
    c.title,
    c.tuition_vnd_minor,
    (c.capacity - c.accepted_count) AS seats_remaining
FROM course_offerings AS c
WHERE c.status_code = 'P'
  AND (:after_course_id IS NULL OR c.course_id > :after_course_id)
ORDER BY c.course_id ASC
LIMIT :limit;
~~~

Đây là **SQL minh họa**, cú pháp bind `:param` tùy driver. Cần index phù hợp với bộ lọc và thứ tự, ví dụ kết hợp trạng thái và course ID; kiểm tra query plan trên dữ liệu thực thay vì khẳng định index nào cũng luôn tối ưu.

Điểm quan trọng: SQL **không cần tải `CourseOffering` và mọi enrollment** để hiển thị bốn trường. Nó có thể tính `seats_remaining` tại nguồn dữ liệu hoặc trên một read model đã tối ưu. Mapping này không tự giải quyết vấn đề đăng ký quá chỗ; giá trị số chỗ chỉ là **snapshot tại thời điểm đọc**.

### 6.2. Projection có thể là phép JOIN hoặc tổng hợp

Trang danh sách có thể cần `course.title`, `instructor.displayName`, `enrollmentCount` và `lastUpdated`. Query adapter có thể dùng **JOIN**, aggregate SQL hoặc materialized view để đáp ứng góc nhìn này mà không biến toàn bộ quan hệ ấy thành **một aggregate miền khổng lồ**.

Không phải mọi query đều cần một DTO mới: nếu một output model ổn định đã phù hợp, có thể tái sử dụng. Nhưng khi một bảng admin và một màn hình học viên có các trường/chu kỳ thay đổi khác nhau, **hai projection chuyên biệt** thường dễ bảo trì hơn một `CourseEverythingDto` chứa hàng chục field tùy chọn.

## 7. Command side: tải aggregate có hành vi bảo vệ bất biến

Khi đổi sức chứa, thông tin `seatsRemaining` trong `CourseCard` là **không đủ**. Ta cần trạng thái `archived`, `acceptedCount` và một version nhất quán để tránh ghi đè. Entity/aggregate là nơi phù hợp để diễn đạt các luật này.

File minh họa **src/core/domain/course-offering.ts**:

~~~ts
export type CourseStatus = "draft" | "published" | "archived";

export type CourseSnapshot = Readonly<{
  id: string;
  title: string;
  status: CourseStatus;
  capacity: number;
  acceptedCount: number;
  version: number;
}>;

export type CourseErrorCode =
  | "INVALID_COURSE_STATE"
  | "COURSE_ARCHIVED"
  | "INVALID_CAPACITY"
  | "CAPACITY_BELOW_ACCEPTED";

export class CourseDomainError extends Error {
  constructor(public readonly code: CourseErrorCode) {
    super(code);
  }
}

export class CourseOffering {
  private constructor(private readonly state: CourseSnapshot) {}

  static rehydrate(snapshot: CourseSnapshot): CourseOffering {
    if (
      !snapshot.id.trim() ||
      !["draft", "published", "archived"].includes(snapshot.status) ||
      !Number.isSafeInteger(snapshot.capacity) ||
      !Number.isSafeInteger(snapshot.acceptedCount) ||
      !Number.isSafeInteger(snapshot.version) ||
      snapshot.capacity < 0 ||
      snapshot.acceptedCount < 0 ||
      snapshot.acceptedCount > snapshot.capacity ||
      snapshot.version < 0
    ) {
      throw new CourseDomainError("INVALID_COURSE_STATE");
    }
    // Các trường trong snapshot là primitive, đủ để copy an toàn.
    return new CourseOffering(Object.freeze({ ...snapshot }));
  }

  changeCapacity(newCapacity: number): CourseOffering {
    if (this.state.status === "archived") {
      throw new CourseDomainError("COURSE_ARCHIVED");
    }
    if (!Number.isSafeInteger(newCapacity) || newCapacity < 0) {
      throw new CourseDomainError("INVALID_CAPACITY");
    }
    if (newCapacity < this.state.acceptedCount) {
      throw new CourseDomainError("CAPACITY_BELOW_ACCEPTED");
    }

    // Thay đổi giá trị bằng aggregate mới, không sửa snapshot cũ.
    return CourseOffering.rehydrate({
      ...this.state,
      capacity: newCapacity,
    });
  }

  snapshot(): CourseSnapshot {
    return { ...this.state };
  }
}
~~~

### 7.1. Vì sao cần tải nhiều hơn projection?

Quy tắc `newCapacity >= acceptedCount` phụ thuộc vào **số chỗ đã nhận**, không phải chỉ vào số còn trống hiện trên màn hình. Quy tắc “không sửa archived” phụ thuộc vào trạng thái miền. Nếu chỉ lưu một `CourseCard` có `courseId`, `title` và `seatsRemaining`, không đủ dữ kiện để bảo vệ cả hai.

Aggregate không nhất thiết cần tải **mọi enrollment**: để bảo vệ bất biến này, có thể giữ bộ đếm `acceptedCount` như một phần trạng thái nhất quán được quản lý tại nguồn. Quan trọng là **các trường và bảo đảm cần cho hành vi**, chứ không phải toàn bộ bảng liên quan.

### 7.2. Không dùng `save` của ORM thay cho hành vi nghiệp vụ

~~~ts
// Sai về mặt ranh giới: cập nhật trực tiếp field từ request.
await prisma.courseOffering.update({
  where: { id: request.params.courseId },
  data: { capacity: request.body.capacity },
});
~~~

Nếu code khác không kiểm tra `acceptedCount`, trạng thái `archived` và concurrency, cập nhật này có thể phá invariant. Ở thiết kế tốt hơn, controller chỉ bind/parse request; use case gọi `changeCapacity` trên aggregate; adapter thực hiện **ghi có điều kiện**.

## 8. Repository port cho lệnh thay đổi

File minh họa **src/core/application/change-course-capacity.ts**:

~~~ts
import {
  CourseDomainError,
  CourseOffering,
  type CourseErrorCode,
} from "../domain/course-offering";

export interface CourseOfferingRepository {
  findById(id: string): Promise<CourseOffering | null>;

  // Bảo đảm không ghi đè version mới hơn.
  saveCapacityChange(
    offering: CourseOffering,
    expectedVersion: number,
  ): Promise<"saved" | "concurrent_change">;
}

export interface CourseManagerAccess {
  canManageCourse(actorId: string, courseId: string): Promise<boolean>;
}

export type ChangeCapacityCommand = Readonly<{
  courseId: string;
  actorId: string; // Từ principal tin cậy của input adapter.
  newCapacity: number;
}>;

export type ChangeCapacityResult =
  | { kind: "updated"; courseId: string; capacity: number }
  | { kind: "not_found" }
  | { kind: "forbidden" }
  | { kind: "invalid_command" }
  | { kind: "rejected"; reason: CourseErrorCode }
  | { kind: "conflict" };

export class ChangeCourseCapacity {
  constructor(
    private readonly offerings: CourseOfferingRepository,
    private readonly access: CourseManagerAccess,
  ) {}

  async execute(
    command: ChangeCapacityCommand,
  ): Promise<ChangeCapacityResult> {
    if (
      !command.courseId.trim() ||
      !command.actorId.trim() ||
      !Number.isSafeInteger(command.newCapacity)
    ) {
      return { kind: "invalid_command" };
    }

    const authorized = await this.access.canManageCourse(
      command.actorId,
      command.courseId,
    );
    if (!authorized) return { kind: "forbidden" };

    const original = await this.offerings.findById(command.courseId);
    if (!original) return { kind: "not_found" };

    let changed: CourseOffering;
    try {
      changed = original.changeCapacity(command.newCapacity);
    } catch (error) {
      if (error instanceof CourseDomainError) {
        return { kind: "rejected", reason: error.code };
      }
      throw error;
    }

    const saved = await this.offerings.saveCapacityChange(
      changed,
      original.snapshot().version,
    );
    if (saved === "concurrent_change") {
      return { kind: "conflict" };
    }
    return {
      kind: "updated",
      courseId: command.courseId,
      capacity: changed.snapshot().capacity,
    };
  }
}
~~~

Trong ví dụ này:

- **Use case** điều phối kiểm tra quyền, tải aggregate và lưu thay đổi.
- **Entity/aggregate** quyết định sức chứa mới có hợp lệ không.
- **Repository port** công bố yêu cầu ghi với một `expectedVersion`; nó không lộ `PrismaClient`, `EntityManager` hoặc tên cột.
- **Access port** che giấu nguồn phân quyền; actor không được lấy từ một field body mà client tự khai.
- Khi có xung đột đồng thời, use case trả một kết quả `conflict`. HTTP adapter có thể ánh xạ thành **409**, nhưng domain không biết HTTP.

Ở ví dụ này, **version được tăng tại database khi ghi thành công**, không phải do entity tự sửa. Điều quan trọng là version gốc và version lúc ghi **được so sánh nguyên tử**.

**Bảo đảm không tự phát sinh từ chữ ký `saveCapacityChange`:** adapter phải triển khai nó bằng atomic update/transaction tương ứng; unit test giả lập không chứng minh được các bảo đảm của database thật.

## 9. SQL adapter: tái dựng aggregate và kiểm soát ghi

File minh họa **src/adapters/persistence/sql-course-offering-repository.ts**:

~~~ts
import {
  CourseOffering,
  type CourseStatus,
} from "../../core/domain/course-offering";
import type { CourseOfferingRepository } from
  "../../core/application/change-course-capacity";

type CourseOfferingRow = Readonly<{
  course_id: string;
  title: string;
  status_code: string; // D: draft, P: published, A: archived.
  capacity: number;
  accepted_count: number;
  revision: number;
}>;

export interface CourseOfferingSqlClient {
  selectOfferingById(id: string): Promise<CourseOfferingRow | null>;
  updateCapacityIfVersion(input: {
    courseId: string;
    newCapacity: number;
    expectedVersion: number;
  }): Promise<number>; // Số dòng đã thay đổi.
}

function rowToOffering(row: CourseOfferingRow): CourseOffering {
  const statusMap: Record<string, CourseStatus> = {
    D: "draft",
    P: "published",
    A: "archived",
  };
  const status = statusMap[row.status_code];
  if (!status) {
    throw new Error("UNKNOWN_COURSE_STATUS_IN_DB");
  }
  return CourseOffering.rehydrate({
    id: row.course_id,
    title: row.title,
    status,
    capacity: row.capacity,
    acceptedCount: row.accepted_count,
    version: row.revision,
  });
}

export class SqlCourseOfferingRepository
  implements CourseOfferingRepository {
  constructor(private readonly sql: CourseOfferingSqlClient) {}

  async findById(id: string): Promise<CourseOffering | null> {
    const row = await this.sql.selectOfferingById(id);
    return row ? rowToOffering(row) : null;
  }

  async saveCapacityChange(
    offering: CourseOffering,
    expectedVersion: number,
  ): Promise<"saved" | "concurrent_change"> {
    const state = offering.snapshot();
    const affected = await this.sql.updateCapacityIfVersion({
      courseId: state.id,
      newCapacity: state.capacity,
      expectedVersion,
    });
    return affected === 1 ? "saved" : "concurrent_change";
  }
}
~~~

Ý tưởng ghi SQL tương ứng:

~~~sql
UPDATE course_offerings
SET
    capacity = :new_capacity,
    revision = revision + 1
WHERE course_id = :course_id
  AND revision = :expected_version
  AND status_code <> 'A'
  AND accepted_count <= :new_capacity;
~~~

Đây là **pseudo-SQL**; cú pháp bind tham số, cách trả số dòng và hành vi driver cần được xác minh trong integration test. Việc `UPDATE` có điều kiện là một thao tác nguyên tử đối với dòng được cập nhật theo bảo đảm của database quan hệ phù hợp.

Nếu có người khác chấp nhận thêm một ghi danh, khóa học chuyển sang archived hoặc một admin khác đổi capacity **giữa lúc đọc và lúc ghi**, điều kiện trong `WHERE` giúp từ chối việc ghi không còn hợp lệ. Đặc biệt, **mọi luồng cập nhật `accepted_count` phải đồng thời quản lý `revision` nhất quán**, nếu không optimistic locking không phản ánh đầy đủ thay đổi của aggregate; điều kiện `accepted_count <= :new_capacity` còn là hàng rào phòng vệ cần thiết.

Nên bổ sung ràng buộc ở database khi phù hợp:

~~~sql
-- Dạng SQL minh họa, khác biệt cú pháp tùy hệ quản trị.
CHECK (capacity >= 0),
CHECK (accepted_count >= 0),
CHECK (accepted_count <= capacity);
~~~

Trong hệ thật, lệnh nhận ghi danh có thể cần cùng transaction để tăng `accepted_count`, tạo enrollment và ghi outbox. Thêm unique constraint chống trùng ghi danh theo khóa nghiệp vụ. **Domain model và repository adapter phải phối hợp**, không thể trông chờ một trong hai tự giải quyết mọi lỗi cạnh tranh.

### 9.1. Vì sao projection không nên làm input của update?

Giả sử `CourseCard` có `seatsRemaining: 8`. Một admin đọc thấy còn 8 chỗ rồi giảm capacity, nhưng một học viên khác đã được nhận giữa hai thời điểm. Nếu admin tính `newCapacity` từ số còn lại cũ rồi gửi lệnh ghi không có version/constraint, kết quả có thể sai.

Projection thường **không chứa trạng thái đóng/mở, version, các điều kiện bất biến và nguồn dữ liệu phù hợp để commit**. Tăng thêm vài field cho projection để nó có thể `save` không giải quyết được vấn đề thiết kế; nó chỉ làm mờ ranh giới giữa góc nhìn đọc và hành vi miền.

## 10. Các lựa chọn kỹ thuật cho projection

### 10.1. Truy vấn trực tiếp bảng giao dịch

Đây là lựa chọn đơn giản khi bảng nguồn có thể đáp ứng nhu cầu hiệu năng và nhất quán:

- Chọn đúng cột, tránh `SELECT *` và tránh tải toàn bộ graph entity.
- Dùng `WHERE` cho published/tenant/access policy.
- Kết hợp `ORDER BY` và pagination có hợp đồng ổn định.
- Dùng index và query plan để kiểm tra chỗ tốn thời gian thật.

Không nên mặc định `SELECT DISTINCT`, `JOIN` nhiều bảng hoặc `GROUP BY` là xấu; chúng có thể là cách phù hợp để trả một projection. Điều quan trọng là đo tải thực tế và không kéo truy vấn báo cáo vào một phương thức `CourseOffering.loadEverything()`.

### 10.2. Projection qua view, materialized view hoặc read model

Khi hệ thống có nhiều lượt đọc, có thể tạo **view**, materialized view hoặc read model riêng:

~~~mermaid
flowchart LR
  Write["Write transaction"] --> DB[("Source database")]
  DB --> Outbox["Outbox / committed events"]
  Outbox --> Projector["Projection updater"]
  Projector --> ReadModel[("Read model / cache")]
  Query["BrowseCourses query"] --> ReadModel
~~~

Read model có thể tối ưu cho filter, sort và tổng hợp. Nhưng dữ liệu **có thể trễ** so với nguồn ghi. Cần xác định:

- SLA độ trễ cho danh sách và quyền xem.
- Cách xử lý event trùng, mất kết nối, replay và rebuild projection.
- Khi nào màn hình được phép dùng thông tin trễ.
- Những thao tác quan trọng nào phải đọc nguồn có thẩm quyền.

Ví dụ `seatsRemaining` trên danh sách chỉ là gợi ý tại thời điểm đọc. Khi người học thực sự đăng ký, **write-side** mới có quyền quyết định còn chỗ hay không bằng transaction/atomic condition.

### 10.3. Projection không có nghĩa là một database mới

Có thể dùng **cùng một database** với hai cặp interface/adapter:

~~~text
BrowseCourses
    → PublishedCourseCards (port)
    → SqlPublishedCourseCards (adapter)
    → SELECT cột cần hiển thị

ChangeCourseCapacity
    → CourseOfferingRepository (port)
    → SqlCourseOfferingRepository (adapter)
    → SELECT snapshot + UPDATE có version
~~~

Đây đã là sự tách biệt **nhu cầu đọc và nhu cầu thay đổi** ở mức thiết kế. Chỉ khi có lý do vận hành, scale hoặc ownership rõ ràng mới cần cân nhắc thêm database hay service riêng.

## 11. Kiểm thử hai đường dữ liệu

### 11.1. Unit test query: không cần khởi tạo entity

Ví dụ dùng **Vitest**. File minh họa **test/browse-courses.test.ts**:

~~~ts
import { describe, expect, it, vi } from "vitest";
import {
  BrowseCourses,
  type PublishedCourseCards,
} from "../src/core/application/browse-courses";

describe("BrowseCourses", () => {
  it("trả projection của khóa học đã công bố", async () => {
    const listPublished = vi.fn(async () => [{
      courseId: "CLEAN-101",
      title: "Clean Architecture",
      feeVnd: "500000",
      seatsRemaining: 8,
    }]);
    const port: PublishedCourseCards = { listPublished };

    const result = await new BrowseCourses(port).execute({
      limit: 20,
      afterCourseId: null,
    });

    expect(result).toEqual([{
      courseId: "CLEAN-101",
      title: "Clean Architecture",
      feeVnd: "500000",
      seatsRemaining: 8,
    }]);
    expect(listPublished).toHaveBeenCalledWith({
      limit: 20,
      afterCourseId: null,
    });
  });

  it("không gọi adapter khi page size không hợp lệ", async () => {
    const listPublished = vi.fn();
    const query = new BrowseCourses({ listPublished });
    await expect(query.execute({
      limit: 500,
      afterCourseId: null,
    })).rejects.toThrow("INVALID_PAGE_SIZE");
    expect(listPublished).not.toHaveBeenCalled();
  });
});
~~~

Test này chứng minh **use case nhận/trả contract projection**. Nó chưa chứng minh SQL lọc `status_code='P'` hoặc phân trang đúng với dữ liệu thật. Những điều đó cần adapter test và integration test.

### 11.2. Unit test domain: không cần database

File minh họa **test/course-offering.test.ts**:

~~~ts
import { describe, expect, it } from "vitest";
import { CourseOffering } from "../src/core/domain/course-offering";

const original = {
  id: "CLEAN-101",
  title: "Clean Architecture",
  status: "published" as const,
  capacity: 30,
  acceptedCount: 24,
  version: 7,
};

describe("CourseOffering", () => {
  it("cho phép giảm tới đúng số đã nhận", () => {
    const current = CourseOffering.rehydrate(original);
    const changed = current.changeCapacity(24);

    expect(changed.snapshot().capacity).toBe(24);
    expect(current.snapshot().capacity).toBe(30);
  });

  it("không cho giảm thấp hơn số đã nhận", () => {
    const current = CourseOffering.rehydrate(original);
    expect(() => current.changeCapacity(23))
      .toThrow("CAPACITY_BELOW_ACCEPTED");
  });

  it("không cho sửa khóa học archived", () => {
    const archived = CourseOffering.rehydrate({
      ...original,
      status: "archived",
    });
    expect(() => archived.changeCapacity(40)).toThrow("COURSE_ARCHIVED");
  });

  it("từ chối snapshot từ adapter vi phạm invariant", () => {
    expect(() => CourseOffering.rehydrate({
      ...original,
      acceptedCount: 31,
    })).toThrow("INVALID_COURSE_STATE");
  });
});
~~~

Các kiểm thử này chứng minh **bất biến nghiệp vụ** và khả năng tạo aggregate mới khi thay đổi. Chúng không chứng minh database có khóa hoặc kiểm tra version đúng.

### 11.3. Unit test use case: fake repository và conflict

File minh họa **test/change-course-capacity.test.ts**:

~~~ts
import { describe, expect, it } from "vitest";
import { CourseOffering } from "../src/core/domain/course-offering";
import {
  ChangeCourseCapacity,
  type CourseOfferingRepository,
} from "../src/core/application/change-course-capacity";

const initial = CourseOffering.rehydrate({
  id: "CLEAN-101",
  title: "Clean Architecture",
  status: "published",
  capacity: 30,
  acceptedCount: 24,
  version: 7,
});

class FakeRepository implements CourseOfferingRepository {
  saved: CourseOffering | null = null;
  conflict = false;

  savedCapacity(): number | null {
    return this.saved?.snapshot().capacity ?? null;
  }

  async findById(id: string): Promise<CourseOffering | null> {
    return id === "CLEAN-101" ? initial : null;
  }

  async saveCapacityChange(
    offering: CourseOffering,
    _expectedVersion: number,
  ): Promise<"saved" | "concurrent_change"> {
    if (this.conflict) return "concurrent_change";
    this.saved = offering;
    return "saved";
  }
}

const command = {
  courseId: "CLEAN-101",
  actorId: "admin-9",
  newCapacity: 25,
};

describe("ChangeCourseCapacity", () => {
  it("dùng aggregate để kiểm tra và yêu cầu lưu", async () => {
    const repository = new FakeRepository();
    const useCase = new ChangeCourseCapacity(
      repository,
      { canManageCourse: async () => true },
    );

    await expect(useCase.execute(command)).resolves.toEqual({
      kind: "updated",
      courseId: "CLEAN-101",
      capacity: 25,
    });
    expect(repository.savedCapacity()).toBe(25);
  });

  it("không ghi khi capacity nhỏ hơn acceptedCount", async () => {
    const repository = new FakeRepository();
    const useCase = new ChangeCourseCapacity(
      repository,
      { canManageCourse: async () => true },
    );

    await expect(useCase.execute({
      ...command,
      newCapacity: 23,
    })).resolves.toEqual({
      kind: "rejected",
      reason: "CAPACITY_BELOW_ACCEPTED",
    });
    expect(repository.saved).toBeNull();
  });

  it("phản ánh conflict khi repository phát hiện version cũ", async () => {
    const repository = new FakeRepository();
    repository.conflict = true;
    const useCase = new ChangeCourseCapacity(
      repository,
      { canManageCourse: async () => true },
    );

    await expect(useCase.execute(command)).resolves.toEqual({
      kind: "conflict",
    });
    expect(repository.saved).toBeNull();
  });

  it("không tải hoặc cập nhật khi actor không có quyền", async () => {
    const repository = new FakeRepository();
    const useCase = new ChangeCourseCapacity(
      repository,
      { canManageCourse: async () => false },
    );

    await expect(useCase.execute(command)).resolves.toEqual({
      kind: "forbidden",
    });
    expect(repository.saved).toBeNull();
  });
});
~~~

Fake trong bài **không giả lập optimistic locking thực sự**: nó chỉ trả outcome mong muốn để test cách use case phản ứng. Không được dùng test này thay cho kiểm thử tranh chấp database.

### 11.4. Adapter và integration test: chứng minh bảo đảm thực

| Nhóm test | Điều cần kiểm tra |
| --- | --- |
| Projection adapter test | SQL chỉ trả published, đúng thứ tự/cursor, đúng số chỗ, tiền không mất chính xác |
| Repository mapping test | `status_code` được ánh xạ đúng, version/count hợp lệ, row hỏng bị từ chối |
| Command integration test | `UPDATE ... WHERE revision = expected` chỉ có một thao tác thắng |
| Concurrency test | Hai admin đổi capacity cùng version; một thành công, một conflict |
| Concurrency giữa enrollment và capacity | Người học vừa nhận chỗ vừa admin giảm capacity; không vượt sức chứa |
| Security test | Query không lộ khóa draft/tenant khác; command không ghi khi actor thiếu quyền |
| Read model freshness test | Nếu dùng replica/event, độ trễ phù hợp hợp đồng và khi có backlog được giám sát |

Một kịch bản integration quan trọng:

1. Seed khóa `CLEAN-101` có `capacity=30`, `acceptedCount=24`, `revision=7`.
2. Hai transaction đọc revision 7 và yêu cầu thay đổi sức chứa cùng lúc.
3. Chỉ **một** lệnh ghi với `expectedVersion=7` thành công; bản ghi sau đó có revision 8.
4. Lệnh còn lại không được âm thầm ghi đè; adapter trả conflict.
5. Lặp với luồng chấp nhận enrollment tăng acceptedCount. Kiểm tra ràng buộc `acceptedCount <= capacity` luôn đúng sau commit.

Để thử các giả định về isolation, phải sử dụng database/driver và nhiều connection thực. Unit test thuần không chứng minh được transaction hay row lock trong môi trường production.

## 12. Chi phí và hiệu năng: tối ưu đúng chỗ

### 12.1. Vì sao projection thường nhẹ hơn?

Giả sử một trang cần hiển thị **20 khóa học**, mỗi khóa có ba trường cho UI. Nếu repository tải entity `Course`, danh sách `Enrollments`, tags, instructor và một số quan hệ lazy, có thể gặp:

- **N+1 queries** nếu mỗi phần tử lại tải quan hệ riêng.
- Dữ liệu không dùng nhưng vẫn truyền từ database qua network.
- Object allocation và mapping nhiều tầng không cần thiết.
- Chi phí ORM tracking/hydration cho đối tượng chỉ được đọc.

Projection cho phép SQL lấy đúng cột, tổng hợp tại database và trả số hàng đã giới hạn. Tuy vậy, **JOIN và aggregation không tự miễn phí**: truy vấn có thể chậm nếu thiếu index hoặc sort trên dữ liệu lớn.

### 12.2. Không suy từ lý thuyết mà bỏ đo đạc

Nên đo:

- Số query/request, `EXPLAIN` hoặc query plan, thời gian thực thi tại database.
- Kích thước payload, số object cấp phát, CPU/GC và thời gian serialization.
- Tỷ lệ cache hit, độ mới dữ liệu và số lỗi cache invalidation.
- p50/p95/p99 latency của endpoint với tải và kích thước dữ liệu thực.

Với một use case đọc đúng **một khóa học** và cần gần như toàn bộ thuộc tính miền cho báo cáo nội bộ, tái sử dụng repository có thể đủ tốt. Không nên áp dụng thêm hàng chục DTO/mapper chỉ vì “query nào cũng phải có một read database riêng”.

## 13. Các sai lầm thiết kế thường gặp

### 13.1. Dùng projection làm đối tượng để save

~~~ts
// Không nên: DTO chỉ có một góc nhìn nhưng bị dùng để ghi.
const card = await readPort.getCourseCard("CLEAN-101");
await db.course.update({
  where: { id: card.courseId },
  data: { capacity: card.seatsRemaining + 10 },
});
~~~

Code này không biết `acceptedCount`, trạng thái `archived`, version và các invariant. Projection không có quyền “xác thực” một thay đổi chỉ vì nó chứa vài field liên quan.

### 13.2. Trả ORM object trực tiếp qua port

~~~ts
// Không nên đưa kiểu của database adapter vào application:
interface BadCoursePort {
  findById(id: string): Promise<Prisma.CourseOfferingGetPayload<{
    include: { enrollments: true };
  }> | null>;
}
~~~

Port lúc này phụ thuộc schema và thư viện ORM. Đổi database buộc application thay đổi. Thiết kế đúng hơn dùng **`CourseOffering`** cho use case thay đổi và **`CourseCard`** cho use case đọc.

### 13.3. Tạo một `GenericRepository<T>` cho mọi use case

Interface chung với `findAll`, `updatePartial`, `queryRaw`, `saveAny` có thể làm mất ngữ nghĩa: use case nào cũng có thể viết tùy ý vào entity và không thấy bảo đảm concurrency. Interface theo nhu cầu như `PublishedCourseCards` hoặc `saveCapacityChange(..., expectedVersion)` rõ ràng và dễ kiểm thử hơn. Một generic repository vẫn có thể hữu ích **bên trong infrastructure**, nhưng không nên ép toàn bộ ứng dụng phụ thuộc vào nó chỉ vì thuận tiện.

### 13.4. Nhầm “CQRS” với bắt buộc microservices

Hai port khác nhau trong cùng process và cùng database đã đủ để tách nhu cầu đọc/ghi. Chia ra hai deploy độc lập chỉ có ích nếu lợi ích về scale, đội nhóm hoặc độ trễ vượt chi phí vận hành và nhất quán phân tán.

### 13.5. Tin rằng query cache có thể quyết định commit

Cache trả `seatsRemaining=1` không bảo đảm sau đó vẫn còn chỗ. Transaction ghi phải kiểm tra nguồn có thẩm quyền. Không dùng read projection/cache để thay cho atomic conditional update.

### 13.6. Nhầm “load đầy đủ” với “load mọi thứ”

Aggregate cần **đủ trạng thái để bảo vệ invariant**, không nhất thiết gồm mọi bảng/quan hệ. Tải hàng triệu enrollment vào memory chỉ để đếm số chỗ là dấu hiệu có thể cần một bộ đếm nhất quán trong aggregate hoặc một chiến lược cập nhật có điều kiện phù hợp.

## 14. Quy trình quyết định dùng projection hay aggregate

Khi thiết kế một endpoint hoặc chức năng mới, hãy đi theo các bước:

1. **Viết mục tiêu use case:** hiển thị/tìm kiếm/tổng hợp hay thực hiện thay đổi trạng thái?
2. **Xác định bất biến và quyền:** dữ liệu nào phải đúng ngay tại commit, actor nào có quyền đọc/ghi?
3. **Chọn kiểu dữ liệu tại boundary:** `CourseCard` cho query, `CourseOffering` cho command cần hành vi.
4. **Khai báo port ở phía sử dụng:** không xuất `Prisma`, raw SQL hay DTO transport qua interface core.
5. **Thiết kế mapper/adapters:** projection chọn đúng trường; aggregate mapper rehydrate và từ chối dữ liệu hỏng.
6. **Định nghĩa bảo đảm concurrency:** version, row lock, atomic update, transaction và unique constraint theo invariant.
7. **Đánh giá freshness cho read side:** lấy dữ liệu từ primary, replica hay cache; màn hình nào chấp nhận trễ?
8. **Kiểm thử theo tầng:** unit test policy, query mapping, read/write contract, integration cạnh tranh.
9. **Đo hiệu năng và chi phí bảo trì:** chỉ tối ưu hoặc tách thêm read model khi có nhu cầu và bằng chứng.

### Checklist review

- Read port có trả đúng những trường use case cần, không lộ ORM hay thông tin nội bộ?
- Query có filter quyền/tenant, pagination và thứ tự xác định?
- Read model có thể trễ không? Tác vụ quan trọng có đọc nguồn có thẩm quyền?
- Write use case có gọi hành vi aggregate, không cập nhật thẳng DTO?
- Aggregate có đủ trạng thái để bảo vệ invariant mà không tải dữ liệu vô ích?
- Repository `save` có bảo vệ version hoặc transaction theo yêu cầu?
- Mọi đường ghi cùng aggregate có cập nhật revision và tuân thủ bất biến?
- Có test chứng minh concurrency thực tế, không chỉ fake repository?
- Chỉ thay DB/ORM adapter có làm core phải sửa không?

## 15. Câu hỏi vận dụng

1. Một trang liệt kê 50 khóa học chỉ hiển thị tên, học phí và giảng viên. Có cần tải toàn bộ aggregate `CourseOffering` và mọi enrollment không?
2. Admin giảm `capacity` từ 30 xuống 25 khi có 24 học viên đã được nhận. Vì sao DTO `CourseCard` không đủ để quyết định và lưu thay đổi?
3. Hai admin cùng tải revision 7 và ghi sức chứa khác nhau. Điều gì phải xảy ra khi dùng optimistic locking đúng?
4. `seatsRemaining=1` trên read replica có đủ để kết luận học viên chắc chắn đăng ký thành công không?
5. Vì sao `PublishedCourseCards` là một port hợp lệ dù nó không tải domain entity?
6. Khi một hệ thống dùng SQL query projection trong cùng database với aggregate repository, có bắt buộc gọi đó là hai microservice CQRS không?
7. Nếu application port trả thẳng kiểu ORM và các controller dùng `SELECT *`, Dependency Rule và chi phí thay đổi bị ảnh hưởng thế nào?

**Gợi ý:** (1) không, projection có thể `SELECT` đúng trường; (2) cần invariant, trạng thái, acceptedCount và version; (3) chỉ một ghi thắng, ghi với revision cũ bị từ chối; (4) không, quyết định cuối cần atomic write ở nguồn có thẩm quyền; (5) port phục vụ đúng nhu cầu use case và do core sở hữu; (6) không, tách query/command là quyết định mô hình trước khi là deployment; (7) core ghép với database, thay schema/ORM lan rộng và dễ lộ dữ liệu không cần thiết.

## 16. Kết luận

**Read projection** và **domain aggregate** giải quyết hai vấn đề khác nhau. Projection cho phép trả đúng một góc nhìn dữ liệu, tối ưu truy vấn và tránh tải object/quan hệ không cần thiết. Aggregate chứa **trạng thái và hành vi bảo vệ bất biến** khi use case cần thay đổi nghiệp vụ. Cả hai có thể được truy cập qua **port riêng do phía ứng dụng sở hữu**, với adapter SQL/ORM ở vòng ngoài theo Dependency Rule.

Lựa chọn phù hợp không dựa vào khẩu hiệu “mọi query phải qua repository entity” hay “CQRS phải có hai database”, mà dựa trên **ý nghĩa của tác vụ, bảo đảm nhất quán, chi phí đọc/ghi và khả năng thay đổi**. Dùng projection để đọc, tải aggregate để ra quyết định thay đổi, và bảo vệ commit bằng concurrency control/transaction thực tế sẽ giúp hệ thống Clean Architecture vừa dễ kiểm thử vừa an toàn khi phát triển và mở rộng.
