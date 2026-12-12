# can-i-deploy và ma trận phiên bản thực sự sẽ giao tiếp

Trong hệ thống nhiều dịch vụ, **một bài provider verification PASS không tự động có nghĩa bản build đó có thể triển khai an toàn**. Kết quả chỉ nói rằng *phiên bản provider được kiểm thử đáp ứng những nội dung Pact đã được xác minh*. Trước khi phát hành, câu hỏi còn lại là: **phiên bản ứng viên sẽ giao tiếp với những phiên bản ứng dụng nào đang chạy hoặc vẫn được hỗ trợ ở môi trường đích, và đã có bằng chứng tương thích cho các cặp đó chưa?**

**Pact Broker `can-i-deploy`** giúp trả lời câu hỏi ấy bằng cách sử dụng các Pact đã công bố, kết quả provider verification, phiên bản ứng dụng và bản ghi deployment/release. Thay vì hỏi “bản mới nhất có xanh không?”, ta đánh giá **ma trận tương thích của đúng những application versions liên quan đến lần triển khai dự kiến**.

Bài học thuộc chương **Triển khai tương thích** trong module thực hành kiểm thử hợp đồng bằng Java/Spring, Pact, Pact Broker và Spring Cloud Contract. Ta sẽ xây một ma trận consumer–provider cụ thể, phân biệt PASS/FAIL/thiếu bằng chứng, thiết kế lệnh `can-i-deploy` và pipeline CI/CD, xử lý các phiên bản mobile đã phát hành, rolling deployment, pending Pact và những giới hạn của kết luận “safe to deploy”.

## 1. Vì sao “provider test xanh” vẫn chưa đủ?

Giả sử `order-service` cung cấp HTTP API cho:

- `checkout-web`, ứng dụng web được triển khai tập trung.
- `checkout-mobile`, ứng dụng di động có nhiều phiên bản còn được người dùng sử dụng.
- `admin-console`, công cụ quản trị đang chạy tại production.

Đội provider chuẩn bị thay `order-service P51` bằng `P52`. Trong CI, `P52` verify thành công Pact mới nhất của `checkout-web` trên nhánh `main`. Nhưng production đang chạy một phiên bản `checkout-web` cũ hơn và mobile `M14` vẫn yêu cầu trường `orderId` mà `P52` vừa bỏ.

Khi ấy ta có:

```text
P52 + Pact checkout-web mới nhất trên main: PASS
P52 + Pact checkout-mobile M14 đang được hỗ trợ: FAIL

Kết luận:
  "Provider CI có một bài test PASS"        -> ĐÚNG
  "P52 an toàn để deploy vào production"     -> KHÔNG ĐƯỢC KẾT LUẬN
```

Vấn đề không chỉ ở việc viết đủ test, mà ở việc **chọn đúng những hợp đồng còn có hiệu lực và liên kết kết quả với những phiên bản thực sự sẽ tương tác**.

## 2. Những “version” cần phân biệt trước khi lập ma trận

| Loại thông tin | Ví dụ | Vai trò |
|---|---|---|
| **Consumer application version** | `checkout-web C24` | Phiên bản client đã tạo Pact và có thể đang sử dụng API |
| **Provider application version** | `order-service P52` | Phiên bản provider đang được xác minh và cân nhắc triển khai |
| **Pact content** | Contract A: cần `orderId` và `status` | Nội dung tương tác và matching rules của một consumer |
| **Verification result** | `P52` với Contract A: FAIL | Bằng chứng provider version đáp ứng hoặc không đáp ứng nội dung Pact |
| **Deployment** | `checkout-web C24` đang ở `production` | Phiên bản hiện được ghi nhận là chạy trong một môi trường |
| **Release** | `checkout-mobile M14` còn hỗ trợ | Phiên bản đã phát hành, vẫn cần tương thích với provider |
| **Branch** | `main`, `release/2.x` | Nhánh phát triển để tìm Pact hoặc báo metadata, không phải bản build bất biến |
| **Environment** | `staging`, `production` | Phạm vi phiên bản đang/được dự tính chạy cùng nhau |

**Pact Specification V3/V4** là phiên bản định dạng tệp Pact; nó **không** thay thế application version khi gọi `can-i-deploy`. Tương tự, `latest` hoặc tên nhánh `main` không đủ để định danh chính xác bản binary cần phát hành.

Mỗi version nên có định danh ổn định, ví dụ commit SHA, build ID/artifact version bất biến hoặc digest phù hợp. Nếu build P52 đã được verify, pipeline phải tiếp tục dùng **chính P52** khi đánh giá tương thích, triển khai và ghi nhận deployment.

## 3. “Ma trận phiên bản thực sự sẽ giao tiếp” trông như thế nào?

Giả sử hệ thống đang ghi nhận các phiên bản sau:

| Ứng dụng | Phiên bản | Trạng thái | Có khả năng giao tiếp với order-service? |
|---|---|---|---|
| `checkout-web` | `C24` | Deployed ở production | Có |
| `checkout-mobile` | `M14` | Released, còn hỗ trợ | Có |
| `checkout-mobile` | `M15` | Released, còn hỗ trợ | Có |
| `admin-console` | `A7` | Deployed ở production | Có |
| `checkout-web` | `C25` | Chỉ ở nhánh main, chưa deploy | Có thể trong tương lai; chưa phải consumer production hiện tại |

