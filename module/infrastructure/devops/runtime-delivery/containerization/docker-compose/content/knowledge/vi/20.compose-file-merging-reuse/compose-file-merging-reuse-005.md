# Sử dụng extension field và YAML anchor cho phần cấu hình lặp

Một Docker Compose stack có thể có nhiều service đều dùng cùng image nền, chính sách restart, healthcheck, nhãn quản lý, network hoặc biến môi trường. Nếu chép nguyên các khối cấu hình từ `api` sang `worker` và `scheduler`, việc đổi một giá trị chung dễ bị sót một nơi. Docker Compose hỗ trợ **extension field bắt đầu bằng `x-`**, còn cú pháp YAML có **anchor (`&`), alias (`*`) và phép ghép mapping (`<<`)**. Kết hợp đúng những cơ chế này giúp giảm lặp nhưng vẫn giữ một file Compose dễ đọc, dễ kiểm chứng.

Điều cần nhớ: **`x-*` là nơi đặt dữ liệu mở rộng mà Compose không coi là trường cấu hình chuẩn; `&anchor` và `*alias` là cơ chế tham chiếu của YAML; `<<: *anchor` ghép các khóa của một mapping ở cấp hiện tại.** Chúng không phải ngôn ngữ lập trình, không tạo template động tùy ý và không đồng nghĩa với việc ghép nhiều file Compose bằng `-f`. Nếu hiểu sai, bạn có thể âm thầm làm mất biến môi trường, nhân đôi port hoặc cấp nhầm secrets.

Bài thuộc chương **Ghép và tái sử dụng cấu hình** của module **DEVOPS_DOCKER_COMPOSE**. Ta sẽ soạn một lab gồm hai service Alpine sử dụng chung phần cấu hình nền, nhãn và biến môi trường, kiểm chứng cấu hình hiệu lực và môi trường container, sau đó phân tích các giới hạn khi tái sử dụng network, volume, secrets, build và cấu hình đa môi trường trong stack phát triển hoặc kiểm thử tích hợp có thể tái tạo.

## 1. Ba cơ chế dễ nhầm: `x-*`, YAML anchor và Compose merge

### Extension field của Compose: `x-*`

Compose Specification cho phép những khóa bắt đầu bằng `x-` làm **extension fields**, ví dụ:

```yaml
x-team-metadata:
  owner: platform
  cost_center: training

services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
```

Khối `x-team-metadata` chỉ là metadata mở rộng; bản thân nó **không** khiến container `api` nhận biến môi trường `owner` hay nhãn `cost_center`. Docker Compose không thực thi nội dung này như một service, network hoặc volume. Một số công cụ có thể dùng extension fields theo quy ước riêng, nhưng không được mặc định rằng Docker Compose sẽ tự áp dụng chúng.

Extension fields cũng có thể chứa các khối cấu hình dự định dùng lại bằng YAML alias:

```yaml
x-defaults: &defaults
  image: alpine:3.20
  restart: "no"

services:
  api:
    <<: *defaults
    command: ["sh", "-c", "sleep 3600"]
```

Trong ví dụ này, **YAML merge** mới là thao tác đưa `image` và `restart` vào định nghĩa service. Nếu bỏ `<<: *defaults`, `x-defaults` không tự có tác dụng lên `api`.

### Anchor, alias và merge key là cú pháp YAML

| Ký hiệu | Vai trò | Ví dụ |
| --- | --- | --- |
| `&common` | Đặt **anchor** cho một node YAML | `x-common: &common` |
| `*common` | **Alias** tham chiếu node đã được đánh dấu | `environment: *common` |
| `<<: *common` | **Ghép mapping** đã được đánh dấu vào mapping hiện tại | `services.api: { <<: *common, ... }` |
| `x-common` | **Extension field** của Compose, dùng làm nơi đặt nội dung không thuộc schema chuẩn | `x-common: &common` |

Một alias dùng trực tiếp cho cả giá trị và một merge key không phải hai cách viết tương đương:

```yaml
x-env: &shared_env
  APP_ENV: integration
  LOG_LEVEL: info

services:
  api:
    image: alpine:3.20
    environment: *shared_env
```

Ở đây `environment` chính là mapping được alias trỏ tới. Ngược lại:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      <<: *shared_env
      LOG_LEVEL: debug
```

Phép merge cho phép thêm hoặc **ghi đè khóa cụ thể** tại mapping mới: `APP_ENV` giữ giá trị `integration`, `LOG_LEVEL` của `api` trở thành `debug`.

### Compose ghép nhiều file là bước khác

Khi chạy `docker compose -f compose.yaml -f compose.dev.yaml config`, Compose đọc từng YAML file, xử lý nội suy và ghép **mô hình Compose** theo quy tắc của Compose Specification. Đó không phải phép `<<` của YAML. Hai cơ chế này có thứ tự xử lý và quy tắc merge khác nhau; phần 8 sẽ giải thích bằng ví dụ.

```text
compose.yaml
  ├─ YAML parser: &anchor, *alias, <<
  └─ Compose interpolation/model
                                ┐
compose.dev.yaml                ├─ Compose merge (-f theo thứ tự)
  ├─ YAML parser riêng          │
  └─ Compose interpolation/model┘
                 │
                 ▼
          docker compose config
           (mô hình hiệu lực)
                 │
                 ▼
          build / up / run
