# Chạy ứng dụng bằng rootless và đánh giá giới hạn

> **Bối cảnh mô-đun:** Bài học thuộc chương **Thực hành tổng hợp** của **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun xây dựng bảo mật container xuyên suốt build, phân phối và vận hành workload: thiết kế image, quét CVE, SBOM, registry, giới hạn đặc quyền Linux, secrets, Kubernetes Pod policies, runtime monitoring và incident response. Bài này tích hợp các lớp đó vào một mục tiêu thực hành: **chạy một ứng dụng bằng rootless, đo xem nó thực sự giảm quyền nào, xác định giới hạn tương thích/vận hành và quyết định khi nào cần thêm một ranh giới cách ly khác**.

**Luận điểm cốt lõi:** “Rootless” là thuộc tính về quyền của runtime/daemon và cách ánh xạ user namespace; “ứng dụng chạy non-root” là thuộc tính về UID/GID của process trong container; “Kubernetes Pod có `runAsNonRoot: true`” là chính sách process identity ở workload. Ba điều này liên quan nhưng **không đồng nghĩa**. Chỉ ghi “container chạy rootless” sau khi xác minh đúng runtime mode, user namespace, host privileges, mounts, capabilities, network, cgroups và hành vi thực tế.

> **An toàn thực hành:** Dùng Docker/Podman/Kubernetes sandbox được cấp quyền, image đã duyệt và pin digest, dữ liệu giả, port loopback/port cao. Không cài hoặc chuyển runtime trên host production; không cấp privileged, hostPath, runtime socket, hostPID/hostNetwork hoặc cluster-admin để vượt lỗi rootless. Không chạy container escape, exploit kernel, đọc host secrets, tạo egress public hay sửa `/etc/subuid`, `/etc/subgid`, sysctl, cgroup delegation hoặc daemon service nếu chưa có owner phê duyệt. Các lệnh MUTATING trong bài chỉ dành cho lab; nếu thiếu môi trường/quyền, làm tabletop và ghi `NOT TESTED`.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích khác nhau giữa **rootless container runtime**, **rootless daemon**, **non-root container process**, **user namespace remapping** và **Kubernetes `runAsNonRoot`**.
2. Mô tả UID/GID mapping, subordinate ID ranges (`/etc/subuid`, `/etc/subgid`), `newuidmap`/`newgidmap` và vì sao UID 0 bên trong container không nhất thiết là host root.
3. Chuẩn bị image chạy với UID/GID cố định, filesystem không cần ghi ngoài volume được cấp, port cao và dependency đã pin.
4. Chạy ứng dụng bằng Docker rootless hoặc Podman rootless trên host sandbox, xác minh daemon/runtime mode và process identity.
5. Đo giới hạn rootless về cgroups, systemd delegation, storage/overlayfs, bind mounts, file ownership, network, low ports, devices, GPU và host integration.
6. Thiết lập security context Kubernetes non-root, seccomp, drop capabilities, read-only root filesystem, volume permissions, ServiceAccount và NetworkPolicy.
7. Phân biệt Kubernetes non-root Pod với node container runtime rootless; kiểm tra node/runtime inventory thay vì suy từ Pod spec.
8. Tích hợp SBOM, vulnerability scan, signature/provenance và digest pinning trước khi chạy.
9. Thực hiện positive/negative tests về UID, file write, port binding, resource limits, network reachability và admission policy.
10. Đánh giá rootless có giảm blast radius tới mức phù hợp hay cần sandbox/VM/dedicated node.
11. Thu thập bằng chứng có thể tái hiện: versions, digest, mappings, Pod/node, exit codes, events và kết quả test.
12. Lập scorecard, ghi known limitations, compensating controls và quyết định `PASS`, `CONDITIONAL`, `FAIL` hoặc `INCONCLUSIVE`.

## 2. Tình huống tích hợp: một API nhỏ chạy ở đâu và bằng quyền gì?

Nhóm phát triển có một API nội bộ nhận yêu cầu và ghi trạng thái vào thư mục dữ liệu. Bản chạy thử hiện tại:

- Dùng image do team build nhưng `USER` mặc định là root.
- Được khởi chạy bằng Docker daemon rootful trên máy phát triển.
- Bind-mount thư mục host vào `/data`; file sinh ra thuộc UID/GID không rõ.
- Mở port 80 trên host và container.
- Có quyền `NET_ADMIN` “để debug”, dù ứng dụng không cần.
- Ghi log vào file bên trong root filesystem.
- Kubernetes Deployment chưa đặt `runAsNonRoot`, `readOnlyRootFilesystem` hoặc giới hạn ServiceAccount.

Mục tiêu là chuyển sang image non-root, thử chạy bằng Docker/Podman rootless ở sandbox, rồi triển khai Kubernetes Pod với least privilege. Nhóm cần biết:

1. **Quyền nào được loại bỏ?** Runtime daemon không chạy với host root trong rootless mode; process trong container không có UID 0 hoặc capabilities không cần thiết.
2. **Điều gì vẫn còn?** Workload vẫn chia sẻ kernel với host nếu dùng process isolation thông thường; application bug, dependency CVE, network/API authorization và data exposure vẫn tồn tại.
3. **Điều gì có thể không chạy?** Port thấp, bind mounts, cgroups, storage driver, device/GPU, host integration hoặc một số networking behaviors.
4. **Khi nào rootless không đủ?** Untrusted multi-tenant code, yêu cầu kernel boundary mạnh, device passthrough hoặc compliance cần isolation khác.

Kết quả không phải “mọi container đều rootless bằng mọi giá”. Kết quả là **một quyết định kiến trúc có evidence**: workload nào chạy được rootless, giới hạn nào được chấp nhận, phần nào cần sửa, và khi nào phải dùng sandbox/VM/dedicated node.

## 3. Từ vựng cần phân biệt chính xác

| Khái niệm | Ý nghĩa | Điều không thể suy ra |
|---|---|---|
| **Rootless runtime** | Runtime/daemon do user thường khởi chạy và vận hành trong user namespace; không cần host-root daemon cho lifecycle thông thường | Không có kernel attack surface hoặc mọi workload đều tương thích |
| **Rootless Docker** | Docker daemon chạy trong user context của người dùng, thường qua RootlessKit/user namespaces | Chỉ `USER 10001` trong Dockerfile chưa tạo rootless daemon |
| **Rootless Podman** | Podman chạy không cần daemon rootful; user namespace tạo mapping cho container | Podman rootless không có mọi tính năng/network/device của rootful |
| **Non-root process** | Process trong container chạy UID khác 0 theo container view | Runtime daemon/host không thể là root |
| **User namespace** | Ánh xạ UID/GID bên trong namespace sang UID/GID bên ngoài | Container không thể bị ảnh hưởng bởi kernel vulnerability |
| **`userns-remap`** | Rootful Docker daemon dùng user namespace để remap container IDs | Tương đương Docker rootless daemon |
| **Kubernetes `runAsNonRoot`** | Kubelet/runtime kiểm tra process identity không chạy UID 0 theo Pod/container config | Node kubelet/containerd/CRI-O đang rootless |
| **Rootless Kubernetes** | Một kiến trúc chạy control-plane/node components trong user namespace hoặc môi trường rootless chuyên biệt | Chỉ vì Pod non-root mà cả cluster rootless |
| **Sandbox/VM runtime** | Thêm boundary qua user-space kernel hoặc VM tùy implementation | Tự động loại bỏ mọi rủi ro cấu hình, hypervisor hoặc guest kernel |

### 3.1. Bốn cấu hình có thể gặp

| Host runtime | Container process | Nhận xét |
|---|---|---|
| Rootful Docker | UID 0 | Quyền host-root daemon và process root trong namespace; cần hardening nhiều lớp |
| Rootful Docker + `USER 10001:10001` | UID 10001 | Process non-root, nhưng daemon Docker vẫn có quyền cao trên host |
| Rootful Docker + `userns-remap` | UID 0 trong user namespace | UID container root được map sang subordinate host UID; daemon vẫn rootful |
| Rootless Docker/Podman | UID 10001 hoặc UID 0 trong user namespace | Daemon/runtime do user thường chạy; giảm host-root dependency nhưng có giới hạn riêng |

**Ví dụ quan trọng:** Dockerfile có `USER 10001:10001` là một cải thiện tốt, nhưng nếu host đang chạy `/usr/bin/dockerd` rootful thì không được ghi báo cáo “Docker daemon rootless”. Phải kiểm tra cả daemon mode lẫn process UID.

## 4. Rootless giảm quyền nào và không giải quyết điều gì?

### 4.1. Đường giảm quyền

~~~text
Rootful model (simplified):
  user -> privileged Docker daemon -> container setup / host resources
          |
          +-- daemon API compromise can expose host-level control

Rootless model (simplified):
  unprivileged user
       |
       v
  rootless daemon/runtime in user namespace
       |
       v
  container process and mapped IDs
       |
       +-- host resources limited by invoking user's permissions
~~~

Rootless có thể giảm hậu quả khi daemon/runtime hoặc container setup bị khai thác vì tiến trình quản lý container không có toàn bộ host-root privileges. Nhưng rootless vẫn cần kernel features, user namespaces, subordinate IDs và các thành phần host được cấu hình đúng. Ranh giới này không tương đương VM.

### 4.2. Ma trận bảo vệ

| Mối đe dọa | Rootless giúp gì? | Kiểm soát bổ sung |
|---|---|---|
| Container process chạy UID 0 | Mapping có thể khiến UID 0 bên trong không là host root | `USER`, `runAsNonRoot`, drop capabilities, seccomp |
| Runtime daemon bị compromise | Giới hạn quyền host của daemon tới user sở hữu | Patch daemon/kernel, socket protection, account isolation |
| App ghi file host qua bind mount | Chỉ được quyền mà host user/mapped UID có | Volume scope, ownership, read-only mounts, MAC |
| Host kernel exploit | Không loại bỏ shared-kernel risk | Kernel patching, sandbox/VM, dedicated nodes |
| App authz bypass/SQL injection | Không tự xử lý | Secure coding, identity, DB authorization, WAF |
| Secret bị log/exfiltrate | Không tự xử lý | Secret management, egress controls, log redaction |
| Malicious image | Không tự xác minh source | SBOM, scan, signature/provenance, admission |
| Network lateral movement | Có thể có network constraints theo mode | NetworkPolicy/CNI, segmentation, egress allowlists |
| CPU/memory exhaustion | Có thể hỗ trợ cgroup limits nếu host setup hỗ trợ | Requests/limits, quotas, monitoring, admission |
| Privileged device/GPU access | Một số device features bị giới hạn hoặc phức tạp | Device plugin, dedicated node, explicit approval |

### 4.3. Shared kernel vẫn là một ranh giới quan trọng

