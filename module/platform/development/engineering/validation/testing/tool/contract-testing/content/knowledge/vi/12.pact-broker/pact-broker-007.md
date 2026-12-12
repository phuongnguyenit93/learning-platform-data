# Công bố kết quả xác minh gắn đúng provider version

Trong kiểm thử hợp đồng (*contract testing*), chạy **Pact provider verification** thành công trên máy hoặc trong CI mới chỉ tạo ra kết quả của **một lượt kiểm thử**. Để các nhóm khác và cổng triển khai biết phiên bản provider nào tương thích với các hợp đồng consumer, cần **công bố (publish) verification result lên Pact Broker và gắn kết quả với đúng provider version**.

Sai lầm phổ biến là dùng một tên chung như `latest` hay `main` làm provider version, quên bật tính năng publish, hoặc chạy test trên commit A nhưng công bố kết quả với version của commit B. Khi ấy dashboard có thể trông “xanh”, nhưng bằng chứng tương thích không còn tương ứng với phần mềm dự định triển khai.

Bài học thuộc chương **Pact Broker** của thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Ta sẽ hiểu bản ghi verification trong Broker đại diện cho điều gì, cấu hình Pact JVM/JUnit 5 để công bố kết quả, cách đặt và truyền provider version trong CI/CD, phân biệt branch và version, xử lý pending/WIP Pact, rồi sử dụng kết quả một cách thận trọng trong cổng phát hành.

## 1. Công bố Pact và công bố kết quả xác minh là hai việc khác nhau

Hệ sinh thái Pact có hai chiều thông tin:

1. **Consumer công bố Pact:** một phiên bản `checkout-app` chạy consumer test với Pact mock server, tạo tệp Pact mô tả các request/response mà nó cần từ `order-service`, rồi publish Pact gắn với **consumer version**.
2. **Provider công bố verification result:** một phiên bản `order-service` tải các Pact được chọn, khởi động provider thật, xác minh từng interaction rồi publish kết quả gắn với **provider version**.

```mermaid
flowchart TD
    A[checkout-app commit C1] --> B[Consumer Pact tests]
    B --> C[Pact Broker: Pact + consumer version C1]
    D[order-service commit P1] --> E[Provider verification trên mã P1]
    C --> E
    E --> F[Broker: verification result + provider version P1]
    F --> G[Kiểm tra tương thích phiên bản]
    G --> H[Quyết định deploy]
```

| Đối tượng | Ai tạo? | Gắn với thông tin nào? | Dùng để làm gì? |
|---|---|---|---|
| **Pact** | Consumer test | Tên consumer, provider, **consumer version**, nội dung hợp đồng | Diễn đạt nhu cầu giao tiếp của một phiên bản consumer |
| **Verification result** | Provider verifier | Pact cụ thể được xác minh, tên provider, **provider version**, PASS/FAIL cùng metadata tương ứng | Ghi nhận provider version đã đáp ứng hợp đồng nào |
| **Deployment/release record** | Quy trình triển khai | Ứng dụng, version, môi trường | Cho Broker biết phiên bản nào đang hoặc sẽ chạy ở môi trường đó |
| **Compatibility decision** | Công cụ/chính sách triển khai | Các version và kết quả liên quan | Quyết định cặp phiên bản định triển khai có bằng chứng tương thích hay không |

**Không được đánh đồng:** `Provider verification PASS` không có nghĩa `Pact đã được publish`, và `Pact đã ở Broker` cũng không có nghĩa đã có verification result cho provider version hiện tại. Việc **đã xác minh**, **đã công bố kết quả** và **đã triển khai** là ba trạng thái khác nhau.

## 2. Provider version phải định danh chính xác mã hoặc artifact được xác minh

Giả sử đội `order-service` có hai bản build:

| Provider build | Commit Git | Thay đổi | Kết quả verify Pact checkout |
|---|---|---|---|
| `P1` | `8ac41e9` | `GET /orders/{id}` trả `200` theo hợp đồng | PASS |
| `P2` | `d52b7f0` | Đổi response `orderId` thành `id` | FAIL |

Nếu cả hai job đều công bố với `providerVersion = "latest"`, người đọc Broker khó xác định kết quả thuộc binary nào. Trường hợp khác, job thực thi mã `P1` nhưng gắn version `d52b7f0`: Broker có thể nhận kết quả PASS được gắn nhầm sang `P2`, tạo tín hiệu sai cho phát hành.

