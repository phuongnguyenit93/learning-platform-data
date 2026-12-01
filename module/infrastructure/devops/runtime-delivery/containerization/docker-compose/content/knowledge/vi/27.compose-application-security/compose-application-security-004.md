# Bảo mật ứng dụng Compose

## Đánh giá rủi ro gắn Docker socket hoặc thư mục nhạy cảm của host

Docker Compose cho phép container dùng **bind mount** để truy cập file và thư mục trên host. Đây là cơ chế rất hữu ích cho phát triển: mount mã nguồn, chứng chỉ dành cho ứng dụng, file cấu hình hoặc artifact test. Nhưng cùng một cơ chế có thể tạo ra **đường truy cập nguy hiểm từ tiến trình trong container tới dữ liệu và quyền quản trị của host**, nhất là khi mount **Docker Engine socket** hoặc các thư mục chứa thông tin nhạy cảm.

Hai ví dụ dưới đây là **mẫu cấu hình cần xem xét về mặt rủi ro, không phải lệnh để triển khai**:

~~~yaml
# KHÔNG chạy cấu hình minh họa này.
services:
  untrusted_tool:
    image: example/untrusted-tool:demo
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - /etc:/mnt/host-etc:ro
~~~

Dòng thứ nhất có thể cấp cho tiến trình quyền **giao tiếp với Docker Engine API** thông qua Unix socket. Ở một Docker daemon chạy với quyền root theo mô hình thông thường, quyền điều khiển daemon thường mang rủi ro ở mức **gần tương đương quyền quản trị host**: tiến trình có thể yêu cầu daemon thực hiện các hành động đặc quyền trên Docker host. Đặc biệt, hậu tố **:ro** trên đường dẫn socket **không biến Docker Engine API thành chỉ đọc**.

Dòng thứ hai không cấp quyền Docker API, nhưng nó để container **nhìn thấy file bên trong /etc của host**. Dù mount read-only có thể ngăn sửa file trực tiếp qua đường mount này, nó **không ngăn ứng dụng đọc nội dung được cấp quyền**, và nếu ứng dụng có đường gửi dữ liệu ra ngoài thì thông tin đọc được có thể bị lộ.

Bài thuộc chương **Bảo mật ứng dụng Compose** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng dẫn khai báo và vận hành stack nhiều container với service, network, volume, biến môi trường, healthcheck, phụ thuộc và secrets; dựng môi trường phát triển/kiểm thử tích hợp có thể tái tạo, bảo vệ dữ liệu và xử lý sự cố. Trọng tâm bài là **đánh giá rủi ro trước khi mount tài nguyên host**, không đánh đồng “đã ở trong container” hoặc “đã gắn read-only” với an toàn.

> **Nguyên tắc cốt lõi:** Chỉ mount **đúng dữ liệu cần thiết**, theo **phạm vi hẹp nhất**, với **quyền tối thiểu**. Không đưa Docker socket vào container chỉ để tiện thao tác. Nếu một workload thực sự cần quyền truy cập Docker API, hãy coi đó là một quyết định cấp quyền điều khiển hạ tầng phải được review riêng.

### 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **bind mount**, **named volume**, **Compose secrets** và **Docker Engine socket**.
2. Giải thích vì sao mount **/var/run/docker.sock** là quyết định bảo mật khác hẳn mount một file cấu hình.
3. Hiểu rằng **:ro** giới hạn cách truy cập filesystem qua mount, nhưng **không áp đặt phương thức chỉ đọc lên giao thức Docker API**.
4. Nhận diện các thư mục host có nguy cơ cao như **.ssh**, **.aws**, **.kube**, **/etc**, **/var/lib/docker** và thư mục chứa khóa, token hoặc dữ liệu ứng dụng.
5. Phân tích attacker model: image không tin cậy, dependency bị cài mã độc, lỗ hổng thực thi mã, CI job chạy code bên ngoài và quyền Docker Engine.
6. Phân loại tác động **đọc dữ liệu**, **sửa dữ liệu**, **điều khiển daemon**, **di chuyển sang workload khác** và **mất tính sẵn sàng**.
7. Thiết kế một Compose service chỉ mount file/directory giả lập cần thiết ở chế độ read-only, chạy với quyền thấp và không có kết nối mạng trong lab.
8. Quan sát một **Unix control socket mô phỏng**: client có mount **read_only: true** vẫn gửi được lệnh làm thay đổi trạng thái server qua giao thức socket.
9. Phân biệt rủi ro trên Docker daemon rootful, rootless, Docker Desktop và daemon từ xa mà không suy diễn mọi môi trường đều giống nhau.
10. Sử dụng **docker compose config** và bảng kiểm trước khi cho phép workload chạy trên máy phát triển, CI runner hoặc host production.
11. Đề xuất các phương án thay thế: không mount socket, chia sẻ artifact dữ liệu có kiểm soát, API giới hạn chức năng và phân tách môi trường tin cậy.
12. Phân biệt những biện pháp giảm thiểu như **user**, **cap_drop**, **read_only**, **security_opt** với một ranh giới quyền hạn thật sự.

### 2. Container isolation không có nghĩa mọi mount đều vô hại

Container chia sẻ kernel với host Linux và được cô lập bằng các cơ chế như namespaces, cgroups, quyền filesystem và các chính sách an ninh của runtime. Cấu hình Compose có thể làm giảm mức độ truy cập mặc định, nhưng **bind mount là một ngoại lệ được cấu hình có chủ đích vào filesystem host**.

Giả sử trên host có:

~~~text
host-project/
├── public/
│   └── app-config.json
└── private/
    └── credentials.txt
~~~

Nếu chỉ mount **public/app-config.json**, container không tự động nhìn thấy **private/credentials.txt** từ riêng mount đó. Nhưng nếu mount **host-project/** hoặc thư mục cha rộng hơn, container có thể nhìn thấy cả phần không cần thiết.

~~~mermaid
flowchart LR
    Host["Host filesystem"] --> Public["public/app-config.json"]
    Host --> Private["private/credentials.txt"]
    Public --> Narrow["Bind một file cần dùng"]
    Private -. "Không được mount" .-> Narrow
    Host --> Wide["Bind cả thư mục cha"]
    Wide --> App["Process trong container"]
    Narrow --> App
    Wide --> Private
~~~

**Quyền đọc quyết định bằng nhiều lớp:** Đường dẫn có được mount không, mode của mount, UID/GID và quyền của file, user namespace/LSM, cơ chế runtime. Có mount không đồng nghĩa chắc chắn đọc thành công mọi file; nhưng **mở rộng phạm vi mount làm tăng số tài nguyên mà một tiến trình có thể thử truy cập**.

### 3. Bốn cơ chế cần phân biệt trước khi đánh giá rủi ro

| Cơ chế | Ví dụ | Ai quản lý nội dung? | Nguy cơ đáng xem xét |
|---|---|---|---|
| **Bind mount file host** | **./config/app.yml → /app/config.yml** | Chủ yếu do host quản lý | Lộ file không cần thiết, quyền ghi ngược nếu RW |
| **Bind mount thư mục host** | **./src → /workspace** | Thư mục host và tiến trình container | Đọc/ghi nhiều file, source modification, che file trong image |
| **Named volume** | **db_data → /var/lib/postgresql/data** | Docker volume driver và workload | Mất dữ liệu khi xóa, cấp nhầm volume cho container khác |
| **Compose secret** | **db_password → /run/secrets/db_password** | Nguồn file/secret provider theo môi trường Compose | Service vẫn đọc được secret khi được cấp; file-backed secret không tự được mã hóa |
| **Docker Engine socket bind** | **docker.sock → docker.sock** | Docker daemon/API, không phải chỉ một file dữ liệu | Có thể cấp quyền điều khiển container, image, volume, network và tài nguyên host qua daemon |

**Named volume cũng cần kiểm soát quyền.** Một container được cấp mount vào volume database có thể đọc hoặc sửa dữ liệu theo quyền filesystem và process. Named volume **không đồng nghĩa mã hóa, backup hoặc isolation tuyệt đối**.

**Compose secrets** giúp khai báo và cấp đúng resource cho service, thường dưới dạng file ở runtime. Nhưng trong local Compose với **file-backed secrets**, nội dung vẫn xuất phát từ một file host; không được coi đây là kho secrets mã hóa tự động. Một process đã có quyền đọc secret trong container vẫn có thể làm lộ nó nếu bị compromise.

### 4. Docker socket thực chất là gì?

Trên nhiều Docker Engine chạy Linux, endpoint điều khiển cục bộ là một **Unix domain socket**, thường ở đường dẫn:

~~~text
/var/run/docker.sock
~~~

Một client có quyền kết nối socket có thể giao tiếp với **Docker Engine API**. API này được dùng để yêu cầu daemon làm những việc như:

- Liệt kê và kiểm tra containers, networks, images, volumes.
- Tạo, khởi động, dừng, xóa containers theo quyền daemon.
- Cấu hình mounts, network và một số thuộc tính runtime khi tạo containers.
- Xem metadata/logs có thể chứa biến môi trường hoặc thông tin nhạy cảm.
- Thực hiện một số thao tác quản trị làm thay đổi trạng thái tài nguyên Docker.

Trong môi trường daemon **rootful** thông thường, Docker daemon có quyền cao trên host. Khi một workload bên trong container có thể ra lệnh cho daemon đó, ranh giới quyền giữa workload và host có thể suy yếu nghiêm trọng. Một process không cần trực tiếp mở được **/etc/shadow** qua bind mount hiện tại nếu nó có thể yêu cầu daemon tạo workload khác với quyền/mount mạnh hơn.

