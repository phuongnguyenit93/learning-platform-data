# Phân tích nguyên nhân, phục hồi dịch vụ và cập nhật biện pháp phòng vệ

> **Chương:** Ứng phó sự cố  
> **Bài học:** Phân tích nguyên nhân, phục hồi dịch vụ và cập nhật biện pháp phòng vệ  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — tư duy bảo mật container xuyên suốt build, phân phối và vận hành: thiết kế image, quét CVE, SBOM/provenance, registry, secrets, Linux privileges, Kubernetes policies, giám sát runtime và ứng phó sự cố.

## 1. Bối cảnh: “Pod đã Running lại” không có nghĩa sự cố kết thúc

Một dịch vụ API chạy trên Kubernetes phát sinh cảnh báo: container khởi chạy shell ngoài baseline, đọc một volume chứa credential và gọi một địa chỉ egress chưa được phép. Nhóm trực xoá Pod, ReplicaSet tạo Pod mới, dashboard hiển thị `Running` và HTTP 200. Tuy nhiên:

- Deployment mới vẫn dùng **image digest cũ** chứa lỗ hổng dẫn tới thực thi lệnh.
- Token có khả năng bị sao chép vẫn còn hiệu lực ở dịch vụ bên ngoài.
- RBAC của ServiceAccount vẫn quá rộng và network egress vẫn mở.
- Nhóm không biết hành vi là lỗi ứng dụng, image bị chỉnh từ CI, debug session hợp lệ hay credential lộ.
- Rule giám sát chưa phân biệt shell khởi động hợp lệ với shell do web process spawn; không ai kiểm thử ca gây cảnh báo ban đầu.
- Pod mới mang **UID/container ID khác** và local evidence cũ có thể đã mất, trong khi báo cáo viết “đã phục hồi”.

Như vậy, **khôi phục tính sẵn sàng** khác **khôi phục mức độ tin cậy và kiểm soát bảo mật**. Sự cố chỉ có thể được xem đã xử lý đầy đủ khi nguyên nhân được đánh giá theo bằng chứng, đường xâm nhập hoặc lạm dụng được chặn, credentials được thu hồi nếu cần, dữ liệu được kiểm tra, dịch vụ được khôi phục với nguồn sạch và có kiểm thử chống tái diễn.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt detection, triage, containment, root cause analysis (RCA), eradication, recovery và continuous improvement.
2. Xây timeline từ Kubernetes audit, runtime process/file/network events, image digest, registry/CI provenance, node/CRI và ứng dụng.
3. Phân biệt **trigger**, **proximate cause**, **underlying technical cause**, **systemic contributing factors** và **impact**.
4. Tổ chức các giả thuyết đối nghịch, bằng chứng ủng hộ/phản bác, độ tin cậy và khoảng trống quan sát.
5. Chọn chiến lược khôi phục Docker/container, Kubernetes Deployment, StatefulSet/PVC, secrets, node và cluster dựa trên mức xâm phạm.
6. Không dùng `kubectl rollout undo` hoặc “recreate Pod” như phương pháp mặc định nếu revision/image vẫn dễ bị khai thác.
7. Kiểm chứng readiness/availability **cùng** image integrity, least privilege, RBAC, NetworkPolicy, Secret rotation và runtime detection.
8. Viết các corrective/preventive actions (CAPA) có owner, hạn, tiêu chí kiểm thử và bằng chứng đóng.
9. Thực hành hai lab **không dùng mã độc, không Internet egress**, mô phỏng cấu hình sai rồi xác nhận phục hồi an toàn trên Docker/Kubernetes thử nghiệm.
10. Lập runbook tái triển khai, canary/rollback, xử lý data consistency, thông báo và post-incident review.

**Phạm vi và an toàn:** chỉ thực hành trên Docker host hoặc Kubernetes namespace lab được cấp phép, dùng marker văn bản giả và images công khai đã kiểm tra. Không tạo Pod privileged, không thu Secret production, không tắt monitoring/PSS để làm lab đạt. Nếu phát hiện sự cố thật, follow incident commander và runbook; không tự xoá Pod/disk/node trước khi bảo toàn evidence và đánh giá containment.

## 2. Chu trình quản trị sự cố: không chỉ dừng ở recovery

Theo hướng NIST SP 800-61 Rev. 3 (2025) tích hợp với NIST CSF 2.0, các hoạt động **Detect → Respond → Recover** gắn chặt với chuẩn bị, quản trị, xác định rủi ro, bảo vệ và **cải tiến liên tục**. Đây là vòng lặp, không phải đường thẳng không thể quay lại.

```mermaid
flowchart TD
  A["Detect: alert / symptoms"] --> B["Triage: xác minh sự kiện và phạm vi"]
  B --> C{"Thiệt hại đang tiếp diễn?"}
  C -->|"Có"| D["Containment ngay theo IR authority"]
  C -->|"Chưa thấy / trong cửa sổ cho phép"| E["Bảo toàn bằng chứng dễ mất"]
  D --> E
  E --> F["RCA: timeline, giả thuyết, bằng chứng"]
  F --> G["Eradication: loại bỏ foothold/credential misuse"]
  G --> H["Recovery: image/node/data/traffic sạch"]
  H --> I{"Security + service validation đạt?"}
  I -->|"Không"| F
  I -->|"Có"| J["Post-incident review / CAPA / rule updates"]
  J --> K["Prevent, Detect, Respond improvements"]
  K --> A
```

**Lưu ý thứ tự:** với exfiltration đang xảy ra, có thể containment trước full acquisition; ghi lại quyết định và evidence dự kiến mất. Tại thời điểm RCA, một giả thuyết chưa được chứng minh phải giữ trạng thái **chưa kết luận**, không điền nguyên nhân cho đủ postmortem.

## 3. Các thuật ngữ thường bị nhầm

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Alert / detection | Sensor quan sát điều gì? | Process `sh` mới trong app container |
| Tình trạng/symptom | Điều gì khách hàng hoặc hệ thống cảm nhận? | API 5xx, error rate tăng |
| Trigger | Sự kiện ngay trước thay đổi trạng thái | Release mới, request lạ, token được sử dụng |
| Proximate cause | Cơ chế trực tiếp tạo symptom | App thực thi command từ input không được kiểm tra |
| Underlying root cause | Tại sao cơ chế đó được cho phép tồn tại? | Validation/parameterization sai; thư viện có CVE chưa vá |
| Contributing factor | Điều gì làm xác suất/tác động lớn hơn? | ServiceAccount rộng; egress allow-all; image chứa shell |
| Systemic cause | Lỗi quy trình/thiết kế kiểm soát | CI thiếu dependency gate; exception admission không expiry |
| Impact | Phạm vi thiệt hại đã quan sát và có thể xảy ra | Một token có thể bị đọc; chưa xác minh exfil |
| Containment | Ngăn lạm dụng tiếp diễn | Hạn chế network, revoke token, isolate node |
| Eradication | Loại bỏ cơ chế/foothold bị chiếm | Fix code, rebuild image, thay node tin cậy |
| Recovery | Khôi phục dịch vụ an toàn và dữ liệu đáng tin | Canary image digest mới, kiểm tra authz/data |
| Preventive action | Làm giảm khả năng tái diễn | Admission verify signatures, test deny egress |

“Nguyên nhân gốc rễ” không nhất thiết chỉ có một. Một sự cố nhiều tầng có thể có **chuỗi điều kiện cùng cần thiết**; việc quy mọi thứ thành “lỗi con người” hoặc “thiếu quy trình” không chỉ ra kiểm soát cụ thể cần sửa.

## 4. Tình huống mẫu xuyên suốt bài: shell lạ trên API

*Đây là tình huống giả định, mọi IOC/IDs chỉ để học, không phải dữ liệu từ hệ thống thật.*

Một API đặt hàng có những dấu vết:

- 13:02 UTC: rollout image `registry.example.invalid/orders@sha256:REPLACE_WITH_VERIFIED_DIGEST`.
- 13:05 UTC: ứng dụng ghi nhiều lỗi parse input.
- 13:07 UTC: sensor báo một process shell có parent là app server.
- 13:07:15 UTC: process mở connection đến endpoint ngoài allowlist.
- 13:08 UTC: egress flow cho thấy transfer outbound; **không rõ payload** do TLS.
- 13:09 UTC: API audit không có `pods/exec` cho Pod đó trong window đã tìm.
- 13:12 UTC: đội trực áp network containment và bắt đầu thu evidence.
- 13:16 UTC: phát hiện ứng dụng chạy package version có advisories liên quan input handling; chưa chứng minh đó là đường khai thác.
- 13:18 UTC: xác định ServiceAccount token được mount nhưng RBAC chỉ cho `get configmaps`; cần kiểm tra cloud/database credential riêng.

**Hai điểm quan trọng:** Không có `pods/exec` audit **không chứng minh** RCE; có thể audit thiếu hoặc shell bắt nguồn từ app/sidecar. CVE match **không chứng minh** attacker đã dùng CVE; cần process ancestry, request context, stack trace và bằng chứng xác nhận đường dữ liệu.

### 4.1. Kết luận đúng kiểu evidence-driven

> **Giả thuyết H1:** ứng dụng xử lý input không an toàn dẫn tới shell child process.  
> **Bằng chứng ủng hộ:** process parent là app; request lỗi ngay trước event; có dependency dễ tổn thương.  
> **Bằng chứng phản bác/chưa đủ:** chưa có stack trace/request reproduction an toàn; không loại trừ command được app gọi hợp lệ.  
> **Độ tin cậy:** sơ bộ, cần xác minh bằng code review, staging reproduction và đối chiếu image digest.

Không viết “H1 confirmed” chỉ vì vài IOC trùng thời gian; RCA phải phân biệt **observed facts**, **inference** và **unknown**.

## 5. Bắt đầu RCA bằng phạm vi, timeline và danh tính bất biến

Thu trước khi artifacts bị xoá/rotate, theo quyền đã được cấp:

| Evidence class | Khóa định danh | Tại sao quan trọng |
| --- | --- | --- |
| Cluster/namespace | Cluster context/ID, namespace | Tránh nhầm cluster |
| Pod | Namespace/name **và Pod UID** | Pod thay thế có UID khác |
| Container | Container name, full container ID, imageID/digest | Container restart tạo ID mới |
| Node/CRI | Node, kernel, runtime/handler/version | Xác định blast radius và telemetry coverage |
| Workload | Deployment, ReplicaSet, Job và owner UID | Xem controller/revision/change |
| Source/build | Commit, pipeline run, builder identity, SBOM, provenance | Đối chiếu nguồn image |
| Registry | Digest, signature, tag history/promotion | Tag có thể thay, digest xác định bytes |
| Identity | ServiceAccount, external IAM/DB role | Đánh giá credential reach |
| Storage | PVC/PV/CSI handle, emptyDir, secret mounts | Kiểm tra data impact và forensic needs |
| Network | Pod IP, Service, egress proxy/CNI flows | Correlate destinations |
| Audit | Kubernetes audit ID/principal/time, EDR alert ID | Nối hành vi API và process |
| Time | UTC source time + collector lag/clock offset | Tránh nhân quả sai do lệch đồng hồ |

**Giữ raw evidence trong kho riêng hạn chế quyền** và hash theo quy trình chain of custody. Pod JSON, `docker inspect`, env, argv và logs có thể chứa tokens/PII; không dán nguyên output vào ticket/chat.

## 6. Timeline: diễn biến từ các đồng hồ khác nhau

Một timeline tốt không chỉ sắp xếp timestamps; phải có **source, độ tin cậy và độ trễ ingestion**:

| UTC event time | Source | Quan sát | Mức chắc chắn |
| --- | --- | --- | --- |
| 13:02:03 | Kubernetes Deployment audit | Pod template/image reference bị thay | Quan sát API, chờ đối chiếu imageID |
| 13:05:11 | Application log | 500 response do parse error | Quan sát ứng dụng, log có thể thiếu |
| 13:07:02 | Falco/EDR | Child `sh` sinh từ app process | Quan sát kernel/agent nếu healthy |
| 13:07:16 | CNI/proxy | Outbound TCP tới remote IP | Biết kết nối, không biết TLS payload |
| 13:09:00 | Kubernetes audit search | Không thấy exec event trong khoảng query | Không khẳng định event không tồn tại |
| 13:12:20 | Change/audit log | Network containment được áp | Quan sát control-plane, chưa bảo đảm CNI đã enforce |
| 13:14:00 | Forensic manifest | Pod UID/container/image digest đã lưu | Thông tin sau containment, phải ghi thời điểm |

### 6.1. Phân biệt bốn loại thời gian

- **Event time:** khi action thật xảy ra theo clock nguồn.
- **Collection time:** khi agent/API thu event.
- **Ingestion time:** khi SIEM nhận event.
- **Analysis time:** khi analyst xem/ra kết luận.

Không tự thay raw timestamps cho “khớp timeline”; giữ bản gốc, thêm normalized UTC/clock offset ở bản phân tích. Nếu sensor dropped events, cloud audit export trễ hoặc logs rotated, timeline có gaps và phải ghi.

## 7. Xây giả thuyết cạnh tranh, không điều tra theo một câu trả lời có sẵn

Với alert shell + egress, thử ít nhất các nhánh:

| Giả thuyết | Bằng chứng sẽ ủng hộ | Bằng chứng giúp bác bỏ |
| --- | --- | --- |
| H1: lỗi app dẫn tới RCE | Child process từ app, request/call path phù hợp, reproduction staging | Shell theo approved app task và không có vulnerable path |
| H2: operator dùng `kubectl exec` hợp lệ | API audit có identity/ticket, Pod UID/command/window khớp | Không có phê duyệt; process parent không hợp |
| H3: CI/CD/image supply chain bị sửa | Image digest không khớp approved artifact, provenance bất thường | Verified signature/provenance, reproducible build hợp lệ |
| H4: cron/maintenance trong container | Command/parent/schedule được document | Process chạy ngoài schedule, từ app server |
| H5: Secret/token bị lạm dụng để gọi API | IAM/API audit, token scope/destination | Role không có quyền và không có call tương ứng |
| H6: node/runtime compromise | Host/CRI/EDR events bất thường, Pods cùng node bị tác động | Chỉ có app event, node telemetry healthy; vẫn chưa đủ loại trừ |
| H7: telemetry false positive | Test reproducible benign pattern, event parser/field mismatch | Independent process/network evidence xác nhận |

Mỗi giả thuyết cần **owner, test an toàn, status** (supported/refuted/inconclusive) và điều gì sẽ làm thay đổi kết luận. Một chuyên gia không nên “chứng minh” hypothesis bằng cách chạy payload trên production Pod; reproduction phải ở môi trường biệt lập.

## 8. Phân tích chuỗi nhân quả bằng causal graph và “5 Whys” có giới hạn

```mermaid
flowchart TD
  A["User input không được xử lý an toàn"] --> B["App tạo process không dự kiến"]
  C["Thư viện lỗi hoặc code review gap"] --> A
  D["CI thiếu security regression"] --> C
  B --> E["Shell + outbound network"]
  F["Egress allow-all"] --> E
  G["Mounted credential scope rộng"] --> H["Nguy cơ lộ credential"]
  E --> H
  I["Sensor phát hiện chậm"] --> J["Thời gian exposure kéo dài"]
  E --> I
```

Ví dụ hỏi “Tại sao?”:

1. Tại sao có outbound connection lạ? Process ngoài baseline khởi chạy.
2. Tại sao process đó được spawn? Ứng dụng có execution path bị lạm dụng — **giả thuyết**.
3. Tại sao path đó tồn tại trong release? Input validation/command invocation hoặc dependency vulnerability — cần code diff và reproduction.
4. Tại sao CI không chặn? Thiếu test/scan gate hoặc exceptions bị bỏ qua — đối chiếu pipeline logs/policy.
5. Tại sao hậu quả có thể lớn? Egress/Secret access và runtime policy không giới hạn đủ.

**Không ép đủ 5 lần để tìm “lỗi cá nhân”.** Khi đi đến chỗ không còn bằng chứng, dừng và ghi UNKNOWN. RCA có thể là một fault tree nhiều nhánh; nếu sensor thiếu hoặc logs bị mất, mức độ tin cậy phải giảm.

## 9. Phân loại nguyên nhân: trigger, exploit, blast-radius, detection gap

Một RCA hữu ích phải trả lời bốn câu độc lập:

1. **Entry/trigger:** điều kiện hoặc đường nào đưa hành vi ngoài ý muốn vào runtime? (input, image, debug exec, token, node).
2. **Execution mechanism:** privilege/process/call path nào thực thi hoạt động? (child shell, downloader, API action).
3. **Blast radius:** identity, egress, mounts, RBAC/host access nào làm tăng tác động?
4. **Detection/response gap:** tại sao chúng ta phát hiện muộn hoặc không chặn sớm? (rule missing, sensor unavailable, logs delay, owner không rõ).

Một bản fix chỉ chặn trigger có thể không giảm impact nếu attacker có đường khác. Một policy chỉ chặn egress có thể không khắc phục RCE. Một sensor mới phát hiện shell chỉ cải thiện detection, **không** vá lỗ hổng execution.

## 10. Mức độ tin cậy: không “chốt RCA” bằng suy đoán

Sử dụng phân hạng nội bộ:

| Nhãn | Ý nghĩa | Cho phép kết luận |
| --- | --- | --- |
| **OBSERVED** | Có raw event/object, checksum/source/time phù hợp | Sự kiện được quan sát |
| **CORROBORATED** | Nhiều nguồn độc lập hoặc reproduction an toàn xác nhận | Giả thuyết được củng cố mạnh |
| **PROBABLE** | Bằng chứng gián tiếp nhất quán, còn khoảng trống | Lý do tin tưởng có điều kiện |
| **POSSIBLE** | Khả năng phù hợp nhưng chưa kiểm chứng | Hướng điều tra, không là sự thật |
| **REFUTED** | Bằng chứng đáng tin mâu thuẫn | Không còn ưu tiên nếu không có dữ liệu mới |
| **UNKNOWN** | Thiếu coverage hoặc evidence | Không được tự điền lời giải |

Ghi rõ **nguyên nhân sự cố**, **điều kiện hỗ trợ** và **hạn chế kết luận** trong cùng một báo cáo. Nếu còn nghi node/credential compromise, “dịch vụ đã khôi phục” không đồng nghĩa “đã loại trừ toàn bộ xâm nhập”.

## 11. Bảo toàn bằng chứng trước hành động khắc phục

RCA cần evidence còn nguyên và có xuất xứ. Trước `docker rm`, `kubectl delete pod`, `rollout restart`, node reimage hoặc xóa registry tag:

- Ghi UTC, asset IDs, Pod UID/full container ID, imageID/digest, node, runtimeClass và ownerReferences.
- Lưu Pod/Deployment/ReplicaSet status/spec, current/previous logs, events, audit references, EDR/Falco, network flows.
- Xác định writable layer, `emptyDir`, PVC/CSI snapshots, external stores và registry artifact retention.
- Nếu cần memory/process/socket acquisition, giao operator forensic đủ quyền; không tự debug privileged/hostPath.
- Thu bản gốc vào encrypted restricted evidence store, kiểm tra checksums và ghi investigator actions.
- Với tấn công đang exfiltrate/phá hoại, containment có thể đi trước full acquisition; incident commander ghi rõ lý do.

**Không** dùng `docker commit`, `kubectl cp` hay image save làm “snapshot toàn bộ container”; chúng không thu RAM, toàn bộ network state hoặc mọi volumes. Trong giai đoạn phục hồi, giữ original evidence; dùng bản sao để phân tích.

## 12. Đầu ra tối thiểu của RCA trước khi quyết định recovery

Một RCA sơ bộ đủ để quyết định recovery cần:

- **Known facts:** quan sát nào đã được xác minh, từ nguồn nào, ngày giờ nào.
- **Scope:** workload, tenants, image digests, node(s), credentials và data stores liên quan.
- **Threat state:** còn truy cập trái phép/foothold hay không? Có dấu hiệu exfil/host access không?
- **Hypotheses:** những nguyên nhân khả dĩ, thử nghiệm chưa làm và owner.
- **Containment:** actions đã thực hiện, tác động lên service và bằng chứng.
- **Clean recovery source:** image/digest, source/build provenance, backup/snapshot được kiểm tra.
- **Credential plan:** danh sách cần rotate/revoke, issuer, blast radius và dependency owner.
- **Validation gates:** security, dữ liệu và SLO trước khi phục hồi traffic.
- **Residual risk:** điều gì chưa xác minh; ai chấp nhận rủi ro tạm thời.
- **Next update:** mốc báo cáo/owner, không tự đặt thời hạn nếu sự cố thực chưa có quyết định.

Đừng chờ RCA “100% chắc chắn” mới khôi phục khi hệ thống đang ngừng hoạt động lâu; có thể thực hiện recovery có giới hạn trên nguồn sạch song song với điều tra, với approval và rollback. Nhưng **không** tuyên bố eradication đã thành công khi root cause vẫn UNKNOWN.


## 13. Chọn containment theo rủi ro, không theo phản xạ “xóa Pod”

Trước recovery, đánh giá hoạt động gây hại có đang tiếp diễn không. Nếu có exfiltration, phá hoại, cloud credential misuse hoặc node breakout, containment theo quyền incident commander có thể ưu tiên trước khi thu memory. Ghi quyết định, UTC time, đối tượng chịu tác động và evidence có thể mất.

| Tình trạng | Phương án có thể phù hợp | Điều phải kiểm chứng |
| --- | --- | --- |
| API bị RCE và egress lạ | Giới hạn egress/CNI policy, tách traffic hoặc isolate Pod | CNI thực sự enforce; NetworkPolicy YAML chưa đủ |
| Credential có thể bị lấy | Revoke/rotate IAM, database, API token tại issuer | Token/sessions cũ đã hết hiệu lực |
| Image digest nghi bị tamper | Chặn deploy/promotion từ artifact đó | Các Pods cũ vẫn đang chạy digest nào |
| Node có hostPath/CRI socket/privileged breach | Cordon/isolate/reprovision node qua operator | Cordon không dừng các Pods hiện có |
| Stateful service bị sửa dữ liệu | Hạn chế writes, snapshot/restore theo DBA | Backup nào sạch, transaction consistency |
| Không rõ nguyên nhân, service critical | Clean revision canary với restrictions và theo dõi | Không dùng lại image hoặc credential bị nghi lộ |

**Cordon, drain, scale, stop và delete không đồng nghĩa:** `kubectl cordon` chỉ hạn chế scheduling mới; `kubectl drain` có thể evict Pod/mất `emptyDir`; scale Deployment về 0 terminate tất cả Pods; `docker stop` làm mất volatile process state; `kubectl delete pod` có thể kích controller tạo lại phiên bản dễ tổn thương.

### 13.1. Network containment có điều kiện

Một NetworkPolicy áp vào API server không tự chứng minh Windows/Linux CNI đã chặn luồng; existing TCP sessions, DNS và policy implementation khác nhau. Cần kiểm chứng positive (luồng hợp lệ vẫn hoạt động) và negative (đích cần chặn thực sự không kết nối được), phối hợp CNI/proxy/VPC telemetry. Không thay policy production thử nghiệm tùy tiện.

## 14. Recovery không đồng nghĩa rollback hoặc restart

Trước khi chọn chiến lược, trả lời:

1. **Khôi phục từ nguồn nào đáng tin?** Image digest, builder/source/provenance, node pool và backup được xác minh.
2. **Khôi phục lớp nào?** Stateless app, database/PVC, IAM/Secrets, egress, node, cluster hay toàn bộ dịch vụ?
3. **Vì sao nguồn đó sạch?** Signature, scan/advisories, patch, backup validation, identity state và incident evidence.
4. **Đo điều gì để xác nhận?** Readiness, HTTP/transaction/SLO, negative security tests, runtime telemetry, dữ liệu và credentials.
5. **Nếu thất bại, trở về đâu?** Một clean revision hoặc failover đã kiểm chứng, **không** revision bị chiếm.

