# Đọc cấu hình cuối cùng để xác minh kết quả thay vì suy luận từng tệp riêng lẻ

## 1. Vấn đề: đọc hai file riêng không cho thấy chắc chắn Compose sẽ chạy gì

Trong một dự án Docker Compose, bạn có thể có file nền `compose.yaml`, file dành cho developer `compose.dev.yaml` và file dành cho CI `compose.ci.yaml`. Một người xem từng file rồi suy luận: “File dev ở sau nên toàn bộ các trường của file nền bị thay thế”. Người khác lại cho rằng: “Mọi danh sách đều được nối lại”. **Cả hai kết luận đều quá đơn giản.**

Ví dụ, file nền khai báo:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8090:80"
    environment:
      APP_MODE: base
      LOG_LEVEL: info
```

File bổ sung:

```yaml
services:
  web:
    ports:
      - "127.0.0.1:8091:80"
    environment:
      APP_MODE: development
```

Nếu chạy:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

thì kết quả thường không phải “chỉ còn port 8091, chỉ còn biến APP_MODE”. Theo **quy tắc ghép cấu hình Compose**, cả hai host port khác nhau có thể cùng tồn tại, `APP_MODE` lấy giá trị ở file sau, còn `LOG_LEVEL` được giữ từ file trước.

Đây chính là nội dung bài **“Đọc cấu hình cuối cùng để xác minh kết quả thay vì suy luận từng tệp riêng lẻ”**, thuộc chương **Ghép và tái sử dụng cấu hình** của module **DEVOPS_DOCKER_COMPOSE**. Với stack nhiều container có network, volume, biến môi trường, healthcheck và secrets, việc suy đoán sai cấu hình đã ghép có thể gây:

- Vô tình publish thêm cổng host; database hoặc API mở rộng phạm vi truy cập.
- Đưa sai biến vào container, trỏ nhầm database hoặc sử dụng cấu hình không đúng môi trường.
- Thay nguồn mount của một đường dẫn chứa dữ liệu, khiến container thấy dataset khác.
- Vô tình giữ lại `depends_on`, healthcheck hoặc restart policy từ file nền.
- Chạy CI trên project/config khác với cấu hình đã kiểm tra, tạo lỗi khó tái hiện.

**Mục tiêu học tập:**

1. Biết **file nào tham gia**, thứ tự `-f` và đường dẫn được giải quyết thế nào.
2. Phân biệt ghép **mapping**, **scalar**, **sequence thông thường**, **sequence có quy tắc uniqueness** và những trường được thay thế đặc biệt.
3. Kiểm tra mô hình cuối bằng `docker compose config`, thay vì chỉ đọc nguồn YAML.
4. Nhận diện nội suy biến, `env_file`, profile, network/volume và các tùy chọn reset/override.
5. Phân biệt **mô hình Compose cuối cùng** với **tình trạng container đang chạy**, rồi xác minh bằng `ps`, `port`, `inspect`, `logs` và phép thử ứng dụng.
6. Xây quy trình preflight tái tạo được cho dev, kiểm thử tích hợp và triển khai một máy chủ.

> **Nguyên tắc cốt lõi:** Hãy coi **`docker compose ... config` với đúng toàn bộ tham số của thao tác dự định chạy** là bằng chứng về *mô hình cấu hình Compose đã được ghép và xử lý*. Nhưng nó không thay thế việc kiểm tra tài nguyên/runtime sau khi `up`.

## 2. Bản đồ cách Compose hình thành cấu hình hiệu lực

Một cách tư duy hữu ích:

```mermaid
flowchart TD
    A["Chọn tập file và đúng thứ tự<br/>-f compose.yaml -f compose.dev.yaml"] --> B["Nội suy biến của từng file<br/>shell / .env / --env-file"]
    B --> C["Áp dụng quy tắc merge Compose<br/>mapping, scalar, sequence, unique keys"]
    C --> D["Resolve / normalize model<br/>path, network, volume, service..."]
    D --> E["docker compose config<br/>Mô hình cuối để kiểm tra"]
    E --> F["docker compose up / run / build"]
    F --> G["Docker Engine tạo tài nguyên<br/>Container / network / volume / port"]
    G --> H["Quan sát runtime<br/>ps / port / inspect / logs / healthcheck"]
```

Cần phân biệt các tầng:

| Tầng | Câu hỏi kiểm chứng | Công cụ |
| --- | --- | --- |
| Đầu vào | Tôi truyền **những file nào, theo thứ tự nào**? | Xem chính lệnh CLI hoặc `COMPOSE_FILE` |
| Nội suy | `${APP_MODE:-dev}` lấy giá trị ở nguồn nào? | Kiểm tra shell, `--env-file`, `config` |
| Ghép YAML | `ports` được cộng thêm hay thay? `environment` giữ khóa nào? | **`docker compose config`** |
| Mô hình đã chuẩn hóa | Mount source, network, tên project, healthcheck ra sao? | `config`; đôi khi `--format json` |
| Áp dụng | Container đã được tạo lại? Image mới đã dùng? | `up`/`build`/`pull` với đúng bộ tham số |
| Runtime | Cổng thực, mount thực, env thực, readiness thực? | `ps`, `port`, `inspect`, `exec`, `logs` |

**Không phải mọi thứ trong file thứ hai đều được “ghi đè hoàn toàn”.** Compose áp dụng quy tắc riêng theo loại trường. Hãy dùng output cuối để kiểm chứng thay vì tự diễn giải từ hình thức YAML.

### 2.1. `config` không khởi chạy stack

Lệnh:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

chủ yếu đọc, xác thực, nội suy, ghép và xuất mô hình. Nó **không có nghĩa** đã:

- Pull hoặc build image.
- Tạo container hoặc gắn volume.
- Bind thành công cổng trên host.
- Đảm bảo secret file hoặc source bind mount thực sự dùng được ở runtime.
- Chạy healthcheck và xác nhận API/database đã sẵn sàng.

Nếu `config` chạy thành công mà `up` vẫn lỗi “port already allocated” hoặc bind mount thiếu file, không có mâu thuẫn: cấu hình có thể hợp lệ về mặt model nhưng không hợp lệ với **trạng thái host thực tế**.

## 3. File nào được chọn, thứ tự nào có ý nghĩa?

### 3.1. Khai báo file tường minh bằng nhiều `-f`

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

File xuất hiện **trước** là cơ sở; file **sau** được áp dụng theo quy tắc merge và có thể thay/ghép các trường tương ứng. Đổi thứ tự có thể đổi kết quả:

```bash
# Không nhất thiết tương đương với lệnh trước!
docker compose -f compose.dev.yaml -f compose.yaml config
```

Ví dụ `environment.APP_MODE` trong file cuối cùng có thể ghi đè giá trị đã có. Một file override nhiều khi **không tự chứa đầy đủ** (chỉ có một vài trường), nên đổi thứ tự có thể gây lỗi đường dẫn hoặc kết quả không mong muốn.

**Khuyến nghị:** Viết lệnh preflight và lệnh apply có **cùng tập `-f`, thứ tự, `-p`, profile và nguồn env**. Không kiểm tra với base+dev nhưng lại triển khai base+prod.

### 3.2. Compose tự nhận file nền và file override

Trong nhiều dự án, khi không truyền `-f` và không đặt `COMPOSE_FILE`, Compose tìm file chuẩn như `compose.yaml` rồi có thể tự nhận một file override quy ước như `compose.override.yaml` ở vị trí được hỗ trợ.

Điều này có nghĩa:

- `docker compose config` không truyền `-f` có thể nhận **khác tập file** với `docker compose -f compose.yaml config`.
- Một file `compose.override.yaml` còn sót trong workspace có thể thay đổi kết quả dù bạn chỉ nhìn `compose.yaml`.
- Tên file tùy chỉnh `compose.dev.yaml` **không mặc nhiên** được nạp chỉ vì nó ở cùng thư mục; phải khai báo theo cơ chế CLI/cấu hình đã chọn.

Nếu kết quả lệnh thường và lệnh có `-f` khác nhau, hãy kiểm tra **tập file được nạp**, chứ không kết luận Docker Compose “ghép không ổn định”.

### 3.3. `COMPOSE_FILE` và `-f`

Biến `COMPOSE_FILE` có thể chỉ định tập file Compose thay vì lặp nhiều `-f` trong từng lệnh. Khi lệnh CLI truyền `-f` tường minh, hãy coi đó là lựa chọn file của lệnh và kiểm tra tương tác/ưu tiên trong môi trường đang dùng.

Ví dụ cấu hình CI bằng biến có thể khó kiểm soát hơn một lệnh `-f` hiển thị rõ. Khi điều tra, ghi lại cả **command thực tế**, giá trị `COMPOSE_FILE`, project name và thư mục làm việc. Không dùng một file config lấy từ shell A để kết luận chính xác stack được chạy từ shell B.

### 3.4. Project name là một phần của ngữ cảnh

Ví dụ:

```bash
docker compose -p merge-reading-lab -f compose.yaml -f compose.dev.yaml config
```

`-p` chỉ định tên project, ảnh hưởng đến tên tài nguyên do Compose quản lý (container, network, volume theo cách đặt tên mặc định). Nó có ưu tiên cao đối với project name so với một `name:` trong model. Nhưng `-p` **không thay đổi các quy tắc merge** như việc `ports` được ghép.

Không suy ra mọi resource đều tự cô lập theo project nếu YAML khai báo `name:` cố định hoặc `external: true` cho network/volume. Cần kiểm tra cả model và tên thực của tài nguyên.

## 4. Quy tắc merge cần nắm để đọc output đúng

### 4.1. Mapping: ghép theo khóa, giá trị cùng khóa có thể bị thay

Ví dụ:

```yaml
# File nền
services:
  api:
    environment:
      APP_MODE: base
      LOG_LEVEL: info
