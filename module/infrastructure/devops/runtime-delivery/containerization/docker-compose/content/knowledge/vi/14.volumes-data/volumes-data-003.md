# Phân biệt named volume, anonymous volume và external volume trong Docker Compose

Một container có thể bị xóa và được tạo lại sau khi nâng cấp image, đổi cấu hình hoặc chạy `docker compose down` rồi `up`. Nếu dữ liệu chỉ nằm trong lớp ghi của container, dữ liệu ấy có nguy cơ mất theo vòng đời container. Docker **volume** giúp tách dữ liệu khỏi lớp ghi đó, nhưng không phải mọi volume đều có cùng cách đặt tên, tái sử dụng và quản lý.

Ví dụ, một service PostgreSQL có thể gắn `pgdata:/var/lib/postgresql/data`, trong khi một service thử nghiệm chỉ khai `/data`. Hai khai báo đều có thể tạo Docker volume, nhưng hành vi tái gắn dữ liệu ở những lần tạo container sau rất khác nhau. Nếu volume đã được một đội hạ tầng tạo sẵn, Compose còn có thể tham chiếu nó qua `external: true` để tránh tự nhận quyền quản lý vòng đời.

Bài thuộc chương **Volume và dữ liệu** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là chọn đúng loại khai báo cho stack phát triển/kiểm thử tích hợp nhiều container, bảo vệ dữ liệu bền vững, dự đoán tác động của lệnh CLI và tránh xóa nhầm dữ liệu khi xử lý sự cố.

## 1. Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Phân biệt **named volume**, **anonymous volume** và **external volume** theo hai khía cạnh: cách định danh và ai quản lý vòng đời.
2. Viết cú pháp Compose ngắn và dài để gắn đúng volume vào đúng đường dẫn trong container.
3. Giải thích hành vi dữ liệu khi dùng `up`, `up --force-recreate`, `up --renew-anon-volumes`, `down` và `down -v`.
4. Dự đoán volume thực tế được đặt tên thế nào theo **project name** của Compose.
5. Thực hành chứng minh named volume được tái gắn sau `down`/`up`, trong khi anonymous volume cũ không tự được tìm lại sau khi container bị `down`.
6. Khai báo một volume **đã tồn tại bên ngoài** bằng `external: true` và kiểm tra Compose không xóa nó bằng `down -v`.
7. Nhận diện lỗi gắn nhầm volume, đổi project name, quyền ghi, khởi tạo database và nguy cơ xóa dữ liệu.

**Điều kiện thực hành:** Docker Engine hoặc Docker Desktop đang hoạt động, Docker Compose plugin dùng được qua `docker compose version` và có quyền quản lý volume trên Docker host thực hành. Lần đầu có thể cần tải image `alpine:3.20`. Các lệnh ở đây chỉ nên chạy với dữ liệu thử nghiệm, **không dùng nguyên trên máy chứa volume production**.

## 2. Điểm quan trọng: ba tên gọi không phải ba hệ thống lưu trữ tách biệt

Cần tách **hai chiều phân loại**:

- **Cách định danh:** *named volume* có một tên ổn định được người dùng/Compose tham chiếu; *anonymous volume* được Docker cấp tên sinh tự động, ứng dụng thường không biết tên đó từ cấu hình.
- **Quyền quản lý trong Compose:** volume có thể được **Compose quản lý trong project** hoặc được khai báo **external**, nghĩa là Compose chỉ sử dụng tài nguyên đã được tạo sẵn chứ không tự tạo hay xóa nó.

Vì thế, **external volume về bản chất thường là một Docker volume có tên, nhưng được đánh dấu là tài nguyên bên ngoài project Compose**. Không nên nói rằng “external là một loại bộ nhớ thứ ba” khác với named/anonymous về công nghệ lưu trữ.

| Loại khai báo thường gặp | Ai đặt tên thực tế? | Compose có tự tạo khi `up`? | Khả năng tham chiếu lại | Ý nghĩa |
| --- | --- | --- | --- | --- |
| **Named, do Compose quản lý** | Compose dùng tên theo project và khóa volume, trừ khi có `name:` tường minh | **Có**, nếu chưa tồn tại | **Cao**, nhờ tên xác định | Phù hợp dữ liệu lâu dài của project |
| **Anonymous** | Docker tạo tên ngẫu nhiên | **Có**, khi cần gắn volume mới | **Không ổn định từ cấu hình**; tên thật có thể xem qua Docker | Dữ liệu container cần tách khỏi writable layer nhưng không có định danh ổn định trong Compose |
| **External** | Người hoặc hệ thống provisioning đã tạo volume với tên được chỉ định | **Không**; thiếu thì thường báo lỗi | **Cao**, theo tên volume đã được tạo trước | Phù hợp tài nguyên chia sẻ/có vòng đời quản lý độc lập |

Ba cột mô tả **hành vi Compose thông thường trên một Docker Engine**. Bản thân dữ liệu Docker volume nằm ở đâu và dùng driver nào còn phụ thuộc vào môi trường: Docker Desktop có lớp VM, local driver thường gắn với một host, còn driver ngoài có thể cung cấp storage khác.

## 3. Named volume: có tên logic và tái sử dụng được

Cú pháp hay dùng nhất:

```yaml
name: shop-dev

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: "only-for-local-training"
      POSTGRES_DB: demo
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

Đây là **ví dụ minh họa volume của PostgreSQL**, với mật khẩu giả chỉ dùng lab. Trong dự án thật, không hard-code credential vào Compose; dùng secrets hoặc cơ chế cấp mật khẩu phù hợp.

Phân tích:

- `pgdata` ở `services.db.volumes` là **tên logic của volume** được service dùng.
- `/var/lib/postgresql/data` là **đường dẫn mount trong container**, nơi PostgreSQL ở image ví dụ lưu dữ liệu.
- `volumes.pgdata` ở **cấp cao nhất** khai báo một named volume thuộc mô hình Compose.
- Với project `shop-dev`, tên Docker volume thực tế thông thường là `shop-dev_pgdata`.
- Khi container `db` bị tạo lại, volume `pgdata` vẫn có thể được gắn vào container mới, nên dữ liệu **không phụ thuộc vào ID của container**.

Lưu ý: tên có tiền tố project là quy tắc thông thường khi **không** khai báo `name:` tại volume. Có thể kiểm tra tên volume thật bằng `docker volume ls` hoặc `docker volume inspect`, thay vì đoán tên trong môi trường dùng tùy chọn `-p`, `COMPOSE_PROJECT_NAME` hoặc file cấu hình có `name:` khác.

### 3.1. Short syntax và long syntax tương đương

Dạng ngắn:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

Dạng dài thể hiện rõ từng trường:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - type: volume
        source: pgdata
        target: /var/lib/postgresql/data

volumes:
  pgdata:
```

Ở đây `type: volume` chọn kiểu mount Docker volume; `source: pgdata` là **tên logic của volume**; `target` là nơi mount trong container. Khi chỉ cần một volume, short syntax thường dễ đọc. Long syntax phù hợp khi cần mô tả thêm tùy chọn như chế độ chỉ đọc hoặc cài đặt mount khác.

### 3.2. Tên logic khác tên Docker volume thực tế

Có thể yêu cầu volume dùng một tên Docker thực tế xác định, **không thêm tiền tố project**:

```yaml
name: shop-dev

services:
  db:
    image: postgres:16-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
    name: shop_database_files
```

Lúc này khóa Compose vẫn là `pgdata`, còn tên Docker volume thực tế là `shop_database_files`. **Điểm dễ nhầm:** volume có `name:` tường minh **chưa chắc là external**. Nếu không khai `external: true`, nó vẫn là volume được Compose quản lý; `docker compose down -v` có thể xóa volume đó.

Đổi tên project có thể khiến volume mặc định mang tên mới và trông như “database bị mất dữ liệu”, dù volume cũ vẫn nằm trên host. Đừng vội `down -v`; hãy kiểm tra **project name, tên volume thực tế và mount của container**.

## 4. Anonymous volume: có volume nhưng không có tên ổn định trong cấu hình

Anonymous volume thường xuất hiện qua short syntax **chỉ ghi đích**:

```yaml
services:
  scratch:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - /data
```

Compose/Docker cần tạo một Docker volume để mount vào `/data`, nhưng người viết cấu hình **không đặt source name**. Docker cấp cho volume một tên sinh tự động, thường là chuỗi dài.

Cú pháp dài tương đương về ý định:

```yaml
services:
  scratch:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - type: volume
        target: /data
```

Trong long syntax, **không có `source`**, vì đó là anonymous volume. Nếu điền `source: scratch_data`, bạn đã chuyển sang **named volume**, và nên khai báo volume tương ứng ở cấp `volumes:`.

Dockerfile cũng có thể khai `VOLUME /data`. Khi container được tạo mà không có mount nguồn khác tại đích đó, Docker có thể tạo anonymous volume cho đường dẫn đã khai; vì vậy đôi lúc bạn thấy volume dù Compose file không có dòng `volumes:` ở service.

### 4.1. Anonymous không đồng nghĩa dữ liệu bị xóa ngay khi container dừng

Điểm cần nhớ:

- `docker compose stop`: dừng container nhưng giữ container và các mount; dữ liệu volume vẫn có thể được dùng khi start lại.
- Khi Compose **recreate một container đang được quản lý**, nó thường cố giữ lại các anonymous volumes từ container trước để tránh mất dữ liệu một cách vô ý.
- `docker compose up --renew-anon-volumes` (viết ngắn `-V`) yêu cầu **tạo anonymous volume mới thay vì dùng lại** từ container trước trong tình huống Compose tái tạo chúng.
- `docker compose down` thông thường **không xóa anonymous volume**, nhưng đã xóa container mang liên kết mount cũ; lần `up` tiếp theo thường sẽ tạo một anonymous volume **khác**. Volume cũ còn trên host song **không tự được tham chiếu lại theo cấu hình**.
- `docker compose down -v` còn yêu cầu xóa các anonymous volumes **đang gắn vào những container mà lệnh down xử lý**; anonymous volume đã bị bỏ lại từ **lần down trước** có thể không còn trong phạm vi xử lý này.