**Quy tắc cốt lõi:** provider version được publish phải là **định danh của đúng phiên bản ứng dụng đã được kiểm thử**, đồng thời phải được dùng nhất quán khi xây dựng artifact, công bố result và ghi nhận deployment.

Trong hệ thống CI/CD, cách đơn giản là dùng **commit SHA** nếu build có thể tái tạo và mỗi version được coi là một bản mã nguồn cố định. Nếu cùng commit tạo ra những artifact thực sự khác nhau bởi dependency, cấu hình hoặc biến thể build, có thể cần version kết hợp build ID hoặc artifact digest để phân biệt; quan trọng là **một version không được nhập nhằng giữa nhiều binary có hành vi khác nhau**.

### Phân biệt version với branch và môi trường

| Trường | Ví dụ | Vai trò |
|---|---|---|
| **Provider name** | `order-service` | Định danh dịch vụ provider |
| **Provider version** | `8ac41e9d...` hoặc release artifact `2.8.4+build.51` | Định danh phiên bản provider đã được verify |
| **Provider branch** | `main`, `release/2.8` | Metadata nhánh nguồn để Broker hiểu luồng phát triển |
| **Deployment environment** | `test`, `staging`, `production` | Nơi phiên bản đang chạy hoặc được cân nhắc triển khai |
| **Consumer version** | `c7f33a1...` | Phiên bản của ứng dụng đã tạo Pact |

**Branch không phải version**: nhánh `main` có thể trỏ tới commit mới mỗi ngày. **Environment không phải version**: production có thể đang chạy `P1` nhưng chuẩn bị thay bằng `P2`. Không dùng chuỗi `"production"` hoặc `"main"` làm provider version chỉ vì chúng dễ đọc.

## 3. Pact Broker lưu quan hệ tương thích theo đúng nội dung hợp đồng

Một kết quả xác minh có ý nghĩa gần với phát biểu:

> Provider `order-service` phiên bản `P1` đã được xác minh với **nội dung Pact liên quan của consumer** và đạt PASS tại một thời điểm kiểm thử.

Nội dung Pact có thể được nhiều consumer version sử dụng nếu hợp đồng không đổi; Broker có thể tái sử dụng thông tin liên quan theo nội dung/version semantics mà nó hỗ trợ. Tuy vậy, không nên giản lược thành “P1 tương thích với mọi phiên bản checkout” chỉ vì đã verify một Pact nào đó.

Ví dụ:

| Consumer | Consumer version | Pact yêu cầu | Provider version | Kết quả |
|---|---|---|---|---|
| `checkout-app` | `C1` | `GET /orders`, `POST /orders` | `P1` | PASS |
| `checkout-app` | `C2` | Thêm trường bắt buộc trong response | `P1` | FAIL |
| `admin-console` | `A1` | `DELETE /orders/{id}` | `P1` | Chưa được xác minh |
| `checkout-app` | `C2` | Pact như trên | `P2` | PASS sau khi provider sửa |

Từ bảng này không thể kết luận `P1` an toàn cho `C2` hoặc `A1`. Việc công bố đúng version làm cho **mismatch, thiếu verification và kết quả thành công** được phân biệt rõ. Đây là nền tảng của kiểm tra tương thích trước deploy.

### “Không có kết quả” khác “PASS” và khác “FAIL”

- **PASS:** đã thực thi các interaction liên quan và đáp ứng matcher theo một lượt verification hợp lệ.
- **FAIL:** có lượt verification nhưng provider không đáp ứng một hoặc nhiều interaction hoặc lỗi thực thi khiến việc xác minh không đạt; xem nguyên nhân.
- **Chưa xác minh / không có dữ liệu:** không có bằng chứng tương ứng cho version và Pact cần thiết. Không suy ra PASS từ khoảng trống dữ liệu.

Với pipeline chỉ nạp được **0 Pact hoặc chạy 0 interaction**, một exit code thành công không tạo ra bằng chứng tương thích hữu ích cho phạm vi mong đợi. CI nên kiểm tra số hợp đồng/tương tác đã được chọn và đã thực thi.

## 4. Dòng công việc chuẩn: test → publish → đánh giá triển khai

Một quy trình rõ ràng cho `order-service` gồm:

```mermaid
flowchart TD
    A[CI checkout đúng commit provider] --> B[Build artifact / xác định provider version]
    B --> C[Khởi động Spring provider và database test]
    C --> D[Chọn Pact từ cùng Pact Broker]
    D --> E[Run Pact provider verification]
    E --> F{Interactions đã chạy đủ?}
    F -->|Không| X[Fail / điều tra thiếu hợp đồng]
    F -->|Có| G[Publish result với provider version chính xác]
    G --> H[Kiểm tra result trong Broker]
    H --> I[can-i-deploy cho version/môi trường mục tiêu]
    I --> J{Được phép triển khai?}
    J -->|Có| K[Deploy chính artifact đã verify]
    J -->|Không| L[Dừng và điều tra]
```

Trong thực tế, **một lượt verification FAIL cũng nên được ghi nhận trên Broker** khi cơ chế publish đã cấu hình đúng, để các bên nhìn thấy incompatibility. Điều đó không có nghĩa được deploy: pipeline có thể báo đỏ hoặc áp dụng chính sách pending riêng. Cần tách:

1. **Ghi nhận kết quả thực tế** (PASS/FAIL) vào Broker.
2. **Quyết định cho phép phát hành** dựa trên kết quả, phiên bản và chính sách.

Nếu chỉ publish khi PASS, hệ thống có thể thiếu thông tin về những thay đổi đang phá vỡ hợp đồng, gây khó khăn cho phối hợp giữa nhóm consumer và provider.

## 5. Ví dụ Pact JVM JUnit 5 trên provider Spring Boot