```

```yaml
# File sau
services:
  api:
    environment:
      APP_MODE: development
      FEATURE_FLAG: "true"
```

Sau ghép, cấu hình service có thể tương đương:

```yaml
services:
  api:
    environment:
      APP_MODE: development
      LOG_LEVEL: info
      FEATURE_FLAG: "true"
```

`LOG_LEVEL` vẫn tồn tại vì file sau **không xóa khóa này**. `APP_MODE` nhận giá trị ở file sau vì cùng khóa. Mapping trong `labels` và nhiều nhóm thuộc tính có hành vi ghép tương tự.

**Cảnh báo:** Gán `environment: {}` ở file sau không nhất thiết có nghĩa xóa mọi biến của file trước. Khi muốn reset một phần cấu hình, cần dùng cách reset/override phù hợp được hỗ trợ và xác minh qua `config`.

### 4.2. Scalar: giá trị sau thường thay giá trị trước

Với các trường đơn như `image`, `restart` hoặc `mem_limit`, giá trị trong file sau thường thay giá trị trước theo nguyên tắc merge.

```yaml
# Base
services:
  web:
    image: nginx:stable-alpine
    restart: "no"
```

```yaml
# Override
services:
  web:
    restart: unless-stopped
```

Output cuối thường có `restart: unless-stopped`. Bạn không cần xóa service `web` và khai báo lại toàn bộ trường khác.

### 4.3. Sequence thông thường: thường được nối

Những field là danh sách có thể **cộng thêm** phần tử từ file sau. Nhưng không nên suy rộng rằng **mọi** sequence đều nối nguyên văn: một số loại phần tử có quy tắc uniqueness, một số field là ngoại lệ thay thế.

Ví dụ, `dns` và nhiều danh sách khác có hành vi thêm giá trị; khi nào thấy duplicate, thứ tự và chuẩn hóa còn phụ thuộc quy tắc Compose đối với field đó.

### 4.4. Ports: có quy tắc uniqueness, không phải “port sau chắc chắn đè port trước”

Ví dụ:

```yaml
# Base
services:
  web:
    ports:
      - "127.0.0.1:8090:80"
```

```yaml
# Override
services:
  web:
    ports:
      - "127.0.0.1:8091:80"
```

Hai mapping có **host port khác nhau**, nên kết quả có thể **giữ cả hai**. Compose xem một port mapping như một resource có khóa uniqueness từ các thuộc tính như `ip`, `target`, `published` và `protocol`; hai phần tử khác khóa không tự thay thế nhau chỉ vì cùng container port 80.

**Hậu quả bảo mật:** Người viết file dev tưởng đang “đổi port 8090 thành 8091”, nhưng có thể đã **publish thêm 8091 mà vẫn giữ 8090**. Trong production, điều tương tự có thể mở thêm host port cho API/database. Luôn đọc `services.web.ports` trong output cuối.

### 4.5. Volumes: phần tử có cùng mount target được xác định theo target

```yaml
# Base
services:
  web:
    volumes:
      - base_cache:/var/cache/nginx
```

```yaml
# Override
services:
  web:
    volumes:
      - dev_cache:/var/cache/nginx
```

Đây là hai volume mount có **cùng target `/var/cache/nginx`**. Với quy tắc uniqueness của volume mount, entry ở file sau có thể thay source của entry cũ tại cùng target. Container sẽ thấy **`dev_cache`** tại đường dẫn đó, không phải hai mount cùng target được cộng chồng vô nghĩa.

Điều này ảnh hưởng dữ liệu:

- `base_cache` có thể **vẫn được khai báo** ở top-level model, nhưng web không còn mount nó tại target đó sau override.
- Việc không nhìn thấy dữ liệu cũ trong container **không chứng minh volume cũ đã bị xóa**.
- Không chạy `down --volumes` để “sửa” khi không thấy dữ liệu; cần inspect nguồn mount thực tế và kiểm tra backup.

Quy tắc uniqueness theo target cũng quan trọng với mount kiểu bind/file configuration; phải kiểm tra loại/source sau merge thay vì chỉ nhìn hai dòng nguồn.

### 4.6. `command` và `entrypoint` là trường đặc biệt

Ví dụ:

```yaml
# Base
services:
  job:
    command: ["sh", "-c", "echo BASE"]
```

```yaml
# Override
services:
  job:
    command: ["sh", "-c", "echo DEV"]
