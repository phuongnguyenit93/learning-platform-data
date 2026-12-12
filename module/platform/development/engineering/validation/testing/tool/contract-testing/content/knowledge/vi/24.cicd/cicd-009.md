# Ghi nhận deployment hoặc release sau bước xác minh triển khai

Trong contract testing, việc xác minh provider thành công và việc đưa một phiên bản ứng dụng vào môi trường là hai sự kiện khác nhau. Provider verification cho biết một phiên bản provider đáp ứng những Pact đã được kiểm tra. Deployment verification xác nhận artifact đã được triển khai và vượt qua các bước kiểm tra vận hành của môi trường. Chỉ sau khi **deployment thực sự hoàn tất**, pipeline mới nên ghi nhận deployment vào Pact Broker. Với ứng dụng được phát hành tới người dùng như mobile app hoặc SDK, pipeline ghi nhận **release** sau khi bản phát hành thực sự được công bố theo quy trình của sản phẩm.

Các bản ghi này giúp Pact Broker biết phiên bản nào đang chạy hoặc đã được phát hành, từ đó chọn đúng consumer versions cho provider verification và đánh giá khả năng tương thích của các lần triển khai tiếp theo. Nếu ghi nhận quá sớm, quá muộn hoặc sai application version, dữ liệu Broker sẽ không phản ánh thực tế và có thể dẫn đến quyết định can-i-deploy sai.

Bài học thuộc chương **CI/CD** của module thực hành kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là thứ tự xác minh trước triển khai, ghi nhận deployment/release sau khi sự kiện thực tế thành công, xử lý rollback và rollout nhiều phiên bản, cũng như giữ nhất quán định danh giữa build, verification result, artifact và bản ghi vòng đời.

## 1. Phân biệt verification, deployment và release

Ba khái niệm này trả lời ba câu hỏi khác nhau:

| Sự kiện | Câu hỏi | Ví dụ |
|---|---|---|
| **Provider verification** | Provider version này có đáp ứng Pact đã chọn không? | order-service P52 verify Pact của checkout-web |
| **Deployment** | Artifact version nào đã được triển khai vào environment nào? | order-service P52 đã chạy ở production |
| **Release** | Application version nào đã được phát hành tới người dùng/khách hàng? | checkout-mobile M15 đã phát hành tới người dùng |

Provider verification có thể chạy trước khi artifact được deploy. Một build xanh không tự có nghĩa nó đã được triển khai. Tương tự, tạo một file APK hoặc upload artifact lên kho lưu trữ chưa chắc đã là release tới người dùng.

Trong Pact Broker:

- **record-deployment** ghi nhận một application version đã được deploy vào một environment.
- **record-release** ghi nhận một application version đã được phát hành theo quy trình release của ứng dụng.
- **record-support-ended** ghi nhận một released version đã hết thời gian được hỗ trợ, khi chính sách hỗ trợ thực sự kết thúc.
- **record-undeployment** có thể được dùng để ghi nhận một version đã bị gỡ khỏi environment, theo workflow và phiên bản Broker CLI đang sử dụng.

Các lệnh này **cập nhật metadata vòng đời**. Chúng không triển khai ứng dụng, không chạy health check và không xác minh contract thay cho provider verifier.

## 2. Luồng CI/CD đúng thứ tự

Với một dịch vụ backend như order-service, pipeline có thể đi theo thứ tự:

```mermaid
flowchart TD
    A[Build artifact với version bất biến]
    B[Publish Pact và provider verification evidence]
    C[can-i-deploy tới environment đích]
    D{Compatibility gate PASS?}
    E[Deploy đúng artifact đã kiểm tra]
    F[Smoke test và health verification]
    G{Deployment thành công?}
    H[record-deployment]
    I[Không ghi deployment thành công]
    J[Theo dõi và phát hành]
    A --> B --> C --> D
    D -->|Không| I
    D -->|Có| E --> F --> G
    G -->|Có| H --> J
    G -->|Không| I
```

