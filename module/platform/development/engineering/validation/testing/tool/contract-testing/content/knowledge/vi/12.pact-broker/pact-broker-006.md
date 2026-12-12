# Lấy hợp đồng cần xác minh từ Broker

Trong hệ thống microservices Java/Spring, một provider như `inventory-service` có thể phục vụ nhiều consumer và nhiều phiên bản ứng dụng đang hoạt động cùng lúc. Khi chạy Pact provider verification, vấn đề không chỉ là “tải được một tệp Pact JSON” mà là **lấy đúng tập hợp hợp đồng mà phiên bản provider dự kiến phát hành cần đáp ứng**.

Pact Broker là nơi các consumer công bố hợp đồng kèm danh tính và phiên bản. Provider dùng Broker để lựa chọn và tải các Pact liên quan, chạy verification trên implementation hiện tại, rồi có thể công bố kết quả trở lại Broker. Những bằng chứng đó hỗ trợ phát hiện thay đổi phá vỡ tích hợp và quyết định triển khai qua CI/CD.

Bài học thuộc phần **Pact Broker** của chương trình contract testing Java/Spring. Mục tiêu là hiểu rõ **cách lấy hợp đồng cần xác minh từ Broker**, thiết kế chiến lược chọn phiên bản, cấu hình Pact JVM provider test, kiểm soát lỗi tải hợp đồng và liên kết việc chọn Pact với `can-i-deploy`.

## 1. Vì sao “lấy đúng Pact” quan trọng hơn “lấy Pact mới nhất”?

Giả sử `inventory-service` cung cấp API tồn kho cho hai consumer:

- `order-service`: tạo đơn hàng; cần `sku` và `availableQuantity`.
- `catalog-service`: hiển thị sản phẩm; cần `sku`, `availableQuantity` và `lastUpdated`.

Phiên bản cũ của `order-service` vẫn đang chạy trong production. Trong khi đó, nhánh phát triển mới của dịch vụ này đã chuyển sang đọc trường `remainingQuantity`. Nếu provider chỉ xác minh hợp đồng mới nhất trên nhánh mới, nó có thể vô tình phá vỡ phiên bản `order-service` đang phục vụ người dùng.

Ví dụ hai hợp đồng đại diện:

**Consumer đang chạy:**

```http
GET /api/stock/SKU-42

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

**Consumer đang phát triển:**

```http
GET /api/stock/SKU-42

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "remainingQuantity": 5
}
```

Provider chỉ trả `remainingQuantity` có thể đáp ứng hợp đồng mới nhưng không đáp ứng consumer cũ. Vì thế câu hỏi đúng phải là:

> Với **phiên bản provider đang được kiểm thử** và **các phiên bản consumer còn liên quan**, Broker phải cung cấp những nội dung Pact nào để xác minh?

“Latest” là một thuộc tính của cách sắp xếp/chọn phiên bản, **không phải bằng chứng rằng phiên bản đó đang chạy trong môi trường mục tiêu**.

## 2. Các dữ liệu cần hiểu trước khi tải Pact

Một Pact được công bố không chỉ có request và response. Quy trình dùng Broker cần phân biệt các khái niệm sau.

| Khái niệm | Ví dụ | Dùng để làm gì? |
|---|---|---|
| Consumer participant | `order-service` | Xác định bên sở hữu kỳ vọng giao tiếp |
| Provider participant | `inventory-service` | Xác định bên phải cung cấp API hoặc thông điệp |
| Consumer version | `c-71a2d9` | Biết bản consumer nào đã công bố Pact |
| Provider version | `p-83bd10` | Gắn implementation đã chạy verification với kết quả |
| Pact content | Interaction `GET /api/stock/SKU-42` | Chứa điều provider phải đáp ứng |
| Branch | `main`, `feature/stock-v2` | Chọn hợp đồng theo dòng phát triển |
| Environment | `staging`, `production` | Biết participant version nào đã được triển khai ở môi trường đó |
| Verification result | PASS/FAIL theo Pact và provider version | Xác định provider version có đáp ứng Pact cụ thể không |
| Consumer version selector | Chọn main branch, deployed/released, branch tương ứng... | Quyết định **những Pact nào được lấy để xác minh** |

### Hai chiều phiên bản không được trộn lẫn

- **Consumer version** thuộc về bên tạo Pact. Nó trả lời: “Phiên bản client nào đang cần giao tiếp theo hợp đồng này?”
- **Provider version** thuộc về bản implementation kiểm thử. Nó trả lời: “Bản provider nào đã được xác minh thành công/thất bại?”

Khi **tải Pact**, bộ chọn thường tìm **consumer versions** theo chính sách. Khi **công bố kết quả**, provider phải khai báo **provider version** chính xác. Một việc không thay cho việc còn lại.

Một nội dung Pact có thể được nhiều consumer versions công bố lại mà không thay đổi. Broker có thể tận dụng nội dung trùng nhau trong mô hình lưu trữ/ma trận; do đó hãy xem cả **danh tính phiên bản liên quan** và **nội dung hợp đồng**, không chỉ đếm số tệp JSON tải xuống.

## 3. Luồng lấy hợp đồng từ Broker đến provider verification

```mermaid
flowchart TD
    C1[order-service CI] -->|Publish Pact + consumer version| B[(Pact Broker)]
    C2[catalog-service CI] -->|Publish Pact + consumer version| B
    P[Provider CI: inventory-service] --> S[Chọn consumer version selectors]
    S -->|Query Broker| B
    B -->|Các Pact phù hợp| L[Pact loader]
    L --> V[JUnit 5 provider verification]
    V --> T[Provider state + target HTTP]
    T --> A[inventory-service thật trong test]
    A --> R[Response thực tế]
    R --> V
    V -->|Publish result + provider version| B
    B --> G[can-i-deploy theo môi trường]