**Quan trọng:** anonymous volume **không phải nơi lưu dữ liệu mà bạn dự định phục hồi bằng một tên Compose ổn định**. Nó có thể giữ bytes trên đĩa sau khi container biến mất, nhưng thiếu một cách tham chiếu logic lâu dài trong cấu hình. Nếu dữ liệu cần tái sử dụng giữa các phiên, chọn **named volume** hoặc một cơ chế lưu trữ được quản lý phù hợp.

## 5. External volume: dùng tài nguyên đã được quản lý bên ngoài

Giả sử đội hạ tầng đã tạo một volume tên `company_shared_data` và chịu trách nhiệm backup, quyền truy cập và vòng đời của nó. Project Compose chỉ được **tham chiếu**, không được tự tạo hoặc xóa tài nguyên này.

Khai báo:

```yaml
services:
  reports:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - shared:/data

volumes:
  shared:
    external: true
    name: company_shared_data
```

Hai tên khác vai trò:

- `shared` là **khóa volume logic trong Compose**.
- `company_shared_data` là **tên volume thật đã được tạo sẵn** ở môi trường Docker đích.
- `external: true` yêu cầu Compose **không tạo mới** và **không xóa** volume này khi chạy `down -v`.

Trước khi `up`, bộ phận provisioning phải tạo volume, ví dụ trên Docker Engine phù hợp:

```bash
docker volume create company_shared_data
```

Nếu volume không tồn tại, Compose thường báo lỗi vì external volume đã khai báo mà không được tìm thấy. Compose **không tự sửa lỗi bằng cách tạo volume**. Đây là đặc tính mong muốn để tránh vô tình dùng một storage mới trống thay cho tài nguyên phải có sẵn.

### 5.1. external không thay đổi driver hoặc tự biến thành chia sẻ đa host

Mặc định, `docker volume create` trên một Engine thường tạo volume bằng **local driver**. Khai `external: true` không tự làm dữ liệu có thể dùng đồng thời từ các Docker host khác nhau, không tự cấu hình NFS và không tự đảm bảo sao lưu hay mã hóa.

Nếu volume được tạo bằng plugin/driver đặc biệt, bên quản lý tài nguyên phải cấu hình đúng driver, storage backend và quyền truy cập. Compose chỉ kết nối đến tài nguyên có tên tương ứng trong môi trường nó đang chạy.

### 5.2. external giới hạn những thuộc tính được khai báo

Khi `external: true`, cấu hình volume cấp cao nhất chủ yếu dùng để mô tả **tham chiếu đến tài nguyên đã có**. Đừng khai thêm `driver`, `driver_opts` hay `labels` bên cạnh `external: true` như thể Compose còn được phép tạo và tùy biến tài nguyên: cấu hình có thể bị từ chối theo Compose Specification. Đặt các thuộc tính provisioning ở quy trình **tạo volume bên ngoài**.

### 5.3. External có thể chia sẻ giữa các project, nhưng phải kiểm soát

Hai project khác nhau đều có thể khai external volume có cùng `name: company_shared_data`. Khi đó chúng có thể gắn **cùng một Docker volume trên cùng môi trường storage**, nhưng:

- Chia sẻ thư mục **không tự giải quyết xung đột ghi** giữa hai tiến trình.
- Hai instance database cùng ghi trực tiếp vào một data directory thường **không an toàn** nếu hệ thống database không thiết kế hỗ trợ multi-writer kiểu đó.
- Tên volume không phải hàng rào phân quyền; Docker daemon và quyền trên filesystem vẫn phải được quản lý.
- Nâng cấp schema/dữ liệu của một project có thể ảnh hưởng project khác.

Vì vậy, external volume hợp lý cho tài nguyên có chủ sở hữu và quy trình rõ ràng, **không phải** cách mặc định để “cho nhiều container cùng chia sẻ dữ liệu” mà bỏ qua an toàn ứng dụng.

## 6. Bảng so sánh vòng đời

Bảng này xét các trường hợp phổ biến của **Docker Compose trên một Docker host**, với volume được khai báo theo đúng cú pháp, không có thao tác xóa riêng từ người dùng hay hệ thống bên ngoài.

| Thao tác | Named volume Compose-managed | Anonymous volume | External volume |
| --- | --- | --- | --- |
| `docker compose up -d` lần đầu | Tạo nếu thiếu và gắn vào container | Tạo volume sinh tên mới khi cần | **Yêu cầu tồn tại sẵn**, sau đó gắn |
| `docker compose stop` | Giữ dữ liệu và mount | Giữ dữ liệu và mount | Giữ dữ liệu và mount |
| `docker compose start` | Dùng lại container và volume cũ | Dùng lại container và volume cũ | Dùng lại container và volume cũ |
| `docker compose up -d --force-recreate` | Tạo container mới, gắn lại volume **cùng tên** | Thường cố tái sử dụng anonymous volume từ container trước | Tạo container mới, gắn lại volume external |
| `docker compose up -d -V` khi recreate | Không yêu cầu đổi named volume | Yêu cầu **renew** anonymous volume thay vì tái sử dụng | Không đổi danh tính external |
| `docker compose down` | **Giữ** volume; lần `up` sau gắn lại theo tên | **Giữ volume**, nhưng lần `up` sau không tự nối lại volume cũ | **Giữ** volume |
| `docker compose down -v` | **Xóa** named volume khai trong `volumes:` của project | **Xóa** anonymous volumes đang gắn với container do lệnh xử lý | **Không xóa** external volume |
| Đổi tên project | Có thể dùng volume **tên mới** theo prefix | Volume mới khi container mới được tạo sau `down` | Vẫn trỏ tới volume external theo `name:` đã chỉ định |

