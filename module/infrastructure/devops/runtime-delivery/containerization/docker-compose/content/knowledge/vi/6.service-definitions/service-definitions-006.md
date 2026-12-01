# Thiết lập labels, stdin_open và tty đúng mục đích trong Docker Compose

Khi khai báo một service trong `compose.yaml`, ba thuộc tính `labels`, `stdin_open` và `tty` thường dễ bị đặt theo thói quen mà không hiểu chúng giải quyết vấn đề gì. Thực tế, **`labels` gắn metadata cho container**, còn **`stdin_open` và `tty` điều chỉnh cách container nhận đầu vào và cung cấp terminal**. Chúng không quyết định image, network, volume hoặc khả năng sẵn sàng của ứng dụng.

Bài học thuộc chương **Khai báo service** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là chọn đúng các thuộc tính này khi dựng stack phát triển, kiểm thử tích hợp và vận hành nhiều container: service web chạy nền cần dễ quản lý, service hỗ trợ debug cần tương tác, còn cấu hình phải kiểm tra và tái tạo được.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `labels` là metadata key–value của container, phân biệt với biến môi trường và các loại label khác.
2. Viết `labels` theo dạng mapping hoặc danh sách `key=value`, đặt tên khóa và giá trị rõ ràng.
3. Phân biệt `stdin_open: true` với `tty: true`, biết khi nào dùng từng thuộc tính và khi nào nên bỏ qua cả hai.
4. Giải thích vì sao `docker compose exec`, `run`, `attach` và `up -d` có hành vi tương tác khác nhau.
5. Dùng `docker compose config` và `docker inspect` để kiểm tra cấu hình khai báo lẫn thuộc tính thực tế của container.
6. Tránh các lỗi ảnh hưởng log, tự động hóa CI, bảo mật metadata và vòng đời service.

**Điều kiện thực hành:** máy đã có Docker Engine/Docker Desktop với Docker Compose plugin; lệnh `docker compose version` chạy được và daemon đang hoạt động. Ví dụ cần tải các image `nginx:stable-alpine` và `alpine:3.20` nếu chưa có trong máy.

## 2. labels: metadata mô tả container để công cụ nhận diện

Một Docker label là một cặp **khóa–giá trị** gắn với tài nguyên Docker. Trong service Compose, thuộc tính `labels` thường dùng để gắn nhãn cho **container được tạo từ service đó**.

Ví dụ:

```yaml
services:
  web:
    image: nginx:stable-alpine
    labels:
      org.example.compose.owner: "platform-team"
      org.example.compose.role: "frontend"
      org.example.compose.environment: "development"
```

Ở đây:

- `web` là **tên service**.
- `labels` là **thuộc tính Compose bên trong service**.
- `org.example.compose.owner` là **khóa label do nhóm tự định nghĩa**.
- `"platform-team"` là **giá trị label**.
- Container được tạo từ service `web` nhận các label này trong metadata Docker.

Một số tình huống sử dụng phù hợp:

| Tình huống | Ví dụ nhãn | Ai sử dụng nhãn? |
| --- | --- | --- |
| Phân loại container | `org.example.compose.role=frontend` | Script kiểm kê hoặc công cụ quan sát Docker |
| Ghi nhận nhóm quản lý | `org.example.compose.owner=platform-team` | Công cụ inventory, quy trình vận hành |
| Đánh dấu môi trường | `org.example.compose.environment=development` | Automation kiểm tra hoặc công cụ lọc container |
| Bật cấu hình cho công cụ đọc label | Các label mà reverse proxy/monitoring quy định | **Chỉ** công cụ được cấu hình đọc và hiểu đúng các label đó |

**Label tự nó không bật chức năng.** Gắn nhãn `role=frontend` không tạo cổng HTTP; gắn nhãn `environment=production` không tự tăng quyền, đổi tài nguyên hay bật bảo mật. Tác dụng thực tế đến từ **công cụ khác sử dụng metadata**.

### 2.1. Hai cú pháp được hỗ trợ

**Dạng mapping** — dễ đọc và sửa:

```yaml
services:
  web:
    image: nginx:stable-alpine
    labels:
      org.example.compose.role: "frontend"
      org.example.compose.owner: "platform-team"
      org.example.compose.enabled: "true"
```

**Dạng danh sách chuỗi `key=value`** — hữu ích khi sinh cấu hình từ công cụ khác:

```yaml
services:
  web:
    image: nginx:stable-alpine
    labels:
      - "org.example.compose.role=frontend"
      - "org.example.compose.owner=platform-team"
      - "org.example.compose.enabled=true"
```

Hai cách trên biểu diễn cùng tập nhãn. Trong một service, nên chọn **một cách nhất quán**, tránh khai báo trùng khóa làm người đọc khó xác định giá trị cuối cùng.

Khóa label nên mang **namespace** mô tả tổ chức/dự án, thường theo kiểu tên miền đảo ngược như `org.example.compose.role` để hạn chế va chạm. Chuỗi `org.example` chỉ là namespace minh họa, nhóm thực tế có thể chọn tên miền do mình quản lý. Đặt giá trị thành chuỗi có dấu nháy, đặc biệt với `"true"`, `"8080"` hoặc những nội dung mà YAML có thể tự hiểu thành kiểu dữ liệu khác.

### 2.2. Labels không phải môi trường container

So sánh:

```yaml
services:
  api:
    image: busybox:1.36
    command: ["sh", "-c", "echo APP_MODE=$APP_MODE"]
    environment:
      APP_MODE: development
    labels:
      org.example.compose.mode: "development"
```

- `environment.APP_MODE` cung cấp biến môi trường cho **tiến trình trong container**.
- `labels.org.example.compose.mode` đưa metadata vào **Docker Engine** để công cụ bên ngoài kiểm tra.
- Container **không tự nhận** label dưới dạng biến môi trường; muốn ứng dụng dùng giá trị thì khai báo đúng kênh cấu hình của ứng dụng.

Cả biến môi trường lẫn labels đều **không phải nơi lưu secrets an toàn**. Những người/công cụ có quyền đọc Docker API hoặc xem cấu hình có thể thấy labels. Không ghi mật khẩu, token, khóa API hoặc dữ liệu nhạy cảm vào label. Với stack thực tế, hãy sử dụng cách quản lý secrets phù hợp và hạn chế quyền truy cập Docker.

### 2.3. Phân biệt labels ở các tầng

| Vị trí trong YAML | Đối tượng/ý nghĩa chính |
| --- | --- |
| `services.web.labels` | Label được gắn cho **container** của service `web` |
| `services.web.build.labels` | Label của **image được build** từ Dockerfile/context |
| `services.web.deploy.labels` | Label cho **service ở tầng triển khai/orchestration** khi nền tảng triển khai hỗ trợ |
| `volumes.data.labels` | Label cho **volume** được khai báo |
| `networks.backend.labels` | Label cho **network** được khai báo |

Phân biệt này rất quan trọng khi một reverse proxy hoặc công cụ giám sát tìm nhãn trên **container**. Đưa nhãn vào `build.labels` hoặc `deploy.labels` có thể khiến công cụ đang đọc container không thấy nhãn đúng nơi mong đợi.

Compose cũng tự tạo nhiều label quản lý với tiền tố `com.docker.compose.*`, chẳng hạn thông tin project và service. Tiền tố `com.docker.compose` được Compose dành riêng; **không dùng tiền tố đó cho nhãn tự định nghĩa**.

## 3. stdin_open: giữ luồng chuẩn đầu vào mở

Khai báo:

```yaml
services:
  toolbox:
    image: alpine:3.20
    stdin_open: true
```

`stdin_open: true` yêu cầu Docker **giữ STDIN mở cho container** (tương ứng ý tưởng của `docker run -i`). STDIN là **luồng dữ liệu đầu vào chuẩn** mà một tiến trình có thể đọc, ví dụ lệnh chờ người dùng nhập văn bản.

Một số ví dụ phù hợp:

- Chạy một trình thông dịch/REPL cần liên tục nhận câu lệnh.
- Thực hành tương tác với tiến trình chính khi chủ động `attach` vào container.
- Một công cụ nội bộ thực sự đọc dữ liệu qua STDIN thay vì tham số, file hay network.

**Không nên bật chỉ vì container chạy bằng Docker Compose.** Một API HTTP, Nginx, PostgreSQL, worker hàng đợi hay job chỉ đọc file thường không cần STDIN mở. Với service như thế, bỏ `stdin_open` là cách khai báo ngắn gọn, đúng mục đích.

