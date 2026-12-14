# Giới hạn của chữ ký khi image có cấu hình hoặc nội dung nguy hiểm

## 1. Một image đã ký vẫn có thể gây sự cố bảo mật

Nhóm DevSecOps chuẩn bị phát hành image cho ứng dụng xử lý tài liệu. Quy trình CI build image, ký bằng khóa được phê duyệt và đẩy vào private registry. Trên Kubernetes, admission policy kiểm tra chữ ký hợp lệ rồi cho phép triển khai. Sau đó, nhóm phát hiện:

- Image vẫn chạy tiến trình chính bằng `root`, trong khi workload được cấp thêm Linux capabilities không cần thiết.
- Image chứa một thư viện xử lý tài liệu có CVE nghiêm trọng và có dữ liệu đầu vào từ Internet.
- Một lớp image cũ có chứa token đã bị xóa bằng `RUN rm` ở lớp sau.
- `ENTRYPOINT` gọi một script không được review, có thể tải mã từ mạng lúc container khởi động.

**Chữ ký vẫn có thể hoàn toàn hợp lệ**. Điều nó chứng minh là nội dung/digest được tham chiếu đã được ký bằng một danh tính hay khóa phù hợp với chính sách kiểm tra, **không phải** nội dung an toàn, cấu hình phù hợp hoặc không tồn tại mã độc.

Bài này thuộc chương **Xác thực image** của module **DEVSECOPS_CONTAINER_SECURITY**, trong hành trình bảo vệ container từ build, phân phối, SBOM, registry cho đến chính sách Pod/Kubernetes và giám sát runtime. Trọng tâm là xác định **ranh giới của image signature**, không coi kết quả `signature verified` là lá chắn thay thế cho vulnerability scanning, secret scanning, image hardening hay workload policy.

> **Kết luận cần nhớ:** “Image có chữ ký hợp lệ” chỉ là một phần của quyết định tin cậy. Một artifact được ký đúng vẫn có thể **được xây bởi một pipeline bị chiếm, chứa lỗ hổng, có secrets trong layers, có cấu hình nguy hiểm hoặc bị triển khai với quyền quá cao**.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích chữ ký số image chứng minh gì, không chứng minh gì, và phân biệt chữ ký với hash/digest.
2. Nhận diện các tình huống **valid signature, unsafe image**, bao gồm cấu hình OCI image, Dockerfile, dependencies, credentials và malicious content.
3. Xác minh image đúng subject digest, publisher identity, signer key/certificate và phạm vi chính sách, kể cả multi-platform.
4. Phân biệt **signed image**, **signed SBOM**, **provenance attestation**, **VEX** và **runtime admission**.
5. Đọc metadata image một cách an toàn để tìm `USER`, `ENV`, `ENTRYPOINT`, history/layers và các tín hiệu cảnh báo.
6. Thiết kế các kiểm soát kết hợp: verified signatures, SBOM/CVE/secret scanning, image configuration policy, registry TLS, Pod Security Admission, admission policies và runtime monitoring.
7. Thực hành chứng minh một file dữ liệu có thể **được ký hợp lệ nhưng mô tả cấu hình không an toàn** mà không tạo credential thật hay phát hành image nguy hiểm.
8. Xây quy trình triage và ứng phó khi image đã ký bị phát hiện không đáng tin.

## 2. Bốn câu hỏi khác nhau của một chuỗi cung ứng an toàn

Một quyết định đưa image vào production phải trả lời ít nhất bốn câu hỏi độc lập:

| Câu hỏi | Loại chứng cứ | Điều chưa thể kết luận |
|---|---|---|
| **Bytes có đúng object được tham chiếu?** | OCI digest, content-addressed blobs | Object đó do ai tạo và có an toàn không |
| **Ai xác nhận object này?** | Image signature, key/certificate identity | Signer có đáng tin hoặc đã review nội dung chưa |
| **Object được tạo bằng quy trình nào?** | Provenance/build attestation, builder identity, source commit | Build chắc chắn không chứa malware hoặc sai cấu hình |
| **Object có phù hợp chạy ở môi trường này?** | SBOM/CVE/secrets/config/policy/runtime evidence | Không còn mọi nguy cơ hoặc zero-day |

Một image có chữ ký hợp lệ có thể trả lời một phần câu hỏi thứ hai. Nó không tự giải quyết câu hỏi thứ ba và thứ tư.

### 2.1. Tính toàn vẹn không tương đương tính lành tính

Một file cấu hình chứa `"runAsUser": 0` vẫn có thể được ký; chữ ký chỉ giúp xác nhận **file không bị sửa sau khi ký** theo mô hình mật mã đó. Tương tự, một executable có mã độc vẫn có thể có checksum SHA-256 và chữ ký hợp lệ của attacker hoặc của một publisher đã bị compromise.

### 2.2. Chữ ký không ngăn người có quyền ký phát hành sai

Ngay cả khi publisher được cấp phép, những trường hợp sau vẫn có thể xảy ra:

- Reviewer bỏ sót thay đổi nguy hiểm.
- Dependency bị nhiễm mã độc trước lúc build.
- Builder bị chiếm và đưa mã khác vào output.
- Script build tải artifact ngoài source kiểm soát.
- Signing identity bị đánh cắp hoặc bị cấp quyền quá rộng.
- Quy trình ký tự động đặt chữ ký lên **mọi** image, kể cả image fail kiểm định.

Do đó **chính sách ký** phải gắn với **điều kiện phát hành** và **nguồn gốc đáng tin**, chứ không chỉ chạy một lệnh ký ở cuối pipeline.

## 3. Chữ ký OCI image hoạt động ở mức nào?

### 3.1. Nội dung OCI image

OCI image có thể bao gồm:

~~~mermaid
flowchart TD
  TAG["registry.example.org/team/app:stable (tag mutable)"] --> IDX["OCI image index digest I"]
  IDX --> AMD["linux/amd64 manifest digest A"]
  IDX --> ARM["linux/arm64 manifest digest B"]
  AMD --> CFG1["config A + layer digests A"]
  ARM --> CFG2["config B + layer digests B"]
  IDX -.-> SIG["Signature / attestation referencing subject I"]
  AMD -.-> SA["Platform-specific evidence for A"]
  ARM -.-> SB["Platform-specific evidence for B"]
~~~

**Tag** là một reference có thể đổi. **Digest** định danh object với bytes cụ thể. Image index và từng platform manifest **có digests khác nhau**; config digest, manifest digest, compressed layer digest và `rootfs.diff_ids` cũng không được gọi lẫn nhau.

### 3.2. Ký digest nào?

Khi một công cụ ký OCI artifact, phải xác minh **subject được ký**:

- Image **index digest** cho release đa kiến trúc?
- Một **platform manifest digest** riêng?
- Một OCI artifact/SBOM attestation khác?
- Hay một file/JSON **blob** không phải image?

Các chữ ký có thể được lưu trong registry bằng tag convention hoặc OCI referrers/attachment mechanisms tùy công cụ và khả năng registry. Không giả định “tìm thấy một signature object trong repository” tự chứng minh **digest đang deploy** đã được ký đúng.

### 3.3. Chữ ký ràng buộc subject, không tự liệt kê package

Một signature được xác minh với expected digest cho phép kiểm tra rằng signer đã chấp thuận/sign object ấy, theo định nghĩa statement/protocol đang sử dụng. Nó **không tự phân tích image filesystem**, không phát hiện CVE và không kiểm tra `ENTRYPOINT` hoặc `USER`.

### 3.4. Mutable tag tạo rủi ro nhầm đối tượng

Ví dụ:

~~~text
09:00  CI build image A → ký digest A → tag app:stable
09:05  Pipeline khác thay app:stable → digest B
09:10  CD triển khai app:stable → kéo B
~~~

Chữ ký hợp lệ của A không chứng minh B đã được ký. Phải **resolve tag thành digest**, xác minh đúng digest, và deploy/promotion theo digest đã được duyệt để tránh khoảng cách thời gian TOCTOU (*time of check to time of use*).

## 4. Đọc kết quả xác minh chữ ký đúng cách

### 4.1. Một kết quả `verified` thường phụ thuộc vào chính sách tin cậy

Các điều kiện có thể gồm:

1. Chữ ký mật mã hợp lệ cho nội dung/subject.
2. Public key/certificate chain được tin theo cấu hình.
3. Signer identity khớp tổ chức/workflow/publisher cho phép.
4. Với keyless signing, OIDC issuer và certificate identity khớp kỳ vọng.
5. Nếu policy yêu cầu, thông tin transparency log/bundle/timestamp được xác minh.
6. Subject digest, artifact type và reference đúng đối tượng chuẩn bị triển khai.
7. Không có key/identity bị revoke theo chính sách hiện tại.

Không suy từ exit code 0 của một lệnh verify trong môi trường thử nghiệm rằng **mọi điều kiện release policy** đã được thực hiện.

### 4.2. Key-based và keyless signing

| Cơ chế | Dựa vào đâu? | Cần kiểm soát gì? |
|---|---|---|
| **Key-based** | Public key đã được tổ chức chấp nhận để verify signature | Private key protection, rotation, signer scope, revocation |
| **Keyless / identity-based** | Chứng thư ngắn hạn gắn danh tính OIDC/workload cùng hệ trust | Issuer, certificate identity, CI workflow context, log/bundle policy |
| **Registry identity only** | Authentication khi push/pull và registry RBAC | Không thay artifact signing hoặc publisher identity |
| **Digest pinning only** | Content identity theo digest | Không cho biết **ai** build/sign, có an toàn hay không |

Một public key cụ thể có thể xác minh chữ ký kỹ thuật, nhưng nếu key ấy thuộc attacker thì **không phải publisher đáng tin**. Mô hình ký phải đi cùng trust roots, identities và authorization.

### 4.3. Không dùng xác minh “có chữ ký bất kỳ”

Chính sách kém:

~~~text
if any_signature_verifies_with_any_provided_key:
    allow_deployment()
~~~

Một attacker có thể tự ký image của mình rồi gửi kèm public key. Chính sách phải so với **danh sách trust anchors/identities được tổ chức phê duyệt độc lập**, không dùng key mà chính artifact tự đề cử.

## 5. Cấu hình OCI image nguy hiểm dù signature hợp lệ

Một OCI image configuration có các trường như `User`, `Env`, `Entrypoint`, `Cmd`, `WorkingDir`, `ExposedPorts`, `Volumes` và labels. Signature của image digest có thể bảo vệ integrity của config bytes **đã được ký**, nhưng không đánh giá tính an toàn của giá trị trong đó.

### 5.1. `USER` root hoặc không xác định

Dockerfile có thể không đặt `USER`, khiến tiến trình container mặc định chạy bằng UID 0 trong nhiều môi trường. Một image ký hợp lệ nhưng chạy root **không đáp ứng** baseline non-root nếu workload không có override đáng tin.

Ngoài image config, Kubernetes `securityContext.runAsUser` có thể override user. Vì vậy:

- Kiểm tra **image default User**.
- Kiểm tra **Pod/container securityContext hiệu lực**.
- Kiểm tra `runAsNonRoot`, namespace/userns, Linux capabilities và quyền file.
- Không chỉ nhìn label `secure=true` rồi coi đã đáp ứng policy.

Container root không đồng nghĩa có mọi quyền host, nhưng làm tăng tác động ở một số cấu hình và không phải mặc định phù hợp với workload hardening.

### 5.2. `ENV`/`ARG`/`LABEL` chứa dữ liệu nhạy cảm

Một người build có thể đưa token vào `ENV API_TOKEN=...`, `LABEL` hoặc `ARG` rồi sử dụng trong `RUN`. Tùy cách dùng, dữ liệu có thể xuất hiện trong image config/history/layers/provenance, dù file secret đã bị xóa.

**Chữ ký chỉ xác nhận image bytes**, không mã hóa và không redaction secrets. Nếu image có secret, ký image đó còn giúp các bên xác nhận **chính xác secret-containing artifact** nhưng không làm secret khó đọc.

Không dùng dữ liệu thật trong Dockerfile. Khi cần secret ở build time, sử dụng BuildKit secret mounts hoặc cơ chế được phê duyệt và review các output/logs/caches.

### 5.3. `ENTRYPOINT` và `CMD` nguy hiểm

Một entrypoint được ký hợp lệ vẫn có thể:

- Khởi chạy shell script tải/execute nội dung qua mạng.
- Sử dụng `curl | sh` không kiểm tra nguồn và digest.
- Gọi tool debug hoặc set quyền quá rộng.
- Chạy process với cờ vô hiệu hóa xác minh TLS.
- Expose service quản trị không cần thiết.

**Image signatures không phân tích semantics của startup commands**. Có thể quét bằng static checks, review Dockerfile/scripts, allowlist executables, sandbox tests và kiểm soát network egress.