**Cảnh báo quan trọng:** `down -v` là thao tác phá hủy dữ liệu đối với named volume thuộc project. Không chạy nó trên project chứa dữ liệu thật chỉ vì muốn “khởi động lại từ đầu”. Ngược lại, **không nên coi `down` là bản sao lưu**: volume còn tồn tại nhưng vẫn có thể bị xóa bằng lệnh quản trị volume khác, hỏng ổ đĩa hoặc sự cố host.

### 6.1. Ba câu hỏi cần trả lời trước khi dùng -v

1. Volume nào thuộc project và **không** khai `external: true`?
2. Có bản sao lưu đã kiểm thử khả năng phục hồi chưa, hay đây chỉ là dữ liệu demo có thể tạo lại?
3. Có anonymous volume nào từ lần chạy trước đang tồn tại nhưng đã **mất liên kết với container hiện tại** không?

Nếu không trả lời được, **không dùng `down -v`**. Quan sát bằng `docker compose ps`, `docker volume ls` và `docker volume inspect` trước; nhớ rằng quyền truy cập Docker API có thể cung cấp thông tin hạ tầng, nên tránh đăng nguyên kết quả inspect của môi trường thật lên nơi công khai.

## 7. Thực hành A: so sánh named và anonymous qua down/up

Ta sử dụng hai container Alpine chỉ để ghi một file thử nghiệm; không cần Dockerfile, database hay quyền truy cập Internet sau khi image đã sẵn có. Mục tiêu là quan sát **cùng lệnh `down`/`up` nhưng khả năng tìm lại dữ liệu khác nhau**.

### 7.1. Tạo compose.yaml

Tạo thư mục riêng `volume-identity-lab`, lưu tệp `compose.yaml`:

```yaml
name: volume-identity-lab

services:
  named:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - named_data:/data

  anonymous:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - /data

volumes:
  named_data:
```

Giải thích:

- `named` gắn source `named_data` ở `/data`. Compose quản lý named volume đó theo project.
- `anonymous` chỉ khai mount target `/data`, không khai source, nên Docker cấp một anonymous volume.
- Cả hai container có lệnh chạy nền kéo dài để có thể dùng `docker compose exec` kiểm tra dữ liệu.
- Không service nào publish cổng hay cần DNS để ghi file; bài tập chỉ nghiên cứu volume.
- Dữ liệu sử dụng là chuỗi văn bản giả, có thể xóa an toàn trong phạm vi lab này.

### 7.2. Ghi một file vào mỗi volume

Tại thư mục chứa `compose.yaml`:

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps
```

Ghi và đọc thử:

```bash
docker compose exec named sh -c 'echo named-v1 > /data/record.txt'
docker compose exec anonymous sh -c 'echo anonymous-v1 > /data/record.txt'

docker compose exec named cat /data/record.txt
docker compose exec anonymous cat /data/record.txt
```

Kết quả kỳ vọng:

```text
named-v1
anonymous-v1
```

Tại thời điểm này, **cả hai volume đều thật sự lưu dữ liệu ngoài writable layer của container**. Sự khác biệt chưa nằm ở khả năng ghi file, mà ở cách cấu hình tham chiếu tới volume sau khi thay container.

### 7.3. Xác định tên volume thực tế

Chạy:

```bash
docker volume ls
docker compose ps -q named
docker compose ps -q anonymous
```

Sao chép **container ID thật** của từng service, thay vào ký hiệu giữ chỗ ở lệnh sau:

```bash
docker inspect --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}' <NAMED_CONTAINER_ID>
docker inspect --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}' <ANONYMOUS_CONTAINER_ID>
```

Hai dòng có thể cho kết quả dạng:

```text
volume volume-identity-lab_named_data /data
volume 7c3a...<tên-sinh-tự-động> /data
```

Đây là **kết quả minh họa**, không phải tên volume sinh tự động cố định. Cần quan sát rằng named volume mang tên có ý nghĩa và anonymous volume có tên Docker cấp ngẫu nhiên.

Nếu định ghi nhận tên anonymous volume để tự kiểm tra, hãy lưu nó trong ghi chú lab cục bộ; **đừng chép tên này vào cấu hình ứng dụng như cách dùng mặc định**.

### 7.4. Dùng down rồi up và kiểm tra lại

Chạy:

```bash
docker compose down
docker compose up -d

