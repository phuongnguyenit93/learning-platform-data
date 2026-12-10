# Phân biệt output port gọi dịch vụ ngoài với output boundary dành cho presenter

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **output port gọi hệ thống bên ngoài** (outbound gateway port) và **output boundary dành cho presenter** theo trách nhiệm, dữ liệu truyền qua, thời điểm gọi và cách xử lý lỗi.
2. Vẽ đúng hai hướng: **luồng gọi khi thực thi** và **hướng phụ thuộc mã nguồn** theo Dependency Rule trong Clean Architecture.
3. Thiết kế hai hợp đồng do phía trong sở hữu: gateway interface mô tả năng lực mà use case cần, output boundary mô tả kết quả use case muốn trình bày.
4. Cài đặt adapter gọi dịch vụ ngoài và presenter độc lập HTTP/CLI mà không đưa SDK, ORM, response framework hay kiểu lỗi kỹ thuật vào lõi.
5. Kiểm thử từng ranh giới bằng fake, integration test và architecture test; nhận diện những trường hợp không cần presenter interface hoặc cần xử lý bất đồng bộ.

## 1. Cả hai đều hướng ra ngoài, nhưng không làm cùng một việc

Trong hệ thống tuân thủ Clean Architecture, một use case thường có **hai nhu cầu hoàn toàn khác nhau**:

- **Cần một năng lực bên ngoài để hoàn tất nghiệp vụ:** đọc thông tin từ repository, gọi dịch vụ tính phí vận chuyển, kiểm tra tồn kho, gửi lệnh thanh toán hoặc công bố sự kiện. Use case gọi **output port/gateway port** để yêu cầu thực hiện năng lực đó.
- **Cần công bố kết quả của use case cho nơi sử dụng:** thông báo thành công, dữ liệu trả về hoặc lý do bị từ chối. Use case gửi **response model** qua **output boundary** để presenter chuyển thành view model, HTTP response, nội dung CLI hoặc kết quả giao tiếp tương ứng.

Cả hai hợp đồng có thể được khai báo bằng interface trong lớp application/use case và được một lớp ở vòng ngoài triển khai. Vì vậy, chỉ nhìn vào vị trí một interface là **chưa đủ** để phân biệt. Phải xem **tác dụng của lời gọi**.

**Câu hỏi quyết định:**

> Lời gọi này yêu cầu một hệ thống bên ngoài cung cấp dữ liệu hoặc tạo hiệu ứng để use case tiếp tục quyết định, hay nó chuyển một quyết định đã có của use case tới lớp trình bày?

Vế thứ nhất là **outbound gateway port**. Vế thứ hai là **presenter output boundary**.

### Bảng so sánh cốt lõi

| Tiêu chí | Output port gọi dịch vụ ngoài | Output boundary dành cho presenter |
| --- | --- | --- |
| **Mục đích** | Cung cấp dữ liệu/năng lực bên ngoài cho quy trình nghiệp vụ | Đưa kết quả nghiệp vụ sang hình thức trình bày |
| **Use case gửi gì?** | Yêu cầu đọc/ghi/tra cứu/gọi dịch vụ theo ngôn ngữ ứng dụng | Response model, kết quả thành công hoặc từ chối |
| **Use case thường nhận lại gì?** | Dữ liệu, xác nhận, trạng thái lỗi dự kiến hoặc một kết quả bất đồng bộ | Thường không cần giá trị nghiệp vụ trả lại |
| **Thành phần triển khai** | Repository adapter, HTTP client adapter, email/payment adapter, message publisher | Presenter, formatter hoặc view-model adapter |
| **Có side effect?** | Có thể có: lưu trữ, gửi yêu cầu, đặt chỗ, phát thông điệp | Lý tưởng là chuyển đổi trình bày; không thay đổi chính sách nghiệp vụ |
| **Thời điểm** | Trong quá trình xử lý, khi use case cần một năng lực | Khi use case có kết quả cần công bố |
| **Phụ thuộc cần che giấu** | SQL, ORM, SDK, API của đối tác, broker, driver | HTTP status, JSON, framework UI, định dạng CLI |
| **Nhóm kiểm thử chính** | Port contract và integration test với hệ thống ngoài | Mapping response model sang view model, presenter test |
| **Khi đổi công nghệ** | Đổi nhà cung cấp, database, protocol tích hợp | Đổi REST sang CLI, GraphQL, web/mobile |

Output boundary có thể được gọi ở nhiều nhánh kết thúc để công bố các kết quả khác nhau. Nó **không** đồng nghĩa với “API gửi request ra ngoài” hay “dịch vụ thứ hai”.

## 2. Thuật ngữ dễ gây nhầm lẫn

Các tài liệu và trường phái kiến trúc có thể sử dụng tên hơi khác nhau:

- Trong cách mô tả Clean Architecture với **interactor và presenter**, **output boundary** là interface do phía trong định nghĩa; **presenter** ở vòng ngoài triển khai interface đó.
- Trong Ports and Adapters/Hexagonal Architecture, **secondary port**, **driven port** hoặc **outbound port** thường chỉ interface mà core cần để gọi repository, gateway hoặc dịch vụ ngoài.
- Một số codebase gọi cả hai loại là **output port** vì cả hai cho phép use case tương tác ra bên ngoài. Đây là cách đặt tên, không phải bằng chứng chúng có cùng trách nhiệm.
- **Input boundary/input port** là hướng gọi use case từ controller, CLI hoặc message consumer. **Output port gọi dịch vụ ngoài** không phải “input port của dịch vụ thứ ba” theo cách đặt tên trong codebase của chính ta.

Để giao tiếp không mơ hồ, trong bài này ta gọi rõ:

1. **ShippingRateGateway (outbound gateway port):** một phụ thuộc mà use case gọi để lấy phí từ nhà cung cấp vận chuyển.
2. **QuoteShippingOutputBoundary (presenter output boundary):** nơi use case gửi quyết định báo giá hoặc lý do từ chối.
3. **QuoteShippingInputBoundary:** hợp đồng nhận ý định báo giá từ controller/CLI.

Các tên này là đề xuất minh họa, không bắt buộc mọi dự án dùng đúng hậu tố Port, Boundary hay Gateway.

