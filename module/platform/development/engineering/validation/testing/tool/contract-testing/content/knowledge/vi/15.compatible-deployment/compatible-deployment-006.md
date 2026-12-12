# Ghi nhận record-deployment sau khi triển khai thành công

## Mục tiêu bài học

Trong quy trình contract testing với **Pact và Pact Broker**, kiểm tra tương thích trước khi triển khai chỉ là một nửa của vòng đời. Sau khi một phiên bản ứng dụng thực sự được đưa vào môi trường, tổ chức cần **ghi nhận chính xác phiên bản nào đang được triển khai ở đâu**. Nếu bỏ qua bước này, Pact Broker có thể đánh giá lần triển khai tiếp theo dựa trên trạng thái môi trường cũ, khiến các quyết định tương thích không phản ánh thực tế.

Bài học tập trung vào lệnh **`record-deployment`** và thời điểm sử dụng nó trong CI/CD cho ứng dụng Java/Spring. Sau bài này, bạn có thể:

- Phân biệt **kiểm tra trước triển khai**, **thực hiện triển khai** và **ghi nhận deployment sau thành công**.
- Giải thích vì sao chỉ ghi deployment sau khi hệ thống xác nhận phiên bản đã được triển khai theo tiêu chí vận hành.
- Dùng Pact Broker CLI để ghi nhận đúng participant, version và environment.
- Kết nối provider verification, `can-i-deploy`, deployment job và deployment record thành một luồng có thể truy vết.
- Xử lý deploy thất bại, rollout một phần, rollback, triển khai lại và trường hợp Broker tạm thời không truy cập được.
- Tránh nhầm deployment record với release record, verification result hoặc việc publish Pact.
- Thiết kế quyền CI tối thiểu và cơ chế reconciliation để dữ liệu Broker không lệch khỏi môi trường thật.

## 1. Vì sao phải ghi nhận deployment sau khi triển khai?

Giả sử hệ thống có hai ứng dụng:

- **Checkout** là consumer, gọi Pricing để lấy giá sản phẩm.
- **Pricing** là provider, cung cấp API giá bằng Spring Boot.
- **Pact Broker** lưu Pact, kết quả provider verification và thông tin vòng đời của các phiên bản.

Trước khi phát hành, Pricing candidate `P310` đã chạy provider verification với các Pact cần thiết và có kết quả tương thích. Pipeline cũng kiểm tra khả năng triển khai candidate vào `production`.

Sau đó hệ thống triển khai container/image của Pricing `P310` thành công. Nếu pipeline **không ghi nhận deployment**, Broker vẫn có thể cho rằng production đang chạy `P307`. Một pipeline khác sẽ lựa chọn hoặc đánh giá các consumer versions dựa trên dữ liệu không còn đúng.

Luồng đúng:

1. Xác minh candidate và các hợp đồng liên quan.
2. Kiểm tra khả năng triển khai vào môi trường đích.
3. Thực hiện deploy.
4. Chờ hệ thống xác nhận deploy thành công theo tiêu chí đã định.
5. Ghi nhận **đúng provider version** đã được đưa vào môi trường.
6. Tiếp tục smoke test/monitoring và xử lý rollback nếu có.

**Deployment record là dữ liệu về trạng thái triển khai thực tế.** Nó không tự chạy ứng dụng, không xác minh Pact và không chứng minh ứng dụng khỏe mạnh. Pipeline phải tạo record sau khi hành động deploy đã thành công.

## 2. Phân biệt bốn loại bằng chứng trong Pact Broker

| Tạo phẩm hoặc thao tác | Trả lời câu hỏi | Thời điểm |
| --- | --- | --- |
| **Pact publication** | Consumer version này đã công bố kỳ vọng nào với provider? | Sau khi consumer contract test chạy và Pact được publish |
| **Provider verification result** | Provider version cụ thể có đáp ứng Pact content cụ thể không? | Sau khi verifier thực sự chạy và công bố kết quả |
| **`can-i-deploy`** | Phiên bản candidate có đủ bằng chứng tương thích để vào environment đích không? | Trước khi triển khai |
| **`record-deployment`** | Phiên bản nào đã được triển khai vào environment nào? | Sau khi deploy thành công theo policy |

Bốn thao tác này liên quan nhưng không thay thế nhau:

- Publish Pact không có nghĩa provider đã xác minh nó.
- Provider verification PASS không có nghĩa candidate đã được deploy.
- `can-i-deploy` PASS là điều kiện cho phép theo dữ liệu hiện có, không phải hành động deploy.
- `record-deployment` không biến một verification FAIL thành PASS và không thay thế smoke test.

