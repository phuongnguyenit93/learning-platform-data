# Kiểm tra kết quả merge và các trường không còn phù hợp

Trong chương **Bảo trì và nâng cấp**, một Docker Compose stack có thể khởi động thành công nhưng vẫn mang theo cấu hình không còn phù hợp với phiên bản ứng dụng mới. Nguyên nhân thường không nằm ở một dòng YAML sai cú pháp: **các file Compose được ghép (merge) theo quy tắc riêng của từng trường**, chứ không phải lúc nào “file ghi sau” cũng thay nguyên service ở file trước. Vì thế, cấu hình nâng cấp có thể giữ lại cổng host cũ, biến môi trường debug, mount nhạy cảm, network không còn cần thiết, lệnh khởi động, secret grant hoặc cấu hình dependency đã lỗi thời.

Ví dụ, bản v1 của một API publish `127.0.0.1:18080:8000`, có `FEATURE_FLAG=true` và một volume log cũ. File `compose.upgrade.yaml` định dùng bản v2 ở port `18081` và tắt tính năng cũ bằng cách **không nhắc lại** `FEATURE_FLAG`. Nhưng sau khi merge, Compose có thể vẫn tạo **hai port mappings**, vẫn cấp `FEATURE_FLAG=true` và vẫn mount volume log cũ. `docker compose config -q` có thể báo hợp lệ; ứng dụng có thể healthy; nhưng ý định nâng cấp **chưa được thực thi**.

Bài học này đi sâu vào việc **đọc cấu hình hiệu lực, phát hiện trường kế thừa không mong muốn và sửa chúng có kiểm chứng** trong bối cảnh module **DEVOPS_DOCKER_COMPOSE**: ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck, secrets và dữ liệu bền vững. Mục tiêu không chỉ chỉnh YAML cho “đẹp”, mà còn kiểm soát tác động bảo mật, tính tương thích và vòng đời tài nguyên trên một Docker host.

Sau bài, bạn có thể:

1. Xác định chính xác thứ tự file `-f`, project, profile, biến nội suy và **mô hình cuối** sẽ triển khai.
2. Phân tích quy tắc merge của `environment`, `ports`, `volumes`, `networks`, `command`, `healthcheck` và resource declarations.
3. Phát hiện trường cũ không còn phù hợp với image/config mới, kể cả trường không hiển thị trong file override cuối cùng.
4. Dùng `!reset`, `!override` hoặc thiết kế lại base/override **khi phiên bản CLI hỗ trợ**, kiểm tra đầu ra trước khi `up`.
5. Đối chiếu **model → container runtime → hành vi ứng dụng**, hiểu vì sao `restart` không áp dụng mô hình mới.
6. Kiểm soát cleanup an toàn: loại reference cũ không đồng nghĩa Docker đã xóa network/volume, và không xóa dữ liệu PostgreSQL để “làm sạch”.
7. Thiết kế bước kiểm tra tự động trong CI để bắt regression trước lần nâng cấp tiếp theo.

> **Quy tắc quan trọng:** kết quả `docker compose config` mới là điểm xuất phát để review merge; còn `docker compose ps`, `inspect` và phép thử ứng dụng mới xác nhận container đang chạy có đúng mô hình vừa review hay chưa.

## 1. Ba lớp phải kiểm tra khi bảo trì và nâng cấp

~~~mermaid
flowchart TD
    A["Cấu hình nguồn<br/>compose.yaml + override + .env"]
    B["Mô hình sau merge và nội suy<br/>docker compose config"]
    C["Container đã tạo<br/>image, env, mounts, ports, networks"]
    D["Hành vi ứng dụng<br/>health, business tests, logs"]
    E["Rà soát trường cũ<br/>security + compatibility + disk"]
    F["Sửa base/override hoặc reset<br/>và render lại"]
    G["up -d / recreate có kế hoạch"]
    A --> B --> E
    E -->|"Phát hiện key hoặc mapping cũ"| F --> B
    E -->|"Model đạt"| G --> C --> D
    D -->|"Không đạt"| B
~~~

| Lớp kiểm chứng | Lệnh/cách quan sát | Trả lời được | Không chứng minh được |
| --- | --- | --- | --- |
| **File nguồn** | Review `compose.yaml`, override và env inputs | Người viết muốn thay gì? | Compose cuối cùng đã loại hết các key cũ chưa. |
| **Mô hình hiệu lực** | `docker compose -f ... config` | Các service, port, env, mount, network nào được chọn tại lần render này? | Container hiện tại đã recreate để áp dụng chưa. |
| **Container runtime** | `docker compose ps -a`, `docker inspect` (trích field an toàn) | Image, bindings, mounts, networks, environment lúc tạo ra sao? | Ứng dụng đã sử dụng đúng biến trong code hay không. |
| **Ứng dụng** | HTTP/SQL smoke tests, healthcheck, logs | Code hoạt động và dependency truy cập được không? | Không còn mọi port/grant cũ chỉ nhờ 200 OK. |
| **Tài nguyên còn tồn tại** | `docker network ls`, `docker volume ls`, inspect scope | Có volume/network cũ cần kiểm kê không? | Mọi tài nguyên còn tồn tại đều không dùng và xóa được. |

Một project đã được nâng cấp nhiều lần dễ có **hai lớp lịch sử**: lịch sử Compose files và lịch sử container/volume/network thực tế. Cấu hình sau merge sạch **không tự xóa dữ liệu** đã tồn tại trong volume cũ; container đang chạy trước lần `up` cũng không tự thay environment/port khi bạn sửa file.

## 2. Compose merge khác “override thay toàn bộ service”

Lệnh:

~~~bash
docker compose -f compose.yaml -f compose.upgrade.yaml config
~~~

đọc hai file theo thứ tự. Trong các trường phổ biến:

- Mapping như `environment`, `labels` và một số cấu hình con thường được ghép **theo key**. Key không có trong file sau có thể **vẫn còn**.
- Các sequence thông thường có thể được nối, còn một số sequence có quy tắc loại trùng/khóa định danh đặc biệt.
- `ports` dùng khóa định danh gồm thông tin như host IP, container target, published port và protocol; hai mapping có **host port khác nhau** có thể cùng được giữ.
- `volumes` của service dùng **mount target** làm khóa phân biệt: override mount cùng target thường thay mapping cũ, còn mount khác target có thể **được thêm**.
- `secrets` và `configs` của service cũng có quy tắc định danh theo target; grant khác target có thể được giữ.
- `command`, `entrypoint` và `healthcheck.test` có hành vi override chuyên biệt, không đơn giản nối từng phần như danh sách bình thường.
- Top-level `volumes` và `networks` có thể vẫn được khai báo trong model dù service mới không dùng nữa nếu các declarations chưa được loại.

Đây là **mô tả định hướng**, không phải một thuật toán tự viết cho mọi trường Compose Spec. Vì có những ngoại lệ, cách làm chuẩn vẫn là **render ra cấu hình cuối bằng đúng phiên bản Docker Compose CLI đang triển khai**.

### Ví dụ ngắn: mapping key cũ ở lại

File nền:

~~~yaml
services:
  api:
    environment:
      APP_MODE: legacy
      FEATURE_FLAG: "true"
      DB_HOST: db
~~~

File nâng cấp:

~~~yaml
services:
  api:
    environment:
      APP_MODE: upgraded
      NEW_FLAG: enabled
~~~

Kết quả có ý nghĩa tương đương:

~~~yaml
services:
  api:
    environment:
      APP_MODE: upgraded
      DB_HOST: db
      FEATURE_FLAG: "true"
      NEW_FLAG: enabled
~~~

Sự vắng mặt của `FEATURE_FLAG` trong override **không phải lệnh xóa**. Tắt một flag bằng việc không nhắc tên có thể dẫn tới việc production vẫn chạy hành vi legacy.

### Ví dụ ngắn: port cũ không tự bị thay

File nền:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:18080:8000"
~~~

File nâng cấp:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:18081:8000"
~~~

Khi merge, hai port mappings khác `published` có thể **cùng tồn tại**. Điều này vẫn hợp lệ nếu host port chưa bị chiếm. Với cổng công bố ra tất cả interfaces (ví dụ `0.0.0.0`), một mapping cũ để lại có thể là **vấn đề an ninh**, không chỉ là dư thừa.

### Ví dụ ngắn: mount target khác thì giữ cả hai

File nền:

~~~yaml
services:
  api:
    volumes:
      - legacy_logs:/var/legacy
~~~

File nâng cấp:

~~~yaml
services:
  api:
    volumes:
      - cache_data:/var/cache/api
~~~

Hai mount có **target khác nhau**, nên không có lý do để Compose tự hiểu là “cache mới thay cho log cũ”. Nếu mục tiêu là bỏ `/var/legacy`, phải thay danh sách bằng kỹ thuật phù hợp rồi kiểm tra `config`.

## 3. Bắt đầu bằng đúng bộ file, project và nguồn nội suy

Trong đợt nâng cấp, tất cả lệnh review/deploy/verify phải trỏ **cùng** project và file order.

~~~bash
docker compose -f compose.yaml -f compose.upgrade.yaml config -q
docker compose -f compose.yaml -f compose.upgrade.yaml config
docker compose -f compose.yaml -f compose.upgrade.yaml ps -a
~~~

Nếu lệnh `config` dùng file upgrade nhưng `up` không dùng `-f` giống vậy, bạn đang so sánh hai mô hình khác nhau. Với production, dùng cú pháp đầy đủ nhất quán, ví dụ:

~~~bash
docker compose \
  -p shop-prod \
  -f compose.yaml \
  -f compose.prod.yaml \
  --env-file releases/2026-11-30.env \
  config
~~~

Lệnh trên chỉ là **ví dụ tham số**, file và project này không thuộc lab phía sau. Đừng chạy nếu các file chưa tồn tại.

### Những yếu tố thường làm sai phạm vi

| Yếu tố | Triệu chứng | Cách kiểm tra |
| --- | --- | --- |
| `-f` và **thứ tự file** | Key/ports từ override ngoài ý muốn | Ghi lệnh đầy đủ và đọc `config`. |
| `COMPOSE_FILE` | Lệnh không ghi `-f` lại đọc file khác | Kiểm tra shell inputs và danh sách file. |
| `-p`, `COMPOSE_PROJECT_NAME`, top-level `name:` | Nhìn nhầm container/volume DB của project khác | `ps -a`, labels, project identity. |
| `--env-file` và `.env` | Port/flag nội suy khác giữa laptop và CI | `config --environment` an toàn. |
| Shell variables | `OLD_API_PORT` hoặc `NEW_API_PORT` bị shadow | Kiểm tra biến thực sự đang được Compose dùng. |
| `--profile` | Service debug/test xuất hiện hoặc vắng mặt | `config --profiles`, `--services` và command profile. |
| Working/project directory | Mount nguồn/`env_file` trỏ sai path | Xem path đã chuẩn hóa trong `config`. |
| Docker context/Engine | `ps`/`inspect` không thấy container vừa deploy | `docker context show` và context của runner. |