## 3. Hướng phụ thuộc và luồng thực thi

Theo **Dependency Rule**, mã nguồn của lõi không phụ thuộc vào các chi tiết của vòng ngoài. Điều đó vẫn đúng dù khi chạy interactor gọi một adapter vật lý.

~~~mermaid
flowchart LR
    UI["HTTP controller / CLI"]
    IB["QuoteShippingInputBoundary"]
    UC["QuoteShippingInteractor"]
    GW["ShippingRateGateway interface"]
    OB["QuoteShippingOutputBoundary interface"]
    EXT["CarrierRateAdapter"]
    API["Carrier API"]
    PRES["HttpQuotePresenter / CliQuotePresenter"]
    VIEW["HTTP JSON / CLI text"]

    UI --> IB
    UC -.->|implements| IB
    UC -->|quote rate| GW
    EXT -.->|implements| GW
    EXT --> API
    UC -->|present result| OB
    PRES -.->|implements| OB
    PRES --> VIEW
~~~

Mũi tên **quote rate** và **present result** cho thấy tương tác logic khi chạy; mũi tên **implements** cho thấy lớp nào hiện thực interface. Sơ đồ được giản lược để nhấn mạnh ranh giới, không phải biểu diễn đầy đủ quan hệ import.

Ở mức **mã nguồn**:

- Application định nghĩa các interface QuoteShippingInputBoundary, ShippingRateGateway và QuoteShippingOutputBoundary.
- Interactor chỉ biết những interface đó, domain model và những kiểu thuần của application.
- CarrierRateAdapter import ShippingRateGateway để triển khai, đồng thời biết SDK/HTTP của nhà vận chuyển.
- HttpQuotePresenter import QuoteShippingOutputBoundary và response model để triển khai, đồng thời biết JSON và HTTP.
- Composition root biết các implementation cụ thể để tạo đối tượng và nối chúng.

Ở mức **runtime**, đối tượng được inject vào gateway port có thể thực chất là CarrierRateAdapter; đối tượng được inject vào output boundary có thể là HttpQuotePresenter. **Control flow có thể đi từ lõi tới đối tượng vòng ngoài mà phụ thuộc mã nguồn vẫn hướng vào trong**.

### Hai nhánh cần giữ tách biệt

~~~text
Tra cứu dữ liệu phục vụ quyết định:
Interactor -> ShippingRateGateway -> CarrierRateAdapter -> Carrier API
          <- giá trị/điều kiện hợp đồng ứng dụng <-

Trình bày kết quả đã quyết định:
Interactor -> QuoteShippingOutputBoundary -> HttpQuotePresenter
                                               -> HTTP response/view model
~~~

Presenter không nên gọi Carrier API để “lấy nốt dữ liệu”, vì như thế quyết định báo giá có thể phụ thuộc từng giao diện. Ngược lại, gateway adapter không nên quyết định thông điệp HTTP trả cho khách hàng, vì API đối tác và hợp đồng trải nghiệm người dùng thay đổi theo hai lý do khác nhau.

## 4. Tình huống thực tế: báo phí vận chuyển cho giỏ hàng

Xét một ứng dụng bán hàng có use case **QuoteShipping** cho đơn hàng đang ở trạng thái DRAFT. Giả định chính sách:

1. Khách chỉ được lấy báo giá cho đơn hàng của chính mình.
2. Đơn hàng phải tồn tại và đang ở trạng thái DRAFT.
3. Tổng giá trị hàng từ **500.000 VND trở lên được miễn phí vận chuyển**. Khi đó use case không cần gọi hãng vận chuyển để xác định phí.
4. Đơn dưới ngưỡng phải lấy phí theo trọng lượng và mã vùng nhận hàng từ **dịch vụ báo giá vận chuyển**.
5. Nếu dịch vụ báo giá xác nhận vùng không hỗ trợ, use case từ chối với DESTINATION_UNSUPPORTED.
6. Nếu nhà cung cấp tạm không sẵn sàng, use case trả RATE_UNAVAILABLE theo chính sách ứng dụng; không báo phí bằng 0 hoặc giả lập thành công.
7. Báo giá hiện tại **không phải cam kết khóa giá và cũng không phải thao tác đặt vận chuyển**. Khi thanh toán/đặt hàng, hệ thống phải xác nhận lại điều kiện và chính sách báo giá cần thiết.

**Những gì use case cần:** đọc thông tin đơn hàng đáng tin cậy; nếu chưa được miễn phí, yêu cầu một phí vận chuyển từ gateway; xác định kết quả cuối cùng để trình bày.

**Những gì use case không cần:** URL hãng vận chuyển, khóa API, cấu trúc JSON của carrier, response framework của Spring/Express, hay tên cột của database.

### Các nhánh kết thúc

| Điều kiện | Có gọi ShippingRateGateway? | Kết quả use case |
| --- | --- | --- |
| Không tìm thấy đơn hàng | Không | ORDER_NOT_FOUND |
| Người yêu cầu không sở hữu đơn | Không | FORBIDDEN |
| Đơn không còn DRAFT | Không | ORDER_NOT_EDITABLE |
| Đơn DRAFT, tổng hàng từ 500.000 VND | Không | QUOTED, shippingFee = 0 |
| Đơn DRAFT, chưa đạt ngưỡng, carrier có giá | Có | QUOTED, shippingFee = giá hợp lệ |
| Đơn DRAFT, chưa đạt ngưỡng, vùng không được phục vụ | Có | DESTINATION_UNSUPPORTED |
| Đơn DRAFT, chưa đạt ngưỡng, carrier tạm ngừng | Có | RATE_UNAVAILABLE |
| Dữ liệu carrier sai cấu trúc/âm/tràn số | Có | Lỗi tích hợp được giám sát; không trình bày giá sai |

Luồng **miễn phí vận chuyển** đặc biệt hữu ích để thấy rằng một output port chỉ được gọi khi chính sách nghiệp vụ thật sự cần năng lực bên ngoài, trong khi output boundary vẫn được gọi để trình bày kết quả.

## 5. Khai báo hợp đồng ở phía trong

Ví dụ dùng TypeScript. Các đoạn mã được tách theo tên file logic; các kiểu ở lõi không import HTTP framework, SDK carrier hoặc ORM.

