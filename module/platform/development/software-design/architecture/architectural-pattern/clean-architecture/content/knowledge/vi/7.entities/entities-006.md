# Kết hợp entity thành aggregate khi cần bảo vệ tính nhất quán

## 1. Vấn đề: các entity riêng lẻ chưa chắc bảo vệ được một quy tắc chung

Một nền tảng học tập lưu thông tin ghi danh khóa học. Mỗi lượt ghi danh có trạng thái `ACTIVE`, `COMPLETED` hoặc `CANCELLED`; mỗi học phần bắt buộc có trạng thái hoàn thành tương ứng. Quy tắc nghiệp vụ được xác nhận:

> Một lượt ghi danh chỉ được chuyển sang `COMPLETED` khi học viên đã hoàn thành **tất cả học phần bắt buộc** của lượt ghi danh đó.

Nếu hệ thống cho phép hai đoạn mã độc lập cập nhật trạng thái của các bảng `enrollments` và `lesson_completions`, một tiến trình có thể ghi `COMPLETED` trong khi một học phần vẫn chưa hoàn thành. Cơ sở dữ liệu chứa hai bản ghi riêng, nhưng **quy tắc nhất quán nghiệp vụ** nằm trên quan hệ giữa các bản ghi.

**Aggregate** là một cách thiết kế mô hình domain để bảo vệ các bất biến (invariants) cần nhất quán cùng nhau. Nó nhóm một hoặc nhiều entity/value object dưới một **aggregate root**, là điểm vào được phép thay đổi trạng thái của nhóm. Mục tiêu không phải tạo thêm lớp vỏ hoặc phản chiếu quan hệ bảng; mục tiêu là bảo đảm **mọi thao tác làm thay đổi trạng thái liên quan đều đi qua các quy tắc của một chủ thể nhất quán**.

Trong Clean Architecture, aggregate nằm ở phía chính sách nghiệp vụ. Use case điều phối hành động trên aggregate; repository port trình bày nhu cầu lưu/đọc của application; persistence adapter hiện thực giao dịch bằng SQL hoặc công nghệ khác. Domain không cần biết ORM, HTTP hay framework.

## 2. Entity, value object, aggregate và aggregate root

Các khái niệm này có vai trò khác nhau:

| Khái niệm | Vai trò chính | Ví dụ trong hệ thống học tập |
| --- | --- | --- |
| **Entity** | Có danh tính liên tục qua các lần thay đổi trạng thái; hành vi được gắn với danh tính và bất biến | `Enrollment` của một học viên ở một khóa học |
| **Value object** | Được mô tả bởi giá trị; thường bất biến, không cần danh tính độc lập | `EnrollmentId`, `LessonId`, `CompletionSummary` |
| **Aggregate** | Nhóm trạng thái/đối tượng phải giữ những bất biến nhất định nhất quán sau một lệnh nghiệp vụ | Lượt ghi danh và tiến độ các học phần bắt buộc thuộc lượt ấy |
| **Aggregate root** | Entity đại diện duy nhất cho việc truy cập và thay đổi nội bộ aggregate từ bên ngoài | `Enrollment` với các thao tác `recordLessonCompletion`, `cancel` |
| **Repository** | Cơ chế truy xuất và lưu trạng thái aggregate qua một hợp đồng do phía trong sở hữu | `EnrollmentStore.load` và `commit` |

Một aggregate **không nhất thiết phải chứa nhiều entity**. Một entity duy nhất có bất biến và vòng đời riêng đã có thể là một aggregate; cũng không phải mỗi entity đều cần một lớp `Aggregate` bao ngoài.

Một aggregate **không đồng nghĩa một bảng, một thư mục, một service hoặc một microservice**. Một aggregate có thể được lưu qua nhiều bảng trong cùng giao dịch; nhiều aggregate có thể cùng tồn tại trong một database; một service có thể phục vụ nhiều aggregate. Khi phân tích, hãy nhìn vào **quy tắc nhất quán và quyền sở hữu thay đổi**, không suy ra ranh giới từ sơ đồ quan hệ.

### 2.1. Bất biến (invariant) khác kiểm tra đầu vào

**Kiểm tra đầu vào** trả lời: dữ liệu yêu cầu có đúng định dạng hay không, ví dụ mã học phần không rỗng.

**Bất biến** trả lời: trạng thái nghiệp vụ nào luôn phải đúng sau một thao tác được cam kết, ví dụ:

- Không thể hoàn thành lượt ghi danh nếu chưa đủ học phần bắt buộc.
- Không thể ghi tiến độ mới cho lượt ghi danh đã bị hủy.
- Không thể chuyển một lượt đã hoàn tất về trạng thái đang học chỉ bằng việc ghi một trường.
- Một học phần không thuộc danh sách bắt buộc của lượt ghi danh không được tự động tính vào kết quả hoàn tất.

Kiểm tra định dạng có thể được thực hiện sớm ở inbound adapter. Bất biến cần được bảo vệ **trong domain tại nơi sở hữu trạng thái** và được đảm bảo tại ranh giới lưu khi có cập nhật đồng thời.

### 2.2. Phân biệt tính nhất quán tức thời và nhất quán cuối cùng

Trong bài này, **nhất quán tức thời** nghĩa là sau khi một lệnh nghiệp vụ cam kết thành công, trạng thái của aggregate không vi phạm bất biến đã định. Một thao tác ghi liên quan cần được lưu nguyên tử theo ranh giới transaction phù hợp.

**Nhất quán cuối cùng (eventual consistency)** có thể phù hợp cho những hệ thống/aggregate khác nhau, ví dụ chứng chỉ được cấp sau khi nhận sự kiện hoàn tất khóa học. Nhưng không thể dùng eventual consistency để biện minh cho việc một aggregate đã được cam kết ở trạng thái `COMPLETED` dù học phần bắt buộc còn thiếu, nếu nghiệp vụ quy định bất biến này phải đúng tức thời.

## 3. Xác định ranh giới aggregate từ các quyết định nghiệp vụ

Trước khi nhóm object, hãy ghi rõ các lệnh, trạng thái và những dữ liệu phải thay đổi cùng nhau.

### 3.1. Bảng quyết định của lượt ghi danh

| Lệnh nghiệp vụ | Dữ liệu cần | Quy tắc nhất quán cần bảo vệ | Kết quả mong muốn |
| --- | --- | --- | --- |
| Bắt đầu lượt ghi danh | ID học viên, ID khóa học, snapshot học phần bắt buộc | Danh sách học phần bắt buộc hợp lệ, không trùng | Tạo `Enrollment ACTIVE` |
| Ghi nhận hoàn thành một học phần | Lượt ghi danh, mã học phần | Chỉ học phần thuộc lượt được tính; không thêm tiến độ cho lượt đã hủy | Cập nhật tiến độ; tự hoàn tất lượt nếu đủ |
| Hoàn tất lượt ghi danh | Tiến độ toàn bộ học phần bắt buộc | Không có trạng thái `COMPLETED` khi còn thiếu bài | Trạng thái `COMPLETED` hợp lệ |
| Hủy lượt ghi danh | Trạng thái hiện tại | Không hủy lại lượt đã hoàn tất nếu chính sách cấm | Chuyển `ACTIVE → CANCELLED` |
| Xem tiến độ | Danh sách học phần bắt buộc và đã xong | Không cần sửa trạng thái | Trả thông tin đọc |

