# Khác biệt nền tảng

## Đồng bộ phiên bản Compose trong nhóm và kiểm tra tệp cấu hình dùng chung

Một nhóm có thể cùng lưu **compose.yaml** trong Git nhưng vẫn nhận kết quả khác nhau: máy Linux chạy Docker Engine trực tiếp, macOS/Windows dùng Docker Desktop và một CI runner cài Compose plugin khác phiên bản. Trên máy của người A, **docker compose config** được chấp nhận; máy người B báo cấu hình không được hỗ trợ; còn ở CI, biến môi trường đã nội suy sang giá trị khác, cổng host bị chiếm hoặc bind mount không tìm thấy file.

Bài toán không chỉ là “cả nhóm đều cài Docker”. Cần thống nhất **hợp đồng tương thích** giữa:

1. **Docker Compose CLI/plugin v2** đọc và chuẩn hóa Compose model.
2. **Docker Engine/daemon** thực thi container, network, volume và port publishing.
3. **Nền tảng host** (Linux native, Docker Desktop, WSL2, CI runner), filesystem và shell.
4. **Tập tệp Compose** (**-f** theo đúng thứ tự), biến nội suy và profile đang dùng.
5. **Image artifacts** và platform CPU của Docker daemon.

Mục tiêu là để mọi thành viên và pipeline kiểm tra **cùng một cấu hình hiệu lực**, xác định được sai khác do môi trường, tránh cập nhật Compose file theo cách chỉ chạy trên máy một người.

Bài thuộc chương **Khác biệt nền tảng**, module **DEVOPS_DOCKER_COMPOSE**. Module hướng dẫn khai báo/vận hành ứng dụng nhiều container bằng service, network, volume, biến môi trường, healthcheck, phụ thuộc và secrets; các stack phát triển hoặc kiểm thử tích hợp cần có tính tái tạo và dễ xử lý sự cố. Trọng tâm ở đây là **đồng bộ công cụ Compose trong nhóm và xác thực cấu hình chung**, không dùng một phiên bản máy cá nhân làm tiêu chuẩn ngầm cho cả dự án.

> **Nguyên tắc:** Commit Compose file vào Git là **điều kiện cần**, không đủ. Phải ghi rõ phiên bản Compose đã kiểm chứng, kiểm tra **docker compose config** với **cùng file set + cùng env nguồn + đúng project**, và thử chạy stack/test trên những môi trường mà nhóm chính thức hỗ trợ.

### 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **Compose v2 plugin**, **Docker Engine**, **Docker CLI**, **Buildx**, Compose Specification và cú pháp legacy.
2. Giải thích vì sao **version: "3.8"** ở đầu file không ghim phiên bản Compose đang được sử dụng.
3. Thiết lập một **compatibility contract** trong nhóm: phiên bản tối thiểu đã test, platform, update cadence và trách nhiệm nâng cấp.
4. Sử dụng **docker compose version**, **docker version**, **docker context** để xác định môi trường thật.
5. Kiểm tra một file bằng **docker compose config --quiet**, **--services**, **--images**, **--profiles** và bản model đã render.
6. Hiểu cách Compose ghép **compose.yaml** với các overrides theo đúng thứ tự **-f**, tránh dùng nhầm tệp được tự nạp.
7. Phân biệt **.env**, **--env-file**, **env_file**, shell environment và biến **APP_TAG**, **APP_ENV**.
8. Nhận diện khác biệt Linux/macOS/Windows về path, bind mounts, quyền file, CRLF/LF và case sensitivity.
9. Xây dựng lab **API Python + Redis + file cấu hình dùng chung**, với overrides cho local dev và CI.
10. Chạy kiểm tra cấu hình và integration smoke bằng Compose trước khi merge pull request.
11. Tổ chức kiểm tra thay đổi Compose, image compatibility và rollback khi cập nhật Docker Desktop/Compose plugin.
12. Chẩn đoán lỗi “chạy máy tôi được”, từ nội suy biến đến network/DNS, bind mount và thiếu feature.

### 2. Sơ đồ các thành phần thường bị gọi chung là “Docker version”

~~~mermaid
flowchart TB
    Git["Repository dùng chung<br/>compose.yaml + overrides + env examples"] --> CLI["docker compose v2 plugin<br/>parse, merge, interpolate, validate"]
    Shell["Shell environment / --env-file"] --> CLI
    CLI --> Model["Compose model hiệu lực"]
    Model --> Engine["Docker Engine / daemon"]
    Engine --> Containers["Services, containers, networks, volumes"]
    Desktop["Host platform<br/>Linux / macOS / Windows / CI"] --> CLI
    Desktop --> Engine
    Registry["Image registry<br/>manifest amd64/arm64"] --> Engine
~~~

Cần phân biệt hai thao tác:

- **docker compose config** chủ yếu xử lý cấu hình: đọc files, nội suy biến, merge/normalize và kiểm tra model. Nó không chứng minh Docker daemon có đủ quyền/chỗ trống để chạy app.
- **docker compose up** điều khiển Engine để tạo containers, volumes và networks; kết quả còn phụ thuộc host, image/platform, disk, cổng và runtime permissions.

**Một Compose YAML parse được nhưng không phải là bằng chứng deploy thành công.** Ngược lại, một service healthy trên máy cá nhân không chứng minh CI/staging chạy đúng khi file set hoặc env bị khác.

### 3. Compose v2 plugin, Engine và Buildx có vòng đời riêng

| Thành phần | Lệnh kiểm tra | Vai trò |
|---|---|---|
| **Docker CLI** | **docker --version** | Client binary giao tiếp với Docker Engine |
| **Docker Engine** | **docker version** / **docker info** | Server tạo và vận hành container, network, volume |
| **Compose v2 plugin** | **docker compose version** | CLI đọc model và thực thi Compose workflows |
| **Buildx** | **docker buildx version** | Build backend/tooling, hữu ích cho multi-platform builds |
| **Docker context** | **docker context show** / **docker context ls** | Chọn daemon đích (local/Desktop/remote) |
| **Image manifest** | Registry image metadata | Quyết định image có chạy đúng CPU/OS target không |

Chạy cùng bộ lệnh trên mọi máy đã được nhóm hỗ trợ:

~~~bash
docker --version
docker version
docker compose version
docker buildx version
docker context show
docker context ls
~~~

Nếu **docker --version** thành công nhưng **docker info** báo không kết nối được daemon, đó là vấn đề **Engine/context/permission**, không nhất thiết là lỗi Compose schema.

**docker compose** (có dấu cách) là giao diện plugin hiện đại. Lệnh **docker-compose** (dấu gạch nối) có thể là legacy Python v1 hoặc một wrapper khác tùy host; không coi hai lệnh cùng phiên bản chỉ vì cùng chữ Compose. Tránh dùng lẫn chúng trong README và pipeline.

Trên Docker Desktop, Engine thường nằm trong Linux VM; Compose plugin có thể được cập nhật cùng Desktop. Trên Linux server, Engine và plugin có thể được cài từ packages riêng. Vì thế version trên laptop mới cập nhật **không mặc nhiên bằng** version ở CI hoặc production host.

### 4. Compose Specification không phải số version: "3.8"

Một mẫu cũ thường thấy:

~~~yaml
version: "3.8"
services:
  api:
    image: example/api:dev
~~~

**version** từng được dùng để phân biệt các format lịch sử, nhưng với Compose v2 theo Compose Specification hiện đại, top-level **version** là thuộc tính mang tính tương thích ngược/đã lỗi thời và có thể phát cảnh báo; nó **không ép CLI parser chạy “chế độ Compose 3.8” hay tự cài một Compose version tương ứng**.

Cấu hình mới nên theo Compose Specification:

~~~yaml
services:
  api:
    image: example/api:dev
~~~

**Tuy nhiên, bỏ dòng version không làm một CLI v2 quá cũ hiểu feature mới.** Một service key hoặc options mới có thể không được plugin cũ hỗ trợ, hoặc được plugin chấp nhận nhưng Engine/runtime không thực thi đúng theo kỳ vọng. Cần hai mức kiểm tra:

1. **Model compatibility**: CLI đã parse và chuẩn hóa được cấu hình?
2. **Runtime compatibility**: Docker Engine/image/host thực sự có chạy được stack với hành vi được yêu cầu?

**Không coi câu “file có version 3.8” là pin toolchain.** Ghi pin/test matrix và kiểm thử tự động ở cấp tool khác.

### 5. Hợp đồng phiên bản mà nhóm nên công bố

Tạo một trang hướng dẫn nhóm (nằm trong repo theo quy trình quản lý của tổ chức) với các mục sau:

| Thành phần | Quy tắc nên có | Ví dụ giá trị minh họa |
|---|---|---|
| **Compose CLI tối thiểu** | Phiên bản thấp nhất đã chạy được config + integration test của nhóm | **v2.x** với bản tối thiểu do CI xác minh |
| **Compose CLI chuẩn cho CI** | Bản cụ thể có thể tái tạo hoặc runner image đã được kiểm soát | Ghi output **docker compose version** |
| **Docker Engine hỗ trợ** | Những phiên bản thực sự đã thử với Compose file | Ghi output **docker version** |
| **OS/arch** | Linux/Windows/macOS và loại Linux containers được hỗ trợ | Linux amd64; Desktop amd64/arm64 |
| **Build tool** | Buildx/buildkit, image platform và registry | Ghi buildx version + manifest |
| **Syntax contract** | Các Compose features nhóm được phép dùng | healthcheck, depends_on, long bind syntax |
| **Upgrade policy** | Ai nâng và kiểm thử, cách rollback | Cập nhật theo PR, CI test trước rollout |
| **Fallback** | Hướng xử lý khi máy không tương thích | Nâng plugin đúng nguồn/pin môi trường dev |

