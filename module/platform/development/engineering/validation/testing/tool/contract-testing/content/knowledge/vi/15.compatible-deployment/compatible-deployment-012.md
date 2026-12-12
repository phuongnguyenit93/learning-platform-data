# Giới hạn của can-i-deploy khi dữ liệu triển khai trong Broker không đầy đủ

**Pact Broker can-i-deploy** giúp trả lời một câu hỏi có phạm vi rất cụ thể: *phiên bản ứng dụng này có đủ bằng chứng tương thích với các phiên bản ứng dụng liên quan đang chạy trong môi trường đích hay không?* Công cụ đưa ra câu trả lời dựa trên **Pact artifacts, kết quả provider verification và dữ liệu deployment/release đã được công bố lên Broker**.

Vì vậy, kết quả can-i-deploy chỉ đáng tin khi dữ liệu trong Broker phản ánh đúng thực tế. Nếu CI quên ghi nhận một consumer đã triển khai, provider version bị gắn nhầm, rollback không được cập nhật, hoặc verification result chưa được publish, Broker có thể thiếu một phần quan trọng của bức tranh. Khi ấy, kết quả không đủ để kết luận an toàn triển khai, ngay cả khi lệnh chạy thành công hoặc không hiển thị một mismatch rõ ràng.

Trong hệ thống **Java/Spring** dùng Pact JVM, Pact Broker và Spring Cloud Contract, cần hiểu can-i-deploy như một **cổng quyết định dựa trên bằng chứng đã ghi nhận**, không phải công cụ tự dò trạng thái production. Bài này trình bày cách Broker xây dựng ma trận tương thích, những gì dữ liệu deployment còn thiếu làm mất đi, cách ghi nhận deployment và rollback, cách phân loại kết quả chưa đủ bằng chứng, và cách tổ chức CI/CD để tránh một kết quả xanh giả.

## 1. can-i-deploy kiểm tra điều gì?

Pact Broker lưu các hợp đồng giữa consumer và provider, cùng kết quả provider verification cho từng cặp phiên bản. Khi hỏi can-i-deploy, ta cung cấp **participant**, **application version** và **môi trường đích**. Broker sử dụng dữ liệu mà nó biết để xác định các phiên bản ứng dụng liên quan trong môi trường ấy và kiểm tra xem các hợp đồng tương ứng đã được xác minh thành công hay chưa.

Ví dụ hệ thống:

- `checkout-service` là consumer gọi API của `order-service`.
- `order-service` là provider trả dữ liệu đơn hàng.
- `notification-service` cũng là consumer nhận dữ liệu từ `order-service` qua một tích hợp khác.
- Môi trường đích là `production`.

Khi muốn triển khai một phiên bản provider mới của `order-service`, câu hỏi là: phiên bản này có tương thích với **những consumer đang được ghi nhận là chạy trong production** không? Khi muốn triển khai phiên bản consumer mới của `checkout-service`, câu hỏi là: phiên bản consumer đó có tương thích với **các provider đang được ghi nhận trong production** không?

~~~mermaid
flowchart TD
  C["Consumer version<br/>checkout-service C42"] --> P["Pact artifact<br/>C42 → order-service"]
  P --> V["Provider verification<br/>order-service P18"]
  V --> R["Verification result<br/>PASS / FAIL"]
  D1["Deployment record<br/>checkout-service C42<br/>production"] --> M["Pact Broker Matrix"]
  D2["Deployment record<br/>order-service P18<br/>production"] --> M
  P --> M
  R --> M
  M --> Q["can-i-deploy<br/>version + environment"]
  Q --> O["Deployable / Not deployable /<br/>Unknown or insufficient evidence"]
~~~

**Broker không tự gọi Kubernetes, ECS, VM hay service registry để hỏi phiên bản nào đang chạy.** CI/CD hoặc hệ thống triển khai phải ghi nhận sự kiện deployment/release bằng các lệnh/API phù hợp. Broker xây dựng ma trận từ các dữ liệu đã nhận.

## 2. Vì sao deployment records là một phần bắt buộc của bức tranh?

Pact verification trả lời: *provider version P có đáp ứng pact của consumer version C không?* Nhưng can-i-deploy cần thêm ngữ cảnh: *những consumer/provider version nào đang liên quan tới môi trường mà ta định thay đổi?*

Deployment record cho Broker biết một phiên bản participant đã được triển khai vào môi trường nào. Khi một provider sắp triển khai, Broker cần biết những consumer versions nào đang chạy để chọn các hợp đồng cần bảo vệ. Khi một consumer sắp triển khai, Broker cần biết provider versions nào đang chạy trong môi trường đích để kiểm tra tương thích với chúng.

