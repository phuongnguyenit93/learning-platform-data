# Hiểu vòng đời external volume và trách nhiệm dọn dẹp của người quản trị

## Mục tiêu học tập

Trong Docker Compose, khai báo `volumes` giúp container lưu dữ liệu ra ngoài lớp filesystem có thể mất khi container bị thay thế. Nhưng **không phải mọi volume trong `compose.yaml` đều do Compose tạo và xóa**.

Khi cấu hình một volume là `external: true`, bạn tuyên bố rằng volume đã được một hệ thống hoặc người quản trị tạo và quản lý **bên ngoài vòng đời project Compose hiện tại**. Compose chỉ tìm và gắn volume đó vào container. Đây là lựa chọn hữu ích cho database cần giữ dữ liệu qua nhiều lần triển khai, bộ dữ liệu dùng chung có kiểm soát hoặc nguồn lưu trữ do nền tảng cấp phát trước. Đồng thời, nó tạo ra một ranh giới trách nhiệm rất quan trọng: **dừng hoặc xóa stack không có nghĩa người quản trị đã sao lưu, hủy hay dọn dẹp volume**.

Bài thuộc chương **Volume và dữ liệu** trong module Docker Compose. Sau bài này, bạn có thể:

- Phân biệt **named volume do Compose quản lý**, **external named volume**, **anonymous volume** và **bind mount** theo quyền tạo/xóa và vòng đời dữ liệu.
- Khai báo `external: true` cùng `name`, hiểu vì sao phải tạo volume trước khi chạy `docker compose up`.
- Dự đoán tác động của `up`, `stop`, `down` và `down -v` lên volume external.
- Chứng minh dữ liệu vẫn tồn tại sau khi xóa container và network bằng một lab tự chứa.
- Kiểm tra volume thật với `docker volume ls`, `docker volume inspect` và container còn tham chiếu đến volume.
- Đề xuất quy trình bàn giao quyền sở hữu, sao lưu, kiểm chứng khôi phục, phân quyền, giám sát và xóa volume an toàn.
- Nhận diện rủi ro của `docker volume rm`, `docker volume prune`, `docker system prune`, tên volume dùng chung và cấu hình Docker context sai.

> Bối cảnh áp dụng: stack phát triển hoặc kiểm thử tích hợp có nhiều container, service, network, environment, healthcheck, secret và dữ liệu bền vững. Ví dụ hướng đến Docker Compose v2 trên Docker Engine hỗ trợ named volumes; chi tiết driver, plugin lưu trữ hoặc môi trường CI có thể khác, cần kiểm tra ở hạ tầng thực tế.

## 1. Volume và vấn đề sở hữu dữ liệu

Một container có filesystem có thể ghi, nhưng lớp ghi gắn với vòng đời của **container instance**. Khi container bị xóa, dữ liệu chỉ nằm trong lớp ghi đó có thể mất. Với database, điều này là không chấp nhận được: việc tạo lại image, thay đổi environment hay chạy `docker compose up -d` không được làm mất bản ghi.

Named volume giải quyết nhu cầu lưu dữ liệu độc lập với container:

~~~mermaid
flowchart LR
    A["Compose project<br/>service db"] -->|"mount"| B["Container db<br/>/var/lib/mysql"]
    B -->|"lưu dữ liệu"| V["Docker volume<br/>dữ liệu bền vững"]
    C["Container db mới<br/>sau recreate"] -->|"mount lại"| V
    D["docker compose down<br/>xóa container/network"] -.->|"không tự xóa data"| V
~~~

Tuy nhiên, **dữ liệu tồn tại lâu hơn container** chưa nói ai chịu trách nhiệm xóa. Có hai kiểu named volume thường gặp:

~~~yaml
# Compose-managed named volume
volumes:
  db_data:
~~~

~~~yaml
# External named volume
volumes:
  db_data:
    external: true
    name: organization_dev_db_data
~~~

Cùng là named volume, nhưng cách Compose quản lý khác nhau. Ở trường hợp đầu, Compose có thể tạo volume nếu chưa có; ở trường hợp sau, Compose **đòi volume đã tồn tại** và không tự tạo volume mới khi `up`.

### Bốn loại lưu trữ cần phân biệt

| Kiểu lưu trữ | Khai báo điển hình | Ai tạo/cấp phát? | Tác động quan trọng |
|---|---|---|---|
| Named volume do Compose quản lý | Top-level `volumes: {db_data:}` và service mount `db_data:/data` | Compose/Docker khi dựng project, nếu chưa tồn tại | `down` thường giữ; `down -v` có thể xóa volume khai báo này. |
| **External named volume** | `db_data: {external: true, name: organization_dev_db_data}` | Quản trị viên, script hạ tầng hoặc hệ thống khác tạo trước | Compose chỉ gắn volume; `down -v` không xóa volume external đó. |
| Anonymous volume | Service mount đường dẫn đích mà không đặt tên nguồn, hoặc image định nghĩa `VOLUME` | Docker cấp phát cho container | Dễ phát sinh volume không có tên dễ nhớ; `down -v` có thể xóa anonymous volumes gắn vào các container được xử lý. |
| Bind mount | `./data:/data` hoặc một đường dẫn host | Phụ thuộc filesystem host/path đã có, quyền và cách tạo path | Compose không sở hữu vòng đời thư mục host như Docker volume; dọn file phải do người quản trị quyết định. |

**Lưu ý:** `external: true` không phải là một kiểu driver lưu trữ mới và cũng không tự kích hoạt snapshot, mã hóa, backup hay chính sách chống xóa. Đó là **tuyên bố vòng đời ở mức Compose**.

## 2. Điều gì thay đổi khi khai báo `external: true`?

Xem mẫu:

~~~yaml
services:
  db:
    image: mariadb:11.4
    volumes:
      - db_data:/var/lib/mysql

volumes:
  db_data:
    external: true
    name: organization_dev_db_data
~~~

Có hai tên khác nhau:

- `db_data` là **khóa logic** để service trong file Compose tham chiếu đến volume.
- `organization_dev_db_data` là **tên thật của Docker volume** mà Compose phải tìm trong Docker Engine đang kết nối.

Khi chạy `docker compose up -d`, Compose sẽ tìm volume có tên thật `organization_dev_db_data`. Nếu volume chưa tồn tại, quá trình tạo service thất bại ở bước tìm/mount volume, thay vì tự tạo một volume có nội dung rỗng dưới tên khác.

### Vì sao `name` quan trọng?

