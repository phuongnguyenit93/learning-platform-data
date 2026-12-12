# Khả năng tái sử dụng kết quả khi nội dung hợp đồng không đổi

## 1. Vấn đề thực tế: ứng dụng đổi phiên bản nhưng yêu cầu giao tiếp vẫn như cũ

Trong dự án Java/Spring có nhiều lần build mỗi ngày, không phải commit nào cũng thay đổi cách các ứng dụng giao tiếp qua HTTP. Nhóm có thể sửa logging, tối ưu truy vấn, đổi giao diện hoặc refactor một service mà các lời gọi API của consumer vẫn giữ nguyên. Nếu mỗi commit đều bắt toàn bộ provider xác minh lại mọi hợp đồng giống hệt, pipeline sẽ tiêu tốn thời gian mà không tạo thêm nhiều bằng chứng mới.

**Pact Broker có khả năng tái sử dụng bằng chứng provider verification cho nội dung Pact không đổi**, khi bằng chứng đã có vẫn đúng với phiên bản provider đang được đánh giá. Cơ chế này liên quan tới **nội dung hợp đồng** và **phiên bản ứng dụng**: hai thứ có quan hệ nhưng không phải một.

Ta dùng hai ứng dụng Spring Boot:

- `checkout-consumer`: ứng dụng xử lý giỏ hàng, gọi HTTP API để lấy thông tin sản phẩm.
- `product-provider`: ứng dụng cung cấp endpoint `GET /products/{id}`.

Consumer viết Pact test, xuất bản Pact cùng một version ứng dụng lên Broker. Provider lấy Pact liên quan về, chạy verification bằng ứng dụng thật và gửi kết quả lên Broker. Một bước như `can-i-deploy` sau đó đánh giá tính tương thích giữa các phiên bản đang định triển khai và đang chạy trong môi trường đích.

Mục tiêu của bài học thuộc chương **Phiên bản và nhánh** là hiểu **khi nào kết quả verification đã có có thể dùng lại, khi nào phải xác minh mới, và tại sao việc tái sử dụng không đồng nghĩa bỏ qua kiểm thử**. Kiến thức này phục vụ pipeline Pact và Pact Broker, đồng thời giúp bạn hiểu điểm khác biệt với cách quản lý contract/stub của Spring Cloud Contract.

## 2. Bốn đối tượng cần phân biệt

| Đối tượng | Ví dụ | Đối tượng đó mô tả |
|---|---|---|
| **Consumer application version** | `checkout-consumer@c101` | Bản build cụ thể đã tạo hoặc xuất bản hợp đồng |
| **Pact content** | Nội dung A: `GET /products/sku-42`, response có `id` và `name` | Tập interaction, provider states, matcher và dữ liệu kỳ vọng trên wire |
| **Provider application version** | `product-provider@p501` | Bản build cụ thể đã được dùng để kiểm chứng provider |
| **Verification result** | `p501` xác minh nội dung A: PASS | Bằng chứng phiên bản provider đáp ứng một nội dung Pact đã xác định |

Một **application version** nên là định danh bất biến, chẳng hạn Git commit SHA hoặc build ID gắn chính xác với artifact. `main` và `release/1.x` là tên nhánh có thể di chuyển qua nhiều commit; chúng không phải định danh build bất biến.

**Nội dung Pact** có thể được nhiều consumer versions sử dụng. Pact Broker nhận diện khi các bản publish trỏ tới cùng nội dung hợp đồng, lưu quan hệ giữa phiên bản ứng dụng và nội dung đó, đồng thời sử dụng các kết quả xác minh phù hợp đã lưu. Trong bài này gọi nội dung giống nhau là *A*, nội dung mới là *B*; các ký tự A/B là nhãn minh họa, **không phải** trường version riêng mà bạn phải nhập vào file Pact.

