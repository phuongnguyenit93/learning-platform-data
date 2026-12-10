# Kiểm soát phụ thuộc giữa quy tắc miền và các module nghiệp vụ liên quan

## 1. Vấn đề: một quy tắc cần thông tin từ nhiều module

Trong Clean Architecture, **Dependency Rule** yêu cầu các phụ thuộc mã nguồn hướng vào phía chính sách nghiệp vụ. Entity, Value Object và Domain Service thuộc phần lõi mô tả **điều gì đúng theo miền**; controller, database, framework và các hệ thống tích hợp là chi tiết ở phía ngoài.

Khi hệ thống phát triển, quy tắc nghiệp vụ hiếm khi chỉ cần dữ liệu của một class. Ví dụ, để tính **học phí cuối cùng** của một học viên, hệ thống có thể cần:

- Giá cơ bản và khả năng áp dụng ưu đãi của khóa học do **Catalog** sở hữu.
- Quyền lợi học phí của học viên do **Membership** sở hữu.
- Quy tắc áp dụng ưu đãi, giới hạn mức giảm và cách làm tròn do **Pricing** sở hữu.
- Quy trình lấy dữ liệu và lập báo giá do **Pricing Application** điều phối; **HTTP adapter** chuyển output sang giao thức.

Nếu class tính học phí import trực tiếp repository của Catalog, service HTTP của Membership và model ORM của Enrollment, quy tắc tính giá sẽ phụ thuộc vào nhiều module kỹ thuật, khó kiểm thử và dễ tạo **phụ thuộc vòng**. Nhưng nếu cắt tất cả những module đó ra, domain service lấy thông tin gì để tính?

Giải pháp là **tách việc lấy thông tin khỏi quyết định nghiệp vụ**, xác định **quyền sở hữu từng quy tắc**, và để các module liên quan giao tiếp qua **hợp đồng do phía sử dụng định nghĩa hoặc cùng thống nhất**.

Sau bài học, người học có thể:

1. Phân biệt **Domain Service**, **Entity/Value Object** và **Application Service**.
2. Xác định module sở hữu quy tắc khi nghiệp vụ cần dữ liệu từ nhiều module.
3. Thiết kế domain service theo kiểu thuần hoặc qua abstraction ở phía trong mà không phụ thuộc ORM, HTTP hay implementation module khác.
4. Sử dụng port, adapter và lớp chống ăn mòn (*anti-corruption layer*) để bảo vệ mô hình miền.
5. Kiểm thử quy tắc liên module, đồng thời đánh giá tính nhất quán và thay đổi hợp đồng khi các module được triển khai độc lập.

## 2. Domain Service nằm ở đâu và làm việc gì?

**Domain Service** diễn đạt một **hành vi hoặc quyết định nghiệp vụ** không thuộc tự nhiên về một entity hay Value Object riêng lẻ. Trong Domain-Driven Design (DDD), một domain service thường **không có identity hay vòng đời trạng thái riêng**, khác entity; nó có thể nhận nhiều đối tượng miền làm đầu vào để áp dụng chính sách.

Không phải cứ một class có tên kết thúc bằng **Service** là domain service:

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Entity** | Bảo vệ bất biến và trạng thái của một đối tượng có identity | Enrollment kiểm tra trạng thái trước khi xác nhận |
| **Value Object** | Bảo vệ giá trị, equality và phép toán có ngữ nghĩa | Money cộng đúng loại tiền, CourseCode chuẩn hóa |
| **Domain Service** | Ra một quyết định nghiệp vụ trải trên nhiều khái niệm miền | TuitionPricingPolicy áp dụng quyền lợi hội viên vào giá khóa học |
| **Application Service / Use case** | Điều phối một tác vụ, gọi port để lấy/lưu dữ liệu và gọi chính sách | QuoteTuitionUseCase đọc giá, đọc quyền lợi, tính báo giá |
| **Interface Adapter** | Chuyển đổi giao thức và representation | MembershipBenefitAdapter đổi payload API thành dữ kiện mà Pricing hiểu |
| **Infrastructure Service** | Thực hiện chi tiết kỹ thuật bên ngoài | HTTP client, ORM repository, message publisher |

### Tiêu chí chọn vị trí của quy tắc

Hãy hỏi lần lượt:

1. **Đó là quy tắc chỉ liên quan trạng thái và hành vi của một entity?** Đưa vào entity nếu đúng.
2. **Đó là bất biến hoặc phép toán của một giá trị độc lập identity?** Cân nhắc Value Object.
3. **Đó là quyết định nghiệp vụ dùng nhiều khái niệm nhưng không có entity tự nhiên sở hữu toàn bộ?** Cân nhắc Domain Service.
4. **Đó là việc tải dữ liệu, kiểm tra quyền theo use case, mở transaction, lưu, gửi sự kiện hoặc chọn trình tự bước?** Đưa vào Application Service, qua port khi cần hạ tầng.
5. **Đó là việc chuyển JSON, field SQL, HTTP status hoặc SDK-specific error?** Đưa vào adapter.

Không nên tạo Domain Service để bọc mọi phương thức entity thành một “manager” lớn. Ngược lại, không ép một entity biết nội bộ của module khác chỉ để tránh thêm domain service.

## 3. Ba loại phụ thuộc cần được kiểm soát

### 3.1. Phụ thuộc mã nguồn

Ví dụ sau làm **Pricing** import trực tiếp các module và thư viện mà nó không nên biết:

~~~ts
// Cách tổ chức có coupling cao: domain policy đi tìm dữ liệu hạ tầng.
import { PrismaClient } from "@prisma/client";
import { MembershipHttpClient } from "../../membership/infrastructure/client";
import { CatalogRepository } from "../../catalog/infrastructure/repository";