docker compose exec named cat /data/record.txt
docker compose exec anonymous sh -c 'if test -f /data/record.txt; then cat /data/record.txt; else echo "no-record-in-current-anonymous-volume"; fi'
```

Kết quả mong đợi:

```text
named-v1
no-record-in-current-anonymous-volume
```

Vì sao?

1. `down` xóa container, **không xóa** các volume của bài theo mặc định.
2. Named volume có khóa `named_data` nên lần `up` tiếp theo **tìm lại và gắn đúng volume** theo project.
3. Anonymous volume cũ cũng có thể còn trên Docker host, nhưng khi container cũ đã bị xóa, cấu hình `- /data` **không chứa tên để tham chiếu lại**.
4. Docker/Compose tạo một anonymous volume **mới** cho container `anonymous` mới, vì thế file `record.txt` của lần trước không xuất hiện trong mount hiện tại.

**Không được kết luận rằng dữ liệu anonymous đã bị xóa chỉ vì `cat` không tìm thấy file.** Nó có thể vẫn nằm trong một Docker volume cũ đang không được gắn vào container. Vấn đề chính là **mất đường tham chiếu ổn định trong mô hình Compose**.

### 7.5. Đối chiếu với recreate không qua down

Khi container `anonymous` hiện tại đang chạy, ghi file khác:

```bash
docker compose exec anonymous sh -c 'echo anonymous-current > /data/current.txt'
docker compose up -d --force-recreate anonymous
docker compose exec anonymous cat /data/current.txt
```

Compose thường **tái sử dụng anonymous volume** từ container trước khi recreate trong cùng project. Vì vậy `current.txt` thường vẫn tồn tại.

Muốn yêu cầu **volume anonymous mới** khi recreate:

```bash
docker compose up -d --force-recreate --renew-anon-volumes anonymous
docker compose exec anonymous sh -c 'if test -f /data/current.txt; then echo "unexpected-file"; else echo "fresh-anonymous-volume"; fi'
```

Kết quả kỳ vọng ở lần này là:

```text
fresh-anonymous-volume
```

Tùy chọn `--renew-anon-volumes`/`-V` yêu cầu **không lấy lại dữ liệu từ anonymous volume của container trước**. Nó không phải lệnh xóa toàn bộ anonymous volumes đang bỏ lại trên host; có thể phải có quy trình dọn dẹp riêng sau khi kiểm tra kỹ những volume không còn dùng.

### 7.6. Kết thúc lab có chủ đích

Nếu chỉ muốn dừng container mà **giữ named volume**:

```bash
docker compose down
```

Trong bài này, hãy **không** dùng `down -v` cho tới khi chắc chắn không còn dữ liệu muốn giữ. Nếu chủ đích xóa dữ liệu thực hành **của các volume còn được Compose quản lý**, có thể dùng:

```bash
# CHỈ DÙNG SAU KHI CHẮC CHẮN ĐÂY LÀ PROJECT LAB:
docker compose down -v
```

Lưu ý: nếu trước đó đã `down` và anonymous volume cũ bị bỏ lại, `down -v` chạy về sau **không bảo đảm dọn sạch mọi anonymous volume từ mọi lần chạy trước**. Không chạy lệnh `docker volume prune` trên máy dùng chung chỉ để “dọn cho sạch”; cần kiểm kê chính xác volume sẽ bị xóa trước.

## 8. Thực hành B: volume external được tạo trước và giữ lại sau down -v

Bài thứ hai cho thấy sự khác biệt giữa **named do Compose quản lý** và **named được khai external**.

### 8.1. Cấp phát volume trước Compose

Dùng một tên riêng của lab:

```bash
docker volume create external-lab-data
docker volume inspect external-lab-data --format '{{.Name}}'
```

Phải tạo volume **trước** khi Compose khởi chạy. Nếu nhóm/CI không có quyền tạo Docker volume, bước này thuộc hệ thống provisioning với quyền phù hợp. Không tự ý dùng tên volume của ứng dụng khác.

### 8.2. Tạo Compose file

Tạo thư mục `external-volume-lab`, lưu `compose.yaml`:

```yaml
name: external-volume-lab

services:
  writer:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - shared_data:/data

volumes:
  shared_data:
    external: true
    name: external-lab-data
