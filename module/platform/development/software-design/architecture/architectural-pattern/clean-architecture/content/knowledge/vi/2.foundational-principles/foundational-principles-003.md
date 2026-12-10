# Cohesion, coupling và tác động của chúng tới ranh giới module

## 1. Vì sao cohesion và coupling quyết định chất lượng ranh giới?

Giả sử một hệ thống bán hàng có lớp `CheckoutController` vừa nhận HTTP request, tính tổng tiền, tra hạng khách hàng trong cơ sở dữ liệu, áp dụng ưu đãi, tạo đơn hàng và gửi email. Khi chính sách giảm giá thay đổi, nhóm phát triển phải sửa mã ở lớp HTTP; khi thay PostgreSQL bằng nguồn dữ liệu khác, cùng lớp đó lại thay đổi; khi bổ sung giao diện dòng lệnh, logic tính giá có nguy cơ bị sao chép.

Vấn đề không nằm ở tên lớp hay số dòng mã. Các trách nhiệm thay đổi vì **những lý do khác nhau** đang bị đặt chung một chỗ, trong khi chính sách nghiệp vụ lại biết quá nhiều về công nghệ bên ngoài. Hai khái niệm giúp phân tích tình huống này là:

- **Cohesion (tính gắn kết nội tại):** các thành phần trong một module liên quan chặt chẽ đến cùng một mục đích, quy tắc hoặc lý do thay đổi đến mức nào.
- **Coupling (mức độ phụ thuộc giữa các module):** một module cần biết hoặc dựa vào những chi tiết, hợp đồng và hành vi nào của module khác để hoạt động.

Mục tiêu thiết kế thường là **cohesion cao, coupling được kiểm soát**. Trong Clean Architecture, mục tiêu đó đi kèm **Dependency Rule**: phụ thuộc ở mức mã nguồn phải hướng từ các lớp bên ngoài vào các chính sách bên trong. Kết quả mong muốn là entity và use case có thể tồn tại, được kiểm thử và tiến hóa mà không bị ràng buộc vào UI, cơ sở dữ liệu hoặc framework cụ thể.

> **Phạm vi thuật ngữ:** Trong bài này, *module* là một đơn vị có trách nhiệm và giao diện phụ thuộc tương đối rõ, có thể được hiện thực bằng package, thư viện hoặc nhóm lớp. Module không nhất thiết tương ứng một microservice, một thư mục hay một đơn vị triển khai. *Ranh giới module* là nơi ta quyết định phần nào thuộc bên trong, phần nào giao tiếp qua hợp đồng công khai.

## 2. Cohesion: những thứ nào nên sống cùng nhau?

Một module có cohesion cao khi các thành phần của nó cùng thực hiện một năng lực nghiệp vụ hoặc cùng duy trì các bất biến liên quan. Ví dụ, `Cart` kiểm tra số lượng sản phẩm hợp lệ, tính tiền hàng và bảo vệ quy tắc về giỏ hàng có tính gắn kết cao hơn một lớp `CommonService` vừa tính khuyến mãi, vừa gửi email, vừa định dạng HTTP response.

### 2.1. Nhận diện bằng trách nhiệm và lý do thay đổi

Hãy xét ba tác nhân thay đổi:

1. Bộ phận kinh doanh thay đổi quy tắc giảm giá khách hàng GOLD.
2. Nhóm hạ tầng chuyển dữ liệu hạng khách hàng từ SQL sang một API.
3. Nhóm sản phẩm cung cấp thêm API GraphQL bên cạnh REST.

Nếu một module bị sửa trong cả ba tình huống, nó có khả năng đang ôm nhiều trách nhiệm độc lập. Một thiết kế gắn kết hơn sẽ để quy tắc giảm giá trong **domain policy**, điều phối việc lấy hạng khách hàng và tính giá trong **use case**, còn cách truy xuất SQL/API và cách nhận REST/GraphQL thuộc về **adapter**.

Không phải mọi phương thức trong cùng module đều phải giống nhau. Cohesion là sự thống nhất về *mục đích và các bất biến*, không phải sự trùng lặp về cú pháp, kiểu dữ liệu hay tên hàm.

### 2.2. Một số mức gắn kết thường gặp

