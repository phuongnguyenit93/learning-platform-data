# Phân biệt branch, tag và environment trong Pact Broker

Trong hệ thống Java/Spring sử dụng Pact để kiểm thử hợp đồng, một kết quả provider verification **PASS** không tự động có nghĩa mọi phiên bản consumer đều có thể hoạt động với provider đó. Muốn ra quyết định triển khai đúng, Pact Broker phải biết không chỉ **phiên bản** nào đã tạo hoặc xác minh hợp đồng, mà còn phiên bản ấy thuộc **dòng phát triển nào** và **đang được sử dụng ở môi trường nào**.

Ba khái niệm thường bị lẫn là:

- **Branch**: nhánh phát triển liên quan đến một hay nhiều phiên bản của participant, chẳng hạn `main` hoặc `feature/new-stock-api`.
- **Tag**: nhãn được gắn cho **participant version** để phân loại hoặc truy xuất theo quy ước, chẳng hạn `release-candidate` hoặc nhãn `prod` trong các quy trình cũ.
- **Environment**: môi trường được Broker theo dõi với những **deployment/release records** phản ánh các participant versions đã thực sự triển khai hoặc phát hành, chẳng hạn `staging` và `production`.

Cùng một phiên bản có thể xuất hiện trên `main`, mang một hoặc nhiều tag và được triển khai lên nhiều environment. Ba thông tin đó **không thay thế nhau**.

Bài thuộc nhóm **Phiên bản và nhánh**, nằm trong lộ trình thực hành kiểm thử hợp đồng Java/Spring với Pact, Pact Broker và Spring Cloud Contract. Ta sẽ dùng một tình huống xuyên suốt để phân biệt các khái niệm, chọn hợp đồng cần xác minh, phát hiện breaking change và thiết lập cổng triển khai CI/CD.

## 1. Tình huống thực tế: một provider, nhiều consumer

Một nền tảng đặt hàng có:

- `order-service` — consumer gọi API tồn kho trước khi tạo đơn.
- `catalog-service` — consumer hiển thị số hàng còn lại.
- `inventory-service` — provider trả dữ liệu từ endpoint `GET /api/stock/{sku}`.

Phiên bản `order-service` đang chạy ở production cần response:

```http
GET /api/stock/SKU-42
Accept: application/json
```

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

Nhóm phát triển phiên bản mới của `order-service` muốn chuyển sang:

```json
{
  "sku": "SKU-42",
  "remainingQuantity": 5
}
```

Nếu `inventory-service` bỏ `availableQuantity` ngay khi triển khai, consumer production có thể lỗi dù provider vừa xác minh thành công Pact của consumer mới trên nhánh `main`.

Để phát hiện vấn đề trước khi deploy, Broker cần trả lời:

1. Consumer nào đang được dùng trong `production`, và **version nào**?
2. Phiên bản consumer nào mới nhất trên `main`?
3. Provider version sắp triển khai đã verify những Pact nào?
4. Đã có bằng chứng tương thích giữa provider version dự kiến và **các consumer versions ở môi trường đích** chưa?

Branch giúp tìm kỳ vọng của **dòng phát triển**. Environment giúp tìm các bản đang **được sử dụng thực tế**. Tag có thể giúp truy xuất theo quy ước, nhưng không phải bản ghi triển khai đáng tin cậy nếu chỉ được quản lý như một nhãn.

## 2. Bốn khái niệm cần phân biệt: version, branch, tag, environment

Trước khi so ba khái niệm, cần tách **participant version** — nền tảng của bằng chứng trong Pact Broker.

| Khái niệm | Bản chất | Ví dụ | Câu hỏi trả lời |
|---|---|---|---|
| **Participant version** | Danh tính một bản build/phiên bản của consumer hoặc provider | `order-service@o-8f31a2` | “Chính xác bản nào?” |
| **Branch** | Metadata cho biết version liên quan tới nhánh phát triển | `main`, `feature/stock-v2` | “Bản này đến từ dòng phát triển nào?” |
| **Tag** | Nhãn được gắn lên participant version | `rc`, `legacy-prod` | “Version này được đánh dấu theo quy ước gì?” |
| **Environment** | Đối tượng đại diện môi trường đích; gắn với bản ghi version đã deploy/release | `staging`, `production` | “Những phiên bản nào thực sự được ghi nhận trong môi trường này?” |

**Không đặt tên version chỉ là `latest` hoặc `main`.** Tên branch có thể được dùng lại cho hàng trăm commits, còn version nên xác định được artifact cụ thể, ví dụ commit SHA hoặc build ID bất biến. Một nhánh có nhiều versions; một version có thể xuất hiện trong nhiều môi trường theo thời gian.

### Sơ đồ quan hệ

```mermaid
flowchart TD
    P[Participant: order-service] --> V1[Version o-101]
    P --> V2[Version o-102]
    P --> V3[Version o-103]
    V1 --> B1[Branch main]
    V2 --> B1
    V3 --> B2[Branch feature/stock-v2]
    V2 --> T[Tag release-candidate]
    V1 --> E1[Deployment: production]
    V2 --> E2[Deployment: staging]
    V3 --> X[Chưa triển khai]
```