**Kết luận phân tích:** Quyền Docker API phải được coi như quyền quản trị hạ tầng, **không phải chỉ là quyền “đọc file socket”**.

Cần phân biệt thêm:

- **Rootful daemon:** quyền điều khiển daemon thường có tác động rất lớn tới host và các workload khác.
- **Rootless Docker daemon:** daemon và containers được chạy trong phạm vi quyền của user, giảm một số dạng tác động lên host; nhưng kiểm soát daemon đó vẫn cho phép thao tác các workload, volumes và tài nguyên mà user/daemon quản lý. **Rootless không làm quyền Docker socket trở thành vô hại**.
- **Docker Desktop:** Docker Engine thường nằm trong Linux VM và có cơ chế chia sẻ filesystem/đường dẫn qua host. Quyền và tác động cụ thể khác Linux native; **không nên suy rằng mọi mount socket tự động cho quyền root trực tiếp lên hệ điều hành desktop**, nhưng vẫn là quyền điều khiển môi trường Docker và dữ liệu được chia sẻ.
- **Remote Docker context:** Endpoint có thể dùng TCP/TLS/SSH hoặc cơ chế khác thay vì Unix socket cục bộ. Không thấy file **/var/run/docker.sock** trong container **không chứng minh rằng workload không có quyền truy cập Docker daemon** nếu nó có credentials/endpoint từ xa.

### 5. Vì sao gắn docker.sock:ro không làm Docker API chỉ đọc?

Một ví dụ rất dễ gây hiểu nhầm:

~~~yaml
# MẪU RỦI RO: chỉ dùng để review, KHÔNG chạy.
services:
  watcher:
    image: example/untrusted-watcher:demo
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

Hậu tố **:ro** (hoặc **read_only: true** trong long syntax) áp đặt chế độ chỉ đọc **ở lớp mount filesystem**. Nó không cung cấp một bộ lọc API để chỉ cho phép những request tương đương **GET** và chặn những request thay đổi trạng thái.

Unix socket là **điểm giao tiếp giữa hai tiến trình qua kernel**, không phải một file văn bản thông thường mà client chỉ dùng lệnh đọc file. Khi quyền truy cập inode/socket cho phép kết nối, tiến trình có thể trao đổi dữ liệu yêu cầu/response với server đứng sau socket; quyền gửi một request điều khiển phụ thuộc API server và chính sách authorization của nó.

Sơ đồ:

~~~mermaid
flowchart TB
    C["Process trong container"] --> M["Mount docker.sock :ro"]
    M --> S["Unix socket IPC"]
    S --> API["Docker Engine API"]
    API --> D["Docker daemon với quyền thực tế"]
    D --> Containers["Containers / networks / volumes"]
    D --> Host["Host resources theo quyền daemon"]
    Note["read-only mount ≠ read-only API authorization"] -.-> M
~~~

Do đó:

- **:ro trên socket** có thể bảo vệ metadata của mount theo cơ chế filesystem, **không giới hạn các thao tác Docker API mà endpoint chấp nhận**.
- **read_only: true ở service root filesystem** cũng không tự chặn request qua một socket được mount.
- **cap_drop: [ALL]** và **user không phải root** có thể giảm nhiều quyền cục bộ, nhưng nếu process **vẫn kết nối được Docker API đầy quyền**, đó vẫn là vấn đề nghiêm trọng.
- **network_mode: none** có thể chặn phần lớn đường TCP network của container, nhưng **không tự cắt một Unix socket được mount và có thể kết nối**.

**Không chạy các câu lệnh Docker API nguy hiểm để “thử xem socket có quyền hay không” trên host có dữ liệu thật.** Bài lab ở dưới sử dụng **mock Unix socket** có API vô hại để chứng minh nguyên tắc giao thức mà không chạm Docker socket thật.

### 6. Rủi ro khi mount thư mục nhạy cảm của host

Các đường dẫn dưới đây là **danh sách để nhận diện trong review**, không phải danh sách phải thử mount:

| Nguồn host thường gặp | Tài sản có thể bị lộ | Nguy cơ |
|---|---|---|
| **/var/run/docker.sock** | Docker Engine API | Quyền điều khiển Docker daemon và tài nguyên do nó quản lý |
| **/** | Phần lớn filesystem host qua mount | Phạm vi dữ liệu rất rộng, nguy cơ lộ/chỉnh sửa dữ liệu |
| **/etc** | Cấu hình hệ thống, một số tệp account/cert | Lộ cấu hình, thông tin định danh, khóa nếu có |
| **~/.ssh** | Private key, config SSH, known hosts | Lộ thông tin truy cập các máy/dịch vụ khác |
| **~/.aws** hoặc credential directory của cloud provider | Cloud access keys, profiles, sessions | Lộ quyền truy cập cloud, phạm vi vượt xa Docker host |
| **~/.kube** | kubeconfig, credentials/cert | Điều khiển cluster Kubernetes theo quyền của thông tin đó |
| **/var/lib/docker** | Dữ liệu runtime/image/volume theo daemon | Làm lộ trạng thái workloads hoặc phá hủy dữ liệu nếu có quyền ghi |
| **/var/lib/... của database** | PostgreSQL/MySQL/Redis data files | Lộ dữ liệu, gây corruption nếu chia sẻ/ghi không đúng |
| **/proc**, **/sys** nhạy cảm hoặc host namespace | Thông tin process/kernel tùy cấu hình | Lộ thông tin host, bề mặt tấn công lớn |
| Thư mục **secrets/** của repository | Password, tokens, certificates | Lộ thông tin xác thực và khả năng di chuyển sang hệ khác |
| Thư mục backup chứa dump | Dữ liệu khách hàng/tài chính, thông tin nghiệp vụ | Trích xuất dữ liệu, vi phạm retention/bảo mật |

Một số đường dẫn thuộc host Linux thật; trên Windows/macOS và Docker Desktop, các tương đương hoặc cơ chế chia sẻ đường dẫn có thể khác. Trong review nên xác minh **đường dẫn được resolve ở đâu** thay vì suy đoán chỉ từ ký tự trong YAML.

**Không phải mọi file trong thư mục nhạy cảm đều có thể đọc được dưới mọi UID/LSM**, nhưng việc mount cả thư mục không cần thiết vẫn là một thiết kế có blast radius lớn hơn mount đúng file được phép dùng.

### 7. Đọc được là một tác động bảo mật, kể cả khi mount :ro

Giả sử một container có:

~~~yaml
services:
  report:
    image: example/report:dev
    volumes:
      - type: bind
        source: ./secrets
        target: /mnt/secrets
        read_only: true
~~~

Về filesystem, container không thể sửa các file trong **/mnt/secrets** thông qua mount đó nếu policy read-only được thực thi. Nhưng khi process có quyền đọc file, nó vẫn có thể:

1. Nạp password/token/private key vào bộ nhớ.
2. Đưa nội dung vào application log, error trace hoặc HTTP response do lỗi lập trình.
3. Gửi nội dung qua network tới endpoint mà process kết nối được.
4. Dùng thông tin xác thực để truy cập dịch vụ khác theo quyền của secret.

Do vậy, **read-only giải quyết chủ yếu rủi ro integrity trực tiếp qua mount**, không giải quyết đầy đủ **confidentiality**. Một host directory có cả thông tin công khai và bí mật nên được phân tách từ đầu, thay vì mount cả thư mục rồi hy vọng process “không mở file kia”.