**Không bịa một số phiên bản “latest” làm chuẩn.** Dùng phiên bản đã được CI và các máy mục tiêu kiểm thử, ghi ngày kiểm chứng và lịch cập nhật. Ví dụ “v2.x” trong bảng là **nhóm phiên bản**, chưa phải hợp đồng cụ thể: trong dự án thật phải điền **phiên bản tối thiểu và phiên bản CI chính xác** dựa trên kết quả test.

**Ghim phiên bản ứng dụng Docker Engine khác với ghim Compose plugin.** Đừng tự cập nhật Engine trên production ngay khi một laptop nâng Docker Desktop. Thay đổi runtime cần kiểm tra networking, storage, security và backup theo chính sách hạ tầng.

### 6. Cập nhật plugin khi một thành viên bị lỗi unsupported field

Khi **docker compose config** trên máy A báo lỗi về trường cấu hình mà CI chấp nhận:

1. Đối chiếu **docker compose version** của máy A và CI.
2. Xác minh cùng cú pháp **docker compose** chứ không vô tình dùng **docker-compose** legacy.
3. Kiểm tra A dùng đúng repo revision, đúng **-f** và env inputs.
4. Xác định key/feature đó có nằm trong Compose Specification được toolchain mục tiêu hỗ trợ không.
5. Nếu CLI quá cũ, nâng qua **nguồn cài đặt chính thức hoặc package manager được tổ chức duyệt**, đúng OS/arch, không tải binary tùy tiện.
6. Nếu feature không chạy trên runtime/host đích, cần lựa chọn khác hoặc thay đổi support matrix.
7. Chạy lại **config** và smoke test, không chỉ ngừng ở việc CLI hết báo lỗi.

**Không sửa bằng cách chèn lại version: "3.8"**: dòng đó không hạ cấp một plugin mới về parser cũ, cũng không biến plugin cũ thành mới.

**Không đòi mọi máy nâng cùng ngày vào một phiên bản chưa qua test** nếu điều đó gây gián đoạn dự án hoặc production. Đường nâng cấp cần có tương thích ngược, release notes, test coverage và phương án rollback tool.

### 7. Một Compose model gồm những đầu vào nào?

Giả sử nhóm chạy:

~~~bash
docker compose \
  --env-file env/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
~~~

Cấu hình hiệu lực phụ thuộc vào:

- Nội dung **compose.yaml** ở commit đang checkout.
- Nội dung **compose.dev.yaml** và **thứ tự file -f**.
- Giá trị nội suy lấy từ **shell environment**, **--env-file** hoặc nguồn mặc định theo quy tắc của Compose.
- Project directory, đường dẫn tương đối và file sources được resolve.
- Những services/profiles/targets do lệnh hoặc CLI flags chọn.
- Phiên bản Compose plugin xử lý các syntax/options đó.

**Cùng nội dung compose.yaml nhưng khác --env-file hoặc khác override có thể tạo ra stack hoàn toàn khác.** Vì vậy phải chuẩn hóa **lệnh config/up đầy đủ**, không chỉ ghi “chạy docker compose up”.

### 8. Khi không chỉ định -f, file nào được chọn?

Trong workflow mặc định, Compose tìm file chính theo tên được hỗ trợ như **compose.yaml**, và có thể nạp file override mặc định **compose.override.yaml** nếu tồn tại. Một số tên legacy **docker-compose.yml**/**docker-compose.override.yml** cũng có cơ chế tương thích.

Điều cần tránh:

- Thành viên A tạo **compose.override.yaml** riêng để publish ports rồi không commit, khiến A có cấu hình khác cả nhóm.
- Thành viên B chạy không có **-f** ở một working directory khác, Compose chọn project/file khác.
- CI dùng **-f compose.yaml** tường minh nên không nạp override mặc định; kết quả khác local.
- Một file **compose.dev.yaml** được tưởng là tự nạp, nhưng thực tế phải chỉ định bằng **-f**.

**Chính sách đơn giản cho dự án nhiều môi trường:** Chọn explicit file list:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

và lặp lại **đúng cùng thứ tự** ở **up**, **ps**, **logs**, **down**. Không dựa vào một tệp override không được quản lý hoặc đường dẫn project ngầm.

### 9. Thứ tự merge và phạm vi kết quả

Ví dụ base:

~~~yaml
services:
  api:
    image: team/api:dev
    environment:
      LOG_LEVEL: info
      APP_ENV: common
~~~

Dev override:

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: debug
    ports:
      - "127.0.0.1:18081:8000"
~~~

Với lệnh:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Model hiệu lực có **LOG_LEVEL=debug**, vẫn giữ **APP_ENV=common**, và có host port của dev. Khi ghép Compose files, **các mappings** thường được merge theo keys, **scalar values** có thể bị override; **lists** tùy thuộc ngữ nghĩa Compose (một số được nối hoặc xử lý theo uniqueness). Không suy rằng mọi trường list đều tự “thay thế toàn bộ”.

**Với ports, volumes và environment phải đọc model sau merge.** Một override có thể **bổ sung** published port ngoài ý muốn thay vì xóa port trong base; bảo mật và CI isolation có thể khác điều bạn nghĩ.

**Quy tắc của lab:** Base **không publish API port**; file dev mới thêm port. File CI chỉ thêm test runner. Nhờ vậy không phải dùng cơ chế xóa port giữa các môi trường.

### 10. Đường dẫn tương đối khi ghép nhiều Compose files

Với lệnh:

~~~bash
docker compose \
  -f compose.yaml \
  -f overrides/compose.dev.yaml \
  config
~~~

những đường dẫn tương đối trong tập file Compose thông thường được resolve theo **base/project directory gắn với file Compose đầu tiên**, không đơn giản mỗi path relative với chính file override. Vì thế:

~~~yaml
volumes:
  - ./config/message.txt:/app/config/message.txt:ro
~~~

cần được kiểm tra theo thư mục gốc đã chọn.

Các lỗi hay gặp:

- Người làm việc từ một thư mục khác dùng **-f** đường dẫn tuyệt đối nhưng **--env-file** tương đối theo vị trí khác.
- Di chuyển file override sang folder mới mà tưởng **./** tự theo folder của override.
- Docker Desktop Windows chuyển đổi đường dẫn host với quy tắc path của platform; path cuối cùng không tồn tại ở Docker daemon host.
- Bind mount một **file không tồn tại** bằng short syntax có thể tạo thư mục hoặc gây lỗi theo cú pháp/engine, làm ứng dụng nhìn thấy directory thay vì file mong đợi.

**Preflight bắt buộc:** Đọc **docker compose config** và xác minh **source paths thực**. Đối với mount file quan trọng, có thể dùng long syntax và **bind.create_host_path: false** khi phiên bản Compose hỗ trợ; điều đó làm lỗi path thiếu rõ ràng hơn thay vì tự tạo thư mục.

### 11. .env, --env-file và env_file không giống nhau

| Cơ chế | Vai trò | Ví dụ |
|---|---|---|
| **Shell environment** | Cấp giá trị nội suy khi CLI chạy; có thể ưu tiên hơn env file | **APP_TAG=dev** |
| **.env** mặc định | Cấp giá trị nội suy theo quy tắc project/CLI | **APP_ENV=development** |
| **--env-file env/dev.env** | Chọn tệp dùng cho nội suy của Compose CLI | Lệnh local dev |
| **services.api.env_file** | Cấp biến môi trường vào **container** khi tạo service | **DATABASE_HOST=db** |
| **services.api.environment** | Khai báo biến runtime container, có thể nội suy từ CLI | **APP_ENV: "\${APP_ENV}"** |
| **Compose secrets** | Cấp tài nguyên secret cho đúng service | File secret/secret provider |

**Một giá trị shell export có thể override giá trị bạn mong đợi từ --env-file.** Bởi vậy ngay cả khi repo đã commit **env/dev.env**, hai developers vẫn có thể render **APP_TAG/APP_ENV** khác nhau nếu terminal có biến trùng tên.

**.env không phải secret vault.** Không commit DB password, registry token hoặc cloud credential vào env files công khai. **docker compose config** thường hiển thị giá trị đã nội suy; tránh đưa output đầy đủ vào logs công khai khi có thông tin nhạy cảm.

### 12. Shell khác nhau trên Linux, macOS và Windows

Dùng lệnh Compose explicit **--env-file** là cách giảm phụ thuộc vào syntax đặt biến ở từng shell.

| Mục tiêu | Bash/Zsh | PowerShell |
|---|---|---|
| Xem Compose version | **docker compose version** | Giống nhau |
| Đặt biến tạm | **export APP_TAG=dev** | **$env:APP_TAG = "dev"** |
| Xóa biến khỏi shell | **unset APP_TAG** | **Remove-Item Env:APP_TAG** |
| Gọi HTTP local | **curl -fsS URL** | **Invoke-RestMethod -Uri URL** |
| Gán project name | **-p team-dev** | Giống nhau |
| Chọn env file | **--env-file env/dev.env** | Giống nhau |

**PowerShell có thể dùng alias curl cho Invoke-WebRequest** trên một số hệ thống, nên những ví dụ dựa trên flags **curl -fsS** không nhất thiết chạy y hệt. Bài lab cung cấp lệnh **Invoke-RestMethod** khi kiểm thử trên PowerShell.

Trên Windows CMD, syntax gán biến khác nữa (**set APP_TAG=dev**). Trong team docs, nên ghi chính xác shell được hỗ trợ hoặc tránh yêu cầu người dùng export nhiều biến bằng cách dùng **--env-file**.

### 13. Khác biệt filesystem và quyền file

| Chủ đề | Linux Engine native | Docker Desktop macOS/Windows | Hệ quả cho Compose |
|---|---|---|---|
| **Bind mount** | File host chia sẻ trực tiếp theo path Engine thấy | Thường qua lớp VM/file sharing | Performance, permissions và path translation có thể khác |
| **Case sensitivity** | Thường phân biệt chữ hoa/thường | Host filesystem có thể không phân biệt mặc định | **Message.txt** khác **message.txt** trong Linux container |
| **UID/GID** | Liên hệ với user namespace và host permissions | Qua lớp virtualized file sharing | Non-root container có thể bị Permission denied khác nhau |
| **Line ending** | LF phổ biến | Git checkout có thể tạo CRLF | Shell scripts với shebang Linux có thể lỗi nếu CRLF |
| **Symlinks** | Theo host filesystem/daemon path | Qua cơ chế chia sẻ của Desktop/WSL | Có thể trỏ ngoài path dự định |
| **Performance** | Bind mount local thường nhanh | Bind mount lớn có thể chậm khi đi qua VM boundary | Dev hot reload và node_modules có thể cần điều chỉnh |
| **Named volume** | Được Docker quản lý trong daemon data-root | Thường nằm trong Linux VM Docker | Không tìm named volume như thư mục host thông thường |
| **host.docker.internal** | Không luôn có mặc định ở Linux native | Thường được Desktop cung cấp | Không dùng thay cho **service DNS** giữa containers |

**Ưu tiên service names** như **api**, **cache**, **db** thay vì hardcode container IP hoặc **host.docker.internal** cho giao tiếp container-to-container. Dùng named volumes cho dữ liệu DB và bind mount thư mục source/config có chủ đích.

**Không dùng chmod 777 hoặc privileged để “sửa cho chạy đa nền tảng”.** Xác định UID/GID, quyền nguồn mount và Docker Desktop/WSL file sharing rồi sửa đúng phạm vi.

### 14. Windows CRLF, Linux container và case-sensitive path

Ví dụ repository có:

~~~text
scripts/start.sh
config/message.txt
~~~

Nếu trên Windows Git checkout tạo **CRLF** cho một shell script có shebang:

~~~bash
#!/bin/sh
echo "start"
~~~

container Linux có thể báo lỗi kiểu **/bin/sh^M** hoặc **exec format/permission** tùy cách chạy, mặc dù script trông đúng trên editor.

