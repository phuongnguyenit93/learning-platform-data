# Kiểm tra tính hợp lệ tại thời điểm tạo để tránh trạng thái không hợp lệ

## 1. Vấn đề: một giá trị sai có thể lan qua nhiều tầng

Một nền tảng học tập thường có các dữ liệu như mã khóa học, phần trăm tiến độ, khoảng thời gian đăng ký hoặc mức học phí. Khi các dữ liệu này được biểu diễn bằng `string` và `number` thông thường, nhiều đoạn mã phải tự nhớ điều kiện kiểm tra:

- Mã khóa học không được rỗng và phải có định dạng thống nhất.
- Phần trăm tiến độ phải nằm trong khoảng 0–100.
- Thời điểm kết thúc nhận đăng ký phải sau thời điểm bắt đầu.
- Học phí không được âm và phải biểu diễn đúng đơn vị tiền tệ.
- Hai giá trị cùng ý nghĩa cần được so sánh bằng **giá trị**, không dựa trên địa chỉ object.

Nếu một controller quên kiểm tra `endAt > startAt` hoặc một adapter tải dữ liệu cũ có `progress = 150`, đối tượng sai có thể được truyền qua use case, entity rồi mới gây lỗi lúc lưu database. Lúc đó việc tìm nguồn gốc sai sót tốn kém hơn nhiều.

**Value Object** giúp tập trung các quy tắc kiểm tra ngay tại lúc khởi tạo: nếu tạo thành công, mọi giá trị của đối tượng phải thỏa invariant đã công bố. Các hàm xử lý nghiệp vụ có thể nhận một `EnrollmentWindow` hợp lệ thay vì mỗi lần lại kiểm tra hai số thời gian rời rạc.

Bài học thuộc chương **Value Object** của module Clean Architecture. Trong kiến trúc này, domain chứa chính sách nghiệp vụ; use case điều phối hành động; boundary và adapter kết nối HTTP, cơ sở dữ liệu hoặc framework; composition root lắp ghép thành phần. **Dependency Rule** giúp value object tồn tại độc lập với framework và chi tiết lưu trữ.

Mục tiêu học tập:

1. Giải thích value object, invariant, giá trị hợp lệ và tính bất biến của object.
2. Chuyển quy tắc nghiệp vụ thành factory hoặc constructor luôn kiểm tra dữ liệu.
3. Xử lý an toàn input từ HTTP, JSON, database và message tại runtime.
4. Thiết kế value object nhiều trường với quan hệ ràng buộc giữa các trường.
5. Dùng value object trong entity/use case, bảo vệ dữ liệu qua boundary và kiểm thử trường hợp sai.

## 2. Value Object là gì và khác Entity như thế nào?

**Value Object** mô tả một khái niệm miền được nhận diện bằng **giá trị và ngữ nghĩa của nó**. Hai value object cùng loại có các thành phần giá trị tương đương được xem là bằng nhau, dù chúng được tạo thành hai instance khác nhau.

Một entity có **danh tính** và vòng đời riêng: hai lượt đăng ký cùng nội dung có thể là hai entity khác nhau nếu ID khác nhau. Ngược lại, hai `EnrollmentWindow` đều bắt đầu lúc 08:00 và kết thúc lúc 17:00 theo cùng chuẩn thời gian là cùng một khoảng về mặt giá trị.

| Khía cạnh | Value Object | Entity |
| --- | --- | --- |
| Tiêu chí nhận diện | Giá trị và ngữ nghĩa | Danh tính qua vòng đời |
| Ví dụ | `CourseId`, `ProgressPercent`, `EnrollmentWindow`, `TuitionAmount` | `Course`, `Enrollment`, `Certificate` |
| Thay đổi | Thường tạo instance mới | Có thể thực hiện chuyển trạng thái được kiểm soát |
| Bình đẳng | So sánh nội dung | Thường so sánh danh tính |
| Trách nhiệm | Bảo vệ quy tắc của một giá trị/khái niệm | Bảo vệ bất biến và hành vi của một đối tượng có vòng đời |
| Phụ thuộc kỹ thuật | Nên độc lập với HTTP, ORM, database | Cũng nên độc lập với các chi tiết đó |

Một lớp tên `Money` không tự trở thành value object chỉ vì tên của nó. Nếu nó có public setter, cho phép số tiền âm trái chính sách hoặc dùng so sánh theo tham chiếu, thiết kế chưa thể hiện đầy đủ ngữ nghĩa giá trị.

Không phải mọi trường kiểu chuỗi đều cần class riêng. Value object có ý nghĩa khi nó mang **quy tắc**, **đơn vị**, **hành vi**, **ngôn ngữ miền** hoặc giúp ngăn trộn nhầm các khái niệm cùng kiểu primitive.

## 3. Thế nào là “kiểm tra hợp lệ ngay lúc tạo”?

Giả sử miền quy định một khoảng nhận đăng ký phải có `startAtMs < endAtMs`. Bất biến là:

\[
\operatorname{validWindow}(s,e) \iff
s,e \text{ là số nguyên thời điểm hợp lệ và } s < e
\]

Ta muốn **không có đường tạo công khai nào** trả về một `EnrollmentWindow` vi phạm điều kiện này.

~~~mermaid
flowchart TD
    I["Input từ controller, adapter, database"] --> F["Factory / parser của Value Object"]
    F --> V{"Đúng kiểu và thỏa invariant?"}
    V -->|"Có"| O["Trả Value Object hợp lệ, bất biến"]
    V -->|"Không"| E["Lỗi có ý nghĩa hoặc Result thất bại"]
    O --> U["Entity / Use case dùng trực tiếp"]
~~~

Một thiết kế “kiểm tra muộn” có thể cho tạo đối tượng sai rồi hy vọng `save()` hoặc `execute()` sẽ kiểm tra lại. Điều này khiến các đoạn mã ở giữa phải làm việc với trạng thái có thể sai.

Một thiết kế theo nguyên tắc **make invalid states unrepresentable** cố gắng loại bỏ các trạng thái không hợp lệ khỏi giao diện khởi tạo của domain. Trong ngôn ngữ có runtime động như JavaScript, điều đó đòi hỏi cả **kiểu dữ liệu có ý nghĩa** lẫn **validation runtime**: TypeScript tự nó không kiểm tra dữ liệu lấy từ JSON hoặc database.

