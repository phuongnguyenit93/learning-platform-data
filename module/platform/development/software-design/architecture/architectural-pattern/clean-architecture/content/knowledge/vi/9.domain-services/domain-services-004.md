# Ưu tiên hàm tính toán thuần khi quy tắc chỉ phụ thuộc dữ liệu đầu vào

## 1. Khi chính sách nghiệp vụ không cần biết thế giới bên ngoài

Giả sử một nền tảng học tập cần quyết định người học có đủ điều kiện nhận chứng nhận hay chưa. Chính sách minh họa:

- Lượt đăng ký phải ở trạng thái **COMPLETED**.
- Mọi bài học bắt buộc phải được đánh dấu hoàn tất.
- Bài đánh giá cuối phải có điểm và đạt ngưỡng do khóa học quy định.

Để đưa ra quyết định, hệ thống cần dữ liệu về lượt đăng ký, các bài bắt buộc, bài đã hoàn thành và điểm đánh giá. Nhưng **sau khi có đủ dữ liệu**, phép xét điều kiện không cần mở kết nối database, gửi HTTP, đọc biến môi trường hay hỏi đồng hồ hệ thống. Nó chỉ cần tính toán trên đầu vào và trả kết quả.

Đây là tình huống phù hợp để **ưu tiên một hàm tính toán thuần (pure function)** biểu diễn domain policy, thay vì tạo một service nắm trực tiếp repository, framework hoặc trạng thái toàn cục.

Bài thuộc chương **Dịch vụ miền (Domain Services)** trong module Clean Architecture. Mục tiêu là hiểu cách:

1. Nhận diện quy tắc thực sự chỉ phụ thuộc dữ liệu đầu vào.
2. Phân biệt domain service, entity/value object, application service (use case) và technical utility.
3. Thiết kế chữ ký hàm phản ánh chính sách bằng thuật ngữ nghiệp vụ.
4. Chuyển I/O, thời gian, cấu hình, lưu trữ và các side effect ra đúng boundary.
5. Kiểm thử tính xác định, tính bất biến đầu vào và các điểm biên chính sách.
6. Giữ Dependency Rule và xử lý đúng các vấn đề consistency khi dữ liệu thực tế thay đổi.

**Nguyên tắc trung tâm:** nếu một quyết định nghiệp vụ có thể được xác định hoàn toàn từ các dữ kiện đã có, hãy biểu diễn nó như một phép tính trên những dữ kiện ấy trước khi cân nhắc một service có side effect.

## 2. Hàm thuần là gì?

Một hàm được gọi là **thuần** khi, xét theo hành vi quan sát được của chương trình:

- **Tính xác định:** với cùng giá trị đầu vào và cùng quy tắc, kết quả có cùng giá trị.
- **Không có side effect quan sát được:** hàm không sửa dữ liệu đầu vào, không ghi trạng thái bên ngoài, không thực hiện I/O hay làm thay đổi môi trường của bên gọi.

Ví dụ đơn giản:

~~~typescript
export function hasPassed(
  score: number,
  passingScore: number
): boolean {
  return score >= passingScore;
}

hasPassed(79, 70); // true
hasPassed(64, 70); // false
~~~

Kết quả chỉ phụ thuộc hai đối số. Hàm không truy cập database, không sửa một object toàn cục và không cần mock framework để kiểm thử.

Ngược lại:

~~~typescript
let currentPassingScore = 70;

export function hasPassedUsingGlobalConfig(score: number): boolean {
  return score >= currentPassingScore;
}
~~~

Với cùng `score = 68`, kết quả có thể đổi nếu một đoạn mã khác sửa `currentPassingScore`. Đó là **phụ thuộc ẩn**, khiến hàm không còn thuần theo đầu vào khai báo.

### Pure không đồng nghĩa với “không có biến cục bộ”

Một hàm có thể tạo array, `Set` hoặc object cục bộ để tính toán rồi trả giá trị mới. Việc thay đổi cấu trúc dữ liệu **chỉ tồn tại bên trong lời gọi** và không rò rỉ ra ngoài không phải side effect làm mất tính thuần theo nghĩa sử dụng ở đây.

~~~typescript
export function missingLessons(
  required: readonly string[],
  completed: readonly string[]
): string[] {
  const completedSet = new Set(completed); // Dữ liệu cục bộ
  return required.filter(id => !completedSet.has(id));
}
~~~

Hàm không sửa `required` hay `completed`. Nó trả array mới; bên gọi có thể tự sửa array trả về nhưng không thay đổi input hoặc trạng thái ẩn của domain.

### Pure không đồng nghĩa với “luôn thành công”

Một hàm thuần có thể:

- Trả kết quả không đủ điều kiện.
- Trả một kiểu `Result` có lỗi xác định.
- Ném lỗi xác định khi nhận đầu vào vi phạm tiền điều kiện.

Quan trọng là lỗi/kết quả phụ thuộc vào **giá trị đầu vào**, không phụ thuộc trạng thái ẩn hoặc hiệu ứng bên ngoài. Trong logic nghiệp vụ, thường nên phân biệt **dữ kiện không hợp lệ** với **dữ kiện hợp lệ nhưng không đáp ứng chính sách**.

## 3. Chọn domain service hay method trên entity?

Không phải quy tắc nào cũng cần một domain service. Hãy đặt hành vi ở nơi **sở hữu ý nghĩa của nó**.

| Câu hỏi | Vị trí thường thích hợp | Ví dụ |
| --- | --- | --- |
| Quy tắc thuộc tự nhiên về **một entity** và dữ liệu của nó? | Method trên entity | `Course.ensureEnrollmentOpenAt(nowMs)` |
| Quy tắc mô tả một **giá trị** với invariant và phép toán? | Value Object | `ProgressPercent.increaseBy(points)` |
| Quy tắc phối hợp **nhiều dữ kiện miền** và không thuộc riêng entity nào? | Domain service/policy, ưu tiên hàm thuần | `evaluateCertificationEligibility(facts)` |
| Cần tải dữ liệu, gọi nhiều port, điều phối transaction hoặc kết quả? | Application service/use case | `IssueCertificate.execute(input)` |
| Cần truy vấn SQL, gọi API, gửi email, nhận HTTP request? | Adapter/framework | `PostgresCertificationFactsReader` |
| Hàm chỉ là biến đổi kỹ thuật, không mang ngôn ngữ nghiệp vụ? | Utility ở tầng phù hợp | `parseIsoTimestamp`, `formatJson` |

Một **domain service** là nơi thể hiện hành vi có ý nghĩa miền nhưng không thuộc tự nhiên về một entity/value object. Nó **không phải** nơi mặc định chứa mọi thứ có hậu tố `Service`.

Ví dụ, nếu `Course` đã có đủ trạng thái và hạn chót, một method `course.canEnrollAt(time)` thường rõ hơn một `CourseDomainService.canEnroll(course, time)` chỉ chuyển tiếp lời gọi. Ngược lại, đánh giá chứng nhận dựa trên đăng ký, danh sách bài bắt buộc và điểm bài kiểm tra có thể là một policy độc lập.

### Domain service có bắt buộc là class?

Không. Trong nhiều trường hợp, một **hàm có tên nghiệp vụ** là biểu diễn đơn giản và rõ nhất:

~~~typescript
const decision = evaluateCertificationEligibility(facts);
~~~

Một class stateless với method `evaluate(facts)` cũng có thể phù hợp khi dự án tổ chức các policy theo nhóm hoặc cần cấu trúc API khác. Tuy nhiên, nếu class chỉ chứa một method thuần và không có trạng thái/đa hình cần thiết, không nên tạo constructor, interface, factory hoặc dependency injection chỉ vì quen gọi mọi thứ là service.

