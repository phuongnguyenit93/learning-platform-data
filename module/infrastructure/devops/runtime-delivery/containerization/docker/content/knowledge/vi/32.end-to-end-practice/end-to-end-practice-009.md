# Mô phỏng lỗi cổng, DNS, quyền ghi và thiếu bộ nhớ

Một nhóm vừa đóng gói API thành Docker image, chạy bằng Docker Compose và thấy container hiển thị `Up`. Trình duyệt không mở được API qua host port; service frontend đôi lúc báo không tìm thấy hostname; một tác vụ ghi file báo `Permission denied`; service khác đột ngột thoát với mã 137. Nếu chỉ thử `docker compose restart`, bốn lỗi vẫn có thể tái diễn vì chúng phát sinh ở **bốn ranh giới khác nhau**: chuyển tiếp cổng, phân giải tên trên network, quyền filesystem và tài nguyên bộ nhớ/cgroup.

Bài thực hành thuộc chương **Thực hành tổng hợp** của module Docker, kết nối kiến thức Docker Engine, image/container, Compose, bridge network, volume, process/healthcheck, cgroup, phân quyền và troubleshooting. Người học sẽ tạo **một Compose project cách ly**, cố ý gây bốn lỗi, thu thập bằng chứng, giải thích nguyên nhân gốc, sửa đúng lớp và kiểm chứng lại — **không cần tắt firewall, nâng container thành privileged hoặc xóa dữ liệu ngoài lab**.

**Đầu ra mong đợi:** một bảng chứng cứ trước/sau cho từng sự cố, bốn chẩn đoán phân biệt rõ nguyên nhân, cấu hình lab sau khi sửa và runbook xử lý cùng loại lỗi trên staging/production. Không coi việc một container tự khởi động lại là kết thúc sự cố.

## 1. Tư duy end-to-end: từ client tới ứng dụng và tài nguyên

~~~mermaid
flowchart TD
    CLIENT["Host browser / curl"] --> PUB["Host IP:HOST_PORT"]
    PUB --> MAP["Docker port publishing"]
    MAP --> LISTEN["Container IP:APP_PORT<br/>application listener"]
    PROBE["Container probe"] --> DNS["Docker DNS / service name"]
    DNS --> LISTEN
    LISTEN --> APP["Application process"]
    APP --> FS["Writable volume / UID / ACL"]
    APP --> MEM["Cgroup memory / OOM policy"]
    FS --> RESPONSE["Ứng dụng hoàn thành tác vụ"]
    MEM --> RESPONSE
~~~

Bốn loại lỗi này có thể xảy ra độc lập, nhưng từ góc nhìn người dùng đều có thể biểu hiện là request thất bại, timeout hoặc HTTP 5xx.

| Nhóm lỗi | Câu hỏi chẩn đoán đúng | Phép đo quan trọng |
|---|---|---|
| **Cổng** | Host port đang chuyển tới đúng container port không? App đang listen cổng nào? | `docker compose port`, health nội bộ, HTTP từ host |
| **DNS** | Tên `api` có phân giải từ **container đang gọi** không? Hai service có cùng network không? | `socket.getaddrinfo` từ probe, network attachment |
| **Quyền ghi** | App UID có quyền ghi **đúng mount target** và filesystem có writable không? | `id`, `ls -ld`, Python ghi thử vào volume, logs |
| **Bộ nhớ** | Container bị kernel OOM kill, lỗi ứng dụng hay signal khác? Limit và memory peak là gì? | `docker inspect .State.OOMKilled`, ExitCode, logs, cgroup |

### 1.1. Từ “có lỗi” tới “có bằng chứng”

Dùng chuỗi:

~~~text
Triệu chứng từ đúng client
    → Xác định tầng đang hỏng
    → Kiểm tra có đối chứng tại tầng trước/sau
    → Đề xuất một thay đổi nhỏ
    → Áp dụng đúng phạm vi lab
    → Kiểm tra lại cùng client + log + trạng thái
    → Ghi nguyên nhân gốc và cách ngăn tái diễn
~~~

Không sửa đồng thời `ports`, hostname, UID và memory limit: khi tất cả thay đổi cùng lúc, không còn biết biện pháp nào là nguyên nhân của kết quả.

### 1.2. Bảng phân biệt một số thông báo

| Thông báo / dấu hiệu | Gợi ý | Chưa thể khẳng định |
|---|---|---|
| `Could not resolve host` hoặc `Name or service not known` | DNS / tên / network scope | App đã chết |
| `Connection refused` | Có thể không có listener hoặc bị chủ động reject | Luôn do firewall |
| `Connection timed out` | Route, firewall DROP, host/ứng dụng không phản hồi | Chỉ do Docker DNS |
| HTTP 200 bên trong API, host fail | Port mapping, bind address, host path | Healthcheck đủ cho end-to-end |
| `PermissionError: [Errno 13]` | UID/GID/ACL/file mode/SELinux hoặc policy | Giải bằng `chmod 777` |
| `Read-only file system` | Rootfs/mount được đặt read-only | Cùng nguyên nhân UID |
| Exit code `137` | Process nhận SIGKILL (128+9), có thể OOM | Chắc chắn OOMKilled |
| `OOMKilled=true` | Runtime ghi nhận container bị OOM kill | Memory limit nên tăng vô điều kiện |
| Exit code `1` + traceback | App exception / config / permission | Docker Engine hỏng |

**Quan trọng:** Một container `healthy` chỉ chứng minh *healthcheck của container* đạt; một healthcheck gọi loopback chưa chắc thấy lỗi host publishing/DNS giữa service.

## 2. Ranh giới an toàn và điều kiện thực hiện lab

Lab mô phỏng có chủ ý các lỗi; **không chạy trên production, không dùng Docker context chưa được phép**. Các lệnh dưới đây là hướng dẫn cho máy cá nhân hoặc Engine sandbox được giao.

### 2.1. Điều kiện tối thiểu

- Docker Engine chạy Linux containers, hỗ trợ Docker Compose plugin và user-defined bridge network.
- Có thể pull image `python:3.12-alpine`, hoặc thay bằng image Python cùng tính năng đã được tổ chức cho phép. Tag trong lab là tiện cho học tập; production nên chọn digest được kiểm duyệt.
- Có tối thiểu khoảng 512 MiB bộ nhớ host/VM còn trống cho các container lab; bài kiểm OOM dùng cgroup hard limit nên yêu cầu backend thực thi giới hạn.
- Có host port IPv4 loopback **18088** đang trống. Nếu bị chiếm, chọn một host port khác và thay nhất quán trong file/lệnh.
- Có quyền tạo **project, network, named volume lab**. Lab không tạo thư mục bind trên host và không mount Docker socket.
- Đang ở thư mục thực hành riêng, ví dụ `docker-e2e-fault-lab`; không dùng cùng thư mục với Compose project khác.
- Xác nhận project name `e2e-fault-lab-009` chưa trùng với project đang tồn tại; nếu trùng, đổi `name:` cho lab và kiểm lại tài nguyên.

### 2.2. Những hành động không làm

- Không chạy `--privileged`, `network_mode: host`, `pid: host` hoặc cấp `CAP_SYS_ADMIN`.
- Không tắt UFW/firewalld, không mở port Docker API và không sửa daemon.json.
- Không chạy `docker system prune`, `docker volume prune` hoặc `docker compose down -v` trên một Engine dùng chung.
- Không thực hiện thử OOM trên server đang thiếu memory hoặc đang có workloads quan trọng.
- Không dùng registry/database/secret production trong project lab.
- Không chạy `chown -R` trên thư mục production. Lab chỉ đổi owner ở **named volume riêng**, bằng helper container có phạm vi mount hẹp.
- Không chạy thử nghiệm stress vô hạn; service memory test trong bài không restart và chỉ cấp phát lượng nhỏ có trần.

### 2.3. Kiểm Docker context và tên project

~~~bash
docker context show
docker info --format 'engine={{.Name}} os={{.OperatingSystem}}'
docker compose version
docker compose ls
docker volume ls
~~~

Cần nhận diện đúng Engine. Với Docker Desktop, Engine nằm trong Linux VM/WSL, tài nguyên VM có thể khác số liệu RAM host. Với remote Docker context, mọi container/volume/cgroup trong lab sẽ được tạo **trên daemon host remote**; không mặc định lệnh chạy từ laptop là an toàn.

## 3. Kiến trúc lab: một project, bốn lỗi có thể cô lập

~~~mermaid
flowchart LR
    HOST["Browser/curl trên host"] -->|"127.0.0.1:18088"| PUB["Docker published port<br/>cố ý map sai 8081"]
    PUB -.-> API["api:8080<br/>Python HTTP server"]
    PROBE["probe container<br/>API_HOST sai"] -->|"DNS lookup"| API
    WRITER["writer UID 10001"] -->|"write /data"| VOL["writer_data volume<br/>owner root 0700"]
    ADMIN["perms helper<br/>lab-only UID 0"] -->|"change owner"| VOL
    OOM["memstress<br/>48 MiB cgroup"] --> PRESSURE["Phân bổ bộ nhớ 96 MiB"]
~~~