Lưu ý: bật `stdin_open` **không tự tạo một terminal** và không tự khiến người đang gọi `docker compose up -d` được nhập dữ liệu. Nó chỉ điều chỉnh luồng STDIN của container; sự tương tác còn phụ thuộc vào lệnh vận hành và tiến trình đang chạy.

## 4. tty: cấp một pseudo-terminal

Khai báo:

```yaml
services:
  toolbox:
    image: alpine:3.20
    tty: true
```

`tty: true` yêu cầu Docker cấp một **pseudo-TTY (terminal giả)** cho container (tương ứng ý tưởng của `docker run -t`). Một số chương trình kiểm tra liệu mình có đang chạy trong terminal để quyết định cách hiển thị prompt, màu sắc hoặc xử lý đầu vào.

**TTY khác STDIN**:

- STDIN là **kênh đầu vào** cho tiến trình.
- TTY là **môi trường thiết bị terminal** để tiến trình tương tác theo cách của terminal.
- Nhiều chương trình tương tác cần **cả hai**, nhưng hai cờ giải quyết hai việc riêng.

Bật `tty` có thể thay đổi cách gom stdout/stderr và định dạng/đệm log của ứng dụng. Do đó với server chạy nền hoặc pipeline cần log dễ phân tích, chỉ bật khi chương trình **thật sự đòi hỏi terminal**.

### 4.1. Bảng quyết định bốn tổ hợp

| `stdin_open` | `tty` | Hành vi cơ bản | Khi phù hợp |
| --- | --- | --- | --- |
| Không khai báo/`false` | Không khai báo/`false` | Không yêu cầu giữ STDIN mở hoặc cấp TTY | **Mặc định** cho web, API, database, worker, job chạy nền |
| `true` | `false` | Giữ STDIN mở nhưng không cấp pseudo-terminal | Tiến trình cần dữ liệu dạng luồng vào STDIN, không cần giao diện terminal |
| `false` | `true` | Có pseudo-terminal nhưng không yêu cầu giữ STDIN mở | Trường hợp chuyên biệt cần terminal cho hiển thị; không phù hợp với shell cần nhập liên tục |
| `true` | `true` | Có STDIN mở và pseudo-terminal | Shell tương tác, REPL, tiện ích debug dùng chủ động |

Bảng mô tả **cấu hình container**, không bảo đảm chương trình sẽ hoạt động tương tác chỉ bằng việc bật cờ. Ví dụ một process không đọc STDIN vẫn không phản ứng với phím bấm; một container chạy `up -d` vẫn tách khỏi terminal gọi lệnh.

**Nguyên tắc:** Với service thường trực, ưu tiên **bỏ cả hai thuộc tính**. Chỉ thêm `stdin_open: true` và/hoặc `tty: true` khi có lý do cụ thể từ tiến trình mà service chạy.

## 5. up, run, exec và attach: không dùng thay nhau

Các lệnh Compose liên quan đến tương tác nhưng vận hành khác nhau:

| Lệnh | Tạo/chạy tiến trình nào? | Liên quan đến `stdin_open` và `tty` |
| --- | --- | --- |
| `docker compose up -d` | Khởi chạy service theo cấu hình, ở chế độ nền | Cờ được lưu trong cấu hình container nhưng terminal gọi lệnh **không gắn vào** container |
| `docker compose run --rm toolbox` | Tạo **container một lần** từ cấu hình service `toolbox` | Phù hợp để khởi chạy tool tương tác; luồng và TTY thực tế còn chịu tác động của tùy chọn CLI/môi trường terminal |
| `docker compose exec web sh` | Chạy **tiến trình mới** `sh` trong container đang chạy của `web` | Phiên `exec` có cơ chế tương tác/TTY riêng; **không bắt buộc** service `web` đặt `stdin_open: true`, `tty: true` |
| `docker compose attach toolbox` | Gắn terminal vào **tiến trình chính** của container thuộc service đang chạy | Hữu ích khi tiến trình chính thực sự đọc STDIN; khác với `exec` vì không tạo shell mới |
| `docker compose exec -T web ...` | Chạy lệnh trong container và **tắt cấp TTY cho phiên exec** | Hợp với script/CI không có terminal tương tác |

Ví dụ, để xem nội dung tệp trong một container Nginx đang chạy:

```bash
docker compose exec web sh
```

