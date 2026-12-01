# Cấu hình command và entrypoint rồi đối chiếu với mặc định của image

> **Chương:** Khai báo service  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo, vận hành và kiểm thử ứng dụng nhiều container.

Trong Docker Compose, một service có thể chọn image, cấu hình biến môi trường, network, volume, healthcheck và cách khởi động tiến trình chính. Hai trường `command` và `entrypoint` quyết định **chương trình nào được chạy** và **các đối số nào được truyền vào chương trình đó**. Đây là phần dễ nhầm khi một image đã có `ENTRYPOINT` và `CMD` trong Dockerfile nhưng file `compose.yaml` lại ghi đè một hoặc cả hai.

Ví dụ, cùng một image có thể được dùng cho **API server**, **worker**, **job migration** hoặc **kiểm thử tích hợp** bằng cách thay đổi lệnh khởi động. Tuy nhiên, nếu thay nhầm entrypoint, service có thể bỏ qua script chuẩn bị môi trường hoặc không xử lý tín hiệu dừng đúng cách. Bài này hướng dẫn đọc mặc định từ image, dự đoán kết quả của từng cấu hình Compose, kiểm chứng trên container thật và xử lý các sự cố thường gặp.

## 1. Mục tiêu học tập và điều kiện trước khi bắt đầu

Sau bài học, bạn có thể:

1. Giải thích vai trò của `ENTRYPOINT` và `CMD` trong image và mối quan hệ của chúng với `entrypoint`/`command` trong Compose.
2. Xác định cách Compose xử lý trường bị bỏ qua, `null`, một giá trị cụ thể, list rỗng `[]` hoặc chuỗi rỗng `''`.
3. Dùng `docker image inspect` để đọc mặc định image, `docker compose config` để xem mô hình Compose và `docker inspect` để xác minh cấu hình container đã tạo.
4. Phân biệt cú pháp command dạng chuỗi và dạng list, cách gọi shell, nội suy `$VAR` của Compose, biến môi trường trong container và các ký tự đặc biệt.
5. Điều chỉnh lệnh cho API, worker và job một lần mà vẫn giữ khả năng khởi động, healthcheck, nhận tín hiệu dừng và dọn dẹp an toàn.

**Yêu cầu:** Có Docker Engine hoặc Docker Desktop đang hoạt động và Docker Compose V2. Kiểm tra:

```bash
docker compose version
docker version
```

`docker version` phải hiển thị cả **Client** và **Server**. Các lệnh `docker image inspect`, `docker compose create` và `docker compose run` trong bài cần Docker daemon; lần đầu thử nghiệm có thể cần Internet để tải image.

## 2. Phân biệt mặc định trong Dockerfile và ghi đè trong Compose

### 2.1. `CMD` là lệnh hoặc tham số mặc định

Trong Dockerfile, `CMD` cung cấp hành động mặc định khi một container được khởi động mà không có chỉ định thay thế. Ví dụ:

```dockerfile
FROM alpine:3.20
CMD ["/bin/echo", "Xin chao tu image"]
```

Với image được build từ Dockerfile này, nếu không có `ENTRYPOINT`, Docker chạy `/bin/echo` với đối số `Xin chao tu image`. Nếu Compose chỉ định `command`, giá trị đó thay thế **CMD** của image, thay vì tự động nối thêm vào CMD mặc định.

`CMD` có thể dùng để chứa **các tham số mặc định cho ENTRYPOINT**. Ví dụ thiết kế một image như sau:

```dockerfile
FROM alpine:3.20
ENTRYPOINT ["/bin/echo", "PREFIX:"]
CMD ["mac-dinh"]
```

Khi không ghi đè, tiến trình được chạy tương đương:

```text
/bin/echo PREFIX: mac-dinh
```

Nếu service Compose của image này khai báo `command: ["moi"]` mà không thay `entrypoint`, lệnh tương đương:

```text
/bin/echo PREFIX: moi
```

Hai Dockerfile trên chỉ để giải thích cơ chế; bài thực hành cuối sử dụng image `alpine:3.20` có sẵn nên không cần tạo Dockerfile riêng.

### 2.2. `ENTRYPOINT` chọn chương trình khởi chạy

`ENTRYPOINT` của image thường chọn executable chính hoặc script chuẩn bị môi trường. Một số image dùng script này để chờ phụ thuộc, tạo thư mục, phân quyền, nạp cấu hình rồi gọi chương trình cuối cùng. Khi image có **exec-form ENTRYPOINT**, các phần tử từ `CMD` thường trở thành đối số đặt sau ENTRYPOINT:

```text
ENTRYPOINT ["/usr/local/bin/start"]
CMD        ["serve", "--port", "8080"]

=> /usr/local/bin/start serve --port 8080
```

