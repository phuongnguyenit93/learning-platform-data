# Giới hạn của container đối với bảo mật, dữ liệu và tính sẵn sàng

## Mục tiêu và bối cảnh

Trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, Docker được học từ kiến trúc Docker Engine, image, container, network, volume đến Dockerfile, BuildKit và Compose, cùng với tối ưu bản dựng, kiểm soát tài nguyên, bảo mật chuỗi cung ứng và xử lý sự cố vận hành. Khi đã biết cách chạy ứng dụng trong container, câu hỏi tiếp theo là: **Docker bảo đảm điều gì, và phần nào vẫn do ứng dụng, hệ điều hành, hạ tầng và quy trình vận hành chịu trách nhiệm?**

Sau bài này, người học có thể:

- Giải thích vì sao cô lập bằng namespace và cgroup không đồng nghĩa với cô lập hoàn toàn về bảo mật.
- Phân biệt vòng đời container với vòng đời dữ liệu; chọn writable layer, volume, bind mount hoặc `tmpfs` theo yêu cầu.
- Phân biệt tự khởi động lại, kiểm tra sức khỏe, khôi phục dịch vụ và tính sẵn sàng cao.
- Đọc cấu hình Docker/Compose để phát hiện các giả định thiếu an toàn về quyền hạn, tài nguyên, dữ liệu và khả năng chịu lỗi.
- Đề xuất các biện pháp bổ sung và kiểm chứng chúng bằng bằng chứng vận hành.

> **Luận điểm chính:** Container là một cơ chế đóng gói và cách ly tiến trình, không tự thay thế được mô hình bảo mật nhiều lớp, chiến lược sao lưu hay kiến trúc chịu lỗi. Một image chạy thành công trên máy phát triển mới chứng minh được bước đóng gói và khởi chạy, chưa chứng minh được hệ thống an toàn và sẵn sàng phục vụ trong production.

## 1. Ranh giới kỹ thuật của Docker container

Trên máy chủ Linux, một container là tập hợp các tiến trình sử dụng **kernel của máy chủ**. Docker Engine phối hợp nhiều cơ chế:

- **Namespaces** tách góc nhìn về PID, network, mount, IPC, hostname và, khi được cấu hình, user ID.
- **Cgroups** theo dõi, giới hạn hoặc phân phối CPU, bộ nhớ, số tiến trình và một số tài nguyên khác.
- **Filesystem layers** cho phép image có các lớp chỉ đọc và mỗi container có lớp ghi riêng.
- **Linux capabilities, seccomp, AppArmor/SELinux** (tùy hệ điều hành và cấu hình) hạn chế các thao tác có thể thực hiện.

Những lớp bảo vệ này có giá trị, nhưng chúng hoạt động trên một kernel chung. Lỗ hổng kernel, Docker daemon, runtime, hoặc một cấu hình cấp quyền quá rộng có thể làm suy yếu ranh giới giữa container với host hoặc giữa các workload.

```mermaid
flowchart TB
    A["Ứng dụng A"] --> C1["Container A<br/>namespace, giới hạn tài nguyên"]
    B["Ứng dụng B"] --> C2["Container B<br/>namespace, giới hạn tài nguyên"]
    C1 --> K["Kernel Linux dùng chung"]
    C2 --> K
    D["Docker Engine / container runtime"] --> K
    K --> H["CPU, RAM, đĩa, mạng của host"]
    V["Named volume / bind mount"] --> H
    C2 -. "Đường đọc/ghi được mount" .-> V
```

*Trường hợp minh họa: Docker Engine chạy trực tiếp trên host Linux.* Với Docker Desktop trên macOS/Windows, Linux containers thường chạy trong một máy ảo Linux; chúng dùng chung kernel của **máy ảo đó**, thay vì dùng trực tiếp kernel macOS/Windows. Windows containers có cơ chế tương ứng theo nền tảng Windows.

| Khả năng | Docker container cung cấp | Điều không được suy ra |
| --- | --- | --- |
| Cách ly tiến trình | Namespace giới hạn tầm nhìn và tương tác mặc định | Không thể có leo thang đặc quyền hoặc thoát container |
| Phân bổ tài nguyên | Có thể đặt giới hạn CPU, RAM, PID | Luôn có đủ CPU, RAM, I/O hoặc độ trễ ổn định |
| Phân phối phần mềm | Image đóng gói mã, thư viện và cấu hình | Image không có lỗ hổng hay bí mật bị lộ |
| Lưu trữ | Có writable layer và cơ chế mount | Dữ liệu được sao lưu, mã hóa, nhân bản hoặc sống sót khi mất host |
| Vận hành | Có restart policy, healthcheck và Compose | Tự động chuyển dịch vụ sang host khác khi máy chết |

