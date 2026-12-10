# Phân biệt Value Object với entity dựa trên giá trị và danh tính

## 1. Vấn đề cốt lõi: hai đối tượng trông giống nhau có phải là một?

Trong hệ thống quản lý khóa học, ta có thể gặp hai khoản học phí đều là `150.000 VND`, hai mã đăng ký cùng là `enr-100`, hoặc hai lượt đăng ký có cùng học viên và khóa học. Câu hỏi “chúng có bằng nhau không?” cần trả lời dựa trên **ý nghĩa nghiệp vụ**, chứ không chỉ dựa trên cách ngôn ngữ lập trình so sánh object.

Trong **Clean Architecture**, domain model phải thể hiện đúng hai dạng khái niệm quan trọng:

- **Value Object (VO, đối tượng giá trị):** được phân biệt bằng **giá trị mang ý nghĩa nghiệp vụ**. Hai VO có cùng các thành phần giá trị liên quan thì được xem là bằng nhau, dù chúng được tạo tại những thời điểm khác nhau.
- **Entity (thực thể):** được phân biệt bằng **danh tính liên tục** qua thời gian. Một entity có thể thay đổi thuộc tính hoặc trạng thái mà vẫn là **cùng thực thể**; hai entity có thuộc tính giống hệt chưa chắc là cùng một.

Bài học thuộc chương **Value Object** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Mục tiêu của module là áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để tái cấu trúc hệ thống dễ thay đổi hơn.

Sau bài này, người học sẽ có thể nhận diện khái niệm nào nên là VO, khái niệm nào nên là entity, hiện thực chúng bằng TypeScript, xử lý so sánh bằng giá trị và danh tính, đồng thời bảo vệ ranh giới domain khi làm việc với API/ORM.

> **Câu hỏi phân loại quan trọng nhất:** Nếu mọi thuộc tính mô tả giống nhau, nghiệp vụ có còn cần nói “đây là hai đối tượng khác nhau” hay không? Nếu **có**, rất có thể đó là entity. Nếu **không** và các thành phần giá trị đã xác định đầy đủ ý nghĩa, đó có thể là Value Object.

## 2. So sánh trực diện Value Object và Entity

| Tiêu chí | Value Object | Entity |
| --- | --- | --- |
| Căn cứ phân biệt | **Giá trị** của các thành phần có ý nghĩa | **Danh tính** ổn định trong ngữ cảnh nghiệp vụ |
| Tính bằng nhau | Hai đối tượng bằng nhau nếu các thành phần giá trị tương ứng bằng nhau | Hai đối tượng là cùng thực thể nếu cùng **identity**, dù thuộc tính có thể khác |
| Danh tính riêng | Không cần identity độc lập để phân biệt các bản sao tương đương | Cần identity theo phạm vi đã định nghĩa |
| Vòng đời | Thường tạo, sử dụng và thay thế bằng giá trị mới | Có vòng đời; trạng thái có thể thay đổi theo thời gian |
| Thay đổi | Thường **bất biến**; sửa bằng cách tạo VO mới | Có thể thay trạng thái qua hành vi có kiểm soát |
| Ví dụ | `Money(150000, VND)`, `DateRange`, `EmailAddress` khi miền xem email như giá trị | `Learner`, `Course`, `Enrollment`, `Order` |
| So sánh dữ liệu | So sánh mọi trường mang ý nghĩa, kể cả đơn vị | So sánh identity; so sánh trạng thái là một câu hỏi khác |
| Lưu trữ | Có thể là cột, JSON, embedded type, bảng riêng tùy kỹ thuật | Thường cần cách duy trì identity và version/lifecycle |
| Khi tái tạo từ DB | Hai VO tái tạo với giá trị giống nhau vẫn tương đương về domain | Entity tái tạo từ cùng identity vẫn đại diện một thực thể nghiệp vụ |

**Bất biến là lựa chọn thiết kế rất quan trọng đối với VO**, nhưng không phải một “định nghĩa bằng cú pháp” có thể áp dụng máy móc. Điều phân biệt căn bản vẫn là **value equality** so với **identity continuity**. Bất biến giúp đảm bảo VO không tự đổi ý nghĩa khi đang được sử dụng ở nơi khác.

**Entity không đồng nghĩa với bảng có cột `id`.** Nếu một kiểu chỉ là số tiền hoặc khoảng thời gian, việc ORM thêm khóa tự tăng để lưu nó vào bảng không tự tạo ra một danh tính có ý nghĩa trong domain.

### 2.1. Hai câu hỏi khác nhau về “bằng nhau”

Với hai số tiền:

```text
a = Money(150000, "VND")
b = Money(150000, "VND")

a và b có cùng giá trị kinh tế?  Có.
a và b là cùng object trong RAM? Không nhất thiết.
```

Với hai phiên bản của cùng lượt đăng ký:

```text
enrollment tại 09:00:
  id = "enr-100", status = ACTIVE

enrollment tại 10:00:
  id = "enr-100", status = CANCELLED

Có phải cùng một enrollment?   Có, vì cùng danh tính.
Trạng thái có giống nhau?       Không.
```

Ngược lại, hai lượt đăng ký có cùng `courseId`, cùng giá tiền, cùng trạng thái nhưng khác `enrollmentId` **không phải một entity**. Việc cùng học viên/khóa học có được phép xuất hiện nhiều lượt hay không là **quy tắc nghiệp vụ bổ sung** (ví dụ cấm trùng khóa hoạt động), không tự biến hai identity khác nhau thành cùng một entity.

## 3. Kịch bản xuyên suốt: đăng ký khóa học

Giả sử một nền tảng học trực tuyến cung cấp khóa `course-clean-101` có học phí **150.000 VND**. Học viên `learner-42` đăng ký và nhận mã đăng ký `enr-100`.

Trong mô hình đơn giản này:

- `Money` biểu diễn một khoản tiền có đơn vị và số nguyên đơn vị nhỏ nhất: **Value Object**.
- `EnrollmentId` biểu diễn giá trị định danh của lượt đăng ký: **Value Object**.
- `Enrollment` đại diện cho lượt đăng ký có vòng đời từ `ACTIVE` sang `CANCELLED`: **Entity**.
- `Course` (nếu cần quản lý vòng đời khóa học) là entity khác, có identity `courseId`; tên khóa và giá có thể đổi nhưng khóa vẫn là một.

