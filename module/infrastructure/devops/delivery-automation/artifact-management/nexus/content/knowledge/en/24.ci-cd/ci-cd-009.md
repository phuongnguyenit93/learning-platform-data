# Kiểm tra kết quả xuất bản trước khi cho bước triển khai tiếp tục

## 1. Publish thành công chưa đủ để deploy

Trong CI/CD, bước build thường kết thúc bằng việc upload artifact lên Sonatype Nexus Repository. Nhưng kết quả upload chỉ là một phần của điều kiện phát hành. HTTP response thành công chưa chứng minh artifact đã được lưu đúng repository, đúng version, có đủ assets, metadata phù hợp hoặc consumer có thể tải qua endpoint mà môi trường triển khai sử dụng.

Ví dụ, pipeline có thể upload JAR thành công nhưng thiếu POM; npm publish cập nhật metadata nhưng tarball không truy cập được; Docker push hoàn tất layer nhưng chưa xác minh manifest digest; hoặc artifact nằm trong hosted repository nhưng group endpoint dùng cho deployment chưa expose repository đó.

Bài học thuộc chương **CI/CD** của module vận hành Sonatype Nexus Repository. Mục tiêu là thiết kế release gate xác minh kết quả xuất bản bằng bằng chứng độc lập trước khi cho phép deploy hoặc promote artifact.

Sau bài này, bạn có thể:

1. Phân biệt publish response với trạng thái artifact thực tế.
2. Xác minh repository, component, asset, version, metadata và checksum.
3. Kiểm tra artifact bằng direct hosted URL và consumer/group endpoint.
4. Xử lý khác biệt của Maven, npm, Docker và Raw.
5. Gắn xác minh với source commit, CI run, tag, digest và build provenance.
6. Chặn deployment khi thiếu asset, sai digest, sai version hoặc consumer không tải được.
7. Tích hợp tagging/staging/promotion vào release workflow khi entitlement hỗ trợ.
8. Thiết kế retry và resume để không publish hoặc deploy trùng khi mất response.

> **Nguyên tắc:** Chỉ cho deployment tiếp tục khi artifact identity, metadata, integrity và khả năng truy cập của consumer đều khớp với release manifest đã được pipeline phê duyệt.

## 2. Ba lớp bằng chứng cần có

~~~mermaid
flowchart TD
  A["CI build và test"] --> B["Publish tới Nexus hosted"]
  B --> C{"Upload response hợp lệ?"}
  C -->|Không| X["STOP - ghi lỗi publish"]
  C -->|Có| D["Tìm component/asset trong Nexus"]
  D --> E{"Identity và metadata đúng?"}
  E -->|Không| Y["STOP - điều tra trạng thái"]
  E -->|Có| F["Download qua consumer endpoint"]
  F --> G["Kiểm tra checksum/digest và nội dung"]
  G --> H{"Tất cả assertions PASS?"}
  H -->|Không| Z["STOP - không deploy"]
  H -->|Có| I["Approve / promote / deploy"]
~~~

| Lớp bằng chứng | Câu hỏi | Ví dụ |
|---|---|---|
| Publish acknowledgement | Nexus có chấp nhận request upload không? | HTTP 204 từ Components API |
| Repository verification | Đúng artifact xuất hiện trong repository chưa? | Component/asset search, coordinates, version, checksum |
| Consumer verification | Consumer thật có tải được đúng artifact không? | Maven resolve, npm pack, Docker pull theo digest, Raw GET |

Không gộp ba lớp thành một điều kiện “curl trả exit code 0”. Mỗi lớp có failure mode riêng và phải có log tương ứng.

## 3. Xác định release identity trước khi publish

Pipeline cần tạo danh tính release ổn định trước khi gọi Nexus. Danh tính này được dùng xuyên suốt từ build tới deployment.

Một release manifest tối thiểu có thể chứa:

~~~yaml
release:
  product: "payment-api"
  version: "4.8.1"
  source:
    repository: "https://git.example.org/platform/payment-api"
    commit: "FULL_COMMIT_SHA"
  build:
    pipeline: "payment-api-release"
    runId: "84271"
    runAttempt: 1
    createdAt: "2026-11-30T10:20:00+07:00"
  target:
    format: "maven2"
    hostedRepository: "maven-incoming"
    consumerRepository: "maven-public"
  component:
    groupId: "com.acme.payments"
    artifactId: "payment-api"
    version: "4.8.1"
  assets:
    - path: "payment-api-4.8.1.jar"
      sha256: "ACTUAL_SHA256"
      size: 4812390
    - path: "payment-api-4.8.1.pom"
      sha256: "ACTUAL_SHA256"
      size: 2841
~~~

Đây là schema ví dụ do pipeline sở hữu, không phải schema cố định của Nexus.

Manifest nên ghi product/component, version, format, repository publish, coordinates hoặc image tag/digest/path, source commit, CI run ID, danh sách asset mong đợi, SHA-256/SHA-512, consumer endpoint và approval/build tag nếu có staging.

Không dùng tên file làm danh tính duy nhất. Maven coordinates, npm package name/version, Docker manifest digest và Raw path có ý nghĩa khác nhau.

## 4. Xác minh response upload

### 4.1. Không giả định mọi upload trả cùng status

Components API có endpoint:

~~~text
POST /service/rest/v1/components?repository={repository-name}
~~~

Theo tài liệu Sonatype, upload thành công qua endpoint này có thể trả **HTTP 204 No Content**. Response không có body, vì vậy pipeline không được cố parse JSON hoặc chờ component ID.

Một số thao tác/client khác có thể trả 200/201 hoặc status khác theo endpoint/version. Đọc OpenAPI của đúng Nexus instance và thiết kế assertion theo API đang gọi.

### 4.2. Ví dụ curl kiểm tra status

~~~bash
set -euo pipefail

URL="https://nexus.example.org/service/rest/v1/components?repository=maven-incoming"

STATUS="$(
  curl --silent --show-error \
    --output upload-response.txt \
    --write-out '%{http_code}' \
    --user "$NEXUS_USER:$NEXUS_PASSWORD" \
    --form "maven2.groupId=com.acme.payments" \
    --form "maven2.artifactId=payment-api" \
    --form "maven2.version=4.8.1" \
    --form "maven2.asset1=@target/payment-api-4.8.1.jar" \
    --form "maven2.asset1.extension=jar" \
    --form "maven2.asset2=@target/payment-api-4.8.1.pom" \
    --form "maven2.asset2.extension=pom" \
    "$URL"
)"

case "$STATUS" in
  204|200|201)
    printf 'Upload endpoint accepted request: HTTP %s\n' "$STATUS"
    ;;
  *)
    printf 'Upload failed: HTTP %s\n' "$STATUS" >&2
    cat upload-response.txt >&2
    exit 1
    ;;
esac
~~~

Allowlist status ở đây là ví dụ cho endpoint/version đã xác minh. Nếu OpenAPI của instance quy định response khác, sửa allowlist theo contract; không chấp nhận mọi 2xx một cách mù quáng.

Không in response có thể chứa thông tin nhạy cảm. Giới hạn quyền file response và không lưu secret trong pipeline artifacts.

### 4.3. Upload privilege và repository

Tài liệu Sonatype nêu user upload component cần:
- nx-component-upload.
- Repository edit privilege phù hợp với format/type/repository.

Để xem kết quả upload trong Browse/Search, caller còn cần browse/read privilege phù hợp. Component upload áp dụng cho hosted repository và fields phụ thuộc format.

Nếu upload trả 403:
1. Kiểm tra token/user và realm.
2. Kiểm tra nx-component-upload.
3. Kiểm tra repository edit privilege đúng repository.
4. Kiểm tra repository type có phải hosted.
5. Kiểm tra deployment policy và yêu cầu format.

Không giải quyết 403 bằng admin credential trong pipeline.

## 5. Xác minh component và asset trong Nexus

### 5.1. Components và Assets khác nhau

Một component là đơn vị package ở mức format; một component có thể có nhiều asset. Ví dụ Maven component có JAR, POM, sources JAR và javadoc JAR. Docker image có manifest và layers/blobs. Raw chủ yếu là file theo path.