Ba giới hạn quan trọng cần phân tích riêng là **bảo mật**, **dữ liệu** và **tính sẵn sàng**. Chúng liên quan chặt chẽ: một container bị xâm nhập có thể phá dữ liệu; một host đầy đĩa có thể làm cả ứng dụng lẫn database ngừng phục vụ.

## 2. Giới hạn về bảo mật

### 2.1. Chia sẻ kernel và quyền điều khiển Docker Engine

Khi container chạy bằng tài khoản `root` bên trong, tài khoản đó không mặc nhiên có toàn bộ quyền `root` trên host; Docker áp dụng namespaces, capabilities và các cơ chế bảo vệ khác. Tuy nhiên, nếu workload được cấp đặc quyền cao, gắn các thư mục nhạy cảm của host hoặc gặp lỗ hổng ở lớp cách ly, phạm vi thiệt hại có thể rất lớn.

Điểm dễ bị bỏ qua là **quyền điều khiển Docker daemon**. Trên cài đặt rootful thông thường, daemon chạy với đặc quyền cao. Một tiến trình được phép dùng Docker socket (`/var/run/docker.sock`) hoặc Docker API không được bảo vệ có thể yêu cầu daemon tạo container với các mount và quyền mạnh. Vì vậy, mount socket vào ứng dụng, job CI hoặc dashboard đồng nghĩa với việc trao một năng lực kiểm soát host rất nhạy cảm.

Ví dụ cấu hình có rủi ro:

```yaml
services:
  helper:
    image: example/helper:1.0
    privileged: true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - /:/host
```

Cấu hình trên chỉ dùng để **nhận diện dấu hiệu nguy hiểm**, không phải mẫu triển khai. `privileged: true` nới mạnh các cơ chế cô lập; socket cho phép gọi Docker daemon; mount `/` của host mở ra vùng dữ liệu host bên trong container. Một container bị chiếm quyền trong cấu hình như vậy có thể ảnh hưởng vượt xa chính ứng dụng đó.

Các dấu hiệu cần xem xét đặc biệt nghiêm ngặt gồm `--privileged`, `--pid=host`, `--network=host`, gắn thiết bị bằng `--device`, thêm `CAP_SYS_ADMIN`, mount đường dẫn host nhạy cảm và cấp quyền vào Docker socket. Không phải tất cả đều luôn sai, nhưng mỗi ngoại lệ phải có mục đích, chủ sở hữu và phạm vi quyền rõ ràng.

### 2.2. Chạy non-root là một lớp bảo vệ, chưa phải toàn bộ giải pháp

Chạy ứng dụng bằng UID không đặc quyền giảm rủi ro do sai sót hoặc bị khai thác trong tiến trình ứng dụng:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --system --uid 10001 --create-home appuser \
    && chown -R 10001:10001 /app
