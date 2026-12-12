# Pact Broker lưu trữ và kết nối những bằng chứng nào?

Khi tách một hệ thống thành các microservices, các nhóm có thể phát hành độc lập. Nhưng **phát hành độc lập không đồng nghĩa với bỏ qua tương thích**: một phiên bản `order-service` có thể trông đợi field `priceMinor` mà phiên bản `catalog-service` hiện đang chạy chưa cung cấp. Kiểm thử Pact giúp phát hiện sự lệch này; **Pact Broker** giúp lưu và liên kết bằng chứng để trả lời câu hỏi: “Có thể đưa *phiên bản cụ thể này* lên *môi trường cụ thể kia* mà không phá vỡ các hợp đồng đang cần hỗ trợ hay không?”

Pact Broker **không phải** đơn thuần là nơi tải lên file JSON Pact. Nó lưu thông tin về các ứng dụng tham gia hợp đồng (*pacticipants*), các phiên bản, nội dung Pact, kết quả xác minh provider, nhánh, trạng thái triển khai/phát hành và các quan hệ giữa chúng. Khi được cấp thông tin đúng, Broker có thể dùng những quan hệ ấy tạo ra **ma trận tương thích** và hỗ trợ cổng phát hành `can-i-deploy`.

Bài này giải thích **bằng chứng nào được lưu, bằng chứng nào chỉ được liên kết, ai tạo ra chúng, chúng liên quan với nhau ra sao, và còn thiếu gì để ra quyết định an toàn**. Ví dụ dùng hệ sinh thái Java/Spring với Pact JVM, Pact Broker, Spring Cloud Contract và CI/CD. Mục tiêu là hiểu mô hình bằng chứng, không chỉ nhớ tên các lệnh.

## 1. Vì sao một kết quả test “xanh” là chưa đủ?

Giả sử:

- `order-service` gọi `GET /api/products/KB-42` của `catalog-service`.
- `order-service@o-101` cần response có `price`.
- `order-service@o-102` chuyển sang dùng `priceMinor`.
- `catalog-service@c-201` chỉ trả `price`.
- `catalog-service@c-202` trả cả `price` và `priceMinor`.

Một nhà phát triển chạy test cho `catalog-service@c-201` và báo: “Provider verification đã PASS.” Vấn đề là **PASS với hợp đồng nào?**

`catalog-service@c-201` có thể PASS với Pact của `order-service@o-101` nhưng FAIL với Pact của `order-service@o-102`. Nếu không biết consumer version, nội dung Pact, provider version và môi trường đích, chữ PASS không đủ để quyết định triển khai.

Ví dụ ma trận do con người hình dung:

| Consumer version / yêu cầu | `catalog@c-201` | `catalog@c-202` |
|---|---|---|
| `order@o-101`: cần `price` | PASS | PASS |
| `order@o-102`: cần `priceMinor` | FAIL | PASS |

Đây là ví dụ minh họa: PASS/FAIL thực tế phải đến từ **provider verification** trên những Pact tương ứng.

Bài toán của Pact Broker là **nối được từng kết quả với đúng cặp phiên bản và nội dung hợp đồng**, sau đó sử dụng thông tin môi trường để đánh giá phiên bản nào thực sự cần tương thích với phiên bản nào.

## 2. Mô hình bằng chứng cốt lõi của Pact Broker

Có thể hình dung Broker như một **đồ thị chứng cứ** thay vì một thư mục chứa các file Pact rời rạc:

```mermaid
flowchart TD
    C["Pacticipant: order-service"]
    CV["Consumer version: o-102"]
    P["Pact content: order → catalog"]
    PR["Pacticipant: catalog-service"]
    PV["Provider version: c-202"]
    V["Provider verification: PASS"]
    D1["Deployment: order o-102 → staging"]
    D2["Deployment: catalog c-202 → staging"]
    G["can-i-deploy: đánh giá tổ hợp phiên bản"]

    C --> CV
    CV -->|"công bố"| P
    PR --> PV
    P --> V
    PV --> V
    CV --> D1
    PV --> D2
    V --> G
    D1 --> G
    D2 --> G
```

Các nhóm dữ liệu quan trọng:

1. **Pacticipants và versions:** các ứng dụng tham gia hợp đồng, cùng những phiên bản xác định của chúng.
2. **Pact content:** những kỳ vọng consumer công bố cho một provider, bao gồm các interactions và matching rules.
3. **Verification results:** kết quả provider đã xác minh một nội dung Pact theo những phiên bản liên quan; thường là PASS/FAIL kèm metadata hữu ích.
4. **Branches:** quan hệ version–branch, giúp xác định luồng phát triển và lựa chọn Pact cần verify.
5. **Deployments/releases:** thông tin version nào đã triển khai vào một environment, hoặc thông tin phát hành theo cơ chế tương ứng.
6. **Compatibility matrix:** kết quả suy ra từ Pact và verification để hỗ trợ câu hỏi tương thích giữa các versions.
7. **Thông báo/sự kiện tích hợp:** webhook và các cơ chế liên quan giúp kích hoạt pipeline khi Pact hoặc verification thay đổi.

Broker có thể có metadata, lịch sử và các API bổ sung tùy phiên bản triển khai. Nhưng **không nên nhầm bản ghi “đã verify thành công” với việc Broker lưu đầy đủ mọi log, database fixture, HTTP trace, message delivery hay toàn bộ kiểm thử hệ thống**. Những thứ đó thường thuộc công cụ kiểm thử và CI/observability khác.

## 3. Bằng chứng thứ nhất: ai tham gia hợp đồng và là phiên bản nào?

### 3.1. Pacticipant là định danh ứng dụng

`Pacticipant` là tên dịch vụ/ứng dụng trong một quan hệ Pact. Ví dụ:

