# Điều phối tải dữ liệu, gọi hành vi miền và lưu kết quả

## 1. Use case đứng ở đâu trong Clean Architecture?

Một học viên nhấn **“Đánh dấu đã hoàn thành”** khi học xong một học phần. Đằng sau thao tác tưởng như đơn giản đó, hệ thống phải xác định lượt ghi danh có tồn tại không, học viên có quyền cập nhật không, bài học có thuộc lượt ghi danh không, và nếu đây là học phần cuối thì trạng thái toàn khóa có cần chuyển sang `COMPLETED` không. Cuối cùng, kết quả hợp lệ phải được lưu mà không làm mất cập nhật của một yêu cầu đồng thời.

Có thể viết tất cả vào HTTP controller hoặc gọi SQL trực tiếp từ entity. Nhưng khi ấy chính sách nghiệp vụ bị gắn với giao diện và hạ tầng, khó kiểm thử, khó tái sử dụng qua CLI/event và khó thay công nghệ. Trong **Clean Architecture**, **use case** (hay *application interactor*) có trách nhiệm điều phối một mục tiêu của tác nhân sử dụng:

1. **Tải đúng dữ liệu/trạng thái cần thiết** qua hợp đồng ở phía trong.
2. **Yêu cầu entity, aggregate hoặc domain service thực thi hành vi nghiệp vụ** và trả quyết định.
3. **Lưu thay đổi hợp lệ**, kèm các tác dụng phụ cần được ghi nhận, qua hợp đồng persistence phù hợp.
4. **Trả một kết quả có nghĩa với ứng dụng** để adapter bên ngoài chuyển sang HTTP, CLI, event hoặc giao diện khác.

Đó là một **quy trình ứng dụng**, không phải bản sao của controller, cũng không phải nơi viết lại mọi bất biến của domain. Use case biết *khi nào và theo thứ tự nào* các hành vi phải xảy ra; domain biết *trạng thái hoặc hành vi nào được phép*; adapter biết *cách đọc/ghi bằng công nghệ cụ thể*.

> **Mô hình tư duy:** Use case là người điều phối. Domain là nơi ra quyết định nghiệp vụ và bảo vệ bất biến. Repository/port cung cấp khả năng I/O cần thiết; adapter hiện thực khả năng đó; composition root lắp chúng thành hệ thống thực thi.

## 2. Phân biệt trách nhiệm theo từng lớp

| Trách nhiệm | Thành phần sở hữu | Ví dụ |
| --- | --- | --- |
| Nhận HTTP request, xác thực định dạng JSON, trả HTTP status | Inbound adapter/controller | Đọc `lessonId` từ route, ánh xạ kết quả sang mã phản hồi |
| Xác lập danh tính đã xác thực | Authentication boundary; use case thực thi kiểm tra quyền phù hợp | Lấy `authenticatedLearnerId` từ session/token đã kiểm chứng |
| Xác định trình tự tải, xét quyền, gọi domain, lưu kết quả | **Application use case** | `CompleteLesson.execute(...)` |
| Quyết định học phần có thuộc lượt ghi danh và khi nào hoàn tất khóa | **Entity/aggregate** | `Enrollment.recordLessonCompletion(...)` |
| Đọc/lưu aggregate theo hợp đồng phía trong | **Outbound port** | `EnrollmentRepository.loadById` và `save` |
| Thực thi SQL, quản lý transaction, version, ánh xạ bản ghi | **Persistence adapter** | `SqlEnrollmentRepository` |
| Gửi thông báo cho hệ thống cấp chứng chỉ sau commit | Event publisher/adapter | Đọc outbox, chuyển `EnrollmentCompleted` cho consumer |
| Khởi tạo driver, SDK, adapter, use case và controller | **Composition root** | `bootstrap/main.ts` |

Một hàm `CompleteLesson.execute` có thể tương đối ngắn nhưng vẫn có vai trò rất rõ: nó điều phối **một trường hợp sử dụng hoàn chỉnh**. Ngược lại, một lớp `EnrollmentManager` chỉ chuyển tiếp lời gọi qua ba lớp khác không tự có giá trị kiến trúc.

### 2.1. Dependency Rule cần được thể hiện trong mã nguồn

```mermaid
flowchart LR
    HTTP["HTTP / CLI / Event adapter"] --> USE["Application<br/>CompleteLesson + Repository port"]
    DB["SQL Repository adapter"] --> USE
    USE --> DOM["Domain<br/>Enrollment aggregate"]
    ROOT["Composition root"] --> HTTP
    ROOT --> DB
    ROOT --> USE
    ROOT --> DOM
```

Mũi tên liền biểu diễn **phụ thuộc mã nguồn**, không phải hướng gọi lúc chạy. Khi thực thi, use case có thể gọi instance `SqlEnrollmentRepository` qua interface. Nhưng class SQL import hợp đồng application; use case **không import** SQL class, ORM hay framework.

Use case có thể sử dụng trực tiếp lớp domain như `Enrollment`. Không cần tạo một interface `IEnrollment` chỉ vì cần “đủ tầng”; chính phụ thuộc tới database/SDK mới là điểm cần đảo chiều bằng port.

## 3. Viết kịch bản nghiệp vụ trước khi lập trình

Ta xây dựng tính năng **Ghi nhận hoàn thành học phần** với các quy tắc được xác nhận cho bài học:

- Mỗi lượt ghi danh xác định một học viên và một danh sách học phần bắt buộc được cố định tại thời điểm ghi danh.
- Chỉ học viên sở hữu lượt ghi danh đã được xác thực mới được ghi tiến độ cho lượt đó.
- Học phần ngoài danh sách bắt buộc không được ghi nhận như tiến độ của lượt ghi danh.
- Lượt ghi danh đã hủy không nhận thêm tiến độ.
- Ghi lại học phần đã hoàn thành là một thao tác không thay đổi trạng thái; không phát lại sự kiện hoàn tất.
- Khi học phần cuối cùng được ghi nhận, `Enrollment` chuyển sang `COMPLETED`.
- Khi **lần đầu** chuyển sang hoàn tất, hệ thống ghi sự kiện `EnrollmentCompleted` cùng giao dịch lưu trạng thái, để hệ thống cấp chứng chỉ xử lý sau commit.

Không có yêu cầu trong ví dụ về chấm điểm, thay đổi học phần bắt buộc khi khóa học đang chạy, hoàn thành thủ công bởi giảng viên hoặc nhiều chủ sở hữu cùng chỉnh sửa. Nếu sản phẩm cần những hành vi đó, phải phân tích lại bất biến và hợp đồng của use case.

### 3.1. Đầu vào và kết quả có ngữ nghĩa

