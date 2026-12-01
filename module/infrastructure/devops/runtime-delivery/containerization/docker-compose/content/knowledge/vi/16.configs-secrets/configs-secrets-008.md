# Xác định thay đổi cần tái tạo container hoặc nạp lại cấu hình

## 1. Bài toán: đã sửa config hoặc secret, tại sao ứng dụng vẫn dùng giá trị cũ?

Một stack Docker Compose có Nginx, API và PostgreSQL đang chạy ổn định. Người vận hành chỉnh sửa cấu hình Nginx, thay token của API hoặc luân chuyển mật khẩu database. Tệp trên máy phát triển đã đổi, nhưng kết quả lại rất khác nhau:

- Nginx **vẫn trả nội dung theo cấu hình cũ** dù tệp mới đã xuất hiện trong container.
- Container **vẫn nhìn thấy tệp config/secret cũ** vì cách triển khai mount hoặc cách editor thay thế file.
- API **đọc secret một lần khi khởi động**, nên dù file đã thay đổi, bộ nhớ của tiến trình vẫn giữ giá trị trước đó.
- `docker compose restart` chạy thành công nhưng **biến môi trường, quyền mount hoặc đường dẫn secret mới khai báo trong Compose không được áp dụng**.
- PostgreSQL đọc `POSTGRES_PASSWORD_FILE` khi **khởi tạo data directory lần đầu**, nên thay file rồi recreate container vẫn **không tự đổi mật khẩu tài khoản đã tồn tại**.

Các hiện tượng này không mâu thuẫn nhau. Chúng nằm ở **ba lớp cập nhật khác nhau**: nguồn dữ liệu bên ngoài container, cấu hình Docker container, và trạng thái mà **tiến trình ứng dụng** đã nạp.

Trong chương **Configs và secrets** của module **DEVOPS_DOCKER_COMPOSE**, bài học tập trung vào **xác định thay đổi nào cần reload ứng dụng, restart tiến trình hay tái tạo container (recreate)**. Mục tiêu là vận hành stack phát triển hoặc kiểm thử tích hợp có service, network, volume, biến môi trường, healthcheck, phụ thuộc và dữ liệu bền vững theo cách có thể kiểm chứng, tránh gián đoạn hoặc làm mất dữ liệu.

> **Quy tắc nền tảng:** **file nguồn đổi** không đồng nghĩa **file mà container thấy đã đổi**; **file trong container đổi** không đồng nghĩa **ứng dụng đã áp dụng giá trị mới**; **restart container** không đồng nghĩa **tạo container mới với cấu hình Compose mới**.

## 2. Ba lớp trạng thái cần phân biệt

### 2.1. Lớp 1 — Nguồn config/secret

Ví dụ các file nằm cạnh `compose.yaml`:

```text
project/
├── compose.yaml
├── config/
│   └── nginx.conf
└── secrets/
    └── api_token.txt
```

File `config/nginx.conf` và `secrets/api_token.txt` là **nguồn** để Compose cấp dữ liệu cho container. Một người sửa file trong repository, pipeline cập nhật file trên host, hay secret manager đồng bộ nội dung đều đang tác động ở lớp nguồn.

**Điểm cần kiểm tra:** file nguồn thực sự đã đổi trên **máy/đường dẫn mà Compose và Docker Engine đang sử dụng** chưa? Với Docker context/builder từ xa, đừng mặc định file ở laptop tương đương file trên host đang chạy container.

### 2.2. Lớp 2 — Container đang được tạo với mô hình nào?

Docker Compose đọc:

- `services.<name>.configs` và `configs` ở cấp cao nhất;
- `services.<name>.secrets` và `secrets` ở cấp cao nhất;
- `environment`, `env_file`, `volumes`, `command`, `user`, `healthcheck`, `image` và các trường khác.

Khi container đã được **tạo**, những thành phần như image, environment của tiến trình ban đầu, tập mount và cấu hình Engine không tự thay đổi chỉ vì tệp `compose.yaml` được sửa. Compose cần **đánh giá và tái tạo container** nếu cấu hình tạo container phải khác đi.

### 2.3. Lớp 3 — Tiến trình ứng dụng đã đọc giá trị mới hay chưa?

Ngay cả khi `/etc/nginx/conf.d/default.conf` trong container chứa nội dung mới, Nginx có thể vẫn hoạt động theo cấu hình đã nạp vào bộ nhớ. Tùy ứng dụng, cần:

- **Reload**: yêu cầu tiến trình đang chạy đọc lại cấu hình mà không tạo container mới; chẳng hạn Nginx hỗ trợ reload qua `nginx -s reload`.
- **Restart tiến trình/container**: thoát rồi khởi động lại chương trình để đọc file và environment runtime đang hiện diện.
- **Recreate container**: bỏ container cũ, tạo container mới theo Compose model/image/mount mới, rồi chạy ứng dụng.

Sơ đồ quyết định:

```mermaid
flowchart TD
    A["Nguồn config hoặc secret đã thay đổi"]
    B{"Container đang thấy<br/>đúng dữ liệu mới chưa?"}
    C["Kiểm tra mount, source path,<br/>cách ghi file và Docker Engine"]
    D{"Compose model/image/mount/<br/>environment có đổi không?"}
    E["docker compose up -d<br/>hoặc --force-recreate có kiểm soát"]
    F{"Ứng dụng có hỗ trợ<br/>nạp lại an toàn không?"}
    G["Validate + reload ứng dụng"]
    H["Restart tiến trình/container<br/>nếu không hỗ trợ reload"]
    I["Kiểm tra phiên bản hiệu lực,<br/>healthcheck, log và rollback"]
    A --> B
    B -->|"Chưa hoặc không rõ"| C --> D
    B -->|"Đã thấy"| D
    D -->|"Có / cần mount mới"| E --> I
    D -->|"Không"| F
    F -->|"Có"| G --> I
    F -->|"Không"| H --> I
```

**Không có một lệnh duy nhất đúng cho mọi ứng dụng.** Ta phải biết dữ liệu mới đã tới container chưa và ứng dụng đọc dữ liệu đó vào thời điểm nào.

## 3. Configs và secrets trong Compose là gì?

