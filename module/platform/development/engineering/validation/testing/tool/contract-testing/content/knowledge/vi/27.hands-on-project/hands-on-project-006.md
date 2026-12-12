# Thực hiện thay đổi tương thích theo từng giai đoạn triển khai

## Mục tiêu bài học

Trong hệ thống nhiều dịch vụ, provider và consumer thường được triển khai ở thời điểm khác nhau. Một thay đổi contract chỉ an toàn khi mọi phiên bản có thể cùng tồn tại trong cửa sổ rollout vẫn giao tiếp được với nhau. Nếu provider ngừng trả field mà consumer cũ cần, hoặc consumer mới bắt đầu yêu cầu field trước khi provider cung cấp, một phần traffic có thể lỗi dù từng service riêng lẻ đều build thành công.

Bài học này hướng dẫn triển khai thay đổi contract theo từng giai đoạn, thường được gọi là **expand-and-contract** hoặc **parallel change**. Ta mở rộng khả năng tương thích trước, triển khai consumer và provider theo thứ tự có kiểm soát, chuyển traffic hoặc bật hành vi mới sau khi có bằng chứng, rồi mới loại bỏ contract cũ.

Ví dụ xuyên suốt: Checkout gọi Pricing để lấy giá. Pricing hiện trả `sku`, `priceMinor` và `currency`. Team muốn bổ sung `discountMinor` để Checkout hiển thị số tiền giảm giá. Checkout cũ vẫn đang chạy và chưa biết field mới; Checkout mới sẽ đọc field này.

Module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** thực hành tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions đến provider verification, sinh stub, cô lập dữ liệu, quản lý version và CI/CD.

Sau bài học, bạn có thể:

- Lập kế hoạch thay đổi contract khi provider và consumer không deploy đồng thời.
- Xác định mọi consumer versions còn được triển khai hoặc hỗ trợ.
- Phân loại thay đổi additive, breaking và thay đổi cần migration nhiều bước.
- Thiết kế các giai đoạn expand, migrate, switch và contract.
- Viết consumer code chịu được provider cũ và provider mới trong giai đoạn chuyển tiếp.
- Triển khai provider theo hướng dual-read/dual-write khi cần.
- Dùng Pact Broker, provider verification và `can-i-deploy` để bảo vệ rollout.
- Kết hợp Spring Cloud Contract generated tests/stubs với kiểm thử integration.
- Xử lý database migration, message schema và feature flags theo cùng nguyên tắc.
- Xác định điều kiện dừng, rollback và thời điểm được phép xóa contract cũ.

## 1. Vì sao cần triển khai theo giai đoạn?

Trong một ứng dụng đơn khối, team thường có thể thay đổi server và client trong cùng một lần release. Với microservices, provider và consumer là các deployment độc lập. Trong một khoảng thời gian, nhiều phiên bản có thể cùng tồn tại:

- Checkout 4.1 đang chạy ở một số instance.
- Checkout 4.2 đã bắt đầu rollout.
- Pricing 3.7 đang phục vụ traffic.
- Pricing 3.8 được triển khai dần.
- Một consumer batch cũ vẫn gọi Pricing theo lịch.
- Một worker khác có thể chỉ được nâng cấp vào cửa sổ bảo trì.

Nếu Pricing ngừng trả field mà Checkout 4.1 cần trước khi mọi instance Checkout được nâng cấp, request có thể thất bại hoặc dữ liệu hiển thị sai. Nếu Checkout 4.2 bắt đầu yêu cầu field mới trước khi Pricing 3.8 cung cấp, consumer mới có thể fail ngay khi deploy.

Một thay đổi tương thích phải xem xét cả chiều tiến và chiều lùi:

- Provider mới có phục vụ được consumer cũ không?
- Consumer mới có hoạt động với provider cũ không?
- Trong rollout, provider cũ và consumer mới có thể cùng tồn tại không?
- Nếu rollback một phía, hai phiên bản còn tương thích không?

### 1.1. Ma trận tương thích trước khi triển khai

Ví dụ Checkout tiêu thụ Pricing:

| Consumer | Provider | Tình huống | Kỳ vọng |
| --- | --- | --- | --- |
| Checkout 4.1 | Pricing 3.7 | Trước rollout | PASS |
| Checkout 4.2 | Pricing 3.7 | Consumer mới đi trước | PASS nếu field mới optional/fallback |
| Checkout 4.1 | Pricing 3.8 | Provider mới đi trước | PASS nếu field cũ vẫn giữ và field mới additive |
| Checkout 4.2 | Pricing 3.8 | Sau rollout | PASS |
| Checkout 4.1 | Pricing 3.9 đã bỏ field cũ | Consumer cũ còn chạy | FAIL nếu còn phụ thuộc field cũ |

Không chỉ kiểm tra cặp version cuối cùng. Các cặp trong giai đoạn chuyển tiếp mới thường là nơi phát sinh lỗi.

### 1.2. Quy tắc triển khai an toàn

Một thay đổi tương thích theo giai đoạn thường tuân theo các quy tắc:

1. Mở rộng provider để hỗ trợ cả contract cũ và mới.
2. Triển khai consumer có khả năng đọc dữ liệu cũ và mới.
3. Chuyển consumer sang sử dụng dữ liệu mới khi provider đã sẵn sàng.
4. Theo dõi các consumer versions còn dùng contract cũ.
5. Chỉ loại bỏ hành vi cũ sau khi không còn consumer được hỗ trợ phụ thuộc vào nó.

Nếu cần đổi type hoặc semantics, hãy thêm field mới thay vì thay đổi ý nghĩa field cũ tại chỗ. Ví dụ, đừng đổi `price` từ string sang number trong cùng một property nếu consumer cũ có thể đang deserialize nó thành String.

## 2. Phân loại thay đổi trước khi viết code

Không phải thay đổi nào cũng cần cùng một quy trình. Bước đầu tiên là phân loại tác động.

