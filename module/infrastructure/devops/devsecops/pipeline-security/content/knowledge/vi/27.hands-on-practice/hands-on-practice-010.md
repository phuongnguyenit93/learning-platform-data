# Tạo luồng dựng, xác minh digest và chuyển nguyên gói qua các giai đoạn

Một quy trình phát hành an toàn phải chứng minh rằng gói chạy ở production chính là gói đã được tạo bởi builder đáng tin cậy, đã được kiểm tra và đã được phê duyệt. Việc build lại ở staging hoặc production, dùng tag có thể thay đổi, hoặc chỉ so sánh tên phiên bản sẽ làm đứt chuỗi bằng chứng. Một release pipeline tốt tạo artifact một lần, định danh bằng digest, thu thập provenance/SBOM/scan evidence, xác minh chữ ký và policy, rồi chuyển chính artifact đó qua các registry hoặc environment mà không thay đổi nội dung.

Bài thực hành này xây dựng một luồng CI/CD mẫu cho container image. Người học tạo candidate từ source revision đã xác định, ghi lại digest, tạo SBOM và provenance, chạy vulnerability scan, ký và xác minh artifact, sau đó promote cùng digest qua staging và production. Ở mỗi chặng, pipeline kiểm tra rằng subject digest, approval, policy và target vẫn khớp. Nếu registry copy làm thay đổi digest, evidence không còn gắn với cùng subject và luồng phải dừng để đánh giá lại.

Bài học áp dụng cho phạm vi bảo vệ toàn bộ pipeline CI/CD: source và workflow definition, runner, dependency, secret, artifact registry, signing/provenance, security gate và deployment. Mục tiêu không chỉ là làm cho một lệnh build chạy thành công; mục tiêu là tạo một chuỗi bằng chứng có thể kiểm tra, giới hạn quyền của từng job và bảo đảm không có gói nào được triển khai nếu danh tính, digest hoặc quyết định bảo mật không hợp lệ.

## Mục tiêu thực hành

Sau bài thực hành, người học có thể:

- Thiết kế pipeline theo các giai đoạn build, inspect, scan, attest, verify, promote và deploy.
- Pin source revision, workflow revision, dependency và base image theo policy.
- Tạo artifact candidate một lần và ghi nhận digest bất biến.
- Tạo SBOM và provenance tham chiếu đúng subject digest.
- Chạy security scan và xử lý kết quả theo policy.
- Ký và xác minh artifact bằng identity của builder được cho phép.
- Promote nguyên artifact qua candidate, staging và release registry.
- So sánh digest ở nguồn, đích và runtime.
- Tách permission và machine identity theo từng job.
- Dừng pipeline khi evidence thiếu, stale, bị revoke hoặc không khớp.
- Lưu release record đủ để kiểm toán và tái dựng quyết định.

## 1. Kịch bản và kiến trúc lab

### Kịch bản

Một nhóm phát triển service-a. Nhóm cần tạo image cho một commit cụ thể, kiểm tra dependency và vulnerability, chứng minh builder nào tạo image, sau đó triển khai cùng image vào staging và production.

Luồng mong muốn:

1. Source control xác định commit và workflow revision.
2. Build job chạy trên runner phù hợp và chỉ ghi vào candidate repository.
3. Registry trả về digest của image đã push.
4. SBOM, provenance và scan report gắn với digest đó.
5. Signing/verification service kiểm tra builder identity và evidence.
6. Security gate đưa ra quyết định cho digest cụ thể.
7. Release approver duyệt digest, config và environment scope nếu policy yêu cầu.
8. Promotion service chuyển image cùng các referrer/evidence cần thiết sang registry tiếp theo.
9. Destination digest được so sánh với candidate digest.
10. Deployment controller triển khai theo digest, không dùng mutable tag.
11. Runtime inventory xác nhận image digest đang chạy.
12. Audit record liên kết source, build, evidence, approval, promotion và deployment.

### Sơ đồ luồng

~~~mermaid
flowchart TD
    A["Source commit + workflow revision"] --> B["Build job / trusted runner"]
    B --> C["Candidate image + digest"]
    C --> D["SBOM + provenance"]
    C --> E["Vulnerability scan"]
    D --> F["Signature and provenance verification"]
    E --> G["Security gate"]
    F --> G
    G --> H{"Gate passed?"}
    H -- "No" --> X["Block and record evidence"]
    H -- "Yes" --> I["Approval bound to digest and scope"]
    I --> J["Promote same OCI package"]
    J --> K["Compare destination digest"]
    K --> L{"Digest unchanged?"}
    L -- "No" --> X
    L -- "Yes" --> M["Deploy by digest to staging"]
    M --> N["Verify staging runtime"]
    N --> O["Production approval / policy"]
    O --> P["Deploy same digest to production"]
    P --> Q["Verify production runtime + audit"]
~~~

### Thành phần lab

| Thành phần | Vai trò | Quyền tối thiểu |
|---|---|---|
| Source repository | Lưu code và workflow | Build job chỉ đọc revision đã chọn |
| CI orchestrator | Điều phối job và lưu kết quả | Token theo job, không dùng credential dùng chung |
| Build runner | Tạo candidate image | Push candidate, không deploy production |
| Candidate registry | Lưu image build | Build identity chỉ ghi namespace candidate |
| Scanner | Kiểm tra artifact | Đọc digest, ghi report |
| SBOM/provenance producer | Tạo metadata nguồn gốc | Ghi evidence gắn subject digest |
| Signing/verifier | Ký và xác minh | Signing authority tách khỏi build script |
| Approval service | Ghi quyết định | Không có quyền apply deployment |
| Promotion service | Chuyển artifact | Đọc candidate, ghi release namespace |
| Deployment controller | Triển khai image | Apply đúng digest và resource scope |
| Audit store | Lưu sự kiện | Append-only, executor không được xóa |