Lệnh này có thể mở shell trong container dù service `web` **không** cấu hình `stdin_open` hay `tty`. Khi `exit` khỏi shell mới, tiến trình Nginx chính vẫn có thể tiếp tục chạy.

Ngược lại, nếu bạn dùng `attach` vào chính shell là tiến trình chính rồi nhập `exit`, container đó có thể dừng vì tiến trình chính kết thúc. Đây là lý do nên chọn `exec` để kiểm tra một service đang phục vụ traffic và chọn `run --rm` để dùng công cụ tạm thời.

**Trong CI không có terminal tương tác**, dùng chế độ không TTY với `-T` khi gọi `run` hoặc `exec`. Không đưa `tty: true` vào mọi service chỉ để tránh báo lỗi từ một lệnh vốn cần được chạy không tương tác.

## 6. Thực hành đầy đủ: web chạy nền và toolbox tương tác

Mục tiêu: có một Nginx chạy như **service thông thường**, dùng `labels` để đánh dấu vai trò, và một container `toolbox` chỉ chạy khi chủ động gọi để thực hành `stdin_open`/`tty`.

Tạo thư mục `labels-tty-lab`, trong đó lưu đúng một tệp `compose.yaml` sau:

```yaml
name: labels-tty-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    labels:
      org.example.compose.role: "web"
      org.example.compose.owner: "devops-practice"
      org.example.compose.environment: "local"

  toolbox:
    image: alpine:3.20
    command: ["/bin/sh"]
    stdin_open: true
    tty: true
    profiles:
      - tools
    labels:
      org.example.compose.role: "interactive-tool"
      org.example.compose.owner: "devops-practice"
```

### 6.1. Vì sao hai service được khai báo khác nhau?

**Service `web`:**

- Dùng image Nginx, mở cổng HTTP `80` của container qua loopback host `8080`.
- Có ba label để tiện phân loại và kiểm tra container.
- **Không** đặt `stdin_open` hoặc `tty` vì Nginx phục vụ HTTP, không cần terminal để vận hành.

**Service `toolbox`:**

- Dùng image Alpine có shell `/bin/sh`.
- Bật `stdin_open: true` và `tty: true` vì mục đích là **nhập lệnh tương tác**.
- `profiles: [tools]` khiến `docker compose up -d` thông thường **không khởi chạy toolbox** khi profile chưa được bật; gọi trực tiếp `docker compose run toolbox` vẫn chọn được service này.
- Không khai báo `ports` vì shell không cung cấp dịch vụ mạng cần công bố ra host.

Từ cấu hình này, hai service vẫn nằm trong **cùng một project**; Compose tạo network mặc định khi cần. Ví dụ không tạo named volume vì không có dữ liệu database cần lưu bền vững. Trong stack nhiều container thực tế, có thể thêm service database với named volume, `environment`, `healthcheck` và `depends_on` mà không thay đổi ý nghĩa của ba thuộc tính đang học.

### 6.2. Kiểm tra cấu hình

Mở terminal tại thư mục chứa `compose.yaml`:

```bash
docker compose config
docker compose config --services
```

Kiểm tra rằng:

- `services.web.labels` hiển thị các cặp metadata.
- `services.toolbox.stdin_open` và `services.toolbox.tty` là boolean `true`.
- `services.toolbox.profiles` chứa `tools`.
- Danh sách service có `web` và `toolbox`, dù profile quyết định service nào được chạy theo mặc định.

Với cấu hình trên, `docker compose config` chỉ kiểm tra tính hợp lệ và hiển thị cấu hình Compose đã xử lý; nó **không chứng minh** image tải được, port chưa bị chiếm hay shell đã hoạt động.

### 6.3. Khởi chạy web, xem label thực tế

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=20 web
```

Khi không kích hoạt profile `tools`, kết quả thông thường chỉ có container của `web`. Mở `http://localhost:8080` trên máy đang chạy Docker để xem trang chào Nginx.

Lấy ID container:

```bash
docker compose ps -q web
```

Sao chép ID được in ra và dùng vào chỗ `<WEB_CONTAINER_ID>` bên dưới (đây là ký hiệu giữ chỗ, không gõ nguyên dấu ngoặc nhọn):

```bash
docker inspect --format '{{json .Config.Labels}}' <WEB_CONTAINER_ID>
docker inspect --format 'OpenStdin={{.Config.OpenStdin}} Tty={{.Config.Tty}}' <WEB_CONTAINER_ID>
```