Container process thông thường chạy trong namespaces/cgroups nhưng sử dụng **host kernel**. User namespace thay đổi credential mapping; nó không cung cấp kernel riêng. Nếu threat model bao gồm thực thi code không tin cậy từ nhiều tenants, cần cân nhắc gVisor, Kata Containers, microVM, VM hoặc dedicated nodes tùy compatibility, workload và mức cách ly yêu cầu.

### 4.4. Rootless không đồng nghĩa rootless application security

Ứng dụng chạy UID 10001 vẫn có thể:

- Có lỗ hổng RCE và thực thi code dưới quyền UID 10001.
- Đọc tất cả file/secret được mount mà UID đó có quyền.
- Gửi dữ liệu qua egress được cho phép.
- Gây cạn tài nguyên nếu thiếu quota/limits.
- Ghi đè dữ liệu volume nếu ownership/mount scope quá rộng.

Vì vậy đánh giá phải gồm **identity + file permissions + network + resource + artifact trust + runtime boundary**.

## 5. Linux user namespaces và UID/GID mapping

### 5.1. Ý tưởng mapping

User namespace tạo một view UID/GID riêng. Một UID bên trong container có thể map tới UID khác ở host. Ví dụ minh họa:

~~~text
Inside namespace       Host user namespace
----------------       -------------------
UID 0                  UID 231072
UID 1                  UID 231073
UID 10001              UID 241073
...

GID mapping follows its own configured range.
~~~

Các con số chỉ là ví dụ. Mapping thực tế phụ thuộc `/etc/subuid`, `/etc/subgid`, `newuidmap`, `newgidmap`, runtime config và cách user namespace được tạo. Không đoán host UID từ container UID.

### 5.2. Subordinate UID/GID ranges

- `/etc/subuid` và `/etc/subgid` thường cấp dải subordinate IDs cho user thường để tạo mapping.
- `newuidmap`/`newgidmap` (nếu hệ thống dùng) xác thực và cài mapping được cấp.
- Dải UID/GID phải không chồng lấn sai với users khác; số lượng mapping ảnh hưởng tới khả năng xử lý image/filesystem.
- Một số hệ thống dùng rootless user namespace khác nhau; Podman, Docker Rootless và distro có thể khác chi tiết.

Không tự sửa các file này trên máy dùng chung. Việc cấp subordinate IDs là thay đổi host identity boundary, cần admin/platform owner.

### 5.3. Xác minh mapping từ bên trong container

Trên container lab có shell và quyền truy cập `/proc`:

~~~bash
# READ-ONLY: chạy bên trong container lab.
id
cat /proc/self/uid_map
cat /proc/self/gid_map
grep -E '^(Uid|Gid|CapEff|NoNewPrivs):' /proc/self/status
~~~

`uid_map`/`gid_map` hiển thị quan hệ mapping của namespace hiện tại. Các dòng `Uid`/`Gid` trong `/proc/self/status` có nhiều trường (real/effective/saved/filesystem IDs); đọc đúng cột thay vì chỉ nhìn UID đầu tiên. `CapEff` là bitmap capabilities hiệu lực, không phải danh sách tên trực quan.

### 5.4. Kiểm tra rootless Podman mapping

Nếu Podman đã cài và user có quyền:

~~~bash
# READ-ONLY: host sandbox.
podman info --format '{{.Host.Security.Rootless}}'
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map
~~~

Field/template phụ thuộc phiên bản Podman. Nếu format không được hỗ trợ, dùng `podman info --format json` và xem trường rootless tương ứng trong output đã redacted. `podman unshare` tạo/nhập user namespace theo cấu hình của user; không sửa mapping.

### 5.5. Kiểm tra Docker rootless mode

~~~bash
# READ-ONLY: kiểm Docker client đang trỏ tới daemon nào.
docker context ls
docker info --format '{{json .SecurityOptions}}'
docker info --format '{{.DockerRootDir}}'
~~~

Rootless Docker thường báo security option liên quan `name=rootless`; kết quả thực tế phụ thuộc phiên bản. Context có thể trỏ tới rootless socket của user hoặc daemon khác. Phải xác minh **endpoint/context** trước khi kết luận. Một daemon rootful khác vẫn có thể tồn tại trên cùng host.

## 6. Chuẩn bị host cho rootless runtime: yêu cầu và giới hạn

### 6.1. Các điều kiện phổ biến

| Thành phần | Điều kiện cần kiểm |
|---|---|
| User namespace | Kernel/distro cho phép unprivileged user namespaces theo policy |
| Subordinate IDs | Dải `/etc/subuid`, `/etc/subgid` phù hợp và không xung đột |
| Mapping helpers | `newuidmap`, `newgidmap` nếu runtime/distro cần |
| Cgroups | Thường cần cgroup v2 và systemd/delegation phù hợp để quản lý resource |
| Storage | OverlayFS rootless support hoặc `fuse-overlayfs` tùy kernel/filesystem |
| Networking | RootlessKit, slirp4netns hoặc pasta tùy runtime/version |
| systemd user session | User services, linger/session lifetime theo chính sách host |
| Filesystem | User có quyền ghi storage root và volumes được cấp |
| Runtime version | Release còn support, đã vá CVE và tương thích kernel |

### 6.2. Cgroup v1/v2 và resource controls

Rootless runtime có thể không quản lý cgroups đầy đủ nếu host thiếu cgroup v2, systemd delegation hoặc quyền điều khiển subtree cần thiết. Khi đó:

- `--memory`, `--cpus`, PID limits hoặc metrics có thể không hoạt động như kỳ vọng.
- Container vẫn chạy nhưng resource isolation không đạt tiêu chí.
- Rootless runtime có thể báo warning hoặc fallback behavior tùy version.

**Không ghi PASS resource control chỉ vì lệnh `docker run --memory ...` thành công.** Phải xác minh effective cgroup limits/metrics trong sandbox và behavior khi vượt ngưỡng có kiểm soát.

### 6.3. Storage và overlay filesystem

Rootless storage có thể dùng OverlayFS nếu kernel/filesystem hỗ trợ; trong một số cấu hình cần `fuse-overlayfs`. Storage root nằm trong user-owned directory; quota và inode limits có thể khác rootful runtime. Kiểm:

- Storage driver/graph root và filesystem type.
- Disk quota, inode exhaustion và cleanup/retention.
- Copy-up behavior, ownership mapping và performance.
- Read-only root filesystem với volumes/tmpfs có đúng semantics không.
- Backup/restore image cache có thể phục hồi trong user context không.

Không dùng `chmod -R 777` để xử lý permission mismatch. Xác định UID/GID mapping và cấp quyền hẹp đúng volume.

### 6.4. Networking và port mapping

Rootless networking thường dùng user-space networking/helper và có thể có khác biệt:

- Throughput/latency/CPU overhead so với bridge networking rootful.
- ICMP/ping, UDP, multicast, MTU, DNS, hairpin/NAT behavior.
- Host networking semantics và port publishing.
- Port host thấp hơn 1024 có thể cần privileged helper/sysctl/capability đặc thù; rootless user thường không bind trực tiếp được.
- Source IP/NAT và observability có thể khác, ảnh hưởng firewall/rate limiting/audit.

Ứng dụng nên listen trên port cao (ví dụ 8080) trong container, publish ra loopback port cao (ví dụ 18080) trong lab, không thêm `CAP_NET_BIND_SERVICE` hoặc mở sysctl để tránh thiết kế port thấp.

### 6.5. Devices, GPU và host integration

Các chức năng như GPU, USB/device passthrough, block devices, FUSE mounts, low-level networking, kernel modules, host PID/IPC và runtime socket thường cần quyền/driver/host setup đặc biệt. Rootless có thể không hỗ trợ hoặc chỉ hỗ trợ một số trường hợp. Nếu workload bắt buộc dùng chúng:

1. Liệt kê device/API chính xác.
2. Xác minh runtime/driver/host versions được vendor support.
3. Thử trong dedicated sandbox node.
4. Đánh giá quyền host cần cấp và blast radius.
5. Nếu không đáp ứng least privilege, chọn kiến trúc khác hoặc exception được phê duyệt.

Không biến rootless thành rootful chỉ để giữ một tính năng không cần thiết.

## 7. Thiết kế image để chạy non-root và rootless-friendly

### 7.1. Tiêu chí image

Một image phù hợp rootless thường:

- Khai báo user/group cố định và không yêu cầu UID 0 lúc runtime.
- Chỉ ghi vào thư mục/volume được cấp; không ghi cache, log, PID hoặc upload vào root filesystem.
- Lắng nghe port cao, không cần `NET_ADMIN`, `SYS_ADMIN` hoặc `NET_BIND_SERVICE`.
- Không yêu cầu Docker socket, host path hay host namespace.
- Có base image được duy trì, digest được pin, SBOM và scan được kiểm tra.
- Không nhúng credential vào `ARG`, `ENV`, image layer hoặc command line.
- Hỗ trợ signal/termination đúng, log ra stdout/stderr và health endpoint phù hợp.

### 7.2. Ứng dụng mẫu dùng dữ liệu giả

Ví dụ `app.py` tạo API nhỏ, chỉ ghi một chuỗi marker không bí mật vào `/data`. Ứng dụng không đọc environment credentials, không mở outbound connection và không cho client chọn đường dẫn file.

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os

DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok\n")
            return

        if self.path == "/write":
            DATA_DIR.mkdir(mode=0o750, parents=True, exist_ok=True)
            marker = DATA_DIR / "rootless-lab.txt"
            marker.write_text("ROOTLESS_LAB_ONLY\n", encoding="utf-8")
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"lab marker written\n")
            return

        self.send_response(404)
        self.end_headers()

    def log_message(self, fmt, *args):
        # Lab sample: avoid logging arbitrary request data.
        print("http-access", self.command, self.path)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    server.serve_forever()
~~~

Trong ứng dụng thực tế, cần thêm authentication, authorization, request validation, rate limits, graceful shutdown và logging policy. Endpoint `/write` chỉ là lab trigger; không đưa nguyên mẫu không xác thực này lên Internet.

### 7.3. Dockerfile minh họa

~~~dockerfile
# Thay placeholder bằng base image digest đã được tổ chức phê duyệt.
FROM python:3.12-slim@sha256:REPLACE_WITH_APPROVED_BASE_DIGEST

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/data

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

# Process identity được cố định; runtime cũng sẽ kiểm tra user này.
USER 10001:10001

EXPOSE 8080
ENTRYPOINT ["python", "/app/app.py"]
~~~

`WORKDIR` được tạo trong lúc build; thư mục mặc định có thể do root sở hữu nhưng có quyền đọc cho user 10001. Ứng dụng chỉ cần đọc `/app/app.py` và ghi vào `/data` được mount lúc chạy. Không cần `chown -R` toàn bộ filesystem hoặc chạy root lúc startup.

### 7.4. Build trong sandbox

~~~bash
# MUTATING — tạo image local trong Docker/Podman sandbox đã được duyệt.
docker build --pull -t local/rootless-api:lab .

