# Quét, xác minh và công bố cùng gói đã qua kiểm tra

Một pipeline CI/CD thường thực hiện các thao tác nghe rất hợp lý: build image, chạy test, quét lỗ hổng rồi push bản phát hành. Nhưng thứ tự và **đối tượng thực sự được kiểm tra** mới quyết định có thể tin bản phát hành hay không.

Ví dụ một pipeline dễ mắc lỗi:

~~~text
Build image :candidate          → test PASS
                               → quét PASS
Build image :production lần nữa → push :latest
Deploy :latest
~~~

Hai lần build có thể dùng **cùng commit** nhưng tạo **hai OCI artifacts khác nhau**: base image tag đã đổi, package repository cập nhật, timestamp/metadata khác, dependency không khóa, build arguments/cache khác hoặc registry exporter tạo manifest khác. Tag `:latest` cũng có thể được ghi đè sau khi kiểm tra.

**Bài toán cần giải quyết:** *Làm sao bảo đảm image được quét, chạy kiểm thử, ký/xác minh và công bố chính là cùng gói đã qua kiểm tra, không chỉ là image “được build từ cùng mã nguồn”?*

Nguyên tắc triển khai:

> **Build once → push candidate → lấy OCI digest → test và scan chính digest đó → đánh giá chính sách → ký và verify digest → chỉ công bố release tag trỏ đến digest đã duyệt → deploy bằng chính digest.**

Bài thuộc chương **Tích hợp CI/CD** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, kế thừa Docker Engine/image, Dockerfile/BuildKit, registry, Compose, giới hạn tài nguyên và bảo mật chuỗi cung ứng. Trọng tâm ở đây **không chỉ là chạy thêm scanner** mà là tạo một **chuỗi bằng chứng có thể kiểm tra** nối từ artifact được build tới artifact đang chạy ở production.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **source test**, **image smoke/integration test**, **image vulnerability scan**, **signature verification** và **deployment verification**.
2. Giải thích tại sao `git commit SHA`, image tag, local image ID và OCI manifest/index digest **không phải cùng một định danh**.
3. Xây dựng **single-artifact release pipeline**: một lần build, nhiều bước kiểm tra cùng digest.
4. Tạo candidate image bằng `docker buildx build --push`, lấy `containerimage.digest` từ `--metadata-file` hoặc CI action output.
5. Quét **`registry://image@sha256:...`** bằng Docker Scout hoặc scanner có hỗ trợ registry digest, không scan nhầm image local cùng tag.
6. Đặt fail-closed policy gate cho vulnerabilities, source/build provenance, SBOM, test và signer identity.
7. Test chính image digest đã push bằng `docker pull` và `docker run`, không rebuild một test image tương tự.
8. Dùng Cosign ký và verify image digest với chính xác OIDC issuer + signer identity hoặc public key được duyệt.
9. Gắn release tag lên **artifact đã kiểm tra** mà không build lại; đối chiếu digest sau promotion.
10. Biết khi nào promotion/copy có thể **đổi digest hoặc làm rơi signatures/attestations**.
11. Thiết kế pipeline GitHub Actions có thứ tự đúng, quyền token tối thiểu, image metadata và release audit.
12. Triển khai/rollback theo digest với Docker Compose hoặc orchestrator, kiểm tra artifact thực tế sau deploy.
13. Phân biệt kiểm tra một platform với kiểm tra toàn bộ **multi-platform OCI index**.
14. Xử lý thất bại scanner, registry, signer, policy hoặc manifest digest một cách an toàn.

**Phạm vi:** Docker Engine và Buildx, OCI registry, Linux containers; ví dụ GitHub Actions/GHCR minh họa. Tư duy áp dụng cho GitLab CI, Jenkins, Azure Pipelines hoặc các hệ thống CI khác, nhưng cú pháp/identity/token sẽ khác.

## 2. Nguyên tắc bất biến của một bản phát hành có kiểm chứng

~~~mermaid
flowchart LR
    SRC["Source commit + lockfiles"] --> TESTSRC["Unit tests / lint / SAST"]
    TESTSRC --> BUILD["Buildx: build once<br/>SBOM + provenance"]
    BUILD --> CAND["Push candidate to registry<br/>record digest D"]
    CAND --> TESTIMG["Pull and smoke/integration test<br/>image@D"]
    CAND --> SCAN["Scan image@D<br/>vulnerability + policy"]
    CAND --> EVID["Inspect provenance / SBOM<br/>subject = D"]
    TESTIMG --> GATE{"All required gates PASS?"}
    SCAN --> GATE
    EVID --> GATE
    GATE -->|Không| REJECT["Reject; không ký release"]
    GATE -->|Có| SIGN["Cosign sign image@D"]
    SIGN --> VERIFY["Verify digest D<br/>issuer + workflow identity"]
    VERIFY -->|Pass| TAG["Publish release tag → D<br/>no rebuild"]
    VERIFY -->|Fail| REJECT
    TAG --> CHECK["Verify tag resolves to D"]
    CHECK --> DEPLOY["Deploy image@D<br/>monitor + rollback"]
~~~

**Một OCI digest `D` đi xuyên suốt luồng.** Nếu một bước đang đọc `:candidate`, `:latest` hoặc `:release` thay vì `@sha256:D`, phải giải thích vì sao điều đó không tạo **time-of-check/time-of-use (TOCTOU)**: artifact được kiểm tra tại thời điểm A có thể không còn là artifact được dùng ở thời điểm B.

### 2.1. Bốn câu hỏi phải trả lời bằng bằng chứng

| Câu hỏi | Bằng chứng | Sai lầm hay gặp |
| --- | --- | --- |
| **Gói nào được build?** | Registry OCI digest `D`, image index/manifest metadata | Lấy Git SHA làm thay thế cho artifact digest |
| **Gói nào đã test/scan?** | Kết quả test/scan liên kết tới `image@D` và platform | Test `:candidate` rồi ký `:release` mới rebuild |
| **Ai chứng thực gói đó?** | Signature + trusted issuer/identity hoặc khóa; provenance builder/source | Chấp nhận bất kỳ chữ ký nào |
| **Gói nào được deploy?** | Deployment spec `image@D`, runtime image reference/digest | Deploy bằng `:latest` sau khi verify `@D` |

**Chỉ “CI xanh” không đủ.** Cần lưu lại mối liên hệ giữa CI run, source commit, builder, digest, test report, scanner/policy result, chữ ký và deployment record.

### 2.2. Định nghĩa “cùng gói”

Có ba cách hiểu cần phân biệt:

1. **Cùng tên/tag**: `team/api:1.2` trước và sau test. **Không đủ**, vì tag có thể đổi.
2. **Cùng source revision**: cùng `git commit`. **Không đủ**, vì build không nhất thiết bit-for-bit reproducible.
3. **Cùng content-addressed OCI artifact**: cùng manifest/index digest `sha256:...` theo định nghĩa OCI. Đây là **định danh nội dung của artifact được phát hành**, kết hợp verification/signature và policy.

Một ký số SHA-256 không phải phép màu: digest không chứng minh ai đã build, có CVE hay không. Nó giúp **ràng buộc các bước vào đúng đối tượng**, còn trust phải được thiết lập bằng cryptographic verification và pipeline policy.

## 3. Tag, Git SHA, image ID và digest

Giả sử registry chứa:

~~~text
ghcr.io/example-org/example-api:candidate-a17f...  # tag tạm
ghcr.io/example-org/example-api:release-42          # tag phát hành
ghcr.io/example-org/example-api@sha256:...          # digest reference
~~~

Các giá trị `example-org`, tag và digest đều **minh họa**, không phải tài nguyên bạn được phép push.

### 3.1. Định danh nào có thể thay đổi?

| Loại | Ý nghĩa | Có phù hợp làm khóa kiểm tra/release? |
| --- | --- | --- |
| Git commit SHA | Phiên bản mã nguồn | Có ích để truy nguyên, **không định danh image đã build** |
| Mutable tag `:latest` | Tên tham chiếu có thể bị ghi đè | Không dùng làm điểm tựa trust |
| Commit-derived tag `:sha-<commit>` | Tag giúp con người tra cứu | Có thể bị overwrite nếu registry không enforce immutable tags |
| Local `docker image inspect .Id` | Thường là image configuration digest | Không tự tương đương registry image manifest/index digest |
| OCI **manifest digest** | Digest của một manifest cho một platform | Dùng được nếu đúng artifact được test/ký |
| OCI **index digest** | Digest của multi-platform index (các platform manifests và descriptors) | Thường là release digest khi build multi-platform/attestations |
| Signature | Cryptographic assertion liên kết signer với digest | Chỉ đáng tin khi **verify key/identity/issuer** |
| Attestation | Lời xác nhận có cấu trúc về build/SBOM/test | Cần verify nguồn, subject digest, schema và policy |

**Không cắt ngắn digest để thực hiện verify.** Có thể rút gọn hiển thị trong logs, nhưng API/policy phải dùng đầy đủ giá trị `sha256:` cộng 64 hex characters.

### 3.2. OCI index có thể chứa attestations

~~~mermaid
flowchart TD
    TAG["candidate-<git-sha>"] --> IDX["OCI index digest D"]
    IDX --> AMD["linux/amd64 manifest digest A"]
    IDX --> ARM["linux/arm64 manifest digest B"]
    IDX --> ATT["BuildKit provenance/SBOM<br/>attestation descriptors"]
    AMD --> AL["Config + filesystem layers amd64"]
    ARM --> RL["Config + filesystem layers arm64"]
~~~

Nếu ký **index digest `D`**, chữ ký ràng buộc nội dung index tại thời điểm ký, bao gồm các descriptors của images và attestations được nhúng trong index. **Điều đó chưa đồng nghĩa mọi attestations đều là signed in-toto/DSSE riêng**; một admission policy có thể yêu cầu ký riêng predicate.

Nếu một công cụ promotion làm thay đổi annotations, manifest order, platform filters, media types hoặc nén/chuyển đổi blobs, **index/manifest digest có thể đổi**. Khi đó không được tuyên bố “gói y hệt” chỉ vì layers hoặc application behavior giống nhau.

### 3.3. Đặt một invariant bắt buộc

~~~text
BUILT_DIGEST     = sha256:abc...  (đọc sau push)
TESTED_DIGEST    = BUILT_DIGEST
SCANNED_DIGEST   = BUILT_DIGEST
SIGNED_DIGEST    = BUILT_DIGEST
PUBLISHED_DIGEST = BUILT_DIGEST
DEPLOYED_DIGEST  = BUILT_DIGEST
~~~

Đây là **quan hệ cần kiểm chứng**, không phải output thực tế. Nếu `PUBLISHED_DIGEST != BUILT_DIGEST` thì **fail release** và điều tra exporter/promotion trước khi sửa tags hoặc tự động ký lại một object chưa được quét.

## 4. Phân biệt kiểm tra mã nguồn và kiểm tra image đã dựng

Nhiều pipeline có source tests tốt nhưng vẫn thiếu artifact-level tests:

| Hoạt động | Đầu vào | Phát hiện điều gì? | Có chứng minh image đã push chạy được không? |
| --- | --- | --- | --- |
| Unit tests | Mã nguồn, dependencies | Logic hàm/đơn vị | **Không** |
| Lint/typecheck/SAST | Mã nguồn | Style/type và patterns rủi ro | **Không** |
| Dependency audit source | Lockfile/SBOM source | CVE trong dependencies đã khai báo | **Không đầy đủ** |
| Dockerfile checks | Dockerfile/build config | Unsafe instructions, secret misuse | **Không** |
| Build | Source + base images + toolchain | Artifact có thể được tạo | **Không** |
| **Container smoke test** | **`image@D` đã push** | Startup, entrypoint, health endpoint | **Có, trong phạm vi môi trường test** |
| **Integration test** | **`image@D`** + DB/broker thử nghiệm | Kết nối, migration, API flows | **Có, trong phạm vi test** |
| **Registry image scan** | **`registry://image@D`** | Package vulnerabilities theo advisory DB/scanner | **Quét đúng artifact**, không chứng minh mọi behavior |
| SBOM/provenance validation | OCI attestations và policy | Materials/builder/source/subjects | Chỉ khi **issuer/builder/provenance** đáng tin |
| Signature verification | `image@D` | Artifact được ký bởi signer tin cậy | **Không tự chứng minh tests/scans đã pass** |
| Deployment verification | Release manifest + runtime state | Image đang chạy đúng digest và policy | **Chỉ xác minh runtime subject**, vẫn cần health/monitoring |

**Phải chạy cả source-level và artifact-level checks** khi yêu cầu. Build lại một image test bằng lệnh khác sau khi candidate được push sẽ làm mất điều kiện “cùng artifact”.

### 4.1. Một smoke test thành công chưa phải integration test

Ví dụ image trả HTTP 200 tại `/health`, nhưng database credential/CA certificates/DB migration chưa được test. Một release gate có thể yêu cầu cả:

- **Smoke:** container có thể start dưới runtime non-root/entrypoint đúng.
- **Integration:** request truy cập API thực kết nối service dependencies thử nghiệm.
- **Security:** vulnerability/license/secrets policy.
- **Operational:** resource limits, logs, healthchecks, graceful shutdown, rollout.

Đừng ghi nhận “đã kiểm thử image” khi chỉ có `docker run image sh -c 'echo ok'`; lệnh đó có thể **override ENTRYPOINT**, không chạy ứng dụng phát hành.

### 4.2. Kết quả test cần gắn với digest và platform

Một release evidence record có thể ghi:

~~~json
{
  "source_revision": "REPLACE_WITH_FULL_GIT_SHA",
  "image": "ghcr.io/example-org/example-api",
  "digest": "sha256:REPLACE_WITH_64_HEX",
  "tested_platforms": ["linux/amd64"],
  "smoke": "passed",
  "integration": "passed",
  "vulnerability_policy": "passed",
  "provenance_check": "passed",
  "signer_identity_check": "passed",
  "ci_run": "REPLACE_WITH_CI_RUN_URL"
}
~~~

Đây chỉ là **mẫu dữ liệu quản trị**, không phải chứng cứ tự sinh/có chữ ký. Nếu bản release có `linux/arm64` nhưng `tested_platforms` chỉ ghi `amd64`, không được đánh dấu arm64 là đã kiểm tra.

## 5. Candidate registry trước release: tại sao phải push sớm?

Nếu muốn dùng một digest phát hành **thực** rồi quét và test đúng artifact, thường phải **xuất image bằng registry exporter** và lấy digest sau push:

~~~text
Buildx --push
  → candidate tag trong registry
  → OCI manifest/index digest D
  → mọi kiểm tra tiếp theo dùng registry://image@D
~~~

Đẩy candidate **không đồng nghĩa công bố một bản production release**, nếu thiết kế quyền và điều kiện dùng artifact đúng:

- Candidate tag chỉ dành cho CI/quarantine, không xuất hiện trong deploy manifests sản xuất.
- Registry có thể giới hạn candidate repo/namespace bằng ACL.
- Admission/deploy policy từ chối images chưa có signature/release approval đúng signer.
- Chỉ sau test/scan/policy mới publish release tag hoặc release metadata.
- Tách quyền push candidate khỏi quyền thay release tag khi CI platform hỗ trợ.
- Không để production tự động deploy mọi image theo pattern `:candidate-*`.

**Điểm nguy hiểm:** nếu deployment platform chỉ pull `:latest` và không kiểm tra chữ ký/approval, một candidate vừa được push vào cùng repo có thể bị dùng sai. Hãy xây release gates **ở nơi triển khai**, không chỉ tin quy tắc đặt tên.

### 5.1. Kết quả build đầu ra mới là nguồn digest đáng tin

CLI:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=min \
  --sbom=true \
  --metadata-file candidate-metadata.json \
  --tag "$IMAGE:$CANDIDATE_TAG" \
  --push \
  .
~~~

Trường trong metadata file:

~~~json
{
  "containerimage.digest": "sha256:REPLACE_WITH_64_HEX"
}
~~~

JSON minh họa; Buildx có thể thêm các trường khác. Trong GitHub Actions, `docker/build-push-action` có output `steps.build.outputs.digest`.

**Không lấy digest bằng cách `docker image inspect .Id` rồi coi đó là registry index digest**. Cũng không lấy digest từ một tag bị resolve lại vài giờ sau nếu chưa xác minh nó trùng digest được tạo ở build step.

### 5.2. Kiểm tra định dạng digest

~~~bash
# Bash, có jq: đọc digest từ build metadata
DIGEST="$(jq -r '."containerimage.digest" // empty' candidate-metadata.json)"