| Loại thay đổi | Ví dụ | Rủi ro thường gặp |
| --- | --- | --- |
| Thêm optional response field | Thêm `discountMinor` | Consumer strict có thể reject unknown field |
| Thêm required request field | Bắt buộc `region` | Consumer cũ không gửi field sẽ fail |
| Đổi type | `priceMinor` integer thành string | Deserialization và logic cũ có thể fail |
| Đổi semantics | `null` từ “chưa biết” thành “không áp dụng” | Consumer diễn giải sai dù schema không đổi |
| Đổi tên field | `customerId` thành `buyerId` | Consumer cũ không tìm thấy field |
| Xóa field | Bỏ `legacyPrice` | Consumer cũ còn dùng sẽ fail |
| Đổi destination message | `orders.created.v1` thành `orders.created.v2` | Consumer có thể không nhận event |
| Thay đổi database representation | Chuyển `amount` sang minor units | Code cũ và mới có thể đọc/ghi khác nhau |

### 2.1. Additive không phải lúc nào cũng an toàn

Thêm field vào response thường có thể tương thích nếu consumer bỏ qua field không biết. Tuy nhiên, nó có thể phá vỡ consumer nếu:

- JSON Schema của consumer đặt `additionalProperties: false`.
- Jackson được cấu hình reject unknown properties.
- Consumer dùng decoder strict hoặc schema registry policy không cho phép field mới.
- Một signature/hash được tính trên toàn bộ JSON representation.
- Consumer chuyển payload sang model nội bộ có validation strict.

Vì vậy, “chỉ thêm field” là giả thuyết cần xác minh, không phải kết luận mặc định.

### 2.2. Thay đổi request thường nhạy cảm hơn

Nếu consumer gửi request đến provider và provider bắt đầu yêu cầu một field mới, consumer cũ không thể tự biết để gửi field đó.

Cách an toàn thường là:

- Provider trước tiên chấp nhận request cũ và mới.
- Consumer bắt đầu gửi field mới.
- Provider xác minh field mới và dùng nó khi có.
- Sau khi mọi consumer còn được hỗ trợ đã gửi field mới, provider mới cân nhắc bắt buộc field đó.
- Chỉ xóa khả năng tương thích cũ sau khi đã xác nhận không còn traffic cần nó.

### 2.3. Đổi type hoặc ý nghĩa cần field mới

Ví dụ `price` hiện là chuỗi `"199000"` và team muốn dùng integer `priceMinor: 199000`.

Không đổi type của `price` tại chỗ. Hãy thêm `priceMinor`, giữ `price` trong giai đoạn chuyển tiếp và cho consumer mới đọc field mới với fallback có kiểm soát.

Đổi semantics của `null` cũng tương tự. Nếu trước đây null nghĩa “chưa tính”, còn sau này nghĩa “không áp dụng”, hãy tạo field hoặc trạng thái rõ ràng thay vì âm thầm đổi ý nghĩa.

## 3. Dự án thực hành: bổ sung discountMinor cho Pricing API

### 3.1. Contract hiện tại

Pricing trả response:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

Checkout 4.1 dùng ba field trên để hiển thị giá. Chưa có field giảm giá.

### 3.2. Contract mục tiêu

Pricing muốn bổ sung `discountMinor`:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "discountMinor": 10000
}
~~~

Ý nghĩa:

- `priceMinor` là giá niêm yết theo đơn vị tiền nhỏ nhất.
- `discountMinor` là số tiền giảm, có thể bằng 0.
- Giá thanh toán được tính bằng `priceMinor - discountMinor` nếu nghiệp vụ quy định như vậy.
- Nếu chưa có thông tin giảm giá, team phải quyết định field bị thiếu, null hay giá trị 0 có nghĩa gì.

Trong ví dụ này, `discountMinor` là optional trong giai đoạn đầu; khi có giá trị, nó là integer không âm. Consumer mới phải xử lý trường hợp field bị thiếu theo policy đã thống nhất. Không tự động coi null, missing và 0 là cùng một trạng thái nếu nghiệp vụ phân biệt chúng.

### 3.3. Các bên liên quan

| Thành phần | Vai trò | Thay đổi |
| --- | --- | --- |
| Pricing API | Provider | Bổ sung field, giữ response cũ hoạt động |
| Checkout | Consumer | Đọc field mới với fallback |
| Pact Broker | Contract registry | Lưu pact versions và verification results |
| Spring Cloud Contract | Provider-owned contract/test generation | Có thể sinh provider tests và stub artifacts |
| CI/CD | Release gates | Kiểm tra compatibility trước deploy |
| Monitoring | Runtime evidence | Theo dõi version, lỗi parsing và adoption |

## 4. Giai đoạn 0 — Khảo sát consumer và xác định điều kiện an toàn

Không bắt đầu bằng cách sửa provider ngay. Trước hết phải biết ai đang dùng contract.

Lập danh sách:

- Consumer applications gọi Pricing.
- Consumer versions đang deployed ở từng environment.
- Consumer versions đã released và còn được hỗ trợ.
- Batch jobs, scheduled jobs, mobile/backend gateways hoặc integration partners.
- Các nhánh đang phát triển có pact mới.
- Những consumer có strict JSON parsing hoặc schema validation.
- Những client chưa được quản lý qua Pact Broker.

Ví dụ:

| Consumer | Version | Environment | Có phụ thuộc response cũ? | Owner |
| --- | --- | --- | --- | --- |
| checkout-web | 4.1.2 | Production | Có | Checkout team |
| checkout-web | 4.2.0 | Staging | Đang thêm discount | Checkout team |
| order-reconciliation | 2.6.1 | Production | Chỉ dùng priceMinor | Finance platform |
| mobile-bff | 3.4.0 | Production | Có strict schema | Mobile platform |

Đừng chỉ hỏi “có pact nào đang published?”. Một consumer chưa publish pact hoặc một job cũ không được quản lý trong Broker vẫn có thể đang gọi provider. Bổ sung dữ liệu từ deployment inventory, access logs, ownership registry và runtime telemetry.