```

## 2. Cách viết khối dùng chung có thể kiểm chứng

Giả sử hai service đều cần image Alpine, một network chung và cùng chính sách healthcheck. Ta có thể khai báo **một mapping nền**:

```yaml
x-service-base: &service_base
  image: alpine:3.20
  restart: "no"
  networks:
    - backend
  command: ["sh", "-c", "while :; do sleep 60; done"]

services:
  api:
    <<: *service_base

  worker:
    <<: *service_base

networks:
  backend: {}
```

Hai service đều nhận các khóa `image`, `restart`, `networks`, `command` từ mapping `service_base`. Trong mô hình cuối cùng, chúng là hai service độc lập, có container riêng, không phải “hai tên của cùng một container”.

Bạn có thể đặt giá trị riêng ngay sau merge key:

```yaml
services:
  api:
    <<: *service_base
    command: ["sh", "-c", "echo API; exec sleep 3600"]

  worker:
    <<: *service_base
    command: ["sh", "-c", "echo WORKER; exec sleep 3600"]
```

Khóa `command` được chỉ định **tường minh** trong từng service ghi đè `command` được merge từ `service_base`. Việc chỉ định lại một khóa scalar/sequence ở cùng cấp không có nghĩa Compose giữ cả hai lệnh rồi chạy nối tiếp.

### Có thể anchor bất kỳ node YAML phù hợp, không chỉ service

```yaml
x-common-labels: &common_labels
  org.example.team: devops
  org.example.purpose: integration-test

x-common-env: &common_env
  APP_ENV: integration
  RETRY_LIMIT: "3"

services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    labels:
      <<: *common_labels
      org.example.role: api
    environment:
      <<: *common_env
      SERVICE_ROLE: api
```

Nhãn và biến môi trường được merge ở **đúng mapping con của chúng**. Ví dụ này không chỉ giúp giảm lặp mà còn làm rõ ranh giới: mỗi service có tên `SERVICE_ROLE` và `org.example.role` riêng, trong khi giữ các trường dùng chung.

Các tên bắt đầu bằng `x-` chỉ là quy ước cho extension fields; tên anchor phía sau `&` là tên định danh **trong YAML document**. Không có yêu cầu chúng phải giống nhau: `x-common-env: &shared_runtime` cũng hợp lệ, và alias cần viết `*shared_runtime`.

## 3. Cẩn thận: YAML `<<` chỉ merge mapping nông

Đây là lỗi thực tế quan trọng nhất khi dùng anchor. Xét phần nền:

```yaml
x-base: &base
  image: alpine:3.20
  environment:
    APP_ENV: integration
    LOG_LEVEL: info
    RETRY_LIMIT: "3"
```

Nếu service viết:

```yaml
services:
  api:
    <<: *base
    environment:
      LOG_LEVEL: debug
```

thì **toàn bộ giá trị mapping `environment` từ `base` đã bị ghi đè** ở cấp service bởi mapping `environment` mới. Kết quả của phép **YAML merge** trong cùng file là:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      LOG_LEVEL: debug
```

`APP_ENV` và `RETRY_LIMIT` không còn trong mapping `environment` của service. Nó không tự merge sâu vào các khóa con. Đây là một lỗi nguy hiểm nếu service bị mất biến kết nối database, cấu hình timeout hoặc cờ bảo mật mà tác giả tưởng vẫn được kế thừa.

### Cách đúng: anchor cả mapping con

```yaml
x-base-env: &base_env
  APP_ENV: integration
  LOG_LEVEL: info
  RETRY_LIMIT: "3"

x-base-service: &base_service
  image: alpine:3.20
  command: ["sh", "-c", "sleep 3600"]

services:
  api:
    <<: *base_service
    environment:
      <<: *base_env
      LOG_LEVEL: debug

  worker:
    <<: *base_service
    environment:
      <<: *base_env
      SERVICE_ROLE: worker
```

Khi đó, phép merge ở mapping `environment` của `api` cho kết quả gồm `APP_ENV=integration`, `RETRY_LIMIT=3` và `LOG_LEVEL=debug`. `worker` nhận `LOG_LEVEL=info` theo mặc định. Hãy **đặt anchor ở cấp dự kiến tùy chỉnh**, không chỉ anchor toàn bộ service.

| Tình huống | Hành vi của YAML merge | Cách thiết kế |
| --- | --- | --- |
| Service ghi lại `image` sau `<<: *base` | `image` của service thắng | Chấp nhận được nếu cố ý đổi image. |
| Service khai báo lại `environment` sau `<<: *base` | Cả mapping `environment` từ base bị thay | Anchor mapping `environment` riêng rồi merge bên trong. |
| Service khai báo lại `healthcheck` | Cả object `healthcheck` ở base bị thay | Dùng healthcheck riêng hoặc anchor mapping con nếu phù hợp. |
| Service khai báo lại `volumes` | Danh sách volume mới thay danh sách trong base **ở bước YAML merge** | Khai báo danh sách đầy đủ hoặc tổ chức khác; không trông chờ tự nối. |
| Service khai báo lại `ports` | Danh sách cũ bị thay ở bước YAML merge | Xem lại host port và cổng nội bộ để tránh xung đột. |

