# Đặt can-i-deploy trước bước triển khai thực tế

## 1. Vì sao cần một cổng tương thích ngay trước deployment?

Trong hệ thống Java/Spring có nhiều dịch vụ phát hành độc lập, một build có thể vượt qua unit test, integration test và contract test nhưng vẫn không an toàn khi đưa vào production. Lý do là những test đó thường chạy với một tập phiên bản được chuẩn bị cho test; production có thể đang chạy các phiên bản consumer/provider khác.

Pact và Pact Broker cung cấp một cách kiểm tra câu hỏi này trước khi triển khai: **phiên bản ứng dụng cụ thể đang chuẩn bị phát hành có tương thích với các phiên bản liên quan hiện đang được ghi nhận trong môi trường đích hay không?** Công cụ dòng lệnh thực hiện truy vấn đó là `can-i-deploy`.

`can-i-deploy` là một **release gate dựa trên bằng chứng contract testing**. Nó truy vấn dữ liệu Pact Broker về:

- Consumer/provider participant nào đang được triển khai hoặc phát hành trong môi trường đích.
- Phiên bản ứng dụng nào đang chuẩn bị deploy.
- Pact content nào liên kết với các consumer versions liên quan.
- Provider verification result nào đã được publish cho các cặp version/contract cần xét.

Nó không chạy unit test, không tự khởi động provider, không triển khai ứng dụng và cũng không tự ghi nhận deployment. Pipeline phải tổ chức đúng các bước publish Pact, provider verification, kiểm tra tương thích, deploy artifact và record deployment.

Trong bài học thuộc chương **CI/CD**, ta sử dụng:

- `checkout-consumer`: ứng dụng Spring Boot gọi API sản phẩm.
- `product-provider`: ứng dụng Spring Boot cung cấp API sản phẩm.
- Pact để tạo và xác minh interaction.
- Pact Broker để lưu version, contract, verification và trạng thái môi trường.
- CI/CD để đặt `can-i-deploy` ngay trước thao tác deployment thực tế.

Sau bài này, bạn có thể thiết kế release gate cho cả consumer và provider, chọn đúng application version/environment, xử lý trạng thái tương thích hoặc thiếu bằng chứng, ngăn pipeline triển khai artifact khác với artifact đã kiểm tra và cập nhật trạng thái Broker sau deployment/rollback.

## 2. Phân biệt các bước trong vòng đời release

Một quy trình contract testing có các hành động riêng:

| Bước | Ai thực hiện? | Kết quả |
|---|---|---|
| Consumer Pact test | Consumer pipeline | Pact file mô tả interaction mà consumer cần |
| Publish Pact | Consumer pipeline | Broker biết consumer version sử dụng Pact content nào |
| Provider verification | Provider pipeline | Bằng chứng provider version đáp ứng Pact đã chọn |
| Publish verification result | Provider pipeline/Pact JVM | Broker lưu kết quả PASS/FAIL gắn với provider version và Pact |
| `can-i-deploy` | Release pipeline | Quyết định dựa trên các version và verification liên quan trong environment |
| Deploy | Deployment system | Artifact được đưa vào môi trường |
| Record deployment | Release/deployment pipeline | Broker được cập nhật version thực tế đang chạy |

Điểm cần nhớ: **publish Pact không phải publish verification; verification PASS không phải deployment; can-i-deploy PASS không tự deploy; deploy thành công chưa tự động cập nhật Broker nếu pipeline không record deployment.**

```mermaid
flowchart TD
    A[Consumer build] --> B[Consumer Pact tests]
    B --> C[Publish Pact + consumer version]
    C --> D[Pact Broker]
    E[Provider build] --> F[Provider verification]
    D --> F
    F --> G[Publish verification + provider version]
    G --> D
    D --> H[can-i-deploy for exact version and environment]
    H --> I{Compatible evidence?}
    I -->|Yes| J[Deploy exact tested artifact]
    I -->|No / Unknown| K[Stop release and investigate]
    J --> L[Record deployment in Broker]
    L --> D
```

## 3. Dữ liệu cần có trước khi gọi can-i-deploy

### 3.1. Application version phải bất biến

