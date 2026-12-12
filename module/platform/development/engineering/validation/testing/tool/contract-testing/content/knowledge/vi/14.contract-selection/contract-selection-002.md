# Chọn hợp đồng trên nhánh chính

Trong kiểm thử hợp đồng với Pact, provider không chỉ cần biết **có những file Pact nào**, mà còn phải chọn **những Pact nào đáng được xác minh tại thời điểm hiện tại**. Giả sử `catalog-service` phục vụ `order-service`, `search-service` và `recommendation-service`. Mỗi consumer có nhiều phiên bản đang phát triển trên các nhánh khác nhau. Nếu provider xác minh tất cả Pact từ mọi nhánh thử nghiệm, pipeline có thể bị nhiễu bởi yêu cầu chưa được thống nhất. Nếu chỉ lấy một file Pact cũ, pipeline có thể xanh nhưng bỏ lỡ yêu cầu mới trên nhánh chính.

Một lựa chọn phổ biến là **chọn Pact từ phiên bản mới nhất trên nhánh chính của từng consumer** (*main-branch consumer version selection*). Pact Broker hỗ trợ selector mô tả ý định này, thường biểu diễn bằng `mainBranch: true`. Cách chọn đó đặc biệt hữu ích cho provider CI chạy thường xuyên: mỗi lần build provider được kiểm tra trước các hợp đồng mà consumer đã công bố từ luồng phát triển chính.

Tuy nhiên, **chọn hợp đồng trên nhánh chính không đồng nghĩa chọn toàn bộ hợp đồng cần hỗ trợ khi triển khai**. Consumer đang chạy trong production có thể là phiên bản cũ hoặc phát hành từ một nhánh khác. Vì vậy, bài học không chỉ hướng dẫn cách dùng main-branch selector, mà còn giải thích phạm vi bằng chứng nó cung cấp, kết hợp với các selector khác, provider states, Pact Broker và `can-i-deploy` trong Java/Spring và CI/CD.

## 1. Tại sao phải chọn Pact thay vì xác minh tùy tiện?

Trong mô hình consumer-driven contract testing:

1. Consumer test chạy HTTP client hoặc message handler thật của consumer trước Pact mock/test harness.
2. Test tạo Pact mô tả những request/response hoặc message mà consumer cần.
3. Consumer CI publish Pact kèm phiên bản và branch vào Pact Broker.
4. Provider CI truy vấn Broker để lấy các Pact cần kiểm tra.
5. Provider verification chạy trên implementation thật, rồi publish PASS/FAIL theo provider version.
6. Release pipeline dùng những bằng chứng đã lưu để kiểm tra các tổ hợp phiên bản cần triển khai.

Bước thứ tư là **contract selection**. Nếu chọn sai tại đây, một kết quả verification có thể chính xác với Pact đã tải nhưng **không đủ đại diện cho các consumer đang cần hỗ trợ**.

```mermaid
flowchart LR
    C["Consumer versions trên nhiều nhánh"] --> B[("Pact Broker")]
    B --> S{"Chính sách selector"}
    S --> M["Pact từ main branch"]
    S --> D["Pact của versions deployed/released"]
    S --> F["Pact feature/WIP nếu cần"]
    M --> V["Provider verification"]
    D --> V
    F --> V
    V --> R["Result gắn provider version"]
```

**Pact Broker không tự đoán ý định phát hành của tổ chức.** Một chính sách selector rõ ràng quyết định provider CI sẽ được yêu cầu chứng minh tương thích với những consumer versions nào.

## 2. Phân biệt application version, branch và Pact content

Ba khái niệm dưới đây liên quan nhưng **không thay thế nhau**:

| Khái niệm | Ví dụ | Diễn giải |
|---|---|---|
| Consumer version | `a41d9e2` | Một build/commit của `order-service` |
| Consumer branch | `main` hoặc `feature/new-price` | Luồng phát triển mà version thuộc về |
| Pact content | `GET /api/products/KB-42` cần `priceMinor` | Nội dung hợp đồng do consumer version công bố |

Một phiên bản consumer nằm trên nhánh chính **không phải** tên `main`. Nó phải có version bất biến, chẳng hạn commit SHA hoặc build ID. Ngược lại, một Pact có nội dung giống nhau có thể được publish bởi nhiều phiên bản consumer; Broker có thể liên kết cùng nội dung với các phiên bản đó.

Ví dụ lịch sử của `order-service`:

| Consumer version | Branch | Pact với catalog | Ghi chú |
|---|---|---|---|
| `o-101` | `main` | Yêu cầu `price` | Bản cũ |
| `o-102` | `main` | Yêu cầu `priceMinor` | Bản mới nhất trên main |
| `o-103` | `feature/coupons` | Yêu cầu `promotionCode` | Chưa merge |
| `o-100` | `release/1.x` | Yêu cầu `price` | Có thể vẫn đang deploy |

Một main-branch selector hướng tới `o-102`, **không tự chọn `o-103`** chỉ vì nó là commit có thời gian publish mới nhất trên toàn repository. Nhưng selector này cũng **không tự giữ lại `o-100`** chỉ vì bản đó vẫn đang chạy ở production.

### Không nhầm “Pact mới nhất” với “version consumer mới nhất”

Một consumer version mới có thể không thay đổi Pact content. Ví dụ `o-104` sửa giao diện, nhưng Pact với catalog giống `o-102`. Main-branch selector vẫn gắn với consumer version mới nhất được Broker biết; verification có thể tái sử dụng bằng chứng phù hợp nội dung Pact theo cách Broker quản lý các kết quả. Tuy nhiên version và branch metadata vẫn phải được công bố đúng.

## 3. “Nhánh chính” được hiểu theo phía consumer

Đây là điểm dễ bị nhầm lẫn nhất:

- **Nhánh chính của consumer:** nhánh mà consumer công bố Pact, ví dụ `order-service/main`.
- **Nhánh của provider:** nhánh mã của `catalog-service` đang chạy verification, ví dụ `catalog-service/feature/fix-price`.
- **Nhánh mặc định trên Git hosting:** tên nhánh ở repository Git. Broker chỉ dựa trên thông tin được công bố/cấu hình; không thể mặc định hiểu mọi repository có nhánh tên `main`.

Khi provider CI dùng selector `mainBranch: true`, mục đích là chọn **Pact từ nhánh chính của các consumer liên quan tới provider**, chứ **không** chỉ lấy Pact nếu provider đang chạy trên nhánh main.

Ví dụ:

```text
Provider under test:
  catalog-service@c-205
  provider branch: feature/rename-price

Consumer candidates in Broker:
  order-service@o-102      branch=main
  order-service@o-103      branch=feature/coupons
  search-service@s-055     branch=trunk
  recommendation@r-019    branch=main
```

Nếu Broker đã biết `main` là nhánh chính của order, `trunk` là nhánh chính của search và `main` là nhánh chính của recommendation, một main-branch selector có thể chọn Pact từ **cả ba consumer**, mặc dù tên nhánh chính khác nhau.

**Chính sách selector dựa trên metadata Broker, không dựa vào suy đoán tên nhánh.** Cần cấu hình hoặc công bố main-branch information theo khả năng của Broker đang sử dụng.

## 4. Main-branch selector được biểu diễn như thế nào?

Trong cơ chế lựa chọn phiên bản consumer của Pact Broker, một selector điển hình là:

```json
{
  "consumerVersionSelectors": [
    {
      "mainBranch": true
    }
  ]
}
```

Đây là **mô hình selector JSON**, không phải một HTTP request hoàn chỉnh: endpoint, cách gửi payload, token, authentication và cấu trúc các trường bao ngoài tùy client/API/version. Ý nghĩa của `mainBranch: true` là yêu cầu chọn những consumer versions tương ứng với **nhánh chính của từng consumer**.

Trong các workflow Pact Broker hiện đại, selector này thường nhắm đến **version mới nhất trên main branch của mỗi consumer** thay vì mọi commit trong toàn bộ lịch sử nhánh. Để biết chính xác tập Pact được trả về và quy tắc version-selection, phải kiểm tra phiên bản Broker, client và metadata consumer được công bố.

### Main branch không nhất thiết có tên “main”

Ví dụ tổ chức có:

| Consumer | Main branch của consumer | Kết quả mong muốn |
|---|---|---|
| `order-service` | `main` | Pact mới nhất từ `main` |
| `search-service` | `trunk` | Pact mới nhất từ `trunk` |
| `legacy-invoicing` | `master` | Pact mới nhất từ `master` |

Một selector `mainBranch: true` nêu **ý định chung** mà không buộc tất cả repository phải sử dụng cùng một chuỗi tên nhánh.

Ngược lại, selector chỉ rõ:

```json
{
  "consumerVersionSelectors": [
    {
      "branch": "main"
    }
  ]
}
```

có ý nghĩa khác: nó nhắm đến **nhánh có tên `main`** theo quy tắc API selector của client, nên có thể bỏ qua consumer dùng `trunk` hoặc `master` làm nhánh chính. Cú pháp và các tùy chọn chọn phiên bản mới nhất cần được kiểm tra với phiên bản Pact Broker/client cụ thể.

### Điều kiện để main-branch selector hoạt động

- Consumer đã publish Pact cùng version bất biến.
- Mối liên hệ giữa consumer version và branch được ghi nhận ở Broker.
- Broker biết nhánh chính của pacticipant, bằng cấu hình hoặc quy trình publish mà deployment hỗ trợ.
- Provider name trong Pact khớp provider đang được verify.
- Quy tắc selector và thông tin auth cho phép provider đọc những Pact cần thiết.

Nếu thiếu metadata nhánh hoặc cấu hình main branch, selector có thể không trả đúng Pact mong đợi. **Không nên mặc định “không có Pact để verify” là thành công.**

## 5. Sơ đồ chọn phiên bản ở ba consumer

Giả sử Pact Broker biết:

```text
order-service (main=main):
  o-100   branch main      -> Pact: price
  o-102   branch main      -> Pact: priceMinor
  o-103   branch feat/pay  -> Pact: payMethod

search-service (main=trunk):
  s-050   branch trunk     -> Pact: sku, name
  s-055   branch trunk     -> Pact: sku, name, available

recommendation-service (main=main):
  r-019   branch main      -> Pact: sku, category
  r-020   branch feat/rank -> Pact: rankingScore
```

Với selector `mainBranch: true` và provider `catalog-service`, kết quả dự kiến về mặt ý định là các Pact được công bố bởi:

- `order-service@o-102`;
- `search-service@s-055`;
- `recommendation-service@r-019`.

`order-service@o-103` và `recommendation-service@r-020` chưa được chọn vì đang trên feature branches, dù có thể được publish sau các bản main. Bản `o-100` không phải version mới nhất trên main.

```mermaid
flowchart TD
    B[("Pact Broker")]
    S["selector: mainBranch=true"]
    O["order o-102 / main"]
    T["search s-055 / trunk"]
    R["recommendation r-019 / main"]
    X["feature versions chưa chọn"]
    V["Verify catalog-service build c-205"]
    B --> S
    S --> O --> V
    S --> T --> V
    S --> R --> V
    B -.-> X
```

Đây là tình huống **minh họa**: tập kết quả thực tế phụ thuộc version và Pact metadata đã publish, consumer–provider relationships và hỗ trợ selector trong môi trường đang dùng.

## 6. Publish Pact có metadata branch đúng

Main-branch selection bắt đầu từ **phía consumer**, không phải từ annotation trong provider test.

Một workflow consumer dùng Pact JVM cần:

1. Chạy contract test bằng HTTP client hoặc message handler thật của consumer.
2. Tạo Pact file với đúng consumer/provider names.
3. Xác định consumer version của build, chẳng hạn commit SHA hoặc build ID bất biến.
4. Xác định branch nguồn của build, chẳng hạn `main`.
5. Publish Pact với cả version và branch vào Broker.
6. Bảo đảm Broker nhận diện đúng nhánh chính của pacticipant.

Ví dụ lệnh Pact Broker CLI ở bước consumer CI:

```bash
pact-broker publish ./build/pacts \
  --consumer-app-version o-102 \
  --branch main
```

Lệnh giả định CLI đã được cấu hình Broker URL và authentication. `./build/pacts` là thư mục Pact do consumer tests sinh ra; `o-102` là version ví dụ, không phải string phải copy nguyên xi trong hệ thống thật.

**Chỉ publish với `--branch main` không nhất thiết đồng nghĩa đã khai báo main branch của pacticipant đúng trong mọi cấu hình Broker.** Với triển khai yêu cầu đặt main-branch setting, hãy cấu hình nó qua UI/API/CLI tương ứng theo phiên bản. Một consumer có main branch `trunk` phải được nhận diện đúng, không đổi metadata thành `main` chỉ để làm provider selector trả dữ liệu.

### Trường hợp dễ gây lỗi: publish cùng version từ hai build khác nhau

