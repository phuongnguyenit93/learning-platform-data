# Thiết kế policy và specification cho quy tắc tính giá, hạn mức và điều kiện

## 1. Mục tiêu bài học: biến quy tắc nghiệp vụ thành chính sách có thể kiểm tra

Một hệ thống đăng ký khóa học có thể cần quyết định đồng thời ba việc: **ai được đăng ký**, **mỗi khóa còn nhận được bao nhiêu người** và **học viên phải trả bao nhiêu tiền**. Các quyết định này không nên nằm rải rác trong HTTP controller, câu truy vấn SQL hay cấu hình của một framework.

Trong **Clean Architecture**, các quy tắc ổn định thuộc **domain** và được điều phối bởi **application use case**; dữ liệu từ cơ sở dữ liệu, API bên ngoài hay đồng hồ hệ thống được cung cấp qua boundary/port và adapter phù hợp. **Dependency Rule** yêu cầu mã nguồn của chính sách không import các implementation công nghệ phía ngoài.

Bài này thuộc chương **Dịch vụ miền**, trong module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Mục tiêu của module là áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework; người học thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi hơn.

Bài tập xuyên suốt là thiết kế một quy trình **ghi danh khóa học trả phí**, có quy tắc tính giá, hạn mức và điều kiện tham gia. Sau bài học, bạn có thể:

1. Phân biệt **entity behavior**, **domain service**, **policy** và **specification**.
2. Biểu diễn điều kiện bằng các specification có thể kết hợp và trả lý do từ chối.
3. Viết pricing policy xác định giá, giảm giá và quy tắc làm tròn mà không phụ thuộc HTTP/SQL.
4. Viết limit policy cho sức chứa khóa học và giới hạn số đăng ký của một học viên.
5. Đặt kiểm tra điều kiện và ghi dữ liệu **trong một ranh giới nhất quán** khi có cạnh tranh đồng thời.
6. Nối các chính sách thuần vào use case, port, adapter và composition root mà không làm sai Dependency Rule.

> **Điểm cốt lõi:** Policy/specification nên phát biểu **“thế nào là hợp lệ và quyết định gì được đưa ra”**; adapter trả lời **“lấy dữ liệu và thực thi thay đổi đó bằng công nghệ nào”**. Việc đặt một câu `if` vào class tên `DomainService` chưa đủ nếu class đó vẫn tự gọi DB, HTTP client hoặc dùng dữ liệu thiếu nhất quán.

## 2. Phân biệt Entity, Domain Service, Policy và Specification

Các thuật ngữ này gần nhau nhưng không đồng nhất:

| Khái niệm | Trách nhiệm chính | Ví dụ | Điểm cần tránh |
| --- | --- | --- | --- |
| **Entity** | Giữ identity, trạng thái và bất biến của chính thực thể | `Enrollment.activate()`, `Enrollment.cancel()` | Biến entity thành DTO chỉ có getter/setter |
| **Value Object** | Biểu diễn giá trị, bất biến và phép toán trên giá trị | `MoneyVnd`, `Percentage`, `RegistrationWindow` | Sử dụng số tiền `number` không rõ đơn vị |
| **Domain Service** | Thực hiện phép tính/quyết định miền **không tự nhiên thuộc một entity cụ thể** | Đánh giá ghi danh từ dữ kiện khóa, học viên và chính sách giá | Trở thành lớp “god service” chứa SQL, email, HTTP |
| **Policy** | Đóng gói một chiến lược hoặc tập quy tắc để cho ra quyết định nghiệp vụ | `PricingPolicy`, `EnrollmentLimitPolicy` | Nhầm cấu hình kỹ thuật với luật nghiệp vụ |
| **Specification** | Diễn tả một **điều kiện** mà ứng viên phải thỏa, có thể kết hợp với các điều kiện khác | Đã xác minh tài khoản, hoàn thành môn tiên quyết, đúng thời gian nhận đăng ký | Đẩy truy vấn SQL hoặc side effect vào predicate |
| **Application Use Case** | Điều phối mục tiêu của actor, giao dịch và lời gọi port | `RegisterForCourse.execute()` | Nhét mọi phép tính và validation vào controller |
| **Adapter** | Lấy/ghi dữ liệu và chuyển đổi format cụ thể | PostgreSQL repository, REST catalog client | Tự quyết định ưu đãi hay điều kiện nghiệp vụ mới |
| **Composition Root** | Tạo và ghép các implementation tại startup | Wiring policy, ports, DB adapter, clock | Đưa chính sách giá vào file DI config |

**Policy** là cách đặt tên theo mục đích: một domain service có thể hiện thực một policy. **Specification** là mẫu mô hình hóa điều kiện; nó cũng có thể là một value object hoặc object thuần trong domain. Không có yêu cầu mỗi từ phải là **một tầng kiến trúc hay một package riêng**.

### 2.1. Quy tắc nào nên nằm trực tiếp trong entity?

Nếu bất biến chỉ liên quan dữ liệu và vòng đời của **chính entity**, đặt tại entity thường rõ nhất:

```ts
class Enrollment {
  private status: "ACTIVE" | "CANCELLED" = "ACTIVE";

  cancel(): void {
    if (this.status !== "ACTIVE") {
      throw new Error("ENROLLMENT_NOT_ACTIVE");
    }
    this.status = "CANCELLED";
  }
}
```

Ngược lại, câu hỏi “khóa A còn chỗ **và** học viên B chưa vượt hạn mức **và** được giảm bao nhiêu phần trăm theo hạng thành viên?” liên quan nhiều thực thể và những quy tắc có thể thay đổi độc lập. Một **domain policy** nhận dữ kiện trung lập thường diễn đạt vấn đề tốt hơn việc bắt `Course` biết hết thông tin về `Learner`, `Campaign` và cơ sở dữ liệu.

### 2.2. Domain Service khác Application Service ra sao?

```text
Domain policy:
  evaluate(eligibilityFacts, limitFacts, pricingFacts)
    → accepted/rejected, price quote
  Không gọi network, không đọc SQL, không biết request/response.

Application use case:
  execute(registerCommand)
    → kiểm tra danh tính, lấy snapshot tin cậy qua port
    → gọi domain policy
    → ghi kết quả, quản lý transaction/idempotency
    → trả result không phụ thuộc giao thức.

Outbound adapter:
  lấy snapshot và ghi trong transaction
    → PostgreSQL/ORM/HTTP SDK cụ thể.
```

Domain service **không bắt buộc phải thuần trong mọi hệ thống DDD**; một số mô hình dùng domain repository interface. Tuy vậy, với ví dụ này ta cố ý dùng **policy thuần với dữ kiện truyền vào** để kiểm thử dễ và không làm lớp trong biết hạ tầng. Nếu domain service thực sự cần cổng truy xuất, abstraction phải thuộc phía trong và không chứa DTO/câu SQL của adapter.

## 3. Kịch bản nghiệp vụ và các giả định được công bố

Nền tảng có khóa “Clean Architecture nâng cao”. Học viên đăng ký khóa học và hệ thống xác định có đủ điều kiện, còn chỗ và học phí sau ưu đãi hay không.

**Các giả định của ví dụ (không phải tiêu chuẩn áp dụng cho mọi sản phẩm):**

| Mã | Quy tắc nghiệp vụ minh họa |
| --- | --- |
| **BR-01** | Chỉ học viên đã xác minh tài khoản mới được ghi danh. |
| **BR-02** | Khóa phải đã xuất bản và đang mở; thời điểm ghi danh thuộc khoảng `[registrationOpensAt, startsAt)`. |
| **BR-03** | Học viên đã hoàn thành **mọi khóa tiên quyết** mà khóa học yêu cầu. |
| **BR-04** | Số enrollment `ACTIVE` không vượt quá sức chứa `capacity` của khóa. |
| **BR-05** | Mỗi học viên có tối đa **3 enrollment ACTIVE** ở mọi khóa trong phạm vi chính sách minh họa. |
| **BR-06** | Học viên đã `ACTIVE` ở khóa được yêu cầu thì trả `already_registered` và không trừ thêm chỗ. |
| **BR-07** | Giá niêm yết tính theo đồng Việt Nam nguyên; thành viên `PLUS` được giảm 10%. |
| **BR-08** | Chiến dịch ưu đãi hợp lệ được giảm thêm 15%; tổng mức giảm tối đa **20%** của giá niêm yết. |
| **BR-09** | Tiền giảm được làm tròn xuống đến đồng nguyên; học phí cần thanh toán = giá niêm yết − tiền giảm. |
| **BR-10** | Khi ghi danh, các kiểm tra hạn mức và thao tác tăng số đăng ký phải được bảo đảm **nguyên tử** đối với cạnh tranh đồng thời. |