Để tránh làm lẫn chủ đề chính, mã dưới đây không triển khai thanh toán, thuế, giữ chỗ hoặc gửi email. Các ví dụ TypeScript tập trung vào **hợp đồng domain và hành vi so sánh**, với import ở giữa các tệp được giải thích ở phần liên hệ kiến trúc.

### Sơ đồ các mối quan hệ

```mermaid
classDiagram
  class Enrollment {
    +EnrollmentId id
    +string learnerId
    +string courseId
    +Money fee
    +EnrollmentStatus status
    +cancel()
    +hasSameIdentity(other)
  }
  class EnrollmentId {
    +string value
    +equals(other)
  }
  class Money {
    +number minorUnits
    +Currency currency
    +equals(other)
    +add(other)
  }
  Enrollment --> EnrollmentId : identity được biểu diễn bởi VO
  Enrollment --> Money : thuộc tính mang giá trị
```

**Không mâu thuẫn:** `EnrollmentId` là VO dù nó chứa **giá trị dùng làm identity của entity**. Bản thân object `EnrollmentId("enr-100")` và một bản sao khác có cùng chuỗi là hai VO bằng nhau; chính entity `Enrollment` là đối tượng có danh tính và vòng đời.

## 4. Xây dựng Value Object: Money

### 4.1. Những bất biến cần mô hình hóa

Một khoản tiền không chỉ là con số. `150000 VND` và `150000 USD` không thể xem là bằng nhau, cũng không được cộng trực tiếp.

Đối với ví dụ:

- `minorUnits` là **số nguyên đơn vị nhỏ nhất** của đồng tiền: VND dùng đồng, USD dùng cent.
- `currency` là loại tiền (giới hạn `VND | USD` trong ví dụ).
- Số tiền phải nằm trong phạm vi **số nguyên an toàn** của JavaScript.
- `add()` chỉ cho phép cộng cùng loại tiền; kết quả là một VO mới.
- `equals()` so sánh **cả số tiền và đơn vị tiền**.
- Một VO không cần thuộc tính `id` chỉ để so sánh hai giá trị tiền.

### 4.2. TypeScript: một Value Object bất biến

```ts
// domain/Money.ts
export type Currency = "VND" | "USD";

export class InvalidMoney extends Error {}

export class Money {
  private constructor(
    readonly minorUnits: number,
    readonly currency: Currency
  ) {
    Object.freeze(this);
  }

  static ofMinorUnits(amount: number, currency: Currency): Money {
    if (!Number.isSafeInteger(amount)) {
      throw new InvalidMoney("AMOUNT_MUST_BE_SAFE_INTEGER");
    }
    if (currency !== "VND" && currency !== "USD") {
      throw new InvalidMoney("UNSUPPORTED_CURRENCY");
    }
    return new Money(amount, currency);
  }

  static vnd(amountInDong: number): Money {
    return Money.ofMinorUnits(amountInDong, "VND");
  }

  equals(other: Money): boolean {
    return this.minorUnits === other.minorUnits &&
      this.currency === other.currency;
  }

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new InvalidMoney("CURRENCY_MISMATCH");
    }
    const sum = this.minorUnits + other.minorUnits;
    return Money.ofMinorUnits(sum, this.currency);
  }

  multiply(quantity: number): Money {
    if (!Number.isSafeInteger(quantity) || quantity < 0) {
      throw new InvalidMoney("INVALID_QUANTITY");
    }
    return Money.ofMinorUnits(this.minorUnits * quantity, this.currency);
  }
}
```

`Object.freeze(this)` hỗ trợ bất biến ở runtime đối với hai trường nguyên thủy của lớp này; `readonly` giúp TypeScript ngăn phép gán ở thời gian biên dịch. Nếu VO chứa object/array/Date lồng nhau thì **`Object.freeze` nông không đủ**: phải sao chép phòng vệ, đóng băng sâu có chủ đích hoặc chỉ lưu dữ liệu bất biến.

Ví dụ này cho phép khoản tiền âm vì một `Money` tổng quát có thể biểu diễn hoàn tiền hoặc điều chỉnh. Quy tắc “học phí phải không âm” thuộc về ngữ cảnh tính học phí, không nhất thiết là bất biến toàn cục của mọi Money.

### 4.3. So sánh giá trị, không so sánh tham chiếu

```ts
const first = Money.vnd(150_000);
const second = Money.vnd(150_000);
const third = Money.vnd(200_000);
const dollars = Money.ofMinorUnits(150_000, "USD");

console.log(first === second);         // false: hai object khác tham chiếu
console.log(first.equals(second));     // true: giá trị giống nhau
console.log(first.equals(third));      // false: khác số tiền
console.log(first.equals(dollars));    // false: khác đơn vị tiền
```

Trong JavaScript/TypeScript, `===` với object kiểm tra **tham chiếu**, không tự gọi `equals()`. Vì vậy, viết `new Money(...) === new Money(...)` rồi kết luận VO “không bằng nhau” là nhầm lẫn giữa **kỹ thuật ngôn ngữ** và **quy tắc của domain**.

Tương tự, `new Set([Money.vnd(1), Money.vnd(1)])` có thể chứa **hai phần tử**, vì Set với object dùng quy tắc so sánh tham chiếu. Nếu cần tập hợp VO duy nhất theo giá trị, hãy dùng một value-key đã chuẩn hóa, thư viện collection có equality tùy chỉnh hoặc cấu trúc map phù hợp; đừng giả định `Set` tự gọi `Money.equals()`.

### 4.4. Thao tác trên VO tạo giá trị mới

```ts
const unitPrice = Money.vnd(150_000);
const feeForTwo = unitPrice.multiply(2);
const discount = Money.vnd(-20_000);
const finalFee = feeForTwo.add(discount);

console.log(unitPrice.minorUnits); // 150000: không đổi
console.log(feeForTwo.minorUnits);  // 300000
console.log(finalFee.minorUnits);   // 280000
```

Nếu hệ thống tính giá có giảm giá, quy tắc áp dụng giảm giá, giới hạn giảm và điều kiện đủ điều kiện có thể nằm trong entity/domain service. `Money` chỉ chịu trách nhiệm **toán học và bất biến của loại tiền**, không tự quyết định mức giảm hợp lệ của một khóa học.

> Lưu ý số học: `Number.isSafeInteger` ngăn các giá trị vượt phạm vi số nguyên có thể biểu diễn chính xác. Với tiền tệ có phần lẻ hoặc bài toán cần độ chính xác rất lớn, có thể dùng decimal library hay `bigint` kèm chính sách đơn vị, serialization và giới hạn rõ ràng. Không cộng hai số floating-point theo đơn vị đô la rồi giả định luôn chính xác.