### Domain service có thể có I/O không?

Một số mô hình DDD cho phép domain service phối hợp abstraction miền; nhưng trong cách áp dụng **Clean Architecture** của bài này, khi quy tắc thực sự chỉ phụ thuộc dữ kiện, ta ưu tiên **thu thập dữ liệu bằng use case qua port**, rồi đưa các giá trị vào hàm domain thuần.

Nếu cần I/O, hãy đặt phần lấy dữ liệu ở **boundary phù hợp**. Domain không nên import ORM, REST client hay message broker. Một domain service không tự nhiên trở thành phần trong chỉ nhờ tên thư mục `domain/`.

## 4. Vì sao ưu tiên hàm thuần giúp Clean Architecture?

Hàm thuần có một số lợi ích cụ thể:

| Lợi ích | Tác dụng trong dự án |
| --- | --- |
| **Dễ kiểm thử** | Không cần chạy database, broker hay framework để thử mọi nhánh chính sách. |
| **Dễ tái lập lỗi** | Lưu lại bộ input là có thể tái hiện cùng quyết định. |
| **Dễ đọc hợp đồng** | Các dữ kiện đầu vào và kết quả được thể hiện trong chữ ký hàm. |
| **Giảm ghép nối** | Chính sách không phụ thuộc công nghệ hoặc môi trường chạy. |
| **Dễ dùng lại** | HTTP, CLI và background job đều có thể gọi cùng quy tắc. |
| **Dễ so sánh chính sách** | Có thể test phiên bản quy tắc cũ và mới trên cùng bộ dữ kiện. |
| **Dễ tách phần không ổn định** | Đồng hồ, cấu hình, network và persistence được đưa ra boundary. |

Đây không phải khẳng định hàm thuần luôn nhanh hơn hoặc luôn ít code hơn. Lợi ích quan trọng nhất là **ranh giới giữa quyết định nghiệp vụ và việc thu thập/thay đổi dữ liệu trở nên rõ ràng**.

~~~mermaid
flowchart LR
    H["HTTP / CLI Controller"] --> U["IssueCertificate<br/>Use Case"]
    U --> R["CertificationFactsReader<br/>Port"]
    A["Postgres / API Adapter"] -.->|"hiện thực"| R
    A --> DB[("Database / Service")]
    U --> P["evaluateCertificationEligibility()<br/>Domain Policy thuần"]
    P --> D["EligibilityDecision<br/>Giá trị kết quả"]
    U --> W["CertificateWriter<br/>Port"]
    B["Persistence Adapter"] -.->|"hiện thực"| W
~~~

Mũi tên thể hiện phụ thuộc mã nguồn và lời gọi ở mức khái quát: use case dùng port; adapter hiện thực port. **Hàm domain policy không phụ thuộc bất cứ adapter nào**, chỉ nhận đối tượng chứa các dữ kiện đã được chuẩn hóa.

## 5. Phân tích chính sách trước khi viết code

Xét lại tính năng cấp chứng nhận cho người học. Trong ví dụ, giả sử sản phẩm đã xác nhận:

- **R-01:** Lượt đăng ký phải có trạng thái `COMPLETED`.
- **R-02:** Phải hoàn thành **tất cả** bài học bắt buộc.
- **R-03:** Phải có điểm đánh giá cuối cùng.
- **R-04:** Điểm phải **lớn hơn hoặc bằng** ngưỡng đạt.
- **R-05:** Ngưỡng đạt và điểm dùng **số nguyên 0–100**; một khóa học có ít nhất một bài học bắt buộc.
- **R-06:** Danh sách bài bắt buộc là **tập hợp**: thứ tự và phần tử trùng không ảnh hưởng quyết định.
- **R-07:** Hoàn thành bài không thuộc tập bắt buộc không làm mất điều kiện đủ.

Các giả định R-05 và R-06 cần được xác nhận với nghiệp vụ thực tế. Có sản phẩm cho khóa học không có bài bắt buộc, cho điểm thập phân hoặc yêu cầu đạt điểm cao nhất trong nhiều lần thi; lúc đó mô hình và test phải thay đổi.

### Những dữ kiện đầu vào tối thiểu

| Dữ kiện | Kiểu/ngữ nghĩa | Dùng cho quy tắc |
| --- | --- | --- |
| `enrollmentStatus` | Trạng thái lượt đăng ký | R-01 |
| `requiredLessonIds` | Các ID bài bắt buộc, theo tập hợp | R-02 |
| `completedLessonIds` | Các ID bài đã hoàn tất | R-02, R-07 |
| `finalScore` | Số nguyên 0–100 hoặc `null` nếu chưa có | R-03, R-04 |
| `passingScore` | Ngưỡng đạt 0–100, do chính sách khóa học cung cấp | R-04 |

Không có những dữ kiện như SQL connection, tên route, HTTP request, email client hoặc dependency injection container. Chúng không cần thiết để **ra quyết định**.

### Kết quả nên giải thích được vì sao

Một kết quả boolean `true/false` có thể đủ với một quy tắc cực nhỏ. Với quyết định nhiều điều kiện, trả kết quả có cấu trúc giúp use case và test hiểu được lý do:

- `eligible`: có đủ điều kiện không?
- `reasons`: những quy tắc nào chưa đạt?
- `missingLessonIds`: những bài bắt buộc còn thiếu?

Các **mã lý do** thuộc ngôn ngữ miền. Controller mới ánh xạ thành văn bản giao diện hoặc mã HTTP; domain không nên tự trả `409 Conflict` hoặc thông báo phụ thuộc ngôn ngữ.

## 6. Tạo snapshot dữ kiện hợp lệ trước khi tính

Hàm thuần không có nghĩa phải chấp nhận mọi object bất kỳ. Nếu input có `finalScore = NaN` hay `passingScore = -10`, phép tính có thể cho kết quả sai mà không báo lỗi.

Ta có thể tạo một **value object chứa snapshot dữ kiện hợp lệ**, chịu trách nhiệm:

1. Kiểm tra dữ liệu đến từ boundary ở **runtime**.
2. Chuẩn hóa danh sách bài học thành tập hợp có thứ tự ổn định.
3. Tạo bản sao và đóng băng dữ liệu để caller không sửa ngầm trong lúc xét chính sách.
4. Trả một object tin cậy cho domain service.

### 6.1. Kiểu dữ liệu và lỗi miền

~~~typescript
// domain/certification-facts.ts
export type EnrollmentStatus =
  | "PENDING"
  | "ACTIVE"
  | "COMPLETED"
  | "CANCELLED";

export class InvalidCertificationFacts extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "InvalidCertificationFacts";
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function validPercent(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isInteger(value) &&
    value >= 0 &&
    value <= 100;
}

function normalizedLessonIds(
  raw: unknown,
  requireNonEmpty: boolean
): readonly string[] {
  if (!Array.isArray(raw)) {
    throw new InvalidCertificationFacts("INVALID_LESSON_IDS");
  }

  const result: string[] = [];

  for (const id of raw) {
    if (typeof id !== "string" || !/^lesson-[a-z0-9]+$/.test(id)) {
      throw new InvalidCertificationFacts("INVALID_LESSON_IDS");
    }
    result.push(id);
  }

  const uniqueSorted = [...new Set(result)].sort();

  if (requireNonEmpty && uniqueSorted.length === 0) {
    throw new InvalidCertificationFacts("NO_REQUIRED_LESSONS");
  }

  return Object.freeze(uniqueSorted);
}
~~~