### 5.1. Domain model thuần

~~~typescript
// domain/OrderForQuote.ts
export type OrderForQuote = Readonly<{
  id: string;
  customerId: string;
  status: "DRAFT" | "PLACED" | "CANCELLED";
  subtotalVnd: number;
  weightGrams: number;
  destinationPostalCode: string;
}>;

export const FREE_SHIPPING_THRESHOLD_VND = 500_000;

export function hasFreeShipping(order: OrderForQuote): boolean {
  return order.subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND;
}
~~~

OrderForQuote là hình chiếu dữ liệu nhỏ mà use case cần từ đơn hàng. Trong hệ thống đầy đủ, Order có thể là entity/aggregate với value object Money, Weight và hành vi của riêng nó. Ví dụ dùng số nguyên để tập trung vào thiết kế port; tất cả số tiền VND phải được kiểm tra **số nguyên an toàn và không âm**, trọng lượng phải dương và dữ liệu đơn phải đến từ repository đáng tin cậy.

### 5.2. Input boundary, gateway port và output boundary

~~~typescript
// application/QuoteShippingContracts.ts
import type { OrderForQuote } from "../domain/OrderForQuote";

export type QuoteShippingInput = Readonly<{
  orderId: string;
  actorCustomerId: string;
}>;

export type QuoteShippingRejection =
  | "ORDER_NOT_FOUND"
  | "FORBIDDEN"
  | "ORDER_NOT_EDITABLE"
  | "DESTINATION_UNSUPPORTED"
  | "RATE_UNAVAILABLE";

export type QuoteShippingResponse =
  | Readonly<{
      kind: "QUOTED";
      orderId: string;
      subtotalVnd: number;
      shippingFeeVnd: number;
      totalVnd: number;
      feeSource: "PROMOTION" | "CARRIER";
    }>
  | Readonly<{
      kind: "REJECTED";
      reason: QuoteShippingRejection;
    }>;

// Input port: caller muốn thực hiện ca sử dụng.
export interface QuoteShippingInputBoundary {
  execute(input: QuoteShippingInput): Promise<void>;
}

// Output boundary: presenter nhận kết quả nghiệp vụ để trình bày.
export interface QuoteShippingOutputBoundary {
  present(response: QuoteShippingResponse): void;
}

// Gateway port #1: dữ liệu đơn hàng cần cho quyết định.
export interface OrderReader {
  findById(orderId: string): Promise<OrderForQuote | null>;
}

export type ShippingRateResult =
  | Readonly<{ kind: "RATE"; feeVnd: number }>
  | Readonly<{ kind: "DESTINATION_UNSUPPORTED" }>
  | Readonly<{ kind: "TEMPORARILY_UNAVAILABLE" }>;

// Gateway port #2: năng lực bên ngoài mà use case cần.
export interface ShippingRateGateway {
  quote(input: Readonly<{
    destinationPostalCode: string;
    weightGrams: number;
  }>): Promise<ShippingRateResult>;
}
~~~

Chú ý sự khác biệt **ngay trong chữ ký**:

- ShippingRateGateway.quote nhận yêu cầu tính cước và **trả dữ liệu để use case tiếp tục quyết định**.
- QuoteShippingOutputBoundary.present nhận **kết quả đã được use case quyết định** và không trả dữ liệu nghiệp vụ để use case tiếp tục tính toán.
- OrderReader cũng là outbound gateway port theo nghĩa rộng, dù nó đọc cơ sở dữ liệu chứ không gọi một API HTTP của đối tác.
- QuoteShippingInputBoundary.execute là cách controller/CLI yêu cầu hệ thống thực hiện mục tiêu; nó không phải gateway gọi dịch vụ khác.

Tại phía trong, **cả hai loại output interface đều dùng kiểu do application/domain sở hữu**. Không được khai báo ShippingRateGateway.quote trả CarrierSdkResponse hoặc QuoteShippingOutputBoundary.present nhận HttpResponse.

## 6. Interactor dùng từng port đúng lúc

~~~typescript
// application/QuoteShippingInteractor.ts
import {
  hasFreeShipping,
  type OrderForQuote
} from "../domain/OrderForQuote";
import type {
  OrderReader,
  QuoteShippingInput,
  QuoteShippingInputBoundary,
  QuoteShippingOutputBoundary,
  QuoteShippingRejection,
  ShippingRateGateway
} from "./QuoteShippingContracts";

function requireValidOrder(order: OrderForQuote): void {
  if (
    !Number.isSafeInteger(order.subtotalVnd) ||
    order.subtotalVnd < 0 ||
    !Number.isSafeInteger(order.weightGrams) ||
    order.weightGrams <= 0 ||
    !order.destinationPostalCode
  ) {
    throw new Error("INVALID_ORDER_DATA");
  }
}

export class QuoteShippingInteractor
    implements QuoteShippingInputBoundary {
  constructor(
    private readonly orders: OrderReader,
    private readonly rates: ShippingRateGateway,
    private readonly output: QuoteShippingOutputBoundary
  ) {}

  async execute(input: QuoteShippingInput): Promise<void> {
    const reject = (reason: QuoteShippingRejection): void => {
      this.output.present({ kind: "REJECTED", reason });
    };

    const order = await this.orders.findById(input.orderId);
    if (!order) return reject("ORDER_NOT_FOUND");

    // Danh tính caller phải đến từ cơ chế xác thực tin cậy.
    if (order.customerId !== input.actorCustomerId) {
      return reject("FORBIDDEN");
    }
    if (order.status !== "DRAFT") {
      return reject("ORDER_NOT_EDITABLE");
    }
    requireValidOrder(order);

    let shippingFeeVnd: number;
    let feeSource: "PROMOTION" | "CARRIER";

    if (hasFreeShipping(order)) {
      shippingFeeVnd = 0;
      feeSource = "PROMOTION";
    } else {
      // CHỖ DÙNG OUTPUT GATEWAY PORT.
      const result = await this.rates.quote({
        destinationPostalCode: order.destinationPostalCode,
        weightGrams: order.weightGrams
      });

      if (result.kind === "DESTINATION_UNSUPPORTED") {
        return reject("DESTINATION_UNSUPPORTED");
      }
      if (result.kind === "TEMPORARILY_UNAVAILABLE") {
        return reject("RATE_UNAVAILABLE");
      }
      if (!Number.isSafeInteger(result.feeVnd)
          || result.feeVnd < 0) {
        throw new Error("INVALID_RATE_RESULT");
      }

      shippingFeeVnd = result.feeVnd;
      feeSource = "CARRIER";
    }

    const totalVnd = order.subtotalVnd + shippingFeeVnd;
    if (!Number.isSafeInteger(totalVnd)) {
      throw new Error("AMOUNT_OVERFLOW");
    }

    // CHỖ DÙNG PRESENTER OUTPUT BOUNDARY.
    this.output.present({
      kind: "QUOTED",
      orderId: order.id,
      subtotalVnd: order.subtotalVnd,
      shippingFeeVnd,
      totalVnd,
      feeSource
    });
  }
}
~~~