USER 10001:10001
CMD ["python", "main.py"]
```

Ví dụ dùng ứng dụng Python giả định có `requirements.txt` và `main.py`; khi đưa vào thực tế cần khóa phiên bản dependency, chọn base image được duy trì và đánh giá đường dẫn ứng dụng phải ghi. `USER` trong Dockerfile hạn chế quyền tiến trình ứng dụng, **không làm daemon rootful trở thành rootless**.

Các lớp giảm thiểu bổ sung thường gồm:

1. **Giảm đặc quyền:** dùng `USER`/`user`, `cap_drop`, `no-new-privileges`, chỉ bổ sung capability thực sự cần; tránh `privileged`.
2. **Hạn chế hệ thống tệp:** `read_only: true` cho root filesystem khi ứng dụng cho phép; cấp riêng `tmpfs` hoặc volume cho vị trí phải ghi; mount dữ liệu chỉ đọc nếu chỉ cần đọc.
3. **Giữ chính sách kernel:** sử dụng seccomp mặc định và AppArmor/SELinux khi được nền tảng hỗ trợ; chỉ nới policy theo nhu cầu đã kiểm chứng.
4. **Giảm quyền daemon:** bảo vệ Docker socket và nhóm có thể thao tác Docker; cân nhắc Rootless mode hoặc `userns-remap` tùy yêu cầu. Rootless mode chạy cả daemon lẫn container không cần quyền root trên host theo mô hình user namespace, nhưng vẫn cần cập nhật kernel và kiểm tra các giới hạn tương thích.
5. **Cô lập ở cấp hạ tầng:** tách workload có mức tin cậy khác nhau; cân nhắc máy ảo/microVM hoặc host riêng khi mô hình đe dọa đòi hỏi ranh giới kernel độc lập.

Không có một cờ Docker duy nhất thay thế được cập nhật bản vá, kiểm soát truy cập host và giám sát hành vi.

### 2.3. Mạng container không thay thế cơ chế bảo vệ ứng dụng

Mạng bridge do Docker quản lý giúp định tuyến và đặt tên dịch vụ. Các container cùng một mạng có thể liên lạc theo cấu hình mạng của chúng; điều đó không có nghĩa là các yêu cầu HTTP, database hay RPC đã được xác thực. Docker không tự bổ sung TLS, phân quyền người dùng, kiểm tra đầu vào hoặc chính sách cho từng API.

Các điểm cần chú ý:

- `ports: ["8080:8080"]` thường công bố cổng trên các địa chỉ host có thể truy cập được theo cấu hình; nếu chỉ cần truy cập từ host, có thể ràng buộc `127.0.0.1:8080:8080`.
- Không publish cổng database nếu chỉ các service cùng mạng Compose cần kết nối tới nó.
- Tách mạng theo nhu cầu giao tiếp; không cho ứng dụng tùy ý truy cập dịch vụ nội bộ khác.
- `network_mode: host` làm container dùng network namespace của host trên môi trường hỗ trợ, giảm khả năng cô lập mạng dự kiến.
- Áp dụng TLS, xác thực, phân quyền và giới hạn lưu lượng ở những lớp phù hợp; kiểm chứng cấu hình firewall và luồng truy cập thực tế.

### 2.4. Image và chuỗi cung ứng vẫn có thể không an toàn

Image chỉ tái hiện tập hợp artifact được xây dựng. Nó không tự bảo đảm:

- Base image và thư viện bên trong không có CVE đã biết.
- Repository hoặc registry đã được kiểm soát quyền ghi.
- Tag như `latest` hay `1.0` luôn tham chiếu cùng một nội dung.
- Dockerfile và pipeline không vô tình đưa token, SSH key hoặc `.env` vào image.
- Artifact đã được build từ đúng mã nguồn và được kiểm chứng nguồn gốc.

Với Dockerfile và BuildKit, nên dùng multi-stage build để giảm thành phần runtime, `.dockerignore` để loại trừ nội dung không cần thiết, khóa dependency và dùng digest khi cần bản dựng có thể tái lập. Dùng **BuildKit secret mount** thay cho `ARG`/`ENV` để cấp thông tin bí mật tại thời điểm build:

```dockerfile
# syntax=docker/dockerfile:1
# Đoạn RUN minh họa bên trong một Dockerfile có sẵn môi trường build phù hợp.
RUN --mount=type=secret,id=repo_token,required=true \
    some-package-client --token-file /run/secrets/repo_token fetch