```text
Consumer pacticipant: order-service
Provider pacticipant: catalog-service
```

Nếu `order-service` tiêu thụ event `InventoryReserved` do `inventory-service` phát, quan hệ Pact thứ hai có thể là:

```text
Consumer pacticipant: order-service
Provider pacticipant: inventory-service
```

Vai trò **consumer/provider phụ thuộc vào ranh giới giao tiếp**, không phải nhãn cố định cho toàn hệ thống.

Với HTTP, consumer gửi request và provider trả response. Với Pact message consumer-driven, consumer thường là **bên nhận và xử lý message**, provider là **bên tạo message**. Broker lưu quan hệ Pact theo các tên được công bố; nó không tự suy ra sơ đồ hệ thống từ tên Kafka topic hay HTTP route.

### 3.2. Version phải nhận diện một build

Ví dụ các versions:

```text
order-service:
  o-101  -> Git commit a41d3b...
  o-102  -> Git commit c75e91...

catalog-service:
  c-201  -> Git commit b1930f...
  c-202  -> Git commit d741ae...
```

Trong hệ thống thật, dùng commit SHA, build ID bất biến hoặc một chuỗi version ánh xạ rõ tới artifact/digest đã kiểm thử. Không nên dùng `latest` hay chỉ `main` làm version duy nhất vì chúng thay đổi theo thời gian.

**Branch không phải version.** Hai bản build khác nhau trên branch `main` vẫn là hai versions khác nhau. **Environment không phải version:** cùng một artifact có thể được triển khai từ staging sang production mà không đổi version.

Nếu provider verification chạy trên build `c-202` nhưng result được publish dưới `c-201`, đồ thị bằng chứng đã sai ngay từ gốc. Pact Broker không có cách tự chứng minh commit SHA bạn truyền vào thật sự là commit đang chạy trong JVM; **CI phải tạo metadata đáng tin cậy và thống nhất với artifact được phát hành**.

## 4. Bằng chứng thứ hai: nội dung Pact consumer đã công bố

Một Pact mô tả **yêu cầu mà consumer phụ thuộc**. Với HTTP, interaction có thể bao gồm:

- Request method, path, query, headers và body cần thiết.
- Provider state cần chuẩn bị trước tương tác.
- Response status, headers, body và các matching rules.
- Metadata về specification cùng những khả năng liên quan của Pact.

Ví dụ một tương tác minh họa:

```json
{
  "consumer": { "name": "order-service" },
  "provider": { "name": "catalog-service" },
  "interactions": [
    {
      "description": "read product KB-42",
      "providerStates": [
        { "name": "product KB-42 exists" }
      ],
      "request": {
        "method": "GET",
        "path": "/api/products/KB-42"
      },
      "response": {
        "status": 200,
        "headers": {
          "Content-Type": "application/json"
        },
        "body": {
          "sku": "KB-42",
          "priceMinor": 129000,
          "currency": "VND"
        }
      }
    }
  ],
  "metadata": {
    "pactSpecification": { "version": "3.0.0" }
  }
}
```

Đây là JSON **giản lược để mô tả cấu trúc**, không phải file Pact được tạo tự động đầy đủ. Với các matcher phức tạp, Pact sẽ có thông tin matching rules, generators hoặc metadata khác theo Pact specification. Không nên soạn hoặc sửa JSON Pact bằng tay để làm provider test xanh.

**Ai tạo bằng chứng này?** Consumer test của `order-service` dùng Pact mock server để kiểm tra client thực của mình và xuất Pact. Sau đó pipeline publish Pact cùng **consumer version**.

Với Pact JVM consumer test, một interaction được công bố bằng DSL tương tự:

```java
@Pact(consumer = "order-service", provider = "catalog-service")
public RequestResponsePact productLookup(
        PactDslWithProvider builder) {
    return builder
        .given("product KB-42 exists")
        .uponReceiving("read product KB-42")
        .path("/api/products/KB-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "KB-42")
            .integerType("priceMinor", 129000)
            .stringValue("currency", "VND"))
        .toPact();
}
```

Ví dụ này là **định nghĩa interaction**, không phải consumer test đầy đủ: test thật còn cần Pact mock server, JUnit extension và gọi HTTP client của ứng dụng. Đặc biệt, matcher `integerType` kiểm tra kiểu, không tự bảo đảm mọi quy tắc nghiệp vụ của số tiền.

### Nội dung Pact khác consumer version

Giả sử `order-service@o-103` chỉ đổi giao diện người dùng mà không đổi tương tác HTTP với catalog. Khi publish:

- Consumer version thay đổi: `o-102` → `o-103`.
- Nội dung Pact có thể **giữ nguyên**.

Broker có thể nhận diện nội dung Pact trùng lặp và liên kết nhiều consumer versions với cùng nội dung, thay vì coi mỗi phiên bản mã nguồn tạo ra một hợp đồng mới về mặt hành vi. Kết quả verification gắn với **nội dung tương ứng** có thể trở thành bằng chứng hữu ích cho nhiều consumer versions dùng đúng nội dung đó, theo quy tắc tương thích của Broker.

Ngược lại, nếu consumer thay `price` bằng `priceMinor`, nội dung Pact thay đổi dù người vận hành quên đổi version. Đó là lý do không được tùy tiện tái sử dụng định danh version cho build có hành vi khác.

## 5. Bằng chứng thứ ba: provider verification result

Pact file diễn đạt **điều consumer cần**; nó chưa chứng minh provider đang đáp ứng được. Bằng chứng tiếp theo là **verification result** do provider CI tạo ra.

Trong Java/Spring, một lớp Pact JVM provider với JUnit Jupiter có thể có cấu trúc:

```java
@Provider("catalog-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class CatalogProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    ProductFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product KB-42 exists")
    void productExists() {
        fixture.reset();
        fixture.addProduct("KB-42", 129000L, "VND");
    }
}
```

Ví dụ minh họa Spring Boot 3.x, giả định có `ProductFixture` và các import/dependencies đã cấu hình. Các đường dẫn package và phương thức tùy phiên bản Pact JVM/Spring; code không phải class hoàn chỉnh có thể chạy khi chỉ copy đoạn này.

Trong provider verification:

1. Verifier đọc một hoặc nhiều Pact đã chọn.
2. Gọi `@State` để thiết lập tiền đề cho interaction tương ứng.
3. Phát request tới HTTP target của provider thật.
4. So sánh response theo status, headers, body và matching rules.
5. Ghi nhận PASS/FAIL của verification.
6. Khi cấu hình publishing phù hợp, gửi result tới Pact Broker gắn với **provider version**.

Với message contract, provider có thể là producer phát sự kiện; verification cần lấy message được tạo bởi code producer thật thay vì bắt buộc phải gọi HTTP endpoint. Quan hệ bằng chứng ở Broker vẫn cùng nguyên tắc: **Pact consumer công bố + provider version đã verify + result**.

### Result nói được gì và không nói được gì?

Một result PASS chứng minh **provider version đã được kiểm tra đáp ứng nội dung Pact liên quan trong môi trường verification**, theo matching rules của tương tác đã chạy.

Nó không chứng minh:

- Tất cả endpoint của provider đều đúng.
- Database production có đủ dữ liệu hoặc đúng schema.
- Producer Kafka thực tế publish vào đúng topic, xử lý retry hoặc idempotency đúng nếu các điều đó không được kiểm tra.
- Không có timeout, network failure, lỗi TLS, mất kết nối.
- Business workflow nhiều bước chạy đúng từ đầu đến cuối.
- Provider tương thích với Pact mới chưa từng được verify.

Nếu provider state dùng dữ liệu giả sai hoặc test nhầm server, result cũng có thể không đại diện behavior cần bảo vệ. Vì vậy cần giữ test target, fixture, provider version và artifact identity nhất quán.

## 6. Liên kết version–Pact–verification: ma trận tương thích

Có thể mô hình hóa một dòng bằng chứng bằng bộ thông tin:

```text
Consumer:          order-service
Consumer version:  o-102
Pact provider:     catalog-service
Pact content:      yêu cầu priceMinor
Verified provider: c-202
Verification:      PASS
```

Một dòng khác:

```text
Consumer:          order-service
Consumer version:  o-102
Pact provider:     catalog-service
Pact content:      yêu cầu priceMinor
Verified provider: c-201
Verification:      FAIL
```

Những quan hệ này tạo nền tảng cho **compatibility matrix**:

```mermaid
flowchart TD
    P1["Pact o-101: yêu cầu price"]
    P2["Pact o-102: yêu cầu priceMinor"]
    V1["Provider c-201"]
    V2["Provider c-202"]
    R11["PASS"]
    R12["FAIL"]
    R21["PASS"]
    R22["PASS"]

    P1 --> R11
    V1 --> R11
    P2 --> R12
    V1 --> R12
    P1 --> R21
    V2 --> R21
    P2 --> R22
    V2 --> R22
```

Lưu ý: đây là cách hình dung những kết quả đã được xác minh, **không phải thuật toán tự suy luận của Broker từ hình dạng JSON**. Broker phụ thuộc vào verification results do các provider test công bố. Nếu chưa có result cho một tổ hợp, tình trạng phù hợp là **chưa có bằng chứng**, không phải tự động PASS hay FAIL.

### Ba trạng thái cần phân biệt

| Trạng thái quan sát | Ý nghĩa | Cách xử lý tại release gate |
|---|---|---|
| PASS | Có result xác minh thành công phù hợp với Pact/provider version liên quan | Có thể là bằng chứng cho phép triển khai |
| FAIL | Có result cho thấy provider không đáp ứng Pact | Chặn tổ hợp chưa tương thích, điều tra mismatch |
| UNKNOWN / thiếu dữ liệu | Không có verification result phù hợp hoặc thiếu quan hệ version/environment | Không tự suy ra tương thích; hoàn thiện bằng chứng |

Một provider CI xanh **không bảo đảm** Broker có result nếu publishing lỗi. Một result tồn tại **không bảo đảm** gắn đúng phiên bản nếu CI truyền sai metadata. Broker chỉ có thể đánh giá tốt trên dữ liệu mà các pipeline cung cấp đúng.

## 7. Bằng chứng thứ tư: branch của phiên bản

Các đội thường có main branch, các feature branches, hotfix branches. Broker có thể lưu quan hệ giữa **application version** và **branch**, từ đó hỗ trợ chọn những Pact cần xác minh.

Ví dụ:

```text
order-service@o-101  branch=main
order-service@o-102  branch=feature/price-minor
catalog-service@c-201 branch=main
catalog-service@c-202 branch=feature/add-price-minor
```

Branch giúp trả lời: hợp đồng này đến từ **luồng phát triển nào**? Nhưng branch không nói rằng phiên bản đang được deploy ở production, cũng không thay thế verification result.

Một lỗi phổ biến là provider chỉ tải Pact mới nhất trên main của consumer. Hợp đồng của một consumer version đang chạy ở production nhưng phát hành từ nhánh/hotfix khác có thể bị bỏ sót. Vì thế, policy chọn Pact nên cân nhắc **cả những versions đã triển khai** và **những nhánh phát triển cần được hỗ trợ**.

### Tên branch phải đi cùng version thực