Đội provider muốn đưa `order-service P52` lên production. Các **cặp thực sự cần có bằng chứng**, theo phạm vi ví dụ, là:

| Consumer version có hiệu lực | Pact yêu cầu | `order-service P51` | `order-service P52` |
|---|---|---|---|
| `checkout-web C24` | Pact A: `GET /orders` | PASS | PASS |
| `checkout-mobile M14` | Pact B: cần `orderId` | PASS | **FAIL** |
| `checkout-mobile M15` | Pact C: đọc `status` mới | PASS | PASS |
| `admin-console A7` | Pact D: hủy đơn | PASS | **Chưa có kết quả** |

Đây là **ma trận minh họa**, không phải dữ liệu thực từ Broker. Từ đó:

- `P51` có bằng chứng PASS với bốn nội dung Pact trong bảng.
- `P52` **không tương thích** với Pact B của mobile M14.
- `P52` **chưa có bằng chứng** cho Pact D của admin A7; không được suy ra PASS.
- Kết quả `P52` với `C25` trên main, nếu có, **không thay thế** bằng chứng dành cho `C24` hoặc `M14` đang có hiệu lực.

**Điểm cốt lõi:** một hàng là *một nhu cầu giao tiếp đang được một phiên bản consumer sử dụng*. Một cột là *phiên bản provider cụ thể*. Ô ma trận dựa vào **verification evidence cho nội dung hợp đồng tương ứng**, không dựa vào mức lớn/nhỏ của số version.

## 4. Ma trận không phải tích Descartes của mọi dịch vụ

Không phải mọi ứng dụng trong hệ thống đều giao tiếp trực tiếp với mọi ứng dụng khác. Ma trận có ý nghĩa khi mô tả **các quan hệ consumer → provider đã được biết và có hợp đồng**.

```mermaid
flowchart LR
    W[checkout-web C24] -->|Pact A| O[order-service P52]
    M1[checkout-mobile M14] -->|Pact B| O
    M2[checkout-mobile M15] -->|Pact C| O
    AD[admin-console A7] -->|Pact D| O
    O -->|Pact khác nếu order là consumer| I[inventory-service I8]
```

Trong ví dụ, không cần verify `checkout-web` với `inventory-service` nếu hai ứng dụng không có quan hệ contract trực tiếp; nhưng nếu `order-service` còn là **consumer của inventory-service**, việc thay đổi `order-service` có thể ảnh hưởng cả phía downstream. Khi đó phải đánh giá thêm các quan hệ contract liên quan theo chiến lược deploy của hệ thống.

Broker xây dựng quan hệ dựa trên **những Pact và bản ghi đã được công bố**. Nếu một luồng HTTP/message thực tế chưa được mô tả thành Pact, nó có thể không xuất hiện trong ma trận. Do đó một câu trả lời cho phép triển khai **chỉ có ý nghĩa trong phạm vi giao tiếp đã được mô hình hóa và dữ liệu Broker đủ mới**.

## 5. `can-i-deploy` thực sự làm gì?

Ở mức khái niệm, `can-i-deploy` trả lời:

> Với application version X dự định triển khai hoặc phát hành vào môi trường Y, các phiên bản ứng dụng đối tác có liên quan tại Y có bằng chứng hợp đồng tương thích với X hay không?

Để trả lời, Pact Broker cần biết:

1. **Version ứng viên**: ví dụ `order-service P52`.
2. **Môi trường đích hoặc các phiên bản đối tác xác định**: ví dụ `production`.
3. **Pact interactions/content** mà các consumer versions liên quan đã công bố.
4. **Provider verification results** gắn với phiên bản provider thích hợp.
5. **Deployment/release records** đủ chính xác để xác định những phiên bản đang hoặc còn được sử dụng.

`can-i-deploy` **không chạy Spring application**, không tạo provider state và không tự gửi HTTP request. Nó **tra cứu, tổng hợp và đánh giá bằng chứng** đã được các pipeline công bố trước đó.

```mermaid
flowchart TD
    A[Ứng viên order-service P52] --> B[Pact Broker can-i-deploy]
    C[Production deployments / supported releases] --> B
    D[Pact content + verification results] --> B
    B --> E{Đủ bằng chứng tương thích?}
    E -->|Có| F[Cho phép tiếp tục chính sách deploy]
    E -->|Không tương thích| G[Chặn: có FAIL]
    E -->|Chưa đủ bằng chứng| H[Chặn hoặc chờ verification]
```

### Ba trạng thái cần phân biệt

| Trạng thái quan sát | Ý nghĩa | Hành động đúng |
|---|---|---|
| **Compatible / YES** | Có bằng chứng cần thiết cho các quan hệ và phiên bản được đánh giá | Có thể tiếp tục các gate phát hành khác |
| **Incompatible / NO** | Có kết quả không tương thích liên quan | Sửa provider hoặc consumer, verify lại và công bố kết quả mới |
| **Unknown / thiếu bằng chứng** | Thiếu kết quả verification hoặc thông tin quan hệ/version cần thiết | Chạy đúng test, publish evidence hoặc sửa deployment/release tracking |

