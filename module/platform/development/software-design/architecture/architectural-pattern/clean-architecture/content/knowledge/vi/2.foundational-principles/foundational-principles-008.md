# Tránh trừu tượng hóa suy đoán và chỉ tạo ranh giới có giá trị thực tế

## 1. Bài toán: kiến trúc tốt có nhất thiết phải nhiều tầng và interface?

Một nhóm đang xây tính năng báo giá giao hàng. Ở phiên bản đầu, quy tắc đã được xác nhận rất đơn giản: đơn hàng từ **500.000 VND** được miễn phí giao hàng; các đơn còn lại chịu phí **30.000 VND**. Chưa có hãng vận chuyển ngoài, chưa có bảng phí theo khu vực, cũng chưa có kế hoạch triển khai độc lập dịch vụ giao hàng.

Nhóm có thể lựa chọn một trong hai hướng:

- **Thiết kế vừa đủ:** một chính sách nghiệp vụ thuần túy, một use case gọi chính sách đó và một HTTP adapter nhận/trả dữ liệu.
- **Thiết kế theo tình huống giả định:** tạo `IShippingPolicy`, `AbstractShippingPolicy`, `ShippingPolicyFactory`, `ShippingPolicyRegistry`, `ShippingStrategyResolver` và nhiều lớp chuyển tiếp để phòng khi sau này có hàng chục nhà vận chuyển.

Hướng thứ hai có vẻ linh hoạt, nhưng đưa thêm tên gọi, trạng thái cấu hình, nhánh xử lý và hợp đồng mà **chưa có nhu cầu thật sự sử dụng**. Người bảo trì phải đi qua nhiều tệp để hiểu một công thức đơn giản. Khi yêu cầu thực tế xuất hiện, bộ abstraction dự đoán từ trước có thể lại không khớp với nhu cầu mới.

Trong Clean Architecture, mục tiêu không phải tối đa số interface, package hoặc vòng tròn trên sơ đồ. Mục tiêu là **giữ chính sách nghiệp vụ độc lập với UI, cơ sở dữ liệu và framework theo Dependency Rule**, đồng thời đặt ranh giới ở nơi chúng giúp giảm chi phí thay đổi, cải thiện tính kiểm thử hoặc bảo vệ các quy tắc quan trọng.

> **Nguyên tắc trọng tâm:** Chỉ trừu tượng hóa những biến thể, phụ thuộc và ranh giới đã có bằng chứng về giá trị. Thiết kế đơn giản không có nghĩa cho phép domain phụ thuộc trực tiếp vào ORM, HTTP hoặc SDK bên ngoài.

## 2. Phân biệt trừu tượng hóa với ranh giới kiến trúc

Hai khái niệm liên quan nhưng không đồng nhất:

**Abstraction (trừu tượng hóa)** là cách biểu diễn một năng lực hoặc khái niệm thông qua hợp đồng, kiểu dữ liệu hay mô hình, che đi một số chi tiết. Ví dụ, một interface `ShippingRateProvider` có thể mô tả năng lực lấy giá cước mà không nhắc tới SDK của nhà vận chuyển.

**Boundary (ranh giới)** là nơi xác định quyền sở hữu trách nhiệm, dữ liệu và hướng phụ thuộc. Một boundary có thể là ranh giới giữa domain và application, giữa use case và database adapter, giữa hai module nghiệp vụ hoặc giữa hai tiến trình. Nó không nhất thiết phải có interface hoặc chạy trên hai máy khác nhau.

Khi chỉ có một công thức thuần túy, hàm `calculateShippingFee` có thể là đủ. Khi use case thực sự cần truy cập hãng vận chuyển ngoài, port `ShippingRateProvider` trở nên có ích: nó giữ chi tiết SDK/network ra khỏi application và cho phép thay adapter bằng fake trong kiểm thử.

### 2.1. YAGNI và Dependency Rule bổ sung cho nhau

**YAGNI — You Aren't Gonna Need It** khuyên tránh hiện thực năng lực, điểm mở rộng và abstraction chỉ phục vụ tình huống tương lai chưa được xác nhận. Nó không khuyên trộn mọi thứ vào một lớp.

**Dependency Rule** của Clean Architecture yêu cầu phụ thuộc ở mức mã nguồn hướng vào trong, về phía chính sách có tính ổn định cao hơn. Vì vậy:

- Domain không import HTTP framework, ORM, SDK thanh toán hoặc thư viện gửi email.
- Application điều phối use case và chỉ biết các hợp đồng cần thiết để đáp ứng nhu cầu hiện tại.
- Adapter chuyển đổi dữ liệu/giao thức ở rìa hệ thống; composition root lắp ráp implementation.
- Chỉ tạo port khi có **phụ thuộc qua boundary cần được đảo chiều hoặc cô lập**, không phải cứ một lớp là một interface.

