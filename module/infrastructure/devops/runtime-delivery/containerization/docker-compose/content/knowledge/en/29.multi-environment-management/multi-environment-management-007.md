# Quản lý Docker context từ xa và xác minh máy nhận lệnh

Một lệnh `docker compose up -d` có thể trông hoàn toàn bình thường trên laptop, nhưng container, network và volume mới lại được tạo trên **một Docker Engine khác** qua SSH hoặc TCP. Nếu phiên shell đang chọn nhầm Docker context, bạn có thể vô tình tạo stack thử nghiệm trên máy production, dùng sai volume, mở cổng ở một máy chủ không mong muốn hoặc gọi `docker compose down --volumes` vào project chứa dữ liệu quan trọng.

Nguyên nhân không nằm ở cú pháp Compose: **Docker CLI là client**, còn **Docker daemon/Engine là nơi tạo và vận hành container**. Context lưu thông tin kết nối đến daemon. Khi làm việc với nhiều môi trường — laptop, máy QA, runner CI, máy triển khai — phải biết **lệnh thực sự được gửi tới daemon nào**, không suy từ tên thư mục, tên Compose project hay prompt của terminal.

Bài thuộc chương **Quản lý nhiều môi trường** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là quản lý context từ xa một cách an toàn, chọn endpoint rõ ràng cho từng lệnh Compose, đối chiếu danh tính daemon trước thao tác ghi, nhận diện khác biệt giữa đường dẫn phía client và server, và thực hành một lab hai service không mở host port hay bind mount. Các nguyên tắc này áp dụng khi dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo với service, network, volume, biến môi trường, healthcheck, secrets và phụ thuộc.

> **Ranh giới bài học:** Tất cả địa chỉ `qa-docker.example.internal`, người dùng `deploy`, project `qa-ctxdemo01` và mã daemon trong ví dụ đều là **giá trị minh họa**, phải thay bằng thông tin của máy **được phép dùng cho test**. Chỉ chạy lệnh tạo/xóa tài nguyên sau khi người quản trị xác nhận đúng máy. STEP 4 chỉ viết tài liệu; chưa thực hiện kết nối SSH hay chạy Docker trên bất kỳ máy nào.

## 1. Docker context điều khiển đích lệnh, không điều khiển thư mục hiện tại

Nhìn đường đi thực tế:

```text
          Máy chạy Docker CLI / Compose plugin
          ┌─────────────────────────────────────┐
          │ shell, compose.yaml, .env, source   │
          │ local Docker contexts & SSH config  │
          └──────────────────┬──────────────────┘
                             │
                 Chọn context/endpoint
                             │
            ┌────────────────┴─────────────────┐
            ▼                                  ▼
  local Engine qua socket            remote Engine qua SSH
     laptop / VM                        máy QA hoặc CI
            │                                  │
            ▼                                  ▼
    local containers,                     remote containers,
    networks, volumes                     networks, volumes
```

**Docker context** là cấu hình client để gọi một Docker endpoint, có thể là socket local hoặc endpoint từ xa. Context thường có tên, thông tin endpoint và metadata/kết nối liên quan. Context **không** phải Compose project, Docker network, Kubernetes namespace hoặc “một thư mục chứa dữ liệu”.

**Compose project** là nhóm tài nguyên Compose quản lý **trên daemon đã chọn**. Cùng một project name `myapp` có thể tồn tại trên hai daemon khác nhau mà không liên quan đến nhau. Ngược lại, trên **cùng một daemon**, hai người dùng context khác tên nhưng cùng trỏ tới endpoint thật **có thể thao tác trên cùng một project `myapp`**.

| Thành phần | Quyết định điều gì? | Không được suy ra |
| --- | --- | --- |
| `docker context` | Endpoint Docker CLI sẽ dùng | Không bảo đảm endpoint là máy test chỉ vì context tên `qa` |
| `docker --context qa-ssh ...` | Chọn context tường minh cho **lệnh này** | Không tự thay context mặc định của các lệnh sau |
| `docker context use qa-ssh` | Đổi context mặc định được chọn ở phía client | Không chuyển container hoặc volume giữa các daemon |
| `docker compose -p app-qa` | Tên project của tài nguyên **trên daemon hiện hành** | Không tạo hàng rào giữa máy production và máy test |
| `-f compose.qa.yaml` | Tập Compose file và định nghĩa service được nạp | Không quyết định Docker Engine nhận lệnh |
| `.env` hoặc `--env-file` | Giá trị để Compose nội suy/cấu hình container | Không phải bằng chứng về endpoint đang kết nối |
| `docker compose ls` | Các project được nhận diện trên daemon đích | Không hiển thị project trên daemon khác |

**Câu hỏi an toàn phải trả lời trước `up`/`down`:** “Docker daemon thực tế đang nhận lệnh có đúng là daemon đã được phê duyệt không?” Sau đó mới hỏi “Compose project, file, volume và secrets có đúng không?”.

## 2. Liệt kê, đọc và chọn context mà không tạo container

Những lệnh đầu tiên nên là **đọc thông tin**, không phải thay đổi tài nguyên:

```bash
docker context ls
docker context show
docker context inspect qa-ssh
```

`docker context ls` liệt kê các context client hiện có; dấu `*` trong bảng thường cho biết context đang được chọn mặc định theo điều kiện CLI hiện tại. `docker context show` hiển thị tên context đang được sử dụng. `docker context inspect qa-ssh` đọc metadata của context có tên `qa-ssh`; nếu chưa tạo, lệnh sẽ báo không tìm thấy.

Để lấy **chỉ endpoint đã cấu hình**, tránh xuất toàn bộ metadata nếu không cần:

```bash
docker context inspect qa-ssh \
  --format '{{.Endpoints.docker.Host}}'
```

Đầu ra của một context SSH có thể có dạng:

```text
ssh://deploy@qa-docker.example.internal
```

Đây là **endpoint lưu trong cấu hình phía client**, chưa chứng minh nó đang truy cập một daemon thật hoặc một máy đáng tin cậy. Máy chủ có thể bị thay DNS, đổi SSH host key, thay daemon hoặc người vận hành có thể sửa context để nó trỏ tới host khác.

### `docker context use` và `docker --context` khác nhau ra sao?

```bash
# Đổi context mặc định cho các lệnh sau đó.
docker context use qa-ssh
docker context show

# Nhắm context CHỈ cho lệnh bên dưới, không cần đổi mặc định.
docker --context qa-ssh info
docker --context qa-ssh compose ls --all
```