### 5.4. `EXPOSE`, `VOLUME` và labels

`EXPOSE 22` hoặc `EXPOSE 8080` trong image là metadata, **không tự publish port lên host**. Quyết định thực tế do runtime Pod/service/network config. Tương tự, `VOLUME` và labels có thể tác động vận hành nhưng không chứng minh mount an toàn hay không.

Tránh khẳng định chỉ cần `EXPOSE` là ứng dụng mở Internet. Phải kiểm tra Docker run/Compose/Kubernetes Service/Ingress/NetworkPolicy và tiến trình thực sự lắng nghe.

### 5.5. Healthcheck và shell

Một `HEALTHCHECK` phức tạp có thể vô tình gọi tool ngoài hoặc lộ dữ liệu qua output; nhưng các runtime hỗ trợ khác nhau. Kubernetes dùng readiness/liveness/startup probes riêng trong PodSpec, không dựa vào mọi metadata Docker image. Đừng cho rằng image đã ký thì health checks ở môi trường đích đã an toàn.

## 6. Những rủi ro thuộc Pod runtime không nằm trong image signature

### 6.1. PodSpec được quyết định ở lúc deploy

Một image rất tối giản, đã ký và đã quét vẫn có thể bị triển khai bằng:

~~~yaml
# ANTI-PATTERN để REVIEW, KHÔNG apply vào cluster.
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-deployment-example
  namespace: training
spec:
  containers:
    - name: app
      image: registry.example.org/team/app@sha256:REPLACE_WITH_VERIFIED_DIGEST
      securityContext:
        privileged: true
        runAsUser: 0
        allowPrivilegeEscalation: true
      volumeMounts:
        - name: host-data
          mountPath: /host-data
  volumes:
    - name: host-data
      hostPath:
        path: /var/log
        type: Directory
~~~

Đây là mẫu **minh họa các trường cấu hình nguy hiểm**, không dùng image digest giả để apply. Image signature **không ràng buộc** giá trị `privileged`, `runAsUser`, `hostPath` hoặc NetworkPolicy trong PodSpec trừ khi có cơ chế ký/kiểm tra deployment configuration riêng.

### 6.2. Các trường cần kiểm tra độc lập

| Nơi phát sinh | Ví dụ | Kiểm soát |
|---|---|---|
| Container securityContext | `privileged`, `allowPrivilegeEscalation`, Linux capabilities | Pod Security Standards, admission policy |
| Pod/Container identity | `runAsUser`, `runAsNonRoot`, `fsGroup` | Runtime validation, image user/permissions |
| Host access | `hostPID`, `hostIPC`, `hostNetwork`, `hostPath` | Namespace admission/RBAC policies |
| Devices / syscalls | `/dev` mounts, seccomp, AppArmor/SELinux | LSM, seccomp, node governance |
| Network | Services, Ingress, egress, DNS | NetworkPolicy/CNI, service auth, TLS |
| Secrets | env var, volume, CSI/external secrets | Short-lived identities, RBAC, encryption/rotation |
| Resource limits | CPU/memory/PIDs/ephemeral storage | Admission/resource policy, runtime monitoring |
| Supply-chain | Image digest, signature, SBOM, vulnerabilities | Registry/admission verification, CI gate |

Một image có chữ ký không làm cho deployment manifest trở nên bất biến. Dùng GitOps/change review/policy để kiểm soát cả image và PodSpec.

### 6.3. Kubernetes Pod Security Admission

Pod Security Standards chia các mức như **Privileged**, **Baseline** và **Restricted**. Chọn `Restricted` ở nơi phù hợp giúp kiểm soát nhiều thuộc tính nguy hiểm, nhưng không quét package CVE hoặc đánh giá publisher signature. Admission engine xác minh chữ ký cũng không tự áp Pod Security Standards nếu chưa được cấu hình kiểm soát cả hai.

Pod Security Admission thông thường đánh giá các request theo cơ chế Kubernetes; **không tự xóa toàn bộ Pods đã chạy** khi một CVE mới xuất hiện hoặc chính sách thay đổi.

## 7. Nội dung image nguy hiểm vẫn có thể được ký hợp lệ

### 7.1. OS packages và lỗ hổng chưa vá

Một image có thể dùng base image cũ với package do apk/dpkg/rpm quản lý. Ký vào digest không cập nhật package, không backport bản vá và không làm vulnerability scanner phát hiện CVE.

Triage cần:

1. Xác định distro/release, package name và full version/revision.
2. So với advisory nguồn vendor đúng hệ sinh thái.
3. Xác định fix có sẵn và attack surface trong workload.
4. Cập nhật base hoặc package; rebuild thành **digest mới**.
5. Quét OS packages, application dependencies và SBOM lại.
6. Ký/approve image mới rồi xác minh các workload thực chạy digest đã vá.

### 7.2. Application dependencies / vendored code

Thư viện npm, Python, Maven, Go, Rust hoặc .NET có thể bị ảnh hưởng dù image được ký. Với fat JAR, static binaries, shaded packages hoặc JavaScript bundle, scanner có thể thiếu metadata, dẫn tới **false negative**.

Signature verification không chứng minh SBOM hoàn chỉnh. Phải có inventory, lockfiles/provenance, binary analysis và ghi coverage gaps.

### 7.3. Malware, backdoor và dependency confusion

Attacker có thể đưa package độc hại qua dependency typosquatting, dependency confusion, compromised upstream artifact hoặc builder environment. CI có thể ký đúng digest chứa mã đó nếu pipeline không phát hiện.

Hậu quả: người deploy thấy “signature valid” nhưng workload vẫn chạy code độc hại. Ký chỉ kiểm tra **nguồn phát hành được chấp thuận**, không phải phân tích hành vi mọi bytes.

### 7.4. Credentials ở historical layers

Dockerfile:

~~~dockerfile
# LAB ONLY — chuỗi hoàn toàn giả, không dùng credential thật.
FROM alpine:3.22
RUN printf 'TRAINING_MARKER_NOT_A_SECRET\n' > /tmp/marker.txt
RUN rm /tmp/marker.txt
~~~

Trong final merged filesystem, file có thể biến mất, nhưng bytes trong layer trước vẫn tồn tại dưới dạng blob của image. Signature hợp lệ của manifest không làm bytes trong layer trở nên bí mật hoặc không thể tải; nó còn bảo đảm digest chính xác của artifact có blob đó.

### 7.5. Dangerous defaults / intentionally weak services

Một container có thể chứa web server với debug mode, test admin account, endpoint quản trị không xác thực, hoặc remote shell script trong startup. Các vấn đề này cần application security testing và runtime policy. Không vì ứng dụng được ký bởi doanh nghiệp mà bỏ kiểm tra default configs.

## 8. Chữ ký hợp lệ của ai? Vấn đề trust root và quyền ký

### 8.1. “Valid signature” chưa có nghĩa “authorized publisher”

Ví dụ hai khóa công khai A và B đều có thể xác minh chữ ký tương ứng. Nhưng nếu doanh nghiệp chỉ cho phép workflow của team Release ký image production thì **chữ ký của cá nhân ngoài tổ chức** không đủ.

Tối thiểu nên kiểm tra:

- **Trust anchor:** khóa hoặc root certificate được cấp qua hệ thống độc lập, không do image tự đưa ra.
- **Signer identity:** người/workload/repository/branch/service account mong đợi.
- **Issuer:** đơn vị cấp identity/certificate nếu dùng keyless signing.
- **Subject:** manifest hoặc index digest đang được phát hành.
- **Context:** môi trường CI, source repository, protected branch/tag, build provenance và release approval nếu policy yêu cầu.
- **Validity/revocation:** thời hạn, chính sách log/timestamp, key compromise hoặc thu hồi quyền ký.

### 8.2. Lỗi tự tin “bất kỳ public key nào cũng được”

Một image độc hại có thể được attacker ký bằng **khóa của chính attacker**. Nếu hệ thống chấp nhận `--key` được người deploy cung cấp tùy ý, chữ ký luôn có thể hợp lệ về toán học nhưng không có giá trị về **ủy quyền phát hành**.

Chính sách cần dùng identity allowlist/registry of trusted issuers gắn với service/repo cụ thể, được lưu bên ngoài artifact và bảo vệ khỏi sửa trái phép.

### 8.3. Key compromise

Nếu signing private key bị lộ, attacker có thể tạo signature mà verifier chấp nhận cho các artifact mới cho đến khi hệ thống thu hồi/không còn tin key đó theo policy. Khi nghi ngờ:

1. Giới hạn quyền phát hành và cô lập CI/runner/signing service liên quan.
2. Revoke/rotate khóa hoặc identity credentials.
3. Kiểm tra audit ký, digests được ký, registry tag mutation và workflow logs.
4. Đối chiếu source/build provenance và scan các artifact trong exposure window.
5. Reissue/attest lại image đáng tin theo quy trình, kiểm tra runtime workloads.

**Không xem chữ ký cũ vẫn verify được là bằng chứng key chưa từng bị lộ.**

### 8.4. CI runner có quyền ký và push cùng lúc

Một pipeline có quyền build, push và ký bằng cùng identity có thể bị attacker lạm dụng nếu job chạy trên PR không tin cậy hoặc cho phép thực thi arbitrary scripts. Cần:

- Protected branches/approval rules.
- Identity scope theo repository và workflow.
- Minimal permissions cho push/sign/promotion.
- Tách môi trường build không tin cậy khỏi release signing authority.
- Provenance từ builder/workflow được phê duyệt, với log/attestation có thể kiểm chứng.

Nếu ký tự động mọi build, **signature không thể tự thay thế bước promotion policy**.

## 9. SBOM được ký vẫn có thể thiếu package hoặc chứa thông tin sai

### 9.1. Một SBOM có chữ ký là hai thông tin riêng

- **SBOM:** package/component inventory theo phạm vi generator nhận diện.
- **SBOM signature/attestation:** ai tạo/xác nhận bản inventory đó và binding tới subject nào.

Một signed SBOM có thể:

- Được tạo từ **source lockfile**, không phải final runtime image.
- Chỉ liệt kê OS packages, bỏ application libraries.
- Không nhận diện static binary, vendored code hoặc nested JAR.
- Thuộc platform `amd64` nhưng được dùng cho workload `arm64`.
- Bị tạo bằng cataloger cấu hình sai hoặc pipeline bị chiếm.
- Dựa vào tag mutable, không có subject digest nhất quán.

**Chữ ký không chứng minh nội dung SBOM đã đầy đủ**. Phải đối chiếu SBOM với thành phần thực tế của image và ghi coverage gaps.

### 9.2. Attestation provenance có giới hạn tương tự

Provenance statement có thể ghi builder, source URI, commit và build materials. Nhưng:

- Statement do một principal chưa đáng tin phát hành không tự có giá trị.
- Builder có thể đã bị compromise hoặc chạy build scripts không an toàn.
- Inputs có thể chưa được pin digest hoặc chứa dependency nguy hiểm.
- Một signed provenance statement có thể đúng về quy trình nhưng output vẫn chứa CVE.

Vì vậy phải kiểm tra **trust vào builder/workflow**, tính đúng subject digest, tính đầy đủ của materials và các policy bổ sung. Mức bảo đảm provenance khác nhau tùy hệ thống và chuẩn áp dụng.

### 9.3. VEX không đồng nghĩa lỗ hổng đã biến mất

Một VEX statement có thể chỉ ra sản phẩm “not affected” theo lý do kỹ thuật, hoặc trạng thái ảnh hưởng khác. Nếu statement đã ký nhưng không có justification đáng tin, sai subject hoặc lạc hậu sau khi cấu hình thay đổi, không được tự suppression finding.

Phân biệt:

| Artifact | Khẳng định | Điều phải kiểm tra thêm |
|---|---|---|
| Image signature | Signer xác nhận digest/object | Publisher trust, scan, runtime policy |
| Signed SBOM | Signer xác nhận danh sách thành phần | Accuracy, completeness, đúng platform |
| Signed provenance | Signer xác nhận mô tả build | Builder trust, materials, reproducibility/risk |
| Signed VEX | Signer xác nhận trạng thái ảnh hưởng | Reason, issuer, subject, config validity |
| Vulnerability scan report | Scanner đối chiếu package với advisory | DB freshness, coverage, distro backports |

Không tự suy từ một chữ ký hợp lệ trên bất kỳ artifact phụ nào rằng toàn bộ chuỗi cung ứng đã an toàn.

## 10. Multi-platform, OCI index và giới hạn phạm vi chữ ký

### 10.1. Một release có thể có nhiều bytes khác nhau

Một OCI image index `sha256:I` có thể trỏ:

~~~text
index I (release multi-platform)
  ├── linux/amd64 manifest A → binary amd64, base packages A
  └── linux/arm64 manifest B → binary arm64, base packages B
~~~