### Alias danh sách không hỗ trợ “thêm phần tử” bằng `<<`

`<<` dành cho **mapping**, không phải thao tác nối sequence. Ví dụ:

```yaml
x-common-networks: &common_networks
  - backend
  - telemetry

services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    networks: *common_networks

networks:
  backend: {}
  telemetry: {}
```

`networks: *common_networks` hợp lệ vì nó dùng lại toàn bộ danh sách. Nhưng không thể viết `networks: [*common_networks, edge]` để có một danh sách phẳng ba phần tử: kết quả YAML là **danh sách lồng danh sách**, không đúng kiểu trường `networks` của Compose. Nếu cần biến thể danh sách, thường nên viết danh sách riêng hoặc dùng nhiều Compose file theo quy tắc merge được kiểm chứng; đừng tự tạo syntax nối list không được hỗ trợ.

## 4. Phòng lab: hai service kế thừa image, network, healthcheck và nhãn

Lab dùng một file `compose.yaml`, image `alpine:3.20` và hai service `api`, `worker`. Không cần Dockerfile, volume, secrets hay cổng publish ra host. Hãy dùng Docker Engine/Docker Desktop và Docker Compose V2 trên một Docker context dành cho thực hành; nếu chưa có image Alpine, Docker có thể cần pull.

Tạo thư mục riêng `anchors-lab`, rồi lưu nội dung dưới đây vào **`compose.yaml`**:

```yaml
x-common-env: &common_env
  APP_ENV: integration
  LOG_LEVEL: info
  RETRY_LIMIT: "3"

x-common-labels: &common_labels
  org.example.team: devops
  org.example.purpose: anchors-lab

x-service-base: &service_base
  image: alpine:3.20
  command: ["sh", "-c", "while :; do sleep 60; done"]
  restart: "no"
  networks:
    - backend
  healthcheck:
    test: ["CMD-SHELL", "test -n \"$$APP_ENV\""]
    interval: 5s
    timeout: 3s
    retries: 5

services:
  api:
    <<: *service_base
    environment:
      <<: *common_env
      LOG_LEVEL: debug
      SERVICE_ROLE: api
    labels:
      <<: *common_labels
      org.example.role: api

  worker:
    <<: *service_base
    environment:
      <<: *common_env
      SERVICE_ROLE: worker
    labels:
      <<: *common_labels
      org.example.role: worker

networks:
  backend: {}
```

Các khối mở rộng được **đặt trước nơi sử dụng anchor** vì alias phải tham chiếu tới anchor đã được YAML parser biết trong cùng document.

Ba anchor có ba nhiệm vụ rõ ràng:

1. `&common_env`: giá trị env dùng chung. `api` ghi đè `LOG_LEVEL` ở **cấp env**, còn `worker` không ghi đè.
2. `&common_labels`: hai nhãn chung được thêm vào mỗi service; `org.example.role` là nhãn riêng.
3. `&service_base`: image, command, restart policy, network và healthcheck dùng chung. Nó không chứa env để tránh việc override mapping nông khiến mất các khóa mặc định.

Healthcheck minh họa dùng `$$APP_ENV`, để Compose giữ ký tự `$` cho shell trong container. Vì healthcheck chỉ kiểm tra biến có tồn tại, kết quả healthy **không bảo đảm một API thực sự sẵn sàng**. Với ứng dụng thật, cần kiểm tra endpoint hoặc dependency tương ứng.

### Bước 1 — Xem cấu hình hiệu lực, chưa tạo container

Từ thư mục chứa `compose.yaml`:

```bash
docker compose version
docker context show
docker compose -p anchors-lab -f compose.yaml config --quiet
docker compose -p anchors-lab -f compose.yaml config --services
docker compose -p anchors-lab -f compose.yaml config
```

Ở output `config`, hãy kiểm tra **phần service đã mở rộng**, thay vì trông chờ một thứ tự hiển thị cố định:

| Khóa hiệu lực | `api` | `worker` |
| --- | --- | --- |
| `image` | `alpine:3.20` | `alpine:3.20` |
| `environment.APP_ENV` | `integration` | `integration` |
| `environment.LOG_LEVEL` | `debug` | `info` |
| `environment.RETRY_LIMIT` | `"3"` | `"3"` |
| `environment.SERVICE_ROLE` | `api` | `worker` |
| `labels.org.example.team` | `devops` | `devops` |
| `labels.org.example.role` | `api` | `worker` |
| `networks` | `backend` | `backend` |

Compose có thể chuẩn hóa giá trị, đường dẫn và tên network/project trong output. Một số phiên bản CLI cũng có thể hiển thị metadata extension; điều quan trọng là **các service cuối cùng có đúng các trường được kế thừa**. `config --quiet` chỉ kiểm tra mô hình hợp lệ, không chứng minh container chạy đúng.

### Bước 2 — Tạo hai service

```bash
docker compose -p anchors-lab -f compose.yaml up -d
docker compose -p anchors-lab -f compose.yaml ps
```

Kỳ vọng có hai container service `api` và `worker`, cùng thuộc network project nhưng có container ID khác nhau. Healthcheck sẽ báo healthy khi tiến trình nhận `APP_ENV` không rỗng. Không có host port nào được publish, nên không cần dùng `curl localhost:...` để kiểm chứng lab này.