Cả hai đều có thể cấp dữ liệu **dưới dạng file** bên trong container nhưng có mục đích khác nhau.

| Thuộc tính | `configs` | `secrets` |
|---|---|---|
| Mục đích | Cấu hình **không nhạy cảm**: web config, feature setting, template | Dữ liệu **nhạy cảm**: password, token, certificate private key |
| Khai báo cấp cao nhất | `configs:` | `secrets:` |
| Cấp quyền cho service | `services.<name>.configs` | `services.<name>.secrets` |
| Đường dẫn mặc định trên Linux | `/<config-name>` | `/run/secrets/<secret-name>` |
| Nguồn thông thường trong Docker Compose | `file`; một số bản hỗ trợ `environment`, `content` | `file` hoặc `environment` |
| Thời điểm ứng dụng dùng nội dung | Phụ thuộc ứng dụng: lúc startup, lúc reload, mỗi request... | Phụ thuộc ứng dụng: lúc startup, khi token cache hết hạn, khi được báo reload... |
| Có tự reload ứng dụng sau khi file đổi? | **Không mặc định** | **Không mặc định** |
| Có thay cho quản trị quyền truy cập? | Không | Không; cần bảo vệ file nguồn, Engine, logs, quyền trong container |

Ví dụ một service web được cấp config và secret:

```yaml
services:
  web:
    image: your-web-image:approved
    configs:
      - web_conf
    secrets:
      - api_key

configs:
  web_conf:
    file: ./config/web.conf

secrets:
  api_key:
    file: ./secrets/api_key.txt
```

Ở Linux container, mặc định `web_conf` thường xuất hiện ở `/web_conf` và `api_key` ở `/run/secrets/api_key`. Ứng dụng chỉ đọc được nếu file tồn tại, user chạy ứng dụng có quyền và ứng dụng được cấu hình đọc đúng đường dẫn.

Ví dụ trên là **mẫu khai báo**, không phải ứng dụng chạy ngay: image `your-web-image:approved` phải tồn tại và có chương trình đọc hai file tương ứng.

### 3.1. Configs/secret khác environment

Biến trong `environment` được cấp như giá trị môi trường lúc tạo container; thay nội dung file `.env` hoặc `compose.yaml` không cập nhật môi trường của container đã tạo. Vì vậy, với thay đổi `environment.API_URL`, cần **recreate container**, không chỉ restart.

Secret/config kiểu file cho phép ứng dụng tự mở file, nhưng không có gì đảm bảo ứng dụng sẽ đọc lại tự động. **File mount được cập nhật** và **runtime đã đọc lại nội dung** là hai việc độc lập.

### 3.2. Configs và secrets trong local Compose khác Docker Swarm

Trong **Docker Compose thông thường** chạy ứng dụng trên Engine, file-backed configs/secrets thường được thực hiện bằng **file mount/bind mount**. Vì vậy kết quả khi cập nhật nguồn có thể phụ thuộc đường dẫn, inode, cách editor ghi file và Docker Desktop/Engine.

Trong **Docker Swarm** với `docker stack deploy`, config/secret là những object được quản lý theo cơ chế khác, về nguyên tắc là **bất biến**; muốn đổi giá trị thường cần tạo object **tên phiên bản mới** rồi cập nhật service để rollout.

**Không nên áp dụng máy móc** một kết luận từ Swarm sang `docker compose up`, hoặc ngược lại. Bài thực hành bên dưới dùng **Docker Compose V2 local với Linux containers** và tệp nguồn `file:`.

## 4. Các thay đổi nào cần reload, restart hay recreate?

Bảng này là công cụ quyết định chính của bài. Trong thực tế cần kiểm tra cả cách triển khai Compose và cơ chế đọc config của ứng dụng.

| Thay đổi | Container có tự nhận thay đổi? | Hành động thường cần | Lý do |
|---|---|---|---|
| Sửa **nội dung** file config đang được mount và container đã thấy nội dung mới | **File có thể đổi; tiến trình chưa chắc đổi** | Validate rồi **reload** nếu app hỗ trợ; nếu không, **restart** | Config thường được app đọc vào bộ nhớ. |
| Sửa file config bằng editor có thao tác **thay tệp/đổi inode**, container vẫn thấy file cũ | **Không bảo đảm** | Kiểm tra mount và **recreate** nếu cần gắn lại source | Bind mount file có thể vẫn trỏ inode cũ. |
| Đổi `source` hoặc `target` của `configs`/`secrets` | **Không** | **Recreate** service | Thay đổi bố cục mount của container. |
| Thêm/xóa quyền cấp `configs`/`secrets` cho service | **Không** | **Recreate** service | Container phải nhận tập file được cấp mới. |
| Đổi `environment` hoặc `env_file` dùng khi tạo container | **Không** | **Recreate** | Restart không tái tạo environment/container specification. |
| Đổi image, `command`, `user`, bind mount hoặc khai báo healthcheck | **Không** | **Recreate** (và build/pull image nếu cần) | Thuộc cấu hình tạo container. |
| Sửa file secret nguồn, container **đã thấy nội dung mới**, app đọc lại mỗi lần sử dụng | Có thể | **Không cần restart** nếu app thực sự đọc động; kiểm chứng | Đọc lại file có thể lấy giá trị mới. |
| Sửa file secret, container thấy mới nhưng app **cache secret lúc startup** | File có thể mới, app còn cũ | Reload nếu app hỗ trợ an toàn; nếu không **restart** | Tiến trình phải nạp lại thông tin xác thực. |
| Sửa secret nhưng file mount bên trong container **chưa thấy mới** | Không | **Recreate** để gắn nguồn mới, sau đó kiểm tra | Restart không nhất thiết gắn lại file đã bị thay thế. |
| Đổi mật khẩu **khởi tạo** PostgreSQL trong file `POSTGRES_PASSWORD_FILE` khi DB đã có data volume | Container có thể nhận file mới, nhưng DB **không tự đổi** | **Thực hiện lệnh đổi password trong DB**, phối hợp update client | Biến khởi tạo thường chỉ dùng khi tạo cluster lần đầu. |
| Sửa cấu hình đã **COPY vào image** lúc build | Không | **Build lại image + recreate** | Không có file mount để đọc từ host. |
| Chỉ sửa file dùng cho CI/test chưa được mount hoặc sử dụng | Không | Chưa cần reload/recreate runtime | Không ảnh hưởng service đang chạy. |