~~~mermaid
flowchart TD
    A["Consumer publish Pact"] --> B["Provider verification"]
    B --> C["Publish verification result"]
    C --> D["can-i-deploy candidate to production"]
    D --> E{"Được phép triển khai?"}
    E -- "Không" --> X["Dừng, xử lý incompatibility hoặc thiếu bằng chứng"]
    E -- "Có" --> F["Deploy artifact thực tế"]
    F --> G{"Deployment đạt tiêu chí thành công?"}
    G -- "Không" --> H["Không ghi deployment record; xử lý failure/rollback"]
    G -- "Có" --> I["record-deployment đúng version + environment"]
    I --> J["Smoke test, monitoring và audit"]
~~~

**Thời điểm ghi record rất quan trọng:** ghi trước deploy tạo ra trạng thái giả; ghi sau deploy thành công giúp Broker phản ánh môi trường.

## 3. Participant version phải trùng chính xác với artifact đã deploy

Pact Broker nhận diện participant bằng tên và version. Trong pipeline, version cần gắn với **một build bất biến** có thể truy xuất.

Ví dụ:

~~~text
Pacticipant: pricing
Candidate version: P310
Source commit: 8c2e9f1...
Container image:
  registry.example.test/pricing@sha256:abc123...
Environment: production
~~~

Trong ví dụ này:

- `pricing` là tên participant phải khớp với tên provider đã dùng khi publish/verify.
- `P310` là version định danh build. Đây chỉ là mã minh họa; dự án có thể dùng commit SHA, build ID hoặc version artifact.
- Commit và image digest giúp truy xuất chính xác code và artifact.
- `production` là environment đã được cấu hình và sử dụng nhất quán trong Pact Broker.

**Không dùng `latest`, `main` hoặc một tên nhánh thay cho version bất biến.** Nhánh `main` thay đổi theo commit; `latest` có thể trỏ tới artifact khác vào ngày mai. Nếu provider verification được công bố cho `P310` nhưng deployment record ghi `P311`, Broker không thể hiểu đó là cùng một build chỉ vì hai version gần nhau.

Một version string phải được sử dụng nhất quán qua các bước:

~~~text
Build Pricing
  version = P310
      |
      +--> Publish/verify metadata for P310
      |
      +--> Build image tagged/resolved to P310
      |
      +--> Deploy that exact image
      |
      +--> record-deployment pricing P310 production
~~~

Nếu hệ thống dùng image digest làm định danh artifact, hãy thống nhất cách ánh xạ digest sang participant version và lưu ánh xạ đó trong build metadata. Không để job deployment tự tính một version khác với job verification.

## 4. Cú pháp record-deployment

Pact Broker CLI có lệnh ghi nhận phiên bản đã được triển khai:

~~~bash
pact-broker record-deployment \
  --pacticipant pricing \
  --version P310 \
  --environment production
~~~

Ý nghĩa:

- `--pacticipant pricing`: participant được triển khai.
- `--version P310`: version chính xác của artifact đã được triển khai.
- `--environment production`: môi trường mà deployment record cần phản ánh.

Đây là ví dụ lệnh CLI; cần cấu hình Broker URL và quyền xác thực theo môi trường dự án, thường thông qua cấu hình CLI hoặc secret của CI. Không ghi token trực tiếp vào source code, command history dùng chung hay log build.

Trước khi dùng trong dự án thật, xác nhận:

1. Pact Broker đang sử dụng hỗ trợ môi trường và thao tác record deployment tương ứng.
2. Environment `production` đã được tạo/cấu hình trong Broker nếu phiên bản triển khai yêu cầu.
3. Tên participant `pricing` khớp chính xác với tên đã được publish.
4. Version `P310` đã được publish/verify với cùng định danh.
5. Deployment job thực sự triển khai artifact P310, không phải một tag trỏ động sang image khác.

### 4.1. Record deployment cho consumer cũng quan trọng

Ví dụ Checkout Web là consumer được triển khai:

~~~bash
pact-broker record-deployment \
  --pacticipant checkout-web \
  --version C220 \
  --environment production
~~~

Việc ghi nhận consumer deployment giúp Broker biết phiên bản Checkout nào đang chạy và chọn đúng Pact trong các quy trình tương thích sau này. Không chỉ provider mới cần deployment record.

Nếu ứng dụng Mobile được phân phối tới người dùng theo cơ chế release, có thể cần **release record** thay cho deployment record tùy vòng đời và mô hình môi trường. Hai khái niệm không đồng nghĩa; phần dưới sẽ phân biệt rõ.

## 5. Thứ tự chuẩn trong CI/CD