export class PricingService {
  constructor(
    private readonly db: PrismaClient,
    private readonly memberships: MembershipHttpClient,
    private readonly catalog: CatalogRepository,
  ) {}

  // Nghiệp vụ, truy cập mạng và truy vấn database trộn lẫn.
}
~~~

Vấn đề không chỉ nằm ở số lần import. Một thay đổi ở schema ORM, endpoint Membership hoặc kết nối mạng có thể buộc sửa và kiểm thử lại lớp quyết định học phí. Các unit test không còn thực sự độc lập.

### 3.2. Phụ thuộc ngữ nghĩa nghiệp vụ

Ngay cả khi chỉ truyền các DTO thuần, hai module vẫn có thể ghép chặt nếu **module này tự suy đoán chính sách thuộc module kia**. Ví dụ, Pricing tự hiểu rằng Membership level **PREMIUM** luôn được giảm **15%** trong khi Membership có thể thay đổi quyền lợi theo thời gian.

Phải xác định rõ **ai sở hữu thông tin quyền lợi**, **ai sở hữu công thức học phí**, và hợp đồng nào bảo đảm ý nghĩa ổn định. Một interface có đúng hướng import chưa đủ nếu hai phía hiểu khác nhau về cùng một trường.

### 3.3. Phụ thuộc vận hành và nhất quán

Một domain service thuần có thể tính đúng từ hai snapshot, nhưng **snapshot có thể không còn mới**. Nếu Catalog vừa đổi giá hoặc Membership vừa hết hạn, một báo giá tính đúng công thức vẫn có thể không phù hợp để thu tiền.

Vì vậy phải tách hai câu hỏi:

- **Đúng theo giá trị đầu vào:** trách nhiệm của domain policy.
- **Đầu vào được lấy ở thời điểm nào, từ nguồn nào và có đủ bảo đảm để cam kết không:** trách nhiệm của use case, port và thiết kế nhất quán.

Ba loại phụ thuộc này cần được phân tích riêng; thay một class concrete bằng interface không tự giải quyết tất cả.

## 4. Ví dụ: chia quyền sở hữu giữa Catalog, Membership và Pricing

Giả sử nền tảng có các chính sách **minh họa**:

- **Catalog** sở hữu giá gốc bằng VND và cờ **khóa học cho phép ưu đãi hội viên**.
- **Membership** sở hữu quyền lợi học phí hiện hành của học viên, thể hiện bằng số **basis points (bps)**: 100 bps = 1%, 1.000 bps = 10%.
- **Pricing** sở hữu công thức áp dụng ưu đãi: chỉ giảm nếu khóa học cho phép, quyền lợi đang hiệu lực và mức giảm thực tế không vượt **1.500 bps (15%)**.
- **Pricing** quy định giảm giá theo đơn vị VND nguyên, **làm tròn xuống** khi kết quả phần chia không nguyên.
- **Enrollment** dùng kết quả báo giá để trình bày hoặc tiếp tục quy trình ghi danh; việc chốt giao dịch thực tế có những yêu cầu nhất quán riêng.

Quy tắc **giới hạn 15%** thuộc Pricing; tỷ lệ quyền lợi hội viên thuộc Membership; quyền cho phép ưu đãi của khóa học thuộc Catalog. Không nên để ba module giữ **ba bản sao** của công thức giảm học phí.

| Dữ kiện hoặc quyết định | Module sở hữu | Module được phép sử dụng thông qua |
| --- | --- | --- |
| Giá khóa học và cờ cho phép giảm | Catalog | Hợp đồng đọc dữ kiện khóa học |
| Quyền lợi hội viên hiện hành | Membership | Hợp đồng đọc quyền lợi học phí |
| Điều kiện áp dụng và trần 15% | Pricing | Domain service của Pricing |
| Cách tính và làm tròn tiền VND | Pricing | Kiểu giá trị và phép tính trong Pricing |
| Trình tự đọc dữ liệu, báo lỗi và trả báo giá | Application use case | Port cùng domain service |
| SQL, HTTP, xác thực dịch vụ và timeout | Adapters/infrastructure | Implementation port |

Trong hệ có bounded context tách biệt, Pricing **không cần import class Entity Membership** hoặc class Entity Course của Catalog. Nó chỉ cần **những dữ kiện phù hợp ngữ nghĩa mà chính sách tính học phí yêu cầu**. Những dữ kiện này được biểu diễn thành kiểu của Pricing và chuyển đổi ở adapter.

~~~mermaid
flowchart TB
    subgraph Inner["Pricing — vòng trong"]
      UseCase["QuoteTuitionUseCase<br/>Application"]
      Policy["TuitionPricingPolicy<br/>Domain Service"]
      CoursePort["CourseFeeReader<br/>Port do application sở hữu"]
      BenefitPort["MemberBenefitReader<br/>Port do application sở hữu"]
      Types["CourseFeeFacts / MemberBenefitFacts<br/>Kiểu miền của Pricing"]
      UseCase --> CoursePort
      UseCase --> BenefitPort
      UseCase --> Policy
      Policy --> Types
    end
    subgraph Outer["Vòng ngoài / adapters"]
      CatalogAdapter["CatalogFeeAdapter"]
      MemberAdapter["MembershipBenefitAdapter"]
      Bootstrap["Composition root"]
    end
    CatalogAdapter -.->|"implements"| CoursePort
    MemberAdapter -.->|"implements"| BenefitPort
    CatalogAdapter --> Catalog["Catalog module/API"]
    MemberAdapter --> Membership["Membership module/API"]
    Bootstrap --> UseCase
    Bootstrap --> CatalogAdapter
    Bootstrap --> MemberAdapter
~~~

Hướng gọi khi chạy có thể là **use case → port → adapter → module khác**; hướng phụ thuộc mã nguồn vẫn bảo vệ chính sách khi adapter import hợp đồng phía trong. Đây là sự kết hợp giữa **Dependency Rule** của Clean Architecture và **quyền sở hữu mô hình miền** của DDD.