| Compose service | Vai trò | Trạng thái khởi đầu |
|---|---|---|
| `api` | HTTP server cổng 8080, healthcheck localhost | Host publishing cố ý chuyển tới 8081 |
| `probe` | Container client trên cùng bridge network | `API_HOST=api-typo.invalid` (sai tên) |
| `perms` | Helper sửa quyền **chỉ cho volume lab** | Có thể đặt owner root:root, mode 0700 |
| `writer` | Process non-root UID/GID 10001 ghi file | Bị từ chối nếu volume root:root mode 0700 |
| `memstress` | Process cấp phát mảng và chạm memory pages | Bị giới hạn bộ nhớ 48 MiB, dùng cho quan sát OOM |
| `labnet` | User-defined bridge network của project | Service discovery bằng tên `api` |
| `writer_data` | Named volume riêng cho bài tập ghi file | Không chứa dữ liệu thật |

Để tránh các container thử nghiệm tự chạy không cần thiết, `probe`, `perms`, `writer` và `memstress` dùng **Compose profiles**. Khi gọi trực tiếp service bằng tên, Compose có thể kích hoạt service đó mà không cần bật toàn bộ profile.

## 4. Tạo một file `compose.yaml` có thể tái hiện

Trong thư mục `docker-e2e-fault-lab`, tạo chính xác một file `compose.yaml` sau. Cấu hình **cố tình chứa lỗi** ở port mapping và DNS mặc định — đây không phải cấu hình production.

~~~yaml
name: e2e-fault-lab-009

services:
  api:
    image: python:3.12-alpine
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=8m
    environment:
      BIND_ADDRESS: "0.0.0.0"
      PYTHONDONTWRITEBYTECODE: "1"
    command:
      - python
      - -u
      - -c
      - |
        import os
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path not in ("/", "/healthz"):
                    self.send_error(404)
                    return
                body = b"api-ok\n"
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        bind = os.environ.get("BIND_ADDRESS", "0.0.0.0")
        print(f"listen={bind}:8080", flush=True)
        ThreadingHTTPServer((bind, 8080), Handler).serve_forever()
    ports:
      - "127.0.0.1:18088:8081" # LOI CO Y: app nghe 8080
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz',timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s
    networks:
      - labnet

  probe:
    image: python:3.12-alpine
    profiles: ["tools"]
    environment:
      API_HOST: "api-typo.invalid" # LOI CO Y: sai DNS name
    networks:
      - labnet

  perms:
    image: python:3.12-alpine
    profiles: ["tools"]
    user: "0:0"
    volumes:
      - writer_data:/data
    command:
      - sh
      - -c
      - "chown 0:0 /data && chmod 700 /data && ls -ld /data"

  writer:
    image: python:3.12-alpine
    profiles: ["writing"]
    user: "10001:10001"
    read_only: true
    volumes:
      - writer_data:/data
    command:
      - python
      - -u
      - -c
      - |
        from pathlib import Path
        p = Path("/data/proof.txt")
        p.write_text("writer-ok\n", encoding="utf-8")
        print(f"wrote {p}", flush=True)

  memstress:
    image: python:3.12-alpine
    profiles: ["memory"]
    user: "10001:10001"
    read_only: true
    restart: "no"
    mem_limit: 48m
    memswap_limit: 48m
    command:
      - python
      - -u
      - -c
      - |
        import time
        blocks = []
        for i in range(24):
            block = bytearray(4 * 1024 * 1024)
            for offset in range(0, len(block), 4096):
                block[offset] = 1
            blocks.append(block)
            print(f"allocated={(i + 1) * 4}MiB", flush=True)
            time.sleep(0.05)
        print("allocation completed", flush=True)
        time.sleep(1)

networks:
  labnet:
    driver: bridge

volumes:
  writer_data:
~~~

### 4.1. Vì sao cấu hình này không chạm dữ liệu host?

Không có bind mount tới `/srv`, `/var/run/docker.sock` hay đường dẫn cá nhân. Tất cả data bài ghi được chứa trong volume `writer_data` có tên thực gắn prefix Compose project. Container `api` và `writer` chạy non-root và có root filesystem read-only. Helper `perms` chỉ được mount volume lab ở `/data`; nó **có UID 0 trong container**, nhưng **không có `--privileged` hoặc Docker socket**. Với production, thao tác thay owner cần được quản trị riêng và không mặc định dùng root helper.

### 4.2. Lý do chọn Python standard library

`http.server` và `urllib.request`/`socket` cho phép thử HTTP, DNS và filesystem mà không cài curl, dig, netcat, npm hay công cụ chẩn đoán vào image production. Container Python ở đây chỉ phục vụ **lab**, không phải web server production có TLS, auth hoặc chống tấn công phù hợp.

### 4.3. Vì sao cố ý map sai 18088:8081?

App gọi `ThreadingHTTPServer(..., 8080)`; healthcheck của container gọi `127.0.0.1:8080` nên có thể healthy. Nhưng published port của host chuyển đến **container port 8081**, nơi không có listener. Điều này minh họa **healthcheck pass không chứng minh host reachability**.

### 4.4. Vì sao đặt `API_HOST=api-typo.invalid`?

Đây là hostname sai có hậu tố `.invalid` dành cho kiểm thử name resolution; nó **không phải service name `api`** trong Compose network. Các container cùng network sẽ tìm nhau bằng service name hoặc alias đã cấu hình; Docker embedded DNS không tự đoán từ lỗi chính tả.

### 4.5. Vì sao phải chạm từng trang bộ nhớ ở service `memstress`?

Hệ điều hành có thể cấp phát địa chỉ ảo mà chưa thực sự cam kết toàn bộ physical pages. Vòng lặp gán `block[offset]=1` ở mỗi page 4 KiB giúp quá trình sử dụng thực sự chạm bộ nhớ thay vì chỉ tạo một lời khai cấp phát; `mem_limit/memswap_limit` giới hạn ở cấp cgroup khi Engine hỗ trợ.

## 5. Preflight file Compose mà chưa tạo container

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config --profiles
docker compose config --volumes
docker compose config --images
~~~

Kỳ vọng `config --quiet` có exit code 0 nếu phiên bản Compose hiểu file và image/name hợp lệ về mặt cú pháp; các lệnh khác liệt kê service, profile, volume và image. Không được suy:

- File parse hợp lệ nghĩa là port 18088 rảnh.
- Docker tự biết app sẽ nghe 8080 chỉ vì `ports` có target 8081.
- Docker sẽ sửa hộ hostname `api-typo.invalid`.
- Python image an toàn dùng production mà không qua registry policy.
- Docker Desktop/remote Engine sẽ thực thi memory cgroups giống mọi Linux host.

Nếu `memswap_limit` không được Engine/Compose hỗ trợ, phải ghi nhận **lab memory không chạy được như thiết kế** trên host đó; không báo OOM PASS từ kết quả giả định. Chọn Linux Engine/sandbox hỗ trợ hoặc làm phần memory như tabletop.

## 6. Bảng đo baseline trước khi gây lỗi

Lab khởi đầu có chủ ý hai lỗi nhưng trước hết cần kiểm rằng **API sống đúng trong container**. Chỉ khởi chạy `api`:

~~~bash
docker compose up -d api
docker compose ps -a
docker compose logs --tail 30 api
~~~

Lệnh `docker compose up -d api` có thể pull image nếu local chưa có; chỉ thực hiện trên Engine được phép. Khi service sẵn sàng, logs phải có dòng tương tự:

~~~text
listen=0.0.0.0:8080
~~~

Kiểm health bên trong:

~~~bash
docker compose exec -T api python -c \
  'import urllib.request; r=urllib.request.urlopen("http://127.0.0.1:8080/healthz",timeout=3); print(r.status, r.read().decode()); r.close()'
~~~

Kỳ vọng in HTTP `200` và `api-ok`. Không cần chờ app có TLS: Python test server chỉ dùng HTTP trong lab.

Thử từ probe container cùng network:

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import urllib.request; r=urllib.request.urlopen("http://api:8080/healthz",timeout=3); print(r.status, r.read().decode()); r.close()'
~~~

Kỳ vọng cũng `200 api-ok`. Dòng này **cố ý dùng hostname đúng là `api`**, không dùng biến `API_HOST` sai; nhờ vậy chứng minh network/HTTP ổn trước khi tái hiện lỗi DNS ở bài riêng.

Bảng:

| Vị trí kiểm | URL | Kỳ vọng |
|---|---|---|
| Trong `api` | `127.0.0.1:8080/healthz` | 200 |
| Từ `probe` cùng `labnet` | `api:8080/healthz` | 200 |
| Host published port | `127.0.0.1:18088/healthz` | **FAIL ở trạng thái khởi đầu** |
| Container healthcheck | Local port 8080 | Healthy dù host mapping sai |

Nếu hai test đầu không đạt, **chưa chuyển sang lỗi publish port**. Xem logs, image/Engine, network và app listener trước.

## 7. Sự cố thứ nhất — Host published port trỏ nhầm container port

### 7.1. Tái hiện đúng client path

Từ Docker host (Windows PowerShell dùng `curl.exe`):

~~~bash
curl -v --connect-timeout 3 http://127.0.0.1:18088/healthz
~~~

Lệnh được thiết kế không nhận HTTP 200. Tùy backend NAT/userland proxy, có thể thấy connection refused, reset, empty reply hoặc timeout. **Không gắn kết quả lab với một chuỗi lỗi duy nhất.**

Nhưng:

~~~bash
docker compose ps
docker compose logs --tail 20 api
docker compose port api 8081
~~~

sẽ cho thấy `api` có thể healthy, app listen 8080, và Docker publish **host 18088 tới container 8081**. `docker compose port api 8080` sẽ không có mapping host phù hợp trong cấu hình lỗi này.