**Đầu vào ứng dụng** gồm `enrollmentId`, `lessonId` và `authenticatedLearnerId` đã được xác lập ở biên xác thực. Không nên tin một trường `learnerId` tùy ý trong JSON để quyết định quyền cập nhật.

**Kết quả ứng dụng** gồm:

| Kết quả | Ý nghĩa |
| --- | --- |
| `NOT_FOUND` | Không tìm thấy lượt ghi danh theo ID |
| `FORBIDDEN` | Người gọi không có quyền cập nhật lượt ghi danh |
| `UNKNOWN_LESSON` | Học phần không thuộc danh sách bắt buộc của lượt |
| `CANCELLED` | Lượt đã hủy; không được ghi tiến độ |
| `ALREADY_RECORDED` | Học phần đã được ghi trước đó; không cần lưu hoặc phát event mới |
| `RECORDED` | Đã cam kết tiến độ mới, lượt vẫn đang học |
| `ENROLLMENT_COMPLETED` | Đã cam kết tiến độ và lần đầu hoàn tất lượt ghi danh |
| `CONFLICT` | Dữ liệu đã bị request khác thay đổi khi commit; không được tuyên bố thành công |

Kết quả `NOT_FOUND` và `FORBIDDEN` có thể cùng được ánh xạ thành HTTP 404 để tránh tiết lộ sự tồn tại của dữ liệu riêng tư; điều đó là quyết định bảo mật của adapter/ứng dụng. Các lỗi SQL timeout hoặc dữ liệu hỏng không tự động trở thành một trong những kết quả từ chối nghiệp vụ trên.

### 3.2. Luồng xử lý chính

```mermaid
flowchart TD
    START["Nhận lệnh từ inbound adapter"] --> LOAD["Repository.loadById"]
    LOAD --> FOUND{Tồn tại?}
    FOUND -- Không --> NF["NOT_FOUND"]
    FOUND -- Có --> AUTH{Học viên sở hữu?}
    AUTH -- Không --> DENY["FORBIDDEN"]
    AUTH -- Có --> RULE["Enrollment.recordLessonCompletion"]
    RULE --> DECIDE{Quyết định domain}
    DECIDE -- Từ chối --> REJECT["UNKNOWN_LESSON / CANCELLED"]
    DECIDE -- Đã ghi --> SAME["ALREADY_RECORDED"]
    DECIDE -- Có thay đổi --> SAVE["Repository.save<br/>expectedVersion + events"]
    SAVE --> COMMIT{Commit thành công?}
    COMMIT -- Không, trùng version --> CONFLICT["CONFLICT"]
    COMMIT -- Có --> FULL{Vừa hoàn tất khóa?}
    FULL -- Không --> OK["RECORDED"]
    FULL -- Có --> DONE["ENROLLMENT_COMPLETED"]
```

Những nút trên là các bước điều phối, không có nghĩa mỗi bước phải trở thành một class. Điểm mấu chốt: **use case không tự tính tập học phần đã hoàn thành hoặc trực tiếp gán trạng thái `COMPLETED`**. Những quy tắc đó thuộc về aggregate.

## 4. Bước 1 — Tải trạng thái từ một outbound port

Một command thay đổi tiến độ cần tải **trạng thái đủ để kiểm tra bất biến**: ID, học viên sở hữu, các học phần bắt buộc, tập học phần đã hoàn thành và trạng thái lượt ghi danh.

Use case không cần tên bảng `enrollment_lesson_progress`, ORM relation hoặc câu SQL. Nó cần một hợp đồng có ý nghĩa:

```ts
export interface EnrollmentRepository {
  loadById(enrollmentId: string): Promise<LoadedEnrollment | null>;
  save(command: SaveEnrollment): Promise<"SAVED" | "VERSION_CONFLICT">;
}
```

Vì đây là command update một aggregate, repository tải một **aggregate hợp lệ** và một **version** để kiểm soát đồng thời. Với màn hình xem lịch sử học tập có phân trang, một query/read model trả DTO có thể hiệu quả hơn việc dựng lại nhiều aggregate; không nhất thiết mọi thao tác đọc phải đi qua repository của command.

### 4.1. “Không tìm thấy” khác “không đọc được”

`loadById` trả `null` chỉ khi nguồn dữ liệu có thẩm quyền xác nhận lượt không tồn tại. Nếu database mất kết nối, truy vấn timeout hoặc dữ liệu không nhất quán, adapter phải biểu diễn lỗi khác, chẳng hạn throw một lỗi hạ tầng được chuẩn hóa. Bắt mọi exception rồi trả `null` làm use case hiểu nhầm sự cố vận hành thành kết quả nghiệp vụ.

### 4.2. Có thật sự cần tải toàn bộ dữ liệu không?

Không. Chỉ tải những dữ kiện cần cho quyết định và bất biến của aggregate. Nếu ứng dụng có một hồ sơ học viên rộng hàng trăm thuộc tính, use case đánh dấu học phần không cần tải địa chỉ, ảnh đại diện hoặc mọi lịch sử thanh toán.

Đồng thời, cắt thiếu dữ liệu để “tối ưu” có thể làm domain đánh giá sai. Chọn dữ liệu theo **bất biến cần bảo vệ**, không theo tiện lợi của một câu query hiện tại.

## 5. Bước 2 — Gọi hành vi miền, không thay domain bằng CRUD

Hãy mô hình hóa `Enrollment` như một aggregate đơn giản. Đoạn mã sau tự chứa các bất biến cơ bản nhưng không phụ thuộc vào database:

```ts
// enrollment/domain/enrollment.ts
export type EnrollmentStatus = "ACTIVE" | "COMPLETED" | "CANCELLED";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  learnerId: string;
  requiredLessonIds: readonly string[];
  completedLessonIds: readonly string[];
  status: EnrollmentStatus;
}>;

export type RecordCompletionDecision =
  | Readonly<{ kind: "REJECTED"; reason: "UNKNOWN_LESSON" | "CANCELLED" }>
  | Readonly<{ kind: "UNCHANGED" }>
  | Readonly<{ kind: "UPDATED"; becameCompleted: boolean }>;

export class Enrollment {
  private readonly enrollmentId: string;
  private readonly ownerId: string;
  private readonly required: Set<string>;
  private readonly completed: Set<string>;
  private currentStatus: EnrollmentStatus;

  private constructor(snapshot: EnrollmentSnapshot) {
    const { id, learnerId, requiredLessonIds, completedLessonIds, status } =
      snapshot;
    if (!id.trim() || !learnerId.trim() ||
        !requiredLessonIds.length ||
        requiredLessonIds.some((lessonId) => !lessonId.trim()) ||
        new Set(requiredLessonIds).size !== requiredLessonIds.length) {
      throw new Error("Invalid enrollment identity or required lessons");
    }

    const required = new Set(requiredLessonIds);
    const completed = new Set(completedLessonIds);
    if (completed.size !== completedLessonIds.length ||
        completedLessonIds.some((lessonId) => !required.has(lessonId))) {
      throw new Error("Invalid completed lessons");
    }

    const allDone = required.size === completed.size;
    if (allDone !== (status === "COMPLETED")) {
      throw new Error("Enrollment status conflicts with progress");
    }

    this.enrollmentId = id;
    this.ownerId = learnerId;
    this.required = required;
    this.completed = completed;
    this.currentStatus = status;
  }

  static restore(snapshot: EnrollmentSnapshot): Enrollment {
    return new Enrollment(snapshot);
  }

  get learnerId(): string {
    return this.ownerId;
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  recordLessonCompletion(lessonId: string): RecordCompletionDecision {
    if (this.currentStatus === "CANCELLED") {
      return { kind: "REJECTED", reason: "CANCELLED" };
    }
    if (!this.required.has(lessonId)) {
      return { kind: "REJECTED", reason: "UNKNOWN_LESSON" };
    }
    if (this.completed.has(lessonId)) {
      return { kind: "UNCHANGED" };
    }

    // Mọi học phần của lượt COMPLETED phải đã nằm trong tập completed.
    // Vì vậy nhánh thay đổi này chỉ xảy ra với trạng thái ACTIVE.
    this.completed.add(lessonId);
    const becameCompleted = this.completed.size === this.required.size;
    if (becameCompleted) {
      this.currentStatus = "COMPLETED";
    }
    return { kind: "UPDATED", becameCompleted };
  }

  snapshot(): EnrollmentSnapshot {
    return {
      id: this.enrollmentId,
      learnerId: this.ownerId,
      requiredLessonIds: [...this.required],
      completedLessonIds: [...this.completed],
      status: this.currentStatus
    };
  }
}
```

**Điều domain tự bảo vệ:**

- Không ghi một học phần không thuộc lượt ghi danh.
- Không thay đổi tiến độ của lượt đã hủy.
- Không tăng tiến độ khi nhận lại cùng học phần.
- Khi học phần cuối cùng hoàn thành, trạng thái và tiến độ được đổi **cùng một hành vi**.
- Không phục hồi aggregate từ snapshot có trạng thái `COMPLETED` mà thiếu học phần bắt buộc.
- Bên ngoài chỉ nhận bản sao mảng qua `snapshot()`; không thể sửa trực tiếp các tập `Set` riêng tư.

Ví dụ giả định danh sách học phần bắt buộc được chốt cho mỗi lượt. Nếu chương trình cho phép đổi phiên bản học phần giữa kỳ, cần một lệnh nghiệp vụ riêng để cập nhật yêu cầu và điều chỉnh quy tắc nhất quán.

### 5.1. Vì sao không đặt logic vào use case?

Đoạn sau là một anti-pattern:

```ts
// KHÔNG nên làm như sau:
const record = await database.enrollments.find(id);
record.completedLessonIds.push(lessonId);
if (record.completedLessonIds.length === record.requiredLessonIds.length) {
  record.status = "COMPLETED";
}
await database.enrollments.save(record);
```

Nó có thể ghi bài không thuộc danh sách, đếm trùng, bỏ qua trạng thái hủy và truyền ORM record vào application. Khi một event consumer hoặc một CLI command cùng cập nhật tiến độ, những luồng khác có thể lặp lại công thức theo cách không nhất quán.

Thay vào đó, application gọi `aggregate.recordLessonCompletion(lessonId)` và sử dụng **quyết định domain** để biết có nên lưu và phát sinh sự kiện hay không.

## 6. Bước 3 — Lưu aggregate qua port có cam kết rõ

Application cần lưu **toàn bộ thay đổi liên quan** như một đơn vị có kiểm soát đồng thời. Ta định nghĩa các kiểu port ở tầng application:

```ts
// enrollment/application/complete-lesson.ts
import { Enrollment } from "../domain/enrollment";

export type LoadedEnrollment = Readonly<{
  aggregate: Enrollment;
  version: number;
}>;

export type EnrollmentCompletedEvent = Readonly<{
  type: "EnrollmentCompleted";
  enrollmentId: string;
}>;

export type SaveEnrollment = Readonly<{
  aggregate: Enrollment;
  expectedVersion: number;
  events: readonly EnrollmentCompletedEvent[];
}>;

export interface EnrollmentRepository {
  loadById(enrollmentId: string): Promise<LoadedEnrollment | null>;

  // Khi SAVED: lưu đầy đủ aggregate và các sự kiện outbox
  // trong cùng transaction; tăng version đúng một lần.
  // Khi version đã đổi: không ghi gì và trả VERSION_CONFLICT.
  save(command: SaveEnrollment): Promise<"SAVED" | "VERSION_CONFLICT">;
}
```

**`expectedVersion`** là phiên bản của aggregate khi vừa tải. Nó phục vụ **optimistic concurrency control**: tại thời điểm lưu, adapter chỉ chấp nhận ghi nếu bản ghi trong nguồn dữ liệu vẫn có version đó.

**`events`** là các sự kiện nghiệp vụ mà use case yêu cầu ghi nhận. Trong ví dụ, `EnrollmentCompleted` chỉ được đưa vào khi domain báo **vừa hoàn tất**. Adapter lưu event vào transactional outbox trong cùng transaction với aggregate. Publisher đọc outbox rồi chuyển cho hệ thống chứng chỉ **sau khi commit**, không gọi thẳng hệ thống chứng chỉ từ aggregate.

**Hợp đồng port cần đủ ngữ nghĩa:** `SAVED` có nghĩa dữ liệu cần thiết đã được cam kết theo thiết kế lưu trữ; `VERSION_CONFLICT` nghĩa trạng thái chưa được lưu do có thay đổi đồng thời. Một lỗi kết nối, lỗi transaction hoặc kết quả commit chưa chắc chắn không nên bị lặng lẽ chuyển thành `VERSION_CONFLICT`.

## 7. Use case hoàn chỉnh: load → domain behavior → save

Khi đã có domain và port, toàn bộ điều phối có thể được thể hiện trong một interactor:

```ts
// enrollment/application/complete-lesson.ts (tiếp)
export type CompleteLessonInput = Readonly<{
  enrollmentId: string;
  lessonId: string;
  authenticatedLearnerId: string;
}>;

export type CompleteLessonResult =
  | Readonly<{ kind: "NOT_FOUND" | "FORBIDDEN" | "ALREADY_RECORDED" }>
  | Readonly<{ kind: "REJECTED"; reason: "UNKNOWN_LESSON" | "CANCELLED" }>
  | Readonly<{ kind: "RECORDED" | "ENROLLMENT_COMPLETED" | "CONFLICT" }>;

export class CompleteLesson {
  constructor(private readonly repository: EnrollmentRepository) {}

  async execute(input: CompleteLessonInput): Promise<CompleteLessonResult> {
    // Bước 1: Load qua port do application sở hữu.
    const loaded = await this.repository.loadById(input.enrollmentId);
    if (loaded === null) return { kind: "NOT_FOUND" };

    // Kiểm tra quyền ứng dụng trên danh tính đã xác thực.
    if (loaded.aggregate.learnerId !== input.authenticatedLearnerId) {
      return { kind: "FORBIDDEN" };
    }

    // Bước 2: Yêu cầu aggregate áp dụng quy tắc nghiệp vụ.
    const decision = loaded.aggregate.recordLessonCompletion(input.lessonId);
    if (decision.kind === "REJECTED") {
      return { kind: "REJECTED", reason: decision.reason };
    }
    if (decision.kind === "UNCHANGED") {
      return { kind: "ALREADY_RECORDED" };
    }

    // Chỉ lần đầu chuyển sang COMPLETED mới sinh sự kiện hoàn tất.
    const events: readonly EnrollmentCompletedEvent[] =
      decision.becameCompleted
        ? [{
            type: "EnrollmentCompleted",
            enrollmentId: input.enrollmentId
          }]
        : [];

    // Bước 3: Commit nguyên tử aggregate + outbox theo version đã đọc.
    const result = await this.repository.save({
      aggregate: loaded.aggregate,
      expectedVersion: loaded.version,
      events
    });
    if (result === "VERSION_CONFLICT") {
      return { kind: "CONFLICT" };
    }

    return {
      kind: decision.becameCompleted
        ? "ENROLLMENT_COMPLETED"
        : "RECORDED"
    };
  }
}
```

### 7.1. Đọc từng nhánh của use case

1. **Không tìm thấy:** không gọi domain và không lưu.
2. **Không có quyền:** không thay đổi trạng thái; quyết định quyền nằm ở application dựa trên danh tính đáng tin.
3. **Domain từ chối:** không có tác dụng phụ và trả lý do nghiệp vụ.
4. **Lệnh trùng:** domain trả `UNCHANGED`, use case không gọi repository.save; điều này tránh phát lại sự kiện hoàn tất.
5. **Domain cập nhật:** use case chuẩn bị sự kiện nếu có chuyển trạng thái và yêu cầu lưu.
6. **Commit xung đột:** không được trả `RECORDED` vì thay đổi của request này chưa được cam kết.
7. **Commit thành công:** trả trạng thái ứng dụng dựa trên quyết định domain và cam kết của repository.

Use case không import `PrismaClient`, `Express.Request`, thư viện gửi email hoặc SDK chứng chỉ. Nó **không tự sửa collection của aggregate**, **không viết SQL**, **không gọi hệ thống chứng chỉ**. Đó là lợi ích trực tiếp của việc tách đúng ranh giới.

### 7.2. Trách nhiệm của use case không chỉ là gọi ba phương thức

Ngoài ba bước cốt lõi, use case có thể quản lý quyền thao tác, thứ tự các hành động, lựa chọn transaction boundary qua port, diễn giải kết quả có nghĩa và quyết định tác dụng phụ nào cần được ghi nhận. Nó có thể điều phối nhiều aggregate hoặc nhiều port nếu yêu cầu xác nhận điều đó.

Điều **không nên làm** là đặt quy tắc bất biến của aggregate thành các điều kiện trùng lặp trong use case. Nếu phần điều phối bắt đầu chứa nhiều phép tính về trạng thái và các transition chỉ thuộc một aggregate, đó là tín hiệu chuyển hành vi về domain.

## 8. Persistence adapter cam kết atomicity và concurrency

Đây là nơi phân biệt **một lời gọi `save` trên interface** với **một giao dịch thật sự an toàn**.

Giả sử data model được lưu bằng hai bảng `enrollments` và `enrollment_lesson_completions`; bảng thứ ba `outbox_events` giữ sự kiện cho hệ thống khác. Một adapter triển khai `EnrollmentRepository.save` có thể:

1. Bắt đầu transaction.
2. Kiểm tra và cập nhật root bằng điều kiện `id = ? AND version = expectedVersion`; tăng version.
3. Lưu tập tiến độ tương ứng với snapshot mới của aggregate **trong cùng transaction**.
4. Ghi các outbox event được yêu cầu, với một event ID hoặc cơ chế chống trùng phù hợp.
5. Commit; nếu bước nào thất bại, rollback. Nếu version không khớp, rollback và trả `VERSION_CONFLICT`.

Mã giả dưới đây chỉ mô tả hợp đồng của transaction; không phải API của một ORM cụ thể:

```ts
// enrollment/adapters/persistence/sql-enrollment-repository.ts
// Các type Database/Transaction/VersionConflict được giả định tại adapter.
async function saveEnrollmentAtomically(
  db: Database,
  command: SaveEnrollment
): Promise<"SAVED" | "VERSION_CONFLICT"> {
  try {
    await db.transaction(async (tx) => {
      const snapshot = command.aggregate.snapshot();
      const affected = await tx.updateEnrollmentIfVersionMatches({
        id: snapshot.id,
        expectedVersion: command.expectedVersion,
        nextVersion: command.expectedVersion + 1,
        status: snapshot.status
      });
      if (affected !== 1) {
        throw new VersionConflict();
      }

      await tx.replaceCompletedLessons(
        snapshot.id,
        snapshot.completedLessonIds
      );
      for (const event of command.events) {
        await tx.appendOutboxEvent(event);
      }
    });
    return "SAVED";
  } catch (error) {
    if (error instanceof VersionConflict) {
      return "VERSION_CONFLICT";
    }
    throw error;
  }
}
```

**Đây là mã giả ở lớp adapter.** Trong hiện thực cụ thể, `Database`, `SaveEnrollment`, `VersionConflict` và các phương thức trên `tx` phải được định nghĩa/import; driver/ORM phải hỗ trợ transaction thực và việc rollback khi callback ném exception. `replaceCompletedLessons` phải có thao tác ghi được bảo vệ trong cùng transaction, không gây mất dữ liệu của một commit hợp lệ khác.

### 8.1. Vì sao load rồi save chưa đủ?

Hai request A và B có thể cùng đọc version 5:

| Thời điểm | Request A | Request B |
| --- | --- | --- |
| T1 | Tải lượt, version 5 | Tải lượt, version 5 |
| T2 | Ghi học phần L1 vào snapshot riêng | Ghi học phần L2 vào snapshot riêng |
| T3 | Commit version 5 → 6 thành công | Chưa commit |
| T4 | — | Thử commit với expectedVersion = 5, bị xung đột |
| T5 | — | Có thể tải lại version 6 và áp dụng L2 nếu nghiệp vụ cho phép |

