# Lưu deployment id, checksum và kết quả thẩm định để truy vết

Một pipeline phát hành thư viện JVM không nên kết thúc ở dòng **BUILD SUCCESS**. Khi có sự cố sau release, nhóm cần trả lời được: source commit nào đã tạo ra artifact, build chạy bằng workflow và toolchain nào, file nào đã được upload, checksum của từng file là gì, Central Publisher Portal tạo deployment ID nào, validation trả kết quả gì, ai phê duyệt publish và consumer đã kiểm tra release ra sao.

Những dữ liệu đó tạo thành **release evidence** (bằng chứng phát hành). Bằng chứng phải liên kết được source, build, artifact, deployment và kết quả thẩm định bằng các định danh ổn định. Nếu chỉ lưu log CI hoặc chỉ lưu deployment ID, nhóm sẽ thiếu dữ liệu để xác định binary nào đã được phát hành và có thể tái dựng quá trình khi điều tra.

Bài học thuộc chương **Tích hợp CI/CD** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**. Nội dung hướng dẫn thiết kế release record, tính và xác minh checksum, lưu deployment ID, thu thập kết quả Portal/CI, gắn provenance và bảo quản bằng chứng qua nhiều job.

## 1. Mục tiêu của một release evidence record

Mỗi lần phát hành cần có một record gắn với đúng một lần chạy release và đúng nội dung artifact. Ví dụ GAV:

~~~text
com.acme.platform:retry-client:1.6.0
~~~

Một record tối thiểu cần trả lời được các câu hỏi sau:

| Nhóm dữ liệu | Thông tin cần lưu | Dùng để làm gì |
| --- | --- | --- |
| Source | Repository, commit SHA, tag, nhánh và trạng thái working tree | Xác định source đã tạo release. |
| Build | Workflow/job/run ID, thời gian, builder/runner, JDK, Maven/Gradle và plugin version | Tái dựng môi trường và quy trình build. |
| Coordinates | groupId, artifactId, version, classifier và extension | Xác định chính xác các component được phát hành. |
| Artifact | Đường dẫn, kích thước, SHA-256, chữ ký và fingerprint khóa ký | Xác minh byte của file và nguồn ký. |
| Bundle | Tên file archive, kích thước, SHA-256 và file manifest bên trong | Xác định đúng archive đã gửi Portal. |
| Portal | Deployment ID, deployment name, publishing type, thời điểm upload và PURLs | Liên kết build với deployment trên Central. |
| Validation | Trạng thái Portal, lỗi validation, báo cáo CI và kết quả policy check | Chứng minh release đã qua những kiểm tra nào. |
| Approval | Người/role phê duyệt, thời điểm, quyết định và tham chiếu change/release ticket | Truy vết quyết định phát hành. |
| Publication | Trạng thái PUBLISHED, thời điểm kiểm tra và URL repository | Xác nhận release đã được phân phối. |
| Consumer | Maven/Gradle, JDK, dependency tree và kết quả smoke test | Xác nhận một consumer độc lập dùng được artifact. |

Không phải mọi trường đều có thể lấy từ một API duy nhất. Source/build metadata đến từ CI; checksum đến từ file thực tế; deployment ID và state đến từ Central Publisher Portal; approval đến từ hệ thống phê duyệt; consumer test đến từ job hậu kiểm. Pipeline phải tổng hợp các nguồn này thành một record nhất quán.

## 2. Phân biệt các loại bằng chứng

Các loại dữ liệu sau có quan hệ với nhau nhưng không thay thế nhau:

| Bằng chứng | Xác nhận điều gì? | Không tự chứng minh điều gì? |
| --- | --- | --- |
| Deployment ID | Portal đã tạo một deployment để theo dõi. | Không chứng minh bundle đã validation hoặc đã publish. |
| Deployment state | Trạng thái xử lý hiện tại của Portal. | Không chứng minh source commit hay byte cụ thể nếu không gắn với checksum/build record. |
| Checksum SHA-256 | File hiện tại có cùng digest với file đã được ghi nhận. | Không xác nhận ai tạo file hoặc file có an toàn không. |
| Chữ ký GPG/PGP | Nội dung khớp với chữ ký được tạo bằng khóa tương ứng. | Không tự xác nhận danh tính khóa nếu fingerprint chưa được tin cậy; không chứng minh mã không có lỗi. |
| Build provenance/attestation | Liên kết artifact digest với source, builder và quy trình build được mô tả. | Không bảo đảm source hoặc builder không bị xâm nhập. |
| CI test/scanner report | Các kiểm tra cụ thể đã chạy và có kết quả được lưu. | Không chứng minh mọi tình huống đều đã được kiểm tra. |
| Approval record | Người có thẩm quyền đã đưa ra quyết định theo quy trình. | Không thay thế validation kỹ thuật hoặc consumer test. |
| Consumer test | Một môi trường độc lập đã resolve và sử dụng artifact theo kịch bản đã thử. | Không chứng minh mọi hệ điều hành/JDK/cấu hình đều tương thích. |

