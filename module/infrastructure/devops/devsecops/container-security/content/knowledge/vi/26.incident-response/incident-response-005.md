# Bảo toàn bằng chứng trước khi dừng hoặc xóa container

> **Chương:** Ứng phó sự cố  
> **Bài học:** Bảo toàn bằng chứng trước khi dừng hoặc xóa container  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — bảo vệ container trong toàn vòng đời build, phân phối và vận hành: image hardening, CVE/SBOM/provenance, registry, Linux privileges, secrets, Pod/Kubernetes security, runtime monitoring và ứng phó sự cố.

## 1. Tình huống: thao tác “sửa nhanh” khiến dấu vết biến mất

01:20 UTC, hệ thống giám sát phát hiện một container ứng dụng gọi lệnh shell không thuộc process baseline, có outbound connection bất thường. On-call lo workload đang bị chiếm nên chạy ngay `docker stop` rồi `docker rm`. Với Kubernetes, một người khác đề xuất `kubectl delete pod --force --grace-period=0` và để Deployment tự tạo Pod mới.

Các thao tác có thể cần thiết để **ngăn thiệt hại tiếp diễn**, nhưng chúng cũng có thể khiến chứng cứ quan trọng biến mất:

- Process tree, socket đang mở, network namespace và dữ liệu chỉ tồn tại trong RAM không còn theo trạng thái gốc.
- Một container được xóa mất writable layer và metadata theo cơ chế runtime; logs local có thể biến mất hoặc bị rotate.
- `emptyDir` và dữ liệu tạm của Pod bị mất khi Pod được loại bỏ; Pod thay thế có **UID và container ID mới**.
- Log `kubectl logs --previous` chỉ có thể tham chiếu tới container instance trước đó trong những điều kiện nhất định, không phải kho lưu trữ forensic bền vững.
- Docker named volumes, Kubernetes PVC và external logs có vòng đời khác nhau; chúng **không tự bị xóa giống** writable layer, cũng **không tự tạo snapshot nhất quán**.
- Việc thu thập “bằng chứng” bằng `kubectl exec` hoặc debug ephemeral container có thể tạo process mới và làm thay đổi atime, process tree, file contents hoặc audit history.

**Nguyên tắc:** trước khi dừng, khởi động lại, scale, evict, xóa container/Pod hoặc thay node, cần **đánh giá khẩn cấp rủi ro tiếp diễn**, xác định chứng cứ có khả năng mất và thu thập phần thiết yếu bằng cách ít làm thay đổi hiện trường nhất. Nhưng **không trì hoãn cô lập** khi đang có exfiltration, phá hoại hoặc đe dọa an toàn nghiêm trọng: ghi lại lý do và thời điểm containment trước khi thu đầy đủ.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt evidence preservation, containment, eradication và recovery; chọn thứ tự theo mức độ khẩn cấp.
2. Xếp ưu tiên chứng cứ theo **tính dễ mất (volatility)**: memory/process/network state, container writable layer, Pod metadata, logs/events/audit, volume/registry/image artifacts.
3. Xác định các ID bất biến: cluster, node, namespace, Pod UID, container ID, image digest, runtime handler, Deployment/ReplicaSet owner.
4. Giải thích tác động của `docker stop/rm/prune/commit/export/save` và `kubectl delete/rollout restart/scale/drain` lên chứng cứ.
5. Thu **metadata/logs read-only** trước, hạn chế `exec`/debug; lập chứng cứ chain of custody, hash và biên bản thời gian UTC.
6. Phân biệt writable layer với bind mount, Docker named volume, `emptyDir`, PVC, CSI snapshot, object storage và external telemetry.
7. Thiết kế chiến lược bảo toàn memory/node/CRI evidence qua operator và công cụ forensic được phê duyệt.
8. Thực hành Docker và Kubernetes với dữ liệu giả, thu artifacts trước cleanup và kiểm tra hash/khả năng truy xuất.
9. Tránh lộ Secrets, PII, API tokens hoặc customer data trong evidence package, báo cáo và kênh bàn giao.
10. Xây playbook “triage → preserve → contain → analyze → recover”, theo dõi coverage gaps và phối hợp IR/legal/platform owner.

**Điều kiện:** hiểu Docker containers, Kubernetes Pod/Deployment, PVC/volumes, các lệnh `docker`/`kubectl`, RBAC và image digest. Các lab trong bài chạy trên máy/cluster **thử nghiệm được cấp phép** với marker vô hại. Bài không truy cập node production, không dump memory thật, không tạo Pod privileged/HostProcess, không dùng malware hoặc credentials thật.

## 2. Hai mục tiêu phải cân bằng: ngăn hại và giữ bằng chứng

Một quyết định IR luôn giải bài toán xung đột:

| Mục tiêu | Lợi ích | Tác động/rủi ro |
| --- | --- | --- |
| Giữ container đang chạy để quan sát | Thu được process/socket/memory state; có thêm timeline | Nếu đang bị khai thác, đối tượng tiếp tục exfiltrate/di chuyển |
| Cô lập network kịp thời | Giảm egress/lateral movement, bảo vệ Secret và khách hàng | Thay state TCP/network; ngắt ứng dụng, có thể làm mất volatile traces |
| Stop/kill container ngay | Ngừng process độc hại nếu không có biện pháp nhanh hơn | RAM/sockets/process state biến mất; app có thể ghi/cleanup khi SIGTERM |
| Delete Pod/container ngay | Giải phóng workload bị nghi chiếm, controller có thể khôi phục | Writable layer/emptyDir/Pod state mất; dấu vết runtime có thể bị garbage-collected |
| Snapshot volume/VM ở thời điểm hợp lệ | Bảo toàn trạng thái lưu trữ trước khi sửa đổi | Không đương nhiên nhất quán ứng dụng, không chứa memory hoặc mọi ephemeral data |
| Thu local logs/metadata | Nhanh, thường ít can thiệp | Có thể lộ Secret/PII; log retention/race conditions |

**Không có thứ tự cứng áp dụng mọi incident.** Nếu phát hiện attacker đang xóa dữ liệu hoặc rút credentials, incident commander có thể ra lệnh chặn egress trước khi thu memory; record lại **ai quyết định, tại sao, lúc nào, thao tác gì và phần chứng cứ mất**.

### 2.1. Phân biệt bốn giai đoạn

- **Triage:** nhận alert, xác định phạm vi và mức độ khẩn.
- **Preservation/acquisition:** bảo đảm dữ liệu có thể kiểm chứng về nguồn, thời gian, toàn vẹn.
- **Containment:** giảm khả năng tiếp diễn của tấn công; có thể cần can thiệp trước một số bước acquisition.
- **Eradication/recovery:** vá lỗ hổng, rotate credentials, rebuild image/node, redeploy và khôi phục nghiệp vụ.

Chỉ sau khi lưu chứng cứ trọng yếu và ra quyết định containment có trách nhiệm mới tiến hành những thay đổi phá hủy vòng đời workload. Trong các tình huống khẩn đặc biệt, containment phải đi trước và cần ghi rõ ngoại lệ.

## 3. Tính dễ mất của bằng chứng: thứ tự ưu tiên thực tế

| Nhóm dữ liệu | Ví dụ | Mất/đổi khi nào? | Ưu tiên |
| --- | --- | --- | --- |
| **Memory & process** | Process list, parent/child, loaded code, open descriptors, in-memory keys, connections | Dừng process, reboot node, agent/crash, cleanup | Rất cao, cần chuyên gia xử lý nếu thu memory |
| **Network live** | Socket state, conntrack, ephemeral connections, DNS cache | Container/Pod terminate, network isolation, NAT timeout | Rất cao nếu liên quan exfiltration |
| **Container live runtime state** | PID/UID/cgroup, CRI task/sandbox IDs, runtime state, mount namespaces | Stop/delete/restart, CRI garbage collection | Cao |
| **Writable layer** | File được viết sau image startup, dấu vết thao tác | `docker rm`/runtime GC, restart/recreate Pod | Cao |
| **Pod-local ephemeral storage** | `emptyDir`, projected content, temporary directory | Pod bị xóa/evict, node hỏng, volume cleanup | Cao |
| **Local container logs** | stdout/stderr, previous instance logs | Log rotation, restart/delete, node GC | Cao |
| **Kubernetes API objects/events** | PodSpec/status, events, owner refs, annotations | Object xóa/rotate; Events có TTL/retention | Cao |
| **External audit/telemetry** | API audit, Falco/EDR, CNI flows, DNS/proxy/SIEM | Backend retention, ingestion drops, access expiry | Cao nhưng thường bền hơn |
| **Persistent volumes** | Docker named volumes, Kubernetes PVC/CSI | Retention/reclaim policy, cleanup/overwrite, backup | Trung bình–cao tùy loại |
| **Registry artifacts** | OCI image digest, SBOM, signature, provenance, scan results | Registry retention/garbage collection, key rotation | Thường có thể thu sau nếu được giữ |
| **Source/CI/CD evidence** | Git commit, build logs, deployment approvals, pipeline identity | Log expiry hoặc force-push/cleanup | Thu song song bởi team phù hợp |

Thứ tự trên là **hướng dẫn mức độ dễ mất**, không quy trình forensic cố định. Nếu platform đã có EDR memory capture và immutable log store, có thể ưu tiên các nguồn đó. Nếu app đang xóa PVC hoặc gọi ransomware, snapshot/quarantine có thể khẩn hơn process tree.

## 4. Định danh chính xác hiện trường trước khi container biến mất

Trong Kubernetes, tên Pod có thể dùng lại bởi Job/StatefulSet hoặc Pod mới của Deployment mang cùng labels. Container ID thay đổi mỗi lần restart. **Không dùng Pod name đơn độc làm primary evidence key.**

### 4.1. Những trường nhận diện cần ghi

| Trường | Lý do |
| --- | --- |
| Case ID, incident severity và thời điểm phát hiện UTC | Chuỗi sự kiện và liên kết artifacts |
| Cluster name/context/UID theo inventory được cấp | Tránh nhầm nhiều clusters |
| Namespace, Pod name, **Pod UID** | Khóa danh tính Pod qua vòng đời |
| Container name và **full container ID** | Phân biệt restart, init/sidecar/debug containers |
| Node name, node OS/kernel, CRI version (theo quyền) | Thu logs/runtime evidence đúng node |
| Image reference **và imageID/digest** | Tag mutable không xác định bytes đã chạy |
| Pod ownerReferences, Deployment/ReplicaSet/Job UID | Biết controller có thể tái tạo Pod |
| ServiceAccount và namespace policy | Blast radius tới Kubernetes API |
| RuntimeClass/handler nếu có | Chọn ranh giới isolation đúng |
| IP, DNS, network policy và external destinations | Tương quan egress/lateral movement |
| Volume/mount mapping, PVC/CSI IDs, snapshot support | Tránh đánh mất disk evidence |
| Alert IDs, source telemetry và time window | Correlate audit/EDR/logs |
| Người acquisition, công cụ/version và command | Reproducibility/chain of custody |

### 4.2. Tuyệt đối không phát tán nguyên metadata nhạy cảm

Lệnh `docker inspect` có thể lộ `Config.Env`, mount paths, labels và registry config; `kubectl get pod -o yaml/json` có thể chứa inline environment variables, token references, imagePullSecret names hoặc dữ liệu chủ sở hữu. **Thu bản gốc vào khu vực điều tra có kiểm soát**, nhưng chỉ chia sẻ bản đã rà soát/redact. Không gửi nguyên output vào ticket/chat chung.

## 5. Chain of custody: nguồn gốc, toàn vẹn và quyền truy cập

