# Phân biệt xác minh thành công cục bộ với bằng chứng được lưu trên Broker

Trong hệ thống microservices Java/Spring dùng Pact, một lệnh chạy **provider verification** trả về `BUILD SUCCESSFUL` là thông tin tốt nhưng chưa đủ để kết luận phiên bản provider mới có thể triển khai an toàn cùng những consumer đang hoạt động. Lần chạy đó có thể chỉ kiểm tra hợp đồng đặt trên máy lập trình viên, chưa công bố kết quả về Pact Broker, chưa gắn đúng phiên bản provider, hoặc chưa chọn đúng các phiên bản consumer cần tương thích.

Điểm cốt lõi của bài học là phân biệt ba câu hỏi:

1. **Verification có chạy và pass trong môi trường hiện tại không?** Đây là kết quả thực thi của test runner.
2. **Pact Broker có lưu bằng chứng rằng một phiên bản provider cụ thể đã xác minh một phiên bản Pact cụ thể không?** Đây là kết quả verification được công bố và liên kết với danh tính/phiên bản.
3. **Có đủ bằng chứng để triển khai một phiên bản dịch vụ vào môi trường đích không?** Đây là quyết định tương thích cần đánh giá cùng trạng thái các phiên bản thực tế trong môi trường, chẳng hạn bằng `can-i-deploy`.

Ba câu hỏi liên quan nhưng **không tương đương**. Bài thuộc nhóm **Pact provider** trong quá trình tự động hóa kiểm thử hợp đồng bằng Pact, Pact Broker và Spring Cloud Contract: từ xác minh provider, quản lý phiên bản hợp đồng đến phát hiện breaking change và thiết lập cổng CI/CD.

## 1. Bối cảnh: consumer, provider và hợp đồng được xác minh

Giả sử:

- `order-service` là **consumer**: cần đọc dữ liệu tồn kho trước khi chấp nhận đơn hàng.
- `inventory-service` là **provider**: cung cấp API HTTP `GET /api/stock/{sku}`.
- Consumer tạo Pact chứa tương tác mà nó thực sự dùng, sau đó công bố Pact lên Broker.

Một request/response đại diện:

```http
GET /api/stock/SKU-42 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

Provider verification kiểm tra implementation của `inventory-service` có đáp ứng tương tác đó hay không. Trong Java/Spring, verifier có thể dùng JUnit 5, `@Provider`, `@TestTemplate` và `PactVerificationContext` để khởi chạy request đến API và đối chiếu response theo matcher của Pact.

Luồng dữ liệu cần hình dung:

```mermaid
flowchart TB
    CT[Consumer contract tests] -->|Tạo hợp đồng| P[Pact contract]
    P -->|Publish consumer version| B[(Pact Broker)]
    B -->|Cung cấp các Pact đã chọn| PV[Provider verification trong CI]
    PV -->|Gửi request HTTP| I[inventory-service bản đang kiểm tra]
    I -->|Response thực tế| PV
    PV -->|PASS/FAIL cục bộ| CI[CI test report]
    PV -->|Publish kết quả + provider version| B
    B -->|Matrix: bằng chứng theo các version| G[can-i-deploy]
    G --> D[Quyết định triển khai]