Nếu hai artifact khác nhau cùng được publish dưới consumer version `latest`, Broker mất quan hệ tin cậy giữa Pact, code và branch. Provider có thể verify nội dung Pact không đại diện cho phiên bản consumer sắp deploy.

Hãy dùng version có thể truy xuất đến commit/build, và không tự động lấy branch name làm version.

### Consumer chưa publish Pact thì sao?

Provider selector không thể lấy một hợp đồng **chưa được tạo hoặc chưa publish**. Việc provider verification xanh không chứng minh tương thích với consumer chưa có Pact. Các nhóm cần có cơ chế onboarding consumer contracts và policy phát hiện những consumer bắt buộc nhưng còn thiếu.

## 7. Cấu hình Pact JVM provider JUnit Jupiter để chọn main branch

Với Java/Spring, Pact JVM provider verification thường chạy qua JUnit Jupiter. Ví dụ dưới đây minh họa mối liên hệ giữa selector và test class.

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;
import au.com.dius.pact.provider.junitsupport.loader.VersionSelector;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("catalog-service")
@PactBroker(
    consumerVersionSelectors = {
        @VersionSelector(mainBranch = "true")
    }
)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class CatalogProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product KB-42 exists")
    void productExists() {
        // Tạo fixture sản phẩm trong database test cô lập.
    }
}
```

Đây là cấu hình **minh họa cách diễn đạt selector trong Pact JVM JUnit 5**: chính xác tên package, thuộc tính annotation, kiểu giá trị, phiên bản tối thiểu hỗ trợ `mainBranch` và cách đặt Broker URL phải được đối chiếu với Pact JVM version của dự án. Một project hoàn chỉnh cần dependency Pact provider JUnit 5, Spring Boot Test, JUnit Platform, kết nối Broker và triển khai provider state/fixture thật.

Điểm cần nhận diện:

- `@Provider("catalog-service")` xác định provider cần xác minh; nó không chỉ nhánh.
- `@PactBroker` cho biết Pact được tải từ Broker, không phải từ folder cục bộ.
- `consumerVersionSelectors` quyết định tập phiên bản **consumer** được chọn.
- `@VersionSelector(mainBranch = "true")` biểu diễn ý định chọn main branch của consumer.
- `@SpringBootTest(RANDOM_PORT)` và `HttpTestTarget` gọi HTTP provider thực.
- `@State` chuẩn bị dữ liệu cho tương tác; nếu state chưa đúng, verification có thể fail dù selector chính xác.
- `context.verifyInteraction()` mới thực sự chạy kiểm tra tương tác; thiếu lời gọi này không tạo ra bằng chứng tương thích.

**Cần phân biệt ba nguồn lỗi:** sai tập Pact được chọn, sai trạng thái fixture, và sai behavior của provider. Không sửa matcher/contract để che lỗi cấu hình môi trường.

## 8. Khác biệt giữa annotation selector và JVM configuration

Tùy phiên bản Pact JVM, selector có thể được cung cấp qua annotation, configuration/API của verifier hoặc môi trường build. Các khả năng hỗ trợ không nhất thiết đồng nhất giữa JUnit 4, JUnit Jupiter, plugin Gradle, Pact CLI hoặc các ngôn ngữ khác.

Dù cách cấu hình nào, hãy bảo toàn **mô hình logic**:

```json
{
  "provider": "catalog-service",
  "consumerVersionSelectors": [
    { "mainBranch": true }
  ]
}
```

Đây là đối tượng **minh họa chính sách**, không phải endpoint REST đầy đủ. Trước khi triển khai, cần kiểm tra client và Broker đang dùng có hỗ trợ selector `mainBranch` và semantics nào.

Không nên mặc định rằng tất cả phiên bản Pact JVM đều hiểu annotation y hệt hoặc rằng một property được dùng trong tài liệu của ngôn ngữ khác tự động được hỗ trợ trong JVM.

### Tên provider và nhánh provider không thay selector consumer

Cấu hình kiểu:

```text
providerName = catalog-service
providerVersion = c-205
providerBranch = main
```

phục vụ xác định **bản build provider** đã được kiểm tra. Nó không thay `consumerVersionSelectors`. Khi nhà phát triển nói “provider build trên main nên chắc chắn đang verify Pact ở main”, đó là một kết luận **không có căn cứ** nếu selector consumer chưa được thiết lập đúng.

## 9. Xây dựng verification test với provider states ổn định

Mỗi Pact interaction từ các consumer cần provider chuẩn bị điều kiện thích hợp. Ví dụ `order-service` yêu cầu:

```http
GET /api/products/KB-42 HTTP/1.1
Accept: application/json
```

Provider state:

```text
product KB-42 exists
```

Response Pact kỳ vọng có thể gồm:

```json
{
  "sku": "KB-42",
  "priceMinor": 129000,
  "currency": "VND"
}
```

Trong provider test:

```java
@Autowired
ProductFixture fixture;

@State("product KB-42 exists")
void productExists() {
    fixture.resetOwnedTestData();
    fixture.saveProduct("KB-42", 129000L, "VND");
}
```

Các kiểu và phương thức của `ProductFixture` là fixture do dự án tự định nghĩa. Nó phải dùng DB/schema test cô lập, không được xóa dữ liệu production hoặc của job khác.

**Main-branch selector không tự chuẩn bị provider state.** Nếu một Pact từ nhánh chính có state mới `product KB-42 is unavailable`, provider phải hỗ trợ setup điều kiện này hoặc test sẽ báo lỗi state handler. Nếu consumer công bố một kỳ vọng mới mà provider chưa đáp ứng, đó có thể là quá trình thay đổi hợp đồng bình thường, không phải lý do để bỏ selector.

Đảm bảo các interaction có thể chạy độc lập, không dùng dữ liệu sót lại từ interaction trước, không phụ thuộc thứ tự kiểm thử. Với Spring Boot RANDOM_PORT, request HTTP thường chạy ở thread khác JUnit, nên fixture cần commit dữ liệu trước khi request được phát lại.

## 10. Vì sao không chỉ chọn tất cả Pact mới nhất bất kể branch?

Hãy tưởng tượng consumer đang thử nghiệm một thay đổi lớn:

```text
order-service:
  main@o-102
    GET /api/products -> priceMinor

  feature/discount@o-109
    GET /api/products -> priceMinor, discountRule