Nếu ứng dụng đang lưu đơn hàng vào SQL, việc định nghĩa một outbound port do use case sở hữu có thể đáng làm **ngay cả khi chỉ có một database implementation**: đây là phụ thuộc ngoại vi có thật, cần ngăn chi tiết SQL lan vào chính sách. Trái lại, tạo sáu interface cho sáu hàm thuần túy có một hiện thực cố định thường không mang lại cùng giá trị.

### 2.2. “Có thể thay thế” không đồng nghĩa “nên tạo tầng thay thế”

Mọi mã nguồn đều *có thể* phải thay trong tương lai. Lập luận “biết đâu sau này cần” không đủ làm bằng chứng. Hãy hỏi:

1. Hiện tại **phần nào thay đổi độc lập**, ai quyết định thay đổi và tần suất ra sao?
2. Phần nào thuộc **chính sách nghiệp vụ**, phần nào là công nghệ hoặc giao thức bên ngoài?
3. Một boundary mới có làm **test, thay implementation, sửa quy tắc hoặc quản lý lỗi** đơn giản hơn đáng kể không?
4. Chi phí phải trả ngay bây giờ là gì: số hợp đồng, chuyển đổi dữ liệu, cấu hình, lỗi, độ trễ và công sức bảo trì?

Trả lời “chưa có bằng chứng” cho câu 1–3 thường là lý do giữ giải pháp gọn hơn, nhưng vẫn phải tuân thủ các quy tắc phụ thuộc đã có.

## 3. Dấu hiệu đang trừu tượng hóa theo suy đoán

| Dấu hiệu | Ví dụ | Vì sao cần xem lại? |
| --- | --- | --- |
| Interface chỉ có một implementation và không che phụ thuộc ngoại vi | `ICalculateTax` chỉ chuyển tiếp tới `CalculateTax` thuần túy | Có thể thêm đường đi mà không tách lý do thay đổi nào. |
| Factory hoặc registry cho biến thể chưa tồn tại | `ShippingStrategyFactory` chỉ có `FlatShippingStrategy` | Đưa cơ chế chọn chiến lược vào hệ thống trước khi cần lựa chọn. |
| Generic hóa quá sớm | `IRepository<T, TKey, TFilter, TOptions>` cho một câu truy vấn đơn giản | Hợp đồng rộng, lộ chi tiết truy vấn và buộc use case biết CRUD không cần thiết. |
| Tạo nhiều lớp chuyển tiếp không có quy tắc riêng | `Controller → Facade → Manager → Handler → Service → Calculator` | Khó truy vết hành vi; mỗi tầng chỉ gọi tiếp tầng sau. |
| Dựng hạ tầng vì giả định quy mô tương lai | Tách một phép tính tiền đơn giản thành microservice riêng | Tạo thêm giao tiếp mạng, quan sát vận hành, retry và độ trễ. |
| Đưa cờ lựa chọn công nghệ vào code lõi | `calculateFee(useCarrierA, useCarrierB, enableFuturePricing)` | Chính sách phải biết cơ chế triển khai và các biến thể chưa chắc cần. |
| Thiết kế API cho người dùng tưởng tượng | Port có 20 phương thức vì “mai sẽ có báo cáo, batch, event…” | Khó ổn định hợp đồng; thay đổi một nhu cầu có thể ảnh hưởng nhiều bên không liên quan. |

**Lưu ý:** “Một interface có một implementation” **không tự động là thiết kế sai**. Interface duy nhất ngăn application import database/SDK bên ngoài là abstraction có chức năng rõ. Điều cần đánh giá là **phụ thuộc được loại bỏ và thay đổi được cô lập**, chứ không phải số implementation ở thời điểm hiện tại.

## 4. Ví dụ phát triển theo nhu cầu thực: tính phí giao hàng

Ta sẽ giữ nguyên mục tiêu nghiệp vụ ban đầu rồi bổ sung một yêu cầu thực tế. Ví dụ viết bằng TypeScript, dùng VND dưới dạng số nguyên. Mọi đoạn mã chỉ mô tả những phần cần thiết để tập trung vào thiết kế; một hệ thống vận hành còn phải có xác thực HTTP, xử lý lỗi chuẩn, quan sát vận hành và kiểm thử tích hợp.

### 4.1. Phiên bản 1: chỉ có quy tắc phí cố định

Yêu cầu được xác nhận:

- Giỏ hàng có ít nhất một dòng; đơn giá không âm, số lượng là số nguyên dương.
- Thành tiền từ 500.000 VND trở lên được miễn phí vận chuyển.
- Dưới ngưỡng đó, phí vận chuyển là 30.000 VND.
- Chưa cần gọi database hoặc nhà vận chuyển để tính báo giá.

Ta đặt **bất biến và quy tắc** trong domain:

```ts
// domain/shipping.ts
export type CartItem = Readonly<{
  unitPriceVnd: number;
  quantity: number;
}>;

export function subtotalVnd(items: readonly CartItem[]): number {
  if (
    items.length === 0 ||
    items.some(
      ({ unitPriceVnd, quantity }) =>
        !Number.isSafeInteger(unitPriceVnd) ||
        unitPriceVnd < 0 ||
        !Number.isSafeInteger(quantity) ||
        quantity <= 0
    )
  ) {
    throw new Error("Invalid cart items");
  }

  const total = items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity,
    0
  );
  if (!Number.isSafeInteger(total)) {
    throw new Error("Amount is out of range");
  }
  return total;
}

export function shippingFeeVnd(subtotal: number): number {
  return subtotal >= 500_000 ? 0 : 30_000;
}
```

Application chỉ định nghĩa một use case có ý nghĩa rõ ràng:

```ts
// application/quote-shipping.ts
import {
  subtotalVnd,
  shippingFeeVnd,
  type CartItem
} from "../domain/shipping";

export type ShippingQuote = Readonly<{
  subtotalVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

export function quoteShipping(items: readonly CartItem[]): ShippingQuote {
  const subtotal = subtotalVnd(items);
  const fee = shippingFeeVnd(subtotal);
  const total = subtotal + fee;
  if (!Number.isSafeInteger(total)) {
    throw new Error("Amount is out of range");
  }
  return {
    subtotalVnd: subtotal,
    shippingFeeVnd: fee,
    totalVnd: total
  };
}
```

Với một giỏ có hai sản phẩm, mỗi sản phẩm 100.000 VND, kết quả là tiền hàng 200.000 VND, phí 30.000 VND và tổng 230.000 VND. Với giỏ 500.000 VND, phí bằng 0.

Ở giai đoạn này, không cần tạo `IShippingPolicy`, factory hay dependency injection container. Một inbound HTTP adapter có thể xác thực JSON, ánh xạ thành `CartItem[]` rồi gọi `quoteShipping`. Nó phụ thuộc vào application; application phụ thuộc vào domain; domain không biết framework:

```mermaid
flowchart LR
    HTTP["HTTP adapter"] --> APP["quoteShipping<br/>(use case)"]
    APP --> DOMAIN["shippingFeeVnd<br/>subtotalVnd (domain)"]
```

**Ranh giới có giá trị** đã tồn tại: giao thức HTTP được giữ ngoài mã tính tiền; quy tắc kiểm thử được mà không khởi chạy server. Nhưng không có phụ thuộc ngoại vi nào cần port ở đây.

### 4.2. Tình huống mới thực sự xuất hiện

Sau một thời gian, đội sản phẩm xác nhận yêu cầu mới: với giỏ chưa đạt ngưỡng miễn phí, phí giao hàng thay đổi theo **mã bưu chính** và cần lấy từ hệ thống báo giá của một hãng vận chuyển. Chính sách miễn phí từ 500.000 VND vẫn giữ nguyên.

Lúc này xuất hiện một phụ thuộc mới có thật: **gọi một hệ thống bên ngoài**. Nếu nhúng trực tiếp SDK hãng vận chuyển vào use case hoặc domain, việc đổi API, lỗi mạng và dữ liệu trả về sẽ lan vào chính sách. Đây là thời điểm hợp lý để thêm outbound port.

Đầu tiên, tách rõ chính sách ngưỡng miễn phí trong domain; hàm tính phí cố định cũ không còn phù hợp:

```ts
// domain/shipping.ts (phần thay đổi của phiên bản 2)
export function isFreeShipping(subtotalVnd: number): boolean {
  return subtotalVnd >= 500_000;
}
```

Hàm `subtotalVnd` và kiểu `CartItem` vẫn giữ như phiên bản 1. Application định nghĩa **năng lực mà use case cần**, không định nghĩa theo tên SDK:

```ts
// application/quote-shipping.ts (phiên bản 2)
import {
  subtotalVnd,
  isFreeShipping,
  type CartItem
} from "../domain/shipping";

export interface ShippingRateProvider {
  getBaseFeeVnd(postalCode: string): Promise<number>;
}

export type QuoteShippingInput = Readonly<{
  postalCode: string;
  items: readonly CartItem[];
}>;

export type ShippingQuote = Readonly<{
  subtotalVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

export class QuoteShipping {
  constructor(private readonly rates: ShippingRateProvider) {}

  async execute(input: QuoteShippingInput): Promise<ShippingQuote> {
    const subtotal = subtotalVnd(input.items);

    // Đủ ngưỡng: chính sách nghiệp vụ quyết định, không gọi mạng.
    const fee = isFreeShipping(subtotal)
      ? 0
      : await this.rates.getBaseFeeVnd(input.postalCode);

    const total = subtotal + fee;
    if (
      !Number.isSafeInteger(fee) ||
      fee < 0 ||
      !Number.isSafeInteger(total)
    ) {
      throw new Error("Invalid shipping amount");
    }

    return {
      subtotalVnd: subtotal,
      shippingFeeVnd: fee,
      totalVnd: total
    };
  }
}
```