Một gợi ý quản trị repository là **Git attributes** phù hợp:

~~~gitattributes
*.sh text eol=lf
*.yml text eol=lf
*.yaml text eol=lf
Dockerfile text eol=lf
~~~

Đây là **mẫu chính sách**, cần áp dụng qua PR và kiểm tra tương thích toolchain của repository; không tự thay đổi line endings toàn bộ repo khi chưa đánh giá.

Trên Linux container, **/app/config/message.txt** và **/app/config/Message.txt** là hai đường dẫn khác nhau. Nếu host Windows/macOS filesystem không phân biệt hoa/thường, một sai sót có thể không lộ cho đến CI Linux. CI validation/build trên Linux là phương pháp phát hiện hiệu quả, nhưng **không loại bỏ nhu cầu thử workload trên platform được hỗ trợ khác**.

### 15. Network và localhost không đồng nghĩa ở mọi vị trí

Một host publish:

~~~yaml
ports:
  - "127.0.0.1:18081:8000"
~~~

thì trên **chính Docker host**, HTTP client có thể gọi **127.0.0.1:18081**. Trong API container, **127.0.0.1:8000** là loopback của **container**, không phải host.

Giữa hai containers trên cùng Compose network, gọi **api:8000** hoặc **cache:6379** bằng Docker service DNS. Đừng hardcode địa chỉ IP container được cấp ở lần chạy trước.

Trên Docker Desktop, host listener có thể được chuyển qua VM; local host access thường được hỗ trợ nhưng phải kiểm tra firewall/port conflict. Remote Docker context khiến **host loopback là của daemon host**, không phải laptop chạy CLI; đừng suy một URL localhost luôn có cùng đích trên mọi môi trường.

### 16. Khung kiểm tra trước khi bắt đầu lab

~~~text
1. docker compose version
2. docker version / docker context show
3. Confirm project directory + Git revision
4. Confirm exact -f order and --env-file path
5. docker compose config --quiet
6. docker compose config --services / --images
7. Review full effective config (ports, paths, env, volumes)
8. Run build/up only with approved project and environment
9. Observe ps/logs/health and integration smoke
10. Cleanup correct project, no destructive volume removal on shared systems
~~~

**Không chỉ test “có thể parse một file”.** Một cùng repo có thể có nhiều tổ hợp Compose: default, dev, CI, staging, production hoặc profiles. Mỗi tổ hợp mà nhóm thực sự sử dụng phải được validate theo file set và env riêng.

Phần tiếp theo xây dựng một project có thể dùng lại cho local và CI để biến checklist thành phép kiểm chứng cụ thể.

### 17. Lab: cùng một Compose base cho local dev và CI

Ta sẽ tạo một project **team-compose-portability** gồm:

| Thành phần | Vai trò | Chạy ở môi trường nào |
|---|---|---|
| **cache** | Redis, có healthcheck, giữ dữ liệu trong named volume | Base: dev và CI |
| **api** | Python HTTP API, kiểm tra Redis và file cấu hình được bind mount | Base: dev và CI |
| **smoke** | One-shot test từ Docker network, trả exit code khi kiểm tra thất bại | Chỉ trong CI override |
| **compose.dev.yaml** | Publish API lên host loopback qua port cấu hình | Chỉ local dev |
| **compose.ci.yaml** | Thêm smoke test runner, không publish API host port | Chỉ CI |
| **env/dev.env, env/ci.env** | Metadata không bí mật dùng cho nội suy | Mỗi workflow một env file |
| **config/message.txt** | Một file dùng chung với case/path cố định | Cả dev và CI |

Lab không dùng Docker socket mount, không publish Redis ra host và không chứa secret thật. Các file Compose có thể được commit vào Git để tất cả các máy dùng cùng cấu hình.

Cấu trúc:

~~~text
team-compose-portability/
├── compose.yaml
├── compose.dev.yaml
├── compose.ci.yaml
├── .env.example
├── env/
│   ├── dev.env
│   └── ci.env
├── config/
│   └── message.txt
└── app/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
~~~

**Chạy các lệnh từ thư mục team-compose-portability.** Nếu máy dùng Docker context từ xa, các bind mount phải tồn tại ở **filesystem mà daemon thực sự có thể truy cập**, không phải đương nhiên từ máy chạy CLI. Lab phù hợp nhất với local Engine hoặc Docker Desktop đã bật filesystem sharing.

### 18. Kiểm tra điều kiện lab và repository checkout

Cần Docker Engine đang chạy, Compose plugin v2 hiện đại có hỗ trợ **long bind syntax** và **bind.create_host_path**, CPU/memory đủ cho Python + Redis và Internet lần đầu để pull images. Không có private registry hoặc database credential thật.

Trước khi tạo file:

~~~bash
docker --version
docker version
docker compose version
docker context show
docker info
~~~

**Nếu CLI cài được nhưng daemon chưa hoạt động**, sửa runtime/context/permission trước; không dùng **sudo chmod 666 /var/run/docker.sock** hoặc chạy container privileged để né lỗi.

Dự án thực nên commit **compose.yaml**, hai overrides, hai env files không chứa secret, config/message.txt, Dockerfile và app.py. **Không commit dữ liệu thực từ volumes, .env chứa secrets hoặc registry token**.

### 19. Tạo Python API kiểm tra DNS Redis và file dùng chung

Tạo **app/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


APP_ENV = os.environ.get("APP_ENV", "local")
CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))
MESSAGE_FILE = Path("/app/config/message.txt")


def cache_healthy():
    try:
        with socket.create_connection(
            (CACHE_HOST, CACHE_PORT), timeout=2
        ) as conn:
            conn.settimeout(2)
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            return conn.recv(64).startswith(b"+PONG\r\n")
    except OSError:
        return False