```

Lệnh `some-package-client` là chỗ giữ chỗ; cần thay bằng trình quản lý gói thực tế. Secret chỉ được mount cho bước build tương ứng, nhưng ứng dụng hoặc lệnh build vẫn có thể chủ động ghi secret vào đầu ra hay log; vì thế không thể coi secret mount là lớp bảo vệ tuyệt đối trước một build script độc hại. Ngoài ra, cần quét lỗ hổng, tạo và lưu SBOM, xác minh chữ ký/provenance khi áp dụng và có quy trình rebuild, phát hành bản vá.

### 2.5. Secret trong runtime cần mô hình quản lý riêng

Đưa mật khẩu vào `ENV` trong Dockerfile khiến bí mật có thể tồn tại trong metadata/image. Biến môi trường lúc chạy cũng có thể bị lộ qua các công cụ chẩn đoán, tiến trình có quyền đọc hoặc log. Docker Compose có cơ chế `secrets` cấp file cho service tại `/run/secrets/<name>`; ứng dụng phải biết cách đọc file đó. Với Compose chạy local, secret lấy từ file trên host và được mount vào container; **không nên mặc định rằng Docker Compose đã cung cấp kho bí mật mã hóa tập trung**.

Trong production, cần xác định nguồn cấp secret, quyền truy cập file, xoay vòng, thu hồi, audit và cách hạn chế lộ qua log hoặc bản backup. Không commit file mật khẩu vào Git.

## 3. Giới hạn đối với dữ liệu

### 3.1. Vòng đời tiến trình khác vòng đời dữ liệu

Image có các layer bất biến; mỗi container có một **writable layer**. Dữ liệu ghi vào writable layer thường còn khi *khởi động lại cùng container*, nhưng **mất khi container bị xóa và tạo lại**. Đây là khác biệt quan trọng giữa `docker restart` và thao tác thay thế/recreate container trong quá trình nâng cấp.

| Cách lưu | Đặc tính vòng đời | Thích hợp cho | Rủi ro cần quản lý |
| --- | --- | --- | --- |
| Writable layer | Gắn với một container cụ thể | File tạm không cần giữ khi recreate | Mất khi xóa container; khó quản lý dữ liệu dài hạn |
| Named volume | Tồn tại tách khỏi container; mặc định với local driver vẫn gắn với host | Database, uploads, dữ liệu cần giữ qua recreate | Không tự sao lưu, nhân bản hoặc tồn tại khi host/đĩa hỏng |
| Bind mount | Dùng trực tiếp đường dẫn của host | Cấu hình hoặc dữ liệu cần chia sẻ rõ ràng với host | Gắn với cấu trúc host; có thể vô tình cho sửa/xóa file host |
| `tmpfs` | Giữ trên bộ nhớ, mất khi unmount/dừng hoặc host khởi động lại | Scratch files, dữ liệu tạm cần tránh ghi đĩa | Không bền vững; tiêu thụ bộ nhớ |

Ví dụ: nếu database ghi dữ liệu vào `/var/lib/postgresql/data` trong writable layer mà không có volume, chạy `docker compose down` rồi tạo container mới có thể khiến trạng thái database ban đầu biến mất. Sử dụng volume phù hợp giúp giữ dữ liệu qua vòng đời container, song dữ liệu vẫn phụ thuộc vào hệ thống lưu trữ của host.

Lưu ý: `docker compose down` mặc định không xóa named volumes đã khai báo; tùy chọn `docker compose down -v` **có thể xóa cả volume cùng dữ liệu**. Các lệnh dọn dẹp volume (`docker volume rm`, `docker volume prune`) cũng cần được kiểm soát.

### 3.2. Volume không phải backup, replication hay cơ chế nhất quán

Một named volume có thể giữ dữ liệu khi container bị thay thế nhưng không giải quyết những sự cố sau:

- Ứng dụng ghi sai, người dùng xóa nhầm hoặc mã độc mã hóa dữ liệu.
- Filesystem hỏng, máy chủ mất đĩa, bị xóa hoặc toàn bộ host không khả dụng.
- Hai tiến trình ghi cùng file mà không có cơ chế điều phối.
- Copy thô thư mục đang được database ghi dẫn đến bản sao không nhất quán.
- Bản backup cùng nằm trên host bị hỏng; chưa từng kiểm tra khả năng khôi phục.

Với dữ liệu quan trọng, phải xác định **RPO** (mức mất dữ liệu tối đa có thể chấp nhận) và **RTO** (thời gian khôi phục tối đa), sau đó chọn biện pháp tương ứng:

1. Đặt state trong volume hoặc dịch vụ lưu trữ phù hợp; xác định rõ chủ sở hữu và thời gian lưu giữ.
2. Dùng backup có ý thức về ứng dụng: ví dụ `pg_dump`/base backup cùng WAL cho PostgreSQL, snapshot phối hợp đúng cách, hoặc công cụ database chuyên dụng.
3. Lưu bản sao ngoài host, bảo vệ quyền truy cập, mã hóa khi cần và theo dõi sự thành công của backup.
4. Định kỳ **thử restore** vào môi trường độc lập và đo thời gian thực tế; backup chưa restore thử chỉ là giả định.
5. Khi cần giảm thời gian gián đoạn hoặc mất dữ liệu, thiết kế replication/failover ở tầng database hoặc dịch vụ lưu trữ; replication không thay thế backup vì lỗi logic có thể lan sang replica.

### 3.3. Mount và quyền ghi có thể gây mất dữ liệu hoặc lộ dữ liệu

Bind mount mặc định có thể ghi nếu không hạn chế. Ví dụ, `./config:/etc/app` trao cho tiến trình khả năng sửa nội dung host tương ứng (phụ thuộc quyền OS). Với file cấu hình chỉ cần đọc, dùng `./config:/etc/app:ro`; với dữ liệu nhạy cảm, cân nhắc chỉ mount đúng file/thư mục tối thiểu.

Khi mount một volume lên vị trí đã có dữ liệu trong image, nội dung có sẵn tại đường dẫn đó có thể bị che khuất trong lúc mount. Đây thường là nguyên nhân của lỗi “file bị mất” sau khi thêm volume. Cần phân biệt **dữ liệu bị che bởi mount** với dữ liệu thực sự đã bị xóa.

Ngoài phân quyền đọc/ghi, Docker không tự thực hiện mã hóa dữ liệu tại chỗ, quản lý khóa, chính sách retention hay xóa an toàn. Các yêu cầu này thuộc về filesystem, disk encryption, ứng dụng, kho lưu trữ hoặc nền tảng hạ tầng.

## 4. Giới hạn về hiệu năng và tính sẵn sàng

### 4.1. Giới hạn tài nguyên giúp giảm phạm vi ảnh hưởng, không bảo đảm SLA

Nếu không cấu hình, container có thể cạnh tranh tài nguyên với host và các container khác. Giới hạn bộ nhớ giúp ngăn một workload lấy hết RAM, nhưng khi chạm giới hạn, tiến trình có thể bị OOM-kill. Giới hạn CPU có thể dẫn tới throttling và tăng độ trễ. Số lượng PID, số file mở, kết nối mạng, tốc độ I/O và log cũng có thể trở thành nút thắt.

| Triệu chứng | Nguyên nhân có thể liên quan container | Cần kiểm tra |
| --- | --- | --- |
| Container bị thoát đột ngột | OOM-kill, lỗi ứng dụng, tín hiệu dừng | Exit code, `OOMKilled`, mức RAM |
| Độ trễ tăng dù container còn `running` | CPU throttling, I/O chậm, phụ thuộc phía sau | `docker stats`, metric ứng dụng, đĩa/host |
| Không ghi thêm dữ liệu được | Đĩa host đầy, inode hết, volume lỗi, quyền sai | Host disk/inode, volume, log |
| Không tạo tiến trình/kết nối | Hết PID, FD hoặc giới hạn từ kernel/ứng dụng | `pids_limit`, ulimit, metric host |
| Một service gây ảnh hưởng service khác | Dùng chung kernel, đĩa, mạng hoặc dịch vụ phụ thuộc | Giới hạn tài nguyên và kết nối chia sẻ |

Các giới hạn là một phần của capacity planning. Cần tải thử, đo mức sử dụng thực tế, chừa tài nguyên cho host/daemon, đặt cảnh báo trước ngưỡng cạn kiệt và có chính sách giới hạn dung lượng log. Một cấu hình `mem_limit: 512m` không chứng minh rằng ứng dụng đủ bộ nhớ để xử lý tải đỉnh.

### 4.2. `running`, `healthy` và `available` là ba trạng thái khác nhau

- **Running:** tiến trình chính trong container vẫn tồn tại. Điều này không chứng minh rằng ứng dụng phản hồi đúng.
- **Healthy:** lệnh `HEALTHCHECK` trả về thành công theo quy tắc đã cấu hình. Chất lượng kết luận phụ thuộc nội dung phép kiểm tra; kiểm tra process đơn giản có thể bỏ sót database hoặc các dependency.
- **Available:** người dùng thực sự có thể thực hiện nghiệp vụ với độ trễ và tỉ lệ lỗi chấp nhận được, thông qua mạng và các dịch vụ phụ thuộc.

Docker Compose có thể dùng `depends_on` với `condition: service_healthy` để chờ một dependency *đủ điều kiện khởi động* trước khi tạo service phụ thuộc. Cơ chế đó không xử lý toàn bộ tình huống dependency mất kết nối về sau; ứng dụng vẫn phải có retry, timeout, backoff và tái kết nối hợp lý.

**Điểm dễ nhầm:** Healthcheck đánh dấu container là `unhealthy`; Docker Engine không tự khởi động lại container *chỉ vì* healthcheck bị lỗi. Các chính sách `restart: always`, `unless-stopped`, `on-failure` chủ yếu áp dụng khi tiến trình/container dừng theo điều kiện tương ứng. Muốn khôi phục theo tình trạng sức khỏe cần cơ chế giám sát/điều phối thích hợp.

### 4.3. Restart policy không phải high availability

`restart: unless-stopped` hữu ích khi tiến trình crash hoặc daemon được khởi động lại theo điều kiện chính sách. Tuy nhiên, chính sách này không thể tự xử lý:

- Host vật lý/VM bị mất nguồn, mất kết nối hoặc mất đĩa.
- Toàn bộ Docker daemon không phục hồi được trên host đó.
- Database, queue hoặc dịch vụ ngoài container bị ngừng.
- Phiên bản mới có lỗi và tiếp tục khởi động rồi crash.
- Lưu lượng vượt công suất của một instance.

`docker compose up --scale api=3` cũng không mặc nhiên tạo HA: các replica thường vẫn nằm trên một host khi dùng Compose cục bộ; cần thiết kế cân bằng tải, lưu trạng thái dùng chung và tránh xung đột tài nguyên. Muốn chịu lỗi host, thường cần **nhiều host**, cơ chế scheduling/failover, cân bằng tải, health-aware routing, dữ liệu bền vững và kế hoạch khôi phục. Docker Swarm, Kubernetes hoặc một nền tảng điều phối khác có thể cung cấp một phần cơ chế tự động, nhưng vẫn phải cấu hình đúng và kiểm chứng tình huống lỗi thực tế.

### 4.4. Mối quan hệ giữa an toàn dữ liệu và tính sẵn sàng

Giả sử ứng dụng có hai container `api` và `db`, database được gắn volume local:

1. `api` crash: restart policy có thể khởi chạy lại; nếu còn kết nối database, phục hồi có thể nhanh.
2. `db` bị lỗi tiến trình: policy có thể khởi động lại; dữ liệu trong volume vẫn còn nếu storage an toàn, nhưng cần kiểm tra tính nhất quán.
3. Host mất đĩa: cả hai container và volume local đều có thể không sử dụng được; restart không giúp.
4. Người quản trị xóa nhầm bảng: database và replica có thể vẫn `healthy` nhưng dữ liệu sai; cần backup hoặc cơ chế phục hồi thích hợp.

Vì vậy cần xây dựng cả **khả năng phục hồi tiến trình**, **khả năng chịu lỗi hạ tầng** và **khả năng khôi phục dữ liệu**. Chúng giải quyết những sự cố khác nhau.

## 5. Ví dụ cấu hình Docker Compose có kiểm soát giới hạn

Ví dụ dưới đây mô phỏng API không lưu trạng thái và PostgreSQL lưu trạng thái. Đây là **mẫu để phân tích**, cần thay `example/api:1.0.0` bằng image của ứng dụng thật và bảo đảm image có `/app/healthcheck`, chạy bằng UID 10001, lắng nghe cổng 8080 và biết đọc biến `DB_PASSWORD_FILE` để lấy mật khẩu từ file. Tại production, xác minh nguồn image và ưu tiên pin bằng digest đã kiểm tra.

```yaml
# compose.yaml
services:
  api:
    image: example/api:1.0.0
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      DB_HOST: db
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    mem_limit: 512m
    cpus: "1.0"
    pids_limit: 128
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 15s
    depends_on:
      db:
        condition: service_healthy
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
    networks:
      - appnet

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 30s
    networks:
      - appnet