| Phương án | Dùng khi | Rủi ro không giải quyết |
| --- | --- | --- |
| Restart process/container | Lỗi vận hành thoáng qua không liên quan compromise | Không vá CVE/rotation |
| Recreate Pod cùng image | Phục hồi desired state tạm | Có thể tái diễn RCE và làm mất evidence |
| Roll back Deployment | Revision trước đã **được xác minh an toàn** | Revision cũ vẫn có thể bị lỗ hổng |
| Rebuild image sạch | Root cause ở app/dependency/build | Cần verify provenance và canary |
| Reprovision node | Nghi kernel/CRI/host compromise | Cần bảo toàn node evidence và rotate keys |
| Restore data | Data bị sửa/xóa | Backup có thể đã bị nhiễm hoặc không nhất quán |
| Rotate/revoke token | Credential có thể bị lộ | Có thể gây outage nếu consumer chưa cập nhật |
| Cluster clean-room recovery | Control-plane trust không còn | Identity, data, policy và migration phức tạp |

**Không tăng replicas như cách “eradicate”**: controller chỉ tạo thêm bản sao của cùng image/config nếu chưa sửa. Cũng không dùng Docker `commit` từ container nghi bị chiếm làm artifact “sạch”.

## 15. Docker: thu evidence, rồi khôi phục từ image sạch

### 15.1. Các lệnh đọc-only trước khi thay đổi container

```bash
docker context show
docker ps --no-trunc
docker inspect --format '{{.Id}} {{.Image}} {{.State.Status}}' CONTAINER_NAME
docker logs --timestamps CONTAINER_NAME
docker diff CONTAINER_NAME
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME
```

Chạy qua operator được cấp quyền trên Docker context đúng; `docker inspect` đầy đủ có thể chứa env/secret. Logs phụ thuộc logging driver và rotation. `docker diff` chỉ liệt kê paths đổi trong writable layer, **không bao gồm** nội dung named volume hoặc memory.

### 15.2. Playbook Docker recovery

1. Ghi container ID/imageID/digest, logs, network, volumes, runtime state trước cleanup nếu an toàn.
2. Phân loại writable layer, named volume, bind mount, tmpfs và data store cần bảo toàn.
3. Rebuild/pull từ source/build runner tin cậy, verify digest/signature/provenance/SBOM và relevant CVE fixes.
4. Không dùng `docker commit`/`docker export` làm forensic snapshot hoàn chỉnh hoặc clean release.
5. Triển khai **container mới** với non-root, drop ALL, no-new-privileges, read-only rootfs nếu app hỗ trợ.
6. Chỉ attach data volumes đã qua integrity review, không tự gắn host sockets/bind mounts nhạy cảm.
7. Cấp token/Secrets được kiểm soát ở issuer; rotate bản cũ nếu nghi bị đọc.
8. Test chức năng, dữ liệu, positive/negative network permissions và event sensor.
9. Giữ old evidence theo retention/legal hold; dọn old containers/volumes chỉ theo approval.

### 15.3. Lệnh hardening **minh họa lab**, không phải phục hồi production

```bash
docker run --rm --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  busybox:1.36.1 \
  sh -c 'echo IR010_HARDENING_CHECK'
```

Lệnh dùng image BusyBox phục vụ lab và không có network; production cần pin image digest được xác minh, allow network dependencies cần thiết, liveness/readiness probes, access control và signoff.

## 16. Kubernetes Deployment: revision và rollout theo trạng thái thật

Kubernetes Deployment controller quản lý ReplicaSets/Pods. Các lệnh read-only cơ bản:

```bash
NS="example-namespace"
APP="example-deployment"

kubectl -n "$NS" get deployment "$APP" -o wide
kubectl -n "$NS" rollout history deployment/"$APP"
kubectl -n "$NS" get replicasets -l app="$APP" -o wide
kubectl -n "$NS" describe deployment "$APP"
kubectl -n "$NS" get pods -o wide -l app="$APP"
```

**Lưu ý:** label `app="$APP"` chỉ là ví dụ; thực tế phải đọc `spec.selector`/ownerReferences. `rollout history` cho biết revisions Kubernetes còn giữ, **không** tự chứng minh revision nào an toàn; image digest/PodSpec/policy của revision cần được đối chiếu.

### 16.1. Pause/resume và undo khác nhau

- `kubectl rollout pause deployment/NAME` tạm dừng rollout thay đổi Pod template mới; Pods đang chạy tiếp tục phục vụ.
- `kubectl rollout resume deployment/NAME` cho phép rollout sau khi template changes đã review.
- **Không thể thực hiện rollback một Deployment đang paused** trước khi resume, theo tài liệu Kubernetes.
- `kubectl rollout undo deployment/NAME --to-revision=N` có thể dùng với revision đã **được chứng minh sạch**, nhưng revision vẫn giữ image/cấu hình cũ; không tự loại bỏ RCE hoặc credential leak.
- Nếu Deployment bị quản lý GitOps, thay đổi trực tiếp có thể bị reconciler ghi đè; cần patch nguồn khai báo đáng tin và coordinated change.

### 16.2. Mẫu quy trình operator-reviewed, KHÔNG chạy trực tiếp

```text
1. Lưu audit/Pod UID/Deployment revision và xác minh incident scope.
2. Chuẩn bị image digest mới đã được sign/verify/provenance và scan.
3. Thử admission/policy tests với manifest mới ở staging.
4. Approve change và đưa manifest mới vào GitOps source.
5. Canary nhỏ với readiness/startup/liveness tests và egress restrictions.
6. Theo dõi rollout status, availableReplicas, new ReplicaSet,
   request errors/latency, runtime alerts, credential/DB behavior.
7. Nếu fail, dừng promotion và quay về một source đã xác minh sạch;
   KHÔNG blindly undo về revision chứa vulnerability.
8. Sau security+service validation đạt, phục hồi traffic dần
   và kết thúc containment theo approval.
```

**Không** xem rollout status thành công tương đương security validation; Kubernetes chỉ báo điều kiện triển khai/readiness mà nó biết.

## 17. Readiness, liveness, startup probe và vì sao chúng không bảo đảm an toàn

- **Readiness probe:** Pod/container có sẵn sàng nhận traffic không; failure làm Pod rời EndpointSlice/Service routing theo cơ chế controller, không stop process.
- **Liveness probe:** khi fail đủ threshold có thể restart container; đặt sai gây restart loops và mất volatile evidence.
- **Startup probe:** cho ứng dụng khởi động lâu, trì hoãn liveness/readiness checks trong giai đoạn startup khi cấu hình.
- **Deployment availability:** Pod Ready đủ theo minReadySeconds, replicas/strategy; không tự biết Secret bị lộ hoặc attacker còn foothold.
- **Functional health:** API contract, data correctness, downstream dependency, error budget, transaction safety.
- **Security health:** image digest/policy/identity/egress/detection/node provenance, không chỉ HTTP 200.

### 17.1. Bẫy của liveness trong incident

Một container bị liveness restarts liên tục có thể mất process/file state và local logs cũ bị rotate. Khi điều tra, lấy `restartCount`, current/previous logs và node events; không tự disable liveness trên production mà không có incident commander. Recovery phải chỉnh probe/bug đúng nguyên nhân, không “che” symptoms bằng tăng timeout vô hạn.


## 18. PDB, HPA, traffic routing và availability trong recovery

**PodDisruptionBudget (PDB)** giới hạn một số eviction tự nguyện qua Eviction API, nhưng **không bảo vệ** trước mọi deletion/rollout. Theo Kubernetes docs, trực tiếp xóa Pod/Deployment có thể bypass PDB; Deployment rolling upgrades có cơ chế availability riêng (strategy, maxUnavailable/maxSurge).

Điều cần kiểm tra:

- `replicas` desired và `availableReplicas` thật, không chỉ Pod phase Running.
- PDB/eviction rules; có bao nhiêu replicas cần giữ để phục vụ?
- HPA tự tăng/giảm replicas dựa metrics; hiểu ảnh hưởng đến canary/rollback.
- Service/EndpointSlice/gateway routing, ingress, load balancer weights và session affinity.
- Availability zone/anti-affinity/spread constraints; tránh khôi phục mọi replica trên một node nghi compromised.
- Connection draining/graceful termination và migration của long-lived sessions.
- Nếu jobs/stateful workers: idempotency, at-least-once retries, queue offsets và dedupe.
- Cloud queue/backlog, database write availability, client retry storm và resource quota.

**Tránh:** `kubectl delete pods --all`, scale toàn bộ Deployments xuống 0 hoặc `drain` node chưa có kế hoạch trong incident multi-tenant.

## 19. PVC, StatefulSet và tính nhất quán dữ liệu

Đối với dịch vụ stateful, image sạch nhưng gắn lại dữ liệu đã bị chỉnh vẫn có thể tiếp tục có vấn đề bảo mật.

| Dữ liệu/tầng | Điều phải xác minh |
| --- | --- |
| PostgreSQL/MySQL/SQL Server | Transaction log/WAL, backups, point-in-time recovery, schema migration, data integrity |
| Object storage | Object versions, access logs, signed URLs/keys, retention/immutability |
| Queue/stream | Consumer offsets, replay duplicates, poison messages, backlog |
| PVC/CSI volume | Snapshot class/backend ID, ReadyToUse, filesystem vs app consistency, reclaim policy |
| `emptyDir` | Mất theo Pod lifecycle; không coi là backup |
| Docker named volume/bind mount | Có thể sống ngoài container nhưng bị ghi/xóa bởi process khác |
| ConfigMap/Secret volumes | Runtime projections có thể update; credentials cần revoke tại issuer |
| External cache | Cache poisoning, TTL, stale credentials và consistency |

### 19.1. Khi nào restore backup?

- Chỉ restore từ **recovery point đã đánh giá không bị sửa**, với owner/DBA approval.
- Cần đánh giá RPO (mức mất dữ liệu cho phép) và RTO (thời gian khôi phục), giao dịch sau snapshot và data reconciliation.
- Snapshot crash-consistent không tự là application-consistent; cần WAL/transaction recovery tests trong môi trường biệt lập.
- Thực hiện migration/restore rehearsal, check schema compatibility với image đã vá.
- Nếu nghi ransomware/tampering, xác minh hashes, audit trails và logical constraints — không chỉ Pod Ready.
- Không attach raw production snapshot vào Pod debug không hạn chế quyền hoặc tải dữ liệu khách hàng về laptop cá nhân.

## 20. Credentials, Secrets và ServiceAccount: xóa Pod không thu hồi quyền

Nếu attacker đã đọc Secret, token hoặc key, việc tạo Pod mới **không** làm credentials cũ mất hiệu lực:

1. Lập danh sách identities: Kubernetes ServiceAccount projected token, database/password, cloud STS/IAM, TLS/private key, API key, signing/deploy keys, registry auth, gMSA/AD nếu Windows.
2. Xác định issuer, audience/scope, expiration/revocation mechanism và downstream consumers.
3. Thu hẹp RBAC/IAM/network theo least privilege trước khi/đồng thời rotation theo risk.
4. Revoke/rotate tại **issuer/provider**, không chỉ delete Kubernetes Secret object.
5. Cập nhật secret backend và deploy consumers ở revision mới, kiểm chứng credential thực đã dùng.
6. Theo dõi mọi attempt sử dụng **credential cũ** sau rotation tại authorization service.
7. Đảm bảo ứng dụng không in Secrets qua env/debug/argv/logs và không bake vào image layers.
8. Ưu tiên short-lived credentials/workload identity khi platform hỗ trợ.
9. Rà volume snapshots, backups, CI logs, support bundles và telemetry có thể đã copy credentials.
10. Lưu nhật ký rotation, impact lên availability và owner; không dán giá trị bí mật vào incident ticket.