### Giả định và giới hạn

Các lệnh minh họa dùng OCI container image và các công cụ phổ biến như Docker Buildx, Syft, Grype, Cosign, Crane và kubectl. Có thể thay bằng công cụ tương đương nếu giữ nguyên điều kiện kiểm soát. Phiên bản công cụ và action cần được pin theo baseline của tổ chức.

Thực hành trên registry, cluster và cloud sandbox. Không dùng production credential hoặc dữ liệu thật. Các giá trị example.invalid, tên registry và identity trong bài là placeholder. Thay bằng endpoint và identity thử nghiệm do lab cấp; không đưa secret value vào source, command history hoặc Markdown.

## 2. Chuẩn bị môi trường

### Công cụ và quyền truy cập

Cần có:

- Git client để lấy source revision.
- Docker Buildx hoặc builder tương đương.
- OCI registry sandbox có candidate và release namespace.
- Syft hoặc công cụ SBOM tương đương.
- Grype/Trivy hoặc scanner đã được tổ chức phê duyệt.
- Cosign hoặc signing/verifier tương đương.
- Crane hoặc registry-native promotion tool.
- kubectl và cluster sandbox cho staging/production namespace thử nghiệm.
- jq để đọc build metadata.
- CI workload identity/OIDC hoặc credential ngắn hạn do lab cấp.

Xác minh phiên bản công cụ trước khi thực hành:

~~~bash
git --version
docker buildx version
syft version
grype version
cosign version
crane version
kubectl version --client
jq --version
~~~

Nếu thiếu một công cụ, cài đặt theo nguồn tin cậy và pin version. Không tải binary tùy ý từ job runtime.

### Biến môi trường

Thiết lập các biến không chứa secret:

~~~bash
export SOURCE_REPO="https://example.invalid/org/service-a.git"
export SOURCE_REV="REPLACE_WITH_APPROVED_COMMIT"
export CANDIDATE_IMAGE="registry.example.invalid/candidate/service-a"
export RELEASE_IMAGE="registry.example.invalid/release/service-a"
export CANDIDATE_TAG="lab-run-001"
export RELEASE_TAG="1.0.0-lab"
export EXPECTED_BUILDER="https://ci.example.invalid/builders/trusted-release"
export OIDC_ISSUER="https://issuer.example.invalid"
export EXPECTED_IDENTITY="https://ci.example.invalid/org/service-a/workflows/release.yml@refs/heads/main"
export STAGING_NAMESPACE="service-a-staging"
export PRODUCTION_NAMESPACE="service-a-production"
~~~

Kiểm tra biến bắt buộc và xác nhận source revision tồn tại:

~~~bash
test -n "$SOURCE_REV"
test -n "$CANDIDATE_IMAGE"
test -n "$RELEASE_IMAGE"
git ls-remote "$SOURCE_REPO" "$SOURCE_REV"
~~~

Trong lab thực tế, clone repository và checkout đúng commit:

~~~bash
git clone "$SOURCE_REPO" service-a
cd service-a
git checkout --detach "$SOURCE_REV"
test "$(git rev-parse HEAD)" = "$SOURCE_REV"
~~~

Nếu SOURCE_REV là abbreviated SHA, resolve thành full commit SHA trước khi build. Lưu full SHA vào release record. Không build từ nhánh đang di chuyển rồi ghi branch name như thể đó là source identity bất biến.

### Kiểm tra trạng thái repository

~~~bash
git status --short
git rev-parse HEAD
git show -s --format='%H%n%an%n%aI%n%s' HEAD
~~~

Working tree phải sạch hoặc mọi thay đổi cần được commit và review trước. Không đưa file local chưa được review vào build context. Kiểm tra .dockerignore để tránh copy secret, credential file, test fixture nhạy cảm hoặc thư mục không cần thiết vào image.

## 3. Xác định trust boundary và quyền cho từng job

### Phân chia job

| Job | Đầu vào | Đầu ra | Identity |
|---|---|---|---|
| Source validation | Commit/workflow revision | Source validation record | SCM read-only |
| Build | Source và pinned materials | Candidate image/digest | Candidate publisher |
| SBOM/provenance | Digest và build metadata | SBOM/attestation | Evidence writer |
| Scan | Digest | Scan report/decision | Scanner reader |
| Sign/verify | Digest và trusted evidence | Signature/verification result | Signing service |
| Approval | Digest, config, risk summary | Approval record | Authorized approver |
| Promotion | Approved digest | Release repository object | Promotion identity |
| Deploy staging | Approved digest/config | Staging deployment | Staging deploy identity |
| Deploy production | Approved digest/config/approval | Production deployment | Production deploy identity |
| Audit | Events from all stages | Immutable release record | Audit writer |

Một job không nên có toàn bộ quyền của pipeline. Build identity không cần production access; scanner không cần quyền sửa artifact; approver không cần credential để deploy; deploy identity không cần quyền ghi registry hoặc thay policy.

### Permission theo job

Áp dụng các nguyên tắc:

- Mặc định read-only.
- Chỉ job build có quyền push candidate.
- Chỉ signing service có quyền sử dụng signing authority.
- Chỉ promotion service có quyền ghi release namespace.
- Chỉ deployment identity có quyền apply resource trong namespace được chỉ định.
- Token có audience, scope và TTL cụ thể.
- Không chia sẻ credential qua artifact, cache hoặc workspace.
- Không để untrusted pull request nhận secret hoặc release identity.
- Required policy được enforce ngoài workflow mà proposer có thể sửa.

