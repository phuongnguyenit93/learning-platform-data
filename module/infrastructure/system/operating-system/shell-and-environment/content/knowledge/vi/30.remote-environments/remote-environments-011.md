# Phân biệt môi trường máy chủ, container và ứng dụng bên trong

Một lệnh `echo $PATH` có thể cho ba kết quả khác nhau khi chạy trong terminal của máy chủ, trong shell được mở bằng `docker exec` và trong tiến trình ứng dụng đang phục vụ request. Cùng một dự án, cùng một tên lệnh nhưng **khác process, namespace, filesystem view, working directory, environment và quyền truy cập** có thể dẫn đến các hành vi rất khác nhau. Hiểu được **“tôi đang ở môi trường nào?”** là điều kiện để tự động hóa đáng tin cậy, đặc biệt với SSH, container, CI và hệ thống từ xa.

Bài **“Phân biệt môi trường máy chủ, container và ứng dụng bên trong”** thuộc chương **Môi trường từ xa**, module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng tới làm chủ shell, đường dẫn, quoting, biến môi trường, I/O, pipeline, mã thoát, script, tiến trình và PATH; phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Bài này tập trung vào các **ranh giới môi trường khi một ứng dụng chạy trong container trên host hoặc máy ảo**, không giới hạn ở một ngôn ngữ lập trình hay một sản phẩm orchestration.

**Sau khi học, bạn có thể:**

- Phân biệt **host OS**, **container runtime**, **container**, **tiến trình ứng dụng** và **shell dùng để chẩn đoán**.
- Giải thích vì sao `PATH`, biến môi trường, working directory, PID, hostname, địa chỉ IP và đường dẫn nhìn thấy bên trong có thể khác bên ngoài.
- Phân biệt **container image**, **container instance**, **volume/bind mount**, cấu hình chạy và dữ liệu do ứng dụng tạo.
- Hiểu các lớp Linux namespaces, cgroups, capabilities, UID/GID và điểm khác giữa cô lập tài nguyên với bảo mật thực sự.
- Dùng SSH, Docker và Kubernetes để **quan sát đúng context** mà không suy rằng mọi terminal đều có cùng environment.
- Phân tích đường đi của request từ cổng host, container network tới cổng ứng dụng.
- Xác định cấu hình từ shell/SSH, container spec, entrypoint và environment thực tế trong **đúng tiến trình**.
- Chẩn đoán “chạy được trên host nhưng không chạy trong container”, “shell thấy biến nhưng app không thấy”, “file đã sửa mà ứng dụng không cập nhật”.
- Nhận ra giới hạn của `docker exec`, `kubectl exec`, shell profile, quyền root trong container và mounted secrets.
- Thực hiện các phép kiểm tra **chỉ đọc** và biết khi nào cần quyền/ủy quyền rõ ràng trước thao tác thay đổi.
- Thiết kế script tự động hóa có context, identity, status, output và rollback được công bố.

## 1. Ba lớp môi trường khác nhau là gì?

Trong mô hình cơ bản, có ba đối tượng cần phân biệt:

1. **Máy chủ (host):** hệ điều hành và nền tảng cung cấp tài nguyên thực tế: CPU, RAM, kernel, network interfaces, disk, account, policy và runtime.
2. **Container:** một hoặc nhiều tiến trình chạy với **những góc nhìn được cô lập ở mức độ nhất định** về filesystem, network, PID, hostname và tài nguyên, theo cấu hình runtime. Với Linux containers thông dụng, container chia sẻ **kernel của host Linux/VM** chứ không tự mang kernel riêng.
3. **Ứng dụng trong container:** process cụ thể đang chạy code nghiệp vụ; nó có environment, current working directory, arguments, user credentials, open file descriptors, lifetime và cấu hình application riêng.

Một shell mở bằng `docker exec` hoặc `kubectl exec` có thể là **process khác nằm trong cùng container**, chứ **không phải chính process ứng dụng**. Vì vậy thông tin từ shell có ích nhưng không phải lúc nào cũng phản ánh y hệt ứng dụng.

### 1.1. Sơ đồ tư duy

~~~text
Physical machine / cloud VM / node (HOST)
  |
  +-- Host kernel, filesystem, processes, networks, users, policies
  |
  +-- Container runtime / orchestration agent
        |
        +-- Container A
        |    +-- Container filesystem view + mounted files
        |    +-- Container network/PID/user context as configured
        |    +-- PID 1 / entrypoint process
        |         +-- Application process (may be PID 1 itself)
        |    +-- Optional diagnostic shell process
        |
        +-- Container B
             +-- Separate filesystem/process context
             +-- Another application / sidecar (if configured)
~~~

Trong Docker Desktop trên macOS/Windows, “host của Linux container” ở mức kernel có thể là **một máy ảo Linux** do Docker Desktop quản lý, không phải kernel Windows/macOS trực tiếp. Trong Kubernetes, một **Pod** có thể chứa nhiều containers cùng chia sẻ network namespace và một số resource; sơ đồ trên chỉ là trường hợp đơn giản.

### 1.2. Một hệ thống có hơn một tầng host

~~~text
Laptop người dùng
   |
   +-- SSH -> remote Linux VM
          |
          +-- Container runtime -> Linux container
                 |
                 +-- Application process
~~~

Khi người vận hành nói “ở host”, phải hỏi **host nào**: laptop, máy ảo được SSH vào, node Kubernetes, hay VM Linux làm nền cho Docker Desktop. Tên “host” luôn tương đối với **tầng đang xét**.

### 1.3. “Môi trường” là tổ hợp nhiều thứ

Không có một biến tên `ENVIRONMENT` chứa toàn bộ thực tế. Một process có:

| Thành phần | Ví dụ |
| --- | --- |
| Executable và arguments | `/usr/local/bin/server --port 8080` |
| Process environment | `PORT=8080`, `PATH=...` |
| Current working directory | `/app` |
| Filesystem/mount view | `/app`, `/data`, `/run/secrets` |
| Network namespace | IP interfaces, routing, loopback |
| Process/IPC namespace | PID visible, shared memory |
| User identity/permission | UID/GID, Windows token, capabilities |
| Resource constraints | CPU/memory limits, open file limits |
| Runtime/language configuration | JVM options, Python venv, app settings |
| Security policy | SELinux/AppArmor/seccomp, ACLs, orchestrator policies |

Một lời chẩn đoán “cấu hình môi trường sai” sẽ hữu ích hơn nếu nói rõ **thành phần nào, context nào và process nào**.

## 2. Host: máy thật, máy ảo và node

Trong lĩnh vực hệ điều hành, host là môi trường quản lý tài nguyên và tạo container/process. Nó có thể là **bare metal**, một **virtual machine**, hay một **node** trong hệ phân tán.

### 2.1. Host không nhất thiết là laptop đang gõ lệnh

~~~text
Local terminal     SSH session       Container exec shell
on laptop      ->  on remote VM   ->  inside container
~~~

Ba cửa sổ có thể hiển thị prompt gần giống nhau nhưng các lệnh `pwd`, `hostname`, `id`, `$HOME`, `PATH` và các file có thể khác hẳn. Terminal là **giao diện**, không chứng minh địa điểm thực thi.

### 2.2. Host OS quản lý gì?

- Kernel và các system calls được cấp cho process.
- Filesystem/device drivers, networking stack và resource scheduling.
- Accounts, groups, security policies, privileges.
- Các process không nằm trong container và các process container được host quản lý.
- Container runtime và các dịch vụ launcher/scheduler khi có cài đặt.

Một container không tự thay thế quyền của host administrator. Khi sửa tệp host hoặc thay service config, cần xác định chính xác vị trí và quyền; **không dùng sudo hoặc quyền root như giải pháp mặc định cho sai môi trường**.

### 2.3. Virtual machine khác container

| Góc nhìn | Máy ảo (VM) | Linux container thông dụng |
| --- | --- | --- |
| Kernel | VM thường có kernel guest riêng | Chia sẻ kernel Linux host/VM |
| OS userland | Tách trong guest OS | Tách theo filesystem image và namespaces |
| Đơn vị chạy | Guest OS với các process/services | Nhóm process dưới container runtime |
| Cô lập | Hypervisor và VM boundary | Namespaces/cgroups/security policy |
| Boot/entrypoint | OS boot + services | Process entrypoint/container init |
| Chi phí vận hành | Thường cao hơn về tài nguyên/boot | Thường gọn hơn, nhưng không phải luôn |

Không suy container “không an toàn” hoặc VM “luôn an toàn”: độ an toàn phụ thuộc cấu hình, kernel, runtime, privileges, mounts, vulnerability và cách vận hành.

### 2.4. Từ host thấy process nào?

Trong mô hình Linux PID namespaces thường dùng, host có thể nhìn thấy process container dưới **host PID**, còn bên trong container process đó có thể mang **PID khác**. Host và container không cần nhất trí một con số PID.

### 2.5. “Restart host” có phạm vi rất rộng

Restart host/VM có thể làm dừng nhiều containers/services, khác với restart một container hoặc một application process. Khi chẩn đoán, chọn hành động với **phạm vi hẹp nhất được phép**, bắt đầu từ các phép quan sát chỉ đọc.

## 3. Container: cô lập process, không phải máy ảo thu nhỏ

Linux container thông dụng dựa trên các cơ chế như namespaces, cgroups, mount layers, security settings và runtime. Nó chủ yếu là **một cách chạy các tiến trình với ranh giới tài nguyên và góc nhìn**.

### 3.1. Container image khác container instance

- **Image:** bản mô tả các filesystem layers và metadata/defaults (ví dụ executable, entrypoint, env defaults).
- **Container instance:** tiến trình/thực thể được tạo từ image với cấu hình cụ thể tại runtime, bao gồm network, mounts, env overrides, resource limits và state.
- **Application:** process chạy trong instance đó; có thể là chương trình chính hoặc child được entrypoint tạo.

Hai instances từ **cùng một image** có thể nhận environment, volume và cổng khác nhau; vì vậy chúng chạy khác nhau dù source image giống nhau.

### 3.2. Image mặc định không là environment runtime cuối cùng

~~~text
Image defaults (e.g. ENV MODE=summary)
   |
   +-- runtime configuration overrides (e.g. MODE=verbose)
         |
         +-- entrypoint/wrapper may transform environment
               |
               +-- application receives process environment
~~~

Một biến trong Dockerfile `ENV` không bảo đảm application đang đọc giá trị đó: launcher có thể override, entrypoint có thể sửa, application có thể dùng config file hoặc CLI flags ưu tiên hơn.

### 3.3. Không phải mọi container có shell

Một image “distroless” hoặc rất tối giản có thể không chứa `/bin/sh`, `bash`, `ls`, `ps` hay package manager. `docker exec container sh` báo không tìm thấy shell **không có nghĩa container hỏng**. Có thể cần observability, debug image hoặc cơ chế được tổ chức phê duyệt.

### 3.4. Container không bắt buộc cô lập mọi namespace

Runtime có thể cấu hình container dùng host network, host PID namespace, privileged mode hoặc mount nhiều tài nguyên host. Mức cô lập thay đổi theo configuration; không thể suy từ nhãn “container” rằng luôn có filesystem/network/process namespace tách hoàn toàn.

### 3.5. Container restart thường không sửa image

Sửa file trong writable layer của một instance có thể biến mất khi instance bị **recreate**, dù vẫn tồn tại sau một số lần restart của chính instance đó. Muốn cấu hình/dữ liệu bền vững, cần xác định đúng trách nhiệm giữa image, declarative runtime config, volume, external store và application state.

## 4. Ứng dụng bên trong: process mới là đơn vị nhận environment

Trong một container, ứng dụng có thể là process PID 1 hoặc là child của shell/wrapper/supervisor.

~~~text
Container
  |
  +-- PID 1: /entrypoint.sh
        |
        +-- PID 7: language runtime (application)
              |
              +-- worker process
~~~

Các PID ở đây chỉ **minh họa**, không phải giá trị thật hoặc cố định.

### 4.1. Mỗi process có environment riêng

Khi ứng dụng được tạo, nó thường nhận một **bản sao environment từ launcher** cộng các override. Sửa `export PORT=9000` trong một shell chẩn đoán được tạo **sau khi app đã chạy** không cập nhật environment của app đang hoạt động.

### 4.2. App có thể tự ghi đè hoặc không đọc environment

Một ứng dụng có thể đọc `PORT` lúc startup, ưu tiên `--port` hơn env, hoặc đọc cấu hình từ file/server. Có ứng dụng đọc file mỗi request, có ứng dụng chỉ đọc một lần. Vì vậy “env đã đúng” không đủ để xác nhận **effective application config**.

### 4.3. Process PID 1 có trách nhiệm đặc biệt