Trong một môi trường dễ gây nhầm lẫn, **ưu tiên cờ toàn cục `docker --context <name> ...` trong mỗi lệnh**. Nó giúp dòng lệnh tự ghi rõ mục tiêu và giảm việc bạn quên context mặc định vẫn đang là production sau khi làm việc xong. Cờ `--context` là tùy chọn của **Docker CLI** và được đặt trước subcommand `compose` như cú pháp trên.

Nếu đã dùng `docker context use` để thay mặc định, cần **nhớ giá trị mặc định cũ** và khôi phục đúng tên ấy sau khi làm việc, không mặc định rằng context `default` chắc chắn trỏ đến laptop của bạn. Trong script CI có nhiều job, tránh đổi default context của một user dùng chung; truyền context tường minh thường dễ kiểm toán hơn.

### Các biến môi trường có thể gây nhầm đích

Docker CLI còn có những nguồn cấu hình như:

```text
DOCKER_HOST
DOCKER_CONTEXT
DOCKER_TLS_VERIFY
DOCKER_CERT_PATH
COMPOSE_PROJECT_NAME
COMPOSE_FILE
COMPOSE_PROFILES
```

`DOCKER_HOST` có thể chọn Docker endpoint trực tiếp; `DOCKER_CONTEXT` có thể chọn một context theo tên. Chúng tương tác với context mặc định và cờ CLI theo quy tắc ưu tiên của Docker. Khi bạn truyền `docker --context qa-ssh ...`, cờ tường minh chọn context cho chính lệnh đó; tuy nhiên trong CI nên **phát hiện và loại bỏ những override môi trường không được phê duyệt** để người đọc script không phải đoán.

Ví dụ kiểm tra biến trong Bash mà không in toàn bộ môi trường chứa secrets:

```bash
printf 'DOCKER_HOST is set: %s\n' "${DOCKER_HOST:+yes}"
printf 'DOCKER_CONTEXT is set: %s\n' "${DOCKER_CONTEXT:+yes}"
docker context show
```

Biến rỗng được in thành khoảng trống; nếu cần báo trạng thái chính xác, script guard ở phần sau sẽ kiểm tra cả hai biến. Không dùng `printenv` không giới hạn trong CI public vì có thể làm lộ token và password.

## 3. Tạo Docker context SSH tới một máy từ xa được phép

Docker hỗ trợ truy cập daemon qua SSH, thường thuận tiện hơn việc tự mở Docker API trên một cổng TCP công khai. **Điều kiện trước khi tạo context:** bạn đã có máy QA được phép điều khiển, tài khoản SSH có quyền cần thiết, host key đã được xác minh từ nguồn tin cậy, và Docker Engine đang hoạt động ở máy đích.

Trên máy client:

```bash
docker context create qa-ssh \
  --docker "host=ssh://deploy@qa-docker.example.internal"
```

Lệnh trên **tạo metadata context ở client**; nó không tự sao chép ứng dụng, volume hay image lên máy chủ. Khi dùng context qua SSH, Docker CLI sẽ kết nối bằng SSH tới remote host và giao tiếp với Docker Engine của host đó. Remote host cần cấu hình Docker/SSH tương thích và tài khoản `deploy` phải có quyền truy cập daemon.

Đọc lại endpoint:

```bash
docker context inspect qa-ssh \
  --format '{{.Endpoints.docker.Host}}'
```

### Xác minh SSH host key trước khi tin đích

Không dùng các mẹo như `StrictHostKeyChecking=no` chỉ để bỏ qua cảnh báo. Host key cần được ghim trong `known_hosts` hoặc kiểm chứng bằng cơ chế quản lý SSH đã được tổ chức chấp thuận. Một kiểm tra không thay đổi dữ liệu:

```bash
ssh -o StrictHostKeyChecking=yes \
    -o BatchMode=yes \
    -o ConnectTimeout=5 \
    deploy@qa-docker.example.internal \
    'hostname'
```

Lệnh trên in hostname từ SSH server nếu xác thực thành công; **hostname chỉ là tín hiệu tham khảo**, không phải bằng chứng tuyệt đối rằng Docker daemon được kết nối tiếp theo chính là daemon dự kiến. Hãy kết hợp SSH host key, endpoint được phê duyệt và thông tin trả về từ chính Docker Engine.

Nếu báo host key thay đổi, **không tự xóa entry known_hosts** để lệnh chạy. Dừng lại và xác minh đây là thay máy có kế hoạch hay rủi ro chuyển hướng kết nối.

### Quyền Docker trên remote host là quyền mạnh

Người dùng có thể điều khiển Docker daemon thường có khả năng tạo container với mounts/privileges nguy hiểm, có thể tương đương quyền quản trị cao trên host. Việc thêm user vào nhóm `docker` **không** phải thao tác cấp quyền nhỏ. Sử dụng tài khoản triển khai riêng, giới hạn SSH key, phân quyền theo môi trường, log/audit và remote daemon test tách khỏi production.

Không đưa private SSH key vào Compose YAML, container image hay repository. Không copy thư mục Docker context/certificates qua kênh công khai: một context dùng mTLS có thể mang metadata hoặc vật liệu xác thực nhạy cảm khi được export.

## 4. Không mở Docker API không mã hóa chỉ để truy cập từ xa

Một số tài liệu cũ dùng:

```text
tcp://some-host:2375
```

Đây là ví dụ **đích TCP không được bảo vệ**, **không phải lệnh để làm theo**. Docker Engine API có quyền rất mạnh; để lộ endpoint không TLS/không xác thực có thể cho người khác kiểm soát container, filesystem và host.

Các lựa chọn an toàn hơn cần phù hợp chính sách:

| Cách kết nối | Bản chất | Điều cần xác minh |
| --- | --- | --- |
| Local Unix socket | Client gọi daemon local qua socket | Quyền socket, đúng context và đúng daemon/VM |
| `ssh://user@host` | Docker CLI đi qua SSH đến Engine từ xa | Host key, SSH identity, user/daemon permissions, endpoint đã phê duyệt |
| TCP với TLS hai chiều (mTLS) | Client và daemon xác thực bằng certificate, dùng kết nối mã hóa | CA đáng tin, server identity, client cert/key, cổng/firewall và vòng đời rotation |
| TCP không TLS/không auth | Docker API qua mạng mở | **Không dùng** cho remote daemon thật |