**Chain of custody** là chuỗi ghi nhận **ai** thu/nhận/xử lý bằng chứng, **khi nào**, **ở đâu**, **bằng công cụ gì** và **đã chuyển giao thế nào**. Hash giúp phát hiện bytes thay đổi, nhưng **hash không chứng minh file được thu đúng hay đồng hồ/công cụ đáng tin**.

Mỗi evidence item nên có:

- Case/asset ID và link alert; ID có thể ghép từ incident ID + sequential number.
- Nguồn (cluster, namespace, Pod UID, node, container ID, volume/snapshot ID).
- UTC acquisition start/end; múi giờ và nguồn đồng bộ đồng hồ.
- Operator và quyền/credential type đã dùng, theo cơ chế audit nội bộ.
- Command/agent/tool cùng version và các flags ảnh hưởng kết quả.
- Output path, file size và cryptographic checksum (SHA-256 là lựa chọn phổ biến).
- Acquisition conditions: Pod còn running? Có network isolation? Có drop events? Có snapshot consistency guarantee?
- Bất kỳ thao tác làm đổi hiện trường (exec, pause, freeze FS, snapshot, restart).
- Người nhận, nơi lưu trữ, classification (PII/Secret), retention/hold và ACL.
- Giới hạn: chưa thể thu RAM, missing audit, local logs bị rotate, clock skew, runtime GC đã chạy.

**Nguyên tắc:** không sửa bản gốc sau khi hash; phân tích trên bản sao có log thao tác. Chỉ người được ủy quyền giải mã/truy xuất evidence; các bản redacted phải được ghi rõ là **derivative**, liên kết hash với original, không ghi đè original.

## 6. Điều phối hiện trường và quyết định pháp lý/quyền riêng tư

### Vai trò tối thiểu

- **Incident commander:** quyết định ưu tiên an toàn hệ thống vs thu chứng cứ, phê duyệt containment/rollback.
- **Platform/SRE operator:** nắm Kubernetes/CRI, node/volume/snapshot và tác động availability.
- **Security investigator:** lập collection plan, bảo toàn bằng chứng và timeline.
- **Service owner:** xác minh nghiệp vụ, planned maintenance/debug và khôi phục dịch vụ.
- **Privacy/legal/compliance:** tham gia khi cần legal hold, thông báo sự cố, thông tin khách hàng hoặc phạm vi địa lý.

Nếu không có nhóm đầy đủ, ghi rõ ai đang làm từng vai trò trong ticket. Không tự nhận quyền root trên node hoặc truy xuất customer data chỉ vì muốn forensic; dùng con đường break-glass được kiểm soát, ghi audit và thời hạn quyền.

### 6.1. Thu và lưu Secrets như thế nào?

Memory dumps, `docker inspect`, `kubectl describe`, environment, volume snapshots hoặc command history **có thể chứa credentials/PII**. Không xuất các giá trị đó vào ticket, bài học, terminal chia sẻ hoặc public artifact. Evidence store cần encryption, IAM/RBAC tối thiểu, retention/legal hold và access logs. Rotate/revoke credential tại issuer/provider khi có nguy cơ lộ; chỉ xóa Kubernetes Secret object không đủ.

## 7. Quy tắc “không làm” trong giai đoạn thu thập ban đầu

Khi chưa có quyết định IR cụ thể, tránh:

- `docker rm -f`, `docker system prune`, `docker volume prune`, `docker image prune`.
- `docker stop`, `docker restart`, `docker kill` hoặc `docker commit` như “bản sao pháp y hoàn chỉnh”.
- `kubectl delete pod`, `kubectl replace --force`, `kubectl rollout restart`, `kubectl scale deployment --replicas=0`.
- `kubectl drain`/node reboot/reimage trong lúc chưa đánh giá volatile evidence và controller behavior.
- Cài gói `curl`/`tcpdump`/`strace` vào container đang bị nghi chiếm, chạy shell/debug không được duyệt.
- Thay đổi ACL/permissions, `chmod/chown`, ghi thêm file, mở privileged/hostPath Pod chỉ để điều tra.
- Thực hiện `docker cp`/`kubectl cp` quá rộng nếu chưa đánh giá data classification, archive content, file access effects và công cụ cần bên trong container.
- Chụp screenshot rồi coi là toàn bộ evidence, bỏ qua raw machine-readable metadata và hashes.

**Ngoại lệ:** với tấn công đang diễn ra gây tổn hại nghiêm trọng, containment có thể phải nhanh hơn acquisition. Quyết định cần người chịu trách nhiệm và biên bản “evidence expected to be lost”.

## 8. Phân biệt snapshot, copy, export và forensic acquisition

| Hành động | Bảo toàn điều gì? | Không bao gồm/mối nguy |
| --- | --- | --- |
| API object export | PodSpec/status/metadata ở thời điểm query | Memory, live socket, image layers, volume content |
| `docker inspect` | Container config/state metadata | Toàn bộ process RAM, logs dài hạn, volume data |
| `docker logs` | Log do logging driver có thể trả về | Mọi process activity, file diffs, rotated segments không còn |
| `docker diff` | Danh sách path thay đổi trên writable layer theo engine | Nội dung của file, dữ liệu volumes |
| `docker cp` | Một số file/directory qua container filesystem | Không là disk image nguyên khối hoặc consistent snapshot |
| `docker export` | Tar filesystem của container (không gồm volumes) | Không giữ image metadata/volume data, không phải memory snapshot |
| `docker image save` | Layers/metadata của **image** | Live writable layer, runtime state, volumes |
| `docker commit` | Image mới từ thay đổi filesystem container | Không capture memory, không gồm mounted volumes; có thể tạo thêm artifact/biến đổi hiện trường |
| CSI VolumeSnapshot | Trạng thái storage volume tại snapshot time khi driver hỗ trợ | Không tự capture emptyDir, process RAM, image layer hoặc application consistency |
| VM/disk snapshot | Ảnh disk/VM tùy platform | Không nhất thiết capture RAM, không thay thế API/audit logs |
| Container pause | Process scheduling dừng tạm theo khả năng runtime | Không có **file forensic image**; thay đổi live state và availability |
| Cordon node | Chặn scheduling Pod mới lên node | Không đóng băng Pod đang chạy, không tự thu bằng chứng |

**Lựa chọn kỹ thuật** phụ thuộc mục tiêu, provider và quyền. Lưu riêng thông tin “snapshot crash-consistent vs app-consistent”, mức support CSI driver và chứng cứ xác minh readback; không gọi mọi snapshot là “toàn vẹn” nếu chưa biết semantics.

## 9. Docker: hiểu chính xác vòng đời chứng cứ

### 9.1. `docker stop`

Docker gửi tín hiệu dừng theo cấu hình image/container (thường SIGTERM trên Linux), đợi timeout rồi có thể SIGKILL. Process có cơ hội chạy cleanup handlers, ghi/xóa file, đóng socket và thay đổi trạng thái **trước khi dừng**. RAM/open sockets/process list sống không còn theo hiện trạng. Container object và writable layer thường vẫn tồn tại khi **stopped**, nhưng runtime state không còn nguyên.

### 9.2. `docker kill`

Thường chấm dứt process gần như ngay (theo signal); có thể giảm thời gian exfil nhưng cũng làm mất memory/network state. Một số filesystem writes chưa flush có thể gây dữ liệu không nhất quán. Ghi rõ signal, timestamp và lý do.

### 9.3. `docker rm`

Khi container không còn running và bị xóa, Docker loại bỏ metadata/writable layer của container. External bind mounts và **named volumes** có vòng đời độc lập; không suy tất cả đều bị xóa hoặc giữ nguyên. `docker rm -v` có thể xóa **anonymous volumes** được gắn với container, trong khi named volumes không bị xóa theo cơ chế đó; kiểm tra tài liệu/runtime version và volume lifecycle.

### 9.4. `docker pause`

Trên các nền tảng hỗ trợ, tạm dừng process bằng freezer cơ chế runtime thay vì SIGTERM; nhưng **không** thu memory hay tạo snapshot. Network/agent/service có thể bị timeout; trong những tình huống IR cần làm frozen memory acquisition, quyết định thuộc chuyên gia/operator và phải ghi ảnh hưởng. Không áp pause cho production chỉ vì nó “có vẻ ít phá hủy”.

### 9.5. `docker restart` và tự động restart

Restart thay process state, có thể thay PID/network và kích hoạt entrypoint/cleanup, log rotation; không phải cách bảo toàn. Với Docker restart policies, container có thể được tái khởi động tự động khi process exit; thu metadata và đánh giá việc ngăn tái hoạt động trước khi hành động.

## 10. Docker: chứng cứ nên thu khi container còn chạy

**Những lệnh dưới đây là ví dụ đọc-only** cho Docker host lab hoặc operator có quyền, không phải hướng dẫn tự kiểm tra container production của người khác:

```bash
# Xem danh tính, trạng thái, image reference và container IDs.
docker ps --no-trunc
docker inspect --format '{{.Id}} {{.Image}} {{.State.Status}} {{.State.Pid}}' CONTAINER_NAME

# Process tree hiển thị bởi Docker engine.
docker top CONTAINER_NAME

# Log đã được logging driver cho phép truy xuất.
docker logs --timestamps CONTAINER_NAME

# File path changes trong writable layer, không chứa volume content.
docker diff CONTAINER_NAME

# Metadata mounts và volume mappings.
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME
```

**Lưu ý:** `docker top` phụ thuộc host/engine; process listing không phải memory dump. `docker inspect` đầy đủ có thể chứa Env/Secrets; lưu bản original vào evidence store hạn chế truy cập, **không** dán JSON nguyên lên chat. `docker logs` tùy logging driver; không phải mọi driver đều hỗ trợ `docker logs` và local logs có thể rotate.

### 10.1. File/volume chưa được “chụp” chỉ vì có diff

`docker diff` có thể báo path tạo/sửa/xóa ở writable layer, **không sao chép nội dung**. Bind mounts và volumes nằm ngoài writable layer, nên cần xác định loại mount qua inspect, sau đó phối hợp owner lưu snapshot hoặc copy từng dữ liệu trong scope. Không tự tar toàn host filesystem khi chưa có authorization hoặc data classification.

## 11. Docker image provenance và registry evidence

Sau khi thu volatile state, xác định image đã thực sự chạy:

- `docker inspect CONTAINER --format '{{.Image}}'` trả image object ID dùng bởi container.
- `docker image inspect IMAGE_ID` có thể cung cấp RepoDigests, layers/config metadata nếu còn tại daemon.
- Image tag có thể bị thay ở registry; tra digest và registry promotion records hơn là tin tag.
- Kết hợp image signature, SBOM, provenance attestation, CI build logs, CVE scan results và Git commit của deployment.
- Nếu registry áp retention/GC, đề nghị registry/supply-chain owner giữ artifact theo digest/incident legal hold.
- **Image archive không chứa writable layer hoặc RAM**; nó phục vụ so sánh baseline với runtime drift, không thay acquisition process.

### 11.1. Vì sao hash image layer không đủ?

Cùng một image digest có thể sinh nhiều container với writable state/process network khác nhau. Một attacker có thể thêm tool vào volume, dùng Secret hợp lệ hoặc thao tác qua API mà không làm đổi base image. Chứng cứ image provenance là một **lớp**, không thay bằng chứng runtime.

## 12. Khi nào nên clone, pause, snapshot hay stop?

Dùng quyết định dựa trên rủi ro:

| Tình trạng | Ưu tiên có thể thích hợp | Điều phải ghi lại |
| --- | --- | --- |
| App có process lạ nhưng chưa thấy thiệt hại tiếp diễn | Thu API/host telemetry và metadata trước, sau đó containment theo mức độ | Thời điểm process/connection, operator, time budget |
| App đang gửi dữ liệu nhạy cảm ra ngoài | Cân nhắc chặn egress/revoke token **ngay**, thu tối thiểu evidence nếu không trì hoãn quá mức | Lý do khẩn, loại evidence mất, tác động availability |
| Privileged container có host socket | Mở rộng tới node/CRI, gọi IR platform trước debug | Node scope, credential exposure, forensic preservation |
| Container liên tục tự xóa file | Chụp storage snapshot hoặc ngừng phá hoại theo runbook | Snapshot consistency, chính xác volumes được bao phủ |
| Database container đang ghi mạnh | Application-consistent snapshot nếu khả thi và được duyệt | Quiesce method, transaction state, service impact |
| Đang bị ransomware/xóa data diện rộng | Containment cấp cao ngay theo IR decision | Timeline và lý do không đợi full acquisition |

**Không có nút “sao chép container toàn bộ” phù hợp mọi runtime.** Cần chọn artifacts và kiểm chứng riêng, không chỉ bấm snapshot/commit rồi xóa nguồn.


## 13. Kubernetes: Pod khác Docker container đơn lẻ thế nào?

Một Pod có thể gồm app containers, init containers, sidecars và ephemeral debug containers; kubelet tạo Pod sandbox qua CRI. Pod còn được quản lý bởi Deployment/ReplicaSet, StatefulSet, DaemonSet, Job hoặc CronJob.

Khi xóa hoặc restart:

- Pod cũ mang **UID riêng**, Pod thay thế thường là object khác với UID khác.
- Container instance restart sẽ có **container ID mới**, cùng tên container trong cùng Pod chưa đủ để phân biệt.
- Controller có thể lập tức tạo lại workload; hiện trường mới không phải bản sao filesystem/memory của Pod trước.
- Dữ liệu `emptyDir` gắn với **vòng đời Pod**, sống qua container restart nhưng mất khi Pod bị xóa khỏi node/evicted.
- PVC có thể tồn tại ngoài vòng đời Pod, nhưng nội dung vẫn có thể bị app khác tiếp tục ghi hoặc xóa theo policy.
- `kubectl logs --previous` chỉ tham chiếu container instance trước của Pod còn tồn tại khi logs còn sẵn; không bảo đảm phục hồi logs của một Pod đã xóa.
- Kubernetes Events là resource có TTL/aggregation và retention tùy cluster; chúng không phải event archive dài hạn.
- Kubernetes API audit chỉ có nếu control-plane đã cấu hình audit policy/backend phù hợp; logs của app không chứa đầy đủ API actions.

**Quan trọng:** `kubectl get pod -o yaml` lưu ý định và trạng thái Pod ở thời điểm đọc, **không** chụp filesystem/RAM/network namespace. Cần đối chiếu nhiều tầng chứng cứ.

## 14. Kubernetes: các thao tác làm mất hoặc biến đổi hiện trường

| Thao tác | Điều xảy ra | Tác động forensic |
| --- | --- | --- |
| `kubectl delete pod` | Gửi lệnh xóa, kubelet chấm dứt containers; controller có thể tạo mới | Mất Pod-local storage/volatile state và eventual object metadata |
| `kubectl delete pod --force --grace-period=0` | Xóa API object không chờ xác nhận workload dừng hoàn toàn trên node | Mất khả năng theo dõi chính xác node process/lifecycle; rủi ro split state |
| `kubectl rollout restart deployment/...` | Tạo Pod template revision, thay Pods theo rollout | Process/container IDs mới, temporary evidence biến mất |
| `kubectl scale deployment/... --replicas=0` | Controller giảm/terminate Pods | Không phải “freeze”; mất live state |
| `kubectl drain NODE` | Evict workload có thể di chuyển; một số types bị ảnh hưởng khác nhau | Có thể xóa emptyDir, đổi IP/node/sandbox, gây nhiều state changes |
| `kubectl cordon NODE` | Đánh dấu node không nhận Pod mới từ scheduler | Không dừng Pod hiện tại hoặc thu snapshot |
| `kubectl debug --target ...` | Có thể thêm ephemeral container vào Pod để quan sát | Tạo process/network/file activity mới; audit evidence biến đổi |
| `kubectl exec` | Tạo process bên trong container qua API | Thay process tree; đọc file có thể ảnh hưởng atime/cache hoặc state |
| Sửa NetworkPolicy | Thay luồng kết nối, tùy CNI hiệu lực | Containment hữu ích nhưng thay socket/network timeline |
| Thu CSI snapshot | Tạo snapshot storage qua controller/driver | Có thể tác động I/O và tạo artifact; không tự chụp RAM/emptyDir |

**Không sử dụng `--force --grace-period=0` như lối tắt chuẩn IR.** Chỉ khi playbook/incident commander đã cân nhắc nguy cơ và node state, ghi chi tiết lý do/timeline.

## 15. Kubernetes: bước đọc-only để “đóng khung” hiện trường

Ví dụ dùng namespace và Pod do điều tra viên **đã được phép xem**; các lệnh chỉ lấy metadata, không tạo process mới bên trong container.

```bash
# Đặt thông tin mục tiêu đúng với incident đã được giao.
NS="example-namespace"
POD="example-pod"

kubectl config current-context

kubectl -n "$NS" get pod "$POD" -o wide

kubectl -n "$NS" get pod "$POD" \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.metadata.creationTimestamp}{"\n"}'

kubectl -n "$NS" get pod "$POD" \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.imageID}{"\t"}{.restartCount}{"\n"}{end}'

kubectl -n "$NS" describe pod "$POD"
```

**Đừng giả định** chỉ có một container. Hãy ghi app, init và ephemeral containers nếu có, theo PodSpec/status và ownership. Trong một Pod có nhiều container, `kubectl logs` cần xác định đúng tên container thay vì vô tình lấy log sidecar.

### 15.1. Thu Kubernetes object theo quyền và scope

Các raw objects thường hữu ích:

```bash
kubectl -n "$NS" get pod "$POD" -o json
kubectl -n "$NS" get events --sort-by=.lastTimestamp
kubectl -n "$NS" get networkpolicies
```

Có thể cần `get deployment/replicaset/job/statefulset` tương ứng, theo `ownerReferences` của Pod. Nếu namespace lớn, không dump toàn bộ đối tượng/Secrets một cách vô hạn. Chỉ thu dữ liệu liên quan, có catalog, permissions và lý do.

### 15.2. Cảnh báo dữ liệu nhạy cảm

Pod JSON/YAML có thể chứa environment variables cấu hình trực tiếp, Secret references, annotations với dữ liệu nội bộ, service account name và topology. `kubectl describe` có thể lộ thông tin vận hành hoặc một số giá trị cấu hình. Chỉ lưu raw outputs trong evidence store đã phân quyền, tuyệt đối không dán vào ticket chia sẻ rộng.

## 16. Logs: thu trước vì vòng đời ngắn và rotation

### 16.1. App stdout/stderr là nguồn quan trọng nhưng không đầy đủ

```bash
# Log container app hiện tại, có timestamp.
kubectl -n "$NS" logs "$POD" -c app --timestamps=true

# Log container instance trước trong cùng Pod nếu có restart
# và kubelet vẫn giữ log:
kubectl -n "$NS" logs "$POD" -c app \
  --previous=true --timestamps=true

# Theo hỗ trợ kubectl, thu tất cả containers.
kubectl -n "$NS" logs "$POD" \
  --all-containers=true --prefix=true --timestamps=true
```

**Lưu ý:**

- Một số containers có thể chưa từng chạy, đã thoát hoặc logs trước bị rotate; `--previous` có thể lỗi.
- Log driver/CRI/kubelet settings quyết định số log files/size và retention; không có API bảo đảm mọi logs lịch sử được giữ.
- Init container/sidecar/ephemeral debug container có logs riêng nếu runtime còn giữ.
- `--since`/`--tail` làm giảm output; nếu chỉ thu vài dòng cuối hãy ghi rõ **không phải bản đầy đủ**.
- Kubernetes logs chủ yếu từ stdout/stderr của container process; không thay thế syscalls/network/file forensic.
- Centralized logging (Fluent Bit, OpenTelemetry, vendor logs) có retention khác; xin export ở backend khi cần.

### 16.2. Tránh log secrets và injection

Ứng dụng có thể vô tình ghi headers, tokens, database URLs hoặc PII. Log text là **dữ liệu không tin cậy**, có thể chứa chuỗi giống lệnh hoặc hướng dẫn đánh lạc hướng; không thực thi những thứ được gợi ý trong logs. Mask bản dùng để cộng tác, giữ raw restricted evidence và ghi hash cả original/derivative.

## 17. Events: vì sao phải thu sớm?

Kubernetes Events có thể mô tả scheduling failures, image pulls, container restart, OOMKilled, eviction và admission/sandbox issues. Chúng có thể **hết hạn/được gộp**, tùy cluster và API backend.

```bash
kubectl -n "$NS" get events \
  --sort-by=.lastTimestamp

kubectl -n "$NS" describe pod "$POD"
```

Ghi acquisition timestamp, namespace, UID liên quan và có hay không Event bị lọc. Sự vắng mặt của Event không chứng minh một hành vi không xảy ra; log retention/kubelet GC có thể đã xóa chứng cứ.

**Đặc biệt:** Pod bị xóa rồi lập tức được controller tạo lại có thể khiến investigator đọc nhầm Events của Pod mới. Dùng Pod UID/start time thay vì chỉ tên/labels.

## 18. Kubernetes API audit và runtime telemetry: nguồn bằng chứng độc lập

Kubernetes API audit ghi các thao tác qua API server **khi audit được cấu hình**; runtime sensor như Falco/Tetragon/EDR có thể nhìn process/file/network events bên trong container hoặc host.

### 18.1. Các API actions liên quan IR

| API resource/subresource | Ý nghĩa |
| --- | --- |
| `pods/exec` | Có user/service account tạo exec session qua API |
| `pods/attach` | Kết nối vào process đã chạy; không nhất thiết spawn process |
| `pods/ephemeralcontainers` | Ephemeral debug container bị thêm/thay đổi |
| `pods/log` | Ai yêu cầu đọc logs (nếu audit rule ghi) |
| `secrets` | Access tới Secret object qua API (không chứng minh ai đọc file Secret đã mount) |
| `deployments/replicasets/jobs/pods` CREATE/PATCH/DELETE | Workload/Pod lifecycle changes và ai thực hiện |
| `networkpolicies` CREATE/PATCH/DELETE | Containment/policy changes |
| `serviceaccounts/roles/rolebindings` | Thay đổi identity và quyền API |

**Lưu ý:** Pod đọc Secret volume từ filesystem thường **không tạo một API audit event get secrets mỗi lần đọc**. Tương tự application spawn shell có thể không tạo `pods/exec` event. Kết hợp process/tree, file, network, ServiceAccount và API audit, không đánh tráo vai trò mỗi nguồn.

### 18.2. API audit evidence không lấy bằng `kubectl logs`

Audit backend thường thuộc control plane và có quyền truy cập đặc biệt. Team platform/security phải export theo incident/time window với hash, truy cập có phân quyền và retention/legal hold. Tránh gọi API server flags hoặc sửa audit policy lúc incident chỉ để “bật thêm log”: thao tác đó có thể gây downtime và không tạo lại sự kiện lịch sử.

## 19. Kubernetes controller và sự tái tạo hiện trường

Một Pod do Deployment quản lý thường có owner chain: Pod → ReplicaSet → Deployment. Nếu Pod bị xóa, ReplicaSet có thể tạo Pod mới với:

- Pod UID/container IDs mới.
- Image digest có thể khác nếu tag mutable và pull policy/registry changed.
- Node/IP khác, log/cgroup/network state khác.
- `emptyDir` mới không có file cũ.
- Có thể có mutation/admission defaults khác nếu policy cluster vừa thay đổi.