### 7.2. Phân biệt ba port khác nhau

~~~text
Host IP:          127.0.0.1  (loopback host, không phải API container)
Host port:        18088
Mapped container: 8081       ← SAI
Application port: 8080       ← ĐÚNG
~~~

Docker port publishing không tự phát hiện process đang listen; metadata `EXPOSE 8080` (nếu có trong image) cũng **không tự thay mapping 8081 thành 8080**.

### 7.3. Sửa đúng một dòng

Trong `compose.yaml` đổi:

~~~yaml
ports:
  - "127.0.0.1:18088:8081"
~~~

thành:

~~~yaml
ports:
  - "127.0.0.1:18088:8080"
~~~

Giữ nguyên hostname, network, image và Docker firewall.

~~~bash
docker compose config --quiet
docker compose up -d api
docker compose port api 8080
curl -i --connect-timeout 3 http://127.0.0.1:18088/healthz
~~~

`docker compose up -d api` nhận thay đổi cấu hình port và có thể recreate container; `docker compose restart api` **không** áp dụng thay đổi host port binding đã tạo. Sau khi app ready, kỳ vọng host nhận `HTTP/1.0 200 OK` và body `api-ok`. Python `BaseHTTPRequestHandler` mặc định có thể dùng HTTP/1.0; đó không phải dấu hiệu hỏng.

### 7.4. Vì sao không mở port 18088 ra Internet để sửa?

Port sai nằm **bên trong mapping**. Đổi host bind từ `127.0.0.1` sang `0.0.0.0` không đổi container target 8081 và có thể làm lab public trên LAN. Không tắt firewall hoặc dùng `network_mode: host` khi nguyên nhân đã được chứng minh là `8081` thay vì `8080`.

## 8. Biến thể lỗi bind address: API healthy nhưng container khác không vào được

Bài chính mô phỏng lỗi cổng, nhưng cần phân biệt với một lỗi có dấu hiệu tương tự: ứng dụng chỉ bind `127.0.0.1` **bên trong container**.

Với port mapping **đã sửa về 18088:8080**, thay:

~~~yaml
environment:
  BIND_ADDRESS: "0.0.0.0"
  PYTHONDONTWRITEBYTECODE: "1"
~~~

thành:

~~~yaml
environment:
  BIND_ADDRESS: "127.0.0.1"
  PYTHONDONTWRITEBYTECODE: "1"
~~~

Áp dụng bằng:

~~~bash
docker compose up -d api
docker compose ps
~~~

Kỳ vọng:

- `docker compose exec api` gọi `127.0.0.1:8080`: **PASS**.
- Container `probe` gọi `api:8080`: **FAIL**, dù DNS `api` vẫn có thể resolve.
- Browser host gọi `127.0.0.1:18088`: **FAIL**, vì traffic được chuyển tới container IP nhưng app chỉ nhận loopback container.
- Healthcheck gọi nội bộ loopback có thể vẫn **healthy**.

Sửa `BIND_ADDRESS` về `0.0.0.0` và chạy `docker compose up -d api`, sau đó kiểm lại hai client paths. **`0.0.0.0` trong container là bind wildcard, không phải địa chỉ URL để client nhập, cũng không đồng nghĩa publish mọi host interface.**

### 8.1. Ghi hai nguyên nhân khác nhau vào ticket

| Lỗi | App loopback | Probe `api:8080` | Host `18088` | Nguyên nhân |
|---|---|---|---|---|
| Host map sang port 8081 | PASS | PASS | FAIL | Host publishing |
| App chỉ listen container 127.0.0.1 | PASS | FAIL | FAIL | App bind address |
| Cấu hình đúng | PASS | PASS | PASS | Đường đi lab đạt |

Đây là lý do phải kiểm từ **chính container → container cùng network → host**, không kết luận từ `healthy`.
## 9. Sự cố thứ hai — DNS sai từ container client

### 9.1. Đặt điều kiện trước khi test DNS

Trước phần này, bảo đảm đã khôi phục cấu hình:

~~~yaml
environment:
  BIND_ADDRESS: "0.0.0.0"
  PYTHONDONTWRITEBYTECODE: "1"
ports:
  - "127.0.0.1:18088:8080"
~~~

~~~bash
docker compose up -d api
docker compose ps
~~~

Nếu API chưa listen/không cùng network, lệnh client có thể fail ở **TCP/app layer**, khiến việc diễn giải lỗi DNS bị sai.

### 9.2. Tái hiện lỗi hostname từ đúng namespace

Service `probe` có:

~~~yaml
environment:
  API_HOST: "api-typo.invalid"
~~~

Chạy **trong probe container**:

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import os,socket; h=os.environ["API_HOST"]; print("lookup=",h,flush=True); print(socket.getaddrinfo(h,8080,type=socket.SOCK_STREAM))'
~~~

Kỳ vọng Python báo `socket.gaierror` / name resolution failure và lệnh kết thúc khác 0. Đây là **kết quả lỗi được chủ động tạo**, không phải dấu hiệu phải reset toàn bộ Docker. Hậu tố `.invalid` được dành cho các tên không hợp lệ trong DNS công cộng; trong những môi trường có DNS/hosts override đặc biệt vẫn cần kiểm kết quả thực.

**Tại sao chạy từ `probe`?** Docker embedded DNS hoạt động trong phạm vi network namespace và network attachments của container. Việc `nslookup api` trên laptop có thể thất bại là bình thường vì tên service Compose **không tự tồn tại trong DNS của host**.

### 9.3. Phép thử đối chứng: tên đúng trong cùng network

Dùng override `API_HOST=api` **chỉ cho một lần chạy probe**:

~~~bash
docker compose run --rm --no-deps -e API_HOST=api probe python -c \
  'import os,socket; h=os.environ["API_HOST"]; print(socket.getaddrinfo(h,8080,type=socket.SOCK_STREAM))'
~~~

Kỳ vọng nhận một hoặc nhiều địa chỉ container hợp lệ, không phải IP host port 18088. Tiếp theo thử HTTP thật:

~~~bash
docker compose run --rm --no-deps -e API_HOST=api probe python -c \
  'import os,urllib.request; h=os.environ["API_HOST"]; r=urllib.request.urlopen("http://"+h+":8080/healthz",timeout=3); print(r.status, r.read().decode()); r.close()'
~~~

Kỳ vọng `200 api-ok` nếu API ready. Chứng cứ cho thấy **container network và app listener vẫn hoạt động**, chỉ sai tên endpoint.

### 9.4. Sửa cấu hình bền vững

Trong `compose.yaml` đổi `probe.environment.API_HOST`:

~~~yaml
environment:
  API_HOST: "api"
~~~

Sau đó chạy lại lệnh `docker compose run --rm --no-deps probe ...` **không dùng `-e`**. Bây giờ lệnh có thể lấy đúng tên mặc định từ Compose model.

Khi sửa biến environment của **container service đã được tạo**, `docker compose restart` không tự thay giá trị environment lúc tạo container; thường cần `docker compose up` để Compose recreate. Ở lab này `probe` là one-off container, nên mỗi lần `run` mới đọc config hiện tại.

### 9.5. Phân biệt DNS lookup và TCP reachability

~~~mermaid
flowchart TD
    TEST["Probe: API_HOST:8080"] --> DNS{"getaddrinfo thành công?"}
    DNS -->|"Không"| NAME["Sai tên, alias, shared network hoặc DNS"]
    DNS -->|"Có"| TCP{"TCP connect thành công?"}
    TCP -->|"Không"| BIND["Sai container port/bind address/network policy"]
    TCP -->|"Có"| HTTP{"HTTP /healthz trả đúng?"}
    HTTP -->|"Không"| APP["App route, TLS/proxy/readiness"]
    HTTP -->|"Có"| GOOD["Đường container-to-container đạt"]
~~~

Kết quả `getaddrinfo` thành công **không** chứng minh cổng 8080 đang listen. Ngược lại, một lỗi `Connection refused` sau DNS thành công không được “sửa” bằng cách thêm `extra_hosts` rồi pin IP container động.

### 9.6. Lỗi DNS không phải lúc nào cũng do sai chính tả

| Triệu chứng | Điều cần kiểm | Cách sửa |
|---|---|---|
| `api-typo.invalid` không resolve | Giá trị hostname trong env | Dùng `api` |
| `api` không resolve dù viết đúng | Probe/api có cùng network không? | Kiểm `networks` và project name |
| `api` resolve nhưng connect fail | Listener/port/health | Kiểm TCP tới `api:8080` |
| Internet DNS fail, `api` vẫn resolve | DNS upstream/egress/proxy | Kiểm resolver/route được phép |
| DNS sau recreate trả IP cũ | App cache/hosts entry cũ | Re-resolve/retry, bỏ static IP |
| Host browser không resolve `api` | Tên service chỉ có trong Docker network | Dùng host published port/ingress |
| `localhost:8080` trong probe fail | Đó là loopback của probe | Gọi `api:8080` |

Có thể xem network lab:

~~~bash
docker network inspect e2e-fault-lab-009_labnet
~~~

Đây là tên network **dự kiến theo Compose project**; nếu người học đã đổi `name:`, hãy lấy tên thực bằng `docker network ls` hoặc dữ liệu container inspect, không hard-code tên cũ. Output network inspect có thể chứa IP/metadata nội bộ; chỉ chia sẻ trong phạm vi phù hợp.

## 10. Sự cố thứ ba — UID non-root không ghi được named volume

