# Xác minh feature branch và tránh che khuất tương thích với nhánh chính

Trong kiểm thử hợp đồng (*contract testing*) bằng Pact, các nhóm thường phát triển consumer và provider trên **feature branch** để thử một thay đổi API trước khi merge. Pact Broker có thể giúp hai nhánh tương ứng tìm thấy hợp đồng của nhau, nhưng một rủi ro lớn xuất hiện khi pipeline chỉ xác minh **Pact của feature branch**: provider mới có thể đáp ứng giao diện mới nhưng đã vô tình phá vỡ những consumer còn dùng hợp đồng trên **nhánh chính (main)** hoặc đang chạy trong production.

Vì vậy, một feature branch verification PASS phải được hiểu đúng phạm vi. Nó có thể chứng minh **phiên bản provider trên nhánh tính năng phù hợp với kỳ vọng của phiên bản consumer trên nhánh tính năng**; nó **không tự chứng minh tương thích ngược** với phiên bản consumer trên main hoặc trong môi trường đã triển khai.

Bài thuộc chương **Chọn hợp đồng**, trong lộ trình thực hành Pact, Pact Broker và Spring Cloud Contract với Java/Spring. Trọng tâm là thiết kế bộ chọn phiên bản hợp đồng (*consumer version selectors*) sao cho hỗ trợ phát triển song song mà **không che khuất sự tương thích với nhánh chính**, nhận diện bằng chứng còn thiếu và đặt cổng tương thích đúng trong CI/CD.

## 1. Tình huống xuyên suốt: thay đổi trường response

Giả sử nền tảng đặt hàng có:

- `order-service`: consumer gọi API tồn kho trước khi xác nhận đơn.
- `inventory-service`: provider cung cấp `GET /api/stock/{sku}`.

Consumer đang chạy trên main và production yêu cầu:

```http
GET /api/stock/SKU-42 HTTP/1.1
Accept: application/json
```

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

Nhóm phát triển muốn đổi tên trường thành `remainingQuantity`. Trên nhánh `feature/stock-v2` của `order-service`, consumer đã sử dụng:

```json
{
  "sku": "SKU-42",
  "remainingQuantity": 5
}
```

Đồng thời, nhánh `feature/stock-v2` của `inventory-service` sửa DTO để chỉ trả:

```java
// Thay đổi có nguy cơ phá vỡ consumer cũ.
record StockResponse(String sku, int remainingQuantity) {}
```

Nếu provider feature branch chỉ xác minh Pact mới của consumer feature branch, test có thể PASS. Nhưng `order-service` trên main/production vẫn đọc `availableQuantity` và có thể bị lỗi khi provider đổi response.

Phương án chuyển đổi có tính tương thích hơn là provider tạm thời trả cả hai trường:

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5,
  "remainingQuantity": 5
}
```

Khi cả consumer cũ và mới đã được kiểm tra, các nhóm có thể triển khai theo thứ tự an toàn rồi lên kế hoạch loại bỏ trường cũ sau khi những phiên bản còn phụ thuộc vào nó ngừng được hỗ trợ.

**Bài toán chính không phải “làm cho feature Pact xanh”, mà là “feature Pact xanh mà các hợp đồng còn liên quan vẫn được tôn trọng”.**

## 2. Branch, participant version và môi trường: ba lớp thông tin khác nhau

Trong Pact Broker, cần phân biệt:

| Khái niệm | Ví dụ | Điều nó cho biết |
|---|---|---|
| Consumer participant | `order-service` | Dịch vụ công bố hợp đồng |
| Consumer version | `o-main-4f13` | Build/commit cụ thể tạo Pact |
| Consumer branch | `main` hoặc `feature/stock-v2` | Dòng phát triển của phiên bản consumer |
| Provider participant | `inventory-service` | Dịch vụ được xác minh |
| Provider version | `i-feature-b72a` | Build/commit cụ thể đang chạy verification |
| Provider branch | `feature/stock-v2` | Dòng phát triển của provider build |
| Environment | `staging`, `production` | Nơi các participant versions được ghi nhận triển khai/phát hành |
| Verification result | PASS hoặc FAIL theo nội dung Pact và provider version | Bằng chứng implementation đáp ứng một hợp đồng cụ thể |

**Branch không phải version.** `main` có nhiều commit theo thời gian. Một result PASS cho `inventory-service i-main-a100` không tự áp dụng cho `i-feature-b72a`, dù hai build cùng đi qua một hệ thống CI.

**Branch cũng không phải environment.** Consumer version mới nhất trên `main` có thể chưa triển khai production; phiên bản đang chạy production có thể cũ hơn. Để bảo vệ user thực tế, provider phải kiểm tra các hợp đồng của **consumer versions còn hoạt động**, không chỉ main mới nhất.

### Tên nhánh trùng nhau có ý nghĩa gì?

Ví dụ cả hai repository đều có nhánh `feature/stock-v2`. Bộ chọn *matching branch* giúp provider build trên nhánh này tìm Pact của consumer versions được ghi nhận dưới tên nhánh tương ứng, tùy cấu hình Pact Broker/JVM.

Tuy nhiên, trùng tên branch chỉ là **quy ước phối hợp**. Nó không đảm bảo các nhóm đã thống nhất lịch triển khai, không kéo thêm Pact main trừ khi cấu hình riêng, và không chứng minh phiên bản đang chạy ở production đã được hỗ trợ.

## 3. Chỉ chọn matching branch có thể tạo “false confidence” như thế nào?

Xem ma trận tương thích minh họa:

| Provider đang verify | Pact consumer được chọn | Kết quả | Kết luận đúng |
|---|---|---|---|
| `i-main-a100` | `o-main-4f13` cần `availableQuantity` | PASS | Provider main hiện đáp ứng Pact main |
| `i-feature-b72a` | `o-feature-e205` cần `remainingQuantity` | PASS | Provider feature đáp ứng consumer feature |
| `i-feature-b72a` | `o-main-4f13` cần `availableQuantity` | **FAIL** | Feature provider đã phá kỳ vọng của consumer main |
| `i-feature-b72a` | `o-prod-901c` cũng cần `availableQuantity` | **FAIL** | Không an toàn để thay provider đang phục vụ consumer production |

Nếu pipeline chạy **chỉ dòng thứ hai**, log xanh là thật nhưng chỉ trả lời một phần vấn đề. Thông tin về hai dòng FAIL bị **che khuất bởi chính cách chọn hợp đồng**, chứ không phải do Pact matcher kém chính xác.

```mermaid
flowchart TD
    PF[Provider feature build] --> S{Chọn Pact nào?}
    S -->|Chỉ matching branch| F[Consumer feature Pact]
    F --> FP[Feature PASS]
    FP --> R[Ngộ nhận: đã tương thích mọi consumer]
    S -->|Matching + main + deployed/released| A[Feature Pact + hợp đồng baseline]
    A --> V[Verify từng kỳ vọng]
    V --> OK[Feature capability được chứng minh]
    V --> BC[Backward compatibility được kiểm tra]
