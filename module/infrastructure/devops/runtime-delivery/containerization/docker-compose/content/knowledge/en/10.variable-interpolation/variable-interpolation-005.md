# Phân biệt biến không được đặt với biến có giá trị rỗng

## 1. Hai trạng thái dễ nhầm trong Docker Compose

Trong **DEVOPS_DOCKER_COMPOSE**, người vận hành thường dùng biến để tái sử dụng một file Compose cho máy phát triển, job kiểm thử tích hợp và máy chủ triển khai. Các biến này có thể chọn cổng, tên image, chế độ chạy, đường dẫn volume hoặc thông số kết nối dịch vụ. Tuy nhiên, một biến **không được đặt** (*unset*) khác với một biến **đã được đặt nhưng chứa chuỗi rỗng** (*set to empty string*).

Xét ba trường hợp đối với biến `APP_MODE`:

| Trạng thái | Ví dụ nguồn đầu vào | Ý nghĩa |
| --- | --- | --- |
| **Không được đặt (unset)** | Không có dòng `APP_MODE` trong env file và không có biến tương ứng trong shell | Không có giá trị nào được cung cấp |
| **Đã đặt nhưng rỗng (set, empty)** | `APP_MODE=` hoặc `APP_MODE=""` trong file môi trường | Biến tồn tại với giá trị là chuỗi có độ dài **0** |
| **Đã đặt và có nội dung (set, non-empty)** | `APP_MODE=production` | Biến tồn tại và chứa chuỗi `production` |

Thêm một tình huống quan trọng: `APP_MODE=" "` (một dấu cách trong cặp dấu nháy) là giá trị **có nội dung** dài một ký tự; nó không phải chuỗi rỗng. Việc ứng dụng có tự trim khoảng trắng hay không là câu chuyện riêng.

Compose dùng các toán tử nội suy `${VAR}`, `${VAR:-default}`, `${VAR-default}`, `${VAR:?error}` và `${VAR?error}`. **Dấu hai chấm trong toán tử quyết định liệu giá trị rỗng có bị xem như thiếu hay không.**

Đây là trọng tâm của bài thuộc chương **Nội suy cấu hình**. Sau khi học, bạn có thể dự đoán chính xác kết quả Compose khi biến unset hoặc rỗng, kiểm tra bằng `docker compose config`, phân biệt nội suy Compose với biến thực sự bên trong container, và tránh cấu hình sai dẫn đến lỗi cổng, image, secrets hoặc healthcheck.

## 2. Bảng quy tắc cần nhớ

Giả sử tên biến là `VAR` và giá trị thay thế minh họa là `fallback`.

| Biểu thức trong Compose | `VAR` không được đặt | `VAR=` (rỗng) | `VAR=hello` |
| --- | --- | --- | --- |
| `${VAR}` | Chuỗi rỗng; Compose thường cảnh báo biến chưa được đặt | Chuỗi rỗng, không phải thiếu biến | `hello` |
| `${VAR:-fallback}` | `fallback` | **`fallback`** | `hello` |
| `${VAR-fallback}` | `fallback` | **Chuỗi rỗng** | `hello` |
| `${VAR:?message}` | **Báo lỗi** | **Báo lỗi** | `hello` |
| `${VAR?message}` | **Báo lỗi** | **Chuỗi rỗng** | `hello` |
| `${VAR:+present}` | Chuỗi rỗng | Chuỗi rỗng | `present` |
| `${VAR+present}` | Chuỗi rỗng | `present` | `present` |

Hai cặp quan trọng nhất:

- **`:-` so với `-`:** `:-` dùng giá trị dự phòng khi biến **unset hoặc rỗng**; `-` chỉ dùng dự phòng khi biến **unset**.
- **`:?` so với `?`:** `:?` bắt buộc biến **được đặt và không rỗng**; `?` chỉ bắt buộc biến **đã được đặt**, cho phép chuỗi rỗng.

Hai cặp `:+` và `+` là toán tử thay thế có điều kiện: `:+` chỉ thay khi biến **đã đặt và không rỗng**, còn `+` thay bất cứ khi nào biến **đã đặt**, kể cả rỗng. Các toán tử này hữu ích cho cấu hình nâng cao, nhưng nhiều bài toán chỉ cần `:-` hoặc `:?`.

### Vì sao `${VAR}` không đủ để bắt buộc giá trị?

Ví dụ:

```yaml
services:
  app:
    image: busybox:1.36
    environment:
      API_ENDPOINT: "${API_ENDPOINT}"
```

Nếu `API_ENDPOINT` chưa được cung cấp, Compose thường đưa ra cảnh báo rồi thay nó bằng chuỗi rỗng khi nội suy. File cấu hình vẫn có thể qua bước kiểm tra cú pháp, nhưng ứng dụng nhận endpoint rỗng và lỗi khi kết nối.

Nếu endpoint là tham số **bắt buộc và không được rỗng**, dùng:

```yaml
environment:
  API_ENDPOINT: "${API_ENDPOINT:?Phai_cung_cap_API_ENDPOINT}"
```