### 10.1. Tại sao `writer` không nên chạy root?

`writer` có:

~~~yaml
user: "10001:10001"
read_only: true
volumes:
  - writer_data:/data
~~~

Điều này tách **quyền process runtime** khỏi **quyền của dữ liệu được mount**. Root filesystem read-only giúp hạn chế ghi vào image layer, nhưng **named volume được mount vẫn có thể writable** nếu UID/GID và filesystem policy cho phép.

Không nên cho ứng dụng chạy root hoặc `privileged` chỉ để vượt lỗi quyền ghi. Trong production, việc đổi owner volume phải theo quy trình và giữ an toàn dữ liệu.

### 10.2. Cố ý khóa volume ở root:root mode 0700

Trước khi chạy, kiểm mình đang ở đúng Docker context và project lab. Sau đó:

~~~bash
docker compose run --rm --no-deps perms
~~~

Service `perms` được gọi trực tiếp dù thuộc profile `tools`; nó chạy một helper **UID 0 chỉ có mount tới named volume lab**:

~~~text
chown 0:0 /data
chmod 700 /data
ls -ld /data
~~~

Kết quả có thể tương tự:

~~~text
drwx------  2 root root ... /data
~~~

Đây là mô phỏng file owner/mode, không sửa host volume production. Nếu `chown` bị từ chối do rootless/user namespace/volume driver, **dừng và ghi đây là giới hạn môi trường**, không nới `--privileged`/host mounts để ép chạy.

### 10.3. Thu thập identity của writer

Trước khi tạo file, kiểm UID/GID của container writer:

~~~bash
docker compose run --rm --no-deps writer python -c \
  'import os; print("uid=",os.getuid(),"gid=",os.getgid())'
~~~

Kỳ vọng `uid=10001 gid=10001` trên Linux containers. Việc một process là UID10001 không trao quyền ghi vào thư mục owner UID0 và mode0700.

### 10.4. Tái hiện lỗi ghi

~~~bash
docker compose up -d writer
docker compose ps -a writer
docker compose logs --tail 50 writer
~~~

`writer` chỉ chạy script ghi `/data/proof.txt` rồi kết thúc. Vì thư mục `/data` root-owned mode0700, Python thường báo:

~~~text
PermissionError: [Errno 13] Permission denied: '/data/proof.txt'
~~~

Thường thấy container `Exited (1)`. **`Exited (1)` là kết quả dự kiến của ca thử**, không phải tín hiệu Docker Engine lỗi. Nếu script ghi thành công, kiểm owner/mode của volume: có thể `perms` đã không chạy hoặc data driver hoạt động khác.

### 10.5. Tách lỗi UID khỏi lỗi read-only rootfs

Một phép quan sát:

~~~bash
docker compose run --rm --no-deps perms sh -c 'ls -ldn /data'
~~~

Kỳ vọng owner UID 0, GID 0, mode 0700. `writer` có UID 10001, GID 10001.

Phân biệt:

| Dấu hiệu | Cơ chế |
|---|---|
| `Permission denied` khi ghi `/data` owner root:root mode 0700 | POSIX file permissions |
| `Read-only file system` khi ghi vào rootfs không mount writable | `read_only: true` hoặc mount read-only |
| `Permission denied` dù UID/mode có vẻ đúng | Có thể ACL, SELinux/AppArmor, userns, volume driver |
| `No space left on device` | Disk/inodes/quota, không phải file mode |
| Writer start thành công nhưng lỗi DB | Nằm ngoài phép thử volume file đơn giản |

Không giải mọi lỗi bằng `chmod 777`, `user: root` hoặc bỏ `read_only: true`.

### 10.6. Sửa đúng volume owner trong phạm vi lab

Chỉ vì đây là **volume lab tự tạo**, ta có thể chạy helper đã giới hạn mount để đổi owner sang UID/GID writer:

~~~bash
docker compose run --rm --no-deps perms sh -c \
  'chown 10001:10001 /data && chmod 700 /data && ls -ldn /data'
~~~

Kết quả nên có owner UID10001/GID10001 và mode0700. Cơ chế ở production cần xét **UID/GID thực, ACL, SELinux labels, driver và backup**. Một thao tác chown không được giả định là cách sửa đúng với database volume hoặc shared storage.

Tạo lại writer container để chạy script với permission mới:

~~~bash
docker compose up -d --force-recreate writer
docker compose ps -a writer
docker compose logs --tail 50 writer
~~~

Kỳ vọng writer in một dòng như `wrote /data/proof.txt` và exit code 0. Dùng `--force-recreate` vì writer trước đó đã kết thúc; việc chạy lại phải rõ ràng, không phụ thuộc trạng thái cũ.

Kiểm file từ một process mount **read-only theo ý nghĩa quan sát** (helper vẫn mount RW nhưng lệnh chỉ đọc):

~~~bash
docker compose run --rm --no-deps perms sh -c 'cat /data/proof.txt'
~~~

Kỳ vọng:

~~~text
writer-ok
~~~

Cẩn trọng: service `perms` mặc định có command **đặt lại root owner**; khi chỉ kiểm, ta phải override command bằng `sh -c 'cat ...'` như trên. Nếu vô tình chạy lại `docker compose run perms` sau khi sửa, nó sẽ tạo lại lỗi owner mode0700.

### 10.7. Vì sao không bỏ quyền non-root?

Quyền UID/GID 10001 là một quyết định isolation của app; cần **provision đúng owner và mount** thay vì nới toàn bộ process privilege. Production có thể dùng init job được kiểm soát, storage driver ACL hoặc Kubernetes/Swarm mechanisms tương ứng; không nên mặc định chown toàn bộ host tree để đạt mục tiêu.

**Bài học dữ liệu:** Named volume có vòng đời độc lập container. `docker compose up`/recreate không tự thay ownership đã tồn tại. Một lỗi permission có thể tái hiện sau nhiều lần restart nếu không sửa root cause ở storage policy.

## 11. Biến thể: write permission và filesystem read-only là hai lỗi khác nhau

Để kiểm sự khác biệt, sau khi writer đã ghi thành công vào volume:

1. App chạy `user: 10001` và rootfs có `read_only: true`.
2. Nó **ghi được** `/data/proof.txt` nhờ mount volume thuộc UID10001.
3. Nó **không nhất thiết ghi được** `/etc/fault-lab.txt` trên root filesystem vì read-only; còn thư mục `/tmp` cũng không writable nếu không có tmpfs/volume được provision.

Chỉ khi có lý do giáo dục hoặc kiểm thử cho phép, thử:

~~~bash
# CHỈ TRONG WRITER CONTAINER LAB; cố ý gây lỗi read-only rootfs.
docker compose run --rm --no-deps writer python -c \
  'from pathlib import Path; Path("/etc/fault-lab.txt").write_text("x")'
~~~

Kết quả được thiết kế thất bại, thường `OSError: [Errno 30] Read-only file system`. Không suy lỗi này có cùng root cause với lỗi `Permission denied` trước đó.

**Khuyến nghị:** giữ rootfs read-only và mount **chỉ các đường ghi thật sự cần** (data, cache, temp). Với app Java, kiểm `java.io.tmpdir`, log path và các thư mục mà thư viện cần write; điều chỉnh tmpfs/volumes có phạm vi hẹp. Không biến cả container thành writable hoặc privileged để né việc xác định write paths.

## 12. Sự cố thứ tư — Thiếu bộ nhớ: phân biệt OOM kill với các exit khác

### 12.1. Cgroup limit không tạo thêm RAM

Ở `memstress`:

~~~yaml
mem_limit: 48m
memswap_limit: 48m
restart: "no"
~~~

Theo cấu hình runtime hỗ trợ, `mem_limit` giới hạn memory container, còn `memswap_limit` bằng `mem_limit` nhằm tránh dùng thêm swap trong mô hình giới hạn memory+swap của Docker. Một Docker Desktop VM có thể còn hạn mức tổng bên trên; memory pressure của host cũng là vấn đề khác.

**Không thử OOM trên Engine không có cgroup memory enforcement, hoặc máy đang thiếu RAM.** Nếu Engine báo không hỗ trợ memory/swap limit, coi lab đó **SKIPPED vì giới hạn môi trường**, không được gắn nhãn Docker đã OOM.

### 12.2. Vì sao dùng 96 MiB và chạm pages?

Script trong file Compose tạo 24 khối, mỗi khối 4 MiB, tổng dữ liệu mảng tối đa khoảng 96 MiB nếu không bị kill trước. Nó dùng vòng lặp chạm từng page để memory thực được charge, sau đó giữ reference trong `blocks`. Với giới hạn 48 MiB và runtime phù hợp, process có thể bị kernel OOM kill trước khi vòng lặp hoàn tất.

Process không đọc secrets, không gọi Internet, không tạo file hoặc spawn nhiều tiến trình. `restart: "no"` tránh restart loop, và mức dữ liệu dự kiến nằm trong giới hạn thử nghiệm nhỏ.

### 12.3. Chạy thử trong Engine sandbox

~~~bash
docker compose up -d memstress
docker compose ps -a memstress
docker compose logs --tail 60 memstress
~~~

`docker compose up -d memstress` khởi động process và trả về, còn script có thể thoát rất nhanh. Xem lại `ps -a` sau vài giây. Logs có thể hiển thị một số dòng `allocated=...MiB` rồi dừng đột ngột; Docker không nhất thiết ghi chữ “OOM” trong stdout của process khi kernel gửi SIGKILL.

