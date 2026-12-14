# Lưu bằng chứng, tái hiện kết quả và kiểm thử hồi quy

Một pipeline báo **PASS** hôm nay không đủ chứng minh image đang chạy trong Kubernetes đã được kiểm chứng, và một ảnh chụp màn hình báo **DENY** hôm qua không đủ để người kiểm toán tái hiện lý do từ chối. Khi Docker image bị thay tag, cơ sở dữ liệu CVE được cập nhật, Kubernetes admission policy thay phiên bản hoặc Falco chuyển cách thu thập sự kiện, cùng một thao tác có thể sinh kết quả khác. Bảo mật có thể được **kiểm chứng và giải thích lại** chỉ khi tổ chức chuẩn bị bằng chứng đúng nguồn, ghi điều kiện thử, có oracle đánh giá và kiểm thử hồi quy sau mỗi thay đổi.

Bài thuộc chương **Kiểm chứng bảo mật** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Toàn bộ quá trình build, phân phối và chạy container — thiết kế image, quét lỗ hổng, SBOM, registry, giới hạn đặc quyền Linux, secrets, Pod Security/Kubernetes, giám sát runtime và ứng phó sự cố — đều cần cùng một nguyên tắc: **khẳng định nào cũng phải có phạm vi, chứng cứ và điều kiện có thể kiểm tra lại**.

> **Phân biệt:** **Integrity** = những byte được lưu chưa bị sửa từ lúc tính hash; **provenance** = ai/công cụ/nguồn nào tạo ra chúng với quy trình tin cậy; **reproducibility** = người được cấp phép có thể lặp phép kiểm trong điều kiện xác định và nhận kết luận tương đương; **regression** = sau thay đổi, kiểm thử vẫn chặn hành vi bị cấm và cho phép hành vi hợp lệ. Không khái niệm nào tự thay được ba khái niệm còn lại.

## Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt evidence thô, bằng chứng đã giảm nhạy cảm, test report, attestation, provenance, SBOM và policy decision log.
2. Tạo **evidence manifest** ràng buộc artifact digest, commit/build ID, scanner/DB/rule version, Kubernetes context và thời gian UTC với một phép kiểm cụ thể.
3. Tính/kiểm tra **SHA-256** và giải thích vì sao hash không xác minh nguồn, chữ ký, tính đúng của scanner hoặc absence of vulnerabilities.
4. Xây dựng nơi lưu bằng chứng hạn chế quyền, có retention, integrity, audit trail, cách che Secret/PII và chain of custody.
5. Tái hiện một phép kiểm theo **fixture + inputs + toolchain + policy + environment + expected verdict**, phân biệt tái hiện đúng byte với tái hiện quyết định.
6. Thiết kế test dương/âm cho CI image gate, Kubernetes Pod Security admission, least privilege, registry trust và runtime detection.
7. Viết bộ **regression tests** để chứng minh bản vá hoặc thay đổi policy không mở lại bypass; tránh false PASS do test không chạy hoặc checker unavailable.
8. Hoàn thành ba lab an toàn: lưu/checksum evidence giả trên máy lab, server-side dry-run admission có kiểm soát, và test matrix offline với expected exit codes.
9. Nộp báo cáo `PASS / FAIL / INCONCLUSIVE / SKIPPED` có ngữ cảnh, artifacts và giới hạn kết luận rõ ràng.

## 1. Kiểm chứng là một claim có giới hạn, không phải dấu tích xanh

Một claim hợp lệ nên đọc được theo mẫu:

> **Tại thời điểm UTC T**, trên **cluster/build environment E**, phép kiểm **K phiên bản V** đã áp dụng **policy P phiên bản R** lên **artifact/digest D** hoặc workload ID W, sử dụng evidence set S, tạo **verdict X**, với điều kiện và giới hạn L.

Ví dụ **chỉ là dữ liệu giả**:

```text
claim_id: VAL-DEMO-2026-015
claim: "Admission rejects a hostPID Pod in namespace lab with PSA Restricted"
time_utc: 2026-12-14T08:20:00Z
cluster: staging-cluster-example
namespace: security-validation-lab
policy: PodSecurity admission / enforce=restricted (configuration captured)
request: synthetic-hostpid-pod.yaml
command: kubectl create --dry-run=server -f synthetic-hostpid-pod.yaml
expected: DENY by PodSecurity
observed: DENY by PodSecurity  # only claim after observing the actual response
evidence: redacted-api-response.txt + SHA256SUMS
limitations: "No production deploy; no proof of all workload policies or running Pods"
```

Không sao chép phần `observed` của mẫu rồi coi là kết quả thực thi. Nếu không có quyền, backend lỗi hoặc không nhận ra source của DENY, phải ghi **INCONCLUSIVE**, không được ghi PASS vì “lệnh trả non-zero”.

### 1.1 Bốn câu hỏi trước khi nhận một kết quả

| Câu hỏi | Phải trả lời | Thiếu thì sao? |
| --- | --- | --- |
| **Đã thử cái gì?** | Test ID, hypothesis, input cụ thể, phạm vi | Không thể so với kết quả khác |
| **Đã thử trên cái gì?** | Image digest, commit, Pod UID, cluster/context, platform | Dễ báo nhầm artifact |
| **Ai/công cụ nào đã thử?** | Runner identity, tool version, policy/DB revision, quyền | Không thể đánh giá tin cậy |
| **Bằng chứng nào cho verdict?** | Raw result, normalized result, exit code, timestamps, hash, storage | Không thể kiểm toán hoặc tái hiện |

### 1.2 Test result và control effectiveness khác nhau

- Một **lệnh chạy thành công** (`exit 0`) chưa chứng minh kiểm soát bảo mật đã hoạt động.
- Một **Pod bị DENY** không đủ chứng minh **Pod Security Admission** đã chặn: có thể do RBAC, quota, image verifier hoặc API timeout.
- Một **scanner không in CVE** chưa chứng minh image không có lỗ hổng; có thể quét sai digest hoặc dùng DB stale.
- Một **Falco rule đã load** chưa chứng minh sensor thấy sự kiện trên đúng node hay alert đến SIEM.
- Một **Deployment Ready** không chứng minh imageID khớp digest đã ký hoặc mọi replica đã được nâng.

Do đó test oracle phải xét **nguyên nhân** (policy/engine/rule ID) và **đối tượng** (digest/Pod UID/node), không chỉ mã thoát.

## 2. Từ evidence source đến audit-ready record

```mermaid
flowchart LR
    A["Source: CI / registry / cluster / sensor"] --> B["Capture có phạm vi & timestamp"]
    B --> R["Raw evidence → vault hạn chế quyền"]
    B --> C["Sanitize + phân loại dữ liệu"]
    C --> D["Redacted working copy"]
    R --> E["Hash + manifest + provenance"]
    D --> E
    E --> F["Review + sign/approval theo chính sách"]
    F --> G["Retention + access audit"]
    G --> H["Reproduce / regression / incident review"]
```

**Raw** nghĩa là dữ liệu từ nguồn ở trạng thái đã thu, chứ không bảo đảm nguồn gốc đúng hoặc không bị thao túng **trước khi thu**. Vì vậy cần bổ sung identity của collector, nguồn log, thời điểm, phiên bản và chain of custody. Nếu raw artifact chứa Secret/PII, chỉ cất ở evidence vault được cấp quyền; bản report thông thường phải sử dụng **bản đã che với ID/hash riêng**.

### 2.1 Phân loại loại bằng chứng

| Loại | Ví dụ | Claim hỗ trợ | Không tự chứng minh |
| --- | --- | --- | --- |
| Source/build provenance | Commit SHA, builder ID, attestation, workflow revision | Artifact được tạo từ quy trình/nguồn được xác minh | Không có lỗi runtime; base image còn support |
| Image identity | OCI index/manifest digest, imageID, platform | Đã kiểm đúng artifact | CVE hoặc khả năng bị khai thác |
| SBOM | SPDX/CycloneDX theo image digest | Components được ghi nhận tại thời điểm tạo | Đầy đủ tuyệt đối; lỗ hổng đã được vá |
| Scanner result | Finding ID, severity, DB update, tool config | Phát hiện theo dữ liệu và chính sách cụ thể | Không còn CVE chưa biết hoặc database luôn đúng |
| Signature verification | Signer identity, trust policy, verification result | Artifact/digest được tin theo root/policy kiểm tra | Publisher còn support hoặc workload an toàn |
| CI gate decision | Rule ID, input digests, exit status, logs | Pipeline đã quyết định theo rule | Admission/runtime thực thi đúng |
| Kubernetes admission | Request, dry-run mode, policy ID, API response | API chấp nhận/từ chối request đã thử | Mọi Pod đang chạy đã tuân thủ |
| Kubernetes state | Pod UID, node, runtime imageIDs, controller refs | Workload đang ở trạng thái được báo | Trạng thái tương lai; không có drift |
| Runtime telemetry | Falco event, node/container, rule revision | Hành vi có match rule trên nguồn được quan sát | Đã exploit, đã exfiltrate, hoặc mọi node được giám sát |
| IAM/network audit | API actor, role, flow/DNS | Xác định một số hoạt động danh tính/mạng | Không có hành vi ngoài phạm vi log |
| Chain of custody | Actor/time/transfer/action/storage | Quá trình lưu/chuyển giao có ghi nhận | Artifact gốc được tạo đúng nếu collector không tin cậy |

### 2.2 Thứ tự tin cậy của evidence

Ưu tiên record từ nguồn có xác thực, retention và khả năng bảo vệ trước sửa; lưu raw evidence ở kho giới hạn quyền trước khi tạo biểu đồ/tóm tắt. Một ảnh screenshot từ trình duyệt có thể hỗ trợ diễn giải, nhưng không nên là nguồn duy nhất khi có **signed attestation, CI execution record, admission audit event hoặc hashed log artifact**.

Trong nhiều hệ thống, **log có thể chứa input do attacker kiểm soát**: command line, HTTP path, filename, container label. Đừng lấy chuỗi `PASS` từ log của ứng dụng làm kết luận gate, và đừng thực thi lệnh được chép từ evidence mà chưa review.

## 3. Nhận diện bất biến: phải lưu đúng artifact, không chỉ tag

### 3.1 OCI image index và child manifest

```text
registry.example.invalid/team/api:prod                  # mutable tag
registry.example.invalid/team/api@sha256:<index-digest> # immutable multi-platform index
registry.example.invalid/team/api@sha256:<child-digest> # immutable platform manifest
```

Trong multi-architecture image, `linux/amd64` và `linux/arm64` có thể sử dụng các manifests khác nhau. Scanner có thể quét một platform trong khi node thực chạy platform khác; `.status.containerStatuses[].imageID` do CRI báo có định dạng không nhất thiết trùng chuỗi requested image index digest. Để chứng minh đúng artifact, lưu **repository, index digest, platform/child digest nếu có, node architecture, runtime imageID và cách ánh xạ**.

Không sử dụng tag `latest` hoặc thời gian build như mã định danh bất biến. Việc đổi tag có thể làm scan/signed evidence trước đó không còn gắn với artifact chạy thực tế.

### 3.2 Bằng chứng theo cả desired và observed