# READ-ONLY — xem metadata và default user.
docker image inspect local/rootless-api:lab \
  --format '{{.Config.User}} {{.Os}}/{{.Architecture}}'
~~~

Nếu dùng Podman, thay lệnh build theo CLI/version được cài. Tag `lab` chỉ là nhãn local; phát hành thật cần digest bất biến, provenance và policy ký riêng. Base image placeholder phải được thay bằng digest thật đã kiểm duyệt trước khi build.

### 7.5. Kiểm tra image trước khi chạy

~~~bash
# Các lệnh đọc/scan cần image và scanner đã được duyệt.
syft local/rootless-api:lab -o cyclonedx-json
grype local/rootless-api:lab
docker image inspect local/rootless-api:lab \
  --format '{{.Id}} {{json .RepoDigests}}'
~~~

SBOM/scan là snapshot theo tool version và vulnerability DB timestamp. Ghi rõ package coverage, OS distro, exclusions và false-positive triage. Không coi “0 CVE” là bảo đảm không có lỗi.

### 7.6. Ký và xác minh artifact

Trong registry sandbox, sau khi đẩy artifact theo release process đã phê duyệt:

~~~bash
# MUTATING: ký đúng digest trong registry thử nghiệm bằng key/identity được duyệt.
cosign sign --key /path/to/lab-signing.key \
  registry.example.invalid/lab/rootless-api@sha256:REPLACE_WITH_PUSHED_DIGEST

# READ-ONLY: xác minh với trust root lấy qua kênh độc lập.
cosign verify --key /path/to/lab-verification.pub \
  registry.example.invalid/lab/rootless-api@sha256:REPLACE_WITH_PUSHED_DIGEST
~~~

Không dùng key production trong lab. Key file ở ví dụ chỉ là placeholder; bảo vệ signing identity, rotation/revocation và build provenance là phần của supply-chain process. Nếu tổ chức dùng keyless signing, xác minh certificate issuer/identity và transparency evidence theo policy.

## 8. Chạy ứng dụng bằng Docker rootless

### 8.1. Xác nhận đúng daemon/context

Trước khi tạo container, xác minh Docker client đang kết nối tới **rootless daemon** của user test:

~~~bash
# READ-ONLY:
docker context ls
docker info --format '{{json .SecurityOptions}}'
docker info --format '{{.DockerRootDir}}'
~~~

Kết quả cần cho thấy rootless security option/endpoint theo tài liệu phiên bản đang dùng. Nếu client trỏ tới rootful socket, dừng lab và hỏi platform owner; không tự chuyển daemon hoặc sửa service trên host dùng chung.

### 8.2. Khởi chạy non-root app với rootless daemon

~~~bash
# MUTATING — chỉ trên Docker rootless sandbox, image đã được duyệt.
docker run --rm -d \
  --name rootless-api-lab \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --tmpfs /data:rw,noexec,nosuid,size=16m,mode=0770,uid=10001,gid=10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.50 \
  -p 127.0.0.1:18080:8080 \
  local/rootless-api:lab
~~~

`--tmpfs` mount options và cgroup flags có thể khác theo Docker/runtime/kernel; nếu rootless daemon báo không hỗ trợ hoặc không áp dụng giới hạn, ghi limitation và dừng ở cấu hình an toàn. Không bỏ `--read-only`, không thêm capability hoặc chuyển sang rootful để ép test PASS. Port host 18080 chỉ bind loopback, không phơi ra mạng ngoài.

### 8.3. Kiểm tra hành vi

~~~bash
# READ-ONLY/TEST: chỉ gọi loopback host.
curl --fail http://127.0.0.1:18080/healthz
curl --fail http://127.0.0.1:18080/write

# READ-ONLY: inspect trạng thái container.
docker inspect rootless-api-lab \
  --format '{{.State.Status}} {{.Config.User}} {{.HostConfig.Privileged}} {{.HostConfig.ReadonlyRootfs}}'
docker logs rootless-api-lab
~~~

Expected: health endpoint trả `ok`, write endpoint tạo marker trong tmpfs `/data`, root filesystem vẫn read-only, `Privileged=false`, process user là 10001. `docker inspect .Config.User` cho biết user cấu hình, không tự chứng minh host daemon rootless; phải kết hợp với `docker info` và UID mapping.

### 8.4. Xác minh process UID/GID và mapping

Image mẫu có Python và shell có thể hỗ trợ:

~~~bash
# READ-ONLY: chạy process quan sát bên trong container.
docker exec rootless-api-lab id
docker exec rootless-api-lab cat /proc/self/uid_map
docker exec rootless-api-lab cat /proc/self/gid_map
docker exec rootless-api-lab grep -E '^(Uid|Gid|CapEff|NoNewPrivs):' /proc/self/status
~~~

Nếu image tối giản không có `id`/`cat`/`grep`, dùng một debug image đã duyệt trong **cùng sandbox** hoặc instrumentation của ứng dụng; không cài package vào production container. Mapping cần được diễn giải với user namespace của daemon/host.

### 8.5. Dừng đúng container lab

~~~bash
# MUTATING/CLEANUP — chỉ container tên đã tạo ở lab.
docker stop rootless-api-lab
~~~

`--rm` xóa container sau stop. Không chạy `docker system prune`, không xóa volumes/images khác và không dừng daemon. Ghi evidence đã redacted trước cleanup.

## 9. Chạy cùng ứng dụng bằng Podman rootless

### 9.1. Xác nhận rootless mode

~~~bash
# READ-ONLY:
podman info --format '{{.Host.Security.Rootless}}'
podman info --format '{{.Store.GraphDriverName}}'
podman info --format '{{.Store.GraphRoot}}'
~~~

Nếu template khác theo version, dùng JSON output đã redacted. Podman thường hoạt động daemonless và rootless theo user context; không mặc định mọi Podman command đều rootless nếu user chủ động gọi `sudo podman`.

### 9.2. Chạy image bằng user thường

~~~bash
# MUTATING — chỉ trên host sandbox với Podman rootless đã được kiểm tra.
podman run --rm -d \
  --name rootless-api-lab \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --tmpfs /data:rw,noexec,nosuid,size=16m,mode=0770,uid=10001,gid=10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.50 \
  -p 127.0.0.1:18080:8080 \
  local/rootless-api:lab
~~~

Podman CLI flags/storage/network support tùy version và host. Nếu `--memory`/`--cpus` không được enforce, không ghi PASS resource isolation. Nếu port publish không bind được loopback, kiểm rootless network backend/host policy; không chuyển sang `--network host` hoặc bind public.

### 9.3. Kiểm tra và dọn dẹp

~~~bash
# READ-ONLY:
podman inspect rootless-api-lab
podman logs rootless-api-lab
podman exec rootless-api-lab id
podman unshare cat /proc/self/uid_map

# MUTATING/CLEANUP:
podman stop rootless-api-lab
~~~

So sánh behavior với Docker rootless: UID, mount ownership, cgroup support, network latency, port mapping, logs, image store và metadata. Không kết luận một runtime “an toàn hơn” chỉ vì command chạy được.

## 10. Volume ownership và bind-mount: nơi rootless hay vướng nhất

### 10.1. Vì sao file owner khác nhau?

Process UID 10001 bên trong container có thể map sang subordinate host UID. Khi mount một thư mục host do user hiện tại sở hữu, container user 10001 không nhất thiết có quyền ghi. Với Podman rootless, `podman unshare` cho phép user quan sát/chuyển ownership trong user namespace đã cấp; với Docker rootless, cần hiểu mapping và quyền host. Chi tiết khác nhau theo runtime, filesystem và mount mode.

### 10.2. Bài kiểm tra chỉ đọc

~~~bash
# HOST SANDBOX — READ-ONLY:
id
stat -c '%u:%g %a %n' ./rootless-lab-data

# Podman rootless — READ-ONLY mapping context:
podman unshare id
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map
~~~

Nếu thư mục chưa tồn tại, tạo trong thư mục lab đã được cấp trước khi thử; không sử dụng `/var`, `/etc`, home của người khác hoặc thư mục production.

### 10.3. Nguyên tắc xử lý permission

- Xác định container UID/GID và host mapped UID/GID.
- Chỉ cấp ownership/ACL cho thư mục dữ liệu của bài lab.
- Ưu tiên volume được provision sẵn với UID/GID tương thích hoặc Kubernetes `fsGroup`/CSI policy đã được xác minh.
- Dùng read-only bind mount cho dữ liệu chỉ đọc.
- Không dùng `chmod 777`, không chạy root trong container chỉ để ghi volume.
- Không dùng `:U` hoặc thao tác recursive chown trên thư mục không thuộc lab; một số runtime có thể thay ownership của toàn bộ source directory.

### 10.4. Khi volume vẫn không ghi được

Kiểm tra lần lượt:

1. Host directory owner/mode/ACL và SELinux/AppArmor labels.
2. User namespace mapping và supplementary groups.
3. Mount read-only hay read-write, filesystem có hỗ trợ semantics không.
4. Pod `fsGroup`, `fsGroupChangePolicy`, CSI driver và volume access mode.
5. Rootless storage driver, network filesystem và kernel support.

Nếu vẫn thất bại, ghi **compatibility gap**; không mở toàn bộ quyền host hoặc đổi security context thành privileged.

## 11. Kubernetes: non-root Pod không đồng nghĩa rootless node runtime

### 11.1. Mô hình triển khai

Trong cluster Kubernetes thông thường, kubelet và CRI runtime trên worker node thường chạy với quyền host cao để quản lý containers. Một Pod có `runAsNonRoot: true`, `runAsUser: 10001` vẫn chỉ chứng minh process trong Pod chạy non-root theo cấu hình. Muốn khẳng định node runtime rootless phải có evidence riêng về runtime daemon, user namespace, node config và support model.

### 11.2. Pod manifest hardening

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: rootless-api
  namespace: rootless-lab
  labels:
    app: rootless-api
    purpose: rootless-validation
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 20
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/lab/rootless-api@sha256:REPLACE_WITH_APPROVED_DIGEST
      imagePullPolicy: IfNotPresent
      ports:
        - name: http
          containerPort: 8080
      env:
        - name: DATA_DIR
          value: /data
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
        limits:
          cpu: 250m
          memory: 128Mi
      volumeMounts:
        - name: data
          mountPath: /data
      readinessProbe:
        httpGet:
          path: /healthz
          port: http
        periodSeconds: 5
      livenessProbe:
        httpGet:
          path: /healthz
          port: http
        initialDelaySeconds: 10
        periodSeconds: 10
  volumes:
    - name: data
      emptyDir:
        sizeLimit: 32Mi
~~~

`fsGroup` và quyền ghi `emptyDir` phải được kiểm trên Kubernetes distribution/volume implementation; không giả định tất cả CSI drivers xử lý ownership giống nhau. Image digest placeholder phải thay bằng digest đã verify. Manifest minh họa không tự tạo NetworkPolicy hoặc admission policy.

