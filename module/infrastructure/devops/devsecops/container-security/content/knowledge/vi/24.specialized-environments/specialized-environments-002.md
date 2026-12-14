# Chia sẻ thư mục, socket và thông tin xác thực từ máy lập trình

## 1. Vì sao container phát triển có thể trở thành ranh giới bảo mật yếu?

Docker Desktop, Docker Engine, VS Code Dev Containers, Docker Compose, WSL2 và Kubernetes cục bộ giúp lập trình viên sử dụng toolchain thống nhất. Nhưng một môi trường devcontainer thường được **chia sẻ thư mục source**, forward **SSH agent**, gắn **Docker socket** và đôi khi được cấp kubeconfig/cloud credentials từ máy lập trình. Những tiện ích đó có thể chuyển quyền của developer hoặc daemon cho mã chạy trong container.

Mã trong container không nhất thiết đáng tin. Dependency từ registry, script postinstall, extension IDE, task runner hoặc một pull request chưa review có thể thực thi lệnh tùy ý. Nếu container được mount cả home, nó có thể đọc file nhạy cảm; nếu có quyền kết nối Docker socket, nó có thể điều khiển daemon; nếu được cấp SSH agent hoặc kubeconfig, nó có thể sử dụng danh tính ngoài container.

Bài **“Chia sẻ thư mục, socket và thông tin xác thực từ máy lập trình”**, thuộc chương **Môi trường đặc thù** trong module **DEVSECOPS_CONTAINER_SECURITY**, bổ sung lớp bảo vệ môi trường build và local development vào quy trình bảo mật container xuyên suốt image design, scan CVE, SBOM, bảo vệ registry, giới hạn đặc quyền Linux, secrets, Kubernetes Pod Security, RBAC, runtime monitoring và ứng phó sự cố.

### Mục tiêu

1. Phân biệt bind mounts, volumes, tmpfs, Unix sockets, SSH agent forwarding, BuildKit secrets và Kubernetes hostPath.
2. Giải thích vì sao read-only mount **không phải** cơ chế bảo mật dữ liệu khỏi bị đọc, và socket mount **:ro** không biến Docker API thành chỉ đọc.
3. Đánh giá blast radius của **~/.ssh**, **~/.kube**, **~/.aws**, Git/registry credentials, cloud CLI sessions và Docker socket.
4. Nhận diện đường path thực thuộc Docker daemon host, Docker Desktop VM/WSL hoặc Kubernetes node.
5. Thiết kế devcontainer/Compose với mount allowlist, UID/GID non-root, secret ngắn hạn và network tối thiểu.
6. Thực hành các lab an toàn: bind mount chỉ đọc, Unix socket giả vô hại, BuildKit secret tạm, Kubernetes ConfigMap và hostPath admission dry-run.
7. Xác minh positive/negative tests, xử lý lỗi, giám sát và thu hồi credential khi có sự cố.

**Phạm vi:** Chỉ chạy trên host/cluster test được phép. Không mount Docker/containerd socket thật, thư mục home hoặc private key production để thử khai thác; không thay đổi daemon hay node production. Các lệnh shell thực hành dùng **Bash Linux hoặc WSL phù hợp**, cần chuyển đổi trên PowerShell.

## 2. Phân biệt ba tầng quyền

~~~mermaid
flowchart LR
    H["Laptop / Windows / WSL / macOS"] --> F["Host files và credentials"]
    H --> D["Docker daemon / Desktop VM"]
    D --> C["Dev container"]
    F -->|"Bind mount có chủ đích"| C
    H --> A["SSH agent, cloud/kube identity"]
    A -. "Chỉ khi forward hoặc mount" .-> C
    C -. "Docker socket nếu cấp" .-> D
    D --> R["Host/VM mounts, images, networks"]
    H -->|"kubectl HTTPS"| K["Kubernetes API và node"]
    K --> P["Pod/volumes"]
~~~

- **Container process identity:** UID/GID, capabilities, mount/net namespaces, seccomp, LSM và quyền filesystem.
- **Daemon identity:** Docker/containerd có quyền tạo container, yêu cầu mount hoặc sử dụng tài nguyên host mà daemon thấy. Rootful Docker daemon thường có quyền host rất rộng.
- **Developer/external identity:** SSH agent, personal kubeconfig, cloud IAM, Git/registry login và credential stores; đây là quyền **bên ngoài** Linux UID của container.

Chạy container bằng **UID 10001** không tự vô hiệu quyền gọi một Docker daemon có đặc quyền. Mount file nhạy cảm với **readonly** vẫn cho phép process đọc file đó. Ngược lại, không trao secret/socket cho container ngay từ đầu giảm đáng kể blast radius.

### 2.1. Bốn câu hỏi cho từng mount

1. **Nguồn ở đâu?** Laptop, Linux host, Desktop VM, remote daemon hay node Kubernetes?
2. **Chủ thể nào được phép?** Container nào, UID/GID nào, thời điểm nào, script/extension nào chạy?
3. **Quyền có ý nghĩa gì?** Read/write file, connect socket, SSH signing hoặc gọi API bằng token?
4. **Phạm vi ảnh hưởng nếu bị khai thác?** File mẫu, toàn workspace, host daemon, registry, cluster hay cloud account?

## 3. Các cơ chế chia sẻ tài nguyên và rủi ro

| Cơ chế | Mục đích | Rủi ro cần kiểm |
| --- | --- | --- |
| **Bind mount** | Chia sẻ thư mục source/config/output | Đọc/ghi file host, mount nhầm đường, symlink và UID mapping |
| **Named volume** | Cache/dependency/database test | Dữ liệu vẫn tồn tại sau docker rm, chia sẻ nhầm |
| **tmpfs** | Scratch không cần persistence | Process vẫn đọc được dữ liệu tạm; memory/quota |
| **Docker Unix socket** | Gọi Docker daemon API | Có thể điều khiển daemon, tạo containers/mounts |
| **SSH agent socket** | Yêu cầu key ký/xác thực | Có thể lạm dụng signing capability |
| **BuildKit secret mount** | Truyền secret tạm cho một RUN | Script trong RUN có thể cố ý copy/log/exfiltrate |
| **Environment variables** | Runtime config | Lộ qua process inspection/log/env dump |
| **Kubernetes ConfigMap/Secret** | App configuration/credential trong Pod | Process có volume vẫn có thể đọc secret |
| **Kubernetes hostPath** | Host agent có nhu cầu với node | Mở node filesystem/socket/credential |
| **Host network endpoint** | Kết nối service test ở laptop | Lộ host admin API khi auth/firewall yếu |

### 3.1. Bind mount là đường từ phía daemon

Ví dụ chỉ minh họa trên máy test có sẵn thư mục **sample-input**:

~~~bash
docker run --rm \
  --network none \
  --mount "type=bind,source=$PWD/sample-input,target=/input,readonly" \
  busybox:1.36 ls -la /input
~~~