Port chỉ có **một phương thức**, vì use case thực sự chỉ cần phí cơ bản theo mã bưu chính. Nó không lộ `HttpResponse`, token, URL, retry policy hay tên hãng vận chuyển.

Adapter hiện thực port và chuyển dữ liệu bên ngoài sang đơn vị/ngữ nghĩa mà application chấp nhận:

```ts
// infrastructure/carrier-rate-adapter.ts
import {
  type ShippingRateProvider
} from "../application/quote-shipping";

type CarrierClient = {
  fetchRate(postalCode: string): Promise<{
    amount: number;
    currency: string;
  }>;
};

export class CarrierRateAdapter implements ShippingRateProvider {
  constructor(private readonly client: CarrierClient) {}

  async getBaseFeeVnd(postalCode: string): Promise<number> {
    const result = await this.client.fetchRate(postalCode);
    if (
      result.currency !== "VND" ||
      !Number.isSafeInteger(result.amount) ||
      result.amount < 0
    ) {
      throw new Error("Unsupported carrier quote");
    }
    return result.amount;
  }
}
```

`CarrierClient` là giao diện tối thiểu minh họa lời gọi đến SDK/API. Việc hiện thực timeout, xác thực, retry có giới hạn và ánh xạ lỗi thuộc adapter hoặc hạ tầng liên quan; chính sách miễn phí không cần biết các chi tiết đó. Inbound adapter chịu trách nhiệm xác thực đầu vào như định dạng mã bưu chính trước khi gọi use case.

Composition root là nơi kết nối đối tượng thực tế:

```ts
// bootstrap/main.ts (đoạn lắp ghép minh họa)
const provider = new CarrierRateAdapter(carrierClient);
const quoteShipping = new QuoteShipping(provider);
const controller = new ShippingHttpController(quoteShipping);
```

Ở đây `carrierClient` và `ShippingHttpController` được cấu hình/định nghĩa tại biên hệ thống; đoạn mã không nhằm thay thế phần khởi tạo ứng dụng cụ thể.

Sơ đồ sau thể hiện **hướng phụ thuộc mã nguồn**, không phải thứ tự lời gọi lúc chạy:

```mermaid
flowchart LR
    HTTP["HTTP adapter"] --> APP["Application<br/>QuoteShipping + ShippingRateProvider"]
    CARRIER["CarrierRateAdapter"] --> APP
    APP --> DOMAIN["Domain<br/>subtotalVnd + isFreeShipping"]
    ROOT["Composition root"] --> HTTP
    ROOT --> APP
    ROOT --> CARRIER
```

Khi chạy, use case gọi instance `CarrierRateAdapter` qua `ShippingRateProvider`. Ở mức mã nguồn, adapter import port của application; application không import adapter. Việc **đảo chiều phụ thuộc** này có giá trị ngay cả khi chỉ dùng một nhà vận chuyển, vì nó giải quyết một phụ thuộc bên ngoài đang tồn tại.

### 4.3. Kiểm thử minh chứng cho giá trị của port

Use case có thể kiểm thử hai nhánh chính chỉ với fake port, không cần server hoặc kết nối hãng vận chuyển:

```ts
// test/quote-shipping.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  QuoteShipping,
  type ShippingRateProvider
} from "../application/quote-shipping";

test("đủ ngưỡng được miễn phí, không gọi hãng vận chuyển", async () => {
  let calls = 0;
  const rates: ShippingRateProvider = {
    getBaseFeeVnd: async () => {
      calls++;
      return 42_000;
    }
  };
  const useCase = new QuoteShipping(rates);
  const quote = await useCase.execute({
    postalCode: "700000",
    items: [{ unitPriceVnd: 250_000, quantity: 2 }]
  });

  assert.deepEqual(quote, {
    subtotalVnd: 500_000,
    shippingFeeVnd: 0,
    totalVnd: 500_000
  });
  assert.equal(calls, 0);
});

test("dưới ngưỡng dùng giá cước từ port", async () => {
  const rates: ShippingRateProvider = {
    getBaseFeeVnd: async (postalCode) => {
      assert.equal(postalCode, "700000");
      return 42_000;
    }
  };
  const quote = await new QuoteShipping(rates).execute({
    postalCode: "700000",
    items: [{ unitPriceVnd: 100_000, quantity: 2 }]
  });

  assert.deepEqual(quote, {
    subtotalVnd: 200_000,
    shippingFeeVnd: 42_000,
    totalVnd: 242_000
  });
});
```