```

**Kết quả trong CI report** và **kết quả đã được Broker ghi nhận** nằm ở hai vị trí khác nhau. Nếu thiếu nhánh “publish result” thì CI vẫn có thể xanh nhưng Broker không có bản ghi verification cần thiết.

## 2. Xác minh thành công cục bộ thực sự chứng minh điều gì?

Một bài provider verification cục bộ có thể đọc Pact từ thư mục:

```java
@Provider("inventory-service")
@PactFolder("pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {
    // @State, @BeforeEach và @TestTemplate đặt tại đây.
}
```

Khi provider test chạy, Pact thực hiện các bước ở mức khái niệm:

1. Nạp những interaction thuộc các Pact đã được chọn trong lần chạy.
2. Chuẩn bị dữ liệu cho từng **provider state** nếu interaction yêu cầu.
3. Gửi request theo interaction tới provider đang được kiểm thử.
4. So sánh response thực tế với response kỳ vọng theo matching rules.
5. Ghi kết quả thành công/thất bại vào báo cáo test runner.

Nếu test pass, có thể kết luận **những tương tác thực sự đã được chạy** phù hợp với implementation, cấu hình, dữ liệu và Pact được dùng tại thời điểm đó.

### Giới hạn của kết quả cục bộ

Kết quả cục bộ **không tự chứng minh**:

- Pact đang dùng giống với các Pact mới nhất hoặc Pact của consumer hiện được triển khai.
- Test đã chạy toàn bộ tương tác cần xác minh; selector hoặc filter có thể giới hạn tập kiểm tra.
- Phiên bản provider trong kết quả là đúng commit/artifact sắp được triển khai.
- Broker đã nhận kết quả verification hoặc lưu được bản ghi đầy đủ.
- Những dịch vụ khác đang hoạt động trong staging/production tương thích với artifact sắp triển khai.
- Database, message broker, mạng, quyền truy cập, cấu hình triển khai và toàn bộ hành trình nghiệp vụ đều đúng.

Ví dụ: nhà phát triển sao chép tệp Pact phiên bản cũ vào thư mục `pacts/`. Test `inventory-service` pass với tệp đó, nhưng `order-service` vừa có Pact mới yêu cầu thêm trường `reservationStatus`. Kết quả cục bộ vẫn đúng trong phạm vi **Pact cũ**, nhưng không đưa ra bằng chứng về khả năng tương thích với kỳ vọng mới.

**Nguyên tắc đọc kết quả:** “Pass” luôn phải gắn với câu hỏi “pass với hợp đồng nào, với bản provider nào, bằng cấu hình và dữ liệu nào?”.

## 3. Bằng chứng lưu trên Pact Broker là gì?

Pact Broker không chỉ là nơi tải tệp JSON Pact. Broker còn liên kết dữ liệu tương thích giữa các **participant** (consumer/provider), **phiên bản** và **kết quả provider verification**.

| Dữ liệu | Ý nghĩa | Ví dụ |
|---|---|---|
| Consumer participant | Dịch vụ công bố nhu cầu giao tiếp | `order-service` |
| Consumer version | Phiên bản build/commit đã tạo Pact | `c-7e42a1` |
| Provider participant | Dịch vụ được xác minh | `inventory-service` |
| Provider version | Phiên bản implementation đã thực sự chạy verification | `p-19d6b3` |
| Pact content | Tập tương tác và matching rules consumer kỳ vọng | `GET /api/stock/SKU-42` cần `availableQuantity` kiểu number |
| Verification result | Provider version đã pass/fail đối với nội dung Pact xác định | `p-19d6b3` verified Pact của `c-7e42a1`: PASS |
| Branch/version metadata | Ngữ cảnh chọn phiên bản và theo dõi phát triển | `main` hoặc nhánh tính năng |
| Deployment/release record | Phiên bản participant được ghi nhận là đã triển khai/phát hành ở môi trường | `order-service c-7e42a1` tại `staging` |

Broker sử dụng các mối liên hệ này để xây dựng **ma trận tương thích (Matrix)**. Ma trận có giá trị hơn một dòng “tests passed” vì nó cho biết **bằng chứng áp dụng cho các phiên bản nào**.

### Phân biệt ba thao tác với Broker

**1. Publish Pact:** consumer công bố nội dung hợp đồng cùng consumer version. Đây là việc lưu **kỳ vọng**.

**2. Publish provider verification result:** provider công bố kết quả đã chạy theo hợp đồng cùng provider version. Đây là việc lưu **bằng chứng implementation đáp ứng hay không đáp ứng kỳ vọng**.

**3. Check can-i-deploy:** hệ thống truy vấn bằng chứng cho **phiên bản muốn triển khai** và **môi trường đích**. Đây là việc **đánh giá mức độ tương thích có căn cứ**, không phải tự chạy lại provider verification.

Một Pact đã được publish không có nghĩa provider đã verify. Provider verification pass trên local cũng không tự biến thành kết quả được publish; phải có cấu hình xuất bản thành công.

## 4. So sánh trực tiếp local PASS với Broker evidence

| Tiêu chí | Verification PASS cục bộ | Verification được ghi nhận trên Broker |
|---|---|---|
| Nơi quan sát | Console, JUnit report, log CI hoặc IDE | Pact Broker, Matrix và kết quả truy vấn theo phiên bản |
| Điều cốt lõi | Test runner đã xác minh những interaction được nạp và xử lý thành công | Broker đã liên kết kết quả xác minh với nội dung Pact và provider version |
| Nguồn Pact | Có thể là file local hoặc Broker | Kết quả liên quan các Pact/phiên bản được Broker quản lý |
| Danh tính provider | Cấu hình trong test đang chạy | Participant/provider version tương ứng được ghi nhận |
| Dùng cho developer feedback | Rất hữu ích và thường nhanh | Hữu ích để chia sẻ bằng chứng giữa các pipeline/nhóm |
| Dùng cho quyết định triển khai nhiều dịch vụ | Chưa đủ khi thiếu dữ liệu phiên bản/môi trường | Là đầu vào quan trọng cho `can-i-deploy` |
| Rủi ro nổi bật | File Pact cũ, lọc sai, không chạy interaction, môi trường cục bộ khác CI | Publish sai phiên bản, kết quả cũ, thiếu Pact selector, thiếu record deployment |
| Phụ thuộc Broker sẵn sàng | Có thể không, nếu dùng tệp Pact local | Có, khi công bố hoặc tra cứu kết quả |
| Đảm bảo ngoài phạm vi contract | Không | Không |

Bằng chứng trên Broker vẫn chỉ là **bằng chứng contract verification trong phạm vi tương tác đã chạy**. Lưu kết quả lên Broker không nâng nó thành kiểm thử nghiệp vụ, hiệu năng, security hay end-to-end.

## 5. Ví dụ provider verification trong Spring Boot/JUnit 5

Ví dụ dưới đây minh họa cách chạy verification bằng Pact JVM. `InventoryFixtures` là helper của ứng dụng cần tự triển khai theo repository/database của dự án; cấu hình nguồn Pact và dependency phải tương thích với phiên bản Pact JVM/Spring Boot đang sử dụng.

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
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryFixtures fixtures;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 has available stock")
    void stockAvailable() {
        fixtures.replaceStock("SKU-42", 5);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Vai trò của từng thành phần:

- `@Provider("inventory-service")` định danh participant provider. Nó không khai báo provider version.
- `@PactBroker` chọn cơ chế lấy hợp đồng từ Broker; vẫn phải cấu hình Broker URL, xác thực và selectors/version policy phù hợp.
- `@SpringBootTest(RANDOM_PORT)` khởi động server để thử implementation thực tế.
- `@State` tạo điều kiện dữ liệu cho interaction.
- `@TestTemplate` và Pact extension tạo lượt test tương ứng với interaction.
- `PactVerificationContext.setTarget(...)` chọn địa chỉ HTTP mà verifier sẽ gọi.
- `context.verifyInteraction()` thực hiện xác minh một interaction.

**Quan trọng:** Chỉ có `@PactBroker` và `verifyInteraction()` **không có nghĩa kết quả sẽ được công bố thành công**. Cần cấu hình publish results, cung cấp provider version và quyền ghi phù hợp.

### Ví dụ cấu hình xuất bản trong CI

Một cách thường gặp với Pact JVM là cung cấp các system properties cho test runner:

```properties
pact.verifier.publishResults=true
pact.provider.version=p-19d6b3
pact.provider.branch=main
```

Đây là **ví dụ các thuộc tính cấu hình**, không phải nội dung mặc định cần đưa vào source control. Phiên bản `p-19d6b3` minh họa một build/commit bất biến. CI thực tế phải lấy provider version từ artifact đang kiểm tra và truyền cùng danh tính vào quá trình chạy test.

Để kết quả thực sự xuất hiện trên Broker còn cần:

1. Test tải đúng Pact từ Broker theo selector/branch/version policy đã chọn.
2. Broker URL và thông tin xác thực có hiệu lực; token phải có quyền cần thiết.
3. Provider verification hoàn thành và có kết quả cho các interaction.
4. Công bố kết quả không gặp lỗi mạng, HTTP hoặc quyền truy cập.
5. Provider version khai báo phản ánh **chính xác artifact đã verify**, không phải tên build “latest” được tái sử dụng.

Tùy phiên bản Pact JVM và cách tổ chức Gradle/Maven, chi tiết properties, đường dẫn cấu hình và selector có thể khác. Hãy thống nhất một cơ chế từ CI để tránh mỗi môi trường gắn phiên bản theo cách khác nhau.

## 6. Ví dụ theo dòng thời gian: vì sao cục bộ xanh nhưng chưa đủ?

Giả sử có hai phiên bản consumer và hai phiên bản provider:

- `C1` = `order-service` phiên bản đang chạy tại `staging`; cần trường `availableQuantity`.
- `C2` = phiên bản consumer mới phát triển; ngoài `availableQuantity` còn cần `warehouseCode`.
- `P1` = `inventory-service` cũ; chỉ trả `availableQuantity`.
- `P2` = provider mới; trả cả `availableQuantity` và `warehouseCode`.

Tình huống:

| Mốc | Sự kiện | Kết luận có thể rút ra |
|---|---|---|
| T1 | C1 publish Pact lên Broker | Broker biết kỳ vọng của C1; chưa tự biết provider nào đáp ứng |
| T2 | P1 verify Pact của C1 thành công, publish PASS | Broker có bằng chứng P1 tương thích với nội dung Pact C1 |
| T3 | C2 publish Pact mới thêm `warehouseCode` | Xuất hiện kỳ vọng mới; P1 chưa chắc đáp ứng |
| T4 | Developer chạy P2 local với bản Pact C1 và được PASS | P2 đáp ứng Pact C1 **trong lần chạy đó** |
| T5 | Developer chưa publish result P2, hoặc chưa verify Pact C2 | Broker **chưa có bằng chứng P2 đáp ứng C2** |
| T6 | CI của P2 verify các Pact cần thiết và publish result đúng version | Broker bắt đầu có bằng chứng tương thích P2 với những Pact được xác minh |
| T7 | Pipeline hỏi `can-i-deploy` P2 vào `staging` | Broker đối chiếu P2 với các phiên bản consumer được ghi nhận ở staging |

Một số kết luận thực tế:

- Tại T4, **P2 local xanh với C1** không chứng minh P2 đã đáp ứng **C2**.
- Nếu staging vẫn đang chạy C1, kết quả tương thích cần đánh giá cho P2 → staging dựa trên các phiên bản ở **môi trường đích**, không mặc định là Pact mới nhất trên mọi nhánh.
- Nếu C2 sắp được triển khai cùng P2, cần đánh giá kế hoạch phiên bản tương ứng theo trình tự triển khai đã chọn.
- Một PASS đã lưu cho P1 không áp dụng cho P2; provider version phải đúng.
- Nếu kết quả P2 được công bố nhưng chỉ chứa tương tác C1, Broker vẫn có thể thiếu bằng chứng cho Pact C2.

Điểm khác biệt không nằm ở chỗ test ở local “kém thật” hơn test trên Broker. Khác biệt nằm ở **khả năng nhận diện, chia sẻ và đối chiếu bằng chứng chính xác với phiên bản cần quyết định**.

## 7. can-i-deploy: đọc bằng chứng theo môi trường đích

`can-i-deploy` sử dụng dữ liệu tương thích có trong Pact Broker để hỗ trợ trả lời câu hỏi: **“Participant version này có đủ bằng chứng tương thích với các participant version liên quan trong môi trường được hỏi không?”**

Ví dụ minh họa cú pháp Pact Broker CLI:

```bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version p-19d6b3 \
  --to-environment staging
