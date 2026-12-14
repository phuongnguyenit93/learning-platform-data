# Mount chỉ đọc và giới hạn phạm vi thư mục được chia sẻ

> **Ngữ cảnh:** Bài học thuộc chương **Lưu trữ an toàn** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun xây dựng tư duy bảo mật container trong toàn bộ vòng đời build, phân phối và chạy workload, từ image design, vulnerability scanning, SBOM, registry protection đến giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Bài tập trung vào việc **chỉ gắn đúng dữ liệu cần thiết vào container, áp quyền chỉ đọc khi không cần ghi, và xác minh những ranh giới đó có hiệu lực thực sự**.

**Nguyên tắc xuyên suốt:** Mỗi đường dẫn được mount từ host, volume hoặc storage backend vào container tạo một đường tiếp cận dữ liệu và có thể mở rộng quyền của workload. Cần quyết định đồng thời **nguồn nào được chia sẻ, điểm mount ở đâu, quyền đọc/ghi ra sao, ai có thể đọc, thời hạn tồn tại và cơ chế kiểm toán**. Cờ `read-only`/`:ro` hữu ích nhưng **không đồng nghĩa với dữ liệu bí mật được bảo vệ khỏi đọc trộm, không chặn mọi API đi qua socket và không biến kho lưu trữ thành bất biến trên mọi hệ thống**.

> **An toàn khi thực hành:** Chỉ chạy ví dụ trên Docker/Kubernetes sandbox do bạn sở hữu hoặc được cấp quyền. Không mount `/`, `/etc`, `/root`, `/home`, `/var/lib`, `/var/run/docker.sock`, thư mục bí mật thật hay PersistentVolume production vào container lab. Mọi file, image và đường dẫn trong bài đều minh họa; kiểm tra sự tồn tại/quyền truy cập trước khi áp dụng. Không xóa/chmod/chown/đổi SELinux label trên dữ liệu host dùng chung chỉ để thử nghiệm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **read-only root filesystem** khác với **read-only bind mount/volumeMount** và **read-only permission trên nguồn dữ liệu**.
2. Phân biệt Docker **bind mount**, **named volume**, **tmpfs** và Kubernetes **ConfigMap/Secret, PVC/CSI, emptyDir, hostPath** theo nguồn dữ liệu, vòng đời và bề mặt tấn công.
3. Viết lệnh Docker `--mount type=bind,...,readonly` và `-v host:container:ro`, nhận diện khi nào nên dùng mỗi cú pháp và rủi ro đường dẫn nguồn không tồn tại.
4. Thiết kế mount theo nguyên tắc **least privilege + least exposure**: file thay vì cả thư mục khi phù hợp, chỉ đúng path, mount RO và không gắn sensitive host paths.
5. Nhận diện rủi ro **symlink, nested mounts, recursive bind, mount propagation, daemon/socket, root/user namespace, SELinux/AppArmor, UID/GID/ACL**.
6. Giải thích vì sao read-only mount không tự ngăn **đọc và exfiltration**, **file thay đổi từ bên ngoài**, **runtime socket operations** hay **filesystem escape khi runtime bị compromise**.
7. Cấu hình Kubernetes `securityContext.readOnlyRootFilesystem` và `volumeMounts[].readOnly` đúng phạm vi; phân biệt với access modes của PVC/PV và backend storage permissions.
8. Lựa chọn `ConfigMap`, `Secret`, `projected`, CSI, PVC và `emptyDir` theo mục đích, tránh `hostPath` nếu không có nhu cầu thật sự.
9. Kiểm chứng bằng phép thử **đọc được, ghi bị từ chối**, kiểm tra mounts, identity, app logs, policy và dữ liệu host vẫn nguyên vẹn.
10. Thiết kế quy trình triển khai, ngoại lệ, audit và ứng phó sự cố khi container được gắn quá rộng hoặc được cấp quyền ghi ngoài phạm vi.

## 2. Tình huống mở đầu: “chỉ cần file cấu hình” nhưng chia sẻ cả thư mục host

Một ứng dụng phân tích báo cáo cần đọc đúng file `/srv/exports/reports.csv`. Người vận hành chạy:

~~~bash
# ANTI-PATTERN minh họa — tuyệt đối không chạy trên host có dữ liệu thật.
docker run --mount type=bind,source=/srv,target=/host-data \
  registry.example.invalid/team/report-reader:demo
~~~

Với bind mount mặc định có thể ghi, tiến trình container được đưa cả cây thư mục `/srv` vào `/host-data` và có cơ hội sửa/xóa những file mà credentials/namespace của nó cho phép. Nếu `/srv` còn chứa backup, source, private keys hoặc dữ liệu của nhóm khác, ứng dụng có thể **đọc** các dữ liệu đó dù logic chỉ cần một CSV.

Một thiết kế hẹp hơn:

~~~bash
# MẪU: đường dẫn nguồn phải tồn tại, file dữ liệu không chứa secrets thật.
docker run --rm \
  --mount type=bind,source=/srv/exports/reports.csv,target=/app/input/reports.csv,readonly \
  --read-only \
  registry.example.invalid/team/report-reader@sha256:REPLACE_WITH_DIGEST
~~~

Đây là lệnh minh họa: image digest là placeholder và ứng dụng có thể cần tmpfs cho những thư mục tạm. **Cải tiến:** Chỉ chia sẻ một file, chế độ chỉ đọc và root filesystem readonly. **Vẫn còn rủi ro:** Container có thể đọc/exfiltrate nội dung CSV; dữ liệu nguồn có thể bị thay bởi actor host; bind mount không tự áp authentication cho file; quyền host/SELinux/namespace có thể làm đọc thất bại hoặc lộ nhiều hơn dự định.

### 2.1. Năm câu hỏi trước mọi mount

1. **Cần dữ liệu nào?** Một file, một thư mục con hay cả volume? Có dữ liệu ngoài nhu cầu trong nguồn không?
2. **Cần quyền gì?** Đọc, ghi append, ghi dữ liệu ứng dụng, chạy binary, hay cần API/socket?
3. **Nguồn do ai kiểm soát?** Host administrator, CI runner, tenant khác, storage backend, CSI driver?
4. **Điểm nào có thể vượt ranh giới?** Symlink, nested mount, hostPath, daemon socket, propagation, shared PVC?
5. **Chứng minh ra sao?** Kiểm tra actual mount flags, read succeeds/write fails, host contents unchanged, ownership/labels và access log.

## 3. Mô hình đe dọa cho đường mount

### 3.1. Mount là đường nối giữa các trust domain

~~~mermaid
flowchart LR
  H["Host directory or storage backend"] --> M["Bind / volume / CSI mount"]
  M --> C["Container mount namespace"]
  C --> P["Application process with UID/GID/capabilities"]
  P --> R["Allowed reads"]
  P --> W["Attempted writes"]
  P --> X["Data exfiltration via network/logs"]
  A["Host/other writer"] --> H
  D["Docker/Kubelet/admin permissions"] --> M
~~~

**Một mount bảo mật tốt phải xem cả nguồn, cách đưa nguồn vào container, người chạy trong container và những actor khác có thể sửa nguồn.** Chỉ kiểm tra cờ mount tại một thời điểm là chưa đủ.

### 3.2. Tài sản cần bảo vệ

| Tài sản | Tác hại khi mount quá rộng hoặc RW |
|---|---|
| File cấu hình ứng dụng | Thay endpoints, audit flags, feature controls, credentials |
| Bí mật/API tokens/private keys | Đọc trộm, mạo danh, lateral movement; RO vẫn cho phép đọc |
| Log và chứng cứ sự cố | Sửa/xóa log để che giấu tấn công |
| Backup và bản snapshot | Xóa/sửa, phá khả năng khôi phục hoặc ransomware |
| Source/build outputs và artifact cache | Supply-chain tampering, chèn dependency |
| TLS trust store/certificates | Thay CA, làm giả server hoặc phá validation |
| Host runtime sockets | Điều khiển daemon/API mặc dù socket được mount “RO” |
| Kubernetes service account/projected tokens | Truy cập Kubernetes/cloud API nếu workload bị chiếm |
| Shared databases/volumes | Ghi sai dữ liệu, lây lan giữa workloads/tenants |
| Host `/proc`, `/sys`, `/dev` | Rủi ro kernel/host visibility và đặc quyền tăng theo cấu hình |

### 3.3. Phân biệt mục tiêu bảo mật

| Thuộc tính | Chỉ đọc hỗ trợ gì? | Cần bổ sung gì? |
|---|---|---|
| **Integrity** | Giảm nguy cơ process sửa file qua đường mount | Chủ sở hữu nguồn, RBAC/DAC, integrity hash/signature, backup |
| **Confidentiality** | **Không ngăn đọc** | Scope nguồn tối thiểu, secret IAM, encryption/access policy, network egress |
| **Availability** | Giảm xóa/sửa trực tiếp qua mount | Snapshot, backup, redundancy, retention/restore testing |
| **Authenticity** | Không chứng minh nội dung đến từ nguồn tin cậy | Signature/provenance, checksum và update approvals |
| **Isolation** | Giới hạn một đường ghi | User namespaces, capabilities, SELinux/AppArmor, mount scope |
| **Auditability** | Giảm loại mutation có thể xảy ra | Actual mounts inspection, file access/audit, policy change logs |

**Kết luận:** `readOnly=true` là một điều kiện trong defense in depth, không phải toàn bộ threat model.

## 4. Cơ sở: filesystem layer, mount namespace và đường dẫn

### 4.1. Filesystem của image và writable container layer

Một image OCI có filesystem được xây từ layers; khi chạy container, runtime thường cung cấp lớp ghi riêng cho filesystem gốc (theo storage driver/runtime). Thay đổi vào lớp này có thể biến mất khi container bị xóa. Nó **khác** với dữ liệu trên bind mount hoặc volume.

~~~text
OCI image layers (read-only)
           |
     writable container layer       <- có thể bị chặn bởi read-only rootfs
           |
   container mount namespace
       /app          /tmp           /input         /data
       rootfs        tmpfs          RO bind        RW persistent volume
~~~

Gắn một volume hoặc bind mount lên `/input` che khuất nội dung filesystem đã có ở mount target bên trong container (nếu có). **Đừng ngạc nhiên khi file build trong image “biến mất” sau khi mount đè lên đúng thư mục**; chúng thường vẫn ở image layer nhưng không được nhìn thấy tại đường dẫn mount đang hoạt động.

### 4.2. Mount namespace và visibility

Linux mount namespace cô lập cách một tiến trình nhìn thấy cây mount. Container thông thường có namespace riêng, nhưng bind mounts đưa host data vào cây đó. Rootfs read-only không làm mọi mount bổ sung trở thành read-only; từng mount có options riêng.

### 4.3. Ba lớp “read-only” cần phân biệt

| Cấu hình | Đối tượng | Có thể còn đường ghi nào? |
|---|---|---|
| Docker `--read-only` | Container root filesystem | Bind/volumes/tmpfs vẫn có thể RW |
| Docker `--mount ...,readonly` hoặc `-v ...:ro` | Một mount cụ thể | Các mounts khác và actor host vẫn có thể ghi |
| Kubernetes `readOnlyRootFilesystem: true` | Container rootfs | Volume mounts/ephemeral storage có thể RW |
| Kubernetes `volumeMounts[].readOnly: true` | Mount của volume vào **một container** | Container khác có thể mount RW nếu nguồn/policy cho phép |
| PV/PVC access mode `ReadOnlyMany` | Khả năng claim/mount theo storage backend | Không thay per-container mount policy; enforcement tùy CSI/driver |
| Host filesystem permissions/immutable flags | Nguồn và users/processes | Host admin/other writers/special privileges tùy cơ chế |

Không dùng các khái niệm này thay thế nhau trong review.

### 4.4. Thư mục nguồn và thư mục đích đều quan trọng

- Nguồn mount `/srv/app-config` có thể chứa file bí mật mới xuất hiện về sau; dù mount chỉ đọc, container sẽ thấy nếu có quyền.
- Đích mount `/app/config` có thể che file cấu hình sẵn trong image, làm app dùng nhầm nguồn.
- Nếu mount vào `/etc` quá rộng, container có thể thay đổi semantics của hệ thống ứng dụng hoặc mất các file cần thiết.
- Nếu đích là file hay thư mục không tương thích với nguồn, runtime có thể lỗi hoặc tạo sai kết quả tùy CLI/options.

## 5. Ba kiểu lưu trữ Docker: bind mount, volume và tmpfs

| Kiểu | Dữ liệu nguồn | Vòng đời | Khi phù hợp | Rủi ro chính |
|---|---|---|---|---|
| **Bind mount** | Một path cụ thể của daemon host | Theo host/path; không bị xóa theo container | Đọc config/dữ liệu host đã kiểm soát, dev/test, một số agent | Host files lộ/ghi sai, symlink/nested path, host namespace |
| **Named volume** | Do Docker volume driver quản lý (hoặc external driver) | Độc lập container, thường tồn tại sau khi container xóa | Dữ liệu ứng dụng cần persistence | Shared RW giữa workloads, driver privileges, backup/retention |
| **tmpfs** | RAM/virtual memory do kernel quản lý | Ephemeral, mất khi unmount/container dừng | Scratch space, file tạm có hạn | Dữ liệu vẫn có thể vào swap tùy OS, memory pressure, secret hygiene |
| **Container writable layer** | Overlay/storage driver container | Ephemeral theo container | Ghi tạm nhỏ nếu không yêu cầu persistence | Khó backup, drift, dữ liệu mất khi xóa |