Trong output labels sẽ có các khóa như `org.example.compose.role` cùng các label `com.docker.compose.*` do Compose tự thêm. Với service `web` ở ví dụ, giá trị mong đợi là `OpenStdin=false Tty=false` vì không bật hai thuộc tính ấy.

Có thể truy vấn các container bằng bộ lọc label:

```bash
docker ps --filter "label=org.example.compose.role=web"
```

Bộ lọc chỉ chọn container có label tương ứng; nó không tự sửa hoặc khởi động container. Nếu ứng dụng có nhiều project và cùng gắn label này, kết quả có thể gồm container thuộc nhiều project.

### 6.4. Chạy toolbox tương tác và thoát đúng cách

Từ **terminal có khả năng tương tác**, gọi:

```bash
docker compose run --rm toolbox
```

Lệnh tạo một container một lần từ khai báo `toolbox` và mở shell. Tại prompt của container, thử:

```sh
echo "Compose toolbox is interactive"
pwd
exit
```

Khi `exit`, shell kết thúc; vì có `--rm`, container chạy một lần được xóa. Những container `web` đang chạy không bị xóa. `docker compose ps` sau đó có thể chỉ còn hiển thị web.

**Mục đích của `stdin_open` và `tty` ở đây:** làm rõ rằng service được khai báo như một công cụ terminal. Tùy phiên bản Compose và cách gọi, `docker compose run` có cơ chế tương tác riêng; đừng hiểu rằng thiếu hai thuộc tính thì **mọi** lệnh `run` hoặc `exec` đều không thể có terminal.

### 6.5. Kiểm tra flags trên container toolbox đang chạy

Để quan sát thuộc tính thực tế mà không phụ thuộc vào một phiên `run --rm` đã kết thúc, có thể chủ động khởi chạy service có profile:

```bash
docker compose up -d toolbox
docker compose ps
docker compose ps -q toolbox
```

Lấy container ID từ `ps -q toolbox` và thay vào:

```bash
docker inspect --format 'OpenStdin={{.Config.OpenStdin}} Tty={{.Config.Tty}}' <TOOLBOX_CONTAINER_ID>
```

Giá trị mong đợi là `OpenStdin=true Tty=true`. Shell chính trong container toolbox có thể đang chờ STDIN. Nếu muốn tương tác với **chính tiến trình shell đó**, sử dụng:

```bash
docker compose attach toolbox
```

Tại phiên attach, `exit` sẽ kết thúc shell chính và thường khiến container toolbox dừng. Để mở **shell mới** mà không cố ý kết thúc tiến trình chính, hãy dùng `docker compose exec toolbox sh` khi toolbox còn chạy. Lệnh `attach` có thể không phù hợp với terminal không tương tác, nên trong CI cần lựa chọn lệnh batch.

Với script CI, dùng lệnh không TTY:

```bash
docker compose run --rm -T toolbox sh -c 'echo noninteractive-ok'
```

Cờ `-T` tắt TTY ở phiên `run` này. Nó giúp script không phụ thuộc một terminal ảo, dù cấu hình service `toolbox` phục vụ mục đích tương tác.

### 6.6. Dọn tài nguyên

```bash
docker compose down
```

Lệnh dừng và gỡ container cùng network do project quản lý. Bài thực hành không có named volume nên không liên quan đến xóa dữ liệu bền vững. Trong dự án có PostgreSQL hoặc service lưu dữ liệu, **không dùng `down -v` khi chưa chủ động chấp nhận xóa volume**.

## 7. Thiết lập đúng mục đích theo từng kiểu service

| Loại service | `labels` | `stdin_open` | `tty` | Lý do |
| --- | --- | --- | --- | --- |
| Web/API phục vụ HTTP | Có nếu cần nhận diện hoặc công cụ ngoài đọc | Thường bỏ | Thường bỏ | Giao tiếp qua network; chạy nền và ghi log |
| PostgreSQL/MySQL | Có nếu cần theo dõi/kiểm kê | Thường bỏ | Thường bỏ | Database không nhận truy vấn nghiệp vụ từ STDIN terminal |
| Worker nền/consumer queue | Có để mô tả vai trò | Thường bỏ | Thường bỏ | Nhận việc từ queue/stream; cần log ổn định |
| Job kiểm thử tích hợp không tương tác | Có nếu hệ thống CI cần phân loại | Thường bỏ | Thường bỏ | Chạy batch, cần exit code chuẩn và output dễ thu thập |
| CLI/REPL/debug shell dùng thủ công | Có thể có | Thường `true` | Thường `true` | Cần nhập lệnh và giao diện terminal |
| Chương trình đọc dữ liệu thô qua STDIN | Tùy hệ thống | Có thể `true` | Có thể `false` | Cần kênh dữ liệu đầu vào, không cần pseudo-terminal |