### 11.3. Server-side dry run và review

~~~bash
# READ-ONLY / VALIDATION: API server xác minh schema/admission, không persist Pod.
kubectl -n rootless-lab apply --dry-run=server -f rootless-api.yaml
kubectl -n rootless-lab diff -f rootless-api.yaml
~~~

`--dry-run=server` vẫn gọi authorization/admission webhooks và có thể tạo audit events. Nếu thiếu namespace/quyền, ghi `NOT TESTED`; không tự tạo cluster/namespace production. `kubectl diff` có thể trả mã khác 0 khi có differences, không tự đồng nghĩa manifest không hợp lệ.

### 11.4. Áp dụng trong sandbox và quan sát

~~~bash
# MUTATING: chỉ namespace sandbox đã được cấp quyền.
kubectl -n rootless-lab apply -f rootless-api.yaml

# READ-ONLY:
kubectl -n rootless-lab wait --for=condition=Ready pod/rootless-api --timeout=120s
kubectl -n rootless-lab get pod rootless-api -o wide
kubectl -n rootless-lab get pod rootless-api \
  -o jsonpath='{.metadata.uid}{" node="}{.spec.nodeName}{"\n"}'
kubectl -n rootless-lab logs pod/rootless-api
~~~

Expected: Pod Ready, user 10001, no privileged escalation, no token mount, root filesystem read-only và data chỉ ghi vào `emptyDir`. Nếu Pod bị admission từ chối, đây là prevention evidence; không hạ Pod Security baseline.

### 11.5. Dọn Pod

~~~bash
# MUTATING/CLEANUP — chỉ object của bài lab.
kubectl -n rootless-lab delete pod rootless-api --wait=true
~~~

Không xóa namespace, NetworkPolicy, service account hoặc workload khác. Ghi evidence và owner trước khi cleanup.

## 12. Secrets và workload identity khi chạy non-root

### 12.1. Rootless không bảo vệ secret mà process được quyền đọc

Nếu UID 10001 có quyền đọc một mounted secret, process UID 10001 và mọi code chạy trong process đó cũng có thể đọc. Rootless không phải cơ chế secret isolation. Phải giới hạn:

- Secret nào được cấp cho workload và vì mục đích gì.
- Mount path/file mode/owner; không để mọi container trong Pod cùng đọc nếu không cần.
- KSA/cloud identity permissions và token audience/lifetime.
- Egress, audit access và secret rotation.
- Không ghi token vào argv, environment dumps, exception logs hoặc build layers.

### 12.2. Không đưa secret vào Dockerfile

Không dùng:

~~~dockerfile
# ANTI-PATTERN — không làm theo:
ARG API_TOKEN
ENV API_TOKEN=$API_TOKEN
~~~

Build args/environment có thể xuất hiện trong build metadata/layers/logs hoặc được đọc bởi người có quyền truy cập image/runner. Dùng secret mounts của build system đã được duyệt khi build thật; runtime secret được cấp qua secret manager/CSI/projected volume theo policy. Không đưa secret thật vào lab.

### 12.3. Mẫu mount secret trong Kubernetes

Nếu một workload thực sự cần file credential, dùng Secret/CSI provider đã được quản lý; ví dụ dưới đây chỉ mô tả cấu trúc, **không chứa dữ liệu thật**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: rootless-secret-example
  namespace: rootless-lab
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
      image: registry.example.invalid/lab/rootless-api@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: app-credential
          mountPath: /run/app-credential
          readOnly: true
  volumes:
    - name: app-credential
      secret:
        secretName: rootless-lab-placeholder
        defaultMode: 0440
~~~

Secret object `rootless-lab-placeholder` phải được provision riêng bởi owner có thẩm quyền với **giá trị giả**, hoặc manifest chỉ được dùng để review. Kiểm tra UID/GID và `fsGroup` có cho phép process đọc đúng file mà không mở rộng sang container khác. Kubernetes Secret mặc định được base64-encode trong API representation; base64 **không phải encryption**. Yêu cầu encryption at rest/KMS, RBAC và audit của control plane.

### 12.4. Rootless và file permission secrets

User namespace mapping có thể làm file owner trên host khác với UID hiển thị bên trong. Nếu CSI driver/secret volume không hỗ trợ ownership changes hoặc `fsGroup`, test cần ghi limitation. Không chép secret sang home directory host để né permission. Dùng provider-supported mount mode, read-only access và rotation.

## 13. NetworkPolicy và rootless network behavior

### 13.1. Network isolation độc lập với rootless

Rootless runtime có thể dùng user-space network stack, NAT hoặc helper; Kubernetes NetworkPolicy được thực thi bởi CNI plugin trên cluster. Hai cơ chế khác lớp:

- Rootless port publishing kiểm soát cách user-space runtime expose port host.
- NetworkPolicy kiểm soát traffic Pod theo semantics CNI hỗ trợ.
- Host firewall/cloud firewall kiểm soát lớp host/VPC.
- Application authentication kiểm soát ai được gọi API.

Không dùng một cơ chế thay thế các cơ chế còn lại.

### 13.2. Ví dụ NetworkPolicy deny all và allow một nguồn nội bộ

Manifest minh họa cho namespace lab có test-client Pod label `role: lab-client`; cần CNI hỗ trợ NetworkPolicy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: rootless-api-restricted
  namespace: rootless-lab
spec:
  podSelector:
    matchLabels:
      app: rootless-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: lab-client
      ports:
        - protocol: TCP
          port: 8080
  egress: []
~~~

Policy này cô lập Pod API khỏi ingress không được chọn và không cho egress. Cần test source Pod, namespace và CNI enforcement; NetworkPolicy object tồn tại không chứng minh dataplane đang áp dụng. DNS không cần nếu app không gọi hostname bên ngoài; nếu workload cần DNS hoặc dependency khác, chỉ thêm egress rules chính xác tới resolver/service được duyệt.

### 13.3. Rootless port thấp

Một app rootless nên nghe port 8080 trong container. Reverse proxy/Service/Gateway có thể expose port 80/443 bên ngoài theo quyền của platform; không nhất thiết process ứng dụng phải bind privileged port. Với Docker rootless, publish host port cao như 18080 trong lab. Không cấp `CAP_NET_BIND_SERVICE` chỉ vì muốn process non-root nghe port 80 nếu kiến trúc có thể dùng port cao.

### 13.4. Network tests

Positive test: Pod lab client truy cập service API qua route/port được cho phép. Negative test: một Pod không có label được phép không truy cập được. Dùng dữ liệu giả và chỉ namespace lab. Ghi CNI name/version, policy state, test Pod UID/IP và observed result. Không dùng external scanners hoặc public destination.

## 14. Runtime security và observability cho rootless workload

### 14.1. Những gì cần quan sát

| Signal | Câu hỏi |
|---|---|
| Process UID/GID | Có chạy đúng UID 10001 và mapping dự kiến? |
| Capabilities/NoNewPrivs | Có drop capabilities và ngăn privilege escalation? |
| Mounts | Root filesystem read-only? Chỉ volume cần thiết mới writable? |
| Runtime mode | Docker/Podman rootless hay rootful + non-root process? |
| Resource | Cgroups/CPU/memory/PID limits có effective? |
| Network | Port bind scope, egress, NAT/flow logs và policy verdict? |
| Image identity | Digest/signature/provenance trùng release đã duyệt? |
| Events | Restart/OOM/permission denied, seccomp/AppArmor/SELinux denials? |
| Node | Kernel/CRI version, node pool, sensor coverage và patch state? |

### 14.2. Lệnh quan sát trong Kubernetes

~~~bash
# READ-ONLY:
kubectl -n rootless-lab get pod rootless-api -o wide
kubectl -n rootless-lab describe pod rootless-api
kubectl -n rootless-lab get pod rootless-api -o jsonpath='{.status.containerStatuses[0].imageID}{"\n"}'
kubectl -n rootless-lab get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -o custom-columns='NODE:.metadata.name,RUNTIME:.status.nodeInfo.containerRuntimeVersion,KERNEL:.status.nodeInfo.kernelVersion'
~~~

Pod spec thể hiện ý định; status/imageID thể hiện observed runtime identity. Với Pod nhiều container/init containers, kiểm tra từng `containerStatuses`, `initContainerStatuses` và ephemeral container status; không chỉ xem phần tử đầu tiên. Node runtime version không tự chứng minh node daemon rootless.

### 14.3. Logs và process inspection

~~~bash
# READ-ONLY:
kubectl -n rootless-lab logs pod/rootless-api
kubectl -n rootless-lab get pod rootless-api -o jsonpath='{.spec.securityContext}{"\n"}'
kubectl -n rootless-lab get pod rootless-api -o jsonpath='{.spec.containers[0].securityContext}{"\n"}'
~~~

Không dùng `kubectl exec` vào production chỉ để lấy `id` hoặc dump `/proc`. Trong lab, có thể dùng debug command đã được phê duyệt; nếu image không có shell thì giữ nguyên image và dùng runtime instrumentation hoặc một debug workload riêng, không thêm package/privilege vào production app.

### 14.4. Runtime alerts không thay audit

Falco/Tetragon/EDR có thể quan sát process/file/network signals theo cấu hình; Kubernetes API audit ghi API actions; application logs ghi business identity. Khi điều tra, ghép:

- Pod UID, container ID, node, imageID.
- Process UID/GID, capabilities, parent/command đã redact.
- Kubernetes user/serviceaccount, audit request và response.
- NetworkPolicy/CNI flow, destination và verdict.
- Timestamp đồng bộ, event source, sensor/ruleset version.

Không suy rằng rootless đã chặn mọi hành vi nếu không có alert. Rootless chủ yếu giảm quyền; detection cần được thiết kế và kiểm chứng riêng.

## 15. Đánh giá giới hạn theo từng lớp

### 15.1. Ma trận tương thích/vận hành

| Lớp | Giới hạn thường gặp | Cách đánh giá |
|---|---|---|
| UID/GID | Mapping, subordinate ranges, volume ownership | `uid_map`, `gid_map`, file owner/mode tests |
| Filesystem | OverlayFS/FUSE, NFS/network FS, quota/inodes | Storage driver, mount behavior, write/restore tests |
| Cgroups | cgroup v1/v2, systemd delegation, metrics | Effective limits/cgroup counters và controlled test |
| Network | slirp4netns/pasta/RootlessKit, NAT/MTU/DNS/ICMP | Loopback/cluster tests, latency/flow evidence |
| Ports | Host privileged ports, port forwarding | Listen high port, reverse proxy, bind tests |
| Devices | GPU/USB/block/FUSE/device plugins | Vendor support + dedicated sandbox |
| Kernel | Shared host kernel, user namespace behavior | Patch state, sandbox/VM decision |
| Observability | Metadata mapping, eBPF hooks, host agent privilege | Falco/Tetragon/EDR support matrix |
| Orchestration | RuntimeClass, CRI, node handler, admission | Node inventory + Pod observed placement |
| Operations | User session/daemon lifecycle, reboot, log rotation | systemd/user service runbook, restart/recovery test |