```

Trách nhiệm tách biệt:

1. **Consumer CI** sinh Pact bằng consumer tests và publish lên Broker cùng consumer version.
2. **Provider CI** xác định phiên bản consumer cần hỗ trợ, rồi cấu hình selector tương ứng.
3. **Pact loader** truy vấn Broker để lấy hợp đồng dành cho provider được chỉ định.
4. **Verifier** khởi động interaction, chuẩn bị provider state, gửi request đến implementation thật và so response.
5. **Broker** có thể nhận kết quả verification theo provider version khi bật xuất bản.
6. **Compatibility gate** đối chiếu kết quả với các participant versions liên quan trong môi trường muốn triển khai.

**Broker không phải HTTP mock server cho provider test** và cũng không phải đích HTTP mà verifier gửi request nghiệp vụ. Broker cung cấp **hợp đồng cần xác minh**; target verification thường là provider chạy trên `localhost` hoặc một endpoint test được kiểm soát.

## 4. Dùng @PactBroker trong Pact JVM với JUnit 5

Với provider verification Java/Spring, có thể khai báo nguồn Pact bằng `@PactBroker` thay cho `@PactFolder`.

Ví dụ cấu trúc test:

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
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("inventory-service")
@PactBroker(url = "https://pact-broker.example.invalid")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderBrokerTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryContractFixtures fixtures;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 is available")
    void stockAvailable() {
        fixtures.setAvailableQuantity("SKU-42", 5);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là **khung minh họa**: `https://pact-broker.example.invalid` là địa chỉ giả để thay bằng Broker thật; dependency, xác thực, chính sách consumer version selectors và helper `InventoryContractFixtures` phải được cấu hình theo dự án. Ví dụ sử dụng cấu trúc Pact JVM JUnit 5 và Spring Boot thường gặp; tên tùy chọn chi tiết có thể thay đổi theo phiên bản thư viện.

### Ý nghĩa của các annotation

- `@Provider("inventory-service")`: định danh provider cần xác minh, phải khớp với tên provider trong Pact được công bố.
- `@PactBroker(...)`: khai báo nguồn Pact là Broker, không phải thư mục local.
- `@SpringBootTest(RANDOM_PORT)`: chạy một instance Spring Boot bằng HTTP trên cổng ngẫu nhiên.
- `@LocalServerPort` và `HttpTestTarget`: cho verifier biết request nghiệp vụ phải gửi đến đâu.
- `@State`: tạo dữ liệu cho từng tiền điều kiện được interaction yêu cầu.
- `@TestTemplate` với Pact extension: tạo invocation cho các interaction được nạp.
- `context.verifyInteraction()`: thực thi verification của interaction hiện tại.

**Hai địa chỉ khác nhau phải được phân biệt:**

| Loại địa chỉ | Chức năng | Ví dụ |
|---|---|---|
| Broker URL | Nơi đọc Pact và công bố kết quả | `https://pact-broker.example.invalid` |
| Provider HTTP target | Nơi gửi request theo Pact để xác minh implementation | `http://localhost:<random-port>` |

Nếu URL Broker sai, provider test có thể không tải được hợp đồng. Nếu target HTTP sai, test có thể tải đúng Pact nhưng không kết nối được provider. Đây là **hai nhóm lỗi khác nhau**.

### @PactFolder và @PactBroker khác nhau như thế nào?

`@PactFolder("pacts")` đọc Pact từ nguồn file đã đặt trong môi trường test. `@PactBroker` đọc hợp đồng do các consumer publish và cho phép áp dụng chính sách chọn phiên bản, thuận tiện cho CI/CD nhiều nhóm.

Có thể dùng `@PactFolder` để tái hiện một lỗi ở local nhưng phải nhớ file sao chép có thể cũ. Với pipeline cần đảm bảo tương thích giữa những bản ứng dụng triển khai độc lập, Broker thường là nguồn bằng chứng phù hợp hơn.

## 5. Quy tắc chọn consumer versions là trái tim của việc lấy Pact

Một provider có thể nhìn thấy hàng chục consumer versions trên Broker. Không cần xác minh mọi version trong lịch sử vô thời hạn; cũng không nên chỉ xác minh một version “mới nhất” theo cách tùy tiện.

Pact Broker hỗ trợ cách chọn các **consumer versions** dựa trên metadata như branch và trạng thái triển khai/phát hành. Trong hệ sinh thái Pact JVM, các selector này thường được cấu hình thông qua các cơ chế như `consumerVersionSelectors` và `@VersionSelector`, hoặc cấu hình tương đương của phiên bản thư viện đang dùng.

### Những chiến lược chọn thường gặp