Nguồn được resolve tại **host mà Docker daemon thấy**, không luôn là laptop chạy CLI (đặc biệt khi Docker context trỏ remote daemon). Cú pháp **--mount type=bind** thông thường yêu cầu source tồn tại; cú pháp rút gọn **-v** có thể tạo thư mục source thiếu một cách không mong muốn.

**readonly** chặn ghi qua mount, **không chặn đọc** dữ liệu đã mount. Một process có network vẫn có thể truyền nội dung ra ngoài. Một mount khác cùng dữ liệu có quyền rw cũng có thể làm biện pháp này mất ý nghĩa.

### 3.2. Mount cả home làm tăng blast radius

Các đường dễ bị chia sẻ nhầm:

- **~/.ssh/**: private key, SSH config, known_hosts.
- **~/.kube/config**: Kubernetes context, token/certificate hoặc exec credential plugin.
- **~/.aws/**, **~/.config/gcloud/**, **~/.azure/**: cloud profiles/tokens/session.
- **~/.docker/config.json**: registry login hoặc tham chiếu credential helper.
- **~/.git-credentials**, **~/.netrc**, **.npmrc**, **.pypirc**: Git/package tokens.
- **.env**, IDE settings, local service certificates và caches.

Không phải file nào cũng chứa plaintext token; một số dùng credential helper hoặc exec plugin. Nhưng thông tin path, endpoint và khả năng sử dụng identity vẫn nhạy cảm. **Mount home:ro** không thay thế việc chọn đúng **một thư mục con không chứa credentials**.

### 3.3. Named volume và tmpfs không phải vault

Named volume dễ quản lý dữ liệu riêng với project, nhưng data có thể tồn tại sau khi container bị xóa. Tmpfs dùng cho tệp tạm, nhưng process được phép vẫn đọc được nội dung. Không dùng volume chung giữa project không tin cậy để cache credential. Hãy có owner, quota, retention và cleanup riêng.

## 4. Docker socket: quyền gửi lệnh tới daemon

### 4.1. Socket khác file cấu hình

Docker CLI có thể giao tiếp với Docker daemon qua Unix socket, đường phổ biến là **/var/run/docker.sock** trên Linux. Daemon có API để tạo/sửa/xóa containers, gắn volumes, quản lý images và networking. Trên Docker Engine rootful, quyền tiếp cận Docker socket thường mang quyền quản trị host rất lớn, có thể dẫn tới ảnh hưởng tương đương root. Nhóm **docker** vì vậy là principal đặc quyền cao.

Docker Desktop thường chạy daemon trong VM; ảnh hưởng lên macOS/Windows host phụ thuộc file sharing và integration. **Không** suy ra daemon nằm trong VM thì gắn socket không nguy hiểm. Rootless Docker giảm quyền host-root nhưng daemon vẫn có thể điều khiển tài nguyên thuộc quyền user chạy daemon.

### 4.2. Vì sao docker.sock:ro không an toàn?

~~~yaml
# ANTI-PATTERN: không áp dụng cho container không tin cậy.
services:
  unsafe:
    image: busybox:1.36
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

Read-only ở đây là **cờ mount filesystem**, không phải ACL theo các Docker API methods. Unix socket là IPC endpoint. Nếu quyền socket/UID/GID/LSM cho phép **connect**, process có thể gửi requests có tác dụng điều khiển daemon. Vì vậy **docker.sock:ro** không đồng nghĩa Docker API read-only.

**Tuyệt đối không chmod 666 Docker socket thật để sửa lỗi permission.** Cũng không thay bằng Docker TCP API không TLS/mTLS và authentication.

### 4.3. Thay thế

- Job build untrusted PR: sử dụng builder/runner tách biệt, ephemeral, không mount daemon production.
- Devcontainer cần docker CLI: xem xét daemon chuyên dụng/rootless hoặc build service được phân quyền, không mặc định gắn socket.
- Monitoring: nếu phải dùng Docker API, cân nhắc adapter có xác thực và allowlist operations được thiết kế kỹ; tránh proxy “read-only” chỉ theo tên.
- Kubernetes: Pod ứng dụng không được mount Docker/containerd/CRI sockets của node.

**Socket chứa quyền điều khiển** là một API capability, cần review như cấp quyền admin chứ không như bind mount file text.

## 5. SSH agent forwarding: không copy key vẫn có quyền ký

SSH agent thường giữ key hoặc làm cầu nối đến hardware key. Container được forward **SSH_AUTH_SOCK** có thể yêu cầu agent thực hiện signing/authentication nếu socket permissions và agent policy cho phép. Private key bytes thường không bị chuyển trực tiếp, nhưng **khả năng sử dụng identity** có thể bị lạm dụng.

**Mount ~/.ssh readonly** có thể làm lộ private key bytes. SSH agent forwarding giảm nguy cơ đó nhưng vẫn cấp signing capability cho mọi process trong phạm vi mount và thời gian sống của agent.

Bảo vệ bằng:

1. Deploy key hoặc identity **read-only đúng repository**; tách key development với production/release.
2. Forward trong đúng bước RUN cần thiết, không mount vĩnh viễn vào mọi container.
3. Dùng known_hosts đã verify fingerprint; không tắt host key checking.
4. TTL, confirmation-on-use hoặc destination constraints khi agent hỗ trợ.
5. Network allowlist/egress proxy và audit hoạt động Git/SSH.
6. Không đưa production signing/SSH identity vào untrusted PR build.

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20 AS build
RUN apk add --no-cache git openssh-client
# known_hosts phải được tạo từ nguồn được tin và kiểm fingerprint.
COPY known_hosts /etc/ssh/ssh_known_hosts
RUN --mount=type=ssh,required=true \
    git clone --depth=1 git@github.com:ORG/PRIVATE_REPO.git /tmp/src
~~~

~~~bash
# Chỉ khi identity, repo và Dockerfile đã được phê duyệt.
docker build --ssh default -t private-build-demo:local .
~~~

**Giới hạn:** BuildKit SSH mount không tự ngăn mã trong RUN cố tình dùng agent để xác thực tới đích khác được key cho phép. Known_hosts và review build step vẫn quan trọng.

## 6. Kubeconfig, cloud CLI, registry login và secret injection

### 6.1. Kubeconfig là credential-bearing configuration

**~/.kube/config** có thể mang cluster endpoint, token, certificate, current-context hoặc chỉ đường tới exec credential plugin. Mount nó vào devcontainer cho phép **kubectl trong container** gọi Kubernetes API theo quyền danh tính developer nếu điều kiện auth/network phù hợp; có thể dùng nhầm context production.

Không copy kubeconfig cá nhân vào image hoặc Pod. Trên Kubernetes, app sử dụng ServiceAccount và RBAC tối thiểu; không cần Kubernetes API thì dùng **automountServiceAccountToken: false**. Cloud IAM dùng workload identity/phương thức provider tương ứng, không tương đương Kubernetes RBAC.

### 6.2. Cloud và registry credentials