```

Ví dụ mang tính minh họa; để sử dụng thực tế cần cấu hình Broker URL, thông tin xác thực và chọn đúng phiên bản/môi trường. Lệnh này **không tự chạy lại** JUnit test hay cung cấp bằng chứng mới. Nó truy vấn những kết quả đã được Broker biết.

Ba tình huống cần phân biệt:

1. **Có bằng chứng PASS phù hợp:** các phiên bản được hỏi có kết quả verification tương thích theo Matrix; cổng hợp đồng có thể cho phép triển khai, với điều kiện không có ràng buộc khác từ các participant liên quan.
2. **Có bằng chứng FAIL:** một tương tác bị provider không đáp ứng, nên quyết định triển khai phải xem đó là tín hiệu không tương thích.
3. **Thiếu bằng chứng hoặc môi trường chưa có dữ liệu đáng tin:** Broker không thể tự suy ra PASS chỉ vì developer vừa nhìn thấy terminal xanh; kết quả có thể không xác định/không đủ điều kiện triển khai tùy dữ liệu và cách dùng cổng.

**Thiếu bằng chứng không có nghĩa provider đã sai**. Nó có nghĩa chưa có đủ dữ liệu đáng tin để khẳng định tương thích với các phiên bản cần kiểm tra. Chiến lược an toàn là bổ sung verification và công bố đúng phiên bản, thay vì bỏ qua cổng.

### Vì sao cần ghi nhận deployment?

Nếu không biết staging đang chạy phiên bản consumer nào, Broker khó trả lời chính xác liệu `P2` tương thích với **những phiên bản thực tế đang ở staging** hay không. Sau khi triển khai thành công, pipeline có thể ghi nhận deployment:

```bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version p-19d6b3 \
  --environment staging