| Mức kiểm tra | Xác minh |
|---|---|
| Repository | Đúng hosted repository và trạng thái online |
| Component | Đúng format, name, version/coordinates |
| Asset | Đủ file bắt buộc, đúng extension/classifier/path |
| Integrity | Checksum khớp build output |
| Metadata | Tags/attributes/source/build references đúng |
| Visibility | Consumer endpoint tìm và tải được asset |

Tìm component thành công chưa chứng minh mọi asset đều có mặt. Tìm thấy một asset không đảm bảo component metadata đầy đủ.

### 5.2. Search API

Nexus có Search API cho component/asset:

~~~text
GET /service/rest/v1/search
GET /service/rest/v1/search/assets
GET /service/rest/v1/search/assets/download
~~~

Query parameters tùy format và endpoint. Ví dụ tìm Maven component theo tọa độ:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --get "https://nexus.example.org/service/rest/v1/search" \
  --data-urlencode "repository=maven-incoming" \
  --data-urlencode "group=com.acme.payments" \
  --data-urlencode "name=payment-api" \
  --data-urlencode "version=4.8.1" \
  -o search-result.json
~~~

Kiểm tra JSON theo schema thực tế; không giả định mọi format trả cùng attributes. Dùng Search/Components/Assets endpoint phù hợp và lấy OpenAPI của đúng version làm contract.

### 5.3. Kiểm tra danh sách asset mong đợi

Ví dụ pipeline cần hai asset Maven:

~~~json
{
  "expectedAssets": [
    {
      "name": "payment-api-4.8.1.jar",
      "extension": "jar"
    },
    {
      "name": "payment-api-4.8.1.pom",
      "extension": "pom"
    }
  ]
}
~~~

Assertion nên kiểm tra repository, groupId, artifactId, version, JAR/POM, checksum và không có tọa độ ngoài release manifest. Không so tổng số asset cứng nhắc nếu format có thể tạo metadata/checksum sidecar bổ sung. So tập asset bắt buộc và asset bị cấm rõ ràng.

## 6. Pagination: không dừng ở trang đầu

Search, Components và Assets API có thể trả nhiều trang. Khi response có continuationToken, tiếp tục request với token đó cho đến khi token null.

~~~json
{
  "items": [
    {
      "id": "asset-id",
      "path": "com/acme/payments/payment-api/4.8.1/payment-api-4.8.1.jar"
    }
  ],
  "continuationToken": "opaque-token"
}
~~~

Quy tắc:
- Giữ nguyên filter giữa các page.
- Không tự tạo offset nếu API không hỗ trợ.
- Không giả định page size cố định.
- Không bỏ continuationToken.
- Không dùng token của query khác.
- Có giới hạn thời gian/page count và ghi query đã chạy.
- Khi resume, lưu token cùng query identity; nếu dữ liệu thay đổi trong lúc paging, chạy lại verification query sau khi publish ổn định.

Nếu pipeline chỉ đọc trang đầu, artifact có thể bị bỏ sót trong repository lớn. Với release identity duy nhất, query theo tọa độ/tag/version cụ thể để thu hẹp phạm vi.

## 7. Integrity: so checksum của bytes thực tế

### 7.1. Tính hash tại build

~~~bash
sha256sum target/payment-api-4.8.1.jar
sha256sum target/payment-api-4.8.1.pom
~~~

Lưu hash vào release manifest cùng size và path. Không ghi hash mẫu; lấy từ file build thật.

### 7.2. Download lại từ Nexus và so sánh

Nếu Assets API cung cấp checksum, so với hash local. Để có bằng chứng consumer thực tế, tải asset qua URL consumer sẽ dùng và tính lại:

~~~bash
curl --fail --show-error --location \
  --user "$NEXUS_READ_USER:$NEXUS_READ_PASSWORD" \
  --output downloaded-payment-api.jar \
  "https://nexus.example.org/repository/maven-public/com/acme/payments/payment-api/4.8.1/payment-api-4.8.1.jar"