networks:
  appnet: {}

volumes:
  pgdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Trong mẫu này, file `./secrets/db_password.txt` phải được tạo trước bằng giá trị bí mật phù hợp, giới hạn quyền đọc trên host và đưa vào `.gitignore`. Secret của Compose cục bộ được gắn dưới dạng file; đây không phải hệ thống xoay vòng secret tập trung. Không đưa mật khẩu thật vào file cấu hình mẫu, commit hoặc log.

Đọc mẫu theo từng giả định:

| Thiết lập | Điều đạt được | Giới hạn còn lại |
| --- | --- | --- |
| `user`, `cap_drop`, `no-new-privileges` | Thu hẹp quyền của tiến trình API | Không loại bỏ lỗ hổng ứng dụng, kernel hoặc host |
| `read_only`, `tmpfs` | Hạn chế ghi root filesystem, cấp vùng ghi tạm | Volume/secret và các mount khác có vòng đời, quyền riêng |
| `ports` gắn `127.0.0.1` | Chỉ công bố cổng API trên loopback của host trong trường hợp điển hình | Muốn phục vụ Internet cần reverse proxy và cấu hình TLS/firewall |
| Không khai báo `ports` cho `db` | Database không được publish qua cổng host bằng Compose | Các service cùng mạng vẫn phải xác thực và phân quyền |
| `mem_limit`, `cpus`, `pids_limit` | Giới hạn tài nguyên một phần cho API | Không bảo đảm độ trễ; chưa giới hạn mọi tài nguyên/đĩa |
| `pgdata` | Giữ dữ liệu database qua việc recreate container | Dữ liệu vẫn nằm trên storage host, cần backup/replication |
| `healthcheck`, `depends_on` | Khởi động API sau khi database báo sẵn sàng | Không bảo đảm DB luôn sẵn sàng sau khi API đã chạy |
| `restart: unless-stopped` | Hỗ trợ khởi động lại container khi dừng | Không tự chuyển workload qua host khác |
| Giới hạn log | Tránh log API tăng vô hạn trong cấu hình driver này | Cần theo dõi log DB, mức dùng đĩa host và thu thập log tập trung |