Mỗi build cần có định danh duy nhất, ví dụ Git commit SHA, build ID hoặc version gắn với artifact digest. Không dùng tên branch như `main` hay nhãn thay đổi như `latest` làm application version.

Ví dụ:

| Participant | Version minh họa | Ý nghĩa |
|---|---|---|
| `checkout-consumer` | `c-7f21a9` | Build consumer tạo từ một commit cụ thể |
| `product-provider` | `p-4b10d2` | Build provider đã được kiểm thử |

Nếu cùng một version được dùng cho hai artifact khác nhau, Broker và người vận hành không thể biết bằng chứng đang nói về build nào. Một version phải ánh xạ ổn định tới artifact sẽ deploy.

### 3.2. Consumer phải publish Pact

Consumer pipeline chạy Pact test và publish file được tạo cùng version/branch. Ví dụ lệnh minh họa với Pact Broker CLI trong shell POSIX:

```bash
pact-broker publish ./target/pacts \
  --consumer-app-version "$GIT_COMMIT_SHA" \
  --branch "$GIT_BRANCH"
```

Đường dẫn `./target/pacts` phụ thuộc cấu hình Maven/Gradle; dự án Gradle có thể dùng thư mục output khác. Tên biến version/branch phải được lấy từ commit/build đang tạo artifact. Credential và Broker URL được cấu hình qua secret/environment theo cách CLI hỗ trợ, không viết trực tiếp vào lệnh hoặc commit vào Git.

Publish thành công giúp Broker liên kết consumer version với Pact content. Nếu Pact không được publish hoặc participant/version không thống nhất với provider verification, release gate có thể thiếu dữ liệu.

### 3.3. Provider phải verify và publish result

Provider pipeline cần tải đúng Pact theo consumer version selectors, chạy verification trên provider implementation đang build và publish kết quả với provider version chính xác.

Ví dụ cấu hình khái niệm:

```text
Provider participant: product-provider
Provider version: p-4b10d2
Branch: main
Pacts selected:
  - Pact của consumer versions đang deployed/released
  - Pact mới nhất trên main theo policy
Verification:
  - product-provider@p-4b10d2 verifies selected Pact content
Publish:
  - Kết quả gắn với provider version p-4b10d2
```

Nếu test chỉ PASS trong terminal nhưng không publish verification result lên Broker, `can-i-deploy` không thể dựa vào kết quả chưa được lưu. Cần xem log provider verification và xác nhận đúng version được publish.

### 3.4. Environment phải được ghi nhận

Broker cần biết phiên bản consumer/provider nào đang deployed hoặc released tại environment đích. Ví dụ `production` có thể đang chạy:

| Participant | Version đang được ghi nhận |
|---|---|
| `checkout-consumer` | `c-55a012` |
| `product-provider` | `p-912d44` |

Sau khi deployment thành công, pipeline cần record version mới. Nếu không, lần kiểm tra kế tiếp có thể đánh giá dựa trên trạng thái cũ hoặc thiếu thông tin.

Tên environment phải nhất quán giữa các pipeline, ví dụ `production` không bị gọi thành `prod` ở consumer pipeline và `live` ở provider pipeline. Tên không khớp có thể khiến Broker không đối chiếu đúng tập version.

## 4. can-i-deploy hỏi khác nhau khi deploy consumer và provider

### 4.1. Trước khi deploy consumer

Khi chuẩn bị deploy `checkout-consumer@c-7f21a9` vào production, câu hỏi là:

**Consumer version này có tương thích với các provider versions đang được ghi nhận tại production không?**

Pact Broker cần biết Pact của c-7f21a9 và provider versions deployed ở production, cùng verification evidence tương ứng.

Lệnh minh họa:

```bash
pact-broker can-i-deploy \
  --pacticipant "checkout-consumer" \
  --version "$CONSUMER_VERSION" \
  --to-environment "production"
```

Nếu production hiện có `product-provider@p-912d44`, Broker cần bằng chứng rằng provider version đó đáp ứng Pact content mà consumer version mới yêu cầu.

### 4.2. Trước khi deploy provider

