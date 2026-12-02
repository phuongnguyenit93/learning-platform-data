# Xác minh nguồn gốc artifact và bảo vệ tính toàn vẹn trước phát hành

> **Chương:** Bảo mật và kiểm soát  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt danh tính artifact, checksum/digest, chữ ký số, SBOM và provenance attestation.
2. Giải thích chuỗi tin cậy từ source commit, dependency, builder, build run, artifact registry đến môi trường triển khai.
3. Xác định các điểm có thể bị giả mạo hoặc thay đổi trong CI/CD và supply chain.
4. Tạo và xác minh chữ ký artifact theo mô hình khóa quản lý hoặc keyless identity.
5. Đọc provenance để kiểm tra source repository, commit, builder identity, build parameters và artifact digest.
6. Dùng SBOM và vulnerability scan như các bằng chứng khác nhau trong release gate.
7. Thiết kế pipeline build một lần, promote cùng digest qua các môi trường.
8. Áp dụng policy verification trước khi deploy và tại Kubernetes admission/runtime boundary.
9. Phòng ngừa tag mutation, dependency confusion, runner compromise, secret leakage và TOCTOU.
10. Quản lý ngoại lệ, audit, thu hồi trust và ứng phó khi phát hiện artifact hoặc signing identity bị xâm phạm.

## 1. Vì sao cần xác minh nguồn gốc artifact?

Một lần triển khai không chỉ đưa một file hoặc container image lên production. Nó đưa vào hệ thống một artifact được tạo từ source code, dependency, build tool, runner, pipeline configuration và các tham số build.

Nếu chỉ kiểm tra tên image hoặc tag, ta chưa biết chắc artifact đó:
- Được build từ repository nào.
- Được tạo từ commit nào.
- Dùng dependency và tool version nào.
- Được build bởi pipeline/builder nào.
- Có bị thay đổi sau build hay không.
- Có được một identity đáng tin cậy ký hay không.
- Có đáp ứng policy của environment sắp nhận nó hay không.

Ví dụ, hai image cùng mang tag **catalog-api:v17** có thể chứa hai manifest/digest khác nhau nếu tag bị ghi đè. Nếu staging đã kiểm thử image thứ nhất nhưng production kéo image thứ hai, kết quả kiểm thử không còn áp dụng cho artifact được phát hành.

**Xác minh nguồn gốc (provenance) trả lời artifact được tạo ra như thế nào và từ đâu. Xác minh tính toàn vẹn (integrity) trả lời nội dung có còn đúng với định danh đã được phê duyệt hay không.** Cần cả hai trước khi phát hành.

## 2. Phân biệt các loại bằng chứng

Các cơ chế thường được nhắc cùng nhau nhưng giải quyết những câu hỏi khác nhau.

| Cơ chế | Câu hỏi trả lời | Không tự chứng minh |
|---|---|---|
| Hash/checksum/digest | Nội dung có khớp với digest đã biết? | Ai tạo artifact, source có đáng tin hay không |
| Digital signature | Identity sở hữu khóa/credential đã ký digest này? | Artifact an toàn hoặc source không độc hại |
| Provenance attestation | Artifact được tạo từ source, builder và quy trình nào? | Builder/source tự động đáng tin nếu policy không kiểm tra |
| SBOM | Artifact khai báo chứa những component/dependency nào? | SBOM đầy đủ tuyệt đối hoặc không có lỗ hổng |
| Vulnerability scan | Có phát hiện vulnerability theo database/rules tại thời điểm scan? | Không có vulnerability chưa biết hoặc artifact có nguồn gốc hợp lệ |
| Policy evaluation | Các bằng chứng có đáp ứng điều kiện release? | Mọi rủi ro runtime đều đã được loại bỏ |

### 2.1. Digest nhận diện nội dung

Với OCI image, digest thường có dạng:

```text
registry.example.com/catalog-api@sha256:<64-hex-character-digest>
```

Digest được tính từ nội dung object được định danh. Nếu nội dung thay đổi thì digest tương ứng thay đổi. Khi deploy bằng digest, hệ thống yêu cầu đúng nội dung đã được tham chiếu thay vì phân giải một tag có thể thay đổi.

Cần phân biệt:
- **Tag:** tên dễ đọc, có thể được registry cho phép cập nhật.
- **Digest:** định danh nội dung bất biến theo hash.
- **Signature:** bằng chứng identity đã ký một digest cụ thể.
- **Attestation:** statement có cấu trúc gắn với subject digest.

Digest giúp phát hiện nội dung khác với digest đã biết, nhưng không tự nói ai đã tạo image đó.

### 2.2. Chữ ký số gắn identity với digest

Chữ ký số xác nhận một signer đã ký nội dung/digest tương ứng bằng private key hoặc credential. Bên xác minh dùng public key hoặc trust identity để kiểm tra.

Một chữ ký chỉ có ý nghĩa khi verifier biết:
- Trust root nào được chấp nhận.
- Identity nào được phép ký loại artifact này.
- Credential có đúng issuer/audience/subject không.
- Chữ ký gắn với digest nào.
- Chứng thư hoặc key có còn hiệu lực/được tin cậy không.
- Có bằng chứng thu hồi hoặc compromise hay không.

Chữ ký hợp lệ không đồng nghĩa artifact an toàn. Nó chứng minh mối liên hệ giữa signer và artifact theo trust policy đã chọn.

### 2.3. Provenance mô tả quá trình tạo artifact

Provenance là bằng chứng có cấu trúc về nguồn và quy trình build. Một statement có thể mô tả:
- Artifact digest là subject.
- Source repository và commit.
- Build definition và tham số.
- Builder identity.
- Các dependency đã resolve.
- Build invocation/run ID.
- Thời điểm build và metadata liên quan.

