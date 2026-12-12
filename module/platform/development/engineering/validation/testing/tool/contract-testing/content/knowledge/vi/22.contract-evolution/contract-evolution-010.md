# Chiến lược mở rộng - chuyển đổi - thu hẹp

## 1. Vì sao cần tiến hóa hợp đồng theo từng giai đoạn?

Trong hệ thống Java/Spring có nhiều ứng dụng triển khai độc lập, thay đổi API thường không thể phát hành đồng thời ở tất cả consumer và provider. Một provider có thể được cập nhật ngay, nhưng web frontend, mobile app, batch job và dịch vụ nội bộ có lịch release riêng. Trong khoảng thời gian chuyển đổi, nhiều phiên bản consumer vẫn gọi cùng provider.

Nếu provider xóa field hoặc đổi kiểu dữ liệu ngay khi consumer mới đã sẵn sàng, những consumer cũ còn đang hoạt động có thể lỗi. Ngược lại, nếu consumer mới được phát hành trước khi provider hỗ trợ dữ liệu mới, consumer sẽ nhận response thiếu field hoặc gặp status không mong đợi.

Chiến lược **mở rộng - chuyển đổi - thu hẹp (expand–migrate–contract)** giải quyết vấn đề bằng cách chia một thay đổi không tương thích thành các bước nhỏ có thể triển khai độc lập:

1. **Expand (mở rộng):** provider bổ sung cấu trúc hoặc hành vi mới nhưng vẫn giữ khả năng phục vụ cách cũ.
2. **Migrate (chuyển đổi):** consumer được cập nhật dần để sử dụng cách mới; theo dõi các phiên bản còn dùng cách cũ.
3. **Contract (thu hẹp):** chỉ loại bỏ cấu trúc/hành vi cũ sau khi đã xác nhận không còn consumer được hỗ trợ phụ thuộc vào nó.

Trong module **kiểm thử hợp đồng trong Java/Spring**, ta sử dụng Pact, Pact Broker và Spring Cloud Contract để kiểm tra từng giai đoạn. Consumer test mô tả tương tác cần dùng; provider verification kiểm tra implementation; Broker quản lý phiên bản và kết quả; CI/CD điều phối thứ tự triển khai.

Bài học thuộc chương **Tiến hóa hợp đồng**. Ví dụ xuyên suốt gồm:

- `product-provider`: ứng dụng Spring Boot cung cấp API thông tin sản phẩm.
- `checkout-consumer`: ứng dụng Spring Boot gọi API đó để tạo đơn hàng.
- Các consumer khác như `checkout-mobile` và `shipping-service` có thể vẫn dùng phiên bản API cũ.

Sau bài này, bạn có thể lập kế hoạch thay đổi API không làm gián đoạn consumer đang hoạt động, xác định điều kiện vào/ra từng giai đoạn, viết contract tests cho cả cũ và mới, và dùng dữ liệu Pact Broker để quyết định khi nào an toàn xóa phần tương thích cũ.

## 2. Tình huống: đổi cấu trúc Product API

Giả sử provider hiện trả response:

```http
GET /products/sku-42
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "price": 49.90
}
```

Consumer cũ đọc DTO:

```java
public record ProductDto(
        String id,
        String name,
        BigDecimal price
) {}
```

Nhóm muốn đổi API để thể hiện rõ tiền tệ, đồng thời thống nhất tên field giá:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "unitPrice": {
    "amount": 49.90,
    "currency": "USD"
  }
}
```

Consumer mới cần DTO:

```java
public record MoneyDto(
        BigDecimal amount,
        String currency
) {}

