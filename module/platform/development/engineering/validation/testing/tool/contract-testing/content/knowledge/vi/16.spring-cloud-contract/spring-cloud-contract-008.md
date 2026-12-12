# Cấu trúc thư mục hợp đồng và quy ước đặt tên

## 1. Bối cảnh và mục tiêu

Trong hệ thống Java/Spring có nhiều microservice, mỗi nhóm phát triển cần biết chính xác **hợp đồng nào mô tả API nào, thuộc consumer nào, và được kiểm tra ở bước build nào**. Spring Cloud Contract (SCC) cho phép mô tả các tương tác bằng Groovy DSL hoặc YAML, sau đó tích hợp với build để sinh kiểm thử phía provider và stub cho consumer.

Ví dụ, `order-service` gọi `inventory-service`:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Khi hệ thống mở rộng, sẽ có thêm các tình huống như SKU không tồn tại, thiếu quyền, tồn kho bằng 0, lỗi validation, hoặc thêm consumer mới. Nếu mọi contract nằm trong một thư mục với các tên như `test1.groovy`, `test2.groovy` hay `new_api.yml`, việc rà soát và bảo trì sẽ khó khăn.

Bài học này thuộc chương **Spring Cloud Contract** trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Phạm vi module là thực hành contract testing trong Java/Spring với Pact, Pact Broker và Spring Cloud Contract, từ tương tác consumer, provider verification, sinh stub đến tích hợp CI/CD. Riêng bài này tập trung vào **tổ chức thư mục contract và đặt tên có khả năng mở rộng**.

Sau khi học, bạn có thể:

1. Xác định vị trí mặc định thường dùng cho SCC contracts trong dự án Maven/Gradle.
2. Thiết kế thư mục theo consumer, API boundary và interaction mà không làm rối chức năng của plugin.
3. Đặt tên file có thể suy ra method, resource, tình huống và kỳ vọng.
4. Hiểu mối liên hệ giữa contract source, generated provider tests và stub artifacts.
5. Tổ chức contract khi có nhiều modules, nhiều phiên bản API hoặc repository riêng.
6. Đưa cấu trúc và quy ước tên vào pull request review, build và CI/CD.

## 2. Phân biệt các artifact trước khi chọn thư mục

Spring Cloud Contract liên quan đến nhiều loại file. Không nên đặt tất cả chúng vào một nơi.

| Artifact | Ai quản lý? | Công dụng | Có nên commit? |
|---|---|---|---|
| **Contract DSL** (`.groovy` hoặc `.yml`) | Nhóm sở hữu contract | Mô tả request/response hoặc message behavior | Có |
| **Provider implementation** | Provider team | Xử lý request thật trong controller/service | Có |
| **Base test class** | Provider team | Thiết lập server, dependency và fixture cho generated tests | Có |
| **Generated provider test** | SCC plugin | Xác minh implementation dựa trên contract DSL | Thường không, để build sinh |
| **Generated stub mapping** | SCC plugin | Mô phỏng provider response cho consumer tests | Thường không commit bản sinh |
| **Stub artifact** | Build/publishing pipeline | Phân phối stub versioned cho consumer | Publish vào artifact repository |

Một contract source không phải một stub server. Nó là mô tả đầu vào cho công cụ sinh test và stub. Cũng vậy, file Pact do Pact JVM sinh trong consumer-driven workflow **không tự động là SCC DSL**; hai hệ sinh thái có cách quản lý và công bố artifact khác nhau.

Với cùng một provider, các contract sources nên có một vị trí chính thức mà provider build có thể tìm được. Tránh việc một team để contract trong `docs/` nhưng plugin lại chỉ đọc `src/test/resources/contracts`.

## 3. Thư mục contract mặc định trong dự án Spring Boot

Trong cách thiết lập phổ biến của Spring Cloud Contract Maven/Gradle plugin, contracts được đặt dưới:

~~~text
inventory-service/
└── src/
    └── test/
        └── resources/
            └── contracts/
                ├── get_inventory_existing_200.groovy
                └── get_inventory_missing_404.groovy
~~~

Đường dẫn quan trọng là:

`src/test/resources/contracts`

Đây là convention thường dùng và được công cụ Spring Cloud Contract hỗ trợ theo cách thiết lập chuẩn. Với cấu hình tùy biến hoặc contracts nằm ở repository khác, plugin có thể dùng nguồn/đường dẫn được chỉ định riêng. **Không suy ra plugin luôn tự quét mọi thư mục có tên `contracts` trong repository.**

Trong dự án Gradle nhiều source sets hoặc Maven nhiều modules, mỗi module cũng có thể có source root riêng. Lúc đó cần xác định module nào sở hữu HTTP boundary, module nào chạy plugin và module nào publish stub.

### Provider source, generated output và stub distribution

~~~mermaid
flowchart TD
    A["src/test/resources/contracts<br/>Nguồn Groovy/YAML"] --> B["Spring Cloud Contract build plugin"]
    B --> C["Generated provider tests"]
    B --> D["Generated WireMock stubs"]
    C --> E["Provider implementation"]
    E --> F["Test results"]
    D --> G["Versioned stubs artifact"]
    G --> H["Consumer test qua Stub Runner"]
~~~

Generated files thường nằm trong build output của Maven/Gradle, chẳng hạn dưới `target/` hoặc `build/`. Vị trí cụ thể phụ thuộc phiên bản plugin và cấu hình build. Không nên duy trì bằng tay generated code như nguồn sự thật thứ hai.