| Dấu hiệu | Ví dụ | Hệ quả đối với ranh giới |
| --- | --- | --- |
| **Ngẫu nhiên hoặc theo nhãn kỹ thuật** | `Utils` chứa cả giảm giá, chuyển đổi ngày, gửi email | Không có lý do thay đổi chung; khó biết module chịu trách nhiệm gì. |
| **Theo luồng công việc** | Một use case đọc hạng khách hàng, áp dụng chính sách và trả báo giá | Có thể phù hợp vì các bước cùng phục vụ một kết quả sử dụng cụ thể. |
| **Theo dữ liệu/bất biến** | `Cart` quản lý các dòng hàng và quy tắc tính tổng tiền | Có liên kết nghiệp vụ rõ; dễ xác định nơi bảo vệ tính hợp lệ. |
| **Theo năng lực/chính sách nghiệp vụ** | `DiscountPolicy` quy định mức giảm theo hạng khách hàng | Các thay đổi liên quan đến chính sách có một nơi tập trung. |

Các mức này là công cụ suy nghĩ, không phải thang điểm cứng. Đặc biệt, một use case cần phối hợp nhiều hành động vẫn có thể rất cohesive nếu chúng cùng phục vụ một mục tiêu của tác nhân sử dụng. Ngược lại, gom mọi lớp truy cập cơ sở dữ liệu vào một module lớn chỉ vì chúng đều dùng SQL thường tạo cohesion nghiệp vụ thấp.

### 2.3. Cohesion cũng có giới hạn

Một module quá lớn có thể chứa nhiều lý do thay đổi. Tuy nhiên, chia mỗi hàm thành một package hoặc tạo một interface cho mọi lớp cũng làm các quy tắc vốn gắn bó bị phân tán. Ranh giới hợp lý nên giữ các bất biến cần thay đổi cùng nhau ở gần nhau và tách những phần có vòng đời thay đổi khác nhau.

Ví dụ, không nên tách phép kiểm tra `quantity > 0` ra một dịch vụ mạng nếu nó là bất biến căn bản của `Cart`. Việc tách này đẩy trách nhiệm duy trì tính hợp lệ ra khỏi chủ sở hữu dữ liệu và tạo thêm phụ thuộc không cần thiết.

## 3. Coupling: module biết gì về nhau?

Hai module có coupling khi một module dựa vào hợp đồng, loại dữ liệu, hành vi, trình tự gọi hoặc trạng thái của module khác. Coupling không tự động là lỗi: `PriceCart` phải sử dụng `Cart` và `DiscountPolicy` để thực hiện chính sách giá. Điều quan trọng là **phụ thuộc vào cái gì, theo hướng nào và chi phí thay đổi của hợp đồng đó ra sao**.

### 3.1. Những dạng coupling đáng chú ý

| Dạng phụ thuộc | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Qua dữ liệu/hợp đồng tường minh** | Use case nhận `PriceCartInput` chỉ gồm mã khách hàng và dòng hàng | Thường chấp nhận được khi hợp đồng nhỏ, ổn định và có ý nghĩa nghiệp vụ. |
| **Qua cấu trúc dữ liệu quá rộng (stamp coupling)** | Chính sách giảm giá nhận toàn bộ `HttpRequest` hoặc ORM model chỉ để đọc `tier` | Truyền đúng thông tin nghiệp vụ cần thiết; ánh xạ tại boundary. |
| **Qua cờ điều khiển (control coupling)** | `processOrder(order, useSql, sendEmail, isRest)` | Đưa lựa chọn công nghệ và kênh tương tác ra adapter/composition root; phân tách hành vi nếu cần. |
| **Qua trạng thái dùng chung** | Nhiều module đọc và sửa một biến toàn cục `currentDiscount` | Đặt quyền sở hữu trạng thái rõ ràng; truyền dữ liệu hoặc gọi qua hợp đồng. |
| **Qua thứ tự/thời điểm** | Module A chỉ đúng nếu B đã gọi `initialize()` trước, nhưng không có hợp đồng thể hiện | Làm rõ lifecycle và trạng thái; cấu hình trong composition root hoặc dùng quy trình tường minh. |
| **Qua chi tiết nội bộ** | Domain gọi trực tiếp ORM, truy cập bảng SQL hoặc biết cấu trúc HTTP response | Che chi tiết hạ tầng sau port; giữ model của domain độc lập. |

Đây là các kiểu nhận diện rủi ro, không phải bảng xếp hạng tuyệt đối. Một hợp đồng nhỏ nhưng thay đổi mỗi ngày vẫn có thể khiến hai nhóm phải phối hợp liên tục. Ngược lại, một phụ thuộc rõ ràng vào policy domain ổn định có thể là lựa chọn đúng.

### 3.2. Ba loại phụ thuộc dễ bị bỏ sót