### 5.1. Đừng “đọc-only hóa” mọi dữ liệu bằng một lệnh

Một ứng dụng cần:

- `/app/config` và `/app/templates`: read-only từ trusted source/image.
- `/tmp`: ephemeral writable scratch, có thể là tmpfs với quota.
- `/var/log`: ưu tiên stdout/stderr thay vì ghi file host.
- `/var/lib/app`: persistent RW volume nếu có state thực sự.

Giải pháp là **phân vùng rõ theo công dụng**, thay vì `--read-only` rồi phát hiện ứng dụng không chạy và bật lại toàn bộ filesystem RW.

### 5.2. Named volume không tự an toàn hơn trong mọi trường hợp

Docker volume giảm việc gắn trực tiếp arbitrary host directories và hỗ trợ lifecycle rõ hơn, nhưng người có quyền Docker daemon/volume driver vẫn có thể truy cập hay gắn volume sang container khác; nhiều containers có thể cùng RW. Cần policy về owner, data encryption, backup, snapshot, mount options và service boundaries.

### 5.3. tmpfs không có nghĩa “secret không thể bị lấy”

Một secret file nằm trong tmpfs vẫn có thể bị đọc bởi process có quyền trong container, bị copy vào logs/dumps hoặc truyền ra mạng. Tùy hệ thống, dữ liệu RAM có thể chịu ảnh hưởng swap/hibernation/core dumps. Sử dụng tmpfs đúng mục đích và bổ sung process isolation, secrets management, access controls, lifecycle/rotation.

## 6. Docker bind mount chỉ đọc: cú pháp và hiệu lực

### 6.1. Ưu tiên cú pháp `--mount` rõ nguồn và đích

~~~bash
# Chỉ dành cho Docker Engine Linux lab; thư mục source phải tồn tại.
# Dữ liệu /srv/lab/input là dataset disposable do chủ lab tạo trước.
docker run --rm \
  --mount type=bind,source=/srv/lab/input,target=/app/input,readonly \
  busybox:1.36.1 ls -la /app/input
~~~

Đặc điểm:

- `type=bind`: nguồn là host path được Docker daemon hiểu.
- `source=...`: host path tuyệt đối, nên hẹp và được xác minh trước.
- `target=...`: đường dẫn nhìn thấy trong container.
- `readonly`: yêu cầu mount read-only cho đường này.

**Điều kiện:** Trong Docker Desktop với Linux VM, source path được chia sẻ từ hệ điều hành host vào VM; trên remote daemon, path là **filesystem phía daemon**, không nhất thiết máy client. Không tin `pwd` của client là nguồn daemon nhìn thấy được khi remote.

### 6.2. Cú pháp ngắn `-v`/`--volume`

~~~bash
docker run --rm \
  -v /srv/lab/input:/app/input:ro \
  busybox:1.36.1 ls -la /app/input
~~~

**Khác biệt dễ gây lỗi:** Với bind mount, `-v /missing/source:/target` có thể **tự tạo directory source** trên daemon host nếu chưa tồn tại; `--mount type=bind,source=/missing/source,target=/target` theo behavior Docker thường báo lỗi khi source path không tồn tại. Để tránh path typo vô tình tạo thư mục rồi nghĩ đã mount đúng, ưu tiên `--mount` và kiểm tra nguồn rõ ràng.

### 6.3. `:ro` không thay đổi permission bits của file gốc

Một file mode `0644` có thể vẫn hiển thị `rw-r--r--` bên trong container dù mount read-only. Quyết định ghi cuối cùng phụ thuộc **mount flags + file permissions + credentials/LSM**. `chmod` trên source chỉ thay DAC, còn bind RO là ràng buộc mount. Không kết luận mount RW chỉ vì `ls -l` có chữ `w`.

### 6.4. Kiểm tra mount ở runtime

~~~bash
# Sau khi có container lab tên lab-ro-reader.
docker inspect lab-ro-reader \
  --format '{{json .Mounts}}'
~~~

Docker inspect hiển thị metadata như `Type`, `Source`, `Destination`, `Mode`, `RW` và `Propagation` (trường phụ thuộc version/mount type). `"RW":false` là bằng chứng về cấu hình runtime, nhưng test ghi thực tế vẫn cần thiết để phát hiện mount/driver behavior và nested mounts.

### 6.5. Khi source path là một file

Mount một file hẹp giúp giảm exposure hơn mount cả parent directory. Tuy nhiên cần bảo đảm:

- File tồn tại và có kiểu dữ liệu phù hợp (regular file), không phải symlink đáng ngờ.
- Host permissions/ownership chỉ cho actors cần thiết thay nội dung.
- Nếu file có thể bị thay bằng rename/atomic replace ở host, hiểu bind mount đến inode/path theo semantics thực.
- Ứng dụng biết cách reload config hoặc restart có kiểm soát khi source thay đổi.

Đừng dùng bind file RO làm cơ chế tin cậy nội dung nếu host writer không đáng tin.

## 7. Chỉ đọc rootfs không thay thế chỉ đọc từng mount

### 7.1. Docker `--read-only`

~~~bash
# Trên host sandbox, không có mounts RW khác trừ tmpfs /tmp.
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,nosuid,noexec,size=16m \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  busybox:1.36.1 sh -c 'echo "scratch" > /tmp/check && cat /tmp/check'
~~~

Container root filesystem được yêu cầu readonly; `/tmp` là mount writable riêng, có giới hạn dung lượng và các tùy chọn tăng cường. **Không tự cho rằng mọi ứng dụng chạy được với `noexec` hoặc chỉ `/tmp` writable**: một số app cần `/run`, `/var/cache`, PID files, cert store runtime, hoặc thư mục tạm khác. Thiết kế nhu cầu ghi trước và chỉ tạo mounts phù hợp.

### 7.2. Thêm một volume RW vẫn cho ghi qua volume

~~~text
Container rootfs:        read-only
/app/config (bind):      read-only
/tmp (tmpfs):            read-write
/var/lib/orders (volume):read-write
~~~

Đây là cấu hình hợp lý nếu `/var/lib/orders` cần persistence và volume chỉ dành cho app đó. Nó **không mâu thuẫn** với rootfs read-only. Không hứa rằng bật `--read-only` làm `/var/lib/orders` tự read-only.

### 7.3. Log ra stdout/stderr

Thay vì mount `/var/log` từ host RW chỉ để app ghi log, ưu tiên app phát logs ra stdout/stderr và dùng log driver/collector được quản lý. Chú ý tránh log secrets; log collector có ACL, retention, integrity và khả năng điều tra riêng.

### 7.4. Khi readonly làm hỏng ứng dụng

1. Từ logs tìm chính xác đường dẫn cần ghi, **không đổi toàn bộ container thành RW ngay**.
2. Đánh giá file đó là scratch, cache, runtime state hay persistent data.
3. Nếu scratch dùng `tmpfs`/`emptyDir` có quota phù hợp.
4. Nếu state cần tồn tại dùng named volume/PVC với quyền RW tối thiểu.
5. Nếu app đang cố sửa config/binary trong image, sửa quy trình build/config injection thay vì cho ghi rộng.
6. Test dưới UID/GID/capability thực của production, không chỉ root.

## 8. Scope tối thiểu: file, thư mục con, mount target và dữ liệu bí mật

### 8.1. Giảm chiều rộng của nguồn

| Nhu cầu thực | Mount quá rộng | Mount nên cân nhắc |
|---|---|---|
| Đọc một CSV | `/srv:/host:ro` | `/srv/reports/approved.csv:/data/input.csv:ro` |
| Đọc templates app | `/opt:/opt:ro` | `/opt/app/templates:/app/templates:ro` |
| Đọc CA bundle cụ thể | `/etc:/host-etc:ro` | Trusted CA/config được phân phối qua image/ConfigMap/Secret phù hợp |
| Ghi một dataset | `/var/lib:/host-var:rw` | Dedicated volume hoặc PVC riêng cho app |
| Ingest logs đã được chọn | `/var/log:/var/log/host:ro` | Chỉ định folder/log stream cần thiết, qua collector đã duyệt |
| Đọc cert cho mTLS | `/etc/ssl:/host-ssl:ro` | Projected Secret/CSI credentials ngắn hạn đúng workload |
| Cần quản trị Docker | `/var/run/docker.sock` mount (dù RO) | API/proxy có authz chi tiết hoặc một agent tách biệt; tốt nhất không mount socket |

### 8.2. Mount RO vẫn có thể lộ dữ liệu

Nếu container được gắn read-only cả `/etc/kubernetes`, `/home/ops/.ssh` hoặc thư mục chứa backup, attacker có thể đọc/copy secrets nếu DAC/LSM cho phép. **RO bảo vệ integrity qua mount, không bảo vệ confidentiality**.

Khi app chỉ cần một chứng thư public CA, không mount nguyên `/etc/ssl/private` hoặc full host cert store. Khi cần private key, dùng secret injection được quản trị, file mode/UID phù hợp, rotation, tránh ghi nội dung ra logs và cân nhắc workload identity thay key dài hạn.

### 8.3. Scope theo đường dẫn không tự gắn với người dùng

Một process container chạy với UID 0 hoặc có capabilities phù hợp có thể đọc file mà non-root process không đọc được; khi dùng user namespace, UID mapping khác nhưng vẫn phải kiểm tra host file ownership/mount flags. Không suy rằng đặt mount tại `/app/readonly` ngăn mọi process trong container đọc nó.

### 8.4. Host path ownership và symlinks

Đừng cho thư mục nguồn được writable bởi account không tin cậy nếu nội dung phải có integrity. Một actor host có thể thay file hoặc symlink, gây TOCTOU/content swap. Với bind file, source resolution thường được thực hiện khi tạo mount; inode/path và replace semantics cần được thử theo runtime, không dựa tên file thay đổi làm “auto update” tuyệt đối.

**Tách vai trò:** Owner tạo/duyệt nguồn, builder không tự sửa host config production; runtime reader chỉ được đọc; operator có audit khi thay nội dung.

## 9. Mount chỉ đọc không giống dữ liệu bất biến

### 9.1. Actor khác vẫn có thể thay nguồn

~~~text
Container A: bind /srv/config -> /app/config (read-only)
Host owner:  write /srv/config/app.yml
Container B: bind /srv/config -> /config (read-write)
~~~

Container A bị từ chối sửa nguồn **qua mount của A**, nhưng host owner hoặc Container B có thể sửa cùng nguồn qua đường RW nếu được phép. Lần đọc tiếp theo của A có thể thấy nội dung mới tùy inode, page cache, file replacement và cơ chế backend.

**Kết luận:** `RO mount` chỉ giới hạn một đường ghi; muốn nội dung bất biến cần version pinning, signing/hashing, immutable artifact/snapshot hoặc storage backend controls và restrict other writers.

### 9.2. Snapshot/immutable volume là kiểm soát khác

Một snapshot read-only hoặc WORM/retention policy có thể mạnh hơn một container-side mount flag, nhưng khả năng khôi phục/mutability/retention tùy storage driver/provider. Khi cần data integrity cao:

- Tạo artifact content-addressed hoặc checksum/signature.
- Ghi source version và owner, không chỉ path.
- Verify checksum trước khi dùng với trust root độc lập.
- Ngăn update không được duyệt từ host/storage accounts.
- Giám sát file changes hoặc mount source reassignment.

### 9.3. `chmod 444` không thay mount RO

Một file DAC mode `0444` không cho normal user ghi, nhưng ownership/capability/root và filesystem semantics có thể tạo đường ghi khác; mount RO áp tại VFS mount boundary, independent của mode bits. Ngược lại, mount RO không ngăn host owner sửa source qua mount RW.

### 9.4. Tính bí mật và khả năng exfiltration

Attacker có thể đọc file chỉ đọc và gửi nội dung qua egress HTTPS/DNS/logs. Kết hợp mount scope ít nhất, ACL/UID, secrets injection, hạn chế egress, network policies và runtime detection; không xem `:ro` là giải pháp chống leak.

## 10. Recursive bind, nested mounts và những ngoại lệ của “RO”

### 10.1. Một thư mục chứa nhiều mount points

Linux cho phép thư mục dưới một cây chứa **submounts** (filesystem/volume khác mount tại thư mục con). Ví dụ:

~~~text
Host:
/srv/project/                 (filesystem chính)
  input.csv
  external-disk/              (filesystem được mount riêng)
    backup.tar

Container:
/app/input                   <- recursive bind /srv/project, readonly
  input.csv
  external-disk/              <- submount được đưa theo nếu enabled
    backup.tar
~~~

Chỉ thấy `/srv/project` là nguồn chưa đủ để biết dữ liệu nào sẽ đi theo. Nếu có một submount dưới đó, container có thể thấy dữ liệu của ổ đĩa/volume khác mà operator không chủ ý.

### 10.2. Docker `bind-recursive` và kernel support