### Ba yêu cầu của một factory tốt

1. **Nhận input theo ranh giới tin cậy.** Khi dữ liệu đến từ bên ngoài, đầu vào có thể là `unknown`; phải kiểm tra kiểu trước khi sử dụng.
2. **Xác minh toàn bộ invariant trước khi trả object.** Không trả instance chưa được kiểm tra, rồi yêu cầu caller “nhớ gọi `validate()`”.
3. **Không để caller sửa object thành sai sau khi tạo.** Dùng thuộc tính chỉ đọc, private field, sao chép và immutable representation phù hợp.

Có thể chọn **ném domain error** hoặc **trả Result**. Hai cách khác nhau về cách báo lỗi nhưng cùng phải bảo đảm: không có đường trả về value object không hợp lệ.

## 4. Xác định invariant trước khi viết class

Trong nền tảng học tập, có thể bắt đầu bằng bảng yêu cầu đã được xác nhận với người hiểu nghiệp vụ.

| Value Object | Dữ liệu | Invariant ví dụ | Trường hợp phải từ chối |
| --- | --- | --- | --- |
| `CourseId` | Chuỗi mã khóa học | Bắt đầu bằng `course-`, theo sau là 1–24 ký tự chữ thường/số | Chuỗi rỗng, mã sai định dạng |
| `ProgressPercent` | Số nguyên 0–100 | Luôn thuộc khoảng đóng [0, 100] | -1; 100.5; 120; NaN |
| `EnrollmentWindow` | Hai Unix timestamp mili giây | Cả hai là số nguyên hợp lệ; `startAtMs < endAtMs` | Kết thúc trước hoặc trùng lúc bắt đầu |
| `TuitionAmount` | Số tiền theo đơn vị nhỏ nhất và mã tiền | Số nguyên an toàn không âm; mã tiền được hỗ trợ | Số âm, số thập phân, mã tiền không được hỗ trợ |
| `CourseTitle` | Tên khóa học | Sau chuẩn hóa có nội dung; độ dài theo chính sách | Chỉ khoảng trắng; quá dài |

Các giới hạn định dạng và độ dài **là quy tắc minh họa**. Không nên tùy tiện áp dụng regex hoặc giới hạn này cho mọi hệ thống. Một mã khóa học được dùng để hiển thị có thể cho phép ký tự khác với một ID nội bộ; một hệ thống bán khóa học nhiều thị trường có quy tắc tiền tệ riêng.

Đối với mỗi invariant, ghi rõ:

- Đơn vị đo và kiểu dữ liệu.
- Quy tắc chuẩn hóa, ví dụ trim hay chuyển chữ thường.
- Điểm biên được chấp nhận, ví dụ 0 và 100 có hợp lệ không.
- Trường hợp sai cần báo lỗi nào.
- Có tương thích với dữ liệu lưu trước đây không.
- Quy tắc nằm trong domain hay chỉ là định dạng của API.

**Không tự động chuẩn hóa mọi dữ liệu.** Chuyển mã về chữ thường chỉ hợp lý khi mã không phân biệt hoa–thường theo nghiệp vụ. Xóa khoảng trắng giữa các từ có thể làm thay đổi ý nghĩa tên hoặc định danh.

## 5. Một Value Object cơ bản: CourseId

Ví dụ TypeScript dưới đây dùng một kiểu lỗi miền và một `CourseId` có factory. Factory có thể nhận `unknown` từ ranh giới dữ liệu, chuẩn hóa theo quy tắc đã chọn và chỉ trả instance hợp lệ.

~~~typescript
// domain/value-objects.ts
export type ValueErrorCode =
  | "INVALID_COURSE_ID"
  | "INVALID_ENROLLMENT_WINDOW"
  | "INVALID_TIME"
  | "INVALID_PROGRESS_PERCENT"
  | "INVALID_TUITION_AMOUNT"
  | "CURRENCY_MISMATCH";

export class DomainValueError extends Error {
  constructor(public readonly code: ValueErrorCode) {
    super(code);
    this.name = "DomainValueError";
  }
}

export class CourseId {
  private constructor(public readonly value: string) {
    // Bảo vệ cả constructor: không chỉ dựa vào lời gọi factory.
    if (!/^course-[a-z0-9]{1,24}$/.test(value)) {
      throw new DomainValueError("INVALID_COURSE_ID");
    }
    Object.freeze(this);
  }

  static from(raw: unknown): CourseId {
    if (typeof raw !== "string") {
      throw new DomainValueError("INVALID_COURSE_ID");
    }

    // Chỉ chuẩn hóa vì ví dụ này quy định ID không phân biệt hoa/thường.
    const normalized = raw.trim().toLowerCase();
    return new CourseId(normalized);
  }

  equals(other: CourseId): boolean {
    return this.value === other.value;
  }

  toString(): string {
    return this.value;
  }
}
~~~

~~~typescript
const a = CourseId.from("  COURSE-101  ");
const b = CourseId.from("course-101");

console.log(a.value);       // "course-101"
console.log(a.equals(b));   // true
console.log(a === b);       // false: hai instance khác nhau

CourseId.from("   ");       // throw INVALID_COURSE_ID
CourseId.from(101);         // throw INVALID_COURSE_ID
CourseId.from("lesson-101");// throw INVALID_COURSE_ID
~~~

### Vì sao có cả factory và kiểm tra trong constructor?

`private constructor` của TypeScript giúp người dùng TypeScript không vô ý gọi `new CourseId(...)`, nhưng từ khóa `private` chủ yếu là giới hạn khi biên dịch. Trong JavaScript runtime, không nên coi nó là cơ chế xác thực hoặc bảo mật.

Đặt kiểm tra quan trọng trong constructor giúp giảm nguy cơ có một đường tạo nội bộ bỏ qua invariant. Factory bổ sung nhiệm vụ **phân tích input và chuẩn hóa**. Không nên chỉ tạo object trước rồi gọi một hàm `validateLater()`.

Ở đây các thuộc tính chứa primitive `string`; `Object.freeze(this)` giúp chặn gán lại thuộc tính lúc chạy. Với value object chứa array, object lồng nhau hoặc `Date`, cần bảo vệ thêm những tham chiếu mutable như sẽ trình bày sau.