Các quy tắc về tiến độ và trạng thái của **một** lượt ghi danh cùng thay đổi để trả lời một quyết định. Chúng là ứng viên hợp lý để đặt dưới root `Enrollment`.

Ngược lại, hồ sơ học viên, danh mục khóa học, hóa đơn thanh toán và chứng chỉ có vòng đời và quyền sở hữu riêng. Không nên tự động kéo cả những đối tượng đó vào cùng aggregate chỉ vì có quan hệ khóa ngoại.

### 3.2. Câu hỏi giúp nhận diện ranh giới đúng

1. **Bất biến nào phải đúng ngay sau một lệnh?** Nếu cần kiểm tra và cập nhật nhiều giá trị trong một thao tác, chúng có thể thuộc một aggregate.
2. **Ai được thay đổi trạng thái?** Một root có thể cung cấp phương thức nghiệp vụ thay vì công khai setter cho mọi trường.
3. **Đối tượng nào có vòng đời độc lập?** Nếu một đối tượng cần được thay đổi mà không kéo theo toàn bộ phần còn lại, hãy cân nhắc aggregate riêng.
4. **Ranh giới có bị phình quá lớn?** Nếu mỗi thao tác phải tải hàng chục nghìn học viên cùng một khóa, nhiều khả năng đang gom sai ranh giới.
5. **Bất biến có thể được bảo đảm bằng thao tác nguyên tử của cơ sở dữ liệu không?** Một số quy tắc số chỗ hoặc uniqueness cần thiết kế phù hợp ở điểm ghi, thay vì đưa mọi object vào bộ nhớ.

Một mối quan hệ dữ liệu kiểu “khóa học có nhiều học viên” **không đủ** để kết luận `Course` phải chứa toàn bộ `Enrollment`. Quan hệ tham chiếu và ranh giới nhất quán là hai việc khác nhau.

## 4. Cách làm dễ sai: cho phép sửa từng entity/bảng tùy ý

Ví dụ sau cố ý minh họa một thiết kế rủi ro:

```ts
// Mã minh họa không nên dùng làm chính sách nghiệp vụ
async function completeLesson(
  db: EnrollmentDatabase,
  enrollmentId: string,
  lessonId: string
) {
  await db.lessonCompletion.upsert({
    where: { enrollmentId_lessonId: { enrollmentId, lessonId } },
    create: { enrollmentId, lessonId, completed: true },
    update: { completed: true }
  });

  // Nơi khác có thể cập nhật trạng thái trực tiếp:
  // await db.enrollment.update({
  //   where: { id: enrollmentId },
  //   data: { status: "COMPLETED" }
  // });
}
```

Hai đường ghi có thể vi phạm bất biến vì:

- Không có một điểm vào bắt buộc kiểm tra học phần có thuộc lượt ghi danh hay không.
- Trạng thái `COMPLETED` được sửa trực tiếp mà không xác minh tất cả học phần.
- Các thay đổi liên quan có thể nằm trong hai transaction khác nhau.
- Hai request đồng thời có thể ghi chồng tiến độ hoặc dựa trên snapshot đã cũ.
- Một thay đổi ở ORM/schema ảnh hưởng trực tiếp đến mã nghiệp vụ.

Chỉ đổi tên lớp thành `EnrollmentAggregateService` mà vẫn công khai `setStatus` và `setCompletedLessons` sẽ không giải quyết nguyên nhân. Ranh giới aggregate phải thể hiện **các hành vi hợp lệ** và **chặn đường đi vòng** qua các trường trạng thái.

## 5. Thiết kế aggregate root cho lượt ghi danh

Chọn các giả định nghiệp vụ cụ thể để ví dụ có thể kiểm tra được:

- Một lượt ghi danh có ít nhất một học phần bắt buộc.
- Danh sách học phần bắt buộc là **snapshot tại thời điểm bắt đầu lượt ghi danh**. Việc khóa học được sửa sau đó không tự thay đổi hợp đồng của lượt đang học.
- Một học phần chỉ được ghi nhận hoàn thành một lần; gọi lại cùng học phần không sinh thay đổi mới.
- Khi học phần bắt buộc cuối cùng hoàn tất, lượt chuyển sang `COMPLETED` trong cùng một thay đổi aggregate.
- Lượt `CANCELLED` không nhận tiến độ mới; lượt `COMPLETED` không được hủy.

Các lựa chọn này chỉ dùng cho ví dụ. Trong sản phẩm thực tế, cần hỏi rõ liệu chương trình học thay đổi có áp dụng hồi tố, học phần tùy chọn được tính thế nào, và có thể mở lại lượt đã hoàn thành không.

### 5.1. Sơ đồ trạng thái

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Bắt đầu lượt
    ACTIVE --> ACTIVE: Hoàn thành một học phần / chưa đủ
    ACTIVE --> COMPLETED: Hoàn thành học phần bắt buộc cuối
    ACTIVE --> CANCELLED: Hủy lượt
    COMPLETED --> COMPLETED: Gửi lại tiến độ đã ghi / không đổi
    CANCELLED --> CANCELLED: Gửi lại lệnh hủy / không đổi
```

Không có đường từ `CANCELLED` đến `COMPLETED` hay từ `COMPLETED` đến `ACTIVE` trong chính sách này.

### 5.2. Code TypeScript của aggregate

```ts
// enrollment/domain/enrollment.ts
export type EnrollmentStatus = "ACTIVE" | "COMPLETED" | "CANCELLED";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  learnerId: string;
  courseId: string;
  requiredLessonIds: readonly string[];
  completedLessonIds: readonly string[];
  status: EnrollmentStatus;
}>;

export type CompletionChange = Readonly<{
  changed: boolean;
  becameCompleted: boolean;
}>;

export class Enrollment {
  private readonly requiredLessonIds: Set<string>;
  private readonly completedLessonIds: Set<string>;
  private statusValue: EnrollmentStatus;

  private constructor(
    private readonly id: string,
    private readonly learnerId: string,
    private readonly courseId: string,
    requiredIds: readonly string[],
    completedIds: readonly string[],
    status: EnrollmentStatus
  ) {
    if (![id, learnerId, courseId].every((value) => value.trim().length > 0)) {
      throw new Error("Enrollment identity is required");
    }
    if (
      requiredIds.length === 0 ||
      requiredIds.some((lessonId) => lessonId.trim().length === 0) ||
      new Set(requiredIds).size !== requiredIds.length
    ) {
      throw new Error("Invalid required lessons");
    }

    this.requiredLessonIds = new Set(requiredIds);
    this.completedLessonIds = new Set(completedIds);

    if (
      this.completedLessonIds.size !== completedIds.length ||
      completedIds.some((id) => !this.requiredLessonIds.has(id))
    ) {
      throw new Error("Invalid completed lessons");
    }

    const allDone =
      this.completedLessonIds.size === this.requiredLessonIds.size;
    if (allDone !== (status === "COMPLETED")) {
      throw new Error("Enrollment status conflicts with progress");
    }

    this.statusValue = status;
  }