Compose thường thêm tiền tố project vào tên tài nguyên mà nó tự quản lý, ví dụ volume `myproject_db_data`. Nhưng với:

~~~yaml
volumes:
  db_data:
    external: true
    name: organization_dev_db_data
~~~

Compose dùng tên thật `organization_dev_db_data` **nguyên vẹn**, không tự thêm tiền tố project. Điều này cho phép một project khác tham chiếu cùng volume nếu người quản trị chủ động cấu hình như vậy.

Có thể nội suy tên từ nguồn biến Compose:

~~~yaml
volumes:
  db_data:
    external: true
    name: "${EXTERNAL_DB_VOLUME:?Set EXTERNAL_DB_VOLUME}"
~~~

Cú pháp `:?` yêu cầu biến phải được đặt và không rỗng. Cách này hữu ích khi CI/dev/prod sử dụng các volume khác nhau, nhưng phải quản lý nguồn biến thật cẩn thận: **chọn sai tên có thể khiến ứng dụng mount nhầm dữ liệu của môi trường khác**.

### `name` đơn thuần không biến volume thành external

Hai khai báo không tương đương:

~~~yaml
# Có tên volume cố định nhưng Compose vẫn quản lý vòng đời
volumes:
  db_data:
    name: organization_dev_db_data
~~~

~~~yaml
# Volume có tên cố định VÀ nằm ngoài vòng đời quản lý của Compose
volumes:
  db_data:
    name: organization_dev_db_data
    external: true
~~~

Ở bản thứ nhất, Compose có thể tạo volume nếu cần và có thể xem nó là volume thuộc mô hình quản lý để xóa khi dùng `down -v`. **Không dựa vào `name` để bảo vệ dữ liệu**. Chính `external: true` mới chỉ ra rằng Compose không được tạo/xóa volume đó theo vòng đời project.

### Không trộn driver/options quản lý với `external: true`

Nếu volume đã do một hệ thống khác cấp phát, phần top-level external nên tập trung vào **tham chiếu**:

~~~yaml
volumes:
  shared_data:
    external: true
    name: organization_shared_data
~~~

Khi `external: true`, Compose Specification chỉ chấp nhận các thông tin phù hợp với tham chiếu volume external (điển hình là `name`); các trường quản lý tạo volume như `driver`, `driver_opts` hoặc `labels` không phải nơi cấu hình volume ấy. Hãy cấp phát bằng Docker CLI, plugin/driver lưu trữ hoặc công cụ hạ tầng được tổ chức cho phép **trước** khi Compose sử dụng.

## 3. Bảng vòng đời: `up`, `down`, `down -v` và lệnh Docker

Đây là bảng cần nhớ khi vận hành dữ liệu:

| Hành động | Named volume do Compose quản lý | External volume |
|---|---|---|
| `docker compose config -q` | Kiểm tra cấu hình, không tạo volume | Kiểm tra cấu hình, không tạo volume; không thay cho kiểm tra tồn tại thực tế. |
| `docker compose up -d` | Có thể tự tạo volume chưa tồn tại và mount vào container | Cần volume đã tồn tại; Compose tìm rồi mount. |
| `docker compose stop` | Dừng container, không xóa volume | Dừng container, không xóa volume. |
| `docker compose start` | Khởi động container có sẵn, dùng lại mount | Dùng lại volume external đã gắn, nếu còn hợp lệ. |
| `docker compose down` | Xóa container/network của project; **thường giữ named volume** | Xóa container/network của project; **giữ external volume**. |
| `docker compose down -v` | Xóa các named volume được khai báo trong mô hình do Compose quản lý và anonymous volumes liên quan | **Không xóa external volume** được đánh dấu đúng trong mô hình. |
| `docker volume rm NAME` | Docker CLI xóa volume nếu đủ điều kiện và không đang được sử dụng | **Vẫn có thể xóa** nếu đủ điều kiện: Compose external không phải khóa chống xóa. |
| `docker volume prune` hoặc lệnh prune tương tự | Có thể ảnh hưởng volume không sử dụng tùy lệnh/cờ/Engine | Cũng có thể ảnh hưởng **external volume đang không được container nào tham chiếu**; phải kiểm tra đúng lệnh/cờ. |

**Kết luận cần phân biệt hai tầng:** `external: true` bảo vệ volume khỏi **quy tắc dọn dẹp của chính lệnh Compose `down -v`**. Nó không cấm quản trị viên hoặc công cụ Docker khác thực hiện `docker volume rm`, prune, xóa plugin backend hay xóa dữ liệu tại hệ thống lưu trữ.

> Với phiên bản Docker mới, `docker volume prune` có thể mặc định chỉ xử lý anonymous volumes; tùy chọn `--all` có thể mở rộng tới unused named volumes. Không giả định một lệnh prune có hành vi giống nhau trên mọi phiên bản. Trước khi chạy bất cứ lệnh prune nào ở môi trường có dữ liệu quan trọng, đọc `docker volume prune --help`, xác định các đối tượng bị nhắm tới và tuân thủ chính sách giữ dữ liệu.

## 4. Lab an toàn: tự tạo volume, dùng bằng Compose, xóa stack nhưng giữ dữ liệu

Bài thực hành dùng **volume demo** do bạn chủ động tạo trước. Không dùng tên volume đang chứa database thật hoặc tài nguyên được người khác sử dụng.

### 4.1. Mục tiêu lab

1. Tạo một named volume bằng Docker CLI.
2. Cho Compose sử dụng volume đó ở service HTTP.
3. Ghi dữ liệu vào volume, đọc được bằng HTTP và một container kiểm tra chỉ đọc.
4. Chạy `docker compose down -v` rồi xác nhận volume **vẫn tồn tại**.
5. Chạy lại project và xác nhận file cũ vẫn có nội dung.
6. Chỉ sau khi kiểm tra đúng tài nguyên demo, thực hiện dọn dẹp thủ công có kiểm soát.

Cấu trúc:

~~~text
external-volume-lab/
└── compose.yaml
~~~

Không cần file database hay secret thật; bài tập tập trung vào trách nhiệm quản lý vòng đời volume. Để minh họa service, mạng và healthcheck, ta dùng Python HTTP server cùng một service `auditor` chạy một lần.

### 4.2. Tạo volume **bên ngoài Compose**

Từ shell kết nối đúng Docker Engine:

~~~bash
docker volume create \
  --label purpose=external-volume-lab \
  --label owner=devops-training \
  demo_compose_external_state
~~~