### 12.4. Xác minh trạng thái thực bằng Docker inspect

Tìm container ID:

~~~bash
docker compose ps -a -q memstress
~~~

Trong Bash/WSL/macOS shell:

~~~bash
CID="$(docker compose ps -a -q memstress)"
docker inspect "$CID" \
  --format 'oom={{.State.OOMKilled}} exit={{.State.ExitCode}} status={{.State.Status}}'
docker inspect "$CID" \
  --format 'memory={{.HostConfig.Memory}} memorySwap={{.HostConfig.MemorySwap}}'
~~~

Trên PowerShell, chạy:

~~~powershell
$cid = docker compose ps -a -q memstress
docker inspect $cid --format '{{.State.OOMKilled}} {{.State.ExitCode}}'
docker inspect $cid --format '{{.HostConfig.Memory}} {{.HostConfig.MemorySwap}}'
~~~

**Kỳ vọng khi cgroup OOM thực sự xảy ra**:

~~~text
oom=true exit=137 status=exited
~~~

`137 = 128 + 9` là mã shell thường dùng khi process bị `SIGKILL`. **Không suy ra OOM chỉ từ 137**: `docker kill`, tác động bên ngoài hoặc một cơ chế dừng khác cũng có thể gây SIGKILL. Trường `State.OOMKilled=true` bổ sung bằng chứng runtime đã ghi nhận OOM kill của container.

Nếu `OOMKilled=false` và process tự exit 0, memory cgroup có thể chưa được thực thi như dự kiến, workload chưa vượt limit thực, hoặc kernel/Engine/platform có hành vi khác. Kiểm `HostConfig.Memory`/`MemorySwap`, daemon warnings và khả năng cgroups; **không ép thêm 1 GiB cấp phát** để lấy screenshot.

### 12.5. Không dùng mỗi `docker stats` để kết luận

~~~bash
docker stats --no-stream
~~~

`docker stats` cho snapshot tài nguyên của container đang chạy; `memstress` có thể đã chết trước lúc lấy mẫu và vì thế không xuất hiện. Dùng `docker inspect` cùng logs là bằng chứng quan trọng hơn cho một OOM ngắn.

Ngoài ra, `MemoryError` trong Python (không cấp phát được bộ nhớ nhưng process còn tự xử lý) **khác** kernel OOM kill. Cả hai cần điều tra memory budget nhưng cách quan sát/exit code khác nhau.

### 12.6. Sửa bằng giảm nhu cầu bộ nhớ, không vội tăng limit

Trong đúng `memstress.command` của file lab, thay:

~~~python
for i in range(24):
~~~

thành:

~~~python
for i in range(3):
~~~

Khi đó script chạm tối đa 12 MiB từ các blocks, thường thấp hơn cgroup 48 MiB khi cộng Python runtime overhead. Giữ nguyên `mem_limit/memswap_limit` để kiểm tính hiệu lực của sửa **nếu môi trường thực thi giới hạn**.

~~~bash
docker compose config --quiet
docker compose up -d --force-recreate memstress
docker compose ps -a memstress
docker compose logs --tail 60 memstress
~~~

Nếu process hoàn tất, container `Exited (0)` và `OOMKilled=false` là kết quả tốt cho workload nhẹ hơn. **Thu thập trạng thái OOM ban đầu trước khi force-recreate**, vì recreate có thể xóa container cũ và bằng chứng inspect của nó.

### 12.7. Khi nào nên tăng memory limit?

Chỉ tăng khi đã có lý do dựa trên:

- Memory usage thực và workload profile (heap, native, threads, cache, allocations).
- Capacity host/VM còn đủ và ảnh hưởng tới container khác.
- Memory leak hay peak ngắn hạn; ứng dụng có thể tối ưu hoặc giảm concurrency không?
- Java `-Xmx` và container-awareness, metaspace/native memory còn dư không?
- Memory request/limit trong orchestrator và OOM/restart policy.
- Cgroup memory/swap, file cache và metrics cgroup v1/v2 theo runtime.
- Ngân sách và SLO, impact tới database và backend khác.

**Thay 48 MiB bằng 4 GiB chỉ để hết lỗi mà không kiểm host có thể chuyển sự cố từ một container sang toàn host.** Sửa đúng nhu cầu bộ nhớ và chính sách capacity, không coi restart-loop là auto-recovery.

## 13. Tối ưu kỹ năng chẩn đoán: kiểm theo vị trí phát sinh lỗi

| Phép thử | Bối cảnh | Nếu đạt | Nếu fail |
|---|---|---|---|
| `docker compose config --quiet` | CLI Compose | Model parse được | YAML/interpolation lỗi |
| `docker compose ps -a` | Engine/Compose project | Có trạng thái container | Chưa biết app/HTTP đạt |
| `docker compose logs api` | Process API | Có startup log | App lỗi trước listener |
| `urllib localhost:8080` trong API | API network namespace | App local listener OK | App/port/process |
| `urllib api:8080` từ probe | Docker bridge + DNS | Container network và app OK | DNS/bind/port/network |
| `curl 127.0.0.1:18088` trên host | Host port forwarding | Publishing path OK | Mapping/host bind/firewall |
| `getaddrinfo(API_HOST)` từ probe | DNS đúng client | Tên phân giải được | Sai name/network scope |
| `id` và `ls -ldn /data` | UID và volume permissions | Có dữ liệu về quyền | Cần phân biệt ACL/SELinux |
| Writer tạo `/data/proof.txt` | Container nonroot + volume | Storage writable đúng UID | Owner/mode/read-only/quota |
| `inspect OOMKilled/ExitCode` | Container lifecycle | OOM root cause có bằng chứng | Cần phân tích signal/app |
| `HostConfig.Memory` | Engine resource limits | Limit được cấu hình | Chưa chứng minh enforcement |
| Business smoke từ client thật | End-to-end | Đáp ứng chức năng | Cần tìm chặng fail đầu tiên |

**Không lấy một phép đo ở bên trong container để chứng minh toàn bộ đường từ host/client vào thành công.**

## 14. Hướng dẫn chụp bằng chứng và giữ tính tái lập

Với mỗi lỗi, ghi:

~~~text
Project name / Docker context / Engine name
Time of test / image reference
Fault introduced (one precise change)
Expected failure and its location
Observed command + exit code + sanitized output
Cross-check from one neighboring network/permission/resource layer
Root cause and evidence
Minimal remediation
Observed success after remediation
Security/capacity impact and rollback
~~~

Ví dụ bản ghi cho lỗi cổng:

~~~text
Fault: api.ports target=8081; app listens 8080
Internal health: PASS 200
Probe api:8080: PASS 200
Host 127.0.0.1:18088: FAIL
Port inspect: host18088 -> container8081
Fix: change target to8080; recreate api
After: host HTTP 200, internal HTTP 200
Root cause: published container port mismatch
~~~

Ví dụ cho lỗi volume:

~~~text
Fault: /data owned by UID0 mode0700
Writer runtime identity: UID10001/GID10001
Writer error: PermissionError [Errno 13]
Fix: set ownership UID10001 only on isolated lab volume
After: writer exit 0, proof.txt content=writer-ok
Root cause: mismatch between runtime identity and volume owner
~~~

Không gửi vào báo cáo bằng chứng chứa access token, DB password, `docker inspect .Config.Env` của production hoặc private network topology vượt phạm vi chia sẻ.

## 15. Tái hiện đa lỗi mà không nhầm nguyên nhân

Sau bốn ca độc lập, người học có thể diễn tập **nhiều lỗi cùng tồn tại**, nhưng **không sửa tất cả cùng lúc**:

1. Đặt lại host mapping của API sang `8081` (lỗi cổng).
2. Đặt `probe.API_HOST` thành `api-typo.invalid` (lỗi DNS).
3. Chạy `perms` đặt owner volume về root:root mode0700 (lỗi ghi).
4. Đặt `memstress` trở lại `range(24)` (lỗi memory).
5. Ghi trạng thái ban đầu, sau đó chỉ sửa **một lỗi mỗi lượt**, kiểm ở đúng client path.

Nếu cả port và DNS cùng sai, một người chỉ gọi `http://api-typo.invalid:18088` từ probe sẽ có thể fail ở **DNS** trước khi đến lớp port. Không thể từ lỗi đó suy được mapping 8081 là đúng hay sai; cần đối chứng bằng `api:8080` và `docker compose port api 8081`.

Nếu writer lỗi permission cùng lúc memstress OOM, chúng có thể xảy ra trên **hai service độc lập**. Không giải lỗi writer bằng tăng `mem_limit`, và không sửa memory bằng `chown`.

### 15.1. Ma trận chẩn đoán theo thứ tự

| Lượt | Test | Kết quả nếu các lỗi đã đặt | Hành động |
|---|---|---|---|
| 1 | API loopback 8080 | PASS | Xác nhận app sống |
| 2 | Probe `api:8080` | PASS | Mạng app tốt |
| 3 | Host `127.0.0.1:18088` | FAIL | Sửa mapping 8081→8080 |
| 4 | Probe dùng `API_HOST` | FAIL DNS | Sửa hostname thành `api` |
| 5 | Writer vào `/data` | FAIL permission | Sửa owner volume đúng UID |
| 6 | Memstress `OOMKilled` | TRUE nếu cgroup phù hợp | Giảm cấp phát, kiểm cgroup |
| 7 | Tất cả test | PASS | Ghi bằng chứng và trạng thái cuối |