## 4. Tổ chức theo consumer và tính năng

Một layout dễ mở rộng là nhóm contracts theo **consumer name**, rồi theo một đơn vị nghiệp vụ hoặc endpoint ổn định:

~~~text
inventory-service/
└── src/test/resources/contracts/
    ├── order-service/
    │   └── inventory/
    │       ├── get_inventory_existing_200.groovy
    │       ├── get_inventory_missing_404.groovy
    │       └── get_inventory_out_of_stock_200.groovy
    ├── checkout-service/
    │   └── reservation/
    │       ├── post_reservation_created_201.groovy
    │       ├── post_reservation_invalid_400.groovy
    │       └── post_reservation_conflict_409.groovy
    └── shared/
        └── health/
            └── get_health_ok_200.groovy
~~~

Đây là **quy ước tổ chức đề xuất**, không phải cú pháp bắt buộc của mọi phiên bản SCC. Trong một số workflow, thư mục con theo consumer còn được sử dụng để phân phối hoặc lọc stubs; điều đó cần được xác nhận trong cấu hình, convention và phiên bản Stub Runner/plugin thực tế.

Khi phân nhóm, chọn một trục chính nhất quán:

- **Theo consumer** nếu nhiều consumer có nhu cầu khác nhau và team cần biết ai phụ thuộc interaction nào.
- **Theo endpoint/feature** nếu provider sở hữu contract tổng thể, consumers dùng cùng behavior và repository nhỏ.
- **Theo bounded context/module** nếu provider có nhiều API boundary độc lập.

Không lặp lại tên consumer trong mọi cấp thư mục mà không có giá trị. Ví dụ `order-service/order-service-api/order-service-get-inventory.groovy` tạo tên dài nhưng không cung cấp thêm thông tin.

### Các đường dẫn phải được plugin kiểm tra thực tế

SCC có thể tạo stub mappings và test classes từ nhiều thư mục contract con, nhưng logic lọc stub theo consumer không nên được suy đoán từ tên folder. Khi nhóm thay đổi layout, hãy bảo đảm build thực tế nhận đủ contract sources và consumer tests sử dụng đúng stub artifact.

## 5. Quy ước đặt tên: người đọc phải đoán được điều gì?

Một tên contract tốt nên trả lời bốn câu hỏi:

1. **Operation nào?** GET, POST, PUT, PATCH, DELETE hoặc tên message event.
2. **Resource nào?** inventory, reservation, order, payment.
3. **Tình huống nào?** existing, missing, invalid, forbidden, conflict, out_of_stock.
4. **Kỳ vọng nào?** 200, 201, 400, 404, 409 hoặc một outcome có nghĩa.

Một công thức dễ dùng cho HTTP:

`<method>_<resource>_<scenario>_<expected_status>.<groovy|yml>`

Ví dụ:

| Tên tốt | Ý nghĩa |
|---|---|
| `get_inventory_existing_200.groovy` | Đọc SKU tồn tại, response 200 |
| `get_inventory_missing_404.groovy` | Đọc SKU không tồn tại, response 404 |
| `post_reservation_created_201.yml` | Tạo reservation thành công, response 201 |
| `post_reservation_conflict_409.groovy` | Reservation vi phạm trạng thái, response 409 |
| `delete_reservation_forbidden_403.yml` | Client không có quyền hủy reservation |

Tên không cần quá dài. Nếu thư mục đã là `inventory/`, có thể rút resource khỏi file name:

~~~text
inventory/
├── get_existing_200.groovy
├── get_missing_404.groovy
└── get_out_of_stock_200.groovy
~~~

Chọn một cách cho toàn provider/repository và duy trì nhất quán.

### Tên cần tránh

| Tên khó bảo trì | Vấn đề |
|---|---|
| `contract1.groovy` | Không có ý nghĩa nghiệp vụ |
| `happy_path.groovy` | Không rõ endpoint/method |
| `get_test.groovy` | Quá chung, dễ trùng |
| `new_contract_final_v2.yml` | Không rõ version nào; tên phản ánh lịch sử biên tập |
| `bug_4382.groovy` | Mất ngữ cảnh khi issue tracker thay đổi |
| `test_authorized_and_invalid_and_missing.groovy` | Gộp nhiều behavior độc lập |

Issue ID có thể xuất hiện trong description hoặc commit message, nhưng không nên thay thế tên interaction có ý nghĩa.

## 6. Tên file, mô tả contract và tên generated test là ba thứ khác nhau

Ví dụ:

~~~text
File: get_inventory_missing_404.groovy
Description: should return 404 when SKU does not exist
Generated test: tên do SCC plugin sinh theo DSL/configuration
~~~

Tên file giúp reviewer tìm nhanh contract; `description` giúp diễn đạt hành vi; tên generated test chịu ảnh hưởng DSL và phiên bản plugin.

Không nên viết code production hoặc CI pipeline phụ thuộc trực tiếp vào **tên method generated test** chưa được công cụ cam kết ổn định. Nếu cần chọn test theo phạm vi, hãy dùng build configuration hoặc test tags/cấu trúc đã được plugin hỗ trợ, thay vì dựa vào dự đoán tên method.

Với contract YAML và Groovy, giữ description diễn đạt cùng ý định nghiệp vụ nhưng không cần lặp nguyên văn tên file:

- Tên file: `get_inventory_missing_404.groovy`.
- Description: “Trả 404 khi SKU không tồn tại trong kho của tenant được yêu cầu.”

## 7. Ví dụ Groovy DSL: đọc tồn kho thành công

Một contract HTTP minh họa:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Returns inventory for an existing SKU"

    request {
        method GET()
        url "/v1/inventory/SKU-42"
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-42",
            available: true,
            quantity: 5
        )
    }
}
~~~

Lưu với tên:

`src/test/resources/contracts/order-service/inventory/get_inventory_existing_200.groovy`

Ý nghĩa:

- `request` mô tả method, URL và request headers.
- `response` mô tả status, headers và body provider phải cung cấp.
- SCC có thể dùng DSL để tạo provider-side tests và stub mappings.
- `description` diễn đạt tình huống nghiệp vụ, không phải tên class Java.

Đây là ví dụ DSL để học cấu trúc. Một project thật cần dependency và phiên bản SCC/plugin phù hợp, base test class, fixture data, test configuration và cách sinh test/stubs tương ứng. Tránh diễn giải ví dụ như một kiểm thử đã được chạy.

## 8. Ví dụ YAML DSL cho cùng kiểu tương tác

Nếu dự án chọn YAML DSL, có thể tổ chức file tương tự:

~~~yaml
description: Returns inventory for an existing SKU
request:
  method: GET
  url: /v1/inventory/SKU-42
  headers:
    Accept: application/json
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    sku: SKU-42
    available: true
    quantity: 5
~~~

Đặt tên:

`get_inventory_existing_200.yml`

Hai DSL có cú pháp khác nhau nhưng cùng mục đích: khai báo giao diện giữa consumer và provider. Tuy nhiên, các tính năng advanced như matching rules, command expressions hoặc một số dạng messaging có thể có biểu diễn riêng; không giả định mọi snippet Groovy đều chuyển sang YAML bằng phép đổi đuôi.

**Nguyên tắc:** mỗi repository nên có lựa chọn DSL nhất quán. Nếu trộn Groovy và YAML, ghi rõ lý do và bảo đảm plugin đang nạp đúng cả hai định dạng.

## 9. Đặt tên riêng cho các nhánh lỗi và dữ liệu biên

Một endpoint nên có nhiều file contract **nếu** các tình huống được consumer sử dụng khác nhau.

Ví dụ:

~~~text
inventory/
├── get_existing_200.groovy
├── get_out_of_stock_200.groovy
├── get_missing_404.groovy
├── get_without_authentication_401.groovy
└── get_without_permission_403.groovy
~~~

Ý nghĩa của các trường hợp:

| File | Provider state/dữ liệu | Kỳ vọng |
|---|---|---|
| `get_existing_200` | SKU có 5 đơn vị | 200, quantity = 5 |
| `get_out_of_stock_200` | SKU có 0 đơn vị | 200, available = false |
| `get_missing_404` | SKU không tồn tại | 404, error body |
| `get_without_authentication_401` | Không có credential hợp lệ | 401 |
| `get_without_permission_403` | Có identity nhưng không đủ quyền | 403 |

Phân tách giúp CI hiển thị mismatch theo behavior. Không nhất thiết mọi API đều có chính xác các status trong bảng; hợp đồng phải phản ánh giao diện thực tế và nhu cầu consumer.

### Đừng lạm dụng số status trong tên

Status trong tên giúp tra cứu nhưng không thay thế business scenario. Ví dụ `get_inventory_200_a` và `get_inventory_200_b` không giúp phân biệt hàng còn tồn với hết hàng. Nếu cùng status cho hai business states, hãy đặt tên theo state.

## 10. Path, HTTP method và API version

Khi provider có API v1 và v2 song song, có thể dùng layout:

~~~text
contracts/
└── order-service/
    ├── v1/
    │   └── inventory/
    │       └── get_existing_200.groovy
    └── v2/
        └── inventory/
            ├── get_existing_200.groovy
            └── get_missing_404.groovy
~~~

Nếu version nằm trong thư mục, tránh lặp `v1` trong mọi tên file trừ khi cần tương thích công cụ hoặc tìm kiếm.

**Phân biệt API version với contract artifact version:**

- `/v1/inventory` là phiên bản của API route.
- `inventory-service:1.8.0:stubs` là phiên bản build/artifact mà consumer có thể tải.
- Commit SHA xác định provider source revision.

Đừng gắn version build vào tên file contract. Một file `get_existing_200_v1_8_0.groovy` sẽ nhanh chóng lỗi thời và tạo nhiều bản sao vô nghĩa.

## 11. Contract grouping và ranh giới consumer

Một provider có thể có nhiều consumers:

~~~text
contracts/
├── order-service/
│   └── inventory/
│       ├── get_existing_200.groovy
│       └── get_missing_404.groovy
├── reservation-service/
│   └── inventory/
│       └── get_stock_for_reservation_200.groovy
└── warehouse-ui/
    └── inventory/
        └── get_stock_summary_200.groovy
~~~

Lợi ích:

1. Reviewer biết ai phụ thuộc interaction nào.
2. Consumer team tìm được contract của mình mà không đọc toàn bộ API.
3. Dễ đánh giá tác động khi sửa response field hoặc HTTP status.
4. Dễ phân công owner và lập kế hoạch migration.