| Dữ liệu trong Broker | Câu hỏi được trả lời | Nếu thiếu |
|---|---|---|
| Consumer Pact và consumer version | Consumer version này yêu cầu API/message nào? | Không có kỳ vọng hợp đồng tương ứng để so khớp |
| Provider verification result | Provider version này đã đáp ứng pact nào? | Không có bằng chứng provider tương thích |
| Consumer deployment record | Consumer version nào đang chạy trong môi trường? | Provider có thể không biết một consumer production cần được bảo vệ |
| Provider deployment record | Provider version nào đang phục vụ môi trường? | Consumer có thể không biết provider thực tế cần tương thích |
| Participant name đúng | Hai phía thuộc quan hệ hợp đồng nào? | Dữ liệu không được nối thành cặp consumer/provider đúng |
| Application version bất biến | Chính xác build nào được publish/verify/deploy? | Kết quả có thể bị gắn vào bản mã khác |
| Environment chính xác | Deployment thuộc staging hay production? | Broker có thể xét sai tập phiên bản |
| Branch metadata (khi dùng selectors/pending) | Version thuộc dòng phát triển nào? | Chọn pact hoặc tính pending có thể sai, dù không thay deployment record |

**Có Pact và có verification xanh chưa đủ để can-i-deploy hiểu môi trường.** Nếu deployment events chưa được ghi nhận, Broker có thể không biết cần đối chiếu với ai.

## 3. Ma trận tương thích là phép nối nhiều loại bằng chứng

Có thể hình dung dữ liệu tối thiểu theo ba nhóm:

1. **Pact:** consumer version C đã mô tả tương tác nào với provider P.
2. **Verification:** provider version P đã được chạy với pact của consumer version C và kết quả là gì.
3. **Deployment:** version C hoặc P đã được ghi nhận trong environment nào.

Ví dụ ma trận giản lược:

| Consumer | Consumer version | Provider | Provider version | Verification | Deployment context |
|---|---|---|---|---|---|
| checkout-service | C42 | order-service | P18 | PASS | C42 và P18 được ghi nhận ở production |
| notification-service | N11 | order-service | P18 | PASS | N11 và P18 được ghi nhận ở production |
| checkout-service | C43 | order-service | P18 | FAIL | C43 chưa triển khai; pact mới đang thử |
| checkout-service | C42 | order-service | P19 | PASS | P19 chưa triển khai; đang xét khả năng deploy provider |

Bảng chỉ minh họa quan hệ, không phải cấu trúc database nội bộ của Broker. Broker có thể lưu nhiều pact revisions, nhiều verification results và lịch sử deployments; can-i-deploy dùng chúng để xây dựng tập quan hệ liên quan theo môi trường và phiên bản được hỏi.

### 3.1. Deploy consumer và deploy provider là hai hướng truy vấn khác nhau

| Phiên bản sắp triển khai | Những version đã triển khai cần xem xét | Bằng chứng cần có |
|---|---|---|
| Consumer `checkout-service C43` | Provider versions liên quan đang được ghi nhận trong environment đích | Pact của C43 đã được provider versions đó verify thành công |
| Provider `order-service P19` | Consumer versions liên quan đang được ghi nhận trong environment đích | Provider P19 đã verify thành công các pact của những consumer versions đó |

Vì thế, nếu thiếu deployment records của consumer, kiểm tra deploy provider có thể bỏ sót một consumer đang chạy. Nếu thiếu deployment records của provider, kiểm tra deploy consumer có thể không biết provider version nào thực sự cần hỗ trợ.

## 4. Những trường hợp dữ liệu không đầy đủ làm kết quả sai lệch

### 4.1. Consumer production chưa được ghi nhận

Tình huống:

- `checkout-service C42` đang chạy production.
- C42 có pact yêu cầu response chứa `status` và `currency`.
- CI consumer quên gọi `record-deployment` sau khi deploy.
- `order-service P19` bỏ field `currency`.
- Provider verification không có kết quả thành công với pact C42.

Nếu Broker không biết C42 đang được triển khai trong production, truy vấn deploy P19 có thể **không xét đúng nghĩa vụ tương thích với C42**. Đây là rủi ro nghiêm trọng: provider có thể được đánh giá trên một tập consumer không đầy đủ.

### 4.2. Provider production chưa được ghi nhận

Tình huống:

- `order-service P18` đang chạy production.
- `checkout-service C43` sắp được triển khai.
- P18 chưa có verification thành công với pact C43.
- Deployment record của P18 bị thiếu hoặc ghi vào environment khác.

Broker không có dữ liệu đầy đủ để xác định provider version thực tế mà C43 sẽ gọi. Tùy cách truy vấn và dữ liệu còn lại, ma trận có thể thiếu hàng, không đủ bằng chứng hoặc đưa ra một kết quả không phản ánh production. **Không được xem việc không nhìn thấy mismatch là bằng chứng tương thích.**