Ở đường thành công có tính phí, interactor làm theo trình tự **đọc đơn → kiểm tra quyền/trạng thái → gọi gateway lấy cước → tính tổng theo chính sách → gửi response model tới presenter**. Với đường miễn phí vận chuyển, interactor **không gọi gateway**, nhưng vẫn sử dụng output boundary để công bố báo giá.

### Tách loại lỗi đúng ranh giới

ShippingRateResult chứa **trạng thái đã được ứng dụng công nhận là kết quả dự kiến**: có phí, không phục vụ vùng này, hoặc dịch vụ tạm không sẵn sàng. Các tình trạng như lỗi DNS, lỗi chữ ký SDK, cấu trúc response không hợp lệ hoặc lập trình sai có thể được adapter phân loại và chuyển thành một exception kỹ thuật ở ngoài; không nên lặng lẽ trả phí bằng 0.

Trong ví dụ, INVALID_ORDER_DATA, INVALID_RATE_RESULT và AMOUNT_OVERFLOW là sự cố dữ liệu/tích hợp cần được giám sát, **không** bị chuyển thành một nhánh từ chối nghiệp vụ bình thường. Nếu hệ thống muốn công bố lỗi chung cho client, outer exception handler sẽ làm việc đó mà không để lộ chi tiết.

### Mỗi lần thực thi có một kết quả cuối

Với các nhánh dự kiến, interactor gọi present **một lần**, sau khi đã xác định kết quả. Nếu lời gọi gateway phát sinh exception không dự kiến, interactor không gọi present thành công; outer adapter xử lý lỗi hệ thống. Quy ước này giúp presenter có một model nhất quán để biểu diễn.

Không đặt trách nhiệm “thử carrier khác” vào presenter. Nếu chính sách báo giá có fallback nhiều hãng, một **composite ShippingRateGateway** hoặc dịch vụ ứng dụng điều phối nguồn giá có thể triển khai fallback theo hợp đồng được thống nhất, vẫn giữ presenter chỉ làm trình bày.

## 7. Outbound adapter triển khai output gateway port

Một hãng vận chuyển có SDK hoặc HTTP client với kiểu dữ liệu riêng. Adapter chuyển kiểu đó sang ShippingRateResult trước khi trả về use case.

~~~typescript
// adapters/carrier/CarrierRateAdapter.ts
import type {
  ShippingRateGateway,
  ShippingRateResult
} from "../../application/QuoteShippingContracts";

// Giả lập hợp đồng của một client bên ngoài.
// Thực tế client này có thể được triển khai bằng SDK hoặc HTTP.
export interface CarrierClient {
  getRate(input: {
    postal_code: string;
    weight_grams: number;
  }): Promise<
    | { success: true; shipping_fee_vnd: number }
    | { success: false; error: "ZONE_BLOCKED" | "UNAVAILABLE" }
  >;
}

export class CarrierRateAdapter implements ShippingRateGateway {
  constructor(private readonly client: CarrierClient) {}

  async quote(input: {
    destinationPostalCode: string;
    weightGrams: number;
  }): Promise<ShippingRateResult> {
    const result = await this.client.getRate({
      postal_code: input.destinationPostalCode,
      weight_grams: input.weightGrams
    });

    if (!result.success) {
      if (result.error === "ZONE_BLOCKED") {
        return { kind: "DESTINATION_UNSUPPORTED" };
      }
      return { kind: "TEMPORARILY_UNAVAILABLE" };
    }

    if (
      !Number.isSafeInteger(result.shipping_fee_vnd) ||
      result.shipping_fee_vnd < 0
    ) {
      throw new Error("INVALID_CARRIER_PAYLOAD");
    }
    return { kind: "RATE", feeVnd: result.shipping_fee_vnd };
  }
}
~~~

**Lợi ích của mapper ở adapter:**

- Carrier dùng tên trường postal_code và shipping_fee_vnd, nhưng application không cần biết các tên đó.
- Provider đổi error code hoặc SDK type thì sửa adapter, không phải sửa QuoteShippingInteractor.
- Lỗi từ provider được chuyển theo **ngữ nghĩa** đã thống nhất; không để application switch trên những chuỗi riêng của nhà cung cấp.
- Mạng, xác thực dịch vụ, timeout, circuit breaker, retry và logging là cơ chế ở adapter/cấu hình; các chính sách retry quan trọng đối với nghiệp vụ phải được thống nhất, không tự suy diễn.

**Giới hạn ví dụ:** adapter này giả định CarrierClient đã phân loại phản hồi thất bại và không làm mất các lỗi mạng. Trong sản phẩm thật cần timeout có giới hạn, chuyển đổi những lỗi có thể dự kiến sang trạng thái phù hợp và theo dõi tình trạng dịch vụ. Phải tránh retry vô hạn hoặc trả kết quả thành công khi chưa nhận báo giá hợp lệ.

### Repository cũng là output gateway port

OrderReader có thể được cài bằng JDBC, ORM hoặc một microservice khác. Nó trả OrderForQuote **theo hợp đồng ứng dụng**, không trả ResultSet, Prisma model hay JPA entity. Adapter lưu trữ chuyển đổi kiểu dữ liệu kỹ thuật sang mô hình đáng tin cậy; cần xác thực schema và đơn vị tiền/trọng lượng khi khôi phục.

