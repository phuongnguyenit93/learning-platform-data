# Hợp đồng theo từng cặp tích hợp khi một provider có nhiều consumer

Một dịch vụ provider có thể phục vụ nhiều consumer với nhu cầu khác nhau. Ví dụ, `catalog-api` cung cấp thông tin sản phẩm cho `web-store`, `pricing-engine` và `warehouse-sync`. Cả ba cùng gọi `GET /products/42`, nhưng mỗi consumer chỉ sử dụng một phần response và có những giả định riêng về dữ liệu. Nếu nhóm provider quản lý một hợp đồng chung quá rộng, thay đổi nhỏ cho một consumer có thể vô tình ảnh hưởng đến hai consumer còn lại. Nếu hợp đồng quá lỏng, thay đổi phá vỡ tích hợp lại không được phát hiện.

Chiến lược phù hợp là mô tả và xác minh hợp đồng theo từng cặp tích hợp consumer-provider. Mỗi cặp ghi lại các tương tác mà consumer đó thực sự sử dụng. Provider vẫn được kiểm tra trên cùng một phiên bản triển khai, nhưng phải đáp ứng tất cả hợp đồng đang có hiệu lực của các consumer liên quan. Với Java/Spring, Pact và Pact Broker hỗ trợ rõ mô hình consumer-driven này; Spring Cloud Contract có thể tổ chức các hợp đồng theo nhóm consumer khi provider là bên quản lý hợp đồng.

## 1. Vì sao cần hợp đồng theo từng cặp?

Trong contract testing, consumer là ứng dụng gọi API hoặc gửi thông điệp; provider là ứng dụng cung cấp API hoặc phát thông điệp. Một dịch vụ có thể giữ cả hai vai trò ở các ranh giới khác nhau. Một **cặp tích hợp** được xác định bởi một consumer participant và một provider participant cụ thể.

Hợp đồng của cặp không nhất thiết chỉ chứa một endpoint. Nó có thể chứa nhiều interaction mà consumer đó sử dụng từ provider: lấy sản phẩm, kiểm tra tồn kho, tạo đơn hàng hoặc xử lý lỗi. Điều quan trọng là mọi interaction trong hợp đồng đều thuộc cùng mối quan hệ consumer-provider và có thể được quản lý theo vòng đời phiên bản của cặp đó.

Xét ví dụ `catalog-api` trả về một sản phẩm:

| Consumer | Mục đích gọi | Dữ liệu consumer phụ thuộc |
|---|---|---|
| `web-store` | Hiển thị trang sản phẩm | `id`, `name`, `available` |
| `pricing-engine` | Tính giá bán | `id`, `price`, `currency` |
| `warehouse-sync` | Đồng bộ kho | `id`, `sku`, `quantityOnHand` |

Provider có thể trả về một response đầy đủ gồm tất cả các trường trên. Tuy nhiên, `web-store` không cần biết `quantityOnHand`; `warehouse-sync` không cần biết tên hiển thị; `pricing-engine` không cần biết trạng thái có thể mua. Hợp đồng của mỗi cặp nên thể hiện đúng phần dữ liệu mà consumer đó sử dụng.

```mermaid
flowchart TD
    A[web-store] -->|Pact: product card| P[catalog-api]
    B[pricing-engine] -->|Pact: product price| P
    C[warehouse-sync] -->|Pact: stock item| P
    P --> V[Provider CI: verify mọi hợp đồng đang hiệu lực]
    V --> R[Pact Broker: kết quả theo từng cặp và phiên bản]
    R --> D[can-i-deploy theo môi trường]
```

Mô hình này giải quyết ba vấn đề:

- **Phân định trách nhiệm:** mỗi consumer sở hữu kỳ vọng về cách nó sử dụng provider; provider chịu trách nhiệm đáp ứng các kỳ vọng đã công bố.
- **Khoanh vùng ảnh hưởng:** thay đổi một trường chỉ ảnh hưởng đến các hợp đồng thực sự phụ thuộc vào trường đó.
- **Có bằng chứng tương thích:** kết quả xác minh được gắn với phiên bản consumer, phiên bản provider và môi trường triển khai.