```

Kết quả không phải danh sách 6 phần tử ghép từ cả hai command. **`command` được thay bằng command ở file sau**. `entrypoint` cũng có hành vi thay thế đặc biệt. Với `healthcheck.test`, phần lệnh test được thay theo khai báo sau, còn các thuộc tính healthcheck khác có thể được ghép theo khóa.

Nếu bạn thấy ứng dụng chạy sai PID 1 hoặc healthcheck gọi lệnh cũ, hãy xem **mô hình cuối** trước khi sửa Dockerfile.

### 4.7. Tóm tắt để tra nhanh

| Nhóm | Ví dụ | Kết quả thường cần dự đoán |
| --- | --- | --- |
| Mapping | `environment`, `labels` | Ghép khóa; khóa trùng nhận giá trị sau |
| Scalar | `image`, `restart` | Giá trị ở file sau thay thế |
| Sequence thường | Một số trường dạng danh sách | Có thể nối theo quy tắc field |
| Unique sequence | `ports` | Dựa vào khóa uniqueness, mapping khác host port có thể cùng tồn tại |
| Unique sequence | `volumes` | Dựa vào mount target; cùng target có thể thay source |
| Special replace | `command`, `entrypoint`, `healthcheck.test` | Lấy toàn bộ giá trị sau, không ghép mảng lệnh |
| Reset/override | YAML tag `!reset`, `!override` nếu phiên bản hỗ trợ | Có thể xóa/thay hoàn toàn một phần theo ý định |

**Bảng chỉ là khung hiểu.** Những trường khác như `secrets`, `configs`, `devices`, `networks`, `depends_on` có quy tắc riêng; không tự suy luận từ một hàng. Nếu quyết định ảnh hưởng data/security, kiểm tra output chuẩn hóa của phiên bản Compose thực tế.

## 5. Lab: ghép base + dev và xem model cuối bằng `config`

Lab dùng image thật `nginx:stable-alpine` và `busybox:1.36`. Bạn sẽ tạo:

- `compose.yaml`: file nền có service `web` và một job `smoke`.
- `compose.dev.yaml`: chỉ ghi các giá trị cần thay/ghép cho dev.

Không cần database thật hoặc secrets. Có named volume chỉ để quan sát source mount; không ghi dữ liệu quan trọng vào đó.

### 5.1. Chuẩn bị

Điều kiện:

1. Docker Compose V2 đã có.
2. Tạo **thư mục lab riêng**, ví dụ `compose-merge-reading-lab/`.
3. Nếu muốn chạy container sau bước kiểm tra cấu hình, Docker Engine phải chạy và có thể tải hai image trên.
4. Host port `127.0.0.1:8090` và `127.0.0.1:8091` chưa được sử dụng; nếu đang có service khác, chọn cặp port khác và sửa nhất quán ở hai file.
5. Không dùng project name `merge-reading-lab` nếu tên đó đang thuộc một stack khác trên cùng Engine.

**Không chạy `down --volumes`** để dọn lab khi bạn chưa xác nhận dữ liệu thuộc đúng project.

### 5.2. `compose.yaml` — cấu hình nền

```yaml
services:
  web:
    image: nginx:stable-alpine
    environment:
      APP_MODE: base
      LOG_LEVEL: info
    ports:
      - "127.0.0.1:8090:80"
    volumes:
      - site_cache:/var/cache/nginx
    networks:
      - frontend
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 10s
      timeout: 3s
      retries: 5
    restart: "no"

  smoke:
    image: busybox:1.36
    command: ["sh", "-c", "echo BASE_SMOKE; wget -qO- http://web:80/"]
    depends_on:
      web:
        condition: service_healthy
    networks:
      - frontend
    restart: "no"

networks:
  frontend:

volumes:
  site_cache:
```

Giải thích:

- `web` là Nginx, lắng nghe container port 80, có host mapping loopback 8090.
- `site_cache` là named volume tại `/var/cache/nginx`.
- Healthcheck chạy trong container Nginx và gọi cổng **80**, không gọi host port 8090.
- `smoke` là job hữu hạn dùng BusyBox để gọi `web:80` theo DNS service trên network `frontend`.
- `depends_on: service_healthy` giúp `smoke` được Compose khởi động sau khi web đạt healthcheck, không khẳng định mọi tác vụ nghiệp vụ về sau đều thành công.
- Biến `APP_MODE` và `LOG_LEVEL` chỉ để minh họa merge; Nginx mặc định không tự thay đổi hành vi dựa vào hai biến tùy ý này.

### 5.3. `compose.dev.yaml` — bổ sung cho dev

```yaml
services:
  web:
    environment:
      APP_MODE: development
      DEV_TRACE: "true"
    ports:
      - "127.0.0.1:8091:80"
    volumes:
      - dev_cache:/var/cache/nginx
    healthcheck:
      interval: 2s

  smoke:
    command: ["sh", "-c", "echo DEV_SMOKE; wget -qO- http://web:80/"]

volumes:
  dev_cache:
```

Chú ý **không** khai báo lại `image`, `networks` hoặc `depends_on`. Compose không xem đây là một service mới độc lập; những trường này được lấy từ file nền nếu merge không thay chúng.

### 5.4. Kiểm tra cấu hình hiệu lực mà chưa tạo tài nguyên

Chạy ngay tại thư mục lab:

```bash
# Kiểm tra cấu trúc sau nội suy, merge và chuẩn hóa
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml config --quiet

# In model cuối (YAML đã được chuẩn hóa)
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml config
```

Lệnh đầu xác nhận cấu hình có thể được xử lý; lệnh thứ hai để **đọc từng trường cuối cùng**.

Thêm lựa chọn xuất JSON:

```bash
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml config --format json
```

JSON hữu ích khi muốn máy kiểm tra các khóa như `services.web.environment`, `services.web.ports`, `services.web.volumes` và `services.web.healthcheck` mà không phải grep văn bản YAML. Các trường có thể được chuẩn hóa thành cấu trúc dài hơn so với cú pháp ngắn ban đầu.

Trong PowerShell 5.1, bạn có thể đưa **đầu ra của lệnh** qua `ConvertFrom-Json` nếu cần truy vấn có cấu trúc; trong bash có thể dùng trình xử lý JSON phù hợp, nhưng lab này không phụ thuộc vào công cụ ngoài Docker Compose.

### 5.5. Dự đoán rồi đối chiếu từng trường

**Bảng câu trả lời mong đợi** (không yêu cầu byte-for-byte của output YAML do thứ tự/kiểu chuẩn hóa có thể khác theo phiên bản):

| Trường trong model cuối | Giá trị kỳ vọng | Quy tắc |
| --- | --- | --- |
| `services.web.image` | `nginx:stable-alpine` | File dev không thay image |
| `services.web.environment.APP_MODE` | `development` | Mapping cùng khóa, file sau thắng |
| `services.web.environment.LOG_LEVEL` | `info` | Giữ khóa chỉ có ở base |
| `services.web.environment.DEV_TRACE` | `"true"` | Thêm khóa mới |
| `services.web.ports` | **Hai mapping:** host 8090→80 và 8091→80 | Hai published port khác nên cùng tồn tại |
| `services.web.volumes` tại `/var/cache/nginx` | Source là **`dev_cache`** | Unique key theo target, file sau thay source |
| `services.web.healthcheck.interval` | `2s` | File sau thay scalar |
| `services.web.healthcheck.test` | Lệnh `wget` từ base | File sau không định nghĩa lại test |
| `services.web.healthcheck.timeout` | `3s` | Kế thừa từ base |
| `services.smoke.command` | `DEV_SMOKE` rồi `wget` | Command thay hoàn toàn |
| `services.smoke.depends_on.web.condition` | `service_healthy` | File dev không thay dependency |
| `services.web.networks` | Có `frontend` | Kế thừa network |

**Điểm quan trọng nhất:** File dev chỉ có dòng `ports: ["127.0.0.1:8091:80"]` nhưng **không xóa** port 8090 của file nền. Nếu mục tiêu ban đầu là *thay* host port, đây là một lỗi thiết kế overlay cần sửa.

### 5.6. Kiểm tra lại khi đảo thứ tự file

Chỉ chạy `config`, **không `up`**:

```bash
docker compose -p merge-reading-lab \
  -f compose.dev.yaml -f compose.yaml config