Docker Engine có tùy chọn `bind-recursive` cho `--mount type=bind` ở những phiên bản hỗ trợ:

| Giá trị | Mục đích cần hiểu |
|---|---|
| `enabled` | Gắn cả nested mounts theo behavior runtime; recursive read-only có phụ thuộc kernel |
| `disabled` | Không đưa nested mounts vào bind view |
| `writable` | Cho phép nested mounts ở chế độ writable theo semantics hỗ trợ |
| `readonly` | Yêu cầu nested mounts cũng read-only; cần Linux kernel hỗ trợ, thường từ 5.12 trở lên |

Ví dụ **chỉ để đọc cấu hình, không thao tác trên filesystem lạ**:

~~~bash
# Với Docker phiên bản hỗ trợ và kernel đủ khả năng,
# sử dụng cho cây nguồn do lab sở hữu và đã kiểm kê.
docker run --rm \
  --mount type=bind,source=/srv/lab/input,target=/input,readonly,bind-recursive=readonly \
  busybox:1.36.1 ls -la /input
~~~

**Cảnh báo phiên bản:** Trong nhiều tổ hợp Docker/kernel, yêu cầu recursive read-only sẽ lỗi nếu kernel không hỗ trợ; với cấu hình mặc định trên kernel cũ, submount có thể **không read-only dù top-level bind được đặt RO**. Không hạ cấp thành `bind-recursive=writable` hoặc chấp nhận RW ngầm để “cho chạy”; cần đo mount tree thực tế hoặc tránh chia sẻ subtree có nested mounts.

### 10.3. Recursive bind không giống propagation

- **Recursive bind:** Những mounts đã có **bên trong** cây nguồn có được hiển thị qua bind hay không và ở chế độ nào.
- **Mount propagation:** Những sự kiện mount/unmount **về sau** ở host/container được truyền qua các mount namespaces như thế nào.

Hai cơ chế liên quan nhưng không đồng nhất; một source path hẹp **không có nested mounts** thường dễ kiểm chứng hơn cả hai.

### 10.4. Kiểm tra cây mount trước khi cấp quyền

Trong host sandbox Linux:

~~~bash
# Read-only; nếu hệ thống có findmnt và quyền đọc tương ứng.
findmnt -R /srv/lab/input

# Kiểm tra mount tree và filesystem type từ host.
findmnt -T /srv/lab/input
~~~

Nếu `findmnt -R` hiển thị thêm mounts trong subtree, hãy xét từng nguồn/permission. Nếu không có `findmnt`, dùng nguồn đáng tin tương đương như `/proc/self/mountinfo` trong ngữ cảnh phù hợp; không tự mount thêm dữ liệu nhạy cảm để thử.

## 11. Mount propagation: vì sao nên giữ mặc định cô lập

### 11.1. Các kiểu phổ biến

| Kiểu | Trực giác về mount events | Rủi ro khi cấp rộng |
|---|---|---|
| `rprivate` | Các mount changes không tự truyền sang peer theo propagation group | Thường phù hợp ứng dụng thông thường |
| `rslave` | Nhận mount events từ phía master theo cấu trúc propagation | Container có thể thấy mounts mới từ host |
| `rshared` | Các mount events có thể truyền theo cả hai hướng trong shared group | Container có quyền mount mạnh có thể ảnh hưởng cấu trúc mounts ngoài phạm vi |

Docker bind mounts thường dùng `rprivate` theo mặc định trong môi trường hỗ trợ. Không tự đổi sang `rshared` vì một phần mềm nói “cần truy cập volume” mà chưa hiểu nguyên nhân.

### 11.2. Ví dụ mô hình

~~~text
Host                 Container
/srv/data             /data (bind)
  └─ disk-a              └─ disk-a

Sau đó host mount /srv/data/disk-b.

rprivate: container không mặc định nhận mount event mới.
rslave:   có thể nhận host->container propagation.
rshared:  có thể chia sẻ mount events hai hướng trong peer group.
~~~

Kết quả thực tế còn phụ thuộc **propagation state của source mount trên host**, runtime/OS và quyền của process. Đừng lấy sơ đồ này làm đảm bảo áp dụng mọi nền tảng; xác minh bằng `docker inspect`, `findmnt` và policy của platform.

### 11.3. Kubernetes `mountPropagation`

Kubernetes `volumeMounts[].mountPropagation` có các giá trị như `None`, `HostToContainer` và `Bidirectional`, với các giới hạn theo runtime/OS:

- `None`: thường tránh lan truyền mount events ngoài phạm vi.
- `HostToContainer`: cho phép container thấy mounts từ host theo thiết kế phù hợp.
- `Bidirectional`: có thể truyền mounts từ container ra host và được Kubernetes mô tả như yêu cầu đặc quyền cao; rủi ro lớn, chỉ phù hợp system-level storage agents được duyệt.

**Không bật `Bidirectional` cho ứng dụng web/database thông thường.** Một storage agent hoặc CSI/node plugin cần nó phải có threat model, capability/privilege review, cô lập host và audit riêng.

### 11.4. RO không thay thế mount propagation restrictions

RO giới hạn ghi qua mount cụ thể; propagation quyết định cập nhật cấu trúc mount được chia sẻ. Nếu attacker có quyền mount/daemon API hoặc host privilege, việc bạn đánh dấu một mount RO không tự ngăn họ khai thác đường quản trị khác. Cần ít quyền, mountPropagation mặc định và tránh host subtree có nested mounts.

## 12. Symlink, path resolution và TOCTOU

### 12.1. Path được cấp khác object thực

~~~text
/srv/app/config -> /srv/shared/config
/srv/shared/config/secret.env
~~~

Nếu người quản trị duyệt `/srv/app/config` theo *tên* mà không resolve nguồn đáng tin, một symlink có thể dẫn sang thư mục khác. Tương tự, một thư mục nguồn được sửa bởi user không tin cậy có thể đổi symlink trước/sau lúc runtime resolve mount path.

### 12.2. Rủi ro với file-level bind

Một file-level bind giúp giảm scope, nhưng:

- Bind target có thể chỉ thấy **inode/object đã được resolve lúc mount**; thay source bằng rename có thể không làm file bên trong cập nhật theo kỳ vọng.
- Với directory bind, thay file trong directory bằng rename có thể làm người đọc thấy version mới.
- Khi source có symlinks, hard links hoặc mounts khác, việc theo dõi tên file đơn thuần có thể bỏ sót objects.

**Không dựa trên “file tên A vẫn ở đó” để khẳng định dữ liệu không đổi.** Với dữ liệu nhạy cảm/cần integrity, kiểm tra resolved path, ownership, checksum/signature hoặc snapshot/version có độ tin cậy.

### 12.3. Các biện pháp phòng thủ

1. Chỉ định nguồn dưới thư mục đã được quản lý, không cho tenant/PR workflow tự tạo symlink của nguồn production.
2. Xác minh source tồn tại, đúng **file type** và owner trước khi mount.
3. Nếu input path có thể chứa symlink, reject hoặc resolve theo quy trình có khả năng chống race; tránh tự viết check-then-use thủ công dễ TOCTOU.
4. Hạn chế quyền host writer, quyền Docker socket/daemon và mount namespace privileges.
5. Có integrity verification đối với dữ liệu cấu hình quan trọng, không chỉ read-only mount flag.
6. Đối với Kubernetes, cập nhật kubelet/runtime và CSI drivers, không dùng version có lỗ hổng `subPath` đã biết.

### 12.4. Không lạm dụng symlink để thay thế mount quản lý

Một mount target `/app/config` trỏ đến vị trí khác trong image hoặc tạo symlink động khi startup có thể làm khó kiểm soát nguồn thực mà ứng dụng đọc. Hãy chọn target rõ ràng, gắn mount trực tiếp vào path phù hợp và kiểm tra từ bên trong container qua lệnh đọc-only.

## 13. Docker socket: mount `:ro` vẫn cực kỳ nguy hiểm

### 13.1. Đây không phải file dữ liệu thông thường

`/var/run/docker.sock` là UNIX domain socket để kết nối tới Docker daemon API trong nhiều triển khai Linux. Một container được cho phép **connect tới socket** có thể gửi các request quản trị Docker tùy daemon authorization; cờ bind `:ro` chủ yếu hạn chế sửa mount namespace/file entry, **không đảm bảo chặn thao tác ghi/điều khiển qua giao thức socket**.

~~~text
Container with read-only bind of /var/run/docker.sock
    |
    +--> connect to Unix socket
    +--> Docker Engine API
    +--> may create containers, mount host paths, inspect images,
         access volumes or alter host configuration under daemon authority
~~~

**Không cần chạy thử lệnh tấn công để xác minh rủi ro**. Đây là đặc điểm thiết kế của control-plane API; thực hành tốt là **không mount Docker socket vào workloads không tin cậy**, dù ở chế độ RO.

### 13.2. Anti-pattern cần phát hiện

~~~yaml
# CHỈ MINH HỌA RỦI RO; KHÔNG TRIỂN KHAI.
services:
  untrusted-build-job:
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

Nếu build cần Docker API, dùng builder isolation, service account có phạm vi, rootless/build services hoặc một API proxy **thực sự lọc endpoint/operations và xác thực** theo risk review. Không coi một reverse proxy “chỉ mount RO” đủ để hạn chế Docker API.

### 13.3. Các socket nhạy cảm khác

Ngoài Docker socket:

- Container runtime sockets (containerd/CRI-O) có thể cho điều khiển runtime/nodes.
- Kubelet/host agent sockets có quyền nhạy cảm theo triển khai.
- D-Bus/system service sockets có thể cấp quyền host process tương ứng.
- Secrets agent/API sockets có thể tiết lộ secrets theo identity.

Mỗi socket phải được đánh giá **theo API authority**, không theo permission `ro`/`rw` của bind mount. Nhiều socket không nên được đưa vào container ứng dụng.

## 14. Linux UID/GID, capabilities và user namespaces

### 14.1. Read-only mount là một tầng, DAC là tầng khác

Với source file owner 1000, group 2000, mode `0640`, tiến trình UID 10001/GID 10001 có thể không đọc được dù mount RO. Ngược lại, nếu file mode `0644` thì bất kỳ user nào có quyền traverse parent directories có thể đọc nếu mount/LSM cho phép.

| Điều kiện | Hệ quả |
|---|---|
| Mount `ro`, file permission cho phép read | Đọc được, ghi bị chặn do mount |
| Mount `ro`, DAC/ACL không cho read | Không đọc được |
| Mount `rw`, DAC không cho write | Ghi có thể bị chặn theo DAC |
| Mount `rw`, process có quyền/capabilities quá rộng | Có thể ghi nhiều hơn dự kiến |
| Mount `ro`, host process khác có `rw` | Dữ liệu gốc vẫn có thể đổi |

### 14.2. Chạy non-root

~~~bash
# Chạy ở Docker sandbox với dataset có quyền đọc phù hợp.
docker run --rm \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount type=bind,source=/srv/lab/input,target=/input,readonly \
  busybox:1.36.1 sh -c 'id; ls -la /input'
~~~

Chạy non-root giảm tác hại khi process bị chiếm, nhưng **không làm một read-only mount trở thành secret barrier** nếu nguồn có file readable. Hãy test UID/GID thực cùng với DAC/ACL/LSM trước khi kết luận app sẽ đọc được.

### 14.3. User namespace/rootless

Với user namespace remapping hoặc rootless runtime, UID 0 bên trong container có thể ánh xạ sang UID không đặc quyền ở host. Điều này giảm một số rủi ro đối với host paths, nhưng mapping/ACL/SELinux có thể khiến mount không đọc được hoặc ứng dụng cần điều chỉnh ownership. Không bật `chmod 777` hoặc `chown -R` trên thư mục host nhạy cảm chỉ để sửa permission denied.

### 14.4. Linux capabilities không được dùng thay mount flags

`CAP_DAC_OVERRIDE`, `CAP_SYS_ADMIN` và quyền điều khiển mount namespace có ảnh hưởng lớn tùy host/user namespace/context; application containers thông thường không cần chúng. `--cap-drop ALL`/Pod security policies hữu ích cùng read-only mounts, nhưng không phải mọi chương trình sẽ chạy nếu drop toàn bộ capabilities. Grant những capabilities tối thiểu, có lý do và tests.

## 15. SELinux, AppArmor và mount labels

### 15.1. RO chỉ là một lớp VFS

SELinux và AppArmor có thể giới hạn container truy cập file/path theo policy và labels/profiles. Một bind mount có cờ `ro` vẫn có thể đọc bị từ chối bởi SELinux/AppArmor; hoặc một bind `rw` vẫn bị chặn theo LSM. Đây là **defense in depth** với DAC, namespace và capabilities.

### 15.2. Docker SELinux bind options `:z` và `:Z`

Trên hệ thống Docker có SELinux support, `:z` và `:Z` có thể relabel bind mount content cho container(s) theo semantics của Docker:

- `:z`: cho phép sử dụng shared label phù hợp khi dữ liệu cần chia cho nhiều containers.
- `:Z`: private/unshared label cho một container context.