Chiến dịch tự động áp dụng nếu đang có hiệu lực và áp dụng cho khóa; không giả định client có thể gửi trực tiếp phần trăm giảm giá. Dữ kiện giá, hạng thành viên và chiến dịch phải được tải từ **nguồn tin cậy**.

Chưa xử lý thanh toán, giữ tiền, thuế, hoàn tiền hoặc phát email. Bài này chỉ xác định **báo giá và ghi danh**; vì vậy `feeToPay` là số tiền được chốt cho đăng ký, **không phải xác nhận giao dịch thanh toán đã thành công**.

### 3.1. Ví dụ có kết quả cụ thể

- Giá gốc: **1.200.000 VND**.
- Học viên: tài khoản đã xác minh, hạng `PLUS`, đã học xong mọi khóa tiên quyết.
- Chiến dịch: hợp lệ, giảm thêm **15%**.
- Tổng chiết khấu trước trần: `10% + 15% = 25%`.
- Trần giảm: **20%**, do đó giảm `240.000 VND`.
- **Giá cuối: 960.000 VND**.
- Khóa có `capacity = 40`, hiện có `39` enrollment ACTIVE.
- Học viên hiện có **2** enrollment ACTIVE ở các khóa khác.

Với dữ kiện ấy, tất cả điều kiện và hạn mức đều thỏa; có thể nhận một lượt đăng ký. Nhưng nếu **hai học viên đồng thời đăng ký chỗ thứ 40**, hệ thống chỉ được cho một lượt thành công.

### 3.2. Các quyết định cần được xác nhận khi làm dự án thật

Cần hỏi Product Owner: có tính lượt `CANCELLED` vào hạn mức không; hạng thành viên thay đổi ngay khi học viên gửi yêu cầu thì giá nào áp dụng; ưu đãi có cộng dồn không; nếu hai chiến dịch cùng hợp lệ thì chọn chiến dịch nào; hoàn tiền/làm tròn dùng quy tắc gì; học viên đăng ký lại có giữ giá cũ không. **Không tự bịa quy tắc** cho những điểm chưa được xác nhận.

## 4. Tách dữ kiện đầu vào khỏi quyết định của chính sách

Policy thuần nhận một **snapshot dữ kiện nghiệp vụ** mà nó cần, không nhận trực tiếp HTTP request, SQL row hay ORM entity.

```text
HTTP request
   → input adapter xác thực / parse
   → RegisterForCourse use case
   → output port tải dữ kiện đã xác thực và nhất quán
   → Domain policies / specifications:
       • Eligibility
       • Enrollment limits
       • Pricing
   → application điều phối ghi enrollment
   → output adapter thực thi giao dịch lưu
   → result trung lập → HTTP presenter
```

Phân biệt:

- **Fact:** `memberTier = PLUS`, `activeSeats = 39`, `nowMs = ...`.
- **Rule:** `PLUS` được giảm 10%; số lượt ACTIVE nhỏ hơn `capacity` mới còn chỗ.
- **Decision:** chấp nhận/từ chối và danh sách lý do; báo giá 960.000 VND.
- **Effect:** ghi một enrollment và chốt giá đã tính. Effect thuộc use case + adapter, **không xảy ra khi chỉ gọi specification**.

Không được nhầm một **bản kiểm tra có vẻ đúng** với **bảo đảm ghi thành công**. Khi dữ kiện có thể thay đổi do request khác, chính sách phải được áp dụng trên snapshot được bảo vệ theo cơ chế nhất quán.

## 5. Thiết kế Specification cho điều kiện ghi danh

### 5.1. Specification biểu diễn một mệnh đề nghiệp vụ

Một specification trả lời “dữ kiện này có thỏa một điều kiện không?”. Nó không tự kết nối DB, không gửi email và không thay đổi trạng thái.

Để hệ thống có thể giải thích kết quả từ chối, thay vì chỉ trả `boolean`, ta trả **mã lý do nghiệp vụ**.

```ts
// domain/specifications.ts
export type EligibilityReason =
  | "ACCOUNT_NOT_VERIFIED"
  | "COURSE_NOT_PUBLISHED"
  | "REGISTRATION_CLOSED"
  | "PREREQUISITE_MISSING";

export type Assessment = Readonly<{
  accepted: boolean;
  reasons: ReadonlyArray<EligibilityReason>;
}>;

export interface Specification<T> {
  assess(candidate: T): Assessment;
}

const pass = (): Assessment => ({ accepted: true, reasons: [] });
const fail = (reason: EligibilityReason): Assessment => ({
  accepted: false,
  reasons: [reason]
});

export class AllOf<T> implements Specification<T> {
  constructor(private readonly children: ReadonlyArray<Specification<T>>) {}

  assess(candidate: T): Assessment {
    const reasons = this.children.flatMap(
      (child) => child.assess(candidate).reasons
    );
    return reasons.length === 0
      ? pass()
      : { accepted: false, reasons };
  }
}
```

`AllOf` có ngữ nghĩa **AND**: mọi điều kiện phải thỏa; nếu nhiều điều kiện thất bại, trả các lý do tương ứng. Để bảo đảm không có điều kiện nào mang side effect, các `Specification` ở đây phải là hàm đánh giá dữ kiện thuần.

Nếu nghiệp vụ dùng **OR** (chẳng hạn cho phép tham gia nếu đã hoàn tất khóa tiên quyết **hoặc** có chứng chỉ tương đương được duyệt), có thể xây `AnyOf`. Nhưng không thêm OR chỉ để “bớt lỗi”: chính sách phải xác nhận liệu một ngoại lệ có được phép thay thế điều kiện khác hay không.

### 5.2. Định nghĩa dữ kiện điều kiện có nghĩa miền

```ts
// domain/eligibility.ts
import type { Assessment, Specification } from "./specifications";

export type EligibilityFacts = Readonly<{
  accountVerified: boolean;
  coursePublished: boolean;
  registrationOpen: boolean;
  registrationOpensAtMs: number;
  courseStartsAtMs: number;
  nowMs: number;
  requiredCourseIds: ReadonlyArray<string>;
  completedCourseIds: ReadonlyArray<string>;
}>;

// Mỗi lớp có một điều kiện rõ ràng.
export class VerifiedAccount
  implements Specification<EligibilityFacts> {
  assess(f: EligibilityFacts): Assessment {
    return f.accountVerified
      ? { accepted: true, reasons: [] }
      : { accepted: false, reasons: ["ACCOUNT_NOT_VERIFIED"] };
  }
}

export class PublishedCourse
  implements Specification<EligibilityFacts> {
  assess(f: EligibilityFacts): Assessment {
    return f.coursePublished
      ? { accepted: true, reasons: [] }
      : { accepted: false, reasons: ["COURSE_NOT_PUBLISHED"] };
  }
}

export class EnrollmentWindow
  implements Specification<EligibilityFacts> {
  assess(f: EligibilityFacts): Assessment {
    const valid =
      f.registrationOpen &&
      Number.isSafeInteger(f.nowMs) &&
      Number.isSafeInteger(f.registrationOpensAtMs) &&
      Number.isSafeInteger(f.courseStartsAtMs) &&
      f.registrationOpensAtMs < f.courseStartsAtMs &&
      f.nowMs >= f.registrationOpensAtMs &&
      f.nowMs < f.courseStartsAtMs;

    return valid
      ? { accepted: true, reasons: [] }
      : { accepted: false, reasons: ["REGISTRATION_CLOSED"] };
  }
}

export class PrerequisitesCompleted
  implements Specification<EligibilityFacts> {
  assess(f: EligibilityFacts): Assessment {
    const passed = f.requiredCourseIds.every(
      (required) => f.completedCourseIds.includes(required)
    );

    return passed
      ? { accepted: true, reasons: [] }
      : { accepted: false, reasons: ["PREREQUISITE_MISSING"] };
  }
}
```