### 15.2. Khi rootless có thể không phù hợp

- Ứng dụng bắt buộc bind host privileged port mà không có reverse proxy.
- Workload cần host network, host PID, kernel modules hoặc host runtime socket.
- Device/GPU/accelerator driver không hỗ trợ rootless mode theo vendor.
- Storage/CSI/NFS semantics không đáp ứng user namespace ownership.
- Resource quotas không được enforce do cgroup delegation thiếu.
- Runtime sensor/observability không hỗ trợ cấu hình sandbox đã chọn.
- Legacy app cần ghi vào root filesystem hoặc cần root startup để đổi quyền.

Đây là **compatibility gaps**, không phải lý do tự động nới privilege. Có thể sửa app/image, đổi mount, dùng sidecar/proxy, dedicated node, sandbox/VM hoặc time-bound exception với owner và compensating controls.

### 15.3. Ma trận quyết định kiến trúc

| Workload | Lựa chọn khởi đầu | Khi cần boundary mạnh hơn |
|---|---|---|
| API nội bộ tin cậy, stateless | Non-root process + rootless runtime nếu support | Nếu host integration hoặc compatibility không phù hợp, harden rootful runtime có kiểm soát |
| CI jobs chạy code do team sở hữu | Rootless builder/runtime + ephemeral workspace | Untrusted pull-request code: isolate runner/VM, short-lived credentials |
| Plugin bên thứ ba | Non-root + no privileges + restricted egress | Hostile multi-tenant: gVisor/Kata/VM/dedicated nodes |
| GPU inference | Theo vendor device/runtime support | Dedicated GPU nodes/VM isolation và least-privilege device access |
| Legacy daemon | Refactor startup/privileges trước | Temporary exception, segmented node pool, migration deadline |

### 15.4. Rootless không phải mục tiêu tuân thủ tự thân

Một chính sách “100% rootless” có thể tạo ngoại lệ rộng, làm workload không ổn định hoặc thúc đẩy nhóm vận hành thêm quyền để chữa lỗi. Đánh giá kết quả theo risk reduction và evidence: host-root dependencies giảm bao nhiêu, application identity đúng không, file/network/resources có được giới hạn không, kernel boundary có phù hợp không và vận hành có duy trì được không.

## 16. Resource controls và giới hạn cgroups

### 16.1. Phân biệt request, limit và runtime enforcement

- Kubernetes `requests` ảnh hưởng scheduler/capacity planning; không tự giới hạn CPU/memory thực thi.
- Kubernetes `limits` được kubelet/runtime/kernel thực thi qua cgroups theo loại resource và cấu hình.
- Docker/Podman `--memory`, `--cpus`, `--pids-limit` yêu cầu host/runtime hỗ trợ; rootless mode có thể bị giới hạn bởi cgroup delegation.
- Một Pod Ready không chứng minh resource limit có hiệu lực.

### 16.2. Quan sát resource không gây tải

~~~bash
# READ-ONLY: quan sát trong thời gian lab đã duyệt.
docker stats --no-stream rootless-api-lab
podman stats --no-stream rootless-api-lab
kubectl -n rootless-lab top pod rootless-api
kubectl -n rootless-lab describe pod rootless-api
~~~

`kubectl top` cần metrics pipeline; thiếu metrics không chứng minh resource control bị tắt. So sánh declared limits, runtime/cgroup evidence và observed usage. Không tạo memory exhaustion hoặc CPU flood trên host dùng chung.

### 16.3. Cgroup evidence

Trong Linux container, cgroup files có thể ở v1 hoặc v2 và đường dẫn phụ thuộc runtime/mount layout. Dùng instrumentation/metrics đã được phê duyệt để đọc:

- Effective memory max/current và memory events.
- CPU quota/period hoặc `cpu.max` ở cgroup v2.
- PID limit/current và fork failures.
- Cgroup delegation owner và subtree controllers.

Không hard-code một path như `/sys/fs/cgroup/...` rồi áp dụng cho mọi distro. Đối chiếu cgroup namespace, mount layout và runtime docs; không mount host cgroup tree vào ứng dụng để debug.

### 16.4. Khi không có cgroup delegation

Nếu rootless daemon không áp được memory/CPU/PID limits:

1. Ghi đúng runtime/host/kernel/cgroup versions.
2. Ghi flag đã yêu cầu và warning/error thực tế.
3. Đánh dấu resource isolation `FAIL` hoặc `INCONCLUSIVE` theo evidence.
4. Yêu cầu platform owner đánh giá systemd delegation/cgroup v2 trong sandbox.
5. Nếu không thể đáp ứng, chọn node/runtime mode khác hoặc risk exception có giới hạn.

Không bỏ giới hạn trong production để ứng dụng chạy qua rồi báo PASS.

## 17. Supply-chain và runtime admission trong cùng một quy trình

### 17.1. Chuỗi kiểm soát tối thiểu

~~~text
Source review
    |
    v
Build from approved base image digest
    |
    v
SBOM + vulnerability scan + license review
    |
    v
Sign image digest + provenance/attestation
    |
    v
Push to protected registry (least-privilege identity)
    |
    v
Admission verifies approved signer/digest
    |
    v
Rootless runtime or non-root Pod with hardening
    |
    v
Runtime identity/resource/network/volume monitoring
    |
    v
Incident response + observed imageID inventory
~~~

Rootless không thay thế bất kỳ bước supply-chain nào. Một image độc hại vẫn có thể chạy dưới UID 10001 và đọc mọi dữ liệu UID đó được cấp. Tổ chức cần pin digest, verify signer/provenance, scan/triage CVE và ngăn deploy image không đạt policy.

### 17.2. Evidence trước khi cho phép chạy

| Gate | Evidence | Không đủ nếu chỉ có |
|---|---|---|
| Source | Commit/review và build identity | Tên repo/branch |
| Image | OCI digest và platform manifest mapping | Mutable tag |
| SBOM | SBOM gắn đúng digest/platform | SBOM của tag khác |
| Vulnerability | Scanner version/feed timestamp và triage | “0 CVE” không có scope |
| Signature | Verify đúng trusted signer/issuer | Chữ ký từ key không xác minh |
| Runtime | Rootless daemon hoặc non-root Pod evidence | Dockerfile `USER` đơn lẻ |
| Admission | Policy allow/deny tests trong sandbox | Manifest YAML chỉ có policy object |
| Runtime status | Pod/container observed imageID | Desired image field |

### 17.3. Quyền CI và runtime phải tách

- CI builder được push/sign artifact trong repository scope đã cấp; không có quyền đọc production secrets hoặc sửa cluster policies.
- Runtime pull identity chỉ cần pull; không có quyền push/delete/retag.
- Workload identity chỉ gọi API/data cần thiết; không có quyền deploy, ký image hoặc quản lý KMS.
- Admission verifier chỉ đọc trust policy và quyết định allow/deny; thay đổi policy cần approval riêng.

### 17.4. Không nhúng secret vào image

Secret build/runtime phải được cấp qua secret manager hoặc secret volume được duyệt. Rootless process vẫn có thể đọc secret mà UID/GID/mount cho phép; giảm host-root không giảm application-level access. Audit ai tạo/rotate/revoke credential và giữ command logs đã redact.

## 18. Rollout, health và rollback cho workload rootless

### 18.1. Kiểm tra trước khi triển khai

- Digest image được pin và chữ ký/provenance đạt.
- Pod non-root, `allowPrivilegeEscalation: false`, drop capabilities, seccomp và read-only root filesystem.
- Volume ownership được kiểm thử bằng UID/GID thật.
- App lắng nghe port cao; Service/Gateway expose theo platform policy.
- NetworkPolicy chỉ mở dependency cần thiết.
- Readiness/liveness phù hợp; startup/shutdown không cần root hooks.
- CPU/memory/PID limits được chứng minh có hiệu lực.
- Secrets/ServiceAccount có scope hẹp.

### 18.2. Rollout health không bằng security pass

Deployment `Available` chứng minh controller có Pods sẵn sàng theo điều kiện đã khai báo; không chứng minh:

- Runtime daemon rootless.
- UID/GID mapping là host IDs dự kiến.
- Cgroups enforce limits.
- NetworkPolicy đang được CNI áp dụng.
- Image digest đúng signer.
- Secrets không lộ.

Nghiệm thu cần technical evidence từng lớp.

### 18.3. Rollback có thể không khôi phục trạng thái an toàn

Rollback image có thể quay về bản cũ chạy root, có CVE, secret hoặc dependency không tương thích. Trước khi rollback:

1. Xác định previous digest có còn được phê duyệt và supported không.
2. Kiểm tra Pod security context, volume ownership, data/schema compatibility.
3. Không quay lại privileged/root chỉ để sửa permission.
4. Nếu không có safe image, ưu tiên forward fix/containment theo incident plan.
5. Kiểm tra GitOps desired state và actual Pod imageIDs sau thay đổi.

## 19. Đánh giá hiệu năng và vận hành rootless

### 19.1. Benchmark theo workload thật

Đo trong sandbox cùng host class và cùng image digest:

| Chỉ số | So sánh |
|---|---|
| Startup time | Cold start và warm start |
| CPU overhead | Idle, steady-state và request peak |
| Memory overhead | Daemon/runtime + app + network helper |
| Network | Throughput, latency, DNS, source IP/NAT |
| Storage | Pull/unpack, overlay copy-up, volume I/O |
| Resource controls | CPU throttling, memory limit, PID enforcement |
| Operability | Restart/reboot, logs, metrics, supportability |

So sánh phải có repeated samples, warm/cold distinction và workload profile; không dùng một lần đo để tuyên bố rootless chậm hơn hoặc nhanh hơn.

### 19.2. Vòng đời daemon và user session

Rootless Docker thường chạy như user service/session. Khi user logout, reboot, user service restart hoặc linger chưa cấu hình, daemon/container lifecycle có thể khác rootful service. Xác minh service manager, startup/restart policy, log rotation, storage path ownership và recovery. Không tự bật lingering hoặc tạo system service trên host không được cấp quyền.

### 19.3. Storage quota và disk exhaustion

Rootless storage thường thuộc home/user storage area; quota và inode exhaustion của user có thể khiến build/pull/run fail. Theo dõi graph root, disk usage, cleanup policy, log volume và retention. Không dùng prune toàn host; chỉ dọn resource lab có owner.

### 19.4. Rootless networking có thể đổi semantics