Ngay cả khi cùng source commit, output compiler, native dependencies, distro revisions hoặc file permissions có thể khác.

### 10.2. Chữ ký index vs chữ ký manifest

Nếu tổ chức cho phép ký index digest, verifier phải xác minh **đúng index** và biết index chứa các child manifests nào. Signature bao phủ index object theo subject, nhưng **không tự nói scanner đã phân tích từng child manifest**. Nếu chỉ manifest A được quét, không thể suy manifest B cũng đạt gate.

Nếu tổ chức chỉ ký platform manifest, không tự kết luận các manifests khác trong index đã được ký. Phải thiết kế signature policy và scan coverage cho đúng đối tượng.

### 10.3. Attestation gắn index nhưng thiếu phạm vi platform

Một attestation SBOM có subject index mà generator chỉ catalog một platform là tình huống cần kiểm tra. Record tốt nên có:

~~~text
Repository:
Index digest (nếu có):
Child manifest digest:
OS / architecture / variant:
SBOM subject and generator/version:
OS package and application scan scope:
Signature/provenance identity:
Release decision:
~~~

Không đặt một digest giả vào báo cáo thật; lấy giá trị từ registry/builder đã xác minh.

### 10.4. Kubernetes imageID

Kubernetes PodSpec có thể tham chiếu image index digest, trong khi container runtime status hiển thị `imageID` dạng khác hoặc child manifest digest. Phải chuẩn hóa **đúng object type** và platform trước khi kết luận drift. Một ký tự hash khác không luôn là bằng chứng image chưa ký; có thể đơn giản đang so index và manifest.

## 11. Image được ký đúng nhưng vận chuyển qua registry không an toàn

### 11.1. Registry TLS bảo vệ một lớp khác

Chữ ký có thể giúp xác thực artifact digest theo trust policy, nhưng **không mã hóa** manifest/layers và không bảo vệ registry credentials khi truyền qua HTTP.

Các kiểm soát cần đi cùng:

- HTTPS có xác minh certificate chain và SAN đúng registry hostname.
- Không bật `insecure-registries` hoặc `skip_verify` trong production.
- Registry token giới hạn `pull`/`push` theo principal/repository.
- Bảo vệ bearer tokens, robot accounts và client private keys.
- Kiểm soát registry mirror/redirect và phân biệt tag mutable với digest.
- Registry audit và artifact retention để điều tra.

### 11.2. Tag substitution trước lúc xác minh

Nếu dùng tag để lựa chọn artifact, một registry account bị compromise có thể retag để trỏ image khác. Signature verification sẽ giúp chặn image **không có chữ ký được ủy quyền** nếu policy đúng, nhưng không chặn image độc hại đã được **authorized signer** ký trong một pipeline bị chiếm.

Phải kết hợp **digest pinning**, signer/source identity và release approvals.

### 11.3. Chữ ký không thay thế registry RBAC

Một publisher được tin không có nghĩa user khác được phép pull/push mọi repository. Signature verification và authentication/authorization là hai lớp khác; cần bảo vệ cả credential lẫn artifact.

## 12. Kết quả chữ ký và các mức độ tin cậy

### 12.1. Đừng gộp các trạng thái

| Trạng thái | Có thể kết luận | Không thể kết luận |
|---|---|---|
| `DIGEST_MATCH` | Object bytes khớp digest mong đợi | Publisher đã ký |
| `SIGNATURE_CRYPTO_VALID` | Signature toán học hợp lệ với key/cert đang dùng | Key/cert là publisher được phép |
| `SIGNER_AUTHORIZED` | Signer identity phù hợp allowlist/policy | Image không có CVE/secret |
| `PROVENANCE_ACCEPTED` | Build statement và builder identity đạt chính sách | Output tuyệt đối không chứa malicious code |
| `SCAN_POLICY_PASS` | Các checks được bật đạt tiêu chí theo thời điểm | Không có lỗ hổng chưa biết |
| `DEPLOYMENT_POLICY_PASS` | PodSpec/runtime controls đáp ứng quy định | Không có tấn công lúc runtime |
| `RUNTIME_VERIFIED` | Workload chạy digest được duyệt, giám sát theo policy | Sự cố tương lai không thể xảy ra |

Các trạng thái trên là **mô hình tư duy**, không phải enum của một sản phẩm cụ thể. Cần lưu evidence cho từng tầng thay vì một boolean `trusted=true` không giải thích được.

### 12.2. Coverage gaps không được biến thành PASS

Ví dụ scanner không nhận diện được Go static binary, hay không có vulnerability database mới. Khi ấy `SIGNER_AUTHORIZED` vẫn có thể đúng, nhưng `SCAN_POLICY_PASS` có thể là **INSUFFICIENT_COVERAGE**. Phải quản lý ngoại lệ/risk decision có hạn, không đặt `no vulnerabilities` khi chưa biết.

### 12.3. Chính sách theo môi trường

Staging, production và development có thể có tiêu chí khác nhau. Tuy nhiên **production policy phải gắn với namespace/cluster/workload và image digest**, tránh ký lại cùng image để bypass quy định cấu hình runtime.

## 13. Những lớp kiểm soát cần phối hợp với chữ ký

| Rủi ro | Image signature | Lớp cần bổ sung |
|---|---|---|
| Registry tag trỏ image ngoài ý muốn | Có thể chặn nếu đúng subject/publisher policy | Digest pinning, registry RBAC, tag governance |
| Root process trong image | Không kiểm tra tính an toàn của `User` | Dockerfile/config check, `runAsNonRoot` |
| Kubernetes `privileged: true` | Không bao phủ PodSpec | Pod Security Admission/OPA/Kyverno tương đương |
| CVE trong OS package | Không vá package | OS scan, vendor advisory, rebuild |
| CVE trong application dependency | Không vá library | Application scan, SBOM, update lockfile |
| Secret trong layer | Không mã hóa/xóa secret | Secret scanning, BuildKit secret mounts, rotation |
| Download mã tại startup | Không đánh giá hành vi runtime | Entrypoint review, egress policy, runtime detections |
| Compromised builder | Có thể ký output từ builder lỗi | Build provenance trust, isolated/restricted CI |
| Compromised signing key | Không tự phát hiện | Identity governance, key rotation, audit/revocation |
| Registry HTTP/TLS bypass | Không bảo vệ credential trên đường truyền | TLS verified CA/SAN, token scope |
| Container escape exploit | Không ngăn runtime exploit | Kernel patches, seccomp/LSM, capabilities, runtime monitoring |
| Artifact signed trước CVE mới | Signature vẫn đúng | Re-scan stored SBOM/new advisories, remediation SLA |

**Defense in depth:** kiểm định **ai phát hành** và **có được phép chạy** là hai quyết định tách biệt. Một kết quả PASS của chữ ký chỉ là input của release/admission gate.

## 14. Đánh giá Dockerfile: ví dụ signed-but-unsafe

### 14.1. Dockerfile mẫu cố ý kém an toàn

~~~dockerfile
# ANTI-PATTERN LAB: không sử dụng cho production.
FROM alpine:3.22
WORKDIR /app

# Không khai báo USER -> nhiều môi trường chạy mặc định UID 0.
ENV TRAINING_MARKER="LAB_ONLY_NOT_A_SECRET"

# Dùng script dựng từ dữ liệu giả, KHÔNG tải mã ngoài.
RUN printf '#!/bin/sh\necho HELLO_SIGNED_BUT_UNSAFE_LAB\n' \
      > /app/entrypoint.sh \
 && chmod 755 /app/entrypoint.sh

# Không có version/digest pinning của image trong template.
ENTRYPOINT ["/app/entrypoint.sh"]
~~~

Image này không tự trở thành mã độc. Nhưng nếu được ký và `cosign verify` thành công, điều đó **không thay đổi** thực tế nó vẫn có thể chạy UID 0 và dùng một tag base chưa pin digest.

### 14.2. Không cố tạo CVE hoặc secret thật

Lab chỉ cần marker giả. Không hạ version tới một package đã biết có exploit để “chứng minh signature thiếu tác dụng”. Không đưa credential thật vào `ENV` hoặc copy private key thật vào layer.

### 14.3. Điều gì làm image cải thiện?

Một Dockerfile tốt hơn nên:

- Chọn image base từ publisher được phê duyệt, pin digest cho release reproducibility.
- Tối giản packages, cập nhật security advisories và bỏ công cụ không cần ở runtime.
- Sử dụng multi-stage builds, loại build tools khỏi final stage.
- Sử dụng `USER` non-root và thiết lập file permissions phù hợp.
- Không đưa secrets vào image config/history/layers hoặc build logs.
- Tránh runtime download/exec từ nguồn không được xác minh.
- Định nghĩa startup behavior có thể kiểm tra và kiểm soát egress.
- Quét SBOM/CVE/secrets/config **trước khi ký/promote**.

### 14.4. Dockerfile mẫu cải thiện

~~~dockerfile
# TEMPLATE LAB, không phải security patch cho một CVE cụ thể.
# Production: dùng base được duyệt và pin @sha256:<VERIFIED_DIGEST>.
FROM alpine:3.22

WORKDIR /app
RUN addgroup -S appgrp \
 && adduser -S -D -H -G appgrp -u 10001 appuser \
 && printf '#!/bin/sh\necho NONROOT_TRAINING_LAB\n' \
      > /app/entrypoint.sh \
 && chmod 0555 /app/entrypoint.sh \
 && chown -R appuser:appgrp /app

USER 10001:10001
ENTRYPOINT ["/app/entrypoint.sh"]
~~~

Đây là ví dụ về **cải thiện cấu hình chạy**, không chứng minh mọi library/base package an toàn. Cần kiểm tra môi trường thực, build, tests và scan image digest mới. Không đặt một digest placeholder trong `FROM` rồi chạy nguyên mẫu.

## 15. Cần kiểm tra cả image metadata và filesystem

### 15.1. Chỉ kiểm tra một Dockerfile không đủ

Image có thể khác nội dung Dockerfile trong repo:

- Dockerfile đang được build từ commit khác.
- Base image tag đã đổi.
- Build args/context ảnh hưởng output.
- Build script tải dependency từ mạng.
- Cache/CI toolchain bị thay đổi.
- Một file được `COPY` từ stage khác hoặc external image.

Đọc final image config và filesystem bằng đúng digest là bước quan trọng. Khi có provenance hợp lệ, so với source/commit/builder được duyệt.

### 15.2. Các dấu vết cần xem

~~~text
Image config:
  User
  Env
  Entrypoint, Cmd
  WorkingDir
  Labels, ExposedPorts, Volumes

Image history:
  CreatedBy, EmptyLayer, build hints

Final merged filesystem:
  OS package database
  Installed application packages
  Executables, archives, credentials (không in secrets)

Historical OCI layers:
  Files đã bị whiteout, blobs được giữ lại

Registry/platform metadata:
  index digest, child manifests, signatures/attestations
~~~

Một scanner có thể thiếu khả năng nhận diện static/embedded code; cần ghi **unknown coverage** thay vì giả định “scan không có finding”.

### 15.3. Giới hạn của `docker image inspect`

Lệnh inspect cho thấy metadata/config, nhưng không tự giải nén kiểm tra mọi layer blobs. `docker image history --no-trunc` cho thấy history commands, không phải full file inventory. Nếu kiểm tra secrets, phải dùng công cụ/layer-aware scanning phù hợp mà không in secret values ra logs.

## 16. Provenance có thể giúp trả lời những câu chữ ký không trả lời

### 16.1. Mức độ ràng buộc

Một build provenance attestation thường liên hệ:

~~~text
Source commit/repository
        + Build definition
        + Builder identity/environment
        + Materials/base image references
                ↓
            Output digest
~~~

Xác minh provenance là công việc kiểm tra **quá trình tạo artifact**. Tuy nhiên provenance cũng là một lời khẳng định được tạo bởi builder hoặc service: chỉ đáng tin khi builder/issuer/subject và các điều kiện policy được xác minh.

### 16.2. Bản build reproducible

Nếu cùng source/materials/tools có thể tạo output tương đương theo quy trình reproducible, việc đối chiếu độc lập tăng độ tin cậy. Nhưng reproducible build không tự bảo đảm source không chứa logic độc hại hoặc không có CVE.

### 16.3. Chỉ ký sau khi đạt quality gates

Một pipeline hợp lý:

~~~mermaid
flowchart TD
  SRC["Reviewed source + locked dependencies"] --> BLD["Controlled build / provenance"]
  BLD --> D["Capture immutable image digest/platform"]
  D --> SB["Generate + reconcile SBOM"]
  D --> CV["OS/app CVE, secret, malware/config scans"]
  D --> TEST["Tests + review Dockerfile / startup"]
  SB --> G{"Quality & risk policy pass?"}
  CV --> G
  TEST --> G
  G -->|"No"| HOLD["Quarantine/fix/rebuild"]
  HOLD --> BLD
  G -->|"Yes"| SIGN["Authorized signing/attestation for exact digest"]
  SIGN --> PROM["Promote by digest + verify signature at deploy"]
  PROM --> K8S["Kubernetes runtime/admission policy"]
  K8S --> MON["Monitor running digests/new advisories"]