Đây là **các tình huống logic**; tên trạng thái, thông điệp và exit code thực tế tùy phiên bản Broker CLI/API. CI phải thiết kế theo nguyên tắc **fail closed khi thiếu bằng chứng bắt buộc**. Trả lời “không biết” không tương đương “không có vấn đề”.

## 6. Dữ liệu nào làm nên một ô PASS trong ma trận?

Một ô `P52 × Pact A = PASS` chỉ đáng tin khi:

- Consumer test đã sinh **Pact A từ client/handler thật** và publish gắn đúng consumer application version.
- Provider verification đã tải Pact A hoặc nội dung tương ứng từ Broker, chạy trên **order-service P52 thật** với provider states/fixture phù hợp.
- Verifier đã so status, headers, body và matching rules; không chỉ kiểm tra một stub tự dựng.
- Verification result được publish thành công lên **đúng Broker**, gắn với **provider version P52**.
- Broker có đủ thông tin để liên hệ Pact content với phiên bản consumer cần xét.

Hai consumer versions có thể tạo **cùng nội dung Pact**. Broker có thể tận dụng mối liên hệ theo nội dung để không phải xem chúng như hai hợp đồng hành vi khác nhau. Nhưng phiên bản ứng dụng và trạng thái deployed/released vẫn là thông tin riêng; **không vì thấy một file Pact mà suy ra chỉ có một consumer version đang dùng nó**.

Một result PASS của **P51** không mặc nhiên chứng minh **P52** PASS. Tương tự, một result PASS của P52 với **Pact mới nhất** không tự trả lời compatibility với một Pact cũ còn được client M14 dùng.

## 7. Phân biệt deployed, released và latest on main

Để xác định các hàng trong ma trận, phải tách ba trạng thái:

| Loại phiên bản | Ý nghĩa | Ví dụ | Cần xét khi nào? |
|---|---|---|---|
| **Deployed** | Phiên bản đang chạy tại môi trường được Broker ghi nhận | `checkout-web C24` ở production | Khi kiểm tra triển khai có thể ảnh hưởng phiên bản này |
| **Released** | Phiên bản đã phát hành ra bên ngoài và vẫn cần được hỗ trợ | `checkout-mobile M14` | Khi phiên bản có thể tiếp tục gọi backend dù đã có bản mới |
| **Latest on main** | Phiên bản/Pact mới nhất trên nhánh phát triển chính | `checkout-web C25` chưa deploy | Khi cần phát hiện yêu cầu tương lai, không thay thế bản đang chạy |

Đối với web/backend, pipeline thường **record deployment** sau khi deploy thành công. Đối với mobile/desktop/SDK, pipeline hoặc release process **record release** và sau đó **kết thúc hỗ trợ** khi version thật sự không còn cần được bảo vệ. Một phiên bản mobile M14 có thể còn active rất lâu sau khi M15 phát hành.

Nếu chỉ chọn `mainBranch` khi verify provider, có nguy cơ bỏ sót M14. Nếu chỉ chọn `deployedOrReleased` mà không lấy các Pact tương lai, có thể bỏ lỡ cơ hội phát hiện sớm hợp đồng mới trên main. **Hai nhóm selector phục vụ hai mục tiêu bổ sung, không thay thế nhau.**

## 8. Ghi nhận môi trường để Broker hiểu thực tế triển khai

Broker không tự quan sát được phiên bản đang chạy trong Kubernetes, VM, App Store hay máy khách. CI/CD hoặc release automation phải công bố những sự kiện vòng đời chính xác.

Ví dụ các lệnh **minh họa** theo Pact Broker CLI:

```bash
# Sau khi checkout-web C24 deploy thành công:
pact-broker record-deployment \
  --pacticipant checkout-web \
  --version C24 \
  --environment production

# Khi mobile M14 được phát hành và cần tiếp tục hỗ trợ:
pact-broker record-release \
  --pacticipant checkout-mobile \
  --version M14 \
  --environment production

# Khi mobile M14 chính thức hết hỗ trợ:
pact-broker record-support-ended \
  --pacticipant checkout-mobile \
  --version M14 \
  --environment production
```

Các lệnh chưa được thực thi, và cú pháp/options phải được đối chiếu với **Pact Broker CLI/Broker version** được tổ chức sử dụng. Cần cấu hình xác thực Broker an toàn, định nghĩa environment có chủ đích và dùng đúng **application version đã publish Pact**.

**Không ghi deployment trước khi deploy thực tế hoàn tất.** Nếu một deployment thất bại nhưng Broker đã được cập nhật là P52 đang chạy production, lần tính ma trận sau có thể nhìn nhầm phiên bản đối tác. Sau khi triển khai thành công, ghi nhận version thực đã đưa lên; nếu rollback, phải cập nhật lại deployment tracking cho đúng trạng thái hiện tại.

### Released không tự mất hiệu lực khi có bản mới