public record ProductV2Dto(
        String id,
        String name,
        MoneyDto unitPrice
) {}
```

Đây là thay đổi có khả năng phá vỡ tương thích:

- Consumer cũ đang đọc `price` dưới dạng number.
- Consumer mới đọc `unitPrice.amount` và `unitPrice.currency`.
- Nếu provider xóa `price` ngay, consumer cũ có thể nhận `null` hoặc lỗi deserialize.
- Nếu provider chỉ trả cấu trúc mới, consumer cũ không có logic đọc giá mới.
- Nếu provider trả cả hai nhưng hai field không cùng một nguồn tính toán, giá trị có thể lệch nhau.

Không nên giải quyết bằng cách đổi đồng loạt tất cả ứng dụng trong cùng một lần deploy. Mục tiêu là để provider hỗ trợ cả hai cách trong giai đoạn chuyển đổi, sau đó chuyển từng consumer, rồi mới xóa cách cũ.

## 3. Ba giai đoạn và các điều kiện kiểm soát

| Giai đoạn | Provider | Consumer | Bằng chứng cần có | Điều kiện để chuyển bước |
|---|---|---|---|---|
| Expand | Bổ sung API/field mới, giữ API cũ | Vẫn dùng cách cũ; có thể bắt đầu thử cách mới | Provider verification cho contract cũ và mới; integration tests | Provider phục vụ đồng thời hai cách ổn định |
| Migrate | Duy trì cả cũ và mới | Chuyển dần từng consumer sang cách mới | Consumer Pact/SC Contract mới, provider verification, deployment records | Mọi consumer còn được hỗ trợ đã chuyển hoặc có kế hoạch rõ ràng |
| Contract | Loại bỏ cách cũ sau khi đủ điều kiện | Chỉ dùng cách mới | Không còn consumer deployed/released phụ thuộc cách cũ; verification và release gate phù hợp | Có bằng chứng rằng xóa phần cũ không phá vỡ consumer đang hoạt động |

```mermaid
flowchart LR
    A[Expand<br/>Provider hỗ trợ cũ + mới] --> B[Migrate<br/>Consumer chuyển dần]
    B --> C[Contract<br/>Provider bỏ cách cũ]
    A --> D[Verify contract cũ và mới]
    B --> E[Theo dõi consumer versions]
    E --> F{Còn consumer dùng API cũ?}
    F -->|Có| B
    F -->|Không, đã xác nhận| C
```

Điểm quan trọng là **không chuyển giai đoạn chỉ dựa vào lịch phát hành**. Cần bằng chứng rằng các phiên bản ứng dụng đang chạy đã đạt trạng thái cần thiết. Một consumer mới đã deploy không có nghĩa mọi consumer cũ đã biến mất.

## 4. Giai đoạn Expand: mở rộng provider mà vẫn giữ hành vi cũ

Ở giai đoạn đầu, provider thay đổi response để cung cấp cả field cũ và field mới:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "price": 49.90,
  "unitPrice": {
    "amount": 49.90,
    "currency": "USD"
  }
}
```

Consumer cũ tiếp tục đọc `price`. Consumer mới có thể bắt đầu đọc `unitPrice`. Provider cần bảo đảm hai biểu diễn phản ánh cùng một giá trị nghiệp vụ.

### DTO phía provider

Một response DTO có thể giữ cả hai field:

```java
public record MoneyResponse(
        BigDecimal amount,
        String currency
) {}

public record ProductResponse(
        String id,
        String name,
        BigDecimal price,
        MoneyResponse unitPrice
) {}
```

Mapper nên tạo hai field từ cùng một nguồn dữ liệu và cùng một quy tắc làm tròn:

```java
ProductResponse toResponse(Product product) {
    BigDecimal amount = product.priceAmount();
    String currency = product.currencyCode();

    return new ProductResponse(
            product.id(),
            product.name(),
            amount,
            new MoneyResponse(amount, currency)
    );
}
```

Ví dụ giả định domain đã có amount và currency riêng. Nếu database cũ chỉ lưu một số `price` mà không biết tiền tệ, provider cần xác định currency từ nguồn đáng tin cậy hoặc quy tắc nghiệp vụ trước khi công bố field mới. Không nên tự gán `USD` chỉ để làm test xanh.

### Contract tests trong giai đoạn Expand

Provider cần tiếp tục đáp ứng contract của consumer cũ và bổ sung contract cho consumer mới. Với Pact, có thể tồn tại:

- Contract A: response có `id`, `name` và `price`.
- Contract B: response có `id`, `name` và `unitPrice.amount`/`unitPrice.currency`.

Provider verification phải chạy với cả hai nội dung. Nếu provider bỏ `price` trong khi Contract A vẫn thuộc một consumer đang deployed, verification A phải thất bại.