### Approval không thay thế enforcement

Workflow có thể hiển thị một bước manual approval, nhưng deployment API vẫn phải kiểm tra approval payload, digest, scope và expiry. Nếu người dùng có thể gọi API hoặc GitOps controller theo đường khác mà không qua gate, approval step chỉ là giao diện.

## 4. Build candidate đúng một lần

### Build từ source revision đã pin

Đặt tag candidate duy nhất cho run, nhưng sử dụng digest làm định danh thực tế:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=max \
  --sbom=true \
  --push \
  --metadata-file build-metadata.json \
  --tag "$CANDIDATE_IMAGE:$CANDIDATE_TAG" \
  .
~~~

Lệnh này yêu cầu builder tạo provenance/SBOM metadata theo khả năng của Buildx và push image vào candidate registry. Trong môi trường tổ chức, xác minh builder đang dùng là builder được quản lý và metadata được tạo bởi control plane tin cậy.

Đọc digest do builder trả về:

~~~bash
DIGEST="$(jq -r '."containerimage.digest"' build-metadata.json)"
test -n "$DIGEST"
case "$DIGEST" in
  sha256:*) ;;
  *) echo "Invalid image digest"; exit 1 ;;
esac
printf 'Candidate subject: %s@%s\n' "$CANDIDATE_IMAGE" "$DIGEST"
~~~

Không lấy digest bằng cách suy ra từ tag hoặc bằng cách build lại image ở job sau. Digest phải đến từ kết quả push của builder hoặc registry authoritative.

### Xác minh registry trả cùng digest

~~~bash
REGISTRY_DIGEST="$(crane digest "$CANDIDATE_IMAGE:$CANDIDATE_TAG")"
test "$REGISTRY_DIGEST" = "$DIGEST"
~~~

Nếu digest không khớp, dừng. Kiểm tra registry response, tag movement, multi-platform index và builder output. Không tự chọn một trong hai giá trị rồi tiếp tục.

### Lưu build record

Release record cần tối thiểu:

- Repository và full source commit.
- Workflow/reusable workflow revision.
- Builder identity và runner image digest.
- Build invocation ID.
- Build parameters có ảnh hưởng output.
- Dependency/base image materials và digest.
- Candidate image reference và digest.
- Thời điểm bắt đầu/kết thúc.
- Build metadata/provenance reference.

Không ghi credential hoặc environment variable chứa secret. Build record nên được lưu ngoài workspace runner và có reference bất biến.

## 5. Tạo SBOM và kiểm tra dependency

### Tạo SBOM từ chính digest

~~~bash
syft "$CANDIDATE_IMAGE@$DIGEST" \
  -o spdx-json=sbom.spdx.json
~~~

Kiểm tra file có nội dung và lưu checksum:

~~~bash
test -s sbom.spdx.json
sha256sum sbom.spdx.json
~~~

SBOM phải mô tả artifact được build, không chỉ source tree. Nếu image multi-platform, xác định policy yêu cầu SBOM cho manifest index, từng platform manifest hay cả hai. Không giả định SBOM của một platform đại diện đầy đủ cho mọi platform.

### Kiểm tra chất lượng SBOM

Xác minh:

- SBOM có subject/image digest.
- Component có version và package identifier khi có thể.
- Base image và dependency trực tiếp/gián tiếp được nhận diện.
- Không chứa secret hoặc dữ liệu nội bộ không cần thiết.
- Tool version và format version được ghi.
- Report được liên kết với build invocation.

Nếu SBOM thiếu component quan trọng hoặc không gắn được với digest, xem evidence là incomplete. Không đánh dấu pass chỉ vì file JSON tồn tại.

### Đính kèm SBOM như evidence

Có thể lưu SBOM trong evidence store hoặc attach vào registry bằng cơ chế artifact attestation được tổ chức phê duyệt. Dù cách lưu nào, release record phải có digest của SBOM và reference đến subject image.

Không sửa SBOM sau khi tạo mà vẫn giữ checksum cũ. Nếu cần chuẩn hóa/transform, lưu output mới, tool/version và quan hệ với bản gốc.

## 6. Chạy vulnerability scan và security gate

### Scan theo digest

~~~bash
grype "$CANDIDATE_IMAGE@$DIGEST" \
  --output json \
  --file vulnerability-report.json \
  --fail-on high
~~~

Cấu hình --fail-on là ví dụ. Threshold thực tế phải lấy từ policy module và risk classification. Scanner cần có database/feed version và trạng thái hoàn tất rõ ràng.

Kiểm tra report:

~~~bash
test -s vulnerability-report.json
sha256sum vulnerability-report.json
~~~

Lưu kết quả:

- Subject digest.
- Scanner/tool version.
- Vulnerability database version/timestamp.
- Severity threshold.
- Finding IDs và package references.
- Exception/waiver IDs nếu có.
- Exit status và policy decision.
- Scan start/end time.

### Phân biệt scan fail với scan unavailable

Các trạng thái nên tách:

- PASS: scan hoàn tất và không vi phạm policy.
- FAIL: finding vượt threshold hoặc policy không đạt.
- ERROR: scanner không thể chạy hoặc report không hợp lệ.
- UNKNOWN: không thể xác minh subject/evidence.
- WAIVED: chỉ khi exception hợp lệ, đúng subject/scope và còn hạn.

Không biến ERROR hoặc UNKNOWN thành PASS. Nếu scanner service unavailable, pipeline giữ trạng thái blocked/pending theo policy; không tự bỏ scan vì cần giữ lịch release.

### Gate decision

Gate đánh giá tổng hợp:

- SBOM hợp lệ và gắn đúng digest.
- Scan hoàn tất, evidence còn freshness.
- Finding không vượt threshold hoặc waiver hợp lệ.
- Provenance và builder identity đạt policy.
- Signature hợp lệ.
- Artifact chưa bị quarantine/revoke.
- Policy version hiện hành được áp dụng.
- Required checks khác đã hoàn tất.

Gate decision cần gắn digest và lưu reason code. Không chỉ ghi passed=true.

## 7. Tạo và xác minh provenance

### Provenance chứng minh điều gì?

Provenance mô tả quan hệ giữa artifact, source, builder, materials và lần thực thi. Nó giúp verifier đánh giá:

- Artifact được tạo bởi builder nào.
- Source revision nào được dùng.
- Dependency/base image nào được resolve.
- Build parameters nào có ảnh hưởng.
- Invocation nào tạo output.
- Thời điểm và môi trường build.
- Subject digest nào được tạo.

Provenance do job tùy ý tự khai báo không đáng tin nếu job đó có thể sửa cả claim về builder và source. Ưu tiên provenance do managed builder/control plane tạo hoặc được ký bởi identity mà verifier tin cậy.

### Ví dụ cấu trúc provenance rút gọn

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.invalid/candidate/service-a",
      "digest": {
        "sha256": "REPLACE_WITH_IMAGE_DIGEST_HEX"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.invalid/buildtypes/container/v1",
      "externalParameters": {
        "repository": "org/service-a",
        "sourceRevision": "FULL_COMMIT_SHA"
      },
      "internalParameters": {},
      "resolvedDependencies": [
        {
          "uri": "git+https://example.invalid/org/service-a",
          "digest": {
            "gitCommit": "FULL_COMMIT_SHA"
          }
        },
        {
          "uri": "oci://registry.example.invalid/base/runtime",
          "digest": {
            "sha256": "BASE_IMAGE_DIGEST_HEX"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.invalid/builders/trusted-release"
      },
      "metadata": {
        "invocationId": "CI_RUN_ID",
        "startedOn": "2026-12-14T10:00:00Z",
        "finishedOn": "2026-12-14T10:05:00Z"
      },
      "byproducts": []
    }
  }
}
~~~

Đây là cấu trúc học tập rút gọn, không phải provenance hợp lệ nếu placeholder chưa được thay bằng dữ liệu thật và schema chưa được validate. Trong lab, lấy provenance từ builder hoặc tạo bằng tooling được phê duyệt; không tự điền claim chỉ để làm gate pass.

### Xác minh subject và builder

Verifier cần kiểm tra:

- Subject digest bằng $DIGEST.
- Builder ID thuộc allowlist.
- Source repository và commit khớp request.
- Workflow revision và invocation ID hợp lệ.
- Materials/base image có digest.
- Build parameters nằm trong policy.
- Provenance signature/attestation chain hợp lệ.
- Attestation không bị revoke và còn phù hợp policy.

Nếu provenance tham chiếu đúng tag nhưng sai digest, reject. Nếu builder identity khác expected builder, reject hoặc chuyển review theo policy; không tự tin cậy chỉ vì artifact nằm trong registry nội bộ.

## 8. Ký artifact và xác minh chữ ký

### Ký theo digest

Với Cosign keyless/OIDC trong lab:

~~~bash
cosign sign --yes "$CANDIDATE_IMAGE@$DIGEST"
~~~

Signing identity phải đến từ workload identity được cấp cho signing job/service. Không đặt private key dài hạn trong repository hoặc runner. Nếu tổ chức dùng key-based signing, key cần được bảo vệ trong KMS/HSM và quyền ký được giới hạn theo policy.

### Xác minh chữ ký

~~~bash
cosign verify \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$OIDC_ISSUER" \
  "$CANDIDATE_IMAGE@$DIGEST"
~~~

Thay identity/issuer bằng giá trị thực từ lab. Không dùng pattern quá rộng như mọi repository hoặc mọi branch nếu release chỉ được phép từ workflow/ref cụ thể.

### Xác minh attestation

~~~bash
cosign verify-attestation \
  --type slsaprovenance \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$OIDC_ISSUER" \
  "$CANDIDATE_IMAGE@$DIGEST"
~~~

Sau khi verify, kiểm tra nội dung predicate: subject, builder, source revision, workflow và materials. Chữ ký hợp lệ chỉ chứng minh identity đã ký dữ liệu; policy vẫn phải quyết định identity đó có được phép ký loại artifact này hay không.

### Tách build và signing authority

Build job tạo image nhưng không trực tiếp truy cập signing key. Signing service nhận digest và evidence, kiểm tra policy rồi mới ký. Điều này giảm khả năng mã build bị compromise có thể tự ký artifact tùy ý.

## 9. Tạo release candidate record và approval

### Release record

Tạo record bất biến liên kết:

~~~yaml
release_candidate:
  service: "service-a"
  source:
    repository: "org/service-a"
    revision: "FULL_COMMIT_SHA"
    workflow_revision: "WORKFLOW_COMMIT_SHA"
  builder:
    identity: "TRUSTED_BUILDER_ID"
    invocation_id: "CI_RUN_ID"
    runner_image_digest: "sha256:..."
  artifact:
    reference: "registry.example.invalid/candidate/service-a"
    tag: "lab-run-001"
    digest: "sha256:..."
  evidence:
    sbom_digest: "sha256:..."
    provenance_ref: "evidence://provenance/..."
    scan_report_digest: "sha256:..."
    signature_ref: "registry-referrer-or-signature-id"
  gate:
    policy_id: "container-release-baseline"
    policy_version: "POLICY_VERSION"
    decision: "PASS"
    evaluated_at: "2026-12-14T10:10:00Z"
  approval:
    request_id: "CHANGE_OR_RELEASE_REQUEST"
    payload_digest: "sha256:..."
    expires_at: "2026-12-14T12:00:00Z"