Hợp đồng theo cặp không có nghĩa provider được phép triển khai riêng từng phiên bản API cho mỗi consumer. Provider vẫn có thể cung cấp một API chung. Các hợp đồng độc lập giúp làm rõ những tập tương tác cần được duy trì đồng thời.

## 2. Xác định đúng ranh giới consumer-provider

Trước khi viết hợp đồng, nhóm cần thống nhất tên participant và phạm vi của từng cặp.

**Consumer participant** nên đại diện cho một ứng dụng hoặc thành phần có vòng đời phát hành và triển khai đủ độc lập để cần được theo dõi riêng. Không nên đặt tên consumer theo endpoint, tên test class hoặc tên nhóm người phát triển. Nếu hai ứng dụng có thể phát hành ở thời điểm khác nhau, chúng thường cần hai danh tính consumer riêng.

**Provider participant** đại diện cho dịch vụ cung cấp giao diện được kiểm thử. Nếu nhiều consumer gọi cùng một `catalog-api`, tất cả hợp đồng cần dùng cùng danh tính provider để hệ thống bằng chứng tập hợp đúng quan hệ.

Ví dụ danh tính:

| Cặp | Consumer participant | Provider participant |
|---|---|---|
| Trang sản phẩm | `web-store` | `catalog-api` |
| Tính giá | `pricing-engine` | `catalog-api` |
| Đồng bộ kho | `warehouse-sync` | `catalog-api` |

Không nên tạo các provider name như `catalog-api-for-web`, `catalog-api-for-pricing` và `catalog-api-for-warehouse` nếu chúng thực sự là cùng một provider được triển khai chung. Làm vậy sẽ chia nhỏ bằng chứng và khiến công cụ khó nhận ra một phiên bản provider có phải đáp ứng mọi consumer hay không.

Ngược lại, nếu hai endpoint có cùng tên nhưng thuộc hai dịch vụ triển khai độc lập, chúng cần danh tính provider riêng. Danh tính phải phản ánh ranh giới triển khai và trách nhiệm vận hành, không chỉ dựa vào URL hoặc tên miền.

Một consumer có thể gọi nhiều provider. Khi đó, mỗi quan hệ được quản lý thành một cặp riêng. Ví dụ `checkout-service` có thể có hợp đồng với `catalog-api`, `payment-api` và `delivery-api`. Một thay đổi ở `catalog-api` chỉ cần đánh giá những hợp đồng thuộc quan hệ với provider đó, nhưng pipeline tổng thể của consumer vẫn phải kiểm tra mọi phụ thuộc bắt buộc trước khi triển khai.

## 3. Viết contract riêng cho từng consumer bằng Pact

Pact tạo hợp đồng từ các test của consumer. Mỗi consumer chạy test trước mock provider, mô tả request và response cần thiết, sau đó publish pact với tên consumer và provider đã thống nhất.

Trong ví dụ, hai consumer cùng gọi `GET /products/42`, nhưng kiểm tra các trường khác nhau. Các đoạn mã sau minh họa phần định nghĩa interaction; import và cấu hình Pact JUnit 5 được lược bỏ để tập trung vào cấu trúc hợp đồng.

Hợp đồng của `web-store`:

```java
@Pact(consumer = "web-store")
RequestResponsePact productCard(PactDslWithProvider builder) {
    return builder
        .given("product 42 is published")
        .uponReceiving("a request for a product card")
            .method("GET")
            .path("/products/42")
        .willRespondWith()
            .status(200)
            .body(new PactDslJsonBody()
                .stringType("id", "42")
                .stringType("name", "Coffee Grinder")
                .booleanType("available", true))
        .toPact();
}
```

Hợp đồng của `pricing-engine`:

```java
@Pact(consumer = "pricing-engine")
RequestResponsePact productPrice(PactDslWithProvider builder) {
    return builder
        .given("product 42 has an active price")
        .uponReceiving("a request for product pricing")
            .method("GET")
            .path("/products/42")
        .willRespondWith()
            .status(200)
            .body(new PactDslJsonBody()
                .stringType("id", "42")
                .decimalType("price", 89.90)
                .stringValue("currency", "USD"))
        .toPact();
}
```

Hai pact có cùng provider name là `catalog-api`, nhưng consumer name và kỳ vọng dữ liệu khác nhau. Nếu `catalog-api` trả về một JSON có đủ `id`, `name`, `available`, `price` và `currency`, provider có thể đáp ứng cả hai hợp đồng.

Một số quy tắc thiết kế cần giữ:

- Mỗi consumer chỉ khai báo những interaction mà mã của nó thực sự gọi. Không sao chép toàn bộ response schema của provider vào mọi pact.
- Dùng matcher kiểu dữ liệu hoặc định dạng cho giá trị biến động mà consumer không phụ thuộc vào nội dung cụ thể. Dùng giá trị chính xác khi hành vi của consumer phụ thuộc vào giá trị đó.
- Nếu cùng một consumer gọi nhiều endpoint của provider, có thể đưa các interaction đó vào cùng pact của cặp.
- Nếu một interaction cần nhiều trạng thái, mô tả từng trạng thái riêng. Không gom các trường hợp thành một response mẫu mơ hồ.
- Giữ tên consumer, provider và version nhất quán giữa test, publish, provider verification và lệnh kiểm tra triển khai.

Một hợp đồng theo cặp phản ánh **cách consumer sử dụng API**, không phải toàn bộ thiết kế API. Nếu provider thêm một trường mới mà consumer không quan tâm, hợp đồng của consumer đó thường không cần thay đổi. Nếu provider xóa trường mà consumer phụ thuộc, chính hợp đồng đó phải làm lộ ra sự không tương thích.

## 4. Xác minh một provider với nhiều pact

Consumer test chỉ chứng minh client hoạt động với mock response được mô tả. Provider CI cần xác minh phiên bản ứng dụng thật với tất cả pact có liên quan.

Ví dụ, một build của `catalog-api` phải được kiểm tra với:

1. Pact của `web-store`.
2. Pact của `pricing-engine`.
3. Pact của `warehouse-sync`.

Các pact được xác minh trên cùng provider build. Kết quả phải được publish gắn với version cụ thể của provider. Nếu một pact thất bại, provider build chưa có bằng chứng đáp ứng toàn bộ tập hợp hợp đồng đang được chọn để xác minh.

Với Pact JVM và JUnit 5, test phía provider có thể dùng `@Provider`, `@PactBroker` và `PactVerificationInvocationContextProvider`. Phần khung dưới đây minh họa cách chạy từng interaction được tải từ Broker:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
@Provider("catalog-api")
@PactBroker
class CatalogProviderPactTest {

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product 42 is published")
    void product42IsPublished() {
        // Tạo fixture sản phẩm 42 trong database kiểm thử.
    }