Phát hành M15 không có nghĩa M14 đã biến mất khỏi thiết bị khách hàng. Nếu M14 vẫn còn hỗ trợ, hợp đồng của M14 vẫn cần được xét. Chỉ ghi `record-support-ended` theo chính sách sản phẩm và dữ liệu sử dụng thực, không làm thao tác này để “dọn” hàng FAIL khỏi ma trận.

## 9. Chọn Pact khi chạy provider verification

Trước khi hỏi `can-i-deploy`, provider CI thường chọn Pact để kiểm tra. Một chiến lược phổ biến là lấy các Pact của **consumer versions đang deployed hoặc released**, bổ sung Pact trên main branch để phát hiện sớm thay đổi.

Biểu diễn ý nghĩa selector:

```json
{
  "consumerVersionSelectors": [
    { "deployedOrReleased": true },
    { "mainBranch": true }
  ]
}
```

Đây là ví dụ ở **mức cấu hình/ý nghĩa**, không phải payload hoàn chỉnh áp dụng cho mọi API hoặc SDK version. Khi dùng đúng cơ chế hỗ trợ, selector lấy **hợp các Pact** đáp ứng từng điều kiện, không yêu cầu một version vừa deployed vừa là latest main.

Lựa chọn này trả lời *“provider version mới có đáp ứng các nhu cầu hiện hữu và sắp tới không?”*. Còn `can-i-deploy --to-environment production` tập trung vào **quan hệ cần thiết của môi trường mục tiêu** theo dữ liệu Broker; đó là câu hỏi có phạm vi khác.

Nếu provider CI không chọn được Pact nào vì chưa record deployment, token thiếu quyền, consumer chưa publish hoặc selector sai, cần **báo thiếu coverage**. Một test suite chạy **0 interaction** không tạo bằng chứng rằng provider tương thích với production.

## 10. Ví dụ Spring Boot và Pact JUnit 5 trước bước can-i-deploy