| Chiến lược | Ý nghĩa | Khi nào hữu ích? | Rủi ro nếu chỉ dùng riêng |
|---|---|---|---|
| **Main branch** | Pact từ các consumer versions phù hợp với nhánh chính của từng consumer | Phát hiện thay đổi chuẩn bị hợp nhất/phát hành trên main | Có thể bỏ sót consumer cũ còn được triển khai |
| **Deployed or released** | Pact của các consumer versions đã triển khai hoặc được đánh dấu phát hành | Bảo vệ các consumer đang được sử dụng | Có thể chưa kiểm tra thay đổi consumer mới trên main |
| **Matching branch** | Pact từ nhánh consumer tương ứng với nhánh provider đang kiểm thử | Phối hợp thay đổi API trên các nhánh tính năng | Không thay cho bảo vệ phiên bản đang chạy |
| **Một branch/tag cụ thể** | Nhắm vào nhóm consumer versions đã đánh dấu | Dự án dùng convention branch hoặc cơ chế tag cũ | “Tag mới nhất” chưa chắc phản ánh môi trường |
| **Một consumer version cụ thể** | Cố định bản Pact để tái hiện lỗi hoặc kiểm thử phát hành được kiểm soát | Debug và tái lập mismatch | Không tự bao phủ những consumer khác |
| **WIP Pact phù hợp** | Bổ sung các hợp đồng mới đang chờ được provider hỗ trợ, theo cơ chế Broker | Đưa thay đổi sớm vào verification | Có thể có mismatch chưa được chấp nhận; không dùng exit code tổng thể làm kết luận duy nhất |

**Mẫu chính sách thường hữu ích:** kiểm tra Pact của **nhánh chính** để phản hồi nhanh với thay đổi mới, đồng thời kiểm tra Pact của **những consumer versions đã triển khai/phát hành** để giữ khả năng tương thích ngược.

Chính sách cụ thể phụ thuộc chu kỳ release và mức hỗ trợ backward compatibility của sản phẩm. Với provider được nhiều đội dùng hoặc client triển khai chậm, việc bảo vệ phiên bản đã phát hành đặc biệt quan trọng.

### Cách diễn đạt selector bằng mục tiêu

Trước khi viết annotation/cấu hình, nhóm nên diễn đạt chính sách bằng lời:

```text
Provider: inventory-service

Lấy Pact từ:
  1. Consumer versions trên main branch.
  2. Consumer versions hiện được ghi nhận deployed/released.
  3. Những Pact WIP phù hợp nếu quy trình muốn nhận phản hồi sớm.

Trong một feature branch phối hợp:
  4. Có thể thêm Pact của matching branch.
```

Đây là **bản mô tả chính sách**, không phải định dạng cấu hình Pact JVM có thể copy chạy trực tiếp. Khi chuyển sang `@VersionSelector`, cần dùng những thuộc tính mà **phiên bản Pact JVM/Pact Broker hiện tại hỗ trợ**. Không tự suy ra rằng mọi thuộc tính branch/environment đều có mặt trong các phiên bản thư viện cũ.

## 6. Ví dụ lựa chọn khi có nhiều consumer và phiên bản

Giả sử Broker có dữ liệu:

| Consumer | Version | Branch hoặc trạng thái | Hợp đồng với inventory |
|---|---|---|---|
| `order-service` | `o-101` | Deployed tại production | Cần `availableQuantity` |
| `order-service` | `o-104` | Main branch mới | Cần thêm `warehouseCode` |
| `order-service` | `o-106` | Feature branch `feature/stock-v2` | Dùng `remainingQuantity` |
| `catalog-service` | `c-210` | Deployed tại production | Cần `sku`, `availableQuantity` |
| `catalog-service` | `c-214` | Main branch mới | Cần thêm `lastUpdated` |

Provider mới `inventory-service p-305` dự kiến triển khai production. Nếu chỉ tải Pact của hai bản main mới nhất (`o-104` và `c-214`), provider có thể không được kiểm tra với `o-101` và `c-210` đang phục vụ người dùng.

Một tập hợp kiểm tra hợp lý, tùy chính sách tổ chức, có thể là:

- `o-101` và `c-210`: để bảo vệ consumer đang triển khai.
- `o-104` và `c-214`: để phát hiện sớm thay đổi trên nhánh chính.
- `o-106`: chỉ bổ sung khi cùng phối hợp triển khai tính năng hoặc khi quy trình WIP/branch yêu cầu.

Khi các Pact có cùng nội dung, hệ thống có thể tránh chạy lại verification không cần thiết cho từng bản sao nội dung; dù vậy, **bằng chứng tương thích phải vẫn liên hệ được với các consumer versions liên quan**. Không nên dùng số interaction thấp hơn dự kiến như bằng chứng duy nhất rằng thiếu hợp đồng, mà phải xem kết quả selector và các version được chọn.

### Từ chọn Pact tới hành động khi mismatch

Giả sử provider `p-305` bỏ `availableQuantity` và chỉ trả `remainingQuantity`. Verification của `o-106` có thể thành công, nhưng verification của `o-101` và `c-210` sẽ phát hiện response không tương thích nếu hợp đồng vẫn yêu cầu trường cũ.

Cách sửa có kiểm soát có thể là provider giữ cả trường cũ lẫn trường mới trong giai đoạn chuyển tiếp. Khi những consumer cần trường cũ đã được nâng cấp và không còn thuộc diện hỗ trợ, nhóm mới cân nhắc loại bỏ trường cũ dựa trên trạng thái triển khai thực tế.

**Lấy đúng Pact là một biện pháp phát hiện breaking change trước rollout, không đơn thuần là bước setup test.**