    @State("product 42 has an active price")
    void product42HasAnActivePrice() {
        // Tạo sản phẩm và dữ liệu giá cần thiết cho interaction.
    }
}
```

Cấu hình Broker cần chỉ định nguồn pact và các consumer version cần xác minh. Trong thực tế, nhóm thường chọn các phiên bản thuộc branch đang phát triển và các phiên bản đã triển khai hoặc phát hành còn liên quan. Cách chọn phải bảo đảm không bỏ qua consumer đang chạy ở production chỉ vì branch của consumer đã cũ hoặc không còn được cập nhật.

Provider verification cần xử lý provider state một cách xác định. Một state như `product 42 is published` phải tạo ra đúng dữ liệu mà interaction yêu cầu. Nếu hai consumer cần cùng trạng thái nghiệp vụ, có thể dùng chung state handler. Nếu hai consumer cần điều kiện khác nhau, hãy đặt tên state thể hiện điều kiện đó, ví dụ `product 42 has an active price` hoặc `product 42 is visible to retail channel`.

Không nên dựa vào thứ tự các interaction để chuẩn bị dữ liệu. Mỗi state handler cần chạy độc lập, có thể lặp lại và không để dữ liệu của consumer trước ảnh hưởng đến consumer sau. Database, clock, mã ngẫu nhiên và dịch vụ phụ trợ cần được cô lập hoặc kiểm soát trong môi trường test.

### Chọn pact nào cần xác minh?

Provider không nhất thiết phải xác minh mọi pact từng được publish trong toàn bộ lịch sử. Một consumer có thể có nhiều version và nhiều branch. Nếu chỉ xác minh pact mới nhất toàn cục, pipeline có thể bỏ sót một version vẫn đang chạy ở production. Nếu xác minh tất cả version lịch sử, pipeline sẽ tốn thời gian và có thể thất bại vì những hợp đồng đã hết hiệu lực.

Với Pact Broker, cấu hình consumer version selectors để chọn tập pact có ý nghĩa, thường gồm:

- Pact của các branch đang được phát triển mà nhóm muốn kiểm tra sớm.
- Pact của các consumer version đang được triển khai hoặc phát hành tại những môi trường cần bảo vệ.
- Pact mới được publish để phát hiện sớm yêu cầu tích hợp mà provider chưa đáp ứng.

Cấu hình cụ thể phụ thuộc chiến lược branch và phát hành của tổ chức. Cần xác định rõ môi trường nào đang được bảo vệ, version nào được xem là còn hoạt động và ai chịu trách nhiệm ngừng theo dõi một consumer đã ngừng triển khai. Khi thay đổi selector, hãy kiểm tra rằng các consumer đang chạy trong môi trường quan trọng vẫn nằm trong tập được xác minh.

## 5. Dùng Pact Broker để quản lý ma trận tương thích

Pact Broker lưu pact theo consumer version và provider version, đồng thời lưu kết quả provider verification và thông tin triển khai. Nhờ đó, một provider có nhiều consumer được biểu diễn thành nhiều quan hệ tương thích độc lập.

Ví dụ ma trận đơn giản:

| Consumer version | Provider version | Kết quả xác minh |
|---|---|---|
| `web-store@a12f` | `catalog-api@c91d` | Thành công |
| `pricing-engine@b34e` | `catalog-api@c91d` | Thành công |
| `warehouse-sync@d56a` | `catalog-api@c91d` | Thất bại |

Trong ví dụ, provider version `c91d` đáp ứng hai consumer nhưng không đáp ứng `warehouse-sync`. Kết quả này không có nghĩa mọi consumer đều hỏng hoặc mọi API của provider đều sai. Nó chỉ ra đúng cặp có interaction không tương thích và cho phép nhóm điều tra pact tương ứng.

Các version phải là định danh bất biến, thường dùng Git SHA hoặc version build duy nhất. Không dùng `latest` làm version kiểm thử vì nhãn đó có thể trỏ tới artifact khác ở thời điểm khác. Branch giúp phân loại luồng phát triển; version bất biến giúp truy vết chính xác build đã tạo ra bằng chứng.

### Kiểm tra trước triển khai

`can-i-deploy` hỏi Broker liệu một participant version có thể triển khai vào môi trường đích dựa trên các quan hệ tương thích đã biết hay không.

Khi triển khai provider, cần kiểm tra provider version với các consumer version đang được ghi nhận trong môi trường đó:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-api \
  --version "$GIT_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Khi triển khai một consumer, kiểm tra version consumer với provider version đang được triển khai trong môi trường đích:

```bash
pact-broker can-i-deploy \
  --pacticipant web-store \
  --version "$GIT_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Sau khi triển khai thành công, pipeline cần ghi nhận deployment vào Broker để những lần kiểm tra sau biết chính xác version nào đang chạy ở môi trường đó. Nếu publish pact nhưng không publish kết quả provider verification, hoặc triển khai mà không ghi nhận deployment, ma trận tương thích sẽ thiếu dữ liệu và quyết định có thể không phản ánh trạng thái thực tế.