Đây là thao tác **cấp phát**. Các label giúp mô tả mục đích và chủ sở hữu để quản trị dễ hơn, nhưng không tự ngăn xóa hoặc bảo đảm dữ liệu an toàn.

Xác minh:

~~~bash
docker volume inspect demo_compose_external_state
docker volume ls
~~~

Kết quả `inspect` thường có `Name`, `Driver`, `Mountpoint`, `Labels`, `Options` và thông tin khác tùy Engine/driver. `Mountpoint` là vị trí ở **máy đang chạy Docker daemon** hoặc backend lưu trữ; trên Docker Desktop, remote daemon hay volume plugin, không nhất thiết là một thư mục host bạn có thể mở trực tiếp.

**Không xóa hoặc sửa trực tiếp nội dung ở đường dẫn `Mountpoint` bằng thao tác filesystem ngoài quy trình hỗ trợ của driver.** Làm vậy có thể làm hỏng dữ liệu, bypass phân quyền hoặc gây bất nhất với container.

### 4.3. Khai báo `compose.yaml`

~~~yaml
name: external-volume-lab

services:
  web:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    volumes:
      - type: volume
        source: shared_state
        target: /srv
    networks:
      - labnet
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  auditor:
    image: alpine:3.20
    profiles: ["tools"]
    volumes:
      - type: volume
        source: shared_state
        target: /data
        read_only: true
    command: ["sh", "-c", "test -r /data/record.txt && cat /data/record.txt"]

networks:
  labnet:

volumes:
  shared_state:
    external: true
    name: "${EXTERNAL_VOLUME_NAME:-demo_compose_external_state}"
~~~

Cần đọc đúng cấu hình:

- `shared_state` là **tên logic** trong Compose. Cả `web` và `auditor` tham chiếu chung một volume thật.
- `external: true` yêu cầu Compose **không tự tạo/xóa** volume này.
- `name` chọn volume thật `demo_compose_external_state` khi không có `EXTERNAL_VOLUME_NAME` được cung cấp.
- `web` mount volume vào `/srv`, nơi Python HTTP server đọc nội dung.
- `auditor` mount cùng volume vào `/data` với `read_only: true` để kiểm tra mà không chủ động ghi dữ liệu. Mount read-only hạn chế ghi từ container này, nhưng **không phải biện pháp mã hóa hay quyền truy cập dữ liệu**.
- `profiles: ["tools"]` làm `auditor` không cần chạy thường trực. Gọi `docker compose run --rm -T auditor` sẽ chạy riêng service được chỉ định dù thuộc profile chưa bật.
- `labnet` tạo network cho service khi cần, còn `healthcheck` kiểm tra HTTP server có trả phản hồi từ loopback trong container. Network và healthcheck không quyết định vòng đời của external volume.

### 4.4. Kiểm tra và khởi động

~~~bash
docker compose config -q
docker compose config --volumes
docker compose config
docker compose up -d web
docker compose ps -a
~~~

`config --volumes` cho biết các tên volume logic trong mô hình, **không chứng minh volume external tồn tại trong Docker Engine**. `docker volume inspect demo_compose_external_state` mới là kiểm tra tài nguyên runtime theo tên thật.

`docker compose up -d web` cần tìm và mount volume external đã cấp phát. Nếu bỏ qua bước `docker volume create` và volume chưa tồn tại, Compose báo lỗi về external volume không tìm thấy. Đây là hành vi **mong muốn để tránh tự tạo kho dữ liệu rỗng** dưới một tên được cho là do hạ tầng quản lý.

Quan sát network/healthcheck:

~~~bash
docker compose ps
docker compose logs --tail=50 web
curl -i http://127.0.0.1:8080/
~~~

Với volume còn trống, Python HTTP server thường trả trang liệt kê thư mục và HTTP `200 OK`. Đây chỉ là phép thử server sẵn sàng, chưa kiểm tra tính bền vững của file.

### 4.5. Ghi một file và xác minh từ hai service

Tạo dữ liệu demo **trong volume**, không phải ở filesystem tạm của container:

~~~bash
docker compose exec -T web sh -c \
  'printf "%s\n" "record-kept-outside-compose" > /srv/record.txt'
~~~

Đọc từ host qua HTTP:

~~~bash
curl -i http://127.0.0.1:8080/record.txt
~~~

Kỳ vọng HTTP `200` và body:

~~~text
record-kept-outside-compose
~~~

Đọc cùng file từ một container một lần:

~~~bash
docker compose run --rm -T auditor
~~~

`auditor` nhận nội dung giống nhau vì đọc cùng volume thật. `run --rm` xóa **container auditor** sau khi lệnh kết thúc, không xóa external volume mà container đã mount.

Nếu đã đặt `WEB_PORT` khác 8080, dùng cổng thực tế từ `docker compose port web 8000`. Nếu tên external volume được ghi đè qua `EXTERNAL_VOLUME_NAME`, phải xác nhận tên đó đúng **volume demo dự định**, tuyệt đối không thử ghi/xóa trên volume lạ.

### 4.6. `down -v` vẫn không xóa volume external

Đây là phép thử chính:

~~~bash
docker compose down -v
docker volume inspect demo_compose_external_state
~~~

Theo ngữ nghĩa Compose, `down -v` xóa container/network và các loại volume mà Compose được phép dọn theo cờ `-v`; **external volume không bị xóa**. Lệnh `docker volume inspect` vẫn cần thành công với tên volume đã tạo ở đầu lab.

Đọc lại bằng cách khởi động lại service:

~~~bash
docker compose up -d web
docker compose exec -T web cat /srv/record.txt
curl -i http://127.0.0.1:8080/record.txt
~~~

Kỳ vọng nội dung vẫn là:

~~~text
record-kept-outside-compose
~~~

Nếu file biến mất, hãy kiểm tra có sử dụng **cùng tên volume thật, cùng Docker context/daemon và cùng source mount** qua các lần chạy không. Đừng kết luận volume đã bị Compose xóa chỉ từ lỗi HTTP; server có thể chưa sẵn sàng hoặc mount bị trỏ tới tài nguyên khác.

### 4.7. Dọn lab có kiểm soát

Trước tiên dừng/xóa container lab để không còn gắn volume:

~~~bash
docker compose down
docker ps -a --filter volume=demo_compose_external_state
docker volume inspect demo_compose_external_state
~~~