**Phân biệt câu hỏi “cần restart không?” và “cần recreate không?”** Nếu Compose model đã thay đổi, ngay cả restart thành công vẫn có thể tiếp tục chạy container cũ với mount/environment cũ.

### Quy tắc ngắn gọn

- **Đổi thứ gì thuộc cách tạo container?** → cần `up` tạo lại container khi cấu hình đã thay đổi; cân nhắc `--force-recreate` nếu cần chắc chắn.
- **Chỉ đổi nội dung file, container đã thấy file mới và app hỗ trợ reload?** → validate + reload, không nhất thiết recreate.
- **File trong container không thấy mới, hoặc app chỉ đọc lúc startup?** → giải quyết đường đi của file, rồi restart/recreate tùy trường hợp.
- **Đổi bí mật trong dịch vụ stateful?** → cần cả thao tác thay credential trong **hệ thống đích**, không chỉ thay file.

## 5. Phân biệt bốn lệnh vận hành thường bị nhầm

### 5.1. docker compose config --quiet

```bash
docker compose config --quiet
```

Lệnh kiểm tra Compose model theo cú pháp và nhiều ràng buộc cấu hình; **không tạo lại container** và **không yêu cầu ứng dụng reload**. Nó không chứng minh nội dung file mount đang thấy đã mới, hay secret đã được ứng dụng sử dụng.

Không tùy tiện in đầy đủ `docker compose config` trên môi trường có secrets; một số nguồn config và nội suy có thể làm lộ dữ liệu nhạy cảm trong output hoặc log.

### 5.2. docker compose restart SERVICE

```bash
docker compose restart web
```

Lệnh **dừng rồi chạy lại container service hiện tại**; tiến trình bên trong được khởi động lại theo cấu hình container đã được tạo. Đây có thể là cách khiến app đọc lại **file hiện đang được mount**, nếu tiến trình đọc file lúc startup.

Nhưng theo tài liệu Docker, **thay đổi `compose.yaml` không được áp dụng chỉ bằng `restart`**. Ví dụ sửa `environment`, nguồn mount, user hoặc image rồi restart **không thể coi là triển khai cấu hình mới**.

### 5.3. docker compose up -d SERVICE

```bash
docker compose up -d web
```

`up` đối chiếu cấu hình và image với container hiện tại. Nếu cấu hình hoặc image thay đổi, Compose có thể **stop và recreate** container service đó; các named volume vẫn được giữ theo quy tắc thông thường.

**Điểm cần thận trọng:** chỉnh sửa **chỉ byte của file-backed config/secret** có thể không làm Compose xác định rằng service model đã đổi. Vì vậy, **đừng dựa duy nhất vào `up -d` không kèm tùy chọn** để bảo đảm một container được remount sau khi đổi tệp nguồn.

### 5.4. docker compose up -d --force-recreate --no-deps SERVICE

```bash
docker compose up -d --force-recreate --no-deps web
```

- `--force-recreate`: yêu cầu tạo lại container ngay cả khi Compose không phát hiện khác biệt về cấu hình/image.
- `--no-deps`: không khởi động hoặc tác động tới các service phụ thuộc chỉ để triển khai riêng `web`.
- Đây là biện pháp thích hợp khi muốn bảo đảm container mới nhận mount hoặc cấu hình theo Compose model hiện hành.

**Không dùng `--force-recreate` như một phản xạ bất kể gián đoạn.** Tạo lại container có thể gây gián đoạn kết nối, tác động trạng thái trong writable layer và buộc app khởi động lại. Với database, cần backup/điều phối và kiểm tra healthcheck/dữ liệu trước khi thao tác.

### So sánh trực tiếp

| Lệnh | File trong container sẽ đổi? | Tiến trình đọc lại? | Có áp dụng Compose model mới? |
|---|---|---|---|
| `docker compose config --quiet` | **Không tác động** | Không | Chỉ kiểm tra. |
| `docker compose exec web nginx -s reload` | Không thay đổi mount | **Có**, nếu reload thành công và app hỗ trợ | Không. |
| `docker compose restart web` | Không remount theo model mới; file đang mount có thể đã đổi sẵn | **Có**, vì process khởi động lại | **Không**. |
| `docker compose up -d web` | Tùy Compose có recreate hay không | Có nếu container được recreate | **Có khi Compose phát hiện cấu hình/image đổi**. |
| `docker compose up -d --force-recreate --no-deps web` | Container mới nhận mount theo model hiện tại | Có, app chạy lại từ đầu | **Có**, chủ động recreate. |

## 6. Vì sao thay file trên host có thể không cập nhật file mount?

Với local Docker Compose, file-backed config/secret có thể được Engine gắn vào container bằng **single-file bind mount**. Hai cách sửa file có hệ quả khác nhau.

### 6.1. Ghi đè nội dung trên cùng file (in-place write)

Một chương trình mở **cùng file inode**, ghi nội dung mới rồi đóng. Với một file bind mount, container **có thể** đọc được nội dung mới qua đường dẫn đã mount mà không recreate.

Nhưng điều này **không làm ứng dụng tự reload**. Nếu Nginx đã nạp file khi khởi động, bạn vẫn phải validate và ra lệnh reload/restart phù hợp.

### 6.2. Thay thế file bằng file mới (atomic replace/rename)

Nhiều editor, pipeline và công cụ quản lý secret không ghi trực tiếp vào inode cũ: chúng tạo file tạm rồi **rename** để thay file nguồn. Đường dẫn host nhìn như không đổi, nhưng file có thể là inode mới. Single-file bind mount đang hoạt động **có thể tiếp tục trỏ tới inode cũ**.

Kết quả:

```text
Host:      ./config/nginx.conf  → VERSION_2
Container: /etc/nginx/conf.d/default.conf → VERSION_1
```

Trong tình huống này, chỉ chạy `nginx -s reload` không giúp Nginx đọc VERSION_2 nếu container vẫn thấy VERSION_1. **Cần xử lý mount trước**, thường bằng recreate service, rồi mới xác minh ứng dụng.