### Bước 3 — Đọc môi trường runtime và nhãn

```bash
docker compose -p anchors-lab -f compose.yaml exec -T api \
  printenv APP_ENV LOG_LEVEL RETRY_LIMIT SERVICE_ROLE

docker compose -p anchors-lab -f compose.yaml exec -T worker \
  printenv APP_ENV LOG_LEVEL RETRY_LIMIT SERVICE_ROLE
```

Kết quả dự kiến của `api`:

```text
integration
debug
3
api
```

Kết quả dự kiến của `worker`:

```text
integration
info
3
worker
```

Đọc nhãn thực tế bằng Docker Engine:

```bash
docker compose -p anchors-lab -f compose.yaml ps -q api
docker compose -p anchors-lab -f compose.yaml ps -q worker
```

Lấy ID thực ở hai lệnh trên, sau đó thay vào lệnh kiểm tra nhãn cho từng container:

```bash
docker inspect CONTAINER_ID \
  --format '{{json .Config.Labels}}'
```

`CONTAINER_ID` là placeholder, không phải tên container. Trong output cần có hai nhãn chung và một nhãn `org.example.role` tương ứng, ngoài các nhãn nội bộ do Compose tự thêm. Điều này xác nhận alias/merge đã tạo ra **trường container thật**, chứ không chỉ giảm số dòng YAML.

### Bước 4 — Kiểm tra thay đổi riêng của một service

Sửa **duy nhất** giá trị `LOG_LEVEL` của service `api` từ `debug` thành `trace`, giữ nguyên `x-common-env` và `worker`:

```yaml
services:
  api:
    <<: *service_base
    environment:
      <<: *common_env
      LOG_LEVEL: trace
      SERVICE_ROLE: api
```

Đây là **đoạn trích phần cần sửa trong file lab**, không phải một tệp Compose độc lập. Sau khi sửa:

```bash
docker compose -p anchors-lab -f compose.yaml config --quiet
docker compose -p anchors-lab -f compose.yaml up -d api
docker compose -p anchors-lab -f compose.yaml exec -T api printenv LOG_LEVEL
docker compose -p anchors-lab -f compose.yaml exec -T worker printenv LOG_LEVEL
```

`api` dự kiến in `trace`, còn `worker` in `info`. Compose có thể recreate service `api` khi cấu hình môi trường hiệu lực đổi; `docker compose restart api` đơn thuần không nạp lại biến môi trường mới của container. Việc sửa phần riêng ở `api` không cần làm thay `worker` nếu cấu hình hiệu lực của worker không đổi.

### Bước 5 — Dọn lab

```bash
docker compose -p anchors-lab -f compose.yaml down
```

Lệnh `down` dừng/xóa container và network do project tạo. Lab này không có named volume nên không cần thêm tùy chọn xóa dữ liệu. Trong stack thật, `down --volumes` có thể xóa dữ liệu managed volume, **không dùng chỉ để sửa lỗi anchor**.

## 5. Sai lầm phổ biến: tái sử dụng cả những trường phải riêng biệt

Một khối chung không nên chứa mọi thứ chỉ vì nhiều service đang có cấu hình giống nhau hôm nay. Đặc biệt, có những trường **không nên lặp nguyên xi**:

| Trường | Nguy cơ khi copy bằng anchor | Gợi ý |
| --- | --- | --- |
| `ports` | Hai service cùng publish `127.0.0.1:8080:80` trên cùng host → xung đột | Dùng service-specific host port; hoặc chỉ proxy publish cổng. |
| `container_name` | Tên container tĩnh bị trùng, cản trở scale và cô lập project | Thường bỏ `container_name`, để Compose tự đặt tên. |
| `volumes` trỏ cùng named volume | Hai service có thể cùng ghi vào một nơi ngoài ý muốn; dữ liệu bị trộn | Chỉ chia sẻ volume khi đã thiết kế truy cập đồng thời, backup, quyền và locking. |
| `secrets` | Cấp thừa secret cho service không cần | Khai báo grant riêng từng service, theo least privilege. |
| `configs` | Cấp file cấu hình riêng tư hoặc không phù hợp cho mọi container | Cấp theo vai trò và validate đường dẫn đích. |
| `healthcheck` | Một endpoint/command chung có thể không phản ánh readiness của mọi app | Chia sẻ chỉ khi cùng giao thức và tiêu chí đúng. |
| `depends_on` | Sao chép dependency không có thật có thể gây thứ tự chờ thừa hoặc vòng phụ thuộc | Vẽ DAG theo nhu cầu thật, không copy mặc định. |
| `build` / `image` | Tất cả service vô tình build cùng context hoặc gắn trùng image tag | Khai báo source/tag theo service; chỉ gom những option thật sự giống nhau. |
| `environment` | Chép URL, role, credential hay feature flag sai môi trường | Dùng anchor mapping chung tối thiểu và ghi đè giá trị riêng. |

Ví dụ **không nên dùng**:

```yaml
x-bad-base: &bad_base
  image: nginx:stable-alpine
  container_name: fixed-web
  ports:
    - "127.0.0.1:8080:80"

services:
  web_a:
    <<: *bad_base
  web_b:
    <<: *bad_base
```