Hai test này bảo vệ **quy tắc nghiệp vụ và giao diện port**. Cần có kiểm thử adapter riêng cho mapping tiền tệ, mã bưu chính, lỗi mạng và dữ liệu trả về không hợp lệ; đó là vấn đề của boundary hạ tầng. Không nên dùng fake port để tuyên bố việc tích hợp API ngoài đã được kiểm chứng.

### 4.4. Bài học từ quá trình phát triển

Phiên bản 1 đã có ranh giới giữa application và domain vì chúng đại diện cho hai trách nhiệm khác nhau, nhưng **chưa cần port ngoại vi**. Phiên bản 2 có yêu cầu giao tiếp ngoài đã được xác nhận, nên **thêm đúng một port đủ dùng**.

Đây không phải thất bại vì phải chỉnh code từ phiên bản 1 sang phiên bản 2. Thay đổi mã để đáp ứng yêu cầu mới là điều bình thường. Thiết kế tốt giúp thay đổi đó tập trung tại domain policy, use case, adapter và composition root với hướng phụ thuộc rõ ràng, thay vì bắt mọi người hiểu trước toàn bộ biến thể tương lai.

## 5. Khi nào một ranh giới đáng được tạo ngay từ đầu?

Không nên áp dụng YAGNI một cách máy móc theo công thức “phải có hai implementation rồi mới được tạo interface”. Một số boundary có giá trị ở lần hiện thực đầu tiên.

| Tình huống hiện tại | Quyết định phù hợp | Giá trị cụ thể |
| --- | --- | --- |
| Quy tắc tính điểm thuần túy, một công thức rõ ràng | Hàm hoặc entity/domain service trực tiếp; chưa cần strategy/factory | Dễ đọc, dễ test, ít khái niệm thừa. |
| Use case thực sự cần lưu dữ liệu vào SQL | Port lưu trữ nhỏ do application sở hữu và SQL adapter ở ngoài | Domain/use case không biết ORM/schema, test với fake. |
| Use case cần gọi cổng thanh toán bên thứ ba | Port theo hành vi thanh toán thực tế | Giữ SDK, credential, HTTP error và mapping ở adapter. |
| REST là giao diện duy nhất hiện tại | Inbound HTTP adapter mỏng, gọi use case | Chính sách độc lập framework; chưa cần registry đa giao thức. |
| Hai module có chu kỳ thay đổi và chủ sở hữu khác nhau, hợp đồng thực sự được dùng chung | Hợp đồng module rõ, quản lý phụ thuộc và phiên bản nếu cần | Hạn chế ảnh hưởng qua lại và giảm phối hợp ngoài ý muốn. |
| Mới *dự đoán* có 5 thuật toán thuế trong tương lai | Chỉ hiện thực chính sách thuế đang có; giữ test đơn giản | Không cố định sớm hình dạng các biến thể chưa biết. |
| Mới *dự đoán* tải lớn nên tách microservice | Giữ module logic có boundary; đo tải và yêu cầu vận hành trước khi tách triển khai | Tránh coupling mạng, dữ liệu phân tán và chi phí vận hành sớm. |

Ngoài dependency, **bất biến và an toàn dữ liệu** cũng là lý do thiết lập ranh giới sớm. Ví dụ, một entity bảo vệ trạng thái đơn hàng hợp lệ có thể cần thiết từ ngày đầu để mọi đầu vào đều không bỏ qua quy tắc; đó không phải abstraction suy đoán. Ngược lại, có nhiều package hoặc có một interface cho mọi entity thường không tăng khả năng bảo vệ bất biến.

## 6. Cách đánh giá giá trị thực tế của boundary

Trước khi tạo một abstraction mới, đi qua một tập câu hỏi cụ thể:

### 6.1. Có hai lý do thay đổi thật sự khác nhau không?

Nếu một file chứa cả quy tắc giá và ánh xạ HTTP, nhu cầu đổi chính sách và đổi giao thức có hai chủ sở hữu khác nhau. Tách policy và HTTP adapter thường có giá trị, dù chưa có giao diện thứ hai.

Nếu hai hàm chỉ là hai bước của cùng một bất biến, tách qua network hoặc hàng loạt interface có thể tăng chi phí hơn là giảm.

### 6.2. Phụ thuộc nào đang được loại khỏi tầng bên trong?

Một outbound port có giá trị khi loại bỏ đường phụ thuộc `application → vendor SDK` hoặc `domain → ORM`. Nếu interface chỉ bao quanh một hàm thuần túy và tất cả các bên vẫn thay đổi cùng nhau, lợi ích thường yếu.

### 6.3. Hợp đồng có nói ngôn ngữ nghiệp vụ không?

So sánh:

```ts
// Hợp đồng dính vào công nghệ lưu trữ:
interface GenericDbGateway {
  query(table: string, filter: unknown): Promise<unknown[]>;
}

// Hợp đồng diễn đạt nhu cầu use case:
interface EnrollmentEligibilityReader {
  hasCompletedPrerequisite(studentId: string, courseId: string): Promise<boolean>;
}
```

Hợp đồng thứ hai chỉ yêu cầu **năng lực nghiệp vụ cần thiết**. Nó tránh buộc use case biết bảng, bộ lọc, kết quả trả về của công cụ dữ liệu. Tuy nhiên, tên gọi nghiệp vụ chỉ có ý nghĩa khi nó phản ánh đúng yêu cầu hiện tại; không nên tạo một “port” cho mọi thao tác nhỏ không hề qua boundary.

### 6.4. Boundary có thực sự giúp thử nghiệm thay đổi hoặc kiểm thử không?

Thử tình huống cụ thể: đổi SQL sang API; thêm UI command-line; đổi công thức ưu đãi; giả lập nhà vận chuyển lỗi. Quan sát module nào cần sửa và bài test nào cần dựng hạ tầng. Nếu abstraction mới không giảm phạm vi thay đổi, không tạo vị trí bảo vệ hợp đồng và không cải thiện tính kiểm thử, hãy xem lại giá trị của nó.

### 6.5. Chi phí bổ sung có tương xứng không?

Chi phí không chỉ là số dòng code. Nó bao gồm:

- Khái niệm mới mà mọi thành viên phải học.
- File và lớp chuyển tiếp, ánh xạ dữ liệu, cấu hình dependency injection.
- Hợp đồng công khai phải duy trì tương thích hoặc versioning.
- Rủi ro khi tách giao dịch, dữ liệu và quy trình qua mạng.
- Thời gian điều tra lỗi vì stack trace dài hoặc log bị phân tán.

Nếu boundary cho phép domain không phụ thuộc ORM thì chi phí này thường có lý do rõ. Nếu chỉ tạo `AbstractPricePolicyFactory` để bao quanh một hàm tính giá duy nhất, lợi ích có thể thấp hơn đáng kể.

## 7. Quy trình tạo abstraction đúng lúc

### Bước 1. Bắt đầu từ hành vi và quy tắc đã được xác nhận

Ghi rõ actor, đầu vào, đầu ra, bất biến và điều kiện lỗi hiện tại. Phân biệt **yêu cầu đã có** với “có thể sau này”. Viết test cho hành vi thật sự mong muốn, nhất là các trường hợp biên.

### Bước 2. Xác định điểm gặp yếu tố bên ngoài

Đánh dấu nơi dữ liệu đi vào/ra khỏi use case: HTTP, SQL, queue, filesystem, SDK, thời gian hệ thống hoặc hệ thống ngoài. Với từng phụ thuộc, hỏi liệu việc gọi trực tiếp có làm tầng policy biết chi tiết bên ngoài không. Nếu có, xác định port hoặc adapter cần thiết ngay.

### Bước 3. Giữ giải pháp đầu tiên ở hình thức đơn giản nhất có thể hiểu được

Ưu tiên hàm thuần túy, entity hoặc use case rõ tên, tham số tường minh. Không thêm strategy, factory, registry hoặc distributed boundary chỉ vì dự đoán sẽ có nhiều implementation.

### Bước 4. Khi xuất hiện thay đổi thật, kiểm tra điểm biến thiên

Ví dụ giá cước đổi từ mức cố định sang API ngoài. Câu hỏi cần trả lời không phải “làm sao biến mọi thứ thành plugin?”, mà là “phần nào ổn định, phần nào thực sự thay đổi, và ai sở hữu hợp đồng?”. Giữ ngưỡng miễn phí trong policy; chuyển việc đọc giá động sang outbound port.

### Bước 5. Refactor từng bước và chạy lại test

Một trình tự an toàn:

1. Ghi test bảo vệ hành vi hiện tại và quy tắc mới.
2. Tách phần chính sách nếu đang dính vào adapter; giữ input/output nghiệp vụ rõ ràng.
3. Định nghĩa port nhỏ ở phía cần dữ liệu/chức năng, thường là application.
4. Chuyển truy cập SDK/database sang adapter hiện thực port.
5. Nối adapter ở composition root, cập nhật integration test phù hợp.
6. Loại bỏ interface, factory, nhánh cũ không còn sử dụng và kiểm tra đồ thị phụ thuộc.

Refactor có thể phát sinh một thay đổi ở input/output của use case khi tính năng mới yêu cầu dữ liệu mới. Đây là thay đổi nghiệp vụ có chủ đích; không cần bảo vệ mọi chữ ký hàm mãi mãi.

### Bước 6. Dùng tín hiệu vận hành và lịch sử thay đổi