```

Nếu provider CI lấy “Pact được publish gần đây nhất” mà không xét branch, nó có thể chọn Pact `o-109` dù consumer chưa merge hoặc chưa quyết định phát hành feature này. Một provider build ổn định bị chặn bởi yêu cầu thử nghiệm chưa chính thức.

Main-branch selector giúp tạo một **đường chuẩn (baseline)** cho những hợp đồng từ luồng tích hợp chính của consumer.

Tuy nhiên điều này không có nghĩa phải bỏ qua mọi feature Pact:

- Consumer feature CI có thể cần được provider verify sớm để giảm thời gian phản hồi.
- Provider branch có thể chủ động verify Pact từ một nhánh consumer liên quan.
- WIP Pact có thể giúp nhận diện hợp đồng đang phát triển mà không làm provider pipeline ổn định bị chặn theo cách không cần thiết.
- Trước deploy, chính sách lựa chọn phải xem xét **các versions thực sự đang chạy** ở môi trường đích.

Vì thế, có thể dùng nhiều nhóm verification với mục đích khác nhau: **baseline trên main**, **phát triển sớm trên feature**, và **tương thích với deployed/released versions**.

## 11. Main branch không đại diện cho production

Đây là giới hạn quan trọng nhất của bài.

Giả sử lịch sử:

```text
order-service:
  o-101  branch=release/1.x  deployed=production
  o-102  branch=main         not deployed
  o-103  branch=feature/v2   not deployed

catalog-service:
  c-201  deployed=production
  c-202  candidate for deployment
```

Pact mới nhất trên main của order là `o-102`. Nhưng **production đang chạy `o-101`**, có thể dùng các field khác.

Nếu catalog `c-202` PASS Pact của `o-102` nhưng FAIL Pact của `o-101`, một provider build được xác minh **chỉ theo main** vẫn có nguy cơ phá production.

```mermaid
flowchart TD
    P["catalog-service c-202"]
    M["Pact order o-102 / main"]
    D["Pact order o-101 / production"]
    V1["PASS với main"]
    V2["FAIL với deployed consumer"]
    G{"Deploy c-202 vào production?"}
    P --> M --> V1 --> G
    P --> D --> V2 --> G
    G -->|"Không đủ tương thích"| X["Chặn và sửa breaking change"]
```

**Điểm thực hành:** main-branch selector là một phần của **provider feedback loop**, không phải bằng chứng duy nhất cho **release compatibility**.

## 12. Kết hợp main branch với deployedOrReleased selector

Một chiến lược thường hữu ích cho provider CI là lấy **hợp đồng mới nhất trên nhánh chính** *và* **hợp đồng của consumer versions đã triển khai hoặc phát hành**.

Ở mức selector logic:

```json
{
  "consumerVersionSelectors": [
    { "mainBranch": true },
    { "deployedOrReleased": true }
  ]
}
```

Các selector trong danh sách thường được dùng để lấy **hợp các phiên bản consumer** thỏa ít nhất một điều kiện, chứ không yêu cầu một version phải đồng thời là main và deployed. Khi nhiều selectors dẫn tới cùng Pact, Broker/verifier có cơ chế xử lý phiên bản/nội dung liên quan theo phiên bản công cụ; quan sát danh sách interactions thực tế thay vì suy đoán số test bằng phép cộng đơn giản.

Ví dụ:

| Consumer version | Main latest? | Deployed/released? | Có được xem xét khi dùng cả hai? |
|---|---|---|---|
| `o-102` | Có | Chưa | Có |
| `o-101` | Không | Có | Có |
| `o-103` | Không | Chưa | Chưa, trừ chính sách khác |

Lợi ích là provider biết cả **nhu cầu mới trong luồng phát triển chính** lẫn **nhu cầu còn đang được sử dụng ngoài thực tế**.

### Minh họa Pact JVM annotation

Một dạng cấu hình JUnit provider minh họa, khi phiên bản Pact JVM hỗ trợ:

```java
@PactBroker(
    consumerVersionSelectors = {
        @VersionSelector(mainBranch = "true"),
        @VersionSelector(deployedOrReleased = "true")
    }
)
```

Cần kiểm tra cú pháp chính xác của annotation, version và các tùy chọn Broker được cài đặt. Với sản phẩm sử dụng deployment environments, cần bảo đảm deployment records được ghi đúng; nếu không, `deployedOrReleased` không thể đại diện đầy đủ cho các consumer versions đang chạy.

### Khi nào chọn chỉ mainBranch?

- Một provider job chuyên phục vụ phản hồi sớm với consumer main branch.
- Một branch verification riêng, không phải release gate.
- Một môi trường mà tổ chức đã có kiểm tra deployed versions ở pipeline khác.

Ngay cả khi chính sách nội bộ chỉ cần main branch cho một job cụ thể, **không nên ghi rằng job đó chứng minh an toàn triển khai với tất cả consumer versions**.

## 13. Lựa chọn trên main và trên feature branch cần chiến lược khác nhau

Provider CI thường có ít nhất hai loại build:

**Build provider trên nhánh main:**

- Verify các Pact thuộc main branches của consumers.
- Verify những Pact đang được deployed/released nếu chính sách yêu cầu.
- Publish verification results với provider version bất biến.
- Dùng Broker để theo dõi thay đổi trong luồng tích hợp chính.

**Build provider trên feature branch:**

- Có thể chạy cùng baseline để phát hiện regression.
- Có thể chọn thêm Pact của consumer feature branch liên quan, nếu có nhu cầu phối hợp triển khai.
- Không tự động coi Pact từ mọi feature branch là release requirement.
- Nên tách provider version/branch metadata để tránh nhầm với bản build main.

Ví dụ `order-service` và `catalog-service` cùng phát triển thay đổi `priceMinor`:

```text
order-service feature/new-price:
  Pact mới cần priceMinor

catalog-service feature/new-price:
  Implementation mới trả priceMinor