# Phải dừng nếu không phải đầy đủ SHA-256 digest
if [[ ! "$DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]; then
  echo "Build output has no valid OCI sha256 digest" >&2
  exit 1
fi

REF="$IMAGE@$DIGEST"
printf 'Validated candidate reference: %s\n' "$REF"
~~~

Nếu `DIGEST` rỗng, lỗi không được xử lý bằng cách chuyển sang `:latest`. Phải điều tra exporter, registry auth, Buildx version và `--metadata-file`.

## 6. Quét đúng registry digest, không quét nhầm local image

Công cụ quét có thể hỗ trợ nhiều kiểu đầu vào: source directory, image local, image ở registry, OCI archive hoặc SBOM. Hãy chọn nguồn một cách **tường minh**.

Ví dụ Docker Scout:

~~~bash
# REF = registry/image@sha256:... đã nhận từ build output
docker scout cves \
  --only-severity critical,high \
  --only-fixed \
  --exit-code \
  "registry://$REF"
~~~

Ý nghĩa:

- `registry://` ép đọc artifact từ registry, tránh vô tình lấy image local cùng tên.
- `$REF` là **image@digest**, không phải tag mutable.
- `--only-severity critical,high` giới hạn kết quả tới hai mức độ.
- `--only-fixed` chỉ tính những phát hiện có bản sửa được xác định bởi scanner, theo tiêu chí demo.
- `--exit-code` làm command fail khi có findings trong phạm vi lọc, để CI gate dừng.

**Đây là một policy ví dụ, không phải tiêu chuẩn an toàn phổ quát.** Tổ chức có thể còn chặn CVE không có fix nhưng đã bị khai thác, kiểm tra EPSS/CISA KEV, license, base-image freshness, malware, secrets hoặc rủi ro ứng dụng. Không tắt `--exit-code` chỉ để pipeline xanh.

### 6.1. Scan và policy evaluation là hai việc

~~~text
Scan/report:
  “Có 3 CVE high fixable và 1 CVE critical chưa có fix.”

Policy decision:
  “Release blocked vì có critical exploitable và một high fixable,
   trừ khi ngoại lệ được phê duyệt còn hiệu lực.”
~~~

Một scanner có thể xuất báo cáo nhưng **trả exit code 0** dù có findings, nếu không bật chế độ fail phù hợp. CI gate phải dựa vào **cơ chế exit code hoặc policy API rõ ràng**, không grep log bằng chuỗi “0 vulnerabilities”.

### 6.2. Không bỏ qua lỗi scanner

Ba trạng thái khác nhau:

| Kết quả | Ý nghĩa | Hành vi release |
| --- | --- | --- |
| Scan PASS, policy PASS | Artifact được đánh giá, không có vi phạm trong phạm vi policy | Tiếp tục các gates khác |
| Scan thành công nhưng policy FAIL | Có vi phạm đã xác định | **Chặn ký/phát hành** |
| Scan ERROR/UNKNOWN | Registry inaccessible, scanner fail, advisory DB unavailable | **Fail closed**; retry có giới hạn hoặc điều tra |

Không dùng `continue-on-error: true`, `|| true`, hoặc `exit 0` cho bước scanner **đang đóng vai trò release gate**. Nếu một scanner/plugin chỉ tạo report, phải có bước policy thực sự fail khi không đạt.

### 6.3. Scan theo platform và phạm vi package

Một OCI index có thể chứa `linux/amd64`, `linux/arm64` và các attestations. Scanner có thể quét một biến thể hoặc tập hợp platforms tùy phiên bản/options.

**Không giả định một báo cáo scan trên amd64 chứng minh arm64 sạch.** Với multi-platform release:

1. Liệt kê manifests bằng `docker buildx imagetools inspect "$REF"`.
2. Xác nhận scanner có quét từng platform được hỗ trợ.
3. Lưu coverage `platform → manifest digest → scan results`.
4. Chỉ chấp nhận index release nếu **mọi platform bắt buộc** đạt policy.
5. Không trộn phát hiện của build stages với final runtime packages mà không diễn giải rõ scope.

### 6.4. Advisory DB thay đổi theo thời gian

Một digest **không đổi** vẫn có thể nhận CVE findings mới sau release. Vì vậy:

- Ghi scanner/version/policy rules/time/advisory snapshot nếu có.
- Có chương trình rescanning images đã deploy theo advisory updates.
- Liên kết SBOM với release digest để tìm impacted deployments nhanh.
- Không coi scan PASS vào ngày phát hành là tuyên bố an toàn vĩnh viễn.

## 7. Xác minh provenance và SBOM cho cùng digest

Buildx có thể tạo **provenance** và **SBOM** khi build image:

~~~bash
docker buildx build \
  --provenance=mode=min \
  --sbom=true \
  --push \
  --tag "$IMAGE:$CANDIDATE_TAG" \
  .
~~~

Sau push, inspect **chính digest**:

~~~bash
docker buildx imagetools inspect "$REF"

docker buildx imagetools inspect "$REF" \
  --format '{{ json .Provenance.SLSA }}'

docker buildx imagetools inspect "$REF" \
  --format '{{ json .SBOM.SPDX }}'
~~~

Output có thể phụ thuộc platform và Buildx/BuildKit version; với multi-platform phải đọc metadata cho từng platform. `imagetools inspect` **đọc dữ liệu từ registry**, không phải một cryptographic verification của origin.

### 7.1. Các trường cần quan sát

| Bằng chứng | Kiểm tra | Nếu sai |
| --- | --- | --- |
| SLSA/in-toto `subject` | Có khớp artifact digest cần release? | Không chấp nhận attestation |
| Source repository/revision | Có đúng commit, origin và branch/ref đã duyệt? | Block hoặc điều tra builder |
| Builder identity/buildType | Có là CI builder được phép? | Không tin tự khai |
| Materials | Base digest, lockfiles/dependencies có thể truy xuất? | Yêu cầu provenance đầy đủ hơn |
| SBOM | Package names/versions/platform phù hợp runtime? | Scan lại hoặc sửa generation |
| Signature/attestation identity | Signed bởi đúng issuer/workflow/key? | Verify fail |
| Build arguments | Có rò rỉ token/password không? | Revoke/rotate secret, sửa build |

**Có JSON provenance/SBOM chưa đồng nghĩa có chữ ký độc lập.** BuildKit thường gắn attestations trong OCI index; nếu ký **đúng index digest cuối cùng** thì các descriptors nằm trong index được ràng buộc bởi chữ ký index, nhưng một admission controller có thể yêu cầu **Cosign-signed in-toto attestation riêng**.

### 7.2. mode=min và mode=max

- `mode=min`: ít metadata hơn; phù hợp nhiều pipeline khi muốn giảm nguy cơ lộ chi tiết build.
- `mode=max`: có thể bao gồm Dockerfile, source mappings và **giá trị build arguments**; hữu ích cho điều tra nhưng tăng disclosure risk.
- **Không bao giờ truyền secret qua `ARG` hoặc `--build-arg`**. Dùng BuildKit `RUN --mount=type=secret` và CI secret manager phù hợp.

Ví dụ thiết kế đúng:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=repo_token,required=true \
    test -s /run/secrets/repo_token
~~~

Nếu cần token ở build stage:

~~~bash
# BUILD_TOKEN lấy từ secret manager; không đưa literal vào source/console
docker buildx build \
  --secret id=repo_token,env=BUILD_TOKEN \
  --provenance=mode=max \
  .
~~~

Secret mount chỉ hạn chế lộ bằng cơ chế BuildKit; chính script trong `RUN` vẫn có thể tự in/copy secret nếu viết sai. Và secret của **build time** không tự trở thành runtime secret của container.

## 8. Ký và xác minh chính artifact đã vượt qua policy

Chỉ sau khi **source checks, image tests, vulnerability/policy và provenance gates PASS**, CI mới cấp chữ ký release cho artifact `image@D`.

~~~text
Candidate D:
  ├─ source tests: PASS
  ├─ image smoke/integration tests: PASS
  ├─ vulnerability/license/security policy: PASS
  ├─ provenance/SBOM evidence: PASS
  └─ approved release workflow: PASS
             ↓
        cosign sign image@D
             ↓
        cosign verify image@D
             ↓
         publish release tag
~~~

**Vì sao ký sau gate?** Nếu ký tất cả candidates ngay khi build xong rồi mới scan, một candidate chưa đạt chính sách vẫn có chữ ký của release workflow. Nếu admission policy của deployment chỉ kiểm tra chữ ký mà không kiểm tra policy verdict, nó có thể bị nhận nhầm là release đủ điều kiện.

### 8.1. Keyless Cosign dùng danh tính CI

Trong GitHub Actions có quyền OIDC (`id-token: write`), với Cosign đã cài và quyền ghi registry:

~~~bash
# REF phải là registry/image@sha256:D thật
cosign sign --yes "$REF"
~~~

Cosign keyless tạo ephemeral signing key, dùng OIDC identity của job để lấy chứng thư Fulcio và tạo bằng chứng transparency theo mô hình Sigstore. `--yes` chỉ chấp nhận bước xác nhận tương tác trong CI; **không phải bỏ kiểm tra chữ ký**.

Một thao tác keyless signing cần kết nối, registry và danh tính OIDC hợp lệ. **Không coi việc chạy câu lệnh này trên laptop không có OIDC là luôn thành công**.

### 8.2. Verify **đúng issuer + đúng workflow identity**

Ví dụ release workflow chỉ được phép chạy từ:

~~~text
https://github.com/example-org/example-api/.github/workflows/release.yml@refs/heads/main
~~~

với OIDC issuer:

~~~text
https://token.actions.githubusercontent.com
~~~

Xác minh:

~~~bash
EXPECTED_IDENTITY="https://github.com/example-org/example-api/.github/workflows/release.yml@refs/heads/main"
EXPECTED_ISSUER="https://token.actions.githubusercontent.com"

cosign verify "$REF" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"
~~~

Các giá trị `example-org/example-api` là **placeholder**. Cần thay bằng certificate identity thực tương ứng CI, có review policy. Nếu workflow nằm ở Git tag, reusable workflow, branch khác hoặc CI provider khác, identity có thể đổi. Không dùng wildcard `.*` làm quy tắc chấp nhận signer production.

### 8.3. Key-based signing là phương án khác

Với một managed signing key/KMS được tổ chức phê duyệt:

~~~bash
cosign sign --key KMS_OR_SECURE_KEY_REFERENCE "$REF"
cosign verify --key TRUSTED_PUBLIC_KEY_REFERENCE "$REF"
~~~

Placeholder không phải đường dẫn hợp lệ. Không lưu private signing key trong repository hoặc nhúng vào Docker image. Quản lý IAM, key rotation, KMS/HSM, audit và quy tắc signer authorization là phần bắt buộc của một pipeline có chữ ký đáng tin.

### 8.4. Image signature không tự ký các kết quả kiểm thử

Chữ ký Cosign cho `image@D` chứng minh cryptographic binding với signer đã được xác minh; nó **không tự chứng minh** scanner chạy, test PASS hoặc change request được phê duyệt.

Một deploy gate muốn đòi test/policy evidence có thể dùng:

- CI job attestation/provenance có `subject` đúng digest.
- Signed in-toto attestation cho test results hoặc SBOM nếu policy yêu cầu.
- Deployment controller/OPA/Kyverno hoặc hệ thống policy kiểm tra issuer, predicate và source.
- Hệ thống release metadata được ký hoặc quản trị chặt chẽ lưu test run ↔ digest.

**Đừng coi “signature hợp lệ” là đồng nghĩa “tất cả tiêu chí phát hành đã đạt”**, trừ khi danh tính signer và quy trình phát hành có kiểm soát đúng ngữ nghĩa đó.

### 8.5. Nếu policy cần SBOM được ký riêng

BuildKit thường gắn provenance/SBOM vào OCI index. Một số hệ thống policy cần **Cosign-signed in-toto attestation riêng**.

Sau khi xác minh rằng `imagetools inspect` lấy đúng SBOM của digest/platform:

~~~bash
docker buildx imagetools inspect "$REF" \
  --format '{{ json .SBOM.SPDX }}' > sbom.spdx.json

# Thực hiện bước kiểm tra schema/không rỗng/scope trước khi ký
test -s sbom.spdx.json

cosign attest --yes \
  --type spdxjson \
  --predicate sbom.spdx.json \
  "$REF"
~~~

Và bên nhận:

~~~bash
cosign verify-attestation \
  --type spdxjson \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER" \
  "$REF"
~~~

Đây là luồng **có điều kiện**: cần Cosign/OIDC hoặc khóa ký, registry permissions, SPDX hợp lệ và policy hiểu nội dung predicate. `verify-attestation` phải kiểm tra thêm **subject digest và nội dung predicate**, không chỉ chữ ký. Một SBOM có chữ ký vẫn có thể thiếu package hoặc được tạo bởi scanner lỗi thời.

## 9. Công bố không rebuild: promote/tag cùng digest

Bước publish đúng là **thay tên tham chiếu tới một artifact đã được duyệt**, không build lại một artifact mới từ cùng commit.

Giả sử:

~~~bash
IMAGE="ghcr.io/example-org/example-api"
DIGEST="sha256:REPLACE_WITH_REAL_64_HEX_DIGEST"
REF="$IMAGE@$DIGEST"
RELEASE_TAG="release-42"
~~~

Tất cả giá trị trên là ví dụ; **chưa chạy khi chưa thay bằng repository và digest thật có quyền ghi**.

### 9.1. Dùng imagetools create cho nguồn đã ở cùng registry

~~~bash
docker buildx imagetools create \
  --prefer-index=false \
  --metadata-file promoted-metadata.json \
  --tag "$IMAGE:$RELEASE_TAG" \
  "$REF"
~~~

Giải thích:

- Source `$REF` là image/index **đã có trong registry**, không đọc Dockerfile để rebuild.
- Với một source **image index**, `imagetools create` có thể tạo **carbon copy**; digest được giữ nguyên nếu bytes/index không đổi.
- Với một source **single-platform manifest**, tùy chọn `--prefer-index=false` tránh vô tình wrap nó thành image index mới trong tình huống hỗ trợ.
- Không thêm annotations, không lọc platforms, không thay media type khi mục tiêu là **giữ nguyên artifact digest**.
- `--metadata-file` ghi digest kết quả sau khi publish. **Phải đọc và so sánh** thay vì tin câu “retag luôn giữ digest”.

Docker Buildx có thể thay đổi behavior theo version/registry. Nếu `imagetools create` tạo index mới hoặc registry diễn giải lại manifest, digest đổi và cần **dừng release** để điều tra, không lặng lẽ ký/dán nhãn mới cho artifact chưa qua scan.

### 9.2. Kiểm tra digest sau promotion

~~~bash
PUBLISHED_DIGEST="$(
  jq -r '."containerimage.descriptor".digest // empty' promoted-metadata.json
)"

if [ "$PUBLISHED_DIGEST" != "$DIGEST" ]; then
  echo "Release digest changed during promotion; blocking release" >&2
  exit 1
fi

docker buildx imagetools inspect "$IMAGE:$RELEASE_TAG"
~~~

`jq` cần được cài; metadata file phải được tạo bởi bước trên. Với pipeline đủ nghiêm ngặt, kiểm tra thêm **digest trả về khi resolve tag từ registry** và fail nếu nó khác `D`. Kết quả metadata có thể được ghi nhầm do path/script, nên đối chiếu nguồn độc lập là hữu ích.

**Không dùng `docker build -t image:release .` tại bước publish.** Nó tạo một build khác và phá ý nghĩa “cùng artifact”, dù tình cờ có thể cho ra cùng digest.

### 9.3. Nguy cơ concurrency và release tags trùng

Hai workflow cùng chạy có thể đều pass rồi tranh ghi `:latest` hoặc `:production`. Một pipeline có thể verify digest `D1` nhưng workflow khác thay tag sang `D2` trước deploy.

Kiểm soát:

- Bật **immutable release tags** hoặc quy tắc không overwrite trên registry.
- CI dùng concurrency groups/locks cho môi trường phát hành.
- Có approval/protected environment và quyền ghi release tag riêng.
- Deploy bằng **digest** từ bản ghi release đã duyệt, không pull `:latest`.
- Sau publish, resolve tag và đối chiếu digest đã kiểm tra.

Tag có ích cho con người/automation discovery; **digest mới là source of truth của deployment**.

## 10. Promotion qua registry hoặc repository khác: kiểm tra lại integrity

Một số tổ chức dùng:

~~~text
CI candidate registry/repo → staging registry/repo → production registry/repo
~~~

Khi chuyển repository/registry, copy tool có thể:

- Chuyển media type Docker/OCI manifest.
- Recompress filesystem layers và cập nhật descriptors.
- Đổi annotations/index structure hoặc lọc platforms.
- Không copy OCI referrers, legacy Cosign signatures, SBOM/provenance artifacts.
- Chỉ copy platform image được chọn, làm rơi các platforms còn lại.
- Đặt một tag mới nhưng không giữ subject/digest gốc.

**Vì vậy “copy thành công” không đủ để kết luận same artifact.**

### 10.1. Các trường hợp có thể xảy ra

| Kết quả promotion | Có phải cùng artifact byte-identical không? | Chính sách |
| --- | --- | --- |
| Manifest/index digest ở đích đúng bằng `D`, blobs đều sẵn có | Có với đối tượng OCI được hash | Verify signatures/attestations ở đích |
| Digest khác dù layers ứng dụng giống | **Không** đối với OCI manifest/index identity | Không dùng test verdict cũ như bằng chứng cùng digest |
| Digest giống nhưng signatures không được mirror | Artifact cùng nội dung nhưng trust proof ở registry mới thiếu | Copy/resolve chữ ký đúng và verify lại |
| Chỉ có một platform trong index sau copy | Không còn cùng index multi-platform | Dừng nếu yêu cầu tất cả platforms |
| Trích `docker save` rồi `docker load` và repush | Có thể đổi manifest/index metadata, rơi attestations | Không giả định giữ digest, cần chứng cứ sau push |

### 10.2. Quy trình promotion có điều kiện

1. Ghi `source_ref=image@D` và image media type.
2. Chọn tool copy hỗ trợ **preserve digest, full platform index và OCI referrers** theo registry/protocol.
3. Copy image và metadata signatures/attestations đầy đủ.
4. Kiểm tra `destination_digest == D`; nếu không, có thay đổi nội dung OCI cần đánh giá.
5. `cosign verify` **tại destination reference** với trusted identity/key.
6. Kiểm tra SBOM/provenance/policy still bound tới đúng subject; đối với attestation độc lập kiểm tra subject/name semantics.
7. Chỉ sau khi đạt mới cập nhật release catalog/deploy manifest.

Một số cryptographic signatures chứa repository-specific claims hoặc signature storage khác nhau. **Đừng tự động tái ký image đã bị chuyển đổi** rồi khẳng định đó là “chính gói đã kiểm tra” khi digest không khớp. Nếu đích buộc chuyển đổi, cần **một quy trình đánh giá/phê duyệt mới cho artifact mới**.

## 11. Verify-before-deploy: không kiểm tra A rồi chạy B

Giả sử release catalog chỉ ra:

~~~text
image: ghcr.io/example-org/example-api
digest: sha256:REPLACE_WITH_VERIFIED_REAL_64_HEX
signer: https://github.com/example-org/example-api/.github/workflows/release.yml@refs/heads/main
~~~

Bước triển khai nên:

1. Lấy immutable image reference `$IMAGE@$DIGEST` từ **release record có kiểm soát**.
2. Verify signature/attestations/policy với exact issuer/identity.
3. Pull/chạy **cùng digest reference**, không resolve lại tag sau verify.
4. Xác minh runtime deployment spec/release record vẫn trỏ tới digest đã duyệt.
5. Quan sát health, readiness, logs, latency, CPU/memory, lỗi 5xx và rollback khi cần.

### 11.1. Docker Compose file

Ví dụ `compose.release.yaml`:

~~~yaml
name: verified-api-release

services:
  web:
    image: ${RELEASE_IMAGE:?RELEASE_IMAGE_must_be_verified_digest_ref}
    ports:
      - "127.0.0.1:18083:8080"
    read_only: true
    tmpfs:
      - /tmp
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"
    restart: unless-stopped
~~~

`RELEASE_IMAGE` phải có dạng `registry/image@sha256:D`. Compose không tự verify Cosign signature; bước verify là **release script/policy gate bên ngoài Compose**.

Trước khi triển khai:

~~~bash
# REF đã xác định và có đầy đủ digest
cosign verify "$REF" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"

# Chỉ tham chiếu exact REF đã verify
RELEASE_IMAGE="$REF" docker compose -f compose.release.yaml config

# Sau khi đủ quyền và đã phê duyệt deployment:
RELEASE_IMAGE="$REF" docker compose -f compose.release.yaml up -d --no-build
~~~

Các lệnh có tác động tạo/recreate containers; chỉ chạy trên môi trường do bạn quản lý. Compose `config` kiểm tra model, **không chứng minh cryptographic trust hoặc service readiness**. Trong production còn cần healthchecks, resource limits, network policy và incident rollback.

### 11.2. Xác nhận image của container đang chạy

~~~bash
CID="$(RELEASE_IMAGE="$REF" docker compose -f compose.release.yaml ps -q web)"

docker inspect "$CID" \
  --format 'ConfiguredImage={{.Config.Image}} LocalImageID={{.Image}}'

docker image inspect "$REF" \
  --format 'RepoDigests={{json .RepoDigests}}'
~~~

**Phân biệt:** `LocalImageID` thường là config digest, không phải registry index digest. Đối chiếu `.Config.Image` và deployment manifest với `REF` đã xác minh; kiểm tra image registry digest thông qua `imagetools inspect` khi cần. Nếu Compose được chạy trong một shell mới không có `RELEASE_IMAGE`, nó có thể báo biến thiếu; cung cấp cùng release record trong bước `ps`/config khi cần.

### 11.3. Rollback theo digest

Rollback đúng:

~~~text
current D2 gặp lỗi production
→ release catalog lấy last-known-good D1
→ verify signature/policy D1
→ deploy image@D1
→ kiểm tra health và dữ liệu
~~~

Không dùng `:previous` mutable tag mà không resolve/verify digest. Nếu schema database được migration không tương thích ngược, rollback image cũ **không tự rollback dữ liệu**; cần kế hoạch DB migration/feature flags tương thích.

## 12. Một lab tối giản tạo image có endpoint kiểm tra

Phần này định nghĩa source app chỉ để các ví dụ CI tiếp theo có thể chạy thành một luồng. Bạn có thể thay bằng ứng dụng thật của nhóm.

**Điều kiện:** Docker Engine Linux, Docker Buildx, quyền pull `golang:1.25-alpine`, một repo GitHub/OCI repository **thuộc quyền bạn**, runner Linux amd64; tránh chạy trên daemon production. Port 18083 là ví dụ, phải không trùng service khác.

Cấu trúc project:

~~~text
same-artifact-demo/
├── Dockerfile
├── go.mod
├── main.go
├── main_test.go
├── .dockerignore
└── .github/
    └── workflows/
        └── release.yml
~~~

### 12.1. go.mod

~~~go
module example.com/same-artifact-demo

go 1.25
~~~

### 12.2. main.go

~~~go
package main

import (
    "fmt"
    "log"
    "net/http"
    "runtime"
)

func newHandler() http.Handler {
    mux := http.NewServeMux()
    mux.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = w.Write([]byte("ok\n"))
    })
    mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = fmt.Fprintf(w, "hello %s/%s\n", runtime.GOOS, runtime.GOARCH)
    })

    return mux
}