**Không có bảo đảm phổ quát** rằng mọi Docker Desktop, Linux Engine, filesystem và phiên bản Compose đều phản ứng giống nhau với một thao tác chỉnh sửa file. Cần **quan sát trong container** để quyết định.

### 6.3. Cách phát hiện mà không in secrets

Với config **không nhạy cảm**, có thể so sánh marker/phiên bản tệp:

```bash
docker compose exec web grep CONFIG_VERSION /etc/nginx/conf.d/default.conf
```

Với secret thật, **không in nội dung secret ra terminal hoặc log**. Có thể kiểm tra:

```bash
docker compose exec reader sh -c 'test -r /run/secrets/demo_token && echo secret_file_readable'
```

Với hệ thống thật, nếu cần biết secret đã được xoay đúng, dùng một **version ID không nhạy cảm**, trạng thái từ secret manager hoặc phép thử xác thực có kiểm soát. Hash của secret ít entropy cũng có thể hỗ trợ dò đoán; không xuất hash/độ dài secret thật một cách tùy tiện.

## 7. Bài thực hành: Nginx config và một secret file

Lab này **không có Dockerfile**. Nó dùng Nginx để thấy rõ ba trạng thái:

1. Nội dung file cấu hình ở host.
2. Nội dung file cấu hình đang được mount trong container.
3. Hành vi HTTP của tiến trình Nginx sau khi nạp cấu hình.

Service Alpine thứ hai giúp kiểm tra secret đã được cấp cho đúng service. Lab chỉ dùng dữ liệu demo, **không dùng credential thật**.

### 7.1. Cấu trúc thư mục

Tạo một thư mục thực hành riêng:

```text
compose-config-refresh-lab/
├── compose.yaml
├── config/
│   └── nginx.conf
└── secrets/
    └── demo_token.txt
```

Khi chạy lab, cần Docker Engine hỗ trợ Linux containers, Docker Compose V2, image Nginx/Alpine có thể pull, cổng `18080` host đang trống. Đặt file secret demo ngoài Git hoặc cấu hình `.gitignore` phù hợp; lab không tự tạo file nhạy cảm trên máy khác.

### 7.2. Tạo config Nginx V1

Nội dung `config/nginx.conf`:

```nginx
server {
    listen 80;

    location / {
        default_type text/plain;
        return 200 "CONFIG_VERSION=V1\n";
    }
}
```

Nội dung `secrets/demo_token.txt` chứa đúng một dòng **giả**:

```text
lab-token-one
```

Nếu công cụ ghi file thêm newline, đó cũng là một byte của secret; với credential thật cần kiểm tra định dạng đầu vào mà ứng dụng mong đợi.

### 7.3. Tạo compose.yaml

```yaml
name: config-refresh-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
    configs:
      - source: web_conf
        target: /etc/nginx/conf.d/default.conf

  reader:
    image: alpine:3.21
    command: ["sleep", "3600"]
    secrets:
      - demo_token

configs:
  web_conf:
    file: ./config/nginx.conf

secrets:
  demo_token:
    file: ./secrets/demo_token.txt
```

Giải thích:

- `web_conf` là config được khai báo cấp cao nhất rồi **cấp riêng cho service web**. Chúng ta đặt target là `/etc/nginx/conf.d/default.conf` để Nginx nạp file đó theo cấu hình image.
- `demo_token` được **chỉ cấp cho reader**, mặc định có đường dẫn `/run/secrets/demo_token`. Service `web` không được cấp secret này.
- `reader` giữ tiến trình sống để bạn có thể kiểm tra mount bằng `docker compose exec`. Nó không publish port.
- Không cần khai báo network riêng: Compose sẽ tạo default network của project nếu cần. Tác vụ này không cần kết nối giữa hai service.
- Lab không dùng named volume vì mục đích là reload/recreate config. Trong stack thực tế, database/upload phải có chính sách lưu dữ liệu riêng.

### 7.4. Xác minh Engine và khởi động

Tại thư mục `compose-config-refresh-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose up -d
docker compose ps
```

Các lệnh đầu cho biết **Docker context/Engine** đang nhận yêu cầu. Với Engine từ xa, `127.0.0.1:18080` trong port mapping là loopback của **host Engine**, không nhất thiết là loopback laptop.

Từ host có Engine local:

```bash
curl http://127.0.0.1:18080/
```

Đầu ra HTTP dự kiến:

```text
CONFIG_VERSION=V1
```

Trên Windows PowerShell có thể dùng:

```powershell
(Invoke-WebRequest -Uri 'http://127.0.0.1:18080/').Content
```

Kiểm tra cấu hình Nginx đang thấy trong container:

```bash
docker compose exec web nginx -t
docker compose exec web grep CONFIG_VERSION /etc/nginx/conf.d/default.conf
```

Vì đó là config demo không nhạy cảm, việc in marker `CONFIG_VERSION` là phù hợp. Không thực hiện tương tự đối với secret thật.

### 7.5. Quan sát secret cấp cho đúng service

Kiểm tra file được cấp cho `reader`:

```bash
docker compose exec reader sh -c 'test -r /run/secrets/demo_token && echo secret_file_readable'
```

Kết quả dự kiến:

```text
secret_file_readable
```

Không cần và không nên in nội dung secret. Một service không được liệt kê trong `services.<name>.secrets` **không tự nhận** secret chỉ vì nó được khai báo cấp cao nhất. Nếu cần kiểm tra có mặt/không có mặt trong lab, có thể chạy:

```bash
docker compose exec web sh -c 'if test -e /run/secrets/demo_token; then echo unexpectedly_present; else echo not_granted; fi'
```

Kết quả dự kiến là `not_granted`. Đây là kiểm chứng cấp quyền theo service trong cấu hình lab, **không phải bằng chứng về toàn bộ cơ chế an toàn của host**.

### 7.6. Sửa config sang V2 nhưng chưa reload

Trong `config/nginx.conf` trên máy thực hành, **chỉ thay**:

```nginx
return 200 "CONFIG_VERSION=V1\n";
```

thành:

```nginx
return 200 "CONFIG_VERSION=V2\n";
```