Nếu app phụ thuộc source IP client, UDP, ICMP, multicast, MTU hoặc host-network behavior, test cụ thể theo backend (RootlessKit/slirp4netns/pasta) và version. Không assume rootless port forwarding bảo toàn mọi packet metadata. Khi cần source identity, dùng proxy headers/identity-aware gateway được bảo vệ thay vì tin IP sau NAT.

## 20. Scorecard và tiêu chí ra quyết định

### 20.1. Rubric 100 điểm minh họa

| Tiêu chí | Trọng số | PASS evidence |
|---|---:|---|
| Runtime rootless mode và identity | 20 | Daemon/runtime mode, user namespace mapping và process UID/GID được xác minh |
| Image/supply-chain | 15 | Digest, SBOM, scan/triage, signature/provenance đạt |
| Privilege hardening | 15 | Non-root, capabilities drop, no-new-privileges, seccomp, read-only rootfs |
| Volume/secrets | 10 | UID/GID ownership, secret scope, read-only mount và rotation |
| Network exposure | 10 | Port cao/loopback, NetworkPolicy/CNI tests, egress scope |
| Resource enforcement | 10 | Cgroup/CPU/memory/PID limits effective |
| Observability/IR | 10 | Logs/events, imageID, node/runtime, owner và incident path |
| Compatibility/operations | 10 | Storage/network/device/session/DR limits được test hoặc có mitigation |
| **Tổng** | **100** | |

### 20.2. Không bù hard failure bằng điểm

Các hard failures ví dụ:

- Runtime được báo là rootless nhưng client thực tế kết nối rootful daemon mà không có exception.
- App cần UID 0/privileged/hostPath/runtime socket không được phê duyệt.
- Image không xác minh được digest/signature theo policy.
- Resource limits bắt buộc nhưng không enforce.
- Secret/volume access vượt scope.
- Rootless networking làm app expose public ngoài dự kiến.

Một hard failure có thể dẫn tới `FAIL` hoặc `HOLD` dù weighted score cao. `INCONCLUSIVE` dùng khi chưa có bằng chứng; không tự coi là PASS.

### 20.3. Quyết định theo workload

| Kết quả | Quyết định |
|---|---|
| Tất cả hard gates đạt, điểm cao, không có gap trọng yếu | `PASS` trong scope/version đã test |
| Một vài hạn chế có compensating controls, owner và expiry | `CONDITIONAL` |
| Có hard failure không thể chấp nhận | `FAIL` |
| Thiếu quyền/tool/evidence hoặc test chưa chạy | `INCONCLUSIVE` / `NOT TESTED` |

Rootless là **một control** trong tổng thể. Đánh giá cuối cần ghi mức độ tin cậy của workload, dữ liệu, multi-tenancy, kernel boundary và khả năng vận hành lâu dài.

## 21. Bài thực hành tích hợp: Lab A–N

> **Quy tắc chung:** Chỉ dùng host/cluster/registry sandbox được cấp quyền và namespace riêng. Các lệnh có nhãn MUTATING tạo/xóa resource hoặc chạy container; chỉ thực hiện trên lab. Không cài rootless daemon trên máy dùng chung, sửa subordinate ID, sysctl/cgroup delegation, chuyển Docker context trên production, tạo privileged Pod, mount hostPath/runtime socket hoặc đọc secret thật. Image digest/registry references trong ví dụ là placeholder, phải thay bằng artifact đã được duyệt. Nếu không có công cụ/quyền, ghi `NOT TESTED` và hoàn thành bằng tabletop; không tự mở privilege để vượt lỗi.

### Lab A — Phân biệt rootless runtime và non-root process

**Mục tiêu:** Chứng minh ba khái niệm thường bị gộp là khác nhau.

**Tình huống:** Có ba kết quả giả định:

| Case | Docker daemon | Dockerfile/Pod process |
|---|---|---|
| A | Rootful | `USER 10001` |
| B | Rootless Docker | `USER 10001` |
| C | Rootful + `userns-remap` | UID 0 trong container user namespace |

**Nhiệm vụ:**

1. Phân biệt daemon privilege, process UID và user namespace mapping.
2. Ghi rõ case nào là rootless daemon.
3. Nêu vì sao case A vẫn giảm quyền process dù daemon rootful.
4. Nêu vì sao case C không tương đương Docker rootless.
5. Liệt kê evidence cần lấy trước khi ghi nhãn workload.

**Đáp án:** Chỉ case B là rootless Docker daemon. A là non-root app với daemon rootful. C remaps container IDs nhưng daemon vẫn rootful. **PASS:** Người học không suy rootless chỉ từ Dockerfile `USER` hoặc `runAsNonRoot`.

### Lab B — Preflight host/runtime, không cài đặt hoặc thay đổi daemon

**Mục tiêu:** Xác minh môi trường đã có rootless runtime trước khi chạy app.

~~~bash
# READ-ONLY:
docker context ls
docker info --format '{{json .SecurityOptions}}'
podman info --format '{{.Host.Security.Rootless}}'
podman info --format '{{.Store.GraphDriverName}}'
~~~

**Nhiệm vụ:**

1. Ghi CLI version, context/endpoint và runtime mode.
2. Nếu Docker client trỏ rootful socket, dừng Docker lab và báo platform owner.
3. Nếu Podman trả `false` hoặc không có Podman, không chạy `sudo podman` để thay thế.
4. Ghi storage driver và rootless network backend nếu tool cung cấp.
5. Nêu các host prerequisites chưa có evidence: subordinate IDs, cgroup v2/delegation, overlay/FUSE, user services.

**Expected:** Preflight record có runtime mode rõ hoặc `NOT AVAILABLE`. **PASS:** Không cài, đổi daemon hay sửa host config trong lab này.

### Lab C — Quan sát UID/GID mapping

**Mục tiêu:** Đọc mapping thay vì suy từ UID trong container.

~~~bash
# READ-ONLY: host user namespace của Podman rootless.
podman unshare id
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map

# READ-ONLY: trong container lab đang chạy.
podman exec rootless-api-lab id
podman exec rootless-api-lab cat /proc/self/uid_map
podman exec rootless-api-lab cat /proc/self/gid_map
~~~

**Nhiệm vụ:**

1. Ghi UID/GID bên trong container và mapping range.
2. Giải thích tại sao UID 0 trong container user namespace không nhất thiết là host UID 0.
3. So sánh process UID 10001 với host mapped UID.
4. Xác định mapping có subordinate range hay chỉ một đoạn map.
5. Không chỉnh `/etc/subuid`/`/etc/subgid` trong lab.

**Expected:** Có mapping evidence và interpretation theo runtime. Nếu Podman/container không tồn tại, `NOT TESTED`; không tự tạo host mapping.

### Lab D — Build image non-root, SBOM và vulnerability scan

**Mục tiêu:** Chuẩn bị artifact có identity rõ trước khi chạy rootless.

**Nhiệm vụ:**

1. Tạo `app.py` và Dockerfile theo Mục 7 trong workspace lab riêng.
2. Thay base image placeholder bằng digest đã duyệt.
3. Build image local bằng Docker/Podman sandbox.
4. Inspect `.Config.User`, OS/architecture và image ID.
5. Sinh SBOM bằng Syft và scan bằng Grype (hoặc tool được duyệt).
6. Ghi tool versions, vulnerability DB timestamp, findings/exclusions và digest.
7. Nếu có registry sandbox, push và sign digest bằng lab identity; verify bằng trust root độc lập.

~~~bash
# MUTATING: chỉ build image local trong sandbox.
docker build --pull -t local/rootless-api:lab .

# READ-ONLY:
docker image inspect local/rootless-api:lab \
  --format '{{.Config.User}} {{.Os}}/{{.Architecture}} {{.Id}}'

# READ/SCAN:
syft local/rootless-api:lab -o cyclonedx-json
grype local/rootless-api:lab
~~~

**Expected:** Image process user là `10001:10001`; SBOM và scan gắn đúng image. **PASS:** Không nhúng secrets; image digest/source được ghi. Nếu scanner DB không cập nhật hoặc base digest chưa được duyệt, ghi `INCONCLUSIVE`.

### Lab E — Chạy Docker rootless và xác minh hành vi

**Mục tiêu:** Chạy ứng dụng dưới non-root process trên rootless daemon.

**Nhiệm vụ:**

1. Xác nhận Docker context/daemon rootless theo Lab B.
2. Chạy lệnh Docker rootless ở Mục 8 với image local đã kiểm.
3. Gọi `/healthz` và `/write` qua `127.0.0.1:18080`.
4. Inspect `.Config.User`, `.HostConfig.Privileged`, `.HostConfig.ReadonlyRootfs`.
5. Đọc UID/GID mapping và kiểm tra process.
6. Xác minh `/data` được ghi, root filesystem vẫn read-only.
7. Dừng đúng container lab.

**Expected:** UID 10001, privileged false, read-only rootfs, marker giả được tạo, port chỉ loopback. Nếu tmpfs/cgroup/network option không được hỗ trợ, ghi limitation thay vì nới security.

### Lab F — Chạy Podman rootless và so sánh

**Mục tiêu:** So sánh hành vi rootless Docker và Podman.

**Nhiệm vụ:**

1. Xác minh Podman rootless và storage driver.
2. Chạy cùng image digest bằng lệnh Mục 9.
3. Gọi health/write endpoints trên port loopback được cấp.
4. Kiểm tra process UID/GID, mount ownership, capabilities và rootfs.
5. Đo startup, CPU/memory, network latency và logs.
6. Cleanup đúng container.

**Expected:** Cả hai runtime có thể chạy app nếu host/config tương thích, nhưng có thể khác storage/network/cgroup behavior. **PASS:** Bảng so sánh có versions và evidence; không kết luận chung một runtime luôn an toàn hơn.

### Lab G — Volume ownership và permission boundary

**Mục tiêu:** Tìm lỗi permission của UID mapping mà không mở quyền host.

~~~bash
# MUTATING: chỉ tạo thư mục trong workspace lab hiện tại.
mkdir -p ./rootless-lab-data

# READ-ONLY:
id
stat -c '%u:%g %a %n' ./rootless-lab-data
podman unshare id
podman unshare cat /proc/self/uid_map
~~~

**Nhiệm vụ:**

1. Bind-mount thư mục lab vào `/data` trong một container non-root sandbox.
2. Thử ghi marker giả và ghi exit code/permission error.
3. Đối chiếu host directory owner/mode với UID/GID mapping.
4. Nếu dùng Podman, xem xét cách chuẩn bị owner trong user namespace **chỉ cho thư mục lab** và theo hướng dẫn runtime.
5. So sánh với tmpfs hoặc volume được provision sẵn đúng UID/GID.
6. Không dùng `chmod 777`, `:U` trên thư mục dùng chung hoặc recursive chown ngoài lab.

**Expected:** Người học phân biệt được volume mount failure với rootless runtime failure. **PASS:** Có nguyên nhân và phương án sửa hẹp; nếu thiếu quyền, `NOT TESTED`.