Một release record đáng tin cậy kết hợp các bằng chứng này và chỉ rõ nguồn của từng kết quả. Ví dụ PUBLISHED là trạng thái Portal; tests=PASSED là kết quả CI; signatureVerified=true là kết quả kiểm tra GPG của pipeline.

## 3. Tạo định danh duy nhất cho lần phát hành

Deployment ID do Central Publisher Portal trả về là khóa liên kết quan trọng nhất giữa CI và Portal. Khi upload bundle qua Publisher API, endpoint trả về deployment ID dưới dạng text. Lưu ID ngay sau khi nhận được, trước khi chuyển sang polling hoặc job phê duyệt.

Một release record nên chứa cả:

- **GAV/PURLs:** định danh các component bên trong bundle.
- **Source commit:** commit SHA đã được build.
- **CI run ID:** định danh lần chạy release.
- **Deployment ID:** định danh deployment trên Central Portal.
- **Bundle SHA-256:** digest của archive chính xác đã upload.

Deployment name nên dễ đọc và có thể chứa GAV cùng CI run ID, ví dụ:

~~~text
retry-client-1.6.0-run-8421
~~~

Deployment name là nhãn để con người tìm trong Portal; nó không thay thế deployment ID và không phải cơ chế chống upload trùng. Một lần retry có thể tạo deployment khác dù dùng cùng tên.

Với multi-module release, một deployment có thể chứa nhiều component. Lưu toàn bộ PURLs hoặc danh sách GAV thay vì chỉ lưu artifactId của module chính. Nếu có BOM, parent POM và nhiều JAR, record phải phản ánh tất cả component đã gửi.

## 4. Tính checksum cho bundle và từng artifact

Tính digest sau khi artifact đã được build, ký và đóng gói hoàn chỉnh. Nếu thay đổi một byte sau khi tính checksum, phải tính lại digest và tạo lại release evidence tương ứng.

### Checksum của bundle

Với workflow upload bundle ZIP:

~~~bash
sha256sum build/central-bundle.zip \
  > release-evidence/central-bundle.sha256
~~~

Lưu cả:

- Tên và kích thước bundle.
- SHA-256 của bundle.
- Thời điểm tính digest.
- Commit/run ID tạo bundle.
- Đường dẫn file evidence.

Đây là digest của archive được upload. Nếu dùng Maven plugin tự upload và không có archive đầu ra được giữ lại, hãy ghi checksum cho từng artifact trước khi plugin gửi; nếu plugin có tạo bundle file để lưu, hãy băm đúng file bundle đó.

### Checksum từng file trong Maven Repository Layout