EXPECTED="$(awk '$2 == "target/payment-api-4.8.1.jar" {print $1}' SHA256SUMS)"
ACTUAL="$(sha256sum downloaded-payment-api.jar | awk '{print $1}')"

test -n "$EXPECTED"
test "$ACTUAL" = "$EXPECTED"
~~~

Ví dụ giả định SHA256SUMS được tạo bằng sha256sum với path tương ứng. Trong implementation, đọc manifest có cấu trúc thay vì dựa vào tên file tùy ý.

Không coi ETag luôn là SHA-256. ETag có thể được tạo theo cách khác; dùng checksum API nếu contract nêu rõ thuật toán hoặc tính hash trực tiếp từ bytes tải về.

### 7.3. Hash khớp chưa chứng minh provenance

Checksum chứng minh hai tập bytes giống nhau. Nó không tự chứng minh ai build artifact hoặc source code nào tạo ra nó.

Bằng chứng mạnh hơn cần liên kết source commit, CI run ID và builder identity, workflow/version, dependency/SBOM scan, signed provenance/attestation nếu có, release approval và immutable artifact digest.

Nếu attacker thay cả artifact lẫn checksum/manifest không được ký, so sánh hash không phát hiện được nguồn phát hành giả mạo.

## 8. Consumer verification: test qua endpoint thực sự dùng

Một lỗi phổ biến là publish vào hosted repository rồi chỉ kiểm tra trực tiếp hosted URL. Trong production, Maven/npm/Docker client thường dùng group hoặc registry endpoint khác.

Release gate nên chạy bằng consumer identity có quyền tương đương deployment workload.

### 8.1. Maven

Hosted repository là nơi publish; group repository có thể là endpoint consumer dùng để resolve.

Test:
1. Query component trên hosted.
2. Dùng Maven resolve dependency qua group URL.
3. Xác nhận version được resolve đúng.
4. Xác minh artifact tải về có SHA-256 khớp manifest.
5. Thử một dependency không được phép để xác nhận authorization policy vẫn áp dụng.

~~~bash
mvn -B -U dependency:get \
  -Dartifact=com.acme.payments:payment-api:4.8.1 \
  -DremoteRepositories=nexus::default::https://nexus.example.org/repository/maven-public/
~~~

Lệnh phải chạy với settings.xml/credential của consumer test. Không dùng admin account.

### 8.2. npm

Test metadata và tarball từ registry consumer:

~~~bash
npm view @acme/payment-api@4.8.1 version \
  --registry=https://nexus.example.org/repository/npm-group/

npm pack @acme/payment-api@4.8.1 \
  --registry=https://nexus.example.org/repository/npm-group/
~~~

Kiểm tra package name/version trong metadata và hash tarball tải về. Không giả định có thể ghi đè an toàn một version đã publish.

### 8.3. Docker/OCI

Với container, tag là tên tham chiếu có thể thay đổi; digest xác định manifest bytes. Release gate nên:
1. Push image vào hosted registry.
2. Lấy digest sau push từ output/client/API.
3. Xác minh manifest/digest trong registry.
4. Pull qua Docker group/consumer endpoint.
5. So digest consumer pull với digest đã phát hành.
6. Deploy bằng digest khi cần pin artifact bất biến.

~~~bash
docker push registry.example.org/team-a/payment-api:4.8.1
docker pull registry.example.org/team-a/payment-api:4.8.1
docker image inspect registry.example.org/team-a/payment-api:4.8.1
~~~

Cấu trúc output inspect tùy Docker version; lấy RepoDigests để đối chiếu, không chỉ kiểm tra tag tồn tại. Với multi-architecture image, xác minh manifest index và platform-specific manifest nếu cần.

### 8.4. Raw

~~~bash
curl --fail --show-error --head \
  "https://nexus.example.org/repository/raw-downloads/releases/payment-api/4.8.1/manifest.json"

curl --fail --show-error --location \
  --output manifest.json \
  "https://nexus.example.org/repository/raw-downloads/releases/payment-api/4.8.1/manifest.json"
~~~

