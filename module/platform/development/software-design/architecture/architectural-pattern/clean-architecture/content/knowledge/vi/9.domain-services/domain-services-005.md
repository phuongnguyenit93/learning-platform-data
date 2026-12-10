# Biểu diễn chiến lược nghiệp vụ có nhiều biến thể bằng hợp đồng phù hợp

Một hệ thống thương mại điện tử có thể áp dụng **phí dịch vụ khác nhau** cho khách STANDARD, GOLD và PARTNER. Hôm nay phí của STANDARD được tính theo tỷ lệ phần trăm với mức tối thiểu; GOLD được hưởng mức trần; còn PARTNER trả một khoản cố định. Ngày mai doanh nghiệp có thể bổ sung loại khách mới hoặc thay đổi chính sách của một nhóm. Nếu điều kiện phân loại và công thức nằm rải rác ở controller, repository hay nhiều use case, cùng một giao dịch có thể bị tính phí khác nhau tùy kênh sử dụng.

**Domain service** giúp diễn đạt các quyết định miền nghiệp vụ không thuộc tự nhiên về một entity riêng lẻ. Khi có nhiều **biến thể của cùng một quyết định**, ta có thể xác định một **hợp đồng chiến lược (strategy contract)**: các biến thể nhận đầu vào có cùng ý nghĩa, trả kết quả có cùng hợp đồng, và được thay thế tại một điểm lựa chọn có chủ đích. Đây là cách vận dụng tư tưởng **Strategy Pattern** trong mô hình miền, không phải yêu cầu mọi công thức đều phải được viết thành một class.

Trong **Clean Architecture**, hợp đồng và những hiện thực chiến lược mang quy tắc nghiệp vụ thuộc vòng trong. Use case điều phối mục tiêu ứng dụng, các port diễn đạt nhu cầu đọc/ghi từ bên ngoài, adapter phụ trách HTTP, database hoặc SDK, và composition root lắp ghép các thành phần. **Dependency Rule** giữ domain không phụ thuộc vào framework hay công nghệ lưu trữ.

Bài thuộc chương **Dịch vụ miền**. Sau khi học, bạn có thể:

- Nhận diện chiến lược nghiệp vụ có nhiều biến thể và phân biệt chúng với cơ chế kỹ thuật.
- Thiết kế interface cho các biến thể dựa trên **ngữ nghĩa, điều kiện đầu vào, kết quả, lỗi và bất biến chung**.
- Tách **thuật toán biến thể** khỏi **quy tắc chọn biến thể** và khỏi quy trình của use case.
- Áp dụng đa hình bằng ví dụ tính phí STANDARD/GOLD/PARTNER với TypeScript và Value Object.
- Kiểm thử từng chiến lược, kiểm thử hợp đồng dùng chung và kiểm thử lựa chọn biến thể.
- Xem xét phiên bản chính sách, dữ liệu ngoài, cạnh tranh, tính nhất quán và chi phí của việc trừu tượng hóa.

## 1. Khi nào một quy tắc trở thành chiến lược có nhiều biến thể?

Giả sử nhóm sản phẩm mô tả:

> Khi khách đặt hàng, hệ thống thu phí dịch vụ. STANDARD chịu 3% tiền hàng nhưng tối thiểu 2.000 VND. GOLD chịu 2% và tối đa 30.000 VND. PARTNER chịu phí cố định 1.500 VND. Mọi khoản phí đều tính bằng VND nguyên; phần tỷ lệ được làm tròn xuống.

Đây là **một loại quyết định** — tính phí dịch vụ cho đơn — nhưng có **ba cách thực hiện**. Các cách đó khác thuật toán, cùng nhận giá trị tiền hàng, cùng trả tiền phí, và có thể được thay thế nếu quy tắc lựa chọn chuyển sang nhóm khác.

Nếu thực hiện bằng một hàm lớn:

~~~ts
function serviceFee(tier: string, subtotal: number): number {
  if (tier === "STANDARD") {
    return Math.max(Math.floor(subtotal * 0.03), 2_000);
  }
  if (tier === "GOLD") {
    return Math.min(Math.floor(subtotal * 0.02), 30_000);
  }
  if (tier === "PARTNER") {
    return 1_500;
  }
  return 0; // Nguy hiểm: loại khách lạ được miễn phí ngoài chủ đích.
}
~~~

Hàm trên minh họa hai vấn đề: kiểu nguyên thủy không nói rõ đơn vị hoặc độ chính xác, và loại khách không được hỗ trợ bị tự động gán phí 0. Khi chính sách phức tạp hơn, mỗi lần thay biến thể có thể chạm vào một cụm `if/else` khó kiểm thử, dễ gây ảnh hưởng chéo.

Tuy vậy, **ba nhánh không tự động là lý do bắt buộc dùng Strategy Pattern**. Nếu quy tắc ngắn, ổn định và luôn thay đổi cùng nhau, một hàm thuần với `switch` rõ ràng, exhaustiveness check và kiểm thử đầy đủ có thể đủ tốt. Nên tách thành các chiến lược khi các biến thể có **thuật toán/phạm vi thay đổi độc lập**, cần cấu hình hoặc kiểm thử riêng, hoặc số biến thể làm một hàm trung tâm khó bảo trì.

### 1.1. Ba phần thường bị trộn lẫn

| Quyết định | Câu hỏi chính | Thành phần phù hợp |
| --- | --- | --- |
| **Chọn biến thể** | Khách này thuộc chính sách nào? Ai quyết định chọn? | Domain policy/selector nếu điều kiện chọn là quy tắc nghiệp vụ. |
| **Thực hiện chiến lược** | Với cùng đầu vào, công thức phí của biến thể này là gì? | Một domain service/strategy hiện thực hợp đồng chung. |
| **Điều phối nghiệp vụ** | Khi nào lấy hạng khách, tính tiền hàng, chọn chính sách, lưu đơn? | Use case/application service. |

Phía ngoài còn có phần **lấy dữ liệu và lưu kết quả**: adapter truy vấn hạng khách từ kho lưu trữ, ánh xạ dữ liệu và ghi phí đã chốt. Adapter không nên tự quyết định công thức hay âm thầm thay chính sách.

## 2. Phân biệt chiến lược nghiệp vụ với chiến lược kỹ thuật

Không phải cứ có nhiều cách triển khai là một **domain strategy**.

| Biến thể | Bản chất thay đổi | Vị trí thường phù hợp |
| --- | --- | --- |
| Phí STANDARD 3% tối thiểu 2.000 VND, GOLD 2% tối đa 30.000 VND. | Chính sách doanh nghiệp thay đổi theo nhóm khách. | Domain service và policy selector. |
| Tính điểm tín dụng bằng các mô hình rủi ro khác nhau được nghiệp vụ phê duyệt. | Quyết định nghiệp vụ, cần hợp đồng kết quả và phiên bản rõ. | Domain policy hoặc dịch vụ miền với dữ liệu đã chuẩn hóa. |
| Ưu tiên cấp phát tồn kho theo FIFO hay hạn sử dụng gần nhất. | Thuật toán phân bổ mang ý nghĩa nghiệp vụ. | Domain service/aggregate policy tùy bất biến. |
| Ghi đơn vào PostgreSQL hay một database khác. | Cơ chế lưu trữ. | Output port ở application, các persistence adapter ở ngoài. |
| Gửi email bằng hai nhà cung cấp SMTP/API. | Cơ chế tích hợp. | Notification port và adapter; không phải domain fee strategy. |
| Trả kết quả dưới dạng REST JSON hay GraphQL. | Giao thức giao diện. | Input/output adapter. |