Nếu tổ chức triển khai Docker API qua TLS trên cổng `2376`, dùng cơ chế context/cert của Docker đã được cấu hình đúng và chặn truy cập mạng không cần thiết. Đừng tự giảm `TLS_VERIFY`, dùng CA không tin cậy hay gửi client private key qua chat/ticket. Trong bài này, **SSH context** là ví dụ chính để tránh thao tác mở cổng Docker API.

## 5. Đọc danh tính Docker daemon thật trước khi gửi lệnh ghi

`docker context inspect` chỉ đọc **bản ghi cấu hình endpoint**; muốn biết máy Docker thực sự phản hồi, phải **gọi endpoint đó** bằng lệnh đọc:

```bash
docker --context qa-ssh version

docker --context qa-ssh info \
  --format 'name={{.Name}} id={{.ID}} server={{.ServerVersion}} root={{.DockerRootDir}}'
```

Các trường có ý nghĩa:

- `Name`: tên mà Docker daemon báo về; hữu ích để đối chiếu với inventory, nhưng hostname có thể đổi hoặc trùng.
- `ID`: định danh daemon/Engine được trả bởi `docker info`; có thể dùng làm một **tín hiệu so sánh với inventory được phê duyệt**, nhưng không phải chứng chỉ mật mã và có thể thay khi Engine được cài/khởi tạo lại.
- `ServerVersion`: phiên bản Docker Engine đang nhận lệnh; khác với phiên bản Docker CLI chạy trên laptop.
- `DockerRootDir`: data-root của **daemon đích**, thường trên filesystem của máy từ xa; không phải thư mục project trên client.

Nếu môi trường/phiên bản không xuất field dự kiến, **không tự đoán giá trị đúng** rồi cho chạy lệnh ghi; dùng `docker --context qa-ssh info` và kiểm tra một định danh khác đã được quản trị phê duyệt. Giá trị hợp lệ được lưu **độc lập** trong inventory, secret/policy của CI hoặc quy trình cấp máy QA, không lấy chính output lần kiểm tra hiện tại làm “expected”.

### Đối chiếu nhiều dấu hiệu, không chỉ tên context

```text
Tên context qa-ssh?                  → Chưa đủ
Endpoint == ssh://deploy@QA-host?    → Tốt hơn
SSH host key đã được kiểm chứng?     → Bảo đảm tuyến SSH đúng chính sách
Docker Engine ID == inventory QA?   → Xác nhận thêm daemon đang đáp ứng
Project/volume đã được kiểm duyệt?  → Bảo vệ tài nguyên của lệnh Compose
Credential không có quyền prod?     → Giảm thiểu hậu quả nếu còn sai sót
```

Một remote Docker host có thể chạy nhiều Compose projects khác nhau. **Đúng daemon vẫn chưa có nghĩa đúng project**. Trước khi thay đổi container hoặc dữ liệu, kiểm tra cả tên project, network/volume đang dùng, secrets và đường dẫn bind mount.

## 6. Guard fail-closed cho CI: chưa xác minh đúng remote thì không chạy `up`

Một pipeline có thể yêu cầu ba giá trị từ cấu hình CI **được bảo vệ**:

```text
APPROVED_CONTEXT=qa-ssh
APPROVED_ENDPOINT=ssh://deploy@qa-docker.example.internal
APPROVED_DAEMON_ID=<ID đã được kiểm chứng độc lập và lưu trong inventory>
```

Thêm một mã duy nhất `TEST_RUN_ID`, ví dụ `ctxdemo01`, để tạo project test `qa-ctxdemo01`. Các giá trị **không** được lấy từ input pull request hoặc một file có thể bị người không được phép sửa tùy ý. Đoạn Bash sau chỉ kiểm tra **đích đến và tạo tên project**, chưa tạo container:

```bash
set -eu

: "${APPROVED_CONTEXT:?missing approved context}"
: "${APPROVED_ENDPOINT:?missing approved endpoint}"
: "${APPROVED_DAEMON_ID:?missing approved daemon id}"
: "${TEST_RUN_ID:?missing test run id}"

if [ -n "${DOCKER_HOST:-}" ] || [ -n "${DOCKER_CONTEXT:-}" ]; then
  echo "REFUSE: unexpected Docker endpoint overrides" >&2
  exit 21
fi

case "$TEST_RUN_ID" in
  ''|*[!a-z0-9-]*)
    echo "REFUSE: invalid TEST_RUN_ID" >&2
    exit 22
    ;;
esac

actual_endpoint="$(docker context inspect "$APPROVED_CONTEXT" \
  --format '{{.Endpoints.docker.Host}}')"
if [ "$actual_endpoint" != "$APPROVED_ENDPOINT" ]; then
  echo "REFUSE: Docker context endpoint mismatch" >&2
  exit 23
fi

actual_daemon_id="$(docker --context "$APPROVED_CONTEXT" info \
  --format '{{.ID}}')"
if [ -z "$actual_daemon_id" ] || [ "$actual_daemon_id" != "$APPROVED_DAEMON_ID" ]; then
  echo "REFUSE: connected Docker daemon identity mismatch" >&2
  exit 24
fi

project="qa-$TEST_RUN_ID"
printf 'Verified context=%s project=%s\n' "$APPROVED_CONTEXT" "$project"
```

**Những điều kiện bổ sung bắt buộc khi dùng guard thật:**

1. Danh tính SSH host/certificate phải được xác minh ở tầng kết nối trước khi Docker Engine trả lời.
2. `APPROVED_ENDPOINT` và `APPROVED_DAEMON_ID` là giá trị từ **inventory đáng tin**, không phải tự điền bằng cách sao chép output của endpoint vừa kết nối trong cùng job.
3. Nếu daemon ID thay do cài đặt lại có kế hoạch, **dừng việc deploy và cập nhật inventory bằng quy trình phê duyệt**, không tự cho phép mọi ID.
4. `TEST_RUN_ID` phải **duy nhất trên daemon đó** và gắn với quyền sở hữu của job; kiểm tra tên hợp lệ là cần nhưng không thay yêu cầu uniqueness.
5. Guard phải chạy **trước** `compose up`, `run`, `down`, `volume rm` hay lệnh khác có side effect. Nếu một bước thất bại, pipeline dừng và không “fallback” sang context mặc định.

**Giới hạn:** Một chương trình có quyền sửa SSH identity, Docker context, inventory và pipeline đều có thể phá nhiều hàng rào. Với yêu cầu phân tách production/test nghiêm ngặt, cần credential test không thể quản trị production, runner/daemon riêng và network/authorization policy độc lập; một đoạn Bash **không đủ** trở thành biện pháp bảo mật duy nhất.