Một pipeline triển khai Pricing nên thực hiện theo trình tự:

### Bước 1 — Build và định danh artifact

- Build ứng dụng Spring Boot.
- Chạy unit/integration tests.
- Đóng gói artifact/container image.
- Gắn immutable version, ví dụ `P310`.
- Lưu commit SHA, image digest và build URL để truy vết.

### Bước 2 — Provider verification

- Lấy các Pact cần xác minh từ Broker theo selectors của dự án.
- Chuẩn bị provider states và dữ liệu test cô lập.
- Chạy Pact JVM provider verification trên implementation của Pricing.
- Publish kết quả với đúng provider version `P310`.

### Bước 3 — Kiểm tra khả năng deploy

Ví dụ:

~~~bash
pact-broker can-i-deploy \
  --pacticipant pricing \
  --version P310 \
  --to-environment production
~~~

Lệnh hỏi Broker liệu `P310` có đủ bằng chứng tương thích với các phiên bản consumer liên quan đến production theo dữ liệu và policy hiện có hay không.

Nếu lệnh thất bại vì có verification FAIL hoặc thiếu bằng chứng, pipeline cần dừng theo policy. Không bỏ qua lỗi bằng cách ghi deployment record trước để làm cho trạng thái Broker trông như đã cập nhật.

### Bước 4 — Thực hiện deploy

Ví dụ triển khai container Pricing vào Kubernetes hoặc nền tảng tương đương. Job phải chờ đến khi các điều kiện thành công đã định nghĩa được thỏa mãn, chẳng hạn:

- Deployment controller báo rollout hoàn tất.
- ReplicaSet mới đạt số replica sẵn sàng theo policy.
- Pod chạy image digest tương ứng với P310.
- Readiness probe thành công.
- Smoke check quan trọng xác nhận API có thể phục vụ request.

Tiêu chí cụ thể phụ thuộc nền tảng. Một lệnh `kubectl apply` trả exit code 0 **chưa đủ** để kết luận phiên bản đã phục vụ thành công.

### Bước 5 — Ghi nhận deployment

Chỉ sau khi deployment job xác nhận thành công, chạy:

~~~bash
pact-broker record-deployment \
  --pacticipant pricing \
  --version P310 \
  --environment production
~~~

Sau khi lệnh thành công, lưu log/metadata của record cùng deployment ID và artifact digest. Đây là bằng chứng rằng Broker đã được cập nhật với phiên bản đã triển khai.

### Bước 6 — Theo dõi sau triển khai

Tiếp tục smoke test, theo dõi error rate, latency, log và cảnh báo. Nếu cần rollback, phải cập nhật trạng thái deployment phản ánh phiên bản thực tế sau rollback theo cơ chế Broker và chính sách của dự án.

## 6. Ví dụ workflow cho ứng dụng Java/Spring

Pact provider test trong Pricing có thể dùng Spring Boot và Pact JVM:

~~~java
@Provider("pricing")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    PriceRepository repository;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port)
        );
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("sku-42 has a VND price")
    void priceExists() {
        repository.deleteBySku("sku-42");
        repository.save(
            new PriceEntity("sku-42", 199000L, "VND")
        );
    }

    @AfterEach
    void cleanup() {
        repository.deleteBySku("sku-42");
    }
}
~~~

Đây là khung minh họa: cần import, dependency Pact JVM/JUnit 5, cấu hình Broker, datasource test và các lớp ứng dụng thực tế. `PriceRepository` và `PriceEntity` thuộc dự án. Test cần dùng provider state cô lập và đảm bảo dữ liệu được commit để HTTP request tới random port nhìn thấy fixture.

**Pact verification và record-deployment là hai công việc ở hai tầng khác nhau:**

- Test Java xác minh API Pricing thực sự trả response phù hợp.
- Job CI công bố verification result gắn với P310.
- Deployment platform triển khai artifact P310.
- Job CI sau deploy gọi `record-deployment` để cập nhật trạng thái môi trường.

Không đặt lệnh `record-deployment` trong `@AfterEach`, provider state handler hoặc test method. Một bài test không phải là nguồn sự thật về việc production đã triển khai artifact nào.

## 7. Xác định thế nào là triển khai thành công?

Cụm từ “deploy thành công” phải có định nghĩa kỹ thuật trong pipeline. Nếu không, mỗi team có thể ghi deployment record ở thời điểm khác nhau.

### 7.1. Một số tiêu chí thường dùng

