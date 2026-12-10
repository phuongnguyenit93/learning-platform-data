# Bảo vệ invariant khi khởi tạo và khi thay đổi trạng thái

## 1. Vì sao entity phải tự bảo vệ trạng thái hợp lệ?

Giả sử nền tảng học tập có một đối tượng **Enrollment** biểu diễn lượt đăng ký khóa học. Người học tạo yêu cầu đăng ký, quản trị viên phê duyệt và hệ thống ghi nhận hoàn thành khi người học đáp ứng điều kiện. Nếu bất kỳ đoạn mã nào cũng có thể gán `enrollment.status = "COMPLETED"`, hệ thống rất dễ xuất hiện bản ghi “hoàn thành” nhưng không có bằng chứng hoặc thậm chí chưa được phê duyệt.

Để giải quyết vấn đề này, một entity trong **Clean Architecture** không chỉ là tập các trường dữ liệu. Entity có trách nhiệm **bảo vệ những điều luôn phải đúng trong miền nghiệp vụ** (invariants) khi đối tượng được tạo ra, được khôi phục từ lưu trữ và được thay đổi qua hành vi nghiệp vụ.

Một số tình huống gây lỗi:

- API tạo Enrollment với `studentId` rỗng nhưng mã vẫn chạy đến bước lưu.
- Repository tải từ database một bản ghi có `status = "COMPLETED"` nhưng thiếu thời điểm hoàn thành.
- Use case vô tình cho phép hoàn thành khi đăng ký còn `PENDING`.
- Method bắt đầu thay đổi trạng thái rồi mới phát hiện bằng chứng hoàn thành không hợp lệ, làm đối tượng rơi vào trạng thái nửa chừng.
- Hai request cùng tải một trạng thái hợp lệ, sau đó ghi đè kết quả của nhau.

Bài học thuộc chương **Entity**, trong module áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**. Mục tiêu là thiết kế entity diễn đạt được các bất biến, sử dụng factory và hành vi có guard, phối hợp use case với port/adapter, và kiểm thử các đường đi sai để tránh phá vỡ lõi nghiệp vụ.

Sau bài này, người học có thể:

1. Viết invariant thành điều kiện có thể kiểm thử.
2. Ngăn tạo hoặc khôi phục entity ở trạng thái sai.
3. Kiểm soát chuyển trạng thái bằng hành vi có tên và guard.
4. Bảo đảm một thao tác bị từ chối không làm đối tượng thay đổi một phần.
5. Phân biệt bảo vệ invariant trong bộ nhớ với bảo đảm nhất quán khi ghi database.
6. Nhận diện các giới hạn của `private`, `readonly`, DTO và type checking khi dữ liệu đến từ bên ngoài.

## 2. Invariant chính xác là gì?

**Invariant (bất biến)** là một điều kiện phải đúng với mọi trạng thái hợp lệ mà entity cho phép quan sát qua API công khai. Đối với một thao tác nghiệp vụ, ta mong đợi:

- **Trước thao tác:** entity ở trạng thái hợp lệ.
- **Nếu thao tác thành công:** trạng thái mới cũng hợp lệ.
- **Nếu thao tác bị từ chối:** entity vẫn ở trạng thái hợp lệ, và tốt nhất **không bị thay đổi**.

Ví dụ, với lượt đăng ký:

- Mã đăng ký, người học và khóa học phải có giá trị hợp lệ.
- Trạng thái chỉ nằm trong tập được công nhận.
- Trạng thái `COMPLETED` phải có mốc hoàn thành và một mã bằng chứng không rỗng.
- Nếu `COMPLETED`, thời điểm hoàn thành phải không trước thời điểm được phê duyệt.
- Chỉ lượt đăng ký `ACTIVE` mới được chuyển thành `COMPLETED`.

Hai nhóm điều kiện cuối cần phân biệt:

| Khái niệm | Điều được bảo vệ | Ví dụ |
| --- | --- | --- |
| **Invariant của trạng thái** | Một snapshot có hợp lệ không? | `COMPLETED` luôn có `completedAtMs` và `evidenceId`. |
| **Guard của hành vi** | Có được thực hiện một chuyển đổi lúc này không? | `complete()` chỉ chạy khi đang `ACTIVE`. |
| **Quy tắc liên bản ghi** | Nhiều entity có thỏa một ràng buộc chung? | Không tạo trùng đăng ký cho cùng người học–khóa học. |
| **Quy tắc thời điểm** | Điều kiện có đúng tại mốc được xác định? | Khóa học còn nhận đăng ký tại thời điểm quyết định. |

**Invariant không có nghĩa một trường dữ liệu không được thay đổi.** Trạng thái có thể đi từ `PENDING` đến `ACTIVE`; chính các điều kiện làm cho trạng thái trước và sau hợp lệ mới phải được giữ.

### Invariant khác với validation ở giao diện

Controller có thể kiểm tra body HTTP có đủ trường, còn value object hoặc entity bảo vệ quy tắc miền. Chẳng hạn:

- “`studentId` là chuỗi trong JSON” là kiểm tra hình dạng request.
- “Entity phải có danh tính người học không rỗng” là invariant.
- “Người học đã hoàn thành các bài bắt buộc” là chính sách nghiệp vụ cần dữ liệu đáng tin cậy.
- “Trả HTTP 409 cho chuyển đổi bị cấm” là quyết định biểu diễn lỗi ở adapter.

Dù adapter đã validation, entity vẫn cần giữ những điều kiện quan trọng của mình vì entity có thể được sử dụng từ CLI, job nền, test hoặc một inbound adapter khác.

## 3. Chọn phạm vi và thời điểm invariant có hiệu lực

Trước khi viết code, phải biết **quy tắc bắt buộc đúng ở đâu và khi nào**. Không phải mọi điều kiện đúng lúc tạo entity đều phải tiếp tục đúng suốt vòng đời.

Ví dụ: “Khóa học đang mở tại thời điểm người học gửi yêu cầu” là **guard khi tạo đăng ký**. Sau khi đăng ký thành công, khóa học có thể đóng mà bản đăng ký trước đó vẫn hợp lệ. Nếu biến guard thành invariant “mọi đăng ký phải tham chiếu khóa học đang mở”, hệ thống sẽ tự mâu thuẫn mỗi lần đóng khóa học.

Một số quy tắc theo phạm vi:

| Phạm vi | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Trong một value object** | Giá trị nào được chấp nhận? | `EnrollmentId` không được là chuỗi trống. |
| **Trong một entity** | Những trạng thái nào luôn hợp lệ? | `COMPLETED` có đủ metadata bắt buộc. |
| **Giữa các thuộc tính** | Các trường phụ thuộc nhau thế nào? | `completedAtMs >= activatedAtMs`. |
| **Tại một lần chuyển đổi** | Khi nào được thay đổi? | Chỉ `PENDING` mới được `approve()`. |
| **Trong một aggregate** | Những đối tượng nào cần nhất quán cùng nhau? | Thao tác giữ ghế và cập nhật số ghế còn lại. |
| **Trên nhiều bản ghi** | Có yêu cầu uniqueness hoặc giới hạn tài nguyên? | Tối đa một đăng ký cho một cặp người học–khóa học. |
| **Theo một thời điểm nghiệp vụ** | Mốc kiểm tra nào có hiệu lực? | Hạn đăng ký tính theo thời điểm hệ thống nhận/chấp nhận yêu cầu. |

Một entity chỉ bảo vệ trực tiếp **những dữ kiện mà nó thực sự sở hữu hoặc nhận qua input đáng tin cậy**. Nó không thể tự biết có bao nhiêu lượt đăng ký khác trong database nếu không truy vấn; việc giữ invariant liên bản ghi cần hợp đồng lưu trữ, transaction hoặc cơ chế nhất quán thích hợp.

## 4. Xác định hợp đồng trước khi code entity

Để tập trung vào thao tác khởi tạo và chuyển trạng thái, giả sử đội nghiệp vụ đã xác nhận một quy trình minh họa như sau:

- Đăng ký được tạo với `id`, `studentId` và `courseId` không rỗng.
- Đăng ký mới bắt đầu ở `PENDING` và có thời điểm gửi.
- Phê duyệt chỉ chuyển `PENDING → ACTIVE`.
- Hủy cho phép từ `PENDING` hoặc `ACTIVE`, bắt buộc có lý do.
- Hoàn thành chỉ chuyển `ACTIVE → COMPLETED`, cần thời điểm và mã bằng chứng hoàn thành hợp lệ.
- `CANCELLED` và `COMPLETED` là trạng thái kết thúc trong phiên bản này.
- Các mốc thời gian phải hợp lệ và không đi ngược thời gian trong vòng đời đăng ký.

Những quy tắc trên phục vụ ví dụ, **không mặc định đúng cho mọi nền tảng học tập**. Một sản phẩm khác có thể cho đăng ký lại, khôi phục, từ chối hoặc hoàn tiền. Khi đó cần phân tích và bổ sung lệnh, trạng thái và guard tương ứng.

### Bảng chuyển đổi

| Trạng thái hiện tại | Lệnh | Trạng thái sau | Guard tối thiểu |
| --- | --- | --- | --- |
| Chưa có entity | `open` | `PENDING` | ID hợp lệ; thời điểm gửi hợp lệ |
| `PENDING` | `approve` | `ACTIVE` | Thời điểm phê duyệt ≥ thời điểm gửi |
| `PENDING` | `cancel` | `CANCELLED` | Lý do không rỗng; thời điểm hủy ≥ thời điểm gửi |
| `ACTIVE` | `cancel` | `CANCELLED` | Lý do không rỗng; thời điểm hủy ≥ thời điểm phê duyệt |
| `ACTIVE` | `complete` | `COMPLETED` | Bằng chứng hợp lệ; thời điểm hoàn thành ≥ phê duyệt |
| `CANCELLED` hoặc `COMPLETED` | Bất kỳ lệnh nào trên | Không đổi | Chuyển đổi bị từ chối |

Trong mô hình này, **mọi chuyển đổi không có trong bảng đều bị cấm**.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: open [ID/thời gian hợp lệ]
    PENDING --> ACTIVE: approve [thời gian hợp lệ]
    PENDING --> CANCELLED: cancel [lý do hợp lệ]
    ACTIVE --> CANCELLED: cancel [lý do hợp lệ]
    ACTIVE --> COMPLETED: complete [bằng chứng hợp lệ]
    CANCELLED --> [*]
    COMPLETED --> [*]
~~~

Sơ đồ chỉ thể hiện các đường đi. Nó không thay thế mô tả bất biến, kiểm tra dữ liệu đầu vào và các test cho trường hợp bị cấm.

## 5. Ba cửa vào phải được bảo vệ

Một entity có thể xuất hiện bằng nhiều con đường, không chỉ khi người dùng tạo mới.

### 5.1. Tạo mới từ một hành động nghiệp vụ

Factory như `Enrollment.open(...)` chỉ cho phép tạo trạng thái đầu tiên hợp lệ. Caller không tự gán `status = "COMPLETED"`.

Nếu dữ liệu đầu vào không hợp lệ, factory phải **từ chối tạo** thay vì trả đối tượng nửa hợp lệ rồi trông chờ use case sửa sau.

### 5.2. Khôi phục dữ liệu đã lưu (rehydration)

Repository đọc dữ liệu từ database hoặc snapshot cũ. Dữ liệu đó có thể đã hỏng, bị ghi bởi một phiên bản phần mềm trước, import từ hệ thống khác hoặc bị chỉnh sửa ngoài domain.

Vì vậy, factory khôi phục như `Enrollment.restore(raw)` cần kiểm tra **cùng bộ bất biến**, và chỉ trả entity khi snapshot hợp lệ. Việc TypeScript gán kiểu `EnrollmentSnapshot` không biến JSON runtime thành dữ liệu đã được xác minh.

### 5.3. Thay đổi qua hành vi nghiệp vụ

Method `approve()` hoặc `complete()` phải kiểm tra trạng thái nguồn và dữ kiện cần thiết **trước khi commit trạng thái mới vào entity**.

Không nên cho phép một setter công khai `setStatus(...)` hoặc trả tham chiếu tới một object nội bộ có thể sửa trực tiếp từ bên ngoài.

~~~mermaid
flowchart TD
    A["Dữ liệu tạo mới"] --> V["Kiểm tra invariant"]
    R["Snapshot từ persistence"] --> V
    V -->|"hợp lệ"| E["Enrollment hợp lệ"]
    V -->|"không hợp lệ"| X["Domain error, không tạo entity"]
    E --> C["Command nghiệp vụ"]
    C --> G{"Guard và state mới hợp lệ?"}
    G -->|"Có"| N["Commit state mới trong entity"]
    G -->|"Không"| F["Trả lỗi, giữ nguyên state cũ"]
~~~

## 6. Ví dụ TypeScript: một entity không thể bị đổi trạng thái tùy ý

Ví dụ dưới đây dùng **discriminated union** cho trạng thái. Mỗi biến thể có những dữ liệu đi kèm bắt buộc, thay vì một object có nhiều trường `null` hoặc `undefined` không rõ thuộc trạng thái nào.

### 6.1. Mô hình trạng thái và lỗi domain