  static start(input: {
    id: string;
    learnerId: string;
    courseId: string;
    requiredLessonIds: readonly string[];
  }): Enrollment {
    return new Enrollment(
      input.id,
      input.learnerId,
      input.courseId,
      input.requiredLessonIds,
      [],
      "ACTIVE"
    );
  }

  static restore(snapshot: EnrollmentSnapshot): Enrollment {
    return new Enrollment(
      snapshot.id,
      snapshot.learnerId,
      snapshot.courseId,
      snapshot.requiredLessonIds,
      snapshot.completedLessonIds,
      snapshot.status
    );
  }

  get status(): EnrollmentStatus {
    return this.statusValue;
  }

  recordLessonCompletion(lessonId: string): CompletionChange {
    if (this.statusValue === "CANCELLED") {
      throw new Error("Cancelled enrollment cannot record progress");
    }
    if (!this.requiredLessonIds.has(lessonId)) {
      throw new Error("Lesson does not belong to this enrollment");
    }
    if (this.completedLessonIds.has(lessonId)) {
      return { changed: false, becameCompleted: false };
    }
    if (this.statusValue !== "ACTIVE") {
      throw new Error("Only active enrollments accept new progress");
    }

    this.completedLessonIds.add(lessonId);
    const becameCompleted =
      this.completedLessonIds.size === this.requiredLessonIds.size;
    if (becameCompleted) {
      this.statusValue = "COMPLETED";
    }
    return { changed: true, becameCompleted };
  }

  cancel(): boolean {
    if (this.statusValue === "CANCELLED") return false;
    if (this.statusValue === "COMPLETED") {
      throw new Error("Completed enrollment cannot be cancelled");
    }
    this.statusValue = "CANCELLED";
    return true;
  }

  snapshot(): EnrollmentSnapshot {
    return {
      id: this.id,
      learnerId: this.learnerId,
      courseId: this.courseId,
      requiredLessonIds: [...this.requiredLessonIds],
      completedLessonIds: [...this.completedLessonIds],
      status: this.statusValue
    };
  }
}
```

**Những chi tiết quan trọng của code:**

1. **Khởi tạo qua hành vi có tên:** `Enrollment.start` tạo trạng thái hợp lệ thay vì để client tự set từng trường.
2. **Thao tác đi qua root:** `recordLessonCompletion` vừa thêm tiến độ vừa chuyển trạng thái nếu đủ. Client không thể gọi `setStatus("COMPLETED")`.
3. **Bộ sưu tập được bao kín:** `Set` nằm trong private field; `snapshot()` trả bản sao mảng để code ngoài không thể sửa trực tiếp tập đã hoàn thành.
4. **Khôi phục cũng kiểm tra bất biến:** `restore` không chấp nhận snapshot có bài không thuộc danh sách hoặc trạng thái `COMPLETED` khi chưa đủ. Adapter vẫn phải đảm bảo dữ liệu gốc không bị hỏng.
5. **Lệnh trùng được xử lý có chủ đích:** ghi lại học phần đã hoàn tất trả `changed: false`; hủy lại lượt đã hủy trả `false`. Đây là hành vi đã chọn của ví dụ, không phải quy tắc chung cho mọi domain.
6. **Không có I/O trong domain:** không có `PrismaClient`, HTTP request, ORM annotation, SDK hay việc gửi sự kiện trực tiếp.

Ví dụ lưu tiến độ bằng tập ID vì phần thông tin cần quản lý nhỏ và có nghĩa vụ chung rõ ràng. Nếu mỗi lần hoàn thành chứa bằng chứng chấm điểm, lịch sử đánh giá hay thời điểm sửa độc lập, có thể cần entity nội bộ như `LessonCompletion`; các entity đó vẫn được thay đổi thông qua root nếu thuộc cùng bất biến.

### 5.3. Cẩn trọng với snapshot chương trình học

Việc cố định `requiredLessonIds` tại thời điểm ghi danh là một **quyết định nghiệp vụ**, không phải tối ưu kỹ thuật. Nếu người quản trị thêm học phần mới, hệ thống phải quyết định:

- Lượt đang học giữ bộ yêu cầu ban đầu, hay
- Lượt đang học chuyển sang phiên bản chương trình mới, và ai có quyền thực hiện thay đổi này?

Nếu cần chuyển phiên bản, nên có một lệnh domain rõ ràng và quy tắc di chuyển trạng thái. Không để adapter SQL âm thầm thay danh sách bài bắt buộc rồi vô tình biến lượt `COMPLETED` thành chưa đủ bài.

## 6. Transaction boundary: giữ một thay đổi aggregate nguyên tử

Aggregate điều khiển **trạng thái hợp lệ trong bộ nhớ**, nhưng chưa đủ để bảo đảm tính nhất quán khi nhiều request cùng sửa dữ liệu. Persistence adapter phải lưu toàn bộ thay đổi liên quan **như một đơn vị nguyên tử**, có kiểm soát đồng thời.

Hãy hình dung tiến độ và trạng thái nằm ở hai bảng:

```text
enrollments
  id | learner_id | course_id | status | version

enrollment_lesson_completions
  enrollment_id | lesson_id
```

Nếu tiến độ ghi thành công nhưng thay đổi trạng thái thất bại, trạng thái trong database có thể lệch khỏi bất biến domain. Một adapter hiện thực commit hợp lý cần cập nhật cả các bảng liên quan trong **cùng transaction**, đồng thời phát hiện dữ liệu đã bị thay đổi từ lúc tải.

### 6.1. Optimistic concurrency: kiểm tra phiên bản trước khi commit

Giả sử hai request cùng tải lượt ghi danh tại phiên bản 4:

| Thời điểm | Request A | Request B |
| --- | --- | --- |
| T1 | Tải aggregate ở version 4 | Tải aggregate ở version 4 |
| T2 | Ghi hoàn thành học phần L1 trong bộ nhớ | Ghi hoàn thành học phần L2 trong bộ nhớ |
| T3 | Commit với expectedVersion = 4, thành công → version 5 | Chưa commit |
| T4 | — | Commit với expectedVersion = 4, bị từ chối vì bản ghi đã là version 5 |
| T5 | — | Tải version 5, áp dụng L2 rồi commit version 6 nếu chính sách retry cho phép |

Nếu không có cơ chế kiểm soát đồng thời, B có thể lưu snapshot cũ và **ghi đè tiến độ L1** của A (lost update). Việc root có phương thức đúng trong bộ nhớ không tự ngăn được xung đột ở database.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Enrollment Store
    A->>DB: load(E1) -> version 4
    B->>DB: load(E1) -> version 4
    A->>A: recordLessonCompletion(L1)
    B->>B: recordLessonCompletion(L2)
    A->>DB: commit(snapshot, expected=4)
    DB-->>A: OK, version 5
    B->>DB: commit(snapshot, expected=4)
    DB-->>B: Conflict
    B->>DB: load(E1) -> version 5
    B->>B: recordLessonCompletion(L2)
    B->>DB: commit(snapshot, expected=5)
    DB-->>B: OK, version 6
```