| Mô hình triển khai | Điều kiện có thể dùng để xác nhận |
| --- | --- |
| Kubernetes Deployment | Rollout hoàn tất, replica mới Ready, image digest đúng |
| VM/service manager | Service chạy đúng artifact, health check và smoke test đạt |
| Container platform | Revision mới được nền tảng xác nhận healthy và nhận traffic theo policy |
| Blue/green | Green environment đã được xác nhận và chuyển traffic theo bước release |
| Serverless | Function/version mới đã được publish và alias/route trỏ đúng version theo policy |
| On-premise | Bộ triển khai xác nhận đúng package/version đã cài và service hoạt động |

Không có một tiêu chí duy nhất áp dụng cho mọi nền tảng. Tổ chức cần xác định **điểm chuyển trạng thái** mà tại đó một version được coi là đã triển khai vào environment.

### 7.2. Không ghi record chỉ vì artifact đã được tạo

Các tình huống sau chưa đủ:

- Build đã tạo image nhưng chưa deploy.
- Image đã push vào registry nhưng chưa được chọn chạy.
- Manifest đã apply nhưng pod chưa Ready.
- Canary mới nhận 1% traffic trong khi policy chỉ ghi deployment khi rollout hoàn tất.
- Deployment job đã gửi request tới nền tảng nhưng nền tảng chưa xác nhận.
- Smoke test thất bại và rollout bị hủy.

Nếu tổ chức muốn ghi nhận một phiên bản ngay khi bắt đầu canary, phải định nghĩa rõ environment hoặc deployment model phản ánh đúng giai đoạn đó. Không dùng nhãn `production` như thể rollout toàn phần đã thành công khi chỉ một phần traffic đang chạy phiên bản mới.

## 8. Rolling, canary và nhiều version cùng tồn tại

Trong rollout thực tế, hai phiên bản có thể cùng phục vụ request:

~~~text
Production Pricing:
  P307: 3 replicas, đang phục vụ traffic
  P310: 2 replicas, vừa vào rollout
~~~

Nếu Broker chỉ được cập nhật như thể P310 đã thay thế hoàn toàn P307 trong khi P307 vẫn phục vụ consumer, deployment metadata có thể không phản ánh chính xác trạng thái cần bảo vệ.

Cách tổ chức phụ thuộc vào khả năng của Pact Broker và mô hình environment của tổ chức:

- Nếu Broker/environment model hỗ trợ biểu diễn các deployment đồng thời, ghi nhận theo cơ chế đó.
- Nếu nền tảng chỉ quản lý một version active theo participant/environment trong workflow hiện tại, dùng inventory triển khai bổ sung hoặc mô hình environment/participant phù hợp để không làm mất thông tin coexistence.
- Chỉ coi P307 đã rời production khi traffic và workload thực tế đã ngừng phục vụ bằng version đó.
- Kiểm tra selectors và `can-i-deploy` có đang lấy đủ các version cần hỗ trợ trong rollout hay không.

**Không giả định một lần gọi `record-deployment` luôn mô tả đầy đủ mọi replica hoặc mọi canary route.** Lệnh ghi nhận deployment version ở cấp participant/environment; mức chi tiết được quản lý phụ thuộc Broker, CLI và cách tổ chức định nghĩa environment.

### 8.1. Ví dụ rollout an toàn

~~~mermaid
flowchart TD
    A["P310 vượt provider verification"] --> B["can-i-deploy P310 to production"]
    B --> C{"PASS?"}
    C -- "Không" --> X["Không bắt đầu rollout"]
    C -- "Có" --> D["Deploy canary P310"]
    D --> E["Readiness + smoke + metrics"]
    E --> F{"Canary đạt policy?"}
    F -- "Không" --> R["Rollback canary, giữ P307"]
    F -- "Có" --> G["Mở rộng rollout P310"]
    G --> H{"Toàn bộ rollout đạt?"}
    H -- "Không" --> R
    H -- "Có" --> I["Xác nhận P310 deployed"]
    I --> J["record-deployment P310"]
~~~

Đây là luồng ví dụ. Một số tổ chức ghi nhận deployment ngay khi canary bắt đầu trong một environment riêng; tổ chức khác chỉ ghi khi rollout hoàn tất. Điều quan trọng là **định nghĩa nhất quán và không làm sai trạng thái production**.

## 9. Deploy thất bại, rollback và record bị lệch

### 9.1. Deploy thất bại trước khi version mới phục vụ traffic

Ví dụ P310 không vượt readiness và platform tự hủy rollout, P307 tiếp tục chạy:

- Không ghi `record-deployment` P310 như một deployment thành công.
- Giữ deployment record phản ánh phiên bản thực tế P307.
- Ghi log thất bại và nguyên nhân.
- Nếu Broker đã bị cập nhật nhầm trước đó, phải thực hiện quy trình reconciliation để sửa trạng thái metadata.