Không sửa `compose.yaml`. Trước khi tác động runtime, quan sát **hai thứ riêng biệt**.

**A — Container có thấy file V2 hay chưa?**

```bash
docker compose exec web grep CONFIG_VERSION /etc/nginx/conf.d/default.conf
```

Kết quả có thể là `CONFIG_VERSION=V2` **hoặc** vẫn `V1`, tùy việc file được cập nhật tại chỗ hay bị thay thế, đặc tính mount và phiên bản Engine/Compose.

**B — Ứng dụng HTTP đã đổi hành vi chưa?**

```bash
curl http://127.0.0.1:18080/
```

Nếu container đã nhìn thấy V2 nhưng Nginx chưa reload, HTTP vẫn có thể trả V1, bởi tiến trình đang dùng cấu hình đã nạp vào bộ nhớ lúc startup.

### 7.7. Nhánh 1: file trong container đã là V2 → validate và reload

Nếu lệnh `grep` cho thấy **V2**, kiểm tra cú pháp Nginx trước:

```bash
docker compose exec web nginx -t
```

Chỉ khi validation thành công mới yêu cầu tiến trình đọc lại:

```bash
docker compose exec web nginx -s reload
```

Kiểm tra:

```bash
curl http://127.0.0.1:18080/
docker compose logs --tail=50 web
```

Kết quả HTTP mong đợi là `CONFIG_VERSION=V2`. Container service **không nhất thiết bị tái tạo**; Nginx hỗ trợ reload theo cơ chế riêng của nó. Nếu reload thất bại, xem lỗi Nginx và giữ phương án rollback config hợp lệ.

**Không dùng lệnh reload của Nginx cho app khác**. PostgreSQL, API framework, reverse proxy, Java server... có giao diện và phạm vi reload khác nhau. Đọc tài liệu của từng ứng dụng và xác định thứ gì được nạp lại.

### 7.8. Nhánh 2: container vẫn thấy V1 → recreate để gắn lại nguồn

Nếu file host đã là V2 nhưng file bên trong container vẫn là V1, `nginx -s reload` **không thể khiến ứng dụng đọc được V2 chưa hiện diện**.

Chạy có kiểm soát:

```bash
docker compose up -d --force-recreate --no-deps web
```

Rồi kiểm tra:

```bash
docker compose exec web grep CONFIG_VERSION /etc/nginx/conf.d/default.conf
docker compose exec web nginx -t
curl http://127.0.0.1:18080/
```

Container mới sẽ được tạo theo model hiện tại và gắn lại nguồn config. Nếu nguồn đúng và hợp lệ, kết quả dự kiến là V2.

**Vì sao không dùng mỗi `restart`?** Restart chạy lại cùng container, không tạo lại tập mount theo tệp Compose mới và không phải biện pháp chắc chắn để gắn file khác inode.

**Vì sao không chỉ dùng `up -d web`?** Khi chỉ nội dung file host đổi, Compose không bảo đảm phát hiện thay đổi đó như một khác biệt container spec. `--force-recreate` là cách chủ động yêu cầu tạo lại khi cần remount.

### 7.9. Kiểm tra metadata Mounts khi cần

Trong lúc `web` đang chạy, trên Bash/Zsh:

```bash
docker inspect "$(docker compose ps -q web)" \
  --format '{{range .Mounts}}{{println .Type .Source .Destination}}{{end}}'
```

Kết quả tùy Engine; với file-backed config trong local Compose có thể thấy mount kiểu `bind` trỏ tới nguồn config và target Nginx. Điều cần đọc là **kiểu mount, đường dẫn nguồn và đích**.

Với PowerShell, có thể lấy container ID từ:

```powershell
$id = docker compose ps -q web
docker inspect $id --format '{{json .Mounts}}'
```

**Không chia sẻ toàn bộ metadata/đường dẫn host nhạy cảm** nếu môi trường thật chứa thông tin nội bộ hoặc secret source.

### 7.10. Thử xoay secret demo và chọn cách cập nhật

Thay nội dung `secrets/demo_token.txt` bằng một **chuỗi demo khác**, không dùng token production. Sau đó:

1. Kiểm tra file nguồn trên host đã thay đổi nhưng **không hiển thị giá trị nếu đó là secret thật**.
2. Kiểm tra reader vẫn đọc được file bằng `test -r`. Trong lab, có thể quan sát version/marker **không nhạy cảm** do bạn tự định nghĩa cho việc kiểm thử, thay vì in token.
3. Nếu reader hoặc ứng dụng thật **đã đọc lại file mới**, có thể không cần recreate; nếu ứng dụng cache token khi startup, thực hiện reload/restart theo tài liệu ứng dụng.
4. Nếu không bảo đảm file mount đã theo thay đổi hoặc có cơ chế atomic replace, recreate `reader`:

```bash
docker compose up -d --force-recreate --no-deps reader
```

5. Xác minh lại mount/readability và **kiểm thử xác thực nghiệp vụ** nếu đó là token thật, theo quy trình không để lộ credential.

Trong lab, `reader` chỉ chạy `sleep`, không tiêu thụ token trong mã ứng dụng. Vì vậy lab này minh họa **file delivery**, chứ không khẳng định token đã được một ứng dụng nào đó chấp nhận sau rotation.

### 7.11. Dọn lab an toàn

```bash
docker compose down
```

Lab không tạo named volume. Với hệ thống có PostgreSQL hoặc volume dữ liệu, `down` thông thường giữ named volume; `down -v` có thể xóa dữ liệu. **Không dùng `down -v` để khắc phục lỗi config hoặc secret chưa reload.**

## 8. Quyết định rollout khi thay đổi cấu hình của nhiều service

Một thay đổi có thể ảnh hưởng nhiều service nhưng không phải service nào cũng cần recreate.

### 8.1. Cấu hình Nginx không nhạy cảm

Giả sử nhiều reverse proxy dùng cùng cấu hình:

- Nếu file mới **đã xuất hiện** ở từng container và Nginx hỗ trợ reload: validate và reload từng instance có kiểm soát.
- Nếu file chưa hiện diện, đường dẫn mount đổi, hoặc cần đổi image: recreate từng instance.
- Kiểm tra trạng thái kết nối/healthcheck sau từng lượt; tránh reload toàn bộ khi chưa xác minh cấu hình.
- Với config triển khai dưới dạng object immutable (ví dụ Swarm), phát hành config version mới và cập nhật service thay vì sửa object cũ.