## 7. Lab từ xa ít rủi ro: hai service, không bind mount, không host port

Để quan sát đích lệnh mà không làm ảnh hưởng service thật, lab dùng một Compose file nhỏ và một **project QA duy nhất**. Service `app` là Alpine container dài hạn có healthcheck và named volume; `smoke` là one-off client thuộc profile `tools`, đọc marker từ cùng volume.

**Yêu cầu:** Docker daemon QA đã được phép sử dụng và xác minh theo phần 5–6; Docker Compose V2 ở máy client; mạng/SSH hoạt động; remote Engine có thể pull image `alpine:3.20` hoặc đã cache sẵn. **Không chạy lab này trên daemon production**, kể cả khi project có tiền tố `qa`.

### Bước 1 — Chuẩn bị `compose.remote.yaml` ở **máy chạy CLI**

Tạo một thư mục thử nghiệm riêng trên máy client, lưu file:

```yaml
services:
  app:
    image: alpine:3.20
    environment:
      TARGET_TAG: qa-context-lab
    command:
      - sh
      - -ec
      - |
        printf '%s\n' "$$TARGET_TAG" > /data/target-marker
        echo "APP_STARTED"
        exec sleep 3600
    volumes:
      - app_data:/data
    networks:
      - qa_net
    healthcheck:
      test: ["CMD-SHELL", "grep -qx 'qa-context-lab' /data/target-marker"]
      interval: 4s
      timeout: 2s
      retries: 5
      start_period: 5s

  smoke:
    image: alpine:3.20
    profiles: ["tools"]
    command:
      - sh
      - -ec
      - |
        grep -qx 'qa-context-lab' /data/target-marker
        echo "PASS: marker read from remote named volume"
    depends_on:
      app:
        condition: service_healthy
    volumes:
      - type: volume
        source: app_data
        target: /data
        read_only: true
    networks:
      - qa_net

networks:
  qa_net:
    internal: true

volumes:
  app_data: {}
```

Giải thích cấu hình:

- **Không có `ports`**: lab không mở host port trên remote, tránh nhầm `localhost` giữa laptop và máy QA.
- **Không có bind mount `./path:/path`**: không phụ thuộc vào việc một thư mục client có tồn tại ở remote host.
- **Named volume `app_data`** được tạo **trên daemon QA** khi stack chạy ở đó. Dữ liệu không tự truyền về laptop.
- **`TARGET_TAG`** được truyền vào container. Trong command YAML viết `$$TARGET_TAG` để Compose để lại ký tự `$` cho shell **trong container**; viết chỉ `$TARGET_TAG` có thể khiến Compose nội suy từ môi trường laptop trước khi tạo container.
- **Healthcheck** chỉ đọc marker, không ghi dữ liệu; nó không phải một phép thử nghiệp vụ hoàn chỉnh.
- **`smoke` có profile `tools`** và được gọi trực tiếp bằng `docker compose run --rm smoke`. Service không tự chạy trong baseline `up -d`, và one-off container bị xóa khi lệnh kết thúc.
- **`qa_net.internal: true`** giới hạn kết nối ngoài của network theo cơ chế Engine; không xem nó như firewall tuyệt đối nếu container còn network/đường truy cập khác. Lab không cấp Docker socket hay credentials cloud.

### Bước 2 — Xác minh remote trước khi chạy lệnh tạo tài nguyên

```bash
docker context inspect qa-ssh \
  --format '{{.Endpoints.docker.Host}}'

docker --context qa-ssh info \
  --format 'name={{.Name}} id={{.ID}} server={{.ServerVersion}}'

docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml config --quiet
```

Chỉ chạy phần còn lại nếu endpoint/ID khớp **máy QA đã phê duyệt**. `config --quiet` xác nhận Compose model có thể được đọc từ file **trên client**, nhưng **không chứng minh** đích remote an toàn; bước gọi `docker --context qa-ssh info` mới thực sự yêu cầu daemon đích phản hồi.

Tên `qa-ctxdemo01` là ví dụ. Trên shared QA daemon, thay bằng tên project **duy nhất thuộc lần thực hành** để không đụng tài nguyên của người khác. Không chạy `up` nếu project name đó đã thuộc một người/job khác.

### Bước 3 — Dựng service app trên daemon từ xa

```bash
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml up -d app

docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml ps -a
```

Kỳ vọng trên daemon QA có một container `app` chạy, sau các lần healthcheck thành công trở thành `healthy`. `smoke` chưa được chạy. Không có cổng nào được publish trên host vì Compose file không có `ports`.

Đọc log qua cùng context:

```bash
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml logs --tail=30 app
```

Kỳ vọng thấy dòng `APP_STARTED` nếu command chạy tới bước đó. `logs` được trả về **trên máy đang dùng CLI** qua kết nối Docker, nhưng nguồn log là container đang chạy **trên daemon QA**.

### Bước 4 — Chạy smoke one-off và kiểm tra named volume

```bash
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml run --rm -T smoke
```

Kỳ vọng:

```text
PASS: marker read from remote named volume
```

Điều này cho biết one-off `smoke` đọc được marker mà `app` ghi vào named volume trong **cùng Compose project và cùng daemon đích**. Nó không chứng minh laptop có file `/data/target-marker` hoặc một daemon khác có dữ liệu tương tự.

Kiểm tra trực tiếp từ container `app` còn chạy:

```bash
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml exec -T app \
  cat /data/target-marker

docker --context qa-ssh volume inspect \
  qa-ctxdemo01_app_data
```

Kỳ vọng file trả `qa-context-lab`; named volume có tên dự kiến `qa-ctxdemo01_app_data` theo quy tắc mặc định. Dùng `docker --context qa-ssh volume inspect` để nhìn volume **ở remote**. Nếu dùng `docker volume inspect` không chỉ định context và default đang là laptop, bạn có thể thấy “No such volume” rồi kết luận sai rằng dữ liệu mất.

### Bước 5 — Đối chiếu với daemon khác theo cách chỉ đọc

Chỉ khi bạn biết rõ context local được phê duyệt (ví dụ `default` thật sự trỏ tới Engine local trên máy mình), có thể so sánh:

```bash
docker --context qa-ssh compose ls --all
docker --context qa-ssh volume ls

# Chỉ là ví dụ: context default KHÔNG luôn là local.
docker --context default compose ls --all
docker --context default volume ls
```