### 9.2. Deploy thành công nhưng bước record thất bại

Đây là một trường hợp nguy hiểm:

~~~text
Platform:
  P310 đã triển khai thành công

Pact Broker:
  vẫn ghi P307 là deployed
~~~

Hệ thống thực và dữ liệu Broker đã lệch nhau. Nếu pipeline coi toàn bộ job thất bại và rollback tự động chỉ vì Broker tạm thời không truy cập được, có thể gây rollback không cần thiết. Nếu pipeline coi thành công mà không retry, các deploy gate sau đó có thể dựa trên dữ liệu cũ.

Một cách xử lý:

1. Lưu kết quả deploy thành công cùng provider version và deployment ID.
2. Thử ghi deployment record lại theo retry policy hữu hạn.
3. Nếu Broker tiếp tục lỗi, phát cảnh báo và tạo tác vụ reconciliation.
4. Không tuyên bố metadata đã đồng bộ cho tới khi đọc/xác nhận được trạng thái tương ứng theo cơ chế được hỗ trợ.
5. Cân nhắc policy vận hành: giữ deployment mới và sửa metadata, hay rollback có kiểm soát nếu thiếu record tạo rủi ro quá lớn. Quyết định này phải được định nghĩa trước.

**Không ghi version mới khi chưa triển khai chỉ để làm Broker khớp với một candidate.** Nếu deployment chưa thành công, metadata phải tiếp tục phản ánh version đang hoạt động.

### 9.3. Rollback về phiên bản cũ

Giả sử P310 gặp lỗi runtime và đội ngũ quay về P307. Sau khi rollback hoàn tất và P307 thực sự phục vụ lại, cần cập nhật trạng thái deployment trong Broker theo quy trình của tổ chức để phản ánh P307 là version được triển khai.

~~~text
Trước rollout:
  production -> P307

Sau rollout thành công:
  production -> P310
  record-deployment P310

Sau rollback thành công:
  production -> P307
  cập nhật deployment metadata theo trạng thái P307
~~~

Không chỉ ghi một deployment record mới mà bỏ qua trạng thái version cũ nếu mô hình Broker yêu cầu thao tác vòng đời khác. Đối chiếu CLI/API của Broker để quản lý việc thay thế/hủy deployment cũ đúng cách. Các tên lệnh quản lý undeployment có thể phụ thuộc phiên bản, nên không sao chép lệnh từ một phiên bản khác khi chưa xác nhận.

### 9.4. Record trùng hoặc deploy lại cùng version

Một phiên bản có thể được triển khai lại sau khi restart hoặc redeploy. Không tạo version mới chỉ vì chạy lại cùng artifact; version nên định danh build, không phải số lần chạy pipeline.

Nếu gọi record lặp lại, hãy tuân theo semantics và khả năng idempotent của Broker CLI/API phiên bản đang dùng. CI có thể ghi deployment ID riêng ở hệ thống triển khai để truy vết từng lần chạy, trong khi participant version vẫn là cùng artifact version.

## 10. Deployment record khác release record thế nào?

Pact Broker có thể theo dõi cả **deployment** và **release**. Chúng mô tả hai vòng đời khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Deployment | Một version được triển khai vào environment | Pricing P310 chạy trong `production` |
| Release | Một version được phát hành/phân phối tới người dùng hoặc bên nhận | Mobile Checkout M119 phát hành qua app store |
| Support ended | Một release không còn nằm trong chính sách hỗ trợ | Mobile M116 đã hết hỗ trợ theo policy |
| Verification | Provider version được xác minh với Pact content | Pricing P310 PASS với Pact Checkout C220 |

Ví dụ:

- Pricing là dịch vụ backend triển khai trực tiếp lên production: dùng deployment record.
- Checkout Mobile được phát hành qua app store và người dùng tự cập nhật: release record có thể phản ánh vòng đời phân phối phù hợp hơn.
- Một ứng dụng đã release không nhất thiết mọi thiết bị đang chạy version đó; release không đồng nghĩa deployment vào một runtime duy nhất.
- Một backend đã deploy không đồng nghĩa nó đã được phát hành cho mọi đối tác hoặc khách hàng nếu còn bước phân phối riêng.

Chọn thao tác phù hợp với **cách version thực sự đi vào sử dụng**. Đừng ghi `record-deployment` cho một mobile binary chỉ vì nó đã được upload lên store, nếu theo policy đó mới là bước chuẩn bị phát hành.

## 11. Tác động tới consumer selectors và can-i-deploy