Khi chuẩn bị deploy `product-provider@p-4b10d2` vào production, câu hỏi là:

**Provider version mới có tương thích với các consumer versions đang được ghi nhận tại production không?**

Lệnh minh họa:

```bash
pact-broker can-i-deploy \
  --pacticipant "product-provider" \
  --version "$PROVIDER_VERSION" \
  --to-environment "production"
```

Broker cần bằng chứng provider version mới đáp ứng các Pact của consumer versions còn liên quan ở production. Nếu chỉ verify Pact mới nhất trên branch main mà bỏ sót một mobile version đã release, provider có thể vượt test nhưng vẫn phá vỡ ứng dụng cũ.

### 4.3. Cùng một lệnh, khác participant

| Deployment đang chuẩn bị | `--pacticipant` | `--version` | Tập phiên bản cần đối chiếu |
|---|---|---|---|
| Deploy checkout consumer | `checkout-consumer` | Consumer build sắp deploy | Provider versions đang ở environment |
| Deploy product provider | `product-provider` | Provider build sắp deploy | Consumer versions đang ở environment |

Đừng gọi gate cho branch hoặc version khác với artifact sẽ deploy. Đừng kiểm tra consumer nhưng lại triển khai provider, hoặc ngược lại, rồi coi kết quả là bằng chứng chung cho cả release.

## 5. Đặt gate ở đúng vị trí trong pipeline

`can-i-deploy` phải chạy **sau khi đã có versioned Pact/verification evidence cần thiết và ngay trước thao tác deploy**. Nếu gọi quá sớm, các job verify có thể chưa publish kết quả. Nếu gọi trước khi build artifact cuối cùng được xác định, có thể kiểm tra một version rồi deploy một version khác.

Một pipeline consumer tham khảo:

```text
1. Checkout commit
2. Build checkout-consumer
3. Unit / integration tests
4. Consumer Pact tests
5. Publish Pact với consumer version
6. Build/publish immutable artifact
7. can-i-deploy checkout-consumer@version -> production
8. Nếu gate chấp nhận: deploy đúng artifact ở bước 6
9. Nếu deploy thành công: record-deployment
10. Smoke test và theo dõi
```

Pipeline provider tương tự nhưng có bước provider verification:

```text
1. Checkout commit
2. Build product-provider
3. Unit / integration tests
4. Fetch/select consumer Pacts từ Broker
5. Provider verification trên ứng dụng Spring đang build
6. Publish verification result với provider version
7. Build/publish immutable artifact
8. can-i-deploy product-provider@version -> production
9. Nếu gate chấp nhận: deploy đúng artifact
10. Nếu deploy thành công: record-deployment
11. Smoke test và theo dõi
```

Nếu build artifact và verification chạy song song, cần bảo đảm cả hai dùng cùng commit và cấu hình. Một cách an toàn là tạo một version bất biến từ commit, build artifact một lần, chạy tests trên artifact đó (hoặc trên cùng source/build identity), rồi triển khai chính artifact digest đã kiểm tra.

## 6. Ví dụ release gate trong shell CI

Ví dụ dưới đây minh họa logic trong job CI của consumer. Đây là đoạn cấu hình tham khảo, không phải lệnh đã được chạy:

```bash
set -euo pipefail

: "${CONSUMER_VERSION:?CONSUMER_VERSION is required}"
: "${DEPLOY_ENVIRONMENT:?DEPLOY_ENVIRONMENT is required}"

echo "Checking compatibility for checkout-consumer ${CONSUMER_VERSION}"

pact-broker can-i-deploy \
  --pacticipant "checkout-consumer" \
  --version "$CONSUMER_VERSION" \
  --to-environment "$DEPLOY_ENVIRONMENT"

echo "Compatibility gate passed; deploying the previously built artifact"
./deploy-consumer.sh "$CONSUMER_VERSION"

pact-broker record-deployment \
  --pacticipant "checkout-consumer" \
  --version "$CONSUMER_VERSION" \
  --environment "$DEPLOY_ENVIRONMENT"
```

