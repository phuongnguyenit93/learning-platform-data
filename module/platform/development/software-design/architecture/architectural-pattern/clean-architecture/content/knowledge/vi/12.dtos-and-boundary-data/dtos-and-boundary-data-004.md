# Không để HTTP request, ORM proxy hoặc SDK response đi vào lõi nghiệp vụ

Trong một hệ thống thương mại điện tử, một chức năng báo giá vận chuyển có thể nhận dữ liệu từ ba nguồn: **HTTP request** của khách hàng, **đối tượng đơn hàng do ORM trả về** và **response từ SDK của hãng vận chuyển**. Cả ba đều chứa thông tin cần thiết để ra quyết định, nhưng không nên đưa nguyên những đối tượng đó vào entity hoặc use case.

Lý do không chỉ là muốn mã nguồn “trông sạch”. Một `Express.Request` có thể mang header, cookie và trạng thái xác thực đặc thù framework; ORM proxy có thể tự động truy vấn khi đọc thuộc tính; SDK response có thể thay đổi schema, đơn vị tiền tệ hoặc mã trạng thái theo phiên bản nhà cung cấp. Nếu lõi nghiệp vụ phụ thuộc trực tiếp vào những cấu trúc này, việc đổi giao diện, database hay nhà vận chuyển sẽ kéo theo sửa chính sách nghiệp vụ và làm kiểm thử phải khởi động nhiều thành phần không liên quan.

Trong **Clean Architecture**, nguyên tắc quan trọng là **Dependency Rule**: những tầng chứa chính sách không biết chi tiết của tầng bên ngoài. Input adapter **chuyển request thành input DTO thuộc ứng dụng**; persistence adapter **chuyển model/proxy của ORM thành dữ liệu hoặc entity thuộc miền nghiệp vụ**; integration adapter **chuyển SDK response thành hợp đồng output port**. Chiều ngược lại, output adapter chuyển kết quả ứng dụng thành JSON, log, bản ghi hoặc kiểu dữ liệu mà công nghệ cần.

Bài thuộc chương **DTO và dữ liệu biên**. Mục tiêu là thiết kế **ranh giới dữ liệu có chủ đích**, không phải thay tên `req` thành `dto` rồi truyền nguyên cấu trúc công nghệ sang vòng trong.

Sau bài này, bạn có thể:

- Nhận diện rò rỉ phụ thuộc khi HTTP request, ORM proxy, SDK response hoặc kiểu ngoại lai xuất hiện trong entity, domain service hay use case.
- Phân biệt **transport DTO**, **application input/output DTO**, **domain entity/value object** và **adapter model**.
- Xác định điểm cần **parse, validate, chuẩn hóa, sao chép dữ liệu và đối chiếu ngữ nghĩa** trước khi vượt boundary.
- Thiết kế output port do application sở hữu, để adapter chuyển dữ liệu ORM/SDK thành kiểu độc lập công nghệ.
- Xây dựng một luồng báo giá vận chuyển với HTTP adapter, ORM reader, SDK adapter, domain policy và use case dùng chung.
- Kiểm thử từng bộ chuyển đổi, xử lý dữ liệu bên ngoài không hợp lệ, giảm lộ thông tin và phòng tránh phụ thuộc ngầm như lazy loading.

## 1. Phân biệt dữ liệu nghiệp vụ với vật chứa của công nghệ

Giả sử người dùng gửi yêu cầu tính phí vận chuyển cho đơn `ORD-42`. Hệ thống cần biết:

- Khách hàng nào đang gọi và có phải chủ đơn không.
- Đơn đang ở trạng thái nào, tổng khối lượng bao nhiêu.
- Dịch vụ vận chuyển mong muốn là thường hay nhanh, khu vực giao hàng thuộc nhóm nào.
- Hãng vận chuyển báo phí bao nhiêu VND và báo giá có hiệu lực đến lúc nào.
- Phí có vượt mức tối đa mà cửa hàng chấp nhận không.

Đó là **thông tin và quyết định có ý nghĩa nghiệp vụ**. Hệ thống **không cần** đưa vào use case:

- Phương thức `req.getHeader()`, cookie, đối tượng `res` hoặc middleware của web framework.
- `Prisma.ModelGetPayload`, `Sequelize.Model`, lazy relation, entity manager hoặc transaction session.
- `AxiosResponse`, SDK request ID, raw vendor status code, TLS headers hoặc đối tượng retry của SDK.

Một boundary tốt tách **ý nghĩa** khỏi **cách dữ liệu được chuyên chở**.

### 1.1. Ví dụ rò rỉ công nghệ

~~~ts
// Thiết kế kém: use case phụ thuộc cả ba thế giới bên ngoài.
class QuoteOrderShipping {
  async execute(
    request: Express.Request,
    order: OrmOrderProxy,
    vendorResponse: CarrierSdkQuoteResponse,
  ) {
    const customerId = request.user.id;
    const weight = order.items.reduce(
      (total, item) => total + item.weightGrams,
      0,
    ); // Có thể kích hoạt lazy query ngoài ý muốn.

    const fee = Number(vendorResponse.data.price.amount);
    return { customerId, weight, fee };
  }
}
~~~

Rủi ro:

1. Đổi HTTP framework buộc sửa chữ ký use case.
2. Unit test phải dựng request và ORM proxy giả, dù chỉ muốn kiểm thử quy tắc phí.
3. Đọc `order.items` có thể gọi database ngầm, thậm chí lỗi nếu session đã đóng.
4. `Number(...)` có thể mất độ chính xác nếu số tiền lớn hoặc chuỗi có định dạng lạ.
5. SDK có thể báo USD nhưng đoạn mã coi số tiền là VND.
6. Use case đang biết cấu trúc response của nhà cung cấp, nên đổi SDK kéo theo sửa lõi.

**Dùng TypeScript type alias không làm mất rò rỉ** nếu interface được khai báo ở application nhưng vẫn có trường `request: Express.Request` hoặc `response: CarrierSdkQuoteResponse`.

### 1.2. Kiến trúc mong muốn

~~~mermaid
flowchart TB
    subgraph OUT["Vòng ngoài: framework, ORM và SDK"]
      HTTP["HTTP Request / Auth Middleware"]
      ORM["ORM Row / Proxy"]
      SDK["Carrier SDK Response"]
      PRES["HTTP Presenter"]
    end
    subgraph ADAPTERS["Interface Adapters"]
      INPUT["HTTP Input Mapper"]
      ORDERMAP["ORM Snapshot Mapper"]
      CARRIERMAP["Carrier Anti-Corruption Mapper"]
    end
    subgraph APP["Application"]
      IB["QuoteOrderShipping Input Boundary"]
      UC["QuoteOrderShipping Interactor"]
      OP1["OrderQuoteReader Port"]
      OP2["CarrierQuoteProvider Port"]
    end
    subgraph DOM["Domain"]
      POLICY["ShippingQuotePolicy"]
      VO["MoneyVnd / Shipping Facts"]
    end

    HTTP --> INPUT
    INPUT --> IB
    UC -. "implements" .-> IB
    UC --> OP1
    UC --> OP2
    UC --> POLICY
    POLICY --> VO
    ORDERMAP -. "implements" .-> OP1
    CARRIERMAP -. "implements" .-> OP2
    ORM --> ORDERMAP
    SDK --> CARRIERMAP
    UC -. "Kết quả use case" .-> PRES
~~~

Sơ đồ minh họa **luồng tương tác** và quan hệ hiện thực port, không coi mọi mũi tên là chiều import. Ở góc nhìn dependency, adapter import type/port của application; domain và application **không import** kiểu của ORM/SDK. Luồng gọi thực tế từ use case qua output port sẽ được một adapter cụ thể đáp ứng.

## 2. Bốn loại dữ liệu ở bốn ranh giới khác nhau

| Loại dữ liệu | Mục đích | Chủ sở hữu thường gặp | Không nên mang theo |
| --- | --- | --- | --- |
| **Transport DTO** | Diễn đạt JSON, query param, message hoặc CLI args. | HTTP/queue/CLI adapter, API schema. | Quyết định miền nghiệp vụ hoặc quyền tự khai được tin vô điều kiện. |
| **Application input DTO** | Diễn đạt yêu cầu của một use case, độc lập kênh gọi. | Application/input boundary. | `Request`, `Response`, cookie, SDK context, ORM handle. |
| **Domain entity/value object** | Giữ danh tính, bất biến và phép toán/chính sách nghiệp vụ. | Domain. | JSON serialization concern, SQL session, HTTP status. |
| **Application output DTO** | Diễn đạt kết quả hoặc lỗi của use case bằng ngôn ngữ ổn định. | Application/output boundary. | ORM entity/proxy, raw SDK reply, HTTP response object. |
| **Adapter model** | Diễn đạt hàng SQL, ORM row, vendor API model, queue payload. | Infrastructure/integration adapter. | Không đi nguyên trạng vào application/domain. |

**DTO (Data Transfer Object)** không đồng nghĩa entity hay value object. DTO chủ yếu mang dữ liệu qua ranh giới; nó thường không chứa hành vi nghiệp vụ phức tạp. Entity/value object bảo vệ quy tắc và có thể tạo ra hoặc được xây từ một số dữ liệu có cấu trúc tương tự, nhưng **không được bỏ qua invariant chỉ vì DTO đã có đúng các field**.

### 2.1. Không nhất thiết có một class cho mỗi DTO

TypeScript có thể biểu diễn DTO bằng `type` hoặc `interface` chỉ đọc:

~~~ts
type CreateOrderInput = Readonly<{
  customerId: string;
  items: readonly { sku: string; quantity: number }[];
}>;
~~~

Không cần `new CreateOrderInputDto(...)` nếu class không mang quy tắc hay lợi ích rõ ràng. Quan trọng là **type thuộc sở hữu vòng trong**, **không chứa kiểu công nghệ** và **adapter có bước chuyển đổi thực sự**.

### 2.2. Dữ liệu có cùng hình dạng vẫn có thể khác ngữ nghĩa

Hai object đều có `amount: number` nhưng một cái là VND, cái kia là USD. Hai object đều có `expiresAt: number` nhưng một cái tính bằng **giây**, cái kia tính bằng **mili-giây**. Hai mã trạng thái `"SUCCESS"` có thể tương ứng với **được chấp nhận xử lý**, không phải **đã hoàn thành**.

Boundary phải mô tả **đơn vị, trạng thái, thời điểm, độ tin cậy và bảo đảm**, chứ không chỉ chuyển tên thuộc tính.

## 3. HTTP request phải dừng ở input adapter

`Express.Request`, `FastifyRequest` hoặc đối tượng request của framework được thiết kế cho giao thức HTTP. Chúng thường chứa header, IP, cookie, trạng thái middleware, stream và có thể cả thông tin nhạy cảm.

Một use case không nên nhận `req` chỉ để lấy `params.id` và `body.service`. Nếu làm vậy, CLI hoặc background worker sẽ phải dựng request giả hoặc gọi HTTP endpoint để thực hiện cùng mục tiêu.

### 3.1. Cấu trúc của input boundary

~~~ts
// application/quote-shipping-contract.ts
import type {
  DeliveryService, DeliveryZone,
} from "../domain/shipping-types";

export type VerifiedCustomer = Readonly<{
  customerId: string;
}>;

export type QuoteOrderShippingInput = Readonly<{
  orderId: string;
  actor: VerifiedCustomer;
  service: DeliveryService;
  zone: DeliveryZone;
}>;

export type QuoteOrderShippingResult =
  | Readonly<{
      ok: true;
      orderId: string;
      service: DeliveryService;
      feeVnd: string;
      validUntilEpochMs: number;
    }>
  | Readonly<{
      ok: false;
      code:
        | "INVALID_INPUT"
        | "NOT_FOUND"
        | "NOT_QUOTABLE"
        | "OFFER_EXPIRED"
        | "FEE_TOO_HIGH"
        | "CARRIER_UNAVAILABLE";
    }>;

export interface QuoteOrderShippingInputBoundary {
  execute(input: QuoteOrderShippingInput):
    Promise<QuoteOrderShippingResult>;
}
~~~

Hợp đồng này không biết route, HTTP method, bearer token hoặc response header. `VerifiedCustomer` có tên cho biết thông tin danh tính phải đến từ **kết quả xác thực đáng tin cậy**, không phải một trường `customerId` do client tự khai.

### 3.2. Ba tầng kiểm tra không thể hoán đổi tùy tiện

| Nơi kiểm tra | Ví dụ | Trách nhiệm |
| --- | --- | --- |
| **Transport/input adapter** | Body phải là JSON object; `service` thuộc enum được hỗ trợ; payload không vượt giới hạn; token hợp lệ. | Chống dữ liệu sai định dạng, xác thực nguồn và chuyển giao thức. |
| **Application/use case** | Người gọi phải là chủ đơn; đơn tồn tại; đủ điều kiện thực hiện mục tiêu. | Authorization cấp đối tượng và quy trình ứng dụng. |
| **Domain** | Đơn đã chốt không thể báo giá theo chính sách này; phí không được vượt hạn mức; báo giá chưa hết hiệu lực. | Bất biến và quyết định nghiệp vụ. |

Kiểm tra ở adapter cho thông báo lỗi sớm **không thay thế** các điều kiện thiết yếu trong application/domain. Nếu một tác vụ nền gọi trực tiếp use case, nó vẫn phải được bảo vệ khỏi ID rỗng, actor không hợp lệ và trạng thái đơn không được báo giá.

### 3.3. DTO phải được xây bằng chọn lọc, không phải đổ nguyên request

Sai:

~~~ts
// Rò rỉ quá nhiều dữ liệu và quyền.
await quoteOrderShipping.execute(req as unknown as QuoteOrderShippingInput);
~~~

Đúng hơn:

~~~ts
await quoteOrderShipping.execute({
  orderId: req.params.orderId,
  actor: { customerId: req.auth.customerId },
  service: parsedBody.service,
  zone: parsedBody.zone,
});
~~~

Khi một request chứa cookie, session, token, header hoặc trường do người gọi tự thêm, phép **ánh xạ tường minh theo allowlist** giúp không vô tình chuyển chúng vào lõi. `Readonly` trong TypeScript chỉ giúp hạn chế gán thuộc tính lúc biên dịch, không biến dữ liệu từ request thành đáng tin cậy tại runtime.

## 4. ORM proxy không phải entity nghiệp vụ

ORM cung cấp các tiện ích phục vụ persistence: tracking thay đổi, lazy loading, quan hệ, transaction, session, proxy hoặc model có getter động. Một object do ORM trả về **có thể mang dữ liệu của entity nghiệp vụ**, nhưng không vì thế mà trở thành entity của Clean Architecture.

Không phải ORM nào cũng sử dụng proxy hoặc lazy loading; nhiều query trả object thuần. Dù vậy, **type hoặc vòng đời của dữ liệu ORM vẫn là chi tiết persistence**, không nên xuất hiện trong hợp đồng use case/domain.

### 4.1. Những phụ thuộc ngầm dễ bị bỏ sót

| Kiểu rò rỉ | Rủi ro |
| --- | --- |
| Use case nhận `Prisma.OrderGetPayload<...>` hoặc `Sequelize.Model`. | Đổi ORM hoặc schema persistence buộc sửa use case. |
| Entity domain giữ reference tới proxy ORM. | Hành vi miền có thể kích hoạt I/O, khó test thuần. |
| Truy cập `order.lines` sau khi session đóng. | Lazy loading có thể lỗi lúc chạy hoặc tự truy vấn không kiểm soát. |
| Gọi `JSON.stringify(model)` hoặc `{ ...model }`. | Có thể lộ trường nhạy cảm, gọi getter hoặc không tạo snapshot đủ độc lập. |
| Truyền ORM transaction qua input DTO. | Use case phụ thuộc trực tiếp vòng đời và API của database. |
| Trả ORM model cho controller. | API có thể lộ column nội bộ khi schema thay đổi. |

### 4.2. Chọn projection thích hợp và ánh xạ khi session còn hiệu lực

Nếu use case chỉ cần `id`, `customerId`, `status` và `weightGrams`, hãy yêu cầu adapter lấy đúng các trường đó và tạo object **mới, thuần, không có hành vi proxy**.

~~~ts
// Infrastructure-only, ví dụ với cú pháp select của ORM giả định.
const row = await orm.order.findUnique({
  where: { id: requestedId },
  select: {
    id: true,
    customer_id: true,
    status: true,
    weight_grams: true,
  },
});

// Tạo snapshot tường minh; không return nguyên row.
const snapshot = {
  id: row.id,
  customerId: row.customer_id,
  status: row.status,
  weightGrams: row.weight_grams,
};
~~~

Đoạn trên chỉ minh họa **chiến lược chọn trường**; bản mapper hoàn chỉnh cần kiểm tra row khác null, dữ liệu hợp lệ, ngữ nghĩa của status và độ chính xác của số. Nếu ORM có lazy fields, mọi dữ liệu cần thiết nên được lấy trước khi transaction/session kết thúc. **Không dùng `JSON.parse(JSON.stringify(proxy))` như giải pháp phổ quát**: dữ liệu `bigint`, `Date`, circular reference và getter có tác dụng phụ đều có thể gây lỗi hoặc làm thay đổi ý nghĩa.

### 4.3. Domain có thể dùng snapshot hoặc rehydrated entity

Một use case **chỉ đọc để báo giá** có thể cần một snapshot thuần. Một use case **chuyển trạng thái đơn** thường cần entity/aggregate được khôi phục với bất biến.

Lựa chọn không do ORM quyết định. Output port trả đúng dữ liệu mà use case cần, trong kiểu do application/domain sở hữu. Persistence adapter chịu trách nhiệm chuyển dữ liệu thành đối tượng đó và phát hiện dữ liệu lưu trữ không hợp lệ.

## 5. SDK response phải được dịch qua anti-corruption layer

SDK của bên thứ ba có quyền thay đổi phiên bản, cách đặt tên trường, đơn vị và mã trạng thái. Nếu domain đọc trực tiếp `vendorReply.data.rate.amount`, nhà cung cấp thực tế đang quyết định API của lõi nghiệp vụ.

**Anti-corruption layer (ACL)** là lớp chuyển đổi và cách ly ngôn ngữ của hệ thống ngoài khỏi mô hình của chúng ta. Trong ví dụ báo giá, nó được hiện thực bởi adapter của `CarrierQuoteProvider`.

### 5.1. Những khác biệt dễ tạo lỗi nghiệp vụ

