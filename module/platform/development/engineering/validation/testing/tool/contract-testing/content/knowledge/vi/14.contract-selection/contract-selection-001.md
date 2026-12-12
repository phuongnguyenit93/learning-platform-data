# Consumer version selectors quyết định tập hợp đồng cần xác minh

## 1. Mục tiêu và vấn đề cần giải quyết

Trong contract testing, nhiều nhóm thường hỏi: **“Provider CI đã chạy Pact verification và nhận PASS, vậy có thể deploy chưa?”** Câu hỏi quan trọng cần đặt trước là: **“CI vừa xác minh những pact của phiên bản consumer nào?”** Nếu provider chỉ verify một pact cũ hoặc một pact của consumer vừa phát triển xong mà quên consumer đang chạy production, màu xanh của build có thể tạo cảm giác an toàn sai.

**Consumer version selectors** là chính sách để Pact Broker chọn **các phiên bản consumer có pact liên quan đến provider đang được kiểm tra**. Tập được chọn quyết định những hợp đồng nào provider verifier tải xuống, dựng provider state và thực thi. Chọn sai tập hợp đồng có thể gây hai loại rủi ro đối lập: **bỏ sót breaking change** hoặc **bắt provider phải hỗ trợ những phiên bản không còn liên quan**, làm CI thất bại không cần thiết.

Bài nằm trong chương **Chọn hợp đồng** thuộc module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Trong phạm vi thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, bài tập trung vào **chính sách chọn pact cần xác minh**, sau đó kết nối với provider verification, quản lý versions, cô lập provider states và CI/CD. Chủ đề không phải cách viết một matcher HTTP riêng lẻ mà là **quyết định verifier sẽ chạy những hợp đồng nào**.

Sau bài học, bạn có thể:

1. Giải thích consumer version, pacticipant, branch, environment và provider version.
2. Phân biệt **mainBranch**, **deployedOrReleased**, **matchingBranch**, **branch** và tag-based selectors.
3. Hiểu nhiều selectors thường kết hợp thành **hợp các tập phiên bản** chứ không phải buộc một version đồng thời thỏa tất cả.
4. Thiết kế chính sách chọn pact cho nhánh main, feature branch và các phiên bản đang dùng ở production.
5. Cấu hình mẫu Pact JVM provider verification đọc pact từ Broker.
6. Phân biệt **pact selection**, **provider verification result** và **can-i-deploy**.
7. Chẩn đoán tình huống CI xanh nhưng chọn thiếu pact, không có verification result hoặc dùng sai dữ liệu deployment.

## 2. Kịch bản xuyên suốt: checkout và inventory

Hệ thống có:

~~~text
checkout-service  --- HTTP ---> inventory-service
warehouse-ui      --- HTTP ---> inventory-service
shipping-service  --- HTTP ---> inventory-service
~~~

Một phiên bản checkout cũ đọc tồn kho qua:

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

Phiên bản checkout mới bổ sung:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json

{"sku":"SKU-123","quantity":2}
~~~

Trong khi đó warehouse-ui vẫn dùng một trường JSON cũ mà inventory-service dự định xóa. Inventory CI chỉ tải **pact mới nhất của checkout-service**, verify PASS rồi deploy. Sau deploy, warehouse-ui lỗi vì field đã mất.

**Nguyên nhân không nhất thiết nằm ở Pact matcher.** Mối nguy có thể xuất phát ngay từ bước **chọn thiếu pact**. Broker có thể lưu cả pact của warehouse-ui, nhưng nếu consumer version selectors không chọn đúng phiên bản warehouse-ui liên quan, provider verifier sẽ không kiểm tra nó.

### Những phiên bản đang tồn tại

| Pacticipant | App version | Branch/môi trường | Hợp đồng tiêu biểu |
| --- | --- | --- | --- |
| checkout-service | C1 | Đang deploy production | GET stock v1. |
| checkout-service | C2 | Main branch, sắp release | GET stock + POST reservation. |
| checkout-service | C3 | Feature branch cùng nhánh provider | Thử trường error code mới. |
| warehouse-ui | W1 | Đang deploy production | GET stock + field legacyStockLabel. |
| shipping-service | S1 | Main branch | GET shipping availability. |
| inventory-service | P2 | Provider build cần verify | Đang dự định xóa legacyStockLabel. |

Tập consumer versions liên quan sẽ khác nếu P2 đang chạy ở feature branch so với P2 chuẩn bị triển khai production. **Selectors mô tả chính sách lấy những phiên bản cần kiểm tra ở bối cảnh đó.**

## 3. Các khái niệm phải phân biệt

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Pacticipant** | checkout-service | Tên một ứng dụng tham gia contract, không phải một Git branch. |
| **Consumer version** | checkout-commit-a123 | Phiên bản ứng dụng consumer sinh pact. |
| **Provider version** | inventory-commit-b456 | Phiên bản code provider đang được verify. |
| **Pact** | checkout-service → inventory-service | Hợp đồng chứa những interaction consumer yêu cầu provider đáp ứng. |
| **Consumer branch** | main, feature/reservation-v2 | Branch mà một consumer version thuộc về theo dữ liệu được công bố. |
| **Consumer main branch** | main | Branch chính của consumer được Broker biết, không suy từ tên của provider. |
| **Environment** | production, staging | Nơi những app versions được ghi nhận đã deploy/release. |
| **Deployment/release record** | C1 ở production | Bằng chứng version nào thực sự đang dùng theo dữ liệu Broker. |
| **Consumer version selector** | mainBranch, deployedOrReleased | Tiêu chí chọn phiên bản consumer để lấy pact. |
| **Verification result** | P2 xác minh pact C1 = FAIL | Kết quả đối chiếu pact với provider version cụ thể. |

**Consumer version không đồng nghĩa pact version.** Hai consumer builds có thể tạo nội dung pact giống nhau hoặc khác nhau; Broker theo dõi consumer versions và những pact được publish từ chúng. Provider verification cần liên hệ đúng nội dung pact và phiên bản app liên quan.

