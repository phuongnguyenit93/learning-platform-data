# Khai báo biến môi trường bằng -e và --env-file

Một image Docker có thể được chạy ở môi trường phát triển, kiểm thử hoặc production với những cấu hình khác nhau. Thay vì sửa code hay build lại image mỗi lần muốn đổi mức ghi log, URL dịch vụ hoặc cờ tính năng, ta có thể truyền **biến môi trường** (*environment variables*) cho tiến trình chạy trong container. Hai cách phổ biến khi dùng Docker CLI là cờ `-e` (hoặc `--env`) và `--env-file`.

Bài học thuộc chương **Cấu hình chạy** của module Docker, nối tiếp kiến thức về Docker Engine, image và vòng đời container. Nắm được cú pháp, nguồn biến và cách kiểm tra giúp triển khai ứng dụng với Dockerfile, Docker Compose, quản lý cấu hình, giới hạn tài nguyên và bảo mật chuỗi cung ứng thuận lợi hơn.

> **Phạm vi:** Ví dụ sử dụng Linux container với image `busybox:1.36` và dữ liệu giả lập. Lệnh Docker hoạt động với Docker Engine hoặc Docker Desktop đang chạy và tài khoản được cấp quyền sử dụng Docker CLI.

## 1. Biến môi trường trong container là gì?

Biến môi trường là cặp **tên = giá trị** được truyền vào môi trường của tiến trình. Chương trình có thể đọc biến này để quyết định hành vi mà không phải thay đổi image.

| Biến ví dụ | Mục đích ứng dụng tự định nghĩa | Giá trị mẫu |
| --- | --- | --- |
| `APP_MODE` | Chọn môi trường | `development`, `staging`, `production` |
| `LOG_LEVEL` | Quy định mức log | `debug`, `info`, `warn` |
| `API_BASE_URL` | Địa chỉ API bên ngoài | `https://api.example.invalid` |
| `WORKER_COUNT` | Số worker do ứng dụng phân tích | `4` |
| `ENABLE_REPORTS` | Cờ tính năng do ứng dụng diễn giải | `true` |

Docker chuyển các **chuỗi ký tự** vào tiến trình, không tự ép kiểu `4` thành số hoặc `true` thành Boolean. Ứng dụng chịu trách nhiệm đọc, kiểm tra giá trị, cung cấp mặc định và từ chối cấu hình không hợp lệ.

```mermaid
flowchart LR
    A["Dockerfile ENV: mặc định của image"] --> D["Cấu hình môi trường container"]
    B["docker run --env-file: giá trị trong file"] --> D
    C["docker run -e: giá trị trực tiếp hoặc từ shell"] --> D
    D --> E["Tiến trình ứng dụng đọc environment"]
```

Phân biệt ba phạm vi:

1. **Shell/host:** biến tồn tại trong tiến trình gọi Docker CLI; không tự chuyển hết vào container.
2. **Cấu hình container:** được Engine lưu tại lúc tạo container, có thể xem ở `docker inspect`.
3. **Ứng dụng bên trong container:** chương trình có thể dùng hoặc bỏ qua các biến đã được truyền. Một biến tồn tại không chứng minh chức năng tương ứng đã hoạt động.

Khi lệnh Docker dùng **context từ xa**, file và biến shell vẫn được Docker CLI ở **máy gọi lệnh** đọc; các giá trị cần thiết được gửi tới Docker Engine thông qua API.

## 2. Dùng -e và --env để truyền từng biến

Cú pháp cơ bản:

```text
docker run [OPTIONS] -e TEN_BIEN=GIA_TRI IMAGE [COMMAND] [ARG...]
docker run [OPTIONS] --env TEN_BIEN=GIA_TRI IMAGE [COMMAND] [ARG...]
```

Các tùy chọn Docker như `-e`, `--env-file` phải đứng **trước tên image**. Dùng nhiều cờ `-e` khi muốn truyền nhiều biến.

### 2.1. Gán giá trị trực tiếp

```bash
docker run --rm -e APP_MODE=development -e LOG_LEVEL=debug busybox:1.36 env
```