## 7. Branch, tag và environment không phải cùng một khái niệm

Ba khái niệm rất dễ bị dùng thay thế cho nhau:

**Branch** thể hiện dòng phát triển của một participant version. Ví dụ `main` hoặc `feature/stock-v2`. Main branch là cơ sở hữu ích để phát hiện những kỳ vọng mới, nhưng không phải bản ghi “đang chạy”.

**Tag** là metadata đánh dấu phiên bản theo quy ước. Một số dự án lịch sử dùng tag như `prod` hoặc `master` để chọn Pact. Tag có thể được dùng như một quy ước release, nhưng không nên tự coi một tag là bản ghi triển khai chính thức nếu không có quy trình cập nhật đáng tin.

**Environment** là nơi một participant version thực sự được ghi nhận triển khai hoặc phát hành. Ví dụ `staging` và `production`. Việc ghi nhận deployment/release giúp Broker trả lời câu hỏi tương thích cho **các phiên bản đang liên quan trong môi trường mục tiêu**.

Sự khác nhau thể hiện rõ trong bảng:

| Câu hỏi | Thông tin cần |
|---|---|
| Consumer đã đưa hợp đồng nào lên nhánh chính? | Branch/version metadata |
| Consumer nào còn thực sự chạy tại production? | Deployment records hoặc thông tin released phù hợp |
| Muốn thử phối hợp hai feature branches? | Matching branch hoặc selector tường minh |
| Muốn bảo đảm provider mới không phá consumer hiện tại? | Pact của deployed/released consumer versions |
| Muốn quyết định có thể deploy P vào staging? | Matrix verification result và trạng thái participant versions của staging |

Trong CI/CD, nên tách hai hành động: **chọn Pact để provider verification** và **đánh giá triển khai bằng can-i-deploy**. Cả hai dùng metadata phiên bản, nhưng trả lời hai câu hỏi khác nhau.

## 8. Cấu hình kết nối Broker và xác thực an toàn

Để lấy Pact qua mạng, test runner cần những thông tin tối thiểu:

- URL Broker đúng với giao thức HTTP/HTTPS và base path (nếu có).
- Quyền đọc các Pact cần thiết.
- Thông tin xác thực phù hợp với Broker (ví dụ token khi Broker hỗ trợ).
- Consumer version selectors hoặc cơ chế chọn Pact theo chính sách.
- Khả năng kết nối mạng từ môi trường CI, gồm DNS, proxy và TLS certificate trust.
- Quy ước nhất quán về tên participant, tên branch và version.

Một bộ biến môi trường minh họa cho pipeline:

```text
PACT_BROKER_BASE_URL=https://pact-broker.example.invalid
PACT_BROKER_TOKEN=<secret-provided-by-ci>
PROVIDER_NAME=inventory-service
PROVIDER_VERSION=p-305
PROVIDER_BRANCH=main
```

Đây là **tên biến quy ước minh họa** để thiết kế pipeline, không phải khẳng định Pact JVM tự đọc tất cả các biến này. Cần ánh xạ chúng vào các thuộc tính/annotation/runner config mà phiên bản Pact JVM đang dùng hỗ trợ.

### Quy tắc bảo mật

1. Đặt token thật trong **CI secrets/secret manager**, không đưa vào source code, Pact JSON, test report hoặc log.
2. Phân quyền tối thiểu: job consumer cần quyền publish Pact; job provider cần quyền đọc Pact và quyền publish verification result nếu dùng chung token phù hợp với cơ chế Broker.
3. Dùng HTTPS và kiểm tra chứng chỉ. Không tắt xác thực TLS chỉ để tránh lỗi cấu hình CA trong CI.
4. Tránh in toàn bộ request header chứa token khi bật debug logging.
5. Khi Broker bị gián đoạn, báo rõ bước đọc Pact thất bại thay vì âm thầm chạy với cache không rõ phiên bản rồi đánh dấu kết quả là bằng chứng triển khai.
6. Tránh nhúng một URL/token cục bộ duy nhất trong class test nếu pipeline chạy trên nhiều môi trường. Cấu hình nên đến từ job và được ghi nhận đủ để tái hiện.

Một thông báo HTTP `401` hoặc `403` từ Broker là lỗi **quyền truy cập Broker**, khác với HTTP `401`/`403` do provider trả về trong một interaction được xác minh.

## 9. Phân biệt tải Pact, verify Pact và publish result

Ba giai đoạn có thể thất bại độc lập.

### Giai đoạn A — Tải Pact từ Broker

Tác vụ: xác định provider và consumer versions được chọn, truy vấn Broker, lấy hợp đồng cùng metadata cần thiết.

Dấu hiệu thành công: những Pact/interaction dự kiến được nạp để verifier thực thi.

Lỗi thường gặp: Broker URL sai, authentication thất bại, không có Pact phù hợp, version selector lọc sai, mạng/TLS bị chặn.

### Giai đoạn B — Xác minh implementation provider

Tác vụ: đưa provider vào các provider states, gửi request theo Pact, kiểm tra HTTP status/headers/body hoặc message được tạo.

Dấu hiệu thành công: từng interaction được verify với implementation và fixture được xác định.

Lỗi thường gặp: endpoint/target sai, fixture không có dữ liệu, response phá vỡ hợp đồng, mapper/serializer sai.

### Giai đoạn C — Công bố kết quả lên Broker