Sơ đồ chỉ là ảnh chụp một thời điểm. Khi `o-102` được triển khai production, bản ghi môi trường phải được cập nhật. Một branch không “di chuyển” phiên bản qua các môi trường; một tag không triển khai artifact.

## 3. Branch: dòng phát triển và cách chọn Pact mới

**Branch trong Pact Broker** là metadata gắn với các participant versions, thường được lấy từ tên nhánh Git của build đã publish Pact hoặc verification result.

Ví dụ các commits và versions:

| Git ref tạo build | Participant version | Branch metadata gửi lên Broker |
|---|---|---|
| Commit `o-101` trên `main` | `o-101` | `main` |
| Commit `o-102` trên `main` | `o-102` | `main` |
| Commit `o-103` trên `feature/stock-v2` | `o-103` | `feature/stock-v2` |

Branch là một **tên dòng phát triển**, không phải một phiên bản duy nhất. Khi có commit mới, `main` có phiên bản mới hơn nhưng Pact của các phiên bản cũ vẫn có giá trị lịch sử và có thể còn liên quan đến production.

### Branch được dùng để làm gì?

1. **Chọn hợp đồng trên main branch** của consumer khi chạy provider verification, nhằm phát hiện sớm API cần hỗ trợ trong tương lai gần.
2. **Kiểm tra matching branch** trong quá trình hai nhóm phối hợp một breaking change trên cùng tên nhánh tính năng.
3. **Theo dõi quá trình phát triển độc lập** giữa consumer và provider mà không đòi cùng lúc deploy.
4. **Tích hợp pending/WIP Pacts**, giúp những kỳ vọng mới được đưa vào quy trình xác minh sớm.

Ví dụ consumer `order-service` trên `feature/stock-v2` cần thêm `remainingQuantity`. Provider trên nhánh tương ứng có thể xác minh Pact của nhánh tính năng để nhận phản hồi nhanh. Nhưng khi chuẩn bị deploy provider đó vào production, vẫn phải xét **consumer versions đang chạy ở production** chứ không chỉ matching branch.

### Phân biệt Pact branch với Git branch

Pact Broker không tự đọc Git repository để biết nhánh. Publisher/test runner cần **gửi metadata branch** với đúng participant version. Nếu CI không truyền branch hoặc truyền sai tên nhánh, selector theo branch có thể lấy sai hoặc không tìm được Pact.

Sau khi merge feature vào `main`, commit/build mới tạo một participant version mới và có thể publish Pact tương ứng với branch `main`. Đừng hiểu việc đổi nhãn branch trong metadata như hành động tự động xây dựng hoặc phát hành một artifact mới.

**Nhánh Git là nguồn gốc phát triển; branch metadata trong Broker là thông tin được công bố về phiên bản.** Hai bên phải được đồng bộ bằng pipeline.

## 4. Tag: nhãn phiên bản, không phải bản ghi deploy

Trong Pact Broker, **tag** là một nhãn áp dụng cho participant version. Tag từng được dùng phổ biến để chọn những Pact theo convention như `master`, `prod` hoặc `test`, nhất là trong các quy trình cũ trước khi việc theo dõi branch và environment được hỗ trợ đầy đủ.

Ví dụ một đội đánh dấu:

```text
order-service version o-101:
  tags: prod, stable

order-service version o-102:
  tags: staging, release-candidate
```

Những tag này **chỉ nói rằng version đã được gắn nhãn**. Chúng không tự khẳng định `o-101` hiện còn ở production hay `o-102` đã thực sự triển khai staging.

### Tag của Broker không phải Git tag

Git tag như `v1.4.0` là ref của Git trỏ đến một commit. Pact Broker tag là metadata của **participant version** trong Broker. Hai nhãn có thể được đặt cùng tên theo quy ước, nhưng một nhãn không tự tạo nhãn còn lại.

Ví dụ:

- CI build từ Git tag `v1.4.0` có thể publish participant version `o-102`.
- Pipeline có thể chọn thêm Broker tag `v1.4.0` cho version đó.
- Nếu không công bố tag lên Broker, chỉ tạo Git tag **không có nghĩa Broker biết tag**.
- Dù gắn tag `prod`, artifact vẫn chưa được triển khai nếu bước deployment chưa diễn ra.

### Các hạn chế của tag khi đại diện môi trường

| Cách làm | Rủi ro |
|---|---|
| Gắn tag `prod` ngay khi build hoàn tất | Broker thấy nhãn nhưng version chưa hề được deploy |
| Chỉ thêm tag `prod` vào version mới, không dọn nhãn cũ | Có nhiều version mang cùng tag; truy vấn theo “latest tagged” có thể không phản ánh hệ thống đang chạy |
| Suy luận bản production từ `main` hoặc `release` tag | Branch/tag không ghi lại sự kiện triển khai thực tế |
| Dùng cùng một tag cho staging và production | Không thể phân biệt trạng thái từng môi trường một cách đáng tin |
| Gắn tag vào provider mà không gắn đúng consumer version | Tập hợp hợp đồng provider cần verify có thể bị chọn sai |