func main() {
    log.Printf("listening on 0.0.0.0:8080")
    log.Fatal(http.ListenAndServe(":8080", newHandler()))
}
~~~

Đây là HTTP test app, không phải production-grade API: không có TLS termination, rate limiting hay authentication. `/health` trả `ok` để smoke-test artifact chính xác.

### 12.3. main_test.go

~~~go
package main

import (
    "net/http"
    "net/http/httptest"
    "testing"
)

func TestHealth(t *testing.T) {
    req := httptest.NewRequest(http.MethodGet, "/health", nil)
    rec := httptest.NewRecorder()
    newHandler().ServeHTTP(rec, req)

    if rec.Code != http.StatusOK {
        t.Fatalf("unexpected status: got %d, want 200", rec.Code)
    }
    if got := rec.Body.String(); got != "ok\n" {
        t.Fatalf("unexpected health body: %q", got)
    }
}
~~~

`go test ./...` từ đây có ít nhất một phép kiểm tra thực tế cho HTTP health handler. Nó vẫn là **unit test trên source**, không thay smoke test của container `image@D` được xuất bản.

### 12.4. Dockerfile multi-stage

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build

ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY go.mod main.go ./

RUN mkdir -p /out \
    && CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
       go build -trimpath -ldflags="-s -w" -o /out/server .

FROM scratch
COPY --from=build /out/server /server
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/server"]
~~~

Với pure-Go standard library và `CGO_ENABLED=0`, binary thường không cần glibc/musl dynamic loader. `scratch` không có shell, CA certificates, timezone data hay package manager; app mẫu không cần chúng. Nếu thêm HTTPS calls hoặc những chức năng OS, đánh giá lại runtime files.

Trong production, pin base image digest, kiểm soát Go toolchain, bổ sung SBOM/provenance và quét theo mọi target platform. **Ứng dụng không được build hai lần tại release stage.**

### 12.5. .dockerignore

~~~dockerignore
.git
.github
.env
.env.*
*.pem
*.key
secrets/
tmp/
coverage/
**/.DS_Store
~~~

`.github` bị loại khỏi build context vì app không cần workflows ở runtime; điều này **không ngăn CI đọc workflow**. Không copy token hay SSH private key vào image. Với BuildKit provenance `mode=max`, tránh đưa secrets qua `--build-arg`.

### 12.6. Local source test

Trong project, trước khi build:

~~~bash
# Cần Go toolchain tương ứng khi chạy local
go test ./...
go vet ./...
~~~

Source checks chỉ xác minh mã; **không chứng minh candidate image đã chạy được**. Phần sau build **một candidate** rồi pull đúng digest để chạy smoke test.

## 13. Lab thủ công: một digest cho build, test, scan và promote

Lab yêu cầu một OCI registry repository bạn **sở hữu hoặc được cấp quyền ghi**, đã `docker login`, có `docker buildx`, `docker scout` và `cosign` nếu làm tới bước ký. Các lệnh giả định Bash, Linux `amd64`, `jq`, `curl`, `git`. Không dùng registry/tag thật của tổ chức khác; **không chạy lệnh ký/công bố khi chưa được phép**.

### 13.1. Chuẩn bị định danh candidate

~~~bash
set -euo pipefail

# Thay bằng repository thực được quyền push
IMAGE="ghcr.io/example-org/same-artifact-demo"
SOURCE_SHA="$(git rev-parse HEAD)"
CANDIDATE_TAG="candidate-$SOURCE_SHA"
RELEASE_TAG="release-lab-$SOURCE_SHA"

printf 'Source commit: %s\n' "$SOURCE_SHA"
printf 'Candidate ref: %s\n' "$IMAGE:$CANDIDATE_TAG"
~~~

Tag theo Git SHA giúp truy vết, nhưng **vẫn là mutable reference** nếu registry cho phép overwrite. Không lấy Git SHA thay cho image digest.

### 13.2. Build đúng một candidate và push

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=min \
  --sbom=true \
  --metadata-file candidate-metadata.json \
  --tag "$IMAGE:$CANDIDATE_TAG" \
  --push \
  .
~~~

Chỉ chạy trên runner/host có quyền ghi registry và đã xét ảnh hưởng. Nếu thiếu registry auth/OCI support hoặc image build fail, **dừng**; đừng chuyển qua tạo release tag từ image cũ trong local cache.

### 13.3. Ghi nhận digest

~~~bash
DIGEST="$(jq -r '."containerimage.digest" // empty' candidate-metadata.json)"