Kết quả `can-i-deploy` chỉ có ý nghĩa khi Broker có đủ pact, verification result, version và deployment record liên quan. Nó không thay thế kiểm thử chức năng hoặc kiểm thử toàn luồng; nó cung cấp cổng kiểm tra tương thích giữa các participant đã khai báo.

## 6. Tổ chức hợp đồng theo consumer với Spring Cloud Contract

Spring Cloud Contract (SCC) thường theo hướng provider-driven: nhóm provider quản lý contract và dùng định nghĩa đó để sinh provider test cùng stub artifact cho consumer. Khi một provider có nhiều consumer, nhóm vẫn cần thể hiện rõ hợp đồng nào phục vụ consumer nào.

Một cấu trúc repository có thể tổ chức theo nhóm consumer:

```text
catalog-api/
  src/
    test/
      resources/
        contracts/
          web-store/
            product-card.groovy
          pricing-engine/
            product-price.groovy
          warehouse-sync/
            stock-item.groovy
```

Đây là cách tổ chức hợp đồng ở mức repository; cấu hình SCC của dự án cần trỏ tới thư mục contract tương ứng. Từ các định nghĩa này, SCC sinh provider test để xác minh các tương tác. Khi build stub artifact, nhóm cần xác định consumer nào được phép hoặc dự kiến dùng tập stub nào. Có thể phân phối một artifact chứa toàn bộ stub của provider nếu đó là chính sách chung, hoặc cấu hình các nhóm artifact/classifier riêng khi cần ranh giới phân phối rõ hơn.

Ví dụ contract cho `web-store`:

```groovy
Contract.make {
    description "web-store reads a product card"

    request {
        method GET()
        urlPath("/products/42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "42",
            name: "Coffee Grinder",
            available: true
        )
    }
}
```

Contract cho `pricing-engine` có thể mô tả cùng endpoint nhưng response và state phù hợp với yêu cầu tính giá:

```groovy
Contract.make {
    description "pricing-engine reads an active product price"

    request {
        method GET()
        urlPath("/products/42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "42",
            price: 89.90,
            currency: "USD"
        )
    }
}
```

Hai contract cần được provider test xác minh trên ứng dụng thật. Consumer có thể dùng Stub Runner để tải stub artifact phù hợp và kiểm tra cách tích hợp. Tuy nhiên, việc đặt file trong folder `web-store` hoặc `pricing-engine` tự nó không tạo ra một participant hay ma trận tương thích riêng như Pact Broker. Nhóm phải thiết kế quy tắc đóng gói, versioning và phân phối artifact để consumer lấy đúng stub set.

SCC phù hợp khi provider là chủ sở hữu hợp đồng chính thức và muốn quản lý thay đổi tập trung. Nếu tổ chức cần theo dõi rõ từng consumer version, từng pact và từng kết quả xác minh theo quan hệ consumer-provider, Pact Broker cung cấp mô hình đó trực tiếp hơn. Dù chọn công cụ nào, mỗi nhóm consumer vẫn cần được nhận diện rõ để không vô tình gộp các yêu cầu khác nhau thành một hợp đồng chung.

## 7. Xử lý thay đổi khi nhiều consumer cùng phụ thuộc

Khi provider thay đổi, câu hỏi cần đặt ra là consumer nào thực sự phụ thuộc vào phần bị thay đổi. Hợp đồng theo cặp giúp trả lời câu hỏi đó bằng các interaction cụ thể.

| Thay đổi của provider | Consumer có thể bị ảnh hưởng | Cách xử lý |
|---|---|---|
| Xóa `name` khỏi response | `web-store` nếu đang hiển thị tên | Giữ trường cũ trong giai đoạn chuyển tiếp hoặc cập nhật consumer trước |
| Đổi `price` từ số sang chuỗi | `pricing-engine` | Thống nhất schema mới và phối hợp phát hành |
| Đổi `quantityOnHand` thành cấu trúc lồng nhau | `warehouse-sync` | Cập nhật mapper và hợp đồng của consumer kho |
| Thêm trường `imageUrl` | Consumer nào bắt đầu sử dụng trường mới | Thường có thể mở rộng tương thích nếu consumer cũ bỏ qua |
| Bắt buộc header `X-Channel` | Mọi consumer chưa gửi header | Cho phép chuyển tiếp hoặc triển khai consumer theo lộ trình |