```

Ở thứ tự này, `APP_MODE` có thể trở thành `base`, `healthcheck.interval` trở thành `10s` và `smoke.command` thành `BASE_SMOKE` vì base áp dụng sau. Những phần unique sequence có thể vẫn được ghép theo quy tắc riêng của chúng.

**Không coi đảo thứ tự là phương pháp triển khai môi trường.** Override thường được viết dựa trên cấu trúc base; thứ tự không phù hợp có thể tạo cấu hình khó hiểu hoặc lỗi path. Bước này chỉ để chứng minh **thứ tự có ảnh hưởng**.

### 5.7. Có cần chạy container để xác minh model không?

Để kiểm tra quy tắc merge, **`config` là đủ**; không cần tạo container, network hay volume. Nếu muốn thực hành thêm và máy lab có Engine hoạt động:

```bash
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml \
  up -d --wait web

docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml ps

# Từ chính Docker host, thử hai host port
curl -sS http://127.0.0.1:8090/
curl -sS http://127.0.0.1:8091/
```

Hai URL dự kiến đều trả trang chào mặc định Nginx vì cả hai host port được publish tới **cùng container port 80**. Trên PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`; dùng `curl.exe` để giữ cùng cú pháp với ví dụ.

Với Compose phiên bản không hỗ trợ `--wait`, dùng `up -d web` rồi kiểm tra `ps` và health/log cho đến khi web ready.

### 5.8. Job nội bộ và mount thực tế

Sau khi `web` đã healthy, chạy job smoke (one-off):

```bash
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml \
  run --rm --no-deps smoke
```

Output dự kiến có `DEV_SMOKE` và HTML Nginx. `--no-deps` phù hợp **chỉ vì** `web` đã được start và kiểm tra ở bước trước; nếu chạy job từ đầu, bỏ `--no-deps` và để phụ thuộc được quản lý đúng.

Để xác minh mount ở runtime thay vì chỉ đọc `config`, với bash/zsh:

```bash
cid="$(docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml ps -q web)"

docker inspect --format '{{json .Mounts}}' "$cid"
```

Trong `.Mounts` hãy tìm `Destination=/var/cache/nginx` và nguồn volume liên quan đến `dev_cache`. Tên volume thực tế có thể có prefix project, ví dụ `merge-reading-lab_dev_cache`. **Không kết luận `site_cache` đã bị xóa chỉ vì không còn được mount tại đích của web.**

### 5.9. Dọn đúng project

```bash
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml down
```

`down` thông thường giữ named volumes. Trong lab không có dữ liệu nghiệp vụ cần xóa; dù vậy **không dùng `down --volumes` theo phản xạ**, vì thao tác phá hủy dữ liệu là một quyết định riêng. Nếu đã chạy nhiều bộ `-f` khác nhau, dùng đúng bộ file và project khi kiểm tra/dọn tài nguyên.

## 6. Nếu thực sự muốn **xóa** hoặc **thay hoàn toàn** một trường

Khi đọc `config` thấy một giá trị không mong muốn còn lại, đôi lúc mục tiêu thật sự là **reset** hoặc **thay hẳn** danh sách, chứ không phải merge.

### 6.1. `!reset`: đưa trường về giá trị rỗng

Ví dụ file bổ sung muốn loại bỏ toàn bộ host port của service:

```yaml
services:
  web:
    ports: !reset []
```

Ý định là reset `ports` về danh sách rỗng sau merge; điều này hữu ích trong CI khi test runner nằm cùng Compose network và **không cần publish cổng host**.

Lưu ý tag `!reset` là tính năng cú pháp Compose YAML chuyên biệt, không phải YAML thuần mà mọi công cụ đều hiểu. Hãy xác minh **phiên bản Compose CLI** và dùng `docker compose config` để bảo đảm output cuối thật sự không có host port.

### 6.2. `!override`: thay hoàn toàn trường, kể cả danh sách

Với Compose V2 có hỗ trợ tag `!override` (được bổ sung trong dòng Compose V2 từ phiên bản **2.24.4**), bạn có thể yêu cầu:

```yaml
services:
  web:
    ports: !override
      - "127.0.0.1:8091:80"
```

Khi được hỗ trợ, ý định là **chỉ còn port 8091→80** thay vì nối với port 8090. Nếu version cũ không hỗ trợ, `config` có thể báo lỗi. Không đưa tag mới vào stack production trước khi kiểm tra phiên bản Compose ở môi trường đích.

### 6.3. Cẩn thận khi reset các trường khác

`ports`, `environment`, `volumes`, `secrets` và `depends_on` có thể ảnh hưởng đến nhiều tầng:

- Xóa port mapping có thể khiến công cụ ở Docker host không gọi được API.
- Xóa môi trường có thể làm ứng dụng dùng mặc định sai.
- Xóa mount có thể làm dữ liệu mới ghi vào writable layer container thay vì volume bền vững.
- Xóa secret mount có thể làm ứng dụng khởi động không thành công.
- Xóa dependency/healthcheck có thể tạo race condition.

**Quy trình an toàn:** Xác định ý định → sửa overlay → chạy `config` đúng bộ file → so từng trường quan trọng → chỉ sau đó `up` và smoke test. Nếu thay nguồn mount của database, cần xem dữ liệu và phương án backup/rollback trước.

### 6.4. Không ép merge bằng cách xóa nhầm khóa top-level

Một số bạn sửa file base để bỏ cổng hoặc volume phục vụ dev. Cách đó có thể làm hỏng môi trường khác. Nếu có thể, tổ chức base tối thiểu theo **giá trị chung và an toàn**, còn publish port/bind source tùy môi trường ở file chuyên biệt. Điều này giảm số lượng dòng cần reset sau khi merge.

## 7. Nội suy biến xảy ra trước khi file được merge

Đây là một trong những nguyên nhân khó nhìn thấy nhất khi chỉ đọc YAML thô.

### 7.1. Mỗi file được nội suy theo nguồn biến

Ví dụ file nền:

```yaml
services:
  api:
    environment:
      API_MODE: "${API_MODE:-base}"
```

File dev:

```yaml
services:
  api:
    environment:
      API_MODE: "${API_MODE:-development}"
```

Khi shell **không đặt `API_MODE`** (và không có nguồn nội suy nào khác), file nền nội suy thành `base`, file dev thành `development`; sau đó merge chọn `development` vì file dev ghi đè cùng khóa.