### Hai mức đúng đắn khác nhau

- **Đúng kiểu:** `CourseId.from(123)` bị từ chối vì đây không phải chuỗi.
- **Đúng miền:** `CourseId.from("lesson-101")` bị từ chối dù đây là chuỗi hợp lệ về mặt JavaScript.

Một kiểm tra kiểu đơn giản như `typeof raw === "string"` không đủ thay thế quy tắc định dạng đã xác nhận.

## 6. Value Object có nhiều trường: EnrollmentWindow

Một khoảng thời gian hợp lệ phải thỏa **quan hệ giữa nhiều trường**. Kiểm tra từng mốc riêng lẻ là chưa đủ.

Trong ví dụ này:

- Cả hai mốc đều là **Unix timestamp tính bằng mili giây**.
- Mỗi mốc là số nguyên an toàn, không âm và biểu diễn được bằng `Date` của JavaScript.
- Thời gian bắt đầu **nhỏ hơn** thời gian kết thúc.
- Khi xét người học có đăng ký được tại thời điểm `nowMs` không, khoảng dùng quy ước **[startAtMs, endAtMs)**: bao gồm thời điểm bắt đầu và không bao gồm thời điểm kết thúc.

~~~typescript
// domain/enrollment-window.ts
import { DomainValueError } from "./value-objects";

export class EnrollmentWindow {
  private constructor(
    public readonly startAtMs: number,
    public readonly endAtMs: number
  ) {
    if (
      !EnrollmentWindow.isValidInstant(startAtMs) ||
      !EnrollmentWindow.isValidInstant(endAtMs) ||
      startAtMs >= endAtMs
    ) {
      throw new DomainValueError("INVALID_ENROLLMENT_WINDOW");
    }
    Object.freeze(this);
  }

  private static isValidInstant(value: unknown): value is number {
    return typeof value === "number" &&
      Number.isSafeInteger(value) &&
      value >= 0 &&
      value <= 8_640_000_000_000_000; // Giới hạn Date của JavaScript.
  }

  static create(startAtMs: unknown, endAtMs: unknown): EnrollmentWindow {
    if (
      !this.isValidInstant(startAtMs) ||
      !this.isValidInstant(endAtMs)
    ) {
      throw new DomainValueError("INVALID_ENROLLMENT_WINDOW");
    }
    return new EnrollmentWindow(startAtMs, endAtMs);
  }

  contains(nowMs: number): boolean {
    if (!EnrollmentWindow.isValidInstant(nowMs)) {
      throw new DomainValueError("INVALID_TIME");
    }
    return this.startAtMs <= nowMs && nowMs < this.endAtMs;
  }

  equals(other: EnrollmentWindow): boolean {
    return this.startAtMs === other.startAtMs &&
      this.endAtMs === other.endAtMs;
  }
}
~~~

Ví dụ sử dụng:

~~~typescript
const window = EnrollmentWindow.create(1_000, 2_000);

window.contains(999);   // false
window.contains(1_000); // true
window.contains(1_999); // true
window.contains(2_000); // false

EnrollmentWindow.create(2_000, 2_000); // Lỗi: khoảng rỗng
EnrollmentWindow.create(3_000, 2_000); // Lỗi: thứ tự sai
EnrollmentWindow.create(NaN, 2_000);   // Lỗi: thời điểm sai
~~~

Định nghĩa khoảng nửa mở là một **quyết định nghiệp vụ cần ghi rõ**. Nếu sản phẩm quy định “tại đúng hạn chót vẫn được đăng ký”, hãy dùng khoảng đóng ở đầu cuối hoặc diễn đạt mốc chót theo quy tắc khác. Không đổi dấu `<` sang `<=` tùy cảm giác khi viết code.

### Múi giờ được xử lý ở đâu?

Value object đang dùng **thời điểm tuyệt đối**. Nếu quản trị viên nhập “17:00 ngày 10/12 ở Việt Nam”, adapter hoặc dịch vụ chuyển đổi thời gian phải diễn giải múi giờ có định danh rõ ràng, rồi truyền timestamp vào domain. Không nên bí mật gọi `Date.parse()` với một chuỗi địa phương mơ hồ trong constructor.

Nếu miền cần biểu diễn *giờ địa phương lặp lại hàng ngày*, ví dụ “mở cửa từ 08:00 đến 17:00 mỗi ngày theo Asia/Ho_Chi_Minh”, đó là một **khái niệm khác** với khoảng timestamp tuyệt đối; hãy thiết kế value object tương ứng thay vì dùng nhầm `EnrollmentWindow`.

### Vì sao không gọi Date.now() trong constructor?

Kiểm tra “thời gian hiện tại có nằm trong khoảng không?” là **một phép quyết định theo thời điểm**, không phải invariant của khoảng. Khoảng `[1000,2000)` vẫn là một khoảng hợp lệ khi đồng hồ đã qua 2000.

Use case có thể lấy thời gian từ `Clock` port và gọi `window.contains(clock.nowMs())`. Như vậy test mốc biên không phụ thuộc thời gian chạy thật.

## 7. Value Object có một số bị giới hạn: ProgressPercent

Một số miền có giới hạn tự nhiên. Nếu tiến độ học được đo bằng phần trăm nguyên, mọi instance phải thuộc khoảng [0, 100].

~~~typescript
// domain/progress-percent.ts
import { DomainValueError } from "./value-objects";

export class ProgressPercent {
  private constructor(public readonly value: number) {
    if (
      !Number.isInteger(value) ||
      value < 0 ||
      value > 100
    ) {
      throw new DomainValueError("INVALID_PROGRESS_PERCENT");
    }
    Object.freeze(this);
  }

  static from(raw: unknown): ProgressPercent {
    if (typeof raw !== "number" || !Number.isFinite(raw)) {
      throw new DomainValueError("INVALID_PROGRESS_PERCENT");
    }
    return new ProgressPercent(raw);
  }

  increaseBy(points: number): ProgressPercent {
    if (!Number.isInteger(points) || points < 0) {
      throw new DomainValueError("INVALID_PROGRESS_PERCENT");
    }
    return ProgressPercent.from(this.value + points);
  }

  equals(other: ProgressPercent): boolean {
    return this.value === other.value;
  }
}
~~~

~~~typescript
const initial = ProgressPercent.from(40);
const next = initial.increaseBy(20);