## 5. ID của entity cũng có thể là Value Object

Đây là điểm dễ gây nhầm: **có chữ “ID” không đồng nghĩa bản thân kiểu đó là Entity**.

Mã `enr-100` là một giá trị. Hai object cùng bao bọc chuỗi `enr-100` là hai giá trị tương đương; chúng không có vòng đời riêng. **Enrollment được định danh bởi ID đó**, chứ VO `EnrollmentId` không trở thành một entity độc lập.

```ts
// domain/EnrollmentId.ts
export class InvalidEnrollmentId extends Error {}

export class EnrollmentId {
  private constructor(readonly value: string) {
    Object.freeze(this);
  }

  static of(raw: string): EnrollmentId {
    const normalized = raw.trim();

    if (!/^enr-[a-z0-9-]+$/.test(normalized)) {
      throw new InvalidEnrollmentId("INVALID_ENROLLMENT_ID");
    }
    return new EnrollmentId(normalized);
  }

  equals(other: EnrollmentId): boolean {
    return this.value === other.value;
  }
}
```

`EnrollmentId.of()` đưa cách chuẩn hóa và kiểm tra định dạng vào một nơi. Khi đi qua HTTP, DB hoặc use case, không phải rải kiểm tra regex trên nhiều adapter. Quy tắc `enr-...` chỉ là **quy ước của ví dụ**, không phải định dạng bắt buộc của Clean Architecture.

```ts
const idA = EnrollmentId.of(" enr-100 ");
const idB = EnrollmentId.of("enr-100");
const idC = EnrollmentId.of("enr-101");

console.log(idA.equals(idB)); // true
console.log(idA.equals(idC)); // false
console.log(idA === idB);     // false: tham chiếu khác
```

Nếu danh tính chỉ duy nhất trong phạm vi **tenant**, **organization** hoặc **aggregate**, phương thức so sánh identity phải phản ánh phạm vi đó. Chẳng hạn `EnrollmentId("enr-100")` của hai tenant có thể là hai entity khác nhau nếu ID chỉ duy nhất trong từng tenant; khi đó cần so sánh cặp `(tenantId, enrollmentId)` hoặc dùng identity toàn cục. Không chọn tiêu chí so sánh tùy tiện chỉ vì database đang có một cột `id`.

## 6. Xây dựng Entity: Enrollment giữ danh tính qua thay đổi trạng thái

Một lượt đăng ký bắt đầu là `ACTIVE`, sau đó học viên có thể hủy thành `CANCELLED`. Khi trạng thái đổi, hệ thống vẫn cần biết đó là **lượt đăng ký `enr-100` cũ**, để truy xuất lịch sử, phân quyền, hoàn tiền hoặc đối soát.

### 6.1. Entity có identity và hành vi nghiệp vụ

```ts
// domain/Enrollment.ts
import { EnrollmentId } from "./EnrollmentId";
import { Money } from "./Money";

export type EnrollmentStatus = "ACTIVE" | "CANCELLED";

export class EnrollmentViolation extends Error {}

export class Enrollment {
  private constructor(
    readonly id: EnrollmentId,
    readonly learnerId: string,
    readonly courseId: string,
    readonly fee: Money,
    private currentStatus: EnrollmentStatus
  ) {}

  static register(
    id: EnrollmentId,
    learnerId: string,
    courseId: string,
    fee: Money
  ): Enrollment {
    Enrollment.validateFields(learnerId, courseId, fee);
    return new Enrollment(id, learnerId.trim(), courseId.trim(), fee, "ACTIVE");
  }

  // Dùng khi ánh xạ dữ liệu đã được lưu; vẫn phải kiểm tra bất biến.
  static reconstitute(
    id: EnrollmentId,
    learnerId: string,
    courseId: string,
    fee: Money,
    status: EnrollmentStatus
  ): Enrollment {
    Enrollment.validateFields(learnerId, courseId, fee);
    if (status !== "ACTIVE" && status !== "CANCELLED") {
      throw new EnrollmentViolation("INVALID_STATUS");
    }
    return new Enrollment(id, learnerId.trim(), courseId.trim(), fee, status);
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  cancel(): void {
    if (this.currentStatus !== "ACTIVE") {
      throw new EnrollmentViolation("ENROLLMENT_NOT_ACTIVE");
    }
    this.currentStatus = "CANCELLED";
  }

  hasSameIdentity(other: Enrollment): boolean {
    return this.id.equals(other.id);
  }

  private static validateFields(
    learnerId: string,
    courseId: string,
    fee: Money
  ): void {
    if (!learnerId.trim() || !courseId.trim()) {
      throw new EnrollmentViolation("MISSING_OWNER_OR_COURSE");
    }
    if (fee.currency !== "VND" || fee.minorUnits < 0) {
      throw new EnrollmentViolation("INVALID_COURSE_FEE");
    }
  }
}
```

Ở đây:

- `id` là danh tính **không đổi** của entity, có kiểu `EnrollmentId` (VO).
- `fee` là thuộc tính kiểu `Money` (VO) với bất biến phù hợp học phí.
- `currentStatus` thay đổi qua hành vi `cancel()` có kiểm tra điều kiện.
- `hasSameIdentity()` so sánh identity của entity, **không so sánh toàn bộ field**.
- `reconstitute()` được dùng khi tái tạo entity từ persistence; kiểm tra dữ liệu để không đưa trạng thái vô nghĩa vào domain.

Ví dụ đơn giản hóa chưa đưa vào chính sách “chỉ hủy trước ngày khai giảng”, vì việc đó cần dữ liệu thời gian hoặc policy bổ sung; không nên tự nghĩ rằng entity có thể biết thời điểm hiện tại mà không có input phù hợp.

### 6.2. Hai trạng thái khác nhau vẫn là cùng một entity

```ts
const id = EnrollmentId.of("enr-100");

const now = Enrollment.register(
  id,
  "learner-42",
  "course-clean-101",
  Money.vnd(150_000)
);
now.cancel();

const snapshotBeforeCancellation = Enrollment.reconstitute(
  EnrollmentId.of("enr-100"),
  "learner-42",
  "course-clean-101",
  Money.vnd(150_000),
  "ACTIVE"
);

console.log(now.status);                    // CANCELLED
console.log(snapshotBeforeCancellation.status); // ACTIVE
console.log(now.hasSameIdentity(snapshotBeforeCancellation)); // true
console.log(now === snapshotBeforeCancellation);             // false
```