### 4.1. Xác định contract hiện hành và contract đích

Viết hai ví dụ JSON và ghi rõ semantics.

**Contract cũ**

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

**Contract mở rộng**

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "discountMinor": 10000
}
~~~

Trả lời trước các câu hỏi:

- `discountMinor` có thể thiếu không?
- Có được phép null không?
- Giá trị 0 khác với missing không?
- Field có luôn xuất hiện khi Pricing đã tính xong không?
- Consumer cũ có reject unknown fields không?
- Checkout mới sẽ fallback ra sao khi provider cũ chưa gửi field?
- Có cần thêm currency/rounding rule cho discount không?

Các câu trả lời này là điều kiện để viết Pact/SCC contracts đúng.

## 5. Giai đoạn 1 — Chuẩn bị consumer đọc cả response cũ và mới

Triển khai Checkout trước khi Pricing bắt đầu phụ thuộc vào field mới.

Consumer code nên:

- Đọc `priceMinor` và `currency` như hiện tại.
- Đọc `discountMinor` nếu provider gửi.
- Có fallback rõ ràng nếu field chưa xuất hiện.
- Không thất bại khi provider cũ chưa phát field.
- Không nhầm null với zero nếu semantics khác nhau.

Ví dụ DTO:

~~~java
public record PriceResponse(
    String sku,
    long priceMinor,
    String currency,
    Long discountMinor
) {}
~~~

Dùng `Long` thay vì primitive `long` nếu field có thể missing/null sau deserialize. Tuy nhiên, DTO này vẫn có thể không phân biệt được missing và explicit null. Nếu hai trạng thái có ý nghĩa khác nhau, dùng custom deserializer hoặc presence-aware model.

Ví dụ tính giá:

~~~java
public Money payablePrice(PriceResponse response) {
    long discount = response.discountMinor() == null
        ? 0L
        : response.discountMinor();

    if (discount < 0 || discount > response.priceMinor()) {
        throw new InvalidPricingResponseException();
    }

    return new Money(
        response.priceMinor() - discount,
        response.currency()
    );
}
~~~

Đây là policy minh họa: null/missing được xem như không có discount. Nếu nghiệp vụ cần phân biệt “chưa tính” và “không có giảm giá”, model phải biểu diễn riêng thay vì dùng fallback này.

### 5.1. Consumer contract phải kiểm tra cả provider cũ và mới

Trong Pact, Checkout có thể tạo interaction chỉ phụ thuộc các field cũ để bảo đảm behavior cơ bản vẫn hoạt động. Nếu Checkout mới có feature hiển thị discount, thêm interaction riêng cho response có `discountMinor`.

Ví dụ payload kỳ vọng:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "discountMinor": 10000
}
~~~

Consumer test nên xác minh:

- Giá niêm yết được đọc đúng.
- Field discount được map đúng.
- Missing/null được xử lý theo policy.
- Số tiền giảm không âm và không vượt quá giá niêm yết nếu đó là invariant consumer cần bảo vệ.

Không nên tạo matcher quá rộng chỉ để pact pass. Matcher phải phản ánh đúng điều Checkout thực sự cần.

### 5.2. Triển khai consumer theo feature flag

Có thể deploy Checkout 4.2 với code mới nhưng chưa bật giao diện discount. Feature flag giúp tách hai thao tác:

1. Deploy code có khả năng đọc field mới.
2. Bật tính năng sử dụng field sau khi provider sẵn sàng.

Flag không thay thế contract tests. Consumer vẫn phải xử lý response provider cũ an toàn ngay cả khi flag đang tắt, vì code mới có thể được chạy trên các request khác hoặc flag được bật nhầm.

### 5.3. Xác minh provider cũ với consumer mới

Trước khi triển khai Pricing, chạy Checkout 4.2 với stub của Pricing 3.7 hoặc fixture không có `discountMinor`.

Mục tiêu là chứng minh consumer mới vẫn hoạt động với provider cũ trong giai đoạn rollout. Đây là cặp version quan trọng nhất nếu consumer được deploy trước.

## 6. Giai đoạn 2 — Mở rộng provider mà vẫn giữ contract cũ

Sau khi Checkout mới có khả năng đọc response cũ và mới, Pricing có thể được mở rộng.

Provider mới:

- Tiếp tục trả `sku`, `priceMinor` và `currency`.
- Thêm `discountMinor` khi có dữ liệu hợp lệ.
- Không đổi type hoặc semantics của field cũ.
- Không yêu cầu consumer gửi field mới nếu request contract chưa thay đổi.
- Không xóa field cũ trong cùng release.

Ví dụ DTO response:

~~~java
public record PriceResponse(
    String sku,
    long priceMinor,
    String currency,
    Long discountMinor
) {}
~~~

Controller:

~~~java
@GetMapping("/api/prices/{sku}")
PriceResponse getPrice(@PathVariable String sku) {
    PricingResult result = pricingService.getPrice(sku);

    return new PriceResponse(
        result.sku(),
        result.priceMinor(),
        result.currency(),
        result.discountMinor()
    );
}
~~~

Đây là ví dụ rút gọn; mapping phải dùng domain result và null policy thực tế của ứng dụng.

### 6.1. Giữ response cũ hoạt động

Provider 3.8 có thể trả field mới, nhưng các field cũ phải giữ nguyên:

- Tên field.
- JSON type.
- Semantics.
- Required/optional behavior.
- Currency and unit convention.
- Error behavior mà consumer cũ dựa vào.

Nếu provider dùng `@JsonInclude(NON_NULL)`, field null có thể bị bỏ khỏi JSON. Điều đó phù hợp nếu `discountMinor` được thiết kế optional; nếu contract yêu cầu field luôn xuất hiện với null, phải cấu hình serializer và test wire response tương ứng.

### 6.2. Provider verification

Chạy provider verification trên implementation Pricing 3.8 cho các consumer pacts đang liên quan:

