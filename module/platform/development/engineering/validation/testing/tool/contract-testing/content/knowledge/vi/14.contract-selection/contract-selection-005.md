# Pending pact và tác động đến kết quả build provider

Trong **kiểm thử hợp đồng hướng consumer** (*consumer-driven contract testing*), một hợp đồng mới thường được công bố **trước khi** provider kịp triển khai tính năng mà consumer mong muốn. Nếu mỗi hợp đồng mới chưa được hỗ trợ đều làm pipeline provider thất bại, nhóm provider có thể bị chặn triển khai những thay đổi độc lập, ngay cả khi phiên bản consumer đang chạy production vẫn được phục vụ đầy đủ.

**Pending pacts** giải quyết bài toán đó bằng cách **tách kết quả kỹ thuật của provider verification khỏi quyết định có làm hỏng build provider hay không**. Pact mới chưa từng được provider branch liên quan xác minh thành công vẫn được chạy verification và vẫn ghi nhận lỗi nếu chưa tương thích; nhưng một lỗi thuộc loại *pending* có thể không làm verification task trả mã lỗi cho pipeline provider. Khi cùng nội dung hợp đồng đã được xác minh thành công và trở thành *non-pending* trên nhánh provider thích hợp, lỗi phát sinh về sau sẽ được xem là hồi quy và có thể làm build thất bại.

Đây là chức năng của **Pact Broker kết hợp với verifier**, không phải một kiểu matcher JSON và cũng không phải tính năng bỏ qua mọi bài test. Trong hệ thống **Java/Spring** dùng Pact JVM, Pact Broker, Spring Cloud Contract và CI/CD, hiểu đúng pending giúp nhóm tích hợp giao diện mới từng bước mà vẫn bảo vệ những phiên bản ứng dụng đã triển khai.

Sau bài này, bạn sẽ có thể giải thích:

- Vì sao một interaction **fail** nhưng job provider có thể **pass**.
- Pact nào được Broker xác định là pending và vì sao phụ thuộc **nội dung pact, lịch sử verification và nhánh provider**.
- Sự khác biệt giữa **pending**, **WIP pacts**, **consumer version selectors** và **can-i-deploy**.
- Cách cấu hình provider verification của Pact JVM/JUnit 5, công bố kết quả và thiết kế cổng CI/CD không cho phép triển khai sai phiên bản.
- Những trường hợp pending **không** áp dụng hoặc **không** được dùng để che lỗi.

---

## 1. Bài toán: một consumer mới không nên làm tê liệt provider đang tương thích

Giả sử có hai dịch vụ:

- **checkout-service** là consumer, gọi `GET /v1/orders/{id}`.
- **order-service** là provider, phục vụ API bằng Spring Boot.

Phiên bản checkout-service đang chạy production cần body:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID"
}
~~~

Provider hiện tại trả body này và đã được xác minh thành công. Nhóm checkout muốn hiển thị đơn vị tiền nên công bố một pact mới yêu cầu thêm trường:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "currency": "VND"
}
~~~

Nhưng order-service chưa trả `currency`. Provider verification đối với pact mới **phải thất bại**, vì đó là thay đổi hợp đồng chưa được đáp ứng.

Nếu pipeline provider chọn cả hợp đồng mới nhất của nhánh `main` ở consumer và hợp đồng của consumer đang triển khai, tình huống thường là:

| Hợp đồng được kiểm tra | Provider hiện đáp ứng? | Ý nghĩa |
|---|---:|---|
| Pact của checkout đang chạy production, không yêu cầu `currency` | Có | Tích hợp đang sử dụng vẫn được hỗ trợ |
| Pact mới của checkout trên `main`, có `currency` | Chưa | Nhu cầu tính năng tương lai chưa được đáp ứng |

**Không có pending:** verification của pact mới thất bại và thường khiến provider build đỏ; order-service có thể bị chặn deploy một bản sửa lỗi độc lập dù nó không phá vỡ consumer đang chạy.

**Có pending:** verification của pact mới **vẫn thất bại về kỹ thuật** và kết quả **failed** vẫn có thể được gửi về Broker. Nhưng nếu Broker xác định nội dung pact ấy đang pending đối với provider branch và verifier được cấu hình tương ứng, lỗi đó **không làm verification task thất bại**. Provider có thể tiếp tục pipeline, miễn các cổng kiểm tra khác đều đạt.

Ở phía **consumer**, tình hình hoàn toàn khác: checkout-service mới **không được xem là an toàn để deploy** chỉ vì build provider xanh. Hợp đồng của checkout mới chưa được order-service đang ở môi trường đích hỗ trợ; `can-i-deploy` của consumer cần dựa trên bằng chứng verification thực tế và có thể chặn deploy.

## 2. Bốn khái niệm phải tách bạch

**1. Verification result:** Kết quả so khớp response thực tế của provider với pact, chẳng hạn *success* hoặc *failure*. Kết quả này phải phản ánh sự thật về tương thích.

**2. Pending flag:** Thông tin Broker tính ra khi chọn pact cho verifier, về việc **nội dung hợp đồng đã được provider branch liên quan chấp nhận bằng verification thành công hay chưa**.

**3. Verification task outcome:** Trạng thái thành công/thất bại của tác vụ Pact trong build provider. Pending điều chỉnh **việc một lỗi matching có làm task fail hay không**, không biến lỗi thành success.

**4. Deployment decision:** Quyết định deploy bản provider hoặc consumer vào một môi trường cụ thể, dựa trên **can-i-deploy**, các verification đã công bố, phiên bản đang triển khai và các cổng kiểm thử khác.

Chúng có thể khác nhau trong cùng một build:

~~~text
Provider response:
  Thiếu field "currency"

Pact matching:
  FAILED

Pact status khi provider main lấy pact:
  pending = true

Provider Pact verification task:
  PASS / không trả exit code lỗi vì mismatch đang pending

Verification result gửi Pact Broker:
  FAILED cho cặp hợp đồng và provider version đã test

Can-I-Deploy cho consumer mới:
  Chưa có bằng chứng tương thích; có thể bị chặn
~~~