Quan sát số lần sửa đồng thời nhiều module, độ khó viết unit test, thời gian thay implementation, số lỗi tích hợp, chi phí release hoặc giao tiếp giữa nhóm. Các số liệu này giúp kiểm chứng một ranh giới có thực sự giảm ma sát hay chỉ dịch chuyển độ phức tạp sang nơi khác.

Không có một ngưỡng định lượng áp dụng cho mọi nhóm. Những tín hiệu cần được đối chiếu với mục tiêu thay đổi, chi phí vận hành và tính đúng đắn của hệ thống.

## 8. Các ngộ nhận thường gặp

### “Clean Architecture bắt buộc mỗi class có interface”

Không. Dependency Rule quy định **hướng phụ thuộc của mã nguồn**. Một hàm domain thuần túy có thể được application gọi trực tiếp; không cần đặt `I` trước tên lớp. Interface/port là một kỹ thuật hữu ích để đảo chiều các phụ thuộc ngoại vi, nhưng không phải nghi thức cần thực hiện cho mọi đối tượng.

### “Chỉ có một database nên use case cứ import ORM cho nhanh”

Điều này khiến logic application bị ràng buộc vào schema, ORM API và cách query. Database đã là một phụ thuộc bên ngoài có thật, không phải nhu cầu suy đoán. Một port vừa đủ và adapter tương ứng có thể giúp bảo vệ tầng trong, kể cả khi không bao giờ đổi database.

### “Chưa có hai implementation thì không được tạo port”

Số implementation không đo được giá trị kiến trúc. Port đọc cấu hình, đồng hồ hệ thống, thanh toán, repository hoặc cổng API bên ngoài có thể hữu ích với một implementation, nếu nó cho phép chính sách được kiểm thử và phát triển độc lập với công nghệ ngoại vi.

### “Tái cấu trúc sau này luôn đắt hơn nên phải thiết kế sẵn mọi biến thể”

Không thể biết trước mọi biến thể và kiểu thay đổi. Đôi khi trì hoãn một abstraction giúp học được giao diện đúng từ yêu cầu thật; đôi khi phụ thuộc khó đảo ngược hoặc rủi ro dữ liệu cao đòi hỏi ranh giới sớm. Hãy cân nhắc **chi phí thay đổi nếu trì hoãn** cùng **chi phí trừu tượng hóa ngay bây giờ**, thay vì tuyệt đối hóa một phía.

### “Tách microservice là tách module tốt hơn”

Ranh giới logic có thể tồn tại trong monolith. Tách deployment thêm hợp đồng mạng, timeout, retry, quan sát, khả năng xảy ra lỗi từng phần và nhất quán phân tán. Chỉ chọn nó khi yêu cầu triển khai, mở rộng, tổ chức hoặc vận hành tạo lợi ích thực. Trước đó, module nội bộ với API rõ thường đủ.

### “Có nhiều lớp chuyển tiếp chứng tỏ hệ thống dễ mở rộng”

Một lớp chuyển tiếp chỉ gọi lớp kế tiếp không làm biến thể mới dễ thêm nếu mọi tầng cùng phải sửa. Hãy tìm trách nhiệm thực tế của từng tầng: chuyển giao thức, điều phối use case, bảo vệ bất biến, ánh xạ dữ liệu hay quản lý kết nối. Nếu không có vai trò tách biệt, lớp đó có thể đang che giấu sự đơn giản.

### “YAGNI nghĩa là không bao giờ thiết kế trước”

Cần thiết kế sớm những ràng buộc đã biết: quyền sở hữu dữ liệu, tính đúng của transaction, bảo mật, ranh giới external I/O và dependency direction. YAGNI nhắm vào những mở rộng **chưa có bằng chứng**, không cho phép bỏ qua rủi ro hiện hữu.

## 9. Bài tập thực hành: chọn ranh giới cho tính năng cấp chứng chỉ

Một nền tảng học tập có yêu cầu hiện tại:

- Sau khi học viên hoàn thành đầy đủ bài học bắt buộc, hệ thống cấp chứng chỉ PDF.
- Chỉ có một mẫu chứng chỉ, không có yêu cầu dịch nhiều ngôn ngữ hoặc nhiều loại mẫu.
- Danh sách bài hoàn thành được lấy từ SQL.
- Chứng chỉ được tạo bởi một thư viện PDF và lưu vào object storage.
- Có dự đoán rằng sau này sẽ cần năm nhà cung cấp lưu trữ, ba hệ thống ký số và template engine tùy biến, nhưng chưa có yêu cầu được xác nhận.

**Câu hỏi:**

1. Đâu là chính sách nghiệp vụ cốt lõi cần giữ khỏi database và framework?
2. Những outbound port nào có giá trị ngay trong phiên bản đầu? Vì sao?
3. Có nên tạo `CertificateTemplateStrategyFactory` với năm implementation rỗng hay không?
4. Làm thế nào kiểm thử use case mà không cần SQL, thư viện PDF và object storage?
5. Nếu sau này có yêu cầu ký số thật, bạn sẽ bổ sung ranh giới ở vị trí nào?