## 5. Thiết kế Domain Service thuần bằng TypeScript

Chúng ta dùng TypeScript để minh họa mô hình tương tự khi triển khai bằng Java/Kotlin/C#. Đơn vị tiền trong ví dụ là **đồng VND nguyên**, biểu diễn bằng `bigint` nhằm tránh phép cộng nhân lớn bằng floating point. Các adapter chịu trách nhiệm chuyển sang định dạng JSON hoặc database tương thích; `JSON.stringify()` không hỗ trợ `bigint` trực tiếp.

File minh họa **src/pricing/domain/tuition-pricing.ts**:

~~~ts
export type CourseFeeFacts = Readonly<{
  courseId: string;
  baseFeeVnd: bigint;
  allowsMemberDiscount: boolean;
}>;

export type MemberBenefitFacts = Readonly<{
  isActive: boolean;
  tuitionDiscountBps: number;
}>;

export type TuitionQuote = Readonly<{
  courseId: string;
  baseFeeVnd: bigint;
  appliedDiscountBps: number;
  discountVnd: bigint;
  payableVnd: bigint;
}>;

export class PricingRuleError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

// 10.000 basis points = 100%; trần chính sách Pricing là 15%.
const MAX_MEMBER_DISCOUNT_BPS = 1_500;
const FULL_PERCENT_BPS = 10_000n;

export class TuitionPricingPolicy {
  quote(
    course: CourseFeeFacts,
    benefit: MemberBenefitFacts,
  ): TuitionQuote {
    if (!course.courseId.trim()) {
      throw new PricingRuleError("INVALID_COURSE_ID");
    }
    if (course.baseFeeVnd < 0n) {
      throw new PricingRuleError("NEGATIVE_BASE_FEE");
    }
    if (
      !Number.isInteger(benefit.tuitionDiscountBps) ||
      benefit.tuitionDiscountBps < 0 ||
      benefit.tuitionDiscountBps > 10_000
    ) {
      throw new PricingRuleError("INVALID_MEMBER_BENEFIT");
    }

    const allowed = course.allowsMemberDiscount && benefit.isActive;
    const appliedDiscountBps = allowed
      ? Math.min(benefit.tuitionDiscountBps, MAX_MEMBER_DISCOUNT_BPS)
      : 0;

    // Phép chia nguyên trên bigint làm tròn xuống với số không âm.
    const discountVnd =
      (course.baseFeeVnd * BigInt(appliedDiscountBps)) /
      FULL_PERCENT_BPS;

    return {
      courseId: course.courseId,
      baseFeeVnd: course.baseFeeVnd,
      appliedDiscountBps,
      discountVnd,
      payableVnd: course.baseFeeVnd - discountVnd,
    };
  }
}
~~~

Ở đây **domain service chỉ đưa ra quyết định nghiệp vụ**:

1. Kiểm tra dữ kiện cần thiết và tính hợp lệ của quyền lợi giảm giá.
2. Xác định được áp dụng hay không và mức giảm thực tế theo trần Pricing.
3. Tính giảm giá và học phí cần thanh toán, theo quy tắc làm tròn của miền.

Không có HTTP client, repository, framework DI, tài khoản truy cập database hay model của Catalog/Membership trong file domain này. `CourseFeeFacts` và `MemberBenefitFacts` là **ngôn ngữ đầu vào mà Pricing cần**, không phải các kiểu được import từ hệ thống bên ngoài.

**Giới hạn của ví dụ:** `Readonly` ở TypeScript bảo vệ việc gán qua hệ thống kiểu trong lúc phát triển, không tự đóng băng object khi chạy. Domain service không thay đổi các object đầu vào; nếu cần bất biến runtime giữa nhiều thành phần, có thể dùng cấu trúc bất biến, defensive copy hoặc các cơ chế tương ứng.

### 5.1. Vì sao domain service không tự tải dữ liệu?

Một thiết kế khác có thể cho domain service phụ thuộc vào **domain-level abstraction** để đọc thông tin. Điều đó có thể phù hợp nếu việc tìm kiếm là một phần bản chất của domain operation và interface vẫn thuộc vòng trong. Tuy vậy, trong ví dụ này phần tính toán thuần có lợi ích rõ rệt:

- Không có I/O hay thời gian chờ trong quyết định tính giá.
- Có thể kiểm thử công thức với những dữ kiện đơn giản.
- Quy tắc Pricing không biết một module được gọi cục bộ hay qua mạng.
- Use case là nơi phù hợp để quyết định khi nào đọc giá và quyền lợi.

**Không có quy tắc rằng mọi Domain Service bắt buộc là hàm thuần**, nhưng việc cho một domain service gọi trực tiếp HTTP/ORM thường làm mất ranh giới mong muốn. Nếu cần phụ thuộc, hãy xét chính xác vị trí sở hữu interface và ngữ nghĩa của nó.

## 6. Application Service điều phối các module qua port

File minh họa **src/pricing/application/quote-tuition.ts**:

~~~ts
import {
  TuitionPricingPolicy,
  type CourseFeeFacts,
  type MemberBenefitFacts,
  type TuitionQuote,
} from "../domain/tuition-pricing";

// Outbound ports do module sử dụng dữ kiện (Pricing) sở hữu.
export interface CourseFeeReader {
  findCourseFee(courseId: string): Promise<CourseFeeFacts | null>;
}

export interface MemberBenefitReader {
  getTuitionBenefit(learnerId: string): Promise<MemberBenefitFacts>;
}

export class QuoteTuitionError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export type QuoteTuitionCommand = Readonly<{
  courseId: string;
  learnerId: string;
}>;