~~~

Một số tổ chức ký **mọi build** nhằm bảo toàn provenance, rồi dùng **promotion attestation** riêng để xác nhận đã đạt gate. Đó cũng là mô hình hợp lệ nếu admission policy phân biệt **build authenticity** và **release approval**. Không suy “đã ký” đồng nghĩa “đã được phép deploy”.

## 17. Quyết định nào thuộc CI, registry, admission và runtime?

| Giai đoạn | Nên kiểm tra | Không nên kỳ vọng |
|---|---|---|
| Source review | Dependency constraints, Dockerfile, secrets-in-code, permissions | Biết chắc final image bytes |
| Build | Builder trust, pinned base, reproducibility/provenance | Hết mọi rủi ro runtime |
| Pre-promotion CI | SBOM, CVE, secret, malware/config checks; authorized signing | Tự xác nhận PodSpec production |
| Registry | Digest, tags, provenance/signatures, RBAC, HTTPS | Runtime syscalls hoặc network behavior |
| Admission | Signature identity, release attestation, PodSpec security controls | Cập nhật mọi Pod hiện hữu khi policy đổi |
| Runtime | Actual imageIDs, process/network/syscall telemetry, policy drift | Tự thay thế image vulnerable bằng bản vá nếu không có workflow |
| Incident response | Quarantine, rotate credentials, rebuild/verify and rollout | Ký lại artifact độc hại thành artifact lành tính |

### 17.1. Phải tránh TOCTOU

Nếu CI quét image A theo tag, sau đó ký B và deploy C vì tag di chuyển, pipeline có thể có “cả scan và signature” nhưng **không cùng artifact**. Từng gate phải nói về **một digest cụ thể** và promotion phải dùng output đã được duyệt.

### 17.2. Ranh giới trách nhiệm

Security/SecOps có thể cung cấp verifier/policy; Platform quản lý builder/registry; Application team chịu trách nhiệm dependencies/entrypoint; Release/Ops xác nhận deployment. Không để “có signature” trở thành lý do bỏ owner remediation hoặc ngoại lệ lỗ hổng có thời hạn.

## 18. Ví dụ thao tác: inspect đúng image mà không nhầm chữ ký

### 18.1. Định danh local image

Ví dụ với image lab do bạn tự build:

~~~bash
# IMAGE_REF là image lab được phép kiểm tra, không phải hostname thật.
docker image inspect IMAGE_REF \
  --format 'Local image ID={{.Id}} User={{json .Config.User}}'

docker image inspect IMAGE_REF \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'

docker image inspect IMAGE_REF \
  --format 'Env={{json .Config.Env}}'

docker image history --no-trunc IMAGE_REF
~~~

**Cẩn trọng:** `Config.Env` và history có thể chứa secrets. Trong môi trường thật chỉ dùng lệnh `Env=...`/`--no-trunc` trên image kiểm soát, không tự đưa output vào CI logs, ticket hoặc chat. Có thể tạo parser redaction trước khi xuất metadata.

### 18.2. Inspect không bằng xác minh signature

`docker image inspect` trả image config và local image ID. Nó **không tự xác minh OCI signature**. Config digest/image ID local cũng không luôn bằng manifest digest của registry; không đưa `.Id` vào vị trí `registry@sha256:<manifest-digest>` nếu chưa hiểu mapping.

### 18.3. Câu hỏi cho một image đã ký

~~~text
Image signer identity / key: ?
Verified subject digest and platform: ?
Image config User: ?
Effective runtime User/securityContext: ?
Entrypoint/Cmd and scripts: ?
ENV/ARG/labels/history secret leakage: ?
OS/application packages and CVEs: ?
Unmanaged binaries / malware/secret findings: ?
Provenance and base digest: ?
Kubernetes workload imageID: ?
~~~

Nếu chỉ trả lời được hai dòng đầu, **chưa đủ đưa ra kết luận image an toàn để chạy**.

## 19. Ví dụ xác minh bằng Cosign: kiểm identity, không chỉ chữ ký

### 19.1. Chuẩn bị một image digest đã biết

Quy trình thực tế nên lấy digest qua builder/registry được tin:

~~~text
registry.example.org/team/api@sha256:<VERIFIED_MANIFEST_OR_INDEX_DIGEST>
~~~

Trong câu lệnh thật, thay `<...>` bằng chuỗi digest đã xác minh theo cách công cụ nhận. Đừng dùng tag mutable trong bước kiểm tra cuối.

### 19.2. Xác minh theo khóa đã được phê duyệt

Với Cosign và public key được phân phối độc lập qua hệ trust của tổ chức:

~~~bash
# MẪU CÚ PHÁP, không chạy nguyên trạng với placeholder.
cosign verify \
  --key /path/to/APPROVED_RELEASE_PUBLIC_KEY.pub \
  registry.example.org/team/api@sha256:VERIFIED_DIGEST
~~~

Thành công nghĩa là Cosign xác minh signature/binding theo options và cơ chế của phiên bản đang dùng. Phải xem **output digest, certificate/identity nếu áp dụng, signature attachments và trust policy**. Lệnh này không thực hiện quét CVE, secret, Dockerfile hardening hoặc runtime PodSpec.

### 19.3. Xác minh identity-based/keyless

Với phiên bản Cosign hỗ trợ, cách kiểm tra thường cần pin identity và OIDC issuer, ví dụ:

~~~bash
# TEMPLATE: thay repository/workflow identity bằng thông tin được duyệt.
cosign verify \
  --certificate-identity "https://github.com/ORG/REPO/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  registry.example.org/team/api@sha256:VERIFIED_DIGEST
~~~

**Không copy identity minh họa vào allowlist production.** Hình thức certificate identity phụ thuộc workflow/CI/issuer và chính sách phát hành hiện hành; đọc bản ghi thực và tài liệu Cosign phiên bản đã cài. Khi registry/service dùng key-based signing, các flags keyless không tự phù hợp.

### 19.4. Không dựa vào output chứa một chữ `Verified`

Các câu hỏi cần trả lời sau lệnh:

1. Image reference đã được resolve tới digest nào?
2. Đây là index digest hay child manifest digest?
3. Chữ ký thuộc **đúng** subject đó không?
4. Public key hoặc identity có được phê duyệt cho **service/environment** này không?
5. Có yêu cầu kiểm tra transparency log/bundle/issuance/time và có đạt không?
6. Build provenance/release approval có đạt không?
7. Cấu hình, vulnerabilities và secrets đã được kiểm tra bởi gate nào?

Đừng tự thêm `--insecure-ignore-tlog` hoặc những tùy chọn làm yếu policy để vượt lỗi xác minh mà không có quy trình đánh giá.

### 19.5. Verify không phải sign

Chỉ nhóm/workflow phát hành được ủy quyền mới nên sở hữu signing authority. Không đưa private signing key vào Docker image, PodSpec, PR không tin cậy hoặc public repository. Nếu dùng key-based, bảo vệ khóa trong KMS/HSM hoặc secret management thích hợp, có rotation và access audit.

## 20. Lab A — Chứng minh “ký hợp lệ” không có nghĩa “cấu hình an toàn”

### 20.1. Mục tiêu

Lab này sử dụng **chữ ký trên một blob JSON giả** để minh họa giới hạn mật mã. Nó **không tự ký OCI image**; cần phân biệt rõ với Cosign image signing trên registry digest. Không có network, registry credentials hoặc nội dung khai thác.

Điều kiện: một môi trường lab được phép sử dụng Cosign và shell; câu lệnh có thể yêu cầu nhập passphrase khi tạo/sign khóa. Nếu chưa có Cosign, có thể thực hành phân tích JSON và câu hỏi mà không giả mạo kết quả verify.

### 20.2. Dữ liệu giả mô tả image nguy hiểm

~~~bash
umask 077
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"

cat > "$LAB_DIR/unsafe-image-report.json" <<'JSON'
{
  "lesson": "image-verification-010",
  "artifact_type": "SIMULATED_IMAGE_CONFIGURATION_NOT_OCI_IMAGE",
  "image_ref": "registry.example.invalid/team/demo:lab",
  "configuration": {
    "User": "0",
    "Entrypoint": ["/bin/sh", "-c", "echo LAB_ONLY"]
  },
  "observations": [
    "Default UID 0 requires runtime-policy review",
    "No real secret or dangerous payload is included"
  ]
}
JSON
~~~

JSON này chứa metadata rủi ro `User=0`, nhưng không chứa mã độc hay secret.

### 20.3. Sinh cặp khóa riêng cho lab

Trong thư mục tạm riêng:

~~~bash
(
  cd "$LAB_DIR" || exit 1
  cosign generate-key-pair
)
~~~

Công cụ có thể hỏi passphrase và tạo `cosign.key`/`cosign.pub`. Không đặt `COSIGN_PASSWORD` trong lệnh shell hoặc logs công khai. **Đây chỉ là khóa của học viên**, không có thẩm quyền phát hành image doanh nghiệp.

### 20.4. Ký blob và xác minh

~~~bash
cosign sign-blob \
  --key "$LAB_DIR/cosign.key" \
  --output-signature "$LAB_DIR/config.sig" \
  "$LAB_DIR/unsafe-image-report.json"

cosign verify-blob \
  --key "$LAB_DIR/cosign.pub" \
  --signature "$LAB_DIR/config.sig" \
  "$LAB_DIR/unsafe-image-report.json"
~~~

**Kết quả mong đợi:** phiên bản Cosign hỗ trợ cú pháp trên có thể xác minh blob chưa đổi với public key tương ứng. Nếu cần bundle/flag khác ở phiên bản Cosign đang dùng, đối chiếu `cosign sign-blob --help`/`verify-blob --help`, đừng tắt kiểm tra bảo mật trong hệ thống thật chỉ để chạy ví dụ.

### 20.5. Điều lab chứng minh

- File JSON có thể chứa thông tin **cấu hình cần review**.
- Chữ ký blob có thể hợp lệ với khóa của học viên.
- Khi ký xong, **nội dung JSON không tự thay đổi**: `"User": "0"` vẫn còn.
- Chữ ký **không** quyết định giá trị `User=0` có được phép ở production hay không.
- Chữ ký này chỉ cho **blob**, không có nghĩa bất kỳ container image thực nào đã được ký.

### 20.6. Bài tập phân biệt scope

Trong báo cáo, hãy viết hai câu:

1. “`cosign verify-blob` kiểm tra chữ ký của file JSON mẫu với public key đã chọn.”
2. “Kết quả này không tự chứng minh OCI manifest digest, signer identity của doanh nghiệp, CVE status hoặc Kubernetes securityContext của một image production.”

Không viết “image đã được Cosign verify” sau khi chỉ ký blob.

## 21. Lab B — Một ký tự đổi làm signature fail, nhưng rủi ro vẫn chưa được đánh giá

### 21.1. Mục tiêu

Quan sát **integrity property** của chữ ký trên cùng file giả từ Lab A. Không tạo registry image, không làm thay đổi system trust.

### 21.2. Sao chép và sửa nội dung của bản demo

~~~bash
cp -- "$LAB_DIR/unsafe-image-report.json" \
  "$LAB_DIR/changed-image-report.json"

# Thay một marker không ảnh hưởng gì trong dữ liệu giả.
sed -i 's/No real secret or dangerous payload is included/LAB_MARKER_CHANGED/' \
  "$LAB_DIR/changed-image-report.json"
~~~

Nếu trên macOS/BSD không hỗ trợ `sed -i` tương tự, sử dụng editor tạo file mới; không sửa file đã ký gốc.

### 21.3. Verify dùng chữ ký cũ

~~~bash
cosign verify-blob \
  --key "$LAB_DIR/cosign.pub" \
  --signature "$LAB_DIR/config.sig" \
  "$LAB_DIR/changed-image-report.json"
~~~

**Kết quả kỳ vọng:** xác minh **FAIL**, bởi bytes của file đã đổi sau khi ký. Nếu lệnh vẫn pass, kiểm tra các file có thực khác nhau, public key và command flags; không tự kết luận cơ chế chữ ký “không hoạt động”.

### 21.4. Diễn giải chính xác

| Trường hợp | Chữ ký mật mã | Nội dung theo policy |
|---|---|---|
| File A gốc: `User=0`, ký bằng khóa lab | Có thể hợp lệ | Cần review: root default |
| File B: sửa một chuỗi, dùng chữ ký của A | Phải fail | Không kết luận an toàn vì chữ ký sai |
| File C: giả định cấu hình non-root, ký hợp lệ | Có thể hợp lệ | Vẫn cần CVE/secrets/runtime checks |
| File D: mô tả app chứa CVE, ký hợp lệ | Có thể hợp lệ | **Vulnerability vẫn tồn tại** |