**Một job xanh không biến hợp đồng sai thành hợp đồng đúng.** Khi đọc log hoặc bảng tương thích, phải nhìn cả *pending* và *verification result*.

### Bảng quyết định cốt lõi

| Pending khi được chọn | Kết quả verify | Tác động dự kiến lên Pact verification task | Kết quả công bố lên Broker nếu bật publish |
|---|---|---|---|
| `true` | PASS | PASS | Success |
| `true` | FAIL do mismatch | Không làm task fail **chỉ vì mismatch pending** | **Failure** |
| `false` | PASS | PASS | Success |
| `false` | FAIL do mismatch | FAIL, làm cổng provider verification đỏ | **Failure** |

Bảng giả định tính năng pending được bật, pact được lấy qua luồng Broker hỗ trợ pending, và tác vụ thực hiện matching bình thường. **Lỗi hạ tầng, lỗi build, không tải được Broker, exception test setup hoặc các bài test khác** không được tự động miễn trách nhiệm chỉ vì có tùy chọn pending.

---

## 3. Pending là thuộc tính động của *nội dung pact*, không đơn giản là “pact vừa publish”

Pact Broker có cơ chế lưu trữ và nhận diện **pact content version**. Một pact được công bố bởi nhiều application versions nhưng có **nội dung không đổi** có thể cùng tham chiếu một phiên bản nội dung hợp đồng. Do đó, không nên đánh đồng:

- *Consumer application version mới*.
- *Pact content version mới*.
- *Pact chưa từng được provider branch xác minh thành công*.

Trạng thái pending được Broker **tính động khi trả pact cho verification**. Các yếu tố chính gồm:

1. **Nội dung của pact** (*pact version/content*).
2. **Những verification thành công/thất bại đã công bố** cho nội dung đó.
3. **Nhánh của provider hiện đang verify**, được truyền qua cấu hình provider branch.

### Ví dụ A — ứng dụng consumer đổi version, pact không đổi

~~~text
Checkout version C100:
  Pact content hash = H1

Checkout version C101:
  Pact content hash = H1  (không có thay đổi contract)

Order provider main:
  Đã verify thành công H1 trước đó
~~~

Mặc dù C101 là một application version mới, **cùng nội dung H1** không mặc nhiên trở thành pending mới. Lịch sử verification của nội dung pact vẫn có ý nghĩa. Nếu H1 đã được chấp nhận theo logic nhánh của Broker, việc một consumer build lại mà không đổi contract không cần làm provider “học lại” toàn bộ hợp đồng.

### Ví dụ B — chỉ thêm một yêu cầu, nội dung pact thay đổi

~~~text
Checkout version C102:
  Pact content = H2
  H2 thêm field bắt buộc "currency"

Provider branch main:
  Chưa có verification thành công cho H2
~~~

Khi H2 được chọn để verify trong luồng Broker có pending, Broker có thể đánh dấu **pending = true** đối với provider branch `main`. Nếu provider chưa có tính năng, mismatch được báo, nhưng theo tính năng pending, task của provider có thể vẫn xanh.

### Điều pending **không** có nghĩa

- Không phải “consumer version mới nhất luôn pending”.
- Không phải “cứ có interaction mới là chắc chắn được miễn lỗi”.
- Không phải “pact cũ luôn non-pending”.
- Không phải một trường trạng thái bất biến mà provider tự sửa bằng tay.
- Không phải quyền bỏ qua các pact của consumer đang triển khai.
- Không phải lời khẳng định version provider hiện tại đã hỗ trợ hợp đồng.

Điều quan trọng là **lịch sử chấp nhận theo nhánh và nội dung hợp đồng**, cùng cấu hình chính xác khi Broker cung cấp các pact cần verify.

## 4. Vai trò đặc biệt của *provider branch*

Pact Broker không thể tính pending đúng trong mọi tình huống nếu không biết **provider branch nào** đang được kiểm tra. Lý do: tính năng mới thường được triển khai trên nhánh feature của provider trước khi merge vào `main`.

Xét nội dung pact mới H2:

~~~mermaid
flowchart TD
  A["Consumer publish nội dung pact H2"] --> B["Provider main lấy H2"]
  A --> C["Provider feat/currency lấy H2"]
  B --> D["Verification trên main: FAIL, pending"]
  C --> E["Verification trên feat/currency: PASS"]
  E --> F["Nhánh feat/currency đã chấp nhận H2"]
  D --> G["Nhánh main chưa chấp nhận H2"]
  F --> H["Merge tính năng vào main"]
  H --> I["Verification trên main: PASS"]
  I --> J["Các lần verify tiếp theo trên main:<br/>H2 không còn pending"]
  J --> K["Nếu provider main regress:<br/>FAIL sẽ làm task đỏ"]
~~~

**Không được suy luận rằng một lần pass trên feature branch làm hợp đồng hết pending ngay trên main.** Broker tính ngữ cảnh theo lịch sử nhánh. Những nhánh provider đã tồn tại và chưa chấp nhận nội dung có thể tiếp tục ở pending dù một nhánh khác đã pass; các nhánh mới được tạo sau một lần xác minh thành công có những quy tắc kế thừa riêng theo thuật toán của Broker.

Không cần tự lưu một biến trạng thái pending trong ứng dụng. Nhưng phải:

- Công bố **provider branch** thực tế từ CI.
- Công bố **provider application version** bất biến.
- Không thay tất cả branch name bằng `main` hoặc `latest`.
- Bảo đảm build test chạy đúng code của branch đã khai báo.

Nếu job trên `feature/currency` báo mình là `main`, Broker có thể tính sai pending cho những build sau: một success ở feature có nguy cơ bị hiểu là main đã chấp nhận hợp đồng, và một lỗi trên main có thể đột ngột làm task đỏ.

### 4.1. Provider branch không phải consumer branch

Hai khái niệm này có vai trò riêng:

| Metadata | Ai công bố? | Dùng để làm gì? |
|---|---|---|
| Consumer version + consumer branch | Consumer CI khi publish pact | Broker biết hợp đồng nào đến từ nhánh/version nào để phục vụ selectors |
| Provider version + provider branch | Provider CI khi verify và publish result | Broker biết lịch sử xác minh của từng dòng provider; tính pending |
| Consumer main branch | Metadata cấu hình của consumer trên Broker | Giúp các selectors như `mainBranch: true` có nghĩa đúng |
| Deployed/released versions | Pipeline triển khai/release | Chọn hợp đồng đang có hậu quả thực tế khi thay đổi provider |