Retry phải **tải lại và áp dụng lại lệnh nghiệp vụ trên trạng thái mới**, không gửi nguyên snapshot cũ lần nữa. Nếu trạng thái mới khiến lệnh không hợp lệ (ví dụ lượt vừa bị hủy), use case phải trả kết quả thích hợp hoặc báo xung đột, thay vì tự động ép ghi.

### 6.2. Những bất biến cần cơ sở dữ liệu phối hợp bảo vệ

Một aggregate root có thể bảo đảm trạng thái nội tại; tuy nhiên cơ sở dữ liệu vẫn cần hỗ trợ:

- **Atomicity:** toàn bộ thay đổi trong aggregate hoặc cùng được cam kết, hoặc cùng rollback.
- **Concurrency:** khóa/pessimistic lock, version check hoặc cơ chế đồng bộ tương đương tùy workload.
- **Uniqueness:** nếu mỗi học viên chỉ được có một lượt ghi danh hiệu lực cho mỗi khóa, cần ràng buộc và mô hình khóa phù hợp ở nơi lưu; kiểm tra trước bằng `SELECT` không đủ chống request đồng thời.
- **Durability:** sau khi báo thành công, dữ liệu phải đáp ứng cam kết bền vững đã xác định.

Aggregate không thay thế constraint, transaction, quyền dữ liệu hoặc chiến lược xử lý xung đột. Nó cung cấp một **đơn vị chính sách** mà adapter phải lưu đúng.

## 7. Application điều phối aggregate qua repository port

Use case không nên tự sửa bảng tiến độ rồi tự tính cờ `COMPLETED`. Nó tải aggregate, yêu cầu aggregate thực hiện hành vi, sau đó lưu trạng thái đã kiểm tra.

Ta thêm một yêu cầu đã xác nhận: khi lượt ghi danh **lần đầu chuyển sang `COMPLETED`**, phải ghi sự kiện `EnrollmentCompleted` để một hệ thống chứng chỉ xử lý sau. Sự kiện cần được lưu bền vững cùng transaction của aggregate. Đó là lý do hợp đồng lưu trữ bên dưới có thao tác commit kèm sự kiện.

```ts
// enrollment/application/complete-lesson.ts
import {
  Enrollment,
  type EnrollmentStatus
} from "../domain/enrollment";

export type LoadedEnrollment = Readonly<{
  aggregate: Enrollment;
  version: number;
}>;

export type EnrollmentCompletedEvent = Readonly<{
  type: "EnrollmentCompleted";
  enrollmentId: string;
}>;

export interface EnrollmentStore {
  load(enrollmentId: string): Promise<LoadedEnrollment | null>;

  // Atomically persist aggregate and outbox events.
  // Reject if persisted version != expectedVersion.
  commit(input: Readonly<{
    aggregate: Enrollment;
    expectedVersion: number;
    events: readonly EnrollmentCompletedEvent[];
  }>): Promise<void>;
}

export type CompleteLessonResult =
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "UNCHANGED"; status: EnrollmentStatus }>
  | Readonly<{ kind: "UPDATED"; status: EnrollmentStatus }>;

export class CompleteLesson {
  constructor(private readonly store: EnrollmentStore) {}

  async execute(input: Readonly<{
    enrollmentId: string;
    lessonId: string;
  }>): Promise<CompleteLessonResult> {
    const loaded = await this.store.load(input.enrollmentId);
    if (loaded === null) return { kind: "NOT_FOUND" };

    const change = loaded.aggregate.recordLessonCompletion(input.lessonId);
    if (!change.changed) {
      return { kind: "UNCHANGED", status: loaded.aggregate.status };
    }

    const events: readonly EnrollmentCompletedEvent[] =
      change.becameCompleted
        ? [{
            type: "EnrollmentCompleted",
            enrollmentId: input.enrollmentId
          }]
        : [];

    await this.store.commit({
      aggregate: loaded.aggregate,
      expectedVersion: loaded.version,
      events
    });

    return { kind: "UPDATED", status: loaded.aggregate.status };
  }
}
```

Use case chỉ biết `Enrollment` và `EnrollmentStore`. Đặc biệt, nó **không** phải:

- Import ORM entity, SQL transaction hoặc database driver.
- Gọi thẳng dịch vụ chứng chỉ từ bên trong aggregate.
- Phát thông báo trước khi dữ liệu hoàn thành được commit.
- Tự sửa `status = "COMPLETED"` sau khi cập nhật một dòng tiến độ.

Port lưu trữ nằm ở tầng application bởi **use case cần năng lực lưu trạng thái nhất quán**. Adapter phía ngoài hiện thực port này. Ví dụ trên chưa đưa chính sách retry xung đột vào use case; một lớp điều phối ở biên ứng dụng hoặc chính use case có thể xử lý retry có giới hạn nếu yêu cầu đòi hỏi, với điều kiện tải lại state mỗi lần.

### 7.1. Từ port đến SQL adapter

Ý tưởng cốt lõi của persistence adapter có thể biểu diễn bằng mã giả có kiểu:

```ts
// enrollment/adapters/persistence/sql-enrollment-store.ts
// Minh họa hợp đồng của db và transaction, không gắn vào ORM cụ thể.
async function persistAggregateAndOutbox(
  db: Database,
  input: {
    snapshot: EnrollmentSnapshot;
    expectedVersion: number;
    events: readonly EnrollmentCompletedEvent[];
  }
): Promise<void> {
  await db.transaction(async (tx) => {
    const affected = await tx.replaceEnrollmentIfVersionMatches({
      enrollmentId: input.snapshot.id,
      expectedVersion: input.expectedVersion,
      nextVersion: input.expectedVersion + 1,
      snapshot: input.snapshot
    });
    if (affected !== 1) {
      throw new ConcurrentEnrollmentUpdateError();
    }
    for (const event of input.events) {
      await tx.appendOutboxEvent(event);
    }
  });
}
```

Các kiểu `Database`, `EnrollmentSnapshot`, `EnrollmentCompletedEvent` và lỗi `ConcurrentEnrollmentUpdateError` cần được import/định nghĩa phù hợp trong bản hiện thực; đoạn này cố ý là **mã giả cho ranh giới giao dịch**. Phương thức `replaceEnrollmentIfVersionMatches` phải cập nhật các bản ghi tiến độ cùng trạng thái theo cách nguyên tử, không chỉ thay một cột version.