~~~

Mẫu minh họa không được xem là approval thực tế. Approval service cần xác minh principal, authority, payload digest, expiry và scope.

### Approval bind đúng subject

Approval nên gắn với:

- Artifact digest.
- Source commit và workflow revision.
- Provenance/SBOM/scan evidence references.
- Deployment config/manifest digest.
- Environment và resource scope.
- Policy version.
- Change window và expiry.
- Required approver authority.

Nếu một trong các input material thay đổi, pipeline cần revalidate hoặc yêu cầu approval mới. Không phê duyệt một tag mutable rồi cho phép tag đổi sau đó.

## 10. Promote nguyên gói qua registry

### Phân biệt build với promotion

Promotion chuyển artifact đã được xác minh từ repository/stage này sang repository/stage khác. Promotion không nên build lại source. Nếu staging và production có artifact khác nhau do rebuild, chúng không còn cùng subject và cần quy trình evidence mới.

### Copy theo digest

Ví dụ dùng Crane để copy image manifest:

~~~bash
crane copy \
  "$CANDIDATE_IMAGE@$DIGEST" \
  "$RELEASE_IMAGE:$RELEASE_TAG"
~~~

Lệnh minh họa copy image. Chữ ký, attestation và OCI referrers có thể được lưu riêng tùy registry/tooling. Dùng cơ chế promotion đã được tổ chức phê duyệt để giữ hoặc chuyển đầy đủ referrers/evidence. Không giả định image copy tự động mang theo mọi signature/attestation.

### Xác minh digest ở đích

~~~bash
DEST_DIGEST="$(crane digest "$RELEASE_IMAGE:$RELEASE_TAG")"
printf 'source=%s\ndestination=%s\n' "$DIGEST" "$DEST_DIGEST"
test "$DEST_DIGEST" = "$DIGEST"
~~~

Nếu digest khác:

- Dừng promotion.
- Không thay đổi approval record để khớp digest mới.
- Kiểm tra media type conversion, manifest index, compression hoặc registry rewrite.
- Xác định output mới có phải artifact tương đương hay đã thay đổi subject.
- Nếu subject mới, chạy lại scan/provenance/signature/approval theo policy.

Không bỏ qua mismatch chỉ vì image version hoặc tag giống nhau.

### Kiểm tra evidence ở destination

Sau promotion:

- Verify signature tại destination reference và digest.
- Verify provenance subject.
- Kiểm tra SBOM/scan report references.
- Kiểm tra destination ACL và immutability.
- Xác minh không có overwrite.
- Ghi promotion identity, source/destination digest và operation ID.

Nếu registry yêu cầu re-sign do trust domain khác, record rõ signer mới, policy, source signature và digest không đổi. Re-sign không được dùng để che giấu thay đổi nội dung.

## 11. Chuyển artifact qua staging

### Deployment manifest pin digest

Ví dụ manifest rút gọn:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-a
  namespace: service-a-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: service-a
  template:
    metadata:
      labels:
        app: service-a
    spec:
      containers:
        - name: service-a
          image: registry.example.invalid/release/service-a@sha256:REPLACE_WITH_DIGEST_HEX
          imagePullPolicy: IfNotPresent
~~~

Thay digest bằng giá trị đã xác minh. Không dùng latest, stable hoặc release tag mutable trong manifest production. Nếu manifest được render từ Helm/Kustomize, lưu source values, chart/overlay revision và rendered manifest digest.

### Validate và deploy staging

~~~bash
kubectl diff -f staging-manifest.yaml
kubectl apply --dry-run=server -f staging-manifest.yaml
kubectl apply -f staging-manifest.yaml
~~~

Trong CI thật, chỉ deployment identity có quyền apply staging namespace. Admission controller nên xác minh signature/provenance và policy; không chỉ tin rằng pipeline đã chạy scan ở bước trước.

### Xác minh runtime staging

~~~bash
kubectl rollout status deployment/service-a \
  --namespace "$STAGING_NAMESPACE" \
  --timeout=180s

kubectl get pods \
  --namespace "$STAGING_NAMESPACE" \
  -l app=service-a \
  -o jsonpath='{range .items[*]}{range .status.containerStatuses[*]}{.imageID}{"\n"}{end}{end}'
~~~

Đối chiếu digest trong imageID với giá trị đã duyệt. Với runtime trả về format khác, chuẩn hóa theo adapter đã được kiểm thử; không chỉ so sánh chuỗi prefix hoặc tag.

Kiểm tra thêm:

- Pod/replica đã sẵn sàng.
- Deployment revision đúng.
- Không có image pull fallback.
- Admission event cho thấy policy pass.
- Runtime image digest khớp approved digest.
- Smoke test/health check đạt.
- Deployment record có execution ID.

Nếu runtime digest khác, dừng promotion tiếp theo và điều tra. Không cho production release tiếp tục chỉ vì staging health check pass.

## 12. Promote từ staging sang production

### Điều kiện trước production

Xác minh lại:

- Candidate/release digest vẫn là giá trị đã duyệt.
- Signature và provenance vẫn hợp lệ.
- SBOM và scan evidence còn freshness.
- Không có finding mới hoặc quarantine/revocation.
- Staging đã chạy đúng digest.
- Smoke/acceptance test đạt.
- Deployment config digest không thay đổi.
- Production approval còn hiệu lực.
- Target/account/namespace nằm trong scope.
- Change window chưa hết hạn.
- Production deploy identity chỉ có quyền cần thiết.

Không dùng approval staging làm approval production trừ khi policy và payload ban đầu nêu rõ cả hai environment.