Nhưng không nên mặc định mỗi consumer cần một bản sao y hệt của cùng contract. Nếu ba consumer thực sự có cùng expectation, có thể cân nhắc contract dùng chung hoặc cấu trúc phân phối phù hợp. Nếu consumer A chỉ cần `sku` và consumer B cần `quantity`, gộp quá mức có thể buộc A phụ thuộc một field không sử dụng.

Với Spring Cloud Contract, ý nghĩa của folder đối với stub filtering hoặc consumer-specific stubs phụ thuộc convention và khả năng plugin; xác nhận bằng cấu hình/version thực tế.

## 12. Đừng tổ chức contract theo lớp implementation

Layout dựa trên class nội bộ thường kém ổn định:

~~~text
contracts/
├── InventoryController/
├── InventoryServiceImpl/
└── InventoryJpaRepository/
~~~

Một endpoint có thể được chuyển sang controller khác mà hợp đồng public vẫn không đổi. Nếu contract path phản ánh class nội bộ, việc refactor gây đổi tên và diff không cần thiết.

Ưu tiên:

~~~text
contracts/
└── order-service/
    └── inventory/
        └── get_existing_200.groovy
~~~

**Contract mô tả behavior ở integration boundary, không mô tả cây package Java.** Nội bộ có thể thay đổi mà không làm giao diện thay đổi.

## 13. Contract source và provider test base class

SCC plugin có thể sinh các test classes từ contract source. Provider phải cung cấp base test class hoặc cấu hình tương ứng để generated tests có ứng dụng và fixture chạy được.

Một cấu trúc ví dụ:

~~~text
inventory-service/
├── src/main/java/.../
│   └── InventoryController.java
├── src/test/java/.../contract/
│   ├── ContractTestBase.java
│   └── InventoryFixtures.java
├── src/test/resources/
│   ├── application-contract-test.yml
│   └── contracts/
│       └── order-service/
│           └── inventory/
│               └── get_existing_200.groovy
└── pom.xml
~~~

`ContractTestBase` và `InventoryFixtures` là source test do provider sở hữu. Generated tests do SCC sinh trong build output sẽ dùng base class theo cấu hình plugin.

### Minh họa base test class

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("contract-test")
public abstract class ContractTestBase {

    @LocalServerPort
    protected int port;

    @BeforeEach
    void configure() {
        RestAssured.port = port;
        // Thiết lập test identity và reset fixture nếu cần.
    }
}
~~~

Đây là khung ví dụ. Nếu generated tests dùng MockMvc, RestAssured hoặc cơ chế transport khác, base class phải cấu hình đúng công cụ và lifecycle tương ứng. Không mặc định một base class phù hợp mọi kiểu verifier.

Base test class và fixture code nên có tên ổn định dựa trên phạm vi test, không theo một contract file cụ thể. Ví dụ `ContractTestBase` tốt hơn `BaseForGetInventory200Test`.

## 14. Fixture files nên nằm ở đâu?

Một số contract yêu cầu body lớn hoặc dữ liệu tham chiếu. Không nên nhân bản JSON dài nhiều lần nếu có thể quản lý một fixture riêng.

Một cách tổ chức:

~~~text
src/test/resources/
├── contracts/
│   └── order-service/
│       └── inventory/
│           └── get_existing_200.groovy
└── fixtures/
    └── inventory/
        ├── sku_42_available.json
        └── sku_42_out_of_stock.json
~~~

**Lưu ý:** tên folder `fixtures` là convention của dự án, không phải SCC tự động hiểu hoặc tải mọi fixture tại đó. Nếu contract tham chiếu external body file, dùng cú pháp resource loading mà DSL/plugin version hỗ trợ và đảm bảo path đúng khi build.

Fixture tốt cần:

- Có dữ liệu tối thiểu nhưng đủ thể hiện behavior.
- Dễ đọc và không chứa token, secret hoặc PII thật.
- Có tên gắn với business state.
- Không phụ thuộc dữ liệu production hoặc thời gian hiện tại.
- Được reset trước mỗi generated test khi cần.

Tên như `payload1.json` nên tránh; `sku_42_out_of_stock.json` cho biết dữ liệu mô tả điều gì.

## 15. Một contract nên mô tả một behavior rõ ràng

Hãy tránh dùng một file lớn cố gắng chứa mọi tình huống của một endpoint:

~~~text
get_inventory_everything.groovy
  - success
  - missing
  - unauthorized
  - out of stock
  - invalid input
~~~

Phần lớn quy trình SCC vận hành thuận lợi khi mỗi file contract diễn đạt một expectation rõ ràng. Với các trường hợp khác nhau về status, provider state hoặc business rule, tách file giúp:

1. Giữ tên và description nhất quán.
2. Dễ xác định mismatch trong generated test reports.
3. Review diff nhỏ hơn.
4. Xem xét breaking changes theo từng behavior.

Không chia một response thành nhiều contract files chỉ vì response có nhiều fields. Một file nên mô tả một interaction có ý nghĩa, không phải một field đơn lẻ.

## 16. Matching rules và quy ước tên file

Tên file diễn đạt tình huống, còn matching rules diễn đạt dữ liệu nào cần match chính xác và dữ liệu nào có thể thay đổi.

Ví dụ:

~~~text
get_inventory_existing_200.groovy
  request SKU: SKU-42
  response quantity: integer
  response available: boolean
~~~