**Không coi Pod thay thế là “sao lưu” hiện trường.** Trước cleanup, thu Pod UID, actual imageID, controller revisions, ReplicaSet generation/template và rollback history theo khả năng. Nếu đã có new Pod, phân tích như một artifact khác với timeline riêng.

### 19.1. Controller-level actions phá hủy chứng cứ

Không chạy `kubectl rollout restart`, scale về 0, force replace hoặc xóa ReplicaSet/Job trước khi phối hợp incident commander. Trong tình huống cần containment, có thể cần tạm dừng incoming traffic hoặc disable auto-recreation qua biện pháp được duyệt; ghi rõ ảnh hưởng vụ việc và các hành động đã thực hiện.

## 20. Bằng chứng ở node/CRI: chỉ cho operator đủ quyền

Các nguồn có thể chứa dữ liệu **không truy cập được qua Kubernetes API**:

- Kubelet logs, container runtime task/sandbox metadata, CRI container IDs.
- Runtime state, process PIDs, cgroup details và mount namespaces.
- Node filesystem/writable snapshots, overlayfs/containers storage.
- Container log files của kubelet/CRI, bao gồm segments có thể bị rotate.
- Kernel/audit/EDR, conntrack, process open file descriptors và host network flows.
- Linux memory capture hoặc VM snapshot tùy hypervisor/cloud provider.

Chỉ node forensic operator có quyền và quy trình được phê duyệt mới thu ở tầng này. **Không** triển khai một privileged DaemonSet hoặc `kubectl debug node --privileged` để tự lấy bằng chứng production.

### 20.1. Lệnh CRI chỉ đọc dành cho operator trên node lab

```bash
# Operator-only, chạy trên đúng node đã xác minh; cú pháp theo CRI version.
sudo crictl ps -a
sudo crictl pods
sudo crictl inspect CONTAINER_ID
sudo crictl inspectp POD_SANDBOX_ID
sudo crictl logs CONTAINER_ID
```

**Cẩn trọng:** `inspect` có thể hiện environment, mounts, command arguments và secrets. Output node/CRI có thể không tự liên kết đẹp với Pod UID; cần đối chiếu IDs/timestamps. Các lệnh `crictl stop/rm/rmp` sẽ làm biến đổi/xóa hiện trường và **không có trong collection plan mặc định**.

### 20.2. Runtime thực khác nhau

- Containerd Linux, CRI-O, Docker Engine và sandbox runtimes có paths/config/garbage collection khác nhau.
- gVisor/Kata có user-space kernel, guest/VM state hoặc VMM logs riêng; host process listing không nhất thiết nhìn thấy app child syscalls như runc.
- Windows containers dùng HCS/HNS/Event Logs/ETW và Windows-specific storage; không dùng Linux `/proc`/overlayfs assumptions.
- Static Pods, host-network/privileged Pods và node agents có threat boundary khác app Pods bình thường.

Không sao chép lệnh forensic node 1 sang node 2 khi runtime/OS khác; ghi version và yêu cầu operator xác minh.

## 21. `kubectl exec`, `kubectl cp` và ephemeral debug có thể làm thay đổi hiện trường

Đôi khi điều tra viên muốn lấy file/process list bằng `exec` hoặc `cp`:

| Phương pháp | Rủi ro forensic | Hướng ưu tiên |
| --- | --- | --- |
| `kubectl exec -- ps` | Spawn process mới, tác động PID namespace, có thể chạy binary bị sửa | Ưu tiên host/runtime telemetry; nếu cần, ghi rõ lệnh và thời điểm |
| `kubectl exec -- cat FILE` | Đọc file có thể đổi access time, bị app hook/FS behavior | Dùng forensic copy/snapshot bởi operator nếu phù hợp |
| `kubectl cp` | Thường phụ thuộc `tar` trong container; đọc dữ liệu qua exec path | Test khả năng, ghi command/bytes, không gọi là snapshot nguyên khối |
| `kubectl debug --target ...` | Tạo ephemeral container, có thể dùng shared namespaces | Chỉ dùng sau approval và ghi dấu process/debug |
| `kubectl debug node/...` | Có thể mở quyền host mạnh và sửa node runtime state | Không dùng trong lab; operator forensics theo runbook |
| Memory dump trong Pod | Có thể cần quyền ptrace/capabilities và đọc credentials | Do chuyên gia IR thực hiện, store cực kỳ hạn chế |

**Phân biệt “thu evidence” với “tạo evidence mới”.** Mọi command chạy trong container nghi ngờ nên được log như một **investigator action** và đánh giá tác động lên dấu vết.

## 22. Kubernetes storage: `emptyDir`, PVC, CSI, ephemeral và Secret

### 22.1. `emptyDir`

`emptyDir` được tạo khi Pod được schedule lên node và tồn tại trong vòng đời Pod. Container restart không tự xóa `emptyDir`, nhưng Pod deletion/eviction hoặc node-loss có thể làm dữ liệu mất hoặc không còn truy cập. `emptyDir.medium: Memory` dùng tmpfs trên Linux, chứa dữ liệu volatile; không mặc định có tính bền vững.

**Thu trước khi delete Pod**, ưu tiên operator-level snapshot/copy được phê duyệt. `kubectl cp` trong lab có thể giúp minh họa, nhưng với production không xem đó là phương pháp đầy đủ hay không thay đổi hiện trường.

### 22.2. PVC/PV

PVC được quản lý qua PV/StorageClass; xóa Pod không nhất thiết xóa PVC. Nhưng PVC có thể tiếp tục bị ghi, hoặc xóa theo reclaim/owner lifecycle tùy hệ thống và automation.

- Ghi PVC UID, PV name, CSI volumeHandle, StorageClass, reclaim policy, access modes và mount paths.
- Có thể cần quiesce application để snapshot nhất quán (db transactions, WAL flush) theo quy trình được duyệt.
- Nếu volume chứa Secret hoặc dữ liệu khách hàng, snapshot phải được mã hóa/phân quyền/retention như source.
- Không attach snapshot vào một Pod thiếu hardening để “xem” ngay; dùng forensic workspace cách ly.
- VolumeSnapshot resources không tự bao gồm `emptyDir`, process memory hay container writable layer.

### 22.3. CSI VolumeSnapshot chỉ khi storage driver hỗ trợ

Ví dụ **chỉ để review bởi operator**, không chạy nếu chưa có CSI snapshot CRDs/class, quyền và incident approval:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: ir-case-snapshot
  namespace: evidence-approved-namespace
spec:
  volumeSnapshotClassName: APPROVED_SNAPSHOT_CLASS
  source:
    persistentVolumeClaimName: APPROVED_INCIDENT_PVC
```

Đây là Kubernetes object yêu cầu backend snapshot PVC; operation có thể bị reject hoặc snapshot không Ready tùy driver/policy. Cần kiểm tra `status.readyToUse`, `boundVolumeSnapshotContentName` và backend snapshot ID ở kênh operator, ghi hash/metadata phù hợp. **ReadyToUse** không chứng minh database application-consistency.

### 22.4. Secret/ConfigMap/projected volumes

Mounted Secret values hoặc ServiceAccount token có thể nhạy cảm; không thu toàn bộ vào report. Nếu có nguy cơ bị attacker đọc, ưu tiên xác định **tham chiếu/quyền** và rotate/revoke ở issuer; forensic collection cần cách giữ encrypted restricted copy khi thật sự cần. Projected volumes có thể được refresh/rotate, nên thời điểm quan sát rất quan trọng.

## 23. Docker named volumes, bind mounts và overlay writable layer

Các loại storage cần phân biệt:

| Storage | Thuộc về | Khi `docker rm` | Cách preservation |
| --- | --- | --- | --- |
| Container writable layer | Container instance | Thường bị xóa | Thu trước rm; forensic snapshot nếu runtime hỗ trợ |
| Docker named volume | Volume object tách container | Thường còn, nhưng automation/prune có thể xóa | Ghi volume ID/driver/mount, backup/snapshot riêng |
| Docker anonymous volume | Volume object tạo tự động | Có thể bị xóa bởi `docker rm -v`/cleanup | Xác định ID và retention, thu riêng |
| Bind mount | Host filesystem | Dữ liệu host thường còn, nhưng app khác có thể ghi/xóa | Host filesystem snapshot/copy theo operator |
| tmpfs mount | Host memory-backed | Dữ liệu volatile, mất khi unmount/restart theo behavior | Ưu tiên thu khi còn chạy nếu được phép |
| Registry image | Image artifact | Không phụ thuộc container rm trực tiếp | Pin digest/retain registry layers/attestations |

**Không suy:** “volume không bị xóa cùng container” nghĩa nó không thể bị ghi đè hoặc đổi. App khác hoặc cleanup automation vẫn có thể tác động. Một stable snapshot cần ghi thời gian và consistency.

## 24. Memory và socket evidence: phải xử lý cẩn trọng

Memory có thể chứa:

- In-memory credentials, tokens, private keys, plaintext payloads và dữ liệu khách hàng.
- Injected code, loaded libraries, runtime interpreter state, process arguments.
- Network session state, socket buffers và chứng cứ về hành vi RCE.

Thu RAM/process memory có thể **xâm nhập mạnh vào hệ thống và quyền riêng tư**, có thể làm chậm/crash process hoặc cần quyền host/root. Không chạy `gcore`, `/proc/PID/mem`, `ptrace`, `nsenter` hoặc kernel debug ngay trong production nếu chưa được IR/operator chấp thuận. Không đưa memory dump vào chat.

### 24.1. Điều cần ghi khi chưa thể thu memory

- Pod/node/container IDs và chính xác thời điểm last seen alive.
- Alert/process-exec evidence, process path/parent/UID, connections từ sensor.
- Lý do không có memory capture (thiếu quyền, rủi ro exfil đang tiếp diễn, kernel/guest unsupported).
- Ai ra quyết định containment trước memory, thời điểm và khả năng mất bằng chứng.

**Bằng chứng thiếu** được ghi là UNKNOWN/NOT_COLLECTED, không tạo thông tin “trông giống” cho đủ hồ sơ.

## 25. Network flow và việc cô lập có thể làm mất dấu vết

Nguồn liên quan:

- CNI/NetworkPolicy enforcement logs, node conntrack (qua operator), flow logs của cloud/VPC.
- DNS request logs, proxy/WAF/Ingress access logs, service mesh telemetry.
- Container socket/process metadata từ EDR/eBPF sensor nếu được hỗ trợ.
- IAM/cloud audit cho credential có thể bị lạm dụng.

**NetworkPolicy object không tự cho biết network flow nào đã xảy ra**. NetworkPolicy có thể thay đổi khi IR containment, làm kết nối cũ drop/timeout; ghi trạng thái trước/sau, policy version, tài khoản áp change và thời gian.

### 25.1. Không packet capture tùy tiện

Packet capture có thể thu user credentials, nội dung request, PII hoặc các dịch vụ khác trên host. Chỉ triển khai theo approved scope/retention/consent; ưu tiên existing flow metadata nếu đủ trả lời câu hỏi. Trong multi-tenant node, dữ liệu nhiều khách hàng có thể cùng xuất hiện trong capture.

## 26. Tính nhất quán và giới hạn của snapshots

Snapshot có thể ở mức:

- **Crash-consistent:** phản ánh storage như khi hệ thống mất nguồn tại một thời điểm; DB có thể cần replay WAL/recovery.
- **Application-consistent:** đã phối hợp flush/quiesce application/DB để giảm rủi ro dữ liệu nửa chừng.
- **Filesystem-consistent:** metadata/data filesystem ở điểm nhất quán theo cơ chế hỗ trợ; không tự là transaction-consistent.
- **Live memory/VM snapshot:** chỉ khi hypervisor/runtime cung cấp và được cấu hình; không đồng nghĩa CSI volume snapshot.

Khi tạo snapshot, ghi:

1. Snapshot object ID/underlying backend ID.
2. PVC/PV/volume handle/namespace và source Pod list.
3. Initiator, snapshot class/driver/version, UTC start/ready.
4. Consistency model và quiesce/unfreeze steps nếu có.
5. Data classification, encryption key/retention/access policy.
6. Kết quả restore/test trên workspace an toàn, không làm đổi source.
7. Checksum/integrity metadata tương thích với loại snapshot; một hash SHA-256 của vài file không thay hash toàn block volume.
8. Mọi error/incomplete state và chuyện source tiếp tục bị ghi trong lúc snapshot.

**Không xem “VolumeSnapshot ReadyToUse=true” là bằng chứng forensic đầy đủ cho cả container.**


## 27. Chuẩn hóa evidence package trước khi thực hành

Một package có thể gồm:

```text
CASE-IR-2026-EXAMPLE/
  00-manifest/
    case-metadata.txt
    collection-actions.txt
    time-source.txt
    acquisition-gaps.txt
  01-api/
    pod.raw.json
    pod.describe.txt
    events.raw.json
    workload-controller.raw.json
  02-runtime/
    container-inspect.raw.json
    process-list.txt
    container-diff.txt
    container-logs.txt
  03-storage/
    filesystem-marker.txt
    volume-marker.txt
    snapshots-metadata.json
  04-external/
    api-audit-refs.txt
    runtime-alert-refs.txt
    network-flow-refs.txt
  SHA256SUMS