Nhưng nếu shell gọi Compose có:

```bash
export API_MODE=production
```

thì **cả hai file** có thể nội suy `API_MODE=production` trước khi merge. Kết quả cuối là `production`, **không phải development**, dù file dev đứng sau.

Ở PowerShell:

```powershell
$env:API_MODE = "production"
```

Khi kiểm thử, dùng terminal sạch và xác định có biến shell/`.env`/`--env-file` nào đang ảnh hưởng kết quả. **Không suy ra giá trị cuối chỉ từ default trong biểu thức `${VAR:-default}`.**

### 7.2. `--env-file` khác `env_file:` của service

Giả sử có file `values.dev.env`:

```dotenv
APP_MODE=development
LOG_LEVEL=debug
```

CLI:

```bash
docker compose --env-file values.dev.env \
  -f compose.yaml -f compose.dev.yaml config
```

`--env-file` cung cấp nguồn **nội suy các biểu thức Compose**. Nó **không tự đưa mọi khóa trong file vào container**. Muốn một biến có mặt trong runtime, cấu hình service phải dùng `environment`/`env_file` hoặc cơ chế cấp biến tương ứng.

Ngược lại:

```yaml
services:
  api:
    env_file:
      - runtime.env
```

`env_file:` ở service là cách cấp môi trường **cho container** từ file tương ứng. Compose có thể giải quyết nội dung đó khi xuất `config`; cần lưu ý nội dung env file có thể xuất hiện trong output, kể cả thông tin nhạy cảm nếu người vận hành đã thiết kế sai.

Nếu một tên biến xuất hiện ở nhiều nơi, hãy phân biệt **nguồn cho nội suy cấu hình** với **quy tắc ghi đè runtime environment**. Đổi `--env-file` không nhất thiết đổi container nếu YAML không tham chiếu biến tương ứng.

### 7.3. Unset và empty có thể cho kết quả khác nhau

```yaml
services:
  api:
    environment:
      A: "${MY_VALUE:-fallback-if-unset-or-empty}"
      B: "${MY_VALUE-fallback-only-if-unset}"
```

Nếu `MY_VALUE` **được đặt thành chuỗi rỗng**, kết quả `A` dùng fallback, trong khi `B` nhận chuỗi rỗng. Nếu hoàn toàn unset, cả hai dùng fallback tương ứng.

Điều này dễ ảnh hưởng đến `build.args`, image tag, host port và đường dẫn bind mount. Dùng:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

để xem giá trị cuối, thay vì đọc biểu thức chưa được nội suy.

### 7.4. Bảo mật khi xuất cấu hình

`docker compose config` và `config --format json` có thể hiển thị giá trị môi trường đã nội suy hoặc đường dẫn secret. **Không đẩy nguyên output lên CI log công khai** khi chứa credentials, token, URL riêng hoặc dữ liệu nhạy cảm.

Một số phiên bản Compose hỗ trợ các tùy chọn trong `docker compose config --help` giúp kiểm soát cách resolve env file, nội suy hoặc chuẩn hóa. Chỉ dùng khi hiểu mục đích; mặc định, mục tiêu bài là **xác minh cấu hình hiệu lực**, không che hoặc thay dữ liệu để có một output “đẹp”.

## 8. Đường dẫn tương đối và nhiều file: xem đường dẫn **sau resolve**

Nếu file nền chứa:

```yaml
services:
  api:
    build:
      context: ./api
    volumes:
      - ./config:/app/config:ro
```

và file override nằm trong một thư mục khác:

```text
workspace/
├── compose.yaml
├── config/
├── api/
└── environments/
    └── compose.dev.yaml
```

thì đừng mặc nhiên cho rằng path tương đối trong override được giải quyết theo **thư mục của override**. Khi dùng nhiều file qua `-f`, Compose có quy tắc đường dẫn dựa trên **base file** (thường là file đầu tiên), trừ khi dùng project directory/cơ chế đặc biệt phù hợp.

Ví dụ:

```bash
docker compose -p paths-lab \
  -f compose.yaml -f environments/compose.dev.yaml config
```

Trong output `config`, hãy đọc `build.context` và `volumes.source` đã được giải quyết thành đường dẫn gì. Việc đổi thứ tự `-f` có thể không chỉ đổi giá trị merge mà còn làm đổi **gốc tính path**.

### Bẫy nguy hiểm với bind mount

Giả sử bạn định mount file `./config/app.yaml` nhưng cuối cùng model lại có source `./configs/app.yaml` hoặc đường dẫn bên ngoài workspace. Với bind mount dạng ngắn, source file chưa tồn tại có thể bị tạo nhầm thành **thư mục host** khi container được tạo. `config` có thể xác nhận path cuối nhưng **không xác nhận source tồn tại và đúng kiểu file**.

Khi file cấu hình host bắt buộc có thật, ưu tiên:

```yaml
services:
  api:
    volumes:
      - type: bind
        source: ./config/app.yaml
        target: /etc/app/app.yaml
        read_only: true
        bind:
          create_host_path: false
```

Việc này giúp tránh tự tạo host directory khi source thiếu, đồng thời hạn chế quyền ghi từ container. Tuy nhiên phải kiểm tra đúng daemon host, symlink, quyền file và path thực tế. **Merge đúng cú pháp không bảo đảm mount an toàn.**

### Với remote Docker context

Nguồn bind mount thuộc filesystem của **Docker Engine host**, có thể khác máy đang chạy CLI. Đừng dùng source path của laptop để đoán container trên remote daemon sẽ thấy gì. Một số dạng relative host path được giới hạn cho local runtime theo quy tắc Compose. Việc chẩn đoán phải ghi rõ `docker context show` và đường dẫn target/source cuối.

## 9. Profiles, services và tài nguyên trong model cuối

### 9.1. Profile là điều kiện kích hoạt, không phải phép merge xóa service

Ví dụ:

```yaml
services:
  api:
    image: nginx:stable-alpine

  debug:
    image: busybox:1.36
    profiles: ["tools"]
    command: ["sh", "-c", "echo debug"]
```

`debug` vẫn là một **service definition** trong model Compose, nhưng profile quyết định khi nào service ấy được kích hoạt theo lệnh. Tùy lệnh và phiên bản, `docker compose config` có thể vẫn hiển thị service thuộc profile chưa kích hoạt; đừng kết luận `up` sẽ khởi chạy nó chỉ vì bạn nhìn thấy trong model.

Với:

```bash
docker compose --profile tools -f compose.yaml config
```

bạn đang thay đổi ngữ cảnh profile. Đối chiếu bằng `config --profiles` nếu phiên bản hỗ trợ và dùng `docker compose ps -a` để kiểm tra container **thực tế** sau khi khởi chạy.

### 9.2. Top-level resources có thể được giữ dù không còn mount

Trong lab, sau khi file dev thay source mount `site_cache` bằng `dev_cache` tại cùng target, top-level `volumes.site_cache` vẫn có thể còn trong model vì bạn không xóa định nghĩa đó.

Đừng nhầm:

- **Được khai báo trong model:** một volume/network/secret có entry ở top-level.
- **Được service tham chiếu trong model cuối:** service dùng volume/network/secret ấy.
- **Đã được tạo trên Docker Engine:** resource thực sự tồn tại.
- **Đang được container mount/sử dụng:** inspect runtime xác minh.

Đây là bốn câu hỏi khác nhau. Với data bền vững, đừng quyết định xóa resource chỉ từ việc nó không còn được mount trong cấu hình mới.

### 9.3. Network và DNS của service sau merge

Nếu base gắn `api` với network `backend` còn file dev bổ sung `frontend`, cần đọc final `services.api.networks` để biết chính xác service có những network nào. Đặt network khác có thể làm client không phân giải được service `db` hoặc làm lộ đường kết nối ngoài ý muốn.

Tên service trong network nội bộ Compose thường là cơ sở DNS phù hợp, ví dụ `db:5432` và `cache:6379`. Không dùng `localhost` của API container để gọi một container DB khác. Cũng không suy ra port host đã publish chỉ từ `expose` trong model.

### 9.4. Secrets và configs cần kiểm tra cả hai cấp

Ví dụ mô hình:

```yaml
services:
  api:
    image: example/api:1.0  # Minh họa
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

Nếu file override thay `secrets` của service hoặc khai báo resource cùng tên nhưng khác nguồn, cần kiểm tra model cuối gồm **tham chiếu của service** và **định nghĩa top-level**. Một secret không được mount có thể khiến ứng dụng khởi động lỗi; một secret bị thay source có thể khiến container dùng dữ liệu khác môi trường.

Không giả định `config` kiểm tra được nội dung file secret, quyền đọc hoặc tính hợp lệ của credentials. Giữ secret files ngoài Git, giới hạn quyền và tránh in output nhạy cảm.

## 10. Khi tái sử dụng bằng anchor, `extends` hoặc `include`

Ngoài nhiều `-f`, cấu hình có thể dùng các cơ chế tái sử dụng, khiến việc chỉ đọc một đoạn YAML càng dễ thiếu thông tin.

### 10.1. YAML anchors và trường `x-`

Ví dụ trong **một file**:

```yaml
x-common-env: &common-env
  LOG_LEVEL: info
  APP_REGION: local

services:
  api:
    image: example/api:1.0
    environment:
      <<: *common-env
      APP_MODE: api

  worker:
    image: example/worker:1.0
    environment:
      <<: *common-env
      APP_MODE: worker
```

YAML anchor được xử lý trong phạm vi YAML document/file theo quy tắc parser. Không giả định alias trong file khác tự tham chiếu được anchor từ `compose.yaml`. Field `x-` là vùng extension để tổ chức cấu hình; muốn biết môi trường cuối của `api` hoặc `worker`, hãy đọc `config`.

### 10.2. `extends` không giống việc copy nguyên một file

`extends` cho phép service dùng/ghép định nghĩa của service khác trong cùng file hoặc file tham chiếu tùy cấu hình được hỗ trợ. Nhưng resource như network/volume/secret mà service tham chiếu vẫn cần được khai báo/đáp ứng hợp lệ ở model cuối; không nên nghĩ “extends là copy trọn cả project”.

Vì thế, khi dùng `extends`:

- Kiểm tra service đã được resolve ra các trường gì.
- Kiểm tra resource top-level có tồn tại và đúng source không.
- Kiểm tra service cuối cùng thực sự dùng image/command/environment/healthcheck nào.

### 10.3. `include` khác ghép overlay `-f`

Compose có cơ chế `include` trong các phiên bản hỗ trợ để nạp thêm định nghĩa Compose theo mô hình module. Nó **không nên được hiểu là một file override thông thường ở cuối danh sách `-f`**. Mục đích và quy tắc xử lý tên resource/đụng độ có khác biệt.

Nếu dự án phối hợp `include`, `extends` và nhiều `-f`, output của `docker compose config` với phiên bản CLI đang chạy là cách thực tế để nhìn toàn bộ service/resource đã được resolve. Đừng sửa cấu hình bằng cách đoán thứ tự của các cơ chế này.

## 11. Phân biệt model cuối với container đang chạy

Đọc `config` đúng là bước bắt buộc để biết **định nghĩa dự kiến**; nhưng khi stack đang chạy, cần thêm một bước chứng minh **định nghĩa đã được áp dụng**.

### 11.1. Những tình huống model đúng mà runtime vẫn khác

| Hiện tượng | Vì sao `config` chưa đủ? | Cách kiểm chứng |
| --- | --- | --- |
| Đổi `environment` nhưng app vẫn thấy biến cũ | Container cũ chưa được recreate | `up -d`, so container ID, `exec printenv` |
| Đổi `build.args` nhưng artifact vẫn cũ | Chưa build lại image rồi chạy container từ image mới | `build`/`up --build`, so image ID và file artifact |
| Cổng 8091 có trong model nhưng `up` lỗi | Host port bị ứng dụng/container khác chiếm | `ps`, `docker compose port`, kiểm tra host socket |
| Mount trong model là dev volume nhưng dữ liệu cũ chưa thấy | Source mount đã đổi; dữ liệu cũ ở volume khác | `docker inspect .Mounts`, kiểm tra volume và backup |
| `depends_on` có healthcheck nhưng API lỗi sau startup | Healthcheck chỉ cho biết trạng thái tại thời điểm kiểm tra | `ps`/logs, timeout/retry, smoke test |
| `secrets` có khai báo nhưng app không đọc được | File source/quyền mount hoặc secret ID sai | Kiểm tra file host, quyền, path runtime |
| Model có service dưới profile nhưng nó không chạy | Profile chưa được kích hoạt hoặc không được chọn | `--profile`, `ps -a`, command thực tế |

### 11.2. Không dùng `restart` để áp dụng YAML mới

Nếu bạn sửa `environment`, `ports`, `volumes` hoặc `healthcheck` trong file dev, rồi chỉ gọi:

```bash
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml restart web
```

thì `restart` chủ yếu dừng/khởi động lại **container hiện có**; nó không phải thao tác tái tạo container theo model mới. Hãy dùng `up -d` phù hợp để áp dụng config; với thay đổi ảnh hưởng image build, cần build/pull đúng image trước.

### 11.3. Xác minh runtime có cấu trúc

Trong lab ở phần 5:

```bash
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml ps

docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml logs --tail=50 web

docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml port web 80
```

Khi một container port được publish qua **nhiều** host ports, `docker compose port web 80` có thể không trình bày toàn bộ mapping theo cách bạn kỳ vọng ở mọi phiên bản. Dùng `ps` hoặc `docker inspect .NetworkSettings.Ports` nếu cần kiểm kê **tất cả** published bindings.

Để inspect:

```bash
cid="$(docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml ps -q web)"