export class QuoteTuitionUseCase {
  constructor(
    private readonly courses: CourseFeeReader,
    private readonly memberships: MemberBenefitReader,
    private readonly pricing: TuitionPricingPolicy,
  ) {}

  async execute(command: QuoteTuitionCommand): Promise<TuitionQuote> {
    if (!command.courseId.trim() || !command.learnerId.trim()) {
      throw new QuoteTuitionError("INVALID_QUOTE_COMMAND");
    }

    const course = await this.courses.findCourseFee(command.courseId);
    if (!course) {
      throw new QuoteTuitionError("COURSE_NOT_FOUND");
    }
    const benefit = await this.memberships.getTuitionBenefit(
      command.learnerId,
    );
    return this.pricing.quote(course, benefit);
  }
}
~~~

Use case chỉ **lấy dữ kiện qua port và yêu cầu domain service tính**; nó không chứa công thức trần 15%, không quyết định Membership trả quyền lợi gì và không biết tên endpoint Catalog.

Điều cần chú ý khi dùng port:

- **Người cần hành vi sở hữu yêu cầu hợp đồng:** `CourseFeeReader` và `MemberBenefitReader` nằm trong Pricing application. Module thực thi phía ngoài phải đáp ứng hợp đồng đó.
- **Không kéo implementation vào chữ ký:** tránh `Prisma.Course`, `AxiosResponse`, `GrpcMembershipReply` hoặc class DTO thuộc module khác ở port.
- **Nêu rõ trường hợp vắng dữ liệu:** ở ví dụ này khóa học không tồn tại là lỗi; quyền lợi membership được giả định luôn trả về dữ kiện hợp lệ, kể cả trường hợp không có hội viên: `{isActive: false, tuitionDiscountBps: 0}`. Đây phải là hợp đồng thực thi của adapter, không được tùy tiện coi timeout là “không có quyền lợi”.
- **Không chỉ đổi kiểu import:** nếu module Membership được sửa chính sách quyền lợi, phần chuyển đổi ở boundary và contract test có thể cần thay đổi theo, nhưng Domain Service Pricing chỉ đổi khi **quy tắc Pricing** thật sự đổi.

### Cấu trúc thư mục minh họa

~~~text
src/
  pricing/
    domain/
      tuition-pricing.ts           # Domain Service và dữ kiện Pricing
    application/
      quote-tuition.ts             # Use case và outbound ports
  adapters/
    catalog/
      catalog-fee-adapter.ts       # Chuyển hợp đồng Catalog sang Pricing
    membership/
      membership-benefit-adapter.ts
    http/
      quote-tuition-controller.ts  # Chuyển command/output từ HTTP
  bootstrap/
    main.ts                        # Lắp ghép các implementation
test/
  tuition-pricing.test.ts
  quote-tuition.test.ts
~~~

Tên thư mục không phải bản thân quy tắc kiến trúc. Điều cần bảo đảm bằng kiểm tra import là **Pricing domain/application không phụ thuộc vào adapter hoặc implementation các module khác**.

## 7. Anti-corruption layer chuyển mô hình giữa các module

Trong DDD, **anti-corruption layer (ACL)** giúp một bounded context sử dụng chức năng bên ngoài mà không phải đưa nguyên vẹn mô hình, thuật ngữ hoặc SDK của context kia vào miền của mình.

Một adapter có thể chứa thao tác mapping đơn giản; trong hệ thống lớn, ACL còn phải xử lý **khác biệt về ý nghĩa**, phiên bản dữ liệu, trạng thái không hỗ trợ và lỗi giao tiếp. Không nên sao chép cả entity Membership hoặc Catalog vào Pricing rồi để Pricing tự khai thác những trường mà nó không sở hữu.

### 7.1. Adapter cho Catalog

Giả sử Catalog công bố API với dữ liệu:

~~~json
{
  "course_id": "CLEAN-101",
  "fee_vnd": "500000",
  "allow_member_discount": true
}
~~~

Giá được truyền thành **chuỗi số nguyên** để không mất chính xác khi trao đổi giữa những runtime dùng kiểu số khác nhau.

File minh họa **src/adapters/catalog/catalog-fee-adapter.ts**:

~~~ts
import type { CourseFeeReader } from
  "../../pricing/application/quote-tuition";
import type { CourseFeeFacts } from
  "../../pricing/domain/tuition-pricing";

// Kiểu phản hồi thuộc adapter tích hợp, không phải Pricing domain.
type CatalogPayload = Readonly<{
  course_id: string;
  fee_vnd: string;
  allow_member_discount: boolean;
}>;

export interface CatalogClient {
  loadCourse(courseId: string): Promise<CatalogPayload | null>;
}

export class CatalogFeeAdapter implements CourseFeeReader {
  constructor(private readonly catalog: CatalogClient) {}

  async findCourseFee(courseId: string): Promise<CourseFeeFacts | null> {
    const value = await this.catalog.loadCourse(courseId);
    if (!value) return null;
    if (
      value.course_id !== courseId ||
      typeof value.fee_vnd !== "string" ||
      !/^(0|[1-9][0-9]*)$/.test(value.fee_vnd) ||
      typeof value.allow_member_discount !== "boolean"
    ) {
      throw new Error("INVALID_CATALOG_CONTRACT");
    }

    return {
      courseId: value.course_id,
      baseFeeVnd: BigInt(value.fee_vnd),
      allowsMemberDiscount: value.allow_member_discount,
    };
  }
}
~~~

Adapter chịu trách nhiệm chuyển tên trường và biểu diễn tiền; Domain Service nhận `bigint` theo đúng hợp đồng. Khi Catalog chuyển sang database khác hoặc endpoint khác, **CatalogFeeAdapter** (hoặc client của nó) thay đổi; công thức Pricing không bị kéo theo.

### 7.2. Adapter cho Membership

Giả sử Membership API trả **quyền lợi học phí do chính Membership tính**, không buộc Pricing hiểu các cấp bậc thành viên:

~~~json
{
  "active": true,
  "tuition_discount_bps": 1000
}
~~~

File minh họa **src/adapters/membership/membership-benefit-adapter.ts**:

~~~ts
import type { MemberBenefitReader } from
  "../../pricing/application/quote-tuition";
import type { MemberBenefitFacts } from
  "../../pricing/domain/tuition-pricing";

type MembershipPayload = Readonly<{
  active: boolean;
  tuition_discount_bps: number;
}>;

export interface MembershipClient {
  fetchTuitionBenefit(learnerId: string): Promise<MembershipPayload>;
}

export class MembershipBenefitAdapter implements MemberBenefitReader {
  constructor(private readonly membership: MembershipClient) {}

  async getTuitionBenefit(learnerId: string): Promise<MemberBenefitFacts> {
    const payload = await this.membership.fetchTuitionBenefit(learnerId);
    if (
      typeof payload.active !== "boolean" ||
      !Number.isInteger(payload.tuition_discount_bps)
    ) {
      throw new Error("INVALID_MEMBERSHIP_CONTRACT");
    }
    return {
      isActive: payload.active,
      tuitionDiscountBps: payload.tuition_discount_bps,
    };
  }
}
~~~

Membership chịu trách nhiệm xác định quyền lợi 10% của hội viên theo chính sách của nó; Pricing chỉ biết con số **1.000 bps** và áp trần theo chính sách Pricing. Nếu Membership đổi tên hạng hội viên, Pricing không cần thay đổi. Nếu Membership đổi cách tính quyền lợi, cần kiểm tra hợp đồng đầu ra; nếu Pricing đổi trần từ 15% xuống 12%, chỉ domain policy Pricing cần sửa.

Nếu Membership không truy cập được, adapter **phải báo lỗi hạ tầng hoặc kết quả không xác định**, thay vì âm thầm trả quyền lợi 0 để “cho hệ thống chạy tiếp”, trừ khi sản phẩm đã phê duyệt rõ fallback như vậy. Phân biệt **không có quyền lợi** với **không thể xác minh quyền lợi** là một phần quan trọng của tính đúng đắn nghiệp vụ.

### 7.3. Lắp ghép ở composition root

~~~ts
// Pseudocode ở bootstrap; hai client đã được tạo bởi hạ tầng.
const catalogPort = new CatalogFeeAdapter(catalogClient);
const membershipPort = new MembershipBenefitAdapter(membershipClient);
const pricingPolicy = new TuitionPricingPolicy();
const quoteUseCase = new QuoteTuitionUseCase(
  catalogPort,
  membershipPort,
  pricingPolicy,
);
~~~

Composition root biết các implementation; domain service chỉ biết dữ kiện miền. Nếu Catalog hoặc Membership là module chạy cùng tiến trình, các client có thể là lời gọi hàm cục bộ. Nếu tách thành service qua mạng, adapter chuyển sang HTTP/gRPC mà **không đưa transport vào Pricing domain**. Nhưng yêu cầu timeout, versioning và tính nhất quán lúc runtime phải được đánh giá riêng.

## 8. Kiểm thử chính sách miền độc lập khỏi module liên quan

Vì `TuitionPricingPolicy` không tự đọc dữ liệu, test cho chính sách chỉ cần truyền các dữ kiện. Đoạn sau dùng **Vitest** với TypeScript.

File minh họa **test/tuition-pricing.test.ts**:

~~~ts
import { describe, expect, it } from "vitest";
import {
  TuitionPricingPolicy,
  type CourseFeeFacts,
  type MemberBenefitFacts,
} from "../src/pricing/domain/tuition-pricing";

const course: CourseFeeFacts = {
  courseId: "CLEAN-101",
  baseFeeVnd: 500_000n,
  allowsMemberDiscount: true,
};
const gold: MemberBenefitFacts = {
  isActive: true,
  tuitionDiscountBps: 1_000, // 10%
};
const pricing = new TuitionPricingPolicy();

describe("TuitionPricingPolicy", () => {
  it("áp dụng 10% khi khóa học và quyền lợi đều hợp lệ", () => {
    expect(pricing.quote(course, gold)).toEqual({
      courseId: "CLEAN-101",
      baseFeeVnd: 500_000n,
      appliedDiscountBps: 1_000,
      discountVnd: 50_000n,
      payableVnd: 450_000n,
    });
  });

  it("không giảm khi Catalog không cho phép", () => {
    const quote = pricing.quote(
      { ...course, allowsMemberDiscount: false },
      gold,
    );
    expect(quote.discountVnd).toBe(0n);
    expect(quote.payableVnd).toBe(500_000n);
  });

  it("không giảm khi quyền lợi Membership đã hết hiệu lực", () => {
    const quote = pricing.quote(course, { ...gold, isActive: false });
    expect(quote.appliedDiscountBps).toBe(0);
  });

  it("không vượt trần Pricing 15% dù quyền lợi cao hơn", () => {
    const quote = pricing.quote(course, {
      isActive: true,
      tuitionDiscountBps: 2_500,
    });
    expect(quote.appliedDiscountBps).toBe(1_500);
    expect(quote.discountVnd).toBe(75_000n);
  });

  it("làm tròn xuống đến đồng VND nguyên", () => {
    const quote = pricing.quote(
      { ...course, baseFeeVnd: 101n },
      { isActive: true, tuitionDiscountBps: 1_500 },
    );
    expect(quote.discountVnd).toBe(15n); // 15.15 -> 15 VND
    expect(quote.payableVnd).toBe(86n);
  });

  it("từ chối dữ kiện quyền lợi không hợp lệ", () => {
    expect(() => pricing.quote(course, {
      isActive: true,
      tuitionDiscountBps: -1,
    })).toThrow("INVALID_MEMBER_BENEFIT");
    expect(() => pricing.quote(course, {
      isActive: true,
      tuitionDiscountBps: 10_001,
    })).toThrow("INVALID_MEMBER_BENEFIT");
  });

  it("từ chối học phí âm", () => {
    expect(() => pricing.quote(
      { ...course, baseFeeVnd: -1n },
      gold,
    )).toThrow("NEGATIVE_BASE_FEE");
  });
});
~~~