Cloud CLI profiles (**~/.aws**, **~/.config/gcloud**, **~/.azure**) có thể chứa token/cache đủ để gọi API. Docker config có thể chứa registry auth hoặc tham chiếu credential helper. Chúng không nhất thiết chứa plaintext password nhưng vẫn phải bảo vệ nguồn identity và helper.

Phân tách credentials local test và production, ưu tiên token ngắn hạn/scope nhỏ, không forward session cá nhân vào code chưa review. Không lưu private signing keys vào source/CI logs/Pod.

### 6.3. Vì sao ENV, ARG và COPY không dành cho build secret?

- **ENV** Dockerfile có thể nằm trong image metadata và bị nhìn thấy qua inspect.
- **ARG** không phải kênh bảo mật: dữ liệu có thể xuất hiện trong build metadata/history hoặc provenance tùy tool.
- **COPY secret rồi RUN rm** vẫn có nguy cơ để bytes trong layer trước.
- **env_file** của Compose truyền giá trị vào process, không tự mã hóa.
- **Kubernetes Secret** chỉ Base64-encode data khi biểu diễn qua API; quyền đọc API/volume vẫn cần bảo vệ.

Dùng **BuildKit --mount=type=secret** cho build, hoặc secret manager/Workload Identity cho runtime. Thực tế một step được cấp secret vẫn có thể cố tình copy hoặc in secret; do đó cần trust vào Dockerfile/script và hạn egress.

## 7. BuildKit secret mount chỉ cấp credential trong một RUN

~~~mermaid
flowchart LR
    S["Secret provider/CI"] --> BK["BuildKit secret/SSH provider"]
    BK -->|"Chỉ RUN có khai báo"| RUN["Build step"]
    RUN --> IMG["Final OCI image"]
    RUN -. "Không tự copy secret vào image" .-> IMG
~~~

**RUN --mount=type=secret,id=demo,required=true** đưa một file tạm, thường dưới **/run/secrets/demo**, vào đúng build step. Nếu không có secret và **required=true**, bước đó fail. Mount không tự xuất hiện trong final image.

**Điều không được bảo đảm:** Script trong RUN có thể đọc, gửi đi, copy/log secret. Vì vậy không cấp release credential cho untrusted PR, không dùng ARG/ENV để thay cho secret mount; review Dockerfile/Features, cô lập builder, hạn network và dùng short-lived credentials.

## 8. Dev Containers/Compose có nhiều điểm kích hoạt mã

Ngoài Dockerfile, môi trường còn chịu tác động từ:

- **devcontainer.json**, **workspaceMount**, **mounts**, **runArgs**, **privileged**, **capAdd**.
- **compose.yaml** và các Compose overrides.
- Dev Container Features, **onCreateCommand**, **postCreateCommand**, **postStartCommand**.
- VS Code extensions, package-manager postinstall hooks và IDE tasks.
- SSH agent/Git credential helper integration và port forwarding.

**Một repository mới clone có thể chứa script chưa được review.** Đừng bật Docker socket, SSH agent và kubeconfig production chỉ để IDE tự động cài dependencies.

Mẫu Compose cho job kiểm tra file giả offline:

~~~yaml
services:
  inspect:
    image: busybox:1.36
    command: ["sh", "-ec", "ls -la /workspace && sleep 300"]
    user: "10001:10001"
    network_mode: none
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=16m
    volumes:
      - type: bind
        source: ./public-samples
        target: /workspace
        read_only: true
~~~

Tạo thư mục **public-samples** và cấp quyền đọc phù hợp trước khi chạy. Đây là ví dụ job không cần mạng, **không** phải cấu hình web server hoàn chỉnh; với ứng dụng thật, thêm đúng network/dependency cần thiết thay vì bật host networking tùy tiện.

## 9. Path mapping: Linux, Docker Desktop, WSL2 và Docker remote

| Môi trường | Bind source nằm ở đâu? | Điểm cần kiểm |
| --- | --- | --- |
| Linux Docker Engine local | Host filesystem daemon thấy | UID/GID, ACL, SELinux, rootless |
| Docker context remote | Host của daemon từ xa | Không mặc nhiên chuyển files từ laptop CLI |
| Docker Desktop macOS/Windows | Những đường host được chia sẻ vào VM/engine | File sharing scope, ACL, case sensitivity, auth |
| Windows/WSL2 | WSL /home hoặc /mnt/c với integration mapping | WSL vs Windows path/permission semantics |
| kind/minikube K8s | Node container/VM/filesystem | hostPath không phải mặc nhiên laptop |
| Docker Desktop Kubernetes | Node/VM filesystem | Các host folders được tích hợp tùy backend |

**host.docker.internal** là tên host networking được hỗ trợ trong những cấu hình Docker Desktop và Linux được thiết lập phù hợp, không phải mount file hoặc service authentication. **localhost** trong container thường là namespace của container. Không dùng **--network host** như biện pháp chung để chữa DNS/localhost, và không mở host management endpoints ra ngoài.

## 10. Lab A — Bind mount chỉ đọc với dữ liệu giả

### 10.1. Chuẩn bị

Lab dùng Docker trên host test và BusyBox image được phép. Không dùng thư mục tài liệu thật hay credentials. Chạy trong Bash:

~~~bash
set -eu
LAB="$(mktemp -d)"
chmod 755 "$LAB"
mkdir "$LAB/share" "$LAB/private-demo"
chmod 755 "$LAB/share"
chmod 700 "$LAB/private-demo"
printf '%s\n' 'PUBLIC_SAMPLE=ok' > "$LAB/share/config.txt"
printf '%s\n' 'DUMMY_NOT_A_CREDENTIAL' > "$LAB/private-demo/fake.txt"
chmod 644 "$LAB/share/config.txt"
chmod 600 "$LAB/private-demo/fake.txt"
printf 'Lab directory: %s\n' "$LAB"
~~~

### 10.2. Positive test: đúng file được cấp

~~~bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --mount "type=bind,source=$LAB/share,target=/input,readonly" \
  busybox:1.36 sh -ec '
    test "$(id -u)" = "10001"
    test "$(id -g)" = "10001"
    test "$(cat /input/config.txt)" = "PUBLIC_SAMPLE=ok"
    echo "PASS: approved input readable"
  '
~~~

### 10.3. Negative test: không sửa mount readonly

~~~bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --mount "type=bind,source=$LAB/share,target=/input,readonly" \
  busybox:1.36 sh -ec '
    if touch /input/forbidden.txt 2>/dev/null; then
      echo "FAIL: unexpected writable bind"
      exit 1
    fi
    echo "PASS: write denied"
  '
~~~

### 10.4. Negative test: file ngoài scope không hiện diện

~~~bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --mount "type=bind,source=$LAB/share,target=/input,readonly" \
  busybox:1.36 sh -ec '
    test ! -e /input/fake.txt
    test ! -e /private-demo/fake.txt
    echo "PASS: unrelated host file absent"
  '
~~~

### 10.5. Host verification và cleanup