Trong Linux container, PID 1 có cách nhận signal và thu hồi zombie processes cần được chú ý. Nếu shell wrapper không forward SIGTERM hoặc không dùng `exec` khi thích hợp, ứng dụng có thể không nhận tín hiệu dừng đúng cách.

### 4.4. Console output không phải mọi nguồn log

Ứng dụng có thể ghi stdout/stderr, file trong container, journald, socket hoặc remote telemetry. `docker logs` thường phản ánh luồng của container được runtime thu thập; không đảm bảo mọi log nội bộ/sidecar đều xuất hiện ở đó.

### 4.5. “Application healthy” khác “container running”

Container process còn sống chưa chắc application xử lý request thành công. Cần application-level health checks, readiness/liveness (khi có), mã thoát, metric và test nghiệp vụ tùy trường hợp.

## 5. Bảng so sánh host, container và process ứng dụng

| Câu hỏi | Host / node | Container instance | Application process |
| --- | --- | --- | --- |
| Kernel Linux | Sở hữu/chạy kernel host | Thường dùng cùng kernel | Gọi kernel qua API/ABI |
| Filesystem nhìn thấy | Góc nhìn root/mount của host | Root filesystem và mounts do runtime cấp | Dùng filesystem view của mount namespace hiện tại |
| `PATH` | Của một process host cụ thể | Runtime/image cấp mặc định cho process container | Giá trị mà launcher/app thực nhận |
| Environment | Không có một bộ env chung cho mọi process | Spec/image/runtime cung cấp khi tạo process | Một map biến riêng theo process |
| Current working directory | Riêng từng process | `WORKDIR`/runtime có thể đặt giá trị mặc định | CWD thực lúc thực thi, có thể thay đổi |
| PID | PID trong namespace của host | PID theo namespace container khi tách | Có PID riêng trong namespace liên quan |
| Network loopback | `127.0.0.1` của host namespace | Loopback của container namespace nếu tách | Dùng network namespace mà app được gán |
| Ports | Listener host, published port, firewall | Container listener và port mapping | App có bind socket hay không |
| Hostname | Hostname namespace/process host | Có thể đặt hostname riêng | Giá trị nhìn thấy từ namespace |
| Quyền | Account, groups, policy của process host | UID/GID/capability/namespace policy cấu hình | Credentials/ACL thực của process |
| Bộ nhớ/CPU | Tài nguyên node và policy | Có thể bị cgroups/resource limits | App sử dụng tài nguyên trong giới hạn |
| Persistence | Disk/host mount theo policy | Writable layer và volumes | State trong memory/files/database |
| Vòng đời | OS/node/service lifetime | Runtime/orchestrator quản lý instance | Entry point, supervisor, signal, exit |

**Quan trọng:** bảng trên nêu một cấu hình container Linux thông dụng, **không khẳng định** mọi runtime đều tách tất cả namespace hoặc host có một `PATH`/`HOME` duy nhất.

### 5.1. Một câu chẩn đoán tốt

Thay vì: “PATH sai”.

Hãy nói: “Shell SSH trên node thấy `/usr/local/bin`, nhưng process ứng dụng trong container instance A không có directory đó trong `PATH`; cần kiểm tra image/runtime config và startup script của chính app.”

Câu thứ hai chỉ rõ **scope**, **nguồn dữ liệu**, **đối tượng bị ảnh hưởng** và **hướng kiểm chứng**.

### 5.2. Không lấy biến môi trường để chứng minh kernel hay quyền

`HOSTNAME`, `USER`, `HOME` và `PATH` là dữ liệu trong process. Chúng có thể được chỉnh, còn identity/security context được OS quản lý riêng. Trong container, tên hostname được runtime cấp cũng không chứng minh node vật lý.

## 6. Shell host, shell container và shell ứng dụng là ba ngữ cảnh

Hãy phân biệt người điều khiển *terminal* với process thực thi *command*.

~~~text
Bạn gõ trong terminal local
   |
   +-- Local shell -> local command
   |
   +-- ssh user@remote -> remote shell/command
   |
   +-- docker exec <container> <program> -> new process in container context
   |
   +-- kubectl exec <pod> -c <container> -- <program>
   |                      -> new process in selected container
   |
   +-- Application process đã chạy -> có state riêng
~~~

### 6.1. Ví dụ chỉ đọc từ Bash trên host

~~~bash
# Các lệnh chỉ đọc của shell hiện tại; không dùng làm bằng chứng cho app khác.
printf 'Host shell PID=%s\n' "$$"
printf 'Shell PATH=%s\n' "$PATH"
printf 'Working dir=%s\n' "$PWD"
id
uname -s
~~~

Chúng mô tả **process shell đang chạy**, không phải application container. `uname -s` trong Linux container thường vẫn trả Linux vì cùng kernel; đó không phải dấu hiệu bạn đang ở host.

### 6.2. SSH vào node khác với exec vào container

`ssh user@remote` chạy một remote process trong môi trường tài khoản/launcher SSH server. `docker exec` tạo thêm process nằm trong context của container. Nếu node remote chạy container, SSH **không tự đi vào container**.

### 6.3. Shell profile không tự áp cho mọi application

Tài khoản SSH tương tác có thể nạp `~/.bashrc`, còn Docker entrypoint có thể chạy trực tiếp executable, hoặc service không chạy login shell. Vì vậy một biến trong profile **không mặc nhiên có mặt** trong app process.

### 6.4. Một shell mới có thể không có lệnh ứng dụng

Image không chứa Bash, `curl` hay `ps` thì không dùng được các lệnh đó trong container. Việc cài debug tool vào container production có thể thay đổi state và tạo rủi ro; ưu tiên log, metrics, exec của chương trình có sẵn hoặc debug process/container được tổ chức phê duyệt.

## 7. Docker run, exec, inspect, logs: câu hỏi nào được trả lời?

Các ví dụ Docker dưới đây **chỉ là mẫu cú pháp**, không yêu cầu chạy trên máy production. Cần chọn đúng Docker context/daemon, có quyền và kiểm tra target trước khi truy vấn. Một số lệnh đọc metadata có thể làm lộ cấu hình hoặc secrets trong log, nên dùng ở môi trường được phép.

| Tác vụ | Mẫu lệnh | Ý nghĩa |
| --- | --- | --- |
| Xem context đang chọn | `docker context show` | Docker CLI đang kết nối daemon/context nào |
| Xem container đang chạy | `docker ps` | Trạng thái/ID/names từ daemon đang chọn |
| Xem metadata container | `docker inspect CONTAINER` | Cấu hình/runtime metadata, có thể nhạy cảm |
| Xem log được runtime thu | `docker logs CONTAINER` | Luồng log được thu thập theo logging driver |
| Tạo **process mới** để kiểm tra | `docker exec CONTAINER env` | Environment của process exec mới |
| Tạo instance mới từ image | `docker run IMAGE ...` | Tác vụ thay đổi, không là lệnh chẩn đoán chỉ đọc |
| Đổi cấu hình/khởi động lại | `docker restart CONTAINER` | Tác vụ thay đổi vòng đời, cần ủy quyền |

### 7.1. Docker exec không phải “đăng nhập vào app đang chạy”

~~~bash
# Chỉ ví dụ, không thực thi nếu thiếu quyền Docker:
# docker exec my-container sh -c 'pwd; printf "%s\n" "$PATH"'
~~~

Lệnh trên mở **process sh mới** trong container. Nó không đọc trực tiếp environment live hoặc current working directory riêng của application process. Nếu `sh` không có trong image, lệnh không chạy.

### 7.2. exec chạy process với environment nào?

Với Docker container thông dụng, `docker exec` tạo process mới trong context container với environment từ container config và có thể nhận override qua `-e`, **không tự sao chép mọi thay đổi runtime bên trong PID 1**. Nếu application đổi biến trong bộ nhớ process của nó, shell exec không nhất thiết thấy điều đó.

### 7.3. Metadata cũng không đồng nghĩa effective application config

`docker inspect` có thể cho environment, mount, network và process configuration khi container được tạo. Nhưng app có thể dùng flags, config file, remote config, runtime state hoặc đã biến đổi environment sau startup. **Spec đúng chưa chắc app đã áp dụng đúng**.

### 7.4. Docker logs có giới hạn quan sát

Một app ghi vào file bên trong container mà không forward ra stdout/stderr sẽ không nhất thiết xuất hiện trong `docker logs`. Nếu logging driver hỗ trợ cơ chế khác, kết quả còn phụ thuộc runtime config. Phải biết app log sink và sidecar/agent nếu có.

### 7.5. Docker daemon/context có thể điều khiển host khác

Trên máy phát triển, CLI `docker` có thể trỏ tới Docker Desktop VM, Docker remote host hoặc context khác. Trước khi thao tác nhạy cảm, xác nhận daemon/context và container ID, không suy cứ mở terminal local là tác động local.

## 8. Environment: biến được đặt ở đâu và được đọc khi nào?

Ví dụ một ứng dụng mong chờ `APP_MODE=production`:

~~~text
Developer local shell: APP_MODE=debug
        |
        +-- Docker CLI / compose / orchestration manifest
              |
              +-- Container spec: APP_MODE=production
                    |
                    +-- Entrypoint process receives production
                          |
                          +-- Application may receive production
                                |
                                +-- App may prefer --mode or config file
~~~

Điểm cần xác minh không phải “biến APP_MODE có ở laptop không?”, mà là **process ứng dụng thực nhận gì và hợp đồng ưu tiên cấu hình của nó là gì?**

### 8.1. Dockerfile ENV chỉ cung cấp default

Một image có thể khai báo:

~~~dockerfile
# Ví dụ minh họa thiết kế image; không build ở bài lab.
ENV APP_MODE=summary
WORKDIR /app
~~~

Khi container được tạo, runtime có thể override `APP_MODE`; entrypoint có thể chỉnh tiếp. `WORKDIR` giúp xác định working directory mặc định nhưng ứng dụng vẫn có thể gọi `chdir`/được launcher đặt cwd khác.

### 8.2. Runtime environment khác shell variable local

~~~bash
# Mẫu lệnh chỉ minh họa, không chạy khi chưa có image đáng tin:
# docker run --rm --env APP_MODE=production IMAGE
~~~

Lệnh này thể hiện **cấp environment lúc tạo container**. Việc trên host có biến `APP_MODE` không tự bảo đảm container nhận nó; các hình thức `--env APP_MODE` (copy từ client env, nếu runtime hỗ trợ) và `--env APP_MODE=value` (gán rõ) có semantics khác và cần xác minh CLI version.

### 8.3. Shell diagnostic sửa env của nó, không sửa app cũ

~~~sh
# Nếu đã được phép mở shell trong container:
APP_MODE=debug
export APP_MODE
# Chỉ shell này và những child nó tạo sau nhận giá trị mới.
~~~

PID 1/application đang chạy **không tự được cập nhật**. Một số orchestration tools có cơ chế thay config và restart workload, nhưng đó là **một thao tác vòng đời riêng**.

### 8.4. Có env key không có nghĩa app đọc nó

Có ứng dụng nhận `APP_MODE`, có ứng dụng dùng `MODE`, `--mode` hoặc `settings.json`. Không có tên chuẩn phổ quát. Tra hợp đồng của app, kiểm tra config effective và ghi rõ source precedence.

### 8.5. Đừng in toàn bộ environment để debug secret

`env`, `printenv`, `Get-ChildItem Env:` hay `docker inspect` có thể lộ token. Đối với môi trường production, chỉ đọc tên key cần thiết, báo **present/absent** hoặc metadata không nhạy cảm khi có thể và tuân thủ quyền truy cập/log policy.

## 9. PATH và executable: tìm ở host không có nghĩa tìm được trong container

`PATH` là dữ liệu process dùng cho command lookup theo quy tắc runtime/shell. Host, container và app có thể dùng các giá trị `PATH` khác nhau.

### 9.1. Vì sao host chạy được mà container báo not found?

- Binary đã cài trên host nhưng **không có trong image**.
- Binary có trong image nhưng không nằm trong `PATH` của process.
- Đường dẫn executable đúng nhưng thiếu thư viện động/interpreter.
- File permission không cho execute hoặc mount có policy `noexec`.
- Kiến trúc/ABI khác (image/app/platform không phù hợp).
- App chạy user không có quyền đọc/execute thư mục hoặc file.
- Command là shell builtin hoặc alias của host, **không phải executable có thật** trong image.

### 9.2. Bash alias không theo vào container

~~~bash
# Host interactive shell có thể có:
alias mytool='/home/user/bin/mytool'
~~~

Alias là cấu hình của shell đó. Nó không tự đi vào environment như biến export, không chuyển qua Docker CLI và không làm chương trình `mytool` hiện ra trong container.

### 9.3. PATH có thể ảnh hưởng bảo mật