**Rủi ro nghiêm trọng:** Những tùy chọn này có thể **thay nhãn SELinux trên dữ liệu nguồn ở host**. Không áp `:z`/`:Z` với `/home`, `/etc`, `/usr`, system directories hoặc shared production path chỉ để khắc phục access denied. Hãy dùng directory lab disposable hoặc quy trình volume/CSI label được quản trị và tài liệu runtime tương ứng.

### 15.3. Permission denied không luôn là lỗi `ro`

Khi app không đọc được file:

1. Kiểm tra source path tồn tại/đúng type.
2. Kiểm tra UID/GID, DAC, ACL và parent directory execute/traverse.
3. Kiểm tra SELinux/AppArmor denials/labels.
4. Kiểm tra effective mount options và user namespace mapping.
5. Kiểm tra CSI/NFS server-side permissions nếu là remote volume.

Không chuyển mount thành RW hoặc chạy `--privileged` ngay, vì lỗi có thể hoàn toàn không liên quan quyền ghi.

## 16. Kubernetes: rootfs chỉ đọc và `volumeMounts.readOnly`

### 16.1. Manifest Pod tham khảo

~~~yaml
# Pseudocode triển khai vào sandbox; image digest placeholder chưa hợp lệ.
apiVersion: v1
kind: Pod
metadata:
  name: report-reader-demo
  namespace: demo
spec:
  automountServiceAccountToken: false
  containers:
    - name: reader
      image: registry.example.invalid/team/report-reader@sha256:REPLACE_WITH_DIGEST
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: input-config
          mountPath: /app/config
          readOnly: true
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: input-config
      configMap:
        name: report-reader-config
    - name: scratch
      emptyDir:
        sizeLimit: 32Mi
~~~

**Lưu ý:** Đây chỉ là một mẫu. Pod sẽ không chạy nếu ConfigMap không tồn tại, digest placeholder chưa thay, image cần permissions hoặc Pod admission policy khác. `emptyDir` thường dùng backing node ephemeral storage (mặc định), không mặc định RAM; nếu chọn `medium: Memory` thì dùng tmpfs với constraints phù hợp. Rootfs RO **không ngăn** ghi vào `/tmp` thuộc `emptyDir`.

### 16.2. Ý nghĩa của các cờ

| Trường | Phạm vi |
|---|---|
| `containers[].securityContext.readOnlyRootFilesystem` | Chỉ filesystem gốc của container đó |
| `containers[].volumeMounts[].readOnly` | Chỉ một volume mount của container đó |
| `containers[].securityContext.runAsUser` | Identity process liên quan file DAC |
| `spec.securityContext.fsGroup` | Supplementary group/volume ownership management tùy driver và policy |
| `spec.automountServiceAccountToken: false` | Không tự gắn Kubernetes API token nếu workload không cần |
| `volumes[].emptyDir` | Writable ephemeral workspace cho Pod, tách với immutable rootfs |

### 16.3. Per-container mount policy

Trong cùng một Pod, hai containers có thể mount một volume với options khác nhau nếu volume/source/driver cho phép. Một container A đặt `readOnly: true` **không tự** ngăn container B được gắn RW vào cùng backing volume. Cần kiểm tra toàn bộ `spec.containers`, `initContainers`, `ephemeralContainers` và workload controllers.

### 16.4. Read-only rootfs và workload behavior

Một số ứng dụng Java/Python/Node hoặc binaries khác tạo cache/temp files trong `/tmp`, `/run`, home directory hay các library cache dirs. Thay vì bật lại writable rootfs:

- Xác định chính xác đường ghi qua logs/traces.
- Đặt writable `emptyDir`/tmpfs vào **đúng target** với quota.
- Tắt cache nếu không cần hoặc chuyển cache vào ephemeral storage.
- Đưa logs ra stdout/stderr; hạn chế secrets trong logs.
- Test startup, readiness, shutdown, sidecar/init và volume ownership dưới UID thật.

### 16.5. Secret và ConfigMap không phải mutable config file bình thường

ConfigMap/Secret volumes thường được trình bày dưới dạng projected files với cơ chế read-only theo Kubernetes; sự thay đổi ConfigMap/Secret từ Kubernetes control plane có thể được kubelet cập nhật với độ trễ, trừ một số cách mount (đặc biệt `subPath`). Container không nên được cấp quyền ghi vào projected data để “cập nhật config”; thay đổi nên do owner cập nhật source và rollout/reload theo quy trình.

## 17. Kubernetes `hostPath`: lối đi từ Pod tới node

### 17.1. Vì sao hostPath có rủi ro cao?

`hostPath` cho Pod mount file/directory của **node nơi Pod chạy**. Nó có thể cần cho node-level agents, CSI drivers, log collectors hoặc system utilities, nhưng tạo đường nối trực tiếp tới filesystem host.

~~~yaml
# ANTI-PATTERN: KHÔNG triển khai manifest này.
volumes:
  - name: host-root
    hostPath:
      path: /
      type: Directory
~~~

Kể cả nếu container mount root host `readOnly: true`, nó vẫn có thể **đọc** rất nhiều dữ liệu nhạy cảm của node nếu filesystem permissions/LSM cho phép. Nếu RW và container đặc quyền cao, mức độ rủi ro lớn hơn.

### 17.2. `hostPath.type` không phải authorization

Kubernetes hỗ trợ các kiểu `hostPath` như `Directory`, `DirectoryOrCreate`, `File`, `FileOrCreate`, `Socket`, `CharDevice` hoặc `BlockDevice` (tùy phiên bản). Type giúp kubelet kiểm tra/tạo loại object nhưng **không tự đảm bảo path an toàn**.

| Cấu hình | Rủi ro hoặc giới hạn |
|---|---|
| `path: /` | Phơi toàn bộ node root filesystem |
| `path: /var/log` | Logs chứa tenant/service info, có thể nhạy cảm |
| `path: /etc` | Host configuration, certificates/secret files |
| `path: /var/run/docker.sock` | Quyền tương tác với Docker daemon API |
| `type: DirectoryOrCreate` | Kubelet có thể tạo source nếu chưa tồn tại; gây side effects/ownership issues |
| `readOnly: true` | Không cho ghi qua mount, **không giảm phạm vi file có thể đọc** |

### 17.3. Pod Security Standards

**Kubernetes Pod Security Standards Baseline và Restricted không cho sử dụng hostPath volumes**. Nếu một node agent có yêu cầu được phê duyệt, cần chạy trong namespace/trust boundary có security exemption được kiểm soát bằng admission/RBAC, audit và hạn chế source path rõ ràng.

Không tạo ngoại lệ `hostPath: /*` toàn cluster. Hãy tìm phương án CSI, projected resource, sidecar, per-node controller, log shipping API hoặc service interface trước khi đưa host path vào Pod.

### 17.4. Không áp `hostPath` cho dữ liệu cần portable

Nếu Pod bị scheduler đưa sang node khác, `hostPath` có thể trỏ tới dữ liệu khác hoặc không tồn tại. Persistence/backup/availability sẽ phụ thuộc node. Với dữ liệu ứng dụng cần di chuyển giữa nodes, chọn PVC/CSI theo storage policy thay vì mặc định hostPath.

### 17.5. Nếu buộc phải dùng hostPath

1. Định danh cụ thể directory/file cần thiết, không dùng host root hoặc parent quá rộng.
2. Đặt `type` phù hợp và tránh auto-create nếu không cần.
3. Mount `readOnly: true` cho người đọc.
4. Chạy non-root, drop capabilities, hạn chế SELinux/AppArmor, không tự privileged.
5. Kiểm tra nested mounts, symlink/path resolution và secret exposure.
6. Đặt Pod/namespace owner, node constraints, deployment/change approval.
7. Dùng read-only test và quan sát node-level audit an toàn.
8. Giám sát khi host source path bị đổi, container image thay hoặc mount scope tăng.

## 18. Kubernetes ConfigMap, Secret và projected volume

### 18.1. Thay bind host config bằng Kubernetes objects khi phù hợp

Một app cần file `settings.yaml` không chứa bí mật. ConfigMap là phương án phát config theo namespace/release policy:

~~~yaml
# ConfigMap giả định trong namespace demo.
apiVersion: v1
kind: ConfigMap
metadata:
  name: report-settings
  namespace: demo
data:
  settings.yaml: |
    mode: safe
    logLevel: info
~~~

Và volume mount ở Pod:

~~~yaml
volumes:
  - name: settings
    configMap:
      name: report-settings
      items:
        - key: settings.yaml
          path: settings.yaml
containers:
  - name: app
    volumeMounts:
      - name: settings
        mountPath: /app/config
        readOnly: true
~~~

Các YAML snippets trên **là mảnh của hai resource khác nhau**, không phải một manifest hoàn chỉnh. Với Kubernetes ConfigMap/Secret/projected volumes, file được cung cấp theo cơ chế read-only; không dùng chúng làm nơi app ghi state.

### 18.2. Secret không phải ConfigMap có Base64

Kubernetes Secret chứa dữ liệu có độ nhạy cao hơn ConfigMap, nhưng **base64 trong YAML là encoding, không phải mã hóa**. Cần RBAC tối thiểu đối với Secret API, encryption at rest của etcd nếu triển khai cho phép, admission restrictions, secret source/rotation và bảo vệ quyền đọc Pod/exec/logs.

**RO mount không chống leak**: bất kỳ process nào có quyền đọc file secret vẫn có thể đưa nội dung ra egress hoặc log. Với workload không cần Kubernetes API token, cân nhắc `automountServiceAccountToken: false` và chỉ cấp Secret keys cần thiết.

### 18.3. Mount chỉ đúng key cần thiết

Nếu Secret có nhiều keys, chọn qua `items` để hạn chế file được trình bày:

~~~yaml
# Pod volume fragment; Secret phải tồn tại và được provision hợp lệ.
volumes:
  - name: db-auth
    secret:
      secretName: orders-db-credentials
      items:
        - key: client-cert.pem
          path: client-cert.pem
        - key: client-key.pem
          path: client-key.pem
containers:
  - name: app
    volumeMounts:
      - name: db-auth
        mountPath: /run/secrets/orders-db
        readOnly: true
~~~

Tuy nhiên nếu workload có quyền get toàn bộ Secret qua Kubernetes API hoặc được mount Secret khác, `items` một mình không tạo permission boundary đáng tin. Hạn chế quyền API, Secret scope, service identity và secret content trong cả namespace.

### 18.4. `subPath` và cập nhật ConfigMap/Secret

`subPath` cho phép mount một đường dẫn con của volume vào một đích cụ thể, nhưng **file ConfigMap/Secret được mount qua `subPath` không nhận cập nhật tự động theo cách projected volume thông thường**, theo tài liệu Kubernetes. App cần reload/versioned rollout thay vì tin nội dung subPath tự thay.

Đây còn là bề mặt nhạy cảm do các lỗ hổng symlink/path traversal trong cơ chế subPath từng xuất hiện và đã được vá theo các phiên bản. Hãy duy trì kubelet/runtime/CSI versions được hỗ trợ, tránh user-controlled subPath nếu không cần và tuân thủ PSS/admission.

### 18.5. Secrets Store CSI Driver và external secret backends

Một CSI driver có thể mount dữ liệu từ secret manager bên ngoài vào Pod, có tùy chọn auto rotation hoặc syncing tùy provider/version. Cần đánh giá:

- Workload identity dùng để lấy bí mật có scope nào?
- File chỉ đọc với UID/mode ra sao và có khả năng đổi nội dung theo rotation không?
- Secrets có bị đồng bộ sang Kubernetes Secret/etcd và tăng blast radius không?
- Khi provider outage, Pod startup/restart behavior là gì?
- App có xử lý reload/rotation an toàn không?

Không gắn secret manager admin credentials vào Pod để tự lấy nhiều secret. Cờ `readOnly` của mount không bù cho IAM backend quá rộng.

## 19. PersistentVolume và PVC: access modes khác mount options

### 19.1. Các access modes phổ biến

| Access mode | Ý nghĩa về khả năng sử dụng |
|---|---|
| `ReadWriteOnce (RWO)` | Mount read-write bởi **một node** tại một thời điểm theo hỗ trợ driver; có thể có nhiều Pods cùng node |
| `ReadOnlyMany (ROX)` | Mount read-only bởi nhiều nodes theo khả năng storage driver |
| `ReadWriteMany (RWX)` | Mount read-write bởi nhiều nodes theo khả năng driver |
| `ReadWriteOncePod (RWOP)` | Chỉ một Pod có quyền sử dụng read-write một PVC tại một thời điểm nếu CSI/support đáp ứng |

Đây là **access/attach modes**, không phải danh sách bảo đảm bất biến hoặc cơ chế authorization độc lập. Kubernetes docs lưu ý access modes không phải bản thân một chính sách chống ghi sau khi volume đã mount; cần xem `volumeMounts.readOnly`, backend exports/mount options và behavior CSI.

### 19.2. Một PVC có thể được mount RO cho một consumer

~~~yaml
# Fragment của Pod spec; PVC report-data phải tồn tại.
spec:
  containers:
    - name: report-viewer
      image: registry.example.invalid/team/report-viewer@sha256:REPLACE_DIGEST
      volumeMounts:
        - name: report-data
          mountPath: /reports
          readOnly: true
  volumes:
    - name: report-data
      persistentVolumeClaim:
        claimName: report-data
        readOnly: true
~~~