Kiểm tra output `docker ps -a --filter volume=...`: nếu còn container khác đang dùng volume thì **không tiếp tục xóa**. Kết quả không có container trong daemon này vẫn chưa đủ xác nhận một volume plugin/remote không có ứng dụng khác hoặc snapshot/backups cần giữ; cần kiểm kê theo hệ thống đang dùng.

**Chỉ khi đây chắc chắn là volume demo không còn cần dữ liệu và đã được duyệt xóa**, quản trị viên mới chạy:

~~~bash
docker volume rm demo_compose_external_state
~~~

Lệnh trên **xóa volume và dữ liệu của volume demo**. Không đưa nó vào script mặc định của `docker compose down`, không dùng trên volume production và không chuyển thành `docker volume prune` toàn cục để tiết kiệm vài bước.

### 4.8. Phép thử thiếu volume

Khi bạn đã dọn **đúng volume demo** bằng Docker CLI, giữ file Compose rồi thử:

~~~bash
docker compose config -q
docker compose up -d web
~~~

`config -q` có thể vẫn PASS vì mô hình YAML hợp lệ, nhưng `up` thất bại do external volume không còn tồn tại. Hãy hiểu khác biệt **đọc mô hình** và **xác minh tài nguyên hạ tầng thực tế**. Tạo lại bằng `docker volume create demo_compose_external_state` nếu muốn làm lại lab; việc tạo volume cùng tên sau khi đã xóa **không khôi phục dữ liệu cũ**.

## 5. Sơ đồ vòng đời và ranh giới trách nhiệm

~~~mermaid
flowchart TD
    Provision["Người quản trị hoặc IaC<br/>cấp phát external volume"] --> Existing["Volume thật tồn tại<br/>trong Docker Engine/storage"]
    Compose["compose.yaml<br/>external: true"] --> Up["docker compose up"]
    Existing --> Up
    Up --> Running["Container mount volume<br/>đọc/ghi dữ liệu"]
    Running --> Down["docker compose down -v"]
    Down --> Retained["Volume external vẫn tồn tại<br/>không tự bị Compose xóa"]
    Retained --> Next["Project mới hoặc lần up tiếp<br/>mount lại đúng volume"]
    Retained --> Decision{"Đã được phép hủy dữ liệu?"}
    Decision -->|Chưa| Protect["Tiếp tục giữ/backup/giám sát"]
    Decision -->|Có| Verify["Xác minh backup, chủ sở hữu,<br/>consumer và retention"]
    Verify --> Delete["Admin dùng cơ chế xóa phù hợp<br/>với Docker/driver"]
~~~

Cách diễn đạt trách nhiệm hữu ích khi bàn giao:

| Hạng mục | Compose chịu trách nhiệm | Người quản trị/nền tảng chịu trách nhiệm |
|---|---|---|
| Khai báo mount của service | Chỉ định volume nào gắn vào container nào, ở đường dẫn nào. | Phê duyệt mục đích, quyền truy cập và giới hạn chia sẻ. |
| Cấp phát external volume | **Không tự tạo** khi `external: true`. | Tạo volume bằng CLI/IaC/driver, lựa chọn backend, dung lượng, mã hóa, policy. |
| Dữ liệu khi recreate container | Gắn lại volume theo mô hình hiệu lực. | Bảo đảm volume đúng tên, có sẵn, được bảo vệ và tương thích với ứng dụng. |
| Dọn container/network | Thực hiện theo `down` hoặc `down -v`. | Xác minh không còn ứng dụng phụ thuộc ngoài project. |
| Xóa external volume | `down -v` **không xóa**. | Quyết định thời điểm xóa, kiểm tra quyền phê duyệt, backup/retention, sau đó thực hiện xóa thủ công. |
| Backup/restore | Không tự tạo bản sao lưu hay xác minh restore. | Thiết kế backup, lưu ở vị trí độc lập, kiểm thử khôi phục và giám sát lỗi. |
| Audit và ownership | File Compose mô tả tên volume được sử dụng. | Quản lý nhãn, tài liệu, chủ sở hữu, ngày tạo, môi trường, dữ liệu và lịch xóa. |

**Đối tượng quản trị không phải lúc nào cũng là một cá nhân.** Trong doanh nghiệp, quyền cấp phát/xóa có thể thuộc nhóm platform, SRE, DBA hoặc hệ thống IaC. Điều quan trọng là phải có **chủ sở hữu rõ ràng**, không phải mặc định lập trình viên chạy `down` sẽ dọn mọi tài nguyên đã được mount.

## 6. Kiểm kê volume trước khi thay đổi hoặc xóa

Trong một Docker Engine, quản trị viên có thể kiểm tra:

~~~bash
docker context show
docker volume ls
docker volume inspect demo_compose_external_state
docker ps -a --filter volume=demo_compose_external_state
~~~

### 6.1. `docker context show`: xác định đúng Engine

Tên volume không phải ID toàn cầu trên mọi máy. Hai Docker daemon độc lập có thể cùng có volume tên `organization_dev_db_data` nhưng chứa dữ liệu khác nhau. Docker context hiện hành quyết định daemon nào nhận `docker volume inspect`, `docker compose up` và `docker volume rm`.

Trước thao tác xóa, hãy xác nhận:

- Bạn đang ở đúng Docker context/daemon.
- Tên volume thật đúng với cấu hình Compose hiệu lực.
- Volume thuộc đúng môi trường dev/test/prod và chủ sở hữu đã xác nhận.
- Không có project khác, host khác hoặc dịch vụ bên ngoài đang sử dụng backend lưu trữ đó.

Nếu dùng volume driver plugin/remote, `docker volume ls` trong một Engine không nhất thiết cho thấy mọi nơi dùng cùng dữ liệu ngoài Engine ấy. Đừng dùng kết quả kiểm kê cục bộ để suy ra an toàn tuyệt đối khi xóa tài nguyên dùng chung ở backend.

### 6.2. `docker volume inspect` cho biết gì?

Tùy driver, kết quả có thể chứa:

~~~json
{
  "Name": "demo_compose_external_state",
  "Driver": "local",
  "Mountpoint": "...",
  "Labels": {
    "purpose": "external-volume-lab",
    "owner": "devops-training"
  },
  "Options": null
}
~~~

Đây là **trích đoạn minh họa**, không phải output cố định. Đừng sửa thủ công `Mountpoint`. Nếu cần xử lý filesystem, dùng quy trình do Docker/volume driver và tổ chức hỗ trợ; với database đang chạy, việc can thiệp trực tiếp có thể gây hỏng dữ liệu.