if [[ ! "$DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]; then
  echo "Cannot obtain the exact pushed digest" >&2
  exit 1
fi

REF="$IMAGE@$DIGEST"
printf 'Candidate digest ref = %s\n' "$REF"

docker buildx imagetools inspect "$REF"
~~~

Trên nhiều bản BuildKit với attestations, manifest cấp cao là image index dù chỉ build một platform. Digest của index này là định danh cần dùng xuyên suốt.

### 13.4. Pull image theo digest và smoke test đúng artifact

~~~bash
docker pull "$REF"

# Chạy chính image vừa pull, không docker build lại
docker run -d \
  --name same-artifact-lab-008 \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --publish 127.0.0.1:18083:8080 \
  "$REF"

# Thử trong một khoảng ngắn; không có lệnh in secret
for n in 1 2 3 4 5 6 7 8 9 10; do
  if curl -fsS --max-time 2 http://127.0.0.1:18083/health; then
    echo "Image smoke test PASS for $DIGEST"
    break
  fi
  sleep 1
done
~~~

**Quan trọng:** vòng `for` trên chỉ là phép thử thủ công để quan sát. Một CI gate thật **phải thất bại nếu hết thời hạn mà chưa thành công**. Ví dụ đầy đủ ở phần 14 dùng biến `PASS` và exit code để đảm bảo không phát hành nhầm khi service không ready.

Đọc container config:

~~~bash
docker inspect same-artifact-lab-008 \
  --format 'ConfiguredImage={{.Config.Image}} LocalImageID={{.Image}}'

docker logs --tail 30 same-artifact-lab-008
~~~

`ConfiguredImage` cho biết tham chiếu image đã dùng khi create; `LocalImageID` thường là config digest **khác** registry index digest. Không đối chiếu hai mã hash này theo kiểu chuỗi bằng nhau.

Dọn đúng container lab:

~~~bash
docker rm -f same-artifact-lab-008
~~~

**Không dùng `docker system prune`**, không xóa repository/volume của người khác và không giả định command ví dụ chạy được trên máy chưa có app.

### 13.5. Scan chính registry digest

~~~bash
docker scout cves \
  --only-severity critical,high \
  --only-fixed \
  --exit-code \
  "registry://$REF"
~~~

Nếu scan trả lỗi/vulnerabilities theo policy: **dừng luồng**, sửa source/dependency, build **candidate mới có digest mới**, test/scan lại. Không thay artifact `D` ở phía registry rồi tiếp tục dùng báo cáo cũ.

### 13.6. Sign/verify/publish chỉ khi đã pass mọi gate

~~~bash
# Chỉ trong CI/đúng signing identity được cấp quyền
cosign sign --yes "$REF"

cosign verify "$REF" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"

docker buildx imagetools create \
  --prefer-index=false \
  --metadata-file promoted-metadata.json \
  --tag "$IMAGE:$RELEASE_TAG" \
  "$REF"

NEW_DIGEST="$(jq -r '."containerimage.descriptor".digest // empty' promoted-metadata.json)"
test "$NEW_DIGEST" = "$DIGEST"

# Kiểm tra độc lập qua registry, không chỉ metadata file
REMOTE_DIGEST="$(
  docker buildx imagetools inspect "$IMAGE:$RELEASE_TAG" \
    --format '{{ json .Manifest }}' | jq -r '.digest'
)"
test "$REMOTE_DIGEST" = "$DIGEST"

cosign verify "$IMAGE@$REMOTE_DIGEST" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"
~~~

Tất cả lệnh trên là **có điều kiện**: cần exact signer identity/issuer, Sigstore access, quyền push/attach signatures và tiêu chí approval thật. `test` thất bại có exit code khác 0; khi dùng pipeline, **giữ `set -euo pipefail` và không bỏ qua lỗi**.

**Đừng thực hiện sign/promotion trong một laptop shell không có OIDC rồi kết luận keyless signing bị hỏng.** Luồng ký keyless thuộc môi trường CI có danh tính workload tin cậy; dùng tổ chức secret/KMS hoặc runner OIDC theo thiết kế.

## 14. GitHub Actions: một workflow build, test, scan, sign và publish cùng digest

Workflow minh họa sau đây:

- Trigger trên `main` đã được bảo vệ và chấp thuận code review.
- Build **một image** `linux/amd64`, push candidate tag **chưa phải release**.
- Lấy digest từ `docker/build-push-action`; dùng chính digest cho smoke test và scan Docker Scout.
- Kiểm tra metadata provenance/SBOM đã được tạo; test/scanner lỗi thì dừng trước chữ ký.
- Dùng Cosign keyless với OIDC để ký và tự verify đúng workflow identity.
- Dùng `imagetools create` để đặt release tag **không build lại**; so cả metadata digest và registry-resolved digest.
- Xuất bản ghi `image@sha256:D` vào CI job summary để deploy có kiểm soát.

### 14.1. Điều kiện trước khi dùng

**Bắt buộc thay:**

- Repository mẫu `example-org/same-artifact-demo` thành tên GitHub repository thật.
- `IMAGE` thành `ghcr.io/<owner>/<image>` mà workflow có quyền ghi.
- `EXPECTED_IDENTITY` thành **đường dẫn chính xác** đến workflow trong repository thật.
- Phạm vi `packages: write`/GHCR permissions; bảo đảm `GITHUB_TOKEN` được phép push package.
- Scanner/organization policy có thể yêu cầu Docker Scout activation/auth/plan phù hợp.
- Tag names, release approvals và branch protection theo tổ chức.

**Giới hạn của ví dụ:** scan gate bên dưới chặn **fixable critical/high CVEs** theo Docker Scout. Production thường cần chính sách mạnh hơn (KEV/EPSS, license, secrets, compliance, builder trust, provenance validation, per-platform matrix). Mọi GitHub Actions `uses: ...@vN` trong ví dụ nên được **pin bằng full commit SHA đã duyệt** trước khi áp vào production; version tags có thể di chuyển.

### 14.2. Workflow .github/workflows/release.yml

~~~yaml
name: single-artifact-release

on:
  push:
    branches: [main]
  workflow_dispatch:

# Một job cho dễ theo dõi, với permission có giới hạn rõ.
# Production có thể tách các jobs để giới hạn id-token/push.
permissions:
  contents: read
  packages: write
  id-token: write

concurrency:
  group: container-release-${{ github.ref }}
  cancel-in-progress: false

env:
  IMAGE: ghcr.io/example-org/same-artifact-demo

jobs:
  release:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest

    steps:
      - name: Checkout exact source revision
        uses: actions/checkout@v6

      - name: Setup Go for source checks
        uses: actions/setup-go@v6
        with:
          go-version-file: go.mod

      - name: Source unit/static checks
        shell: bash
        run: |
          set -euo pipefail
          go test ./...
          go vet ./...

      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v4

      - name: Authenticate to GHCR
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      # CHỈ MỘT build/push của release candidate.
      # Chưa gắn release tag, chưa ký.
      - name: Build candidate once, attach SBOM and provenance
        id: build
        uses: docker/build-push-action@v7
        with:
          context: .
          platforms: linux/amd64
          push: true
          tags: ghcr.io/example-org/same-artifact-demo:candidate-${{ github.sha }}
          sbom: true
          provenance: mode=min

      - name: Validate and freeze exact candidate digest
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
        shell: bash
        run: |
          set -euo pipefail
          if [[ ! "$DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]; then
            echo "Invalid pushed digest" >&2
            exit 1
          fi
          echo "DIGEST=$DIGEST" >> "$GITHUB_ENV"
          echo "REF=$IMAGE@$DIGEST" >> "$GITHUB_ENV"

      # Test runtime đúng OCI digest đã được push.
      - name: Smoke test the pushed image (not a rebuild)
        shell: bash
        run: |
          set -euo pipefail
          docker pull "$REF"
          trap 'docker rm -f candidate-smoke >/dev/null 2>&1 || true' EXIT
          docker run -d \
            --name candidate-smoke \
            --read-only \
            --user 10001:10001 \
            --cap-drop=ALL \
            --security-opt no-new-privileges:true \
            -p 127.0.0.1:18083:8080 \
            "$REF"

          PASS=false
          for attempt in $(seq 1 20); do
            if curl -fsS --max-time 2 \
              http://127.0.0.1:18083/health 2>/dev/null \
              | grep -qx 'ok'; then
              PASS=true
              break
            fi
            sleep 1
          done

          if [ "$PASS" != true ]; then
            docker logs candidate-smoke
            echo "Smoke test FAILED for $REF" >&2
            exit 1
          fi

      - name: Inspect registry image and attestations
        shell: bash
        run: |
          set -euo pipefail
          docker buildx imagetools inspect "$REF"
          docker buildx imagetools inspect "$REF" \
            --format '{{ json .Provenance.SLSA }}' > provenance.json
          docker buildx imagetools inspect "$REF" \
            --format '{{ json .SBOM.SPDX }}' > sbom.spdx.json
          jq -e 'type == "object" and length > 0' \
            provenance.json > /dev/null
          jq -e 'type == "object" and length > 0' \
            sbom.spdx.json > /dev/null

      # Scanner đọc chính registry digest, không dùng local:latest.
      # Docker Scout policy có thể yêu cầu account/org setup bổ sung.
      - name: Security gate - fixable critical/high CVEs
        uses: docker/scout-action@v1.26.0
        with:
          command: cves
          image: registry://${{ env.IMAGE }}@${{ steps.build.outputs.digest }}
          only-severities: critical,high
          only-fixed: true
          exit-code: true

      # Các gate thêm của tổ chức: integration tests,
      # license/policy/VEX/provenance/trusted builder, approvals...
      # Phải triển khai thật nếu được yêu cầu; comments không là gate.

      - name: Install Cosign
        uses: sigstore/cosign-installer@v4.1.2
        with:
          cosign-release: v3.1.3

      - name: Sign approved digest with CI OIDC
        shell: bash
        run: |
          set -euo pipefail
          cosign sign --yes "$REF"

      - name: Verify exact expected signer identity
        shell: bash
        env:
          EXPECTED_IDENTITY: https://github.com/example-org/same-artifact-demo/.github/workflows/release.yml@refs/heads/main
          EXPECTED_ISSUER: https://token.actions.githubusercontent.com
        run: |
          set -euo pipefail
          cosign verify "$REF" \
            --certificate-identity "$EXPECTED_IDENTITY" \
            --certificate-oidc-issuer "$EXPECTED_ISSUER"

      - name: Publish release tag without rebuilding
        shell: bash
        env:
          RELEASE_TAG: release-${{ github.run_id }}
          EXPECTED_IDENTITY: https://github.com/example-org/same-artifact-demo/.github/workflows/release.yml@refs/heads/main
          EXPECTED_ISSUER: https://token.actions.githubusercontent.com
        run: |
          set -euo pipefail

          docker buildx imagetools create \
            --prefer-index=false \
            --metadata-file promoted-metadata.json \
            --tag "$IMAGE:$RELEASE_TAG" \
            "$REF"

          # Digest từ publish operation
          PROMOTED="$(
            jq -r '."containerimage.descriptor".digest // empty' \
              promoted-metadata.json
          )"
          test "$PROMOTED" = "$DIGEST"

          # Digest thực được registry trả khi resolve release tag
          RESOLVED="$(
            docker buildx imagetools inspect "$IMAGE:$RELEASE_TAG" \
              --format '{{ json .Manifest }}' | jq -r '.digest'
          )"
          test "$RESOLVED" = "$DIGEST"

          # Chữ ký đã verify vẫn gắn đúng artifact đang release
          cosign verify "$IMAGE@$RESOLVED" \
            --certificate-identity "$EXPECTED_IDENTITY" \
            --certificate-oidc-issuer "$EXPECTED_ISSUER" > /dev/null

          {
            echo "## Verified container release"
            echo ""
            echo "Candidate and release digest: `$DIGEST`"
            echo "Deploy using: `$IMAGE@$DIGEST`"
            echo "Release tag: `$IMAGE:$RELEASE_TAG`"
          } >> "$GITHUB_STEP_SUMMARY"
~~~

### 14.3. Vì sao các gates theo đúng thứ tự này?

| Bước | Điểm chặn | Nếu thất bại |
| --- | --- | --- |
| Source test/vet | Trước build | Chưa tạo candidate |
| Build + push | Tạo digest D | Không có artifact hợp lệ |
| Validate digest | Định danh artifact | Không có `REF` để kiểm tra |
| Smoke test image@D | Kiểm tra image **đã push** | Không ký hoặc công bố release |
| Build evidence inspect | SBOM/provenance có tồn tại | Không tiếp tục đến sign |
| Docker Scout gate | Fixable critical/high CVEs | Fail job, giữ candidate để điều tra |
| Sign image@D | Cấp cryptographic release identity | Không được publish |
| Verify exact CI identity | Chống ký nhầm workflow/ref | Không được publish |
| Promote không rebuild | Release tag trỏ về D | Nếu digest đổi, fail release |
| Registry resolve + signature verify | Kiểm tra kết quả công bố | Không dùng tag đó để deploy |
| Runtime deploy image@D | Gói đang chạy đúng artifact | Health monitoring, rollback bằng digest |

**Bước kiểm tra attestations trong workflow mới kiểm tra chúng tồn tại và có cấu trúc JSON object, chưa phải SLSA builder trust policy hoàn chỉnh.** Để đạt yêu cầu compliance, phải thêm **real policy validation** cho source commit, builder ID, SLSA predicate/subject, SBOM completeness và signed attestations khi cần. Không được quảng bá sample workflow như một chuỗi cung ứng production đã audit.

### 14.4. Lý do dùng --push thay vì --load

`--push` lưu OCI manifest/index và attestations tại registry, tạo digest mà các bước tiếp theo có thể đọc trên cùng artifact. Một image local được nạp qua `--load` vào classic image store có thể không giữ đầy đủ multi-platform index và attestations. `docker image inspect .Id` ở runner không phải giải pháp thay cho registry digest.

### 14.5. Khi thêm kiểm thử tích hợp thực

Nếu có database và broker:

- Khởi động các dependencies trong **ephemeral test network/project**.
- Dùng **`$REF` đã lấy từ build output**, không build lại trong Compose.
- Cung cấp test credentials từ CI secret manager; không dùng production secrets.
- Chạy migration/test suite và kiểm tra kết quả bằng exit code.
- Cleanup containers/volumes chỉ trong namespace test, không `docker system prune` toàn host.
- Bảo đảm artifact `D` đã qua integration test trước ký và publish.

Ví dụ Compose integration test nên khai báo `image: ${CANDIDATE_IMAGE:?}` thay vì `build:`; CI truyền `CANDIDATE_IMAGE="$REF"`. `docker compose up --no-build` bảo đảm Compose không âm thầm rebuild service image, nhưng vẫn phải xem các services khác và runtime configuration.

### 14.6. Khi thêm multi-platform build

Đổi:

~~~yaml
platforms: linux/amd64,linux/arm64
~~~

**không đủ để gọi cả image đã được kiểm thử** nếu smoke test chỉ chạy amd64. Cần:

- Matrix test **per-platform** trên native runners hoặc các môi trường có khả năng phù hợp.
- Mọi test job đều nhận **cùng index digest D**, chọn platform cụ thể khi pull/run.
- Ghi nhận platform manifest digest `A`/`B` và test result theo `linux/amd64`/`linux/arm64`.
- Scanner/policy quét mọi platform bắt buộc, kiểm tra index attestations.
- Bước sign/publish chạy **sau khi tất cả matrix jobs pass**.
- Nếu dùng distributed per-platform builds, merge index xong mới lấy **final index digest D**, rồi xác minh test coverage của từng manifest trong index đó.

Một build thành công với QEMU không thay smoke/integration testing trên hardware ARM64 thật cho ứng dụng quan trọng.

## 15. Troubleshooting: vì sao “đã scan PASS” nhưng artifact phát hành khác?

| Triệu chứng | Nguyên nhân có thể | Cách chứng minh và khắc phục |
| --- | --- | --- |
| Scanner PASS nhưng production có package khác | Test/scan A, deploy B bằng mutable tag | So digest từ build/test/scan với deployment |
| CI test chạy đúng app nhưng release image bị lỗi | Pipeline rebuild image ở publish stage | Bỏ rebuild, promote original digest |
| Hai build cùng commit có digest khác | Base tag/dependency/time/BuildKit settings/exporter khác | Pin inputs, lưu provenance; không giả định reproducible |
| `docker image inspect .Id` không giống digest trong metadata | Config digest khác OCI manifest/index digest | Dùng build output/registry `imagetools inspect` |
| Candidate tag bị ghi đè | Registry cho mutable tag và nhiều workflows | Ghi digest ngay sau build, dùng immutable commit/release refs |
| Scanner chỉ quét cache local | Không ép registry hoặc dùng `:latest` | `registry://image@D`, log exact subject |
| Scanner báo findings nhưng job vẫn xanh | Bước chỉ report, không bật exit-code | Dùng security gate thực, kiểm tra exit status |
| Scanner timeout nhưng job vẫn ký | `continue-on-error`, `|| true` hoặc fallback | Fail closed nếu status ERROR/UNKNOWN |
| Candidate quét PASS nhưng license policy FAIL | Không có license gate hoặc license exception thiếu | Tách report/vulnerability/license policy với approvals |
| SBOM có nhưng package thật không được liệt kê | Scanner thiếu scope native deps/stage/platform | Kiểm tra SBOM completeness, runtime inventory |
| `imagetools inspect` không thấy provenance | Store/exporter/attestation support, build flags | `--push`, Buildx version, OCI index/registry |
| `provenance mode=max` có token | Secret truyền qua build args | Revoke/rotate, dùng BuildKit secret mounts |
| `cosign verify` báo no signatures | Chưa ký, sai digest, registry không giữ referrers | Kiểm tra signing step và exact digest |
| Signature hợp lệ nhưng workflow identity sai | CI path/ref/fork khác approved release | Xác minh certificate identity/issuer; không dùng wildcard |
| Signature đúng nhưng scan gate chưa chạy | Sign step chạy trước gate/conditional sai | Đưa signing sau mọi required checks |
| Release tag trỏ digest khác | `imagetools create` đổi index hoặc race | So metadata + registry-resolved digest, block |
| Single-platform manifest biến thành index khi retag | `imagetools create` mặc định prefer index | Dùng `--prefer-index=false` khi phù hợp; verify digest |
| Mirror image xong mất Cosign signature | Tool không copy OCI referrers/legacy signature | Copy signature metadata, verify tại đích |
| Mirror image có digest khác | Media type/recompression/index transform | Treat as new artifact hoặc sửa copy process |
| Một platform image không được test | CI chỉ smoke test amd64 | Per-platform matrix, gating final index digest |
| `docker pull image@D` báo manifest unknown | Registry thiếu digest/GC/token sai | Kiểm tra registry retention/reference, IAM |
| Release tag được tạo dù security policy fail | `always()`, điều kiện job sai hoặc manual tag | Bảo vệ promotion permission, branch/env approvals |
| CI ký được nhưng deploy vẫn unsigned | Kubernetes/Compose không tự enforce signature | Admission/predeploy verify exact digest |
| Compose vẫn chạy bản cũ | `image:` dùng tag hoặc chưa update env/recreate | Kiểm tra model và runtime `.Config.Image` |
| Buildx `--load` không có SBOM/provenance | Classic Docker image store không giữ index như registry | Push OCI artifacts đến registry, inspect ở đó |
| Runner amd64 test được nhưng ARM64 deploy lỗi | Khác CPU/ABI, ARM variant thiếu test | Smoke/integration native ARM64, kiểm tra ELF/platform |
| Release CVE xuất hiện sau nhiều tuần | Advisory database thay đổi | Rescan deployed image digest, triage/patch/rebuild |

### 15.1. Điều tra bằng đúng ba mã digest

Một incident nên thu thập:

~~~text
D_build     = digest đầu ra Buildx push
D_release   = digest registry trả khi resolve release tag
D_deployed  = digest đã ghi trong deployment release record
~~~

Mục tiêu bình thường:

~~~text
D_build == D_release == D_deployed
~~~

Nếu không, khoanh vùng:

- `D_build != D_release`: promotion/manifest rewrite/concurrency/mutable tag.
- `D_release != D_deployed`: deployment đang dùng tag khác, release record cũ hoặc runtime không được cập nhật.
- Các digest bằng nhau nhưng app lỗi: xem config, secrets, database, resources, platform, runtime health; **artifact đúng không đảm bảo môi trường đúng**.

**Không đổi release tag trên production trong lúc điều tra** nếu chưa có phê duyệt và phương án rollback. Hãy lưu immutable references và registry audit logs trước.

### 15.2. Chẩn đoán từng tầng

~~~mermaid
flowchart TD
    F["Release verification FAILED"] --> D{"Build/push digest hợp lệ?"}
    D -->|Không| B["Buildx metadata/exporter/registry auth"]
    D -->|Có| TEST{"Đúng image@D đã smoke/integration test?"}
    TEST -->|Không| T["Thay tag/local build bằng digest D"]
    TEST -->|Có| S{"Scan đúng registry://image@D?"}
    S -->|Không| SC["Scan subject/error handling/policy"]
    S -->|Có| E{"SBOM/provenance và policy đạt?"}
    E -->|Không| P["Builder identity/schema/coverage"]
    E -->|Có| SIGN{"Signature verify đúng identity?"}
    SIGN -->|Không| SIG["Sign/trust roots/issuer/referrers"]
    SIGN -->|Có| TAG{"Promoted digest có vẫn = D?"}
    TAG -->|Không| COPY["Manifest conversion/race/copy metadata"]
    TAG -->|Có| RUN{"Deploy image@D và health OK?"}
    RUN -->|Không| RT["Runtime configs/platform/resources/rollback"]
    RUN -->|Có| OK["Release PASS; lưu audit evidence"]
~~~

**Đừng nới policy để giải quyết một lỗi kỹ thuật.** Nếu registry tạm unavailable, scanner không truy cập advisory DB hoặc cosign không verify được signer, đừng chọn “skip” như trạng thái thành công.

## 16. Ba tình huống TOCTOU thường gặp

### 16.1. Tag được thay giữa scan và deploy

~~~text
09:00  scanner đọc example/api:stable → digest A → PASS
09:03  pipeline khác push stable → digest B
09:05  deploy đọc example/api:stable → digest B
~~~

Không hề có scan của `B` trong pipeline vừa cho phép deploy. Biện pháp: **resolve và giữ `A` ngay đầu release**, dùng `@A` cho scan/sign/deploy; tag chỉ làm alias sau kiểm tra.

### 16.2. Cùng commit nhưng pull base image khác

~~~text
Job test:       FROM runtime:stable  → base digest X → image digest A
Job publish:    FROM runtime:stable  → base digest Y → image digest B
Git SHA:        không đổi
~~~

Về thực chất đã xuất bản một artifact khác. Giải pháp: **không rebuild tại publish**; pin base digest/lockfile để cải thiện reproducibility của các **build mới**, nhưng vẫn dùng một artifact khi release.

### 16.3. Release tag gắn đúng digest nhưng scanner không có policy gate

~~~text
Build image D → scanner reports 3 critical CVEs (exit 0)
             → sign D
             → release D
~~~

Có thể mọi digest đều khớp nhưng quy trình **không đạt tiêu chí bảo mật**. Giải pháp: require scanner exit code/policy verdict và fail closed; một release đúng artifact chưa chắc được phép release.

## 17. CI authorization và bảo vệ chuỗi cung ứng của chính pipeline

### 17.1. Bảo vệ nguồn Git và workflows

- Bảo vệ `main` bằng required code review, status checks và hạn chế direct pushes.
- Hạn chế người có thể sửa `.github/workflows/release.yml` và policies.
- Pin third-party Actions theo **full commit SHA**, không chỉ version tags.
- Không cho forked PR untrusted có quyền push registry hoặc ký production image.
- Dùng protected environments/approvals khi publish production release.
- Giảm quyền token theo từng job; ở demo dùng `contents: read`, `packages: write`, `id-token: write` trong một job cho dễ học, production có thể tách build/quarantine và sign/publish.

### 17.2. Quyền ký không phải quyền build

Một CI runner có thể **build candidate** nhưng không được **ký release**. Việc tách vai trò giúp giảm thiểu tình huống mọi build thất bại/không phê duyệt vẫn mang signature của production signer.

| Vai trò CI | Quyền cần | Không nên có |
| --- | --- | --- |
| Source test job | Read source, test dependencies | Registry release push, signing OIDC |
| Candidate build job | Push candidate namespace, read base registry | Release tag write, production deployment |
| Scan/policy job | Read candidate by digest, access scanner/policy | Không cần private signing key |
| Signing job | OIDC/signing identity và registry signature write, **chỉ sau gates** | Không chạy mã untrusted input tùy ý |
| Promotion job | Chỉ được đặt immutable release tag sau approval | Không rebuild hoặc sửa arbitrary image |
| Deployment job | Pull approved image@digest, deploy permission | Không cần quyền push/overwrite registry |

**Chú ý:** mô hình phân quyền này là định hướng kiến trúc. GitHub Actions/GHCR permissions có phạm vi riêng; không phải mọi tổ chức đều có thể đặt package-level permissions chi tiết theo cùng cách. Cần kiểm tra IAM/platform thực tế.

### 17.3. Signer identity phải khớp release workflow

Với Sigstore keyless, certificate identity có thể chứa repo, workflow path và ref:

~~~text
https://github.com/example-org/same-artifact-demo/.github/workflows/release.yml@refs/heads/main
~~~

Nếu release workflow đổi tên, chuyển branch hoặc repository, verification policy phải được cập nhật có review. Không đặt `--certificate-identity-regexp=.*` để vượt lỗi, vì điều đó chấp nhận signer không đáp ứng approved workflow policy.

### 17.4. Build arguments, secrets và publish metadata

- Không đưa token/password qua Dockerfile `ARG`/`ENV` hoặc command line.
- Dùng BuildKit secrets và các secret management controls của CI.
- Khi provenance `mode=max`, **review kỹ dữ liệu công bố** vì build arg values có thể xuất hiện trong metadata.
- SBOM/provenance có thể chứa source paths, revision hoặc package inventory nhạy cảm; xác định công khai/private registry theo chính sách.
- Không đưa credentials vào test failure screenshots/logs/exception text và pipeline summary.

### 17.5. Policy exceptions cũng phải có lifecycle

Một CVE ngoại lệ cần thông tin: owner, lý do, phạm vi artifact/version, mức rủi ro, thời hạn, compensating controls và người duyệt. Không dùng ignore rule toàn repo không thời hạn để làm scanner PASS.

Khi CVE severity/advisory hoặc exploitability thay đổi, exception cần được đánh giá lại. Tự tạo exemption trong CI khi scanner fail là phá security gate.

## 18. Kiểm soát dependency, cache và reproducibility

**Build once** ngăn lỗi “test A nhưng publish B” trong một release run. Nó **không thay thế reproducible builds** và không đảm bảo source sạch.

### 18.1. Những đầu vào có thể làm build khác

| Input | Rủi ro khi không cố định | Kiểm soát |
| --- | --- | --- |
| `FROM image:latest` | Base image đổi giữa builds | Pin base image `@sha256:` theo platform policy |
| OS package installation | Package repository có version mới | Package pinning/snapshot repository |
| Go/npm/pip/Maven deps | Dependency resolution có thể thay | Lockfiles, checksum verification |
| BuildKit/frontend version | Tạo output khác | Record toolchain/Buildx/BuildKit versions |
| Compiler/linker flags | Thay binary/CPU compatibility | Controlled build parameters |
| `SOURCE_DATE_EPOCH`/timestamps | Non-deterministic metadata | Reproducibility settings có chủ đích |
| Build cache | Stale or different steps | Kiểm tra cache provenance, không dùng cache làm trust proof |
| Architecture | amd64 và arm64 khác ELF/layers | Per-platform test và SBOM |
| Secrets/CI env | Có thể thay build behavior | Secret mounts, avoid embedding into artifact |

Cần phân biệt **digest reproducibility** và **release artifact identity**. Một artifact không reproducible hoàn toàn vẫn có thể được test/ký/deploy **nhất quán theo chính digest của nó**; ngược lại một reproducible build nhưng deployment dùng tag mutable vẫn có TOCTOU.

### 18.2. Cache không phải artifact release

`docker buildx` hỗ trợ cache để tăng tốc build. Cache có thể chia sẻ giữa CI jobs theo policy, nhưng:

- Scan/test verdict áp cho **image digest**, không áp cho “cache key”.
- BuildKit cache layer có thể được tái dùng dù workflow mới có input khác; phải kiểm tra build correctness.
- Không dùng `docker buildx prune` để chữa một release digest mismatch.
- Một local image `:candidate` còn trong runner không chứng minh registry `:candidate` vẫn trỏ tới nó.

## 19. Runtime kiểm chứng và giám sát sau release

Pipeline có thể chứng minh image **đã được test** trong môi trường CI, nhưng vẫn cần phát hiện lỗi ở production:

- Startup probe/readiness check theo ứng dụng.
- HTTP 5xx, latency, throughput và worker queue lag.
- CPU throttling, memory/OOM, disk và image pull failures.
- TLS/certificates, secrets/config readiness.
- Cấu hình database migration/connection pools.
- Image drift: workload nào đã chạy một image digest ngoài allowlist.
- Autoscaling, replica placement và rollout failures.
- Bất thường về signatures/registry objects, tags bị overwrite.

### 19.1. Release ledger: record tối thiểu

~~~yaml
release_id: "rel-42"
source_revision: "FULL_GIT_SHA"
image: "ghcr.io/example-org/same-artifact-demo"
image_digest: "sha256:REAL_64_HEX_REQUIRED"
platforms_tested:
  - linux/amd64
ci_run_id: "GITHUB_RUN_ID"
source_tests: PASS
image_smoke: PASS
vulnerability_gate: PASS
signature_identity: "github.com/example-org/same-artifact-demo/.github/workflows/release.yml@refs/heads/main"
promotion_digest_matches: true
deployed_digest: "sha256:REAL_64_HEX_REQUIRED"
~~~

Đây là **dữ liệu minh họa, không phải bằng chứng tự xác thực**. Trong thực tế, hệ thống release record cần có tamper-evident storage hoặc signed attestations, xác định ai được sửa verdict, giữ logs/artifacts và bảo vệ quyền thay deployment manifests.

### 19.2. Scanner PASS không vĩnh viễn

Một image digest D không đổi, nhưng advisory databases cập nhật. Chương trình vận hành nên **quét lại những digests đang triển khai**, mở incident/remediation theo mức độ rủi ro và rebuild phiên bản mới khi cần. Không tự đổi image D đã ký; tạo D2 rồi test/scan/sign/publish theo cùng quy trình.

## 20. Bài tập tư duy và lỗi cố ý

### 20.1. Tình huống A: scanner và signer dùng hai tags

~~~text
scan ghcr.io/team/api:candidate-123
sign ghcr.io/team/api:stable
~~~

**Sai:** không có chứng cứ hai tags trỏ cùng digest tại đúng thời điểm. **Sửa:** lấy digest D từ build output rồi scan và sign `image@D` trực tiếp.

### 20.2. Tình huống B: source CI xanh nhưng binary chạy sai CPU

~~~text
go test ./... trên amd64 PASS
image multi-platform gồm linux/amd64 + linux/arm64
arm64 chạy lỗi exec format error
~~~

**Sai:** source tests không validate ARM64 image artifact. **Sửa:** per-platform smoke/integration tests cho image `@D` và kiểm tra ELF/manifest metadata.

### 20.3. Tình huống C: scanner unavailable, workflow được cấu hình continue-on-error

~~~yaml
- name: Security gate
  continue-on-error: true
  run: docker scout cves --exit-code "registry://$REF"
~~~

**Sai:** scanner lỗi hoặc trả verdict fail mà pipeline vẫn có thể tiếp tục ký/publish. **Sửa:** bỏ `continue-on-error`, phân loại ERROR/UNKNOWN và fail closed.

### 20.4. Tình huống D: digest đổi khi promote nhưng signature vẫn verify nguồn

~~~text
Source digest D1: cosign verify PASS
Destination digest D2: khác D1
Release tag trên destination: trỏ D2
~~~

**Sai:** chữ ký cho D1 không tự chứng minh D2 đã được ký/test. **Sửa:** dùng copy giữ manifest/index content và ký/verify metadata đúng đích; nếu D2 thật sự khác, coi là artifact mới cần đánh giá mới.

### 20.5. Tình huống E: candidate đã ký nhưng vulnerability gate FAIL

Nếu quy trình ký trước scanner, policy chỉ check chữ ký có thể vô tình chấp nhận candidate fail. **Sửa:** signer production chỉ hoạt động sau tất cả required gates, và deploy policy kiểm tra đúng identity/workflow/claims.

### 20.6. Tình huống F: release tag cố định nhưng hai workflows chạy song song

Hai builds D1/D2 đều pass, cùng đẩy tag `:production`. Kết quả tag phụ thuộc thứ tự push. **Sửa:** immutable versioned release tags, concurrency guard, release approvals, deploy `@D`; không để tag là nguồn duy nhất cho deploy.

## 21. Checklist trước, trong và sau khi phát hành

### 21.1. Trước build

- [ ] Git branch/source commit đã review và được bảo vệ.
- [ ] Workflow/third-party actions versions được pin và quản lý.
- [ ] Không build với untrusted branch có quyền ký/push production.
- [ ] Base image/dependencies đã pin, lockfile được kiểm soát.
- [ ] CI test source, Dockerfile checks, secret exposure checks có chính sách rõ ràng.
- [ ] Registry candidate/release IAM được phân tách khi có thể.
- [ ] Đã xác định target OS/arch/platform coverage.
- [ ] Build secrets đến từ secret manager; không qua ARG/ENV.
- [ ] Đã chọn SBOM/provenance level phù hợp với privacy policy.

### 21.2. Sau build candidate

- [ ] **Một** build output được push thành candidate với digest D đầy đủ.
- [ ] CI lưu D từ Buildx metadata/action output, không suy từ tag/Git SHA.
- [ ] Registry có đúng OCI platform manifest/index.
- [ ] Container smoke test dùng `image@D` **đã push**, không rebuild.
- [ ] Integration tests nếu cần cũng dùng `image@D`.
- [ ] Scanner đọc `registry://image@D`.
- [ ] Scanner errors và policy failures đều **block release**.
- [ ] SBOM/provenance gắn đúng artifact, builder và source metadata được đánh giá.
- [ ] Per-platform tests/scans đạt policy cho mọi platform cần hỗ trợ.
- [ ] License/secrets/compliance gates không bị bỏ qua vì demo chỉ quét CVE.
- [ ] CI report lưu test results, scanner version/policy và digest.

### 21.3. Ký và công bố

- [ ] Chỉ sign image D sau khi các required gates PASS.
- [ ] Signer dùng OIDC/managed key theo chính sách, không lưu private key trong Git.
- [ ] `cosign verify` xác minh exact issuer, identity/key và digest D.
- [ ] Signed attestations riêng được tạo nếu admission policy yêu cầu.
- [ ] Release tag chỉ được tạo từ **artifact D**, không rebuild.
- [ ] Digest từ promotion metadata và registry tag **đều bằng D**.
- [ ] Đồng bộ OCI signatures/referrers khi mirror/copy, verify lại destination.
- [ ] Không dùng mutable `:latest` làm nguồn duy nhất cho release.
- [ ] Có protected environment/approval và audit trail cho publish.

### 21.4. Triển khai và vận hành

- [ ] Deployment manifest dùng `image@sha256:D` đã xác minh.
- [ ] Admission/predeploy policy fail closed với unsigned/wrong identity.
- [ ] Runtime image reference được đối chiếu với release ledger.
- [ ] Health/readiness/latency/logs/metrics được theo dõi.
- [ ] Rollback dùng last-known-good digest và có DB/data migration plan.
- [ ] Deployed digests được rescanned khi advisory mới xuất hiện.
- [ ] Artifacts/reports/signatures/SBOM/provenance được lưu theo retention policy.

## 22. Câu hỏi tự kiểm tra

1. **Vì sao cùng commit chưa chắc tạo cùng image?** Vì base image, packages, metadata, compiler, build args và thời điểm có thể đổi.
2. **Tại sao cần một candidate push trước quét?** Để nhận OCI digest thật của artifact trong registry.
3. **Nguồn đáng tin để lấy digest sau Buildx push là gì?** Build metadata `containerimage.digest` hoặc action output.
4. **Digest và tag khác nhau thế nào?** Digest là content-addressed identity, tag là tên tham chiếu mutable.
5. **Git SHA có là OCI digest không?** Không.
6. **Local image ID có luôn bằng registry image digest không?** Không; thường là config digest.
7. **Lý do dùng `image@sha256:D` xuyên suốt?** Ràng buộc mọi test/scan/sign/deploy vào đúng artifact.
8. **Source unit tests có chứng minh image đã push chạy được không?** Không.
9. **Thử `docker run image@D` có kiểm tra image cuối cùng không?** Có trong phạm vi runtime/test environment, nếu D là artifact đã push.
10. **Cần kiểm tra test container entrypoint ở đâu?** Image config và runtime container; tránh override làm test khác app.
11. **Scanner dùng `registry://` có tác dụng gì?** Đọc artifact từ registry, không ưu tiên local copy.
12. **Scanner report khác release gate thế nào?** Gate phải trả fail theo policy chứ không chỉ xuất CVE list.
13. **`--only-fixed` nghĩa gì trong Scout?** Chỉ lọc CVE có bản sửa được scanner xác định.
14. **Một scan không thấy high CVEs có đủ để release không?** Không; còn test, trust, license, secrets, compliance và môi trường.
15. **Scanner lỗi do timeout có coi là PASS không?** Không; fail closed.
16. **Image có hai platforms, chỉ scan/test amd64 đã đủ chưa?** Chưa nếu arm64 cũng là target release.
17. **BuildKit SBOM cung cấp gì?** Inventory thành phần phần mềm theo phạm vi scan.
18. **Provenance mô tả gì?** Nguồn, vật liệu, builder và quá trình build theo schema.
19. **Provenance JSON có tự được ký bởi signer tin cậy không?** Không nhất thiết.
20. **Provenance `mode=max` có rủi ro gì?** Có thể đưa build-arg values/Dockerfile details vào metadata.
21. **Credential trong build stage nên truyền như thế nào?** BuildKit secret mounts, không qua ARG.
22. **Vì sao ký sau scanner/policy gates?** Không cấp release signature cho candidate chưa được duyệt.
23. **Cosign verify keyless phải kiểm tra gì?** Exact digest, certificate identity, OIDC issuer và trust chain.
24. **Một chữ ký hợp lệ có chứng minh image không có CVE không?** Không.
25. **Signed SBOM attestation khác image signature ra sao?** Nó ký một predicate/statement riêng, ngoài chữ ký image.
26. **`docker buildx imagetools create` giúp gì?** Gắn tag/manifest dựa trên artifact đã có, không chạy Dockerfile build lại.
27. **Tại sao `--prefer-index=false` đôi khi quan trọng?** Tránh wrap single-platform manifest thành index mới có digest khác.
28. **Có nên tự cho rằng promotion giữ digest không?** Không; phải kiểm tra metadata và registry-resolved digest.
29. **Khi nào mirror có thể đổi digest?** Khi đổi media type/index/annotations hoặc recompress layers.
30. **Chữ ký có tự đi theo copy image sang registry khác không?** Không được mặc định; cần copy/verify referrers.
31. **Nếu digest ở destination khác source cần làm gì?** Block và đánh giá artifact mới hoặc sửa cách copy.
32. **Release tag bất biến giúp gì?** Tránh bị ghi đè/nhầm gói; deploy vẫn nên pin digest.
33. **TOCTOU là gì trong pipeline này?** Kiểm tra A rồi chạy B vì tag thay giữa hai thời điểm.
34. **Compose có mặc định kiểm tra Cosign signatures không?** Không; cần gate ngoài Compose/admission.
35. **`docker inspect .Image` của container là registry index digest không?** Thường không; đó là local image config ID.
36. **Rollback nên dùng gì?** Last-known-good immutable digest cùng release evidence.
37. **Test code và test image có thể chia jobs không?** Có, nhưng artifact tests phải dùng cùng digest đã build.
38. **GitHub Actions cần `id-token: write` để làm gì?** Xin OIDC identity token cho keyless signing.
39. **Vì sao không ký từ workflow fork/branch không được duyệt?** Signer identity/trust policy sẽ bị nới rộng.
40. **Version tag của GitHub Action có đủ pin dependency không?** Production nên pin full commit SHA được review.
41. **Vì sao đặt scanner trước signer/publish trong DAG?** Để gate fail ngăn artifact chưa đạt được ký/công bố.
42. **Kết quả scan hôm nay có còn đúng sau CVE mới không?** Không; cần rescanning deployed artifacts.
43. **Một index multi-platform được ký có nghĩa từng platform đã được test không?** Không.
44. **Vì sao provenance subject phải khớp digest?** Tránh áp lời xác nhận của artifact khác.
45. **Mô hình cần ghi nhớ là gì?** Build once, freeze digest, test/scan/verify same digest, sign, promote without rebuild, deploy by digest.

## 23. Tài liệu tham khảo chính thức

- [Docker Docs – Docker Build GitHub Actions](https://docs.docker.com/build/ci/github-actions/): tổng quan build, push, tags, actions và workflow CI.
- [Docker Learn – Build a trusted container delivery pipeline](https://docs.docker.com/learn/content/build-a-trusted-delivery-pipeline/): thứ tự candidate → policy → Cosign sign/verify → release tag theo digest (tài liệu cập nhật 2026).
- [Docker Docs – Build with multiple platforms](https://docs.docker.com/build/building/multi-platform/): image index, QEMU/native/cross compilation.
- [Docker Docs – Multi-platform GitHub Actions](https://docs.docker.com/build/ci/github-actions/multi-platform/): matrices/platform builds và manifest merge.
- [Docker Docs – Test before push](https://docs.docker.com/build/ci/github-actions/test-before-push/): source/build test workflows; phân biệt với post-push image smoke test.
- [Docker Docs – docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--push`, `--metadata-file`, provenance/SBOM flags.
- [Docker Docs – docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): manifest/index digest và provenance/SBOM templating.
- [Docker Docs – docker buildx imagetools create](https://docs.docker.com/reference/cli/docker/buildx/imagetools/create/): carbon copy của index, `--prefer-index`, metadata output.
- [Docker Docs – Build attestations](https://docs.docker.com/build/metadata/attestations/): SLSA provenance, SBOM, image store/exporter.
- [Docker Docs – Provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): `mode=min/max`, schema và metadata exposure.
- [Docker Docs – SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): SPDX và phạm vi scan.
- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts thay cho ARG/ENV.
- [Docker Docs – Docker Scout CVEs CLI](https://docs.docker.com/reference/cli/docker/scout/cves/): `registry://`, `--only-severity`, `--only-fixed`, `--exit-code`.
- [Docker Docs – Docker Scout policy](https://docs.docker.com/reference/cli/docker/scout/policy/): đánh giá policy và exit codes.
- [Docker Docs – Vulnerability analysis](https://docs.docker.com/scout/explore/analysis/): SBOM, CVE matching và cập nhật advisory.
- [Sigstore – Cosign signing quickstart](https://docs.sigstore.dev/quickstart/quickstart-cosign/): ký container images theo digest.
- [Sigstore – Verify signatures](https://docs.sigstore.dev/cosign/verifying/verify/): issuer, certificate identity, payload digest.
- [Sigstore – Verify attestations](https://docs.sigstore.dev/cosign/verifying/attestation/): signed predicates/in-toto.
- [OCI – Image specification](https://github.com/opencontainers/image-spec): manifest/index/digest/content addressing.
- [OCI – Distribution specification](https://github.com/opencontainers/distribution-spec): registry API, manifests và referrers.

**Mô hình ghi nhớ:** **Không phát hành “cùng commit” mà hãy phát hành “cùng OCI artifact digest”.** Pipeline chuẩn: **build một lần → push candidate → đóng băng digest D → test image@D → scan registry://image@D → verify SBOM/provenance và security policy → ký và verify image@D → gắn release tag không rebuild → kiểm tra promoted digest vẫn bằng D → deploy/rollback bằng image@D.** Tag chỉ là cách đặt tên; scanner PASS có giới hạn và có thể thay đổi theo thời gian; chữ ký không tự chứng minh tests PASS; còn digest là cầu nối để tất cả bằng chứng nói về **chính gói cuối cùng đã được kiểm tra**.