Nếu quantity trong response không nhất thiết phải đúng 5, contract nên dùng matcher phù hợp thay vì exact example value. Nhưng không đặt tên file `get_any_value_200` rồi dùng matcher quá rộng: hợp đồng vẫn phải diễn đạt điều consumer thật sự cần.

Các quy tắc:

- Tên file mô tả **business scenario** và outcome.
- DSL mô tả **request/response**.
- Matching rules mô tả **mức linh hoạt** của giá trị.
- Generated tests và stubs là kết quả của công cụ.

Phân biệt giúp người đọc không coi tên file là nguồn kiểm tra duy nhất.

## 17. Có cần đặt tên theo REST resource?

Thông thường là có, vì REST endpoints là integration boundary ổn định. Ví dụ:

~~~text
contracts/
└── checkout-service/
    └── reservations/
        ├── post_created_201.groovy
        ├── post_conflict_409.groovy
        ├── get_existing_200.groovy
        └── delete_cancelled_204.groovy
~~~

Nhưng với API RPC-style hoặc một operation rất chuyên biệt, tên action có thể rõ hơn:

`post_recalculate_shipping_quote_200.groovy`

Chọn từ vựng nghiệp vụ mà cả consumer/provider teams hiểu. Tránh đặt file theo tên hàm Java như `calculateTotalAmountInternalMethod.groovy` khi đó không phải API contract.

## 18. Hợp đồng messaging nên tách phạm vi

Spring Cloud Contract cũng có thể mô tả message-driven interactions theo khả năng DSL/plugin. Nếu provider có cả HTTP và message contracts, nên tách các boundary:

~~~text
contracts/
├── http/
│   └── order-service/
│       └── inventory/
│           └── get_existing_200.groovy
└── messaging/
    └── fulfillment-service/
        └── stock/
            ├── stock_reserved_event.groovy
            └── stock_released_event.groovy
~~~

Đây là tổ chức đề xuất. Plugin cần cấu hình và hỗ trợ đúng loại contract, generated tests và transports liên quan.

Với messaging, tên nên phản ánh **event type và tình huống**, không dùng method/status HTTP:

- `stock_reserved_event.groovy`.
- `reservation_rejected_event.groovy`.
- `order_fulfilled_event.groovy`.

Không nên đặt tên `get_stock_reserved_200.groovy` cho event bất đồng bộ nếu không có HTTP response.

## 19. Quy ước tên cho error responses

Với HTTP errors, cùng status có thể xuất phát từ nhiều nguyên nhân:

~~~text
orders/
├── post_invalid_payload_400.groovy
├── post_missing_token_401.groovy
├── post_insufficient_scope_403.groovy
├── post_duplicate_order_409.groovy
└── post_rate_limited_429.groovy
~~~

Một error contract tốt nên thể hiện:

- Trigger/state tạo lỗi.
- HTTP status chính xác.
- Content type.
- Error body mà consumer thực sự dùng.
- Optional headers như correlation ID hoặc retry hints khi là một phần hợp đồng.

Nếu consumer xử lý hai error states khác nhau mặc dù cùng status 400, có thể tách hai contract files để test mã lỗi và message shape riêng.

### Tránh gắn thông tin triển khai tạm thời vào tên

Tên `post_error_when_redis_is_down_500.groovy` có thể quá gắn với dependency nội bộ. Nếu client chỉ phụ thuộc behavior `503 service unavailable` theo API, tên contract nên dùng behavior công khai. Có thể ghi nguyên nhân test trong description hoặc fixture nếu thật sự cần.

## 20. Hướng dẫn tổ chức Maven project

Một layout Maven phổ biến:

~~~text
inventory-service/
├── pom.xml
├── src/main/java/...
├── src/test/java/...
└── src/test/resources/contracts/
    └── order-service/
        └── inventory/
            ├── get_existing_200.groovy
            └── get_missing_404.groovy
~~~

Trong `pom.xml`, Spring Cloud Contract Maven plugin phải được cấu hình trong đúng module và gắn với lifecycle thích hợp. Provider build cần:

1. Tìm được contract sources.
2. Sinh test sources từ DSL.
3. Compile/run generated provider tests bằng test infrastructure đúng.
4. Sinh stubs và package artifact khi workflow yêu cầu.

Vị trí generated sources và property names có thể thay đổi theo phiên bản plugin. Khi custom contract source directory hoặc base class, sử dụng cấu hình plugin tương ứng thay vì chỉ chuyển file trên đĩa.

**Không commit generated tests vào `src/test/java` theo kiểu sửa tay** nếu plugin đang là nguồn sinh chuẩn; điều đó tạo hai bản sự thật dễ lệch.

## 21. Hướng dẫn tổ chức Gradle project

Với Gradle, contract sources vẫn thường nằm dưới:

`src/test/resources/contracts`

Ví dụ:

~~~text
inventory-service/
├── build.gradle
├── src/main/java/...
├── src/test/java/...
└── src/test/resources/contracts/
    ├── order-service/
    │   └── inventory/
    │       └── get_existing_200.groovy
    └── checkout-service/
        └── reservation/
            └── post_created_201.groovy
~~~

Spring Cloud Contract Gradle plugin cung cấp các tasks để sinh tests/stubs theo workflow và version đang dùng. Nếu dự án dùng Kotlin DSL cho build, cách viết cấu hình build script khác Groovy DSL, nhưng **contract DSL files** vẫn là nguồn mô tả hợp đồng độc lập.