Một lỗi đặc biệt: **đổi project name khi upgrade**. Khi đó Compose có thể tạo một project mới với named volume khác, làm PostgreSQL trông như “mất dữ liệu”, dù data ở volume project cũ vẫn còn. Không tự dùng `down --volumes` hoặc restore đè DB khi chưa xác định đúng project/volume.

### Paths của multi-file Compose

Khi dùng nhiều `-f`, các path tương đối thường được giải quyết theo **base file/project directory** theo quy tắc Compose, không tự động theo thư mục của file override. Nếu đưa file nâng cấp vào `releases/` hoặc `ops/`, phải xem `config` render thành absolute source/path nào. Điều này rất quan trọng với bind mounts, service `env_file`, secrets file và build context.

## 4. Nhóm lệnh dành cho audit merge

~~~bash
docker compose config -q
docker compose config
docker compose config --services
docker compose config --profiles
docker compose config --format json
~~~

**Luôn thêm đúng `-f`/`--env-file`/`-p` nếu dự án sử dụng chúng.** Trong các ví dụ ngắn, các option được bỏ để dễ đọc.

| Lệnh | Dùng để | Cần lưu ý |
| --- | --- | --- |
| `config -q` | Kiểm tra mô hình hợp lệ theo CLI | Không phát hiện mọi trường cũ còn hợp lệ về cú pháp. |
| `config` | Xem toàn bộ model sau merge, nội suy, chuẩn hóa | Có thể in secrets/environment; không upload nguyên vào ticket. |
| `config --services` | Danh sách service từ mô hình | Không thay được việc kiểm tra profile runtime. |
| `config --profiles` | Profiles được khai báo | Không tự cho biết profile nào đang bật ở lần `up` khác. |
| `config --format json` | Assertion bằng parser trong CI | Hình dạng đã chuẩn hóa, cần kiểm tra schema/CLI version. |
| `config --environment` | Biến đầu vào phục vụ **nội suy Compose** | Không phải environment thực trong container; có thể chứa secret. |
| `config --no-interpolate` | Xem biểu thức `${VAR}` trước khi nội suy | Không phải model cuối đã được cấp biến. |
| `config --no-env-resolution` | Không giải quyết giá trị service `env_file` trong output | Không chứng minh service lúc chạy không nhận biến. |

Một số option chỉ có ở các phiên bản Compose CLI nhất định. Dùng:

~~~bash
docker compose version
docker compose config --help
~~~

để xác định lệnh thực tế trên runner/host. Nếu thiếu `--format json`, vẫn có thể audit thủ công output YAML hoặc cập nhật CLI theo chính sách; không suy rằng Compose không merge được chỉ vì một tùy chọn hiển thị chưa được hỗ trợ.

### Mô hình hiệu lực không đồng nghĩa runtime đã áp dụng

Ngay cả sau khi `config` sạch, container cũ có thể vẫn giữ env, port hoặc image cũ cho đến khi được **recreate**. `docker compose restart api` thường chỉ khởi động lại container đã tồn tại, **không đọc lại Compose model để cấp mới environment/ports/mounts**. Phải dùng `up`/recreate có kế hoạch, rồi kiểm tra runtime.

## 5. Những trường cần rà soát khi nâng cấp

Không nên chỉ tìm “deprecated YAML key” theo tên. Một trường có thể **vẫn được Compose hỗ trợ nhưng không còn phù hợp với yêu cầu vận hành**.

| Nhóm | Dấu hiệu cần rà soát | Hậu quả nếu bỏ qua |
| --- | --- | --- |
| **Image** | `image: latest`/mutable tag, tag cũ, image platform khác, `build` vô tình kế thừa | Chạy sai artifact; build lại ngoài ý định. |
| **Build** | `build.context`/`dockerfile`/`args`/`target` còn từ môi trường dev | Pull/build nhầm, rò nội dung build context, image không tái tạo đúng. |
| **Command/entrypoint** | Cờ debug, lệnh migration cũ, executable/path không còn | Crash loop hoặc bật chức năng không mong muốn. |
| **Environment/env_file** | `DEBUG`, `FEATURE_FLAG`, `LEGACY_ENDPOINT`, token/endpoint cũ | Bật legacy behavior, kết nối nhầm dependency, lộ secret. |
| **Ports** | Host port hoặc IP bind cũ, protocol không mong muốn | Vô tình công bố service ra mạng ngoài hoặc xung đột port. |
| **Volumes/bind mounts** | Mount Docker socket, debug source, writable mount, log path cũ | Quyền quá rộng, dữ liệu cũ còn hoặc che file trong image. |
| **Networks** | Debug/external network còn được attach, network mode cũ | Service có đường kết nối không còn cần thiết. |
| **Secrets/configs** | Secret target hoặc grant cũ, file source không tồn tại | Giữ quyền truy cập vượt nhu cầu hoặc startup lỗi. |
| **Healthcheck** | Probe path cũ, timeout quá thấp, check không phản ánh readiness | Container healthy giả hoặc unhealthy giả sau nâng cấp. |
| **depends_on** | Dependency đã bỏ, thiếu readiness condition | Khởi động sai thứ tự; không giải quyết lỗi runtime. |
| **Resource limits** | Memory/CPU và `deploy` không khớp môi trường | OOM, hiệu năng kém, giả định sai khả năng thực thi. |
| **Logging** | Driver/`max-size`/`max-file` cũ, log level DEBUG còn | Log tăng, thiếu retention hoặc mất khả năng điều tra. |
| **Security** | `privileged`, `cap_add`, `security_opt`, `user` cũ | Mở rộng quyền ngoài nhu cầu của bản mới. |
| **Labels/ingress** | Routing label cũ, proxy domain/backend đã bỏ | Route công khai sai service hoặc khó rollback. |
| **Project identity** | `name`, `-p` và tên external volumes/networks thay | Nhìn nhầm data, tạo resource trùng hoặc mất connectivity. |
| **Profiles** | Debug/admin service còn bật khi deploy | Triển khai công cụ nội bộ ra môi trường không phù hợp. |

Có cả **trường cú pháp đã lỗi thời**. Ví dụ top-level `version:` trong Compose file hiện đại thường chỉ mang tính tương thích lịch sử và có thể bị cảnh báo là obsolete; nó **không chọn lại một phiên bản Compose schema cố định** cho CLI v2. Vì vậy đừng tưởng thay `version: "3.9"` thành `"3.8"` sẽ giúp tắt một tính năng merge. Quy tắc thực tế phụ thuộc Compose Specification và CLI/Engine đang dùng.

Ngược lại, `deploy` có trường được Compose triển khai trong những hoàn cảnh khác nhau; **không đánh đồng tất cả `deploy.*` đều bị bỏ qua** hay đều là giới hạn của Docker Engine local. Phải kiểm tra tính năng cụ thể theo CLI/target và xác minh runtime thay vì suy từ tên nhóm.

## 6. Kỹ thuật loại trường kế thừa: thay, reset và thiết kế lại

### 6.1. Ghi đè một key của mapping

Nếu chỉ muốn sửa một key:

~~~yaml
services:
  api:
    environment:
      APP_MODE: upgraded
~~~

thì mapping vẫn có thể giữ các key khác. Đây là hành vi **mong muốn** khi giữ `DB_HOST`/`DB_PORT`, nhưng **không đủ** nếu muốn loại `LEGACY_ENDPOINT` hoặc `FEATURE_FLAG`.

### 6.2. `!reset`: yêu cầu đặt lại/xóa giá trị kế thừa

Compose hỗ trợ custom YAML tag `!reset` trên các phiên bản phù hợp. Ví dụ:

~~~yaml
services:
  api:
    environment:
      LEGACY_ENDPOINT: !reset null
      FEATURE_FLAG: !reset null
    ports: !reset []
~~~

Ý đồ:

- Hai environment keys được reset khỏi model sau merge.
- Danh sách `ports` kế thừa được reset, **không còn host port** cho service.

Đây là ví dụ **khi muốn bỏ tất cả host ports**. Nếu bản nâng cấp vẫn cần publish `18081`, đừng reset toàn bộ rồi bỏ quên port mới; hãy dùng danh sách thay thế phù hợp hoặc thiết kế file để chỉ còn một mapping.

Với một số trường, `!reset null` hoặc `!reset []` có tác dụng đặt về **default** của field; cách hiển thị của `config` phụ thuộc loại field. Phải xác nhận output, không suy từ cú pháp rằng mọi tài nguyên cũ đã được Docker Engine dọn khỏi disk.

### 6.3. `!override`: thay toàn bộ thuộc tính thay vì merge

Trên **Docker Compose v2.24.4 trở lên** có hỗ trợ `!override`, một file sau có thể thay toàn bộ thuộc tính:

~~~yaml
services:
  api:
    ports: !override
      - "127.0.0.1:18081:8000"
    environment: !override
      APP_MODE: upgraded
      DB_HOST: db
      DB_PORT: "5432"
~~~

Khi dùng `!override` cho `environment`, mọi key cần giữ phải được **khai báo lại**: nếu quên `DB_HOST`, API có thể mất địa chỉ database. Ưu điểm là bộ biến sau upgrade trở nên **explicit allowlist**; đổi lại, cần review rất cẩn thận.

Với `ports`, `!override` thay cả danh sách, tránh vô tình giữ `18080`. Với `volumes` và `networks`, có thể áp dụng cùng ý tưởng nhưng phải giữ các mount và network thật sự cần thiết.

**Chú ý phiên bản:** CLI cũ có thể không nhận `!override`. Không dùng lệnh `up` nếu `config -q` báo lỗi tag. Khi hỗ trợ chưa thống nhất giữa laptop/CI/host, có thể thiết kế **base tối thiểu + file theo môi trường**, hoặc dựng một file Compose release hoàn chỉnh thay vì phụ thuộc custom tags chưa được tất cả runner hỗ trợ.

### 6.4. Xóa reference và xóa resource là hai việc khác nhau

Thay `volumes` của API để bỏ `legacy_logs:/var/legacy` **không xóa nội dung named volume `legacy_logs` đã có**. Tương tự, loại `debug_net` khỏi mạng của API **không khẳng định network cũ lập tức biến mất** khỏi Engine nếu còn container khác gắn hoặc chưa cleanup.

**Không dùng `docker compose down --volumes` để dọn một legacy volume không dùng nữa** trên stack có `db_data`: nó có thể xóa cả PostgreSQL data. Hãy inventory resources và theo chính sách retention/backup riêng.

## 7. Lab tái tạo: nâng cấp Python API nhưng mang theo trường cũ

Ta dựng một stack có hai service:

- **`db`:** PostgreSQL 16, named volume `db_data`, secret file `db_password` và healthcheck `pg_isready`; DB chỉ ở network nội bộ, không publish host port.
- **`api`:** Python HTTP server, đọc biến từ `environment`, kiểm tra TCP tới `db` bằng Docker DNS, có healthcheck và publish host loopback.
- **Bản cũ:** Python `3.12-alpine`, host port `18080`, debug network `debug_net`, mount `legacy_logs`, các env flags legacy.
- **Bản nâng cấp sơ suất:** Python `3.13-alpine`, port mới `18081`, network `metrics_net`, mount `cache_data` nhưng **không xóa các trường cũ**.
- **Bản nâng cấp sạch:** dùng `!override` để khai báo allowlist cuối, loại port, env, mount, network cũ, giữ network và DB data cần thiết.