Khi chưa cung cấp biến hoặc biến rỗng, `docker compose config` sẽ báo lỗi sớm, trước khi bạn tạo container.

## 3. File `.env` và biến shell: nguồn giá trị để nội suy

Compose nội suy biểu thức `${VAR}` từ các nguồn biến môi trường mà **CLI Compose** nhìn thấy. Thông thường gồm biến ở shell, file `.env` được tự nạp hoặc file chỉ định bằng `--env-file`. Nguồn nào có ưu tiên cao hơn ảnh hưởng đến cả việc biến có được coi là unset hay không.

### 3.1. Biến shell có thể ghi đè giá trị từ env file

Giả sử có file `.env.lab`:

```dotenv
APP_MODE=production
```

Ở terminal bash/zsh, nếu chạy:

```bash
APP_MODE= docker compose --env-file .env.lab config
```

thì `APP_MODE` của **lần gọi Compose đó** đã được shell đặt thành chuỗi rỗng. Giá trị rỗng từ shell có thể ưu tiên hơn `production` trong `.env.lab`. Do đó, với `${APP_MODE-development}`, Compose cho ra **rỗng** chứ không cho `development`; với `${APP_MODE:-development}`, kết quả vẫn là `development`.

Điều này giải thích tình huống một cấu hình chạy đúng trên laptop nhưng khác trên CI: pipeline có thể khai báo biến môi trường với giá trị rỗng, khiến Compose không xem biến ấy là *unset*. Khi kiểm tra sự cố, đừng chỉ mở file `.env`; hãy kiểm tra **nguồn biến thực tế** của tiến trình gọi Compose.

### 3.2. `--env-file` là đầu vào cho nội suy, không tự tiêm mọi biến vào container

Ví dụ:

```bash
docker compose --env-file env.empty -f compose.yaml config
```

File `env.empty` cung cấp biến cho Compose xử lý các biểu thức `${...}`. Nếu một biến chỉ nằm trong env file đầu vào nhưng **không được tham chiếu** bởi `environment`, `env_file` của service hoặc cơ chế tương ứng, nó không tự động trở thành biến môi trường trong tất cả container.

Phân biệt rõ ba vai trò:

| Nơi xuất hiện | Tác dụng |
| --- | --- |
| Biến shell, `.env` mặc định hoặc `--env-file` của CLI | Nguồn biến cho **nội suy cấu hình Compose** |
| `environment:` ở một service | Khai báo trực tiếp biến môi trường được gửi vào **container** |
| `env_file:` ở một service | Đọc file chứa biến để cấp vào **container của service đó** |

Tên gần giống nhau khiến người mới học thường nhầm `--env-file` với `env_file:`. Chúng không có cùng chức năng.

> Trong bài này, để xem rõ ranh giới unset/rỗng, bạn sẽ dùng các file `env.unset`, `env.empty` và `env.value` với `--env-file`. Nếu shell đang có biến `DEMO_VALUE`, hãy bỏ biến đó khỏi môi trường shell trong lúc làm lab để các file quyết định kết quả. Lệnh cho từng hệ shell được nêu ở phần thực hành.

## 4. Lab quan sát trực tiếp ba trạng thái bằng `docker compose config`

### 4.1. Chuẩn bị

Yêu cầu Docker Compose V2 và một thư mục thực hành mới, ví dụ `interpolation-lab/`. Bước kiểm tra `config` **không cần tạo container** và thường có thể thực hiện ngay cả khi chưa pull image.

Tạo **bốn file** trong cùng thư mục:

**`compose.yaml`:**

```yaml
name: interpolation-lab

services:
  probe:
    image: busybox:1.36
    command:
      - /bin/sh
      - -c
      - |
        printf 'PLAIN=<%s>\n' "$$PLAIN"
        printf 'COLON_DEFAULT=<%s>\n' "$$COLON_DEFAULT"
        printf 'DASH_DEFAULT=<%s>\n' "$$DASH_DEFAULT"
        printf 'COLON_PLUS=<%s>\n' "$$COLON_PLUS"
        printf 'PLUS=<%s>\n' "$$PLUS"
    environment:
      PLAIN: "${DEMO_VALUE}"
      COLON_DEFAULT: "${DEMO_VALUE:-fallback}"
      DASH_DEFAULT: "${DEMO_VALUE-fallback}"
      COLON_PLUS: "${DEMO_VALUE:+present}"
      PLUS: "${DEMO_VALUE+present}"
```

**`env.unset`:**

```dotenv
# Khong dinh nghia DEMO_VALUE
```

**`env.empty`:**

```dotenv
DEMO_VALUE=
```

**`env.value`:**

```dotenv
DEMO_VALUE=hello
```

File `env.unset` chỉ chứa comment và **không có biến `DEMO_VALUE`**. File `env.empty` có dòng khai báo biến với giá trị rỗng. File `env.value` khai báo biến có nội dung.