Project và volume trên hai daemon có thể khác hoàn toàn; đây là hành vi đúng. **Không dùng lệnh tạo hoặc xóa ở context `default` chỉ để so sánh**. Việc một Docker context không hiển thị resource không có nghĩa resource ở một daemon khác đã bị xóa.

### Bước 6 — Dọn **đúng project trên đúng remote**, giữ volume nếu cần

Chỉ khi đã xác minh lại context QA, project `qa-ctxdemo01` thuộc bài lab và không có dữ liệu cần bảo vệ:

```bash
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml down

docker --context qa-ssh volume inspect \
  qa-ctxdemo01_app_data
```

`down` thông thường gỡ container và network thuộc project, **không mặc định xóa named volume**. Nếu volume đã không còn cần thiết, việc xóa cần một quyết định riêng sau khi kiểm kê ownership; **không** dùng `docker volume prune`, `docker system prune` hoặc `down --volumes` trên shared daemon để “dọn cho nhanh”.

**Không nhầm dọn context với dọn stack:** `docker context rm qa-ssh` chỉ xóa bản ghi context **trên client**, **không dừng hay xóa container/volume trên remote Engine**. Đừng xóa context trước khi đã xác minh việc cleanup cần thiết trên máy đích.

## 8. Xác minh container thực thuộc đúng daemon và project

Để tránh thao tác nhầm một container tên giống nhau, dùng **labels và ID trên endpoint đã chọn**:

```bash
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml ps -a -q app
```

Lấy `CONTAINER_ID` thực rồi:

```bash
docker --context qa-ssh inspect CONTAINER_ID \
  --format 'name={{.Name}} image={{.Config.Image}} state={{.State.Status}}'

docker --context qa-ssh inspect CONTAINER_ID \
  --format '{{index .Config.Labels "com.docker.compose.project"}}'

docker --context qa-ssh inspect CONTAINER_ID \
  --format '{{index .Config.Labels "com.docker.compose.service"}}'

docker --context qa-ssh inspect CONTAINER_ID \
  --format '{{json .Mounts}}'
```

`CONTAINER_ID` là placeholder; không chạy nguyên văn. Các labels mong đợi của app lab là `com.docker.compose.project=qa-ctxdemo01` và `com.docker.compose.service=app`. `.Mounts` sẽ chỉ ra named volume đang gắn vào `/data` trong **container được quản lý bởi remote daemon**.

Nên đối chiếu theo nhiều lớp:

| Bằng chứng | Kiểm tra được gì? | Hạn chế |
| --- | --- | --- |
| `context inspect` endpoint | Cấu hình host/protocol phía client | Không xác minh daemon thật đang phản hồi |
| `docker --context qa-ssh info` | Daemon thật, ID/name/server version | ID không phải chứng chỉ bảo mật; vẫn cần SSH/TLS identity |
| `compose -p ... ps -a` | Container thuộc project trên daemon đích | Không chứng minh đủ quyền/đúng dữ liệu app |
| `docker inspect` labels | Project/service của container cụ thể | Labels không tự bảo vệ dữ liệu khỏi thao tác sai quyền |
| `docker inspect .Mounts` | Mount type/source/destination thật | Đường dẫn nguồn thuộc daemon, không nhất thiết ở client |
| `exec`/`run` smoke | Hệ quả runtime và volume của stack test | Không thay cho kiểm tra bảo mật hay egress production |

Tránh hard-code container name/ID trong automation: container có thể được recreate, ID thay đổi, service scale thành nhiều replica, và project name khác nhau giữa các job. Lấy ID theo context + project + service hiện tại; khi có nhiều replica phải xác minh toàn bộ, không chỉ ID đầu tiên.

## 9. Đường dẫn client và server: nơi dễ xảy ra lỗi nhất với remote Compose

Khi chạy Docker Compose với context từ xa, **không phải mọi đường dẫn xuất hiện trong file đều được xử lý trên cùng một máy**.

### Compose YAML, `.env` và build context

- `-f compose.remote.yaml`: Compose plugin thường đọc file từ **máy chạy CLI**. Tệp này không tự tồn tại ở remote host chỉ vì lệnh `up` thành công.
- `.env`, `--env-file` và `env_file:`: Compose sử dụng các nguồn cấu hình theo ngữ nghĩa và đường dẫn ở phía client để nội suy/cấp environment. **Không nhầm** nội dung biến môi trường trong container với file `.env` trên remote.
- `build.context: ./api`: khi dùng build backend tương thích, build context được lấy từ **source ở client** rồi gửi qua cơ chế build tới builder/Engine đích. Image tạo ra thuộc image store của builder/daemon liên quan, **không mặc định xuất hiện trên laptop và mọi daemon khác**. Với buildx driver và output khác nhau, cần kiểm tra image được load/push vào đâu.
- `volumes: [app_data:/data]`: named volume không có host path tương đối; nó được quản lý bởi **daemon đích**. Đây là một lựa chọn tốt cho lab remote.

### Bind mount: source là filesystem của Docker daemon

Đoạn Compose:

```yaml
# KHÔNG sao chép máy móc vào remote deployment.
services:
  app:
    image: alpine:3.20
    volumes:
      - ./uploads:/data/uploads
```

**Không có nghĩa thư mục `./uploads` ở laptop sẽ tự được chuyển vào remote container.** Với bind mount, Docker Engine cần một **source có thể truy cập trên host chạy daemon**. Cách Compose xử lý đường dẫn tương đối và remote platform có thể khiến cấu hình bị từ chối, hoặc đường dẫn đã resolve không tồn tại/không đúng trên host đích. Với short syntax, một số trường hợp còn tạo thư mục host ngoài ý muốn.

Với deployment từ xa:

1. Ưu tiên **named volume**, object storage hoặc dịch vụ dữ liệu có lifecycle rõ khi phù hợp.
2. Nếu bắt buộc bind mount, dùng **đường dẫn tuyệt đối đã được cấp và xác minh trên remote host**, đúng user/SELinux/permission và backup; không dựa vào thư mục local của developer.
3. Dùng long syntax và kiểm soát `bind.create_host_path` khi Compose hỗ trợ để tránh tạo nhầm source.
4. Xác minh `docker --context ... inspect ... --format '{{json .Mounts}}'` sau khi tạo container, không chỉ xem YAML.
5. Không bind mount Docker socket, thư mục dữ liệu database thật hoặc secret production vào container test.

### Secrets/configs dạng file cũng cần kiểm chứng kỹ