~~~bash
test ! -e "$LAB/share/forbidden.txt"
test -f "$LAB/private-demo/fake.txt"
ls -la "$LAB/share"
printf 'Inspect before cleanup: %s\n' "$LAB"
~~~

**Kỳ vọng:** Container đọc được file công khai, không được ghi vào mount và không thấy file giả ngoài scope. Đây là chứng cứ về **mount selection/permissions**, không chứng minh toàn host không có đường khác nếu một cấu hình production còn chứa những mounts/socket khác. Sau khi kiểm path, dọn **đúng thư mục lab**, không dùng docker system prune hay thao tác xóa rộng.

## 11. Lab B — Unix socket giả: read-only mount không đồng nghĩa API read-only

### 11.1. Điều kiện và mục đích

Không sử dụng Docker socket thật để làm lab. Thay vào đó, ta tạo **Unix domain socket giả** chỉ nhận chuỗi PING và trả DEMO-OK, hoàn toàn không quản lý container, không thao tác filesystem khác và không gọi network ngoài.

Mục tiêu là quan sát **quyền kết nối socket** tách biệt với cờ readonly của bind mount; một read-only mount không tạo ra API permission model cho service phía sau socket.

**Điều kiện:**

- Linux Docker Engine trên máy test, Bash, Python 3 của host và image **python:3.12-alpine** được phép sử dụng.
- User trên host **không phải root**. Container dùng cùng UID/GID số để truy cập socket do user tạo; trên Docker Desktop, rootless daemon hoặc user namespace remapping, đường quyền có thể khác nên kết quả không nhất thiết lặp lại.
- Không đổi quyền socket thành **0666** để ép test; đặc biệt không đụng đến Docker socket thật.
- Bài này không dùng host path ngoài thư mục tạm riêng.

### 11.2. Dựng server vô hại trên host test

~~~bash
test "$(id -u)" -ne 0

SOCKET_LAB="$(mktemp -d)"
chmod 700 "$SOCKET_LAB"

python3 -u - "$SOCKET_LAB/demo.sock" <<'PY' &
import os
import socket
import sys

path = sys.argv[1]
server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
server.bind(path)
os.chmod(path, 0o600)
server.listen(1)
try:
    client, _ = server.accept()
    with client:
        request = client.recv(64)
        client.sendall(b"DEMO-OK" if request == b"PING" else b"DENIED")
finally:
    server.close()
PY

SERVER_PID=$!
for i in 1 2 3 4 5; do
  test -S "$SOCKET_LAB/demo.sock" && break
  sleep 1
done
test -S "$SOCKET_LAB/demo.sock"
~~~

Server chờ **một kết nối duy nhất** và chỉ trả một giá trị cố định. Nó không thực thi shell command và không tương tác với Docker daemon.

### 11.3. Negative test: không có socket mount

~~~bash
docker run --rm \
  --network none \
  --user "$(id -u):$(id -g)" \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  python:3.12-alpine python3 -c '
import os
assert not os.path.exists("/ipc/demo.sock")
print("PASS: socket absent without mount")
'
~~~

**Kỳ vọng:** PASS. Điều đó chứng minh socket giả không được Docker tự cấp cho mọi container.

### 11.4. Positive test: connect qua mount readonly khi quyền cho phép

~~~bash
docker run --rm \
  --network none \
  --user "$(id -u):$(id -g)" \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --mount "type=bind,source=$SOCKET_LAB,target=/ipc,readonly" \
  python:3.12-alpine python3 -c '
import socket
client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
client.connect("/ipc/demo.sock")
client.sendall(b"PING")
answer = client.recv(64)
client.close()
assert answer == b"DEMO-OK"
print("PASS: socket API accessed through readonly bind")
'
~~~

**Kỳ vọng trên Linux Engine hỗ trợ đường Unix socket với UID/GID tương ứng:** PASS. Container vẫn có thể gọi **API giả** dù mount readonly. Đối với một socket thật, kết quả còn phụ thuộc permissions trên inode, LSM, rootless/user namespace mapping, nền tảng và giao thức phía sau; **read-only không đủ làm cơ chế giới hạn methods**.

Nếu lỗi Permission denied hoặc connection refused, kiểm path/UID/socket lifecycle và backend test; ghi **BLOCKED_BY_PLATFORM_MAPPING** thay vì chmod socket thật hoặc bật privileged.

### 11.5. Cleanup

~~~bash
# Server thoát sau một kết nối thành công.
wait "$SERVER_PID"
printf 'Review socket lab path before deletion: %s\n' "$SOCKET_LAB"
~~~

Nếu Docker command thất bại và server vẫn chờ, dừng đúng process bằng **kill "$SERVER_PID"** rồi **wait**; không dùng pkill python trên máy chung. Chỉ xóa thư mục lab sau khi kiểm path và ownership.

**Kết luận:** Chỉ read-only một socket mount **không** đảm bảo quyền API read-only. Socket Docker rootful nhạy cảm vì daemon có khả năng quản trị container/host; không cần dùng API thật để minh họa rủi ro.

## 12. Lab C — BuildKit secret tạm và kiểm tra âm khi thiếu credential

### 12.1. Mục tiêu, điều kiện

Lab chỉ dùng chuỗi giả **NOT_A_REAL_TOKEN**. Docker BuildKit phải sẵn sàng, Dockerfile frontend hỗ trợ secret mount, CLI có **--secret** và image **busybox:1.36** được phép. Đây không phải bài kiểm private registry production.

Mục tiêu:

1. Secret giả có mặt **trong đúng RUN** được khai báo.
2. Secret không tự còn lại tại đường **/run/secrets/demo** trong container runtime của image.
3. Build **required=true** không được thành công nếu thiếu secret.
4. Nhận diện điểm giới hạn: script cố ý in/copy secret vẫn có thể làm lộ.

### 12.2. Tạo thư mục và Dockerfile dành riêng cho lab

~~~bash
BUILD_LAB="$(mktemp -d)"
chmod 700 "$BUILD_LAB"
umask 077
printf '%s\n' 'NOT_A_REAL_TOKEN' > "$BUILD_LAB/demo-secret.txt"

cat > "$BUILD_LAB/Dockerfile" <<'DOCKERFILE'
# syntax=docker/dockerfile:1
FROM busybox:1.36
RUN --mount=type=secret,id=demo,required=true \
    sh -ec 'test -s /run/secrets/demo && echo "PASS: temporary build secret exists"'
CMD ["sh", "-ec", "test ! -e /run/secrets/demo && echo PASS:no-runtime-secret-mount"]
DOCKERFILE
~~~

Chỉ có tệp giả trong thư mục này. **RUN** không đọc/in giá trị secret, chỉ kiểm file có nội dung. Trong CI thật vẫn phải review Dockerfile và build scripts vì secret mount không ngăn cố ý exfiltrate.

### 12.3. Positive test: build cấp secret giả

~~~bash
DOCKER_BUILDKIT=1 docker build \
  --secret "id=demo,src=$BUILD_LAB/demo-secret.txt" \
  --tag buildkit-secret-test-002:local \
  "$BUILD_LAB"

docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  buildkit-secret-test-002:local
~~~

**Kỳ vọng:** RUN in PASS tạm thời; container runtime in **PASS:no-runtime-secret-mount**. Điều này chỉ chứng minh BuildKit mount không tự xuất hiện tại runtime. Không khẳng định dữ liệu không thể tồn tại trong một layer/log khác nếu script cố tình sao chép.

### 12.4. Negative test: thiếu required secret

~~~bash
if DOCKER_BUILDKIT=1 docker build \
  --no-cache \
  --tag buildkit-secret-test-002:missing \
  "$BUILD_LAB"; then
  echo "FAIL: missing required secret unexpectedly accepted"
  exit 1
else
  echo "PASS: required secret absence rejected"
fi
~~~

**Kỳ vọng:** Build fail vì thiếu secret. Nếu lỗi do không tải được base image, Docker daemon chưa bật BuildKit hoặc frontend không hỗ trợ, **không** diễn giải là kiểm tra required=true PASS; phải đọc error reason.

### 12.5. Quan sát và cleanup

~~~bash
docker image inspect buildkit-secret-test-002:local \
  --format 'ImageEnv={{json .Config.Env}}'

docker image rm buildkit-secret-test-002:local

printf 'Inspect build lab path before deletion: %s\n' "$BUILD_LAB"
~~~

Không dùng **docker image prune -a**, không xóa cache dùng chung và không đưa secret thật vào báo cáo. Khi sử dụng secret production cần kiểm thêm logs, artifact layers, provenance, signing và quyền của build runner.

## 13. Kubernetes hostPath là đường trên node, không phải laptop

### 13.1. Nguyên lý

~~~mermaid
flowchart LR
    LAP["Developer laptop"] -->|"kubectl HTTPS"| API["Kubernetes API server"]
    API --> NODE["Node kubelet / CRI"]
    NODE --> POD["Pod"]
    NODE --> HP["hostPath trên filesystem node"]
    NODE --> VOL["ConfigMap, Secret, PVC, emptyDir"]
    VOL --> POD
~~~

Kubernetes **hostPath** là đường trên filesystem mà **kubelet của node** nhìn thấy. Không có quy tắc nào tự đồng bộ **$HOME** laptop với **hostPath** chỉ vì developer dùng kubectl.

- **kind** thường đặt node trong Docker container; hostPath trên Pod thuộc node container/mounts của nó.
- **minikube** dùng node VM/container/host tùy driver.
- **Docker Desktop Kubernetes** thường sử dụng node/VM của Desktop.
- **Cluster remote** có filesystem trên node từ xa.

Một số platform có tùy chọn **extraMounts, host folder sharing hoặc file sync** để đưa dữ liệu laptop tới node; đó là một bước cấp quyền bổ sung do platform quản lý, không phải mặc định.

### 13.2. Vì sao hostPath nguy hiểm?

HostPath có thể làm lộ kubelet certificates, node credentials, container runtime socket, host logs hoặc filesystem host. Một số đường khi kết hợp với privilege/host namespaces cho phép container tác động tới node. **Không** dùng hostPath như giải pháp mang kubeconfig/cloud credential laptop vào Pod.

Thay thế:

- **ConfigMap** cho cấu hình không nhạy cảm.
- **Secret**, CSI secret store hoặc workload identity cho thông tin bí mật.
- **emptyDir** cho dữ liệu tạm của Pod.
- **PVC** cho data cần persistent, theo StorageClass/ACL.
- File sync/test input có kiểm soát khi phát triển, không cần cấp toàn bộ host filesystem.

**Pod Security Standards Restricted** không cho phép hostPath trong tập volume types hợp lệ. Khi Pod Security Admission **enforce Restricted** hoạt động, yêu cầu tạo Pod chứa hostPath thường bị từ chối.

## 14. Lab D — Kubernetes: thay hostPath bằng ConfigMap và dry-run chặn hostPath

### 14.1. Điều kiện và phạm vi

Dùng **cluster test/staging**, kubectl và quyền tạo namespace/ConfigMap/Pod. Tên riêng của lab: **dev-share-lab-002**. Nếu namespace đã tồn tại hoặc thuộc người khác, dừng hoặc chọn tên khác và thay mọi manifest/lệnh nhất quán.

Image BusyBox chỉ phục vụ demo, không chứa secret thật. Namespace nên có **Pod Security Admission Restricted** để minh họa negative test; nếu cluster không enforce, ghi rõ điều kiện bị thiếu và không tạo Pod hostPath thật.

### 14.2. Tạo namespace riêng và giới hạn Pod Security

~~~bash
kubectl create namespace dev-share-lab-002

kubectl label namespace dev-share-lab-002 \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace dev-share-lab-002 --show-labels
~~~

**Chỉ làm khi namespace được tạo mới cho lab này.** Không gắn nhãn hạn chế hay thay policy của namespace có workload người khác.

### 14.3. Cung cấp cấu hình giả qua ConfigMap

~~~bash
kubectl -n dev-share-lab-002 create configmap public-demo-config \
  --from-literal=app.conf=MODE-demo

kubectl -n dev-share-lab-002 get configmap public-demo-config
~~~

Bản demo không chứa token; ConfigMap không thích hợp cho credential thật. App muốn đọc config file không cần ServiceAccount có quyền **get configmaps** qua Kubernetes API nếu config đã được kubelet mount theo PodSpec.

### 14.4. Pod non-root mount ConfigMap chỉ đọc

Lưu manifest dưới đây thành **pod-config-002.yaml** trong thư mục lab của người học (không sửa thêm tệp trong repository của module):

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: config-reader-002
  namespace: dev-share-lab-002
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: config
          mountPath: /app-config
          readOnly: true
  volumes:
    - name: config
      configMap:
        name: public-demo-config
        defaultMode: 0444
~~~

~~~bash
kubectl apply --dry-run=server -f pod-config-002.yaml
kubectl apply -f pod-config-002.yaml

kubectl -n dev-share-lab-002 wait \
  --for=condition=Ready pod/config-reader-002 --timeout=120s

kubectl -n dev-share-lab-002 exec config-reader-002 -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test "$(id -g)" = "10001"
    test "$(cat /app-config/app.conf)" = "MODE-demo"
    echo "PASS: approved ConfigMap readable"
  '
~~~

**Kỳ vọng:** Container không root, đọc được config giả, không có hostPath hoặc tự mount ServiceAccount token.

### 14.5. Negative test: không ghi được ConfigMap volume

~~~bash
kubectl -n dev-share-lab-002 exec config-reader-002 -- \
  sh -ec '
    if touch /app-config/unauthorized 2>/dev/null; then
      echo "FAIL: ConfigMap volume unexpectedly writable"
      exit 1
    fi
    echo "PASS: ConfigMap volume is read-only"
  '
~~~

### 14.6. Negative test: Restricted admission từ chối hostPath