Hai service có cùng `container_name` và cố publish cùng một host port. Đổi tên `web_b` không giải quyết việc hai container tranh tài nguyên. Hãy bỏ các trường có phạm vi singleton khỏi base và cấu hình riêng ở từng service; tốt hơn, khi cần một địa chỉ truy cập cho nhiều backend, sử dụng reverse proxy và network chung.

### Không coi extension fields là cơ chế bảo mật

Một khối `x-common-secrets` chứa giá trị password vẫn là **plaintext trong Compose file**. Anchor không mã hóa, không che giá trị khỏi người đọc file, và `docker compose config` có thể làm lộ dữ liệu sau nội suy. Nếu service cần secret, dùng cơ chế `secrets`/secret store phù hợp, giới hạn service được cấp và bảo vệ nguồn secret trên host/CI.

Tương tự, `x-common-env` không tự đưa biến vào container: chỉ khi service dùng alias/merge phù hợp và Compose tạo container từ cấu hình hiệu lực, biến đó mới có mặt trong runtime.

## 6. Dùng anchor với biến nội suy, dấu nháy và giá trị có kiểu

Anchor hoạt động ở **lớp YAML**, còn `${VAR}` và `$$` là cú pháp của **Compose interpolation**. Có thể kết hợp, nhưng nên kiểm tra từng lớp.

```yaml
x-common-env: &common_env
  APP_ENV: "${APP_ENV:-development}"
  HTTP_TIMEOUT: "${HTTP_TIMEOUT:-15}"
  MESSAGE: "Cost is $$5"

services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    environment:
      <<: *common_env
      SERVICE_ROLE: api
```

Sau nội suy, `APP_ENV` lấy giá trị CLI/`.env` hoặc mặc định `development`; `HTTP_TIMEOUT` được giữ dạng chuỗi; `MESSAGE` chứa ký tự `$` nguyên văn. Anchor không quyết định nguồn biến nội suy và không tạo quy tắc ưu tiên mới.

Một số lưu ý:

- **`.env` không tự động trở thành runtime environment.** Nó cung cấp giá trị cho phép nội suy trong Compose; các biến phải được tham chiếu trong `environment`/cơ chế thích hợp để vào container.
- **Dùng `$$` nếu muốn giữ literal `$` trong giá trị Compose YAML.** Đặc biệt quan trọng khi command dạng `sh -c` cần nội suy biến **bên trong container** thay vì trên máy chạy CLI.
- **Quote chuỗi dễ bị YAML hiểu thành kiểu khác**, ví dụ `"3"`, `"false"` hoặc giá trị chứa `:` và `#`. Với biến môi trường container, dùng giá trị chuỗi tường minh để tránh kiểu boolean/integer không mong muốn.
- **`&` và `*` là ký hiệu YAML khi đứng ở vị trí cú pháp**, không phải cách nối chuỗi tùy ý. Không thể coi `image: "myapp:*tag"` là tham chiếu anchor; đó là một chuỗi literal.
- **Không dùng YAML alias như tham số runtime**. Một anchor được giải quyết khi parse tệp, không thay đổi động khi container đang chạy.

Ví dụ, muốn một khối chỉ dùng khi bật chế độ test, bạn cần cấu hình Compose profiles/multi-file có chủ đích; đặt `x-test: &test` trong YAML không tự bật hoặc tắt môi trường kiểm thử.

## 7. Tái sử dụng có giới hạn: list, mapping, YAML scope và kiểm chứng

### Alias không băng qua file hoặc YAML document khác

Anchor có **phạm vi trong một YAML document**. Giả sử `compose.yaml` khai báo `x-base: &base`, còn `compose.dev.yaml` chỉ viết:

```yaml
# compose.dev.yaml — PHẢN VÍ DỤ: *base không được định nghĩa trong file này
services:
  api:
    <<: *base
```

Cho dù bạn chạy `docker compose -f compose.yaml -f compose.dev.yaml config`, YAML parser xử lý từng file riêng, nên alias trong `compose.dev.yaml` **không tìm thấy `&base` ở file còn lại**. Lỗi alias chưa định nghĩa là lỗi YAML, không thể sửa bằng thay thứ tự `-f` nếu file vẫn không tự có anchor.

Để chia sẻ cấu hình giữa nhiều file, có thể chọn:

1. Đưa phần anchor và các chỗ tham chiếu vào **cùng file**.
2. Để file override khai báo **giá trị tường minh**, rồi dùng cơ chế ghép `-f` của Compose.
3. Dùng các tính năng Compose như `extends` hoặc `include` khi có nhu cầu phù hợp và phiên bản CLI hỗ trợ, đồng thời kiểm tra quy tắc đường dẫn/tài nguyên đi kèm.

YAML alias cũng không cần tạo một “object mutable dùng chung” ở runtime. Sau parse, Compose tạo mô hình cấu hình service; không có chuyện service `api` tự đổi nhãn của `worker` vì cả hai trỏ tới cùng anchor khi chạy.

### Nhiều mapping trong `<<`

YAML cho phép merge nhiều mapping bằng một chuỗi alias, ví dụ:

```yaml
x-runtime: &runtime
  restart: "no"
  image: alpine:3.20

x-network: &network
  networks:
    - backend

services:
  api:
    <<: [*runtime, *network]
    command: ["sh", "-c", "sleep 3600"]

networks:
  backend: {}
```

Ví dụ này không có khóa trùng giữa hai mapping, nên dễ dự đoán. Nếu nhiều mapping cùng khai báo `image` hay `environment`, quy tắc ưu tiên giữa các mapping của YAML merge có thể gây bất ngờ. Để dễ review, **tránh chồng khóa trong danh sách anchor**; ưu tiên ghi đè một cách tường minh ở service và xác minh kết quả bằng `docker compose config`.

### Đừng biến file Compose thành hệ thống template khó đọc

Một số cấu hình có thể giảm được nhiều dòng bằng hàng chục alias, nhưng lại khó theo dấu mỗi service thực sự nhận trường nào. Một nguyên tắc thực tế:

- Tạo anchor cho những nhóm **ổn định và giống nhau có ý nghĩa**, ví dụ labels chung hoặc cài đặt logging.
- Đặt tên `x-*` và `&anchor` theo mục đích, chẳng hạn `x-default-healthcheck`, `&common_labels`, tránh `x-1` hoặc `&a`.
- Giữ các trường quyết định **danh tính, quyền truy cập và tài nguyên độc quyền** ở từng service.
- Với nhóm mapping có nhu cầu override từng khóa, anchor riêng **bản đồ con** thay vì chỉ merge cả service.
- Không trộn quá nhiều lớp anchor lồng nhau nếu không có kiểm thử output sau khi chuẩn hóa.

## 8. Phân biệt YAML `<<` với ghép nhiều Compose file `-f`

Đây là khác biệt lớn cần biết khi dựng cấu hình dev, integration và CI.

### YAML merge trong một file: thay mapping con

Ví dụ:

```yaml
x-base: &base
  image: alpine:3.20
  environment:
    APP_ENV: integration
    LOG_LEVEL: info

services:
  api:
    <<: *base
    environment:
      LOG_LEVEL: debug
```

Kết quả YAML của `api.environment` chỉ có `LOG_LEVEL`, vì merge `<<` chỉ ở cấp khóa `image`/`environment`. `APP_ENV` từ mapping con ban đầu bị ghi đè.

### Compose merge giữa các file: quy tắc riêng cho mô hình Compose

Giả sử file nền `compose.yaml` có:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    environment:
      APP_ENV: integration
      LOG_LEVEL: info
```

File `compose.dev.yaml` có:

```yaml
services:
  api:
    environment:
      LOG_LEVEL: debug
```

Chạy:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config
```

Trong mô hình Compose hiệu lực, `api` giữ `APP_ENV=integration` và có `LOG_LEVEL=debug`, vì **Compose merge các mapping môi trường của cùng service theo khóa**. Đây là quy tắc Compose khi ghép file, **khác** hành vi ghi đè mapping con của YAML `<<` trong ví dụ trước.

**Đoạn hai tệp này là ví dụ riêng**, không phải tệp `compose.dev.yaml` đã có sẵn trong lab phần 4. Nếu muốn chạy các lệnh này, hãy tạo đúng hai tệp với nội dung ví dụ trong một thư mục riêng.

Một số quy tắc khác của Compose multi-file merge:

| Loại trường | Cần hiểu khi ghép `-f` |
| --- | --- |
| Scalar như `image`, `restart` | Giá trị tệp phía sau có thể thay giá trị cùng khóa của tệp phía trước. |
| Mapping như `environment`, `labels` | Các khóa có thể được merge; khóa trùng do tệp phía sau quyết định. |
| Sequence thông thường | Có thể được ghép thêm phần tử theo quy tắc Compose, không mặc định thay nguyên list như YAML `<<`. |
| `ports`, `volumes` và một số resource list | Có quy tắc riêng để nhận diện phần tử dựa trên đích/khóa duy nhất; không suy từ việc “có danh sách” rằng chắc chắn nối hay ghi đè hết. |
| `command`, `entrypoint`, `healthcheck.test` | Có ngữ nghĩa thay thế đặc biệt khi override; không cộng hai lệnh thành một. |

Vì những quy tắc này, **không kết luận chỉ từ vài dòng override**. Luôn chạy `docker compose -f ... config` với **đúng thứ tự file** và nguồn biến môi trường sẽ dùng khi deploy.

Thứ tự file rất quan trọng: các file `-f` sau có thể override giá trị file trước. Với nhiều file, đường dẫn tương đối thường được giải quyết theo thư mục của **file Compose đầu tiên**, hoặc thư mục project được chọn bằng `--project-directory`. Không để ví dụ lab dựa vào đường dẫn tương đối rồi chuyển sang CI với vị trí làm việc khác mà không kiểm tra output `config`.

### `extends` và `include` không phải alias liên file

Một số dự án cần tái sử dụng định nghĩa service từ file khác. Compose có cơ chế `extends` để kế thừa/ghép service và `include` để đưa thêm mô hình Compose vào project theo tính năng/phiên bản tương ứng. Chúng có thể giúp tách mô-đun, nhưng **không biến YAML alias thành tham chiếu liên file**. Chúng còn có quy tắc riêng đối với tên service, network, volume, đường dẫn và xung đột tài nguyên. Bài này tập trung vào `x-*` và YAML anchor trong một file; chỉ chọn `extends`/`include` khi có nhu cầu rõ ràng, kiểm tra phiên bản CLI và cấu hình hiệu lực sau cùng.