Regex ở ví dụ chỉ là **quy ước mã bài học của mô hình minh họa**. Nếu hệ thống thật hỗ trợ ID khác, nên dùng `LessonId` value object với quy tắc đã xác nhận.

### 6.2. Factory chặn dữ kiện không hợp lệ

~~~typescript
// domain/certification-facts.ts (tiếp theo)
export class CertificationFacts {
  private constructor(
    public readonly enrollmentStatus: EnrollmentStatus,
    public readonly requiredLessonIds: readonly string[],
    public readonly completedLessonIds: readonly string[],
    public readonly finalScore: number | null,
    public readonly passingScore: number
  ) {
    Object.freeze(this);
  }

  static create(raw: unknown): CertificationFacts {
    if (!isRecord(raw)) {
      throw new InvalidCertificationFacts("INVALID_FACTS");
    }

    const allowedStatuses: readonly string[] = [
      "PENDING", "ACTIVE", "COMPLETED", "CANCELLED"
    ];

    if (
      typeof raw.enrollmentStatus !== "string" ||
      !allowedStatuses.includes(raw.enrollmentStatus)
    ) {
      throw new InvalidCertificationFacts("INVALID_STATUS");
    }

    const finalScore = raw.finalScore;

    if (finalScore !== null && !validPercent(finalScore)) {
      throw new InvalidCertificationFacts("INVALID_FINAL_SCORE");
    }

    if (!validPercent(raw.passingScore)) {
      throw new InvalidCertificationFacts("INVALID_PASSING_SCORE");
    }

    const required = normalizedLessonIds(raw.requiredLessonIds, true);
    const completed = normalizedLessonIds(raw.completedLessonIds, false);

    return new CertificationFacts(
      raw.enrollmentStatus as EnrollmentStatus,
      required,
      completed,
      finalScore === null ? null : (finalScore as number),
      raw.passingScore
    );
  }
}
~~~

**Chú ý:** `CertificationFacts.create` nhận `unknown`, không dùng `raw as CertificationFacts` để giả vờ đã xác minh dữ liệu. Hai mảng được sao chép, loại trùng, sắp xếp và đóng băng. Các thuộc tính khác là primitive; `Object.freeze(this)` ngăn gán lại trực tiếp ở runtime thông thường.

Nếu nghiệp vụ **không cho phép** danh sách ID trùng, hãy từ chối đầu vào trùng thay vì loại trùng. Trong ví dụ này, R-06 đã xác định rằng danh sách có ngữ nghĩa tập hợp.

Value object chỉ xác minh **hình dạng và invariant của dữ kiện**. Việc bảo đảm `completedLessonIds` thực sự phản ánh tiến độ của người học thuộc nguồn dữ liệu tin cậy và hợp đồng của port, không phải do một client tự khai báo.

## 7. Viết domain service như một hàm thuần

Khi `CertificationFacts` đã hợp lệ, chính sách chỉ cần tính tập bài còn thiếu, so sánh điểm và xây kết quả.

~~~typescript
// domain/evaluate-certification-eligibility.ts
import { CertificationFacts } from "./certification-facts";

export type EligibilityReason =
  | "ENROLLMENT_NOT_COMPLETED"
  | "REQUIRED_LESSONS_MISSING"
  | "FINAL_ASSESSMENT_MISSING"
  | "FINAL_ASSESSMENT_NOT_PASSED";

export type EligibilityDecision = Readonly<{
  eligible: boolean;
  reasons: readonly EligibilityReason[];
  missingLessonIds: readonly string[];
}>;

export function evaluateCertificationEligibility(
  facts: CertificationFacts
): EligibilityDecision {
  const completed = new Set(facts.completedLessonIds);

  const missing = facts.requiredLessonIds.filter(
    lessonId => !completed.has(lessonId)
  );

  const reasons: EligibilityReason[] = [];

  if (facts.enrollmentStatus !== "COMPLETED") {
    reasons.push("ENROLLMENT_NOT_COMPLETED");
  }

  if (missing.length > 0) {
    reasons.push("REQUIRED_LESSONS_MISSING");
  }

  if (facts.finalScore === null) {
    reasons.push("FINAL_ASSESSMENT_MISSING");
  } else if (facts.finalScore < facts.passingScore) {
    reasons.push("FINAL_ASSESSMENT_NOT_PASSED");
  }

  return Object.freeze({
    eligible: reasons.length === 0,
    reasons: Object.freeze(reasons),
    missingLessonIds: Object.freeze(missing)
  });
}
~~~

### 7.1. Vì sao đây là domain service?

Hàm thể hiện **chính sách cấp chứng nhận**, phối hợp nhiều loại dữ kiện miền. Quy tắc không thuộc riêng tự nhiên về một `Enrollment` hay một `Lesson` vì còn cần yêu cầu của khóa học và điểm đánh giá.

Tên `evaluateCertificationEligibility` nói rõ hành vi của sản phẩm. Một hàm tên `getData()` hoặc `process()` không truyền tải được điều đó.

### 7.2. Vì sao đây là hàm thuần?

- Mọi thông tin để ra quyết định đều nằm trong `facts`.
- Không đọc `Date.now()`, biến toàn cục, database hay file cấu hình.
- Không gửi email, lưu chứng nhận, ghi metric hoặc gọi API.
- Không sửa các array thuộc `facts`; `Set` và `reasons` chỉ là cấu trúc tạm cục bộ.
- Kết quả chứa các mảng mới được đóng băng; không để lộ tham chiếu mutable trở lại domain.

Hai lần gọi với **cùng giá trị snapshot** trả cùng **nội dung quyết định**, dù không nhất thiết trả cùng một địa chỉ object JavaScript. Khi so kết quả trong test nên dùng `deepEqual` hoặc value equality, không dùng `===` trên toàn object.

### 7.3. Vì sao tính tất cả lý do thay vì dừng ở lỗi đầu tiên?

Trong ví dụ này, người học có thể biết đồng thời họ đang thiếu bài nào và chưa đạt ngưỡng điểm. Đây là **lựa chọn nghiệp vụ/UI** hữu ích cho việc giải thích.

Một chính sách khác có thể yêu cầu ưu tiên từ chối ngay khi lượt đăng ký bị hủy và không tiết lộ thông tin tiếp theo. Khi đó thuật toán và kiểu kết quả nên thay đổi có chủ ý, không phải vì lập trình viên thích `return` sớm hay thích cộng dồn lỗi.

Thứ tự mã lý do ở ví dụ được cố định bởi thứ tự các phép kiểm tra. Danh sách thiếu bài được chuẩn hóa sẵn trong `CertificationFacts` nên có thứ tự ổn định, giúp test và log dễ so sánh.

## 8. Đầu vào và đầu ra minh họa

### 8.1. Chưa hoàn thành đủ bài

~~~typescript
import { CertificationFacts } from "./certification-facts";
import { evaluateCertificationEligibility } from "./evaluate-certification-eligibility";

const facts = CertificationFacts.create({
  enrollmentStatus: "COMPLETED",
  requiredLessonIds: ["lesson-1", "lesson-2", "lesson-3"],
  completedLessonIds: ["lesson-3", "lesson-1"],
  finalScore: 82,
  passingScore: 70
});

const decision = evaluateCertificationEligibility(facts);

console.log(decision);
// {
//   eligible: false,
//   reasons: ["REQUIRED_LESSONS_MISSING"],
//   missingLessonIds: ["lesson-2"]
// }
~~~