```

Điểm cần nhớ là **không có một matcher nào tự động bù cho việc không tải hợp đồng cần thiết**. Nếu Pact của consumer main không được chọn, verifier không thể phát hiện một trường response bị xóa mà consumer main vẫn cần.

## 4. Ba nhóm hợp đồng cần xem xét cho provider feature branch

Một chiến lược thông dụng là kết hợp các nhóm selector với **mục đích riêng biệt**:

| Nhóm | Nguồn Pact | Mục tiêu |
|---|---|---|
| **Matching feature branch** | Consumer versions trên nhánh khớp với nhánh provider | Phản hồi nhanh cho một thay đổi cùng phát triển |
| **Main branch** | Consumer versions phù hợp với nhánh chính của từng consumer | Kiểm tra feature provider không phá các kỳ vọng đã hợp nhất |
| **Deployed/released** | Consumer versions được Broker ghi nhận đang triển khai/phát hành | Bảo vệ những consumer còn thực sự hoạt động |

Cả ba nhóm có thể trùng nội dung Pact hoặc trùng version. Sự trùng lặp không phải lúc nào cũng tạo thêm interaction độc lập; hãy xem **danh tính consumer version và nội dung contract được bao phủ**, thay vì chỉ đếm số tệp Pact.

### 4.1. Matching branch — kiểm tra thay đổi đang phối hợp

Nếu `order-service` và `inventory-service` cùng xây thay đổi trên `feature/stock-v2`, việc lấy Pact theo matching branch giúp provider nhận kỳ vọng mới mà không cần merge consumer vào main.

Ưu điểm: phát hiện sớm sai tên trường, status, kiểu dữ liệu và response format trong nhánh tính năng.

Giới hạn: nếu pipeline chỉ chọn nhánh này, những consumer không tham gia thay đổi có thể bị bỏ sót.

### 4.2. Main branch — bảo vệ hợp đồng chuẩn đã hợp nhất

Pact của consumer trên main phản ánh kỳ vọng mà nhóm consumer coi là đường phát triển chính. Provider feature branch nên tiếp tục verify các Pact này khi mục tiêu là một thay đổi tương thích.

Tuy nhiên, main **không đồng nghĩa production**. Consumer mới trên main có thể chưa deploy; ngược lại consumer đang ở production có thể từ một commit cũ. Vì vậy cần bổ sung nhóm thứ ba.

### 4.3. Deployed/released — bảo vệ người dùng đang sử dụng

Selector theo deployed/released versions giúp đưa các consumer còn được sử dụng vào phạm vi verification. Trong hệ thống có client được phát hành chậm hoặc nhiều bản cùng tồn tại, đây là rào chắn đặc biệt quan trọng.

Độ tin cậy của nhóm này phụ thuộc vào việc pipeline **ghi nhận deployment/release thực tế** lên Broker. Nếu metadata môi trường sai hoặc đã cũ, việc chọn Pact cũng có thể sai.

### 4.4. Chọn main và deployed/released không loại bỏ việc phân tích breaking change

Một provider chủ đích giới thiệu API `/v2` song song `/v1` có thể bảo vệ cả hai. Nếu muốn xóa `/v1`, nhóm cần kế hoạch nâng cấp consumer, bằng chứng rằng phiên bản phụ thuộc API cũ đã ngừng hoạt động và quyết định phát hành có kiểm soát.

Không nên chữa bài test FAIL bằng cách xóa Pact cũ khỏi bộ selector khi consumer cũ vẫn còn được hỗ trợ.

## 5. Mô tả chính sách chọn Pact trước khi viết cấu hình

Hãy định nghĩa chính sách một cách dễ kiểm tra:

```yaml
# PSEUDOCODE — diễn đạt mục tiêu, KHÔNG phải config Pact JVM chạy trực tiếp.
provider: inventory-service
provider_branch: feature/stock-v2

consumer_version_selectors:
  - matching_branch: true
  - main_branch: true
  - deployed_or_released: true

verification_policy:
  require_expected_consumers: [order-service, catalog-service]
  inspect_each_interaction_result: true
  publish_with_immutable_provider_version: true