**Phụ thuộc ở mức mã nguồn.** `import`, kiểu tham số, interface, kế thừa và lời gọi trực tiếp quyết định mã nào phải biên dịch cùng mã nào. Đây là trọng tâm của Dependency Rule.

**Phụ thuộc khi chạy.** Một use case có thể gọi một SQL adapter qua interface. Tại thời điểm chạy, luồng gọi đi từ use case tới SQL; ở mức mã nguồn, adapter lại `import` interface do tầng ứng dụng sở hữu. Hai hướng này **không cần trùng nhau**.

**Phụ thuộc về dữ liệu và vận hành.** Hai service dù không import mã của nhau vẫn coupling chặt nếu cùng ghi một bảng, cùng dựa vào một định dạng event không quản lý phiên bản, hoặc buộc triển khai đồng thời. Chia một monolith thành microservice không tự loại bỏ các phụ thuộc này.

Vì vậy, đếm số câu lệnh `import` chỉ cho biết một phần của coupling. Cần quan sát cả sự rò rỉ mô hình, ranh giới transaction, cách phát hành hợp đồng và tần suất phải sửa cùng nhau.

## 4. Khi cohesion và coupling định hình ranh giới module

Một ranh giới tốt có hai tính chất bổ trợ:

1. **Bên trong có sự gắn kết:** các quy tắc, bất biến hoặc bước điều phối phục vụ cùng một mục tiêu được đặt gần nhau.
2. **Bên ngoài có hợp đồng có chủ đích:** module công bố đúng phần các bên khác cần; chi tiết triển khai, trạng thái trung gian và công nghệ được giấu sau hợp đồng.

Xét năng lực tính giá:

| Quyết định | Chủ sở hữu phù hợp | Lý do |
| --- | --- | --- |
| Dòng hàng hợp lệ, cách cộng tiền hàng | Entity/value object của domain | Đây là bất biến và phép tính nghiệp vụ cốt lõi. |
| Khách GOLD được giảm bao nhiêu | Domain policy `DiscountPolicy` | Thay đổi theo quyết định kinh doanh, độc lập với HTTP/SQL. |
| Lấy hạng khách rồi yêu cầu tính giá | Use case `PriceCart` | Đây là trình tự đáp ứng một nhu cầu sử dụng. |
| Đọc hạng khách từ SQL, ánh xạ bản ghi | Outbound adapter | Là chi tiết hạ tầng, có thể thay thế. |
| Đọc JSON request, xác thực hình dạng, trả HTTP status | Inbound HTTP adapter | Là giao thức giao tiếp với bên ngoài. |
| Chọn adapter và nối phụ thuộc thực tế | Composition root | Cấu hình ở biên hệ thống, nơi được phép biết các implementation. |

### 4.1. Không chỉ có hai lựa chọn “gộp” và “tách”

Có thể giữ `Cart`, `DiscountPolicy` và `PriceCart` trong cùng một đơn vị triển khai, nhưng vẫn có ranh giới **domain → application → adapters** rõ ràng. Ngược lại, có thể tách chúng thành nhiều package nhưng để `DiscountPolicy` nhận `PrismaClient`, khiến sự phụ thuộc vào database vẫn tồn tại.

Ranh giới kiến trúc là **quy tắc phụ thuộc và quyền sở hữu**, không đơn thuần là cấu trúc thư mục.

### 4.2. Quy tắc phụ thuộc của Clean Architecture

Sơ đồ dưới đây biểu diễn **hướng phụ thuộc mã nguồn**:

```mermaid
flowchart LR
    HTTP["HTTP adapter"] --> APP["Application / Use case<br/>PriceCart + CustomerTierReader"]
    SQL["SQL adapter"] --> APP
    APP --> DOMAIN["Domain<br/>Cart + DiscountPolicy"]
    ROOT["Composition root"] --> HTTP
    ROOT --> SQL
    ROOT --> APP
    ROOT --> DOMAIN
```

- **Domain** không import ứng dụng, HTTP, SQL hay framework.
- **Application** sử dụng domain và định nghĩa các *port* cần thiết cho use case. Nó không import adapter cụ thể.
- **Inbound adapter** chuyển dữ liệu từ bên ngoài sang input của use case.
- **Outbound adapter** hiện thực port của tầng application và chuyển đổi dữ liệu hạ tầng sang khái niệm nghiệp vụ.
- **Composition root** tham chiếu các implementation để lắp ráp đối tượng khi ứng dụng khởi động.