### 6.3. Kiểm tra container còn giữ volume

~~~bash
docker ps -a --filter volume=demo_compose_external_state
~~~

Tùy phiên bản Docker Engine, bộ lọc `volume` giúp tìm container đang gắn volume đó. Container **đã dừng nhưng chưa bị xóa** vẫn có thể giữ tham chiếu khiến `docker volume rm` báo “volume is in use”.

Ngay cả khi lệnh trả bảng rỗng, cần kiểm tra danh sách consumer đã đăng ký trong hệ thống vận hành; một volume chưa được mount ở thời điểm kiểm tra vẫn có thể là dữ liệu backup/khôi phục hoặc tài nguyên được dự kiến sử dụng vào ngày hôm sau.

**Không nên tự động chạy `docker rm -f ...` đối với mọi container tìm được** chỉ để xóa volume: mỗi container có thể thuộc một team hoặc workload khác. Hãy xác định chủ sở hữu và lịch bảo trì.

## 7. `down -v` không phải chính sách retention

Một hiểu lầm nguy hiểm là “đã external thì không bao giờ bị xóa”. Sự thật:

1. **Compose** tôn trọng `external: true` và không xóa external volume trong `down -v`.
2. **Docker CLI** vẫn có lệnh xóa volume độc lập: `docker volume rm`.
3. **Prune** có thể xóa những volume không còn được container tham chiếu, tùy phạm vi và cờ của lệnh; `external` không được Docker Engine dùng như một lệnh cấm xóa toàn cục.
4. **Storage backend** có thể có lifecycle policy, quota, snapshot, retention hoặc thao tác xóa riêng.
5. **IaC/script quản trị** có thể phá hủy volume nếu cấu hình hoặc quyền cho phép.

Bởi vậy, external volume muốn giữ lâu cần được quản trị bằng **quy trình retention**, không chỉ bằng YAML.

### Cẩn thận với các lệnh prune

Các lệnh như:

~~~bash
docker volume prune --help
docker system prune --help
~~~

nên được **đọc kỹ trước khi chạy**. Cờ `--all` của `docker volume prune` trong những phiên bản hỗ trợ có thể bao gồm **unused named volumes**, không chỉ anonymous volumes. Những named volumes này vẫn có thể chứa dữ liệu quan trọng dù hiện không container nào gắn.

Một volume external **không được gắn bởi container nào vào lúc chạy prune** có nguy cơ bị xem là unused theo tiêu chí của Docker. Docker không mặc nhiên biết quy trình backup, lịch sử nghiệp vụ hoặc kế hoạch reuse trong Compose.

**Quy tắc vận hành:** Không đưa lệnh prune toàn cục vào bước teardown của CI/dev/test nếu chưa thiết kế đúng phạm vi và đánh giá tác động. Dọn **project test cụ thể** bằng Compose trước; tài nguyên external cần lịch dọn và quyền phê duyệt riêng.

## 8. Chia sẻ external volume giữa nhiều project: thuận tiện và rủi ro

Ví dụ project A và project B cùng có:

~~~yaml
volumes:
  shared_data:
    external: true
    name: organization_shared_data
~~~

Nếu cả hai service mount volume thật `organization_shared_data` thì hai project có thể nhìn thấy **cùng dữ liệu** theo quyền mount và driver. Điều này đôi khi hữu ích cho bộ dữ liệu đọc chung hoặc sản phẩm có quy trình chia sẻ rõ ràng.

Nhưng không phải mọi workload đều an toàn khi mount chung:

- Hai database process độc lập cùng ghi vào một thư mục dữ liệu có thể gây **hỏng dữ liệu** hoặc lock conflict; không nên coi volume share như một database replication protocol.
- Một service ghi file có thể thay đổi dữ liệu mà service khác đang đọc; cần hiểu tính nhất quán, khóa và transaction của ứng dụng.
- Một bên chạy `docker compose down` không xóa volume external, nhưng bên kia vẫn cần biết lúc nào writer dừng để xử lý kết nối hoặc consistency.
- Tên volume thật bị dùng nhầm giữa test và production có thể khiến test ghi đè dữ liệu thật, dù service và network thuộc hai project khác nhau.
- Mount read-only hạn chế quyền ghi từ consumer phù hợp, nhưng không thay cho kiểm soát truy cập dữ liệu nhạy cảm.

Với database hoặc stateful service, nên xác định **một owner ghi chính**; các bên khác truy cập qua API/giao thức của dịch vụ (SQL, HTTP, queue), thay vì chia sẻ thẳng thư mục dữ liệu nội bộ của engine database.

### External volume không phụ thuộc network

Volume và network phục vụ hai mục tiêu khác nhau:

~~~text
Network -> service giao tiếp với service khác bằng DNS/TCP/HTTP
Volume  -> container đọc/ghi dữ liệu trong filesystem được mount
~~~

Hai service không chung network vẫn có thể được cấu hình mount cùng external volume nếu cùng Docker Engine/backend và quyền cho phép. Ngược lại, hai service chung network không tự động nhìn thấy filesystem của nhau.

Điều này rất quan trọng khi thiết kế stack: dùng `networks` để phân chia luồng giao tiếp, `volumes` để quản lý dữ liệu, `secrets` cho credential, `healthcheck` để quan sát readiness. Không dùng một cơ chế để thay trách nhiệm của cơ chế khác.

## 9. Backup, restore và trách nhiệm với dữ liệu bền vững

**External volume không tự tạo backup.** Ngay cả named volume nội bộ cũng không tự được backup bởi `docker compose down` hoặc `up`.

Trước khi xóa hoặc di chuyển dữ liệu, người quản trị cần xác định:

1. **Mục tiêu phục hồi:** RPO (mức dữ liệu có thể mất) và RTO (thời gian khôi phục) được chấp nhận là bao nhiêu?
2. **Tính nhất quán:** Dữ liệu là file tĩnh, SQLite, MariaDB/PostgreSQL hay một engine có transaction và journal?
3. **Cơ chế backup:** Dùng công cụ native của ứng dụng/database, snapshot storage có quy trình quiesce hoặc bản sao file được kiểm soát?
4. **Nơi lưu backup:** Có độc lập với volume/daemon hiện tại, được mã hóa và giới hạn quyền không?
5. **Kiểm thử restore:** Bản backup có thực sự khôi phục được ứng dụng và dữ liệu không?
6. **Quy trình retention/xóa:** Có thời hạn giữ và phê duyệt từ chủ dữ liệu không?