`registrationOpensAtMs` và `courseStartsAtMs` là **mốc epoch milliseconds** đã được parse/validate từ nguồn tin cậy. Việc nhập thời gian ở dạng có timezone và chuẩn hóa nên được thực hiện tại boundary thích hợp. Trong một mô hình domain hoàn chỉnh, có thể đóng gói `RegistrationWindow` thành Value Object để invariant `opensAt < startsAt` luôn đúng; ví dụ cố ý giữ kiểu dữ kiện ngắn để minh họa quy tắc.

Nếu dữ liệu khóa sai cấu trúc (như thời gian không hợp lệ) thì hệ thống thật nên xem là **lỗi dữ liệu/cấu hình** và báo cho vận hành, không lặng lẽ công bố rằng khóa đóng. Đoạn mã rút gọn trên chỉ cho thấy cách viết specification; validation của snapshot cần được bổ sung và kiểm thử ở boundary.

### 5.3. Ghép quy tắc bằng composition thay vì điều kiện khổng lồ

```ts
// domain/registrationEligibility.ts
import { AllOf } from "./specifications";
import {
  EnrollmentWindow,
  PrerequisitesCompleted,
  PublishedCourse,
  VerifiedAccount,
  type EligibilityFacts
} from "./eligibility";

export const registrationEligibility = new AllOf<EligibilityFacts>([
  new VerifiedAccount(),
  new PublishedCourse(),
  new EnrollmentWindow(),
  new PrerequisitesCompleted()
]);
```

**Ưu điểm:** có thể unit test từng quy tắc, tổ hợp bằng các đối tượng có tên rõ nghĩa và bổ sung điều kiện mới mà không sửa nhiều nhánh if phân tán.

**Đánh đổi:** nếu use case chỉ có một điều kiện đơn giản và không có nhu cầu phối hợp, một hàm domain `isEligible(facts)` có thể đủ. Đừng tạo class cho mỗi toán tử boolean chỉ vì tên “Specification Pattern”.

### 5.4. Có nên trả mọi lý do từ chối?

Không phải lúc nào cũng nên. `AllOf` trong ví dụ **thu thập mọi vi phạm** để hỗ trợ kiểm thử và giải thích cho người dùng đã xác thực. Nếu một điều kiện liên quan đến **quyền truy cập** hoặc **sự tồn tại của tài nguyên nhạy cảm**, tầng application/adapter có thể cần **kiểm tra quyền trước**, rồi chỉ trả thông báo chung. Không để bộ tổ hợp specification làm rò thông tin học viên khác hoặc dữ liệu riêng tư.

## 6. Thiết kế PricingPolicy theo giá trị tiền và quy tắc làm tròn

### 6.1. Không dùng số thực tùy tiện cho tiền

Với bài toán minh họa dùng VND, lựa chọn đơn giản là số nguyên đồng, cùng một Value Object không mang phụ thuộc framework.

```ts
// domain/MoneyVnd.ts
export class InvalidMoney extends Error {}

export class MoneyVnd {
  private constructor(readonly dong: number) {
    Object.freeze(this);
  }

  static ofDong(value: number): MoneyVnd {
    // Giới hạn 1 tỷ VND là phạm vi ví dụ, không phải giới hạn tiền tệ chung.
    if (!Number.isSafeInteger(value) || value < 0 || value > 1_000_000_000) {
      throw new InvalidMoney("INVALID_VND_AMOUNT");
    }
    return new MoneyVnd(value);
  }

  equals(other: MoneyVnd): boolean {
    return this.dong === other.dong;
  }
}
```

Ở đây `MoneyVnd` không biểu diễn khoản hoàn tiền âm; khi cần biểu diễn điều chỉnh/hoàn tiền, có thể mở rộng mô hình riêng. Trong các hệ thống hỗ trợ nhiều đồng tiền, tiền lẻ hay số lượng lớn, cần thiết kế đơn vị nhỏ nhất và decimal/bigint thích hợp, không giả định mọi tiền tệ giống VND.

### 6.2. Policy tính giá không lấy trực tiếp mức giảm từ request

Quy tắc đã xác nhận:

\[
d_\text{tier} =
\begin{cases}
10 & \text{nếu PLUS}\\
0 & \text{nếu STANDARD}
\end{cases}
\]

\[
d_\text{effective} = \min(20, d_\text{tier}+d_\text{campaign})
\]

\[
\text{discountDong} =
\left\lfloor
\frac{\text{listPriceDong}\times d_\text{effective}}{100}
\right\rfloor
\qquad
\text{payableDong} = \text{listPriceDong}-\text{discountDong}
\]

Các giá trị `10`, `15`, `20` là quy tắc minh họa của sản phẩm, có thể trở thành configuration/domain policy được version hóa sau khi người có thẩm quyền xác nhận. Không chuyển các con số này thành “phần trăm giảm tùy khách gửi”.

```ts
// domain/PricingPolicy.ts
import { MoneyVnd } from "./MoneyVnd";

export type MemberTier = "STANDARD" | "PLUS";

export type PricingFacts = Readonly<{
  listPrice: MoneyVnd;
  memberTier: MemberTier;
  // Kết quả kiểm tra campaign hợp lệ từ nguồn tin cậy.
  campaignDiscountPercent: 0 | 15;
}>;

export type PriceQuote = Readonly<{
  listPrice: MoneyVnd;
  appliedPercent: number;
  discount: MoneyVnd;
  payable: MoneyVnd;
  policyVersion: "pricing-v1";
}>;

export class PricingPolicy {
  quote(facts: PricingFacts): PriceQuote {
    if (facts.memberTier !== "STANDARD" && facts.memberTier !== "PLUS") {
      throw new Error("UNSUPPORTED_MEMBER_TIER");
    }
    if (facts.campaignDiscountPercent !== 0 &&
        facts.campaignDiscountPercent !== 15) {
      throw new Error("INVALID_CAMPAIGN_PERCENT");
    }

    const tierPercent = facts.memberTier === "PLUS" ? 10 : 0;
    const appliedPercent = Math.min(
      20,
      tierPercent + facts.campaignDiscountPercent
    );

    // listPrice <= 1 tỷ, percent <= 20 nên tích vẫn là số nguyên an toàn.
    const discountDong = Math.floor(
      (facts.listPrice.dong * appliedPercent) / 100
    );
    const payableDong = facts.listPrice.dong - discountDong;

    return {
      listPrice: facts.listPrice,
      appliedPercent,
      discount: MoneyVnd.ofDong(discountDong),
      payable: MoneyVnd.ofDong(payableDong),
      policyVersion: "pricing-v1"
    };
  }
}
```

Đối với dữ kiện đã chốt ở đầu bài:

```ts
const quote = new PricingPolicy().quote({
  listPrice: MoneyVnd.ofDong(1_200_000),
  memberTier: "PLUS",
  campaignDiscountPercent: 15
});

console.log(quote.appliedPercent); // 20
console.log(quote.discount.dong);  // 240000
console.log(quote.payable.dong);   // 960000
```

### 6.3. Phân biệt điều kiện áp dụng ưu đãi với phép tính

Nếu chương trình ưu đãi chỉ áp dụng từ 01/12 đến 15/12 cho một số khóa, ta có thể dùng **CampaignSpecification** để quyết định **có được áp dụng 15% không**; `PricingPolicy` chỉ tập trung **tính tiền từ mức giảm đã được phê chuẩn**.