Tác vụ: publish PASS/FAIL của verification theo đúng provider version (và các metadata nhánh nếu quy trình sử dụng).

Dấu hiệu thành công: Broker có verification result áp dụng cho nội dung Pact và provider version vừa kiểm tra.

Lỗi thường gặp: chưa bật publish, token chỉ có quyền đọc, dùng nhầm provider version, mạng bị gián đoạn khi ghi.

| Giai đoạn | Broker có cần không? | Kết quả chưa chứng minh |
|---|---|---|
| A: Tải Pact | Có | Provider đã đáp ứng Pact |
| B: Verify | Dùng Pact đã tải; target là provider | Result đã được Broker lưu |
| C: Publish | Có | Mọi phiên bản/môi trường đều có thể deploy |

**Không đánh đồng “đọc Pact thành công” với “provider verification PASS”.** Tương tự, một lệnh JUnit hoàn thành thành công không chứng minh publish result đã thành công nếu pipeline không kiểm tra bước ghi lên Broker.

## 10. Không có Pact được chọn: tình huống phải nhận diện rõ

Một rủi ro vận hành là provider build được đánh dấu xanh nhưng thực tế **không có interaction nào được chạy**. Điều này có thể xảy ra khi:

- Tên trong `@Provider` không đúng tên provider participant.
- Broker chưa có Pact nào cho provider mới.
- Selector chỉ chọn branch không có consumer version hợp lệ.
- Tập hợp deployed/released chưa có record phù hợp với môi trường.
- Bộ lọc consumer names vô tình loại bỏ các consumer cần kiểm tra.
- Test template/extension không được cấu hình đúng nên không tạo invocation.

Không phải mọi trường hợp “không tìm thấy Pact” đều có cùng kết quả exit code ở mọi phiên bản runner. Vì vậy, **không kết luận từ trạng thái BUILD SUCCESSFUL đơn lẻ**.

Một chính sách CI hữu ích là:

1. Xác định trước tối thiểu **những consumer nào** phải có hợp đồng với provider.
2. Quan sát danh sách Pact/interaction thực tế đã được nạp.
3. Phân biệt trường hợp “chủ động không có consumer” với “đáng lẽ phải có nhưng selector trả rỗng”.
4. Nếu pipeline cần bằng chứng contract trước deploy, không cho qua âm thầm khi số interaction là `0` ngoài trường hợp được chấp nhận rõ ràng.
5. Lưu danh tính participant/version được kiểm tra trong báo cáo để việc tái hiện không phụ thuộc vào dữ liệu Broker ở thời điểm sau.

Cũng cần kiểm tra khi provider verification chỉ lấy được **một phần** các consumer: có test thực thi không đồng nghĩa tập hợp Pact đúng chính sách đã được bao phủ.

## 11. Pending pacts và WIP pacts: tải thêm mà không gây khóa phát triển

Khi một consumer vừa publish Pact mới đòi trường `warehouseCode`, provider hiện tại có thể chưa hỗ trợ. Nếu provider CI bị đánh FAIL ngay từ khi consumer mở feature branch, các nhóm có thể bị khóa thay đổi độc lập.

Pact Broker và Pact verifier có cơ chế **pending pacts** và **WIP pacts** để hỗ trợ phối hợp:

- **Pending**: kết quả verification của Pact mới chưa được provider hỗ trợ được báo cáo trung thực, nhưng có thể không khiến *kết quả tổng thể của provider build* thất bại theo chính sách pending đang áp dụng.
- **WIP**: cho phép đưa những Pact mới chưa thuộc tập selector chính thức vào verification sớm, theo chính sách và mốc thời gian được cấu hình.
- Khi provider được sửa để đáp ứng, kết quả PASS được publish, giúp consumer tiến gần hơn đến khả năng triển khai.

Điểm cần nhớ: **pending không biến verification FAIL thành PASS**. Trong Broker, bằng chứng về việc provider chưa đáp ứng hợp đồng vẫn phải được xem xét. Consumer phụ thuộc thay đổi mới chưa thể suy ra “an toàn triển khai” chỉ vì pipeline provider tổng thể xanh.

Ví dụ:

| Trạng thái | Provider CI | Kết quả compatibility |
|---|---|---|
| Pact đã được hỗ trợ, verification PASS | Xanh | Có bằng chứng tương thích cho tổ hợp/version được xác minh |
| Pact mới pending, verification FAIL | Có thể vẫn xanh theo cơ chế pending | **Chưa có bằng chứng PASS** cho consumer cần tính năng mới |
| Pact cần hỗ trợ, không pending, verification FAIL | Thường thất bại | Provider phải sửa hoặc phối hợp thay đổi có kiểm soát |
| Pact không được chọn do selector sai | Có thể hiển thị ít hoặc không có test | Không được coi là tương thích chỉ vì không phát sinh lỗi |

Cấu hình pending/WIP phải phù hợp phiên bản Pact Broker và Pact JVM. Không tự thiết kế policy bằng cách bỏ qua test failure hoặc đổi kỳ vọng contract cho xanh.

## 12. Provider version selectors khác với can-i-deploy như thế nào?

Tên dễ gây nhầm: khi cấu hình `consumerVersionSelectors` trong provider verification, ta đang quyết định **hợp đồng nào sẽ được đưa vào test**. Khi gọi `can-i-deploy`, ta hỏi Broker xem **các phiên bản cụ thể có đủ bằng chứng tương thích trong môi trường dự kiến triển khai không**.