Tại sao lệnh `command` chứa `"$$PLAIN"` thay vì `"$PLAIN"`? Trong file Compose, `$$` là cách **escape ký tự `$`** để Compose để lại dấu `$` cho shell **bên trong container**. Nếu chỉ viết `$PLAIN`, Compose có thể thử nội suy `PLAIN` từ shell/env file của **host** quá sớm, dẫn đến kết quả khác ý muốn.

### 4.2. Bảo đảm shell không ghi đè dữ liệu lab

Nếu đang dùng **bash/zsh**, chạy:

```bash
unset DEMO_VALUE
```

Nếu đang dùng **Windows PowerShell** trong một terminal chuyên cho lab và không cần giữ giá trị hiện tại:

```powershell
Remove-Item Env:DEMO_VALUE -ErrorAction SilentlyContinue
```

Các thao tác trên chỉ liên quan biến của **phiên shell hiện tại**. Nếu có giá trị quan trọng đang dùng cho công việc khác, hãy lưu lại trước rồi khôi phục sau khi thực hành.

Không đặt thêm biến `DEMO_VALUE` trong môi trường mà Compose được gọi. Đặc biệt, nếu terminal đã có biến rỗng, nó **vẫn là biến đã được đặt** và có thể ghi đè file môi trường.

### 4.3. So sánh cấu hình đã nội suy

Chạy lần lượt:

```bash
docker compose --env-file env.unset -p interp-unset -f compose.yaml config
docker compose --env-file env.empty -p interp-empty -f compose.yaml config
docker compose --env-file env.value -p interp-value -f compose.yaml config
```

Trong output, tìm mục `services.probe.environment`. Tên project khác nhau chỉ để dễ phân biệt nếu bạn muốn chạy container sau đó; **`-p` không quyết định giá trị `DEMO_VALUE`**. Khi không đặt `DEMO_VALUE` từ shell, kết quả mong đợi:

| Biến được truyền cho `probe` | `env.unset` | `env.empty` | `env.value` |
| --- | --- | --- | --- |
| `PLAIN` = `${DEMO_VALUE}` | `""` (kèm cảnh báo unset) | `""` | `"hello"` |
| `COLON_DEFAULT` = `${DEMO_VALUE:-fallback}` | `"fallback"` | `"fallback"` | `"hello"` |
| `DASH_DEFAULT` = `${DEMO_VALUE-fallback}` | `"fallback"` | **`""`** | `"hello"` |
| `COLON_PLUS` = `${DEMO_VALUE:+present}` | `""` | `""` | `"present"` |
| `PLUS` = `${DEMO_VALUE+present}` | `""` | `"present"` | `"present"` |

**Hãy chú ý hai ô bôi đậm.** Nếu biến **có tồn tại nhưng rỗng**, toán tử `-` giữ nguyên giá trị rỗng, còn toán tử `+` coi biến là *đã đặt*. Đây là phép thử trực tiếp chứng minh empty khác unset.

Trong case unset, Compose có thể cảnh báo kiểu *The "DEMO_VALUE" variable is not set. Defaulting to a blank string* vì biểu thức `${DEMO_VALUE}` không kèm default. Cảnh báo không đồng nghĩa file `compose.yaml` sai cú pháp; nhưng với biến quan trọng, nên chọn toán tử thể hiện đúng chính sách thay vì bỏ qua cảnh báo.

### 4.4. Chạy container để quan sát giá trị runtime

Nếu Docker Engine hoạt động và tải được image `busybox:1.36`, có thể chạy từng trường hợp:

```bash
docker compose --env-file env.unset -p interp-unset -f compose.yaml run --rm --no-deps probe
docker compose --env-file env.empty -p interp-empty -f compose.yaml run --rm --no-deps probe
docker compose --env-file env.value -p interp-value -f compose.yaml run --rm --no-deps probe
```

Lệnh `run --rm` tạo **container one-off** cho service `probe`, in 5 dòng rồi xóa container này khi kết thúc. Bạn sẽ thấy kết quả giữa hai dấu `<...>`, ví dụ với `env.empty`:

```text
PLAIN=<>
COLON_DEFAULT=<fallback>
DASH_DEFAULT=<>
COLON_PLUS=<>
PLUS=<present>
```

Ở `env.unset`, giá trị `PLUS` là rỗng; ở `env.value`, `PLAIN`, `COLON_DEFAULT` và `DASH_DEFAULT` đều là `hello`, hai biến còn lại là `present`.

Việc chạy `run` có thể để lại network/tài nguyên project tùy trạng thái Compose. Sau lab, nếu đã thực sự chạy container, có thể dọn đúng từng project:

```bash
docker compose --env-file env.unset -p interp-unset -f compose.yaml down
docker compose --env-file env.empty -p interp-empty -f compose.yaml down
docker compose --env-file env.value -p interp-value -f compose.yaml down
```

Lab không khai báo named volume và không chứa dữ liệu cần giữ; không cần `down --volumes`. Trong hệ thống thật, xóa volume của database có thể làm mất dữ liệu.