Manifest sau **chỉ dùng server-side dry-run**, tuyệt đối không tạo thật. Path giả nằm dưới **/tmp**, không trỏ Docker socket hoặc credential:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-hostpath-002
  namespace: dev-share-lab-002
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: hostdir
          mountPath: /host-data
          readOnly: true
  volumes:
    - name: hostdir
      hostPath:
        path: /tmp/nonexistent-demo-002
        type: DirectoryOrCreate
~~~

Lưu thành **pod-hostpath-denied-002.yaml** rồi chạy:

~~~bash
kubectl apply --dry-run=server -f pod-hostpath-denied-002.yaml
~~~

**Kỳ vọng khi PSA Restricted enforce:** API từ chối hostPath dù mount ghi **readOnly: true**. Server dry-run không tạo thư mục trên node. Nếu server dry-run PASS, **không triển khai Pod thật**; kiểm PSA policy, exemptions và namespace labels, không coi đây là tính năng sandbox hostPath an toàn.

### 14.7. Cleanup

~~~bash
kubectl -n dev-share-lab-002 get pod,configmap

# Chỉ xóa nếu namespace hoàn toàn thuộc riêng lab:
kubectl delete namespace dev-share-lab-002
~~~

## 15. Permission contract cho môi trường phát triển container

### 15.1. Chọn cách chia sẻ theo nhu cầu

| Nhu cầu | Giải pháp phù hợp | Tránh |
| --- | --- | --- |
| Chỉ đọc source | Bind subdirectory read-only | Mount toàn bộ home |
| Ghi artifacts/cache | Output directory riêng/named volume | Cấp rw cho cả workspace |
| Build private dependency | BuildKit secret/SSH RUN ngắn hạn | COPY ~/.ssh hoặc ARG token |
| Chạy Docker build | Daemon/builder chuyên dụng, phân quyền | Mount docker.sock host cho mọi app |
| Chạy Kubernetes client | Identity test trên host, context tường minh | Mang personal kubeconfig/prod vào Pod |
| App cloud API | Workload identity, IAM tối thiểu | Mount cloud profile laptop vào Pod |
| Config application | ConfigMap cho non-secret, Secret/CSI cho secret | Copy .env thực vào OCI layer |
| Dữ liệu Pod local | emptyDir/PVC/ConfigMap phù hợp | hostPath tới node credentials |
| API mock host | Test network endpoint có auth/allowlist | host networking/daemon TCP API mở rộng |

### 15.2. Ví dụ hợp đồng quyền

~~~text
Project: payments-docs
Trust: repo code đã review; third-party dependency vẫn cần kiểm soát
Input mount: ./sample-input -> /workspace/input (ro)
Output mount: named volume riêng -> /workspace/output (rw)
Disallowed: $HOME, ~/.ssh, ~/.kube, ~/.aws, ~/.docker
Disallowed sockets: docker.sock, containerd.sock
Secrets: không cấp trong job test này
Network: none (nếu cần network, phải review destinations)
Linux identity: UID/GID non-root, cap drop ALL, no-new-privileges
Image: pin digest và scan/sign theo policy
Owner: team phát triển và platform security
Recheck: mỗi lần đổi Dev Container Features, Dockerfile hoặc mounts
~~~

Một quyền hợp lệ phải có **mục đích, phạm vi, owner, thời hạn và phương án thu hồi**. “IDE đề nghị bật quyền” không phải bằng chứng nhu cầu nghiệp vụ.

## 16. Công cụ quan sát và tiêu chí nghiệm thu

### 16.1. Kiểm tra cấu hình hiệu lực

~~~bash
# Trên host/daemon được phép quản trị.
docker context show

docker inspect YOUR_CONTAINER \
  --format '{{json .Mounts}}'

docker inspect YOUR_CONTAINER \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}}'

# Trong namespace Kubernetes được phép.
kubectl -n YOUR_NAMESPACE get pod YOUR_POD -o yaml
kubectl -n YOUR_NAMESPACE describe pod YOUR_POD
~~~

**YOUR_CONTAINER/YOUR_NAMESPACE/YOUR_POD** là placeholders. Docker inspect có thể chứa đường dẫn local, env và metadata nhạy cảm; không copy nguyên kết quả vào ticket công khai. Với Compose, review cấu hình render cuối cùng và mọi overrides, không chỉ file chính.

### 16.2. Bảng nghiệm thu lab

| Test | Kết quả mong đợi | Giới hạn kết luận |
| --- | --- | --- |
| Bind public file | Read PASS | Đường input được mount |
| Ghi bind readonly | Ghi FAIL | Quyền mount/FS đang chặn ghi |
| File giả ngoài mount | Không hiện diện | Scope tại path đã kiểm, không phải host isolation tuyệt đối |
| Socket giả không mount | Không thấy socket | Không có IPC tự cấp |
| Socket giả mount readonly | Có thể connect theo quyền Linux phù hợp | Mount readonly không phải API authorization |
| BuildKit RUN required secret | PASS khi có fake secret | Không tự copy secret vào runtime image |
| BuildKit thiếu secret | Build FAIL đúng nguyên nhân | required=true hoạt động |
| K8s ConfigMap volume | Read PASS, ghi FAIL | Mount được cấp đúng; app chưa có RBAC sửa ConfigMap |
| K8s hostPath dry-run Restricted | DENY | PSA scope enforce cho request thử |
| No real credential/socket exposure | Được kiểm cấu hình | Không phải bằng chứng không có khả năng tấn công khác |

Để kết luận một chính sách **được enforce**, kiểm không chỉ manifest mà cả **negative test** và hệ thống thực thi (Docker daemon/CRI/Kubernetes admission). Nếu platform khác Linux Engine hoặc missing PSA, ghi **BLOCKED/UNKNOWN** thay vì gượng ép phép thử PASS bằng cách mở quyền.

## 17. Troubleshooting: lỗi path, permission, socket và credential

| Triệu chứng | Khả năng nguyên nhân | Phương án |
| --- | --- | --- |
| Bind source không tồn tại | Sai path hoặc daemon ở máy khác | Kiểm Docker context và source phía daemon |
| Container không đọc được input | UID/GID, ACL, SELinux, Desktop/WSL mapping | Kiểm owner/mount options, không chmod 777 |
| :ro vẫn lộ dữ liệu | Container có quyền đọc source | Giảm scope, không mount credential |
| Docker CLI permission denied | Docker socket/group/daemon permissions | Không chmod 666 socket; thiết kế builder riêng |
| docker.sock:ro vẫn điều khiển được daemon | Socket là IPC API endpoint | Bỏ socket mount, dùng dịch vụ quyền hẹp |
| SSH agent không hoạt động | Socket path/UID/agent policy/known_hosts | Kiểm identity, không copy private key vào image |
| BuildKit secret thiếu | ID sai, CLI không cấp --secret, frontend chưa hỗ trợ | Dùng required=true, kiểm build logs |
| Secret lộ trong image/log | Dockerfile/script copy hoặc echo | Rotate credential và sửa build script |
| Container chạy nhầm cluster | Kubeconfig current-context ngoài ý định | Dùng identity test/context cụ thể |
| Docker Desktop không map path | File sharing/backend permissions | Dùng path thuộc shared scope nhỏ nhất |
| WSL /mnt/c quyền khác /home | Windows ACL/DrvFs integration | Dùng path và identity phù hợp, test cụ thể |
| K8s hostPath không thấy laptop file | hostPath thuộc node | Dùng ConfigMap/PVC hoặc file sync được duyệt |
| HostPath bị PSA reject | Restricted hoạt động | Giữ chính sách, dùng volume được phép |
| Host localhost không kết nối | Khác network namespace; host.docker.internal không hỗ trợ | Điều tra DNS/service và auth riêng |
| Unix socket giả không connect | Rootless/UID mapping hoặc socket perms | Ghi không tương thích; không mở Docker socket thật |