```

Một quy trình hợp tác có thể cho provider branch kiểm tra Pact từ consumer feature branch cùng tên (hoặc qua mapping rõ ràng). Điều này giúp phát hiện lỗi sớm **trước khi merge**. Nhưng main-branch selector đơn thuần sẽ chưa chọn Pact feature đó, nên muốn kiểm thử chéo phải cấu hình rõ.

Tên các branch trùng nhau không tự đảm bảo hai repository có cùng tiến độ hoặc cùng ý nghĩa. Cần quy ước phối hợp và cấu hình selector có chủ đích.

## 14. Pending Pact và WIP Pact: không diễn giải nhầm kết quả

Khi consumer publish Pact mới trên main trước khi provider kịp hỗ trợ, việc provider verification FAIL là điều có thể xảy ra trong một quy trình consumer-driven.

Pact Broker có những cơ chế như **pending Pact** và **work-in-progress (WIP) Pacts** để hỗ trợ lộ trình phát triển này.

**Pending Pacts** giúp xác định liệu một verification thất bại đối với Pact mới có phải làm provider pipeline thất bại ngay hay không, tùy chính sách/lịch sử xác minh mà Broker hỗ trợ.

**WIP Pacts** giúp đưa một số Pact mới từ các nhánh cần theo dõi vào tập xác minh ngoài selectors chính, theo quy tắc được cấu hình.

Hai cơ chế này **không biến một mismatch thành PASS**. Một Pact bị mismatch vẫn chưa được provider đáp ứng, dù provider build có thể được phép tiếp tục theo pending policy.

Ví dụ:

| Tình huống | Provider pipeline | Verification result thực |
|---|---|---|
| Pact main cũ đã được hỗ trợ | Xanh | PASS |
| Pact main mới chưa được hỗ trợ, pending phù hợp | Có thể xanh | FAIL cho Pact mới |
| Pact mới được provider hỗ trợ và verify | Xanh | PASS |
| Không có Pact được tải do sai selector | Có thể xanh nếu thiếu guardrail | **Chưa có bằng chứng** |

Không dùng màu xanh của pipeline thay cho `can-i-deploy`. Release gate phải đánh giá đúng version của ứng dụng và environment mục tiêu.

Các trường cấu hình pending, WIP và cách phối hợp provider branch phụ thuộc Pact JVM/Broker version. Hãy chốt chúng cùng version của công cụ và ghi rõ chính sách CI.

## 15. Cấu hình Broker và publishing trong Gradle

Chọn Pact là **một phần** của provider verification. Để Broker sử dụng kết quả về sau, provider CI còn cần publish result gắn với **provider version** đúng.

Với các phiên bản Pact JVM provider 4.x thông dụng, các system properties thường gặp:

```properties
pactbroker.url=https://broker.example.internal
pactbroker.auth.token=<token-do-CI-cap>
pact.provider.version=c-205
pact.verifier.publishResults=true
```

Các giá trị trên chỉ minh họa; token không bao giờ được đưa vào repository. Cần đối chiếu property names và cơ chế authentication với bản Pact JVM đang sử dụng.

Một cách chuyển biến CI vào JVM chạy JUnit provider test bằng Gradle Groovy DSL:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()

    def brokerUrl = System.getenv('PACT_BROKER_URL')
    def brokerToken = System.getenv('PACT_BROKER_TOKEN')
    def providerVersion = System.getenv('PROVIDER_VERSION')
    def isCi = System.getenv('CI') == 'true'

    if (brokerUrl) {
        systemProperty 'pactbroker.url', brokerUrl
    }
    if (brokerToken) {
        systemProperty 'pactbroker.auth.token', brokerToken
    }
    if (providerVersion) {
        systemProperty 'pact.provider.version', providerVersion
    }

    def publish = isCi && brokerUrl && brokerToken && providerVersion
    systemProperty 'pact.verifier.publishResults', publish.toString()
}
```

Đây là đoạn cấu hình minh họa. Một pipeline thực tế nên **fail sớm** nếu chạy provider release verification mà thiếu Broker credentials hoặc provider version bắt buộc, thay vì im lặng bỏ qua publish.

Provider version không phải branch:

```text
PROVIDER_VERSION=c-205
PROVIDER_BRANCH=main
```

Version cần ánh xạ tới build/artifact đã kiểm tra. Branch là metadata riêng, có thể được cung cấp cho verifier hoặc Broker bằng cách mà công cụ/version tương ứng hỗ trợ. Không sử dụng `main` hoặc `latest` làm version của mọi build.

### Vì sao phải cấu hình systemProperty ở task Test?

Gradle có thể chạy test trong JVM worker khác với JVM launcher. Truyền `-D...` vào lệnh Gradle không luôn bảo đảm Pact verifier nhận được các properties như mong muốn. `systemProperty` trên task `Test` giúp khai báo rõ thông tin cấp cho JVM chạy JUnit.

### Tách credential của consumer và provider

Consumer CI cần publish Pact. Provider CI cần đọc Pact và publish verification result. Release CI cần truy vấn compatibility và ghi deployment. Đây là những hành động khác nhau; cần phân quyền và quản lý secrets theo khả năng Broker/hạ tầng thực tế, không dùng một admin token dùng chung cho mọi job.

## 16. Quan sát Pact đã được chọn thực sự

Không nên kiểm chứng một cấu hình selector chỉ bằng việc code có chứa `mainBranch = "true"`. Cần xác nhận **Broker đã trả về những Pact nào và verifier đã chạy những interactions nào**.

Một bảng quan sát hữu ích sau mỗi provider build:

| Thông tin | Ví dụ | Tại sao cần? |
|---|---|---|
| Provider version | `c-205` | Biết build nào được verify |
| Selector policy | `mainBranch + deployedOrReleased` | Giải thích vì sao Pact được chọn |
| Consumer | `order-service` | Biết bên phụ thuộc |
| Consumer version | `o-102` | Biết build consumer liên quan |
| Branch | `main` | Biết nguồn phát triển |
| Pact content | Có `priceMinor` | Biết kỳ vọng cụ thể |
| Number of interactions | 4 | Phát hiện trường hợp không chạy test |
| Verification result | PASS/FAIL | Biết tương thích hay mismatch |
| Result published? | Có/không | Biết Broker đã nhận bằng chứng chưa |

Nếu chọn main branch của ba consumer nhưng thực tế chỉ có Pact từ một consumer, cần kiểm tra các consumer còn lại có publish Pact, có main branch metadata và có khai báo đúng provider name hay không.

**Không có interaction được verify** là một tình huống cần phân biệt với “mọi interaction đã PASS”. Một test task có exit code 0 không tự chứng minh đã chạy đúng tập Pact cần thiết.

### Quan sát để debug, không phải sửa Pact để khớp code

Nếu Pact mới trên main yêu cầu field `priceMinor`, nhưng provider chỉ trả `price`, đây có thể là breaking change đúng nghĩa. Cần sửa behavior provider hoặc phối hợp thay đổi consumer; không được tự chỉnh JSON Pact trong provider repository để làm test xanh.

## 17. Trường hợp các selector trả về Pact trùng nội dung

Một consumer version mới trên main có thể công bố cùng Pact content với version cũ vẫn deployed. Khi dùng `mainBranch` và `deployedOrReleased`, hai selectors có thể dẫn đến cùng nội dung Pact.

Điều này **không có nghĩa hai hợp đồng khác nhau về hành vi**. Broker có thể quản lý sự trùng lặp theo nội dung và các quan hệ version, và provider verifier có cách áp dụng kết quả tương ứng.