Một bản triển khai SQL thực có thể sử dụng điều kiện `WHERE id = ? AND version = ?`, kiểm tra số dòng bị cập nhật và commit toàn bộ state tiến độ cùng outbox trong cùng transaction. Nếu DB chỉ hỗ trợ một phần transaction hoặc dùng nhiều kho dữ liệu, phải thiết kế lại bảo đảm nhất quán tương ứng, không được giả định lời gọi tuần tự là nguyên tử.

### 7.2. Đặt port và adapter theo Dependency Rule

```mermaid
flowchart LR
    HTTP["HTTP / Event Consumer<br/>Inbound Adapter"] --> UC["Application<br/>CompleteLesson + EnrollmentStore port"]
    SQL["SQL Enrollment Store<br/>Outbound Adapter"] --> UC
    UC --> DOMAIN["Domain<br/>Enrollment Aggregate"]
    ROOT["Composition Root"] --> HTTP
    ROOT --> SQL
    ROOT --> UC
    ROOT --> DOMAIN
    SQL -. "cùng transaction" .-> OUTBOX["Outbox Records"]
    PUB["Outbox Publisher"] --> CERT["Certificate System"]
    OUTBOX -. "đọc sau commit" .-> PUB
```

Các mũi tên liền chỉ **phụ thuộc mã nguồn chủ yếu**. Mũi tên nét đứt minh họa luồng dữ liệu sự kiện sau commit; không có nghĩa `Enrollment` tự phụ thuộc vào dịch vụ chứng chỉ.

Thực thi runtime có thể đi từ `CompleteLesson` đến `SqlEnrollmentStore` qua interface, nhưng mã nguồn application không import adapter. Composition root là nơi tạo adapter cụ thể và truyền vào use case.

### 7.3. Lưu sự kiện cùng transaction không đồng nghĩa gửi sự kiện đúng một lần

Nếu trạng thái aggregate được cam kết nhưng sự kiện chỉ được gửi trực tiếp sau đó, crash giữa hai bước có thể làm mất thông báo. **Transactional outbox** ghi bản ghi sự kiện cùng transaction rồi để publisher gửi sau; cơ chế này giảm nguy cơ mất sự kiện.

Publisher có thể gửi lại khi không chắc bên nhận đã nhận, nên consumer chứng chỉ cần xử lý trùng theo event ID hoặc khóa nghiệp vụ. Đừng đồng nhất “ghi outbox thành công” với “đã cấp chứng chỉ thành công”. Việc cấp chứng chỉ thường là **quy trình liên aggregate hoặc liên hệ thống**, có thể chấp nhận nhất quán cuối cùng.

## 8. Aggregate và nhất quán khi chạy đồng thời

Để một aggregate thực sự bảo vệ quy tắc, cần phối hợp **hành vi domain + cơ chế commit**:

| Lớp bảo vệ | Giải quyết điều gì? | Chưa giải quyết điều gì? |
| --- | --- | --- |
| Method trên aggregate root | Chặn chuyển trạng thái không hợp lệ trong một instance | Không phát hiện bản ghi đã bị request khác cập nhật |
| Private state + snapshot copy | Ngăn code bên ngoài sửa trực tiếp collection/bất biến | Không ngăn raw SQL update đi vòng qua repository |
| Version check/lock ở storage | Ngăn ghi đè snapshot cũ, kiểm soát xung đột | Không tự quyết định cách retry theo nghiệp vụ |
| Transaction tại storage | Giữ các bảng nội bộ aggregate và outbox thống nhất | Không làm API ngoài tham gia cùng một transaction |
| Unique constraint | Bảo vệ uniqueness tại điểm ghi | Không tự thay thế quy tắc trạng thái và quyền truy cập |
| Unit/integration test | Phát hiện lỗi hành vi, mapping, race condition | Không thay cho giám sát và chính sách vận hành |

### 8.1. Một trường hợp dễ nhầm: lệnh hoàn thành lặp lại

Giả sử `recordLessonCompletion("L2")` đã làm trạng thái chuyển thành `COMPLETED`, nhưng HTTP response bị mất. Client gửi lại cùng yêu cầu. Trong ví dụ, root nhận diện L2 đã có trong tập hoàn thành và trả `changed: false`. Use case không phát lại event hoàn thành.

Tuy nhiên, nếu lần ghi trước đang đua với lần ghi mới hoặc một request dùng snapshot cũ, **idempotency thực tế phải được xác nhận sau khi đọc và lưu ở storage**. Một hàm trả `false` trong bộ nhớ không tự bảo đảm kết quả của các request phân tán. Nếu hành vi có nhiều lần xử lý theo cùng request ID, có thể cần một cơ chế idempotency riêng ở application/storage.

### 8.2. Không retry lệnh gây tác dụng phụ một cách mù quáng

Với optimistic lock, việc tải lại aggregate và áp dụng một lệnh idempotent thường có thể retry có giới hạn. Với lệnh gọi thanh toán hoặc gửi email, retry không kiểm soát có thể tạo tác dụng phụ trùng. Những thao tác ngoại vi ấy nên đi sau commit qua workflow/outbox phù hợp hoặc có idempotency key và hợp đồng riêng.

## 9. Khi nào tách thành nhiều aggregate?

Kết hợp entity chỉ nên làm khi có **một bất biến cần bảo vệ bên trong cùng ranh giới nhất quán**. Nếu các nhóm dữ liệu có vòng đời riêng, tính sở hữu riêng hoặc có thể thay đổi độc lập, giữ chúng thành các aggregate riêng thường giảm coupling.

Trong nền tảng học tập:

| Ứng viên aggregate | Bất biến thuộc quyền sở hữu | Vì sao thường không nhét vào `Enrollment`? |
| --- | --- | --- |
| `CourseCatalogEntry` hoặc `CourseVersion` | Danh mục, nội dung, cấu trúc khóa theo phiên bản | Một khóa học phục vụ nhiều lượt ghi danh; thay nội dung không nên khóa toàn bộ học viên |
| `Enrollment` | Tiến độ bắt buộc và vòng đời của một lượt ghi danh | Cần cập nhật một lượt độc lập với các học viên khác |
| `Subscription` | Hiệu lực gói học, quyền lợi và gia hạn | Có chính sách, transaction và vòng đời thanh toán riêng |
| `Certificate` | Không phát hành chứng chỉ trùng và trạng thái chứng chỉ | Phát hành có thể bất đồng bộ sau khi Enrollment hoàn tất |
| `CourseSessionCapacity` (khi cần) | Số chỗ trống hoặc quy tắc giữ chỗ | Quy tắc số chỗ được quản lý theo lớp/buổi, không phải một lượt ghi danh đơn lẻ |

### 9.1. Tham chiếu aggregate khác bằng ID