Không nên publish mọi Pact của main dưới consumer version `main`. Cách đúng là publish mỗi build theo version bất biến, đồng thời gắn metadata branch `main`. Khi commit mới xuất hiện, version thay đổi nhưng tên branch có thể giữ nguyên.

Điều này cũng áp dụng cho provider verification: `catalog-service@c-202` có thể thuộc main hoặc một nhánh feature, nhưng result phải gắn đúng provider version đã được test.

## 8. Bằng chứng thứ năm: deployment và release records

Chỉ biết `catalog-service@c-202` đã PASS Pact của `order-service@o-102` vẫn chưa trả lời được: **hai phiên bản nào đang thực sự cùng chạy trong production?**

Broker cần biết các application versions đã được **deployed** đến từng environment để hỗ trợ so sánh với tổ hợp hiện hữu.

Ví dụ:

```text
Environment: production
  order-service   -> o-101
  catalog-service -> c-201

Environment: staging
  order-service   -> o-102
  catalog-service -> c-202
```

Thông tin này cho thấy:

- Production vẫn có order cũ và catalog cũ.
- Staging đang chạy order mới và catalog mới.
- Đánh giá đưa `order@o-102` vào production là **một câu hỏi khác** với việc đánh giá đưa `catalog@c-202` vào production.

Pact Broker có những cách ghi nhận deployment hoặc release tùy workflow và phiên bản. Khái niệm **environment** được dùng khi ứng dụng có các môi trường triển khai rõ ràng; **release** có thể cần thiết cho sản phẩm phát hành cho khách hàng hoặc các kịch bản không thể chỉ biểu diễn bằng một deployment cố định.

### Ghi nhận sau khi triển khai thành công

Ví dụ CLI theo workflow environments:

```bash
pact-broker record-deployment \
  --pacticipant catalog-service \
  --version c-202 \
  --environment production
```

Đây là ví dụ lệnh, không phải thao tác đã được thực hiện. CLI/Broker phải được cấu hình URL/token trong CI; tên pacticipant, version và environment cần đúng với dữ liệu đã publish.

**Record deployment không phải kết quả verification.** Nó nói version đã được triển khai ở đâu, không chứng minh version đó tương thích. Ngược lại, result PASS không có nghĩa version đã được triển khai.

Nếu deployment bị hủy hoặc rollback, pipeline phải cập nhật dữ liệu môi trường theo kết quả thực; không ghi rằng một version đang chạy chỉ vì build hoặc test đã thành công.

## 9. Từ bằng chứng sang quyết định: can-i-deploy

`can-i-deploy` không phải lệnh chạy lại unit test hay gửi request HTTP. Nó là **truy vấn bằng chứng tương thích** dựa trên những Pact, provider verification và version/deployment records được Broker quản lý.

Ví dụ trước khi đưa catalog version `c-202` vào production:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-service \
  --version c-202 \
  --to-environment production
```

Lệnh cần được chạy sau khi các Pact và verification results liên quan đã được công bố, và môi trường production được ghi nhận đúng. Pipeline dùng exit status để quyết định có tiếp tục deployment hay không.

Ví dụ trước khi đưa consumer version `o-102` vào production:

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version o-102 \
  --to-environment production
```

Đó là **một truy vấn khác**: phiên bản order mới cần tương thích với phiên bản catalog đang được Broker ghi nhận ở production. Đừng đánh đồng việc “provider build mới pass Pact” với “consumer mới có thể được deploy cùng provider đang chạy”.

### Ví dụ theo ma trận

Giả sử:

| Môi trường production hiện tại | Version |
|---|---|
| order-service | `o-101` |
| catalog-service | `c-201` |

Và kết quả:

| Consumer | Provider | Verification |
|---|---|---|
| `o-101` | `c-201` | PASS |
| `o-102` | `c-201` | FAIL |
| `o-101` | `c-202` | PASS |
| `o-102` | `c-202` | PASS |

Kết luận theo bằng chứng minh họa:

- Deploy `o-102` **trước** khi nâng catalog: có rủi ro breaking change; chưa đủ điều kiện tương thích.
- Deploy `c-202` trong lúc order vẫn là `o-101`: có bằng chứng PASS với consumer hiện tại.
- Sau khi `c-202` đã được deploy và ghi nhận, deploy `o-102`: có bằng chứng PASS cho tổ hợp mới.

Thứ tự triển khai trong ví dụ là chiến lược **mở rộng trước, chuyển consumer sau** (*expand-and-migrate*). Broker không tự sửa API hay triển khai lại service; nó giúp pipeline đưa ra quyết định bằng kết quả xác minh có phiên bản.

### Khi thiếu result

Nếu chưa verify `o-102` với `c-202`, Broker không nên bị diễn giải như đã chứng minh chúng tương thích. Theo một release gate chặt, tình trạng chưa biết cần được giải quyết bằng provider verification phù hợp trước khi triển khai.

Tương tự, nếu ứng dụng không ghi nhận deployment sau khi lên production, `can-i-deploy` có thể thiếu bối cảnh về phiên bản đang chạy. Dữ liệu môi trường chính xác là **một phần của bằng chứng**, không phải chi tiết quản trị tùy ý.

## 10. Quy trình CI/CD: ai gửi bằng chứng nào?

Một workflow khả thi:

```mermaid
sequenceDiagram
    participant CC as Consumer CI
    participant PB as Pact Broker
    participant PC as Provider CI
    participant CD as Deployment pipeline

    CC->>CC: Chạy Pact consumer tests
    CC->>PB: Publish Pact + consumer version/branch
    PB-->>PC: Kích hoạt/được polling để verify Pact mới
    PC->>PB: Fetch Pact cần hỗ trợ
    PC->>PC: Chạy provider verification trên build cụ thể
    PC->>PB: Publish result + provider version
    CD->>PB: can-i-deploy(version, environment)
    PB-->>CD: Đánh giá compatibility
    CD->>CD: Deploy nếu đủ điều kiện
    CD->>PB: Record deployment thành công
```