Verifier cần kiểm tra các trường này với policy. Ví dụ, chỉ chấp nhận artifact được build bởi builder production, từ repository chính thức, trên protected branch và từ commit đã được review.

### 2.4. SBOM mô tả thành phần

SBOM (Software Bill of Materials) liệt kê component, package, version, dependency relationship và một số metadata khác. Các format thường gặp gồm SPDX và CycloneDX.

SBOM giúp:
- Tìm artifact bị ảnh hưởng khi một dependency có vulnerability mới.
- Phân tích license.
- Hiểu dependency trực tiếp và gián tiếp.
- Hỗ trợ incident response và patch prioritization.

SBOM cần gắn với digest artifact cụ thể. SBOM tạo từ source tree nhưng không phản ánh binary cuối cùng có thể bỏ sót component được thêm ở build stage hoặc runtime packaging.

### 2.5. Scan là đánh giá theo thời điểm

Vulnerability scan phụ thuộc:
- Database vulnerability.
- Scanner version.
- Rule/configuration.
- OS/package metadata.
- Reachability/context nếu scanner hỗ trợ.
- Thời điểm scan.

Kết quả "không tìm thấy" không có nghĩa artifact không có lỗi bảo mật. Lưu scanner version, database timestamp, policy threshold và report để có thể đánh giá lại khi threat intelligence thay đổi.

## 3. Chuỗi tin cậy từ source tới production

Một chuỗi tin cậy cơ bản:

```mermaid
flowchart LR
    A[Reviewed source commit] --> B[Trusted CI builder]
    B --> C[Build artifact]
    C --> D[Digest and signature]
    C --> E[Provenance and SBOM]
    D --> F[Artifact registry]
    E --> F
    F --> G[Release verification]
    G --> H[Deployment admission]
    H --> I[Running workload]
```

Mỗi mũi tên là một điểm cần kiểm soát. Nếu runner bị xâm nhập, chữ ký có thể hợp lệ nhưng được tạo cho artifact độc hại. Nếu registry bị thay đổi, digest pinning và signature verification giúp phát hiện nội dung không khớp. Nếu admission policy bị bypass, artifact chưa xác minh vẫn có thể chạy.

### 3.1. Các thành phần cần xác định

| Thành phần | Câu hỏi tin cậy |
|---|---|
| Source repository | Ai có quyền thay đổi code và pipeline? |
| Commit/revision | Có review, branch protection và provenance không? |
| Dependencies | Có pin version, checksum, source và lockfile? |
| Build definition | Ai có thể sửa workflow/build script? |
| Builder/runner | Có ephemeral, isolated và identity riêng? |
| Artifact | Có digest, signature, SBOM và provenance? |
| Registry | Có access control, retention, audit và immutability? |
| Release controller | Có xác minh artifact trước promotion? |
| Admission policy | Có chặn artifact thiếu hoặc sai bằng chứng? |
| Runtime | Có theo dõi drift và image identity đang chạy? |

### 3.2. Trust boundary

Không phải mọi job trong CI đều có cùng mức tin cậy:
- Pull request từ fork có thể chứa code chưa được tin cậy.
- Build job có quyền publish artifact có tác động cao hơn test job.
- Job có quyền ký artifact phải được bảo vệ nghiêm ngặt.
- Deployment job có quyền production cần identity riêng.
- Runner dùng chung có thể tạo rủi ro cross-job nếu không được cô lập.

Tách job theo quyền và trust level. Không cấp signing credential hoặc production deploy permission cho workflow chạy code tùy ý từ fork.

## 4. Bảo vệ source và build definition

### 4.1. Source repository

Kiểm soát tối thiểu:
- Protected branch.
- Required review và status checks.
- CODEOWNERS hoặc cơ chế review cho pipeline/security policy.
- Commit history và audit.
- MFA/SSO cho contributor có quyền.
- Quy trình xử lý secret lộ trong Git.
- Kiểm soát force push và branch deletion.
- Xác định rõ ai được tạo release tag.

Signed commit/tag có thể bổ sung bằng chứng về identity của người ký, nhưng vẫn phải kiểm tra policy review và quyền của signer. Chữ ký commit không chứng minh code an toàn.

### 4.2. Build script và workflow là code có quyền

Một thay đổi trong pipeline có thể:
- Gửi secret ra ngoài.
- Thay dependency source.
- Bỏ qua test hoặc scanner.
- Ký artifact khác với artifact được kiểm thử.
- Publish tag ghi đè.
- Tạo provenance giả.

Bảo vệ workflow:
- Review riêng thay đổi trong pipeline.
- Pin action/plugin theo immutable commit hoặc version được kiểm soát.
- Giới hạn quyền token theo job.
- Tách build, sign, attest và deploy.
- Không cho PR untrusted gọi job ký.
- Dùng protected environment cho production approval.
- Audit thay đổi policy.

### 4.3. Build từ commit bất biến

Release manifest nên chỉ ra commit SHA đầy đủ và artifact digest. Không build production từ branch head có thể thay đổi sau approval.

Nếu pipeline nhận tag, xác minh tag trỏ tới commit được chấp thuận. Không chỉ tin tên tag như **v17.0.0**.

## 5. Bảo vệ dependency và build inputs

### 5.1. Pin dependency

Dùng lockfile và version constraint rõ cho:
- Package manager.
- Base image.
- OS packages.
- Compiler/build tool.
- Helm chart.
- Terraform provider/module.
- Git submodule.
- Build action/plugin.
- Code generator.

Nếu dùng version range rộng hoặc floating tag, cùng một source commit có thể tạo artifact khác vào thời điểm khác.

### 5.2. Verify checksum và package signature

