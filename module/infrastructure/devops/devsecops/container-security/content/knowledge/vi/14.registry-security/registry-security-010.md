# Nhật ký truy cập, phát hiện bất thường và phục hồi registry

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Bảo vệ registry  
> **Phạm vi:** Quan sát, phát hiện, ứng phó và khôi phục hệ thống lưu trữ/distribution image OCI trong chuỗi DevSecOps, từ CI/CD và ký image cho đến triển khai Kubernetes.

## 1. Mục tiêu và tình huống mở đầu

Sau bài học, người học có thể:

1. Phân biệt **access log**, **audit log**, **authentication/authorization log**, **storage log**, metric và bằng chứng từ CI/Kubernetes.
2. Nhận diện các hành vi đáng ngờ như đăng nhập thất bại liên tiếp, push/delete trái phép, thay tag, truy xuất image bất thường, thay đổi quyền và thao tác trên backend storage.
3. Thiết kế trường log, tương quan sự kiện theo **thời gian, danh tính, repository, tag, digest và request ID** mà không làm lộ token hoặc mật khẩu.
4. Viết quy tắc phát hiện có ngưỡng, đường cơ sở và cách giảm false positive; phân loại mức ưu tiên ứng phó.
5. Thực hiện runbook cô lập, thu hồi quyền, bảo tồn bằng chứng, xác minh image, khôi phục registry và workload Kubernetes.
6. Lập kế hoạch sao lưu/khôi phục có kiểm chứng theo RPO/RTO và diễn tập bằng dữ liệu giả.

**Tình huống:** Một registry nội bộ chứa image `payments/api:stable` đã được ký và triển khai trên Kubernetes. Lúc 02:17, hệ giám sát phát hiện tài khoản thường dùng để pull image thực hiện `manifest_push`, khiến tag `stable` trỏ tới digest mới. Sau đó xuất hiện các lượt pull từ địa chỉ không thuộc runner hoặc node đã đăng ký. Tới 02:25, một số Pod khởi động lại và tải image theo tag.

Nhóm vận hành cần trả lời ngay: ai đã đăng nhập; token nào có quyền; tag trước và sau trỏ đến digest nào; manifest/layer nào đã được đọc; workload nào đang chạy image đáng ngờ; bản backup nào còn sạch; và làm sao phục hồi dịch vụ mà không vô tình phát hành lại image đã bị thay thế.

**Nguyên tắc cốt lõi:** Registry là một điểm kiểm soát trong chuỗi cung ứng. Log giúp tạo bằng chứng, nhưng chỉ đủ giá trị khi được thu thập đúng phạm vi, bảo vệ khỏi sửa/xóa, liên kết với định danh artifact và được kiểm chứng bằng quy trình khôi phục thực tế.

## 2. Tài sản, ranh giới tin cậy và các nguy cơ

### 2.1. Thành phần trong hệ sinh thái registry

Một hệ thống registry có thể có:

- **API/registry service:** triển khai OCI Distribution API, xác thực, xử lý pull/push manifest và blob.
- **Identity provider/token service:** phát hành token theo principal, repository và hành động như `pull` hoặc `push`.
- **UI/project management/audit service:** quản lý project, robot accounts, retention, immutable tags, replication, webhook (tùy sản phẩm).
- **Storage backend:** filesystem, object storage hoặc dịch vụ lưu image; có thể có backend database cho metadata của sản phẩm registry.
- **CI/CD:** build, scan, ký, đẩy image bằng danh tính phát hành.
- **Admission controller/cluster:** kiểm tra chữ ký/chính sách và cho kubelet tải image.
- **Mirror/cache/replication:** các bản sao có thể có chính sách log và bảo mật riêng.
- **Hệ log/SIEM:** tiếp nhận sự kiện, tương quan và bảo quản bằng chứng.

Không phải registry nào cũng có UI, database hoặc tính năng audit giống nhau. Registry theo OCI Distribution API chủ yếu chuẩn hóa hành vi phân phối artifact; **schema audit log, chi tiết quyền, retention và backup phụ thuộc sản phẩm/nhà cung cấp**.

### 2.2. Sơ đồ luồng quan sát

```mermaid
flowchart LR
  DEV["Developer / CI release job"] --> IDP["IAM / token service"]
  K8S["Kubernetes kubelet"] --> IDP
  DEV --> REG["OCI registry API"]
  K8S --> REG
  IDP --> REG
  REG --> STORE["Blob/object storage"]
  REG --> META["Metadata / DB nếu có"]
  REG --> LOG["Access / audit / auth logs"]
  IDP --> LOG
  STORE --> LOG
  LOG --> SIEM["SIEM / cảnh báo"]
  SIEM --> IR["Điều tra, cô lập, phục hồi"]
  IR --> IDP
  IR --> REG
  IR --> K8S
```

**Ranh giới cần đặc biệt quan tâm:** quyền push/overwrite manifest khác quyền pull; quyền quản trị project khác quyền quản trị storage; quyền xóa blob trên backend có thể vượt cơ chế xóa manifest qua API; quyền cập nhật cấu hình retention/replication có thể ảnh hưởng nhiều repository.

### 2.3. Mô hình đe dọa

| Tình huống | Đối tượng có thể bị ảnh hưởng | Bằng chứng cần tìm |
|---|---|---|
| Token CI bị lộ | Image mới được push dưới danh tính release bot | Sự kiện phát hành token, hành động push, commit/build, digest |
| Tài khoản pull bất ngờ có quyền push | Tính toàn vẹn image/tag | RBAC trước/sau, `manifest_push`, `tag_change`, login |
| Image bị tải hàng loạt | Tính bí mật của artifact nội bộ | Pull manifests/blobs, bytes, nguồn request, thời gian |
| Xóa/quarantine image trái phép | Tính sẵn sàng và khả năng truy nguyên | `manifest_delete`, policy/retention change, storage events |
| Thay thế tag hoặc artifact ký | Chuỗi cung ứng triển khai | Tag history, digest, signature/referrer, provenance và admission |
| Backend storage bị sửa trực tiếp | Dữ liệu registry và tính toàn vẹn blob | Cloud storage audit, checksum, backup, sự kiện IAM |
| Registry bị tấn công ransomware hoặc lỗi vận hành | Sẵn sàng dịch vụ, metadata và history | Backup/snapshot, hành động quản trị, metrics, log dịch vụ |

Một bản sao image đã từng bị pull **không thể được thu hồi chỉ bằng xóa tag**. Khi nghi ngờ có credential bị lộ, phải xử lý ở hệ cấp quyền. Khi nghi ngờ tag bị chiếm quyền, phải xác minh cả **manifest digest, chữ ký và workload thực chạy**.

## 3. Những loại log bắt buộc hiểu và giới hạn của chúng

### 3.1. Phân loại nguồn dữ liệu