Hai object ở hai thời điểm cùng đại diện cho lượt đăng ký `enr-100`, nhưng **trạng thái không đồng nhất**. Việc `hasSameIdentity()` trả `true` không có nghĩa chúng có thể thay thế nhau khi ghi DB. Trong hệ thống có cập nhật đồng thời, cần version/optimistic locking hoặc cơ chế nhất quán phù hợp để tránh bản snapshot cũ ghi đè trạng thái mới.

### 6.3. Hai entity có thuộc tính giống nhau vẫn có thể khác danh tính

```ts
const firstEnrollment = Enrollment.register(
  EnrollmentId.of("enr-100"),
  "learner-42",
  "course-clean-101",
  Money.vnd(150_000)
);

const secondEnrollment = Enrollment.register(
  EnrollmentId.of("enr-101"),
  "learner-42",
  "course-clean-101",
  Money.vnd(150_000)
);

console.log(firstEnrollment.hasSameIdentity(secondEnrollment)); // false
console.log(firstEnrollment.fee.equals(secondEnrollment.fee));   // true
```

Hai lượt này có **cùng giá trị học phí** nhưng không cùng identity. Nếu chính sách hệ thống cấm hai đăng ký hoạt động của cùng học viên cho cùng khóa học, repository/use case phải bảo đảm ràng buộc ấy. **Quy tắc uniqueness của một quan hệ không nên bị nhầm với cách so sánh identity của entity.**

## 7. Sự liên tục của Entity khác với tính bất biến của Value Object

### 7.1. Entity thay đổi trạng thái nhưng không đổi danh tính

```mermaid
stateDiagram-v2
  [*] --> ACTIVE : đăng ký
  ACTIVE --> CANCELLED : hủy
  CANCELLED --> ACTIVE : đăng ký lại nếu chính sách cho phép
```

Ở đây `Enrollment` giữ nguyên `EnrollmentId` khi chuyển trạng thái; hành vi **đăng ký lại** cần được thiết kế thêm nếu nghiệp vụ cho phép. Nếu sản phẩm muốn “hủy xong tạo lượt đăng ký mới với ID mới”, đó là **một lựa chọn mô hình khác**, không được suy ra chỉ từ tên trạng thái.

### 7.2. Value Object được thay thế khi giá trị đổi

Giả sử sau khi thay đổi chính sách giá, một khóa học có học phí mới:

```ts
const oldFee = Money.vnd(150_000);
const newFee = Money.vnd(180_000);

console.log(oldFee.equals(newFee)); // false
console.log(oldFee.minorUnits);      // 150000, không bị sửa
```

Có thể thay thuộc tính `fee` của entity `Course` bằng **một VO mới** thông qua hành vi nghiệp vụ hợp lệ, trong khi identity của Course giữ nguyên. Việc hai entity tham chiếu cùng một VO bất biến không gây lỗi “một nơi sửa làm nơi khác đổi” như shared mutable state.

Ví dụ một entity Course có thể đặt phương thức `changeFee(newFee: Money)` và kiểm tra quy tắc giá tại đó. Không cần gọi `oldFee.setAmount(180000)` vì một setter như vậy làm mất ý nghĩa của **bất biến giá trị**.

### 7.3. Bất biến có nhiều mức

| Bất biến | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Bất biến của VO** | Giá trị tự nó luôn hợp lệ sau khi tạo | `Money` có số nguyên an toàn, currency hỗ trợ |
| **Bất biến của entity** | Trạng thái và chuyển trạng thái của entity phải hợp lệ | Chỉ hủy khi `ACTIVE` |
| **Bất biến của aggregate** | Điều kiện phải đúng qua nhiều thành phần trong một phạm vi nhất quán | Một khóa không có nhiều đăng ký ACTIVE hơn capacity |
| **Ràng buộc của persistence** | DB hỗ trợ tính toàn vẹn kỹ thuật | Unique/index/foreign key/transaction |
| **Ranh giới giao tiếp** | DTO chuyển đổi và validate dữ liệu không tin cậy | HTTP payload không tự tạo `Money` tùy ý |

Một VO hợp lệ **không tự đảm bảo tất cả quy tắc của aggregate**. Ví dụ `Money.vnd(-5000)` có thể hợp lệ cho khoản điều chỉnh, nhưng entity `Course` có thể từ chối học phí âm. Đặt quy tắc đúng chủ sở hữu giúp tránh một VO trở thành “kho chứa” các chính sách không liên quan.

## 8. Cách chọn Entity hay Value Object trong thực tế

### 8.1. Chuỗi câu hỏi quyết định

```mermaid
flowchart TD
  Start["Xác định một khái niệm nghiệp vụ"]
  Question1{"Có cần theo dõi cùng đối tượng qua thời gian?"}
  Entity["Nghiêng về Entity"]
  Question2{"Hai bản sao cùng giá trị có thể hoán đổi?"}
  Value["Nghiêng về Value Object"]
  Examine["Tìm thêm quy tắc: ai sở hữu, vòng đời, uniqueness"]
  Start --> Question1
  Question1 -->|"Có"| Entity
  Question1 -->|"Không"| Question2
  Question2 -->|"Có"| Value
  Question2 -->|"Chưa rõ"| Examine
  Examine --> Question1
```

Đây là **công cụ đặt câu hỏi**, không phải thuật toán tự động. Một khái niệm có thể được mô hình hóa khác nhau tùy **bounded context** hoặc nghiệp vụ:

- **EmailAddress** là VO trong hồ sơ học viên nếu chỉ cần địa chỉ email chuẩn hóa để liên hệ. Nếu hệ thống quản lý nhiều địa chỉ với trạng thái xác minh, lịch sử thay đổi và quyền sở hữu riêng, bản ghi “địa chỉ email trong sổ liên lạc” có thể là entity, còn nội dung email vẫn là VO.
- **PostalAddress** thường là VO ở địa chỉ giao hàng trên đơn hàng; nhưng “địa chỉ lưu trong danh bạ” có thể có identity riêng, nhãn, thứ tự ưu tiên và vòng đời.
- **OrderLine** đôi khi là VO thuộc Order nếu chỉ mô tả sản phẩm/số lượng/đơn giá và được thay trọn; đôi khi là entity con khi mỗi dòng có ID và lịch sử điều chỉnh/hoàn trả riêng.
- **SeatNumber** là VO mô tả vị trí; **Reservation** là entity ghi nhận ai đang giữ ghế nào. Hai vé có cùng số ghế trong những suất chiếu khác nhau chưa chắc xung đột: **phạm vi** luôn quan trọng.