~~~typescript
// domain/enrollment.ts
export type EnrollmentState =
  | {
      kind: "PENDING";
      requestedAtMs: number;
    }
  | {
      kind: "ACTIVE";
      requestedAtMs: number;
      activatedAtMs: number;
    }
  | {
      kind: "CANCELLED";
      requestedAtMs: number;
      activatedAtMs: number | null;
      cancelledAtMs: number;
      reason: string;
    }
  | {
      kind: "COMPLETED";
      requestedAtMs: number;
      activatedAtMs: number;
      completedAtMs: number;
      evidenceId: string;
    };

export type EnrollmentSnapshot = {
  id: string;
  studentId: string;
  courseId: string;
  state: EnrollmentState;
};

export type EnrollmentErrorCode =
  | "INVALID_IDENTITY"
  | "INVALID_TIME"
  | "INVALID_STATE"
  | "INVALID_REASON"
  | "INVALID_EVIDENCE"
  | "INVALID_TRANSITION";

export class EnrollmentRuleError extends Error {
  constructor(public readonly code: EnrollmentErrorCode) {
    super(code);
    this.name = "EnrollmentRuleError";
  }
}
~~~

Một snapshot `COMPLETED` yêu cầu đồng thời `activatedAtMs`, `completedAtMs` và `evidenceId`. Nhưng **union type chỉ kiểm tra mã TypeScript khi biên dịch**. Dữ liệu JSON, dữ liệu từ ORM hoặc giá trị dùng `as any` vẫn có thể sai. Bởi vậy cần validation runtime ở cửa vào entity.

### 6.2. Các hàm kiểm tra và chuẩn hóa snapshot

~~~typescript
// domain/enrollment.ts (tiếp theo)
function invalid(code: EnrollmentErrorCode): never {
  throw new EnrollmentRuleError(code);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function nonBlank(
  value: unknown,
  code: EnrollmentErrorCode
): string {
  if (typeof value !== "string" || value.trim().length === 0) {
    invalid(code);
  }
  return value;
}

function timestamp(value: unknown): number {
  // Mốc Unix milliseconds; không nhận NaN, Infinity, số âm hoặc số thập phân.
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 0
  ) {
    invalid("INVALID_TIME");
  }
  return value;
}

function stateFrom(raw: unknown): EnrollmentState {
  if (!isRecord(raw)) invalid("INVALID_STATE");

  const requestedAtMs = timestamp(raw.requestedAtMs);

  switch (raw.kind) {
    case "PENDING":
      return { kind: "PENDING", requestedAtMs };

    case "ACTIVE": {
      const activatedAtMs = timestamp(raw.activatedAtMs);
      if (activatedAtMs < requestedAtMs) invalid("INVALID_TIME");
      return { kind: "ACTIVE", requestedAtMs, activatedAtMs };
    }

    case "CANCELLED": {
      const cancelledAtMs = timestamp(raw.cancelledAtMs);
      const activatedAtMs = raw.activatedAtMs === null
        ? null
        : timestamp(raw.activatedAtMs);

      nonBlank(raw.reason, "INVALID_REASON");

      if (
        cancelledAtMs < requestedAtMs ||
        (activatedAtMs !== null &&
          (activatedAtMs < requestedAtMs ||
            cancelledAtMs < activatedAtMs))
      ) {
        invalid("INVALID_TIME");
      }

      return {
        kind: "CANCELLED",
        requestedAtMs,
        activatedAtMs,
        cancelledAtMs,
        reason: raw.reason as string
      };
    }

    case "COMPLETED": {
      const activatedAtMs = timestamp(raw.activatedAtMs);
      const completedAtMs = timestamp(raw.completedAtMs);
      const evidenceId = nonBlank(raw.evidenceId, "INVALID_EVIDENCE");

      if (
        activatedAtMs < requestedAtMs ||
        completedAtMs < activatedAtMs
      ) {
        invalid("INVALID_TIME");
      }

      return {
        kind: "COMPLETED",
        requestedAtMs,
        activatedAtMs,
        completedAtMs,
        evidenceId
      };
    }

    default:
      return invalid("INVALID_STATE");
  }
}
~~~

Hàm `stateFrom` có hai vai trò:

1. **Validation runtime:** kiểm tra tính hợp lệ của trạng thái và quan hệ giữa các mốc thời gian.
2. **Tạo bản sao đã kiểm tra:** chỉ giữ các trường thuộc biến thể hợp lệ, không giữ tham chiếu tới object đầu vào của adapter.

Trong ví dụ, trường lạ trên dữ liệu đầu vào bị bỏ qua khi tạo state mới. Nếu một hệ thống yêu cầu schema nghiêm ngặt, có thể kiểm tra và từ chối trường ngoài schema ở adapter hoặc trong trình phân tích snapshot; quyết định đó cần thống nhất để bảo đảm tương thích dữ liệu cũ.

### 6.3. Constructor riêng, factory tạo mới và restore an toàn

~~~typescript
// domain/enrollment.ts (tiếp theo)
export class Enrollment {
  #state: EnrollmentState;

  private constructor(
    public readonly id: string,
    public readonly studentId: string,
    public readonly courseId: string,
    initialState: EnrollmentState
  ) {
    nonBlank(id, "INVALID_IDENTITY");
    nonBlank(studentId, "INVALID_IDENTITY");
    nonBlank(courseId, "INVALID_IDENTITY");

    // Kiểm tra lại ngay cả khi caller đã gán kiểu EnrollmentState.
    this.#state = stateFrom(initialState);

    // Cố định các thuộc tính công khai ở runtime;
    // private field #state vẫn thay được bên trong method.
    Object.freeze(this);
  }

  static open(
    id: string,
    studentId: string,
    courseId: string,
    requestedAtMs: number
  ): Enrollment {
    return new Enrollment(id, studentId, courseId, {
      kind: "PENDING",
      requestedAtMs: timestamp(requestedAtMs)
    });
  }

  static restore(raw: unknown): Enrollment {
    if (!isRecord(raw)) invalid("INVALID_STATE");

    const id = nonBlank(raw.id, "INVALID_IDENTITY");
    const studentId = nonBlank(raw.studentId, "INVALID_IDENTITY");
    const courseId = nonBlank(raw.courseId, "INVALID_IDENTITY");
    const state = stateFrom(raw.state);

    return new Enrollment(id, studentId, courseId, state);
  }

  get status(): EnrollmentState["kind"] {
    return this.#state.kind;
  }