| Loại nguồn | Ghi lại điều gì? | Tình huống hữu ích | Giới hạn |
|---|---|---|---|
| **Registry HTTP access log** | Request path/method, status, latency, size, IP, request ID | Tần suất GET/HEAD, PUT/PATCH/DELETE, 5xx, 429 | Không phải lúc nào map được user và hành động nghiệp vụ |
| **Registry audit/event log** | Pull/push/delete manifest, đổi tag, tạo project, policy | Ai thay artifact, vào lúc nào, thành công hay thất bại | Schema/phạm vi tùy sản phẩm; có thể thiếu thao tác backend |
| **AuthN/AuthZ log** | Cấp/đổi token, principal, scope, login và từ chối quyền | Truy nguồn credential, phát hiện sai scope/role | 401 từ giao thức challenge có thể là bình thường |
| **IAM/admin audit log** | Thêm robot account, sửa role, khóa policy, đổi retention | Điều tra leo thang quyền và persistence | Đôi khi nằm ngoài registry |
| **Storage/object audit log** | PUT/GET/DELETE object, lifecycle, policy, key access | Phát hiện sửa/xóa dữ liệu ngoài registry API | Object key không nhất thiết map trực tiếp tag/digest |
| **CI/CD build/release log** | Workflow ID, commit, actor, build, push digest | Đối chiếu push với release được phê duyệt | Log có thể bị rút gọn, xóa sớm hoặc vô tình chứa secret |
| **Kubernetes audit/runtime log** | Thay Deployment, Pod imageID, image pull failure | Xác định image nào thực chạy, ai đổi workload | Image pull chủ yếu do kubelet/container runtime; không phải mọi pull đều đi qua K8s API audit |
| **Metrics/traces** | Throughput, lỗi, độ trễ, dung lượng, request volume | Phát hiện DoS, outage và bottleneck | Chỉ số không thay bằng chứng định danh |

**Điểm phân biệt:** Access log tập trung vào hoạt động API và transport; audit log tập trung vào **ai đã làm gì với tài sản nào**. Khi điều tra, nên kết hợp cả hai với IAM, CI, Kubernetes và storage thay vì coi một nguồn là đủ.

### 3.2. Các thao tác OCI Distribution thường cần theo dõi

| API/hành động | Ý nghĩa nghiệp vụ gần đúng | Rủi ro |
|---|---|---|
| `GET/HEAD /v2/<name>/manifests/<reference>` | Đọc/kiểm tra manifest theo tag hoặc digest | Pull burst, đọc repo không được phép |
| `GET/HEAD /v2/<name>/blobs/<digest>` | Đọc/kiểm tra layer/config blob | Data exfiltration, bandwidth bất thường |
| `POST /v2/<name>/blobs/uploads/` | Bắt đầu upload blob | Có thể là một phần push hợp lệ |
| `PATCH/PUT .../blobs/uploads/...` | Truyền/hoàn tất upload | Lượng dữ liệu lớn, thất bại bất thường |
| `PUT /v2/<name>/manifests/<reference>` | Đẩy manifest và có thể cập nhật tham chiếu tag | Thay tag, chèn image không mong muốn |
| `DELETE /v2/<name>/manifests/<digest>` | Yêu cầu xóa manifest qua API nếu được bật | Mất artifact, tác động retention |
| Các API quản trị riêng sản phẩm | Thay project, role, policy, replication, retention | Leo thang quyền hoặc phá hoại |

Đây là diễn giải từ hành vi API; audit event như `manifest_push` hay `tag_change` là **tên sự kiện chuẩn hóa minh họa**, không phải tên cố định của mọi registry. Ngoài ra, xóa manifest qua API, gỡ tag và garbage collection là những hành vi khác nhau; hậu quả phụ thuộc registry và chính sách.

### 3.3. HTTP status nào thực sự đáng báo động?

| Mã/status | Giải thích điển hình | Cần kiểm tra |
|---|---|---|
| **200/206** | Lấy dữ liệu thành công, có thể là tải từng phần | Có bất thường về actor, volume, repo hay vị trí? |
| **201/202** | Tạo nội dung hoặc chấp nhận thao tác | Có push/delete không nằm trong release được phê duyệt? |
| **301/302/307** | Redirect hoặc chuyển sang storage/CDN tùy cấu hình | Có chuyển đến endpoint tin cậy, log có được liên kết? |
| **401** | Chưa xác thực hoặc challenge Bearer, đôi khi bình thường | Đừng cảnh báo chỉ vì một 401; phân tích chuỗi và auth failure thật |
| **403** | Không đủ quyền | Thử truy cập repo/role bị cấm, tần suất và actor |
| **404** | Manifest/blob không tồn tại hoặc không thấy theo chính sách | Có scan enumeration liên tục hay client pull tag sai? |
| **409/412** | Xung đột/điều kiện chưa đạt, tùy backend | Có thao tác ghi đồng thời hoặc vi phạm policy? |
| **429** | Rate limiting | Có client lỗi vòng lặp hoặc traffic tăng bất thường? |
| **5xx** | Registry/storage/auth dependency lỗi | Sự cố sẵn sàng, backend, tấn công DoS hoặc lỗi deploy |

Quá trình pull có thể gửi `GET /v2/` và nhận `401 Unauthorized` để lấy challenge, rồi gửi token và được chấp nhận. Vì vậy **401 riêng lẻ không đủ chứng minh brute force**. Tương tự, nhiều `HEAD` yêu cầu blob trong build/pull thường là hành vi bình thường để kiểm tra nội dung đã tồn tại.

## 4. Thiết kế log có khả năng tương quan mà không lộ bí mật

### 4.1. Trường sự kiện tối thiểu

| Trường | Ví dụ mô phỏng | Mục đích |
|---|---|---|
| `ts` (UTC) | `2026-12-14T02:17:00Z` | Sắp thứ tự thời gian giữa nhiều hệ thống |
| `request_id` / `trace_id` | `req-53af` | Ghép access log, auth log, audit log |
| `source` | `registry-audit` | Xác định độ tin cậy và loại bằng chứng |
| `actor` | `release-bot` | Danh tính đã xác thực, không chỉ IP |
| `principal_type` | `robot-account` | Phân biệt người, CI và node |
| `src_ip` | `198.51.100.24` | Điều tra vị trí và mạng nguồn |
| `client_id` / `user_agent` | `ci-release/1.0` | Phân biệt workflow/client |
| `action` | `manifest_push` | Chuẩn hóa hành động nghiệp vụ |
| `repo` | `payments/api` | Tài sản bị tác động |
| `tag` | `stable` | Định danh có thể thay đổi |
| `digest` | `sha256:...` | Subject artifact bất biến |
| `status` / `outcome` | `201` / `success` | Thành công hay bị từ chối |
| `bytes` / `latency_ms` | `1048576` / `220` | Lượng dữ liệu, hiệu năng |
| `auth_scope` | `repository:payments/api:push` | Quyền được cấp hoặc yêu cầu |
| `build_id` / `deployment_id` | `release-417` | Đối chiếu ý định phát hành |

**Không cần lưu mọi trường cho mọi request.** Ví dụ `digest` có thể không có với bước xác thực hoặc khởi đầu upload. Bổ sung các trường phân biệt “không có” và “đã bị xóa nhạy cảm”; không tự bịa danh tính nếu request không xác thực.

### 4.2. Ví dụ sự kiện chuẩn hóa đã loại bỏ bí mật

```json
{
  "ts": "2026-12-14T02:17:00Z",
  "request_id": "req-53af",
  "source": "registry-audit",
  "actor": "release-bot",
  "principal_type": "robot-account",
  "src_ip": "198.51.100.24",
  "action": "manifest_push",
  "repo": "payments/api",
  "tag": "stable",
  "digest": "sha256:EXAMPLE_NOT_A_REAL_DIGEST",
  "status": 201,
  "outcome": "success",
  "build_id": "release-417"
}
```

Đây là **schema nội bộ minh họa** để phân tích; registry cụ thể có thể không tự sinh những field này. Cần adapter hoặc pipeline chuẩn hóa từ log nguồn, có theo dõi tỷ lệ bản ghi bị thiếu trường. Không dùng chuỗi digest giả ở trên để gọi API.

### 4.3. Những dữ liệu không nên ghi vào log

- Header `Authorization`, Bearer token, session cookie, token refresh, API key.
- Password, private key, file `.docker/config.json`, credential trong URL query string.
- Payload yêu cầu login, đường dẫn chứa secret, nội dung layer/blob hoặc request body lớn.
- Nguyên văn `kubectl describe secret`/`kubectl get secret -o yaml` hoặc môi trường của ứng dụng.
- Dữ liệu PII không cần để phát hiện/điều tra.