### 4.3. Verification result chưa được publish

Provider test đã chạy local hoặc trên CI và pass, nhưng pipeline không bật publish verification results, token hết hạn hoặc bước publish bị bỏ qua.

Kết quả là Broker không có bằng chứng tương ứng với provider version. Can-i-deploy không thể suy ra rằng test đã pass từ log của Jenkins/GitHub Actions mà nó không nhận được.

### 4.4. Publish sai application version

Provider verification chạy image build P19, nhưng kết quả lại gắn vào version P18. Broker có thể hiển thị P18 đã verify, trong khi artifact P18 có thể khác P19.

Đây là lỗi **provenance**. Version cần nhận diện bản ứng dụng thật sự đã chạy test; branch name, `latest` hoặc một chuỗi dùng lại không đủ để bảo đảm điều đó.

### 4.5. Rollback chưa được ghi nhận

Production đã rollback từ P19 về P18 nhưng Broker vẫn ghi P19 là deployment hiện tại. Khi một consumer mới muốn triển khai, Broker có thể xét sai provider version đang chạy. Ngược lại, nếu CI ghi nhận P18 trước khi rollback thực sự thành công, dữ liệu cũng sai.

### 4.6. Participant name hoặc environment không nhất quán

Các ví dụ dễ gây đứt liên kết:

- Pact ghi provider là `order-service` nhưng deployment pipeline ghi `orders-api`.
- Staging deployment bị ghi thành `production`.
- Một job dùng `prod`, job khác dùng `production` dù Broker coi đó là hai tên môi trường khác nhau.
- Consumer pact được publish dưới tên ứng dụng cũ sau khi đổi participant name.
- Một microservice trong monorepo dùng version của repository orchestration thay cho version của service.

Mỗi giá trị cần được quản lý như một danh tính có quy ước thống nhất, không được để từng pipeline tự đặt.

## 5. “Không có dữ liệu” không đồng nghĩa với “tương thích”

Khi dữ liệu không đầy đủ, kết quả thực tế có thể khác nhau theo truy vấn, phiên bản Pact Broker, cách lựa chọn participant và trạng thái các records. Có thể gặp:

- Có verification failure rõ ràng.
- Chưa có verification result cho cặp version liên quan.
- Không tìm thấy pact hoặc participant version phù hợp.
- Thiếu deployment record để xác định tập version đang chạy.
- Ma trận không đủ dữ liệu để kết luận.

Do đó, cần phân biệt ba ý nghĩa:

| Kết quả về mặt vận hành | Ý nghĩa | Cách xử lý |
|---|---|---|
| **Compatible / success** | Các quan hệ cần xét có bằng chứng verification thành công theo dữ liệu Broker | Có thể qua cổng contract nếu các gate khác đạt |
| **Not compatible / failure** | Có mismatch hoặc verification failure thuộc tập version cần xét | Dừng deploy, phân tích và sửa contract/provider/consumer |
| **Unknown / insufficient evidence** | Thiếu pact, verification, deployment hoặc metadata cần thiết | Bổ sung bằng chứng; không tự diễn giải thành success |

Tùy phiên bản CLI/Broker và dạng truy vấn, trường hợp thiếu dữ liệu có thể được biểu diễn bằng thông báo hoặc trạng thái khác nhau. Vì vậy, không nên chỉ nhìn màu xanh/đỏ của giao diện hay một đoạn log ngắn; cần đọc **kết quả ma trận, lý do và các version được đưa vào phép kiểm tra**.

Một chính sách CI an toàn là **fail closed đối với trạng thái unknown** ở cổng triển khai quan trọng: nếu chưa chứng minh được các participant đang chạy và quan hệ hợp đồng của chúng, không được tự động cho deploy như thể đã có bằng chứng thành công. Nếu tổ chức cho phép ngoại lệ, ngoại lệ phải được ghi nhận và phê duyệt theo quy trình phát hành riêng.

## 6. record-deployment phải được gọi sau khi deployment thực sự thành công

Pact Broker không quan sát trực tiếp hạ tầng. CI/CD phải công bố sự kiện triển khai khi đã biết **artifact nào thực sự được đưa vào môi trường**.

Ví dụ lệnh minh họa bằng Pact Broker CLI:

~~~bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$PROVIDER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
~~~

Các giá trị biến phải được cấp từ pipeline/secret store. Không hard-code token trong repository hoặc in nó ra log.

Trình tự đúng:

1. Chọn application version bất biến.
2. Build artifact và lưu digest/checksum.
3. Chạy unit, integration và provider contract verification trên đúng artifact/bản build.
4. Chạy các gate phát hành khác.
5. Triển khai artifact vào environment.
6. Xác nhận deployment thành công theo tiêu chí của nền tảng.
7. **Ghi deployment record** cho đúng participant, version và environment.