- Checkout 4.1 vẫn cần response cũ.
- Checkout 4.2 có interaction mới.
- order-reconciliation 2.6.1 vẫn dùng field cũ.
- mobile-bff 3.4.0 có strict schema cần được xác nhận.

Nếu một consumer strict schema từ chối field mới, rollout cần xử lý consumer đó trước khi provider phát field rộng rãi. Có thể dùng feature flag để giới hạn emission trong giai đoạn chuyển tiếp, nhưng phải xác minh cả hai trạng thái response.

### 6.3. Contract test với Spring Cloud Contract

Nếu Pricing dùng Spring Cloud Contract, provider-owned contract có thể mô tả response mở rộng và generated tests kiểm tra implementation.

Ví dụ Groovy DSL minh họa:

~~~groovy
Contract.make {
    request {
        method GET()
        urlPath('/api/prices/sku-42')
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "sku-42",
            priceMinor: 199000,
            currency: "VND",
            discountMinor: 10000
        )
    }
}
~~~

Cú pháp chi tiết phụ thuộc Spring Cloud Contract version và DSL đang dùng. Sau khi sinh provider tests, xác nhận test thực sự gọi controller/service wiring và response JSON serialize đúng. Không chỉ kiểm tra domain DTO trước khi serialize.

Stub artifact được sinh có thể được consumer dùng để test client. Giữ version stub gắn với provider build/commit để Checkout xác định chính xác contract artifact đã dùng.

## 7. Giai đoạn 3 — Triển khai provider và consumer theo thứ tự có kiểm soát

Có hai thứ tự rollout phổ biến. Chọn thứ tự dựa trên compatibility matrix.

### 7.1. Consumer-first khi provider mới vẫn chấp nhận response cũ

Với ví dụ `discountMinor`, Checkout mới đã fallback nếu field không có. Có thể:

1. Deploy Checkout 4.2.
2. Xác nhận Checkout 4.2 hoạt động với Pricing 3.7.
3. Deploy Pricing 3.8 có field additive.
4. Xác minh Checkout 4.2 đọc field mới.
5. Bật feature flag hiển thị discount.

Đây là lựa chọn thuận tiện vì consumer mới chịu được provider cũ, và provider mới vẫn giữ response cũ.

### 7.2. Provider-first khi consumer mới cần capability đã được mở rộng

Nếu provider phải cung cấp endpoint/field mới trước khi consumer có thể dùng, có thể:

1. Deploy provider hỗ trợ cả contract cũ và mới.
2. Giữ behavior mới tắt hoặc không bắt buộc.
3. Xác minh consumer cũ vẫn PASS.
4. Deploy consumer mới.
5. Bật behavior mới sau khi consumer đã sẵn sàng.

Provider-first chỉ an toàn nếu provider mới không phá consumer cũ.

### 7.3. Không deploy hai phía như một giao dịch nguyên tử giả định

Trong thực tế, rolling deployment, autoscaling, retries và nhiều environment khiến provider/consumer không đổi version đồng thời. Đừng thiết kế migration dựa trên giả định “cả hai service sẽ deploy trong cùng vài phút”.

Giả định an toàn hơn là mọi phiên bản có thể cùng tồn tại trong cửa sổ rollout đều phải tương thích.

## 8. Giai đoạn 4 — Theo dõi adoption và bật hành vi mới

Sau khi code mới đã được triển khai, cần xác nhận runtime thực sự đang dùng phiên bản mong muốn.

Theo dõi:

- Tỷ lệ request được xử lý bởi Checkout version mới.
- Provider version đang phục vụ request.
- Tỷ lệ response có `discountMinor`.
- Tỷ lệ null/missing/zero.
- Lỗi JSON deserialization hoặc validation.
- Lỗi tính toán discount.
- Consumer errors theo version.
- Feature flag exposure và rollback events.

Ví dụ log có cấu trúc:

~~~json
{
  "service": "checkout",
  "consumerVersion": "4.2.0",
  "providerVersion": "3.8.1",
  "sku": "sku-42",
  "discountFieldState": "present",
  "discountMinor": 10000,
  "correlationId": "corr-42"
}
~~~

Không log dữ liệu nhạy cảm hoặc payload đầy đủ nếu không cần. Chỉ ghi metadata đủ để xác định version và trạng thái field.

### 8.1. Bật flag theo từng bước

Có thể bật tính năng theo:

1. Internal test accounts.
2. Một nhóm nhỏ traffic/canary.
3. Một phần người dùng hoặc tenant.
4. Toàn bộ traffic sau khi các chỉ số ổn định.

Mỗi bước cần có điều kiện tiếp tục và điều kiện dừng. Ví dụ, nếu tỷ lệ parse failure vượt ngưỡng hoặc giá thanh toán sai, tắt flag và điều tra trước khi mở rộng.

### 8.2. Feature flag không thay thế compatibility

Một flag có thể tắt UI nhưng không bảo đảm consumer parser chịu được response mới. Provider có thể trả field mới cho tất cả traffic ngay cả khi Checkout chưa dùng nó. Vì vậy, vẫn phải xác minh consumer versions cũ chấp nhận response additive trước khi phát hành.

## 9. Giai đoạn 5 — Loại bỏ contract cũ chỉ sau khi có bằng chứng

Khi tất cả consumer được hỗ trợ đã chuyển sang `discountMinor`, team có thể muốn xóa field cũ hoặc thay đổi semantics. Trong ví dụ này ta chưa cần xóa `priceMinor`; nhưng với migration thật, giai đoạn contract là bước riêng.

Điều kiện trước khi loại bỏ:

- Không còn deployed consumer version phụ thuộc field/endpoint cũ.
- Không còn released consumer version nằm trong support window cần provider bảo vệ.
- Batch jobs, scheduled jobs và integration partners đã được nâng cấp.
- Consumer version selectors và deployment records phản ánh đúng trạng thái.
- Provider verification không còn cần pact cũ theo policy đã thống nhất.
- Runtime telemetry cho thấy không còn traffic legacy trong khoảng quan sát phù hợp.
- Có phương án rollback hoặc migration forward nếu phát hiện consumer bị bỏ sót.
- Owner của các consumer đã xác nhận hoàn tất.