Nếu B ghi đè snapshot version 5 mà không kiểm tra version, tiến độ L1 của A có thể mất (*lost update*). Domain chỉ bảo vệ trạng thái của một instance trong bộ nhớ; **repository adapter phải bảo vệ trạng thái khi nhiều instance cạnh tranh**.

```mermaid
sequenceDiagram
    participant Client as HTTP Adapter
    participant UC as CompleteLesson
    participant Repo as EnrollmentRepository
    participant Domain as Enrollment
    Client->>UC: execute(enrollmentId, lessonId, authenticatedLearnerId)
    UC->>Repo: loadById(enrollmentId)
    Repo-->>UC: aggregate + version 5
    UC->>Domain: recordLessonCompletion(lessonId)
    Domain-->>UC: UPDATED / becameCompleted
    UC->>Repo: save(aggregate, expectedVersion=5, events)
    alt Commit thành công
        Repo-->>UC: SAVED
        UC-->>Client: RECORDED / ENROLLMENT_COMPLETED
    else Có request khác thay version
        Repo-->>UC: VERSION_CONFLICT
        UC-->>Client: CONFLICT
    end
```

### 8.2. Khi nào và cách nào retry?

Ứng dụng có thể trả `CONFLICT` để client thực hiện yêu cầu lại, hoặc triển khai retry có giới hạn trong một lớp điều phối. Khi retry, **phải tải lại aggregate và gọi lại hành vi domain trên trạng thái mới**, không gửi nguyên snapshot cũ. Với hành vi “ghi học phần đã hoàn thành”, lần gọi lại có thể trở thành `ALREADY_RECORDED` nếu request khác vừa lưu cùng học phần.

Không được retry mù quáng một hành động có tác dụng phụ ngoài như thu phí, hoàn tiền hoặc gửi email. Khi kết quả commit/remote call không rõ do mất phản hồi, cần idempotency key, đối soát hoặc trạng thái trung gian theo hợp đồng nghiệp vụ.

### 8.3. Transaction nội bộ không bao trùm dịch vụ bên ngoài

Việc lưu `Enrollment` và outbox trong một transaction SQL **không làm** hệ thống cấp chứng chỉ tham gia transaction. Publisher có thể xử lý sau commit và có thể gửi trùng nếu mất xác nhận. Consumer phải có chiến lược idempotency theo event ID hoặc khóa nghiệp vụ.

Vì vậy `ENROLLMENT_COMPLETED` nghĩa **lượt ghi danh đã được lưu là hoàn tất và sự kiện cần phát đã được ghi nhận bền vững**, **không** đồng nghĩa PDF chứng chỉ đã được tạo hoặc email đã gửi thành công.

## 9. Inbound adapter và composition root

### 9.1. Controller chuyển giao thức, không tự xử lý nghiệp vụ

Một inbound adapter có thể nhận thông tin đã được xác thực và biến nó thành command:

```ts
// enrollment/adapters/http/complete-lesson-controller.ts
import { type CompleteLesson } from "../../application/complete-lesson";

type AuthenticatedHttpInput = Readonly<{
  sessionLearnerId: string;
  routeEnrollmentId: string;
  routeLessonId: string;
}>;

export class CompleteLessonController {
  constructor(private readonly useCase: CompleteLesson) {}

  async handle(request: AuthenticatedHttpInput) {
    return this.useCase.execute({
      enrollmentId: request.routeEnrollmentId,
      lessonId: request.routeLessonId,
      authenticatedLearnerId: request.sessionLearnerId
    });
  }
}
```

Ví dụ không chứa cụ thể `Express.Request` hoặc `FastifyRequest` để tập trung vào nhiệm vụ ánh xạ. HTTP adapter thật phải xác thực định dạng, trích xuất danh tính từ middleware tin cậy, phân quyền theo chính sách và chuyển kết quả sang status/response thích hợp.

Một lựa chọn ánh xạ tham khảo:

| Kết quả use case | HTTP mapping có thể dùng |
| --- | --- |
| `RECORDED`, `ENROLLMENT_COMPLETED` | 200 OK hoặc 204 No Content |
| `ALREADY_RECORDED` | 200 OK để hành động lặp idempotent |
| `NOT_FOUND` | 404 Not Found |
| `FORBIDDEN` | 403 Forbidden hoặc 404 để không lộ resource |
| `UNKNOWN_LESSON`, `CANCELLED` | 409 Conflict hoặc lỗi miền thích hợp |
| `CONFLICT` | 409 Conflict kèm hướng xử lý retry |
| Lỗi database/network tạm thời | Phản hồi lỗi dịch vụ theo chính sách quan sát và retry |

Các mapping trên phụ thuộc hợp đồng API thực tế; use case không cần biết số 200/403/409 hoặc định dạng JSON.

### 9.2. Composition root là nơi biết adapter cụ thể

```ts
// bootstrap/main.ts — minh họa wiring, không phải chương trình đầy đủ
const repository = new SqlEnrollmentRepository(databaseConnection);
const completeLesson = new CompleteLesson(repository);
const controller = new CompleteLessonController(completeLesson);
```

Những concrete class và connection được cấu hình tại vùng ngoài. Nếu sau này thay SQL adapter hoặc tạo event consumer gọi cùng use case, chính sách domain không cần import công nghệ mới.

## 10. Kiểm thử use case bằng fake repository

Test use case nên xác minh **trình tự điều phối và những nhánh ra quyết định**, không kiểm tra câu SQL hoặc HTTP status. Ta dùng fake port để không phải khởi chạy database. Các test dưới đây sử dụng Node.js test runner và TypeScript; chúng có thể chạy sau khi dự án cấu hình công cụ chuyển đổi TypeScript phù hợp.

### 10.1. Chuẩn bị aggregate cho test

```ts
// enrollment/application/complete-lesson.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import { Enrollment } from "../domain/enrollment";
import {
  CompleteLesson,
  type EnrollmentRepository
} from "./complete-lesson";

function sampleEnrollment(completed: readonly string[] = []) {
  return Enrollment.restore({
    id: "enr-1",
    learnerId: "learner-1",
    requiredLessonIds: ["L1", "L2"],
    completedLessonIds: completed,
    status: completed.length === 2 ? "COMPLETED" : "ACTIVE"
  });
}

const input = {
  enrollmentId: "enr-1",
  lessonId: "L2",
  authenticatedLearnerId: "learner-1"
} as const;
```

### 10.2. Đủ điều kiện: gọi domain rồi commit đúng version