Chương trình `env` in các biến môi trường của tiến trình trong container. Trong kết quả sẽ có:

```text
APP_MODE=development
LOG_LEVEL=debug
```

Các biến khác như `PATH` hoặc `HOSTNAME` có thể xuất hiện vì image và Docker cũng có thể cung cấp biến. `--rm` chỉ tự xóa đối tượng container khi tiến trình thoát; image đã tải vẫn có thể tồn tại.

Với giá trị chứa dấu cách, dùng dấu nháy đúng cú pháp terminal để toàn bộ cặp tên và giá trị thành **một đối số**:

```bash
docker run --rm -e "APP_MESSAGE=Hello Docker" busybox:1.36 env
```

Trong ví dụ, Bash/PowerShell sẽ truyền giá trị `Hello Docker` cho Docker, không kèm cặp dấu ngoặc kép bao ngoài. Với ký tự đặc biệt như `$`, `!` hoặc dấu nháy lồng nhau, cú pháp escape phụ thuộc shell đang sử dụng.

### 2.2. Truyền biến đã tồn tại trong shell

Viết `-e TEN_BIEN` **không có dấu bằng** để yêu cầu Docker CLI lấy giá trị biến cùng tên trong môi trường của chính CLI.

Trên Linux/macOS với Bash:

```bash
export APP_REGION=ap-southeast-1
docker run --rm -e APP_REGION busybox:1.36 env
```

Trên PowerShell:

```powershell
$env:APP_REGION = "ap-southeast-1"
docker run --rm -e APP_REGION busybox:1.36 env
```

Kết quả có `APP_REGION=ap-southeast-1`. Nếu biến **không có trong môi trường CLI**, cách `-e APP_REGION` khiến biến bị **unset** trong container. Không nên nhầm lẫn với việc đặt chuỗi rỗng.

| Cách khai báo | Kết quả |
| --- | --- |
| `-e APP_REGION=eu-west-1` | Giá trị là `eu-west-1` |
| `-e APP_REGION=` | Biến tồn tại với **chuỗi rỗng** |
| `-e APP_REGION` và shell có biến | Lấy giá trị đang có ở shell |
| `-e APP_REGION` và shell không có biến | Biến bị **unset**, ngay cả nếu image có mặc định cùng tên |
| Không truyền `-e APP_REGION` | Dùng mặc định image nếu có; còn không thì thường không có biến |

**Lưu ý:** `-e PORT=8080` không mở cổng mạng. Ứng dụng phải đọc biến này và lắng nghe đúng cổng; Docker vẫn cần cấu hình publish port `-p` nếu muốn bên ngoài truy cập dịch vụ qua cổng host.

## 3. Dùng --env-file để truyền nhiều biến

Khi cần cấu hình nhiều biến, đặt chúng vào một tệp text sẽ dễ quản lý và dễ tái sử dụng hơn. Tạo file `runtime.env` bằng trình soạn thảo với nội dung:

```dotenv
# Cau hinh demo, khong chua secret
APP_MODE=staging
LOG_LEVEL=info
API_BASE_URL=https://api.example.invalid
WORKER_COUNT=2
ENABLE_REPORTS=false
EMPTY_VALUE=
```

Từ thư mục chứa file, thực hiện:

```bash
docker run --rm --env-file ./runtime.env busybox:1.36 env
```

Docker CLI mở tệp ở đường dẫn đã chỉ định, phân tích các biến rồi gửi cấu hình tới Engine. **Tệp `runtime.env` không tự được mount vào trong container.** Nếu ứng dụng cần *đọc chính tệp đó*, phải cấu hình bind mount/volume hoặc cơ chế file cấu hình khác.

### 3.1. Quy tắc cú pháp của file env cho docker run

```text
# Chu thich nam o dau dong
NAME=value
NAME_EMPTY=
NAME_FROM_HOST
```

Các quy tắc cần ghi nhớ:

- Mỗi dòng khai báo một biến; dòng trống được bỏ qua.
- Dòng bắt đầu với `#` là chú thích. Dấu `#` ở vị trí khác của dòng được coi là **một phần giá trị**: `COLOR=blue # note` chứa cả ` # note`.
- `NAME=value` gán chuỗi `value`; `NAME=` gán **chuỗi rỗng**.
- `NAME` không có `=` lấy giá trị từ host shell; không tồn tại ở host thì biến bị unset.
- File của `docker run --env-file` **không nội suy** biểu thức `${OTHER_VAR}`: giá trị chứa ký tự đô la và ngoặc nhọn được chuyển nguyên văn.
- Đừng áp cú pháp dấu nháy của shell cho file. Ví dụ `LABEL="hello world"` làm cả hai dấu nháy trở thành phần giá trị khi dùng `docker run --env-file`; muốn giá trị không có dấu nháy, dùng `LABEL=hello world`.
- Không viết `export NAME=value` trong file `--env-file` của Docker CLI. Chỉ viết tên biến và giá trị.

| Nội dung một dòng | Giá trị thực nhận | Điểm dễ nhầm |
| --- | --- | --- |
| `APP_MODE=production` | `production` | Gán trực tiếp |
| `EMPTY_VALUE=` | Chuỗi rỗng | Biến có tồn tại |
| `APP_REGION` | Từ shell hoặc unset | Không giống dòng có `=` |
| `MESSAGE=hello world` | `hello world` | Dấu cách là một phần giá trị |
| `MESSAGE="hello world"` | `"hello world"` | Dấu nháy nằm trong giá trị |
| `COLOR=blue#7` | `blue#7` | `#` không phải comment nội dòng |
| `URL=${BASE_URL}/v1` | `${BASE_URL}/v1` | Không tự thay `BASE_URL` |

Nên lưu tệp dạng UTF-8, đặt tên biến đơn giản theo quy ước viết hoa, số và gạch dưới, không bắt đầu bằng số. Với giá trị chứa ký tự điều khiển hoặc nhiều dòng, cần cân nhắc truyền bằng file/secret riêng thay vì cố nhét vào một dòng env-file.

### 3.2. Đường dẫn file được đọc ở đâu?

```bash
docker run --rm --env-file ./config/runtime.env busybox:1.36 env
```

Đường dẫn tương đối được phân giải theo **thư mục hiện tại của Docker CLI**. File phải tồn tại và CLI phải có quyền đọc. Với Docker context trỏ tới một Engine remote, file vẫn nằm trên **máy chạy CLI**, không phải trên server có daemon.

`docker run` **không tự tải** file tên `.env` trong thư mục làm việc. Nếu muốn dùng nó, cần chỉ rõ `--env-file ./.env`. Điều này khác một số hành vi mặc định của Docker Compose.

## 4. Thứ tự ưu tiên giữa Dockerfile ENV, --env-file và -e

Giả sử Dockerfile của ứng dụng cung cấp mặc định:

```dockerfile
FROM busybox:1.36
ENV APP_MODE=production
ENV LOG_LEVEL=warn
CMD ["env"]
```

File `runtime.env` khai báo:

```dotenv
APP_MODE=staging
LOG_LEVEL=info
```

Sau đó lệnh chạy khai báo thêm:

```bash
docker run --rm \
  --env-file ./runtime.env \
  -e LOG_LEVEL=debug \
  busybox:1.36 env
```

Ví dụ trên dùng trực tiếp image `busybox:1.36`; với biến từ file, kết quả là `APP_MODE=staging`, `LOG_LEVEL=debug`. Nếu thay image bằng image đã build từ Dockerfile minh họa, logic ưu tiên vẫn vậy.

| Nguồn giá trị | Độ ưu tiên với `docker run` | Mục đích |
| --- | --- | --- |
| `-e` hoặc `--env` | Cao hơn các nguồn bên dưới | Chỉnh một vài giá trị khi chạy |
| `--env-file` | Ghi đè `ENV` cùng tên trong image | Cấu hình theo môi trường |
| `ENV` trong Dockerfile | Mặc định khi không bị ghi đè | Cấu hình chung của image |