Với Spring Cloud Contract, provider có thể lưu hai contract DSL tương ứng, sinh test cho cả response cũ và mới. Stub artifact chỉ được phát hành sau khi generated provider tests thành công.

### Kiểm tra các trường hợp dữ liệu

Expand không chỉ thêm field vào một response mẫu. Hãy kiểm tra:

- Giá bằng 0, giá âm bị từ chối theo quy tắc nghiệp vụ, giá có nhiều chữ số thập phân.
- Currency khác nhau và quy tắc scale/rounding tương ứng.
- Sản phẩm không có giá hoặc chưa được định giá.
- Response lỗi, sản phẩm không tồn tại và trạng thái không được phép bán.
- Các endpoint khác cũng trả Product DTO có bị ảnh hưởng không.

Nếu `price` và `unitPrice.amount` được tính bằng hai code path khác nhau, có thể xuất hiện dữ liệu lệch. Hãy dùng một hàm domain/mapping chung để tránh hai nguồn tính toán.

### Điều kiện hoàn thành Expand

Chỉ chuyển sang Migrate khi:

1. Provider build mới đã verify PASS với các contract cũ còn được sử dụng.
2. Contract mới đã được review với consumer và provider verification PASS.
3. Consumer cũ vẫn hoạt động với response có cả field cũ và mới.
4. Dữ liệu mới có nguồn đáng tin cậy và quy tắc mapping rõ ràng.
5. Provider version đã được triển khai an toàn vào môi trường cần chuyển đổi và Broker đã được cập nhật deployment record.

## 5. Giai đoạn Migrate: chuyển consumer từng bước

Khi provider đã hỗ trợ cả hai dạng, consumer có thể chuyển đổi độc lập. Ví dụ:

| Consumer | Trạng thái ban đầu | Thay đổi | Trạng thái đích |
|---|---|---|---|
| `checkout-web` | Đọc `price` | Đổi DTO sang `unitPrice` | Đọc cấu trúc mới |
| `checkout-mobile` | Đọc `price` | Phát hành phiên bản mobile mới | Đọc cấu trúc mới sau khi người dùng cập nhật |
| `shipping-service` | Không dùng giá | Không cần đổi nếu không phụ thuộc field này | Tiếp tục dùng các field liên quan |
| `invoice-service` | Đọc `price` | Chuyển đổi theo lịch riêng | Đọc cấu trúc mới |

Không phải mọi consumer đều phải migrate nếu chúng không sử dụng phần API thay đổi. Điều cần xác nhận là **không còn consumer nào phụ thuộc vào field/hành vi sắp bị xóa**.

### Cập nhật consumer DTO và mapping

Consumer mới chuyển sang:

```java
public record MoneyDto(
        BigDecimal amount,
        String currency
) {}

public record ProductV2Dto(
        String id,
        String name,
        MoneyDto unitPrice
) {}
```

Client có thể giữ nguyên endpoint và HTTP method:

```java
public ProductV2Dto findProduct(String id) {
    return restClient.get()
            .uri("/products/{id}", id)
            .retrieve()
            .body(ProductV2Dto.class);
}
```

Consumer Pact test mới cần thể hiện những field nó thực sự dùng. Nếu consumer chỉ cần `amount` và `currency`, không đưa các field nội bộ không liên quan vào contract. Provider verification với Contract B phải chứng minh provider trả được các field mới.

### Chuyển đổi nhiều consumer versions

Trong thực tế, `checkout-web@web-108` có thể đã migrate, nhưng `checkout-mobile@mobile-42` vẫn dùng field cũ. Mobile app có thể được phát hành nhưng người dùng chưa cập nhật ngay. Do đó, việc một bản mobile mới đã lên store không chứng minh bản cũ không còn gọi API.

Tạo bảng theo dõi migration dựa trên dữ liệu deployment/release và telemetry:

| Consumer/version | Môi trường/trạng thái | Dạng dữ liệu đang dùng | Bằng chứng cần xem |
|---|---|---|---|
| web-108 | Production | `unitPrice` | Pact B đã publish và provider verify |
| mobile-42 | Released, còn hỗ trợ | `price` | Pact A vẫn phải được provider đáp ứng |
| mobile-43 | Released, rollout dần | `unitPrice` | Pact B và tỷ lệ version đang sử dụng |
| invoice-27 | Production | `price` | Pact A hoặc contract tương ứng |

Pact Broker giúp liên kết consumer versions với Pact content, verification results và environment. Tuy nhiên, Broker chỉ phản ánh dữ liệu được publish/record. Với mobile app, cần có chính sách ghi nhận release và thời hạn hỗ trợ; không thể dựa duy nhất vào server deployment.

### Quan sát trước khi xóa field cũ

Ngoài contract tests, nên theo dõi telemetry tại provider:

- Số request theo client/version nếu request có thể nhận diện an toàn.
- Consumer versions còn gửi request sử dụng field/hành vi cũ.
- Lỗi deserialize, HTTP 4xx/5xx và tỷ lệ retry sau khi consumer mới phát hành.
- Những consumer không có version header hoặc không xác định được danh tính.

Telemetry không thay thế Pact, nhưng giúp xác nhận thực tế sử dụng. Nếu provider không phân biệt được client version, cần cải thiện khả năng quan sát trước khi quyết định contract.

### Điều kiện hoàn thành Migrate

Chỉ xem xét Contract khi:

1. Các consumer được hỗ trợ đã chuyển sang cấu trúc mới hoặc có xác nhận chính thức rằng chúng không dùng field cũ.
2. Các consumer versions còn deployed/released được ghi nhận chính xác.
3. Provider verification với contract mới vẫn PASS.
4. Không còn request thực tế phụ thuộc field cũ trong khoảng quan sát phù hợp với chu kỳ sử dụng.
5. Có kế hoạch rollback hoặc tương thích tạm thời nếu phát hiện consumer cũ chưa được nhận diện.

## 6. Giai đoạn Contract: thu hẹp sau khi đã chuyển đổi

Khi đã có đủ bằng chứng, provider mới xóa field `price`:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "unitPrice": {
    "amount": 49.90,
    "currency": "USD"
  }
}
```

Ở giai đoạn này:

- Provider DTO và mapper bỏ field cũ.
- OpenAPI/JSON Schema bỏ `price` khỏi response.
- Contract cũ A được đánh dấu không còn thuộc phạm vi consumer được hỗ trợ sau khi xác nhận retirement.
- Contract mới B tiếp tục được provider verify.
- Consumer tests và release gates kiểm tra các version đang dùng cấu trúc mới.

Không xóa contract A khỏi lịch sử chỉ để làm danh sách test ngắn hơn. Giữ lịch sử Pact/contract và kết quả verification giúp truy vết vì sao API cũ được loại bỏ. Cần cập nhật selectors/policy để hợp đồng của consumer đã retired không còn là điều kiện bắt buộc, nhưng không xóa dữ liệu lịch sử tùy tiện.

### Contract test cần chứng minh điều gì?

Trong build provider chuẩn bị bỏ `price`:

- Provider verification với Contract B phải PASS.
- Nếu Contract A còn được chọn cho consumer deployed/released, provider verification A phải FAIL hoặc cho thấy thay đổi không còn đáp ứng contract cũ. Đây là tín hiệu rằng việc xóa field có tác động.
- Chỉ khi các consumer phụ thuộc A đã được migrate/retire và policy xác nhận, nhóm mới loại A khỏi tập hợp đồng bắt buộc.

Đừng cố làm tất cả verification xanh bằng cách sửa Pact A để bỏ field `price` trong khi consumer cũ vẫn đang dùng. Việc cập nhật contract phải phản ánh thay đổi thực tế của consumer, không phải cách che giấu một breaking change ở provider.

### Điều kiện hoàn thành Contract

1. Không còn consumer version được hỗ trợ/deployed/released cần field cũ.
2. Deployment/release metadata trong Broker phản ánh đúng trạng thái thực tế.
3. Provider mới PASS với tất cả contract mới và các contract cũ còn được yêu cầu.
4. Release gate chấp nhận provider version vào environment đích.
5. Tài liệu API/schema, code, stub artifacts và các consumer tests được cập nhật nhất quán.

## 7. Tổ chức Pact và Pact Broker qua từng giai đoạn

Pact là consumer-driven, vì vậy mỗi consumer tạo contract từ interaction nó thực sự sử dụng. Trong chiến lược expand–migrate–contract, có thể diễn tiến như sau:

```text
Expand:
  checkout-web@web-108      -> Pact A (cũ)
  checkout-web@web-109-rc   -> Pact B (mới)
  product-provider@p205 verifies A PASS, B PASS