Không nên kết luận một thay đổi an toàn chỉ vì một pact vẫn đạt. Nếu `web-store` không dùng `price`, pact của nó có thể không phát hiện việc provider làm hỏng dữ liệu giá. Cần xác minh tất cả pact liên quan đến provider, sau đó đọc kết quả theo từng cặp.

Khi cần breaking change, có thể dùng lộ trình mở rộng rồi loại bỏ:

1. Provider bổ sung hành vi mới trong khi vẫn hỗ trợ hành vi cũ.
2. Các consumer được cập nhật theo thứ tự có thể kiểm soát.
3. Consumer publish hợp đồng mới và provider xác minh các tương tác mới.
4. Kiểm tra Broker để xác nhận không còn consumer version đang triển khai phụ thuộc vào hành vi cũ.
5. Chỉ loại bỏ hành vi cũ sau khi các môi trường liên quan đã chuyển đổi.

Nếu hai consumer có yêu cầu mâu thuẫn mà provider không thể đáp ứng cùng lúc, nhóm cần xem lại thiết kế API. Có thể dùng endpoint versioning, content negotiation, header có ngữ nghĩa rõ ràng hoặc tách trách nhiệm thành các API khác nhau. Không nên âm thầm tạo response đặc biệt theo consumer nếu quy tắc đó không được mô tả, kiểm thử và vận hành rõ ràng.

## 8. Những lỗi thiết kế thường gặp

**Gộp nhiều consumer thành một consumer giả.** Cách này làm Broker hiểu sai vòng đời phiên bản. Một consumer có thể đã triển khai version mới trong khi consumer khác vẫn chạy version cũ; một danh tính chung không thể biểu diễn chính xác sự khác biệt đó. Hãy dùng participant riêng cho từng ứng dụng có vòng đời độc lập.

**Tạo provider name riêng cho từng consumer dù cùng một dịch vụ.** Điều này chia nhỏ bằng chứng và khiến một provider build không được nhìn nhận là cùng một phiên bản phải đáp ứng tất cả quan hệ. Dùng một provider identity chung khi cùng một dịch vụ triển khai phục vụ các consumer đó.

**Sao chép toàn bộ response schema vào mọi pact.** Consumer có thể bị ảnh hưởng bởi thay đổi trường mà nó không sử dụng. Giới hạn mỗi contract vào phần request/response có ý nghĩa với consumer; dùng schema contract tổng thể hoặc tài liệu API cho mục đích mô tả đầy đủ bề mặt API.

**Chỉ verify pact mới nhất.** Consumer version cũ có thể vẫn chạy ở production. Chọn pact dựa trên branch và trạng thái triển khai/phát hành, không chỉ dựa vào thời điểm publish gần nhất.

**Chỉ chạy provider verification khi provider có commit.** Consumer có thể publish interaction mới mà provider chưa kiểm tra. Cần kích hoạt verification khi pact mới được publish và khi provider thay đổi.

**Dùng chung dữ liệu kiểm thử giữa các consumer.** Một state handler có thể ghi đè dữ liệu mà interaction khác cần. Tạo fixture độc lập, dọn dữ liệu nhất quán và tránh phụ thuộc thứ tự test.

**Coi stub test là bằng chứng provider tương thích.** Consumer chạy với stub chỉ chứng minh cách consumer tương tác với stub. Provider vẫn cần chạy verification trên ứng dụng thật để chứng minh nó đáp ứng hợp đồng.

**Không ghi nhận deployment.** Broker không thể biết version nào đang chạy ở môi trường nếu pipeline bỏ qua deployment record. Khi đó, cổng tương thích có thể thiếu thông tin để đánh giá các consumer đang hoạt động.