`set -e` khiến shell dừng khi lệnh gate thất bại; vì vậy deployment không chạy nếu Broker trả kết quả không chấp nhận được hoặc truy vấn lỗi. Trong một pipeline thực tế, deployment action có thể dùng image digest thay vì chỉ version string; cần giữ ánh xạ giữa version được Broker kiểm tra và artifact được deploy.

Lệnh deploy ở ví dụ chỉ là placeholder cho hệ thống triển khai của nhóm. Không đưa secret Broker vào script được commit; dùng secret store/credential binding của CI. Nếu pipeline dùng PowerShell, cú pháp biến, kiểm tra lỗi và dừng job phải được viết theo PowerShell thay vì copy nguyên shell POSIX.

### Tách gate và deployment thành các job

Với pipeline có nhiều job, cần truyền version/artifact identity giữa các job. Job gate phải kiểm tra đúng version mà job deploy nhận. Job deploy chỉ chạy khi gate thành công và không được tự tính lại một version khác từ branch mới nhất.

| Job | Input | Output | Điều kiện chạy |
|---|---|---|---|
| Build | Commit SHA | Artifact + digest + application version | Commit được chọn |
| Consumer/Provider tests | Cùng version | Test results, Pact/verification | Build hoàn tất |
| Publish evidence | Cùng version | Broker records | Test phù hợp PASS |
| Compatibility gate | Participant, version, environment | Gate result | Evidence đã publish |
| Deploy | Cùng artifact digest | Deployment result | Gate chấp nhận |
| Record deployment | Participant, version, environment | Broker deployment record | Deploy thành công |

## 7. Hiểu PASS, FAIL và thiếu bằng chứng

Kết quả gate có thể được diễn giải theo ba trạng thái vận hành:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **Compatible / PASS** | Broker có đủ bằng chứng tương thích cho các phiên bản liên quan được hỏi | Có thể tiếp tục theo release policy |
| **Incompatible / FAIL** | Có verification result cho thấy một quan hệ contract không tương thích | Chặn deploy, điều tra thay đổi và phối hợp consumer/provider |
| **Unknown / thiếu bằng chứng** | Broker không có đủ Pact, verification hoặc deployment metadata để kết luận | Chặn hoặc chờ bổ sung bằng chứng; không tự coi là PASS |

Tên hiển thị cụ thể và exit code phụ thuộc phiên bản Pact Broker CLI/Broker, nhưng nguyên tắc pipeline nên là **fail closed**: chỉ tiếp tục khi lệnh trả kết quả chấp nhận được theo policy; lỗi kết nối, thiếu credential, thiếu version hoặc thiếu evidence không được diễn giải thành thành công.

### Ví dụ: provider verification chưa publish

Provider p-4b10d2 chạy test local và thấy PASS với Contract A. Tuy nhiên job publish result bị lỗi authentication. Khi consumer pipeline gọi `can-i-deploy`, Broker vẫn không biết p-4b10d2 đã verify A. Gate có thể báo thiếu bằng chứng.

Cách xử lý:

1. Kiểm tra log publish verification, Broker URL và credential.
2. Xác nhận provider participant/version khớp với version được hỏi.
3. Publish kết quả verification thực sự của build p-4b10d2.
4. Chạy lại gate cho đúng participant/version/environment.

Không sửa dữ liệu Broker bằng cách tự tạo PASS hoặc bỏ qua gate.

### Ví dụ: Pact mới chưa được provider xác minh

Consumer c-7f21a9 thêm field `unitPrice` vào Contract B. Provider production p-912d44 chỉ có verification PASS cho Contract A. Việc p-912d44 đã PASS A không chứng minh nó đáp ứng B. Nếu chưa có verification B, gate có thể trả trạng thái chưa đủ bằng chứng; provider team cần verify B và publish result trước khi consumer deploy.

## 8. Record deployment: cập nhật Broker sau khi deploy thật

`can-i-deploy` là phép hỏi trước deploy. Sau khi hệ thống triển khai thành công, pipeline cần ghi nhận version vừa được đưa vào môi trường:

```bash
pact-broker record-deployment \
  --pacticipant "checkout-consumer" \
  --version "$CONSUMER_VERSION" \
  --environment "production"
```