Chữ ký giúp bảo vệ **integrity của nội dung đã chọn**, nhưng chính nội dung đó vẫn phải qua security evaluation.

### 21.5. Tự kiểm

1. Nếu attacker có private key của authorized signer, có thể ký image độc hại không?
2. Nếu một JSON nguy hiểm được signer hợp lệ ký, verify có quyền “đánh rớt vì nguy hiểm” không?
3. Nếu một JSON tốt bị sửa, verify có còn cho phép không?
4. Cần policy gì để kết hợp integrity và kiểm định nội dung?

## 22. Lab C — Build image lab chạy root và quan sát metadata

### 22.1. Mục tiêu và phạm vi

Chứng minh **image config tồn tại độc lập với signature** bằng local Docker image, nhưng không yêu cầu ký OCI image hoặc push lên registry. Chỉ dùng marker an toàn; không chạy container có quyền host, không dùng `--privileged`, không mount Docker socket.

Điều kiện: Docker Engine/BuildKit được phép chạy trên máy lab; base image từ nguồn được duyệt. Nếu Docker không khả dụng, phân tích Dockerfile/expected result mà không ghi giả đã thực thi.

### 22.2. Dockerfile lab

~~~bash
cat > "$LAB_DIR/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.22
WORKDIR /app
RUN printf '#!/bin/sh\necho SIGNATURE_CANNOT_FIX_ROOT_LAB\n' \
    > /app/start.sh && chmod 0555 /app/start.sh
# Cố ý KHÔNG đặt USER để quan sát default root.
ENTRYPOINT ["/app/start.sh"]
DOCKERFILE

cat > "$LAB_DIR/.dockerignore" <<'IGNORE'
*.key
*.pub
*.sig
*.json
*.pem
.git
.env
**/.env
IGNORE
~~~

### 22.3. Build context

~~~bash
docker build \
  --progress=plain \
  -t local/image-verification-010:root-lab "$LAB_DIR"

docker image inspect local/image-verification-010:root-lab \
  --format 'ImageID={{.Id}} User={{json .Config.User}}'

docker image inspect local/image-verification-010:root-lab \
  --format 'Entrypoint={{json .Config.Entrypoint}}'
~~~

**Lưu ý:** `.Config.User` có thể là chuỗi rỗng, biểu thị Docker image không đặt user mặc định; với base Alpine như mẫu, tiến trình thường chạy UID 0. Đừng suy chỉ từ chuỗi trống trên mọi image/runtime; khi điều tra production phải xem base config và runtime securityContext.

### 22.4. Chạy không cấp quyền host

~~~bash
# Chỉ image lab do chính bạn build; network bị tắt, read-only,
# không thêm đặc quyền hoặc mounts.
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/image-verification-010:root-lab
~~~

Lệnh này in marker. Việc process mặc định có UID 0 bên trong container không làm lệnh demo tự có đặc quyền host; `--cap-drop ALL` và `no-new-privileges` giảm quyền hơn nữa. Mục tiêu là xem default user của image, không thử container escape.

### 22.5. Kết luận phải ghi

“Image config không đặt non-root user. Chữ ký hợp lệ (nếu sau này được cấp cho đúng digest) **không sửa** default user. Kubernetes admission nên áp chính sách non-root cùng những controls khác, và App team cần sửa Dockerfile/rebuild.”

Không tự nói image lab đã ký khi chưa có signature.

## 23. Lab D — Chặn cấu hình không an toàn bằng policy độc lập

### 23.1. Mục tiêu

Xây một trình kiểm tra **mô phỏng bằng Python standard library**, không chạy lệnh hệ thống hoặc gọi registry. Input là JSON giả mô tả verified status, image config và Pod security settings. Lab minh họa tại sao `signature_ok=True` không đủ để allow.

### 23.2. Mẫu giả

~~~python
# MÔ PHỎNG: các booleans là input giả, không phải kết quả
# xác minh chữ ký/certificate thật.
cases = [
    {
        "name": "signed-but-root",
        "signature_ok": True,
        "trusted_signer": True,
        "sbom_coverage_ok": True,
        "vuln_gate_ok": True,
        "secret_scan_ok": True,
        "image_user": "0",
        "pod_privileged": False,
        "pod_run_as_non_root": False,
    },
    {
        "name": "signed-but-cve",
        "signature_ok": True,
        "trusted_signer": True,
        "sbom_coverage_ok": True,
        "vuln_gate_ok": False,
        "secret_scan_ok": True,
        "image_user": "10001",
        "pod_privileged": False,
        "pod_run_as_non_root": True,
    },
    {
        "name": "signed-but-privileged-pod",
        "signature_ok": True,
        "trusted_signer": True,
        "sbom_coverage_ok": True,
        "vuln_gate_ok": True,
        "secret_scan_ok": True,
        "image_user": "10001",
        "pod_privileged": True,
        "pod_run_as_non_root": True,
    },
    {
        "name": "all-example-gates-pass",
        "signature_ok": True,
        "trusted_signer": True,
        "sbom_coverage_ok": True,
        "vuln_gate_ok": True,
        "secret_scan_ok": True,
        "image_user": "10001",
        "pod_privileged": False,
        "pod_run_as_non_root": True,
    },
]

def lab_policy_pass(record):
    required_evidence = (
        record["signature_ok"],
        record["trusted_signer"],
        record["sbom_coverage_ok"],
        record["vuln_gate_ok"],
        record["secret_scan_ok"],
    )
    if not all(required_evidence):
        return False
    if record["image_user"] in ("", "0", "root"):
        return False
    if record["pod_privileged"]:
        return False
    if not record["pod_run_as_non_root"]:
        return False
    return True

outcomes = {
    record["name"]: lab_policy_pass(record)
    for record in cases
}
print(outcomes)
assert outcomes == {
    "signed-but-root": False,
    "signed-but-cve": False,
    "signed-but-privileged-pod": False,
    "all-example-gates-pass": True,
}
~~~

### 23.3. Cách hiểu kết quả

**Cả bốn record đều giả định signature đã hợp lệ.** Ba record đầu vẫn phải fail vì root, CVE gate hoặc privileged Pod. Record cuối chỉ **pass đúng các kiểm tra mô phỏng**, không chứng minh nó hoàn toàn an toàn.

### 23.4. Những giới hạn phải công bố

- `trusted_signer=True` không xác thực một public key hoặc certificate thật.
- `vuln_gate_ok=True` không chứng minh DB mới, scan đủ packages/platforms.
- `secret_scan_ok=True` không bảo đảm không có secret trong mọi historical layer.
- `image_user="10001"` không tự chứng minh PodSpec/host userns, filesystem permissions an toàn.
- Runtime effective securityContext có nhiều trường khác: seccomp/LSM, capabilities, host networking, hostPath và mount flags.
- Python demo không phải OPA/Rego, Kyverno hoặc Kubernetes admission controller.

**Tuyệt đối không dùng các boolean do người build tự khai như security attestation đáng tin.** Cần verifier/admission engine do security/platform quản trị, có identity, subject và policy được bảo vệ.

## 24. Lab E — So sánh một Pod đã ký image với Pod được harden

### 24.1. Mục tiêu

Hai Pod có thể sử dụng **chính cùng một image digest đã ký** nhưng có bảo vệ runtime khác hẳn nhau. Lab chỉ đọc YAML và so chính sách; **không apply Pod có `privileged: true`** lên cluster.

### 24.2. Pod A: image giống nhau, cấu hình runtime nguy hiểm

~~~yaml
# ANTI-PATTERN — chỉ đọc và review, KHÔNG triển khai.
apiVersion: v1
kind: Pod
metadata:
  name: demo-unsafe
  namespace: training
spec:
  containers:
    - name: app
      image: registry.example.org/team/demo@sha256:VERIFIED_PLACEHOLDER
      securityContext:
        privileged: true
        runAsUser: 0
        allowPrivilegeEscalation: true
        capabilities:
          add: ["SYS_ADMIN"]
~~~

Đây là mẫu **không nên triển khai**: `privileged` và các quyền bổ sung tăng bề mặt tấn công; không cần chạy thử để chứng minh chúng xuất hiện trong PodSpec. Image ref dùng digest placeholder chưa hợp lệ.

### 24.3. Pod B: baseline runtime chặt hơn

~~~yaml
# TEMPLATE — cần thay digest thật và kiểm tra app compatibility.
apiVersion: v1
kind: Pod
metadata:
  name: demo-hardened
  namespace: training
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.org/team/demo@sha256:VERIFIED_PLACEHOLDER
      securityContext:
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
        limits:
          cpu: 200m
          memory: 256Mi
~~~

Đây chỉ là **mẫu một phần**: image ứng dụng phải hỗ trợ non-root/read-only rootfs; bổ sung ServiceAccount, seccomp/LSM, volume mounts cho writable paths, network policy và probes theo workload. `runAsNonRoot` không loại CVE trong application library.

### 24.4. Bảng so sánh

| Thuộc tính | Pod A | Pod B | Image signature có nhận biết? |
|---|---|---|---|
| Image reference | Cùng digest giả | Cùng digest giả | Chữ ký có thể liên quan **image**, không PodSpec |
| `privileged` | true | không bật | **Không** |
| UID process | 0 | 10001 | **Không** nếu thuộc Pod override |
| `allowPrivilegeEscalation` | true | false | **Không** |
| Capabilities | thêm SYS_ADMIN | drop ALL | **Không** |
| Root filesystem | writable mặc định | read-only | **Không** |
| CVE trong image | Có thể cùng findings | Có thể cùng findings | **Không đánh giá CVE** |
| Secret access | Theo mounts/RBAC | Theo mounts/RBAC | **Không đánh giá quyền** |

**Kết luận:** cùng image digest/signature vẫn có thể tạo hai mức bảo vệ khác nhau. Admission policy nên phối hợp image verification và Pod security.

### 24.5. Kiểm thử bằng dry-run ở môi trường được cấp quyền

Trong một cluster lab có Pod Security Admission phù hợp, platform owner có thể kiểm tra **server-side dry-run** thay vì thật sự tạo Pod:

~~~bash
# PSEUDO-COMMAND: chỉ chạy với YAML hoàn chỉnh và quyền lab phù hợp.
kubectl -n training apply --dry-run=server \
  -f reviewed-pod-template.yaml
~~~

Nếu `--dry-run=server` được hỗ trợ, admission hooks có thể được gọi theo chế độ dry-run; một số admission webhooks có side effects hoặc cấu hình đặc thù không cho phép dry-run. **Không coi dry-run thành công là bằng chứng mọi policy runtime đã pass**; phải xem chính sách thực và kết quả triển khai ở môi trường hợp lệ. Không dùng mẫu Pod A làm input nếu điều đó vi phạm nguyên tắc an toàn lab.

## 25. Lab F — Multi-platform và sai subject trong một release đã ký

### 25.1. Mục tiêu

Giải một bài tập trên bảng đối chiếu có dữ liệu giả, không cần registry hay signing key thật.

### 25.2. Bối cảnh

Một release có image index I, child manifest A cho `amd64` và B cho `arm64`:

~~~text
I = INDEX_DIGEST_PLACEHOLDER
A = AMD64_MANIFEST_PLACEHOLDER
B = ARM64_MANIFEST_PLACEHOLDER

Signature S1: subject I; signer=trusted-release-bot
SBOM A: subject A; OS+App coverage PASS
SBOM B: không có
Scanner A: PASSED release policy (tại thời điểm X)
Scanner B: không chạy
Kubernetes nodes: amd64 + arm64
~~~

### 25.3. Câu hỏi

1. Có signature hợp lệ cho index I, có thể chấp nhận toàn bộ release chưa?
2. Vì sao scanner A không đủ đại diện cho B?
3. Nếu policy yêu cầu signature trên **mỗi child manifest**, signature trên index I có tự thỏa không?
4. Nếu cluster chỉ chạy amd64 hôm nay, có thể phát hành image index thiếu SBOM arm64 vào production mà không có risk decision?
5. Khi scheduler chuyển Pod sang arm64 node, điều gì cần kiểm tra lại?

### 25.4. Đáp án có lập luận

1. **Chưa đủ để kết luận an toàn**: signature xác thực index I theo trust policy; B chưa được kiểm kê/quét.
2. Khác architecture/native code/distro packages có thể thay đổi finding.
3. **Không**, nếu rule đòi chữ ký child manifests riêng; phải đáp ứng đúng subject policy.
4. Phụ thuộc release/platform policy; có thể chặn B hoặc chặn cả index đến khi đủ coverage. Không được tự ghi `PASS_ALL_PLATFORMS`.
5. Verify B subject/signature theo policy, scan/SBOM B, Pod security và runtime imageID; không dùng kết quả của A để thay thế.