Lượt đăng ký ở `COMPLETED` và điểm đủ, nhưng bài bắt buộc `lesson-2` chưa có trong tập hoàn tất. Hàm trả một **quyết định chưa đạt**, không ném lỗi. Dữ kiện đã hợp lệ; chỉ có chính sách chưa được đáp ứng.

### 8.2. Đã hoàn thành đầy đủ

~~~typescript
const completeFacts = CertificationFacts.create({
  enrollmentStatus: "COMPLETED",
  requiredLessonIds: ["lesson-2", "lesson-1", "lesson-1"],
  completedLessonIds: ["lesson-1", "lesson-2", "lesson-extra"],
  finalScore: 70,
  passingScore: 70
});

const result = evaluateCertificationEligibility(completeFacts);
// result.eligible === true
// result.reasons là []
// result.missingLessonIds là []
~~~

Điểm **bằng** ngưỡng được xem là đạt. Bài học `lesson-extra` không bắt buộc nên không làm kết quả sai. Mã `lesson-1` xuất hiện hai lần ở input nhưng chỉ được xem là một bài yêu cầu theo R-06.

### 8.3. Phân biệt thiếu điểm và điểm không đạt

~~~typescript
const noScore = CertificationFacts.create({
  enrollmentStatus: "COMPLETED",
  requiredLessonIds: ["lesson-1"],
  completedLessonIds: ["lesson-1"],
  finalScore: null,
  passingScore: 60
});

const lowScore = CertificationFacts.create({
  enrollmentStatus: "COMPLETED",
  requiredLessonIds: ["lesson-1"],
  completedLessonIds: ["lesson-1"],
  finalScore: 59,
  passingScore: 60
});

evaluateCertificationEligibility(noScore).reasons;
// ["FINAL_ASSESSMENT_MISSING"]

evaluateCertificationEligibility(lowScore).reasons;
// ["FINAL_ASSESSMENT_NOT_PASSED"]
~~~

Không nên tự thay `null` bằng `0` nếu miền phân biệt “chưa thi” với “thi nhưng được 0 điểm”.

## 9. Phân tách thu thập dữ kiện khỏi quyết định nghiệp vụ

Dữ liệu thực tế thường nằm ở nhiều bảng hoặc dịch vụ. Điều đó **không bắt hàm đánh giá điều kiện phải tự đọc repository**.

Hãy tách:

1. **Use case:** nhận yêu cầu, xác định đối tượng, gọi port tải dữ kiện nhất quán.
2. **Adapter:** đọc hệ thống thật và chuyển bản ghi về `CertificationFacts` hợp lệ.
3. **Domain policy:** tính `EligibilityDecision` từ snapshot.
4. **Use case:** dựa trên quyết định, gọi port ghi chứng nhận hoặc trả các lý do chưa đạt.
5. **Presenter:** ánh xạ kết quả sang HTTP/CLI/message.

### 9.1. Port và use case

~~~typescript
// application/issue-certificate.ts
import { CertificationFacts } from "../domain/certification-facts";
import {
  EligibilityDecision,
  evaluateCertificationEligibility
} from "../domain/evaluate-certification-eligibility";

export type CertificationSnapshot = Readonly<{
  facts: CertificationFacts;
  revision: string;
}>;

export interface CertificationFactsReader {
  load(enrollmentId: string): Promise<CertificationSnapshot | null>;
}

export type WriteCertificateResult =
  | { kind: "created"; certificateId: string }
  | { kind: "already-exists"; certificateId: string }
  | { kind: "stale" };

export interface CertificateWriter {
  issueOnce(input: {
    enrollmentId: string;
    expectedRevision: string;
  }): Promise<WriteCertificateResult>;
}

export type IssueCertificateResult =
  | { status: "not-found" }
  | { status: "ineligible"; decision: EligibilityDecision }
  | { status: "issued"; certificateId: string }
  | { status: "already-issued"; certificateId: string }
  | { status: "conflict" };

export class IssueCertificate {
  constructor(
    private readonly factsReader: CertificationFactsReader,
    private readonly certificateWriter: CertificateWriter
  ) {}

  async execute(enrollmentId: string): Promise<IssueCertificateResult> {
    if (!enrollmentId.trim()) {
      throw new Error("INVALID_ENROLLMENT_ID");
    }

    const snapshot = await this.factsReader.load(enrollmentId);

    if (!snapshot) {
      return { status: "not-found" };
    }

    const decision = evaluateCertificationEligibility(snapshot.facts);

    if (!decision.eligible) {
      return { status: "ineligible", decision };
    }

    const written = await this.certificateWriter.issueOnce({
      enrollmentId,
      expectedRevision: snapshot.revision
    });

    if (written.kind === "stale") {
      return { status: "conflict" };
    }

    return written.kind === "created"
      ? { status: "issued", certificateId: written.certificateId }
      : { status: "already-issued", certificateId: written.certificateId };
  }
}
~~~

Ở đoạn mã này, **hàm tính toán thuần** vẫn ở domain, còn use case xử lý tiến trình có I/O. `CertificationFactsReader` và `CertificateWriter` là các **port ở phía trong**. Adapter có thể dùng PostgreSQL hoặc dịch vụ khác để hiện thực; use case không import implementation.

**Đây là phác thảo hợp đồng, không phải một bảo đảm transaction tự động.** Trường `revision` chỉ có ý nghĩa nếu nó bảo vệ *đầy đủ các dữ kiện quyết định*. Khi dữ kiện đến từ nhiều database/service, một version duy nhất của bảng Enrollment có thể **không** phản ánh thay đổi điểm hoặc yêu cầu bài học. Adapter/use case phải xác định cơ chế snapshot nhất quán, kiểm tra lại điều kiện trong transaction, hoặc một quy trình phân tán phù hợp.

### 9.2. Adapter đảm nhận chi tiết kỹ thuật

Một implementation có thể làm như sau:

~~~text
PostgresCertificationFactsReader.load(enrollmentId):
  - Đọc trạng thái đăng ký, các bài học bắt buộc, tiến độ, điểm
  - Bảo đảm snapshot có semantics nhất quán đã được thỏa thuận
  - Chuyển record -> CertificationFacts.create(raw)
  - Trả facts + revision bao phủ các dữ kiện chính sách

PostgresCertificateWriter.issueOnce(input):
  - Trong thao tác/transaction phù hợp, xác minh expectedRevision
  - Bảo đảm không tạo trùng certificate theo khóa nghiệp vụ
  - Tạo chứng nhận hoặc trả certificate đã có
  - Nếu facts đã thay đổi, trả "stale" thay vì ghi theo quyết định cũ
~~~

Đoạn trên là **mã giả về trách nhiệm**, không thay thế cài đặt SQL. Nếu nghiệp vụ cho phép cấp chứng nhận trên cơ sở một snapshot hoàn tất tại thời điểm xét, cần ghi rõ semantics và bằng chứng của snapshot ấy.

### 9.3. Composition root giữ việc lắp ghép ở ngoài

~~~typescript
// bootstrap/composition-root.ts (phác họa)
const database = createDatabase(settings);
const reader = new PostgresCertificationFactsReader(database);
const writer = new PostgresCertificateWriter(database);

const issueCertificate = new IssueCertificate(reader, writer);
const controller = new IssueCertificateHttpController(issueCertificate);
~~~

Những adapter được nhắc tới ở đây là các implementation cần xây dựng riêng. **Composition root** có thể import các lớp ngoài và use case; domain policy thì không.

## 10. Khi có thời gian, cấu hình hoặc nguồn dữ liệu thay đổi