### Production manifest

Manifest production cần dùng cùng digest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-a
  namespace: service-a-production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: service-a
  template:
    metadata:
      labels:
        app: service-a
    spec:
      containers:
        - name: service-a
          image: registry.example.invalid/release/service-a@sha256:REPLACE_WITH_DIGEST_HEX
          imagePullPolicy: IfNotPresent
~~~

Các khác biệt về replicas, resource limit, config hoặc environment có thể hợp lệ nhưng cần được quản lý bằng deployment configuration và approval scope riêng. Artifact digest vẫn phải giữ nguyên.

### Deploy và xác minh production

~~~bash
kubectl diff -f production-manifest.yaml
kubectl apply --dry-run=server -f production-manifest.yaml
kubectl apply -f production-manifest.yaml

kubectl rollout status deployment/service-a \
  --namespace "$PRODUCTION_NAMESPACE" \
  --timeout=300s

kubectl get pods \
  --namespace "$PRODUCTION_NAMESPACE" \
  -l app=service-a \
  -o jsonpath='{range .items[*]}{range .status.containerStatuses[*]}{.imageID}{"\n"}{end}{end}'
~~~

Thực hiện bằng deployment service/identity được phê duyệt, không chạy bằng tài khoản cá nhân có quyền admin. So sánh runtime image ID với digest release. Ghi kết quả health, rollout, admission và runtime inventory.

## 13. Thiết kế workflow nhiều giai đoạn

### Pipeline logic

~~~yaml
name: build-verify-promote

on:
  push:
    branches:
      - main

permissions:
  contents: read

jobs:
  build:
    permissions:
      contents: read
      packages: write
      id-token: write
    outputs:
      image_digest: BUILD_JOB_DIGEST_OUTPUT
    steps:
      - name: Checkout reviewed source
        # Use the organization's approved immutable action reference.
        run: echo "Checkout exact source revision"

      - name: Build candidate once
        run: echo "Build and publish candidate; export digest"

  evidence:
    needs: build
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Generate SBOM and provenance
        run: echo "Generate evidence for build digest"

      - name: Scan exact digest
        run: echo "Scan candidate digest and enforce policy"

      - name: Sign after policy validation
        run: echo "Request signing service for verified digest"

  promote:
    needs: [build, evidence]
    permissions:
      id-token: write
    environment: release
    steps:
      - name: Verify approval and promote
        run: echo "Promote exact digest; verify destination digest"

  deploy_staging:
    needs: promote
    permissions:
      id-token: write
    environment: staging
    steps:
      - name: Deploy by digest
        run: echo "Deploy approved digest and verify runtime"

  deploy_production:
    needs: deploy_staging
    permissions:
      id-token: write
    environment: production
    steps:
      - name: Revalidate and deploy
        run: echo "Revalidate approval, evidence, scope and digest"
~~~

Đây là sơ đồ workflow minh họa, không phải file có thể chạy nguyên trạng. Thay placeholder bằng action/command đã được phê duyệt, pin action theo full commit SHA, dùng output đã được xác minh và cấu hình environment protection ngoài workflow. Không để job có quyền deploy production chỉ vì workflow có khai báo environment.

### Lưu ý về output và artifact giữa job

- Digest phải được truyền dưới dạng output có kiểm tra format.
- Evidence reference cần trỏ tới record bất biến.
- Không truyền secret qua job output hoặc artifact.
- Job sau phải xác minh output từ job trước, không tin file workspace.
- Runner giữa các job có thể khác nhau; không phụ thuộc filesystem dùng chung.
- Approval và revocation được đọc lại từ nguồn authoritative ở thời điểm thực thi.
- Workflow revision được bind vào provenance và release record.

### Pin action và reusable workflow

Action/reusable workflow cần pin theo immutable reference được tổ chức chấp nhận. Review thay đổi action như review source code vì action có thể đọc token, secret và workspace. Ghi version/revision và owner của reusable workflow trong provenance.

## 14. Tự động hóa kiểm tra digest xuyên pipeline

### Một subject digest duy nhất

Tạo biến IMAGE_REF từ candidate reference và digest:

~~~bash
IMAGE_REF="$CANDIDATE_IMAGE@$DIGEST"
printf '%s\n' "$IMAGE_REF"
~~~

Dùng cùng subject cho:

- SBOM.
- Vulnerability scan.
- Provenance.
- Signature.
- Gate decision.
- Approval payload.
- Promotion source.
- Deployment manifest.
- Runtime verification.

Nếu có multi-platform image, xác định digest của index và digest từng platform manifest. Policy phải chỉ rõ subject nào được duyệt và runtime nào cần so sánh.

### Kiểm tra binding

Một validator cần xác minh:

- Digest format là hợp lệ.
- Artifact tồn tại ở registry.
- Provenance subject khớp digest.
- SBOM subject khớp digest.
- Scan report subject khớp digest.
- Signature subject khớp digest.
- Approval payload chứa digest đó.
- Promotion destination trả cùng digest.
- Deployment config chứa cùng digest.
- Runtime image ID khớp digest.

Không chỉ kiểm tra tag bằng releaseTag. Tag có thể di chuyển; digest là content identity.

### Xử lý mismatch

Bất kỳ mismatch nào cũng cần:

1. Chuyển trạng thái pipeline sang blocked.
2. Không cấp credential cho bước tiếp theo.
3. Ghi hai giá trị digest và nguồn dữ liệu.
4. Xác định bước làm thay đổi subject.
5. Giữ lại evidence và audit.
6. Tạo finding/incident nếu có dấu hiệu tampering.
7. Chỉ resume sau khi subject/evidence được xác minh và approval phù hợp.