| Dữ liệu SDK | Cần chuyển thành | Câu hỏi phải trả lời |
| --- | --- | --- |
| `"EXP"` hoặc `"STD"` | `"EXPRESS"` hoặc `"STANDARD"` | Mapping có đầy đủ không, có mã chưa hỗ trợ không? |
| `"32000"` và `"VND"` | `32000n` VND | Đây là đơn vị VND nguyên hay số đơn vị nhỏ khác? |
| `expires_at_epoch_seconds` | `validUntilEpochMs` | Phải nhân 1.000, có vượt miền số an toàn không? |
| `status: "quoted"` | Offer đã được báo giá | Nó có nghĩa báo giá tạm thời, không phải đã mua vận đơn. |
| `status: "unavailable"` | Lỗi tạm thời hoặc không cung cấp dịch vụ | Client nên retry hay chọn nhà vận chuyển khác? |
| Header, request ID, debug metadata | Log/trace ở adapter | Thông tin nào có thể log, thông tin nào là PII? |

Không được mặc định `currency` là VND nếu vendor trả USD; không được tự đổi mã lạ thành STANDARD, hay quy mọi `null` thành phí 0. **Fail closed** đối với dữ liệu bên ngoài thiếu hoặc mâu thuẫn là lựa chọn an toàn khi liên quan đến giá tiền và quyết định giao dịch.

### 5.2. Dữ liệu SDK vẫn là đầu vào không đáng tin theo nghĩa kỹ thuật

“Đến từ SDK chính thức” không bảo đảm response luôn đúng hợp đồng: có thể gặp bản API cũ, cấu hình sai, lỗi parsing, dữ liệu hết hạn hoặc mạng bị gián đoạn. Adapter nên:

1. Phân biệt **lỗi kết nối/tạm không phục vụ** với **response sai schema**.
2. Kiểm tra kiểu dữ liệu và đơn vị ở runtime.
3. Chuyển mã bên ngoài sang enum nội bộ bằng bảng mapping có kiểm soát.
4. Trả object mới theo **port thuộc application**, không giữ tham chiếu raw response.
5. Giữ request ID/tracing trong log hạ tầng nếu cần, không bắt domain hiểu metadata của vendor.

## 6. Bài toán xuyên suốt: báo giá vận chuyển cho đơn nháp

Các quy tắc sau là **giả định giảng dạy**, không phải quy định chung của hãng vận chuyển:

1. Chỉ chủ đơn đã xác thực được xin báo giá vận chuyển của đơn mình.
2. Chỉ đơn `DRAFT` được báo giá trong luồng này; đơn đã chốt hoặc bị hủy không được tính lại bằng use case này.
3. Đơn phải có tổng khối lượng nguyên dương tính bằng **gram**.
4. Dịch vụ `STANDARD`/`EXPRESS` và khu vực `URBAN`/`REMOTE` được hệ thống hỗ trợ.
5. SDK báo phí dưới dạng chuỗi số nguyên VND và thời gian hiệu lực theo **Unix seconds**.
6. Chính sách cửa hàng từ chối báo giá có phí **lớn hơn 150.000 VND**; không tự ý sửa phí SDK về bằng hạn mức.
7. Báo giá phải **còn hiệu lực tại thời điểm đánh giá**: `validUntilEpochMs > nowEpochMs`.
8. Đây là **báo giá tạm thời**, không phải giao dịch mua vận đơn hay cam kết đã chốt phí trên đơn.

### 6.1. Hợp đồng dữ liệu tại từng ranh giới

| Ranh giới | Chỉ nhận/trả | Không nhận/trả |
| --- | --- | --- |
| HTTP → application | ID đơn, actor đã xác thực, dịch vụ, vùng giao theo enum nội bộ. | `Request`, headers, cookie, field quyền tự khai. |
| Order reader → application | Snapshot đơn: ID, chủ đơn, trạng thái, khối lượng gram. | ORM proxy, transaction, lazy relation. |
| Carrier adapter → application | Offer: mã dịch vụ nội bộ, số tiền VND `bigint`, thời điểm hết hiệu lực epoch ms. | Raw SDK status, header, price string, object theo phiên bản vendor. |
| Application → domain | Các value/facts đã chuẩn hóa; current time lấy qua port. | Axios response, DB record, `Date` từ framework. |
| Application → HTTP | Success/typed error và dữ liệu giá dưới dạng chuỗi số nguyên. | Domain entity, proxy ORM, raw SDK response. |

### 6.2. Tại sao dùng tiền nguyên và thời gian nhất quán?

JavaScript `number` không biểu diễn chính xác mọi số nguyên lớn và mọi số thập phân. Ví dụ tiền VND dùng `bigint` trong miền, còn HTTP output dùng **chuỗi chữ số** để JSON không mất độ chính xác. Nếu một hệ thống dùng VND với phần lẻ hoặc nhiều ngoại tệ, cần Money Value Object/decimal representation khác phù hợp với miền thật.

Unix time có hai quy ước phổ biến: **seconds** và **milliseconds**. Lẫn lộn hai đơn vị có thể làm một báo giá được xem là còn hạn trong thời gian sai lệch nghiêm trọng. Adapter đổi seconds sang milliseconds, sau đó domain chỉ thao tác một đơn vị đã thống nhất.

## 7. Domain sở hữu phép kiểm tra chính sách, không sở hữu SDK

Một policy thuần có thể dùng các kiểu dữ liệu nhỏ và hợp đồng rõ. Các kiểu sau do **domain** sở hữu, hoàn toàn không import framework:

~~~ts
// domain/shipping-types.ts
export type DeliveryService = "STANDARD" | "EXPRESS";
export type DeliveryZone = "URBAN" | "REMOTE";
export type OrderStatus = "DRAFT" | "PLACED" | "CANCELLED";

export type ShippingOrderFacts = Readonly<{
  status: OrderStatus;
  weightGrams: number;
}>;

export type CarrierOffer = Readonly<{
  service: DeliveryService;
  feeVnd: bigint;
  validUntilEpochMs: number;
}>;

export class InvalidShippingData extends Error {}
export class OrderNotQuotable extends Error {}
export class OfferExpired extends Error {}
export class FeeAboveLimit extends Error {}
~~~

Value Object tiền:

~~~ts
// domain/money-vnd.ts
export class MoneyVnd {
  private constructor(private readonly value: bigint) {
    Object.freeze(this);
  }

  static of(value: bigint): MoneyVnd {
    if (typeof value !== "bigint" || value < 0n) {
      throw new Error("Tiền VND phải là bigint không âm");
    }
    return new MoneyVnd(value);
  }

  greaterThan(other: MoneyVnd): boolean {
    return this.value > other.value;
  }

  toVndString(): string {
    return this.value.toString();
  }
}
~~~

Domain policy:

~~~ts
// domain/shipping-quote-policy.ts
import { MoneyVnd } from "./money-vnd";
import type {
  CarrierOffer, DeliveryService, ShippingOrderFacts,
} from "./shipping-types";
import {
  InvalidShippingData, OrderNotQuotable,
  OfferExpired, FeeAboveLimit,
} from "./shipping-types";

export class ShippingQuotePolicy {
  private readonly maxFee = MoneyVnd.of(150_000n);

  evaluate(
    order: ShippingOrderFacts,
    offer: CarrierOffer,
    requestedService: DeliveryService,
    nowEpochMs: number,
  ): MoneyVnd {
    if (!Number.isSafeInteger(order.weightGrams) ||
        order.weightGrams <= 0 ||
        !Number.isSafeInteger(nowEpochMs) ||
        nowEpochMs < 0 ||
        !Number.isSafeInteger(offer.validUntilEpochMs) ||
        offer.validUntilEpochMs < 0 ||
        offer.service !== requestedService) {
      throw new InvalidShippingData("Dữ liệu báo giá không nhất quán");
    }
    if (order.status !== "DRAFT") throw new OrderNotQuotable();
    if (offer.validUntilEpochMs <= nowEpochMs) throw new OfferExpired();

    const fee = MoneyVnd.of(offer.feeVnd);
    if (fee.greaterThan(this.maxFee)) throw new FeeAboveLimit();
    return fee;
  }
}
~~~

`ShippingQuotePolicy` **không biết** SDK dùng mã `"EXP"`, số tiền là chuỗi hoặc thời gian theo giây. Nó nhận một `CarrierOffer` có ngữ nghĩa nội bộ và chỉ quyết định quy tắc thuộc cửa hàng: trạng thái đơn, hạn hiệu lực, dịch vụ khớp nhau và phí tối đa.

Nếu adapter chuyển nhầm `"32.000"` thành 32 VND hoặc giữ thời gian bằng giây, vấn đề phát sinh từ **bộ mapper tại boundary**; domain policy không thể đoán lại format gốc. Vì vậy mapper có hợp đồng và test riêng.

## 8. Application định nghĩa input boundary và output ports

Application cần hai khả năng từ bên ngoài: đọc thông tin đơn và hỏi nhà vận chuyển. Cả hai được diễn đạt bằng interface thuộc vòng trong, **không rò rỉ kiểu ORM hoặc SDK**.

~~~ts
// application/quote-shipping-ports.ts
import type {
  CarrierOffer, DeliveryService, DeliveryZone,
  ShippingOrderFacts,
} from "../domain/shipping-types";

export type OrderQuoteSnapshot = ShippingOrderFacts & Readonly<{
  id: string;
  customerId: string;
}>;

export interface OrderQuoteReader {
  findForQuote(id: string): Promise<OrderQuoteSnapshot | null>;
}

export type CarrierQuoteRequest = Readonly<{
  weightGrams: number;
  service: DeliveryService;
  zone: DeliveryZone;
}>;

export interface CarrierQuoteProvider {
  quote(request: CarrierQuoteRequest): Promise<CarrierOffer>;
}

export interface Clock {
  nowEpochMs(): number;
}

// Lỗi hợp đồng do adapter dịch sang loại riêng của ứng dụng.
export class CarrierUnavailable extends Error {}
export class InvalidCarrierResponse extends Error {}
export class CorruptOrderRecord extends Error {}
~~~