**Giải pháp:** redact ở phía phát sinh và ở collector, kiểm soát quyền đọc SIEM, giới hạn retention, mã hóa khi truyền/lưu, đánh dấu mức nhạy cảm, giám sát việc truy xuất log. Đừng chỉ dùng regex loại bỏ token: có thể xuất hiện nhiều định dạng và leak qua exception. Khi phát hiện log đã chứa credential thật, xử lý **incident secret exposure**, không xem là vấn đề làm sạch văn bản đơn thuần.

### 4.4. Tính toàn vẹn, thời gian và lưu giữ

- Đồng bộ thời gian (NTP hoặc nguồn thời gian tin cậy) giữa registry, IdP, CI, proxy, storage và cluster.
- Ghi UTC và múi giờ rõ ràng; tính đến độ trễ forwarding khi xác định thứ tự.
- Gửi log sang miền riêng do nhóm an ninh quản lý; tài khoản registry không được tùy ý xóa.
- Có mã hóa at rest, phân quyền, audit truy cập log, retention và pháp lý theo môi trường.
- Lưu bản ghi audit quan trọng theo cơ chế bất biến/chống sửa khi phù hợp, nhưng không tuyên bố WORM là đủ nếu khóa hoặc người quản trị lưu trữ cũng bị xâm nhập.
- Tách **metric ngắn hạn** phục vụ vận hành khỏi **audit evidence dài hạn** phục vụ truy vết.

## 5. Thiết kế phát hiện bất thường theo ngữ cảnh

Không có ngưỡng tuyệt đối áp dụng cho mọi registry. Tải của kubelet, CI cache, image lớn, mirroring, backup và khách hàng có thể tạo những mẫu traffic rất khác nhau. Dùng baseline theo repository, actor, môi trường và khoảng thời gian; kết hợp tín hiệu để giảm false positive.

### 5.1. Danh mục tình huống phát hiện

| ID | Tín hiệu | Logic phát hiện gợi ý | Cần loại trừ/kiểm chứng |
|---|---|---|---|
| D01 | Nhiều lần xác thực thất bại | Auth failure thật theo principal/IP trong cửa sổ ngắn; khác với 401 challenge | Kubelet/token service lỗi cấu hình, token hết hạn |
| D02 | Push bởi danh tính chỉ pull | `manifest_push` thành công nhưng actor không nằm allowlist publisher | Role vừa thay đổi có được phê duyệt không? |
| D03 | Tag quan trọng đổi digest | `stable`/`production` trỏ digest mới ngoài change window | Release khẩn cấp, rollback được phê duyệt |
| D04 | Xóa manifest/đổi retention | `manifest_delete`, policy change hoặc purge do actor lạ | Retention job/cleanup hợp lệ |
| D05 | Pull/download bất thường | Byte volume, repository breadth hoặc số manifest/blobs tăng bất thường | Hệ thống mirror, rollout Kubernetes quy mô lớn |
| D06 | Truy cập từ mạng/vị trí lạ | Robot account xuất hiện ngoài IP/VPC runner hoặc geo kỳ vọng | Runner mới, NAT, VPN, cloud egress thay đổi |
| D07 | Thay role/robot account | Cấp push/admin, tạo token mới, thay policy trong thời gian bất thường | Thay đổi IAM có ticket |
| D08 | Thất bại khi xác minh chữ ký | Digest mới thiếu chữ ký/attestation hợp lệ hoặc policy admission từ chối | Test branch, signer migration được duyệt |
| D09 | Registry outage/downtime | 5xx, 429, latency, disk/object errors, auth dependency tăng | Bảo trì, deploy/restart đã thông báo |
| D10 | Log/audit pipeline bị gián đoạn | Không nhận log từ registry dù traffic/metrics còn hoạt động | Collector outage, thay schema |
| D11 | Backend storage thay trực tiếp | DELETE/PUT object hoặc ACL/IAM ngoài luồng registry | Lifecycle task hợp lệ, backup/restore |

**Ưu tiên cao:** hành động ghi/xóa được xác nhận thành công mà không có release được phê duyệt; thay quyền cấp cao; thay tag production; chữ ký không còn khớp; audit pipeline bị tắt đúng lúc.

### 5.2. Quy tắc ví dụ cho tag nhạy cảm

Pseudocode (không phải cú pháp SIEM cụ thể):

```text
IF audit.action == "manifest_push"
AND audit.outcome == "success"
AND audit.repo IN protected_repositories
AND audit.tag IN ["stable", "production", "release"]
AND NOT is_approved_release(
      audit.actor, audit.build_id, audit.digest, audit.ts
    )
THEN alert("Critical: unexpected protected tag mutation")
```

Để đánh giá `is_approved_release` cần nguồn tin cậy về workflow, approval, commit, build ID, signer identity và allowlist publisher; không tin `build_id` do client tự khai báo trong log nếu không được bên phát hành xác thực.

### 5.3. Phát hiện exfiltration và tối ưu dữ liệu

Đừng chỉ đếm số request: image layer có thể được deduplicate, được cache ở node, tải qua HTTP range/redirect hoặc nhiều `HEAD`. Một tình huống exfil có thể gồm ít GET nhưng rất nhiều bytes, hoặc nhiều repository mà bình thường actor không đọc.

Kết hợp:

- Dung lượng data transfer, số repo/tag/digest khác nhau, download thành công.
- Số IP/ASN/VPC mới đối với cùng robot account.
- Chuỗi sự kiện: cấp quyền rộng → pull nhiều repository → đổi role/token.
- Chuyển từ nhịp pull của kubelet sang nhịp tải liên tục nhiều giờ.
- Correlation với pod rollout, CI job, sync/mirror và disaster recovery.

**Lưu ý độ chính xác:** nếu blob được phục vụ qua CDN/object storage redirect, access log registry có thể không thấy toàn bộ bytes. Kết hợp storage/CDN metrics trước khi kết luận lượng dữ liệu bị tải.

### 5.4. Alert không phải kết luận đã bị xâm nhập

Một cảnh báo tốt nên có: mức độ, actor, repository, digest, hành động, thời gian, nguồn log, liên kết query điều tra, lý do so baseline và hướng dẫn xác minh. Không tự kết luận địa chỉ IP “lạ” đồng nghĩa tấn công; cloud IP và NAT có thể thay đổi. Ngược lại, actor trong allowlist vẫn có thể bị đánh cắp credential.

## 6. Quy trình điều tra: từ alert đến bằng chứng

### 6.1. Chuỗi câu hỏi bắt buộc

1. **Có sự kiện thật không?** Kiểm tra nguồn, thời gian, request ID, outcome, độ trễ ingest, trùng lặp log.
2. **Ai đã làm?** Danh tính được xác thực, scope, cách cấp token, principal type, role tại thời điểm đó.
3. **Tài sản gì?** Repository, tag, digest trước/sau, manifest index và từng platform nếu có.
4. **Có phê duyệt không?** CI run, commit, branch/tag bảo vệ, sự kiện approval và signer.
5. **Ai đã tiêu thụ artifact?** Registry pull log, mirror/CDN, node Kubernetes, cluster, client, thời điểm.
6. **Có hành vi khác liên quan không?** Thay role, xóa manifest, đổi retention, tắt audit, sửa storage.
7. **Mức ảnh hưởng?** Tính toàn vẹn/khả dụng/bí mật, dữ liệu ngoài registry, khả năng dùng lại credential.
8. **Bước chặn và khôi phục an toàn?** Thu hồi token, chặn digest đáng ngờ, triển khai digest đáng tin, kiểm tra hậu kiểm.

### 6.2. Liên kết digest với sự kiện triển khai