Một provider có thể verify pact của consumer `main` và `production` trong một lần chạy trên provider branch `feat/currency`. Không được lấy tên nhánh consumer để điền cho provider branch.

---

## 5. Pending ảnh hưởng đến build provider như thế nào?

Giả sử provider CI có các bước:

~~~text
1. Build Java/Spring
2. Chạy unit tests
3. Khởi động provider test HTTP
4. Pact provider verification
5. Publish verification results
6. Can-I-Deploy cho provider version
7. Deploy khi mọi điều kiện đạt
~~~

Pending tác động trực tiếp ở bước **4**, nơi Pact verifier quyết định mismatch nào làm verification task fail. Nó không mặc định thay đổi kết quả những bước khác.

### Trường hợp chỉ có mismatch pending

~~~text
Unit tests                    PASS
Provider contract (đã hỗ trợ) PASS
Provider contract (mới H2)    FAIL + pending=true
Pact verification task        PASS
Publish results              H2 = FAILURE, H1 = SUCCESS
Các policy khác               vẫn phải chạy
~~~

CI có thể tiếp tục đến cổng triển khai provider. Nếu version provider đang thử vẫn phù hợp với **những consumer thực sự cần hỗ trợ** trong môi trường đích, pending giúp tránh một build đỏ không cần thiết.

### Trường hợp hồi quy trên pact đã chấp nhận

~~~text
Pact H1 từng được provider main verify thành công
Broker trả H1 với pending=false
Provider đổi tên field "status" thành "state"

Provider verification H1  FAIL
Pact verification task   FAIL
Provider build           BLOCKED theo chính sách CI
~~~

Đây là mục tiêu bảo vệ quan trọng nhất: pending **không được che thay đổi phá vỡ một hợp đồng đã được hỗ trợ**.

### Trường hợp lỗi không phải mismatch của pending pact

~~~text
Broker timeout / token sai
Spring context không khởi động
Provider state handler ném exception
Gradle compilation lỗi
Database test không kết nối
Các test khác fail
~~~

Không nên tin rằng `enablePending=true` sẽ làm những lỗi này biến mất. Nếu môi trường test không chạy được, chúng ta **không có bằng chứng verification**, và pipeline cần xử lý rõ theo quy tắc lỗi hạ tầng/test. Tránh bắt mọi exception và ép exit code 0 chỉ vì muốn hành vi tương tự pending.

## 6. Dòng thời gian: pending → accepted → regression

Giả sử provider `main` hiện chỉ hỗ trợ nội dung H1, consumer mới muốn H2.

| Thời điểm | Sự kiện | Trạng thái khi verify trên provider main | Kết quả test | Tác động dự kiến lên task |
|---|---|---|---|---|
| T0 | H1 đã từng verify PASS | H1 non-pending | PASS | Xanh |
| T1 | Consumer publish H2 mới | H2 pending | Chưa chạy | Chưa có kết quả |
| T2 | Provider main chưa hỗ trợ H2 | H2 pending | FAIL | Không làm task đỏ chỉ vì H2 |
| T3 | Provider bổ sung field mới | H2 pending tại thời điểm chọn | PASS | Xanh và công bố thành công |
| T4 | Broker có success cho H2 trên main | H2 non-pending trong lần chọn tiếp | PASS | Xanh |
| T5 | Provider main vô tình bỏ field mới | H2 non-pending | FAIL | **Đỏ**, phát hiện regression |

Điểm tinh tế: **một lần xác minh thành công phải được công bố về Broker** để lịch sử thành công đó phục vụ các lần tính pending tiếp theo. Nếu provider test pass cục bộ nhưng CI không publish, Broker có thể vẫn không có bằng chứng rằng provider branch đã chấp nhận H2.

Tại T3, nếu provider test chạy trước khi Broker biết success, pact có thể được trả với pending=true ngay trong lần chạy ấy. Điều này không sao: verification vẫn là PASS, rồi kết quả success mới được công bố. **Pending là trạng thái được tính tại thời điểm lấy pact**, không phải một cờ được thay ngẫu nhiên giữa chừng cho mọi invocation.

### Hợp đồng cũ được publish lại có thành pending không?

Không mặc nhiên. Nếu consumer publish lại **cùng nội dung H1** dưới một version mới, Broker có thể tái sử dụng nội dung pact đã có. Lịch sử verification của H1 vẫn liên quan. Điều này vừa giảm xác minh thừa, vừa khiến phân tích pending phải dựa trên **nội dung**, không chỉ nhãn application version.

## 7. Cấu hình Pact JVM/JUnit 5 trong Java/Spring

Một provider test Spring Boot dùng JUnit 5 có thể triển khai cấu trúc như sau:

~~~java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderStateFixture fixture;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ORD-42 is paid")
    void paidOrderExists() {
        fixture.ensurePaidOrder("ORD-42");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Đoạn code mô tả cấu trúc, **không phải tệp hoàn chỉnh có thể biên dịch độc lập**: dự án cần import, dependencies Pact JVM/Spring Boot Test và helper `OrderStateFixture` của provider. Nó dùng HTTP provider thật, cổng động, và test template xác minh các interaction tải từ Broker.

**Pending không nằm ở `@State` hay JSON matcher**. Nó nằm trong cấu hình **Pact Broker source/provider verifier**, nơi verifier yêu cầu Broker trả các pact kèm trạng thái pending phù hợp với provider branch.

### 7.1. Những system properties cần phân biệt

Trong các phiên bản Pact JVM hỗ trợ tính năng tương ứng, các property thường gặp là:

| Property | Mục đích |
|---|---|
| `pactbroker.url` | URL dùng để lấy pact từ Broker |
| `pactbroker.enablePending` | Bật yêu cầu và xử lý pending khi fetch pacts |
| `pactbroker.providerBranch` | Branch dùng để Broker **tính pending** cho những pact được lấy |
| `pact.provider.version` | Phiên bản ứng dụng provider bất biến gắn verification result |
| `pact.provider.branch` | Branch của provider được **ghi nhận khi công bố verification** |
| `pact.verifier.publishResults` | Cho phép gửi verification result về Broker |
| `pactbroker.includeWipPactsSince` | Nếu dùng WIP, giới hạn thời điểm bắt đầu xét WIP pacts |
| `pactbroker.consumerversionselectors.rawjson` | Một cách truyền consumer selectors ở các phiên bản hỗ trợ |

**Quan trọng:** `pactbroker.providerBranch` và `pact.provider.branch` có tên gần nhau nhưng không nên coi là hoàn toàn cùng một cấu hình. Thứ nhất tham gia việc **chọn và tính pending**, thứ hai là metadata **công bố branch của provider version**. Để không làm sai lịch sử, hãy truyền cùng branch thực tế của build vào cả hai khi integration hiện tại yêu cầu.

Ngoài ra, Pact JVM cũng có cách dùng provider **tags** ở những thế hệ cấu hình cũ. Cơ chế branch thường phù hợp hơn khi dự án đã quản lý branch/version trên Broker, nhưng phải chọn thuộc tính được **phiên bản Pact JVM và Broker thực tế** hỗ trợ.

### 7.2. Ví dụ Gradle Kotlin DSL: truyền vào **test JVM**

Ví dụ dưới đây chỉ minh họa luồng cấu hình; các biến môi trường phải được CI cấp và việc chọn pact phải được thiết lập đầy đủ theo thư viện đang dùng:

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    val brokerUrl = providers
        .environmentVariable("PACT_BROKER_BASE_URL").get()
    val brokerToken = providers
        .environmentVariable("PACT_BROKER_TOKEN").get()
    val providerBranch = providers
        .environmentVariable("CI_PROVIDER_BRANCH").get()
    val providerVersion = providers
        .environmentVariable("CI_PROVIDER_VERSION").get()

    systemProperty("pactbroker.url", brokerUrl)
    systemProperty("pactbroker.auth.token", brokerToken)

    systemProperty("pactbroker.enablePending", "true")
    systemProperty("pactbroker.providerBranch", providerBranch)
    systemProperty("pact.provider.branch", providerBranch)

    systemProperty("pact.provider.version", providerVersion)
    systemProperty("pact.verifier.publishResults", "true")
}
~~~

Ở đây:

- `CI_PROVIDER_VERSION` phải là **commit SHA hoặc build ID bất biến** của bản provider được kiểm tra.
- `CI_PROVIDER_BRANCH` phải là nhánh Git thực tế của đúng bản code ấy.
- Token phải đến từ secret store, không được hard-code hay in ra log.
- Test class phải dùng đúng source Pact Broker, selector và provider name.
- Nếu toàn bộ `Test` task của dự án có các test khác, hãy điều chỉnh phạm vi cấu hình trong build thực tế để tránh áp dụng properties sai chỗ.

**Chú ý riêng với Gradle/Maven:** test thường chạy trong JVM khác với tiến trình build. Chỉ truyền `-D...` cho lệnh Gradle/Maven bên ngoài **không luôn bảo đảm** thuộc tính có mặt trong JVM chạy JUnit. Cần sử dụng cấu hình `systemProperty` của Gradle Test task hoặc cơ chế tương ứng của Maven Surefire/Failsafe.

### 7.3. Không giả định default của thư viện

Các phiên bản Pact JVM có thể hỗ trợ pending qua annotation `@PactBroker(enablePendingPacts = "true")` hoặc system property, nhưng **không nên tự kết luận tính năng đã bật mặc định** trên phiên bản dự án. Hãy nêu rõ ý định bật pending và đối chiếu tài liệu của thư viện đang khóa.

Tương tự, tính năng chọn consumer version selectors, WIP, provider branches và Pact Specification có mốc hỗ trợ riêng. Một annotation biên dịch thành công không bảo đảm Broker có đủ metadata branch hoặc lịch sử verification để tính pending đúng.

## 8. Consumer version selectors quyết định *pact nào* được lấy

Một provider pipeline cần chọn các hợp đồng có ý nghĩa với quyết định triển khai. **Pending không tự chọn pact**; nó chỉ là thuộc tính của pact được trả về trong một quá trình lấy hợp đồng hỗ trợ tính năng này.

Một chính sách thường gặp:

~~~json
[
  { "mainBranch": true },
  { "deployedOrReleased": true }
]
~~~

Đây là **nội dung selectors minh họa**, không phải một tệp JSON mặc định phải tự tạo. Trong một integration Pact JVM cụ thể có thể truyền selectors qua annotation, DSL hoặc raw JSON property theo version. Ý nghĩa:

- `mainBranch: true`: lấy pact của phiên bản consumer liên quan trên nhánh chính mà Broker biết.
- `deployedOrReleased: true`: chọn những consumer versions đã được ghi nhận là deployed/released theo môi trường và khả năng Broker.

**Vì sao cần cả hai?** Bản mới nhất có thể yêu cầu tính năng provider chưa hỗ trợ; bản đang chạy production có thể vẫn yêu cầu API cũ. Chọn đúng cả hai giúp provider biết phần nào là **yêu cầu tương lai pending** và phần nào là **nghĩa vụ tương thích hiện tại**.

Nếu bỏ selector deployed/released, một provider có thể vẫn xanh vì chỉ kiểm tra những pact tương lai, trong khi phá vỡ consumer đang chạy. Pending không sửa được lỗi chọn sai tập hợp hợp đồng này.

### Không được đồng nhất *selected* với *accepted*

Một pact được chọn vì nó nằm trên consumer main branch **không có nghĩa provider đã chấp nhận**. Một pact được chọn vì consumer đã deploy cũng **không tự có nghĩa verification của provider đang chạy sẽ pass**. Chỉ kết quả verification thật và lịch sử Broker mới phản ánh khả năng tương thích.

## 9. Pending và WIP pacts: liên quan nhưng không giống nhau

Hai tính năng dễ bị nhầm:

| Khái niệm | Câu hỏi chính | Tác dụng |
|---|---|---|
| **Consumer selectors** | Những pact nào được chọn rõ ràng? | Định phạm vi verification |
| **Pending status** | Pact content này đã được provider branch liên quan xác minh thành công chưa? | Quyết định một mismatch có làm task provider fail không |
| **WIP pacts** | Có những pact mới cần được verify nhưng **chưa nằm trong selectors đã cấu hình** không? | Tự động mở rộng các pact cần kiểm tra theo điều kiện được hỗ trợ |
| **Can-I-Deploy** | Version cụ thể có an toàn để deploy tới môi trường không? | Cổng quyết định triển khai dựa trên bằng chứng Matrix |

**WIP pacts** (*work in progress*) là các pact mà Broker nhận diện cần provider xác minh dù không khớp các selectors tường minh, tùy chính sách và mốc thời gian cấu hình. Trong cơ chế được tài liệu Pact mô tả, WIP pacts được trả với **pending=true**.

Do đó:

- Một pact được chọn tường minh **vẫn có thể pending**.
- Một pact thuộc WIP **cũng là pending** theo quy tắc WIP.
- Không phải tất cả pending pact đều là WIP pact.
- Bật pending **không tự động bật việc lấy WIP**.

Cấu hình WIP có thể dùng mốc `includeWipPactsSince` hoặc property tương ứng, phụ thuộc phiên bản verifier/Broker. Không nên chọn ngày tùy ý quá xa trong quá khứ trên hệ thống có rất nhiều pact mà không hiểu tác động thời gian chạy và số lượng verification.

### Ví dụ ba pact

~~~text
P1: consumer main, đã được provider main verify thành công
    -> được selector mainBranch chọn
    -> pending=false

P2: consumer main, mới thêm tính năng
    -> được selector mainBranch chọn
    -> pending=true

P3: consumer feature branch, chưa nằm trong selectors
    -> được Broker chọn bổ sung theo cơ chế WIP
    -> pending=true
~~~

Nếu cả P2 và P3 fail, provider verification task có thể vẫn pass nhờ pending; nhưng **cả hai failure phải được phản ánh trung thực** trong kết quả đã công bố. Provider không được coi những tính năng mới ấy là đã sẵn sàng cho consumer deploy.

## 10. Hai loại pipeline: *provider changed* và *contract changed*

Cần phân biệt đúng nguồn kích hoạt build, vì pending chủ yếu có ý nghĩa trong **provider changed workflow**.

### 10.1. Provider changed — pipeline phát hành chính của provider

~~~text
Developer push mã vào order-service
    ↓
Build provider version P200 trên branch main
    ↓
Broker chọn các pact theo selectors
    ↓
Broker tính pending theo nội dung + provider branch
    ↓
Pact verifier chạy tất cả tương tác
    ↓
Mismatch pending được ghi là failed nhưng không làm task đỏ
    ↓
Build tiếp tục nếu các nghĩa vụ cũ và các gate khác đạt
~~~

Đây là trường hợp bật pending có ích: không để một yêu cầu mới từ consumer làm ngưng mọi thay đổi độc lập của provider.

### 10.2. Contract changed — webhook khi consumer publish pact mới

~~~text
Consumer publish pact H2
    ↓
Broker webhook contract_requiring_verification_published
    ↓
Job xác minh provider được kích hoạt ngoài release pipeline chính
    ↓
Xác minh pact mới và công bố kết quả
    ↓
FAIL là tín hiệu provider chưa đáp ứng yêu cầu consumer
~~~

Theo cách vận hành được tài liệu Pact mô tả, **pending không được dùng theo cùng cơ chế trong build webhook contract-changed** này. Job được kích hoạt khi contract mới xuất hiện và **được kỳ vọng báo fail** nếu provider chưa đáp ứng — vì mục tiêu của nó là cung cấp phản hồi nhanh cho consumer, không phải chặn release pipeline provider vốn đang chạy với một source snapshot khác.

**Đừng dùng mọi job đỏ từ webhook để kết luận provider main build đang hỏng.** Và cũng đừng ép webhook job xanh bằng cách lạm dụng pending nếu nó cần thể hiện đúng sự chưa tương thích của pact mới.

### 10.3. Không tự “nuốt” lỗi ở bước webhook

Ví dụ cấu hình CI có thể xử lý job webhook là nguồn phản hồi thông tin hoặc workflow riêng, trong khi pipeline phát hành provider có cổng verification của chính nó. Sự tách biệt phải rõ trong policy, tên job và cách báo kết quả; **không nên dùng `continue-on-error` cho mọi thứ** rồi tuyên bố hệ thống đã có pending pacts.

## 11. Publish verification result: lý do consumer vẫn bị chặn

Một lỗi pending **vẫn là lỗi** và nên được publish khi các điều kiện hệ thống cho phép. Nếu không publish, Pact Broker sẽ không có dữ liệu phản ánh sự thật, và consumer không biết provider đã thử hoặc chưa.

Tại provider CI, cần khai báo:

~~~text
Provider name:      order-service
Provider version:   <immutable build ID / Git SHA>
Provider branch:    main
Pact H1:            SUCCESS
Pact H2:            FAILURE (pending khi được fetch)
Publish results:    enabled
~~~

Từ dữ liệu đó:

- Provider có thể deploy một build vẫn hỗ trợ consumer đã phát hành, **nếu cổng kiểm tra môi trường xác nhận điều này**.
- Consumer có pact H2 không thể lấy việc provider build xanh làm bằng chứng H2 đã tương thích.
- Khi provider thực sự hỗ trợ H2 và publish một verification success, Broker mới có bằng chứng để đánh giá consumer version mới.

### 11.1. Mã phiên bản phải bất biến

Không nên publish provider version là `main` hoặc `latest`, vì đó là tên mutable. Dùng Git commit SHA hoặc build ID duy nhất; công bố branch **ở trường riêng**. Tương tự, consumer publish Pact với consumer version và branch riêng.

Nếu provider version từ build A được dùng nhầm khi test thực tế chạy build B, kết quả trên Broker không còn là bằng chứng chính xác cho `can-i-deploy`. Pending không sửa được lỗi provenance này.

### 11.2. Không nhầm phiên bản pact và phiên bản ứng dụng