**Provider branch không phải consumer branch.** Chỉ những selector cố ý so khớp nhánh, như matchingBranch, mới dùng tên nhánh provider để lựa chọn version ở nhánh tương ứng của consumer.

## 4. Selectors hoạt động ở vị trí nào trong vòng đời?

~~~mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    participant S as Spring provider thật
    C->>B: Publish pact + consumer version/branch
    C->>B: Ghi nhận deploy/release khi xảy ra
    P->>B: Yêu cầu pacts for verification + selectors
    B->>B: Tính những consumer versions được chọn
    B-->>P: Các pact/interaction liên quan
    loop Với từng interaction được tải
        P->>P: Thiết lập provider state
        P->>S: Gọi HTTP request từ pact
        S-->>P: Response thực
        P->>P: So khớp với matching rules
    end
    P->>B: Publish result với provider version/branch
    P->>B: can-i-deploy cho environment đích
    B-->>P: Quyết định dựa trên dữ liệu tương thích
~~~

**Selector nằm trước provider verification.** Nó quyết định phạm vi **pacts được trả về để kiểm tra**, không thay đổi method/path/matching rule của từng interaction. Ví dụ một selector không thể làm response 404 trở thành 200; nó chỉ khiến pact yêu cầu 404 có được tải để verify hay không.

### Ba câu hỏi tách biệt

1. **Selection:** Phiên bản consumer nào được chọn? Những pact nào đã được tải?
2. **Verification:** Provider version đang test có đáp ứng các pact được tải không?
3. **Deployment compatibility:** Các phiên bản sắp deploy có bằng chứng phù hợp với các phiên bản liên quan trong môi trường đích không?

Một bài test provider xanh chỉ trả lời câu 2 **đối với tập pact đã chọn**. Nó không chứng minh câu 1 đã chọn đủ phạm vi hay câu 3 đã đủ dữ liệu cho deployment gate.

## 5. Mô hình tư duy: selectors tạo ra một tập phiên bản

Hãy ký hiệu:

- **M** = tập consumer versions được chọn theo mainBranch.
- **D** = tập consumer versions được chọn theo deployedOrReleased.
- **B** = tập consumer versions từ nhánh tương ứng của provider (matchingBranch).

Nếu provider cấu hình ba selector đó, tập version được yêu cầu thường tương ứng với:

\[
S = M \cup D \cup B
\]

**Các selectors là những lựa chọn bổ sung (OR/union)**, không phải phép giao yêu cầu một consumer version đồng thời thuộc mainBranch, đang deploy và nằm trên matching branch. Dù một version thuộc nhiều tập, hệ thống không có lý do chạy lặp cùng một interaction chỉ vì version ấy phù hợp nhiều selector; cách gom/khử trùng pact cụ thể do Pact Broker/tooling xử lý.

Ví dụ:

~~~text
mainBranch:
  checkout C2
  shipping S1

deployedOrReleased:
  checkout C1
  warehouse W1

matchingBranch:
  checkout C3

Tập hợp logic:
  checkout C1, C2, C3
  warehouse W1
  shipping S1
~~~

**Lưu ý:** Đây là sơ đồ khái niệm; một selector có thể có bộ lọc consumer cụ thể, và Broker chỉ trả pact liên quan đến provider hiện tại, theo dữ liệu/version thực được ghi nhận. Ví dụ không có nghĩa mọi version ở mọi branch đều tự trở thành pact cần verify.

## 6. Selector mainBranch: hỗ trợ hợp đồng trên nhánh chính

**mainBranch** chọn phiên bản liên quan trên **main branch của consumer**, thường được dùng để provider CI biết consumer đang phát triển trên nhánh chính kỳ vọng gì.

Ví dụ:

~~~text
checkout-service:
  main: C2 (pact có GET và POST)
  feature/reservation-v2: C3

warehouse-ui:
  main: W2
  production đang deploy: W1
~~~

Chọn **mainBranch** giúp provider verify hợp đồng trên nhánh chính, nhưng **không tự bảo đảm W1 đang chạy production cũng được kiểm tra**. Nếu W2 đã bỏ dùng một field mà W1 vẫn cần, chỉ verify W2 có thể bỏ lọt breaking change với W1.

### Điều kiện để mainBranch có nghĩa

- Consumer CI publish version và branch phù hợp.
- Pact Broker biết đâu là **main branch của từng pacticipant**, thông qua metadata/cấu hình của Broker.
- Provider selector dùng khả năng mà phiên bản Pact JVM/Broker hỗ trợ.

**Không giả định mọi consumer đều dùng branch tên main.** Một nhóm có thể dùng master, trunk hoặc release branch làm nhánh chính. Selector mainBranch dựa vào thông tin main branch của consumer trong Broker, không phải string được hardcode bằng tên nhánh của provider.

### Khi nào hữu ích?

Trong provider main CI, mainBranch thường là một phần hợp lý của chính sách để phát hiện sớm việc thay đổi provider phá hợp đồng của consumer đang phát triển. Nó có thể kết hợp với deployedOrReleased để giữ tương thích với phiên bản thực sự còn hoạt động.

## 7. Selector deployedOrReleased: bảo vệ consumer đã đưa vào sử dụng

**deployedOrReleased** nhắm đến những consumer versions mà Pact Broker biết là **đang được triển khai hoặc được ghi nhận là đã release** theo thông tin vòng đời ứng dụng. Mục đích quan trọng là không phá vỡ những consumer versions đang được sử dụng, dù nhánh main đã tiến lên phiên bản mới.

Ví dụ:

~~~text
checkout-service:
  C1 được ghi nhận tại production
  C2 là main branch mới, chưa deploy production

warehouse-ui:
  W1 đang deploy production
  W2 là main branch mới
~~~

Nếu provider P2 bỏ hỗ trợ W1, selector **mainBranch** đơn độc có thể không phát hiện; **deployedOrReleased** đưa pact W1 vào tập verification theo dữ liệu Broker.

### Phạm vi môi trường cần hiểu đúng