```mermaid
flowchart TD
  A["Alert: tag stable đổi digest"] --> B["Registry audit: actor + old/new digest"]
  B --> C["CI release: build ID, commit, approval"]
  C --> D["Registry: signature, SBOM, provenance"]
  D --> E["Kubernetes: Deployment tag + Pod imageID"]
  E --> F{"Digest chạy thực tế được phê duyệt?"}
  F -- "Không" --> G["Cô lập / rollback có kiểm soát"]
  F -- "Có" --> H["Theo dõi, lưu bằng chứng, đóng finding"]
```

Nếu image đa kiến trúc, tag có thể trỏ tới **OCI index digest**, còn runtime báo **manifest/image digest cụ thể**. Không so sánh mù quáng hai giá trị nếu không cùng cấp; phân giải image index và platform trước khi kết luận.

### 6.3. Các lệnh chỉ đọc cho môi trường được cấp quyền

Với Kubernetes:

```bash
# Chỉ đọc Pod specs, không đọc nội dung Secret.
kubectl get pods -A \
  -o custom-columns='NS:.metadata.namespace,POD:.metadata.name,IMAGES:.spec.containers[*].image'

# Chọn namespace cụ thể của workload điều tra.
ns="payments"
kubectl -n "$ns" get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

Trong môi trường có `crane` hoặc `skopeo` đã cấu hình đúng registry, có thể dùng công cụ **read-only** để giải manifest/tag ra digest. Không in nguyên `Authorization` header hoặc file Docker credential; nếu dùng `curl -v` vào dịch vụ xác thực, phải kiểm soát việc log token. Với registry có yêu cầu auth, chỉ chạy bằng tài khoản điều tra có quyền tối thiểu.

## 7. Runbook ứng phó: có push/delete trái phép hoặc image bị thay

### 7.1. Các giai đoạn

| Giai đoạn | Hành động | Bằng chứng hoàn thành |
|---|---|---|
| **Phát hiện/đánh giá** | Xác minh event, actor, repo/tag/digest, mức độ ảnh hưởng | Incident ID, timeline, chỉ mục chứng cứ |
| **Cô lập** | Khóa hoặc giảm quyền principal/token đáng ngờ, tạm dừng publisher, chặn digest/tag | IAM audit, policy/admission, danh sách workload |
| **Bảo tồn chứng cứ** | Xuất log đã redact, metadata manifest, history, CI run, IAM và storage audit vào kho hạn quyền | Checksum/chữ ký evidence, người chịu trách nhiệm |
| **Khôi phục tin cậy** | Chọn image digest sạch có chữ ký/provenance hợp lệ hoặc rebuild đáng tin | Digest được phê duyệt, scan/SBOM, policy result |
| **Phục hồi workload** | Triển khai theo digest, kiểm tra Pod imageID, health và đường truy cập | Rollout pass, imageID đúng, SLO phục hồi |
| **Sửa nguyên nhân** | Thu hồi credential, sửa quyền/CI, tag immutability, audit/storage policy | Review và test quyền thất bại/thành công |
| **Theo dõi hậu kiểm** | Đánh giá mọi lượt pull trong thời gian rủi ro, kết nối exfil, thay đổi admin | Báo cáo mức ảnh hưởng và nguy cơ tồn dư |

### 7.2. Quy trình xử lý khi tài khoản CI bị lộ

1. Xác định loại credential và quyền thực tế: pull, push, delete, project admin, registry admin hay backend storage admin.
2. Nếu nghi bị khai thác, **thu hồi/vô hiệu hóa credential tại issuer**, không chờ xóa image; tạm dừng release pipeline hoặc giảm quyền.
3. Đối chiếu audit push/delete/change-role từ thời điểm token có thể bị lộ; kiểm tra mọi repository nằm trong scope.
4. Chặn triển khai digest nghi vấn trong admission/GitOps và tạm ngừng sử dụng tag bị thay trái phép.
5. Chọn digest đáng tin có provenance, chữ ký và SBOM theo chính sách; nếu cần, rebuild trong runner mới với credential mới.
6. Triển khai image sạch theo digest; xác nhận tất cả workload liên quan và các cluster/mirror.
7. Rà token phụ, robot account mới, policy bị sửa, storage API và log tampering; khôi phục quyền tối thiểu.

**Không nhầm:** mã hóa traffic TLS và đăng nhập thành công không chứng minh nội dung image đáng tin. Kẻ tấn công có credential hợp lệ vẫn có thể push image độc hại.

### 7.3. Sự cố xóa nhầm hoặc phá hoại

Nếu một manifest/tag bị xóa:

- Xác định loại xóa: gỡ tag, xóa manifest qua API, garbage collection, retention cleanup, direct object deletion, lifecycle policy.
- Dừng tác vụ GC/retention có khả năng mở rộng thiệt hại theo quy trình được phê duyệt.
- Xác nhận bản sao còn lại (mirror, object versioning, backup đã kiểm tra, OCI export) và đánh giá tính toàn vẹn.
- Không tự chạy lệnh registry garbage collection trên backend đang hoạt động để “dọn cho sạch”; GC có thể khiến blob không còn được khôi phục.
- Khôi phục manifest/blobs và metadata nhất quán; sau đó kiểm tra pull theo digest và các referrer như SBOM/chữ ký nếu hệ thống hỗ trợ.

Không restore đè lên môi trường production chưa được cô lập và kiểm tra. Khôi phục từ một backup không sạch có thể đưa lại tag độc hại, tài khoản bị xâm nhập hoặc policy nguy hiểm.

## 8. Khả năng phục hồi: RPO, RTO và các điểm phụ thuộc

### 8.1. RPO/RTO có nghĩa gì?

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa tổ chức chấp nhận mất tính theo thời gian khi xảy ra gián đoạn. Ví dụ RPO 15 phút yêu cầu điểm khôi phục phù hợp không cũ quá mức chấp nhận.
- **RTO (Recovery Time Objective):** thời lượng mục tiêu để khôi phục dịch vụ sau sự cố. Ví dụ RTO 2 giờ buộc quy trình có công cụ, quyền, tài nguyên và rehearsal đáp ứng.
- **Mục tiêu khôi phục tính toàn vẹn:** RPO/RTO không đủ nếu khôi phục nhanh nhưng artifact bị sửa hoặc token quản trị cũ vẫn có quyền.

**Ví dụ:** Registry có backup sạch gần nhất tại 09:45; sự cố làm dữ liệu không đáng tin bắt đầu 10:00. Khoảng dữ liệu có nguy cơ mất từ điểm backup là **15 phút**. Nếu RPO mục tiêu 10 phút thì không đạt. Nếu dịch vụ bắt đầu gián đoạn 10:00 và quay lại ở 11:25, thời gian phục hồi là **85 phút**, đạt RTO 2 giờ. Đây là tính toán theo giả định các mốc thời gian đã được xác nhận, không đồng nghĩa mọi giao dịch sau 09:45 đều chắc chắn mất.

### 8.2. Phân loại dữ liệu cần backup

| Thành phần | Vì sao cần | Lưu ý khôi phục |
|---|---|---|
| **Manifest, index, blobs** | Nội dung image/OCI artifact | Đảm bảo reference và nội dung đúng, kiểm tra digest |
| **Metadata DB của sản phẩm registry** | Repository/project, tag, policy, retention, replication, user mapping (tùy sản phẩm) | Snapshot phải tương thích với phiên bản ứng dụng và object storage |
| **Registry config** | Endpoint, TLS, storage driver, auth settings, quotas | Đảm bảo môi trường/secret reference không bị đưa nhầm |
| **IAM/role/robot account config** | Quyền truy cập và đường release | Sau sự cố phải xem xét vô hiệu hóa credential cũ, không restore quyền độc hại |
| **Signing keys/trust metadata** | Xác minh image/attestation | Lưu theo chính sách KMS/HSM; tránh sao chép private key thô bừa bãi |
| **Audit logs** | Điều tra, kiểm toán, bằng chứng thời gian | Nên lưu ở miền riêng để chống sửa khi registry bị xâm nhập |
| **SBOM/referrers/attestations** | Truy vết thành phần và nguồn gốc artifact | Đảm bảo mirror/restore không bỏ sót artifact liên kết |
| **Encryption/KMS access** | Giải mã backup/storage | Có kế hoạch khôi phục quyền theo nguyên tắc phân tách trách nhiệm |
| **DNS/TLS/network config** | Khả năng client truy cập registry sau restore | Kiểm tra hostname, chain, đường mạng và thay cert khi cần |

**Lưu ý:** nếu registry là dịch vụ managed, nhiều thành phần backup do nhà cung cấp thực hiện và mức quyền truy cập/restore khác nhau. Phải kiểm tra SLA, retention, replication, khả năng khôi phục digest bị xóa và giới hạn của dịch vụ, không giả định mọi cloud registry hỗ trợ restore theo cùng cơ chế.

### 8.3. Nguyên tắc 3-2-1 và quyền backup

Với môi trường tự vận hành, cân nhắc mô hình 3-2-1: nhiều bản sao, nhiều loại môi trường lưu, ít nhất một bản nằm ngoài miền lỗi thường xuyên. Đây là nguyên tắc thiết kế, không phải bảo đảm tuyệt đối.

- Backup cần **được mã hóa**, phân quyền khác với publisher và quản trị registry.
- Duy trì offline/immutable backup khi phù hợp với nguy cơ ransomware; kiểm tra khả năng khôi phục khóa giải mã.
- Nếu backend dùng object versioning/snapshot, bảo đảm nhất quán giữa metadata DB và blobs tại cùng restore point.
- Không cho một robot account CI vừa push image, vừa xóa backup và sửa retention.
- Lưu danh mục backup: thời điểm, version registry, storage snapshot, checksum, vị trí, người quản lý, kết quả kiểm thử restore.
- Không lưu credential thật trong checklist, log hoặc bản export cấu hình; lưu tham chiếu đến secret manager và quy trình bootstrap an toàn.

### 8.4. Rủi ro lệch trạng thái khi backup

Một manifest có thể được ghi ở registry trong khi blob đang upload hoặc metadata DB đang cập nhật. Nếu snapshot DB và object store không đồng bộ, restore có thể tạo tag trỏ tới manifest thiếu blob. Cần sử dụng cơ chế snapshot/backup được nhà cung cấp hỗ trợ, tạm dừng hoặc nhất quán hóa ghi khi cần, và có bước **kiểm chứng pull sau restore**.

Replicate sang vùng thứ hai làm tăng khả năng phục hồi nhưng không mặc nhiên là backup: thay đổi hoặc xóa độc hại có thể cũng được replicate. Cần tính đến độ trễ replication, lỗi nhất quán và chính sách giữ bản lịch sử.

## 9. Quy trình khôi phục registry an toàn

### 9.1. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Registry outage / corruption / compromise"] --> B["Phân loại: availability hay integrity?"]
    B --> C["Cô lập nguồn lỗi và quyền có nguy cơ"]
    C --> D["Chọn restore point sạch + backup chứng thực"]
    D --> E["Dựng môi trường restore cách ly"]
    E --> F["Khôi phục DB / blob store / config nhất quán"]
    F --> G["Kiểm tra auth, TLS, repository, digest, layer, referrer"]
    G --> H{"Bằng chứng đạt?"}
    H -- "Không" --> D
    H -- "Có" --> I["Khôi phục traffic có kiểm soát"]
    I --> J["Reconcile CI, Kubernetes và mirror"]
    J --> K["Theo dõi, hậu kiểm và xử lý rủi ro tồn dư"]
```