Nếu `/usr/local/bin/start` là script, nó cần chủ động xử lý các tham số. Không thể mặc định rằng mọi entrypoint đều tự chuyển tiếp mọi đối số hoặc tự chạy lệnh từ CMD.

Dockerfile cũng có **shell-form** (`ENTRYPOINT some command` hoặc `CMD some command`). Shell form chịu ảnh hưởng của shell cấu hình trong image và có hành vi truyền đối số, tín hiệu khác exec form. Vì vậy khi kiểm tra một image cụ thể, hãy đọc `Config.Entrypoint` và `Config.Cmd` thực tế, thay vì chỉ suy từ tên image.

### 2.3. Phân công trách nhiệm

| Nơi khai báo | Trường | Vai trò khi khởi động |
|---|---|---|
| Dockerfile của image | `ENTRYPOINT` | Chương trình hoặc script được chạy mặc định |
| Dockerfile của image | `CMD` | Lệnh mặc định, hoặc nhóm đối số mặc định cho ENTRYPOINT |
| `compose.yaml` của service | `entrypoint` | Ghi đè ENTRYPOINT của image |
| `compose.yaml` của service | `command` | Ghi đè CMD của image |

Compose không sửa nội dung image gốc. Nó tạo container mới với cấu hình khởi động được tổng hợp từ image và các trường của service. Vì thế có thể có nhiều container dùng **cùng image** nhưng `Entrypoint`/`Cmd` khác nhau.

## 3. Ma trận ưu tiên: Docker image so với Compose service

Khi đọc `compose.yaml`, kiểm tra hai trường **độc lập** nhưng có quan hệ:

| `entrypoint` trong Compose | `command` trong Compose | Hành vi cần hiểu |
|---|---|---|
| Bỏ qua hoặc `null` | Bỏ qua hoặc `null` | Dùng ENTRYPOINT và CMD mặc định của image |
| Bỏ qua hoặc `null` | Chuỗi/list có giá trị | Dùng ENTRYPOINT mặc định của image, thay CMD bằng Compose command |
| Chuỗi/list có giá trị | Bỏ qua hoặc `null` | Dùng Compose entrypoint; **CMD mặc định image bị bỏ qua** |
| Chuỗi/list có giá trị | Chuỗi/list có giá trị | Dùng Compose entrypoint kết hợp Compose command |
| `[]` hoặc `''` | Bỏ qua hoặc `null` | Xóa entrypoint mặc định; CMD mặc định image cũng không được dùng khi entrypoint Compose khác `null`, nên có thể thiếu executable |
| `[]` hoặc `''` | Chuỗi/list có giá trị | Xóa ENTRYPOINT image; dùng Compose command làm lệnh thực thi chính |
| Bỏ qua/`null` hoặc có entrypoint | `[]` hoặc `''` | Bỏ CMD mặc định và không thêm đối số/lệnh từ `command`; có chạy được hay không phụ thuộc entrypoint còn lại |

**Điểm quan trọng:** Theo Compose Specification, khi `entrypoint` được cấu hình thành giá trị **khác null**, Compose không dùng CMD mặc định của image. Quy tắc này bao gồm trường hợp ghi đè entrypoint thành chuỗi/list cụ thể và trường hợp xóa bằng `[]`/`''`. Viết `command: null` không khôi phục CMD image nếu `entrypoint` Compose đã được đặt khác null.

### 3.1. Bỏ trường và đặt `null`

```yaml
services:
  original:
    image: alpine:3.20

  explicit-default:
    image: alpine:3.20
    entrypoint: null
    command: null
```

Cả hai service giữ mặc định tương ứng từ image. Cách viết đầu gọn hơn; cách thứ hai có thể hữu ích khi dùng Compose merge/override và muốn biểu đạt rõ việc quay về default. Khi xem file Compose kết hợp nhiều `-f`, luôn kiểm tra kết quả cuối bằng `docker compose config`.

### 3.2. Ghi đè CMD nhưng giữ ENTRYPOINT

```yaml
services:
  report:
    image: alpine:3.20
    command: ["/bin/echo", "Bao cao duoc chay"]
```

Ở image Alpine này, kết quả có thể quan sát trực tiếp vì image không cấu hình một entrypoint bắt buộc. Với image khác có entrypoint script, command mới sẽ được truyền sau entrypoint đó. Ví dụ image cung cấp entrypoint chuẩn bị database có thể yêu cầu các tham số cụ thể: không thể cho rằng truyền một lệnh tùy ý luôn hoạt động.

### 3.3. Ghi đè ENTRYPOINT nhưng không ghi command

```yaml
services:
  probe:
    image: alpine:3.20
    entrypoint: ["/bin/echo", "ENTRYPOINT"]
```

Compose dùng `/bin/echo` làm entrypoint và **không tự nối CMD mặc định của Alpine** (mặc định thường là `/bin/sh`). Kết quả dự kiến là in một dòng `ENTRYPOINT` rồi thoát. Trường hợp này rất hữu ích để kiểm chứng rằng entrypoint override bỏ CMD image.