### Minh họa sao lưu file thông thường bằng container tạm

Với **volume lab chỉ chứa file đơn giản, không có writer đang ghi**, ví dụ trên Bash/Linux/macOS:

~~~bash
mkdir -p backups
docker run --rm \
  --mount type=volume,source=demo_compose_external_state,target=/data,readonly \
  --mount type=bind,source="$(pwd)/backups",target=/backup \
  alpine:3.20 \
  tar -czf /backup/external-lab-files.tar.gz -C /data .
~~~

Lệnh chạy một container tạm để đọc volume qua đường dẫn `/data` và ghi file archive vào thư mục `backups` trên host. `readonly` bảo vệ volume khỏi thao tác ghi của container backup. Đây là **mẫu minh họa cho dữ liệu file đơn giản**, không phải quy trình backup database production.

**Các điều kiện quan trọng:**

- Với dữ liệu MariaDB/PostgreSQL đang hoạt động, copy raw files bằng `tar` khi database tiếp tục ghi **không bảo đảm snapshot nhất quán**. Ưu tiên công cụ backup logic/physical chính thức của database hoặc snapshot có phối hợp đúng cách.
- Thư mục `backups` cần được cấp quyền và lưu giữ phù hợp. Không để file backup chứa dữ liệu nhạy cảm trong Git hoặc thư mục công khai.
- Cú pháp `$(pwd)` là ví dụ Bash; trên PowerShell/Windows và Docker Desktop, cách viết đường dẫn bind mount cần điều chỉnh phù hợp.
- Một bản archive tồn tại chưa chứng minh restore thành công; hãy thực hành khôi phục trên volume thử nghiệm **khác** và kiểm tra dữ liệu.

Không xóa dữ liệu gốc chỉ dựa trên thông báo `tar` trả exit code 0. Cần đối chiếu nội dung và quy trình backup/restore của tổ chức.

### Backup không nên nằm cùng điểm lỗi với volume gốc

Lưu bản backup trong cùng Docker host, cùng ổ đĩa hoặc cùng backend không giúp chống mọi rủi ro phần cứng và xóa nhầm. Với dữ liệu quan trọng, cần bản sao ở vùng lỗi độc lập theo chính sách tổ chức, có kiểm soát truy cập và thời hạn lưu giữ.

## 10. Dùng external volume cho MariaDB trong stack thực tế

Một ví dụ phân biệt **volume external** với **runtime secrets**:

~~~yaml
name: stateful-app-lab

services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: app
      MARIADB_USER: app
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

  api:
    image: example/private-api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "3306"
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  backend:

volumes:
  db_data:
    external: true
    name: organization_app_db_data

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

Đây là **mẫu kiến trúc để phân tích**, không phải project có thể chạy nguyên văn: image `example/private-api:1.0` là placeholder và không được bảo đảm tồn tại; trước khi chạy cần tạo volume thật, cấp file secret phù hợp và dùng image API do bạn xây dựng.

Phân công trách nhiệm:

- Quản trị viên tạo `organization_app_db_data` trước khi Compose chạy.
- Compose gắn volume thật vào `/var/lib/mysql` của service `db`.
- MariaDB dùng secret file để đọc mật khẩu lúc khởi tạo; không lưu giá trị password trong `compose.yaml`.
- API gọi DB qua tên service `db` và network `backend`, không cần publish cổng 3306 ra host.
- Healthcheck của DB hỗ trợ thứ tự `depends_on`; nó không đảm bảo mọi truy vấn API đều đúng và không thay thế retry.
- Khi chạy `docker compose down -v`, Compose không xóa `organization_app_db_data` vì được khai báo external.

**Cảnh báo:** Nếu volume đã có dữ liệu MariaDB, biến môi trường khởi tạo database/user/password không tự áp dụng lại theo cách giống một volume rỗng. Đổi password file rồi mong MariaDB tự đổi password trong database cũ có thể làm kết nối thất bại. Quản trị dữ liệu và nâng cấp schema phải có quy trình riêng, không phụ thuộc vào việc tạo lại container.

Nếu cần thay đổi cấu trúc dữ liệu hoặc nâng cấp phiên bản database, hãy sao lưu, kiểm tra tương thích và thực hiện migration có giám sát. External volume giữ dữ liệu, nhưng **không bảo đảm dữ liệu phù hợp với image mới**.

## 11. Xóa volume có kiểm soát: checklist cho người quản trị

Trước khi thực hiện thao tác mang tính hủy dữ liệu, nên có một quy trình phê duyệt có thể kiểm toán:

| Bước | Câu hỏi phải trả lời | Bằng chứng/kiểm tra |
|---|---|---|
| 1. Xác minh môi trường | Có đúng Docker context, host và namespace lưu trữ không? | `docker context show`, thông tin Engine/backend. |
| 2. Xác minh tài nguyên | Volume tên gì, label nào, driver gì? | `docker volume inspect VOLUME_NAME`. |
| 3. Xác minh owner | Ai sở hữu dữ liệu và ai có quyền cho phép xóa? | Tài liệu ownership, ticket/phê duyệt. |
| 4. Xác minh consumer | Project, container, host hoặc ứng dụng nào còn dùng? | `docker ps -a --filter volume=...` và inventory backend/đội phụ trách. |
| 5. Kiểm tra retention | Đã hết thời hạn giữ dữ liệu, audit hoặc yêu cầu pháp lý chưa? | Chính sách retention và xác nhận của chủ dữ liệu. |
| 6. Sao lưu | Bản backup mới nhất có đủ và đặt ở nơi an toàn không? | Kết quả backup, kiểm tra integrity. |
| 7. Kiểm tra restore | Có thể phục hồi một mẫu dữ liệu trên môi trường khác không? | Biên bản kiểm thử restore. |
| 8. Thực hiện xóa | Đã xác nhận đúng một volume, đúng thời gian bảo trì? | Lệnh `docker volume rm NAME` hoặc cơ chế storage đã duyệt. |
| 9. Hậu kiểm | Volume đã biến mất? Consumer không còn trỏ tới tên cũ? | `docker volume inspect` dự kiến không còn đối tượng, quan sát hệ thống. |

Không nhất thiết mọi môi trường lab cá nhân phải có đầy đủ quy trình phê duyệt doanh nghiệp; nhưng **nguyên tắc xác minh tên, phạm vi sử dụng và hậu quả mất dữ liệu** luôn cần thiết.

### Lỗi đặc biệt nguy hiểm: xóa nhầm do biến môi trường