### 25.5. Bài mở rộng

Cho tình huống signature của A hợp lệ với một signer lạ không nằm trong allowlist của team. Hãy phân loại:

~~~text
Cryptographic signature: potentially valid
Authorized signer: FAIL
Image content scan: unknown
Deployment approval: BLOCK
~~~

Đây là một kiểu lỗi **trust authority**, khác với tình huống signed-but-unsafe content; cả hai đều cần policy kiểm soát.

## 26. Lab G — Diễn tập incident với image đã ký nhưng chứa secret giả

### 26.1. Mục tiêu

Thực hành quyết định xử lý khi scanner tìm thấy dấu vết secret trong **historical OCI layer của một image đã ký**. Sử dụng hoàn toàn sự kiện và token giả, không thử thu hồi credential thật.

### 26.2. Dữ liệu sự kiện giả

~~~text
LAB-INCIDENT-007
2027-04-05 09:00: CI builds digest A (amd64)
2027-04-05 09:05: Authorized release-bot signs digest A
2027-04-05 09:10: Registry accepts push and production deploys A
2027-04-05 10:30: Layer-aware scan reports LAB_ONLY_TOKEN marker
2027-04-05 10:35: Analyst confirms marker belongs to an older layer
2027-04-05 11:00: Team claims "signature valid, therefore image is safe"
~~~

Marker là chuỗi **không có giá trị xác thực**. Trong sự cố thật, không dán credential vào ticket để xác minh nó tồn tại.

### 26.3. Quyết định mong đợi

1. **Không dùng signature PASS để phủ nhận secret finding.**
2. Xác minh image subject digest và layer blob cụ thể, phân biệt false positive với secret thật bằng quy trình không lộ giá trị.
3. Nếu secret thật: revoke/rotate **ngay theo mức rủi ro**, vì `RUN rm` không xóa blob cũ.
4. Chặn promotion/redeploy image A nếu policy yêu cầu; điều tra những registry/mirrors/nodes đã pull.
5. Sửa Dockerfile/CI secret handling, rebuild sạch thành digest B; verify secret scan including historical layers.
6. Quét CVE/config và verify provenance/signature cho B; không chỉ “ký lại A”.
7. Triển khai B, kiểm tra Pod imageIDs; xử lý artifact retention/cache theo policy.
8. Kiểm tra registry access logs, unauthorized pulls/pushes và khả năng lộ thông tin.

### 26.4. Bảng phân vai

| Vai | Nhiệm vụ |
|---|---|
| App owner | Sửa Dockerfile/code, kiểm tra secret usage và regression tests |
| Security/IR | Triage secret, quyền truy cập, incident severity và evidence |
| PKI/signing owner | Xác minh signer identity, chỉ rotate signing key nếu có dấu hiệu key compromise |
| Registry owner | Kiểm tra pull/push/mirror/retention, quarantine theo policy |
| Platform/Kubernetes | Triển khai digest mới, kiểm tra imageIDs/caches/workloads |
| Risk owner | Phê duyệt hành động và các ngoại lệ có hạn nếu cần |

Chữ ký của A có thể **vẫn đúng về mặt mật mã**, ngay cả sau khi A bị quarantine. Tình trạng “artifact nguy hiểm” và “signature không đúng” là hai chuyện khác nhau.

### 26.5. Câu hỏi phản biện

- Có nên xóa signature trên A để khiến scanner không tìm ra nữa? **Không**; bảo toàn evidence theo incident policy.
- Có nên chỉ dùng `docker rmi` trên một node và kết luận đã xóa secret? **Không**; xét registry blobs/mirrors/caches.
- Nếu không có dấu hiệu signing key bị lộ, có cần rotate key chỉ vì image chứa secret không? **Không tự động**; cần đánh giá độc lập nguy cơ liên quan.
- Sau khi rebuild B và ký hợp lệ, điều gì chứng minh B **thực sự an toàn hơn**? **Scanning/evidence/changes + runtime verification**, không phải chữ ký đơn thuần.

## 27. Policy as code — chỉ xác minh chữ ký là một điều kiện

### 27.1. Policy mẫu mô tả các lớp

~~~yaml
# PSEUDO-POLICY: chỉ mô hình học thuật, KHÔNG phải schema để apply
# vào OPA/Gatekeeper/Kyverno/Sigstore policy-controller.
image_admission_policy:
  identity:
    require_immutable_digest: true
    trust_publisher_from_central_policy: true
    verify_signature_for_exact_subject: true
    require_expected_signer_identity: true
    verify_attestation_issuer_and_subject: true
  supply_chain:
    require_provenance: true
    require_approved_builder_and_source: true
    require_sbom_for_each_published_platform: true
    require_os_and_application_vulnerability_scan: true
    require_secret_scan_including_layer_history: true
    require_content_and_config_quality_gate: true
  image_config:
    require_nonroot_default_or_approved_runtime_override: true
    review_entrypoint_and_runtime_downloads: true
    reject_confirmed_secrets_in_config_and_layers: true
    review_unmanaged_executables: true
  workload:
    reject_privileged_containers: true
    require_no_privilege_escalation: true
    drop_unneeded_capabilities: true
    require_seccomp_profile: true
    disallow_unapproved_hostpath_and_host_network: true
    enforce_secret_rbac_and_network_policies: true
  lifecycle:
    promote_and_deploy_exact_approved_digest: true
    evaluate_all_container_and_init_images: true
    recheck_on_new_advisories_and_signing_key_revocation: true
    monitor_runtime_imageid_and_policy_drift: true
    exception_requires_owner_approval_and_expiry: true
~~~

Các trường trên **không tồn tại mặc định** trong Kubernetes. Tổ chức phải triển khai thành các chính sách của công cụ tương ứng, có backend evidence store và tests kiểm chứng hiệu lực. Đừng thêm những key này vào PodSpec rồi cho rằng Kubernetes sẽ tự chặn.

### 27.2. Quy tắc phân biệt ba kết quả

~~~text
Signature verification: PASS / FAIL / UNKNOWN
Content/security gates: PASS / FAIL / INSUFFICIENT_COVERAGE
Workload admission: PASS / FAIL / NOT_EVALUATED
~~~

Chỉ cho phép promotion/deployment khi **các điều kiện bắt buộc đều đạt** hoặc có ngoại lệ đã duyệt, có hạn và đúng scope theo chính sách. `UNKNOWN` không được tự chuyển thành `PASS` vì service signature verification bị lỗi mạng.

### 27.3. Ký build khác phê duyệt release

Một tổ chức có thể ký mọi artifact của CI build để tăng traceability. Nếu vậy nên dùng thêm release attestation riêng chứng minh image digest đó đã đạt:

- SBOM coverage theo platform.
- OS/application vulnerability checks theo nguồn advisories.
- Secret scanning và Dockerfile/config audit.
- Publisher/build identity và provenance trust.
- Test results, change approval và deployment safeguards.

Signature của một *build candidate* không tự trở thành *production release approval*.

### 27.4. Không tin evidence do chính image tự khai

Một label:

~~~dockerfile
LABEL security.scan="passed"
LABEL security.signed="true"
~~~

là chuỗi metadata có thể được người build đặt tùy ý. Nó có thể được ký cùng image nhưng **không có nghĩa một scanner độc lập đã chạy hoặc policy đã duyệt**. Cần evidence từ verifier/scanner/CI có danh tính đáng tin, subject binding và audit.

## 28. Xác minh signature, cấu hình, SBOM và runtime theo cùng digest

### 28.1. Quy trình từng bước

~~~mermaid
flowchart TD
  R["Requested image reference"] --> D["Resolve approved immutable digest/platform"]
  D --> S{"Signature + signer identity + subject pass?"}
  S -->|"No/Unknown"| STOP["BLOCK + investigate trust/evidence"]
  S -->|"Yes"| P["Verify builder provenance & release approval"]
  P --> INV["Inspect image config, layers, SBOM and content"]
  INV --> V["Vulnerability, secret, malware/config policy"]
  V --> G{"Required gates pass?"}
  G -->|"No/Unknown"| HOLD["Quarantine, remediate or reviewed exception"]
  G -->|"Yes"| K["Validate Kubernetes Pod security + admission"]
  K --> RUN["Deploy verified digest and check Pod imageIDs"]
  RUN --> MON["Monitor new CVEs, drift, key revocation and incidents"]
~~~

### 28.2. Bộ bằng chứng tối thiểu

| Evidence | Nội dung phải có | Lý do |
|---|---|---|
| Target reference | Registry repository, index/manifest digest, platform | Chống xác minh nhầm image |
| Signature verification | Key/identity/issuer, verify result, signature subject | Chứng minh signer phù hợp |
| Provenance | Source commit, builder/workflow identity, output digest | Đánh giá trust của quá trình build |
| SBOM | SPDX/CycloneDX, packages, generator/version, subject | Inventory dependencies |
| Vulnerability scan | OS/app packages, DB time, fixed versions, triage | Xử lý CVE đúng artifact |
| Secret scan | Scope merged rootfs và historical layers nếu có | Tránh phát hành credential/token trong image |
| Configuration scan | Image User/Env/Entrypoint/labels; Dockerfile policies | Phát hiện unsafe defaults |
| PodSpec policy | Privileged/capabilities/seccomp/hostPath/network/ServiceAccount | Bảo vệ quyền runtime |
| Runtime proof | Cluster/namespace/container imageIDs và rollout status | Xác minh đúng digest đang chạy |
| Incident/audit | Approvals, exceptions, revocations, timestamp | Truy vết quyết định |

Không lưu raw secrets dưới dạng evidence. Khi scanner báo secret, cung cấp loại detector, path, layer/digest, fingerprint đã che và ticket/secret-owner; không sao chép giá trị token vào báo cáo.

### 28.3. Lệnh kiểm tra OCI index/platform (mẫu)

~~~bash
# Chỉ với registry/image được phép truy cập; IMAGE_REF phải được thay.
docker buildx imagetools inspect IMAGE_REF
~~~

Lệnh giúp quan sát manifests/platforms, **không xác minh signature** và không quét CVE. Nếu cần scan child manifest, sử dụng digest chính xác của platform và scanner hỗ trợ.

### 28.4. Read-only Kubernetes runtime correlation

~~~bash
# Chỉ namespace/label được cấp quyền đọc.
kubectl -n training get pods -l app=demo -o wide

kubectl -n training get pods -l app=demo \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'

kubectl -n training get pods -l app=demo \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.initContainerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
~~~

`imageID` có thể là loại digest khác image index; cần phân giải mapping thay vì so chuỗi một cách máy móc. Một container image được verify không thay thế các yêu cầu của **sidecar/init containers** nằm trong cùng Pod.

### 28.5. Verification theo thời gian

Một image được ký có thể tiếp tục hợp lệ trong nhiều tháng, trong khi CVE mới được công bố hoặc signing key bị thu hồi. Cần tách:

~~~text
Signature status at time T
Risk assessment at time T
Current policy/risk decision at time T+n
Runtime workload state at time T+n
~~~

**Signature PASS hôm qua không phải security approval vô hạn.**

## 29. Khắc phục khi image đã ký nhưng không đạt bảo mật

### 29.1. Không “ký lại cho sạch”

Nếu image chứa CVE, secret hay bad configuration, chạy lại `cosign sign` **không vá lỗi**. Phải sửa nguyên nhân:

1. Triage finding và xác minh đúng digest/platform.
2. Xác định nguồn: Dockerfile, base image, dependency, build script, registry or runtime PodSpec.
3. Khắc phục tại tầng đúng: package/base update, code change, secret removal, entrypoint review, Pod policy change.
4. Nếu có secret thật, revoke/rotate từ secret manager; không chỉ xóa một file trong final rootfs.
5. Build image **mới** từ inputs đáng tin, nhận manifest/index digest mới.
6. Sinh/reconcile SBOM; scan OS/app CVE, secrets, config/layers; chạy regression tests.
7. Sign/attest đúng digest mới bằng authorized release workflow.
8. Promote/deploy đúng digest; kiểm tra actual Pod imageIDs.
9. Quarantine/retire/retain old artifact theo incident/evidence/rollback policy.

### 29.2. Khi chỉ PodSpec nguy hiểm

Nếu image content đáp ứng baseline nhưng Deployment chạy `privileged: true` và mount hostPath ngoài chính sách, có thể cần sửa **deployment configuration** mà không nhất thiết rebuild image. Để đóng finding:

- Có GitOps/manifest change được review.
- Admission policy pass với runtime securityContext/host privileges.
- Pods mới chạy đúng cấu hình; actual old Pods đã được thay hoặc xử lý theo policy.
- Không có dấu hiệu đã bỏ qua quyền từ admission exemption.