```

Tư duy:

1. **Matching**: kiểm tra API mới có đúng như consumer feature mong đợi không.
2. **Main**: giữ tương thích với giao diện đã được phát triển và hợp nhất.
3. **Deployed/released**: giữ tương thích với các consumer đang vận hành.
4. **Expected consumers**: tránh false green khi selector tải 0 Pact hoặc thiếu cả một consumer.
5. **Provider version bất biến**: bảo đảm kết quả PASS/FAIL gắn với artifact cụ thể.

`matching_branch`, `main_branch`, `deployed_or_released` trong ví dụ là tên mô tả theo dạng snake_case để dễ đọc; **không được sao chép nguyên khối này vào annotation**. Cú pháp và các thuộc tính của `@VersionSelector`, Pact Broker selectors và cách truyền branch phụ thuộc phiên bản Pact JVM/Pact Broker mà dự án đang dùng.

Cấu hình ở thực tế có thể tổ chức trong Java annotation, system properties hoặc test runner/CI. Điều quan trọng là **test log hoặc báo cáo chứng minh selector thực sự lấy đúng những hợp đồng mà chính sách yêu cầu**.

## 6. Đặt @PactBroker và JUnit 5 vào provider feature verification

Ví dụ provider Spring Boot có thể dùng Pact JVM với JUnit 5 và HTTP server thật:

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderBranchVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 has available stock")
    void stockAvailable() {
        // Chuẩn bị fixture bằng helper/repository của ứng dụng.
        // Bảo đảm dữ liệu đã commit trước khi HTTP request được gửi.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifySelectedInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là **khung lớp test**; để chạy cần dependency Pact JUnit 5, cấu hình Broker URL/token, selectors, provider state fixture và Spring Boot application thực. Đoạn code cố ý **không giả định** một dạng API selector duy nhất cho mọi phiên bản Pact JVM.

### Mỗi thành phần có nhiệm vụ riêng

- `@Provider("inventory-service")` xác định tên provider participant, không phải tên branch.
- `@PactBroker` chọn nguồn hợp đồng; selectors quy định các **consumer versions được tải**.
- `@SpringBootTest(RANDOM_PORT)` khởi động provider Java/Spring qua HTTP thật.
- `@LocalServerPort` và `HttpTestTarget` xác định đích HTTP cho Pact verifier.
- `@State` đặt provider vào tiền điều kiện của interaction; fixture phải được cô lập.
- `@TestTemplate` cùng `PactVerificationInvocationContextProvider` tạo các lượt verification.
- `PactVerificationContext.verifyInteraction()` yêu cầu gửi request theo Pact và so response thực tế.

Một lớp test đúng annotation nhưng **không tạo invocation** chưa chứng minh tương thích. Phải quan sát các Pact/consumer versions đã được nạp và các interaction thực sự được chạy.

## 7. Branch name được truyền vào Broker như thế nào?

Matching branch hoạt động dựa trên **branch metadata của participant version**, không dựa vào tên nhánh Git mà Broker tự dò từ repository.

Ví dụ:

```text
Consumer CI:
  participant = order-service
  version = o-feature-e205
  branch = feature/stock-v2
  publish Pact = PASS

Provider CI:
  participant = inventory-service
  version = i-feature-b72a
  branch = feature/stock-v2
  verify selected Pacts
  publish verification results
```

Các tên `o-feature-e205` và `i-feature-b72a` là ví dụ cho **version riêng biệt**. Tên branch giống nhau chỉ giúp selector liên hệ dòng phát triển khi chính sách phù hợp.

### Những điều kiện cần kiểm tra

1. Consumer CI **publish Pact** và gắn branch metadata với đúng consumer version.
2. Provider CI xác định đúng branch đang build và truyền metadata/cấu hình cần thiết để matcher chọn nhánh phù hợp.
3. Nếu các repository không dùng cùng tên nhánh, matching branch có thể không lấy được Pact mới; cần chủ động chọn phiên bản/branch tương ứng hoặc thống nhất quy ước.
4. Nếu consumer feature branch chưa publish Pact, provider không thể chọn hợp đồng không tồn tại.
5. Nếu feature branch đã merge, phiên bản consumer mới được build trên main cần publish Pact/main metadata phù hợp; không nên “tái sử dụng” một kết quả verification của version cũ như thể nó áp dụng cho build mới.

**Không gán `branch=production` để biểu diễn deployment.** Production là environment. Việc phiên bản nào thực sự đang chạy ở đó phải được ghi nhận qua deployment/release records.

## 8. Mô hình hai cổng verification: feature và baseline

Một cách tổ chức dễ quan sát là phân chia hai **nhóm bằng chứng** trong provider CI, dù chúng có thể nằm trong một job hoặc nhiều job.

### Cổng A — Khả năng phối hợp của feature

Mục tiêu: provider feature branch đáp ứng Pact mà consumer feature branch vừa công bố.

Ví dụ: `i-feature-b72a` đáp ứng `o-feature-e205` bằng `remainingQuantity`.

Nếu thất bại, hai đội chỉnh consumer expectation, provider implementation, matcher hoặc provider state. Đây là phản hồi nhanh cho nhánh tính năng.

### Cổng B — Không phá vỡ baseline

Mục tiêu: cùng phiên bản `i-feature-b72a` phải đáp ứng Pact của consumer trên main **và các phiên bản consumer deployed/released còn liên quan**.

Ví dụ: `i-feature-b72a` tiếp tục trả `availableQuantity` cho `o-main-4f13` và `o-prod-901c`.

Nếu thất bại, feature chưa an toàn để merge/deploy thay thế provider mà các consumer cũ vẫn sử dụng. Cần giải pháp tương thích ngược hoặc kế hoạch phối hợp nâng cấp.

### Vì sao nên tách tên và báo cáo của hai cổng?

Nếu toàn bộ interaction bị gom dưới một dòng “Pact tests passed”, người xem khó biết PASS đang áp dụng cho **feature** hay **baseline**. Nếu một số Pact là pending/WIP, test runner có thể trả exit code thành công dù tương tác mới chưa được provider hỗ trợ.

Báo cáo nên nêu rõ **consumer versions thuộc từng nhóm**, số interaction, kết quả thật và sự khác biệt giữa “PASS” với “pending mismatch được phép phản hồi mà chưa chặn build”.

```mermaid
flowchart LR
    P[Provider feature build] --> A[Feature Pact verification]
    P --> B[Baseline Pact verification]
    A --> AF{Feature interaction PASS?}
    B --> BF{Main + deployed/released PASS?}
    AF -->|Có| N[Nhánh phối hợp hoạt động]
    BF -->|Có| C[Không phá contract baseline đã kiểm tra]
    AF -->|Không| FA[Chỉnh thay đổi đang phối hợp]
    BF -->|Không| FB[Giữ API cũ hoặc phối hợp nâng cấp]
    N --> M[Đánh giá merge]
    C --> M