### 8.2. Dấu hiệu nên dùng Value Object

- Giá trị được mô tả đầy đủ bằng các thuộc tính của nó.
- Hai bản sao tương đương có thể hoán đổi mà không đổi ý nghĩa nghiệp vụ.
- Không cần theo dõi lịch sử độc lập cho từng bản sao.
- Có invariant/phép toán riêng: cộng tiền, so sánh khoảng thời gian, kiểm tra mã định danh, chuyển đơn vị.
- Bất biến và tạo mới dễ hơn thay đổi tại chỗ.
- Có thể tạo ở nhiều nơi mà không cần repository riêng chỉ để “lấy object này theo ID”.

### 8.3. Dấu hiệu nên dùng Entity

- Nghiệp vụ quan tâm “cùng đối tượng” ngay cả khi trường mô tả thay đổi.
- Có trạng thái và vòng đời: tạo, kích hoạt, khóa, hủy, khôi phục.
- Có hành động gắn với identity: hủy đúng enrollment, cập nhật đúng khóa học, phân quyền trên đối tượng.
- Cần truy vết lịch sử, event, version hoặc liên kết tới object ổn định.
- Hai đối tượng có dữ liệu giống nhau vẫn có thể tồn tại độc lập và được phân biệt có chủ đích.

### 8.4. Danh tính tự nhiên và danh tính được cấp

Entity có thể dùng:

- **Natural identity:** mã nghiệp vụ vốn có ý nghĩa, ví dụ mã học viên trong phạm vi tổ chức.
- **Surrogate identity:** UUID/ULID/sequence được cấp khi tạo entity.
- **Composite identity:** cặp `(tenantId, enrollmentId)` hoặc `(courseId, seatNumber)` khi domain cần phạm vi đó.

**Chọn identity theo ngữ nghĩa miền và quy tắc duy nhất**, sau đó quyết định cách lưu. Việc ID có được phát bởi DB hay không là chi tiết hạ tầng; domain không cần import SQL driver. Nếu ID được tạo trước khi lưu, use case có thể nhận `IdGenerator` port. Nếu ID chỉ có sau insert, application cần một hợp đồng trả ID phù hợp, vẫn không làm lộ driver.

## 9. Equality không đồng nghĩa với kiểm tra “trạng thái bằng nhau”

Một số lỗi xảy ra vì dùng sai loại so sánh.

| Câu hỏi | Kiểu so sánh cần | Ví dụ |
| --- | --- | --- |
| Hai số tiền có cùng giá trị? | **VO value equality** | `Money.vnd(100).equals(Money.vnd(100))` |
| Hai entity là cùng lượt đăng ký? | **Entity identity equality** | So sánh `EnrollmentId` |
| Hai bản ghi của cùng entity có cùng dữ liệu? | **State/snapshot comparison** tách biệt | So sánh `status`, fee, version, updatedAt |
| Có bản ghi ACTIVE trùng học viên/khóa? | **Business uniqueness constraint** | Quy tắc và transaction/unique index |
| Hai object là cùng tham chiếu RAM? | **Reference identity** của ngôn ngữ | `a === b` trong JS |
| Hai sự kiện có cùng ID để xử lý lặp? | **Event identity/idempotency key** | Định danh sự kiện hoặc command, không phải VO equality của payload |

Một entity có thể có phương thức `hasSameIdentity()`, một phương thức so sánh snapshot riêng, và logic kiểm tra uniqueness trong repository. **Đừng dùng một hàm `equals()` duy nhất cho mọi ý nghĩa “bằng nhau”.**

Ví dụ trong ứng dụng đặt hàng, hai yêu cầu có cùng dữ liệu sản phẩm và số lượng **không nhất thiết** là cùng Order; ngược lại, một Order đổi trạng thái từ `PENDING` sang `SHIPPED` vẫn là cùng entity nếu identity giữ nguyên. Nếu muốn xử lý retry, hãy thiết kế **idempotency** riêng, đừng dùng value equality của toàn bộ payload làm identity một cách tùy tiện.

## 10. Đưa Entity và Value Object qua các ranh giới Clean Architecture

### 10.1. Domain sở hữu ý nghĩa, adapter sở hữu format

```mermaid
flowchart TB
    Domain["Domain: Enrollment Entity, EnrollmentId VO, Money VO"]
    Application["Application: CancelEnrollment, EnrollmentRepository port"]
    Http["HTTP Adapter: parse command / present result"]
    Sql["SQL Adapter: map rows / call database"]
    Root["Composition Root: inject implementations"]

    Application -->|"import"| Domain
    Http -->|"import"| Application
    Sql -->|"import"| Application
    Sql -->|"import"| Domain
    Root --> Application
    Root --> Http
    Root --> Sql
```

Mũi tên là **phụ thuộc mã nguồn**. Domain không import HTTP request, ORM model, SQL row hay DI framework. Một `EnrollmentId` VO được tạo từ một string nhưng chính VO chứa validation/normalization; `Money` được tái tạo từ các cột lưu trữ mà không mang theo ORM state.

### 10.2. Use case làm việc với Entity và VO, không biết SQL class

```ts
// application/CancelEnrollment.ts
import { Enrollment } from "../domain/Enrollment";
import { EnrollmentId } from "../domain/EnrollmentId";

export interface EnrollmentRepository {
  findById(id: EnrollmentId): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}

export type CancelEnrollmentCommand = Readonly<{
  enrollmentId: string;
  authenticatedLearnerId: string;
}>;

export class CancelEnrollment {
  constructor(private readonly enrollments: EnrollmentRepository) {}

  async execute(command: CancelEnrollmentCommand): Promise<void> {
    const id = EnrollmentId.of(command.enrollmentId);
    const enrollment = await this.enrollments.findById(id);

    if (!enrollment) throw new Error("ENROLLMENT_NOT_FOUND");
    if (enrollment.learnerId !== command.authenticatedLearnerId) {
      throw new Error("ENROLLMENT_FORBIDDEN");
    }

    enrollment.cancel();
    await this.enrollments.save(enrollment);
  }
}
```