Trong lúc chạy, `PriceCart` có thể gọi `SqlCustomerTierReader` thông qua `CustomerTierReader`. Điều đó vẫn tuân thủ Dependency Rule vì use case chỉ biết hợp đồng nội bộ; adapter phụ thuộc ngược vào hợp đồng đó. Đây là **dependency inversion**: tầng có chính sách quyết định nó cần năng lực gì, tầng hạ tầng cung cấp năng lực ấy.

## 5. Ví dụ TypeScript: từ module gắn kết thấp tới các boundary rõ ràng

Yêu cầu đơn giản: nhận giỏ hàng và mã khách hàng; nếu hạng khách là `GOLD` thì giảm 10% tiền hàng, còn `STANDARD` thì không giảm. Đầu ra gồm tiền hàng, tiền giảm và tổng phải trả. Chúng ta cố ý bỏ qua thuế, phí vận chuyển và thanh toán để tập trung vào ranh giới.

### 5.1. Thiết kế ban đầu: chính sách dính vào framework và database

```ts
// Ví dụ cố ý đơn giản hóa để làm rõ vấn đề kiến trúc
class PricingController {
  constructor(private readonly prisma: PrismaClient) {}

  async post(req: Request, res: Response) {
    const customer = await this.prisma.customer.findUnique({
      where: { id: req.body.customerId }
    });

    const subtotalVnd = req.body.items.reduce(
      (sum: number, item: any) => sum + item.unitPriceVnd * item.quantity,
      0
    );
    const discountVnd =
      customer?.tier === "GOLD" ? Math.floor(subtotalVnd / 10) : 0;

    res.json({
      subtotalVnd,
      discountVnd,
      totalVnd: subtotalVnd - discountVnd
    });
  }
}
```

Trong một phương thức có ít nhất ba trách nhiệm: xử lý HTTP, truy cập SQL thông qua ORM và áp dụng chính sách giá. Mã hiện tại phụ thuộc trực tiếp vào `Request`, `Response`, `PrismaClient` và hình dạng bản ghi `customer`. Một bài kiểm thử quy tắc GOLD phải mang theo hoặc giả lập nhiều yếu tố không liên quan đến quy tắc đó. Đoạn mã cũng chưa xác thực đầu vào và chưa có xử lý trường hợp khách hàng không tồn tại.

### 5.2. Domain: giữ bất biến và chính sách cùng nhau

```ts
// domain/pricing.ts
export type CustomerTier = "STANDARD" | "GOLD";

export type CartItem = Readonly<{
  unitPriceVnd: number;
  quantity: number;
}>;

export class Cart {
  constructor(private readonly items: readonly CartItem[]) {
    if (
      items.length === 0 ||
      items.some(
        (item) =>
          !Number.isSafeInteger(item.unitPriceVnd) ||
          item.unitPriceVnd < 0 ||
          !Number.isSafeInteger(item.quantity) ||
          item.quantity <= 0
      )
    ) {
      throw new Error("Invalid cart");
    }
  }

  subtotalVnd(): number {
    const amount = this.items.reduce(
      (sum, item) => sum + item.unitPriceVnd * item.quantity,
      0
    );
    if (!Number.isSafeInteger(amount)) {
      throw new Error("Amount out of range");
    }
    return amount;
  }
}

export class DiscountPolicy {
  discountVnd(subtotalVnd: number, tier: CustomerTier): number {
    return tier === "GOLD" ? Math.floor(subtotalVnd / 10) : 0;
  }
}
```

`Cart` sở hữu điều kiện hợp lệ của dòng hàng và cách tính tiền hàng. `DiscountPolicy` sở hữu quy tắc 10%. Cả hai không có tên API route, tên bảng, thư viện ORM hay HTTP status. Chúng có cohesion cao theo các quy tắc nghiệp vụ của mình.

Ví dụ dùng **số nguyên VND** nhằm tránh sai số nhị phân khi biểu diễn phần lẻ tiền; ứng dụng thực tế cần xác định rõ đơn vị tiền, quy tắc làm tròn, thuế, giới hạn số tiền và cơ chế chống tràn số theo yêu cầu nghiệp vụ.

### 5.3. Application: use case và outbound port