**Đừng bật `tty: true` chỉ để làm container “sống lâu”.** Nếu tiến trình chính kết thúc, cách đúng là kiểm tra command, lifecycle, healthcheck, dependency và cơ chế restart, không phải cấp terminal một cách ngẫu nhiên. Với debug tương tác, cân nhắc service chỉ dùng theo profile để không chạy cùng mọi stack.

Khi muốn log, dùng `docker compose logs`; khi muốn kiểm tra sức khỏe, định nghĩa `healthcheck`; khi cần cấu hình runtime, dùng `environment`/`env_file`; khi cần dữ liệu bền vững, dùng `volumes`; khi cần phụ thuộc, dùng `depends_on` cùng retry trong ứng dụng. **Labels, STDIN và TTY không thay thế những cơ chế này.**

## 8. Những lỗi cấu hình và suy luận thường gặp

| Hiện tượng | Nguyên nhân / hiểu nhầm | Cách xử lý |
| --- | --- | --- |
| Docker báo thuộc tính `labels` không hợp lệ hoặc sai kiểu | Cấu trúc YAML sai: đưa `labels` lên cấp `services` hoặc dùng giá trị không phải mapping/danh sách đúng chuẩn | Đưa `labels` vào đúng service, kiểm tra bằng `docker compose config` |
| Công cụ phân loại không thấy label | Đặt label vào `build.labels` hoặc `deploy.labels` trong khi công cụ đọc **container** | Chuyển nhãn cần đọc vào `services.<service>.labels` theo yêu cầu công cụ |
| API vẫn không nhận biến dù đã có label | Label là metadata Docker, không phải biến môi trường | Dùng `environment` hoặc `env_file` nếu tiến trình cần biến |
| Muốn `docker compose exec web sh` nên bật `tty: true` cho `web` | Nhầm cấu hình container với tùy chọn của phiên `exec` | Thường không cần sửa service; `exec` có cơ chế TTY riêng |
| Chạy `up -d` rồi không thấy chỗ để nhập lệnh | Detached mode tách khỏi terminal | Dùng `run --rm toolbox`, `exec` hoặc `attach` tùy muốn tạo phiên mới hay gắn vào tiến trình chính |
| Lệnh `run` trong CI báo không có TTY | Lệnh yêu cầu terminal tương tác trong môi trường không có terminal | Chạy dạng batch, thêm `-T` cho `run`/`exec` khi phù hợp |
| Log bị đổi màu/đệm khác dự kiến | Ứng dụng đổi hành vi khi phát hiện TTY | Bỏ `tty` với service chạy nền; chuẩn hóa cách xuất log |
| Gắn thông tin mật khẩu vào label | Label dễ bị quan sát qua Docker API/inspect | Bỏ thông tin nhạy cảm, dùng secrets phù hợp |
| Sửa labels, stdin_open hoặc tty rồi chỉ `restart` | `restart` không áp dụng cấu hình service mới cần tạo lại container | Chạy `docker compose up -d` để Compose so sánh cấu hình và tạo lại khi cần |
| `docker compose up -d` không tạo `toolbox` | `toolbox` thuộc profile `tools` chưa được kích hoạt | Chủ động `docker compose run --rm toolbox`, `up -d toolbox` hoặc bật profile khi cần |

**Ví dụ sai về cấp YAML:**

```yaml
# SAI: labels nằm cùng cấp với tên service web,
# nên không phải thuộc tính labels của web.
services:
  web:
    image: nginx:stable-alpine
  labels:
    org.example.compose.role: "web"
```

**Bản sửa:**

```yaml
services:
  web:
    image: nginx:stable-alpine
    labels:
      org.example.compose.role: "web"
```