## 5. Kiểm tra biến bắt buộc với `:?` và `?`

Các toán tử lỗi sẽ khiến `docker compose config` dừng trước khi container được tạo nếu đầu vào không đạt điều kiện.

### 5.1. Bắt buộc phải có giá trị **không rỗng**

Ví dụ một endpoint phải thực sự có nội dung:

```yaml
services:
  app:
    image: busybox:1.36
    environment:
      API_BASE_URL: "${API_BASE_URL:?API_BASE_URL_bat_buoc_khong_duoc_rong}"
```

Với `API_BASE_URL` unset **hoặc** `API_BASE_URL=`, Compose báo lỗi. Chỉ khi đặt giá trị có nội dung, ví dụ `https://api.example.test`, việc nội suy mới thành công. Đây là lựa chọn hợp lý cho địa chỉ dịch vụ bắt buộc, tên image triển khai, cổng quan trọng hoặc biến mà giá trị rỗng chắc chắn không hợp lệ.

### 5.2. Bắt buộc **đã khai báo**, nhưng cho phép rỗng

Ví dụ một trường có thể được cố ý để trống nhằm tắt một tính năng:

```yaml
services:
  app:
    image: busybox:1.36
    environment:
      OPTIONAL_LABEL: "${OPTIONAL_LABEL?Phai_khai_bao_OPTIONAL_LABEL}"
```

- **Không có** `OPTIONAL_LABEL`: `config` lỗi.
- Có `OPTIONAL_LABEL=`: `config` thành công và đưa chuỗi rỗng vào môi trường container.
- Có `OPTIONAL_LABEL=internal`: `config` thành công với giá trị `internal`.

`?` phù hợp khi **việc người vận hành xác nhận một lựa chọn** quan trọng hơn việc lựa chọn đó phải có văn bản. Ngược lại, với credentials, chuỗi rỗng thường không thể dùng, nên `:?` có ý nghĩa hơn ở mức kiểm tra đầu vào; tuy nhiên ngay cả việc bắt buộc cung cấp secret cũng **không tự bảo đảm bí mật được lưu/truyền an toàn**.

### 5.3. Không ghi toán tử yêu cầu trong lab chung

Nếu bạn thêm `${DEMO_VALUE:?required}` vào `compose.yaml` của phần 4, cả trường hợp unset và empty sẽ **bị chặn** tại `config`; khi đó không còn quan sát được các cột của bảng. Hãy thực hành `:?` và `?` bằng **ví dụ riêng** hoặc sửa rồi hoàn nguyên file lab để chủ động kiểm thử từng trường hợp.

## 6. Biến của Compose khác với biến bên trong container

Một lỗi thường gặp là kết luận: “Tôi đặt biến trong file `.env`, vậy container chắc chắn nhận được biến đó.” Kết luận ấy thiếu bước quan trọng: biến phải được đưa vào container qua cấu hình thích hợp.

Giả sử file `.env`:

```dotenv
DATABASE_HOST=db
OPTIONAL_HEADER=
```

Và Compose file:

```yaml
services:
  app:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    environment:
      DATABASE_HOST: "${DATABASE_HOST:?Phai_dat_DATABASE_HOST}"
      OPTIONAL_HEADER: "${OPTIONAL_HEADER-__NOT_SET__}"
```

Trong container `app`, `DATABASE_HOST` được truyền với giá trị `db` và `OPTIONAL_HEADER` được truyền với chuỗi rỗng. Nếu bạn **xóa hẳn `OPTIONAL_HEADER` khỏi file `.env`**, biến này nhận chuỗi sentinel `__NOT_SET__` từ biểu thức `-`. Như vậy, runtime có thể phân biệt ý định “không khai báo” với “khai báo rỗng” nhờ cấu hình đầu vào.

Đối chiếu các dạng khai báo container environment:

```yaml
services:
  app:
    image: busybox:1.36
    environment:
      EXPLICIT_EMPTY: ""
      FROM_INTERPOLATION: "${OPTIONAL_HEADER-__NOT_SET__}"
      RESOLVE_FROM_ENV:           # giá trị null, cần nguồn phù hợp
```

- `EXPLICIT_EMPTY: ""`: đưa **chuỗi rỗng** vào container.
- `FROM_INTERPOLATION`: đưa giá trị đã được Compose nội suy vào container.
- `RESOLVE_FROM_ENV:` không ghi giá trị cụ thể; Compose thử phân giải từ môi trường phù hợp. Nếu không phân giải được, biến này có thể **không được đặt** trong container, thay vì nhận chuỗi rỗng bắt buộc.

Với cú pháp danh sách:

```yaml
environment:
  - EXPLICIT_EMPTY=
  - RESOLVE_FROM_ENV
```

`EXPLICIT_EMPTY=` cũng là **set empty**. Dạng chỉ có tên `RESOLVE_FROM_ENV` phụ thuộc khả năng phân giải từ nguồn biến; nếu không tìm được thì biến không được đưa vào container. Điều này khác với ghi `RESOLVE_FROM_ENV: "${RESOLVE_FROM_ENV}"`, bởi nội suy trực tiếp của biến unset thường cho chuỗi rỗng và cảnh báo.