Điểm cần giữ:

1. **Build một lần, phát hành cùng artifact:** không build lại một binary khác sau khi đã kiểm tra.
2. **Xác minh contract trước khi triển khai:** chạy provider verification và công bố kết quả với provider version chính xác.
3. **Đánh giá môi trường đích:** gọi can-i-deploy với đúng application version và environment dự định.
4. **Triển khai và xác minh vận hành:** deploy artifact, chờ rollout, kiểm tra readiness/health và smoke test theo chính sách.
5. **Ghi nhận sau thành công:** chỉ khi deployment thực tế đạt tiêu chí thành công mới gọi record-deployment.

can-i-deploy là gate trước triển khai; record-deployment là bản ghi sự kiện sau triển khai. Không đảo hai bước này và không dùng record như một lời hứa rằng deployment sắp diễn ra.

## 3. Điều kiện đầu vào để ghi nhận chính xác

Trước khi gọi Broker, pipeline phải biết:

- **Pacticipant name:** tên consumer/provider thống nhất với tên trong Pact, ví dụ order-service.
- **Application version:** định danh bất biến của artifact đã build, ví dụ commit SHA hoặc build version P52.
- **Environment:** tên environment đã được cấu hình trong Broker, ví dụ production, staging.
- **Broker URL:** đúng instance mà consumer publish Pact và provider publish verification result.
- **Credentials:** token có quyền ghi deployment/release record, được cấp qua secret manager.
- **Kết quả deployment:** trạng thái triển khai và smoke/health check đã đạt tiêu chí thành công.

Tên participant, version và environment là khóa liên kết dữ liệu. Nếu consumer publish Pact với version C24, nhưng deployment pipeline ghi C-24 hoặc một build number khác không liên hệ được, Broker có thể không ghép đúng bằng chứng.

### Dùng version bất biến

Nên dùng một giá trị không đổi cho cùng một artifact:

```text
GIT_COMMIT       = 8f4a...c91d
ARTIFACT_VERSION = 8f4a...c91d
IMAGE_DIGEST     = sha256:...
PACT_PROVIDER_VERSION = 8f4a...c91d
DEPLOY_VERSION   = 8f4a...c91d
```

Có thể dùng semantic version nếu quy trình đảm bảo version đó xác định duy nhất một artifact. Tránh latest, tên branch hoặc chuỗi thay đổi theo thời gian làm version ứng viên. Branch là metadata hữu ích, nhưng không thay thế application version bất biến.

## 4. Ghi nhận deployment sau khi deploy thành công

Pact Broker CLI có lệnh record-deployment. Ví dụ:

```bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$APP_VERSION" \
  --environment production
```

Trong đó:

- **--pacticipant:** tên application đã được khai báo trong Pact Broker.
- **--version:** đúng version của artifact vừa deploy.
- **--environment:** environment mà artifact thực sự đã được triển khai.

Đây là ví dụ CLI; cần dùng đúng phiên bản Pact Broker CLI, URL và authentication của tổ chức. Không đặt token thật trong file YAML, script được commit hoặc output log.

### Gọi ở đâu trong pipeline?

Lệnh phải nằm sau bước deploy và bước xác minh deployment:

```text
deploy artifact P52 to production
wait for rollout to finish
check deployment status
run readiness / smoke checks
if all required checks pass:
    record-deployment(order-service, P52, production)
else:
    stop pipeline and investigate
```

Nếu lệnh deploy trả exit code 0 nhưng workload chưa sẵn sàng, chưa nên ghi nhận thành công chỉ dựa trên exit code đó. Tiêu chí thành công phải phản ánh trạng thái thực tế: rollout hoàn tất, đúng image/version đang chạy, health check đạt và các smoke tests bắt buộc vượt qua.

### Không ghi trước để chuẩn bị can-i-deploy