Không dùng “latest consumer version đã pass” làm bằng chứng rằng mọi consumer cũ đã biến mất. Một version cũ vẫn có thể đang chạy ở production.

### 9.1. Deprecation trước khi removal

Một lộ trình thường gồm:

1. Đánh dấu field/endpoint cũ là deprecated trong tài liệu.
2. Phát cảnh báo ở logs/metrics nếu legacy path còn được gọi.
3. Thông báo thời hạn migration và owner.
4. Triển khai consumer mới và xác nhận adoption.
5. Đợi hết support window hoặc xác nhận mọi deployed versions đã chuyển.
6. Xóa field/endpoint trong một release riêng.
7. Chạy compatibility checks và theo dõi lỗi sau deploy.

Deprecation annotation hoặc response header không tự bảo đảm consumer sẽ đọc được thông báo. Cần phối hợp qua ownership và release process.

## 10. Dùng Pact Broker để bảo vệ từng giai đoạn

Pact Broker lưu consumer pact versions, provider verification results, branch metadata và deployment/release records. Những thông tin này giúp trả lời câu hỏi: phiên bản dự kiến triển khai có tương thích với các phiên bản liên quan trong environment không?

### 10.1. Consumer pipeline

Một Checkout pipeline điển hình:

1. Chạy consumer tests.
2. Tạo Pact interactions cho behavior cần thiết.
3. Publish pact gắn với consumer version bất biến.
4. Publish branch metadata.
5. Chạy `can-i-deploy` khi chuẩn bị triển khai.
6. Deploy nếu compatibility gate PASS.
7. Record deployment sau khi deploy thành công.

Pact phải phản ánh đúng code consumer được build. Không publish pact từ source khác với artifact sẽ triển khai.

### 10.2. Provider pipeline

Pricing pipeline:

1. Build provider version bất biến.
2. Chọn consumer versions bằng selectors phù hợp.
3. Chạy provider verification.
4. Publish verification results lên Broker.
5. Chạy `can-i-deploy` cho provider version nếu release policy yêu cầu.
6. Deploy provider.
7. Record deployment sau khi rollout thành công.

Provider verification chứng minh implementation đáp ứng các interactions đã chọn. Nó không tự xác nhận tất cả consumer versions trong mọi environment nếu selectors không bao phủ chúng.

### 10.3. Consumer version selectors

Trong rollout, selectors nên bảo vệ ít nhất các consumer versions đang deployed hoặc released và còn được hỗ trợ. Không chỉ chọn latest branch nếu production vẫn có version cũ.

Các nhóm cần cân nhắc:

- Versions deployed ở production.
- Versions deployed ở staging nếu môi trường đó là gate.
- Released versions còn trong support window.
- Latest version trên branch đang phát triển theo policy.
- Versions mới được publish để provider thử sớm.

Selectors chính xác phụ thuộc tổ chức và phiên bản Pact Broker/provider verifier.

### 10.4. Pending và WIP không thay thế production gate

WIP Pacts giúp provider phát hiện pact mới từ consumer branches sớm. Pending Pacts có thể cho phép một pact chưa từng được xác minh thành công trên provider branch không chặn provider build khi feature được bật.

Tuy nhiên:

- Pending failure vẫn là failure.
- WIP selection không chứng minh tương thích.
- Không loại deployed consumer khỏi selectors để làm build xanh.
- Không dùng pending để bỏ qua `can-i-deploy`.
- Không ghi deployment record trước khi deployment thành công.

Trong migration, WIP hữu ích để kiểm tra contract mới trước khi consumer release; `can-i-deploy` vẫn bảo vệ môi trường khi rollout.

## 11. Dùng Spring Cloud Contract để quản lý provider-owned contract

Spring Cloud Contract có thể là nguồn contract phía provider, sinh provider tests và stub mappings. Trong rollout nhiều giai đoạn:

- Giữ contract cũ khi provider còn phải phục vụ consumer cũ.
- Thêm contract mới cho behavior mới.
- Chạy generated provider tests trên implementation.
- Publish stub artifacts có version.
- Consumer dùng đúng stub version để kiểm tra client.
- Chỉ loại contract cũ khi support policy cho phép.

Ví dụ Pricing có thể giữ contract cho response cũ và thêm contract response có `discountMinor`. Cần xác định hai contracts mô tả hai behavior hợp lệ hay một behavior được mở rộng; tránh tạo nhiều contracts mâu thuẫn về cùng endpoint.

### 11.1. Consumer dùng stub trong giai đoạn chuyển tiếp

Checkout 4.2 nên test ít nhất:

- Stub cũ không có `discountMinor`.
- Stub mới có `discountMinor`.
- Null/missing behavior nếu contract cho phép.
- Wrong type hoặc invalid amount bị xử lý đúng.

Stub Runner có thể tải stub artifact theo tọa độ/version. Pin version trong CI để test có thể tái lập; không dùng snapshot mutable làm bằng chứng release cuối cùng.

### 11.2. Không nhầm stub với provider verification

Consumer test với stub chứng minh client hoạt động với contract artifact. Nó không chứng minh Pricing implementation thực sự phát đúng field. Provider generated tests/verification phải chạy trên Pricing thật trong pipeline provider.

## 12. Database migration cũng cần expand-and-contract

Thay đổi contract thường đi kèm thay đổi persistence. Nếu Pricing cần lưu discount, đừng deploy code yêu cầu cột mới trước khi schema database có cột đó.

Ví dụ schema cũ:

~~~sql
CREATE TABLE product_price (
    sku VARCHAR(64) PRIMARY KEY,
    price_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL
);
~~~

Muốn lưu discount, có thể mở rộng:

~~~sql
ALTER TABLE product_price
ADD COLUMN discount_minor BIGINT NULL;
~~~

Đây là bước expand. Cột mới nullable giúp code cũ tiếp tục insert nếu database không có constraint mới. Nhưng phải xem default, trigger, ORM mapping và write paths thực tế.

### 12.1. Trình tự database an toàn

1. **Expand schema:** thêm cột/table/index mới mà code cũ vẫn chạy được.
2. **Deploy compatible code:** code mới có thể đọc cả dữ liệu cũ và mới.
3. **Dual-write hoặc backfill:** ghi dữ liệu mới trong khi giữ dữ liệu cũ nếu cần migration.
4. **Switch reads:** chuyển logic đọc sang representation mới sau khi dữ liệu sẵn sàng.
5. **Stop old writes:** khi không còn code cũ phụ thuộc đường ghi cũ.
6. **Contract schema:** xóa cột/table cũ trong release riêng sau khi xác nhận không còn consumer.

Không gộp drop-column với release đầu tiên có code mới. Nếu rollback code sau khi cột cũ đã bị xóa, phiên bản cũ có thể không khởi động hoặc query fail.

### 12.2. Dual-write cần xử lý lỗi nhất quán

Nếu ghi cả cột cũ và mới:

- Hai giá trị phải được cập nhật trong cùng transaction nếu cùng database.
- Có quy tắc nguồn sự thật khi một ghi thành công và ghi kia thất bại.
- Có metric để phát hiện divergence.
- Backfill phải idempotent và có checkpoint.
- Không để code cũ ghi đè dữ liệu mới bằng giá trị stale.

Dual-write không tự động an toàn chỉ vì hai lệnh SQL cùng nằm trong một method.

## 13. Message contract cũng cần rollout nhiều giai đoạn

Giả sử Checkout phát event `OrderCreated`, Inventory tiêu thụ. Team muốn thêm field `promotionCode`:

1. Consumer Inventory trước tiên phải chấp nhận event thiếu field.
2. Consumer triển khai parser và logic đọc field mới nếu có.
3. Provider Checkout thêm field optional vào event.
4. Provider verification và consumer contract tests xác nhận cả event cũ/mới.
5. Sau khi mọi consumer cần field đã triển khai, provider mới bắt đầu phụ thuộc field đó.
6. Không đổi tên hoặc bỏ field cũ cho tới khi mọi consumer còn hỗ trợ đã chuyển.

### 13.1. Event versioning

Nếu thay đổi không thể tương thích additive, có thể dùng event version mới hoặc destination mới:

~~~text
orders.created.v1
orders.created.v2
~~~

Trong giai đoạn migration, provider có thể publish cả v1 và v2. Consumer chuyển dần sang v2; sau đó v1 chỉ được ngừng khi mọi subscriptions/consumers đã rời khỏi v1.

Cần tránh dual-publish gây xử lý nghiệp vụ hai lần. Dùng event identity/correlation và idempotency để phân biệt cùng một business event được phát ở hai schema versions.

## 14. Rollback và forward recovery

Một migration an toàn phải xác định rollback path trước khi deploy.

### 14.1. Rollback consumer

Nếu Checkout 4.2 có lỗi:

- Có thể rollback về 4.1 nếu Pricing vẫn giữ contract cũ.
- Nếu Pricing đã thêm field mới nhưng không xóa field cũ, Checkout 4.1 vẫn có thể hoạt động.
- Nếu Pricing đã đổi type field cũ hoặc xóa field, rollback consumer có thể fail.

Đây là lý do provider không nên xóa field cũ trong giai đoạn expand.

### 14.2. Rollback provider

Nếu Pricing 3.8 có lỗi:

- Có thể rollback về 3.7 nếu Checkout 4.2 vẫn fallback khi field mới không có.
- Nếu Checkout 4.2 bắt buộc `discountMinor`, provider rollback sẽ làm consumer fail.
- Vì vậy consumer mới phải chịu được provider cũ cho đến khi rollback window kết thúc.

### 14.3. Feature flag và kill switch

Flag có thể tắt behavior mới mà không rollback binary. Tuy nhiên flag không thể khôi phục một field đã bị xóa khỏi API hoặc một column đã bị drop khỏi database.

Dùng flag cho business behavior; dùng expand-and-contract để giữ tương thích schema và wire contract.

### 14.4. Forward recovery

Có lúc rollback không còn an toàn, ví dụ dữ liệu mới đã được ghi và code cũ không hiểu. Khi đó cần forward fix:

- Sửa provider để tiếp tục phục vụ cả contract cũ và mới.
- Khôi phục field/column tương thích.
- Tạm tắt feature flag.
- Deploy consumer parser fix.
- Chạy lại contract verification.
- Chỉ tiếp tục rollout khi compatibility matrix PASS.

Không xóa Pact verification failures hoặc deployment records để làm lịch sử trông sạch hơn.

## 15. Điều kiện dừng rollout

Một rollout nên dừng khi có một trong các tín hiệu:

- `can-i-deploy` FAIL cho version định deploy.
- Provider verification fail với consumer version đang deployed.
- Consumer mới không hoạt động với provider cũ.
- Provider mới làm consumer cũ deserialization fail.
- Tỷ lệ lỗi request/message tăng vượt ngưỡng.
- Giá trị business result sai, ví dụ discount lớn hơn price.
- Field mới thiếu/null ngoài tỷ lệ dự kiến.
- Database dual-write divergence tăng.
- Consumer version inventory chưa đầy đủ.
- Không xác định được provider branch/version đã publish verification.
- Rollback path không còn khả dụng.

Điều kiện dừng cần được định nghĩa trước khi rollout để team không tiếp tục chỉ vì phần lớn instances đã cập nhật.

## 16. Quy trình triển khai theo giai đoạn