Selector deployedOrReleased có thể lấy các versions đã deploy/release theo cơ chế Broker, **không nhất thiết chỉ production** nếu không có giới hạn môi trường cụ thể. Nếu đội chỉ cần các consumer đang chạy trong **môi trường production**, hãy sử dụng cơ chế chọn/ghi nhận môi trường được phiên bản Pact Broker và verifier hỗ trợ, đồng thời dùng **can-i-deploy --to-environment production** cho deployment gate. Đừng tự coi deployedOrReleased là bộ lọc production tuyệt đối.

### Điều kiện dữ liệu

Selector này chỉ hữu ích khi pipeline **ghi nhận deployments/releases đúng**. Nếu ứng dụng đã deploy C1 nhưng Broker không biết, C1 có thể không được chọn dù đang chạy thật. Nếu bản đã ngừng hoạt động vẫn được ghi nhận là active, tập chọn có thể lớn hơn cần thiết.

Các thao tác ghi nhận trong CI thường tách riêng với publish pact:

~~~bash
# Minh họa lệnh sau khi deployment thành công.
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$CHECKOUT_VERSION" \
  --environment production
~~~

Đây là ví dụ command trong pipeline, **không chạy trong bài học này**. Việc record-deployment, record-release hoặc policy môi trường cụ thể phải theo tính năng Pact Broker mà tổ chức sử dụng.

## 8. Selector matchingBranch: kiểm tra phối hợp theo feature branch

Khi provider và consumer cùng phát triển một tính năng, chúng có thể dùng chung tên branch:

~~~text
inventory-service: feature/reservation-v2
checkout-service:  feature/reservation-v2
~~~

**matchingBranch** tìm pact thuộc consumer branch có tên tương ứng với **provider branch đang được verifier xác minh**, theo cách hỗ trợ của Broker/toolchain.

Ví dụ provider P-feature đang chạy branch feature/reservation-v2; checkout C3 publish pact cũng trên branch này, có tương tác mới POST reservation. matchingBranch giúp P-feature được kiểm tra với pact C3 ngay cả khi C3 chưa merge lên main.

### Điều kiện thường bị bỏ quên

1. Consumer publish pact và **gắn branch chính xác**.
2. Provider verification biết **provider branch** hiện tại.
3. Tên branch khớp (hoặc tuân theo quy ước mà tổ chức dùng).
4. Pact Broker và phiên bản Pact JVM hỗ trợ selector/cấu hình đó.

Nếu provider CI không truyền branch, hoặc đặt tên feature branch khác consumer, matchingBranch có thể không chọn pact mong đợi. **Không được coi “không có pact trên matching branch” là bằng chứng tính năng đã tương thích.**

### Fallback khi không có nhánh đối ứng

Một số Pact Broker/provider tooling hỗ trợ cơ chế **fallback branch** hoặc policy chọn thêm mainBranch. Khi không có pact trên matching branch, provider vẫn cần kiểm tra hợp đồng đang được dùng hoặc nhánh chính. Nên thiết kế chính sách:

~~~text
Nhánh provider feature:
  kiểm tra pact của consumer matching branch nếu tồn tại
  cộng với pact của những consumer đã deploy/release
  và/hoặc pact main branch theo policy
~~~

**Không tự giả định matchingBranch luôn fallback sang mainBranch**. Hãy khai báo/cấu hình fallback hoặc bổ sung selector cần thiết theo khả năng của phiên bản thư viện.

## 9. Selector branch và lựa chọn branch có tên cụ thể

Ngoài mainBranch và matchingBranch, team có thể muốn chọn **một consumer branch đã biết**:

~~~text
consumer = checkout-service
branch   = release/2026.12
~~~

Đây là trường hợp selector **branch** cụ thể hữu ích khi provider phải tương thích với release train nhất định, dù provider branch không cùng tên.

Nhược điểm của việc hardcode branch vào mọi job là dễ tạo cấu hình lỗi thời:

- Nhánh release bị xóa, CI vẫn tìm pact cũ.
- Consumer đã chuyển sang nhánh mới, provider chưa sửa selector.
- Một branch selector đơn lẻ bỏ quên production versions hoặc các consumer khác.

Nên ưu tiên selector phản ánh **trạng thái thực tế** (mainBranch, deployedOrReleased) khi mục tiêu là policy chung, chỉ dùng branch cụ thể khi có yêu cầu phát hành rõ ràng.

## 10. Tag-based selectors và vấn đề latest

Các cấu hình Pact đời cũ thường dùng **tags** như dev, prod, master hoặc release, đôi khi kèm tùy chọn **latest**. Một selector kiểu:

~~~text
tag = prod
latest = true
~~~

có thể chỉ chọn một phiên bản mới nhất mang tag tương ứng theo quy tắc Broker. Nó không mặc định đại diện cho **tất cả phiên bản đang được deploy** hoặc **tất cả môi trường production**.

### Tại sao “latest” là một chiếc bẫy?

Giả sử:

~~~text
checkout C1 đang chạy production, vẫn yêu cầu field legacyStockLabel.
checkout C2 vừa publish pact trên main, đã bỏ field này.
inventory P2 xóa field legacyStockLabel.
~~~

Nếu provider chỉ chọn **latest pact** và latest = C2, verification có thể PASS dù C1 bị hỏng. **Latest không đồng nghĩa deployed** và cũng không có nghĩa consumer đã chấp nhận thay đổi.

Tag-based workflows không phải luôn sai, nhưng cần hiểu chính xác tag nào do ai gán, khi nào chuyển tag, có bao nhiêu phiên bản cùng tag và “latest” được hiểu theo quy tắc nào. Trong những workflow Pact Broker hiện đại, metadata **branches + environments + recorded deployments/releases** thường diễn đạt rõ nghĩa vòng đời hơn tags chỉ để giả lập trạng thái production.

### Không trộn các ý nghĩa

- **Latest main branch:** phiên bản mới nhất được biết trên nhánh chính.
- **Latest có tag X:** phiên bản mới nhất theo tag X.
- **Deployed version:** phiên bản được ghi nhận là đã triển khai.
- **Released version:** phiên bản được ghi nhận release.

Đây là các tập có thể chồng lấn, nhưng **không tương đương**.