### 3.4. Ghi đè cả hai

```yaml
services:
  probe:
    image: alpine:3.20
    entrypoint: ["/bin/echo", "PREFIX"]
    command: ["tham-so-1", "tham-so-2"]
```

Với **exec-form list**, cách gọi hiệu dụng là:

```text
/bin/echo PREFIX tham-so-1 tham-so-2
```

Lúc này Compose đã quyết định đầy đủ executable và đối số của service; mặc định CMD/ENTRYPOINT của image không còn tham gia.

### 3.5. `null`, `[]` và `''` không giống nhau

```yaml
services:
  keep-default:
    image: alpine:3.20
    command: null

  clear-command:
    image: alpine:3.20
    command: []

  clear-entrypoint:
    image: alpine:3.20
    entrypoint: []
```

- `command: null` = không ghi đè CMD image (trừ khi có cấu hình entrypoint non-null làm image CMD bị bỏ qua).
- `command: []` hoặc `command: ''` = ghi đè CMD thành **rỗng**.
- `entrypoint: null` = giữ entrypoint image.
- `entrypoint: []` hoặc `entrypoint: ''` = ghi đè entrypoint thành **rỗng**.

Không nên dùng `[]` và `''` để “quay lại default”: chúng mang ý nghĩa **xóa**. Nếu kết quả cuối cùng không có executable hợp lệ, quá trình tạo/chạy container có thể báo lỗi thiếu lệnh.

## 4. Đối chiếu image thật bằng `docker image inspect`

Không phải image nào cũng dùng ENTRYPOINT. Trước khi sửa một service, hãy đọc metadata từ đúng image/tag dự kiến chạy:

```bash
docker pull alpine:3.20
docker image inspect --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' alpine:3.20
```

`docker pull` dùng để lấy image nếu máy chưa có, đồng thời cập nhật tag từ registry. Phần `Entrypoint` và `Cmd` của `docker image inspect` cho biết **mặc định lưu trong image**, không phản ánh ghi đè trong Compose.

Với image Alpine thông thường, bạn có thể thấy dạng:

```text
Entrypoint=null Cmd=["/bin/sh"]
```

Đây là kết quả **minh họa** cho image/tag nêu trên; hãy coi kết quả `inspect` trên máy của bạn là nguồn xác nhận. Không mặc định rằng một tag có thể cập nhật như `latest` sẽ luôn có cấu hình không đổi.

Thử thêm một image thường có entrypoint:

```bash
docker pull nginx:alpine
docker image inspect --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' nginx:alpine
```

Ở nhiều bản image Nginx chính thức, bạn sẽ thấy entrypoint kiểu `/docker-entrypoint.sh` và CMD chạy `nginx` với tham số giữ tiến trình ở foreground. Script entrypoint này xử lý các bước chuẩn bị trước khi chạy Nginx. Vì image có thể cập nhật, **không sao chép một cách mù quáng các giá trị đoán từ tài liệu**; luôn inspect đúng image/tag/digest đang dùng.

### 4.1. Câu hỏi trước khi override

Khi định thêm `entrypoint` hoặc `command` vào service, hãy trả lời:

1. Image đã có ENTRYPOINT chưa, là executable hay script?
2. CMD image đang là chương trình chính hay chỉ là tham số cho entrypoint?
3. Nếu thay `command`, entrypoint hiện tại có chấp nhận các đối số mới không?
4. Nếu thay `entrypoint`, cần giữ lại bước khởi tạo nào mà entrypoint image đang thực hiện?
5. Câu lệnh có cần shell để xử lý `&&`, `|`, `$VAR`, redirection hoặc wildcard không?
6. Tiến trình mới có chạy liên tục để service giữ trạng thái `running`, hay được thiết kế thoát sau một job?

Đối với image tự build, đọc Dockerfile là nguồn bổ sung để hiểu **ý định**. Dù vậy, metadata của image đang chạy vẫn là dữ liệu cần xác minh, vì image có thể được build từ commit/tag khác với Dockerfile bạn đang xem.

## 5. Cách viết `command` và `entrypoint` trong Compose

### 5.1. Dạng list: rõ executable và ranh giới đối số

```yaml
services:
  api:
    image: alpine:3.20
    command:
      - /bin/echo
      - "Hello from Compose"
      - "--mode=development"
```

List có ba phần tử: executable và hai đối số. Chuỗi `"Hello from Compose"` vẫn là **một đối số**, không bị tách làm nhiều phần tại khoảng trắng. Đây là lựa chọn dễ đọc, dễ kiểm tra khi bạn không cần tính năng của shell.