`readOnly: true` ở `persistentVolumeClaim` volume source hoặc `volumeMounts` có tác động theo API/runtime/plugin; với policy cần kiểm tra effective mount/driver behavior, không suy từ `ReadOnlyMany` alone. Đây là fragment không có metadata/namespace hoàn chỉnh.

### 19.3. Một PVC RWX chia sẻ giữa services

Một shared RWX PVC cho phép nhiều workloads đọc/ghi cùng data (nếu backend và credentials cho phép). Nếu một service chỉ cần đọc, **mount nó read-only** và cân nhắc separate access/identity ở storage backend. Một người dùng có quyền khác vẫn có thể ghi, và người đọc sẽ thấy dữ liệu đổi.

### 19.4. Không tin source path trong PV như một repo artifact immutable

PV có thể trỏ NFS export, CSI volume, snapshot hoặc disk; tính bất biến/khả năng rollback tùy backend. Những object kèm metadata Kubernetes không tự đảm bảo underlying file contents không đổi. Với input quan trọng, checksum/signature/versioned snapshots có giá trị bổ sung.

### 19.5. Chính sách PV/PVC cho môi trường nhiều tenant

- Namespace/RBAC giới hạn ai tạo PVC và ai sửa workload để gắn PVC.
- CSI storage class và volume topology theo tenant/trust zone.
- Access modes và mount options phù hợp workload.
- Encryption at rest/in transit và backend authentication, không chỉ Kubernetes flags.
- Snapshot/backup/restore có test, retention và owner.
- Tránh cross-tenant mount/copy không được phê duyệt.

## 20. NFS, SMB và remote volumes: RO ở client chưa phải RO ở server

### 20.1. Điểm cần phân biệt

~~~text
Container -- RO mount --> Node client mount --> Network --> NFS/SMB server
                                                  |
                                          Export/share policy
                                                  |
                                            Backing storage
~~~

Nếu một Pod mount NFS read-only, một actor khác có quyền RW trên export hoặc storage backend vẫn có thể thay data. Ngược lại, backend export server-side read-only có thể ngăn nhiều đường ghi hơn, tùy identity/policy.

### 20.2. Threat model

| Bề mặt | Rủi ro | Kiểm soát |
|---|---|---|
| NFS export path | Client có thể tới nhiều dữ liệu hơn cần | Per-service subdirectory/export, allowlisted clients |
| NFS identity/UID mapping | Client/root identity mapping không phù hợp | Root squashing/authorization và UID/GID phù hợp |
| SMB credentials | Một shared account có nhiều share rights | Per-workload service credential, secret rotation |
| Transport | Traffic/certificates có thể bị quan sát/giả mạo | Network encryption/Kerberos/SMB encryption/TLS theo backend |
| Shared RW source | Actor ngoài Pod sửa nội dung | Server-side ACL, snapshots, integrity checks |
| Stale cache | File changes không hiện ngay | Cache coherency/reload semantics và tests |
| Availability | Storage server outage làm app fail | Timeout/retry, offline mode/restore plan |

**Đừng suy “đã mount :ro” là NFS server chắc chắn được export RO hoặc toàn bộ actors khác bị cấm ghi.**

### 20.3. Data in transit và backup

Read-only không mã hóa luồng đọc. Với dữ liệu nhạy cảm trên network storage, cần cơ chế transport encryption và authenticated endpoints mà backend hỗ trợ. Snapshot/backup có integrity/retention riêng; RO mount không thay giải pháp phục hồi trước ransomware hoặc lỗi cấu hình.

### 20.4. Mount options như `nodev,nosuid,noexec`

Các mount flags bổ sung có thể giảm một số rủi ro:

- `nodev`: không diễn giải device special files như devices ở filesystem tương ứng.
- `nosuid`: hạn chế hiệu lực setuid/setgid hoặc file capabilities tùy kernel/platform.
- `noexec`: ngăn exec trực tiếp binary từ mount theo VFS semantics.

**Không coi `noexec` là chặn tuyệt đối mọi script execution**: interpreter đã nằm ở filesystem executable vẫn có thể được dùng để đọc/chạy nội dung file nếu quyền cho phép. Khả năng cấu hình các options này phụ thuộc volume driver, Kubernetes storage class/PV mountOptions, container runtime và OS. Đừng bật tùy ý trên filesystem cần chạy binaries nếu chưa test.

## 21. Admission và policy-as-code cho mount scope

### 21.1. Những cấu hình nên bị phát hiện

| Dấu hiệu | Vì sao đáng kiểm tra? |
|---|---|
| Docker `--privileged` + host RW bind | Có thể thao tác host với quyền rất rộng |
| Docker socket bind, dù `:ro` | Docker API vẫn có thể nhận operations |
| HostPath `/`, `/etc`, `/var/lib/kubelet` hoặc các path nhạy cảm | Phơi host configuration, tokens/volumes |
| Kubernetes `hostPath` ngoài approved agents | Vượt ranh giới node/container |
| VolumeMount thiếu `readOnly: true` khi consumer chỉ đọc | Có thể ghi qua mount nếu nguồn cho phép |
| `mountPropagation: Bidirectional` không có lý do | Có thể lan truyền mounts tới host |
| `readOnlyRootFilesystem: false` trên stateless release | Mở rộng mutable filesystem surface |
| Chia một PVC RWX cho nhiều trust zones | Lateral modification/cross-tenant access |
| Secret mount quá rộng, API token auto-mount không cần | Tăng dữ liệu và credentials lộ khi app compromise |
| Mount source đến từ untrusted workspace/PR | Symlink/path substitution, tampered config/build inputs |

### 21.2. Chính sách ý định (pseudocode)

~~~yaml
# KHÔNG phải Pod/OPA/Kyverno API; cần ánh xạ sang engine cụ thể.
mountSecurityPolicy:
  defaultRootFilesystem: readOnly
  allowPersistentWriteOnlyAt:
    - /var/lib/app-data
  allowScratchWriteOnlyAt:
    - /tmp
    - /run
  disallowHostPaths:
    - /
    - /etc
    - /root
    - /var/run/docker.sock
    - /var/lib/kubelet
  denyUnapprovedHostPath: true
  denyBidirectionalMountPropagation: true
  requireReadOnlyForConfigMounts: true
  requireSecretScopeAndOwner: true
  requireNonRootAndCapabilityReview: true
  requireNegativeWriteTests: true
~~~

`allowPersistentWriteOnlyAt` trong ví dụ là nơi app có **thể cần writable persistent mount**, không phải API cấu hình có hiệu lực. **Một YAML policy intent không tự enforce**; cần policy engine, runtime admission, RBAC và tests tương ứng với môi trường.

### 21.3. Kubernetes Pod Security Admission

Pod Security Admission có thể enforce Baseline/Restricted theo namespace labels, nhưng không nên tự cho rằng profile `Restricted` kiểm tra tất cả cờ như `readOnlyRootFilesystem` theo mọi phiên bản. Kiểm tra Pod Security Standards cụ thể. Dùng policy bổ sung nếu tổ chức yêu cầu:

- Rootfs must be RO cho stateless workloads.
- Chỉ một số volumes/targets được phép RW.
- Không mount Kubernetes Secrets không thuộc scope.
- Không dùng `subPath` từ input không tin cậy.
- Không gắn Docker/containerd sockets.

### 21.4. Tách quyền chỉnh Pod khỏi quyền đọc Secret/PVC

Ngay cả khi người dùng không có `get secrets` trực tiếp, nếu họ có quyền tạo Pod gắn một Secret hợp lệ trong namespace hoặc exec/read Pod contents thì theo mô hình access có thể có đường lấy dữ liệu tùy RBAC/admission. Hạn chế người được tạo workloads ở namespace chứa secrets nhạy cảm, áp policy về allowed Secret/PVC refs và review service account.

### 21.5. Không dùng image provenance thay filesystem policy

Image được ký và scan không chứng minh những hostPaths/runtime mounts an toàn. Bảo vệ build-time artifacts và runtime volume grants là **hai tầng**. Policy release/admission phải kiểm tra cả image trust lẫn mount configuration.

## 22. Kiểm toán mount: đọc cả cấu hình lẫn hiện trạng

### 22.1. Docker inspect

~~~bash
# Container lab đã chạy tên lab-ro-reader; chỉ đọc.
docker inspect lab-ro-reader --format '{{json .Mounts}}'
docker inspect lab-ro-reader --format '{{json .HostConfig.Binds}}'
docker inspect lab-ro-reader --format '{{json .HostConfig.ReadonlyRootfs}}'
docker inspect lab-ro-reader --format '{{json .HostConfig.Privileged}}'
~~~

**Lưu ý:** Cấu hình `Mounts` trong inspect cho thấy Docker nhận gì tại thời điểm inspection, nhưng không chứng minh mọi process/capability/LSM và nested mounts đều được enforce. Với complex filesystem, xem thêm runtime mountinfo trong container được phép.

### 22.2. Đọc mountinfo bên trong container

~~~bash
# Chỉ đọc nếu container lab có /proc và quyền exec.
docker exec lab-ro-reader cat /proc/self/mountinfo

# Nếu tool mount tồn tại:
docker exec lab-ro-reader mount
~~~

`mountinfo` gồm mount IDs, mount points, filesystem types/options và optional propagation fields. Path format/escape phức tạp; nên lọc theo exact mount target, không nhầm một `ro` của rootfs với target RO khi có nested mount.

### 22.3. Kubernetes resource audit

~~~bash
# Read-only; namespace demo đã được cấp quyền.
kubectl -n demo get pods -o yaml
kubectl -n demo get deployments -o yaml
kubectl -n demo get pvc
kubectl -n demo describe pod report-reader-demo
~~~

Kiểm tra toàn bộ `volumes`, `volumeMounts` ở `containers`, `initContainers` và `ephemeralContainers`, cùng `hostPath`, `subPath`, `mountPropagation`, `readOnlyRootFilesystem`, `fsGroup` và admission audit. Với controller, quan sát Pod thực thay vì chỉ manifest template cũ.

### 22.4. CSI và backend audit

Với remote CSI, kiểm tra:

- CSI driver/node plugin version và support flags.
- PV/PVC access modes, mountOptions, storage class và reclaim policy.
- Backend ACL/IAM, encryption và actual read-only export/volume capability.
- Mount errors/event logs, uid/gid/SELinux labels.
- Snapshot/backup/quota health.

Không suy từ `PVC Bound` là permission/isolation đã đúng.

## 23. Kiểm chứng đúng: đọc thành công, ghi bị từ chối

### 23.1. Hai loại bằng chứng phải song hành

1. **Positive test:** Process với UID/GID production đọc được file cần thiết.
2. **Negative test:** Process đó không ghi/rename/delete/create được trên mount RO.

Nếu chỉ test denied write mà cả read cũng fail do DAC hoặc file không tồn tại thì chưa chứng minh cấu hình hoạt động đúng theo yêu cầu. Nếu chỉ test read succeeds mà không thử write deny, chưa chứng minh mount effective RO.

### 23.2. Phân biệt `EROFS` và `EACCES`

Khi thử ghi:

- `Read-only file system` thường tương ứng `EROFS`, dấu hiệu mount/filesystem không cho ghi.
- `Permission denied` thường tương ứng `EACCES`/`EPERM` do DAC/LSM/other checks.

Thông báo có thể phụ thuộc shell/tool/runtime. Không chỉ dựa một dòng stderr; kết hợp `inspect`/mountinfo, process identity và kết quả thực tế trên host. Cả hai đều có thể chặn ghi nhưng cơ chế khác nhau.

### 23.3. Thử chỉ trên file disposable

Không thử `rm -rf`, `chown -R` hoặc viết vào thư mục production để xem RO có hiệu lực không. Tạo file thử trong nguồn sandbox do bạn sở hữu; kiểm tra hash/contents trước/sau. Dữ liệu mẫu phải không nhạy cảm.

### 23.4. Các kịch bản test mở rộng

| Trường hợp | Kiểm tra cần có |
|---|---|
| Read-only rootfs + tmpfs | Rootfs write bị chặn, tmpfs scratch ghi được |
| ConfigMap/Secret projected | App đọc key đã duyệt; không được sửa projection từ Pod |
| Bind directory có nested mounts | Submount RO/không xuất hiện đúng policy |
| Host source thay từ bên ngoài | Reader cập nhật thế nào, reload/version integrity? |
| Pod nhiều containers | Container không cần ghi không được mount RW |
| Privileged/system agent | Exception đúng scope và mount propagation đúng lý do |
| PVC RO consumer | Actual mount readonly và backend permissions đúng |
| Path qua symlink | Source resolved path không vượt allowlist |
| Docker socket `:ro` | Bị **chặn hẳn bởi policy** khi không cần; không test API phá hoại |

## 24. Tình huống 1 — Đọc một CSV mà lộ backup host

Ứng dụng chỉ cần `/srv/reports/customer-summary.csv` nhưng CI template cũ mount `/srv:/data:ro`. Khi container bị compromise, attacker đọc `/srv/backups` có metadata khách hàng dù không thể ghi vào source.

**Đường tấn công:**

~~~text
Vulnerable app
   -> read /data/backups
   -> exfiltration over outbound HTTPS
   -> loss of confidentiality despite bind :ro
~~~