Đối với output port gây thay đổi trạng thái (ví dụ PaymentGateway.charge hoặc OrderRepository.save), vấn đề transaction, idempotency và trạng thái commit phải được định nghĩa rõ trong contract. Gateway không chỉ là một wrapper tùy ý quanh SDK: nó mô tả **năng lực và bảo đảm mà use case cần**.

## 8. Presenter triển khai output boundary

Presenter dùng **response model đã được interactor quyết định** để tạo biểu diễn cho kênh sử dụng. Nó không tự xác minh phí carrier hoặc gọi repository.

~~~typescript
// adapters/http/HttpQuotePresenter.ts
import type {
  QuoteShippingOutputBoundary,
  QuoteShippingResponse,
  QuoteShippingRejection
} from "../../application/QuoteShippingContracts";

export type HttpView = Readonly<{
  status: number;
  body: unknown;
}>;

const statusByReason: Record<QuoteShippingRejection, number> = {
  ORDER_NOT_FOUND: 404,
  FORBIDDEN: 403,
  ORDER_NOT_EDITABLE: 409,
  DESTINATION_UNSUPPORTED: 422,
  RATE_UNAVAILABLE: 503
};

export class HttpQuotePresenter
    implements QuoteShippingOutputBoundary {
  private view: HttpView | null = null;

  present(model: QuoteShippingResponse): void {
    if (model.kind === "REJECTED") {
      this.view = {
        status: statusByReason[model.reason],
        body: { code: model.reason }
      };
      return;
    }

    this.view = {
      status: 200,
      body: {
        orderId: model.orderId,
        amounts: {
          subtotal: String(model.subtotalVnd),
          shipping: String(model.shippingFeeVnd),
          total: String(model.totalVnd),
          currency: "VND"
        },
        freeShipping: model.shippingFeeVnd === 0
      }
    };
  }

  response(): HttpView {
    if (!this.view) {
      throw new Error("PRESENTER_HAS_NO_RESULT");
    }
    return this.view;
  }
}
~~~

Presenter quyết định:

- HTTP status 200, 403, 404, 409, 422 hay 503.
- Tên field JSON và cách biểu diễn VND thành chuỗi để tránh mất chính xác ở client JavaScript.
- Có công bố mã lỗi nào và có ẩn chi tiết không.
- Các thông tin phù hợp với hợp đồng API hiện tại.

Use case không biết status 503, JSON amounts hay freeShipping. Nếu cần đổi HTTP response sang một API version mới, thay adapter/presenter; chính sách phí vận chuyển có thể giữ nguyên.

**Lưu ý về mẫu code:** View model dạng JSON trong ví dụ chỉ là một lựa chọn; với API thực tế, hợp đồng response và định dạng tiền tệ cần được chốt, kiểm thử và phiên bản hóa. Giá vận chuyển bằng 0 có thể do promotion hoặc do carrier trả 0; nếu cần phân biệt lý do miễn phí, presenter nên dùng feeSource đã có thay vì tự suy đoán từ số tiền.

### Presenter cho CLI cũng có thể dùng cùng output boundary

~~~typescript
// adapters/cli/CliQuotePresenter.ts
import type {
  QuoteShippingOutputBoundary,
  QuoteShippingResponse
} from "../../application/QuoteShippingContracts";

export class CliQuotePresenter
    implements QuoteShippingOutputBoundary {
  public text = "";

  present(model: QuoteShippingResponse): void {
    if (model.kind === "REJECTED") {
      this.text = "Không báo giá được: " + model.reason;
    } else {
      this.text =
        "Đơn " + model.orderId +
        ": phí vận chuyển " + model.shippingFeeVnd +
        " VND, tổng " + model.totalVnd + " VND";
    }
  }
}
~~~

Cùng một QuoteShippingInteractor và cùng ShippingRateGateway có thể được gọi từ CLI; chỉ có adapter đầu vào và presenter thay đổi. Điều này thể hiện lý do **presenter output boundary không phải một cổng gọi dịch vụ bên ngoài**.

## 9. Composition root và vòng đời của presenter

Composition root là nơi triển khai cụ thể được nối với các interface phía trong. Ví dụ handler HTTP:

~~~typescript
// adapters/http/quoteShippingHandler.ts
import type {
  OrderReader,
  ShippingRateGateway
} from "../../application/QuoteShippingContracts";
import { QuoteShippingInteractor }
  from "../../application/QuoteShippingInteractor";
import { HttpQuotePresenter }
  from "./HttpQuotePresenter";

export async function handleQuoteRequest(
  request: {
    orderId: string;
    authenticatedCustomerId: string;
  },
  deps: {
    orders: OrderReader;
    rates: ShippingRateGateway;
  }
) {
  const presenter = new HttpQuotePresenter();
  const useCase = new QuoteShippingInteractor(
    deps.orders, deps.rates, presenter
  );

  await useCase.execute({
    orderId: request.orderId,
    actorCustomerId: request.authenticatedCustomerId
  });
  return presenter.response();
}
~~~

Một framework HTTP thực tế sẽ xác thực người dùng trước khi gọi handleQuoteRequest, kiểm tra định dạng orderId và ánh xạ exception không dự kiến bằng error middleware. Giá trị authenticatedCustomerId phải được lấy từ **ngữ cảnh xác thực tin cậy**, không phải từ body do client tự khai.

**Vòng đời rất quan trọng:** ví dụ tạo **presenter mới cho từng request**. Nếu dùng một presenter chứa trường view mutable dạng singleton cho nhiều request đồng thời, response của request này có thể bị ghi đè bởi request khác. Những presenter chứa state cần scope phù hợp; presenter thuần có thể tạo trực tiếp một view model mà không giữ trạng thái.

Ở dự án có DI container, composition root có thể cấu hình ShippingRateGateway và OrderReader sống lâu hơn, còn presenter là request-scoped. Việc phụ thuộc vào container/framework nên nằm ở bootstrap/adapter, không lan vào hợp đồng application.

## 10. Vì sao presenter không được thay gateway?

Xét cách thiết kế sai:

~~~typescript
// Anti-pattern: presenter tự gọi dịch vụ tính phí.
class ShippingPresenter {
  async present(order: OrderForQuote) {
    const rawRate = await carrierSdk.getRate(order.destinationPostalCode);
    return {
      total: order.subtotalVnd + rawRate.shipping_fee_vnd
    };
  }
}
~~~