Các bài test trên chứng minh **quy tắc Pricing**: đúng công thức, đúng mức trần, không sử dụng quyền lợi không hợp lệ và làm tròn nhất quán. Chúng không cần khởi động Catalog API, Membership API, database hoặc server.

### 8.1. Kiểm thử Application Service với fake ports

File minh họa **test/quote-tuition.test.ts**:

~~~ts
import { describe, expect, it } from "vitest";
import { TuitionPricingPolicy } from
  "../src/pricing/domain/tuition-pricing";
import {
  QuoteTuitionUseCase,
  type CourseFeeReader,
  type MemberBenefitReader,
} from "../src/pricing/application/quote-tuition";

const courses: CourseFeeReader = {
  async findCourseFee(id) {
    return id === "CLEAN-101"
      ? {
          courseId: id,
          baseFeeVnd: 500_000n,
          allowsMemberDiscount: true,
        }
      : null;
  },
};
const benefits: MemberBenefitReader = {
  async getTuitionBenefit(_learnerId) {
    return { isActive: true, tuitionDiscountBps: 1_000 };
  },
};

describe("QuoteTuitionUseCase", () => {
  it("điều phối hai port rồi áp dụng Domain Service", async () => {
    const useCase = new QuoteTuitionUseCase(
      courses,
      benefits,
      new TuitionPricingPolicy(),
    );
    const result = await useCase.execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
    });
    expect(result.payableVnd).toBe(450_000n);
  });

  it("không truy vấn Membership khi course không tồn tại", async () => {
    const useCase = new QuoteTuitionUseCase(
      courses,
      {
        async getTuitionBenefit() {
          throw new Error("BENEFIT_PORT_MUST_NOT_BE_CALLED");
        },
      },
      new TuitionPricingPolicy(),
    );
    await expect(useCase.execute({
      courseId: "UNKNOWN-000",
      learnerId: "learner-7",
    })).rejects.toThrow("COURSE_NOT_FOUND");
  });

  it("không tự coi lỗi Membership là không có ưu đãi", async () => {
    const useCase = new QuoteTuitionUseCase(
      courses,
      {
        async getTuitionBenefit() {
          throw new Error("MEMBERSHIP_UNAVAILABLE");
        },
      },
      new TuitionPricingPolicy(),
    );
    await expect(useCase.execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
    })).rejects.toThrow("MEMBERSHIP_UNAVAILABLE");
  });
});
~~~

Ví dụ dùng `npx vitest run` trong một dự án đã cài Vitest và cấu hình TypeScript thích hợp. Fake chỉ kiểm tra việc điều phối use case. Cần **adapter contract test** và **integration test** riêng để xác nhận API Catalog/Membership trả đúng trường, đúng phiên bản, đúng quyền lợi và xử lý timeout như đã thỏa thuận.

### 8.2. Những contract test cần có

| Hợp đồng cần kiểm tra | Trường hợp bình thường | Trường hợp lỗi/biên |
| --- | --- | --- |
| Catalog → Pricing | `fee_vnd` parse chính xác; đúng `course_id` | Chuỗi tiền không hợp lệ, thiếu cờ giảm giá, course không tồn tại |
| Membership → Pricing | `tuition_discount_bps` đúng ý nghĩa, active rõ ràng | Bps âm/vượt 100%, lỗi xác thực, timeout, entitlement chưa xác minh |
| Pricing → HTTP | `payableVnd` được serialize chính xác | JSON không nhận `bigint` trực tiếp; tránh ép sang `number` gây mất chính xác |
| Module → module | Cùng version và cách hiểu trường dữ liệu | Thay tên trường, đổi đơn vị, thay trạng thái, rollout lệch phiên bản |

## 9. Tránh phụ thuộc vòng giữa các module nghiệp vụ

Một hệ thống có thể có sơ đồ:

~~~text
Catalog  ──imports──> Membership
Membership ──imports──> Pricing
Pricing ──imports──> Catalog

Kết quả: phụ thuộc vòng ở cấp module.
~~~

Nếu các module import trực tiếp class miền của nhau theo cả hai chiều, thay đổi trong một module có thể lan sang toàn bộ chu kỳ. Việc kiểm thử và chia quyền sở hữu cũng trở nên khó rõ ràng.

Một cách tổ chức phù hợp hơn cho ví dụ:

~~~text
Pricing domain
    └── sở hữu TuitionPricingPolicy và dữ kiện cần tính giá

Pricing application
    ├── định nghĩa CourseFeeReader
    └── định nghĩa MemberBenefitReader

Catalog adapter ───implements───> CourseFeeReader
Membership adapter ─implements──> MemberBenefitReader

Composition root ──> tạo các adapter và truyền vào use case
~~~

Hai cách phối hợp khi cần hợp đồng giữa bounded context:

1. **Consumer-owned port + adapter:** Pricing định nghĩa dữ kiện nó cần; adapter dùng API của Catalog/Membership để chuyển đổi. Cách này giữ domain Pricing độc lập về mã nguồn.
2. **Published language / shared contract có chủ đích:** các module thỏa thuận một schema chung, được version hóa và có chủ sở hữu rõ ràng. Phù hợp khi nhiều consumer cần một ngôn ngữ tích hợp ổn định; tránh biến shared kernel thành package “mọi thứ dùng chung” kéo theo phụ thuộc không kiểm soát.