```ts
test("lưu tiến độ mới nhưng chưa phát sự kiện hoàn tất", async () => {
  const aggregate = sampleEnrollment();
  let saves = 0;
  const repository: EnrollmentRepository = {
    loadById: async () => ({ aggregate, version: 7 }),
    save: async ({ aggregate, expectedVersion, events }) => {
      saves++;
      assert.equal(expectedVersion, 7);
      assert.equal(aggregate.status, "ACTIVE");
      assert.deepEqual(aggregate.snapshot().completedLessonIds, ["L2"]);
      assert.deepEqual(events, []);
      return "SAVED";
    }
  };

  const result = await new CompleteLesson(repository).execute(input);
  assert.deepEqual(result, { kind: "RECORDED" });
  assert.equal(saves, 1);
});
```

### 10.3. Bài cuối: lưu event trong cùng thao tác

```ts
test("bài cuối chuyển sang COMPLETED và lưu đúng một event", async () => {
  const aggregate = sampleEnrollment(["L1"]);
  let saves = 0;
  const repository: EnrollmentRepository = {
    loadById: async () => ({ aggregate, version: 8 }),
    save: async ({ aggregate, events }) => {
      saves++;
      assert.equal(aggregate.status, "COMPLETED");
      assert.deepEqual(events, [{
        type: "EnrollmentCompleted",
        enrollmentId: "enr-1"
      }]);
      return "SAVED";
    }
  };

  const result = await new CompleteLesson(repository).execute(input);
  assert.deepEqual(result, { kind: "ENROLLMENT_COMPLETED" });
  assert.equal(saves, 1);
});
```

### 10.4. Lệnh lặp không gọi save

```ts
test("học phần đã ghi không tạo commit hoặc sự kiện mới", async () => {
  const repository: EnrollmentRepository = {
    loadById: async () => ({
      aggregate: sampleEnrollment(["L1", "L2"]),
      version: 9
    }),
    save: async () => {
      throw new Error("Save must not run for duplicate completion");
    }
  };
  assert.deepEqual(
    await new CompleteLesson(repository).execute(input),
    { kind: "ALREADY_RECORDED" }
  );
});
```

### 10.5. Quyền cập nhật và xung đột được kiểm tra ở ứng dụng

```ts
test("khác học viên sở hữu thì không ghi tiến độ", async () => {
  const repository: EnrollmentRepository = {
    loadById: async () => ({
      aggregate: sampleEnrollment(),
      version: 1
    }),
    save: async () => {
      throw new Error("Should not save when forbidden");
    }
  };
  const result = await new CompleteLesson(repository).execute({
    ...input,
    authenticatedLearnerId: "learner-other"
  });
  assert.deepEqual(result, { kind: "FORBIDDEN" });
});

test("không báo thành công khi repository phát hiện version conflict", async () => {
  const repository: EnrollmentRepository = {
    loadById: async () => ({
      aggregate: sampleEnrollment(["L1"]),
      version: 4
    }),
    save: async () => "VERSION_CONFLICT"
  };
  assert.deepEqual(
    await new CompleteLesson(repository).execute(input),
    { kind: "CONFLICT" }
  );
});
```

Fake repository giúp test phản hồi, số lần commit, expected version và event sinh ra. Nó **không chứng minh** SQL thực có transaction, outbox hoặc version check đúng. Cần test tích hợp cho các cam kết đó.

### 10.6. Những integration test không nên bỏ qua

| Tình huống | Điều cần chứng minh |
| --- | --- |
| Hai request cùng tải version cũ | Một commit thành công, commit còn lại trả xung đột; không mất tiến độ |
| Lỗi ở bước ghi outbox sau khi sửa progress | Transaction rollback toàn bộ, không báo thành công |
| Cập nhật học phần cuối và outbox | Trạng thái `COMPLETED` và event cùng được commit |
| Lỗi database lúc load | Adapter không trả `null` như thể không tìm thấy |
| Sự kiện được publisher gửi lại | Consumer xử lý trùng theo hợp đồng, không cấp chứng chỉ nhiều lần ngoài ý muốn |
| Dữ liệu snapshot trong database sai bất biến | Adapter/domain phát hiện và báo lỗi thích hợp, không âm thầm sửa trạng thái |

## 11. Phân biệt lỗi nghiệp vụ, xung đột và lỗi kỹ thuật

Một use case dễ bị viết sai khi mọi lỗi đều được trả về dưới cùng một loại `false` hoặc một exception chung.

**Nhóm 1 — Kết quả nghiệp vụ dự kiến:** học phần không thuộc lượt, lượt đã hủy, người dùng không đủ quyền. Domain và application có thể trả **result type** có tên rõ.

**Nhóm 2 — Xung đột đồng thời:** dữ liệu đã thay đổi trong lúc thực hiện. Có thể biểu diễn `CONFLICT` để client tải lại hoặc use case thực hiện retry có giới hạn. Nó không đồng nghĩa với domain từ chối hành vi trên trạng thái mới.

**Nhóm 3 — Lỗi hạ tầng:** mất kết nối SQL, timeout, quá quota, transaction không xác định kết quả. Adapter chuyển loại lỗi phù hợp; application hoặc lớp biên xử lý theo chính sách retry/giám sát. Không tự động biến lỗi này thành `NOT_FOUND` hay `ALREADY_RECORDED`.

**Nhóm 4 — Vi phạm bất biến hoặc dữ liệu hỏng:** snapshot không hợp lệ, version không nhất quán hoặc trạng thái không thể khôi phục. Đây là tín hiệu cần xử lý lỗi và điều tra dữ liệu; không trả kết quả nghiệp vụ thành công giả.

### 11.1. Tác dụng phụ và idempotency

Đối với ví dụ tiến độ học tập, `recordLessonCompletion` có thể nhận lại cùng học phần mà không đổi trạng thái. Nhưng sự lặp lại ở tầng mạng vẫn cần nghĩ về các trạng thái **đã commit nhưng mất phản hồi**.

Khi client retry, request mới tải lại aggregate; nếu học phần đã có, nó trả `ALREADY_RECORDED`. Đây là hành vi hợp lý nếu sản phẩm xem lệnh lặp như “đảm bảo học phần đã ghi”, không đòi hỏi luôn trả cùng một response nguyên văn. Nếu yêu cầu trả chính xác cùng receipt cho một mã yêu cầu, cần lưu thêm idempotency key và kết quả đã cam kết.

Không nên kết luận “dùng aggregate thì tự động exactly-once”. Việc ghi event và chuyển event qua message broker vẫn cần thiết kế delivery/dedup cụ thể.

### 11.2. Lưu kết quả rồi mới làm việc bên ngoài

Một thiết kế nguy hiểm là:

```ts
// KHÔNG nên làm: có thể báo hoàn tất trước khi lưu thành công
await certificateApi.issueCertificate(enrollmentId);
await repository.save(enrollment);
```