```ts
// application/price-cart.ts
import {
  Cart,
  DiscountPolicy,
  type CartItem,
  type CustomerTier
} from "../domain/pricing";

export interface CustomerTierReader {
  getTier(customerId: string): Promise<CustomerTier>;
}

export type PriceCartInput = Readonly<{
  customerId: string;
  items: readonly CartItem[];
}>;

export type PriceCartOutput = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  totalVnd: number;
}>;

export class PriceCart {
  constructor(
    private readonly tiers: CustomerTierReader,
    private readonly discounts: DiscountPolicy
  ) {}

  async execute(input: PriceCartInput): Promise<PriceCartOutput> {
    const subtotalVnd = new Cart(input.items).subtotalVnd();
    const tier = await this.tiers.getTier(input.customerId);
    const discountVnd = this.discounts.discountVnd(subtotalVnd, tier);

    return {
      subtotalVnd,
      discountVnd,
      totalVnd: subtotalVnd - discountVnd
    };
  }
}
```

Use case gắn kết quanh một mục tiêu: **báo giá giỏ hàng cho một khách**. Nó cần đọc hạng khách, nhưng không cần biết hạng ấy nằm trong bảng SQL, REST API hay bộ nhớ. Port `CustomerTierReader` là hợp đồng do **application sở hữu**; phương thức trả về `CustomerTier` thuộc ngôn ngữ domain, không phải ORM entity.

Port này mô tả năng lực use case thật sự cần. Một `GenericRepository<T>` cung cấp hàng chục phương thức CRUD mà use case không sử dụng sẽ làm hợp đồng rộng, khó thay đổi và khó kiểm thử hơn.

### 5.4. Infrastructure: adapter ánh xạ chi tiết bên ngoài

```ts
// infrastructure/sql-customer-tier-reader.ts
import { type CustomerTier } from "../domain/pricing";
import { type CustomerTierReader } from "../application/price-cart";

type TierRow = { tier: string } | null;
type CustomerDatabase = {
  findTierByCustomerId(customerId: string): Promise<TierRow>;
};

export class SqlCustomerTierReader implements CustomerTierReader {
  constructor(private readonly db: CustomerDatabase) {}

  async getTier(customerId: string): Promise<CustomerTier> {
    const row = await this.db.findTierByCustomerId(customerId);
    if (row === null) {
      throw new Error("Customer not found");
    }
    if (row.tier !== "STANDARD" && row.tier !== "GOLD") {
      throw new Error("Unknown customer tier");
    }
    return row.tier;
  }
}
```

Adapter dịch bản ghi hạ tầng sang một khái niệm domain hợp lệ. Cơ chế xử lý lỗi có thể được tinh chỉnh bằng error type của application/domain và ánh xạ sang HTTP status tại inbound adapter; ví dụ chỉ tập trung vào hướng phụ thuộc. Tầng trong không import `CustomerDatabase`.

Tại **composition root**, chương trình khởi tạo nguồn dữ liệu thực tế, sau đó lắp ráp các đối tượng:

```ts
// bootstrap/main.ts (minh họa phần nối phụ thuộc)
const tierReader = new SqlCustomerTierReader(customerDb);
const priceCart = new PriceCart(tierReader, new DiscountPolicy());
const controller = new PriceCartHttpController(priceCart);
```

`PriceCartHttpController` ở đây đại diện inbound adapter thực hiện xác thực và ánh xạ HTTP; nó không nằm trong domain/application. Các biến `customerDb` và lớp HTTP controller được tạo hoặc định nghĩa trong cấu hình ứng dụng thực tế.

**Hướng gọi lúc chạy** có thể là `HTTP controller → PriceCart → CustomerTierReader → SQL adapter`. **Hướng phụ thuộc mã nguồn** là `HTTP adapter → application ← SQL adapter` và `application → domain`. Sự phân biệt này là điểm cốt lõi của Dependency Rule.

### 5.5. Kiểm thử use case không cần cơ sở dữ liệu

```ts
// test/price-cart.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  PriceCart,
  type CustomerTierReader
} from "../application/price-cart";
import { DiscountPolicy } from "../domain/pricing";

test("GOLD được giảm 10% trên tiền hàng", async () => {
  const fakeTiers: CustomerTierReader = {
    getTier: async () => "GOLD"
  };

  const useCase = new PriceCart(fakeTiers, new DiscountPolicy());
  const quote = await useCase.execute({
    customerId: "customer-1",
    items: [{ unitPriceVnd: 100_000, quantity: 2 }]
  });

  assert.deepEqual(quote, {
    subtotalVnd: 200_000,
    discountVnd: 20_000,
    totalVnd: 180_000
  });
});
```

Test kiểm tra kết quả nghiệp vụ bằng một fake port trong bộ nhớ. Nó không cần kết nối SQL, chạy HTTP server hay mock toàn bộ framework. Ngoài test use case, nên kiểm thử riêng adapter (ánh xạ row, lỗi dữ liệu) và inbound adapter (xác thực JSON, HTTP status). Các test phục vụ các hợp đồng khác nhau nên không thay thế nhau.