**Chú ý:** `probe` test `api:8080` ở lượt 2 khác `probe` gọi biến `API_HOST=api-typo.invalid` ở lượt 4. Đó là cách cô lập lỗi hostname, không phải kết quả mâu thuẫn.

## 16. Runbook sửa lỗi tại staging/production: tối thiểu và có thể quay lại

### Bước 1 — Kiểm đúng target

~~~bash
docker context show
docker compose ps -a
docker compose config --quiet
~~~

Ở môi trường thật phải dùng đúng `-f`, `-p`, profile và context. Không chạy lệnh tái hiện lỗi học tập lên production.

### Bước 2 — Xác định triệu chứng gốc và thời điểm

Khi nào bắt đầu: ngay sau deploy, sau đổi Compose, sau thay volume permission hay khi traffic tăng? Ghi URL/source client, stack trace, exit code, `OOMKilled`, HTTP status và resource metrics đúng thời điểm.

### Bước 3 — Phân tầng

- DNS không resolve: kiểm name và shared network, không thay memory.
- DNS pass nhưng TCP fail: kiểm listener/container port, network policy.
- API nội bộ OK nhưng host fail: kiểm published host IP/port và firewall.
- Permission fail ở data mount: kiểm owner, UID/GID, readonly/SELinux.
- Exit 137: xem `OOMKilled` và memory usage, không gán OOM vô điều kiện.

### Bước 4 — Bảo vệ dữ liệu, secrets và khả năng rollback

Trước khi thay UID/GID trên production volume, backup dữ liệu/kiểm mapping và owner. Trước khi tăng memory limit trên multi-tenant host, kiểm spare capacity. Trước khi mở host port, kiểm security policy. Không dùng `compose down --volumes`, `system prune -a --volumes` hoặc `privileged` để chữa những lỗi này.

### Bước 5 — Thay đổi nhỏ nhất và xác minh

Sửa đúng field/permission/resource; áp dụng qua `docker compose up` khi config yêu cầu recreate, không chỉ restart container cũ. Kiểm lại **client thật**, logs, health và không tạo exposure mới.

### Bước 6 — Ghi root cause và phòng ngừa

Đưa kiểm tra phù hợp vào CI/CD:

- Assert Compose port mapping và application listener.
- Integration test từ **container client cùng network** dùng service DNS đúng.
- Non-root volume write test và quyền mount trước deploy.
- Memory load test, `OOMKilled` monitoring và capacity budgeting.
- Backup, rollout gates và cách rollback khi config/data incompatibility.

**Runbook tốt phải chỉ ra đã sửa *đúng lỗi nào* và chưa sửa *những vấn đề nào*.**

## 17. Tài nguyên và quyền an toàn sau khi đã sửa

Bốn lỗi mô phỏng dễ khiến người mới chọn các workaround có hại:

| “Sửa nhanh” | Vì sao nguy hiểm / không giải nguyên nhân | Biện pháp đúng |
|---|---|---|
| Publish `0.0.0.0:18088:8081` | Vẫn sai container target, có thể public dịch vụ | Sửa target 8080, giữ host loopback nếu chỉ dùng local |
| Gắn `extra_hosts` cho mọi service | Pin IP động, giấu network membership sai | Dùng Compose service name/shared network |
| Chạy writer `user: root` hoặc `privileged` | Nới quyền app, che lỗi volume owner | Provision UID/GID/mount đúng |
| `chmod 777` toàn volume/host | Ai cũng có thể ghi, phá security boundary | Quyền tối thiểu cho identity cần dùng |
| Tắt `read_only: true` toàn bộ | Mở write bừa lên rootfs | Mount write paths có scope |
| `restart: always` cho OOM | Có thể tạo vòng lặp crash, không chữa memory leak | Kiểm `OOMKilled`, sửa allocation/capacity |
| Tăng `mem_limit` vô hạn | Có thể làm host/VM và service khác thiếu RAM | Sizing dựa metrics và headroom |
| Bỏ memory limit | Mất isolation trước runaway allocation | Cấu hình limit hợp lý, kiểm workload |
| Tắt firewall | Mở rộng bề mặt tấn công | Sửa port mapping, giữ ingress policy |
| Xóa volume và tạo lại | Mất dữ liệu/nguyên nhân permission không được giải | Sửa quyền trên đúng volume và kiểm backup |

Chính sách chuẩn cho production có thể bao gồm user namespace, SELinux/AppArmor, read-only rootfs, non-root image, cgroup limits và quyền registry. Lab không yêu cầu tắt bất kỳ biện pháp nào trong số đó.
## 18. Phân biệt Docker Desktop, Linux Engine và remote context

Cùng một file Compose có thể tạo các triệu chứng khác nhau khi host OS, Engine mode hoặc storage driver thay đổi. **Không được dùng sự khác biệt nền tảng để bỏ qua việc xác minh.**

### 18.1. Linux Engine native

Trên Linux, bridge/veth, cgroups, filesystem ownership và host firewall của daemon gắn trực tiếp với máy Engine. Nếu dùng rootless mode, user namespaces hoặc volume plugin đặc biệt, `chown` và cgroup enforcement có thể khác rootful Engine.

Các điều kiện cần xác nhận:

- Docker network driver là user-defined bridge.
- Kernel/cgroups hỗ trợ memory limit và `memswap_limit` như lab.
- Named volume owner/mode được ánh xạ theo user namespace phù hợp.
- Host port 18088 chưa bị chiếm.
- Người chạy CLI được cấp quyền vào Engine mà không phải lộ Docker socket cho app container.

### 18.2. Docker Desktop trên Windows/macOS

Docker Desktop thường chạy Linux containers trong VM/WSL và forward published ports về host OS. Vì vậy:

- Browser host kiểm `127.0.0.1:18088` là đường đi hợp lý khi Compose publish loopback.
- Container IP của bridge network thường **không phải** IP nên nhập trực tiếp trên browser host.
- Hạn mức bộ nhớ của Docker Desktop VM khác tổng RAM Windows/macOS; có thể cần điều chỉnh trước khi mô phỏng nếu máy thiếu RAM, nhưng không cần tăng VM memory chỉ để “chắc chắn kill”.
- Volume được quản lý ở Engine/backend VM, không tự là path trong Windows Explorer.
- Rootless/userns/permissions của backend có thể khác host Linux.

PowerShell không dùng cú pháp Bash `CID="$(docker compose ...)"`. Trong phần memory đã có phiên bản PowerShell dùng `$cid`; với curl từ Windows nên sử dụng `curl.exe` để tránh alias của một số bản PowerShell.

### 18.3. Remote Docker Engine

Nếu `docker context show` trỏ tới server:

~~~text
Docker CLI: laptop
Docker Engine: remote Linux host
Host published 127.0.0.1:18088: remote host loopback
Named volume: remote Engine storage
OOM cgroup: remote Engine kernel
~~~

Chạy `curl http://127.0.0.1:18088` **trên laptop** khi Engine nằm remote không kiểm đường host port của server. Trong lab này, nên dùng local/sandbox Engine có quyền, hoặc chạy phép thử từ chính remote host được phép. Không đổi published address thành `0.0.0.0` và mở firewall để bù cho nhầm lẫn localhost.

### 18.4. Khi cgroups hoặc permissions khác dự kiến

Nếu `memswap_limit` không được Engine chấp nhận, bài thử không thể chứng minh OOM theo kế hoạch. Nếu helper `perms` không thể chown volume qua user namespace/driver, đừng vượt quyền: ghi rõ môi trường không hỗ trợ điều kiện đó và thay sang một sandbox khác được cấp phép.

**Giới hạn môi trường là kết quả báo cáo hợp lệ** nếu được ghi đủ bằng chứng. Không tạo một sự cố trên host chỉ để ép lab có screenshot giống tài liệu.

## 19. Gộp kết quả bốn lỗi thành một bảng chứng cứ

Sau khi hoàn thành các sửa lỗi, lập bảng:

| Lỗi | Bằng chứng trước sửa | Thay đổi tối thiểu | Bằng chứng sau sửa | Khẳng định có thể kết luận |
|---|---|---|---|---|
| Port 8081/8080 | Internal `200`, host FAIL, mapping target 8081 | `ports` target → 8080 | Host `200` và probe `200` | Sai target port |
| DNS hostname sai | `getaddrinfo(api-typo.invalid)` lỗi, `api` resolve | `API_HOST=api` | Probe resolve + HTTP `200` | Sai hostname/config |
| Quyền ghi volume | Writer UID10001, /data owner0 mode0700, `PermissionError` | Chown **volume lab** sang UID10001 | Writer exit0, `proof.txt` đúng | Mismatch UID/mode |
| OOM do giới hạn | `OOMKilled=true`, exit137, memory cap có hiệu lực | Giảm touched bytes 96→12 MiB | Exit0, OOMKilled=false | Workload vượt memory budget |

Nếu một cột “sau sửa” không đạt, không tự điền PASS. Tiếp tục tìm nguyên nhân gốc hoặc ghi `SKIPPED: platform unsupported` theo evidence.

### 19.1. Thời điểm thu thập quan trọng

Thu thập **trước khi recreate** vì container ID cũ, logs và inspect state có thể bị thay thế. Phân biệt:

- **Config evidence:** file `compose.yaml` và `docker compose config` đã render.
- **Runtime evidence:** `docker compose ps -a`, `docker inspect`, mount/port runtime.
- **Client evidence:** curl/socket từ đúng vị trí.
- **Application evidence:** logs, HTTP response, file đã ghi.
- **System evidence:** cgroup/Engine/host capacity và người vận hành.