Dạng rút gọn tương đương:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["/bin/echo", "Hello from Compose", "--mode=development"]
```

### 5.2. Dạng chuỗi không ngầm gọi shell

Compose cũng hỗ trợ chuỗi:

```yaml
services:
  api:
    image: alpine:3.20
    command: /bin/echo Hello
```

**Không được suy rằng** cách viết chuỗi tương đương tự động chạy lệnh qua `/bin/sh -c`. Theo Compose Specification, shell-form của `command` **không mặc nhiên sử dụng SHELL mà image cấu hình** như lệnh `CMD` trong Dockerfile. Cú pháp như `&&`, `|`, `>`, glob và mở rộng biến môi trường cần được đưa vào shell một cách tường minh nếu muốn shell xử lý.

Ví dụ đúng cho một chuỗi cần shell:

```yaml
services:
  task:
    image: alpine:3.20
    command:
      - /bin/sh
      - -c
      - 'echo "Bat dau"; sleep 1; echo "Hoan tat"'
```

Ở đây `/bin/sh` nhận `-c` và thực thi chuỗi lệnh. Dấu `;` được **shell** phân tích, không do YAML hay Compose thực thi. Dùng `&&` khi cần chỉ chạy lệnh tiếp theo nếu lệnh trước thành công; dùng `;` khi muốn tuần tự bất kể exit code.

Nếu image là bản tối giản không có `/bin/sh` (ví dụ một số image distroless), lệnh shell sẽ thất bại vì executable không tồn tại. Khi đó hãy chạy trực tiếp binary có sẵn trong image hoặc dùng image dành riêng cho tác vụ.

### 5.3. Dùng `entrypoint` khi thực sự cần thay chương trình khởi tạo

```yaml
services:
  test:
    image: alpine:3.20
    entrypoint: ["/bin/sh", "-c"]
    command:
      - 'echo "Test da khoi dong"; exit 0'
```

Ví dụ này hợp lệ vì `sh -c` nhận **một chuỗi script** ngay sau `-c`. Với `entrypoint: ["/bin/sh", "-c"]`, các phần tử trong `command` không còn là những đối số thông thường của ứng dụng: phần tử đầu là script, các phần tử tiếp theo (nếu có) được shell gán thành `$0`, `$1`… theo quy tắc riêng của `sh -c`. Vì vậy tránh tự nối nhiều phần tử `command` rồi tưởng rằng shell sẽ ghép chúng thành một script.

Đối với ứng dụng bình thường, nếu chỉ muốn đổi tham số chạy, **ưu tiên sửa `command`** và giữ entrypoint image. Thay entrypoint khi biết rõ bạn muốn thay executable/script khởi tạo.

## 6. Biến môi trường và dấu `$`: Compose khác shell bên trong container

Đây là một nguồn lỗi khó nhận ra: Compose có thể thay thế `$VAR`/**`${VAR}`** ngay lúc đọc YAML, trước khi shell trong container chạy. Còn `environment` cung cấp biến cho tiến trình container.

Ví dụ muốn shell **trong container** in giá trị `GREETING`:

```yaml
services:
  print-message:
    image: alpine:3.20
    environment:
      GREETING: "Xin chao tu container"
    command:
      - /bin/sh
      - -c
      - 'printf "%s\n" "$$GREETING"'
```

Luồng diễn giải:

```text
YAML nhận chuỗi:       printf "%s\n" "$$GREETING"
Compose xử lý $$:      printf "%s\n" "$GREETING"
Shell trong container: lấy GREETING từ environment
Output:                Xin chao tu container
```

**Vì sao `$$GREETING`?** Cặp `$$` báo Compose giữ lại một ký tự `$` trong lệnh truyền xuống container. Sau đó shell ở runtime mới mở rộng `$GREETING`. Dùng nháy đơn **trong YAML** không đủ để yêu cầu Compose bỏ qua interpolation.

Ngược lại, nếu muốn **Compose tự nội suy ngay khi đọc file**, dùng:

```yaml
services:
  print-message:
    image: alpine:3.20
    command:
      - /bin/echo
      - "${MESSAGE:-Xin chao mac dinh}"
```

`${MESSAGE:-...}` dùng mặc định khi biến không được đặt hoặc rỗng. Nguồn có thể là biến môi trường của process gọi Compose, file `.env` của project hoặc `--env-file` theo cách gọi. Biến chỉ dùng cho interpolation **không tự động** xuất hiện trong container nếu bạn không truyền bằng `environment`/`env_file` hay cơ chế khác.

### 6.1. Không trộn lẫn ba tầng quoting

Khi nhìn:

```yaml
command: ["/bin/sh", "-c", 'echo "Value: $$VALUE"']
```

hãy phân biệt:

- Nháy đơn bên ngoài `'...'` là **YAML quoting**, giúp chuỗi trong phần tử list giữ nguyên các dấu nháy kép và backslash bên trong.
- `$$VALUE` được **Compose** chuyển thành `$VALUE`.
- Nháy kép bên trong `"Value: $VALUE"` được **shell** xử lý sau khi container chạy và giúp kết quả mở rộng biến không bị tách từ ngoài ý muốn.

Nếu command chứa các dấu `:` theo sau khoảng trắng, `#`, dấu `$`, `\` hoặc đoạn script nhiều dòng, kiểm tra cả cú pháp YAML lẫn giai đoạn interpolation. `docker compose config` cho biết mô hình đã xử lý; nhưng không bảo đảm shell runtime sẽ chạy đúng.