## 6. Một thay đổi sẽ lan đi xa đến đâu?

Ranh giới chỉ có ích nếu chúng làm giảm vùng mã cần sửa khi có thay đổi. Với cấu trúc trên:

| Tình huống | Nơi thay đổi dự kiến | Phần lõi có cần biết chi tiết bên ngoài? |
| --- | --- | --- |
| GOLD được giảm 15% thay vì 10% | `DiscountPolicy` và test quy tắc tương ứng | Không. |
| Chuyển SQL sang API để đọc hạng khách | Outbound adapter mới và cấu hình trong composition root | Không, nếu port vẫn đáp ứng đúng ngữ nghĩa. |
| Thêm GraphQL để xem báo giá | Inbound adapter GraphQL | Không, nếu use case vẫn có cùng đầu vào/đầu ra nghiệp vụ. |
| Bổ sung quy tắc giảm theo ngày sinh | Domain policy, có thể cả input hoặc port nếu cần thêm dữ liệu | Có thể: đây là yêu cầu nghiệp vụ mới, thay đổi hợp đồng là hợp lý. |
| Đổi định dạng cột SQL của hạng khách | SQL adapter, mapping và kiểm thử tích hợp | Không, nếu ý nghĩa `CustomerTier` không đổi. |

Low coupling không có nghĩa “một thay đổi không bao giờ vượt ranh giới”. Khi yêu cầu mới thật sự thay đổi năng lực use case hoặc dữ liệu domain cần, ta **nên cập nhật hợp đồng** một cách có chủ đích. Mục tiêu là ngăn thay đổi kỹ thuật thuần túy lan vào quy tắc nghiệp vụ và ngăn thay đổi nghiệp vụ buộc sửa những phần không liên quan.

## 7. Cách tìm ranh giới khi thiết kế hoặc tái cấu trúc

### Bước 1. Liệt kê hành vi và bất biến, không bắt đầu từ tên thư mục

Viết thành phát biểu nghiệp vụ: “Giỏ hàng không có số lượng âm”, “Khách GOLD được giảm theo chính sách hiện hành”, “Người dùng có thể lấy báo giá”. Xác định dữ liệu nào cần đúng ở mọi thời điểm và mã nào có trách nhiệm bảo vệ điều đó.

### Bước 2. Nhóm các phần thay đổi vì cùng lý do

Xem lịch sử thay đổi và trao đổi với người sở hữu nghiệp vụ: điều gì thường thay đổi cùng nhau, ai quyết định thay đổi, điều gì có chu kỳ phát hành riêng? Đặt quy tắc giá cùng module nghiệp vụ giá; không đặt nó trong module HTTP chỉ vì HTTP là nơi đầu tiên nhận request.

### Bước 3. Vẽ các cạnh phụ thuộc thực tế

Đánh dấu cả `import`, kiểu dữ liệu truyền qua biên, bảng dùng chung, event contract và giả định về thứ tự thực thi. Nếu thấy một cạnh `domain → ORM` hoặc `use case → web framework`, tìm cách đưa chi tiết đó ra ngoài qua adapter và port thích hợp.

### Bước 4. Định nghĩa hợp đồng theo nhu cầu của bên trong

Use case cần “đọc hạng khách”, không cần “truy cập bảng customers”. Đặt interface ở tầng sở hữu nhu cầu và thiết kế input/output bằng kiểu nghiệp vụ. Chỉ đưa qua boundary dữ liệu cần thiết; tránh truyền nguyên `Request`, `Prisma.User` hoặc một `Context` khổng lồ.

### Bước 5. Đặt cấu hình ở composition root và khóa hướng phụ thuộc

Lắp adapter cụ thể ở vòng ngoài. Trong CI có thể dùng quy tắc import hoặc công cụ phân tích dependency graph để cấm các cạnh như `domain → infrastructure`, `application → presentation` và chu trình giữa các module. Chỉ tổ chức thư mục theo vòng tròn mà không kiểm soát import thì chưa đủ.

### Bước 6. Kiểm tra bằng thay đổi giả định và test

Tự hỏi: “Nếu mai chuyển cơ sở dữ liệu thì sửa bao nhiêu nơi?”, “Nếu đổi công thức giảm giá có cần chạy HTTP không?”, “Nếu thêm kênh giao tiếp mới có phải copy chính sách không?”. Thử viết test domain/use case bằng fake port. Nếu không làm được mà phải dựng cả hệ thống, ranh giới hiện tại có thể đang quá phụ thuộc vào bên ngoài.