**Gợi ý lời giải:**

- Domain sở hữu điều kiện đủ để cấp chứng chỉ (hoàn thành các học phần bắt buộc) và bất biến “không cấp chứng chỉ nếu không đủ điều kiện”. Use case `IssueCertificate` điều phối kiểm tra, tạo chứng chỉ và lưu kết quả.
- Vì đang có truy cập dữ liệu thật, application có thể cần các port cụ thể như `LearningCompletionReader` và `CertificateStore`. Có thể định nghĩa thêm một port `CertificateDocumentRenderer` nếu cần tách thư viện PDF hiện hữu khỏi use case và fake việc kết xuất tài liệu trong test. Hợp đồng nên dựa trên dữ liệu chứng chỉ, không expose ORM model hoặc type riêng của PDF SDK.
- Chưa có bằng chứng cho template engine đa biến thể hay nhiều nhà cung cấp, nên một renderer/adapter cụ thể cho mẫu hiện tại là đủ; không tạo factory/registry chỉ để đón trước giả định.
- Unit test dùng fake completion reader, renderer và store: kiểm tra học viên đủ điều kiện được cấp/lưu; không đủ điều kiện thì không gọi renderer hoặc store. Kiểm thử tích hợp riêng xác minh PDF thực tế, truy xuất SQL và quyền ghi object storage.
- Khi có yêu cầu ký số được xác nhận, xác định ai sở hữu quy trình ký, khi nào ký, dạng chữ ký, dữ liệu cần bảo vệ và xử lý lỗi. Sau đó bổ sung port ký số nếu use case thật sự cần năng lực ngoài; wiring ở composition root, giữ chi tiết nhà cung cấp ở adapter.

Một quyết định quan trọng cần làm rõ là **thời điểm coi chứng chỉ đã được cấp thành công** nếu PDF được tạo nhưng lưu trữ thất bại. Đây là yêu cầu nhất quán và xử lý lỗi có thật, nên phải thiết kế từ đầu; nó không thuộc loại mở rộng suy đoán.

## 10. Checklist trước khi tạo interface, layer hoặc service

Đối với mỗi abstraction mới, yêu cầu người đề xuất trả lời được:

- **Nhu cầu đã xác nhận:** Hành vi nào đang cần, ai sử dụng, và bằng chứng ở đâu?
- **Lý do thay đổi:** Hai trách nhiệm nào có thể thay đổi độc lập?
- **Hướng phụ thuộc:** Boundary mới loại bỏ phụ thuộc nào từ domain/use case ra công nghệ ngoài?
- **Chủ sở hữu hợp đồng:** Hợp đồng diễn đạt nhu cầu của bên trong hay phản ánh cấu trúc của implementation bên ngoài?
- **Kiểm thử:** Có thể chứng minh quy tắc nghiệp vụ độc lập qua test dễ đọc hơn không?
- **Chi phí:** Có thêm mapping, cấu hình, thời gian chạy, lỗi phân tán hoặc công sức vận hành không?
- **Khả năng trì hoãn:** Nếu chưa tạo bây giờ, điều gì thật sự tốn kém hoặc rủi ro khi bổ sung sau?
- **Lối thoát:** Nếu abstraction không còn giá trị, có thể gỡ mà không làm hỏng hợp đồng công khai và dữ liệu không?

Nếu thiếu một lý do cụ thể, ưu tiên mô hình và hàm nghiệp vụ rõ ràng, ranh giới phù hợp với Dependency Rule, cùng bộ test bảo vệ hành vi hiện tại. Khi yêu cầu mới xuất hiện, bổ sung abstraction có chủ đích, ở đúng phía sở hữu nhu cầu.

## 11. Kết luận

Thiết kế Clean Architecture hữu ích khi người phát triển **đặt đúng ranh giới**: entity giữ bất biến, use case điều phối chính sách, adapter chịu trách nhiệm với UI/database/framework, composition root lắp ghép các phụ thuộc. Những ranh giới này phục vụ việc thay đổi và kiểm thử, chứ không phục vụ số lượng lớp hoặc độ phức tạp của sơ đồ.

Tránh trừu tượng hóa suy đoán nghĩa là không xây cơ chế cho những biến thể chưa có bằng chứng, đồng thời vẫn bảo vệ những phụ thuộc ngoại vi và quy tắc nghiệp vụ đã tồn tại. Câu hỏi dẫn đường là: **“Boundary này đang giải quyết một chi phí thay đổi hoặc phụ thuộc thực tế nào, và liệu lợi ích đó có lớn hơn độ phức tạp nó thêm vào không?”**