### 9.2. Runbook khôi phục chi tiết

**Bước 1 — Phân loại sự cố:** registry không đáp ứng, xác thực lỗi, storage mất dữ liệu, tag thay trái phép hay toàn hệ thống bị xâm nhập? Một lỗi 5xx do object storage gián đoạn cần cách xử lý khác với backup có chứa manifest độc hại.

**Bước 2 — Đóng băng thay đổi nguy hiểm:** hạn chế push/delete/retention/GC, vô hiệu hóa credential nghi bị lộ, bảo tồn log và snapshot chứng cứ theo quy trình. Nếu cần duy trì pull để giảm gián đoạn, áp chế độ read-only khi sản phẩm hỗ trợ và đã đánh giá rủi ro.

**Bước 3 — Chọn điểm khôi phục:** đối chiếu thời điểm backup, thời điểm có hành vi trái phép và tính toàn vẹn. Điểm khôi phục mới nhất chưa chắc là điểm sạch nhất.

**Bước 4 — Dựng môi trường cách ly:** restore thử trên endpoint/namespace/storage riêng, không trỏ DNS production ngay; giữ ứng dụng registry và schema DB tương thích backup.

**Bước 5 — Khôi phục phụ thuộc:** config an toàn, key/certificate/secret reference, metadata, manifests/blobs, IAM role và các policy đúng. Nếu nguyên nhân là compromise, **không tự động phục hồi lại token, tài khoản hoặc role đã bị chiếm quyền**.

**Bước 6 — Xác minh thực tế:** kiểm tra authN/authZ, TLS, list repository nếu được quyền, pull một tập image theo digest, xác minh layer, manifest index/platform, chữ ký/SBOM/referrers khi có, và thử đọc bằng principal có quyền pull tối thiểu.

**Bước 7 — Mở lại traffic:** cập nhật DNS/load balancer, cho phép client theo giai đoạn, theo dõi 401/403/429/5xx, độ trễ, lỗi pull và độ trễ replication.

**Bước 8 — Reconcile hệ sinh thái:** xác nhận pipeline release, CI tokens, mirrors, cache, Kubernetes imageID và policy admission đều tham chiếu digest được phê duyệt. Không tự cho phép tag `stable` đã bị thay trái phép làm nguồn tin cậy.

**Bước 9 — Hậu kiểm:** xác nhận RPO/RTO, ghi lại khoảng dữ liệu bị mất hoặc chưa xác minh, tạo ticket khắc phục root cause, cập nhật kiểm soát/quy trình restore và lịch diễn tập.

### 9.3. Checklist nghiệm thu restore

| Kiểm tra | PASS khi | Lý do |
|---|---|---|
| Ứng dụng registry sẵn sàng | Health/API đáp ứng đúng cấu hình | Đủ điều kiện kiểm tra tiếp |
| AuthN/AuthZ | Robot pull được, không push nếu không có quyền | Chống khôi phục ACL sai |
| TLS | Hostname, certificate chain và thời hạn hợp lệ | Không lộ credential qua kênh không tin |
| Manifest/digest | Pull theo digest được phê duyệt thành công | Không chỉ xem tag |
| Blob/layer | Manifest tham chiếu tới blob đầy đủ và kiểm chứng digest | Chống restore thiếu dữ liệu |
| Referrers/signature/SBOM | Artifact liên kết tồn tại và verifier đạt policy | Giữ bằng chứng chuỗi cung ứng |
| Metadata/tag/retention | Dữ liệu khớp restore point sạch và chính sách | Ngăn tag độc hại hoặc GC ngoài ý muốn |
| Mirroring | Đúng digest, không sao chép dữ liệu lỗi | Tránh lan truyền lại sự cố |
| Kubernetes | Pod imageID là digest tin cậy, không có pull lỗi kéo dài | Xác minh end-to-end |
| Audit/log forwarding | Sự kiện mới lên SIEM đủ thời gian/trường | Duy trì phát hiện sau phục hồi |
| RPO/RTO | Mốc thực tế so với mục tiêu, rủi ro tồn dư được chấp thuận | Đánh giá khả năng phục hồi |