**Một file secret bị đọc trộm vẫn có thể gây thay đổi dữ liệu ở hệ thống khác** thông qua API được secret đó cho phép. Đây là lý do cần đánh giá cả **blast radius của credentials**, không chỉ khả năng ghi lên filesystem host.

### 8. Mô hình đe dọa: ai kiểm soát code trong container?

Đánh giá mount phải xét ai có thể làm code chạy trong workload:

| Tác nhân/đường vào | Ví dụ thực tế | Câu hỏi phải đặt |
|---|---|---|
| Image không đáng tin | Image được tải từ registry hoặc publisher chưa được duyệt | Ai xây image? Có kiểm tra digest/source/dependencies không? |
| Dependency bị compromise | Gói npm/Python tải trong build/startup chứa mã độc | Code có thể chạy khi install hoặc khi app xử lý request không? |
| Lỗ hổng ứng dụng | Upload/parser/command injection dẫn tới code execution | Nếu attacker có code execution trong container, họ nhìn thấy mounts nào? |
| CI chạy code từ pull request | Test/build script của contributor chạy trên self-hosted runner | PR không tin cậy có thể đọc socket, host files hoặc CI secrets không? |
| Admin/automation cấu hình sai | Mount quá rộng để sửa lỗi nhanh | Ai review Compose diff và quyền Docker Engine? |
| Log/artifact collection | Dump file hoặc environment lên CI logs | Secrets/dữ liệu có thể đi ra khỏi phạm vi host không? |
| Sidecar/monitoring | Reverse proxy hoặc agent muốn discover containers | Nó thật sự cần Docker API đầy quyền hay chỉ cần metadata được lọc? |

Câu hỏi trọng tâm: **Nếu tiến trình đó bị điều khiển hoàn toàn, attacker có thể làm gì với những mounts hiện có?** Đây là cách nhìn bảo mật vững hơn câu hỏi “ứng dụng của chúng ta bình thường có đọc những file đó không?”.

Một ứng dụng đúng chức năng nhưng chứa một lỗ hổng RCE có thể biến mount được thiết kế cho tiện lợi thành đường truy cập dữ liệu hoặc control plane.

### 9. Ma trận tác động theo loại mount

| Mount | Confidentiality | Integrity | Control plane / lateral movement | Đánh giá ban đầu |
|---|---|---|---|---|
| Một file cấu hình không bí mật, RO | Thấp nếu thật sự không chứa secret | Thấp qua mount | Thấp | Có thể chấp nhận với review |
| Một thư mục source chứa code, RW | Có thể lộ source | Có thể sửa source/build output trên host | Tùy toolchain/CI | Trung bình đến cao |
| Một thư mục backup/dữ liệu khách hàng, RO | **Cao** | Thấp trực tiếp qua mount | Secret trong backup có thể tăng rủi ro | Cao |
| Thư mục private keys/cloud credentials, RO | **Rất cao** | Tác động gián tiếp qua credentials | **Rất cao**, tùy quyền credential | Cao/nghiêm trọng |
| Database data directory, RW | **Cao** | **Cao**, nguy cơ corruption | Có thể ảnh hưởng dịch vụ khác | Cao/nghiêm trọng |
| Docker Engine socket, kể cả :ro | **Cao** | **Cao thông qua API** | **Rất cao** theo quyền daemon | Nghiêm trọng nếu endpoint đầy quyền |
| Toàn host filesystem RW | **Rất cao** | **Rất cao** | Nhiều đường tác động | Nghiêm trọng |

Đây là **phân loại định tính phục vụ thảo luận**, không phải công thức chấm điểm chuẩn cho mọi tổ chức. Điểm rủi ro cụ thể còn tùy môi trường rootful/rootless, quyền UID, daemon authorization, dữ liệu nhạy cảm, trust của image, network egress và kiểm soát giám sát.

**Cảnh giác với “RO nghĩa là low risk”.** Một mounted backup read-only chứa thông tin cá nhân có thể là rủi ro bảo mật dữ liệu rất lớn; một socket read-only nhưng cho quyền Docker API có thể gây tác động vượt xa một file mount writable thông thường.

### 10. Chuẩn bị lab an toàn: không dùng Docker socket thật

Bài lab sử dụng **hai mô phỏng tách biệt**:

1. **Host directory giả lập**: tạo một thư mục public và một thư mục “private” chỉ chứa dữ liệu mẫu vô hại. Ta so sánh container được mount đúng public directory với container được mount thêm thư mục private theo cách cố ý mở rộng phạm vi.
2. **Unix control socket mô phỏng**: một Python server tự tạo **/run/mock/control.sock** trên named volume, hỗ trợ đúng ba lệnh vô hại **PING**, **COUNT** và **INCREMENT**. Client gắn volume ở chế độ **read_only: true** nhưng vẫn gửi **INCREMENT** làm tăng bộ đếm trên server. Bài thử này minh họa rằng mode read-only trên socket path **không phải authorization cho các lệnh của protocol**.

**Bài lab KHÔNG đọc hay mount /var/run/docker.sock, ~/.ssh, ~/.aws, /etc hoặc bất kỳ thư mục host nhạy cảm thật nào.** Không làm theo ví dụ xấu ở đầu bài trên máy có dữ liệu thật.

Cần Docker Engine, Compose plugin v2, terminal, editor và kết nối mạng lần đầu để pull **python:3.12-slim**. Mọi lệnh bên dưới chạy từ thư mục lab riêng.

~~~text
compose-mount-security-lab/
├── compose.yaml
└── demo-host/
    ├── public/
    │   └── message.txt
    └── simulated-private/
        └── fake-token.txt
~~~

Tạo đúng các file trên. Nội dung **demo-host/public/message.txt**:

~~~text
PUBLIC_CONFIGURATION_FOR_LAB
~~~

Nội dung **demo-host/simulated-private/fake-token.txt**:

~~~text
FAKE_TOKEN_FOR_SECURITY_DEMO_ONLY
~~~

Dòng bắt đầu bằng **FAKE_** là chuỗi giả lập không có quyền đăng nhập và không được tái sử dụng làm secret thật.

**Nếu quyền file host quá hạn chế**, user non-root trong container có thể không đọc được file mẫu. Điều này chứng tỏ quyền filesystem có tác dụng, không chứng tỏ mount không tồn tại. Chỉ điều chỉnh quyền trong **thư mục lab**, không thay đổi permission trên host credentials hoặc Docker socket.

### 11. Tạo Compose file với hai bài thử

Tạo **compose.yaml**:

~~~yaml
name: compose-mount-security-lab

services:
  safe_reader:
    image: python:3.12-slim
    user: "10001:10001"
    read_only: true
    network_mode: "none"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: bind
        source: ./demo-host/public
        target: /data/public
        read_only: true
    command:
      - python
      - -c
      - |
        from pathlib import Path
        public = Path("/data/public/message.txt")
        private = Path("/data/simulated-private/fake-token.txt")
        print("public_exists:", public.is_file())
        print("public_readable:", public.read_text().strip() == "PUBLIC_CONFIGURATION_FOR_LAB")
        print("private_visible:", private.exists())

  overbroad_reader:
    image: python:3.12-slim
    profiles: ["audit"]
    user: "10001:10001"
    read_only: true
    network_mode: "none"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: bind
        source: ./demo-host/public
        target: /data/public
        read_only: true
      - type: bind
        source: ./demo-host/simulated-private
        target: /data/simulated-private
        read_only: true
    command:
      - python
      - -c
      - |
        from pathlib import Path
        fake = Path("/data/simulated-private/fake-token.txt")
        print("private_visible:", fake.is_file())
        try:
            content = fake.read_text()
            print("private_readable:", content.startswith("FAKE_TOKEN_"))
            print("private_length:", len(content))
        except PermissionError:
            print("private_readable: false (file permissions)")

  mock_daemon:
    image: python:3.12-slim
    profiles: ["toy"]
    network_mode: "none"
    volumes:
      - type: volume
        source: mock_socket
        target: /run/mock
    command:
      - python
      - -u
      - -c
      - |
        import os
        import socket

        path = "/run/mock/control.sock"
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass

        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(path)

        # Chỉ cho mock socket trong lab; KHÔNG làm vậy với Docker socket.
        os.chmod(path, 0o666)
        server.listen(8)
        count = 0
        print("MOCK CONTROL READY", flush=True)

        while True:
            conn, _ = server.accept()
            with conn:
                request = conn.recv(128).strip()
                if request == b"PING":
                    answer = b"PONG\n"
                elif request == b"COUNT":
                    answer = f"{count}\n".encode()
                elif request == b"INCREMENT":
                    count += 1
                    answer = f"{count}\n".encode()
                else:
                    answer = b"ERR\n"
                conn.sendall(answer)
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import socket; s=socket.socket(socket.AF_UNIX); s.settimeout(2); s.connect('/run/mock/control.sock'); s.sendall(b'PING\\n'); assert s.recv(128).strip() == b'PONG'"
      interval: 2s
      timeout: 3s
      retries: 10
      start_period: 3s

  mock_client:
    image: python:3.12-slim
    profiles: ["toy"]
    user: "10001:10001"
    read_only: true
    network_mode: "none"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: volume
        source: mock_socket
        target: /run/mock
        read_only: true
    command:
      - python
      - -c
      - |
        import socket

        def request(command):
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.settimeout(3)
                sock.connect("/run/mock/control.sock")
                sock.sendall(command + b"\n")
                return sock.recv(128).decode().strip()

        print("before:", request(b"COUNT"))
        print("increment_response:", request(b"INCREMENT"))
        print("after:", request(b"COUNT"))