Khi package repository hỗ trợ checksum hoặc chữ ký:
- Xác minh theo trust root của package source.
- Lưu package version và digest.
- Chỉ dùng repository được phê duyệt.
- Chặn package source không mong muốn.
- Ghi nhận dependency resolution trong provenance/SBOM.

Checksum từ cùng một nguồn không độc lập với nguồn đó. Nếu attacker kiểm soát cả package và checksum được tải cùng nơi, checksum không bảo vệ khỏi source compromise.

### 5.3. Dependency confusion và typosquatting

Rủi ro xuất hiện khi package manager chọn nhầm package public có tên trùng package nội bộ hoặc người phát triển gõ sai tên package.

Biện pháp:
- Namespace/scope package nội bộ.
- Ưu tiên private registry/proxy được quản lý.
- Khóa package source và registry order.
- Pin exact version và checksum.
- Review dependency addition.
- Theo dõi package mới và maintainer change.
- Hạn chế egress từ build runner.

### 5.4. Base image

Base image cũng là dependency. Ghi:
- Image name và digest.
- OS release.
- Package inventory.
- Builder/base image provenance nếu có.
- Patch policy.
- Scan result và timestamp.

Không dùng tag mutable như **latest** làm cơ sở tái hiện. Cập nhật base image cần là một thay đổi được kiểm thử và tạo artifact mới.

## 6. Build trong môi trường đáng tin cậy

### 6.1. Runner isolation

Build runner nên:
- Ephemeral hoặc được tái tạo sạch sau job.
- Cô lập filesystem và process.
- Không chia sẻ writable cache không tin cậy.
- Có network egress giới hạn.
- Không chạy privileged nếu không cần.
- Có resource/time limit.
- Dùng identity riêng theo job.
- Xóa workspace và credential sau khi hoàn tất.

Runner persistent có thể giữ malware, credential hoặc file bị sửa từ job trước. Nếu buộc phải dùng runner lâu dài, cần kiểm soát vệ sinh, isolation và audit chặt.

### 6.2. Secret trong build

Không truyền secret nếu build không cần. Nếu cần:
- Cấp short-lived credential.
- Dùng secret mount/credential broker thay vì ghi vào command line.
- Không expose secret cho untrusted pull request.
- Không in environment hoặc build context có secret.
- Không nhúng credential vào image layer.
- Thu hồi credential sau job.
- Kiểm tra artifact và build logs để phát hiện secret leakage.

Build output có thể chứa secret vô tình nếu file được copy vào image hoặc cache. Secret scanning cần kiểm tra source, build output và artifact phù hợp.

### 6.3. Cache là một input

Cache package/build có thể làm build nhanh hơn nhưng cũng là nguồn dữ liệu có thể bị poisoning.

- Tách cache theo trust boundary.
- Không cho untrusted job ghi cache mà trusted release job sử dụng.
- Key cache theo dependency lockfile và tool version.
- Xác minh checksum của downloaded artifact.
- Xóa hoặc rotate cache khi nghi compromise.
- Ghi rõ cache policy trong build definition.

### 6.4. Reproducible build

Reproducible build hướng tới cùng source và build inputs tạo ra cùng artifact bytes/digest. Điều này hỗ trợ phát hiện build environment bị thay đổi và tăng khả năng xác minh độc lập.

Không phải mọi build đều reproducible ngay:
- Timestamp có thể thay đổi.
- File order hoặc archive metadata có thể không ổn định.
- Compiler/build tool có thể tạo output khác nhau.
- Dependency có thể floating.
- Build có thể phụ thuộc network hoặc environment variable.

Pin inputs và loại bỏ nondeterminism khi có thể. Nếu chưa thể reproducible, provenance vẫn cần ghi chính xác builder và resolved dependencies; không tuyên bố reproducibility khi chưa kiểm chứng.

## 7. Tạo artifact bất biến và quản lý digest

### 7.1. Build một lần, promote cùng artifact

Quy trình khuyến nghị:
1. Build artifact từ commit đã được chấp thuận.
2. Tạo digest.
3. Ký digest và tạo attestation.
4. Quét artifact và đánh giá policy.
5. Đưa artifact vào registry được quản lý.
6. Promote cùng digest qua integration, staging, pre-production và production.
7. Không rebuild chỉ vì đổi environment.

Environment-specific config nên được cung cấp ngoài artifact hoặc được tạo thành artifact/config revision có version riêng.

### 7.2. Tag không phải identity

Ví dụ không nên dùng tag làm bằng chứng duy nhất:

```text
registry.example.com/catalog-api:stable
registry.example.com/catalog-api:production
registry.example.com/catalog-api:latest
```

Các tag này có thể trỏ tới digest mới. Deployment manifest nên tham chiếu digest đã được xác minh:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
```

Digest ở ví dụ chỉ minh họa định dạng. Pipeline phải thay bằng digest thực từ build result. Nếu artifact là multi-platform OCI index, digest có thể định danh index; runtime chọn manifest con phù hợp kiến trúc theo metadata của index.

### 7.3. Kiểm tra artifact sau publish

Sau khi push:
- Resolve digest từ registry.
- So sánh với digest build output.
- Kéo artifact theo digest và xác minh lại.
- Xác minh signature/attestation gắn đúng digest.
- Kiểm tra manifest, platform và layer.
- Xác minh registry không thay nội dung.
- Lưu registry URI và digest vào release manifest.

Không chỉ tin log "push succeeded" nếu pipeline chưa ghi nhận digest cuối cùng.

## 8. Chữ ký artifact: key-based và keyless

### 8.1. Mô hình key-based

Trong mô hình truyền thống:
- Private signing key được giữ trong KMS/HSM hoặc signing service.
- Pipeline được cấp quyền ký có kiểm soát.
- Public key/trust bundle được phân phối tới verifier.
- Key rotation và revocation có quy trình.
- Access log cho mọi lần ký.

Không lưu private key dài hạn trong repository hoặc build image. Nếu phải dùng file key trong lab, chỉ dùng key test, giới hạn quyền và không đưa vào production.

### 8.2. Mô hình keyless

Keyless signing dùng identity ngắn hạn từ identity provider, thường thông qua OIDC, để ký artifact. Chữ ký có thể được ghi vào transparency log và gắn với certificate identity/issuer.

Verifier cần kiểm tra chính xác:
- OIDC issuer.
- Certificate identity/subject.
- Workflow/repository identity.
- Certificate validity và trust root.
- Transparency log inclusion/proof theo policy/tool.
- Artifact digest.

Keyless không có nghĩa là không cần trust policy. Nếu verifier chấp nhận quá rộng mọi identity từ một issuer, workflow không đáng tin vẫn có thể được chấp nhận.

### 8.3. Ví dụ ký và xác minh bằng Cosign

Ví dụ key-based trong lab:

```text
IMAGE="registry.example.com/catalog-api@sha256:<actual-digest>"