Với:

~~~yaml
volumes:
  db_data:
    external: true
    name: "${EXTERNAL_DB_VOLUME:?Set volume name}"
~~~

Chạy:

~~~bash
docker compose config
~~~

trước `up` để biết tên volume mà Compose sẽ dùng. Tuy nhiên, không chỉ nhìn nội suy trong `config` rồi chạy `docker volume rm` theo biến chưa được kiểm tra. Lệnh xóa phải dựa vào kiểm kê volume thật và owner, không phải tự động tạo một chuỗi tên từ biến môi trường của job.

Trong CI chạy song song, tránh dùng chung volume external có khả năng ghi giữa các job nếu không có thiết kế cô lập. Project name riêng bằng `-p` **không làm external volume thành tài nguyên riêng**, vì tên external được dùng nguyên vẹn và có thể trùng nhau.

## 12. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| `docker compose up` báo external volume không tồn tại | Volume chưa được tạo ở Docker Engine/context hiện tại, hoặc `name` sai. | `docker context show`, `docker volume inspect NAME`, cấp phát đúng nơi rồi chạy lại. |
| `docker compose config -q` PASS nhưng `up` FAIL | YAML hợp lệ nhưng tài nguyên external chưa có hoặc driver không mount được. | Kiểm tra volume tồn tại, driver/plugin, quyền và log Engine. |
| `down -v` xong mà volume external vẫn còn | **Đúng theo thiết kế**, không phải bug. | Kiểm tra `external: true`, trách nhiệm xóa thuộc quy trình quản trị ngoài Compose. |
| Volume bị xóa sau một đợt dọn máy dù `external: true` | Có thao tác `docker volume rm`, prune, policy backend hoặc xóa từ hệ thống khác. | Kiểm tra lịch sử automation, quyền và chính sách retention; khôi phục từ backup nếu có. |
| Container recreate nhưng dữ liệu “biến mất” | Mount nhầm tên/đích, đổi Docker context, dùng volume mới rỗng hoặc app ghi ngoài vùng mount. | So sánh `config`, `volume inspect`, `docker inspect` của container, đường dẫn ghi thực tế. |
| `docker volume rm NAME` báo đang được sử dụng | Còn container tham chiếu volume, kể cả container dừng chưa xóa. | `docker ps -a --filter volume=NAME`; xác nhận owner rồi dọn đúng container nếu được phép. |
| Chia sẻ volume làm database lỗi | Hai database engine cùng mở file dữ liệu hoặc version/schema không tương thích. | Dừng truy cập gây xung đột; phục hồi theo quy trình DB, dùng giao thức DB thay vì chia thư mục dữ liệu. |
| Không mở được `Mountpoint` ở host | Docker Desktop, remote daemon hoặc volume plugin quản lý đường dẫn ở nơi khác. | Dùng Docker API/CLI hoặc công cụ của storage driver, không tự sửa đường dẫn host. |
| Volume có dữ liệu nhưng container báo `permission denied` | UID/GID, mode, SELinux/AppArmor hoặc cấu hình driver không phù hợp. | Kiểm tra user tiến trình, quyền mount, chính sách host và tài liệu driver; tránh chmod toàn cục bừa bãi. |
| Chạy lại `up` với mật khẩu DB mới nhưng không đăng nhập được | Dữ liệu database cũ vẫn giữ tài khoản/mật khẩu đã khởi tạo; env mới không tự migration. | Thực hiện thay đổi credential theo công cụ/SQL của DB và chính sách secret. |
| CI test khác nhau dùng chung volume rồi ra kết quả bất định | External name cố định dùng chung, project name không tách volume. | Cấp volume riêng cho từng run hoặc thiết kế dữ liệu chia sẻ có kiểm soát. |
| Backup file archive có nhưng không restore được | Backup khi writer đang ghi, thiếu file hoặc chưa từng thử phục hồi. | Dùng quy trình backup nhất quán với loại dữ liệu, kiểm thử restore định kỳ. |

### Trình tự chẩn đoán khi container không mount đúng dữ liệu

~~~mermaid
flowchart TD
    A["Dữ liệu không đúng hoặc mount lỗi"] --> B["docker compose config:<br/>logical source, external, name, target"]
    B --> C["docker context show và<br/>docker volume inspect NAME"]
    C --> D{"Volume thật có tồn tại?"}
    D -->|Không| E["Đánh giá tên/context<br/>và cấp phát từ quy trình admin"]
    D -->|Có| F["docker compose ps -a<br/>và inspect mounts của container"]
    F --> G{"Đúng volume và đường dẫn?"}
    G -->|Không| H["Sửa khai báo mount<br/>tránh dùng volume khác"]
    G -->|Có| I["Kiểm tra user/quyền,<br/>logs ứng dụng và nội dung"]
    I --> J["Nếu dữ liệu hỏng:<br/>phục hồi từ backup đã kiểm thử"]
~~~

Khi điều tra, tránh chạy `docker volume rm` để “reset lỗi” trên volume có dữ liệu chưa xác định chủ sở hữu. Việc xóa không phải một bước debug vô hại.

## 13. Kiểm thử tính bền vững đúng cách

Dữ liệu bền vững nghĩa là **dữ liệu còn đúng sau những thay đổi vòng đời đã định nghĩa**, không chỉ rằng lệnh `docker compose up -d` trả về exit code 0.

### Một chuỗi kiểm thử có ý nghĩa

1. `docker compose config -q` chấp nhận mô hình.
2. Volume external tồn tại trước khi `up`.
3. Container thực sự mount đúng volume và ghi một bản ghi test.
4. Đọc lại bản ghi qua ứng dụng hoặc một container kiểm tra.
5. `docker compose down -v` xóa các tài nguyên project phù hợp mà vẫn giữ volume external.
6. `docker volume inspect` xác minh volume vẫn tồn tại.
7. `docker compose up -d` tạo lại service và đọc lại bản ghi.
8. Nếu ứng dụng là database thật, kiểm tra truy vấn SQL và tính nhất quán, không chỉ kiểm tra file có tồn tại.

### Những điều bài test không chứng minh

- Volume external luôn an toàn trước lệnh `docker volume rm` hoặc prune.
- Hệ thống đã có backup khả dụng.
- Dữ liệu có thể phục hồi sau hỏng ổ đĩa/cluster/backend.
- Database an toàn trước việc hai process cùng ghi.
- Quyền người dùng và secret được bảo vệ tốt.
- Driver storage cung cấp hiệu năng, snapshot hoặc tính nhất quán theo yêu cầu nghiệp vụ.