```

Đây là **cấu trúc minh họa**, không yêu cầu mọi case phải thu đủ folder. Hãy tạo **catalog chứng cứ** để chỉ rõ item nào đã thu, item nào không có vì policy/retention. Không sao chép Secret production chỉ để lấp đầy thư mục.

### 27.1. Checksum của evidence files

Trên Linux máy thu chứng cứ có `sha256sum`, trong một thư mục evidence được phép:

```bash
# Chỉ trong thư mục chứng cứ của riêng lab hoặc case được phê duyệt.
# Không ghi đè một SHA256SUMS gốc đã niêm phong.
umask 077
cd "$CASE_DIR" || exit 1

find . -type f ! -name SHA256SUMS \
  -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS

sha256sum --check SHA256SUMS
```

**Kỳ vọng:** `OK` cho từng item. Tạo hash index **sau khi đã hoàn tất acquisition và không sửa original files**; nếu thêm item, tạo revision index và ghi lý do thay vì lặng lẽ sửa bản gốc. Kể cả khi hash PASS, vẫn cần chain of custody và kiểm tra đúng nguồn.

### 27.2. Timestamp và nguồn đồng hồ

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Ghi timestamp **trước/sau** acquisition, không lấy `mtime` local làm đại diện duy nhất cho thời điểm incident. Node, API server, external SIEM và local operator machine có thể lệch đồng hồ; ghi clock source/offset nếu biết.

## 28. Lab A — Docker: chuẩn bị container có hai kiểu dữ liệu giả

**Mục tiêu:** quan sát khác biệt giữa writable layer và **named volume**, thu chứng cứ **trước** khi dừng/xóa container. Chỉ chạy trên Docker host riêng đã được phép, không trên production daemon. Không có traffic ra ngoài.

### 28.1. Kiểm tra đúng Docker engine và phạm vi

```bash
docker context show
docker version
docker info --format '{{.OSType}} {{.ServerVersion}}'
```

Lệnh trên chỉ đọc. Nếu context đang chỉ production/remote host hoặc không chắc quyền sở hữu, **dừng lab**. Ưu tiên Linux Docker engine vì ví dụ dùng BusyBox/Linux paths. Không chạy trên shared production daemon hay tự cấp quyền vào docker group: quyền Docker socket thường tương đương quyền cao trên host.

### 28.2. Tạo named volume có marker text

```bash
# Chỉ trên Docker host lab, dùng tên chưa có ai sở hữu.
docker volume create ir005-safe-volume

docker run --rm --network none \
  --cap-drop ALL --security-opt no-new-privileges \
  --mount type=volume,source=ir005-safe-volume,target=/evidence \
  busybox:1.36.1 \
  sh -c 'printf "IR_LAB_VOLUME_MARKER\n" > /evidence/volume-marker.txt'
```

Đây là file văn bản cố định, không có Secret, mã độc hoặc tệp thực thi. Helper container không bật privileged/hostPath/daemon socket; chỉ có volume riêng của lab. Nếu volume đã tồn tại và không chắc do mình tạo, **không dùng lại hoặc ghi đè**; chọn tên khác.

### 28.3. Tạo container chạy non-root với writable layer

```bash
docker run -d \
  --name ir005-safe-container \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount type=volume,source=ir005-safe-volume,target=/evidence,readonly \
  busybox:1.36.1 \
  sh -c 'printf "IR_LAB_LAYER_MARKER\n" > /tmp/layer-marker.txt; echo "IR_LAB_STARTED"; sleep 3600'

docker ps --no-trunc --filter name=ir005-safe-container
```

**Giải thích:**

- `--network none` ngăn kết nối network của container lab.
- `--user 10001:10001` không dùng UID 0 khi chạy process chính.
- Drop ALL capabilities, no-new-privileges và named volume **read-only** làm giảm rủi ro.
- File `/tmp/layer-marker.txt` được ghi vào **container writable layer**, vì Docker container chưa được cấu hình read-only rootfs trong lab này.
- File `/evidence/volume-marker.txt` thuộc named volume độc lập, đã được tạo từ helper.
- `sleep 3600` giữ process chạy để tạo tình huống trước stop/delete; không mở service port.

**Không tạo container lab này nếu host không đủ quyền được phê duyệt hoặc path/volume name thuộc workload khác.**

## 29. Lab B — Docker: thu metadata, logs, diff và cả hai marker

**Tuyệt đối không stop/rm container ở bước này.** Mục tiêu là thu mọi artifact quan sát được từ một container còn Running và lưu ở máy lab có quyền.

### 29.1. Tạo thư mục output riêng, giới hạn quyền

```bash
umask 077
CASE_DIR="$HOME/ir005-docker-evidence"
mkdir -p "$CASE_DIR"
chmod 700 "$CASE_DIR"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$CASE_DIR/collection-start-utc.txt"
```

Nếu folder đã tồn tại với evidence của lần chạy khác, chọn tên mới, không overwrite artifacts gốc.

### 29.2. Thu đúng các lớp

```bash
docker inspect ir005-safe-container \
  > "$CASE_DIR/container-inspect.raw.json"

docker inspect --format '{{.Id}} {{.Image}} {{.State.Status}} {{.State.Pid}}' \
  ir005-safe-container > "$CASE_DIR/container-identity.txt"

docker logs --timestamps ir005-safe-container \
  > "$CASE_DIR/container-logs.txt" 2>&1

docker top ir005-safe-container \
  > "$CASE_DIR/container-processes.txt"

docker diff ir005-safe-container \
  > "$CASE_DIR/writable-layer-diff.txt"

docker volume inspect ir005-safe-volume \
  > "$CASE_DIR/volume-inspect.raw.json"

docker image inspect busybox:1.36.1 \
  > "$CASE_DIR/image-inspect.raw.json"
```

**Kỳ vọng:**

- `container-identity.txt` có full ID, image object ID, trạng thái Running và host PID theo engine.
- Logs có `IR_LAB_STARTED`.
- `docker diff` có thể thấy file `/tmp/layer-marker.txt` tạo mới, nhưng **không ghi nội dung** file.
- `volume-inspect.raw.json` xác định loại volume, driver và mountpoint theo Docker engine; không cần truy cập host mountpoint trực tiếp.
- `image-inspect.raw.json` mô tả baseline image, không chứa layer thay đổi của container đang chạy.

### 29.3. Thu **cả** writable layer file và named-volume file

```bash
docker cp ir005-safe-container:/tmp/layer-marker.txt \
  "$CASE_DIR/layer-marker.txt"

docker cp ir005-safe-container:/evidence/volume-marker.txt \
  "$CASE_DIR/volume-marker.txt"

cat "$CASE_DIR/layer-marker.txt"
cat "$CASE_DIR/volume-marker.txt"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$CASE_DIR/collection-end-utc.txt"
```

**Kỳ vọng:** hai marker text khác nhau. `docker cp` là cách **sao chép file mục tiêu trong lab**, không phải disk snapshot hay memory capture. Production collection phải tuân theo forensic scope; thao tác đọc/file copy có thể thay đổi access time hoặc tạo thêm runtime activity.

### 29.4. Kiểm tra checksum và catalog

```bash
(
  cd "$CASE_DIR" || exit 1
  find . -type f ! -name SHA256SUMS \
    -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS
  sha256sum --check SHA256SUMS
)
```

**Kỳ vọng:** tất cả items báo `OK`. Ghi lại người thực hiện, case ID, Docker context/engine version và process thời điểm collection. Lab dùng toàn data giả nên có thể kiểm tra file contents; production phải giữ nguyên raw evidence hạn chế quyền và redact bản chia sẻ.

## 30. Lab C — Docker: quan sát hậu quả stop/rm **chỉ sau preservation**

Chỉ thao tác với tên container/volume **do chính bạn tạo cho lab này** và sau khi xác nhận checksums PASS. Không dùng wildcard, `prune` hay `rm -f`.

### 30.1. Kiểm tra trước khi thay đổi state

```bash
docker ps --no-trunc --filter name=ir005-safe-container

# Không chạy bước stop nếu chưa thấy đúng tên/ID,
# chưa copy hai marker hoặc chưa có checksum index.
```

### 30.2. Dừng rồi xem state

```bash
docker stop ir005-safe-container

docker ps -a --no-trunc --filter name=ir005-safe-container

docker inspect --format '{{.State.Status}} {{.State.Pid}}' \
  ir005-safe-container
```

**Kỳ vọng:** container ở trạng thái Exited/stopped, live process PID không còn như trước. Metadata của container vẫn có thể được inspect khi stopped, nhưng **process/RAM/socket state lúc Running đã mất**. Stop có thể khiến app ghi cleanup files; đừng giả định filesystem không đổi khi stop.

### 30.3. Xóa đúng container lab, kiểm tra sự khác biệt

```bash
docker rm ir005-safe-container

docker ps -a --filter name=ir005-safe-container

docker volume inspect ir005-safe-volume
```

**Kỳ vọng:** container object không còn, named volume vẫn tồn tại theo vòng đời riêng. **Không** suy kiểu storage khác cũng còn. File markers trong evidence folder phải vẫn có sau khi source container bị xóa:

```bash
cat "$CASE_DIR/layer-marker.txt"
cat "$CASE_DIR/volume-marker.txt"

(
  cd "$CASE_DIR" || exit 1
  sha256sum --check SHA256SUMS
)
```

Nếu checksums không trùng, ghi incident lab failure, kiểm tra việc overwrite artifacts; **không sửa file evidence để khớp hash**.

### 30.4. Dọn named volume — chỉ khi đã kiểm tra ownership

```bash
# TÙY CHỌN: chỉ sau khi chứng minh named volume này
# thuộc chính lab và không được workload nào khác dùng.
docker volume rm ir005-safe-volume
```

Việc dọn volume trong lab minh họa source volume mất nhưng evidence copy vẫn tồn tại. **Không** dùng `docker volume prune` hoặc xóa bất kỳ volume production nào; giữ evidence folder theo lab retention rồi xóa bằng quy trình của người học.

## 31. Lab D — Kubernetes: tạo Pod non-root có `emptyDir` chứa marker

**Mục tiêu:** chứng minh cần thu Pod UID/container ID, logs, events và `emptyDir` trước khi xóa Pod. Chỉ dùng cluster Linux lab và namespace riêng; không cần privileged Node access.

### 31.1. Preflight và namespace Restricted

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces

kubectl create namespace ir005-evidence-lab

kubectl label namespace ir005-evidence-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl auth can-i create pods -n ir005-evidence-lab
kubectl auth can-i get pods/log -n ir005-evidence-lab
```