```ts
// domain/CampaignSpecification.ts
export type CampaignFacts = Readonly<{
  campaignEnabled: boolean;
  appliesToCourse: boolean;
  nowMs: number;
  startsAtMs: number;
  endsAtMs: number;
}>;

export class CampaignSpecification {
  isSatisfiedBy(f: CampaignFacts): boolean {
    return f.campaignEnabled &&
      f.appliesToCourse &&
      f.startsAtMs < f.endsAtMs &&
      f.nowMs >= f.startsAtMs &&
      f.nowMs < f.endsAtMs;
  }
}

// Quy tắc campaign v1: hợp lệ => 15%, ngược lại => 0%.
const percent: 0 | 15 =
  new CampaignSpecification().isSatisfiedBy(campaignFacts) ? 15 : 0;
```

`campaignFacts` là dữ kiện từ nguồn tin cậy do application/port cung cấp; đoạn mã này minh họa **cách phối hợp specification và pricing**, không phải hàm tự gọi một API để tra cứu khuyến mãi. Lỗi không lấy được dữ kiện campaign cần được xử lý theo chính sách lỗi, **không âm thầm xem là hết hạn** nếu yêu cầu độ chính xác không cho phép.

Nếu khóa có nhiều campaign, cần xác nhận luật **chọn một / cộng dồn / ưu tiên / loại trừ lẫn nhau**. `PricingPolicy` không được tự quyết định cách xử lý nhiều campaign chỉ vì vòng lặp dễ viết.

### 6.4. Vì sao cần phiên bản chính sách giá?

Nếu học viên đăng ký hôm nay với mức giảm 20%, tháng sau mức giảm thay thành 5%, hệ thống không nên tính lại giá đã chốt chỉ bằng **policy hiện tại**. Nên lưu snapshot các dữ liệu cần thiết: giá niêm yết, tỷ lệ giảm áp dụng, tiền giảm, giá cần thanh toán và `policyVersion`.

Phiên bản và thông tin nguồn ưu đãi giúp giải thích quyết định cũ; đây là yêu cầu kiểm toán/đối soát có thể quan trọng hơn một dòng code mapping thêm. Tuy nhiên, policy version **không thay thế** chứng cứ giao dịch thanh toán; nếu có thu tiền thật, cần luồng thanh toán và bất biến riêng.

## 7. Thiết kế EnrollmentLimitPolicy cho hai hạn mức

Trong ví dụ tồn tại **hai ràng buộc độc lập**:

1. Tổng enrollment `ACTIVE` của một khóa **không vượt capacity**.
2. Số enrollment `ACTIVE` của học viên **không vượt 3** trên toàn nền tảng.

Một domain policy có thể đánh giá snapshot của hai con số và trả lý do từ chối rõ ràng:

```ts
// domain/EnrollmentLimitPolicy.ts
export type LimitReason = "COURSE_FULL" | "LEARNER_LIMIT_REACHED";

export type LimitFacts = Readonly<{
  courseCapacity: number;
  courseActiveCount: number;
  learnerActiveCount: number;
  learnerMaxActive: number;
}>;

export type LimitAssessment = Readonly<{
  accepted: boolean;
  reasons: ReadonlyArray<LimitReason>;
}>;

export class EnrollmentLimitPolicy {
  assess(f: LimitFacts): LimitAssessment {
    const values = [
      f.courseCapacity,
      f.courseActiveCount,
      f.learnerActiveCount,
      f.learnerMaxActive
    ];

    if (!values.every((n) => Number.isSafeInteger(n) && n >= 0) ||
        f.courseActiveCount > f.courseCapacity ||
        f.learnerActiveCount > f.learnerMaxActive) {
      // Snapshot bất hợp lệ là lỗi dữ liệu, không phải "hết chỗ".
      throw new Error("INVALID_LIMIT_SNAPSHOT");
    }

    const reasons: LimitReason[] = [];
    if (f.courseActiveCount >= f.courseCapacity) {
      reasons.push("COURSE_FULL");
    }
    if (f.learnerActiveCount >= f.learnerMaxActive) {
      reasons.push("LEARNER_LIMIT_REACHED");
    }

    return {
      accepted: reasons.length === 0,
      reasons
    };
  }
}
```

Dữ kiện `learnerMaxActive = 3` nên đến từ **chính sách miền đã kiểm soát**, không phải trường tự do trong HTTP request. Nếu có nhiều gói thành viên với hạn mức khác nhau, có thể đặt `MembershipLimitPolicy` trả giới hạn hợp lệ rồi truyền vào `EnrollmentLimitPolicy`.

### 7.1. Ví dụ đánh giá

| `capacity` | `courseActiveCount` | `learnerActiveCount` | Kết quả |
| ---: | ---: | ---: | --- |
| 40 | 39 | 2 | Chấp nhận, còn một chỗ và còn một lượt theo hạn mức cá nhân |
| 40 | 40 | 2 | `COURSE_FULL` |
| 40 | 39 | 3 | `LEARNER_LIMIT_REACHED` |
| 40 | 40 | 3 | Cả hai lý do |
| 40 | 41 | 2 | **Lỗi dữ liệu/invariant**, không trả đơn thuần “hết chỗ” |

Policy này **không tự giữ chỗ**. Nó chỉ trả quyết định khi nhận snapshot. Nếu con số thay đổi sau khi kiểm tra, quyết định có thể không còn áp dụng — đó là vấn đề nhất quán cần xử lý ở use case và adapter.

### 7.2. Đăng ký trùng phải được xử lý trước hạn mức

Giả sử học viên đã đăng ký khóa và hiện đã chiếm đủ 3 hạn mức. Nếu client gửi lại đúng yêu cầu, hệ thống nên trả `already_registered` theo BR-06, không báo “đã vượt hạn mức” hay tăng số chỗ lần nữa. Đây là **thứ tự nghiệp vụ** mà use case phải quy định rõ.

Tuy nhiên, kiểm tra trùng bằng `findExisting()` riêng rồi `insert()` riêng có thể bị race nếu không có transaction/unique constraint. Quyết định “đã đăng ký” vẫn cần đọc từ nguồn nhất quán.

## 8. Tổ hợp thành một DomainRegistrationPolicy

Eligibility, limit và pricing có lý do thay đổi khác nhau, nhưng application cần một **quyết định ghi danh** nhất quán. Một domain service/policy có thể tổ hợp chúng mà không tự truy cập hạ tầng.

```ts
// domain/DomainRegistrationPolicy.ts
import type { Specification } from "./specifications";
import type { EligibilityFacts, EligibilityReason } from "./eligibility";
import {
  EnrollmentLimitPolicy,
  type LimitFacts,
  type LimitReason
} from "./EnrollmentLimitPolicy";
import {
  PricingPolicy,
  type PricingFacts,
  type PriceQuote
} from "./PricingPolicy";

export type RegistrationFacts = Readonly<{
  eligibility: EligibilityFacts;
  limits: LimitFacts;
  pricing: PricingFacts;
}>;

export type RegistrationRejection = EligibilityReason | LimitReason;

export type RegistrationDecision =
  | Readonly<{ allowed: true; quote: PriceQuote }>
  | Readonly<{
      allowed: false;
      reasons: ReadonlyArray<RegistrationRejection>;
    }>;

export class DomainRegistrationPolicy {
  constructor(
    private readonly eligibility: Specification<EligibilityFacts>,
    private readonly limitPolicy: EnrollmentLimitPolicy,
    private readonly pricingPolicy: PricingPolicy
  ) {}

  decide(f: RegistrationFacts): RegistrationDecision {
    const conditions = this.eligibility.assess(f.eligibility);
    const limits = this.limitPolicy.assess(f.limits);
    const reasons = [...conditions.reasons, ...limits.reasons];

    if (reasons.length !== 0) {
      return { allowed: false, reasons };
    }

    return {
      allowed: true,
      quote: this.pricingPolicy.quote(f.pricing)
    };
  }
}
```

Đây là một **domain service thuần**: cùng dữ kiện đầu vào và cùng phiên bản quy tắc thì có cùng quyết định; nó không ghi dữ liệu, không gửi email, không gọi HTTP, không tạo transaction.