Điểm cần đảm bảo là:

- Biết Pact content đã được kiểm tra.
- Biết những consumer versions nào sử dụng Pact content đó.
- Biết provider version nào đã PASS/FAIL.
- Không suy rằng “có hai selectors” bắt buộc phải thấy số test gấp đôi.
- Không bỏ một version deployed chỉ vì content tình cờ giống main; Broker cần metadata version/deployment chính xác cho release gate.

Nếu có một consumer version mới nhưng không đổi Pact, không cần phát minh field mới hoặc một file Pact giả khác để “đánh dấu version”. Cứ publish đúng Pact của consumer build đó.

## 18. Tình huống nâng cấp API theo chiến lược mở rộng trước

Giả sử:

- `order-service@o-101` đang production và cần `price`.
- `order-service@o-102` mới trên main cần `priceMinor`.
- `catalog-service@c-201` đang production chỉ trả `price`.
- `catalog-service@c-202` dự kiến hỗ trợ cả hai field.

Provider verification có thể nhận:

```json
{
  "sku": "KB-42",
  "price": 129000,
  "priceMinor": 129000,
  "currency": "VND"
}
```

Nếu consumer cũ đọc `price` và consumer mới đọc `priceMinor`, provider `c-202` có thể phù hợp cả hai khi các Pact tương ứng cho phép extra fields và matching rules được đáp ứng.

Một ma trận minh họa:

| Provider version | Pact `order@o-101` (deployed) | Pact `order@o-102` (main) |
|---|---|---|
| `c-201` | PASS | FAIL |
| `c-202` | PASS | PASS |

```mermaid
flowchart TD
    A["Provider c-201 chỉ có price"]
    B["Provider c-202 có price và priceMinor"]
    C["Pact o-101: price"]
    D["Pact o-102: priceMinor"]
    E["c-202: PASS cả hai Pact"]
    F["Deploy c-202 trước"]
    G["Sau đó deploy order o-102"]
    A -->|"Fail với"| D
    B --> E
    C --> E
    D --> E
    E --> F --> G
```

Chính sách `mainBranch + deployedOrReleased` giúp provider nhận cả nhu cầu mới **và** nhu cầu đang sử dụng. Sau khi `c-202` được verify với những Pact cần thiết, release pipeline dùng `can-i-deploy` để kiểm tra tổ hợp versions thực sự triển khai.

Đây là cách tiếp cận **expand-and-migrate**: thêm field tương thích trước, chuyển consumer sau; chỉ gỡ field cũ khi không còn consumer nào cần nó theo chính sách hỗ trợ và dữ liệu triển khai.

## 19. can-i-deploy không thay thế contract selection, và ngược lại

**Contract selection** trả lời: “Provider verification sẽ kiểm tra những Pact nào trong build này?”

**`can-i-deploy`** trả lời: “Từ các Pact, verification results và deployment records đã có, phiên bản ứng dụng này có đủ bằng chứng tương thích để triển khai tới môi trường chỉ định không?”

Ví dụ lệnh Pact Broker CLI:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-service \
  --version c-202 \
  --to-environment production
```

Lệnh minh họa giả định Broker hỗ trợ environments và CI đã cấu hình URL/token. Provider version phải đúng với build định triển khai, không lấy mặc định `latest`.

Sau deploy thành công:

```bash
pact-broker record-deployment \
  --pacticipant catalog-service \
  --version c-202 \
  --environment production
```

Ghi deployment giúp Broker biết phiên bản provider nào thực đang chạy ở production. Khi consumer chuẩn bị deploy, `can-i-deploy` của consumer có thể sử dụng dữ liệu đó để đánh giá với provider version đúng.

**Một provider PASS Pact main chưa chắc can-i-deploy production thành công** nếu provider chưa PASS Pact của consumer đang deployed. Ngược lại, một phiên bản có thể đủ tương thích với production hiện tại nhưng provider vẫn đang phát hiện Pact mới trên main mà chưa đáp ứng; điều này cần được xử lý theo release policy và lộ trình hỗ trợ.

## 20. Chọn Pact cho message contract cũng dựa trên quan hệ consumer/provider

Với HTTP, `order-service` gửi request đến `catalog-service` nên order là Pact consumer và catalog là Pact provider.

Với event `OrderPlaced`:

- `order-service` là **message producer**, và thường là **Pact provider** vì nó tạo message.
- `inventory-service` là **message consumer**, và là **Pact consumer** vì nó xử lý sự kiện.

Nếu `order-service` cần verify `OrderPlaced` mà inventory-service đã mô tả, main-branch selector sẽ lựa chọn Pact theo **main branch của inventory-service**, không phải main branch của order-service.

```mermaid
flowchart LR
    I["inventory-service main branch"] -->|"Publish Pact: OrderPlaced"| B[("Pact Broker")]
    O["order-service producer CI"] -->|"Select mainBranch"| B
    B -->|"Message Pact"| O
    O -->|"Verify produced message"| R["PASS / FAIL"]