Đây là **lab cấu hình**, không phải đề xuất bắt buộc phải nâng cấp Python từ 3.12 sang 3.13 trong sản phẩm thật. Production cần kiểm tra dependency compatibility, CVEs và image provenance. Các image tags trong lab để dễ học; với release thật nên pin digest bất biến và giữ artifact cũ để rollback.

### 7.1. Cấu trúc file lab

~~~text
compose-merge-audit-lab/
├── compose.yaml
├── compose.upgrade.yaml
├── compose.upgrade.clean.yaml
├── .env
├── app/
│   └── server.py
└── secrets/
    └── db_password.txt
~~~

Yêu cầu: Docker Engine/Desktop chạy Linux containers, Docker Compose CLI v2, các image `python:3.12-alpine`, `python:3.13-alpine` và `postgres:16-alpine` có thể pull (hoặc có sẵn), và đặc biệt **Docker Compose v2.24.4+** để chạy file clean có `!override`. Với CLI cũ hơn, bạn vẫn có thể **đọc phần lý thuyết và chạy base/upgrade**; cần cập nhật CLI hoặc dùng phương án không cần `!override` trước khi chạy bài clean.

Chuẩn bị file `secrets/db_password.txt` chứa **mật khẩu riêng của lab, một dòng, không rỗng, không phải production credential**. Thêm `secrets/` vào `.gitignore`; không copy plaintext vào issue/CI log.

File `.env`:

~~~dotenv
OLD_API_PORT=18080
NEW_API_PORT=18081
~~~

Các biến trên phục vụ **nội suy Compose**. Đừng mặc định chúng xuất hiện trong environment API nếu không được tham chiếu vào `services.api.environment`. Kiểm tra cả shell override `OLD_API_PORT`/`NEW_API_PORT` vì shell có thể ưu tiên giá trị trong `.env`.

### 7.2. Python API `app/server.py`

~~~python
import json
import os
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


SAFE_KEYS = (
    "APP_MODE",
    "FEATURE_FLAG",
    "LEGACY_ENDPOINT",
    "NEW_FLAG",
    "DB_HOST",
    "DB_PORT",
)