### 8.2. API dùng token/certificate

Ứng dụng có thể có một trong ba kiểu:

1. **Đọc secret theo từng yêu cầu**: nếu file được cập nhật đúng và app mở lại file, lần yêu cầu sau có thể dùng secret mới. Vẫn cần test đầu-cuối.
2. **Giữ token trong bộ nhớ**: reload cơ chế auth/certificate của app nếu được hỗ trợ; nếu không, restart process.
3. **Đọc secret từ environment lúc container tạo**: cập nhật secret file **không thay environment**; thay môi trường qua Compose rồi recreate.

Đối với TLS certificate, nhiều reverse proxy có cơ chế reload certificate mà không cần dừng container; số khác cần restart. Đừng giả định chỉ vì chứng chỉ nằm ở file, mọi phiên TLS đang mở sẽ tự chuyển sang chứng chỉ mới.

### 8.3. Database dùng mật khẩu khởi tạo

PostgreSQL image có thể dùng:

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

secrets:
  db_password:
    file: ./secrets/db_password.txt

volumes:
  db_data: {}
```

Khi volume `db_data` đã chứa cluster PostgreSQL được khởi tạo, việc thay file `secrets/db_password.txt` rồi recreate container **không tự chạy lại quá trình đặt mật khẩu khởi tạo**. Nếu client dùng mật khẩu mới nhưng database vẫn giữ mật khẩu cũ, kết nối sẽ lỗi.

Quy trình luân chuyển mật khẩu cần kế hoạch riêng:

1. Xác nhận backup/khả năng khôi phục và quyền quản trị database.
2. Đổi mật khẩu vai trò trong PostgreSQL bằng **cơ chế DB chính thức** và quyền phù hợp.
3. Cập nhật secret của các **client/service tiêu thụ**; chọn reload/restart/recreate theo cách từng client đọc secret.
4. Kiểm thử xác thực mới, loại bỏ credential cũ theo chính sách, quan sát logs và healthcheck.
5. Không xóa `db_data` hoặc chạy `down -v` chỉ để “khởi tạo lại mật khẩu”.

**Healthcheck `pg_isready` chỉ đánh giá trạng thái sẵn sàng kết nối ở mức cơ bản**, không chứng minh token/mật khẩu ứng dụng đã luân chuyển đúng.

## 9. Khi cần version hóa config/secret

Với hệ thống yêu cầu rollout có thể kiểm toán hoặc backend cấp config/secret bất biến, nên sử dụng **định danh phiên bản**.

Ví dụ mô hình ý tưởng:

```yaml
services:
  gateway:
    image: your-gateway-image:approved
    configs:
      - source: gateway_conf_v2
        target: /etc/gateway/config.yaml

configs:
  gateway_conf_v2:
    file: ./config/gateway-v2.yaml
```

Thay khóa config được cấp cho service hoặc thay `source`/`target` trong model là một **thay đổi cấu hình container**, nên cần triển khai container mới. Trong Docker Compose local, cách này giúp rõ nguồn và rollback; trong Swarm, versioning cũng là cách phổ biến để thay object immutable.

Ưu điểm:

- Biết container dùng version cấu hình nào.
- Có thể giữ version cũ để rollback có kiểm soát.
- Tránh đặt cược vào cách editor ghi đè file và hành vi bind mount.
- Làm rõ kế hoạch rollout theo service hoặc nhóm service.

Nhược điểm: cần quản lý vòng đời file/object cũ, quyền truy cập, version của ứng dụng và quy trình cleanup. **Không đưa nội dung secret vào tên version** hoặc log; tên `secret_v2` không bảo đảm giá trị phía sau đã an toàn.

### Một mẫu “triển khai không đoán mò”

```text
Chuẩn bị file/config mới và backup
      ↓
Validate cú pháp + quyền truy cập
      ↓
Chọn reload nếu app hỗ trợ VÀ container thấy file mới
      ↓
Nếu nguồn mount/model đổi: recreate container có kiểm soát
      ↓
Kiểm tra service healthy và nghiệp vụ thật
      ↓
Theo dõi, rollback nếu cần
```

## 10. Giới hạn về uid, gid, mode và an toàn secrets

### 10.1. Cú pháp cấp quyền tệp

Compose có long syntax, ví dụ:

```yaml
services:
  app:
    image: your-app-image:approved
    secrets:
      - source: api_token
        target: service_token
        uid: "10001"
        gid: "10001"
        mode: 0400

secrets:
  api_token:
    file: ./secrets/api_token.txt