**Identity từ request phải được validate** trước khi tra cứu. Tên `authenticatedLearnerId` biểu diễn thông tin đã xác thực tại inbound adapter; use case vẫn phải kiểm tra học viên đó có sở hữu enrollment hay không.

Use case phụ thuộc `EnrollmentRepository` **port**; SQL adapter cung cấp implementation ở lớp ngoài. Tại composition root, ứng dụng chọn `new SqlEnrollmentRepository(db)` rồi inject vào `CancelEnrollment`. Việc thay database không làm thay đổi định nghĩa equality của Money hoặc identity của Enrollment.

### 10.3. Mapping từ SQL row

Một schema lưu trữ đơn giản:

```text
enrollments
-----------
id          TEXT
learner_id  TEXT
course_id   TEXT
fee_vnd     BIGINT
status      TEXT
version     INTEGER
```

Tại outbound SQL adapter, một phương thức tái tạo entity có thể là:

```ts
// adapters/persistence/mapEnrollmentRow.ts
type EnrollmentRow = {
  id: string;
  learner_id: string;
  course_id: string;
  fee_vnd: string; // driver có thể trả BIGINT dạng string
  status: "ACTIVE" | "CANCELLED";
  version: number;
};

function mapEnrollmentRow(row: EnrollmentRow): Enrollment {
  const feeVnd = Number(row.fee_vnd);

  if (!Number.isSafeInteger(feeVnd)) {
    throw new Error("FEE_OUT_OF_SAFE_INTEGER_RANGE");
  }

  return Enrollment.reconstitute(
    EnrollmentId.of(row.id),
    row.learner_id,
    row.course_id,
    Money.vnd(feeVnd),
    row.status
  );
}
```

Đây là **mã minh họa**, không phải API của một SQL driver cụ thể. Số tiền `BIGINT` lớn hơn phạm vi số nguyên an toàn cần loại biểu diễn khác (`bigint`/decimal) và hợp đồng chuyển đổi phù hợp, không ép sang `number` rồi bỏ qua mất độ chính xác.

Adapter cũng cần bảo đảm **version/concurrency** khi ghi entity thay đổi, vì hai bản snapshot cùng ID có thể chứa trạng thái khác nhau. Việc so sánh ID chỉ xác nhận cùng thực thể, **không ngăn** cập nhật mất dữ liệu.

### 10.4. HTTP DTO và domain model không cùng vòng đời

Một request có thể chỉ mang:

```json
{
  "enrollment_id": "enr-100"
}
```

HTTP controller trích chuỗi, kiểm tra payload và lấy learner ID từ phiên xác thực. Application tạo `EnrollmentId`, repository tải entity có `Money` từ storage. Response có thể là:

```json
{
  "enrollment_id": "enr-100",
  "status": "CANCELLED",
  "fee_vnd": 150000
}
```

Response JSON chỉ là **biểu diễn công khai**, không phải entity sống hay VO có hành vi. Controller/presenter chịu trách nhiệm format; domain không biết `enrollment_id`, HTTP status code hay cách serialize.

## 11. Những bẫy kỹ thuật và mô hình thường gặp

### 11.1. Dùng object reference equality thay cho value equality

```ts
const feeA = Money.vnd(150_000);
const feeB = Money.vnd(150_000);

// Sai nếu muốn so sánh giá trị nghiệp vụ:
if (feeA === feeB) {
  // Không chạy khi hai instance khác nhau.
}

// Đúng theo hợp đồng Money:
if (feeA.equals(feeB)) {
  // Hai giá trị có cùng minorUnits và currency.
}
```

Tương tự, tránh dùng `JSON.stringify(a) === JSON.stringify(b)` làm cơ chế equality tổng quát: thứ tự thuộc tính, kiểu Date, số học, field kỹ thuật hoặc canonicalization có thể khiến kết quả không phản ánh domain.

### 11.2. VO thay đổi ngầm qua tham chiếu lồng nhau

```ts
// Ví dụ VO thiếu bất biến:
class BadTimeWindow {
  constructor(readonly from: Date) {}
}

const date = new Date("2026-12-01T00:00:00.000Z");
const window = new BadTimeWindow(date);
date.setUTCFullYear(2030); // window.from cũng thay đổi theo!
```

Với các dữ liệu mutable như `Date` hoặc array/object, hãy **sao chép phòng vệ** ở constructor và getter, hoặc lưu giá trị nguyên thủy bất biến như ISO string/timestamp được kiểm tra đúng ngữ nghĩa. `readonly from: Date` chỉ ngăn gán lại property, không ngăn gọi `from.setUTCFullYear(...).`

### 11.3. Dùng entity cho mọi danh từ

Tạo `MoneyEntity`, `PhoneNumberEntity` hoặc `EmailEntity` chỉ vì những giá trị đó được lưu trong bảng dễ làm domain chứa identity và repository giả tạo. Hãy hỏi: nghiệp vụ có cần theo dõi **một bản thể độc lập** của giá trị ấy hay chỉ cần biết **nội dung** của nó?

Một bảng `phone_numbers` có auto-increment ID chưa chứng minh “số điện thoại” là entity. Tuy nhiên, **sổ địa chỉ số điện thoại có lịch sử xác minh** có thể là entity trong ngữ cảnh riêng. Mô hình hóa theo nghiệp vụ, không theo schema sẵn có.

### 11.4. Dùng VO nhưng không kiểm tra invariants

Một class chỉ bọc `string` không tự có giá trị nếu bất kỳ chuỗi nào cũng được chấp nhận và toàn hệ thống vẫn kiểm tra regex rải rác. VO nên đóng gói normalization, validation hoặc hành vi có ý nghĩa: `EnrollmentId.of()`, `Money.add()`, `Money.equals()`.

Tuy nhiên, tránh nhồi quy tắc của nhiều bounded context vào cùng một VO: cách chuẩn hóa email, số điện thoại hay tên người dùng có thể khác nhau theo miền. Không tự động lowercase toàn bộ địa chỉ email hoặc xóa dấu nếu chưa hiểu yêu cầu domain.

### 11.5. Dựa vào ID của ORM để tạo ngữ nghĩa sai

- Một object `Money` được lưu ở bảng phụ có khóa `money_id` không vì thế cần được truy vấn như entity domain.
- Một `Enrollment` vừa tạo chưa có DB-generated ID vẫn là entity về mặt khái niệm nếu cần danh tính tồn tại lâu dài; cách cấp ID cần được thiết kế rõ.
- Không dùng memory reference của ORM proxy làm identity nghiệp vụ. Entity được tải từ session khác có thể là object khác nhưng vẫn cùng ID.
- Không so sánh entity bằng mọi thuộc tính do ORM sinh (timestamp, lazy collection, cache metadata), vì status thay đổi không đổi identity.

