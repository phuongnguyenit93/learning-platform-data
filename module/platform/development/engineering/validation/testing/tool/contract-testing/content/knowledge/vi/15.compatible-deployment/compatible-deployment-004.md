# Kiểm tra provider với các consumer đang được sử dụng

## 1. Vì sao provider phải kiểm tra các consumer đang chạy?

Trong hệ thống microservices Java/Spring, một provider thường phục vụ nhiều consumer độc lập. Ví dụ, `product-provider` có thể được gọi bởi `checkout-web`, `checkout-mobile` và `shipping-service`. Các consumer này phát hành theo lịch riêng, vì vậy ở production có thể đồng thời tồn tại nhiều phiên bản client.

Khi provider thay đổi controller, DTO, Jackson configuration, authentication filter hoặc logic xử lý lỗi, một bộ test chỉ kiểm tra consumer mới nhất có thể bỏ sót một consumer cũ vẫn đang được sử dụng. Provider build mới có thể đáp ứng API mà `checkout-web@v8` cần nhưng lại làm hỏng request của `checkout-mobile@v4` đang chạy trên thiết bị người dùng.

**Provider cần được xác minh với các hợp đồng của những consumer versions còn đang được sử dụng**, thay vì chỉ với Pact mới nhất vừa được publish. Đây là một phần quan trọng của contract testing bằng Pact và Pact Broker: consumer mô tả tương tác nó cần, provider chạy verification với các hợp đồng phù hợp, Broker lưu kết quả theo version và môi trường để hỗ trợ quyết định triển khai.

Bài học thuộc chương **Triển khai tương thích** trong module thực hành tự động hóa kiểm thử hợp đồng Java/Spring. Ta sẽ dùng ví dụ `product-provider` cùng nhiều consumer, tìm hiểu cách chọn Pact theo deployment/branch, chuẩn bị provider state, xử lý rolling deployment và nối verification với `can-i-deploy` trong CI/CD.

Sau bài này, bạn có thể:

- Giải thích vì sao “Pact mới nhất” chưa chắc đại diện cho mọi consumer đang chạy.
- Xác định consumer nào cần được provider hỗ trợ tại một môi trường.
- Chọn Pact bằng consumer version selectors phù hợp trong provider verification.
- Thiết kế test data và provider state để chạy nhiều hợp đồng ổn định.
- Phân biệt verification của provider với kiểm tra khả năng deploy vào môi trường đích.
- Xử lý nhiều phiên bản consumer trong rolling, canary và quá trình nâng cấp API.

## 2. Một provider có thể có nhiều consumer versions cùng hoạt động

Giả sử provider `product-provider` cung cấp:

```http
GET /products/{id}
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "available": true
}
```

Ba consumer sử dụng API:

| Consumer | Phiên bản đang chạy | Nhu cầu giao tiếp |
|---|---|---|
| `checkout-web` | `web-108` | Đọc `id`, `name` và `available` |
| `checkout-mobile` | `mobile-42` | Đọc `id`, `name`; ứng dụng cũ chưa biết field mới |
| `shipping-service` | `shipping-27` | Đọc `id` và trạng thái sản phẩm để quyết định có thể giao hàng |

Các phiên bản này có thể được triển khai ở những thời điểm khác nhau. Trong lúc rollout, production thậm chí có thể có `checkout-web@web-107` và `checkout-web@web-108` cùng phục vụ traffic.

Provider team chuẩn bị build `product-provider@provider-205` để đổi cách serialize DTO. Nếu chỉ verify Pact mới nhất của `checkout-web`, provider có thể PASS trong khi response của một consumer khác đang dùng bị phá vỡ.

```mermaid
flowchart TD
    W[checkout-web<br/>web-108] -->|Pact A| P[product-provider<br/>provider-205]
    M[checkout-mobile<br/>mobile-42] -->|Pact B| P
    S[shipping-service<br/>shipping-27] -->|Pact C| P
    P --> V[Provider verification]
    V --> R[Publish result to Pact Broker]
```

Một lần provider verification có thể chạy nhiều interaction được lấy từ nhiều Pact. Mục tiêu là kiểm tra những nhu cầu giao tiếp còn có ý nghĩa với hệ thống đang hoạt động, không phải chỉ làm xanh một file hợp đồng bất kỳ.