`secrets: ... file: ./secret.txt` và `configs: ... file: ...` có hành vi triển khai phụ thuộc Compose backend/platform và cách file được cấp cho container. **Không mặc định file secret ở laptop đã được chuyển an toàn tới remote Engine**, cũng không mặc định path host ở remote là giống client. Cần kiểm tra cơ chế cung cấp secret thực tế của nền tảng, quyền file nguồn/đích và cách phân phối credentials.

Với hệ thống production, ưu tiên secret manager/secret store của hạ tầng đã được phê duyệt; không in password vào `docker compose config`, build arguments hoặc SSH command/log. File-based secrets trong môi trường local/remote không tự bảo đảm mã hóa at-rest hoặc rotation.

### Host port là port của **máy Docker daemon đích**

Nếu một service remote khai báo:

```yaml
ports:
  - "127.0.0.1:18080:8080"
```

thì `127.0.0.1:18080` được bind theo khả năng của **remote Docker host**, **không** phải laptop đang chạy CLI. `curl http://127.0.0.1:18080` trên laptop thường không tới remote service. Muốn truy cập an toàn, cần VPN/ingress được phép, hoặc SSH local port forwarding được cấu hình và kiểm soát:

```bash
# Ví dụ SSH tunnel được phép, chạy ở máy client.
ssh -N -L 18080:127.0.0.1:18080 \
  deploy@qa-docker.example.internal
```

Tunnel này chỉ minh họa cách client có thể truy cập **remote loopback** khi dịch vụ remote thật sự publish port đó. **Lab ở phần 7 không có `ports` nên không có endpoint để tunnel.** Không mở cổng Docker daemon `2375` hoặc vô hiệu hóa host firewall để sửa lỗi truy cập ứng dụng.

## 10. Context, project và profile: ba chiều độc lập

Một bộ lệnh có thể chọn cùng cấu hình nhưng ba đích vận hành khác nhau:

```bash
docker --context dev-ssh compose \
  -p storefront-dev -f compose.yaml up -d

docker --context qa-ssh compose \
  -p storefront-qa -f compose.yaml up -d

docker --context prod-ssh compose \
  -p storefront-prod -f compose.yaml up -d
```

Các tên chỉ minh họa cú pháp; **không chạy các lệnh deploy production này chỉ để thử**. Trong vận hành thật cần phê duyệt, kiểm kê daemon, secrets, đường dẫn, policy và kế hoạch rollback riêng. Một file `compose.yaml` giống nhau không có nghĩa đủ an toàn để dùng nguyên xi ở dev, QA và production.

| Câu hỏi | Thứ quyết định |
| --- | --- |
| Tài nguyên Docker được tạo trên máy nào? | **Context/endpoint** chọn cho lệnh |
| Các container, network và volume thuộc nhóm nào trên máy đó? | **Compose project name** |
| Những service tùy chọn nào tham gia khi chạy `up`? | **Profiles** và service được target |
| Biến môi trường, image, mounts cuối cùng là gì? | **Tập `-f`/env/Compose model** |
| Container đã thật sự chạy, healthy, truy cập DB đúng không? | **Quan sát runtime, healthcheck, smoke test** |

Một service dưới `profiles: [debug]` vẫn chạy trên **daemon của context hiện hành** khi được target trực tiếp; profile không đổi Docker endpoint. Tương tự, `-p storefront-qa` **không có tác dụng** nếu bạn vô tình đang kết nối `prod-ssh` và đã được phép tạo tài nguyên ở đó.

Không dùng `container_name` cố định khi cần nhiều project/replica vì dễ đụng tên trên **cùng daemon**. Resource có `external: true` hoặc tên cố định còn có thể **chia sẻ giữa các project** trên daemon đích; project prefix không phải ranh giới bảo mật đầy đủ.

## 11. Quản lý đời sống context và thay đổi hạ tầng

Một context từ xa cũng cần quản trị giống endpoint hạ tầng:

### Tạo, cập nhật và kiểm tra

```bash
# Tạo context lần đầu khi endpoint QA đã được phê duyệt.
docker context create qa-ssh \
  --docker "host=ssh://deploy@qa-docker.example.internal"

# Xem endpoint/metadata lưu ở client.
docker context inspect qa-ssh

# Cập nhật endpoint CHỈ khi có thay đổi máy chủ được phê duyệt.
docker context update qa-ssh \
  --docker "host=ssh://deploy@qa-new.example.internal"
```

**Không** cập nhật context để trỏ tới một host khác mà vẫn giữ nguyên giả định “context qa-ssh = máy cũ”. Sau thay đổi cần xác minh lại SSH host key, Docker daemon ID/name, project ownership, path, network, secrets và inventory.

### Xóa context client không xóa remote workload

```bash
docker context rm qa-ssh
```

Lệnh này chỉ xóa cấu hình context **ở phía client**, và có thể không cho xóa context đang active hoặc các context đặc biệt. Nó **không thay thế `docker compose down`**, không xóa remote network/volume/container. Nếu một người khác vẫn có context/endpoint tới cùng daemon, họ vẫn có thể quản lý những tài nguyên đó theo quyền của mình.

Không export hoặc đưa Docker context/certificates và private key lên Git hay ticket công khai. Khi SSH credential bị thu hồi hoặc server đổi, inventory/host key và CI secrets cũng phải được cập nhật đúng quy trình. Tên context không phải một bản ghi có tính xác thực bất biến.

## 12. Quy trình vận hành an toàn cho multi-environment CI/CD

Một pipeline triển khai/test có thể dùng thứ tự:

```text
1. Xác định môi trường đích từ cấu hình CI đáng tin
   ↓
2. Lấy endpoint/SSH identity/daemon ID đã phê duyệt
   ↓
3. Fail-closed nếu có DOCKER_HOST/DOCKER_CONTEXT lạ
   ↓
4. docker context inspect + docker --context ... info (read-only)
   ↓
5. Rà soát Compose file, overrides, profiles, secrets,
   volumes, bind mounts, ports và project name
   ↓
6. docker --context ... compose -p ... config --quiet
   ↓
7. docker --context ... compose -p ... up -d
   ↓
8. ps -a / logs / health / smoke test từ đúng daemon
   ↓
9. Ghi nhận context, daemon ID, project, image, kết quả
   ↓
10. Cleanup có phạm vi; không prune/volume rm toàn daemon
```