Nếu privileged app/container ưu tiên directory writable bởi bên không tin cậy, một executable giả có thể được chọn. Chọn executable bằng absolute trusted path cho tác vụ nhạy cảm, quản lý image digest/signature theo policy và giảm quyền.

### 9.4. Một container có thể hoàn toàn không có package manager

Distroless image có thể chỉ chứa runtime/app và dependencies. Đừng yêu cầu `apt install` trên image production để “chữa lỗi PATH” mà không xem xét build pipeline, reproducibility và security. Sửa ở image build/config được quản lý.

### 9.5. Windows, WSL và Linux container có PATH khác cú pháp

Windows PATH thường tách entry bằng `;`, Linux bằng `:`. `C:\Tools` là Windows path, không tự biến thành `/usr/bin` hoặc `/mnt/c/Tools`. WSL/interoperability có thể cung cấp translation theo cấu hình, nhưng đừng suy mọi process thấy cùng path syntax.

## 10. Filesystem: ba cái tên giống nhau có thể là ba tệp khác nhau

Đường dẫn `/app/config.json` là **một chuỗi**. Tệp mà nó trỏ tới phụ thuộc **filesystem view** và working directory của process.

~~~text
HOST:
  /srv/project/config.json

CONTAINER A:
  /app/config.json          (trong image hoặc volume)
  /data                     (volume mount)

CONTAINER B:
  /app/config.json          (instance khác, có thể nội dung khác)
~~~

Một người sửa `/srv/project/config.json` trên host rồi chờ container thấy thay đổi chỉ đúng nếu **có mount/đồng bộ đúng đường dẫn** và app có cơ chế reload cần thiết.

### 10.1. Image layer, writable layer, bind mount và volume

| Loại dữ liệu | Hành vi cơ bản | Cần chú ý |
| --- | --- | --- |
| Image layers | Nội dung được build/pull từ image | Rebuild/redeploy để thay bản chuẩn |
| Writable layer của instance | Thay đổi tại instance theo cơ chế storage driver | Có thể mất khi recreate instance |
| Bind mount | Ánh xạ đường dẫn host vào container | Truy cập trực tiếp tài nguyên host; rủi ro quyền |
| Named volume | Persistent storage do runtime quản lý | Vòng đời riêng với container; cần backup policy |
| tmpfs/ephemeral mount | Nội dung tạm theo lifecycle | Có thể mất khi dừng/recreate |
| External DB/object storage | Ngoài filesystem container | Cần auth/network/consistency riêng |

### 10.2. Bind mount không đồng nghĩa copy file

Nếu runtime bind mount directory host vào `/app/config`, thay đổi file có thể được thấy qua cùng một underlying filesystem. Nhưng **sự kiện file watch, atomic replace, caching và cách app reload** còn tùy OS/runtime/app. Không hứa mọi thay đổi phản ánh tức thời trong app.

### 10.3. Mount có thể che nội dung image

Một image có file `/app/defaults.json`, nhưng runtime mount một directory vào `/app`. Nội dung image tại đường dẫn đó có thể bị **che khỏi góc nhìn process container** bởi mount. Người chẩn đoán nhìn image và runtime instance có thể thấy dữ liệu khác.

### 10.4. File trên container không mặc định có trên host cùng path

`/var/log/app.log` bên trong container không bảo đảm có file `/var/log/app.log` trên host. Cần xác định mount source/destination hoặc logging mechanism. Không được thao tác host file chỉ vì tên đường dẫn giống nhau.

### 10.5. Relative path và working directory

Trong image có thể khai báo `WORKDIR /app`, container runtime có thể override và application có thể `chdir`. `./config.json` được phân giải theo **cwd của process thực**; vị trí Dockerfile hay file shell wrapper không đủ để kết luận.

### 10.6. Quyền với mounted files

Mount giữ/cung cấp tài nguyên thuộc security domain của filesystem bên dưới, đồng thời có mount options, UID/GID mapping và ACL. Container process có UID 1000 không mặc định đọc được file host owner UID 2000. Không giải quyết bằng `chmod 777` theo thói quen.

## 11. Networking: localhost, ports và địa chỉ dịch vụ

Một lỗi phổ biến: ứng dụng container cố kết nối `localhost:5432` để tới database trên host hoặc container khác.

**Localhost nghĩa là loopback của network namespace mà process đang ở.** Khi container dùng network namespace riêng, `127.0.0.1` của container trỏ lại **chính network namespace đó**, không phải host hoặc container khác.

### 11.1. Sơ đồ mạng ba lớp

~~~text
Client outside host
        |
        v
Host: published port 8080
        |
    NAT/proxy/routing according to runtime
        |
        v
Container: app listens at 0.0.0.0:3000
        |
        v
Application process accepts connection
~~~

Một container có thể `EXPOSE 3000` trong image nhưng **không có published port** ra host. `EXPOSE` chủ yếu là metadata/intention; nó không tự tạo rule để mọi client bên ngoài truy cập.

### 11.2. Bind 127.0.0.1 và 0.0.0.0 khác nhau

- App bind `127.0.0.1:3000`: thường chỉ nhận kết nối loopback trong network namespace của nó.
- App bind `0.0.0.0:3000`: lắng nghe trên các IPv4 interfaces khả dụng trong namespace.
- Runtime publish/route/firewall còn quyết định host/remote có tiếp cận listener không.

Không sửa bind thành `0.0.0.0` vô điều kiện: mở bề mặt truy cập có thể gây rủi ro. Chọn bind address/port exposure theo nhu cầu và policy mạng.

### 11.3. “Container port” khác “host port”

Ví dụ **minh họa** Docker CLI:

~~~bash
# Không chạy nếu chưa có image và quyền:
# docker run --rm -p 127.0.0.1:8080:3000 trusted-image
~~~

Theo nghĩa phổ biến của Docker, phần `8080` là cổng published phía host, `3000` là cổng container. Prefix `127.0.0.1` hạn chế bind IPv4 loopback host trong cấu hình phù hợp; các yếu tố routing/firewall/IPv6/runtime khác vẫn cần kiểm chứng.

### 11.4. Container-to-container thường dùng tên dịch vụ

Trong Docker Compose/Kubernetes, network/DNS có thể cho ứng dụng gọi service bằng **service name**. Nếu một app dùng `localhost` để gọi một container khác, thường là nhầm; nhưng Kubernetes containers trong **cùng Pod** chia sẻ network namespace nên localhost **giữa hai containers trong Pod** có thể hợp lệ. Không biến quy tắc một trường hợp thành quy tắc tuyệt đối.

### 11.5. Host network mode thay đổi quy tắc

Nếu container được cấu hình dùng host network namespace, khái niệm localhost khác với container isolated. Tương tự port publishing và namespace semantics có thể khác theo runtime/platform. Phải kiểm tra actual network mode trước khi chẩn đoán.

### 11.6. DNS, firewall, network policy và ứng dụng

Lỗi kết nối có thể do service không chạy, bind sai interface, DNS không phân giải, route không có, firewall, Kubernetes NetworkPolicy, TLS hoặc credentials. Không suy “container ping được host” đồng nghĩa TCP application request sẽ thành công.

## 12. Danh tính và quyền: root trong container có phải root trên host?

Câu trả lời phụ thuộc user namespace, capabilities, runtime mode, mounts, policies và cách tạo container.

### 12.1. UID/GID được hiểu trong context

Một process thấy `id -u` trả 0 trong container, nhưng:

- Trong user namespace có thể được ánh xạ sang UID khác ở host.
- Nó có thể chỉ có tập Linux capabilities bị giới hạn.
- Seccomp, SELinux/AppArmor, mount options và readonly root filesystem có thể chặn thao tác.
- Một container privileged hoặc có host mounts nguy hiểm có bề mặt rủi ro lớn hơn.

Vì vậy `root inside container` không tự bằng **đặc quyền host đầy đủ**, cũng không tự là vùng cô lập an toàn tuyệt đối.

### 12.2. File ownership khi mount

Nếu một file host owner UID/GID khác với process container, thao tác ghi có thể bị từ chối. Phải phân biệt **số UID nhìn thấy** và mapping thực, group membership, ACL và policy. `chown` trên một mount có thể tác động trực tiếp đến dữ liệu host; không dùng như phép thử đọc.

### 12.3. Non-root là một biện pháp giảm rủi ro

Cấu hình app chạy dưới user không có đặc quyền, giới hạn capabilities, readonly root filesystem và mount tối thiểu giúp giảm bề mặt tấn công. Nhưng một process không root vẫn có thể đọc secret nếu được mount/cấp env, và vẫn có thể tấn công network theo quyền được cấp.

### 12.4. Docker socket và host control

Mount Docker daemon socket vào một container thường trao khả năng điều khiển Docker daemon với mức ảnh hưởng lớn tới host, tùy quyền/daemon mode. **Không coi đây là một file socket vô hại**. Chỉ cấp theo chính sách, dùng cơ chế ủy quyền/lọc phù hợp và không đưa vào container không tin cậy.

### 12.5. SSH user khác service account/container UID

SSH vào node bằng user `ops`, container run as UID 1000 và app service account có thể là ba identity khác nhau. Việc user SSH đọc được file **không chứng minh** app container đọc được file đó.

### 12.6. User identity khác application authorization

Một app có thể là process UID 1000 nhưng kiểm tra OAuth/JWT/RBAC đối với client. Quyền hệ điều hành và quyền ứng dụng là hai lớp độc lập; môi trường đúng không thay thế xác thực/ủy quyền nghiệp vụ.

## 13. Namespaces, cgroups và security boundaries

Linux containers thông dụng dùng **nhiều loại isolation khác nhau**. Biết tên loại giúp tránh hiểu sai kết quả diagnostic.

| Cơ chế | Điều thường được tách/giới hạn |
| --- | --- |
| Mount namespace | Các mount points/filesystem view |
| PID namespace | Process ID và process tree nhìn thấy |
| Network namespace | Network interfaces, route table, loopback, sockets |
| UTS namespace | Hostname/domainname |
| IPC namespace | System V IPC, POSIX message queue theo phạm vi hỗ trợ |
| User namespace | User/group ID mappings và capability interpretation |
| Cgroup namespace | Góc nhìn đường dẫn cgroup |
| cgroups | Accounting/limits CPU, memory, PIDs và tài nguyên |
| Capabilities | Chia nhỏ một số đặc quyền kiểu root |
| Seccomp | Lọc system calls |
| SELinux/AppArmor | Mandatory access control policy khi bật |
| Mount flags | Read-only, noexec, nosuid và các policy liên quan |

Không phải mọi runtime sử dụng tất cả cơ chế với cùng thiết lập. Một container có thể có host PID/network, cgroup namespace riêng hoặc privileged mode, tùy spec.

### 13.1. Namespace không phải VM kernel mới

`uname -r` bên trong Linux container thường phản ánh version kernel của host Linux/VM bên dưới. Không dùng kết quả đó để suy container đang chạy một distribution/userland cụ thể; userland có thể là Alpine, Debian hoặc distroless trên cùng kernel.

### 13.2. CPU/memory limit là resource policy

App có thể thấy tổng CPU/RAM thông qua API khác với limit thực cgroups, tùy runtime và bản hệ điều hành. Một app có thể bị OOMKilled dù host vẫn còn RAM tổng, nếu container cgroup chạm giới hạn. Phải phân biệt **node free memory** với **cgroup memory limit/usage**.

### 13.3. Không gọi container một security boundary tuyệt đối

Container isolation giảm khả năng quan sát và truy cập, nhưng kernel vẫn dùng chung, có thể có cấu hình privileged, mount host filesystem hoặc lỗi runtime. Khi chạy untrusted workloads, cần hardening, patching, least privilege và isolation bổ sung theo threat model.

### 13.4. Giới hạn container có thể chồng nhau

Trong Kubernetes, limit Pod/container, node pressure, namespace quotas và OS-level settings có thể cùng tham gia. Đừng xem một con số `memory limit` đơn lẻ là mô tả đầy đủ vòng đời process.

## 14. Entrypoint, PID 1, signal và vòng đời ứng dụng

Một container thường được khởi động bằng `ENTRYPOINT`/`CMD` hoặc cấu hình runtime tương ứng.

### 14.1. Exec form và shell form trong Dockerfile

~~~dockerfile
# Exec form: JSON array; shell không parse các argument theo mặc định.
ENTRYPOINT ["/app/server"]
CMD ["--port", "3000"]
~~~

~~~dockerfile
# Shell form: có shell trung gian theo Dockerfile semantics.
# Chỉ minh họa; không dùng để thay đổi môi trường này.
ENTRYPOINT /app/server --port 3000
~~~