- **Desired:** GitOps manifest/Helm values, Deployment/StatefulSet/DaemonSet/Job/CronJob template refs, image digest trong policy.
- **Observed:** Pod UID/container ID, runtime imageID, node, image pull outcome, timestamp, trạng thái Pod hiện tại.
- **Supply chain:** signed SBOM/provenance, scanner report, verified base/runtime lifecycle evidence, registry promotion.
- **Control plane:** admission request/response, policy binding/revision, RBAC identity, API audit ID.

Admission cho **CREATE Pod mới** không chứng minh một Pod đã chạy từ hôm trước tự đáp ứng policy mới. Regression phải bao gồm **kiểm tra live workloads** khi mục tiêu là remediation toàn cluster.

### 3.3 Mẫu provenance chain để đối soát

```mermaid
flowchart LR
    C["Source commit SHA"] --> B["CI run ID + attempt"]
    B --> A["OCI digest + platform"]
    A --> S["SBOM + scan DB version"]
    A --> P["Signature + provenance"]
    S --> G["Release gate + policy revision"]
    P --> G
    G --> K["K8s admission/audit"]
    K --> R["Pod UID + runtime imageID"]
    R --> T["Falco/runtime rule & sensor evidence"]
```

Nếu không nối được những ID này, ghi **GAP** thay vì tự khẳng định tất cả tầng đã xác minh cùng một image.

## 4. Integrity: hash, chữ ký và provenance có chức năng khác nhau

### 4.1 SHA-256 bảo vệ byte integrity sau thu thập

Ví dụ trong thư mục lab **chỉ chứa dữ liệu giả**:

```bash
printf '%s\n' 'SYNTHETIC_TEST_RESULT=DENY_EXPECTED' > decision.txt
sha256sum decision.txt > SHA256SUMS       # Linux/WSL
sha256sum -c SHA256SUMS                   # PASS khi byte không thay đổi
```

Trên macOS có thể dùng `shasum -a 256` và `shasum -a 256 -c`. Không dùng checksum ngắn hoặc tên tệp như chứng cứ toàn vẹn của nội dung. Nếu checksum mismatch, **giữ file gốc, lưu mismatch và điều tra**, không sửa hash cho khớp file đã đổi.

### 4.2 Giới hạn của hash

SHA-256 không tự trả lời ai tạo file, tại sao file đúng, scanner có thực sự chạy hay không, hoặc file đã bị can thiệp **trước khi hash**. Để nâng mức tin cậy, cần:

1. Collector identity, tool version, source endpoint, timestamp UTC và log/audit trail.
2. Manifest chỉ rõ **tập tệp** mà hash bao phủ, với size/encoding và loại dữ liệu.
3. Storage có giới hạn quyền, versioning/immutability hoặc cơ chế chống sửa theo chính sách.
4. Signature hoặc attestation gắn manifest với signer/trust root khi thích hợp.
5. Record ai truy cập/chuyển giao/biến đổi bằng chứng; bản redacted có hash riêng.
6. Đối chiếu với nguồn độc lập (ví dụ registry digest và Kubernetes imageID, CI + cluster audit).

### 4.3 Signature verification cũng có điều kiện

Verification kết quả PASS chỉ có ý nghĩa khi tổ chức xác minh **signer identity, certificate/trust policy, target digest, attestation predicate và thời hạn/nguồn trust** theo quy trình; chỉ thấy một chữ ký mà không kiểm tra identity/policy không đủ. Signed artifact vẫn có thể chứa CVE, secret hoặc base OS EOL.

## 5. Metadata tối thiểu của một evidence manifest

Manifest là chỉ mục có cấu trúc, dùng để tra lại inputs, phép kiểm, outputs và chain of custody. Nó **không** phải Kubernetes CRD trong ví dụ sau:

```yaml
schemaVersion: "security-evidence/v1-demo"
evidenceId: "SEV-SYNTHETIC-001"
classification: "TRAINING_SYNTHETIC"
collectedAtUtc: "2026-12-14T08:20:00Z"
collector:
  identity: "training-ci-runner"
  tool: "approved-test-runner"
  version: "record-exact-version"
context:
  environment: "staging-example"
  cluster: "staging-cluster-example"
  namespace: "security-validation-lab"
  nodeArchitecture: "linux/amd64"
artifact:
  sourceCommit: "<real-commit-sha-in-production>"
  ciRunId: "mock-run-001"
  ciRunAttempt: 1
  imageIndexDigest: "sha256:<index-digest>"
  childManifestDigest: "sha256:<platform-manifest-digest>"
  imageIdObserved: "runtime-reported-id-when-available"
control:
  id: "POD-SECURITY-RESTRICTED"
  policyRevision: "policy-revision-recorded"
  verifierVersion: "record-exact-version"
  scannerDbTimestampUtc: null
test:
  id: "PSA-HOSTPID-NEGATIVE"
  fixtureSha256: "sha256-of-exact-input-bytes"
  expected: "DENY_BY_POD_SECURITY"
  observed: "NOT_EXECUTED_IN_THIS_EXAMPLE"
  status: "INCONCLUSIVE"
artifacts:
  - path: "redacted-api-response.txt"
    sizeBytes: 0
    sha256: "<hash-of-exact-file-bytes>"
    sensitivity: "review-before-sharing"
storage:
  vaultEvidenceId: "approved-vault-reference"
  retentionClass: "according-to-organization-policy"
  accessGroup: "security-reviewers"
custody:
  - actor: "training-ci-runner"
    action: "collected"
    atUtc: "2026-12-14T08:20:00Z"
```

Các giá trị placeholder chỉ minh họa schema, **không được điền PASS và nộp như kết quả thật**. Trong sản xuất, source commit, run attempt, hashes, digest, timestamps, policy version và storage location phải được lấy/tạo từ nguồn tin cậy; `sizeBytes` phải khớp byte thực, không dùng 0 khi có nội dung. Record phải chứa ID/revision của **từng** scanner/SBOM/attestation nếu claim liên quan.

### 5.1 Chú ý nhiều cách biểu diễn kết quả

Một bằng chứng có thể có **raw JSON**, **normalized verdict**, **human-readable summary** và **sanitized copy**. Đặt tên/tính hash riêng cho từng bản; không chỉnh sửa raw rồi ghi “raw” nữa. Hash từng file **trước và sau chuyển giao**, ghi dấu thời gian/actor. Metadata/retention cần phù hợp dữ liệu cá nhân và quy định tổ chức.

## 6. Lưu bằng chứng có kiểm soát: bảo mật quan trọng như tính toàn vẹn

Một file `kubectl describe pod`, report scanner hoặc `docker inspect` có thể chứa hostname, đường dẫn nội bộ, ServiceAccount name, environment variables, registry credentials hoặc dữ liệu liên quan khách hàng. Đưa toàn bộ raw output vào artifact công khai tạo một **lỗ hổng mới trong quá trình kiểm chứng**.

### 6.1 Phân lớp thông tin và nơi lưu

| Lớp | Nội dung ví dụ | Nơi lưu và quyền |
| --- | --- | --- |
| `PUBLIC_DEMO` | Synthetic fixture, fake digest, fake Pod, code test mở | Repo lab không có credentials |
| `INTERNAL_REPORT` | IDs, sanitized verdict, số lượng findings, CI reference | Report nội bộ, nhóm engineering cần biết |
| `SENSITIVE_EVIDENCE` | Raw logs, internal endpoints, scanner findings chi tiết, command line | Evidence vault hạn chế security/platform reviewers |
| `RESTRICTED_SECRET` | Token, kubeconfig, private keys, cloud credentials, memory dump có thể chứa PII | Không đưa vào report thông thường; xử lý qua IR/vault/legal process riêng |

**Không lưu Secret thật để “chứng minh Secret được bảo vệ”.** Test nên dùng dữ liệu giả, mock credential hoặc chỉ xác minh policy/rbac theo metadata. Đừng paste raw SBOM/scanner logs vào issue công khai nếu có thông tin nội bộ hoặc lộ package/attack surface nhạy cảm.

### 6.2 Các yêu cầu của evidence vault

- **Integrity và access:** IAM tối thiểu, multi-factor cho người truy cập, object versioning/Object Lock/WORM khi yêu cầu, hash manifest và audit log.
- **Availability:** nơi lưu độc lập với runner ephemeral; CI runner bị xóa không làm mất report đã lưu đúng retention.
- **Confidentiality:** mã hóa lúc truyền và lưu, phân loại dữ liệu, redaction hoặc tokenization cho bản phân phối rộng.
- **Auditability:** identity uploader/downloaders, UTC timestamp, checkums, lý do truy cập và thay đổi retention.
- **Durability:** retention theo yêu cầu tổ chức/pháp lý, bản lưu dự phòng, quy trình restore được kiểm thử.
- **Deletion:** hết retention mới xóa đúng policy; legal hold/incident preservation có thể yêu cầu giữ lâu hơn.
- **Provenance:** artifact name và link chứa CI run ID, attempt, Git commit, digest và policy revision — không dựa vào URL mutable trỏ “bản mới nhất”.

### 6.3 Chain of custody và người chịu trách nhiệm

| Chuyển trạng thái | Record cần giữ |
| --- | --- |
| Capture | Collector identity, source, exact command/API request, UTC time, tool version, data classification |
| Hash | File path tương đối, byte count, SHA-256, manifest version, người tạo |
| Upload | Vault object ID, server receipt/time, uploader, transport và integrity verified |
| Review | Analyst, version bản raw/sanitized, truy vấn và kết luận, ticket ID |
| Transfer | Người chuyển/nhận, thời gian, lý do, hash verify trước/sau |
| Archive/delete | Retention class, legal hold, approver, deletion event/định danh |

Một file đã hash còn có thể bị sửa **trước** khi collector đọc từ source; một actor có quyền đổi raw file và manifest cùng lúc có thể che dấu thay đổi. Cần bảo vệ manifest bằng **trust root độc lập** (ví dụ signed attestation, object immutability, receipt từ vault) khi mức rủi ro đòi hỏi.

## 7. Khả năng tái hiện: tái hiện điều kiện, không chỉ chạy lại lệnh

### 7.1 Ba mức tái hiện khác nhau

| Mức | Điều cần giống | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Byte-for-byte** | Cùng byte output hoặc artifact digest | Build reproducible có lock/toolchain/environment được kiểm soát | Timestamps, randomness, file ordering, build environment có thể làm khác hash |
| **Semantic/decision** | Cùng conclusion và reason code trên input/policy cố định | Image gate DENY old digest, ALLOW approved digest | Log order/timestamp có thể khác; scanner DB live cần snapshot |
| **Behavioral** | Cùng hành vi security control quan sát được | K8s admission chặn Pod hostPID trong namespace lab | Admission chain, RBAC, cluster version, webhooks và CNI có thể khác |

**Không đòi byte giống tuyệt đối** với mọi runtime event: PID, Pod UID, IP, thời gian và log ingestion latency thay đổi tự nhiên. Hãy tách **các invariant cần so** (rule ID, DENY source, input digest, exit code, expected fields) khỏi **biến động hợp lệ**.

### 7.2 Những biến cần đóng băng hoặc ghi nhận