initial.value; // 40: instance cũ không đổi
next.value;    // 60: instance mới

ProgressPercent.from(100.5); // Lỗi: không phải số nguyên
initial.increaseBy(90);      // Lỗi: kết quả vượt 100
~~~

Phương pháp **trả instance mới** giúp một phép biến đổi không bao giờ làm đối tượng hiện tại đi qua trạng thái không hợp lệ. Nếu miền hỗ trợ tiến độ dạng số thực, cần xác định **quy tắc làm tròn và độ chính xác** thay vì ép số nguyên vì tiện.

Một trường hợp cần phân biệt: “tiến độ tính lại từ số bài đã hoàn thành” có thể cho phép giá trị giảm khi nội dung khóa học thay đổi. Do đó không nên tự viết invariant “tiến độ chỉ được tăng” nếu chưa được xác nhận. Bản thân `ProgressPercent` chỉ bảo vệ khoảng giá trị, còn chính sách tăng/giảm thuộc hành vi nghiệp vụ phù hợp.

## 8. Giá trị có đơn vị: TuitionAmount

Một số `100` không cho biết đó là **100 đồng**, **100 xu**, **100%** hay **100 phút**. Value object cho phép đưa đơn vị vào hợp đồng và ngăn nhầm lẫn.

Ví dụ về học phí: hệ thống hỗ trợ `VND` và `USD`; số tiền được biểu diễn bằng **đơn vị nhỏ nhất**: đồng với VND và cent với USD. Học phí trong mô hình này không âm. Đây là quy tắc của **TuitionAmount**, không phải quy tắc rằng mọi loại `Money` đều phải không âm (số dư hoặc khoản điều chỉnh có thể âm theo nghiệp vụ).

~~~typescript
// domain/tuition-amount.ts
import { DomainValueError } from "./value-objects";

export type Currency = "VND" | "USD";

export class TuitionAmount {
  private constructor(
    public readonly minorUnits: number,
    public readonly currency: Currency
  ) {
    if (
      !Number.isSafeInteger(minorUnits) ||
      minorUnits < 0 ||
      (currency !== "VND" && currency !== "USD")
    ) {
      throw new DomainValueError("INVALID_TUITION_AMOUNT");
    }
    Object.freeze(this);
  }

  static fromMinorUnits(
    rawAmount: unknown,
    rawCurrency: unknown
  ): TuitionAmount {
    if (
      typeof rawAmount !== "number" ||
      !Number.isSafeInteger(rawAmount) ||
      rawAmount < 0 ||
      (rawCurrency !== "VND" && rawCurrency !== "USD")
    ) {
      throw new DomainValueError("INVALID_TUITION_AMOUNT");
    }
    return new TuitionAmount(rawAmount, rawCurrency);
  }

  add(other: TuitionAmount): TuitionAmount {
    if (this.currency !== other.currency) {
      throw new DomainValueError("CURRENCY_MISMATCH");
    }

    // Factory kiểm tra luôn cả trường hợp cộng gây vượt số nguyên an toàn.
    return TuitionAmount.fromMinorUnits(
      this.minorUnits + other.minorUnits,
      this.currency
    );
  }

  equals(other: TuitionAmount): boolean {
    return this.minorUnits === other.minorUnits &&
      this.currency === other.currency;
  }
}
~~~

~~~typescript
const fee = TuitionAmount.fromMinorUnits(150_000, "VND");
const supplement = TuitionAmount.fromMinorUnits(50_000, "VND");

const total = fee.add(supplement);
total.minorUnits; // 200000
fee.minorUnits;   // 150000: object ban đầu không đổi

fee.add(TuitionAmount.fromMinorUnits(1_000, "USD"));
// Lỗi CURRENCY_MISMATCH, không tự cộng hai loại tiền.
~~~

Không dùng phép nhân/chia số thực thiếu quy tắc làm tròn để biểu diễn tiền trực tiếp bằng `number`. Nếu cần chiết khấu, thuế hoặc chuyển đổi tiền tệ, domain phải xác định **phương pháp làm tròn, đơn vị, tỷ giá và thời điểm hiệu lực**. Value object giúp làm rõ đầu vào và đầu ra của những phép tính đó.

## 9. Tính bất biến (immutability) bảo vệ invariant sau lúc tạo

Kiểm tra đúng lúc khởi tạo mới là một nửa công việc. Nếu caller có thể sửa giá trị nội bộ sau đó, invariant vẫn có thể bị phá vỡ.

### 9.1. Bẫy với array và object lồng nhau

~~~typescript
class UnsafePrerequisites {
  constructor(public readonly courseIds: string[]) {}
}

const original = ["course-1"];
const prerequisites = new UnsafePrerequisites(original);

original.push("invalid-value");
prerequisites.courseIds.push("another-invalid-value");
// readonly chỉ ngăn gán lại property, không chặn push vào array.
~~~

Ngoài ra, ngay cả `Object.freeze(this)` cũng chỉ đóng băng các **thuộc tính trực tiếp** của object. Một array được giữ bên trong vẫn có thể thay đổi nếu không được sao chép và bảo vệ.

### 9.2. Sao chép, chuẩn hóa và đóng băng dữ liệu nội bộ

~~~typescript
// domain/prerequisite-course-ids.ts
import { CourseId } from "./value-objects";

export class PrerequisiteCourseIds {
  readonly #values: readonly string[];

  private constructor(values: readonly string[]) {
    this.#values = Object.freeze([...values]);
    Object.freeze(this);
  }

  static from(raw: unknown): PrerequisiteCourseIds {
    if (!Array.isArray(raw)) {
      throw new Error("INVALID_PREREQUISITES");
    }

    const normalized = raw.map(item => CourseId.from(item).value);
    const unique = [...new Set(normalized)].sort();

    // Giới hạn số prerequisite là chính sách minh họa.
    if (unique.length > 20) {
      throw new Error("TOO_MANY_PREREQUISITES");
    }

    return new PrerequisiteCourseIds(unique);
  }