Các port có tên theo **capability mà use case cần**. Không phải sao chép từng phương thức của ORM hay SDK. Ví dụ `CarrierQuoteProvider.quote()` không trả `CarrierSdk.QuoteResponse`; `OrderQuoteReader.findForQuote()` không trả model có `save()` hoặc `reload()`.

**Một điểm có chủ đích:** `Clock` có thể được chia sẻ bởi nhiều use case nếu cùng hiểu `nowEpochMs()` là thời điểm tuyệt đối đáng tin. Mỗi output port khác có thể có một hoặc nhiều implementation: SQL, in-memory fake, hoặc SDK của nhà vận chuyển khác.

### 8.1. Use case điều phối, không tự phân tích raw response

~~~ts
// application/quote-order-shipping.ts
import {
  InvalidShippingData, OrderNotQuotable,
  OfferExpired, FeeAboveLimit,
} from "../domain/shipping-types";
import { ShippingQuotePolicy } from "../domain/shipping-quote-policy";
import type {
  QuoteOrderShippingInput, QuoteOrderShippingResult,
  QuoteOrderShippingInputBoundary,
} from "./quote-shipping-contract";
import type {
  OrderQuoteReader, CarrierQuoteProvider, Clock,
} from "./quote-shipping-ports";
import { CarrierUnavailable } from "./quote-shipping-ports";

export class QuoteOrderShipping
  implements QuoteOrderShippingInputBoundary {

  constructor(
    private readonly orders: OrderQuoteReader,
    private readonly carriers: CarrierQuoteProvider,
    private readonly clock: Clock,
    private readonly policy: ShippingQuotePolicy,
  ) {}

  async execute(
    input: QuoteOrderShippingInput,
  ): Promise<QuoteOrderShippingResult> {
    if (!input ||
        typeof input.orderId !== "string" || !input.orderId.trim() ||
        typeof input.actor?.customerId !== "string" ||
        !input.actor.customerId.trim() ||
        (input.service !== "STANDARD" && input.service !== "EXPRESS") ||
        (input.zone !== "URBAN" && input.zone !== "REMOTE")) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    const order = await this.orders.findForQuote(input.orderId);
    // Không tiết lộ đơn tồn tại nếu thuộc khách khác.
    if (order === null || order.customerId !== input.actor.customerId) {
      return { ok: false, code: "NOT_FOUND" };
    }
    if (order.status !== "DRAFT") {
      return { ok: false, code: "NOT_QUOTABLE" };
    }

    let offer;
    try {
      offer = await this.carriers.quote({
        weightGrams: order.weightGrams,
        service: input.service,
        zone: input.zone,
      });
    } catch (error) {
      if (error instanceof CarrierUnavailable) {
        return { ok: false, code: "CARRIER_UNAVAILABLE" };
      }
      // Response SDK sai hợp đồng là lỗi tích hợp, cần được quan sát.
      throw error;
    }

    const now = this.clock.nowEpochMs();
    try {
      const fee = this.policy.evaluate(order, offer, input.service, now);
      return {
        ok: true,
        orderId: order.id,
        service: offer.service,
        feeVnd: fee.toVndString(),
        validUntilEpochMs: offer.validUntilEpochMs,
      };
    } catch (error) {
      if (error instanceof OrderNotQuotable) {
        return { ok: false, code: "NOT_QUOTABLE" };
      }
      if (error instanceof OfferExpired) {
        return { ok: false, code: "OFFER_EXPIRED" };
      }
      if (error instanceof FeeAboveLimit) {
        return { ok: false, code: "FEE_TOO_HIGH" };
      }
      // InvalidShippingData => lỗi dữ liệu nội bộ/adapter, không phải
      // người dùng nhập sai. Đẩy lên xử lý vận hành.
      throw error;
    }
  }
}
~~~

Use case chỉ biết **ý định**: đọc đơn, kiểm tra chủ sở hữu, xin báo giá, áp dụng chính sách và trả kết quả. Nó không quan tâm ORM có lazy loading, SDK dùng field `amount_vnd` hay HTTP route tên gì.

Nếu ORM trả dữ liệu hỏng, adapter nên báo lỗi `CorruptOrderRecord`; nếu SDK thay schema, adapter báo `InvalidCarrierResponse`. **Không biến mọi lỗi hạ tầng thành `INVALID_INPUT` hoặc `NOT_FOUND`**, vì như vậy che giấu sự cố và làm người dùng hiểu sai nguyên nhân.

### 8.2. DTO output không làm lộ entity

Kết quả thành công có `feeVnd: string` và `validUntilEpochMs: number`, phù hợp serialize JSON. Không trả `MoneyVnd` trực tiếp cho HTTP adapter bằng `JSON.stringify(domainObject)` nếu hợp đồng public chưa xác định cách serialize. Không trả `CarrierOffer` có thể chứa thêm nội dung không dùng của nhà cung cấp.

Mặc dù output DTO có dạng gần giống response HTTP, nó **không chứa status code, header, cookie hoặc framework response**. REST, GraphQL, CLI và test có thể xử lý cùng kết quả theo cách riêng.

## 9. HTTP input adapter: parse và map có chủ đích

Ví dụ sử dụng một router kiểu Express. `req.auth.customerId` giả định do middleware xác thực thiết lập sau khi kiểm tra session/token; nếu không xác thực, route phải từ chối trước khi gọi use case.

~~~ts
// infrastructure/http/quote-order-shipping-route.ts (mã minh họa)
import type {
  DeliveryService, DeliveryZone,
} from "../../domain/shipping-types";
import type {
  QuoteOrderShippingInputBoundary,
} from "../../application/quote-shipping-contract";

function isService(value: unknown): value is DeliveryService {
  return value === "STANDARD" || value === "EXPRESS";
}

function isZone(value: unknown): value is DeliveryZone {
  return value === "URBAN" || value === "REMOTE";
}

export function registerShippingQuoteRoute(
  router: Router,
  useCase: QuoteOrderShippingInputBoundary,
): void {
  router.post(
    "/orders/:orderId/shipping-quote",
    requireAuthenticatedCustomer,
    async (req, res, next) => {
      try {
        const rawBody: unknown = req.body;
        if (!rawBody || typeof rawBody !== "object" ||
            Array.isArray(rawBody)) {
          res.status(400).json({ code: "INVALID_INPUT" });
          return;
        }
        const body = rawBody as Record<string, unknown>;
        if (!isService(body.service) || !isZone(body.zone)) {
          res.status(400).json({ code: "INVALID_INPUT" });
          return;
        }

        const result = await useCase.execute({
          orderId: req.params.orderId,
          actor: { customerId: req.auth.customerId },
          service: body.service,
          zone: body.zone,
        });

        if (result.ok) {
          res.status(200).json({
            orderId: result.orderId,
            service: result.service,
            feeVnd: result.feeVnd,
            validUntilEpochMs: result.validUntilEpochMs,
          });
          return;
        }

        const statusByCode = {
          INVALID_INPUT: 400,
          NOT_FOUND: 404,
          NOT_QUOTABLE: 409,
          OFFER_EXPIRED: 409,
          FEE_TOO_HIGH: 422,
          CARRIER_UNAVAILABLE: 503,
        } as const;
        res.status(statusByCode[result.code])
          .json({ code: result.code });
      } catch (error) {
        next(error); // Lỗi adapter/hạ tầng đến error middleware.
      }
    },
  );
}
~~~

`Router`, `requireAuthenticatedCustomer` và `req.auth` là thành phần minh họa thuộc HTTP adapter, không phải API chuẩn áp dụng cho mọi framework. Error middleware có thể ánh xạ `InvalidCarrierResponse` thành lỗi gateway (ví dụ `502`) kèm logging/alert; không đưa stack trace hay raw SDK reply về cho client.

**Điều cần thấy:** controller không biết cách tính giới hạn 150.000 VND. Nó chỉ parse transport, ánh xạ danh tính tin cậy, gọi boundary và chuyển kết quả thành HTTP response.

### 9.1. TypeScript không phải runtime validator

Ngay cả khi request được ép kiểu:

~~~ts
const input = req.body as QuoteOrderShippingInput;
~~~

thì client vẫn có thể gửi `service: "OVERNIGHT"`, `zone: null` hoặc một object chứa getter độc hại. Type assertion không thực hiện kiểm tra runtime. Dùng schema validator ở input adapter hoặc type guard như trên cho hình dạng cần thiết; use case vẫn bảo vệ các điều kiện thiết yếu trước khi tác động lên domain.

### 9.2. Không chuyển dữ liệu nhạy cảm không cần thiết

Use case báo giá chỉ cần `customerId` đáng tin, không cần access token, email, số điện thoại, địa chỉ đầy đủ hay cookies. Dữ liệu ít hơn giúp hạn chế lộ thông tin trong log/test và giảm coupling với hệ thống xác thực.

## 10. ORM output adapter: trả snapshot thuần thay vì proxy

`OrderQuoteReader` chỉ yêu cầu một snapshot nhỏ. Một adapter SQL/ORM có thể triển khai nó như sau:

~~~ts
// infrastructure/orm/orm-order-quote-reader.ts (mã minh họa)
import type {
  OrderQuoteReader, OrderQuoteSnapshot,
} from "../../application/quote-shipping-ports";
import type { OrderStatus } from "../../domain/shipping-types";
import { CorruptOrderRecord } from
  "../../application/quote-shipping-ports";

type OrderRow = Readonly<{
  id: unknown;
  customer_id: unknown;
  status: unknown;
  weight_grams: unknown;
}>;