Provider cũng ghi nhận deployment của chính participant đó sau khi triển khai thành công. Tên environment phải trùng với tên dùng trong gate.

**Chỉ record sau khi deployment đã thực sự thành công theo tiêu chí của hệ thống.** Nếu record trước rồi deployment thất bại, Broker có thể phản ánh sai trạng thái production. Nếu deploy thành công nhưng quên record, lần gate tiếp theo có thể đối chiếu với version cũ.

### Record deployment khác publish release

Trong Pact Broker, deployment và release là hai khái niệm metadata có mục đích khác nhau. Deployment thường ghi nhận version đang được triển khai vào một environment; release có thể được dùng để ghi nhận version đã phát hành theo vòng đời phù hợp, ví dụ một ứng dụng mobile đã được phát hành cho người dùng. Dùng lệnh/metadata phù hợp với cách tổ chức quản lý consumer versions.

Với mobile app, không có một server deployment cho mỗi version. Nhóm có thể cần record release để Broker hiểu version nào đã được phát hành và vẫn cần được hỗ trợ. Không ghi nhận một mobile version như đã biến mất chỉ vì backend vừa deploy.

## 9. Rolling deployment, canary và thứ tự release

Một environment có thể tạm thời chứa nhiều versions cùng lúc. Ví dụ khi provider đang rollout:

```text
Production before rollout:
  product-provider@p-100

During rolling deployment:
  product-provider@p-100  (some instances)
  product-provider@p-200  (new instances)

After rollout:
  product-provider@p-200
```

Trong giai đoạn rolling, consumer có thể gửi request đến cả version cũ và mới. Provider mới phải tương thích với consumer versions đang hoạt động; đồng thời consumer hiện tại có thể vẫn gửi traffic đến provider instance cũ. Với canary, một version mới chỉ nhận một phần traffic nhưng vẫn là version đang được sử dụng.

### Expand–migrate–contract

Khi thay đổi contract có khả năng phá vỡ:

1. Expand provider để hỗ trợ đồng thời hành vi cũ và mới.
2. Chạy provider verification với Pact của consumer cũ và mới.
3. Đặt `can-i-deploy` trước khi triển khai provider mở rộng.
4. Deploy provider và record version thực tế.
5. Migrate consumer từng bước, mỗi version có Pact riêng và gate riêng.
6. Chỉ contract/xóa API cũ khi không còn consumer deployed/released phụ thuộc.

Gate giúp kiểm tra tương thích theo dữ liệu Broker, nhưng không tự điều phối toàn bộ rollout. Pipeline vẫn cần chiến lược traffic, health checks, rollback và cập nhật deployment records đúng thời điểm.

## 10. Tránh race condition giữa gate và deploy

Một gate PASS phản ánh dữ liệu Broker tại thời điểm truy vấn. Nếu một pipeline khác thay đổi version đang chạy ở production ngay sau đó, tập phiên bản thực tế có thể khác khi deployment bắt đầu.

Ví dụ:

1. Pipeline A kiểm tra consumer c-200 với provider p-100 và nhận PASS.
2. Pipeline B deploy provider p-200, rồi record production.
3. Pipeline A tiếp tục deploy c-200 trong khi p-200 chưa được verify với Pact của c-200.

Gate của A đã được chạy trước khi trạng thái môi trường thay đổi. Để giảm rủi ro:

- Chạy gate sát thời điểm deploy, sau khi các verification cần thiết đã publish.
- Serialize các deployment có thể ảnh hưởng cùng provider/consumer environment hoặc dùng cơ chế lock/release coordination.
- Re-check gate nếu có thay đổi version liên quan giữa gate và deploy.
- Record deployment ngay sau khi rollout hoàn tất theo trạng thái thực tế.
- Trong rolling/canary, cập nhật trạng thái theo từng giai đoạn nếu release process cần kiểm soát nhiều versions đồng thời.

Không coi một kết quả PASS cũ là giấy phép vô thời hạn. Càng có nhiều pipeline độc lập triển khai vào cùng environment, việc phối hợp gate và deployment state càng quan trọng.

## 11. Rollback cũng cần cập nhật deployment metadata