Ví dụ provider mới `inventory-service p-305` chuẩn bị lên staging:

**Trước tiên**, provider CI dùng các selector để tải Pact từ consumer versions cần hỗ trợ, chạy verification và publish result dưới `p-305`.

**Sau đó**, pipeline có thể hỏi:

```bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version p-305 \
  --to-environment staging
```

Đây là ví dụ cú pháp Pact Broker CLI; cần Broker URL và xác thực phù hợp. Lệnh `can-i-deploy` **không tự tải Pact về chạy provider verification một lần nữa**. Nó đánh giá dữ liệu tương thích đã được lưu.

Khi triển khai thành công, pipeline có thể ghi nhận phiên bản đang chạy:

```bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version p-305 \
  --environment staging
```

Ghi nhận deployment **không phải thao tác triển khai**: chỉ thực hiện khi việc triển khai thực tế đã hoàn tất. Những bản ghi này giúp các lần đánh giá tương thích sau biết phiên bản nào còn đang được sử dụng.

### Những tình huống khiến can-i-deploy chưa thể cho phép

- Provider `p-305` mới verify Pact của `order-service` trên main, nhưng staging đang chạy consumer version khác chưa có bằng chứng tương ứng.
- Verification đã chạy cục bộ nhưng không publish result.
- Provider CI publish kết quả dưới tên version `p-304` do biến môi trường sai.
- Có Pact cần hỗ trợ nhưng result FAIL, kể cả khi pending khiến CI tổng thể xanh.
- Deployment records không phản ánh đúng môi trường hoặc phiên bản participant liên quan.

Trong những tình huống đó, giải pháp là **bổ sung/chỉnh đúng bằng chứng hoặc dữ liệu môi trường**, không bỏ qua cổng chỉ vì đã thấy test xanh.

## 13. Ví dụ một pipeline Java/Spring từ contract tới triển khai

Một quy trình có thể tổ chức như sau:

```mermaid
flowchart TD
    A[Provider commit] --> B[Unit/business/integration tests]
    B --> C[Chọn consumer versions cần hỗ trợ]
    C --> D[Tải Pact từ Broker]
    D --> E{Pact/interaction dự kiến có đủ?}
    E -->|Không| F[Chẩn đoán source, selectors, version]
    E -->|Có| G[Khởi động Spring Boot và provider states]
    G --> H[Verify từng Pact interaction]
    H --> I{Kết quả từng interaction}
    I -->|FAIL| J[Đọc mismatch; pending/WIP nếu áp dụng]
    I -->|PASS| K[Publish verification result]
    J --> K
    K --> L{Broker nhận đúng provider version?}
    L -->|Không| M[Sửa publish auth/version/network]
    L -->|Có| N[can-i-deploy theo môi trường]
    N --> O{Có đủ bằng chứng tương thích?}
    O -->|Không| P[Xử lý incompatibility / missing evidence]
    O -->|Có| Q[Triển khai]
    Q --> R[Record deployment]
```

Đường từ kết quả FAIL tới bước publish trong sơ đồ nhằm thể hiện việc **kết quả không tương thích cũng có giá trị để lưu**; nó không có nghĩa được phép bỏ qua chính sách chặn build hoặc tự triển khai. Cách xử lý tổng thể tùy chính sách pending, CI và điều kiện triển khai.

Một danh sách trách nhiệm cho job provider:

| Bước | Cần ghi nhận |
|---|---|
| Xác định provider | Tên participant chính xác, provider version bất biến |
| Kết nối Broker | Broker URL, phương thức xác thực, trạng thái truy cập |
| Chọn Pact | Bộ selector, các consumer versions/Pact contents đã chọn |
| Verify | Số interaction, provider states, target và PASS/FAIL chi tiết |
| Publish | Broker đã nhận result dưới đúng provider version |
| Đánh giá deploy | Participant version, môi trường, trạng thái Matrix |
| Ghi nhận triển khai | Phiên bản thực tế đã triển khai/phát hành |

Không nên hard-code token hoặc dùng `latest` làm provider version khi publish result. Phiên bản tốt thường là commit SHA hoặc build artifact ID bất biến.

## 14. Xử lý các lỗi thường gặp khi lấy Pact từ Broker

### 14.1. Không kết nối được Broker

**Triệu chứng:** timeout, DNS error, TLS handshake failure hoặc connection refused trước khi interaction bắt đầu.

**Kiểm tra:** URL, proxy, CA trust, DNS, network policy, Broker service health. Không sửa endpoint provider hoặc Pact matcher vì lỗi nằm ở giai đoạn tải hợp đồng.

### 14.2. Broker trả 401 hoặc 403

**Triệu chứng:** test loader không được phép truy cập Pact.

**Kiểm tra:** token từ CI secret, quyền đọc, hạn dùng token và Broker authentication configuration. Không in token vào log hoặc commit token vào source để thử nhanh.

### 14.3. Broker trả dữ liệu nhưng không có Pact dành cho provider

**Triệu chứng:** test không sinh invocation, hoặc log báo không có Pact phù hợp.

**Kiểm tra:** tên `@Provider`, tên provider consumer đã publish, consumer version selectors, branch, deployment/release metadata. Không mặc định “không có Pact” nghĩa là dịch vụ không có consumer.

### 14.4. Chỉ lấy Pact mới nhất nhưng bỏ sót consumer cũ