Một **domain service** diễn đạt nghiệp vụ bằng thuật ngữ miền; một **output port** diễn đạt nhu cầu của use case đối với tài nguyên bên ngoài. Cả hai có thể là interface nhưng không nên trộn vì **lý do thay đổi và chiều phụ thuộc** khác nhau.

### 2.1. Vai trò của entity, Value Object, domain service và use case

- **Value Object** `MoneyVnd` bảo vệ số tiền không âm, đơn vị VND, phép toán và làm tròn.
- **Entity** `Order` giữ danh tính, dòng hàng, trạng thái và bất biến khi chốt phí.
- **Domain service/strategy** quyết định số tiền phí theo quy tắc STANDARD/GOLD/PARTNER.
- **Policy selector** chọn chiến lược dựa trên hạng khách đáng tin cậy; đó là chính sách nếu hạng khách quyết định cách tính.
- **Use case** lấy dữ liệu qua các port, tạo đơn, gọi policy, lưu và trả kết quả.
- **Adapter** ánh xạ request, bản ghi SQL hoặc kết quả dịch vụ ngoài.
- **Composition root** khởi tạo và cung cấp các chiến lược cũng như adapter cụ thể.

Đừng chuyển một invariant tự nhiên của `Order` như “không được xác nhận đơn rỗng” thành một strategy chỉ vì nó là một điều kiện `if`. Ngược lại, không nên khiến `Order` biết tất cả biến thể gói khách hàng nếu đó là chính sách định giá độc lập với vòng đời đơn.

## 3. Bắt đầu bằng hợp đồng ngữ nghĩa, không bắt đầu bằng interface

Một interface có chữ ký ngắn chưa chắc là **hợp đồng đúng**. Hai hiện thực cùng phương thức `calculate(number): number` vẫn có thể trái nghĩa nếu một cái nhận giá chưa thuế, cái khác nhận tổng có phí vận chuyển, hoặc một cái làm tròn lên còn cái kia làm tròn xuống.

Trước khi viết interface, cần thỏa thuận các nội dung sau:

| Thành phần hợp đồng | Đặc tả cho bài toán phí dịch vụ |
| --- | --- |
| **Mục đích** | Tính phí dịch vụ cho một đơn chưa chốt theo biến thể được chọn. |
| **Đầu vào** | Tiền hàng `subtotal` tính bằng VND nguyên; chưa gồm phí dịch vụ, vận chuyển và thuế. |
| **Tiền điều kiện** | `subtotal > 0`; tier được xác định từ nguồn nghiệp vụ đáng tin cậy. |
| **Kết quả** | Một khoản phí `MoneyVnd` không âm; không chứa HTTP response, SQL record hay SDK type. |
| **Làm tròn** | Các biến thể tính tỷ lệ phần trăm đều làm tròn **xuống tới VND nguyên**. |
| **Tác động phụ** | Phép tính thuần, không ghi dữ liệu, không gọi mạng, không thay đổi entity đầu vào. |
| **Lỗi được dự kiến** | Tiền hàng không hợp lệ hoặc tier không được hỗ trợ phải bị từ chối có chủ đích. |
| **Ổn định của kết quả** | Với cùng dữ liệu đầu vào và **cùng phiên bản quy tắc**, trả cùng phí. |
| **Phạm vi** | Chỉ phí dịch vụ; không tính thuế, giảm giá hàng hóa hay phí vận chuyển. |

**Không được tự suy ra một invariant chưa được quy định**: ví dụ phí dịch vụ **không nhất thiết nhỏ hơn tiền hàng**. Với STANDARD, đơn giá trị 1.000 VND vẫn có thể chịu phí tối thiểu 2.000 VND trong chính sách minh họa. Nếu doanh nghiệp không cho phép điều đó, hãy bổ sung quy tắc giới hạn và kiểm thử; không ngầm thay đổi công thức ở adapter.

### 3.1. Hợp đồng phải phù hợp với mọi biến thể

Một chiến lược có thể thay thế chiến lược khác tại cùng điểm sử dụng khi:

1. **Ý nghĩa input không đổi:** mọi biến thể nhận *subtotal* theo cùng đơn vị và thời điểm chốt.
2. **Ý nghĩa output không đổi:** mọi biến thể trả *phí dịch vụ*, không có biến thể lại trả số tiền phải thanh toán.
3. **Không đòi thêm tiền điều kiện bí mật:** biến thể PARTNER không thể bất ngờ yêu cầu controller gửi HTTP header riêng để tính phí.
4. **Giữ bảo đảm chung:** tiền không âm, không có side effect, không rò rỉ framework.
5. **Lỗi nhất quán:** loại khách không được hỗ trợ được xử lý tại điểm chọn, không âm thầm biến thành khoản phí 0.

Đây là khía cạnh thực tế của **Liskov Substitution Principle**: không chỉ đủ chữ ký TypeScript, mà các hiện thực phải tuân thủ **hợp đồng hành vi**. Kết quả số tiền có thể khác nhau theo chính sách; đó là lý do tồn tại nhiều biến thể.

### 3.2. Chọn kích thước interface theo client

Trong ví dụ, use case cần một hành động duy nhất: tính phí. Hợp đồng:

~~~ts
export interface ServiceFeeStrategy {
  calculate(subtotal: MoneyVnd): MoneyVnd;
}
~~~

là đủ biểu đạt. Không nên thêm `exportCsv`, `sendInvoice` hay `loadCustomerFromDb` chỉ vì chúng cùng phục vụ đơn hàng. **Interface Segregation Principle** khuyên mỗi client phụ thuộc vào hợp đồng đúng vai trò, không có phương thức thừa.

Nếu chiến lược cần dữ liệu thực sự thuộc miền như loại sản phẩm, khu vực hay thời gian áp dụng, có thể chuyển sang một `FeeContext` bất biến, có tên trường và ngữ nghĩa rõ. Đừng đưa `HttpRequest`, `PrismaClient` hoặc một object “context” chứa mọi dependency vào hợp đồng để tránh định nghĩa dữ liệu đúng.

## 4. Ví dụ nghiệp vụ: ba biến thể tính phí

Các quy tắc tiếp theo là **giả định dùng để học**, không phải mức phí tiêu chuẩn của doanh nghiệp nào:

| Tier | Phí | Làm tròn và giới hạn |
| --- | --- | --- |
| `STANDARD` | 3% tiền hàng | Làm tròn xuống VND, tối thiểu 2.000 VND. |
| `GOLD` | 2% tiền hàng | Làm tròn xuống VND, tối đa 30.000 VND. |
| `PARTNER` | 1.500 VND cố định | Không phụ thuộc vào giá trị đơn. |

Ví dụ kiểm tra:

| Tiền hàng | STANDARD | GOLD | PARTNER |
| ---: | ---: | ---: | ---: |
| 1.000 VND | 2.000 VND | 20 VND | 1.500 VND |
| 100.000 VND | 3.000 VND | 2.000 VND | 1.500 VND |
| 2.000.000 VND | 60.000 VND | 30.000 VND | 1.500 VND |

Tổng tiền phải thanh toán trong ví dụ là **tiền hàng + phí dịch vụ**, chưa tính thuế/vận chuyển. Sự khác biệt giữa các hàng thể hiện **thuật toán**, nhưng không thay đổi ngữ nghĩa của interface.