```

`shared_data` là khóa logic của Compose; `external-lab-data` là Docker volume thực tế. **Không có** tiền tố `external-volume-lab_` trong tên volume đã được khai tường minh.

### 8.3. Ghi dữ liệu rồi down -v

```bash
docker compose config --quiet
docker compose up -d
docker compose exec writer sh -c 'echo external-survives > /data/check.txt'
docker compose exec writer cat /data/check.txt
docker compose down -v
```

Sau `down -v`, kiểm tra **volume vẫn còn**:

```bash
docker volume inspect external-lab-data --format '{{.Name}}'
```

Tái sử dụng:

```bash
docker compose up -d
docker compose exec writer cat /data/check.txt
```

Kết quả kỳ vọng:

```text
external-survives
```

Compose đã xóa container/network ở lệnh `down -v`, nhưng không xóa **external volume**. Đây là cam kết vòng đời của khai báo `external: true`, **không phải** do volume chứa dữ liệu “đặc biệt bền” hơn named volume khác.

### 8.4. Dọn lab external một cách riêng biệt

```bash
docker compose down
```

Volume external vẫn tồn tại. **Chỉ khi chắc chắn** không container/project khác cần nó và toàn bộ dữ liệu chỉ là lab, người quản lý tài nguyên mới có thể xóa riêng:

```bash
# CHỈ XÓA VOLUME LAB ĐÃ KIỂM TRA TÊN VÀ KHÔNG CÒN SỬ DỤNG:
docker volume rm external-lab-data
```

Nếu volume đang được container dùng, Docker có thể từ chối xóa. Không cố cưỡng ép xóa dữ liệu external dùng chung khi chưa hiểu chủ sở hữu và chính sách sao lưu.

## 9. Sự khác biệt với bind mount và tmpfs

Ba khái niệm đang học đều dựa trên **Docker volumes**. Trong Compose còn có các kiểu mount khác:

| Kiểu mount | Ví dụ Compose | Tình huống thường dùng | Điểm phân biệt |
| --- | --- | --- | --- |
| Named volume | `- pgdata:/var/lib/postgresql/data` | Dữ liệu database local, cache cần giữ theo project | Docker quản lý volume có tên |
| Anonymous volume | `- /data` | Vùng dữ liệu thử nghiệm không cần gắn lại theo tên lâu dài | Docker tạo tên ngẫu nhiên |
| External volume | `shared: external: true` ở cấp cao nhất, service gắn `shared:/data` | Volume đã được provision/backup độc lập | Chính sách **vòng đời**, không phải kiểu filesystem riêng |
| **Bind mount** | `- ./src:/app/src` | Phát triển cần sửa mã nguồn trên host và thấy trong container | Mount **đường dẫn host**, không phải Docker-managed volume |
| **tmpfs** | `tmpfs: - /tmp/work` | Dữ liệu tạm trong bộ nhớ khi môi trường hỗ trợ | Không dùng để lưu bền vững qua vòng đời container |

Ví dụ bind mount `./src:/app/src` phụ thuộc vị trí file cấu hình, project directory và hệ điều hành. Nó phù hợp vòng lặp phát triển nhanh nhưng không có cùng ngữ nghĩa cấp phát/tái sử dụng với Docker volume.

Đặc biệt, **đừng dùng anonymous volume chỉ vì muốn “dữ liệu tạm luôn tự xóa”**. Anonymous volume có thể bị bỏ lại sau `down`; nếu mục tiêu là dữ liệu tạm không bền vững, cần chủ động chọn kiểu mount/vòng đời phù hợp và kiểm tra behavior của môi trường.

## 10. Chọn loại nào cho stack phát triển và kiểm thử tích hợp?

| Nhu cầu | Lựa chọn thường phù hợp | Vì sao |
| --- | --- | --- |
| PostgreSQL trong project dev, muốn giữ dữ liệu qua recreate | **Named volume** | Dễ tham chiếu và gắn lại theo project |
| Redis chỉ dùng làm cache có thể tái tạo | Named nếu muốn giữ cache; không mount nếu dữ liệu không cần giữ | Tránh tăng quản trị volume khi không cần |
| File sinh ra từ một tác vụ one-off, không cần lần chạy sau | Anonymous hoặc tmpfs tùy yêu cầu | Không cần tên ổn định; phải hiểu cách dọn |
| Cùng một dữ liệu được đội hạ tầng provision và backup | **External volume** | Compose không sở hữu vòng đời tài nguyên |
| Source code được sửa trên host và cần hot reload | **Bind mount** | Container đọc file từ thư mục host |
| CI test cần khởi tạo DB sạch cho mỗi run | Named volume riêng theo project test, dọn **có kiểm soát** | Tránh dữ liệu từ run trước làm ảnh hưởng test; không đụng volume dev/prod |
| Nhiều project cần chia sẻ file | External volume hoặc cơ chế chia sẻ dữ liệu được thiết kế riêng | Cần phân quyền và tránh ghi đồng thời sai cách |
| Credential của API/DB | **Compose secrets/secret manager**, không coi volume thường là vault | Tách vòng đời bí mật khỏi dữ liệu ứng dụng |

### 10.1. Cách áp dụng cho PostgreSQL

Một service PostgreSQL dùng named volume có thể khai:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: "only-for-local-training"
      POSTGRES_DB: demo
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  pgdata:
```

Ví dụ chỉ dùng cho môi trường học tập **và không dùng mật khẩu thật**. Với stack tích hợp, API có thể `depends_on: db: condition: service_healthy`, kết nối tới hostname `db` qua network Compose và lấy credential qua secrets thích hợp.

**Điểm dễ mắc:** biến `POSTGRES_PASSWORD` của image PostgreSQL thường chỉ tham gia **khởi tạo cluster khi thư mục dữ liệu trống**. Nếu named volume đã có dữ liệu, sửa mật khẩu trong `environment` không tự đặt lại mật khẩu role bên trong database. Đây là vấn đề **trạng thái dữ liệu bền vững**, không phải lỗi volume không được gắn.

Tương tự, đổi version PostgreSQL major có thể đòi hỏi **nâng cấp dữ liệu theo quy trình database**. Việc volume tồn tại không đồng nghĩa data directory của phiên bản cũ tương thích với binary mới.

### 10.2. Sao lưu và khôi phục không đồng nghĩa gắn volume

Named/external volume tồn tại lâu không có nghĩa luôn an toàn:

- Ổ đĩa host hoặc backend storage vẫn có thể lỗi.
- Lệnh xóa volume hoặc thao tác quản trị sai vẫn có thể phá dữ liệu.
- Dữ liệu trong volume có thể bị ứng dụng sửa/xóa nhầm.
- Sao chép raw files của database đang hoạt động có thể tạo snapshot **không nhất quán** nếu không có cơ chế phù hợp.