### 20.1. Rotation có thể gây downtime

Ví dụ database password cũ được nhiều Pods dùng: revoke toàn bộ ngay có thể gây 5xx. Khi risk cho phép, kế hoạch có thể gồm **dual-validity window** ngắn được kiểm soát, rollout consumers dùng credential mới, xác nhận rồi revoke old credential. Nếu đã thấy exfil/misuse, incident commander có thể chọn revoke ngay dù ảnh hưởng availability; ghi quyết định và kiểm chứng bản cũ thực sự bị chặn.

## 21. Image trust và supply-chain RCA

Nếu image digest triển khai không khớp artifact đã build/phê duyệt:

- So actual Pod `status.containerStatuses[*].imageID`, registry digest và CI artifact ID.
- Đối chiếu source commit, runner/builder identity, immutable inputs, lockfiles, build args và quyền release.
- Verify image signature identity, provenance attestation và SBOM **theo digest**, không chỉ mutable tags.
- Kiểm tra registry audit/promotion, retention, tag override, IAM push/delete và mirrors.
- Scan CVEs của base image/dependencies; phân biệt “có CVE” với “CVE được khai thác trong incident”.
- Nếu nghi builder/signing key bị chiếm, thay trust root/pipeline **trước** khi ký lại image sạch; chữ ký từ key bị compromise không đáng tin.
- Rebuild từ source đáng tin trên builder cách ly, pin digest và áp admission verification.
- Viết negative test sao cho image unsigned/unknown provenance/bad digest **bị chặn**, không chỉ warning CI.

**Không** xem “image scan 0 Critical”, `:latest` hoặc tag vừa push là đủ chứng minh integrity. Image đã ký vẫn có thể chứa code sai hoặc credential bị lạm dụng.

## 22. Node compromise và trust boundary

Nếu nghi kernel escape, hostPath, CRI socket, privileged container, Windows HostProcess hoặc runtime vulnerability:

- Xem node và các Pods cùng node trong blast radius, không chỉ namespace app.
- Preserve host/CRI/EDR evidence qua platform forensic, không tự tạo privileged debug Pod.
- Cordon chỉ ngăn scheduling mới; không tự dừng malicious process hoặc thu RAM.
- Phối hợp operator isolate/reimage node từ node OS image tin cậy; patch kubelet/CRI/CNI/kernel.
- Rà kubelet identity, CSI secrets, cloud instance role, runtime socket, image cache, local node credentials và logs.
- Không schedule restored Pods lên node chưa tái lập trust; dùng clean pool với labels/taints platform quản trị.
- Khi nghi control plane compromise, phục hồi cluster/etcd/certificates/admission/audit có phạm vi **khác** app recovery.
- Sandbox runtime gVisor/Kata và Windows có guest/host telemetry khác nhau; đừng suy isolation chỉ qua RuntimeClass name.

Quyết định phục hồi node/cluster là trách nhiệm platform operator được ủy quyền, không thực hiện trong lab.

## 23. NetworkPolicy: kiểm tra enforcement thực, không chỉ YAML

- Inventory các dependencies thật sự cần: DNS, service mesh, API, database, CIDR/domains/ports.
- Giới hạn egress/ingress theo least privilege, kết hợp mTLS/identity và cloud firewall khi cần.
- Xác minh CNI/NetworkPolicy support theo Linux/Windows runtime và traffic class.
- Test **positive** TCP/HTTP tới endpoint được phép và **negative** tới đích bị deny.
- Đối chiếu CNI/proxy/VPC flow logs trước/sau containment, bao gồm existing sessions và NAT.
- Không diễn giải encrypted TLS flow metadata như plaintext hoặc kết luận exfil chỉ vì outbound connection.

Ví dụ policy **chỉ để review/lab**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-egress
  namespace: ir010-lab
spec:
  podSelector:
    matchLabels:
      app: ir010-recovery-lab
  policyTypes:
    - Egress
  egress: []
```

Policy này chọn Pods mang label app tương ứng, deny **egress** khi CNI enforce. Nó không tự deny ingress, không cô lập hostNetwork traffic theo mọi runtime, và có thể chặn DNS/downstream dependencies nếu áp sai. Không copy vào production khi chưa đánh giá routing và impact.

## 24. Phục hồi theo các cổng kiểm định

| Gate | Nội dung | Bằng chứng tối thiểu |
| --- | --- | --- |
| G0: Decision | Scope, severity, incident commander và approval | Triage/containment decision với UTC |
| G1: Preserve | Evidence trọng yếu thu hoặc có lý do chưa thu | IDs, timestamps, hashes, audit/EDR references |
| G2: Trusted source | Image, node, data, backup và credential đủ tin cậy | Digest/provenance, patch, restore/issuer verification |
| G3: Policy | Ngăn đường tấn công cũ/giới hạn blast radius | Admission, RBAC, egress, Secret controls + negative tests |
| G4: Canary | Phần nhỏ workload khỏe, không phát hiện tái nhiễm | Readiness, transactions, runtime telemetry |
| G5: Progressive | Replica/traffic tăng có kiểm soát | SLO guardrails và rollback target sạch |
| G6: Closure | RCA, CAPA, communication và residual risks | Postmortem/test results/owners |

Gate UNKNOWN không tự được chuyển thành PASS. Incident commander có thể cấp ngoại lệ thời hạn ngắn nếu cần phục hồi khẩn, nhưng phải nêu residual risk, compensating controls và trách nhiệm theo dõi.


## 25. Bộ lab: mô phỏng RCA và recovery không dùng mã độc

Các lab A–H chỉ mô phỏng một **lỗi cấu hình APP_MODE** khiến app không khỏe. Chúng **không** mô phỏng RCE, exfiltration, Secret theft, container escape hay malware. Mục đích là thực hành quy trình:

```mermaid
flowchart LR
  A["Simulated symptom: bad configuration"] --> B["Collect logs/metadata trước thay state"]
  B --> C["RCA: wrong APP_MODE"]
  C --> D["Apply fix + non-root/hardening"]
  D --> E["Check readiness + policy + evidence"]
  E --> F["Postmortem + preventive regression tests"]
```

### 25.1. Những điều kiện phải đáp ứng

- Docker lab trên **Linux Docker engine được phép**; Kubernetes lab trên namespace **mới chỉ dùng cho học viên**.
- Kiểm tra `docker context show` và `kubectl config current-context` trước mọi lệnh thay đổi state.
- Không có secrets thật, không tạo privileged/hostPath/hostNetwork Pods, không sửa node hoặc security agents.
- Image BusyBox `busybox:1.36.1` chỉ là **ví dụ lab**, production phải pin/verify digest và provenance; image có thể cần được pull từ registry theo policy.
- Chỉ ghi marker giả như `IR010_BAD_CONFIG`, `IR010_READY` trong logs; không gọi Internet từ containers (Docker dùng `--network none`).
- Không chạy trên shared production daemon/namespace; nếu quyền create/exec thiếu, đánh dấu **NOT_RUN**.
- Không để `kubectl set env`/`kubectl delete` trỏ sai context; owner phải xác nhận tên, namespace và object UID.
- Không sửa chính sách PSS để làm demo hoạt động, không tự cấp cluster-admin.

### 25.2. Các loại kết quả

| Trạng thái | Ý nghĩa |
| --- | --- |
| `PASS` | Có output/evidence đúng oracle và đúng asset lab |
| `FAIL` | Hành vi thực được phép kiểm thử nhưng khác expected |
| `NOT_RUN` | Không có Docker/Kubernetes lab hoặc thiếu quyền, image, quota |
| `INCONCLUSIVE` | Lỗi ngoài mục tiêu: admission webhook timeout, node thiếu tài nguyên, logs thiếu |
| `CONTROL_DENIED` | Policy bảo vệ chủ ý ngăn thao tác, ghi đúng nguyên nhân |
| `CLEANUP_PENDING` | Evidence đã thu nhưng còn resource lab cần owner dọn theo quyền |

**Đừng đổi FAIL/NOT_RUN thành PASS vì đã có lệnh ví dụ trong tài liệu.** Bài được viết nhưng không có khẳng định các command đã chạy thật.

## 26. Lab A — Docker: tạo một lỗi cấu hình vô hại

**Mục tiêu:** container fail vì `APP_MODE=broken`, thu logs/exit code/metadata trước khi remove. Không có request ngoài, không có payload tấn công.

### Bước 1 — Kiểm tra engine

```bash
docker context show
docker version
docker info --format '{{.OSType}} {{.ServerVersion}}'
```

Nếu Docker context là production/remote hoặc Engine OS không phải `linux`, **không chạy lab**. Nếu container tên `ir010-config-bad` đã tồn tại mà bạn không sở hữu, không xóa/ghi đè.

### Bước 2 — Chạy workload cố ý trả exit code khác 0

```bash
# Chỉ trên Docker host lab riêng.
docker run --name ir010-config-bad \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only \
  -e APP_MODE=broken \
  busybox:1.36.1 \
  sh -c '
    if [ "$APP_MODE" != "healthy" ]; then
      echo "IR010_BAD_CONFIG: APP_MODE must equal healthy"
      exit 42
    fi
    echo "IR010_READY"
  '
```

**Kỳ vọng:** exit code của container process là 42. Docker client có thể hiển thị exit status nonzero; đây là **test stimulus đã thiết kế**, không phải exploit. Image được phép pull nhưng sau khi khởi chạy container **không có network** và không có writable filesystem.

### Bước 3 — Không xóa container trước khi thu

```bash
docker ps -a --no-trunc --filter name=ir010-config-bad
docker inspect --format '{{.Id}} {{.Image}} {{.State.Status}} {{.State.ExitCode}}' ir010-config-bad
docker logs --timestamps ir010-config-bad
```

**Kỳ vọng:** `Exited (42)` hoặc container exit code 42 và log có `IR010_BAD_CONFIG`. Từ bằng chứng này, nguyên nhân gần là **điều kiện APP_MODE không đạt**; chưa kết luận được ai thay cấu hình hoặc tại sao pipeline không phát hiện.

### Bước 4 — Lập hypothesis matrix

| Giả thuyết | Bằng chứng trong lab | Kết quả |
| --- | --- | --- |
| H1: sai APP_MODE | Inspect env chỉ có marker `broken`, log và exit 42 khớp | CORROBORATED |
| H2: image bị sửa bởi attacker | Chưa có chữ ký/provenance nào trong lab | UNKNOWN, không gán |
| H3: node Linux kernel compromise | Không có event/node evidence liên quan | Không có cơ sở, không tuyên bố loại trừ tuyệt đối |
| H4: network egress bị chặn nên app fail | Script không gọi network | REFUTED cho ca lab này |
| H5: service khôi phục khi APP_MODE đúng | Chưa chạy bản healthy | TO_TEST |

Ở môi trường thật, `docker inspect` có thể chứa Secrets trong Env; ở đây `APP_MODE` chỉ là dữ liệu giả. Không lưu raw inspect production trong kênh chia sẻ rộng.

## 27. Lab B — Docker: thu evidence và SHA-256 trước cleanup

### Bước 1 — Tạo thư mục chứng cứ riêng

```bash
umask 077
CASE_DIR="$HOME/ir010-docker-evidence"
mkdir -p "$CASE_DIR"
chmod 700 "$CASE_DIR"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$CASE_DIR/collection-start-utc.txt"
```

Nếu thư mục đã tồn tại từ incident/lab khác, **dùng đường dẫn mới** để không overwrite raw evidence. Lab không sử dụng credential thật, nhưng practice phải giống production.

### Bước 2 — Chụp metadata/logs và trạng thái

```bash
docker inspect ir010-config-bad \
  > "$CASE_DIR/inspect.raw.json"

docker inspect --format '{{.Id}} {{.Image}} {{.State.Status}} {{.State.ExitCode}}' \
  ir010-config-bad > "$CASE_DIR/container-identity.txt"

docker logs --timestamps ir010-config-bad \
  > "$CASE_DIR/logs.txt" 2>&1