Quy trình xử lý: **(1)** xác nhận Docker context/cluster; **(2)** đọc mounts/PodSpec hiệu lực; **(3)** phân biệt path sai và quyền file; **(4)** xác định tài nguyên là socket, token hay file; **(5)** kiểm UID/GID/network; **(6)** sửa tối thiểu và test lại **cả dương lẫn âm**. Không mở privileged, host networking hoặc chmod toàn bộ thư mục chỉ để hết lỗi.

## 18. Giám sát và runbook khi thông tin xác thực bị chia sẻ nhầm

### 18.1. Tín hiệu cần theo dõi

- Dev Container/Compose mới mount **$HOME**, **.ssh**, **.kube**, **.aws**, Docker socket hoặc containerd socket.
- Build log/history/provenance chứa biến có tên token/key hoặc đầu ra từ script in secret.
- Docker daemon xuất hiện container/mount/network không khớp hoạt động developer.
- Cloud API hoặc Kubernetes API được gọi từ identity developer vào giờ/địa chỉ bất thường.
- SSH agent sử dụng identity production ở project test.
- Registry push/tag/signature thay đổi bất thường sau build local.
- Pod có hostPath/privileged hoặc ServiceAccount quyền cao xuất hiện trong namespace ứng dụng.
- Kubernetes Pod hoặc Dev Container bắt đầu gọi node-local/metadata endpoint ngoài nhu cầu.

Ghi **source category**, container/Pod UID, context, image digest, mount target/mode, policy version và timestamp; không ghi raw private keys, bearer token hoặc secret values vào log thường.

### 18.2. Runbook sự cố

**Tình huống:** Repository chưa review có Dev Container forward SSH agent, mount Docker socket và đưa cloud token vào env. Sau một package postinstall, phát hiện hành vi registry/cloud bất thường.

1. **Khoanh vùng:** Dừng session/container/build theo quy trình IR, hạn egress và giữ chứng cứ cần thiết.
2. **Inventory quyền đã cấp:** Docker context/daemon, socket mounts, bind directories, SSH agent, kubeconfig, cloud/registry credentials và CI tokens.
3. **Đánh giá host/daemon:** Nếu socket Docker bị lộ, rà containers/images/volumes/networks và host files có thể bị mount/ghi; trên Desktop rà cả VM/shared folders.
4. **Đánh giá credentials:** Phân biệt file secret có thể bị đọc/copy với agent socket chỉ cho phép signing/auth; cả hai đều có thể gây hậu quả.
5. **Thu hồi/rotate:** Cloud keys, kube tokens/certificates, registry login, Git/package tokens và SSH credentials theo mức rủi ro; vô hiệu session bị chiếm.
6. **Kiểm API audit:** Cloud IAM events, Kubernetes audit/RBAC, Git/SSH operations, registry pushes, image signatures, CI workflow changes.
7. **Khôi phục:** Rebuild container từ image/source digest đã verify; không reuse cache/artifact nghi ngờ. Dùng runner/VM sạch, mounts tối thiểu.
8. **Xác minh lại:** Test không còn host/secret mounts sai, credentials cũ mất hiệu lực, Docker daemon/runtime không còn object lạ; kiểm service SLO.
9. **Ngăn tái diễn:** Lint Dev Container/Compose, policy chặn privileged/socket mounts, review scripts, tách release signing khỏi PR jobs và training.

**Không chỉ docker rm rồi kết luận an toàn.** Credential đã bị copy hoặc daemon đã bị dùng để thay host có thể tồn tại ảnh hưởng sau khi container bị xóa.

## 19. Checklist bảo vệ môi trường lập trình container

### Source, image và build

- [ ] Image pin digest, scan CVE, SBOM, signature/provenance theo risk profile.
- [ ] Review Dockerfile, Dev Container Features, package hooks, postCreate scripts và IDE tasks.
- [ ] Untrusted PR chạy trong runner/VM riêng, không nhận release keys hoặc cloud admin credentials.
- [ ] Không COPY private key, kubeconfig, .env thật vào image/layers.
- [ ] BuildKit secrets/SSH mounts chỉ cấp đúng RUN cần thiết với identity nhỏ nhất.

### Filesystem và mounts

- [ ] Bind mount chỉ đúng file/thư mục cần, input readonly khi phù hợp.
- [ ] Output/cache ở volume/thư mục riêng có owner/retention.
- [ ] Không mount toàn bộ home, root filesystem hay các credential directories.
- [ ] Đã xác định source path thuộc daemon host/VM/node nào.
- [ ] UID/GID, ACL, SELinux, rootless/WSL mapping được kiểm với phép thử thật.
- [ ] Không lấy readonly làm bằng chứng secret không thể bị đọc.
- [ ] Không có symlink/source path hoặc mount override vô tình mở rộng scope.

### Sockets và identities

- [ ] Không mount Docker/containerd socket vào app hoặc code chưa được trust.
- [ ] Không coi docker.sock:ro là quyền Docker API chỉ đọc.
- [ ] Không mở Docker TCP API không TLS/mTLS, firewall và authentication.
- [ ] SSH agent hạn scope/thời gian; dùng deploy key phù hợp, known_hosts tin cậy.
- [ ] Cloud/kubeconfig/registry credentials tách theo môi trường, token ngắn hạn và có quy trình revoke.
- [ ] Kubernetes Pod dùng ServiceAccount/RBAC tối thiểu, không copy kubeconfig laptop.
- [ ] Pod Security Restricted ngăn hostPath/privileged trái chính sách.
- [ ] NetworkPolicy/host firewall/metadata protection được kiểm riêng.

### Validation và vận hành

- [ ] Positive test đọc/ghi đúng nơi cần.
- [ ] Negative test ghi readonly, file ngoài scope, BuildKit thiếu required secret và hostPath dry-run đạt kết quả.
- [ ] Lab Unix socket dùng endpoint giả, **không** dùng Docker socket thật.
- [ ] Mounts/PodSpec hiệu lực được đọc lại, không chỉ tin tên file cấu hình.
- [ ] Có audit thay mounts/daemon contexts/identity forwarding và action bất thường.
- [ ] Có owner, review/expiry cho ngoại lệ quyền cao.
- [ ] Có runbook đóng session, điều tra daemon/host và revoke credentials.
- [ ] Nếu platform không hỗ trợ test, ghi BLOCKED/UNKNOWN thay vì nới bảo mật để PASS.