## 9. Trường hợp thực tế: giảm lặp mà không làm mất quyền cô lập

### Chia sẻ logging/healthcheck đúng phạm vi

Ví dụ hai HTTP service cùng expose endpoint `/health` trên **cùng cổng container 8080** và đều có `wget` bên trong image:

```yaml
x-http-health: &http_health
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8080/health || exit 1"]
  interval: 10s
  timeout: 3s
  retries: 5

services:
  api:
    image: example/api:1.0
    healthcheck: *http_health

  admin:
    image: example/admin:1.0
    healthcheck: *http_health
```

Đây là **mẫu kiến trúc**, không phải lab chạy được nếu chưa có các image. Nó chỉ đúng khi cả hai ứng dụng đều có `wget`, cùng endpoint/cổng và cùng ngữ nghĩa readiness. Nếu một service dùng healthcheck khác, hãy khai báo riêng thay vì copy nhầm healthcheck làm container `unhealthy` hoặc tạo cảm giác khỏe giả.

### Chia sẻ biến môi trường công khai, không chia sẻ secret ngoài ý muốn

```yaml
x-common-environment: &common_environment
  LOG_FORMAT: json
  APP_ENV: integration

services:
  api:
    image: example/api:1.0
    environment:
      <<: *common_environment
      DATABASE_HOST: db

  worker:
    image: example/worker:1.0
    environment:
      <<: *common_environment
      QUEUE_HOST: queue
```

Cả hai nhận `LOG_FORMAT` và `APP_ENV`; chỉ `api` nhận `DATABASE_HOST`, chỉ `worker` nhận `QUEUE_HOST`. Các tài nguyên `db` hoặc `queue` cần được khai báo/kết nối thật trong stack đầy đủ; đoạn này minh họa mapping môi trường, không phải Compose file hoàn chỉnh để triển khai.

Nếu API cần secret đọc từ `/run/secrets/db_password`, hãy cấp secret riêng cho API ở `services.api.secrets` và khai báo ở top-level `secrets`, thay vì cất mật khẩu trong `x-common-environment`. Tương tự, file configs của worker phải được cấp theo service, không phải gắn cho mọi container chỉ vì nó có chung anchor base.

## 10. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `found undefined alias` hoặc lỗi parser tương tự | Dùng `*base` trước `&base`, viết sai tên, hoặc tham chiếu anchor từ file khác | Đặt anchor trước alias **trong cùng YAML document**; không vượt qua ranh giới `-f`. |
| `mapping values are not allowed` hoặc YAML parse error | Sai thụt lề, `:`/`#`/dấu nháy chưa escape đúng | Kiểm tra YAML và `docker compose config --quiet`. |
| Service không nhận trường của `x-base` | Khai báo extension field nhưng quên `<<: *base` hoặc alias ở cấp sai | Dùng alias/merge tại mapping service cần nhận; xem `config`. |
| `APP_ENV` mất khi override `LOG_LEVEL` | YAML `<<` chỉ merge nông; mapping `environment` bị thay cả khối | Anchor `environment` riêng, thêm `<<: *common_env` vào mapping con. |
| Danh sách `networks` hoặc `volumes` có cấu trúc lồng bất thường | Cố thêm phần tử list bằng `[*list, item]` | Viết danh sách phẳng đúng schema hoặc dùng cơ chế Compose merge phù hợp. |
| Hai service đụng cùng host port | Anchor base chứa `ports` cố định | Đặt host port riêng ở từng service hoặc publish chỉ từ reverse proxy. |
| `container_name` bị trùng | Anchor chứa tên container tĩnh | Bỏ tên tĩnh, để Compose tự quản lý. |
| Mỗi service đều có secret không cần thiết | Copy `secrets` vào base chung | Cấp secrets/configs theo nhu cầu từng service. |
| `worker` bị `unhealthy` dù chạy bình thường | Healthcheck được tái sử dụng từ API nhưng không đúng với worker | Tách healthcheck hoặc dùng kiểm tra phù hợp với worker. |
| Hai service cùng ghi vào một named volume | `volumes` dùng lại qua alias mà chưa thiết kế chia sẻ | Tách volume hoặc quy định locking/quyền/backup. |
| Thay thứ tự `-f` làm env khác | Compose merge ưu tiên tệp phía sau, không phải YAML anchor precedence | Kiểm tra thứ tự file và output `config` hiệu lực. |
| Lệnh chạy local ổn nhưng CI fail | Khác nguồn nội suy, đường dẫn cơ sở, Compose version hoặc profile | Ghi nhận CLI/version/tập file/biến đầu vào; chạy `config --quiet` và smoke test CI. |
| Bí mật xuất hiện trong `docker compose config` | Password/token đặt trong env, extension field hoặc nguồn nội suy | Không log output nhạy cảm; thu hồi secret đã lộ; dùng secret store và least privilege. |

Trình tự chẩn đoán hiệu quả: **YAML parse → alias/merge nông → Compose interpolation → Compose merge nhiều file → `docker compose config` → container/runtime**. Cách này giúp biết vấn đề nằm ở cú pháp, hiệu lực cấu hình hay hành vi ứng dụng, tránh xóa volume hoặc build lại image khi chỉ sai một anchor.

