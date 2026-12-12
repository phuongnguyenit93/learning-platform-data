# Chọn các phiên bản đang được triển khai hoặc phát hành

Trong hệ thống nhiều dịch vụ, câu hỏi quan trọng khi chạy **Pact provider verification** không chỉ là *“Pact file nào có sẵn trên Broker?”* mà là **“Những phiên bản consumer nào đang thực sự sử dụng provider, hoặc đã được phát hành và còn cần được hỗ trợ?”**. Một provider có thể vượt qua hợp đồng mới nhất trên nhánh `main` nhưng vẫn phá vỡ consumer cũ đang chạy ở production hoặc ứng dụng di động đã phát hành mà người dùng chưa cập nhật.

**Chọn các phiên bản đang được triển khai hoặc phát hành** là chiến lược để Pact Broker cung cấp những Pact gắn với **consumer application versions có mặt trong các môi trường thực tế hoặc đang còn được hỗ trợ**, thay vì chỉ một phiên bản mới nhất theo nhánh/tag. Mục đích là bảo vệ người dùng hiện tại khi thay đổi provider và giúp CI/CD đánh giá khả năng tương thích theo bằng chứng thực.

Bài học thuộc chương **Chọn hợp đồng** của module thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Ta sẽ phân biệt `deployed` và `released`, mô tả cách Broker ghi nhận các phiên bản, xây dựng consumer version selectors, cấu hình provider verification trong Spring Boot, xử lý pending/WIP Pact và kết nối lựa chọn hợp đồng với cổng triển khai.

## 1. Vì sao chọn “bản mới nhất” là chưa đủ?

Giả sử `order-service` cung cấp API `GET /orders/{id}` cho ba consumer:

- `checkout-web` đang chạy phiên bản `C24` trong `production`.
- `checkout-mobile` đã phát hành các phiên bản `M14` và `M15`; cả hai vẫn có người dùng và còn được hỗ trợ.
- `admin-console` đang phát triển `A8` trên nhánh `main` nhưng phiên bản chạy ở production vẫn là `A7`.

Một thay đổi của provider làm mất field `orderId` có thể không ảnh hưởng `admin-console A8` nếu client mới chỉ cần `id`, nhưng phá vỡ `checkout-web C24` và `checkout-mobile M14`. Nếu provider CI chỉ xác minh **Pact mới nhất của mỗi consumer trên `main`**, thay đổi này có thể lọt qua.

```mermaid
flowchart LR
    P[order-service phiên bản P52]
    C[checkout-web C24 đang deploy]
    M1[checkout-mobile M14 đang release]
    M2[checkout-mobile M15 đang release]
    A[admin-console A7 đang deploy]
    N[admin-console A8 trên main]
    P -->|Cần bảo vệ| C
    P -->|Cần bảo vệ| M1
    P -->|Cần bảo vệ| M2
    P -->|Cần bảo vệ| A
    P -. Kiểm tra thêm thay đổi sắp tới .-> N
```

**Bài toán chọn hợp đồng là bài toán chọn những nhu cầu đang có hiệu lực.** Bản mới nhất trong Git, Pact mới nhất vừa publish và những consumer versions còn được sử dụng là ba tập hợp không nhất thiết trùng nhau.

## 2. Deployed và released có ý nghĩa khác nhau

Pact Broker hỗ trợ mô hình **deployment** và **release** để biết một phiên bản ứng dụng đang được sử dụng theo cách nào.

| Thuật ngữ | Nghĩa vận hành | Ví dụ | Bao giờ kết thúc trạng thái này? |
|---|---|---|---|
| **Deployed version** | Phiên bản ứng dụng hiện đang chạy trong một môi trường được ghi nhận | `checkout-web C24` chạy tại `production` | Khi bị thay thế/gỡ khỏi môi trường theo bản ghi deployment tương ứng |
| **Released version** | Phiên bản đã được phát hành tới người dùng/khách hàng và vẫn được xem là đang được hỗ trợ | `checkout-mobile M14` vẫn nằm trong tập phiên bản ứng dụng được hỗ trợ | Khi có bản ghi kết thúc hỗ trợ theo quy trình release tracking |
| **Latest on main** | Phiên bản mới nhất được publish từ nhánh phát triển chính | `checkout-mobile M16` vừa merge | Không chứng tỏ đã deploy hoặc phát hành |
| **Feature/PR version** | Phiên bản thử nghiệm từ một nhánh hoặc pull request | `checkout-web C25-pr` | Chưa chắc bao giờ được dùng thật |