```

Về mô hình, các trường `uid`, `gid`, `mode` mô tả owner/permission của file secret. Nhưng với Docker Compose local, **file-backed secret thường là bind mount**; tài liệu Docker nêu rằng một số thuộc tính `uid`, `gid`, `mode` **không được áp dụng** cho nguồn `file:` theo cách người dùng có thể kỳ vọng. Đây là trường hợp quan trọng khi app chạy `user: "10001:10001"`.

Do đó:

- Không coi `mode: 0400` là bằng chứng đủ rằng file thật đã có permission đúng.
- Kiểm tra **user runtime và quyền đọc thực tế trong container**.
- Kiểm tra owner/mode/ACL của file nguồn trên host hoặc quy trình cấp secret.
- Với `secrets.environment`, khả năng hỗ trợ đặt quyền khác file-backed secrets; hãy dựa vào phiên bản Compose/Engine và kiểm chứng.
- Không nới quyền file thành `0777` hoặc cấp root vô điều kiện chỉ để khắc phục lỗi đọc token.

### 10.2. Không coi secret là “biến môi trường được che giấu”

`secrets` giúp giới hạn service được cấp file, nhưng không tự biến file nguồn thành hệ thống mã hóa/rotation/kiểm toán hoàn chỉnh. Một file plaintext lưu trên host vẫn cần chính sách file permission, backup, quyền truy cập và secret manager phù hợp.

Tránh:

- Đặt mật khẩu thật trong `Dockerfile ARG/ENV` hoặc commit tệp `secrets/*.txt` lên Git.
- Đưa password vào `echo`, `docker compose config` output hay log debug.
- Dùng `cat /run/secrets/...` trên production để “kiểm tra”.
- Giả định `docker compose restart` tự thay đổi quyền file, mount target hoặc rotate credential.
- Giả định `external: true` nghĩa là secret có thể được tạo tự động; phải biết backend/đối tượng bên ngoài do ai quản lý.

### 10.3. Trình tự xử lý khi secret không đọc được

| Triệu chứng | Giả thuyết | Bước xác minh |
|---|---|---|
| `/run/secrets/api_token` không tồn tại | Service chưa được cấp secret; sai target; container chưa recreate | Đối chiếu `services.app.secrets`, model hiện tại, container mounts. |
| File tồn tại nhưng `Permission denied` | User runtime không có quyền; file-backed bind mount giữ ownership/mode của nguồn | Kiểm tra `id`, quyền tệp và chính sách cấp secret, không in nội dung. |
| File mount vẫn có version cũ | Nguồn bị thay inode; container còn mount file cũ | Recreate và xác minh nguồn/target. |
| File mới nhưng auth vẫn lỗi | App cache token; server chưa chấp nhận credential mới | Reload/restart app, kiểm tra quy trình rotate server-side. |
| Container recreate nhưng DB password cũ vẫn hiệu lực | Password khởi tạo không được thay bởi file mới | Đổi credential trong DB chính thức; cập nhật client. |
| Log chứa secret | App hoặc công cụ debug in nội dung | Ngừng chia sẻ, xử lý lộ lọt và rotate theo quy trình bảo mật. |

## 11. Kiểm chứng phiên bản hiệu lực sau thay đổi

**Một kiểm tra chỉ nói “container đang chạy” là chưa đủ.** Sau khi reload/recreate, cần đánh giá từ thấp lên cao:

### 11.1. Container/mount layer

```bash
docker compose config --quiet
docker compose ps
docker compose logs --tail=50 web
```

Xác minh đúng Docker Engine/context và project; khi tạo lại container, container ID có thể đổi, trong khi named volume dùng để giữ dữ liệu vẫn tiếp tục tồn tại.

### 11.2. Application layer

Với Nginx lab:

```bash
docker compose exec web nginx -t
curl http://127.0.0.1:18080/
```

Đầu ra HTTP có `CONFIG_VERSION=V2` mới cho thấy **ứng dụng đã áp dụng** version theo ví dụ. Việc file trong container đã V2 nhưng HTTP còn V1 nghĩa là có thể cần reload.

### 11.3. Dependency/healthcheck layer

Với API và database:

- Kiểm tra `healthcheck` đã healthy nhưng đừng đồng nhất healthy với đã đọc secret mới.
- Chạy request nghiệp vụ hoặc kết nối thử **bằng credential mới qua kênh an toàn**.
- Theo dõi lỗi xác thực giữa các service trong network Compose.
- Nếu app có nhiều replica, đảm bảo **mọi replica** đã nhận version đúng.
- Có phương án rollback với file/config version trước, nhưng không rollback mù quáng một thay đổi mật khẩu đã được server-side áp dụng.

### 11.4. Không xóa volume để triển khai config

`docker compose down -v` có thể xóa named volume của PostgreSQL/cache. Việc thay config/secret **không yêu cầu xóa database**. Với container bị recreate, named volumes thường được giữ và gắn lại theo project. Chỉ xóa volume khi người chịu trách nhiệm dữ liệu xác nhận có chủ đích và backup hợp lệ.

## 12. Bảng chẩn đoán nhanh

| Hiện tượng | Nguyên nhân có thể | Hành động |
|---|---|---|
| Host file V2, container file V1 | Single-file mount giữ file cũ sau atomic replace, hoặc sai source/context | Kiểm tra mount; chủ động recreate service. |
| Container file V2, Nginx vẫn V1 | Tiến trình chưa reload | `nginx -t` rồi `nginx -s reload`, kiểm tra HTTP/log. |
| Đổi `configs.target` nhưng restart không có hiệu lực | Restart không cập nhật container spec | `docker compose up -d --force-recreate --no-deps SERVICE`. |
| Đổi `environment` trong Compose, container vẫn giá trị cũ | Container chưa recreate | `docker compose up -d SERVICE`; force recreate nếu cần. |
| `docker compose up -d` chạy không báo đổi container sau khi sửa byte file | File content không nhất thiết làm model thay đổi | Kiểm tra file/mount rồi chọn reload hoặc force recreate. |
| App có config mới nhưng trả lỗi cú pháp | Config invalid hoặc lỗi parse nghiệp vụ | Validate, rollback file hợp lệ, reload/recreate theo quy trình. |
| Secret file readable nhưng app vẫn auth với token cũ | App cache token hoặc backend chưa đổi | Xác minh app và server-side rotation; reload/restart đúng lúc. |
| Secret không hiện ở service | Thiếu `services.<name>.secrets` hoặc target sai | Cấp quyền trong model, recreate service. |
| Secret mode/uid không như YAML kỳ vọng | File-backed local Compose không remap như backend khác | Kiểm tra permissions/ownership thực tế. |
| PostgreSQL vẫn mật khẩu cũ sau recreate | DB đã khởi tạo từ named volume | Đổi password trong DB, cập nhật clients. |
| API đổi image nhưng vẫn thực thi code cũ | Chưa build/pull image hoặc chưa recreate | Build/pull rồi `up -d` để áp dụng. |
| Reload thành công nhưng healthcheck fail | Config runtime/port/network/backend sai | Kiểm tra logs, endpoint, config validation và rollback. |

## 13. Checklist ra quyết định trước mỗi lần thay config/secret

1. **Thay đổi gì?** Byte trong file, tên nguồn, target, quyền cấp service, image, environment hay DB credential thực tế?
2. **Nguồn mới đã tới Docker Engine đích chưa?** Kiểm tra context/host và file nguồn.
3. **Container có nhìn thấy file mới không?** Với config public dùng marker/version; với secret chỉ kiểm tra an toàn, không in dữ liệu.
4. **App dùng file thế nào?** Đọc mỗi request, cache lúc startup hay có API reload?
5. **Có thay đổi Compose model không?** Nếu có, chọn **recreate** thay vì chỉ restart.
6. **Có sẵn lệnh validate/reload an toàn không?** Ví dụ `nginx -t` và `nginx -s reload`.
7. **Nếu bắt buộc recreate, mức gián đoạn và dữ liệu nào bị ảnh hưởng?** Kiểm tra replicas, connection draining, backup và named volumes.
8. **Thay secret server-side chưa?** Với DB, API keys và certificate, cần thiết kế thứ tự xoay credential, có thể có thời gian chuyển tiếp.
9. **Xác minh bằng hiệu ứng nghiệp vụ** thay vì chỉ nhìn file hoặc `ps`.
10. **Giữ rollback và bảo vệ secrets**; không dùng `down -v` hoặc in token để debug.

## 14. Bài tập tự kiểm tra

### Câu 1 — Sửa file trong container nhưng HTTP chưa đổi

Một file Nginx `default.conf` đã hiển thị marker V2 khi đọc từ container, nhưng HTTP vẫn trả V1. Compose model không đổi. Cách xử lý trước tiên là gì?

**Đáp án:** Chạy `nginx -t` để xác thực cấu hình, sau đó `nginx -s reload` nếu app hỗ trợ, rồi kiểm tra response/log. Không cần xóa volume hoặc recreate nếu reload đủ và không có vấn đề khác.

### Câu 2 — Vì sao reload không có tác dụng?

Bạn sửa file trên host thành V2, nhưng `docker compose exec web grep ...` vẫn thấy V1. Chạy `nginx -s reload` có giúp đọc V2 không?

**Đáp án:** Không, vì Nginx chỉ đọc file **mà container đang nhìn thấy**. Cần kiểm tra mount source/target, atomic replacement, Engine/context; khi phù hợp dùng `docker compose up -d --force-recreate --no-deps web` để gắn lại nguồn file.

### Câu 3 — Restart có áp dụng cấu hình YAML mới không?

Bạn thay `services.api.environment.API_MODE` trong `compose.yaml` từ `development` thành `production` rồi chạy `docker compose restart api`. Có thể kết luận app nhận giá trị mới không?

**Đáp án:** Không. `restart` không tái tạo container với environment mới. Cần `docker compose up -d api` để Compose đánh giá thay đổi và recreate, hoặc force recreate khi cần chắc chắn.

### Câu 4 — Cập nhật quyền cấp secret

Ban đầu service `worker` không có `secrets`. Bạn thêm `secrets: [api_token]` vào service rồi chỉ gọi `docker compose exec worker ...`. Vì sao file có thể vẫn không tồn tại?

**Đáp án:** File secret được cấp khi **container được tạo** theo model. Container cũ chưa có mount đó. Cần recreate service, sau đó kiểm tra file/readability.

### Câu 5 — Thay password PostgreSQL

`POSTGRES_PASSWORD_FILE` trỏ đến file mới, container database cũng đã được recreate, nhưng user `app` vẫn có password cũ trong DB. Bước còn thiếu?

**Đáp án:** Thay credential **bên trong PostgreSQL** theo quy trình DB. Với data volume đã khởi tạo, biến password initialization không tự sửa password cũ. Sau đó phối hợp cập nhật các client và kiểm tra auth.

### Câu 6 — Nginx reload khác recreate thế nào?

Nêu một trường hợp dùng reload và một trường hợp nên recreate.

**Đáp án:** Khi file config mới đã hiện trong container và Nginx hỗ trợ reload, validate + reload là đủ. Khi đổi config source/target trong Compose hoặc file mount còn trỏ tới nội dung cũ, cần recreate để container nhận mount mới.

### Câu 7 — Vì sao up -d chưa đủ đảm bảo?

Bạn chỉ sửa **nội dung** của file config được khai báo bằng `file:`, không sửa YAML. Vì sao `docker compose up -d` không phải bảo đảm chắc chắn file đã được remount?

**Đáp án:** Việc nội dung file nguồn đổi không nhất thiết được Compose xem là thay đổi container specification; nếu chưa recreate, single-file bind mount có thể còn trỏ file cũ. Phải kiểm tra file trong container rồi quyết định reload/recreate; dùng `--force-recreate` nếu cần đảm bảo mount mới.

### Câu 8 — Quyền tệp secret

Một service chạy UID 10001, YAML dùng `mode: 0400` cho file-backed secret, nhưng tiến trình báo permission denied. Có nên cho rằng Compose chắc chắn đã áp dụng quyền đúng không?

**Đáp án:** Không. Với source `file:`, local Compose có thể dùng bind mount và không áp dụng `uid/gid/mode` như mong đợi. Kiểm tra user runtime, quyền nguồn, cách mount và tài liệu phiên bản; không mở quyền rộng bừa bãi.

---

## Tài liệu tham khảo

- [Docker Docs — Compose configs](https://docs.docker.com/reference/compose-file/configs/)
- [Docker Docs — Compose secrets](https://docs.docker.com/reference/compose-file/secrets/)
- [Docker Docs — Secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Compose service configs, secrets và uid/gid/mode](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — docker compose up và --force-recreate](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose restart và giới hạn cấu hình](https://docs.docker.com/reference/cli/docker/compose/restart/)
- [Docker Docs — Compose Watch với sync+restart](https://docs.docker.com/compose/how-tos/file-watch/)
- [Docker Docs — Swarm configs và versioning](https://docs.docker.com/engine/swarm/configs/)
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)

**Ghi nhớ:** để biết một thay đổi config/secret cần **reload, restart hay recreate**, hãy trả lời ba câu hỏi theo đúng thứ tự: **file nguồn mới đã có ở nơi triển khai chưa; container có nhìn thấy nội dung mới không; ứng dụng đã nạp lại giá trị đó chưa?** Chỉ sửa nội dung file và app hỗ trợ reload có thể chỉ cần validate + reload; đổi mount/environment/image cần recreate; secret rotation có thể còn đòi hỏi thay credential ở server-side. Luôn xác minh hiệu lực thực tế và giữ named volumes an toàn, không dùng `down -v` để xử lý lỗi nạp cấu hình.