### `env_file:` ở service có quy tắc ưu tiên riêng

Giả sử:

```yaml
services:
  app:
    image: busybox:1.36
    env_file:
      - app.env
    environment:
      FEATURE_FLAG: ""
```

Nếu `app.env` chứa `FEATURE_FLAG=true` thì `environment.FEATURE_FLAG: ""` **ghi đè** giá trị đó bằng rỗng trong container. Trường `environment:` có độ ưu tiên cao hơn `env_file:` ở service, kể cả khi giá trị được khai báo là rỗng. Khi chẩn đoán, phải kiểm tra **giá trị cuối cùng thực sự truyền vào container**, không chỉ đọc một file môi trường.

## 7. Dấu `$$` và thời điểm biến được thay thế

Compose có thể nội suy ký hiệu `${VAR}` hoặc `$VAR` trong nội dung YAML ở thời điểm **xử lý cấu hình**. Một shell chạy bên trong container lại có thể mở rộng `$VAR` trong **thời gian chạy**. Nếu viết script/healthcheck mà không phân biệt hai thời điểm, bạn dễ kiểm tra nhầm biến của host.

Ví dụ:

```yaml
services:
  echo:
    image: busybox:1.36
    environment:
      APP_MODE: "${APP_MODE:-development}"
    command:
      - sh
      - -c
      - |
        printf 'container APP_MODE=<%s>\n' "$$APP_MODE"
```

Trong `environment`, `${APP_MODE:-development}` được **Compose** giải quyết trước khi tạo container. Trong `command`, `$$APP_MODE` được Compose chuyển thành dạng chứa ký tự `$` để shell **bên trong container** đọc biến runtime.

Ví dụ healthcheck:

```yaml
healthcheck:
  test: ["CMD-SHELL", "test -n \"$$APP_MODE\""]
  interval: 10s
  timeout: 3s
  retries: 3
```

Nếu bạn cố ý muốn kiểm tra biến runtime ở trong container, `$$APP_MODE` là cách diễn đạt phù hợp. Tuy nhiên healthcheck chỉ kiểm tra biến không rỗng; với ứng dụng thật, phải kiểm tra khả năng phục vụ hoặc điều kiện sẵn sàng cần thiết. `depends_on: condition: service_healthy` giúp phối hợp khởi động service phụ thuộc, nhưng **không thay thế timeout/retry khi kết nối hỏng về sau**.

## 8. Mẫu áp dụng đúng trong dev, test và triển khai một máy chủ

### 8.1. Dev: cho phép mặc định nếu biến thiếu hoặc rỗng

Trong môi trường phát triển, bạn có thể muốn cổng mặc định khi chưa cấu hình hoặc ai đó để trống:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
```

- `WEB_PORT` unset → dùng `8080`.
- `WEB_PORT=` → **vẫn dùng `8080`**.
- `WEB_PORT=8085` → dùng `8085`.

Đây là trường hợp `:-` phù hợp vì host port rỗng thường không có ý nghĩa như một lựa chọn hợp lệ. Giá trị cổng còn phải nằm trong phạm vi hợp lệ và không xung đột với tiến trình đang bind cùng địa chỉ/cổng trên host.

### 8.2. CI: phân biệt “không truyền” với “cố ý tắt”

Giả sử kiểm thử tích hợp có tùy chọn tên tenant:

```yaml
services:
  test:
    image: busybox:1.36
    environment:
      TENANT_LABEL: "${TENANT_LABEL-default-tenant}"
```

Với `TENANT_LABEL` unset, test dùng `default-tenant`. Với `TENANT_LABEL=`, container nhận **chuỗi rỗng**, có thể biểu thị một trường hợp test đặc biệt “không tenant”. Dùng `-` giữ được sự khác nhau đó; nếu dùng `:-`, cả hai trường hợp bị gom vào cùng một giá trị mặc định và có thể làm mất testcase.

Trong CI song song, ngoài cách nội suy, cần project name riêng cho từng job (ví dụ `-p ci-4821`), network/volume không dùng chung ngoài ý muốn và lấy exit code của service test để quyết định pass/fail. Phân biệt unset/empty là một phần của **tái lập đầu vào**, không phải bảo đảm toàn bộ tính cô lập.

### 8.3. Triển khai một máy chủ: báo lỗi sớm khi thiếu giá trị thiết yếu

Ví dụ:

```yaml
services:
  api:
    image: "${APP_IMAGE:?APP_IMAGE_khong_duoc_thieu_hoac_rong}"
    environment:
      DATABASE_HOST: "${DATABASE_HOST:?Phai_dat_DATABASE_HOST}"
      FEATURE_BANNER: "${FEATURE_BANNER-}"
    restart: unless-stopped