interface OrderOrmClient {
  order: {
    findUnique(args: {
      where: { id: string };
      select: {
        id: true;
        customer_id: true;
        status: true;
        weight_grams: true;
      };
    }): Promise<OrderRow | null>;
  };
}

function isOrderStatus(value: unknown): value is OrderStatus {
  return value === "DRAFT" ||
         value === "PLACED" ||
         value === "CANCELLED";
}

export class OrmOrderQuoteReader implements OrderQuoteReader {
  constructor(private readonly orm: OrderOrmClient) {}

  async findForQuote(id: string): Promise<OrderQuoteSnapshot | null> {
    const row = await this.orm.order.findUnique({
      where: { id },
      select: {
        id: true,
        customer_id: true,
        status: true,
        weight_grams: true,
      },
    });
    if (row === null) return null;

    // Đọc scalar khi query/session còn hợp lệ; không giữ proxy.
    const idValue = row.id;
    const owner = row.customer_id;
    const status = row.status;
    const weight = row.weight_grams;

    if (typeof idValue !== "string" || !idValue.trim() ||
        typeof owner !== "string" || !owner.trim() ||
        !isOrderStatus(status) ||
        typeof weight !== "number" ||
        !Number.isSafeInteger(weight) || weight <= 0) {
      throw new CorruptOrderRecord("Bản ghi đơn không hợp lệ");
    }

    return Object.freeze({
      id: idValue,
      customerId: owner,
      status,
      weightGrams: weight,
    });
  }
}
~~~

Mẫu này giả định `weight_grams` là số nguyên an toàn ở ORM. Nếu database trả decimal hoặc `bigint`, adapter phải chuyển đúng kiểu và kiểm tra giá trị; không tự `Number(...)` nếu có thể mất chính xác. SQL query cũng có thể tính tổng khối lượng từ các dòng đơn thay vì lưu một cột tổng — đó là **chi tiết của adapter**, miễn giá trị trả về giữ đúng hợp đồng.

**Không return `row`, không spread `{...row}` và không truyền lazy collection qua port.** Vì bản kết quả chỉ chứa string và number nguyên thủy đã được kiểm tra, code ở application có thể dùng nó sau khi connection/session của ORM đã kết thúc mà không kéo theo truy vấn ẩn.

### 10.1. Entity hydration có quy tắc khác snapshot đọc

Nếu use case cần thay đổi trạng thái đơn, mapper có thể xây `Order.restore(snapshot)` hoặc một factory của domain và kiểm tra invariant. Không phải mọi trường ORM đều trở thành property công khai của entity. Những dữ liệu như `created_by_admin_id`, `row_version` hoặc `deleted_at` có thể cần ý nghĩa rõ trong hợp đồng, nhưng không được đưa vào chỉ vì chúng tồn tại trong bảng.

### 10.2. Lỗi dữ liệu không hợp lệ không đồng nghĩa không tìm thấy

`row === null` nghĩa là không tìm thấy đơn. Ngược lại, row có `weight_grams = -1` hay status lạ nghĩa là **dữ liệu hoặc mapping bị sai**. Adapter cần báo lỗi có tên, logging phù hợp và cơ chế sửa dữ liệu, không trả `null` để use case âm thầm coi như đơn chưa tồn tại.

## 11. SDK output adapter: dịch schema và đơn vị của nhà cung cấp

Giả sử một SDK vận chuyển trả response có hình dạng như sau (đây là **schema giả định để minh họa**, không phải API của hãng cụ thể):

~~~json
{
  "status": "quoted",
  "service_code": "EXP",
  "price": {
    "amount_vnd": "32000",
    "currency": "VND"
  },
  "valid_until_epoch_seconds": 1890000000,
  "request_id": "vendor-trace-123"
}
~~~

Application không cần `request_id`; domain không cần biết `"EXP"` hay field `amount_vnd`. Adapter chuyển thành:

~~~ts
{
  service: "EXPRESS",
  feeVnd: 32000n,
  validUntilEpochMs: 1890000000000
}
~~~

### 11.1. Hiện thực anti-corruption mapper

~~~ts
// infrastructure/carrier/carrier-quote-adapter.ts
import type {
  CarrierQuoteProvider, CarrierQuoteRequest,
} from "../../application/quote-shipping-ports";
import {
  CarrierUnavailable, InvalidCarrierResponse,
} from "../../application/quote-shipping-ports";
import type { CarrierOffer } from "../../domain/shipping-types";

interface CarrierSdk {
  requestQuote(input: {
    service_code: "STD" | "EXP";
    zone_code: "U" | "R";
    grams: number;
  }): Promise<unknown>;
}

function asRecord(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new InvalidCarrierResponse("Dữ liệu SDK không phải object");
  }
  return value as Record<string, unknown>;
}

export class CarrierQuoteAdapter implements CarrierQuoteProvider {
  constructor(private readonly sdk: CarrierSdk) {}

  async quote(request: CarrierQuoteRequest): Promise<CarrierOffer> {
    if ((request.service !== "STANDARD" && request.service !== "EXPRESS") ||
        (request.zone !== "URBAN" && request.zone !== "REMOTE") ||
        !Number.isSafeInteger(request.weightGrams) ||
        request.weightGrams <= 0) {
      throw new TypeError("Yêu cầu gọi carrier port không hợp lệ");
    }
    const serviceCode = request.service === "EXPRESS" ? "EXP" : "STD";
    const zoneCode = request.zone === "REMOTE" ? "R" : "U";

    let raw: unknown;
    try {
      raw = await this.sdk.requestQuote({
        service_code: serviceCode,
        zone_code: zoneCode,
        grams: request.weightGrams,
      });
    } catch (error) {
      // Phân loại chi tiết hơn nếu SDK có lỗi xác thực vĩnh viễn
      // hoặc lỗi cấu hình; ví dụ đơn giản coi lỗi gọi là unavailable.
      throw new CarrierUnavailable("Không lấy được báo giá vận chuyển");
    }

    const response = asRecord(raw);
    if (response.status === "unavailable") {
      throw new CarrierUnavailable("Dịch vụ không khả dụng");
    }
    if (response.status !== "quoted" ||
        response.service_code !== serviceCode) {
      throw new InvalidCarrierResponse("Trạng thái hoặc service không khớp");
    }

    const price = asRecord(response.price);
    if (price.currency !== "VND" ||
        typeof price.amount_vnd !== "string" ||
        !/^(0|[1-9][0-9]*)$/.test(price.amount_vnd)) {
      throw new InvalidCarrierResponse("Sai tiền tệ hoặc định dạng số tiền");
    }

    const seconds = response.valid_until_epoch_seconds;
    if (typeof seconds !== "number" ||
        !Number.isSafeInteger(seconds) || seconds < 0 ||
        !Number.isSafeInteger(seconds * 1000)) {
      throw new InvalidCarrierResponse("Thời gian hiệu lực không hợp lệ");
    }

    return Object.freeze({
      service: request.service,
      feeVnd: BigInt(price.amount_vnd),
      validUntilEpochMs: seconds * 1000,
    });
  }
}
~~~

Điểm cốt lõi:

- `CarrierSdk` chỉ tồn tại trong thư mục adapter. Port của application không import kiểu SDK.
- Mapping dùng enum nội bộ sang mã của nhà cung cấp và kiểm tra mã trả về tương ứng.
- `price.currency` phải thực sự là VND; không xem USD như VND.
- `amount_vnd` phải là chuỗi chữ số không âm, không chấp nhận ký tự phân cách hoặc số thực chưa có quy tắc.
- `valid_until_epoch_seconds` được chuyển sang milliseconds **một lần tại adapter**.
- Adapter trả object mới gồm đúng trường application cần, không giữ reference response SDK.
- Lỗi tạm không khả dụng và lỗi response sai hợp đồng được **phân biệt**, để không biến lỗi tích hợp thành lỗi nhập liệu.

Ví dụ đang dùng một bảng mapping đơn giản. Một SDK thật có thể dùng retry policy, rate limit, mã lỗi xác thực, timeout, version và nhiều cách biểu diễn tiền hơn; những chi tiết đó phải được adapter xử lý và kiểm thử riêng.

### 11.2. Không che giấu lỗi nhà cung cấp dưới fallback tự chế

Sai:

~~~ts
const fee = Number(raw?.price?.amount) || 0;
const service = raw?.service_code || "STD";
~~~

Nếu amount là chuỗi lạ hoặc là giá trị 0 hợp lệ, toán tử `||` làm mất khả năng phân biệt. Nếu service mới không nhận diện được, chọn STANDARD có thể khiến hệ thống báo một mức phí không hề được nhà vận chuyển cung cấp. Hãy xử lý **trường hợp được định nghĩa** và từ chối rõ trường hợp khác.

### 11.3. Cẩn thận với thời gian và response hết hạn

Adapter kiểm tra kiểu và đơn vị; domain policy kiểm tra `validUntilEpochMs > nowEpochMs`. Một response đúng schema nhưng đã hết hạn là **dữ liệu có cấu trúc hợp lệ nhưng không dùng được theo chính sách** — đây là hai mức kiểm tra khác nhau.

Nếu vendor trả thời gian theo chuỗi ISO có timezone, adapter cần parse có kiểm tra timezone và độ chính xác, sau đó chuyển thành epoch ms. Không dùng `new Date(ambiguousString)` với chuỗi thiếu timezone rồi phó mặc cách hiểu cho môi trường chạy.

## 12. Composition root: nơi các công nghệ cụ thể được nối vào

Use case chỉ cần các interface:

- `OrderQuoteReader`;
- `CarrierQuoteProvider`;
- `Clock`;
- `ShippingQuotePolicy` (domain policy thuần).

Composition root ở vòng ngoài có thể tạo các implementation:

~~~ts
// infrastructure/bootstrap.ts (mã minh họa)
const orders = new OrmOrderQuoteReader(ormClient);
const carriers = new CarrierQuoteAdapter(carrierSdkClient);
const clock: Clock = { nowEpochMs: () => Date.now() };
const policy = new ShippingQuotePolicy();

const quoteOrderShipping = new QuoteOrderShipping(
  orders, carriers, clock, policy,
);

registerShippingQuoteRoute(router, quoteOrderShipping);
~~~

Đoạn này giả định các class đã được import và ORM/SDK đã khởi tạo hợp lệ. **Composition root được phép biết cả domain, application lẫn infrastructure**; domain và use case không được import ngược lại bootstrap.

### 12.1. Khi thêm CLI hoặc worker

Một CLI adapter có thể gọi cùng input boundary:

~~~ts
await quoteOrderShipping.execute({
  orderId: parsedArgs.orderId,
  actor: { customerId: verifiedCliIdentity.customerId },
  service: parsedArgs.service,
  zone: parsedArgs.zone,
});
~~~

Nhưng CLI phải parse/validate các argument và xác minh identity của người vận hành hoặc service account. Không biến `--customer-id` do người dùng tự nhập thành danh tính tin cậy. Worker cũng có thể gọi use case nếu đó thực sự là mục tiêu nghiệp vụ của tác vụ và có ngữ cảnh quyền phù hợp.

**Cùng use case không nhất thiết là cùng một instance giữa các process.** Mỗi process có composition root riêng, nhưng dùng chung module application/domain và cùng hợp đồng port.

## 13. Báo giá chưa phải cam kết giao dịch

Trong ví dụ, `QuoteOrderShipping` **không lưu đơn**, không mua vận đơn và không thu tiền. Nó trả mức phí tạm thời và hạn hiệu lực của nhà vận chuyển. Điều này kéo theo những giới hạn quan trọng:

1. **Đơn có thể thay đổi** sau lúc reader đọc snapshot (sản phẩm, cân nặng, trạng thái).
2. **Báo giá có thể hết hạn** trước khi khách nhấn thanh toán.
3. **Hãng vận chuyển có thể đổi phí** hoặc không còn năng lực vận chuyển.
4. **Quyền của khách có thể thay đổi** giữa lúc báo giá và lúc chốt.

Do đó, một use case chốt đơn hoặc mua vận đơn phải **tái xác minh** dữ liệu liên quan, kiểm tra hạn hiệu lực, phiên bản/snapshot đơn và cam kết thanh toán theo policy của nó. Nếu sản phẩm yêu cầu “giữ giá trong 10 phút”, phải thiết kế thêm cơ chế lưu reservation/quote ID có thời hạn và lời hứa thực tế từ carrier; chỉ trả một timestamp không tự tạo giá được bảo đảm.

### 13.1. Vấn đề ORM transaction và quote ngoại vi

Không nên mặc định giữ một database transaction mở trong suốt thời gian gọi mạng ra hãng vận chuyển. Điều đó có thể tạo lock lâu, nghẽn pool và xung đột. Có thể đọc snapshot, gọi SDK, rồi **kiểm tra lại version** lúc chốt nghiệp vụ. Cách chọn transaction boundary phụ thuộc bảo đảm thực tế; không có giải pháp một-kích-thước-cho-tất-cả.

### 13.2. Port phải nói đúng điều nó hứa

`CarrierQuoteProvider.quote()` hứa trả một **offer được chuẩn hóa**; nó không hứa rằng tiền đã được thu hay vận đơn được tạo. Nếu adapter chỉ gửi một lệnh bất đồng bộ rồi trả `ACCEPTED`, không được giả đó là `quoted` với phí cụ thể. Cần tách hoặc đổi hợp đồng nếu bản chất kết quả thay đổi.

## 14. Kiểm thử boundary theo từng lớp, không chỉ một end-to-end test

Muốn chứng minh request/ORM/SDK không rò rỉ, cần kiểm thử **chuyển đổi** lẫn **bất biến nghiệp vụ**. Một end-to-end test duy nhất có thể bỏ sót các trường hợp hiếm như tiền sai đơn vị hoặc lazy loading sau khi session đóng.

### 14.1. Ma trận kiểm thử

| Ranh giới | Trường hợp cần kiểm tra | Cách chứng minh |
| --- | --- | --- |
| HTTP input | `service` lạ, `zone` null, body mảng, thiếu token. | Adapter test; không gọi use case khi payload sai. |
| HTTP auth | Request tự gửi `customerId` người khác. | Middleware lấy actor đã xác thực; không dùng field tự khai. |
| Application | Khách khác hỏi báo giá đơn không thuộc họ. | Unit test trả `NOT_FOUND`, không gọi carrier port. |
| Domain policy | Đơn `PLACED` hoặc `CANCELLED`. | Domain/unit test trả lỗi không báo giá. |
| Domain policy | Offer hết hạn đúng mốc now. | Unit test `validUntil == now` bị từ chối. |
| Domain policy | Phí 150.000 và 150.001 VND. | Chấp nhận đúng trần; từ chối vượt trần. |
| ORM mapper | Row null, trọng lượng âm, status lạ. | Test adapter phân biệt null với lỗi dữ liệu. |
| ORM mapper | Proxy bị đóng session hoặc getter không được dùng. | Integration/adapter test không phụ thuộc proxy sau mapping. |
| SDK mapper | Currency USD, amount `"32.5"`, mã service không khớp. | Contract test báo `InvalidCarrierResponse`. |
| SDK mapper | Epoch seconds cần nhân 1.000. | Contract test giá trị epoch ms chính xác. |
| SDK mapper | Timeout và trạng thái unavailable. | Adapter test báo `CarrierUnavailable` phù hợp. |
| Output serialization | Tiền VND lớn hoặc `bigint`. | JSON DTO không mất chữ số; không serialize raw bigint. |
| Kiến trúc | Application import ORM/SDK/HTTP type. | Static dependency/lint rule phát hiện import ngược. |

### 14.2. Unit test use case với fake ports

~~~ts
// application/quote-order-shipping.test.ts (mã minh họa)
import { strict as assert } from "node:assert";
import { QuoteOrderShipping } from "./quote-order-shipping";
import { ShippingQuotePolicy } from "../domain/shipping-quote-policy";
import type {
  OrderQuoteReader, CarrierQuoteProvider, Clock,
} from "./quote-shipping-ports";

const reader: OrderQuoteReader = {
  async findForQuote() {
    return {
      id: "ORD-42",
      customerId: "customer-1",
      status: "DRAFT",
      weightGrams: 1_500,
    };
  },
};

let carrierCalls = 0;
const carrier: CarrierQuoteProvider = {
  async quote(input) {
    carrierCalls += 1;
    assert.equal(input.weightGrams, 1_500);
    return {
      service: input.service,
      feeVnd: 32_000n,
      validUntilEpochMs: 20_000,
    };
  },
};

const clock: Clock = { nowEpochMs: () => 10_000 };
const useCase = new QuoteOrderShipping(
  reader, carrier, clock, new ShippingQuotePolicy(),
);

const result = await useCase.execute({
  orderId: "ORD-42",
  actor: { customerId: "customer-1" },
  service: "EXPRESS",
  zone: "URBAN",
});

assert.deepEqual(result, {
  ok: true,
  orderId: "ORD-42",
  service: "EXPRESS",
  feeVnd: "32000",
  validUntilEpochMs: 20_000,
});
assert.equal(carrierCalls, 1);

const denied = await useCase.execute({
  orderId: "ORD-42",
  actor: { customerId: "other-customer" },
  service: "EXPRESS",
  zone: "URBAN",
});
assert.deepEqual(denied, { ok: false, code: "NOT_FOUND" });
assert.equal(carrierCalls, 1); // Không hỏi carrier cho người không có quyền.
~~~

Test này chạy mà không dựng HTTP request, ORM proxy hay SDK. Nó chứng minh **use case tuân thủ hợp đồng port và chính sách** trong các điều kiện giả lập, nhưng chưa chứng minh mapper hạ tầng đúng. Cần test adapter riêng.

### 14.3. Unit test domain ở các ngưỡng chính sách

~~~ts
import { strict as assert } from "node:assert";
import {
  OfferExpired, FeeAboveLimit, OrderNotQuotable,
} from "./shipping-types";
import { ShippingQuotePolicy } from "./shipping-quote-policy";

const policy = new ShippingQuotePolicy();
const order = { status: "DRAFT", weightGrams: 1_500 } as const;
const offer = {
  service: "STANDARD", feeVnd: 150_000n, validUntilEpochMs: 20_000,
} as const;

assert.equal(
  policy.evaluate(order, offer, "STANDARD", 10_000).toVndString(),
  "150000",
);
assert.throws(
  () => policy.evaluate(order, offer, "STANDARD", 20_000),
  OfferExpired,
);
assert.throws(
  () => policy.evaluate(order, {
    ...offer, feeVnd: 150_001n,
  }, "STANDARD", 10_000),
  FeeAboveLimit,
);
assert.throws(
  () => policy.evaluate({
    ...order, status: "PLACED",
  }, offer, "STANDARD", 10_000),
  OrderNotQuotable,
);
~~~

Ở đây `offer` là **dữ liệu đã chuẩn hóa**, không phải response SDK. Domain test không cần biết `status: "quoted"` hay `service_code: "STD"`.