def database_tcp_reachable():
    host = os.environ.get("DB_HOST", "db")
    port = int(os.environ.get("DB_PORT", "5432"))
    try:
        with socket.create_connection((host, port), timeout=2):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format_string, *args):
        # Không log raw path/query/header hoặc environment.
        pass

    def respond(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/health":
            ready = database_tcp_reachable()
            self.respond(
                200 if ready else 503,
                {"status": "ok" if ready else "db_unreachable"},
            )
            return

        if path == "/info":
            self.respond(200, {
                "python_version": sys.version.split()[0],
                "environment_allowlist": {
                    key: os.environ.get(key, "(absent)")
                    for key in SAFE_KEYS
                },
                "legacy_path_exists": Path("/var/legacy").exists(),
                "cache_path_exists": Path("/var/cache/api").exists(),
                "db_tcp_reachable": database_tcp_reachable(),
            })
            return

        self.respond(404, {"error": "not_found"})


if __name__ == "__main__":
    print("API started with Python " + sys.version.split()[0],
          flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

API chỉ trả **allowlist biến demo không nhạy cảm**; trong sản phẩm thật, ngay cả hostname/feature flags cũng có thể là dữ liệu nội bộ cần hạn chế. Không in nguyên `os.environ`, password, token, secret file hoặc source mount. `/info` chỉ dành cho lab, không mở public.

`/health` kiểm tra TCP tới `db:5432`, **không chứng minh SQL authentication, schema hoặc transaction đúng**. Healthcheck chỉ đủ để phục vụ bài merge; integration test thật cần kết nối SQL và business workflow riêng.

### 7.3. `compose.yaml` — nền cũ có debug resources

~~~yaml
name: merge-maintenance-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "labuser"
      POSTGRES_DB: "labdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - app_net
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    stop_grace_period: 20s

  api:
    image: python:3.12-alpine
    init: true
    user: "10001:10001"
    working_dir: /app
    command: ["python", "-u", "/app/server.py"]
    environment:
      APP_MODE: "legacy"
      FEATURE_FLAG: "true"
      LEGACY_ENDPOINT: "https://legacy.invalid/api"
      DB_HOST: "db"
      DB_PORT: "5432"
    volumes:
      - ./app/server.py:/app/server.py:ro
      - legacy_logs:/var/legacy
    ports:
      - "127.0.0.1:${OLD_API_PORT:-18080}:8000"
    networks:
      - app_net
      - debug_net
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

networks:
  app_net: {}
  debug_net: {}

volumes:
  db_data: {}
  legacy_logs: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Đây là **base legacy có chủ đích**, không phải template production: API vẫn gắn một volume cũ và một debug network. `db` không publish host port, chỉ có `app_net`. File-backed secret chỉ cấp cho `db` vì API trong lab không cần SQL password.

`$$POSTGRES_USER` và `$$POSTGRES_DB` trong YAML được Compose chuyển thành `$POSTGRES_USER`/`$POSTGRES_DB` để **shell chạy trong container** mở rộng. Nếu dùng một dấu `$` trực tiếp, Compose có thể cố nội suy từ shell host trước và tạo giá trị sai.

Top-level `legacy_logs` còn tồn tại như một named volume; ngay cả khi API không ghi gì vào nó, bản thân mount này vẫn là tài nguyên cần kiểm kê khi nâng cấp.

### 7.4. `compose.upgrade.yaml` — nâng cấp chưa loại field cũ

~~~yaml
services:
  api:
    image: python:3.13-alpine
    environment:
      APP_MODE: "upgraded"
      NEW_FLAG: "enabled"
    ports:
      - "127.0.0.1:${NEW_API_PORT:-18081}:8000"
    volumes:
      - cache_data:/var/cache/api
    networks:
      - app_net
      - metrics_net

networks:
  metrics_net: {}

volumes:
  cache_data: {}
~~~

Mục đích chủ quan của người viết file nâng cấp là:

- Đổi Python 3.12 thành Python 3.13.
- API dùng `APP_MODE=upgraded` và `NEW_FLAG=enabled`.
- Chuyển host port từ 18080 sang 18081.
- Dùng `cache_data` thay vì legacy log volume.
- Dùng `metrics_net` thay vì debug network.

**Nhưng các dòng trên không tự nói “xóa trường cũ”.** Chỉ render kết quả merge mới cho biết thực tế.

### 7.5. `compose.upgrade.clean.yaml` — model nâng cấp rõ allowlist

Chỉ dùng khi CLI hỗ trợ `!override` (Compose v2.24.4+):

~~~yaml
services:
  api:
    image: python:3.13-alpine
    environment: !override
      APP_MODE: "upgraded"
      NEW_FLAG: "enabled"
      DB_HOST: "db"
      DB_PORT: "5432"
    ports: !override
      - "127.0.0.1:${NEW_API_PORT:-18081}:8000"
    volumes: !override
      - ./app/server.py:/app/server.py:ro
      - cache_data:/var/cache/api
    networks: !override
      - app_net
      - metrics_net

networks: !override
  app_net: {}
  metrics_net: {}

volumes: !override
  db_data: {}
  cache_data: {}
~~~

Điểm chủ ý:

- **`environment: !override`** giữ đúng bốn key cần thiết; xóa `FEATURE_FLAG` và `LEGACY_ENDPOINT` từ mô hình.
- **`ports: !override`** chỉ giữ host port 18081; bỏ 18080.
- **`volumes: !override`** giữ read-only source mount và cache mới; không còn `/var/legacy`.
- **`networks: !override`** ở service API chỉ giữ app/metrics networks.
- **Top-level `networks` và `volumes` cũng dùng `!override`** để loại declarations debug/legacy, nhưng **phải giữ `app_net` và `db_data`** vì DB đang cần chúng.
- Không override `db`, secret hoặc healthcheck nên những cấu hình hợp lệ vẫn được kế thừa từ file base.

**Rủi ro của `!override` ở top-level:** nếu quên một network/volume mà service khác còn cần, `config -q` có thể lỗi hoặc runtime không hoạt động. Trên dự án thật, hãy kiểm tra **toàn bộ services**, không chỉ `api`.

### 7.6. Một file nâng cấp không nhất thiết nên thay image bằng mutable tag

Lab dùng image official `python:3.13-alpine` để đơn giản. Trong production nên có release manifest với digest, ghi lại config revision và giữ last-known-good. Nếu image `latest` đã đổi bên registry, `config` có thể vẫn in cùng tag trong khi byte image khác. Audit merge cần kết hợp quản lý image artifacts; **model text giống nhau không bảo đảm container chạy cùng image bits**.

## 8. Dự đoán merge trước khi chạy lệnh nâng cấp

Đặt mình vào tình huống: file base có port 18080, `FEATURE_FLAG=true`, `LEGACY_ENDPOINT`, mount `legacy_logs` và `debug_net`. File nâng cấp mới chỉ khai báo port 18081, `APP_MODE=upgraded`, `NEW_FLAG=enabled`, mount cache và `metrics_net`.

### Bảng kỳ vọng cho ba chế độ

| Thuộc tính API | Base v1 | Base + upgrade chưa sạch | Base + upgrade sạch |
| --- | --- | --- | --- |
| Image | `python:3.12-alpine` | `python:3.13-alpine` | `python:3.13-alpine` |
| `APP_MODE` | `legacy` | `upgraded` | `upgraded` |
| `FEATURE_FLAG` | `true` | **Vẫn có `true`** | **Vắng mặt** |
| `LEGACY_ENDPOINT` | Legacy URL | **Vẫn có** | **Vắng mặt** |
| `NEW_FLAG` | Vắng mặt | `enabled` | `enabled` |
| `DB_HOST`, `DB_PORT` | `db`, `5432` | Giữ từ base | Được khai báo lại có chủ đích |
| Host port | Chỉ `18080` | **`18080` và `18081`** | Chỉ `18081` |
| Mount source | `/app/server.py`, `/var/legacy` | Source, legacy, **`/var/cache/api`** | Source và cache |
| Network membership | `app_net`, `debug_net` | App, debug, **`metrics_net`** | App, metrics |
| Top-level volumes | `db_data`, `legacy_logs` | Giữ và thêm `cache_data` | `db_data`, `cache_data` |
| Top-level networks | `app_net`, `debug_net` | Giữ và thêm `metrics_net` | `app_net`, `metrics_net` |

Đây là **dự đoán theo quy tắc merge**; hãy dùng Docker Compose CLI thật để xác nhận trên máy của bạn, đặc biệt khi phiên bản/implementation khác nhau.

### Diễn giải chi tiết bốn trường dễ bị giữ lại

**Environment:** `environment` là mapping; `APP_MODE` bị ghi đè do trùng key, còn `FEATURE_FLAG` và `LEGACY_ENDPOINT` vẫn giữ vì không có thao tác xóa.

**Ports:** port binding cũ và mới có published port khác nhau, nên không bị xem là cùng khóa duy nhất. Cùng container target 8000 **không có nghĩa** port mới tự thay port cũ.

**Volumes:** mount target `/var/legacy` và `/var/cache/api` khác nhau; do đó cả hai cùng tồn tại nếu không có thay thế danh sách có chủ đích. Với mount target `/app/server.py`, file nâng cấp sạch khai báo lại để bảo đảm code source vẫn được bind read-only.

**Networks:** file nâng cấp chưa sạch thêm `metrics_net` nhưng không chỉ ra việc bỏ `debug_net`. Khi đã nâng cấp nhiều lần, các network attachments còn sót có thể làm API truy cập được các service cũ hoặc mạng external ngoài ý muốn.

## 9. Render và kiểm tra kết quả merge của cả ba trạng thái

### 9.1. Preflight file và CLI

Từ thư mục gốc `compose-merge-audit-lab`, chạy trên shell POSIX:

~~~bash
test -f compose.yaml
test -f compose.upgrade.yaml
test -f compose.upgrade.clean.yaml
test -f app/server.py
test -s secrets/db_password.txt

docker compose version
docker compose config --help
~~~

Trong shell tương tác, lệnh `test` thất bại chỉ trả exit code khác 0; người dùng vẫn có thể gõ lệnh sau. Trong CI/script, cần fail-fast và thông báo rõ file thiếu. Với PowerShell, dùng `Test-Path`/`Get-Item` để kiểm tra path và file secret không rỗng.

**Không in `cat secrets/db_password.txt`**. Đủ để xác nhận file tồn tại và được cấp đúng; không nên xuất password lên terminal/log.

### 9.2. Render base

~~~bash
docker compose -f compose.yaml config -q
docker compose -f compose.yaml config
~~~

Tìm `python:3.12-alpine`, một host port `18080`, hai network `app_net`/`debug_net` và hai mount targets `/app/server.py`, `/var/legacy`.

### 9.3. Render upgrade chưa sạch

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.upgrade.yaml \
  config -q

docker compose \
  -f compose.yaml \
  -f compose.upgrade.yaml \
  config
~~~

Quan sát **model hiệu lực**, không chỉ mở file `compose.upgrade.yaml`. Dù `-q` PASS, hãy tìm:

~~~text
services.api.image         = python:3.13-alpine
services.api.environment   = APP_MODE, NEW_FLAG,
                             FEATURE_FLAG, LEGACY_ENDPOINT,
                             DB_HOST, DB_PORT
services.api.ports         = 18080->8000 AND 18081->8000
services.api.volumes       = /app/server.py, /var/legacy,
                             /var/cache/api
services.api.networks      = app_net, debug_net, metrics_net
volumes                   = db_data, legacy_logs, cache_data
networks                  = app_net, debug_net, metrics_net
~~~

Các dòng trên là **tóm tắt ý nghĩa**, không phải một format đầu ra nguyên văn của Compose. Output YAML có thể chuẩn hóa ports thành objects với `host_ip`, `published`, `target`, `protocol`; source paths có thể thành đường dẫn tuyệt đối.

Khi audit bằng cách nhìn, đừng chỉ tìm dòng `18081`: hãy **tìm xem `18080` còn không**. Tương tự, tìm giá trị `APP_MODE=upgraded` chưa đủ nếu `LEGACY_ENDPOINT` vẫn tồn tại.

### 9.4. Render upgrade sạch

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.upgrade.clean.yaml \
  config -q

docker compose \
  -f compose.yaml \
  -f compose.upgrade.clean.yaml \
  config
~~~

Mong đợi `api.ports` chỉ có binding `18081`; `api.environment` không còn `FEATURE_FLAG` và `LEGACY_ENDPOINT`; không còn mount target `/var/legacy`, service không còn attach `debug_net` và top-level resources `legacy_logs`/`debug_net` không còn trong model cuối.

Nếu `config -q` báo **unknown tag `!override`** hoặc lỗi phân tích YAML, kiểm tra Docker Compose version; đừng tự chạy `up` với file chưa được parse. Khi CLI không đủ mới, có thể dựng một **file Compose release hoàn chỉnh không cần merge**, hoặc tái cấu trúc base/overrides theo quy trình được kiểm tra trên runner/host.

### 9.5. Đối chiếu đầu ra dạng JSON

Khi CLI hỗ trợ:

~~~bash
docker compose -f compose.yaml -f compose.upgrade.yaml \
  config --format json

docker compose -f compose.yaml -f compose.upgrade.clean.yaml \
  config --format json
~~~

JSON hữu ích để kiểm tra mảng `ports`, `volumes` và mapping `environment`/`networks` mà không dựa vào thứ tự in YAML. Nhưng output **có thể chứa environment value nhạy cảm**. Trong lab chỉ có dữ liệu demo và secret file path; trên production không copy toàn bộ JSON sang CI artifact công khai.

## 10. Assertion tự động để chặn trường cũ còn tồn tại

Nếu runner có `jq`, có thể kiểm tra **mô hình sạch** bằng JSON parse. Đây là một ví dụ đọc những field không nhạy cảm, không cần dump full config lên terminal:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.upgrade.clean.yaml \
  config --format json |
jq -e '
  . as $cfg
  | $cfg.services.api as $api
  | ($api.environment | has("FEATURE_FLAG") | not)
    and ($api.environment | has("LEGACY_ENDPOINT") | not)
    and ($api.environment.APP_MODE == "upgraded")
    and ($api.environment.DB_HOST == "db")
    and ($api.environment.DB_PORT == "5432")
    and (($api.ports | length) == 1)
    and (($api.ports[0].published | tostring) == "18081")
    and ([ $api.volumes[].target ] | index("/var/legacy") == null)
    and ($api.networks | has("debug_net") | not)
    and ($cfg.networks | has("debug_net") | not)
    and ($cfg.volumes | has("legacy_logs") | not)
'
~~~

Kết quả `jq -e` exit 0 nếu tất cả biểu thức đánh giá thành `true`; exit khác 0 nếu `false`/lỗi parser. **Không dựa vào việc một command in ra `false` mà exit 0** trong CI.

### Vì sao kiểm tra các thuộc tính cụ thể thay vì grep raw YAML?

- `grep FEATURE_FLAG compose.upgrade.clean.yaml` không phát hiện giá trị còn trong file base.
- Một chuỗi `18080` có thể xuất hiện trong comment hoặc environment string mà không phải published port.
- `ports` có thể được chuẩn hóa thành object, string search dễ sai.
- Một mount target có thể cùng tên nhưng source hoặc `read_only` đã đổi; cần kiểm tra đúng mapping.
- JSON mapping giúp phân biệt **key vắng mặt** với key có value rỗng.

Khi thay CLI, schema/render format hoặc tên service, cần cập nhật assertion tương ứng; không cố dùng một script CI cũ như bằng chứng vĩnh viễn. Những field chứa secret không nên được in ra hoặc đưa trực tiếp vào failure message. Nếu job xử lý config thật có sensitive values, cần bảo đảm pipeline/stdout/log permissions và không bật `set -x`.

### Bổ sung kiểm tra chính sách an ninh

Trong một dự án có data nhạy cảm, ngoài các điều kiện trên nên xác minh:

~~~text
[ ] Không có service DB nào publish port ra host.
[ ] API chỉ bind các host IP được cho phép.
[ ] Không có Docker socket hoặc mount host path ngoài allowlist.
[ ] Không còn debug/admin service profile ở môi trường production.
[ ] API không được cấp secret không cần thiết.
[ ] Không có privileged: true hoặc cap_add tùy tiện.
[ ] Không còn network external phục vụ quá trình debug cũ.
[ ] Không giữ public routing labels đã bị hủy.
[ ] Logging có size/file rotation phù hợp host.
[ ] Không có mutable image tag trên release có yêu cầu rollback.
~~~

**Không coi `config -q` là công cụ policy/security đầy đủ.** Nó kiểm tra cấu trúc và kiểu dữ liệu được Compose hỗ trợ, không tự biết yêu cầu vận hành của đội bạn.

## 11. Khởi động v1 và ghi nhận runtime baseline

Bây giờ mới tạo container lab. Từ thư mục gốc:

~~~bash
docker compose -f compose.yaml up -d --wait db api
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml logs --tail=30 db
docker compose -f compose.yaml logs --tail=30 api
~~~

`--wait` có trên các Docker Compose CLI hỗ trợ, chờ running/healthy. Nếu CLI cũ thiếu option, dùng `up -d db api`, rồi kiểm tra `ps`, logs và `curl`. PostgreSQL có thể cần thời gian khởi tạo PGDATA trong named volume lần đầu.

Kiểm tra từ host:

~~~bash
curl -fsS http://127.0.0.1:18080/health
curl -fsS http://127.0.0.1:18080/info
~~~

Dạng output `/info` dự kiến:

~~~json
{
  "python_version": "3.12.x",
  "environment_allowlist": {
    "APP_MODE": "legacy",
    "FEATURE_FLAG": "true",
    "LEGACY_ENDPOINT": "https://legacy.invalid/api",
    "NEW_FLAG": "(absent)",
    "DB_HOST": "db",
    "DB_PORT": "5432"
  },
  "legacy_path_exists": true,
  "cache_path_exists": false,
  "db_tcp_reachable": true
}
~~~

`"3.12.x"` là **ký hiệu phiên bản đại diện**, không phải chuỗi Python literal thật. Trong runtime, `sys.version.split()[0]` sẽ trả một phiên bản cụ thể như `3.12.8` tùy image được pull. Vì image tag có thể được rebuild theo patch release, không hard-code số patch trong assertion.

Kiểm tra một số biến demo:

~~~bash
docker compose -f compose.yaml exec api printenv APP_MODE
docker compose -f compose.yaml exec api printenv FEATURE_FLAG
docker compose -f compose.yaml exec api printenv DB_HOST
~~~

**Không chạy `printenv` không tham số trên production** nếu environment có token/password. Trong lab chỉ đọc những key allowlist không nhạy cảm.

### Xác nhận dự án thực sự đã được tạo đúng tên

~~~bash
docker compose -f compose.yaml ps -q api
docker volume ls --filter "label=com.docker.compose.project=merge-maintenance-lab"
docker network ls --filter "label=com.docker.compose.project=merge-maintenance-lab"
~~~

Nếu bạn thấy một project khác đang sử dụng port 18080, không ép xóa container của họ; kiểm tra host port owner, project name và Docker context. Thay host port thì cần cập nhật nguồn nội suy nhất quán trước khi deploy.

## 12. Triển khai bản nâng cấp chưa sạch: quan sát lỗi “hợp lệ”

**Chỉ chạy trong lab** với cả hai port 18080/18081 chưa bị chiếm. Mục tiêu là chứng minh Compose không tự xóa trường chỉ vì file override không nhắc lại.

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.upgrade.yaml \
  up -d --wait api

docker compose \
  -f compose.yaml \
  -f compose.upgrade.yaml \
  ps -a
~~~

Compose sẽ điều chỉnh container API để dùng image mới và model merged. Có thể recreate API. PostgreSQL config giữ nguyên, named volume DB không bị xóa. Tuy nhiên, `up api` có thể kiểm tra hoặc thao tác dependency được chọn theo ngữ cảnh; không cam kết một lệnh `up` không bao giờ tác động service khác nếu file/config chung đã thay đổi.

### Kiểm tra cả cổng cũ lẫn cổng mới

~~~bash
curl -fsS http://127.0.0.1:18080/info
curl -fsS http://127.0.0.1:18081/info
~~~

Với model chưa sạch, **cả hai cổng có thể trả cùng API đã nâng cấp**. Đây là dấu hiệu rõ rằng port cũ vẫn publish, ngay cả khi file `compose.upgrade.yaml` chỉ ghi `18081`.

**Không dùng một phép thử `curl` thành công để chứng minh một port cũ đã được loại**: cần nhìn port bindings từ container runtime. `curl` có thể chạm một process khác nếu port được tái sử dụng trên host.

### So giá trị environment nhận được

~~~bash
docker compose -f compose.yaml -f compose.upgrade.yaml \
  exec api printenv APP_MODE

docker compose -f compose.yaml -f compose.upgrade.yaml \
  exec api printenv FEATURE_FLAG

docker compose -f compose.yaml -f compose.upgrade.yaml \
  exec api printenv LEGACY_ENDPOINT
~~~

Dự kiến `APP_MODE=upgraded` nhưng `FEATURE_FLAG=true` và `LEGACY_ENDPOINT` vẫn tồn tại. API `/info` trả `legacy_path_exists=true` và `cache_path_exists=true`, cho thấy cả hai mount targets có thể vẫn hiện diện.

### Vì sao lỗi có thể lọt qua `--wait`?

Healthcheck API chỉ thử TCP tới database. Một API bị publish thêm port, giữ debug flag hoặc mount không cần thiết vẫn **có thể healthy**. Vì thế kiểm tra nâng cấp cần **policy assertions** bên cạnh functional healthchecks. `--wait` không tự audit nguyên tắc least privilege hoặc network segmentation.

## 13. Đối chiếu runtime thay vì chỉ tin config

### 13.1. Lấy container ID chính xác

~~~bash
docker compose -f compose.yaml -f compose.upgrade.yaml ps -q api
~~~

Đặt ID trả về vào `<API_CONTAINER_ID>`:

~~~bash
docker container inspect \
  --format '{{.Config.Image}}' <API_CONTAINER_ID>

docker container inspect \
  --format '{{json .NetworkSettings.Ports}}' <API_CONTAINER_ID>

docker container inspect \
  --format '{{json .Mounts}}' <API_CONTAINER_ID>

docker container inspect \
  --format '{{json .NetworkSettings.Networks}}' <API_CONTAINER_ID>
~~~

Đây là các trường runtime hữu ích. `.NetworkSettings.Ports` cho thấy host bindings, `.Mounts` cho thấy source/target mount, `.NetworkSettings.Networks` cho thấy các networks container đang gắn.

**Cẩn thận:** output mounts/networks có thể lộ đường dẫn host hoặc topology nội bộ. Chỉ chia sẻ bản đã kiểm tra/redact. Không in toàn bộ `docker inspect` trên production nếu `Config.Env` chứa secrets.

### 13.2. Đừng nhầm `Config.Image` với image ID bất biến

`.Config.Image` có thể cho thấy tag `python:3.13-alpine`, nhưng tag có thể bị gán lại ở registry. Để biết chính xác image ID gắn với container:

~~~bash
docker container inspect \
  --format '{{.Image}}' <API_CONTAINER_ID>
~~~

Trong production, so image ID/registry digest với release manifest đã được phê duyệt. Một bản Compose model hiển thị tag cũ chưa chứng minh byte image cũng cũ; đây là phần của bảo trì nâng cấp an toàn.

### 13.3. Runtime khác model: có thể chỉ vì container chưa recreate

Hãy thử chỉ sửa file `compose.upgrade.yaml` mà không chạy `up`, rồi so:

~~~bash
docker compose -f compose.yaml -f compose.upgrade.yaml config
docker compose -f compose.yaml -f compose.upgrade.yaml ps -q api
~~~

`config` phản ánh **mô hình theo file mới**, còn container ID và runtime inspect vẫn là container đã tạo trước đó. Dùng `docker compose restart api` không ép Engine áp dụng ports/env/mounts mới. Phải dùng `up`/recreate phù hợp sau khi review, có kế hoạch giữ dữ liệu và downtime.

Nếu CLI có option `--force-recreate`, có thể dùng để cô lập bài test trong lab, nhưng production cần cân nhắc request đang chạy, log local, image compatibility và graceful shutdown. **Không recreate chỉ để che nguyên nhân khi model mới vẫn sai.**

## 14. Chuyển sang cấu hình đã làm sạch và xác minh

Sau khi hiểu lỗi merge, chuyển sang file clean:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.upgrade.clean.yaml \
  config -q

docker compose \
  -f compose.yaml \
  -f compose.upgrade.clean.yaml \
  up -d --wait api
~~~

**Thao tác `up` sẽ dùng cùng Compose project** nhờ top-level `name` trong file base. Container API có thể được recreate do env/port/mount/network thay đổi. PostgreSQL DB data trong `db_data` vẫn được giữ.

Kiểm tra:

~~~bash
docker compose -f compose.yaml -f compose.upgrade.clean.yaml \
  ps -a

curl -fsS http://127.0.0.1:18081/health
curl -fsS http://127.0.0.1:18081/info
~~~

Dạng `/info` mong đợi:

~~~json
{
  "python_version": "3.13.x",
  "environment_allowlist": {
    "APP_MODE": "upgraded",
    "FEATURE_FLAG": "(absent)",
    "LEGACY_ENDPOINT": "(absent)",
    "NEW_FLAG": "enabled",
    "DB_HOST": "db",
    "DB_PORT": "5432"
  },
  "legacy_path_exists": false,
  "cache_path_exists": true,
  "db_tcp_reachable": true
}
~~~

Lần nữa, `3.13.x` chỉ là ký hiệu patch version đại diện. Tập biến `SAFE_KEYS` trong Python trả literal `"(absent)"` khi không có key; nó **không phải một biến thực sự đã được Compose cấp giá trị `"(absent)"`**.

### Kiểm tra key thực sự vắng mặt

~~~bash
docker compose -f compose.yaml -f compose.upgrade.clean.yaml \
  exec api python -c \
  'import os; print("present" if "FEATURE_FLAG" in os.environ else "absent")'

docker compose -f compose.yaml -f compose.upgrade.clean.yaml \
  exec api python -c \
  'import os; print("present" if "LEGACY_ENDPOINT" in os.environ else "absent")'
~~~

Tại sao không dùng `[ -z "$FEATURE_FLAG" ]`? Vì key **vắng mặt** khác key **có tồn tại nhưng bằng chuỗi rỗng**. Khi sửa config an ninh, cần phân biệt rõ.

### Kiểm tra port 18080 không còn thuộc API

Thay vì chỉ thử `curl` cổng cũ, dùng container inspect `.NetworkSettings.Ports` hoặc:

~~~bash
docker compose -f compose.yaml -f compose.upgrade.clean.yaml \
  ps -a
~~~

Nếu `18080` vẫn có server trả response, có thể là **process/container khác** đang dùng port đó. Không kết luận đó là API hiện tại nếu chưa kiểm tra ownership.

### Kiểm tra mount và networks

Lấy API ID mới rồi đọc `Mounts` và `NetworkSettings.Networks` như mục 13. Dự kiến API chỉ còn bind `/app/server.py` và mount `/var/cache/api`, không còn `/var/legacy`; networks gồm `app_net` và `metrics_net`, không còn `debug_net`.

Đừng quên **DB service**: `db` vẫn cần `app_net` và `db_data`, không cần bị xóa/recreate chỉ vì thay API. Sau nâng cấp, chạy smoke test/integration test nghiệp vụ nếu ứng dụng thật phụ thuộc database schema.

## 15. Một bẫy khác: trường đã bị loại khỏi config nhưng resource còn trên host

Sau `up` với file clean, bạn có thể vẫn thấy named volume hoặc network cũ khi liệt kê:

~~~bash
docker volume ls \
  --filter "label=com.docker.compose.project=merge-maintenance-lab"

docker network ls \
  --filter "label=com.docker.compose.project=merge-maintenance-lab"
~~~

Điều này **không mặc nhiên là lỗi merge**. Config cuối có thể đã bỏ `legacy_logs` và `debug_net`, nhưng Engine có thể giữ tài nguyên cũ do vòng đời trước. Một volume cũ có thể chứa log hoặc data, cần backup/retention; một network cũ có thể còn container khác gắn.

### Thứ tự xử lý đúng

1. **Chứng minh mô hình cuối sạch** bằng `config` và JSON assertions.
2. **Chứng minh API mới không dùng tài nguyên cũ** bằng inspect mounts/networks/port bindings.
3. **Kiểm kê chủ sở hữu và tài nguyên liên quan**: labels, containers đang mount/gắn mạng, data retention và backup.
4. **Xác nhận quyền/phê duyệt cleanup** của project và không ảnh hưởng DB.
5. **Chỉ dọn đúng đối tượng cũ được phép** bằng công cụ Docker được hỗ trợ; không xóa “mọi volume có label project” theo suy đoán.

### Nguy cơ của `down --volumes`

Lab có `db_data` chứa dữ liệu PostgreSQL. Lệnh:

~~~bash
docker compose -f compose.yaml \
  -f compose.upgrade.clean.yaml down --volumes
~~~

có thể xóa **named volume `db_data`** và dữ liệu DB. Đây **không phải** một phương pháp làm sạch cấu hình sau merge trên hệ thống có dữ liệu cần giữ.

`docker compose down` thông thường gỡ container và network do Compose quản lý theo project, giữ named volumes theo mặc định. Nhưng trên production, down cũng gây downtime; không dùng để xử lý một port dư nếu có thể thay model và recreate service an toàn hơn.

### `--remove-orphans` không phải phép cleanup vô hại

Khi mô hình không còn một service cũ nhưng container cùng project vẫn tồn tại, Compose có option `--remove-orphans` để dọn những container không còn trong file. Tuy nhiên, **orphan có thể là service vẫn đang phục vụ lưu lượng** do file selection/profile sai. Trước khi dùng phải xác nhận đầy đủ bộ file, project scope và hậu quả; không chạy chỉ để “config trông sạch hơn”.

## 16. Các kiểu merge gây lỗi khó thấy ngoài lab

### 16.1. `environment` vắng key không đồng nghĩa unset

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: info
      DEBUG_MODE: "true"
~~~

Override mới:

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: warn
~~~

`DEBUG_MODE` có thể vẫn là `true`. Với API yêu cầu tắt debug, **đây là lỗi bảo mật**. Dùng `!reset null`, `!override` hoặc chuyển debug config sang profile/file opt-in riêng. Nếu muốn key tồn tại nhưng false, ghi `DEBUG_MODE: "false"` và xác minh code hiểu chuỗi đúng nghĩa; không suy từ YAML boolean/mapping.

### 16.2. `env_file` của service khác `--env-file` của CLI

~~~yaml
services:
  api:
    env_file:
      - ./config/api.env
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-info}"
~~~

- `services.api.env_file` cấp biến **cho container**.
- `docker compose --env-file ./release.env` cấp biến **nội suy Compose**.
- `environment.LOG_LEVEL` có thể ghi đè `LOG_LEVEL` từ service `env_file`.
- Bỏ một key trong YAML không chứng minh key không còn, vì `env_file` có thể cấp lại nó.
- `docker compose config --no-env-resolution` chỉ bỏ bước render nội dung service env files; khi container thực chạy, file vẫn có thể cấp biến theo cấu hình.

Để kiểm tra key đã thật sự biến mất, phải xem **mô hình hiệu lực lẫn environment runtime** (chỉ key không nhạy cảm). Không dump toàn bộ file `env_file` hoặc `printenv` trên hệ thống thật.

### 16.3. `command` và `entrypoint` không nên bị nối vô thức

Ở nhiều trường, override `command` hoặc `entrypoint` **thay** giá trị cũ; không phải hai shell command tự được ghép. Khi nâng cấp image có entrypoint/CLI flags khác, cần review:

~~~yaml
services:
  worker:
    command: ["python", "-m", "worker", "--mode", "new"]
~~~

Không chỉ xem file upgrade mà bỏ qua `entrypoint` kế thừa có thể đổi cách truyền argv. Cũng cần kiểm tra `user`, `working_dir`, signal handling, `stop_grace_period` và compatibility của binary trong image mới.

### 16.4. `healthcheck.test` thay đổi có tính chuyên biệt

~~~yaml
services:
  api:
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "print('ok')"
~~~

Nếu override thay `healthcheck.test` bằng một command mới nhưng **interval/timeout/retries** vẫn kế thừa, model cuối có thể trở nên không phù hợp với endpoint/latency mới. Khi đổi đường dẫn readiness hoặc tăng thời gian startup, cần review **toàn bộ healthcheck object**, không chỉ dòng test mới.

Một command `python -c "print('ok')"` có thể trả exit 0 ngay cả khi DB chết; dùng nó trên production sẽ tạo **healthy giả**. Healthcheck phải phù hợp điều kiện sẵn sàng của service, và vẫn cần integration tests.

### 16.5. Legacy `build` vẫn còn khi file sau chỉ đổi `image`

Giả sử base dev:

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile.dev
    image: local/api:dev
~~~

File production:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:release-42
~~~

Kết quả merge có thể còn **`build` và `image`**. Khi dùng `up --build` hoặc `pull_policy`/flags khác, workflow có thể build từ context cũ thay vì sử dụng artifact release đã kiểm chứng. Không tự suy Compose sẽ luôn pull hay build theo cùng cách trong mọi hoàn cảnh; xem CLI, `pull_policy`, image presence và flags.

Giải pháp: tách build/dev file khỏi production base, đưa artifact digest vào release config, review `config` và tránh vô tình gọi `up --build` khi rollback.

### 16.6. `ports`, `expose` và `network_mode` không đồng nghĩa

- `ports` công bố port container ra host.
- `expose` chủ yếu là metadata/khai báo port nội bộ; không tự publish host port.
- Các container cùng network thường có thể kết nối tới port mà process lắng nghe dù bạn không có `expose`.
- `network_mode: host` hoặc những mode đặc biệt có semantics khác user-defined network; không thay chúng chỉ để “sửa port”.
- `ports` không phải cơ chế kiểm soát quyền từ container khác trên cùng network.

Khi nâng cấp network segmentation, kiểm tra cả **host bindings và network membership**. Việc xóa port public không tự cô lập API khỏi các container cùng mạng.

## 17. Những trường cũ nhạy cảm: secrets, configs, quyền và routing

Một số trường cũ ít hiển thị trên đường đi HTTP nhưng rủi ro lớn hơn port, vì chúng mở rộng quyền của container.

### 17.1. Secret grant theo target có thể được giữ

File nền:

~~~yaml
services:
  api:
    secrets:
      - source: legacy_api_token
        target: legacy_api_token
~~~

Override nâng cấp:

~~~yaml
services:
  api:
    secrets:
      - source: current_api_token
        target: current_api_token
~~~

Nếu hai grants khác `target`, cấu hình cuối có thể vẫn cấp **cả secret cũ và mới**, thay vì hiểu rằng secret mới thay secret cũ. Đó là lý do cần rà soát `services.api.secrets` **sau merge**, không chỉ nhìn vào file upgrade.

**Không copy ví dụ này vào lab trực tiếp**: `legacy_api_token` và `current_api_token` ở đây là ký hiệu minh họa, chưa được định nghĩa trong top-level `secrets`. Với project thật, cần quản lý secrets từ nguồn an toàn và kiểm tra grant/target, không in plaintext bằng `cat` trong container.

Tương tự, `configs` có thể giữ các target cấu hình cũ. Nếu file config legacy chứa endpoint admin hoặc certificate cũ, việc không loại nó có thể dẫn đến ứng dụng vô tình đọc nhầm.

### 17.2. Mount Docker socket là rủi ro đặc biệt

~~~yaml
services:
  worker:
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
~~~

Trường này có thể là một phần của lab/debug cũ, nhưng khi được kế thừa sang production, nó có thể cấp quyền điều khiển Docker Engine ở mức rất cao cho process container. **Không giữ mount Docker socket trừ khi có thiết kế và kiểm soát quyền thực sự cần thiết**. Chỉ đặt `read_only: true` lên socket bind mount không mặc nhiên biến API Docker thành read-only; quyền truy cập socket có thể vẫn cho phép các thao tác qua API.

Để xử lý, bỏ mount khỏi model đã merge, recreate container và xác minh `Mounts` thực. Đừng tự xóa file socket trên host.

### 17.3. `privileged` và Linux capabilities

Nếu base có `privileged: true`, `cap_add` hoặc một `security_opt` được bật cho debug, file upgrade không nhắc lại chúng **không bảo đảm đã loại bỏ**. Kiểm tra model đầy đủ và runtime `HostConfig`.

Cần cân nhắc:

- `user` và `group_add`: ứng dụng mới có còn chạy non-root đúng quyền không?
- `read_only` root filesystem: có phù hợp với đường ghi mới không?
- `cap_add`/`cap_drop`: có quyền vượt nhu cầu không?
- `security_opt`/seccomp/AppArmor: có còn chính sách hardening không?
- Mounts `:rw` và `:ro`: source path, target, quyền mới có khác không?

Một container healthy chưa chứng minh nó tuân thủ nguyên tắc **least privilege**.

### 17.4. Routing labels và proxy configuration

Một service cũ có thể được gắn:

~~~yaml
services:
  api:
    labels:
      - "traefik.http.routers.old-api.rule=Host('old.example.invalid')"
~~~

Ở đây string chỉ là **minh họa cú pháp label**, không bảo đảm mọi proxy hiểu đúng format. Nếu file upgrade chỉ thêm router label mới mà không loại router cũ, reverse proxy có thể tiếp tục công bố đường cũ. Review `labels` sau merge và cấu hình proxy hiệu lực; không đánh đồng xóa Compose `ports` với xóa mọi public ingress route.

### 17.5. Cờ debug và dữ liệu nhạy cảm

Các key như `DEBUG`, `ADMIN_MODE`, `CORS_ALLOW_ALL`, `ALLOW_INSECURE_HTTP` hay `METRICS_PUBLIC` có thể tồn tại do mapping merge. Không có naming convention tự bảo vệ bạn: **chính sách phải nói rõ key nào được phép tồn tại trong production** và assertion phải đọc model cuối.

Tuy nhiên, `environment` không phải nơi thích hợp để lưu plaintext secrets lâu dài nếu có secret manager/Compose secrets phù hợp. Khi kiểm tra legacy variables, không in toàn bộ `docker compose config --environment` hoặc `docker compose exec env` vào log công cộng. Chỉ báo **tên key vi phạm**, không báo giá trị nhạy cảm.

## 18. Runbook bảo trì: kiểm tra trước, triển khai sau, đối chiếu runtime

Một đợt nâng cấp không nên bắt đầu bằng `docker compose up -d` rồi mới tìm xem port nào bị giữ. Hãy đặt **model review** thành một gate trước mọi thao tác runtime.

~~~mermaid
flowchart TD
    A["Chốt release/image + config revision"]
    B["Ghi đúng -f / --env-file / -p<br/>và Docker context"]
    C["docker compose config -q<br/>config YAML/JSON"]
    D{"Có trường không còn phù hợp?"}
    E["Sửa base/override/reset<br/>không xóa DB volume"]
    F["Policy assertions<br/>ports/env/mounts/networks/secrets"]
    G{"Model đạt?"}
    H["Backup/rollback readiness<br/>image cũ + DB compatibility"]
    I["docker compose up -d --wait<br/>recreate theo kế hoạch"]
    J["Inspect runtime và tests<br/>API/DB/contract/security"]
    K{"PASS?"}
    L["Ghi release record<br/>theo dõi, cleanup riêng"]
    M["Điều tra và quyết định<br/>rollback/roll-forward an toàn"]
    A --> B --> C --> D
    D -->|"Có"| E --> C
    D -->|"Không"| F --> G
    G -->|"Không"| E
    G -->|"Có"| H --> I --> J --> K
    K -->|"Có"| L
    K -->|"Không"| M
~~~

### 18.1. Trước nâng cấp: ghi last-known-good

Ghi lại:

1. Image reference/digest thực của mọi service thay đổi, không chỉ tag mutable.
2. Git commit hoặc artifact version của từng file Compose, thứ tự `-f` và profile.
3. Nguồn env (shell/`.env`/`--env-file` và service `env_file`).
4. Project name/Docker context, published host ports và networks.
5. Named volumes và DB schema/data compatibility.
6. Secret references, không lưu plaintext.
7. Healthcheck, business smoke test baseline và metric error/latency.
8. Thời điểm rollback window đóng và image retention policy.

**Rollback image/config cũ không đảo dữ liệu PostgreSQL**. Nếu nâng cấp có migration phá tương thích, cần kế hoạch expand–migrate–contract hoặc roll-forward/DB recovery riêng. Không xem `down --volumes` là bước rollback.

### 18.2. Render và phân loại diff

Khi có base model và candidate model, kiểm tra diff **cấu trúc sau render** thay vì chỉ diff source lines. Những thay đổi nên được phân loại:

| Loại | Ví dụ | Phê duyệt |
| --- | --- | --- |
| **Dự kiến** | Python 3.12 → 3.13, port 18080 → 18081 | Có release record và test. |
| **Dự kiến nhưng rủi ro** | Bỏ debug network, đổi secret target, thay DB schema | Có plan bảo mật/tương thích/dữ liệu. |
| **Không mong muốn** | Giữ cả hai host ports, vẫn có legacy token/flag | Chặn deploy, sửa merge. |
| **Chưa rõ** | Thêm mount/named volume, sửa healthcheck/restart | Điều tra owner, không tự phê duyệt. |
| **Có thể phá dữ liệu** | Đổi project name/volume mapping, xóa `db_data` | Dừng, xác nhận backup và migration plan. |

Nếu muốn dùng công cụ diff, cần tránh ghi raw config có secrets vào artifact công khai. Có thể trích field được phép (image, ports, networks, mount targets, tên environment keys) rồi diff theo JSON; giữ nguyên hash/config snapshot trong kho bảo mật nếu phải phục vụ audit.

### 18.3. Tạo lại container đúng phạm vi

Với lab, sau khi sạch model mới chạy:

~~~bash
docker compose -f compose.yaml -f compose.upgrade.clean.yaml \
  up -d --wait api

docker compose -f compose.yaml -f compose.upgrade.clean.yaml \
  ps -a
~~~

Trong production, chạy đúng project và CLI args đã được phê duyệt, cân nhắc downtime khi API một replica bị recreate. `depends_on` không tự bảo đảm readiness suốt vòng đời và `--wait` không thay consumer contract tests.

Không chạy `up --build` trên release chỉ định image digest nếu mục tiêu là deploy đúng artifact đã kiểm chứng; cũng không dùng mutable tags mà không có registry immutability policy.

### 18.4. Đo ở runtime sau nâng cấp

Sau `up`:

- So **image ID/digest** runtime với release record.
- Kiểm tra **port bindings** không còn port cũ.
- Kiểm tra **environment key presence**: key cũ phải absent, không chỉ value rỗng.
- Kiểm tra **mounts**: không còn Docker socket/legacy path; new mount có `ro/rw` đúng.
- Kiểm tra **network memberships**: chỉ networks được phép.
- Kiểm tra **secrets/configs grants**: target/quyền và file có mặt đúng scope, không in nội dung.
- Chạy **healthcheck + business smoke/integration tests**, đặc biệt với DB.
- Đọc logs/metrics để phát hiện crash/retry/security regression.
- Ghi runtime evidence và ngày kết thúc rollback window.

**Chỉ đánh dấu nâng cấp hoàn tất khi các bằng chứng dự kiến đều đạt.** `config -q` PASS một mình không đủ.

## 19. Khi nào nên sửa base thay vì thêm override khác?

Nhiều file override chồng nhau có thể là dấu hiệu cấu hình đang khó bảo trì:

~~~text
compose.yaml
compose.dev.yaml
compose.debug.yaml
compose.stage.yaml
compose.prod.yaml
compose.prod-hotfix.yaml
compose.prod-hotfix-2.yaml
~~~

Nếu mỗi lần sửa một field cũ lại thêm một file mới, đội vận hành có thể không còn nhớ tổ hợp file nào là nguồn chuẩn. Khi đó, **tái cấu trúc source** thường tốt hơn tiếp tục đặt `!reset`/`!override` khắp nơi.

### Một thiết kế lành mạnh hơn

- **Base tối thiểu:** services, networks, volumes, secret references cần thiết ở mọi môi trường.
- **Dev-only overrides:** bind mounts mã nguồn, debugger, host ports, build context, verbose logging, profiles test.
- **Production release config:** image digest, ingress và policy/security đã kiểm thử, không kế thừa debug service.
- **Config schema/allowlist:** công bố những biến/mounts/ports/networks được phép.
- **Release-specific snapshot:** giữ được phiên bản image + Compose/config tương thích để rollback.

Ví dụ không nhất thiết phải dùng `!override` nếu `compose.yaml` đã không chứa `debug_net` hoặc `legacy_logs`; khi đó chỉ có file dev mới thêm chúng, còn production không chọn file dev.

### Khi nào `!override` vẫn là lựa chọn tốt?

- Có một file base chung chưa thể refactor ngay.
- CLI của laptop/runner/host đồng nhất và đã hỗ trợ `!override`.
- Việc thay cả danh sách `ports`/`volumes`/`networks` là có chủ đích.
- Reviewer hiểu rằng mọi phần tử/key cần giữ phải được khai báo lại.
- Có CI assertion để chặn việc quên DB host, secret grants, mounts hoặc logging.

### Khi nào nên tách hẳn Compose release file?

Nếu production có topology, secrets, image policy và quyền khác xa dev, một file release đã render/được duyệt có thể dễ audit hơn một chuỗi 6 overrides. Tuy nhiên, cần giữ source/version/manifest để rollback và tránh sửa file generated ngoài quy trình kiểm soát.

## 20. Chẩn đoán lỗi merge và nâng cấp theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Bằng chứng cần tìm |
| --- | --- | --- |
| Host port cũ vẫn hoạt động sau nâng cấp | `ports` được ghép theo khóa khác nhau | `config.ports`, inspect bindings container ID. |
| `config -q` PASS nhưng policy fail | Config hợp lệ về cú pháp nhưng còn legacy fields | JSON assertion và review. |
| `FEATURE_FLAG` vẫn có dù override không khai báo | `environment` merge theo key | `config.environment`, `exec` selected key. |
| `LEGACY_ENDPOINT` vắng YAML nhưng runtime có | Kế thừa base hoặc service `env_file` | Kiểm tra toàn bộ sources và model cuối. |
| Mount `/var/legacy` vẫn tồn tại | `volumes` merge theo target khác nhau | `config.volumes` và `inspect Mounts`. |
| API có cả `debug_net` và `metrics_net` | `networks` chưa được thay danh sách | `config` và `inspect Networks`. |
| Top-level `debug_net` còn sau khi service bỏ | Declaration vẫn tồn tại trong base | `config.networks` và file order. |
| Volume cũ vẫn trên disk dù config sạch | Lifecycle volume độc lập với container | `docker volume ls`/inspect owner, không xóa bừa. |
| Sau upgrade API đọc DB “trống” | Đổi project name/volume mapping | `-p`, container mount target và labels. |
| `!override` bị parser báo lỗi | CLI cũ hơn khả năng hỗ trợ | `docker compose version`, refactor fallback. |
| `config` sạch nhưng container vẫn còn port/env cũ | Chưa recreate; chỉ sửa file/`restart` | ID và runtime inspect, `up` đúng args. |
| API mới unhealthy sau clean env | `!override` vô tình bỏ `DB_HOST`/`DB_PORT` | Kiểm tra đầy đủ env allowlist, health/logs. |
| PostgreSQL healthy nhưng API lỗi nghiệp vụ | Health chỉ test connectivity, không SQL app contract | Integration/SQL/consumer tests. |
| Host báo port already allocated | Project/container khác đang dùng port | `ps`, bindings và host process ownership. |
| API không chạy sau đổi Python image | Dependency/code không tương thích interpreter mới | Logs, image ID, unit/integration tests. |
| `up --build` bất ngờ build code dev | `build` còn kế thừa trong model | `config.services.api.build`, release policy. |
| Debug/admin service xuất hiện trong prod | Profile/file selection sai | `--profile`, `config --services`, deploy command. |
| Old secret còn được cấp | `secrets` grant target mới không xóa grant cũ | `config.services.api.secrets`, permission review. |
| Reverse proxy vẫn route domain cũ | Routing labels cũ được merge/giữ | Render labels và proxy active config. |
| Container không còn debug net nhưng có quyền host cao | `privileged`/`cap_add`/socket mount còn | Compose+runtime security settings. |
| Image tag đúng nhưng byte artifact sai | Mutable tag hoặc pull policy thay | Digest/ID vs release record. |
| Network external biến mất khi đổi file | Thay danh sách mạng thiếu network cần thiết | `config`/membership, topology contract. |
| CI PASS laptop nhưng fail runner | Different CLI version, shell env, context, project | In version/args, audit config runner. |
| Rất khó hiểu nhiều file chồng | Base/override thiếu phân chia dev/prod | Refactor file ownership, release snapshots. |

### Cây quyết định điều tra

~~~mermaid
flowchart TD
    S["Cấu hình nâng cấp bị nghi sai"]
    A["Xác định -f / -p / env / context"]
    B["config -q và config JSON"]
    C{"Model có legacy field?"}
    D["Sửa override/reset/thiết kế base"]
    E["Inspect container image/env/<br/>ports/mounts/networks"]
    F{"Runtime khớp model?"}
    G["up -d/recreate theo kế hoạch"]
    H["Health + security + business tests"]
    I{"Tất cả PASS?"}
    J["Record release, monitor, cleanup riêng"]
    K["Điều tra compatibility/<br/>rollback hoặc roll-forward"]
    S --> A --> B --> C
    C -->|"Có"| D --> B
    C -->|"Không"| E --> F
    F -->|"Không"| G --> E
    F -->|"Có"| H --> I
    I -->|"Có"| J
    I -->|"Không"| K
~~~

Không sửa nhầm tầng: nếu model có `FEATURE_FLAG` legacy, đừng thay network để “hết log debug”. Nếu model đã sạch mà runtime còn cũ, đừng thêm overrides nữa; xem container lifecycle. Nếu runtime đúng nhưng app lỗi, xem code compatibility, DB schema và external dependencies.

## 21. Cleanup và rollback có giới hạn trên single host

Trong lab, nếu đã thử clean upgrade và muốn quay về **base v1**, có thể render lại:

~~~bash
docker compose -f compose.yaml config -q
docker compose -f compose.yaml up -d --wait api
~~~

Lệnh này chọn lại image Python 3.12 và base config legacy để minh họa rollback của **API image/config**. Nó không rollback PostgreSQL volume/data, cũng không khôi phục external side effects. Khi làm thật, chỉ quay về release cũ nếu schema/data/secrets còn tương thích và image cũ đã được giữ dưới một digest/ID có chứng cứ.

Sau khi kết thúc lab, có thể dừng container/network đúng project:

~~~bash
docker compose -f compose.yaml down
docker volume ls --filter "label=com.docker.compose.project=merge-maintenance-lab"
~~~

Theo mặc định, `down` không xóa named volumes. Volume `db_data` chứa PGDATA có thể vẫn tồn tại và sẽ được dùng lại nếu project phục hồi với cùng volume name. Những legacy volumes không còn trong file final cũng có thể vẫn ở Engine, cần kiểm kê riêng.

**Không dùng `down --volumes` để xử lý merge dư field** khi có dữ liệu quan trọng. Xóa sạch lab chỉ phù hợp sau khi xác nhận tên project, các volumes là tạm và mất dữ liệu được chấp nhận. Trên shared host, cũng không dùng `docker system prune -a --volumes` như một “lệnh dọn sau upgrade” chung.

### Sau rollback có cần xem lại trường cũ?

Có. Nếu chọn lại base v1 vì lỗi Python 3.13, các legacy fields của v1 sẽ xuất hiện trở lại **theo release v1 đã chọn**. Có thể nó vẫn đáp ứng yêu cầu tạm thời, hoặc đã bị security policy cấm. Một rollback có thể phục hồi chức năng nhưng **mở lại bề mặt truy cập/secret** cũ; cần có quyết định rủi ro và một phương án hotfix/roll-forward.

## 22. Checklist audit merge trước mỗi đợt bảo trì

~~~text
[ ] Xác nhận Docker context/Engine và tên project (-p/name).
[ ] Ghi đầy đủ thứ tự -f, profiles và --env-file của lệnh deploy.
[ ] Docker Compose CLI/Engine hỗ trợ mọi thuộc tính và YAML tags cần dùng.
[ ] Render config -q và config sau nội suy trên đúng runner/host.
[ ] So model cuối bằng JSON assertion, không chỉ diff YAML source.
[ ] Image reference/digest khớp release được phê duyệt.
[ ] Không kế thừa build context/dev Dockerfile vào production.
[ ] Command, entrypoint, working_dir và user đúng image mới.
[ ] Không còn debug env, legacy endpoints hoặc biến chứa credential cũ.
[ ] Phân biệt environment key absent với empty string.
[ ] Host ports và host IP bindings đúng allowlist, không giữ cổng cũ.
[ ] DB/broker không publish ports ngoài yêu cầu.
[ ] Mount target/source/ro-rw đúng; không giữ Docker socket/debug mounts.
[ ] Network membership đúng; không còn debug/external network không cần.
[ ] Secret/config grants chỉ cấp đúng target cho đúng service.
[ ] Top-level volumes/networks không chứa declarations không phù hợp.
[ ] PostgreSQL volume/data được giữ an toàn, không bị xóa khi cleanup.
[ ] Healthcheck.test/start_period/interval/retries khớp phiên bản mới.
[ ] depends_on không bị nhầm là kiểm thử tích hợp database.
[ ] Logging policy và retention không làm đầy host.
[ ] Quyền privileged/capabilities và resource limits đã được review.
[ ] Ingress/proxy labels không giữ hostname hoặc backend legacy.
[ ] Debug/test profile services không bị bật nhầm.
[ ] Có release image/config cũ và kế hoạch dữ liệu tương thích để rollback.
[ ] Có kế hoạch recreate/downtime, shutdown và monitoring.
[ ] Sau up: inspect image, bindings, mounts, networks, env allowlist.
[ ] Health, SQL/consumer contract, integration và security tests PASS.
[ ] Ghi release record, expected/actual, phê duyệt và thời điểm.
[ ] Cleanup tài nguyên cũ được thực hiện theo một quy trình riêng.
~~~

### Tại sao checklist vẫn cần chạy trên môi trường đích?

Ngay cả khi CI PASS, có thể tồn tại khác biệt giữa laptop và production: Docker Compose version, Docker Engine, rootless mode, registry credentials, shell env, firewall, Docker context hay các image cache. Vì vậy **kiểm tra cấu hình sau merge trên đúng môi trường deploy**, rồi kiểm tra runtime sau `up`. Một lệnh `config -q` PASS không thay phép thử ứng dụng, bảo mật hoặc trạng thái dữ liệu thực tế.

Một thay đổi Compose **không chỉ là thay vài dòng YAML**: nó có thể recreate container, thay cổng, mount hoặc network, và có thể ảnh hưởng request đang xử lý. Bảo trì phải có release control, backup/rollback plan và quan sát sau triển khai, đặc biệt khi stack có database bền vững.

## 23. Bài tập thực hành

**Bài 1 — Mapping inheritance.** Base khai báo `APP_MODE=legacy`, `FEATURE_FLAG=true`, `DB_HOST=db`; override chỉ sửa `APP_MODE=upgraded`. Viết mô hình environment cuối và giải thích vì sao `FEATURE_FLAG` vẫn có.

**Bài 2 — Port uniqueness.** Base publish `127.0.0.1:18080:8000`, upgrade thêm `127.0.0.1:18081:8000`. Vì sao có thể giữ cả hai mappings? Những trường nào tham gia khóa định danh port?

**Bài 3 — Mount target.** Base mount `legacy_logs:/var/legacy`, upgrade thêm `cache_data:/var/cache/api`. Vì sao cả hai thường còn trong model? Khi nào một mount được xem là cùng target?

**Bài 4 — Network membership.** Base gắn `app_net` và `debug_net`, upgrade thêm `metrics_net`. Hãy dự đoán mạng còn gắn với API và giải thích rủi ro network cũ.

**Bài 5 — Dựng lab.** Tạo `compose.yaml`, `compose.upgrade.yaml`, `compose.upgrade.clean.yaml`, `app/server.py`, `.env`, secret file. Chạy `config -q` với đúng file order.

**Bài 6 — Baseline runtime.** Dựng base v1, gọi `/info` ở port 18080, ghi Python version, `FEATURE_FLAG`, mount path tồn tại và networks thật.

**Bài 7 — Upgrade chưa sạch.** Dùng file upgrade chưa sạch, kiểm tra cả ports 18080/18081, `LEGACY_ENDPOINT`, `legacy_logs` và `debug_net` có còn hay không.

**Bài 8 — Config syntax vs policy.** Vì sao `config -q` có thể PASS dù `FEATURE_FLAG=true` và port 18080 còn? Viết ba assertions buộc config phù hợp yêu cầu nâng cấp.

**Bài 9 — `!override`.** Dùng file clean, xác minh chỉ còn port 18081, env allowlist, cache mount và app/metrics networks. Tại sao phải khai báo lại `DB_HOST`/`DB_PORT`?

**Bài 10 — `!reset`.** Viết override dùng `FEATURE_FLAG: !reset null` và `ports: !reset []`. Làm thế nào để vẫn công bố một cổng host mới nếu cần?

**Bài 11 — Key vắng so với chuỗi rỗng.** So `FEATURE_FLAG: ""`, biến không tồn tại và custom tag reset. Viết phép kiểm Python phân biệt membership trong `os.environ`.

**Bài 12 — JSON policy.** Dùng `config --format json` và `jq -e` để khẳng định không còn `LEGACY_ENDPOINT`, `/var/legacy`, `debug_net` và old published port.

**Bài 13 — Runtime inspect.** Lấy container ID API, đọc `.Image`, `NetworkSettings.Ports`, `Mounts` và `NetworkSettings.Networks`. Chỗ nào có thể khác model trước khi recreate?

**Bài 14 — Restart.** Chỉ sửa YAML rồi `restart api`. Vì sao environment/port/mount chưa chắc đổi? Dùng thao tác nào để áp dụng cấu hình tạo container mới?

**Bài 15 — Volume còn trên host.** Sau clean upgrade, `legacy_logs` vẫn hiện trong `docker volume ls`. Đây có chắc là lỗi merge không? Cần kiểm tra quyền sở hữu, dữ liệu và consumer thế nào trước cleanup?

**Bài 16 — Bảo vệ PostgreSQL.** Vì sao `docker compose down --volumes` không phải cách dọn một legacy volume? Mô tả nguy cơ với `db_data`.

**Bài 17 — Sai project.** Một người upgrade dùng `-p merge-upgrade-v2` thay vì project gốc. Vì sao DB có thể trông trống? Cách xác nhận project/volume đúng?

**Bài 18 — Shell override.** File `.env` có `NEW_API_PORT=18081` nhưng shell đang đặt `NEW_API_PORT=18082`. Biến nào thường được dùng để nội suy? Làm sao kiểm chứng và khôi phục shell an toàn?

**Bài 19 — Service env_file.** Key `LEGACY_ENDPOINT` vắng trong `environment` nhưng vẫn được service `env_file` cấp. Vì sao cần kiểm tra cả model và runtime?

**Bài 20 — Secret target.** Base cấp `legacy_api_token`, upgrade cấp `current_api_token` với target khác. Điều gì có thể tồn tại sau merge? Cần audit grants thế nào mà không in plaintext?

**Bài 21 — Build/image.** Dev base có `build: ./api`, production override chỉ sửa `image`. Vì sao `up --build` có thể cho ra artifact ngoài ý định? Đề xuất phân tách dev/prod tốt hơn.

**Bài 22 — Healthcheck.** Bản mới thay `healthcheck.test` nhưng vẫn giữ `interval`/`timeout` quá thấp từ base. Hãy nêu rủi ro healthy giả, unhealthy giả và log noise.

**Bài 23 — Docker socket.** Một bind mount `/var/run/docker.sock:/var/run/docker.sock` còn từ debug. Vì sao đặt mount read-only không tự đảm bảo an toàn? Làm thế nào loại khỏi model và container runtime?

**Bài 24 — Routing labels.** Một reverse proxy router label cũ vẫn có trong `config.labels`. Tại sao chỉ xóa một `ports` mapping chưa chắc đã xóa public route?

**Bài 25 — Mutable tag.** `image: app:stable` không đổi text nhưng image ID khác giữa hai đợt deploy. Phân biệt model text với artifact provenance và đề xuất pin digest.

**Bài 26 — CLI version.** Laptop hỗ trợ `!override` nhưng runner báo unknown tag. Nêu ba phương án: upgrade CLI có kiểm thử, refactor base hoặc dùng release Compose file đầy đủ.

**Bài 27 — Orphan cleanup.** Một container debug cùng project không còn ở model cuối. Tại sao `--remove-orphans` phải được review trước khi chạy trên host nhiều service?

**Bài 28 — Security policy.** Thiết kế một CI allowlist cấm `privileged: true`, host Docker socket mount, debug/admin profiles, public DB port và secret grants legacy. Phân biệt static config với runtime.

**Bài 29 — Rollback.** Nâng Python 3.13 làm lỗi dependency. Cách chọn lại release image/config v1 có chứng cứ và không làm mất `db_data` là gì? Nếu migration đã phá v1 thì nên làm gì?

**Bài 30 — Runbook.** Viết runbook bảo trì có: xác định context/project/files, render model, phân loại diff, policy assertions, backup, `up`, inspect runtime, test nghiệp vụ/security, rollback decision và cleanup riêng.

**Tiêu chí đạt:** bạn dự đoán đúng merge của mapping environment, ports, volumes, networks và các trường đặc biệt; dùng `docker compose -f ... config`, `--format json`, `!reset`/`!override` khi CLI hỗ trợ; phát hiện trường cũ còn dù file nâng cấp không nhắc; kiểm tra runtime sau recreate; giữ nguyên dữ liệu PostgreSQL và đưa kiểm tra model cuối vào CI trước release.

## Ghi nhớ

**Khi bảo trì hoặc nâng cấp Docker Compose, một file override mới không tự loại mọi cấu hình cũ.** Environment có thể giữ biến legacy; ports có thể giữ nhiều host mappings; volumes merge theo mount target; networks, secrets, configs và routing labels cũng cần audit. Hãy giữ **đúng thứ tự file, project, profile, nguồn env và Docker context** khi chạy `docker compose config`. Dùng JSON assertions cho các trường không còn phù hợp; khi cần thay toàn bộ thuộc tính, dùng `!override`/`!reset` trên CLI tương thích hoặc tái thiết kế base/override. Sau `up`, đối chiếu image, env, port, mount, network và hành vi; **`restart` không tự áp dụng model mới lên container cũ**. Bỏ reference khỏi Compose không tự xóa volume/network đã tồn tại: **không dùng `down --volumes` để làm sạch một cấu hình nâng cấp nếu PostgreSQL còn dữ liệu cần giữ**.