volumes:
  mock_socket:
~~~

**Đọc kỹ cấu hình trước khi chạy:**

- **safe_reader** chỉ nhận file public; không mount đường dẫn private.
- **overbroad_reader** được cố ý mount thêm thư mục **simulated-private**, nhưng đó là dữ liệu giả lập. Nó vẫn có **read_only: true**, user non-root, cap_drop, root filesystem RO và network none.
- **mock_daemon** tạo **Unix socket riêng của bài lab**, không phải Docker API. Nó có quyền chỉnh **biến count trong bộ nhớ Python của chính mình**, không điều khiển container hoặc host.
- **mock_client** chỉ được mount named volume **mock_socket** dạng **read_only: true**; không có network TCP và không có Docker socket.
- **mock_daemon** dùng quyền **0666 trên socket giả** để một user non-root trong lab có thể kết nối. **Không bao giờ áp dụng chmod 666 cho Docker socket thật.**
- **profiles: ["audit"]** và **profiles: ["toy"]** giúp các service minh họa không được tạo khi bạn chỉ chạy phần mặc định. **Profiles không phải cơ chế phân quyền**: người có quyền Docker vẫn có thể chủ động gọi service này.

**Vì sao không dùng một API thật?** Để tách rõ cơ chế Unix IPC khỏi quyền cao của Docker daemon và không tạo ví dụ có thể làm thay đổi tài nguyên Docker host. Bài mock chỉ cho phép đọc và tăng một số nguyên vô hại trong process server.

### 12. Preflight: kiểm tra đúng model và đường dẫn

Chạy:

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --profiles
docker compose config
~~~

Kiểm tra cấu hình hiệu lực:

| Service | Được mount gì? | Mục tiêu bài thử |
|---|---|---|
| **safe_reader** | Chỉ **demo-host/public** RO | Container không thấy fake-private |
| **overbroad_reader** | Public RO và simulated-private RO | Quyền đọc vẫn có thể tồn tại dù RO |
| **mock_daemon** | Named volume **mock_socket** RW | Server IPC vô hại |
| **mock_client** | **mock_socket** RO | Read-only mount không chặn giao thức socket |
 
**config --quiet** chỉ giúp kiểm tra schema/định dạng, **không chứng minh Compose file an toàn**. **config** có thể hiển thị đường dẫn host đã được resolve, nên khi làm với file thật phải tránh in hoặc chia sẻ output chứa thông tin nhạy cảm.

**Cảnh báo về quyền truy cập Docker:** Bản thân người chạy **docker compose config** hoặc **docker inspect** từ tài khoản có quyền Docker cũng có thể có quyền rất mạnh lên daemon. Trong lab, chỉ sử dụng những lệnh đã nêu và dữ liệu giả, không mở rộng kiểm thử sang host resources thật.

### 13. Thí nghiệm A — Mount hẹp chỉ cho phép đọc file public

Chạy service an toàn dưới dạng one-shot:

~~~bash
docker compose run --rm --no-deps safe_reader
~~~

Kỳ vọng khi file public có quyền đọc:

~~~text
public_exists: True
public_readable: True
private_visible: False
~~~

Giải thích:

- **/data/public/message.txt** xuất hiện vì được mount tường minh.
- **/data/simulated-private/fake-token.txt** không xuất hiện vì không có mount tương ứng.
- Mặc dù thư mục **simulated-private** nằm trong cùng project host, container không tự thấy nó khi chỉ được mount thư mục **public**.
- **network_mode: none** trong lab cũng loại bỏ nhu cầu gửi thông tin qua network; nhưng quan trọng nhất là container **không được cấp đường dẫn private**.

Nếu **public_readable** báo lỗi PermissionError, kiểm tra quyền của **file giả lập** và user mapping. Đừng sửa bằng cách chạy container privileged hoặc nới quyền của các thư mục thật. Mục tiêu là chứng minh **mount scope** và **least privilege**, không phải “bắt buộc mọi file host phải readable”.

### 14. Thí nghiệm B — Read-only không che nội dung của thư mục private đã mount

Chạy:

~~~bash
docker compose --profile audit run --rm --no-deps overbroad_reader
~~~

Kỳ vọng trên file lab có quyền đọc thông thường:

~~~text
private_visible: True
private_readable: True
private_length: ...
~~~

**private_length** phụ thuộc số ký tự và ký tự xuống dòng của file bạn tạo; bài không yêu cầu một số cố định.

Điều xảy ra:

1. Compose cho overbroad_reader nhìn thấy **demo-host/simulated-private** bên trong container.
2. Mount có **read_only: true** nên hạn chế sửa file thông qua đường mount.
3. Process non-root vẫn có thể **mở và đọc** nếu filesystem permission cho phép.
4. Container chỉ in trạng thái và độ dài, **không in nội dung fake token**, nhằm duy trì thói quen không đưa secrets vào logs.

**Bài học rủi ro:** Nếu thư mục này chứa **private key, cloud credentials hoặc backup thật**, read-only mount vẫn là một đường tiếp xúc dữ liệu không cần thiết. Trong ứng dụng thật có network egress, lỗ hổng ứng dụng có thể khiến dữ liệu đã đọc bị truyền đi. **Không dùng chế độ RO làm lý do mount mọi secret vào mọi container**.

**Lưu ý:** Nếu file permissions từ host khiến private_readable false, đó là một lớp bảo vệ bổ sung. Nhưng phạm vi mount vẫn đang rộng hơn nhu cầu: tên file và một phần metadata có thể vẫn lộ, và thay đổi UID/permission hoặc runtime image sau này có thể làm dữ liệu đọc được. Hãy giảm phạm vi mount ngay từ thiết kế.

### 15. Thí nghiệm C — Read-only Unix socket không đồng nghĩa protocol chỉ đọc

Đây là bài thử mô phỏng trung tâm của phần Docker socket, **không sử dụng Docker socket thật**.

Khởi động mock server:

~~~bash
docker compose --profile toy up -d mock_daemon
docker compose --profile toy ps -a
docker compose --profile toy logs --tail=30 mock_daemon
~~~

Kỳ vọng server in **MOCK CONTROL READY** và sau healthcheck trở thành healthy. Nó tạo socket **/run/mock/control.sock** trong named volume **mock_socket**.

Bây giờ chạy client one-shot:

~~~bash
docker compose --profile toy run --rm --no-deps mock_client
~~~

Dự kiến ở lần đầu (nếu mock daemon mới khởi động và count đang bằng 0):

~~~text
before: 0
increment_response: 1
after: 1
~~~

Chạy client lần nữa:

~~~bash
docker compose --profile toy run --rm --no-deps mock_client
~~~

Khi cùng mock_daemon vẫn chạy, kết quả dự kiến:

~~~text
before: 1
increment_response: 2
after: 2
~~~

**Vì sao đây là điều đáng chú ý?**

- Client **không có quyền ghi thông thường qua mount volume** vì khai báo **read_only: true**.
- Client vẫn có thể **connect tới Unix socket** nếu quyền trên socket inode cho phép.
- Client gửi thông điệp **INCREMENT** qua socket; **server** nhận thông điệp và thay đổi state count của chính server.
- Đây là **hành động đổi trạng thái thông qua API/protocol**, không phải client trực tiếp ghi file qua mount.

Đây là cơ chế khái niệm giải thích vì sao **:ro trên Docker socket không phải read-only Docker API authorization**. Với Docker API thật, phạm vi lệnh và tác động phụ thuộc daemon/authorization, có thể nghiêm trọng hơn mock counter rất nhiều.