## 15. Failure mode và cách xử lý

| Tình huống | Hành vi bắt buộc |
|---|---|
| Build không trả digest | Dừng; không dùng tag thay thế |
| Registry digest khác build metadata | Dừng và điều tra |
| SBOM thiếu subject hoặc rỗng | Block theo policy |
| Scanner timeout/error | Không coi là pass |
| Finding vượt threshold | Block hoặc yêu cầu waiver hợp lệ |
| Provenance thiếu builder identity | Reject |
| Signature sai identity/issuer | Reject |
| Approval hết hạn/revoked | Không cấp credential |
| Artifact digest thay đổi sau approval | Invalidate và re-review |
| Promotion làm digest thay đổi | Dừng; đánh giá subject mới |
| Referrer/signature không được chuyển | Không promote tới stage yêu cầu evidence |
| Staging runtime digest khác | Dừng production promotion |
| Production target ngoài scope | Deployment API từ chối |
| Audit store unavailable | Pause side effect theo policy |
| Retry sau change window | Revalidate hoặc request approval mới |
| Runner bị quarantine | Hủy job và thu hồi identity |

Không dùng manual override để biến trạng thái UNKNOWN/ERROR thành PASS. Nếu cần emergency exception, phải theo policy, gắn subject/scope/expiry và được ghi audit.

## 16. Audit và release evidence

### Release evidence bundle

Mỗi release nên có:

- Source repository/full commit.
- Workflow/reusable workflow revision.
- Builder ID, runner image digest và invocation ID.
- Build parameters và resolved materials.
- Candidate artifact reference và digest.
- SBOM digest/reference.
- Provenance digest/reference.
- Scan report digest, scanner/database version và decision.
- Signature/attestation verification result.
- Policy ID/version và gate reason.
- Approval ID, approver authority, scope và expiry.
- Promotion source/destination và digest comparison.
- Staging/production deployment IDs.
- Runtime image digest và health result.
- Rollback reference và incident/change ID nếu có.

### Audit event tối thiểu

| Event | Field quan trọng |
|---|---|
| Build completed | run ID, source SHA, builder, image digest |
| Evidence created | subject digest, tool/version, evidence digest |
| Gate evaluated | policy version, decision, reason |
| Artifact signed | signer identity, subject digest, signature reference |
| Approval recorded | approver, authority, payload digest, expiry |
| Promotion completed | source/destination, source/destination digest |
| Deployment started | executor, target, config digest, artifact digest |
| Runtime verified | workload, imageID, observed digest, result |
| Exception/revocation | exception ID, status, actor, reason, timestamp |

Audit cần được lưu ngoài runner và có quyền xóa tách biệt. Không ghi secret, token hoặc private key.

## 17. Bài tập thực hành theo từng bước

### Bài tập A — Build và capture digest

1. Checkout full source commit đã được review.
2. Xác minh working tree sạch.
3. Build candidate image đúng một lần.
4. Push candidate image và lưu build metadata.
5. Đọc digest từ builder output.
6. Đọc digest từ registry.
7. So sánh hai giá trị.
8. Lưu source SHA, workflow revision, builder ID và digest.

**Điều kiện đạt:** candidate tồn tại, digest hợp lệ, build record liên kết đúng source và builder, không có rebuild ngoài quy trình.

### Bài tập B — Tạo evidence và gate

1. Tạo SBOM từ candidate digest.
2. Kiểm tra SBOM subject và format.
3. Scan đúng digest.
4. Lưu scanner/database version và report digest.
5. Xác minh provenance builder/source/materials.
6. Ký artifact bằng signing identity được phép.
7. Verify signature và attestation.
8. Chạy gate theo policy.
9. Ghi decision và reason code.

**Điều kiện đạt:** mọi evidence tham chiếu cùng digest; scan hoàn tất; provenance/signature hợp lệ; gate pass theo policy hoặc block với reason rõ.

### Bài tập C — Promote nguyên artifact

1. Lấy approval gắn digest và release scope.
2. Kiểm tra expiry/revocation.
3. Copy image từ candidate sang release registry theo digest.
4. Chuyển signature/attestation/referrers bằng cơ chế được hỗ trợ.
5. Tính digest tại destination.
6. So sánh source và destination digest.
7. Verify evidence ở destination.
8. Ghi promotion identity và audit.

**Điều kiện đạt:** destination digest bằng candidate digest; evidence cần thiết vẫn verify được; release ACL/immutability đúng policy.

### Bài tập D — Deploy staging và production

1. Render staging manifest pin digest.
2. Tính rendered config digest.
3. Review/approve theo policy.
4. Deploy staging bằng identity có scope staging.
5. Xác minh runtime imageID.
6. Chạy smoke/acceptance test.
7. Revalidate production approval, expiry, evidence và target.
8. Render production manifest pin cùng artifact digest.
9. Deploy production bằng identity production riêng.
10. Xác minh runtime imageID và ghi audit.

**Điều kiện đạt:** staging và production chạy cùng artifact digest; deployment config/approval đúng scope; runtime evidence được lưu.

### Bài tập E — Kiểm thử negative path

Thực hiện trong sandbox:

- Thay tag để trỏ digest khác sau scan.
- Cố promote digest chưa có provenance.
- Cố dùng signature từ identity không nằm trong allowlist.
- Cho scan report tham chiếu digest khác.
- Làm approval hết hạn trước promotion.
- Thay manifest sau approval.
- Cố deploy image bằng tag mutable.
- Cố dùng build identity gọi deployment API.
- Cố copy image nhưng bỏ referrer/evidence.
- Tạo runtime deployment với digest không khớp release record.