Nhiều file `--env-file` có thể được truyền trong cùng lệnh: với biến trùng tên, giá trị ở file được xử lý sau thường thay thế giá trị trước. Tránh đặt cùng biến ở quá nhiều nơi gây khó truy vết. Đối với `-e KEY` không dấu bằng, giá trị từ shell (hoặc tình trạng unset) có thể thay thế cả mặc định `ENV` trong image.

Đừng nhầm chỉ thị `ARG` với `ENV`: `ARG` chủ yếu là biến tại **thời điểm build**, không tự có trong môi trường tiến trình container; `ENV` được lưu làm mặc định trong image và sẽ có hiệu lực với container tạo từ image đó nếu không bị ghi đè.

## 5. Quan sát môi trường và hiểu vòng đời cấu hình

### 5.1. Kiểm tra container đang chạy

Sau khi tạo `runtime.env` ở mục 3, thử:

```bash
docker run -d --name env-demo \
  --env-file ./runtime.env \
  -e LOG_LEVEL=debug \
  busybox:1.36 sleep 3600

docker exec env-demo printenv APP_MODE
docker exec env-demo printenv LOG_LEVEL
docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' env-demo
```

Hai lệnh `printenv` lần lượt in `staging` và `debug`. Trường `.Config.Env` lưu những biến môi trường mà Engine cấu hình khi tạo container.

**Chỉ dùng dữ liệu giả khi in toàn bộ environment:** `docker inspect`, `env` hoặc `printenv` có thể làm lộ password/token thực nếu bạn đã truyền chúng.

### 5.2. Sửa runtime.env rồi docker restart có áp dụng không?

**Không.** Docker CLI đọc `--env-file` **khi tạo container**. Sửa file sau đó không thay đổi biến đã lưu trong container, và `docker restart` chỉ dừng rồi chạy lại **chính container đó** với cấu hình cũ.

Với `env-demo` đang chạy, thử đổi `APP_MODE` trong file thành `production` rồi chạy:

```bash
docker restart env-demo
docker exec env-demo printenv APP_MODE
```

Giá trị vẫn là `staging`. Muốn nhận giá trị mới, phải tạo lại container với file đã sửa. Dọn container thử nghiệm trước:

```bash
docker stop env-demo
docker rm env-demo
```

Sau đó tạo lại `env-demo` với cùng lệnh `docker run -d --name env-demo --env-file ./runtime.env busybox:1.36 sleep 3600`, rồi đọc biến mới. Trong ứng dụng thực tế, cần đặt dữ liệu bền vững trên named volume hoặc bind mount để tránh mất dữ liệu chỉ nằm trong writable layer khi xóa container cũ.

### 5.3. docker exec -e chỉ tác động tới tiến trình mới

Giả sử `env-demo` còn chạy:

```bash
docker exec -e LOG_LEVEL=trace env-demo printenv LOG_LEVEL
docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' env-demo
```

`docker exec -e` đặt biến cho **tiến trình mới** được exec trong container; nó không sửa môi trường đang có của tiến trình ứng dụng chính và không sửa `.Config.Env`.

## 6. Khác biệt với Docker Compose và file .env

Ba khái niệm hay bị nhầm:

| Cách dùng | Ai đọc file? | Mục đích |
| --- | --- | --- |
| `docker run --env-file ./runtime.env` | Docker CLI của lệnh `run` | Gửi biến **trực tiếp vào container** |
| `docker compose --env-file ./stage.env up` hoặc `.env` mặc định | Docker Compose CLI | Cung cấp giá trị để **nội suy** biểu thức `${VAR}` trong cấu hình Compose |
| `env_file: ./runtime.env` trong `compose.yaml` | Docker Compose xử lý service | Đưa các biến từ file vào **container của service** |

Ví dụ:

```yaml
services:
  api:
    image: busybox:1.36
    command: ["sh", "-c", "env && sleep 30"]
    env_file:
      - ./runtime.env
    environment:
      LOG_LEVEL: debug
```

