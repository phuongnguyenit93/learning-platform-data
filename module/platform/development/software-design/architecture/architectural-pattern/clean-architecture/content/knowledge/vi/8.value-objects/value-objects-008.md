# Lựa chọn mức độ sử dụng Value Object theo độ phức tạp thực tế của nghiệp vụ

**Value Object (VO)** biểu diễn một khái niệm miền được nhận diện bằng **giá trị** của nó, thay vì bằng định danh và vòng đời như Entity. Nó thường được thiết kế bất biến, được tạo qua kiểm tra dữ liệu hợp lệ, và có các thao tác hoặc phép so sánh phản ánh ý nghĩa nghiệp vụ.

Nhưng **không phải mọi `string`, `number` hay nhóm thuộc tính đều cần trở thành một class Value Object**. Nếu bọc mọi trường vào một kiểu mới, ta có thể tăng số file, số lớp mapping và chi phí đọc mã mà không giảm lỗi. Ngược lại, các khái niệm như học phí, khoảng thời gian hay định danh dễ bị truyền nhầm có thể gây lỗi nếu chỉ dùng primitive.

Bài thuộc chương **Value Object** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Mục tiêu chung là áp dụng **Dependency Rule** để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework; thiết kế Entity, Use Case, boundary, adapter, composition root và kiểm thử phụ thuộc nhằm làm hệ thống dễ thay đổi.

**Mục tiêu riêng của bài:** biết chọn mức độ mô hình hóa vừa đủ theo rủi ro và độ phức tạp thực tế; không mặc định “càng nhiều Value Object càng sạch”.

## 1. Khi nào một giá trị cần nhiều hơn kiểu primitive?

Xét chữ ký tạo ghi danh trong hệ thống đào tạo:

~~~typescript
function enroll(
  learnerId: string,
  courseId: string,
  tuition: number,
  currency: string
): void {
  // ...
}
~~~

Các primitive này không tự ngăn được những lỗi như:

- Truyền mã khóa học vào vị trí mã học viên, vì đều là `string`.
- Truyền học phí âm, `NaN` hoặc số không nguyên dù nghiệp vụ không chấp nhận.
- Cộng học phí VND với USD như thể hai loại tiền có cùng đơn vị.
- Không rõ `tuition = 1000` nghĩa là 1.000 đơn vị tiền chính hay 1.000 **minor units**.
- Sao chép kiểm tra số tiền và mã khóa học ở nhiều Use Case với quy tắc không thống nhất.

Value Object giúp gom **quy tắc luôn đúng**, **ý nghĩa dữ liệu** và **hành vi hợp lệ** vào một nơi. Tuy nhiên, nếu dữ liệu chỉ phục vụ hiển thị và không có quy tắc miền, việc dùng `string` hoặc `number` vẫn phù hợp.

## 2. Primitive, alias, branded type, Value Object và Entity

| Mức mô hình hóa | Ví dụ | Bảo đảm chính | Chi phí |
| --- | --- | --- | --- |
| **Primitive** | `string`, `number` | Kiểu cơ bản, dễ dùng | Thấp nhất |
| **Type alias / union** | `type Level = "BASIC" \| "ADVANCED"` | Ngôn ngữ miền, tập giá trị ở compile time | Rất thấp |
| **Branded type** | `LearnerId` khác `CourseId` | Giảm trộn lẫn primitive cùng loại khi type-check | Thấp đến vừa |
| **Value Object** | `Money`, `CourseTitle`, `DateRange` | Kiểm tra invariant, hành vi, value equality | Vừa, cần mapping/test |
| **Entity / Aggregate** | `Course`, `Enrollment` | Identity, vòng đời và thay đổi trạng thái có kiểm soát | Theo độ phức tạp miền |

VO không bắt buộc là class: một record bất biến cộng các hàm thuần cũng có thể biểu diễn VO. Ngược lại, một class có một field và getter không tự động đem lại lợi ích nếu không thể hiện quy tắc hoặc tránh được nhầm lẫn.

**So sánh theo giá trị**: hai `Money(1000, "VND")` tạo ở hai thời điểm có thể bằng nhau về miền dù là hai object khác tham chiếu. Trong JavaScript:

~~~typescript
const a = { amount: 1000, currency: "VND" };
const b = { amount: 1000, currency: "VND" };
console.log(a === b); // false, vì khác object reference
~~~