```

Nếu chỉ một trong hai cổng xanh, không thể kết luận cả hai mục tiêu đã đạt.

## 9. Pending và WIP Pacts: tránh hiểu nhầm trạng thái xanh

Các nhóm làm việc độc lập thường cần producer/provider được thông báo về Pact mới **trước khi** implementation hỗ trợ. Pact Broker và Pact verifier có cơ chế **pending pacts** và **WIP pacts** để giảm tình trạng feature consumer làm khóa provider CI.

### Pending Pact có ý nghĩa gì?

Một Pact mới có thể được xem là pending đối với provider theo cơ chế và cấu hình Broker. Nếu verification của Pact mới **FAIL**, chính sách pending có thể cho phép **job provider không thất bại tổng thể** dù kết quả verification chi tiết phản ánh mismatch.

Điểm phải nhớ:

- **FAIL vẫn là FAIL đối với tương tác/contract đang được xác minh.**
- Pending có thể ảnh hưởng việc verification failure có chặn provider build hay không, **không biến contract thành tương thích**.
- Consumer feature branch chưa thể xem một provider version là đã hỗ trợ Pact chỉ vì job provider xanh.
- Một Pact baseline đã được hỗ trợ rồi bị phá vỡ không nên được “ẩn” dưới cùng một cơ chế miễn trừ thiếu chủ đích.

### WIP Pact có ý nghĩa gì?

WIP Pacts giúp các hợp đồng mới được đưa vào quá trình verification để nhóm provider có phản hồi sớm, ngay cả khi chúng chưa thuộc nhóm selector chính theo chiến lược đang dùng. Việc chọn WIP chịu ảnh hưởng của cấu hình và mốc thời gian/chính sách phiên bản.

WIP **không thay thế** bộ selector baseline. Nếu chỉ có WIP mà không chọn deployed/released, provider vẫn có thể bỏ sót một consumer cũ đang hoạt động.

### Cách đọc bảng kết quả

| Pact được kiểm tra | Kết quả tương tác | Trạng thái job có thể thấy | Kết luận |
|---|---|---|---|
| Feature Pact mới, pending | FAIL | Có thể vẫn xanh | Provider chưa đáp ứng feature contract |
| Feature Pact mới | PASS | Xanh | Nhánh feature có bằng chứng tương thích cho tổ hợp đã verify |
| Main Pact đã được hỗ trợ | FAIL | Thường làm job thất bại theo chính sách | Feature provider gây regression cần sửa |
| Production consumer Pact | FAIL | Không nên xem là an toàn triển khai | Provider phá khả năng tương thích với consumer đang chạy |
| Không có interaction vì selector sai | Không có PASS/FAIL thực | Có thể hiển thị xanh tùy runner | **Thiếu bằng chứng**, phải kiểm tra nguồn/selector |

Cần xem từng verification result trên Broker và log test; **exit code thành công không đồng nghĩa mọi Pact đã PASS**.

## 10. Ví dụ lỗi regression do tên trường bị đổi

Giả sử controller Spring Boot ban đầu trả:

```java
record StockResponse(
    String sku,
    int availableQuantity
) {}
```

Nhánh feature đổi thành:

```java
record StockResponse(
    String sku,
    int remainingQuantity
) {}
```

Cặp thay đổi này có thể là một breaking change vì trường JSON mà main consumer dùng đã biến mất.

### Cách xác minh cho từng hợp đồng

**Feature Pact:** yêu cầu `remainingQuantity`. Provider feature trả trường này; kết quả PASS.

**Main Pact:** yêu cầu `availableQuantity`. Provider feature không còn trả trường này; result FAIL.

**Deployed/released Pact:** một consumer production cũng đọc `availableQuantity`; result FAIL.

Nếu test chỉ chọn feature Pact, hai result FAIL không có cơ hội xuất hiện.

### Cách sửa theo hướng cộng thêm trước, xóa sau

Có thể giữ cả hai field trong giai đoạn chuyển tiếp:

```java
record StockResponse(
    String sku,
    int availableQuantity,
    int remainingQuantity
) {}
```

Với một API thực tế, cần tránh để hai số lượng được tính từ hai nguồn khác nhau; controller/service nên suy ra cùng một giá trị nghiệp vụ. Hợp đồng phản ánh **khả năng tiêu thụ JSON**, còn tính chính xác số lượng tồn kho vẫn cần business/integration tests.

Nếu API công khai hỗ trợ field bổ sung, Pact response matching thường cho phép các trường response thêm mà consumer cũ không sử dụng, tùy vị trí và matcher. Tuy nhiên, không được suy ra rằng xóa trường bắt buộc cũng tương thích.

### Khi nào được xóa trường cũ?

Chỉ khi các consumer còn dùng trường đó đã được nâng cấp hoặc có kế hoạch chuyển đổi rõ ràng, và Broker/deployment records cho thấy các versions cần hỗ trợ không còn phụ thuộc vào field cũ. Đây là thay đổi trong **vòng đời triển khai**, không thể suy từ việc feature branch Pact PASS.

## 11. Main branch mới nhất vẫn có thể khác production

Một cách “phòng regression” thường được đề xuất là chọn `mainBranch = true`. Nó hữu ích, nhưng chưa đủ để đảm bảo không phá production.

Giả sử:

| Consumer version | Branch | Nơi đang chạy | Contract cần |
|---|---|---|---|
| `o-prod-901c` | `main` khi build | Production | `availableQuantity` |
| `o-main-4f13` | `main` | Staging | `availableQuantity`, `warehouseCode` |
| `o-feature-e205` | `feature/stock-v2` | Chưa deploy | `remainingQuantity` |

Một provider feature branch có thể đáp ứng Pact main mới nhưng lại bỏ một hành vi mà consumer production cũ vẫn phụ thuộc. Nếu record production tồn tại và có ý nghĩa, selector **deployed/released** sẽ bổ sung các phiên bản cần thiết.

Cách phòng tránh là **không đánh đồng “nhánh chính” với “tập phiên bản đang được dùng”**.

Điều ngược lại cũng quan trọng: đôi khi provider feature chỉ kiểm tra consumer production mà không kiểm tra Pact main, dẫn đến merge vào main làm consumer mới chưa deploy bị phá vỡ. Hai nguồn hợp đồng bảo vệ hai rủi ro khác nhau.

## 12. can-i-deploy: tương thích để triển khai không chỉ là green test

Sau khi provider feature branch đã được verify và công bố kết quả dưới một provider version bất biến, pipeline có thể dùng `can-i-deploy` của Pact Broker để đánh giá một môi trường cụ thể.

Ví dụ chuẩn bị phát hành `inventory-service i-feature-b72a` lên staging:

```bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version i-feature-b72a \
  --to-environment staging