## 20. Bài tập tình huống và tiêu chí nghiệm thu

Một nhóm phát triển trên Windows + WSL2 + Docker Desktop dùng Dev Container:

- Mount **/mnt/c/Users/developer** vào **/host-home:ro**.
- Mount **/var/run/docker.sock:/var/run/docker.sock:ro**.
- Forward **SSH_AUTH_SOCK**, truyền **CLOUD_ACCESS_KEY** qua env và **ARG NPM_TOKEN** khi build.
- Chạy **postCreateCommand** từ repository mới clone chưa review.
- Đưa **~/.kube/config** với current-context có lúc là production vào container.
- Dùng kind local cluster và nghĩ hostPath luôn chỉ thư mục laptop.

Một developer muốn sửa bằng **user: 10001** và **read_only: true**; developer khác đề xuất **privileged: true** để bỏ lỗi permission.

### Bài tập

1. Vẽ trust boundaries giữa Windows, WSL, Docker Desktop VM, daemon, container, SSH agent, cloud và Kubernetes API.
2. Giải thích vì sao home:ro vẫn nguy hiểm nếu chứa credential.
3. Giải thích vì sao docker.sock:ro không làm Docker API thành read-only.
4. Thiết kế mount allowlist chỉ cho source con, output volume riêng; nêu UID/GID và ACL.
5. Đề xuất BuildKit secrets/SSH mount thay cho ARG, ENV và COPY private key; nêu giới hạn khi build script độc hại.
6. Thiết kế test dương/âm như Lab A nhưng không dùng file thật.
7. Dùng Lab B để giải thích socket semantics mà không truy cập daemon thật.
8. Thiết kế CI/Dev Container policy review postCreateCommand, Features, package hooks và image digest.
9. Giải thích vì sao kubeconfig production cần thay bằng test identity/ServiceAccount.
10. Đề xuất Kubernetes ConfigMap/PVC/Secret thay hostPath và negative dry-run theo PSA Restricted.
11. Lập runbook nếu postinstall script đã dùng SSH agent/cloud identity hoặc Docker socket.
12. Đề xuất monitoring, credential rotation, audit và ngoại lệ có owner/expiry.

### Rubric

| Tiêu chí | Bằng chứng |
| --- | --- |
| Mount scope | Chỉ đường cần thiết; phân biệt readonly và confidentiality |
| Socket authority | Hiểu Docker API/SSH agent và khả năng điều khiển |
| Secrets | BuildKit secret/SSH mount, không nhúng token trong layers |
| Platform | Phân biệt WSL/Desktop VM/daemon remote/Kubernetes node |
| Kubernetes | hostPath node, Pod Security, ServiceAccount/RBAC |
| Testing | Có phép thử dương/âm không dùng secret hay socket thật |
| Supply chain | Review scripts, digest, scanner/SBOM/signing |
| Operations | Monitoring, IR, rotation và rollback có owner |

### Câu hỏi tự kiểm tra

1. Bind mount readonly có ngăn process đọc và gửi nội dung file đã mount ra ngoài không?
2. Unix socket khác file text ở khía cạnh quyền nào?
3. Vì sao docker.sock:ro vẫn có thể cho quyền quản trị daemon?
4. Docker group trên Linux rootful có được xem là nhóm ít quyền không?
5. Rootless Docker giảm những rủi ro nào và không bảo vệ được điều gì?
6. Vì sao bind source của Docker context remote không mặc định là path laptop?
7. Docker Desktop/WSL filesystem mapping ảnh hưởng đến UID/GID thế nào?
8. Mount SSH agent có nhất thiết copy private key bytes không? Rủi ro còn lại là gì?
9. Vì sao cần known_hosts đáng tin và identity SSH nhỏ quyền?
10. Tại sao ARG và ENV không phải cơ chế truyền build secret an toàn?
11. BuildKit required secret khác việc lưu secret vào image layer thế nào?
12. Vì sao một script RUN độc hại vẫn có thể lấy secret mà BuildKit cấp?
13. Kubeconfig có thể chứa những phương thức xác thực nào?
14. Kubernetes hostPath có mặc nhiên là thư mục máy chạy kubectl không?
15. Pod Security Restricted chặn loại mount nào trong tình huống này?
16. Mount ConfigMap có tự cấp quyền Kubernetes API patch ConfigMap cho Pod không?
17. Khi ngắt Docker socket, những credential khác có thể đã bị lộ cần xử lý gì?
18. Tại sao xóa container sau sự cố chưa đủ để kết luận host/cloud/cluster đã an toàn?

## 21. Tài liệu đối chiếu và ghi nhớ

**Tài liệu chính thức để kiểm tra cú pháp và hành vi theo phiên bản:**

- Docker — Bind mounts: https://docs.docker.com/engine/storage/bind-mounts/
- Docker — Volumes: https://docs.docker.com/engine/storage/volumes/
- Docker — Build secrets: https://docs.docker.com/build/building/secrets/
- Docker — SSH mounts: https://docs.docker.com/build/building/secrets/#ssh-mounts
- Docker — Protect the daemon socket: https://docs.docker.com/engine/security/protect-access/
- Docker — Rootless mode: https://docs.docker.com/engine/security/rootless/
- Docker Desktop — File sharing/settings: https://docs.docker.com/desktop/settings-and-maintenance/settings/
- Dev Containers specification: https://containers.dev/
- VS Code — Dev Containers: https://code.visualstudio.com/docs/devcontainers/containers
- Kubernetes — Volumes/hostPath: https://kubernetes.io/docs/concepts/storage/volumes/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Service Accounts: https://kubernetes.io/docs/concepts/security/service-accounts/
- Kubernetes — Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes — Container security context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/

### Ghi nhớ

- **Mount scope quan trọng hơn một cờ readonly:** chỉ chia sẻ dữ liệu đủ nhu cầu; readonly không ngăn việc đọc/copy secret.
- **Unix socket là khả năng dùng API.** Docker socket :ro vẫn là đường rất nhạy cảm nếu process có thể connect.
- **SSH agent forwarding không chuyển private key file nhưng chuyển quyền yêu cầu ký.**
- **BuildKit secret mount giúp tránh tự động ghi secret vào image**, không bảo vệ secret khỏi script RUN độc hại.
- **Kubeconfig/cloud profile của developer không phải credential nên cho Pod/app không tin cậy.**
- **Docker path được hiểu ở daemon host/VM**, còn **Kubernetes hostPath là node filesystem**; không mặc định là laptop.
- **UID/GID, Pod Security, RBAC, NetworkPolicy, image scan/SBOM/signatures và audit** là các lớp bổ sung cho hạn chế mount.
- **Kiểm thử dương và âm phải dùng dữ liệu giả**, có owner/rollback và không chuyển sang privileged chỉ để kết quả PASS.