Entity được phân biệt bằng định danh; hai lần ghi danh có cùng thông tin không tự động là cùng một Entity.

## 3. Bốn mức lựa chọn theo nhu cầu

~~~mermaid
flowchart TD
    A["Giá trị cần mô hình hóa"] --> B{"Có quy tắc hay rủi ro<br/>nhầm ngữ nghĩa?"}
    B -- "Hầu như không" --> P["Primitive"]
    B -- "Chỉ cần tên hoặc tập giá trị" --> T["Alias / Union"]
    B -- "Dễ nhầm hai giá trị cùng kiểu" --> BR["Branded type + factory"]
    B -- "Có invariant runtime, hành vi<br/>hoặc equality cần bảo vệ" --> VO["Value Object"]
    BR --> C{"Quy tắc phát triển phức tạp?"}
    C -- "Có" --> VO
    C -- "Chưa" --> BR
~~~

Đây là **khung ra quyết định**, không phải pipeline bắt buộc. Có thể chọn thẳng VO cho tiền tệ, hoặc giữ union type lâu dài cho trạng thái đơn giản.

### Mức 1: primitive cho dữ liệu đơn giản

~~~typescript
type CourseCard = {
  title: string;
  viewCount: number;
};
~~~

Nếu hai trường này chủ yếu để hiển thị và không có invariant miền đáng kể, primitive có thể đủ. Vẫn cần kiểm tra input ở boundary khi dữ liệu đến từ HTTP, database hoặc nguồn không tin cậy.

### Mức 2: alias và literal union

~~~typescript
type EnrollmentStatus = "PENDING" | "ACTIVE" | "CANCELLED";

function statusLabel(status: EnrollmentStatus): string {
  switch (status) {
    case "PENDING": return "Chờ xác nhận";
    case "ACTIVE": return "Đang học";
    case "CANCELLED": return "Đã hủy";
  }
}
~~~

Union type giúp biểu diễn tập trạng thái hợp lệ khi type-check, nhưng dữ liệu JSON ở runtime vẫn phải được parse/validate. `as EnrollmentStatus` không phải kiểm tra dữ liệu.

Alias chỉ đổi tên, không tạo kiểu riêng:

~~~typescript
type LearnerId = string;
type CourseId = string;

const learnerId: LearnerId = "learner-1";
const courseId: CourseId = learnerId; // Hợp lệ trong TypeScript.
~~~

Nếu mã bị truyền nhầm thường xuyên, hãy cân nhắc mức tiếp theo.

### Mức 3: branded ID để giảm truyền nhầm

~~~typescript
// domain/ids.ts
declare const learnerBrand: unique symbol;
declare const courseBrand: unique symbol;

export type LearnerId = string & {
  readonly [learnerBrand]: "LearnerId";
};

export type CourseId = string & {
  readonly [courseBrand]: "CourseId";
};

export function learnerIdFrom(raw: string): LearnerId {
  if (!/^learner-[a-z0-9-]+$/.test(raw)) {
    throw new Error("INVALID_LEARNER_ID");
  }
  return raw as LearnerId;
}

export function courseIdFrom(raw: string): CourseId {
  if (!/^course-[a-z0-9-]+$/.test(raw)) {
    throw new Error("INVALID_COURSE_ID");
  }
  return raw as CourseId;
}

export function enroll(learnerId: LearnerId, courseId: CourseId): void {
  // ...
}

const learner = learnerIdFrom("learner-1");
const course = courseIdFrom("course-1");
enroll(learner, course);
// enroll(course, learner); // TypeScript báo sai kiểu.
~~~

Branding chỉ tác động tới kiểm tra kiểu: tại runtime các ID vẫn là chuỗi. Factory thực hiện kiểm tra cần thiết; ép kiểu tùy ý có thể vượt qua hệ thống type. Nếu ID có nhiều hành vi miền, mới cân nhắc VO đầy đủ.

### Mức 4: Value Object có invariant và hành vi

Khi cần bảo vệ các quy tắc như tiền không âm, phép cộng chỉ cho cùng currency, khoảng thời gian phải có start trước end, VO có thể phù hợp hơn một alias. Chỉ xây dựng những phương thức thật sự cần; không phải VO nào cũng phải có nhiều lớp kế thừa hoặc framework chung.