**Triệu chứng:** verification xanh, sau deploy consumer cũ lỗi parse response.

**Kiểm tra:** liệu selectors đã gồm các consumer versions đang deployed/released chưa. Bổ sung policy tương thích ngược thay vì xác minh độc quyền main/latest.

### 14.5. Lấy Pact đúng nhưng provider trả mismatch

**Triệu chứng:** interaction bắt đầu; verifier nhận response sai status, header, tên trường hoặc kiểu.

**Kiểm tra:** implementation, provider state, JSON serialization và cách thay đổi API. Đây là lỗi **verification**, không phải lỗi tải Pact.

### 14.6. Test pass nhưng Broker không thấy kết quả

**Triệu chứng:** console xanh, Matrix chưa có result của provider version mới.

**Kiểm tra:** đã bật publish results chưa, URL/token có quyền ghi không, provider version được truyền có đúng artifact không, job có kiểm tra lỗi publish không.

### 14.7. Pending Pact làm build xanh dù interaction chưa phù hợp

**Triệu chứng:** báo cáo chi tiết có FAIL nhưng CI tổng thể success.

**Kiểm tra:** cơ chế pending/WIP, trạng thái verification được publish. Không nhầm exit code xanh với việc mọi Pact đã được provider hỗ trợ.

### Bảng định vị nhanh

| Dấu hiệu | Lớp cần kiểm tra trước | Hành động |
|---|---|---|
| Không resolve Broker host | Mạng/DNS | Kiểm tra URL và kết nối CI |
| HTTP 401/403 từ Broker | Xác thực/ủy quyền | Kiểm tra token/quyền |
| Chỉ 0 interaction | Source và selectors | Kiểm tra tên provider và policy phiên bản |
| Thiếu Pact của consumer production | Chiến lược deployed/released | Sửa selector và record môi trường |
| HTTP 404 do provider trả khi verify | Target/route/fixture | Kiểm tra request, provider state |
| Body mismatch | Implementation vs Pact | Kiểm tra backward compatibility |
| Không có result trên Matrix | Publish verification | Kiểm tra provider version/quyền ghi |
| can-i-deploy chưa xác nhận tương thích | Version/môi trường/verification | Kiểm tra thiếu kết quả hoặc FAIL |

## 15. Cô lập dữ liệu khi xác minh các Pact đã tải

Khi đã lấy đúng hợp đồng, provider phải xử lý từng interaction trong điều kiện có thể tái lập.

Giả sử một Pact yêu cầu `SKU-42 tồn tại với availableQuantity = 5`, Pact khác yêu cầu `SKU-42 đã hết hàng`. Nếu hai interaction dùng cùng database test mà fixture không reset, kết quả có thể phụ thuộc thứ tự chạy.

Cần:

- Định nghĩa `@State` trùng tên provider state trong Pact; state mô tả **tiền điều kiện**, không thay matcher.
- Chuẩn bị fixture độc lập cho từng interaction; ghi dữ liệu đã commit khi test đi qua HTTP server trên thread khác.
- Dùng namespace/ID riêng nếu provider verification chạy song song; tránh test này thay đổi dữ liệu của test khác.
- Phân biệt lỗi do provider state không dựng được dữ liệu với lỗi response thực tế không đáp ứng contract.
- Giữ dependency ngoài phạm vi bằng fake/test container phù hợp với mục tiêu bằng chứng.
- Không để provider verification viết hoặc gọi các dịch vụ production.

Cô lập dữ liệu không thuộc bước tải Pact trực tiếp nhưng ảnh hưởng đáng kể tới việc diễn giải kết quả: **đúng Pact + state sai vẫn tạo một lần verify thất bại không phản ánh sự không tương thích thật**.

## 16. HTTP Pact và message Pact được lấy theo cùng nguyên tắc phiên bản

Broker có thể lưu hợp đồng cho cả HTTP request/response và giao tiếp bất đồng bộ, chẳng hạn `order-service` phát `order.created` cho `notification-service`.

Với **HTTP Pact**, provider verification gửi request đã ghi trong Pact tới HTTP target rồi so response thực tế.

Với **message Pact**, provider thường được yêu cầu **tạo thông điệp thật từ producer code**, sau đó verifier so payload/metadata với kỳ vọng consumer; target và cách setup sẽ khác HTTP verification.

Tuy vậy, phần **lấy hợp đồng từ Broker** vẫn có cùng các câu hỏi:

1. Consumer participant nào đã công bố Pact?
2. Consumer version nào cần được hỗ trợ?
3. Tên provider participant có khớp với Pact không?
4. Bộ chọn phiên bản có bảo vệ các consumer đang triển khai không?
5. Result đã verify có được publish dưới đúng provider version không?

Đừng giả định Pact message được gửi như một HTTP request đến một controller. Broker chỉ quản lý các hợp đồng; cách verification phụ thuộc loại tương tác.

## 17. Phối hợp với Spring Cloud Contract

Trong hệ sinh thái Java/Spring, **Spring Cloud Contract** cũng cho phép mô tả contract và tạo provider-side tests hoặc stub dùng cho consumer. Tuy nhiên, Pact Broker và `@PactBroker` là cơ chế đặc trưng của luồng Pact.

Một nhóm dùng Spring Cloud Contract có thể phân phối **versioned stub artifacts** qua repository/stub runner, trong khi một nhóm dùng Pact có thể publish **consumer-driven Pacts** lên Broker và dùng provider version selectors cùng Matrix.