Provider `order-service` có thể dùng Pact JVM JUnit 5 để verify hợp đồng từ Broker. Khung Spring Boot:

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

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("order-service")
@PactBroker(
    url = "https://broker.example.invalid",
    consumerVersionSelectors = {
        @VersionSelector(deployedOrReleased = "true"),
        @VersionSelector(mainBranch = "true")
    },
    enablePendingPacts = "true"
)
class OrderProviderContractTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order O-700 exists")
    void existingOrder() {
        // Chuẩn bị order O-700 qua fixture/repository trong DB test.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

**Đây là bộ khung giải thích luồng, không phải lớp test có thể chạy ngay.** Cần bổ sung Spring test fixture, database, Pact JVM dependency và cấu hình bảo mật Broker. `example.invalid` là domain ví dụ; không gọi được. Tên annotation/thuộc tính selector và cách bật pending phụ thuộc **phiên bản Pact JVM/Broker hỗ trợ**; cần đối chiếu phiên bản dự án. Phải bảo đảm `@State` thực sự chuẩn bị dữ liệu trước HTTP request; không để method rỗng như chú thích khi chạy dự án thật.

Giá trị quan trọng ở đây:

- `@Provider("order-service")` là tên pacticipant của **dịch vụ**, không phải provider version.
- `@PactBroker` chọn Pact từ đúng nguồn và selector.
- `@State` chuẩn bị tiền điều kiện cần cho từng interaction.
- `HttpTestTarget` trỏ đến **provider Spring thật**, không mock lại chính `order-service`.
- `@TestTemplate` thực thi verifier và so nội dung contract.

Sau lượt test, kết quả cần được **publish dưới version P52** (chính build đang test), thì `can-i-deploy` mới có dữ liệu đúng cho P52.

## 11. Công bố verification result dưới đúng provider version

Ở các phiên bản Pact JVM hỗ trợ, các JVM system properties thường dùng trong provider CI là:

```text
pact.verifier.publishResults = true
pact.provider.version        = P52
pact.provider.branch         = main
```

`P52` ở đây là định danh ví dụ của artifact/commit đã được chạy verify; `main` chỉ là metadata nhánh. Trong dự án thật, CI lấy provider version từ **commit đã checkout hoặc artifact bất biến**, không đọc lại HEAD của nhánh sau khi build/test vì branch có thể di chuyển.

Ví dụ ý định cấu hình Maven:

```bash
mvn -B test \
  -Dtest=OrderProviderContractTest \
  -Dpact.verifier.publishResults=true \
  -Dpact.provider.version="$PROVIDER_VERSION" \
  -Dpact.provider.branch="$PROVIDER_BRANCH"
```

Lệnh chỉ minh họa, không được chạy trong bài này; quoting/biến môi trường tùy shell và CI runner. Trong Gradle, phải đưa system properties đến **JVM chạy bài Pact provider tests**, không chỉ đặt biến môi trường tại build orchestrator rồi mặc định Pact verifier nhận được. Token Broker nên lưu trong CI secret manager, không hard-code vào mã nguồn/log.

Một verification PASS trên máy nhưng **chưa publish lên Broker** không thể thay thế bản ghi evidence mà `can-i-deploy` cần. Một result PASS publish dưới **P51** cũng không phải bằng chứng cho **P52**.

## 12. Gọi `can-i-deploy` ở đúng thời điểm trong pipeline

Khi các verification results đã có trên Broker và pipeline chuẩn bị deploy P52 tới production, có thể dùng Pact Broker CLI:

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$PROVIDER_VERSION" \
  --to-environment production
```

`PROVIDER_VERSION` phải là **version của đúng artifact chuẩn bị triển khai**. Đây là **lệnh ví dụ**; trước khi áp dụng hãy kiểm tra Pact Broker CLI version, xác thực và tên môi trường tổ chức thực sự dùng.

Quy trình đề xuất ở mức chức năng:

```text
1. Consumer C24/M14/M15/A7 đã có Pact và deployment/release record.
2. Provider CI build order-service P52 từ commit bất biến.
3. Provider verifier đọc các Pact có hiệu lực và chạy HTTP tests.
4. Publish verification results dưới provider version P52.
5. Nếu phạm vi verification chưa đủ hoặc thiếu result, điều tra.
6. Gọi can-i-deploy(order-service, P52, production).
7. Chỉ khi gate tương thích và các kiểm tra phát hành khác PASS:
      deploy chính artifact P52.
8. Sau khi deploy P52 thật sự thành công:
      record-deployment(order-service, P52, production).
```

Ví dụ lệnh ghi deployment sau thành công:

```bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$PROVIDER_VERSION" \
  --environment production
```

**Không đảo thứ tự:** record-deployment không được dùng như bước dự báo “sắp deploy” để làm cho ma trận có vẻ đủ. Nếu gate chưa có evidence, phải chạy/publish verification hoặc sửa dữ liệu đầu vào, không tự ghi deployment giả.

### Tại sao phải dùng cùng một version ở ba nơi?

```text
Build artifact version       : P52
Published verifier result   : P52
Can-I-Deploy candidate      : P52
Actual deployed version     : P52
Recorded deployment version : P52
```

Nếu một hàng là P51 hoặc P53, chuỗi bằng chứng đã bị đứt. Một job deploy lấy image tag `latest` có thể kéo binary khác với binary được verify; nên sử dụng artifact digest/tag bất biến mà pipeline đã xây và kiểm tra.

## 13. Phân tích ba tình huống YES, FAIL và UNKNOWN

### Tình huống A — Các cặp có hiệu lực đều PASS

Giả sử provider P53 đã được sửa để đáp ứng M14 và Pact A/B/C/D đều có result PASS với P53. Bản ghi deployment/release đã đầy đủ, không thiếu Pact quan trọng.

Khi đánh giá P53 vào production, Broker có cơ sở để trả kết quả **tương thích** trong phạm vi dữ liệu và các cặp được đánh giá. Pipeline vẫn cần chạy security/migration/integration tests, nhưng contract gate có thể tiếp tục.

### Tình huống B — Có cặp FAIL

Provider P52 bỏ `orderId` nhưng checkout-mobile M14 còn cần field đó. `P52 × Pact M14 = FAIL`. Đây không phải “phiên bản M14 cũ nên bỏ qua”; chừng nào M14 còn được hỗ trợ, bản provider mới cần xem xét yêu cầu đó.

Các lựa chọn là **sửa P52 để hỗ trợ M14**, phát hành thay đổi consumer tương thích hoặc thực hiện quy trình kết thúc hỗ trợ M14 hợp lệ. **Không xóa Pact, sửa result thủ công hoặc ghi support-ended trước thực tế** để biến FAIL thành YES.

### Tình huống C — Chưa có result

`admin-console A7` đang ở production nhưng `P52 × Pact D` chưa được verify, hoặc provider result bị upload sang một Broker khác. Khi đó không thể tuyên bố tương thích.

Cần điều tra: Pact D có được publish và selected không; verifier có thực thi tương tác không; result gắn đúng P52 không; thông tin deployment có chính xác không. **“Thiếu result” khác “provider trả response sai”**; hành động sửa cũng khác nhau.

## 14. Pending và WIP Pact có thay đổi kết quả cổng triển khai không?

Pact Broker có các cơ chế hỗ trợ phối hợp thay đổi như **pending** và **WIP**:

- **Pending Pact**: khi consumer đưa ra yêu cầu mới mà provider chưa từng được xác minh thành công trong phạm vi liên quan, việc provider verification FAIL có thể được cấu hình để **không làm đỏ build ngay** trong một số trường hợp. Nhưng FAIL vẫn được ghi nhận là **chưa tương thích**.
- **WIP Pact**: cho phép chọn bổ sung những Pact đang phát triển theo điều kiện Broker/Verifier, giúp provider kiểm tra sớm nhu cầu mới. Nó không đồng nghĩa với consumer đã deploy hoặc released.

Ví dụ `checkout-web C25` chưa deploy, Pact mới đòi `deliveryWindow`. Provider P52 verify Pact C25 FAIL nhưng qua cơ chế pending CI vẫn tiếp tục; Pact C24 đang production vẫn PASS. Điều này giúp đội phát triển không bị chặn liên tục bởi thay đổi tương lai, **nhưng không cho phép C25 deploy** nếu khi đó cặp phiên bản vẫn thiếu compatibility evidence.

**Ba tín hiệu phải tách riêng:**

1. **Verification result:** PASS hay FAIL cho một interaction/Pact.
2. **Provider CI exit status:** có thể chịu chính sách pending.
3. **`can-i-deploy` decision:** có đủ bằng chứng tương thích cho các version thực sự sẽ cùng chạy không.

Không dùng “build xanh khi pending FAIL” như bằng chứng rằng mọi deployment đã an toàn.

## 15. Ma trận thay đổi theo môi trường và thời điểm

Một kết quả `can-i-deploy` cho **production** không nhất thiết giống **staging**:

| Môi trường | Consumer versions minh họa | Ý nghĩa |
|---|---|---|
| `staging` | `checkout-web C25`, `admin-console A8` | Có thể kiểm tra nhu cầu mới |
| `production` | `checkout-web C24`, `admin-console A7`, mobile `M14/M15` | Phải bảo vệ các phiên bản đang dùng/còn hỗ trợ |

Vì vậy, câu hỏi `can-i-deploy(order-service, P52, staging)` và `can-i-deploy(order-service, P52, production)` có thể cho kết quả khác nhau. Việc P52 vượt qua staging không tự chứng minh đã đáp ứng mobile M14 còn chạy với production.

### Ma trận cũng đổi theo thời gian

Giả sử `can-i-deploy` được gọi lúc 10:00 và trả YES; đến 10:10 một consumer mới được deploy trước khi provider deploy, hoặc mobile release mới xuất hiện. **Tập các phiên bản thực sự sẽ giao tiếp đã thay đổi**. Vì thế nên gọi gate **gần thời điểm triển khai**, dựa trên Broker records hiện hành và quy trình phối hợp triển khai rõ ràng, không dùng mãi kết quả cũ.

Nếu nhiều đội deploy đồng thời, cần thiết kế cơ chế phối hợp/serialization thích hợp. `can-i-deploy` không tự tạo một “khóa” để ngăn mọi ứng dụng khác triển khai trong khoảng giữa lúc kiểm tra và lúc deploy.

## 16. Mobile release, rolling update và các phiên bản cùng tồn tại

### Mobile: nhiều phiên bản vẫn được hỗ trợ

Giả sử M14 và M15 đều được phát hành và còn người dùng. Chỉ kiểm tra Pact của M15 vì “mới nhất” sẽ bỏ sót một phần tương thích cần thiết. Phải lưu **record-release** và **record-support-ended** nhất quán với chính sách hỗ trợ. Những client offline, cài đặt lâu hoặc phân phối theo kênh khác nhau có thể làm cửa sổ tương thích dài hơn vòng đời một bản web.

### Rolling/blue-green: nhiều phiên bản web/backend cùng hoạt động

Trong lúc rolling deployment `checkout-web C24 → C25`, một số instance có thể tiếp tục phục vụ request dưới C24. Nếu tracking chỉ ghi C25 mà mặc định C24 biến mất trong khi C24 vẫn còn nhận lưu lượng, ma trận có thể **thiếu một cặp đang giao tiếp**. Cần tổ chức quá trình rollout và cập nhật deployment records theo khả năng Broker và topology thực tế.

Với provider `order-service P51 → P52`, quá trình triển khai cũng có thể khiến **P51 và P52 cùng phục vụ traffic** trong một giai đoạn. Điều kiện an toàn khi ấy có thể cần xem xét **cả hai phiên bản provider** với những consumer versions cùng tồn tại, thay vì chỉ nhìn P52 tại thời điểm rollout hoàn tất.

**Không có công cụ nào tự suy ra chính xác mọi đường đi của traffic nếu kiến trúc deployment/route chưa được phản ánh vào dữ liệu dùng cho gate.** Đặt mục tiêu compatibility rõ theo môi trường và tiến trình rollout là trách nhiệm kiến trúc/CI/CD.

## 17. Trường hợp order-service vừa là provider vừa là consumer

Một ứng dụng có thể cung cấp API cho checkout, đồng thời gọi API của inventory:

```text
checkout-web C24  ->  order-service P52  ->  inventory-service I8
   consumer            provider+consumer       provider
```

Khi deploy P52, cần lưu ý hai ranh giới:

1. **Checkout → Order:** P52 có đáp ứng Pact của các phiên bản checkout đang chạy không?
2. **Order → Inventory:** P52, trong vai trò consumer, có yêu cầu tương thích với phiên bản inventory đang chạy không?

Mỗi ranh giới có thể có Pact và kết quả verification riêng. `can-i-deploy` dựa trên những quan hệ Pact mà Broker biết để đánh giá compatibility của version ứng viên với các participant liên quan trong môi trường đích. Nếu inventory chưa có Pact hoặc deployment record phù hợp, không được suy ra toàn tuyến an toàn chỉ nhờ PASS ở ranh giới Checkout → Order.

Với event/message contracts, việc tương thích body/metadata cũng không chứng minh ordering, delivery, ack hoặc exactly-once runtime. Vẫn cần integration/failure tests cho các bảo đảm hạ tầng.

## 18. Những điều `can-i-deploy` không chứng minh

Một kết quả YES có giá trị, nhưng có phạm vi giới hạn:

| Điều cần bảo vệ | Pact/`can-i-deploy` hỗ trợ gì? | Kiểm tra bổ sung |
|---|---|---|
| Request/response tương thích | Đánh giá dựa trên các Pact đã verify và version có hiệu lực | Integration/E2E test cho luồng không có Pact |
| Mọi endpoint/API đều không đổi | **Không**, chỉ interaction đã có hợp đồng | API regression và coverage review |
| Database migration an toàn | Không | Migration, rollback và dữ liệu thực tế |
| Auth/permission chính xác trong production | Chỉ trong phạm vi Pact nếu có mô tả và setup | Security, config, smoke tests |
| Tải cao và độ trễ | Không | Performance/load testing |
| Message delivery, retry, ordering | Không qua Pact content đơn thuần | Broker integration/failure tests |
| Rolling deployment an toàn | Chỉ theo dữ liệu version/quan hệ đã ghi nhận | Rollout checks và quan sát traffic |
| Không có consumer ngoài hệ thống Pact | Không thể tự khám phá | Inventory of consumers và observability |

Nếu một service có “shadow consumer” chưa công bố Pact, Broker có thể không có hàng ma trận tương ứng. Một YES không phải là lời hứa rằng **mọi người dùng và mọi cấu hình production** đều tương thích.

Vì vậy, nên xem `can-i-deploy` là **contract compatibility gate**, một trong nhiều gate của quy trình phát hành.

## 19. Anti-pattern và quy trình chẩn đoán

| Triệu chứng hoặc anti-pattern | Nguyên nhân thường gặp | Cách sửa |
|---|---|---|
| `can-i-deploy` báo unknown dù provider test PASS | Result chưa publish, sai provider version hoặc Pact chưa được chọn | Xem Broker verification records theo đúng version |
| Gate YES nhưng production lỗi với consumer cũ | Consumer cũ chưa publish Pact hoặc thiếu deployment/release record | Bổ sung dữ liệu và coverage, không chỉ đổi selector |
| Chỉ check bản mới nhất trên `main` | C24/M14 còn dùng bị bỏ qua | Record deployment/release, chọn đúng tập version có hiệu lực |
| Dùng `latest` làm version ứng viên | Không đại diện binary bất biến | Dùng commit SHA/artifact identity |
| Verify P52, deploy P53 | Gate áp dụng sai artifact | Giữ cùng version từ build đến deploy |
| Bản pending FAIL nhưng job xanh | Pending policy không làm đỏ build | Xem result thực, gọi deployment gate đúng cặp |
| `0 interaction` nhưng ghi “verification PASS” | Selector sai hoặc consumer chưa publish | Kiểm tra discovery và fail khi coverage kỳ vọng trống |
| Mobile M14 còn hỗ trợ nhưng bị bỏ khỏi matrix | Đã record-support-ended quá sớm | Sửa quy trình release tracking theo thực tế |
| C25 mới deploy nhưng Broker vẫn hiển thị C24 | Job quên record-deployment sau thành công | Cập nhật deployment tracking đúng version |
| CI publish kết quả lên Broker khác | URL/token môi trường không thống nhất | Đồng bộ nguồn Pact và verification result |
| Gate cho staging được dùng làm gate production | Môi trường đích có phiên bản đối tác khác | Gọi `can-i-deploy` với target environment chính xác |
| Provider có downstream contract chưa được mô hình hóa | Ma trận thiếu một ranh giới thực tế | Bổ sung Pact cho quan hệ consumer–provider đó |

Quy trình điều tra nên theo thứ tự:

1. **Ứng viên là version nào?** So checkout commit, image digest và tham số CLI.
2. **Môi trường có những app versions nào?** Đối chiếu deployment/release tracking với thực tế.
3. **Pact nào đã được publish?** Consumer versions có Pact tương ứng không?
4. **Result nào đã được publish?** Có bản ghi đúng provider version và Pact content không?
5. **PASS, FAIL hay UNKNOWN?** Đừng gộp “thiếu dữ liệu” thành lỗi API.
6. **Có policy pending/WIP hoặc rollout đặc biệt?** Tách CI build status khỏi trạng thái compatibility.

## 20. Liên hệ Spring Cloud Contract

Trong **Pact**, consumer tests tạo Pact, Pact Broker lưu các quan hệ phiên bản và kết quả xác minh, sau đó `can-i-deploy` dùng dữ liệu này để đánh giá các phiên bản dự định cùng chạy.

**Spring Cloud Contract** thường dùng contract DSL để sinh provider tests và stub artifacts có version trong hệ thống build/repository. Nó không tự triển khai ma trận Pact Broker chỉ vì cùng thuộc nhóm “contract testing”; nếu muốn cổng triển khai dựa trên những consumer/provider versions đang hoạt động, tổ chức phải có quy trình ghi nhận tương thích tương đương hoặc kết hợp công cụ một cách có chủ đích.

Điểm chung: **không nên deploy binary khác binary đã verify**, và một stub/hợp đồng mới nhất không đủ chứng minh toàn bộ consumer cũ vẫn được hỗ trợ. Điểm khác: `can-i-deploy` là workflow dựa trên dữ liệu Pact Broker, không phải tên gọi chung của tất cả cơ chế kiểm thử hợp đồng.

## 21. Bài tập tình huống kiểm tra tư duy

**Tình huống 1.** P52 PASS với Pact C25 trên `main` nhưng FAIL với M14 vẫn released. Có cho deploy P52 tới production không?

*Gợi ý:* không được coi tương thích; M14 vẫn là consumer có hiệu lực. Cần sửa tương thích hoặc kết thúc hỗ trợ theo quy trình chính thức, rồi xác minh lại đúng phiên bản.

**Tình huống 2.** P53 đã verify Pact của tất cả consumer production, nhưng result chỉ nằm trong log JUnit và Broker chưa nhận. `can-i-deploy` sẽ có đủ cơ sở để YES không?

*Gợi ý:* chưa chắc; cần công bố result gắn đúng P53 và Pact liên quan. Một log PASS cục bộ không phải evidence đã hiện diện trên Broker.

**Tình huống 3.** `can-i-deploy` trả YES cho P53 vào staging. Có thể dùng nguyên kết quả này cho production mà không gọi lại không?

*Gợi ý:* không nên; production có thể có tập đối tác khác và thay đổi theo thời điểm. Phải đánh giá đúng môi trường đích, đúng version và dữ liệu hiện hành.

**Tình huống 4.** Trong rolling deploy, một nửa `checkout-web` vẫn chạy C24 nhưng tracking đã chuyển sang C25. Ma trận có nguy cơ gì?

*Gợi ý:* bỏ sót C24 còn phục vụ traffic. Cần mô hình hóa đúng giai đoạn coexistence và thực hiện rollout theo chính sách hỗ trợ của Broker/CI.

**Tình huống 5.** Verifier có result FAIL cho một Pact mới trên main nhưng CI không đỏ nhờ pending. `can-i-deploy` có được hiểu là PASS đối với consumer sắp deploy đó không?

*Gợi ý:* không. Pending là cơ chế điều khiển tác động của verification failure lên build, không chuyển một cặp không tương thích thành tương thích.

## 22. Checklist trước khi cho phép deploy

- [ ] Xác định **chính application version/artifact** đang được xem xét triển khai; không dùng `latest` hoặc branch name làm version.
- [ ] Liệt kê các consumer/provider versions **thực sự sẽ cùng hoạt động** ở môi trường đích.
- [ ] Consumer Pact đã được sinh từ mã thật, publish gắn đúng consumer application versions.
- [ ] Deployed/released versions được Broker ghi nhận theo thực tế; mobile versions còn hỗ trợ không bị bỏ sót.
- [ ] Provider verifier đã chạy đúng Pact liên quan bằng **Spring provider thật** và provider states độc lập.
- [ ] Số Pact/interactions được verify phù hợp với coverage dự kiến; không chấp nhận `0 test` như bằng chứng đủ.
- [ ] Verification result PASS/FAIL đã được publish lên **đúng Broker**, gắn **đúng provider version**.
- [ ] Đã phân biệt FAIL thực, kết quả pending và trường hợp chưa có bằng chứng.
- [ ] `can-i-deploy` dùng **cùng candidate version** như artifact sẽ triển khai.
- [ ] Environment truyền cho `can-i-deploy` là **môi trường đích**, không phải môi trường khác.
- [ ] Khi thay đổi môi trường/consumer versions giữa check và deploy, chính sách pipeline có bước đánh giá lại.
- [ ] Với rolling/blue-green deploy, đã xét các phiên bản cũ–mới cùng tồn tại khi cần.
- [ ] Với mobile/SDK released, record-support-ended chỉ thực hiện khi thực sự không còn yêu cầu hỗ trợ.
- [ ] Các quan hệ API/message quan trọng đều đã được mô hình hóa thành Pact; biết rõ phần nào ngoài phạm vi contract gate.
- [ ] Các gate security, migration, resilience và integration cần thiết vẫn được chạy.
- [ ] Sau khi deploy thành công, record-deployment/release đúng version để Broker có dữ liệu cho lần đánh giá sau.

**Kết luận:** `can-i-deploy` không hỏi *“build mới nhất có xanh không?”* mà hỏi *“phiên bản ứng dụng cụ thể này có bằng chứng tương thích với các phiên bản đối tác thực sự sẽ giao tiếp tại môi trường đích không?”*. Ma trận có giá trị khi **Pact được publish đúng consumer version**, **provider verification gắn đúng provider version**, **deployment/release tracking phản ánh thực tế** và **mọi trường hợp thiếu evidence được xử lý minh bạch**. Khi kết hợp điều đó với các gate CI/CD khác, đội Java/Spring có thể phát hành độc lập giữa các dịch vụ mà giảm đáng kể nguy cơ breaking change do triển khai sai cặp phiên bản.