`Enrollment` nên giữ `learnerId`, `courseId` và có thể `courseVersionId`, không cần giữ một đối tượng `Course` đang sống chứa toàn bộ học viên và nội dung. Tham chiếu bằng identity giúp các aggregate có quyền sở hữu rõ và không tạo chuỗi update tự động.

Đây là hướng thiết kế thường hữu ích, không phải lệnh cấm tuyệt đối với mọi tham chiếu object. Điều quan trọng là **không vô tình sửa nhiều aggregate khi chỉ định sửa một aggregate** hoặc nhúng chi tiết persistence của aggregate khác vào domain.

### 9.2. Bất biến xuyên aggregate đòi hỏi quyết định nghiệp vụ

Giả sử yêu cầu mới: một lớp học chỉ có 20 chỗ, không được có hơn 20 lượt ghi danh **được xác nhận** tại bất kỳ thời điểm nào. Quy tắc này liên quan đến nhiều `Enrollment`.

Không thể bảo vệ nó chỉ bằng cách mỗi `Enrollment` kiểm tra trạng thái bản thân. Những hướng xử lý có thể gồm:

1. **Aggregate sở hữu sức chứa:** một `CourseSessionCapacity` duy trì số chỗ còn lại và phát hành/giữ chỗ bằng lệnh có kiểm soát đồng thời. Các enrollment được xác nhận qua một workflow có cơ chế khôi phục khi một bước thất bại.
2. **Lệnh ghi nguyên tử ở database:** cập nhật số chỗ bằng điều kiện có chỗ trống rồi ghi nhận kết quả phù hợp; thiết kế transaction/unique constraints và quyền sở hữu dữ liệu rõ.
3. **Workflow bất đồng bộ với trạng thái trung gian:** nếu nghiệp vụ chấp nhận đăng ký ở trạng thái `PENDING`, hệ thống phân bổ chỗ sau rồi mới xác nhận.

Lựa chọn phụ thuộc vào cam kết thực tế: **có được vượt chỗ trong chốc lát không, và khi nào thông báo “đã có chỗ” là chắc chắn?** Nếu cam kết cứng “không bao giờ vượt”, một kiểm tra eventual-consistent trên cache không đủ. Cũng không nên kéo tất cả enrollment và toàn bộ học viên vào một aggregate khổng lồ để tránh giải bài toán atomic reservation.

### 9.3. Một transaction có phải luôn đúng một aggregate?

**Thiết kế theo DDD thường khuyên dùng một aggregate làm ranh giới nhất quán và đơn vị cập nhật nguyên tử cho một lệnh nghiệp vụ.** Điều đó giúp các aggregate độc lập và giới hạn vùng xung đột. Đây là định hướng thiết kế, không phải tuyên bố rằng kỹ thuật database không bao giờ được phép có một transaction chạm nhiều aggregate.

Khi một bất biến thực tế đòi hỏi giao dịch phối hợp nhiều dữ liệu, nhóm cần cân nhắc điều chỉnh ranh giới, định nghĩa một cơ chế cấp phát nguyên tử hoặc dùng transaction nhiều phần nếu cùng kho và đáp ứng điều kiện. Đổi lại là coupling và lock contention lớn hơn. Khi vượt nhiều database/hệ thống, thường cần quy trình phối hợp, trạng thái trung gian và cơ chế bù trừ; chỉ đặt tất cả tên entity trong cùng package không làm phát sinh transaction phân tán.

## 10. Những dấu hiệu aggregate đang quá lớn hoặc quá nhỏ

### 10.1. Aggregate quá lớn

Ví dụ một `Course` root chứa mọi `Enrollment`, toàn bộ bài học, điểm số, chứng chỉ và thanh toán của hàng nghìn học viên. Việc một học viên hoàn thành một bài có thể khiến toàn bộ khóa học phải được tải, khóa phiên bản hoặc ghi lại.

Dấu hiệu đáng xem lại:

- Các lệnh thay đổi dữ liệu không liên quan nhưng thường xuyên xung đột version.
- Load/save một đối tượng kéo theo dữ liệu khổng lồ không cần cho bất biến.
- Một thay đổi nhỏ làm nhiều nhóm hoặc nhiều module phải phối hợp.
- Các phần bên trong có vòng đời riêng, nhưng không thể lưu độc lập.
- Các thao tác đọc báo cáo buộc dựng aggregate toàn bộ.

Khả năng kết hợp một số object về mặt lập trình không có nghĩa chúng phải nằm trong cùng ranh giới nhất quán.

### 10.2. Aggregate quá nhỏ

Ngược lại, mỗi `LessonCompletion` được lưu độc lập, `EnrollmentStatus` lại là một aggregate khác, nhưng quy tắc hoàn tất đòi hỏi chúng luôn khớp sau mọi command. Khi đó ta đã chia nhỏ đến mức bất biến không có chủ sở hữu.

Dấu hiệu: cần chuỗi lời gọi giữa nhiều repository để duy trì một quy tắc đồng bộ, và mọi lỗi nửa chừng có thể để lại trạng thái nghiệp vụ không hợp lệ. Có thể cần gom những phần đó dưới `Enrollment` hoặc thiết kế một trạng thái tổng hợp được cập nhật nguyên tử theo yêu cầu.

### 10.3. Không biến aggregate thành bản sao của bảng SQL

Quan hệ `one-to-many` không mặc định tạo một aggregate. Việc có khóa ngoại không chứng minh hai entity phải cùng transaction. Ngược lại, một aggregate có thể trải qua nhiều bảng vì ánh xạ dữ liệu là chi tiết của adapter.

Hãy vẽ **mạng lưới bất biến và lệnh nghiệp vụ** trước khi vẽ ERD hoặc phân chia repository.

## 11. Đọc dữ liệu không nhất thiết phải đi qua aggregate

Aggregate root đặc biệt quan trọng cho **command** thay đổi trạng thái. Nhưng một màn hình dashboard cần đếm số lượt hoàn thành, phân trang lịch sử học hoặc tổng hợp điểm có thể dùng một **read model/query service** thích hợp mà không phải rehydrate hàng nghìn aggregate.

Ví dụ:

```ts
// application/queries/enrollment-progress.ts
export interface EnrollmentProgressQueries {
  listByLearner(input: Readonly<{
    learnerId: string;
    limit: number;
    cursor?: string;
  }>): Promise<Readonly<{
    items: readonly {
      enrollmentId: string;
      courseId: string;
      completedCount: number;
      requiredCount: number;
      status: "ACTIVE" | "COMPLETED" | "CANCELLED";
    }[];
    nextCursor?: string;
  }>>;
}
```

Query adapter có thể đọc bảng, view hoặc read model và trả DTO cho application. Luồng này không được dùng như một đường ghi tắt bypass `Enrollment`. Cách tách đường đọc/ghi tương tự **CQRS ở mức nhẹ**, không đòi hỏi hai database hoặc một kiến trúc sự kiện phức tạp.