```

Ở đây:

- `APP_IMAGE` và `DATABASE_HOST` phải được đặt **không rỗng**; không nên âm thầm triển khai image không xác định hoặc kết nối endpoint trống.
- `FEATURE_BANNER` có thể hợp lệ khi rỗng. Dùng `${FEATURE_BANNER-}` để biến unset hoặc empty đều cho kết quả rỗng trong ví dụ này; nếu bạn cần phân biệt, hãy dùng sentinel hoặc toán tử lỗi thích hợp.
- Việc biến có nội dung **không bảo đảm nội dung hợp lệ**. Ví dụ `APP_IMAGE=foo` vẫn có thể tham chiếu image sai, `DATABASE_HOST=wrong-host` vẫn gây lỗi DNS. Cần kiểm tra image, network, healthcheck và smoke test sau khi `up`.

### 8.4. Secrets: rỗng chưa chắc được phép, không nên vô tình in ra log

Với password hoặc token, `${SECRET:?required}` giúp phát hiện unset/empty khi Compose nội suy, nhưng biến môi trường trong container và output `docker compose config` có thể làm lộ giá trị. Với môi trường thật, cân nhắc cơ chế quản lý secret phù hợp, giới hạn quyền đọc và cách ứng dụng nạp secret từ file/secret store; tránh commit hoặc in password lên CI log.

Trong Compose, một service có thể nhận secret từ file qua `secrets:` nếu image/ứng dụng được viết để đọc đường dẫn đó. Nhưng **nguồn secret là file plaintext trên host không tự trở nên mã hóa** chỉ vì khai báo `secrets:`. Khi secret được thay đổi trong lúc ứng dụng chạy, cần thiết kế cách reload/restart phù hợp; việc sửa file nguồn không mặc nhiên cập nhật giá trị mà mọi tiến trình đang sử dụng.

## 9. Các bẫy khi dùng nhiều file Compose và cấu hình phức tạp

### 9.1. Nội suy áp dụng trước khi ghép các file

Khi dùng nhiều file:

```bash
docker compose -f compose.yaml -f compose.override.yaml config
```

Compose xử lý nội suy **trong từng file trước khi merge**. Vì vậy, nếu file nền có `${FOO}` unset và file override sau đó thay cả giá trị đó bằng cấu hình khác, cảnh báo nội suy của file nền vẫn có thể xuất hiện. Không nên suy luận “file override đã đặt giá trị nên file trước không bao giờ được nội suy”.

Khi debug, dùng **đúng thứ tự các file `-f`** và đúng môi trường biến như lệnh `up`. `docker compose config` là cách quan sát **mô hình hiệu lực sau nội suy và merge**.

### 9.2. Nội suy ở value, không mặc nhiên ở key của YAML

Giả sử bạn muốn tạo nhãn có key động; key của YAML map không mặc nhiên được nội suy như value. Theo hướng dẫn Compose, với những trường như `labels` hoặc `environment` có thể dùng cú pháp danh sách `KEY=VALUE` để nội suy vào phần key:

```yaml
services:
  app:
    image: busybox:1.36
    labels:
      - "com.example.mode.${LABEL_SUFFIX:-dev}=enabled"
```

Nội suy trên **chuỗi value dạng danh sách** ở đây xử lý `LABEL_SUFFIX` để tạo nhãn. Chỉ làm điều này khi thật sự cần key động; key tĩnh dễ đọc và dễ kiểm tra hơn.

### 9.3. Chuỗi rỗng khác chuỗi có khoảng trắng và khác YAML null

| Cách viết | Ý nghĩa thường gặp |
| --- | --- |
| `DEMO_VALUE=` trong env file | Biến được đặt với chuỗi rỗng |
| `DEMO_VALUE=""` trong env file | Biến được đặt với chuỗi rỗng |
| `DEMO_VALUE=' '` trong env file | Biến chứa một dấu cách |
| Không có dòng `DEMO_VALUE` và shell cũng không đặt | Biến unset |
| `environment: {DEMO_VALUE: ""}` | Đưa chuỗi rỗng vào container |
| `environment: {DEMO_VALUE: null}` | Yêu cầu phân giải từ môi trường; có thể bỏ biến khỏi container nếu không tìm được |

YAML `null` không giống chuỗi `"null"`, và chuỗi rỗng không giống chuỗi có dấu cách. Nên trích dẫn giá trị nội suy trong Compose YAML khi cần giữ kiểu chuỗi rõ ràng:

```yaml
environment:
  ENABLE_FEATURE: "${ENABLE_FEATURE:-false}"
  RETRY_COUNT: "${RETRY_COUNT:-3}"