**Trade-off:** Tách từng policy dễ test và cho phép thay đổi chiến lược riêng. Nhưng không nhất thiết tạo một lớp `DomainRegistrationPolicy` nếu use case chỉ gọi hai hàm đơn giản và class tổng hợp không giúp diễn đạt quyết định nghiệp vụ. Điều quan trọng là chính sách **có owner và hợp đồng rõ**, không phải số lớp.

### 8.1. Vì sao không đơn giản gọi từng policy từ HTTP Controller?

Nếu tính giá trong controller HTTP còn kiểm tra hạn mức trong một SQL trigger và điều kiện tiên quyết nằm trong frontend, sẽ có nhiều cách hiểu cùng quy tắc. Một API khác hoặc message consumer có thể bỏ qua logic, rất khó kiểm thử và thay đổi.

Domain policy tập trung ý nghĩa của **điều kiện và quyết định**, application use case cung cấp cùng quy trình cho các inbound adapter. Adapter chỉ làm chuyển đổi, truy xuất và hiệu lực hóa thay đổi.

## 9. Ranh giới nhất quán: từ quyết định đúng đến ghi dữ liệu đúng

### 9.1. Vì sao đọc → kiểm tra → ghi chưa đủ?

Giả sử khóa còn **một chỗ**:

```mermaid
sequenceDiagram
    autonumber
    participant A as Yêu cầu A
    participant DB as Database
    participant B as Yêu cầu B

    A->>DB: Đọc activeCount = 39
    B->>DB: Đọc activeCount = 39
    A->>A: 39 < 40, được phép
    B->>B: 39 < 40, được phép
    A->>DB: INSERT enrollment
    B->>DB: INSERT enrollment
    Note over DB: Nếu không đồng bộ: activeCount = 41, VI PHẠM
```

Cả hai lần gọi `EnrollmentLimitPolicy.assess()` đều đúng với snapshot riêng. Sai lầm nằm ở **không bảo vệ khoảng giữa đọc và ghi**. Thêm nhiều unit test cho policy không tự giải quyết được race này.

Một ví dụ khác: học viên đang có 2 enrollment ACTIVE, gửi đồng thời yêu cầu đến **hai khóa khác nhau**. Chỉ khóa theo course ID sẽ không bảo đảm hạn mức **3 khóa** của học viên. Phải bảo vệ cả phạm vi dữ liệu mà hai ràng buộc phụ thuộc.

### 9.2. Chọn một chiến lược nhất quán rõ ràng

Với một PostgreSQL duy nhất, có thể dùng **transaction + khóa thích hợp + ràng buộc dữ liệu**:

1. Mở transaction.
2. Khóa hàng course và hàng learner trong **thứ tự nhất quán** giữa các đường ghi.
3. Đọc trạng thái và số lượng enrollment ACTIVE trong transaction sau khi đã khóa.
4. Kiểm tra đăng ký trùng, eligibility, limit và pricing trên snapshot được bảo vệ.
5. Insert hoặc chuyển trạng thái enrollment, lưu quote/version.
6. Commit. Nếu lỗi, rollback và không báo thành công.

Một cách khác có thể là **atomic conditional update** trên bộ đếm sức chứa cộng với unique constraint, nhưng vẫn phải bảo vệ hạn mức theo learner. Cần thiết kế đúng với isolation level và đường ghi thực tế của hệ lưu trữ, không mặc định mọi transaction đều tự ngăn race.

**Điều kiện đủ để locking có ý nghĩa:** tất cả đường thay đổi `capacity`, trạng thái `registrationOpen` hoặc enrollment liên quan phải tuân theo cùng cơ chế đồng bộ; nếu một job bypass lock, bất biến vẫn có thể bị phá.

### 9.3. Output port cho một phạm vi làm việc nhất quán

Application có thể sở hữu một port mô tả **khả năng giao dịch**, thay vì import `Prisma.TransactionClient` hoặc `pg.PoolClient` vào use case:

```ts
// application/ports.ts
import type { RegistrationFacts } from "../domain/DomainRegistrationPolicy";

export type EnrollmentDraft = Readonly<{
  id: string;
  learnerId: string;
  courseId: string;
  listPriceVnd: number;
  appliedDiscountPercent: number;
  discountVnd: number;
  feeToPayVnd: number;
  pricingPolicyVersion: string;
}>;

export interface RegistrationSession {
  findActive(
    learnerId: string,
    courseId: string
  ): Promise<{ enrollmentId: string } | null>;

  loadFacts(
    learnerId: string,
    courseId: string,
    nowMs: number
  ): Promise<RegistrationFacts | null>;

  insert(enrollment: EnrollmentDraft): Promise<void>;
}

export interface RegistrationUnitOfWork {
  withConsistentScope<T>(
    learnerId: string,
    courseId: string,
    operation: (session: RegistrationSession) => Promise<T>
  ): Promise<T>;
}

export interface Clock {
  nowEpochMilliseconds(): number;
}

export interface EnrollmentIdSource {
  newId(): string;
}
```

`withConsistentScope` là **hợp đồng có ý nghĩa**, không chỉ là wrapper cho một transaction chung chung. Adapter phải bảo vệ những hàng/phạm vi cần thiết để:

- Không vượt `capacity` khi hai người tranh chỗ.
- Không vượt hạn mức theo học viên khi một người ghi danh nhiều khóa cùng lúc.
- Không tạo đăng ký ACTIVE trùng cho cùng học viên/khóa.
- Quan sát trạng thái khóa và chính sách giá đủ nhất quán theo yêu cầu sản phẩm.

`loadFacts()` phải cung cấp các dữ kiện đã kiểm tra độ tin cậy, bao gồm `campaignDiscountPercent` được xác định bởi chiến dịch hợp lệ; không tin phần trăm do client nhập.

**Giới hạn của ví dụ:** Nếu dữ liệu xác minh/chiến dịch nằm ở dịch vụ khác, một PostgreSQL transaction **không thể khóa nguyên tử cả dịch vụ ngoài**. Cần thiết kế contract snapshot/version, reservation hoặc workflow có bù trừ/idempotency; không giả định gọi API bên ngoài trong transaction sẽ tạo nhất quán phân tán.

## 10. Use case điều phối policy và adapter

Với các port trên, use case có thể áp dụng chính sách trên một snapshot nhất quán trong transaction:

```ts
// application/RegisterForCourse.ts
import type {
  Clock, EnrollmentIdSource, RegistrationUnitOfWork
} from "./ports";
import type {
  DomainRegistrationPolicy, RegistrationRejection
} from "../domain/DomainRegistrationPolicy";

export type RegisterCommand = Readonly<{
  learnerId: string; // nguồn: principal đã xác thực
  courseId: string;
}>;

export type RegisterResult =
  | { kind: "created"; enrollmentId: string; feeToPayVnd: number }
  | { kind: "already_registered"; enrollmentId: string }
  | { kind: "course_not_found" }
  | { kind: "rejected"; reasons: ReadonlyArray<RegistrationRejection> };

export class RegisterForCourse {
  constructor(
    private readonly uow: RegistrationUnitOfWork,
    private readonly policy: DomainRegistrationPolicy,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdSource
  ) {}

  async execute(command: RegisterCommand): Promise<RegisterResult> {
    if (!command.learnerId.trim() || !command.courseId.trim()) {
      throw new Error("INVALID_REGISTER_COMMAND");
    }

    return this.uow.withConsistentScope(
      command.learnerId,
      command.courseId,
      async (session): Promise<RegisterResult> => {
        const existing = await session.findActive(
          command.learnerId,
          command.courseId
        );
        if (existing) {
          return {
            kind: "already_registered",
            enrollmentId: existing.enrollmentId
          };
        }

        const nowMs = this.clock.nowEpochMilliseconds();
        const facts = await session.loadFacts(
          command.learnerId, command.courseId, nowMs
        );
        if (!facts) return { kind: "course_not_found" };

        const decision = this.policy.decide(facts);
        if (!decision.allowed) {
          return { kind: "rejected", reasons: decision.reasons };
        }

        const id = this.ids.newId();
        await session.insert({
          id,
          learnerId: command.learnerId,
          courseId: command.courseId,
          listPriceVnd: decision.quote.listPrice.dong,
          appliedDiscountPercent: decision.quote.appliedPercent,
          discountVnd: decision.quote.discount.dong,
          feeToPayVnd: decision.quote.payable.dong,
          pricingPolicyVersion: decision.quote.policyVersion
        });

        return {
          kind: "created",
          enrollmentId: id,
          feeToPayVnd: decision.quote.payable.dong
        };
      }
    );
  }
}
```