Kiểm tra HTTP status, Content-Length nếu có, JSON fields và SHA-256 của từng file tham chiếu trong manifest. Với Raw group, kiểm tra path không bị member khác che bằng cùng tên file và nội dung khác.

## 9. Metadata, tag và provenance

Nexus tagging có thể gắn descriptive metadata cho component. Tag hỗ trợ nhóm artifact của một build logic, ví dụ pipeline name/run ID, release candidate, scan report hoặc SBOM reference.

Tên tag nên ngắn, theo quy ước ổn định, duy nhất hoặc có namespace, không chứa secret và không dùng free-form text quá lớn.

Ví dụ:

~~~text
build-payment-api-84271
release-payment-api-4.8.1
~~~

Metadata attributes có thể chứa:

~~~json
{
  "sourceCommit": "FULL_COMMIT_SHA",
  "pipelineRun": "84271",
  "buildUrl": "https://ci.example.org/job/payment-api/84271",
  "sbomUrl": "https://evidence.example.org/payment-api/4.8.1/sbom.json",
  "provenanceUrl": "https://evidence.example.org/payment-api/4.8.1/attestation.json"
}
~~~

Đây là attributes do tổ chức quy định. Tag không tự chứng minh link/SBOM đáng tin; pipeline phải kiểm tra evidence và giới hạn quyền sửa tag/metadata.

## 10. Staging và promotion sau khi verify

Với entitlement hỗ trợ Staging, Nexus có thể tổ chức workflow qua hosted repositories như incoming, UAT và production. CI tag các component/assets của build rồi gọi REST endpoint để move/promote qua các repository.

~~~text
incoming (hosted)
      |
      | publish + verify
      v
uat (hosted)
      |
      | integration / security / approval gates
      v
releases (hosted)
      |
      v
production consumer group
~~~

Lợi ích:
- Candidate chưa kiểm tra không xuất hiện trong production endpoint.
- Build được nhóm bằng tag.
- CI điều phối promotion bằng API.
- Staging chuyển component giữa hosted repository; tài liệu Sonatype mô tả artifact không bị duplicate thành bản khác.
- Có thể discard build không đạt gate và áp dụng cleanup theo lifecycle.

Staging thuộc licensed Nexus entitlements; xác minh edition/license trước khi thiết kế. Không giả định mọi format/repository topology hỗ trợ move giống nhau; kiểm tra API và format cụ thể.

### 10.1. Điều kiện promotion

Chỉ promotion khi publish acknowledged, component/assets đủ, checksum/digest khớp, consumer test thành công, security/policy scan đạt hoặc có waiver được duyệt, provenance/SBOM đã lưu và approval hoàn tất.

Promotion API timeout không đồng nghĩa thất bại. GET/list kiểm tra artifact ở repository nguồn hay đích; không gọi move lại mù.

## 11. Release gate: quyết định PASS/FAIL rõ ràng

| Gate | PASS condition | FAIL action |
|---|---|---|
| Build | Unit/integration tests đạt | Không publish |
| Publish | Status đúng endpoint contract | Dừng và lưu response |
| Repository | Component đúng repository/version | Dừng, điều tra upload |
| Assets | Tập asset bắt buộc đầy đủ | Không promote |
| Metadata | Coordinates, tag, commit, pipeline ID đúng | Không promote |
| Integrity | Download checksum/digest khớp | Incident theo policy |
| Consumer | Resolve/pull/download qua endpoint thật | Không deploy |
| Security | Scan/policy gate đạt hoặc approved exception | Giữ candidate |
| Approval | Có release approval hợp lệ | Không promote |
| Deployment | Deploy đúng immutable version/digest | Rollback nếu post-deploy verify fail |

Gate nên fail closed đối với điều kiện chưa xác định. Nếu Nexus/API không phản hồi, trạng thái là UNKNOWN/RETRYING, không tự đổi thành PASS.

### 11.1. Trạng thái pipeline gợi ý

~~~text
BUILDING
  -> BUILT
  -> PUBLISHING
  -> PUBLISHED_UNVERIFIED
  -> VERIFIED
  -> APPROVED
  -> PROMOTING
  -> RELEASED
  -> DEPLOYED