## 3. "Consumer đang được sử dụng" nghĩa là gì?

Không phải mọi consumer từng publish Pact đều còn chạy. Một consumer version có thể là:

- Đang được deploy ở production hoặc staging.
- Đã được release và vẫn được hỗ trợ, chẳng hạn ứng dụng mobile đã phát hành nhưng người dùng chưa cập nhật.
- Đang nằm trong rollout, canary hoặc blue/green deployment.
- Chỉ tồn tại trên một branch thử nghiệm, chưa được release/deploy.
- Đã ngừng sử dụng và được nhóm xác nhận không còn nằm trong phạm vi hỗ trợ.

Khi kiểm tra provider trước khi triển khai, cần chọn đúng tập consumer versions theo **chính sách sử dụng và môi trường** của tổ chức.

| Trạng thái consumer version | Có nên cân nhắc trong provider verification? | Lý do |
|---|---|---|
| Đang deployed ở production | Có | Đang trực tiếp gọi provider |
| Đang deployed ở staging | Có khi kiểm tra release vào staging | Cần bảo đảm tổ hợp trong môi trường staging |
| Đang rollout/canary | Có | Một phần traffic vẫn có thể đến phiên bản đó |
| Mobile app đã released, còn được hỗ trợ | Thường có | Người dùng có thể chưa cập nhật app; version vẫn có thể gọi API |
| Chỉ ở branch cá nhân, chưa release/deploy | Tùy policy; có thể là WIP/pending | Chưa chắc cần chặn provider release ngay |
| Đã ngừng hỗ trợ và không còn deployed | Thường không | Không còn consumer cần được bảo đảm, nếu việc ngừng hỗ trợ đã được xác nhận |

**Đừng suy ra trạng thái sử dụng từ tên version hoặc branch.** Một Pact có tên version mới nhất không nhất thiết là consumer đang chạy ở production. Ngược lại, một phiên bản cũ vẫn có thể là client đang được người dùng sử dụng.

Với mobile app, việc record deployment có thể không giống một service backend luôn chạy trên server. Nhóm cần thống nhất ý nghĩa của trạng thái `released`: một version đã phát hành ra cửa hàng ứng dụng và còn được hỗ trợ có thể tiếp tục gọi provider trong thời gian dài. Nếu chỉ chọn version server-side deployed, có thể bỏ sót mobile versions còn đang hoạt động.

## 4. Pact Broker giúp xác định những consumer versions liên quan

Pact Broker lưu các participant (consumer/provider), application versions, Pact content, branch metadata, verification results và thông tin deployment/release nếu pipeline ghi nhận.

Ví dụ dữ liệu Broker:

| Participant | Version | Branch | Environment / trạng thái |
|---|---|---|---|
| `checkout-web` | `web-108` | `main` | Deployed production |
| `checkout-web` | `web-107` | `release/8.x` | Còn một phần rollout production |
| `checkout-mobile` | `mobile-42` | `main` | Released, còn được hỗ trợ |
| `shipping-service` | `shipping-27` | `main` | Deployed production |
| `checkout-web` | `web-109-rc1` | `feature/new-price` | Chưa release, đang thử nghiệm |

Broker không thể tự đoán chính xác version nào đang chạy nếu CI/CD không gửi thông tin publish, deployment/release và branch đúng cách. Provider verification selectors chỉ chọn từ dữ liệu Broker biết được. Vì vậy, **record deployment/release là một phần của thiết kế pipeline**, không phải công việc ghi chú tùy chọn.

### Application version, branch và environment khác nhau

- **Application version:** định danh bất biến của build, ví dụ commit SHA hoặc build ID.
- **Branch:** dòng phát triển mà version được publish từ đó, ví dụ `main` hoặc `release/8.x`; branch có thể di chuyển.
- **Environment:** nơi version được triển khai, ví dụ `production` hoặc `staging`.
- **Released:** version được ghi nhận đã phát hành theo chính sách của tổ chức; với mobile app, trạng thái này có thể quan trọng dù không có server deployment.
- **Pact content:** các interaction và matcher mà consumer cần provider hỗ trợ.
- **Verification result:** bằng chứng provider version đã kiểm tra Pact content cụ thể.