Migrate:
  checkout-web@web-110      -> Pact B
  checkout-mobile@mobile-42 -> Pact A (vẫn còn được hỗ trợ)
  invoice-service@inv-27    -> Pact A
  product-provider@p206 verifies A PASS, B PASS

Contract:
  checkout-web@web-110      -> Pact B
  checkout-mobile@mobile-45 -> Pact B
  invoice-service@inv-29    -> Pact B
  old consumer versions retired by policy
  product-provider@p210 verifies B PASS
```

Đây là sơ đồ version giả định, không phải output của Broker. Điểm quan trọng là provider phải duy trì Contract A trong khi còn consumer versions phụ thuộc nó. Chỉ khi quá trình migrate hoàn tất và các version cũ được retirement hợp lệ, provider mới được phép bỏ A.

### Consumer version selectors

Provider verification có thể dùng consumer version selectors để lấy:

- Các consumer versions đang deployed/released theo dữ liệu Broker.
- Latest Pact trên branch chính để phát hiện contract mới.
- WIP/pending Pact theo chính sách nhóm để tiếp nhận thay đổi đang phát triển.

Ví dụ selector mang ý nghĩa lấy các version deployed/released và Pact mới nhất của `main`:

```json
[
  { "deployedOrReleased": true },
  { "branch": "main", "latest": true }
]
```

Đây là cấu trúc minh họa; cách khai báo thực tế phụ thuộc phiên bản Pact JVM/plugin. Không chọn riêng Pact mới nhất nếu còn consumer cũ đang được hỗ trợ. Pending Pact giúp xử lý hợp đồng mới trong quá trình phát triển, nhưng failure vẫn là failure; pending không phải bằng chứng PASS và không cho phép bỏ qua consumer cũ.

### Kiểm tra trước khi triển khai

Sau khi provider verification đã chạy và publish kết quả cho đúng provider version, dùng `can-i-deploy` để hỏi liệu version chuẩn bị deploy có tương thích với các consumer versions trong environment đích hay không.

Ví dụ CLI minh họa:

```bash
pact-broker can-i-deploy \
  --pacticipant "product-provider" \
  --version "$PROVIDER_VERSION" \
  --to-environment "production"
```

Sau khi deploy thành công, ghi nhận deployment:

```bash
pact-broker record-deployment \
  --pacticipant "product-provider" \
  --version "$PROVIDER_VERSION" \
  --environment "production"
```

Lệnh dùng cú pháp shell POSIX và giả định CLI đã được cài, xác thực Broker và nhận version bất biến từ CI. Với PowerShell hoặc phiên bản CLI khác, cú pháp truyền biến/option có thể khác. Không dùng `main` hoặc `latest` làm application version. Consumer và provider đều cần được record theo quy trình sau deploy để Broker biết version nào đang được sử dụng.

**Không bỏ qua gate chỉ vì provider verification xanh.** Nếu selector không lấy Pact A của mobile version còn được hỗ trợ, verification xanh chưa chứng minh provider tương thích với mọi consumer trong production.

## 8. Spring Cloud Contract trong chiến lược tiến hóa

Với Spring Cloud Contract, provider thường quản lý contract DSL cùng repository. Trong giai đoạn Expand, provider có thể duy trì hai contract:

- Contract cũ trả `price`.
- Contract mới trả `unitPrice.amount` và `unitPrice.currency`.

Plugin sinh provider tests cho cả hai. Sau khi implementation đáp ứng cả hai, provider đóng gói stub artifact có version và publish lên Maven repository. Consumer mới tải stub version mới để phát triển; consumer cũ tiếp tục pin stub version phù hợp.

Trong Migrate, consumer lần lượt nâng stub dependency và DTO. Provider giữ cả hai contract cho tới khi consumer cũ không còn được hỗ trợ. Trong Contract, provider xóa contract cũ khỏi tập test hiện hành theo quy trình review và giữ lịch sử Git/artifact để truy vết.

Ví dụ hai contract Groovy rút gọn:

```groovy
// Contract cũ
Contract.make {
    name "product_price_v1"
    request {
        method GET()
        urlPath("/products/sku-42")
    }
    response {
        status OK()
        body(
            id: "sku-42",
            name: "Keyboard",
            price: 49.90
        )
    }
}