Broker có thể deduplicate pact content. Hai consumer application versions có cùng nội dung pact là hai phiên bản ứng dụng khác nhau, nhưng có thể dùng chung một *pact content version*. Trạng thái pending và lịch sử verification liên quan đến **nội dung pact**, không đơn giản là tên của commit consumer.

## 12. Can-I-Deploy: cổng bảo vệ triển khai ở cả hai phía

**Can-I-Deploy không hỏi “provider Pact test task vừa xanh không?”** Nó dựa vào bằng chứng Broker về việc một **application version cụ thể** tương thích với những version ứng dụng liên quan ở **môi trường đích**.

### Consumer muốn deploy tính năng mới

~~~text
checkout-service C102 yêu cầu H2 có currency
order-service production P80 chưa đáp ứng H2
Broker verification cho H2/P80: FAIL hoặc chưa có success

Can-I-Deploy checkout C102 -> production:
  Chưa an toàn / không đủ bằng chứng
~~~

Dù provider main pipeline đã chạy và **không đỏ vì pending**, consumer vẫn cần chờ provider triển khai hỗ trợ H2 hoặc thay đổi contract/luồng triển khai theo kế hoạch.

### Provider muốn deploy bản mới

~~~text
order-service P81
Pact của checkout đang production H1: PASS
Pact mới trên checkout main H2: FAIL, pending
Các gate khác: PASS
~~~

Provider CI có thể xanh nhờ pending. Quyết định triển khai P81 phải dựa trên **version/production records và bằng chứng cho những tích hợp hiện hành**. Không mặc định rằng pending cho phép bỏ qua Can-I-Deploy hoặc mọi tương tác chưa xác minh.

Nếu provider P81 làm hỏng H1, H1 vốn đã được hỗ trợ sẽ fail theo cách chặn build, và cổng triển khai theo môi trường cũng cần đánh giá tương thích thực tế.

### Hai tầng bảo vệ độc lập

| Tầng | Câu hỏi | Pending ảnh hưởng gì? |
|---|---|---|
| Provider verification task | Có mismatch nào **phải làm hỏng build provider**? | Có, với pact pending phù hợp |
| Can-I-Deploy | Version P/C có bằng chứng tương thích với những version ở môi trường đích? | Không biến verification failure thành success |

Không dùng `can-i-deploy` như một tên khác của `enablePending`. Hai tính năng giải quyết những rủi ro khác nhau.

---

## 13. Minh họa Java/Spring: chọn lỗi nào cần chặn

Pact cũ của checkout, đã được order-service main verify thành công:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID"
}
~~~

Pact mới của checkout:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "currency": "VND"
}
~~~

Provider branch main đang trả:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID"
}
~~~

**Interaction A — pact cũ H1:** PASS. Nó bảo vệ nhu cầu consumer production.

**Interaction B — pact mới H2:** FAIL vì thiếu `currency`. Nếu H2 pending, failure được công bố nhưng không làm task provider đỏ.

Bây giờ, provider thực hiện refactor lỗi và trả:

~~~json
{
  "orderId": "ORD-42",
  "state": "PAID"
}
~~~

Cả H1 và H2 đều sai vì thiếu `status`. **H1 đã được chấp nhận và là non-pending**, nên lỗi H1 có thể làm task đỏ, dù H2 vẫn pending. Đây là tình huống cho thấy pending chỉ giảm nhiễu từ **nhu cầu mới**, chứ không bỏ qua regression làm hỏng tích hợp đang được hỗ trợ.

### Đừng đổi matcher để làm test xanh

Nếu H2 yêu cầu `currency: "VND"`, provider trả không có field thì không nên sửa pact thành một matcher cho phép thiếu field chỉ để pipeline xanh. Điều đó làm mất yêu cầu mà consumer thực sự dùng.

Giải pháp đúng là:

1. Để H2 pending và ghi nhận fail trong thời gian phát triển.
2. Implement field currency phía provider.
3. Verify thành công H2 và công bố kết quả.
4. Thực hiện Can-I-Deploy theo version/môi trường và phối hợp thứ tự triển khai.

## 14. Quy trình triển khai tính năng mới từng bước

Một kịch bản phối hợp giữa checkout và order:

**Bước 1 — Consumer tạo yêu cầu mới.** Nhóm checkout cập nhật HTTP client và Pact consumer test để mô tả field mới. Test Pact chạy bằng client thật với mock server, pact được công bố với **consumer version bất biến và branch**.

**Bước 2 — Provider nhận tín hiệu.** Nếu có webhook contract changed, job kiểm thử ngoài pipeline có thể báo fail cho H2; nhóm provider thấy đúng phần chưa được hỗ trợ. Không chuyển fail này thành success giả.

**Bước 3 — Provider main tiếp tục công việc ổn định.** Release pipeline lấy các pact chính đang dùng và những pact mới. Pending cho H2 giúp mismatch không chặn build, còn H1 non-pending tiếp tục bảo vệ compatibility.

**Bước 4 — Provider implement trên feature branch.** Provider branch `feat/currency` chạy verification và publish provider branch/version của chính nó. Nếu pass, Broker ghi nhận acceptance trên nhánh tương ứng; điều này chưa tự nói main hoặc production đã hỗ trợ H2.

**Bước 5 — Merge và xác minh main.** Sau merge, main chạy verification thành công cho H2 và publish. Nội dung H2 không còn pending theo lịch sử nhánh main tương ứng trong những lần kiểm tra sau.

**Bước 6 — Deploy provider trước khi consumer yêu cầu mới được dùng.** Dùng Can-I-Deploy, trạng thái deployment/release và policy tương ứng để đảm bảo provider mới an toàn với consumer production; sau đó ghi nhận version provider đã triển khai.

**Bước 7 — Deploy consumer mới.** Kiểm tra Can-I-Deploy cho checkout C102 tới production, bảo đảm provider đang ở đó đã được xác minh thành công với H2; sau khi triển khai, record đúng consumer version.

**Bước 8 — Bảo vệ regression.** Từ thời điểm provider branch đã chấp nhận H2, nếu provider main vô tình bỏ field currency, H2 non-pending sẽ fail và làm provider build đỏ.