docker inspect --format '{{json .NetworkSettings.Ports}}' "$cid"
docker inspect --format '{{json .Mounts}}' "$cid"
docker inspect --format '{{json .Config.Env}}' "$cid"
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$cid"
```

**Cẩn trọng:** `.Config.Env` có thể chứa biến nhạy cảm được cấp khi tạo container. Không đưa output này lên log công khai hoặc chia sẻ ngoài nhóm có quyền.

## 12. Quy trình preflight dùng được cho dev, CI và production

### Bước 1. Ghi lại nguồn cấu hình

Trước khi triển khai, xác định:

- Docker context/Engine nào sẽ chạy.
- Project name (`-p`, `COMPOSE_PROJECT_NAME` hoặc `name:`).
- Danh sách file `-f` **đúng thứ tự**.
- `--env-file`, giá trị shell và các profile được bật.
- Docker Compose version, đặc biệt nếu dùng `!reset`/`!override` hoặc tính năng mới.

Không cần đưa credentials vào báo cáo, chỉ ghi **nguồn quản lý** và tên biến cần có.

### Bước 2. Tạo một lệnh `config` đúng bản triển khai

Ví dụ dev:

```bash
docker compose -p myapp-dev \
  --env-file values.dev.env \
  -f compose.yaml -f compose.dev.yaml config --quiet

docker compose -p myapp-dev \
  --env-file values.dev.env \
  -f compose.yaml -f compose.dev.yaml config
```

Nếu lệnh apply sẽ dùng profile đặc biệt, thêm **cùng `--profile`** vào preflight. Dùng cùng working directory và base file để path không đổi.

### Bước 3. Kiểm tra theo checklist trường quan trọng

| Nhóm | Điều cần xác nhận trong model cuối |
| --- | --- |
| Images/build | Đúng `image` tag/digest, `build.context`, `build.args`, target |
| Env | Đúng khóa, giá trị mặc định, biến rỗng/unset, nguồn `env_file` |
| Ports | Đúng toàn bộ host IP/port → container port, không publish thêm |
| Networks | Đúng network membership, DNS/service aliases, internal/external |
| Volumes/binds | Đúng source, target, RW/RO, không đổi nhầm volume chứa dữ liệu |
| Secrets/configs | Đúng resource top-level, service references và đường dẫn file |
| Health | `healthcheck.test`, interval/timeout/retries và tiêu chí readiness |
| Dependencies | `service_started`/`service_healthy`/`service_completed_successfully` |
| Lifecycle | `command`, `entrypoint`, restart/stop policy, profiles |

### Bước 4. Xác nhận điều kiện host và quyền truy cập

`config` không chiếm port hay thử đọc mọi file. Trước `up`:

- Kiểm tra host ports không xung đột.
- Kiểm tra bind sources thực sự tồn tại và đúng loại; tránh tự tạo thư mục host ngoài ý muốn.
- Xác nhận volume/backup nếu đổi source mount hoặc image database.
- Kiểm tra secrets/registry credentials đã được cấp theo kênh an toàn.
- Xác nhận tài nguyên host đáp ứng disk, RAM và policy network.

### Bước 5. Áp dụng đúng bộ tham số, rồi smoke test

Ví dụ khung (chỉ dùng với stack đã có file và image hợp lệ):

```bash
docker compose -p myapp-dev \
  --env-file values.dev.env \
  -f compose.yaml -f compose.dev.yaml up -d --wait

docker compose -p myapp-dev \
  --env-file values.dev.env \
  -f compose.yaml -f compose.dev.yaml ps
```

`up --wait` chờ running/healthy theo healthcheck có sẵn; nó **không thay kiểm thử nghiệp vụ**. Sau đó thử request thật, kết nối DB/cache qua tên service, xác minh secret, mount và log của ứng dụng. Nếu image được build từ mã nguồn, bảo đảm build đúng trước khi `up`; nếu dùng registry, pull/chọn đúng tag/digest theo pipeline.

### Bước 6. Giữ bằng chứng và rollback

Khi triển khai production:

- Giữ bản cấu hình cuối **đã loại dữ liệu nhạy cảm**, phiên bản image/digest, project/file order và kết quả smoke test.
- Có kế hoạch rollback image/config nhưng hiểu rằng **rollback image không tự rollback database/volume**.
- Không dùng `down --volumes` như cách sửa mọi sự cố.
- Nếu deploy thất bại, thu `ps`, `logs`, `inspect` và thời điểm lỗi trước khi recreate/xóa container.

## 13. Các lỗi thường gặp khi suy luận từ từng file riêng lẻ

| Triệu chứng | Giả định sai | Xác minh/cách sửa |
| --- | --- | --- |
| Cả 8090 và 8091 cùng mở | “Port trong file dev tự đè port base” | Đọc `config.services.web.ports`; dùng `!override`/`!reset` nếu phù hợp |
| `LOG_LEVEL=info` vẫn còn | “File dev chỉ đặt APP_MODE nên biến khác biến mất” | Mapping merge giữ khóa không bị ghi đè |
| Dữ liệu ở `site_cache` không thấy | “Dev chỉ thêm volume, không đổi source cũ” | Mount cùng target được thay bằng `dev_cache`; inspect `.Mounts` |
| Smoke in `BASE_SMOKE` thay vì `DEV_SMOKE` | File order sai hoặc không nạp override | Xem `-f` và `config.services.smoke.command` |
| `APP_MODE=production` dù default dev | Shell/`.env`/`--env-file` đã nội suy giá trị trước merge | Kiểm tra nguồn biến, `config` |
| `docker compose config` khác khi bỏ `-f` | Có file override mặc định hoặc `COMPOSE_FILE` | Ghi rõ tập file; không đổi lệnh giữa preflight và up |
| Mount source resolve sai folder | Base path/`--project-directory`/file order khác dự kiến | Đọc đường dẫn đã resolve trong `config` |
| `config` PASS, `up` lỗi port allocated | Host port đã có process khác bind | Kiểm tra host socket, đổi mapping hoặc dừng đúng process |
| `config` PASS, app không đọc được secret | Model hợp lệ nhưng source file/quyền sai | Kiểm tra secret source và quyền runtime |
| Service debug có trong `config` nhưng không chạy | Profile không kích hoạt | Xem `--profile` và `ps` |
| `restart` không áp dụng env/ports mới | Restart không recreate container | Dùng `up` với đúng file, đối chiếu container ID |
| CI job kết nối nhầm DB | Tên project/network/env_file sai, hoặc network external dùng chung | Kiểm tra model cuối, project, DNS, volume và secrets |
| `ports: []` vẫn giữ port base | Danh sách rỗng không tự đồng nghĩa reset trong merge | Dùng cơ chế `!reset` được hỗ trợ, xem `config` |
| `image` đúng nhưng container vẫn chạy code cũ | Image chưa build/pull hoặc container chưa cập nhật | So image ID/digest, `up --build` hoặc pull theo pipeline |

### Bộ lệnh kiểm tra ngắn

```bash
# Kết quả cuối, dùng một bộ tham số nhất quán
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml config --quiet

docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml config --format json

# Chỉ liệt kê tên service trong model
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml config --services

# Kiểm tra container thực tế sau khi up
docker compose -p merge-reading-lab \
  -f compose.yaml -f compose.dev.yaml ps -a
```

Lệnh `config --services` hữu ích để biết model có những service definition nào; **không** chứng minh tất cả service được khởi chạy (vì profile/lựa chọn service). Với các output có thể chứa secrets, tránh in lên pipeline công khai.

## 14. Bài tập dự đoán kết quả

### Bài 1. Merge biến theo khóa

File base:

```yaml
services:
  api:
    environment:
      APP_ENV: base
      LOG_LEVEL: info