Nếu read model được cập nhật bất đồng bộ, phải nói rõ độ trễ chấp nhận được. Một màn hình tiến độ có thể trễ vài giây, nhưng command “hoàn tất học phần” phải bảo vệ bất biến ở điểm ghi.

## 12. Kiểm thử aggregate, use case và ranh giới lưu

Một đặc điểm dễ kiểm chứng của aggregate tốt là có thể kiểm tra những quy tắc cốt lõi **mà không khởi động SQL server, HTTP server hoặc framework**.

### 12.1. Unit test bất biến ở domain

```ts
// enrollment/domain/enrollment.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import { Enrollment } from "./enrollment";

test("chỉ hoàn tất khi đủ toàn bộ học phần bắt buộc", () => {
  const enrollment = Enrollment.start({
    id: "enr-1",
    learnerId: "learner-1",
    courseId: "clean-architecture",
    requiredLessonIds: ["L1", "L2"]
  });

  assert.deepEqual(enrollment.recordLessonCompletion("L1"), {
    changed: true,
    becameCompleted: false
  });
  assert.equal(enrollment.status, "ACTIVE");

  assert.deepEqual(enrollment.recordLessonCompletion("L2"), {
    changed: true,
    becameCompleted: true
  });
  assert.equal(enrollment.status, "COMPLETED");

  // Gửi lại học phần đã ghi không tạo chuyển trạng thái thứ hai.
  assert.deepEqual(enrollment.recordLessonCompletion("L2"), {
    changed: false,
    becameCompleted: false
  });
  assert.throws(() => enrollment.cancel(), /cannot be cancelled/);
});

test("không cho ghi nhận học phần ngoài danh sách bắt buộc", () => {
  const enrollment = Enrollment.start({
    id: "enr-2",
    learnerId: "learner-1",
    courseId: "clean-architecture",
    requiredLessonIds: ["L1"]
  });
  assert.throws(
    () => enrollment.recordLessonCompletion("OTHER"),
    /does not belong/
  );
  assert.equal(enrollment.status, "ACTIVE");
});

test("không khôi phục dữ liệu có trạng thái sai bất biến", () => {
  assert.throws(
    () =>
      Enrollment.restore({
        id: "enr-3",
        learnerId: "learner-1",
        courseId: "clean-architecture",
        requiredLessonIds: ["L1", "L2"],
        completedLessonIds: ["L1"],
        status: "COMPLETED"
      }),
    /conflicts with progress/
  );
});
```

### 12.2. Unit test use case với fake repository

```ts
// enrollment/application/complete-lesson.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import { Enrollment } from "../domain/enrollment";
import {
  CompleteLesson,
  type EnrollmentStore
} from "./complete-lesson";

test("chuyển sang hoàn tất thì commit aggregate và sự kiện", async () => {
  const root = Enrollment.start({
    id: "enr-4",
    learnerId: "learner-4",
    courseId: "clean-architecture",
    requiredLessonIds: ["L1"]
  });

  let commits = 0;
  const fakeStore: EnrollmentStore = {
    load: async () => ({ aggregate: root, version: 7 }),
    commit: async ({ aggregate, expectedVersion, events }) => {
      commits++;
      assert.equal(expectedVersion, 7);
      assert.equal(aggregate.status, "COMPLETED");
      assert.deepEqual(events, [{
        type: "EnrollmentCompleted",
        enrollmentId: "enr-4"
      }]);
    }
  };

  const useCase = new CompleteLesson(fakeStore);
  const result = await useCase.execute({
    enrollmentId: "enr-4",
    lessonId: "L1"
  });
  assert.deepEqual(result, { kind: "UPDATED", status: "COMPLETED" });
  assert.equal(commits, 1);
});
```

Fake repository chỉ chứng minh việc use case **yêu cầu** commit và sự kiện theo hợp đồng. Nó không chứng minh adapter thật đã tạo transaction hoặc chặn ghi đồng thời.

### 12.3. Integration test cho persistence adapter

Phải có các kiểm thử ở tầng ngoài tương ứng với lời hứa của port:

1. Lưu progress và trạng thái trong cùng transaction; nếu thao tác thứ hai lỗi thì toàn bộ rollback.
2. Hai command tải cùng version rồi commit: chỉ một commit thành công; commit còn lại nhận conflict.
3. Tải lại sau conflict, áp dụng lệnh còn hợp lệ rồi commit: không mất tiến độ trước.
4. Khi chuyển sang `COMPLETED`, outbox event và state aggregate được ghi cùng transaction.
5. Nếu commit fail, không có event “hoàn tất” được công bố như thể đã thành công.
6. Unique constraint và quy tắc tạo lượt ghi danh chặn bản ghi trùng theo yêu cầu nghiệp vụ.

Tùy hệ thống, có thể cần kiểm thử thêm isolation level, serialization, transaction timeout, xử lý retry và khôi phục sau crash. Việc hoàn tất những kiểm thử đó thuộc bước hiện thực repository, không thay thế cho unit test domain.

## 13. Tái cấu trúc từ CRUD entity sang aggregate đúng mức

Nếu một hệ thống đang cho nhiều controller tự sửa bảng `enrollments`, có thể đi theo lộ trình:

**Bước 1 — Thu thập bất biến từ hành vi thực tế.** Liệt kê trạng thái, hành động được phép, điều kiện trước/sau. Xác nhận với nghiệp vụ trường hợp hủy, hoàn thành trùng, sửa khóa học và ghi danh lại.

**Bước 2 — Tìm mọi đường ghi hiện tại.** Controller, background job, consumer, cron và migration nào đang cập nhật trạng thái hoặc tiến độ? Một aggregate mới không có tác dụng nếu vẫn còn đường update trực tiếp vượt qua nó.

**Bước 3 — Viết test bảo vệ các hành vi hiện tại.** Đặc biệt kiểm tra trạng thái khi vừa hoàn tất bài cuối, hủy và lệnh lặp.

**Bước 4 — Tạo root và đưa hành vi vào domain.** Dùng phương thức có tên nghiệp vụ thay cho setter tự do. Giữ danh tính, bất biến và bộ sưu tập nội bộ được bao kín.

**Bước 5 — Định nghĩa repository port và transaction boundary.** Use case tải aggregate, gọi domain, yêu cầu commit với expected version. Adapter chuyển đổi snapshot và ghi nguyên tử.

**Bước 6 — Di chuyển các đường ghi sang use case mới.** Bỏ những đường ORM update trực tiếp gây bypass bất biến. Những job bulk update cũng cần thực hiện qua lệnh hợp lệ hoặc cơ chế migration được kiểm soát bằng quy tắc riêng.

**Bước 7 — Đo tranh chấp và chi phí tải dữ liệu.** Nếu aggregate quá lớn hoặc version conflict cao bất thường, xem lại ranh giới, tách các phần có vòng đời riêng và thiết kế cơ chế phối hợp cho bất biến thật sự xuyên ranh giới.