Trong mã minh họa, `RegistrationSession.insert()` phải **chờ đến khi giao dịch commit thành công** theo hợp đồng của `withConsistentScope`; nếu commit thất bại, Promise của port phải reject và use case **không** trả thành công.

Những điểm quan trọng:

- **Ứng dụng điều phối**; nó không import SQL, HTTP client hay framework DI.
- **DomainRegistrationPolicy** quyết định được phép và báo giá; nó không tự tạo enrollment trong DB.
- **RegistrationUnitOfWork** là output port bảo vệ điều kiện nhất quán, adapter hiện thực chi tiết.
- **Clock** là port để test mốc thời gian; không hard-code `Date.now()` trong mỗi specification.
- **IdSource** được inject để test định danh ổn định.
- Trường hợp đã ACTIVE được xử lý **trước** việc đánh giá hạn mức, đúng với BR-06.

Đối với hệ thống thật, nếu `insert()` có thể gặp trùng do request/idempotency key hoặc collision ID, adapter phải phân loại lỗi và use case có chiến lược retry/thất bại phù hợp. Không được bắt mọi exception rồi trả `already_registered`.

### 10.1. Hạn mức cấp chỗ và giá phải nhất quán với thời điểm chốt

Nếu việc “xem báo giá” diễn ra trước khi người dùng nhấn xác nhận, giá có thể thay đổi giữa hai thời điểm. Có hai chiến lược phổ biến:

- **Reprice khi ghi danh:** báo giá trước là dự kiến; khi xác nhận, tính lại và yêu cầu người dùng chấp nhận nếu giá thay đổi.
- **Giữ giá có hạn:** phát một quote có ID, phiên bản, hạn sử dụng và chính sách reservation; xác nhận quote trong thời hạn.

Ví dụ của bài chọn **tính và chốt giá khi ghi danh**, không ngầm hứa mọi giá hiển thị trước đó còn hiệu lực. Nếu sản phẩm có thanh toán, cần bổ sung use case/payment boundary và xử lý các trạng thái thanh toán một cách riêng biệt.

## 11. Composition root và chiều phụ thuộc

Một cách tổ chức source:

```text
src/
├── domain/
│   ├── MoneyVnd.ts
│   ├── PricingPolicy.ts
│   ├── EnrollmentLimitPolicy.ts
│   ├── specifications.ts
│   ├── eligibility.ts
│   ├── registrationEligibility.ts
│   └── DomainRegistrationPolicy.ts
├── application/
│   ├── ports.ts
│   └── RegisterForCourse.ts
├── adapters/
│   ├── inbound/RegisterController.ts
│   ├── persistence/PostgresRegistrationUnitOfWork.ts
│   └── clock/SystemClock.ts
└── bootstrap/main.ts
```

Đồ thị import cần đi **từ ngoài vào trong**:

```mermaid
flowchart TB
    Domain["Domain: policies + specifications"]
    App["Application: RegisterForCourse + ports"]
    Http["HTTP adapter"]
    Db["Postgres UoW adapter"]
    Clock["SystemClock adapter"]
    Root["Composition root"]

    App -->|"import"| Domain
    Http -->|"import"| App
    Db -->|"implements port"| App
    Db -->|"dùng kiểu domain"| Domain
    Clock -->|"implements port"| App
    Root -->|"wiring"| Domain
    Root -->|"wiring"| App
    Root -->|"wiring"| Http
    Root -->|"wiring"| Db
    Root -->|"wiring"| Clock
```

Mũi tên ở đây thể hiện **dependency của mã nguồn**. Việc use case chạy và gọi object `PostgresRegistrationUnitOfWork` qua interface không tạo import trực tiếp từ application sang adapter.

Phần wiring minh họa:

```ts
// bootstrap/main.ts — đoạn ghép, không phải ứng dụng hoàn chỉnh
const policy = new DomainRegistrationPolicy(
  registrationEligibility,
  new EnrollmentLimitPolicy(),
  new PricingPolicy()
);

const uow: RegistrationUnitOfWork =
  new PostgresRegistrationUnitOfWork(pgPool);

const clock: Clock = new SystemClock();
const idSource: EnrollmentIdSource = new UuidEnrollmentIdSource();

const registerForCourse = new RegisterForCourse(
  uow, policy, clock, idSource
);

httpServer.post(
  "/courses/:courseId/enrollments",
  makeRegisterController(registerForCourse)
);
```

`pgPool`, `httpServer`, các adapter và `makeRegisterController` đại diện cho thành phần ở lớp ngoài cần được triển khai/cấu hình trong ứng dụng thực. Đoạn code này tập trung vào **nguyên tắc lắp ghép**: chính sách miền được truyền vào application, và implementation của các port được quyết định ở composition root.

### 11.1. Domain policy có cần interface riêng không?

Không nhất thiết. Nếu chỉ có một chiến lược giá đã được chốt, application có thể phụ thuộc vào class `PricingPolicy` thuộc domain mà không vi phạm Dependency Rule. Một interface như `PriceCalculationPolicy` có ích khi:

- Có nhiều chiến lược giá được lựa chọn thực sự theo miền/phiên bản.
- Policy cần được thay thế linh hoạt với hợp đồng ổn định.
- Có sự khác biệt về implementation nhưng chung ngữ nghĩa đầu vào/đầu ra.

Không tạo `IPricingPolicy`, `IPricingPolicyFactory`, `IPolicyResolver` chỉ để biến một phép tính mười dòng thành chuỗi nhiều lớp.

## 12. Kiểm thử Specification, Policy và Transaction ở các cấp khác nhau

### 12.1. Unit test cho điều kiện

```ts
// Test minh họa; giả sử các lớp đã được import từ domain.
const facts: EligibilityFacts = {
  accountVerified: true,
  coursePublished: true,
  registrationOpen: true,
  registrationOpensAtMs: Date.parse("2026-11-01T00:00:00Z"),
  courseStartsAtMs: Date.parse("2027-01-01T00:00:00Z"),
  nowMs: Date.parse("2026-12-10T00:00:00Z"),
  requiredCourseIds: ["intro"],
  completedCourseIds: ["intro", "testing"]
};

const accepted = registrationEligibility.assess(facts);
console.assert(accepted.accepted === true);

const missing = registrationEligibility.assess({
  ...facts, completedCourseIds: []
});
console.assert(missing.reasons.includes("PREREQUISITE_MISSING"));

const atStart = registrationEligibility.assess({
  ...facts, nowMs: facts.courseStartsAtMs
});
console.assert(atStart.reasons.includes("REGISTRATION_CLOSED"));
```

Đặc biệt kiểm thử chính xác các ranh giới: `now = registrationOpensAt` **được phép**; `now = startsAt` **bị từ chối**. Dùng timestamp UTC cố định, tránh test dựa vào “ngày hôm nay” rồi trở nên không ổn định.

### 12.2. Unit test cho giá và hạn mức

```ts
const price = new PricingPolicy();
const fullDiscount = price.quote({
  listPrice: MoneyVnd.ofDong(1_200_000),
  memberTier: "PLUS",
  campaignDiscountPercent: 15
});
console.assert(fullDiscount.appliedPercent === 20);
console.assert(fullDiscount.payable.dong === 960_000);

const standard = price.quote({
  listPrice: MoneyVnd.ofDong(1_200_000),
  memberTier: "STANDARD",
  campaignDiscountPercent: 0
});
console.assert(standard.payable.dong === 1_200_000);

const limit = new EnrollmentLimitPolicy();
console.assert(limit.assess({
  courseCapacity: 40,
  courseActiveCount: 39,
  learnerActiveCount: 2,
  learnerMaxActive: 3
}).accepted === true);

const full = limit.assess({
  courseCapacity: 40,
  courseActiveCount: 40,
  learnerActiveCount: 3,
  learnerMaxActive: 3
});
console.assert(full.reasons.includes("COURSE_FULL"));
console.assert(full.reasons.includes("LEARNER_LIMIT_REACHED"));
```