```

File override:

```yaml
services:
  api:
    environment:
      APP_ENV: staging
      FEATURE_X: "true"
```

**Câu hỏi:** Ba biến sau merge là gì?

**Đáp án:** `APP_ENV=staging`, `LOG_LEVEL=info` và `FEATURE_X="true"`. Mapping được ghép theo khóa, khóa trùng nhận giá trị sau.

### Bài 2. Thay host port hay thêm host port?

Base có `ports: ["127.0.0.1:8080:80"]`; override có `ports: ["127.0.0.1:8081:80"]`. Có chắc cuối cùng chỉ còn 8081 không?

**Đáp án:** Không. Hai published port khác nhau có thể cùng có mặt vì uniqueness của port mappings. Phải đọc output `docker compose config`. Nếu muốn chỉ 8081, cân nhắc `!override` (đúng version) hoặc thiết kế lại base.

### Bài 3. Volume cùng target

Base mount `db_data:/var/lib/db`, override mount `test_data:/var/lib/db`. Dữ liệu `db_data` có tự bị xóa không?

**Đáp án:** Không tự động. Model cuối có thể chọn `test_data` tại cùng target theo quy tắc uniqueness. `db_data` có thể vẫn tồn tại; cần inspect và kiểm soát dữ liệu, không suy ra xóa.

### Bài 4. `command` của file sau

Base có `command: ["sh", "-c", "echo A"]`, override có `command: ["sh", "-c", "echo B"]`. Docker có chạy cả A và B không?

**Đáp án:** Không. `command` từ file sau thay toàn bộ command cũ; mong đợi chỉ chạy `echo B` nếu lệnh/container khởi chạy thành công.

### Bài 5. Nội suy trước merge

Base có `APP_MODE: "${APP_MODE:-base}"`, override có `APP_MODE: "${APP_MODE:-dev}"`. Shell đặt `APP_MODE=prod`. Giá trị cuối là gì?

**Đáp án:** `prod` theo giá trị từ shell (nếu không có yếu tố khác tác động), vì từng file được nội suy trước merge. Không nên chỉ đọc fallback `dev` ở file sau.

### Bài 6. `config` thành công nhưng `up` lỗi

`docker compose config --quiet` đạt, nhưng `up` báo `port is already allocated`. Điều này chứng minh parser/merge sai không?

**Đáp án:** Không. `config` không thử bind cổng host; `up` mới yêu cầu Engine tạo mapping. Cần kiểm tra host port đang bị sử dụng, không sửa merge theo suy đoán.

### Bài 7. Profiles và service list

`docker compose config --services` có tên `debug` thuộc profile `tools`, nhưng `docker compose up -d` mặc định không tạo `debug`. Có mâu thuẫn không?

**Đáp án:** Không. Service definition có thể nằm trong model nhưng không được kích hoạt bởi profile. Kiểm tra `--profile`, service được chọn và `docker compose ps -a`.

### Bài 8. Chẩn đoán cấu hình dev vs production

Người quản trị chạy `docker compose -f compose.yaml -f compose.dev.yaml config` rồi deploy bằng `docker compose -f compose.yaml -f compose.prod.yaml up -d`. Có thể dùng output preflight dev để xác minh production không?

**Đáp án:** Không. Hai lệnh dùng **bộ file khác nhau**. Phải chạy `config` với chính `compose.prod.yaml`, cùng `-p`/`--env-file`/profile/context, rồi mới triển khai và kiểm thử runtime.

### Bài 9. Reset danh sách

CI không cần publish cổng host nhưng base có `ports`. File CI dùng `ports: []`; output vẫn có port base. Làm gì?

**Đáp án:** Dùng cách reset/override đúng theo Compose version (ví dụ `ports: !reset []`) hoặc chuyển host port ra file môi trường thay vì base. Luôn kiểm tra `config` cuối.

### Bài 10. Cấu hình cuối khác runtime

Bạn sửa `APP_ENV` trong overlay, `docker compose config` đã hiển thị giá trị mới, nhưng `docker compose exec api printenv APP_ENV` vẫn là giá trị cũ. Có phải merge sai?

**Đáp án:** Không nhất thiết. Có thể container cũ chưa được recreate. Dùng `docker compose up -d` với cùng bộ tham số để áp dụng thay đổi, sau đó so container ID và runtime env; `restart` không thay cấu hình container đã tạo.

## 15. Checklist dùng ngay trước khi chạy `up` hoặc `build`

- [ ] Tôi biết **đúng tất cả file được nạp**, thứ tự `-f` và có/không có override mặc định.
- [ ] Tôi dùng cùng project name, Docker context, working directory và source env khi `config` và khi deploy.
- [ ] Tôi hiểu mapping như `environment` được ghép theo khóa, không tự xóa khóa không nhắc lại.
- [ ] Tôi đã đọc **toàn bộ** `ports` để tránh publish thêm host port ngoài ý định.
- [ ] Tôi đã đọc **source và target** của từng mount, đặc biệt mount database/volume chứa dữ liệu bền vững.
- [ ] Tôi biết `command`, `entrypoint` và `healthcheck.test` có quy tắc thay đặc biệt.
- [ ] Tôi đã xem `healthcheck`, `depends_on` và `restart` cuối cùng thay vì chỉ một file.
- [ ] Tôi kiểm tra nội suy biến shell, `.env`, `--env-file` trước merge và phân biệt với `env_file` của service.
- [ ] Tôi dùng `docker compose config --quiet` và kiểm tra model bằng `config`/`--format json`.
- [ ] Tôi không coi `config` là bằng chứng cổng đã bind, secret đã mount hoặc service đã healthy.
- [ ] Tôi chú ý đường dẫn tương đối được resolve theo base/project directory và kiểm tra source bind host thực sự tồn tại.
- [ ] Tôi kiểm tra profile, network, DNS service, top-level volumes/secrets/configs và các tham chiếu service sau merge.
- [ ] Nếu muốn xóa/thay hoàn toàn danh sách, tôi dùng `!reset`/`!override` đúng phiên bản và xác minh output.
- [ ] Tôi không in giá trị nhạy cảm từ `config`, `inspect .Config.Env` hoặc log CI.
- [ ] Sau `up`, tôi đối chiếu `ps`, port mappings, mounts, env runtime, logs/health và thử kết nối ứng dụng thật.
- [ ] Tôi không dùng `restart` để kỳ vọng áp dụng thay đổi YAML; không xóa volume để giải quyết lỗi merge.
- [ ] Tôi có kế hoạch backup/rollback đối với image, migration và dữ liệu bền vững khi áp dụng file môi trường khác.

**Ghi nhớ:** Với nhiều file Docker Compose, **đừng dự đoán cấu hình cuối chỉ bằng cách đọc từng file**. Compose nội suy giá trị, ghép theo quy tắc từng field, chuẩn hóa đường dẫn và resource. Hãy chạy **`docker compose -f ... -f ... config` với đúng thứ tự, project, env và profile**, rồi kiểm tra từng trường quan trọng: **ports, environment, volumes, healthcheck, command, networks, secrets**. Sau đó vẫn phải xác minh **container/runtime thật** — bởi *model hợp lệ* không đồng nghĩa *dịch vụ đã chạy đúng và an toàn*.