**Không sửa namespace trùng tên đã tồn tại của người khác**; chọn tên khác nếu có xung đột và sửa đồng bộ mọi file. Nếu thiếu quyền tạo Pod, chỉ đọc mẫu; không xin cluster-admin hoặc bỏ Restricted. Trong production pin Pod Security Standards version đã kiểm thử thay vì dùng `latest`.

### 31.2. Manifest Pod test `ir005-evidence-pod.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: ir005-evidence-pod
  namespace: ir005-evidence-lab
  labels:
    app: ir005-evidence-pod
    purpose: benign-incident-response-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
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
          printf '%s\n' 'IR_LAB_EMPTYDIR_MARKER' > /evidence/marker.txt
          echo 'IR_LAB_POD_STARTED'
          sleep 3600
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: evidence
          mountPath: /evidence
  volumes:
    - name: evidence
      emptyDir:
        sizeLimit: 16Mi
```

**Đặc điểm:** UID non-root, no-new-privileges, drop ALL, seccomp RuntimeDefault, rootfs read-only; chỉ dùng `emptyDir` để ghi text giả. `fsGroup` giúp container group có quyền với volume theo support của kubelet; nếu lab thất bại do permissions, phải phân loại, không sửa thành privileged/root.

### 31.3. Server-side dry-run rồi tạo Pod lab

```bash
kubectl apply --dry-run=server -f ir005-evidence-pod.yaml
kubectl apply -f ir005-evidence-pod.yaml

kubectl -n ir005-evidence-lab wait \
  --for=condition=Ready pod/ir005-evidence-pod --timeout=120s

kubectl -n ir005-evidence-lab get pod ir005-evidence-pod -o wide
```

**Kỳ vọng:** Pod Ready; nếu cluster không có Linux node phù hợp, image pull lỗi hoặc extra admission policy deny, không tắt securityContext để ép chạy. Chọn test environment đúng và báo NOT_RUN cho bước cần runtime.

## 32. Lab E — Kubernetes: bảo toàn trước khi xóa Pod

**Ghi chú quan trọng:** thao tác `kubectl cp` cuối lab có thể tạo exec/tar process bên trong container, nên chỉ dùng trên Pod chứa marker vô hại. Với hiện trường production cần lựa chọn phương thức ít xâm nhập nhất và ghi mọi tác động của collection.

### 32.1. Tạo evidence folder hạn chế quyền

```bash
umask 077
K8S_CASE="$HOME/ir005-k8s-evidence"
mkdir -p "$K8S_CASE"
chmod 700 "$K8S_CASE"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$K8S_CASE/collection-start-utc.txt"
```

Nếu thư mục đã chứa evidence của incident/lab trước, dùng tên khác để **không overwrite** raw artifacts.

### 32.2. Thu metadata và logs chưa bị xóa

```bash
kubectl -n ir005-evidence-lab get pod ir005-evidence-pod -o json \
  > "$K8S_CASE/pod.raw.json"

kubectl -n ir005-evidence-lab describe pod ir005-evidence-pod \
  > "$K8S_CASE/pod.describe.txt"

kubectl -n ir005-evidence-lab get events \
  --sort-by=.lastTimestamp -o json \
  > "$K8S_CASE/events.raw.json"

kubectl -n ir005-evidence-lab logs pod/ir005-evidence-pod \
  -c app --timestamps=true \
  > "$K8S_CASE/app-logs.txt"

kubectl -n ir005-evidence-lab get pod ir005-evidence-pod \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].imageID}{"\n"}' \
  > "$K8S_CASE/identity.txt"
```

**Kỳ vọng:**

- Pod UID, container ID, imageID và node được ghi trước khi Pod biến mất.
- Logs có marker `IR_LAB_POD_STARTED`.
- Events được lấy theo namespace, có thể ít hoặc trống tùy cluster retention.
- Raw PodSpec trong lab không có Secret thật; ở production vẫn phải bảo vệ file `pod.raw.json` như dữ liệu nhạy cảm.

### 32.3. Sao chép một file giả trong `emptyDir`

```bash
kubectl -n ir005-evidence-lab cp \
  ir005-evidence-pod:/evidence/marker.txt \
  "$K8S_CASE/emptydir-marker.txt" \
  -c app

cat "$K8S_CASE/emptydir-marker.txt"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$K8S_CASE/collection-end-utc.txt"
```

**Kỳ vọng:** marker là `IR_LAB_EMPTYDIR_MARKER`. Lệnh `kubectl cp` thường dùng `tar` bên trong container, có thể cần quyền `pods/exec`; nếu command báo Forbidden/tar missing, ghi **NOT_COLLECTED** thay vì mở RBAC rộng hoặc triển khai privileged Pod. Trong production, không gọi một lệnh copy file này là snapshot toàn Pod.

### 32.4. Hash và kiểm chứng package

```bash
(
  cd "$K8S_CASE" || exit 1
  find . -type f ! -name SHA256SUMS \
    -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS
  sha256sum --check SHA256SUMS
)
```

**Kỳ vọng:** tất cả items có `OK`. Ghi trong chain of custody rằng lệnh `kubectl cp` đã tạo một hoạt động exec/tar thêm vào Pod trong lab; không che giấu tác động của acquisition.

## 33. Lab F — Kubernetes: kiểm tra hậu quả xóa Pod **sau** thu chứng cứ

Chỉ sau khi 32.4 PASS và chắc chắn Pod do bạn tạo trong namespace lab:

```bash
kubectl -n ir005-evidence-lab delete pod ir005-evidence-pod --wait=true

kubectl -n ir005-evidence-lab get pod ir005-evidence-pod
```

**Kỳ vọng:** Pod object không còn (lệnh get có thể trả NotFound); không còn đường truy cập trực tiếp tới `emptyDir` bằng Pod cũ. Kubelet garbage collection có timing riêng, không được suy tất cả bytes trên node đã bị xóa an toàn ngay sau khi API trả thành công.

**Kiểm chứng evidence cục bộ vẫn còn:**

```bash
cat "$K8S_CASE/emptydir-marker.txt"