Với dự án mới dùng các khả năng hiện đại của Pact Broker, nên **ưu tiên branch metadata cho dòng phát triển và environment records cho trạng thái triển khai**. Tag vẫn hữu ích nếu tổ chức có quy ước riêng hoặc cần tương thích với pipeline cũ, nhưng cần hiểu giới hạn.

## 5. Environment: môi trường và sự kiện triển khai/phát hành

**Environment** trong Pact Broker đại diện cho môi trường mà những participant versions có thể được triển khai hoặc phát hành, ví dụ `development`, `staging` và `production`.

Điều làm environment khác tag là việc hệ thống có thể ghi nhận **sự kiện deployment/release** liên quan một version cụ thể:

- **Deployment:** một phiên bản ứng dụng/service đã thực sự được triển khai vào môi trường.
- **Release:** một phiên bản được phát hành để sử dụng trong bối cảnh phù hợp, chẳng hạn thành phần không triển khai như dịch vụ máy chủ, tùy mô hình participant.
- **Môi trường đích:** thông tin để Broker đánh giá tính tương thích với các participant versions liên quan khi hỏi `can-i-deploy`.

### Ví dụ trạng thái môi trường

| Environment | Participant | Version được ghi nhận |
|---|---|---|
| `staging` | `order-service` | `o-102` |
| `staging` | `inventory-service` | `i-205` |
| `production` | `order-service` | `o-101` |
| `production` | `inventory-service` | `i-203` |
| `production` | `catalog-service` | `c-80` |

Một lúc sau, nhóm muốn triển khai `inventory-service i-206` lên production. Broker cần dùng các phiên bản consumer liên quan **đang được ghi nhận ở production**, không mặc định lấy consumer version mới nhất trên `main`.

### Điểm mấu chốt về vòng đời

- Một build thành công **không tạo deployment record**.
- Một Pact/verification được publish **không tạo deployment record**.
- Một lệnh `can-i-deploy` trả lời tương thích **không triển khai ứng dụng**.
- Chỉ sau khi pipeline thực sự deploy thành công mới nên **record deployment** với đúng participant version và environment.
- Nếu một version đã dừng hoạt động, phải cập nhật trạng thái theo cơ chế deployment/release tương ứng để Broker không dựa vào dữ liệu môi trường cũ.

Trong các tình huống blue–green, canary hoặc nhiều ứng dụng instance cùng chạy version khác nhau, phải có chiến lược ghi nhận deployments phản ánh chính xác các versions đang cùng tồn tại. Không nên tự giả định mỗi environment luôn chỉ có đúng một version của mỗi participant.

## 6. So sánh ba khái niệm qua hành động của CI/CD

| Tình huống | Branch | Tag | Environment |
|---|---|---|---|
| Developer push commit mới lên `main` | Có phiên bản mới thuộc `main` khi được công bố | Không bắt buộc thay đổi | Không tự thay đổi |
| Tạo Git tag `v2.0.0` | Có thể vẫn thuộc `main` hoặc nhánh khác | Broker tag chỉ có khi chủ động công bố | Không tự thay đổi |
| Consumer publish Pact | Có thể truyền branch của consumer version | Có thể gắn tag nếu cần | Không đồng nghĩa đã deploy consumer |
| Provider verify Pact và publish result | Có thể truyền branch của provider version | Có thể gắn tag nếu có policy | Không đồng nghĩa đã deploy provider |
| Deploy `i-206` lên `staging` | Không cần đổi branch | Không cần đổi tag | Ghi deployment `inventory-service@i-206` ở staging |
| Deploy `i-206` lên `production` | Không đổi code/version do bản đã build | Không cần gắn tag prod để “giả lập” | Ghi deployment của version đó ở production |
| Hỏi có thể deploy `i-207` vào production? | Branch giúp chọn Pact để verify trước | Tag chỉ hỗ trợ nếu policy dùng tag | **Production records** giúp chọn đúng các phiên bản đang cần tương thích |

**Một phiên bản có thể đã được verify trên branch `main`, gắn tag `release-candidate` và đang chạy ở `staging`, nhưng chưa hề chạy ở `production`.** Đó là ba thông tin đồng thời đúng, không mâu thuẫn.

## 7. Cách các khái niệm tác động đến việc chọn hợp đồng

Trước khi verifier kiểm tra `inventory-service`, CI phải quyết định lấy Pact của những **consumer versions nào** từ Broker.

Có ba nhóm lựa chọn phổ biến:

1. **Main branch versions**: giúp provider chủ động phát hiện các kỳ vọng mới trên nhánh chính của consumer.
2. **Deployed/released consumer versions**: bảo vệ các phiên bản consumer đã hoặc đang được sử dụng theo record của Broker.
3. **Matching/feature branch versions**: phục vụ phối hợp phát triển một thay đổi chưa merge.

Tag-based selectors cũng tồn tại trong các quy trình tương thích ngược. Nhưng một tag `prod` tự quản lý có thể bị lệch so với record `production` thực tế.

### Chính sách lấy Pact mẫu