Với database, ưu tiên công cụ backup logic như `pg_dump`/`pg_restore` hoặc giải pháp snapshot nhất quán đã được kiểm thử. Ngoài backup, cần kiểm tra **khả năng restore** trên môi trường độc lập. Không xem `docker volume inspect` hoặc `docker compose down` là một phép backup.

## 11. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra, xử lý |
| --- | --- | --- |
| Dữ liệu DB “biến mất” sau khi đổi tên thư mục/project | Named volume mặc định mang tiền tố project mới | Xác định tên project và `docker volume ls`; không xóa volume cũ trước khi kiểm tra |
| Khai `- /data` nhưng mong lần `down/up` sau tự tìm lại file | Đó là anonymous volume không có source name ổn định | Chuyển sang named volume, lập kế hoạch di chuyển dữ liệu cần giữ |
| `down -v` xóa database dev | Volume được Compose quản lý và thuộc phạm vi xóa | Chỉ dùng với test disposable; backup/restore khi cần |
| `down -v` không xóa volume external | Đây là hành vi đúng của `external: true` | Quản lý xóa bằng provisioning riêng, không coi là lỗi Compose |
| `up` báo external volume không tồn tại | Volume chưa được tạo trên Docker Engine đích hoặc sai tên | Kiểm tra `docker volume ls`, tên khai tại `volumes.*.name` và provisioning |
| Volume có `name: fixed` vẫn bị xóa khi `down -v` | `name:` không tự đồng nghĩa `external: true` | Chọn policy external nếu tài nguyên phải sống ngoài project |
| Gắn named volume nhưng ứng dụng không ghi được file | UID/GID/quyền thư mục trong container không phù hợp | Kiểm tra quyền/ownership đúng môi trường; tránh `chmod 777` tùy tiện |
| Tăng version DB rồi DB từ chối khởi động | Data directory cần migration/upgrade, không phải lỗi mount | Backup, xem quy trình nâng cấp phiên bản DB, không xóa volume để “sửa nhanh” |
| Sửa biến khởi tạo DB nhưng user/password không đổi | Volume đã chứa cluster cũ nên init script không chạy lại | Thực hiện quản trị DB đúng cách; không xóa data để đổi mật khẩu |
| `--renew-anon-volumes` làm file cũ không thấy | Compose tạo anonymous volume mới | Chỉ dùng khi muốn bỏ dữ liệu anonymous hiện tại |
| Volume external trên host A không thấy ở host B | Driver local/namespace storage khác nhau | Cấu hình backend dùng chung hoặc provisioning phù hợp; external không tự chia sẻ đa host |
| Nhiều DB container ghi vào cùng một volume external | Tranh chấp dữ liệu không được ứng dụng hỗ trợ | Không chia sẻ data directory multi-writer trái thiết kế database |
| Lệnh `docker volume prune` xóa nhầm dữ liệu | Có volume không còn được container tham chiếu nhưng vẫn chứa dữ liệu cần giữ | Kiểm kê tên và chủ sở hữu, không prune tùy tiện trên host dùng chung |
| File host bị che khi mount volume | Mount che nội dung sẵn có tại đường dẫn trong container, có thể copy-up dữ liệu lúc volume trống tùy kiểu volume | Kiểm tra source/target và dữ liệu khởi tạo; không nhầm hành vi mount với mất dữ liệu |
| Sao lưu thư mục database đang chạy cho ra bản lỗi | Copy file không nhất quán khi DB ghi liên tục | Dùng backup/snapshot nhất quán và kiểm tra restore |

### 11.1. Quy trình chẩn đoán theo thứ tự

1. **Xem cấu hình:** `docker compose config --quiet` rồi xem `volumes:` khi không có secrets nhạy cảm trong output. Xác nhận source/target đúng service và đúng đường dẫn.
2. **Xem project và service:** `docker compose ps -a`. Đừng vội assume container còn đang chạy.
3. **Xem volume:** `docker volume ls`; tìm tên thực tế có prefix project hoặc tên `external` đã khai.
4. **Xem mount của container:** `docker inspect ... --format '{{json .Mounts}}'` trong môi trường được phép xem; so sánh `Type`, `Name`, `Source`, `Destination`.
5. **Xem log ứng dụng:** `docker compose logs --tail=100 db`; tìm lỗi permission, schema, version hoặc credentials.
6. **Trước khi xóa:** xác định quyền sở hữu, dữ liệu cần lưu, bản backup, mục tiêu của lệnh và phạm vi project.
7. **Sau khi sửa:** chạy lại service rồi xác minh bằng một phép đọc/ghi dữ liệu không nhạy cảm, thay vì chỉ thấy container báo `running`.

Không dùng volume names/inspect outputs từ hệ thống thật để dán công khai nếu chúng chứa thông tin hạ tầng, đường dẫn hoặc dữ liệu nhạy cảm.

## 12. Bài tập tự kiểm tra

**Câu 1.** Khai `- pgdata:/var/lib/postgresql/data` và có top-level `volumes: pgdata:`. Volume thuộc nhóm nào?

**Đáp án:** Named volume do Compose quản lý, trừ khi khai thêm `external: true`. Nó có khóa logic `pgdata` và tên thực tế thường có prefix project.