Một provider version mới không được tự động xem là tương thích chỉ vì branch là `main`. Tương tự, Pact từ branch feature không nhất thiết đại diện cho consumer đang chạy production.

## 5. Consumer version selectors: chọn đúng Pact để xác minh

Pact Broker hỗ trợ **consumer version selectors** để provider verification lấy các Pact phù hợp từ Broker. Thay vì chỉ lấy một Pact mới nhất, provider có thể chọn các version đang deployed/released và các version trên branch chính theo chiến lược của nhóm.

Một chính sách thường gặp gồm:

1. Các consumer versions đang deployed hoặc released, để bảo vệ ứng dụng đang sử dụng.
2. Pact mới nhất từ main branch, để phát hiện sớm thay đổi consumer đang phát triển.
3. WIP/Pending Pact nếu nhóm muốn thử nghiệm hợp đồng mới mà chưa làm mọi provider build thất bại ngay khi contract mới xuất hiện.

**Selectors xác định phạm vi Pact cần verify; chúng không chứng minh compatibility.** Chỉ kết quả verification thực tế mới cho biết provider có đáp ứng các interaction đã chọn hay không.

### Ví dụ selector theo ý nghĩa

Payload khái niệm sau minh họa một selector lấy các version deployed/released và một selector lấy version mới nhất của branch `main`:

```json
[
  {
    "deployedOrReleased": true
  },
  {
    "branch": "main",
    "latest": true
  }
]
```

Đây là **ví dụ cấu trúc selector của Pact Broker**, không phải file cấu hình đầy đủ cho mọi plugin. Cách truyền selector phụ thuộc Pact JVM/plugin và phiên bản đang dùng. Nếu cần chỉ rõ một environment, hãy dùng tùy chọn selector/environment mà phiên bản công cụ hỗ trợ và kiểm tra dữ liệu deployment trong Broker.

Selector `deployedOrReleased` hữu ích khi provider cần kiểm tra những consumer versions còn đang được sử dụng theo dữ liệu Broker. Selector branch `main` bổ sung một hợp đồng mới nhất của nhánh phát triển chính, giúp provider phát hiện sớm thay đổi API mà consumer chuẩn bị đưa vào release.

Không nên chỉ chọn `latest: true` cho toàn bộ consumer nếu mục tiêu là bảo vệ tất cả consumer versions deployed/released. Consumer mới nhất có thể đã thay thế Pact cũ trên main, trong khi một bản mobile cũ vẫn đang được người dùng sử dụng.

### Một ví dụ cấu hình provider verification

Với Pact JVM/JUnit 5, cấu hình provider verification thường gắn tên provider và Broker với test class. Ví dụ minh họa:

```java
@Provider("product-provider")
@PactBroker
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ProductProviderVerificationTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifySelectedPacts(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là khung test; cấu hình selector, Broker URL/credential, provider version, branch và publish verification result phải được khai báo theo phiên bản Pact JVM đang dùng. Không mặc định `@PactBroker` đơn lẻ đã chọn đúng mọi consumer versions. Hãy xác nhận log cho biết các Pact nào được tải về và các interaction nào đã được chạy.

## 6. Ví dụ nhiều consumer và nguy cơ khi chỉ verify Pact mới nhất

Giả sử Broker đang có:

| Consumer | Version được sử dụng | Pact | Điều provider phải đáp ứng |
|---|---|---|---|
| `checkout-web` | `web-108` | A | `name` là string, `available` là boolean |
| `checkout-mobile` | `mobile-42` | B | `name` là string, response 404 có cấu trúc lỗi đã thống nhất |
| `shipping-service` | `shipping-27` | C | `available` và `shippingClass` theo matcher đã khai báo |
| `checkout-web` | `web-109-rc1` | D | Thêm `unitPrice`; mới ở branch thử nghiệm |

Nếu provider chỉ verify Pact D (mới nhất), nó không kiểm tra B và C. Một refactor response có thể làm mobile cũ không parse được lỗi 404, hoặc shipping service không còn đọc được `shippingClass`.

| Chiến lược chọn Pact | Điều được kiểm tra | Rủi ro còn lại |
|---|---|---|
| Chỉ latest Pact trên main | Hợp đồng phát triển mới nhất | Bỏ sót consumer cũ vẫn đang dùng |
| Chỉ deployed/released | Consumer versions đang sử dụng | Có thể chưa kiểm tra hợp đồng mới trên main |
| Deployed/released + latest main | Consumer đang dùng và hợp đồng chính đang phát triển | Cần xử lý WIP/pending theo policy |
| Tất cả Pact từng publish | Có phạm vi rộng nhất về lịch sử | Nhiều hợp đồng đã lỗi thời, không còn consumer sử dụng; thời gian verify và dữ liệu fixture tăng |

Lựa chọn thực tế thường là **deployed/released plus latest main**, kết hợp chính sách loại bỏ consumer versions đã retired. Nếu một ứng dụng có hàng trăm mobile versions vẫn được hỗ trợ, nhóm cần chiến lược quản lý vòng đời rõ ràng và có thể giới hạn phạm vi bằng release policy/environment. Không nên xóa hoặc bỏ qua Pact cũ chỉ để giảm thời gian pipeline khi version đó vẫn đang được sử dụng.

## 7. Provider verification chạy với ứng dụng thật và dữ liệu cô lập

Provider verification cần kiểm tra request/response qua controller, service, HTTP message converter và cấu hình Spring thực tế. Với Spring Boot, có thể chạy ứng dụng trên cổng ngẫu nhiên rồi cấu hình Pact target:

```java
@Provider("product-provider")
@PactBroker
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ProductProviderPactTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product sku-42 exists")
    void productExists() {
        // Chuẩn bị dữ liệu sku-42 trong database test.
    }
}
```

Khi provider tải nhiều Pact, cùng một provider state có thể được dùng trong nhiều interaction. State handler phải tạo dữ liệu xác định và có thể chạy lặp lại. Ví dụ:

```java
@State("product sku-42 exists")
void productExists() {
    productRepository.deleteById("sku-42");
    productRepository.save(
            new ProductEntity("sku-42", "Keyboard", true, "STANDARD"));
}