Không phải mọi phụ thuộc liên module đều xấu. Một dependency một chiều hướng tới **hợp đồng ổn định** hoặc một shared kernel nhỏ có chủ đích có thể chấp nhận. Mục tiêu là tránh việc **chính sách lõi bị quyết định bởi chi tiết của module ít ổn định hơn**, tránh vòng phụ thuộc và có khả năng thay thế adapter.

### 9.1. Bản đồ quyền sở hữu quy tắc

Khi một yêu cầu “kết hợp dữ liệu từ A và B” xuất hiện, hãy ghi:

| Câu hỏi | Trả lời mẫu |
| --- | --- |
| Ai quyết định giá cơ bản? | Catalog |
| Ai quyết định hội viên có quyền lợi gì? | Membership |
| Ai quyết định cách kết hợp để tính học phí? | Pricing |
| Ai định nghĩa input/output cho tác vụ báo giá? | Pricing application / use case |
| Ai biến payload Membership thành dữ kiện Pricing? | MembershipBenefitAdapter / ACL |
| Ai lắp các đối tượng lại với nhau? | Composition root |
| Ai quyết định kết quả có thể dùng để thu tiền ngay không? | Use case chốt giao dịch và chính sách nhất quán tương ứng |

Mục cuối rất quan trọng: **một báo giá đúng công thức không đương nhiên là một giao dịch đã được bảo đảm**.

## 10. Phụ thuộc theo thời gian, version và ranh giới nhất quán

Khi Catalog và Membership ở hai module có dữ liệu độc lập, Domain Service có thể nhận hai bản snapshot tại hai thời điểm:

~~~mermaid
sequenceDiagram
    participant Client as Client
    participant U as QuoteTuitionUseCase
    participant C as Catalog port
    participant M as Membership port
    participant P as TuitionPricingPolicy
    Client->>U: Yêu cầu báo giá
    U->>C: Đọc phí khóa học
    C-->>U: 500.000 VND, giảm được
    Note over C,M: Catalog hoặc Membership có thể thay đổi<br/>giữa hai lần đọc
    U->>M: Đọc quyền lợi học phí
    M-->>U: 10%, active
    U->>P: quote(courseFacts, benefitFacts)
    P-->>U: 450.000 VND
    U-->>Client: Báo giá 450.000 VND
~~~

Nếu sản phẩm chỉ cần **báo giá tham khảo** để hiển thị, có thể chấp nhận độ trễ với quy ước rõ ràng. Nếu đó là **số tiền cuối cùng để thu**, cần đặc tả:

- Giá và quyền lợi **có hiệu lực tại thời điểm nào**? Có thời hạn giữ giá không?
- Nếu quyền lợi hết hạn sau khi lấy dữ kiện nhưng trước khi thu tiền, chính sách phải làm gì?
- Cần lưu **pricing policy version**, course price version, benefit version hoặc timestamp trong báo giá đã chốt không?
- Quy trình thanh toán dùng **báo giá được đóng băng có thời hạn** hay tính lại trước commit?
- Nếu dữ liệu thuộc hai database khác nhau, mức nhất quán chấp nhận được là gì? Có workflow xác nhận hoặc reservation không?

Ví dụ, có thể bổ sung kết quả Application Service bằng `quotedAt`, `validUntil` và phiên bản các nguồn; nhưng đừng cho rằng chỉ thêm timestamp sẽ tự bảo đảm dữ liệu được giữ nguyên. Việc cam kết giá đòi nguồn dữ liệu và quy trình thanh toán cùng tuân thủ hợp đồng.

### 10.1. Không nên lạm dụng event để thay thế mọi truy vấn

Một số module đồng bộ dữ liệu qua **domain event/integration event** để tránh gọi trực tiếp. Điều này giúp giảm phụ thuộc runtime, nhưng bản sao tại Pricing có thể **trễ**. Nếu quy tắc chốt học phí yêu cầu quyền lợi mới nhất, một read model bất đồng bộ không thể mặc nhiên thay thế nguồn có thẩm quyền.

Ngược lại, nếu nghiệp vụ cho phép quyền lợi áp dụng theo snapshot thời điểm đặt hàng, dùng event và lưu snapshot có thể hợp lý hơn lời gọi xa đồng bộ. Quyết định phụ thuộc vào yêu cầu nhất quán, thời gian phản hồi và xử lý lỗi, không chỉ vào sở thích kiến trúc.

### 10.2. Domain Service không phải nơi mở transaction phân tán

Domain Service nhận dữ kiện và quyết định; Application Service chọn thứ tự, ranh giới transaction và port. Nếu nghiệp vụ cần cập nhật số chỗ, học phí và trạng thái thanh toán ở nhiều service, vấn đề đó có thể cần **transaction cục bộ, outbox, saga, idempotency hoặc compensation**. Không giải quyết bằng cách nhét HTTP calls và SQL transaction manager vào phương thức `quote()`.

## 11. Các dấu hiệu ranh giới miền đang bị xói mòn