Kết quả verification được gắn với **provider version và nội dung Pact thực sự đã kiểm tra**. Không thể coi một kết quả PASS cho provider phiên bản khác hoặc Pact nội dung khác là tương đương chỉ vì tên endpoint giống nhau.

## 3. Một Pact cụ thể giữa hai ứng dụng Java/Spring

Consumer sử dụng client Spring để đọc sản phẩm:

```java
public record ProductDto(String id, String name) {}

public final class ProductGateway {
    private final RestClient client;

    public ProductGateway(RestClient client) {
        this.client = client;
    }

    public ProductDto getById(String id) {
        return client.get()
                .uri("/products/{id}", id)
                .retrieve()
                .body(ProductDto.class);
    }
}
```

Contract tương ứng yêu cầu provider có thể trả:

```http
GET /products/sku-42
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "sku-42",
  "name": "Mechanical Keyboard"
}
```

Phần khai báo Pact interaction với Pact JVM có thể viết:

```java
@Pact(consumer = "checkout-consumer")
RequestResponsePact existingProduct(PactDslWithProvider builder) {
    return builder
            .given("product sku-42 exists")
            .uponReceiving("get a product needed by checkout")
            .path("/products/sku-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                    .stringValue("id", "sku-42")
                    .stringType("name", "Mechanical Keyboard"))
            .toPact();
}
```

Đoạn mã là phần mô tả interaction; test thực tế còn cần Pact mock server, lời gọi `ProductGateway` và assertion. Nếu client production sử dụng Jackson DTO, test nên gọi chính client/DTO được Spring cấu hình. Khi chạy consumer contract test, Pact tạo file JSON thể hiện request và response cần bảo vệ. Mỗi phiên bản consumer publish Pact theo version riêng.

Trong ví dụ, **nội dung A** bao gồm tương tác `GET /products/sku-42`, state `product sku-42 exists`, response 200 và các kỳ vọng về JSON. Pact không mô tả SQL schema của provider, mọi field nội bộ hay toàn bộ nghiệp vụ giỏ hàng.

## 4. Lần đầu tiên: một nội dung Pact, một kết quả xác minh

Giả sử các bước sau đã diễn ra:

1. Consumer `c101` chạy Pact test và publish nội dung A lên Broker.
2. Provider `p501` tải nội dung A về, chuẩn bị provider state, chạy verification qua endpoint Spring Boot thật.
3. Verification PASS và kết quả được publish với `provider version = p501`.

```text
checkout-consumer@c101
          |
          | publishes
          v
     Pact content A  <----- verifies PASS ----- product-provider@p501
          |
          v
  Pact Broker giữ nội dung,
  quan hệ với c101 và bằng chứng p501/A
```

Đây là **bằng chứng cho nội dung A đối với provider p501**. Nó không tự chứng minh tính đúng đắn của mọi chức năng trong consumer c101, cũng không bảo đảm mọi bản build provider khác sẽ trả cùng response.

Nếu verification chạy thành công nhưng không được publish lên Broker, bước kiểm tra triển khai thông qua Broker có thể không thấy bằng chứng này. Cần phân biệt **test đã PASS trong terminal** với **Broker đã nhận verification result gắn đúng version**.

## 5. Tái sử dụng: consumer c102 ra đời, nhưng Pact vẫn là A

Nhóm sửa logic hiển thị trạng thái giỏ hàng trong `checkout-consumer`, tạo build `c102`. HTTP client vẫn gọi `GET /products/sku-42` và cần hai field `id`, `name` như trước. Consumer Pact test chạy lại và sinh nội dung A.

```text
checkout-consumer@c101 -----\
                            +----> Pact content A
checkout-consumer@c102 -----/             ^
                                          |
                                  PASS by provider@p501
```