### 11.6. Trộn uniqueness và identity

Ví dụ: hệ thống quy định một học viên chỉ được có một enrollment `ACTIVE` cho mỗi khóa. Khi hai lệnh tạo đồng thời đến, việc kiểm tra `findByLearnerAndCourse()` rồi `save()` tách rời có thể gây race. Hệ thống cần transaction/locking/unique constraint thích hợp.

**Uniqueness của cặp learner/course** là một business constraint; **identity của enrollment** là khái niệm riêng. Nếu mô hình chọn `(learnerId, courseId)` làm composite identity, cần nhất quán với quyết định về hủy/đăng ký lại. Không tự chọn mã `enr-100` hoặc composite ID mà không xét lifecycle.

## 12. Kiểm thử Value Object và Entity khác nhau thế nào?

### 12.1. Unit test của Money: equality, invariant, phép toán

```ts
import { strict as assert } from "node:assert";
import { Money, InvalidMoney } from "../domain/Money";

const fee = Money.vnd(150_000);
const equivalent = Money.vnd(150_000);
const different = Money.vnd(180_000);

assert.equal(fee.equals(equivalent), true);
assert.equal(fee.equals(different), false);
assert.equal(fee.equals(Money.ofMinorUnits(150_000, "USD")), false);

const total = fee.multiply(2).add(Money.vnd(-20_000));
assert.equal(total.minorUnits, 280_000);
assert.equal(fee.minorUnits, 150_000); // Không thay đổi value cũ.

assert.throws(() => Money.vnd(Number.MAX_SAFE_INTEGER + 1), InvalidMoney);
assert.throws(() => fee.add(Money.ofMinorUnits(1, "USD")), InvalidMoney);
```

Các test này không cần HTTP server, database hay ORM; logic VO có thể được kiểm tra độc lập.

### 12.2. Unit test của Enrollment: identity và state transition

```ts
import { strict as assert } from "node:assert";
import { Enrollment } from "../domain/Enrollment";
import { EnrollmentId } from "../domain/EnrollmentId";
import { Money } from "../domain/Money";

const current = Enrollment.register(
  EnrollmentId.of("enr-100"),
  "learner-42",
  "course-clean-101",
  Money.vnd(150_000)
);

const sameIdentity = Enrollment.reconstitute(
  EnrollmentId.of("enr-100"),
  "learner-42",
  "course-clean-101",
  Money.vnd(150_000),
  "CANCELLED"
);

const another = Enrollment.register(
  EnrollmentId.of("enr-101"),
  "learner-42",
  "course-clean-101",
  Money.vnd(150_000)
);

assert.equal(current.hasSameIdentity(sameIdentity), true);
assert.equal(current.hasSameIdentity(another), false);
assert.equal(current.status, "ACTIVE");

current.cancel();
assert.equal(current.status, "CANCELLED");
assert.throws(() => current.cancel());
```

Các test chứng minh **danh tính không đổi khi trạng thái đổi**, và hai entity khác ID không trở thành cùng entity chỉ vì cùng dữ liệu khác.

### 12.3. Integration/contract tests với adapter

| Kiểm thử | Mục đích |
| --- | --- |
| Lưu rồi tải entity bằng cùng ID | Tái tạo identity đúng, không phụ thuộc reference của ORM |
| Tái tạo `Money` từ đơn vị nhỏ nhất/currency | Không mất đơn vị, không mất độ chính xác |
| Ghi trạng thái `ACTIVE → CANCELLED` | Giữ ID và bảo đảm chuyển trạng thái đúng |
| Hai bản snapshot cùng ID cập nhật đồng thời | Phát hiện lost update qua version/concurrency policy |
| Row lưu có số tiền không hợp lệ | Mapper/domain từ chối, không sinh VO sai invariant |
| Vi phạm uniqueness học viên/khóa | Ràng buộc riêng được DB/use case bảo vệ |

**Lưu ý:** Equality test của VO không kiểm chứng DB mapping, và entity test không chứng minh ràng buộc đồng thời của storage. Mỗi loại test nên bảo vệ một nghĩa vụ khác nhau.

## 13. Một số quyết định thiết kế nâng cao

### 13.1. VO có cần “toàn cục” giữa nhiều bounded context?

Không bắt buộc. `Money` trong billing và trong catalog có thể cùng biểu diễn số tiền/đơn vị nhưng **chính sách làm tròn, thuế, âm/dương, quy đổi** khác nhau. Có thể dùng một primitive VO chung khi ngữ nghĩa hoàn toàn trùng và ổn định; nếu không, giữ kiểu miền riêng hoặc adapter chuyển đổi rõ ràng.

### 13.2. Có nên dùng record/data class của ngôn ngữ?

Record của C#, Kotlin data class, Java record hoặc một object literal đóng băng có thể giúp xây VO vì hỗ trợ hoặc thuận tiện cho equality và bất biến. Nhưng **cú pháp không thay thế modeling**: cần định nghĩa đúng thành phần giá trị nào ảnh hưởng equality, chuẩn hóa, invariant và cách xử lý dữ liệu lồng nhau.

TypeScript class không tự có value equality; phải hiện thực `equals()` (hoặc dùng cơ chế thư viện/structural value phù hợp). Đừng chỉ dựa vào `interface` hoặc `type` rồi giả định object runtime tự bất biến.

### 13.3. Khi nào Entity không nên tự sửa trạng thái tại chỗ?

Một số miền dùng immutable entity snapshots hoặc event sourcing. Entity có thể trả object/trạng thái mới thay vì mutate in-place, **nhưng vẫn là Entity nếu danh tính của nó được duy trì** và nghiệp vụ theo dõi cùng đối tượng qua thời gian. Immutability của implementation không tự biến entity thành VO.

### 13.4. Entity, Aggregate và Domain Event

Entity có identity riêng nhưng thường được quản lý trong **aggregate boundary**. Một entity con có thể có ID chỉ duy nhất trong aggregate; bên ngoài nên truy cập qua aggregate root để giữ bất biến.