| Dấu hiệu trong code | Vì sao nguy hiểm | Hướng cải thiện |
| --- | --- | --- |
| Domain Service import repository/SDK của module khác | Lõi chịu thay đổi hạ tầng và có nguy cơ tạo vòng | Application đọc dữ kiện qua port, adapter chuyển representation |
| Pricing tự tra bảng hạng hội viên và tự quyết định mọi benefit | Sao chép chính sách thuộc Membership | Membership công bố quyền lợi có hợp đồng; Pricing chỉ áp quy tắc của mình |
| Catalog cần import toàn bộ Pricing engine để trả một mức phí gốc | Module sở hữu dữ liệu gốc bị ghép với consumer | Catalog xuất giá gốc ổn định; Pricing quyết định báo giá |
| DTO core chứa `AxiosResponse`, ORM entity hoặc GraphQL result | Technology-specific types đi vào chính sách | ACL chuyển sang dữ kiện trung lập |
| Một lớp `BusinessService` khổng lồ gọi mọi module | Mờ ranh giới ownership; khó kiểm thử và thay đổi | Tách theo quyết định miền và use case có mục tiêu rõ |
| Timeout Membership được mặc định chuyển thành giảm 0% | Có thể tính sai và che giấu lỗi | Phân biệt “không có quyền lợi” với “không thể xác minh” |
| Hai module cùng hardcode trần giảm giá | Thay đổi chính sách không đồng bộ | Chỉ định module sở hữu trần và contract version |
| Test Domain Service phải khởi động database hoặc HTTP | Chính sách trộn với điều phối hạ tầng | Tách domain decision khỏi adapter/I/O |
| Hai module không thể build hoặc deploy riêng vì import vòng | Coupling chặt và ranh giới không được bảo vệ | Xác định hướng phụ thuộc và ownership hợp đồng |

### Có nên đặt domain service trong “shared” module?

Chỉ nên chia sẻ khi quy tắc thực sự là **khái niệm chung có chủ sở hữu và phạm vi rõ ràng**. Một package `shared/domain-services` chứa cả pricing, membership, course, payment và notification dễ trở thành phụ thuộc trung tâm: mọi module import vào rồi thay đổi lan rộng.

Thường nên đặt `TuitionPricingPolicy` trong **Pricing domain**. Nếu có nhiều loại sản phẩm cùng dùng một quy tắc tính tiền xác định, hãy phân tích liệu chúng thuộc **một bounded context thực sự chung** hay chỉ trùng công thức hiện tại. Trùng vài dòng code không nhất thiết là bằng chứng cần shared abstraction.

## 12. Quy trình tái cấu trúc một service đang phụ thuộc nhiều module

1. **Liệt kê các quyết định nghiệp vụ** trong service hiện tại: mức giá, quyền lợi, điều kiện áp dụng, giới hạn, cách làm tròn.
2. **Gắn từng quyết định với owner:** Catalog, Membership, Pricing hoặc quy trình Application. Xác nhận với người chịu trách nhiệm nghiệp vụ nếu có tranh chấp ownership.
3. **Tách domain decision thành phương thức có đầu vào rõ ràng:** ưu tiên dữ kiện miền bất biến, không chứa HTTP/ORM.
4. **Khai báo port tại phía cần dữ kiện:** mô tả kết quả, cách xử lý thiếu dữ liệu và lỗi; không copy nguyên API implementation.
5. **Viết adapter/ACL:** chuyển kiểu, mapping tên trường, validation schema, xử lý khác biệt đơn vị, lỗi kỹ thuật và version.
6. **Nối tại composition root:** chỉ hạ tầng khởi tạo client, repository và implementation port.
7. **Kiểm thử theo ranh giới:** domain unit test, application fake-port test, adapter contract test, integration test và concurrency test khi có cam kết nhất quán.
8. **Thiết lập quy tắc phụ thuộc tĩnh trong CI:** Pricing domain không import Catalog/Membership infrastructure, HTTP framework hoặc database SDK; tránh chu kỳ package/module.
9. **Quan sát và quản lý thay đổi hợp đồng:** phiên bản, fallback được phê duyệt, timeout, dữ liệu trễ và sự khác biệt giữa quote với commit.

### Câu hỏi tự kiểm tra

1. Nếu Membership đổi tên hạng thành viên nhưng vẫn xuất đúng quyền lợi học phí, thành phần nào **không nên phải sửa**?
2. Nếu trần giảm giá từ 15% xuống 12%, module nào sở hữu thay đổi? Vì sao không sửa Catalog repository?
3. Tại sao một interface có chữ ký trả `PrismaPromise<Course>` chưa bảo vệ được Pricing domain?
4. Nếu hai bản snapshot hợp lệ nhưng được đọc cách nhau vài giây, vì sao một báo giá đúng công thức vẫn chưa đủ để chốt thanh toán?
5. Nếu Membership API timeout, có nên luôn trả `tuitionDiscountBps = 0` không?
6. Khi nào một quy tắc nên nằm trong entity thay vì domain service?

**Gợi ý:** (1) TuitionPricingPolicy nếu dữ kiện Pricing không đổi; (2) Pricing domain sở hữu trần; (3) phụ thuộc kiểu SDK vẫn xuyên ranh giới; (4) tính đúng công thức khác với bảo đảm dữ liệu tại commit; (5) chỉ nếu có hợp đồng fallback rõ ràng, không mặc định; (6) khi entity tự sở hữu toàn bộ dữ kiện và bất biến liên quan.

## 13. Kết luận

**Kiểm soát phụ thuộc giữa quy tắc miền và các module nghiệp vụ** bắt đầu bằng việc xác định **ai sở hữu từng quyết định**, không phải bằng việc thêm thật nhiều interface. Domain Service nên biểu diễn chính sách ở phía trong; Application Service điều phối lấy dữ kiện và thực hiện use case; adapter chuyển đổi hợp đồng của Catalog, Membership hoặc các hệ thống khác sang ngôn ngữ mà Pricing cần.

Khi hướng phụ thuộc theo **Dependency Rule** và các hợp đồng liên module được giữ rõ ràng, có thể thay framework, database, phương thức giao tiếp hoặc cách triển khai mà không kéo chi tiết ấy vào quy tắc học phí. Đồng thời, cần kiểm thử hợp đồng, xem xét độ mới dữ liệu, quy tắc nhất quán và thất bại khi giao tiếp: **độc lập mã nguồn không tự động đồng nghĩa độc lập ngữ nghĩa hoặc an toàn giao dịch**. Đó là nền tảng để xây hệ thống có entity, use case, boundary, adapter và composition root dễ kiểm thử, dễ tái cấu trúc và thay đổi có kiểm soát.
