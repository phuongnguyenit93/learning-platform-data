# Phân biệt phiên bản ứng dụng, phiên bản hợp đồng và Pact Specification

Trong kiểm thử hợp đồng (*contract testing*), cụm từ **“version của Pact”** có thể chỉ ba thứ khác nhau: phiên bản ứng dụng đã tạo hoặc xác minh hợp đồng, phiên bản/nội dung của hợp đồng được lưu trên Pact Broker, hoặc **Pact Specification version** quy định cách biểu diễn tệp Pact. Nếu trộn lẫn chúng, hệ thống có thể công bố verification result cho sai bản build, bỏ sót consumer đang chạy hoặc coi lỗi không đọc được định dạng Pact là lỗi API.

Bài học thuộc chương **Phiên bản và nhánh** của module thực hành contract testing Java/Spring với Pact, Pact Broker và Spring Cloud Contract. Ta sẽ phân biệt từng loại version, mô hình hóa ví dụ consumer–provider, đọc metadata trong Pact JSON, quản lý branch/deployment, minh họa cấu hình Pact JVM/JUnit 5 và xây quy trình CI/CD tránh nhầm version khi đánh giá breaking change.

## 1. Một hợp đồng, nhiều loại phiên bản

Giả sử:

- `checkout-app` phiên bản `c81f90a` là **consumer**.
- `order-service` phiên bản `p52e4bc` là **provider**.
- Consumer test sinh Pact mô tả `GET /orders/{id}` với response `200` chứa `orderId` và `status`.
- File Pact dùng **Pact Specification V3**.
- Consumer test và provider verifier dùng các **phiên bản thư viện Pact JVM** tương ứng với bộ công cụ dự án.

Ta có thể đồng thời nói:

```text
Consumer application version:  c81f90a
Provider application version:  p52e4bc
Pact content:                  hợp đồng HTTP GET /orders/{id} + matching rules
Pact Specification:            V3 (metadata.pactSpecification.version)
Pact JVM library:              phiên bản dependency mà build sử dụng
Business API version:          ví dụ /v1/orders, nếu API có quản lý version
```

**Đây không phải sáu tên gọi của cùng một con số.** Mỗi giá trị có chủ sở hữu, mục đích, vòng đời và câu hỏi riêng. Consumer có thể nâng phiên bản ứng dụng mà không đổi Pact; provider có thể nâng phiên bản ứng dụng mà giữ nguyên response; một tệp Pact có thể được sinh theo specification mới hơn dù hành vi nghiệp vụ không đổi.

## 2. Bảng phân biệt nhanh các loại version

| Loại | Định danh cho | Ai tạo/quản lý? | Khi nào thường thay đổi? | Không có nghĩa là |
|---|---|---|---|---|
| **Consumer application version** | Build/commit của consumer | Nhóm consumer, CI | Consumer có release/build mới | Phiên bản định dạng Pact |
| **Provider application version** | Build/commit của provider | Nhóm provider, CI | Provider có release/build mới | Phiên bản hợp đồng của mọi consumer |
| **Pact contract content/version** | Nội dung tương tác giữa consumer và provider | Consumer test; Broker lưu và nhận diện nội dung | Các interactions, matchers hoặc metadata hợp đồng thay đổi | Một số SemVer được Pact tự tăng |
| **Pact Specification version** | Cấu trúc và tính năng định dạng Pact | Chuẩn Pact và công cụ sinh/đọc | Chọn hoặc nâng specification mà toolchain hỗ trợ | Version triển khai của ứng dụng |
| **Pact JVM/library version** | Bản phát hành các dependency Pact JVM | Maintainer thư viện; build dự án chọn | Nâng dependency | Pact Specification version bắt buộc trùng số |
| **Business API/schema version** | Giao ước công khai hoặc định dạng event nghiệp vụ | Nhóm sở hữu API/event | Thay đổi version theo chính sách API | Pact Broker consumer/provider version |
| **Git branch** | Dòng phát triển có head dịch chuyển | Git và CI | Commit mới được thêm vào nhánh | ID bất biến của bản build |
| **Environment deployment version** | Version ứng dụng thực tế đang chạy tại một môi trường | Quy trình deploy | Khi triển khai/release thành công | Version mới nhất trên nhánh |

Trong trao đổi giữa các nhóm, nên dùng tên đầy đủ như **provider application version** hoặc **Pact Specification V4** thay vì nói ngắn gọn “version 4” mà không có ngữ cảnh.

## 3. Phiên bản ứng dụng consumer và provider là hai trục độc lập

Hai ứng dụng không nhất thiết release cùng nhau. Ví dụ `checkout-app` thay giao diện và phát hành phiên bản mới, trong khi `order-service` vẫn phục vụ API cũ. Khi đó:

```text
checkout-app:  C1 -> C2 -> C3
order-service: P1 -------> P2
```

**Consumer application version** xác định mã đã tạo Pact qua consumer test. **Provider application version** xác định đúng bản mã/binary được chạy trong provider verification. Pact Broker có thể dùng hai trục này để ghi nhận kết quả tương thích theo những hợp đồng cụ thể.

Ví dụ cùng `checkout-app`:

| Consumer version | Thay đổi trong ứng dụng | Pact đối với order-service |
|---|---|---|
| `C1` | Gọi GET đơn hàng, đọc `orderId` | Hợp đồng A |
| `C2` | Đổi màu màn hình checkout | **Vẫn hợp đồng A** |
| `C3` | Cần thêm trường `deliveryWindow` trong response | Hợp đồng B |

**C2 là bản ứng dụng mới nhưng không nhất thiết là bản hợp đồng mới.** Nếu Pact được sinh với nội dung giống C1, Broker có thể gắn thêm consumer version C2 vào nội dung Pact đã có, theo cơ chế lưu trữ/version của Broker. Không cần sửa một trường `contractVersion` bằng tay chỉ vì consumer tăng số build.

Tương tự, `order-service` có thể phát hành P2 chỉ để cải thiện logging. P2 là một **provider application version mới** vẫn phải được xác minh và công bố kết quả gắn đúng P2; kết quả của P1 không mặc nhiên chứng minh binary P2 đã qua test.

### Chọn định danh ứng dụng không nhập nhằng

CI thường dùng commit SHA, build ID bất biến hoặc artifact digest. SemVer như `2.4.1` cũng được nếu pipeline bảo đảm mỗi nhãn chỉ một artifact có ý nghĩa tương ứng.

```text
Đúng:  providerVersion = Git commit/artifact thực tế được verify
Sai:   providerVersion = "latest"
Sai:   providerVersion = "main"
Sai:   verify artifact P1 nhưng publish với version P2
```

**Branch không thay cho version:** `main` chỉ nhánh và có thể dịch chuyển sau mỗi commit; SHA hoặc định danh artifact đại diện cho một bản cụ thể. Đừng truy vấn lại HEAD của nhánh sau khi test để gắn version nếu HEAD có thể đã thay đổi.

## 4. Phiên bản hợp đồng Pact là nội dung, không đơn giản là số release

Một **Pact** là bản mô tả các interactions giữa một consumer và một provider. Với HTTP, các interaction có thể chứa request, expected response, matching rules, provider states và generators. Với asynchronous messaging, Pact có thể mô tả message body và metadata mà consumer cần.

Khi consumer test thay đổi từ:

```json
{
  "orderId": "O-700",
  "status": "CREATED"
}
```

sang kỳ vọng có thêm trường mà consumer cần:

```json
{
  "orderId": "O-700",
  "status": "CREATED",
  "deliveryWindow": "MORNING"
}
```

thì **nội dung hợp đồng đã thay đổi**. Tuy vậy, Pact không yêu cầu nhóm tự tăng một trường `pactVersion: 2.0.0` trong JSON sau khi consumer test sinh tệp. Broker nhận Pact do consumer publish **kèm consumer application version**, lưu nội dung hợp đồng và quan hệ phiên bản để dùng khi lựa chọn Pact và lưu verification result.

Một số giao diện, log hoặc API có thể nói tới **Pact version/content hash**: đó là cách nhận diện nội dung hợp đồng mà Broker dùng cho việc quản lý và liên kết kết quả. Không được đồng nhất giá trị này với **consumer version** hay **Pact Specification version**.

### Thay đổi contract không phải lúc nào cũng phá vỡ tích hợp

Các tình huống cần phân biệt:

- Consumer thêm yêu cầu nhận **một trường bắt buộc**: provider cũ có thể không đáp ứng, cần verification.
- Consumer đổi matcher từ “bất kỳ chuỗi” thành “chuỗi theo mẫu” chặt hơn: ngay cả khi JSON example không đổi, **nội dung hợp đồng có thể đã thay đổi**.
- Consumer bỏ một trường **không còn sử dụng**: yêu cầu hợp đồng có thể nới lỏng, nhưng còn phụ thuộc tương tác khác và version nào đã triển khai.
- Consumer chỉ sửa UI, không đổi request hoặc expectation: application version mới nhưng Pact content có thể giữ nguyên.
- Provider thêm field ngoài những gì consumer quan tâm: thường có thể tương thích khi matching rules và chính sách response cho phép, nhưng phải để provider verification xác minh thay vì đoán.