### 14.4. Test SDK mapper bằng raw response cố định

~~~ts
// infrastructure/carrier/carrier-quote-adapter.test.ts (minh họa)
import { strict as assert } from "node:assert";
import { CarrierQuoteAdapter } from "./carrier-quote-adapter";
import { InvalidCarrierResponse } from
  "../../application/quote-shipping-ports";

const adapter = new CarrierQuoteAdapter({
  async requestQuote() {
    return {
      status: "quoted",
      service_code: "EXP",
      price: { amount_vnd: "32000", currency: "VND" },
      valid_until_epoch_seconds: 19_000,
      request_id: "trace-1",
    };
  },
});

const offer = await adapter.quote({
  weightGrams: 1_500,
  service: "EXPRESS",
  zone: "URBAN",
});
assert.equal(offer.feeVnd, 32_000n);
assert.equal(offer.validUntilEpochMs, 19_000_000);
assert.equal(
  Object.prototype.hasOwnProperty.call(offer, "request_id"),
  false,
);

const invalidCurrency = new CarrierQuoteAdapter({
  async requestQuote() {
    return {
      status: "quoted",
      service_code: "EXP",
      price: { amount_vnd: "32000", currency: "USD" },
      valid_until_epoch_seconds: 19_000,
    };
  },
});
await assert.rejects(
  () => invalidCurrency.quote({
    weightGrams: 1_500, service: "EXPRESS", zone: "URBAN",
  }),
  InvalidCarrierResponse,
);
~~~

Điều quan trọng là **có test cấp adapter cho schema và chuyển đổi đơn vị**, không chỉ fake một `CarrierOffer` rồi kết luận SDK tích hợp đúng.

### 14.5. Test mapper ORM và dữ liệu sống ngoài transaction

Một kiểm thử hữu ích:

1. Tạo ORM fake có row chứa getter theo dõi số lần truy cập.
2. Gọi `findForQuote`; adapter đọc đúng bốn trường khi row còn hợp lệ.
3. Đánh dấu session đã đóng hoặc sửa row gốc.
4. Truy cập `snapshot.weightGrams`, `snapshot.status` và xác nhận chúng vẫn là giá trị nguyên thủy cũ, **không gọi getter/ORM nữa**.
5. Trả row có status lạ hoặc trọng lượng âm; adapter phải ném `CorruptOrderRecord` thay vì trả `null`.

Trong ứng dụng thật, integration test nên xác nhận query chỉ lấy những trường cần thiết, không gây N+1 bất ngờ và không làm mất dữ liệu khi ORM driver thay representation.

## 15. Ranh giới dữ liệu và kiểm soát bảo mật

Dữ liệu từ HTTP, ORM và SDK không có cùng mức độ tin cậy. Tuy nhiên, **“đã xác thực nguồn”** không có nghĩa dữ liệu chắc chắn đáp ứng toàn bộ quy tắc miền.

### 15.1. Những câu hỏi phải trả lời tại mỗi boundary

- **Nguồn là ai?** Client tùy ý, database do nội bộ quản lý hay nhà cung cấp bên ngoài?
- **Có xác thực không?** Token/session, service principal, kết nối SDK đã xác thực?
- **Định dạng được kiểm tra đến đâu?** JSON schema, enum, regex, numeric range và nullability?
- **Có thông tin nhạy cảm không?** Token, cookie, thông tin cá nhân, customer notes, internal IDs?
- **Có ý nghĩa nghiệp vụ không?** Trạng thái thật, thời điểm hiệu lực, tiền tệ, quyền thao tác?
- **Khi gặp giá trị lạ thì sao?** Lỗi có tên, log/alert, không tự suy ra giá trị mặc định?
- **Dữ liệu có sống lâu hơn connection/session không?** Proxy, stream, lazy object hoặc SDK object giữ tham chiếu?

### 15.2. Authorization không nằm trong ORM mapper

ORM adapter có thể thêm điều kiện truy vấn hoặc row-level security như **phòng vệ bổ sung**, nhưng use case vẫn phải biểu diễn chính sách cấp ứng dụng về quyền truy cập. Trong ví dụ, use case kiểm tra `order.customerId === actor.customerId` và trả cùng mã `NOT_FOUND` cho không tồn tại lẫn không có quyền xem, tránh tiết lộ đơn của người khác.

Với hệ thống có quyền quản trị hoặc delegated access, chính sách authorization có thể phức tạp hơn; khi đó nên tạo policy/port tương ứng, không chỉ xóa phép kiểm tra khỏi use case vì controller đã có middleware.

### 15.3. Log và lỗi không được trả raw response

Không nên gửi `error.response` của SDK, SQL query, token hoặc object request ra client. Error handler có thể ghi log với request ID, error code và thông tin đã được **redact**, rồi trả mã lỗi trung tính theo hợp đồng. Nếu dữ liệu khách hàng xuất hiện trong SDK response, chỉ map và lưu những trường thực sự cần.

## 16. Các sai lầm phổ biến khi xây DTO và mapper

| Dấu hiệu | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| `useCase.execute(req)`. | Lõi phụ thuộc framework, cookie và request lifecycle. | Tạo input DTO từ các trường đã parse và actor được xác thực. |
| `useCase.execute(req.body as Input)`. | Ép kiểu không kiểm tra runtime; có thể tin quyền và field thừa. | Validate schema, ánh xạ allowlist, kiểm tra lại điều kiện thiết yếu. |
| Application import model ORM. | Schema/hành vi persistence xâm nhập chính sách. | Output port trả snapshot hoặc entity được rehydrate. |
| Domain giữ proxy có lazy relation. | Truy vấn ngầm, session-lifetime coupling, test không thuần. | Lấy dữ liệu đủ trong adapter và tạo object/VO mới. |
| `return { ...ormModel }` và tin đó là DTO. | Có thể sao chép trường nhạy cảm hoặc kích hoạt getter. | Map tường minh và kiểm tra từng trường cần dùng. |
| `JSON.stringify(sdkResponse)` để trả thẳng client. | Rò API nhà cung cấp, metadata và dữ liệu chưa được xác minh. | Presenter chỉ serialize output DTO. |
| `Number(vendor.amount)` không kiểm tra currency. | Mất chính xác và sai đơn vị. | Parse dạng tiền có hợp đồng, kiểm tra VND, dùng integer/decimal phù hợp. |
| SDK trả seconds nhưng domain hiểu milliseconds. | Sai hạn hiệu lực. | Chuẩn hóa đơn vị tại adapter và test thời gian biên. |
| `unknown`/`any` đi xuyên mọi tầng. | Không có biên kiểm tra, lỗi chỉ lộ muộn. | Đổi raw dữ liệu thành type nội bộ ngay ở adapter. |
| Mapper tự quyết định miễn phí nếu SDK lỗi. | Chính sách bị giấu và có thể thất thu. | Phân loại lỗi, để domain/application quyết định fallback nếu được duyệt. |
| Bắt mọi exception thành `NOT_FOUND`. | Che mất sự cố dữ liệu và tích hợp. | Phân biệt thiếu bản ghi, dữ liệu hỏng, unavailable và violation. |
| Dùng một DTO chung cho HTTP, ORM và SDK. | Coupling ba mô hình thay đổi độc lập. | Phân hợp đồng theo boundary; chỉ chia sẻ kiểu miền thực sự ổn định. |

### 16.1. “Chỉ cần không import SDK là sạch” chưa đủ

Ngay cả khi một developer tự viết lại type `type CarrierResponse = { data: { price: ... } }` trong application, nếu hình dạng và ý nghĩa vẫn sao chép y nguyên SDK, lõi vẫn bị **semantic coupling**. Một API mới đổi `data.price.amount` sang `quote.total_fee` sẽ buộc sửa use case.

Hợp đồng đúng nên nêu **điều bên trong cần**, chẳng hạn `CarrierQuoteProvider.quote()` trả `CarrierOffer` được chuẩn hóa, chứ không mô phỏng cây JSON của bên ngoài.

### 16.2. Không cần thêm DTO ở mọi dòng code

Nếu hai hàm thuần trong domain trao đổi cùng một `MoneyVnd`, không cần bọc thêm `MoneyDto` để gọi nhau. DTO hữu ích tại **ranh giới thay đổi, trust boundary hoặc contract của use case**; quá nhiều bước chuyển đổi không mang ngữ nghĩa sẽ làm mã rườm rà và có thể gây mất thông tin.

## 17. Quy trình refactor một luồng đang rò rỉ HTTP/ORM/SDK

Giả sử controller hiện tại:

~~~ts
// Mã cũ: mọi chi tiết trộn trong một handler.
router.post("/quote", async (req, res) => {
  const order = await orm.order.findUnique({ where: {
    id: req.body.orderId,
  }});
  const vendor = await carrierSdk.requestQuote({
    grams: order.weight_grams,
    service_code: req.body.service,
  });
  const fee = Number(vendor.price.amount);
  res.json({ fee });
});
~~~

Một lộ trình thay đổi có kiểm soát:

1. **Ghi rõ hành vi và rủi ro hiện tại:** xác thực, quyền chủ đơn, trạng thái được báo giá, đơn vị khối lượng, đơn vị tiền, thời hạn và lỗi hệ thống ngoài.
2. **Thiết kế hợp đồng đầu vào:** `QuoteOrderShippingInput` chỉ chứa dữ liệu thực sự cần; actor không lấy từ body.
3. **Tách domain policy:** ngưỡng phí, trạng thái đơn và hạn hiệu lực được phát biểu thành kiểm thử thuần.
4. **Định nghĩa output ports:** `OrderQuoteReader` và `CarrierQuoteProvider` trả kiểu có ngữ nghĩa nội bộ.
5. **Viết mapper ORM:** chọn trường, kiểm tra row, chuyển thành snapshot; không giữ proxy/lazy data.
6. **Viết adapter SDK:** mã dịch vụ, tiền tệ, số tiền và thời gian được chuẩn hóa; phân biệt lỗi schema và lỗi tạm thời.
7. **Viết interactor:** điều phối qua port, map lỗi domain thành kết quả use case; không nhập công nghệ ngoài.
8. **Thu gọn controller:** parse, xác thực, ánh xạ DTO, gọi boundary, trả status/body.
9. **Lắp ghép tại composition root:** khởi tạo adapter và truyền vào use case.
10. **Thêm unit + contract + integration test:** kiểm tra giá trị và trường hợp biên; xác minh database/SDK adapter thật.
11. **Loại bỏ đường cũ khi đã xác nhận tương thích:** không duy trì hai cách tính phí hoặc hai bộ mapping đơn vị song song.
12. **Kiểm tra dependency và lỗi vận hành:** domain/application không import HTTP/ORM/SDK; log được redact và phản hồi lỗi không rò raw metadata.

Nếu thay cả chính sách phí, SDK và database cùng lúc, rất khó phân biệt lỗi refactor với thay đổi nghiệp vụ. Nên tách các thay đổi và xác minh bằng các test đặc tả hợp đồng.

## 18. Bài tập thực hành

### Bài tập A — Phát hiện rò rỉ HTTP

Một use case nhận `Express.Request` vì cần `params.orderId`, `body.quantity` và `user.id`. Một worker mới không thể gọi use case mà không tạo request giả.

**Yêu cầu:** thiết kế lại input DTO và phân trách nhiệm.

**Gợi ý:** Input DTO chứa `orderId`, `quantity` và `actor` đáng tin cậy. HTTP adapter parse request và xác thực, worker dùng service identity/actor có quyền. Use case giữ authorization và điều phối, domain giữ bất biến.

### Bài tập B — ORM proxy thoát khỏi transaction

Adapter trả nguyên object có lazy relation `order.items`. Use case gọi `order.items.map(...)` sau khi transaction đã đóng.

**Yêu cầu:** xác định hai rủi ro và đề xuất contract mới.

**Gợi ý:** Có thể lỗi lazy loading hoặc phát sinh query ngầm/N+1; use case phụ thuộc session ORM. Port nên trả snapshot thuần hoặc entity được restore với dữ liệu đã load đầy đủ, được kiểm tra khi adapter vẫn còn connection/session hợp lệ.

### Bài tập C — SDK báo phí USD

Nhà vận chuyển trả `price = { amount: "120", currency: "USD" }`, nhưng use case đọc `120` như VND.

**Yêu cầu:** đặt trách nhiệm kiểm tra currency ở đâu và hệ thống nên làm gì?

**Gợi ý:** Adapter SDK phải xác minh currency/đơn vị trước khi trả `CarrierOffer`. Nếu hợp đồng chỉ hỗ trợ VND, báo lỗi tích hợp rõ ràng; nếu hỗ trợ chuyển đổi, cần policy tỷ giá và dữ liệu từ port có hợp đồng riêng, không âm thầm xem USD là VND.

### Bài tập D — Mốc hết hạn

Carrier trả `valid_until_epoch_seconds = 1890000000`, trong khi use case so với `Date.now()` tính bằng milliseconds.

**Yêu cầu:** tính đơn vị cần chuẩn hóa, xác định ai chịu trách nhiệm và các case cần test.

**Gợi ý:** SDK adapter nhân 1.000 với kiểm tra integer safety; port chỉ trả milliseconds. Test thời điểm nhỏ hơn hạn, bằng hạn và lớn hơn hạn. Domain không biết tên trường theo giây của SDK.

### Bài tập E — Không tiết lộ đơn của người khác

HTTP caller gửi `orderId` của khách khác, kèm trường `customerId` tự khai khớp với chủ đơn.

**Yêu cầu:** đề xuất cách bảo vệ.

**Gợi ý:** HTTP adapter chỉ lấy `actor.customerId` từ middleware xác thực; application so sánh với snapshot `customerId` và có thể trả `NOT_FOUND` thống nhất để tránh enumeration. Không tin `customerId` trong body.

### Bài tập F — Phân loại lỗi

Ba trường hợp: ORM không tìm thấy row; ORM trả khối lượng âm; SDK trả chuỗi tiền có dấu phẩy. Một lập trình viên muốn trả `NOT_FOUND` cho cả ba.

**Yêu cầu:** xác định loại lỗi đúng và hậu quả nếu gộp.

**Gợi ý:** Không tìm thấy row là `NOT_FOUND`; row khối lượng âm là lỗi dữ liệu/persistence mapping; chuỗi tiền vendor sai hợp đồng là lỗi tích hợp. Gộp thành `NOT_FOUND` khiến người dùng hiểu sai, làm lỗi dữ liệu không được giám sát và khó sửa.

### Bài tập G — Thay SDK mà không sửa use case

SDK cũ dùng `service_code: "EXP"` và `amount_vnd: "32000"`. SDK mới dùng `delivery_mode: "fast"` và `cost: { units: 32000, currency: "VND" }`.

**Yêu cầu:** mô tả những phần cần thay đổi.

**Gợi ý:** Viết/mở rộng carrier adapter/mapper, kiểm tra schema và mapping mới, chạy contract test với `CarrierQuoteProvider`. Nếu ngữ nghĩa `CarrierOffer` giữ nguyên, domain policy và use case không cần sửa. Nếu SDK mới thay đổi từ “báo giá” sang “chỉ nhận yêu cầu”, phải xem lại hợp đồng port, không giả vờ tương đương.

### Bài tập H — Báo giá và chốt đơn là hai cam kết khác nhau

Khách nhận phí vận chuyển 50.000 VND, sau đó sửa sản phẩm làm khối lượng tăng trước khi bấm “Đặt hàng”.

**Yêu cầu:** có được dùng nguyên báo giá cũ để thu tiền không?

**Gợi ý:** Không mặc định. Quote có thể chỉ là dữ liệu tạm thời. Use case chốt phải xác minh lại version/snapshot đơn, trọng lượng, hiệu lực báo giá và quy tắc giữ giá được doanh nghiệp/cARRIER bảo đảm. Có thể cần quote ID có thời hạn hoặc báo giá mới.

## 19. Checklist review ranh giới dữ liệu

- [ ] Input boundary của use case không nhận `Request`, `Response` hoặc kiểu message của framework.
- [ ] Application/domain không import class, type, client hoặc module ORM/SDK.
- [ ] HTTP adapter parse và validate dữ liệu ở runtime, không chỉ ép kiểu TypeScript.
- [ ] Actor và quyền đến từ nguồn đã xác thực; không tin field khách hàng tự khai.
- [ ] Chỉ đưa các trường cần thiết qua boundary (data minimization).
- [ ] ORM adapter chọn dữ liệu theo nhu cầu use case và tạo snapshot/VO/entity mới.
- [ ] Không truyền proxy, lazy relation, entity manager hoặc transaction handle vào domain.
- [ ] Các dữ liệu thời gian, số tiền, đơn vị đo và enum được chuyển đổi tường minh.
- [ ] SDK adapter có anti-corruption mapping và xử lý schema/mã lạ có chủ đích.
- [ ] Không tự gán fallback phí 0, currency mặc định hoặc trạng thái giả khi thiếu dữ liệu.
- [ ] DTO output không chứa raw SDK response, ORM model hoặc dữ liệu nhạy cảm.
- [ ] Lỗi NOT_FOUND, input sai, domain violation, dữ liệu hỏng và SDK unavailable được phân biệt.
- [ ] Hợp đồng output port phản ánh đúng cam kết (quote/accepted/committed), không chỉ chữ ký.
- [ ] Unit test use case dùng fake port, không phải tạo HTTP request hoặc ORM proxy.
- [ ] Adapter contract test kiểm tra mapping, nullability, currency, precision, time unit và unknown status.
- [ ] Có architecture test/lint giữ chiều import theo Dependency Rule.
- [ ] Chức năng chốt giao dịch có chính sách tái xác minh dữ liệu tạm, concurrent update và quote expiry.
- [ ] Composition root chịu trách nhiệm lắp ghép; business policy vẫn thuộc domain/application.

## Kết luận

**HTTP request, ORM proxy và SDK response là cấu trúc thuộc vòng ngoài**, dù chúng có thể chứa dữ liệu cần thiết cho nghiệp vụ. Nếu cho chúng đi xuyên vào entity hoặc use case, hệ thống trở nên phụ thuộc framework, vòng đời database, schema nhà cung cấp và những truy vấn hoặc chuyển đổi có thể xảy ra ngầm.

Trong Clean Architecture, **adapter chuyển giao thức và kiểm soát dữ liệu**, **application định nghĩa DTO/port theo nhu cầu của use case**, **domain bảo vệ chính sách và bất biến**, còn **composition root ghép các thành phần cụ thể**. Một ranh giới tốt không đơn thuần là bản copy field: nó phải xác định **đơn vị, độ tin cậy, ngữ nghĩa, lỗi, thời điểm hiệu lực và bảo đảm**. Nhờ đó, đổi HTTP framework, ORM hoặc hãng vận chuyển không buộc chúng ta viết lại logic cốt lõi; kiểm thử domain vẫn chạy độc lập và các lỗi tích hợp được phát hiện đúng nơi chúng phát sinh.