docker image inspect busybox:1.36.1 \
  > "$CASE_DIR/image-info.raw.json"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$CASE_DIR/collection-end-utc.txt"
```

**Kỳ vọng:** có exit code 42, marker config trong log, image metadata và timestamps. Lệnh export chỉ thu bản gốc vào evidence folder hạn chế quyền; nếu inspect ở production có env passwords thì evidence folder phải tuân encryption/ACL/retention.

### Bước 3 — Hash và kiểm tra

```bash
(
  cd "$CASE_DIR" || exit 1
  find . -type f ! -name SHA256SUMS \
    -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS
  sha256sum --check SHA256SUMS
)
```

**Kỳ vọng:** mỗi item có `OK`; hash chỉ cho phép xác nhận bytes không đổi sau acquisition, không tự xác minh case đúng host hoặc người thu được ủy quyền. Ghi Docker context/engine version, UTC, người thu và lý do sử dụng image tag lab.

## 28. Lab C — Docker: phục hồi bản cấu hình đã sửa và kiểm chứng

**Chỉ sau khi evidence ở Lab B đã lưu/được verify**; đây là tên container thuộc lab. Không chạy `docker rm -f` hoặc prune.

### Bước 1 — Đổi trạng thái của container cũ có kiểm soát

```bash
docker rm ir010-config-bad
```

Lệnh chỉ có thể xóa container đã stopped. Đây **không** phải thao tác mặc định trong IR thật; chỉ làm vì lab không có bằng chứng production và đã thu các file trước đó.

### Bước 2 — Tạo bản non-root/hardened với config đúng

```bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only \
  -e APP_MODE=healthy \
  busybox:1.36.1 \
  sh -c '
    test "$APP_MODE" = "healthy" || exit 42
    echo "IR010_READY"
    id
  '
```

**Kỳ vọng:** stdout có `IR010_READY` và UID 10001, process exit code 0. Không có network, privileges, mounts hay secrets.

### Bước 3 — Test âm an toàn với config sai

Có thể lặp lại Docker test ban đầu **với tên khác và chỉ trong lab** để xác nhận cấu hình sai vẫn bị chặn bởi script. Bài này không yêu cầu tạo lại container cũ; sự kiện exit 42 từ Lab A là negative evidence đủ.

### Bước 4 — Đọc lại checksum của evidence sau cleanup

```bash
(
  cd "$CASE_DIR" || exit 1
  sha256sum --check SHA256SUMS
)
```

**Kỳ vọng:** artifact forensic giả còn nguyên sau khi old container bị remove. Phân biệt “Docker lab service now healthy” với “đã phục hồi một incident bảo mật”: ở đây chỉ có lỗi env đã xác nhận, **không có real compromise** để eradication.

## 29. Lab D — Kubernetes preflight và namespace Restricted

**Chỉ thực hiện** trên cluster Linux thử nghiệm, với quyền tạo namespace/Deployment/Pod. Không dùng production context, không sửa RBAC của namespace người khác.

```bash
kubectl config current-context
kubectl cluster-info

kubectl auth can-i create namespaces
kubectl auth can-i create deployments.apps -n default
```

Tạo namespace **mới do bạn sở hữu**:

```bash
kubectl create namespace ir010-lab

kubectl label namespace ir010-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl auth can-i create deployments.apps -n ir010-lab
kubectl auth can-i get pods/log -n ir010-lab
kubectl get namespace ir010-lab --show-labels
```

Nếu namespace đã tồn tại thuộc nhóm khác, **không** sửa labels; chọn namespace riêng và cập nhật tất cả manifests. Trong production, pin version PSS đã qua kiểm thử, không dùng `latest` làm mặc định tùy tiện.

### 29.1. Phân biệt PSS và khả năng chạy live Pod

Một manifest được `kubectl apply --dry-run=server` chấp nhận **chưa chứng minh** có node Linux, image pull được hoặc readiness đúng. Nếu thiếu permission, quota, image hay cluster tương thích, ghi `NOT_RUN` thay vì hạ PSS Restricted/khai privileged.

## 30. Lab E — Deployment mô phỏng trạng thái không khỏe

Lưu `ir010-recovery-lab.yaml` trên máy học viên. Workload chỉ ghi marker vào `emptyDir` và chạy `sleep`, **không tạo Service/Ingress, không có network egress chủ ý**.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ir010-recovery-lab
  namespace: ir010-lab
  labels:
    app: ir010-recovery-lab
spec:
  replicas: 1
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: ir010-recovery-lab
  template:
    metadata:
      labels:
        app: ir010-recovery-lab
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: busybox:1.36.1
          command: ["/bin/sh", "-ec"]
          args:
            - |
              if [ "$APP_MODE" = "healthy" ]; then
                printf '%s\n' 'IR010_READY' > /work/ready
                echo "IR010_APP_READY"
              else
                echo "IR010_BAD_CONFIG"
              fi
              exec sleep 3600
          env:
            - name: APP_MODE
              value: broken
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          readinessProbe:
            exec:
              command: ["/bin/sh", "-ec", "test -f /work/ready"]
            initialDelaySeconds: 1
            periodSeconds: 3
            failureThreshold: 2
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: work
              mountPath: /work
      volumes:
        - name: work
          emptyDir:
            sizeLimit: 8Mi
```

**Giải thích an toàn và giới hạn:**

- `APP_MODE=broken` khiến app **không** tạo `/work/ready`; readiness thất bại dù process `sleep` vẫn Running. Đây là symptom có chủ ý.
- Không tạo lệnh độc hại, credential, host mounts, privileged containers hoặc debug shell.
- `runAsNonRoot`, UID/GID 10001, drop ALL, APE=false, seccomp RuntimeDefault, rootfs RO và ServiceAccount automount=false đáp ứng hướng Restricted.
- `fsGroup` hỗ trợ quyền ghi `emptyDir` theo kubelet/storage semantics; nếu volume permission lỗi, điều tra, không tự chạy root.
- BusyBox tag chỉ để lab; production dùng signed immutable digest và kiểm chứng.
- Readiness exec tạo process kiểm tra định kỳ; log/app telemetry phải được phân biệt với shell ngoài baseline. Probe này kiểm tra marker, **không** chứng minh một dịch vụ HTTP thật an toàn.
- Deployment mẫu không có NetworkPolicy riêng trong manifest; nếu cluster đã có default deny, không cần nới policy chỉ để marker test.

### 30.1. Thử server dry-run và triển khai

```bash
kubectl apply --dry-run=server -f ir010-recovery-lab.yaml
kubectl apply -f ir010-recovery-lab.yaml

kubectl -n ir010-lab get deployment ir010-recovery-lab -o wide
kubectl -n ir010-lab get pods -l app=ir010-recovery-lab -o wide

# EXPECTED TIMEOUT: app cố ý NotReady ở revision đầu.
kubectl -n ir010-lab rollout status \
  deployment/ir010-recovery-lab --timeout=20s
```

**Kỳ vọng:** Deployment chưa có availableReplica và rollout status timeout hoặc chưa thành công; log Pod có `IR010_BAD_CONFIG`. Không coi timeout này là “lỗi bảo mật đã khai thác”: nó là lỗi cấu hình giả để học quy trình RCA.


## 31. Lab F — Kubernetes: giữ evidence và xác định RCA trước sửa Deployment

**Mục tiêu:** thu Pod UID, imageID, controller revision, logs và Events khi Pod **còn tồn tại**. Đừng sửa `APP_MODE` hay xóa Pod trước khi làm xong.

### Bước 1 — Lưu identity của Pod lỗi

```bash
kubectl -n ir010-lab get pods \
  -l app=ir010-recovery-lab -o wide

POD_BAD="$(kubectl -n ir010-lab get pods \
  -l app=ir010-recovery-lab \
  -o jsonpath='{.items[0].metadata.name}')"

kubectl -n ir010-lab get pod "$POD_BAD" \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].imageID}{"\n"}{.spec.nodeName}{"\n"}'
```

**Giới hạn:** lệnh JSONPath chọn item đầu tiên trong **lab có đúng một Pod**. Với production nhiều replicas phải lấy đủ tất cả Pods và ownerRefs, không giả định item 0 là Pod alert.

### Bước 2 — Thư mục chứng cứ có quyền hạn chế

```bash
umask 077
KCASE="$HOME/ir010-k8s-evidence"
mkdir -p "$KCASE"
chmod 700 "$KCASE"
date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$KCASE/collection-start-utc.txt"
```

Nếu folder đã có evidence trước đó, chọn path khác để không overwrite originals.

### Bước 3 — Thu raw state và logs trước khi Pod biến mất

```bash
kubectl -n ir010-lab get pod "$POD_BAD" -o json \
  > "$KCASE/pod-bad.raw.json"

kubectl -n ir010-lab get deployment ir010-recovery-lab -o json \
  > "$KCASE/deployment-bad.raw.json"

kubectl -n ir010-lab get replicasets \
  -l app=ir010-recovery-lab -o json \
  > "$KCASE/replicasets-bad.raw.json"

kubectl -n ir010-lab logs "$POD_BAD" -c app --timestamps=true \
  > "$KCASE/pod-bad-logs.txt"

kubectl -n ir010-lab get events -o json \
  > "$KCASE/events-bad.raw.json"

kubectl -n ir010-lab get pod "$POD_BAD" \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].imageID}{"\n"}' \
  > "$KCASE/identity-bad.txt"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$KCASE/collection-end-utc.txt"
```

**Kỳ vọng:** raw Pod có `APP_MODE=broken`, logs có `IR010_BAD_CONFIG`, readiness chưa đạt. Trong production file Deployment JSON/Pod JSON có thể chứa env Secrets hoặc sensitive annotations — giữ restricted, không gửi lên chat/ticket.

### Bước 4 — SHA-256 và evidence catalog

```bash
(
  cd "$KCASE" || exit 1
  find . -type f ! -name SHA256SUMS \
    -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS
  sha256sum --check SHA256SUMS
)
```

Ghi nguyên nhân giả định theo mức confidence:

- **OBSERVED:** template env của Deployment là `APP_MODE=broken`.
- **OBSERVED:** app log có `IR010_BAD_CONFIG` và container Running nhưng không Ready.
- **CORROBORATED:** logic script chỉ tạo marker khi APP_MODE là `healthy`.
- **UNKNOWN:** lý do người triển khai chọn giá trị `broken`, CI approval nào bị bỏ; không bịa nguồn thay đổi.
- **NOT_APPLICABLE:** không có bằng chứng malware/credential theft vì đây là **lab cấu hình**.

## 32. Lab G — Kubernetes: sửa cấu hình và xác minh rollout

**Chỉ sửa đúng Deployment vừa tạo trong namespace lab.** Không cần `rollout undo`, vì revision trước là **broken** và không nên đưa trở lại.

### Bước 1 — Kiểm tra lại context và đối tượng

```bash
kubectl config current-context
kubectl -n ir010-lab get deployment ir010-recovery-lab -o wide
kubectl -n ir010-lab rollout history deployment/ir010-recovery-lab
```

Nếu không thấy đúng Deployment/lab context, dừng, không gọi `set env` ở namespace khác.

### Bước 2 — Sửa APP_MODE tại Pod template

```bash
kubectl -n ir010-lab set env \
  deployment/ir010-recovery-lab APP_MODE=healthy

kubectl -n ir010-lab rollout status \
  deployment/ir010-recovery-lab --timeout=180s
```

**Kỳ vọng:** một revision mới tạo Pod với marker `/work/ready`, readiness probe pass và rollout status thành công. Nếu quota, image pull hoặc webhook timeout, kết quả **INCONCLUSIVE** cho recovery correctness; không xóa/relabel policy để làm lệnh xanh.

**Trong production:** đây là thao tác thay đổi trực tiếp để minh họa; với GitOps/Argo CD/Flux cần cập nhật **nguồn khai báo** đã được review, nếu không reconciler có thể ghi đè APP_MODE và tạo incident loop. Change manager phải phê duyệt revision và signoff trước live traffic.

### Bước 3 — Positive validation về health/config