```yaml
# PSEUDOCODE - minh họa chính sách, không phải cấu hình Pact JVM chạy trực tiếp
provider: inventory-service
consumer_version_selectors:
  - main_branch: true
  - deployed_or_released: true
  - matching_branch: true  # chỉ bật khi phối hợp thay đổi trên feature branch
```

Tư duy là:

- **Main** để phản hồi sớm với thay đổi mới.
- **Deployed/released** để không phá các consumer vẫn đang dùng.
- **Matching branch** khi các nhóm cần phát triển tính năng song song.
- Có thể bổ sung WIP Pacts để nhận thêm hợp đồng chưa thuộc tập selector chính, nếu phiên bản Broker/JVM và chính sách pending cho phép.

Tên trường ở trên là **ngôn ngữ mô tả**, không phải tên thuộc tính đảm bảo khớp với một phiên bản annotation cụ thể. Khi cấu hình thật cần dùng consumer version selectors do Pact JVM/Pact Broker của dự án hỗ trợ.

### Sai lầm của cách “chỉ lấy latest main”

Giả sử `order-service o-102` đang nằm trên `main`, nhưng `production` còn chạy `o-101`. Nếu `o-102` đã đổi tên trường JSON còn `o-101` chưa nâng cấp:

- Verify Pact `o-102` chỉ chứng minh provider đáp ứng kỳ vọng của `o-102`.
- Provider bỏ trường cũ có thể phá `o-101`.
- Selector **deployed/released** hoặc kiểm tra môi trường đích giúp phát hiện yêu cầu của `o-101`.
- Khi cả hai Pact được verify, provider có thể cần giữ cả trường cũ và trường mới trong giai đoạn chuyển tiếp.

## 8. Ví dụ Pact provider verification Java/Spring