  toArray(): string[] {
    return [...this.#values];
  }

  equals(other: PrerequisiteCourseIds): boolean {
    const a = this.#values;
    const b = other.#values;
    return a.length === b.length &&
      a.every((value, index) => value === b[index]);
  }
}
~~~

Ví dụ này giả định tập prerequisite **không quan tâm thứ tự** và một mã xuất hiện nhiều lần được gộp thành một giá trị. Vì vậy, factory chuẩn hóa, loại trùng và sắp xếp. Nếu thứ tự prerequisite có ý nghĩa nghiệp vụ, không được tự sắp xếp như vậy.

Dù caller truyền vào array có thể sửa hoặc gọi `toArray()` rồi sửa kết quả, array bên trong vẫn được sao chép và đóng băng. Lớp này lưu **chuỗi primitive** nên tránh được rủi ro object lồng sâu; nếu lưu value object có thể mutable thì cần đánh giá khả năng rò rỉ tham chiếu.

## 10. Bình đẳng theo giá trị và chuẩn hóa có chủ đích

Một đặc điểm của value object là **hai đối tượng mang cùng ý nghĩa sẽ được xem là bằng nhau**. Điều này khác với so sánh bằng `===` trên hai instance class JavaScript.

~~~typescript
const x = CourseId.from(" COURSE-17 ");
const y = CourseId.from("course-17");

x === y;      // false: hai reference khác nhau
x.equals(y); // true: cùng giá trị đã chuẩn hóa
~~~

### Ba điều cần làm rõ

1. **Canonical form:** nếu giá trị không phân biệt chữ hoa/chữ thường, chuẩn hóa ngay lúc tạo. Nếu phân biệt, không được tự lowercase.
2. **Thành phần tham gia so sánh:** `TuitionAmount` phải so cả số tiền **và** mã tiền; `EnrollmentWindow` so cả hai mốc.
3. **Ngữ nghĩa thứ tự:** một danh sách yêu cầu học trước có thể được xem là tập hợp không thứ tự; một lộ trình học có thứ tự thì không.

Không nên dùng `JSON.stringify(a) === JSON.stringify(b)` làm quy tắc equality chung: thứ tự trường, dữ liệu không liên quan, kiểu `Date` hoặc cấu trúc lồng có thể khiến phép so sánh sai với ý nghĩa miền.

Nếu dùng value object làm khóa `Map`, nhớ rằng `Map` mặc định so object theo identity. Có thể dùng **khóa canonical** từ các giá trị primitive đã được xác minh, hoặc một cấu trúc hỗ trợ value equality. Không mặc định hai instance `CourseId` khác nhau sẽ truy cập cùng mục trong `Map<CourseId, ...>`.

## 11. Đặt Value Object ở đâu trong Clean Architecture?

~~~mermaid
flowchart LR
    HTTP["HTTP Controller<br/>Adapter đầu vào"]
    UC["EnrollStudent<br/>Use case"]
    C["Course<br/>Entity"]
    CID["CourseId<br/>Value Object"]
    W["EnrollmentWindow<br/>Value Object"]
    PORT["CourseCatalog<br/>Port ở application"]
    PG["PostgresCourseCatalog<br/>Adapter đầu ra"]
    DB[("Database")]

    HTTP --> UC
    UC --> C
    C --> CID
    C --> W
    UC --> PORT
    PG -.->|"implements"| PORT
    PG --> DB
~~~

Value object thường thuộc **domain**, cùng bên với entity và các quy tắc nghiệp vụ. Nó không cần import controller, database schema, ORM hay framework. Các adapter được phép biết kiểu domain để tạo, phục hồi hoặc chuyển đổi dữ liệu qua ranh giới.

**Dependency Rule** nói về hướng phụ thuộc mã nguồn: controller/application có thể import `CourseId`; adapter có thể dùng `CourseId.from(...)`; nhưng `CourseId` không được import `PostgresCourseRepository` để kiểm tra định dạng.

### Ví dụ một Entity dùng nhiều Value Object

~~~typescript
// domain/course.ts
import { CourseId } from "./value-objects";
import { EnrollmentWindow } from "./enrollment-window";
import { TuitionAmount } from "./tuition-amount";

export class Course {
  constructor(
    public readonly id: CourseId,
    public readonly enrollmentWindow: EnrollmentWindow,
    public readonly tuition: TuitionAmount
  ) {}