Luồng này không loại bỏ nhu cầu phối hợp giữa nhóm. Nó **biến sự chưa sẵn sàng của tính năng mới thành một trạng thái có thể quan sát**, thay vì để mỗi pact mới phá vỡ pipeline provider một cách không cần thiết.

## 15. Giới hạn và điều kiện kích hoạt pending

**Pending không phải nút “bỏ qua tất cả lỗi hợp đồng”.** Cần xác định đầy đủ:

1. Pact phải được lấy theo luồng **Broker phù hợp**, có tính năng pending được hỗ trợ.
2. Provider verifier phải được **bật pending** theo cơ chế của phiên bản đang dùng.
3. Broker cần thông tin **consumer main branch**, các **consumer versions/branches**, cùng **provider branch/version**.
4. Khi định công bố lịch sử verification, provider phải **publish result** với đúng version/branch.
5. Pipeline phải có consumer selectors đúng, đặc biệt những consumer versions **đã deploy/release** mà provider có trách nhiệm hỗ trợ.
6. Các lỗi không phải mismatch pending vẫn phải được xử lý bình thường.
7. Cần giữ **Can-I-Deploy** như cổng triển khai riêng; Pact task xanh không thay thế kết quả Matrix.

Các rủi ro còn lại:

- Provider state fixture bị thiếu: test không thực sự đo được response đúng điều kiện.
- Pact quá lỏng: verification pass nhưng consumer vẫn xử lý sai.
- Provider chọn sai pact: không test consumer production.
- Publish kết quả gắn sai version: tạo bằng chứng không chính xác.
- Broker tạm ngừng: không đủ dữ liệu compatibility, không nên mặc định “pass”.
- Webhook job bị hiểu là provider release job: báo động sai chính sách.
- Cấu hình CI che mọi error: làm mất thông tin failure của provider thay vì chỉ xử lý pending.

## 16. Chẩn đoán các tình huống khó

| Hiện tượng | Khả năng nguyên nhân | Điều cần kiểm tra |
|---|---|---|
| Pact mới fail nhưng provider build xanh | Pending đang hoạt động đúng | Broker vẫn nhận failure cho nội dung pact đó hay chưa |
| Pact mới fail và provider build đỏ | Pending chưa bật, pact không pending, hoặc job không thuộc luồng hỗ trợ | Pending flag, branch, cấu hình fetch, loại job |
| Pact từng pass rồi fail khiến build đỏ | Regression đối với nội dung đã được branch chấp nhận | Lịch sử verification success, code provider thay đổi |
| Provider feature branch pass khiến main build bất ngờ đỏ | Branch metadata bị gắn nhầm hoặc thiếu | `pactbroker.providerBranch`, `pact.provider.branch`, provider version |
| Consumer đổi version nhưng pact không pending | Nội dung pact không đổi, đã có lịch sử success | Pact content hash/dedup và verification history |
| Consumer mới không deploy được dù provider CI xanh | Pending mismatch vẫn là failed trên Broker | Can-I-Deploy, provider version tại môi trường đích |
| WIP pact xuất hiện ngoài selectors | Tính năng include WIP đang bật | Ngày since, lựa chọn Broker, pending |
| Pact feature branch mới không được verify | Selectors không bao phủ, WIP chưa bật hoặc ngoài thời gian | Consumer branch metadata và rules selection |
| Job webhook từ Pact mới đỏ | Contract changed pipeline phản hồi incompatibility | Không nhầm với provider main release pipeline |
| Broker không ghi failure | Chưa bật publish, token sai hoặc version không hợp lệ | `pact.verifier.publishResults`, auth, provider version |
| Build xanh nhưng chưa có Pact nào chạy | Pact source/selector rỗng hoặc test bị skip | Số Pact và interaction thực sự được xác minh |
| Lỗi tải Pact/khởi động Spring khiến pipeline đỏ | Lỗi hạ tầng/test setup, không phải mismatch pending | Broker connectivity, state, HTTP target và stacktrace |

### Cách đọc báo cáo Pact verifier

Một báo cáo có ích cần có ít nhất:

~~~text
Provider: order-service
Provider version: P200
Provider branch: main

Selected pacts:
  checkout H1  -> pending=false -> verification=PASS
  checkout H2  -> pending=true  -> verification=FAIL

Pact verification task:
  PASS (failure của H2 chưa làm task đỏ)

Results published:
  H1: SUCCESS
  H2: FAILURE
~~~

Đây là mô phỏng logic, **không phải định dạng log chính thức** của mọi phiên bản Pact JVM. Khi log không nêu pending, kiểm tra cách bật debug/diagnostics của verifier và thông tin Broker trả về. Đừng tự suy pending từ mỗi mã lỗi hoặc từ việc job kết thúc xanh.

### Nếu build vẫn đỏ sau khi bật pending

Đọc **lỗi gốc** trước khi thay đổi cấu hình:

- Có mismatch của pact **non-pending** không?
- Có **unit test, Spring context, database** hoặc test khác fail không?
- Pact có được lấy qua Broker với provider branch chính xác không?
- Provider version có bị thiếu khiến việc publish gặp lỗi không?
- Test đang chạy theo **webhook contract changed** chứ không phải release pipeline của provider không?
- Có chính sách deploy riêng hoặc Can-I-Deploy đang chặn không?

Không nên ép toàn bộ job `ignoreFailures = true` hoặc `continue-on-error`; điều đó làm mất cơ chế phân biệt pact được hỗ trợ với pact mới.

## 17. Liên hệ với Spring Cloud Contract

**Spring Cloud Contract (SCC)** là một workflow contract testing khác trong hệ Java/Spring. Nó có thể dùng DSL để mô tả hợp đồng, sinh provider tests và sinh stubs, rồi phát hành artifact theo version. Nhưng **pending pacts là cơ chế cụ thể của Pact Broker/Pact provider verifier**, không tự áp dụng cho mọi SCC generated test hoặc stub repository.