@State("product sku-42 does not exist")
void productDoesNotExist() {
    productRepository.deleteById("sku-42");
}
```

Mã trên chỉ minh họa ý tưởng fixture. Cần điều chỉnh entity, repository và transaction theo ứng dụng thực tế. Không sử dụng database production hoặc dữ liệu do người dùng thật tạo. Nếu provider verification chạy song song, tránh để các interaction ghi đè cùng một record; có thể dùng ID riêng, database/schema riêng hoặc cơ chế reset an toàn.

### Tại sao cùng provider state phải nhất quán?

Consumer A và consumer B có thể cùng khai báo `given("product sku-42 exists")` nhưng mong đợi những phần response khác nhau. Provider state phải tạo điều kiện nghiệp vụ tương ứng cho cả hai, không được dựa vào thứ tự interaction trước đó. Nếu một state handler để lại dữ liệu làm test tiếp theo thay đổi kết quả, verification có thể lúc PASS lúc FAIL.

Nếu hai consumer mô tả các trạng thái khác nhau, nên tạo provider state riêng có tên rõ nghĩa, ví dụ:

- `product sku-42 exists and is available`
- `product sku-42 exists but is discontinued`
- `product sku-42 does not exist`

State name trong provider phải khớp với tên được khai báo trong Pact. Tên state là điều kiện chuẩn bị dữ liệu, không phải tên một endpoint hay một version ứng dụng.

## 8. Khi một consumer cũ không còn phù hợp

Không phải lúc nào provider cũng phải hỗ trợ mọi Pact từng tồn tại. Consumer version có thể đã được thay thế, bị ngừng phát hành hoặc chính sách hỗ trợ đã hết hạn. Nhưng việc ngừng hỗ trợ cần là **một quyết định có thể kiểm chứng**, không phải hành động xóa Pact tùy tiện.

Một quy trình retirement nên có:

1. Xác định consumer version đang được deploy/released ở từng environment.
2. Xác nhận version cũ đã không còn nhận traffic hoặc không còn nằm trong thời hạn hỗ trợ.
3. Hoàn tất rollout/upgrade, đặc biệt với mobile app có chu kỳ cập nhật dài.
4. Record trạng thái deployment/release chính xác trong Broker và cập nhật policy version selectors.
5. Chỉ sau đó mới loại version khỏi tập Pact bắt buộc provider hỗ trợ.

Ví dụ, `checkout-mobile@mobile-42` còn được hỗ trợ trong 12 tháng. Dù `mobile-43` đã phát hành, không thể giả định mọi thiết bị đã cập nhật. Provider đổi response và chỉ verify Pact của mobile-43 có thể làm hỏng người dùng còn ở mobile-42.

Ngược lại, nếu mobile-42 đã hết hỗ trợ, không còn deployed/released theo policy và tổ chức xác nhận có thể ngừng phục vụ, nhóm có thể loại Pact đó khỏi phạm vi bắt buộc. Hãy giữ lịch sử contract/verification để truy vết; không nhất thiết xóa toàn bộ dữ liệu lịch sử khỏi Broker.

## 9. WIP và pending Pact: bảo vệ consumer đang dùng, tiếp nhận thay đổi mới

Trong quá trình phát triển, một consumer feature branch có thể publish Pact mới trước khi provider sẵn sàng đáp ứng. Nếu mọi Pact mới lập tức trở thành điều kiện bắt buộc của tất cả provider builds, các nhóm có thể chặn lẫn nhau.

Pact Broker/Pact JVM hỗ trợ các cơ chế WIP và pending Pact trong những phiên bản/cấu hình phù hợp. Ý nghĩa thường gặp:

- **Deployed/released selectors:** ưu tiên các consumer versions đang sử dụng hoặc còn được hỗ trợ.
- **Latest main selector:** bổ sung hợp đồng mới nhất từ dòng phát triển chính.
- **WIP Pact:** giúp provider pipeline phát hiện và thử xác minh các Pact mới được publish kể từ một mốc nhất định, theo cấu hình.
- **Pending Pact:** cho phép áp dụng chính sách xử lý failure của hợp đồng mới mà chưa nhất thiết làm provider build thất bại như một Pact đã được chấp nhận vào luồng bắt buộc.

Pending không có nghĩa interaction đã PASS. Nếu provider không đáp ứng một Pact pending, kết quả đó vẫn cần được hiển thị và xử lý trước khi consumer phát hành. Khi Pact được chấp nhận như hợp đồng chính thức và trở thành yêu cầu triển khai, policy phải bảo đảm có bằng chứng tương thích.

Đừng dùng pending để che giấu việc provider đang làm hỏng một consumer version đã deployed. Hợp đồng của consumer đang được sử dụng phải nằm trong phạm vi bảo vệ bắt buộc theo policy.

## 10. Kết hợp provider verification với can-i-deploy

Provider verification và `can-i-deploy` là hai bước liên quan nhưng khác nhau:

| Bước | Câu hỏi |
|---|---|
| Provider verification | Provider build đang chạy có đáp ứng từng Pact được chọn không? |
| Publish verification result | Broker đã nhận bằng chứng cho đúng provider version và Pact chưa? |
| `can-i-deploy` | Provider version này có tương thích với các consumer versions đang được ghi nhận tại environment đích không? |
| Record deployment | Sau khi deploy thật, Broker đã biết version nào hiện đang được sử dụng chưa? |

Ví dụ provider pipeline:

```mermaid
flowchart TD
    A[Provider commit] --> B[Build product-provider@p205]
    B --> C[Load deployed/released consumer Pact selectors]
    C --> D[Run provider verification]
    D --> E[Publish result for p205]
    E --> F[can-i-deploy p205 to production]
    F --> G{Compatible with consumers in production?}
    G -->|Yes| H[Deploy p205]
    G -->|No or unknown| I[Block and investigate]
    H --> J[Record provider deployment]
```

Nếu provider verification chạy PASS với ba Pact đã chọn, nhưng selector bỏ sót một mobile consumer đang deployed, kết quả đó chưa đủ để cho phép triển khai. `can-i-deploy` giúp kiểm tra theo dữ liệu environment và các quan hệ mà Broker đã biết, nhưng nó cũng phụ thuộc việc consumer/provider deployment được record chính xác.

Một số lệnh CLI minh họa:

```bash
# Provider version lấy từ commit/build bất biến đang được kiểm thử.
pact-broker can-i-deploy \
  --pacticipant "product-provider" \
  --version "$PROVIDER_VERSION" \
  --to-environment "production"

# Chỉ chạy sau khi provider artifact đã deploy thành công.
pact-broker record-deployment \
  --pacticipant "product-provider" \
  --version "$PROVIDER_VERSION" \
  --environment "production"