Một lời gọi tới đồng hồ, biến môi trường hoặc network dễ làm một quy tắc có vẻ thuần trở thành phụ thuộc ẩn.

### 10.1. Thời gian: truyền thời điểm vào hàm

Không nên:

~~~typescript
function canEnroll(windowEndMs: number): boolean {
  return Date.now() < windowEndMs;
}
~~~

Cùng `windowEndMs` nhưng kết quả khác nhau tùy thời điểm gọi. Cách phù hợp hơn:

~~~typescript
export function canEnrollAt(
  nowMs: number,
  windowEndMs: number
): boolean {
  return nowMs < windowEndMs;
}
~~~

Use case nhận `nowMs` từ `Clock` port hoặc nguồn thời gian đã xác định. Test có thể kiểm tra chính xác tại `windowEndMs - 1` và `windowEndMs`. Quy tắc “đúng hạn chót có được đăng ký không” phải được thống nhất với nghiệp vụ trước khi chọn dấu so sánh.

**Không biến thời điểm hiện tại thành invariant của EnrollmentWindow:** một khoảng đã đóng vẫn là khoảng hợp lệ. Chỉ **quyết định được đăng ký tại thời điểm nào** mới phụ thuộc `nowMs`.

### 10.2. Cấu hình: biến thành dữ kiện chính sách

Không nên để domain tự đọc:

~~~typescript
const passingScore = Number(process.env.CERT_PASSING_SCORE);
~~~

Nếu ngưỡng đạt là chính sách của khóa học, nó phải được lấy từ nguồn đáng tin cậy và truyền vào `CertificationFacts`. Nếu chính sách thay đổi theo phiên bản, cần lưu **policy version** hoặc thời điểm hiệu lực, không coi một biến môi trường hiện tại là lịch sử đúng cho mọi chứng nhận đã cấp.

### 10.3. Ngẫu nhiên: tách sinh dữ liệu khỏi đánh giá

Một hàm quyết định có thể phải xét “có được chọn làm học viên nhận học bổng không?”. Nếu chính sách cần bốc thăm, hãy phân biệt:

- Quy tắc miền dùng một **giá trị bốc thăm được cung cấp** để xác định kết quả (có thể thuần).
- Việc sinh số ngẫu nhiên có tính công bằng hoặc bảo mật là trách nhiệm nguồn dữ liệu ở boundary.

Không nên giấu `Math.random()` bên trong hàm mà test mong đợi cùng đầu vào ra cùng kết quả.

### 10.4. I/O: lấy dữ liệu trước, tính sau

Không nên:

~~~typescript
async function evaluateCertification(enrollmentId: string) {
  const enrollment = await orm.enrollments.findOne(enrollmentId);
  const lessons = await orm.lessons.findRequired(enrollment.courseId);
  // ... truy vấn thêm, tính điều kiện và lưu chứng nhận ...
}
~~~

Đoạn này trộn **truy vấn**, **quy tắc** và **ghi kết quả**. Nó không còn là một hàm tính toán thuần, dù được đặt trong thư mục `domain/`. Hãy để application/orchestration đọc dữ liệu qua port và gọi `evaluateCertificationEligibility(facts)`.

## 11. Những side effect ẩn dễ bỏ sót

| Thói quen trong “domain service” | Vấn đề | Cách điều chỉnh |
| --- | --- | --- |
| Đọc `Date.now()` hoặc timezone mặc định | Đầu vào thực sự chưa được khai báo | Truyền thời điểm/zone rõ ràng |
| Đọc `process.env`, singleton cấu hình mutable | Kết quả thay đổi theo trạng thái global | Truyền snapshot chính sách hoặc value object |
| Truy vấn repository/ORM bên trong hàm | Ghép tính toán với I/O, khó test và đổi database | Use case lấy facts qua port |
| Gửi email, publish message hoặc ghi DB | Kết quả phụ thuộc side effect và khả năng lỗi ngoài | Để application/adapter thực hiện sau quyết định |
| Gọi `array.sort()` trên mảng đầu vào | `sort()` sửa mảng của caller | `[...array].sort()` hoặc normalize trong factory |
| Gọi `push()` lên array được truyền vào | Input bị thay đổi, caller quan sát được | Tạo array mới bằng `map/filter` hoặc copy |
| Ghi một cache/map toàn cục | Kết quả hoặc hành vi phụ thuộc trạng thái qua các lần gọi | Cache ở adapter/use case với hợp đồng riêng |
| Ghi log/debug trong hàm domain | Side effect ngoài tính toán, cần mock logger | Log tại use case/adapter; hoặc trả dữ liệu giải thích |
| Throw một lỗi framework cụ thể | Domain phụ thuộc HTTP/framework | Domain error hoặc Result thuần |
| Nhận `Prisma.Course` làm tham số | Input phụ thuộc schema và ORM | DTO/value object miền đã chuẩn hóa |
| Định nghĩa ngưỡng bằng số “magic” bên trong code | Chính sách khó truy vết và đổi có chủ đích | Named policy/value object, dữ kiện có nguồn |
| Thay đổi logic theo quyền global hiện tại | Quy tắc phụ thuộc trạng thái ẩn | Truyền role/permission facts đã xác minh |

**Lưu ý về logging:** phục vụ quan sát hệ thống là nhu cầu thật, nhưng không phải lý do để domain policy phụ thuộc logger. Use case có thể log `EligibilityDecision` và correlation ID sau khi nhận kết quả mà không làm mờ trách nhiệm.

## 12. Kiểm thử domain service thuần

Một hàm thuần dễ kiểm thử bằng **cặp input–output**. Không cần fake database, thời gian giả hoặc khởi động HTTP server cho phần quy tắc; những thứ này chỉ cần khi kiểm thử use case và adapter.

### 12.1. Kiểm thử happy path và các lý do từ chối

~~~typescript
// tests/evaluate-certification-eligibility.test.ts
import { strict as assert } from "node:assert";
import { CertificationFacts } from "../domain/certification-facts";
import {
  evaluateCertificationEligibility
} from "../domain/evaluate-certification-eligibility";

function facts(overrides: Record<string, unknown> = {}) {
  return CertificationFacts.create({
    enrollmentStatus: "COMPLETED",
    requiredLessonIds: ["lesson-1", "lesson-2"],
    completedLessonIds: ["lesson-1", "lesson-2"],
    finalScore: 75,
    passingScore: 70,
    ...overrides
  });
}

const passed = evaluateCertificationEligibility(facts());

assert.deepEqual(passed, {
  eligible: true,
  reasons: [],
  missingLessonIds: []
});

const missing = evaluateCertificationEligibility(
  facts({ completedLessonIds: ["lesson-1"] })
);

assert.deepEqual(missing, {
  eligible: false,
  reasons: ["REQUIRED_LESSONS_MISSING"],
  missingLessonIds: ["lesson-2"]
});

const failedScore = evaluateCertificationEligibility(
  facts({ finalScore: 69 })
);

assert.deepEqual(failedScore.reasons, [
  "FINAL_ASSESSMENT_NOT_PASSED"
]);

const noScore = evaluateCertificationEligibility(
  facts({ finalScore: null })
);

assert.deepEqual(noScore.reasons, [
  "FINAL_ASSESSMENT_MISSING"
]);
~~~

### 12.2. Kiểm thử điểm biên và nhiều lý do đồng thời

~~~typescript
const atThreshold = evaluateCertificationEligibility(
  facts({ finalScore: 70, passingScore: 70 })
);
assert.equal(atThreshold.eligible, true);