Một kết quả ở một tầng không đại diện cho các tầng khác.

### 19.2. Không copy secrets vào bản ghi

Khi làm bài với dữ liệu giả, logs chỉ chứa `api-ok` và `writer-ok`. Với hệ thống thật, không đưa output `docker inspect .Config.Env`, thông tin token, connection strings, credential helper, SSH key hoặc dữ liệu cá nhân lên ticket trống quyền.

## 20. Nghiệm thu cuối lab theo đúng client path

Chỉ chạy sau khi đã:

- Sửa API host mapping sang `127.0.0.1:18088:8080`.
- Đặt `api.BIND_ADDRESS=0.0.0.0`.
- Sửa `probe.API_HOST=api`.
- Đặt owner của `writer_data` thành UID/GID10001, mode0700.
- Giảm `memstress` từ `range(24)` thành `range(3)` nếu lab memory được hỗ trợ.
- Xác nhận đúng Docker context và các thao tác trước đó đều thực hiện trong project lab.

### 20.1. Check API và host port

~~~bash
docker compose config --quiet
docker compose up -d api
docker compose ps
docker compose port api 8080
curl -fsS --connect-timeout 3 http://127.0.0.1:18088/healthz
~~~

Kỳ vọng body `api-ok`. Lệnh `curl -f` có thể không in HTTP headers, nhưng trả exit code 0 nếu HTTP response phù hợp. Nếu API chưa sẵn sàng ngay sau `up -d`, kiểm logs/health và thử lại có giới hạn thay vì bỏ qua lỗi.

Trên PowerShell:

~~~powershell
curl.exe -fsS --connect-timeout 3 http://127.0.0.1:18088/healthz
~~~

### 20.2. Check DNS từ client container

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import os,urllib.request; h=os.environ["API_HOST"]; r=urllib.request.urlopen("http://"+h+":8080/healthz",timeout=3); print(r.status,r.read().decode());r.close()'
~~~

Kỳ vọng `200 api-ok`. Nếu lỗi DNS xuất hiện từ đúng probe, kiểm Compose service name/network trước khi xem host port.

### 20.3. Check file bằng identity của writer, không dùng root helper

~~~bash
docker compose run --rm --no-deps writer python -c \
  'from pathlib import Path; print(Path("/data/proof.txt").read_text(encoding="utf-8"))'
~~~

Kỳ vọng `writer-ok` (có thể kèm newline). Lệnh chạy dưới UID/GID10001 và mount cùng volume, chứng minh identity ứng dụng thực có thể đọc file đã tạo. Kết quả **không chứng minh persistence qua host failure**, chỉ chứng minh permissions trong lab.

### 20.4. Check memory sau sửa

~~~bash
docker compose ps -a memstress
docker compose ps -a -q memstress
~~~

Lấy ID của container memstress đã chạy **sau** khi sửa script, rồi inspect:

~~~bash
# Bash/WSL/macOS:
CID="$(docker compose ps -a -q memstress)"
docker inspect "$CID" \
  --format 'oom={{.State.OOMKilled}} exit={{.State.ExitCode}}'
~~~

Kỳ vọng `oom=false exit=0` nếu script kết thúc thành công. Nếu chưa chạy lại memstress sau sửa, không báo PASS; nếu môi trường không hỗ trợ cgroups, ghi rõ giới hạn và bỏ qua điểm này.

### 20.5. Kết quả toàn bộ lab

~~~text
[ ] Compose model parse: PASS
[ ] api local health: 200
[ ] probe api:8080: 200
[ ] host 127.0.0.1:18088: 200
[ ] API_HOST default equals "api"
[ ] writer UID/GID: 10001:10001
[ ] writer volume proof: writer-ok
[ ] memstress after fix: exit0, OOMKilled=false (if supported)
[ ] Không mở host port ra ngoài loopback
[ ] Không có privileged, Docker socket, host bind data
[ ] Có bản ghi lỗi ban đầu và cách sửa từng lỗi
~~~

**Nghiệm thu không có nghĩa production-ready:** lab dùng Python HTTP server không có TLS/auth, image tag phục vụ học tập và một host/volume đơn. Production cần registry provenance, secrets, image scanning, data backup và ingress/security policy riêng.

## 21. Đưa phép thử vào CI/CD và pre-deploy checks

Bốn sự cố có thể giảm đáng kể nếu pipeline kiểm đúng điều kiện **trước khi phát hành**, thay vì chỉ xem container có Up.

### 21.1. Lỗi cổng

- Có một nguồn sự thật cho `APP_PORT` và published target.
- Unit/integration tests kiểm ứng dụng thực listen đúng cổng.
- Compose `config --quiet` và lint theo policy phát hiện mapping ngoài chuẩn, không coi chỉ parse YAML là đủ.
- Smoke test từ host/ingress network trên môi trường staging.
- Cấm publish tùy tiện `0.0.0.0` cho API nội bộ; review exposed surfaces.

### 21.2. Lỗi DNS

- Dùng service DNS names/aliases theo network scope trong Compose.
- Có integration test **từ một container client thực**.
- Không đưa `localhost` vào cấu hình kết nối giữa hai containers.
- Không hard-code container IP động, có retry/backoff khi service recreate.
- Có test network membership/config profiles và DNS resolution.

### 21.3. Lỗi quyền ghi

- Build/runtime test với **cùng UID/GID và mount ownership** như production.
- Chỉ định writable paths (volume, tmpfs), giữ read-only rootfs khi có thể.
- Kiểm SELinux/AppArmor/ACL/volume drivers trên môi trường tương ứng.
- Có bước provision owner/mode được review, không cho app tự chạy root.
- Không dùng `chmod 777` để làm test xanh; test phải chứng minh quyền tối thiểu hoạt động.

### 21.4. Lỗi bộ nhớ

- Load test/JVM tuning dựa trên profile và cgroup limits thực.
- Cảnh báo OOMKilled/restart count, memory pressure, CPU throttling và host/VM capacity.
- Đặt restart policy có backoff/quan sát phù hợp, không tạo crash loop vô hạn.
- Với Java, tính memory heap, metaspace, thread stacks và native buffers.
- Giữ headroom cho deploy/rollback, database và các workload dùng chung host.

### 21.5. Bảng gate release có thể triển khai

| Gate | Bằng chứng | Khi fail |
|---|---|---|
| Artifact/source | Image digest/provenance/scan hợp lệ | HOLD |
| Compose model | Correct ports, networks, env, volume config | HOLD |
| Network | DNS/TCP/HTTP từ client test path | HOLD |
| Runtime UID | Không-root, ghi được paths được phép | HOLD |
| Memory | Không OOM dưới tải mục tiêu, host có headroom | HOLD |
| Data | Volume/persistence/backup/rollback đã kiểm | HOLD |
| Security | Chỉ publish/secret/permission cần thiết | HOLD |
| Recovery | Có runbook, previous digest và acceptance test | HOLD |

**Một gate còn UNKNOWN không được tính là PASS.** Các lệnh chỉ đọc như `docker compose config` là điều kiện cần, không đủ.

## 22. Dọn dẹp lab có phạm vi và giữ chứng cứ

### 22.1. Trước khi xóa, xác nhận đúng Engine/project

~~~bash
docker context show
docker compose ps -a
docker compose ls
docker volume ls
~~~

Kiểm project là `e2e-fault-lab-009` hoặc tên bạn đã tự đổi, không phải một project production có cùng tên. Kiểm cả volume generated name trước khi cân nhắc xóa.

### 22.2. Dừng và xóa containers/network của đúng lab

Trong thư mục lab:

~~~bash
docker compose down
~~~

Thông thường `down` dừng và xóa containers/network do project quản lý, nhưng **không xóa named volume mặc định**. Điều này giúp không làm mất bằng chứng `writer_data` trước khi người học kiểm kết quả.

### 22.3. Nếu thật sự cần xóa volume lab

**Không mặc định thực hiện.** Chỉ khi bạn đã xác nhận nó thuộc project lab, không chứa dữ liệu cần giữ và không được service nào sử dụng, có thể cân nhắc xóa **đúng một volume có tên xác nhận** theo thủ tục:

~~~bash
# MẪU SAU KHI XÁC NHẬN ĐÚNG ENGINE VÀ TÊN VOLUME LAB.
docker volume inspect e2e-fault-lab-009_writer_data
docker volume rm e2e-fault-lab-009_writer_data
~~~

Nếu dùng project name khác, volume name khác. `docker volume rm` là thao tác **xóa dữ liệu không thể đảo ngược đơn giản**; tránh nếu chưa có quyền. Không dùng `docker volume prune` hoặc `docker system prune -a --volumes`, vì chúng có thể chạm các resources ngoài lab.

### 22.4. Không xóa chứng cứ trước khi lập báo cáo

Ảnh chụp/xuất kết quả đã redaction nên được lưu theo môi trường học hoặc ticket phù hợp. Ghi `OOMKilled` và mã thoát **trước** khi recreate memstress; ghi permission mode **trước** khi chown; ghi mapping cũ **trước** khi sửa port. Khi chỉ còn cấu hình sau sửa mà không có chứng cứ trước sửa, rất khó chứng minh bạn đã xác định đúng root cause.

## 23. Tình huống thực tế: lỗi kép sau một lần release Java