```

Selector chỉ quyết định **nguồn kỳ vọng**, không quyết định cách provider tạo message. Provider verification cho message cần cơ chế message target/factory/serializer phù hợp, không mặc định dùng `HttpTestTarget`.

Các vấn đề như Kafka topic, partition key, delivery retry và idempotency thường cần integration tests bổ sung. Chọn Pact trên main không tự chứng minh transport messaging hoạt động đúng.

## 21. Phân biệt Pact với Spring Cloud Contract trong lựa chọn hợp đồng

Spring Cloud Contract cũng hỗ trợ Java/Spring contract testing, nhưng quy trình thường khác:

| Khía cạnh | Pact + Pact Broker | Spring Cloud Contract |
|---|---|---|
| Nguồn kỳ vọng | Consumer publish Pact | Contract DSL thường được provider quản lý |
| Chọn hợp đồng | Pact Broker consumer version selectors theo main/branch/deployment | Chọn contract files, phiên bản artifact/stub theo quy trình repository/build |
| Xác minh provider | Pact JVM JUnit Jupiter/target tương ứng | Sinh provider tests từ contract DSL |
| Consumer test | Pact mock server / message consumer test | Stub artifact/Stub Runner |
| Dữ liệu tương thích theo versions | Pact content + verification results + deployment records trong Broker | Versioned contracts/stubs và CI evidence do tổ chức quản lý |

Không thể áp dụng `mainBranch: true` của Pact Broker trực tiếp lên Spring Cloud Contract stub repository rồi mặc định có cùng semantics. Cần thiết kế cách chọn version của stub hoặc contract DSL theo tooling cụ thể.

Nếu dự án dùng cả hai, phải biết **nguồn hợp đồng nào là nguồn sự thật** cho từng ranh giới. Việc provider pass Spring Cloud Contract generated tests không tự tạo result PASS trên Pact Broker cho Pact của consumer.

## 22. Sai sót thường gặp khi chọn hợp đồng nhánh chính

| Triệu chứng | Nguyên nhân có thể | Cách chẩn đoán/xử lý |
|---|---|---|
| Không có Pact nào từ main được tải | Chưa publish branch hoặc Broker chưa biết main branch | Kiểm tra consumer version/branch metadata và cấu hình pacticipant |
| Chỉ lấy Pact của một consumer | Các consumer khác không publish hoặc provider name không khớp | Kiểm tra Pacticipant names và versions |
| Pact của feature branch xuất hiện ngoài dự kiến | Selector khác bổ sung (WIP/explicit branch) hoặc cấu hình sai | Kiểm tra toàn bộ selectors và policy pending/WIP |
| Provider pipeline xanh khi production vẫn có consumer cũ | Chỉ chọn main, bỏ `deployedOrReleased` | Bổ sung deployed/released selection hoặc release gate phù hợp |
| Pact có từ `main` nhưng consumer dùng `trunk` không được chọn | Selector `branch: main` bị dùng thay `mainBranch` | Sửa policy theo main branch thực của consumer |
| Pact cũ tiếp tục được verify | Consumer chưa publish Pact mới hoặc metadata branch/version sai | Kiểm tra consumer CI publish từ đúng build |
| JUnit báo 0 tests / 0 interactions | Test discovery, Pact source/selector hoặc tên provider sai | Kiểm tra JUnit report, Pact Broker selection và log |
| Provider state “not found” | Pact mới có state chưa được implement | Cập nhật provider state handler, fixture cô lập |
| JUnit PASS nhưng Broker không có result | Chưa bật publish, auth/token lỗi, provider version thiếu | Kiểm tra publishing và readback Broker |
| Pending Pact làm pipeline xanh dù verification fail | Pending policy khác trạng thái matcher | Xem result từng Pact; không suy pipeline xanh = mọi Pact PASS |
| Release gate không nhận ra version đang chạy | Deployment records thiếu hoặc ghi sai | Ghi nhận deployment sau thành công |
| Consumer version bị ghi là `main` | Dùng branch làm version, mất identity build | Dùng version bất biến và branch metadata riêng |

### Phân loại lỗi trước khi thay đổi code

Đừng sửa API ngay khi provider verification báo lỗi mà chưa biết **lỗi xảy ra trước hay sau khi chọn Pact**:

1. **Lỗi selection:** Pact thiếu, không đúng consumer/branch hoặc selector sai.
2. **Lỗi setup:** Provider state, database, auth hoặc test target chưa đúng.
3. **Lỗi matching:** Response/message thực không đáp ứng Pact kỳ vọng.
4. **Lỗi publication:** Test chạy nhưng result không được publish đúng version.
5. **Lỗi release evidence:** Kết quả đã publish nhưng thiếu deployment/version records để `can-i-deploy` đánh giá.

Mỗi nhóm cần cách sửa khác nhau. Việc đổi selector để né một mismatch thật có thể làm CI xanh nhưng khiến bằng chứng tương thích thiếu hụt.

## 23. Một quy trình vận hành đầy đủ

### Bước A — Consumer publish hợp đồng nhánh chính

Mỗi consumer chạy contract tests khi merge lên nhánh chính và publish Pact với:

- Tên consumer/provider chính xác.
- Consumer version bất biến.
- Branch metadata chính xác.
- Pact body/matchers phản ánh code consumer thực sự sử dụng.

### Bước B — Broker nhận biết main branch

Đảm bảo Broker xác định được nhánh chính của từng consumer. Nếu `search-service` dùng `trunk`, không ép publish nhầm thành `main` chỉ vì provider configuration đang dùng `branch: main`.

### Bước C — Provider chọn main branch và tập đang được hỗ trợ

Ở provider CI, dùng `mainBranch` làm baseline. Khi muốn bảo vệ consumers deployed/released, bổ sung selector tương ứng hoặc đảm bảo một job/release gate khác đã kiểm tra chúng.

### Bước D — Verify implementation thật

Chạy Pact JVM provider verification qua HTTP hoặc message target phù hợp. Mỗi interaction có state riêng, dữ liệu test cô lập và test report rõ ràng. Không chỉ kiểm tra rằng task JUnit đã “chạy thành công”; phải có các interaction Pact dự kiến.

### Bước E — Publish verification result

Gắn result với đúng provider version/artifact. Phân biệt PASS, FAIL và UNKNOWN; nếu pending/WIP được bật, không nhầm màu xanh job với trạng thái PASS của từng Pact.

### Bước F — Can-i-deploy trước triển khai

Release pipeline hỏi Broker cho đúng pacticipant, version và environment. Khi thiếu bằng chứng, xử lý theo chính sách phát hành, không suy ra tương thích.

### Bước G — Ghi nhận deployment

Sau khi đúng artifact đã deploy thành công, record version đang chạy vào Broker; nếu rollback, cập nhật thông tin môi trường theo quy trình thích hợp.

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    participant R as Release CI
    C->>B: Publish Pact + consumer version + branch
    P->>B: Select consumer mainBranch (+ deployed/released)
    B-->>P: Pact của các consumer versions được chọn
    P->>P: Setup states, verify provider implementation
    P->>B: Publish PASS/FAIL + provider version
    R->>B: can-i-deploy(version, environment)
    B-->>R: Compatibility evidence/result
    R->>R: Deploy khi policy cho phép
    R->>B: Record successful deployment
```

## 24. Checklist trước khi đưa selector vào CI/CD