Một sai lầm nghiêm trọng là gọi record-deployment trước can-i-deploy để Broker “biết” candidate sắp chạy. Khi đó Broker có thể tin một version đã hiện diện trong environment dù nó chưa được deploy. can-i-deploy cần đánh giá candidate dựa trên trạng thái hiện có; sau khi deployment thành công mới cập nhật trạng thái mới.

## 5. Ghi nhận release cho ứng dụng phát hành tới người dùng

Không phải mọi ứng dụng đều có deployment theo cách backend service triển khai vào Kubernetes. Với mobile app, desktop client, SDK hoặc ứng dụng phát hành theo kênh phân phối, version có thể được **release** và tiếp tục tồn tại trên thiết bị khách hàng trong thời gian dài.

Ví dụ:

```bash
pact-broker record-release \
  --pacticipant checkout-mobile \
  --version "$MOBILE_VERSION" \
  --environment production
```

Lệnh minh họa ghi nhận version checkout-mobile đã được release theo môi trường/quy ước của tổ chức. Cú pháp chính xác và việc dùng environment cần đối chiếu Broker CLI version đang triển khai.

### Khi nào một version được xem là released?

Tùy mô hình phân phối:

- Mobile: bản phát hành đã được công bố tới kênh phân phối/người dùng theo tiêu chí sản phẩm.
- Desktop: installer/update channel đã phát hành cho khách hàng.
- SDK/library: package đã được phát hành tới repository mà người dùng được phép lấy và sử dụng, theo định nghĩa release của tổ chức.
- Client nội bộ: version đã được công bố và đưa vào phạm vi sử dụng chính thức.

Một build chỉ tồn tại trong CI artifact storage hoặc bản beta chưa được đưa vào nhóm consumer mục tiêu không nhất thiết là release production. Hãy định nghĩa rõ release event và environment mà tổ chức muốn theo dõi.

### Release mới không tự kết thúc hỗ trợ release cũ

Khi checkout-mobile M15 phát hành, người dùng vẫn có thể tiếp tục dùng M14. Nếu M14 còn trong chính sách hỗ trợ, provider vẫn có thể cần tương thích với Pact của M14. Chỉ ghi nhận hết hỗ trợ khi tổ chức thực sự ngừng hỗ trợ version đó:

```bash
pact-broker record-support-ended \
  --pacticipant checkout-mobile \
  --version M14 \
  --environment production
```

Đây là ví dụ theo Pact Broker CLI; kiểm tra options/version trước khi áp dụng. Không dùng record-support-ended để loại bỏ một Pact đang FAIL chỉ nhằm làm pipeline xanh.

## 6. So sánh record-deployment và record-release

| Tiêu chí | record-deployment | record-release |
|---|---|---|
| Mô tả | Version đã được deploy vào environment | Version đã được release tới người dùng/khách hàng |
| Thường dùng cho | Backend, web app, service, workload triển khai tập trung | Mobile, desktop, SDK hoặc client phân phối theo release |
| Thời điểm | Sau khi deploy thành công và đã xác minh | Sau khi release event thực sự hoàn tất |
| Điều Broker biết | Version đang hiện diện trong environment | Version đã được phát hành và còn có thể được sử dụng |
| Kết thúc vòng đời | Undeploy/record version thay thế theo quy trình | Record support ended khi ngừng hỗ trợ |
| Lỗi nếu ghi sớm | Broker tin nhầm version đang chạy | Broker tin nhầm version đã phát hành |

Một ứng dụng có thể có cả deployment và release tùy mô hình. Quan trọng là không dùng hai khái niệm thay thế tùy tiện. Backend có thể deploy vào production nhưng chưa public feature; mobile có thể release tới store nhưng tỷ lệ người dùng cập nhật còn thấp. Ghi nhận phải phản ánh câu hỏi compatibility mà nhóm muốn Broker trả lời.

## 7. Kết hợp với can-i-deploy

Một pipeline provider thường dùng can-i-deploy trước khi deploy:

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$APP_VERSION" \
  --to-environment production