Không nên gọi `record-deployment` ở đầu pipeline hoặc ngay khi build bắt đầu. Nếu deploy thất bại nhưng Broker đã được ghi nhận version mới, dữ liệu môi trường sẽ đi trước thực tế.

### 6.1. Consumer cũng cần deployment record

Ví dụ consumer pipeline sau khi triển khai thành công:

~~~bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
~~~

Nếu chỉ ghi provider deployment mà quên consumer deployment, Broker không thể có đầy đủ thông tin về các consumer đang chạy để bảo vệ provider trong lần phát hành tiếp theo.

**Cả hai phía đều phải ghi nhận deployment** khi thực sự được triển khai và khi tổ chức dùng environment-aware deployment records cho can-i-deploy.

## 7. Rollback, canary và nhiều phiên bản cùng phục vụ

### 7.1. Rollback phải cập nhật trạng thái thực tế

Giả sử production:

~~~text
Ban đầu:
  order-service P18 đang chạy

Deploy:
  P19 được đưa vào production thành công
  Broker ghi nhận P19

Rollback:
  P19 gặp lỗi vận hành
  traffic quay về P18
~~~

Sau khi rollback thực sự hoàn tất, hệ thống triển khai cần ghi nhận **version hiện đang được triển khai** theo workflow và khả năng Broker đang dùng. Nếu chỉ ghi P19 rồi không cập nhật khi quay lại P18, can-i-deploy sẽ dựa trên dữ liệu cũ.

Không nên xóa lịch sử deployment chỉ để làm ma trận trông đơn giản. Lịch sử có ích cho truy vết; điều cần đúng là trạng thái deployment hiện tại và các sự kiện release/deployment được ghi nhận theo semantics của Broker.

### 7.2. Canary hoặc blue/green

Trong rollout, có thể cùng tồn tại nhiều provider versions:

~~~text
production:
  order-service P18 -> 90% traffic
  order-service P19 -> 10% traffic
~~~

Nếu P18 vẫn nhận request từ consumer, P19 pass contract không đủ để khẳng định toàn bộ production tương thích. Cần đảm bảo mô hình deployment record và truy vấn phản ánh được **tất cả phiên bản còn phục vụ**, theo khả năng quản lý môi trường của Broker và quy ước rollout của tổ chức.

Không được record P19 như thể P18 đã biến mất nếu P18 vẫn đang phục vụ traffic. Khi rollout hoàn tất, cập nhật deployment records để thể hiện đúng trạng thái sau rollout.

### 7.3. Job triển khai bị retry

Nếu cùng một version được triển khai lại do job retry, pipeline cần tránh tạo ra trạng thái mâu thuẫn hoặc gắn nhầm một artifact khác với cùng version. Nếu artifact thay đổi, phải cấp định danh version/build phù hợp. Idempotency của deployment task và quy tắc record events cần được thiết kế cùng nhau.

## 8. Verification result phải thuộc đúng version đã chạy test

Provider verification result là bằng chứng cho **một provider version** đối với một **pact content** cụ thể. Ví dụ:

~~~text
Provider participant: order-service
Provider version: P19
Provider branch: main

Consumer pact:
  checkout-service C42
  pact content: H42

Provider verification:
  H42 vs P19 -> PASS
~~~

Nếu test chạy container digest D19 nhưng publish version P18, kết quả không chứng minh P18 có cùng hành vi. Nếu test chạy source P19 nhưng publish kết quả dưới tên branch `main`, dữ liệu có thể bị gộp hoặc diễn giải sai.

Các quy tắc cần giữ:

- Application version là commit SHA đầy đủ hoặc build ID bất biến.
- Branch được công bố ở metadata branch riêng nếu workflow sử dụng branch selectors/pending.
- Provider verification publish result cho đúng version đang chạy test.
- Pact được lấy từ đúng participant/version/selector.
- CI lưu liên kết giữa application version và artifact digest.
- Không tái sử dụng version cho hai artifact khác hành vi.

### 8.1. Publish result không tự tạo deployment record

Đây là hai sự kiện riêng:

| Sự kiện | Chứng minh điều gì? | Khi nào ghi? |
|---|---|---|
| Publish provider verification | Provider version đã được kiểm tra với pact và có kết quả | Sau khi verification chạy |
| Record deployment | Application version đã được đưa vào environment | Sau khi deployment thực sự thành công |
| Record release (nếu dùng) | Version đã được phát hành theo semantics release của workflow | Khi release thực tế được xác nhận |

