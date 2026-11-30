# Dựng một lần và dùng cùng artifact qua các môi trường

## Mục tiêu bài học

Một pipeline thiếu kiểm soát thường build riêng cho development, UAT và production. Mỗi lần build có thể dùng dependency, timestamp, compiler hoặc source revision khác nhau. Dù version hiển thị giống nhau, byte triển khai có thể khác nhau. Khi xảy ra sự cố, đội vận hành khó chứng minh binary nào đã được kiểm thử và binary nào đang chạy production.

Nguyên tắc **Build Once, Promote Many** giải quyết vấn đề này: pipeline tạo một artifact từ source revision đã xác định, kiểm thử và đóng dấu digest; sau đó đưa chính artifact đó qua các cổng kiểm soát của development, UAT/staging và production. Mỗi môi trường tải cùng artifact đã được xác minh. Thông tin môi trường như database URL, endpoint, feature flag và secret được cấp lúc deploy/runtime qua cấu hình riêng, không nhúng vào binary bằng cách build lại.

Nexus Repository đóng vai trò lưu trữ, phân phối và kiểm soát vòng đời artifact. Hosted repository có thể đại diện cho từng giai đoạn; group repository cung cấp endpoint đọc theo môi trường; tag và staging REST API kết nối một build với chuỗi promotion. Tính năng Staging/Build Promotion đầy đủ là quyền lợi Nexus Repository Pro theo entitlement; xác minh edition/license thực tế trước khi phụ thuộc vào nó. (Sonatype: https://help.sonatype.com/en/staging.html)

Sau bài học, bạn có thể:

- Giải thích Build Once, Promote Many và lý do không build lại ở mỗi môi trường.
- Thiết kế hosted/group repository theo lifecycle development → UAT → production.
- Tách build artifact, environment configuration, secret và deployment package.
- Tạo build ID/tag và manifest gắn artifact với commit, pipeline, digest, SBOM và provenance.
- Tổ chức test gate, security gate, approval và promotion policy.
- Dùng Nexus Staging/Build Promotion REST workflow khi entitlement hỗ trợ.
- Dùng Nexus Repository Maven Plugin cho Maven staging nếu phù hợp.
- Xây fallback promotion qua upload/copy có xác minh khi không dùng Staging.
- Pin Docker image theo digest và hiểu giới hạn Docker staging move.
- Đảm bảo artifact production có cùng digest với bản đã qua UAT.
- Xử lý rollback, failed promotion, cleanup, audit và credential CI.

> **Phạm vi:** Nexus Repository 3.x, CI/CD và artifact Maven, npm, Docker, PyPI/Raw cùng các package format được hỗ trợ. Nexus Staging/Build Promotion là tính năng theo entitlement Nexus Repository Pro; endpoint/permission và plugin version phụ thuộc instance. Ví dụ repo, URL, version và token là giả định. Cấu hình môi trường và secret được quản lý riêng.

## 1. Build Once, Promote Many là gì?

Quy trình gồm hai phần tách biệt:

1. **Build:** từ một source commit và bộ dependency đã khóa, tạo artifact một lần. Gắn version/build ID, tính digest, tạo SBOM/provenance, chạy kiểm thử và upload vào repository đầu vào.
2. **Promote:** khi release candidate vượt qua từng quality gate, chuyển chính artifact đã tạo sang repository/stage kế tiếp. Không biên dịch hoặc đóng gói lại theo môi trường.

~~~mermaid
flowchart LR
    Source["Approved source commit"] --> Build["Build exactly once"]
    Build --> Artifact["Immutable artifact + digest"]
    Artifact --> Incoming["Nexus incoming hosted"]
    Incoming --> Dev["Development validation"]
    Dev --> UAT["UAT / staging"]
    UAT --> Prod["Production release"]
    Dev -->|Fail| Reject["Reject / quarantine"]
    UAT -->|Fail| Reject
    Prod --> Deploy["Deploy same artifact"]
~~~

Ví dụ:

- Commit 8d2b7e1a tạo billing-service 2.7.1, build ID release-4821.
- Artifact ZIP hoặc container image được tạo một lần.
- CI tính SHA-256/OCI digest và lưu manifest.
- Developer test artifact từ maven-dev hoặc raw-dev.
- UAT dùng cùng digest qua maven-uat hoặc raw-uat.
- Sau approval, production tải artifact cùng digest từ maven-prod hoặc docker-prod.
- Deployment inject cấu hình production qua secret/config service.

Version không đủ chứng minh byte giống nhau. Hai build cùng 2.7.1 vẫn có thể cho output khác; digest là bằng chứng so sánh nội dung.

### 1.1. Những gì được phép thay đổi giữa môi trường?

| Thành phần | Có thay đổi theo môi trường? | Cách quản lý |
|---|---|---|
| Binary/JAR/ZIP/package | Không | Một artifact và digest xuyên suốt |
| Container image | Không | Pin image digest |
| Source revision | Không | Commit/tag đã review |
| Dependency graph | Không | Lockfile/verification metadata |
| SBOM/provenance của build | Không | Gắn với artifact đã tạo |
| Database URL/credentials | Có | Runtime secret/config injection |
| Endpoint bên ngoài | Có | Environment config |
| Feature flags | Có | Config service/flag platform |
| Replica count/resource limits | Có | Deployment manifest/Helm values theo môi trường |
| Approval/change ticket | Có | Release governance evidence |

Nếu app build nhúng API_URL=dev hoặc compile một file config production riêng, bạn đã tạo các binary khác nhau. Ưu tiên đọc cấu hình lúc runtime, mount config file hoặc inject biến môi trường từ deployment platform.

### 1.2. Build Once không có nghĩa mọi deployment input đều giống nhau

Artifact giữ nguyên; deployment descriptor có thể khác. Ví dụ một Docker image được deploy ba lần với ConfigMap/secret khác nhau, nhưng image digest không đổi. Ghi nhận cả artifact digest và deployment config revision để tái dựng trạng thái runtime.

## 2. Thiết kế repository theo lifecycle

Nexus nên cung cấp endpoint riêng cho producer và consumer từng giai đoạn. Mô hình Maven:

| Giai đoạn | Hosted repository | Group endpoint | Ai được publish? | Ai được read? |
|---|---|---|---|---|
| Build/incoming | maven-incoming | maven-dev | Build CI | Developer/test CI |
| UAT | maven-uat-hosted | maven-uat | Promotion identity | QA/UAT |
| Production | maven-prod-hosted | maven-prod | Release promotion | Deploy/production CI |
| Upstream | maven-central-proxy | Có thể thêm vào dev group | Nexus fetch qua proxy | Consumer theo policy |

~~~mermaid
flowchart TD
    CI["Build CI"] --> Incoming["maven-incoming hosted"]
    Incoming --> Move1["Staging promotion"]
    Move1 --> UATHosted["maven-uat-hosted"]
    UATHosted --> UATGroup["maven-uat group"]
    UATGroup --> QA["QA / UAT jobs"]
    QA --> Gate{"Quality + approval"}
    Gate -->|Pass| Move2["Staging promotion"]
    Gate -->|Fail| Drop["Drop/reject candidate"]
    Move2 --> ProdHosted["maven-prod-hosted"]
    ProdHosted --> ProdGroup["maven-prod group"]
    ProdGroup --> Deploy["Production deploy"]
~~~

Group repository là endpoint đọc tiện lợi; hosted repository là nơi chứa artifact được publish/promote. Không cho developer publish thẳng vào production hosted. Cấp quyền riêng cho build CI, promotion service và consumer.

### 2.1. Tách repository theo lifecycle

Tách hosted repo theo giai đoạn cho phép:

- Chỉ mở artifact đã kiểm tra cho UAT.
- Dùng role/privilege riêng cho QA và production deploy.
- Áp cleanup ngắn cho build candidate và dài hơn cho release.
- Tránh consumer vô tình tải snapshot/dev artifact trong production.
- Đổi thành phần group mà không phải đổi endpoint client.

Sonatype khuyến nghị dùng group repository tương ứng lifecycle stage, kể cả khi group ban đầu chỉ có một member; sau này có thể điều chỉnh tập member trong khi giữ endpoint ổn định. (https://help.sonatype.com/en/staging-concepts.html)

### 2.2. Repository naming

~~~text
maven-payments-incoming
maven-payments-uat-hosted
maven-payments-prod-hosted
maven-payments-dev
maven-payments-uat
maven-payments-prod

npm-web-incoming
npm-web-uat-hosted
npm-web-prod-hosted

raw-platform-incoming
raw-platform-uat-hosted
raw-platform-prod-hosted

docker-app-incoming
docker-app-uat
docker-app-prod
~~~

Không nhất thiết mỗi ứng dụng cần một repository riêng; lựa chọn theo quyền, cleanup, format và khả năng vận hành. Điều quan trọng là không trộn artifact chưa duyệt với endpoint production.

### 2.3. Nhất quán version policy

Staging move chỉ chuyển giữa hosted repository có cùng version policy; không thể chuyển từ snapshot repository sang release repository. Vì vậy thiết kế source/destination cần thống nhất release/snapshot policy ngay từ đầu. (Sonatype: https://help.sonatype.com/en/staging.html)

Với release candidate dùng version bất biến, ưu tiên release coordinates/version đã chốt. Không dùng 1.0-SNAPSHOT làm artifact release cuối cùng.

## 3. Build artifact đúng một lần

### 3.1. Chốt source và dependency

Trước build:

- Checkout một commit SHA đầy đủ, không chỉ branch mutable.
- Pin toolchain/compiler/container build image.
- Dùng lockfile hoặc dependency verification.
- Resolve dependency qua Nexus group đã định.
- Ghi lại build parameters cần thiết.
- Không lấy secret production vào build process.

Một build có thể có nhiều job song song (unit tests, package, SBOM) nhưng package release được tạo ở bước xác định, sau khi dependencies và source revision đã khóa. Nếu cần rebuild do lỗi compile, đó là build mới với build ID mới và phải đi lại release gates.

### 3.2. Version và build ID

Phân biệt release version (ví dụ 2.7.1), build ID (ví dụ billing-service-4821), source commit và artifact digest (SHA-256/OCI digest). Một build có thể chứa nhiều artifact (JAR, POM, SBOM, ZIP, signatures). Dùng cùng build tag để nhận diện batch và gắn file bằng manifest.

### 3.3. Maven ví dụ

Build một lần:

~~~bash
mvn --batch-mode --no-transfer-progress \
  -Drevision=2.7.1 \
  clean verify
~~~

Sau bước verify, publish output đã tạo vào incoming/staging repository. Pipeline không chạy lại mvn package ở UAT hay production chỉ để có bản “đúng môi trường”. Nếu Maven build dùng profile làm thay đổi byte theo môi trường, chuyển các giá trị đó sang runtime config hoặc định nghĩa lại release artifact.

### 3.4. npm ví dụ

Trong CI release:

~~~bash
npm ci --registry=https://nexus.example.org/repository/npm-public/
npm test
npm run build
npm pack
~~~

Tạo tarball một lần rồi lưu đúng tarball đó. UAT và production install package/tarball đã publish theo version và integrity; không chạy lại bundler với biến môi trường khác cho từng environment. Với frontend cần endpoint runtime, có thể tải config JSON riêng lúc khởi động hoặc deploy.

### 3.5. Docker ví dụ

Build và push một lần:

~~~bash
docker build --pull -t nexus.example.org/docker-incoming/billing-service:2.7.1 .
docker push nexus.example.org/docker-incoming/billing-service:2.7.1
docker inspect --format='{{index .RepoDigests 0}}' \
  nexus.example.org/docker-incoming/billing-service:2.7.1
~~~

Ghi digest sha256 trả về từ registry. Môi trường sau deploy bằng digest thay vì chỉ tag mutable. Tránh build lại image trên mỗi stage; chỉ thay deployment values/config.

## 4. Gắn build metadata và kiểm chứng artifact

### 4.1. Tag cả build như một đơn vị

Nexus hỗ trợ tagging để gắn metadata cho component/assets và nhóm chúng thành một logical build. Ví dụ tag:

~~~text
billing-service-build-4821
~~~

Tag nên ngắn, duy nhất và theo quy ước; có thể encode project/job/build ID. Không dùng một tag chung latest cho nhiều build. Sonatype mô tả Staging sử dụng component tags để tìm đúng batch rồi move hoặc delete cùng nhau. (https://help.sonatype.com/en/staging.html)

### 4.2. Release manifest

~~~json
{
  "schemaVersion": 1,
  "application": "billing-service",
  "version": "2.7.1",
  "buildId": "billing-service-4821",
  "source": {
    "repository": "https://git.example.org/payments/billing-service",
    "commit": "8d2b7e1a-full-commit-sha"
  },
  "builder": {
    "pipeline": "billing-release",
    "runUrl": "https://ci.example.org/job/billing-release/4821"
  },
  "artifacts": [
    {
      "repository": "maven-incoming",
      "path": "com/acme/billing-service/2.7.1/billing-service-2.7.1.jar",
      "sha256": "<EXPECTED_SHA256>"
    },
    {
      "repository": "raw-incoming",
      "path": "billing-service/2.7.1/sbom.cdx.json",
      "sha256": "<EXPECTED_SHA256>"
    }
  ]
}
~~~

Manifest cần được sinh tự động, validate schema và ký hoặc đưa vào attestation. Không điền placeholder vào release thật. Ghi artifact path/digest rõ ràng để promotion job biết cần chuyển đúng batch.

### 4.3. Digest trước khi publish

Với file:

~~~bash
sha256sum target/billing-service-2.7.1.jar
sha256sum dist/billing-service-2.7.1.zip
~~~

Với Docker, lưu OCI digest của image manifest. Sau publish vào Nexus incoming, tải lại hoặc query registry theo phương pháp phù hợp để xác minh digest. Không dùng tag làm bằng chứng duy nhất vì tag có thể bị di chuyển nếu write policy cho phép.

### 4.4. Provenance, SBOM và chữ ký

Đính kèm SBOM, provenance và signature/bundle với cùng build ID. Khi promote, các bằng chứng này phải đi cùng release hoặc được tham chiếu bằng digest/URL bất biến. Consumer xác minh digest/signature/provenance trước deployment; promotion thành công trong Nexus không tự chứng minh artifact đạt security policy.

## 5. Cổng kiểm soát trước promotion

Không promotion chỉ vì build thành công. Thiết lập gate theo rủi ro:

| Gate | Kiểm tra | Kết quả cần lưu |
|---|---|---|
| Unit/integration tests | Test pass, coverage theo policy | Test report, pipeline run |
| Package validation | Coordinates, version, archive layout | Package metadata |
| Integrity | Digest khớp manifest | SHA-256/OCI digest |
| Security | Vulnerability, malware, secret scan | Scan report, policy result |
| License/SBOM | Thành phần và license theo policy | SBOM, license report |
| Provenance/signature | Signer/builder/source hợp lệ | Attestation, verification |
| Compatibility | Runtime/platform compatibility | Test matrix |
| Approval | Owner/change manager chấp thuận | Ticket, approver, timestamp |

Candidate fail gate phải bị giữ lại hoặc drop khỏi staging; không đưa vào group production. Exception cần scope, lý do, owner, approver và expiry.

### 5.1. Tách build gate khỏi environment gate

Build gate chạy một lần để xác nhận artifact nói chung. UAT gate kiểm tra artifact với môi trường tích hợp UAT (schema/API, migration, data contract, performance). Production gate có thể yêu cầu change window, approval và readiness. Những gate sau không thay đổi binary; nếu phải sửa code, tạo build candidate mới từ commit mới và chạy lại từ đầu.

### 5.2. Database migration

Migration script có thể được đóng gói trong cùng release artifact. Pipeline UAT thử trên database UAT; production thực thi cùng migration artifact với backup, lock và approval phù hợp. Không generate migration script khác theo môi trường trừ khi version hóa chúng như deployment config/input riêng.

## 6. Nexus Staging và Build Promotion

### 6.1. Entitlement và kiến trúc

Sonatype mô tả Staging là tính năng Nexus Repository Pro, Pro+ và một số entitlement tương ứng. Staging cung cấp workflow chuyển component giữa hosted repositories, tagging và REST endpoints; kiểm tra license/feature status của instance trước khi thiết kế pipeline phụ thuộc tính năng này. (https://help.sonatype.com/en/staging.html; https://help.sonatype.com/en/nexus-repository-pro-features.html)

Building blocks chính:

- **Hosted repositories:** nơi nhận artifact và đích promotion.
- **Component tags:** gom component/assets thành build logic.
- **REST endpoints:** move hoặc delete component giữa hosted repositories.
- **CI/CD coordinator:** quyết định thời điểm promotion theo quality gate.

Staging trong Nexus 3 khác workflow staging cũ của Nexus Repository 2. Không dùng tài liệu Nexus 2 staging API như thể endpoint/semantics tương thích với Nexus 3. (https://help.sonatype.com/en/upgrading-staging.html)

### 6.2. Move artifact qua các hosted stages

Với workflow thông thường, Nexus quản lý artifact trong blob store và repository path bằng metadata. Staging move chuyển artifact giữa repository mà không copy hoặc nhân đôi binary như một lần upload/download thông thường. Docker là ngoại lệ được nêu riêng ở phần giới hạn. (https://help.sonatype.com/en/staging-concepts.html)

~~~text
maven-incoming
   |
   | move tag billing-service-build-4821
   v
maven-uat-hosted
   |
   | UAT PASS + approval; move same tag
   v
maven-prod-hosted
~~~

### 6.3. REST workflow khái niệm

Tên path/payload chính xác cần lấy từ Swagger của Nexus instance và entitlement đang bật. Workflow:

1. Upload components/assets vào hosted incoming.
2. Gắn tag billing-service-build-4821 cho toàn bộ component của build.
3. Chạy build validations và kiểm tra digest/manifest.
4. Gửi staging move request với source, destination và tag/build selector.
5. Kiểm tra kết quả move và destination repository.
6. Chạy consumer smoke test qua group UAT.
7. Sau approval, move cùng tag sang production hosted.
8. Đọc artifact ở production và so digest với manifest gốc.

Ví dụ API request theo cấu trúc minh họa, không phải contract dùng chung mọi version:

~~~http
POST /service/rest/v1/staging/move/{sourceRepositoryName}
Content-Type: application/json
Authorization: <service credential>

{
  "destination": "maven-uat-hosted",
  "tags": ["billing-service-build-4821"]
}
~~~

**Không copy nguyên endpoint/payload minh họa vào production.** Staging API có thể thay đổi theo version; dùng API tab/Swagger của đúng server để tìm endpoint move và request model. Staging REST API cần privilege move/add tương ứng với repository và action. Đọc response, lưu operation evidence rồi GET/search destination để xác minh hậu điều kiện.

### 6.4. Delete candidate bị từ chối

Nếu candidate không đạt kiểm thử, có thể dùng staging delete operation để xóa components mang tag của build khỏi staging. Trước delete, xác minh tag chỉ thuộc build cần loại bỏ và source repository đúng. Không dùng tag chung hoặc wildcard quá rộng.

## 7. Maven: deploy một lần, move qua stages

Sonatype Nexus Repository Maven Plugin cho phép deploy, move và delete package như một phần staging functionality của Nexus Repository 3. Plugin thay thế Maven Deploy Plugin trong cấu hình staging workflow; plugin yêu cầu Java 17 trở lên từ version 1.0.11. Kiểm tra compatibility plugin/Java/Maven trước tích hợp. (https://help.sonatype.com/en/nexus-repository-maven-plugin.html)

### 7.1. Cấu hình plugin

Ví dụ cấu hình pom.xml:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.sonatype.plugins</groupId>
      <artifactId>nexus-repository-maven-plugin</artifactId>
      <version>1.0.11</version>
      <extensions>true</extensions>
      <configuration>
        <serverId>nexus-release</serverId>
        <nexusUrl>https://nexus.example.org</nexusUrl>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

Đây là cấu hình định hướng; credentials đặt trong settings.xml với serverId tương ứng, không ghi password trong pom.xml. Xem tài liệu plugin cho parameter bắt buộc theo workflow/profile.

### 7.2. Staging deploy

~~~bash
mvn --batch-mode nxrm3:staging-deploy \
  -Dtag=billing-service-build-4821
~~~

Plugin có thể tạo tag tự động nếu không chỉ định; release pipeline nên dùng tag rõ ràng, duy nhất và lưu trong manifest/build metadata. Plugin tạo staging.properties trong target/nexus-staging/staging để theo dõi tag và thông tin staging. Giữ file này làm bằng chứng nếu workflow cần rollback hoặc move bằng Maven Plugin.

### 7.3. Staging move

~~~bash
mvn --batch-mode nxrm3:staging-move \
  -Dtag=billing-service-build-4821 \
  -DsourceRepository=maven-uat-hosted \
  -DdestinationRepository=maven-prod-hosted
~~~

Tham số tag, sourceRepository và destinationRepository phải khớp cấu hình thực tế. Xác minh component/digest tại destination sau move; không chạy mvn deploy hoặc build lại để “tạo lại” artifact production. (https://help.sonatype.com/en/nexus-repository-maven-plugin.html)

## 8. Khi không dùng Staging entitlement: promotion trong pipeline

Nếu edition/license không cung cấp Staging/Build Promotion, vẫn có thể áp dụng Build Once. Pipeline coordinator download artifact từ incoming, xác minh digest, upload **đúng byte đã build** sang hosted UAT rồi tiếp tục sang production sau approval.

Đây là copy qua pipeline, không phải Nexus staging move. Cần kiểm soát để không vô tình build hoặc đóng gói lại.

### 8.1. Flow fallback

~~~mermaid
flowchart TD
    Incoming["Nexus incoming artifact"] --> Fetch["Download exact path"]
    Fetch --> Verify["Compare signed manifest digest"]
    Verify -->|PASS| UploadUAT["Upload same file to UAT hosted"]
    Verify -->|FAIL| Block["Block promotion"]
    UploadUAT --> ReadUAT["Download from UAT"]
    ReadUAT --> HashUAT["Verify same digest"]
    HashUAT --> UATTest["UAT test + approval"]
    UATTest -->|PASS| UploadProd["Upload same bytes to prod hosted"]
    UATTest -->|FAIL| Reject["Reject candidate"]
    UploadProd --> ReadProd["Read back from prod"]
    ReadProd --> HashProd["Verify original digest"]
    HashProd --> Release["Publish production release"]
~~~

### 8.2. Script chuyển một file Raw minh họa

~~~bash
set -euo pipefail

ARTIFACT="billing-service-2.7.1.zip"
EXPECTED_SHA256="<EXPECTED_SHA256>"
NEXUS="https://nexus.example.org"

curl --fail --silent --show-error \
  --output "$ARTIFACT" \
  --user "$NEXUS_READ_USER:$NEXUS_READ_TOKEN" \
  "$NEXUS/repository/raw-incoming/billing-service/2.7.1/$ARTIFACT"

actual="$(sha256sum "$ARTIFACT" | awk '{print $1}')"
test "$actual" = "$EXPECTED_SHA256"

curl --fail --silent --show-error \
  --user "$NEXUS_UAT_USER:$NEXUS_UAT_TOKEN" \
  --upload-file "$ARTIFACT" \
  "$NEXUS/repository/raw-uat-hosted/billing-service/2.7.1/$ARTIFACT"
~~~

Đây là ví dụ một file và cần mở rộng để kiểm tra signature/manifest, upload mọi file của release, xác minh từng digest sau upload, test path và log audit. Với Raw, PUT path tạo asset theo repository path; với Maven/npm/PyPI/Docker dùng client/upload flow của format tương ứng. Không dùng Raw PUT để thay protocol chuẩn cho package format.

### 8.3. Idempotency khi fallback

Trước khi upload lại cùng version/path:

- GET destination để biết artifact đã tồn tại chưa.
- Nếu tồn tại, download và so SHA-256 với manifest.
- Nếu digest giống, ghi nhận bước promotion trước đã thành công.
- Nếu digest khác, fail và điều tra; không bật redeploy để ghi đè release.
- Nếu chưa tồn tại, upload và read-back.
- Ghi source repo, destination repo, build ID, digest và CI run.

Hosted release repository nên Disable redeploy/Read-only theo mô hình quyền và policy. Với fallback copy, destination phải cho phép identity promotion upload lúc promote; sau release có thể khóa repository hoặc giới hạn redeploy.

## 9. Docker: deploy cùng digest, lưu ý staging move

### 9.1. Tag không đảm bảo cùng image

Tag như billing-service:2.7.1 có thể được cập nhật nếu repository/policy cho phép. Để chứng minh cùng image xuyên môi trường, lưu digest sha256 và deploy bằng image reference:

~~~text
nexus.example.org/docker-prod/billing-service@sha256:<IMAGE_DIGEST>
~~~

CI build/push image một lần vào incoming repository/group, lưu manifest digest. UAT và production pull đúng digest hoặc sử dụng promotion được hỗ trợ; không rebuild image cho mỗi environment.

### 9.2. Giới hạn Docker staging

Sonatype nêu rõ staging moves cho Docker có hành vi đặc biệt: image layers được copy sang destination nhưng không xóa ở source vì layer có thể được chia sẻ giữa nhiều image. Do đó move không làm giảm disk usage source. Ngoài ra, staging move không hỗ trợ source/destination hosted Docker repository được cấu hình làm writable member của Docker group; push image qua group writable có thể làm manifest/layer phân tán giữa group members, khiến move thất bại. (https://help.sonatype.com/en/staging.html)

Đối với Docker:

- Build/push vào Docker hosted incoming chuyên dụng, không push qua group writable nếu sẽ dùng staging move.
- Kiểm tra image manifest và digest ở destination.
- Không kỳ vọng move giảm dung lượng source.
- Nếu cấu hình không hỗ trợ staging move, dùng workflow push/copy theo digest và verify destination.
- Giữ image reference bằng digest trong deployment descriptors.

### 9.3. Kubernetes deployment

Manifest có thể khác theo môi trường ở replica count, resource, ConfigMap/Secret và ingress, nhưng image nên giữ nguyên digest:

~~~yaml
containers:
  - name: billing-service
    image: nexus.example.org/docker-prod/billing-service@sha256:<IMAGE_DIGEST>
~~~

Đừng thay bằng tag mutable trong production nếu yêu cầu reproducibility. Ghi digest trong deployment record cùng cluster/namespace, release version và config revision.

## 10. npm, PyPI, NuGet và Raw

Không phải mọi format sử dụng cùng một lệnh promotion:

| Format | Build/publish một lần | Xác minh trước/sau promote |
|---|---|---|
| npm | npm pack, publish tarball/version | package-lock integrity, tarball digest |
| PyPI | Build wheel/sdist, upload qua Twine | Hash wheel/sdist, metadata |
| NuGet | dotnet pack, push nupkg | SHA-256 package, package ID/version |
| Raw | Tạo ZIP/docs/installer, PUT asset path | SHA-256 manifest, signature |
| Helm | Package chart và push | Chart version/digest |
| Apt/Yum | Publish package/repository metadata | Package checksum, signed metadata theo ecosystem |

Staging trong Nexus Repository hiện hỗ trợ hosted Apt, Docker, Helm, Maven, npm, NuGet, PyPI, Raw và Yum; xác minh entitlement/version và giới hạn format cụ thể. (https://help.sonatype.com/en/staging.html)

Nếu không dùng staging promotion, pipeline copy/publish cùng package bytes theo format chuẩn. Ví dụ npm, tải đúng tarball từ incoming, so integrity, upload package cùng version ở destination theo policy. Đừng chạy npm pack lại từ source tại UAT hay production.

## 11. Environment configuration tách khỏi artifact

### 11.1. Cấu hình runtime

~~~text
IMAGE:
  nexus.example.org/docker-prod/billing-service@sha256:<IMAGE_DIGEST>

DEV:
  APP_ENV=dev
  CONFIG_REF=config/billing/dev
  SECRET_REF=secret/billing/dev

UAT:
  APP_ENV=uat
  CONFIG_REF=config/billing/uat
  SECRET_REF=secret/billing/uat

PROD:
  APP_ENV=prod
  CONFIG_REF=config/billing/prod
  SECRET_REF=secret/billing/prod
~~~

Deployment controller inject cấu hình tương ứng. Không ghi password/database URL vào image layer, Docker build ARG, public frontend bundle hoặc manifest artifact.

### 11.2. Database migration và backward compatibility

Migration script có thể được đóng gói trong cùng release artifact. Pipeline UAT thử trên database UAT; production thực thi cùng migration artifact với backup, lock và approval phù hợp. Dùng expand/contract:

1. Thêm schema tương thích ngược.
2. Deploy cùng application artifact đã kiểm thử.
3. Chuyển traffic/feature flag có kiểm soát.
4. Xác minh.
5. Chỉ xóa schema cũ ở release sau khi không còn consumer.

Nếu build chứa migration script, promotion cùng script; chỉ parameter/connection target thay đổi theo môi trường.

### 11.3. Không tạo image riêng theo env

Tránh Dockerfile:

~~~dockerfile
ARG ENVIRONMENT
COPY config.$ENVIRONMENT.json /app/config.json
~~~

Cách này tạo image khác nhau. Đưa config ra runtime volume, secret store hoặc config endpoint. Nếu bắt buộc tạo artifact khác theo environment, phải coi chúng là artifact khác và tạo provenance/test riêng; không tuyên bố Build Once.

## 12. Rollback và phục hồi release

Rollback phải xác định artifact version/digest đã được chấp thuận:

- Giữ production version trước trong release repository.
- Ghi deployment history: digest, build ID, config revision, time, approver.
- Nếu release mới lỗi, redeploy artifact trước theo digest đã ghi.
- Kiểm tra migration có tương thích rollback không.
- Không rebuild source tag cũ vì kết quả build hôm nay có thể khác toolchain/dependency.
- Nếu artifact bị compromise, không rollback về bản có lỗ hổng đã biết; dùng incident policy để chọn bản an toàn.

Với Nexus staging, promotion tiếp theo có thể chuyển release candidate mới. Việc chuyển ngược artifact giữa repository phụ thuộc API/permission/policy; thường chỉ cần deployment tham chiếu bản production trước đã được giữ lại.

## 13. Cleanup và retention theo lifecycle

Nexus có thể dùng cleanup policy theo repository để xóa component không còn cần. Staging giúp phân loại candidate, UAT và production:

| Stage | Retention gợi ý | Kiểu cleanup |
|---|---|---|
| Incoming/PR builds | Ngắn; giới hạn số build | Xóa candidate cũ/failed |
| Development | Theo thời hạn hỗ trợ dev | Loại snapshot/preview hết hạn |
| UAT | Giữ candidate đang test và lịch sử cần thiết | Xóa sau test/expiry |
| Production releases | Theo support/audit policy | Giữ lâu; tránh cleanup quá rộng |
| SBOM/provenance/evidence | Theo yêu cầu audit | Đồng bộ vòng đời release |

Không gắn cleanup policy xóa component production đang dùng hoặc release cần rollback. Khi build tag chứa nhiều artifact, xác nhận cleanup không xóa member còn tham chiếu. Review policy và thử trên staging trước.

Sonatype khuyến nghị quản lý cleanup theo lifecycle, đồng thời dùng tagging có quy ước để tránh collision và dọn tag không còn dùng. (https://help.sonatype.com/en/staging-concepts.html; https://help.sonatype.com/en/component-lifecycle-best-practices.html)

## 14. Bảo mật credential và phân quyền CI/CD

| Identity | Quyền cần thiết |
|---|---|
| Build publisher | Add/upload vào incoming hosted |
| Promotion service | Đọc source, move/promote tới UAT/prod theo policy |
| UAT consumer | Read UAT group |
| Production deployer | Read production group/hosted |
| Cleanup service | Delete candidate theo scope đã duyệt |
| Repository admin | Quản lý repository/security theo change |

Nguyên tắc:

- Không cấp nx-all cho mọi pipeline.
- PR từ fork không nhận token publish/promote.
- Token production chỉ có trong protected release job sau approval.
- Không dùng cùng credential cho build, promotion và cleanup nếu có thể tách.
- Secret lưu trong CI vault/secret store, mask log và rotate.
- Audit promotion: source, destination, tag, actor, ticket và digest.
- Không cho developer upload thẳng vào production hosted nếu quy trình yêu cầu promotion.

Staging REST endpoint và Maven plugin cần privilege riêng như add/move/delete trên repositories liên quan; kiểm tra role và entitlement của instance. Promotion pipeline không cần quyền quản trị Nexus.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| UAT digest khác incoming | Rebuild, upload nhầm hoặc promotion/copy sai | Block; so manifest, source path và read-back hash |
| Production đúng version nhưng binary khác | Cùng version bị redeploy hoặc tag di chuyển | Pin digest, disable redeploy, kiểm history |
| Staging move không thấy artifact | Tag sai hoặc component chưa được tag | Tìm components/tag trước move |
| Move trả 403 | Promotion identity thiếu privilege | Kiểm add/move/delete privilege và scope |
| Move thất bại giữa hai repo | Version policy không tương thích | Kiểm tra snapshot/release policy |
| Docker staging move fail | Hosted là writable Docker group member hoặc layer ở member khác | Push vào hosted riêng, xử lý Docker limitation |
| Docker disk không giảm sau move | Layer được copy và giữ source để chia sẻ | Dùng cleanup policy/task sau khi kiểm references |
| Group consumer thấy artifact cũ | Member order, cache hoặc member chưa remove | Kiểm member list/metadata và client cache |
| UAT pass nhưng deploy prod fail | Runtime config/secret/network/schema khác | Giữ artifact; debug environment input |
| Rollback tạo output khác | Rebuild source cũ thay vì deploy artifact cũ | Lấy digest đã lưu trong release repo |
| Cleanup xóa candidate cần thiết | Retention/tag rule quá rộng | Dừng cleanup, điều tra policy và restore |
| Plugin Maven lỗi Java | Plugin 1.0.11+ yêu cầu Java 17+ | Kiểm compatibility Java/Maven/plugin |

### 15.1. Điều tra digest mismatch

1. Giữ artifact incoming, UAT, production và manifest.
2. Hash lại từng bản bằng SHA-256.
3. Xác minh release manifest/signature/provenance.
4. Đọc CI job ID, promotion operation và Nexus audit/log.
5. Xác định bước nào đã thay nội dung.
6. Chặn deploy tiếp và đánh giá consumer đã nhận bản sai chưa.
7. Publish release candidate mới với version/build ID mới nếu cần; không overwrite path immutable.

### 15.2. Staging move Docker đặc biệt

Nếu Docker move fail, kiểm tra source/destination có được cấu hình là writable member trong Docker group không. Docker client có thể upload manifest/layer vào các member khác nhau khi dùng writable group; staging không thể đảm bảo tất cả dữ liệu image của tag nằm ở repository nguồn. Push tới hosted target/group endpoint theo hướng dẫn Docker của Nexus và verify digest. Không dùng staging move làm disk cleanup Docker layers.

## 16. Bài tập thực hành

### Bài 1 — Build một lần, deploy ba môi trường

1. Checkout một commit SHA.
2. Build JAR/ZIP hoặc container image một lần.
3. Tạo build ID, manifest và SHA-256/OCI digest.
4. Upload vào Nexus incoming.
5. Deploy/test qua dev group, UAT group rồi production group.
6. Ghi digest tại mỗi stage và chứng minh chúng trùng.

**Kết quả:** ba môi trường chạy cùng artifact digest; chỉ environment config khác nhau.

### Bài 2 — Nexus staging move

Nếu instance có entitlement Staging:

1. Tạo incoming/UAT/prod hosted và group tương ứng.
2. Tag components với demo-build-001.
3. Move tag từ incoming sang UAT.
4. Test UAT và duyệt.
5. Move cùng tag sang production.
6. GET/resolve artifact tại production và so digest.

Nếu không có entitlement, mô phỏng fallback bằng download/verify/upload/read-back cùng bytes.

### Bài 3 — Chặn rebuild ngoài ý muốn

Tạo hai lần build từ cùng source nhưng thay timestamp/environment input để digest khác. Giải thích vì sao cùng version không có nghĩa cùng artifact. Thiết kế pipeline chỉ tạo release output một lần và runtime config theo environment.

### Bài 4 — Docker digest promotion

Push image vào Docker incoming, lấy RepoDigest, deploy UAT và production bằng digest. Thử di chuyển tag sang image khác trong staging test; chứng minh deployment pin digest vẫn trỏ đúng image. Kiểm tra giới hạn writable group member.

### Bài 5 — UAT thất bại và drop candidate

Tag một build batch, làm một test gate fail, dừng promotion và drop/delete candidate đúng tag. Chứng minh không ảnh hưởng build tag khác hoặc production release trước đó.

### Bài 6 — Rollback

Phát hành bản 2.7.1, sau đó 2.7.2 có lỗi. Dùng digest/manifest của 2.7.1 đã lưu để rollback mà không rebuild source. Ghi deployment ID, config revision và approval.

## 17. Checklist nghiệm thu

- [ ] Build từ một commit SHA và dependency graph đã khóa.
- [ ] Artifact được tạo một lần; không build/đóng gói lại ở UAT/prod.
- [ ] Version, build ID, source commit và digest được ghi trong manifest.
- [ ] SBOM, provenance và signature gắn với đúng artifact.
- [ ] Hosted repositories tách theo lifecycle; group endpoints dành cho consumer.
- [ ] Production group không expose candidate chưa qua gate.
- [ ] Quyền build publisher, promotion, UAT consumer và production deploy tách biệt.
- [ ] Staging entitlement/version được xác minh; dùng endpoint theo Swagger instance.
- [ ] Staging source/destination có cùng version policy.
- [ ] Tag duy nhất nhận diện toàn bộ build batch.
- [ ] Promotion chỉ sau test/security/approval gates.
- [ ] Artifact sau mỗi promotion được đọc lại và digest khớp incoming.
- [ ] Docker được deploy theo digest; đã xem xét Docker staging limitations.
- [ ] Config/secret/environment inputs được inject runtime, không bake vào artifact.
- [ ] Fallback copy có read-back hash và idempotent retry.
- [ ] Failed candidate bị quarantine/drop đúng build tag.
- [ ] Cleanup không xóa release đang phục vụ hoặc cần rollback.
- [ ] Production deployment record có digest, build ID, config revision và approver.
- [ ] Rollback dùng artifact đã lưu, không rebuild source cũ.
- [ ] Có test chứng minh digest dev/UAT/prod giống nhau.

## Tài liệu tham khảo chính thức

1. [Sonatype — Staging](https://help.sonatype.com/en/staging.html): hosted repositories, component tags, REST move/delete workflow, supported formats và giới hạn Docker/version policy.
2. [Sonatype — Staging Concepts](https://help.sonatype.com/en/staging-concepts.html): promotion lifecycle, group endpoints, metadata tagging, CI-driven stage transition và cleanup.
3. [Sonatype — Nexus Repository Pro Features](https://help.sonatype.com/en/nexus-repository-pro-features.html): entitlement Staging/Build Promotion.
4. [Sonatype — Nexus Repository Maven Plugin](https://help.sonatype.com/en/nexus-repository-maven-plugin.html): staging deploy/move/delete Maven goals và Java compatibility.
5. [Sonatype — Upgrading Staging](https://help.sonatype.com/en/upgrading-staging.html): khác biệt Nexus 2 và Nexus 3 staging.
6. [Sonatype — Component Lifecycle Best Practices](https://help.sonatype.com/en/component-lifecycle-best-practices.html): lifecycle, tagging, cleanup và retention.
7. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): deployment policy hosted repository.