Khi entity thay trạng thái, domain event như `EnrollmentCancelled` có thể mang `EnrollmentId` và dữ liệu liên quan. Sự kiện là một **sự thật đã xảy ra**, có thể được biểu diễn bằng dữ liệu bất biến; nhưng event identity, idempotency và thời điểm vẫn phải được thiết kế đúng ngữ nghĩa. Những thành phần này không làm đổi tiêu chí phân biệt VO và Entity.

## 14. Bài tập thực hành

### Bài 1 — Phân loại theo ý nghĩa miền

Hãy phân loại các khái niệm sau và giải thích ngắn gọn tiêu chí:

1. `Price(150000, VND)` trên một dòng hóa đơn.
2. Một người học có mã tài khoản, tên và trạng thái bị khóa.
3. Khoảng thời gian học từ ngày A đến ngày B.
4. Một coupon code dùng nhiều lần, có tổng số lượt sử dụng và ngày hết hạn.
5. Một mục địa chỉ trong “sổ địa chỉ” được gắn nhãn “Nhà” với lịch sử chỉnh sửa.
6. Mã `EnrollmentId("enr-100")`.

Gợi ý: 1 và 3 thường là VO; 2 là entity; 4 phụ thuộc việc nghiệp vụ theo dõi từng coupon hay chỉ mã giảm giá; 5 thường là entity trong sổ địa chỉ; 6 là VO đại diện **giá trị identity**.

### Bài 2 — Viết value equality

Viết `Percentage` VO có giá trị từ 0 đến 100 (tùy quy tắc cho phép số thập phân), bất biến và `equals()`. Giải thích vì sao so sánh `Percentage.of(10) === Percentage.of(10)` không biểu diễn value equality trong JavaScript.

### Bài 3 — Kiểm tra vòng đời

Một enrollment `enr-100` được hủy rồi hoàn tác hủy. Những thông tin nào có thể đổi, thông tin nào vẫn xác định “cùng enrollment”? Nếu hệ thống lại quyết định mỗi lần đăng ký sau khi hủy là **một lượt đăng ký mới**, cần điều chỉnh identity và state machine ra sao?

### Bài 4 — Bảo vệ bất biến VO chứa dữ liệu mutable

Thiết kế `DateRange` từ hai đối tượng `Date`. Chỉ ra vì sao `readonly start: Date` không ngăn giá trị đổi và đề xuất cơ chế sao chép phòng vệ/giá trị UTC chuẩn hóa. Viết test sửa input `Date` sau khi tạo VO mà VO vẫn giữ nguyên.

### Bài 5 — Chuyển đổi qua boundary

HTTP nhận `fee_vnd` dạng số, database lưu `fee_vnd BIGINT`. Hãy nêu lớp nào validate shape request, lớp nào tạo `Money`, lớp nào chuyển sang cột SQL, và cách xử lý nếu số tiền vượt phạm vi `Number.isSafeInteger`. Vì sao không nên đưa ORM entity thẳng vào use case?

### Bài 6 — Kiểm tra uniqueness khác identity

Một hệ thống ngăn hai enrollment ACTIVE của cùng học viên trên cùng khóa. Hãy thiết kế cách phòng race condition khi có hai request đồng thời. Giải thích vì sao việc thêm một `equals()` so sánh `learnerId`/`courseId` trên entity **không đủ** để đảm bảo uniqueness của database.

### Câu hỏi tự kiểm tra

- **Hai VO cùng giá trị nhưng khác tham chiếu là bằng nhau về domain?** Có, nếu chúng có cùng mọi thành phần giá trị liên quan theo quy tắc equality.
- **Entity đổi trạng thái có thành entity khác không?** Không, nếu identity nghiệp vụ được giữ nguyên.
- **Entity có thể chứa VO không?** Có; đó là cách phổ biến để biểu diễn thuộc tính giàu ý nghĩa và invariant.
- **ID của entity là Value Object có mâu thuẫn không?** Không; object bao bọc giá trị ID có value equality, còn entity được theo dõi bằng identity ấy.
- **Entity có bắt buộc mutable không?** Không; entity có thể được mô hình hóa bằng immutable snapshots mà vẫn có identity liên tục.
- **Bảng có `id` có chứng minh model là entity không?** Không; khóa kỹ thuật không tự tạo identity có ý nghĩa nghiệp vụ.
- **`Object.freeze` có đủ cho VO chứa array/Date không?** Không; cần phòng vệ trước mutation của dữ liệu lồng nhau.
- **So sánh cùng ID đã đảm bảo không mất dữ liệu khi update đồng thời?** Không; vẫn cần version/concurrency strategy.

## 15. Checklist khi review domain model

1. **Khái niệm được phân biệt bằng nội dung hay danh tính?** Hỏi liệu hai bản sao cùng giá trị có thể thay thế nhau.
2. **Đã xác định phạm vi identity chưa?** Global, tenant hay aggregate? ID giữ nguyên qua chuyển trạng thái nào?
3. **Value Object có equality đúng ngữ nghĩa không?** Bao gồm mọi field có ý nghĩa như số tiền và currency.
4. **Value Object có invariant và bất biến thực tế không?** Constructor/factory validate và không rò tham chiếu mutable.
5. **Entity có hành vi bảo vệ trạng thái không?** Tránh biến entity thành DTO với setter tùy ý.
6. **Có đang nhầm identity với uniqueness không?** Kiểm tra riêng ràng buộc nghiệp vụ trên thuộc tính và tính nguyên tử.
7. **Có biết object reference khác domain equality không?** Không dùng `===` để thay `equals()` của VO.
8. **Các adapter có giữ domain độc lập framework không?** HTTP/SQL/ORM mapping nằm ngoài, use case phụ thuộc port.
9. **Có test cho cả value equality, identity continuity và persistence concurrency không?** Mỗi nhóm test bảo vệ một nghĩa vụ riêng.
10. **Mô hình có phản ánh đúng vòng đời?** Một khái niệm có thể là VO trong context này nhưng entity trong context khác.

**Kết luận:** **Value Object được nhận diện bởi giá trị**: cùng thành phần giá trị thì tương đương, nên thường được thiết kế bất biến và thay thế bằng giá trị mới. **Entity được nhận diện bởi danh tính**: thuộc tính, trạng thái và thậm chí cách lưu có thể đổi nhưng nghiệp vụ vẫn theo dõi cùng đối tượng. Trong Clean Architecture, việc mô hình hóa rõ hai khái niệm này giúp domain giữ các quy tắc cốt lõi, còn các adapter chịu trách nhiệm chuyển đổi định dạng và chi tiết hạ tầng theo đúng Dependency Rule.