## 11. Bảng quyết định selector theo mục tiêu

| Mục tiêu verification | Selector/policy thường phù hợp | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Provider main không phá consumer main | mainBranch | Không biết contract đang phát triển trên nhánh chính. |
| Provider không phá consumer đang hoạt động | deployedOrReleased | Phiên bản production cũ có thể bị bỏ quên. |
| Provider feature hỗ trợ consumer feature cùng nhánh | matchingBranch, kèm providerBranch | Contract feature mới chưa merge sẽ bị bỏ sót. |
| Verify một release train cụ thể | branch có tên hoặc selector theo cơ chế release | Nhầm pact của main sang release khác. |
| Nhóm còn dùng tags cũ | tag selector được quản trị rõ | Tags quá rộng/cũ hoặc latest bỏ sót version đang dùng. |
| Đảm bảo rollout production an toàn | Chọn pact phù hợp + can-i-deploy --to-environment production | PASS từ provider tests không tự đủ cho deployment gate. |
| Nhận biết pact mới của consumer chưa có provider verification | WIP/pending policy khi có cấu hình | Pact mới không được đưa vào tín hiệu sớm, hoặc làm mọi build đỏ ngoài ý muốn. |

**Không có một selector duy nhất đúng với mọi tổ chức.** Chính sách thường cần kết hợp ít nhất **consumer main branch** và **consumer versions đang deploy/release**, thêm **matching branch** cho workflow tính năng phối hợp. Mỗi tổ chức có thể điều chỉnh vì nhịp phát hành và thời gian hỗ trợ backward compatibility khác nhau.

## 12. Lựa chọn nhiều consumer cùng một provider

Pact Broker lưu các cặp consumer–provider khác nhau:

~~~text
checkout-service  -> inventory-service
warehouse-ui      -> inventory-service
shipping-service  -> inventory-service
~~~

Khi provider verification dùng **@Provider("inventory-service")** và các selectors thích hợp, Broker trả những pact liên quan đến inventory-service theo tập consumer versions được chọn. Nếu selector được hạn chế bằng **consumer name**, tập hợp có thể chỉ bao gồm một consumer.

Ví dụ policy:

~~~text
Chọn:
  checkout-service main branch
  checkout-service đang deploy/release

Không chọn:
  warehouse-ui
  shipping-service
~~~

Provider vẫn có thể verify PASS nhưng chỉ chứng minh tính tương thích với checkout. Nếu warehouse-ui và shipping-service cũng là consumer đang hoạt động, policy này có thể không đầy đủ.

### Khi nào giới hạn consumer name hợp lý?

Một job có thể được thiết kế riêng để kiểm tra một consumer trong pipeline nhiều job, miễn **tổng hệ thống CI** bảo đảm tất cả consumer liên quan được xác minh và kết quả được công bố đầy đủ. Không dùng consumer filter vô ý khiến mọi consumer khác biến mất khỏi provider verification.

## 13. Pact Broker có thể trả nhiều pact nhưng verifier chạy ít interaction hơn tưởng tượng

Ví dụ một consumer có hai versions C1 và C2, hai pact có thể cùng nội dung cho endpoint GET dù khác commit. Broker và verifier có thể tối ưu lấy/đánh giá nội dung tương đương theo cơ chế của phiên bản hiện tại. Vì vậy, **số consumer versions được policy chọn**, **số pact contents khác nhau** và **số interaction thực thi** không nhất thiết bằng nhau.

Muốn đánh giá phạm vi chính xác, cần biết:

1. Những consumer versions nào policy nhắm tới.
2. Broker trả về các pact nào cho provider.
3. Test framework thực thi bao nhiêu interaction.
4. Verification results được ghi nhận cho đúng provider version và pact tương ứng hay chưa.

Không nên lấy một con số “5 interactions passed” rồi mặc định đó là “đã hỗ trợ 5 consumer versions”, hoặc lấy “1 pact loaded” rồi kết luận chỉ có một consumer đang dùng provider. **Bằng chứng tương thích phải được truy vết theo các phiên bản thực tế**, không đoán từ số test case.

## 14. Cấu hình mẫu Pact JVM/JUnit 5 với selectors

Ví dụ dưới minh họa một provider test Spring Boot xác minh inventory-service trên HTTP thật. Annotation names và selector attributes phụ thuộc phiên bản Pact JVM; dự án cần chọn phiên bản có hỗ trợ các selectors được sử dụng.

~~~java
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
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("inventory-service")
@PactBroker(
    url = "https://pact-broker.example.test",
    consumerVersionSelectors = {
        @VersionSelector(mainBranch = true),
        @VersionSelector(deployedOrReleased = true),
        @VersionSelector(matchingBranch = true)
    }
)
class InventoryProviderContractTest {

    @LocalServerPort
    int port;

    @Autowired
    StockTestFixture stockFixture;