Nếu bước lưu thất bại, chứng chỉ có thể đã cấp nhưng lượt ghi danh chưa hoàn tất. Dùng outbox hoặc một quy trình có trạng thái trung gian theo cam kết của sản phẩm sẽ cho phép phục hồi và đối soát rõ hơn. Không giả định một database transaction có thể tự rollback lời gọi HTTP của dịch vụ khác.

## 12. Ba mức độ phức tạp của một use case

Không phải mọi use case đều cần load một aggregate, gọi domain và lưu vào SQL. Ba trường hợp sau giúp tránh sao chép máy móc:

| Bối cảnh | Phần điều phối phù hợp | Ranh giới cần chú ý |
| --- | --- | --- |
| **Tính toán thuần túy:** báo giá đơn hàng từ input đã xác thực | Gọi domain policy và trả output; không có bước lưu | HTTP/CLI adapter tách khỏi domain, chưa cần repository |
| **Cập nhật một aggregate:** hoàn tất học phần | Load → domain behavior → save kèm version/outbox nếu cần | Invariant, atomicity, concurrency và application port |
| **Workflow nhiều hệ thống:** yêu cầu hoàn tiền hoặc cấp chứng chỉ | Load nhiều dữ kiện → quyết định miền → ghi yêu cầu/trạng thái trung gian → kích hoạt xử lý ngoài | Transaction không trải qua network; idempotency, lỗi từng phần, saga/outbox khi thích hợp |

### 12.1. Kết quả của read-only use case

Một use case xem tiến độ có thể chỉ gọi query port rồi chuyển thành output DTO. Không cần khôi phục aggregate đầy đủ nếu chỉ lấy danh sách trang dữ liệu. Điều này không vi phạm Clean Architecture, miễn query adapter không làm lộ ORM/SDK DTO vào ứng dụng.

### 12.2. Khi có nhiều aggregate hoặc transaction boundary

Nếu một use case cần điều chỉnh nhiều aggregate độc lập, nên xác định ai sở hữu bất biến chung và các bước có thể mất kết nối giữa chừng. Một transaction SQL chạm nhiều aggregate có thể tồn tại nếu cùng kho và được thiết kế có chủ đích, nhưng việc nhiều hệ thống ngoài cùng thực hiện tác dụng phụ không trở thành atomic chỉ nhờ use case gọi tuần tự.

Khi phải dùng workflow nhiều bước, mô hình **trạng thái trung gian, lệnh lặp an toàn, event và cơ chế bù trừ/đối soát** là một phần của thiết kế nghiệp vụ/ứng dụng. Không đưa logic retry và giao thức cụ thể của từng vendor vào entity.

## 13. Những anti-pattern thường gặp

| Anti-pattern | Vì sao không tốt? | Hướng sửa |
| --- | --- | --- |
| **Fat controller** đọc SQL, kiểm tra tiến độ và sửa trạng thái | Coupling với HTTP/framework; nhiều giao diện sẽ lặp policy | Controller ánh xạ input/output, gọi use case |
| **Anemic domain + God use case** tự sửa nhiều trường và tính mọi bất biến | Quy tắc không được bảo vệ bởi aggregate, dễ bị bỏ qua ở luồng khác | Đưa hành vi thuộc entity về entity/aggregate |
| **Use case import ORM model** | Application phụ thuộc schema và SDK database | Port trả domain aggregate/value hoặc DTO phù hợp |
| **Repository chứa điều kiện nghiệp vụ** như hoàn tất khóa học | Quy tắc phụ thuộc SQL và khó unit test | Repository lưu/đọc; aggregate quyết định trạng thái |
| **Bất kỳ `save()` nào cũng coi là thành công** | Che giấu race condition và lost update | Kiểm tra version, transaction và kết quả commit |
| **Phát event trước commit** | Bên nhận có thể xử lý sự kiện của trạng thái chưa tồn tại | Ghi outbox cùng transaction, phát sau commit |
| **Bắt mọi lỗi và trả `NOT_FOUND`** | Sự cố database bị hiểu sai là không có dữ liệu | Tách kết quả nghiệp vụ khỏi lỗi hạ tầng |
| **Mỗi method là một interface** | Tăng lớp gián tiếp, không phải lúc nào cũng giảm coupling | Chỉ tạo port nơi có phụ thuộc ngoại vi/năng lực được xác nhận |
| **Retry toàn bộ workflow không có kiểm soát** | Dễ gửi email/thu tiền trùng hoặc ghi chồng dữ liệu | Lệnh idempotent, version, outbox và trạng thái rõ |
| **Gọi luôn SDK ngoài trong domain** | Vi phạm Dependency Rule, test chậm, lỗi mạng lan vào chính sách | Application điều phối qua port, adapter gọi SDK |

### 13.1. Một cách nhận diện use case thực sự

Use case không nhất thiết cần hàng trăm dòng code. Hãy xem nó có xác định được **mục tiêu tác nhân, chuỗi bước ứng dụng, quyền điều phối I/O, kết quả và điều kiện hoàn thành** không. Nếu chỉ bọc một hàm tính toán thuần túy và không có thêm trách nhiệm thật, một function đơn giản có thể đủ; không cần class service và DI container chỉ vì sơ đồ tham chiếu có vòng Use Cases.

## 14. Quy trình xây use case từ yêu cầu nghiệp vụ

**Bước 1 — Xác định actor và mục tiêu.** Ví dụ: “Học viên đã xác thực muốn ghi hoàn thành học phần L thuộc lượt E.” Không bắt đầu bằng lời gọi database.

**Bước 2 — Liệt kê kết quả và hậu điều kiện.** Trạng thái nào được coi là thành công, từ chối, lệnh lặp hoặc xung đột? Sau thành công, dữ liệu nào phải tồn tại?

**Bước 3 — Tách dữ kiện cần tải và nguồn sự thật.** Với tiến độ, cần trạng thái Enrollment; với thanh toán, có thể cần dữ kiện payment từ một nguồn khác. Không đưa full ORM row vào core nếu chỉ cần một phần có nghĩa.

**Bước 4 — Tìm bất biến và hành vi miền.** Quy tắc “đủ học phần thì COMPLETED” thuộc Enrollment; những giá trị bị quyết định bởi nhiều aggregate có thể thuộc domain service nếu không có chủ sở hữu tự nhiên.

**Bước 5 — Định nghĩa port ở phía cần I/O.** Repository/load/save trả dữ liệu phù hợp và có hợp đồng transaction/concurrency rõ. Không thiết kế từ danh sách API của vendor.

**Bước 6 — Viết luồng điều phối theo thứ tự cần thiết.** Load, xét quyền, gọi domain, rẽ nhánh theo decision, save và trả result. Giữ phần này dễ đọc như một kịch bản nghiệp vụ.