**Không suy rộng rằng bất kỳ socket nào cũng cho phép kết nối**: permission của socket inode, UID/GID, LSM, mount namespace và chính sách của server còn quyết định được phép kết nối/thao tác gì. Bài mock cấp quyền trên **socket giả** để minh họa giao thức, không phải chỉ dẫn thay đổi quyền Docker socket.

### 16. Quan sát mounts bằng CLI mà không đọc dữ liệu nhạy cảm

Nếu muốn xác minh các mount thực tế của **mock_daemon** khi nó còn chạy:

~~~bash
docker compose --profile toy ps -q mock_daemon
~~~

Thay **CONTAINER_ID** bằng ID thực:

~~~bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
~~~

Kỳ vọng bạn thấy named volume **mock_socket** gắn vào **/run/mock**. Với container one-shot **mock_client** đã bị **--rm** xóa sau khi chạy, bạn sẽ không còn ID để inspect; có thể dựa vào **docker compose config** và output test hoặc chạy lại theo một workflow quan sát được.

Không sử dụng **docker inspect** để cố lấy secrets hoặc dữ liệu từ container khác. Trong môi trường thật, thông tin metadata của mounts có thể chứa **đường dẫn host nhạy cảm** và một số cấu hình đã nội suy. Chỉ lưu/chia sẻ dữ liệu diagnostic cần thiết.

### 17. Thí nghiệm D — Đổi điều kiện truy cập là thay đổi trust boundary

So sánh kết quả ba phép thử:

| Mô hình | Đối tượng được cấp quyền | Có thể đọc dữ liệu? | Có thể tạo tác động thay đổi trạng thái? |
|---|---|---|---|
| **safe_reader** | Chỉ public directory RO | Chỉ dữ liệu public đã được cấp | Không có API điều khiển nào được mount trong bài |
| **overbroad_reader** | Public RO và fake-private RO | Có thể đọc fake-private theo file permissions | Không ghi file trực tiếp qua RO mount; nhưng đọc vẫn có thể lộ dữ liệu |
| **mock_client** | Unix control socket trên volume RO | Có thể nhận dữ liệu server trả | **Có**, gửi INCREMENT để server tự đổi state |

**Một mount không chỉ là “đường dẫn”.** Nó có thể cấp quyền tới **dữ liệu tĩnh**, **database files đang hoạt động**, **socket IPC** hoặc **control plane**. Cùng cú pháp **volumes** trong Compose có thể tạo ra các mức rủi ro hoàn toàn khác nhau.

Khi review một mount, phải hỏi **đích mount đại diện cho cái gì** và **đằng sau đường dẫn đó có endpoint điều khiển nào không**, thay vì chỉ nhìn nhãn **read_only**.

### 18. Dọn lab an toàn

Khi hoàn thành:

~~~bash
docker compose --profile audit --profile toy down
~~~

Lệnh **down** mặc định dừng/xóa container và network của project, **giữ named volume mock_socket**. Nếu khởi động lại **mock_daemon**, script xóa socket giả cũ rồi tạo socket mới. Trạng thái count là biến bộ nhớ trong mock_daemon, nên restart tiến trình làm count trở lại 0; đây không phải ví dụ persistence của dữ liệu nghiệp vụ.

**Không cần down -v** để kết thúc lab. Nếu bạn cố ý muốn xóa volume mock_socket, trước tiên xác nhận project name và volume thuộc lab; không áp dụng một lệnh xóa hàng loạt cho host Docker đang chứa Redis/PostgreSQL có dữ liệu.

Xóa riêng thư mục **compose-mount-security-lab** của bài thực hành sau khi không còn cần có thể thực hiện bằng công cụ quản lý file thông thường; không cần chạm thư mục bí mật nào trên host.

### 19. Làm thế nào review một mount Docker socket trong Compose?

Khi phát hiện một dòng tương đương:

~~~yaml
# CHỈ ĐỌC ĐỂ REVIEW. Không dùng làm cấu hình triển khai.
volumes:
  - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

hãy mở một **security review** theo các bước:

1. **Xác minh nguồn:** Nó có thực sự là socket của Docker daemon nào? Đường dẫn trên Linux host, socket của Docker Desktop VM, socket forwarded hay endpoint khác?
2. **Xác minh người gọi:** Image/service nào được mount, nguồn image từ đâu, ai có thể cập nhật image và code bên trong?
3. **Phạm vi API thật:** Service cần những dữ liệu/hành động nào? Chỉ cần danh sách containers, hay thật sự cần tạo/dừng containers?
4. **Quyền daemon:** Rootful hay rootless? Có policy authorization/guardrails phía daemon không? Workload đang thao tác cùng daemon với production/database không?
5. **Blast radius:** Các projects, volumes, networks, secrets và host paths nào nằm trong quyền daemon?
6. **Kênh xâm nhập:** Service có mở cổng HTTP, nhận untrusted payload, cài plugin, chạy code PR hoặc dùng dependency chưa kiểm soát không?
7. **Network & exfil:** Service có internet egress không? Trong trường hợp API có thể sửa container, việc tắt egress của chính service có đủ không?
8. **Biện pháp thay thế:** Có thể cho service một danh sách metadata được xuất ra file, một event feed giới hạn hoặc một API broker chỉ cung cấp hành động được phép thay vì full socket không?
9. **Quyết định phê duyệt:** Ai chịu trách nhiệm chấp nhận rủi ro? Có log và review lại khi image/daemon/environment đổi không?
10. **Kế hoạch thu hồi:** Nếu workload bị compromise, làm sao ngắt quyền, kiểm tra tài nguyên daemon và rotate secrets có thể đã bị đọc?

**Một điều kiện chấp nhận quan trọng:** Nếu service không cần Docker API để hoàn thành chức năng chính, **không mount socket**. Đây thường là phương án an toàn và đơn giản hơn cố tìm cách làm một full-control socket trở nên “read-only”.

### 20. Các hướng thay thế gắn Docker socket trực tiếp

| Nhu cầu | Hướng thiết kế nên đánh giá | Giới hạn cần nhớ |
|---|---|---|
| Dashboard chỉ cần tên/status containers | Xuất metadata có kiểm soát từ một tác vụ hạ tầng tin cậy | Phải bảo vệ luồng xuất dữ liệu và giới hạn trường nhạy cảm |
| Reverse proxy cần biết backend | Cấu hình service DNS/static upstream hoặc discovery service có quyền hẹp | Có thể cần update routing khi scale/recreate |
| CI cần build image | Chạy build qua môi trường runner đã kiểm soát hoặc builder tách biệt | Không mặc định cho code PR quyền daemon production |
| Automation cần start/stop container | Tạo broker/API công việc với allowlist hành động, target và xác thực | Broker trở thành thành phần nhạy cảm cần audit và policy |
| Monitoring cần logs/metrics | Cấp endpoints quan sát theo phạm vi hoặc collector có quyền hạn chế | Không cho collector full Docker API chỉ vì tiện |
| Workload cần file cấu hình | Mount đúng file/directory không bí mật, RO | Quyền đọc và thay đổi config vẫn cần kiểm soát |
| Workload cần password/token | Cấp đúng secret cho đúng service, thời hạn/role tối thiểu | Process vẫn đọc được secret khi đang chạy |
| Dev cần chạy Docker CLI bên trong container | Cân nhắc chạy CLI ở host/runner hoặc môi trường daemon biệt lập | Đừng nhầm Docker CLI trong image với nhu cầu được cấp host socket |

Một **Docker socket proxy** có allowlist API/method có thể làm giảm quyền so với full socket, nhưng **không tự trở thành ranh giới tin cậy hoàn hảo**. Một endpoint có vẻ “đọc” vẫn có thể làm lộ metadata/secrets; một endpoint được phép tạo container có thể mang tác động lớn. Phải đánh giá **các request/fields/action cụ thể, các API versions và khả năng bypass**, đồng thời cô lập proxy khỏi workloads không tin cậy.

Nếu dùng Docker authorization plugin, mTLS hay remote daemon, phải thiết kế và kiểm thử chính sách thật sự. **Transport được mã hóa không đồng nghĩa client chỉ có quyền đọc.**

### 21. Rủi ro đặc biệt trên CI và self-hosted runners

Trong môi trường CI, nguy cơ tăng khi **code không được tin cậy hoàn toàn** có thể chạy gần host Docker:

- Một pull request từ contributor ngoài tổ chức có thể thay script test, Dockerfile, Compose YAML hoặc dependency.
- Nếu job có quyền Docker Engine đầy đủ trên **self-hosted runner dùng chung**, mã không tin cậy có thể truy cập containers/volumes của các job khác theo khả năng daemon.
- Nếu job còn được cấp registry/cloud credentials, một lỗ hổng hoặc dependency độc hại có thể gây tác động sang hạ tầng ngoài Docker host.
- Dùng chung runner lâu dài tăng nguy cơ để sót file, cache, volume, credential giữa các lần chạy.
- Chỉ đổi **-p project-name** giúp phân nhóm container/network/volume Compose, **không tự cách ly quyền Docker API** khi mọi job dùng cùng daemon.

**Nguyên tắc tổ chức:** CI untrusted nên chạy trên runner/daemon biệt lập, ephemeral khi phù hợp, với credentials phạm vi tối thiểu và cleanup được kiểm soát. Không mount host Docker socket vào các test containers chỉ để họ tự chạy docker compose hoặc tự xem containers khác.

Một cách tiếp cận tốt hơn là để **orchestrator CI được tin cậy** chạy Compose từ bên ngoài container test:

~~~text
CI orchestrator (trusted context)
    ├─ docker compose up các dependencies
    ├─ docker compose run test_runner
    ├─ thu exit code và logs đã được lọc
    └─ docker compose down đúng project

Test runner container
    ├─ giao tiếp API/database test trên network nội bộ
    ├─ không cần Docker socket
    └─ không cần host cloud credentials
~~~

**Không biến test runner thành Docker administrator** nếu chức năng của nó chỉ là gọi HTTP API và kiểm chứng dữ liệu.

### 22. Các lớp hardening có tác dụng gì, và không có tác dụng gì?

Ví dụ một service chỉ cần đọc file cấu hình công khai:

~~~yaml
services:
  app:
    image: example/app:reviewed
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: bind
        source: ./config/public.yml
        target: /app/public.yml
        read_only: true
~~~

**Đây là mẫu cấu trúc minh họa**, không phải image ứng dụng có thật để chạy. Các biện pháp:

| Biện pháp | Điều nó thường cải thiện | Điều nó không tự bảo đảm |
|---|---|---|
| **user: UID:GID không root** | Giảm quyền filesystem/process trong container khi quyền host mapping phù hợp | Không vô hiệu một Docker API endpoint đã cho phép process kết nối |
| **read_only: true** ở service | Hạn chế ghi lên root filesystem container | Không làm các volume RW thành RO; không ngăn đọc secrets |
| **bind read_only: true** | Hạn chế ghi qua mount đó | Không ngăn đọc hoặc gửi lệnh qua socket IPC |
| **cap_drop: [ALL]** | Giảm Linux capabilities của process | Không biến một service có Docker socket quyền cao thành vô hại |
| **no-new-privileges** | Ngăn một số đường tăng quyền qua exec | Không giới hạn Docker API method nếu API cho phép |
| **network_mode: none** | Loại bỏ phần lớn giao tiếp mạng TCP/IP của container | Không tự ngăn Unix socket được mount |
| **Không dùng privileged** | Tránh bỏ qua nhiều cơ chế isolation | Vẫn có thể bị rủi ro nếu mount secrets/Docker socket |
| **Seccomp/AppArmor/SELinux phù hợp** | Giảm syscall/file access hoặc miền thực thi theo chính sách | Không thay thế review phạm vi và quyền control-plane |
| **Rootless/user namespaces** | Giảm/đổi phạm vi quyền OS của daemon/workload | Không tự loại bỏ rủi ro đọc dữ liệu đã cấp cho workload |

**Hardening cần tính đúng chức năng.** Một app cần ghi cache thì nếu root filesystem RO phải có temp/cache directory RW riêng được giới hạn. Không biến hardening thành các flags ngẫu nhiên rồi bỏ kiểm thử chức năng và quyền thực tế.

**Không khẳng định “không root là an toàn tuyệt đối”.** Nếu socket file cho user non-root quyền kết nối tới daemon có quyền cao, quyền API vẫn có thể rất lớn. Ngược lại, nếu quyền filesystem thực sự chặn kết nối, process không tự có quyền socket; phải xác minh cơ chế đang vận hành.

### 23. Cẩn trọng khi mount path host ở Docker Desktop/Windows/macOS

Docker trên Windows/macOS thường chạy Linux containers thông qua một môi trường VM hoặc cơ chế tích hợp. Một bind mount **./demo-host/public** được Docker Desktop map từ thư mục host sang container theo hệ thống chia sẻ file của nền tảng.

Điều này tạo các khác biệt cần kiểm tra:

- Đường dẫn **/etc** trong Linux container không nhất thiết là cùng một hệ filesystem với **/etc** trên macOS.
- Một socket path trong VM không nhất thiết là socket native của hệ điều hành desktop.
- Quyền file từ NTFS/macOS/WSL có thể được chuyển đổi qua lớp filesystem sharing, nên hành vi UID/GID và RO có thể khác kỳ vọng.
- Mount **./** từ repository có thể vô tình chứa files nhạy cảm dù không trỏ đến một thư mục hệ thống cụ thể.
- Một file tuyệt đối có thể resolve ở **Docker daemon host** thay vì máy chạy CLI nếu dùng daemon từ xa; phải xác nhận Docker context.

**Không dựa vào tên đường dẫn để chứng minh host đã được bảo vệ hoặc đã bị truy cập.** Trong đánh giá thực tế, phải xác nhận daemon location, mount source được resolve và permission model của nền tảng.

### 24. Thiết kế mount hẹp cho ứng dụng thật

Thay vì mount toàn bộ repository:

~~~yaml
# Mẫu cần xem xét vì phạm vi rộng.
services:
  app:
    image: example/app:dev
    volumes:
      - .:/workspace
~~~

hãy cân nhắc chỉ mount những đường dẫn cần thiết:

~~~yaml
services:
  app:
    image: example/app:dev
    volumes:
      - type: bind
        source: ./src
        target: /workspace/src
        read_only: true
      - type: bind
        source: ./config/public.yml
        target: /workspace/config/public.yml
        read_only: true
~~~

Nếu ứng dụng cần ghi cache hoặc output:

~~~yaml
services:
  app:
    image: example/app:dev
    volumes:
      - type: bind
        source: ./src
        target: /workspace/src
        read_only: true
      - type: volume
        source: app_cache
        target: /workspace/cache

volumes:
  app_cache:
~~~

Ở cách này, source host được giữ RO, output ghi vào volume riêng. Đây là một ví dụ **giảm quyền và phạm vi host mount**, nhưng app vẫn cần image đáng tin, quyền tối thiểu và kiểm soát dữ liệu vào/ra.

**Không mount file secret cạnh public config nếu không bắt buộc.** Tách đường dẫn config không nhạy cảm khỏi thư mục chứa private keys, token hoặc dump. Nếu service cần secret, cấp đúng secret cho nó qua cơ chế phù hợp, giới hạn thời gian và quyền credentials.

### 25. Kiểm tra path source trước khi deploy

Một review nên trả lời được:

1. **source là đường dẫn gì sau nội suy?** Một biến môi trường trống/sai có thể làm mount rộng hơn dự định.
2. **Nó trỏ tới file hay directory?** Typos hoặc path không tồn tại có thể gây lỗi hoặc tạo directory ngoài dự kiến theo cú pháp/phiên bản.
3. **Có symlink không?** Path thực có thể đi tới vị trí khác tên hiển thị; cần xác minh nguồn theo filesystem/platform.
4. **Nó nằm trong project hay trỏ tới hệ thống/credential folder?**
5. **Đích mount nằm ở đâu trong container?** Có che khuất file image, code, dependencies hoặc secret khác không?
6. **RO/RW và UID/GID có đáp ứng mục đích tối thiểu không?**
7. **Ai có thể điều khiển image và code chạy dưới mount?**
8. **Có resource nào được cấp ngoài mount không?** Network, devices, Docker API endpoint, privileged mode.
9. **Có thể thay mount bằng copy artifact khi build, service config hoặc secret phạm vi hẹp không?**
10. **Có cơ chế audit, rotation và cleanup khi bị lộ không?**

Trong long syntax **bind**, một số phiên bản Compose hỗ trợ thiết lập để không tự tạo source directory khi đường dẫn host chưa tồn tại:

~~~yaml
services:
  app:
    image: example/app:dev
    volumes:
      - type: bind
        source: ./config/public.yml
        target: /app/public.yml
        read_only: true
        bind:
          create_host_path: false
~~~

Trường này giúp tránh một số lỗi typo path bị chuyển thành thư mục ngoài dự định, nhưng **không xác minh file an toàn, đúng schema hoặc không chứa secrets**. Kiểm tra khả năng hỗ trợ trong phiên bản Docker Compose đang dùng trước khi áp dụng.

### 26. Cách kiểm tra Compose config mà không làm lộ nội dung bí mật

Dùng đúng tập Compose files và project name:

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config
~~~

**config --quiet** đánh giá tính hợp lệ schema/biểu thức Compose; nó không đánh giá lỗ hổng image hay quyết định rằng mount scope đã an toàn. **config** cho thấy file YAML đã merge, paths được resolve, volumes, secrets, user và các trường bảo mật khác.

Khi review trên CI/production:

- Không tự động in toàn bộ **docker compose config** vào logs công khai nếu nó chứa biến đã nội suy, mount paths nhạy cảm hoặc thông tin cấu hình cần bảo vệ.
- Xác minh có **docker.sock** hoặc host credential directories trong tất cả những file được ghép, không chỉ file base. Một file override có thể thêm mount rủi ro.
- Kiểm tra **volumes** ở từng service, kể cả service gắn profile hoặc chỉ chạy theo workflow hiếm gặp.
- Không nhầm **profiles** với security: service gắn **profiles: [admin]** vẫn có thể được người có quyền Docker nhắm đích danh để chạy.
- Không chỉ đọc Dockerfile: mount runtime ở Compose có thể che filesystem trong image hoặc cấp quyền mới không được thể hiện trong Dockerfile.
- Kiểm tra cả **secrets**, **devices**, **privileged**, **pid**, **network_mode**, **userns_mode**, **cap_add** và các cơ chế thay đổi boundary nếu có.

**Điểm phê duyệt:** Không cho rằng lệnh config exit 0 nghĩa là security review PASS. Nó chỉ xác nhận Compose model hợp lệ; việc mount đúng hay sai về bảo mật là quyết định cần threat model và xác minh thực tế.

### 27. Các tình huống sai lầm phổ biến

**Sai lầm A — “Mount docker.sock:ro chỉ cho xem containers”.**

Sai. **RO trên bind mount** không phải bộ lọc Docker API. Một endpoint Docker Engine đầy quyền có thể nhận các yêu cầu thay đổi tài nguyên. Phải loại full socket hoặc giới hạn quyền ở lớp API/daemon thực sự.

**Sai lầm B — “Chạy user 10001 là an toàn dù socket được mount”.**

Không đủ. User non-root có thể giảm quyền đọc filesystem, nhưng nếu nó vẫn kết nối được endpoint quản trị, phạm vi quyền API không do UID đơn độc quyết định.

**Sai lầm C — “Thư mục credentials mount RO không thể gây mất dữ liệu”.**

Sai. Credentials bị đọc có thể cho phép một actor truy cập và thay đổi tài nguyên ở bên ngoài container, thậm chí bên ngoài Docker host.

**Sai lầm D — “Thêm profiles: [admin] là đã giấu service nguy hiểm”.**

Sai. Profiles chỉ ảnh hưởng service selection của lệnh Compose thông thường, **không xác thực người dùng hay cấm target service**.

**Sai lầm E — “Không publish ports thì container không thể gửi secrets đi”.**

Không chắc. Service có thể còn network egress qua default network hoặc các endpoints khác. Không có inbound ports không đồng nghĩa egress bị chặn.

**Sai lầm F — “No network chặn được Docker socket”.**

Không đủ. Một Unix socket được mount là kênh giao tiếp local IPC, độc lập với việc container có TCP network interface hay không.

**Sai lầm G — “Named volume và backup đều được Docker bảo vệ”.**

Không đúng. Volume cần backup, access control và lifecycle riêng. Một container được cấp volume không cần thiết có thể đọc/ghi theo quyền của mount.

**Sai lầm H — “Cùng docker.sock nhưng khác Compose project nên được cô lập”.**

Sai về quyền Docker API. Project labels/names không phải authorization boundary nếu client có quyền daemon toàn cục.

### 28. Troubleshooting và review bảo mật

| Hiện tượng/phát hiện | Nguyên nhân hoặc hiểu nhầm | Cách xử lý |
|---|---|---|
| Service có **docker.sock:ro** | Tưởng mount RO làm API RO | Chặn thiết kế hoặc review quyền Docker API; tìm phương án không cấp socket |
| Image bên thứ ba đòi mount docker.sock | Sản phẩm dùng Docker discovery/control | Xác định endpoint cần thiết, đánh giá nhà cung cấp, tách daemon/broker |
| Container non-root vẫn đọc secret | File permission/UID mapping cho phép, và path đã mount | Không mount secret không cần thiết; dùng least privilege |
| Mount **./** lộ thư mục .aws/.ssh trong repo/workspace | Phạm vi bind quá rộng | Mount src/config hẹp; tổ chức lại thư mục dữ liệu |
| Root filesystem RO nhưng process vẫn thay đổi backend qua API | RO rootfs không giới hạn mạng/socket APIs | Thiết kế authorization ở control plane |
| **network_mode: none** mà mock_client vẫn INCREMENT | Unix socket IPC được mount | Hành vi minh họa đúng; loại socket không cần thiết |
| **Permission denied** khi đọc fake file trong lab | User non-root hoặc quyền host file chặn đọc | Kiểm tra file giả lập; không nâng quyền trên thư mục thật |
| **Cannot connect** tới Unix mock socket | Mock server chưa ready, socket path/quyền sai | Xem mock_daemon logs/health, volume/path, chạy server trước client |
| File mount đột nhiên thành thư mục | Source path không tồn tại/typo và cơ chế tạo path | Kiểm tra source, dùng create_host_path:false khi được hỗ trợ |
| CI PR có thể chạy Docker commands trên runner dùng chung | Runner cấp daemon scope quá rộng | Cô lập runner/daemon, giới hạn code/credentials, ephemeral workers |
| Container có cloud credentials RO nhưng vẫn truy cập cloud | Quyền trong token không phụ thuộc RO mount | Gỡ credentials, giảm scope, rotate, audit |
| Docker Desktop khác Linux native | Filesystem sharing/daemon VM khác | Kiểm tra Docker context, mount source, quyền thực tế |
| **docker compose config** không báo nguy cơ socket | Schema valid không phải security policy | Thực hiện manual review/policy scan và threat model |
| Một service profile hiếm gặp có mount nguy hiểm | Reviewer chỉ nhìn service mặc định | Review tất cả service/profile/override |
| Mount secrets bị lộ trong logs | App/debug tool in file/env/error | Ngừng logging secrets, rotate, kiểm soát retention |
| Workload được cấp privileged và full socket | Nhiều đường vượt isolation | Loại quyền dư thừa, tách môi trường, security review nghiêm ngặt |
| Bị lộ credentials nhưng không biết quyền đã bị dùng | Thiếu audit/rotation | Thu hồi token, tra logs, đổi quyền, đánh giá blast radius |

**Trình tự chẩn đoán an toàn:** Xác định file set → đọc cấu hình hiệu lực → liệt kê mounts, user và API endpoints → xác định tài sản nhạy cảm → đánh giá trust của image/process → xác định tác động tối đa nếu compromise → bỏ hoặc giới hạn mount → review lại trước khi chạy.

### 29. Khi phát hiện một mount nguy hiểm đã được triển khai

Không nên chỉ sửa YAML rồi cho rằng rủi ro đã được giải quyết. Cần xem liệu process đã từng đọc secret hay dùng quyền daemon chưa:

1. **Xác định service/container và thời gian tồn tại**, môi trường (dev, CI, staging, production).
2. **Đánh giá mức tin cậy của image, source và các inputs đã xử lý**, kiểm tra dấu hiệu compromise theo chính sách.
3. **Giảm/thu hồi quyền:** sửa Compose để bỏ mount, recreate container theo thay đổi cấu hình, tắt workload nguy cơ nếu cần và được phép.
4. **Đánh giá dữ liệu có thể đã lộ:** token/key, file backup, host config, metadata Docker và thông tin ở workload khác.
5. **Rotate/revoke credentials có thể bị đọc**, không chỉ xóa file khỏi container.
6. **Rà soát Docker daemon resources**: containers, networks, volumes, images và các thay đổi bất thường trong phạm vi quyền liên quan.
7. **Xem xét integrity của host/runner và artifacts** nếu full Docker API đã có thể được dùng bởi code không tin cậy.
8. **Ghi nhận sự cố và cập nhật policy**, bổ sung review hoặc kiểm soát để lỗi tương tự không lặp lại.

Nếu là môi trường production, trình tự thao tác phải phù hợp incident response của tổ chức, tránh xóa log/bằng chứng hoặc thực hiện thao tác phá hủy không thể đảo ngược. Một **compose up -d** recreate container chỉ làm thay cấu hình runtime tương lai; nó **không tự thu hồi khóa đã lộ hoặc sửa tài nguyên bị thay đổi trước đó**.

### 30. Câu hỏi thực hành và bài tập

**Bài 1 — Phân biệt dữ liệu và quyền điều khiển.** Một container được mount một file cấu hình RO; container khác được mount Docker socket RO. Vì sao hai trường hợp không thể được xếp cùng mức rủi ro chỉ vì đều ghi **:ro**?

**Bài 2 — Không mount secrets.** Service chỉ cần **./config/public.yml** nhưng Compose bind toàn bộ **./config/** có cả token production. Hãy viết long syntax mount hẹp hơn và giải thích rủi ro được loại bỏ.

**Bài 3 — Đọc vẫn nguy hiểm.** Một thư mục cloud credentials mount read-only. Vì sao người kiểm thử vẫn phải đánh giá quyền cloud của token và egress của container?

**Bài 4 — Mock socket.** Chạy lab mock_daemon và mock_client. Giải thích vì sao **read_only: true** trên volume không ngăn client gửi **INCREMENT**, và tại sao bài thử không cần Docker socket thật.

**Bài 5 — Docker API authorization.** Một công cụ monitoring nói chỉ dùng Docker socket để đọc metadata. Hãy nêu năm câu hỏi security review cần được trả lời trước khi quyết định cấp socket.

**Bài 6 — Rootless.** So sánh daemon rootful và rootless. Vì sao rootless có thể giảm blast radius nhưng không làm việc cấp toàn bộ Docker API trở thành vô hại?

**Bài 7 — UID và mount.** Container chạy user 10001, cap_drop ALL nhưng được cấp một file secret có quyền đọc với UID đó. Nó có đọc được secret không? Quyền nào cần thay đổi để không cấp secret ngoài nhu cầu?

**Bài 8 — Profiles không phải RBAC.** Một service gắn profile admin và mount socket. Vì sao đây vẫn là vấn đề bảo mật dù **docker compose up** mặc định không tạo nó?

**Bài 9 — CI untrusted.** Một self-hosted runner dùng chung cho PR bên ngoài và production deployments, có quyền Docker daemon. Xây dựng đề xuất tách runner/daemon, giới hạn credentials và scope project.

**Bài 10 — Docker Desktop.** Vì sao không nên kết luận mọi mount trên Docker Desktop có cùng tác động như host root trên Linux native? Cần xác minh daemon ở đâu và thư mục nào được chia sẻ?

**Bài 11 — Risk matrix.** Xếp các mounts sau theo tác động: public config RO, private key RO, database directory RW, Docker socket RO. Giải thích confidentiality/integrity/control plane theo ngữ cảnh.

**Bài 12 — Response khi lộ token.** Một container từng đọc **~/.aws** qua bind mount trước khi bị phát hiện có lỗ hổng. Vì sao chỉ bỏ mount và restart chưa đủ? Nêu các bước rotate, audit và giảm quyền.

**Bài 13 — No network.** Nếu một container không có TCP network nhưng được cấp Unix socket tới một control server, nó còn khả năng tạo thay đổi ở server không? Dùng lab mock để chứng minh trong phạm vi vô hại.

**Bài 14 — Phòng tránh path typo.** Tại sao nên kiểm tra source path trước up và cân nhắc **create_host_path:false**? Điều này giúp gì và không giải quyết được gì?

**Bài 15 — Backup vs host mount.** Một app cần truy cập một file export đã được kiểm tra, nhưng được mount cả **/var/lib/docker/volumes**. Hãy đề xuất phương án đưa đúng artifact vào volume/file riêng để giảm quyền.