Image signature không thay đổi vì image bytes không đổi. Đây là ví dụ vì sao một scan/image signature riêng không đủ kết luận workload an toàn.

### 29.3. Khi root default trong image

Image có `User=""` hoặc `User="0"` có thể được policy runtime override sang non-root nếu ứng dụng tương thích; tuy nhiên tổ chức có thể yêu cầu sửa cả **image default** để tránh deployments thiếu `securityContext`. Khi đó App team phải sửa Dockerfile và rebuild; dùng admission để bảo đảm hiệu lực cho production.

### 29.4. Khi static binary không có SBOM đầy đủ

Phải ghi `INSUFFICIENT_COVERAGE` và bổ sung nguồn evidence từ build materials, language module SBOM, binary build info hoặc tool phù hợp. Không chuyển `signature valid` thành `all dependencies scanned`.

## 30. Runbook khi signing identity hoặc release workflow bị compromise

### 30.1. Dấu hiệu

- Artifact mới có chữ ký đúng key nhưng source commit/workflow không nằm trong release process.
- Registry tags được thay trong thời gian không có release approved.
- KMS/signing service có audit calls bất thường.
- Pipeline từ untrusted pull request nhận được signing secret/quyền `id-token` hoặc quyền push production.
- Image đã ký chứa binary không thuộc build inputs hoặc có dấu hiệu exfiltration.
- Transparency log/attestation ghi identity/source không đúng allowlist.

Không tự khẳng định key bị lộ chỉ từ một CVE; cần phân tích nguồn evidence.

### 30.2. Chuỗi hành động

| Bước | Hành động | Bằng chứng cần giữ |
|---|---|---|
| 1 | Xác định affected digests, signer identity, timestamps và workloads | Manifest/index digests, signature/attestation records |
| 2 | Tạm chặn promotion từ identity nghi vấn theo approval | Policy changes, owners, impact |
| 3 | Bảo toàn CI/registry/audit logs, không công khai secrets | Tamper-evident timeline |
| 4 | Thu hồi/rotate key hoặc credential nếu có căn cứ compromise | KMS/identity audit, new trust policy |
| 5 | Kiểm tra source, builder, dependencies và artifact contents | Provenance, SBOM, binary findings |
| 6 | Rebuild từ clean trusted inputs, scan đầy đủ và ký bằng identity mới/đã xác minh | New digest and release attestations |
| 7 | Deploy lại workloads, xác minh imageIDs/sidecars/init containers | Cluster inventory, rollout evidence |
| 8 | Kiểm tra registry mirrors/caches và retention của old digests | Cleanup/quarantine record |
| 9 | Rà soát CI permissions/branch protection/signing policy | Preventive change/tests |

**Một chữ ký cũ vẫn verify toán học sau khi private key bị đánh cắp** nếu verifier còn tin khóa ấy. Vì vậy phản ứng không thể chỉ “verify lại bằng cùng public key”.

### 30.3. Xử lý ngoại lệ có hạn

Nếu vẫn buộc chạy một signed-but-vulnerable image vì chưa có patch, phải có:

~~~text
finding and image digest/platform
source and affected package/config
runtime exposure and threat model
temporary compensating controls
owner + authorized risk approver
review date + hard expiry
remediation/migration plan
monitoring and re-evaluation triggers
~~~

Đây là **risk acceptance**, không phải xác nhận đã vá. Một ngoại lệ chỉ cho image A không tự chuyển sang image B hoặc mọi platform khác.

## 31. Những ngộ nhận cần loại bỏ

| Ngộ nhận | Thực tế |
|---|---|
| “Chữ ký hợp lệ nghĩa image không có malware.” | Malware vẫn có thể được signer hợp lệ ký nếu build/review bị compromise. |
| “Cosign verify pass nghĩa không còn CVE.” | Cosign verify không tự quét OS/app dependencies. |
| “Có chữ ký thì không cần chạy non-root.” | Image User/Pod runtime rights là vấn đề khác. |
| “Pod privileged vẫn an toàn vì image đã ký.” | Image signature không ràng buộc PodSpec. |
| “Một image đã ký không thể có secret.” | Secret có thể trong ENV, history, layers hoặc files. |
| “Đã xóa secret bằng RUN rm thì không còn ở image.” | Blob layer cũ có thể giữ bytes. |
| “Một chữ ký cho index nghĩa arm64 đã quét đầy đủ.” | Phải kiểm tra platform-specific SBOM/CVE/config coverage. |
| “Image tag stable có chữ ký nên luôn an toàn.” | Tag mutable; phải verify đúng digest đang chạy. |
| “Image ID local luôn giống registry manifest digest.” | Config/image ID và manifest/index digests có thể khác object. |
| “Bất kỳ public key nào xác minh được cũng chấp nhận.” | Chỉ dùng trusted identities/keys được duyệt độc lập. |
| “Keyless signing có nghĩa mọi OIDC identity đều được phép.” | Phải pin issuer, certificate identity, workflow/repository scope. |
| “Provenance đã ký có nghĩa builder không thể bị compromise.” | Builder trust và materials vẫn cần đánh giá. |
| “Signed SBOM luôn liệt kê mọi library.” | Generator có scope/coverage gaps, especially static/bundled. |
| “Signed VEX automatically closes CVE.” | Cần issuer, justification, subject và review. |
| “Digest pinning thay được registry HTTPS.” | Digest không bảo vệ token/metadata trên mạng. |
| “Registry TLS bảo đảm publisher image.” | TLS server identity khác signer/publisher identity. |
| “Label security.passed=true là evidence đáng tin.” | Metadata do builder tự đặt, không thay scanner/attestation. |
| “Đã merge PR fix thì mọi workload đã vá.” | Cần build new digest, scan, deploy và verify imageIDs. |
| “Admission verify image sẽ tự quản lý existing Pods.” | Admission không tự reconcile tất cả workloads khi CVE/key status đổi. |
| “Không có finding tức image an toàn hoàn toàn.” | Còn unknown dependencies, coverage limits và zero-days. |
| “Ký lại image đang có CVE là remediation.” | Ký không sửa vulnerable bytes. |
| “Một CI pipeline có quyền ký nên mọi release đều được duyệt.” | Signing authority và release promotion approval có thể cần tách. |

## 32. Bộ tình huống thực hành quyết định PASS/REVIEW/BLOCK

### Tình huống 1 — Signature đúng nhưng user root

Cosign verify pass; Docker image config `User=""` và workload không khai `runAsNonRoot`.

**Kết luận:** không đạt non-root policy; cần Dockerfile/Pod config review và tests. Không tự suy image chứa mã độc.

### Tình huống 2 — Package OS có CVE đã có bản vá

Image ký bởi release bot nhưng chứa package distro có fixed version được vendor công bố.

**Kết luận:** cập nhật base/package, rebuild, scan và sign **new digest**; không suppress chỉ vì signature đúng.

### Tình huống 3 — CI ký mọi build từ feature branch

Một untrusted PR có thể kích hoạt CI build/sign trong release account.

**Kết luận:** signing identity chưa có đủ release trust. Hạn quyền `id-token`/push, branch protection, approvals và tách build signatures khỏi production release attestations.

### Tình huống 4 — Image signature key không thuộc allowlist

Chữ ký hợp lệ theo khóa do người đẩy image cung cấp, nhưng khóa không được phê duyệt.

**Kết luận:** cryptographically valid nhưng signer unauthorized → **BLOCK** theo policy.

### Tình huống 5 — OCI index signed nhưng chỉ amd64 scan

Release cả amd64/arm64, chỉ có OS/app scan amd64.

**Kết luận:** không có evidence để PASS toàn bộ platform; bổ sung kiểm tra arm64 hoặc chính sách hạn deployment rõ ràng.

### Tình huống 6 — Signed SBOM không thấy Go static binary dependency

SBOM chứa vài OS packages nhưng image `scratch` có static Go executable.

**Kết luận:** coverage gap, cần binary/module build info/source SBOM/provenance; không coi “zero findings” là an toàn.

### Tình huống 7 — Secret tồn tại trong image layer đã ký

Token thật đã bị xóa ở một lớp mới nhưng scanner tìm thấy blob cũ.

**Kết luận:** revoke/rotate nếu có khả năng lộ, rebuild sạch, kiểm tra registry/mirrors/caches; chữ ký không bảo vệ confidentiality.

### Tình huống 8 — Pod privileged chạy cùng signed image

Same digest/signature ở staging và production; production đặt `privileged: true`.

**Kết luận:** admission/PodSpec security review riêng. Chữ ký image không xác minh privileged flag.

### Tình huống 9 — Signed image tải mã lúc startup

`ENTRYPOINT` chạy script tải code không pin digest từ Internet.

**Kết luận:** runtime behavior không bị ràng buộc bởi image bytes sau startup; cần ngăn runtime downloads hoặc kiểm tra nguồn/digest, giới hạn network egress và giám sát.

### Tình huống 10 — Signer identity đúng nhưng builder bị chiếm

CI signing workflow hợp lệ, nhưng builder cache hoặc dependency mirror bị compromise.

**Kết luận:** phải điều tra build provenance/materials, reconcile image contents và rebuild từ trusted inputs; signature không chứng minh build sạch.

### Tình huống 11 — Registry tag được đổi sau verify

CI kiểm tra signature cho digest A, CD triển khai mutable tag đã trỏ tới B.

**Kết luận:** TOCTOU; deploy/promotion đúng immutable digest được xác minh.

### Tình huống 12 — Cùng chữ ký, scanner DB phát hiện CVE mới

Image digest không đổi, signed signature vẫn hợp lệ; scanner mới phát hiện High CVE.

**Kết luận:** vulnerability re-triage theo threat model/SLA, patch/rebuild khi cần. Signature validity và current risk status là hai chiều khác.

### Tình huống 13 — VEX not affected có subject khác

VEX có chữ ký của vendor nhưng áp cho sản phẩm/digest/config khác.

**Kết luận:** không suppress; xác minh subject, justification, issuer và điều kiện áp dụng.

### Tình huống 14 — Release pipeline chỉ kiểm tra một container

Application image ký đúng, nhưng Pod còn init container và sidecar ngoài policy.

**Kết luận:** kiểm tra mọi imageIDs và signature/scan coverage theo policy cho toàn workload.

### Tình huống 15 — Signed image có label `security.pass=true`

Builder tự thêm label vào image.

**Kết luận:** label không phải independently verified security evidence; cần kết quả từ kiểm soát độc lập và ký đúng subject.

### Tình huống 16 — Scanner không chạy do outage

Signature verification pass, vulnerability scanner/service không phản hồi.

**Kết luận:** `SCAN_UNKNOWN`, không tự `SCAN_PASS`. Áp fail-safe release policy, retry hoặc emergency exception có thẩm quyền/audit, không âm thầm bypass.

### Câu hỏi ôn tập

1. **Chữ ký có vá CVE không?** Không.
2. **Signature có che secret trong layers không?** Không.
3. **Chữ ký image có xác minh `privileged` trong PodSpec không?** Không.
4. **Một public key bất kỳ có phải trust anchor?** Không.
5. **Ký index có tự chứng minh scanner chạy mọi architecture không?** Không.
6. **Signed SBOM có thể thiếu package không?** Có.
7. **Build provenance có thể sai/thiếu dù đã ký không?** Có, nếu builder/issuer/scope không đáng tin hoặc dữ liệu không đầy đủ.
8. **Khi image đã ký chứa secret thật, có cần rotate token không?** Có nếu có khả năng lộ, theo runbook.
9. **Sau khi deploy by digest, có còn cần runtime checks không?** Có.
10. **Registry HTTPS và image signing có thay thế nhau không?** Không.
11. **Một image được ký hợp lệ có thể bị chặn bởi Pod Security Admission không?** Có.
12. **Blob signature có tự là OCI image signature không?** Không.

## 33. Checklist thực tế trước khi cho image đã ký chạy production

### A. Đúng artifact và đúng trust authority

- [ ] Registry/repository và image reference được xác định rõ.
- [ ] Image được chọn bằng **immutable manifest/index digest** khi promotion/deployment.
- [ ] Phân biệt index, child manifest, config ID và layer digests.
- [ ] Chữ ký được xác minh với đúng **subject digest** và artifact type.
- [ ] Public key/certificate/issuer không lấy mù quáng từ nguồn do chính image đề xuất.
- [ ] Signer identity thuộc allowlist đúng service/repository/workflow/environment.
- [ ] Với keyless, kiểm tra issuer và certificate identity, không chỉ thông báo “verified”.
- [ ] Có cách xử lý key revocation, identity compromise và trust root rotation.
- [ ] Chữ ký candidate build và approval release được phân biệt theo policy.
- [ ] Registry HTTPS xác minh CA/SAN và auth token được hạn quyền.

### B. Cấu hình image