Failure states:
  PUBLISH_FAILED
  VERIFY_FAILED
  INTEGRITY_FAILED
  POLICY_BLOCKED
  PROMOTION_UNKNOWN
  DEPLOYMENT_FAILED
~~~

Chỉ VERIFIED và APPROVED mới được chuyển sang PROMOTING/DEPLOYING theo policy. Nếu publish response mất, dùng trạng thái PUBLISHING_UNKNOWN và reconcile trước khi retry.

## 12. Retry và reconcile khi response không rõ

### 12.1. Publish timeout

1. Lưu CI run ID, repository, coordinates/path và local digest.
2. Query Nexus theo identity cụ thể.
3. Nếu artifact tồn tại và đủ assets, tải lại và so hash.
4. Nếu bytes khớp, đánh dấu PUBLISHED_UNVERIFIED rồi tiếp tục consumer verification.
5. Nếu không có artifact, xác minh request cũ không còn xử lý trước khi retry.
6. Nếu cùng identity nhưng digest khác, dừng pipeline và yêu cầu release owner xử lý conflict.

### 12.2. Consumer verification timeout

GET/download là thao tác đọc, có thể retry theo backoff giới hạn. Không chuyển PASS nếu chưa nhận đủ bytes và hash chưa được tính xong.

### 12.3. Promotion timeout

- List/search build tag hoặc component tại repository nguồn và đích.
- Đối chiếu component identity và digest.
- Nếu artifact đã ở đích, tiếp tục verify.
- Nếu vẫn ở nguồn và không có operation đang chạy, retry theo API contract.
- Nếu trạng thái không xác định, dừng và yêu cầu operator kiểm tra.

Không chỉ dựa vào HTTP 200/204 hoặc log cuối pipeline; reconcile với trạng thái Nexus thực tế.

## 13. Bảo vệ credential và log

- Dùng service account/token dành cho CI publisher và consumer verification.
- Tách publisher role với deployment puller/read-only role.
- Không dùng admin credential trong runner.
- Secret lấy từ CI secret store, không hardcode.
- Redact Authorization header, npm token, Docker config và query chứa credential.
- Giới hạn retention response body có metadata nhạy cảm.
- Ghi Nexus endpoint, repository và identity mà không ghi secret.
- Rotate/revoke token theo owner và lifecycle.
- Giữ audit trail cho publish, tag, promote, delete và role change.

Publisher identity và deploy consumer identity nên tách biệt. Pipeline nhờ đó test được quyền đọc thật của môi trường đích, đồng thời giảm nguy cơ token publish bị dùng để deploy tùy ý.

## 14. Script mẫu: release gate theo trạng thái

Đây là pseudo-shell mô tả logic; các lệnh verify component, asset và checksum cần triển khai theo format cụ thể và OpenAPI đúng Nexus instance.

~~~bash
set -euo pipefail

echo "1/5 Publish to hosted repository"
publish_artifact

echo "2/5 Verify repository metadata and required assets"
verify_component_identity
verify_expected_assets

echo "3/5 Verify integrity"
download_from_consumer_endpoint
verify_sha256

echo "4/5 Verify consumer can resolve the release"
consumer_smoke_test

echo "5/5 Mark release candidate as verified"
write_release_state "VERIFIED"
~~~

Trong implementation:
- Mỗi function trả non-zero khi assertion fail.
- publish_artifact chỉ ghi nhận request acknowledgement.
- verify_component_identity kiểm tra repository, format, name/version/coordinates.
- verify_expected_assets so tập asset bắt buộc.
- verify_sha256 tải bytes từ consumer endpoint.
- consumer_smoke_test chạy bằng read-only consumer credential.
- write_release_state lưu bằng chứng và operation ID.

Không ghi token hoặc response chứa secret. Không cho deploy job chỉ phụ thuộc biến UPLOAD_SUCCESS=true; yêu cầu verification record có digest và endpoint.