| Nhóm input | Ví dụ cần pin/ghi |
| --- | --- |
| Source | Commit SHA, lockfiles, Dockerfile, build context identity |
| Image | Repository, manifest digest/index/platform, base image digest |
| Builder | Builder version, Docker/BuildKit version, runner OS/architecture, env allowed |
| SBOM | Generator version, format/schema, image digest, timestamp |
| Scanner | Scanner version, enabled policies, vuln DB snapshot/update time, ignore file/expiry |
| Signature/trust | Cosign/verifier version, signer identity, trust root, policy revision |
| Kubernetes | API/server version, context/cluster ID, namespace labels, admission configs, policy revision, RBAC identity |
| Runtime | Node OS/kernel/CRI, container imageID, seccomp/LSM, Falco sensor/ruleset revision |
| Network/cloud | CNI mode, NetworkPolicy set, cloud IAM/workload identity policy, time/window |
| Test | Fixture source/hash, expected output reason, test code SHA, command flags, timeout |

Không in toàn bộ runner environment hoặc Docker container `Env` để “pin điều kiện”: chúng có thể chứa token. Lưu **allowlist các biến ảnh hưởng phép kiểm** và bản references tới secret manager (không lưu giá trị).

### 7.3 Cùng image nhưng scanner kết luận khác: phân tích có nguyên nhân

Ví dụ cùng digest `sha256:...` được quét ở ngày T và T+14:

- CVE DB có thêm advisory: **new finding** có thể là thay đổi dữ liệu tình báo hợp lệ, không chứng minh image bị thay đổi.
- Scanner sửa detection logic: version/ruleset thay đổi; cần phân biệt improvement và false positive.
- Base image OS có vendor backport: scanner không đọc đúng nguồn advisory có thể kết luận sai.
- Một lần quét chỉ `linux/amd64`, lần sau quét `linux/arm64`: hai artifact khác nhau dưới cùng index.
- DB download error: **CHECK_ERROR**, không phải 0 findings.
- Ignore/suppression thay đổi: `PASS` có thể chỉ vì policy bị nới; cần lưu suppression records/TTL.

Do đó để **tái hiện quyết định cũ**, dùng snapshot scanner DB/policy/fixture đã được bảo quản nếu công cụ hỗ trợ. Để **đánh giá an toàn hiện tại**, chạy lại với nguồn CVE mới nhất được phê duyệt và ghi đây là kết quả **khác thời điểm**, không so hash JSON thô rồi coi divergence là bug.

## 8. Cấu trúc phép kiểm: fixture, oracle, assertion, evidence

Một test bảo mật tốt phải có ít nhất:

1. **ID ổn định** (ví dụ `PSA-HOSTPID-DENY`).
2. **Hypothesis** về một control và đường đi bảo vệ cụ thể.
3. **Fixture/input** có thể tái tạo (manifest, synthetic image reference, fake policy record).
4. **Preconditions**: namespace, version, RBAC, scanner health, approved environment.
5. **Action**: phép kiểm thực sự chạy với timeout và quyền tối thiểu.
6. **Expected verdict**: `ALLOW`/`DENY`/`HOLD` và **reason/source**.
7. **Observed evidence**: exit code, stdout/stderr redacted, API response, timestamps, IDs.
8. **Assertion**: so expected/observed, không chỉ check command chạy.
9. **Cleanup/side effects**: tài nguyên tạo ra, rủi ro và xác nhận sau dọn.
10. **Limitations**: test bao phủ gì và không bao phủ gì.

### 8.1 Các kết quả nên được chuẩn hóa

| Trạng thái test | Khi nào dùng | CI nên xử lý |
| --- | --- | --- |
| `PASS` | Action chạy được và assertion đúng nguyên nhân/đúng đối tượng | Có thể tiếp tục nếu các gate khác đạt |
| `FAIL` | Assertion sai hoặc control không chặn hành vi bị cấm | Dừng promotion |
| `INCONCLUSIVE` | Không có dữ liệu đáng tin, backend timeout, thiếu quyền, không xác định được nguyên nhân | HOLD, điều tra nguồn/điều kiện |
| `SKIPPED` | Test được chủ động không chạy vì rule/platform không áp dụng, có lý do | Không được mặc định tính là PASS |
| `NOT_APPLICABLE` | Control không liên quan theo scope đã duyệt, ghi nguyên nhân | Không làm mất coverage mục tiêu |
| `APPROVED_EXCEPTION` | Có risk acceptance scope/TTL hợp lệ cho **rule riêng** | Conditional decision có audit và follow-up |

Trong thực tế `DENY` có thể là **PASS** của một **negative test**, còn `ALLOW` có thể là **FAIL** nếu test đang thử chính sách chặn. Đặt tên verdict rõ: `EXPECTED_DENY_OBSERVED` thay vì chỉ boolean `true`.

### 8.2 Test matrix cho container security

| Control | Positive (phải cho phép/phát hiện) | Negative (phải chặn/không nhầm) | Bằng chứng trọng tâm |
| --- | --- | --- | --- |
| Image trust | Digest được ký bởi signer đã duyệt | Digest khác/không có chữ ký | Digest, signer, verifier policy, reason |
| SBOM/CVE gate | Image đạt policy tại snapshot DB được duyệt | Image fixture có advisory bị policy cấm | Scanner version/DB ID, rule, finding |
| EOL lifecycle | Image có support evidence | Digest EOL hoặc UNKNOWN | Vendor support source, digest, gate verdict |
| Pod Security | Restricted Pod hợp lệ được admission chấp nhận | `hostPID: true`/privileged request bị PSA deny | Admission response **có tên policy** |
| RBAC | Observer được `get pods` | Observer không có `get secrets`/`pods/exec` | Identity, `auth can-i`, context |
| Container runtime | App không có privileged/host mounts | Policy phát hiện/thử chặn manifest vi phạm | SecurityContext, admission/rule ID |
| Registry promotion | Digest đã scan/sign mới được promote | Mutable tag/unverified digest bị từ chối | CI run + registry audit |
| Falco | Marker giả tạo expected alert đúng container/node | Marker không có không sinh **alert lab mới** | Rule revision, event time, sensor coverage |
| Network controls | Luồng được phép đi qua policy | Luồng giả định bị cấm theo CNI test trong lab | CNI policy/flows, không mở test public |
| Secret handling | App nhận secret từ kênh approved | Không lộ giá trị trong layers/logs/artifacts | Review metadata/synthetic secret canary |

**Không thực hiện tấn công** như đọc `/etc/shadow`, trích xuất ServiceAccount token, mở socket Docker, khai thác host privilege hoặc quét production để tạo “negative evidence”. Dùng manifest giả, dry-run, mock scanner inputs và cảnh báo marker được phê duyệt.

## 9. Hồi quy: lỗi đã sửa phải tiếp tục bị chặn sau thay đổi

### 9.1 Security regression khác functional regression

Functional regression kiểm tra API/service còn chạy sau thay đổi. Security regression kiểm tra **ràng buộc bảo mật không yếu đi**: ví dụ sau khi cập nhật K8s admission chart, Pod `hostPID` vẫn bị DENY; sau khi đổi base image, signature verification không bị bỏ qua; sau khi tuning Falco, marker hợp lệ vẫn được phát hiện và marker âm không bị báo nhầm.

Một bộ hồi quy cần **positive + negative + error path**, vì nếu chỉ test DENY thì lỗi “block tất cả” cũng có thể làm test xanh; nếu chỉ test ALLOW thì policy bị vô hiệu hóa cũng làm test xanh.

### 9.2 Liên hệ change với tests

| Loại thay đổi | Phải chạy lại ít nhất |
| --- | --- |
| Base image/runtime upgrade | SBOM/scan/sign, app compatibility, rootless/cap-drop, startup, trust refs |
| Scanner/DB/ignore file update | Known-vulnerable synthetic fixture, clean fixture, DB unavailable path |
| Cosign trust root/attestation update | Trusted signer accepted, untrusted signer rejected, wrong digest denied |
| Helm/admission webhook upgrade | PSA positive/negative, webhook availability/failure mode, namespace match/bypass |
| Falco ruleset/driver/kernel update | Sensor Ready + driver health, marker alert, negative noise, node coverage |
| RBAC/ServiceAccount change | `get pods` allowed, `pods/exec`/`secrets` denied, escalation checks |
| Kubernetes cluster upgrade | API server admission semantics, RBAC, CSI/CNI, policy versions, runtime |
| Registry migration/promotion | Immutable digest match, cross-registry signatures, pull authorization |
| Emergency exception issuance/expiry | Allowed only within scope/TTL, after expiry DENY, existing workload reconciliation |

### 9.3 Các cửa sổ thời gian

Hãy lưu `lastVerifiedAtUtc`, `policyEffectiveAtUtc`, `scannerDbUpdatedAtUtc` và `admissionEventAtUtc`. Nếu một ngoại lệ hết hạn, từ chối **request mới** chưa đồng nghĩa Pod cũ tự bị thu hồi. Hồi quy cho “không còn image cũ” cần kiểm tra **cả controller template và runtime imageIDs** trong scope.

## 10. CI/CD evidence và cách tránh xanh giả

### 10.1 Pipeline phải giữ nguyên lỗi checker

Các lỗi thường dẫn đến **false green**:

- `continue-on-error: true` rồi chỉ xem step conclusion đã bị chuyển thành success.
- Scanner timeout trả file trống; script coi “0 findings” là PASS.
- Test command không chạy vì `if`/matrix filter nhưng report vẫn ghi passed.
- Unit test chỉ kiểm tra JSON có trường `status` mà không xác thực trust provenance/reason.
- Artifact upload chạy sau lỗi, nhưng thiếu file mà `if-no-files-found` chỉ warning.
- Workflow có người sửa output `PASS` hoặc environment `ALLOW_BYPASS=true` từ PR chưa được tin cậy.
- Gate kiểm tra image tag trước promotion nhưng deploy digest khác sau đó.

### 10.2 Mẫu workflow kiểm tra kết quả và lưu evidence giả

```yaml
name: Synthetic security validation
on:
  workflow_dispatch:
jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout reviewed code
        uses: actions/checkout@v4 # Production: pin full action commit SHA.
      - name: Run synthetic validation
        id: gate
        continue-on-error: true
        run: |
          set -euo pipefail
          bash ./training/run-security-tests.sh
      - name: Upload sanitized evidence
        if: always()
        uses: actions/upload-artifact@v4 # Pin SHA/version in production.
        with:
          name: security-evidence-synthetic
          path: |
            training/out/manifest.yaml
            training/out/SHA256SUMS
            training/out/report-sanitized.txt
          if-no-files-found: error
          retention-days: 7
      - name: Enforce actual gate result
        if: always()
        env:
          GATE_OUTCOME: ${{ steps.gate.outcome }}
        run: |
          set -euo pipefail
          if [ "$GATE_OUTCOME" != success ]; then
            echo "HOLD: test failed, skipped, unavailable or inconclusive" >&2
            exit 1
          fi
```

**Mẫu cấu trúc, không chạy trực tiếp:** script `training/run-security-tests.sh` là **placeholder**, không có sẵn trong bài và không được worker tạo. `retention-days: 7` là giá trị demo, **không phải chính sách retention chuẩn**. Upload artifact có thể chạy cả khi validation lỗi để giữ bằng chứng, nhưng **không** được biến job promote thành success; job deploy phải phụ thuộc `validate` thành công. `steps.gate.outcome` phản ánh trạng thái trước `continue-on-error`, còn `conclusion` có thể bị đổi. Trong thực tế, thường **không cần `continue-on-error`** nếu runner có bước evidence upload `if: always()` được thiết kế đúng.