```

Đây là ví dụ cú pháp Pact Broker CLI; cần cấu hình Broker URL/token tương ứng. Lệnh **không tự chạy lại JUnit verification**, mà truy vấn bằng chứng mà Broker đã lưu cùng những bản ghi version/môi trường có liên quan.

### Ba kết quả cần phân biệt

1. **Tương thích có bằng chứng:** những Pact/versions liên quan có verification results phù hợp theo Matrix; cổng contract có thể cho phép tiến tới triển khai.
2. **Không tương thích có bằng chứng:** ít nhất một kết quả verification cho tổ hợp cần thiết cho thấy breaking change; cần sửa.
3. **Thiếu bằng chứng:** version provider chưa verify một Pact quan trọng, publish result sai version hoặc môi trường chưa có thông tin đáng tin; không được suy thành PASS.

`can-i-deploy` dựa vào **participant versions và môi trường đích**, không chỉ xem branch `feature/stock-v2` có xanh hay không. Nếu candidate chưa được triển khai, nó cũng không tự phát sinh deployment record chỉ vì `can-i-deploy` thành công.

Sau khi thực sự triển khai:

```bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version i-feature-b72a \
  --environment staging
```

Thao tác này **ghi nhận deployment**, không triển khai dịch vụ. Trong dự án dùng phiên bản release thay vì service deployment, cơ chế record-release có thể phù hợp hơn.

### Vì sao phải dùng cùng một provider version xuyên suốt?

Nếu provider feature branch CI verify commit `i-feature-b72a` nhưng công bố result là `latest` và lại deploy artifact `i-feature-c331`, Broker không có cơ sở chắc chắn để kết luận build thực tế được triển khai đã được verify.

Version tốt nên ánh xạ ổn định tới commit SHA/build artifact ID. Dùng cùng danh tính qua **build → provider verification → publish result → can-i-deploy → deploy → record deployment**.

## 13. Ví dụ CI/CD với hai tuyến kiểm soát

Có thể tổ chức các job cho một nhánh tính năng:

```mermaid
flowchart TD
    C[Commit provider feature] --> UT[Unit + business tests]
    UT --> V1[Verify feature Pact]
    UT --> V2[Verify main + deployed/released Pacts]
    V1 --> A{Feature PASS?}
    V2 --> B{Baseline PASS?}
    A -->|Không| F[Phối hợp sửa feature]
    B -->|Không| R[Sửa regression / duy trì tương thích ngược]
    A -->|Có| P[Publish verification results đúng version]
    B -->|Có| P
    P --> G[can-i-deploy theo staging]
    G --> H{Đủ bằng chứng?}
    H -->|Không| M[Kiểm tra Matrix / missing Pact]
    H -->|Có| D[Deploy]
    D --> E[Record deployment]