## 10. Thực hành A — Phân tích audit log bằng dữ liệu giả

**Mục tiêu:** nhận diện hành động thay manifest/delete trái phép và một loạt xác thực thất bại. Lab dùng **JSONL giả lập**, không truy cập registry thật, không dùng token thật.

**Điều kiện:** Linux, macOS hoặc WSL có Bash và `jq`. Mọi file chỉ được tạo trong thư mục lab tạm bởi người học.

### 10.1. Tạo dữ liệu mô phỏng

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"
echo "Lab directory: $lab_dir"

cat > "$lab_dir/registry-events.jsonl" <<'EOF'
{"ts":"2026-12-14T02:00:00Z","source":"audit","actor":"release-bot","action":"manifest_push","repo":"payments/api","tag":"stable","digest":"sha256:GOOD_A","status":201,"src_ip":"198.51.100.10"}
{"ts":"2026-12-14T02:01:00Z","source":"audit","actor":"kubelet-node-a","action":"manifest_pull","repo":"payments/api","tag":"stable","digest":"sha256:GOOD_A","status":200,"src_ip":"198.51.100.20"}
{"ts":"2026-12-14T02:02:00Z","source":"audit","actor":"kubelet-node-a","action":"blob_pull","repo":"payments/api","digest":"sha256:LAYER_A","status":206,"bytes":1048576,"src_ip":"198.51.100.20"}
{"ts":"2026-12-14T02:17:00Z","source":"audit","actor":"developer7","action":"manifest_push","repo":"payments/api","tag":"stable","digest":"sha256:UNAPPROVED_B","status":201,"src_ip":"203.0.113.20"}
{"ts":"2026-12-14T02:18:00Z","source":"audit","actor":"developer7","action":"manifest_delete","repo":"payments/api","tag":"stable","digest":"sha256:GOOD_A","status":202,"src_ip":"203.0.113.20"}
{"ts":"2026-12-14T02:19:00Z","source":"auth","actor":"unknown","action":"auth_failed","repo":"payments/api","status":401,"src_ip":"203.0.113.45"}
{"ts":"2026-12-14T02:19:05Z","source":"auth","actor":"unknown","action":"auth_failed","repo":"payments/api","status":401,"src_ip":"203.0.113.45"}
{"ts":"2026-12-14T02:19:09Z","source":"auth","actor":"unknown","action":"auth_failed","repo":"payments/api","status":401,"src_ip":"203.0.113.45"}
{"ts":"2026-12-14T02:19:14Z","source":"auth","actor":"unknown","action":"auth_failed","repo":"payments/api","status":401,"src_ip":"203.0.113.45"}
{"ts":"2026-12-14T02:21:00Z","source":"audit","actor":"kubelet-node-b","action":"manifest_pull","repo":"payments/api","tag":"stable","digest":"sha256:UNAPPROVED_B","status":200,"src_ip":"198.51.100.21"}
EOF

wc -l "$lab_dir/registry-events.jsonl"
```

Kỳ vọng: **10 sự kiện**, gồm 2 hành động thay đổi manifest của `developer7`, 4 sự kiện `auth_failed` từ cùng IP và một pull digest chưa được phê duyệt. Các giá trị `sha256:GOOD_A`/`sha256:UNAPPROVED_B` là **nhãn giả** không phải digest hợp lệ; chỉ dùng để dễ đọc bài lab.

### 10.2. Kiểm tra schema JSONL

```bash
jq -e '
  .ts != null
  and .actor != null
  and .action != null
  and .source != null
  and .status != null