## 4. Ví dụ Money: khi Value Object thực sự có lợi

Trong nghiệp vụ học phí, số tiền và đơn vị tiền tệ phải đi cùng nhau. Giá trị 500.000 VND không tương đương 500.000 USD. Một VO cho phép tập trung kiểm tra và thao tác.

Ví dụ minh họa dùng **minor units** được lưu dưới dạng số nguyên an toàn, không cho giá trị âm, và chỉ hỗ trợ hai loại tiền. Hệ thống thực cần làm rõ quy tắc quy đổi đơn vị tiền, làm tròn và số chữ số thập phân theo từng currency.

~~~typescript
// domain/Money.ts
export type Currency = "VND" | "USD";

export class Money {
  private constructor(
    readonly minorUnits: number,
    readonly currency: Currency
  ) {
    Object.freeze(this);
  }

  static ofMinorUnits(amount: number, currency: Currency): Money {
    if (!Number.isSafeInteger(amount) || amount < 0) {
      throw new Error("INVALID_MONEY_AMOUNT");
    }
    if (currency !== "VND" && currency !== "USD") {
      throw new Error("UNSUPPORTED_CURRENCY");
    }
    return new Money(amount, currency);
  }

  add(other: Money): Money {
    this.requireSameCurrency(other);
    return Money.ofMinorUnits(
      this.minorUnits + other.minorUnits,
      this.currency
    );
  }

  subtract(other: Money): Money {
    this.requireSameCurrency(other);
    if (other.minorUnits > this.minorUnits) {
      throw new Error("INSUFFICIENT_MONEY");
    }
    return Money.ofMinorUnits(
      this.minorUnits - other.minorUnits,
      this.currency
    );
  }

  equals(other: Money): boolean {
    return this.minorUnits === other.minorUnits &&
      this.currency === other.currency;
  }

  private requireSameCurrency(other: Money): void {
    if (other.currency !== this.currency) {
      throw new Error("CURRENCY_MISMATCH");
    }
  }
}
~~~

Sử dụng:

~~~typescript
const tuition = Money.ofMinorUnits(400_000, "VND");
const materials = Money.ofMinorUnits(50_000, "VND");
const total = tuition.add(materials);

console.log(total.minorUnits);   // 450000
console.log(tuition.minorUnits); // 400000: không bị sửa

const same = Money.ofMinorUnits(450_000, "VND");
console.log(total.equals(same)); // true
console.log(total === same);     // false: hai object khác nhau

// tuition.add(Money.ofMinorUnits(500, "USD"));
// -> CURRENCY_MISMATCH
~~~

**Lợi ích cụ thể**: Use Case không phải kiểm tra currency trước mỗi phép cộng; không chấp nhận số âm hoặc `NaN`; việc tạo giá trị mới không sửa đối tượng đang được nơi khác sử dụng.

**Giới hạn của ví dụ**:

- `number` chỉ biểu diễn chính xác số nguyên trong khoảng an toàn. Factory kiểm tra `Number.isSafeInteger()` cả khi tạo và sau phép cộng; số quá lớn cần `bigint` hoặc decimal chuyên dụng.
- Quy tắc “không âm” phù hợp với học phí nhưng không nhất thiết phù hợp với điều chỉnh kế toán có giá trị âm. Không ép mọi ngữ cảnh sử dụng cùng một VO khi ngữ nghĩa khác nhau.
- Không lấy `100` làm hệ số chuyển đổi mặc định cho mọi currency. Chuyển minor units sang đơn vị chính cần quy tắc rõ.
- Làm tròn, tỷ giá, thuế và phân bổ số tiền là những hành vi khác. Chỉ thêm vào VO khi có yêu cầu và quy tắc cụ thể.

## 5. Value equality và khả năng bất biến

Với VO, **hai giá trị bằng nhau khi những thành phần xác định ý nghĩa của chúng bằng nhau**. Với `Money`, đó là số tiền cùng currency. Không dùng `===` để so sánh hai object khác tham chiếu.

~~~typescript
const a = Money.ofMinorUnits(1000, "VND");
const b = Money.ofMinorUnits(1000, "VND");
const c = Money.ofMinorUnits(1000, "USD");