Deployment record không chỉ là audit. Nó có thể ảnh hưởng việc chọn Pact và đánh giá tương thích.

Giả sử Checkout C220 được ghi nhận triển khai production. Khi Pricing P311 chạy provider verification, selectors theo **deployed versions** có thể chọn Pact của Checkout C220. Khi Pricing P311 chuẩn bị deploy, `can-i-deploy` đánh giá dựa trên những consumer/provider versions được ghi nhận liên quan đến production.

Nếu quên ghi Checkout C220 sau deploy, một provider candidate sau đó có thể không được kiểm tra với Pact C220 theo selector dựa trên deployment. Nếu ghi Pricing P310 trước khi deploy, các pipeline khác có thể tin nhầm rằng production đã chạy P310.

### 11.1. Ví dụ chuỗi version

~~~text
Checkout C220:
  publish Pact -> checkout-web C220 / pricing
  deploy C220 to production
  record-deployment checkout-web C220 production

Pricing P310:
  verify Pact checkout-web C220 -> PASS
  can-i-deploy pricing P310 to production -> PASS
  deploy P310
  record-deployment pricing P310 production
~~~

Kết quả là Broker có dữ liệu để đánh giá phiên bản hai phía trong environment.

### 11.2. Nếu can-i-deploy PASS nhưng deployment không chạy?

Không có deployment record mới. Candidate chỉ **được phép triển khai theo bằng chứng tại thời điểm kiểm tra**, chưa phải version đã chạy.

Nếu deploy thất bại, giữ trạng thái thực tế. Nếu sau đó Pact hoặc deployment của consumer thay đổi, cần chạy lại `can-i-deploy` trước khi thử deploy candidate lần nữa theo policy.

### 11.3. Nếu deployment thành công nhưng can-i-deploy bị bỏ qua?

Đây là vi phạm quy trình. Record-deployment sau đó chỉ làm Broker biết version đã chạy; nó không thể quay ngược thời gian để ngăn một breaking change đã xảy ra. Cần có audit, xử lý tương thích/rollback và khôi phục deploy gate.

## 12. Ví dụ pipeline: deploy rồi record

Pseudo-pipeline dưới đây minh họa **thứ tự**, không phải cấu hình chạy nguyên xi của Jenkins, GitHub Actions hay Azure DevOps:

~~~text
build:
  build Spring Boot Pricing
  version = immutable build id
  image = build and push exact image
  run unit + integration tests

verify:
  run Pact provider verification for version
  publish verification result to Broker

pre_deploy:
  run can-i-deploy for pricing/version to production
  if result is not allowed:
    stop

deploy:
  deploy exact image digest
  wait for rollout/readiness
  run smoke checks
  if deployment is not successful:
    stop without record-deployment

record:
  pact-broker record-deployment
    --pacticipant pricing
    --version <same immutable version>
    --environment production

post_deploy:
  record deployment metadata in CI audit
  monitor service health
  reconcile Broker state if record operation failed
~~~

Điểm bắt buộc là giá trị `<same immutable version>` phải giống version đã dùng ở bước verify và đúng image digest được deploy. Không lấy version từ tag `latest` ở thời điểm record.

### 12.1. Ví dụ shell trong CI

~~~bash
set -euo pipefail

APP_VERSION="P310"
TARGET_ENV="production"

# Bước trước đã chạy provider verification và publish kết quả.
pact-broker can-i-deploy \
  --pacticipant pricing \
  --version "$APP_VERSION" \
  --to-environment "$TARGET_ENV"

# Thay bằng lệnh triển khai thực tế của nền tảng.
./deploy-pricing.sh "$APP_VERSION" "$TARGET_ENV"

# Chỉ chạy khi deploy command và điều kiện rollout đã thành công.
pact-broker record-deployment \
  --pacticipant pricing \
  --version "$APP_VERSION" \
  --environment "$TARGET_ENV"
~~~

Đây là minh họa shell; `deploy-pricing.sh` đại diện cho deployment tool của tổ chức, không phải script có sẵn. Nếu command deploy chỉ trả về sau khi gửi yêu cầu mà rollout tiếp tục bất đồng bộ, cần thêm bước chờ/truy vấn trạng thái trước lệnh record. `set -e` giúp dừng khi lệnh trả mã lỗi, nhưng **không thay thế** kiểm tra readiness, traffic và smoke criteria của nền tảng.

## 13. Quyền truy cập và an toàn của deployment job

Job publish verification và job ghi deployment record có thể cần các quyền khác nhau:

| Job | Quyền tối thiểu cần có |
| --- | --- |
| Consumer CI publish Pact | Publish Pact cho consumer participant/version của mình |
| Provider verification CI | Đọc Pact được phép, publish verification result cho provider |
| Pre-deploy gate | Đọc dữ liệu tương thích/Matrix để gọi can-i-deploy |
| Deployment job | Thực hiện triển khai lên environment đích |
| Post-deploy recorder | Ghi deployment record cho participant/version/environment đã triển khai |

Một số pipeline gộp các bước này vào cùng một service account. Nếu vậy, vẫn nên cấp **quyền tối thiểu cần thiết** và tách secret theo môi trường khi có thể.

Thực hành an toàn:

- Không nhúng Broker token vào image hoặc repository.
- Dùng secret manager/CI secret và giới hạn quyền token.
- Không để pull request từ fork không tin cậy có thể lấy credential ghi deployment production.
- Ghi audit gồm actor/service account, participant, version, environment, CI run ID và deployment ID.
- Chỉ cho phép deployment job đã được phê duyệt ghi record vào environment production.
- Không cho webhook hoặc payload bên ngoài tùy ý chọn participant/version/environment để ghi record.
- Theo dõi các lần record thủ công, vì thao tác thủ công có thể làm sai trạng thái nếu không gắn với deployment thật.

## 14. Reconciliation: đồng bộ Broker với môi trường thật

Ngay cả pipeline được thiết kế tốt vẫn có thể lệch do:

- Broker downtime sau khi deployment hoàn tất.
- Credential hết hạn.
- Job bị hủy giữa deploy và record.
- Một thao tác triển khai thủ công ngoài CI.
- Rollback khẩn cấp không qua pipeline chuẩn.
- Version được triển khai nhưng record nhầm participant hoặc environment.

Vì vậy, nên có quy trình **reconciliation** định kỳ hoặc theo sự kiện:

1. Lấy inventory version thực tế từ nền tảng deployment (Kubernetes, VM inventory, release system).
2. So sánh với deployment records của Pact Broker theo participant và environment.
3. Xác định record thiếu, record thừa hoặc version không khớp.
4. Đối chiếu deployment ID, artifact digest và thời điểm thay đổi trước khi sửa.
5. Chỉ ghi/cập nhật record sau khi có bằng chứng từ hệ thống triển khai.
6. Lưu audit về thay đổi metadata và cảnh báo nếu có drift kéo dài.

Reconciliation không được tự đoán version từ branch hoặc timestamp. Nếu inventory không đủ rõ, đưa trường hợp vào hàng đợi điều tra thay vì ghi record sai.

### 14.1. Dashboard nên theo dõi gì?

| Chỉ số | Ý nghĩa |
| --- | --- |
| Deployed version theo participant/environment | Broker đang nghĩ version nào đã được triển khai |
| Artifact digest của version đó | Có truy ra đúng image/package không |
| Thời điểm deployment record gần nhất | Phát hiện môi trường deploy nhưng chưa ghi record |
| Deployment thành công nhưng record thất bại | Độ lệch metadata cần xử lý |
| Record có version không tồn tại trong artifact inventory | Có thể ghi nhầm version |
| `can-i-deploy` result và thời điểm kiểm tra | Candidate có đủ bằng chứng trước deploy không |
| Rollback count và thời gian reconcile | Chất lượng xử lý sau deploy |
| Consumer versions được selectors chọn | Provider có đang bảo vệ đúng tập consumer không |

## 15. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Broker vẫn cho rằng P307 đang production sau khi P310 đã deploy | Bỏ quên `record-deployment` hoặc command thất bại | Retry có kiểm soát, reconcile theo inventory thật |
| Broker ghi P310 nhưng production thực vẫn P307 | Gọi record trước deploy hoặc sai version | Kiểm tra thứ tự pipeline và artifact digest |
| `can-i-deploy` không chọn consumer vừa deploy | Consumer deployment record thiếu hoặc sai environment | Ghi nhận consumer version sau deploy thành công |
| Verification PASS nhưng can-i-deploy FAIL | Thiếu Pact/result của version liên quan hoặc có cặp khác FAIL | Xem Matrix, selectors và deployment/release records |
| Record dùng `main` thay cho version | Nhầm branch với participant version | Dùng build ID/commit/artifact version bất biến |
| Deploy command trả 0 nhưng app chưa Ready | Coi việc submit lệnh là deploy hoàn tất | Chờ rollout/readiness/smoke theo policy |
| Record thành công nhưng smoke test sau đó FAIL | Tiêu chí record quá sớm hoặc smoke là bước hậu kiểm | Xác định mốc thành công; có quy trình rollback và cập nhật record |
| Rollback xong Broker vẫn ghi version mới | Không cập nhật trạng thái deployment sau rollback | Reconcile theo version đang thực sự phục vụ |
| Mobile binary bị ghi deployment thay vì release | Nhầm phân phối app với runtime deployment | Dùng lifecycle record phù hợp |
| Hai version cùng phục vụ nhưng Broker chỉ phản ánh một version | Environment model không thể hiện coexistence | Điều chỉnh mô hình tracking/inventory, không xóa dấu version còn chạy |