const onePointBelow = evaluateCertificationEligibility(
  facts({ finalScore: 69, passingScore: 70 })
);
assert.equal(onePointBelow.eligible, false);

const multipleFailures = evaluateCertificationEligibility(
  facts({
    enrollmentStatus: "ACTIVE",
    completedLessonIds: ["lesson-1"],
    finalScore: null
  })
);

assert.deepEqual(multipleFailures.reasons, [
  "ENROLLMENT_NOT_COMPLETED",
  "REQUIRED_LESSONS_MISSING",
  "FINAL_ASSESSMENT_MISSING"
]);
assert.deepEqual(multipleFailures.missingLessonIds, ["lesson-2"]);
~~~

Ở đây, điểm bằng ngưỡng là hợp lệ theo R-04; nếu policy đổi sang “phải cao hơn ngưỡng”, test sẽ chỉ ra sự thay đổi.

### 12.3. Kiểm thử tính xác định và không làm đổi input

~~~typescript
const required = ["lesson-2", "lesson-1", "lesson-1"];
const completed = ["lesson-1"];

const snapshot = CertificationFacts.create({
  enrollmentStatus: "COMPLETED",
  requiredLessonIds: required,
  completedLessonIds: completed,
  finalScore: 80,
  passingScore: 70
});

const first = evaluateCertificationEligibility(snapshot);
const second = evaluateCertificationEligibility(snapshot);

assert.deepEqual(first, second); // Cùng dữ kiện -> cùng giá trị.

required.push("lesson-3");
completed.push("lesson-2");

const afterInputMutation = evaluateCertificationEligibility(snapshot);
assert.deepEqual(first, afterInputMutation);
// Factory đã sao chép và chuẩn hóa mảng đầu vào.
~~~

Nếu input chứa object mutable lồng sâu, cần sao chép/đóng băng phù hợp. Chỉ `readonly` trong TypeScript không chứng minh được dữ liệu bất biến ở runtime; đó là lý do snapshot ở ví dụ có factory kiểm tra và copy.

### 12.4. Kiểm thử dữ kiện sai bị chặn ở factory

~~~typescript
import { InvalidCertificationFacts } from "../domain/certification-facts";

for (const badInput of [
  { finalScore: Number.NaN },
  { finalScore: 100.5 },
  { finalScore: 101 },
  { passingScore: -1 },
  { requiredLessonIds: [] },
  { requiredLessonIds: ["wrong-id"] }
]) {
  assert.throws(
    () => facts(badInput),
    (error: unknown) => error instanceof InvalidCertificationFacts
  );
}
~~~

Test này phân biệt **lỗi dữ kiện không hợp lệ** với **kết quả đủ/không đủ điều kiện**. Không nên biến dữ liệu hỏng thành một lý do “không đủ điều kiện” chung chung, vì hành động sửa dữ liệu và hành động hoàn thành bài học có bản chất khác nhau.

## 13. Dùng property-based và metamorphic tests cho quy tắc thuần

Khi domain service có tập đầu vào rộng, có thể bổ sung những thuộc tính đúng với **mọi** dữ kiện hợp lệ, thay vì chỉ chọn vài ví dụ.

Với chính sách chứng nhận đã xác nhận, ta có thể kiểm tra:

1. **Tính xác định:** cùng snapshot, kết quả theo giá trị không đổi.
2. **Không phụ thuộc thứ tự bài:** hoán đổi thứ tự `requiredLessonIds` hoặc `completedLessonIds` không đổi kết quả.
3. **Không phụ thuộc phần tử trùng:** thêm một ID trùng không làm mất/tăng điều kiện.
4. **Bổ sung một bài đã hoàn thành đúng ID:** khi mọi dữ kiện khác giữ nguyên, số bài bắt buộc còn thiếu không tăng.
5. **Ngưỡng điểm:** với `finalScore` không null, nếu tăng `passingScore` thì người học có thể từ đạt sang không đạt, nhưng không thể từ không đạt sang đạt chỉ vì ngưỡng cao hơn.
6. **Không mutation:** sau khi gọi hàm, dữ kiện đầu vào giữ nguyên.

Ví dụ minh họa kiểm thử tính không phụ thuộc thứ tự:

~~~typescript
const a = CertificationFacts.create({
  enrollmentStatus: "COMPLETED",
  requiredLessonIds: ["lesson-1", "lesson-2"],
  completedLessonIds: ["lesson-2", "lesson-1"],
  finalScore: 78,
  passingScore: 70
});

const b = CertificationFacts.create({
  enrollmentStatus: "COMPLETED",
  requiredLessonIds: ["lesson-2", "lesson-1", "lesson-2"],
  completedLessonIds: ["lesson-1", "lesson-2"],
  finalScore: 78,
  passingScore: 70
});

assert.deepEqual(
  evaluateCertificationEligibility(a),
  evaluateCertificationEligibility(b)
);
~~~

**Property-based testing** là cách sinh nhiều dữ kiện hợp lệ ngẫu nhiên để kiểm chứng các thuộc tính này. Việc **sinh input trong test** có thể ngẫu nhiên, nhưng hàm domain được thử vẫn thuần. Khi test lỗi, lưu seed hoặc input gây lỗi để tái tạo.

### Khi một “thuộc tính hiển nhiên” có thể sai

“Càng nhiều bài hoàn thành thì càng đủ điều kiện” đúng với R-02 hiện tại. Nhưng nếu sản phẩm giới hạn chỉ các bài trong một kỳ học hoặc quy định bài hoàn thành quá hạn không được tính, thuộc tính cần thêm điều kiện. Không nên áp dụng quan hệ đơn điệu khi chính sách thực tế không bảo đảm.

## 14. Tính thuần không thay thế consistency khi thực thi

Đây là giới hạn quan trọng nhất. Một hàm domain thuần có thể cho kết quả đúng trên **snapshot A**, nhưng khi use case chuẩn bị ghi chứng nhận, dữ liệu thật đã chuyển sang **snapshot B**.

Ví dụ:

~~~text
T1: Use case tải enrollment COMPLETED, đủ bài, điểm 82.
T2: Hàm domain trả eligible = true.
T3: Một giao dịch khác thu hồi điểm hoặc điều chỉnh yêu cầu bài học.
T4: Use case ghi chứng nhận dựa trên kết quả của snapshot cũ.
~~~

Hàm domain **không có lỗi tính toán**. Vấn đề là ranh giới **thời điểm hiệu lực của quyết định** và **tính nguyên tử khi áp dụng**.

Các chiến lược có thể gồm:

- **Optimistic concurrency:** snapshot có version/revision đại diện cho tất cả dữ kiện quan trọng; ghi chỉ thành công khi version còn khớp.
- **Transaction/locking:** đọc, đánh giá và ghi trong một transaction có mức cô lập phù hợp, khi các dữ kiện nằm trong cùng database và ranh giới cho phép.
- **Immutable evidence snapshot:** lưu bằng chứng và phiên bản chính sách đã được chấp nhận; quyết định cấp chứng nhận dựa trên snapshot có hiệu lực tại mốc xác định.
- **Saga/quy trình phân tán:** khi dữ liệu thuộc các dịch vụ độc lập và không có transaction chung, định nghĩa trạng thái, bù trừ và cách phục hồi thay vì giả định nhất quán tức thời.

**Một token version của bảng Enrollment không đủ** nếu điểm thi và bài học bắt buộc ở các hệ thống khác vẫn có thể thay đổi. Port phải diễn đạt được bảo đảm mà use case thực sự cần.