```

Sơ đồ thể hiện điều kiện lý tưởng để **cho phép deploy**. Trên thực tế, các verification FAIL, kể cả pending, vẫn nên được công bố nếu quy trình hỗ trợ để nhóm nhìn thấy kết quả. Cách xử lý trạng thái tổng thể tùy chính sách pending/WIP của tổ chức.

### Consumer feature CI

- Chạy consumer contract tests trên code client thật.
- Tạo Pact của `order-service` cho provider `inventory-service`.
- Publish Pact cùng **consumer version bất biến** và **branch `feature/stock-v2`**.
- Nếu consumer feature chưa được triển khai, đừng tạo record environment giả chỉ vì muốn provider chọn được Pact.

### Provider feature CI

- Xây artifact provider với version bất biến.
- Cấu hình Broker selectors: matching branch **và** main branch **và** deployed/released.
- Verify từng interaction trên provider implementation và provider states có thể tái lập.
- Kiểm tra danh sách consumer versions được chọn; cảnh báo khi thiếu contract dự kiến.
- Publish verification results dưới đúng provider version/branch.
- Đánh giá riêng kết quả feature và baseline, không xem pending failure là compatibility PASS.

### Merge gate

Trước khi merge provider feature vào main, cần xác nhận:

- Feature requirement được verify và có bằng chứng cho phiên bản đang được đề xuất.
- Các hợp đồng baseline được chọn đúng và không phát hiện breaking change ngoài kế hoạch.
- Nếu thay đổi có chủ đích là breaking, nhóm đã có chiến lược API versioning hoặc triển khai theo nhiều giai đoạn; không chỉ tắt bài test baseline.

### Deploy gate

Trước khi triển khai provider mới vào `staging`/`production`, chạy `can-i-deploy` cho **artifact cụ thể** và môi trường đích. Kết quả được đánh giá theo dữ liệu Matrix và versions thực tế ở môi trường, không chỉ theo nhánh Git.

## 14. Trường hợp consumer feature branch xuất hiện trước provider feature

Không phải lúc nào hai đội cũng commit cùng lúc. Một consumer có thể publish Pact mới trước khi provider bổ sung field.

Ví dụ:

1. `order-service` trên `feature/stock-v2` publish Pact cần `remainingQuantity`.
2. `inventory-service` trên `main` hiện chỉ trả `availableQuantity`.
3. Provider CI có thể thử Pact mới như một pending/WIP contract để nhận phản hồi.
4. Verification với Pact feature có thể FAIL (đúng theo tình trạng implementation).
5. Provider feature branch được tạo để thêm `remainingQuantity`, đồng thời giữ `availableQuantity`.
6. Provider feature verification PASS với Pact mới và vẫn PASS với baseline.
7. Consumer/provider lần lượt được merge và triển khai khi cổng tương thích cho phép.

Một Pact mới FAIL trong quá trình phát triển không phải lý do xóa hợp đồng hoặc bắt provider main lập tức đổi API theo cách phá consumer cũ. Pending/WIP giúp **phơi bày tương tác chưa được hỗ trợ**, còn merge/deploy gate quyết định **khi nào bắt buộc phải được hỗ trợ**.

### Cảnh báo: tác động của matching branch khi tên nhánh không khớp

Nếu consumer dùng `feature/order-stock` còn provider dùng `feat/inventory-v2`, một selector matching branch dựa vào tên nhánh sẽ không tự biết đây là cùng một tính năng. Cần thống nhất naming convention hoặc cấu hình rõ selector của consumer branch/version mong muốn.

Đừng “sửa” bằng cách đặt giả branch metadata không phản ánh nguồn build; điều đó gây khó truy nguyên sau này.

## 15. Trường hợp provider feature branch xuất hiện trước consumer feature

Provider có thể chuẩn bị thay đổi trước khi consumer publish Pact mới. Khi ấy matching branch selector có thể không lấy được Pact feature nào.

Điều này **không nhất thiết là lỗi** nếu feature chưa có consumer, nhưng không được suy ra “feature functionality đã được xác minh”.

Một cách xử lý:

- Vẫn verify Pact của main và deployed/released để bảo vệ backward compatibility.
- Ghi nhận rõ **chưa có Pact feature**; không đánh dấu feature contract PASS.
- Khi consumer publish Pact, chạy verification lại với đúng consumer version.
- Nếu tính năng phải được chứng minh trước merge, tạo điều kiện chặn merge khi Pact feature dự kiến chưa tồn tại hoặc chưa được verify.
- Dùng business/integration test bổ sung cho phần triển khai tính năng trước khi có consumer tương ứng, nhưng không thay thế bằng chứng consumer-driven contract sau đó.

**Không có Pact được chọn** là trạng thái cần báo cáo minh bạch, không phải bằng chứng “không có breaking change”.

## 16. Tránh bỏ sót Pact khi dùng nhiều consumer

Đôi khi provider phục vụ không chỉ một consumer phối hợp feature:

- `order-service` có Pact trên `feature/stock-v2`.
- `catalog-service` vẫn chỉ có main/production Pact.
- `report-service` ít phát hành, còn dùng một schema cũ đã ổn định.

Một selector **chỉ matching branch** có thể lấy Pact của `order-service` nhưng bỏ qua `catalog-service` và `report-service` hoàn toàn. Test feature vẫn xanh vì endpoint mà hai consumer kia cần chưa được kiểm tra.

Vì vậy, ngoài việc cấu hình selector, nên có **danh sách consumer dự kiến** hoặc chính sách inventory hợp đồng:

| Consumer | Feature Pact? | Main Pact? | Deployed/released Pact? | Cần bảo vệ? |
|---|---|---|---|---|
| `order-service` | Có | Có | Có | Có, cả feature và baseline |
| `catalog-service` | Không | Có | Có | Có, baseline |
| `report-service` | Không | Có thể cũ | Có | Có, bản vẫn được sử dụng |

Danh sách này không phải lý do giữ mọi phiên bản lịch sử mãi mãi. Nó giúp nhóm trả lời: **phiên bản nào còn trong chính sách hỗ trợ và lý do nào khiến một Pact được hoặc không được chọn**.

Nếu test runner báo `0` interaction hoặc số Pact thấp bất thường, phải kiểm tra bộ selector và metadata participant, thay vì chỉ nhìn màu xanh của job.

## 17. Tránh nhầm Pact mới nhất với Pact cần hỗ trợ

Một số cách chọn hợp đồng gây hiểu lầm:

| Chính sách | Sai lầm có thể tạo ra |
|---|---|
| Chỉ `latest` trên feature | Bỏ qua main và production consumer cũ |
| Chỉ `main` | Bỏ qua Pact feature mới đang cần kiểm chứng |
| Chỉ deployed/released | Bỏ qua hợp đồng mới chuẩn bị hợp nhất |
| Chỉ chọn theo tag `prod` tự quản lý | Tag có thể không phản ánh trạng thái deployment thực |
| Chỉ chọn một consumer | Bỏ qua các consumer khác cùng dùng provider |
| Chỉ đọc Pact file local | File có thể cũ hoặc không đúng version được công bố lên Broker |
| Chỉ đọc report `BUILD SUCCESSFUL` | Không biết có pending mismatch hoặc 0 interaction |
| Chỉ gọi `can-i-deploy` nhưng không cập nhật deployment records | Broker có thể đánh giá theo phiên bản môi trường cũ |

**Bộ selector tốt không nhất thiết lớn nhất, mà phải đúng tập consumer versions cần được hỗ trợ**. Đối với feature branch, việc cân bằng phản hồi sớm và bảo vệ baseline là mục tiêu chính.

## 18. Cô lập provider state để so sánh feature và main công bằng

Nếu main Pact và feature Pact kiểm tra cùng API dưới các provider states khác nhau, một lỗi fixture có thể làm kết quả khó diễn giải.

Ví dụ:

- Main interaction: `"SKU-42 has 5 available units"`.
- Feature interaction: `"SKU-42 supports new stock projection"`.
- Một state khác: `"SKU-42 is out of stock"`.

Các test có thể dùng cùng database test nhưng phải chuẩn bị dữ liệu xác định trước mỗi interaction, bảo đảm transaction commit nếu verifier gửi HTTP vào Spring server trên thread khác. Cần tách rõ lỗi state preparation với mismatch contract.

Những nguyên tắc hữu ích:

1. Đặt provider state theo điều kiện nghiệp vụ, không theo tên file Pact hoặc tên branch.
2. Chuẩn bị fixture độc lập, tránh kết quả phụ thuộc thứ tự interaction.
3. Nếu chạy song song, tách dữ liệu/namespace hoặc kiểm soát concurrency.
4. Không mock controller/serializer đang được xác minh nếu mục tiêu là HTTP boundary thực.
5. Giữ external dependencies không liên quan bằng fake/test container có kiểm soát.
6. Khi dùng transaction ở test thread, không mặc định request HTTP ở server thread nhìn thấy dữ liệu chưa commit.
7. Ghi rõ khác biệt test configuration nếu feature và main được verify ở các môi trường khác nhau.

Đặc biệt, **đừng đổi provider state để khiến main Pact PASS nhưng làm response không còn phản ánh use case của consumer cũ**. State là tiền điều kiện để request tái lập được; nó không phải cơ chế bỏ qua một thay đổi phá API.

## 19. Phân biệt Pact Broker verification với Spring Cloud Contract và test khác

Trong Java/Spring, Pact Broker quản lý các hợp đồng consumer-driven, participant versions, selectors và Matrix results. **Spring Cloud Contract** lại thường dùng DSL contract, generated tests và versioned stubs; cơ chế chọn artifact và repository có thể khác Pact Broker.

Tuy vậy, bài học áp dụng cho cả chiến lược tích hợp:

- Nhánh tính năng phải kiểm tra giao diện mới.
- Không làm mất kiểm tra tương thích ngược với consumer cũ.
- Version của artifact kiểm tra phải được xác định chính xác.
- Hợp đồng cần được lấy từ nguồn và version đáng tin.
- Kết quả test local phải được kết nối với bằng chứng dùng cho quyết định triển khai.
- Không để test stub/contract thay thế business tests hoặc integration tests của database/Kafka/gateway.

**Contract verification không phải E2E.** Nó có thể phát hiện provider xóa field mà consumer cần, nhưng không tự chứng minh business logic trừ tồn kho đúng, Kafka retry hoạt động hay network policy tại production phù hợp.

Do đó, ngoài Pact provider verification, nên có unit/business tests cho xử lý tồn kho, integration tests cho repository và transaction, Kafka/message contract tests nếu có giao tiếp bất đồng bộ và smoke/E2E tests cho hành trình nghiệp vụ trọng yếu.

## 20. Quy trình điều tra khi feature Pact PASS nhưng production vẫn có nguy cơ

Tình huống: `inventory-service` feature CI báo xanh, nhưng nhóm `order-service` phản ánh phiên bản production sẽ lỗi nếu provider thay field.

Một trình tự điều tra cụ thể:

1. **Xác định build:** provider artifact và immutable version nào đã verify?
2. **Xem selector:** job đang dùng matching branch, main branch, deployed/released hay chỉ một nhóm?
3. **Xem Pact được nạp:** có Pact của `order-service` main và version production không?
4. **Xem số interaction:** có thực sự verify các tương tác đang dùng `availableQuantity` không?
5. **Xem response thực tế:** provider feature còn trả trường cũ hay đã đổi hẳn sang trường mới?
6. **Xem kết quả chi tiết:** có pending/WIP mismatch bị che bởi trạng thái build xanh không?
7. **Xem publish:** verification results có gắn đúng provider version và Pact contents không?
8. **Xem Matrix/deployment:** Broker biết production đang chạy consumer version nào?
9. **Sửa:** trả thêm trường cũ, làm API versioning hoặc điều phối nâng cấp consumer với cổng tương thích cụ thể.
10. **Chạy lại:** verify feature, main và deployed/released Pact rồi gọi `can-i-deploy` cho môi trường mục tiêu.

Không sửa bằng cách bỏ nhóm main ra khỏi selector hoặc ép matcher response linh hoạt đến mức không cần trường consumer đang dùng. Làm vậy chỉ khiến thiếu bằng chứng hiển thị thành “không có lỗi”.

## 21. Bài tập thực hành: thiết kế cổng cho feature/stock-v2

Cho dữ liệu Broker giả định:

| Participant | Version | Branch | Environment | Pact yêu cầu |
|---|---|---|---|---|
| `order-service` | `o-prod-901c` | `main` | Production | `availableQuantity` |
| `order-service` | `o-main-4f13` | `main` | Staging | `availableQuantity` + `warehouseCode` |
| `order-service` | `o-feature-e205` | `feature/stock-v2` | Chưa deploy | `remainingQuantity` |
| `catalog-service` | `c-main-41d0` | `main` | Production | `availableQuantity` |
| `inventory-service` | `i-feature-b72a` | `feature/stock-v2` | Chưa deploy | Provider đang xét |

Provider mới chỉ trả `remainingQuantity` và `warehouseCode`, không trả `availableQuantity`.

### Câu hỏi 1: Chỉ matching branch PASS có đủ để merge và deploy không?

**Không.** Nó chỉ cho thấy provider đáp ứng Pact `o-feature-e205`. Các Pact production và main còn đòi `availableQuantity` và sẽ bị phá nếu trường cũ biến mất.

### Câu hỏi 2: Cần thêm tập hợp Pact nào?

Cần chọn Pact main và deployed/released theo chính sách hỗ trợ, tối thiểu để không bỏ sót `o-prod-901c`, `o-main-4f13` và `c-main-41d0`. Tập hợp thực tế có thể được rút gọn theo các Pact contents trùng nhau, nhưng phải giữ khả năng truy nguyên version liên quan.

### Câu hỏi 3: Có phải xóa tính năng mới để giữ backward compatibility?

**Không nhất thiết.** Provider có thể trả cả `availableQuantity` và `remainingQuantity`, hoặc bổ sung endpoint versioned, rồi kiểm tra consumer cũ và mới trước khi triển khai.

### Câu hỏi 4: Nếu Pact của `o-feature-e205` FAIL nhưng đang pending, provider CI xanh thì có được deploy `o-feature-e205` không?

Không suy ra như vậy. Pending chỉ cho phép phối hợp phát triển; khi consumer cần tính năng mới sắp deploy, phải có bằng chứng provider version đích đáp ứng Pact của nó.

### Câu hỏi 5: Sau khi thêm lại `availableQuantity` và tất cả interaction PASS, còn cần gì?

Publish results với đúng `i-feature-b72a`, bảo đảm Broker có dữ liệu phiên bản/môi trường đáng tin, chạy `can-i-deploy` cho môi trường muốn triển khai, và chỉ record deployment khi triển khai thực tế thành công.

## 22. Checklist trước khi merge một feature provider

| Câu hỏi | Dấu hiệu chấp nhận |
|---|---|
| Có Pact consumer feature được publish đúng version/branch không? | Broker xác định được Pact trên `feature/stock-v2` |
| Provider có chọn matching branch không? | Feature Pact được nạp và verify |
| Có chọn main branch không? | Hợp đồng chuẩn đã hợp nhất vẫn được kiểm tra |
| Có chọn deployed/released không? | Consumer versions còn hoạt động không bị bỏ sót |
| Có consumer nào hoàn toàn không được chọn không? | Đối chiếu danh sách consumer/interaction kỳ vọng |
| Có dùng đúng build provider để verify không? | Result gắn với provider version bất biến |
| Có mismatch bị pending/WIP che dưới build xanh không? | Xem PASS/FAIL chi tiết, không chỉ exit code |
| Provider state có tái lập được không? | Fixture cô lập, không phụ thuộc thứ tự và dữ liệu production |
| Main/production Pact có PASS thực sự không? | Không có regression ngoài kế hoạch |
| Bằng chứng đã lên Broker chưa? | Verification result publish thành công, đúng Pact và version |
| can-i-deploy có hỏi đúng environment không? | Dựa trên participant versions ở môi trường đích |
| Có kế hoạch rollout breaking change nếu cần không? | Giữ API cũ/phiên bản hóa/phối hợp nâng cấp có trình tự |
| Có kiểm thử ngoài phạm vi contract không? | Unit, business, integration, message và smoke/E2E phù hợp |

## 23. Tổng kết

**Xác minh feature branch** giúp nhóm consumer và provider cùng thử nghiệm giao diện mới sớm, nhưng **không được che khuất tương thích với nhánh chính và các phiên bản đang được dùng**. Bộ chọn *matching branch* trả lời “feature mới hoạt động cùng nhau chưa?”, còn *main branch* và *deployed/released* trả lời “thay đổi có phá những consumer phải tiếp tục hỗ trợ không?”.

Một quy trình Pact Broker đáng tin phải:

1. Công bố Pact với participant version và branch metadata chính xác.
2. Chọn **feature + main + deployed/released** theo chiến lược hỗ trợ phiên bản.
3. Chạy provider verification trên cùng artifact đang được đề xuất merge/deploy.
4. Đọc kết quả từng Pact, kể cả các mismatch pending/WIP, và tránh false green do thiếu interaction.
5. Publish verification result gắn với provider version bất biến.
6. Đánh giá `can-i-deploy` theo môi trường đích, sau đó ghi nhận triển khai thực tế.

Khi thực hiện được các bước này, feature branch vẫn là nơi thay đổi tự do và nhận phản hồi nhanh, trong khi nhánh chính cùng các consumer đang chạy được bảo vệ khỏi breaking changes ngoài ý muốn.