cosign sign --key cosign.key "$IMAGE"
cosign verify --key cosign.pub "$IMAGE"
```

Ví dụ keyless:

```text
IMAGE="registry.example.com/catalog-api@sha256:<actual-digest>"

cosign sign "$IMAGE"

cosign verify \
  --certificate-identity "https://github.com/example-org/catalog/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  "$IMAGE"
```

Các identity và issuer là ví dụ. Phải thay bằng identity thực của builder/workflow được phê duyệt. Cú pháp và mặc định của Cosign cần được kiểm tra theo version công cụ đang pin.

Không xác minh chỉ bằng tên repository chung nếu nhiều workflow hoặc branch có thể phát hành artifact. Policy nên xác định workflow path, ref, issuer và builder identity cụ thể.

### 8.4. Signature verification không phải vulnerability scan

Signature trả lời "identity nào ký digest này?". Scanner trả lời "có vấn đề đã biết nào được phát hiện trong artifact tại thời điểm scan?". Cần cả hai policy nếu yêu cầu cả provenance và security posture.

## 9. Provenance attestation và SLSA

### 9.1. Provenance nên chứa gì?

Một provenance statement cần liên kết:
- Subject artifact và digest.
- Predicate type/schema.
- Build definition.
- Source URI và resolved commit.
- Builder identity.
- Invocation ID.
- Resolved dependencies.
- Build parameters có ý nghĩa bảo mật.
- Metadata về thời gian và môi trường build.

Không đưa secret, token hoặc dữ liệu nhạy cảm vào predicate.

### 9.2. Ví dụ cấu trúc SLSA provenance

Đoạn dưới đây là minh họa rút gọn theo ý tưởng SLSA provenance; production cần tuân thủ schema/version được chọn và phát sinh từ builder đáng tin cậy:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.com/catalog-api",
      "digest": {
        "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.com/build-type/v1",
      "externalParameters": {
        "source": "https://github.com/example-org/catalog",
        "ref": "refs/heads/main"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://github.com/example-org/catalog",
          "digest": {
            "gitCommit": "7c1d8a4..."
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.com/builders/release-v3"
      },
      "metadata": {
        "invocationId": "build-8421"
      }
    }
  }
}
```

Verifier không nên chỉ kiểm tra JSON có mặt. Cần xác minh attestation được ký bởi builder identity được chấp nhận, subject digest khớp image đang deploy và các source/build field đáp ứng policy.

### 9.3. SLSA là framework, không phải nhãn marketing

SLSA cung cấp framework để nâng mức bảo đảm cho software supply chain, đặc biệt build provenance và build platform. Level hoặc claim chỉ có ý nghĩa khi được đánh giá theo yêu cầu cụ thể của phiên bản framework.

Không kết luận "SLSA compliant" chỉ vì pipeline sinh một file provenance. Cần xác minh:
- Builder đáp ứng yêu cầu tương ứng.
- Provenance được tạo bởi platform đáng tin.
- Source và build parameters được xác thực.
- Build isolation và control phù hợp.
- Attestation không thể bị job untrusted tự tạo rồi tự ký.

### 9.4. Verify attestation bằng Cosign

Ví dụ:

```text
IMAGE="registry.example.com/catalog-api@sha256:<actual-digest>"

cosign attest --yes \
  --type slsaprovenance \
  --predicate provenance.json \
  "$IMAGE"

cosign verify-attestation \
  --type slsaprovenance \
  --certificate-identity "https://github.com/example-org/catalog/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  "$IMAGE"
```

Đây là minh họa thao tác. Cần kiểm tra version Cosign, predicate type, schema, signer identity và cách parse payload. Một attestation có thể hợp lệ về chữ ký nhưng chứa source hoặc builder không được policy cho phép.

## 10. SBOM và vulnerability evidence

### 10.1. Gắn SBOM với artifact

SBOM cần xác định:
- Subject artifact/digest.
- Format và spec version.
- Generator/tool version.
- Thời điểm tạo.
- Package/component inventory.
- Dependency relationships.
- License metadata nếu cần.

SBOM nên được tạo từ artifact cuối cùng hoặc build output tương ứng, không chỉ từ source manifest nếu image còn có package được thêm trong build stage.

### 10.2. SPDX và CycloneDX

SPDX và CycloneDX đều có thể mô tả software components và metadata. Tổ chức cần chọn format phù hợp với toolchain và policy, đồng thời pin version/schema để parser có kết quả nhất quán.

### 10.3. Vulnerability gate

Một policy có thể xem xét:
- Severity.
- Exploitability/known exploited status.
- Reachability nếu scanner hỗ trợ.
- Runtime exposure.
- Fix availability.
- Exception/mitigation.
- Age của scan và vulnerability database.