Giả sử các file cuối cùng đã được stage trong thư mục **build/central-staging/**:

~~~bash
mkdir -p release-evidence

(
  cd build/central-staging
  find . -type f -print0 | sort -z | xargs -0 sha256sum
) > release-evidence/artifacts.sha256
~~~

Manifest này ghi digest của từng file trong cây staging, bao gồm POM, JAR, Sources/Javadoc và các file chữ ký/checksum hiện có. Đây là file evidence nội bộ, không phải một checksum sidecar cần upload vào Maven Central.

Kiểm tra lại sau khi copy hoặc khôi phục artifact:

~~~bash
(
  cd build/central-staging
  sha256sum --check ../../release-evidence/artifacts.sha256
)
~~~

Đường dẫn tương đối trong file checksum phải khớp với thư mục dùng để chạy sha256sum --check. Nếu lưu evidence ở vị trí khác, điều chỉnh working directory hoặc tạo lại file checksum từ root staging phù hợp.

Trên Windows PowerShell có thể tính digest cho từng file:

~~~powershell
Get-FileHash .\build\central-bundle.zip -Algorithm SHA256
Get-FileHash .\build\central-staging\com\acme\platform\retry-client\1.6.0\retry-client-1.6.0.jar -Algorithm SHA256
~~~

### Phân biệt checksum nội bộ và checksum sidecar của Central

Theo requirements hiện hành của Sonatype:

- File triển khai cần checksum .md5 và .sha1.
- .sha256 và .sha512 được hỗ trợ, không bắt buộc theo danh sách hiện hành.
- File triển khai cần chữ ký GPG/PGP .asc.
- File .asc không cần checksum sidecar; file checksum không cần chữ ký .asc.

Trong release evidence nội bộ, nên ghi SHA-256 của bundle và artifact để đối chiếu mạnh hơn. Không suy ra checksum nội bộ thay thế cho sidecar theo yêu cầu Central; hai mục đích lưu trữ khác nhau. Cũng không xem SHA-256 là bằng chứng danh tính người phát hành: checksum chỉ đối chiếu byte.

## 5. Xác minh chữ ký và ghi fingerprint khóa

Trước khi upload, pipeline cần kiểm tra chữ ký của các file cần ký. Ví dụ:

~~~bash
gpg --verify \
  build/central-staging/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar.asc \
  build/central-staging/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar
~~~

Đối chiếu fingerprint của public key với giá trị đã xác minh qua kênh tin cậy. Ghi vào manifest:

- Fingerprint đầy đủ của khóa/subkey ký.
- Kết quả xác minh từng artifact.
- Phiên bản GnuPG và thời điểm xác minh.
- Nguồn tham chiếu fingerprint hoặc key policy.

Không chỉ ghi signature=OK; phải biết chữ ký nào được kiểm tra và khóa nào tạo ra chữ ký. Nếu key hết hạn/thu hồi hoặc fingerprint chưa được xác minh, đưa kết quả vào trạng thái cần điều tra theo chính sách của tổ chức.

Private key, passphrase và Central user token không được ghi vào release manifest, checksum file, artifact hoặc log. Chỉ ghi fingerprint công khai và tham chiếu secret/key identifier nếu chính sách cho phép.

## 6. Lưu deployment ID ngay sau upload

Publisher API nhận một bundle archive qua POST multipart/form-data. Với user token đã được đưa vào biến môi trường an toàn, một request mẫu:

~~~bash
set +x

deployment_id="$(
  curl --fail --silent --show-error \
    --request POST \
    --header "Authorization: Bearer $CENTRAL_AUTH" \
    --form "bundle=@build/central-bundle.zip;type=application/octet-stream" \
    "https://central.sonatype.com/api/v1/publisher/upload?name=retry-client-1.6.0-run-8421&publishingType=USER_MANAGED"
)"

test -n "$deployment_id"
printf '%s\n' "$deployment_id" \
  > release-evidence/deployment-id.txt

printf 'deployment_id=%s\n' "$deployment_id" \
  >> "$GITHUB_OUTPUT"
~~~

Ví dụ này dùng USER_MANAGED, nên deployment sẽ cần người có quyền publish sau khi validation đạt. Nếu dùng AUTOMATIC, Portal tự publish sau validation. Chọn publishingType theo chính sách approval, không chỉ theo sự tiện lợi của pipeline.

CENTRAL_AUTH là giá trị Bearer đã tạo từ Central Portal user token theo hướng dẫn Sonatype. Không echo biến, không bật set -x, không dùng curl -v trong job có secret. Deployment ID không phải credential, nhưng vẫn cần lưu đúng release để truy vết.

### Không làm mất ID giữa các job

Trong một workflow, có thể truyền ID qua job output hoặc file artifact. Khi workflow bị hủy hoặc job kế tiếp chạy ở runner khác, file trên filesystem của runner cũ có thể không còn.

Các cách lưu:

| Phạm vi | Cách lưu phù hợp |
| --- | --- |
| Giữa các step cùng job | File trong workspace hoặc step output. |
| Giữa các job cùng workflow | Job output, workflow artifact hoặc release evidence package. |
| Giữa các workflow/lần retry | Evidence store có thể truy cập bằng GAV, commit và CI run ID. |
| Lưu audit dài hạn | Object storage/release registry append-only hoặc kho hồ sơ phát hành của tổ chức. |

Không chỉ dựa vào log console. Log có thể bị cắt, hết retention hoặc không có quyền truy cập sau khi job kết thúc.

## 7. Lưu kết quả validation và trạng thái publication

Sau upload, dùng deployment ID để truy vấn trạng thái:

~~~bash
curl --fail --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$CENTRAL_DEPLOYMENT_ID" \
  > release-evidence/portal-status.json
~~~

Response status có thể chứa:

- deploymentId
- deploymentName
- deploymentState
- purls
- errors khi deployment gặp lỗi

Các trạng thái Portal gồm:

| State | Ý nghĩa đối với release evidence |
| --- | --- |
| PENDING | Portal đã nhận deployment và đang chờ xử lý. |
| VALIDATING | Portal đang thẩm định bundle. |
| VALIDATED | Bundle đã qua validation; nếu USER_MANAGED còn chờ publish thủ công. |
| PUBLISHING | Portal đang phân phối deployment. |
| PUBLISHED | Portal xác nhận deployment đã được upload lên Maven Central. |
| FAILED | Deployment gặp lỗi; lưu trường errors và bằng chứng liên quan. |

Lưu status response với thời điểm truy vấn, ví dụ **portal-status-2026-11-30T10-25-00Z.json**. Nếu lưu nhiều lần, không ghi đè response trước đó; giữ lịch sử để thấy trạng thái chuyển từ VALIDATING sang VALIDATED rồi PUBLISHING/PUBLISHED.

VALIDATED và PUBLISHED không phải cùng một kết quả. Với USER_MANAGED, lưu thêm approval record và request publish. Nếu FAILED, giữ errors, bundle và log; không drop deployment trước khi quyết định có cần Central Support điều tra.

Status endpoint là ảnh chụp trạng thái deployment, không nên mặc định nó chứa toàn bộ báo cáo validation chi tiết. Khi Portal UI hiển thị thông tin validation hoặc lỗi cụ thể, lưu thêm nội dung/bản xuất báo cáo hoặc tham chiếu có thể truy cập tới deployment đó. Với FAILED, giữ nguyên trường errors từ API; với VALIDATED, ghi nhận trạng thái đã đạt và bằng chứng review/approval tương ứng. Không tự tạo kết quả PASS cho một kiểm tra mà API hoặc job chưa thực hiện.

### Lưu kết quả thẩm định từ nhiều lớp

Một record có thể chia kết quả thành các nhóm:

| Nhóm | Ví dụ trường | Nguồn |
| --- | --- | --- |
| Build | compile, unitTests, integrationTests | Maven/Gradle và test runner |
| Package | pomMetadata, sourcesJar, javadocJar, bundleLayout | Build validation script |
| Integrity | sha256, gpgSignature, keyFingerprint | SHA-256 tool và GnuPG |
| Security | dependencyScan, secretScan, licenseCheck, sbom | Scanner và policy engine |
| Portal | deploymentState, portalErrors, purls | Publisher API/Portal |
| Approval | approvalState, approver, approvedAt | Release approval system |
| Consumer | mavenResolve, gradleResolve, smokeTest | Job hậu kiểm độc lập |

Không gom tất cả vào một trường passed=true. Nếu security scan đạt nhưng Portal validation chưa chạy, release chưa thể được mô tả là đã qua mọi kiểm tra.

## 8. Tạo release manifest có cấu trúc

Dùng một manifest JSON hoặc định dạng tương đương để các job và hệ thống audit đọc được. Ví dụ rút gọn:

~~~json
{
  "schemaVersion": 1,
  "serviceName": "DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL",
  "release": {
    "coordinates": [
      {
        "groupId": "com.acme.platform",
        "artifactId": "retry-client",
        "version": "1.6.0"
      }
    ],
    "sourceCommit": "4b6c2d1f...",
    "sourceTag": "v1.6.0",
    "ciRunId": "8421"
  },
  "build": {
    "workflow": "release.yml",
    "builder": "github-actions",
    "jdk": "17",
    "maven": "3.9.x",
    "plugin": "central-publishing-maven-plugin"
  },
  "bundle": {
    "file": "central-bundle.zip",
    "sha256": "REPLACE_WITH_REAL_SHA256",
    "sizeBytes": 1234567
  },
  "artifacts": [
    {
      "path": "com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar",
      "sha256": "REPLACE_WITH_REAL_SHA256",
      "signaturePath": "retry-client-1.6.0.jar.asc",
      "signingFingerprint": "FULL_PUBLIC_KEY_FINGERPRINT"
    }
  ],
  "checks": {
    "unitTests": "PASSED",
    "integrationTests": "PASSED",
    "pomMetadata": "PASSED",
    "checksums": "PASSED",
    "gpgSignatures": "PASSED",
    "dependencyScan": "PASSED",
    "portalValidation": "PASSED",
    "consumerSmokeTest": "PASSED"
  },
  "portal": {
    "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
    "deploymentName": "retry-client-1.6.0-run-8421",
    "publishingType": "USER_MANAGED",
    "deploymentState": "PUBLISHED",
    "statusResponse": "portal-status.json",
    "purls": [
      "pkg:maven/com.acme.platform/retry-client@1.6.0"
    ]
  },
  "approval": {
    "state": "APPROVED",
    "approver": "release-manager",
    "approvedAt": "2026-11-30T10:20:00Z"
  },
  "consumerVerification": {
    "maven": "PASSED",
    "gradle": "PASSED",
    "verifiedAt": "2026-11-30T10:35:00Z"
  }
}
~~~

Các giá trị REPLACE_WITH_REAL_SHA256, fingerprint, commit và deployment ID trong ví dụ chỉ là placeholder/minh họa. Pipeline phải tạo manifest từ dữ liệu thực của lần chạy; không copy giá trị mẫu vào release record.

Nên bổ sung các trường:

- URL tới build log, test report, SBOM, scan report và attestation.
- Thời điểm UTC và timezone rõ ràng.
- Phiên bản tool và workflow commit SHA.
- Danh sách tất cả component trong multi-module release.
- Lịch sử các lần poll trạng thái và validation error nếu có.
- Digest của chính manifest cuối cùng nếu record được ký hoặc lưu trong hệ thống audit độc lập.

## 9. Gắn build provenance với digest của artifact

Checksum liên kết record với byte của file. Build provenance bổ sung thông tin file được tạo ra từ source nào, bởi builder/workflow nào và trong lần chạy nào.

Một provenance record nên gắn subject digest với:

- Repository và commit source.
- Tag hoặc release ref.
- Builder identity.
- Workflow file và revision.
- Build parameters/toolchain.
- Dependency đầu vào đã resolve nếu có.
- Artifact digest được tạo ra.

Với GitHub Actions, artifact attestation có thể tạo provenance cho binary hoặc bundle. Ví dụ workflow cần các quyền:

~~~yaml
permissions:
  contents: read
  id-token: write
  attestations: write
~~~

Sau bước build bundle, thêm step:

~~~yaml
- name: Attest release bundle
  uses: actions/attest@v4
  with:
    subject-path: build/central-bundle.zip
~~~

Attestation được liên kết với digest của bundle. Có thể xác minh bằng GitHub CLI:

~~~bash
gh attestation verify \
  build/central-bundle.zip \
  -R ORG/REPOSITORY
~~~

Thay ORG/REPOSITORY bằng repository thực tế. Khi review, xác minh repository/workflow signer identity và predicate type phù hợp; không chỉ kiểm tra rằng có file attestation.

Artifact attestation và GPG/PGP signature phục vụ mục đích khác nhau:

- GPG/PGP signature là chữ ký của các file được đưa vào Maven Central theo yêu cầu repository.
- Attestation mô tả nguồn gốc và cách build artifact theo một predicate, gắn với digest.
- Release manifest liên kết deployment ID, checksum, kết quả thẩm định và các tham chiếu evidence.

GitHub docs nêu artifact attestations cho repository private/internal cần GitHub Enterprise Cloud; với repository public, tính năng có sẵn theo các plan hiện hành. Nếu nền tảng CI không hỗ trợ attestation, vẫn lưu source commit, builder, workflow, digest và provenance trong evidence record theo định dạng được tổ chức chấp nhận.

## 10. Tổ chức pipeline theo các điểm lưu bằng chứng

Một luồng release có thể chia thành các stage sau:

~~~mermaid
flowchart TD
    A[Checkout tag và ghi commit] --> B[Build và test]
    B --> C[Tạo POM, JAR, sources và Javadoc]
    C --> D[Ký artifact và xác minh fingerprint]
    D --> E[Tạo checksum và bundle]
    E --> F[Tạo manifest ban đầu và attestation]
    F --> G[Upload bundle lên Central Portal]
    G --> H[Lưu deployment ID ngay lập tức]
    H --> I[Poll Portal status và lưu response]
    I --> J{Portal state}
    J -- VALIDATING --> I
    J -- FAILED --> K[Lưu errors và giữ evidence]
    J -- VALIDATED --> L[Approval nếu USER_MANAGED]
    L --> M[Publish]
    M --> I
    J -- PUBLISHING --> I
    J -- PUBLISHED --> N[GET artifact và consumer test]
    N --> O[Cập nhật manifest cuối và release record]
    O --> P[Lưu evidence bền vững]
~~~

Các điểm lưu quan trọng:

1. **Sau build:** commit, run ID, toolchain, test reports.
2. **Sau package/sign:** danh sách file, GAV, checksum, chữ ký và fingerprint.
3. **Sau upload:** deployment ID, deployment name, bundle SHA-256 và thời điểm upload.
4. **Sau mỗi lần poll:** Portal status response và thời điểm quan sát.
5. **Sau approval:** approver, decision, timestamp và ticket.
6. **Sau PUBLISHED:** URL artifact, checksum tải lại, consumer test.
7. **Khi kết thúc:** manifest hoàn chỉnh và vị trí evidence archive.

Mỗi stage nên append evidence hoặc tạo file mới theo timestamp, không ghi đè mất lịch sử. Khi manifest thay đổi từ VALIDATED sang PUBLISHED, giữ snapshot trạng thái trước đó để có thể tái dựng chuỗi sự kiện.

## 11. Ví dụ tích hợp với GitHub Actions

Đoạn workflow dưới đây minh họa các bước cốt lõi; cần điều chỉnh đường dẫn bundle, cách lấy token, build command và kho evidence theo repository thực tế.

~~~yaml
name: Maven Central Release Evidence

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read
  id-token: write
  attestations: write

jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout release tag
        uses: actions/checkout@v4

      - name: Build and verify
        run: mvn -B -ntp clean verify

      - name: Prepare release bundle
        run: ./scripts/create-central-bundle.sh

      - name: Create checksums
        shell: bash
        run: |
          set -euo pipefail
          mkdir -p release-evidence
          sha256sum build/central-bundle.zip \
            > release-evidence/central-bundle.sha256
          (
            cd build/central-staging
            find . -type f -print0 | sort -z | xargs -0 sha256sum
          ) > release-evidence/artifacts.sha256

      - name: Attest release bundle
        uses: actions/attest@v4
        with:
          subject-path: build/central-bundle.zip

      - name: Upload to Central Publisher Portal
        id: upload
        shell: bash
        env:
          CENTRAL_AUTH: ${{ secrets.CENTRAL_AUTH }}
        run: |
          set -euo pipefail
          set +x
          deployment_id="$(
            curl --fail --silent --show-error \
              --request POST \
              --header "Authorization: Bearer $CENTRAL_AUTH" \
              --form "bundle=@build/central-bundle.zip;type=application/octet-stream" \
              "https://central.sonatype.com/api/v1/publisher/upload?name=release-$GITHUB_RUN_ID&publishingType=USER_MANAGED"
          )"
          test -n "$deployment_id"
          printf '%s\n' "$deployment_id" \
            > release-evidence/deployment-id.txt
          printf 'deployment_id=%s\n' "$deployment_id" \
            >> "$GITHUB_OUTPUT"

      - name: Save initial evidence
        uses: actions/upload-artifact@v4
        with:
          name: release-evidence
          path: release-evidence/
~~~

Đây là skeleton để minh họa luồng. CENTRAL_AUTH phải được inject từ secret store của CI; không đặt raw token username/password vào YAML hoặc repository. Step upload dùng USER_MANAGED, nên workflow cần approval gate và bước publish riêng sau khi Portal trả VALIDATED. Nếu chọn AUTOMATIC, cập nhật publishingType và vẫn phải theo dõi tới PUBLISHED.

Để polling ở job khác, truyền deployment_id qua job output hoặc lưu file evidence làm workflow artifact. Khi job bị hủy sau upload, phải tra cứu deployment đã tạo bằng ID/name trước khi thử upload lại. Với hệ thống cần audit dài hạn, sao chép evidence từ workflow artifact sang release registry hoặc object store có retention phù hợp; workflow artifact không nên là bản lưu duy nhất.

## 12. Xử lý timeout, retry và trạng thái không xác định

Một lỗi thường gặp là upload đã thành công nhưng runner timeout trước khi lưu deployment ID hoặc trước khi nhận được response. Nếu pipeline lập tức chạy lại upload, có thể tạo deployment thứ hai cho cùng bundle.

Quy tắc xử lý:

| Tình huống | Cách xử lý |
| --- | --- |
| Upload trả deployment ID | Lưu ID ngay vào file và workflow output. |
| Upload timeout, không có response body | Tra cứu Deployments theo tên/thời điểm; xác định upload có được tiếp nhận chưa trước khi retry. |
| Có ID, status là PENDING/VALIDATING | Giữ ID và tiếp tục poll; không upload lại. |
| Status là VALIDATED, publishingType USER_MANAGED | Lưu validation response, chờ approval rồi publish đúng deployment ID. |
| Status là PUBLISHING | Tiếp tục theo dõi; chưa kết luận publish hoàn tất. |
| Status là PUBLISHED | Lưu response cuối, thực hiện direct GET và consumer test. |
| Status là FAILED | Lưu errors, bundle digest, logs và reports; điều tra trước khi tạo deployment mới. |
| Status API tạm lỗi | Retry status query có backoff; lỗi truy vấn không làm thay đổi deployment state. |

Nếu status API trả FAILED, ghi nguyên nội dung errors vào evidence, đồng thời phân loại lỗi upload, validation, quyền namespace hoặc publishing. Không chỉ lưu chuỗi deployment failed vì mất thông tin hữu ích để khắc phục.

Nếu client timeout nhưng Portal đã nhận bundle, việc tạo deployment mới có thể dẫn tới duplicate release attempt. Deployment ID là khóa theo dõi; không dùng checksum đơn lẻ để tự suy ra Portal đã tạo hay chưa.

## 13. Lưu trữ evidence an toàn và lâu dài

Release evidence có thể chứa thông tin nội bộ như repository URL, commit, dependency tree, log scanner và tên workflow. Cần đặt quyền truy cập phù hợp nhưng vẫn giữ đủ khả năng kiểm toán.

Khuyến nghị:

- Lưu manifest và báo cáo trong kho append-only hoặc object storage có versioning/retention lock nếu tổ chức hỗ trợ.
- Đặt đường dẫn theo service/GAV/version/commit hoặc deployment ID.
- Không ghi đè manifest đã chốt; tạo revision mới khi bổ sung hậu kiểm.
- Lưu raw Portal status response đã loại bỏ header/credential.
- Giữ bundle đã upload hoặc bản lưu có digest giống hệt bundle upload, nếu chính sách và dung lượng cho phép.
- Lưu build/test/scan reports cùng phiên bản công cụ.
- Đặt retention theo yêu cầu audit và vòng đời support của sản phẩm.
- Phân quyền đọc release evidence; giới hạn quyền sửa/xóa.
- Có thể ký manifest cuối hoặc lưu digest manifest trong hệ thống audit độc lập để phát hiện thay đổi.

Không lưu:

- Central Portal user token, username/password publishing hoặc Authorization header.
- GPG private key, passphrase hoặc private signing material.
- Secret environment dump, file settings.xml có credential.
- Log debug chứa request header nhạy cảm.
- Token của cloud storage hoặc registry.

Deployment ID và checksum thường không phải secret, nhưng chúng là thông tin truy vết của release. Chỉ chia sẻ theo phạm vi cần thiết và tránh đưa toàn bộ thông tin nội bộ lên issue công khai.

## 14. Điều tra sự cố bằng release evidence

Khi consumer báo lỗi ở retry-client:1.6.0, nhóm có thể lần theo chuỗi:

1. Tìm GAV trong release registry.
2. Lấy deployment ID và mở deployment tương ứng trên Central Portal.
3. Đọc status response và thời điểm PUBLISHED.
4. Lấy bundle SHA-256 và so sánh với archive đã lưu.
5. Lấy artifact SHA-256 và so sánh với JAR consumer tải được.
6. Kiểm tra chữ ký và fingerprint khóa ký.
7. Đối chiếu source commit, tag và CI run.
8. Xem test, dependency scan, SBOM và provenance.
9. Xác định consumer dùng đúng GAV, JDK và dependency graph nào.
10. Nếu có sai lệch, mở incident với đầy đủ deployment ID, digest và log liên quan.

Ví dụ phân loại:

| Quan sát | Bằng chứng cần so sánh | Hướng điều tra |
| --- | --- | --- |
| JAR consumer tải khác JAR đã lưu | SHA-256, URL, GAV, cache/proxy | Kiểm tra URL, mirror, proxy và tính toàn vẹn file. |
| GPG verify thất bại | File digest, .asc, key fingerprint | Xác định file bị thay đổi hay dùng nhầm public key. |
| Portal FAILED | Deployment ID, errors, bundle digest | Xem validation error và bundle đã gửi. |
| Test report không khớp commit | CI run, source SHA, workflow ref | Kiểm tra job dùng checkout/tag nào. |
| Release không có provenance | Attestation reference, builder/workflow identity | Xem bước attest có chạy sau build trên đúng artifact không. |
| BOM trỏ sai module version | BOM POM, component POM, consumer dependency tree | Kiểm tra release matrix và dependency management. |

Checksum giúp xác định file có giống file đã ghi nhận không; provenance giúp liên kết file với build; deployment ID giúp tìm trạng thái Portal; validation/test evidence giải thích những kiểm tra đã thực hiện. Khi ghép các dữ liệu này, nhóm có thể điều tra từ một báo cáo lỗi của consumer trở lại đúng lần build và lần publish.

## 15. Bài thực hành: truy vết một release bị nghi sai artifact

Nhóm Acme phát hành com.acme.platform:retry-client:1.6.0. Hai ngày sau, consumer báo JAR tải từ một mirror có hành vi khác với bản nhóm đã test.

Release record cho biết:

~~~text
Source commit:       4b6c2d1f...
CI run:              8421
Deployment ID:       28570f16-da32-4c14-bd2e-c1acc0782365
Portal state:        PUBLISHED
Bundle SHA-256:      8a1f... (rút gọn)
Artifact SHA-256:    6d2e... (rút gọn)
GPG fingerprint:    A1B2... (rút gọn)
Consumer test:       PASSED
~~~

Consumer tính được SHA-256 của JAR tải từ mirror và thấy khác digest trong release record. Portal vẫn báo PUBLISHED.

**Câu hỏi:**

1. PUBLISHED có chứng minh mirror đang trả đúng byte đã phát hành không?
2. Bằng chứng nào cần so sánh trước?
3. Nếu JAR từ Maven Central trực tiếp khớp digest nhưng mirror khác, nên điều tra đâu?
4. Nếu JAR trực tiếp cũng khác digest, cần xác minh gì?
5. Có nên upload lại JAR dưới cùng version 1.6.0 để sửa sai lệch không?

**Hướng giải:**

1. Không. PUBLISHED xác nhận Portal đã phân phối deployment; không xác nhận mọi mirror/cache luôn trả cùng byte tại mọi thời điểm.
2. So sánh digest của bundle lưu, artifact trong bundle, JAR tải trực tiếp từ Central và JAR lấy từ mirror. Kiểm tra đúng GAV/path và thời điểm tải.
3. Kiểm tra mirror cache, proxy, đồng bộ repository, URL rewriting và checksum/signature của file mirror trả về.
4. Xác minh .asc bằng public key có fingerprint tin cậy, đối chiếu file staging/bundle và release manifest, kiểm tra deployment ID/PURLs, build provenance và source commit. Lưu response/log trước khi kết luận.
5. Không. Release trên Central là bất biến. Nếu artifact thực sự có lỗi, phát hành version mới theo chính sách, thông báo người dùng và giữ evidence của version cũ để điều tra.

## 16. Checklist nghiệm thu release evidence

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Source identity | Lưu repository, commit SHA, tag và CI run ID. |
| Build identity | Lưu builder, workflow, JDK, Maven/Gradle và plugin version. |
| Coordinates | Lưu đầy đủ GAV/PURLs cho mọi component trong deployment. |
| Artifact inventory | Có danh sách file, classifier, extension và kích thước. |
| Bundle digest | Có SHA-256 của đúng archive được upload. |
| Artifact digests | Có SHA-256 cho các file đã stage; xác minh lại khi restore/consumer check. |
| Central sidecars | .md5/.sha1 và chữ ký .asc theo requirements; SHA-256/SHA-512 theo chính sách. |
| Signature evidence | Lưu kết quả GPG verify và fingerprint đầy đủ đã tin cậy. |
| Deployment ID | Được ghi ngay sau upload và truyền được qua các job/retry. |
| Portal validation | Lưu status response, thời điểm, PURLs và errors nếu có. |
| Approval | Lưu publishingType, approver, decision và thời điểm. |
| Publication | Có trạng thái PUBLISHED và direct repository verification. |
| CI quality | Lưu test, scan, POM, SBOM và các policy result đã chạy. |
| Provenance | Có attestation/provenance gắn với digest và builder identity nếu nền tảng hỗ trợ. |
| Consumer | Có kết quả Maven/Gradle resolve và smoke test độc lập. |
| Evidence retention | Manifest, bundle, logs và reports nằm trong kho có retention/quyền phù hợp. |
| Secret hygiene | Không có token, Authorization header, private key hoặc passphrase trong evidence. |

Release evidence có giá trị khi mỗi kết quả có thể truy về nguồn, mỗi file có digest, và deployment ID nối được lần chạy CI với trạng thái Central Portal. Kết hợp checksum, chữ ký, provenance, kết quả validation, approval và consumer test sẽ tạo ra một hồ sơ phát hành có thể kiểm tra lại. Khi có sự cố, nhóm có thể xác định chính xác artifact nào được build, artifact nào được upload và những kiểm soát nào đã đạt trước khi release đến tay người dùng.

## Tài liệu chính thức

- [Sonatype – Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — upload bundle, deployment ID, truy vấn status, trạng thái và trường errors.
- [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) — checksum, GPG/PGP signature, POM, Sources và Javadoc requirements.
- [Sonatype – Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — tích hợp Maven với Portal và giới hạn của plugin trong việc tạo prerequisite.
- [GitHub Docs – Using artifact attestations to establish provenance for builds](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations) — quyền workflow, tạo và xác minh artifact attestation.
- [GitHub CLI – gh attestation verify](https://cli.github.com/manual/gh_attestation_verify) — xác minh attestation, signer identity và predicate type.
- [SLSA – Build Provenance](https://slsa.dev/spec/v1.1/provenance) — mô hình provenance, builder, inputs, dependencies và output subjects.