**Bước 8 — Khóa hướng phụ thuộc.** Kiểm tra domain không import SQL/HTTP/ORM, application không import adapter, còn composition root là nơi nối concrete implementation. Dùng quy tắc import hoặc dependency graph trong CI khi phù hợp.

Việc thêm aggregate có thể làm thay đổi model dữ liệu hoặc cách commit. Cần bảo toàn dữ liệu hiện có khi chuyển đổi, nhất là những bản ghi từng vi phạm bất biến; không nên tự động `restore` chúng rồi bỏ qua lỗi. Phải có quyết định nghiệp vụ để làm sạch/migrate dữ liệu.

## 14. Bài tập: giới hạn số chỗ của một lớp học

Một nền tảng cung cấp lớp học trực tiếp với quy tắc:

- Mỗi lớp có tối đa 30 chỗ được xác nhận.
- Khi học viên ghi danh, hệ thống chỉ trả `CONFIRMED` nếu đã giữ được chỗ thật sự.
- Hai yêu cầu đến đồng thời không được làm số chỗ xác nhận vượt 30.
- Học viên có thể hủy chỗ trước giờ học; việc hủy hợp lệ trả lại một chỗ.
- Hệ thống có thể gửi email sau khi chỗ đã xác nhận, nhưng lỗi email không phải lý do hoàn tác việc giữ chỗ.

**Yêu cầu thực hành:**

1. Chỉ ra bất biến nào thuộc ranh giới nhất quán: số chỗ còn lại không âm, số chỗ xác nhận không vượt sức chứa, một học viên không giữ hai chỗ cho cùng buổi.
2. Xác định aggregate root hoặc cơ chế ghi nguyên tử phù hợp. Có nên kéo toàn bộ hồ sơ học viên vào root lớp học không?
3. Định nghĩa hai lệnh nghiệp vụ `reserveSeat` và `releaseSeat` cùng hành vi khi gọi lại.
4. Mô tả cách đảm bảo hai request đồng thời không vượt sức chứa.
5. Đề xuất ranh giới giữa xác nhận chỗ, lưu dữ liệu và gửi thông báo.
6. Phác thảo ba kiểm thử unit và hai kiểm thử tích hợp quan trọng.

### Gợi ý lời giải

Một phương án là đặt `CourseSessionCapacity` làm root quản lý sức chứa và số chỗ đã giữ, với lệnh `reserveSeat(learnerId)` và `releaseSeat(learnerId)`. Nếu số học viên của một buổi nhỏ và giới hạn rõ, root có thể giữ danh sách ID đã đặt. Tuy nhiên, khi dữ liệu lớn hoặc tranh chấp cao, cần xem xét cơ chế cấp phát chỗ theo transaction và ràng buộc duy nhất trong storage, thay vì tải toàn bộ hồ sơ.

**Bất biến phải được đảm bảo tại điểm commit:** `confirmedSeats <= capacity` và không tạo hai reservation hiệu lực cho cùng học viên/buổi. Version check, khóa row hoặc câu lệnh điều kiện có thể giúp từ chối lệnh thứ 31. Một phép `SELECT COUNT(*)` trước `INSERT` mà không có bảo vệ đồng thời là không đủ.

Nếu `Enrollment` và `CourseSessionCapacity` là hai aggregate riêng, use case phải xác định trạng thái trung gian và thứ tự phối hợp (giữ chỗ rồi xác nhận ghi danh, xử lý rollback/bù trừ khi bước sau lỗi). Nếu yêu cầu “xác nhận chỗ ngay và không bao giờ vượt”, không được chỉ dựa vào event đọc chậm để tính chỗ trống.

Ghi nhận yêu cầu gửi email qua outbox sau khi giữ chỗ thành công là một hướng phù hợp. Consumer email cần cơ chế xử lý trùng; việc giữ chỗ không phụ thuộc đồng bộ vào SDK email.

**Kiểm thử gợi ý:** root từ chối giữ chỗ thứ 31, lệnh lặp không lấy thêm chỗ, hủy trả đúng một chỗ; test tích hợp chạy hai transaction tranh chấp chỗ cuối cùng và xác minh unique constraint, trạng thái và outbox nhất quán khi transaction rollback.

## 15. Checklist xác định aggregate trong Clean Architecture

- **Bất biến:** Những trạng thái nào phải luôn cùng đúng sau khi một lệnh hoàn thành?
- **Ranh giới:** Những entity/value object nào thật sự tham gia bất biến đó, và phần nào có vòng đời độc lập?
- **Root:** Có một điểm vào cho mọi thay đổi nội bộ? Có còn setter hoặc đường SQL bypass chính sách?
- **Hành vi:** Phương thức root có tên theo hành động nghiệp vụ thay vì thao tác CRUD thô không?
- **Snapshot:** Danh sách, reference và trạng thái có được bao kín để code ngoài không sửa trực tiếp không?
- **Tính nguyên tử:** Storage có lưu đủ phần nội bộ aggregate trong một transaction thích hợp không?
- **Đồng thời:** Có version check, lock hoặc cơ chế tương đương để tránh lost update và ghi vượt giới hạn không?
- **Aggregate khác:** Có tham chiếu bằng ID và quy tắc giao tiếp rõ? Có bất biến xuyên ranh giới nào cần quyết định riêng?
- **Event:** Domain event/integration event có được ghi bền vững và gửi sau commit theo cam kết không?
- **Hiệu năng:** Root có đủ nhỏ để tải/lưu, tránh tranh chấp và không trở thành nút cổ chai không?
- **Kiểm thử:** Có unit test domain cho bất biến và integration test cho transaction, concurrency, outbox không?
- **Dependency Rule:** Domain có độc lập với ORM, HTTP và framework; application có biết port thay vì adapter cụ thể không?

## 16. Kết luận

Aggregate là **ranh giới nhất quán nghiệp vụ**, không phải tên gọi mới cho một nhóm bảng hoặc một cấu trúc thư mục. Khi nhiều trạng thái cần thay đổi cùng nhau để bảo vệ một bất biến, hãy đặt chúng dưới một aggregate root với hành vi rõ ràng và trạng thái được bao kín. Khi các đối tượng có vòng đời độc lập, hãy cân nhắc tách aggregate và phối hợp qua ID, use case, event hoặc cơ chế transaction phù hợp.

Trong Clean Architecture, **entity/aggregate định nghĩa điều gì được phép**, **use case điều phối khi nào thực hiện**, **port mô tả nhu cầu lưu/đọc**, **adapter bảo đảm commit thật sự**, còn **composition root lắp những phụ thuộc cụ thể**. Bất biến trong bộ nhớ phải đi cùng transaction, concurrency control và kiểm thử tích hợp để vẫn đúng khi nhiều request cùng chạy.

Câu hỏi cần trả lời trước khi nhóm entity thành aggregate là: **“Những dữ liệu nào phải giữ một quy tắc nhất quán ngay trong cùng một lệnh, và một root có thể bảo vệ quy tắc ấy mà không kéo theo những đối tượng có vòng đời độc lập hay không?”**