Trong YAML, **thụt dòng quyết định phạm vi thuộc tính**. `labels`, `stdin_open` và `tty` đều là thuộc tính nằm **bên trong cấu hình của một service**, cùng cấp với `image` và `ports`; không phải service hay khóa độc lập ở cấp project.

## 9. Bài tập tự kiểm tra

### Câu 1. Service web chỉ phục vụ HTTP, có cần bật stdin_open và tty không?

**Đáp án:** Thông thường **không**. HTTP đi qua network; service có thể chạy nền, ghi log và được giám sát mà không có STDIN hoặc TTY. Chỉ bật khi chương trình cụ thể yêu cầu.

### Câu 2. Hai cấu hình labels sau có cùng ý nghĩa không?

```yaml
# A
labels:
  org.example.compose.role: "api"
```

```yaml
# B
labels:
  - "org.example.compose.role=api"
```

**Đáp án:** Có. A là mapping, B là danh sách chuỗi `key=value`. Cả hai cần đặt đúng bên trong một service.

### Câu 3. Nếu đã đặt tty: true, có chắc chạy docker compose up -d sẽ hiện prompt của shell không?

**Đáp án:** Không. `-d` chạy container nền; cấp TTY không tự gắn terminal của người dùng vào tiến trình. Muốn tương tác, cần lệnh phù hợp như `run` hoặc `attach` với ứng dụng nhận đầu vào.

### Câu 4. Vì sao docker compose exec web sh có thể hoạt động khi service web không bật hai cờ này?

**Đáp án:** `exec` tạo một tiến trình shell mới với cấu hình tương tác của **phiên exec**. Cấu hình `stdin_open` và `tty` ở service liên quan đến container và tiến trình chính, không phải điều kiện bắt buộc để `exec` tạo terminal.

### Câu 5. Nếu cần gắn owner cho container và truyền APP_MODE cho ứng dụng, dùng thuộc tính nào?

**Đáp án:** Dùng `labels` để đặt thông tin owner ở metadata Docker; dùng `environment` hoặc `env_file` để cung cấp `APP_MODE` cho tiến trình. Không để secret ở cả hai nơi.

### Câu 6. Bật tty cho mọi service có giúp healthcheck pass và phụ thuộc khởi động đúng thứ tự không?

**Đáp án:** Không. `healthcheck` dùng phép thử sức khỏe; `depends_on` diễn tả quan hệ phụ thuộc và điều kiện khởi động. TTY chỉ liên quan đến terminal; hai cờ này không sửa logic sẵn sàng của ứng dụng.

### Câu 7. Trên container web, docker inspect cho thấy nhãn com.docker.compose.project. Có nên ghi đè nhãn này để chuyển project không?

**Đáp án:** Không. Compose quản lý các nhãn `com.docker.compose.*` và dành riêng namespace đó. Để chọn project, dùng `name:`, `-p` hoặc cơ chế đặt tên project hợp lệ; dùng namespace riêng cho metadata của tổ chức.

## 10. Ghi nhớ

- **`labels`** gắn metadata key–value lên đối tượng Docker mà thuộc tính đó áp dụng; tại `services.web.labels` là label của container, **không phải biến môi trường**.
- **`stdin_open: true`** giữ luồng STDIN mở; **`tty: true`** cấp pseudo-terminal. Hai thuộc tính độc lập, thường dùng cùng nhau cho shell/REPL thực sự tương tác.
- **Service web, database và worker nền** hầu hết không cần bật hai cờ tương tác; càng ít cờ không cần thiết, cấu hình càng dễ hiểu.
- **`run` tạo container một lần; `exec` tạo tiến trình mới; `attach` gắn vào tiến trình chính; `up -d` chạy nền.** Chọn lệnh theo thao tác muốn thực hiện.
- **Kiểm tra** bằng `docker compose config` trước khi chạy và `docker inspect` sau khi tạo container; dùng `up -d` để áp dụng thay đổi cấu hình service.
- **Không chứa secrets trong labels** và không dùng label/TTY thay cho network, volume, healthcheck hay quản lý phụ thuộc.

Hiểu đúng ba thuộc tính này giúp cấu hình Docker Compose diễn đạt chính xác mục đích từng service: server chạy nền có metadata để quản lý, công cụ debug được bật tương tác khi cần, và các stack phát triển hoặc kiểm thử tích hợp có thể được dựng lại theo cùng một khai báo.