Trong thực tế, kích hoạt provider CI có thể thông qua **webhook** của Broker, lịch chạy pipeline, sự kiện commit, hoặc một hệ thống orchestrator. Webhook là cơ chế kết nối các hành động; **nó không tự là verification result** và không có nghĩa provider đã chạy test thành công.

### Bên consumer publish Pact

Một lệnh Pact Broker CLI minh họa:

```bash
pact-broker publish ./build/pacts \
  --consumer-app-version o-102 \
  --branch feature/price-minor
```

Lệnh giả định CLI đã được cấu hình Broker URL/auth và `./build/pacts` chứa file Pact do consumer test sinh. Tùy phiên bản CLI, có thể dùng tham số cấu hình khác; mục đích chính là **publish đúng Pact dưới đúng consumer version, kèm branch**.

Pact Broker không tự chứng minh file Pact đó xuất phát từ consumer test chạy thành công; CI cần bảo đảm rằng bài test đã chạy trên client thực và artifact được tạo từ đúng build.

### Bên provider verify và publish result

Trong những phiên bản Pact JVM provider phổ biến, cấu hình system properties thường gặp:

```properties
pact.provider.version=c-202
pact.verifier.publishResults=true
pactbroker.url=https://broker.example.internal
```

Thông tin xác thực Broker phải được cấp an toàn qua môi trường CI/secret store. `pact.provider.version` phải nhận diện đúng build đang chạy; nếu dùng `latest` hoặc một version khác artifact triển khai thì result có thể vô dụng hoặc gây hiểu nhầm.

Ví dụ Gradle Groovy DSL để chuyển metadata vào JVM của task test:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()

    def providerVersion = System.getenv('PROVIDER_VERSION')
    def brokerUrl = System.getenv('PACT_BROKER_URL')
    def brokerToken = System.getenv('PACT_BROKER_TOKEN')
    def isCi = System.getenv('CI') == 'true'

    if (providerVersion) {
        systemProperty 'pact.provider.version', providerVersion
    }
    if (brokerUrl) {
        systemProperty 'pactbroker.url', brokerUrl
    }
    if (brokerToken) {
        systemProperty 'pactbroker.auth.token', brokerToken
    }

    def canPublish = isCi && providerVersion && brokerUrl && brokerToken
    systemProperty 'pact.verifier.publishResults',
        canPublish.toString()
}
```

Đây là ví dụ cách truyền properties, **không phải cấu hình bắt buộc** cho mọi dự án. Với phương thức authentication khác token, điều kiện bật publishing sẽ khác; các tên property cần đối chiếu Pact JVM version. Trong CI, tốt hơn là **fail sớm khi thiếu version hoặc credential cần thiết**, thay vì âm thầm bỏ publish rồi vẫn báo pipeline hoàn tất.

### Thực hiện đúng một build

Hãy liên kết:

```text
Provider git commit -> build artifact/digest -> Pact verification
                    -> provider version in Broker
                    -> can-i-deploy -> deployment record
```

Nếu CI verify image A nhưng deploy image B được build lại với dependency khác, kết quả PASS của A không phải bằng chứng trực tiếp cho B. Cần dùng một artifact bất biến và giữ mapping version–artifact đáng tin cậy.

## 11. Pending Pact và WIP Pact: vì sao pipeline có thể xanh dù có mismatch?

Trong Pact Broker, nhóm có thể bật các cơ chế như **pending** hoặc **WIP (work in progress) pacts** để hỗ trợ hợp tác khi consumer công bố yêu cầu mới trước lúc provider đáp ứng.

- **Pending:** có thể ảnh hưởng việc một verification không thành công có làm provider pipeline thất bại ngay không, tùy trạng thái hợp đồng/lịch sử đã xác minh.
- **WIP:** hỗ trợ đưa những Pact đang phát triển vào tập provider cần thử xác minh theo chính sách selectors.
- **Verification outcome:** mismatch thực tế vẫn phải được ghi nhận đúng, không bị biến thành PASS chỉ vì provider build được phép tiếp tục.

Ví dụ `order@o-102` yêu cầu `priceMinor` nhưng `catalog@c-201` chưa hỗ trợ. Khi pending được cấu hình phù hợp, provider pipeline có thể không bị chặn ngay bởi Pact mới. Tuy nhiên, **consumer o-102 vẫn chưa có bằng chứng rằng catalog c-201 sẽ đáp ứng**, và `can-i-deploy` vẫn là cổng ra quyết định theo tổ hợp cần triển khai.

Bảng phân biệt:

| Điều quan sát | Có thể suy ra? |
|---|---|
| Provider pipeline xanh nhờ pending | **Không** suy ra mọi Pact đã PASS |
| Provider verification report FAIL | Có mismatch cần giải quyết hoặc nguyên nhân test cần điều tra |
| Broker có result PASS cho Pact/version liên quan | Có bằng chứng tương thích ở phạm vi contract đó |
| `can-i-deploy` cho phép tổ hợp cần triển khai | Có đủ bằng chứng tương thích theo dữ liệu và quy tắc đang dùng, không chứng minh toàn hệ thống không có lỗi |

Pending và WIP giúp thay đổi diễn ra từng bước, không phải giấy phép bỏ qua những consumer đang phụ thuộc vào hợp đồng cũ hoặc mới.

## 12. Webhook và tự động hóa: liên kết quy trình, không tạo bằng chứng kỹ thuật

Một lợi ích của Pact Broker là giúp các nhóm **phối hợp pipeline** qua webhook/sự kiện khi Pact được publish, khi cần verification hoặc khi kết quả thay đổi.

Ví dụ:

```mermaid
flowchart LR
    A["Consumer publish Pact mới"]
    B[("Pact Broker")]
    C["Webhook / CI trigger"]
    D["Provider verification job"]
    E["Publish result"]
    F["Release gate"]
    A --> B --> C --> D --> E --> B --> F