Provider verification pass **không có nghĩa provider đã deploy**. Deployment record **không có nghĩa provider đã verify**. Can-i-deploy cần hai loại bằng chứng khác nhau để trả lời đúng câu hỏi.

## 9. Branch, tag và environment không thay thế deployment record

Các metadata thường bị trộn lẫn:

| Metadata | Dùng cho | Không chứng minh |
|---|---|---|
| Git branch `main` | Dòng phát triển | Version nào đang chạy production |
| Git tag `v2.3.0` | Nhãn phát hành/source | Deployment đã thành công ở environment nào |
| Application version `P19` | Danh tính build | Build ấy đã được deploy |
| Pact verification result | Tương thích với pact được xác minh | Provider đã phục vụ traffic |
| Environment `production` | Tập deployments được quản lý | Hệ thống thực sự đang chạy đúng version nếu không ghi deployment |
| Container tag `latest` | Cách tham chiếu image có thể thay đổi | Artifact digest bất biến nào đang chạy |

Branch và tag có thể giúp Broker chọn pact hoặc xác định release theo workflow, nhưng **can-i-deploy tới environment cần deployment records tương ứng**. Không nên dùng `record-release` để thay cho `record-deployment` nếu câu hỏi đang là “version nào đang được triển khai trong production?”. Release và deployment có semantics riêng; hãy dùng đúng sự kiện cho quy trình đang quản lý.

## 10. Ví dụ end-to-end cho Java/Spring

Giả sử:

- Consumer `checkout-service` chạy Spring WebClient và có Pact JVM consumer test.
- Provider `order-service` chạy Spring Boot.
- Pact Broker được dùng để lưu pact và verification result.
- GitHub Actions hoặc Jenkins thực hiện CI/CD.
- Docker image được định danh bằng digest.

### 10.1. Consumer pipeline

~~~text
Checkout source commit C43
  -> Build/test checkout-service
  -> Consumer Pact test gọi WebClient thật vào Pact mock server
  -> Publish pact:
       participant = checkout-service
       version = C43 (immutable)
       branch = main
  -> Deploy image digest D43 vào production
  -> Chờ deployment thành công
  -> record-deployment(checkout-service, C43, production)
~~~

Nếu Pact publish pass nhưng deployment thất bại, **không ghi deployment C43** như một version đang chạy. Pact vẫn có thể tồn tại trong Broker và provider có thể verify nó; điều đó không làm nó trở thành consumer production.

### 10.2. Provider pipeline

~~~text
Order source build P19
  -> Build artifact/image digest DP19
  -> Provider verification tải pact từ Broker
  -> Kiểm tra các consumer versions liên quan đang deployed
  -> Verify response trên provider P19
  -> Publish verification result cho P19
  -> can-i-deploy(order-service, P19, production)
  -> Nếu đủ bằng chứng và các gate khác pass:
       deploy đúng digest DP19
       xác nhận rollout
       record-deployment(order-service, P19, production)
~~~

Khi kiểm tra deploy provider, dữ liệu consumer deployment records là đặc biệt quan trọng: nếu checkout C43 đang chạy nhưng chưa được record, provider pipeline có thể bỏ qua một nghĩa vụ tương thích.

### 10.3. Cấu hình JUnit 5 không thay thế metadata CI

Một provider verification class có thể có dạng:

~~~java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configure(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Đây là cấu trúc minh họa; dependency, imports, selectors và Broker authentication cần được cấu hình theo phiên bản Pact JVM của dự án. **Test class không tự biết version đang deploy vào production**. CI phải truyền provider version bất biến và bật publish result. Một job khác hoặc bước deployment mới record environment.

## 11. Những giới hạn can-i-deploy không thể tự giải quyết

Ngay cả khi Broker có đầy đủ pact, verification và deployment records, can-i-deploy chỉ đánh giá **tương thích theo những hợp đồng và phiên bản mà Broker biết**. Nó không phải công cụ kiểm tra mọi điều kiện phát hành.

| Rủi ro | can-i-deploy có tự phát hiện? | Kiểm soát bổ sung |
|---|---|---|
| API response vi phạm pact đã được verify | Có thể phát hiện qua verification failure đã publish | Provider verification chính xác |
| Consumer production bị thiếu deployment record | Không thể tự biết record bị thiếu so với production thật | Đối soát hạ tầng và Broker |
| Deployment record trỏ sai version | Không tự xác minh artifact thật đang chạy | Image digest/runtime inventory |
| DB schema migration không tương thích | Không, trừ khi ảnh hưởng contract được kiểm tra | Migration compatibility test |
| Feature flag tắt trường consumer cần | Không tự biết cấu hình runtime nếu không có contract interaction tương ứng | Config/feature flag validation |
| Authentication/authorization ngoài interaction được test | Không đầy đủ | Security tests |
| Performance, latency, throughput | Không | Load/performance test |
| Kafka topic, retry, ordering, delivery | Không nếu pact chỉ kiểm tra payload | Broker integration/E2E test |
| DNS, gateway, network policy, TLS production | Không | Deployment smoke/E2E |
| Consumer chưa publish pact hoặc selector bỏ sót | Không thể kiểm tra kỳ vọng chưa được cung cấp | Governance và selector review |
| Provider deploy nhầm artifact sau khi verify | Không tự so digest với runtime | Artifact promotion/provenance |

Một kết quả can-i-deploy **không thay thế** readiness probe, smoke test, security scan, migration check, rollout health hay giám sát production.

## 12. Tình huống cụ thể: thiếu dữ liệu có thể dẫn đến quyết định nào?

| Tình huống | Tác động đến ma trận | Cách xử lý trước deploy |
|---|---|---|
| Không record consumer C42 đang production | Provider check có thể không xét pact C42 | Record đúng C42 sau khi đối soát; chạy provider verification |
| Không record provider P18 trong production | Consumer check không biết provider hiện tại | Record P18 đúng environment; verify pact consumer |
| Không publish verification của P19 | Broker thiếu bằng chứng cho P19 | Publish result từ provider CI đúng version |
| Publish result P19 nhưng test chạy P20 | Bằng chứng bị gắn sai build | Sửa pipeline version provenance và verify lại |
| Rollback P19 về P18 nhưng record vẫn P19 | Broker phản ánh sai trạng thái hiện tại | Cập nhật deployment sau rollback thành công |
| Staging bị ghi thành production | Ma trận môi trường bị trộn | Chuẩn hóa environment name và sửa workflow records |
| Một consumer production chưa từng publish pact | Broker không biết yêu cầu contract của nó | Bổ sung consumer Pact và công bố đúng version |
| Consumer version cũ đã ngừng chạy nhưng record còn lại | Có thể giữ một quan hệ không còn hiện hành | Cập nhật trạng thái deployment/release theo workflow; giữ lịch sử |
| Canary chạy đồng thời P18 và P19 nhưng chỉ record P19 | Thiếu một phiên bản đang phục vụ | Record đầy đủ theo mô hình triển khai được hỗ trợ |
| Participant name đổi không có mapping | Pact và deployment không nối đúng participant | Quản lý rename/participant migration có kế hoạch |

**Không được sửa dữ liệu Broker để làm lệnh xanh** nếu chưa xác nhận thực tế. Ví dụ, xóa record consumer C42 chỉ để provider P20 qua can-i-deploy là che giấu nghĩa vụ tương thích, không phải giải quyết lỗi.

## 13. Record deployment và release: dùng đúng semantics

Pact Broker có các thao tác record sự kiện phát hành/triển khai. Trong môi trường deployment-aware, lệnh minh họa:

~~~bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
~~~

Provider cũng record tương tự với participant/version của provider sau khi deploy thành công.

**Record release** được dùng khi tổ chức cần ghi nhận version đã được phát hành theo semantics release mà Broker hỗ trợ; nó không nên bị dùng thay deployment event nếu truy vấn can-i-deploy đang xét version thực sự được triển khai trong một environment. Cách kết hợp release/deployment phụ thuộc loại ứng dụng và quy trình phát hành; phải thống nhất chính sách để Broker hiểu version nào đang deployed/released.

### 13.1. Trường hợp chưa có environment-aware workflow

Một số Broker/CLI cũ hoặc dự án legacy dùng **tags** để mô tả môi trường và release. Cách đó có thể vẫn tồn tại trong hệ thống cũ, nhưng tags và environments không nên được trộn tùy tiện.

Nếu dự án dùng `--to production` thay vì `--to-environment production`, hãy kiểm tra đúng semantics của CLI/Broker version đang vận hành. Nếu chuyển sang environments, cần kế hoạch chuẩn hóa dữ liệu và pipeline; không mặc định record tag cũ đã trở thành deployment record mới.

## 14. Cách thiết kế CI fail-closed khi Broker thiếu dữ liệu

Một pipeline an toàn phải phân biệt:

- **Verification failure:** có mismatch được xác minh.
- **Unknown/insufficient data:** không có đủ pact, deployment hoặc verification để kết luận.
- **Broker/CI error:** không truy cập được Broker, token sai, CLI lỗi.
- **Success:** các quan hệ cần thiết đã được xét và có verification thành công.

Không nên gộp ba loại đầu thành “pass có cảnh báo”.

Một chính sách tham khảo:

~~~text
can-i-deploy result:
  success:
    Cho phép qua contract gate; vẫn cần các gate khác.

  failure / not deployable:
    Dừng deployment.
    Xem pact, consumer/provider versions và mismatch.

  unknown / insufficient evidence:
    Dừng hoặc yêu cầu quyết định ngoại lệ có audit.
    Kiểm tra deployment records và verification results.

  Broker/CLI/network error:
    Dừng contract gate hoặc dùng cơ chế retry có giới hạn.
    Không coi mất kết nối là compatibility success.
~~~

Nếu môi trường chấp nhận manual override, cần lưu:

- Người phê duyệt và thời điểm.
- Version consumer/provider.
- Environment và artifact digest.
- Lý do thiếu dữ liệu hoặc lý do ngoại lệ.
- Thời hạn và hành động khắc phục.
- Kết quả các test bổ sung đã chạy.

Override không được âm thầm thay thế verification result hoặc giả lập deployment record.

## 15. Chẩn đoán kết quả can-i-deploy khó hiểu

| Dấu hiệu | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Lệnh báo deployable dù có consumer production mới | Consumer deployment record bị thiếu hoặc sai participant/environment | Đối soát danh sách service đang chạy với Broker |
| Lệnh không đủ dữ liệu dù provider test đã pass | Verification result chưa publish hoặc version mismatch | Kiểm tra provider version và publish result |
| Consumer check không tìm thấy provider | Provider deployment record thiếu hoặc ghi sai environment | Xác minh deployment thật và record |
| Provider check không thấy consumer | Consumer records thiếu, selector/pact chưa công bố | Kiểm tra consumer deployment và pact publication |
| Rollback xong nhưng matrix vẫn xét version mới | Deployment event chưa cập nhật | Record version thực tế sau rollback |
| Chỉ staging pass, production unknown | Mỗi environment có deployment set riêng | Record production và xác minh đúng environment |
| Branch main có pact mới nhưng deploy check không thấy | Branch selector không thay deployment record | Kiểm tra pact publication, branch metadata và deployment |
| CLI chạy exit code khác mong đợi | CLI/Broker version hoặc trạng thái unknown/failure khác nhau | Đọc output chi tiết và tài liệu version |
| Broker unavailable nhưng pipeline xanh | Script wrapper đang bỏ qua lỗi hoặc continue-on-error | Sửa policy fail-closed và logging |
| P19 được verify nhưng P20 được deploy | Build/deploy provenance bị lệch | Dùng cùng immutable artifact và digest |

### Checklist truy nguyên

Khi có nghi ngờ, kiểm tra theo thứ tự:

1. Participant đang được hỏi là consumer hay provider?
2. Application version có bất biến và đúng bản build không?
3. Environment đích có đúng tên và đã được quản lý nhất quán không?
4. Các participant liên quan đang chạy trong environment đã được record đầy đủ chưa?
5. Pact cần bảo vệ đã được consumer publish chưa?
6. Provider verification có kết quả cho đúng pact content và provider version chưa?
7. Kết quả đó có được publish lên đúng Broker không?
8. Rollback, canary và các version đang phục vụ có được phản ánh không?
9. Lệnh can-i-deploy có xét đúng environment/selector và output có phải success thực sự không?

Đừng chỉ kiểm tra câu cuối “deployable: yes”. Phải xác nhận **tập version nào đã được dùng để đưa ra kết luận**.

## 16. Liên hệ với Spring Cloud Contract

**Spring Cloud Contract (SCC)** có workflow riêng: contract DSL được quản lý theo version, generated provider tests xác minh implementation, và stub artifacts được phát hành để consumer test. Nó không mặc định dùng Pact Broker Matrix hoặc lệnh can-i-deploy.

Tuy vậy, SCC cũng có cùng bài toán provenance:

- Consumer đang dùng stub version nào?
- Provider build nào đã chạy generated contract tests?
- Stub artifact nào được phát hành?
- Bản provider nào đang triển khai trong từng environment?
- Consumer versions nào đang phụ thuộc vào provider?

Nếu tổ chức dùng cả Pact và SCC, nên thống nhất một hệ thống deployment inventory hoặc metadata release đáng tin cậy, nhưng không được giả định một verification result SCC tự xuất hiện trong Pact Broker. **Mỗi nguồn contract cần bằng chứng và công cụ tương ứng**. Việc record deployment có thể được tổ chức chung ở tầng CI/CD, nhưng semantics của contract verification vẫn riêng.

## 17. Bài tập phân tích: provider muốn deploy P21

Production đang có:

~~~text
checkout-service C42
notification-service N11
order-service P18
~~~

Broker ghi nhận:

| Cặp contract | Verification trên provider P18 | Deployment records |
|---|---|---|
| C42 → P18 | PASS | C42 và P18 được ghi production |
| N11 → P18 | PASS | N11 và P18 được ghi production |

Provider mới P21 đã chạy test:

| Cặp contract | Verification trên P21 |
|---|---|
| C42 → P21 | PASS |
| N11 → P21 | PASS |

Nhưng pipeline **chưa publish** kết quả verification P21. Khi chạy can-i-deploy P21 tới production, Broker chưa có đủ bằng chứng mới cho version P21. Không được suy ra rằng P21 tương thích chỉ vì file test report local cho thấy PASS.

Sau khi publish đúng verification results, P21 có thể được xét theo dữ liệu Broker. Nếu can-i-deploy success và các gate khác đạt, pipeline triển khai đúng artifact P21. Chỉ sau rollout thành công mới record P21 vào production.

### Biến thể A: thiếu deployment C42

Nếu C42 vẫn đang production nhưng deployment record của nó bị thiếu, ma trận có thể chỉ còn N11. P21 pass với N11 **không chứng minh P21 tương thích với C42**. Cần đối soát deployment inventory và khôi phục record chính xác trước quyết định.

### Biến thể B: rollback

P21 được triển khai nhưng phải rollback về P18. Nếu Broker vẫn ghi P21 là version hiện tại, can-i-deploy của consumer mới có thể xét sai provider. Cần cập nhật deployment record sau rollback thành công để trạng thái Broker khớp production.

### Biến thể C: provider P21 pass nhưng deployment sai image

CI xác minh P21 trên digest DP21, nhưng rollout dùng tag mutable `latest` đã trỏ sang digest DP22. Kết quả verification không chứng minh DP22. Cần dùng immutable digest và promote cùng artifact đã test.

## 18. Checklist vận hành can-i-deploy

- [ ] Consumer và provider participant names thống nhất giữa Pact, CI và deployment records.
- [ ] Application versions là commit/build ID bất biến, ánh xạ được tới artifact digest.
- [ ] Consumer publish Pact theo đúng consumer version; provider verification publish result theo đúng provider version.
- [ ] Publish result được bật và lỗi publish không bị bỏ qua.
- [ ] Mỗi deployment thành công đều record đúng participant, version và environment.
- [ ] Consumer và provider đều được record; không chỉ ghi provider.
- [ ] Record deployment diễn ra sau khi rollout thực sự thành công.
- [ ] Rollback cập nhật version đang phục vụ sau khi rollback hoàn tất.
- [ ] Canary/blue-green phản ánh đủ những versions còn nhận traffic.
- [ ] Environment names nhất quán; không trộn tags legacy với environment-aware workflow.
- [ ] Branch/tag không bị dùng thay deployment record.
- [ ] Kiểm tra Pact content, verification result và deployment set mà can-i-deploy thực sự đã xét.
- [ ] Trạng thái unknown/insufficient data không được tự động diễn giải thành success.
- [ ] Broker/CLI/network failure không bị wrapper script biến thành exit code xanh.
- [ ] Có quy trình manual override có audit nếu tổ chức thực sự cần.
- [ ] Có reconciliation định kỳ giữa runtime inventory/orchestrator và deployment records trong Broker.
- [ ] Các giới hạn ngoài contract như security, DB migration, feature flag, transport và performance có gate riêng.
- [ ] Khi đổi participant, environment hoặc version scheme, cập nhật CI/CD theo kế hoạch migration.

## 19. Tài liệu chính thức cần đối chiếu

Các trang dưới đây mô tả semantics của Broker, deployment records, môi trường và can-i-deploy. Cú pháp CLI cùng tính năng cụ thể có thể thay đổi theo version Pact Broker/CLI mà dự án đang vận hành:

- [Pact documentation — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)
- [Pact documentation — Environments](https://docs.pact.io/pact_broker/advanced_topics/environments)
- [Pact documentation — Recording deployments](https://docs.pact.io/pact_broker/recording_deployments_and_releases)
- [Pact documentation — Provider verification results](https://docs.pact.io/pact_broker/advanced_topics/provider_verification_results)
- [Pact documentation — Pact Broker CLI](https://docs.pact.io/pact_broker/client_cli)

**Kết luận:** can-i-deploy chỉ có thể đưa ra quyết định đáng tin khi Broker biết **Pact nào được tạo, provider version nào đã verify, consumer/provider version nào đang được triển khai và chúng thuộc environment nào**. Thiếu một deployment record có thể làm mất một nghĩa vụ tương thích; thiếu verification result làm mất bằng chứng; ghi sai version hoặc rollback làm ma trận không còn phản ánh thực tế. Với Java/Spring và CI/CD, cần công bố version bất biến, publish verification result, record deployment sau rollout thành công và đối soát định kỳ với runtime inventory. **Không có dữ liệu không có nghĩa là an toàn**: trạng thái chưa đủ bằng chứng phải được xử lý riêng, trước khi cho phép triển khai.