Sự khác biệt có thể ảnh hưởng signal forwarding, quoting và process tree. Với exec form, các argument được định nghĩa rõ. Với shell form, shell có thể trở thành PID 1 và không forward signals đúng như mong muốn nếu không được thiết kế.

### 14.2. Shell wrapper có thể dùng exec

~~~sh
#!/bin/sh
# Minh họa entrypoint; chỉ chạy khi executable và inputs đáng tin.
# Một ít chuẩn bị config/logging trước...
exec /app/server --port 3000
~~~

`exec` ở đây **thay thế shell process** bằng server, giúp PID/signal behavior rõ hơn. Không dùng nếu wrapper còn cần làm hậu xử lý sau khi server dừng; quyết định dựa trên lifecycle contract.

### 14.3. SIGTERM và graceful shutdown

Khi runtime/orchestrator yêu cầu dừng, app nên có cách nhận tín hiệu/trigger, ngừng nhận việc mới, hoàn tất việc đang xử lý trong thời hạn được cấp và thoát có mã hợp lý. Runtime có thể dùng cơ chế force terminate sau grace period; đừng hứa `finally` luôn chạy khi bị kill.

### 14.4. PID 1 và zombie reaping

Trên Linux, PID 1 có nhiệm vụ đặc biệt trong xử lý orphan/zombie processes. Một app tạo nhiều child mà không thu hồi chúng có thể cần init wrapper nhẹ hoặc code quản lý child. “Container running” không bảo đảm không có zombie/resource leak.

### 14.5. Readiness khác liveness

- **Liveness:** process/app có cần restart khi không còn hoạt động đúng không?
- **Readiness:** có nên đưa traffic tới instance này chưa?
- **Startup:** app có đang trong giai đoạn khởi động cần thời gian riêng không?

Kubernetes cung cấp các probes liên quan; thiết kế sai có thể gây restart loop hoặc gửi traffic quá sớm. Không dùng health check để thay thế việc xác minh quyền, cấu hình và dữ liệu nghiệp vụ.

## 15. Kubernetes: node, namespace, Pod, container và application

Kubernetes thêm lớp điều phối. **Namespace của Kubernetes** nhóm API resources, khác **Linux kernel namespaces** cô lập góc nhìn process. Nhầm chúng sẽ dẫn tới chẩn đoán và quyền thao tác sai.

~~~text
Kubernetes cluster
  +-- Node A (host Linux/VM)
  |    +-- Pod X (Kubernetes namespace: payments)
  |          +-- Container app -> Application process
  |          +-- Container sidecar -> Proxy/agent process
  +-- Node B
       +-- Pod Y (Kubernetes namespace: analytics)
             +-- Container app -> Another application
~~~

### 15.1. Pod không đồng nghĩa một container

Một Pod chứa một hoặc nhiều containers được đặt trên cùng node và chia sẻ **network namespace** cùng một số resources. Trong cùng Pod, containers có thể kết nối tới listener của nhau qua localhost. Nhưng **không mặc định chia sẻ root filesystem, environment hoặc PID namespace**.

### 15.2. Kubernetes namespace khác security sandbox tuyệt đối

Namespace Kubernetes tạo scope cho tên resources; RBAC, quotas, admission policies và NetworkPolicy có thể liên quan. Chỉ cùng namespace không đồng nghĩa cùng OS user, token, file permission hoặc network access. Kernel namespace lại thuộc tầng OS/container.

### 15.3. Pod IP, Service DNS và Node IP

- Pod IP: gắn với Pod instance và có thể đổi khi thay Pod.
- Service DNS/ClusterIP: cơ chế discovery/routing ổn định hơn tới endpoints theo selector/config.
- Node IP: địa chỉ máy/node, không đồng nghĩa IP của application.
- Ingress/Gateway: lớp định tuyến traffic từ ngoài theo cấu hình.

Không hard-code Pod IP khi cần ứng dụng tiếp tục chạy qua rollout/recreate.

### 15.4. Sidecar có thể thấy localhost nhưng không thấy environment

App container và sidecar cùng Pod thường có localhost network chung; sidecar chỉ nhận environment và mounts mà spec của chính nó cấp. Nếu sidecar đọc được một shared volume, điều đó cũng không tự chứng minh nó thấy secret được mount riêng cho app.

### 15.5. PID namespace trong Pod

Containers trong cùng Pod **không mặc định** chia sẻ process namespace. Tùy chọn `shareProcessNamespace` có thể thay đổi việc container này nhìn thấy process container khác. Không thấy PID ứng dụng qua `ps` trong sidecar chưa chứng minh app đã chết.

## 16. Kubectl: kiểm tra đúng cluster, Pod và container

`kubectl` có thể đang trỏ tới **cluster/context khác** với môi trường bạn nghĩ. Trước khi chẩn đoán, xác định context, namespace, Pod và tên container cụ thể.

### 16.1. Các mẫu lệnh chỉ đọc metadata

~~~bash
# Ví dụ; chỉ dùng khi đã được phép truy cập cluster:
# kubectl config current-context
# kubectl get pods -n example
# kubectl get pod POD -n example -o wide
# kubectl logs POD -n example -c APP_CONTAINER
~~~

Metadata và logs vẫn có thể chứa nội dung nhạy cảm. Không dán toàn bộ output vào công cụ/channels ngoài policy.

### 16.2. Exec tạo process mới trong selected container

~~~bash
# Mẫu cú pháp, không chạy trên production nếu chưa có quyền:
# kubectl exec -n example POD -c APP_CONTAINER -- /bin/sh -c 'pwd'
~~~

`-c` chọn container khi Pod có nhiều containers; `--` ngăn cách args của kubectl với command bên trong. Image có thể không chứa `/bin/sh`. `kubectl exec` không tự là process app hiện đang chạy.

### 16.3. Đọc env trong exec shell không bằng đọc app process

`kubectl exec ... env` xem environment của process exec mới. App được chạy bởi entrypoint lúc startup có thể đã thay environment/cwd hoặc nạp config riêng. Với app config hiệu lực, ưu tiên application diagnostic có redaction, logs/health/metrics và nguồn config chính thức.

### 16.4. Logs hiện tại khác logs instance đã restart

Kubernetes logs có tùy chọn chọn container và prior instance/time window (theo tool/version). Trong CrashLoopBackOff, output hiện tại có thể khác previous container logs. Dựa vào lifecycle và restart count thay vì kết luận từ một đoạn log.

### 16.5. Describe là metadata, không phải toàn bộ trạng thái app

Thông tin `kubectl describe pod` về image, env references, mounts, events và probes giúp chẩn đoán, nhưng không tự chứng minh app đã áp dụng đúng file/env. Nó cũng có thể hiển thị thông tin nội bộ; chỉ đọc trong phạm vi cho phép.

### 16.6. Không đọc nội dung Secret chỉ để “thử”

`kubectl get secret ...` có thể tiết lộ credentials dù chỉ là thao tác read-only. Bài này không yêu cầu đọc Secret contents; ưu tiên xác minh reference/mount/error metadata không chứa secret, hoặc cơ chế redaction theo policy.

## 17. ConfigMap, Secret, volume và cập nhật cấu hình

Trong Kubernetes, ứng dụng có thể nhận cấu hình qua environment literals, `envFrom`, `valueFrom` tham chiếu ConfigMap/Secret, volume mounts, flags/command của container hoặc nguồn riêng của app.

### 17.1. Environment là snapshot khi process được tạo

Thay một giá trị ConfigMap được cấp qua environment **không tự cập nhật biến trong process ứng dụng đang chạy**. Thông thường cần recreate/restart Pod theo quy trình được kiểm soát để app nhận giá trị mới.

### 17.2. Projected volumes có thể cập nhật với độ trễ

Kubernetes có cơ chế cập nhật ConfigMap/Secret projected volumes, nhưng thời gian phản ánh phụ thuộc kubelet/watch/cache và cách mount. Không hứa cập nhật tức thì. Mount qua `subPath` thường **không tự nhận các cập nhật này** như projected volume thông thường.

### 17.3. File cập nhật không có nghĩa app tự reload

~~~text
ConfigMap/Secret source changed
       |
       v
Projected file changed?       (may take time / may not for subPath)
       |
       v
Application re-read file?     (only if designed to)
       |
       v
Effective runtime setting changed?
~~~

App có thể đọc config một lần lúc startup, cache, hoặc watch. Để thay đổi hiệu lực, phải biết contract reload, signal, endpoint hoặc rollout của app.

### 17.4. Secret base64 không phải encryption

Secret manifest có thể biểu diễn data ở base64, nhưng base64 là **encoding**. Bảo mật phụ thuộc RBAC, storage/etcd encryption, node security, logs, rotation và cách workload nhận/sử dụng secret. Không in nội dung secret để “kiểm tra” trong lab.

### 17.5. Volume được mount riêng theo container

Một Pod có volume, nhưng container nào thấy path nào phụ thuộc `volumeMounts` trong spec. Sidecar không mặc nhiên thấy secret riêng của app. Ngay cả khi mount đã tồn tại, file permission/user identity vẫn có thể chặn đọc.

### 17.6. Tránh sửa tay vào container production

Trong môi trường declarative, source of truth thường là manifest/chart/controller và secret/config store đã review. Dùng `kubectl exec` để sửa file trong một instance thường không bền qua rollout/recreate và có thể làm trạng thái lệch khỏi mong đợi.

## 18. Windows, WSL và Docker Desktop: “host” có thể là Linux VM

Mô hình Linux container chia sẻ kernel Linux vẫn đúng, nhưng laptop người dùng có thể là Windows hoặc macOS trong khi Linux container thật chạy trên **Linux backend VM**.

### 18.1. Docker Desktop trên Windows/macOS

~~~text
Windows/macOS desktop
    |
    +-- Docker Desktop integration
          |
          +-- Linux VM/backend (Linux kernel)
                |
                +-- Linux container
                       +-- Application
~~~

Lệnh `uname -r` trong Linux container có thể phản ánh kernel Linux backend; điều đó không chứng minh container có kernel riêng hoặc host Windows/macOS đã biến thành Linux.

### 18.2. WSL là context khác PowerShell Windows

WSL 2 dùng môi trường Linux chạy trong VM nhẹ. Bash trong WSL có Linux paths/process environment, còn PowerShell Windows dùng Windows paths và token/environment riêng. Hỗ trợ interoperability/mount có thể kết nối hai phía, nhưng **không có nghĩa** `C:\Tools`, `/mnt/c/Tools` và `/usr/local/bin` tự được coi là một đường dẫn.

### 18.3. Windows containers khác Linux containers

Windows containers sử dụng Windows kernel/compatibility model; có process isolation hoặc Hyper-V isolation tùy cấu hình. Không áp máy móc `/proc`, Linux capabilities, PID 1 hay Bash cho Windows container. Chọn diagnostics phù hợp Windows và version/base image.

### 18.4. Windows service không tự đọc user PowerShell profile

Một Windows service có service account, launcher, working directory và process environment riêng. Người dùng gán `$env:PORT=9000` trong PowerShell tương tác không cập nhật service đã chạy.

### 18.5. Bind mounts qua Desktop/WSL có thể khác Linux native mounts

File sharing, path translation, file watching, permission và caching có thể khác trên backend VM so với host-native bind mount. Nếu ứng dụng phụ thuộc hot reload hoặc file ownership, test trên đúng platform/version.

### 18.6. Bảng lựa chọn chẩn đoán

| Hệ đang xét | Xác minh trước |
| --- | --- |
| Linux host/node | Kernel, userland, runtime/daemon/context |
| Cloud VM | VM/node đúng workload? |
| WSL2 | Process đang thuộc Windows hay Linux guest? |
| Docker Desktop | Linux backend/VM/context nào? |
| Windows container | Windows base image và isolation mode nào? |
| Kubernetes | Cluster, namespace, node, Pod, container nào? |

## 19. Cấu hình nào thực sự có hiệu lực?

Một ứng dụng nhận cấu hình từ nhiều nguồn, **không có thứ tự ưu tiên toàn cầu** “host thắng container” hoặc “container thắng app”.

~~~text
Image defaults
      |
Runtime / Pod spec environment and arguments
      |
Entrypoint / startup script adjustments
      |
Application options, config file, remote config, internal defaults
      |
      v
Effective setting inside application at this time
~~~

### 19.1. Environment của host không tự override environment của container

Host shell có `APP_TIMEOUT=10` không có nghĩa runtime sẽ gửi biến đó. Container spec có thể cấp `APP_TIMEOUT=30` hoặc không truyền gì. Phải xác minh launcher và actual environment của process đích.

### 19.2. Application CLI flag và environment có precedence riêng

Một app có thể chọn `--port` cao hơn `PORT`, app khác lấy config file, remote control plane hoặc forced policy ưu tiên hơn. Không suy được thứ tự bằng cách nhìn tầng ngoài-trong. **Đọc tài liệu/config contract của app đang chạy.**