- [ ] Consumer tests thật sự tạo Pact từ code tiêu thụ API/message.
- [ ] Consumer CI publish Pact với version bất biến và branch metadata chính xác.
- [ ] Main branch của từng pacticipant đã được xác định trong Broker đúng theo chính sách.
- [ ] Provider name trong Pact khớp `@Provider` của test.
- [ ] Selector `mainBranch` được hỗ trợ bởi Pact JVM/Broker đang dùng.
- [ ] Không nhầm `mainBranch: true` với `branch: "main"` khi consumers dùng tên main branch khác nhau.
- [ ] Không nhầm nhánh consumer được chọn với nhánh provider đang chạy test.
- [ ] Chính sách có xem xét các consumer versions đang deployed/released.
- [ ] Nếu thêm selector WIP/feature, đã giải thích rõ tác động tới pipeline.
- [ ] Mỗi interaction có provider state ổn định và không phụ thuộc thứ tự.
- [ ] Provider verification chạy trên implementation thật, không trên mock giả không đại diện production.
- [ ] JUnit/verifier report cho thấy các Pact/interactions cần thiết thực sự được chạy.
- [ ] Result được publish dưới provider version đúng build.
- [ ] Pipeline phân biệt mismatch thật, pending mismatch và thiếu bằng chứng.
- [ ] `can-i-deploy` đánh giá đúng version và môi trường đích trước deployment.
- [ ] Deployment được record sau khi triển khai thành công.
- [ ] Token/credential Broker được cấp qua CI secret store và có quyền phù hợp.

## 25. Bài tập tình huống

### Tình huống A — Main branch của consumer tên `trunk`

`search-service` sử dụng nhánh chính `trunk`. Provider CI cấu hình selector `branch: "main"` và không tải Pact của search.

**Câu hỏi:** Có thể đổi mọi version của search thành branch `main` để chữa nhanh không?

**Phân tích:** Không nên ghi metadata sai. Cần cấu hình main branch của search trong Broker đúng là `trunk` và dùng selector `mainBranch: true` nếu công cụ hỗ trợ, hoặc lựa chọn explicit branch có chủ đích cho consumer tương ứng.

### Tình huống B — Main Pact đã PASS, bản production bị bỏ sót

`order@o-101` đang production và đọc `price`. `order@o-102` mới trên main chỉ đọc `priceMinor`. Provider `catalog@c-202` chỉ trả `priceMinor`; verify main Pact PASS.

**Câu hỏi:** Có thể deploy catalog c-202 an toàn không?

**Phân tích:** Chưa đủ bằng chứng. Consumer `o-101` đang production có thể bị phá vỡ. Cần xác minh Pact của các consumer versions deployed/released, hoặc dùng release gate dựa trên records và xử lý thiếu compatibility trước khi deploy.

### Tình huống C — Feature Pact được publish sau main Pact

`order@o-103` trên feature branch yêu cầu thêm `promotionCode`. Provider sử dụng `mainBranch: true` và chỉ verify Pact `o-102` từ main.

**Câu hỏi:** Có phải Broker đã chọn sai vì Pact o-103 mới hơn?

**Phân tích:** Không. Main-branch selection dựa trên **nhánh**, không chỉ thời điểm publish. Muốn provider thử Pact feature o-103 sớm, cần thêm selector/verification workflow cho feature hoặc WIP theo chính sách, không mặc định mọi Pact mới nhất đều thuộc main.

### Tình huống D — Consumer đã merge nhưng Pact không cập nhật

Code order trên main đổi cách đọc field, nhưng consumer CI không publish Pact mới vì job publish bị skip. Provider selector vẫn tải Pact cũ.

**Câu hỏi:** Vì sao provider test xanh không đủ?

**Phân tích:** Broker chưa có nhu cầu mới. Cần sửa consumer contract test/publish pipeline, bảo đảm Pact phản ánh code mới và version/branch đúng, rồi chạy lại provider verification trên tập Pact mới.

### Tình huống E — Provider pipeline xanh với 0 interaction

Provider JUnit task thành công, nhưng selector main branch không trả về Pact do metadata bị sai.

**Câu hỏi:** Có nên đánh dấu mọi consumer tương thích không?

**Phân tích:** Không. 0 interaction nghĩa là không có bằng chứng verification cho những hợp đồng cần kiểm tra. Cần kiểm tra tên provider, version/branch metadata, cấu hình Broker và số Pact được chọn; bổ sung guardrail phát hiện thiếu hợp đồng cần thiết.

### Tình huống F — Dùng cùng tên branch ở hai repository

`order-service` và `catalog-service` đều có branch `feature/new-price`. Developer nghĩ chỉ cần cấu hình provider branch là Pact sẽ tự chọn consumer feature Pact tương ứng.

**Câu hỏi:** Điều gì thiếu?

**Phân tích:** Thiếu **consumer version selector** mô tả nhánh consumer cần chọn. Provider branch metadata và consumer selection là hai cấu hình khác nhau, dù tên branch trùng nhau. Phải kiểm tra quan hệ được lựa chọn thực tế.

### Tình huống G — Pending mismatch nhưng release vẫn chuẩn bị diễn ra

Pact mới trên main yêu cầu `priceMinor`, provider chưa hỗ trợ. Pending policy cho phép provider pipeline xanh; verification thực tế FAIL.

**Câu hỏi:** Consumer phiên bản mới có được deploy không?

**Phân tích:** Không được suy ra an toàn từ màu xanh của provider pipeline. Cần chạy `can-i-deploy` cho consumer version và môi trường cụ thể; chỉ triển khai khi có bằng chứng phù hợp theo chính sách.

### Tình huống H — Một Pact được chọn từ cả main và deployed

`order@o-102` là latest trên main và cũng đang deployed. Hai selectors đều nhắm đến cùng version/Pact content.

**Câu hỏi:** Có bắt buộc verifier chạy gấp đôi interaction không?

**Phân tích:** Không nên giả định như vậy. Broker/verifier có thể hợp nhất các kết quả chọn trùng. Điều quan trọng là nội dung Pact được kiểm tra, result được gắn đúng provider version, và Broker có thông tin phiên bản/triển khai chính xác cho release gate.

## Kết luận

**Chọn hợp đồng trên nhánh chính** nghĩa là yêu cầu Pact Broker cung cấp những Pact thuộc phiên bản consumer trên nhánh phát triển chính của từng consumer, thay vì lấy ngẫu nhiên file mới nhất hoặc mọi hợp đồng từ feature branches. Selector `mainBranch: true` mô tả ý định đó và giúp provider CI luôn kiểm tra đường chuẩn được consumer công bố.

Nhưng **main branch không đồng nghĩa production**. Một pipeline đáng tin cậy phải hiểu nhánh chính của từng consumer, publish metadata chính xác, xác minh các Pact phù hợp với cả nhu cầu mới lẫn consumer versions đang deployed/released, công bố result theo provider version, rồi dùng `can-i-deploy` trước khi triển khai. Khi lựa chọn hợp đồng chính xác, provider verification trong Java/Spring mới tạo ra bằng chứng có ý nghĩa để phát hiện breaking change và bảo vệ các phiên bản dịch vụ triển khai độc lập.