| Quan sát | `c101` | `c102` |
|---|---|---|
| Application version | c101 | c102 |
| Source/build | Build trước refactor | Build sau refactor |
| Pact được tạo | A | A |
| Tương tác HTTP consumer cần | Như ví dụ | Giữ nguyên |
| Provider đang xét | p501 | p501 |
| Kết quả verification hiện có cho p501/A | PASS | Cùng bằng chứng p501/A có thể được Broker sử dụng |

Khi consumer publish Pact dưới version `c102`, Broker ghi nhận **c102 sử dụng nội dung A**. Vì p501 đã verify thành công chính nội dung A, Broker có thể dùng kết quả p501/A đang lưu trong đánh giá tương thích cho c102 đối với p501. Không nhất thiết phải tạo một kết quả provider verification mới chỉ để xác minh lại **cùng Pact content** với **cùng provider version**.

**Ba điều kiện then chốt cho ví dụ tái sử dụng:**

- Nội dung Pact mà c102 publish được Broker nhận diện là cùng nội dung A đã xác minh (không chỉ “trông gần giống”).
- Bằng chứng PASS đã có là của **đúng provider version p501**, đúng cặp participant/contract có liên quan, không phải một build provider khác.
- Bằng chứng được Broker ghi nhận và truy vấn triển khai chọn đúng phiên bản consumer/provider, branch và môi trường đích.

Việc bản c102 có Pact giống c101 **không bảo đảm c102 không có lỗi khác**: consumer vẫn phải chạy unit test, Pact consumer test và các kiểm thử cần thiết với chính mã c102. Tái sử dụng ở đây là **bằng chứng provider đã đáp ứng Pact content A**, không phải miễn kiểm thử consumer.

### Tại sao vẫn publish Pact cho c102?

Nếu không publish dưới version c102, Broker không có thông tin chắc chắn rằng **phiên bản c102** đang dùng Pact A. Một bản c102 không được khai báo trên Broker khó được đánh giá đúng bằng lệnh `can-i-deploy` với version đó. Vì vậy workflow thường là:

```text
Build c102
   |
   v
Run consumer Pact tests
   |
   v
Publish Pact A + consumer version c102 + branch
   |
   v
Broker nhận diện nội dung A đã có
   |
   v
Broker dùng verification result phù hợp khi đánh giá c102 với p501
```

Bạn **không cần tự tạo tên “hợp đồng A phiên bản 2”** khi chỉ ứng dụng thay đổi. Broker quản lý mối quan hệ giữa nội dung hợp đồng và các phiên bản ứng dụng.

## 6. Những trường hợp KHÔNG được suy ra tái sử dụng

### 6.1. Provider chuyển từ p501 lên p502

Giả sử `product-provider` nâng cấp Spring Boot, đổi Jackson serializer, refactor controller hoặc tối ưu database và tạo bản `p502`. Consumer vẫn sử dụng Pact A.

```text
Pact A ----- verified PASS by -----> provider@p501
   |
   +------- needs evidence for ----> provider@p502
```

Kết quả PASS của p501 **không tự chứng minh** p502 đáp ứng A. Một thay đổi mapping DTO có thể vô tình đổi `name` thành `displayName` dù logic service vẫn đúng. Provider verification cần chạy với artifact p502 và công bố kết quả gắn với phiên bản này. Không tự sao chép hoặc sửa version của kết quả p501 để làm như p502 đã PASS.

Nguyên tắc: nội dung Pact không đổi giúp tránh **xác minh lặp chỉ do consumer version đổi**; nó không cho phép suy đoán khả năng tương thích của **provider version mới**.

### 6.2. Consumer c103 tạo nội dung Pact B