Tất cả các điểm này cần được xử lý ở quy trình vận hành và đánh giá rủi ro riêng.

## 14. Bài tập thực hành

### Bài A — Dự đoán hành vi của `down -v`

Với hai khai báo:

~~~yaml
# A: Compose-managed
volumes:
  data_a:
~~~

~~~yaml
# B: External
volumes:
  data_b:
    external: true
    name: organization_data_b
~~~

Hãy giải thích:

1. Nếu chưa có volume, `up` có thể tự tạo kiểu nào?
2. Sau `down` thông thường, dữ liệu trong hai volume sẽ ra sao?
3. Sau `down -v`, volume nào Compose có thể xóa, volume nào không?
4. Nếu quản trị viên chạy `docker volume rm organization_data_b` sau khi mọi container được gỡ, `external: true` có cấm xóa không?

**Tiêu chí đạt:** Phân biệt được quyền quản lý của Compose và quyền xóa của Docker CLI.

### Bài B — Chứng minh dữ liệu còn sau `down -v`

Thực hiện lab ở phần 4:

~~~bash
docker volume create demo_compose_external_state
docker compose up -d web
docker compose exec -T web sh -c 'echo saved > /srv/record.txt'
docker compose down -v
docker volume inspect demo_compose_external_state
docker compose up -d web
docker compose exec -T web cat /srv/record.txt
~~~

Đây là **phiên bản rút gọn** không có label; chỉ chạy sau khi xác nhận tên volume lab chưa được dùng bởi ứng dụng khác. **Tiêu chí đạt:** Đọc được `saved` sau khi container bị xóa/tạo lại; giải thích vì sao Compose không có quyền tự xóa external volume.

### Bài C — Điều tra lệnh `up` khi thiếu external volume

Dùng tên volume demo **chưa tồn tại** trong Compose rồi chạy:

~~~bash
docker compose config -q
docker compose up -d web
~~~

**Tiêu chí đạt:** `config -q` có thể PASS nhưng `up` FAIL ở bước kiểm tra tài nguyên external. Nêu rõ tại sao đây là cơ chế an toàn tránh tạo nhầm volume dữ liệu rỗng. Không sử dụng tên volume production để tạo lỗi.

### Bài D — So sánh `name` và `external`

Phân tích hai cấu hình:

~~~yaml
# Cấu hình 1
volumes:
  db_data:
    name: shared-db-data
~~~

~~~yaml
# Cấu hình 2
volumes:
  db_data:
    name: shared-db-data
    external: true
~~~

**Tiêu chí đạt:** Giải thích vì sao cả hai đều dùng tên thật giống nhau nhưng có quyền quản lý/xóa khác nhau trong Compose; không khẳng định `name` cố định tương đương `external`.

### Bài E — Lập kế hoạch xóa volume an toàn

Giả sử đội hạ tầng có volume `organization_ci_old_reports` không còn container gắn trong Docker Engine hiện tại. Hãy đề xuất checklist: đúng context, inspect tên/label/driver, chủ sở hữu, các project từng dùng, backup và test restore, retention, phê duyệt, thời điểm xóa và hậu kiểm.

**Tiêu chí đạt:** Không kết luận “không container nào đang mount” đồng nghĩa “có thể xóa ngay”. Chỉ nêu kế hoạch, không thực thi lệnh xóa đối với tài nguyên không phải lab.

### Bài F — Tách dữ liệu CI song song

Hai job CI có project name riêng nhưng cùng sử dụng:

~~~yaml
volumes:
  test_data:
    external: true
    name: shared_test_data
~~~

Hãy mô tả nguy cơ dữ liệu chồng nhau. Thiết kế lại để từng job dùng một external volume được cấp phát trước theo ID duy nhất hoặc dùng named volume Compose-managed riêng theo project nếu không có yêu cầu chia sẻ. Nêu rõ bước dọn dẹp được ủy quyền tương ứng trong mỗi thiết kế.

### Bài G — Database và backup nhất quán

Một stack MariaDB có external volume ở `/var/lib/mysql`. Hãy trả lời: tại sao chạy `tar` ngay khi database ghi không bảo đảm backup nhất quán? Phương án nào phù hợp hơn? Nếu thay image MariaDB bằng phiên bản khác và giữ volume external, vì sao cần kiểm tra tương thích/migration?

**Tiêu chí đạt:** Nhận biết external volume giữ **byte dữ liệu**, nhưng không giải quyết logic database, phiên bản schema, backup và restore.

## Câu hỏi tự kiểm tra

1. `external: true` trong top-level `volumes` tuyên bố trách nhiệm nào của Compose?
2. Vì sao một external volume cần được tạo trước khi `docker compose up`?
3. `docker compose down` và `docker compose down -v` khác nhau ra sao với named volume do Compose quản lý? Với external volume?
4. Volume có `name: organization_data` nhưng không có `external: true` có được coi là external không?
5. Tại sao `docker volume prune --all` có thể nguy hiểm đối với external volume đang không được container nào gắn?
6. Vì sao phải kiểm tra `docker context show` trước khi xem hoặc xóa một volume cùng tên?
7. `docker volume inspect` giúp xác nhận những thông tin gì và vì sao không nên sửa trực tiếp `Mountpoint`?
8. Dùng chung external volume có an toàn cho hai MariaDB container cùng ghi thư mục dữ liệu không? Vì sao?
9. Vì sao sao lưu volume khác với kiểm thử **khôi phục**?
10. Sau `down -v` rồi `up -d`, nếu file mất, bạn phải kiểm tra những giả thuyết nào trước khi kết luận Compose đã xóa external volume?
11. Vai trò của `networks`, `secrets` và `healthcheck` khác gì với external volume trong một stack stateful?
12. Trong môi trường CI, tại sao đặt project name riêng vẫn chưa đủ khi nhiều job dùng chung một external volume có tên cố định?

**Ghi nhớ:** `external: true` nói rằng volume đã được quản lý **bên ngoài Compose**. Compose yêu cầu volume tồn tại, gắn nó cho service và giữ nó ngay cả khi chạy `down -v`. Nhưng **người quản trị vẫn phải chịu trách nhiệm** về chủ sở hữu, vị trí lưu trữ, quyền truy cập, backup/restore, retention, chia sẻ giữa project và quyết định xóa cuối cùng. Không được nhầm “Compose không xóa” với “dữ liệu không bao giờ bị xóa”.