## 9. Quy trình triển khai chiến lược hợp đồng theo cặp

Một quy trình có thể áp dụng cho nhóm Java/Spring như sau:

1. **Lập danh sách quan hệ tích hợp.** Ghi nhận consumer participant, provider participant, môi trường triển khai và các endpoint hoặc message mà cặp sử dụng.
2. **Chốt danh tính participant.** Đảm bảo tên consumer và provider ổn định giữa code, CI và Broker.
3. **Viết contract ở phía consumer hoặc provider.** Với Pact, mỗi consumer tạo pact riêng cho provider. Với SCC, provider tổ chức contract theo consumer hoặc nhóm tương tác có chủ sở hữu rõ.
4. **Chạy test phía consumer.** Xác minh mã client tạo request và xử lý response theo kỳ vọng.
5. **Publish contract và version.** Dùng Git SHA hoặc version build bất biến; lưu branch để chọn pact phù hợp.
6. **Chạy provider verification.** Tải các contract đang hiệu lực, chuẩn bị state độc lập và xác minh trên cùng provider build.
7. **Publish kết quả.** Gắn verification result với đúng provider version và contract.
8. **Kiểm tra trước triển khai.** Dùng ma trận tương thích hoặc artifact stub đã ghim version để quyết định có thể triển khai hay không.
9. **Ghi nhận deployment.** Cập nhật môi trường trong Broker sau khi triển khai thành công.
10. **Rà soát quan hệ đã ngừng hoạt động.** Khi consumer được retire, cập nhật trạng thái triển khai/phát hành để selector không tiếp tục xem nó là một consumer đang hoạt động.

Với provider có nhiều consumer, provider pipeline nên có một bước tổng hợp kết quả theo từng cặp. Báo cáo cần chỉ rõ consumer nào đạt, consumer nào thất bại, interaction nào không khớp và provider version đang được kiểm tra. Điều này giúp nhóm phụ trách đúng consumer phối hợp với nhóm provider mà không phải suy luận từ một thông báo lỗi chung.

## 10. Checklist cho một provider phục vụ nhiều consumer

- [ ] Mỗi consumer có vòng đời triển khai độc lập có participant identity riêng.
- [ ] Tất cả hợp đồng của cùng một provider dùng chung provider identity.
- [ ] Mỗi pact chỉ chứa các interaction mà consumer tương ứng thực sự sử dụng.
- [ ] Các interaction có mô tả và provider state rõ ràng.
- [ ] Provider CI xác minh toàn bộ pact đang hiệu lực trên cùng provider build.
- [ ] Consumer version và provider version là định danh bất biến.
- [ ] Selector giữ lại pact của consumer version đang triển khai hoặc phát hành ở môi trường cần bảo vệ.
- [ ] Pact mới có thể kích hoạt provider verification.
- [ ] State handler độc lập, lặp lại được và dữ liệu kiểm thử được cô lập.
- [ ] `can-i-deploy` kiểm tra đúng participant version và môi trường đích.
- [ ] Pipeline ghi nhận deployment sau khi triển khai thành công.
- [ ] Breaking change được đánh giá theo từng cặp và có lộ trình chuyển đổi cho consumer còn hoạt động.

Hợp đồng theo từng cặp giúp một provider phục vụ nhiều consumer mà vẫn kiểm soát được kỳ vọng và rủi ro của từng tích hợp. Mỗi consumer mô tả phần giao diện mà nó thực sự sử dụng; provider xác minh tất cả hợp đồng còn hiệu lực trên phiên bản build của mình; Broker lưu bằng chứng theo version và môi trường. Với Pact, quan hệ consumer-provider và ma trận tương thích được biểu diễn trực tiếp. Với Spring Cloud Contract, provider có thể tổ chức contract và stub theo nhóm consumer, đồng thời cần quy định rõ cách đóng gói và phân phối. Khi danh tính, version, state và deployment record được quản lý nhất quán, thay đổi ở một consumer hoặc provider có thể được đánh giá đúng phạm vi trước khi phát hành.