Với CI test, nên sử dụng **daemon hoặc VM riêng theo job/environment** để credential của test không có quyền đến production. Nếu bắt buộc dùng shared remote QA daemon, project và volume phải có ID riêng theo job, tránh host port cố định và external resources không được kiểm soát. Khi dùng port/public endpoint, phải có danh tính mạng và kiểm tra ingress riêng.

### Phần lệnh minh họa sau guard

Giả sử script guard phần 6 đã tạo biến `project`, còn `APPROVED_CONTEXT`, `APPROVED_DAEMON_ID` đã được xác minh:

```bash
file="compose.remote.yaml"

docker --context "$APPROVED_CONTEXT" compose \
  -p "$project" -f "$file" config --quiet

docker --context "$APPROVED_CONTEXT" compose \
  -p "$project" -f "$file" up -d app

docker --context "$APPROVED_CONTEXT" compose \
  -p "$project" -f "$file" ps -a

docker --context "$APPROVED_CONTEXT" compose \
  -p "$project" -f "$file" run --rm -T smoke
```

Đây là khung thao tác **chỉ áp dụng sau khi đích được phê duyệt**; nó không tự kiểm tra thêm quyền sở hữu của project/tài nguyên có sẵn, và không tự bảo đảm smoke test là business test hoàn chỉnh. Trong pipeline thật cần giới hạn thời gian chờ, kiểm tra exit code, thu logs khi fail, tránh in env/secrets, xác nhận không có volume/port dùng chung với project khác và phê duyệt cleanup.

### Ghi nhận bằng chứng mà không lộ secrets

Một bản ghi vận hành tối thiểu nên có: job/run ID, người yêu cầu, môi trường, **context name + endpoint đã phê duyệt**, daemon ID/name (nếu chính sách cho phép), Compose project name, commit/image digest, trạng thái `ps`, healthcheck và kết quả smoke test. Không lưu private SSH key, client TLS key, nội dung secret hay toàn bộ `docker inspect .Config.Env` vào log công khai.

Việc truy xuất `docker compose config` đầy đủ đôi khi tiết lộ biến đã nội suy và đường dẫn nhạy cảm; ưu tiên `config --quiet` và những truy vấn metadata có chọn lọc. Nếu cần phục vụ audit, dùng kho lưu log được bảo vệ và cơ chế redaction.

## 13. Chẩn đoán các sự cố thường gặp với Docker context từ xa

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa có kiểm soát |
| --- | --- | --- |
| `docker compose ps` trống trên laptop, nhưng ứng dụng vẫn chạy ở QA | Lệnh đang dùng context local khác daemon QA | `docker context show` rồi `docker --context qa-ssh compose -p ... ps -a`. |
| `context inspect` có endpoint đúng nhưng `info` trả daemon khác mong đợi | DNS/host thay đổi, endpoint/context bị sửa hoặc daemon được cài lại | Dừng thao tác ghi, đối chiếu SSH host key và inventory, xin xác minh quản trị. |
| SSH báo `Host key verification failed` | Host key chưa được tin cậy hoặc đã đổi | Kiểm chứng fingerprint qua kênh tin cậy; không tắt host key checking. |
| SSH login được nhưng Docker báo permission denied | User không có quyền truy cập Docker socket/daemon | Kiểm tra quyền từ quản trị máy đích; không tùy tiện cấp docker group/root. |
| SSH transport không chạy Docker command từ xa | Máy đích thiếu Docker CLI/Engine, PATH hoặc SSH policy không cho lệnh cần thiết | Kiểm tra khả năng Docker trên remote host và cấu hình user/SSH được hỗ trợ. |
| TCP context báo lỗi certificate/TLS | CA, server name hoặc cert client không khớp/hết hạn | Xác minh PKI và rotation; không chuyển sang cổng `2375` để né TLS. |
| `compose config --quiet` PASS nhưng `up` triển khai sai máy | Config validate Compose file, không xác minh daemon ID | Bắt buộc `docker --context ... info`/guard trước side effects. |
| `./data:/data` hoạt động local nhưng không thấy file remote | Bind mount source thuộc remote daemon, không được tự copy từ laptop | Dùng named volume hoặc path remote tuyệt đối đã kiểm chứng; xem `inspect .Mounts`. |
| `env_file` đọc được nhưng bind mount `./config` lỗi | Environment file và bind source có đường xử lý client/server khác nhau | Phân biệt input Compose từ client với source Docker Engine trên remote host. |
| `docker build` xong nhưng máy local không có image | Build dùng remote builder/daemon hoặc output riêng | Xem builder/image store và `docker --context ... image ls`. |
| `curl localhost:18080` trên laptop không gọi được app remote | `ports` publish ở remote host | Kiểm tra bind IP remote, firewall, ingress hoặc tunnel được phê duyệt. |
| Context `default` cũng thấy remote volume | `default` có thể trỏ cùng remote daemon hoặc tài nguyên được đặt tên giống nhau | So sánh endpoint và daemon ID cho từng context; không đoán “default=local”. |
| Hai context tên khác nhau đều chỉnh được cùng service | Cùng trỏ tới một Docker Engine/project | So sánh `info .ID`, endpoint, project labels; phối hợp ownership. |
| Remote DB trống sau deploy cùng Compose file | Volume/project/daemon khác, PGDATA sai hoặc cluster mới | Kiểm tra Docker context, project, `.Mounts` và volume trước khi chạy migration hoặc xóa dữ liệu. |
| `down` xong nhưng volume còn | `down` mặc định không xóa named volume | Hành vi bình thường; chỉ xóa khi có phê duyệt và đúng scope. |
| `context rm` rồi container vẫn chạy | Xóa context chỉ xóa metadata client | Kết nối lại đúng daemon/ủy quyền và quản lý stack qua Compose có scope. |
| CI chọn đúng context nhưng làm hỏng production | Context đó trỏ prod, có quyền production hoặc Compose dùng external endpoint/resource | Cần environment isolation, kiểm tra endpoint/ID, quyền tối thiểu, policy và audit. |

### Quy trình thu hẹp lỗi trong năm bước

```bash
# 1. Xem context/endpoint đang được nhắm trong script.
docker context inspect qa-ssh --format '{{.Endpoints.docker.Host}}'

# 2. Hỏi trực tiếp daemon đó; đối chiếu ID với inventory.
docker --context qa-ssh info \
  --format 'name={{.Name}} id={{.ID}}'

# 3. Chỉ đọc các project trên đúng daemon.
docker --context qa-ssh compose ls --all

# 4. Xem đúng project và service.
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml ps -a

# 5. Thu log có phạm vi; không in environment/secrets.
docker --context qa-ssh compose -p qa-ctxdemo01 \
  -f compose.remote.yaml logs --tail=40 app
```