console.log(a.equals(b));           // true
console.log(a.equals(c));           // false
console.log(new Set([a, b]).size);  // 2: Set so object theo tham chiếu
~~~

Dù VO có `equals()`, `Map` và `Set` của JavaScript không tự dùng phương thức này. Nếu cần key theo giá trị, tạo key canonical hoặc dùng cấu trúc hỗ trợ equality phù hợp.

### Bất biến không chỉ là `readonly`

Trong TypeScript, `readonly` chủ yếu được kiểm tra lúc biên dịch. Nó không làm cho một mảng, `Date` hoặc `Map` bất biến tại runtime.

~~~typescript
type Schedule = Readonly<{
  startsAt: Date;
  tags: ReadonlyArray<string>;
}>;

const date = new Date("2026-01-01T00:00:00.000Z");
const tags = ["live"];
const schedule: Schedule = { startsAt: date, tags };

date.setUTCFullYear(2030);
tags.push("recorded");

// Hai thuộc tính của schedule đã thay đổi qua alias.
~~~

Các lựa chọn an toàn gồm lưu primitive bất biến (epoch milliseconds), defensive copy khi nhận và trả dữ liệu, immutable collection hoặc `Object.freeze()` khi thích hợp. `Object.freeze()` với object thông thường chỉ **shallow**; không làm sâu toàn bộ object graph và không tự bảo vệ internal state của `Date`, `Map` hoặc `Set`.

~~~typescript
class InstantValue {
  readonly #epochMs: number;

  private constructor(epochMs: number) {
    this.#epochMs = epochMs;
    Object.freeze(this);
  }

  static fromDate(date: Date): InstantValue {
    const epochMs = date.getTime();
    if (!Number.isFinite(epochMs)) {
      throw new Error("INVALID_INSTANT");
    }
    return new InstantValue(epochMs);
  }

  toDate(): Date {
    return new Date(this.#epochMs); // Trả bản sao, không lộ trạng thái.
  }

  equals(other: InstantValue): boolean {
    return this.#epochMs === other.#epochMs;
  }
}
~~~

## 6. Áp dụng VO trong Entity và Use Case

Value Object mô tả một giá trị hợp lệ; Entity và Use Case quyết định **khi nào và vì sao** một giá trị được sử dụng hoặc thay đổi.

~~~typescript
// domain/CourseOffering.ts
import { Money } from "./Money";

export class CourseOffering {
  #tuition: Money;
  #published = false;

  constructor(
    readonly id: string,
    tuition: Money
  ) {
    this.#tuition = tuition;
  }

  publish(): void {
    this.#published = true;
  }

  changeTuition(next: Money): void {
    if (this.#published) {
      throw new Error("PUBLISHED_PRICE_LOCKED");
    }
    if (this.#tuition.currency !== next.currency) {
      throw new Error("PRICE_CURRENCY_CANNOT_CHANGE");
    }
    this.#tuition = next;
  }