Trong Pact JVM JUnit 5, có thể lấy hợp đồng từ Broker bằng `@PactBroker`, đồng thời kiểm tra HTTP implementation thật của Spring Boot.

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
class InventoryPactProviderTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 has available stock")
    void stockAvailable() {
        // Ghi fixture qua helper/repository của ứng dụng, bảo đảm commit
        // trước khi verifier gửi HTTP request tới server thread.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyContract(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là **khung minh họa**, chưa phải bộ test hoàn chỉnh: cần dependency Pact JVM/JUnit 5, cấu hình Broker URL/token, consumer version selectors, fixture trong `@State` và những thành phần Spring cần thiết. Dự án thực tế phải đảm bảo có interaction được nạp để xác minh; một `@TestTemplate` không chạy interaction không phải bằng chứng tương thích.

Vai trò các thành phần:

- `@Provider`: tên participant provider **cố định theo danh tính dịch vụ**.
- `@PactBroker`: nguồn hợp đồng để verify; các selectors quyết định **consumer versions nào** sẽ được lấy.
- `@SpringBootTest(RANDOM_PORT)`, `@LocalServerPort` và `HttpTestTarget`: target HTTP thật để xác minh implementation.
- `@State`: chuẩn bị tiền điều kiện cho interaction.
- `@TestTemplate` và `PactVerificationContext.verifyInteraction()`: tạo lượt verification và thực hiện so khớp.

**Branch/tag/environment không phải ba cách chỉ định HTTP target**; chúng là dữ liệu về participant versions trong Broker. Verifier vẫn gửi request đến Spring Boot test server, không gửi request nghiệp vụ đến URL Broker.

### Cấu hình phiên bản ở provider CI

Ví dụ một số system properties Pact JVM thường được dùng để xuất bản kết quả:

```properties
pact.provider.version=i-206
pact.provider.branch=main
pact.verifier.publishResults=true
```

Các giá trị này mang tính minh họa. Phiên bản `i-206` phải ánh xạ tới **commit/build artifact bất biến** được kiểm thử. Tùy Pact JVM, CI có thể truyền qua Gradle/Maven system properties thay vì đặt cố định trong file. Broker URL/token và consumer version selectors cần được cấu hình riêng theo phiên bản plugin/library.

**Không dùng `pact.provider.branch=production` để thay thế record deployment.** Production là một environment, trong khi thuộc tính branch cần là tên dòng phát triển thực sự, chẳng hạn `main` hoặc `release/2.x`.

## 9. Publish Pact và verification: version/branch đi theo ai?

Quy trình consumer/provider có hai phía:

```mermaid
flowchart TD
    C[order-service commit o-102 trên main] --> CT[Consumer Pact tests]
    CT --> CP[Publish Pact: consumerVersion=o-102, branch=main]
    CP --> B[(Pact Broker)]
    P[inventory-service commit i-206 trên main] --> PV[Provider verification]
    B -->|Pacts của consumer versions được chọn| PV
    PV --> VR[Publish verification result: providerVersion=i-206, branch=main]
    VR --> B
    B --> CD[can-i-deploy i-206 to production]
    CD --> D[Deploy nếu có đủ bằng chứng]
    D --> RD[Record deployment i-206 @ production]
    RD --> B
```

Phân biệt:

- **Consumer version và consumer branch** được công bố khi publish Pact.
- **Provider version và provider branch** được công bố khi publish verification results.
- **Environment** được cập nhật khi deployment/release thực sự hoàn tất; không tự phát sinh từ nhánh `main` hay kết quả verification PASS.

### Vì sao cần version bất biến?

Giả sử hôm nay `inventory-service` build ra artifact từ commit `i-206`, ngày mai lại có commit mới nhưng CI vẫn publish kết quả dưới chuỗi `latest`. Broker không còn cách rõ ràng để biết PASS thuộc mã nào; `can-i-deploy` cũng khó gắn với artifact thực tế.

Nên sử dụng một định danh version nhất quán qua chuỗi **build → verification → publish result → can-i-deploy → deploy → record deployment**.

Nếu artifact khác với artifact từng được verify (dù cùng nhánh), cần thêm bằng chứng phù hợp cho artifact mới; không chuyển kết quả PASS của version cũ sang version mới bằng cách đổi tag.

## 10. can-i-deploy dùng environment khác gì selector theo branch?

Hai hoạt động này thường xuất hiện liên tiếp nhưng **có mục đích khác nhau**.

**Provider verification selectors** trả lời: “Nên tải và chạy những Pact của consumer versions nào?” Ví dụ main branch và deployed/released versions.

**`can-i-deploy` theo environment** trả lời: “Provider version định triển khai có đủ bằng chứng tương thích với các participant versions liên quan ở môi trường đích hay không?”

Ví dụ sau khi đã verify và publish kết quả cho `inventory-service i-206`:

```bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version i-206 \
  --to-environment production
```

Lệnh minh họa cú pháp Pact Broker CLI; cần Broker URL và quyền truy cập từ cấu hình CLI/CI. Nó **không chạy lại provider verification** mà truy vấn Matrix và metadata môi trường.

Sau khi thực sự triển khai thành công:

```bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version i-206 \
  --environment production
```

Đây là thao tác **ghi nhận triển khai**, không phải lệnh triển khai. Nếu participant là một thành phần được phát hành thay vì một service được deploy, quy trình có thể dùng **record-release** theo ngữ nghĩa phù hợp và khả năng của CLI/Broker.

### Ba trạng thái cần phân biệt

| Tình huống | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| Verification PASS cục bộ nhưng chưa publish result | Test đã chạy với tập Pact đã chọn; Broker có thể thiếu bằng chứng | Công bố result với đúng provider version |
| Broker có result PASS nhưng thiếu phiên bản consumer production | Chưa đủ bằng chứng cho môi trường đích | Chọn thêm Pact liên quan và verify, hoặc cập nhật dữ liệu môi trường nếu sai |
| `can-i-deploy` có đủ bằng chứng tương thích | Có cơ sở cho cổng hợp đồng theo version/environment | Tiếp tục cổng khác, triển khai và record deployment khi hoàn tất |

Cũng cần chú ý **pending/WIP Pacts**: provider CI có thể xanh dù một Pact mới pending vẫn FAIL. Kết quả FAIL phải được ghi nhận trung thực; consumer phụ thuộc Pact đó chưa thể suy ra tương thích chỉ từ trạng thái build.

## 11. Timeline minh họa: branch không chuyển thành production

Xem chuỗi sự kiện sau:

| Thời điểm | Sự kiện | Trạng thái dữ liệu Broker |
|---|---|---|
| T1 | `order-service o-101` publish Pact trên `main` | Có consumer version và branch `main` |
| T2 | `o-101` được deploy production; pipeline record deployment | Environment `production` ghi nhận `o-101` |
| T3 | `order-service o-102` publish Pact mới trên `main` | `main` có version mới; **production vẫn là o-101** |
| T4 | `o-102` được gắn tag `release-candidate` | Có nhãn tag; **production vẫn là o-101** |
| T5 | `inventory-service i-206` verify Pact của `o-102` và PASS | Có bằng chứng với Pact mới |
| T6 | `i-206` được hỏi `can-i-deploy` tới production | Cần kiểm tra Pact của `o-101` đang production |
| T7 | Provider verify thêm Pact của `o-101` và PASS | Có bằng chứng hỗ trợ consumer cũ |
| T8 | `i-206` được deploy production, record deployment | Environment production cập nhật provider version |
| T9 | `o-102` mới được deploy production, record deployment | Environment production cập nhật consumer version |

Điểm trọng yếu tại T3: **latest version trên `main` thay đổi nhưng production không tự thay đổi**. Điểm trọng yếu tại T4: **tag `release-candidate` xuất hiện nhưng vẫn không tạo sự kiện deploy**.

Tại T6, nếu hệ thống trả “chưa có đủ bằng chứng” thay vì “FAIL”, đó có thể là vì Pact của `o-101` chưa được verify bởi `i-206`. **Thiếu bằng chứng không đồng nghĩa hai phiên bản chắc chắn không tương thích**; cần verify đúng phiên bản thay vì bỏ qua cổng.

## 12. Khi chuyển từ tag-based workflow sang branch và environment

Một hệ thống Pact Broker cũ có thể dùng:

```text
Pact consumer versions:
  order-service o-101  tag=prod
  order-service o-102  tag=master

Provider selector:
  latest tag=prod
  latest tag=master
```

Đây là quy ước *tag-based*: tên `prod` và `master` được dùng để giả định “đang chạy” và “nhánh chính”. Nó vẫn có thể hoạt động nếu pipeline quản lý tag rất chặt, nhưng dễ lệch khi phát hành thất bại, rollback hoặc nhiều versions đồng tồn tại.

Một cách tổ chức hiện đại rõ ràng hơn:

```text
Branch metadata:
  o-101 on main
  o-102 on main

Environment records:
  production -> o-101
  staging    -> o-102

Provider selectors:
  consumer versions from main branch
  consumer versions deployed or released
```

### Các bước chuyển đổi tư duy

1. **Thống nhất participant version**: xác định mỗi build từ commit/artifact nào, tránh dùng tag mutable làm version.
2. **Công bố branch metadata**: CI truyền nhánh thực khi publish Pact và verification results.
3. **Định nghĩa môi trường trong Broker**: ví dụ staging và production theo cách tổ chức thực tế.
4. **Ghi nhận deployments/releases thực**: khi pipeline deploy/rollback/release, cập nhật trạng thái tương ứng; dữ liệu lịch sử có thể cần được rà soát khi chuyển đổi.
5. **Đổi selectors có chủ đích**: chọn main + deployed/released thay vì dựa toàn bộ vào `master`/`prod` tags.
6. **Điều chỉnh can-i-deploy**: hỏi môi trường đích thực sự, với đúng participant version đang chuẩn bị phát hành.
7. **Giữ tag cũ trong giai đoạn chuyển đổi nếu cần**: không xóa ngay những nhãn còn được pipeline hoặc công cụ cũ sử dụng; tránh coi việc duy trì tag là cách theo dõi environment lâu dài.

Không nên chuyển cấu hình bằng cách chỉ đổi tên selector `prod` thành `production`. **Tag và environment thuộc hai loại dữ liệu khác nhau**; phải tạo và cập nhật record triển khai thật.

## 13. Những lỗi cấu hình phổ biến

| Biểu hiện | Khả năng nguyên nhân | Cách xử lý |
|---|---|---|
| Provider CI chỉ verify Pact mới trên `main` | Không chọn deployed/released consumers | Bổ sung policy bảo vệ consumer versions còn sử dụng |
| Consumer production lỗi dù provider CI xanh | Provider đã bỏ yêu cầu Pact của consumer cũ | Kiểm tra Matrix, versions ở production và Pact đã verify |
| `can-i-deploy` báo thiếu bằng chứng | Chưa publish result đúng version hoặc environment records thiếu | Kiểm tra cả kết quả verification lẫn dữ liệu môi trường |
| Broker cho thấy tag `prod` trên version chưa triển khai | Pipeline gắn tag trước deployment | Chuyển sang record-deployment khi deploy thành công |
| Branch `main` không có Pact mới | CI không truyền branch hoặc publish sai version | Đồng bộ branch metadata với source CI |
| Tag `master` và branch `main` gây trùng/nhầm | Pipeline cũ và mới cùng dùng nhãn khác ngữ nghĩa | Tài liệu hóa policy, chuyển selectors có kiểm soát |
| Verification result thuộc version `latest` | Build dùng version tái sử dụng, không bất biến | Dùng commit SHA/build artifact ID |
| Rollback ứng dụng nhưng Broker vẫn ghi version mới | Record deployment không cập nhật sau rollback | Ghi nhận chính xác version thực sau khi rollback |
| Blue–green đang chạy hai phiên bản nhưng chỉ ghi một | Deployment tracking không phản ánh nhiều instance | Cấu hình cơ chế ghi nhận đáp ứng mô hình rollout |
| Pending Pact FAIL nhưng build xanh | Chính sách pending/WIP đang áp dụng | Đọc kết quả interaction, không xem exit code là bằng chứng PASS |
| Provider test không chạy interaction | Selector sai, không có Pact hoặc lỗi extension | Kiểm tra danh sách consumer versions/Pact contents thực sự được tải |
| Consumer được released nhưng không deployed | Loại participant không vận hành như service | Ghi nhận release theo ngữ nghĩa thực, chọn deployedOrReleased khi thích hợp |

### Ví dụ: rollback làm dữ liệu môi trường bị cũ

`inventory-service i-206` vừa được deploy production, sau đó gặp lỗi ngoài hợp đồng nên rollback về `i-203`. Nếu Broker vẫn ghi production đang chạy `i-206`, cổng can-i-deploy cho consumer mới có thể so nhầm đối tác.

Quy trình rollback phải ghi nhận version **thực tế đang phục vụ** theo mô hình deployment được Broker hỗ trợ. Đây là dữ liệu vận hành, không thể sửa chỉ bằng cách gắn lại tag `prod` trên một version.

### Ví dụ: tag không phân biệt tác động của hai môi trường

Giả sử team gắn tag `stable` cho `o-102`. Version đó đã chạy ở staging nhưng chưa production. Tag `stable` không cho biết điều này. Environment records giúp chỉ ra **staging có o-102** và **production vẫn có o-101**.

## 14. Branch, tag và environment trong giao tiếp message Pact

Sự phân biệt vẫn giữ nguyên đối với contract cho Kafka hoặc giao tiếp bất đồng bộ.

Ví dụ `order-service` phát `order.created`, `notification-service` là consumer. Nếu `notification-service` tại production đang dùng phiên bản `n-10` cần `orderId` trong message, còn `n-11` trên main mới chuyển sang một envelope có cấu trúc khác:

- Branch `main` có thể chứa Pact mới của `n-11`.
- Tag `rc` có thể được gắn cho `n-11`, nhưng không chứng minh đã phát hành.
- Environment `production` vẫn cho biết `n-10` đang được sử dụng.
- Provider `order-service` phải verify Pact liên quan đến `n-10` khi sắp triển khai thay đổi producer vào production.

Trong message Pact, provider verification thường **tạo message từ code producer thật** và so nội dung/metadata với Pact; không nhất thiết gửi một HTTP request đến controller. Branch/tag/environment vẫn là metadata của **participant versions**, không phụ thuộc contract là HTTP hay message.

Kafka integration tests tiếp tục kiểm tra topic, serializer, headers, retry, DLQ và offset; Broker không thay thế bằng chứng hạ tầng đó.

## 15. Tổ chức CI/CD để dữ liệu Broker phản ánh sự thật

Có thể chia trách nhiệm thành ba pipeline hoặc ba giai đoạn:

```mermaid
flowchart TD
    C[Consumer build] --> CP[Publish Pact + immutable consumer version + branch]
    CP --> B[(Pact Broker)]
    P[Provider build] --> SEL[Select main + deployed/released Pacts]
    B --> SEL
    SEL --> VER[Verify provider implementation]
    VER --> PUB[Publish result + immutable provider version + branch]
    PUB --> B
    B --> G[can-i-deploy --to-environment staging/production]
    G --> D{Đủ bằng chứng tương thích?}
    D -->|Không| FIX[Verify thêm hoặc xử lý mismatch]
    D -->|Có| DEPLOY[Triển khai artifact đã verify]
    DEPLOY --> REC[Record deployment/release thực tế]
    REC --> B
```

**Consumer build:** chạy consumer Pact tests rồi publish Pact với participant/version/branch đúng. Không gắn environment chỉ vì build xanh.

**Provider build:** chọn Pact theo chính sách gồm nhánh và phiên bản đang hoạt động, chạy verification bằng Pact JVM với Spring Boot, publish kết quả dưới provider version đã kiểm tra.

**Deployment pipeline:** hỏi can-i-deploy với đúng version/môi trường; sau khi triển khai hoặc rollback, ghi nhận trạng thái môi trường chính xác.

### Kiểm soát chất lượng của dữ liệu metadata

- Danh tính participant phải thống nhất giữa Pact consumer và provider: `inventory-service` không tự đồng nhất với `inventory` nếu đặt khác tên.
- Một version phải ánh xạ rõ đến artifact/commit.
- Branch được publish từ ref tạo build, không lấy từ tên môi trường.
- Tag chỉ dùng theo quy ước cụ thể, không giả định là deployment.
- Record environment chỉ cập nhật sau sự kiện deploy/release thật, kể cả rollback.
- CI log cần có version, selectors, interaction count và publishing result để truy nguyên mismatch.
- Secrets Broker lấy từ secret manager/CI secret; không ghi vào Pact hoặc source.

## 16. Ví dụ quyết định triển khai theo một ma trận tương thích

Giả sử Broker ghi nhận:

| Consumer version | Dòng phát triển | Trạng thái môi trường | Kỳ vọng |
|---|---|---|---|
| `order-service o-101` | `main` | Production | `availableQuantity` |
| `order-service o-102` | `main` | Staging | `remainingQuantity` |
| `catalog-service c-80` | `main` | Production | `availableQuantity` |
| `catalog-service c-82` | `main` | Chưa triển khai | `lastUpdated` |

Provider `inventory-service i-206` trả **cả `availableQuantity` và `remainingQuantity`** nhưng chưa có `lastUpdated`.

Kết quả giả định:

| Tổ hợp được verify | Kết quả | Ý nghĩa |
|---|---|---|
| `i-206` với Pact của `o-101` | PASS | Hỗ trợ order consumer production |
| `i-206` với Pact của `o-102` | PASS | Hỗ trợ order consumer staging |
| `i-206` với Pact của `c-80` | PASS | Hỗ trợ catalog consumer production |
| `i-206` với Pact của `c-82` | FAIL | Chưa đáp ứng kỳ vọng mới của catalog trên main |

Cách đọc:

- Nếu `c-82` chưa được triển khai/phát hành, kết quả FAIL với Pact mới phải được xử lý theo chiến lược pending/WIP và kế hoạch phát hành; **không suy ra mọi môi trường đều không tương thích** chỉ vì Pact này FAIL.
- Để `i-206` lên **production**, cần đánh giá tương thích với `o-101` và `c-80` cùng các participant versions khác liên quan ở môi trường đó. Các kết quả PASS tương ứng là bằng chứng hữu ích.
- Để phát hành `c-82`, phải xử lý yêu cầu `lastUpdated` và công bố verification mới cho provider version hỗ trợ.
- Chỉ vì `o-102` là phiên bản mới nhất trên `main` không có nghĩa `o-101` đã biến mất khỏi production.

Bài học lớn nhất là **quyết định triển khai được ràng buộc bởi tập phiên bản ở môi trường đích**, không phải bởi branch hoặc tag một cách độc lập.

## 17. Checklist chọn đúng khái niệm

| Câu hỏi | Dùng khái niệm nào? |
|---|---|
| “Build cụ thể này là mã nào?” | **Participant version** |
| “Build được tạo từ nhánh phát triển nào?” | **Branch** |
| “Muốn theo dõi thay đổi mới trên nhánh chính của consumer?” | **Branch selector** |
| “Muốn phối hợp hợp đồng trên các feature branches tương ứng?” | **Matching branch selector** |
| “Muốn đánh dấu một version là release candidate theo convention?” | **Tag** (nếu tổ chức dùng) |
| “Muốn biết version nào đã triển khai staging?” | **Environment + deployment record** |
| “Muốn biết version ứng dụng đã được phát hành cho người dùng?” | **Environment + release record** theo mô hình phù hợp |
| “Muốn ngăn provider mới phá consumer production?” | **Deployed/released versions + verification evidence** |
| “Muốn xác định có thể deploy provider version cụ thể?” | **`can-i-deploy` với môi trường đích** |
| “Muốn báo Broker biết triển khai thành công?” | **Record deployment**, không phải thêm tag `prod` |
| “Muốn biết test pass áp dụng cho provider build nào?” | **Provider version** trong verification result |

## 18. Bài thực hành suy luận

Cho hệ thống sau:

- `order-service o-101` ở production, `o-102` ở staging, cả hai được xây từ `main`.
- `inventory-service i-203` ở production, `i-206` ở staging.
- `i-206` được gắn tag `release-candidate`.
- `o-103` trên nhánh `feature/stock-v2` chưa triển khai ở đâu.
- `o-103` yêu cầu API mới với trường `remainingQuantity`; `o-101` vẫn cần `availableQuantity`.

**Câu hỏi 1:** `order-service` bản nào là mới nhất trên `main` trong dữ liệu giả định?

**Trả lời:** `o-102`. Nhưng mới nhất trên main **không đồng nghĩa bản ở production**; production vẫn ghi `o-101`.

**Câu hỏi 2:** `inventory-service i-206` có tag `release-candidate` nghĩa là đã ở production chưa?

**Trả lời:** Chưa. Dữ liệu đã cho chỉ ghi `i-206` ở staging. Tag không tự biến thành deployment record.

**Câu hỏi 3:** Muốn deploy `i-206` lên production phải verify với Pact nào?

**Trả lời:** Tối thiểu những Pact liên quan đến các consumer versions đang hoạt động ở production, gồm `o-101` và các consumer khác nếu có. Có thể thêm Pact mới trên main/matching branch để phát hiện sớm thay đổi, nhưng không thay các phiên bản production bằng bản mới nhất một cách võ đoán.

**Câu hỏi 4:** Nếu `i-206` chỉ trả `remainingQuantity`, có nên đổi môi trường production sang i-206 ngay vì Pact của `o-103` PASS?

**Trả lời:** Không. `o-101` vẫn cần `availableQuantity` và có nguy cơ không tương thích. Phải giữ backward compatibility hoặc nâng cấp consumer theo kế hoạch có bằng chứng tương ứng.

**Câu hỏi 5:** Khi `i-206` deploy thành công production, phải làm gì với Pact Broker?

**Trả lời:** Record deployment của `inventory-service i-206` tại production, đồng thời bảo đảm record phản ánh các phiên bản thực đang được phục vụ. Không chỉ gắn thêm tag `prod`.

## 19. Tổng kết

Có thể ghi nhớ bằng ba mệnh đề:

- **Branch = dòng phát triển.** Dùng để xác định và chọn Pact của các phiên bản trên nhánh như `main` hoặc `feature/stock-v2`.
- **Tag = nhãn của phiên bản.** Có thể phục vụ quy ước chọn phiên bản, nhất là pipeline cũ, nhưng tự nó không chứng minh một bản đang chạy ở môi trường nào.
- **Environment = thực trạng triển khai/phát hành được ghi nhận.** Dùng cùng các participant versions và Matrix verification results để kiểm tra khả năng triển khai.

Trong Pact Broker, **participant version bất biến là cầu nối** giữa ba khái niệm. Một pipeline Java/Spring đáng tin cần publish Pact và verification results với đúng version/branch, chọn Pact bảo vệ cả nhánh chính lẫn các consumer versions còn sử dụng, kiểm tra `can-i-deploy` theo môi trường đích, rồi record deployment/release sau sự kiện thực tế.

Khi branch, tag và environment được sử dụng đúng nghĩa, Pact Broker có thể bảo vệ các dịch vụ khỏi breaking changes mà vẫn cho phép consumer và provider phát triển, xác minh và triển khai độc lập.