Không nên quyết định compatibility dựa vào thứ tự số SemVer của consumer hay tên Pact file; **hãy chạy hợp đồng và xem kết quả cho đúng phiên bản**.

## 5. Pact Specification version là gì?

**Pact Specification** quy định **định dạng và ngữ nghĩa dữ liệu Pact**: tệp chứa interactions ra sao, matching rules và generators được biểu diễn thế nào, các loại message interaction nào được hỗ trợ, và những tính năng nào verifier phải hiểu.

Các đời specification thường được nhắc tới bằng **V1, V2, V3, V4**. Số version trong metadata tệp có thể được biểu diễn dưới dạng chuỗi phiên bản như `"3.0.0"` hoặc phiên bản V4 theo quy ước của công cụ. Cần đọc đúng metadata thay vì suy đoán từ tên tệp.

### Ví dụ đọc metadata tệp Pact

```json
{
  "consumer": {
    "name": "checkout-app"
  },
  "provider": {
    "name": "order-service"
  },
  "interactions": [
    {
      "description": "get an existing order",
      "request": {
        "method": "GET",
        "path": "/orders/O-700"
      },
      "response": {
        "status": 200
      }
    }
  ],
  "metadata": {
    "pactSpecification": {
      "version": "3.0.0"
    },
    "pact-jvm": {
      "version": "EXAMPLE_LIBRARY_VERSION"
    }
  }
}
```

Đây là **ví dụ rút gọn để nhận diện trường metadata**, không phải file Pact đầy đủ dùng thay cho output của consumer test. `EXAMPLE_LIBRARY_VERSION` cố ý là placeholder, không phải version dependency thật. Trong dự án, tên key metadata của thư viện sinh Pact có thể khác theo công cụ và version; nhưng ý nghĩa của `metadata.pactSpecification.version` là chỉ **phiên bản định dạng hợp đồng**, không phải phiên bản ứng dụng.

**Không nên sửa `pactSpecification.version` bằng tay** chỉ để tệp có vẻ mới hơn. Một tệp mang nhãn V4 nhưng được sinh bằng cấu trúc V3 không tự có đầy đủ ngữ nghĩa V4. Hãy để Pact SDK tạo đúng nội dung với phiên bản specification mà nó hỗ trợ.

### Nâng Specification khác với nâng API

Giả sử consumer không đổi request/response nghiệp vụ nhưng chuyển công cụ sinh Pact từ định dạng V3 sang V4. Tệp Pact có thể thay đổi về cấu trúc, metadata hoặc representation, dù `GET /orders/{id}` vẫn như cũ. Khi ấy:

- **Pact Specification version thay đổi**.
- **Pact content/representation có thể thay đổi**.
- **Business API không nhất thiết thay đổi**.
- Consumer/provider toolchain phải hỗ trợ specification tương ứng để đọc và xác minh.

Ngược lại, provider đổi `GET /orders/{id}` thành `GET /v2/orders/{id}` có thể phá vỡ hợp đồng ngay cả khi mọi tệp vẫn là Pact Specification V3.

## 6. Phiên bản thư viện Pact JVM không phải Pact Specification

Một dự án Java/Spring dùng dependency Pact JVM như consumer JUnit 5, provider JUnit 5 hoặc các module hỗ trợ messaging. **Version của dependency** (ví dụ một bản phát hành `4.x.y` của Pact JVM) không đồng nghĩa một tệp Pact chắc chắn sử dụng **Pact Specification V4**. Hai lịch phát hành thuộc hai lớp khác nhau:

| Câu hỏi | Cần xem thông tin nào? |
|---|---|
| Dự án đang dùng phiên bản thư viện nào? | `pom.xml`/`build.gradle(.kts)` hoặc dependency lock |
| Tệp Pact được viết theo specification nào? | `metadata.pactSpecification.version` của tệp đã sinh |
| Verifier có hiểu Pact đó không? | Phiên bản Pact JVM provider và tính năng/specification được hỗ trợ |
| API còn tương thích không? | Provider verification trên Pact tương ứng và ứng dụng thật |

Ví dụ khai báo phụ thuộc Java ở **mức ý tưởng**:

```kotlin
dependencies {
    testImplementation("au.com.dius.pact.consumer:junit5:PACT_JVM_VERSION")
    testImplementation("au.com.dius.pact.provider:junit5:PACT_JVM_VERSION")
}
```

`PACT_JVM_VERSION` là placeholder cần thay bằng phiên bản đã chọn, không phải tọa độ build chạy được nguyên xi. Consumer và provider thực tế thường nằm ở **hai repository khác nhau**; ví dụ này chỉ minh họa tên dependency. Các phiên bản Java, Spring Boot, JUnit Platform/Jupiter và Pact JVM cần tương thích với nhau.