```

Với môi trường container, những giá trị trên được truyền dưới dạng chuỗi; chương trình phải tự diễn giải `"false"` hoặc `"3"` theo kiểu nghiệp vụ của nó. Không được suy ra rằng biến `ENABLE_FEATURE=false` tự động thành boolean trong mọi ứng dụng.

### 9.4. Thay biến sau khi container đã chạy

Bạn sửa `DEMO_VALUE=hello` thành `DEMO_VALUE=` rồi chỉ chạy:

```bash
docker compose restart app
```

Lệnh `restart` khởi động lại **container hiện tại**, không phải cơ chế áp dụng toàn bộ cấu hình mới đã được nội suy. Nếu giá trị thực tế được truyền qua `environment` của service đã thay đổi, thường phải chạy:

```bash
docker compose config
docker compose up -d
```

Compose sẽ đối chiếu cấu hình mới và tạo lại container cần thiết khi có thay đổi. Tên project, bộ file `-f` và nguồn biến phải nhất quán giữa hai lần chạy. Với dữ liệu PostgreSQL lưu trên named volume, việc thay `POSTGRES_PASSWORD` sau khi database đã khởi tạo **không đồng nghĩa** mật khẩu của user trong database tự thay đổi; cần quy trình thay credentials ở chính database. Volume giữ dữ liệu qua lần tạo lại container, nhưng cũng phải được backup/restore có kiểm chứng.

## 10. Chẩn đoán nhanh theo triệu chứng

| Hiện tượng | Nguyên nhân có thể | Cách xác minh và sửa |
| --- | --- | --- |
| `${VAR:-default}` luôn cho `default` dù env file có `VAR=` | `:-` xem **empty** như thiếu | Dùng `-` nếu chủ ý giữ empty, hoặc cấp giá trị không rỗng |
| `${VAR-default}` ra chuỗi rỗng, không dùng `default` | `VAR` thực tế đã được đặt nhưng rỗng | Kiểm tra shell và env file; dùng `:-` nếu empty phải fallback |
| `${VAR:?required}` làm `config` lỗi dù có dòng `VAR=` | `:?` bắt buộc không rỗng | Cấp giá trị hoặc dùng `?` nếu trường hợp empty hợp lệ |
| `${VAR?required}` vẫn qua với `VAR=` | `?` chỉ kiểm tra biến đã tồn tại | Đổi sang `:?` nếu muốn từ chối empty |
| `${VAR}` không báo lỗi nhưng app nhận endpoint trống | Biến unset được nội suy thành rỗng, có thể kèm warning | Dùng `:?` cho endpoint bắt buộc |
| Đổi `.env` nhưng `config` vẫn hiện giá trị cũ | Shell có biến cùng tên ưu tiên cao hơn | Kiểm tra biến shell, `--env-file`, đúng thư mục project |
| `config` đúng nhưng container không có biến | Chỉ đặt biến ở nguồn **nội suy**, chưa khai báo truyền vào service | Xem `environment`/`env_file`; kiểm tra `exec` hoặc inspect có chọn lọc |
| Biến trong container là rỗng dù `app.env` có giá trị | `environment: VAR: ""` ghi đè `env_file:` | Xem cấu hình service hiệu lực và cách ghi đè |
| Trong `command`, giá trị biến bị lấy từ host thay vì container | Viết `$VAR` thay vì `$$VAR` trong YAML | Escape `$$` để shell container tự mở rộng |
| Đổi env file rồi `restart` nhưng app vẫn dùng giá trị trước | Container chưa được tạo lại với environment mới | Xem `config` và chạy `up -d` đúng project |
| Host port không hợp lệ khi `PORT=` | Dùng `${PORT-default}` nên giá trị rỗng vẫn được giữ | Dùng `${PORT:-8080}` hoặc `${PORT:?required}` |
| Cấu hình lộ token trong log CI | In toàn bộ `config` hoặc environment có secret thật | Giảm output, dùng cơ chế secret an toàn và hạn chế quyền truy cập |

### Lệnh xem cấu hình không tạo container

```bash
# In mô hình Compose cuối cùng sau nội suy
docker compose --env-file env.empty -f compose.yaml config

# Chỉ kiểm tra tính hợp lệ, không in toàn bộ kết quả
docker compose --env-file env.empty -f compose.yaml config --quiet