## 5. Hiện thực Value Object và hợp đồng chiến lược

Ví dụ sử dụng TypeScript mục tiêu **ES2020 trở lên** vì `bigint`. Domain không phụ thuộc Express, ORM hoặc thư viện gửi email.

### 5.1. MoneyVnd bảo vệ phép toán tiền

~~~ts
// domain/money-vnd.ts
export class MoneyVnd {
  private constructor(private readonly value: bigint) {
    Object.freeze(this);
  }

  static of(value: bigint): MoneyVnd {
    if (typeof value !== "bigint" || value < 0n) {
      throw new Error("Số tiền phải là bigint không âm");
    }
    return new MoneyVnd(value);
  }

  static zero(): MoneyVnd {
    return MoneyVnd.of(0n);
  }

  isZero(): boolean {
    return this.value === 0n;
  }

  add(other: MoneyVnd): MoneyVnd {
    return MoneyVnd.of(this.value + other.value);
  }

  percentFloor(basisPoints: number): MoneyVnd {
    if (!Number.isSafeInteger(basisPoints) ||
        basisPoints < 0 || basisPoints > 10_000) {
      throw new Error("Basis points phải từ 0 đến 10.000");
    }
    return MoneyVnd.of(this.value * BigInt(basisPoints) / 10_000n);
  }

  min(other: MoneyVnd): MoneyVnd {
    return this.value <= other.value ? this : other;
  }

  max(other: MoneyVnd): MoneyVnd {
    return this.value >= other.value ? this : other;
  }

  lessThan(other: MoneyVnd): boolean {
    return this.value < other.value;
  }

  equals(other: MoneyVnd): boolean {
    return this.value === other.value;
  }

  toVndString(): string {
    return this.value.toString();
  }
}
~~~

**Basis point (bps)** là một phần mười nghìn của toàn phần: 300 bps = 3%, 200 bps = 2%. `percentFloor` dùng phép nhân/chia số nguyên và làm tròn xuống, giúp các chiến lược không tự chọn ba cách làm tròn khác nhau.

`MoneyVnd` là Value Object: so sánh theo giá trị và trả đối tượng mới sau phép tính. `bigint` không giải quyết mọi vấn đề tiền tệ: giới hạn của cột database, đa ngoại tệ, thuế, đổi tỷ giá và quy tắc làm tròn khác vẫn cần thiết kế riêng.

### 5.2. Hợp đồng chiến lược và các hiện thực

~~~ts
// domain/service-fee-strategy.ts
import { MoneyVnd } from "./money-vnd";

/**
 * subtotal: VND nguyên dương, chưa gồm phí, thuế hay vận chuyển.
 * Kết quả: phí dịch vụ không âm; tính toán thuần, không có I/O.
 */
export interface ServiceFeeStrategy {
  calculate(subtotal: MoneyVnd): MoneyVnd;
}

export class StandardFeeStrategy implements ServiceFeeStrategy {
  calculate(subtotal: MoneyVnd): MoneyVnd {
    const percentage = subtotal.percentFloor(300); // 3%
    return percentage.max(MoneyVnd.of(2_000n));
  }
}

export class GoldFeeStrategy implements ServiceFeeStrategy {
  calculate(subtotal: MoneyVnd): MoneyVnd {
    const percentage = subtotal.percentFloor(200); // 2%
    return percentage.min(MoneyVnd.of(30_000n));
  }
}

export class PartnerFeeStrategy implements ServiceFeeStrategy {
  calculate(_subtotal: MoneyVnd): MoneyVnd {
    return MoneyVnd.of(1_500n);
  }
}
~~~

Ba lớp hiện thực cùng một hợp đồng nhưng khác thuật toán. Mỗi lớp:

- Chỉ nhận **Value Object** đã có đơn vị rõ.
- Không cần phân nhánh theo tier vì **đã được chọn** bởi thành phần khác.
- Không đọc HTTP request, gọi database hoặc tạo side effect.
- Có thể unit test độc lập, và cũng có thể chạy qua bộ **contract test chung**.

Đoạn mã vẫn cần một điểm bảo vệ điều kiện `subtotal > 0`. Có thể đặt trong một Value Object `FeeBasis` hoặc ở dịch vụ chọn/tính phí do tất cả lời gọi đi qua. Trong bài, ta chọn phương án thứ hai để ví dụ gọn và để điều kiện chỉ xuất hiện một lần.

### 5.3. Tách chọn chiến lược khỏi công thức

Quy tắc “tier nào dùng chính sách nào” **cũng là nghiệp vụ**. Không nên để HTTP controller quyết định `new GoldFeeStrategy()` theo một field do người dùng tự gửi.

~~~ts
// domain/service-fee-policies.ts
import { MoneyVnd } from "./money-vnd";
import type { ServiceFeeStrategy } from "./service-fee-strategy";

export type CustomerTier = "STANDARD" | "GOLD" | "PARTNER";

export type FeeDecision = Readonly<{
  tier: CustomerTier;
  fee: MoneyVnd;
  ruleVersion: string;
}>;

export class UnsupportedCustomerTier extends Error {}
export class InvalidFeeBasis extends Error {}

export class ServiceFeePolicies {
  // Thay phiên bản khi công thức hoặc quy tắc chọn thay đổi.
  private readonly ruleVersion = "service-fee-v1";

  constructor(
    private readonly strategies:
      Readonly<Record<CustomerTier, ServiceFeeStrategy>>,
  ) {}

  calculate(tier: CustomerTier, subtotal: MoneyVnd): FeeDecision {
    if (subtotal.isZero()) {
      throw new InvalidFeeBasis("Tiền hàng phải lớn hơn 0");
    }

    const strategy = this.strategies[tier];
    if (!strategy) {
      // Phòng trường hợp dữ liệu không đáng tin cậy lọt qua type check.
      throw new UnsupportedCustomerTier("Tier không được hỗ trợ");
    }

    return {
      tier,
      fee: strategy.calculate(subtotal),
      ruleVersion: this.ruleVersion,
    };
  }
}
~~~

**Điểm chọn được sở hữu tập trung:** `ServiceFeePolicies` nhận tier và gọi chiến lược tương ứng. Use case chỉ biết “đối với khách này, hãy tính phí dịch vụ theo chính sách hiện hành”; không phải lặp `switch(tier)` ở nhiều tính năng.

TypeScript `Record<CustomerTier, ServiceFeeStrategy>` giúp composition root phải khai báo đủ tier đã biết ở thời điểm biên dịch. Kiểm tra runtime `if (!strategy)` vẫn cần khi dữ liệu từ JSON/SQL có thể sai, không đầy đủ hoặc cũ.

`ruleVersion` là **mã phiên bản quy tắc** phục vụ giải thích và đối soát; trong hệ thống thật cần quy trình phát hành/định danh phiên bản nhất quán. Không nên dùng mỗi phiên bản package hoặc ngày hiện tại làm bằng chứng nghiệp vụ nếu thay đổi thuật toán có thể triển khai không đồng bộ.

### 5.4. Sơ đồ quan hệ chiến lược