Không nên dùng severity đơn lẻ làm quyết định tuyệt đối. Một critical vulnerability không reachable vẫn cần đánh giá; một medium vulnerability có exploit đang hoạt động trong exposed component có thể cần ưu tiên cao.

### 10.4. Scan lại khi threat intelligence đổi

Artifact digest không đổi nhưng vulnerability database có thể cập nhật. Vì vậy:
- Lưu SBOM theo digest.
- Lưu scan report, scanner version và DB timestamp.
- Có thể rescan artifact đã phát hành.
- Có policy xử lý artifact đã deploy khi xuất hiện CVE mới.
- Liên kết CVE với service/version đang chạy.

## 11. Kiểm soát registry và artifact storage

### 11.1. Registry permissions

Tách quyền:
- Build job: push artifact vào repository được chỉ định.
- Signing job: ký digest sau khi build/policy pass.
- Release job: đọc artifact và bằng chứng.
- Deployment identity: chỉ deploy artifact đã được phê duyệt.
- Developer: không mặc định có quyền overwrite release artifact.

Dùng least privilege và repository/project scope. Không chia sẻ một registry credential có quyền admin cho mọi pipeline.

### 11.2. Immutable tags và retention

Nếu registry hỗ trợ immutable tag, bật cho release namespace. Dù vậy, deploy bằng digest vẫn là lựa chọn rõ ràng hơn cho identity.

Retention cần giữ:
- Artifact đang chạy.
- Version trong rollback window.
- Signature và attestation.
- SBOM/scan evidence.
- Build logs và release manifest theo policy.

Xóa artifact cũ quá sớm có thể làm rollback không thực hiện được. Giữ vô hạn làm tăng chi phí và bề mặt dữ liệu; đặt retention theo release/incident requirement.

### 11.3. Replication và mirror

Khi replicate artifact giữa region/registry:
- Kiểm tra digest ở source và destination.
- Bảo toàn signature/attestation hoặc referrer liên quan.
- Xác minh metadata sau replication.
- Không giả định copy tag bảo toàn trust evidence.
- Ghi lại mirror URI và digest.
- Test pull từ đúng registry mà production sẽ dùng.

### 11.4. Không tin cache hoặc mirror chỉ vì nội bộ

Registry nội bộ vẫn có thể bị xâm nhập hoặc misconfigure. Giữ signature verification tại release/admission boundary, audit write access và kiểm tra digest sau mirror.

## 12. Release manifest và promotion cùng digest

### 12.1. Release manifest

Một release record nên chứa:

```yaml
release:
  id: catalog-api-2026-11-30-17
  source:
    repository: https://github.com/example-org/catalog
    commit: 7c1d8a4
  artifact:
    uri: registry.example.com/catalog-api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  evidence:
    signature: verified
    provenance: verified
    sbom: sbom-catalog-v17
    vulnerability_scan: scan-catalog-v17
  approvals:
    staging: approved
    production: pending
```

Đây là ví dụ record; production cần dùng schema được quản lý và lưu evidence reference có thể truy xuất, không chỉ ghi trạng thái text.

### 12.2. Promotion không rebuild

Luồng chuẩn:

1. Build artifact từ source commit được duyệt.
2. Lấy digest từ build/push result.
3. Tạo signature, provenance và SBOM.
4. Verify chữ ký và provenance.
5. Scan artifact và evaluate policy.
6. Deploy digest vào integration.
7. Rehearse cùng digest ở staging/pre-production.
8. Promote digest đó lên production.
9. Ghi release ID, digest, config revision và approval.

Nếu cần rebuild do security patch hoặc config baked-in thay đổi, đó là artifact mới với digest mới và cần evidence mới.

### 12.3. Image tag sau promotion

Tag như **staging**, **candidate** hoặc **production** có thể hữu ích cho con người, nhưng deployment automation phải resolve và pin digest. Nếu tag được di chuyển sau approval, release manifest vẫn phải chỉ ra digest đã được phê duyệt.

## 13. Verification policy trước khi phát hành

### 13.1. Policy nên kiểm tra điều gì?

Một release gate có thể yêu cầu:

- Artifact reference dùng digest, không chỉ tag.
- Signature hợp lệ.
- Signer identity đúng repository/workflow/issuer.
- Provenance subject digest khớp artifact.
- Source repository và commit được cho phép.
- Builder identity nằm trong allowlist.
- Build type/workflow version được phê duyệt.
- SBOM tồn tại và gắn đúng digest.
- Vulnerability scan còn mới và đạt threshold.
- License policy đạt hoặc có exception.
- Artifact đã qua stage bắt buộc.
- Approval hợp lệ cho environment.
- Release manifest không bị thay đổi sau approval.

### 13.2. Policy-as-code

Policy cần version hóa và review như source code. Có thể dùng OPA/Gatekeeper, Kyverno, admission controller, CI policy engine hoặc release orchestration service.

Policy phải xác định:
- Subject cần verify.
- Trust roots.
- Allowed signer identities.
- Predicate types và schema versions.
- Required source/build fields.
- Vulnerability thresholds.
- Exception scope/expiry.
- Failure behavior khi registry/verification service unavailable.

Không hard-code policy chỉ dựa vào tag hoặc repository name. Dùng digest và identity claims đã xác thực.

### 13.3. Fail closed và availability

Nếu verifier hoặc registry không truy cập được:
- Production deployment thường nên fail closed nếu chưa có bằng chứng tin cậy.
- Có thể cache trust metadata đã xác minh theo policy và thời hạn.
- Cần định nghĩa behavior khi transparency log tạm unavailable.
- Emergency override phải có người có thẩm quyền, expiry và audit.

Không biến outage của verification service thành lý do tự động bỏ qua kiểm tra.

## 14. Xác minh tại Kubernetes admission và runtime