### Khi nào dùng deployment tracking?

Thường phù hợp với **dịch vụ triển khai tập trung**: web application, backend service, API hoặc ứng dụng có quy trình deploy tới `test`, `staging`, `production`. Khi triển khai thành công phiên bản mới, pipeline ghi lại sự kiện deployment để Broker có bức tranh về phiên bản đang chạy.

### Khi nào dùng release tracking?

Thường phù hợp với **ứng dụng hoặc thư viện phát hành ra ngoài**, chẳng hạn mobile app, desktop client hoặc SDK mà nhiều người dùng có thể giữ phiên bản cũ. Phát hành M15 không làm M14 biến mất khỏi thiết bị người dùng; vì thế các Pact của M14 vẫn có thể cần được provider bảo vệ cho tới khi chính sách hỗ trợ kết thúc.

**Không coi “released” là đồng nghĩa “đã build artifact”**. Một bản build xuất hiện trong CI hoặc repository nhưng chưa được công bố cho người dùng không tự trở thành phiên bản consumer đang phát hành. Cũng không lấy tất cả bản release lịch sử mãi mãi nếu phiên bản đã hết hỗ trợ và Broker được cập nhật đúng.

## 3. Broker biết phiên bản nào đang deploy/release bằng cách nào?

Pact Broker **không tự truy cập Kubernetes, App Store hay máy chủ của bạn để suy ra chính xác phiên bản đang chạy**. Các hệ thống triển khai/phát hành phải **ghi nhận sự kiện** qua Pact Broker CLI hoặc API mà phiên bản Broker hỗ trợ.

Ví dụ khái niệm với các lệnh CLI thường dùng:

```bash
# Sau khi checkout-web C24 triển khai thành công lên production:
pact-broker record-deployment \
  --pacticipant checkout-web \
  --version C24 \
  --environment production

# Khi checkout-mobile M14 được phát hành và còn cần hỗ trợ:
pact-broker record-release \
  --pacticipant checkout-mobile \
  --version M14 \
  --environment production

# Khi M14 chính thức hết thời gian hỗ trợ:
pact-broker record-support-ended \
  --pacticipant checkout-mobile \
  --version M14 \
  --environment production
```

Các lệnh trên chỉ là **mẫu minh họa**, không được thực thi ở bài học này. Khi áp dụng cần cấu hình Broker URL, token/credentials và đối chiếu tên tùy chọn của **Pact Broker CLI version** đã khóa. `C24` và `M14` phải là **application version thực tế** đã publish Pact; `production` phải là môi trường đã được khai báo và quản lý đúng trong Broker.

Điều kiện cần bảo vệ:

1. **Record deployment sau khi triển khai thành công**, không ghi trước khi pipeline mới dự định deploy.
2. **Record release khi thực sự phát hành**, không ghi cho mọi commit hoặc snapshot PR.
3. **Record support ended** khi phiên bản released không còn được hỗ trợ; không ghi sớm khi thiết bị người dùng vẫn cần tương thích.
4. Sử dụng **cùng tên pacticipant và cùng định danh version** giữa publish Pact, record deployment/release, verification result và cổng triển khai.
5. Với triển khai nhiều instance, blue/green hoặc rolling release, mô hình tracking phải phản ánh **các phiên bản có thể đang phục vụ thực tế**. Không để bản ghi mới che mất phiên bản cũ còn chạy trong thời gian chuyển đổi.

Nếu CI quên record deployment/release, Broker có thể **không chọn một Pact cần bảo vệ**, ngay cả khi consumer thực sự đang hoạt động.

## 4. Consumer version selectors: bộ lọc đầu vào của provider verification

Khi provider `order-service` chạy verification, nó cần lấy đúng Pact từ Broker. **Consumer version selector** diễn đạt tập phiên bản consumer mong muốn. Một lựa chọn hữu ích là:

```json
{
  "consumerVersionSelectors": [
    { "deployedOrReleased": true }
  ]
}
```

Đây là **ví dụ biểu diễn selector ở mức ý nghĩa Pact Broker**, không phải payload đầy đủ cho mọi API/phiên bản. `deployedOrReleased` dùng để chọn các consumer versions được Broker ghi nhận là **đang deploy hoặc đang được phát hành hỗ trợ**, thay vì mặc định chọn latest Pact.

Trong một chiến lược kiểm thử trước triển khai, có thể kết hợp với selector theo nhánh chính:

```json
{
  "consumerVersionSelectors": [
    { "deployedOrReleased": true },
    { "mainBranch": true }
  ]
}
```

Mục đích của hai selector:

- `deployedOrReleased` **bảo vệ các consumer đang được sử dụng**.
- `mainBranch` **kiểm tra nhu cầu sắp tới trên nhánh chính**, giúp phát hiện sự không tương thích trước khi consumer được deploy/release.

Hai selector tạo **hợp các Pact đáp ứng điều kiện** theo quy tắc lựa chọn/dedup của Broker, **không phải giao của hai tập**. Một consumer version đang deployed nhưng không phải latest on main vẫn cần được lấy.

**Chú ý:** cú pháp cụ thể của selector, bộ lọc môi trường, việc kết hợp các điều kiện và hỗ trợ `mainBranch` tùy phiên bản Pact Broker, Pact JVM và CLI. Trong mã production, phải đối chiếu tài liệu của **version đã khóa** và quan sát danh sách Pact thực tế được trả về.

## 5. Chọn theo môi trường: toàn bộ hay chỉ production?

Không phải lúc nào provider verification cũng nên chỉ chọn các phiên bản ở production.

| Mục tiêu kiểm thử | Selector theo ý nghĩa | Lợi ích | Giới hạn |
|---|---|---|---|
| Bảo vệ mọi consumer đang dùng ở mọi môi trường được ghi nhận | `deployedOrReleased` không giới hạn environment | Bao phủ cả staging và production, thuận tiện cho provider CI | Có thể nhiều Pact hơn, môi trường tạm có thể tăng số lượng |
| Kiểm tra riêng môi trường production | `deployedOrReleased` có lọc `environment=production` (nếu hỗ trợ) | Tập trung các consumer đang cần bảo vệ khi phát hành tới production | Không phát hiện sớm một số thay đổi ở staging |
| Kiểm tra consumer đang chạy tại staging | `deployed` theo `staging` | Đánh giá khả năng tương thích với môi trường thử nghiệm | Không thay thế kiểm tra consumer production |
| Bảo vệ mobile/SDK đã phát hành | `released` hoặc `deployedOrReleased` phù hợp | Giữ yêu cầu của nhiều phiên bản client đang được hỗ trợ | Cần ghi nhận chính xác lúc kết thúc hỗ trợ |
| Kiểm tra thay đổi tương lai | `mainBranch` hoặc branch selectors | Phát hiện hợp đồng mới trước release | Không thay thế deployed/released |

Ví dụ cấu trúc selector có lọc môi trường khi **phiên bản Broker/JVM hỗ trợ hình thức đó**:

```json
{
  "consumerVersionSelectors": [
    {
      "deployedOrReleased": true,
      "environment": "production"
    }
  ]
}
```

Không mặc định rằng `production` là một **tag** gắn lên version: **environment trong deployment/release tracking** có ngữ nghĩa khác với tag `prod` do nhóm tự quản lý. Nếu dự án vẫn dùng tag cũ, cần lên kế hoạch chuyển đổi dữ liệu và selector cẩn thận; tránh dùng lẫn tag và deployment record mà không biết tập phiên bản được chọn.

### Khi nào cần chọn “mọi môi trường”?

Trong CI nhánh chính của provider, một chiến lược phổ biến là xác minh những consumer versions đang deployed/released **ở mọi môi trường có liên quan**, kết hợp Pact trên main branch để phát hiện sớm nhu cầu mới. Trước deploy vào production, `can-i-deploy` đánh giá ứng viên provider với **môi trường production mục tiêu** theo dữ liệu triển khai thực. Hai câu hỏi này khác nhau, không nên thay thế cho nhau.

## 6. Ví dụ: một consumer có nhiều phiên bản active

Giả sử Broker có các bản ghi minh họa:

| Consumer | Application version | Trạng thái theo Broker | Có nên được chọn bởi `deployedOrReleased`? |
|---|---|---|---|
| `checkout-web` | `C24` | Đang deployed ở production | Có |
| `checkout-web` | `C25` | Đang deployed ở staging | Có khi không giới hạn environment |
| `checkout-web` | `C26` | Mới publish từ branch main, chưa deploy | Không chỉ vì main; có thể chọn bằng selector main riêng |
| `checkout-mobile` | `M14` | Đã released, còn hỗ trợ | Có |
| `checkout-mobile` | `M15` | Đã released, còn hỗ trợ | Có |
| `checkout-mobile` | `M13` | Đã kết thúc hỗ trợ | Không, nếu release tracking đã cập nhật đúng |
| `admin-console` | `A7` | Đang deployed production | Có |
| `admin-console` | `A8` | Chỉ là PR, chưa deploy/release | Không chỉ vì PR |