  get tuition(): Money {
    return this.#tuition;
  }
}
~~~

`Money` có trách nhiệm “số tiền nào hợp lệ và cách so sánh/cộng/trừ ra sao”; `CourseOffering` chịu trách nhiệm “khóa học đã công bố có được thay đổi học phí không”. Nếu đưa quy tắc về trạng thái publish vào `Money`, VO sẽ phụ thuộc vào vòng đời Entity không thuộc bản thân số tiền.

Use Case `ChangeCourseTuition` có thể lấy khóa học qua repository port, tạo `Money` từ input hợp lệ, gọi `changeTuition()` rồi lưu kết quả. UI, ORM và SQL không được xuất hiện trong mã domain.

~~~mermaid
flowchart LR
    HTTP["HTTP Controller<br/>Parse input"] --> UC["ChangeCourseTuition<br/>Use Case"]
    UC --> E["CourseOffering<br/>Entity"]
    E --> VO["Money<br/>Value Object"]
    UC --> P["CourseRepository<br/>Port"]
    SQL["SQL Adapter"] --> P
    MAIN["Composition Root"] --> UC
    MAIN --> SQL
~~~

Mũi tên là quan hệ phụ thuộc mã nguồn. Adapter hướng vào application/domain, còn phần lõi tuân theo **Dependency Rule** và không cần biết framework.

## 7. Đánh giá chi phí và lợi ích trước khi tạo VO

| Tiêu chí | Giữ primitive hoặc alias khi | Cân nhắc Value Object khi |
| --- | --- | --- |
| **Quy tắc hợp lệ** | Không có invariant miền đáng kể | Có invariant được dùng ở nhiều đường xử lý |
| **Hành vi** | Chỉ truyền hoặc hiển thị | Có cộng, trừ, so sánh, chuẩn hóa, kiểm tra phạm vi |
| **Nhầm lẫn** | Ít khả năng nhầm, tác động thấp | Nhiều tham số cùng primitive và từng xảy ra lỗi |
| **Độ rủi ro** | Sai dễ phát hiện và ít tác động | Sai liên quan tiền, thời gian, quyền, tính đúng của dữ liệu |
| **Tái sử dụng** | Chỉ một DTO đơn giản | Nhiều Entity/Use Case cần cùng quy tắc |
| **Mapping** | Chuyển đổi qua nhiều boundary chỉ làm tăng chi phí | Lợi ích tránh lỗi vượt chi phí tạo mapper |
| **Khả năng đọc** | Wrapper chỉ thêm một lớp mở file | Tên kiểu/hành vi diễn tả tốt ngôn ngữ nghiệp vụ |

Không có ngưỡng điểm số cố định. Một phép toán tiền có rủi ro cao có thể đủ để tạo VO dù xuất hiện ở một tác vụ; một mô tả văn bản được dùng trên nhiều màn hình vẫn có thể chỉ cần `string`.

### Một số lựa chọn thực tế

| Dữ liệu | Bắt đầu từ đâu? | Khi nào nâng cấp? |
| --- | --- | --- |
| Lượt xem khóa học | `number` | Khi có quy tắc tăng, chặn âm hoặc thống kê quan trọng |
| Trạng thái ghi danh | Union type | Khi cần hành vi chuyển trạng thái, thường chuyển vào Entity |
| LearnerId/CourseId dễ lẫn | Branded types + factory | Khi có parse/format/hành vi đáng kể |
| Tên khóa học | `string` hoặc VO nhỏ | Khi invariant được áp dụng ở nhiều nơi và có nguy cơ lệch |
| Học phí | `Money` | Có tiền tệ, phép toán, hoàn tiền, giảm giá |
| Khoảng mở đăng ký | `DateRange` | Có thứ tự start/end, overlap, containment, timezone |
| JSON metadata tự do | DTO/map thuần | Khi đã trở thành khái niệm miền có cấu trúc và quy tắc |

## 8. Validation ở boundary khác invariant của VO

Controller kiểm tra **hình dạng dữ liệu**: body là object, giá trị `amountMinor` là number, `currency` là string. VO kiểm tra **ngữ nghĩa miền**: số nguyên an toàn, không âm và currency được hỗ trợ.

~~~typescript
// adapters/http/parseMoney.ts
import { Money } from "../../domain/Money";

export function parseMoneyPayload(raw: unknown): Money {
  if (raw === null || typeof raw !== "object") {
    throw new Error("INVALID_REQUEST_BODY");
  }
  const body = raw as Record<string, unknown>;

  if (typeof body.minorUnits !== "number" ||
      typeof body.currency !== "string") {
    throw new Error("INVALID_REQUEST_BODY");
  }

  if (body.currency !== "VND" && body.currency !== "USD") {
    throw new Error("INVALID_CURRENCY");
  }

  return Money.ofMinorUnits(body.minorUnits, body.currency);
}
~~~

Nếu chỉ kiểm tra invariant trong controller, một entry point khác như message consumer có thể bỏ qua. Nếu VO lại biết `Request` hoặc HTTP status, nó bị gắn với framework. Ranh giới phù hợp là adapter parse input thành giá trị miền, còn factory của VO tiếp tục bảo vệ invariant bất kể ai gọi nó.

### Không đưa mọi quy tắc vào VO

“Email đã được người khác đăng ký chưa?” cần truy vấn trạng thái hệ thống; đó không phải thuộc tính tự thân của chuỗi email. “Khóa học đã publish có được thay giá?” cần biết trạng thái Entity. Đặt những chính sách đó trong Entity, domain service hoặc Use Case phù hợp; tránh bắt VO tự nhận repository.

Quy tắc chuẩn hóa cũng cần dựa trên miền. Chẳng hạn cắt khoảng trắng có thể phù hợp với tiêu đề khóa học, nhưng chuyển mọi chuỗi sang chữ thường không mặc nhiên đúng với tất cả mã định danh hoặc email.

## 9. Mapping Value Object qua database và API

VO thuộc chính sách miền, còn cột SQL và JSON là định dạng của các vòng ngoài. Adapter ánh xạ hai phía mà không kéo ORM model vào Entity.

~~~typescript
// adapters/persistence/moneyMapper.ts
import { Money } from "../../domain/Money";

type MoneyColumns = {
  amount_minor: number;
  currency_code: string;
};

export function toColumns(value: Money): MoneyColumns {
  return {
    amount_minor: value.minorUnits,
    currency_code: value.currency
  };
}

export function fromColumns(row: MoneyColumns): Money {
  if (row.currency_code !== "VND" &&
      row.currency_code !== "USD") {
    throw new Error("INVALID_PERSISTED_CURRENCY");
  }
  return Money.ofMinorUnits(row.amount_minor, row.currency_code);
}
~~~

Đừng trông chờ `JSON.stringify(money)` tự sinh ra output contract mong muốn: private field, getter và cấu trúc class có thể không khớp JSON của API. Hãy ánh xạ rõ:

~~~typescript
type MoneyOutput = Readonly<{
  amountMinor: number;
  currency: "VND" | "USD";
}>;

function toMoneyOutput(value: Money): MoneyOutput {
  return {
    amountMinor: value.minorUnits,
    currency: value.currency
  };
}
~~~

Mapping là một khoản chi phí hợp lý khi VO giúp bảo vệ chính sách. Nếu mọi lớp chỉ bọc rồi mở `.value` mà không có invariant/hành vi hay rủi ro nhầm lẫn, đó là tín hiệu xem lại quyết định mô hình hóa.

## 10. Dấu hiệu dùng Value Object quá mức hoặc quá ít

**Dùng quá mức** thường có các dấu hiệu:

- Một class VO cho từng field chỉ có constructor và getter, không bổ sung kiểm tra hoặc ý nghĩa đáng kể.
- Mọi DTO phải đi qua nhiều lớp wrapper tương đương trước khi được dùng.
- Lặp lại `.value`, `fromValue()` ở khắp nơi trong khi không sử dụng hành vi của VO.
- Tạo hierarchy/generic framework phức tạp cho vài kiểu dữ liệu không có nhiều quy tắc.

**Dùng quá ít** thường có các dấu hiệu:

- Nhiều nơi tự kiểm tra `amount >= 0`, `Number.isSafeInteger()` hoặc `currency === otherCurrency`.
- Các lỗi truyền nhầm `learnerId` và `courseId` xuất hiện lặp lại.
- Mỗi Use Case tính tiền hoặc thời gian theo cách riêng; kết quả không nhất quán.
- Có nhiều trạng thái không hợp lệ mà hệ thống vẫn cho tạo, rồi phải phát hiện muộn khi lưu database.

Không đánh giá bằng số lượng VO. Hãy đánh giá **lỗi nào được ngăn, quy tắc nào được tập trung và đoạn mã nào trở nên dễ hiểu hơn**.

## 11. Refactor dần từ primitive sang Value Object

Không cần thay toàn bộ codebase trong một lần. Một lộ trình thực tế:

1. **Tìm lỗi và quy tắc lặp**: các Use Case đều kiểm tra số tiền và currency, có lỗi cộng khác loại tiền.
2. **Chốt ngữ nghĩa**: học phí lưu bằng minor units, dùng số nguyên an toàn, không âm và chỉ cộng khi cùng currency.
3. **Tạo VO nhỏ**: `Money.ofMinorUnits()`, `add()`, `subtract()`, `equals()` cùng test.
4. **Áp dụng ở một Entity/Use Case**: thay cặp `amount/currency` bằng `Money` ở xử lý học phí.
5. **Thêm mapping ở boundary**: HTTP input và database row được parse qua factory, output DTO giữ hợp đồng API.
6. **Kiểm tra dữ liệu lịch sử**: giá trị persisted có thể không thỏa quy tắc mới, cần xử lý theo migration hoặc chính sách rõ ràng.
7. **Mở rộng theo nhu cầu**: hoàn tiền hoặc giảm giá có thể dùng chung VO nếu có cùng ngữ nghĩa; không ép reuse giữa các bounded context khác quy tắc.

~~~mermaid
flowchart LR
    P["Primitive + validation rải rác"] --> INV["Xác định invariant"]
    INV --> VO["VO miền nhỏ"]
    VO --> MAP["Adapter mapping"]
    MAP --> USE["Ứng dụng từng Use Case"]
    USE --> TEST["Unit + integration test"]
~~~

Trong giai đoạn chuyển đổi, adapter có thể tạm chuyển cấu trúc cũ thành VO. Tránh lạm dụng `as Money` hoặc tạo bypass factory chỉ để tương thích nhanh.

## 12. Kiểm thử theo giá trị và bất biến

Value Object thường có thể kiểm thử thuần, không cần database hay HTTP. Hãy kiểm tra **giá trị biên**, **hành vi**, **equality** và **không thay đổi giá trị gốc**.

~~~typescript
// tests/Money.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Money } from "../domain/Money";

test("Money từ chối giá trị không hợp lệ", () => {
  assert.throws(
    () => Money.ofMinorUnits(-1, "VND"),
    /INVALID_MONEY_AMOUNT/
  );
  assert.throws(
    () => Money.ofMinorUnits(Number.NaN, "VND"),
    /INVALID_MONEY_AMOUNT/
  );
  assert.throws(
    () => Money.ofMinorUnits(Number.MAX_SAFE_INTEGER + 1, "VND"),
    /INVALID_MONEY_AMOUNT/
  );
});

test("cộng tiền cùng currency tạo giá trị mới", () => {
  const first = Money.ofMinorUnits(1000, "VND");
  const second = Money.ofMinorUnits(250, "VND");
  const result = first.add(second);

  assert.equal(result.minorUnits, 1250);
  assert.equal(first.minorUnits, 1000);
  assert.equal(result.equals(Money.ofMinorUnits(1250, "VND")), true);
});

test("cấm cộng khác currency và trừ quá số tiền hiện tại", () => {
  const amount = Money.ofMinorUnits(1000, "VND");

  assert.throws(
    () => amount.add(Money.ofMinorUnits(100, "USD")),
    /CURRENCY_MISMATCH/
  );
  assert.throws(
    () => amount.subtract(Money.ofMinorUnits(1001, "VND")),
    /INSUFFICIENT_MONEY/
  );
});

test("equality dựa trên giá trị, không dựa trên reference", () => {
  const x = Money.ofMinorUnits(100, "VND");
  const y = Money.ofMinorUnits(100, "VND");
  const z = Money.ofMinorUnits(100, "USD");

  assert.notStrictEqual(x, y);
  assert.equal(x.equals(y), true);
  assert.equal(x.equals(z), false);
});
~~~

Ngoài unit test, cần **integration test** cho việc đọc/ghi dữ liệu thật nếu VO được map vào database; test boundary để xác nhận parse lỗi và serialization đúng. Unit test của VO không chứng minh tự động rằng mọi adapter luôn tuân thủ ngữ nghĩa của nó.

Với một alias không có hành vi runtime, test chỉ khẳng định một chuỗi bằng chính nó thường không có ích. Tập trung vào các quy tắc và ranh giới nơi thực sự có nguy cơ lỗi.

## 13. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Bọc mọi primitive vào class | Tăng abstraction và mapping vô ích | Bắt đầu từ primitive/alias; chỉ nâng cấp khi có lý do |
| Constructor VO không kiểm tra invariant | Tên kiểu đẹp nhưng vẫn có trạng thái sai | Factory/constructor bảo vệ dữ liệu đầu vào |
| `equals()` so sánh tham chiếu | Hai giá trị miền tương đương bị coi là khác | So sánh các thuộc tính mang ý nghĩa |
| VO giữ và trả `Date`/mảng nội bộ | Bị sửa qua alias ngoài ý muốn | Defensive copy hoặc lưu giá trị bất biến |
| VO import ORM/HTTP | Phá Dependency Rule | Mapping ở adapter |
| VO cần repository để tự kiểm tra trạng thái hệ thống | Trộn giá trị và quy trình/Entity | Tách policy vào layer phù hợp |
| Không nêu đơn vị đo hoặc timezone | Lỗi số tiền, thời gian khó phát hiện | Định nghĩa đơn vị, scale, timezone rõ trong contract |
| Dùng `as CourseId` ở mọi nơi | Vượt qua validation và brand | Hạn chế tạo qua factory |
| Ép các bounded context dùng một VO khác ngữ nghĩa | Lan thay đổi quy tắc giữa các miền | Tách kiểu theo ngữ cảnh |
| Chuyển toàn bộ API/DB sang VO trong một commit | Rủi ro migration và tương thích lớn | Refactor từng Use Case, giữ mapper |

Một VO dùng chung nhiều bounded context chỉ phù hợp khi **ngữ nghĩa thật sự tương thích**, không đơn thuần vì các giá trị có cùng cấu trúc trường.

## 14. Tình huống thực hành

**A.** Trạng thái khóa học chỉ có `DRAFT`, `PUBLISHED`, `ARCHIVED` và chủ yếu dùng để hiển thị. Có cần class `CourseStatus`?

*Gợi ý:* Union type có thể đã đủ. Nếu có quy tắc chuyển trạng thái, thường nên tổ chức hành vi chuyển đó trong Entity hoặc state model phù hợp.

**B.** Nhiều hàm nhận `learnerId: string` và `courseId: string`, đã có lỗi truyền đảo tham số. Mức mô hình hóa nào hợp lý ban đầu?

*Gợi ý:* Branded ID với factory kiểm tra đầu vào giúp phân biệt ở compile time mà không cần hai class nhiều phương thức.

**C.** Học phí cần cộng các khoản cùng currency, kiểm tra giá trị âm, xác định equality và tính giảm giá. Có nên tạo VO?

*Đáp án:* Nên cân nhắc mạnh. Đây là các invariant/hành vi có ý nghĩa và rủi ro cao; một `Money` giúp thống nhất chúng.

**D.** Một `readonly Schedule` có `Date` và `string[]`; có bất biến sâu tại runtime không?

*Đáp án:* Không. `Date` và mảng vẫn mutable, có thể bị sửa qua alias. Cần sao chép hoặc lưu dạng bất biến.

**E.** `EmailAddress.create()` cần gọi database để xem email đã có tài khoản chưa. Có nên làm vậy?

*Đáp án:* Không nên gắn VO với repository. Kiểm tra trùng liên quan trạng thái hệ thống và nên thuộc chính sách/Use Case có port hỗ trợ.

**F.** Hai `Money` bằng nhau theo `equals()` được thêm vào `Set<Money>`. Set có một phần tử hay hai?

*Đáp án:* Hai nếu là hai object khác tham chiếu. Map/Set trong JavaScript không tự dùng `equals()`.

**G.** Sau khi thêm VO cho title, mọi code chỉ lấy `title.value` và không có invariant/hành vi nào. Nên làm gì?

*Gợi ý:* Đánh giá lại lợi ích; có thể alias đơn giản là đủ. Đừng duy trì abstraction chỉ vì đã tạo nó.

## 15. Ghi nhớ khi lựa chọn

- **Primitive** phù hợp với dữ liệu đơn giản và ít quy tắc.
- **Union/alias** hữu ích để đặt tên miền và giới hạn tập giá trị khi type-check.
- **Branded type** giải quyết lỗi lẫn lộn các giá trị cùng primitive với chi phí thấp.
- **Value Object** phù hợp khi cần invariant runtime, hành vi, bất biến và equality theo giá trị.
- **Entity/Aggregate** giữ identity, vòng đời và trạng thái; VO hỗ trợ thể hiện các giá trị hợp lệ trong Entity.
- **Dependency Rule** yêu cầu VO miền độc lập HTTP, ORM và framework; adapter chuyển đổi dữ liệu qua boundary.
- **Kiểm thử** tập trung vào các quy tắc và giá trị biên; mapping và dữ liệu lịch sử cần kiểm tra riêng.
- Quyết định dựa trên **lỗi có thể ngăn và chi phí bảo trì thực**, không dựa vào số lượng class.

Câu hỏi thiết kế quan trọng nhất là: **“Nếu không tạo Value Object, lỗi nghiệp vụ cụ thể nào có thể xảy ra; và nếu tạo nó, lợi ích tránh lỗi có đủ bù chi phí abstraction, mapping và kiểm thử hay không?”**