## 7. Kiểm chứng thực tế với một stack Compose

Thực hành này dùng image `alpine:3.20` có sẵn trên registry, không tạo image riêng và không dùng dữ liệu bền vững. Tạo một thư mục riêng, chẳng hạn `compose-command-entrypoint-lab`, và tệp `compose.yaml`:

```yaml
name: command-entrypoint-lab

services:
  image-default:
    image: alpine:3.20
    # Không override: giữ ENTRYPOINT và CMD của Alpine.

  override-command:
    image: alpine:3.20
    command: ["/bin/echo", "CMD tu Compose"]

  override-entrypoint:
    image: alpine:3.20
    entrypoint: ["/bin/echo", "ENTRYPOINT tu Compose"]
    # Không có command: CMD mặc định image bị bỏ qua.

  override-both:
    image: alpine:3.20
    entrypoint: ["/bin/echo", "PREFIX:"]
    command: ["tham-so-Compose"]

  shell-variable:
    image: alpine:3.20
    environment:
      GREETING: "Xin chao tu shell trong container"
    command:
      - /bin/sh
      - -c
      - 'printf "%s\n" "$$GREETING"'
```

### Bước 1 — Kiểm tra mô hình Compose

```bash
docker compose config --quiet
docker compose config
docker compose config --services
```

- `docker compose config --quiet` kiểm tra cấu trúc YAML và mô hình Compose.
- `docker compose config` hiển thị mô hình sau khi Compose xử lý, hữu ích để đối chiếu `entrypoint`/`command` ở từng service và phần `$$GREETING` đã thoát interpolation.
- `docker compose config --services` phải liệt kê năm service trong ví dụ.

`docker compose config` chưa tạo container và **không thể tự xác nhận** image có chương trình tương ứng hay shell có chạy đúng. Nếu dự án thật chứa secret đã nội suy, không gửi output toàn bộ lệnh này vào ticket hoặc log công khai.

### Bước 2 — So sánh mặc định image

```bash
docker compose pull
docker image inspect --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' alpine:3.20
```

Đối chiếu giá trị trả về với các quy tắc ở mục 3. Lưu ý `docker image inspect` chỉ đọc image; Compose service `override-both` sẽ có cấu hình khác sau khi tạo container.

### Bước 3 — Chạy lần lượt các service kiểu one-off

```bash
docker compose run --rm override-command
docker compose run --rm override-entrypoint
docker compose run --rm override-both
docker compose run --rm shell-variable
```

Kỳ vọng (bỏ qua thông báo kéo image/tạo network nếu có):

| Service | Dòng output dự kiến | Điều chứng minh |
|---|---|---|
| `override-command` | `CMD tu Compose` | Compose command thay CMD của image |
| `override-entrypoint` | `ENTRYPOINT tu Compose` | Compose entrypoint thay image entrypoint và làm image CMD bị bỏ qua |
| `override-both` | `PREFIX: tham-so-Compose` | Compose command đi sau Compose entrypoint |
| `shell-variable` | `Xin chao tu shell trong container` | `$$GREETING` được giữ để shell mở rộng khi chạy |

`docker compose run --rm` phù hợp cho lệnh **chạy rồi kết thúc**, vì nó tạo container one-off và tự xóa container sau khi thoát. Đây không phải cách dùng cho API server/worker cần chạy lâu dài; với chúng thường dùng `docker compose up -d` cùng healthcheck và log.

Service `image-default` không được đưa vào bốn lệnh trên vì CMD image Alpine mặc định thường mở shell `/bin/sh`, có thể tương tác với terminal tùy cấu hình TTY/STDIN. Thay vào đó, inspect metadata image như bước 2.

### Bước 4 — Soi cấu hình container sau khi tạo

Để kiểm tra **cấu hình container thực tế**, tạo nhưng chưa chạy một container của service `override-both`:

```bash
docker compose create override-both
docker compose ps -a
docker compose ps -a -q override-both
```

Lấy ID trả về từ `docker compose ps -a -q override-both` và thay vào lệnh:

```bash
docker inspect --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} Path={{json .Path}} Args={{json .Args}}' CONTAINER_ID
```