Vấn đề:

1. Presenter giờ **quyết định một phần nghiệp vụ** (lấy và cộng phí), không chỉ định dạng kết quả.
2. Cùng use case được trình bày bằng HTTP và CLI có thể gọi dịch vụ hoặc tính tiền khác nhau.
3. Unit test use case không đủ để kiểm tra chính sách báo giá; lỗi tích hợp bị giấu trong tầng UI.
4. Dữ liệu carrier và đơn vị tiền lộ vào presenter, gây phụ thuộc không cần thiết.

Thiết kế ngược lại cũng sai:

~~~typescript
// Anti-pattern: gateway port trả HTTP status hoặc JSON response.
interface ShippingRateGateway {
  getRate(orderId: string): Promise<{
    httpStatus: number;
    responseBody: unknown;
  }>;
}
~~~

Use case lúc này phải biết HTTP status hoặc cấu trúc response của carrier. Outbound port nên trả kết quả **theo ngữ nghĩa ứng dụng**, ví dụ phí VND, vùng không hỗ trợ hoặc tạm không sẵn sàng.

### “Gửi email” thuộc loại nào?

Một email adapter đôi khi tạo nội dung có tính trình bày, khiến ranh giới khó phân biệt. Hãy xem **ý định của use case**:

- Use case yêu cầu **gửi một thông báo** qua NotificationGateway: đó là một **outbound gateway port có side effect**. Adapter có thể dùng SMTP, email API hoặc queue.
- Use case công bố kết quả **Đã đặt hàng** để presenter tạo JSON/html/view model: đó là **presenter output boundary**.

Nếu email là chính sản phẩm trình bày kết quả cho người dùng, adapter có thể kiêm formatter, nhưng hợp đồng cần nói rõ **gửi thông điệp** khác với **chuyển response model thành view model**. Không lấy tiêu chí “có xuất dữ liệu ra ngoài” làm cách phân loại duy nhất.

## 11. Testing: hai interface đòi hai loại bằng chứng khác nhau

### 11.1. Test use case với fake gateway và spy presenter

Ta có thể kiểm tra nghiệp vụ mà không có HTTP server và không gọi carrier thật:

~~~typescript
// application/QuoteShippingInteractor.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { QuoteShippingInteractor } from "./QuoteShippingInteractor";
import type {
  OrderReader,
  QuoteShippingOutputBoundary,
  QuoteShippingResponse,
  ShippingRateGateway
} from "./QuoteShippingContracts";
import type { OrderForQuote }
  from "../domain/OrderForQuote";

const order: OrderForQuote = {
  id: "O-17",
  customerId: "C-2",
  status: "DRAFT",
  subtotalVnd: 200_000,
  weightGrams: 800,
  destinationPostalCode: "700000"
};

class SpyPresenter implements QuoteShippingOutputBoundary {
  readonly responses: QuoteShippingResponse[] = [];
  present(response: QuoteShippingResponse): void {
    this.responses.push(response);
  }
}

test("dưới ngưỡng: gateway được gọi, presenter nhận báo giá", async () => {
  const presenter = new SpyPresenter();
  let rateCalls = 0;
  const orders: OrderReader = {
    findById: async () => order
  };
  const rates: ShippingRateGateway = {
    quote: async () => {
      rateCalls++;
      return { kind: "RATE", feeVnd: 25_000 };
    }
  };
  const useCase = new QuoteShippingInteractor(
    orders, rates, presenter
  );

  await useCase.execute({
    orderId: "O-17", actorCustomerId: "C-2"
  });

  assert.equal(rateCalls, 1);
  assert.deepEqual(presenter.responses, [{
    kind: "QUOTED",
    orderId: "O-17",
    subtotalVnd: 200_000,
    shippingFeeVnd: 25_000,
    totalVnd: 225_000,
    feeSource: "CARRIER"
  }]);
});

test("miễn phí vận chuyển: không gọi gateway", async () => {
  const presenter = new SpyPresenter();
  let rateCalls = 0;
  const orders: OrderReader = {
    findById: async () => ({ ...order, subtotalVnd: 500_000 })
  };
  const rates: ShippingRateGateway = {
    quote: async () => {
      rateCalls++;
      return { kind: "RATE", feeVnd: 25_000 };
    }
  };

  await new QuoteShippingInteractor(
    orders, rates, presenter
  ).execute({ orderId: "O-17", actorCustomerId: "C-2" });

  assert.equal(rateCalls, 0);
  assert.deepEqual(presenter.responses, [{
    kind: "QUOTED",
    orderId: "O-17",
    subtotalVnd: 500_000,
    shippingFeeVnd: 0,
    totalVnd: 500_000,
    feeSource: "PROMOTION"
  }]);
});

test("không sở hữu đơn: không gọi gateway và chỉ từ chối", async () => {
  const presenter = new SpyPresenter();
  let rateCalls = 0;
  const orders: OrderReader = {
    findById: async () => order
  };
  const rates: ShippingRateGateway = {
    quote: async () => {
      rateCalls++;
      return { kind: "RATE", feeVnd: 25_000 };
    }
  };

  await new QuoteShippingInteractor(
    orders, rates, presenter
  ).execute({ orderId: "O-17", actorCustomerId: "OTHER" });

  assert.equal(rateCalls, 0);
  assert.deepEqual(presenter.responses, [
    { kind: "REJECTED", reason: "FORBIDDEN" }
  ]);
});
~~~

Điểm cần test là **giao tiếp tại hai ranh giới**:

- Khi có điều kiện nghiệp vụ từ chối, gateway không được gọi vô ích.
- Khi gateway trả giá, use case tính đúng kết quả rồi gọi presenter đúng một lần.
- Khi gateway không hỗ trợ vùng, presenter nhận DESTINATION_UNSUPPORTED chứ không phải JSON thô của carrier.
- Nếu provider gặp lỗi bất thường hoặc trả số âm, không được trình bày QUOTED như thể thành công.

### 11.2. Test presenter độc lập

Với HttpQuotePresenter, truyền một QuoteShippingResponse giả lập rồi xác nhận:

1. QUOTED tạo HTTP status 200 với các số tiền ở định dạng chuỗi VND đã quy định.
2. ORDER_NOT_FOUND ánh xạ thành 404 và body chỉ chứa mã lỗi được công bố.
3. RATE_UNAVAILABLE ánh xạ thành 503.
4. Presenter không tự gọi carrier, database, clock hoặc kiểm tra chính sách miễn phí.
5. Không để lộ payload nội bộ, khóa API hoặc stack trace.

Test này không cần chạy interactor hoặc gửi HTTP request thật; nếu dùng framework/controller cụ thể thì thêm test mapping của endpoint ở adapter.

### 11.3. Integration test gateway adapter

Với CarrierRateAdapter, dùng mock server/contract sandbox của nhà cung cấp để kiểm tra:

- Ánh xạ postal_code và weight_grams đúng đơn vị.
- Phản hồi thành công với fee VND chính xác, không làm tròn ngầm.
- ZONE_BLOCKED → DESTINATION_UNSUPPORTED; UNAVAILABLE → TEMPORARILY_UNAVAILABLE.
- Phản hồi sai/âm, timeout, rate limit, unauthorized và mạng lỗi được xử lý theo chính sách; không trả báo giá giả.
- Việc đổi SDK/endpoint không làm thay đổi type contract của ShippingRateGateway.

**Chỉ unit test interactor với fake gateway không thể chứng minh adapter thật diễn giải đúng API ngoài.** Ngược lại, integration test adapter không thể thay thế unit test chính sách miễn phí vận chuyển.

### 11.4. Architecture test cho hướng phụ thuộc

Trong dự án TypeScript, có thể dùng quy tắc dependency của ESLint, dependency-cruiser hoặc công cụ tương đương để ngăn application/domain import adapters, framework HTTP hoặc SDK vendor. Mục tiêu kiểm tra:

~~~text
domain/*        KHÔNG IMPORT application/*, adapters/*, vendor-sdk/*
application/*   CÓ THỂ IMPORT domain/*
application/*   KHÔNG IMPORT adapters/*, express/*, carrier-sdk/*
adapters/*      CÓ THỂ IMPORT application/*, domain/*, external SDK
composition     CÓ THỂ BIẾT cả interface lẫn implementation
~~~

Không cần cố ngăn một adapter sử dụng SDK của nhà vận chuyển. Nó được đặt ở đó để cô lập công nghệ khỏi lõi.

## 12. Những trường hợp biên và đánh đổi thực tế

### 12.1. Có nhất thiết mọi use case đều phải có presenter interface?

**Không.** Một use case nhỏ có thể trả về một **application response model** trực tiếp, sau đó controller/CLI biến nó thành view model. Điều này vẫn có thể tuân thủ Dependency Rule nếu kiểu trả về không chứa HTTP/ORM/SDK và application không import adapter.

Presenter output boundary dạng interface hữu ích khi:

- Muốn tách rõ interactor với presenter kiểu Clean Architecture kinh điển.
- Nhiều presenter khác nhau cùng tiêu thụ một response model.
- Cần tách đường điều khiển use case và cơ chế format/chuẩn bị view model.
- Muốn kiểm thử use case bằng spy presenter hoặc có quy ước tương tác presenter rõ ràng.

Nếu output boundary chỉ truyền tiếp dữ liệu y hệt nhau qua nhiều lớp và không mang lợi ích rõ ràng, **trả application DTO trực tiếp** có thể đơn giản hơn. Đó là lựa chọn thiết kế, không phải vi phạm tự động.

### 12.2. Output boundary có phải lúc nào cũng đồng bộ?

Không có quy tắc tuyệt đối. Presenter có thể có API bất đồng bộ trong một thiết kế cụ thể, nhưng **việc chờ presenter trả dữ liệu từ dịch vụ bên ngoài để hoàn tất nghiệp vụ** là dấu hiệu trách nhiệm bị đảo lộn. Dữ liệu cần để quyết định nên tới từ gateway port trước khi use case xác định response.

Với HTTP request/response thông thường, presenter hay biến đổi một response model thuần. Với streaming, WebSocket, báo cáo dài hoặc push update, có thể cần output boundary theo sự kiện/stream; vẫn phải xác định trách nhiệm rõ.

### 12.3. Một use case có thể gọi nhiều gateway và một presenter?

Có. Đặt hàng có thể gọi OrderRepository, InventoryGateway và PaymentGateway; sau đó công bố kết quả qua PlaceOrderOutputBoundary. **Số gateway không quyết định số presenter** và ngược lại. Với các side effect không thể giao dịch chung, cần bổ sung mô hình trạng thái, idempotency, outbox hoặc cơ chế bù trừ theo nghiệp vụ; presenter không giải quyết nguyên tử phân tán.

### 12.4. Gửi lệnh bất đồng bộ qua message broker

Một MessagePublisher port là outbound gateway: use case yêu cầu phát thông điệp hoặc ghi outbox theo hợp đồng ứng dụng. Presenter vẫn chỉ thông báo kết quả như **đã tiếp nhận để xử lý**, **đang chờ** hoặc **đã hoàn thành** theo thực tế. Không báo COMPLETED khi mới chỉ enqueue, nếu nghiệp vụ yêu cầu hoàn tất ở phía consumer.

Nếu message consumer là kênh nhận lệnh vào use case, consumer lại là **input adapter**. Một cùng công nghệ message broker có thể xuất hiện ở hai vai trò khác nhau tùy **hướng tương tác và trách nhiệm**.

### 12.5. Có thể kết hợp output gateway và presenter vào cùng một class không?

Về kỹ thuật có thể, nhưng cần cân nhắc **hai lý do thay đổi độc lập**:

- Vendor đổi API hoặc chính sách retry: gateway adapter phải thay đổi.
- Giao diện đổi định dạng hay mã lỗi: presenter phải thay đổi.

Gộp chúng dễ tạo class biết cả vendor SDK lẫn HTTP rendering, làm test và cấu hình khó tách. Chỉ gộp khi có lý do cụ thể, quy mô rất nhỏ và đã chấp nhận đánh đổi.

## 13. Checklist khi review thiết kế

| Câu hỏi | Dấu hiệu tốt | Dấu hiệu cần xem lại |
| --- | --- | --- |
| Use case cần dữ liệu gì từ bên ngoài? | Gateway port có tên theo năng lực nghiệp vụ | Interactor import SDK hoặc viết SQL |
| Ai định nghĩa response model? | Application định nghĩa kết quả độc lập kênh | Use case trả HttpResponse/ResponseEntity |
| Presenter quyết định điều gì? | Format, HTTP status, view model, thông báo | Presenter tính phí, kiểm tra tồn kho hoặc đặt thanh toán |
| Gateway trả gì? | Kiểu nghiệp vụ/ứng dụng và kết quả dự kiến | DTO của provider, exception/response thô |
| Hướng compile-time? | Adapter implements interface phía trong | Application import adapter cụ thể |
| Có xử lý lỗi tích hợp? | Phân biệt lỗi dự kiến và sự cố kỹ thuật | Mọi lỗi trả thành công hoặc một mã nghiệp vụ không đúng |
| Có test riêng? | Unit test interactor, presenter test, integration test gateway | Chỉ e2e test chung, khó tìm nguồn lỗi |
| Presenter giữ state? | Request-scoped hoặc thuần không state | Singleton mutable dùng chung nhiều request |
| Có nhiều kênh? | HTTP và CLI dùng cùng use case/ports | Mỗi UI tự cài lại chính sách |
| Cần side effect sau commit? | Gateway/outbox và policy trạng thái rõ ràng | Presenter gửi email hay gọi thanh toán ngầm |

### Quy trình áp dụng cho một use case mới

1. Viết mục tiêu, input và các kết quả dự kiến bằng **ngôn ngữ nghiệp vụ**.
2. Liệt kê mọi tương tác với bên ngoài: đọc dữ liệu, gọi dịch vụ, ghi trạng thái, phát thông điệp. Với từng tương tác, tạo gateway port khi cần bảo vệ ranh giới.
3. Liệt kê dữ liệu cuối mà UI/API/CLI cần thấy. Định nghĩa application response model; quyết định có cần presenter output boundary interface hay trả DTO trực tiếp.
4. Đặt interface trong application, triển khai adapter và presenter ở vòng ngoài. Composition root inject đúng implementation.
5. Kiểm tra use case không phụ thuộc HTTP, ORM, SDK, client của carrier hoặc cấu trúc storage.
6. Viết unit test với fake gateway + spy output boundary, test presenter riêng, integration test gateway thật và kiểm tra dependency rule.
7. Thử đổi vendor và đổi giao diện **độc lập**. Nếu thay một thứ buộc sửa chính sách miền vô cớ, xem lại ranh giới.

## 14. Bài tập vận dụng: thanh toán và trình bày kết quả đặt hàng

Một hệ thống nhận lệnh PlaceOrder. Để hoàn tất, hệ thống phải đọc giỏ hàng, giữ tồn kho, gửi yêu cầu thanh toán và trình bày trạng thái cho người mua.

Một thiết kế ban đầu có class OrderPresenter vừa gọi payment SDK, vừa tạo JSON response:

~~~typescript
// Thiết kế có chủ ý để phân tích.
class OrderPresenter {
  async present(order: any) {
    const payment = await paymentSdk.charge(order.total);
    return {
      status: payment.ok ? 200 : 402,
      body: { orderId: order.id }
    };
  }
}
~~~

**Yêu cầu bài tập:**

1. Chỉ ra ít nhất ba trách nhiệm bị trộn trong OrderPresenter.
2. Đề xuất PaymentGateway port để use case gọi thanh toán, và PlaceOrderOutputBoundary để presenter nhận kết quả cuối.
3. Định nghĩa application response model cho: đặt hàng thành công; thanh toán bị từ chối; thanh toán đang xử lý; trạng thái thanh toán chưa chắc chắn vì timeout.
4. Vẽ hướng phụ thuộc mã nguồn nếu dùng Stripe/PayPal SDK ở vòng ngoài và REST presenter ở adapter.
5. Giải thích vì sao payment gateway **có thể** tạo side effect không thể rollback chung với database, còn presenter không nên gây charge.
6. Đề xuất các kiểm thử dùng fake PaymentGateway, spy presenter và integration test với payment sandbox.

### Gợi ý đáp án

- PaymentGateway cung cấp **năng lực thanh toán** cho use case, nhận số tiền/định danh giao dịch và idempotency key dưới dạng hợp đồng ứng dụng; adapter triển khai bằng payment SDK.
- PlaceOrderOutputBoundary nhận **response model** như ORDER_CONFIRMED, PAYMENT_DECLINED hoặc PENDING_PAYMENT; HTTP presenter ánh xạ model đó thành JSON/status phù hợp, CLI presenter có thể hiển thị văn bản.
- Use case phối hợp chính sách đơn hàng, tồn kho và thanh toán. Khi provider timeout, không tự tuyên bố đã thất bại hoặc đã hoàn tiền; cần cơ chế tra cứu giao dịch, webhook được xác minh, idempotency và trạng thái trung gian để đối soát.
- Controller gọi use case qua input boundary. Interactor phụ thuộc PaymentGateway interface và PlaceOrderOutputBoundary interface. PaymentSdkAdapter và HttpPlaceOrderPresenter cùng **phụ thuộc mã nguồn vào** các interface phía trong.
- Unit test use case kiểm tra provider từ chối thì không phát kết quả thành công, presenter được gọi đúng kết quả, timeout không bị giả thành declined. Integration test xác nhận adapter mapping SDK và cơ chế tránh charge lặp.

## Ghi nhớ

**Output port gọi dịch vụ ngoài cung cấp dữ liệu hoặc năng lực để use case thực hiện nghiệp vụ; output boundary dành cho presenter công bố quyết định của use case để lớp ngoài trình bày.** Hai loại interface có thể cùng nằm ở application và cùng được adapter ngoài triển khai, nhưng **không có cùng trách nhiệm**. Gateway che SDK/database/broker; presenter che HTTP/CLI/view model. Phân biệt đúng luồng dữ liệu, lỗi và side effect — đồng thời giữ phụ thuộc mã nguồn hướng vào trong theo **Dependency Rule** — giúp đổi nhà cung cấp và đổi giao diện độc lập, kiểm thử riêng từng phần và bảo vệ chính sách nghiệp vụ trước thay đổi công nghệ.