Một lớp provider verification thường nạp Pact từ Broker, tạo HTTP target tới ứng dụng Spring thật và đăng ký các provider state:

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

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("order-service")
@PactBroker(url = "https://broker.example.invalid")
class OrderProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderContractFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order O-700 exists")
    void existingOrder() {
        fixture.resetOrders();
        fixture.insertOrder("O-700", "CREATED");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

**Đây là khung minh họa, không phải lớp hoàn chỉnh để chạy ngay**: `OrderContractFixture` là helper dự án tự định nghĩa; cần đầy đủ dependency, database test, cách khởi động ứng dụng, Broker credentials, selector consumer versions và những state handler còn lại. `https://broker.example.invalid` là domain ví dụ không thể truy cập được; URL thực phải được truyền an toàn từ môi trường dự án.

Điểm chính ở đây là **nguồn Pact phải có liên hệ với Broker**, và **version/điều kiện publish do cấu hình của lượt verification cung cấp**. `@Provider("order-service")` xác định *tên provider*, **không phải provider version**. Không đặt tên commit SHA vào `@Provider`; đó sẽ làm tên dịch vụ thay đổi theo build và không khớp hợp đồng.

`@State` chuẩn bị dữ liệu trước request, còn `HttpTestTarget` đảm bảo verifier gọi controller/service Spring thật. Nếu state setup sai hoặc verifier trỏ vào một ứng dụng khác, một result được publish vẫn không đại diện đúng cho bản provider cần bảo vệ.

### Pact local và Pact Broker khác nhau ở việc công bố kết quả

Nếu dùng `@PactFolder("src/test/resources/pacts")`, provider test có thể xác minh một JSON lấy từ thư mục local mà **không biết nguồn Pact trên Broker**. Đừng mặc định kết quả local đó tự được ghi lên Broker: việc publish result phụ thuộc đường nạp Pact, metadata Broker, cấu hình verifier và hỗ trợ của phiên bản Pact JVM.

Trong pipeline cần công bố verification result vào Broker, cách rõ ràng là **nạp Pact từ Broker** với các selector đúng và bật publish results. Có thể dùng local để debug tương tác, nhưng không nên sử dụng một file local không biết consumer version làm bằng chứng tương thích của toàn bộ môi trường.

## 6. Bật publish verification result bằng cấu hình Pact JVM

Ở các phiên bản Pact JVM provider hỗ trợ cấu hình system properties tương ứng, các property thường dùng là:

| Cấu hình | Mục đích | Giá trị ví dụ |
|---|---|---|
| `pact.verifier.publishResults` | Bật công bố kết quả xác minh lên Broker | `true` |
| `pact.provider.version` | Định danh **phiên bản provider đang được verify** | `8ac41e9d...` |
| `pact.provider.branch` | Gắn metadata nhánh provider khi được phiên bản Pact JVM hỗ trợ | `main` |

Ví dụ chạy bài provider test bằng Maven trong một môi trường CI **đã cung cấp credentials Broker an toàn**:

```bash
mvn -B test \
  -Dtest=OrderProviderPactTest \
  -Dpact.verifier.publishResults=true \
  -Dpact.provider.version="$PROVIDER_VERSION" \
  -Dpact.provider.branch="$PROVIDER_BRANCH"
```

Ví dụ lệnh **chỉ để minh họa cấu hình**, không được thực thi trong bài học. `PROVIDER_VERSION` và `PROVIDER_BRANCH` phải được **CI cung cấp từ chính commit/artifact đang chạy**, không gán bằng literal `latest` hoặc giá trị lấy lại từ branch HEAD sau khi build đã bắt đầu. Đối với Maven/PowerShell/Gradle, cú pháp truyền biến môi trường và các property có thể khác; người thực hiện cần sử dụng kiểu shell đúng.

Nếu dùng Gradle, ý tưởng là chuyển các system properties vào **JVM chạy JUnit test**, không chỉ đặt một biến trong process Gradle mà Pact verifier không nhìn thấy:

```kotlin
tasks.test {
    useJUnitPlatform()

    systemProperty(
        "pact.verifier.publishResults",
        providers.environmentVariable("PACT_PUBLISH_RESULTS")
            .orElse("false").get())

    systemProperty(
        "pact.provider.version",
        providers.environmentVariable("PROVIDER_VERSION").get())

    systemProperty(
        "pact.provider.branch",
        providers.environmentVariable("PROVIDER_BRANCH")
            .orElse("main").get())
}
```

Đây là **mẫu Gradle Kotlin DSL**, cần điều chỉnh theo cấu trúc test tasks, CI variables và phiên bản Gradle của repository. Nếu task provider contract verification không phải `test` thông thường, phải truyền property cho **đúng task** chứa JUnit provider tests. Không nên tự gán `"main"` mặc định nếu job thực sự chạy một nhánh khác; trong pipeline nghiêm ngặt, nên fail khi thiếu thông tin cần thiết thay vì giả định.

**Lưu ý phiên bản:** tên property và khả năng publish branch metadata cần được đối chiếu với **Pact JVM đang được dự án khóa version**. Không tự đặt các khóa tùy ý trong `application.yml` và giả định verifier sẽ đọc được; có thể phải dùng JVM system properties, cấu hình test task hoặc cơ chế cấu hình mà Pact JVM của dự án hỗ trợ.

## 7. Lấy provider version từ đâu trong CI?

Một version tốt cần có các tính chất:

1. **Cụ thể:** xác định duy nhất bản code/artifact mà test đã chạy.
2. **Ổn định:** cùng artifact khi được promote từ test sang production vẫn giữ đúng version.
3. **Truy vết được:** tìm lại được commit, build job, source artifact và thời điểm verification.
4. **Không trùng mơ hồ:** không dùng cùng version cho hai artifact có hành vi khác nhau.
5. **Nhất quán xuyên suốt:** giá trị gắn trên verification result khớp version mà deployment record và cổng tương thích sử dụng.

Trong pipeline Git, một cách là **chốt commit SHA lúc checkout**, không lấy `origin/main` ở một thời điểm khác. Sau đó build, verify và publish cùng định danh:

```text
PROVIDER_VERSION = CI_COMMIT_SHA_OF_CHECKED_OUT_SOURCE
PROVIDER_BRANCH  = CI_BRANCH_OF_CHECKED_OUT_SOURCE
ARTIFACT_ID      = immutable build artifact / digest

verify(order-service at PROVIDER_VERSION)
publish_verification(providerVersion = PROVIDER_VERSION)
deploy(ARTIFACT_ID built from PROVIDER_VERSION)
record_deployment(providerVersion = PROVIDER_VERSION)
```

Đây là **pseudocode quy trình**, không phải pipeline có thể chạy trực tiếp. Với build không tái tạo được hoặc có nhiều biến thể từ một commit, version có thể cần bao gồm build ID hoặc định danh artifact bất biến. Tránh một CI job xây bản mới sau verification rồi vẫn gắn version của bản cũ.

### Sai lầm lấy HEAD của nhánh sau khi verify

Ví dụ lúc bắt đầu job, `main` trỏ tới `P1`. Provider test chạy trên `P1`, nhưng trong thời gian test có commit mới `P2` lên `main`. Nếu script cuối job truy vấn lại `main` và công bố version `P2`, result **bị gắn cho mã chưa được test**.

Giải pháp là xác định provider version **từ nguồn đã checkout hoặc artifact thực sự được deploy/test**, lưu một giá trị bất biến xuyên suốt các bước. Metadata branch có thể vẫn là `main`, nhưng identity của build phải là `P1`.

## 8. Broker credentials và quyền publish

Provider CI cần **ít nhất hai khả năng riêng**:

- **Đọc hợp đồng:** truy xuất Pact từ đúng Broker và đúng tập consumer versions.
- **Ghi kết quả:** công bố verification result cho provider version.

Tùy cấu hình Broker, token cho quyền chỉ đọc có thể cho verifier **tải Pact thành công nhưng publish result bị từ chối**. Bài test có thể đã gửi HTTP và in PASS trong log nhưng không có dữ liệu mới để cổng triển khai sử dụng.

Cần đặt credentials trong **CI secret manager hoặc biến môi trường bí mật**, truyền tới Pact JVM theo đúng cơ chế xác thực mà bản thư viện hỗ trợ. Không ghi token trong annotation `@PactBroker`, mã nguồn, lệnh được log nguyên văn hoặc tệp Pact. Nếu CI quản lý nhiều Broker (dev/staging/production), phải chắc chắn **consumer publish và provider verification sử dụng cùng nguồn dữ liệu có chủ đích**; publish result sang một Broker khác sẽ không giải quyết những Pact được phát hành ở Broker ban đầu.

Trong log, kiểm tra ít nhất: kết nối nguồn Pact thành công, interactions được chọn, việc verification hoàn thành, thao tác publish đã được thực hiện và Broker phản hồi thành công. **HTTP 200 ở provider test không phải HTTP thành công của API publish Broker**; đó là hai điều kiện độc lập.

## 9. Chọn Pact đúng phạm vi trước khi công bố result

Provider version chính xác vẫn chưa đủ nếu verifier **không chạy đúng tập hợp Pact**. `order-service` có thể phục vụ nhiều consumer đang ở các phiên bản khác nhau.

| Consumer | Phiên bản | Tình trạng minh họa | Hợp đồng cần cân nhắc |
|---|---|---|---|
| `checkout-app` | `C1` | Đang chạy ở production | Hợp đồng của `C1` |
| `checkout-app` | `C2` | Pull request/feature mới | Hợp đồng mới nếu workflow cần kiểm tra sớm |
| `admin-console` | `A1` | Đang chạy ở production | Hợp đồng của `A1` |

Pact Broker có các cơ chế chọn **consumer versions**, branch, tag hoặc những phiên bản đã được triển khai/phát hành tùy chức năng và cách cấu hình. Nhóm cần xác định chính sách chọn trước khi gọi verifier: bảo vệ consumer đang chạy, kiểm tra yêu cầu mới hay cả hai.

Không được mặc định `@PactBroker` mà không có selector bổ sung sẽ tải **mọi Pact liên quan đến mọi consumer version**. Hành vi mặc định, cú pháp selector và hỗ trợ pending/WIP khác nhau giữa các phiên bản thư viện; phải kiểm tra kết quả selection thực tế của pipeline.

### Đếm và nhận diện interactions

Trong báo cáo test CI, lưu lại:

- Tên provider và phiên bản provider đã xác minh.
- Consumer/version hoặc nội dung Pact được chọn từ Broker.
- Số interaction thực thi; tên interaction có ý nghĩa.
- Những state handler nào được áp dụng.
- PASS/FAIL của interaction và tình trạng công bố result.

Nếu selector không chọn Pact nào vì consumer chưa publish, filter sai nhánh hoặc token không đủ quyền, nên **báo thiếu bằng chứng** theo chính sách CI thay vì mặc định thành công. Với trường hợp provider hoàn toàn mới chưa có consumer hợp đồng, CI cần chính sách minh bạch thay vì làm như đã verify compatibility.

## 10. Pending Pact và WIP Pact không đổi ý nghĩa của kết quả

Pact Broker có cơ chế hỗ trợ phối hợp thay đổi giữa các nhóm như **pending pacts** và, ở những môi trường/phiên bản hỗ trợ, **work-in-progress (WIP) pacts**:

- **Pending:** một thay đổi hợp đồng từ consumer mới có thể chưa được provider hỗ trợ. Với cơ chế pending được cấu hình, một verification FAIL trong một số điều kiện có thể **không làm pipeline provider thất bại ngay**, giúp hai nhóm phát triển độc lập.
- **WIP:** cơ chế lựa chọn các Pact chưa nằm trong các selector thông thường nhưng đáng được provider kiểm tra sớm, tùy Broker và cấu hình verifier.

Điểm phải giữ rõ: **FAIL vẫn là FAIL về tính tương thích**. Một failure được coi pending và không chặn build **không** biến thành một verification PASS; cổng triển khai cần dựa trên kết quả thực tế và quan hệ phiên bản có hiệu lực.

Ví dụ:

```text
checkout-app C2 publish Pact mới đòi status = CONFIRMED
order-service P1 vẫn trả status = CREATED

Provider CI chạy P1:
  - thực thi Pact C2: FAIL
  - pending policy có thể cho provider build tiếp tục
  - Broker vẫn cần biết P1 chưa tương thích với Pact C2

Provider P2 được sửa để đáp ứng:
  - verify Pact C2: PASS
  - publish result gắn chính xác provider version P2
  - sau đó mới đánh giá cặp version để deploy
```

Đừng tắt publish trên các nhánh feature chỉ để tránh thấy FAIL. Phần lớn giá trị của Broker là cung cấp **thông tin thay đổi hợp đồng đang được hỗ trợ hoặc chưa được hỗ trợ**. Nếu không cần publish cho một số loại CI job, chính sách ấy phải được định nghĩa rõ để không gây hiểu lầm “không có kết quả là PASS”.

## 11. Đọc kết quả trên Broker và xác nhận đúng provider version

Sau khi chạy provider verification, không nên dừng ở việc `mvn test` hoặc `gradle test` có exit code 0. Cần xác định **bản ghi đã đến Broker** và gắn đúng version.

Một checklist quan sát hợp lý:

1. Broker hiển thị provider name là `order-service`, không phải `checkout-app`.
2. Provider version của result đúng **commit/artifact mà job vừa verify**.
3. Branch metadata tương ứng với nguồn provider đã checkout, nếu nhóm sử dụng branch.
4. Pact/consumer version được xác minh là những hợp đồng job dự định chọn.
5. Thời điểm kết quả và CI build link (nếu cấu hình hỗ trợ) khớp lượt test.
6. Kết quả PASS/FAIL được hiển thị đúng; pending không được hiểu nhầm thành PASS.
7. Những Pact còn thiếu verification được nhìn thấy, không bị bỏ qua âm thầm.

Các thông tin phụ như `build URL`, `branch` hoặc metadata CI có thể giúp điều tra, nhưng **không thay thế provider version**. Một link build không đủ để công cụ tính compatibility nếu bản ghi verification đã gắn sai định danh.

### Trường hợp cùng version được publish nhiều lần

Rerun một bài test trên **cùng artifact P1** có thể tạo thêm lịch sử verification cho cùng provider version. Đây là khác với việc dùng cùng version `P1` để chỉ hai binary khác nhau. Trong pipeline, cần phân biệt rõ **rerun để kiểm tra lại một artifact bất biến** với **rebuild thay đổi nội dung nhưng giữ nhãn version cũ**. Trường hợp sau làm mất độ tin cậy của chứng cứ.

## 12. Gắn verification result với cổng triển khai

Pact Broker có thể hỗ trợ công cụ như `can-i-deploy` để kiểm tra khả năng triển khai của **phiên bản cụ thể** vào **môi trường mục tiêu**, dựa trên các kết quả verification và thông tin deployment/release mà nhóm đã ghi nhận.

Một ví dụ minh họa ý định:

```text
Candidate artifact: order-service P2
Target environment: production
Currently deployed consumer versions:
  checkout-app C1
  admin-console A1

Required evidence:
  P2 vs Pact of C1: PASS
  P2 vs Pact of A1: PASS

Decision:
  if required verification evidence exists and is compatible:
      allow promotion of the same artifact P2
  else:
      block and investigate
```

Đây là **mô hình ra quyết định**, không phải kết quả thực tế từ Broker. Cú pháp lệnh CLI/HTTP API, cách xác định môi trường và deployment records phụ thuộc phiên bản Pact Broker/CLI. Cần tham chiếu đúng nguồn dữ liệu của tổ chức và **công bố thông tin deployment sau khi triển khai thành công**, tránh coi một phiên bản “đã deploy” chỉ vì pipeline dự tính deploy.

**Không dùng `can-i-deploy` với một version khác version đã verify.** Ví dụ provider test chạy `P2` nhưng job deploy lấy artifact `P3` từ `latest` sẽ phá vỡ chuỗi bằng chứng, dù lệnh can-i-deploy đối với `P2` trả thành công.

### Vì sao publish result chưa đủ để quyết định deploy?

Một result PASS chỉ áp dụng cho **Pact/phiên bản cụ thể đã được xác minh**, trên trạng thái test mà verifier tạo được. Nó không thay thế:

- Integration tests, security tests, migration tests và kiểm tra vận hành khác.
- Việc xác nhận provider đang chạy đúng artifact/feature flags cấu hình của bản verify.
- Việc kiểm tra tất cả consumer versions có mặt ở môi trường mục tiêu.
- Quá trình ghi nhận deployment/release đúng version để các lần tính compatibility sau không dùng dữ liệu cũ.

Pact Broker là nền tảng **quản lý bằng chứng tương thích**, không tự bảo đảm toàn bộ chất lượng phát hành.

## 13. Các anti-pattern khiến kết quả công bố sai

| Anti-pattern | Vì sao nguy hiểm? | Thay bằng |
|---|---|---|
| `pact.provider.version=latest` | Nhiều binary dùng cùng một tên | Commit SHA/build version bất biến |
| Dùng `main` làm provider version | Branch dịch chuyển theo thời gian | Version cho commit, branch lưu riêng |
| Provider test chạy `P1` nhưng publish `P2` | Kết quả được gắn vào bản không được xác minh | Lấy version từ checkout/artifact cố định |
| Test local `@PactFolder` nhưng nghĩ result tự có ở Broker | Không có thông tin nguồn Broker hoặc publish metadata phù hợp | Đọc Pact từ Broker và cấu hình publish cho CI |
| Tắt `pact.verifier.publishResults` trong provider CI | Chỉ có log test, Broker không có result mới | Bật publish ở job cần tạo evidence |
| Token chỉ có quyền đọc Pact | Verification có thể chạy nhưng upload result thất bại | Cấu hình quyền ghi cần thiết và kiểm tra phản hồi |
| Nạp một Pact cũ rồi kết luận provider hỗ trợ mọi consumer | Coverage không đủ | Chọn đúng consumer versions và kiểm tra count |
| Chỉ xem màu xanh của build khi pending Pact FAIL | Xanh pipeline không đồng nghĩa tương thích | Xem result thực tế và dùng deployment gate |
| Không ghi deployment record sau release | Broker không biết version đang chạy | Ghi version/environment khi triển khai thành công |
| Verify bằng config profile khác hẳn deployment | Artifact/test behavior không phản ánh bản phát hành | Giữ bản build giống nhau, kiểm soát khác biệt cấu hình có chủ đích |

Các anti-pattern này đều có thể làm hỏng **tính truy xuất của kết quả**, dù bản thân một interaction Pact đã được kiểm tra đúng kỹ thuật.

## 14. Chẩn đoán lỗi publish verification result

| Triệu chứng | Nguyên nhân thường gặp | Bước điều tra |
|---|---|---|
| Log verify PASS nhưng Broker không có result | Chưa bật publish, Pact nạp từ local hoặc upload không được thực hiện | Kiểm tra `pact.verifier.publishResults`, Pact loader và log publish |
| Broker báo lỗi xác thực khi publish | Token thiếu quyền ghi hoặc cấu hình sai Broker | Kiểm tra secret/permission mà không in token |
| Result xuất hiện dưới provider version cũ | CI tái dùng biến version hoặc artifact cũ | So commit checkout, artifact ID, version truyền vào JVM |
| Result gắn `latest`/`main` | Dùng branch/tag dịch chuyển làm identity | Tách provider version bất biến và branch metadata |
| Verification báo “0 interactions” | Selector, provider name, Broker/source hoặc JUnit discovery sai | Kiểm tra Pact selection và test runner |
| Một consumer đang chạy không được bảo vệ | Selector chỉ lấy một branch/version khác | Đối chiếu deployed consumer versions và selection policy |
| Provider PASS local, FAIL trên Broker | Nội dung Pact khác nhau hoặc có nhiều consumer/version | So sánh Pact được chọn, matcher và provider state |
| Result FAIL do `404` bất ngờ | Provider state fixture chưa chuẩn bị data hoặc sai target | Kiểm tra `@State`, DB/transaction và HTTP target |
| Build xanh khi một Pact mới FAIL | Pending policy có thể không làm đỏ job | Xem trạng thái compatibility thực, không chỉ exit code |
| `can-i-deploy` báo thiếu verification | Result chưa publish, sai provider version hoặc thiếu Pact cần thiết | Tìm bản ghi theo đúng version và hợp đồng |
| Release đã deploy nhưng Broker vẫn tính môi trường cũ | Deployment record chưa được cập nhật | Kiểm tra bước ghi version deployed/released |

Khi chẩn đoán, phân biệt ba tầng: **(a)** test provider có thật sự chạy và đạt không; **(b)** result có được **công bố** thành công không; **(c)** result có **gắn đúng version/Pact** phục vụ quyết định triển khai không. Một tầng PASS không đảm bảo hai tầng còn lại PASS.

## 15. Liên hệ Spring Cloud Contract và chiến lược hợp đồng

Spring Cloud Contract thường dựa trên **contract DSL** để sinh provider tests và stub; artifact stub có thể được version hóa và phân phối qua kho build. Pact đi theo mô hình consumer-driven phổ biến: consumer test sinh Pact, provider verifier đọc các Pact đã công bố và **publish verification result** lên Pact Broker theo provider version.

Hai công cụ có nguồn tạo hợp đồng và quy trình kết nối khác nhau. Không nên mặc định rằng build Spring Cloud Contract chỉ cần thêm `pact.provider.version` là có kết quả Pact Broker; đó là property của **Pact JVM verification**, không phải cơ chế chung của mọi công cụ kiểm thử hợp đồng.

Điểm chung vẫn là **truy xuất được quan hệ giữa hợp đồng, code được xác minh và artifact triển khai**. Nếu sinh stub cho `order-service` version `2.8.4` nhưng deploy binary khác cùng nhãn, consumer có thể thấy stub hoạt động dù API thực không tương thích — tương tự rủi ro publish Pact verification result với provider version sai.

## 16. Checklist kiểm tra publish result theo provider version

- [ ] Consumer đã publish Pact từ test sử dụng **client thật**, gắn đúng consumer version.
- [ ] Provider CI tải **đúng Pact từ Broker** và áp dụng selector cho các consumer versions cần bảo vệ.
- [ ] Test Pact JUnit 5 chạy trên **provider Spring thật**; provider state và test data độc lập.
- [ ] Số Pact và interaction được verify khớp phạm vi mong đợi, không coi 0 test là PASS.
- [ ] `pact.verifier.publishResults` được bật cho job cần tạo bằng chứng trên Broker.
- [ ] `pact.provider.version` xác định **chính artifact/commit provider** mà job vừa test.
- [ ] Provider branch lưu ở metadata riêng và đúng nhánh job chạy, không dùng branch thay version.
- [ ] CI không lấy lại branch HEAD động để gắn version sau khi verification đã chạy.
- [ ] Broker credentials có quyền đọc Pact và ghi verification result, được lưu trong CI secrets.
- [ ] Result thực sự xuất hiện ở **đúng Broker**, đúng provider name, version và nội dung Pact.
- [ ] FAIL/pending/không có kết quả được phân biệt rõ trong báo cáo và chính sách phát hành.
- [ ] Khi dùng `can-i-deploy`, kiểm tra **đúng version** của candidate và môi trường mục tiêu.
- [ ] Artifact được deploy là **artifact đã verify**, không phải bản build thay thế tình cờ.
- [ ] Sau khi deploy thành công, môi trường/phiên bản đã triển khai được ghi nhận theo quy trình Broker hỗ trợ.
- [ ] Không lấy màu xanh pipeline làm bằng chứng tương thích nếu thiếu result, selector sai hoặc chưa có đủ các consumer versions.

**Kết luận:** công bố kết quả Pact provider verification không chỉ là bật một cờ publish. Cần đảm bảo **hợp đồng được chọn đúng**, **provider thật được xác minh**, **kết quả được upload thành công** và **provider version gắn trên kết quả chính là bản phần mềm đã được kiểm thử và sẽ triển khai**. Khi những mắt xích này nhất quán, Pact Broker mới có thể cung cấp bằng chứng hữu ích để phát hiện breaking change và ra quyết định CI/CD giữa các dịch vụ Java/Spring.