## 11. Checklist áp dụng trong code review và CI

Trước khi chấp nhận một refactor giảm lặp Compose, kiểm tra:

- [ ] Các khóa bắt đầu bằng `x-` là extension fields; không dựa vào chúng để tự động cấu hình service khi chưa có alias/merge.
- [ ] Mọi `*alias` đều trỏ tới `&anchor` đã khai báo trong **cùng YAML document**.
- [ ] Hiểu `<<` merge **mapping nông**, không merge sâu toàn bộ cây cấu hình.
- [ ] Với `environment` và `labels` cần override từng khóa, đã tạo anchor mapping con và dùng `<<` bên trong chúng.
- [ ] Không dùng `<<` với sequence hoặc cố nối list bằng alias tạo danh sách lồng.
- [ ] Không dùng lại host port, `container_name`, named volume hay secrets một cách mù quáng.
- [ ] Mỗi service nhận đúng image, command, healthcheck, network, volume, config và secret theo vai trò.
- [ ] Đã kiểm tra output `docker compose config` của đúng tập `-f`, profile và biến môi trường.
- [ ] Nếu dùng nhiều file, hiểu Compose merge khác YAML merge, thứ tự `-f` và thư mục cơ sở của đường dẫn tương đối.
- [ ] Đã chạy smoke test runtime: service lên, env/labels đúng, healthcheck phản ánh readiness, không có host port ngoài ý muốn.
- [ ] Không in hoặc commit secret trong extension fields hay output `config`; không dùng `down --volumes` để sửa lỗi YAML.

Với các pipeline CI cần tái tạo, một trình tự tối thiểu là:

```bash
docker compose -p anchors-lab -f compose.yaml config --quiet
docker compose -p anchors-lab -f compose.yaml config --services
docker compose -p anchors-lab -f compose.yaml up -d
docker compose -p anchors-lab -f compose.yaml ps
docker compose -p anchors-lab -f compose.yaml down
```

Các lệnh này phù hợp với **lab phần 4** khi đứng trong thư mục chứa `compose.yaml`. Với dự án thật, thay project name, file và lệnh smoke test theo stack; đừng dùng nguyên tên `anchors-lab` để tác động vào một project khác đang chạy trên cùng Docker daemon.

## 12. Câu hỏi tự kiểm tra

**Câu hỏi 1:** Chỉ khai báo `x-common: &common` nhưng không có service nào dùng `*common`. Các service có tự nhận phần cấu hình chung không? **Không.** `x-*` là nơi giữ extension data, không tự copy nội dung vào định nghĩa service.

**Câu hỏi 2:** `x-base` chứa `environment.APP_ENV=integration` và `LOG_LEVEL=info`. Service `api` có `<<: *base` nhưng ghi riêng `environment: {LOG_LEVEL: debug}`. `APP_ENV` còn không? **Không trong phép YAML merge đó.** Mapping `environment` đã bị thay cả; cần anchor mapping môi trường riêng để giữ các khóa mong muốn.

**Câu hỏi 3:** Có thể đặt `&base` ở `compose.yaml` và dùng `*base` trong `compose.dev.yaml` vì chạy `docker compose -f compose.yaml -f compose.dev.yaml` không? **Không.** Hai tệp được parser xử lý riêng; YAML anchor không vượt ranh giới document/file.

**Câu hỏi 4:** Hai service cùng dùng `ports: ["8080:80"]` qua alias. Điều gì có thể xảy ra? **Xung đột bind host port** trên cùng daemon. Chỉ một container thường có thể chiếm cùng bộ địa chỉ IP/protocol/port tại một thời điểm; phải thiết kế cổng riêng hoặc reverse proxy.

**Câu hỏi 5:** Vì sao `docker compose -f base.yaml -f dev.yaml` có thể giữ `APP_ENV` khi `dev.yaml` chỉ đổi `LOG_LEVEL`, nhưng `<<: *base` trong một tệp lại làm mất `APP_ENV` khi service ghi lại `environment`? **Vì Compose merge giữa các file có quy tắc merge mapping theo khóa, còn YAML `<<` chỉ merge ở cấp mapping đang chứa nó.**

**Câu hỏi 6:** Dùng anchor có tự làm secrets an toàn hoặc đảm bảo healthcheck hợp lý cho mọi service không? **Không.** Anchor chỉ giúp tái sử dụng cú pháp; phân quyền secrets và tiêu chí readiness vẫn phải được thiết kế theo từng service.

**Kết luận:** Sử dụng extension fields `x-*` làm nơi giữ fragment, dùng `&anchor`/`*alias` để tham chiếu và `<<` để ghép **mapping ở cấp thích hợp**. Điều quan trọng không phải giảm tối đa số dòng, mà là giữ được cấu hình hiệu lực rõ ràng: những phần thật sự chung được tái sử dụng, những phần riêng của từng service vẫn tường minh, và mọi kết quả đều được kiểm chứng bằng `docker compose config` rồi thử runtime. Khi chuyển sang nhiều file `-f`, phải áp dụng quy tắc merge riêng của Compose, không suy từ YAML anchor.