Phiên bản `c103` yêu cầu thêm giá bán:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "unitPrice": 49.90,
  "currency": "USD"
}
```

Pact test của consumer bổ sung matcher cho `unitPrice` và `currency` nên tạo **nội dung B**. Kết quả p501/A PASS không chứng minh p501/B PASS.

Điều này **không có nghĩa p501 chắc chắn FAIL B**. Provider p501 có thể đã trả cả hai field mới trong response thật dù Pact A chưa yêu cầu chúng. Cần chạy verification cho nội dung B; chỉ kết quả thực tế mới cho biết p501 có đáp ứng B không.

### 6.3. Cùng path nhưng matcher hoặc provider state khác

Ví dụ cả Pact A và B đều có `GET /products/sku-42`, nhưng:

- A chỉ yêu cầu field `name` là một chuỗi; B yêu cầu chính xác một giá trị có ý nghĩa.
- A chấp nhận HTTP status 200; B mô tả thêm trường hợp lỗi 404.
- A có state `product sku-42 exists`; B có state `product sku-42 is out of stock`.
- A kiểm tra JSON number; B kỳ vọng JSON string ở cùng field.

Đó là những nội dung hợp đồng khác nhau có khả năng tạo yêu cầu xác minh khác. Không quyết định tái sử dụng chỉ bằng cách so sánh path, DTO class name hoặc tên interaction.

### 6.4. Đổi nội dung JSON “không có ý nghĩa” với con người

Đổi giá trị ví dụ, mô tả interaction, matcher hoặc định dạng xuất file có thể làm file Pact khác. Tùy nội dung và cách Broker nhận diện, kết quả có thể không còn được áp dụng như trường hợp nội dung giống hệt. **Sự tương đương về mặt nghiệp vụ không mặc định là sự đồng nhất nội dung do Broker nhận diện.**

Muốn biết một lần publish có được liên kết với Pact content cũ và bằng chứng cũ hay không, hãy xem dữ liệu Broker và kết quả `can-i-deploy`, không tự suy luận từ một phép so sánh sơ lược vài field.

## 7. Ma trận ví dụ: kết quả nào có thể dùng?

Giả sử Broker có lịch sử sau:

| Consumer version | Pact content | Provider version | Bằng chứng hiện có | Kết luận cho cặp đó |
|---|---|---|---|---|
| c101 | A | p501 | p501/A = PASS | Có bằng chứng phù hợp |
| c102 | A | p501 | p501/A = PASS | Có thể tái sử dụng bằng chứng đã có |
| c103 | B | p501 | Chưa có p501/B | Chưa đủ bằng chứng |
| c103 | B | p502 | p502/B = PASS | Có bằng chứng phù hợp |
| c102 | A | p502 | Chưa có p502/A | Không được suy ra từ p502/B |
| c104 | A | p501 | p501/A = PASS | Có thể tái sử dụng nếu c104 đã publish A |
| c104 | A | p503 | Chưa có p503/A | Provider mới cần bằng chứng tương ứng |

Những giá trị PASS/“chưa có” là **dữ liệu giả định để học cách suy luận**. Quyết định deploy thực tế còn phụ thuộc phiên bản nào đang chạy tại môi trường đích và những Pact nào được chọn để đánh giá.

### Cùng Pact content không đồng nghĩa cùng khả năng deploy

Ví dụ production đang chạy provider p502 nhưng mới chỉ có verification p502/B. Consumer c102 vẫn dùng A; dù p502 có thể hỗ trợ A, Broker cần bằng chứng phù hợp với A hoặc các quan hệ tương thích được ghi nhận hợp lệ. **Có kết quả PASS cho B không tự thay thế kết quả PASS cho A.**

Nếu staging chạy p501 và production chạy p502, cùng consumer version c102 có thể có kết quả kiểm tra triển khai khác nhau ở hai môi trường. `can-i-deploy` là câu hỏi theo **phiên bản và môi trường cụ thể**, không phải cờ PASS cố định của Pact A.

## 8. Branch và environment: tái sử dụng bằng chứng, chọn hợp đồng nào?

Một provider có thể phục vụ nhiều consumer versions cùng lúc. Ví dụ:

- `checkout-consumer@c101` ở production, Pact A.
- `checkout-consumer@c102` trên `main`, cũng Pact A.
- `checkout-consumer@c103` trên nhánh tính năng, Pact B.

Ở provider pipeline, chiến lược lấy hợp đồng có thể dựa trên các consumer versions deployed/released tại môi trường, các Pact mới nhất của nhánh chính và chính sách WIP/pending. Cơ chế lựa chọn Pact quyết định **những nội dung nào cần xem xét**; cơ chế tái sử dụng kết quả dựa trên **những nội dung nào đã có bằng chứng xác minh phù hợp**.

| Thành phần | Câu hỏi nó trả lời |
|---|---|
| Consumer version | Bản checkout nào đang được xem xét? |
| Consumer branch | Pact được publish từ nhánh phát triển nào? |
| Provider version | Bản product-provider nào đã chạy verification? |
| Pact content | Các request/response và matcher cụ thể cần hỗ trợ là gì? |
| Environment | Phiên bản nào thực sự đang chạy hoặc được đánh dấu released tại đích? |
| Verification result | Với nội dung này, provider version đó đã PASS/FAIL chưa? |
| `can-i-deploy` | Có đủ bằng chứng tương thích để triển khai phiên bản được hỏi vào môi trường đích không? |

Không dùng `main`, `latest` hoặc tên environment thay thế cho **application version bất biến**. Branch đổi theo commit; hai branch có thể cùng publish nội dung A, nhưng vẫn phải xác định những phiên bản ứng dụng và môi trường cụ thể.

### Pending và WIP không phải bằng chứng PASS

Một Pact mới trên nhánh tính năng có thể được chọn để kiểm tra như pending/WIP Pact, tùy cấu hình Broker và Pact JVM. Cơ chế pending giúp kiểm soát việc một failure mới ảnh hưởng đến trạng thái pipeline provider như thế nào. Nó **không biến failure thành PASS**, và cũng không chứng minh hợp đồng mới có thể deploy. Khi kết quả bị đánh dấu pending, hãy phân biệt trạng thái verification thật với quyết định có làm fail job hay không.

## 9. Consumer pipeline: vẫn chạy test và publish mỗi version

Một pipeline consumer Spring Boot có thể thực hiện:

1. Checkout đúng Git commit sẽ tạo consumer version bất biến.
2. Build và chạy unit test, consumer Pact test bằng HTTP client thật hoặc mock server Pact.
3. Đọc các Pact file do test tạo, ví dụ `target/pacts` (Maven) hoặc `build/pacts` (Gradle).
4. Publish Pact lên Broker với **consumer version** của build và metadata branch phù hợp.
5. Trước khi triển khai, gọi `can-i-deploy` cho version và environment đích.
6. Sau khi triển khai thành công, ghi nhận deployment/release lên Broker theo quy trình của nhóm.

Ví dụ lệnh minh họa với Pact Broker CLI trong shell POSIX (CLI phải được cài và Broker credential được cấp an toàn qua môi trường):

```bash
# Version là commit hoặc build ID bất biến của checkout-consumer.
pact-broker publish ./target/pacts \
  --consumer-app-version "c102" \
  --branch "main"