`Config.Entrypoint` và `Config.Cmd` phản ánh cấu hình **container** sau override; `Path` và `Args` cho thấy executable và đối số Docker đã tổng hợp. Các trường hiển thị hoặc cách chuẩn hóa có thể khác giữa phiên bản Docker; trọng tâm là giá trị hiệu dụng phù hợp với `entrypoint`/`command` dự kiến.

### Bước 5 — Dọn tài nguyên thực hành

```bash
docker compose down
```

Lệnh này dừng/xóa container thuộc project cùng network do Compose quản lý. Image đã pull có thể vẫn ở cache. Đừng dùng `--volumes` một cách máy móc khi áp dụng cùng thói quen dọn dẹp cho stack có PostgreSQL hoặc dữ liệu bền vững.

## 8. Tình huống thực tế: API, worker, migration và test

Một image ứng dụng có thể chứa cùng code và dependency để chạy nhiều vai trò. Ví dụ minh họa cho image **do nhóm tự build**, đã cung cấp executable `node` và những file ứng dụng tương ứng:

```yaml
services:
  api:
    image: example/app:1.0
    command: ["node", "server.js"]
    ports:
      - "127.0.0.1:8080:8080"

  worker:
    image: example/app:1.0
    command: ["node", "worker.js"]

  migrate:
    image: example/app:1.0
    command: ["node", "migrate.js"]
    profiles: ["tools"]
```

Image `example/app:1.0` chỉ là **tên minh họa**. Ví dụ này giả định image không có ENTRYPOINT chặn các lệnh Node hoặc entrypoint hiện có được thiết kế để chuyển tiếp chính xác các đối số. **Trước khi áp dụng**, inspect image và thử từng lệnh; không thể mặc định mọi image Node chấp nhận cách gọi này.

Ở đây:

- `api` chạy liên tục để nhận HTTP request; sau đó nên bổ sung healthcheck và kết nối dependency phù hợp.
- `worker` chạy một tiến trình nền, thường cần nhận tín hiệu dừng để hoàn tất job an toàn.
- `migrate` là tác vụ kết thúc khi hoàn thành; có thể gọi tường minh bằng `docker compose run --rm migrate`. Profile `tools` giúp service này không khởi động cùng stack mặc định khi không được chọn.

Nếu image có entrypoint như `/app/docker-entrypoint.sh` để cấu hình biến môi trường, quyền truy cập file hoặc secret, thay `command` thường giữ được chuỗi chuẩn bị đó; thay `entrypoint` có thể bỏ qua nó. Cần đọc thiết kế script và kiểm tra xem script có `exec "$@"` để chuyển tiếp lệnh hay không.

**Quan hệ với phụ thuộc và healthcheck:** `depends_on` có thể giúp sắp xếp hoặc đợi một dependency thỏa điều kiện như `service_healthy`, nhưng nó **không biến một command sai thành đúng**. Nếu ghi đè lệnh API thành một lệnh ngắn rồi thoát, container có thể chuyển sang `exited`, khiến healthcheck và các service phụ thuộc không hoạt động như kỳ vọng.

## 9. Entrypoint script, PID 1 và tín hiệu dừng

### 9.1. Script entrypoint cần chuyển tiếp tiến trình chính

Một image do nhóm tự xây có thể dùng script:

```sh
#!/bin/sh
set -eu

echo "Dang chuan bi moi truong..."
# Thuc hien cac buoc khoi tao can thiet o day.

exec "$@"
```

`$@` biểu diễn các đối số mà entrypoint nhận được (thường từ CMD image hoặc `command` Compose). `exec` thay thế shell hiện tại bằng tiến trình ứng dụng, giúp tiến trình chính nhận tín hiệu của Docker trực tiếp hơn. Trên Linux, Docker gửi tín hiệu dừng đến tiến trình PID 1 trong container; nếu script không chuyển tiếp tín hiệu, ứng dụng có thể không dừng sạch.

Để dùng script như entrypoint, file cần có trong image hoặc được mount đúng đường dẫn, có shebang hợp lệ và quyền thực thi khi được gọi trực tiếp. Những script được sửa trên Windows còn có thể lỗi định dạng CRLF, khiến Linux báo `no such file or directory` dù file nhìn vẫn tồn tại.

### 9.2. Khi nào nên dùng shell và khi nào gọi executable trực tiếp?

| Nhu cầu | Cách thường phù hợp | Lý do |
|---|---|---|
| Chạy ứng dụng chính với tham số rõ ràng | `command: ["node", "server.js"]` hoặc tương tự | Rõ executable/argv, dễ hiểu, không thêm shell |
| Chạy nhiều câu lệnh có điều kiện | `command: ["/bin/sh", "-c", "prepare && exec server"]` | Shell thực thi `&&`; `exec` chuyển quyền điều khiển sang chương trình chính |
| Image có entrypoint script chuẩn | Chỉ override `command` nếu script hỗ trợ | Giữ bước khởi tạo và logic mặc định |
| Chạy migration/test một lần | Service/job riêng và `docker compose run --rm` | Vòng đời một lần, dễ thu exit code |
| Cần môi trường không có shell | Gọi thẳng binary với list | Tránh phụ thuộc `/bin/sh` không tồn tại |