## 8. Các phản ví dụ và đánh đổi cần nhận diện

### 8.1. Đặt mọi thứ cùng loại kỹ thuật vào một module

Một package `services` chứa tính giá, gửi thông báo, xuất báo cáo thường chỉ cohesive về tên gọi. Nếu các chức năng có chủ sở hữu và lý do thay đổi khác nhau, nên cân nhắc ranh giới theo **năng lực nghiệp vụ** (pricing, notification, reporting) kết hợp với các vòng Clean Architecture bên trong mỗi năng lực.

### 8.2. Tách quá nhỏ khiến giao tiếp trở nên “chatty”

Nếu mọi phép tính giá nhỏ đều phải gọi một service từ xa, độ trễ, retry, lỗi mạng và nhất quán dữ liệu sẽ trở thành coupling vận hành. Ranh giới module trong code có thể đủ; không có yêu cầu phải biến mỗi module cohesive thành một microservice.

### 8.3. Interface xuất hiện ở nơi sai

Nếu application import interface do `infrastructure/sql` định nghĩa, thay SQL có thể buộc application đổi import. Port dành cho nhu cầu của use case nên do tầng trong sở hữu; adapter ở vòng ngoài thực hiện hợp đồng đó.

### 8.4. “Không import nhau” nhưng dùng chung database

Hai module cùng cập nhật `orders.status` không qua một chủ sở hữu rõ ràng có coupling dữ liệu cao, kể cả khi mã độc lập. Thay schema hoặc quy tắc chuyển trạng thái có thể buộc phát hành đồng thời. Cần xác định module nào sở hữu dữ liệu/bất biến, giao tiếp qua API, event hoặc cơ chế phối hợp phù hợp. Event cũng là hợp đồng cần quản lý phiên bản và tính nhất quán.

### 8.5. Lạm dụng abstraction

Interface không tự tạo loose coupling. Một interface có 30 phương thức phản ánh chi tiết SQL vẫn kéo policy vào tư duy SQL; một `IUtilsService` không có ngữ nghĩa không giúp tách trách nhiệm. Abstraction hữu ích khi nó phản ánh **nhu cầu ổn định** của phía trong và cho phép phía ngoài thay đổi một cách độc lập.

### 8.6. Không xem xét transaction và consistency

Phân tách use case, repository và event publisher là bước thiết kế mã, nhưng không làm một giao dịch phân tán trở nên atomic. Khi ranh giới vượt tiến trình hoặc database, cần thiết kế rõ transaction, idempotency, retry, outbox hoặc cơ chế bù trừ tùy yêu cầu. Tránh chia ranh giới triển khai chỉ dựa vào sơ đồ lớp.

## 9. Đo lường và kiểm tra chất lượng ranh giới

Không có một chỉ số đơn lẻ chứng minh được cohesion cao hoặc coupling thấp. Có thể kết hợp:

| Tín hiệu | Cách dùng đúng | Hạn chế |
| --- | --- | --- |
| **Các file thường thay đổi cùng nhau (co-change)** | Quan sát lịch sử commit/PR để tìm trách nhiệm cùng thay đổi hoặc ranh giới gây lan truyền | Có thể bị nhiễu bởi refactor lớn, định dạng code và thói quen commit. |
| **Import graph và chu trình phụ thuộc** | Kiểm tra Dependency Rule, phát hiện domain import adapter hoặc phụ thuộc vòng | Không phát hiện hết coupling qua database, runtime hay event contract. |
| **LCOM (Lack of Cohesion of Methods)** | Gợi ý những lớp có nhiều phương thức ít dùng chung trạng thái | Phụ thuộc biến thể công thức và mô hình OO; không phản ánh đầy đủ cohesion nghiệp vụ. |
| **Ca và Ce của một package** | `Ca` là số module/package bên ngoài phụ thuộc vào nó; `Ce` là số phụ thuộc đi ra. Giúp xem xét độ ổn định phụ thuộc | Con số không nói một phụ thuộc có đúng hướng nghiệp vụ hay không. |
| **Khả năng kiểm thử độc lập** | Test entity/use case không cần dựng UI, SQL server hay framework | Không thay cho integration test và kiểm thử vận hành thực tế. |

Một chỉ số tham khảo là **instability**:

\[
I = \frac{C_e}{C_a + C_e}
\]