Tính thuần hỗ trợ **đúng đắn của phép quyết định**. Transaction và những hợp đồng boundary hỗ trợ **đúng đắn của việc áp dụng quyết định trong hệ thống có cạnh tranh**. Hai vấn đề phải được giải quyết cùng nhau, nhưng ở các trách nhiệm khác nhau.

## 15. Lỗi dữ kiện, không đủ điều kiện và lỗi hạ tầng phải tách riêng

| Nhóm kết quả | Ví dụ | Cách xử lý điển hình |
| --- | --- | --- |
| **Dữ kiện không hợp lệ** | `finalScore = NaN`, lesson ID sai định dạng | Factory từ chối; điều tra input/mapping/migration |
| **Hợp lệ nhưng chưa đủ điều kiện** | Thiếu một bài bắt buộc, điểm thấp hơn ngưỡng | Domain trả `EligibilityDecision` có reasons |
| **Không tìm thấy đối tượng** | Không có lượt đăng ký | Use case trả `not-found` |
| **Xung đột dữ liệu** | Snapshot bị thay đổi trước khi ghi | Writer trả `stale`, use case xử lý conflict/retry có đánh giá lại |
| **Lỗi hạ tầng** | Database timeout, network unavailable | Adapter/use case xử lý retry/observability phù hợp |

Không nên ném `HttpException(409)` trong domain service. Một HTTP adapter có thể dùng 409 cho trạng thái xung đột; CLI hoặc background job có thể trình bày cùng quyết định bằng cách khác. Domain chỉ cần mô tả **ý nghĩa**.

### Đừng biến mọi lỗi thành false

Ví dụ sai:

~~~typescript
async function canIssueCertificate(id: string): Promise<boolean> {
  try {
    const facts = await repository.load(id);
    return evaluate(facts);
  } catch {
    return false;
  }
}
~~~

Đoạn trên coi lỗi database, dữ liệu hỏng và “chưa đủ điều kiện” như nhau. Kết quả là ứng dụng có thể nói người học chưa đủ điều kiện trong khi thật ra hệ thống không đọc được dữ liệu.

Một thiết kế rõ ràng dùng **domain decision** cho kết quả chính sách và để **application/adapter** báo lỗi dữ liệu/hạ tầng theo hợp đồng riêng.

## 16. Hàm thuần và hiệu năng, cache, tái sử dụng

Hàm thuần thường thuận lợi cho việc tối ưu vì kết quả phụ thuộc vào input. Tuy nhiên, không nên dùng cache một cách vô điều kiện:

- Nếu hàm đơn giản, chi phí tạo và duy trì cache có thể cao hơn chi phí tính lại.
- Nếu input là object, cache theo **identity** có thể sai ý nghĩa khi hai instance cùng giá trị.
- Nếu input chứa array chưa ổn định hoặc có dữ liệu mutable, key dễ bị không nhất quán.
- Nếu policy thay đổi theo phiên bản, cache phải phân biệt **policy version** và dữ kiện tương ứng.
- Nếu quyết định nhạy cảm hoặc chứa dữ liệu cá nhân, cần xác định phạm vi lưu, quyền truy cập và vòng đời cache.

Có thể giữ hàm domain **thuần và không cache**, rồi dùng cache ở tầng phù hợp với yêu cầu hiệu năng nếu cần. Khi ấy chiến lược invalidation là trách nhiệm của thành phần cache, không phải một side effect ẩn trong phép tính nghiệp vụ.

### Chi phí của việc tạo snapshot

Chuẩn hóa array bằng `Set` và `sort()` có chi phí, nhưng đổi lại cho kết quả nhất quán và một hợp đồng rõ ràng. Chỉ tối ưu khi có dữ liệu đo đạc và biết quy mô thực. Nếu danh sách bài học rất lớn, có thể chọn kiểu dữ liệu và thuật toán phù hợp, nhưng vẫn giữ **không mutation ở ranh giới domain**.

### Tái sử dụng mà không làm sai ngữ nghĩa

Một policy thuần có thể dùng cho:

- Use case cấp chứng nhận thật.
- Trang “kiểm tra điều kiện nhận chứng nhận”.
- Job đối soát dữ liệu.
- Công cụ mô phỏng thay đổi ngưỡng điểm.
- Bộ kiểm thử regression khi cập nhật quy tắc.

Tuy nhiên, trang “xem trước” có thể chấp nhận dữ liệu chưa mới nhất; thao tác **thực sự cấp chứng nhận** cần cơ chế consistency mạnh hơn. Dùng chung phép tính không có nghĩa dùng chung mọi mức bảo đảm I/O.

## 17. Refactor từ domain service trộn nhiều trách nhiệm

Một hệ thống hiện có thể chứa class như sau:

~~~typescript
// Ví dụ thiết kế khó thay đổi
class CertificationService {
  constructor(
    private readonly db: DatabaseClient,
    private readonly email: EmailClient
  ) {}

  async issue(enrollmentId: string) {
    const enrollment = await this.db.loadEnrollment(enrollmentId);
    const lessons = await this.db.loadLessons(enrollment.courseId);
    const score = await this.db.loadFinalScore(enrollmentId);

    const eligible = enrollment.status === "COMPLETED" &&
      lessons.every(x => x.completed) &&
      score >= Number(process.env.PASSING_SCORE);

    if (!eligible) return { ok: false };

    await this.db.insertCertificate(enrollmentId);
    await this.email.sendCertificateEmail(enrollmentId);

    return { ok: true };
  }
}
~~~

Các vấn đề:

1. Quy tắc bị gắn với database, email và cấu hình môi trường.
2. Hàm chỉ trả `ok: false` nên không giải thích được lý do.
3. Điều kiện thiếu điểm có thể bị đối xử như điểm thấp tùy kiểu dữ liệu.
4. Ghi DB và gửi email rời rạc có thể gây trạng thái không nhất quán.
5. Unit test phải mock nhiều hệ thống chỉ để thử thay đổi ngưỡng.
6. Chính sách khó dùng lại từ CLI hoặc job phân tích.

### Quy trình refactor có kiểm soát

**Bước 1 — Viết lại quy tắc bằng ngôn ngữ nghiệp vụ.** Xác minh yêu cầu trạng thái đăng ký, bài bắt buộc, điểm và ngưỡng; ghi rõ ranh giới đạt `score >= passingScore`.

**Bước 2 — Thiết kế input thuần.** Tạo `CertificationFacts` và kiểm tra runtime; không truyền ORM record trực tiếp vào domain.

**Bước 3 — Tách phép quyết định.** Viết `evaluateCertificationEligibility(facts)`, trả `EligibilityDecision`. Bảo đảm input không bị sửa.

**Bước 4 — Viết unit test trước khi thay đổi điều phối.** Chốt happy path, thiếu bài, chưa thi, không đạt, đúng ngưỡng và nhiều lý do.

**Bước 5 — Tạo use case và port.** `IssueCertificate` chịu trách nhiệm tải dữ kiện, gọi policy và yêu cầu cấp chứng nhận. Adapter xử lý truy vấn và ghi dữ liệu.

**Bước 6 — Bảo vệ việc ghi.** Thiết kế unique constraint/idempotency, version hoặc transaction để không cấp trùng và không cấp dựa trên snapshot đã hết hiệu lực.

**Bước 7 — Tách thông báo sau commit.** Nếu email không cần chặn thao tác, có thể xử lý hậu giao dịch qua một cơ chế tin cậy (ví dụ outbox khi yêu cầu). Không gửi email trước khi biết cấp chứng nhận đã commit.