### 14.1. CI verification không đủ

Một pipeline có thể verify artifact nhưng manifest bị sửa sau đó, hoặc một actor khác tạo Pod ngoài pipeline. Admission boundary giúp áp policy với mọi workload được tạo trong cluster.

Admission policy có thể kiểm tra:
- Image reference dùng digest.
- Signature hợp lệ theo trust policy.
- Provenance/attestation đủ điều kiện.
- Namespace/environment có policy tương ứng.
- Image registry nằm trong allowlist.
- Không cho workload dùng image không được phê duyệt.

### 14.2. Admission controller

Có thể triển khai verifier/attestation policy bằng công cụ như policy engine hoặc image verification controller. Cần kiểm tra:
- Controller có hỗ trợ đúng OCI format và signature backend?
- Referrer/attestation được tìm ở registry nào?
- Có verify certificate identity và issuer không?
- Có cache và timeout behavior?
- Failure policy là Fail hay Ignore?
- Namespace selector có bao phủ đúng workload?
- Có hỗ trợ multi-arch digest và mirror?
- Policy update có được review/test?

Không coi chỉ cài admission controller là đủ. Phải thử cả artifact hợp lệ, thiếu signature, sai signer, provenance sai subject và verifier unavailable.

### 14.3. Ví dụ policy logic

Pseudocode:

```text
for each container image in admitted workload:
    require image reference contains immutable digest
    verify signature for that exact digest
    require signer identity in approved release identities
    verify provenance subject equals image digest
    require source repository and commit are approved
    require builder identity is trusted
    require required SBOM and scan evidence exist
    reject if evidence is expired or policy fails
```

Đây là logic mô tả, không phải cú pháp hoàn chỉnh của một admission product. Implementation cần map đúng API và semantics của công cụ.

### 14.4. Runtime drift

Admission kiểm tra lúc tạo workload. Sau đó cần:
- Theo dõi image digest đang chạy.
- Đối chiếu với release manifest.
- Phát hiện workload được tạo ngoài pipeline.
- Theo dõi image pull error hoặc mirror mismatch.
- Audit thay đổi Pod template.
- Cảnh báo khi workload chạy digest không còn được policy cho phép.

Kubernetes status có thể hiển thị image ID/digest được runtime sử dụng; đối chiếu với desired image digest và registry evidence. Không chỉ so sánh tag.

## 15. TOCTOU và các điểm kiểm tra phải gắn cùng digest

TOCTOU (time-of-check to time-of-use) xảy ra khi artifact được kiểm tra và artifact được triển khai không còn là cùng một đối tượng.

Ví dụ:
1. Pipeline scan tag **catalog-api:candidate**.
2. Tag bị ghi đè sau scan.
3. Deployment kéo tag mới.
4. Production chạy artifact chưa được scan.

Giảm rủi ro:
- Resolve tag thành digest ngay sau build.
- Scan, sign, attest và verify theo digest.
- Release manifest lưu digest.
- Deploy bằng digest.
- Admission verify đúng digest trong Pod spec.
- Không resolve lại tag sau approval.
- Xác minh digest sau mirror/replication.
- Bảo vệ release manifest và approval record khỏi sửa đổi.

Cùng nguyên tắc áp dụng cho Helm chart, package, function bundle và binary: dùng content digest/checksum, signature và immutable release record.

## 16. Bảo vệ các loại artifact ngoài container image

| Artifact | Định danh nội dung | Bằng chứng nên lưu |
|---|---|---|
| Container image | OCI digest | Signature, provenance, SBOM, scan |
| Helm chart | Package digest | Signature/provenance, chart version, values review |
| Terraform module/provider | Version + package checksum | Source provenance, provider lockfile, signature nếu hỗ trợ |
| Function ZIP/bundle | SHA-256 checksum | Signature, source/build provenance, SBOM |
| VM image | Image ID/content digest | Build provenance, package inventory, scan |
| Static asset bundle | Archive/content digest | Signature, source commit, build attestation |
| Binary/library | SHA-256/package digest | Signature, provenance, SBOM, license scan |
| ML model artifact | Model file digest | Dataset/model lineage, builder identity, evaluation evidence |

Không phải mọi registry hoặc ecosystem hỗ trợ cùng một signature/attestation standard. Khi thiếu native referrer, có thể lưu sidecar metadata trong evidence store có access control và binding digest rõ.

## 17. Ứng phó khi phát hiện artifact hoặc signer bị xâm phạm

### 17.1. Artifact digest bị nghi ngờ

1. Đánh dấu digest không còn được phép promote.
2. Chặn deploy mới qua release/admission policy.
3. Tìm mọi environment đang chạy digest đó.
4. Xác định source commit, builder run, signer và dependency.
5. Giữ lại artifact, provenance, SBOM, scan report và log phục vụ điều tra.
6. Dừng hoặc cô lập workload theo mức độ ảnh hưởng.
7. Build artifact mới từ source đã kiểm tra.
8. Ký/attest lại bằng trust identity sạch.
9. Re-deploy theo incident plan.
10. Đánh giá credential, cache, registry và pipeline có thể bị lộ.

Không xóa evidence trước khi hoàn tất điều tra.

### 17.2. Signing key hoặc OIDC identity bị compromise

- Thu hồi hoặc disable credential/key theo quy trình.
- Cập nhật trust policy để loại signer bị ảnh hưởng.
- Xác định khoảng thời gian và digest đã được signer phát hành.
- Kiểm tra transparency log và audit.
- Re-verify artifact cần giữ lại bằng trust root mới.
- Rotate credential và giảm quyền.
- Kiểm tra pipeline/workflow thay đổi.
- Tạo lại signature/attestation sau khi xác minh nguồn.