Điều nên thống nhất dù chọn công cụ nào:

- Consumer và provider có tên/phiên bản rõ ràng.
- Hợp đồng được lấy từ nguồn đúng và có thể tái lập.
- Implementation thực được kiểm tra với hợp đồng cần hỗ trợ.
- CI phân biệt kết quả chạy test, xuất bản bằng chứng và quyết định triển khai.
- Không bỏ qua consumer cũ còn hoạt động khi API thay đổi.
- Kiểm thử nghiệp vụ/hạ tầng tiếp tục bảo vệ phần ngoài phạm vi hợp đồng.

Không trộn `@PactBroker` vào một Spring Cloud Contract test rồi kỳ vọng nó tự tải stub theo quy tắc của Spring Cloud Contract; hai hệ công cụ có cấu hình, artifact và quy trình verification khác nhau.

## 18. Bài thực hành thiết kế chính sách lấy Pact

Hãy xét tình huống:

- `order-service o-101` đang chạy production, yêu cầu `availableQuantity`.
- `order-service o-104` trên main yêu cầu thêm `warehouseCode`.
- `catalog-service c-210` đang chạy staging, yêu cầu `availableQuantity`.
- `inventory-service p-305` chuẩn bị triển khai staging và sau đó production.

### Yêu cầu 1 — Quyết định tập Pact cần tải

Với provider đang chuẩn bị triển khai, chọn ít nhất các Pact của consumer versions đang hoạt động ở môi trường liên quan. Nếu nhóm muốn phát hiện sớm kỳ vọng mới trên main, thêm Pact của các consumer versions trên main.

**Không có một selector duy nhất đúng cho mọi tổ chức.** Cần chỉ rõ môi trường đích, phiên bản còn được hỗ trợ, chính sách thay đổi đồng bộ và quy tắc branch.

### Yêu cầu 2 — Dự kiến kết quả nếu provider xóa trường cũ

Nếu `p-305` chỉ trả `remainingQuantity`, các Pact của consumer còn cần `availableQuantity` phải thể hiện mismatch khi verification chạy. Provider có thể giữ tương thích bằng cách duy trì trường cũ trong giai đoạn chuyển đổi.

### Yêu cầu 3 — Phân biệt ba kết quả kiểm tra

1. Broker tải Pact thành công.
2. Provider version `p-305` verify PASS đối với Pact đã chọn.
3. Broker có đủ bằng chứng để `can-i-deploy` cho phép triển khai vào staging.

Phải có bằng chứng cho **cả ba** trước khi kết luận cổng hợp đồng đủ điều kiện. Nếu bước 1 thành công nhưng bước 2 thất bại, không được suy ra provider tương thích. Nếu bước 2 xanh ở local nhưng bước 3 thiếu result, cần công bố đúng version và kiểm tra thông tin môi trường.

### Yêu cầu 4 — Quan sát khi CI báo 0 interactions

Không sửa Pact cho qua. Kiểm tra tên participant, nguồn hợp đồng, selector, trạng thái deployed/released và cấu hình test extension. Nếu kỳ vọng có các Pact của `order-service` và `catalog-service`, 0 interaction là tín hiệu cần điều tra.

## 19. Checklist trước khi kết luận đã lấy đủ hợp đồng

| Câu hỏi | Dấu hiệu cần có |
|---|---|
| Tên provider trong test đã đúng chưa? | `@Provider` khớp provider participant trong Pact |
| URL Broker đã đúng chưa? | Kết nối HTTPS và xác thực thành công |
| CI có quyền đọc hợp đồng không? | Token hợp lệ, không lộ secret vào log |
| Có chính sách chọn phiên bản không? | Main branch, deployed/released và các selector khác được chọn có chủ đích |
| Có bảo vệ consumer đang triển khai không? | Pact của những consumer versions còn liên quan được bao phủ |
| Có hợp đồng mới cần phản hồi sớm không? | Main/WIP/matching branch được xem xét theo chiến lược |
| Các Pact được nạp có đúng dự kiến không? | Tên consumer, version và interaction count được quan sát |
| Có tránh 0 interaction giả xanh không? | Pipeline nhận diện được trường hợp không có Pact cần thiết |
| Target verify có đúng provider không? | HTTP/message target phù hợp, provider state có dữ liệu ổn định |
| Result có được publish không? | Broker ghi nhận verification theo provider version bất biến |
| can-i-deploy có dùng đúng môi trường không? | Cổng hỏi đúng participant version và target environment |
| Có hiểu giới hạn contract verification không? | Business tests, database/Kafka integration tests và smoke tests bổ sung khi cần |

**Ghi nhớ:** “Lấy hợp đồng cần xác minh từ Broker” không chỉ là cấu hình `@PactBroker` và tải dữ liệu JSON. Đó là việc **chọn đúng các phiên bản consumer mà provider phải tiếp tục hỗ trợ**, nạp đúng interaction, xác minh implementation thật, công bố kết quả dưới đúng provider version và dùng bằng chứng đó trong quyết định CI/CD. Khi chiến lược chọn Pact phản ánh các nhánh phát triển và môi trường triển khai thực tế, Pact Broker mới phát huy vai trò ngăn thay đổi phá vỡ tích hợp giữa các dịch vụ Java/Spring.