Nếu không vượt qua bước xác minh daemon ID, **không chạy `up`, `down`, `exec` có lệnh ghi hoặc `volume rm`** để “thử xem có sửa được không”. Khi có nghi vấn đã chạy nhầm production, dừng side effects, giữ log và thông báo nhóm sở hữu; không tự dọn/xóa tài nguyên để che dấu vết.

## 14. Checklist trước khi gửi lệnh Compose tới remote Engine

- [ ] Biết Docker CLI chạy ở đâu, Docker daemon thực sự ở đâu và cách hai phía kết nối.
- [ ] Đã có quyền thao tác với **đúng remote host được phê duyệt**; không dùng daemon production làm sân chơi lab.
- [ ] Đã kiểm tra context endpoint, xác thực SSH host key/TLS certificate và danh tính daemon từ nguồn độc lập.
- [ ] Không dựa vào **tên context** hay `docker context show` đơn lẻ để khẳng định máy nhận lệnh.
- [ ] Ưu tiên `docker --context <approved-context> ...` tường minh thay vì đổi default context rồi quên khôi phục.
- [ ] Không có `DOCKER_HOST`/`DOCKER_CONTEXT` override ngoài dự kiến; CI dùng guard fail-closed.
- [ ] Đã chọn đúng `-p`, `-f`, profile, biến môi trường và Compose model hiệu lực.
- [ ] Project name là duy nhất theo môi trường/job; không trùng project có dữ liệu của người khác trên daemon đó.
- [ ] Không có `container_name` hoặc host port cố định gây xung đột ngoài ý muốn.
- [ ] Volume/network `external`, bind mounts và source path đã được review trên **daemon host**, không chỉ laptop.
- [ ] Không giả định `.env`, Dockerfile build context, bind mount và file secrets cùng cơ chế truyền file.
- [ ] Không mở Docker API TCP không TLS; Docker SSH/mTLS credentials được bảo vệ.
- [ ] Biết published ports nằm trên **remote host**, không phải localhost của CLI.
- [ ] Sau deploy đã kiểm tra `ps -a`, logs, healthcheck, labels, mounts và smoke test trên đúng context.
- [ ] Cleanup giới hạn đúng project và được phép xóa; không chạy prune toàn daemon hoặc `down --volumes` khi có dữ liệu cần giữ.
- [ ] Có bằng chứng audit không lộ secret và quy trình ngăn/ứng phó nếu xác minh đích thất bại.

## 15. Câu hỏi tự kiểm tra

**Câu 1:** Bạn đang đứng trong thư mục `project-qa` trên laptop và chạy `docker compose up -d`. Container chắc chắn nằm trên laptop không? **Không.** Phải kiểm tra Docker endpoint thực sự qua context/override; thư mục hiện tại không quyết định daemon nhận lệnh.

**Câu 2:** `docker context inspect qa-ssh` trả `ssh://deploy@qa-docker.example.internal`. Có thể kết luận daemon QA đúng tuyệt đối không? **Chưa.** Đây chỉ là cấu hình client; xác minh SSH host key và `docker --context qa-ssh info`, đối chiếu daemon ID/endpoint với inventory độc lập.

**Câu 3:** Cùng `-p shop` trên hai context khác nhau có chắc đụng tài nguyên không? **Không nếu hai context thực sự trỏ hai daemon riêng**; nhưng **có thể đụng** nếu chúng là hai tên cho cùng một daemon. Cần so endpoint và daemon identity.

**Câu 4:** File `compose.yaml` nằm trên laptop, có bind mount `./uploads:/data`. Docker có tự gửi thư mục `./uploads` lên remote Engine không? **Không.** Source bind mount thuộc filesystem mà daemon có thể truy cập; cần remote path hợp lệ hoặc chuyển sang named volume/dịch vụ lưu trữ phù hợp.

**Câu 5:** Remote Compose publish `127.0.0.1:18080:8080`. Vì sao `curl http://127.0.0.1:18080` trên laptop thất bại? **Vì port được bind tại loopback của remote Docker host**, không phải loopback laptop. Dùng kênh truy cập được phê duyệt như SSH tunnel nếu có nhu cầu.

**Câu 6:** Chạy `docker context rm qa-ssh` có dừng container ở máy QA không? **Không.** Lệnh chỉ xóa metadata context ở client; remote stack vẫn có vòng đời riêng.

**Câu 7:** Tại sao `docker compose config --quiet` PASS vẫn chưa đủ để chạy `up` an toàn? **Vì lệnh này xác nhận model hợp lệ, không xác minh danh tính Docker daemon, quyền truy cập, external volumes hay endpoint ứng dụng đang trỏ tới production.**

**Câu 8:** Khi dùng SSH context, tại sao không nên tắt `StrictHostKeyChecking` để tăng tính tiện lợi? **Vì có thể mất kiểm chứng danh tính SSH server**, làm tăng nguy cơ kết nối nhầm host hoặc bị chuyển hướng kết nối.

**Câu 9:** Một pipeline đã kiểm tra tên context `qa`, nhưng giá trị `DOCKER_HOST` không được kiểm soát. Rủi ro là gì? **Docker endpoint hiệu lực có thể không giống thứ người viết script tưởng**, tùy nguồn cấu hình/cờ; dùng flag context tường minh và guard kiểm tra override, endpoint/daemon ID.

**Câu 10:** Sau `docker --context qa-ssh compose down`, project không còn xuất hiện nhưng named volume vẫn tồn tại. Điều này có bình thường không? **Có.** `down` mặc định không xóa named volume; mọi lệnh inspect/xóa volume cần nhắm đúng daemon và project, không tự suy dữ liệu đã mất.

**Kết luận:** Quản lý Docker context từ xa không dừng ở việc đặt tên `dev`, `qa` hay `prod`; việc quan trọng nhất là **xác minh chính xác Docker daemon nào sẽ nhận lệnh**. Hãy dùng `docker --context ...` tường minh, đối chiếu endpoint/SSH identity/daemon ID với inventory đáng tin, sau đó kiểm tra Compose project, đường dẫn mount, volume, ports, secrets và kết quả chạy thực trên **máy đích**. Phân biệt filesystem phía client với tài nguyên phía daemon và giữ cleanup đúng phạm vi sẽ giúp môi trường phát triển, QA và CI có thể tái tạo mà không vô tình thay đổi hoặc xóa dữ liệu của môi trường thật.