- [ ] Xem `Config.User`; có non-root default hoặc override runtime hợp lệ.
- [ ] Review `Entrypoint`/`Cmd` và các script download/exec ở startup.
- [ ] Kiểm tra `Config.Env`/labels/history có secret hoặc cấu hình yếu, bằng cách **không phát tán giá trị nhạy cảm**.
- [ ] Đã xem image history và layer-aware secret findings nếu policy yêu cầu.
- [ ] Kiểm tra executable/binaries không được package manager quản lý.
- [ ] Không sử dụng base image EOL hoặc tags động thiếu kiểm soát mà không có đánh giá.
- [ ] Image metadata không bị hiểu nhầm là bằng chứng approval độc lập.
- [ ] Có tests chứng minh non-root/read-only rootfs vẫn tương thích ứng dụng.

### C. Thành phần và lỗ hổng

- [ ] Có SBOM từ đúng final image digest/platform, không chỉ source repository.
- [ ] Có đối chiếu SBOM với package DB và language installed dependencies theo khả năng.
- [ ] Có OS package scan dùng distro/vendor advisories và full version/revision.
- [ ] Có app dependency scan, including direct/transitive/bundled code khi khả thi.
- [ ] Có file/binary/secret scans với coverage được ghi rõ.
- [ ] Scanner version, vulnerability DB timestamp và warning/catalo­ger exclusions được lưu.
- [ ] Không biến “zero findings” hoặc “unknown coverage” thành “safe”.
- [ ] Khi CVE mới xuất hiện, có quy trình tái đánh giá các digests đang chạy.
- [ ] Có owner/SLA và ngoại lệ có thời hạn cho risk chưa sửa.

### D. Multi-platform và artifact đính kèm

- [ ] OCI index và các child manifests được liệt kê.
- [ ] Mỗi platform được phát hành có SBOM/scan/config evidence phù hợp.
- [ ] Phân biệt signature của index với yêu cầu ký child manifest riêng.
- [ ] Signed SBOM/provenance/VEX đã xác minh issuer, subject và completeness/applicability.
- [ ] CI build/test/scan/sign/promote trỏ **cùng digest** hoặc có verified mapping.
- [ ] Không lấy kết quả `amd64` để tự tuyên bố `arm64` đã đạt.
- [ ] Không tin một attestation tự khai `pass=true` từ nguồn chưa được phê duyệt.

### E. Kubernetes/runtime

- [ ] Pod không có `privileged: true` nếu không được policy phê duyệt.
- [ ] `allowPrivilegeEscalation: false` và drop capabilities theo workload.
- [ ] Non-root UID/GID, filesystem permissions và seccomp/LSM được áp phù hợp.
- [ ] `hostPath`/`hostPID`/`hostNetwork` và device mounts được kiểm soát.
- [ ] `ServiceAccount`/RBAC, secrets và network egress chỉ được cấp quyền cần thiết.
- [ ] Resource limits/probes, node security và runtime monitoring được xem xét.
- [ ] Admission áp **cả signature/artifact policy và PodSpec security policy**.
- [ ] Mọi application, init và sidecar images đều thuộc inventory.
- [ ] Actual Pod imageIDs được đối chiếu với verified digest sau rollout.
- [ ] Existing running workloads được giám sát khi policy/CVE/key status đổi.

### F. Audit và ứng phó

- [ ] Lưu signer identity, subject digest, provenance, scan/approval/exception references.
- [ ] Có registry push/pull audit và signing service logs được bảo vệ.
- [ ] Có runbook secret exposure trong OCI layers và rotation credential.
- [ ] Có runbook signing-key compromise và cách quarantine artifact.
- [ ] Không đưa raw tokens/private keys/secret values vào report/CI logs.
- [ ] Có rollback plan nhưng không mặc định dùng old vulnerable digest.
- [ ] Có kiểm soát registry caches/mirrors/old image retention theo incident policy.
- [ ] Bằng chứng đủ để kết luận phạm vi đã xử lý, không chỉ chữ ký hợp lệ.

## 34. Rubric đánh giá bài thực hành

| Tiêu chí | Đạt khi | Chưa đạt khi |
|---|---|---|
| Phân biệt chữ ký và nội dung | Nói đúng integrity/identity vs safety | Viết “ký hợp lệ thì không có CVE” |
| Image digest | Phân biệt tag, index/manifest/config digests | Dùng image ID local làm registry digest vô căn cứ |
| Trust model | Ghi trusted signer, issuer/identity và subject | Nhận public key tùy ý từ image |
| Metadata review | Kiểm tra `User`, `Env`, startup behavior | Chỉ nhìn sign result |
| Secret risk | Nêu historical layers và rotation khi lộ thật | Cho rằng `RUN rm` xóa blob cũ |
| Vulnerability management | Dùng SBOM, OS/app scans, vendor advisories và DB freshness | Ký lại để “vá CVE” |
| Multi-platform | Kiểm tra child manifests/scans | Dùng scan amd64 thay arm64 |
| Runtime security | Xem PodSpec/capabilities/privileged/seccomp | Coi image signature bao phủ PodSpec |
| Labs A/B | Phân biệt ký blob JSON và ký OCI image | Tuyên bố image đã ký khi chỉ sign blob |
| Labs C/D/E | Chứng minh signed-but-unsafe bằng dữ liệu mô phỏng/an toàn | Deploy Pod privileged thật để thử |
| Incident | Có triage/quarantine/rebuild/rotate/verify imageIDs | Chỉ xóa signature hay tag |
| Evidence | PASS/FAIL/UNKNOWN cùng giới hạn coverage | Tự gán booleans do developer nhập là trusted evidence |

### 34.1. Sản phẩm nộp mẫu

Một báo cáo đạt nên có:

1. **Phần A — Artifact identity:** source commit, image reference, loại digest, platform và signer trust.
2. **Phần B — Chữ ký:** verify output hoặc mô tả mô phỏng chính xác, giới hạn tính xác thực.
3. **Phần C — Nội dung:** image config review, SBOM/CVE/secret/config coverage và các phát hiện.
4. **Phần D — Deployment:** Pod runtime controls, imageIDs và các đối tượng init/sidecars.
5. **Phần E — Quyết định:** allow/block/review, căn cứ kỹ thuật, owner, deadline và remediation plan.
6. **Phần F — Bảo toàn evidence:** chỉ dùng markers giả, không bao gồm private key/token thật.

Không bắt buộc có registry production hoặc Kubernetes cluster thật để đạt bài. Với lab mô phỏng, phải ghi rõ **chưa chạy kiểm chứng production**; không tự đánh dấu `PASS` cho một hệ thống chưa được truy cập/kiểm tra.

### 34.2. Dọn dữ liệu và image lab

~~~bash
# Chỉ xóa image lab chính bạn đã build.
docker image rm local/image-verification-010:root-lab

# Kiểm tra directory trước khi xóa. Không chạy nếu LAB_DIR trống/sai
# hoặc directory chứa dữ liệu ngoài lab.
printf 'LAB_DIR=%s\n' "$LAB_DIR"
ls -la "$LAB_DIR"
~~~

Nếu và **chỉ nếu** bạn đã xác minh `LAB_DIR` chính là thư mục tạm riêng tạo bởi `mktemp`, có thể dọn đúng các file của bài:

~~~bash
rm -f -- "$LAB_DIR/Dockerfile" "$LAB_DIR/.dockerignore"
rm -f -- "$LAB_DIR/unsafe-image-report.json"
rm -f -- "$LAB_DIR/changed-image-report.json"
rm -f -- "$LAB_DIR/cosign.key" "$LAB_DIR/cosign.pub" "$LAB_DIR/config.sig"
rmdir -- "$LAB_DIR"
~~~

Không chạy `rm -rf "$LAB_DIR"` với biến không kiểm soát, không chạy `docker system prune` trên máy chung. Xóa thông thường không bảo đảm cryptographic erasure trên SSD/snapshot; **khóa lab không được dùng làm signing key thật và không nên lưu ở nơi backup/sync chia sẻ**.

## 35. Tài liệu tham khảo

Các công cụ và cú pháp CLI có thể thay đổi theo phiên bản. Trước khi triển khai trong CI/production, kiểm tra tài liệu chính thức tương ứng với **bản đang sử dụng**, identity trust model và các chính sách nội bộ:

1. [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifest, index, config, layer digests và whiteouts.
2. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — cách registry phân phối artifacts và API.
3. [OCI Reference Types / Image Index](https://github.com/opencontainers/image-spec/blob/main/image-index.md) — cấu trúc image index cho multi-platform.
4. [Sigstore — Cosign documentation](https://docs.sigstore.dev/cosign/) — image signing, verification, identity và bundle/trust configuration.
5. [Sigstore — Overview](https://docs.sigstore.dev/) — keyless certificates và transparency log trong trust ecosystem.
6. [Sigstore policy-controller](https://github.com/sigstore/policy-controller) — một hướng triển khai policy đánh giá chữ ký/attestations, cần đọc khả năng/version.
7. [SLSA Specification](https://slsa.dev/spec/) — build provenance và nguồn tin cậy của build process.
8. [Docker — Image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — đọc image config.
9. [Docker — Image history](https://docs.docker.com/reference/cli/docker/image/history/) — build history, không thay file inventory.
10. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — tách builder và runtime.
11. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/) — dùng BuildKit secret mounts thay vì bake secrets vào image.
12. [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/) — SBOM/provenance gắn build outputs.
13. [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/) — base hygiene, cache và security tradeoffs.
14. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — tags/digests, image pulls và deploy behavior.
15. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Privileged, Baseline và Restricted.
16. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — thực thi mức Pod Security theo namespace.
17. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — runAsNonRoot, capabilities, seccomp và privilege escalation.
18. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — cơ chế đánh giá API requests và giới hạn của admission.
19. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — network isolation bổ sung.
20. [SPDX Specifications](https://spdx.dev/specifications/) — SBOM package identifiers và relationships.
21. [CycloneDX Specification](https://cyclonedx.org/specification/) — BOM components, dependencies và vulnerability-related metadata.
22. [Anchore Syft](https://github.com/anchore/syft) — tạo SBOM cho OCI images và software packages.
23. [Anchore Grype](https://github.com/anchore/grype) — đối chiếu OS/app components với vulnerability intelligence.
24. [Trivy documentation](https://trivy.dev/latest/docs/) — image vulnerability, secret, misconfiguration scanning, cần kiểm tra từng scanner capability.
25. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — Docker hardening và các rủi ro runtime.
26. [OWASP — Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Kubernetes workload controls.
27. [NIST NVD](https://nvd.nist.gov/) — CVE/advisory metadata, không thay vendor/distro security tracker.
28. [CISA — SBOM resources](https://www.cisa.gov/sbom) — inventory và software supply-chain transparency.

## 36. Tổng kết: chữ ký xác nhận nguồn và bytes, không cấp giấy chứng nhận an toàn

Một chữ ký image hợp lệ là **kiểm soát quan trọng** để phát hiện artifact không đúng subject hoặc không do publisher được tin cậy xác nhận. Tuy nhiên, dù ký bằng Cosign, keyless identity hay hệ thống ký khác, chữ ký **không tự thay đổi image** và **không tự đánh giá các quyền runtime được cấp cho container**.

Những nguy cơ trọng tâm vẫn có thể tồn tại trong một image đã ký:

- **Cấu hình image sai:** mặc định root, secrets trong `ENV`/history, startup script tải code hoặc trust flags yếu.
- **Nội dung nguy hiểm:** OS/app CVEs, vendored/static binaries thiếu inventory, malware từ dependency chain, secrets trong historical layers.
- **Quy trình build yếu:** builder bị chiếm, key/identity bị lộ, ký tự động output chưa qua security gates.
- **Sai subject:** kiểm tag thay vì digest, ký index nhưng không quét mỗi platform, signed SBOM hoặc VEX không đúng image thực chạy.
- **Runtime vượt quyền:** Pod `privileged`, hostPath, capabilities, ServiceAccount/RBAC quá rộng hoặc network policy sai — tất cả có thể tồn tại dù image signature không đổi.

Để phát hành đáng tin cậy cần **một chuỗi bằng chứng ràng buộc cùng digest**: signer identity đáng tin → provenance từ builder được duyệt → SBOM và scan OS/app/secrets/config → chính sách Pod/Kubernetes → triển khai theo digest → xác minh imageIDs và giám sát liên tục. Khi một điều kiện thất bại, **sửa root cause**, rebuild/scan/sign digest mới hoặc dùng quy trình chấp nhận rủi ro có hạn đúng thẩm quyền.

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi quan trọng không chỉ là **“Image này có chữ ký hợp lệ không?”** mà còn là **“Ai đã ký đúng artifact nào, nội dung và cấu hình của artifact đó có nguy hiểm không, pipeline đã kiểm tra gì, và Kubernetes đang thực sự chạy nó với những quyền nào?”**