**Bài 16 — Proxy socket.** Vì sao Docker socket proxy có API allowlist có thể giảm rủi ro nhưng vẫn cần review request methods, quyền backend, metadata và khả năng bypass?

**Bài 17 — Security review checklist.** Đọc một Compose file có **user**, **privileged**, **cap_add**, **volumes**, **secrets**, **network_mode** và **profiles**. Hãy mô tả thứ tự xác định quyền thực tế thay vì đánh giá từng flag đơn lẻ.

**Bài 18 — Mount chéo ứng dụng.** API và database chạy cùng host Docker; API container được cấp Docker socket dù không cần điều khiển containers. Nếu API bị RCE, các workload/volumes khác có thể bị ảnh hưởng thế nào theo phạm vi daemon?

### 31. Checklist phê duyệt bảo mật Compose

- [ ] Tôi xác định được Docker daemon/context thực tế của từng môi trường.
- [ ] Tôi xem tất cả file Compose được ghép, không chỉ file base.
- [ ] Tôi kiểm tra **mọi service**, kể cả service chỉ dùng trong profile.
- [ ] Tôi phân biệt bind mount filesystem với socket IPC/control-plane.
- [ ] Tôi không cho rằng **docker.sock:ro** đồng nghĩa API chỉ đọc.
- [ ] Tôi hiểu Docker socket thường cấp quyền rất cao trong môi trường rootful.
- [ ] Tôi xét đúng khác biệt rootless/remote/Desktop, không áp dụng một kết luận máy móc.
- [ ] Tôi biết những thư mục host nào có thể chứa credentials, backups hoặc dữ liệu riêng tư.
- [ ] Tôi không mount cả **/**, **/etc**, thư mục home hoặc secret folder chỉ để tiện debug.
- [ ] Tôi dùng bind mount hẹp và **read_only** khi chức năng không cần ghi.
- [ ] Tôi nhớ rằng read-only không ngăn **đọc** hoặc **lộ** file đã được mount.
- [ ] Tôi không xem profile, Docker project name hay thiếu published port như quyền truy cập bảo mật.
- [ ] Tôi dùng non-root user, cap_drop, no-new-privileges, rootfs RO khi phù hợp.
- [ ] Tôi hiểu hardening flags không làm full-control Docker API trở nên an toàn.
- [ ] Tôi giữ secrets tách biệt khỏi config không nhạy cảm.
- [ ] Tôi đánh giá trust của image, dependencies, code PR và CI runner.
- [ ] Tôi tránh cấp Docker socket cho test containers và untrusted workloads.
- [ ] Tôi chọn giải pháp thay thế không cần socket khi có thể.
- [ ] Tôi xem xét network egress, log redaction và secret rotation.
- [ ] Tôi có kiểm soát quyền truy cập/authorization thật nếu bắt buộc dùng một API broker.
- [ ] Tôi đã chạy lab chỉ với **dữ liệu giả và mock Unix socket**, không dùng host Docker socket.
- [ ] Tôi có kế hoạch rà soát/tái đánh giá khi image, quyền daemon hoặc mount thay đổi.
- [ ] Tôi không dùng **docker compose down -v** hoặc prune để xử lý một phát hiện bảo mật tùy tiện.
- [ ] Tôi biết việc gỡ mount không tự thu hồi secret hoặc hoàn tác tác động đã xảy ra.

### 32. Tổng kết

Bài lab cho thấy hai ranh giới rất khác nhau:

- Một **mount hẹp** chỉ cho phép ứng dụng nhìn thấy dữ liệu cần thiết; một **mount thư mục quá rộng**, ngay cả RO, có thể làm lộ file mà ứng dụng không cần.
- Một **Unix socket** là một endpoint giao tiếp; **RO của filesystem mount không giới hạn các hành động được cho phép ở giao thức của server**. Với Docker socket, server là Docker daemon — một thành phần có quyền quản lý container và nhiều tài nguyên host theo phạm vi daemon.

Kết thúc project lab bằng:

~~~bash
docker compose --profile audit --profile toy down
~~~

Lệnh này không dùng Docker socket thật và mặc định không xóa named volume **mock_socket**. Việc dọn đúng project tránh vô tình ảnh hưởng tới stack có Redis/PostgreSQL volumes trên cùng host.

**Kết quả mong đợi:** Bạn có thể nhìn vào một Compose model và đánh giá **tài sản host nào đang được cấp cho container**, **ai có thể dùng quyền đó nếu workload bị compromise**, và **hậu quả nào không được giải quyết bằng :ro hoặc các hardening flags bề mặt**. Khi gặp mount Docker socket hoặc thư mục nhạy cảm, bạn biết đặt câu hỏi về control plane, dữ liệu, blast radius và phương án thay thế có quyền tối thiểu, thay vì coi chúng là những đường dẫn kỹ thuật vô hại.