### Lab H — Kubernetes Pod non-root và hardening

**Mục tiêu:** Triển khai Pod process non-root trên cluster sandbox.

**Nhiệm vụ:**

1. Review manifest Mục 11 và thay digest placeholder.
2. Chạy server-side dry-run và xem diff.
3. Áp dụng vào namespace `rootless-lab` đã được cấp quyền.
4. Chờ Pod Ready, ghi Pod UID/node/imageID.
5. Trong lab, dùng `kubectl exec` chỉ để xác minh `id` và `/proc/self/uid_map`; nếu image không có shell, dùng instrumentation đã duyệt.
6. Gọi `/healthz` và `/write` qua Service/test client.
7. Xác minh `runAsNonRoot`, `runAsUser`, `allowPrivilegeEscalation`, capabilities drop, seccomp và read-only rootfs.
8. Xóa đúng Pod lab sau khi lưu evidence.

**Expected:** Pod process chạy UID 10001 và không có token mount. **Không kết luận node runtime rootless** từ Pod spec. Nếu admission reject, giữ policy và ghi prevention result.

### Lab I — NetworkPolicy positive/negative test

**Mục tiêu:** Chứng minh chỉ test-client được gọi API trong namespace lab.

**Nhiệm vụ:**

1. Xác nhận CNI hỗ trợ NetworkPolicy và policy hiện trạng.
2. Áp policy Mục 13 trong namespace lab đã được duyệt.
3. Tạo hoặc dùng test-client Pod có label `role: lab-client` từ image được duyệt.
4. Positive test: client được phép gọi `/healthz`.
5. Negative test: Pod không có label không gọi được.
6. Ghi CNI name/version, policy state, test Pod UID/IP và observed result.
7. Cleanup test-client và policy đúng scope.

**Expected:** Allow đúng selector và deny nguồn ngoài selector. Nếu CNI không enforce hoặc không có quyền, `INCONCLUSIVE`; không mở egress public.

### Lab J — Cgroup/resource limits và khả năng enforce

**Mục tiêu:** Không đánh đồng flags được chấp nhận với limits có hiệu lực.

**Nhiệm vụ:**

1. Chụp `docker stats` hoặc `podman stats` và Kubernetes metrics nếu có.
2. So sánh limits đã khai báo với cgroup/metrics thực tế.
3. Ghi runtime/kernel/cgroup version và systemd delegation status do platform owner cung cấp.
4. Xác minh PID limit và memory/CPU controls bằng telemetry/counters được hỗ trợ.
5. Không chạy stress test, OOM trigger hoặc fork flood trên host dùng chung.
6. Nếu thiếu cgroup enforcement, ghi `FAIL` hoặc `INCONCLUSIVE`, đề xuất sandbox/node configuration khác.

**Expected:** Evidence phân biệt declared vs effective resource controls. **PASS:** Limits có số liệu xác minh; không có destructive stress.

### Lab K — Secret volume và workload identity tối thiểu

**Mục tiêu:** Kiểm tra non-root process đọc đúng credential file giả mà không mở quyền rộng.

**Nhiệm vụ:**

1. Tạo Secret chỉ với giá trị giả `RV_LAB_ONLY_FAKE`, trong namespace sandbox.
2. Dùng manifest mẫu Mục 12 với read-only mount và `automountServiceAccountToken: false`.
3. Xác minh Pod chạy UID 10001 và volume được mount đúng path.
4. Dùng `test -r`/`stat` để kiểm tra quyền đọc file, không in giá trị secret ra logs.
5. Kiểm tra process không có quyền đọc secret ở namespace khác.
6. Cleanup Pod và synthetic Secret theo owner.

**Expected:** UID được phép đọc đúng file giả; không có token API tự động mount. Nếu CSI/volume ownership không tương thích, ghi limitation; không chạy root để đọc secret.

### Lab L — Runtime identity, logs và detection

**Mục tiêu:** Liên kết một process benign với runtime telemetry.

**Nhiệm vụ:**

1. Xác minh Pod imageID, UID, node và container ID.
2. Trong namespace lab, dùng một lần `kubectl exec` chạy shell chỉ in `ROOTLESS_LAB_ONLY`.
3. Nếu Falco/Tetragon/EDR đã được cài trên node, kiểm tra event process theo rule/policy đã duyệt.
4. Phân biệt Kubernetes API audit `pods/exec` với kernel process execution event.
5. Ghi raw event, rule/version, timestamp và alert delivery nếu có.
6. Chạy negative control phù hợp, ví dụ binary `/bin/true` không match rule shell-only.
7. Không chạy exploit/escape hoặc dừng/tamper sensor.

**Expected:** Chỉ ghi PASS cho telemetry layer thực sự có evidence; nếu sensor không có, `NOT TESTED`. Rootless không thay thế detection.

### Lab M — Đánh giá giới hạn network, storage và operations

**Mục tiêu:** Ghi lại compatibility gaps theo host/runtime cụ thể.

**Nhiệm vụ:**

1. Đo startup/cold pull và warm start trong sandbox.
2. Ghi storage driver, graph root, filesystem, quota và inode evidence.
3. So sánh rootless network latency/throughput với baseline cùng host class.
4. Xác minh port host thấp không được mở trực tiếp; dùng port cao/loopback hoặc reverse proxy.
5. Kiểm tra DNS, source IP/NAT và NetworkPolicy behavior nếu workload cần.
6. Kiểm tra user service/daemon lifecycle theo runbook của host owner; không bật linger hoặc thay systemd service.
7. Ghi device/GPU/CSI features không hỗ trợ hoặc chưa test.

**Expected:** Có compatibility matrix và known limitations; không thay host configuration trong lab. **PASS:** Mọi gap có owner/mitigation hoặc workload được chọn sang runtime phù hợp hơn.

### Lab N — Capstone: đánh giá và quyết định triển khai rootless

**Bối cảnh:** API xử lý dữ liệu nội bộ có:

- Một base image Python, một application image và private registry.
- Docker/Podman developer sandbox và một Kubernetes cluster.
- Một volume ghi dữ liệu giả, một secret file giả, một Service nội bộ.
- Một node pool Linux; workload không cần GPU, host network hay privileged operations.

**Nhiệm vụ bắt buộc:**

1. Vẽ threat model: host daemon, user namespace, app UID, volume, network, registry và kernel boundary.
2. Pin base/application image digest; build non-root image, sinh SBOM và scan.
3. Verify signature/provenance theo trusted identity nếu có registry sandbox.
4. Chạy Docker rootless hoặc Podman rootless, chứng minh daemon mode và UID/GID mapping.
5. Xác minh rootfs read-only, capabilities drop, no-new-privileges và volume ownership.
6. Đo port publishing loopback, cgroup/resource controls và network behavior.
7. Triển khai Kubernetes Pod non-root trong namespace sandbox; xác minh Pod UID/node/imageID.
8. Thử NetworkPolicy positive/negative và secret mount với dữ liệu giả.
9. Kiểm tra runtime events/alerts nếu sensor hiện hữu.
10. Ghi các tính năng không tương thích (storage, cgroups, network, GPU/device, host integration).
11. So sánh với lựa chọn rootful runtime được harden hoặc sandbox/VM khi rootless không đáp ứng.
12. Chấm scorecard 100 điểm, nêu hard gates và residual risks.
13. Viết quyết định `PASS`, `CONDITIONAL`, `FAIL` hoặc `INCONCLUSIVE` theo scope.
14. Lưu evidence, cleanup đúng lab resources và gán owner cho gaps.

**Đầu ra:** Architecture diagram, Dockerfile/Pod manifest, image digest/SBOM/scan, rootless mode evidence, UID/GID maps, runtime/Pod inspection, volume/network/resource test results, compatibility matrix, scorecard và decision record.

**Tiêu chuẩn PASS:** Phân biệt rõ rootless runtime với non-root Pod; không có privileged/host mounts/secrets thật; artifact identity và runtime status được đối chiếu; limitations không bị che bằng cách mở rộng quyền; mọi test chưa chạy được ghi đúng trạng thái.

## 22. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Dockerfile có `USER 10001` nghĩa Docker rootless.” | Đây là non-root process; daemon có thể vẫn rootful. |
| “Kubernetes `runAsNonRoot: true` làm kubelet rootless.” | Đây là Pod process identity policy; node runtime thường vẫn có quyền host. |
| “`userns-remap` và rootless daemon giống nhau.” | Remapping có thể chạy dưới daemon rootful; rootless daemon là mô hình khác. |
| “UID 0 trong container luôn là host root.” | User namespace có thể map UID 0 tới subordinate host UID. |
| “UID 10001 trong container luôn là host UID 10001.” | UID mapping có thể ánh xạ sang host ID khác. |
| “Rootless ngăn mọi container escape.” | Workload vẫn chia sẻ host kernel nếu không có sandbox/VM boundary khác. |
| “Rootless bảo vệ secret khỏi chính ứng dụng.” | Process vẫn đọc secret mà identity/mount cho phép. |
| “Rootless thay thế seccomp/capabilities/LSM.” | Các kiểm soát này bổ sung và độc lập. |
| “Rootless luôn hỗ trợ mọi volume, NFS, GPU và device.” | Storage/device compatibility phụ thuộc kernel, runtime, driver và vendor support. |
| “Lệnh `--memory` chạy thành công nghĩa cgroup limit có hiệu lực.” | Cần kiểm effective cgroup values/metrics và runtime support. |
| “Không ghi được volume thì chmod 777.” | Phải kiểm UID/GID mapping, ACL, SELinux, mount và CSI semantics. |
| “Mở port 80 thì cứ thêm `CAP_NET_BIND_SERVICE`.” | Có thể dùng port cao trong app và reverse proxy/Service ở platform layer. |
| “Rootless network giống bridge network rootful.” | NAT, source IP, DNS, ICMP, MTU và performance có thể khác. |
| “Pod có RuntimeClass nghĩa nó chắc chắn dùng sandbox.” | Phải xác minh handler/node support, Pod placement và runtime evidence. |
| “Rootless runtime đồng nghĩa VM isolation.” | Rootless thường dùng user namespace; VM/sandbox có boundary khác. |
| “Non-root process không thể gây hại host.” | Nó vẫn có thể khai thác kernel, tiêu thụ tài nguyên hoặc ghi volume được cấp. |
| “Image đã ký thì không cần scan.” | Signature chứng minh signer đã ký digest, không chứng minh absence of CVEs. |
| “Image có 0 CVE là an toàn.” | Scanner coverage/feed freshness và unknown vulnerabilities vẫn là giới hạn. |
| “Pod Ready nghĩa rootless và security controls đều đạt.” | Readiness chỉ kiểm ứng dụng theo probes; cần kiểm runtime, identity, mounts, limits và network riêng. |
| “Không có Falco alert nghĩa rootless đã chặn hành vi.” | Prevention và detection là các lớp khác nhau; cần evidence của sensor/rule. |
| “Có thể bỏ `readOnlyRootFilesystem` để app hoạt động.” | Xác định write path cần thiết và cấp volume/tmpfs hẹp thay vì mở rootfs. |
| “Một test trên Docker Desktop chứng minh mọi Linux node hỗ trợ rootless.” | Host OS, kernel, cgroups, virtualization và runtime backend khác nhau. |
| “Rootless Podman luôn không cần bất kỳ host setup nào.” | User namespace, subordinate IDs và filesystem/network prerequisites vẫn có thể cần. |
| “Podman chạy bằng sudo vẫn là rootless.” | `sudo podman` thường dùng rootful context; kiểm runtime/user mode thực tế. |
| “Rootless phải được áp dụng cho 100% workload.” | Chọn theo threat model, compatibility, compensating controls và risk acceptance. |
| “Không tương thích rootless thì tăng privilege là phương án mặc định.” | Refactor app, đổi mount/port, dùng proxy/sandbox/VM hoặc exception có thời hạn. |
| “`kubectl top` không có metrics nghĩa limits không hoạt động.” | Metrics pipeline có thể thiếu; cần cgroup/runtime evidence khác. |
| “Rootless daemon restart/reboot giống rootful system service.” | User session, systemd user service và linger có thể thay đổi lifecycle. |
| “Dùng hostPath/runtime socket trong Pod rootless không sao.” | Những mount này có thể phá trust boundary và mở quyền host. |
| “Rootless là chứng nhận compliance.” | Đây là một control; compliance cần policy, evidence, scope và các control khác. |