def read_message():
    try:
        return MESSAGE_FILE.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        message = read_message()
        redis_ok = cache_healthy()
        ready = message == "SHARED_CONFIG_OK" and redis_ok

        payload = {
            "status": "ok" if ready else "degraded",
            "environment": APP_ENV,
            "message": message,
            "redis_ok": redis_ok,
        }
        if self.path == "/health":
            payload = {"status": payload["status"]}

        data = json.dumps(payload).encode("utf-8")
        self.send_response(200 if ready else 503)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    print(
        f"API environment={APP_ENV} listening on 0.0.0.0:8000",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Ứng dụng kiểm tra **ba đầu vào có thể bị lệch giữa các máy**:

1. **APP_ENV** do Compose nội suy từ tệp env của workflow.
2. **CACHE_HOST=cache** được Docker DNS phân giải trên Compose network.
3. **/app/config/message.txt** được bind mount từ file có tên và chữ hoa/thường chính xác ở host.

Nếu file không tìm thấy, nội dung sai hoặc Redis không trả PONG, API **/health** trả HTTP 503. Nhờ đó CI không thể chỉ thấy container đang chạy rồi kết luận cấu hình đúng.

**APP_ENV không phải secret.** Demo không đưa token/password vào response. Với production, không nên tạo endpoint tiết lộ cấu hình nhạy cảm hoặc nội suy database credentials từ env file được commit.

### 20. Dockerfile Python: không cần dependency ngoài standard library

Tạo **app/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

RUN groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid 10001 \
       --create-home --shell /usr/sbin/nologin appuser

WORKDIR /app

RUN mkdir -p /app/config
COPY --chown=10001:10001 app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 10001:10001

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

**USER 10001:10001** giúp giảm quyền process API. Folder **/app/config** được tạo trước để file bind mount có đích tồn tại. **EXPOSE 8000** chỉ là metadata cổng container, không publish cổng host.

Tạo **app/.dockerignore**:

~~~text
.git/
.env
.env.*
secrets/
__pycache__/
*.pyc
.venv/
*.log
~~~

Build context nằm ở **./app**, nên .dockerignore này chỉ áp dụng cho file từ context đó. Nếu đổi build context thành root repository, phải kiểm tra lại ignore file để không đưa secrets/caches không mong muốn vào image layers.

Đối với release production có tính tái lập nghiêm ngặt, pin image digest, quản lý image rebuild và security scanning. Tag **python:3.12-slim** được dùng cho tính dễ thực hành, không bảo đảm bytes image luôn bất biến qua thời gian.

### 21. File cấu hình dùng chung: tên và encoding là dữ liệu đầu vào

Tạo **config/message.txt**, có đúng một dòng:

~~~text
SHARED_CONFIG_OK
~~~

**Tên file phải chính xác là message.txt**, không phải **Message.txt**. Trên host Windows/macOS filesystem mặc định, lỗi viết hoa có thể không lộ ngay; Linux container/CI dùng path case-sensitive và có thể báo file không tồn tại.

Lưu file dạng UTF-8, LF được khuyến nghị. Hàm **str.strip()** trong app loại newline ở cuối, nên file vẫn đọc đúng nếu chỉ khác CRLF/LF, nhưng không phải mọi config parser/script đều có khả năng như vậy. **Không sử dụng một file config thay tên tùy ý chỉ vì máy cá nhân vẫn tìm thấy**.

### 22. compose.yaml chung: service, DNS, health và bind mount

Tạo **compose.yaml**:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 4s
      timeout: 3s
      retries: 10
      start_period: 4s

  api:
    build:
      context: ./app
      dockerfile: Dockerfile
    image: "team-compose-api:${APP_TAG:-dev}"
    environment:
      APP_ENV: "${APP_ENV:-local}"
      CACHE_HOST: cache
      CACHE_PORT: "6379"
    volumes:
      - type: bind
        source: ./config/message.txt
        target: /app/config/message.txt
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      cache:
        condition: service_healthy
    expose:
      - "8000"
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 4s
      timeout: 3s
      retries: 10
      start_period: 5s

volumes:
  cache_data:
~~~

Cấu hình này **không có ports cho API hoặc Redis**. Hai service giao tiếp trong network mặc định của project bằng tên **cache**, không cần host IP. Nó phù hợp để ghép thêm một **local dev override** hoặc một **CI smoke runner**.

**Lưu ý khi so sánh nền tảng:**

| Chi tiết | Ý nghĩa |
|---|---|
| **source: ./config/message.txt** | Relative path phụ thuộc Compose base/project directory |
| **read_only: true** trên bind | Tránh API sửa file host thông qua mount |
| **bind.create_host_path: false** | Không tự tạo đường nguồn khi path thiếu, với plugin hỗ trợ |
| **user non-root** | Cần host file được phép đọc bởi process UID 10001 |
| **cache_data** | Named volume thuộc daemon; không phải thư mục trong repo |
| **depends_on service_healthy** | Chờ Redis healthy lúc API được tạo |
| **api.healthcheck** | Bắt được lỗi nội suy config, file mount hoặc kết nối Redis |
| **expose 8000** | Chỉ mô tả cổng nội bộ; không publish host port |
| **Không có top-level version** | Dùng Compose Specification, không ghim CLI theo số format cũ |

Dòng **bind.create_host_path: false** cũng là một ví dụ tốt để kiểm tra version contract: nếu plugin cũ không hỗ trợ trường này, **config** có thể báo lỗi. Hãy nâng plugin theo policy thay vì bỏ hẳn kiểm soát đường dẫn chỉ để một máy cũ chạy qua.

**Quan trọng:** Named volume Redis có thể tồn tại giữa các lần **down**. Với CI ephemeral có thể xóa test volume **chỉ khi project name riêng và dữ liệu là disposable**. Trên project dev/shared thật, không dùng **down --volumes** tùy tiện.

### 23. compose.dev.yaml: host port chỉ dành cho developer

Tạo **compose.dev.yaml**:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:${APP_HOST_PORT:-18081}:8000"
~~~

File này chỉ thêm host port cho API khi chạy local. Nếu không có override, **base không publish API**, nên CI không cần phải xóa hoặc sửa port của dev.

Dùng **127.0.0.1** để hạn chế truy cập từ host local; ứng dụng demo không có authentication/TLS. Trong Docker Desktop, port forwarding qua VM thường được hỗ trợ; nếu client chạy trên một máy khác với daemon, localhost ở client và daemon là hai địa chỉ khác nhau.

**Không chạy hai Compose projects cùng publish 127.0.0.1:18081 trên cùng host.** Project names khác nhau không chia tách host binding.

### 24. compose.ci.yaml: smoke runner không cần published host port

Tạo **compose.ci.yaml**:

~~~yaml
services:
  smoke:
    image: python:3.12-slim
    depends_on:
      api:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import json
        import urllib.request

        with urllib.request.urlopen(
            "http://api:8000/", timeout=5
        ) as response:
            payload = json.load(response)

        assert payload["status"] == "ok", payload
        assert payload["environment"] == "ci", payload
        assert payload["message"] == "SHARED_CONFIG_OK", payload
        assert payload["redis_ok"] is True, payload
        print("SMOKE_PASS", payload["environment"], flush=True)
~~~

CI smoke là container **one-shot**: nó gọi **http://api:8000/** qua network nội bộ, kiểm tra response rồi **exit 0** nếu tất cả assertions đúng. Khi lỗi, nó exit khác 0 để CI job có thể fail.

**Không cần publish host port ở CI.** Đây là một cách tốt để giảm port conflict giữa nhiều CI jobs và tránh mở backend test ra network host.

**Giới hạn kiểm thử:** One-shot smoke xác nhận một luồng cơ bản; nó không thay unit tests, security tests, DB migration tests hay load tests. Phần bài này dùng smoke để chứng minh model Compose và config files được chia sẻ đúng.

### 25. env files có version control, không chứa secrets

Tạo **env/dev.env**:

~~~dotenv
APP_TAG=dev
APP_ENV=development
APP_HOST_PORT=18081
~~~

Tạo **env/ci.env**:

~~~dotenv
APP_TAG=ci
APP_ENV=ci
~~~

Tạo **.env.example**:

~~~dotenv
# Không chứa secrets. Copy và thay các giá trị không nhạy cảm nếu cần.
APP_TAG=dev
APP_ENV=development
APP_HOST_PORT=18081
~~~

Chỉ commit các file **không chứa credentials**. Nếu repository dùng .gitignore cho **.env**, vẫn commit **.env.example**, **env/dev.env**, **env/ci.env** vì đây là metadata của lab và không chứa thông tin bí mật.

**Dùng --env-file rõ ràng** thay vì phụ thuộc .env cá nhân. Dù vậy, **shell environment vẫn có thể có độ ưu tiên cao hơn**; phải kiểm tra **config** nếu một người thấy tag/port/environment khác mọi người.

### 26. Preflight config local dev

Chạy từ thư mục project:

~~~bash
docker compose \
  -p team-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --quiet
~~~

**Kỳ vọng:** Không có output khi model hợp lệ; process exit code **0**. Nếu CLI báo unsupported attribute hoặc interpolation failure, xử lý trước khi up. **config --quiet không bảo đảm file bind source có thật hoặc daemon truy cập được path đó**; phải kiểm tra file trên Docker host và xác minh khi chạy stack.

Xem services và image references:

~~~bash
docker compose \
  -p team-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --services

docker compose \
  -p team-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --images
~~~

Kỳ vọng services là **api** và **cache** (thứ tự có thể khác); image API là **team-compose-api:dev** và Redis là **redis:7-alpine**.

Xem model hiệu lực:

~~~bash
docker compose \
  -p team-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
~~~

Đối chiếu các điểm:

~~~text
api.image          → team-compose-api:dev
api.environment    → APP_ENV=development, CACHE_HOST=cache
api.ports          → 127.0.0.1:18081/TCP → container:8000/TCP
api bind source    → đường dẫn tuyệt đối của config/message.txt
cache host ports   → không có
cache_data         → named volume theo project
smoke              → không có
~~~

Đây là **kỳ vọng logic**, không phải bản YAML output exact của mọi Compose version. CLI có thể chuẩn hóa field ports sang dạng **target/published/host_ip/protocol** và hiển thị build path tuyệt đối.

**Nếu APP_ENV thành ci hoặc port không phải 18081**, nghi ngờ biến shell export đang override env/dev.env, file set sai hoặc đang đọc một tệp .env khác. Không chạy up cho đến khi giải thích được sai khác.

### 27. Preflight config CI: chỉ thêm smoke, không thêm host port

Chạy một lệnh khác với env file **ci** và CI overlay:

~~~bash
docker compose \
  -p team-ci \
  --env-file env/ci.env \
  -f compose.yaml \
  -f compose.ci.yaml \
  config --quiet

docker compose \
  -p team-ci \
  --env-file env/ci.env \
  -f compose.yaml \
  -f compose.ci.yaml \
  config --services

docker compose \
  -p team-ci \
  --env-file env/ci.env \
  -f compose.yaml \
  -f compose.ci.yaml \
  config --images
~~~

Kỳ vọng:

~~~text
services: api, cache, smoke (thứ tự có thể khác)
api image: team-compose-api:ci
api APP_ENV: ci
api host published ports: không có
smoke: sử dụng python:3.12-slim
cache: redis:7-alpine
~~~

Xem model đầy đủ để chắc chắn:

~~~bash
docker compose \
  -p team-ci \
  --env-file env/ci.env \
  -f compose.yaml \
  -f compose.ci.yaml \
  config
~~~

**Chỉ việc config --quiet PASS không đủ.** Nếu CI vô tình ghép thêm **compose.dev.yaml**, model vẫn có thể hợp lệ nhưng sẽ publish cổng 18081 trên runner, làm thay đổi bề mặt mạng và tăng nguy cơ xung đột giữa jobs.

### 28. So sánh bản render giữa hai nền tảng một cách đúng đắn

Trên Compose v2 hỗ trợ tùy chọn JSON, có thể render:

~~~bash
docker compose \
  -p team-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config --format json
~~~

Sử dụng bản render để kiểm tra các **ý nghĩa cấu hình** như services, images, environment metadata, ports, volumes, dependencies và healthchecks.

**Đừng yêu cầu hash nguyên output config giống nhau tuyệt đối giữa Windows và Linux.** Compose có thể hiện **đường dẫn bind source tuyệt đối theo host**, tên project hoặc giá trị biến cụ thể khác nhau mà vẫn hợp lệ. Cần phân biệt:

- **Khác biệt mong đợi:** Windows drive/path so với POSIX path, project name hoặc env dev/CI có chủ đích.
- **Khác biệt không mong đợi:** Image tag khác release contract, service thiếu, host port công khai thêm, đường bind trỏ thư mục sai, secret path hoặc environment lệch.

Nếu muốn dùng machine-readable comparison trong CI, hãy chuẩn hóa chỉ những trường có ý nghĩa với policy, bỏ host-specific paths có chủ đích và không in secrets ra logs.

**Không chạy config --format json trên CLI không hỗ trợ rồi kết luận Compose YAML sai.** Trong trường hợp đó cần đối chiếu phiên bản plugin và nâng cấp/pin theo support policy; **config --quiet** và output YAML thường là baseline rộng hơn.

### 29. Khởi động local dev và kiểm chứng HTTP

Khi đã xác nhận model local:

~~~bash
docker compose \
  -p team-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  up -d --build

docker compose \
  -p team-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  ps -a

docker compose \
  -p team-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  logs --tail=60 api cache
~~~

Compose tạo named volume **cache_data**, network của project và khởi động Redis. Khi Redis healthy, API được tạo và healthcheck GET **/health** của API kiểm tra cả file mount và Redis PING.

Trên Linux/macOS shell có curl:

~~~bash
curl -i http://127.0.0.1:18081/health
curl -fsS http://127.0.0.1:18081/
~~~

Trên Windows PowerShell:

~~~powershell
Invoke-RestMethod -Uri http://127.0.0.1:18081/health
Invoke-RestMethod -Uri http://127.0.0.1:18081/
~~~

Ví dụ JSON của endpoint **/**:

~~~json
{
  "status": "ok",
  "environment": "development",
  "message": "SHARED_CONFIG_OK",
  "redis_ok": true
}
~~~

Những tiêu chí cần quan sát:

1. **HTTP 200** tại /health.
2. **environment=development** chứng minh dùng đúng env/dev.env sau nội suy.
3. **message=SHARED_CONFIG_OK** chứng minh file config host được bind đúng và process non-root đọc được.
4. **redis_ok=true** chứng minh Docker DNS/cache connectivity.
5. **ps -a** cho thấy api/cache có health status phù hợp.

**Nếu cổng host đã bị service khác chiếm**, không sửa bằng cách publish bừa ra 0.0.0.0. Kiểm tra host listening ports rồi chọn một port khác có chủ đích qua env/dev.env và đọc lại config. Với nhiều developers dùng cùng một Docker host, các project names khác nhau **không cô lập host ports**.

### 30. Chạy CI smoke với Compose model hiệu lực khác dev

Trước khi chạy, phải chắc **team-ci** không đang là tên của một project khác có dữ liệu cần giữ. Để minh họa, chạy CI stack trên máy lab bằng project name **team-ci**:

~~~bash
docker compose \
  -p team-ci --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  up --build --exit-code-from smoke
~~~

**--exit-code-from smoke** làm Compose trả mã thoát của service **smoke**; trong quy trình này Compose sẽ dừng các containers liên quan khi smoke kết thúc. Vì **smoke** là one-shot, việc API/cache dừng sau khi test hoàn tất **không tự nghĩa là thất bại**. Điều cần kiểm tra là process exit code và output:

~~~text
SMOKE_PASS ci
~~~

Khi smoke test lỗi, nó có thể exit khác 0 do AssertionError hoặc không gọi được API. Pipeline phải đánh dấu thất bại, không bỏ qua lỗi bằng **|| true** ở lệnh up.

Xem kết quả sau test (các containers có thể đã stopped):

~~~bash
docker compose \
  -p team-ci --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  ps -a

docker compose \
  -p team-ci --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  logs --tail=80
~~~

**Kỳ vọng:** **smoke** exit 0 nếu APP_ENV=ci, file message đúng và Redis trả PONG. **api** và **cache** không có host port; smoke không gửi request tới localhost:18081; logs không chứa secrets.

Dọn project CI chạy thử trên máy cá nhân:

~~~bash
docker compose \
  -p team-ci --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  down
~~~

Lệnh này **giữ named volume test**. Nếu bạn chạy lại cùng project name, Redis AOF có thể vẫn tồn tại; smoke của lab không phụ thuộc vào dữ liệu Redis đã lưu. Một CI pipeline thật nên dùng **project name duy nhất mỗi run** để tránh các job chia sẻ containers/volumes.

### 31. Dọn project dev đúng cách

Khi kết thúc môi trường dev:

~~~bash
docker compose \
  -p team-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  down
~~~

**down** mặc định không xóa named volume **cache_data**; Redis data của project có thể còn. Đây là chủ ý để không hình thành thói quen xóa dữ liệu khi chỉ muốn dừng container.

Không sử dụng lệnh sau để dọn môi trường có dữ liệu:

~~~bash
# CẢNH BÁO: chỉ phân tích, không dùng trên project có dữ liệu.
docker compose down --volumes
~~~

**Chỉ dùng --volumes với môi trường test disposable đã được cô lập và được phép xóa dữ liệu**, không áp dụng cho dev/shared/prod khi chưa có backup và approval.

### 32. GitHub Actions minh họa: kiểm tra model của cả dev và CI

Một workflow mẫu có thể được lưu trong repository nếu nhóm sử dụng GitHub Actions. Bài chỉ cung cấp nội dung mẫu, **không ghi file pipeline nào ngoài Markdown được giao**.

~~~yaml
name: compose-shared-config-check

on:
  pull_request:
  push:

jobs:
  validate-compose:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Show and verify tool versions
        run: |
          docker --version
          docker version
          docker compose version
          docker context show

      - name: Validate dev model
        run: |
          docker compose \
            -p team-ci-validate-dev \
            --env-file env/dev.env \
            -f compose.yaml -f compose.dev.yaml \
            config --quiet

      - name: Validate CI model
        run: |
          docker compose \
            -p team-ci-validate \
            --env-file env/ci.env \
            -f compose.yaml -f compose.ci.yaml \
            config --quiet

      - name: Check intended service sets
        run: |
          docker compose \
            -p team-ci-validate \
            --env-file env/ci.env \
            -f compose.yaml -f compose.ci.yaml \
            config --services

      - name: Integration smoke, isolated project
        shell: bash
        run: |
          set -euo pipefail

          project="team-ci-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"

          cleanup() {
            exit_status=$?
            docker compose -p "$project" \
              --env-file env/ci.env \
              -f compose.yaml -f compose.ci.yaml \
              logs --tail=100 || true
            docker compose -p "$project" \
              --env-file env/ci.env \
              -f compose.yaml -f compose.ci.yaml \
              down --volumes --remove-orphans || true
            exit "$exit_status"
          }
          trap cleanup EXIT

          docker compose -p "$project" \
            --env-file env/ci.env \
            -f compose.yaml -f compose.ci.yaml \
            up --build --exit-code-from smoke
~~~

**Giới hạn của workflow minh họa:**

- **ubuntu-latest** có thể thay đổi tool versions theo thời gian. Trong pipeline production cần **runner image/toolchain được kiểm soát**, hoặc bước cài plugin version đã duyệt/pin; chỉ in version ra logs chưa phải pin.
- **actions/checkout@v4** là ví dụ dependency, không khẳng định bản mới nhất hoặc bất biến. Chính sách nội bộ có thể yêu cầu pin action theo commit SHA.
- Với pull request từ bên ngoài, phải kiểm tra quyền GitHub token, secret exposure và runner isolation; không chạy code PR không tin cậy trên shared self-hosted Docker daemon chứa dữ liệu production.
- **down --volumes** ở workflow chỉ thích hợp do project name riêng cho run và volume CI hoàn toàn **disposable**. Không dùng đoạn cleanup này cho DB production.
- **trap cleanup EXIT** lưu exit code của lệnh up, cố thu logs, dọn project rồi trả lại exit code ban đầu. Lỗi smoke vẫn làm job fail.
- Không in **docker compose config** đầy đủ lên CI logs nếu có nội suy secrets. Ví dụ dùng **config --quiet** để giảm rò rỉ thông tin.

**Bước bổ sung khi triển khai thật:** Pin/kiểm soát phiên bản Compose CLI của runner, xác minh plugin trước khi test, và phát hiện drift. Workflow minh họa các phép kiểm thử Compose chứ không cung cấp bản cài plugin/runner cố định.

### 33. Quy trình pin và kiểm chứng Compose CLI cho nhóm

Có hai mô hình hỗ trợ hợp lý:

**Mô hình A — Pin toolchain CI, định nghĩa dải versions hỗ trợ trên máy dev.**

- CI dùng runner image/toolchain hoặc cách cài plugin phiên bản cụ thể từ nguồn đã duyệt.
- Developer dùng Compose v2 nằm trong dải đã được kiểm thử.
- Mọi thay đổi file Compose chạy trên **version thấp nhất** và **CI version**.
- Upgrade được thực hiện qua PR, có changelog, config diff, smoke và đường rollback tool.

**Mô hình B — Cung cấp toolchain dev chuẩn do tổ chức quản lý.**

- VM/devcontainer/managed workstation hoặc package provisioning cố định plugin trong phạm vi dự án.
- Vẫn kiểm tra Docker Engine, volume/port và filesystem sharing trên các nền tảng được hỗ trợ.
- Không coi việc pin plugin là cách tự pin Engine, base images hay kiến trúc CPU.

Trên shell POSIX, sau khi nhóm đã điền **phiên bản chính xác có thật**, có thể kiểm tra:

~~~bash
expected="2.X.Y"
actual="$(docker compose version --short)"
actual="${actual#v}"
if [ "$actual" != "$expected" ]; then
  echo "Compose mismatch: expected=$expected actual=$actual" >&2
  exit 1
fi
~~~

**2.X.Y là placeholder, không phải version đã được xác minh hoặc lệnh có thể dùng nguyên dạng.** Thay bằng version đã được test trong nhóm. Khi policy chấp nhận một dải version, cần dùng semver comparison thực sự hoặc feature/test matrix, không chỉ phép so sánh bằng chuỗi.

**Không tải binary không rõ nguồn, bỏ checksum/signature hoặc nâng cấp Docker Engine production chỉ vì một file mới không parse được.** Version governance cần owner, changelog, test matrix, lịch nâng và rollback.

### 34. Các phép kiểm tra config nên đặt trong PR

| Phép kiểm tra | Mục đích | Kết quả mong muốn |
|---|---|---|
| **docker compose version** | Ghi nhận parser version | Nằm trong support contract |
| **docker compose config --quiet** | Validate parse/merge/interpolation | Exit code 0 |
| **docker compose config --services** | Xem service set hiệu lực | Không thừa/thiếu services |
| **docker compose config --images** | Xem artifact names | Đúng image/release tags |
| **docker compose config --profiles** | Xem profiles nếu dùng | Không bật nhầm admin/debug |
| **docker compose config** | Đọc effective model | Ports, paths, env, volumes, deps đúng |
| **docker compose config --format json** | Machine-readable trên CLI hỗ trợ | So sánh fields theo policy |
| **Compose up + one-shot smoke** | Test runtime/network/health thật | Exit 0 và JSON dự kiến |
| **Compose down đúng project** | Cleanup không ảnh hưởng môi trường khác | Project tách biệt, dữ liệu an toàn |

**Đối với production:** Cần kiểm tra thêm image registry/digest, secrets, host mounts, Docker socket, TLS/firewall, backup/migration và reviewer quyền hạ tầng. **config --quiet PASS không phải security approval**: một cấu hình hợp lệ vẫn có thể publish database ra public network hoặc mount full Docker socket.

### 35. Chính sách review khi có thay đổi Compose

Một pull request đụng tới Compose cần đánh dấu các thay đổi quan trọng:

| Thay đổi | Rủi ro | Cần kiểm tra |
|---|---|---|
| Thêm **ports** vào cache/database | Expose service nội bộ | Host bind IP, firewall, lý do publish |
| Thêm mount **/** hoặc Docker socket | Quyền vượt ranh giới container | Security review và alternative |
| Thêm **privileged**, **cap_add**, host networking | Mở rộng quyền và bề mặt tấn công | Owner, policy, least privilege |
| Đổi **APP_TAG** thành **latest** | Không biết release chính xác | Pin digest/tag theo policy |
| Bỏ healthcheck hoặc đổi depends_on | Readiness/startup behavior thay đổi | Integration smoke và failure tests |
| Đổi **volumes** hoặc DB mount | Chuyển sang volume khác, rủi ro dữ liệu | Backup, migration, rollback |
| Thêm **env_file** có credential | Lộ secret qua Git/logs | Secret provider và scope |
| Đổi build context thành **.** | Gửi nhiều file không cần thiết vào build | .dockerignore, kiểm tra secrets |
| Thêm Compose key mới | Máy có plugin cũ không hỗ trợ | Thử trên version thấp nhất |
| Ép image **platform** | Có thể dùng emulation không mong muốn | amd64/arm64 runtime tests |
| Thay thứ tự **-f** | Port/env/volume merge thay đổi | Render effective model |
| Đổi **project name** | Networks/volumes tên khác, host ports vẫn chia sẻ | Kiểm kê tài nguyên tồn tại |

Một **config diff** đáng tin phải được sinh từ **cùng file set, env source, project policy và phiên bản plugin đã chuẩn hóa**. Không chỉ diff text base YAML; bỏ qua host-specific resolved path differences có chủ đích, nhưng không bỏ qua thay đổi host port, volume source hoặc image tag.

### 36. Quy trình nâng Compose plugin theo PR

~~~mermaid
flowchart TD
    A["Đề xuất plugin version mới"] --> B["Đọc release notes và khả năng Engine tương thích"]
    B --> C["Thử trên CI/toolchain test"]
    C --> D["Render config mọi file set"]
    D --> E{"Model hiệu lực thay đổi ngoài ý muốn?"}
    E -->|"Có"| F["Điều chỉnh file/test hoặc hoãn nâng cấp"]
    E -->|"Không"| G["Chạy smoke trên các platform được hỗ trợ"]
    F --> D
    G --> H{"Runtime, paths, ports, permissions đều đạt?"}
    H -->|"Không"| F
    H -->|"Có"| I["Cập nhật support matrix và README"]
    I --> J["Rollout có kiểm soát và chuẩn bị downgrade tool"]
~~~

Câu hỏi cần trả lời:

1. Plugin mới có thay đổi cách merge/mặc định paths, profiles hoặc environment không?
2. Tính năng file mới còn được CLI thấp nhất được hỗ trợ parse đúng không?
3. Docker Engine và API server version trên production có tương thích không?
4. Một Docker Desktop update có ảnh hưởng VM networking, bind permissions hoặc file sharing không?
5. Container/image architecture amd64/arm64 có được kiểm thử không?
6. CI runner tự update version thì hệ thống có phát hiện và báo thất bại sớm không?
7. Có thể quay lại plugin version trước và giữ nguyên volumes/container state khi cần không?

**Không nâng Docker Engine/Compose trên production chỉ để một test cấu hình dev qua được** khi chưa có lịch, backup và đánh giá tương thích. Tooling upgrade và application release nên có phân định trách nhiệm.

### 37. Nếu developer không thể nâng plugin ngay

Một dự án có thể tạm hỗ trợ nhiều Compose v2 versions nếu:

- File chung không sử dụng tính năng ngoài khả năng của version thấp nhất đã duyệt.
- CI validate bằng cả minimum-supported CLI và CI deployment CLI.
- Các biến/override/paths được thử trên OS/CPU nằm trong support matrix.
- Có hướng dẫn upgrade bằng nguồn cài chính thức và đường hỗ trợ nếu gặp lỗi.
- Thay đổi có thể khiến một platform lỗi phải có kế hoạch thay thế hoặc nâng minimum version có chủ đích.

**Không tự downgrade cú pháp bảo mật** chỉ để CLI cũ chấp nhận. Ví dụ, nếu plugin cũ không nhận **bind.create_host_path: false**, không đơn giản bỏ nó rồi để short bind mount tự tạo path trong môi trường deployment quan trọng. Tốt hơn là đưa minimum version có hỗ trợ vào contract hoặc chọn một cơ chế kiểm tra host path tương đương đã được review.

**Nâng plugin không sửa tất cả sự khác biệt.** Nếu lỗi đến từ Windows path case, filesystem sharing, Docker context hay token registry, cách xử lý thuộc lớp khác chứ không phải parser.

### 38. Những cách vô tình chọn nhầm file và project

Ngoài **-f**, Compose còn nhận settings qua môi trường như **COMPOSE_FILE**, **COMPOSE_PROJECT_NAME** và **COMPOSE_PROFILES**. Nếu script nhóm không chỉ định tường minh file/project, shell environment có thể thay đổi model hoặc container target.

Đặc biệt, **COMPOSE_FILE** có thể chứa danh sách file với dấu phân tách khác nhau theo platform (thường là dấu hai chấm ở POSIX và dấu chấm phẩy ở Windows; có thể bị cấu hình lại). Vì vậy việc copy nguyên chuỗi COMPOSE_FILE từ terminal Linux sang PowerShell có thể sai.

Để giảm sai khác, dùng một lệnh đầy đủ:

~~~bash
docker compose \
  -p team-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --quiet
~~~

và áp dụng **chính các flags đó** khi up/ps/logs/down.

**Khi thiếu -f nhưng lệnh chọn file lạ**, kiểm tra biến **COMPOSE_FILE**, working directory và các file override default. **Khi tên project bất ngờ khác**, kiểm tra **-p**, top-level **name**, biến **COMPOSE_PROJECT_NAME**, thư mục project và thứ tự ưu tiên CLI.

**Profiles chỉ quyết định service selection, không phải security authorization.** Nếu dùng profile cho debug/admin, vẫn phải đánh giá quyền của service đó và file set được dùng ở CI.

### 39. Khi config khác dù cùng commit: kiểm tra shell environment

Sự khác nhau có thể đến từ **shell variables** còn tồn tại từ dự án khác. Trên shell POSIX có thể kiểm tra **những biến không bí mật** mà lab sử dụng:

~~~bash
printf 'APP_TAG=%s\n' "${APP_TAG-UNSET}"
printf 'APP_ENV=%s\n' "${APP_ENV-UNSET}"
printf 'APP_HOST_PORT=%s\n' "${APP_HOST_PORT-UNSET}"

docker compose \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config --images
~~~

Nếu thấy biến bị export ngoài ý muốn, có thể xóa trong terminal dùng cho bài lab:

~~~bash
unset APP_TAG APP_ENV APP_HOST_PORT
~~~

Sau đó chạy lại lệnh **config** để kiểm tra image/environment/port dự kiến. Trên PowerShell:

~~~powershell
Get-ChildItem Env:APP_TAG,Env:APP_ENV,Env:APP_HOST_PORT -ErrorAction SilentlyContinue

docker compose --env-file env/dev.env -f compose.yaml -f compose.dev.yaml config --images
~~~

Để xóa một biến không nhạy cảm trong session PowerShell, ví dụ:

~~~powershell
Remove-Item Env:APP_TAG -ErrorAction SilentlyContinue
~~~

**PowerShell dùng cú pháp nối dòng riêng, không dùng backslash cuối dòng như Bash.** Đối với các lệnh dùng chung trong nhóm, một lệnh trên một dòng là lựa chọn dễ copy giữa shells.

**Không in secrets để debug Compose**. Chỉ kiểm tra biến metadata đã được phép hiển thị; registry token, DB passwords và cloud keys cần ở secret manager và có cơ chế audit riêng.

### 40. Troubleshooting: tìm đúng lớp gây khác biệt

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra và xử lý |
|---|---|---|
| **docker compose** không nhận diện | Thiếu plugin v2 hoặc PATH/cài đặt khác | docker compose version, nguồn cài |
| **docker-compose** có nhưng plugin v2 không có | Binary legacy/wrapper | Chuẩn hóa CLI dùng dấu cách |
| Warning **version is obsolete** | Có top-level version cũ | Loại bỏ version, quản lý CLI version riêng |
| Unsupported **bind.create_host_path** | Plugin v2 quá cũ hoặc syntax không phù hợp | Xem plugin version, nâng theo contract |
| **Cannot connect to Docker daemon** | Daemon chưa chạy hoặc context sai | docker version/info, system service/context |
| Docker socket **permission denied** | Identity không được cấp quyền Engine | Security review, không chmod 666 |
| **config --quiet** PASS nhưng app lỗi bind | Host path/permissions/file sharing sai | Config source path, file existence và UID |
| Windows có file nhưng Linux CI không | Case sensitivity, tên file khác chữ hoa | Sửa tên file và Git index đúng |
| Script Linux lỗi **/bin/sh^M** | Git checkout CRLF | .gitattributes LF cho shell scripts |
| APP_ENV khác env/dev.env | Shell environment override | Kiểm tra config và biến shell |
| APP_TAG khác | .env/--env-file/shell nguồn khác | config --images |
| compose.dev.yaml không được áp dụng | Thiếu -f dev | Dùng explicit file set |
| CI publish API port ngoài ý muốn | CI ghép nhầm dev override | Kiểm tra ports của effective model |
| **api:8000** không gọi được | API bind localhost, network khác hoặc unhealthy | Bind 0.0.0.0 trong container; logs/DNS |
| Host không gọi được **api** DNS | Service DNS chỉ thuộc Compose network | Từ host dùng published port/gateway |
| **port is already allocated** | Process khác giữ host port | Kiểm tra host listeners và project khác |
| Bind mount rất chậm | Docker Desktop VM filesystem sharing | Giảm mount scope, chọn filesystem phù hợp |
| Image không có manifest | Daemon CPU/OS không được image hỗ trợ | Registry manifest/platform |
| Private registry pull fail | Auth/TLS/rate limit/network | Token scope, CA, registry logs |
| Named volume có dữ liệu cũ | Docker daemon/project name tái sử dụng | Test seed/cleanup có chủ đích |
| **--env-file** thiếu file | Working directory không đúng | Chạy từ repo root hoặc path rõ |
| CI smoke exit khác 0 | Redis/file/DNS/env không đúng | Logs api/cache/smoke và effective config |
| CI runner tự update plugin | Runner mutable | Pin và kiểm tra version theo policy |
| Local pass nhưng staging fail | Engine/secret/volume/TLS/firewall khác | Staging smoke theo target architecture |

Quy trình ít rủi ro:

1. So **docker compose version**, **docker context show**, OS/arch, Engine version.
2. So Git commit, file set **-f**, env file và shell variables không bí mật.
3. Render **config --quiet**, **--services**, **--images**, rồi xem model hiệu lực.
4. Kiểm tra host paths, bind permissions, ports, networks và image platform.
5. Chạy **up** có kiểm soát, xem **ps -a**, **logs**, health và smoke.
6. Chỉ sửa **đúng lớp** lỗi; không bắt đầu bằng sudo, chmod 777, prune hoặc down -v.

### 41. Sơ đồ tìm lỗi “chạy máy tôi được”

~~~mermaid
flowchart TD
    A["Máy A chạy, máy B lỗi"] --> B{"config --quiet PASS?"}
    B -->|"Không"| C["So plugin version, -f, env, syntax"]
    B -->|"Có"| D{"Effective model đúng?"}
    D -->|"Không"| E["So image, ports, paths, profiles, env"]
    D -->|"Có"| F{"Engine/context đúng?"}
    F -->|"Không"| G["Daemon, quyền, Docker context"]
    F -->|"Có"| H{"Pull/build/up thành công?"}
    H -->|"Không"| I["Image platform, registry, disk, ports, mounts"]
    H -->|"Có"| J["Health/logs/DNS/smoke và volumes"]
    C --> K["Sửa đúng nguyên nhân rồi kiểm tra lại"]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

**Một config --quiet thành công không có nghĩa host có disk, credentials hoặc runtime permissions phù hợp.** Ngược lại, app unhealthy không nhất thiết do phiên bản Compose; xem dependency errors và môi trường.

### 42. Tình huống thực tế: môi trường phát triển, CI và production

| Yếu tố | Local dev | Integration CI | Production single host |
|---|---|---|---|
| Compose plugin | Trong dải hỗ trợ | Pin/kiểm soát version đã test | Version theo change management |
| Engine | Docker Desktop hoặc Linux dev | Runner Engine/daemon cô lập | Engine được quản trị và giám sát |
| Compose files | Base + dev override | Base + CI override | Base + production override đã duyệt |
| Environment | env/dev.env không chứa secret | env/ci.env + CI secret store | Release metadata + secret manager |
| Ports | Có thể publish API loopback | Thường không cần publish backend | Chỉ ingress đã được thiết kế/TLS |
| Bind mount | Source/config phục vụ dev | Test fixture đã commit | Hạn chế bind mounts; không mở host paths không cần |
| Named volumes | Có thể giữ state giữa lần dev | Disposable, tách theo CI run | Dữ liệu cần backup/restore |
| Image | Build nhanh/local tag | Build/test image thực | Pull digest release đã duyệt |
| Verification | config + HTTP smoke | config + one-shot test exit code | config + readiness + metrics + rollback plan |
| Cleanup | down giữ data | down --volumes khi disposable và cô lập | Không tự xóa volumes |

**Không đưa file override dev lên production chỉ vì nó tiện dùng.** Dev thường publish local ports, mount source và có log level khác; CI lại cần project name duy nhất và deterministic test fixtures. Mỗi môi trường cần một effective model được review riêng.

### 43. Bài tập thực hành

**Bài 1 — Compose và Engine.** Trên một máy, docker --version chạy được nhưng docker compose version lỗi; trên máy khác docker compose version chạy nhưng docker info lỗi. Chẩn đoán hai lớp khác nhau.

**Bài 2 — version: "3.8".** Vì sao thêm dòng version này không thể đảm bảo mọi developer dùng cùng phiên bản Compose v2? Nêu cách quản lý phiên bản đúng.

**Bài 3 — File selection.** Developer chạy docker compose up không có -f, CI chạy -f compose.yaml. Trên máy developer tồn tại compose.override.yaml riêng. Giải thích sự khác biệt có thể xảy ra.

**Bài 4 — Merge order.** Base đặt LOG_LEVEL=info, dev override đặt LOG_LEVEL=debug. Sau -f base -f dev, giá trị nào có hiệu lực? Làm sao xác minh?

**Bài 5 — Ports.** Base đã có ports 8080:8000, override cố “đổi” sang 18081:8000. Vì sao có thể xuất hiện nhiều mapping thay vì chỉ một mapping mới? Thiết kế base phù hợp hơn là gì?

**Bài 6 — .env và --env-file.** env/dev.env ghi APP_TAG=dev, nhưng shell đã export APP_TAG=ci. Giá trị nào được dùng? Lệnh nào kiểm chứng image reference sau interpolation?

**Bài 7 — env_file.** Vì sao services.api.env_file không giống --env-file trong CLI? Một service nhận DATABASE_HOST vào container theo cơ chế nào?

**Bài 8 — Paths.** Override nằm ở overrides/compose.dev.yaml nhưng có source: ./config/message.txt. Cần kiểm tra đường dẫn theo thư mục nào trong mô hình merge files của Compose?

**Bài 9 — Windows/Linux case.** Một file tên Message.txt có thể được đọc trên laptop nhưng CI Linux tìm message.txt không thấy. Nguyên nhân là gì? Sửa từ đâu?

**Bài 10 — CRLF.** Shell script có shebang /bin/sh và được checkout CRLF trên Windows. Nêu lỗi có thể gặp trong Linux container và một cách quản trị line endings qua Git.

**Bài 11 — Docker Desktop filesystem.** Vì sao named volume và bind mount khác nhau về nơi lưu, hiệu năng và permission model? Trường hợp nào dùng named volume cho database?

**Bài 12 — Loopback.** Vì sao API container không thể dùng 127.0.0.1 để gọi Redis container? Tên/port đúng trong Docker Compose network là gì?

**Bài 13 — Version contract.** Lập bảng phiên bản tối thiểu Compose, phiên bản CI được pin, Docker Engine, OS/arch và owner upgrade. Vì sao không nên ghi “cài bản mới nhất” làm policy duy nhất?

**Bài 14 — Config-only vs runtime.** config --quiet PASS nhưng Docker Engine không chạy. Cần tách bằng chứng nào để kết luận tệp hợp lệ và runtime sẵn sàng?

**Bài 15 — Dev/CI overlays.** Vì sao lab đặt API published port trong compose.dev.yaml nhưng không đặt trong compose.yaml? Điều này giúp gì cho CI?

**Bài 16 — CI exit status.** One-shot smoke exit 1, nhưng script có cleanup down thành công. Làm sao bảo toàn exit code thất bại và tránh báo job xanh giả?

**Bài 17 — Security review.** Một PR thêm /var/run/docker.sock:/var/run/docker.sock:ro vào service test runner. Vì sao đây không chỉ là một thay đổi path vô hại, và tại sao :ro không bảo đảm Docker API chỉ đọc?

**Bài 18 — Image platform.** Compose file parse được trên máy amd64 lẫn arm64, nhưng image registry chỉ có linux/amd64. Tại sao config --quiet không đủ để chứng minh runtime hợp lệ?

**Bài 19 — GitHub Actions runner.** Workflow dùng ubuntu-latest và chỉ ghi version ra logs. Có phải Compose plugin đã được pin chưa? Nêu cách kiểm soát runner/toolchain.

**Bài 20 — Dữ liệu Redis.** Team dev và CI dùng project names khác nhau, nhưng developer chạy down --volumes ở project dev. Vì sao có thể mất data dev dù CI vẫn ổn? Cần dọn đúng cách nào?

### 44. Gợi ý đáp án và tiêu chí đánh giá

| Bài | Ý chính cần có |
|---|---|
| **1** | Thiếu Compose plugin khác với daemon/context không truy cập được |
| **2** | version thuộc format lịch sử; quản lý plugin version qua contract/toolchain và CI |
| **3** | Override mặc định ở local có thể được nạp, CI -f explicit không dùng nó |
| **4** | debug; chạy config để xem mapping sau merge |
| **5** | Ports là cấu hình có quy tắc merge theo uniqueness; nên giữ base không publish |
| **6** | Shell env có thể ưu tiên hơn --env-file; kiểm tra config --images |
| **7** | CLI --env-file phục vụ interpolation; service env_file cấp runtime container env |
| **8** | Theo first/base Compose file và project directory trong workflow merge thông thường |
| **9** | Case sensitivity khác; sửa tên/đường dẫn đúng, commit qua Git và CI Linux |
| **10** | CRLF có thể thành /bin/sh^M; dùng gitattributes eol=lf cho shell scripts |
| **11** | Bind theo host path/file sharing; named volume do daemon quản lý; DB thường dùng volume |
| **12** | 127.0.0.1 là loopback container; gọi cache:6379 qua Docker DNS |
| **13** | Version đã test, không dùng latest trôi; có owner, upgrade và rollback |
| **14** | config validate model; docker info/up/health cần daemon/runtime |
| **15** | CI không bị publish host port hoặc phải xóa mapping thừa |
| **16** | Lưu exit code up, cleanup best-effort, trả lại exit code gốc |
| **17** | Socket là control plane; RO mount không lọc Docker API methods |
| **18** | Parser không pull/execute image; cần manifest/arch/runtime test |
| **19** | Chưa pin; dùng runner/toolchain version kiểm soát và kiểm tra tự động |
| **20** | Named volumes là project resources; down --volumes có thể xóa data dev |

Đáp án là tiêu chí thảo luận, không phải script có thể dùng trong mọi môi trường. Với security, data và production impact, phải đánh giá theo quyền host, backup và chính sách tổ chức cụ thể.

### 45. Checklist trước khi merge Compose changes

- [ ] Nhóm đã ghi **Compose v2 minimum-supported** và CI-tested version có thật.
- [ ] Tôi phân biệt Compose CLI với Docker Engine và Docker context.
- [ ] Tôi không dùng top-level **version: "3.8"** để giả vờ pin plugin.
- [ ] Tôi đã kiểm tra version/toolchain theo support matrix của project.
- [ ] Tôi biết máy Linux/macOS/Windows nào được nhóm chính thức hỗ trợ.
- [ ] Tôi biết image có platform phù hợp với daemon amd64/arm64.
- [ ] Tôi dùng explicit **-f** theo thứ tự thống nhất.
- [ ] Tôi không dựa vào compose.override.yaml cá nhân không được commit.
- [ ] Tôi kiểm tra **COMPOSE_FILE**, **COMPOSE_PROJECT_NAME** nếu config lựa chọn bất ngờ.
- [ ] Tôi dùng **--env-file** rõ ràng và kiểm tra shell variables có thể override.
- [ ] Tôi phân biệt CLI **--env-file** với service **env_file**.
- [ ] Tôi không đưa secrets vào .env được commit hoặc config output công khai.
- [ ] Tôi chạy **config --quiet** cho cả dev và CI file sets.
- [ ] Tôi kiểm tra **config --services** và **config --images**.
- [ ] Tôi review model hiệu lực: ports, environment, volumes, dependencies, healthchecks.
- [ ] Tôi xem đường bind source sau khi Compose resolve.
- [ ] Tôi kiểm tra tên file có đúng chữ hoa/thường, encoding và LF cho scripts Linux.
- [ ] Tôi hiểu UID/GID và file sharing có thể khác trên Docker Desktop/WSL/Linux.
- [ ] Tôi không hardcode container IP hoặc host.docker.internal thay service DNS.
- [ ] Tôi không publish Redis/cache trong CI chỉ để smoke test.
- [ ] Tôi dùng một CI one-shot test có exit code thực và health dependency.
- [ ] Tôi không để cleanup che mất exit code thất bại.
- [ ] Tôi không chạy PR code không tin cậy trên shared production Docker daemon.
- [ ] Tôi không mount Docker socket vào test service tùy tiện.
- [ ] Tôi chỉ dùng **down --volumes** trên project CI disposable và cô lập.
- [ ] Tôi biết config hợp lệ chưa chứng minh daemon/registry/runtime/backup an toàn.
- [ ] Tôi có test/upgrade/rollback plan trước khi đổi Compose plugin hoặc Engine.

### 46. Kết thúc lab và bảo toàn volumes

Kết thúc local dev nếu nó đang chạy:

~~~bash
docker compose \
  -p team-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  down
~~~

Kết thúc CI local nếu còn containers:

~~~bash
docker compose \
  -p team-ci --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  down
~~~

Hai lệnh trên mặc định **giữ named volumes**. Nếu CI thực được triển khai bằng project name duy nhất và dữ liệu disposable, cleanup của pipeline có thể dùng **down --volumes** theo quyền đã xác minh; **không lặp lệnh xóa dữ liệu ấy trên project dev/staging/production**.

**Không dùng prune toàn Docker host để sửa lỗi tool version hoặc config drift.** Cần sửa đúng parser, file set, môi trường hoặc host path và bảo vệ dữ liệu hiện hữu.

### 47. Tổng kết

Đồng bộ Docker Compose trong nhóm không chỉ là yêu cầu mọi người cài cùng một ứng dụng. Nó là quá trình thống nhất **Compose plugin/Engine support contract**, **cùng Git revision**, **file merge order**, **interpolation inputs**, **project identity** và **những thuộc tính phải tương đương về ngữ nghĩa** trên Linux/macOS/Windows/CI.

Lab dùng một **compose.yaml** chung cho API Python và Redis, file config bind read-only, **compose.dev.yaml** chỉ publish API ở loopback, **compose.ci.yaml** thêm smoke test nội bộ, cùng hai tệp env không chứa secrets. Người học đã có thể kiểm chứng **config trước up**, phát hiện image/port/path sai, chạy dev smoke và trả exit code đúng trong CI.

**Kết quả mong đợi:** Bạn có thể giải thích vì sao “chạy được trên máy tôi” chưa phải là khả năng tái tạo của nhóm, thiết lập hợp đồng phiên bản Compose có kiểm thử, và dùng **docker compose config + integration smoke** để xác minh các file cấu hình dùng chung trên nền tảng/runner được hỗ trợ — mà không đánh đổi an toàn dữ liệu, quyền Docker hoặc bảo mật host chỉ để cho cấu hình qua được.