```

Lệnh này thể hiện thao tác **ghi nhận đã triển khai**. Chỉ ghi nhận sau khi deployment thực sự hoàn tất theo quy trình; nó **không tự triển khai artifact**. Cách theo dõi release cũng có thể cần thiết cho những kiểu participant không được triển khai theo mô hình dịch vụ liên tục.

Quy trình đúng là sử dụng thông tin được cập nhật của **tất cả participant liên quan**, không chỉ inventory provider, để can-i-deploy đánh giá một cách có ý nghĩa.

## 8. Tách rõ ba cổng trong CI/CD

Có thể thiết kế pipeline với ba cổng riêng:

```mermaid
flowchart TD
    A[Commit provider] --> B[Build + unit/business tests]
    B --> C[Provider verification]
    C --> D{Tương tác đã chọn<br/>verify thành công?}
    D -->|Không| F[Kiểm tra mismatch / state / target]
    D -->|Có| E[Publish verification result<br/>provider version]
    E --> H{Broker ghi nhận<br/>đúng version?}
    H -->|Không| J[Sửa quyền/URL/version/CI]
    H -->|Có| K[can-i-deploy theo staging]
    K --> L{Bằng chứng tương thích<br/>đủ điều kiện?}
    L -->|Không| M[Xác minh bổ sung hoặc sửa contract]
    L -->|Có| N[Triển khai]
    N --> O[Record deployment]