    @BeforeEach
    void before(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-123 tồn tại trong kho")
    void stockExists() {
        stockFixture.ensureStock("SKU-123", 7);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

**StockTestFixture** là helper của ứng dụng, không phải class Pact. Cấu hình test này giả định Pact Broker URL, authentication, provider branch/version và các thuộc tính khác được môi trường CI cung cấp phù hợp. Trong một dự án thật, nên đưa URL và credentials về cấu hình/secret, không viết token vào Java.

### Giải thích annotation

- **@Provider:** khớp tên provider trong những pact cần tải.
- **@PactBroker:** chỉ nguồn pact từ Broker.
- **consumerVersionSelectors:** thể hiện policy chọn consumer versions.
- **mainBranch:** nhận hợp đồng từ nhánh chính của consumer.
- **deployedOrReleased:** nhận hợp đồng liên quan đến consumer versions đã deploy/release.
- **matchingBranch:** khi có provider branch, chọn consumer branch cùng tên.
- **@State:** chuẩn bị fixture độc lập trước mỗi interaction.
- **HttpTestTarget:** trỏ verifier vào Spring Boot provider thật trên cổng test.
- **verifyInteraction():** thực thi request và so khớp với pact.

**Lưu ý về tính khả dụng:** Cách truyền providerBranch, bật pending/WIP, khai báo selectors có thể dùng annotation hoặc system properties tùy phiên bản Pact JVM. Ví dụ trên là khung để đọc policy và hiểu luồng, **không cam kết compile nguyên xi với mọi bản thư viện**. Cần dùng đúng API version đang vận hành; không tạo một selector hay annotation attribute tưởng tượng nếu thư viện đó chưa hỗ trợ.

## 15. Cấu hình provider branch và provider version trong CI

Để **matchingBranch** có ý nghĩa, provider verifier cần biết branch của provider đang test. Để publish verification result, nó cần biết **provider version** xác định.

Những cấu hình Pact JVM thường gặp, tùy phiên bản, có dạng:

~~~properties
pact.provider.version=INVENTORY_COMMIT_SHA
pact.provider.branch=feature/reservation-v2
pact.verifier.publishResults=true
~~~

Trong CI, thay placeholder bằng commit SHA và branch thực của build. Nếu dùng pull request từ fork, tên branch có thể khác hoặc không trùng branch consumer; cần quy định naming/fallback rõ.

### Những lỗi cấu hình nguy hiểm

- Dùng provider version cố định **latest** cho mọi build: mất khả năng truy vết kết quả.
- Đặt provider branch = main cho mọi job: matchingBranch chọn sai consumer pact của feature branch.
- Không publish branch metadata của consumer: matchingBranch/mainBranch không có dữ liệu như mong đợi.
- Dùng tag prod mà quên cập nhật: selector lấy sai phiên bản thực tế.
- Publish results bị tắt: test local PASS nhưng Broker không có kết quả mới.

**Một provider version không phải tên branch.** Nhánh là dòng phát triển có thể thay đổi; version nên là commit hoặc build bất biến có thể truy vết. Các dữ liệu này phải được gắn đúng khi CI công bố verification.

## 16. Ví dụ JSON selector request để hiểu ngữ nghĩa

Khi thảo luận policy giữa các nhóm, viết selector dưới dạng JSON minh họa giúp thấy rõ phép chọn. Ví dụ **hình thức khái niệm**:

~~~json
{
  "consumerVersionSelectors": [
    {"mainBranch": true},
    {"deployedOrReleased": true},
    {"matchingBranch": true}
  ]
}
~~~

Đây là **biểu diễn ý tưởng selector policy**, không phải một HTTP request body độc lập bảo đảm đúng mọi endpoint của Pact Broker. Trong dự án thật, Pact JVM/provider tool sẽ xây request theo API Broker tương ứng; hãy dùng cấu hình chính thức mà thư viện hỗ trợ.

Ví dụ hạn chế consumer:

~~~json
{
  "consumerVersionSelectors": [
    {"consumer": "checkout-service", "mainBranch": true},
    {"consumer": "checkout-service", "deployedOrReleased": true}
  ]
}
~~~

Khác biệt là **consumer filter** khiến policy chỉ nhắm checkout-service. Nếu provider còn được warehouse-ui dùng, cần đảm bảo workflow tổng thể có job/scope khác kiểm tra warehouse-ui; không nhầm JSON thứ hai với policy bảo vệ toàn bộ inventory-service.

## 17. Policy cho nhánh main và feature branch

Một policy thực dụng có thể thiết kế:

### Provider main CI

~~~text
Tập cần nhắm tới:
  A. Consumer main branches
  B. Các consumer versions đã deploy/release

Mục tiêu:
  bắt breaking change với bản consumer đang phát triển
  và giữ tương thích với bản consumer đang được sử dụng.
~~~

### Provider feature CI

~~~text
Tập cần nhắm tới:
  A. Consumer matching branch khi có
  B. Consumer main branches hoặc fallback policy phù hợp
  C. Consumer versions deployed/released

Mục tiêu:
  chứng minh tính năng phối hợp giữa hai nhánh
  mà không phá những consumer còn hoạt động.
~~~

Tập chính xác có thể điều chỉnh theo chiến lược release: có tổ chức chỉ cần main+deployed cho mỗi commit, rồi bổ sung matchingBranch ở những nhánh phối hợp; có tổ chức buộc feature branch phải verify một tập release train. **Điều không nên làm là dùng một selector latest duy nhất rồi tuyên bố mọi consumer đều được bảo vệ.**

## 18. Trường hợp rollback và hai phiên bản cùng tồn tại

Giả sử production hiện có hai phiên bản checkout vì canary rollout:

~~~text
90% requests -> checkout C1
10% requests -> checkout C2
~~~

Inventory P2 phải đáp ứng cả C1 và C2 trong thời gian này. Nếu record-deployment chỉ ghi C2 và vô tình xóa thông tin C1 trong khi C1 vẫn phục vụ traffic, selector theo deployed versions có thể bỏ sót C1.

Tương tự, một tổ chức muốn có khả năng rollback checkout về C1 sau khi triển khai C2. **Chính sách tương thích khi rollback** có thể yêu cầu provider tiếp tục hỗ trợ C1 dù trạng thái môi trường hiện tại không còn báo C1 đang chạy. Khi đó phải có **quy định lưu trữ và chọn thêm phiên bản rollback** (release policy, branch/tag hoặc job phù hợp), không tự suy rằng deployedOrReleased luôn bảo đảm rollback cho bất kỳ version lịch sử nào.

**Selectors là phần hiện thực của chính sách hỗ trợ phiên bản.** Nếu yêu cầu nghiệp vụ là “hỗ trợ hai major versions trước”, nhóm cần diễn đạt và kiểm tra chính sách ấy rõ ràng; không mặc định Broker biết ngưỡng hỗ trợ từ thông tin commit.

## 19. Pending pacts và WIP pacts không phải selector thay thế

Hai khái niệm dễ bị nhầm với consumer version selectors:

### Pending pacts

Pending liên quan đến **cách kết quả verification của một pact mới ảnh hưởng trạng thái build provider** trong những điều kiện Pact Broker/toolchain hỗ trợ. Một pact mới chưa được provider hỗ trợ có thể được đánh dấu pending theo chính sách và không khiến một số provider builds bị chặn ngay. Tuy nhiên **verification thất bại vẫn là thất bại về tương thích**; pending không biến FAIL thành PASS.

### WIP pacts

WIP (work in progress) pacts có thể giúp **đưa thêm hợp đồng chưa có bằng chứng tương thích phù hợp** vào phạm vi provider verification theo cơ chế Broker, ngay cả khi không được selectors thông thường chọn. Mục tiêu là cung cấp tín hiệu sớm cho sự phát triển của consumer.

### Chúng kết hợp với selectors ra sao?

~~~text
Selected pacts theo consumerVersionSelectors
          +
WIP pacts bổ sung theo cấu hình hỗ trợ
          |
          v
Tập pact provider verifier chạy
          |
          v
Pending policy ảnh hưởng điều kiện build fail
          nhưng không đổi ý nghĩa thực tế của mismatch
~~~

**Không được coi WIP/pending là giải pháp cho thiếu deployedOrReleased**. Chúng có mục tiêu khác. Một bản consumer đang production phải được phản ánh đúng trong phạm vi tương thích, không trông đợi WIP tự chọn nó ngẫu nhiên.

## 20. Trường hợp không có pact được chọn

Một provider CI có thể chạy mà **không nhận được pact nào**, vì:

- Provider name sai so với tên trong pact.
- Consumer chưa publish pact.
- Main branch metadata chưa được ghi.
- Provider branch không khớp consumer branch với matchingBranch.
- Broker thiếu deployment/release records.
- Tag đã lỗi thời hoặc selector giới hạn sai consumer.
- Broker authentication/permission khiến không tải được artifact.
- Library không hiểu selector/format của Pact Broker.

**0 pact không có nghĩa là 0 breaking change.** Đó có thể chỉ là cấu hình sai khiến verifier không kiểm tra bất kỳ consumer nào.

Một chính sách CI tốt cần:

1. Có log hoặc output thể hiện **bao nhiêu pact được tải và bao nhiêu interaction được verify**.
2. Đối chiếu các consumer expected của inventory-service với tập được chọn.
3. Khi công việc yêu cầu ít nhất một pact, không chấp nhận “0 pacts” là thành công về compatibility.
4. Phân biệt lỗi truy cập Broker/parse pact với việc thật sự chưa có consumer nào.
5. Không tạo verification result PASS giả cho tập rỗng.

Nếu service hoàn toàn mới chưa có consumer, “0 pact” có thể là trạng thái dự kiến, nhưng cần được **đánh dấu theo quyết định rõ ràng**, không để âm thầm trôi qua như một provider verification đầy đủ.

## 21. Chẩn đoán mismatch: do pact hay do phạm vi chọn?

Giả sử provider P2 xóa legacyStockLabel. CI báo PASS khi chỉ chọn mainBranch, nhưng production warehouse-ui W1 bắt đầu lỗi.

Để điều tra:

1. Broker có pact warehouse-ui W1 không?
2. W1 có được ghi nhận deployed/released hay không?
3. Provider CI dùng selectors nào?
4. Pact W1 có mô tả legacyStockLabel thật sự consumer cần không?
5. Provider P2 đã verify pact W1 ở lần build đó không?
6. Verification result nào đang gắn với version P2?
7. can-i-deploy được gọi cho đúng version và environment không?

Nếu pact W1 có field nhưng **chưa được chọn**, lỗi nằm ở chính sách selection/dữ liệu môi trường. Nếu pact W1 được chọn và verifier báo FAIL nhưng pipeline vẫn deploy, lỗi nằm ở việc xử lý result/gate. Nếu W1 được chọn và PASS nhưng consumer thật vẫn lỗi, có thể contract **chưa bảo vệ field/hành vi cần thiết** hoặc test fixture không đại diện; đó là phạm vi khác.

**Tránh phản xạ nới matching rules để làm test xanh.** Trước hết xác định provider đang được yêu cầu thỏa mãn những pact nào và vì sao chúng thuộc phạm vi hỗ trợ.

## 22. Selectors không thay thế provider state

Sau khi chọn pact, provider verification vẫn phải chạy các interaction **trên implementation thật** với provider state độc lập:

~~~text
Pact checkout C1:
  given SKU-MISSING không tồn tại
  GET /api/stocks/SKU-MISSING -> 404

Pact checkout C2:
  given SKU-123 còn đủ hàng
  POST /api/reservations -> 201
~~~

Nếu selector chọn cả C1 và C2, provider phải có fixture cho cả trạng thái không tồn tại và đủ hàng. Mismatch 404/201 có thể do fixture sai, route sai hoặc API breaking change; không suy kết quả chỉ từ policy selection.

Trong Java/Spring, nên dùng database/profile test riêng, state handler idempotent, không phụ thuộc thứ tự chạy; tránh tác động production. **Những consumer versions khác nhau có thể yêu cầu các provider states khác nhau** nên độ phủ tăng khi selectors chọn nhiều pact thực sự khác nhau.

## 23. Publish kết quả đúng provider version

Khi verifier đã chạy, CI cần publish kết quả với **provider version thật sự được kiểm tra**.

~~~properties
# Ví dụ system properties phổ biến; điều chỉnh theo Pact JVM version.
pact.verifier.publishResults=true
pact.provider.version=INVENTORY_COMMIT_SHA
pact.provider.branch=main
~~~

Một số lưu ý:

- Provider version nên là commit/build bất biến có thể truy vết.
- Không dùng chung version latest cho nhiều lần build với code khác.
- Branch metadata phải khớp nhánh đang test nếu dùng matchingBranch.
- Credentials Broker đến từ secret CI, không ghi token vào pact/code.
- Publish failure khác verification failure: dù JUnit local PASS, nếu Broker không có result, **deployment matrix vẫn thiếu bằng chứng**.

Trường hợp provider P2 verify pact C1 và C2: Broker nhận verification gắn P2. Khi build P3 thay đổi code, P3 cần được verify hoặc có bằng chứng tương thích phù hợp; **PASS của P2 không tự gắn sang P3**.

## 24. can-i-deploy là cổng triển khai, không phải consumer selector

**Consumer version selectors** giải quyết câu hỏi: **“Provider verifier phải kiểm tra những hợp đồng nào?”**

**can-i-deploy** giải quyết câu hỏi: **“Phiên bản sắp triển khai có bằng chứng tương thích với những phiên bản liên quan ở môi trường đích hay không?”**

Ví dụ lệnh chạy trong CI:

~~~bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version "$INVENTORY_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Ví dụ này không được thực thi trong bài. Để có kết quả đáng tin, CI/Broker cần biết những versions thực sự deploy/release ở môi trường đích; phải ghi nhận deployment sau khi triển khai.

### Các tình huống tương phản

| Tình huống | Kết luận |
| --- | --- |
| Provider CI verify mainBranch PASS, chưa verify production consumer | Không đủ bằng chứng kết luận production an toàn. |
| Provider CI verify deployedOrReleased PASS, main branch mới chưa được kiểm tra | Có thể giữ được phiên bản đang dùng nhưng chưa phát hiện incompatibility với consumer sắp phát hành. |
| Provider CI PASS nhưng publish results thất bại | Broker có thể chưa có dữ liệu để can-i-deploy cho provider version này. |
| can-i-deploy PASS cho P2 production | Không tự chứng minh P3 hoặc môi trường khác an toàn. |
| Deployment record bị stale | Cổng tương thích có thể dựa vào danh sách phiên bản không đúng thực tế. |

Chỉ dùng màu xanh của provider test mà bỏ qua version/environment là một rủi ro quản lý triển khai, ngay cả khi selectors được chọn hợp lý.

## 25. Phân biệt Pact với Spring Cloud Contract về lựa chọn hợp đồng

Trong **Pact**, consumer tests sinh pact theo cặp consumer/provider, Broker quản lý versions và **consumer version selectors** giúp provider verification tải tập hợp đồng cần test.

Trong **Spring Cloud Contract (SCC)**, contract DSL thường được quản lý ở provider hoặc repository dùng chung, và CI có thể sinh provider tests/stubs rồi quản lý chúng bằng versioned artifacts. **SCC không tự sử dụng consumer version selectors của Pact Broker** trừ khi đội chủ động xây cơ chế tích hợp riêng.

| Chủ đề | Pact Broker/provider verification | Spring Cloud Contract |
| --- | --- | --- |
| Nguồn hợp đồng | Pact từ consumer versions. | Contract DSL quản lý theo dự án/repository. |
| Chọn hợp đồng | Consumer version selectors và policy Broker. | Chọn contract artifact/branch/version theo build workflow. |
| Xác minh provider | Verifier chạy pact interactions trên provider thật. | Generated provider tests chạy theo DSL. |
| Phiên bản | Consumer versions, provider versions, verification results trong Broker. | Contract/stub artifact versions và CI. |
| Deployment gate | can-i-deploy khi Broker có đủ dữ liệu. | Chính sách kiểm tra tương thích do pipeline xây dựng. |

WireMock stub do SCC sinh có thể hỗ trợ consumer integration test, nhưng **không tự chứng minh** các pact đang được Pact Broker chọn hoặc verify. Hai hệ sinh thái có mục tiêu tương tự nhưng cơ chế artifact/selection khác nhau.

## 26. Ma trận lỗi thường gặp với consumer version selectors

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Provider CI xanh nhưng production consumer lỗi | Chỉ chọn mainBranch/latest, bỏ consumer đang deploy | Bổ sung deployedOrReleased, duy trì deployment records. |
| Feature provider không tải pact feature consumer | matchingBranch thiếu provider branch hoặc tên nhánh khác | Ghi metadata đúng, chọn branch/fallback phù hợp. |
| CI không tải pact nào | Sai provider name, selectors, main branch, credentials | Kiểm tra tập versions/interaction thực sự tải, không coi 0 là PASS. |
| Chỉ tải pact checkout, không có warehouse-ui | Consumer filter quá hẹp | Rà soát scope và các consumer đang dùng provider. |
| CI verify pact rất cũ | Tag không cập nhật, branch cấu hình cứng | Sửa policy/metadata, ưu tiên dữ liệu vòng đời thật. |
| Provider CI đỏ vì pact WIP mới chưa được hỗ trợ | Pending/WIP policy không đúng mong đợi | Xem cấu hình policy; không biến mismatch thành PASS giả. |
| Verification PASS nhưng Broker thiếu result | Publish tắt hoặc thiếu provider version/token | Kiểm tra publishing và version metadata. |
| can-i-deploy từ chối dù local test PASS | Broker thiếu result, pact mới hoặc deployment records chưa chuẩn | Đối chiếu ma trận versions và environment. |
| can-i-deploy PASS nhưng rollout lỗi | Contract chưa bao phủ hành vi hoặc environment data stale | Kiểm tra test coverage và deployment tracking. |
| Rollback C1 làm ứng dụng lỗi | P2 chỉ hỗ trợ C2, policy không bảo vệ C1 | Mở rộng chiến lược tương thích rollback có chủ đích. |

Một selector chưa đúng **không nhất thiết gây exception**. Nguy hiểm hơn là nó âm thầm trả tập hợp đồng nhỏ hơn dự kiến và làm provider CI xanh. Vì thế, bước review policy và giám sát phạm vi có giá trị như chính bài test matching rules.

## 27. Bài tập thực hành: chọn tập consumer versions

Một Pact Broker có dữ liệu:

| Consumer | Version | Main branch? | Đang deploy/release? | Matching provider branch? |
| --- | --- | --- | --- | --- |
| checkout-service | C1 | Không | Có | Không |
| checkout-service | C2 | Có | Không | Không |
| checkout-service | C3 | Không | Không | Có |
| warehouse-ui | W1 | Không | Có | Không |
| warehouse-ui | W2 | Có | Không | Không |
| shipping-service | S1 | Có | Không | Không |

Provider **inventory-service P-feature** đang ở branch **feature/reservation-v2**.

### Bài tập A: tìm tập version được chọn

1. Chỉ mainBranch chọn những versions nào?
2. Chỉ deployedOrReleased chọn những versions nào?
3. Chỉ matchingBranch chọn version nào?
4. Cả ba selectors cùng dùng sẽ chọn hợp những versions nào?
5. Nếu policy còn giới hạn consumer = checkout-service, những version nào không còn trong phạm vi?

**Gợi ý đối chiếu:** (1) C2, W2, S1. (2) C1, W1. (3) C3. (4) C1, C2, C3, W1, W2, S1 theo giả định bảng. (5) W1, W2 và S1 bị loại khỏi scope của selector chỉ dành cho checkout.

### Bài tập B: phát hiện false-green

Giả sử P-feature xóa legacyStockLabel. W1 đang dùng field đó nhưng W2 không dùng. Nếu provider chỉ verify mainBranch và báo PASS, hãy giải thích tại sao production vẫn có thể lỗi.

**Đáp án định hướng:** W1 là version đang deploy, không nằm trong mainBranch selection của ví dụ. Nếu W1 có pact bảo vệ legacyStockLabel, provider chưa verify pact W1 nên PASS của tập main không chứng minh tương thích với W1.

### Bài tập C: thiết kế policy cho hai workflow

Viết policy cho:

- **Provider main:** bảo vệ các consumer versions đang deploy/release và pact trên consumer main branches.
- **Provider feature:** kiểm tra thêm consumer matching branch trong khi vẫn bảo vệ những consumer versions đang sử dụng.

Giải thích dữ liệu branch/deployment nào cần được publish để policy hoạt động.

### Bài tập D: lỗi metadata

Checkout C1 đang chạy production nhưng Broker chưa có record-deployment. Vì sao deployedOrReleased có thể không chọn C1? Bạn sẽ sửa **dữ liệu vòng đời** hay chỉ thêm latest=true?

**Định hướng:** cập nhật cơ chế record deployment/release và kiểm tra version thật đang hoạt động. Chỉ dùng latest không giải quyết được việc nhận diện consumer đang deploy.

### Bài tập E: can-i-deploy

Provider P2 đã verify C1, C2, W1 nhưng chưa verify pact W2 trên main. P2 định triển khai production, trong khi production chỉ chạy C1 và W1. Hãy phân biệt:

- Bằng chứng cần cho **provider CI policy** vốn có thể yêu cầu cả consumer main.
- Bằng chứng cần cho **deployment compatibility** theo các versions ở production.

Không trả lời bằng một chữ PASS/FAIL khi chưa xác định **policy của tổ chức, môi trường đích và những versions thực đang được Broker ghi nhận**.

## 28. Checklist review selector policy trước khi đưa vào CI

- [ ] Xác định những consumer apps thực sự dùng provider.
- [ ] Xác định các consumer versions cần bảo vệ ở main, feature và environments.
- [ ] Có consumer main branch metadata chính xác trên Broker.
- [ ] Consumer pact được publish với app version/branch có thể truy vết.
- [ ] Provider version và branch được gắn với đúng CI build.
- [ ] deployedOrReleased sử dụng dữ liệu deployment/release được ghi nhận đầy đủ.
- [ ] Không mặc định deployedOrReleased chỉ có production nếu chưa áp dụng scope phù hợp.
- [ ] matchingBranch được cấp provider branch và có policy khi không có nhánh đối ứng.
- [ ] Không coi latest/tag cũ là đại diện cho toàn bộ consumer đang chạy.
- [ ] Nhiều selectors được hiểu là phép hợp các tập lựa chọn.
- [ ] Consumer filter không vô ý loại các ứng dụng đang dùng provider.
- [ ] Số pact và interaction được tải/verify được giám sát.
- [ ] Tình trạng 0 pact có cách xử lý explicit, không mặc định compatible.
- [ ] Pending/WIP được hiểu là chính sách bổ sung, không thay verification PASS.
- [ ] Provider states và fixture test đủ cho các interaction được chọn.
- [ ] Pact JVM/Broker versions hỗ trợ selector và Pact Specification đã chọn.
- [ ] Publish verification result được bật và gắn provider version đúng.
- [ ] can-i-deploy được chạy cho version/environment đích phù hợp.
- [ ] Deploy/release records được cập nhật sau rollout.
- [ ] Chính sách backward compatibility và rollback được nêu rõ.

## 29. Tổng kết

**Consumer version selectors không thay đổi nội dung một pact; chúng quyết định provider verifier sẽ được giao những pact nào để kiểm tra.** Đây là một phần quan trọng của contract testing, vì một verification PASS chỉ có giá trị đối với **tập hợp đồng thực sự đã được chọn và thực thi**.

~~~text
Consumer CI publish pact + version + branch
              |
              v
Pact Broker có contract/version/deployment metadata
              |
              v
Consumer version selectors:
  mainBranch
  deployedOrReleased
  matchingBranch
  branch/tag theo policy cụ thể
              |
              v
Provider verifier tải pact được chọn
              |
              v
@State -> HTTP provider thật -> so khớp interactions
              |
              v
Publish verification result theo provider version
              |
              v
can-i-deploy theo version và environment đích
~~~

Ba nguyên tắc chính:

1. **Main mới nhất không đồng nghĩa consumer đang deploy.** Cần xem cả nhánh chính và các phiên bản còn hoạt động nếu chính sách yêu cầu tương thích ngược.
2. **Matching branch không tự bảo đảm fallback hoặc bao phủ production.** Cần provider branch metadata và chính sách bổ sung rõ ràng.
3. **Selection, verification và deployment gate là ba bước khác nhau.** Chọn đủ pact, kiểm tra bằng provider thật, publish đúng version rồi mới đánh giá tương thích triển khai.

Khi kết hợp selector policy đúng với Pact Broker, provider-state fixtures, verification results có version và CI/CD, nhóm Java/Spring có thể phát hiện các breaking changes ảnh hưởng tới consumer đang sử dụng dịch vụ trước khi triển khai, thay vì chỉ nhìn một dòng build PASS với phạm vi kiểm tra chưa rõ ràng.