~~~mermaid
classDiagram
    class ServiceFeeStrategy {
      <<interface>>
      +calculate(MoneyVnd) MoneyVnd
    }
    class StandardFeeStrategy
    class GoldFeeStrategy
    class PartnerFeeStrategy
    class ServiceFeePolicies {
      +calculate(CustomerTier, MoneyVnd) FeeDecision
    }
    class MoneyVnd

    ServiceFeeStrategy <|.. StandardFeeStrategy
    ServiceFeeStrategy <|.. GoldFeeStrategy
    ServiceFeeStrategy <|.. PartnerFeeStrategy
    ServiceFeePolicies --> ServiceFeeStrategy : chọn theo tier
    ServiceFeeStrategy --> MoneyVnd : dùng giá trị miền
~~~

Strategy là **cách tổ chức thuật toán**; ServiceFeePolicies là **quy tắc chọn**. Khi bổ sung loại tier, nhóm nghiệp vụ cần quyết định cách chọn và xác nhận tất cả biến thể vẫn đáp ứng hợp đồng chung.

## 6. Entity bảo vệ trạng thái; use case sử dụng chính sách

Domain service không thay thế toàn bộ mô hình miền. `Order` vẫn có danh tính, dòng hàng, trạng thái và bất biến như “chỉ chốt đơn nháp có hàng” hay “không được gán phí hai lần”. Entity không cần biết STANDARD/GOLD/PARTNER tính phí thế nào.

### 6.1. Entity không chứa thuật toán riêng của từng tier

~~~ts
// domain/order.ts
import { MoneyVnd } from "./money-vnd";

export class InvalidOrder extends Error {}

export class Order {
  private statusValue: "DRAFT" | "PLACED" = "DRAFT";
  private readonly lines: Array<{
    sku: string;
    quantity: number;
    unitPrice: MoneyVnd;
  }> = [];
  private feeValue: MoneyVnd | null = null;
  private feeRuleVersion: string | null = null;

  constructor(
    public readonly id: string,
    public readonly customerId: string,
  ) {
    if (!id?.trim() || !customerId?.trim()) {
      throw new InvalidOrder("Thiếu mã đơn hoặc mã khách");
    }
  }

  addLine(sku: string, quantity: number, price: MoneyVnd): void {
    if (this.statusValue !== "DRAFT" ||
        !sku?.trim() ||
        !Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new InvalidOrder("Dòng hàng không hợp lệ");
    }
    this.lines.push({ sku, quantity, unitPrice: price });
  }

  subtotal(): MoneyVnd {
    return this.lines.reduce(
      (sum, line) =>
        sum.add(MoneyVnd.of(BigInt(line.quantity) *
                            BigInt(line.unitPrice.toVndString()))),
      MoneyVnd.zero(),
    );
  }

  place(fee: MoneyVnd, ruleVersion: string): void {
    if (this.statusValue !== "DRAFT" ||
        this.lines.length === 0 ||
        this.subtotal().isZero() ||
        !ruleVersion.trim()) {
      throw new InvalidOrder("Không thể chốt đơn không hợp lệ");
    }
    this.feeValue = fee;
    this.feeRuleVersion = ruleVersion;
    this.statusValue = "PLACED";
  }

  get status(): "DRAFT" | "PLACED" {
    return this.statusValue;
  }

  get fee(): MoneyVnd {
    if (this.feeValue === null) {
      throw new InvalidOrder("Đơn chưa có phí được chốt");
    }
    return this.feeValue;
  }

  get ruleVersion(): string {
    if (this.feeRuleVersion === null) {
      throw new InvalidOrder("Đơn chưa có phiên bản phí");
    }
    return this.feeRuleVersion;
  }

  total(): MoneyVnd {
    return this.subtotal().add(this.fee);
  }
}
~~~

Trong bài học, phép nhân tiền hàng được viết trực tiếp bằng `bigint` để không làm tròn sai. Ở dự án thật, nên bổ sung `MoneyVnd.multiply(Quantity)` và một `Quantity` Value Object nhằm giữ cả phép nhân và tính hợp lệ của số lượng trong miền.

`Order.place` nhận số tiền phí và phiên bản quy tắc, **không biết hạng khách**. Use case phải bảo đảm phí đưa vào được tính theo chiến lược phù hợp; entity bảo vệ vòng đời và thông tin tối thiểu để đơn có thể lưu và đối soát.

### 6.2. Use case điều phối dữ liệu và các port

~~~ts
// application/ports.ts
import { MoneyVnd } from "../domain/money-vnd";
import { Order } from "../domain/order";
import type { CustomerTier } from "../domain/service-fee-policies";

export type CustomerProfile = Readonly<{
  id: string;
  tier: CustomerTier;
  canOrder: boolean;
}>;

export interface CustomerReader {
  findById(customerId: string): Promise<CustomerProfile | null>;
}

export interface CatalogReader {
  getPrices(
    skus: readonly string[],
  ): Promise<ReadonlyMap<string, MoneyVnd>>;
}

export interface OrderWriter {
  save(order: Order): Promise<void>;
}

export interface OrderIdGenerator {
  next(): string;
}
~~~

Các port trên mô tả **nhu cầu của application**. Adapter SQL/HTTP ngoài vòng trong hiện thực chúng, thực hiện mapping dữ liệu và transaction. Không có `PrismaClient`, `Express.Request` hoặc JSON response nằm trong domain strategy.

~~~ts
// application/place-order.ts
import { Order, InvalidOrder } from "../domain/order";
import { ServiceFeePolicies } from "../domain/service-fee-policies";
import type {
  CustomerReader, CatalogReader, OrderWriter, OrderIdGenerator,
} from "./ports";

export type PlaceOrderInput = Readonly<{
  authenticatedCustomerId: string;
  items: readonly { sku: string; quantity: number }[];
}>;

export type PlaceOrderOutput = Readonly<{
  orderId: string;
  subtotalVnd: string;
  serviceFeeVnd: string;
  totalVnd: string;
  feeRuleVersion: string;
}>;

export class PlaceOrder {
  constructor(
    private readonly customers: CustomerReader,
    private readonly catalog: CatalogReader,
    private readonly orders: OrderWriter,
    private readonly ids: OrderIdGenerator,
    private readonly feePolicies: ServiceFeePolicies,
  ) {}

  async execute(input: PlaceOrderInput): Promise<PlaceOrderOutput> {
    if (!input.authenticatedCustomerId?.trim() ||
        !Array.isArray(input.items) || input.items.length === 0) {
      throw new InvalidOrder("Thiếu khách hoặc sản phẩm");
    }

    const customer = await this.customers.findById(
      input.authenticatedCustomerId,
    );
    if (customer === null || !customer.canOrder) {
      throw new InvalidOrder("Khách không đủ điều kiện đặt hàng");
    }

    const prices = await this.catalog.getPrices(
      input.items.map((item) => item.sku),
    );
    const order = new Order(this.ids.next(), customer.id);
    for (const item of input.items) {
      const price = prices.get(item.sku);
      if (price === undefined) {
        throw new InvalidOrder("Không tìm thấy giá sản phẩm");
      }
      order.addLine(item.sku, item.quantity, price);
    }

    const subtotal = order.subtotal();
    const decision = this.feePolicies.calculate(customer.tier, subtotal);
    order.place(decision.fee, decision.ruleVersion);
    await this.orders.save(order);

    return {
      orderId: order.id,
      subtotalVnd: subtotal.toVndString(),
      serviceFeeVnd: decision.fee.toVndString(),
      totalVnd: order.total().toVndString(),
      feeRuleVersion: decision.ruleVersion,
    };
  }
}
~~~