Với Compose, `environment` ghi đè biến trùng tên từ `env_file`. Cơ chế nội suy của Compose linh hoạt hơn `docker run --env-file`: khi file `.env` chứa `IMAGE_TAG=1.36`, cấu hình `image: "busybox:${IMAGE_TAG}"` có thể dùng giá trị đó để chọn image, nhưng **không có nghĩa `IMAGE_TAG` tự vào môi trường ứng dụng**.

Compose có quy tắc ưu tiên riêng khi phối hợp shell, `.env`, `--env-file` của Compose, `env_file` service, `environment` và `docker compose run -e`. Không áp nguyên thứ tự ưu tiên của Docker CLI `docker run` cho mọi trường hợp Compose.

Kiểm tra mô hình Compose đã được nội suy bằng:

```bash
docker compose config
```

Chỉ xuất nội dung cấu hình này cho người có thẩm quyền vì nó có thể bao gồm biến nhạy cảm.

## 7. Giữ an toàn khi truyền cấu hình

Biến môi trường rất tiện cho **cấu hình không nhạy cảm**, nhưng không phải nơi lưu bí mật an toàn tuyệt đối:

- Dữ liệu đã truyền qua `-e` hoặc `--env-file` có thể đọc qua `docker inspect` khi người dùng có quyền truy cập Docker Engine.
- Mật khẩu viết trực tiếp trên dòng lệnh có nguy cơ xuất hiện trong shell history, nhật ký CI hoặc công cụ quan sát tiến trình.
- File env chứa secret có thể bị commit lên Git, gửi nhầm, sao lưu hoặc bị ghi vào log. Với file thật, cần phân quyền chặt chẽ và loại khỏi version control; `.gitignore` không đủ để bảo vệ nếu dữ liệu đã từng bị commit.
- Ứng dụng, lệnh debug hoặc crash report có thể in environment vào log. Tránh in toàn bộ env trong production.

Đối với password, token, private key và thông tin nhạy cảm, ưu tiên giải pháp **secret management** của nền tảng (ví dụ Docker/Compose secrets trong môi trường hỗ trợ hoặc external secret manager), kết hợp quyền truy cập tối thiểu và cơ chế xoay vòng. Cũng không đặt secret vào `ENV` hay `ARG` của Dockerfile để tránh để lại dấu vết trong image/lịch sử build.

**Những nguyên tắc triển khai hữu ích:**

1. Mô tả biến bắt buộc, tên, ý nghĩa, kiểu mong đợi, giá trị mặc định và phạm vi hợp lệ.
2. Kiểm tra cấu hình ngay lúc ứng dụng khởi động và đưa ra lỗi rõ ràng nếu thiếu biến bắt buộc.
3. Chỉ truyền các biến cần thiết, tách cấu hình chung và cấu hình theo môi trường.
4. Tạo lại container khi thay đổi biến runtime; bảo vệ dữ liệu bằng volume đúng mục đích.
5. Quản lý quyền Docker socket/API và không xuất env thực vào log công khai.

## 8. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `open ./runtime.env: no such file or directory` | File không nằm ở thư mục CLI hiện tại | Kiểm tra thư mục đang đứng và đường dẫn `--env-file` |
| Biến không xuất hiện | Chưa truyền cờ, sai tên, `-e NAME` nhưng host thiếu biến | Xem dòng lệnh tạo container, shell env, `docker inspect` |
| Biến có giá trị rỗng | Có `NAME=` hoặc shell rỗng | Phân biệt unset và chuỗi rỗng |
| Giá trị có dấu nháy không mong muốn | Dùng `NAME="value"` trong env-file Docker CLI | Gỡ dấu nháy bao ngoài khi không cần |
| Giá trị vẫn chứa `${OTHER}` | Tưởng env-file của `docker run` nội suy như Compose | Chuẩn bị giá trị đầy đủ trước khi gọi Docker |
| Biến bị thêm `# ghi chu` | Đặt comment bên phải giá trị trong env-file | Đưa comment lên dòng riêng bắt đầu bằng `#` |
| Trùng tên, nhận giá trị bất ngờ | Có cả `-e`, `--env-file`, `ENV` | Dò từng nguồn theo độ ưu tiên |
| Sửa file nhưng giá trị trong container không đổi | Container cũ không đọc lại env-file | Recreate container; `docker restart` không đủ |
| Có `DB_HOST` nhưng kết nối database thất bại | DNS/network, tên host, port hoặc quyền dịch vụ sai | Kiểm tra network, service discovery, app logs và firewall |
| Đưa `-e` sau tên image | Docker hiểu đây là đối số của chương trình trong container | Đặt các tùy chọn Docker **trước IMAGE** |