```

Đây là ví dụ cho Pact Broker CLI; URL, credential và version phải được cung cấp theo môi trường CI. Dùng đúng cú pháp CLI đã cài. Không dùng `main` hay `latest` thay cho version bất biến của artifact. Nếu gate trả về thiếu bằng chứng, cần kiểm tra selector, verification publish và dữ liệu environment; không bỏ qua lỗi bằng cách ép exit code thành thành công.

## 11. Rolling deployment: nhiều consumer versions có thể cùng tồn tại

Trong rolling deployment, provider hoặc consumer không thay toàn bộ instance cùng lúc. Ví dụ checkout-web có một phần instance `web-107` và một phần `web-108`. Cả hai có thể gửi request đến provider trong cùng khoảng thời gian.

Provider mới phải tương thích với **mọi consumer versions vẫn có khả năng gửi request** trong giai đoạn chuyển đổi. Nếu provider p205 chỉ hỗ trợ Pact của web-108, nhưng web-107 vẫn nhận traffic, rollout có thể gây lỗi ngắt quãng tùy instance được chọn.

Các chiến lược giảm rủi ro:

- Dùng expand–migrate–contract: provider mở rộng hỗ trợ API cũ và mới, consumer nâng cấp, rồi mới bỏ API cũ.
- Duy trì backward compatibility trong thời gian rolling/canary.
- Ghi nhận chính xác deployment versions trong Broker khi từng giai đoạn hoàn tất.
- Không retire Pact cũ trước khi xác nhận không còn instance/consumer nào cần nó.
- Khi rollback, cập nhật trạng thái deployment sao cho Broker phản ánh version thực tế đang chạy.

Với canary, một version mới có thể chỉ nhận một tỷ lệ traffic. Nó vẫn là consumer version đang được sử dụng; không bỏ qua Pact của nó chỉ vì tỷ lệ traffic nhỏ. Đồng thời version cũ vẫn cần được hỗ trợ cho phần traffic còn lại.

## 12. Các lỗi thường gặp khi chọn consumer để verify

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Provider PASS nhưng consumer cũ lỗi sau deploy | Selector chỉ lấy Pact mới nhất trên main | Thêm consumer versions deployed/released vào tập chọn |
| Mobile app cũ bị lỗi sau thay đổi API | Chỉ xét backend deployment, bỏ qua released mobile versions | Record/reconcile trạng thái release mobile và policy hỗ trợ |
| Pact của feature branch làm provider pipeline đỏ | Pact mới chưa được phân loại WIP/pending theo policy | Thiết kế selector và pending phù hợp, không bỏ qua Pact deployed |
| Provider verification không tải Pact mong muốn | Sai participant name, Broker credential hoặc selector/branch | Đối chiếu tên consumer/provider, log selectors và metadata publish |
| Một interaction PASS khi chạy riêng nhưng FAIL trong suite | Provider state dùng chung dữ liệu hoặc phụ thuộc thứ tự | Tạo fixture độc lập, có thể lặp lại và cô lập khi chạy song song |
| Provider test xanh nhưng can-i-deploy báo thiếu bằng chứng | Verification result chưa publish hoặc environment chưa được record | Publish đúng provider version, cập nhật deployment metadata |
| Version cũ vẫn bị chọn dù đã nghỉ | Broker còn dữ liệu deployed/released cũ hoặc retirement chưa được ghi nhận | Xác nhận trạng thái thực tế và cập nhật deployment/release lifecycle |
| Provider mới tương thích main nhưng không tương thích production | Consumer deployed Pact khác với Pact mới nhất | Verify cả deployed/released consumers và Pact main theo policy |

Khi provider verification thất bại, đọc log để xác định interaction nào, consumer Pact nào và state nào gây lỗi. Đừng chỉ ghi nhận một dòng "provider verification failed" rồi thay matcher cho rộng hơn. Cần xác định provider đã thay đổi HTTP method/path/status/header/body hay dữ liệu fixture.

## 13. Thực hành với ba consumer Spring

Giả sử bạn có:

- `checkout-web` gọi `GET /products/{id}` và dùng `name`, `available`.
- `checkout-mobile` gọi cùng endpoint nhưng cần giữ cấu trúc lỗi 404 cũ.
- `shipping-service` dùng `shippingClass` để quyết định tuyến giao hàng.

Thực hành theo thứ tự:

1. Mỗi consumer chạy Pact test với HTTP client thật và publish Pact cùng application version bất biến.
2. Ghi nhận version hiện được deployed/released trong môi trường test Broker.
3. Provider verification cấu hình selectors để lấy các consumer versions đang deployed/released và latest main.
4. Trong `product-provider`, tạo provider state tương ứng với các điều kiện của từng Pact; fixture phải cô lập.
5. Chạy verification với provider build mới, xem từng interaction và consumer Pact được chọn.
6. Cố tình đổi tên field `shippingClass` hoặc cấu trúc lỗi 404 để quan sát Pact nào phát hiện sai khác.
7. Publish verification result cùng provider version và kiểm tra `can-i-deploy` cho môi trường test.
8. Giả lập một consumer version đã retired; cập nhật deployment/release metadata theo policy rồi quan sát phạm vi Pact được chọn thay đổi.

### Bảng ghi nhận kết quả

| Consumer | Version | Trạng thái sử dụng | Pact được chọn? | Verification với provider mới |
|---|---|---|---|---|
| checkout-web | web-108 | Deployed production | Ghi kết quả thực tế | PASS/FAIL |
| checkout-mobile | mobile-42 | Released, còn hỗ trợ | Ghi kết quả thực tế | PASS/FAIL |
| shipping-service | shipping-27 | Deployed production | Ghi kết quả thực tế | PASS/FAIL |
| checkout-web | web-109-rc1 | Feature branch, chưa release | Theo policy WIP/main | Pending/PASS/FAIL |

Không điền PASS chỉ vì consumer Pact test của ứng dụng đó đã xanh. Cột verification phải phản ánh kết quả provider thật đã chạy và publish. Nếu Pact chưa được selector chọn, ghi rõ "không được chọn" và xem đó có phải chủ ý của policy hay là một lỗ hổng trong cấu hình.

## 14. Checklist trước khi phát hành provider

- [ ] Danh sách consumer participant sử dụng provider đã đầy đủ.
- [ ] Version đang deployed/released được record đúng trong Pact Broker.
- [ ] Các version còn tồn tại trong rolling/canary hoặc còn được hỗ trợ đã được xét.
- [ ] Provider verification selectors lấy đúng consumer versions, không chỉ latest main nếu còn client cũ.
- [ ] Pact mới trên main/WIP được xử lý theo policy pending rõ ràng.
- [ ] Provider verification chạy trên artifact sắp deploy, qua HTTP endpoint và cấu hình Spring thực tế.
- [ ] Provider states tạo fixture ổn định, cô lập và có thể chạy lặp lại.
- [ ] Verification results được publish với provider version bất biến.
- [ ] `can-i-deploy` được gọi cho provider version và environment đích.
- [ ] Sau deploy/rollback, deployment metadata được cập nhật để Broker phản ánh trạng thái thực tế.

## 15. Tự đánh giá

Bạn đã hiểu chủ đề khi có thể trả lời:

1. Vì sao verify Pact mới nhất của `checkout-web` chưa đủ để bảo đảm `product-provider` tương thích với `checkout-mobile` đang được hỗ trợ?
2. Consumer version selectors dùng dữ liệu nào để chọn Pact cần kiểm tra?
3. Tại sao branch `main` không thay thế danh sách deployed/released versions?
4. Pending Pact khác một kết quả PASS như thế nào?
5. Khi rolling deployment còn hai consumer versions, provider mới cần đáp ứng những hợp đồng nào?
6. Provider verification PASS nhưng `can-i-deploy` thiếu bằng chứng thì cần kiểm tra dữ liệu nào?

**Điểm cốt lõi:** provider phải được xác minh với các hợp đồng đại diện cho **những consumer versions còn có thể sử dụng nó**, không chỉ với consumer mới nhất trong quá trình phát triển. Pact Broker selectors giúp chọn đúng tập hợp đồng; provider verification tạo bằng chứng cho build thực tế; deployment metadata và `can-i-deploy` nối bằng chứng đó với môi trường đích. Khi ba phần này được cập nhật chính xác, nhóm có thể phát hành độc lập mà vẫn bảo vệ các consumer đang hoạt động.