**Giảm rủi ro:**

1. Chỉ định file nguồn cụ thể, không mount parent `/srv`.
2. Tách backups ra storage identity/trust zone khác; file readable không được nằm dưới tree mount của ứng dụng.
3. Đặt process non-root và DAC/ACL, bảo vệ host source.
4. Giới hạn egress, dùng logs/alerts cho bất thường và data access monitoring khi phù hợp.
5. Rebuild/deploy config mới và verify mounts thực tế; nếu đã có exfiltration, incident response cho dữ liệu và credentials liên quan.

**Bài học:** `ro` làm giảm data tampering, không ngăn exfiltration dữ liệu mà process được phép đọc.

## 25. Tình huống 2 — Một volume RW được chia giữa web app và backup tool

Hai containers dùng cùng named volume `orders-data`:

~~~text
web-app  -> orders-data (RW)
backup   -> orders-data (RW)
~~~

Backup tool chỉ cần đọc để snapshot nhưng lại được RW. Nếu backup tool hoặc its image bị compromise, attacker có thể sửa dữ liệu nguồn, làm sai backup hoặc xóa state.

**Thiết kế tốt hơn:**

~~~text
web-app     -> orders-data (RW, app owner, controlled)
backup-tool -> orders-data (RO, backup process non-root)
backup-out  -> separate backup destination (RW, write-only policy where supported)
~~~

**Giới hạn:** Đọc một database directory đang được cập nhật không bảo đảm snapshot nhất quán. Backup phải dùng cơ chế database-consistent snapshot hoặc backup API được hỗ trợ, version pinning, integrity verification và restore test. RO mount chỉ bảo vệ không cho backup tool ghi vào nguồn, không tự đảm bảo bản backup đúng.

## 26. Tình huống 3 — Kubernetes hostPath để lấy log

Một log collector Pod được cấp:

~~~yaml
# Fragment rủi ro: chỉ minh họa, không triển khai.
volumes:
  - name: node-root
    hostPath:
      path: /
      type: Directory
containers:
  - name: collector
    volumeMounts:
      - name: node-root
        mountPath: /host
        readOnly: true
~~~

Collector có thể đọc nhiều host files ngoài log, bao gồm config và sensitive paths nếu DAC/LSM cho phép. Dù RO, source scope vẫn quá rộng.

**Cách xử lý:** Ưu tiên log collection APIs/CRI log stream hoặc mount đúng thư mục log được duyệt, readOnly, restrict node agent deployment và không cấp Kubernetes/container runtime sockets không cần. Với Pod Security Standards, hostPath cần exception có owner/approval và security controls; một user-facing app không nên nhận exception để debug.

## 27. Runbook khi phát hiện mount quá rộng hoặc có dấu hiệu ghi trái phép

### 27.1. Dấu hiệu cảnh báo

- Docker `inspect` cho thấy bind RW trên một host directory đáng lẽ chỉ đọc.
- Pod deployment mới xuất hiện `hostPath: /` hoặc `/var/run/docker.sock`.
- Audit phát hiện thay đổi config/certificate/backup files đúng lúc container bị compromise.
- Một container đọc các files khác ngoài phạm vi ứng dụng.
- App unexpectedly có quyền `CAP_SYS_ADMIN`/`privileged` cùng `Bidirectional` mount propagation.
- NFS/CSI volume được gắn RW ở workload chỉ cần đọc.
- Một image/script mới mount source path từ CI workspace do pull request không tin cậy kiểm soát.
- Backup service được gắn production data RW mà không có write justification.

### 27.2. Quy trình ứng phó

1. **Xác nhận dữ kiện:** Container/Pod ID, image digest, runtime, node, mount type/source/target, RW flag, propagation, UID/GID và effective capabilities.
2. **Xác định owner/source:** Data owner, storage/host owner, workload/service account, nguồn duyệt và thời điểm mount được thêm.
3. **Đánh giá phạm vi dữ liệu:** File nào có thể đọc; có credentials/backup/other tenants không; nested mounts và symlinks có mở scope thêm không.
4. **Đánh giá đường ghi:** Container RW mount, host writers, other pods/containers, CSI exports, Docker socket hoặc privileged daemon APIs.
5. **Bảo toàn chứng cứ:** Manifest, `docker inspect`, audit logs, file hashes, timestamps, volume/snapshot state và alerts. Không chạy `rm -rf` hay `chown -R` để “sửa nhanh”.
6. **Contain theo mức độ:** Dừng/đổi workload, chặn egress, revoke leaked credentials, giảm storage IAM, quarantine image hoặc tách network tùy incident commander.
7. **Khôi phục integrity:** Restore config/data từ nguồn verified, dùng checksums/snapshots có kiểm chứng, kiểm tra signed artifacts và backup integrity.
8. **Sửa cấu hình:** Gỡ hostPath/daemon socket không cần, thu hẹp source path, dùng RO mount, non-root/LSM, tách RW data volume.
9. **Kiểm thử regression:** Read allow, write deny, ngoài scope không đọc được, workload vẫn hoạt động, backend access đúng, logs/audits đầy đủ.
10. **Rà soát hệ thống:** Tìm templates/CI/manifests tương tự, update policy-as-code, revoke temporary exceptions, postmortem và owner/deadline.

### 27.3. Evidence record

~~~text
incident_id:         <internal-ID>
observed_at:         <UTC-RFC3339>
environment:         <host/cluster/namespace>
workload:            <container-ID or Pod UID>
image_digest:        sha256:<actual-digest>
mount_type:          bind | volume | tmpfs | PVC | CSI | hostPath
source:              <sanitized-source>
target:              <container-path>
effective_rw:        true | false | unknown
recursive_mounts:    <count/paths if relevant>
propagation:         rprivate | rslave | rshared | ...
process_identity:    <UID/GID; privileges>
data_classification: <public/internal/confidential/restricted>
owner:               <team>
confirmed_exposure:  <read/write/exfiltration/unknown>
containment:         <action/approver>
verification:        <allowed/denied tests and evidence>
next_review:         <time/owner>
~~~

**Không ghi file contents nhạy cảm hoặc secret values vào evidence record.** Nếu cần lưu bản sao pháp chứng của file, dùng kho có ACL/retention và quy trình bảo toàn chứng cứ.

## 28. Bài thực hành có hướng dẫn

> **An toàn chung:** Các lab dưới đây chỉ trên **sandbox Linux Docker Engine/Kubernetes** hoặc tabletop. Không chạy trên host dùng chung nếu chưa có quyền và tài nguyên/tên lab chưa được phân bổ. Các container images/tags minh họa cần được người hướng dẫn phê duyệt hoặc pin digest từ registry tin cậy. Những test ghi chỉ đụng file disposable do chính lab tạo; không thử thay/xóa file host ngoài scope. Các ví dụ có thể khác trên Docker Desktop, rootless, remote daemon, SELinux và CSI drivers.

### Lab A — Tạo dữ liệu mẫu và bind read-only

**Mục tiêu:** Chứng minh reader đọc được một file nhưng không thể tạo file mới qua bind mount RO.

Trên Linux **host Docker lab riêng**:

~~~bash
# Chạy trong shell host của sandbox. Không dùng thư mục dữ liệu thật.
LAB_ROOT="$(mktemp -d /tmp/readonly-mount-lab.XXXXXX)"
mkdir -p "$LAB_ROOT/input"
printf 'id,value\n1,approved\n' > "$LAB_ROOT/input/sample.csv"
chmod 755 "$LAB_ROOT" "$LAB_ROOT/input"
chmod 644 "$LAB_ROOT/input/sample.csv"

docker run --rm \
  --mount type=bind,source="$LAB_ROOT/input",target=/input,readonly \
  busybox:1.36.1 sh -c '
    echo "READ TEST:"
    cat /input/sample.csv
    echo "WRITE TEST (must fail):"
    if touch /input/should-not-exist; then
      echo "FAIL: unexpected write"; exit 1
    else
      echo "PASS: write denied"
    fi
  '
~~~

**Tiêu chí PASS:**

- Dữ liệu mẫu được in đúng.
- Thao tác `touch` tại `/input` bị từ chối.
- Trên host `$LAB_ROOT/input` không xuất hiện `should-not-exist`.
- Không có host source path ngoài thư mục tạm được chia sẻ.

**Lưu ý:** Dùng `chmod` trên **chỉ thư mục/file do lab tạo** để đảm bảo reader đọc được. Nếu sandbox có userns/rootless/SELinux gây khác biệt, kiểm tra quyền thay vì chmod các đường dẫn khác. Chỉ xóa thư mục tạm sau khi xác nhận chính bạn đã tạo nó và không còn process sử dụng; không chạy cleanup bằng path rỗng/không được kiểm tra.

### Lab B — Kiểm tra dữ liệu thật sự là RO

Trên Docker lab có container `lab-ro-reader` do người học tạo và đang chạy:

~~~bash
docker inspect lab-ro-reader --format '{{json .Mounts}}'
docker inspect lab-ro-reader --format '{{json .HostConfig.ReadonlyRootfs}}'
docker exec lab-ro-reader cat /proc/self/mountinfo
~~~

**Nhiệm vụ:**

1. Đọc `Source`/`Destination`/`Type`/`RW`/`Propagation`.
2. Tìm đúng mount target trong `mountinfo`.
3. Nếu rootfs RW nhưng bind RO, điều đó có mâu thuẫn không?
4. Lập bảng “observed mount” so với “expected policy”.

**Đáp án định hướng:** Rootfs và bind RO là hai cờ khác nhau; `RW:false` chỉ một mount không ngăn ghi vào các paths khác. Một mountinfo record có thể bị nested mounts che; phải kiểm tra source thực và cả tree.

### Lab C — `--read-only` rootfs với tmpfs

~~~bash
# Linux Docker lab, không gắn host data.
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,nosuid,noexec,size=16m \
  busybox:1.36.1 sh -c '
    if touch /root/should-fail; then echo "FAIL: rootfs writable"; exit 1; fi
    echo "scratch OK" > /tmp/ok
    cat /tmp/ok
  '
~~~

**Câu hỏi:**

1. Tại sao ghi vào `/root` bị từ chối nhưng `/tmp` vẫn ghi được?
2. File `/tmp/ok` có persistence qua container restart không?
3. Nếu app cần `/var/lib/app` persistent RW, bổ sung gì mà không bật cả rootfs RW?
4. Ý nghĩa `nosuid,noexec` và giới hạn của `noexec`?

**Đáp án:** `--read-only` áp rootfs, `/tmp` là tmpfs writable riêng; dữ liệu tmpfs không tồn tại theo container lifecycle sau khi dừng. Với state cần persistence, dùng dedicated named volume/PVC có quyền rõ, không mở toàn filesystem.

### Lab D — So sánh `-v` và `--mount` khi source không tồn tại

**Chỉ phân tích trên giấy trước khi thực hiện, vì có side effect tạo directory.**

~~~bash
# KHÔNG CHẠY TRÊN HOST THẬT.
docker run --rm -v /tmp/missing-demo:/input:ro busybox:1.36.1 ls /input
docker run --rm --mount type=bind,source=/tmp/missing-demo,target=/input,readonly \
  busybox:1.36.1 ls /input
~~~

**Nhiệm vụ:** Dự đoán behavior khi `/tmp/missing-demo` chưa tồn tại, chỉ ra sự khác biệt và vì sao path typo làm operator lầm tưởng dữ liệu đã có. Với kiểm thử thật, dùng tên mới độc lập cho từng lệnh và host sandbox do bạn quản lý.

**Đáp án:** Cú pháp `-v` có thể auto-create missing host directory; `--mount type=bind` theo Docker thường lỗi nếu source không có. Để thực hiện lab an toàn, xác minh existence, file type, owner và use `--mount`.

### Lab E — Thu hẹp scope từ thư mục cha xuống một file

Cho host tree **giả định**:

~~~text
/srv/project/
  exports/approved.csv
  backups/customer-raw.tar
  secret/private-key.pem
~~~

Hai phương án:

~~~text
A: source=/srv/project, target=/data, readonly
B: source=/srv/project/exports/approved.csv,
   target=/app/input/approved.csv, readonly
~~~

**Yêu cầu:**

1. Với A/B, file nào có thể hiện trong container?
2. Vì sao A vẫn nguy hiểm khi `readonly`?
3. Nếu process cần CSV duy nhất, chọn B và bổ sung những controls gì?
4. Nếu host writer thay CSV sau mount, RO có phát hiện tampering không?

**Đáp án:** A mở toàn cây gồm backup/secret (nếu permissions cho phép); B giới hạn chỉ file cần. B vẫn cần file integrity/owner, non-root, network egress control và kiểm tra source resolved path; RO không xác nhận nguồn là bất biến.

### Lab F — Nhận diện Docker socket RO anti-pattern

Một Compose manifest có:

~~~yaml
services:
  helper:
    image: registry.example.invalid/team/helper:demo
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

**Nhiệm vụ:**

1. Giải thích vì sao người cấu hình nghĩ `:ro` an toàn.
2. Trình bày quyền điều khiển có thể phát sinh khi client kết nối socket.
3. Đề xuất tối thiểu hai phương án bỏ socket mount.
4. Viết một policy rule ngăn mọi workload ứng dụng gắn Docker/containerd sockets.
5. Nêu vì sao **không được** chạy thử Docker API tạo privileged container để chứng minh rủi ro.