Bổ sung test giá có phần lẻ khi chia phần trăm, ví dụ `101 VND × 15%` để khẳng định phép **làm tròn xuống** được áp dụng nhất quán; test `MoneyVnd` từ chối âm và giá trị ngoài phạm vi; test campaign hết hạn không được áp dụng (với đúng dữ kiện cấu hình).

### 12.3. Unit test cho use case với fake port

Một fake của `RegistrationUnitOfWork` có thể truyền snapshot cố định và ghi lại `EnrollmentDraft`:

```ts
// Ví dụ dùng fake; logic transaction của fake chỉ mô phỏng lời gọi.
const inserted: EnrollmentDraft[] = [];

const session: RegistrationSession = {
  findActive: async () => null,
  loadFacts: async () => ({
    eligibility: facts,
    limits: {
      courseCapacity: 40,
      courseActiveCount: 39,
      learnerActiveCount: 2,
      learnerMaxActive: 3
    },
    pricing: {
      listPrice: MoneyVnd.ofDong(1_200_000),
      memberTier: "PLUS",
      campaignDiscountPercent: 15
    }
  }),
  insert: async (enrollment) => { inserted.push(enrollment); }
};

const fakeUow: RegistrationUnitOfWork = {
  withConsistentScope: async (_learner, _course, work) => work(session)
};

const useCase = new RegisterForCourse(
  fakeUow,
  policy,
  { nowEpochMilliseconds: () => facts.nowMs },
  { newId: () => "enr-100" }
);

const result = await useCase.execute({
  learnerId: "learner-42",
  courseId: "course-clean-101"
});

console.assert(result.kind === "created");
console.assert(inserted.length === 1);
console.assert(inserted[0].listPriceVnd === 1_200_000);
console.assert(inserted[0].appliedDiscountPercent === 20);
console.assert(inserted[0].discountVnd === 240_000);
console.assert(inserted[0].feeToPayVnd === 960_000);
```

Ở snippet này `policy` là đối tượng `DomainRegistrationPolicy` được ghép ở mục 11. Test có thể khởi tạo chính policy đó trực tiếp.

**Cảnh báo về phạm vi test:** Fake không có khóa DB, không tạo contention và không đảm bảo transaction. Unit test chỉ chứng minh điều phối trong những dữ kiện đã dựng, **không** chứng minh BR-10.

### 12.4. Integration/contract test với database thật

| Tình huống | Điều phải chứng minh |
| --- | --- |
| Một học viên đăng ký, còn chỗ | Có đúng một enrollment ACTIVE và quote được chốt đúng |
| Gửi lại cùng học viên/khóa | Trả `already_registered`, không tạo enrollment thứ hai |
| Hai học viên tranh **một chỗ cuối** | Không vượt `capacity`; tối đa một tạo mới thành công |
| Một học viên đồng thời đăng ký **hai khóa** khi chỉ còn một suất theo hạn mức cá nhân | Không vượt `learnerMaxActive` |
| Quản trị viên đóng khóa đúng lúc có đăng ký | Kết quả tương thích thứ tự commit và dữ liệu nhất quán |
| Một bước ghi hoặc commit thất bại | Transaction rollback; không báo `created` giả |
| Campaign/trạng thái thành viên thay đổi khi đang giao dịch | Áp dụng chính sách snapshot/version đã thống nhất |
| Test use case không có database | Domain/application vẫn kiểm thử được với fake ports |

Nếu triển khai bằng nhiều storage hoặc service, cần kiểm thử retry, idempotency, bù trừ và lỗi từng phần. Không nên gắn nhãn “transactional” cho một workflow phân tán nếu chưa có thiết kế bảo đảm thật.

### 12.5. Kiểm thử kiến trúc

Ràng buộc đồ thị import:

```text
domain/**       → không import application/**, adapters/**, bootstrap/**
application/**  → có thể import domain/** và port của mình;
                  không import PostgreSQL, ORM, HTTP framework
adapters/**     → có thể import application/**, domain/** theo hợp đồng
bootstrap/**    → được phép biết implementation cụ thể để wiring
```

Có thể dùng ESLint import restrictions hoặc công cụ dependency graph trong CI. Cần kiểm tra cả alias, barrel re-export và `import type`. TypeScript compile thành công không tự bảo đảm Dependency Rule.

## 13. Những bẫy khi thiết kế policy và specification

| Dấu hiệu | Vì sao có vấn đề? | Cách xử lý |
| --- | --- | --- |
| `PricingPolicy` tự gọi HTTP pricing API | Domain phụ thuộc hạ tầng, khó kiểm thử và dễ timeout | Port tải dữ kiện tin cậy; policy tính từ snapshot |
| Controller tính 10%/15%/20% | Quy tắc bị gắn giao thức, dễ bị bỏ qua bởi CLI/queue | Đưa phép tính vào domain policy |
| Specification vừa check vừa `save()` | Predicate mang side effect, ghép AND/OR gây kết quả khó đoán | Specification chỉ đánh giá, effect thuộc use case/port |
| Chỉ kiểm tra số chỗ bằng `COUNT(*)` trước `INSERT` | Dễ race khi nhiều yêu cầu đồng thời | Transaction/lock/atomic reservation + integration test |
| Bảo vệ quota khóa nhưng không khóa quota học viên | Hai request vào hai khóa có thể vượt hạn mức cá nhân | Đồng bộ cả phạm vi learner và course |
| `activeCount > capacity` bị trả là `COURSE_FULL` | Che giấu dữ liệu sai/invariant bị phá | Báo lỗi dữ liệu, có cơ chế khắc phục/giám sát |
| Frontend gửi `discountPercent` và backend tin ngay | Client có thể tự giảm giá | Lấy chiến dịch và mức giá từ nguồn tin cậy |
| Dùng `number` tiền thập phân thiếu quy tắc làm tròn | Sai lệch giá và đối soát | Money VO, đơn vị nhỏ nhất và rounding cụ thể |
| Policy đọc `Date.now()` bên trong từng specification | Test không ổn định; các bước nhìn thời gian khác nhau | Clock port; truyền một mốc thời gian tại boundary |
| Một lớp `BusinessRuleManager` hàng nghìn dòng | Trộn chính sách, khó có owner và test rõ | Tách pricing, eligibility, limits theo lý do thay đổi |
| Specification ghép OR làm “bỏ qua” quyền truy cập | Có thể rò dữ liệu/cho phép hành động sai | Quyền được kiểm tra rõ, chỉ OR khi nghiệp vụ cho phép |
| Giá đã chốt lại được tính từ chính sách mới khi hiển thị hóa đơn | Mất tính nhất quán lịch sử | Lưu giá/chiết khấu/version tại quyết định đăng ký |
| Mỗi điều kiện nhỏ đều có interface, factory, adapter riêng | Overengineering, nhiều code chuyển tiếp | Tách khi có ngữ nghĩa hoặc nguyên nhân thay đổi độc lập |

## 14. Quy trình thiết kế từ yêu cầu đến policy

Một quy trình thực tế gồm tám bước:

1. **Thu thập kịch bản nghiệp vụ:** học viên ghi danh, chiến dịch chạy, giới hạn chỗ, gửi yêu cầu đồng thời.
2. **Chốt business rules và ngoại lệ:** viết rõ BR-01…BR-10, ưu tiên đăng ký trùng, thời điểm bắt đầu, cách cộng ưu đãi.
3. **Xác định chủ sở hữu từng quy tắc:** entity cho invariant nội tại; specification cho điều kiện; policy cho tính giá/hạn mức; application cho orchestration.
4. **Định nghĩa dữ kiện cần thiết:** dùng domain types, Money VO, snapshot đã xác thực; không đưa SQL/HTTP DTO vào chữ ký policy.
5. **Viết policy thuần và unit tests:** Given–When–Then cho trường hợp bình thường, lỗi, biên thời gian và giá.
6. **Thiết kế consistency boundary:** xác định dữ kiện nào phải cùng snapshot/giao dịch, những writer nào cần tuân thủ lock hoặc optimistic concurrency.
7. **Triển khai port và adapter:** DB transaction, external campaign adapter, clock, id generator; tổ chức DI tại composition root.
8. **Kiểm thử tích hợp và kiểm soát import:** concurrency, rollback, dữ liệu lỗi, đúng Dependency Rule và hợp đồng API.