### 19.3. File đã thay đổi nhưng process vẫn cache giá trị

Nếu app chỉ load file lúc startup, việc update projected ConfigMap/mount path không sửa in-memory configuration. Một số app có reload signal/API; khác app phải restart workload. Kiểm chứng **khi nào app đọc lại** trước khi thao tác.

### 19.4. Ba góc nhìn không thay thế cho nhau

| Nguồn quan sát | Cho biết | Không bảo đảm |
| --- | --- | --- |
| Container spec/inspect | Runtime config khi tạo instance | Giá trị app đã parse hoặc thay đổi sau startup |
| `docker exec ... env` | Environment của process exec mới | Environment hiện tại của app PID khác |
| `kubectl exec ... env` | Environment của process exec trong container được chọn | Secrets/app state của một process đã chạy |
| Application diagnostic endpoint | App báo các setting hiệu lực nó biết | Đúng toàn bộ config hoặc được phép phơi bày secret |
| Mounted config file | Bytes hiện thấy trong mount | App đã reload từ file đó |
| CI/local shell env | Biến trong đúng shell/runner process đó | Child/container đã được cấp lại |

### 19.5. Nguồn cấu hình cần có provenance

Một báo cáo hữu ích có thể ghi `APP_PORT=3000 (source: command-line)`, `APP_MODE=production (source: container env)` và `CONFIG_VERSION=7`. Tránh in token; với secret chỉ báo **present/missing** hoặc alias của secret store theo chính sách.

### 19.6. Reproducibility cần nhiều hơn image tag

Image digest/version, runtime env/args, mounts, exposed ports, working directory, identity, resource limits và source of truth của config đều ảnh hưởng kết quả. Một tag image dễ thay đổi không đủ làm bằng chứng chạy lại đúng phiên bản.

## 20. Bốn câu hỏi nên hỏi trước mỗi lệnh chẩn đoán

Để tránh thao tác nhầm, hãy trả lời bốn câu hỏi:

1. **Tôi đang điều khiển cái gì?** Local laptop, remote VM, Docker daemon/context hay Kubernetes cluster?
2. **Lệnh sẽ chạy ở đâu?** Shell local, remote host, process mới trong container, hay application process đang chạy?
3. **Lệnh sẽ quan sát cái gì?** Environment riêng của process đó, file view, network namespace, application state hay orchestrator spec?
4. **Phạm vi quyền và tác động?** Chỉ đọc metadata hay tạo/restart/xóa/thay cấu hình? Có thể lộ secret không?

### 20.1. Phân loại các lệnh theo nơi thực thi

| Mẫu hành động | Process thực thi chính | Dữ liệu/context đọc |
| --- | --- | --- |
| `pwd` trong Bash host | Host shell | CWD của shell host |
| `ssh user@host 'pwd'` | Remote command dưới account SSH | CWD remote command |
| `docker ps` | Docker CLI local/remote API | Container metadata ở daemon đang chọn |
| `docker exec X pwd` | Process mới bên trong X | CWD mặc định của exec process |
| `kubectl get pod` | Kubectl client gọi Kubernetes API | Pod object từ cluster/context |
| `kubectl exec POD -- pwd` | Process mới trong selected container | CWD process exec |
| `curl SERVICE_URL` từ trong container | HTTP client process trong container | Network/DNS của namespace đó |
| App health endpoint | Process ứng dụng trả lời | Trạng thái app theo endpoint |

Đôi khi lệnh `ssh ... docker exec ...` tạo **nhiều lớp**: local shell parse → SSH remote command → remote shell → Docker CLI/daemon → process exec container. Quoting, environment và quyền của từng lớp khác nhau.

### 20.2. Xác minh scope trước khi lệnh làm thay đổi

Trước khi `docker restart`, `kubectl rollout restart`, chỉnh mounts hoặc xóa volume, hãy kiểm tra context, target ID, namespace, quyền và tác động. Bài thực hành này không yêu cầu các lệnh đó.

### 20.3. Cùng tên PID không xác định cùng process

Một process bên trong container có thể là PID 1, nhưng host có PID khác và container khác cũng có PID 1. Khi log/correlation, dùng container/Pod identity, namespace, start time và process identity phù hợp, không chỉ một số PID.

### 20.4. “Shell thấy gì?” không bằng “App làm gì?”

Shell mới có thể đọc file khác vì cwd, env hoặc user khác. Application logs/diagnostics cho biết app đang dùng config nào; OS-level inspection cho biết process view và permission. Kết hợp bằng chứng, không thay một loại bằng loại kia.

## 21. Lab 1 — Tự nhận diện đúng shell/process hiện tại (chỉ đọc)

Lab này có thể thực hành trong môi trường cá nhân được cho phép, **không yêu cầu Docker, SSH, Kubernetes, root hay Administrator**. Nó giúp học viên không nhầm command trong shell với trạng thái của toàn máy.

### 21.1. Bash/Linux/Unix-like

~~~bash
printf 'Shell PID: %s\n' "$$"
printf 'Shell CWD: %s\n' "$PWD"
printf 'HOME present: %s\n' "${HOME+x}"
printf 'PATH present: %s\n' "${PATH+x}"
printf 'PATH length: %s\n' "${#PATH}"
id
uname -s
~~~

`HOME present` và `PATH present` cho biết **tên biến đã được đặt hay chưa**, không in nguyên giá trị có thể chứa path nội bộ. `id` cho biết credentials của process chạy lệnh theo cơ chế hệ thống, không chứng minh quyền của app/container khác.

### 21.2. PowerShell trên Windows

~~~powershell
"PowerShell process PID: $PID"
"Current location: $(Get-Location)"
"Process PATH exists: $(Test-Path -LiteralPath 'Env:PATH')"
"OS: $([System.Environment]::OSVersion.Platform)"

# Không in toàn bộ environment hoặc credentials.
~~~

`$PID` là PID của PowerShell session; nó không phải PID app service hay container. `Get-Location` cũng không cho biết cwd của một process độc lập.

### 21.3. Lab so sánh parent/child, không sửa machine environment

~~~bash
(
  export DEMO_CONTEXT='subshell-only'
  printf 'Inside subshell: %s\n' "$DEMO_CONTEXT"
)

printf 'Outside subshell: %s\n' "${DEMO_CONTEXT-unset}"
~~~

Nếu `DEMO_CONTEXT` trước đó chưa tồn tại, phía ngoài in `unset`. Các thay đổi trong subshell không tự cập nhật shell cha, tương tự application không tự nhận biến mới từ một shell chẩn đoán độc lập.

### 21.4. Ghi phiếu quan sát

| Mục | Câu trả lời cần ghi |
| --- | --- |
| Process thực thi | Terminal shell nào, PID nào? |
| OS/kernel | Windows, Linux, macOS hay WSL? |
| CWD | Đường dẫn nào, của process nào? |
| Environment | Có `PATH`/`HOME` không, không cần in secret |
| Identity | OS account/user token của process nào? |
| Phạm vi kết luận | Chỉ shell hiện tại, không suy toàn bộ workload |

**Không sử dụng kết quả lab này để kết luận host/container/application có cùng đường dẫn hoặc quyền.** Mục tiêu là nhận ra mỗi quan sát đều gắn với process.

## 22. Lab 2 — Đọc metadata Docker đúng tầng (tùy chọn, không đổi state)

Chỉ thực hiện nếu bạn có **Docker context được phép**, container lab **do chính bạn sở hữu** và quyền đọc metadata. Không yêu cầu chạy `docker run` hoặc sửa container production.

### 22.1. Xác nhận daemon/context trước

~~~bash
# Chỉ đọc; chạy nếu được phép:
# docker context show
# docker ps --format '{{.ID}}\t{{.Names}}\t{{.Status}}'
~~~

`docker ps` phản ánh daemon đang được Docker CLI chọn. Nếu context trỏ tới remote node, output không phải containers trên laptop. ID/name có thể nhạy cảm; tránh chia sẻ log tùy tiện.

### 22.2. Xem cấu hình runtime mà không in env/secret

~~~bash
# Ví dụ định dạng Docker Go template, chỉ truy vấn lab container:
# docker inspect --format '{{.Config.WorkingDir}}' LAB_CONTAINER
# docker inspect --format '{{.State.Status}}' LAB_CONTAINER
# docker inspect --format '{{.HostConfig.NetworkMode}}' LAB_CONTAINER
~~~

Một số trường hợp container metadata có thể khác theo platform/version. `docker inspect` nếu in **toàn bộ JSON** có thể lộ variables chứa secret, mounts và endpoint; bài này chỉ minh họa chọn trường không nhạy cảm.

### 22.3. Xem process exec mới, không coi là app process

~~~bash
# Khi LAB_CONTAINER có sh và đã được phép exec:
# docker exec LAB_CONTAINER sh -c 'printf "cwd=%s\n" "$PWD"; id'
~~~

Kết quả là cwd/identity của **process sh mới** được runtime tạo. Nó không nhất thiết là cwd hay environment sau startup của application process.

### 22.4. Xem image/entrypoint một cách hạn chế

~~~bash
# Chỉ minh họa tra metadata được phép:
# docker inspect --format '{{.Config.Entrypoint}}' LAB_CONTAINER
# docker inspect --format '{{.Config.Cmd}}' LAB_CONTAINER
~~~

Đó là thông tin entrypoint/config của instance, **không phải bằng chứng** app đã parse flags thành effective settings hoặc health check thành công.

### 22.5. Phiếu ghi nhận nguồn

| Chứng cứ | Scope |
| --- | --- |
| Docker context name | Daemon mục tiêu |
| Container ID/status | Instance trong daemon đó |
| Config.WorkingDir | Runtime configured default |
| Config.Entrypoint/Cmd | Cấu hình khởi động |
| HostConfig.NetworkMode | Network integration mode |
| `docker exec ... pwd` | Process exec mới |
| Application log/health | App state tùy nghĩa endpoint |

Sau lab, học viên phải nói được **thông tin nào thuộc spec**, **thông tin nào thuộc process mới** và **thông tin nào cần app diagnostic mới biết**.

## 23. Lab 3 — Đọc metadata Kubernetes không truy cập nội dung secret

Nếu không có cluster lab được phép, chỉ **đọc và phân tích mẫu lệnh**, không yêu cầu tạo workload. Với cluster được phê duyệt, có thể dùng các mẫu read-only:

~~~bash
# Chỉ chạy khi được phép và xác định đúng context/namespace:
# kubectl config current-context
# kubectl get pods -n training -o wide
# kubectl get pod NAME -n training -o jsonpath='{.spec.nodeName}'
# kubectl get pod NAME -n training -o jsonpath='{.status.phase}'
~~~

### 23.1. Phase và readiness khác nhau

`Running` phase nói Pod đã được bind tới node và một số containers đang chạy/khởi động; không có nghĩa application đã sẵn sàng nhận traffic. Cần xem container statuses, readiness conditions và application health contract.

### 23.2. Nhiều containers thì xác định tên

~~~bash
# Không thực thi nếu chưa có quyền:
# kubectl get pod NAME -n training -o jsonpath='{.spec.containers[*].name}'
# kubectl logs NAME -n training -c app --tail=20
~~~

Nếu logs có token hoặc dữ liệu khách hàng, **không đưa ra bên ngoài**. Khi debug một Pod nhiều containers, đọc nhầm sidecar có thể khiến bạn kết luận “ứng dụng không in log”.

### 23.3. Khi nào phải kiểm tra node?

Một Pod có thể được scheduler đặt sang node khác khi recreate; vì vậy host path hoặc local data chỉ có trên node cũ có thể không xuất hiện. Hãy xác định **nodeName** theo Pod thực tế, tránh SSH nhầm node.

### 23.4. Namespace là phần của identity tài nguyên

Tên Pod `api-123` có thể xuất hiện ở nhiều Kubernetes namespaces; context và namespace cần đi kèm. Cùng tên không chứng minh cùng Pod, image hay cấu hình.

### 23.5. Không dùng lệnh chẩn đoán để lộ Secret

Không đọc trực tiếp `Secret.data`, token hay environment đầy đủ trong lab. Khi thiếu mount/reference, dùng metadata/events được phép và báo loại lỗi đã redacted.

## 24. Lab 4 — Mô phỏng ba lớp bằng sơ đồ, không cần Docker/Kubernetes

Một bài thực hành suy luận giúp người học thấy khác biệt mà không cần dịch vụ đang chạy. Cho hệ thống giả định:

~~~text
Host remote Linux VM:
  process shell PATH = /usr/local/bin:/usr/bin:/bin
  host file         = /srv/data/report.txt
  host TCP port     = 8080 (published)