**Đáp án:** Socket là API endpoint; bind RO không loại bỏ khả năng connect/gửi request. Tách builder service với permissions hẹp, dùng trusted build pipeline/remote build API có authz chi tiết, hoặc bỏ nhu cầu Docker daemon. Chứng minh bằng review source path/policy thay vì khai thác API.

### Lab G — Recursive read-only và nested mounts

~~~text
Host /srv/lab/input/
  data.csv
  external/   <-- một filesystem được mount riêng bên dưới
      archive.tar
~~~

**Câu hỏi:**

1. Mặc định recursive bind có thể expose gì?
2. Vì sao top-level `:ro` trên kernel cũ có thể chưa đủ cho submount?
3. Khi nào cân nhắc `bind-recursive=disabled` hoặc `bind-recursive=readonly`?
4. Kernel compatibility và effective mount tree xác minh thế nào?

**Gợi ý:** Xem `findmnt -R`/mountinfo và Docker docs; không thử gắn external disk thật. `bind-recursive=readonly` phụ thuộc kernel hiện đại; source path không chứa nested mounts là phương án ít bất ngờ hơn khi không cần recursive visibility.

### Lab H — Mount propagation và agent đặc quyền

Ba service:

~~~text
web-api:       chỉ đọc file config; không cần mounts mới.
log-agent:     cần thấy một số host mounts mới được tạo.
node-storage:  có nhiệm vụ quản lý host volumes.
~~~

**Nhiệm vụ:** Chọn `None`/`HostToContainer`/`Bidirectional` phù hợp trong Kubernetes theo use case. Nêu rủi ro nếu `web-api` được cấp `Bidirectional`, quyền và policy nào cần cho node storage agent.

**Đáp án định hướng:** Web API mặc định `None`; log agent có thể cần `HostToContainer` sau review; node storage agent nếu thật sự cần bidirectional phải được cách ly, privileged/host access được duyệt, kiểm toán và chạy trên nodes dành riêng. Mount propagation không tự giải quyết quyền read/write của từng mount.

### Lab I — Kubernetes readOnlyRootFilesystem và volumeMount

Đọc Pod manifest ở Mục 16 và trả lời:

1. Container rootfs có readonly không?
2. `input-config` mount read-only ở container hay ở nguồn ConfigMap?
3. Vì sao app vẫn ghi được `/tmp`?
4. Nếu thêm sidecar mount `scratch` read-only, sidecar có ảnh hưởng khả năng API ghi scratch không?
5. `automountServiceAccountToken: false` giúp giảm loại credentials nào?
6. Nếu app cần ghi state qua PVC, đâu là target cần writable?

**Đáp án:** Rootfs RO cho container reader; ConfigMap projected file và mount chỉ đọc, `/tmp` là writable emptyDir riêng. Per-container mount options có thể khác; service account API token không tự xuất hiện khi không cần, nhưng quyền data volume vẫn phải kiểm soát.

### Lab J — ConfigMap `subPath` và rotation

Một Pod mount `settings.yaml` từ ConfigMap bằng `subPath`. Admin cập nhật ConfigMap trong API nhưng app vẫn đọc giá trị cũ.

**Nhiệm vụ:**

1. Giải thích khác biệt projected volume bình thường và `subPath`.
2. Đề xuất rollout/reload an toàn cho versioned config.
3. Thiết kế integrity check giữa source và mounted file.
4. Vì sao không nên chỉnh trực tiếp file trong Pod để sửa?
5. Kiểm tra kubelet/runtime patch level và security advisories liên quan subPath.

**Đáp án:** ConfigMap/Secret dùng `subPath` không được cập nhật tự động giống projected volume thông thường. Dùng rollout/restart hoặc thiết kế khác được hỗ trợ, kiểm tra app config reload; Pod mount RO và update qua control plane/CI.

### Lab K — PVC RWO, ROX, RWX và per-container `readOnly`

Cho:

~~~text
PVC orders-data: ReadWriteOnce
app container:   /var/lib/orders read-write
report viewer:   /reports read-only
backup job:      read-only on same PVC, if scheduling/driver supports
~~~

**Câu hỏi:**

1. RWO có nghĩa chỉ một Pod được dùng PVC không?
2. Nếu report viewer mount RO, app còn sửa data được không?
3. ROX access mode có tự chứng minh immutable data không?
4. Khi nào RWOP phù hợp hơn RWO?
5. Làm sao bảo đảm backup nhất quán?

**Đáp án:** RWO thường giới hạn một **node** read-write, có thể có nhiều Pods cùng node; RWOP dành cho một Pod theo CSI hỗ trợ. RO consumer không cấm app/host/backend writers; ROX là access capability, không phải immutability proof. Dùng snapshot/database backup method phù hợp và restore test.

### Lab L — SELinux và non-root permission denied

Pod/Container chạy UID 10001, volume source thuộc UID 0 mode `0600`; mount RO. App không đọc được file.

**Nhiệm vụ:**

1. Phân biệt mount read-only với DAC permission.
2. Tại sao sửa `readOnly: false` không giải quyết lỗi đọc?
3. Nếu bật SELinux, còn điều gì cần kiểm tra?
4. Thiết kế provisioning file mode/owner/secret injection an toàn.
5. Vì sao không được `chmod -R 777` hoặc `chcon -R` trên thư mục host nhạy cảm?

**Đáp án:** App bị từ chối đọc vì DAC/ACL/LSM, không nhất thiết vì `ro`. Cấp đúng UID/GID/supplemental group hoặc projected secret mode, qua cơ chế storage hợp lệ; không mở quyền trên source bừa bãi hoặc tắt SELinux.

### Lab M — NFS share và hai writers

Một Pod report viewer gắn NFS export read-only, nhưng ETL job khác mount RW và ghi cùng file. Report viewer thấy giá trị khác sau một lúc.

**Nhiệm vụ:** Giải thích tại sao không vi phạm RO mount của viewer. Đề xuất versioned immutable dataset/snapshot, checksum, export ACL, backup và cache/reload strategy.

**Đáp án:** RO chỉ áp đường ghi của viewer, không khóa source trước actor khác. Khi cần consistency phải dùng snapshot/versioned data hoặc protocol locking/transactional app logic, không dựa cờ RO.

### Lab N — Kiểm toán một Pod có hostPath quá rộng

Đội cung cấp manifest:

~~~yaml
volumes:
  - name: node
    hostPath:
      path: /
      type: Directory
containers:
  - name: metrics
    securityContext:
      privileged: true
    volumeMounts:
      - name: node
        mountPath: /host
        readOnly: true
~~~

**Nhiệm vụ:**

1. Xếp mức rủi ro và mô tả dữ liệu host có thể bị lộ.
2. Vì sao `readOnly: true` không giảm nguy cơ đọc secrets?
3. Chỉ ra vi phạm Pod Security Baseline/Restricted liên quan hostPath và privileged.
4. Đề xuất agent design khác hoặc một mount source hẹp hơn.
5. Lập test policy deny `hostPath: /` và privilegiated workload.

**Đáp án:** Rủi ro cao, cần chặn trong app namespace; nếu node-agent bắt buộc, chạy trong trusted system namespace có policy exception chặt, dedicated node permissions, read-only narrowed paths và audit. Không biến exception thành cluster-wide allowance.

### Lab O — Tabletop data integrity incident

Giả định:

~~~text
08:00 Ứng dụng report service được mount /srv/company:ro.
08:20 Pod/service bị compromise, egress HTTPS tăng mạnh.
08:30 Host backup file checksum khác chuẩn.
08:45 Một batch job khác có quyền RW trên /srv/company.
09:00 Team nghi RO mount bị bypass.
~~~

**Nhiệm vụ nhóm:**

1. Phân biệt data exfiltration do read access với data modification do writer khác.
2. Thu evidence mountinfo, Docker/Kubernetes manifests, host audit, hashes, storage backend access.
3. Đề xuất timeline và hai giả thuyết cạnh tranh.
4. Contain đường đọc/exfiltration và khả năng ghi mà không xóa forensics.
5. Thiết kế source scope mới chỉ mount file cần, RO, non-root, storage writer control và egress policy.
6. Kiểm thử read succeeds/write denies/unauthorized file not visible.
7. Ghi owner, rollback, snapshot restore, secrets rotation và postmortem.

**Đầu ra:** Sơ đồ trust boundaries, bảng affected data, evidence manifest, decision log, bản cấu hình remediated và bằng chứng kiểm thử.

## 29. Những ngộ nhận cần loại bỏ

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Mount `:ro` nghĩa container không thể đọc dữ liệu nhạy cảm.” | RO chỉ chặn ghi qua mount đó, không ngăn đọc/exfiltration. |
| “Chỉ mount RO toàn bộ `/etc` an toàn vì không sửa được host.” | Vẫn có thể đọc certificates/secrets/config files theo quyền. |
| “Gắn một file an toàn tương đương mount cả parent directory RO.” | Parent có thể chứa dữ liệu khác và nested mounts. |
| “`--read-only` làm mọi volume mount tự readonly.” | Rootfs và từng mount có cờ riêng; volume/tmpfs có thể vẫn RW. |
| “`volumeMounts[].readOnly` làm PVC/host source bất biến.” | Actor khác có thể ghi source qua đường RW và reader thấy thay đổi. |
| “`ReadOnlyMany` là cơ chế mã hóa hoặc integrity.” | ROX là access mode/storage capability, không thay mã hóa hay provenance. |
| “RWO nghĩa chỉ duy nhất một Pod được dùng volume.” | RWO liên quan một node, có thể có nhiều Pods cùng node; RWOP khác. |
| “`readOnlyRootFilesystem: true` làm ứng dụng không thể ghi vào `/tmp`.” | `emptyDir` hoặc tmpfs mount RW vẫn ghi được. |
| “Tắt ghi mọi nơi là cách nhanh nhất bảo mật container.” | Workloads có scratch/state nhu cầu thực; cần phân vùng RW hẹp và kiểm thử. |
| “`--mount` và `-v` luôn giống nhau khi source không tồn tại.” | `-v` có thể tạo host dir; bind `--mount` thường lỗi nếu thiếu source. |
| “`EXPOSE`/Dockerfile quyết định mount.” | Mount là runtime config, không tự được giải thích bởi image build metadata. |
| “File mode `0644` chứng minh bind mount có thể ghi.” | Mode bits và mount `ro/rw` là các tầng kiểm tra khác nhau. |
| “`chmod 444` thay thế bind `:ro`.” | DAC/ownership/capabilities và mount-level readonly khác nhau. |
| “UID 0 trong container luôn là root host.” | Userns/rootless mapping có thể khác; phải xét cấu hình thực. |
| “Chạy non-root đủ bảo vệ mọi dữ liệu mount RO.” | Non-root vẫn đọc được dữ liệu được DAC/ACL/LSM cho phép. |
| “Mount RO làm data snapshot ở một thời điểm.” | Host/other writers vẫn có thể thay source, không tự pin version. |
| “Một read-only file bind luôn tự cập nhật khi host atomic replace file.” | Bind mount/inode/symlink semantics phụ thuộc cách replace và runtime. |
| “Không có nested mounts vì mount source chỉ là một directory.” | Directory có thể chứa submounts; phải xem mount tree. |
| “`:ro` trên mọi kernel tự bảo đảm nested mounts cũng RO.” | Recursive RO phụ thuộc kernel/runtime; kernel cũ có thể để submount writable. |
| “`bind-recursive=readonly` chạy giống nhau trên mọi Docker version.” | Cần support của Docker/kernel (Linux >=5.12 cho recursive RO theo docs). |
| “`rshared` chỉ là tăng khả năng quan sát, không có rủi ro.” | Propagation có thể lan mount events tới host/peers trong trust boundary khác. |
| “Mount propagation giống recursive bind.” | Propagation xử lý mount event về sau, recursive bind liên quan nested mounts trong nguồn. |
| “Mount `docker.sock:ro` không thể điều khiển daemon.” | UNIX socket API vẫn có thể nhận request với quyền rất lớn. |
| “Đổi socket mode thành `ro` là giải pháp thay Docker API authorization.” | Phải tách hoặc kiểm soát API authority, tránh mount socket vào app. |
| “Container không privileged nên mount host root `:ro` an toàn.” | Confidentiality của host files vẫn có nguy cơ; mount scope quá rộng. |
| “`hostPath.type: Directory` đảm bảo directory không nhạy cảm.” | Type chỉ xác minh loại object, không áp allowlist/permission. |
| “Kubernetes Baseline cho phép mọi hostPath chỉ đọc.” | HostPath bị cấm trong Pod Security Baseline/Restricted. |
| “Kubernetes `readOnlyRootFilesystem` và Docker `--read-only` là cùng YAML field.” | Cùng mục tiêu nhưng APIs khác; một bên field container securityContext, bên kia CLI flag. |
| “Kubernetes Pod chỉ có một container nên kiểm tra một mount đủ.” | Phải kiểm tra init/sidecars/ephemeral containers, controllers và volumes. |
| “ConfigMap tự là nơi app có thể ghi và cập nhật lại Kubernetes.” | Projected ConfigMap là read-only view; update qua control plane. |
| “Secret Base64 tương đương mã hóa mạnh.” | Base64 là encoding; cần RBAC, encryption/secret manager và rotation. |
| “Secret mount RO không thể bị lấy cắp.” | Process có quyền đọc vẫn có thể copy nội dung hoặc leak qua log/egress. |
| “`subPath` file sẽ tự cập nhật theo Secret/ConfigMap mới.” | SubPath projection không cập nhật như projected volume bình thường. |
| “Tất cả CSI drivers enforce RO/RWX y hệt nhau.” | Khả năng mount/access/mode/propagation phụ thuộc driver/backend/OS. |
| “PVC `Bound` là bằng chứng filesystem được bảo mật.” | Bound chỉ là trạng thái binding, chưa xác minh UID, mount flags hay backend IAM. |
| “Read-only NFS mount chứng minh NFS export chỉ có một writer.” | Server và clients khác có thể có RW quyền. |
| “RO volume backup bảo đảm snapshot nhất quán.” | Database cần backup/snapshot-consistent mechanism. |
| “`noexec` ngăn mọi script thực thi.” | Interpreter ở filesystem khác có thể xử lý nội dung file nếu đọc được. |
| “SELinux `:Z` luôn nên bật khi gặp Permission denied.” | Relabel host source có thể gây hỏng ứng dụng/system; cần kiểm tra path. |
| “`chmod -R 777` là sửa quyền storage nhanh, an toàn.” | Mở dữ liệu cho nhiều identities và phá DAC; không dùng với host paths nhạy cảm. |
| “Chỉ cần nhìn `docker inspect` là biết mount readonly tuyệt đối.” | Cần kiểm tra nested mounts, actual write-deny, other writers và kernel behavior. |
| “Thử `rm -rf` là cách kiểm tra read-only.” | Nguy hiểm và không cần thiết; dùng file disposable và thao tác nhỏ. |
| “Read-only mount giúp tránh mọi supply-chain tampering.” | Host/CI writers có thể thay source, cần integrity/provenance và quyền nguồn. |
| “Gỡ mount RW khỏi một Pod làm mọi Pod khác hết quyền ghi PVC.” | Other containers/Pods có mount path/identity khác. |
| “Pod không cần API token vẫn phải auto-mount ServiceAccount token.” | Có thể đặt `automountServiceAccountToken: false` khi không cần API. |
| “Container chỉ mount đúng một file nên không cần kiểm tra symlink/path type.” | Source object có thể bị resolve/replace ngoài scope nếu nguồn không được bảo vệ. |
| “Nếu app đọc được thì quyền mount chắc đúng.” | Cần negative write test, scope review, owner và identity verification. |