~~~mermaid
flowchart TD
  A["Thay đổi contract được đề xuất"] --> B["Inventory consumers và versions"]
  B --> C["Viết compatibility matrix + pact/schema"]
  C --> D["Deploy consumer có fallback"]
  D --> E{"Consumer mới chạy với provider cũ?"}
  E -- "Không" --> X["Dừng; sửa consumer"]
  E -- "Có" --> F["Provider mở rộng, giữ contract cũ"]
  F --> G["Provider verification + can-i-deploy"]
  G --> H{"Các gate PASS?"}
  H -- "Không" --> X
  H -- "Có" --> I["Deploy provider theo canary/rolling"]
  I --> J["Theo dõi lỗi và adoption"]
  J --> K{"Ổn định và đủ coverage?"}
  K -- "Không" --> R["Tắt flag / rollback an toàn"]
  K -- "Có" --> L["Bật behavior mới"]
  L --> M["Xác nhận mọi consumer được hỗ trợ đã migrate"]
  M --> N{"Không còn phụ thuộc contract cũ?"}
  N -- "Không" --> O["Giữ contract cũ và tiếp tục theo dõi"]
  N -- "Có" --> P["Deprecate rồi contract trong release riêng"]
~~~

Mỗi stage nên có deployment record, version identity và telemetry tương ứng.

## 17. Ví dụ ma trận rollout chi tiết

| Stage | Checkout | Pricing | Contract được giữ | Gate để tiếp tục |
| --- | --- | --- | --- | --- |
| 0. Baseline | 4.1 | 3.7 | Cũ | Inventory và Pact relationships đầy đủ |
| 1. Consumer ready | 4.2 fallback | 3.7 | Cũ | Checkout 4.2 pass với stub cũ |
| 2. Provider expand | 4.1/4.2 | 3.8 dual behavior | Cũ + mới | Provider verification và consumer tests PASS |
| 3. Canary | 4.1/4.2 | 3.8 | Cũ + mới | Metrics ổn định, không có parse failures |
| 4. Enable | 4.2 dùng discount | 3.8 | Cũ + mới | Adoption và business metrics PASS |
| 5. Retire old | Versions mới | 3.9 | Mới | Không còn consumer được hỗ trợ dùng contract cũ |
| 6. Contract | Versions mới | 4.0 | Mới | Rollback window và deprecation policy hoàn tất |

Không nhất thiết phải tăng major/minor version theo đúng các con số minh họa. Điều quan trọng là version/build identity phản ánh artifact thực tế và mỗi stage có gate rõ ràng.

## 18. Các lệnh và bằng chứng CI cần lưu

Một pipeline Pact có thể có các bước tương tự:

~~~bash
# Consumer: run tests and publish pact for the built version
./mvnw test

# Provider: verify selected consumer pacts
./mvnw verify

# Before deploying the exact version to an environment
pact-broker can-i-deploy \
  --pacticipant pricing-service \
  --version "$PROVIDER_VERSION" \
  --to-environment production
~~~

Các lệnh trên minh họa thứ tự, không phải cấu hình hoàn chỉnh cho mọi project. Cần truyền Broker URL/credentials và provider version/branch theo integration đang dùng. Không chạy `can-i-deploy` với version khác artifact chuẩn bị deploy.

Một deployment flow thường:

1. Build artifact và ghi commit SHA.
2. Publish pact/verification results.
3. Chạy compatibility gate.
4. Deploy artifact đúng version.
5. Chờ deployment thành công.
6. Record deployment vào Broker.
7. Theo dõi health và rollback nếu cần.

Không record deployment trước khi rollout thực sự hoàn tất. Deployment record là bằng chứng môi trường đã chạy version đó, không phải bước chuẩn bị.

### 18.1. Bằng chứng cần lưu

| Bằng chứng | Dùng để trả lời |
| --- | --- |
| Consumer pact version + branch | Consumer đã yêu cầu behavior nào? |
| Provider verification result | Provider version nào đã pass pact đó? |
| Provider version + branch | Verification chạy trên source/build nào? |
| `can-i-deploy` result | Version có tương thích với environment target tại thời điểm kiểm tra không? |
| Deployment record | Version nào thực sự đã được triển khai? |
| Runtime metrics | Traffic còn dùng version/behavior cũ không? |
| Migration log/checkpoint | Database backfill hoặc dual-write đã hoàn tất đến đâu? |

## 19. Lỗi thường gặp khi rollout theo giai đoạn

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Consumer mới fail với provider cũ | Consumer yêu cầu field mới quá sớm | Thêm fallback hoặc deploy provider expand trước |
| Consumer cũ fail với provider mới | Provider đổi type/xóa field hoặc consumer reject unknown fields | Giữ field cũ; kiểm tra parser strictness |
| Pact pass nhưng production fail | Selectors không bao phủ deployed consumer hoặc runtime config khác | Kiểm tra deployment inventory và can-i-deploy |
| Provider build xanh nhưng release gate fail | Pending failure được phép không chặn build; environment compatibility vẫn fail | Xem verification details và giữ can-i-deploy |
| Provider mới có field nhưng consumer không thấy | Serialization bỏ null hoặc flag chưa bật | Kiểm tra wire JSON và feature configuration |
| Field mới luôn null | Backfill/data source chưa sẵn sàng | Kiểm tra migration và data quality |
| Rollback consumer làm lỗi request | Provider đã xóa contract cũ | Khôi phục compatibility path hoặc forward fix |
| Rollback provider làm consumer mới fail | Consumer mới không fallback | Giữ consumer backward-compatible trong rollback window |
| Một consumer cũ không có Pact | Inventory chỉ dựa trên Broker | Bổ sung access logs, deployment inventory và owner review |
| can-i-deploy PASS nhưng rollout fail | Gate là snapshot tại thời điểm kiểm tra; runtime/environment có thể khác | Theo dõi runtime, giữ rollback và kiểm tra đúng version |
| Dual-write có dữ liệu lệch | Hai writes không atomic hoặc backfill race | Transaction, reconciliation và idempotent backfill |
| Contract cũ bị xóa quá sớm | Dựa vào latest version thay vì deployed versions | Kiểm tra mọi supported/deployed consumer |
| WIP pact bị xem như release approval | Nhầm selection sớm với compatibility gate | Giữ selectors và can-i-deploy cho release |