Container instance:
  image APP_MODE    = default
  runtime APP_MODE  = production
  root filesystem   = /app, /usr/bin, /tmp
  bind mount        = host /srv/data -> container /data (read-only)
  working directory = /app
  network namespace = bridge network
  application port  = 3000

Application process:
  executable        = /app/server
  CLI flag          = --mode summary
  cwd               = /app
  binds             = 0.0.0.0:3000
  config precedence = CLI > env > image default
~~~

### 24.1. Câu hỏi theo từng ranh giới

**1. App đọc report ở path nào?** Theo mount mapping được mô tả, nó dùng `/data/report.txt`, không dùng host path `/srv/data/report.txt` trực tiếp. Việc mount chỉ đọc ngăn ghi từ container theo policy mount, không tự thay permission của host file.

**2. App mode hiệu lực là gì?** Theo **hợp đồng giả định CLI > env > default**, `summary` do flag thắng `production` từ runtime. Đây không phải precedence bắt buộc cho mọi app.

**3. Client từ ngoài kết nối host port nào?** Theo mô tả, host published `8080` chuyển tới container `3000`. Còn truy cập thành công hay không phụ thuộc DNS/firewall/routing/TLS và application health.

**4. Một process trong container gọi localhost:8080 có chắc tới host listener không?** Không. Localhost của isolated container là network namespace của nó; `8080` published trên host không tự xuất hiện trên container loopback.

**5. Host có binary `curl` thì container có chắc có không?** Không. Root filesystem/PATH của container riêng; app image có thể không chứa curl.

**6. Shell exec mới `export APP_MODE=debug` có cập nhật app đang chạy?** Không. Nó thay environment của shell đó và child tạo sau, không sửa app process khác.

**7. App có thể ghi `/data/report.txt` không?** Với bind mount được mô tả read-only, không theo đường mount đó; còn host filesystem ACL và runtime policy cũng cần xét.

**8. Shell SSH thấy `APP_MODE=default` thì app đang chạy có mode default?** Không. Shell SSH và app là hai process khác, chưa kể CLI flag của app.

### 24.2. Khi biến một tình huống mô phỏng thành incident thật

Thu thập bằng chứng theo thứ tự: đúng host/daemon/context → đúng container/Pod → container mounts/network/args → process/app effective config → trạng thái thao tác/exit/log. Không sửa image, mount hoặc permission chỉ vì một dự đoán ban đầu.

## 25. Bảng chẩn đoán nhanh các triệu chứng thường gặp

Những triệu chứng tương tự có thể xuất phát từ **khác nguồn**. Bảng này là điểm bắt đầu điều tra, không phải kết luận nguyên nhân duy nhất.

| Triệu chứng | Ranh giới nghi ngờ | Kiểm tra ưu tiên |
| --- | --- | --- |
| Host chạy được command, container “not found” | Image/PATH/permissions | Binary có trong container không; `PATH` của process nào? |
| Shell container có biến nhưng app không dùng | Process env/app config | Shell exec mới hay app PID; precedence và startup time |
| SSH vào node nhưng không thấy file `/app` | Host vs container mount | File nằm trong image/mount nào? |
| Host sửa file, app vẫn dùng cấu hình cũ | Bind mount/cache/reload | Đúng mount chưa; app có re-read/reload không? |
| Docker image có file, container lại không thấy | Volume/bind mount che path | Mount destination trùng path trong image? |
| Container báo permission denied cho volume | UID/GID/ACL/mount options | Process identity, mapping và read-only flags |
| `id -u` là 0 nhưng syscall bị chặn | Capabilities/seccomp/MAC | User namespace, policy và runtime mode |
| App chỉ truy cập được trong container | Bind interface/network publish | App bind `127.0.0.1` hay `0.0.0.0`? |
| `localhost` không tới database container khác | Network namespace | Tên service, Pod boundary, endpoint thực |
| Host port 8080 không phản hồi | Publish/firewall/app health | Cổng đích, listener, routing, firewall |
| Pod Running nhưng request thất bại | App readiness/business state | Container readiness, logs/health/metrics |
| `kubectl exec` vào nhầm service | Context/namespace/container | Cluster, namespace, Pod, `-c` |
| Sidecar không thấy app process | PID namespace | `shareProcessNamespace` có bật không? |
| Pod mới ở node khác không có file | Local host path/storage | Node scheduling và volume persistence |
| ConfigMap đổi mà env app không đổi | Startup snapshot | Pod recreate/rollout policy |
| ConfigMap mount mới mà app vẫn giữ cũ | App cache/reload | Mtime/projection và app re-read |
| Secret mount không xuất hiện | Spec/permissions/projected volume | Reference/key/mount metadata, không đọc secret |
| Docker exec báo không có `sh` | Minimal/distroless image | Image có shell không; dùng observability khác |
| Docker Desktop container kernel khác Windows | Backend VM | Linux VM/context, không suy từ laptop OS |
| CI container chạy image khác laptop | Image tag/digest | Pin version/digest, platform architecture |
| App OOM dù node còn RAM | Cgroup memory limit | Container limits, OOM events |
| Kill container mà grandchild vẫn hoạt động | Process tree/namespace | Entrypoint/PID1/supervisor logic |
| Docker logs không có dòng app | Logging sink/driver | App có ghi stdout/stderr không? |
| SSH user truy cập được nhưng service không | Identity/token/mount | App UID/GID/service account |
| Container restart mất file vừa sửa | Writable layer/recreation | Volume mount vs ephemeral layer |
| Windows service không nhận biến mới | Process environment | Service launcher/account và restart protocol |

### 25.1. Xác minh “đúng process” bằng ba dấu mốc

Để nói mình đã nhìn đúng context, cần đủ ba mốc tùy workflow:

1. **Đích điều khiển:** host/node, Docker daemon/context, Kubernetes cluster/namespace.
2. **Đích thực thi:** container ID/Pod/container name và process/PID/start time khi cần.
3. **Tài nguyên cụ thể:** path/mount, network endpoint, environment key, file config hoặc socket.

Một output từ `docker exec env` chỉ chứng minh mốc 1–2 ở mức **process exec mới**; nó không trực tiếp chứng minh trạng thái application process.

### 25.2. Đừng dùng output “có vẻ hợp lý” thay bằng chứng

`hostname` có thể được đặt tùy ý, `USER` là environment string và prompt shell có thể được custom. Không suy identity/host chỉ từ prompt, hostname hoặc biến text; cần nguồn metadata/OS phù hợp.

### 25.3. Cẩn thận với thông báo “Connection refused”

Thường nói không có listener hoặc kết nối bị từ chối trên endpoint đích ở thời điểm đó, nhưng không tự chỉ rõ nguyên nhân là app chưa chạy, bind sai hay port mapping sai. “Timeout” có thể do route/firewall/overload. Kết luận cần đặt trong topology, DNS và lớp mạng đúng.

### 25.4. Kiểm tra nguồn logs

App có thể in lỗi vào stderr của container khác (sidecar), ghi file mount hoặc xuất telemetry remote. Không thấy một dòng trong `docker logs` không có nghĩa “không có lỗi”, cũng không có nghĩa stdout/stderr không được capture.

## 26. Quy trình điều tra có thể tái hiện, không thay đổi hệ thống

Một runbook chất lượng nên tách **quan sát** với **thao tác can thiệp**.

### 26.1. Giai đoạn 1 — Xác định mục tiêu và ranh giới

1. Xác định tên ứng dụng và chức năng/endpoint đang lỗi.
2. Xác định local/remote host, VM hoặc Kubernetes cluster.
3. Xác định Docker context/namespace/Pod/container và thời điểm xảy ra.
4. Xác định process ứng dụng, command/args và tuổi process/restart count.
5. Phân biệt container instance với image/version/digest.
6. Ghi nguồn config chính thức: image, env references, file mounts, control plane.
7. Kiểm tra identity/quyền của người đang thao tác và của app process.

### 26.2. Giai đoạn 2 — Thu thập chứng cứ chỉ đọc

8. Xem status/events của runtime/orchestrator ở đúng context.
9. Xem health/readiness và lỗi cuối, giới hạn time window.
10. Xem process environment **theo nguồn an toàn**, không dump secrets.
11. Xem path/cwd của app bằng diagnostic được cho phép, không suy từ shell mới.
12. Xem mounts, readonly flags và file availability theo đúng container.
13. Xem port listeners, network mode, DNS/service references theo policy.
14. Kiểm tra output/error/exit codes của operation thật khi được phép.
15. Xem CPU/memory/PID limits và OOM/restart events.
16. Đối chiếu app effective settings với runtime config và source of truth.

### 26.3. Giai đoạn 3 — Xác định và kiểm chứng giả thuyết

17. Viết **một** giả thuyết cụ thể: “file X bị mount che” thay vì “Docker lỗi”.
18. Tìm ít nhất một phép quan sát có thể bác bỏ giả thuyết.
19. Xác định tác động nếu sửa: chỉ một app, Pod, container hay toàn node?
20. Xác định tính bền vững: nếu recreate, cấu hình có được áp dụng lại không?
21. Chuẩn bị rollback và kiểm tra quyền/phê duyệt trước lệnh thay đổi.

### 26.4. Giai đoạn 4 — Xác minh sau thay đổi được phê duyệt

22. Thực hiện thay đổi nhỏ nhất trong hệ thống nguồn sự thật.
23. Theo dõi status/health/log/metrics và kiểm tra nghiệp vụ thật.
24. Xác nhận không còn process cũ giữ state/port/volume ngoài ý muốn.
25. Ghi root cause và cách tái hiện trên đúng version/platform.
26. Cập nhật runbook để lần sau có thể xác minh mà không cần in secret.

Runbook trên là **quy trình đề xuất**, không phải lệnh phải chạy theo thứ tự cứng trên mọi hệ. Nếu tình huống production nguy cấp, quy trình incident response của tổ chức được ưu tiên.

### 26.5. Mẫu biên bản chẩn đoán có redaction

~~~text
incident_id: example-001
observation_time: <UTC timestamp captured at runtime>
launcher_context: approved-remote-node
orchestrator: Kubernetes / Docker / none
namespace: <if applicable>
pod_container: <approved identifier>
application_version: <verified version>
image_digest: <verified digest if available>
process_identity: <safe, non-secret identifier>
working_directory_source: application diagnostic / spec
path_issue: <observed, verified>
network_issue: <observed, verified>
status_exit_reason: <verified value>
secret_values: omitted
root_cause: <evidence-based conclusion>
rollback_plan: <approved change process>
~~~

Đây là **khuôn mẫu**, không phải một hệ thống thật. Không điền IP, version, username hoặc status bịa để làm chứng cứ.

## 27. Bảo mật và ranh giới tin cậy của môi trường từ xa

Container cho phép đóng gói và cô lập nhiều phần của môi trường chạy, nhưng **không thay quy trình phân quyền**. Bất kỳ lệnh chẩn đoán nào chạy trên host hoặc trong container đều sử dụng một security context cụ thể.

### 27.1. Quyền truy cập Docker daemon có thể có phạm vi rất rộng

Docker daemon thường có khả năng quản lý containers, mounts và tài nguyên host. Người dùng có quyền điều khiển daemon có thể được cấp tác động đáng kể đến host theo daemon mode/config. Không cấp quyền chỉ để ai đó “xem env” nếu nhiệm vụ có thể giải quyết bằng observability hạn chế.

### 27.2. Privileged container/host mounts là các quyết định nhạy cảm

Các cấu hình như privileged mode, host PID/network, mount Docker socket hoặc mount host root filesystem làm giảm isolation hoặc mở khả năng tác động host. Không dùng chúng như công tắc sửa lỗi chung cho Permission denied.

### 27.3. Secrets ở environment, file và log

- Environment variable chứa secret có thể bị child kế thừa và lộ qua debugger/log/metadata tùy quyền.
- Secret projected file có thể bị process có quyền đọc truy cập.
- Logs/traceback có thể chứa URL có credential, request headers hoặc config.
- Build image layers có thể giữ secret đã vô tình copy vào image.
- Shell history có thể lưu lệnh chứa token.

Ưu tiên cơ chế secret injection/identity được phê duyệt, scope hẹp, redaction, rotation và audit. Không in `env` hoặc `docker inspect` đầy đủ vào ticket công khai.

### 27.4. Kiểm tra binary/image trust

Container image có thể có digest/signature/provenance; một tag như `latest` không cố định nội dung. Khi xử lý incident, ghi version/digest được xác minh, không chạy image chưa được review chỉ vì một ví dụ từ Internet.

### 27.5. Mount file cấu hình không đáng tin vào privileged app