| Nội dung | Pact + Pact Broker | Spring Cloud Contract |
|---|---|---|
| Nguồn hợp đồng | Thường từ Pact consumer tests | Contract DSL trong quy trình SCC |
| Provider verification | Verifier đọc Pact và matching rules | Generated provider tests theo SCC |
| Pending pact | Broker tính từ content, branch, verification history | Không mặc định có cơ chế y hệt |
| Phát hành artifact | Pact artifact + verification results theo application version | Contract/stub artifacts theo version |
| Gate triển khai | Can-I-Deploy dựa trên Matrix nếu có dữ liệu | Cần thiết kế policy tương thích riêng với nguồn contract/stub |

Đừng dùng cụm từ “SCC pending” chỉ vì một generated test được cho phép fail. Muốn tương đương về mục tiêu vận hành, cần thiết kế **gating theo phiên bản và mức độ được hỗ trợ**, đồng thời ghi nhận những contract mới chưa sẵn sàng. Không được tráo đổi việc nới test với một cơ chế lịch sử acceptance được quản lý bài bản.

## 18. Bài tập phân tích: bốn kết quả provider CI

Giả sử provider order-service đang ở branch main. Broker chọn ba pact:

- H1: consumer production, đã verify thành công trước đó trên main.
- H2: consumer main mới thêm `currency`, chưa từng verify thành công trên main.
- H3: consumer feature branch, được chọn thêm qua WIP.

Hãy phân tích bốn lần chạy sau:

**Lần A:** H1 PASS, H2 FAIL, H3 FAIL.

Dự kiến: H1 non-pending thành công; H2 pending; H3 WIP pending. Pact verification task có thể xanh, **nhưng kết quả Broker của H2/H3 vẫn là failure**. Consumer của H2/H3 chưa thể coi tương thích đã được chứng minh.

**Lần B:** Provider implement tính năng, H1 PASS, H2 PASS, H3 FAIL.

Dự kiến: task có thể xanh. Nếu publish thành công, H2 được ghi nhận success trên main. H3 vẫn pending và fail.

**Lần C:** Provider chạy lại không thay code, H1 PASS, H2 FAIL, H3 FAIL.

Sau khi Broker đã nhận success H2 từ main ở lần B, H2 không còn pending trên main theo cơ chế acceptance. **H2 FAIL bây giờ có thể làm task đỏ**; không được cho rằng “H2 từng là pact mới nên mãi mãi được miễn”.

**Lần D:** H1 FAIL, H2 PASS, H3 PASS.

Dự kiến: H1 non-pending đang bảo vệ một contract đã hỗ trợ, nên **task phải đỏ** dù H2/H3 không có lỗi. Điều này cho thấy pending giúp giữ tương thích ngược chứ không thay thế nó.

Tự hỏi thêm: nếu lần B chỉ pass trên provider branch `feat/currency` mà main chưa verify thành công, lần C trên main có chắc chắn tính H2 là non-pending không? **Không**: phải xét lịch sử **provider branch** mà Broker sử dụng, thay vì dùng một pass từ nhánh khác để suy ra main đã chấp nhận.

## 19. Checklist trước khi bật pending trong CI/CD

- [ ] Nhận diện rõ **provider changed pipeline** và **contract changed/webhook pipeline**.
- [ ] Provider lấy pact qua Broker với consumer selectors có chủ đích, không chỉ dùng một Pact JSON tĩnh.
- [ ] Các consumer đang **deployed/released** được chọn để bảo vệ tích hợp hiện hành.
- [ ] Consumer có version và branch chính xác khi publish pact; main branch được khai báo phù hợp trên Broker.
- [ ] Provider có version bất biến và branch thực khi verify.
- [ ] Bật pending qua Pact JVM integration được phiên bản đang dùng hỗ trợ.
- [ ] Khi dùng JVM properties, truyền cho **test JVM**, không chỉ tiến trình Gradle/Maven cha.
- [ ] Bật và kiểm tra **publish verification results** trong CI.
- [ ] Không coi mismatch pending là success; kết quả failed vẫn phải được ghi lại.
- [ ] Kiểm tra pact non-pending fail có làm provider task đỏ.
- [ ] Không ép mọi test fail thành job xanh bằng `ignoreFailures` hoặc cơ chế tương tự.
- [ ] Tách **pending status** khỏi **WIP selection**; kiểm soát khoảng thời gian WIP nếu dùng.
- [ ] Đọc log để biết số pact/interactions thực sự được chạy.
- [ ] Không dùng success trên feature branch để tuyên bố main/prod đã hỗ trợ nếu chưa có bằng chứng.
- [ ] Giữ Can-I-Deploy làm cổng triển khai theo **version và environment**.
- [ ] Duy trì provider state cô lập và matcher đủ chặt để failure phản ánh đúng lỗi tích hợp.
- [ ] Khi nâng Pact JVM/Broker, đối chiếu lại API pending, branch, selectors và publication theo phiên bản thực tế.

## 20. Tài liệu tham khảo chính thức

Các trang sau giải thích cách Broker tính pending, chọn WIP và những property dành cho Java/JVM; nên kiểm tra với phiên bản thư viện đang dùng trong dự án:

- [Pact Docs — Pending pacts](https://docs.pact.io/pact_broker/advanced_topics/pending_pacts)
- [Pact Docs — Work In Progress pacts](https://docs.pact.io/pact_broker/advanced_topics/wip_pacts)
- [Pact Docs — Provider verification results](https://docs.pact.io/pact_broker/advanced_topics/provider_verification_results)
- [Pact JVM — System properties](https://docs.pact.io/implementation_guides/jvm/docs/system-properties)
- [Pact JVM — JUnit 5 provider integration](https://github.com/pact-foundation/pact-jvm/tree/master/provider/junit5)

---

**Kết luận:** **Pending pact không làm một verification thất bại trở thành thành công.** Nó thay đổi **mức ảnh hưởng của mismatch lên build provider** khi nội dung hợp đồng chưa được provider branch tương ứng chấp nhận, trong khi Broker vẫn có thể nhận một verification result là **failure**. Khi provider đã verify thành công và công bố acceptance, cùng nội dung pact trở thành nghĩa vụ tương thích phải được bảo vệ khỏi regression. Kết hợp pending với **selectors đúng, WIP có kiểm soát, nhánh và version bất biến, công bố kết quả trung thực cùng Can-I-Deploy** giúp Java/Spring services triển khai độc lập mà vẫn bảo vệ các consumer thực sự đang chạy.