' "$lab_dir/registry-events.jsonl" >/dev/null
echo "PASS: required fields present in JSON lines"
```

Đây là kiểm tra tối thiểu; môi trường thật còn cần xác thực timestamp, cấu trúc digest, sự nhất quán giữa các nguồn và chống log giả mạo.

### 10.3. Tìm hành động ghi/xóa ngoài allowlist

Giả sử chỉ `release-bot` được phép push/delete manifest của `payments/api`. Dùng:

```bash
jq -r '
  select(.repo == "payments/api")
  | select(.action == "manifest_push" or .action == "manifest_delete")
  | select(.actor != "release-bot")
  | [.ts, .actor, .action, (.tag // "-"), (.digest // "-")]
  | @tsv
' "$lab_dir/registry-events.jsonl"
```

Kỳ vọng có **2 dòng**, đều từ `developer7` lúc 02:17 và 02:18.

**Bài học:** dù actor đã được xác thực, hành động vẫn có thể trái policy. Trong production, allowlist phải xét thêm đúng workflow/approval/digest, không chỉ tên tài khoản.

### 10.4. Nhóm auth failures theo IP

```bash
jq -sr '
  map(select(.source == "auth" and .action == "auth_failed"))
  | group_by(.src_ip)
  | .[]
  | select(length >= 3)
  | "\(.[0].src_ip)  failures=\(length)"
' "$lab_dir/registry-events.jsonl"
```

Kỳ vọng:

```text
203.0.113.45  failures=4
```

Đây là nhóm **toàn bộ file** để minh họa. Production phải nhóm theo cửa sổ thời gian (ví dụ 5 phút) và phân biệt `auth_failed` được identity provider xác nhận với `401 challenge` thường gặp trong giao thức.

### 10.5. Theo dõi digest được pull

```bash
jq -r '
  select(.action == "manifest_pull" and .status == 200)
  | [.ts, .actor, .repo, (.tag // "-"), (.digest // "-")]
  | @tsv
' "$lab_dir/registry-events.jsonl"
```

Kỳ vọng: node A đã pull `GOOD_A`; node B pull `UNAPPROVED_B`. Từ đó nhóm điều tra phải đối chiếu Kubernetes Pod imageID và policy admission, không chỉ gỡ tag.

### 10.6. Dọn lab

```bash
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

Không thay `lab_dir` bằng đường dẫn chia sẻ hoặc thư mục hệ thống. Không sử dụng credential, registry hoặc log production trong bài tập.

### 10.7. Tiêu chí đạt

| Bước | Kết quả đạt | Sai lầm cần tránh |
|---|---|---|
| Tạo JSONL | Có 10 sự kiện hợp lệ | Trộn log thật/secret thật |
| Kiểm tra trường | `jq -e` PASS | Cho rằng kiểm tra field là xác thực bằng chứng |
| Push/delete bất thường | Tìm đúng 2 sự kiện của `developer7` | Chỉ cảnh báo 401 mà bỏ qua push thành công |
| Authentication burst | Một IP có 4 failure | Đánh đồng mọi 401 với brute force |
| Pull digest lạ | Nhận diện node B kéo `UNAPPROVED_B` | Suy diễn tag `stable` luôn là image sạch |
| Hành động IR | Đề xuất thu hồi quyền, bảo tồn log, kiểm tra Pod | Xóa log hoặc tag trước khi ghi dấu vết |

## 11. Thực hành B — Diễn tập sự cố tag bị chiếm quyền

**Mục tiêu:** giải quyết một bài tabletop với phân vai. Không thực thi lệnh xóa/push/restore trên registry production.

### 11.1. Dữ liệu tình huống

Vào 09:10, `release-bot` phát hành digest A đã ký. 10:00 một actor ngoài nhánh release push digest B dưới tag `stable`; 10:05 hai node Kubernetes tải image mới, trong khi một node còn chạy digest A. Tới 10:12, nhóm thấy sự kiện thay đổi role của robot account; chưa rõ B đã được ký hay chưa. Tag của registry là mutable. Mirror ở vùng phụ đồng bộ mỗi 10 phút.

### 11.2. Bài tập phân vai

| Vai trò | Việc cần làm ngay | Bằng chứng để đóng |
|---|---|---|
| Incident commander | Mở incident, ưu tiên theo ảnh hưởng, điều phối chặn và phục hồi | Timeline, quyết định, owner |
| Registry administrator | Xác minh A/B, khóa push/delete ngoài ý muốn, rà mirror/retention | Audit, tag mapping, policy |
| IAM owner | Điều tra role/token bị thay, revoke và cấp lại quyền an toàn | IAM audit, token cũ mất hiệu lực |
| CI/release owner | Đối chiếu B có release phê duyệt không, kiểm tra signature/provenance | Build ID, commit, signer, digest |
| Kubernetes/SRE | Kiểm kê Pod imageID và cách rollout image sạch | Cluster inventory, rollout và health |
| Security analyst | Rà pull/egress, storage audit, dấu hiệu hành vi tiếp theo | Correlation events và phạm vi tác động |

### 11.3. Thứ tự gợi ý

1. Xác nhận actor, quyền và trạng thái tag A/B; bảo tồn log và metadata ở nơi an toàn.
2. Hạn chế thay đổi tiếp theo: khóa token/robot bị nghi xâm nhập, chặn B bằng admission/GitOps/registry policy theo khả năng hạ tầng.
3. Kiểm tra chữ ký và provenance của A và B. Nếu chưa chứng minh được B đáng tin, không triển khai B chỉ vì nó đang có tag `stable`.
4. Đối chiếu các Pod và node đang chạy A/B theo imageID; xử lý rủi ro từ B, triển khai digest A **nếu A đã được xác minh là sạch và còn phù hợp** hoặc build digest C đáng tin.
5. Kiểm tra mirror có đồng bộ B không; nếu có, cô lập/khắc phục dữ liệu ở mirror theo quy trình.
6. Rà các lần push/delete/đổi role, credential phụ, log storage và khả năng image đã bị bên ngoài pull.
7. Xác minh workload, registry, IAM và audit pipeline đều hoạt động theo policy; lập báo cáo dấu vết và rủi ro tồn dư.

**Phản biện:** việc chữ ký hợp lệ của B chưa chắc là an toàn nếu signer identity cũng bị xâm nhập. Phải xác minh người ký, chính sách phát hành, build provenance và đường đưa artifact vào registry.

## 12. Thực hành C — Diễn tập khôi phục với RPO/RTO

**Mục tiêu:** lập kế hoạch kiểm thử khôi phục, không cần truy cập backend sản xuất. Nhóm được cấp một registry lab cách ly, backup đã được chuẩn bị và quyền restore hạn chế.

### 12.1. Bài toán

- RPO mục tiêu: **10 phút**.
- RTO mục tiêu: **2 giờ**.
- Lần backup được xác nhận sạch gần nhất: **09:45**.
- Sự cố bắt đầu: **10:00**.
- Dịch vụ khôi phục phục vụ pull ổn định: **11:25**.
- Trong khoảng 09:45–10:00 có một image release hợp lệ; nếu restore về 09:45 thì cần đối chiếu và phát hành lại nếu thích hợp.
- Có mirror vùng khác, nhưng chưa chứng minh mirror không chứa tag bị thay trái phép.

### 12.2. Câu hỏi

1. RPO và RTO đạt hay không?
2. Có nên chuyển toàn bộ traffic sang mirror ngay khi mirror chưa được xác minh?
3. Một backup của object storage có đủ để khôi phục mọi role, tag và retention policy không?
4. Nếu restore thành công nhưng signature/SBOM OCI referrers bị thiếu, có thể đóng incident không?
5. Vì sao không được restore nguyên trạng robot token đã bị nghi lộ?

**Đáp án:**

1. Điểm restore 09:45 so với mốc 10:00 cũ **15 phút**, nên **không đạt RPO 10 phút**. Thời gian 10:00–11:25 là **85 phút**, đạt RTO 120 phút nếu điểm đo sẵn sàng đúng định nghĩa SLO. Kết quả không tự chứng minh mọi giao dịch hợp lệ đều được khôi phục.
2. **Chưa.** Cần kiểm tra digest, tag, manifest và nguồn dữ liệu mirror; replication có thể sao chép cả hành vi độc hại.
3. **Không mặc nhiên.** Metadata database, IAM/role, cấu hình registry, blob và artifact liên quan có thể phải restore phối hợp tùy sản phẩm.
4. Chưa thể coi đã khôi phục đầy đủ chuỗi cung ứng nếu policy đòi hỏi chữ ký/provenance/SBOM; cần khôi phục và xác minh các hiện vật bắt buộc.
5. Vì tạo lại quyền bị chiếm có thể tái cho phép attacker. Cần vô hiệu hóa và cấp danh tính mới theo quyền tối thiểu.

### 12.3. Mẫu biên bản diễn tập

```text
Drill ID: DR-REGISTRY-LAB
Registry: <lab-only-endpoint>
Started/ended UTC: <timestamps>
Restore point: <timestamp>
RPO target / measured: <minutes>
RTO target / measured: <minutes>
Backup verified: <checksum / storage reference>
Metadata restored: yes/no + evidence
Images verified by digest: <set of approved digests>
Referrers / signatures / SBOM: verified/not applicable/failed
IAM and credentials: new credentials tested; stale roles removed
Read-only pull tests: PASS/FAIL
Unauthorized push test: DENIED/NOT TESTED
Kubernetes pull/imageID reconciliation: PASS/FAIL
Audit forwarding after restore: PASS/FAIL
Residual risks and actions: <owner + due date>
```

Các dấu trong ngoặc góc là placeholder. Không ghi password, token hoặc private key vào biên bản; chỉ lưu tham chiếu bí mật và chứng cứ đã được bảo vệ.

## 13. Thiết kế dashboard, alert và SLO cho registry

### 13.1. Dashboard nên có gì?

| Nhóm chỉ số | Ví dụ |
|---|---|
| **Availability** | Tỷ lệ thành công API, error rate 5xx, độ trễ p95/p99, health dependency |
| **Traffic** | Manifest pull/push, blob download/upload bytes, request volume, 429 |
| **Security** | Auth failures có ngữ cảnh, 403, role changes, push/delete ngoài change window |
| **Integrity** | Protected tag mutations, signature verification failures, missing referrers |
| **Storage** | Dung lượng, object errors, failed writes, GC/retention activity |
| **Replication** | Queue/lag, missing digest, lag bất thường |
| **Audit health** | Tỷ lệ ingest log, nguồn bị mất, sự kiện thiếu actor/repo/digest, delay |
| **Recovery readiness** | Tuổi backup sạch gần nhất, kết quả restore drill, RPO/RTO measured |

Khi triển khai trên Prometheus, OpenTelemetry hoặc SIEM, không dùng tag/digest/request ID có cardinality cực cao làm label cho metric tổng hợp; giữ chúng trong log/trace. Dùng label có cardinality kiểm soát như project, status class, action, region và outcome. Thông số bucket/retention phải theo năng lực hệ thống.

### 13.2. Ví dụ mức cảnh báo

- **Critical:** bất kỳ successful manifest push/delete ngoài chính sách của repository production, thay role admin bất thường, tag release bị sửa không có phê duyệt.
- **High:** blob download tăng đột biến từ principal mới, auth failure thực sự liên tục, audit pipeline ngừng khi còn traffic.
- **Medium:** 429/5xx tăng theo baseline, replication lag, scan/vulnerability metadata thiếu, nhiều pull thất bại của một node.
- **Low/Informational:** một 401 challenge, image tag mới trong môi trường thử nghiệm hoặc một HEAD blob miss.

Đây là **ví dụ mức ưu tiên**, không phải ngưỡng cố định. Ưu tiên theo hệ quả với production, quyền thực tế, xác suất khai thác và thời gian phát hiện. Alert cần tránh gây mệt mỏi cho người trực; thiết kế correlation/dedup và owner cụ thể.

## 14. Checklist kiểm soát và vận hành

Dùng checklist khi thiết kế registry mới hoặc kiểm tra registry đã đưa vào vận hành.

- [ ] Xác định sản phẩm/phiên bản registry, topology, storage backend, mirror, replication và miền tin cậy.
- [ ] Thu thập access log, audit/event, IAM, CI, storage và Kubernetes với thời gian chuẩn.
- [ ] Các sự kiện push, delete, đổi tag, policy, role và GC/retention có actor, outcome và tài sản chịu tác động khi nền tảng hỗ trợ.
- [ ] Gắn hành động với image digest, platform, CI build ID và release approval khi có.
- [ ] Không ghi token, mật khẩu, Authorization header, private key hoặc payload bí mật vào log.
- [ ] Quyền đọc audit/SIEM và quyền xóa log tách khỏi tài khoản CI/publisher.
- [ ] Có cảnh báo khi push/delete ngoài chính sách, role escalation, exfil volume lạ, audit ingest mất và registry 5xx.
- [ ] Alert có baseline/context, phân biệt 401 Bearer challenge với auth failures thật.
- [ ] Protected release tags sử dụng immutability/chính sách phê duyệt nếu registry hỗ trợ; ưu tiên deploy theo digest.
- [ ] Registry credential có quyền tối thiểu, tách read/pull với push/admin; dùng credential ngắn hạn khi khả thi.
- [ ] Có cơ chế xác minh chữ ký, provenance và SBOM OCI artifact phù hợp với quy trình phát hành.
- [ ] Có runbook thu hồi credential, ngăn digest nghi vấn và rà workload Kubernetes.
- [ ] Backup bao phủ blobs/manifests, metadata/config, quyền cần thiết và referrers/signature/SBOM theo sản phẩm.
- [ ] Backup được mã hóa, có bản ngoài miền lỗi, tính toàn vẹn và quyền restore hạn chế.
- [ ] RPO/RTO được định nghĩa rõ, backup và mirror được kiểm chứng, diễn tập restore định kỳ.
- [ ] Sau restore, đã thử pull theo digest, so manifest/layer, kiểm tra TLS/AuthZ và audit forwarding.
- [ ] Rủi ro không thể thu hồi bản sao đã pull hoặc mirror ngoài quản lý được ghi nhận.
- [ ] Có retention/audit evidence và người chịu trách nhiệm đánh giá, cập nhật playbook sau sự cố.

## 15. Các nhầm lẫn phổ biến

**“Tất cả 401 nghĩa là bị tấn công.”** Sai. OCI registry có thể dùng luồng Bearer challenge hợp lệ. Cần tách challenge với login/token verification failure và xem actor/chuỗi sự kiện.

**“Xóa tag là thu hồi image.”** Sai. Digest có thể còn tồn tại, các bản sao đã pull và mirror có thể còn dữ liệu; credential bị lộ vẫn có quyền cho đến khi revoke.

**“Registry có HTTPS thì image được tin cậy.”** HTTPS bảo vệ kênh truyền/định danh endpoint, không bảo đảm image do đúng pipeline sinh ra. Cần bảo vệ danh tính publisher, digest, chữ ký/provenance và admission policy.

**“Có backup storage là restore được toàn bộ registry.”** Không chắc. Metadata DB, IAM, config, referrers, signing keys, object versioning và thứ tự nhất quán đều quan trọng.

**“Có mirror là đủ chống ransomware.”** Replication có thể đồng bộ cả xóa hoặc thay đổi độc hại. Backup tách miền tin cậy và khả năng phục hồi điểm sạch vẫn cần thiết.

**“Đã xem tag stable trên Deployment là biết image nào đang chạy.”** Không đủ. Pod imageID phản ánh artifact runtime đã dùng; tag có thể thay đổi mà không đồng loạt cập nhật Pod. Cần đối chiếu digest đúng cấp index/platform.

**“Log có actor đáng tin thì hành động hợp lệ.”** Tài khoản được phép có thể bị lộ token hoặc bị nâng quyền. Xác minh release approval, commit, signing identity và ranh giới quyền.

## 16. Câu hỏi tự kiểm tra

1. Access log và audit log khác nhau ở điểm nào, cần thêm nguồn nào để giải thích danh tính?
2. Vì sao `401 Unauthorized` không phải lúc nào cũng là brute force?
3. Một `manifest_push` thành công ngoài change window cần đối chiếu những gì?
4. Tại sao số `HEAD` và số byte download không thể dùng độc lập để kết luận exfiltration?
5. Tag `stable` đang trỏ B nhưng Pod còn chạy A; nguồn nào giúp xác nhận?
6. Khác biệt giữa RPO và RTO trong registry recovery là gì?
7. Vì sao object storage replication không thay cho backup?
8. Restore lên production có thể nguy hiểm thế nào nếu IAM token cũ chưa bị thu hồi?
9. Vì sao restore thành công API 200 chưa chứng minh image đáng tin?
10. Khi nào một cảnh báo push sai policy nên được đánh mức Critical?

**Đáp án gợi ý:** (1) Access log ghi request, audit ghi hành động với tài sản; cần IdP/IAM/CI; (2) Bearer challenge có thể là một bước auth bình thường; (3) actor, scope, approval, build, digest, chữ ký, CI và IAM; (4) dedup, cache, redirect, rollout ảnh hưởng số request/bytes; (5) Pod status imageID và manifest/index registry; (6) RPO là mức mất dữ liệu cho phép, RTO là thời gian khôi phục; (7) sự cố có thể replicate; (8) tạo lại quyền attacker; (9) cần kiểm tra digest, blob, chữ ký, SBOM, provenance và policy; (10) successful mutation của image production không có phê duyệt hoặc có bằng chứng compromise.

## 17. Tài liệu tham khảo

- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — API phân phối image và artifact, manifests/blobs, auth challenge.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Manifest, index, layer và content digest.
- [Docker — Registry authentication](https://docs.docker.com/reference/api/registry/auth/) — Luồng Bearer token challenge và scope truy cập.
- [Docker Distribution](https://distribution.github.io/distribution/) — Cấu hình và hành vi registry tự vận hành.
- [Harbor Documentation](https://goharbor.io/docs/) — Project, robot account, audit, replication và khả năng quản trị (tùy phiên bản).
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — Image tag, digest, pulling và cách tham chiếu image.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — Audit events của Kubernetes API, khác registry access log.
- [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — Quản lý và ứng phó sự cố.
- [NIST SP 800-34 Rev. 1](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final) — Kế hoạch dự phòng và khôi phục hệ thống thông tin.
- [OpenTelemetry](https://opentelemetry.io/docs/) — Telemetry, traces, metrics và log correlation.
- [SLSA](https://slsa.dev/spec/) — Bằng chứng nguồn gốc và bảo đảm chuỗi cung ứng.

**Ghi nhớ:** Registry an toàn không chỉ là registry “có đăng nhập”. Phải có **log đủ truy vết, phát hiện theo hành vi và ranh giới quyền, phản ứng với digest/tag bị thay trái phép, backup điểm sạch và diễn tập restore có kiểm chứng**. Chỉ khi đối chiếu được actor, thời gian, digest, chữ ký và imageID của workload, nhóm DevSecOps mới có cơ sở tuyên bố đã khôi phục trạng thái tin cậy.