## 20. Bài tập thực hành

Bạn sở hữu Pricing provider và Checkout consumer. Pricing response hiện có `sku`, `priceMinor`, `currency`. Team muốn thêm `discountMinor`, đồng thời chuẩn bị thay đổi cách lưu discount trong database.

### Phần A — Lập kế hoạch

1. Liệt kê mọi consumer gọi Pricing, bao gồm API, batch và worker.
2. Ghi version đang deployed/released và support window.
3. Xác định consumer có reject unknown JSON fields không.
4. Viết contract cũ và contract mở rộng.
5. Định nghĩa missing/null/zero semantics cho `discountMinor`.
6. Tạo compatibility matrix cho consumer cũ/mới và provider cũ/mới.
7. Xác định điều kiện dừng và rollback path.

### Phần B — Triển khai consumer trước

8. Thêm nullable/optional field vào DTO Checkout.
9. Viết fallback theo business policy.
10. Thêm Pact interaction cho response cũ.
11. Thêm Pact interaction cho response mới.
12. Test missing, null, zero, negative và discount lớn hơn price.
13. Chạy Checkout 4.2 với stub artifact của Pricing 3.7.
14. Deploy Checkout mới với feature flag tắt.

### Phần C — Mở rộng provider

15. Thêm cột `discount_minor` nullable bằng migration expand.
16. Deploy Pricing code có thể đọc cả dữ liệu cũ và mới.
17. Thêm field response mà vẫn giữ các field cũ.
18. Sinh/chạy Spring Cloud Contract provider tests.
19. Chạy Pact provider verification cho consumer versions được hỗ trợ.
20. Publish verification results với provider version/branch đúng.
21. Chạy `can-i-deploy` trước khi deploy provider.
22. Deploy canary và kiểm tra response thực.

### Phần D — Bật và hoàn tất migration

23. Theo dõi tỷ lệ response có field mới và consumer error rate.
24. Bật feature flag theo từng nhóm traffic.
25. Xác minh business totals và rounding.
26. Backfill dữ liệu discount nếu cần.
27. Xác nhận dual-write không divergence.
28. Chuyển toàn bộ consumers được hỗ trợ sang field mới.
29. Xác nhận không còn deployed versions phụ thuộc contract cũ.
30. Deprecate và chỉ loại bỏ legacy path trong release riêng.
31. Chạy lại compatibility gates và lưu deployment records.

**Tiêu chí đạt:** có compatibility matrix; consumer mới hoạt động với provider cũ; provider mới phục vụ consumer cũ; Pact/SCC verification có kết quả gắn với version/branch; `can-i-deploy` được dùng trước rollout; rollback path còn an toàn; legacy contract chỉ bị loại bỏ sau khi có bằng chứng adoption.

## 21. Checklist trước mỗi giai đoạn triển khai

### Contract và ownership

- [ ] Đã xác định provider và mọi consumers liên quan.
- [ ] Đã inventory deployed/released versions, batch jobs và integrations.
- [ ] Đã phân loại thay đổi additive, breaking hoặc semantic.
- [ ] Missing, null, zero và default semantics được ghi rõ.
- [ ] Compatibility matrix bao gồm các cặp version cùng tồn tại trong rollout.
- [ ] Owner và thời hạn migration đã được thống nhất.

### Consumer

- [ ] Consumer mới đọc được response cũ.
- [ ] Consumer mới đọc được response mới.
- [ ] Unknown fields được xử lý theo policy.
- [ ] Pact interactions phản ánh behavior thực sự cần.
- [ ] Fallback không che dữ liệu sai hoặc lỗi nghiệp vụ.
- [ ] Feature flag có kill switch và telemetry.

### Provider

- [ ] Provider mới vẫn đáp ứng contract cũ.
- [ ] Field mới có type/required/nullability rõ ràng.
- [ ] Generated provider tests hoặc Pact verification chạy trên implementation.
- [ ] Stub artifact được version hóa và truy vết.
- [ ] Provider branch/version metadata chính xác.
- [ ] Không xóa field cũ trong cùng release mở rộng.

### CI/CD và deployment

- [ ] Consumer version selectors bao phủ deployed/released versions cần bảo vệ.
- [ ] WIP/Pending không bị dùng thay release compatibility gate.
- [ ] `can-i-deploy` chạy cho đúng artifact version và environment.
- [ ] Deployment record chỉ ghi sau deploy thành công.
- [ ] Runtime metrics theo dõi consumer/provider versions và lỗi contract.
- [ ] Có rollback/forward recovery plan đã kiểm tra.

### Contract phase

- [ ] Không còn deployed consumer phụ thuộc legacy behavior.
- [ ] Support window và external integrations đã được xác nhận.
- [ ] Deprecation đã thông báo và có telemetry.
- [ ] Database/message/API legacy paths có migration hoàn tất.
- [ ] Removal nằm trong release riêng.
- [ ] Compatibility gate và runtime monitoring vẫn hoạt động sau removal.

## Tổng kết

**Thay đổi tương thích cần được triển khai theo thứ tự mà mọi phiên bản cùng tồn tại vẫn giao tiếp được.** Hãy inventory consumers trước, mở rộng provider để giữ contract cũ, triển khai consumer có fallback, rồi bật behavior mới sau khi verification và runtime evidence xác nhận an toàn. Pact Broker giúp quản lý pact versions, provider verification và deployment relationships; Spring Cloud Contract giúp sinh provider tests/stubs; `can-i-deploy` bảo vệ quyết định rollout theo environment. Với database và messaging, áp dụng cùng nguyên tắc expand, migrate, switch rồi contract. Chỉ loại bỏ contract cũ sau khi có bằng chứng mọi consumer còn được hỗ trợ đã chuyển và rollback window đã kết thúc.