Một upgrade thư viện có thể thay hành vi serialization, matching/generator hoặc cách sinh Pact file. Vì thế cần chạy lại **consumer test, provider verification và kiểm thử tích hợp thích hợp** khi nâng dependency; không dựa vào việc “số version thư viện tăng” để suy luận API an toàn.

## 7. Một ví dụ có đủ cả ba tầng version

Giả sử `checkout-app` đang chạy ba build, còn `order-service` có hai build:

| Consumer version | Pact content | Pact Specification | Provider version được xác minh | Kết quả |
|---|---|---|---|---|
| `C1` | Contract A: đọc đơn | V3 | `P1` | PASS |
| `C2` | Contract A: đọc đơn, UI mới | V3 | `P1` | Có thể tham chiếu bằng chứng cho cùng nội dung theo cơ chế Broker |
| `C3` | Contract B: cần `deliveryWindow` | V3 | `P1` | FAIL |
| `C3` | Contract B | V3 | `P2` | PASS |

Hình dung quan hệ:

```mermaid
flowchart LR
    C1[Consumer C1] --> A[Pact content A / V3]
    C2[Consumer C2] --> A
    C3[Consumer C3] --> B[Pact content B / V3]
    A --> P1[Provider P1: PASS]
    B --> P1F[Provider P1: FAIL]
    B --> P2[Provider P2: PASS]
```

Điều rút ra:

1. **C1 và C2** có app version khác nhưng có thể sinh cùng nội dung Pact.
2. **C3** tạo nội dung hợp đồng mới; điều đó không đòi phải đổi Pact Specification.
3. **P1 và P2** là phiên bản provider khác nhau; kết quả của P2 không tự gắn cho P1.
4. **V3** ở tất cả các hàng chỉ nói về định dạng Pact, **không nói phiên bản nào tương thích**.
5. Một kết quả verification có ý nghĩa khi biết **provider version nào**, **Pact content nào** và các **consumer versions liên quan**.

Số phiên bản app hoặc specification tăng không chứng minh chiều tương thích. Đó là lý do Pact Broker cần mối liên hệ giữa bản build, hợp đồng và kết quả xác minh, thay vì chỉ dựa vào số phiên bản trong tài liệu.

## 8. Git branch, tag, release và môi trường nằm ở lớp nào?

Trong CI/CD còn có các metadata quan trọng nhưng **không nên gọi là phiên bản hợp đồng**:

| Metadata | Ví dụ | Vai trò |
|---|---|---|
| Consumer branch | `main`, `feature/checkout-v2` | Chỉ luồng phát triển đã sinh Pact |
| Provider branch | `main`, `release/2.4` | Chỉ nguồn code đã verify |
| Git tag | `v2.4.0` | Nhãn gắn với một commit hoặc release theo quy tắc Git |
| Environment | `test`, `staging`, `production` | Nơi bản app được triển khai hoặc cân nhắc triển khai |
| Commit/artifact ID | `a81fc2d...` | Định danh bản build thực tế |

**Branch là một con trỏ có thể di chuyển**, còn một commit SHA là định danh của một commit cụ thể. Tag có thể là nhãn phát hành, nhưng độ bất biến của tag phụ thuộc chính sách repository; cần kiểm soát việc đổi tag nếu dùng làm version trong phát hành.

### Tại sao Broker cần branch?

Pact Broker có thể giúp lựa chọn những Pact của consumer trên các nhánh hoặc phiên bản đang triển khai, cũng như hỗ trợ pending/WIP Pact theo khả năng hệ thống. Ví dụ `checkout-app` branch `feature/checkout-v2` có một Pact mới chưa được `order-service` triển khai hỗ trợ. Provider CI có thể kiểm thử Pact đó sớm để phát hiện yêu cầu mới nhưng không nhất thiết coi một failure pending là lý do chặn mọi build của provider.

Branch hỗ trợ **chọn phạm vi cần kiểm tra**, không thay thế **identity của app version**. Để ra quyết định triển khai, cần xác định **các consumer versions đang chạy ở môi trường mục tiêu**, không mặc định chọn “latest trên main” là đủ.

## 9. Pact Broker liên kết application versions với hợp đồng

Quy trình consumer-driven cơ bản:

```text
Consumer CI (checkout-app):
  1. Checkout đúng commit C3.
  2. Chạy Pact consumer tests bằng HTTP client production.
  3. Sinh Pact content B theo Specification mà SDK đã cấu hình.
  4. Publish Pact B với consumer version C3 + branch tương ứng.

Provider CI (order-service):
  1. Checkout/build đúng commit P2.
  2. Lấy đúng Pact từ Broker bằng selectors phù hợp.
  3. Khởi động Spring provider và state fixtures.
  4. Chạy provider verification trên Pact B.
  5. Publish result với provider version P2 + branch tương ứng.

Trước deploy:
  1. Xác định app version đang và sẽ chạy cùng nhau.
  2. Kiểm tra kết quả compatibility của đúng cặp version.
  3. Deploy chính artifact đã được kiểm thử.
  4. Ghi nhận deployment/release với version thực tế.
```

Pact Broker lưu các mối liên hệ này để hỗ trợ những quyết định như `can-i-deploy` khi cấu hình môi trường và deployment/release records đúng. **Broker không tự chạy consumer test, provider state hoặc HTTP request.** Những tác vụ đó thuộc ứng dụng và CI; Broker lưu Pact và kết quả verification được công bố.

Nếu provider verifier đọc Pact từ thư mục local và không công bố result lên Broker, việc test thành công ở máy lập trình viên **không tự tạo bằng chứng phiên bản** để `can-i-deploy` sử dụng.

## 10. Ví dụ Pact JVM Java/Spring: tách provider name khỏi provider version