**Câu 2.** Khai `- /var/lib/postgresql/data`, không chỉ định source. Đây là volume gì và có nên dùng cho dữ liệu DB cần giữ qua `down/up` không?

**Đáp án:** Anonymous volume. Nó vẫn lưu dữ liệu ngoài writable layer, nhưng không có tham chiếu tên ổn định trong Compose; không nên chọn làm kho dữ liệu DB cần tái gắn lâu dài.

**Câu 3.** `docker compose down` có xóa named volume `pgdata` theo mặc định không?

**Đáp án:** Không. Named volume thường được giữ để `up` sau dùng lại. Dùng `down -v` mới yêu cầu xóa named volume của project thuộc phạm vi lệnh.

**Câu 4.** Vì sao anonymous volume có thể còn trên Docker host sau `down`, nhưng container mới không thấy file cũ?

**Đáp án:** `down` có thể giữ volume cũ nhưng xóa container mang liên kết mount. Khai báo anonymous không chứa source name để tìm lại, nên `up` sau tạo volume mới.

**Câu 5.** `docker compose up -d --force-recreate anonymous` và `docker compose up -d --force-recreate -V anonymous` khác gì?

**Đáp án:** Lệnh đầu thường tái sử dụng anonymous volume của container trước; cờ `-V` yêu cầu renew anonymous volumes thay vì lấy dữ liệu cũ. Cả hai không xóa named volume chỉ vì recreate.

**Câu 6.** External volume `shared_data` có `name: company_shared_data`. Nếu volume thực tế không tồn tại, Compose sẽ tự tạo không?

**Đáp án:** Không. Khai `external: true` yêu cầu tài nguyên có sẵn, thiếu sẽ báo lỗi. Phải provision trước qua hệ thống quản lý hạ tầng.

**Câu 7.** `volumes: pgdata: name: fixed_db_data` (không có `external: true`) có bảo vệ volume khỏi `down -v` không?

**Đáp án:** Không. `name:` chỉ xác định tên Docker volume thực tế; Compose vẫn có thể sở hữu/xóa nó. Muốn tài nguyên không thuộc vòng đời project, cần khai external đúng mục đích.

**Câu 8.** Có nên dùng cùng một external volume PostgreSQL data directory cho hai container PostgreSQL độc lập chạy đồng thời không?

**Đáp án:** Không nên, trừ khi phần mềm/kiến trúc storage được thiết kế rõ ràng cho multi-writer. Hai process PostgreSQL ghi đồng thời vào cùng data directory có nguy cơ hỏng dữ liệu.

**Câu 9.** Bạn đổi tên project Compose rồi database trông như mới. Bước đầu nên làm gì?

**Đáp án:** Kiểm tra tên Docker volume thật, prefix project, mount của container và danh sách volume cũ. Có thể Compose đã tạo named volume với tên mới, còn dữ liệu cũ chưa bị xóa.

**Câu 10.** Named volume của database vẫn tồn tại sau mọi lần restart. Có thể coi đó là bản backup an toàn chưa?

**Đáp án:** Chưa. Dữ liệu vẫn nằm trên storage hiện có và vẫn chịu rủi ro xóa nhầm, hỏng ổ đĩa hoặc lỗi ứng dụng. Cần backup nhất quán và kiểm thử restore.

## 13. Ghi nhớ

- **Named volume:** có tên logic để Compose gắn lại ổn định; phù hợp với dữ liệu cần giữ qua thay container và `down/up`.
- **Anonymous volume:** Docker tạo tên tự động; không nên dùng khi cần tham chiếu dữ liệu ổn định qua nhiều vòng đời project.
- **External volume:** vẫn là Docker volume, thường có tên, nhưng **do bên ngoài project quản lý**; cần tạo trước và không bị `docker compose down -v` xóa.
- **`name:` không đồng nghĩa `external: true`.** Một volume mang tên cố định vẫn có thể bị Compose xóa nếu thuộc quyền quản lý của project.
- **`down` khác `down -v`**: thêm `-v` có thể phá dữ liệu của named volume và anonymous volume trong phạm vi lệnh.
- **`up -V` làm mới anonymous volume khi recreate**, không phải cách reset an toàn cho named volume của database.
- **Bind mount, tmpfs và Docker volume là các cơ chế mount khác nhau**; chọn theo nhu cầu code hot reload, dữ liệu tạm hay lưu bền vững.
- **Bảo vệ dữ liệu cần nhiều hơn một volume:** giới hạn quyền Docker, có kế hoạch backup/restore, quản lý schema/migration và không đưa secrets vào file cấu hình/log.

### Tài liệu Docker chính thức để tham khảo

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Compose volumes top-level element](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Docs — Services: volumes](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker volume](https://docs.docker.com/reference/cli/docker/volume/)

Khi phân biệt rõ **tên và chủ sở hữu vòng đời** của volume, bạn sẽ biết lúc nào có thể tái tạo container mà vẫn giữ dữ liệu, lúc nào một anonymous volume có nguy cơ trở nên khó tìm lại và lúc nào Compose phải nhường quyền quản lý cho hệ thống bên ngoài. Đó là cơ sở để xây stack Docker Compose nhiều container có dữ liệu bền vững, có thể tái tạo và vận hành an toàn.