  snapshot(): EnrollmentSnapshot {
    return {
      id: this.id,
      studentId: this.studentId,
      courseId: this.courseId,
      // Các trường của state đều là primitive => clone nông là đủ.
      state: { ...this.#state }
    };
  }

  // Các hành vi chuyển trạng thái sẽ được định nghĩa ở phần tiếp theo.
}
~~~

Với thiết kế này:

- `private constructor` hạn chế gọi constructor tùy ý ở cấp TypeScript.
- `#state` là **private field ở runtime JavaScript**; caller không thể lấy tham chiếu để tự gán một state tùy ý qua thuộc tính công khai.
- `Object.freeze(this)` giữ các thuộc tính công khai như `id`, `studentId`, `courseId` khỏi bị gán lại trong runtime JavaScript thông thường. `Object.freeze` không đóng băng nội dung của private field `#state`; method vẫn có thể thay nó.
- `restore(raw: unknown)` không tin tưởng kiểu dữ liệu ở đầu vào, đồng thời xây lại state từ các giá trị đã kiểm tra.
- `snapshot()` trả **bản sao** gồm các primitive, nên người gọi sửa snapshot không làm đổi entity.

**Lưu ý:** `Object.freeze` chỉ đóng băng các thuộc tính sở hữu trực tiếp; nếu state chứa object lồng sâu, array, `Date` hoặc `Map`, cần thiết kế sao chép/bất biến phù hợp. Với một entity thông thường, nên ưu tiên value object bất biến và không trả ra tham chiếu mutable.

## 7. Bảo vệ invariant khi chuyển trạng thái

Hai yêu cầu quan trọng khi triển khai method nghiệp vụ:

1. Chỉ chấp nhận trạng thái nguồn và dữ kiện hợp lệ.
2. **Xây trạng thái mới hoàn chỉnh trước rồi mới gán**, không sửa từng thuộc tính khiến object có thể bị dở dang nếu có lỗi.

### 7.1. Phê duyệt

~~~typescript
// Bên trong class Enrollment
approve(activatedAtMs: number): void {
  const current = this.#state;

  if (current.kind !== "PENDING") {
    invalid("INVALID_TRANSITION");
  }

  const next = stateFrom({
    kind: "ACTIVE",
    requestedAtMs: current.requestedAtMs,
    activatedAtMs
  });

  this.#state = next; // Commit sau khi mọi điều kiện đã đạt.
}
~~~

Nếu thời điểm phê duyệt nhỏ hơn thời điểm gửi, `stateFrom` báo lỗi và `#state` vẫn là `PENDING`. Không có bước gán `kind = "ACTIVE"` trước khi kiểm tra timestamp.

### 7.2. Hủy

~~~typescript
// Bên trong class Enrollment
cancel(cancelledAtMs: number, reason: string): void {
  const current = this.#state;

  if (current.kind !== "PENDING" && current.kind !== "ACTIVE") {
    invalid("INVALID_TRANSITION");
  }

  const next = stateFrom({
    kind: "CANCELLED",
    requestedAtMs: current.requestedAtMs,
    activatedAtMs:
      current.kind === "ACTIVE" ? current.activatedAtMs : null,
    cancelledAtMs,
    reason
  });

  this.#state = next;
}
~~~

Một đăng ký `ACTIVE` lưu được mốc phê duyệt khi chuyển sang `CANCELLED`; một đăng ký hủy từ `PENDING` có `activatedAtMs = null`. Hợp đồng được khai báo rõ, tránh tổ hợp dữ liệu mâu thuẫn.

### 7.3. Hoàn thành

~~~typescript
// Bên trong class Enrollment
complete(completedAtMs: number, evidenceId: string): void {
  const current = this.#state;

  if (current.kind !== "ACTIVE") {
    invalid("INVALID_TRANSITION");
  }

  const next = stateFrom({
    kind: "COMPLETED",
    requestedAtMs: current.requestedAtMs,
    activatedAtMs: current.activatedAtMs,
    completedAtMs,
    evidenceId
  });

  this.#state = next;
}
~~~

Method bảo vệ **hình dạng và tính nhất quán nội bộ** của state: chỉ `ACTIVE` mới hoàn thành, có bằng chứng ID không rỗng và mốc thời gian hợp lệ. Nhưng `evidenceId` không rỗng **không chứng minh người học thực sự đủ điều kiện**. Use case phải lấy bằng chứng đáng tin cậy qua port và domain policy phải đánh giá điều kiện trước khi gọi `complete`. Trong một mô hình chặt chẽ hơn, có thể dùng value object `VerifiedCompletionEvidence` chỉ được tạo qua một chính sách xác minh.

### 7.4. Tại sao xây state mới rồi gán một lần?

Cách viết nguy hiểm:

~~~typescript
completeUnsafe(evidenceId: string, nowMs: number): void {
  this.state.kind = "COMPLETED"; // Đã thay đổi một phần.
  verifyEvidence(evidenceId);   // Có thể throw.
  this.state.completedAtMs = nowMs;
}
~~~

Nếu `verifyEvidence` throw, entity đã ở trạng thái `COMPLETED` nhưng thiếu dữ kiện. Kể cả nếu database chưa lưu, một caller khác đang giữ object này có thể quan sát state sai.

Cách an toàn: **kiểm tra toàn bộ input, tạo kết quả hợp lệ, rồi commit một lần**. Với thao tác đồng bộ như ví dụ, nếu điều kiện không đạt thì object không đổi. Với hành vi có `await`, tránh giữ một phần trạng thái mutable trước điểm chờ; tốt nhất việc lấy dữ liệu bên ngoài xảy ra trong use case, còn transition domain là một thao tác quyết định trên dữ liệu đã có.

## 8. Chứng minh bằng ví dụ trước và sau thao tác

Một số trường hợp cho thấy invariant được giữ ở ba cửa vào:

| Tình huống | Kết quả kỳ vọng | Vì sao? |
| --- | --- | --- |
| `Enrollment.open("", "s-1", "c-1", 1000)` | Báo `INVALID_IDENTITY`, không trả entity | Danh tính rỗng |
| `Enrollment.open("e-1", "s-1", "c-1", NaN)` | Báo `INVALID_TIME`, không trả entity | Timestamp không hợp lệ |
| `restore` snapshot `COMPLETED` thiếu `evidenceId` | Báo `INVALID_EVIDENCE` | State đã lưu không thỏa bất biến |
| `approve(900)` khi `requestedAtMs = 1000` | Báo `INVALID_TIME`, vẫn `PENDING` | Mốc thời gian đi ngược |
| `complete(2000, "proof-1")` khi `PENDING` | Báo `INVALID_TRANSITION`, vẫn `PENDING` | Chuyển đổi bị cấm |
| `cancel(2200, "")` khi `ACTIVE` | Báo `INVALID_REASON`, vẫn `ACTIVE` | Lý do hủy bắt buộc |
| `approve(1500)` từ `PENDING` hợp lệ | Chuyển thành `ACTIVE` | Guard đạt và state mới hợp lệ |
| `complete(2000, "proof-1")` từ `ACTIVE` | Chuyển thành `COMPLETED` | Có timestamp và evidence ID hợp lệ |

Một thiết kế đầy đủ còn cần xác định **ý nghĩa khi lặp lệnh**. Ví dụ lần gọi `approve()` thứ hai sau khi đã `ACTIVE` trong ví dụ bị từ chối; đó là lựa chọn có chủ ý. Nếu API cần idempotency cho retry, application có thể kiểm tra idempotency key và trả lại kết quả giao dịch trước, thay vì làm yếu guard của entity.

## 9. Kiểm thử constructor, restore và trạng thái chuyển đổi

Đối với invariant, **negative tests** có giá trị ngang hoặc lớn hơn happy path. Chúng chứng minh những cách tạo dữ liệu sai thực sự bị chặn.

### 9.1. Kiểm thử tạo mới

~~~typescript
import { strict as assert } from "node:assert";
import {
  Enrollment,
  EnrollmentRuleError
} from "../domain/enrollment";

assert.throws(
  () => Enrollment.open("", "student-1", "course-1", 1000),
  (error: unknown) =>
    error instanceof EnrollmentRuleError &&
    error.code === "INVALID_IDENTITY"
);

assert.throws(
  () => Enrollment.open("enr-1", "student-1", "course-1", Number.NaN),
  (error: unknown) =>
    error instanceof EnrollmentRuleError &&
    error.code === "INVALID_TIME"
);

const created = Enrollment.open(
  "enr-1", "student-1", "course-1", 1000
);

assert.equal(created.status, "PENDING");
assert.equal(created.snapshot().state.kind, "PENDING");
~~~

### 9.2. Kiểm thử restore dữ liệu sai

~~~typescript
assert.throws(
  () => Enrollment.restore({
    id: "enr-1",
    studentId: "student-1",
    courseId: "course-1",
    state: {
      kind: "COMPLETED",
      requestedAtMs: 1000,
      activatedAtMs: 1200,
      completedAtMs: 1800
      // Thiếu evidenceId.
    }
  }),
  (error: unknown) =>
    error instanceof EnrollmentRuleError &&
    error.code === "INVALID_EVIDENCE"
);
~~~

Tương tự, cần kiểm thử snapshot có `kind` lạ, timestamp âm, mốc hoàn thành trước mốc phê duyệt, lý do hủy rỗng hoặc trạng thái không phải object.

### 9.3. Kiểm thử không thay đổi khi bị từ chối

~~~typescript
const enrollment = Enrollment.open(
  "enr-2", "student-1", "course-1", 1000
);

const before = enrollment.snapshot();

assert.throws(
  () => enrollment.approve(999),
  (error: unknown) =>
    error instanceof EnrollmentRuleError &&
    error.code === "INVALID_TIME"
);

assert.deepEqual(enrollment.snapshot(), before);

enrollment.approve(1200);
const active = enrollment.snapshot();

assert.throws(
  () => enrollment.complete(1400, "  "),
  (error: unknown) =>
    error instanceof EnrollmentRuleError &&
    error.code === "INVALID_EVIDENCE"
);

assert.deepEqual(enrollment.snapshot(), active);
~~~

Hai lần `deepEqual` xác nhận **toàn bộ snapshot không đổi**, thay vì chỉ kiểm tra một trường `status`.

### 9.4. Kiểm thử chống rò rỉ trạng thái

~~~typescript
const enrollment = Enrollment.open(
  "enr-3", "student-2", "course-1", 1000
);

const externalSnapshot = enrollment.snapshot();
externalSnapshot.state = {
  kind: "COMPLETED",
  requestedAtMs: 1000,
  activatedAtMs: 1200,
  completedAtMs: 1300,
  evidenceId: "fake"
};

// Chỉ snapshot bên ngoài bị đổi; entity thực vẫn PENDING.
assert.equal(enrollment.status, "PENDING");

// Khi restore, snapshot phải được kiểm tra và sao chép lại.
const restored = Enrollment.restore(enrollment.snapshot());
assert.equal(restored.status, "PENDING");
~~~

Trong ví dụ này, trường state ở snapshot được thay hẳn bằng một object khác. Entity vẫn an toàn vì `snapshot()` trả dữ liệu mới, không trao quyền truy cập vào private field `#state`.

### 9.5. Kiểm thử ma trận trạng thái

Một bộ test tốt lấy **tập trạng thái nguồn × lệnh** từ bảng chuyển đổi. Với mỗi trường hợp cần:

1. Tạo một entity mới ở trạng thái nguồn thích hợp.
2. Thực hiện một lệnh với input hợp lệ và kỳ vọng thành công hoặc lỗi.
3. Nếu thành công, kiểm tra trạng thái và metadata đi kèm.
4. Nếu lỗi, kiểm tra toàn bộ snapshot không đổi.
5. Kiểm tra lại rằng snapshot mới có thể `restore` thành công.

Có thể dùng table-driven tests hoặc property-based tests để tạo chuỗi lệnh ngẫu nhiên. Ví dụ, sau mọi lệnh thành công có thể khẳng định `Enrollment.restore(entity.snapshot())` không throw; sau mọi lệnh bị từ chối snapshot trước/sau bằng nhau.

**Điều các unit test không chứng minh:** các test này chỉ xác nhận logic trong bộ nhớ, chưa chứng minh tính nguyên tử của database hoặc tính nhất quán khi nhiều request đồng thời.

## 10. Tránh các đường vòng phá vỡ encapsulation

Đặt một trường là `private` không tự động bảo vệ toàn bộ entity. Cần xem những con đường dữ liệu có thể đi vào hoặc đi ra:

### 10.1. Setter trạng thái công khai

~~~typescript
// Dễ phá invariant:
class EnrollmentRecord {
  status = "PENDING";
  completedAtMs: number | null = null;
}

const record = new EnrollmentRecord();
record.status = "COMPLETED";
// Không ai bắt record.completedAtMs phải có giá trị.
~~~

Cần thay `setStatus` bằng những hành vi nghiệp vụ như `approve()` và `complete()`, có guard và thao tác commit rõ ràng.

### 10.2. Constructor nhận snapshot tùy ý

~~~typescript
// Bẫy: một kiểu TypeScript không xác minh dữ liệu ở runtime.
function loadEnrollment(raw: unknown): EnrollmentSnapshot {
  return raw as EnrollmentSnapshot;
}
~~~

`as EnrollmentSnapshot` chỉ là **khẳng định với compiler**; nó không kiểm tra giá trị. Từ API, database, cache hoặc queue, nên coi input là `unknown`, parse và validate trước khi xây entity.

### 10.3. Trả tham chiếu mutable ra ngoài

~~~typescript
// Không nên làm:
get rawState(): MutableState {
  return this.state; // Caller có thể sửa object nội bộ.
}
~~~

Với đối tượng lồng nhau, một phép copy nông có thể chưa đủ. Ví dụ `snapshot().items.push(...)` sẽ sửa state nội bộ nếu cả hai vẫn trỏ đến cùng array. Có thể dùng value object bất biến, tạo bản sao sâu phù hợp hoặc chỉ cung cấp các thao tác đọc.

### 10.4. Tin rằng `readonly` là cơ chế bảo mật runtime

Trong TypeScript, `readonly` chủ yếu ngăn một số phép gán tại **thời điểm kiểm tra type**. Nó không ngăn JavaScript thuần, reflection hoặc code dùng ép kiểu sai sửa trường runtime. `#private` của JavaScript cung cấp encapsulation runtime mạnh hơn đối với private field; `Object.freeze` có thể chặn gán lại public identity.

Các biện pháp này bảo vệ **hành vi truy cập nội bộ**; chúng không thay thế quy tắc xác thực, quyền truy cập, transaction hoặc kiểm tra dữ liệu lúc khôi phục.

### 10.5. ORM ghi thẳng vào trường domain

Một số ORM thuận tiện khi có public constructor rỗng, setter công khai hoặc decorator và lazy loading. Nếu các yêu cầu đó khiến entity có thể tồn tại ở trạng thái sai, nên tách **persistence model** khỏi **domain entity**. Adapter ánh xạ record thành snapshot và gọi `Enrollment.restore(...)` để xác nhận.

Không mặc định coi class có decorator ORM là entity của Clean Architecture: **cùng tên “entity” có thể chỉ hai trách nhiệm khác nhau**.

## 11. Khởi tạo hợp lệ không bảo đảm ghi đồng thời hợp lệ

Một entity có thể được tạo và chuyển trạng thái đúng trong bộ nhớ nhưng kết quả vẫn sai sau khi lưu vì nhiều request cùng thao tác.

### 11.1. Bất biến chỉ nằm trong một entity

Ví dụ, `complete()` không cho hoàn thành khi chưa `ACTIVE`. Domain entity có đủ dữ liệu để kiểm tra và bảo vệ trạng thái ngay trong bộ nhớ.

### 11.2. Bất biến trải nhiều bản ghi

Quy tắc “mỗi cặp người học–khóa học chỉ có một bản đăng ký” yêu cầu nhìn ra ngoài một entity. Nếu hai request đều thấy chưa tồn tại và cùng tạo, guard trong hai entity không ngăn được trùng.

Hợp đồng port có thể nói rõ semantics:

~~~typescript
// application/enrollment-writer.ts
export type CreateEnrollmentOutcome =
  | { status: "created"; enrollmentId: string }
  | { status: "already-exists"; enrollmentId: string };

export interface EnrollmentWriter {
  createOnce(enrollment: Enrollment): Promise<CreateEnrollmentOutcome>;
}
~~~

Adapter persistence triển khai thao tác **nguyên tử**, chẳng hạn PostgreSQL unique constraint trên `(student_id, course_id)` và câu lệnh insert phù hợp. Việc thiết kế constraint phải dựa trên **chính sách đã xác nhận**: có cho phép nhiều lần đăng ký sau khi hủy hay không?

### 11.3. Lost update khi hai request sửa cùng entity

Giả sử cả hai request tải `PENDING`:

- Request A gọi `approve()` thành công trong bộ nhớ và định lưu `ACTIVE`.
- Request B gọi `cancel()` thành công trong bộ nhớ và định lưu `CANCELLED`.
- Nếu cả hai ghi đè không kiểm tra, người dùng có thể nhận hai phản hồi thành công nhưng chỉ một kết quả cuối còn lại.

**Optimistic concurrency control** là một giải pháp phù hợp khi domain aggregate được tải với phiên bản:

~~~sql
UPDATE enrollments
SET status = $1,
    version = version + 1
WHERE id = $2
  AND version = $3;
~~~

Adapter cần ghi cả **metadata liên quan đến trạng thái** trong cùng transaction; đoạn SQL chỉ minh họa điều kiện version. Nếu số dòng cập nhật bằng 0, adapter trả `conflict`, không âm thầm ghi đè.

Use case có thể tải lại entity và đánh giá lại quy tắc trên trạng thái mới nếu chính sách cho phép retry. Không nên chỉ chạy lại `UPDATE` với version mới mà bỏ qua guard đã kiểm tra trên dữ liệu cũ.

### 11.4. Phân chia trách nhiệm

| Vùng | Trách nhiệm |
| --- | --- |
| **Domain** | Mô tả và bảo vệ bất biến nội bộ, kiểm tra chuyển trạng thái |
| **Use case** | Tải entity, xác minh actor/dữ kiện tin cậy, gọi hành vi, yêu cầu lưu |
| **Port** | Công bố semantics lưu, uniqueness và kết quả conflict mà ứng dụng cần |
| **Adapter/DB** | Transaction, unique constraint, optimistic locking, ánh xạ dữ liệu |
| **Composition root** | Ghép adapter thật với use case, không sở hữu rule nghiệp vụ |
| **Controller/presenter** | Kiểm tra request và trình bày lỗi/kết quả qua giao thức |

Dependency Rule yêu cầu hướng import từ adapter/framework vào các hợp đồng và chính sách bên trong. Entity không cần biết SQL hay framework để hiểu một chuyển đổi hợp lệ.

## 12. Thao tác có side effect và nguyên tắc commit

Trong ví dụ, chuyển trạng thái diễn ra thuần trong bộ nhớ. Nếu chuyển đổi còn phải gửi email, cập nhật database và phát sự kiện, hãy phân biệt **thay đổi trạng thái entity** với **hoàn tất toàn bộ tác vụ ứng dụng**.

Một chuỗi nguy hiểm:

~~~text
1. Entity chuyển ACTIVE -> COMPLETED.
2. Gửi email thành công.
3. Database lưu thất bại.
4. Người học nhận email hoàn thành dù trạng thái chưa commit.
~~~

Phương án phù hợp thường là:

1. Use case chuẩn bị dữ kiện và xác minh quy tắc.
2. Entity thực hiện chuyển trạng thái hợp lệ trong bộ nhớ.
3. Adapter lưu entity và những thay đổi cần nguyên tử trong transaction.
4. Sau khi commit, xử lý các tác vụ không bắt buộc đồng bộ.
5. Khi cần bảo đảm phát event sau commit, ghi **outbox** trong cùng transaction rồi relay gửi sau; consumer xử lý message trùng an toàn.

Không nên đưa I/O vào method entity chỉ để “giữ tất cả thao tác trong một hàm”. Domain có thể ghi nhận một **domain event** như `EnrollmentCompleted` dưới dạng dữ liệu, còn use case/adapter quyết định cách lưu và chuyển sự kiện sang hệ thống ngoài.

Nếu lưu thất bại, **entity trong bộ nhớ có thể đã thay đổi** mặc dù database chưa commit. Đây là sự khác biệt quan trọng giữa **an toàn nội bộ của một transition** và **an toàn của toàn bộ use case**. Ứng dụng phải xử lý conflict/rollback bằng cách bỏ instance làm việc, tải lại và đánh giá lại quy tắc hoặc dùng cách quản lý unit of work phù hợp. Đừng coi instance đã chuyển trạng thái trong bộ nhớ là bằng chứng giao dịch đã thành công.

## 13. Thiết kế kiểu dữ liệu để biểu diễn trạng thái sai khó hơn

Một entity dùng một enum trạng thái cộng nhiều field tùy chọn dễ tạo tổ hợp sai:

~~~typescript
// Dễ tạo tổ hợp dữ liệu mâu thuẫn.
type WeakEnrollment = {
  status: "PENDING" | "ACTIVE" | "COMPLETED";
  approvedAtMs?: number;
  completedAtMs?: number;
  evidenceId?: string;
};
~~~

Ví dụ:

~~~typescript
const invalidButTypeChecks: WeakEnrollment = {
  status: "COMPLETED"
  // TypeScript vẫn chấp nhận vì các field đều optional.
};
~~~

Một **discriminated union** giúp compiler yêu cầu các trường đi kèm đúng biến thể:

~~~typescript
type BetterState =
  | { kind: "PENDING"; requestedAtMs: number }
  | {
      kind: "ACTIVE";
      requestedAtMs: number;
      activatedAtMs: number;
    }
  | {
      kind: "COMPLETED";
      requestedAtMs: number;
      activatedAtMs: number;
      completedAtMs: number;
      evidenceId: string;
    };
~~~

Dù vậy, type system chưa bảo đảm được mọi quan hệ, ví dụ `completedAtMs >= activatedAtMs` hoặc `evidenceId` không rỗng. Vì thế cần **kết hợp** type có cấu trúc rõ, validation runtime, hành vi domain và kiểm thử.

### Factory trả Result thay vì throw

Không bắt buộc dùng exception. Một dự án có thể chọn `Result<Enrollment, DomainError>` để thể hiện lỗi nghiệp vụ như một nhánh có thể dự đoán:

~~~typescript
type Result<T> =
  | { ok: true; value: T }
  | { ok: false; code: EnrollmentErrorCode };

function tryOpen(input: {
  id: string;
  studentId: string;
  courseId: string;
  requestedAtMs: number;
}): Result<Enrollment> {
  try {
    return {
      ok: true,
      value: Enrollment.open(
        input.id,
        input.studentId,
        input.courseId,
        input.requestedAtMs
      )
    };
  } catch (error) {
    if (error instanceof EnrollmentRuleError) {
      return { ok: false, code: error.code };
    }
    throw error; // Không nuốt lỗi lập trình ngoài dự đoán.
  }
}
~~~

Điều cốt lõi không phải chọn exception hay Result, mà là **không trả một entity không hợp lệ** và **không để lỗi bị bỏ qua**.

## 14. Khi nào dùng entity bất biến hoàn toàn?

Một lựa chọn khác là chuyển trạng thái bằng hàm trả **entity mới**:

~~~typescript
type Transition<T> =
  | { ok: true; value: T }
  | { ok: false; code: "INVALID_TRANSITION" };

interface ImmutableEnrollment {
  readonly status: "PENDING" | "ACTIVE";
  approve(): Transition<ImmutableEnrollment>;
}
~~~

Với mô hình bất biến, entity cũ giữ nguyên; chuyển đổi hợp lệ tạo phiên bản mới. Cách này hữu ích trong lập trình hàm, event sourcing hoặc workflow cần so sánh các snapshot.

Nhưng **bất biến đối tượng (immutable object)** và **bất biến nghiệp vụ (invariant)** là hai khái niệm khác nhau. Một object có thể bị đóng băng hoàn toàn mà vẫn chứa dữ liệu sai ngay từ lúc tạo. Dùng object bất biến vẫn cần factory/restore và guard để chỉ tạo được state hợp lệ.

Chọn mutable entity có encapsulation hay immutable entity tùy ngôn ngữ, mức độ phức tạp và cơ chế lưu trữ. Cả hai đều có thể tuân thủ Clean Architecture nếu chính sách không phụ thuộc hạ tầng.

## 15. Những lỗi thiết kế dễ gặp

| Dấu hiệu | Vì sao nguy hiểm? | Cách xử lý |
| --- | --- | --- |
| Constructor nhận mọi thuộc tính mà không kiểm tra | Có thể tạo entity sai ngay từ đầu | Factory kiểm tra input và invariant |
| ORM “hydrate” object rồi bỏ qua validation | Bản ghi cũ/hỏng đi vào domain | `restore(unknown)` kiểm tra runtime và tạo bản sao |
| Public `setStatus` cho mọi trạng thái | Caller có thể bỏ qua guard | Dùng hành vi theo ngôn ngữ miền |
| Method sửa `status` trước rồi mới kiểm tra metadata | Throw để lại trạng thái nửa chừng | Kiểm tra và xây next state rồi mới gán |
| Chỉ dùng `readonly` để bảo vệ runtime | JS/ép kiểu vẫn có thể sửa | Private field, immutable value, copy và đóng băng phù hợp |
| Getter trả thẳng array/object nội bộ | Caller sửa từ ngoài, vượt method domain | Trả bản sao hoặc giá trị bất biến |
| Dùng `Date.now()` trực tiếp trong mọi transition | Khó test mốc thời gian, dễ không nhất quán | Truyền thời điểm từ use case/Clock port |
| Tin boolean `requirementsMet` từ client | Có thể tự khai đã hoàn thành | Lấy bằng chứng đáng tin cậy, policy kiểm tra |
| Domain gọi SQL/HTTP để bảo vệ invariant | Vi phạm Dependency Rule, test khó | Use case nạp dữ kiện qua port, domain quyết định |
| Kiểm tra trùng rồi insert bằng hai câu lệnh không nguyên tử | Hai request đồng thời vẫn tạo trùng | Unique constraint + thao tác ghi nguyên tử |
| Lưu entity không có version | Hai transition hợp lệ trên bản cũ ghi đè nhau | Optimistic locking/transaction |
| Chỉ test happy path | Không biết đường sai có bị chặn hay không | Test từng guard, restore hỏng và state sau lỗi |
| Dùng deep freeze mà không biết semantics của `Date`/`Map` | Tin nhầm object đã thực sự bất biến | Dùng value object và kiểm soát mutation theo kiểu dữ liệu |
| Biến mọi rule thành một domain service chung | Entity thiếu khả năng tự bảo vệ | Đặt invariant thuộc đối tượng ngay trong entity |

## 16. Checklist review entity

Khi review một entity trong pull request, có thể đối chiếu:

- **Danh tính:** factory có từ chối ID rỗng/sai định dạng theo quy tắc đã thống nhất?
- **Trạng thái ban đầu:** có đường tạo nào khởi đầu ở trạng thái không hợp lệ?
- **Khôi phục:** dữ liệu từ database/cache/JSON có được kiểm tra runtime và sao chép, hay chỉ ép kiểu?
- **Encapsulation:** caller có thể sửa trực tiếp trạng thái, collection hoặc metadata quan trọng không?
- **Chuyển đổi:** mỗi method có tên nghiệp vụ, guard trạng thái nguồn và dữ kiện bắt buộc?
- **Tính nguyên vẹn sau lỗi:** khi throw/Result lỗi, snapshot trước và sau có giống nhau?
- **Mốc thời gian:** quan hệ thứ tự có được kiểm tra, và mốc thời gian có đến từ nguồn phù hợp?
- **Bằng chứng:** entity có đang tin dữ kiện do client tự khai khi thực tế cần dữ liệu đã xác minh?
- **Phụ thuộc:** domain có import ORM, HTTP framework, message broker hoặc adapter không?
- **Ghi dữ liệu:** invariant liên bản ghi và lost update có được port/adapter/transaction xử lý?
- **Kiểm thử:** có test tạo mới, restore hỏng, chuyển đổi được phép, chuyển đổi bị cấm và mutation leak?
- **Thay đổi chính sách:** nếu nghiệp vụ thêm trạng thái, có cập nhật đồng bộ loại trạng thái, guard, restore và test?

Checklist này giúp làm rõ **trách nhiệm thực tế** của entity. Không cần thêm interface hoặc service cho từng method thuần chỉ để biểu diễn kiến trúc nhiều tầng.

## 17. Bài tập vận dụng

### Bài tập 1 — Invariant có đủ mạnh?

Một entity `Certificate` có các trường `status: "ISSUED" | "REVOKED"`, `issuedAt` và `revokedAt` tùy chọn. Hãy xác định ít nhất ba bất biến giữa trạng thái và thời điểm.

**Gợi ý:** Chứng nhận đã cấp cần có mốc cấp; chứng nhận thu hồi phải có mốc thu hồi không trước mốc cấp; trạng thái chưa thu hồi không nên có mốc thu hồi nếu mô hình không cho phép.

### Bài tập 2 — Phục hồi dữ liệu cũ

Một bản ghi `Enrollment` trong database có trạng thái `COMPLETED` nhưng `evidenceId` rỗng. Adapter nên ép kiểu rồi trả entity, tự điền một chuỗi giả, hay báo dữ liệu không hợp lệ?

**Gợi ý:** Không ngụy tạo bằng chứng. Báo lỗi/đưa vào luồng xử lý dữ liệu lỗi hoặc migration được phê duyệt; giữ invariant ở domain.

### Bài tập 3 — Thao tác thất bại giữa chừng

Một method làm `this.status = "CANCELLED"` rồi gọi hàm `validateReason(reason)`. Vì sao cách này nguy hiểm? Hãy viết lại theo nguyên tắc “validate → tạo next state → commit”.

**Gợi ý:** Nếu kiểm tra lý do thất bại, object đã đổi status. Kiểm tra reason trước và chỉ thay state khi đã đạt toàn bộ guard.

### Bài tập 4 — Tính nhất quán giữa nhiều bản ghi

Quy tắc giới hạn 30 chỗ học. Hai request cùng đọc `seatsUsed = 29` và tạo hai enrollment. Tại sao invariant trong từng Enrollment không bảo vệ được giới hạn?

**Gợi ý:** Giới hạn phụ thuộc số lượng đăng ký chung; cần một đơn vị nhất quán ở persistence (ví dụ giữ chỗ nguyên tử hoặc transaction có điều kiện), đồng thời domain nêu rõ chính sách.

### Bài tập 5 — Private field đã đủ?

Một entity dùng `#state` nhưng getter `getItems()` trả thẳng array sản phẩm trong `#state`. Caller chạy `entity.getItems().push(...)`. Invariant có an toàn không?

**Gợi ý:** Không. Private chỉ che tham chiếu tới field; getter đã rò rỉ tham chiếu mutable. Trả bản sao/bất biến hoặc chỉ cung cấp method có guard.

### Bài tập 6 — Hai lần phê duyệt

Client gửi lại `ApproveEnrollment` sau timeout; database đã lưu `ACTIVE` từ lần đầu. Entity trong ví dụ sẽ từ chối `approve()` lần nữa. Đây có phải lỗi?

**Gợi ý:** Không nhất thiết. Guard entity vẫn đúng. API cần quyết định semantics retry/idempotency riêng: dùng idempotency key và trả lại kết quả cũ hoặc trả lỗi phù hợp, thay vì mở rộng tùy tiện chuyển đổi `ACTIVE → ACTIVE`.

### Bài tập 7 — Dữ kiện hoàn thành

Một use case nhận `POST /complete` với `{ "requirementsMet": true }` từ người học. Có đủ để gọi `Enrollment.complete()` không?

**Gợi ý:** Không. Giá trị do client tự khai không phải bằng chứng. Use case cần kiểm tra tiến độ qua port và domain policy, sau đó chuyển bằng chứng đã xác minh vào method.

## 18. Ghi nhớ

**Entity hợp lệ từ lúc được tạo ra, hợp lệ khi được khôi phục và tiếp tục hợp lệ sau mọi hành vi công khai.** Factory, validation runtime, encapsulation, hành vi có guard, thiết kế state theo biến thể và thao tác commit một lần là những công cụ giúp giữ cam kết này.

**Invariant trong entity khác với tính nhất quán của toàn bộ hệ thống.** Entity bảo vệ những quy tắc mà nó sở hữu; use case lấy dữ kiện và điều phối qua port; adapter/database dùng constraint, transaction và version để bảo vệ những ràng buộc qua nhiều bản ghi hoặc request đồng thời. Giữ rõ ranh giới này là cách Clean Architecture cho phép thay đổi giao diện, cơ sở dữ liệu và framework mà không làm suy yếu chính sách nghiệp vụ.