Không nhầm `build.gradle.kts` (Gradle Kotlin DSL) với contract file `.groovy` (SCC Groovy DSL). Đuôi file và vị trí của chúng phục vụ những mục đích khác nhau.

## 22. Thư mục contract trong Maven multi-module

Với repository gồm nhiều modules:

~~~text
platform-services/
├── pom.xml
├── inventory-api/
│   └── src/main/java/.../
├── inventory-provider/
│   ├── pom.xml
│   ├── src/main/java/.../
│   └── src/test/resources/contracts/
│       └── order-service/
│           └── inventory/
│               └── get_existing_200.groovy
└── inventory-client/
    └── src/main/java/.../
~~~

Thường module triển khai provider và chạy SCC plugin là nơi thuận tiện để đặt contract sources, vì generated tests cần truy cập provider implementation. Nếu tổ chức đặt contracts trong module riêng hoặc repository riêng, cần cấu hình contract retrieval và classpath hợp lý.

Không để cả `inventory-provider/src/test/resources/contracts` và `inventory-api/src/test/resources/contracts` chứa bản sao cùng một contract nếu không có một cơ chế đồng bộ/nguồn sự thật rõ ràng.

### Module ownership

Một bảng ownership giúp giảm nhập nhằng:

| Module | Vai trò | Chứa contract sources? |
|---|---|---|
| `inventory-provider` | HTTP implementation, provider-side tests | Thường có |
| `inventory-api` | Public types/OpenAPI hoặc shared interfaces | Theo kiến trúc; không mặc định |
| `inventory-client` | Client library | Thường dùng stubs/consumer tests |
| `inventory-contracts` | Contract repository/module chuyên biệt | Có nếu được cấu hình làm nguồn |

Quan trọng nhất là một đường đi xác định từ contract sources đến generated provider tests và stub artifact.

## 23. Provider repository hay contract repository riêng?

Hai cách quản lý phổ biến:

### A. Contracts nằm cùng provider

~~~text
inventory-service/
├── src/main/java/...
└── src/test/resources/contracts/...
~~~

Ưu điểm:

- Source contract và provider implementation được review cùng commit.
- Dễ gắn generated tests với provider build.
- Ít bước đồng bộ nguồn contract.

Đánh đổi: consumer team phải phối hợp pull request trên provider repository hoặc quy trình nhận thay đổi.

### B. Contracts nằm trong repository riêng

~~~text
service-contracts/
└── inventory-service/
    ├── order-service/
    │   └── inventory/
    │       └── get_existing_200.groovy
    └── checkout-service/
        └── reservation/
            └── post_created_201.groovy
~~~

Ưu điểm:

- Contracts dễ được quản lý chung cho nhiều dự án.
- Consumer và provider teams có thể phối hợp trong một nơi dành cho API expectations.

Đánh đổi:

- Phải version/pin contract source cho provider build.
- Build cần cấu hình lấy contract từ đúng repository/revision.
- Phải đảm bảo test được chạy với đúng contract artifact; tránh lấy default branch thay đổi liên tục mà không ghi revision.

Trong SCC, việc dùng contract repository riêng phụ thuộc phương thức tích hợp và cấu hình plugin/contract dependency tương ứng. Không mặc định plugin tự khám phá repository từ tên thư mục.

## 24. Naming conventions khi có nhiều consumer cùng cung cấp contract

Quy tắc đặt tên nên giúp tránh xung đột:

~~~text
contracts/
├── order-service/
│   └── inventory/get_existing_200.groovy
├── billing-service/
│   └── inventory/get_existing_200.groovy
└── warehouse-service/
    └── inventory/get_existing_200.groovy
~~~

Ba file có cùng basename nhưng khác consumer scope, nên reviewer vẫn phân biệt được. Nếu công cụ publish hoặc quá trình flatten thư mục khiến có nguy cơ đè file, phải xác nhận generated output hoặc đặt tên toàn cục để tránh collision.

Không đặt tất cả file ở root rồi thêm suffix ngẫu nhiên:

~~~text
get_existing_200_a.groovy
get_existing_200_b.groovy
get_existing_200_c.groovy
~~~

**Đường dẫn đầy đủ** thường là định danh dễ đọc hơn basename đơn lẻ trong một repository lớn.

## 25. Sự khác nhau giữa contract file name và artifact coordinates

Consumer tải stub qua artifact repository dựa trên group, artifact, version và classifier, không phải bằng cách đoán tên file `get_inventory_existing_200.groovy`.

Ví dụ định danh stub artifact kiểu Maven:

`com.example.platform:inventory-service:1.8.0:stubs`

Ý nghĩa:

- `com.example.platform` là group.
- `inventory-service` là artifact.
- `1.8.0` là build/release version.
- `stubs` là classifier được dùng phổ biến trong SCC workflow.

Trong thực tế có thể có packaging và cấu hình bổ sung. Tên file contract nằm **bên trong nguồn/artifact stubs**, còn tọa độ artifact cho biết consumer tải bản stubs của provider version nào.

Không đổi tên các files contract mỗi lần provider tăng version. Version hóa bằng artifact và source revision, không bằng hậu tố file.

## 26. Consumer test sử dụng Stub Runner

Consumer Java/Spring có thể dùng Spring Cloud Contract Stub Runner để tải và khởi chạy stub artifact tương ứng, chẳng hạn theo cấu hình:

~~~text
Provider artifact:
  com.example.platform:inventory-service:1.8.0:stubs