với `C_a + C_e > 0`. Giá trị gần 0 cho biết package có nhiều phụ thuộc đi vào so với đi ra; gần 1 cho biết có nhiều phụ thuộc đi ra so với đi vào. Đây chỉ là chỉ số của đồ thị package. **Không nên cố tối thiểu hóa `I` cho mọi module**: adapter ở vòng ngoài có thể cần phụ thuộc nhiều thứ, còn chính sách bên trong thường nên ít phụ thuộc ra ngoài. Nếu `C_a + C_e = 0`, công thức không xác định.

Một review ranh giới thực tế nên ưu tiên các câu hỏi: module có một trách nhiệm dễ diễn đạt không; ai sở hữu bất biến; thay đổi kỹ thuật có lan vào policy không; use case có thể test độc lập không; hợp đồng có mang khái niệm nghiệp vụ và đủ nhỏ không; các phụ thuộc vòng và dữ liệu dùng chung có được kiểm soát không?

## 10. Bài tập áp dụng

Xét một hệ thống đăng ký khóa học có lớp `EnrollmentService` thực hiện sáu việc:

1. Kiểm tra học viên đã hoàn thành khóa tiên quyết.
2. Gọi ORM đọc kết quả học tập.
3. Tính quyền học theo chính sách gói đăng ký.
4. Ghi bản ghi enrollment.
5. Tạo nội dung email và gửi qua SMTP.
6. Trả HTTP status cùng JSON response.

**Yêu cầu:** Đề xuất các ranh giới module cho nghiệp vụ ghi danh theo Clean Architecture. Chỉ ra ít nhất hai điểm cohesion thấp, ba coupling cần xử lý; xác định port do application sở hữu; mô tả hướng phụ thuộc mã nguồn và một test chạy không cần SQL/SMTP.

**Một hướng giải tham khảo:**

- Domain giữ `EnrollmentEligibilityPolicy` cho quy tắc khóa tiên quyết và quyền ghi danh; nếu bất biến nằm trên một entity enrollment, entity đó bảo vệ các chuyển trạng thái hợp lệ.
- Application định nghĩa `EnrollStudent` để phối hợp đọc tiến độ, kiểm tra điều kiện và lưu kết quả; các port có thể là `LearningProgressReader`, `EnrollmentRepository` và `EnrollmentNotificationPort`. Chỉ giữ port nào use case thật sự cần.
- Adapter truy xuất ORM hiện thực reader/repository; SMTP adapter hiện thực port gửi thông báo; HTTP adapter chuyển request thành input và đổi kết quả/lỗi thành response.
- Composition root lắp các adapter; application import domain, adapter import các port application, domain không import ORM/SMTP/HTTP.
- Test `EnrollStudent` với fake reader/repository kiểm tra học viên thiếu tiên quyết bị từ chối và không được lưu ghi danh. Test adapter SQL và SMTP riêng.

Một điểm cần quyết định thêm là gửi email sau khi ghi danh có phải thành công ngay trong giao dịch hay có thể bất đồng bộ. Nếu yêu cầu độ tin cậy cao, thiết kế outbox/event và cơ chế xử lý lại phù hợp hơn việc giả định ghi SQL và gửi SMTP là một giao dịch atomic.

## 11. Ghi nhớ khi đánh giá thiết kế

- **Cohesion cao:** module sở hữu những quy tắc và hành vi cùng mục đích, có lý do thay đổi rõ.
- **Coupling được kiểm soát:** phụ thuộc cần thiết đi qua hợp đồng nhỏ, có ngữ nghĩa; chi tiết thay đổi nhanh nằm ở biên.
- **Dependency Rule:** mã nguồn của policy không phụ thuộc vào UI, database hoặc framework; adapter hướng về port do tầng trong sở hữu.
- **Ranh giới được kiểm chứng bằng thay đổi:** đổi database, đổi kênh nhập liệu, đổi chính sách nghiệp vụ nên tác động tới những phần phù hợp với lý do thay đổi ấy.
- **Không tối ưu cực đoan:** nhiều abstraction, nhiều package hay nhiều service hơn không mặc nhiên tạo kiến trúc tốt hơn; điều quan trọng là quyền sở hữu bất biến, hướng phụ thuộc và chi phí phối hợp thay đổi.

Khi quyết định một trách nhiệm thuộc module nào, hãy hỏi: **“Ai sở hữu quy tắc này, nó thay đổi vì lý do gì, và module nào sẽ phải biết chi tiết của module nào?”** Trả lời nhất quán ba câu hỏi đó sẽ dẫn đến ranh giới bền vững hơn trong Clean Architecture.