Nếu signer identity là một workflow rộng, thu hẹp trust policy theo repository, workflow path, branch/ref và environment.

### 17.3. Vulnerability mới được công bố

Artifact có thể có signature và provenance hoàn toàn hợp lệ nhưng sau đó xuất hiện CVE mới. Quy trình:
- Tìm artifact theo SBOM/component.
- Xác định version đang chạy.
- Đánh giá exploitability và exposure.
- Xác định fix/mitigation.
- Build artifact mới.
- Scan lại.
- Promote/rollback theo incident priority.
- Cập nhật exception và expiry nếu chưa thể patch ngay.

Provenance không thay thế vulnerability management.

## 18. Quản lý ngoại lệ và audit

### 18.1. Exception phải có phạm vi và thời hạn

Nếu một artifact chưa đáp ứng policy nhưng cần phát hành khẩn cấp, exception nên ghi:
- Artifact digest chính xác.
- Service/environment.
- Policy nào được miễn.
- Lý do và incident/change ID.
- Risk owner và approver.
- Mitigation/compensating control.
- Expiry timestamp.
- Điều kiện đóng exception.

Không tạo wildcard exception cho toàn repository hoặc tag mutable.

### 18.2. Audit trail

Lưu:
- Source commit và review.
- Build run ID/builder identity.
- Artifact digest.
- Signature verification result.
- Provenance verification result.
- SBOM/scan reference và timestamp.
- Policy version/result.
- Approval identity/time.
- Environment và deployment revision.
- Rollback/promotion events.
- Exception và revoke events.

Audit record phải cho phép trả lời "artifact nào đang chạy, được build từ đâu, ai ký, ai phê duyệt và policy version nào đã cho phép?".

## 19. Ví dụ thực hành: phát hành Catalog API có provenance

### 19.1. Bối cảnh

Catalog API được build từ repository chính thức. Production chỉ chấp nhận image:
- Được build bởi release workflow đã bảo vệ.
- Từ protected branch.
- Có digest cố định.
- Có signature từ identity được phép.
- Có SLSA provenance với subject khớp digest.
- Có SBOM.
- Không vi phạm vulnerability/license policy.
- Được deploy bằng cùng digest đã qua staging.

### 19.2. Pipeline

1. Review và merge source commit.
2. Build trong ephemeral trusted runner.
3. Resolve dependency từ lockfile và registry được duyệt.
4. Build OCI image.
5. Push image và lấy digest.
6. Generate SBOM từ artifact.
7. Generate provenance từ trusted builder.
8. Ký image digest và attest evidence.
9. Verify signature identity và provenance subject.
10. Scan image và evaluate policy.
11. Deploy digest vào integration/staging.
12. Rehearse rollout/rollback.
13. Production gate verify lại evidence.
14. Deploy đúng digest.
15. Admission controller kiểm tra image khi workload được tạo.
16. Lưu release manifest và audit trail.

### 19.3. Điều kiện từ chối

Từ chối phát hành nếu:
- Image chỉ được tham chiếu bằng tag.
- Digest build output khác digest registry.
- Signature sai identity hoặc issuer.
- Provenance subject không khớp digest.
- Source commit không thuộc repository/branch được phép.
- Builder không nằm trong allowlist.
- SBOM thiếu hoặc gắn nhầm artifact.
- Scan quá cũ hoặc vượt threshold.
- Release manifest thay đổi sau approval.
- Admission verifier không thể xác minh theo policy.

### 19.4. Rollback

Rollback cần:
- Chọn digest trước đã được verify.
- Kiểm tra provenance/signature còn được trust.
- Kiểm tra schema/config tương thích.
- Deploy digest cũ theo rollout strategy phù hợp.
- Xác minh runtime image ID.
- Ghi rollback release ID.
- Không dùng lại tag cũ mà chưa resolve digest.

Nếu digest cũ bị thu hồi vì compromise hoặc vulnerability, không được rollback về nó chỉ vì từng chạy ổn. Chọn một artifact đã được xác minh khác hoặc forward fix.

## 20. Checklist trước khi phát hành

| Hạng mục | Câu hỏi kiểm tra | Bằng chứng |
|---|---|---|
| Source | Repository/commit có được duyệt? | Commit SHA và review |
| Pipeline | Build definition có được bảo vệ? | Workflow revision |
| Builder | Runner/builder identity có đáng tin? | Builder attestation |
| Dependencies | Lockfile/source/checksum đã xác minh? | Dependency resolution |
| Artifact | Có digest bất biến? | Registry digest |
| Signature | Chữ ký hợp lệ và signer đúng? | Verify report |
| Provenance | Subject/source/builder/build params đúng? | Provenance attestation |
| SBOM | SBOM gắn với digest cuối? | SPDX/CycloneDX report |
| Vulnerability | Scan đủ mới và đạt policy? | Scanner report/timestamp |
| License | License policy đạt? | License report/exception |
| Registry | Quyền push/pull/retention đúng? | Registry audit/config |
| Promotion | Staging và production dùng cùng digest? | Release manifest |
| Admission | Cluster verify cùng policy? | Admission test |
| Runtime | Image đang chạy khớp digest? | Runtime inventory |
| Exception | Có owner, scope, expiry? | Exception record |
| Rollback | Digest cũ còn trust và tương thích? | Rollback rehearsal |
| Audit | Có thể truy vết toàn chuỗi? | Release audit record |

## 21. Những sai lầm thường gặp