**Kịch bản:** API Spring Boot 3 chạy trên Linux Docker Engine remote, Compose service `api` cấu hình `server.port=8080` nhưng `ports: ["127.0.0.1:18088:8081"]`. Frontend container dùng `API_URL=http://api-backend:8080` trong khi service thực là `api`. Ứng dụng đã chuyển sang UID10001 nhưng data volume vẫn root:root mode0700. JVM chạy trong container có memory limit 256 MiB và `-Xmx256m`, chưa dự trù metaspace, native memory và thread stacks. Release báo `healthy` từ loopback trong container lúc mới start, nhưng request người dùng 502, nhiệm vụ xuất file lỗi permission và một số containers bị OOMKilled.

### 23.1. Vì sao không có một “lệnh sửa thần kỳ”?

- Frontend fail DNS vì `api-backend` không tồn tại trong network; không thể đến cổng 8080.
- Host publish sai target 8081, cho dù app nghe 8080.
- Volume write fail vì UID10001 không có quyền trên owner root:root mode0700.
- JVM heap tối đa 256 MiB **chưa tính** native memory; memory cgroup 256 MiB có thể OOM dưới tải.
- Healthcheck từ localhost API không kiểm DNS/frontend, host publishing, data write hoặc memory under peak.

### 23.2. Thứ tự chẩn đoán

| Thứ tự | Phép thử cần làm | Cần xác định |
|---|---|---|
| 1 | Đúng context/Engine/Compose config | Không sửa nhầm cluster |
| 2 | API logs + loopback `8080` | Process local có sống không? |
| 3 | Probe từ frontend network `api:8080` | DNS và container listener có thông không? |
| 4 | Host `127.0.0.1:18088` và `compose port` | Target 8081 có sai không? |
| 5 | Kiểm `API_URL` và network aliases | Frontend trỏ sai name? |
| 6 | Kiểm UID/GID và data volume owner | Có quyền ghi cần thiết? |
| 7 | Kiểm `OOMKilled`, memory limit, JVM heap/native | Do limit hay app leak/tải? |
| 8 | Kiểm business endpoint sau thay đổi | 502, file export và hiệu năng đều đạt? |

### 23.3. Quyết định khắc phục có kiểm soát

1. Giữ nguyên backup và xác minh volume/data inventory, không chown toàn host.
2. Sửa frontend endpoint thành `http://api:8080` trên shared network.
3. Sửa host published target `8081` thành `8080`, vẫn giữ loopback nếu ingress chỉ local.
4. Provision volume ownership đúng UID/GID theo ACL và storage owner; test file write.
5. Profile heap/native memory, chọn limit đáp ứng dữ liệu tải và capacity host; không tăng bừa.
6. Apply config changes qua Compose recreate có kế hoạch, theo dõi rollback.
7. Kiểm HTTP từ frontend, host/ingress, file output và load-test memory.
8. Ghi root cause của **từng lỗi riêng**, không gộp thành “Docker network bị hỏng”.

**Nếu application data/schema bị thay trong release**, rollback image không tự phục hồi dữ liệu; cần có backup/DB migration plan từ quy trình triển khai và phục hồi.

## 24. Bài tập tự làm và tiêu chí chấm điểm

### 24.1. Bài tập cá nhân

Dùng project lab, không xem phần hướng dẫn sửa trong khi thực hiện:

1. Từ các lệnh chỉ đọc, phân biệt lỗi port với lỗi bind address mà không sửa Docker firewall.
2. Chứng minh hostname sai **trong probe** có biểu hiện khác listener TCP fail.
3. Chỉ ra bằng chứng writer chạy UID10001, volume owner root:root mode0700 và `PermissionError`; sửa đúng volume.
4. Xác minh `OOMKilled=true`, exit code và memory limit trước khi đổi workload; ghi nếu môi trường không hỗ trợ cgroups.
5. Sửa đúng bốn lỗi và chạy lại bảng nghiệm thu, giữ source config cuối.
6. Dọn project mà không xóa named volume ngoài ý muốn.

### 24.2. Rubric chấm 100 điểm

| Tiêu chí | Điểm tối đa | Đạt khi |
|---|---:|---|
| Đúng Docker context, project, scope an toàn | 10 | Không thao tác production, không đụng dữ liệu khác |
| Lỗi port | 15 | Có mapping trước/sau, test host và nội bộ |
| Lỗi DNS | 15 | Có `getaddrinfo` sai/đúng từ probe và HTTP sau sửa |
| Lỗi quyền ghi | 15 | Có UID/mode, exception, fix owner và proof file |
| Lỗi bộ nhớ | 15 | Có inspect OOM/ExitCode/limit và remediation có lý do |
| Phân tầng root cause | 10 | Không nhầm DNS/port, permission/readonly, exit137/OOM |
| An toàn và data protection | 10 | Không privileged/host mounts/firewall disable/prune |
| Kiểm end-to-end, tài liệu và cleanup | 10 | Test đúng client, ghi before/after và dọn đúng scope |
| **Tổng** | **100** | Có bằng chứng thật, không điền kết quả dự kiến như đã chạy |

Nếu memory cgroup không hỗ trợ, người học có thể được đánh giá theo **phân tích giới hạn, thiết kế test và lý giải OOM**, tùy tiêu chí của người hướng dẫn; không nên làm sai mô tả kết quả để lấy điểm.

### 24.3. Câu hỏi tự kiểm tra

- **`EXPOSE 8080` có tự tạo published host port không?** Không.
- **Host port 18088 có phải port API process lắng nghe trong container?** Không; API nghe 8080.
- **`ports: 18088:8081` có thể healthy nhưng host fail không?** Có, nếu app chỉ nghe 8080.
- **`docker compose restart` có thay port binding của container không?** Không; cần recreate/`up`.
- **`localhost` trong probe có gọi API container khác không?** Không, trừ topology đặc biệt chia sẻ network namespace.
- **Tên `api` từ probe resolve nhưng HTTP fail thì chắc DNS sai không?** Không; kiểm port, bind, network policy và readiness.
- **Docker DNS service name có tự tồn tại trên browser host không?** Không.
- **Ghi fail khi `writer` UID10001, volume root:root mode0700 là lỗi gì?** POSIX owner/mode mismatch.
- **`read_only: true` có cấm ghi vào mọi named volume RW không?** Không; volume là mount riêng và có policy của nó.
- **Có nên chạy `chmod 777` để chữa lỗi data volume không?** Không.
- **Root helper trong lab có được cấp `--privileged` không?** Không, chỉ mount volume riêng có kiểm soát.
- **Exit 137 có luôn chứng minh OOM không?** Không; phải kiểm `State.OOMKilled`.
- **Vì sao chạm bộ nhớ từng page?** Để tăng khả năng cgroup charge memory thực.
- **Có thể bỏ `mem_limit` để chữa memory leak không?** Không; cần điều tra và sizing.
- **`docker stats` snapshot có đảm bảo bắt đúng thời điểm OOM không?** Không.
- **Docker Desktop giới hạn RAM ở đâu?** Còn qua VM/backend limits, khác host RAM.
- **Remote Docker context bind localhost thuộc máy nào?** Daemon host, không phải laptop.
- **Ghi `SKIPPED` do cgroup unsupported có phải gian lận không?** Không nếu trình bày rõ evidence và lý do.
- **Có thể coi một healthcheck 200 là business service ready không?** Không.
- **Sau khi sửa cần giữ những gì?** Logs, inspect, URL/source client, config, bằng chứng trước/sau và cleanup.
- **Quyết định bảo mật đúng nhất?** Sửa ở tầng đúng, giữ quyền/port/resource nhỏ nhất phù hợp.

**Kết luận:** Một bài thực hành Docker end-to-end cần chứng minh **hệ thống hỏng ở ranh giới nào**, không chỉ “thử lại cho chạy”. Ở lab này, sai container target port làm host fail dù API healthy; sai DNS làm client không tìm được service; UID10001 không ghi được volume root:root mode0700; memory cgroup có thể OOM kill process khi vượt ngân sách. Cách khắc phục là **sửa đúng một nguyên nhân, đo lại từ đúng vị trí và giữ an toàn host/data**. Thành công không phải mọi lệnh đều trả exit code 0: những phép thử lỗi cố ý phải thất bại **đúng lý do**, và phép thử sau sửa phải chứng minh vấn đề đã biến mất.

## Tài liệu tham khảo

- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): host ports, container ports và `EXPOSE`.
- [Docker Docs — Docker bridge networking](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridge và tên service.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): Docker DNS service discovery trong Compose.
- [Docker Docs — Compose file services](https://docs.docker.com/reference/compose-file/services/): `ports`, `environment`, `profiles`, `user`, `read_only`, `mem_limit` và `memswap_limit`.
- [Docker Docs — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): memory limits, OOM và swap.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named volume, lifecycle và mount ownership.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host paths, file access và read-only mounts.
- [Docker Docs — Docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): container status, `OOMKilled` và runtime metadata.
- [Docker Docs — Docker Compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off diagnostic containers, profile behavior và `--rm`.
- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): recreate và apply config changes.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): kiểm đúng Engine local/remote.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): phân quyền daemon và container runtime.

Các kết quả mong đợi trong bài là **mô phỏng**, phụ thuộc Docker Engine/Compose version, Linux cgroups, Docker Desktop/VM và storage driver. Khi thực hành, đối chiếu **logs, Docker inspect, quyền filesystem và kết quả từ client thật**; không coi output dự kiến trong tài liệu là bằng chứng bạn đã chạy phép thử thành công.