Consumer application:
  order-service

Consumer test:
  gọi Stub Runner endpoint
  kiểm tra client deserialize/handle response theo expectation
~~~

Stub Runner không tự xác minh provider implementation thật trong consumer test. Provider cần chạy generated tests trước khi publish stubs; nếu không, stubs có thể mô phỏng behavior mà code provider chưa đáp ứng.

Nếu tổ chức dùng consumer-specific stub filtering, phải xác nhận convention folder naming và cách Stub Runner chọn stubs được hỗ trợ trong phiên bản đang dùng.

### Không dùng tên stub artifact như tên consumer

Tên artifact thường gắn với **provider** vì chính provider cung cấp stubs. Tên thư mục contract có thể gắn với **consumer** để tổ chức expectations. Hai định danh có vai trò khác nhau.

## 27. CI/CD: kiểm tra structure trước khi publish

Một pipeline provider tối thiểu có thể gồm:

~~~mermaid
flowchart TD
    A["Checkout provider + contract sources"] --> B["Kiểm tra naming conventions"]
    B --> C["Generate provider tests"]
    C --> D["Compile + run provider tests"]
    D --> E{"Provider contract tests PASS?"}
    E -->|Không| F["Fail build, sửa implementation/contract"]
    E -->|Có| G["Generate/package stubs"]
    G --> H["Publish versioned stubs"]
    H --> I["Consumer tests lấy đúng stub version"]
~~~

Các kiểm tra structure nên có chủ đích:

- Contract files nằm đúng source root.
- File extensions được plugin hỗ trợ.
- Basename duy nhất trong scope cần thiết.
- Tên phản ánh method/resource/scenario.
- Directory ownership rõ ràng.
- Không có contract trùng behavior ngoài ý muốn.
- Không có secret, token hoặc dữ liệu người dùng thật trong examples.

Tuy nhiên, **đừng coi lint naming pass là provider contract tests pass**. Generated tests phải thực sự chạy trên provider implementation.

## 28. Quy ước review khi thêm hoặc đổi contract

Một pull request thay contract nên cho reviewer trả lời:

1. Consumer nào cần behavior này?
2. Tên file có phản ánh operation và scenario không?
3. Đường dẫn đã nằm dưới consumer/feature đúng chưa?
4. Contract DSL có diễn đạt request/response thực sự được dùng không?
5. Có cần thêm branch lỗi hoặc trạng thái nghiệp vụ khác không?
6. Generated provider test có chạy trên code thật không?
7. Có breaking change với existing consumer không?
8. Stub artifact version nào sẽ chứa thay đổi?

Ví dụ PR có thể gồm:

~~~text
Change:
  add order-service/inventory/get_out_of_stock_200.groovy

Reason:
  order-service needs to distinguish zero stock.

Provider evidence:
  generated contract test for zero stock passes.

Distribution:
  new stubs included in next inventory-service artifact.
~~~

Đây là mẫu review note, không phải file mới phải tạo trong repository bài học.

## 29. Cách đổi tên hoặc di chuyển contract đã tồn tại

Việc đổi từ:

`contracts/test1.groovy`

sang:

`contracts/order-service/inventory/get_missing_404.groovy`

là một thay đổi tổ chức. Nhưng không nên chỉ di chuyển file rồi cho rằng mọi thứ chắc chắn vẫn đúng. Cần đánh giá:

- Plugin có quét thư mục con mới không?
- Generated test vẫn được tạo và chạy không?
- Stub mapping có thay đổi tên/đường dẫn ảnh hưởng consumer-specific filtering không?
- Consumer test có đang dựa vào stub artifact/version cũ không?
- Build cache hoặc generated output cũ có che việc contract bị bỏ sót không?

Một kế hoạch migration:

1. Chọn convention và công bố cho các team.
2. Liệt kê các contract có tên/đường dẫn cần chuẩn hóa.
3. Đổi từng nhóm theo consumer/feature.
4. Kiểm tra provider generated tests và stub artifacts tương ứng.
5. Cập nhật cách consumer lấy/lọc stubs khi workflow yêu cầu.
6. Chỉ sau đó loại convention cũ.

Giữ lịch sử Git để có thể truy vết; tránh thay đồng thời request/response semantics trong một PR đổi tên hàng loạt, trừ khi có lý do rõ.

## 30. Các anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách cải thiện |
|---|---|---|
| Tất cả contract tên `testN` | Không tra cứu được mục đích | Method + resource + scenario + outcome |
| Phân nhóm theo tên controller Java | Refactor implementation làm thay path | Nhóm theo consumer hoặc API boundary |
| Gắn provider build version vào file name | Tạo bản sao khi release | Version hóa bằng artifact/commit |
| Một contract mô tả nhiều status không liên quan | Debug khó, report không rõ | Tách theo interaction/behavior |
| Copy cùng contract vào nhiều modules | Nguồn sự thật bị phân nhánh | Một source root chính thức |
| Dùng contract source như runtime fixture | Test data bị gắn cứng vào DSL | Tách test fixture khi hợp lý |
| Commit generated tests rồi sửa tay | Generated output lệch DSL | Chỉnh source contract và plugin config |
| Trộn Groovy/YAML không có chủ đích | Khó review và chuyển đổi matcher | Quy định một DSL chính |
| Publish stubs trước khi provider tests pass | Consumer dùng behavior chưa được xác minh | Chặn publish theo provider test gate |
| Đổi folder consumer mà không kiểm stub filtering | Consumer nhận thiếu/sai stubs | Kiểm tra Stub Runner/plugin version |
| Contracts ở repository riêng không pin revision | Build không tái lập được | Pin contract revision/artifact |
| Nhét credential thật vào response/header sample | Rò rỉ dữ liệu | Dùng placeholders và test identities |