```

Lệnh đánh giá candidate order-service version đang build đối với các consumer versions có liên quan trong environment production, dựa trên Pact và verification results đã được publish. Nếu compatibility gate không đạt hoặc thiếu bằng chứng theo chính sách, pipeline không nên tiếp tục deploy.

Sau khi deploy và kiểm tra vận hành thành công:

```bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$APP_VERSION" \
  --environment production
```

Hai lệnh trả lời hai thời điểm:

- **Trước:** Có thể triển khai candidate này vào environment không?
- **Sau:** Version nào đã thực sự được triển khai vào environment?

Việc ghi deployment sau thành công làm cho lần đánh giá compatibility kế tiếp có thông tin mới nhất. Nếu bỏ bước này, Broker có thể tiếp tục nghĩ version cũ vẫn là version hiện hành.

## 8. Ví dụ pipeline backend với các gate rõ ràng

Một pipeline tổng quát:

```text
APP_VERSION = immutable commit/build identity

1. Build order-service artifact(APP_VERSION)
2. Run unit/integration tests
3. Run Pact provider verification
4. Publish verification results for APP_VERSION
5. can-i-deploy(order-service, APP_VERSION, production)
6. Deploy the exact artifact(APP_VERSION)
7. Wait for rollout completion
8. Verify running image/version
9. Run smoke tests and required health checks
10. If successful:
       record-deployment(order-service, APP_VERSION, production)
    Else:
       stop; do not record APP_VERSION as successfully deployed
```

Nếu deployment cần phê duyệt thủ công, bước approval diễn ra trước hoặc trong deployment workflow theo chính sách. Việc ghi nhận Broker vẫn theo sau sự kiện deployment đã hoàn tất. Không dùng việc phê duyệt như bằng chứng version đã chạy.

### Ví dụ shell trong CI

```bash
set -euo pipefail

APP_VERSION="$GIT_COMMIT_SHA"

pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$APP_VERSION" \
  --to-environment production

deploy-order-service --version "$APP_VERSION"
wait-for-order-service --version "$APP_VERSION"
run-order-service-smoke-tests

pact-broker record-deployment \
  --pacticipant order-service \
  --version "$APP_VERSION" \
  --environment production
```

Đây là pseudocode shell minh họa; các lệnh deploy-order-service, wait-for-order-service và run-order-service-smoke-tests đại diện cho công cụ nội bộ của pipeline. set -euo pipefail khiến shell dừng khi một lệnh thất bại trong cấu hình Bash tương ứng. Runner Windows/PowerShell cần cú pháp và cơ chế kiểm tra exit code riêng. Dù dùng hệ CI nào, bước record chỉ chạy sau khi các gate triển khai đã PASS.

## 9. Ví dụ release pipeline cho mobile app

Mobile release khác backend deployment ở chỗ ứng dụng có thể được phân phối dần và nhiều version tiếp tục hoạt động:

```text
1. Build checkout-mobile M15
2. Run consumer Pact tests
3. Publish Pact as checkout-mobile M15
4. Verify relevant provider contracts / compatibility
5. Upload and submit M15 to distribution channel
6. Wait until release is actually available to intended users
7. Confirm release policy says M15 is released
8. record-release(checkout-mobile, M15, production)
9. Continue supporting M14 while policy/user population requires it
10. record-support-ended(M14) only when support truly ends
```

Với phased rollout, cần định nghĩa sự kiện release là bắt đầu rollout, đạt một tỷ lệ người dùng nhất định hay hoàn tất rollout. Pact Broker không tự biết tỷ lệ thiết bị đã cập nhật; pipeline/release management phải quyết định thời điểm record phù hợp với chính sách compatibility.

Nếu M15 được phát hành tới một nhóm beta riêng, không nên ghi như production release nếu nhóm muốn Broker chỉ bảo vệ production users. Dùng environment/release semantics phù hợp và nhất quán với cách consumer versions được chọn trong provider verification.

## 10. Deployment verification phải kiểm tra đúng artifact

Một rủi ro thường gặp là kiểm tra candidate P52 nhưng hệ thống triển khai image tag latest, rồi record P52. Khi đó Broker ghi nhận một version không khớp binary thực tế.

Pipeline cần giữ liên kết:

```text
Source commit -> Build ID -> Artifact digest
             -> Provider verification version
             -> can-i-deploy candidate version
             -> Deployment image/version
             -> record-deployment version