Ngay cả một file hợp lệ cú pháp có thể trỏ tới plugin, executable, output path hoặc endpoint nguy hiểm. Validate key values và provenance; kiểm soát owner/ACL/mount policy, tránh tự động nạp shell script cấu hình không tin cậy bằng `source` hoặc `Invoke-Expression`.

### 27.6. Không xem root trong container là toàn quyền hoặc an toàn tuyệt đối

User namespace mapping, capabilities, seccomp và MAC có thể hạn chế root. Ngược lại một container root/privileged cấu hình kém có thể có quyền nguy hiểm đối với host. Cả hai kết luận “root là full host admin” và “root trong container vô hại” đều không đúng tổng quát.

### 27.7. Network access không tự đồng nghĩa authorization

App trong container có thể kết nối tới một service nhưng chưa được service cấp quyền; một firewall mở cổng cũng không đồng nghĩa API đã authenticated. TLS, application identity, service accounts, secrets và policy phải được kiểm tra riêng.

### 27.8. Lệnh read-only vẫn có rủi ro thông tin

`kubectl get pod`/`docker inspect` hoặc `docker logs` có thể lộ infrastructure topology, mounts, image references, internal URLs và data. “Read-only” chỉ nghĩa không chủ động sửa state bằng lệnh đó, **không nghĩa dữ liệu có thể chia sẻ tự do**.

### 27.9. Môi trường phát triển và production cần chính sách khác nhau

Trong lab có thể mở shell để học; trên production nên ưu tiên metrics, app health endpoints, logs đã redacted, debug mode có phê duyệt và cấu hình declarative. Không cài package manager/debug tools vào running container production nếu không có kế hoạch/ủy quyền.

### 27.10. Lưu ý khi chạy command qua SSH

Một lệnh `ssh remote 'sh -c ...'` đi qua các parser local/remote có thể khác. Nếu trộn dữ liệu không tin cậy vào command string, có rủi ro command injection. Dùng argument boundaries/protocol được công bố, quoting theo đúng shell context, và không tự xây lệnh có token qua nhiều lớp parsing.

## 28. Tình huống thực tế: nhận diện ranh giới bị nhầm

### 28.1. Tình huống A — Biến ở SSH shell khác process app

Người vận hành SSH vào host, `export APP_MODE=debug` rồi gọi `docker exec container env`. App vẫn chạy production.

**Phân tích:** `export` sửa environment của SSH shell/child; container exec/app process có môi trường riêng. Docker exec không cập nhật PID 1. Hãy xác minh runtime env config và app effective setting, không restart khi chưa xác định nguyên nhân.

### 28.2. Tình huống B — Host có binary nhưng container không

Trên host lệnh `curl` chạy, trong image distroless `curl: not found`.

**Phân tích:** container có filesystem và `PATH` riêng, không chứa curl. App có thể vẫn hoạt động bình thường. Dùng diagnostic khác hoặc image/debug workflow được duyệt, không cài package vào production instance theo thói quen.

### 28.3. Tình huống C — Cổng publish đúng nhưng app chỉ bind localhost

Container app lắng nghe `127.0.0.1:3000` trong namespace riêng, host publish `8080:3000` nhưng client bên ngoài không kết nối được.

**Phân tích:** port mapping không tự khiến socket trên container loopback nhận traffic qua interface khác. Kiểm tra listener, namespace, firewall và policy; nếu cần đổi bind address, đánh giá bề mặt mạng trước.

### 28.4. Tình huống D — File host được sửa, app vẫn giữ dữ liệu cũ

Một bind mount ánh xạ file vào container, người dùng thay file ở host nhưng app vẫn dùng config trước đó.

**Phân tích:** Có thể là sai mount source, path bị mount che, file replace/watch semantics hoặc app cache config lúc startup. Xác minh bytes và app reload contract, không chỉ chạy `cat` một lần.

### 28.5. Tình huống E — Pod mới được đặt lên node khác

App trước đó phụ thuộc một file trong host directory của Node A. Pod recreate trên Node B không có file.

**Phân tích:** node-local path không phải distributed persistent storage. Cần storage/config source đúng mô hình, placement constraints được kiểm soát và backup/rollout policy.

### 28.6. Tình huống F — Sidecar ping localhost được nhưng không thấy process app

Trong cùng Kubernetes Pod, sidecar có thể gọi app qua `localhost:3000`, nhưng `ps` sidecar không hiển thị PID app.

**Phân tích:** Pod containers chia sẻ network namespace, không nhất thiết chia sẻ PID namespace. Đây không phải bằng chứng app đã chết.

### 28.7. Tình huống G — ConfigMap đã đổi mà env vẫn cũ

Update ConfigMap thành công, app có `APP_MODE` từ `envFrom` nhưng không đổi value khi chạy.

**Phân tích:** Environment của process đã được tạo trước đó không live-sync. Thường cần Pod recreation/rollout theo chính sách; không dùng `kubectl exec export ...` để “sửa” app process cũ.

### 28.8. Tình huống H — Container root vẫn bị từ chối quyền mount

`id -u` trả 0 nhưng ghi vào mount thất bại.

**Phân tích:** Mount có thể readonly, user namespace mapping, host ACL, MAC, capabilities hoặc filesystem policy. Không cấp privileged hoặc chmod rộng trước khi xác minh operation và tài nguyên.

### 28.9. Tình huống I — Docker Desktop khác Linux VM backend

Người dùng trên Windows mở PowerShell, chạy Docker Desktop Linux container và thấy `uname -r` là Linux.

**Phân tích:** Linux container chia sẻ kernel Linux của backend VM. Không suy Linux process đó thuộc Windows kernel, cũng không dùng Windows path cho app trong container mà không có mount translation.

### 28.10. Tình huống J — Container vẫn Running nhưng app không nhận traffic

Pod/instance còn sống, nhưng health check/requests fail.

**Phân tích:** Process alive không đảm bảo readiness hoặc nghiệp vụ đúng. Kiểm tra health contract, listener, dependencies, startup state, lỗi tài nguyên và status. Đừng “chữa” bằng restart node trước khi điều tra.

## 29. Bài tập tự kiểm tra và đáp án

Các bài tập dựa trên **mô hình container Linux phổ biến**, trừ khi đề nêu khác. Một số trường hợp thực tế có cấu hình riêng (host networking, privileged mode, shared PID namespaces), do đó hãy đọc điều kiện trước khi kết luận.

### Bài tập A — Ba lớp là gì?

**Hỏi:** Phân biệt host, container instance và application process.

**Đáp án:** Host cung cấp OS/kernel, resources và runtime; container instance là một môi trường process được runtime tạo với mounts/namespaces/config; application process là chương trình thực thi có env, argv, cwd, UID, state và lifecycle riêng.

### Bài tập B — Linux container dùng kernel của ai?

Một image Linux dựa trên Alpine chạy trên Docker Desktop Windows.

**Đáp án:** Linux container dùng kernel Linux của backend VM/host Linux do Desktop quản lý, không dùng Windows kernel trực tiếp. Alpine là userland/image, không phải một kernel riêng.

### Bài tập C — SSH vào host khác Docker exec

Người vận hành SSH vào VM và chạy `pwd`, sau đó `docker exec container pwd`.

**Đáp án:** Lệnh đầu xem cwd của process remote SSH shell, lệnh thứ hai xem cwd của process được tạo trong container. Hai đường dẫn không bắt buộc giống nhau.

### Bài tập D — Docker exec có đang thay app environment không?

Shell exec trong container chạy:

~~~sh
APP_MODE=debug
export APP_MODE
~~~

**Đáp án:** Không. Chỉ môi trường của shell exec và child tạo sau bị tác động; app process đã chạy không tự nhận thay đổi.

### Bài tập E — Host file path và container path

Host file `/srv/data/items.json` được bind mount vào container tại `/data`.

**Hỏi:** App trong container nên dùng đường dẫn nào?

**Đáp án:** Trong mount view của container, `/data/items.json` (giả định mount/source đúng). `/srv/data/items.json` là host path, không tự có trong container.

### Bài tập F — Mount che nội dung image

Image có `/app/default.json` nhưng runtime mount một directory rỗng vào `/app`.

**Đáp án:** Nội dung image ở path `/app` có thể bị che bởi mount. Không suy file “mất khỏi image” chỉ vì container không nhìn thấy nó.

### Bài tập G — Container writable layer bền vững thế nào?

Người dùng sửa file trực tiếp trong một running container rồi recreate instance từ image.

**Đáp án:** Thay đổi trong writable layer của instance cũ có thể không còn ở instance mới; cần image/config store/volume theo mục đích. Restart và recreate không phải lúc nào có cùng tác động.

### Bài tập H — Localhost trỏ đi đâu?

Một app trong container có network namespace riêng gọi `127.0.0.1:5432` để tới Postgres trên host.

**Đáp án:** Loopback trỏ tới namespace container, không phải host; cần endpoint/routing được cấu hình theo nền tảng. Không dùng hostname `localhost` để suy truy cập host.

### Bài tập I — Published port và container port

Một runtime publish host `8080` tới container `3000`.

**Đáp án:** Client từ host/remote theo policy truy cập cổng host 8080; app thực lắng nghe cổng 3000 ở network namespace container. Kết nối còn phụ thuộc listener/firewall/routing.

### Bài tập J — Kubernetes Pod có hai containers

**Hỏi:** Hai containers trong cùng Pod có thể dùng localhost để kết nối nhau không? Có chắc thấy PID của nhau không?

**Đáp án:** Thông thường có network namespace chung nên localhost có thể kết nối tới listener của nhau; **không mặc định chia sẻ PID namespace**. Cần `shareProcessNamespace` phù hợp nếu muốn quan sát process khác.

### Bài tập K — Kubernetes namespace và Linux namespace

**Hỏi:** Có phải cùng một khái niệm không?

**Đáp án:** Không. Kubernetes namespace tổ chức/đặt phạm vi API resources; Linux namespaces thay đổi góc nhìn kernel resources của process.

### Bài tập L — ConfigMap đổi nhưng environment app không đổi

App có `APP_MODE` từ ConfigMap qua `envFrom`, rồi ConfigMap được update.

**Đáp án:** Process app không tự nhận giá trị mới vì environment được cấp khi process tạo. Thường cần Pod recreation/rollout theo quy trình để app nhận mới.

### Bài tập M — ConfigMap mount đã cập nhật, app vẫn cũ

App đọc file ở startup rồi cache cấu hình. Kubelet đã cập nhật projected volume.

**Đáp án:** Tệp có thể mới nhưng app chưa re-read. Xác minh reload support hoặc restart theo policy. Với `subPath`, file mounted có thể còn không nhận cập nhật tự động.

### Bài tập N — Secret có ở mọi container trong Pod không?

Secret được mount chỉ trong app container. Sidecar cùng Pod có tự thấy không?

**Đáp án:** Không. Mount/env được khai báo theo từng container; cùng Pod/network không đồng nghĩa chia sẻ mọi filesystem hoặc secrets.

### Bài tập O — Root trong container

`id -u` trả 0, nhưng ghi mount bị từ chối.

**Đáp án:** Có thể mount readonly, host ACL, UID mapping, capabilities hoặc security policy. Root inside không tự là toàn quyền host; không vội bật privileged/chmod rộng.

### Bài tập P — cgroup memory

Host còn RAM trống nhưng container app bị OOMKilled.

**Đáp án:** Container có thể chạm giới hạn memory cgroup riêng, khác RAM tổng node. Xem resource limits/usage và OOM events.

### Bài tập Q — Inspect env và mode hiệu lực

`docker inspect` cho `APP_MODE=production`, app log mode `summary`, app CLI flag là `--mode summary`.

**Đáp án:** Nếu app quy định CLI thắng env, effective mode `summary`. Inspect chỉ cho runtime spec, không tự giải thích application precedence.

### Bài tập R — Docker logs không có lỗi

App ghi log vào file trong container mà không forward stdout/stderr.

**Đáp án:** `docker logs` có thể không thấy. Cần xác định logging sink/driver và quyền xem dữ liệu; không kết luận “không có log”.

### Bài tập S — Docker exec không có Bash

`docker exec app bash` báo not found.

**Đáp án:** Image tối giản có thể không chứa Bash. Dùng diagnostic khác được phê duyệt, không tự xem container đã hỏng.

### Bài tập T — PATH Windows/Linux

Windows host có `C:\Tools` trong PATH, Linux container không tìm được executable đó.

**Đáp án:** PATH syntax, filesystem và executable ABI khác nhau; không tự dùng Windows path trong container. Cần image/runtime/mount thích hợp theo nền tảng.

### Bài tập U — Running có nghĩa Ready?

Pod phase Running nhưng app health check không đạt.

**Đáp án:** Chưa được tự chuyển traffic vào instance chỉ vì Running. Readiness là điều kiện khác, cần app health contract.

### Bài tập V — Bind mount read-only