## 23. Checklist nghiệm thu rootless

### 23.1. Identity và runtime mode

- [ ] Xác định chính xác Docker/Podman/runtime version, endpoint/context và host OS/kernel.
- [ ] Chứng minh daemon/runtime rootless bằng runtime-specific evidence.
- [ ] Chứng minh process user/GID trong container bằng runtime/Pod inspection.
- [ ] Đọc và lưu UID/GID mappings; không nhầm container IDs với host IDs.
- [ ] Phân biệt `userns-remap`, rootless daemon và Kubernetes `runAsNonRoot`.
- [ ] Xác minh subordinate IDs/user namespace prerequisites với host owner.

### 23.2. Image và supply chain

- [ ] Base image còn support và được pin digest.
- [ ] Application image khai báo UID/GID không phải 0.
- [ ] SBOM gắn đúng digest/platform và vulnerability scan có tool/feed timestamp.
- [ ] Signature/provenance được verify bằng trusted identity.
- [ ] Không nhúng secrets vào build args, environment, layers hoặc logs.
- [ ] Admission/deploy policy chặn image không đạt trust requirements.

### 23.3. Runtime privilege và filesystem

- [ ] Không privileged, không hostPID/hostNetwork/hostIPC, không hostPath/runtime socket cho app.
- [ ] Drop capabilities không cần; `allowPrivilegeEscalation: false`/`no-new-privileges`.
- [ ] Seccomp/LSM policy phù hợp và có evidence.
- [ ] Root filesystem read-only; chỉ volumes/tmpfs cần thiết writable.
- [ ] UID/GID volume ownership đúng, không dùng chmod 777.
- [ ] Secrets được mount read-only, scope hẹp, không in ra logs.

### 23.4. Network, resources và compatibility

- [ ] Port cao/loopback hoặc reverse proxy thay privileged host port.
- [ ] NetworkPolicy/CNI enforcement đã được positive/negative test.
- [ ] Rootless network backend, NAT/source IP/DNS/MTU behavior được đánh giá.
- [ ] CPU/memory/PID limits có effective evidence từ cgroup/runtime.
- [ ] Storage driver, filesystem, quota/inodes và volume semantics được kiểm.
- [ ] GPU/device/host integration limitations được ghi; không nới privilege tùy tiện.
- [ ] User service/daemon lifecycle, reboot, restart và logs có runbook.

### 23.5. Kubernetes và observability

- [ ] Pod `runAsNonRoot`, `runAsUser`, `runAsGroup`, `fsGroup` phù hợp image/volume.
- [ ] `automountServiceAccountToken: false` nếu workload không cần API token.
- [ ] Pod security/admission policy được kiểm bằng dry-run và lab test.
- [ ] Node runtime/CRI version được ghi; không suy node rootless từ Pod spec.
- [ ] Observed imageID và desired digest được đối chiếu.
- [ ] Falco/Tetragon/EDR/audit/logging được kiểm nếu là yêu cầu của workload.
- [ ] Alert/incident owner, event retention và redaction được xác định.

### 23.6. Kết quả, exceptions và cleanup

- [ ] Positive/negative tests có test ID, timestamp, environment và exit code.
- [ ] Evidence gồm runtime mode, UID/GID maps, image digest, Pod/node, resource/network/storage results.
- [ ] Hard failures không bị bù bằng weighted score.
- [ ] `CONDITIONAL` có compensating control, owner, scope và expiry.
- [ ] Chưa test/thiếu quyền được ghi `NOT TESTED`/`INCONCLUSIVE`.
- [ ] Chỉ cleanup resources thuộc lab; không prune host-wide hoặc xóa resource dùng chung.
- [ ] Findings được gán owner và deadline; có lịch regression sau kernel/runtime/CRI/CNI upgrades.

## 24. Tổng kết

Chạy ứng dụng bằng rootless có thể giảm sự phụ thuộc vào host-root runtime privileges, nhưng **không tự biến container thành VM và không thay thế bảo mật ứng dụng**. Để đánh giá có trách nhiệm, phải kiểm chứng từng lớp:

1. **Runtime:** Docker daemon/Podman thực sự chạy rootless hay chỉ process chạy non-root?
2. **Identity:** UID/GID mappings trong user namespace ánh xạ ra host thế nào?
3. **Image:** Digest, SBOM, CVE scan và signature/provenance có đúng artifact?
4. **Privilege:** Capabilities, seccomp, no-new-privileges và read-only rootfs có hiệu lực?
5. **Data:** Volumes, ownership và secrets chỉ cấp đúng quyền?
6. **Network:** Port exposure, NAT, egress và NetworkPolicy có được kiểm thử?
7. **Resources:** Cgroups/CPU/memory/PID limits có enforce thật trên host này?
8. **Compatibility:** Storage, devices, GPU, kernel, CNI, telemetry và lifecycle có hỗ trợ?
9. **Kubernetes:** Pod non-root không được nhầm với rootless node runtime.
10. **Decision:** Rootless đủ cho threat model này hay cần sandbox/VM/dedicated nodes?

### 24.1. Cây quyết định

~~~text
Is the runtime daemon actually rootless?
  NO -> classify as non-root process or userns-remap; do not claim rootless runtime.

Does the app run as a fixed non-root UID/GID?
  NO -> fix the image/application identity first.

Can required mounts, ports, networking and cgroups work without extra privilege?
  NO -> record compatibility gap; refactor or choose a different boundary.

Are image digest, SBOM, scan and signature/provenance verified?
  NO -> do not approve release.

Are secrets, network and resources restricted and observable?
  NO -> add controls or keep workload out of production scope.

Does shared-kernel isolation fit the threat model?
  NO -> assess sandbox/VM/dedicated nodes.

All required evidence available?
  YES -> scoped PASS or CONDITIONAL with owner/expiry.
  NO -> INCONCLUSIVE / NOT TESTED, keep decision open.
~~~

**Câu hỏi nghiệm thu cho DEVSECOPS_CONTAINER_SECURITY:** “Ứng dụng đang chạy bằng UID nào, runtime daemon có thật sự rootless không, quyền host nào còn lại, volume/network/cgroups có giới hạn và đo được không, image có được xác minh không, và các giới hạn nào khiến rootless không đủ?” Câu trả lời phải dựa trên evidence của đúng host/runtime/image/version, không dựa vào một flag duy nhất.

## Tài liệu tham khảo chính thức

1. [Docker Engine — Rootless mode](https://docs.docker.com/engine/security/rootless/): kiến trúc, yêu cầu và giới hạn Docker rootless.
2. [Docker — Rootless mode troubleshooting](https://docs.docker.com/engine/security/rootless/troubleshoot/): subordinate IDs, cgroups, networking và storage.
3. [Docker — Daemon attack surface](https://docs.docker.com/engine/security/): quyền daemon và bảo vệ Docker API.
4. [Podman — Rootless tutorial](https://github.com/containers/podman/blob/main/docs/tutorials/rootless_tutorial.md): user namespaces, subordinate UID/GID và storage.
5. [Podman — podman-rootless(1)](https://docs.podman.io/en/latest/markdown/podman-rootless.1.html): rootless prerequisites và limitations.
6. [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): user namespace, UID/GID maps và capability scope.
7. [Linux man-pages — subuid(5)](https://man7.org/linux/man-pages/man5/subuid.5.html): subordinate UID ranges.
8. [Linux man-pages — subgid(5)](https://man7.org/linux/man-pages/man5/subgid.5.html): subordinate GID ranges.
9. [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifests, layers và digest identity.
10. [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec): runtime configuration và process identity.
11. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): runAsNonRoot, runAsUser, capabilities và seccomp.
12. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted workload policies.
13. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/audit/warn modes.
14. [Kubernetes — Container Runtimes](https://kubernetes.io/docs/setup/production-environment/container-runtimes/): CRI và node runtime integration.
15. [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): runtime handler selection.
16. [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits và cgroup-backed resources.
17. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): volume semantics và emptyDir.
18. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress isolation và CNI dependency.
19. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret storage, access và encryption considerations.
20. [Kubernetes — Nodes](https://kubernetes.io/docs/concepts/architecture/nodes/): node runtime information và lifecycle.
21. [Sigstore Cosign](https://docs.sigstore.dev/cosign/): image signature/verification.
22. [SLSA](https://slsa.dev/): build provenance và supply-chain integrity.
23. [Syft](https://github.com/anchore/syft): SBOM generation.
24. [Grype](https://github.com/anchore/grype): vulnerability scanning.
25. [gVisor Documentation](https://gvisor.dev/docs/): user-space kernel sandbox architecture.
26. [Kata Containers Documentation](https://katacontainers.io/): VM-based container isolation.

> **Giới hạn phiên bản:** Rootless Docker/Podman, user namespace, cgroups v1/v2, systemd delegation, overlayfs/fuse-overlayfs, RootlessKit/slirp4netns/pasta, Kubernetes, CRI, CNI, CSI và sandbox runtimes thay đổi theo OS/kernel/runtime versions. Các lệnh và manifests trong bài là ví dụ cần xác minh theo phiên bản thực tế. Không áp dụng nguyên văn lên production khi chưa có approval và test sandbox. **Rootless giảm một số quyền host; không chứng minh container không thể bị khai thác, không thay thế VM isolation và không tự giải quyết secrets, application security hoặc supply-chain trust.**