## 30. Checklist triển khai và nghiệm thu

### 30.1. Source path và phạm vi dữ liệu

- [ ] Xác định rõ mục đích của mỗi mount: config, secret, input, scratch, logs, application state hay backup.
- [ ] Chỉ mount **file hoặc directory nhỏ nhất** cần thiết, không mount parent chỉ để tiện.
- [ ] Không mount host root hoặc directories chứa sensitive config/keys/logs không liên quan.
- [ ] Khi dùng Docker bind, source tồn tại, đúng type/owner và daemon nhìn thấy đúng path.
- [ ] Kiểm tra symlinks, hard links, host writer rights và khả năng path substitution.
- [ ] Kiểm kê nested mounts bên dưới source và xác nhận recursive behavior/RO.
- [ ] Registry/image source được ký/scan/provenance; host mount config cũng được security review.
- [ ] Không mount Docker/container runtime/host agent sockets vào untrusted app.
- [ ] Có data classification cho mounted source và quyền đọc tối thiểu theo app.
- [ ] Nếu source có thể thay trong runtime, có version/integrity verification/reload strategy.

### 30.2. Read-only và writable boundaries

- [ ] Stateless application root filesystem được cấu hình readonly khi phù hợp.
- [ ] Config/templates/input files được mount RO và chỉ đúng nguồn cần thiết.
- [ ] Writable paths được phân loại scratch, cache, logs, persistent state và không gom hết vào host parent.
- [ ] Scratch dùng tmpfs/emptyDir có quota/memory review nếu phù hợp.
- [ ] Persistent state dùng dedicated volume/PVC với owner, backup, access/retention rõ.
- [ ] Per-container volumeMounts được review, không giả định RO một container tự áp cho Pod.
- [ ] Docker `--mount`/`:ro`/`--read-only` được hiểu đúng phạm vi, không hoán đổi.
- [ ] PV/PVC access modes được dùng đúng vai trò, không thay actual mount readonly checks.
- [ ] Remote storage export/ACL, encryption at rest/in transit được kiểm chứng khi cần.
- [ ] Không có đường ghi thay thế ngoài ý định qua other containers, host writers hoặc CSI.
- [ ] Bind mount recursion/propagation được giữ hạn chế; không bật `rshared/Bidirectional` nếu không bắt buộc.

### 30.3. Process identity và host protections

- [ ] Container process chạy non-root khi phù hợp, chỉ có capabilities cần thiết.
- [ ] User namespaces/rootless được cân nhắc để giảm host-level privilege; vẫn kiểm tra mapping.
- [ ] File DAC/ACL/UID/GID và parent directory traverse permissions phù hợp.
- [ ] SELinux/AppArmor profiles được giữ hoạt động, không tắt để sửa lỗi mount.
- [ ] Không relabel hệ thống host bằng `:z`/`:Z` hoặc `chcon -R` tùy tiện.
- [ ] Không cấp `CAP_SYS_ADMIN`/`--privileged` chỉ để khắc phục app file permission.
- [ ] Docker socket/daemon credentials, host system paths và cloud/K8s metadata được bảo vệ.
- [ ] Network egress và logging được kiểm soát để giảm exfiltration dữ liệu readable.
- [ ] Linux mount flags như `nosuid,nodev,noexec` được xem xét đúng use case và giới hạn thực tế.

### 30.4. Kubernetes policies và storage

- [ ] Pod `readOnlyRootFilesystem` được review theo container, không chỉ tại Pod level.
- [ ] ConfigMap/Secret projections được mount read-only, chỉ keys cần thiết theo scope.
- [ ] Workload không cần Kubernetes API token thì tắt automount khi phù hợp.
- [ ] User/role có quyền tạo Pod và tham chiếu Secrets/PVC trong namespace đã được quản trị.
- [ ] HostPath bị chặn bởi PSS/admission cho app namespaces; exception chỉ cho node agents có owner.
- [ ] `subPath` được dùng khi cần, với hiểu biết về update semantics và kernel/kubelet security patches.
- [ ] `mountPropagation` chỉ dùng giá trị cần thiết, `Bidirectional` có security review đặc biệt.
- [ ] Các volume mounts trong sidecars/init/ephemeral containers đều được kiểm tra.
- [ ] CSI driver/PV/PVC access, mount options và backend permissions đã được xác thực.
- [ ] Storage quotas, snapshots/backup/restore có owner và đã được kiểm thử.
- [ ] Network policies/secret store IAM được dùng để bảo vệ confidentiality bên ngoài mount flags.

### 30.5. Kiểm thử và vận hành

- [ ] Có allowed-read test với UID/GID/app identity thực.
- [ ] Có denied-write test trên **file disposable**, không sửa dữ liệu production.
- [ ] Kiểm tra Docker/Kubernetes mount metadata và mountinfo trong môi trường được cấp phép.
- [ ] Thử các trường hợp write ngoài scope, nested mounts, symlink/source type và policy version.
- [ ] Phân biệt `EROFS` với `EACCES`/`EPERM`; không vội mở RW khi nguyên nhân là DAC/LSM.
- [ ] Test application startup, reload, logs và shutdown với rootfs readonly.
- [ ] Test data consistency khi source thay bởi writer khác hoặc backend snapshots được cập nhật.
- [ ] Chỉ chia dữ liệu nhạy cảm cho những workloads/identities thực sự cần.
- [ ] Có monitoring cảnh báo RW host binds, hostPath nhạy cảm, Docker socket mounts và privilege escalation.
- [ ] Có evidence source-owner approval và ticket cho exception tạm thời.
- [ ] Thực hiện kiểm toán định kỳ mount configurations và storage IAM drift.
- [ ] Có runbook response khi mount quá rộng, accidental modification hoặc secret exfiltration.
- [ ] Không để cleanup/test scripts có thể xóa nhầm dữ liệu ngoài sandbox.

## 31. Tổng kết

**Mount chỉ đọc và giới hạn phạm vi thư mục được chia sẻ** là hai quyết định bổ trợ, không phải một:

1. **Giới hạn phạm vi nguồn** trả lời “container thấy được những dữ liệu nào?”. Chỉ gắn đúng file/directory và tránh host paths, secrets, sockets không cần thiết.
2. **Quyền RO của mount** trả lời “container có thể ghi qua đường mount này không?”. Nó giảm tampering nhưng vẫn có thể cho phép đọc và exfiltration.
3. **Read-only rootfs** giảm vùng filesystem container có thể thay đổi. Nó không cấm những volume/tmpfs được mount writable cho nhu cầu hợp lệ.
4. **Nguồn vẫn có owner và writers khác.** RO không đồng nghĩa data immutable; cần quyền host/storage, snapshot, signature/checksum, audit và backend controls.
5. **Nested mounts, propagation và path resolution** có thể mở rộng bề mặt dữ liệu ngoài dự kiến. Kiểm tra mount tree, tránh untrusted symlinks và không bật privileged/Bidirectional nếu không cần.
6. **Trong Kubernetes**, `readOnlyRootFilesystem`, `volumeMounts.readOnly`, PV/PVC access modes và `hostPath` có semantics riêng; không dùng một cờ thay các lớp còn lại.
7. **Secrets và sockets là ngoại lệ nguy hiểm:** RO Secret vẫn có thể bị đọc trộm; RO Docker socket vẫn có thể cho API authority. Cần cách ly identity và đường điều khiển.
8. **Xác minh bằng chứng:** Bên cạnh manifest/inspect, kiểm thử app đọc được đúng file, ghi bị từ chối, không thấy ngoài scope; so source integrity và quan sát runtime.

Trong **DEVSECOPS_CONTAINER_SECURITY**, bài học thực tế là: **không chỉ hỏi “Mount này có `:ro` chưa?” mà phải hỏi “Tại sao workload được nhìn thấy nguồn đó, có data nào ngoài nhu cầu không, đường ghi khác còn tồn tại không và ta đã chứng minh cấu hình đang thực thi đúng trên runtime hay chưa?”**

## Tài liệu tham khảo chính thức

1. [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): cú pháp `--mount`/`-v`, read-only, bind recursion, propagation, SELinux.
2. [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/): named volumes, lifecycle và read-only mounts.
3. [Docker — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): ephemeral memory-backed storage và hạn chế.
4. [Docker — Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--read-only`, `--tmpfs`, `--mount`, Linux capabilities và các runtime flags.
5. [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): user namespace/daemon privileges và ảnh hưởng đến storage.
6. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): `emptyDir`, `hostPath`, ConfigMap/Secret volumes, subPath và propagation.
7. [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, access modes, lifecycle, reclaim.
8. [Kubernetes — Ephemeral Volumes](https://kubernetes.io/docs/concepts/storage/ephemeral-volumes/): emptyDir/CSI ephemeral and lifecycle.
9. [Kubernetes — Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `readOnlyRootFilesystem`, fsGroup, SELinux.
10. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted requirements cho hostPath, privileged và workloads.
11. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce Pod Security Standards theo namespace.
12. [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/): projected configuration files, volume semantics.
13. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret API/volumes, RBAC và bảo vệ nội dung.
14. [Kubernetes — Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/): tổng hợp nhiều nguồn volume vào Pod.
15. [Secrets Store CSI Driver](https://secrets-store-csi-driver.sigs.k8s.io/): external secret stores, mount/rotation theo provider.
16. [CNI — Container Network Interface](https://github.com/containernetworking/cni): plugin network context cần cân nhắc với volumes/namespace security.
17. [Linux — mount_namespaces(7)](https://man7.org/linux/man-pages/man7/mount_namespaces.7.html): mount namespaces và propagation.
18. [Linux — mount(8)](https://man7.org/linux/man-pages/man8/mount.8.html): bind, recursive mount, readonly, options.
19. [Linux — path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html): path traversal, symlinks và resolution semantics.
20. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): thực hành giảm đặc quyền container và bảo vệ host/image/runtime.

> **Giới hạn áp dụng:** Các flags `bind-recursive`, SELinux relabel, mount propagation, Docker Desktop/rootless, Kubernetes `hostPath`/`subPath`, PVC/CSI permissions và storage backend có thể khác theo phiên bản kernel/runtime/driver và cấu hình tổ chức. Ví dụ đường dẫn, image tags/digests, ConfigMap/Secret names và policies đều là dữ liệu học tập. Trước khi vận hành production, phải xác minh tool/runtime docs, làm inventory dữ liệu nguồn, bảo vệ host/namespace rights, kiểm thử trên sandbox và có rollback plan. **Không tạo bind mount rộng, chạy privileged container, relabel/đổi permission trên host sensitive paths hoặc gỡ/xóa volume production chỉ để hoàn thành lab.**