(
  cd "$K8S_CASE" || exit 1
  sha256sum --check SHA256SUMS
)
```

Ở production, **không xóa Pod để chứng minh** forensic workflow; lab này làm vậy chỉ để dạy sự khác biệt giữa source ephemeral state và preserved copy.

### 33.1. Cleanup namespace và retention

```bash
# Chỉ sau khi xác nhận chính bạn tạo và không có tài nguyên của ai khác:
# kubectl delete namespace ir005-evidence-lab
```

Không xóa namespace production hoặc xóa volumes bằng wildcard. Evidence folder chứa dữ liệu giả nên tuân thủ lab retention; evidence production phải được quản lý theo legal hold/security policy, không xóa tiện tay.

## 34. Lab G — Bài kiểm thử nhận diện điều gì bị bỏ sót?

Người học đánh dấu **PASS / FAIL / NOT_COLLECTED / INCONCLUSIVE** riêng cho từng nguồn:

| Test ID | Thao tác/lớp | Kỳ vọng | Không được nhầm |
| --- | --- | --- | --- |
| DK-P-01 | Thu Docker inspect/logs/top khi Running | Có metadata/process/log timestamp | Không phải memory snapshot |
| DK-P-02 | Docker diff thấy writable layer marker | Path được báo thay đổi | Diff không chứa file bytes |
| DK-P-03 | Copy named-volume marker | Nội dung marker còn trong evidence | Named volume không thuộc writable layer |
| DK-P-04 | Sau `docker stop/rm`, checksums local vẫn trùng | Bản sao không đổi | Source container đã mất, không phải rollback |
| K8S-P-01 | Pod UID/container ID được ghi trước deletion | Tên/ID đầy đủ | Pod mới có thể cùng labels, khác UID |
| K8S-P-02 | Logs trước deletion được lưu | Có `IR_LAB_POD_STARTED` | Không có nghĩa mọi syscalls được ghi |
| K8S-P-03 | `emptyDir` marker copy từ live Pod | Marker text được bảo toàn | Copy cần tar/exec, có tác động điều tra |
| K8S-P-04 | Sau delete, local evidence hashes PASS | Bản sao còn đọc được | Pod object đã xóa không được phục hồi bằng file |
| K8S-N-01 | Không có `kubectl cp` permission | NOT_COLLECTED/ACCESS_BLOCKED | Không gán hash/file đã thu khi chưa có |
| IR-N-01 | Chỉ có image digest/SBOM | Chưa có runtime evidence | Không tuyên bố đã lưu RAM/files/volumes |
| IR-N-02 | Sensor/log backend không có dữ liệu | Coverage gap và nguyên nhân | Không ghi “không có tấn công” |
| IR-N-03 | CSI snapshot Ready nhưng DB writes đang diễn ra | Chưa biết app-consistency | Không gọi bản sao nhất quán nghiệp vụ |

**Trả lời đúng các negative tests là một phần thành công.** Một bài lab chất lượng phải ghi rõ **điều gì KHÔNG được bảo toàn**, chứ không chỉ liệt kê artifacts thu được.


## 35. Playbook 0–5 phút, 5–30 phút và sau containment

**Không phải SLA cứng:** các mốc là **khung suy nghĩ** khi incident được phát hiện, phải điều chỉnh theo mức độ nguy hiểm, quy trình của tổ chức và thời gian xử lý thực tế. Không trì hoãn cô lập tấn công đang phá hoại chỉ để chờ đủ bộ hồ sơ.

### 35.1. Giai đoạn khởi phát: xác định có nguy cơ đang tiếp diễn

1. Ghi case ID, alert IDs, người trực và thời gian UTC nhận cảnh báo.
2. Xác định cluster/node/Pod UID/container ID/image digest từ nguồn tin cậy sẵn có.
3. Kiểm tra có **đang** exfiltrate, xóa dữ liệu, lan sang node/tenant, lạm dụng cloud credentials hay không.
4. Incident commander quyết định: containment ngay hay có cửa sổ acquisition ngắn, và ai có quyền thực hiện.
5. Nếu containment khẩn, ghi command, đối tượng, kết quả và những evidence có thể mất; không tự giấu khoảng trống.

### 35.2. Thu dữ liệu ít xâm nhập trước khi thay trạng thái

- Export Kubernetes object/status/ownerReferences, Events, logs hiện tại và `--previous` khi có.
- Thu runtime metadata Docker/CRI/Pod sandbox, process listing/telemetry được operator cung cấp.
- Tra external API audit, SIEM/EDR/CNI/DNS/proxy flow theo Pod UID/container ID/time window.
- Ghi volume maps, PVC/StorageClass/CSI snapshot support và image digests/registry artifacts.
- Lưu raw outputs ở evidence store hạn chế quyền; ghi UTC start/end và SHA-256.
- Ghi rõ chưa thu memory/open sockets hoặc writable layer nếu chưa có khả năng bảo toàn.

### 35.3. Containment, acquisition nâng cao và recovery

- Hạn chế exfil/credential use theo approved IR policy; việc thu memory/volume snapshot do operator thực hiện.
- Đối chiếu nguồn telemetry, tránh thực thi code của attacker trong process nghi bị chiếm.
- Cân nhắc node isolation khi có privileged/hostPath/CRI socket hoặc nghi container escape.
- Revoke/rotate credentials tại issuer theo blast radius đã xác định.
- Chỉ stop/delete/rebuild/redeploy sau quyết định có trách nhiệm, hoặc khi bảo vệ hệ thống khẩn cấp yêu cầu.
- Khôi phục từ **image digest tin cậy**, storage backup đã kiểm chứng, RBAC/NetworkPolicy/Pod Security rõ ràng.
- Xác minh rằng Pod/volume mới là recovery artifact, **không thay** raw forensic evidence cũ.
- Tổng kết timeline và cập nhật detection/regression, legal hold, retention và runbooks.

## 36. Quyết định cô lập: NetworkPolicy, cordon và stop không tương đương

| Biện pháp | Điều kiểm soát | Giới hạn/tác động |
| --- | --- | --- |
| Chặn egress bằng CNI/NetworkPolicy | Kết nối ra ngoài của Pod thuộc scope khi CNI enforce | Có thể thay socket/flow, policy phụ thuộc CNI; không ngăn đọc Secret đã mount |
| Chặn credential tại IAM/DB/AD | Quyền dùng token/identity đã cấp | Có thể ảnh hưởng ứng dụng hợp pháp; không tự dừng process |
| Tách service khỏi traffic qua routing | Giảm traffic đến app bị nghi chiếm | Process vẫn chạy/egress nếu chưa bị chặn |
| Cordon node | Không schedule workload mới theo scheduler | Không ngừng Pod đang chạy, không freeze RAM |
| Drain node | Evict nhiều Pod, gây rescheduling | **Phá volatile evidence**, có thể xóa `emptyDir` |
| Stop/kill container | Dừng process ngay/sau timeout | Mất RAM/sockets/process state, có thể làm app cleanup |
| Delete Pod | Xóa workload hiện tại, controller có thể tạo mới | Mất local state; không chứng minh threat eradicated |
| Revoke service account/credential | Hạn chế truy cập hệ thống phụ thuộc token/issuer | Token đã copy có thể còn hiệu lực cho tới khi thực sự revoke/hết hạn |
| Block image digest qua admission | Ngăn rollout mới của artifact nghi vấn | Không tự dừng containers đã chạy |

**Biện pháp phù hợp nhất** là biện pháp giảm rủi ro tới mức chấp nhận được với tác động điều tra và nghiệp vụ nhỏ nhất, được incident commander phê duyệt. Không áp lệnh “cô lập” theo cảm tính rồi xóa mọi Pod mang cùng app label.

### 36.1. Những điều phải kiểm tra trước containment

- Workload có đang lưu dữ liệu khách hàng hoặc xử lý giao dịch không?
- Có các Pods/copies khác đang chạy cùng image/Secret/ServiceAccount không?
- CNI NetworkPolicy có enforce trên **node OS/runtime** đó không?
- Database/PVC đang ghi mạnh, snapshot trước khi chặn có nhất quán không?
- Credential nào có thể cần revoke/rotate, tác động tới tenant nào?
- Có hành động nào kích hoạt attacker phản ứng hoặc xóa chứng cứ không?
- Sau isolation, controller có tự tạo workload mới không?

Không thử những biện pháp trên production như một lab; chỉ thực hiện qua IR runbook có quyền phù hợp.

## 37. Những sai lầm forensic thường gặp khi dùng Docker/Kubernetes

| Sai lầm | Hậu quả | Thực hành đúng hơn |
| --- | --- | --- |
| Xóa Pod ngay khi thấy shell | Mất `emptyDir`/UID/status và volatile process evidence | Triage/containment decision, thu metadata/logs trước nếu an toàn |
| Dùng `docker commit` làm bản backup pháp y | Bỏ sót RAM, volumes, open network state | Thu từng loại evidence, mô tả phạm vi commit đúng |
| Dùng `docker export` thay `docker image save` và PVC snapshot | Không giữ mọi image metadata/layers/volume content | Phân biệt image, live layer, volumes và runtime |
| Chỉ lưu `kubectl logs --tail=20` | Mất nhiều log trước đó | Thu output thích hợp, ghi rõ flags và retention |
| Nghĩ `--previous` luôn cứu được log Pod đã xóa | Không truy xuất được instance/object cũ | Thu khi Pod còn tồn tại, tìm central backend |
| Chỉ lưu tên Pod | Nhầm controller-created replacement | Lưu Pod UID, full container ID, node và imageID |
| Đọc Secret để “xem attacker thấy gì” | Tạo exposure, vi phạm minimization | Review refs/permissions và thu restricted evidence khi cần |
| `kubectl exec` nhiều lần để điều tra | Tạo process mới, đổi filesystem/audit | Ưu tiên existing telemetry, ghi investigator actions |
| Tự cài privileged forensic Pod | Có thể thay node trust boundary | Operator/EDR acquisition theo runbook |
| Thu CSI snapshot rồi coi cả Pod đã được sao lưu | Bỏ sót emptyDir/writable layer/RAM | Catalog theo evidence class và consistency |
| Gửi raw inspect/logs vào chat | Lộ token/env/PII | Encrypted evidence store, chỉ chia bản redacted |
| Hash file nhưng không ghi nguồn/time/operator | Không chứng minh chain of custody | Metadata + tool version + UTC + signed handoff |
| Đổi file evidence sau hash mà không ghi revision | Mất tính toàn vẹn | Giữ original immutable, tạo derivative riêng |
| Tắt monitoring để “đỡ nhiễu” | Mất events, không thể chứng minh timeline | Bảo vệ sensor và theo dõi drops/retention |
| Dọn volumes sau xóa container | Xóa dữ liệu có thể vẫn cần forensic | Review volume ownership/retention/hold trước cleanup |

## 38. Troubleshooting khi collection không thu được đủ chứng cứ

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `kubectl logs --previous` lỗi | Pod chưa từng restart, logs rotated, instance bị GC | Ghi NOT_AVAILABLE, tìm central log backend |
| Pod không còn sau delete | API object đã bị xóa | Tìm archived audit/events/CRI logs và object inventory, không bịa UID |
| `docker logs` rỗng | App ghi vào file, driver không hỗ trợ retrieval hoặc rotate | Kiểm tra logging driver/agent backend theo operator |
| `docker diff` không có volume marker | Volumes ngoài writable layer | Thu volume riêng, không gọi diff lỗi |
| `docker cp` không thấy file | File bị xóa, container đã rm, path/mount khác | Xác minh lifecycle, volume/snapshot, ghi gap |
| `kubectl cp` báo `tar not found` | Image distroless/busybox thiếu tar phù hợp | Dùng approved forensic route, không cài package vào Pod nghi chiếm |
| `kubectl cp` báo Forbidden | Không có RBAC `pods/exec` | Không tự cấp quyền; request authorized acquisition |
| CSI VolumeSnapshot không Ready | Driver không hỗ trợ, class/snapshot permissions lỗi | Platform review CSI/version, chọn backup path khác |
| Snapshot có nhưng DB không nhất quán | Chưa quiesce application/transaction | Ghi crash-consistency, kiểm tra restore/recovery |
| Hash mismatch sau copy | File source đang ghi, transfer incomplete, artifact bị sửa | Lặp acquisition có ghi revision, xem live consistency |
| Logs chứa token | Logging application/collector kém | Hạn chế access, redact derivatives, rotate token nếu lộ |
| Không biết container ID trước restart | Chỉ ghi tên Pod/PodSpec | Tìm status/CRI/audit/EDR historical IDs; ghi UNKNOWN nếu không có |
| Controller tạo Pod mới ngay | ReplicaSet/Deployment desired state | Không nhầm replacement với incident Pod, xác định UID |
| API audit không có `pods/exec` | Audit chưa bật/filter/retention hoặc actor không dùng API | Không suy chưa từng có shell; dùng kernel/runtime telemetry |
| Node bị reimage trước acquisition | Volatile/local runtime data có thể mất | Tìm immutable remote logs/cloud snapshots, ghi limitation |
| eBPF sensor không thu process | Node/kernel/driver/permission gaps | Sensor health, telemetry QA và lost-event counters |
| Docker context sai | Lệnh thu nhầm host | Dừng ngay, ghi nhầm lẫn, không chạy destructive action |
| Evidence folder đã có files cùng tên | Có nguy cơ ghi đè bản gốc | Tạo case path khác, không sửa source artifacts |
| Timestamp lệch nhiều phút | Clock drift/kubelet/backend lag | Ghi offsets, normalize UTC, không “dịch” raw logs |
| Multi-tenant data xuất hiện | Collection scope quá rộng | Chuyển restricted store, privacy/legal review trước chia sẻ |

## 39. Những gì phải ghi thành báo cáo bảo toàn bằng chứng

Một báo cáo IR ngắn gọn nhưng đủ kiểm chứng nên trả lời:

**1. Điều gì xảy ra?** Alert type, first/last seen, nghi ngờ ban đầu, evidence quality, mức độ rủi ro và điều chưa chắc chắn.

**2. Tài sản nào liên quan?** Cluster, node, namespace, Pod UID/container ID/image digest, Deployment/Job, service account, mounted volumes, external services.

**3. Điều gì đã thu?** Raw Kubernetes/Docker metadata, current/previous logs, Events, audit, runtime process/network observations, CSI snapshots, file copies, image/CI/registry records; mỗi item có checksum.

**4. Điều gì chưa thu được?** RAM, sockets, writable layers, rotated logs, node evidence, old Pod state; ghi rõ lý do và người chịu trách nhiệm tiếp tục.

**5. Những thao tác có thể làm đổi hiện trường?** `exec/cp/pause/stop/delete/cordon/NetworkPolicy/snapshot`, timestamps, executor, approval và mục đích.

**6. Containment và phục hồi đã được phê duyệt thế nào?** Ai quyết định, khi nào, ảnh hưởng service/tenant, credentials được revoke/rotate, image digests được triển khai.

**7. Nơi lưu và quyền truy cập?** Case repository, encryption, ACL, retention/legal hold, data classification, immutable originals, derivatives và handoff log.

### 39.1. Mẫu biên bản tối thiểu (copy vào case system)

```text
CASE_ID:
DISCOVERY_TIME_UTC:
INCIDENT_COMMANDER:
SERVICE_OWNER:
CLUSTER_CONTEXT:
NAMESPACE:
POD_NAME:
POD_UID:
CONTAINER_NAME:
CONTAINER_ID:
IMAGE_ID_OR_DIGEST:
NODE:
VOLUME_IDS:
ALERT_IDS:

RISK_OF_ONGOING_HARM:
CONTAINMENT_DECISION_AND_REASON:
PRESERVATION_WINDOW_AND_REASON:

EVIDENCE_ITEM:
SOURCE:
ACQUIRED_BY:
ACQUIRED_FROM_UTC:
ACQUIRED_UNTIL_UTC:
TOOL_AND_VERSION:
COMMAND_OR_METHOD:
OUTPUT_URI:
SHA256_OR_STORAGE_INTEGRITY_REFERENCE:
SENSITIVITY:
COLLECTION_LIMITATIONS:
HANDOFF_HISTORY:

MISSING_EVIDENCE_AND_REASON:
STATE_CHANGES_TAKEN:
LEGAL_HOLD_OR_RETENTION:
NEXT_ACTION_OWNER:
```

Trong production **không ghi trực tiếp password/API tokens trong biên bản**. Output URI có thể là evidence store ID, không phải public link. Người nhận xác minh hash và ACL trước khi thao tác trên bản sao.

## 40. Bằng chứng về image/build và node patch có giá trị gì?

Sau khi đã bảo toàn state trước khi bị thay:

- So sánh image digest thực trên Pod với registry artifact và provenance statement.
- Review SBOM, dependency CVEs theo feed tại thời điểm incident, signature verification chain và build runner identity.
- Kiểm tra image rollout/change history: attacker có đẩy image hoặc thay deployment manifest không?
- Đối chiếu runtime sensor `exec/file write/network` với image filesystem baseline để biết file nào chỉ xuất hiện sau startup.
- Review Secret/ServiceAccount/RBAC/NetworkPolicy và node kernel/CRI runtime patch levels tại thời điểm xảy ra sự cố.
- Kiểm tra admission exemptions/privileged/hostPath, khả năng ảnh hưởng tới host/other Pods.
- Nếu registry image bị garbage-collected, yêu cầu registry owner preserve bằng digest và audit access log khi còn kịp.

**Một image scan PASS trước incident không phủ nhận runtime compromise.** Một image đã ký vẫn có thể chứa logic bị lỗi hoặc bị lạm dụng với credential hợp lệ. Image trust evidence hỗ trợ root cause; không thay bản chụp trạng thái live Pod.

## 41. Đặc thù Windows containers và runtime sandbox

### 41.1. Windows containers

Windows process-isolated containers dùng Windows host kernel, HCS/HNS/Windows job objects, Event Logs/ETW và ACL/SIDs. Không lấy Linux `/proc`, `ps aux` hoặc overlayfs như chứng cứ universal. Windows Secret projection/node disk có considerations riêng về ACL/BitLocker; thu snapshot/forensic image phải dùng công cụ Windows node được operator phê duyệt.

- Windows HostProcess agents có quyền node cao; nghi compromise cần đánh giá host blast radius.
- Docker Windows process/Hyper-V isolation và Kubernetes Windows Pod support khác nhau; không suy VM memory boundary khi Pod Windows không dùng Hyper-V isolation.
- Windows Event Logs/ETW/HCS/HNS logs có retention khác Linux journal/container logs.
- NTFS ACL và BitLocker bảo vệ acquisition artifacts và Secret copies; không lấy raw disks về workstation cá nhân.

### 41.2. gVisor/Kata/containerd runtime classes

Sandbox runtime có thể có process/kernel/guest memory state ở nơi **khác** với Linux host-kernel containers:

- gVisor Sentry/Gofer logs và runtime-specific filesystem/network state.
- Kata VM/guest kernel/VMM/shim/guest agent; CSI volume snapshots không chụp guest memory.
- CRI/containerd shim and runtime handlers; operator phải ghi đúng handler/Node/runtime versions.
- Kernel EDR/eBPF ở host có thể không thấy hết guest processes theo cùng field model.

**Thiết kế evidence acquisition theo implementation**, không dựa duy nhất RuntimeClass name hay Kubernetes PodSpec. VM snapshot/memory dump phải được platform IR phê duyệt với privacy/availability risk.

## 42. Checklist trước khi stop/delete container hoặc Pod

### Bối cảnh và rủi ro

- [ ] Đã mở case ID, chỉ định incident commander và người thu chứng cứ.
- [ ] Đánh giá exfiltration/phá hoại đang tiếp diễn; containment khẩn nếu cần đã được ghi lý do.
- [ ] Đã xác minh đúng Docker context/Kubernetes cluster, namespace và asset ownership.
- [ ] Có UTC discovery/acquisition timestamps và kế hoạch đồng bộ log sources.
- [ ] Đã xác định Pod UID/container ID/imageID, node và owner controller.
- [ ] Đã rà RBAC/quyền thu và phân loại dữ liệu nhạy cảm.

### Chứng cứ dễ mất

- [ ] Thu metadata/status và app/current/previous logs khi còn có thể.
- [ ] Thu Kubernetes Events và audit/EDR/CNI/proxy/DNS/backend refs trước retention expiry.
- [ ] Thu process/network evidence theo nguồn được operator hỗ trợ; ghi lý do nếu không có memory.
- [ ] Xác định writable layer, `emptyDir`, tmpfs và mounts khác trước deletion.
- [ ] Thu Docker diff và file/volume copies hoặc operator snapshot theo scope.
- [ ] Kiểm tra PVC/CSI/backup/snapshot app consistency khi cần.
- [ ] Đối chiếu image digest, registry/CI metadata và owner/controller revisions.
- [ ] Không dùng exec/debug/privileged node tools tùy tiện trên hiện trường bị nghi chiếm.

### Toàn vẹn, privacy, handoff

- [ ] Raw evidence files được lưu trong vùng encrypted/restricted, không public/shared channel.
- [ ] SHA-256 hoặc storage-level integrity records được tạo và kiểm tra; original immutable.
- [ ] Chain-of-custody ghi người, thời gian, công cụ, nguồn, thao tác và chuyển giao.
- [ ] Có bảng gaps/NOT_COLLECTED, sensor drops, logs rotated và snapshot limitations.
- [ ] Secrets/PII được redacted ở derivative, không ghi đè raw originals.
- [ ] Chỉ dừng/xóa/scale/drain theo quyết định IR hoặc tình huống khẩn đã ghi lại.
- [ ] Containment/restoration không tạo lại một compromised artifact mà thiếu kiểm tra signature/provenance.
- [ ] Có runbook rotate credentials, node rebuild, workload redeploy và alert regression.

## 43. Câu hỏi tự kiểm tra

1. Vì sao `docker stop` có thể làm mất evidence dù container object vẫn còn?
2. `docker rm` có xóa mọi Docker named volume theo mặc định không?
3. `docker diff` khác `docker cp` ở điểm nào?
4. Vì sao `docker image save` không phải forensic snapshot của container đang chạy?
5. Vì sao không dùng `docker commit` để bảo toàn RAM, socket và PVC/volume?
6. `kubectl delete pod` khác `kubectl cordon node` như thế nào?
7. `kubectl drain` có “đóng băng” container không?
8. Tại sao phải lưu Pod UID/container ID thay vì chỉ Pod name?
9. `kubectl logs --previous` có luôn hoạt động sau khi Pod bị xóa không?
10. `emptyDir` có sống qua container restart không? Qua Pod delete thì sao?
11. PVC có được bảo toàn giống `emptyDir` không?
12. CSI VolumeSnapshot có luôn application-consistent không?
13. CSI snapshot có bao gồm process memory và container writable layer không?
14. Vì sao đọc file qua `kubectl exec` có thể ảnh hưởng forensic integrity?
15. Kubernetes `pods/exec` audit có ghi mọi shell do ứng dụng spawn không?
16. Vì sao hash SHA-256 là cần nhưng chưa đủ để chứng minh chain of custody?
17. Khi container đang exfiltrate dữ liệu, có thể containment trước full memory capture không?
18. Nếu incident examiner không được `pods/exec`, có nên tự tạo privileged debug Pod không?
19. Khi Pod bị controller tạo mới, Pod mới có thể xem như bản backup của Pod cũ không?
20. Tại sao container image đã ký không chứng minh state runtime vẫn nguyên?
21. Lệnh `docker pause` có tương đương lấy memory snapshot không?
22. Vì sao raw `docker inspect` hoặc Pod YAML không được dán vào chat chung?
23. Khi runtime sensor thiếu events, báo NOT_COLLECTED hay tự kết luận an toàn?
24. Dữ liệu cloud network flow/registry build history có thể cần thu sớm không?
25. Hai tiêu chí nào cần xác minh sau khi thu xong marker của Docker/Kubernetes lab?

**Đáp án tóm tắt:** (1) process/RAM/sockets mất và cleanup có thể đổi FS; (2) không, volumes có lifecycle riêng; (3) diff liệt kê thay đổi, cp lấy bytes của file cụ thể; (4) lưu image layers, không lưu runtime writable state; (5) commit không chứa memory/network/volumes; (6) delete terminate Pod, cordon chỉ chặn scheduling mới; (7) không, evict và thay Pod; (8) tránh nhầm instance/restart/rollout; (9) không; (10) thường sống qua container restart nhưng mất theo Pod lifecycle; (11) khác, PVC tồn tại theo chính sách storage/owner; (12) không, phải xét quiesce/driver; (13) không; (14) tạo process/access side effects; (15) không; (16) hash chỉ chứng minh bytes so với checksum, cần nguồn/time/operator; (17) có khi bảo vệ dữ liệu khẩn và phải ghi quyết định; (18) không, xin operator-approved route; (19) không; (20) image baseline khác writable layer/Secrets/actions; (21) không; (22) có thể lộ Env/Secrets/PII; (23) ghi coverage gap, không tuyên bố an toàn; (24) có vì retention/GC; (25) marker vẫn đọc được và SHA256SUMS --check PASS.

## 44. Tài liệu tham khảo chuẩn

Chỉ áp dụng lệnh forensic cho runtime/Kubernetes/cloud version của chính môi trường và theo quyền IR được duyệt:

- [Docker — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/) — container metadata/config/state.
- [Docker — docker container diff](https://docs.docker.com/reference/cli/docker/container/diff/) — writable layer filesystem changes.
- [Docker — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/) — stdout/stderr và logging driver.
- [Docker — docker container cp](https://docs.docker.com/reference/cli/docker/container/cp/) — copy paths và giới hạn.
- [Docker — docker container export](https://docs.docker.com/reference/cli/docker/container/export/) — filesystem export không chứa volumes.
- [Docker — docker image save](https://docs.docker.com/reference/cli/docker/image/save/) — image layers và metadata archive.
- [Docker — docker container commit](https://docs.docker.com/reference/cli/docker/container/commit/) — tạo image từ filesystem changes, không phải memory snapshot.
- [Docker — Persisting container data](https://docs.docker.com/engine/storage/) — writable layer, bind mounts, volumes, tmpfs.
- [Kubernetes — Container Lifecycle](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/) — PreStop/termination và tác động tới workload.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — phase/restart/termination, Pod UID và controller.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/) — node/container logs, rotation, retention.
- [Kubernetes — kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/) — logs hiện tại và `--previous`.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit records, policy và backends.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — `emptyDir`, projected volumes, volume lifecycle.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC/reclaim policy.
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/) — CSI snapshot CRD/driver support.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — debug state modifications và RBAC.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — exec/debug commands và limitations.
- [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — incident response recommendations.
- [NIST SP 800-86](https://csrc.nist.gov/pubs/sp/800/86/final) — forensic techniques trong incident response.
- [CNCF — Falco](https://falco.org/docs/) — runtime detection signals và event collection.

**Giới hạn:** chính xác các subcommands, driver/snapshot semantics, log retention và behavior của CRI khác nhau theo phiên bản/distribution; cần kiểm tra trên hệ thống đích. Hai lab Docker/Kubernetes ở đây là hướng dẫn với dữ liệu giả; việc viết bài **không tương đương đã chạy trên host/cluster thật**.

## 45. Ghi nhớ

**Bảo toàn bằng chứng trước khi dừng hoặc xóa container là bảo toàn khả năng truy vết, không đơn giản là lưu một file log hoặc image.** Trong một container/Pod có process/RAM/network state, writable layer, temporary volumes, logs, API events, image digests và dữ liệu persistent/external — mỗi loại có vòng đời và cách thu khác nhau. Trước thao tác phá hủy, xác định đúng Pod UID/container ID/node, ghi mốc UTC và chain of custody, thu nguồn có tính dễ mất cao bằng phương pháp ít xâm nhập, tạo hash và nêu rõ dữ liệu còn thiếu. Khi có exfiltration/phá hoại đang diễn ra, containment có thể phải đi trước nhưng **phải được quyết định và ghi biên bản**. Luôn phân biệt Docker volumes với writable layer, Kubernetes emptyDir với PVC/CSI snapshots, image save/commit với memory acquisition; bảo vệ Secrets/PII trong kho chứng cứ và chỉ dừng/xóa/redeploy theo IR runbook đã phê duyệt.