1. **Chỉ dùng tag để xác định artifact.** Tag có thể thay đổi; deploy theo digest.
2. **Tin checksum như bằng chứng nguồn gốc.** Hash chỉ nhận diện nội dung; cần signature và provenance.
3. **Tin chữ ký hợp lệ đồng nghĩa code an toàn.** Signer có thể build code độc hại; kiểm tra source, builder và policy.
4. **Chấp nhận mọi signer từ cùng OIDC issuer.** Trust quá rộng; ràng buộc identity vào repository/workflow/ref cụ thể.
5. **Tạo provenance thủ công trong job untrusted.** Attestation có thể bị làm giả; dùng trusted builder phát hành evidence.
6. **Không bind attestation với subject digest.** Evidence có thể thuộc artifact khác; kiểm tra digest chính xác.
7. **Tạo SBOM từ source nhưng không kiểm tra artifact cuối.** Package được thêm khi build có thể bị bỏ sót; tạo/đối chiếu SBOM cho artifact.
8. **Coi SBOM là danh sách đầy đủ tuyệt đối.** Tool và ecosystem có thể thiếu dữ liệu; ghi generator/version và coverage.
9. **Coi scan pass là bảo đảm không có CVE.** Database thay đổi và zero-day tồn tại; lưu timestamp và rescan.
10. **Dùng cache chung giữa PR untrusted và release trusted.** Cache poisoning có thể ảnh hưởng build; tách trust boundary.
11. **Đưa signing key vào repository hoặc image.** Key có thể bị lộ; dùng KMS/HSM hoặc keyless identity.
12. **Cho pull request fork dùng production secret.** Code untrusted có thể exfiltrate; tách workflow và quyền.
13. **Build lại image ở production.** Artifact khác với bản đã kiểm thử; promote cùng digest.
14. **Copy image sang mirror nhưng không kiểm tra digest.** Nội dung/referrer có thể không được bảo toàn; verify ở registry đích.
15. **Verify ở CI nhưng không có admission control.** Actor khác có thể tạo workload ngoài pipeline; enforce tại cluster boundary.
16. **Bỏ qua TOCTOU giữa scan và deploy.** Tag bị ghi đè sau scan; scan/sign/attest/deploy theo digest.
17. **Không bảo vệ pipeline configuration.** Attacker sửa workflow để ký artifact tùy ý; review và pin action.
18. **Không có key/identity rotation plan.** Credential compromise kéo dài; định nghĩa revoke, rotate và re-verify.
19. **Xóa artifact cũ trước khi rollback window kết thúc.** Không thể phục hồi; retention theo release policy.
20. **Rollback về digest đã bị thu hồi.** Artifact cũ có thể không còn đáng tin; verify trust và vulnerability trước rollback.
21. **Không có audit record liên kết commit-build-digest-deploy.** Khó điều tra; lưu release manifest và evidence.
22. **Exception không có expiry.** Policy bị vô hiệu lâu dài; giới hạn digest, scope, owner và thời hạn.

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Digest khác tag ở điểm nào?

*Gợi ý trả lời:* Tag là tên có thể được cập nhật để trỏ sang nội dung khác. Digest định danh nội dung theo hash và phù hợp để pin artifact đã kiểm thử.

**Câu 2.** Chữ ký số chứng minh điều gì và không chứng minh điều gì?

*Gợi ý trả lời:* Nó liên kết signer identity/key với digest theo trust policy. Nó không chứng minh code an toàn hoặc builder/source đáng tin nếu chưa kiểm tra thêm.

**Câu 3.** Provenance cần subject digest để làm gì?

*Gợi ý trả lời:* Để chứng minh các claim về source/builder/build run áp dụng cho đúng artifact đang xác minh, tránh dùng nhầm evidence của image khác.

**Câu 4.** SBOM và vulnerability scan khác nhau thế nào?

*Gợi ý trả lời:* SBOM liệt kê component/dependency; scanner đối chiếu artifact với vulnerability database/rules tại một thời điểm. Hai loại bằng chứng bổ sung cho nhau.

**Câu 5.** Vì sao cần pin digest xuyên staging và production?

*Gợi ý trả lời:* Để production chạy đúng nội dung đã kiểm thử và được ký/attest, không phụ thuộc tag có thể thay đổi.

**Câu 6.** Keyless signing có loại bỏ nhu cầu trust policy không?

*Gợi ý trả lời:* Không. Verifier vẫn phải kiểm tra issuer, certificate identity, workflow/repository/ref và trust root cụ thể.

**Câu 7.** Vì sao CI verification chưa đủ để bảo vệ cluster?

*Gợi ý trả lời:* Workload có thể được tạo từ đường khác hoặc manifest bị sửa sau CI. Admission policy xác minh image tại boundary tạo workload.

**Câu 8.** Nếu vulnerability mới được công bố cho một artifact đã ký và đang chạy, nên làm gì?

*Gợi ý trả lời:* Dùng SBOM tìm artifact bị ảnh hưởng, đánh giá exposure, tạo bản sửa, scan lại và triển khai theo incident policy. Signature/provenance hợp lệ không làm artifact miễn nhiễm với vulnerability mới.

## Kết luận

Bảo vệ artifact trước phát hành cần một chuỗi bằng chứng nối source commit, dependency, trusted builder, artifact digest, signature, provenance, SBOM, scan result và deployment record. Digest nhận diện nội dung; signature gắn nội dung với signer; provenance mô tả quá trình tạo; SBOM và scan hỗ trợ đánh giá thành phần cùng rủi ro đã biết. Không một bằng chứng riêng lẻ nào thay thế toàn bộ chuỗi.

Build một lần và promote cùng digest, xác minh evidence ở release gate và admission boundary, giới hạn quyền của runner/signer/registry, đồng thời quản lý TOCTOU, exception, retention và key rotation. Khi rollback, xác minh digest cũ vẫn đáng tin và tương thích với state hiện tại. Nhờ vậy, mỗi release có thể trả lời rõ artifact nào đang chạy, được build từ đâu, ai ký, policy nào đã chấp nhận và cách xử lý khi trust bị thay đổi.