### 10.3 CI evidence an toàn khi code từ PR không đáng tin

- Không trao cloud/registry credentials hoặc private signing keys cho workflow chạy code tùy ý từ untrusted fork.
- Đặt permission tối thiểu cho `GITHUB_TOKEN`/runner, tách workflow build/test với workflow sign/promote có approval.
- Pin workflow/actions/tool images bằng digest/full commit SHA theo khả năng, lưu provenance và runner image ID.
- Không dùng artifact upload/download từ PR lạ như script executable trong privileged deploy job.
- Nếu có OIDC/cloud identity, giới hạn issuer/audience/repository/ref/environment claims.
- Logs/evidence redaction trước khi upload; vẫn giữ raw evidence ở vault theo policy khi cần.

### 10.4 Pipeline verification không giống audit toàn môi trường

CI PASS chỉ chứng minh các phép kiểm được chạy đúng pipeline/policy tại thời điểm đó. Admission có thể khác cluster, runtime nodes khác platform, Falco có coverage gap và GitOps có drift. Phải liên kết **CI evidence → registry digest → Kubernetes controller/Pod imageIDs → runtime events** để có bằng chứng end-to-end.

## 11. Chuẩn bị môi trường lab và ranh giới an toàn

Ba lab dưới đây độc lập, được thiết kế để có thể thực hành **không dùng credential thật, không đọc Secret, không quét mạng, không khai thác lỗ hổng và không sửa chính sách production**.

| Lab | Nơi thực hiện | Điều kiện cần | Điều không được làm |
| --- | --- | --- | --- |
| **A — Hash và custody** | Máy lab Linux/macOS/WSL, Bash + SHA-256 tool | Quyền ghi thư mục tạm chứa fixture giả | Không hash/log `~/.kube`, `~/.ssh`, token hoặc dữ liệu người dùng |
| **B — Admission dry-run** | Kubernetes staging/lab **được cấp phép** | Namespace `enforce=restricted` do platform xác minh; quyền tạo Pod dry-run | Không tạo Pod privileged thật, sửa PSA labels hoặc webhook production |
| **C — Regression matrix** | Máy lab Bash, hoàn toàn offline | Script/fixture giả và quyền ghi thư mục lab riêng | Không gọi registry/cloud/cluster; không dùng script này làm production gate |

**Cơ chế báo cáo:** ghi `PASS` nếu assertion đúng và nguồn được xác minh; `FAIL` nếu assertion sai; `INCONCLUSIVE` nếu không có quyền, chưa có sensor/policy hoặc kết nối lỗi; `NOT_RUN` nếu chỉ đọc hướng dẫn mà chưa thực hiện. Không bỏ qua `INCONCLUSIVE` để biến báo cáo xanh.

Nếu không có cluster lab, vẫn hoàn thành Lab A và C, diễn giải Lab B trên mẫu YAML và ghi **NOT_RUN**; tuyệt đối không mượn kubeconfig production để “đủ bài”.

## 12. Lab A — Thu bằng chứng giả, hash và phát hiện thay đổi trên bản sao

### 12.1 Mục tiêu và điều kiện

Mục tiêu: tạo record evidence đơn giản, lưu vào thư mục chỉ người thực hành truy cập, tính SHA-256, kiểm tra lại và chứng minh **một thay đổi byte trên bản sao** sẽ khiến verification thất bại. Bài này minh họa **integrity từ thời điểm thu**; nó không tạo signed attestation hoặc chứng minh image có thật.

Điều kiện: Bash trên Linux/macOS/WSL, `mktemp`, `date`, `printf`, `cp`, và `sha256sum` (Linux/WSL) hoặc `shasum -a 256` (macOS). Không cần Docker/Kubernetes/Internet.

### 12.2 Tạo fixture và record synthetic

```bash
set -euo pipefail
umask 077

EVIDENCE_DIR="$(mktemp -d "${TMPDIR:-/tmp}/security-evidence-lab.XXXXXXXX")"
printf 'Evidence dir: %s\n' "$EVIDENCE_DIR"

printf '%s\n' \
  'input_type=synthetic' \
  'artifact_id=sha256:FAKE_DIGEST_NOT_AN_IMAGE' \
  'policy_revision=demo-policy-v1' \
  'tool_version=demo-verifier-v1' \
  > "$EVIDENCE_DIR/input.txt"

printf '%s\n' \
  'test_id=DEMO-DENY-001' \
  'expected=DENY' \
  'observed=DENY' \
  'reason=synthetic_denied_policy' \
  > "$EVIDENCE_DIR/decision.txt"

printf 'collectedAtUtc=%s\n' "$(date -u +'%Y-%m-%dT%H:%M:%SZ')" \
  > "$EVIDENCE_DIR/metadata.txt"
printf 'collector=%s\n' 'authorized-training-user' \
  >> "$EVIDENCE_DIR/metadata.txt"

test -s "$EVIDENCE_DIR/input.txt"
test -s "$EVIDENCE_DIR/decision.txt"
test -s "$EVIDENCE_DIR/metadata.txt"
```

Các trường `observed=DENY` và `artifact_id` chỉ là **dữ liệu mẫu do người học tự viết**, không có Docker, image, CI gate hoặc admission nào thực sự được kiểm chứng. Đừng diễn giải record này là `PASS` cho bảo mật production.

### 12.3 Tạo SHA-256 manifest và verify

```bash
(
  cd "$EVIDENCE_DIR"
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum input.txt decision.txt metadata.txt > SHA256SUMS
    sha256sum -c SHA256SUMS
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 input.txt decision.txt metadata.txt > SHA256SUMS
    shasum -a 256 -c SHA256SUMS
  else
    echo 'INCONCLUSIVE: approved SHA-256 tool missing' >&2
    exit 1
  fi
)
```

**Expected:** mỗi file trả `OK`. Nếu lỗi do công cụ thiếu, quyền file hoặc I/O, ghi `INCONCLUSIVE` thay vì gán evidence tampered. Nếu hash mismatch dù file được thu đúng, ghi `FAIL integrity`; không sửa hash cho khớp.

**Giới hạn:** `SHA256SUMS` không tự hash chính nó. Trong ứng dụng thực tế, cần ký/đăng ký manifest vào evidence vault với receipt/audit independent; không giả định manifest trong cùng thư mục không thể bị sửa.

### 12.4 Negative test: chỉ sửa bản sao, giữ nguyên bản gốc

```bash
TAMPER_DIR="$(mktemp -d "${TMPDIR:-/tmp}/security-tamper-copy.XXXXXXXX")"

cp "$EVIDENCE_DIR/input.txt" "$EVIDENCE_DIR/decision.txt" \
   "$EVIDENCE_DIR/metadata.txt" "$EVIDENCE_DIR/SHA256SUMS" \
   "$TAMPER_DIR/"

# Sửa bản SAO, không sửa evidence gốc.
printf '%s\n' 'unauthorized_change=1' >> "$TAMPER_DIR/decision.txt"

if command -v sha256sum >/dev/null 2>&1; then
  if (cd "$TAMPER_DIR" && sha256sum -c SHA256SUMS) >/dev/null 2>&1; then
    echo 'FAIL: tampering was not detected' >&2
    exit 1
  fi
elif command -v shasum >/dev/null 2>&1; then
  if (cd "$TAMPER_DIR" && shasum -a 256 -c SHA256SUMS) >/dev/null 2>&1; then
    echo 'FAIL: tampering was not detected' >&2
    exit 1
  fi
else
  echo 'INCONCLUSIVE: no SHA-256 tool' >&2
  exit 1
fi

echo 'PASS: checksum mismatch detected on tampered COPY'
```

**Positive:** evidence gốc `sha256sum -c` PASS. **Negative:** modified copy gây checksum verification nonzero. Đó là hai assertions khác nhau, đều cần đúng. Hãy kiểm tra lại hash ở `EVIDENCE_DIR` sau negative test để xác minh bản gốc còn nguyên.

### 12.5 Dọn và bảo quản có giới hạn

```bash
# Chỉ xóa bản sao được tạo ở bước 12.4; không dùng rm -rf.
rm -- "$TAMPER_DIR/input.txt" "$TAMPER_DIR/decision.txt" \
  "$TAMPER_DIR/metadata.txt" "$TAMPER_DIR/SHA256SUMS"
rmdir -- "$TAMPER_DIR"

# Giữ thư mục evidence giả để nộp cho người hướng dẫn, sau đó
# xóa TỪNG file và rmdir khi được phép, không xóa thư mục bất kỳ.
printf 'Synthetic source evidence retained: %s\n' "$EVIDENCE_DIR"
```

**Không dùng** output này để làm chứng cứ incident. Nếu evidence thực, chuyển vào kho có retention, receipt, access audit, legal hold khi cần; `/tmp` không phải bằng chứng vault. Nếu terminal/session bị mất, biến `EVIDENCE_DIR` sẽ không còn: phải lấy lại đường dẫn từ ghi chép của chính mình và kiểm tra ownership trước khi cleanup.

### 12.6 Phiếu kết quả Lab A

| Test | Kỳ vọng | PASS khi |
| --- | --- | --- |
| Fixture scope | 3 file text giả, không có Secret | Đúng path lab và nội dung synthetic |
| SHA-256 source | Cả 3 file khớp manifest | 3 thông báo `OK` |
| SHA-256 tampered copy | Bản sao mismatch | Exit code nonzero và thông báo PASS kiểm soát |
| Original unaffected | Hash source vẫn khớp | Verify lại ở `EVIDENCE_DIR` |
| Storage semantics | Biết thư mục lab không phải vault | Báo cáo ghi rõ limitations |

Nếu một check không chạy vì thiếu lệnh/quyền, không “điền PASS dự kiến”; ghi `INCONCLUSIVE/NOT_RUN` tương ứng.

## 13. Lab B — Kubernetes admission: positive/negative server-side dry-run

### 13.1 Vì sao dùng server-side dry-run?

`kubectl create --dry-run=server` gửi API request tới kube-apiserver để thực hiện các bước **validation/admission liên quan** nhưng **không lưu đối tượng Pod**. Nó phù hợp kiểm thử nhiều chính sách mà không tạo workload đang chạy. Tuy nhiên:

- Phép kiểm phụ thuộc **RBAC, namespace label, admission chain, version, webhook dryRun support**. Nếu một webhook từ chối request vì không hỗ trợ dry-run hoặc một controller khác lỗi, đó không phải bằng chứng PSA enforcement PASS.
- Dry-run có thể tạo audit logs và gọi external admission services; chỉ dùng khi được phép, không tạo tải hoặc hiệu ứng ngoài kế hoạch.
- Kết quả **ALLOW dry-run** không chứng minh kubelet có thể pull image/khởi chạy Pod hoặc runtime NetworkPolicy được thực thi.
- Chính sách có thể khác nhau giữa namespace/staging/production; không dùng một namespace tự chọn để đại diện toàn cluster.

### 13.2 Điều kiện và guard