## 16. Bài tập thực hành

Bạn phụ trách triển khai Pricing Spring Boot. Candidate `P310` đã chạy Pact provider verification và cần được đưa lên `production`. Phiên bản hiện tại là `P307`. Checkout Web `C220` cũng vừa được triển khai.

### Phần A — Chuẩn bị bằng chứng

1. Chạy provider verification cho `pricing P310` và publish kết quả với version bất biến.
2. Chạy `can-i-deploy` cho `pricing P310` vào `production`.
3. Xác nhận Pact Broker có participant names, version và environment đúng.

### Phần B — Thực hiện deployment

4. Triển khai chính xác image digest tương ứng với P310.
5. Chờ rollout hoàn tất và readiness/smoke criteria đạt.
6. Ghi nhận `checkout-web C220` sau khi nó được triển khai thành công, nếu chưa có record.
7. Chỉ sau khi Pricing P310 thành công, chạy `record-deployment` cho participant `pricing`, version `P310`, environment `production`.
8. Đọc lại deployment inventory/Matrix theo công cụ và quy trình được dự án hỗ trợ để xác nhận record phản ánh đúng.

### Phần C — Thử failure và rollback

9. Mô phỏng rollout P311 thất bại trước khi phục vụ traffic. Xác nhận không ghi deployment record P311 như một bản đã triển khai thành công.
10. Mô phỏng deployment P310 thành công nhưng Pact Broker tạm thời không truy cập được ở bước record. Xây dựng retry/reconciliation có audit.
11. Thực hiện rollback về P307; xác nhận deployment metadata được cập nhật để phản ánh version thực tế.
12. Thử tình huống P307 và P310 cùng phục vụ traffic trong canary/rolling rollout. Ghi rõ environment model/inventory nào bảo toàn thông tin version coexistence.

**Tiêu chí đạt:** record chỉ xuất hiện sau khi version thực sự đạt tiêu chí deployment; participant/version/environment trùng với artifact; deploy thất bại không tạo record giả; lỗi Broker sau deploy được phát hiện và reconcile; rollback và rollout nhiều version được phản ánh đúng.

## 17. Checklist trước khi hoàn tất một deployment record

- [ ] Provider/consumer participant name đúng với tên đã publish lên Pact Broker.
- [ ] Version là định danh bất biến của build/artifact, không phải `latest` hay branch name.
- [ ] Provider verification đã chạy trên đúng version được đề xuất deploy.
- [ ] `can-i-deploy` đã kiểm tra đúng candidate và environment đích.
- [ ] Deployment thực tế đã được nền tảng xác nhận thành công theo policy.
- [ ] Image/package đang chạy có digest/version khớp candidate.
- [ ] Environment name trong Broker thống nhất với environment thực tế.
- [ ] Lệnh `record-deployment` chỉ chạy sau điều kiện thành công.
- [ ] Record result được lưu cùng CI run/deployment ID.
- [ ] Nếu record thất bại, có retry, cảnh báo và reconciliation.
- [ ] Nếu rollout nhiều version, inventory/record model không che khuất version còn phục vụ.
- [ ] Nếu rollback, deployment metadata được cập nhật theo trạng thái thực.
- [ ] Nếu là mobile/desktop release, đã chọn release lifecycle phù hợp thay vì giả định deployment.
- [ ] Có kiểm tra định kỳ Broker metadata với inventory thực tế.

## Tổng kết

**`record-deployment` phải được gọi sau khi triển khai thành công**, với đúng participant, immutable version và environment của artifact đã thực sự được đưa vào sử dụng. Trước đó, provider cần có verification result phù hợp và candidate cần vượt qua `can-i-deploy`; sau deploy, record giúp Pact Broker chọn đúng consumer/provider versions và đánh giá compatibility cho các lần phát hành tiếp theo. Nếu deployment thất bại, không ghi một record thành công giả. Nếu deploy thành công nhưng Broker lỗi, phải retry hoặc reconcile dựa trên inventory thực tế. Giữ deployment record đồng bộ với môi trường là một phần của kiểm thử hợp đồng có thể vận hành an toàn, không chỉ là thao tác metadata cuối pipeline.