Nếu một image đã sử dụng init process như `tini` hoặc `dumb-init` làm entrypoint, ghi đè `entrypoint` cũng có thể vô tình loại bỏ cơ chế thu gom zombie và xử lý tín hiệu. Docker Compose có thêm trường `init: true` cho trường hợp cần một init process, nhưng cách cấu hình cụ thể vẫn cần xác minh trên môi trường triển khai.

### 9.3. Dấu hiệu command đã kết thúc

Không phải container thoát luôn là lỗi. Với lệnh `echo`, `npm test`, `migrate` hoặc script backup, thoát mã `0` có thể là **thành công**. Với API hoặc queue worker, container tự thoát sớm thường là dấu hiệu cần kiểm tra.

```bash
docker compose ps -a
docker compose logs --tail=100 api
```

Sử dụng thêm `docker inspect` trên container để xem `State.ExitCode`, `State.OOMKilled` và cấu hình khởi động. Chỉ bật `restart` cho service dài hạn khi đã hiểu nguyên nhân lỗi; nếu command cố tình thoát ngay, restart policy không phù hợp có thể tạo vòng lặp khởi động.

## 10. Ba lệnh Compose dễ nhầm khi kiểm thử command

| Lệnh | Mục đích | Ảnh hưởng đến cấu hình khởi động |
|---|---|---|
| `docker compose up [SERVICE]` | Tạo/khởi động service trong stack | Dùng `entrypoint` + `command` của mô hình Compose đã kết hợp |
| `docker compose run --rm SERVICE [COMMAND] [ARGS...]` | Chạy container one-off cho một service | Nếu cung cấp `COMMAND` sau tên service, ghi đè command chỉ cho **lần chạy đó**; vẫn dùng entrypoint service trừ khi thêm `--entrypoint` |
| `docker compose exec SERVICE COMMAND [ARGS...]` | Thực thi chương trình **bên trong container đang chạy** | Không thay entrypoint/command khởi động của container đã có |

Ví dụ chạy tạm thời để soi image, không cần sửa file Compose:

```bash
docker compose run --rm --entrypoint /bin/echo override-both "Lenh tam thoi"
```

Trong lần chạy này, tùy chọn `--entrypoint` thay entrypoint cho container one-off, còn đối số sau tên service là command của lần gọi. Các lần `docker compose run` khác và cấu hình trong `compose.yaml` không bị sửa.

**Lưu ý với script shell trong terminal:** Dấu nháy của PowerShell, Bash và shell khác có quy tắc riêng. Đặt chuỗi command phức tạp dưới dạng list rõ ràng trong `compose.yaml` sẽ giảm lỗi escape khi lệnh được chạy trên các hệ điều hành khác nhau.

## 11. Xử lý sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh/sửa |
|---|---|---|
| `exec: "foo": executable file not found in $PATH` | `command`/`entrypoint` gọi chương trình không có trong image hoặc sai `PATH` | Inspect image, thử đường dẫn tuyệt đối và kiểm tra executable thực sự tồn tại |
| `/bin/sh: not found` | Image tối giản không chứa shell | Dùng exec-form gọi binary có sẵn; hoặc dùng image phù hợp tác vụ |
| `permission denied` khi khởi động script | Script thiếu quyền thực thi, mount sai quyền hoặc user của container không được phép | Kiểm tra `USER`, quyền file trong image và shebang |
| `no such file or directory` dù script có trong image | Sai đường dẫn, script bị mount che, interpreter trong shebang không tồn tại hoặc file CRLF | Kiểm tra file, line endings, shebang và filesystem container |
| Container thoát ngay sau khi `up -d` | Command là job ngắn, sai tham số hoặc ứng dụng lỗi | `docker compose ps -a`, `docker compose logs`, `State.ExitCode` |
| Đã đổi `command` nhưng image vẫn chạy script cũ | Image có ENTRYPOINT; Compose command chỉ là đối số cho nó | `docker image inspect` và `docker inspect`, đọc logic của entrypoint |
| Đã đổi `entrypoint`, ứng dụng không còn tự tạo cấu hình/migrate | Đã bỏ qua entrypoint init mặc định và CMD image | Xác định bước init cần giữ; cân nhắc chỉ thay `command` |
| `&&` xuất hiện như text hoặc không tạo hai lệnh | Chưa gọi shell rõ ràng | Dùng `["/bin/sh", "-c", "lenh1 && lenh2"]` nếu image có shell |
| `$VAR` rỗng hoặc bị thay trước khi container chạy | Compose nội suy trước runtime, nguồn biến khác dự kiến | Dùng `$$VAR` cho shell runtime; kiểm tra `docker compose config` và `environment` |
| Healthcheck luôn `unhealthy` sau đổi lệnh | Lệnh mới không mở cổng hoặc chưa khởi tạo dịch vụ cần kiểm tra | Xem command thực, port/container logs và định nghĩa healthcheck |
| API không dừng sạch khi `compose down` | Shell wrapper không `exec`/chuyển tiếp tín hiệu; tiến trình chính không xử lý SIGTERM | Dùng exec-form hoặc script có `exec "$@"`, kiểm tra cơ chế shutdown của ứng dụng |