- Kubernetes **cluster/namespace lab** do platform giao. Admin xác minh namespace có `pod-security.kubernetes.io/enforce=restricted` và phiên bản Pod Security Standards phù hợp; người học **không tự chỉnh labels**.
- Người thực hành có `create pods` trong namespace lab, không cần `pods/exec`, `get secrets`, quyền node hay `cluster-admin`.
- CLI `kubectl`, Bash trên Linux/macOS/WSL; file manifests chứa image demo được phép theo chính sách.
- Không chạy thử trên production; nếu chưa có môi trường hoặc không xác minh được PSA, ghi `NOT_RUN`.

```bash
set -euo pipefail

kubectl config current-context
NS="security-validation-lab" # Thay bằng namespace được platform xác nhận.
kubectl auth can-i create pods -n "$NS"

# Không cần get namespace nếu Role không có quyền cluster-scoped.
# Nhờ platform cung cấp bằng chứng PSA enforce=restricted nếu cần.
```

**STOP** nếu context không phải lab, namespace không được giao hoặc `can-i` khác `yes`. Nếu API timeout, kết quả auth là `INCONCLUSIVE`, không phải “PSA chặn”.

### 13.3 Positive fixture — Restricted Pod hợp lệ

Tạo `pod-allow.yaml` trong **thư mục thực hành riêng**, không ghi thêm file ở thư mục học liệu:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: psa-validation-positive
  labels:
    app: psa-validation
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: observer
      image: busybox:1.36.1 # LAB; production pin verified digest.
      command: ["sh", "-c", "printf 'synthetic-ok\n'"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "50m"
          memory: "32Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Manifest không chứa host mounts, Secret, host namespace hay published port. Chọn image tag demo chỉ để minh họa cấu trúc; không cần pull image khi server-side dry-run. **Khả năng admission PASS còn phụ thuộc những chính sách khác** của cluster.

### 13.4 Negative fixture — chỉ thêm `hostPID: true`

Tạo `pod-deny.yaml` với các trường security còn lại giống positive; chỉ thay tên Pod và thêm **một** thuộc tính bị Restricted cấm. Không cần privileged container để kiểm tra:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: psa-validation-negative
  labels:
    app: psa-validation
spec:
  hostPID: true
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: observer
      image: busybox:1.36.1
      command: ["sh", "-c", "printf 'synthetic-ok\n'"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "50m"
          memory: "32Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Đây là **API request giả lập không lưu**, không tạo Pod `hostPID` trên cluster. Nếu trường hợp negative được ALLOW, đó có thể là **policy not enforced, namespace khác scope hoặc không chạy đúng request**; phải điều tra nguyên nhân, không deploy Pod thật để “thử cho chắc”.

### 13.5 Chạy dry-run và đối chiếu nguồn DENY

```bash
# Lệnh đọc/kiểm thử permission, không lưu Pod theo server-side dry-run.
kubectl create -n "$NS" --dry-run=server \
  -f pod-allow.yaml -o name

# Chỉ thực hiện nếu positive PASS và platform xác nhận policy trên namespace.
set +e
DENY_OUTPUT="$(kubectl create -n "$NS" --dry-run=server \
  -f pod-deny.yaml -o name 2>&1)"
DENY_EXIT=$?
set -e

printf 'Negative API exit code: %s\n' "$DENY_EXIT"
# Chỉ in vào report hạn chế nếu server output đã được review/redact.
if [ "$DENY_EXIT" -eq 0 ]; then
  echo 'FAIL: synthetic hostPID Pod was allowed by admission' >&2
  exit 1
elif [[ "$DENY_OUTPUT" == *"violates PodSecurity"* &&
        "$DENY_OUTPUT" == *"hostPID"* ]]; then
  echo 'PASS: server reported PodSecurity denial specifically for hostPID'
else
  echo 'INCONCLUSIVE: negative response was not attributable to hostPID/PSA' >&2
  exit 1
fi
```

**Kết quả kỳ vọng:** Positive được kube-apiserver chấp nhận **dry-run**; negative trả nonzero cùng lý do Pod Security cụ thể về `hostPID`. Nếu nhận `Forbidden` do RBAC, webhook lỗi TLS, quota hoặc unsupported dry-run, ghi **INCONCLUSIVE về PSA** và giải quyết preconditions. Nếu negative **được ALLOW thực sự**, ghi **FAIL enforcement** trong đúng namespace/scope, báo platform owner; không tự sửa namespace PSA để tạo kết quả đẹp.

### 13.6 Bằng chứng và giới hạn

| Artifact | Giá trị nên lưu | Không được suy ra |
| --- | --- | --- |
| Context/namespace | Tên cluster đã xác minh, namespace, PSA enforcement evidence | Namespace khác có cùng policy |
| Fixture files | SHA-256 hai manifests, Git revision | Production image có support |
| Positive API response | Command, UTC, exit status, allow result | Pod có thể khởi chạy/được cấp tài nguyên |
| Negative API response | Exit code + source PodSecurity + hostPID error | Mọi admission webhook đều khỏe |
| Tool/policy version | kubectl client/server, PSA level, policy revision | Không có bypass khác |
| Cleanup | Không tạo Pod/không thay labels; audit request có thể vẫn tồn tại | Không có side effect bên ngoài admission chain |

Với mỗi thử nghiệm, giữ **expected/observed** tách biệt và ghi `NOT_RUN` khi thiếu cluster. Server-side dry-run là một lớp validation có giá trị nhưng không thay thế quan sát workload thực và CI policy evidence.

## 14. Lab C — Regression test offline cho image gate và ngoại lệ

**Mục tiêu:** viết test driver tái hiện kết quả ALLOW/DENY/HOLD dựa trên **dữ liệu synthetic**, kiểm tra cả ngoại lệ EOL có TTL và chính sách khác không được bypass. Script không truy cập registry, không quét image, không verify chữ ký thật, không thay Kubernetes policy.

### 14.1 Chính sách giả lập và hạn chế

Một image candidate chỉ được ALLOW nếu:

- `support=SUPPORTED`, hoặc `UNSUPPORTED` nhưng ngoại lệ EOL đúng scope/digest/time **và được phê duyệt**;
- `signature=TRUSTED` theo **verdict giả lập**;
- `pod_policy=RESTRICTED` theo **verdict giả lập**;
- nếu bất kỳ nguồn nào `UNKNOWN/CHECK_ERROR` → `HOLD`;
- signature không tin cậy → `DENY_TRUST`; Pod hostPID → `DENY_POD`;
- `APPROVED_EOL_EXCEPTION` **không** bỏ qua các gate chữ ký/Pod.

Trong đời thật, `SUPPORTED`, `TRUSTED` và `approval=true` phải đến từ **trusted services/signed policy records**, không phải tham số tự người deploy truyền. Script chỉ huấn luyện logic và regression oracle.

### 14.2 Script `gate-sim.sh` (chỉ dữ liệu giả)

Tạo file `gate-sim.sh` trong **thư mục lab do người học sở hữu**, không ghi vào thư mục module:

```bash
#!/usr/bin/env bash
set -euo pipefail

support="${1:?support}"
signature="${2:?signature}"
pod_policy="${3:?pod-policy}"
digest="${4:?fake-digest}"
namespace="${5:?namespace}"
now_utc="${6:?utc-time}"
approval="${7:-false}"

# FAKE identifiers, NOT valid OCI digests or real approvals.
EX_DIGEST="sha256:FAKE_OLD_DIGEST"
EX_NAMESPACE="security-validation-lab"
EX_FROM="2026-12-14T00:00:00Z"
EX_UNTIL="2026-12-16T00:00:00Z"

# Chỉ so lexical vì TẤT CẢ test fixture dùng cùng dạng UTC chuẩn cố định.
# Production phải parse thời gian có validation và dùng trusted server clock.
if [[ ! "$now_utc" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]]; then
  echo "ERROR_BAD_UTC_FORMAT"
  exit 64
fi

case "$support" in
  SUPPORTED) eol_ok=1 ;;
  UNSUPPORTED)
    eol_ok=0
    if [[ "$approval" == "true" &&
          "$digest" == "$EX_DIGEST" &&
          "$namespace" == "$EX_NAMESPACE" &&
          ( "$now_utc" == "$EX_FROM" || "$now_utc" > "$EX_FROM" ) &&
          "$now_utc" < "$EX_UNTIL" ]]; then
      eol_ok=1
    fi
    ;;
  UNKNOWN|CHECK_ERROR)
    echo "HOLD_SUPPORT_UNVERIFIED"
    exit 75
    ;;
  *)
    echo "ERROR_BAD_SUPPORT_STATE"
    exit 64
    ;;
esac

case "$signature" in
  TRUSTED) ;;
  UNTRUSTED)
    echo "DENY_TRUST"
    exit 42
    ;;
  CHECK_ERROR)
    echo "HOLD_SIGNATURE_UNVERIFIED"
    exit 75
    ;;
  *)
    echo "ERROR_BAD_SIGNATURE_STATE"
    exit 64
    ;;
esac

case "$pod_policy" in
  RESTRICTED) ;;
  HOSTPID)
    echo "DENY_POD"
    exit 43
    ;;
  CHECK_ERROR)
    echo "HOLD_POD_POLICY_UNVERIFIED"
    exit 75
    ;;
  *)
    echo "ERROR_BAD_POD_STATE"
    exit 64
    ;;
esac

if [ "$eol_ok" -ne 1 ]; then
  echo "DENY_EOL"
  exit 44
fi

echo "ALLOW_SYNTHETIC_ALL_GATES_PASS"
exit 0
```

**Ưu tiên verdict** trong script này được định rõ: support unknown/error trước; signature và Pod policy tiếp theo; EOL denial sau. Một hệ thống thực có thể báo **nhiều policy violations cùng lúc**, nhưng mọi lý do cần được lưu và quyết định cuối vẫn không được ALLOW. Việc chặn không thay chức năng bảo đảm một chữ ký thực sự hợp lệ.

### 14.3 Test matrix: cả allow, deny, expiry và checker errors

```bash
#!/usr/bin/env bash
set -euo pipefail

REPORT_DIR="$(mktemp -d "${TMPDIR:-/tmp}/security-regression.XXXXXXXX")"
printf 'test_id\texpected_exit\tactual_exit\tverdict\n' > "$REPORT_DIR/results.tsv"
count=0

# Columns: ID|expected|support|signature|pod-policy|digest|ns|now|approved
while IFS='|' read -r id expected support signature pod digest ns now approved; do
  [ -n "$id" ] || continue
  set +e
  result="$(bash ./gate-sim.sh "$support" "$signature" "$pod" \
    "$digest" "$ns" "$now" "$approved" 2>&1)"
  actual=$?
  set -e

  # Fixtures/result are synthetic, no secrets.
  printf '%s\t%s\t%s\t%s\n' \
    "$id" "$expected" "$actual" "$result" >> "$REPORT_DIR/results.tsv"
  count=$((count + 1))
  if [ "$actual" -ne "$expected" ]; then
    printf 'FAIL: %s expected=%s actual=%s\n' "$id" "$expected" "$actual" >&2
    exit 1
  fi
done <<'REGRESSION_CASES'
supported-pass|0|SUPPORTED|TRUSTED|RESTRICTED|sha256:FAKE_NEW_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|false
eol-no-exception|44|UNSUPPORTED|TRUSTED|RESTRICTED|sha256:FAKE_OLD_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|false
eol-valid-exception|0|UNSUPPORTED|TRUSTED|RESTRICTED|sha256:FAKE_OLD_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|true
eol-other-digest|44|UNSUPPORTED|TRUSTED|RESTRICTED|sha256:FAKE_OTHER_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|true
eol-other-namespace|44|UNSUPPORTED|TRUSTED|RESTRICTED|sha256:FAKE_OLD_DIGEST|other-namespace|2026-12-15T12:00:00Z|true
eol-expires-exactly|44|UNSUPPORTED|TRUSTED|RESTRICTED|sha256:FAKE_OLD_DIGEST|security-validation-lab|2026-12-16T00:00:00Z|true
eol-before-start|44|UNSUPPORTED|TRUSTED|RESTRICTED|sha256:FAKE_OLD_DIGEST|security-validation-lab|2026-12-13T23:59:59Z|true
exception-no-trust-bypass|42|UNSUPPORTED|UNTRUSTED|RESTRICTED|sha256:FAKE_OLD_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|true
exception-no-pod-bypass|43|UNSUPPORTED|TRUSTED|HOSTPID|sha256:FAKE_OLD_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|true
unknown-support-holds|75|UNKNOWN|TRUSTED|RESTRICTED|sha256:FAKE_NEW_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|false
support-checker-error|75|CHECK_ERROR|TRUSTED|RESTRICTED|sha256:FAKE_NEW_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|true
signature-checker-error|75|SUPPORTED|CHECK_ERROR|RESTRICTED|sha256:FAKE_NEW_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|false
pod-checker-error|75|SUPPORTED|TRUSTED|CHECK_ERROR|sha256:FAKE_NEW_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|false
invalid-support-state|64|SUPPORT_MAYBE|TRUSTED|RESTRICTED|sha256:FAKE_NEW_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|false
REGRESSION_CASES

if [ "$count" -ne 14 ]; then
  echo 'FAIL: test matrix incomplete' >&2
  exit 1
fi

echo "PASS: all $count synthetic security regression cases matched expected exit codes"
printf 'Synthetic regression report: %s\n' "$REPORT_DIR/results.tsv"
```

**Expected:** 14/14 cases đúng exit code và report `results.tsv` có tên test, expected/actual và reason. Mã 0/42/43/44/64/75 là **quy ước riêng của mô phỏng**, không phải mã exit tiêu chuẩn của kubectl, cosign hoặc scanner thật. Có một case sai thì **FAIL cả suite**, không bỏ case bị lỗi để có tỷ lệ 100%.

**Quan trọng:** lệnh `bash ./gate-sim.sh` giả định học viên lưu script ở cùng working directory với test driver. Nếu thiếu file hoặc quyền/phiên bản Bash không tương thích, ghi **INCONCLUSIVE**, không kết luận “policy đã fail closed”. Các strings `FAKE_OLD_DIGEST` và `approval=true` **không được dùng như dữ liệu trust** của pipeline thật.

### 14.4 Lưu evidence của lab C

Trước khi nộp, thêm vào `REPORT_DIR` bằng chứng không nhạy cảm về script revision, UTC time và hệ điều hành/shell; hash `gate-sim.sh`, `results.tsv` và inputs test (fixture here-doc hoặc test driver file). Có thể áp dụng các lệnh SHA-256 của **Lab A** với tập tệp tương ứng. Nếu chạy lại script sau thay đổi, giữ run ID/attempt riêng, không ghi đè report cũ.

Report cần ghi **đây là simulator**, không phải production image trust. Regression coverage của hệ thống thật yêu cầu verifier tin cậy, signatures, vendor lifecycle evidence và cluster admission/policy tests độc lập.

### 14.5 Nếu muốn mở rộng test — chỉ bằng fixture giả

- Chỉnh `EX_UNTIL` sớm hơn trong **bản sao script** rồi xác nhận case expired vẫn DENY.
- Tạo case đúng namespace nhưng sai digest để ngăn exception reuse.
- Tạo case `UNTRUSTED` dù support `SUPPORTED` để kiểm tra signature gate.
- Tạo case `HOSTPID` dù EOL exception hợp lệ để kiểm tra isolation control.
- Tạo case scanner/source `CHECK_ERROR` và đảm bảo job không xuất PASS.
- Tạo test matrix mới khi nâng policy, lưu old/new revision và phân loại expected changes.

**Không chỉnh production gate để làm âm tính, không dùng Secret/registry credentials thật, không chạy các “attack fixtures” trên cluster.**

## 15. Kết hợp kết quả ba lab thành một gói audit

| Thành phần | Lab A | Lab B | Lab C |
| --- | --- | --- | --- |
| Input cố định | Ba synthetic text files | Hai Pod YAML fixtures, namespace/policy | Script + 14 fake cases |
| Control được quan sát | SHA-256 integrity | Kubernetes admission/PSA | Boolean/rule decision simulator |
| Positive test | Unmodified files verify OK | Restricted Pod dry-run accepted | Trusted supported synthetic image ALLOW |
| Negative test | Tampered copy mismatch | hostPID Pod dry-run denied **bởi PSA** | Wrong scope/expired/EOL/untrusted denied |
| Error/unknown path | Tool thiếu hoặc I/O lỗi → INCONCLUSIVE | RBAC/webhook timeout → INCONCLUSIVE | `UNKNOWN`/`CHECK_ERROR` → HOLD (75) |
| Bằng chứng | SHA256SUMS, timestamp, fixture | Admission response, policy/cluster evidence | results.tsv, script revision, hashes |
| Giới hạn | Không chứng minh authenticity | Không chứng minh Pod thực sự chạy | Không verify signer/support thật |

Một bộ bài chỉ đủ kết luận **“đã hoàn thành ba test theo preconditions”**. Nó **không** chứng minh một production cluster, image hay registry an toàn. Khi nộp, phân biệt lab đã thực thi, lab đọc hướng dẫn và lab bị chặn bởi quyền.

## 16. Tái hiện sau sự cố: giữ timeline và môi trường phân tích riêng

Khi một incident có nghi ngờ image tampered hoặc sensor bypass, mục tiêu tái hiện là **kiểm chứng hypothesis theo cách không làm lan rộng thiệt hại**:

1. **Preserve:** snapshot logs/audit/attestations và metadata image digest/Pod UID, UTC time; hạn chế quyền truy cập evidence gốc.
2. **Isolate research:** dùng sandbox/forensic environment được phê duyệt, network egress hạn chế, không sử dụng credential production.
3. **Record toolchain:** verifier/scanner/driver version, policy revision, trusted roots, fixture hash và sự khác biệt với môi trường gốc.
4. **Replay synthetic safe input** hoặc event fixture trước, tránh chạy payload nghi độc hại nếu không có phòng lab chuyên dụng/approval.
5. **Compare:** phân biệt verdict đổi do vá thật, DB update, rule tuning, runtime drift hay evidence thiếu.
6. **Harden:** sửa policy/image/identity, thêm regression case cho đường bypass, review exception TTL.
7. **Revalidate production controls** qua kênh được phê duyệt (admission, CI, runtime telemetry), không tái diễn exploit trên workload thật.
8. **Close evidence package:** normalized result, chain of custody, reviewer và remaining unknowns.

### 16.1 Ví dụ một assertion khác nhau giữa hai môi trường

Một Pod `hostPID: true` bị DENY trên cluster A nhưng ALLOW trên cluster B. Không đủ cơ sở kết luận B bị compromise. Cần xác minh:

- Namespace B có `pod-security.kubernetes.io/enforce=restricted` hay chỉ `warn/audit`?
- Có PSA exemption, version label hoặc namespace selector khác?
- Identity test có quyền và đã dùng `--dry-run=server` thực sự không?
- Webhook/admission policy khác có chặn/cho phép hay bị lỗi?
- Kube-apiserver version/config của hai cluster có giống nhau không?
- Request fixtures có **cùng hash và cùng spec** không?

Sau đó xác định **policy drift/gap** và ghi regression test để tránh thay đổi ngoài ý muốn. Không “sửa” khác biệt bằng cách nới namespace A cho giống B.

## 17. Chẩn đoán kết quả không tái hiện được

| Triệu chứng | Nguyên nhân có thể | Điều tra và verdict phù hợp |
| --- | --- | --- |
| Cùng image tag nhưng scanner findings khác | Tag mutable, manifest/digest thay đổi | So full digest/platform; nếu khác artifact thì không phải same-input replay |
| Cùng digest nhưng nhiều findings mới | CVE DB, advisory/backport feed hoặc scanner logic cập nhật | Lưu cả old/new DB/version, phân loại `INTELLIGENCE_CHANGE` |
| SBOM báo khác package count | Platform khác, format/generator khác, build stage khác | So index/child digest và generator/version/config |
| Cosign verification cũ PASS, nay DENY | Trust root/identity policy thay đổi, cert/signature source missing | Phân biệt signer policy change và artifact tamper |
| Pod dry-run bị `Forbidden` | RBAC denied `create pods`, không phải PSA | `INCONCLUSIVE_PSA`, xác minh identity |
| Pod dry-run timeout | API/webhook unavailable, `sideEffects` mismatch hoặc network | `INCONCLUSIVE`, không coi là DENY policy |
| Positive Pod bị webhook DENY | Image policy, quota hoặc policy khác có thể chặn | Test preconditions và reason; không nới policy để ép PASS |
| Negative Pod được ALLOW | PSA `warn/audit` thay vì `enforce`, exemption, label drift | `FAIL` trong scope đúng; báo platform owner |
| Runtime `imageID` không giống pinned index digest | OCI child manifest/CRI formatting | Resolve index→platform manifest, lưu mapping |
| Falco marker không có alert | Sensor không trên node, driver lỗi, rule chưa load, collector rớt | `INCONCLUSIVE/FAIL coverage` tùy bằng chứng |
| Falco có alert nhưng không rõ của Pod nào | Metadata enrichment thiếu, ID trùng nhầm hoặc query rộng | Correlate container ID/node/time/Pod UID |
| SHA-256 mismatch sau upload | Bytes thay đổi do chuyển đổi newline/encoding, ghi đè hoặc tampering | Giữ source/receipt, re-acquire; không sửa checksum |
| Hash mọi file đều PASS nhưng auditor không tin | Không có provenance, signature/custody, uploader có quyền đổi hash | Bổ sung trust root và độc lập lưu evidence |
| Test matrix ít case hơn kỳ vọng | CI skip/filter, parser lỗi, input bị bỏ | FAIL completeness, assert expected test IDs/count |
| CI workflow xanh dù gate lỗi | `continue-on-error`, `if`, bước kiểm tra outcome không chạy | Đo fail path và required check gating |
| Artifact upload thành công nhưng file thiếu | Optional file path, `if-no-files-found` chưa fail | Test completeness, artifact manifest và checksums |
| Retry khác kết quả | Test flaky, clock/race/collector lag, backend drift | Kiểm tra event/ingestion time, reproducible fixture |
| Có exception vẫn báo DENY | Rule ID/digest/scope/TTL không khớp hoặc policy khác DENY | Không tự mở bypass; đọc precise reason |
| Exception hết hạn nhưng Pod vẫn Running | Admission không retroactive | Separate running-state reconciliation, incident/change response |

### 17.1 Những việc **không** nên làm để “sửa” kết quả kiểm thử

- Chạy lặp vô hạn cho tới khi một lần PASS rồi bỏ qua các lần FAIL mà không điều tra nguyên nhân.
- Thay expected output cho giống observed output chỉ để giữ CI xanh.
- Xóa/chỉnh raw evidence, scanner report hoặc log để hợp với kết luận.
- Tắt admission webhook, đổi `failurePolicy: Ignore` hoặc giảm PSA `enforce` trên cluster thực để phép kiểm thành công.
- Bật `--privileged`, mount Docker/CRI socket hoặc quyền `cluster-admin` cho test Pod thiếu quyền.
- Tạo “kết quả scan” thủ công thay cho tool output; báo PASS khi scanner unavailable.
- Tải private keys/credential thật vào artifact repository để “chứng minh” secret handling.

**Đúng cách:** ghi FAIL/INCONCLUSIVE, thu lỗi có phạm vi, so tool/source/policy revisions, mở issue với owner, sửa fixture/runner/control rồi chạy lại **toàn bộ suite** cùng các case đã từng thất bại.

## 18. Chọn baseline và tránh “cố định sai lầm”

Một regression baseline phải mô tả hành vi **đúng theo chính sách**, không chỉ snapshot mọi output hiện tại. Nếu hôm nay policy cho phép `hostPID` do cấu hình sai, việc “golden snapshot” chấp nhận ALLOW không biến hành vi đó thành hợp lệ.

### 18.1 Thiết kế baseline có nguồn

```yaml
# Mẫu quản trị, KHÔNG phải CRD để apply.
baselineId: "SEC-BASELINE-DEMO-001"
control: "K8S-POD-SECURITY"
scope:
  environment: "staging-example"
  namespace: "security-validation-lab"
  enforcement: "restricted"
fixtures:
  - id: "PSA-ALLOW-BASELINE"
    sha256: "<fixture-file-hash>"
    expected: "ALLOW"
  - id: "PSA-DENY-HOSTPID"
    sha256: "<fixture-file-hash>"
    expected: "DENY_BY_POD_SECURITY"
gate:
  expectedTests: 2
  failOnMissingTest: true
  failOnUnknown: true
approval:
  owner: "platform-security"
  reviewedAtUtc: "2026-12-14T09:00:00Z"
  changeTicket: "TRAINING-ONLY"
```

**Bảo vệ baseline như code:** version control, reviewer, change history, policy-as-code, signed approvals khi mức rủi ro yêu cầu, test negative và bảo vệ quyền thay expected outcomes. Baseline không được cập nhật bởi chính job đang chạy dựa trên output của nó mà không qua review.

### 18.2 Regression có thể yêu cầu cập nhật expected

Một policy upgrade có thể cố ý thay độ nghiêm ngặt:

- **Tightening:** ngày T các Pod thiếu `seccompProfile` được WARN; ngày T+1 phải DENY. Cập nhật expected **theo quyết định policy đã duyệt**, giữ test lịch sử để giải thích thay đổi.
- **Relaxation có hạn:** ngoại lệ cho một digest/namespace/TTL, kiểm tra ALLOW trong cửa sổ và DENY sau expiry; không xóa negative test khác.
- **New detection:** Falco phát hiện mẫu mới, nhưng cần kiểm tra noise và coverage; không đếm mọi event như incident.
- **CVE intel refresh:** scanner DB mới tạo finding mới, expected verdict cập nhật theo policy và evidence, không sửa image digest.

Mỗi thay đổi baseline cần link tới ticket, security reviewer, lý do, ảnh hưởng, ngày có hiệu lực và test mới/được giữ lại. Không dùng “tất cả test PASS” làm lý do hợp thức hóa việc bỏ test.

## 19. Kiểm tra bảo mật theo ba thời điểm

| Giai đoạn | Bằng chứng cần giữ | Regression trọng tâm |
| --- | --- | --- |
| **Build** | Source commit, builder version, base digest, SBOM, vuln scan, signature/provenance | No secrets in layers, base maintained, scanner reliable, signer policy |
| **Promotion/deploy** | Promoted digest, CI checks, admission policy/version, API response, GitOps commit | Wrong digest/untrusted signer DENY, restricted Pod ALLOW, hostPID DENY |
| **Runtime/after change** | Pod UID/imageID/node, runtime event, IAM/network logs, rollout/SLO, current controller refs | No old image in scope, sensor coverage, no privileged drift, policy remains enforced |

### 19.1 So sánh trước/sau phải cùng scope

**Trước remediation:** chụp old digest, Pod imageIDs, controller refs, exposure, policy version và known gaps.

**Sau remediation:** thu new digest, SBOM/attestation, scan DB/version, rollout success **và** observed imageIDs, admission negative test cho old digest, CI gate evidence, runtime sensor status. Nếu chỉ đổi Kubernetes desired state mà không đếm live Pods/CronJobs, chưa chứng minh khắc phục toàn scope.

### 19.2 Quyền và dữ liệu của hệ thống kiểm chứng

Mỗi kiểm thử cũng có thể trở thành **attack surface**:

| Người/nhóm | Quyền nên có | Không nên mặc định có |
| --- | --- | --- |
| Developer/test author | Tạo fixtures, xem sanitized results, chạy lab namespace được giao | Sửa trust roots, cấp exception, cluster-admin |
| CI verifier | Đọc artifact/digest/policy, ghi signed result | Push image mới thay vào digest đã kiểm, đọc Secret không cần |
| Security reviewer | Duyệt policy, baseline, exceptions, evidence | Tự làm mọi bước không cần separation-of-duties |
| Platform admin | Quản admission/runtime sensor, cấp JIT | Đọc mọi logs nhạy cảm cho mục đích ngoài IR |
| Auditor | Đọc manifests, hashes, approvals, sanitized outputs | Token signing keys, production service credentials |
| Incident responder | Thu đúng evidence và context theo runbook | Xóa Pod/node để dễ test mà không có approval |

## 20. Observability của chính hệ thống validation

Một pipeline kiểm chứng **không thể tự chứng minh độ bao phủ** nếu bản thân nó mất telemetry. Cần đo:

| Metric/SLI | Giá trị cần theo dõi | Dấu hiệu sai lệch |
| --- | --- | --- |
| `security_test_expected_count` | Tổng tests bắt buộc theo policy/baseline | Count giảm do skip/filter |
| `security_test_executed_count` | Tests thật sự chạy | Executed 0 nhưng job green |
| `security_test_pass_fail_unknown` | Phân loại PASS/FAIL/INCONCLUSIVE/SKIPPED | Unknown bị gộp vào PASS |
| `artifact_digest_coverage` | Release theo digest và platform được kiểm | Mutable tag hoặc platform chưa kiểm |
| `evidence_upload_success` | Report/hash đã ở vault và verify | Chỉ local runner logs còn dữ liệu |
| `evidence_age_retention` | Bằng chứng còn trong hạn lưu và truy xuất được | CI artifacts bị prune trước audit |
| `policy_revision_coverage` | Tất cả tests chạy dưới policy version đúng | Cluster policy drift không được ghi |
| `scanner_db_age` | Vuln DB snapshot/update age | Scanner offline báo zero |
| `admission_negative_test_success` | DENY đúng reason trong môi trường lab | RBAC errors bị tính DENY PASS |
| `runtime_node_coverage` | Falco/EDR sensor đúng nodes và event drops | Pod Ready nhưng source không thu event |
| `reproduction_success_rate` | Replay cùng fixture/policy ra decision tương đương | False flakiness/DB drift |
| `time_to_detect_regression` | Từ thay đổi tới lúc negative test báo FAIL | Bypass tồn tại lâu |
| `exception_expiry_enforcement` | Ngoại lệ hết hạn thực sự DENY request mới | Ticket hết hạn nhưng gate vẫn allow |

**Kết luận từ metrics:** một đồ thị `PASS=100%` mà `executed_count=0` hoặc `scanner_db_age` vượt ngưỡng phải được xem là trạng thái **không tin cậy**. Bảng điều khiển cần hiển thị trạng thái telemetry và unknowns, không chỉ phần trăm xanh.

### 20.1 Kiểm tra quy trình định kỳ

1. Mỗi thay đổi security policy: chạy positive/negative/error cases trong staging.
2. Mỗi lần thay scanner/DB/BuildKit/Falco: so tool revisions, fixture hashes và coverage.
3. Theo nhịp quản trị của tổ chức: thực hiện **evidence restore test** từ vault và đối chiếu SHA-256, access logs.
4. Trước audit: kiểm tra manifest có truy được đúng CI run attempt, image digest, policy version và reviewer.
5. Sau incident: thêm regression case cho root cause, không xóa negative fixture sau khi sửa lỗi.
6. Khi ngoại lệ hết hạn: kiểm tra gate deny request mới và reconciliation của workloads đang chạy.

## 21. Checklist trước khi tuyên bố một kiểm soát bảo mật đã được kiểm chứng

### A. Đúng target và đúng policy

- [ ] Có control ID, detection hypothesis, expected ALLOW/DENY/HOLD và **reason/source** cần nhận.
- [ ] Đã xác định scope: environment, cluster, namespace, workload, image digest, node/platform và thời gian UTC.
- [ ] Đã ghép desired image reference với runtime `imageID` và index/child digest nếu multi-arch.
- [ ] Có source commit, CI run ID/attempt, build ID, builder version, GitOps revision và policy version.
- [ ] Scanner/DB timestamp, SBOM generator version, signer/verifier trust policy được ghi khi có liên quan.
- [ ] Tên image tag/Pod name không được dùng như identity bất biến duy nhất.
- [ ] Những namespace/node/architecture **ngoài phạm vi** được ghi rõ, không kết luận toàn cluster.

### B. Đủ ca kiểm và error path

- [ ] Có positive test xác minh một workload hợp lệ **được cho phép**.
- [ ] Có negative test xác minh hành vi vi phạm **bị từ chối đúng kiểm soát**.
- [ ] Có `UNKNOWN/CHECK_ERROR` path và bảo đảm không biến thành PASS.
- [ ] Có test **sai digest, sai namespace, hết hạn, thiếu approval** nếu control dùng ngoại lệ.
- [ ] Bộ regression có expected test IDs/count, không âm thầm skip bài bị lỗi.
- [ ] Một test `DENY` bởi RBAC/network/quota không được tính là PASS của PSA/admission rule khác.
- [ ] Nếu dry-run admission, báo rõ **không chạy Pod thực** và những điều nó không kiểm tra.
- [ ] Nếu runtime detection, xác minh sensor trên đúng node, rule revision và event-to-alert delivery.
- [ ] Test chạy trong namespace lab có owner, image được duyệt, không cấp privileged/hostPath/secret.

### C. Evidence và an toàn dữ liệu

- [ ] Raw evidence và sanitized report được tách biệt, có hashes và artifact IDs riêng.
- [ ] Evidence manifest có UTC, source, collector identity, tool versions, fixture hash, expected/observed, limitation.
- [ ] Hash SHA-256 được kiểm lại sau upload/transfer; manifest lưu/được ký theo policy, không chỉ để cùng folder.
- [ ] Có nơi lưu evidence độc lập với runner tạm, access control, retention, audit và legal hold khi cần.
- [ ] Logs/artifacts không chứa literal Secret, private key, kubeconfig, token, credential-bearing argv hay PII không cần thiết.
- [ ] Reviewer có thể lấy lại đúng artifact/source/policy revision mà không yêu cầu production credentials.
- [ ] Có chain of custody cho bằng chứng liên quan incident hoặc yêu cầu kiểm toán.
- [ ] Khi thiếu evidence, report `INCONCLUSIVE`; không điền giá trị giả để hoàn thành form.

### D. Tái hiện và hồi quy sau thay đổi

- [ ] Đã ghi các biến ảnh hưởng kết quả: tool/DB/policy/runtime/architecture/time, không chỉ command text.
- [ ] Đã định nghĩa rõ tái hiện **byte-for-byte, decision hay behavior**; không dùng hash JSON không ổn định làm tiêu chí duy nhất.
- [ ] CI failure/skip/timeout vẫn làm release gate HOLD/FAIL theo policy; không che bởi `continue-on-error`.
- [ ] Mọi policy change có review và negative regression case, không tự cập nhật golden output cho khớp observed.
- [ ] Sau remediation đã đối soát GitOps/controller và live Pods/imageIDs, không chỉ pipeline PASS.
- [ ] Sau exception expiry có kiểm tra **new admission DENY** và **existing workloads reconciliation**.
- [ ] Có người chịu trách nhiệm theo dõi FAIL, INCONCLUSIVE, coverage gap và mốc chạy lại.
- [ ] Đã kiểm tra khả năng truy xuất evidence từ vault trong thời hạn lưu yêu cầu.

## 22. Bộ tiêu chí chấm và mẫu báo cáo kiểm chứng

### 22.1 Mẫu một test case có thể audit

```yaml
# REPORT TEMPLATE — mọi giá trị là placeholder/dữ liệu giả.
testId: "K8S-PSA-HOSTPID-001"
title: "Restricted namespace denies hostPID Pod"
expected: "DENY_BY_POD_SECURITY"
observed: "NOT_RUN"
result: "NOT_RUN"
reason: "Kubernetes lab has not been supplied yet"
testScope:
  cluster: "lab-cluster-example"
  namespace: "security-validation-lab"
input:
  fixtureFile: "pod-deny.yaml"
  fixtureSha256: "<calculate-from-file>"
environment:
  kubectlClientVersion: "<record>"
  kubernetesServerVersion: "<record>"
  policyName: "PodSecurity Admission"
  enforceLevel: "restricted"
  testedAtUtc: "<UTC-from-authorized-run>"
artifacts:
  - "redacted-api-response.txt"
  - "SHA256SUMS"
replayInstructions: "kubectl create -n <approved-lab> --dry-run=server -f pod-deny.yaml"
limitations:
  - "No Pod is persisted or executed"
  - "Denial by unrelated webhook/RBAC is not evidence of PSA"
review:
  owner: "training-security-reviewer"
  approved: false
```

Không dùng mẫu có `observed: NOT_RUN` như báo cáo PASS. Với test thực, ghi **command executed**, exact UTC, exit status và sanitizer/version; đính kèm evidence theo quyền, không upload full kubeconfig hoặc raw Secret. Với phép kiểm bằng scanner, thêm DB snapshot, affected packages, suppression expiry; với signature, thêm target digest và signer verification policy.

### 22.2 Mẫu tổng hợp một lần chạy

| Test ID | Expected | Observed | Result | Evidence | Owner |
| --- | --- | --- | --- | --- | --- |
| `EVIDENCE-HASH-OK` | SHA-256 match | Chưa chạy | `NOT_RUN` | Lab A fixture + SHA256SUMS | Learner |
| `EVIDENCE-TAMPER-DETECT` | Hash mismatch on copy | Chưa chạy | `NOT_RUN` | Lab A tamper test | Learner |
| `PSA-ALLOW` | Allowed by server dry-run | Chưa chạy | `NOT_RUN` | Positive API response | Platform/learner |
| `PSA-DENY-HOSTPID` | DENY by PodSecurity | Chưa chạy | `NOT_RUN` | Negative API response | Platform/learner |
| `GATE-ALL-14` | 14 expected exit codes | Chưa chạy | `NOT_RUN` | Lab C `results.tsv` | Learner |

Sau khi chạy thật, thay “Chưa chạy” bằng output được xác minh; ghi timestamp/target/runner và evidence location. Không xóa dòng có `FAIL` khỏi báo cáo tổng hợp.

### 22.3 Mức đánh giá và kết luận đúng phạm vi

| Mức | Đạt khi | Không được kết luận |
| --- | --- | --- |
| **Đạt kỹ thuật lab** | Đúng preconditions, positive/negative/error cases và evidence integrity PASS | “Production cluster đã an toàn” |
| **Đạt tái hiện** | Một người được phép replay fixture theo tool/policy pin và cùng semantic verdict | “Mọi artifact bitwise reproducible” |
| **Đạt regression** | Case từng FAIL sau remediation nay PASS và các negative controls vẫn DENY | “Không thể tái xuất mọi lỗi trong tương lai” |
| **Đạt audit** | Có manifest, hashes, trusted source, custody/approval và retention | “Không thể có log poisoning trước khi thu” |
| **Chưa đủ** | Thiếu nguồn dữ liệu/quyền/cluster hoặc checker outage | Không báo PASS; ghi `INCONCLUSIVE/NOT_RUN` |

**Một kết quả kiểm chứng tốt thường có giới hạn rõ hơn một lời tuyên bố bảo mật tuyệt đối.**

## 23. Câu hỏi tự kiểm tra

1. Hash SHA-256 của một file chứng minh điều gì, và không chứng minh điều gì về người tạo file?
2. Vì sao screenshot `Pipeline passed` không đủ làm bằng chứng một image digest đã được ký và kiểm tra?
3. OCI image index digest và platform child manifest digest có thể khác nhau như thế nào?
4. `.spec.containers[].image` và `.status.containerStatuses[].imageID` là bằng chứng desired hay observed?
5. Khi quét lại cùng digest sau hai tuần và phát hiện CVE mới, điều gì có thể đã thay đổi ngoài image?
6. Vì sao scanner DB version/timestamp là một phần của điều kiện tái hiện?
7. Reproducibility **byte-for-byte** và **semantic decision** khác nhau ra sao?
8. Một test negative trả nonzero vì RBAC Forbidden có được coi là PSA DENY PASS không?
9. Kubernetes server-side dry-run kiểm tra được những gì và **không** kiểm tra được những gì?
10. Vì sao một Pod hostPID denied ở staging không chứng minh namespace production có cùng enforcement?
11. Một file `SHA256SUMS` đặt cạnh raw evidence có đủ ngăn người có quyền ghi thay cả hai không?
12. Tại sao cần hash/raw file và sanitized file riêng biệt?
13. Những trường nào bắt buộc trong evidence manifest cho một CI image signature gate?
14. Một byte trong bản sao evidence bị thay đổi, kết quả kiểm tra hash nào phải xảy ra?
15. Vì sao audit record có actor và UTC time nhưng vẫn có thể chưa chứng minh source truth?
16. Nếu một workflow skip toàn bộ tests nhưng trả success, chỉ số nào giúp phát hiện?
17. Trong GitHub Actions, tại sao `steps.<id>.outcome` quan trọng khi có `continue-on-error`?
18. Tại sao test chỉ kiểm tra trường hợp DENY có thể khiến policy “chặn mọi thứ” trông như đúng?
19. Trong lab offline, vì sao `approval=true` hoặc `TRUSTED` chỉ là fixture, không phải xác thực thật?
20. Khi ngoại lệ EOL hết hạn đúng 00:00 UTC, trường hợp request sau thời điểm đó phải nhận verdict gì?
21. Nếu Falco rule test có marker nhưng không nhận alert, bạn phải kiểm tra những lớp nào trước khi báo FAIL?
22. Vì sao một admission gate mới không tự sửa hoặc dừng các Pods đã tồn tại?
23. Khi upload evidence lên vault, cần kiểm tra những gì ngoài việc HTTP request thành công?
24. Một negative fixture chứa untrusted image cần được xử lý thế nào để không phải pull/chạy image độc hại?
25. Khi thay policy, vì sao “golden output” không được tự ghi đè bằng observed?
26. Điều kiện nào cho phép gọi một remediation **đã được kiểm chứng end-to-end** trong scope xác định?
27. Nếu một runner không có quyền đọc log production, cần ghi `FAIL`, `INCONCLUSIVE` hay lấy cluster-admin để ép test?
28. Vì sao coverage của node/platform và retention của evidence phải nằm trong dashboard validation?

## 24. Tài liệu tham khảo chính thức và nguồn chuẩn

- [NIST SP 800-218 — Secure Software Development Framework (SSDF)](https://csrc.nist.gov/pubs/sp/800/218/final): tổ chức thực hành development, verification và bảo vệ tính toàn vẹn chuỗi cung ứng.
- [NIST SP 800-61 Rev. 3 — Incident Response](https://csrc.nist.gov/pubs/sp/800/61/r3/final): quản trị quy trình xử lý sự cố và bằng chứng.
- [SLSA — Provenance specification](https://slsa.dev/spec/v1.0/provenance): cấu trúc provenance cho build artifact và các điều kiện tin cậy.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): OCI manifest, digest, image index và platform descriptors.
- [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance attestations gắn build.
- [Docker — Image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): xem metadata và image identity, cẩn trọng dữ liệu nhạy cảm.
- [SPDX — Specifications](https://spdx.dev/specifications/): định dạng SBOM và các phiên bản chuẩn.
- [CycloneDX — Specification](https://cyclonedx.org/specification/overview/): mô hình SBOM/component evidence.
- [Sigstore — Cosign](https://docs.sigstore.dev/cosign/): signature/attestation verification và trust identity.
- [Kubernetes — API concepts: Dry-run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run): server-side dry-run và giới hạn.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit, version labels và exemptions.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted security controls.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): quyền verb/resource/subresource.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API event provenance và backend audit.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image digest, pull semantics và policy basics.
- [GitHub Actions — Contexts reference](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts): `steps.outcome` và `steps.conclusion`.
- [GitHub Actions — Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations): provenance và xác minh artifacts theo workflow.
- [Falco — Rules](https://falco.org/docs/concepts/rules/): cách xác định runtime rule và rule outputs.

**Lưu ý phiên bản:** các field/flags của Docker/Kubernetes, admission webhook, Helm chart, GitHub Actions và Falco có thể thay đổi theo phiên bản. Khi triển khai thật, đối chiếu tài liệu **đúng phiên bản/toolchain**, permission của tài khoản thực hiện, chính sách về dữ liệu và trust roots của tổ chức. Những đoạn CI chứa script/fixture giả chỉ nhằm hướng dẫn cách kiểm chứng; các lab trong tài liệu **chưa được thực thi** trên Docker, Kubernetes hoặc máy học viên. Bước Content QA học thuật được thực hiện riêng sau khi soạn Knowledge.

**Ghi nhớ:** Kiểm chứng bảo mật không kết thúc khi một lệnh trả `0` hoặc một bảng điều khiển hiện `PASS`. Muốn kết quả có thể tin và tái hiện, hãy lưu **đúng artifact/digest, tool/DB/policy version, fixture và expected/observed**, bảo vệ evidence bằng **hash, provenance, retention và custody**, rồi chạy **positive, negative và error-path regression tests** sau mọi thay đổi. Khi source/checker không đáng tin hoặc thiếu coverage, ghi **INCONCLUSIVE/HOLD**, không biến khoảng trống thành dấu tích xanh.