```bash
kubectl -n ir010-lab get deployment ir010-recovery-lab \
  -o jsonpath='{.status.availableReplicas}{"\n"}'

kubectl -n ir010-lab get pods \
  -l app=ir010-recovery-lab -o wide

kubectl -n ir010-lab logs deployment/ir010-recovery-lab \
  -c app --tail=20 --timestamps=true

kubectl -n ir010-lab rollout history deployment/ir010-recovery-lab
```

**Kỳ vọng:** availableReplicas là 1, Pod mới Ready và log có `IR010_APP_READY`. Ghi **UID/container ID mới** rồi so với original `identity-bad.txt`: hai thực thể khác nhau. Old Pod có thể đã được ReplicaSet controller xóa; đây là lý do phải bảo toàn evidence trước sửa.

### Bước 4 — Positive validation về security baseline

```bash
kubectl -n ir010-lab get deployment ir010-recovery-lab \
  -o jsonpath='{.spec.template.spec.securityContext.runAsUser}{"\n"}{.spec.template.spec.securityContext.seccompProfile.type}{"\n"}{.spec.template.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}{.spec.template.spec.containers[0].securityContext.readOnlyRootFilesystem}{"\n"}'

kubectl -n ir010-lab get deployment ir010-recovery-lab \
  -o jsonpath='{.spec.template.spec.containers[0].securityContext.capabilities.drop}{"\n"}'
```

**Kỳ vọng:** UID 10001, seccomp RuntimeDefault, APE `false`, rootfs RO `true` và capabilities drop ALL. Đây là **PodSpec evidence**; production cần cả admission, actual runtime identity, network enforcement, Secret/IAM authorizations và image signature tests.

### Bước 5 — Đảm bảo old evidence không bị thay khi recovery

```bash
(
  cd "$KCASE" || exit 1
  sha256sum --check SHA256SUMS
)
```

**Kỳ vọng:** tất cả `OK`; không sửa evidence gốc để “phù hợp” với revision mới. Hash index của **new revision** nếu được thu phải là package khác, có liên kết chain-of-custody.

## 33. Lab H — Negative admission test và rollback review an toàn

Mục tiêu của test âm: chứng minh namespace Restricted từ chối Pod được yêu cầu đặc quyền, **chỉ gửi server dry-run**, không tạo Pod.

Lưu `ir010-bad-privilege.yaml`:

```yaml
# KHÔNG apply thật; chỉ dùng --dry-run=server.
apiVersion: v1
kind: Pod
metadata:
  name: ir010-bad-privilege
  namespace: ir010-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "echo DRY_RUN_ONLY"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Thử:

```bash
kubectl apply --dry-run=server -f ir010-bad-privilege.yaml
```

**Kỳ vọng:** Pod Security Admission Restricted từ chối `privileged: true`. Nếu request bị từ chối bởi RBAC, lỗi schema hoặc webhook timeout, **không** tính test PSS PASS: phân loại INCONCLUSIVE và ghi error reason. **Tuyệt đối không chạy `kubectl apply -f ir010-bad-privilege.yaml`.**

### 33.1. Rollback: review lịch sử nhưng không undo về revision lỗi

```bash
kubectl -n ir010-lab rollout history \
  deployment/ir010-recovery-lab

kubectl -n ir010-lab get replicasets \
  -l app=ir010-recovery-lab -o wide
```

**Không gọi `kubectl rollout undo` trong lab này**, vì rollback về revision APP_MODE=broken sẽ đưa lỗi quay lại. Trong một incident bảo mật thật, rollback còn có thể đưa CVE hoặc secret config cũ quay lại; cần known-clean target và signoff.

## 34. Bảng kiểm kết quả lab end-to-end

| ID | Input/Action | Kỳ vọng | PASS khi |
| --- | --- | --- | --- |
| DK-N-01 | Docker APP_MODE=broken | Exit 42, log BAD_CONFIG | Có inspect/log chứng minh đúng nguyên nhân |
| DK-P-01 | Docker APP_MODE=healthy hardened | Exit 0, marker READY, UID 10001 | Docker output đúng, network none/caps dropped |
| DK-E-01 | Docker evidence hash | Hash original unchanged | `sha256sum --check` tất cả OK |
| K8S-N-01 | Deployment APP_MODE=broken | Pod Running nhưng NotReady | Ready/available=0 và logs BAD_CONFIG |
| K8S-E-01 | Thu Pod UID/Deployment/logs trước fix | Evidence đủ nguồn | Ghi identity và checksum đúng |
| K8S-P-01 | APP_MODE=healthy rollout | Pod mới Ready, availableReplica=1 | Rollout status PASS, logs READY |
| K8S-P-02 | SecurityContext baseline | Non-root, seccomp, APE false, drop ALL, RO rootfs | PodSpec đúng và admission không bị bỏ qua |
| K8S-N-02 | Privileged Pod dry-run | DENY đúng PSS | Error reason là PSS privileged |
| K8S-N-03 | Undo về revision broken | **KHÔNG CHẠY** | Review cho biết undo sẽ sai |
| K8S-E-02 | Old evidence after recovery | Hash vẫn đúng | `SHA256SUMS` không đổi |
| K8S-B-01 | Không có node/permission/Quota | NOT_RUN/INCONCLUSIVE | Không sửa policy/production để ép test |

Các lab này **không** xác minh exploit path, CVE fix, credentials hoặc network egress production. Chúng dạy evidence-first/config RCA/recovery gates và phải kết hợp tests security sâu hơn trong hệ thống thật.

## 35. Dọn đúng resource lab và giữ hồ sơ

Chỉ sau khi hoàn thành kiểm chứng, chắc chắn namespace/Deployment thuộc riêng bạn và không có dữ liệu người khác:

```bash
kubectl config current-context
kubectl -n ir010-lab get deployments,pods

kubectl -n ir010-lab delete deployment ir010-recovery-lab \
  --ignore-not-found

# Chỉ khi chính bạn tạo namespace và không còn tài nguyên khác:
# kubectl delete namespace ir010-lab
```

Không xóa toàn bộ namespace nếu có resource người khác, không chạy `kubectl delete pods --all` hay dọn PV/PVC production. Evidence folder lab có marker giả và có thể xóa theo lab retention riêng; forensic originals trong incident thật phải tuân legal hold, encryption và chain of custody.

### 35.1. Câu hỏi sau lab

- Symptom ban đầu là gì? Nguyên nhân nào **đã chứng minh**, nguyên nhân nào UNKNOWN?
- Evidence trước sửa đã được lưu đủ chưa?
- Pod sau rollout có cùng UID/container ID cũ không?
- Readiness pass có chứng minh image trust/RBAC/egress không?
- Vì sao undo về revision trước có thể sai?
- Negative PSS test từ chối đúng lý do hay chỉ do không có quyền?
- Nếu đây là incident thật, kiểm soát nào cần kiểm thêm ngoài APP_MODE?


## 36. Runbook 0–15 phút: quyết định ban đầu trong sự cố thật

*Khung thời gian dưới đây chỉ là mô hình tổ chức, **không phải** SLA áp cho mọi sự cố. Với tấn công đang diễn ra, containment khẩn có thể cần thực hiện tức thời; không đợi hết một khung giờ.*

### Trình tự dành cho incident commander

1. **Nhận incident:** case ID, severity sơ bộ, service owner, security on-call, platform on-call, mốc UTC và alert nguồn.
2. **Xác minh phạm vi:** cluster/context, Pod UID, container/image digest, node/CRI, ServiceAccount, volumes, customer/data boundaries.
3. **Hỏi câu khẩn:** có exfiltration/ransomware/data destruction/lateral movement/token misuse đang tiếp diễn không?
4. **Ra quyết định containment:** network/IAM/traffic/node changes có approval; ghi evidence có thể mất.
5. **Bảo toàn nguồn dễ mất:** runtime alert/process/network, Kubernetes logs/current/previous, Pod metadata/events, audit records và registry/source references.
6. **Khởi tạo RCA hypotheses:** trigger, execution path, blast radius và detection gap; chưa có chứng cứ thì UNKNOWN.
7. **Chặn tái triển khai nguồn nghi nhiễm:** incident change freeze/admission/registry promotion theo authority; không tự ghi đè toàn cluster.
8. **Chọn clean recovery lane:** verified image digest, clean node pool, credentials mới, data backup integrity.
9. **Kiểm tra dependencies và SLO:** DB, cache, queue, upstream/downstream, traffic control.
10. **Thông tin tình trạng:** cho stakeholders biết facts, impact, decisions, next owner; không suy diễn hoặc lộ Secrets.

### Những điều không làm mặc định

- Không xóa Pod/container trước khi cân nhắc preservation và containment.
- Không chạy `kubectl exec`/privileged debug tùy tiện trên Pod bị nghi chiếm.
- Không quay lại revision bị nghi compromised chỉ vì rollback nhanh.
- Không đưa original evidence/env/tokens vào chat chung.
- Không hạ PSS/admission/NetworkPolicy chỉ để rollout “xanh”.
- Không gọi mọi cảnh báo “attacker” khi chưa có bằng chứng.

## 37. Runbook recovery: clean deployment từng bước

| Bước | Hành động | Owner chính | Evidence/decision gate |
| --- | --- | --- | --- |
| 1 | Xác định clean image/source/node/backup | App + supply chain + platform | Signature/provenance/digest, patch review |
| 2 | Kiểm tra mọi exposure paths | Security + identity | Secrets/RBAC/network/data blast radius |
| 3 | Revoke/rotate IAM/DB/Secret nếu cần | Identity + service owner | Old credential denied, new consumers work |
| 4 | Sửa code/config/dependency và tests | App owner | Reproduction trong staging + regression |
| 5 | Kiểm tra Helm/Kustomize/GitOps manifest | Platform + peer reviewer | Least privilege, PSA, egress, image digest |
| 6 | Canary ở node pool tin cậy | SRE | Readiness, errors, latency, data correctness |
| 7 | Validate security negative tests | Security/platform | Bad image/privileged Pod/forbidden egress denied |
| 8 | Gradual traffic & replica increase | Incident commander + SRE | SLO/security guardrails, rollback target |
| 9 | Xác minh không tái nhiễm và revoke có hiệu lực | Security + identity | Runtime/EDR/IAM events, old token reject |
| 10 | Đóng recovery, giữ RCA gaps theo owner | Incident commander | Signoff, residual risk, postmortem schedule |

**Bước 7 không thực hiện tấn công thật.** Dùng fixture/synthetic negative test đã được phê duyệt, negative admission/dry-run, authz probes và connectivity tests vô hại.

### 37.1. “Fail closed” khi policy không rõ

Nếu admission webhook unavailable hoặc CNI không enforce negative policy theo kỳ vọng, không tự cho rollout trên production với thông báo “security gate PASS”. Ghi FAIL/INCONCLUSIVE, đánh giá compensating controls và cho incident commander chấp nhận rủi ro nếu buộc phải khôi phục chức năng theo ngoại lệ có thời hạn.

## 38. Mẫu báo cáo RCA có thể sao chép vào case system

```text
CASE_ID:
SEVERITY:
DISCOVERY_TIME_UTC:
INCIDENT_COMMANDER:
SERVICE_OWNER:
SECURITY_LEAD:
PLATFORM_LEAD:

CLUSTER_CONTEXT:
NAMESPACE:
WORKLOAD_OWNER_CONTROLLER:
POD_UIDS:
CONTAINER_IDS:
IMAGE_DIGESTS:
NODE_IDS:
SERVICE_ACCOUNTS:
VOLUMES_AND_DATA_STORES:

SUMMARY_OF_OBSERVED_FACTS:
CUSTOMER_IMPACT_CONFIRMED:
POTENTIAL_IMPACT_NOT_CONFIRMED:
EARLIEST_KNOWN_EVENT:
LAST_KNOWN_ACTIVITY:
CLOCK_SKEW_OR_INGESTION_LAG:
EVIDENCE_REFERENCES_AND_HASHES:

HYPOTHESIS_1:
SUPPORTING_EVIDENCE:
CONTRADICTING_EVIDENCE:
CONFIDENCE:
TEST_OWNER:
TEST_RESULT:

TRIGGER:
PROXIMATE_CAUSE:
UNDERLYING_TECHNICAL_CAUSE:
CONTRIBUTING_FACTORS:
SYSTEMIC_CONTROL_GAP:
UNCERTAINTIES:

CONTAINMENT_ACTIONS_AND_TIMES:
EVIDENCE_PRESERVATION_GAPS:
CREDENTIALS_ROTATED_OR_REVOKED:
DATA_INTEGRITY_ASSESSMENT:
TRUSTED_RECOVERY_IMAGE_AND_NODE:
RECOVERY_VALIDATION_GATES:
SLO_AND_SECURITY_TEST_RESULTS:
RESIDUAL_RISKS_AND_SIGNOFF:

CORRECTIVE_ACTIONS:
PREVENTIVE_ACTIONS:
DETECTION_AND_RESPONSE_ACTIONS:
ACTION_OWNER_DUE_DATE:
VERIFICATION_AND_CLOSE_CRITERIA:
POSTMORTEM_LINK:
```

Không điền toàn bộ các trường bằng giả định; để UNKNOWN/NOT_COLLECTED khi không có evidence. Ghi URI kho forensic đã kiểm soát, không dán credential, customer PII hoặc full memory dumps.

## 39. CAPA: biến kết luận thành biện pháp đo được

**Corrective action** sửa lỗi đã gây ra incident; **preventive action** ngăn cùng class lỗi xuất hiện; **detective action** giảm thời gian phát hiện. Một CAPA không đạt nếu chỉ ghi “nhắc team cẩn thận hơn” mà không có owner/tiêu chí kiểm thử.

| RCA finding giả định | Control change | Positive test | Negative test | Owner |
| --- | --- | --- | --- | --- |
| App cho phép command từ input | Code fix: không dùng shell với input chưa được xử lý, safe APIs/validation | Request hợp lệ chạy đúng | Input sai bị chặn mà không spawn child process | App + AppSec |
| Dependency có CVE exploitable | Upgrade/patch và pin dependency | Service contract tests | Build gate fail với vulnerable version | Dev + supply chain |
| Image tag mutable | Pin digest + signature/provenance policy | Signed approved digest deploy được | Unsigned/untrusted digest bị deny | Platform |
| Container chạy root/capabilities rộng | Non-root + drop ALL + APE false + seccomp | App chạy dưới UID hạn chế | Privileged/root-only fixture bị PSA/admission deny | SRE |
| Egress allow-all | NetworkPolicy/CNI egress allowlist | Required endpoints accessible | Unknown external endpoint blocked | NetSec |
| ServiceAccount quyền quá rộng | RBAC least privilege, token automount off khi không cần | Authorized API works | Forbidden secret/API operation denied | Platform/IAM |
| Static credential bị lộ | Rotation + short-lived workload identity | New credential works | Old credential rejected | Identity |
| Runtime shell event phát hiện muộn | Falco/EDR rule + SIEM correlation | Benign shell test generates event | Expected normal startup không pager vô cớ | SecOps |
| CI exemption không expiry | Policy-as-code review + TTL/owner | Approved scoped exception works | Expired/other namespaces denied | DevSecOps |
| Cần restore DB không có rehearsal | Clean backup verification + PITR test | Sample restore/data integrity PASS | Corrupt/old snapshot bị reject | DBA |

**Khác nhau giữa test chức năng và test kiểm soát:** một positive test `HTTP 200` không chứng minh input command injection đã bị chặn. Một negative test dùng chuỗi input giả, được app test harness kiểm soát, có thể chứng minh không spawn process; không chạy exploit payload trên production.

### 39.1. CAPA có hiệu lực phải gắn artifact

Mỗi action có: mã ticket, finding/evidence, control owner, target state, due date, dependency, code/policy PR, test case IDs, staging results, production rollout status, verifier độc lập và periodic reassessment. Nếu action bị đóng mà không có **verified outcome**, rủi ro có thể quay lại.

## 40. Cập nhật detection sau khi sửa nguyên nhân

Sau RCA, chuyển từng bước quan sát thành logic có thể kiểm thử:

- Image/workload process baseline: parent/child, exe path, executable layer, UID và image digest.
- Kubernetes audit: `pods/exec`, `pods/attach`, ephemeral debug, Deployment/Secret/RBAC changes.
- Runtime: Falco/eBPF/EDR process execution, new executable/write/chmod, network connect, host/runtime socket access.
- Network: external destination allowlist, DNS anomaly, policy deny telemetry, cloud/proxy flows.
- Identity: unusual ServiceAccount/AD/cloud IAM usage và old credential attempts sau rotation.
- Registry/CI: unsigned digest, provenance mismatch, tampered build runner, unexpected push/deploy principal.
- Data: unauthorized write/delete, integrity checks, DLP/data access.
- Node: privileged/HostProcess Pod, kernel/CRI advisories, sensor outages/dropped events.

**Không đặt mọi shell thành CRITICAL.** Shell trong CI/debug/entrypoint có thể hợp lệ; detector cần parent/container/workload/time context và suppression có owner/expiry, không mute toàn production namespace. Bắt buộc test coverage khi Falco/EDR/CRI/kernel nâng version.

### 40.1. Negative detection cases

| Case | Expected |
| --- | --- |
| Bình thường startup shell đã được phê duyệt | Không tạo pager high-severity, vẫn lưu audit khi cần |
| Shell mới trong API không có baseline | Bắn process event/rule nếu sensor healthy |
| Downloader gọi localhost file text của lab | Detector event theo scope, không gọi là malware |
| App dùng API download không sinh curl/wget | Network/file telemetry vẫn có thể quan sát |
| Sensor mất kết nối hoặc event drop nghiêm trọng | Báo **coverage degraded**, không báo “không có sự cố” |
| Old token bị dùng sau revoke | IAM/DB logs ghi denial/alert |
| Unsigned image deploy trong test namespace được enforce | Admission deny đúng reason |

Khi kết quả test không có sensor hoặc không được xem backend, ghi NOT_RUN; khi log mất/driver fail, ghi INCONCLUSIVE, không tự báo PASS.

## 41. Postmortem không đổ lỗi và lessons learned

Một buổi review sau sự cố nên tập trung cơ chế kiểm soát, timeline và quyết định có thể cải thiện, không chỉ “ai sai”.

### 41.1. Khung họp

1. Nhắc lại impact đã xác minh, phạm vi khách hàng và thời gian.
2. Dựng timeline từ evidence đã hash, phân biệt event/ingest/analysis times.
3. Diễn giải causal graph: trigger, exploit path, blast-radius, detection/response gaps.
4. Tái hiện các quyết định containment/preservation/recovery, nêu trade-offs thực tế.
5. Ghi điều gì đã hoạt động tốt (RBAC, policy, backup, telemetry, escalation).
6. Ghi điều gì khiến response chậm hoặc dẫn đến data loss/false confidence.
7. Thống nhất CAPA theo risk rank, owner/due date, test gate và verifier.
8. Cập nhật runbooks/CI/infrastructure-as-code, diễn tập lần sau.
9. Kiểm tra privacy/legal/regulatory notification theo chính sách nếu có.
10. Theo dõi mọi action chưa đóng trong review định kỳ; không “close” vì hết họp.

**Blameless không có nghĩa không có trách nhiệm.** Từng action vẫn cần owner và deadline; nguyên nhân hệ thống phải được diễn giải bằng điều kiện có thể kiểm chứng, không thành lời xin lỗi chung.


## 42. Đo chất lượng response và recovery

Metrics phải giúp quyết định cải tiến, không chỉ đẹp dashboard:

| Chỉ số | Ý nghĩa | Cần tránh |
| --- | --- | --- |
| Time to detect | Từ event time đến alert được ghi nhận | Nhầm event time và ingestion time |
| Time to triage | Từ alert tới đánh giá scope/priority | Không phạt người điều tra báo UNKNOWN đúng |
| Time to contain | Từ quyết định đến containment có hiệu lực thực | NetworkPolicy object tạo ≠ CNI đã chặn |
| Time to recover service | Từ mất dịch vụ đến chức năng/SLO đạt | Không coi là security closure |
| Time to restore trust | Từ event đến image/node/identity/data được xác minh | Không định nghĩa bằng Pod Running |
| Evidence coverage | Tỷ lệ case có Pod UID/container ID/log/audit/hash đủ | Không tính “file tồn tại” là evidence có chất lượng |
| Root cause confidence | Hypothesis verified vs probable vs unknown | Không ép mọi incident phải chắc chắn 100% |
| Credential revocation lag | Thời điểm issuer xác nhận old credential bị chặn | Không dùng thời điểm patch Kubernetes Secret |
| Control validation coverage | Positive/negative tests trên OS/runtime/node phù hợp | Không tính NOT_RUN thành PASS |
| CAPA completion | Actions đã có outcome verified đúng hạn | Không đóng chỉ vì PR merged |
| Recurrence rate | Tái diễn cùng failure mode sau fix | Không kết luận 0 nếu sensor mất coverage |
| Sensor healthy/dropped events | Khả năng thấy attacks/false negative | Không coi “0 alerts” là hệ thống an toàn |

Không tự đặt SLO số phút chung cho mọi môi trường; tổ chức chọn theo criticality, phụ thuộc, regulatory requirements và khả năng vận hành thực. Review các mức đo bị ảnh hưởng bởi thiếu dữ liệu/dropped events.

## 43. Giao tiếp và đánh giá ảnh hưởng khách hàng

Incident handling cần chính xác, đồng bộ nhưng không lộ thông tin nhạy cảm:

- **Nội bộ kỹ thuật:** incident ID, trạng thái known/unknown, affected services, UTC timeline, owner, next action và blockages.
- **Business/customer stakeholders:** tác động đã xác minh, biện pháp giảm ảnh hưởng, tình trạng khôi phục và bước tiếp theo — không khẳng định data breach khi chưa có chứng cứ.
- **Legal/privacy/compliance:** notification obligations phụ thuộc luật, hợp đồng, vùng dữ liệu và loại thông tin; tham vấn nhóm có thẩm quyền, không suy ra hạn pháp lý từ một mẫu chung.
- **Security leadership:** root cause hypothesis/confidence, blast radius, residual risk, decisions cần approval.
- **Platform/supply-chain teams:** affected image digests, registries, CI identities, node pools và policy changes, qua kênh hạn chế quyền.
- **Postmortem:** facts có evidence, timeline, trade-offs, measurable CAPA, không đưa raw Secrets/PII.

### 43.1. Trạng thái phục hồi nên có hai nhãn tách biệt

```text
SERVICE_RECOVERY:
  UNAVAILABLE | DEGRADED | CANARY | AVAILABLE | VERIFIED

SECURITY_CONFIDENCE:
  INVESTIGATING | CONTAINED | ERADICATION_IN_PROGRESS |
  CONTROLS_VALIDATED | RESIDUAL_RISK_ACCEPTED | CLOSED