## 31. Bài tập: thiết kế cấu trúc contract cho inventory-service

**Bối cảnh:** `inventory-service` là Spring Boot provider. Ba consumer dùng các API sau:

- `order-service`: đọc SKU tồn tại, SKU thiếu và tồn kho bằng 0.
- `checkout-service`: tạo reservation thành công hoặc conflict.
- `warehouse-ui`: lấy báo cáo số lượng tồn kho.

Provider có HTTP API v1 và bắt đầu phát triển v2. Team muốn dùng Groovy DSL cho HTTP, còn message event có thể được bổ sung sau.

### Yêu cầu

1. Vẽ cây thư mục dưới `src/test/resources/contracts` theo consumer và resource.
2. Đặt tên tối thiểu sáu contract files theo một quy ước nhất quán.
3. Chỉ ra file nào mô tả success 200, created 201, missing 404 và conflict 409.
4. Viết Groovy contract cho `GET /v1/inventory/SKU-42` khi SKU tồn tại.
5. Viết YAML contract tương ứng và so sánh những phần giống nhau.
6. Đề xuất chỗ đặt `ContractTestBase` và fixture cho dữ liệu tồn kho.
7. Giải thích vì sao generated provider test không nên nằm trong contract source directory.
8. Nếu team thêm v2, xác định nơi đặt contract mà không gắn build version vào tên file.
9. Nêu khác biệt giữa tên contract file và Stub Runner artifact coordinates.
10. Đề xuất một PR review checklist bảo đảm việc rename folder không làm rơi generated tests/stubs.

### Một lời giải tham khảo cho cây thư mục

~~~text
inventory-service/
├── src/test/java/.../contract/
│   ├── ContractTestBase.java
│   └── InventoryFixtures.java
└── src/test/resources/
    ├── fixtures/inventory/
    │   ├── sku_42_available.json
    │   └── sku_42_out_of_stock.json
    └── contracts/
        ├── order-service/
        │   └── v1/inventory/
        │       ├── get_existing_200.groovy
        │       ├── get_missing_404.groovy
        │       └── get_out_of_stock_200.groovy
        ├── checkout-service/
        │   └── v1/reservations/
        │       ├── post_created_201.groovy
        │       └── post_conflict_409.groovy
        └── warehouse-ui/
            └── v1/inventory/
                └── get_summary_200.groovy
~~~

Đây là mô hình tổ chức đề xuất; nó chưa được chạy và không thay thế bước xác nhận cấu hình plugin của dự án thật.

## 32. Checklist áp dụng trong dự án

- [ ] Provider/module sở hữu contract sources đã được xác định.
- [ ] Contract root của plugin khớp thư mục thực tế.
- [ ] DSL extension và version được thống nhất.
- [ ] Tổ chức thư mục theo consumer/feature/API version có quy ước rõ.
- [ ] Tên HTTP contract chứa operation, business scenario và outcome khi cần.
- [ ] Tên message contract thể hiện event thay vì giả lập HTTP status.
- [ ] Một file mô tả một interaction/behavior có ý nghĩa.
- [ ] Description diễn đạt business expectation, không lặp tên test vô nghĩa.
- [ ] Contract không phụ thuộc tên class implementation.
- [ ] Base test class và fixtures thuộc test source được quản lý riêng.
- [ ] Generated tests và stub mappings không bị sửa tay như nguồn chính.
- [ ] Provider tests thực thi trên implementation trước khi publish stubs.
- [ ] Stub artifact có provider coordinates và version rõ ràng.
- [ ] Consumer-specific filtering được xác nhận theo SCC/plugin/Stub Runner version.
- [ ] Repository riêng (nếu dùng) có contract revision được pin.
- [ ] PR có reviewer từ team liên quan khi đổi integration behavior.
- [ ] Không chứa credentials, PII hoặc production data trong contract examples.
- [ ] CI phân biệt lỗi naming/source discovery với lỗi provider behavior.

## 33. Tổng kết

**Cấu trúc thư mục hợp đồng và quy ước đặt tên** giúp Spring Cloud Contract duy trì một nguồn sự thật rõ ràng cho các interaction giữa consumer và provider. Điểm khởi đầu thường là `src/test/resources/contracts`, sau đó chia theo consumer, API boundary và tình huống nghiệp vụ phù hợp với số lượng service, module và cách phân phối stubs của tổ chức.

Một tên file tốt giúp đọc được operation, resource, scenario và outcome; nhưng **file name không thay thế request/response DSL, matching rules hay generated provider tests**. Contract sources, test base classes, fixtures, generated outputs và versioned stubs cần có chỗ đứng riêng trong repository và build lifecycle.

Khi kết hợp naming conventions với việc chạy generated provider tests, publish stub artifacts đúng version và review thay đổi theo consumer ownership, đội Java/Spring có thể mở rộng Spring Cloud Contract qua nhiều dự án mà vẫn truy vết được hợp đồng nào bảo vệ behavior nào, ai đang phụ thuộc nó và thay đổi nào có thể phá vỡ tích hợp.