### Một bản mô tả quy tắc đủ để bàn giao

```text
POLICY: Ghi danh khóa học trả phí (registration-v1)
ACTOR: Học viên đã xác thực
INPUT FACTS:
  verified, published, registrationOpen, opensAt, startsAt,
  completedPrerequisites, requiredPrerequisites,
  capacity, activeSeats, activeEnrollmentsOfLearner,
  learnerMaxActive, listPriceVnd, membershipTier,
  approvedCampaignDiscountPercent
OUTPUT:
  allowed / rejected(reason codes)
  khi allowed: PriceQuote(payable, discount, policyVersion)
INVARIANTS:
  activeSeats <= capacity
  activeEnrollmentsOfLearner <= learnerMaxActive
  mỗi cặp learner/course tối đa một ACTIVE
BOUNDARY:
  kiểm tra và ghi nguyên tử theo phạm vi course + learner
ERRORS:
  dữ liệu không hợp lệ khác với lỗi từ chối nghiệp vụ
  lỗi hạ tầng khác với hết chỗ
ACCEPTANCE:
  happy path, prerequisite thiếu, khóa đóng, full capacity,
  giới hạn cá nhân, campaign expiry, retry, concurrency,
  rollback và đúng giá đã chốt
```

Đặc tả như trên giúp nhóm phát triển, QA và vận hành nhận ra **điều gì cần bảo vệ**, trong khi SQL, ORM, API và cơ chế transaction được lựa chọn sau.

## 15. Bài tập và câu hỏi tự kiểm tra

### Bài tập 1 — Tách class theo trách nhiệm

Một class `EnrollmentService` hiện gọi REST catalog, đọc database, kiểm tra môn tiên quyết, tính giá và gửi email. Hãy tách thành domain policy/specification, application use case, output ports, outbound adapters và composition root. Vẽ mũi tên import đúng Dependency Rule.

### Bài tập 2 — Viết Specification OR có chủ đích

Khóa học cho phép ghi danh khi học viên **đã hoàn thành Intro** **hoặc** có chứng chỉ tương đương được trường công nhận. Hãy mô tả `AnyOf` phù hợp, giữ các điều kiện tài khoản xác minh, published và window ở ngoài OR. Giải thích vì sao `verified OR certificate` có thể là lỗi bảo mật.

### Bài tập 3 — Thay đổi chính sách chiết khấu

Nhóm kinh doanh chuyển sang “PLUS giảm 12%, campaign giảm 8%, trần tổng 18%”. Hãy chỉ ra phần policy và test cần cập nhật; vì sao quote cũ phải giữ `policyVersion` và giá đã chốt thay vì tự tính lại theo quy tắc mới?

### Bài tập 4 — Thử nghiệm concurrency

Khóa có `capacity = 100`, hiện có 99 enrollment ACTIVE. Hai yêu cầu đồng thời đến từ hai học viên. Thiết kế integration test chạy với DB thật, mô tả điểm đồng bộ và bất biến phải assert sau khi hai transaction hoàn tất.

Mở rộng: học viên đang có hai lượt ACTIVE, đồng thời đăng ký hai khóa khác nhau. Vì sao chỉ khóa theo `courseId` không đủ?

### Bài tập 5 — Phân biệt lỗi nghiệp vụ và lỗi dữ liệu

Nếu `courseActiveCount = 41` trong khi `capacity = 40`, có nên trả `COURSE_FULL` cho mọi yêu cầu và coi xong không? Hãy xác định hành vi của policy, adapter và hệ thống giám sát thích hợp.

### Bài tập 6 — Điều kiện thời gian

Chiến dịch hợp lệ từ 08:00 đến trước 12:00 UTC. Viết test tại đúng `08:00:00`, đúng `12:00:00`, ngay trước và ngay sau. Nêu rõ vì sao nên đưa `nowMs` vào facts thay vì gọi `Date.now()` ở nhiều nơi.

### Câu hỏi kiểm tra nhanh

1. **Specification có bắt buộc là một class không?** Không; một hàm thuần có tên rõ nghĩa cũng có thể thể hiện điều kiện.
2. **Domain service có được phụ thuộc ORM không?** Không trong cấu trúc Clean Architecture minh họa; cần port/adapter để giữ chính sách độc lập hạ tầng.
3. **Có phải mọi quy tắc đều đưa vào domain service?** Không; bất biến của một entity nên ưu tiên ở entity nếu phù hợp.
4. **Policy tính giá có cần biết HTTP status không?** Không; presenter/controller ánh xạ outcome sang HTTP.
5. **Policy hạn mức pass có đảm bảo ghi không vượt capacity không?** Không, nếu snapshot không được bảo vệ bởi transaction/cơ chế nguyên tử.
6. **Học viên đã đăng ký được gửi lại yêu cầu có bị báo full không?** Theo ví dụ, không; trả `already_registered` trước khi kiểm tra chỗ.
7. **Tại sao quote cần version?** Để giải thích và bảo toàn quyết định đã chốt khi quy tắc thay đổi.
8. **Có thể dùng cùng policy qua HTTP và queue consumer không?** Có, nếu cả hai nhập dữ kiện và sử dụng application boundary đúng hợp đồng.
9. **Hạn mức nhiều phạm vi có thể chỉ khóa một row khóa học không?** Không đủ khi còn hạn mức theo học viên trên nhiều khóa.
10. **Khi nào nên tạo policy interface?** Khi có nhiều chiến lược thực sự cần tráo đổi và hợp đồng ổn định; không chỉ để thêm lớp.

## 16. Checklist review trước khi đưa policy vào production

- **Quy tắc đã được stakeholder xác nhận?** Có mã BR và giải thích trường hợp ưu tiên/ngoại lệ.
- **Specification thuần?** Cùng dữ kiện → cùng kết quả, không I/O và không side effect.
- **Tính giá chính xác?** Đơn vị tiền, trần ưu đãi, làm tròn, giá không âm và version được quy định.
- **Snapshot tin cậy?** Hạng thành viên, campaign, quota và danh tính không do client tùy ý quyết định.
- **Các mốc thời gian rõ?** Tính timezone, khoảng đóng/mở và đồng hồ kiểm thử được.
- **Dữ liệu sai khác với business rejection?** Không che lỗi dữ liệu bằng `COURSE_FULL` hoặc `REGISTRATION_CLOSED`.
- **Có bảo vệ concurrency?** Course quota, learner quota, uniqueness và mọi writer cùng tuân thủ cơ chế bảo vệ.
- **Đã phân chia trách nhiệm?** Domain quyết định, use case điều phối, adapter thực thi, bootstrap lắp ghép.
- **Có test ở đúng mức?** Unit policy, integration transaction, end-to-end và architecture import checks.
- **Có lưu dấu quyết định?** Giá, ưu đãi, version và outcome đủ để giải thích lại.
- **Có xử lý hệ thống phân tán nếu cần?** Không giả định transaction cục bộ bao phủ được API/service ngoài.

**Kết luận:** Policy và specification giúp biến quy tắc **tính giá, hạn mức và điều kiện** thành những hợp đồng miền rõ ràng, tái sử dụng được và dễ kiểm thử. **Specification** trả lời liệu dữ kiện thỏa điều kiện; **policy/domain service** đưa ra quyết định và phép tính; **application use case** phối hợp chúng với giao dịch, còn **adapter** đảm nhận chi tiết HTTP/SQL/framework. Thiết kế đúng Dependency Rule nhưng vẫn phải kiểm tra **tính nguyên tử và tính nhất quán** ở nơi ghi dữ liệu: một phép kiểm tra thuần đúng không tự ngăn race condition.