**Bước 8 — Kiểm tra Dependency Rule và triển khai từng phần.** Domain không import ORM, HTTP hoặc email client; application dùng các port; adapter ở vòng ngoài. So sánh kết quả phiên bản cũ–mới trên các tình huống nghiệp vụ đã được duyệt.

~~~mermaid
flowchart TD
    A["Legacy service:<br/>load + rule + save + email"] --> B["Tách dữ kiện<br/>CertificationFacts"]
    B --> C["Domain policy thuần<br/>evaluateEligibility"]
    C --> D["Use case điều phối<br/>IssueCertificate"]
    D --> E["Ports + adapters<br/>đọc, ghi, thông báo"]
    E --> F["Unit + integration + architecture tests"]
~~~

Điều quan trọng khi refactor là **bảo toàn chính sách được xác nhận**, không chỉ đổi tên class. Nếu code cũ chứa hành vi ngầm như chấp nhận không có bài bắt buộc, thay đổi đó phải được xem xét với nghiệp vụ trước khi đổi thuật toán.

## 18. Checklist thiết kế hàm domain service thuần

Trước khi chấp nhận một domain service mới, hãy kiểm tra:

| Câu hỏi | Dấu hiệu tốt |
| --- | --- |
| Quy tắc có ý nghĩa miền thực sự không? | Tên như `evaluateCertificationEligibility` thay vì `processData` |
| Nó có thuộc tự nhiên về một entity/value object không? | Nếu có, cân nhắc đặt ở đó trước khi tạo service |
| Mọi dữ kiện cần thiết đã nằm trong tham số chưa? | Không đọc đồng hồ, config global hay request context ngầm |
| Input có hợp lệ và được xác minh không? | Snapshot/value object tạo từ runtime validation |
| Hàm có sửa dữ liệu của caller không? | Không `push/sort` trên array đầu vào; không mutate entity |
| Hàm có I/O hoặc side effect không? | Không SQL, HTTP, email, broker, file, logging ngoài |
| Kết quả có mô tả ý nghĩa nghiệp vụ không? | Boolean khi đủ; decision/reasons khi cần giải thích |
| Có phân biệt dữ liệu sai với chưa đủ điều kiện không? | Lỗi tạo facts khác decision hợp lệ |
| Có thể test chỉ bằng input–output không? | Unit test không cần adapter/framework |
| Có rõ hành vi điểm biên không? | Bằng ngưỡng, thiếu điểm, bài trùng, bài thừa |
| Quy tắc có ổn định trước thay đổi DB/framework không? | Domain không import implementation ngoài |
| Việc áp dụng quyết định có an toàn khi dữ liệu thay đổi không? | Use case/adapter bảo đảm version, transaction hoặc cơ chế tương ứng |

**Chỉ tạo interface khi cần bảo vệ một boundary.** Một hàm thuần không tự nhiên cần `IEligibilityCalculator` và một DI container. Nếu nhiều phiên bản thuật toán hợp lệ có thể thay thế lúc chạy, có thể xem xét abstraction theo nhu cầu thực.

## 19. Bài tập vận dụng

### Bài tập 1 — Phân loại trách nhiệm

Trong quy trình đăng ký khóa học, phân loại bốn việc: (a) đọc khóa học từ database, (b) kiểm tra thời điểm hiện tại có nằm trong khoảng đăng ký, (c) lưu đăng ký, (d) trả HTTP 409 khi không được đăng ký.

**Gợi ý:** (a) và (c) thực hiện qua adapter/port; (b) là hàm miền thuần nếu nhận khoảng và `nowMs` từ đối số; (d) ở presenter/controller.

### Bài tập 2 — Bỏ dependency ẩn

Một hàm `isFinalExamPassed(score)` dùng `process.env.PASSING_SCORE`. Hãy viết lại chữ ký để hàm thuần và nêu nơi lấy ngưỡng.

**Gợi ý:** `isFinalExamPassed(score, passingScore)`; use case nhận ngưỡng từ khóa học hoặc policy snapshot đáng tin cậy.

### Bài tập 3 — Phân biệt thiếu dữ liệu và không đạt

Đầu vào có `finalScore: null`, `passingScore: 60`. Kết quả policy có nên giống trường hợp `finalScore: 0` không?

**Gợi ý:** Không trong ví dụ này. Chưa có điểm và điểm không đạt là hai trạng thái nghiệp vụ khác nhau, dẫn đến mã lý do khác nhau.

### Bài tập 4 — Tính không phụ thuộc thứ tự

Vì sao `requiredLessonIds = ["lesson-2", "lesson-1"]` và `["lesson-1", "lesson-2", "lesson-1"]` trả cùng kết quả trong mô hình minh họa?

**Gợi ý:** R-06 coi danh sách là tập hợp. Factory loại trùng và sắp xếp, policy chỉ kiểm tra quan hệ bao hàm giữa các tập.

### Bài tập 5 — Purity của sort

Một hàm có code `requiredLessonIds.sort()` rồi trả kết quả. Hàm có còn thuần không nếu mảng được caller truyền vào?

**Gợi ý:** Không nếu thao tác làm thay đổi mảng của caller. Dùng `[...requiredLessonIds].sort()` hoặc snapshot đã chuẩn hóa.

### Bài tập 6 — Đồng bộ dữ kiện

Use case tải điểm trước, sau đó tải bài học bắt buộc từ một service khác. Trong lúc đó quản trị viên thay đổi chính sách điểm. Hàm `evaluateEligibility` có phải chịu trách nhiệm phát hiện race condition không?

**Gợi ý:** Không. Hàm phải quyết định đúng trên snapshot đầu vào. Boundary đọc/ghi cần hợp đồng consistency, phiên bản chính sách, transaction hoặc quy trình chấp nhận eventual consistency phù hợp.

### Bài tập 7 — Khi nào không cần domain service?

Entity `ProgressPercent` đã có method `isComplete()` trả `this.value === 100`. Có cần tạo thêm `ProgressService.isComplete(progress)` không?

**Gợi ý:** Thường không. Quy tắc thuộc tự nhiên về value object; thêm service chỉ chuyển tiếp sẽ tạo gián tiếp không cần thiết.

### Bài tập 8 — Lỗi hạ tầng không phải lỗi chính sách

Khi database timeout, controller đang trả “Bạn chưa đủ điều kiện nhận chứng nhận”. Có gì sai?

**Gợi ý:** Không đủ dữ kiện để đưa ra kết luận. Trả lỗi dịch vụ hoặc trạng thái không xác định, log/giám sát phù hợp; không gộp lỗi hạ tầng vào `eligible = false`.

## 20. Ghi nhớ

**Khi một quy tắc nghiệp vụ chỉ phụ thuộc vào dữ liệu đã có, ưu tiên hàm tính toán thuần**: nhận snapshot hợp lệ, tính kết quả có ý nghĩa miền, không đọc trạng thái ẩn và không tạo side effect. Một hàm như vậy thường đơn giản hơn một class service phải inject nhiều dependency và dễ kiểm thử hơn nhiều.

Hãy để **entity/value object** bảo vệ quy tắc thuộc chính đối tượng, **domain service thuần** xử lý phép quyết định nhiều dữ kiện, **use case** điều phối và gọi các port, còn **adapter** giải quyết HTTP, database, framework, message và tính nhất quán khi ghi. Giữ các trách nhiệm này rõ ràng sẽ giúp chính sách nghiệp vụ được kiểm thử, thay đổi và tái sử dụng mà không bị buộc vào cơ chế kỹ thuật ở vòng ngoài.