Một provider verification test trên Spring Boot có thể dùng Pact Broker làm nguồn:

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

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("order-service")
@PactBroker(url = "https://broker.example.invalid")
class OrderProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order O-700 exists")
    void existingOrder() {
        // Setup qua fixture và database test của dự án.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là **khung minh họa**, cần điền provider state fixture, import/dependency, Broker credentials và selectors, cấu hình Spring/database test. Domain `example.invalid` không truy cập được. Những lớp và annotation được minh họa cho Pact JVM provider JUnit 5 ở những phiên bản hỗ trợ API này; cần dùng cấu hình tương ứng phiên bản dự án.

**Hai ý quan trọng:**

- `@Provider("order-service")` là **tên dịch vụ**, không phải SHA/build version. Không đổi tên annotation theo từng commit.
- **Provider version** được truyền riêng cho verifier lúc chạy CI; nó phải khớp chính **artifact/commit đang được test**, không phải version trong metadata Pact Specification.

Ví dụ cấu hình system properties thường gặp ở những phiên bản Pact JVM hỗ trợ publish result:

```text
pact.verifier.publishResults = true
pact.provider.version        = p52e4bc
pact.provider.branch         = main
```

Đây là **ví dụ giá trị**, không phải file cấu hình bắt buộc; cách truyền qua Maven/Gradle/CI cần theo phiên bản thư viện. `p52e4bc` đại diện provider application version đang test, không phải `3.0.0` từ `metadata.pactSpecification.version`.

## 11. Phiên bản Specification và khả năng tương thích của toolchain

Một Pact file chỉ có thể được xác minh đầy đủ khi **phía sinh Pact và phía verifier** hiểu được dạng dữ liệu và tính năng được dùng. Nâng từ V3 sang V4 (hoặc dùng tính năng chỉ có ở specification mới) có thể đòi nâng SDK/verifier.

| Dấu hiệu | Vấn đề cần nghĩ tới | Không nên kết luận ngay |
|---|---|---|
| Verifier không parse được Pact file | Mismatch format/specification hoặc metadata/hỗ trợ thư viện | API provider phá vỡ contract |
| Verifier không hiểu generator hoặc matcher | Tính năng contract mới chưa được verifier hỗ trợ | Provider trả dữ liệu sai |
| Consumer test sinh file khác sau nâng Pact JVM | Toolchain có thể thay đổi representation/metadata | Consumer application business logic chắc chắn đổi |
| Provider trả `404` thay vì `200` | Provider state, request path hoặc API behavior | Specification version chắc chắn sai |
| Pact Broker không chấp nhận định dạng upload | Khả năng tương thích Broker/specification hoặc payload không hợp lệ | Consumer version bị sai |

**Ví dụ phân loại lỗi:** consumer dùng generator mới ở request path, verifier đời cũ không hiểu cấu trúc generator. Dù Spring provider vẫn trả response đúng khi nhận đúng request, verification có thể không chạy đúng. Đây là **vấn đề tương thích công cụ/Specification**, cần xử lý bằng phiên bản SDK/verifier và cách sinh hợp đồng thích hợp.

Không được “sửa” bằng cách đổi `metadata.pactSpecification.version` từ V4 về V3 trong JSON. Cách làm đúng là lựa chọn **specification được cả producer và verifier hỗ trợ**, sinh lại Pact từ consumer test và verify trên provider thật.

## 12. Pact Specification V3 và V4 nói chung khác phạm vi biểu diễn

Các specification đời sau bổ sung hoặc thay đổi cách mô tả những tương tác và khả năng matching/generation. **Pact V4** đặc biệt liên quan tới việc biểu diễn các kiểu interaction mới hơn như synchronous/asynchronous messages theo phạm vi công cụ hỗ trợ. Tuy nhiên, không nên suy luận rằng mọi thư viện có số version `4.x` đều bật V4 mặc định hoặc mọi triển khai V4 đều hỗ trợ hoàn toàn mọi tính năng.

Nếu dự án chỉ có HTTP request–response đơn giản, chưa chắc cần nâng Specification chỉ để “có version mới nhất”. Nếu cần một tính năng tương tác mà spec hiện tại chưa mô tả, phải kiểm tra cả:

1. Consumer Pact SDK có hỗ trợ tính năng và định dạng cần thiết?
2. Provider verifier Pact JVM có thể đọc/verify định dạng ấy?
3. Pact Broker phiên bản đang chạy có lưu/phục vụ nội dung và metadata đó?
4. CI và các thư viện liên quan có tương thích Java/JUnit/Spring hiện tại?
5. Consumer và provider tests đã tạo/verify lại Pact trên **mã thật**?

Tóm lại, **Pact Specification version là khả năng của định dạng**, không phải phép kiểm tra tính tương thích nghiệp vụ. Đánh giá API vẫn phải dựa trên interactions và matcher.

## 13. Case study: ba thay đổi, ba lớp version khác nhau

### Tình huống A — Consumer release mới, hợp đồng không đổi

`checkout-app` ra `C2` vì sửa lỗi giao diện nhưng tiếp tục gọi `GET /orders/O-700` và dùng đúng các field cũ. Consumer CI chạy lại test, tạo cùng nội dung Pact A, publish gắn consumer version C2.

**Kết luận:** application version tăng; Pact content có thể giữ nguyên; Specification không đổi. Nếu Broker nhận diện Pact có cùng nội dung, nó có thể gắn các consumer versions với cùng nội dung theo mô hình của Broker. Không cần ép sinh “Pact A v2” bằng tay.

### Tình huống B — Consumer cần thêm trường

`checkout-app` C3 yêu cầu `deliveryWindow` để hiển thị giờ giao. Pact content thay đổi thành B nhưng vẫn được sinh theo Specification V3.

**Kết luận:** contract content thay đổi; app version thay đổi; Specification **không cần thay đổi**. Provider P1 có thể FAIL và P2 có thể PASS tùy implementation. Đây là trường hợp contract testing phát hiện **breaking change hoặc yêu cầu tích hợp mới** giữa các phiên bản.

### Tình huống C — Nâng công cụ để hỗ trợ tính năng mới

Nhóm nâng Pact JVM và chọn sinh Pact theo Specification V4 vì cần khả năng biểu diễn message interaction mới. API `GET /orders/{id}` không đổi.

**Kết luận:** Specification/toolchain thay đổi; nội dung file có thể thay đổi; không tự suy ra API breaking change. Phải xác minh SDK, Broker và verifier tương thích rồi chạy lại tests. Nếu verifier không đọc được tệp, đó trước hết là vấn đề định dạng/công cụ.

### Tình huống D — Provider sửa API mà consumer chưa đổi

`order-service` P2 bỏ field `orderId` trong JSON, nhưng `checkout-app` C1 vẫn cần nó. Pact C1 không đổi và Specification vẫn V3.

**Kết luận:** chỉ nâng **provider application version** cũng có thể tạo breaking change. Provider verification của P2 với Pact của C1 phải phát hiện mismatch; không được suy ra an toàn từ việc Contract/Specification “vẫn v3”.

## 14. CI/CD: giữ version nhất quán từ build đến deploy

Một thực hành tốt là xác định các giá trị ngay khi job bắt đầu:

```text
CONSUMER_VERSION = commit/artifact đang chạy consumer tests
PROVIDER_VERSION = commit/artifact đang chạy provider verification
CONSUMER_BRANCH  = branch đã checkout ở consumer CI
PROVIDER_BRANCH  = branch đã checkout ở provider CI
PACT_SPEC_VERSION = specification thực sự ghi trong Pact sinh ra

consumer CI -> publish Pact với CONSUMER_VERSION
provider CI -> verify Pact trên PROVIDER_VERSION
provider CI -> publish result với PROVIDER_VERSION
deploy gate -> kiểm tra chính PROVIDER_VERSION dự kiến triển khai
deployment -> triển khai chính artifact đã verify, ghi môi trường thực
```

Đây là **pseudocode quy trình**, không phải script đã chạy. `PACT_SPEC_VERSION` có thể dùng như thông tin kiểm tra compatibility của công cụ; nó **không** được thay vào `pact.provider.version` hay `consumerVersion`.

### Ví dụ điển hình khi gắn sai version

Job provider checkout P1, chạy verification PASS. Trong lúc chạy, nhánh `main` nhận commit P2. Nếu bước publish truy vấn lại HEAD của `origin/main` và gắn kết quả `P2`, Broker sẽ lưu PASS **cho phiên bản không được test**. Khi deploy P2, cổng tương thích có thể dùng bằng chứng sai.

Giải pháp: truyền **provider version bất biến được xác định từ checkout/artifact đã verify** xuyên suốt build, verification, publish và deploy; lưu branch riêng, không tính lại SHA theo HEAD dịch chuyển.

### Can-i-deploy cần biết gì?

Khi có đầy đủ kết quả và deployment/release records, Pact Broker có thể hỗ trợ lệnh như `can-i-deploy` để đánh giá **phiên bản ứng dụng cụ thể** so với các phiên bản đối tác đang hoặc sẽ chạy ở môi trường mục tiêu. Nó không đơn thuần so sánh SemVer, không chọn “Pact Specification V4” làm version của provider.

Ví dụ logic:

```text
Muốn deploy order-service P2 vào production:
  - production đang chạy checkout-app C1
  - production đang chạy admin-console A7
  - cần kết quả xác minh P2 với Pact của các consumer liên quan
  - nếu còn FAIL hoặc thiếu bằng chứng theo policy => chưa được deploy
```

Không dùng kết quả PASS của P1 thay P2, cũng không coi Pact content của C3 mới nhất là đại diện đủ cho C1 còn chạy ở production. Sau deploy thành công, cần ghi nhận đúng **application version** vừa triển khai theo quy trình Broker để lần đánh giá sau biết bối cảnh thực.

## 15. So sánh với Spring Cloud Contract và version của stub

Trong Spring Cloud Contract, hợp đồng có thể được quản lý bằng DSL, và công cụ thường sinh **provider tests** cùng **stub artifacts** được phân phối qua repository build. Version của stub artifact (chẳng hạn Maven coordinate) thường có quan hệ với build/provider artifact do nhóm quy định.

Pact đi theo mô hình consumer-driven: consumer test tạo Pact, Pact Broker lưu nội dung hợp đồng theo consumer application version, provider verification tạo kết quả tương thích gắn provider application version.

| Câu hỏi | Pact/Pact Broker | Spring Cloud Contract |
|---|---|---|
| Ai thường sinh contract? | Consumer test | DSL contract do nhóm quản lý |
| Artifact cần version hóa? | App consumer/provider, Pact content được Broker quản lý | DSL contract/stub/provider build theo quy trình dự án |
| Test phía provider? | Verify interaction từ Pact | Generated provider tests |
| Cách consumer thử phụ thuộc? | Pact mock server cho consumer tests | Stub Runner/stub artifacts hoặc cơ chế tương ứng |
| Có dùng Pact Specification V3/V4? | **Có**, ở dữ liệu Pact | **Không** mặc định; SCC có DSL riêng |

Điểm chung là **version của artifact được kiểm thử phải trùng phiên bản được deploy**, còn contract/stub phải phản ánh giao ước thật. Không gắn `pactSpecification.version` cho một stub Spring Cloud Contract chỉ vì cả hai đều thuộc contract testing.

## 16. Chẩn đoán những câu nói dễ gây nhầm

| Phát biểu | Có vấn đề gì? | Cách nói chính xác |
|---|---|---|
| “Consumer đã lên Pact v4.” | Không biết nói SDK hay spec hay app | “Consumer SDK sinh Pact Specification V4” hoặc “consumer app C4” |
| “Provider đang version V3 nên chỉ đọc Pact V3.” | Provider app version không quyết định spec support | “Pact JVM verifier đang hỗ trợ những Specification nào?” |
| “C1 và C2 là hai contract khác nhau vì version ứng dụng khác.” | Có thể cùng Pact content | So sánh Pact sinh ra và quan hệ Broker |
| “Pact Specification tăng nên API có breaking change.” | Định dạng khác không đồng nghĩa hành vi API khác | Verify request/response trên provider thật |
| “Thư viện Pact JVM 4.x thì file luôn là Pact V4.” | Dependency version và Specification là hai lớp độc lập | Đọc metadata Pact và config SDK |
| “Một result PASS của P1 áp dụng cho mọi phiên bản provider mới.” | Không có bằng chứng cho P2 | Chạy verify và publish đúng provider version |
| “Branch main là providerVersion.” | Branch thay đổi theo commit | Dùng SHA/artifact version; lưu branch riêng |
| “can-i-deploy đọc SemVer để quyết định tương thích.” | Broker dựa trên bằng chứng Pact và deployment records | Ghi đúng Pact/verification/deployment theo version |
| “schemaVersion của event chính là Pact Specification.” | Event schema version thuộc domain | Tách `schemaVersion` nghiệp vụ với `metadata.pactSpecification` |

Nếu một build fail, nên hỏi đúng lớp: **lỗi parse/specification**, **lỗi Pact interaction/matching**, **lỗi chọn app version**, hay **lỗi publish/metadata Broker**? Điều này giúp khắc phục đúng nguyên nhân thay vì thay các version một cách tùy tiện.

## 17. Bài tập tình huống ngắn

**Câu 1.** Consumer `C12` đổi màu giao diện, Pact vẫn giống `C11` và vẫn dùng Specification V3. Có bao nhiêu loại version bắt buộc đã thay đổi?

*Gợi ý đáp án:* consumer application version thay đổi; Pact content và Specification không bắt buộc thay đổi.

**Câu 2.** Consumer dùng một matcher/generator chỉ hỗ trợ ở specification mới, nhưng provider verifier cũ không hiểu file. Đây có phải bằng chứng API đã thay đổi response?

*Gợi ý đáp án:* chưa. Đây trước hết là rào cản toolchain/specification; cần nâng hoặc cấu hình hai đầu tương thích, rồi mới chạy verification để đánh giá API.

**Câu 3.** Provider `P7` PASS với Pact của `C4`, sau đó `P8` đổi cách serialization. Có thể dùng kết quả P7 cho `can-i-deploy` của P8 không?

*Gợi ý đáp án:* không coi P7 PASS là bằng chứng P8 đã được xác minh; P8 phải được kiểm thử và có kết quả gắn đúng P8 theo pipeline.

**Câu 4.** Một event chứa `"schemaVersion": 3` nhưng file Pact có `"pactSpecification": {"version": "4.0"}`. Hai con số nói điều gì?

*Gợi ý đáp án:* `schemaVersion` là phiên bản dữ liệu event do nghiệp vụ quản lý; Pact Specification định nghĩa format của file Pact. Chúng có thể khác nhau và không nên dùng thay nhau.

## 18. Checklist trước khi kết luận đã quản lý version đúng

- [ ] Đã phân biệt **consumer application version**, **provider application version**, **Pact content**, **Pact Specification**, **Pact JVM dependency** và **business schema/API version**.
- [ ] Consumer version được lấy từ đúng build/commit đã chạy consumer contract tests.
- [ ] Provider version được lấy từ đúng artifact/commit đã chạy provider verification, không phải nhánh `main` hoặc `latest`.
- [ ] Pact được sinh từ test sử dụng **HTTP client hoặc message handler thực**, không tự sửa JSON để thay nội dung.
- [ ] File Pact có Specification metadata do SDK tạo và phù hợp khả năng của SDK/verifier/Broker.
- [ ] Không coi số phiên bản Pact JVM là Pact Specification version.
- [ ] Nhánh và deployment environment được ghi riêng, không thay cho ứng dụng version bất biến.
- [ ] Broker đã nhận Pact gắn đúng consumer version/branch, kết quả verify gắn đúng provider version/branch.
- [ ] Provider verification chạy đúng tập Pact của những consumer versions cần bảo vệ; không để `0 interactions` được xem là bằng chứng PASS.
- [ ] Matching rules và provider states/generators được verifier hỗ trợ, tránh lỗi định dạng bị nhầm thành lỗi nghiệp vụ.
- [ ] CI ghi nhận FAIL/pending/chưa có verification đúng ý nghĩa; không suy luận PASS từ khoảng trống.
- [ ] `can-i-deploy` kiểm tra đúng **app version và môi trường** dự định triển khai, không chỉ số SemVer.
- [ ] Artifact được deploy chính là artifact đã verify; deployment/release record được cập nhật sau triển khai thành công.
- [ ] Khi nâng Pact SDK/Specification, consumer/provider tests được sinh và xác minh lại thay vì chỉ đổi số metadata.

**Kết luận:** **phiên bản ứng dụng** trả lời *“Bản code nào đang chạy hoặc được kiểm thử?”*; **nội dung/phiên bản hợp đồng Pact** trả lời *“Consumer phiên bản đó cần những tương tác nào?”*; **Pact Specification** trả lời *“Hợp đồng được biểu diễn theo định dạng và khả năng nào?”*. Khi ba lớp này được tách rõ — cùng với version của thư viện, branch và môi trường — Pact Broker mới có thể liên kết đúng **consumer version, Pact content, provider verification và provider version** để phát hiện breaking change và hỗ trợ quyết định CI/CD đáng tin cậy trong Java/Spring.