// Contract mới
Contract.make {
    name "product_money_v2"
    request {
        method GET()
        urlPath("/products/sku-42")
    }
    response {
        status OK()
        body(
            id: "sku-42",
            name: "Keyboard",
            unitPrice: [
                amount: 49.90,
                currency: "USD"
            ]
        )
    }
}
```

Đây là ví dụ minh họa; cú pháp DSL, vị trí file và cách sinh test/stub phải theo plugin version của dự án. Nếu hai contract cùng request method/path nhưng response khác nhau, hãy xác định cách framework chọn stub mapping và tránh tạo mapping mơ hồ. Có thể dùng versioned path hoặc request matcher/header rõ ràng khi cần phân biệt hai hành vi.

### Phân phối stub theo version

Không ghi đè stub artifact cũ bằng nội dung mới nhưng giữ nguyên tọa độ/version. Consumer cũ cần tái lập test với stub mà nó đã dùng. Ví dụ:

| Artifact stub | Nội dung | Consumer |
|---|---|---|
| `product-provider:1.4.0:stubs` | Contract A, field `price` | Consumer cũ |
| `product-provider:1.5.0:stubs` | Contract A và B trong giai đoạn mở rộng | Consumer đang chuyển đổi |
| `product-provider:2.0.0:stubs` | Chỉ contract B sau khi retire A | Consumer mới |

Version cụ thể là quy ước minh họa; nhóm có thể version độc lập stub artifact, miễn là có quan hệ rõ với contract/provider build. Pin đúng version trong consumer build để test lặp lại được.

## 9. Những cách làm sai thường gặp

| Cách làm sai | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Xóa field cũ cùng lúc thêm field mới | Consumer cũ có thể lỗi ngay khi provider deploy | Expand bằng cách giữ cả hai |
| Chỉ kiểm thử consumer mới nhất | Bỏ sót mobile/service versions còn hoạt động | Verify các Pact deployed/released và Pact mới theo policy |
| Thêm field mới nhưng tính bằng logic khác field cũ | Hai consumer thấy giá trị mâu thuẫn | Dùng chung nguồn dữ liệu và phép tính domain |
| Dùng default tùy tiện cho dữ liệu cũ | Dữ liệu có thể mang ý nghĩa sai | Xác định migration/backfill và semantics trước khi publish |
| Cho rằng mobile version mới phát hành nghĩa là bản cũ biến mất | Người dùng chưa cập nhật vẫn gọi API cũ | Theo dõi release/support window và consumer version |
| Sửa Pact cũ để provider mới PASS | Che giấu việc provider đã phá vỡ consumer cũ | Giữ contract phản ánh consumer đang dùng; thay đổi chỉ sau khi consumer migrate |
| Xóa stub artifact cũ | Consumer build cũ không tái lập được | Giữ artifact theo retention policy và pin version |
| Bỏ qua deployment record | Broker không biết version nào đang chạy | Record deployment/release sau khi rollout thực sự thành công |
| Chuyển Contract khi chỉ dựa trên thời gian | Có thể còn consumer chưa chuyển đổi | Dựa vào bằng chứng version, telemetry và policy hỗ trợ |

## 10. Rollback và các tình huống giữa chừng

Chiến lược ba giai đoạn phải tính đến rollback. Ví dụ provider đã expand, một số consumer đã migrate, nhưng phát hiện lỗi ở `unitPrice`.

### Rollback trong Expand

Nếu provider đã thêm field mới nhưng chưa có consumer nào dùng, có thể rollback code mới hoặc giữ field mới trong response nếu không ảnh hưởng consumer cũ. Cần xác nhận response cũ vẫn đáp ứng contract đã publish.

### Rollback trong Migrate

Nếu `checkout-web` đã chuyển sang B nhưng lỗi ở production, có thể rollback consumer về version dùng A. Provider phải tiếp tục hỗ trợ A trong suốt giai đoạn này. Đây là lý do không nên xóa field cũ quá sớm.

### Rollback sau Contract

Nếu field cũ đã bị xóa và consumer cũ cần quay lại, rollback consumer có thể không còn tương thích. Khi đó cần phục hồi provider version hỗ trợ A hoặc triển khai lại compatibility layer. Không giả định rollback một ứng dụng đơn lẻ luôn an toàn sau khi đã thu hẹp contract.

### Migration dữ liệu

Nếu cấu trúc mới yêu cầu dữ liệu không tồn tại trong schema/database cũ, phải có bước migration/backfill:

1. Thêm cột/bảng mới ở trạng thái có thể cùng tồn tại với cấu trúc cũ.
2. Dual-write hoặc backfill theo quy tắc có thể kiểm chứng.
3. Đối chiếu số lượng, giá trị và tính nhất quán.
4. Chuyển consumer/provider sang đọc cấu trúc mới.
5. Chỉ xóa cột cũ khi không còn code hoặc job nào sử dụng.

Pact bảo vệ HTTP contract, không tự xác nhận database migration đã đầy đủ. Cần migration tests và kiểm tra dữ liệu riêng.

## 11. CI/CD: gate cho từng giai đoạn

Một pipeline có thể chia theo mục tiêu:

```mermaid
flowchart TD
    A[Thay đổi contract] --> B[Review với consumer]
    B --> C[Provider build + generated tests]
    C --> D[Consumer Pact/stub tests]
    D --> E[Publish versioned contract/evidence]
    E --> F[Verify các consumer cũ và mới]
    F --> G[can-i-deploy tới environment]
    G --> H{Compatible?}
    H -->|Có| I[Deploy provider mở rộng]
    H -->|Không| J[Block và sửa]
    I --> K[Consumer migrate từng version]
    K --> L[Theo dõi usage và retirement]
    L --> M{Còn consumer dùng API cũ?}
    M -->|Có| K
    M -->|Không| N[Contract: bỏ API cũ]
    N --> O[Verify contract mới và deploy]