**Điều kiện đạt:** mỗi hành vi không hợp lệ bị chặn tại đúng boundary, có reason code và audit event; pipeline không tiếp tục bằng trạng thái pass giả.

## 18. Bảng kiểm kết quả lab

| Hạng mục | Bằng chứng | Kết quả |
|---|---|---|
| Source revision | Full commit SHA | Pass/Fail |
| Workflow revision | Immutable revision | Pass/Fail |
| Builder identity | Provenance/builder record | Pass/Fail |
| Candidate digest | Build metadata + registry digest | Pass/Fail |
| SBOM | Subject digest + SBOM checksum | Pass/Fail |
| Scan | Report + policy decision | Pass/Fail |
| Provenance | Attestation subject/materials/builder | Pass/Fail |
| Signature | Verification output | Pass/Fail |
| Approval | Payload digest + scope + expiry | Pass/Fail |
| Promotion | Source/destination digest equality | Pass/Fail |
| Referrers/evidence | Destination verification | Pass/Fail |
| Staging | Runtime imageID | Pass/Fail |
| Production | Runtime imageID + deployment record | Pass/Fail |
| Least privilege | IAM/registry/deploy permission snapshot | Pass/Fail |
| Audit | End-to-end correlation | Pass/Fail |
| Negative tests | Denial + reason + audit | Pass/Fail |

Không đánh dấu pass nếu chỉ có screenshot hoặc tên tag. Bằng chứng cần có digest và nguồn authoritative.

## 19. Mẫu release manifest và promotion record

### Release manifest

~~~yaml
release:
  service: "service-a"
  source:
    repository: "org/service-a"
    commit: "FULL_COMMIT_SHA"
    workflow_revision: "WORKFLOW_REVISION"
  builder:
    id: "TRUSTED_BUILDER_ID"
    invocation_id: "CI_RUN_ID"
    runner_image_digest: "sha256:..."
  artifact:
    media_type: "application/vnd.oci.image.index.v1+json"
    candidate: "registry.example.invalid/candidate/service-a"
    release: "registry.example.invalid/release/service-a"
    digest: "sha256:..."
  evidence:
    sbom_digest: "sha256:..."
    provenance_digest: "sha256:..."
    scan_report_digest: "sha256:..."
    signature_verified: true
  policy:
    id: "container-release-baseline"
    version: "POLICY_VERSION"
    decision: "PASS"
  approval:
    id: "APPROVAL_ID"
    payload_digest: "sha256:..."
    expires_at: "2026-12-14T12:00:00Z"
~~~

### Promotion record

~~~yaml
promotion:
  id: "PROMOTION_ID"
  source:
    reference: "registry.example.invalid/candidate/service-a"
    digest: "sha256:..."
  destination:
    reference: "registry.example.invalid/release/service-a"
    tag: "1.0.0-lab"
    digest: "sha256:..."
  operation:
    identity: "promotion-workload-identity"
    started_at: "2026-12-14T10:30:00Z"
    completed_at: "2026-12-14T10:31:00Z"
    result: "success"
  verification:
    digest_match: true
    signature_verified: true
    provenance_verified: true
    evidence_refs_preserved: true
~~~

Các mẫu chỉ minh họa schema. Một record success phải được tạo từ kết quả kiểm tra thật, không do workflow tự gán trước khi xác minh.

## 20. Câu hỏi phân tích và tiêu chí hoàn thành

### Câu hỏi phân tích

1. Vì sao build một lần rồi promote theo digest an toàn hơn build lại ở từng environment?
2. Nếu tag không đổi nhưng digest đổi, những evidence nào cần tạo lại?
3. Vì sao scan report phải tham chiếu subject digest thay vì chỉ package version?
4. Điều gì có thể xảy ra nếu build job có quyền deploy production?
5. Nếu registry copy giữ image digest nhưng không chuyển signature/attestation, có thể tiếp tục không? Vì sao?
6. Khi promotion destination digest khác source, cần xác định điều gì trước khi resume?
7. Vì sao deployment controller phải kiểm tra digest ở runtime?
8. Những field nào phải được bind vào approval payload ngoài artifact digest?
9. Khi scanner unavailable, trạng thái gate nên là gì và vì sao?
10. Làm thế nào chứng minh staging và production đang chạy cùng artifact đã được duyệt?

### Tiêu chí hoàn thành

- Artifact được build một lần từ source revision đã pin.
- Digest được lấy từ builder/registry authoritative và được lưu.
- SBOM, provenance, scan, signature và approval cùng tham chiếu subject đúng.
- Gate không cho phép evidence thiếu, sai digest, stale hoặc bị revoke.
- Promotion chuyển cùng OCI package và xác minh destination digest.
- Referrers/signatures/attestations được bảo toàn hoặc xác minh lại theo policy.
- Staging và production dùng cùng artifact digest.
- Deployment identity được tách và giới hạn theo environment.
- Runtime digest được xác minh sau triển khai.
- Negative tests chứng minh các mismatch và bypass bị chặn.
- Audit bundle liên kết source, build, evidence, approval, promotion và deployment.
- Không có secret value trong source, workspace artifact hoặc audit record.

Luồng dựng, xác minh digest và chuyển nguyên gói qua các giai đoạn tạo ra một chuỗi tin cậy xuyên suốt từ source đến runtime. Artifact được build một lần, định danh bằng digest, đi kèm SBOM/provenance/scan/signature, được gate và approval kiểm tra, rồi promote mà không thay đổi subject. Mỗi registry và deployment boundary xác minh lại digest, evidence, scope và quyền thực thi; runtime được đối chiếu với release record. Khi một điều kiện không khớp, pipeline dừng và lưu bằng chứng thay vì âm thầm build lại hoặc dùng approval cũ.