Container mount `/data` read-only nhưng app gọi open file chế độ ghi.

**Đáp án:** Có thể bị từ chối dù UID 0; đây là mount/security policy. Đừng dùng chmod rộng để “khắc phục”.

### Bài tập W — Docker Desktop host kernel

Trên macOS, Docker Linux container báo Linux kernel.

**Đáp án:** Container dùng Linux kernel của backend VM; không tự cài kernel riêng.

### Bài tập X — Host networking

Container dùng host network namespace. `localhost` có còn là loopback độc lập như bridge network không?

**Đáp án:** Không theo mô hình host networking: network namespace của host được chia sẻ. Cần xét lại exposure/security policy.

### Bài tập Y — Shell profile và service

User chỉnh `~/.bashrc` rồi restart container app không dùng login Bash.

**Đáp án:** Không có bảo đảm app nhận biến trong user Bash profile. Cần truyền cấu hình qua image/runtime/entrypoint/app theo contract.

### Bài tập Z — Chọn bằng chứng đúng

Người vận hành có `docker exec env` và app diagnostic cung cấp effective mode.

**Đáp án:** App diagnostic có contract thường phù hợp để biết mode app đã áp dụng; docker exec env chỉ mô tả process exec mới. Tuy nhiên cần xem độ tin cậy, thời gian/caching và phối hợp metadata.

### 29.1. Bảng Đúng/Sai

| Nhận định | Đúng/Sai | Lý do |
| --- | --- | --- |
| “Linux container luôn có kernel riêng” | Sai | Thường dùng chung kernel host/VM |
| “Host luôn là laptop đang gõ lệnh” | Sai | Có thể là VM/node/backend |
| “Image và container instance là một” | Sai | Instance có runtime config/state |
| “Docker exec shell chính là app process” | Sai | Exec tạo process mới |
| “Export biến ở SSH shell cập nhật app cũ” | Sai | Environment theo process |
| “Host có binary là image chắc có binary” | Sai | Filesystem khác |
| “Cùng path text luôn là cùng file” | Sai | Mount views khác |
| “Bind mount chỉ copy file một lần” | Sai | Mapping filesystem, không chỉ copy |
| “Writable layer chắc còn khi recreate” | Sai | Instance state có thể mất |
| “Localhost là loopback của network namespace” | Đúng | Phụ thuộc namespace hiện tại |
| “Publish port tự làm app bind mọi interface” | Sai | App listener riêng |
| “EXPOSE tự public port ra ngoài” | Sai | Metadata/intention |
| “Containers cùng Pod thường dùng chung network” | Đúng | Pod network model |
| “Containers cùng Pod mặc định chia sẻ PID namespace” | Sai | Cần tùy chọn |
| “Kubernetes namespace giống Linux namespace” | Sai | Khác lớp khái niệm |
| “Container root luôn là host admin” | Sai | Mapping/policies/capabilities |
| “Non-root container tự an toàn tuyệt đối” | Sai | Vẫn có quyền/secrets |
| “OOM dù host còn RAM có thể xảy ra” | Đúng | Cgroup memory limit |
| “ConfigMap env tự live-sync” | Sai | Environment startup snapshot |
| “File config mới buộc app tự reload” | Sai | Tùy app |
| “Docker exec env chứng minh app in-memory config” | Sai | Exec process khác |
| “Pod Running chứng minh app Ready” | Sai | Readiness riêng |
| “Docker logs có mọi log file của app” | Sai | Tùy logging sink |
| “Docker Desktop Linux có thể dùng backend VM” | Đúng | Phụ thuộc OS/backend |
| “Lệnh read-only không có rủi ro thông tin” | Sai | Metadata/logs có thể nhạy cảm |
| “Sửa declarative source-of-truth bền hơn sửa tay instance” | Đúng | Reconcile/recreate |

## 30. Checklist nhận diện đúng host, container và ứng dụng

- [ ] Tôi biết module này xử lý **môi trường hệ điều hành/shell**, không chỉ config của một ngôn ngữ?
- [ ] Tôi đã xác định máy local, remote host, VM và node nào đang được xét?
- [ ] Tôi biết Docker CLI đang trỏ tới daemon/context nào?
- [ ] Với Kubernetes, tôi xác định đúng cluster, namespace, Pod và container?
- [ ] Tôi biết “namespace Kubernetes” khác “namespace Linux kernel”?
- [ ] Tôi phân biệt image, container instance và process ứng dụng?
- [ ] Tôi không xem Dockerfile là toàn bộ runtime config hiệu lực?
- [ ] Tôi phân biệt environment của host shell, container exec shell và app process?
- [ ] Tôi biết environment là thuộc tính process, không phải một bảng toàn cục live-sync?
- [ ] Tôi không suy biến vừa `export` ở shell mới sẽ cập nhật app đã chạy?
- [ ] Tôi biết process nào là entrypoint/PID 1 và process nào thực thi nghiệp vụ?
- [ ] Tôi phân biệt PID của host với PID trong container namespace?
- [ ] Tôi không xem `docker exec` hay `kubectl exec` là “đăng nhập vào app process cũ”?
- [ ] Tôi đã xác minh app có đọc env, flags hay config file và ưu tiên nguồn nào?
- [ ] Tôi hiểu một ứng dụng có thể giữ config trong memory sau khi file đổi?
- [ ] Tôi biết environment cập nhật qua ConfigMap thường cần Pod recreation để áp dụng?
- [ ] Tôi biết projected ConfigMap/Secret mounts có thể cập nhật trễ hoặc bị ảnh hưởng bởi subPath?
- [ ] Tôi không xem base64 của Secret là encryption?
- [ ] Tôi không in secrets từ env, inspect, log hoặc API resources khi debug?
- [ ] Tôi biết source-of-truth của config là image/spec/config store nào?
- [ ] Tôi phân biệt host file path với container filesystem view?
- [ ] Tôi đã xác minh bind mount source/destination và mount flags?
- [ ] Tôi biết mount có thể che file có sẵn trong image?
- [ ] Tôi biết writable layer của một instance có thể mất khi recreate?
- [ ] Tôi không xem volume là đồng nghĩa file được backup và bảo vệ đầy đủ?
- [ ] Tôi phân biệt working directory của shell với cwd của app process?
- [ ] Tôi biết `WORKDIR` trong image không bảo đảm app không gọi `chdir`?
- [ ] Tôi không mặc định PATH của host cũng tồn tại trong container?
- [ ] Tôi không dựa vào alias của host shell để tìm executable trong container?
- [ ] Tôi xác minh image có binary/interpreter/dependencies phù hợp OS/architecture?
- [ ] Tôi phân biệt Linux container kernel với userland/distribution của image?
- [ ] Tôi biết Linux container trên Docker Desktop có thể dùng backend VM?
- [ ] Tôi phân biệt PowerShell Windows, WSL Bash, Linux container và Windows container?
- [ ] Tôi không dùng Linux `/proc` diagnostics như quy tắc chung cho Windows container?
- [ ] Tôi xác định network namespace trước khi diễn giải `localhost`?
- [ ] Tôi phân biệt host port, container port, app bind address và published port?
- [ ] Tôi biết `EXPOSE` trong image không tự publish port?
- [ ] Tôi không thay app bind sang `0.0.0.0` mà không xem xét security exposure?
- [ ] Tôi biết containers trong cùng Kubernetes Pod thường chia sẻ network, không mặc định PID?
- [ ] Tôi dùng service discovery/DNS phù hợp thay vì hard-code Pod IP khi cần bền vững?
- [ ] Tôi không xem ping thành công là bằng chứng HTTP/TLS/application auth thành công?
- [ ] Tôi xác định UID/GID/capabilities và permission của **process thật**?
- [ ] Tôi không coi root container là toàn quyền host hoặc cô lập tuyệt đối?
- [ ] Tôi không bật privileged/host mounts để “sửa lỗi” khi chưa hiểu root cause?
- [ ] Tôi đã kiểm tra UID mapping, ACL và read-only mount khi gặp Permission denied?
- [ ] Tôi biết Docker socket/control-plane credentials có thể mang quyền lớn?
- [ ] Tôi hiểu cgroups limits khác tổng RAM/CPU của node?
- [ ] Tôi biết container Running khác app Ready/healthy?
- [ ] Tôi đã xét signal forwarding, PID 1, graceful shutdown và zombie reaping?
- [ ] Tôi không restart host để xử lý vấn đề chỉ thuộc một process/container?
- [ ] Tôi dùng health checks/logs/metrics có contract và chọn đúng instance/time window?
- [ ] Tôi tránh dump logs có token/customer data ra bên ngoài?
- [ ] Tôi xác minh Docker/Kubernetes context trước lệnh đổi trạng thái?
- [ ] Tôi ưu tiên diagnostics chỉ đọc, phạm vi hẹp và được ủy quyền?
- [ ] Tôi có khả năng phân biệt lệnh đọc metadata với lệnh tạo/restart/xóa resource?
- [ ] Tôi ghi context, container/PID, working directory, source config và thời điểm cho bằng chứng?
- [ ] Tôi đã kiểm thử giả thuyết bằng một phép quan sát có thể bác bỏ nó?
- [ ] Tôi có kế hoạch rollback/recreate/reload nếu cần thay configuration?
- [ ] Tôi kiểm tra kết quả nghiệp vụ thật thay vì chỉ tin Pod/container Running?
- [ ] Tôi có runbook để lần sau xác định được môi trường mà không cần đoán?

### 30.1. Câu hỏi chốt từng tầng

| Tầng | Cần trả lời |
| --- | --- |
| Host / VM / node | Hệ điều hành/kernel nào, daemon/context nào, identity và tài nguyên nào? |
| Container / Pod | Image, mounts, namespaces, network, runtime args/env, quotas và security settings nào? |
| App process | PID/argv/cwd/env hiệu lực, file đã load, listener, user permissions và health nào? |
| Shell chẩn đoán | Process được tạo ở đâu, có cùng context với app không? |
| Automation caller | Đang điều khiển đúng target chưa, exit/status/output có được kiểm tra không? |

### 30.2. Mẫu “context statement” trước khi chẩn đoán

~~~text
Tôi đang thao tác từ:
  local shell -> SSH vào remote node -> Docker/Kubernetes API

Tôi đang quan sát:
  container instance / Pod container: <đã xác minh>
  target application process: <đã xác minh>
  resource: <file path / network endpoint / env key / service>
  source of evidence: <spec / exec process / app diagnostic / logs>
  thời điểm: <timestamp thực tế>
  mức quyền: <được phép, hạn chế>

Điều tôi biết:
  <bằng chứng cụ thể, không chứa secret>

Điều tôi chưa thể kết luận:
  <app config hiệu lực / mount state / permissions / health, nếu chưa đủ>

Bước tiếp theo:
  <phép kiểm tra chỉ đọc, phạm vi nhỏ nhất>
~~~

### 30.3. Năm quy tắc nhớ nhanh

1. **Host không đồng nghĩa container.** Host/VM/node cấp kernel và tài nguyên; container có góc nhìn và cấu hình được runtime xác lập.
2. **Container không đồng nghĩa application process.** Mỗi process có environment, cwd, credentials, arguments và state riêng.
3. **Shell chẩn đoán không đồng nghĩa process cần chẩn đoán.** `docker exec`/`kubectl exec` tạo process mới; nó không tự mang in-memory state của app.
4. **Cùng tên không có nghĩa cùng tài nguyên.** `localhost`, `/app/config`, `PATH` và PID đều cần context/namespace.
5. **Quan sát trước, thay đổi sau.** Xác định context, permission, nguồn config, exit/log/health và tác động rồi mới thực hiện thay đổi theo quy trình được phê duyệt.

**Kết luận:** khi làm việc với **môi trường từ xa**, cần luôn phân biệt **máy chủ (host/node/VM)**, **container/Pod** và **tiến trình ứng dụng bên trong**. Linux container thường chia sẻ kernel host/VM nhưng có thể được cô lập filesystem, PID, network, user và tài nguyên; application process lại có `PATH`, environment, cwd, permissions, config và lifecycle riêng. Một shell mở bằng SSH, `docker exec` hoặc `kubectl exec` là một process/context quan sát, không bảo đảm phản ánh toàn bộ trạng thái của app đang chạy. Muốn tự động hóa Bash/PowerShell và vận hành an toàn, hãy xác minh **đúng cluster/daemon/host, container, process và resource**, phân biệt config tại startup với effective runtime state, xử lý cổng/mount/quyền đúng ranh giới, bảo vệ secrets và chỉ can thiệp sau khi đã có bằng chứng cùng phương án rollback. Đó là nền tảng để chẩn đoán, triển khai và tái hiện lỗi mà không nhầm môi trường hoặc mở rộng quyền ngoài ý muốn.