Giả sử consumer c-200 đã deploy nhưng phát hiện lỗi runtime, nhóm rollback về c-100. Khi rollback thành công:

1. Xác nhận traffic thực sự quay lại c-100.
2. Cập nhật Broker để phản ánh version đang deployed sau rollback theo quy trình record deployment của nhóm.
3. Chạy gate cho lần deploy tiếp theo dựa trên trạng thái thực tế mới.
4. Giữ lịch sử version/verification để truy vết vì sao rollback xảy ra.

Không để Broker tiếp tục ghi c-200 là version đang chạy nếu production đã quay về c-100. Dữ liệu sai làm các quyết định `can-i-deploy` sau đó không còn đáng tin cậy.

## 12. Các lỗi thường gặp khi đặt can-i-deploy

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Gate PASS nhưng ứng dụng deploy lại dùng build khác | Version không gắn với artifact digest; job deploy build lại từ branch | Deploy đúng artifact đã kiểm tra, truyền digest/version giữa jobs |
| Gate báo thiếu bằng chứng | Pact chưa publish, provider result chưa publish hoặc version sai | Kiểm tra consumer/provider version và publish records |
| Gate kiểm tra sai tập consumer | Provider selectors chỉ lấy latest main, bỏ deployed/released consumers | Bổ sung selector và cập nhật release/deployment metadata |
| Consumer pipeline dùng sai environment | Tên environment khác nhau giữa các job | Chuẩn hóa tên environment và kiểm tra cấu hình |
| Gate thất bại vì Broker không truy cập được | URL, credential, network hoặc TLS | Xử lý lỗi kết nối; không bỏ qua gate |
| Gate xanh nhưng provider mới làm hỏng consumer cũ | Verification không bao phủ Pact của consumer cũ hoặc deployment records sai | Verify toàn bộ consumer versions còn được hỗ trợ |
| Lần gate sau đối chiếu version cũ | Deployment thành công nhưng chưa record | Record đúng version/environment sau deploy |
| Rollback xong nhưng Broker vẫn ghi version mới | Không cập nhật deployment metadata | Ghi nhận version thực tế sau rollback |
| Hai pipeline deploy đồng thời | Race condition giữa gate và thay đổi environment | Serialize/lock hoặc chạy lại gate khi state thay đổi |
| Mobile app cũ bị bỏ sót | Chỉ record server deployment, không record release mobile | Quản lý released versions và thời hạn hỗ trợ |

Khi gate thất bại, phân biệt lỗi **incompatible** với lỗi **không truy cập/không đủ dữ liệu**. Một verification FAIL là bằng chứng về mismatch; một timeout Broker là không có kết luận. Cả hai đều có thể chặn deployment, nhưng cách xử lý khác nhau.

## 13. Bảo mật và độ tin cậy của release gate

Pact Broker là nguồn dữ liệu quan trọng cho quyết định release. Pipeline nên:

- Dùng credential riêng cho CI, chỉ có quyền publish/read cần thiết.
- Không ghi username/password/token Broker vào log.
- Dùng TLS và URL Broker ổn định theo môi trường.
- Bảo vệ branch/release pipeline để người không có quyền không thể giả mạo version hoặc deployment records.
- Gắn version với commit/artifact bất biến, lưu lại artifact digest.
- Giữ audit trail của publish, verification, deployment và rollback.
- Không cho phép job bỏ qua lỗi gate bằng cách ép exit code thành thành công.

Một release gate chỉ đáng tin nếu dữ liệu nguồn đáng tin. Nếu bất kỳ pipeline nào cũng có thể ghi một provider version giả hoặc record deployment không đúng thực tế, kết quả Broker sẽ mất ý nghĩa.

## 14. Bài thực hành: đặt gate cho consumer và provider

Giả sử Broker có:

| Participant | Version | Trạng thái ở production |
|---|---|---|
| `checkout-consumer` | `c-100` | Deployed |
| `product-provider` | `p-100` | Deployed |

Consumer build mới `c-200` publish Pact B. Provider build `p-200` verify Pact A và B. Hãy thực hiện trên môi trường test:

1. Chạy consumer Pact tests và publish Pact B cùng consumer version bất biến `c-200`.
2. Chạy provider verification cho `p-200` với Pact của consumer versions liên quan; publish kết quả cùng provider version.
3. Gọi `can-i-deploy` cho `product-provider@p-200` tới environment test. Kiểm tra nó có tương thích với consumer versions đang ở đó không.
4. Nếu gate chấp nhận, deploy đúng artifact p-200 rồi record deployment.
5. Gọi `can-i-deploy` cho `checkout-consumer@c-200` tới cùng environment. Xác nhận Broker biết provider p-200 đang được triển khai và có verification phù hợp với Pact B.
6. Nếu gate chấp nhận, deploy đúng artifact c-200 rồi record deployment.
7. Thử bỏ qua bước publish verification trong một nhánh thử nghiệm để quan sát trạng thái thiếu bằng chứng; không ép PASS.
8. Thử mô phỏng rollback về version trước và cập nhật deployment record để phản ánh trạng thái thực tế.

### Bảng ghi nhận kết quả

| Candidate | Gate target | Kết quả mong đợi | Kết quả thực tế |
|---|---|---|---|
| `product-provider@p-200` | Test environment | Có đủ verification cho consumer versions liên quan | Ghi PASS/FAIL/UNKNOWN |
| `checkout-consumer@c-200` | Test environment | Có đủ verification với provider versions liên quan | Ghi PASS/FAIL/UNKNOWN |
| `product-provider@p-200` | Production | Chỉ qua nếu tương thích với consumer đang deployed/released | Ghi PASS/FAIL/UNKNOWN |
| `checkout-consumer@c-200` | Production | Chỉ qua nếu tương thích với provider đang deployed | Ghi PASS/FAIL/UNKNOWN |

Không ghi PASS chỉ vì lệnh publish hoặc deploy trả thành công. Gate result, deployment result và record-deployment là ba sự kiện khác nhau.

## 15. Checklist trước bước triển khai thực tế

- [ ] Consumer Pact đã được publish với version bất biến.
- [ ] Provider verification đã chạy với đúng Pact và provider build.
- [ ] Verification result đã được publish lên Broker.
- [ ] Participant names nhất quán giữa consumer, provider và CLI.
- [ ] Application version trong gate khớp chính xác artifact chuẩn bị deploy.
- [ ] Environment name khớp với dữ liệu deployment/release đã ghi nhận.
- [ ] Gate được gọi sát thời điểm deploy, sau các job publish evidence.
- [ ] Pipeline dừng khi incompatible, unknown, timeout hoặc lỗi xác thực Broker.
- [ ] Deployment sử dụng đúng artifact digest đã kiểm tra.
- [ ] Chỉ record deployment sau khi deployment thành công.
- [ ] Rollback cập nhật trạng thái Broker theo version thực tế.
- [ ] Có xử lý race condition khi nhiều pipeline cùng triển khai vào environment.

## 16. Tự đánh giá

Bạn đã nắm được chủ đề khi có thể giải thích:

1. Vì sao `can-i-deploy` phải chạy sau khi Pact và provider verification đã được publish?
2. Khi deploy consumer, Broker cần đối chiếu với những provider versions nào?
3. Khi deploy provider, Broker cần bảo vệ những consumer versions nào?
4. Vì sao application version phải bất biến và gắn với artifact sẽ deploy?
5. Vì sao gate PASS không tự triển khai ứng dụng và vì sao cần record deployment sau đó?
6. Phải xử lý thế nào khi Broker trả thiếu bằng chứng hoặc không truy cập được?
7. Vì sao gate cần chạy sát deployment và có thể phải chạy lại khi environment thay đổi?

**Điểm cốt lõi:** `can-i-deploy` đặt một câu hỏi tương thích có ngữ cảnh version và environment ngay trước deployment. Để câu trả lời đáng tin, consumer phải publish Pact, provider phải publish verification, Broker phải biết những version đang deployed/released, và pipeline phải triển khai đúng artifact đã kiểm tra rồi record trạng thái thật. Khi các bước này được nối chặt, CI/CD có thể chặn thay đổi phá vỡ tích hợp trước khi chúng đi vào môi trường đang phục vụ người dùng.