```

Ví dụ **SERVICE_RECOVERY=AVAILABLE** và **SECURITY_CONFIDENCE=INVESTIGATING** là trạng thái có thể có và nên được nói rõ. Không “đóng sự cố” vì API đã trả HTTP 200 trở lại.

## 44. Troubleshooting: vì sao recovery chưa được coi là thành công?

| Triệu chứng | Khả năng nguyên nhân | Hành động đúng |
| --- | --- | --- |
| Pod Running nhưng NotReady | Readiness config, missing marker/dependency | Pod status, readiness condition, app log |
| Deployment rollout timeout | New Pods chưa Ready, admission, quota, image pull | Deployment conditions/Events, ReplicaSet status |
| Rollout status PASS nhưng 5xx tăng | Readiness quá đơn giản, downstream/DB error | Request canary, metrics/traces, check dependency |
| Policy PSS từ chối canary | Manifest Linux security baseline sai | Server dry-run message, không hạ Restricted |
| Credential mới không hoạt động | Consumer chưa reload, issuer scope sai, cache | Identity logs/rollout, controlled rotation |
| Old token vẫn gọi DB được | Revoke chưa áp/dual-validity còn mở | Issuer validation, audit old credential |
| Signature image hợp lệ nhưng vẫn RCE | Code bug, dependency CVE, compromised signing key | AppSec reproduction, provenance/key trust review |
| `kubectl rollout undo` trả revision cũ | Old revision bị vulnerable/broken | Review revision security, không blindly undo |
| Controller tái tạo Pod dễ tổn thương | GitOps/Deployment desired state chưa sửa | Fix declarative source/registry gate |
| Negative NetworkPolicy test vẫn connect | CNI không enforce/scope sai/connection cũ | CNI support, flow logs, test new TCP |
| Zero Falco alerts sau rollout | Sensor node missing/disabled/drop events | Coverage metrics, test benign process event |
| Event logs trống | Retention/rotation/audit policy chưa cấu hình | Query central backend, ghi UNKNOWN |
| Pod UID trước/sau trùng trong báo cáo | Nhầm object do chọn Pod name/label | Recheck metadata.uid và containerID |
| PVC restore có dữ liệu lỗi | Backup bị nhiễm hoặc crash-consistent | DBA PITR/data integrity verification |
| Stateful workloads bị duplicate jobs | Queue offsets/at-least-once retries | Deduplication, replay reconciliation |
| HPA thay replicas ngoài kế hoạch | Autoscaler override/manual scaling interaction | HPA status/metrics/target ownership |
| PDB không ngăn xóa Pod trực tiếp | PDB áp cho Eviction API, không mọi thao tác | Review disruption design/runbook |
| Hash forensic mismatch | Evidence bị sửa/transfer partial | Reacquire có revision, không overwrite originals |
| Node vẫn bị nghi compromise | Host/CRI/identity chưa tái lập trust | Node forensic/reprovision, clean pool |
| CAPA “đã hoàn tất” nhưng lỗi lặp lại | Test gate không kiểm đường gây lỗi | Add reproduction/negative regression và verifier |

## 45. Checklist trước khi tuyên bố recovery hoàn tất

### Xác minh nguyên nhân và phạm vi

- [ ] Có incident ID, UTC timeline, người chịu trách nhiệm, raw evidence references.
- [ ] Pod UID, container ID, image digest, node, owner controller được ghi đúng.
- [ ] RCA phân biệt OBSERVED, CORROBORATED, PROBABLE, UNKNOWN.
- [ ] Trigger/execution path, blast radius và detection gaps được xem riêng.
- [ ] Lý do containment trước/sau evidence được ghi, không mất dấu thao tác điều tra.
- [ ] Có đánh giá affected users/data/tenants và residual uncertainty.

### Trusted recovery

- [ ] Image/source/builder/provenance và signature/digest được xác minh.
- [ ] Dependency/base image CVEs liên quan được vá hoặc có chấp nhận rủi ro có thời hạn.
- [ ] Node/CRI/kernel trust được tái lập nếu nghi host compromise.
- [ ] Old credentials đã revoke/rotate ở issuer và test denial.
- [ ] PVC/DB/backup consistency đã được kiểm tra, không chỉ snapshot Ready.
- [ ] Admission/RBAC/PSA/NetworkPolicy/Secret scopes khớp baseline cần thiết.
- [ ] Rollback target là nguồn sạch; không đưa lại revision bị chiếm.
- [ ] GitOps/CI declarative source đồng bộ với cluster live state.

### Functional và security validation

- [ ] Startup/readiness/liveness probes đúng semantics.
- [ ] API contract, e2e transaction, errors/latency, dependent services và SLO đạt.
- [ ] Canary rồi rollout tăng dần theo approval, có guardrails và rollback/abort procedure.
- [ ] Negative PSS/admission/authz/egress tests trả **đúng lý do**.
- [ ] Sensor process/file/network/kube audit hoạt động, event drops trong budget.
- [ ] Không có IOC tái diễn trong observation window được xác định.
- [ ] Không lộ Secret/PII trong log/evidence/ticket/alert.
- [ ] Kết quả NOT_RUN/INCONCLUSIVE có owner, không gắn nhãn PASS.

### Cải tiến hậu sự cố

- [ ] CAPA có ticket, finding, owner, due date và test oracle.
- [ ] CI/CD image, SBOM/signature, admission, runtime rules và runbooks được cập nhật.
- [ ] Đã review exception expiry, RBAC IAM scopes và business continuity plans.
- [ ] Có postmortem blameless, stakeholder communications và legal/privacy review khi cần.
- [ ] Evidence originals được lưu encrypted/restricted theo retention/legal hold.
- [ ] Incident commander phê duyệt service recovery và security closure riêng.

## 46. Câu hỏi tự kiểm tra

1. Vì sao Pod `Running` hoặc HTTP 200 không đủ chứng minh đã eradication?
2. Phân biệt trigger, proximate cause, underlying cause và contributing factor như thế nào?
3. Vì sao một CVE trong image không tự chứng minh nó đã bị khai thác?
4. Vì sao không có audit `pods/exec` không loại trừ app RCE?
5. Các khóa nào cần để correlate process, Pod và image qua rollout?
6. Thời gian event, collection, ingestion và analysis khác nhau ra sao?
7. Trong trường hợp đang exfiltrate, containment có thể đi trước full acquisition không?
8. Vì sao `kubectl cordon` không đủ cô lập Pod đang chạy?
9. Vì sao `kubectl rollout undo` có thể làm tái nhiễm?
10. Vì sao PDB không bảo vệ trước mọi xóa Pod và rollout?
11. Cần gì để tin image digest mới thực sự sạch?
12. Có thể tin chữ ký nếu signing key hoặc builder đã bị chiếm không?
13. Vì sao xóa Secret/Pod không thu hồi credential đã sao chép?
14. Khi nào cần xem node/CRI và các Pods cùng node trong blast radius?
15. CSI VolumeSnapshot ReadyToUse có đảm bảo database application-consistency không?
16. Positive HTTP/health test có thay được negative security tests không?
17. Khi NetworkPolicy YAML đã áp, cần thêm bằng chứng gì?
18. Vì sao sensor “0 alerts” có thể là coverage gap?
19. Trong Docker lab, exit 42 cho thấy điều gì và chưa cho thấy điều gì?
20. Trong Kubernetes lab, Pod Running nhưng NotReady vì sao?
21. Vì sao lưu Pod UID/log trước khi set env APP_MODE=healthy?
22. Sau rollout, UID của Pod mới có cần giống Pod cũ không?
23. Tại sao không chạy `rollout undo` trong lab này?
24. Nếu negative PSS dry-run trả Forbidden do RBAC, test đạt chưa?
25. Một CAPA có đủ nếu chỉ ghi “nhắc developer cẩn thận hơn” không?
26. Nếu RCA chưa chắc chắn nhưng service critical, có được clean recovery có giới hạn không?
27. “Service restored” và “security closed” nên được báo cùng một nhãn không?
28. Tại sao runtime detection phải có tests cả startup shell hợp lệ và shell lạ?
29. Trong dữ liệu khách hàng bị sửa, check backup nào quan trọng hơn chỉ restart Pod?
30. Đóng postmortem cần theo dõi điều gì tiếp theo?

**Đáp án tóm tắt:** (1) availability không chứng minh vulnerability/token/node trust đã xử lý; (2) sự kiện kích hoạt, cơ chế trực tiếp, nguyên nhân nền và yếu tố làm tăng rủi ro; (3) cần reproduction/path evidence; (4) app spawn shell không qua API; (5) Pod UID/container ID/image digest/node/time; (6) đồng hồ nguồn/thu/ingest/analyst; (7) có theo quyết định IR ghi nhận; (8) chỉ chặn scheduling mới; (9) revision cũ có thể vẫn vulnerable; (10) PDB chỉ giới hạn các voluntary evictions phù hợp; (11) source/builder/signature/provenance/patch/test; (12) không, phải phục hồi trust root; (13) cần revoke ở issuer; (14) khi host/runtime boundary có dấu hiệu compromise; (15) không; (16) không; (17) allowed+denied connectivity và dataplane evidence; (18) sensor missing/driver/drop; (19) config mismatch trong demo, không chứng minh incident bảo mật; (20) readiness marker không được tạo; (21) Pod cũ có thể bị controller xóa; (22) không, thường khác; (23) đưa lại broken config; (24) chưa, INCONCLUSIVE; (25) không, cần control+owner+test; (26) có với approval/compensating controls; (27) không; (28) giảm false positives mà giữ coverage; (29) integrity/transaction/PITR; (30) CAPA verified, lessons learned và tests chống tái diễn.

## 47. Tài liệu tham khảo chính thức và giới hạn phiên bản

Tham khảo theo phiên bản Kubernetes, Docker, CNI, registry, cloud provider và quy định của tổ chức:

- [NIST SP 800-61 Rev. 3 (2025) — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — Detect/Respond/Recover tích hợp NIST CSF 2.0 và improvement.
- [NIST SP 800-184 — Guide for Cybersecurity Event Recovery](https://csrc.nist.gov/pubs/sp/800/184/final) — lập kế hoạch và đánh giá phục hồi.
- [NIST SP 800-86 — Integrating Forensic Techniques into Incident Response](https://csrc.nist.gov/pubs/sp/800/86/final) — bằng chứng/forensic workflow.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollout, pause/resume, revision và conditions.
- [Kubernetes — Rolling Update a Deployment](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/) — rollout status, strategy và canary basics.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — readiness, status và container restarts.
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — probe semantics.
- [Kubernetes — Disruptions and PDB](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — voluntary/involuntary disruptions, giới hạn PDB.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Restricted/Baseline.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit event, policy/backends.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — egress/ingress policy semantics.
- [Kubernetes — Volumes & Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC/storage lifecycle.
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/) — CSI snapshot requirements.
- [Kubernetes — Configuring a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root, capabilities, seccomp, APE.
- [Docker — Container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/) — container metadata/state.
- [Docker — Container logs](https://docs.docker.com/reference/cli/docker/container/logs/) — stdout/stderr and driver considerations.
- [Docker — Container diff](https://docs.docker.com/reference/cli/docker/container/diff/) — writable layer path changes.
- [Docker — Storage overview](https://docs.docker.com/engine/storage/) — writable layers và volumes.
- [Falco documentation](https://falco.org/docs/) — runtime process/file/network detection.
- [SLSA Supply-chain Levels for Software Artifacts](https://slsa.dev/spec/) — build provenance model và supply-chain controls.

**Giới hạn học thuật và vận hành:** các lệnh Docker/Kubernetes trong lab là hướng dẫn, **chưa chạy** trên host/cluster thật; BusyBox tag/namespace/URLs là ví dụ phải được thay bằng phiên bản, image digest và môi trường được kiểm chứng. NIST SP 800-61 Rev. 3 là phiên bản hoàn tất từ tháng 4/2025, thay thế bản Rev. 2; không dùng tài liệu cũ như thể là revision mới nhất.

## 48. Ghi nhớ

**Phân tích nguyên nhân, phục hồi dịch vụ và cập nhật biện pháp phòng vệ là một vòng khép kín.** RCA phải tách sự thật quan sát với giả thuyết, giải thích trigger, execution path, blast radius và detection gaps. Recovery phải khôi phục từ image/node/data/identity đáng tin, không chỉ tạo Pod mới hay rollback về revision cũ; phải xác minh sức khỏe dịch vụ **và** image provenance, RBAC, Secret revocation, egress enforcement, runtime telemetry, data integrity bằng cả positive/negative tests. Sau sự cố, mỗi phát hiện cần biến thành CAPA có owner, deadline và bằng chứng hiệu quả, còn các khoảng UNKNOWN phải được ghi rõ. Chỉ coi sự cố đã khép lại khi rủi ro còn lại được đánh giá và chấp thuận, hành vi gây lỗi không tái diễn trong kiểm thử phù hợp và runbook/CI/detection đã được cải tiến.