```

Nên xác minh version đang chạy từ deployment metadata, image digest hoặc endpoint version info. Nếu platform dùng rollout nhiều replica, xác minh tất cả replica cần thiết đã đạt version mục tiêu trước khi record deployment hoàn tất.

### Smoke test và health check có vai trò gì?

- **Readiness:** instance sẵn sàng nhận traffic.
- **Liveness:** process còn hoạt động, không bị kẹt.
- **Smoke test:** một số luồng tối thiểu của API hoạt động sau triển khai.
- **Version check:** xác nhận artifact đang chạy là candidate đã được kiểm tra.
- **Operational checks:** các điều kiện bắt buộc khác như migration, config và dependency health.

Health endpoint trả 200 không nhất thiết chứng minh contract compatibility; nó chỉ là một phần của deployment verification. Contract gate và operational gate bổ sung cho nhau.

## 11. Xử lý deployment thất bại và rollback

Nếu deploy P52 thất bại trước khi được phục vụ, không ghi P52 như deployment thành công. Nếu P52 đã được ghi nhận sau một rollout thành công rồi sau đó phát hiện lỗi và rollback về P51, deployment records phải được cập nhật để phản ánh version thực tế theo cơ chế Broker CLI/API đang dùng.

Một quy trình rollback có thể là:

1. Dừng rollout P52 và chuyển traffic về P51.
2. Xác minh các instance phục vụ traffic đang chạy P51.
3. Ghi nhận trạng thái deployment hiện tại theo workflow Broker được hỗ trợ, ví dụ record lại version P51 hoặc ghi nhận undeployment của P52 khi thích hợp.
4. Điều tra và giữ nguyên verification evidence của P52 để phục vụ phân tích; không xóa lịch sử chỉ vì rollout thất bại.
5. Chỉ thử deploy lại sau khi compatibility và operational checks được đánh giá lại.

Không giả định mọi phiên bản Pact Broker xử lý rollback/undeployment giống nhau. Hãy xác minh hành vi của CLI/API version cụ thể và kiểm tra trạng thái Broker sau khi ghi. Mục tiêu là Broker phản ánh **version thực sự đang được sử dụng**, không phải xóa dấu vết sự kiện đã xảy ra.

## 12. Rolling deployment và nhiều version cùng tồn tại

Trong rolling hoặc blue/green deployment, version cũ và mới có thể cùng phục vụ traffic trong một khoảng thời gian. Ví dụ:

```text
10:00  8 replicas chạy P51
10:02  3 replicas đã lên P52, 5 replicas vẫn P51
10:05  8 replicas chạy P52, smoke test chưa hoàn tất
10:07  smoke test PASS, rollout được đánh dấu complete
10:08  record-deployment(P52, production)
```

Không nên ghi P52 ngay khi replica đầu tiên khởi động nếu mục tiêu record là version đã hoàn tất rollout. Trong giai đoạn coexistence, cần bảo đảm P52 tương thích với consumer versions đang hoạt động và provider P51/P52 có thể cùng nhận request. Nếu topology cần theo dõi đồng thời nhiều version, phải thiết kế deployment tracking và rollout gate phù hợp khả năng Broker cùng platform.

Tương tự, nếu rollback xảy ra trong lúc rollout, không để record cuối cùng mô tả một trạng thái chưa từng ổn định. Hãy xác định rõ thời điểm rollout được coi là thành công theo chính sách vận hành.

## 13. Ghi nhận deployment cho consumer và provider

Deployment/release records áp dụng cho **mọi Pacticipant có vòng đời cần được theo dõi**, không chỉ provider. Ví dụ:

- checkout-web được deploy vào production: record deployment cho consumer.
- order-service được deploy vào production: record deployment cho provider.
- checkout-mobile được phát hành tới người dùng: record release cho consumer.

Khi provider verification chạy với selector deployed/released, các consumer records giúp Broker chọn Pact đại diện cho phiên bản consumer đang dùng. Khi consumer được deploy/release, cập nhật records của consumer cũng quan trọng không kém provider.

Không ghi nhận consumer deployment khi chỉ provider deploy xong. Mỗi pipeline sở hữu sự kiện vòng đời của participant tương ứng và phải dùng đúng version đã publish Pact.

## 14. Quan hệ với provider verification selectors

Provider verification có thể chọn Pact theo các consumer versions được Broker ghi nhận là deployed hoặc released, tùy selector và phiên bản công cụ hỗ trợ:

```json
{
  "consumerVersionSelectors": [
    { "deployedOrReleased": true }
  ]
}
```

Đây là ví dụ biểu diễn selector ở mức ý nghĩa. Khi consumer CI ghi nhận release/deployment chính xác, provider CI có thể lấy Pact của các consumer versions đang có hiệu lực. Nếu record bị thiếu, provider verification có nguy cơ bỏ sót consumer thực sự đang dùng.

Có thể bổ sung selector cho main branch để kiểm tra nhu cầu sắp tới, nhưng mainBranch không thay thế dữ liệu deployed/released. Hai nhóm phục vụ mục tiêu khác nhau:

- Deployed/released: bảo vệ các phiên bản đang được sử dụng/còn hỗ trợ.
- Main branch: phát hiện sớm contract mới trên nhánh phát triển.

Sau khi deploy provider thành công và ghi deployment, lần provider verification sau có thể sử dụng dữ liệu môi trường mới khi lựa chọn Pact và đánh giá compatibility.

## 15. Lỗi thường gặp khi ghi nhận vòng đời

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Broker vẫn chọn consumer version cũ | Consumer deploy mới nhưng pipeline không record deployment | Ghi nhận sau deployment thành công và kiểm tra participant/version |
| Provider verification bỏ sót mobile cũ | Không record release hoặc kết thúc hỗ trợ sai thời điểm | Rà soát release lifecycle và support policy |
| can-i-deploy báo thiếu evidence | Provider result chưa publish hoặc version không khớp | Kiểm tra provider version và verification result trên Broker |
| Broker ghi version mới nhưng app thực tế vẫn chạy version cũ | Record được gọi trước deploy/health check hoặc rollout chưa xong | Chuyển record xuống sau deployment verification |
| Record đúng tên nhưng không tìm được Pact | Pacticipant/version khác nhau giữa publish và deploy | Dùng cùng định danh application version xuyên suốt |
| CI xanh nhưng record thất bại | Token thiếu quyền, Broker URL sai hoặc CLI lỗi | Xử lý record failure như bước bắt buộc cần retry/điều tra |
| Release M15 làm M14 biến mất khỏi selection | Ghi support-ended cho M14 quá sớm | Chỉ kết thúc hỗ trợ khi chính sách thực sự chấm dứt |
| Rollback nhưng Broker vẫn ghi P52 | Chưa cập nhật lifecycle sau rollback | Ghi lại trạng thái version thực tế theo Broker workflow |
| Staging release bị xem như production | Dùng nhầm environment | Chuẩn hóa environment names và tham số pipeline |
| Record cùng version nhưng binary khác | Reuse version/tag hoặc build lại | Dùng immutable version/artifact digest |

## 16. Bảo mật và độ tin cậy của bước record

Record deployment/release là một phần của bằng chứng compatibility. Nếu pipeline có thể ghi sai version hoặc bất kỳ ai cũng có thể cập nhật metadata, kết quả can-i-deploy sẽ giảm độ tin cậy.

Thực hành nên áp dụng:

- Dùng service account/token riêng cho CI, cấp quyền tối thiểu cần thiết.
- Lưu secret trong CI secret store; không in token ra log.
- Chỉ deployment workflow được phép ghi production deployment.
- Chỉ release workflow có thẩm quyền ghi release và support-ended.
- Ghi log participant, version, environment và build URL để truy vết, không ghi credential.
- Khi record thất bại sau khi deploy thành công, phát cảnh báo và retry có kiểm soát; không âm thầm bỏ qua.
- Có thể làm bước record có khả năng retry an toàn với cùng participant/version/environment theo semantics CLI/API, nhưng phải xác nhận hành vi idempotency của phiên bản Broker đang dùng.

Nếu deployment thành công mà record Broker thất bại, trạng thái runtime và metadata đã lệch nhau. Pipeline nên đánh dấu trạng thái “deployed, record pending/failed”, cảnh báo vận hành và hoàn tất record bằng một quy trình có kiểm soát. Không chạy lại deployment chỉ để sửa metadata nếu artifact đã được triển khai đúng.

## 17. Spring Cloud Contract trong quy trình deployment

Spring Cloud Contract thường sinh provider tests và stub artifacts từ contract DSL, sau đó build pipeline chạy generated tests và publish artifacts. Nó không dùng Pact Broker lifecycle commands như một phần bắt buộc của SCC.

Nếu tổ chức sử dụng SCC, có thể áp dụng cùng nguyên tắc vận hành:

1. Sinh và chạy generated provider tests.
2. Publish stub artifact có version bất biến.
3. Kiểm tra consumer compatibility theo quy trình artifact/version hoặc gate nội bộ.
4. Deploy đúng provider artifact đã được kiểm tra.
5. Sau khi deployment verification thành công, cập nhật deployment inventory hoặc metadata tương ứng.

Nếu hệ thống dùng Pact Broker cho một số dịch vụ, record-deployment/record-release là cơ chế lifecycle của Broker cho các Pacticipants đó. Không publish SCC stub JAR như thể nó là Pact và không giả định SCC tự tạo deployment records trong Pact Broker.

## 18. Checklist trước khi kết thúc pipeline

- [ ] Pacticipant name khớp với tên đã publish Pact.
- [ ] Application version xác định duy nhất artifact đã build.
- [ ] Provider verification result đã publish dưới đúng provider version.
- [ ] can-i-deploy được gọi trước deploy với đúng candidate version và environment đích.
- [ ] Deployment dùng chính artifact/version đã qua các gate.
- [ ] Rollout hoàn tất theo tiêu chí vận hành.
- [ ] Health/readiness và smoke tests bắt buộc đã PASS.
- [ ] Version đang chạy được xác minh từ deployment metadata/image digest.
- [ ] record-deployment chỉ chạy sau khi deployment verification thành công.
- [ ] record-release chỉ chạy sau khi release event thực sự hoàn tất theo chính sách.
- [ ] Consumer và provider đều được record trong pipeline sở hữu lifecycle của chúng.
- [ ] Mobile/desktop/SDK versions cũ vẫn được hỗ trợ không bị kết thúc hỗ trợ quá sớm.
- [ ] Rollback/undeployment có quy trình cập nhật Broker records.
- [ ] Token được quản lý bằng secret store và không xuất hiện trong log.
- [ ] Record failure được cảnh báo và xử lý; không âm thầm bỏ qua.
- [ ] Có khả năng truy vết từ participant/version/environment tới build và deployment.

**Ghi nhớ:** can-i-deploy đánh giá khả năng tương thích **trước** khi triển khai; record-deployment ghi nhận version đã được triển khai **sau** khi rollout và deployment verification thành công; record-release ghi nhận version đã thực sự được phát hành tới người dùng. Giữ đúng thứ tự và cùng một application version bất biến giữa Pact, verification result, artifact và lifecycle record giúp Pact Broker phản ánh chính xác hệ thống đang chạy, từ đó hỗ trợ provider verification và các quyết định CI/CD tiếp theo.