  ensureAcceptingEnrollmentAt(nowMs: number): void {
    if (!this.enrollmentWindow.contains(nowMs)) {
      throw new Error("COURSE_ENROLLMENT_CLOSED");
    }
  }
}
~~~

Ở đây:

- `CourseId` ngăn ID sai định dạng.
- `EnrollmentWindow` ngăn khoảng thời gian sai.
- `TuitionAmount` ngăn số học phí không hợp lệ hoặc nhầm đơn vị.
- `Course` bổ sung chính sách “đăng ký được phép ở thời điểm này”.

**Không phải mọi quy tắc của Course đều nằm trong các value object.** Ví dụ trạng thái công bố `PUBLISHED`, giới hạn số ghế hoặc điều kiện phê duyệt có thể là policy của entity/domain. Value object bảo vệ những giá trị mà nó sở hữu, không thay thế toàn bộ logic nghiệp vụ.

## 12. Qua ranh giới adapter: từ dữ liệu thô đến giá trị hợp lệ

HTTP, JSON, database và message đều có thể chứa dữ liệu sai. TypeScript interface chỉ kiểm tra những nơi compiler nhìn thấy; một JSON ở runtime không tự trở thành `CourseId` khi được ép kiểu.

### 12.1. Không dùng ép kiểu để vượt qua validation

~~~typescript
// Không an toàn:
const fromApi = JSON.parse('{"courseId":123}');
const id = fromApi.courseId as CourseId;
// Runtime vẫn là number; không hề chạy factory.
~~~

Giải pháp là gọi factory thật:

~~~typescript
// Ở inbound adapter hoặc application boundary:
const parsed: unknown = JSON.parse('{"courseId":"COURSE-17"}');

if (typeof parsed !== "object" || parsed === null) {
  throw new Error("INVALID_REQUEST");
}

const courseId = CourseId.from(
  (parsed as Record<string, unknown>).courseId
);
~~~

Đoạn này cho thấy chuỗi/JSON đầu vào đã được chuyển thành một value object hợp lệ. Trong ứng dụng thực, adapter thường dùng schema validator để xác nhận cấu trúc request trước; **domain factory vẫn giữ trách nhiệm kiểm tra invariant riêng của CourseId**.

### 12.2. Repository khôi phục qua factory

~~~typescript
// adapters/persistence/course-mapper.ts (phác họa)
type CourseRow = {
  course_id: unknown;
  starts_at_ms: unknown;
  ends_at_ms: unknown;
  fee_minor_units: unknown;
  fee_currency: unknown;
};

function toDomainCourse(row: CourseRow): Course {
  return new Course(
    CourseId.from(row.course_id),
    EnrollmentWindow.create(row.starts_at_ms, row.ends_at_ms),
    TuitionAmount.fromMinorUnits(
      row.fee_minor_units,
      row.fee_currency
    )
  );
}
~~~

Nếu bản ghi hỏng, mapper sẽ nhận domain error. Không nên âm thầm điền `0` hoặc chuỗi giả để “hồi sinh” dữ liệu không hợp lệ. Hãy log/đánh dấu dữ liệu cần xử lý, sửa migration hoặc quyết định quy trình sửa dữ liệu dựa trên chính sách.

### 12.3. Dùng primitive đúng lúc khi đi ra ngoài

Một adapter HTTP có thể chuyển `CourseId` về `id.value` khi tạo JSON; adapter persistence có thể chuyển `TuitionAmount.minorUnits` và `currency` thành cột phù hợp. Đây là **biểu diễn ở ranh giới**, không phải lý do để use case đổi mọi kiểu domain thành `string` từ đầu đến cuối.

Các thông điệp tích hợp nên có schema/version rõ; không gửi thẳng instance class hoặc object ORM. Khi nhận message, consumer cũng phải parse và xác minh các value object theo hợp đồng hiện hành.

## 13. Use Case điều phối, Value Object bảo vệ giá trị

Giả sử use case đăng ký khóa học cần tra cứu Course và dùng domain policy tại thời điểm hiện tại:

~~~typescript
// application/enroll-student.ts (minh họa)
import { CourseId } from "../domain/value-objects";
import { Course } from "../domain/course";

export interface CourseCatalog {
  findById(id: CourseId): Promise<Course | null>;
}

export interface Clock {
  nowMs(): number;
}

export interface EnrollmentWriter {
  createOnce(input: {
    studentId: string;
    courseId: CourseId;
  }): Promise<"created" | "exists">;
}

export class EnrollStudent {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly writer: EnrollmentWriter,
    private readonly clock: Clock
  ) {}

  async execute(input: {
    courseId: string;
    studentId: string;
  }): Promise<"created" | "exists"> {
    if (!input.studentId.trim()) {
      throw new Error("INVALID_STUDENT_ID");
    }

    // Chỉ nhận CourseId hợp lệ trong phần còn lại của quy trình.
    const courseId = CourseId.from(input.courseId);
    const course = await this.courses.findById(courseId);

    if (!course) throw new Error("COURSE_NOT_FOUND");
    course.ensureAcceptingEnrollmentAt(this.clock.nowMs());

    return this.writer.createOnce({
      studentId: input.studentId,
      courseId
    });
  }
}
~~~

Port `CourseCatalog` và `EnrollmentWriter` thuộc vùng application và được adapter phía ngoài hiện thực. `Clock` giúp kiểm thử thời điểm một cách xác định. Use case không import SQL, HTTP request hoặc một thư viện ORM.

Ở đây `studentId` vẫn là chuỗi và được kiểm tra tối thiểu; nếu mã người học có quy tắc miền độc lập, hãy tạo `StudentId` value object tương ứng thay vì để nhiều use case tự kiểm tra. Ví dụ chỉ tập trung vào `CourseId`.

**Lưu ý về concurrency:** Dù CourseId hợp lệ, hai request đồng thời vẫn có thể tạo hai lượt đăng ký nếu persistence chỉ kiểm tra tồn tại rồi insert. Nếu nghiệp vụ yêu cầu uniqueness, `EnrollmentWriter.createOnce` phải được adapter hiện thực nguyên tử bằng transaction/unique constraint thích hợp. Value object bảo đảm **giá trị hợp lệ**, không tự bảo đảm bất biến liên bản ghi.

## 14. Báo lỗi khi tạo: exception hoặc Result

Hai cách thể hiện việc từ chối giá trị đều hợp lệ nếu toàn bộ hệ thống dùng nhất quán.

### 14.1. Throw domain error

Ví dụ `CourseId.from(raw)` ném `DomainValueError("INVALID_COURSE_ID")`. Ưu điểm: caller nhận trực tiếp một `CourseId` ở nhánh thành công; nhược điểm: phải bắt và chuyển lỗi tại boundary thích hợp.

### 14.2. Trả Result

Một factory có thể chủ động trả kết quả thành công/thất bại:

~~~typescript
import {
  CourseId,
  DomainValueError,
  ValueErrorCode
} from "./value-objects";

type Result<T> =
  | { ok: true; value: T }
  | { ok: false; code: ValueErrorCode };

function parseCourseId(raw: unknown): Result<CourseId> {
  try {
    return { ok: true, value: CourseId.from(raw) };
  } catch (error) {
    if (error instanceof DomainValueError) {
      return { ok: false, code: error.code };
    }
    throw error; // Không nuốt lỗi ngoài dự kiến.
  }
}
~~~

Lúc sử dụng:

~~~typescript
const result = parseCourseId("wrong-format");

if (!result.ok) {
  // Chuyển mã lỗi sang HTTP 400 tại adapter,
  // hoặc báo lỗi tương ứng qua CLI.
  console.log(result.code);
} else {
  // Ở nhánh này value luôn là CourseId hợp lệ.
  console.log(result.value.value);
}
~~~

Lựa chọn exception hay Result không quan trọng bằng việc **không trả giá trị sai** hoặc một object với cờ `isValid = false` để tiếp tục lưu thông trong domain.

Domain chỉ cần đưa ra mã lỗi mang ý nghĩa. Presenter/controller chịu trách nhiệm chọn HTTP status và ngôn ngữ thông báo. Không đưa `HttpException` hoặc response object của framework vào value object.

## 15. Kiểm thử tính hợp lệ ngay lúc tạo

Kiểm thử value object nên tập trung vào **điểm biên**, **input từ bên ngoài**, **quan hệ các trường**, **equality** và **khả năng bị sửa sau khi tạo**.