Lệnh **sai vị trí tùy chọn**:

```bash
docker run --rm busybox:1.36 -e APP_MODE=production env
```

Sau `busybox:1.36`, Docker coi các từ tiếp theo là command/arguments bên trong container; trong ví dụ trên, lệnh dự kiến có thể không tồn tại. Lệnh đúng:

```bash
docker run --rm -e APP_MODE=production busybox:1.36 env
```

## 9. Thực hành tổng hợp và tự kiểm tra

### Bài thực hành

1. Tạo file `runtime.env` theo mục 3 bằng các biến giả; chạy `docker run --rm --env-file ./runtime.env busybox:1.36 env`. Quan sát `APP_MODE`, `LOG_LEVEL`, `EMPTY_VALUE`.
2. Thêm `-e LOG_LEVEL=trace` vào lệnh; dự đoán rồi kiểm tra biến nào được ưu tiên.
3. Trong Bash, chạy `export APP_REGION=ap-southeast-1` rồi `docker run --rm -e APP_REGION busybox:1.36 env`. Thử bỏ biến host để quan sát khác biệt giữa unset và chuỗi rỗng.
4. Thêm dòng `RAW_URL=${API_BASE_URL}/v2` vào file. Kiểm tra vì sao giá trị không được nội suy.
5. Tạo container `env-demo`, thay đổi `runtime.env`, thử `docker restart env-demo` và so sánh với kết quả khi tạo lại container.
6. Dừng và xóa `env-demo` bằng `docker stop env-demo` và `docker rm env-demo` sau khi hoàn tất.

### Câu hỏi

1. Khi nào nên dùng vài cờ `-e`, khi nào nên dùng `--env-file`?
2. Ba trường hợp `-e FEATURE`, `-e FEATURE=` và `-e FEATURE=true` khác nhau thế nào nếu host không có biến FEATURE?
3. Dockerfile khai báo `ENV LOG_LEVEL=warn`, file env chứa `LOG_LEVEL=info`, lệnh chạy có `-e LOG_LEVEL=debug`: ứng dụng nhận giá trị nào?
4. File env nằm ở máy dùng CLI hay máy chạy Docker daemon khi context trỏ tới server từ xa?
5. Vì sao `docker restart` không nhận những thay đổi mới của `runtime.env`?
6. Vì sao `PORT=8080` không đồng nghĩa với publish port?
7. Nêu sự khác nhau giữa file `.env` mặc định của Compose, thuộc tính `env_file` của service và `docker run --env-file`.
8. Vì sao không nên đưa khóa API và password production vào `-e`, env-file trong repository hay `ENV` của Dockerfile?

## Tài liệu tham khảo

- [Docker CLI — docker container run, Set environment variables](https://docs.docker.com/reference/cli/docker/container/run/#set-environment-variables--e---env---env-file): cú pháp `-e`, `--env-file`, biến host, comment và quy tắc cơ bản.
- [Docker Engine — Running containers / Environment variables](https://docs.docker.com/engine/containers/run/#environment-variables): biến mặc định và tham số truyền biến.
- [Dockerfile reference — ENV](https://docs.docker.com/reference/dockerfile/#env): mặc định trong image, phân biệt `ENV` và `ARG`.
- [Docker Compose — Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): `environment`, `env_file` và khác biệt với `docker run`.
- [Docker Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): cách Compose xử lý `.env` và thay thế `${VAR}`.
- [Docker Compose — Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): thứ tự ưu tiên riêng của Compose.
- [Docker Engine — Manage sensitive data with Docker secrets](https://docs.docker.com/engine/swarm/secrets/): cơ chế Docker secrets cho dữ liệu nhạy cảm.