pact-broker can-i-deploy \
  --pacticipant "checkout-consumer" \
  --version "c102" \
  --to-environment "production"
```

Cú pháp và cơ chế authentication phụ thuộc phiên bản công cụ đang dùng. Trên Windows PowerShell, cách xuống dòng khác shell POSIX. Các câu lệnh trên là ví dụ quy trình, không phải lệnh đã được thực thi. Nếu `target/pacts` không tồn tại thì cần kiểm tra cấu hình test output của dự án.

**Không bỏ bước publish chỉ vì Pact file giống trước.** Broker vẫn cần biết `c102` tồn tại và nội dung nào thuộc version đó. Ngược lại, không cần tự sửa tên Pact file để bắt nó có thêm một “contract version” mới nếu interaction vẫn vậy.

### Có nên tự viết một bước so sánh hash để bỏ qua việc publish?

Thông thường **không**. Việc tự so sánh hash file tại CI có thể nhầm do serialization, thứ tự property, metadata hoặc vị trí output. Dùng chức năng quản lý nội dung hợp đồng và bằng chứng verification của Broker thay vì duy trì một bản sao logic kiểm tra tương đương trong pipeline. Quan trọng hơn, bỏ publish vì file giống có thể làm mất liên kết giữa consumer version mới và Pact content trên Broker.

## 10. Provider pipeline: xác minh bản provider đang được phát hành

Provider verification trong Spring Boot có thể đi qua HTTP target chạy cổng ngẫu nhiên, để kiểm tra serializer, controller và request mapping thật:

```java
@Provider("product-provider")
@PactBroker
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ProductProviderContractTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void before(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product sku-42 exists")
    void existingProductState() {
        // Chuẩn bị dữ liệu riêng trong database test, có thể chạy lặp lại.
    }
}
```

Đây là khung ví dụ; cần bổ sung dependency/import, URL và credential Broker, consumer selectors, cấu hình publish verification result và provider version tương ứng với Pact JVM đang sử dụng. Các điều kiện này **không tự xuất hiện** chỉ vì có `@PactBroker`.

Khi provider build mới là p502, pipeline lấy Pact liên quan, chạy verification với artifact p502, publish result kèm đúng version/branch, sau đó dùng kết quả để kiểm tra deploy. Ngay cả khi tất cả consumer vẫn publish Pact A, việc chứng minh p501/A PASS không thay thế verification p502/A.

Provider state `product sku-42 exists` phải thiết lập fixture ổn định, tránh phụ thuộc dữ liệu production hay một test khác chạy trước. Nếu test không lặp lại được, kết quả verification có thể sai lệch và mất giá trị đối với quy trình tái sử dụng.

## 11. Pact Broker và Spring Cloud Contract khác nhau ở điểm nào?

Pact theo hướng consumer-driven: consumer sinh nội dung hợp đồng từ tương tác mà mình thực sự sử dụng; provider xác minh và publish result lên Broker. Việc **tái sử dụng bằng chứng cho cùng nội dung Pact và cùng provider version** là hành vi dựa trên dữ liệu Broker quản lý.

Spring Cloud Contract thường lưu hợp đồng cùng provider, sinh test provider và stub (ví dụ dưới dạng artifact Maven) để consumer tải về. Một stub artifact cũ có thể được nhiều consumer builds dùng nếu contract tương thích, nhưng việc tái sử dụng artifact **không tự tạo ra verification result trong Pact Broker**. Nếu nhóm sử dụng Spring Cloud Contract mà không dùng Pact Broker, họ cần chính sách versioning, generated tests và release gate phù hợp với quy trình đó.

Không trộn lẫn “consumer dùng lại stub” với “Pact Broker dùng lại kết quả provider verification”. Một bên là tái sử dụng vật liệu mô phỏng HTTP cho test, bên kia là tái sử dụng **bằng chứng một phiên bản provider đã đáp ứng nội dung hợp đồng**.

## 12. Những giới hạn cần ghi nhớ

**Giới hạn 1 — Không thay thế kiểm thử cho consumer mới.** C102 có thể dùng cùng Pact A nhưng logic trong service mới vẫn có bug. Chạy unit/integration test và consumer Pact test trên build c102 trước khi publish.

**Giới hạn 2 — Không thay thế verification cho provider mới.** P502 có thể khác p501 ở route, status, Jackson DTO, security filter hoặc xử lý request dù contract A không đổi.

**Giới hạn 3 — Không suy ra nội dung giống nhau chỉ từ cùng method/path.** Provider states, request/response headers, body, matcher và các interaction khác đều quan trọng.

**Giới hạn 4 — Không suy ra deploy an toàn chỉ từ một PASS.** Cần đúng phiên bản, đúng nội dung Pact, đúng provider và dữ liệu môi trường đích. Một PASS từng xảy ra ở branch khác không tự động trả lời mọi yêu cầu release.

**Giới hạn 5 — Kết quả âm tính không được “tái sử dụng như thành công”.** Nếu p501/A FAIL, việc c102 publish cùng A không biến nó thành PASS. Không có bằng chứng tương thích hợp lệ thì không được bỏ qua lỗi chỉ vì nội dung Pact đã được Broker nhận diện là cũ.

**Giới hạn 6 — Kết quả verification phải được publish đúng cách.** Pact Broker không quan sát tự động mọi lệnh test chạy trong laptop. Nếu job chỉ in PASS ra terminal nhưng không gửi verification result, Broker không thể dựa vào bằng chứng đó cho `can-i-deploy`.

**Giới hạn 7 — Không tái sử dụng nhầm giữa các participant.** Một kết quả verification cho cặp `checkout-consumer / product-provider` không phải giấy chứng nhận cho một consumer hoặc provider khác chỉ vì có cấu trúc JSON tương tự.

## 13. Chẩn đoán các tình huống thường gặp

| Hiện tượng | Nguyên nhân cần xem xét | Hành động phù hợp |
|---|---|---|
| Build c102 publish Pact giống c101 nhưng `can-i-deploy` chưa cho phép | Thiếu provider verification tương ứng với version trong môi trường đích, thiếu dữ liệu deployment hoặc publish c102 sai version | Kiểm tra dữ liệu Broker theo c102 và environment, không chỉ so sánh Pact file |
| Provider p502 có HTTP API trông y hệt p501 nhưng chưa được đánh giá | Chưa chạy hoặc chưa publish verification cho p502 | Verify chính build p502 với các Pact liên quan |
| Pact A và Pact B cùng path nhưng không tái sử dụng được kết quả | Có khác biệt matcher, body, provider state hoặc nội dung mà Broker nhận diện | So sánh đầy đủ interaction và chạy verification cần thiết |
| Consumer mới có Pact A, verification p501/A đã PASS nhưng vẫn lỗi nghiệp vụ | Contract test chỉ bảo vệ các điều khoản HTTP đã biểu diễn | Kiểm tra unit/integration/business tests của consumer mới |
| Broker hiển thị Pact nhưng không hiển thị kết quả verify | Provider job chưa publish result hoặc dùng sai provider version | Kiểm tra cấu hình publish, participant, version và thông tin xác thực |
| Provider test dùng pending Pact bị FAIL nhưng pipeline không đỏ | Quy tắc pending tách việc báo failure với policy build | Không coi failure thành PASS; kiểm tra `can-i-deploy` trước triển khai |
| Kết quả khác nhau giữa staging và production | Mỗi môi trường có tập phiên bản deployed khác nhau | Truy vấn `can-i-deploy` cho từng môi trường đích và version chính xác |

## 14. Bài thực hành mô phỏng lịch sử Broker

Không cần triển khai hai ứng dụng thật để trả lời phần đầu; phần sau có thể thực hành trên một Broker cục bộ với Pact JVM, Maven hoặc Gradle.

### Phần A: suy luận từ dữ liệu giả định

Giả sử các lần publish và verification lần lượt là:

```text
1) c101 publishes A
2) p501 verifies A -> PASS (published)
3) c102 publishes A
4) c103 publishes B
5) p501 verifies B -> FAIL (published)
6) p502 verifies A -> PASS (published)
7) p502 verifies B -> PASS (published)
8) c104 publishes A
```

Hãy trả lời:

1. Ở bước (3), vì sao c102 có thể dùng bằng chứng p501/A mà không cần xác minh lại chỉ vì version consumer thay đổi?
2. Ở bước (4), vì sao chưa thể khẳng định p501 đáp ứng B?
3. Ở bước (6), vì sao phải tạo kết quả cho p502/A dù p501/A đã PASS?
4. Ở bước (8), c104 có thể dùng những kết quả nào khi xét riêng Pact A?
5. Nếu production đang có p501 ở thời điểm bước (5), c103 có đủ bằng chứng để deploy không? Nếu production chuyển sang p502 ở bước (7), điều gì thay đổi?

**Gợi ý:** c104 sử dụng A và có thể hưởng lợi từ bằng chứng p501/A hoặc p502/A tùy provider version được hỏi. c103 cần B nên không lấy PASS cho A để thay thế. Kết quả thực tế của `can-i-deploy` còn phụ thuộc việc Broker được cập nhật đầy đủ deployment/release của môi trường.

### Phần B: quan sát bằng công cụ thực tế

1. Trong `checkout-consumer`, tạo Pact cho `GET /products/sku-42` và publish cùng commit SHA c101.
2. Dùng `product-provider` phiên bản p501 chạy verification, chuẩn bị dữ liệu test cô lập và publish PASS.
3. Chỉnh sửa code consumer không liên quan HTTP interaction; tạo version c102, chạy lại consumer Pact tests và publish.
4. Quan sát trong Broker: có version mới c102, nhưng Pact content mà c101/c102 sử dụng vẫn tương đương theo cơ chế nhận diện nội dung của Broker.
5. Dùng `can-i-deploy` kiểm tra c102 với environment có provider p501 và đọc kết quả bằng chứng mà Broker trả về.
6. Bổ sung yêu cầu `currency` ở consumer, tạo Pact nội dung B dưới version c103; quan sát trạng thái verification đối với provider p501.
7. Tạo provider build p502, chạy verification với Pact A/B liên quan, publish result, kiểm tra lại khả năng triển khai.

Ghi chép theo bảng:

| Consumer version | Pact content | Provider version | Verification | Environment cần đánh giá | Kết quả `can-i-deploy` |
|---|---|---|---|---|---|
| c101 | A | p501 | PASS | staging | Ghi lại khi chạy |
| c102 | A | p501 | Dùng bằng chứng p501/A | staging | Ghi lại khi chạy |
| c103 | B | p501 | PASS/FAIL thực tế | staging | Ghi lại khi chạy |
| c103 | B | p502 | PASS/FAIL thực tế | production | Ghi lại khi chạy |

Khi thực hành với Broker thật, không đánh dấu thủ công PASS cho một trường chưa kiểm tra. Nếu `can-i-deploy` báo thiếu bằng chứng, xác định rõ đó là thiếu Pact publish, provider result hay dữ liệu môi trường.

## 15. Tự đánh giá

Bạn nắm được chủ đề khi giải thích được:

- Một consumer **version mới** có thể tạo **cùng Pact content**; Broker biết version mới thuộc nội dung nào khi consumer publish đúng cách.
- Một kết quả provider verification đã được publish cho **cùng Pact content và cùng provider version** có thể được Broker sử dụng lại trong đánh giá tương thích cho consumer version khác dùng cùng nội dung đó.
- Nếu **Pact content đổi** hoặc **provider version đổi**, không được suy ra khả năng tương thích từ kết quả cũ không còn phù hợp.
- Việc tái sử dụng bằng chứng không thay thế việc chạy **consumer Pact tests**, kiểm thử ứng dụng mới, quản lý dữ liệu provider state và kiểm tra `can-i-deploy` theo version/environment cụ thể.
- Branch và environment giúp chọn đúng Pact/phiên bản để đánh giá; chúng không thay thế application version bất biến.

Trong hệ thống Java/Spring có nhiều build độc lập, nhận thức đúng về khả năng tái sử dụng này giúp giảm xác minh lặp không cần thiết, vẫn giữ lịch sử bằng chứng đáng tin cậy và kiểm soát các thay đổi phá vỡ tích hợp trước khi triển khai.