```

Cần phân biệt rõ:

- **Webhook gửi thành công:** CI nhận được tín hiệu để chạy công việc.
- **Provider verification chạy:** test thực thi trên provider build xác định.
- **Result publish thành công:** Broker có bản ghi PASS/FAIL cho đúng Pact/provider version.
- **Compatibility gate thành công:** tổ hợp phiên bản mục tiêu đã được đánh giá đủ điều kiện.

Những bước này không thay thế nhau. Nếu webhook đến nhưng job không chạy, Broker chưa có verification mới. Nếu job chạy nhưng token publish hết hạn, kết quả local không tự xuất hiện trong Broker.

Trong hệ thống lớn, cần xử lý webhook bị gửi lại, job song song, giới hạn tần suất, retry và idempotency của pipeline; không để một trigger trùng tạo result gắn nhầm version.

## 13. Pact Broker không lưu hoặc không chứng minh điều gì?

Một số hiểu nhầm khiến nhóm đặt quá nhiều kỳ vọng vào Broker.

| Khẳng định | Có được Pact Broker bảo đảm chỉ bằng việc lưu Pact/result? |
|---|---|
| Consumer đã mô tả những request/response/message nó cần | **Có dữ liệu Pact được publish**, nhưng chất lượng consumer test do nhóm chịu trách nhiệm |
| Provider đã chạy verification và công bố PASS/FAIL theo version | **Có bản ghi tương ứng** nếu pipeline publish thành công |
| Provider code thực sự trỏ đúng build/target khi test | **Không tự chứng minh**; phụ thuộc test harness và provenance |
| Mọi endpoint và mọi tình huống nghiệp vụ đều được kiểm thử | **Không**; Pact chỉ mô tả phạm vi consumer đã công bố |
| Production Kafka luôn giao message đúng topic, đúng key, không trùng | **Không** |
| HTTP production sẽ không timeout, lỗi DNS hoặc chứng chỉ | **Không** |
| Database schema và migration thực tế luôn tương thích | **Không** |
| Quy trình thanh toán, lưu kho, hoàn tiền end-to-end đúng | **Không** |
| Một version đã được deploy ở environment | **Có thể lưu thông tin đó**, nếu pipeline ghi nhận chính xác |
| Một version có thể deploy với các version khác | **Có thể đánh giá theo bằng chứng hiện có**, không phải lời bảo đảm tuyệt đối |

Broker là **sổ cái bằng chứng tương thích hợp đồng**, không phải kho chứa mọi telemetry/test artifact hay hệ thống xác minh production runtime.

Trong CI/CD, nên kết hợp:

1. Pact consumer tests để bảo vệ cách client/handler sử dụng giao tiếp.
2. Pact provider verification để kiểm tra implementation đáp ứng contract.
3. Integration tests với HTTP/broker/database thực tế để phát hiện lỗi transport và persistence.
4. Schema/migration tests và business tests cho ràng buộc miền.
5. Release gate dựa trên Broker và records triển khai đúng.
6. Quan sát runtime, cảnh báo và kế hoạch rollback cho những lỗi ngoài contract.

## 14. So sánh Pact Broker với một thư mục Pact và với Spring Cloud Contract

### 14.1. Thư mục chứa Pact JSON

Một thư mục `pacts/` cho phép lưu file JSON do consumer test tạo. Nó hữu ích khi học hoặc chạy local, nhưng tự nó không trả lời:

- File thuộc consumer version nào?
- Provider build nào đã verify file đó?
- Result mới nhất PASS hay FAIL?
- Version nào đang chạy ở production?
- Consumer ở production có đang dùng hợp đồng đã verify không?

Bạn có thể tự xây dựng hệ thống metadata quanh file, nhưng Pact Broker cung cấp các quan hệ và workflow phục vụ mục tiêu này.

### 14.2. Spring Cloud Contract

Spring Cloud Contract thường quản lý contract DSL phía provider và sinh provider tests/stubs. Nó có giá trị cho Java/Spring nhưng cơ chế chia sẻ và bằng chứng khác Pact Broker.

| Hạng mục | Pact + Pact Broker | Spring Cloud Contract điển hình |
|---|---|---|
| Nguồn nhu cầu | Consumer công bố Pact | Provider quản lý contract DSL |
| Phép thử provider | Verify Pact bằng Pact JVM hoặc verifier tương ứng | Test sinh từ contract |
| Phục vụ consumer | Pact mock server/test message | Stub artifact / Stub Runner |
| Bằng chứng tương thích theo hai phía | Pact content, participant versions, verification results, deployments trong Broker | Versioned contracts/stubs và kết quả CI theo chiến lược dự án |
| Quyết định deploy | `can-i-deploy` dùng dữ liệu Broker | Cần thiết kế release gate tương ứng từ artifact/test records |

**Sinh được stub không đồng nghĩa đã publish Pact verification result.** Ngược lại, Pact Broker nhận PASS không tự tạo stub Spring Cloud Contract. Nếu tổ chức dùng cả hai, hãy quy định rõ mỗi contract được quản lý ở đâu và cách liên kết phiên bản để tránh hai nguồn sự thật mâu thuẫn.

## 15. Lỗi vận hành phổ biến khiến bằng chứng thiếu hoặc sai

| Triệu chứng | Điểm đứt trong chuỗi chứng cứ | Hướng xử lý |
|---|---|---|
| Consumer test xanh nhưng Broker không có Pact mới | Chưa publish Pact hoặc publish sai version | Kiểm tra bước consumer publish và artifact nguồn |
| Pact có nhưng provider không được kích hoạt | Webhook/CI hoặc selector bị thiếu | Kiểm tra trigger, lịch build và Pact selection |
| Provider JUnit test xanh nhưng không có result | Publish flag/tokens/URL sai hoặc test không chọn Pact | Kiểm tra report, system properties và Broker logs phù hợp |
| Result PASS nằm dưới version `latest` | Version không bất biến | Dùng commit/build ID ánh xạ đúng artifact |
| Broker có PASS cho Pact cũ nhưng consumer mới fail | Chưa verify nội dung Pact mới | Publish Pact mới và provider verification tương ứng |
| `can-i-deploy` báo chưa đủ bằng chứng | Thiếu result hoặc thiếu deployment records | Kiểm tra ma trận, target environment và version |
| Broker cho phép deploy dựa trên dữ liệu cũ | Pipeline không record deployment thực tế | Bổ sung cập nhật môi trường sau deploy/rollback |
| Pipeline xanh nhưng pending verification có mismatch | Pending policy cho phép job hoàn tất | Xem result từng Pact và `can-i-deploy` của version đích |
| Provider test xác minh server mock thay vì API thật | Test harness sai target | Sửa HTTP target/fixture, chạy lại provider verification |
| Hai services dùng tên pacticipant không thống nhất | Version/Pact/result không nối được đúng quan hệ | Chuẩn hóa danh tính ứng dụng theo từng ranh giới |
| Secret Broker lộ trong CI log | Thiếu quản lý credential | Dùng secret manager, che token, phân quyền tối thiểu |
| Thêm một service mới nhưng không có Pact | Thiếu consumer coverage | Thêm consumer contract test, không suy test của service khác bảo vệ nó |

**Câu hỏi gỡ lỗi quan trọng nhất:** “Thiếu nút hay thiếu cạnh nào trong đồ thị bằng chứng?” Ví dụ Pact đã có và provider đã verify, nhưng thiếu cạnh nối result tới **đúng provider version**. Hoặc verification PASS tồn tại, nhưng deployment record chưa nói production đang chạy version nào.

## 16. Một quy trình phát hành có bằng chứng từ đầu tới cuối

Xem xét tình huống mở rộng response từ `price` sang `priceMinor`.

### Giai đoạn 1: consumer công bố nhu cầu mới

`order-service@o-102` cần `priceMinor`. Consumer test được viết để thật sự dùng field này. Sau khi test PASS, Pact được publish lên Broker với version `o-102` và branch tương ứng.

**Bằng chứng có được:** “Ứng dụng order phiên bản o-102 cần giao tiếp như Pact mới mô tả.”

**Bằng chứng còn thiếu:** “catalog phiên bản đang hoạt động đã đáp ứng Pact mới.”

### Giai đoạn 2: provider verify Pact mới

`catalog-service@c-201` trả `price` nên verification với Pact `o-102` FAIL. Broker nhận result FAIL nếu pipeline publish đúng.

**Bằng chứng có được:** “catalog c-201 không đáp ứng Pact mới trong phép verification đã chạy.”

Một provider build `c-202` được bổ sung `priceMinor` nhưng vẫn giữ `price`. Provider verification chạy lại trên Pact cũ và mới; cả hai PASS, kết quả publish dưới đúng version `c-202`.

**Bằng chứng có được:** “catalog c-202 đáp ứng cả hai bộ yêu cầu đã kiểm tra.”

### Giai đoạn 3: đưa provider lên trước

Production đang chạy `order@o-101` + `catalog@c-201`. Pipeline hỏi `can-i-deploy` cho `catalog@c-202` tới production; Broker dùng kết quả với order version đang được ghi nhận. Nếu đủ chứng cứ, triển khai catalog c-202 và record deployment thành công.

### Giai đoạn 4: nâng consumer

Giờ production đã có `catalog@c-202`. Pipeline hỏi `can-i-deploy` cho `order@o-102`. Do có result PASS tương ứng, release có thể được cho phép theo policy. Triển khai order o-102 và record deployment.

### Giai đoạn 5: ngừng hỗ trợ hợp đồng cũ

Chỉ sau khi các consumer versions còn hoạt động đã được cập nhật và chính sách retention/môi trường được xem xét, provider mới cân nhắc bỏ field `price`. Nếu bỏ khi `order@o-101` vẫn còn ở môi trường khác, hợp đồng của consumer cũ có thể bị phá vỡ.

Chính nhờ **Pact content + version + verification result + deployment record**, Broker giúp phát hiện và quản lý giai đoạn chồng lấn phiên bản, thay vì phụ thuộc vào sự phỏng đoán hoặc một lần chạy smoke test.

## 17. Checklist kiểm tra tính đầy đủ của bằng chứng

Trước khi dùng Pact Broker làm cổng triển khai, hãy kiểm tra:

- [ ] Mỗi Pact có **consumer name** và **provider name** phản ánh đúng ranh giới giao tiếp.
- [ ] Consumer version là định danh build bất biến, không phải `latest` hoặc tên branch.
- [ ] Pact được tạo bởi consumer test dùng code client/handler thực, không phải JSON tự viết để khớp provider.
- [ ] Pact được publish lên đúng Broker từ artifact của đúng consumer build.
- [ ] Provider verification tải đúng Pact theo selectors cần hỗ trợ.
- [ ] Provider state/fixture ổn định, HTTP/message target gần với implementation thực và không phụ thuộc thứ tự.
- [ ] Provider version ánh xạ tới đúng commit/build/artifact đã verify.
- [ ] Provider test thật sự chạy interaction, không có tình trạng “0 interactions nhưng job xanh”.
- [ ] Verification result được publish thành công; PASS/FAIL không bị nhầm với trạng thái pipeline pending.
- [ ] Branch được dùng làm metadata riêng, không thay thế version.
- [ ] Pipeline ghi nhận deployment/release đúng environment khi việc triển khai đã thành công.
- [ ] `can-i-deploy` được gọi với **đúng pacticipant, version, environment** trước khi deploy.
- [ ] Tình huống UNKNOWN/thiếu result được xử lý rõ, không tự mặc định là tương thích.
- [ ] Token Broker đến từ CI secrets, không xuất hiện trong source hoặc log.
- [ ] Có integration/business tests cho các điều Pact Broker không chứng minh: DB migration, broker routing, retry, idempotency, workflow và runtime failures.

## 18. Bài tập suy luận

### Tình huống A — Test đã PASS nhưng không deploy được

Provider `catalog@c-202` có JUnit verification màu xanh. Lệnh `can-i-deploy` báo chưa đủ bằng chứng.

**Câu hỏi:** Có thể kết luận Broker sai không?

**Gợi ý trả lời:** Chưa. Kiểm tra test có dùng Pact phù hợp không, đã publish result chưa, publish dưới đúng provider version chưa và môi trường đích có được record deployment của các consumer đang chạy không. Một test PASS cục bộ không tự tạo đủ các quan hệ cần thiết trong Broker.

### Tình huống B — Consumer mới cần field mới

`order@o-102` yêu cầu `priceMinor`. `catalog@c-201` đã PASS Pact của `order@o-101` dùng `price`.

**Câu hỏi:** PASS cũ có bảo đảm tương thích với consumer mới không?

**Gợi ý trả lời:** Không. Nội dung Pact khác, nên provider cần verify Pact mới. Kết quả phù hợp của Pact cũ không tự động chứng minh hợp đồng mới.

### Tình huống C — Cùng Pact nhưng consumer build mới

`order@o-103` chỉ sửa UI, Pact với catalog có cùng nội dung như `order@o-102`.

**Câu hỏi:** Broker có thể liên hệ verification result cũ không?

**Gợi ý trả lời:** Có thể, nếu nội dung Pact thực sự giống nhau và quy tắc của Broker cho phép áp dụng bằng chứng cho content tương ứng. Tuy nhiên consumer version vẫn cần được publish/ghi nhận đúng; không được tự gán version mới là đã deploy hoặc giả định tất cả thay đổi nghiệp vụ khác không ảnh hưởng.

### Tình huống D — Webhook gửi thành công

Broker gửi webhook thành công cho provider CI sau khi Pact đổi, nhưng provider job không chạy do lỗi runner.

**Câu hỏi:** Đã có bằng chứng provider tương thích chưa?

**Gợi ý trả lời:** Chưa. Webhook chỉ là tín hiệu kích hoạt. Cần provider verification thực sự chạy và publish result đúng version.

### Tình huống E — Hai môi trường khác nhau

Staging có `catalog@c-202`, production còn `catalog@c-201`. Pact mới của `order@o-102` PASS với c-202 nhưng FAIL với c-201.

**Câu hỏi:** Vì sao staging deploy được nhưng production chưa chắc deploy được?

**Gợi ý trả lời:** `can-i-deploy` đánh giá với phiên bản đích/môi trường liên quan. Chứng cứ PASS với c-202 không làm c-201 tương thích. Cần nâng catalog production trước hoặc chọn phương án bảo đảm tương thích thực sự.

### Tình huống F — Pipeline pending xanh dù Pact mismatch

Pact mới có verification FAIL nhưng provider pipeline được phép hoàn tất do pending policy.

**Câu hỏi:** Có thể ghi “tất cả Pact đã PASS” không?

**Gợi ý trả lời:** Không. Màu xanh của pipeline và verification outcome là hai tín hiệu khác nhau. Cần xem result thực tế, và release gate cho consumer mới phải có chứng cứ tương thích.

### Tình huống G — Pact Broker có đủ PASS, nhưng lỗi production vẫn xảy ra

Provider `order-service` phát `OrderPlaced` với body đúng Pact, nhưng Kafka message key sai khiến consumer xử lý không đúng thứ tự.

**Câu hỏi:** Pact Broker có “mất tác dụng” không?

**Gợi ý trả lời:** Không. Contract result có phạm vi cụ thể: nội dung/metadata được xác minh. Broker không bảo đảm transport và partition ordering nếu những thuộc tính ấy không được test. Cần integration test với Kafka thật và các quy tắc xử lý idempotency/thứ tự phù hợp.

## Kết luận

**Pact Broker lưu và liên kết bằng chứng tương thích giữa các phiên bản**: tên ứng dụng tham gia hợp đồng, versions, nội dung Pact của consumer, kết quả provider verification, branch metadata và thông tin deployment/release. Từ những quan hệ đó, Broker hỗ trợ ma trận tương thích và lệnh `can-i-deploy` để CI/CD quyết định một phiên bản có đủ bằng chứng triển khai vào môi trường đích hay không.

Độ tin cậy của quyết định phụ thuộc vào **chất lượng hợp đồng**, **provider verification thực sự chạy trên đúng build**, **metadata phiên bản bất biến**, **publication thành công** và **bản ghi triển khai chính xác**. Pact Broker không tự chạy mọi integration test, không chứng minh toàn bộ workflow và không tự sửa breaking change. Nó là nơi kết nối các bằng chứng đã được tạo đúng để những nhóm phát hành độc lập vẫn có thể phối hợp an toàn.