Từ bảng trên, nếu selector là `deployedOrReleased` **không lọc môi trường**, tập ứng viên gồm `C24`, `C25`, `M14`, `M15` và `A7`. Nếu bổ sung `mainBranch`, còn có thể có `C26` và phiên bản main tương ứng của các consumer khác.

Điểm quan trọng: `M14` và `M15` có thể yêu cầu **hai nội dung Pact khác nhau**. Provider phải hỗ trợ cả hai trong thời gian chúng còn được hỗ trợ. Nếu hai application versions tình cờ sinh **cùng Pact content**, Broker có thể biểu diễn/khử trùng hợp đồng theo nội dung; không cần suy ra “chỉ được chọn một phiên bản consumer”.

**Đừng đo độ bao phủ chỉ bằng số file Pact tải được.** Cần hiểu chúng đại diện cho những consumer versions và tương tác nào. Một Pact content có thể liên quan nhiều app versions; ngược lại một app version có thể có Pact với nhiều provider.

## 7. Java/Spring: cấu hình Pact JUnit 5 lấy phiên bản deployed/released

Với Pact JVM provider JUnit 5, một cấu hình minh họa có thể đặt consumer version selectors trong `@PactBroker`:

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
    void setup(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order O-700 exists")
    void existingOrder() {
        // Gọi Spring fixture bean để tạo đơn hàng O-700 trong DB test.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

**Đây là khung minh họa theo cú pháp của các bản Pact JVM hỗ trợ những selector tương ứng; không cam kết biên dịch nguyên xi với mọi phiên bản.** Cần khóa Pact JVM/JDK/JUnit/Spring phù hợp, xác nhận import và kiểu annotation `VersionSelector` ở phiên bản đang dùng, thêm fixture Spring, Broker authentication và điều chỉnh URL. `example.invalid` là domain ví dụ không kết nối được. Nếu toolchain cũ không hỗ trợ `deployedOrReleased` hoặc `mainBranch`, không tự giả lập bằng “latest tag” rồi coi là tương đương; cần nâng phiên bản phù hợp hoặc dùng cơ chế lựa chọn được Broker/Verifier hỗ trợ.

### Ý nghĩa từng phần

- `@Provider("order-service")`: tên provider trong Pact, **không phải provider version**.
- `@PactBroker(...)`: nạp Pact từ Broker, áp dụng selector trên tập hợp Pact mà Broker biết.
- `@VersionSelector(deployedOrReleased = "true")`: yêu cầu Pact cho các consumer versions đang deploy/release theo ngữ nghĩa hỗ trợ của Broker.
- `@VersionSelector(mainBranch = "true")`: bổ sung Pact thuộc nhánh chính để bắt thay đổi sớm.
- `enablePendingPacts`: cơ chế xử lý pending theo cấu hình/version, **không làm một kết quả FAIL trở thành PASS**.
- `@State`: chuẩn bị dữ liệu cho interaction trên provider thật.
- `HttpTestTarget`: gửi request tới ứng dụng Spring đã khởi động, không phải Pact mock server của consumer.

**Pact selector chọn hợp đồng; `@State` chuẩn bị dữ liệu; `verifyInteraction()` xác minh HTTP.** Ba công việc phải có đủ, không thay thế nhau.

### Không đưa credentials vào annotation ví dụ

Trong CI, sử dụng secret manager/biến môi trường và cấu hình xác thực được Pact JVM của dự án hỗ trợ. Token nên có quyền đọc Pact và công bố verification result nếu job cần publish. Không commit username/token thật hoặc in token đầy đủ trong log; không dùng Pact Broker production với tài khoản cá nhân không kiểm soát.

## 8. Consumer CI phải publish Pact theo đúng application version

Provider selector chỉ hoạt động có ý nghĩa khi consumer CI đã tạo **Pact thực sự gắn với consumer version**. Một quy trình hợp lý:

```text
checkout-web CI:
  checkout commit C24
  -> chạy consumer Pact tests bằng HTTP client thật
  -> tạo Pact tương ứng với API order-service mà C24 sử dụng
  -> publish Pact với consumer application version C24
  -> khi deploy C24 thành công ở production:
       record-deployment(checkout-web, C24, production)

checkout-mobile CI:
  build phiên bản M15
  -> chạy consumer Pact tests
  -> publish Pact với application version M15
  -> khi M15 phát hành cho người dùng:
       record-release(checkout-mobile, M15, production)
  -> khi M14 hết hỗ trợ:
       record-support-ended(checkout-mobile, M14, production)
```

Đây là **mô hình quy trình**, không phải những thao tác đã chạy. Nếu mobile app được phân phối theo kênh nội bộ và public hoặc có nhiều môi trường/chương trình phát hành, cần mô hình hóa rõ nơi các phiên bản được sử dụng theo chính sách của tổ chức.

**Một lỗi nguy hiểm:** consumer build C24 tạo Pact nhưng publish với version C25 vì script lấy HEAD động từ `origin/main`. Sau đó record deployment C24 sẽ không chọn được Pact có quan hệ version đúng, dù C24 thực sự đang chạy. Cần cố định version theo commit/artifact thực thi test và sử dụng giá trị đó xuyên suốt publish Pact, deploy và deployment/release records.

## 9. Provider CI phải verify đúng phiên bản provider và công bố result

Provider `order-service` cần lấy những Pact đang có hiệu lực, khởi động provider thật rồi xác minh các interactions. Nếu sử dụng Pact Broker và phiên bản Pact JVM hỗ trợ, các system properties thường gặp là:

```text
pact.verifier.publishResults = true
pact.provider.version        = <IMMUTABLE_PROVIDER_VERSION>
pact.provider.branch         = <CHECKED_OUT_PROVIDER_BRANCH>
```

**Chỉ là ví dụ cấu hình**, không phải lệnh đã chạy. Giá trị `pact.provider.version` phải là **bản build/commit order-service vừa được kiểm thử**, không phải consumer version, nhánh main hoặc phiên bản Pact Specification.

Một chuỗi CI minh họa:

```text
Provider CI:
  1. Checkout đúng commit P52 / tạo artifact P52.
  2. Xác định PROVIDER_VERSION=P52 từ artifact/checkout cố định.
  3. Tải Pact bằng deployedOrReleased (+ mainBranch nếu cần).
  4. Đảm bảo có những Pact/interactions theo phạm vi mong đợi.
  5. Khởi động Spring order-service P52 + DB/stub dành cho test.
  6. Với từng interaction: chạy provider state -> HTTP -> verify.
  7. Publish kết quả PASS/FAIL với provider version P52.
  8. Khi phát hành, deploy chính artifact P52 và record deployment.
```

Nếu chỉ verify một Pact local cũ, kết quả không tự có ý nghĩa về những consumer versions Broker đang ghi nhận là deployed/released. **Chọn Pact và gắn đúng provider version là hai việc độc lập và đều bắt buộc** để đánh giá tương thích.

## 10. “Deployed/released” không đồng nghĩa “được phép deploy provider”

Nên phân biệt hai câu hỏi:

1. **Provider verification:** *“Phiên bản provider này có đáp ứng các Pact thuộc các consumer versions đang deploy/release hoặc sắp thay đổi không?”*
2. **Can-I-Deploy:** *“Phiên bản provider dự định đưa vào môi trường X có tương thích với các phiên bản đối tác có mặt tại X theo dữ liệu Broker không?”*

Ví dụ:

```text
Provider P52 chuẩn bị deploy vào production.

Provider CI:
  deployedOrReleased không giới hạn environment
  -> verify Pact C24 (production), C25 (staging),
     M14/M15 (released), A7 (production)
  -> công bố kết quả dưới P52

Deployment gate:
  can-i-deploy(order-service, P52, production)
  -> dùng tình trạng các consumer versions tại production
     và bằng chứng verification có liên quan
  -> nếu thiếu bằng chứng/không tương thích: không deploy
```

Một pipeline provider có thể **kiểm tra rộng hơn** bộ consumer production để phát hiện sớm vấn đề cho staging/nhánh chính, trong khi cổng triển khai cần đánh giá **đúng môi trường đích**. Tùy công cụ và chính sách pending, một build CI có thể xanh dù có pending Pact verification FAIL. Vì vậy quyết định deploy không được chỉ dựa vào màu xanh của job.

Ngoài Pact, deployment gate vẫn cần xem integration/security tests, migration, feature flags và vận hành. `can-i-deploy` đánh giá tính tương thích contract từ dữ liệu Broker, không xác nhận mọi khía cạnh chất lượng phần mềm.

## 11. Pending và WIP Pact khi chọn nhiều phiên bản

Khi provider verify Pact từ những consumer versions đang dùng cùng Pact mới trên main branch, có thể gặp một hợp đồng **chưa được provider hỗ trợ**.

Ví dụ:

```text
checkout-web C24 (production):
  GET /orders/{id} -> cần orderId, status

checkout-web C26 (main, chưa deploy):
  GET /orders/{id} -> cần thêm deliveryWindow

order-service P52:
  trả orderId, status; chưa có deliveryWindow
```

Kết quả thực tế:

- Pact của **C24** có thể PASS: consumer đang chạy vẫn an toàn.
- Pact của **C26** có thể FAIL: yêu cầu mới chưa được hỗ trợ.
- Nếu C26 được quản lý bằng pending Pact theo cấu hình phù hợp, failure này có thể **không chặn ngay provider build** nhưng **vẫn là kết quả FAIL** về tương thích.
- Nếu consumer C26 sắp deploy, cần sửa provider và publish PASS trước khi dựa vào kết quả để cho phép phát hành.

**WIP Pact** là cơ chế bổ sung một số Pact đang được phát triển mà thông thường selector chưa chọn, tùy cấu hình và phiên bản Broker/Verifier. Nó phục vụ phát hiện sớm thay đổi, **không thay thế deployed/released** và không có nghĩa các hợp đồng chưa tương thích đã được hỗ trợ.

Các chế độ pending/WIP có thể khác nhau giữa Pact JVM và Broker. Khi thiết kế CI, phải tách **test execution result**, **build exit status** và **deployment decision**.

## 12. Kiểm tra thực tế: Broker đã chọn những Pact nào?

Đặt `deployedOrReleased` vào annotation không đủ. Kết quả vẫn phụ thuộc vào dữ liệu Broker và cấu hình trong CI. Cần kiểm tra **đúng những Pact thực sự được nạp**.

Checklist quan sát theo từng lượt provider verification:

1. Tên provider dùng để tra cứu Pact đúng là `order-service`.
2. Broker URL trỏ vào instance mong muốn; credentials đọc được dữ liệu.
3. Selector sử dụng đúng cơ chế `deployedOrReleased` mà toolchain hỗ trợ.
4. Danh sách consumer versions có bao gồm các bản **đang chạy/đang hỗ trợ** dự kiến không.
5. Có Pact mới trên main/PR được thêm vào **theo chính sách** hay không.
6. Số Pact và số interactions **thực sự chạy** có hợp lý không.
7. Provider state và HTTP target có khiến các interactions được xác minh trên provider thật không.
8. Result có được publish về cùng Broker, đúng provider version và branch không.

**Quan sát số Pact có thể nhỏ hơn số consumer versions** khi nhiều phiên bản có cùng nội dung hợp đồng. Bởi vậy, chỉ đếm file JSON không thể thay cho việc đối chiếu quan hệ với deployed/released versions. Nếu kết quả chọn rỗng bất ngờ, cần xử lý như **thiếu bằng chứng** thay vì tuyên bố “provider tương thích với mọi consumer”.

## 13. Những sai lệch dữ liệu khiến selector bỏ sót consumer

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Consumer đang ở production nhưng không được chọn | Chưa record deployment hoặc dùng version/name khác | Đối chiếu phiên bản chạy thật, bản ghi Broker và version đã publish Pact |
| Mobile M14 còn được dùng nhưng Pact biến mất khỏi selection | Record support-ended quá sớm hoặc chưa record release | Kiểm tra chính sách hỗ trợ và lịch sử release |
| Pact phiên bản chỉ ở staging làm provider CI FAIL | Selector không lọc environment hoặc có mainBranch/WIP | Kiểm tra chính sách bao phủ và pending behavior |
| Chỉ Pact latest được chọn, bản production cũ không có | Dùng latest tag/main branch thay deployedOrReleased | Đổi selector đúng mục đích và xác minh số Pact |
| Broker trả 0 Pact | Sai provider name, URL, auth, selectors hoặc consumer chưa publish | Kiểm tra nguồn Pact và metadata deployment/release |
| Provider test PASS nhưng can-i-deploy báo thiếu bằng chứng | Chưa publish result, sai provider version, hoặc thiếu Pact liên quan | Kiểm tra result theo version và môi trường mục tiêu |
| Consumer web đã cập nhật nhưng Broker vẫn giữ version cũ | Job deploy quên record deployment mới | Ghi nhận sau deploy thành công, điều tra rollout đang chạy |
| Mất phiên bản cũ trong blue/green rollout | Tracking không phản ánh nhiều instance/version cùng hoạt động | Thiết kế record theo khả năng broker và topology triển khai |
| Pending Pact FAIL nhưng job xanh | Cơ chế pending cho phép pipeline không fail ở trường hợp nhất định | Xem verification result thực và deployment gate |
| Thay tag `prod` nhưng deployed selector không đổi | Tag không phải deployment/release record | Dùng cơ chế record-deployment/record-release đúng chuẩn |

Nên phân loại rõ **lỗi chọn Pact**, **lỗi thực thi verification** và **lỗi publish result**. Sửa matching rule hoặc thay đổi API không giải quyết được chuyện một consumer active bị thiếu khỏi tập được chọn.

## 14. Case study: phát hành từng bước và hỗ trợ nhiều đời mobile app

Giả sử hệ thống có các mốc:

```text
Ngày 1:
  checkout-mobile M14 phát hành cho người dùng.
  order-service P50 đáp ứng Pact của M14.

Ngày 10:
  checkout-mobile M15 phát hành.
  M14 vẫn được hỗ trợ.
  order-service P51 được verify với Pact của M14 và M15.

Ngày 20:
  order-service P52 đổi trường orderId -> id.
  Pact M15 đã chuyển sang id, Pact M14 vẫn dùng orderId.

Ngày 30:
  M14 được xác nhận kết thúc hỗ trợ theo chính sách sản phẩm.
  Release tracking được cập nhật bằng support-ended.
```

**Ngày 20**, dù M15 mới hơn, không được bỏ qua M14: selector `deployedOrReleased` còn phải lấy M14 nếu Broker ghi nhận release đó vẫn còn được hỗ trợ. Nếu provider P52 không trả `orderId` mà M14 cần, verification của Pact M14 sẽ FAIL và cung cấp bằng chứng ngăn thay đổi phá vỡ tích hợp.

**Sau ngày 30**, khi M14 đã thực sự hết hỗ trợ và Broker có bản ghi support-ended, selector có thể không còn chọn Pact chỉ gắn với M14. Tuy nhiên nếu một consumer khác hoặc phiên bản deployed khác vẫn dùng cùng Pact content thì hợp đồng ấy vẫn có thể cần được verify. **Không xóa Pact thủ công** để “làm pipeline xanh”; thay vào đó, quản lý vòng đời application versions đúng quy trình.

### Case rolling deployment

Trong rolling deployment của `checkout-web`, một phần instance có thể vẫn chạy C24 trong khi phần khác đã chạy C25. Provider phải tương thích với **các phiên bản thực sự còn nhận lưu lượng**. Nếu hệ thống tracking chỉ cập nhật “C25 đã deploy” mà không biểu diễn được C24 còn đang chạy, một thay đổi provider có thể phá vỡ các instance C24.

Đội vận hành cần thiết kế instance-aware tracking hoặc quy trình rollout có điều kiện phù hợp với khả năng Broker và môi trường; không suy ra hoàn tất rollout từ việc pipeline bắt đầu deploy.

## 15. Chiến lược chọn Pact cho CI/CD bền vững

Một cách phân lớp mục đích:

| Loại pipeline | Bộ Pact cần xem xét | Câu hỏi đang trả lời |
|---|---|---|
| **Consumer PR** | Pact của consumer thay đổi trên nhánh PR | Client mới cần provider cung cấp điều gì? |
| **Consumer main CI** | Pact mới của consumer trên main | Hợp đồng dự kiến phát hành đã được publish chưa? |
| **Provider PR CI** | Deployed/released versions và main/WIP theo chính sách | Provider thay đổi có phá consumer đang dùng hoặc nhu cầu sắp tới không? |
| **Provider main CI** | Tập deployed/released được cập nhật, chọn đủ consumer liên quan | Provider hiện tại còn đáp ứng các hợp đồng có hiệu lực không? |
| **Deployment gate** | Các phiên bản đối tác của **môi trường đích** theo dữ liệu Broker | Phiên bản ứng viên có bằng chứng tương thích để deploy không? |
| **Release/support lifecycle** | Record deployment/release/support-ended | Broker có phản ánh đúng các version đang chạy/hỗ trợ không? |

Không có một selector “đúng” cho mọi tình huống. Chọn theo **mục tiêu bảo vệ**: phát hiện breaking change trên các consumer hiện hữu, xác minh trước yêu cầu mới, hay đưa provider vào một môi trường cụ thể.

Điểm không nên thay đổi là **sự rõ ràng và khả năng quan sát**: mỗi pipeline phải nói nó chọn Pact theo quy tắc nào, thực thi những interaction nào, gắn result với provider version nào và sử dụng bằng chứng đó ở đâu.

## 16. Liên hệ Spring Cloud Contract

Trong **Pact**, consumer test sinh Pact và Pact Broker quản lý liên hệ giữa **consumer application version, nội dung Pact, provider verification result và provider application version**. Các selector `deployedOrReleased` phát huy tác dụng nhờ deployment/release tracking trong Broker.

**Spring Cloud Contract** thường quản lý contract DSL, sinh provider tests và stub artifacts được version hóa trong hệ thống build/repository. Consumer có thể chọn stub theo artifact version hoặc một chiến lược phát hành riêng của tổ chức. **Nó không tự sử dụng Pact Broker consumer version selector**; đặt property `deployedOrReleased` vào Spring Cloud Contract không làm công cụ tự biết consumer nào đã deploy.

Điểm chung của cả hai cách tiếp cận là không lấy một stub/contract mới nhất rồi tự kết luận mọi ứng dụng cũ đều tương thích. Với Pact, sự lựa chọn deployed/released và compatibility được hỗ trợ trực tiếp bởi dữ liệu Broker; với hệ thống khác, phải tự thiết kế metadata/version policy tương đương khi cần.

## 17. Checklist thực hành trước khi xác nhận đã chọn đúng hợp đồng

- [ ] Xác định **consumer nào đang dùng provider**, kể cả web, service, mobile app hoặc SDK.
- [ ] Phân biệt **deployed** (đang chạy trong environment) với **released** (đã phát hành và còn hỗ trợ).
- [ ] Consumer Pact được publish với **consumer application version đúng bản đã test**.
- [ ] Deployment pipeline ghi `record-deployment` **sau khi deploy thành công**.
- [ ] Release pipeline ghi `record-release` khi thực sự phát hành, và kết thúc hỗ trợ phiên bản cũ đúng thời điểm.
- [ ] Broker có record environment đúng, không đánh đồng environment với tag `prod`.
- [ ] Provider CI chọn các Pact của deployed/released consumers, không chỉ `latest main`.
- [ ] Nếu thêm mainBranch/WIP, hiểu rõ đây là **bổ sung Pact** để phát hiện sớm.
- [ ] Chỉ lọc environment khi mục tiêu CI thực sự cần; hiểu rằng không lọc sẽ bao phủ nhiều môi trường.
- [ ] Kết quả lựa chọn hiển thị đúng consumer versions/contents và số interactions được chạy.
- [ ] Provider verification dùng Spring provider thật và provider state có dữ liệu độc lập.
- [ ] Kết quả PASS/FAIL được publish vào **đúng Broker**, gắn đúng provider version bất biến.
- [ ] Pending failure không bị diễn giải thành PASS hoặc chứng cứ triển khai.
- [ ] `can-i-deploy` kiểm tra **đúng candidate provider version và environment đích**.
- [ ] Đã xem xét rollout nhiều instance và mobile versions còn đang được hỗ trợ.
- [ ] Không dùng kết quả `0 Pact / 0 interaction` làm bằng chứng provider tương thích.
- [ ] Không thay đổi hợp đồng/loại bỏ consumer version chỉ để xóa báo lỗi mà không có quyết định hỗ trợ hợp lệ.

**Kết luận:** chọn các phiên bản **đang được triển khai hoặc phát hành** giúp Pact provider verification bảo vệ những consumer thực sự còn phụ thuộc vào provider, thay vì một bản hợp đồng “mới nhất” thiếu ngữ cảnh. Để chiến lược này đáng tin, phải **publish Pact với đúng consumer version**, **ghi nhận deployment/release và kết thúc hỗ trợ chính xác**, **dùng selectors phù hợp**, **verify trên provider thật** và **publish result gắn đúng provider version**. Khi dữ liệu vòng đời và bằng chứng tương thích được giữ nhất quán, Pact Broker có thể hỗ trợ phát hiện breaking change và quyết định CI/CD an toàn hơn cho hệ thống Java/Spring.