### Quy trình chẩn đoán có thể lặp lại

```text
1. docker compose config --quiet
         |
         +-- Lỗi? --> Sửa YAML, schema hoặc interpolation.
         |
         v
2. docker image inspect <image> (Config.Entrypoint / Config.Cmd)
         |
         v
3. docker compose config (entrypoint / command sau Compose)
         |
         v
4. docker compose create <service>
         |
         v
5. docker inspect <container> (Config.Entrypoint / Config.Cmd / Path / Args)
         |
         v
6. docker compose up / run, xem ps -a, logs và exit code
```

Nếu bước 5 đúng nhưng bước 6 sai, nguyên nhân thường đã chuyển sang **runtime**: executable không tồn tại, quyền file, shell/script, phụ thuộc chưa sẵn sàng, biến môi trường, dữ liệu hoặc lỗi ứng dụng. Đừng sửa tiếp YAML một cách ngẫu nhiên trước khi đọc thông báo lỗi.

## 12. Checklist trước khi đưa cấu hình vào stack thực tế

- [ ] Đã inspect đúng image/tag/digest để biết ENTRYPOINT và CMD mặc định.
- [ ] Đã xác định cần **thay CMD** hay **thay executable/entrypoint**; hiểu hệ quả của `null`, `[]` và `''`.
- [ ] Đã chọn list-form rõ ràng cho executable và đối số; chỉ dùng shell khi thật sự cần.
- [ ] Đã phân biệt interpolation ở thời điểm Compose chạy với biến môi trường của shell trong container.
- [ ] Nếu image có init script, đã kiểm tra việc truyền đối số, shebang, quyền thực thi và `exec "$@"`/signal forwarding.
- [ ] `docker compose config --quiet` thành công; `docker compose config` cho mô hình đúng dự kiến.
- [ ] Với thay đổi quan trọng, đã inspect cấu hình container đã tạo và chạy thử để kiểm tra output/exit code.
- [ ] Với service dài hạn, đã xem healthcheck, restart policy, phụ thuộc và cách dừng sạch.
- [ ] Khi thử nghiệm, đã dọn đúng container/network và không xóa nhầm dữ liệu volume.

**Câu hỏi tự kiểm tra**

1. Image có `ENTRYPOINT ["/bin/echo"]` và `CMD ["old"]`. Nếu Compose chỉ ghi `command: ["new"]`, chuỗi nào sẽ được in?
2. Nếu Compose khai báo `entrypoint: ["/bin/echo"]` nhưng `command: null`, CMD mặc định từ image có còn được nối vào không?
3. Vì sao `entrypoint: []` khác với `entrypoint: null`?
4. Tại sao `command: "echo one && echo two"` không bảo đảm chạy hai lệnh qua shell?
5. Làm thế nào để shell trong container nhận `$GREETING` thay vì Compose nội suy biến đó quá sớm?
6. Khác biệt về vòng đời của `docker compose run --rm migrate` và `docker compose up -d api` là gì?
7. Vì sao sau khi thay entrypoint cho image PostgreSQL/Nginx hoặc image tự xây, các bước khởi tạo có thể không còn chạy?

## Tài liệu tham khảo chính thức

- [Compose Specification — Services: command](https://docs.docker.com/reference/compose-file/services/#command)
- [Compose Specification — Services: entrypoint](https://docs.docker.com/reference/compose-file/services/#entrypoint)
- [Dockerfile reference — CMD](https://docs.docker.com/reference/dockerfile/#cmd)
- [Dockerfile reference — ENTRYPOINT](https://docs.docker.com/reference/dockerfile/#entrypoint)
- [Docker Compose — Interpolation](https://docs.docker.com/reference/compose-file/interpolation/)
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose CLI — run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose CLI — exec](https://docs.docker.com/reference/cli/docker/compose/exec/)

**Ghi nhớ:** Đọc **mặc định image** bằng `docker image inspect`, đọc **giá trị Compose sau xử lý** bằng `docker compose config` và đọc **cấu hình container đã tạo** bằng `docker inspect`. Ba góc nhìn này giúp xác định chính xác command và entrypoint mà Docker sẽ dùng trước khi phân tích log, healthcheck hoặc phụ thuộc giữa các service.