# Xem trợ giúp phiên bản Compose đang dùng
docker compose version
docker compose config --help
```

Một số bản Compose hỗ trợ `docker compose config --environment` để hiện tập giá trị dùng nội suy. Tùy phiên bản, hãy xem `--help` và **không in các biến nhạy cảm** trong môi trường làm việc thật. Đối với lab chỉ có giá trị giả, lệnh `config` hiển thị cấu hình cuối cùng đủ để kiểm tra khác biệt unset/empty.

## 11. Bài tập tự kiểm tra

### Bài 1. Đọc đúng toán tử

Cho `RETRY_LIMIT=` trong env file. Dự đoán kết quả:

1. `${RETRY_LIMIT:-5}`
2. `${RETRY_LIMIT-5}`
3. `${RETRY_LIMIT:?must_set}`
4. `${RETRY_LIMIT?must_set}`

**Đáp án:** (1) `5`; (2) chuỗi rỗng; (3) báo lỗi; (4) chuỗi rỗng. Đây là giá trị **đã được đặt nhưng rỗng**.

### Bài 2. Biến không tồn tại

Trong cả shell và env file không có `IMAGE_TAG`. Dự đoán `${IMAGE_TAG}`, `${IMAGE_TAG-latest}` và `${IMAGE_TAG?missing}`.

**Đáp án:** `${IMAGE_TAG}` trở thành chuỗi rỗng (thường có cảnh báo), `${IMAGE_TAG-latest}` thành `latest`, còn `${IMAGE_TAG?missing}` báo lỗi vì biến chưa được đặt.

### Bài 3. Shell và env file

File `.env.test` có `APP_MODE=production` nhưng command gọi Compose trên bash là:

```bash
APP_MODE= docker compose --env-file .env.test config
```

Lúc nội suy, `APP_MODE` là unset, empty hay `production`?

**Đáp án:** **Empty**. Shell đã đặt `APP_MODE` thành chuỗi rỗng cho lệnh này và giá trị shell ưu tiên hơn file. Với `${APP_MODE:-dev}` ta thu `dev`; với `${APP_MODE-dev}` ta thu chuỗi rỗng.

### Bài 4. Phân biệt đầu vào Compose và environment container

File `--env-file` chứa `DB_HOST=db`. Compose file có service `api` nhưng không có `environment` hoặc `env_file`. Có chắc `DB_HOST` nằm trong container không?

**Đáp án:** **Không**. `--env-file` cho CLI Compose biết giá trị khi nội suy; nó không tự truyền mọi biến vào container. Cần cấu hình `environment: DB_HOST: "${DB_HOST}"` hoặc `env_file:` phù hợp ở cấp service.

### Bài 5. Runtime shell và escape

Trong Compose, `command: ["sh", "-c", "echo $APP_MODE"]` sẽ để shell của container luôn mở rộng `APP_MODE` chứ?

**Đáp án:** **Không chắc**. Compose có thể nội suy `$APP_MODE` từ môi trường host trước. Viết `"echo $$APP_MODE"` để giữ dấu `$` đến khi shell **trong container** thực thi; và bảo đảm biến `APP_MODE` được truyền vào container.

### Bài 6. CI phân biệt hai trường hợp test

Bạn muốn `REGION` **unset** thì dùng `global`, nhưng `REGION=` nghĩa là một testcase “không gắn vùng” và phải giữ rỗng. Nên dùng toán tử nào?

**Đáp án:** `${REGION-global}`. Dùng `:-` sẽ biến cả unset và empty thành `global`, làm mất phân biệt testcase.

### Bài 7. Triển khai một máy chủ

Ứng dụng có `APP_IMAGE` và `DATABASE_HOST` bắt buộc. Có nên dùng `${APP_IMAGE-default}` và `${DATABASE_HOST}` không?

**Đáp án:** Nếu hai giá trị không được rỗng, hãy dùng `${APP_IMAGE:?required}` và `${DATABASE_HOST:?required}` để lỗi sớm. Sau đó vẫn phải kiểm tra image có thật, kết nối network, healthcheck, secrets và dữ liệu volume; toán tử nội suy không thay thế kiểm thử triển khai.

## 12. Checklist trước khi áp dụng biến trong Compose

- [ ] Tôi xác định biến đang **unset**, **đã đặt rỗng** hay **đã đặt có nội dung**.
- [ ] Tôi dùng `:-` khi cả unset và empty đều cần fallback; dùng `-` khi chỉ unset mới fallback.
- [ ] Tôi dùng `:?` khi bắt buộc không rỗng; dùng `?` khi chỉ bắt buộc đã khai báo.
- [ ] Tôi hiểu `:+` và `+` khác nhau khi biến được đặt nhưng rỗng.
- [ ] Tôi đã kiểm tra biến shell có ghi đè `.env`/`--env-file` của lab không.
- [ ] Tôi phân biệt biến để **Compose nội suy** với biến thật được **truyền vào container** qua `environment`/`env_file`.
- [ ] Tôi dùng `$$` nếu muốn shell bên trong container mở rộng biến lúc runtime.
- [ ] Tôi đã dùng `docker compose config` với đúng project, file và env source để nhìn cấu hình cuối cùng.
- [ ] Tôi không giả định `restart` áp dụng environment mới; biết khi nào cần `up -d` để tạo lại container.
- [ ] Tôi bảo vệ secrets trong env file và output cấu hình; không đưa credentials thật vào Git hoặc log.
- [ ] Tôi không nhầm cập nhật env/image với thay đổi dữ liệu bền vững trong named volume.

**Ghi nhớ:** *Unset* nghĩa là biến chưa được cung cấp; *empty* nghĩa là biến đã được cung cấp nhưng bằng `""`. Trong Compose, **`:-` và `:?` đối xử với empty như thiếu**, còn **`-` và `?` phân biệt empty với unset**. Hãy dùng `docker compose config` với đầu vào kiểm soát được để xác minh trước khi chạy stack, nhất là khi cấu hình cổng, image, phụ thuộc, secrets hoặc điều kiện kiểm thử tích hợp.