## 15. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hành động |
|---|---|---|
| Upload trả 204 nhưng Search không thấy component | Sai repository/filter, visibility delay hoặc query format sai | Query đúng coordinates/repository, kiểm tra API/UI |
| Upload trả 204 nhưng thiếu POM/sources | Multipart fields/asset list chưa đủ | So expected assets với component response |
| Upload trả 403 | Thiếu nx-component-upload hoặc repository edit | Kiểm tra role/privilege và hosted type |
| Upload thành công nhưng consumer 404 | Hosted chưa nằm trong group, sai group endpoint/path | Kiểm tra group members và URL |
| Maven resolve nhầm version | Metadata/version policy hoặc cache | Query metadata/version và consumer cache |
| npm view thấy version nhưng npm pack lỗi | Tarball URL, auth hoặc asset thiếu | Kiểm tra metadata tarball URL và tải trực tiếp |
| Docker push thành công nhưng pull digest khác | Tag thay đổi, multi-arch manifest hoặc endpoint khác | Pin digest và so manifest/index |
| Raw GET được file nhưng hash sai | File bị thay hoặc group trả member khác | Download direct member và consumer group, so checksum |
| Search chỉ có một phần kết quả | Không theo continuationToken | Đọc hết pages tới token null |
| Consumer test 401/403 | Credential/permission chưa đúng | Dùng read-only role thực tế, kiểm tra realm |
| Promotion API timeout | Server đã move nhưng client mất response | Reconcile nguồn/đích trước retry |
| Gate PASS dù Nexus không phản hồi | Script coi UNKNOWN là success | Fail closed và yêu cầu evidence |
| Release dùng lại cùng version | Mutable artifact/redeploy | Enforce immutable version/digest |
| Log CI lộ token | Verbose hoặc in env/config | Redact, rotate secret và kiểm tra access |

### 15.1. Quy trình điều tra

1. Lấy CI run ID, release manifest, repository và artifact identity.
2. Lưu status/response upload đã redacted.
3. Query Search/Components/Assets API theo coordinates cụ thể.
4. Kiểm tra toàn bộ pagination.
5. Đối chiếu asset list và checksum.
6. Test download bằng consumer identity qua endpoint production dự kiến.
7. Kiểm tra group membership, repository online state và policy/quarantine.
8. Nếu staging, kiểm tra tag/build và vị trí component trước/sau promotion.
9. Phân loại lỗi publish, verification, integrity, authorization hoặc routing.
10. Chỉ retry hoặc promote sau khi trạng thái được reconcile.

## 16. Bài thực hành: release gate cho bốn format

### Bài A — Maven component

1. Build JAR và POM.
2. Tạo manifest có groupId/artifactId/version và SHA-256.
3. Upload vào Maven hosted.
4. Xác minh status upload theo endpoint contract.
5. Search component và kiểm tra JAR/POM.
6. Download qua Maven group bằng consumer credential.
7. So SHA-256 và cho gate PASS.

### Bài B — npm package

1. Build package với name/version cố định.
2. Publish vào npm hosted.
3. Chạy npm view qua npm group.
4. Dùng npm pack tải tarball.
5. Kiểm tra package name/version và integrity.
6. Chỉ deploy nếu tarball và metadata khớp.

### Bài C — Docker image

1. Build image từ commit cụ thể.
2. Push tag candidate vào Docker hosted.
3. Lấy manifest digest.
4. Pull qua Docker group.
5. So RepoDigests với manifest.
6. Gắn release metadata/tag và promote theo workflow hỗ trợ.
7. Deploy theo digest, không chỉ theo mutable tag.

### Bài D — Raw release

1. Tạo archive, manifest và SHA256SUMS.
2. Upload vào Raw hosted.
3. GET/HEAD qua Raw consumer/group endpoint.
4. Download archive và manifest.
5. Xác minh SHA-256, file size và version trong manifest.
6. Chặn deploy nếu asset bắt buộc thiếu hoặc hash khác.

### Bài E — Mô phỏng lỗi response

1. Làm client timeout sau khi server nhận upload.
2. Không upload lại ngay.
3. Query Nexus theo release identity.
4. Download artifact và so digest.
5. Đánh dấu verified nếu khớp; nếu khác, tạo conflict.
6. Mô phỏng promotion timeout và reconcile source/destination.