Use case chỉ quyết định **trình tự lấy dữ liệu → tạo đơn → chọn/tính phí → chốt đơn → lưu → trả kết quả**. Nó không tự viết ba công thức tính phí. Input `authenticatedCustomerId` bắt buộc phải được tạo từ hệ thống xác thực đáng tin cậy tại adapter, **không lấy trực tiếp từ trường `customerId` do trình duyệt tự khai**.

Ví dụ chưa xử lý tồn kho, thuế, thanh toán, bảo lưu giá hoặc tính phí tại thời điểm xác nhận khác với lúc đặt. Các yêu cầu đó phải được xác định riêng trước khi dùng trong sản phẩm thật.

### 6.3. Composition root lắp ghép chiến lược

~~~ts
// infrastructure/bootstrap.ts (mã minh họa)
const feePolicies = new ServiceFeePolicies({
  STANDARD: new StandardFeeStrategy(),
  GOLD: new GoldFeeStrategy(),
  PARTNER: new PartnerFeeStrategy(),
});

const placeOrder = new PlaceOrder(
  new SqlCustomerReader(database),
  new SqlCatalogReader(database),
  new SqlOrderWriter(database),
  new UuidOrderIdGenerator(),
  feePolicies,
);

registerOrderRoutes(placeOrder);
~~~

Composition root có thể biết các lớp domain và infrastructure vì nó nằm ở vòng ngoài, chịu trách nhiệm lắp ghép. **Việc gắn các tier với chiến lược phải tuân theo quy tắc nghiệp vụ**; chỉ đưa danh sách khởi tạo vào bootstrap không tự biến phép chọn thành cơ chế kỹ thuật vô nghĩa. Trong các hệ thống có cấu hình chính sách động, cần kiểm soát ai được thay đổi cấu hình và thời điểm có hiệu lực.