```

Cổng A — **Thực thi:** test runner thực sự chạy những interaction cần thiết; kết quả được báo cáo theo test.

Cổng B — **Công bố:** Broker nhận kết quả với đúng Pact content và provider version; kiểm tra cả lỗi kết nối hoặc quyền ghi.

Cổng C — **Tương thích triển khai:** can-i-deploy dựa trên Matrix và tình trạng môi trường hiện tại. Quyết định cuối vẫn có thể phụ thuộc thêm integration tests, bảo mật, kiểm thử hạ tầng và phê duyệt phát hành.

Không nên dùng câu “provider test passed” làm tên chung cho cả ba cổng. Khi thất bại, cần biết chính xác nó xảy ra ở bước **verification**, **publishing** hay **compatibility decision**.

## 9. Các trạng thái dễ gây hiểu nhầm

### 9.1. PASS cục bộ, publish bị tắt

CI chạy JUnit thành công với Pact được tải từ Broker nhưng `pact.verifier.publishResults` không bật. Kết quả có trong báo cáo test, **Broker không nhất thiết nhận được verification result**.

Cách xử lý: cấu hình xuất bản tại đúng job CI có đủ quyền, gắn provider version và xác nhận Broker đã ghi nhận result.

### 9.2. PASS nhưng gắn sai provider version

CI của commit `p-19d6b3` công bố result dưới tên `main-latest` hoặc một version cũ `p-a41b77`. Broker có thể có một bản ghi PASS, nhưng không chứng minh artifact mới tương thích.

Cách xử lý: dùng version bất biến tương ứng với artifact được kiểm tra, ví dụ commit SHA hoặc build ID duy nhất, và dùng **cùng định danh đó** khi truy vấn can-i-deploy và ghi nhận triển khai.

### 9.3. PASS với tập hợp Pact không phù hợp

Provider CI chỉ xác minh Pact của nhánh `main` mới nhất, bỏ sót consumer cũ đang chạy trong production hoặc Pact từ consumer mới sắp triển khai. Bằng chứng tồn tại nhưng **không đúng các tổ hợp phiên bản cần đánh giá**.

Cách xử lý: cấu hình consumer version selectors theo chiến lược hỗ trợ phiên bản và môi trường; quan sát số interaction thực tế được verify và dùng Matrix để kiểm tra những phiên bản còn liên quan.

### 9.4. PASS khi không có interaction nào chạy

Một cấu hình loader/filter sai có thể dẫn đến việc không có interaction được nạp hoặc được chạy. Một số cách tổ chức test có thể hiển thị build xanh vì không phát sinh test thất bại.

Cách xử lý: coi **số lượng và danh tính interaction được verify** là thông tin vận hành quan trọng. Khi cần, cấu hình pipeline chặn trường hợp không có interaction mong đợi. Đừng coi “không có lỗi” là “đã có xác minh”.

### 9.5. Pending/WIP Pacts làm CI vẫn xanh

Trong quy trình Pact Broker, **pending pacts** và **WIP pacts** hỗ trợ đưa các hợp đồng mới/chưa được provider hỗ trợ vào verification mà không khiến provider pipeline bị khóa bởi một thay đổi consumer chưa phối hợp.

Có thể gặp tình huống:

- Verifier chạy tương tác mới và phát hiện **FAIL**.
- Vì Pact đang ở trạng thái pending theo cơ chế áp dụng, **trạng thái tổng thể của build provider có thể vẫn thành công**.
- Verification result được công bố vẫn phản ánh rằng tương tác **chưa pass**.
- Consumer phiên bản cần tính năng mới **không được kết luận tương thích** chỉ vì provider CI xanh.

Cần đọc **kết quả từng Pact/từng interaction và trạng thái pending**, không chỉ exit code của job. Trạng thái pending là cơ chế phối hợp thay đổi hợp đồng, không phải cách công nhận lỗi không tương thích là đã được sửa.

### 9.6. Provider verification FAIL được công bố

Bản ghi FAIL trên Broker vẫn là bằng chứng hữu ích: nó cho thấy phiên bản provider cụ thể **không đáp ứng** một Pact cụ thể. Công bố kết quả thất bại giúp các nhóm biết rủi ro tương thích và can-i-deploy có dữ liệu để từ chối tổ hợp không phù hợp.

Không nên “xóa” thông tin lỗi bằng việc chỉ publish kết quả xanh của bản cũ. Cần sửa implementation/hợp đồng theo quy trình phối hợp, chạy lại và công bố kết quả cho phiên bản mới đúng.

## 10. Kiểm soát phiên bản và nguồn hợp đồng

Một chiến lược versioning rõ ràng là điều kiện để Broker evidence có nghĩa.

### Consumer version

- Mỗi build consumer tạo hoặc xác nhận hợp đồng phải có định danh phiên bản nhất quán.
- Khi Pact thay đổi, công bố dưới consumer version tương ứng; tránh vô tình ghi đè một version bất biến bằng nội dung khác.
- Branch metadata giúp chọn hợp đồng cho verification nhưng **branch không thay thế version**.
- Ghi nhận những consumer version đã triển khai hoặc phát hành để so sánh đúng tổ hợp.

### Provider version

- Phiên bản provider gắn với **implementation đang chạy test**, không gắn với Pact JSON hoặc với môi trường local.
- Khi phát hành artifact, dùng đúng định danh từng được verify và công bố.
- Một tag như `latest` thay đổi qua thời gian là tham chiếu kém chính xác cho bằng chứng lâu dài.
- Nếu job verify một build nhưng deploy một build khác, dù đều cùng branch, bằng chứng contract không chứng minh artifact sau.

### Nguồn Pact và selectors

Pact provider test có thể đọc từ `@PactFolder` ở local hoặc `@PactBroker` trong pipeline. Hai lựa chọn phục vụ nhu cầu khác nhau.

- **File local:** tiện để phát triển, chẩn đoán và chạy không phụ thuộc Broker. Bằng chứng tự nó không được lưu vào Matrix.
- **Broker:** giúp chọn những Pact được công bố và chia sẻ kết quả verification giữa các nhóm/pipeline.
- **Selectors:** quyết định các phiên bản Pact nào cần xác minh (nhánh chính, phiên bản được triển khai, hợp đồng WIP hoặc những phiên bản khác theo chiến lược nhóm). Chọn sai có thể làm giảm giá trị verification dù matcher hoạt động đúng.

Không nên so sánh “local” và “Broker” như hai mức độ kiểm thử khác nhau về logic matcher: cùng implementation và cùng Pact có thể cho cùng kết quả. Sự khác biệt chính là **quản lý dữ liệu, phạm vi phiên bản và tính chia sẻ của bằng chứng**.

## 11. Bằng chứng Broker có liên quan gì đến thay đổi phá vỡ tích hợp?

Giả sử `inventory-service` thay:

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

thành:

```json
{
  "sku": "SKU-42",
  "stock": 5
}
```

Consumer hiện tại vẫn đọc `availableQuantity`. Nếu provider verification thực sự chạy Pact đó, verifier phải phát hiện response thiếu trường theo kỳ vọng contract. Từ đây có hai khả năng:

1. **Không publish result:** nhóm provider thấy test FAIL trong CI/local nhưng nhóm consumer và cổng triển khai không có bản ghi mới để biết phiên bản provider mới thất bại với Pact nào.
2. **Publish result gắn version:** Broker lưu FAIL cho cặp Pact/provider version liên quan. Việc đánh giá khả năng triển khai có cơ sở từ chối tổ hợp không tương thích; nhóm có thể sửa provider hoặc lên kế hoạch chuyển đổi consumer.

Một phương án triển khai an toàn có thể là provider giữ cả trường cũ và mới trong giai đoạn chuyển tiếp, consumer cập nhật cách đọc và publish Pact mới, sau đó mới loại bỏ trường cũ khi những phiên bản consumer cần trường đó đã ngừng được sử dụng. Broker evidence giúp quản lý **thứ tự phát hành độc lập** theo phiên bản.

Tuy nhiên, việc có bản ghi PASS không bảo đảm dữ liệu tồn kho đúng nghiệp vụ hoặc PostgreSQL đang hoạt động ổn định trong production. Contract test nên được kết hợp với business tests, database/message integration tests và E2E/smoke tests cho các hành trình quan trọng.

## 12. Một quy trình từ máy developer đến staging

### Bước 1 — Developer nhận phản hồi cục bộ

Developer chạy provider verification với một Pact có thể tái lập, chuẩn bị provider state và đọc mismatch rõ ràng. Mục tiêu là sửa endpoint nhanh và có phản hồi khi làm việc.

Thông tin cần lưu ý: Pact nào đã được dùng, interaction nào đã chạy và phiên bản provider đang được test.

### Bước 2 — Consumer công bố kỳ vọng

Consumer CI chạy Pact consumer tests, sau đó publish Pact cùng consumer version. Nếu thay đổi API mà consumer phụ thuộc, phiên bản hợp đồng được công bố cho Broker để provider xác minh.

### Bước 3 — Provider CI chọn Pact liên quan

Provider CI tải những Pact đúng theo selectors, bao gồm các consumer version cần hỗ trợ. Job khởi động provider trong môi trường test có fixture ổn định rồi chạy verification.

Thông tin vận hành hữu ích: số Pact, số interaction, Pact content/consumer version đã được chọn, trạng thái PASS/FAIL và danh tính provider build.

### Bước 4 — Provider CI công bố kết quả

Sau verification, job publish result với provider version và thông tin branch phù hợp. Khi kết nối Broker thất bại hoặc quyền không đủ, đây là **lỗi công bố bằng chứng**, phải được xử lý riêng thay vì coi test runner xanh là đủ.

### Bước 5 — Cổng tương thích trước triển khai

Pipeline chạy `can-i-deploy` với provider version đang định triển khai và môi trường đích. Nếu thiếu dữ liệu tương thích, cần bổ sung bằng chứng hoặc sửa sai chính sách chọn phiên bản; không tự gán kết quả local PASS cho toàn bộ hệ thống.

### Bước 6 — Deploy và record

Sau khi deployment thực sự hoàn tất, cập nhật trạng thái phiên bản đã triển khai lên Broker. Điều này giúp những lần can-i-deploy tiếp theo đối chiếu đúng participant versions đang chạy trong môi trường.

### Bước 7 — Kiểm tra hệ thống sau triển khai

Chạy smoke/E2E hoặc kiểm tra hạ tầng cần thiết: route gateway, credentials, database, Kafka, health checks và một số luồng nghiệp vụ. Đây là bằng chứng bổ sung ngoài Matrix.

## 13. Chẩn đoán kết quả khác nhau giữa local, CI và Broker

| Dấu hiệu | Câu hỏi nên đặt ra | Hướng xử lý |
|---|---|---|
| Local PASS, CI FAIL | Pact, provider state, cấu hình target và phiên bản implementation có giống nhau? | So sánh đầu vào verification, fixture và version; sửa sai khác môi trường |
| CI PASS, Broker không có result | Có bật publishing, cung cấp provider version, token có quyền và network ổn không? | Kiểm tra log xuất bản và cấu hình Broker |
| Broker có PASS nhưng can-i-deploy chưa cho phép | PASS đó gắn version nào? Môi trường đích có participant nào khác? Còn tương tác nào thiếu verification? | Tra Matrix, versions, selectors và deployment records |
| Provider build xanh nhưng Pact mới đang FAIL | Có cơ chế pending/WIP đang áp dụng không? | Đọc từng verification result; sửa interaction trước khi triển khai consumer phụ thuộc |
| PASS với Pact cũ, FAIL với Pact mới | Provider chưa đáp ứng thay đổi consumer hay selection chưa phù hợp? | Phối hợp nâng cấp provider/consumer và test lại |
| Broker result xuất hiện dưới version cũ | CI có ghi sai version hoặc tái sử dụng version không? | Đồng bộ định danh artifact với lệnh verify/publish/deploy |
| Provider PASS trong CI nhưng production lỗi | Đây là lỗi contract, business logic hay cấu hình/hạ tầng? | Chạy integration/smoke/E2E phù hợp, điều tra logs và môi trường |
| Không thấy test invocation | Pact loader/selector có trả về interaction không? | Bổ sung kiểm tra số lượng contract/interaction đã được xác minh |
| Broker từ chối publish | Token, TLS, URL, quyền hoặc outage có vấn đề? | Sửa cấu hình kết nối; tránh lưu secret vào source/test report |

### Một ví dụ điều tra cụ thể

Tình huống: Merge request của `inventory-service` được đánh dấu xanh, nhưng `can-i-deploy` cho biết chưa đủ bằng chứng cho `staging`.

Hướng xử lý tuần tự:

1. Mở báo cáo provider verification và xác định những interaction đã thực sự chạy.
2. Xác định job dùng `@PactFolder` hay `@PactBroker`, selectors lấy từ nguồn nào.
3. Xác minh provider version do job truyền lên có đúng artifact sắp deploy không.
4. Kiểm tra có bật publish result, Broker có nhận request và lưu result cho đúng Pact content không.
5. Kiểm tra staging được ghi nhận đang chạy phiên bản nào của các consumer liên quan.
6. Nếu còn Pact chưa được verify hoặc result thất bại, chạy verification trên đúng phiên bản cần bổ sung.
7. Chạy lại compatibility gate khi Broker đã có đầy đủ dữ liệu; không bỏ qua gate chỉ vì local test xanh.

Đây là phân tích **đường đi của bằng chứng**: test runner, hệ thống lưu trữ, rồi cổng quyết định triển khai.

## 14. Những hiểu lầm phổ biến

**“Pact Broker lưu Pact thì tự biết provider đã pass.”** Sai. Publish Pact chỉ lưu hợp đồng do consumer công bố. Broker cần verification result để biết một provider version đã đáp ứng nội dung hợp đồng nào.

**“Dùng `@PactBroker` thì kết quả luôn tự động publish.”** Sai. Annotation chỉ cấu hình nguồn hợp đồng; công bố kết quả cần tùy chọn publishing, version và quyền ghi hợp lệ.

**“Local test xanh là đủ để gọi `can-i-deploy`.”** Chưa đủ nếu Broker thiếu verification tương ứng. Cổng triển khai phải dựa vào các bằng chứng đã được lưu và liên kết với phiên bản cần hỏi.

**“Có một PASS trên Broker nghĩa là mọi bản provider đều tương thích.”** Sai. Kết quả áp dụng cho nội dung Pact và provider version đã được xác minh; không thể suy từ P1 sang P2 chỉ vì tên participant giống nhau.

**“Cứ xác minh Pact mới nhất là đủ.”** Chưa chắc. Một consumer cũ vẫn còn chạy có thể phụ thuộc cấu trúc cũ. Chính sách selector cần tính đến những phiên bản còn liên quan trong môi trường.

**“Provider CI xanh nghĩa là tất cả tương tác đều PASS.”** Không luôn đúng. Có thể gặp trường hợp không nạp được interaction như kỳ vọng, hoặc pending/WIP pacts khiến trạng thái build không phản ánh đơn giản mọi kết quả chi tiết.

**“Broker evidence thay thế integration test và E2E.”** Sai. Nó tập trung vào sự tương thích hợp đồng; cơ sở dữ liệu, Kafka, gateway, quyền truy cập, hiệu năng và quy tắc nghiệp vụ vẫn cần các bài test khác.

## 15. Checklist nghiệm thu bằng chứng provider verification

Trước khi dùng một kết quả “đã xác minh” để phát hành, hãy trả lời được những câu hỏi sau:

| Câu hỏi | Dấu hiệu chấp nhận |
|---|---|
| Provider đang được xác minh là ai? | `@Provider` trùng với participant provider trong Pact |
| Pact đến từ đâu? | Nguồn Pact được cấu hình rõ; selectors chọn đúng consumer versions cần hỗ trợ |
| Có thực sự verify interaction không? | Báo cáo hiển thị các interaction đã chạy, không chỉ trạng thái build |
| Provider chạy implementation nào? | Version/artifact xác định, target HTTP đúng với server được khởi động |
| Dữ liệu có đáng tin không? | Provider state được chuẩn bị và cô lập cho từng interaction |
| Kết quả có được Broker nhận không? | Publish result hoàn tất, Broker có bản ghi đúng provider version |
| Có kết quả FAIL hoặc pending cần xử lý không? | Báo cáo chi tiết theo từng Pact đã được xem xét; không chỉ nhìn exit code |
| Đang triển khai vào môi trường nào? | Môi trường đích và các participant versions liên quan được Broker biết |
| Compatibility gate đã đánh giá chưa? | `can-i-deploy` được hỏi với đúng version và môi trường |
| Sau triển khai có cập nhật trạng thái không? | Record deployment/release đúng khi sự kiện thực tế hoàn tất |
| Rủi ro ngoài contract đã được kiểm tra chưa? | Có kiểm thử nghiệp vụ/hạ tầng/smoke/E2E phù hợp |

**Ghi nhớ cuối bài:** verification PASS cục bộ là **bằng chứng về việc một lần chạy đã khớp những Pact được nạp**. Verification result được lưu trên Pact Broker là **bằng chứng có thể tra cứu theo nội dung hợp đồng và phiên bản provider**. Chỉ khi kết hợp bằng chứng đó với phiên bản consumer đang liên quan và môi trường đích, `can-i-deploy` mới có cơ sở đánh giá tính tương thích cho một quyết định triển khai. Ba tầng thông tin này phải được bảo toàn xuyên suốt pipeline Java/Spring để phát hiện breaking change trước khi gây lỗi tích hợp.