### 15.1. Kiểm thử CourseId và chuẩn hóa

~~~typescript
import { strict as assert } from "node:assert";
import {
  CourseId,
  DomainValueError
} from "../domain/value-objects";

const first = CourseId.from(" COURSE-17 ");
const second = CourseId.from("course-17");

assert.equal(first.value, "course-17");
assert.equal(first.equals(second), true);
assert.equal(first === second, false);

for (const raw of ["", " ", "lesson-17", 17, null, {}]) {
  assert.throws(
    () => CourseId.from(raw),
    (error: unknown) =>
      error instanceof DomainValueError &&
      error.code === "INVALID_COURSE_ID"
  );
}
~~~

### 15.2. Kiểm thử ranh giới thời gian

~~~typescript
import { EnrollmentWindow } from "../domain/enrollment-window";

const window = EnrollmentWindow.create(1_000, 2_000);
assert.equal(window.contains(999), false);
assert.equal(window.contains(1_000), true);
assert.equal(window.contains(1_999), true);
assert.equal(window.contains(2_000), false);

for (const pair of [
  [2_000, 2_000],
  [3_000, 2_000],
  [Number.NaN, 2_000],
  [-1, 2_000],
  [1_000, "2000"]
] as const) {
  assert.throws(
    () => EnrollmentWindow.create(pair[0], pair[1]),
    (error: unknown) =>
      error instanceof DomainValueError &&
      error.code === "INVALID_ENROLLMENT_WINDOW"
  );
}
~~~

### 15.3. Kiểm thử tính bất biến và phép biến đổi

~~~typescript
import { ProgressPercent } from "../domain/progress-percent";
import { TuitionAmount } from "../domain/tuition-amount";

const progress = ProgressPercent.from(70);
const increased = progress.increaseBy(20);

assert.equal(progress.value, 70);
assert.equal(increased.value, 90);

assert.throws(() => progress.increaseBy(40)); // vượt 100

const feeA = TuitionAmount.fromMinorUnits(100_000, "VND");
const feeB = TuitionAmount.fromMinorUnits(20_000, "VND");
const sum = feeA.add(feeB);

assert.equal(sum.minorUnits, 120_000);
assert.equal(feeA.minorUnits, 100_000);

assert.throws(() => feeA.add(
  TuitionAmount.fromMinorUnits(100, "USD")
));
~~~

### 15.4. Kiểm thử không rò rỉ tham chiếu

~~~typescript
const input = ["course-2", "course-1"];
const prerequisites = PrerequisiteCourseIds.from(input);

input.push("course-3");
const exported = prerequisites.toArray();
exported.push("course-4");

assert.deepEqual(
  prerequisites.toArray(),
  ["course-1", "course-2"]
);
~~~

Test trên chứng minh việc sửa input và kết quả `toArray()` không thay đổi value object. Cần import `PrerequisiteCourseIds` từ module tương ứng khi đưa test vào dự án.

**Kiểm thử quan trọng nhất:** factory không tạo được instance không hợp lệ, kể cả khi dữ liệu là `unknown`. Test trên chỉ chứng minh các class trong bộ nhớ; vẫn cần integration test cho adapter và database nếu có quy tắc liên bản ghi hoặc chuyển đổi schema.

## 16. Những sai lầm phổ biến

| Sai lầm | Vì sao không bảo vệ được invariant? | Cách cải thiện |
| --- | --- | --- |
| Constructor public nhận primitive bất kỳ | Caller tạo giá trị sai trực tiếp | Factory/constructor xác minh invariant |
| Tạo object rồi gọi `validate()` sau | Object sai tồn tại trước khi kiểm tra | Kiểm tra trước khi trả object |
| Dùng `as CourseId` cho JSON | Ép kiểu không chạy validation runtime | Parse input `unknown` qua factory |
| Chỉ dựa vào `readonly` với array mutable | Array vẫn có thể bị `push()` | Sao chép, đóng băng, không rò rỉ tham chiếu |
| Có `Object.freeze(this)` rồi tin object lồng sâu bất biến | Freeze nông không khóa nội dung nested | Dùng primitive/value bất biến hoặc clone/freeze phù hợp |
| Chấp nhận mọi chuỗi rồi trim ở các use case | Nơi này trim, nơi khác không; equality mâu thuẫn | Chuẩn hóa thống nhất tại factory nếu miền cho phép |
| Lấy `Date.now()` trong constructor khoảng thời gian | Khoảng hợp lệ hôm nay có thể thành “không hợp lệ” ngày mai | Value object mô hình hóa khoảng; policy/use case xét thời điểm |
| Dùng số thực cho học phí và cộng không quy tắc | Sai lệch độ chính xác và đơn vị | Đơn vị nhỏ nhất + phép toán có kiểm tra |
| So sánh hai value object bằng `===` | Class instance khác nhau dù cùng giá trị | Method `equals` theo ngữ nghĩa |
| Sử dụng `Map<CourseId, ...>` với các instance tạo lại | Map so theo identity, lookup có thể thất bại | Khóa primitive canonical hoặc value-aware map |
| Tự chuyển mã sang lowercase dù mã phân biệt chữ hoa | Thay đổi định danh nghiệp vụ | Xác nhận chính sách chuẩn hóa |
| Đưa database client vào factory | Domain phụ thuộc vào hạ tầng | Adapter lấy dữ liệu; factory chỉ xác minh giá trị |
| Giấu dữ liệu sai bằng giá trị mặc định giả | Hỏng dữ liệu vẫn lưu thông trong hệ thống | Báo lỗi hoặc xử lý migration có kiểm soát |
| Tạo class cho mọi chuỗi không có rule | Nhiều abstraction gây khó đọc | Chỉ dùng VO khi mang ngữ nghĩa, luật hoặc đơn vị rõ ràng |
| Cho value object xác minh uniqueness bằng một query | Nó bị buộc vào database, khó test | Uniqueness qua port/adapter và constraint |
| Đổi schema VO mà không xét dữ liệu cũ | Restore bản ghi cũ có thể thất bại | Version/migration, backward compatibility theo quyết định miền |

## 17. Checklist thiết kế Value Object

Khi thêm một value object, hãy kiểm tra các câu hỏi:

1. **Khái niệm miền đã rõ chưa?** Tên và quy tắc có được xác nhận từ nhu cầu nghiệp vụ?
2. **Bất biến có viết được thành điều kiện cụ thể không?** Ví dụ `0 <= progress <= 100` hoặc `start < end`.
3. **Mọi đường tạo đều kiểm tra chưa?** Bao gồm factory, deserialize, restore và mapper từ persistence.
4. **Input runtime có thể là `unknown` không?** Có kiểm tra kiểu trước khi đọc field và thực hiện phép toán?
5. **Có quy tắc chuẩn hóa không?** Chuẩn hóa có giữ nguyên ý nghĩa và áp dụng nhất quán?
6. **Đơn vị và mốc thời gian đã rõ chưa?** Phân biệt cent/đồng, milliseconds/seconds, timestamp tuyệt đối/giờ địa phương.
7. **Object có bất biến sau tạo không?** Caller có thể sửa property, array, `Date` hay object nội bộ?
8. **Phép toán có trả kết quả hợp lệ không?** Cộng tiền, tăng phần trăm hoặc thay đổi khoảng có đi lại qua invariant?
9. **Equality đã theo giá trị chưa?** Những trường nào tham gia, có cần canonical key?
10. **Domain còn độc lập với framework không?** Không import ORM, HTTP request, database client, message broker.
11. **Lỗi có ý nghĩa miền không?** Phân biệt lỗi tạo giá trị với lỗi nghiệp vụ của hành vi và lỗi hạ tầng.
12. **Test đã phủ điểm biên và dữ liệu sai chưa?** Có cả input rỗng, kiểu sai, giới hạn, NaN, Infinity và tham chiếu mutable?

Một value object tốt giúp code của use case và entity nói bằng **khái niệm nghiệp vụ đáng tin cậy**, thay vì truyền primitive mơ hồ và lặp lại các câu `if` ở nhiều tầng.

## 18. Bài tập vận dụng

### Bài tập 1 — Mã chứng nhận

Thiết kế `CertificateCode` từ một chuỗi có dạng `CERT-YYYY-NNNNN`. Hãy nêu quy tắc chuẩn hóa, trường hợp từ chối và cách so sánh hai instance.

**Gợi ý:** Tách vấn đề định dạng, phạm vi của năm/mã số và chính sách phân biệt chữ hoa. Factory nhận `unknown`, kiểm tra trước khi trả object. Nếu mã cần duy nhất trong database, đó là ràng buộc bổ sung ngoài một value object đơn lẻ.

### Bài tập 2 — Khoảng học trực tuyến

Một khóa học mở đăng ký từ 08:00 đến 17:00 **mỗi ngày** theo giờ địa phương. Có nên dùng `EnrollmentWindow(startTimestamp, endTimestamp)` cho chính sách lặp lại hằng ngày?

**Gợi ý:** Không hoàn toàn. Khoảng thời gian tuyệt đối khác lịch lặp theo múi giờ. Thiết kế giá trị chứa giờ bắt đầu/kết thúc và time zone, rồi xác định cách đánh giá một thời điểm cụ thể.

### Bài tập 3 — Tiến độ học

Một API gửi `progress = "75"` dưới dạng chuỗi. `ProgressPercent.from(raw)` có nên tự ép chuỗi thành số?

**Gợi ý:** Đó là quyết định hợp đồng dữ liệu. Domain factory có thể từ chối khác kiểu; adapter API chuyển đổi có kiểm soát nếu giao thức công bố chuỗi số. Không im lặng ép mọi giá trị không rõ thành số.

### Bài tập 4 — Phụ thuộc học phần

Một đối tượng `PrerequisiteCourseIds` giữ array mã khóa học đã xác thực. Bản sao getter chỉ tạo `[...values]` có luôn đủ an toàn không?

**Gợi ý:** Nếu các phần tử là chuỗi primitive thì đủ cho phần tử. Nếu là object mutable có array/Date bên trong, copy nông có thể rò rỉ tham chiếu. Chọn cấu trúc bất biến hoặc clone phù hợp.

### Bài tập 5 — Phép cộng học phí

Vì sao không nên cho `TuitionAmount(100, "USD")` cộng trực tiếp với `TuitionAmount(100, "VND")`?

**Gợi ý:** Cả hai đều là số nhưng khác đơn vị; phép cộng cần quy tắc đổi tiền rõ ràng, tỷ giá và thời điểm hiệu lực. Không trộn công nghệ hiển thị với chính sách tiền tệ.

### Bài tập 6 — Hai CourseId trong Map

~~~typescript
const map = new Map<CourseId, string>();
map.set(CourseId.from("course-17"), "Khóa học A");

map.get(CourseId.from("course-17")); // Kết quả là gì?
~~~

**Gợi ý:** `undefined` vì hai object khác nhau về tham chiếu. Có thể dùng `map.set(courseId.value, ...)` với khóa canonical hoặc cấu trúc tra cứu có value equality.

### Bài tập 7 — Domain và database

Ứng dụng chỉ cho một đăng ký trên mỗi cặp người học–khóa học. Có nên thêm câu SQL kiểm tra trùng vào `CourseId.from(...)` hoặc `EnrollmentId.from(...)`?

**Gợi ý:** Không. Mỗi value object chỉ bảo vệ ý nghĩa giá trị của ID. Quy tắc duy nhất liên bản ghi cần được mô tả trong miền/port và bảo đảm bằng giao dịch/unique constraint ở adapter.

## 19. Ghi nhớ

**Value Object chỉ nên tồn tại nếu giá trị của nó hợp lệ ngay từ lúc được tạo**, và cần được thiết kế để không bị biến thành giá trị sai sau đó. Factory, constructor kiểm tra invariant, runtime validation, immutable representation, phép toán trả instance mới và equality theo giá trị cùng phục vụ mục tiêu này.

Trong Clean Architecture, value object thuộc ngôn ngữ miền: nó không biết HTTP, ORM hay database. Use case sử dụng giá trị đã được xác minh, adapter chuyển dữ liệu qua boundary, còn các ràng buộc cần nhất quán giữa nhiều bản ghi phải được hạ tầng thực hiện qua những hợp đồng rõ ràng. **Đưa kiểm tra đúng vào điểm tạo giúp chặn trạng thái không hợp lệ từ gốc và giảm việc lặp lại quy tắc trong toàn hệ thống.**