~~~mermaid
flowchart TB
  subgraph INF["Vòng ngoài: controller, database, bootstrap"]
    HTTP["HTTP Adapter"]
    SQL["SQL Customer/Catalog/Order Adapters"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    UC["PlaceOrder Use Case"]
    PORT["CustomerReader / CatalogReader / OrderWriter"]
  end
  subgraph DOMAIN["Domain"]
    ORDER["Order Entity"]
    SELECT["ServiceFeePolicies"]
    STRATEGY["ServiceFeeStrategy"]
    VARIANTS["Standard / Gold / Partner Strategies"]
    MONEY["MoneyVnd"]
  end
  HTTP --> UC
  UC --> PORT
  UC --> ORDER
  UC --> SELECT
  SELECT --> STRATEGY
  VARIANTS -. "implement" .-> STRATEGY
  VARIANTS --> MONEY
  SQL -. "implement" .-> PORT
  ROOT --> UC
  ROOT --> SQL
  ROOT --> VARIANTS
~~~

Các mũi tên mô tả **phụ thuộc mã nguồn**. Khi use case chạy, lời gọi `OrderWriter.save` có thể đi ra SQL adapter; nhưng application phụ thuộc vào **port của chính nó**, không import SQL adapter. Domain fee strategy không phụ thuộc HTTP hoặc database.

## 7. Chọn biến thể: hợp đồng, thời điểm và nguồn dữ liệu

Một thuật toán đúng vẫn có thể bị dùng sai nếu hệ thống chọn sai biến thể. Nên mô tả rõ **quy tắc lựa chọn**:

| Câu hỏi | Quyết định cần có |
| --- | --- |
| **Dữ liệu chọn tier lấy ở đâu?** | Từ hồ sơ khách được xác nhận qua port, không lấy trường do client tự gửi. |
| **Chọn ở thời điểm nào?** | Trong ví dụ: ngay khi use case chốt đơn; không tính lại phí cũ mỗi khi hiển thị. |
| **Ai sở hữu mapping tier → strategy?** | Domain/business policy; composition root cung cấp hiện thực theo cấu hình đã được duyệt. |
| **Tier lạ được xử lý thế nào?** | Từ chối rõ ràng, không tự động tính 0 hoặc lặng lẽ chọn STANDARD. |
| **Nếu tier thay đổi đồng thời với đặt hàng?** | Cần chính sách ảnh chụp tại thời điểm đặt và bảo đảm nhất quán tương ứng. |
| **Khi công thức được cập nhật?** | Ghi phiên bản hoặc thời điểm hiệu lực; đơn đã chốt giữ phí và phiên bản cũ để đối soát. |

### 7.1. Tránh selection logic bị phân tán

Thiết kế kém:

~~~ts
// web controller:
const strategy = user.tier === "GOLD" ? new GoldFeeStrategy() : new StandardFeeStrategy();

// batch job khác:
const strategy = user.tier === "PARTNER" ? new PartnerFeeStrategy() : new GoldFeeStrategy();
~~~

Hai đường gọi đã chọn khác nhau đối với cùng một loại khách. Cần một **nguồn sự thật** cho cách chọn. Dữ liệu tin cậy đi qua port, selector có thể unit test độc lập, và use case không tự sáng chế “fallback”.

### 7.2. Thay phiên bản chính sách không có nghĩa sửa phí đã chốt

Nếu đơn `ORD-100` từng bị tính 2.000 VND theo `service-fee-v1`, rồi công thức STANDARD thay đổi, việc hiển thị lại đơn không nên tự tính lại phí bằng `v2`. Cần lưu **giá trị đã chốt** và **phiên bản hoặc nguồn quy tắc**; các thao tác điều chỉnh hồi tố phải là nghiệp vụ có tên rõ, có quyền và dấu vết kiểm toán.

Khi nhiều instance ứng dụng chạy song song với phiên bản khác nhau, hệ thống còn cần xác định **thời điểm hiệu lực**, chiến lược định tuyến hoặc dữ liệu cấu hình theo phiên bản. Chỉ ghi chuỗi `"v1"` mà không có quy trình triển khai/kiểm chứng chưa đủ bảo đảm mọi nơi tính giống nhau.

### 7.3. Biến thể cần dữ liệu bên ngoài thì sao?

Ví dụ phí phụ thuộc tỷ giá, khung giờ hoặc khu vực giao nhận. Domain policy có thể nhận `ExchangeRate`, `TimeWindow` hoặc `DeliveryZone` như **đầu vào đã chuẩn hóa**, thay vì tự gọi `fetch()` hoặc đọc system clock.

Use case hoặc một collaborator phù hợp gọi output port như `ExchangeRateProvider` hay `Clock` để lấy dữ liệu. Adapter hiện thực HTTP, database hoặc system time. Khi có dữ liệu, domain strategy tính toán thuần và có thể kiểm thử với input xác định.

Một domain service có thể cần abstraction trong một số mô hình DDD, nhưng **không vì thế mà import SDK vào domain**. Việc tách nguồn dữ liệu khỏi phép tính thường giúp kiểm soát thời điểm chốt và lỗi tích hợp rõ hơn.

## 8. Giữ hợp đồng khi số lượng biến thể tăng

Một interface tốt không phải interface ngắn nhất bằng mọi giá, mà là hợp đồng không che giấu những khác biệt khiến client phải viết xử lý ngoại lệ cho từng loại.

### 8.1. Khi thêm biến thể mới

Giả sử bổ sung tier `ENTERPRISE` với chính sách tính phí mới:

1. Xác nhận **hợp đồng chung có còn đủ** không: input là tiền hàng, output là phí dịch vụ?
2. Nếu vẫn đủ, tạo `EnterpriseFeeStrategy`, bổ sung tier và mapping có kiểm tra tính đầy đủ.
3. Viết **contract test dùng chung** và test công thức đặc thù.
4. Kiểm tra nguồn dữ liệu khách hàng, migration tier và thời điểm hiệu lực.
5. Cập nhật phiên bản quy tắc hoặc tài liệu đối soát theo quy trình.
6. Kiểm tra các use case khác có cần cùng cách tính không; tránh tạo đường bypass.

Nếu tier mới cần **thêm rủi ro tín dụng, nhiều khoản phí phụ, một lời gọi bên ngoài bất đồng bộ và một quyết định phê duyệt**, rất có thể `calculate(subtotal)` đã không còn là abstraction phù hợp cho mọi biến thể. Không nên ép chiến lược trả `null` hoặc giấu I/O trong một implementation để giữ nguyên interface hình thức.

### 8.2. Các lựa chọn thiết kế theo độ phức tạp

| Tình huống | Cách thiết kế có thể phù hợp | Cần tránh |
| --- | --- | --- |
| 2–3 biến thể rất nhỏ, cùng đổi trong một đợt. | Một hàm thuần với `switch` exhaustive và bảng test. | Tạo nhiều class/DI không đem lại giá trị. |
| Nhiều biến thể có công thức độc lập và thay đổi riêng. | `ServiceFeeStrategy` với từng implementation. | Một `if/else` lớn lặp lại ở nhiều use case. |
| Các biến thể cùng công thức, chỉ khác tỷ lệ và ngưỡng. | Một strategy nhận Value Object cấu hình **đã được phê duyệt**, hoặc một policy với bảng quy tắc. | Copy class chỉ đổi hằng số, không kiểm soát version. |
| Cần phối hợp nhiều chính sách khuyến mãi. | Một policy phối hợp có quy tắc ưu tiên/cộng dồn rõ ràng. | Cho mỗi strategy tự gọi strategy khác không kiểm soát. |
| Chính sách đổi thường xuyên qua cấu hình quản trị. | Rule/config model có schema, version, validation và test scenario. | Dùng `eval` biểu thức tùy ý hoặc bỏ kiểm tra bất biến. |
| Phần thay đổi chỉ là nhà cung cấp database/email. | Output port với infrastructure adapter. | Đưa cơ chế I/O vào domain strategy. |

**Chiến lược có cấu hình** và **nhiều class** không phải hai cực loại trừ. Nếu khác biệt chỉ là dữ liệu, dùng cấu hình có thể đơn giản hơn; nếu khác biệt là thuật toán và invariant, các implementation riêng giúp hợp đồng rõ hơn.

### 8.3. Ghép nhiều chiến lược và thứ tự áp dụng

Hệ thống có thể cho phép *giảm giá thành viên*, *mã khuyến mãi*, *miễn phí dịch vụ* và *hoàn phí* cùng lúc. Khi đó không nên giả định mọi chính sách có thể cộng tùy ý:

- Giảm 10% rồi trừ 20.000 VND có thể khác trừ 20.000 VND rồi giảm 10%.
- Một mã chỉ áp dụng khi **không có** khuyến mãi khác.
- Tổng giảm có thể có mức trần chung hoặc không được vượt giá trị đơn.
- Một số chương trình có thứ tự ưu tiên hoặc chỉ chọn quyền lợi tốt nhất.

Đó là **chính sách phối hợp** riêng, có input/output và kiểm thử riêng. Dùng Strategy Pattern cho từng công thức không tự quyết định được thứ tự kết hợp hay trách nhiệm bảo vệ bất biến. Entity hoặc domain policy phải giữ những bảo đảm chung có ý nghĩa.

## 9. Kiểm thử hợp đồng và kiểm thử biến thể

Thiết kế chiến lược chỉ có ích khi mỗi implementation có thể được kiểm chứng **vừa đúng luật riêng vừa đúng lời hứa chung**.

### 9.1. Ma trận kiểm thử quy tắc

| Trường hợp | STANDARD | GOLD | PARTNER |
| --- | --- | --- | --- |
| Tiền hàng 1.000 VND | 2.000 | 20 | 1.500 |
| Tiền hàng 100.000 VND | 3.000 | 2.000 | 1.500 |
| Tiền hàng 2.000.000 VND | 60.000 | 30.000 | 1.500 |
| Tiền hàng 101 VND | 2.000 | 2 (floor của 2,02) | 1.500 |
| Tiền hàng bằng 0 | **Từ chối tại selector** | **Từ chối** | **Từ chối** |
| Tier không được hỗ trợ | **Lỗi có tên** | — | — |

Hãy phân biệt **test chính sách lựa chọn** (selector và điều kiện chung) với **test công thức** (từng chiến lược). Không chỉ kiểm tra ví dụ đẹp; cần các ngưỡng làm tròn, mức tối thiểu và mức tối đa.

### 9.2. Unit test biến thể và chọn chính sách

~~~ts
// domain/service-fee-policies.test.ts (minh họa)
import { strict as assert } from "node:assert";
import { MoneyVnd } from "./money-vnd";
import {
  StandardFeeStrategy, GoldFeeStrategy, PartnerFeeStrategy,
} from "./service-fee-strategy";
import {
  ServiceFeePolicies, InvalidFeeBasis, UnsupportedCustomerTier,
} from "./service-fee-policies";

const policies = new ServiceFeePolicies({
  STANDARD: new StandardFeeStrategy(),
  GOLD: new GoldFeeStrategy(),
  PARTNER: new PartnerFeeStrategy(),
});

const feeOf = (
  tier: "STANDARD" | "GOLD" | "PARTNER",
  subtotal: bigint,
) => policies.calculate(tier, MoneyVnd.of(subtotal)).fee.toVndString();

assert.equal(feeOf("STANDARD", 1_000n), "2000");
assert.equal(feeOf("STANDARD", 100_000n), "3000");
assert.equal(feeOf("GOLD", 101n), "2");
assert.equal(feeOf("GOLD", 2_000_000n), "30000");
assert.equal(feeOf("PARTNER", 2_000_000n), "1500");

assert.throws(
  () => policies.calculate("GOLD", MoneyVnd.zero()),
  InvalidFeeBasis,
);
assert.throws(
  () => policies.calculate(
    "UNKNOWN" as "STANDARD",
    MoneyVnd.of(10_000n),
  ),
  UnsupportedCustomerTier,
);
~~~

Một test hạng khách lạ quan trọng vì dữ liệu đến từ database hoặc hệ thống ngoài có thể không khớp union type được khai báo trong TypeScript. **Type checker không thay cho validation ở trust boundary**.

### 9.3. Contract test chung cho mọi implementation

~~~ts
import type { ServiceFeeStrategy } from "./service-fee-strategy";

const allStrategies: readonly ServiceFeeStrategy[] = [
  new StandardFeeStrategy(),
  new GoldFeeStrategy(),
  new PartnerFeeStrategy(),
];

for (const strategy of allStrategies) {
  const subtotal = MoneyVnd.of(101n);
  const first = strategy.calculate(subtotal);
  const second = strategy.calculate(subtotal);

  assert.equal(first.equals(second), true); // Tính xác định
  assert.equal(first.lessThan(MoneyVnd.zero()), false); // Không âm
  assert.equal(subtotal.toVndString(), "101"); // Không đổi đầu vào
}
~~~

Test hợp đồng này **không** khẳng định phí luôn nhỏ hơn tiền hàng, vì chính sách STANDARD và PARTNER có thể có khoản phí tối thiểu hoặc cố định lớn hơn một đơn rất nhỏ. Hợp đồng chung chỉ gồm những bảo đảm **thực sự đúng với mọi biến thể**.

Vì `MoneyVnd` không có phép tạo giá trị âm, phép kiểm tra không âm ở đây là một ví dụ minh họa thuộc tính chung. Trong ứng dụng thực, có thể kiểm tra độc lập bằng contract test trên dữ liệu serialize hoặc các thuộc tính miền khác có ý nghĩa hơn.

### 9.4. Use case test và integration test

| Tầng | Nội dung cần chứng minh | Phương tiện |
| --- | --- | --- |
| Domain/strategy | Công thức, giới hạn, làm tròn, không tác động phụ. | Unit test trực tiếp. |
| Domain/selector | Đúng tier chọn đúng strategy; tier lạ bị từ chối; input chung hợp lệ. | Unit test với strategy giả hoặc các hiện thực thật. |
| Use case | Lấy tier từ hồ sơ đáng tin, giá từ catalog, chốt phí, yêu cầu lưu trước khi trả thành công. | Fake `CustomerReader`, `CatalogReader`, `OrderWriter`. |
| Persistence adapter | Lưu đúng tiền phí, phiên bản quy tắc và tiền hàng; không mất chữ số của `bigint`. | Integration test database. |
| HTTP adapter | Không lấy tier/giá từ field không đáng tin; lỗi được ánh xạ đúng. | API/adapter test. |
| Kiến trúc | Domain không import Express/ORM; application không import adapter cụ thể. | Static architecture test/lint. |

Ví dụ kiểm tra use case khi lưu:

~~~ts
// Mã minh họa, giả định các class và import ở phần trên đã có.
const saved: Order[] = [];
const useCase = new PlaceOrder(
  {
    async findById(id) {
      return { id, tier: "GOLD", canOrder: true };
    },
  },
  {
    async getPrices() {
      return new Map([["book", MoneyVnd.of(1_000_000n)]]);
    },
  },
  {
    async save(order) {
      saved.push(order);
    },
  },
  { next: () => "order-42" },
  policies,
);

const result = await useCase.execute({
  authenticatedCustomerId: "customer-1",
  items: [{ sku: "book", quantity: 2 }],
});

assert.deepEqual(result, {
  orderId: "order-42",
  subtotalVnd: "2000000",
  serviceFeeVnd: "30000",
  totalVnd: "2030000",
  feeRuleVersion: "service-fee-v1",
});
assert.equal(saved.length, 1);
assert.equal(saved[0].status, "PLACED");
~~~

Fake `OrderWriter` chỉ xác nhận use case **gọi và xử lý hợp đồng**. Nó không chứng minh adapter thật có transaction, lưu version đúng hoặc xử lý request đồng thời an toàn; cần integration test riêng.

## 10. Những lỗi thiết kế thường gặp

### 10.1. Interface chung nhưng ngữ nghĩa khác nhau

Một chiến lược trả số tiền phí, chiến lược khác trả tổng phải thanh toán dù đều dùng `calculate(MoneyVnd): MoneyVnd` sẽ phá hợp đồng. Hãy đổi tên hoặc chia hợp đồng, chuẩn hóa ý nghĩa input/output và viết test theo **hành vi**, không chỉ theo chữ ký.

### 10.2. Dùng class strategy cho mọi nhánh đơn giản

Tạo 30 class chỉ khác một hằng số, cùng thay trong mỗi đợt cấu hình, có thể khiến hệ thống khó đọc hơn. Cân nhắc bảng quy tắc hoặc strategy nhận dữ liệu cấu hình đã kiểm tra. **Thiết kế nên phục vụ sự biến thiên thực tế**.

### 10.3. Để controller chọn strategy dựa trên dữ liệu client tự khai

Nếu người gọi gửi `tier: "PARTNER"` để hưởng phí thấp, đây là lỗ hổng nghiệp vụ. Hạng khách phải đến từ nguồn đáng tin cậy; use case/selector mới quyết định chính sách.

### 10.4. Chiến lược tự truy cập ORM hoặc gửi HTTP

Một `GoldFeeStrategy` gọi database để tìm khách hoặc SDK để hỏi tỷ giá sẽ gắn thuật toán với công nghệ và khiến unit test khó hơn. Đưa I/O qua port, chuyển dữ liệu đã chuẩn hóa vào domain. Không biến domain strategy thành adapter trá hình.

### 10.5. Fallback không được phê duyệt

Tự chọn STANDARD hoặc phí 0 khi tier không nhận diện được có thể gây thất thu và làm lỗi dữ liệu bị che giấu. Chỉ dùng fallback nếu nghiệp vụ **đã định nghĩa hành vi đó như một quy tắc**, với kiểm thử và giới hạn rõ.

### 10.6. Một policy version cho mọi trường hợp nhưng không lưu kết quả đã chốt

Nếu dùng phiên bản mới để tính lại đơn lịch sử, báo cáo hoặc hoàn phí có thể sai. Lưu phí đã áp dụng và phiên bản/nguồn chính sách cần thiết; thay đổi hồi tố qua use case có audit.

### 10.7. Biến thể yêu cầu thêm tham số bí mật

Ví dụ `PartnerFeeStrategy` cần `partnerContractId` nhưng interface chỉ có subtotal và implementation âm thầm đọc một biến môi trường. Đây là dấu hiệu **hợp đồng sai**. Nếu contract ID là dữ liệu nghiệp vụ bắt buộc, đưa vào context với ngữ nghĩa rõ hoặc tạo một boundary riêng nếu không còn cùng loại quyết định.

### 10.8. Nhầm định nghĩa chiến lược với định nghĩa lựa chọn

Thuật toán GOLD tính 2% có trần là một quy tắc; việc khách nào thuộc GOLD, tier có hiệu lực khi nào, ưu tiên tier khi khách có nhiều quyền lợi là quy tắc khác. Hai phần nên có owner và kiểm thử tương ứng.

### 10.9. Chỉ kiểm thử strategy, bỏ qua persistence và cạnh tranh

Hai request có thể cùng đọc hạng khách cũ rồi dùng chính sách khác với thời điểm chốt được yêu cầu. Khi phí phải gắn với một bản giá/tier xác định, application cần chốt snapshot hoặc yêu cầu nhất quán; adapter phải thực hiện transaction/concurrency phù hợp. Unit test chiến lược không chứng minh được điều đó.

## 11. Quy trình refactor từ if/else lớn sang hợp đồng chiến lược

Với một use case đã có nhiều nhánh tính phí, có thể thực hiện từng bước:

1. **Tách quy tắc thành bảng quyết định:** tier, công thức, ngưỡng, giới hạn, cách làm tròn và điều kiện áp dụng.
2. **Xác định owner:** phần nào là bất biến của entity, phần nào là chính sách biến thể, phần nào là điều phối hay I/O.
3. **Viết test đặc tả hành vi hiện tại:** gồm các trường hợp biên và các giá trị mà nghiệp vụ đã xác nhận đúng.
4. **Chuẩn hóa dữ liệu miền:** dùng `MoneyVnd` cho tiền và kiểu tier hữu hạn; không trao đổi `number` mơ hồ qua vòng trong.
5. **Định nghĩa hợp đồng chung:** tiền điều kiện, output, lỗi, bảo đảm thuần và điều kiện phiên bản.
6. **Tách thuật toán thành chiến lược:** giữ công thức cùng ngữ nghĩa, kiểm thử từng biến thể.
7. **Đưa quy tắc chọn vào một selector:** không để controller/use case khác tự xây nhánh riêng.
8. **Lắp ghép tại composition root:** cung cấp đầy đủ implementation và adapter tương ứng.
9. **Chạy unit, contract và integration test:** kiểm tra kết quả chốt, serialization, thông tin version và trường hợp lỗi.
10. **Xóa đường tính cũ sau khi kiểm chứng:** tránh hai công thức đang hoạt động song song.

Nếu refactor đồng thời làm đổi chính sách (ví dụ tăng phí STANDARD), hãy tách commit hoặc tài liệu thay đổi nghiệp vụ khỏi việc tái tổ chức mã. **Refactor** nên giữ hành vi cũ trong phạm vi đã thỏa thuận, còn thay đổi luật cần được duyệt và kiểm thử riêng.

## 12. Bài tập thực hành

### Bài tập A — Chọn đúng hợp đồng cho phí giao hàng

Hệ thống có giao thường, giao nhanh và giao quốc tế. Phí tính theo khối lượng, vùng giao và khung thời gian; giao quốc tế còn phụ thuộc thông tin hải quan.

**Yêu cầu:** xác định liệu `calculate(subtotal: MoneyVnd)` còn phù hợp không và thiết kế lại input.

**Gợi ý:** Không. Có thể cần `ShippingQuoteContext` chứa `Weight`, `DeliveryZone`, `ServiceLevel` và các dữ liệu nghiệp vụ cần thiết. Nếu giao quốc tế cần đầu vào/hậu điều kiện khác hẳn, có thể cần một hợp đồng riêng; không dùng `any` hay dữ liệu ẩn. I/O lấy biểu phí qua port, adapter thực hiện công nghệ.

### Bài tập B — Bổ sung tier ENTERPRISE

ENTERPRISE trả 1% tiền hàng nhưng không quá 10.000 VND. Hãy mô tả các thay đổi cần làm.

**Gợi ý:** Tạo `EnterpriseFeeStrategy` hiện thực `ServiceFeeStrategy`, bổ sung `CustomerTier` và mapping trong selector/composition root, cập nhật phiên bản, migration/validation dữ liệu, unit test 1%, mức trần và contract test chung. Use case `PlaceOrder` không cần thêm `if (tier === "ENTERPRISE")` nếu hợp đồng giữ nguyên.

### Bài tập C — Có nên gộp tất cả phép tính vào Value Object?

Một thành viên GOLD được áp dụng quy tắc tính phí tối đa 30.000 VND. Có nên đưa điều kiện `tier === "GOLD"` vào `MoneyVnd`?

**Gợi ý:** Không nên. `MoneyVnd` sở hữu phép toán tiền và làm tròn; nó không cần biết phân nhóm khách. Domain strategy sở hữu công thức của GOLD, selector sở hữu lựa chọn tier. Đây là cách tránh một Value Object có nhiều lý do thay đổi.

### Bài tập D — Fallback khi gặp tier lạ

Database trả `tier = "VIP_NEW"` khi ứng dụng chưa triển khai chính sách tương ứng. Một lập trình viên đề xuất mặc định phí 0 để đơn vẫn chạy.

**Gợi ý:** Đây là quyết định nghiệp vụ và rủi ro tài chính. Không tự chọn fallback. Boundary nên từ chối có mã lỗi phù hợp hoặc áp dụng chính sách fallback **đã được phê duyệt**, giám sát dữ liệu và có test cho tier không hỗ trợ.

### Bài tập E — Chính sách thay đổi trong lúc đặt hàng

Một khách được nâng từ STANDARD lên GOLD giữa lúc use case đọc thông tin và lúc giao dịch lưu đơn. Cần xác định những gì?

**Gợi ý:** Quy định tại thời điểm nào tier có hiệu lực, giá/phiên bản chính sách nào được chốt, cách lưu dấu vết và cơ chế bảo vệ thay đổi đồng thời. Có thể lưu snapshot tier + phiên bản rule vào đơn, kết hợp optimistic locking hoặc giao dịch thích hợp. Strategy thuần không tự giải quyết transaction.

### Bài tập F — Kiểm thử khả năng thay thế

Một `ExperimentalFeeStrategy` trả về `total = subtotal + fee` thay vì chỉ `fee`, mặc dù cùng kiểu `MoneyVnd`. Nó có tuân thủ interface không?

**Gợi ý:** Về cú pháp TypeScript có thể có, nhưng **vi phạm hợp đồng ngữ nghĩa**. Client kỳ vọng tiền phí và có thể cộng nó một lần nữa vào tổng. Cần sửa strategy, định nghĩa contract test thể hiện ngữ nghĩa và không đánh đồng compatibility của chữ ký với substitutability của hành vi.

## 13. Checklist review domain strategy

- [ ] Mỗi biến thể biểu diễn **cùng một loại quyết định nghiệp vụ**, không trộn I/O hoặc giao thức.
- [ ] Hợp đồng xác định rõ input, đơn vị, thời điểm áp dụng, output, lỗi và bất biến chung.
- [ ] Các implementation không đòi thêm điều kiện ẩn và không trả kết quả khác nghĩa.
- [ ] Logic chọn chiến lược được sở hữu tập trung và dựa trên dữ liệu đáng tin cậy.
- [ ] Value Object bảo vệ phép toán; entity bảo vệ trạng thái; strategy bảo vệ công thức biến thể.
- [ ] Use case điều phối và giao tiếp qua port, không viết lại các nhánh công thức.
- [ ] Domain không import HTTP, ORM, SDK hoặc module infrastructure.
- [ ] Không có fallback ngoài quy tắc nghiệp vụ được phê duyệt.
- [ ] Quy định làm tròn, ngưỡng, trần và các trường hợp rất nhỏ/lớn đều có test.
- [ ] Có contract test chung và test riêng từng chiến lược.
- [ ] Nếu có phiên bản chính sách, thông tin chốt được lưu để đối soát.
- [ ] Nếu cần tính nhất quán qua nhiều bản ghi hoặc hệ thống, có yêu cầu transaction/concurrency riêng.
- [ ] Cân nhắc bảng quy tắc, policy tham số hoặc hàm thuần nếu Strategy Pattern gây quá nhiều lớp.
- [ ] Composition root lắp ghép đầy đủ biến thể và adapter; application không phụ thuộc lớp lưu trữ cụ thể.

## Kết luận

Biểu diễn chiến lược nghiệp vụ có nhiều biến thể không dừng ở việc tạo một interface và ba lớp `calculate()`. **Hợp đồng phù hợp** phải nói rõ ý nghĩa đầu vào/đầu ra, bất biến, lỗi, cách làm tròn, tác động phụ và điều kiện thay thế giữa các implementation. Cần tách **lựa chọn biến thể** khỏi **thuật toán biến thể**, đồng thời lưu phiên bản và kết quả đã chốt khi nghiệp vụ yêu cầu truy vết.

Trong Clean Architecture, domain service giữ chính sách phí, Value Object giữ phép toán tiền, entity bảo vệ trạng thái, use case điều phối qua các port, adapter thực hiện I/O và composition root lắp ghép thành phần. Nhờ **Dependency Rule**, doanh nghiệp có thể thêm hoặc đổi một chính sách cho từng nhóm khách mà không phải viết lại controller, database adapter hay các phép toán miền cốt lõi.