```

Trong Expand:

- Provider generated tests/Pact verification phải PASS với contract cũ và mới.
- Stub artifacts mới được publish với version bất biến.
- Compatibility gate xác nhận provider mới vẫn đáp ứng consumer versions đang chạy.

Trong Migrate:

- Consumer mới chạy test với contract/stub mới và publish Pact/version.
- Provider tiếp tục verify contract cũ và mới.
- Broker deployment/release metadata được cập nhật sau mỗi lần triển khai.
- Theo dõi usage và lỗi ở production.

Trong Contract:

- Chỉ retire contract cũ khi không còn consumer được hỗ trợ phụ thuộc vào nó.
- Provider build phải PASS với tất cả contract còn bắt buộc.
- Gate triển khai kiểm tra đúng environment và application version.
- Giữ artifact/version/history theo chính sách truy vết.

Không dùng một biến pipeline như `API_VERSION=2` để tự kết luận tất cả consumer đã migrate. Version API và version ứng dụng không cho biết chính xác traffic/version đang chạy; cần dữ liệu deployment/release và bằng chứng thực tế.

## 12. Checklist quyết định có thể thu hẹp hay chưa

Trước khi xóa field, endpoint hoặc hành vi cũ, trả lời đầy đủ:

- [ ] Consumer nào đã từng sử dụng contract cũ?
- [ ] Những consumer versions nào còn deployed, released hoặc đang được hỗ trợ?
- [ ] Có mobile app, batch job, scheduled task hoặc client bên ngoài chưa được ghi nhận không?
- [ ] Các consumer đã chuyển sang contract mới hay có xác nhận không cần field cũ?
- [ ] Provider verification đã chạy với tất cả contract mới và contract cũ còn bắt buộc chưa?
- [ ] Pact Broker có deployment/release metadata đúng với môi trường đích không?
- [ ] Telemetry xác nhận không còn request phụ thuộc hành vi cũ trong thời gian quan sát phù hợp chưa?
- [ ] Database, cache, event consumer và job nền có còn đọc/ghi cấu trúc cũ không?
- [ ] Stub artifact và tài liệu API đã có version/retention phù hợp chưa?
- [ ] Có phương án rollback hoặc phục hồi compatibility nếu phát hiện consumer cũ chưa được nhận diện không?

Nếu một câu trả lời quan trọng còn chưa biết, chưa nên thu hẹp. Thiếu dữ liệu không đồng nghĩa không có consumer.

## 13. Bài thực hành với Product API

Thực hành trên `product-provider` và `checkout-consumer`:

1. Tạo Contract A cho response có `id`, `name` và `price`.
2. Viết provider verification và consumer test; publish Pact/verification hoặc sinh generated test/stub tùy công cụ đang học.
3. Thực hiện Expand: provider trả thêm `unitPrice.amount` và `unitPrice.currency` nhưng giữ `price`.
4. Tạo Contract B cho consumer mới; xác minh provider đáp ứng cả A và B.
5. Tạo hai consumer versions: một version tiếp tục dùng A, một version chuyển sang B.
6. Ghi nhận version nào đang deployed/released; kiểm tra provider verification selectors có lấy đủ hai Pact không.
7. Migrate consumer cũ sang B theo từng lần phát hành; theo dõi request và kết quả test.
8. Khi không còn consumer được hỗ trợ dùng A, cập nhật policy và thực hiện Contract bằng cách xóa `price`.
9. Chạy provider verification với tập contract còn bắt buộc, kiểm tra compatibility gate trước deploy.
10. Mô phỏng rollback consumer về A và giải thích vì sao provider phải còn hỗ trợ A cho tới khi migration kết thúc.

### Bảng theo dõi thực hành

| Giai đoạn | Provider version | Consumer/version | Contract cần hỗ trợ | Kết quả verification | Quyết định |
|---|---|---|---|---|---|
| Expand | p205 | web-108 | A và B | Ghi kết quả thực tế | Chỉ deploy khi cả consumer cũ/mới được bảo vệ |
| Migrate | p206 | mobile-42 | A | Ghi kết quả thực tế | Giữ API cũ |
| Migrate | p206 | mobile-43 | B | Ghi kết quả thực tế | Theo dõi rollout |
| Contract | p210 | Các version còn hỗ trợ | B | Ghi kết quả thực tế | Chỉ bỏ A sau khi retirement được xác nhận |

Không điền PASS chỉ vì consumer Pact test với mock server thành công. Cột provider verification phải phản ánh test chạy trên provider implementation thật; quyết định deploy cần dựa trên version và environment thực tế.

## 14. Tự đánh giá

Bạn nắm được chiến lược khi có thể giải thích:

1. Vì sao provider phải giữ field cũ trong giai đoạn Expand?
2. Vì sao việc consumer mới đã deploy không chứng minh consumer mobile cũ đã ngừng sử dụng API?
3. Pact Broker giúp chọn các consumer versions nào để provider verification?
4. Điều kiện nào cho phép loại bỏ contract cũ mà không phá vỡ consumer?
5. Vì sao stub test xanh không thay thế provider verification?
6. Rollback consumer về version cũ có thể thất bại ra sao nếu provider đã vào giai đoạn Contract?

**Điểm cốt lõi:** Expand tạo khả năng mới trong khi giữ tương thích; Migrate chuyển từng consumer và xác nhận các version cũ không còn phụ thuộc; Contract chỉ loại bỏ phần cũ sau khi có bằng chứng. Pact, Pact Broker và Spring Cloud Contract giúp kiểm tra các cam kết ở từng bước, còn deployment metadata và telemetry xác nhận những consumer nào thực sự còn sử dụng API. Nhờ vậy, thay đổi hợp đồng có thể được phát hành theo từng nhóm mà không buộc toàn hệ thống nâng cấp cùng lúc.