### Tiêu chí PASS

| Tiêu chí | PASS khi... |
|---|---|
| Identity | Coordinates/path/tag/version khớp manifest |
| Publish | Status đúng contract endpoint |
| Repository | Component nằm trong hosted target |
| Assets | Tất cả file cần thiết tồn tại |
| Metadata | Commit, pipeline ID, tag/provenance đúng |
| Integrity | Download hash/digest khớp |
| Consumer | Resolve/pull/download qua endpoint thật |
| Security | Scan/approval đạt |
| Promotion | Chỉ move sau verified/approved |
| Recovery | Timeout được reconcile trước retry |

## 17. Câu hỏi tự kiểm tra

1. **HTTP 204 từ Components API nghĩa là gì?** Upload request được chấp nhận và response không có body; cần verify repository state tiếp.
2. **Vì sao upload thành công chưa đủ cho deployment?** Có thể thiếu asset, sai metadata, sai bytes hoặc consumer không truy cập được.
3. **Component và asset khác nhau gì?** Component là package identity; asset là file thuộc component.
4. **Vì sao cần test qua group endpoint?** Consumer thường dùng group/registry URL thay hosted publish URL.
5. **Vì sao hash phải tính từ bytes tải về?** Để chứng minh đúng bytes consumer nhận.
6. **Checksum chứng minh provenance không?** Không; cần source/build identity và attestation đáng tin.
7. **Docker nên pin gì khi deploy?** Manifest digest, đặc biệt với tag có thể thay đổi.
8. **Nexus pagination kết thúc khi nào?** continuationToken null.
9. **Nếu upload timeout nhưng component đã có thì làm gì?** Reconcile metadata và digest, không upload lại mù.
10. **Staging giải quyết điều gì?** Cô lập release candidate và chuyển component giữa hosted stages sau quality gates.
11. **Có thể promotion mọi format/repository tùy ý không?** Không; kiểm tra entitlement, format và API hỗ trợ.
12. **Ai nên chạy consumer verification?** Identity read-only tương đương deployment consumer.
13. **Nếu Search chỉ trả trang đầu thì sao?** Tiếp tục theo continuationToken tới null.
14. **UNKNOWN verification có được coi là PASS không?** Không; fail closed.
15. **Điều kiện cuối để deploy là gì?** Identity, assets, metadata, integrity, consumer access, security và approval đều đạt.

## Tài liệu tham khảo chính thức

- [Sonatype – Components API](https://help.sonatype.com/en/components-api.html): upload component, fields theo format, response 204 và endpoints component.
- [Sonatype – Uploading Components](https://help.sonatype.com/en/uploading-components.html): privilege, hosted-only upload và kiểm tra kết quả.
- [Sonatype – Assets API](https://help.sonatype.com/en/assets-api.html): tìm asset, metadata và pagination.
- [Sonatype – Search API](https://help.sonatype.com/en/search-api.html): tìm component/asset và query.
- [Sonatype – Pagination](https://help.sonatype.com/en/pagination.html): continuationToken.
- [Sonatype – Staging](https://help.sonatype.com/en/staging.html): build tags và move/promote giữa hosted repositories.
- [Sonatype – Staging Concepts](https://help.sonatype.com/en/staging-concepts.html): lifecycle, group endpoints và promotion do CI điều phối.
- [Sonatype – Automation](https://help.sonatype.com/en/automation.html): REST API, Tagging API và workflow CI/CD.
- [Sonatype – Component Lifecycle Best Practices](https://help.sonatype.com/en/component-lifecycle-best-practices.html): staging, tagging, metadata và cleanup.

*Repository, hostname, coordinates, version, digest và CI run trong ví dụ là minh họa. Endpoint schema, response status, format fields, Staging entitlement và behavior phải được xác minh bằng OpenAPI của đúng Nexus instance. Đây là thiết kế release gate; cần test bằng credential, endpoint và package manager thực tế trước khi áp dụng production.*