Để quan sát ở môi trường thử nghiệm, có thể dùng:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=100 api
docker stats --no-stream
docker volume ls
docker volume inspect <ten-volume-thuc-te>
```

Lệnh `docker compose config` kiểm tra cách Compose hợp nhất và diễn giải file cấu hình, **không xác minh** image tồn tại, endpoint healthcheck thực thi thành công hay backup có thể khôi phục. Chỉ chạy `docker compose up -d` sau khi đã thay image minh họa bằng image thật và chuẩn bị secret.

Khi database thực sự có dữ liệu, có thể thực hiện một bản sao logic PostgreSQL để đưa ra ngoài container:

```bash
# Thực hiện trong môi trường có quyền truy cập DB phù hợp.
docker compose exec -T db pg_dump -U app -d appdb > appdb.sql
```

File `appdb.sql` nằm trên máy chạy lệnh shell, **không tự trở thành bản backup an toàn**: cần bảo vệ, di chuyển tới nơi lưu độc lập, đặt lịch, theo dõi lỗi và thử restore. Hệ thống có yêu cầu RPO thấp có thể cần backup dạng khác kết hợp lưu WAL/point-in-time recovery.

## 6. Cách kiểm chứng một hệ thống container trong thực tế

Một kiến trúc chỉ nên được coi là đáp ứng yêu cầu sau khi có quan sát và thử nghiệm. Có thể kiểm tra theo ba nhóm bằng chứng.

### 6.1. Bảo mật

- Kiểm tra image có nguồn gốc tin cậy, digest được kiểm soát, dependency được quét và có đường cập nhật khi xuất hiện CVE.
- Xem cấu hình `USER`, mounts, Linux capabilities, network exposure, seccomp/AppArmor/SELinux, Docker socket và quyền vận hành daemon.
- Kiểm tra bí mật có xuất hiện trong Dockerfile, image layers, log, shell history hoặc repository hay không.
- Từ đúng tài khoản và service, thử truy cập một tài nguyên *không được phép*: host path, network service khác hoặc file secret không được cấp.
- Bảo đảm thao tác hardening không làm hỏng các chức năng hợp lệ; nếu một ứng dụng cần ngoại lệ, ghi lại lý do và giới hạn ngoại lệ.

### 6.2. Dữ liệu

- Tạo dữ liệu thử, recreate đúng container ứng dụng/database và kiểm tra trạng thái dữ liệu sau khi lên lại.
- Kiểm tra container nào có quyền ghi volume, chủ sở hữu UID/GID, dung lượng, loại filesystem và quyền sao lưu.
- Thử khôi phục một backup vào môi trường độc lập; kiểm tra cả nội dung, tính nhất quán và thời gian restore.
- Kiểm tra kịch bản host/đĩa không khả dụng: dữ liệu nằm ở đâu, bản backup gần nhất ở đâu, và ai quyết định kích hoạt khôi phục.

### 6.3. Tính sẵn sàng và xử lý sự cố

- Giả lập tiến trình API dừng bất thường trong môi trường thử nghiệm; đo thời gian phát hiện và thời gian khôi phục theo restart policy.
- Làm database không sẵn sàng có kiểm soát; quan sát retry, timeout và hành vi API khi dependency quay lại.
- Tạo tải đại diện cho mức hoạt động thực tế, quan sát memory, CPU throttling, connection pool, disk I/O và log growth.
- Mô phỏng mất một host **chỉ trên môi trường kiểm thử** nếu yêu cầu HA; xác nhận cơ chế chuyển hướng và nơi dữ liệu được khôi phục.
- Đo thời gian khôi phục dịch vụ và dữ liệu theo RTO/RPO đã xác định, thay vì đánh giá dựa trên trạng thái `running`.

Một số lệnh Docker giúp truy vết hiện tượng:

```bash
docker compose ps
docker compose logs --since=15m api db
docker stats --no-stream
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' <container-id>
docker inspect --format '{{json .State.Health}}' <container-id>
docker events --since 15m
```

Trường `.State.Health` chỉ tồn tại khi có healthcheck, và việc thiếu trường này không tự đồng nghĩa ứng dụng lỗi. Nếu thấy `OOMKilled=true`, tiếp tục đối chiếu mức dùng RAM, tải ứng dụng, cgroup và thông tin kernel/host. Nếu dữ liệu có vẻ biến mất sau deployment, ưu tiên kiểm tra **container có bị recreate không, mount đích có đổi không, volume có bị thay tên không** trước khi kết luận dữ liệu bị xóa.

## 7. Tình huống tổng hợp: API bán hàng và database trên một host

Một nhóm đóng gói API bán hàng bằng Dockerfile, triển khai API và PostgreSQL với Compose trên cùng một VM. API chạy `root`, database không có volume, cả hai để `restart: always`, và nhóm kết luận hệ thống đã “an toàn và HA vì chạy trong container”.

Phân tích từng nhận định:

1. **Bảo mật:** chạy root tăng quyền của tiến trình khi có lỗ hổng ứng dụng; chưa có bằng chứng giới hạn capability, mount, image provenance, secrets hay quyền truy cập Docker daemon. Cần xem xét ranh giới tin cậy thực tế và áp dụng cấu hình ít quyền nhất.
2. **Dữ liệu:** database ghi vào writable layer. Việc thay thế container khi phát hành image có thể làm mất dữ liệu của container cũ. Cần chuyển state sang volume/storage phù hợp, thiết lập backup nhất quán và thử restore.
3. **Tính sẵn sàng:** restart policy có thể giúp sau khi tiến trình dừng, nhưng cả API lẫn PostgreSQL vẫn ngừng hoạt động nếu VM chết. Cần xác định SLA, RPO, RTO rồi cân nhắc nhiều host, replica, lưu trữ bền vững và cân bằng tải theo yêu cầu.
4. **Vận hành:** chưa có metric, cảnh báo, kiểm tra lỗi phụ thuộc, log rotation hoặc thử tải. Cần đo mức sử dụng tài nguyên và diễn tập các tình huống lỗi.

Sau khi thêm volume và hardening, hệ thống có thể tốt hơn đáng kể trên một host, nhưng **vẫn chưa có bằng chứng chịu lỗi host**. Quyết định đầu tư lên mô hình đa host phụ thuộc vào chi phí ngừng dịch vụ cho phép, mức độ quan trọng của dữ liệu và năng lực vận hành, không phụ thuộc chỉ vào việc ứng dụng đã được container hóa.

## 8. Nguyên tắc chọn kiến trúc

| Yêu cầu thực tế | Docker giải quyết được phần nào? | Cần bổ sung gì? |
| --- | --- | --- |
| Triển khai ứng dụng nhất quán | Dockerfile, image, Compose và registry | CI/CD, kiểm tra artifact, rollback |
| Hạn chế tác động khi một service bị xâm nhập | Namespace, non-root, capability, seccomp, network separation | Kernel/host hardening, quản lý secret, phân quyền, giám sát |
| Giữ dữ liệu khi thay container | Volume hoặc bind mount | Backup, restore test, kiểm soát schema migration |
| Chịu lỗi tiến trình | Restart policy, healthcheck và xử lý lỗi trong ứng dụng | Alerting, retry/backoff, timeout, quan sát |
| Chịu lỗi máy chủ | Không tự động chỉ bằng Docker Engine/Compose một host | Nhiều host, failover, cân bằng tải, lưu trữ/DB phù hợp |
| Duy trì đáp ứng khi tải tăng | CPU/memory/PID limits giúp kiểm soát một phần | Capacity planning, autoscaling phù hợp, load test, SLO |
| Chứng minh tuân thủ và nguồn gốc artifact | Có thể tích hợp SBOM, scan, signing, provenance | Chính sách phát hành, audit, bằng chứng kiểm soát và xử lý phát hiện |

Khi lựa chọn, hãy bắt đầu từ **loại sự cố phải chịu được**: lỗi process, lỗi một container, lỗi database, lỗi ổ đĩa, lỗi host hay lỗi cả vùng hạ tầng. Mỗi yêu cầu dẫn tới một thiết kế khác nhau. Docker hỗ trợ triển khai thiết kế đó, nhưng không tự tạo ra những bảo đảm nằm ngoài phạm vi cơ chế của nó.

## Tài liệu tham khảo

- [Docker Engine security](https://docs.docker.com/engine/security/) — namespaces, daemon attack surface và các lớp bảo vệ.
- [Rootless mode](https://docs.docker.com/engine/security/rootless/) — cách chạy daemon/container không có quyền root trên host.
- [Docker storage](https://docs.docker.com/engine/storage/) và [Volumes](https://docs.docker.com/engine/storage/volumes/) — writable layer, mount và vòng đời dữ liệu.
- [Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/) — giới hạn CPU, memory và OOM.
- [Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/) — `depends_on` cùng `service_healthy`.
- [Restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/) — ngữ nghĩa của các chính sách tự khởi động lại.
- [Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/) và [Build secrets](https://docs.docker.com/build/building/secrets/) — bảo vệ secret lúc chạy và lúc build.