**Bước 7 — Bảo đảm lưu trữ ở adapter.** Atomicity, unique constraint, version check, outbox và xử lý lỗi giao thức thuộc thành phần thực thi I/O. Application phải biết *cam kết nào được thực hiện*, nhưng không biết câu SQL.

**Bước 8 — Viết unit test và integration test đúng nơi.** Fake repository kiểm tra kịch bản; database thật kiểm tra transaction và concurrency; HTTP adapter kiểm tra mapping/authorization.

**Bước 9 — Rà soát Dependency Rule và khả năng thay đổi.** Thử thay HTTP bằng CLI, SQL bằng adapter khác hoặc thêm tác nhân gọi từ event. Nếu chính sách không cần đổi khi chỉ đổi cơ chế, boundary đang có giá trị.

## 15. Bài tập: xác nhận hủy đặt chỗ trong nền tảng học tập

Một nền tảng cho học viên đăng ký buổi hướng dẫn trực tuyến. Mỗi `Booking` có trạng thái `CONFIRMED` hoặc `CANCELLED`. Yêu cầu:

- Chỉ học viên sở hữu booking hoặc quản trị viên được ủy quyền mới có thể hủy.
- Lệnh hủy chỉ có tác dụng với booking `CONFIRMED`; hủy lại booking đã hủy không tạo thêm thay đổi.
- Khi hủy thành công, một suất trống phải được trả về cho buổi học.
- Hệ thống gửi thông báo sau khi trạng thái hủy đã được cam kết.
- Một request khác có thể đồng thời cập nhật booking hoặc giữ chỗ cuối cùng.

**Nhiệm vụ:**

1. Xác định input/output của use case `CancelBooking`, kể cả trường hợp người gọi không đủ quyền và cập nhật xung đột.
2. Chỉ ra các dữ kiện cần load và port cần thiết.
3. Quy tắc nào thuộc entity `Booking`, quy tắc nào có thể thuộc aggregate quản lý sức chứa?
4. Đề xuất thứ tự gọi domain và lưu dữ liệu để không hủy booking mà quên trả chỗ.
5. Phân biệt hủy booking với gửi email; đề xuất cơ chế khi notification provider lỗi.
6. Viết giả lập hai unit test dùng fake port và nêu integration test chống cập nhật đồng thời.

### 15.1. Gợi ý hướng giải

**Không nên mặc định** mỗi booking tự tăng số ghế bằng cách gọi một SDK từ entity. Có thể có hai hướng hợp lý tùy ranh giới nhất quán:

- Nếu chính sách “booking và suất giữ chỗ là một trạng thái phải đổi nguyên tử” cùng ở một database/ràng buộc, thiết kế một aggregate hoặc một transaction boundary có chủ sở hữu rõ. Use case tải trạng thái, gọi hành vi hủy có kiểm tra, rồi commit booking và thay đổi chỗ trong cùng đơn vị nguyên tử.
- Nếu `Booking` và `SessionCapacity` là hai aggregate/hệ thống độc lập, use case cần một workflow có trạng thái trung gian, bước bù trừ hoặc cơ chế cấp phát/nhả chỗ idempotent. Không thể giả định hai lời gọi `save` qua hai hệ thống ngoài tạo thành một transaction chung.

Domain `Booking.cancel()` bảo vệ chuyển trạng thái; use case kiểm tra actor, điều phối việc nhả chỗ và lưu kết quả theo cam kết. Outbound adapter đảm bảo version/transaction tại điểm ghi. Email được ghi nhận qua outbox/event sau commit để tránh phụ thuộc đồng bộ vào nhà cung cấp thông báo.

Unit test nên xác nhận: người không có quyền không gọi ghi; yêu cầu hủy lặp không nhả thêm chỗ; xung đột không báo hủy thành công. Integration test nên chạy hai yêu cầu đồng thời hoặc giả lập lỗi bước ghi chỗ để chứng minh không mất tính nhất quán.

## 16. Checklist review luồng load → domain → save

- **Mục tiêu:** Use case có đại diện cho một hành động có nghĩa với actor không?
- **Dữ kiện:** Những gì cần đọc có đúng nguồn sự thật và đủ để kiểm tra bất biến không?
- **Quyền:** Danh tính có đến từ biên xác thực đáng tin, không phải client tự nhận không?
- **Domain:** Use case có gọi hành vi aggregate/domain service thay vì tự gán trạng thái hoặc tính lại bất biến không?
- **Kết quả:** Có phân biệt thành công, từ chối, lệnh lặp, xung đột và lỗi hạ tầng không?
- **Port:** Hợp đồng đọc/ghi có thuộc về phía cần năng lực, không lộ ORM/SDK/HTTP không?
- **Atomicity:** Các trạng thái nội bộ aggregate và outbox cần nhất quán có được commit cùng transaction không?
- **Concurrency:** Có version/lock/unique constraint thích hợp để chống ghi đè hoặc ghi trùng không?
- **Idempotency:** Lệnh gửi lại hoặc mất phản hồi sau commit được xử lý như thế nào?
- **Tác dụng phụ:** Có tránh gọi hệ thống ngoài trước khi biết commit thành công không?
- **Kiểm thử:** Đã có unit test cho các nhánh use case và integration test cho transaction/adapter chưa?
- **Dependency Rule:** Domain và application có tránh import framework, concrete SQL adapter, SDK và DTO vendor không?

## 17. Kết luận

Trong Clean Architecture, use case là nơi **điều phối một hành động ứng dụng hoàn chỉnh**: tải trạng thái phù hợp, kiểm tra quyền khi cần, yêu cầu entity/aggregate/domain service thực hiện hành vi, lưu thay đổi hợp lệ và trả kết quả có ý nghĩa. Use case **không thay domain quyết định bất biến** và **không thay adapter thực hiện I/O kỹ thuật**.

Đối với một command cập nhật aggregate, chuỗi **load → domain behavior → save** là mô hình dễ đọc và dễ kiểm thử, nhưng chỉ đáng tin khi hợp đồng lưu trữ nêu rõ tính nguyên tử, kiểm soát cập nhật đồng thời, xử lý lỗi và tác dụng phụ sau commit. Application sở hữu port; adapter hiện thực transaction/SQL/SDK; composition root lắp các thành phần theo Dependency Rule.

Hãy dùng câu hỏi sau để review một use case: **“Tôi có thể đọc `execute()` như một kịch bản nghiệp vụ ngắn, trong đó mọi quy tắc trạng thái quan trọng do domain bảo vệ, còn mọi cơ chế đọc/ghi được che phía sau hợp đồng có cam kết rõ ràng hay không?”**
