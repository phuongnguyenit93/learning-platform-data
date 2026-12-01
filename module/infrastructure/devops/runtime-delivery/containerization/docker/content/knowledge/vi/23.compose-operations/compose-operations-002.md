# Xây dựng lại image và điều kiện tạo lại container

Bạn sửa mã nguồn Java hoặc nội dung trang web, chạy `docker compose restart`, nhưng ứng dụng vẫn dùng phiên bản cũ. Bạn thử `docker compose build`, thấy dòng “build thành công”, rồi mở ứng dụng và vẫn thấy nội dung trước đó. Nguyên nhân thường không phải do Docker “không nhận code” mà là vì **xây dựng image** và **tạo lại container** là hai bước có mục đích khác nhau.

Trong Docker Compose, một image là bản đóng gói để **tạo container**; container đang chạy không tự biến thành một container từ image mới khi bạn build hoặc pull. `docker compose up` mới là thao tác có thể tạo container mới hoặc **đối chiếu container hiện có với cấu hình/image hiện tại** để quyết định giữ nguyên hay tạo lại. `docker compose restart` chỉ dừng rồi khởi động lại container đã có: nó **không nhận lại Dockerfile, image mới hoặc environment/config mới** theo cách recreate.

Bài thuộc chương **Vận hành Compose** của module Docker về Docker Engine, image, container, Dockerfile, BuildKit, Compose, network, volume, giới hạn tài nguyên và vận hành/bảo mật chuỗi cung ứng. Bài tập trung vào câu hỏi cụ thể: **Khi nào cần build image? Khi nào Compose tạo lại container? Làm sao kiểm chứng phiên bản thật đang chạy mà không làm mất dữ liệu?**

Sau bài học, bạn có thể phân biệt `build`, `pull`, `up`, `start`, `restart` và `force-recreate`; xác định ảnh hưởng của build cache, thay đổi Compose config và mount; thực hành v1 → v2; xử lý tình huống môi trường thay đổi nhưng container chưa đổi; và chọn quy trình triển khai có healthcheck, dừng mềm và rollback phù hợp.

## 1. Bốn đối tượng có vòng đời khác nhau

Trước khi dùng lệnh, phải phân biệt:

| Đối tượng | Nó là gì? | Thay đổi nào ảnh hưởng? |
|---|---|---|
| **Mã nguồn / build context** | Dockerfile, file được `COPY`, dependency, build args | Build có thể tạo image mới nếu dữ liệu/lệnh build thay đổi |
| **Image** | Các layer và metadata làm khuôn tạo container; có image ID | Build/pull/tag cập nhật image trong image store; **không thay container hiện có** |
| **Container** | Instance được tạo từ image ID và cấu hình tại thời điểm tạo; có container ID riêng | Recreate tạo **container ID mới** theo image/config mới |
| **Volume / bind mount** | Đường lưu trữ bên ngoài writable layer của container | Có vòng đời riêng; dữ liệu có thể tiếp tục tồn tại khi recreate |

~~~mermaid
flowchart TD
    SRC["Source + Dockerfile<br/>build context"] --> BUILD["docker compose build<br/>hoặc up --build"]
    BUILD --> IMG["Image ID mới hoặc giữ nguyên<br/>tùy kết quả build"]
    REG["Registry: pull image"] --> IMG
    IMG --> UP["docker compose up<br/>đối chiếu image + Compose config"]
    CFG["Compose model đã resolve<br/>ports, environment, volumes, command..."] --> UP
    UP --> CHOICE{"Image hoặc config cần cập nhật?"}
    CHOICE -->|"Không"| KEEP["Giữ container hiện có<br/>có thể start nếu đang dừng"]
    CHOICE -->|"Có"| RECREATE["Dừng/xóa container cũ<br/>tạo instance mới"]
    RECREATE --> NEW["Container ID mới<br/>writable layer mới"]
    VOL["Named volume / bind mount"] <--> NEW
    VOL <--> KEEP
~~~

**Image tag không phải container ID.** Một tag `my-app:dev` có thể được gán cho image ID mới sau build, nhưng container cũ vẫn tham chiếu image ID mà nó được tạo từ trước. Vì vậy, xem mỗi `docker image ls` không đủ để kết luận tiến trình đang chạy đã dùng image mới.

### 1.1. Hai “lần chạy lại” rất khác nhau

- **Restart cùng container**: container ID giữ nguyên; writable layer cũng là của container cũ; process khởi chạy lại từ cấu hình image/container đã được lưu khi tạo.
- **Recreate container**: container ID thay đổi; có writable layer mới; Docker tạo process mới theo image và Compose config hiện tại. Dữ liệu **chỉ nằm trong writable layer cũ** không được tự đưa sang container mới; dữ liệu ở volume/bind mount có thể được giữ nếu vẫn sử dụng đúng nguồn.

**Điểm nhận biết tốt nhất khi học:** ghi lại **container ID, image ID và dữ liệu volume**, sau đó so sánh trước/sau mỗi thao tác. Đừng chỉ dựa vào màn hình Docker Desktop báo `Running`.

## 2. Bảng so sánh các lệnh Compose quan trọng

| Lệnh | Có xây image? | Có thể tạo lại container? | Dùng khi nào? |
|---|---|---|---|
| `docker compose build web` | **Có** cho service buildable | **Không** | Sau khi sửa Dockerfile/build context, tạo image mới |
| `docker compose build --no-cache web` | Có, bỏ cache build thông thường | **Không** | Điều tra cache/ép chạy lại các bước build |
| `docker compose pull web` | Không; kéo image từ registry | **Không** | Đồng bộ image của service dùng registry |
| `docker compose up -d web` | Có thể build/pull theo cấu hình/chính sách khi cần | **Có**, nếu image hoặc cấu hình service thay đổi | Đưa service về trạng thái theo Compose model |
| `docker compose up -d --build web` | **Yêu cầu build trước** khi start | **Có**, theo kết quả image/config | Build và áp dụng service trong một lần thao tác |
| `docker compose up -d --no-build web` | Không build image | Có, theo image/config sẵn có | Đảm bảo không thực hiện local build |
| `docker compose up -d --force-recreate web` | Không tự buộc build mới chỉ vì force | **Có**, kể cả image/config không đổi | Chủ động thay container để chạy lại quá trình tạo |
| `docker compose up -d --no-recreate web` | Phụ thuộc chính sách build, có thể dùng thêm `--no-build` | **Không** đối với container đã có | Giữ container cũ dù config/image lệch |
| `docker compose restart web` | Không | **Không** | Restart process/container với cấu hình đã có |
| `docker compose stop web` | Không | Không | Dừng nhưng giữ container |
| `docker compose start web` | Không | Không | Khởi động container đã được tạo |
| `docker compose down` | Không | **Xóa container của project** | Hạ stack; có thể tạo lại khi `up` sau đó |

Một lệnh có thể ảnh hưởng service phụ thuộc theo đồ thị Compose. Nếu bạn muốn làm trên **một service cụ thể**, hãy kiểm tra phạm vi `SERVICE` và cân nhắc `--no-deps` khi phù hợp, thay vì giả định mọi lệnh chỉ chạm vào container đang quan sát.

### 2.1. Ba kết luận quan trọng

**Kết luận A:** `docker compose build` **không làm thay container đang chạy**. Đây là bước tạo image; việc áp dụng vào runtime là bước khác.

**Kết luận B:** `docker compose up -d --build` **không đồng nghĩa “luôn tạo container ID mới”**. Nếu build nhận toàn bộ cache hoặc cho kết quả image giống hệt và cấu hình service không thay đổi, Compose có thể giữ container cũ. Muốn chủ động recreate bất kể có thay đổi hay không, dùng `--force-recreate` sau khi hiểu hậu quả.

**Kết luận C:** `docker compose restart` **không cập nhật image hoặc environment đã thay đổi trong compose.yaml**. Cần áp dụng lại cấu hình qua `up`/recreate, không chỉ restart.

## 3. Compose biết build service nào bằng cách nào?

### 3.1. `build`, `image` và context

Ví dụ:

~~~yaml
services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: example-web:local
    ports:
      - "127.0.0.1:18086:8080"
~~~

- `build.context: .` xác định **thư mục đưa vào BuildKit/Docker builder** theo quy tắc đường dẫn Compose.
- `dockerfile: Dockerfile` chọn file chỉ dẫn build trong context.
- `image: example-web:local` đặt tên/tag cho **image kết quả** để có thể kiểm tra và tham chiếu rõ ràng.
- `ports` là cấu hình của **container**, không phải một lệnh build image.
- `docker compose build web` xây image của service `web`.
- `docker compose up -d --build web` yêu cầu build và áp dụng service `web`.

Nếu chỉ khai báo `image: registry.example/app:1.0` mà không có `build`, Compose có thể **pull** image từ registry theo policy. Nó không tự biết Dockerfile trong thư mục của bạn nếu service không khai báo build context.

Nếu service khai báo **cả `build` và `image`**, việc **pull trước hay build**, dùng local image hay image registry có thể phụ thuộc `pull_policy` và lựa chọn CLI. Đừng cho rằng có trường `build` luôn có nghĩa Docker sẽ build từ source bất kể policy. Trong quy trình thật, xác định rõ **service được build local hay chỉ được pull artifact đã phát hành**.

### 3.2. Build context quyết định file nào có thể đi vào image

Giả sử project:

~~~text
example-project/
├── compose.yaml
├── Dockerfile
├── app/
│   └── server.js
├── public/
│   └── index.html
└── .dockerignore
~~~

Một Dockerfile:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY app/ ./app/
COPY public/ ./public/
CMD ["node", "app/server.js"]
~~~

Khi sửa `public/index.html`, BuildKit sẽ đánh giá các bước có input liên quan. Nhưng nếu Dockerfile **không COPY** file đó, hoặc `.dockerignore` **loại trừ** nó khỏi build context, việc sửa file host **không khiến nội dung file tự có trong image mới**.

Cần kiểm tra:

1. Đúng `build.context` chưa?
2. Đúng `dockerfile`/multi-stage `target` chưa?
3. File đã được `COPY`/`ADD` hoặc được sử dụng bởi build chưa?
4. `.dockerignore` có loại file/thư mục không?
5. Có bind mount ở runtime **che nội dung đã COPY** vào image không?
6. Compose đang chạy đúng Docker context/Engine/Compose project chưa?

### 3.3. Một Dockerfile có thể tạo nhiều stage

~~~dockerfile
FROM node:22-alpine AS build
WORKDIR /src
COPY . .
RUN node --version

FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=build /src/app.js ./app.js
CMD ["node", "app.js"]
~~~

Trong Compose:

~~~yaml
services:
  api:
    build:
      context: .
      target: runtime
~~~

Thay đổi file chỉ dùng trong stage không được chọn, hoặc stage đó không làm thay kết quả cuối, có thể **không dẫn đến image runtime khác**. Đừng suy rằng cứ sửa file trong repository là image ID chắc chắn đổi.

## 4. BuildKit cache: “build thành công” không có nghĩa mọi bước chạy lại

### 4.1. Cache đúng là một tính năng tối ưu

BuildKit lưu kết quả từng bước build theo input, metadata và các quy tắc cache. Ví dụ:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/index.js"]
~~~

Khi sửa một file trong `src/` nhưng **không đổi dependency manifest**, builder thường có thể dùng cache cho `npm ci` và chỉ thực hiện lại những bước bị ảnh hưởng bởi phần source đổi. Điều này là đúng và giúp build nhanh.

Nếu file bạn sửa thuộc thư mục không được copy, hoặc mount runtime thay thế `src`, bản build có thể không tạo khác biệt nhìn thấy ở ứng dụng. Không vội kết luận cache “hỏng”.

### 4.2. `--no-cache` và `--pull` giải quyết hai vấn đề khác nhau

~~~bash
docker compose build --no-cache web
~~~

`--no-cache` yêu cầu builder không dùng lại build cache thông thường cho các bước build. Nó **không bảo đảm** kéo base image mới nhất và **không tự recreate container**.

~~~bash
docker compose build --pull web
~~~

`--pull` yêu cầu cố gắng lấy phiên bản mới của image được tham chiếu trong build, ví dụ base image. Nó **không đồng nghĩa** bỏ cache tất cả bước build.

Khi thực sự cần build sạch có cập nhật base:

~~~bash
docker compose build --pull --no-cache web
docker compose up -d web
~~~

Chỉ làm điều này trong quy trình đã kiểm chứng compatibility, bảo mật và thời gian build. Với production, base image cần **pin version/digest** phù hợp để build tái lập; “luôn lấy base mới” có thể tạo thay đổi ngoài kế hoạch.

### 4.3. Không cache vẫn có thể cho output tương đương

Nếu source, Dockerfile, tham số và dependency không thay đổi, một lần build không dùng cache vẫn có thể cho image **có nội dung tương đương**. Image ID có thể đổi hoặc giữ nguyên tùy tính tái lập và metadata. Do vậy:

- `--no-cache` không phải một cờ “bảo đảm recreate container”.
- Dùng `--force-recreate` nếu **mục tiêu** là thay instance dù image/config không đổi.
- Dùng phép đo image ID/content và kiểm tra hành vi thực thay vì nhìn số bước “CACHED”.
- Nếu artifact không đổi, recreate có thể gây downtime vô ích.

### 4.4. Build args thay đổi có thể ảnh hưởng image

~~~yaml
services:
  api:
    build:
      context: .
      args:
        APP_VERSION: "${APP_VERSION:-dev}"
~~~

Nếu Dockerfile **sử dụng** `ARG APP_VERSION` vào output image, thay đổi biến có thể làm kết quả build khác:

~~~dockerfile
ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION
~~~

Nhưng `ARG` chỉ là input build; thay đổi biến không được sử dụng ở stage runtime có thể không đổi hành vi của container. Không truyền password/token bằng `ARG` hay `ENV` vì chúng có thể xuất hiện trong metadata, logs hoặc provenance; dùng BuildKit secret mounts khi cần bí mật lúc build.

## 5. Khi nào `docker compose up` tạo lại container?

Tài liệu Docker mô tả: nếu container của một service đã tồn tại và **cấu hình service hoặc image đã thay đổi** từ khi container được tạo, `docker compose up` thường **dừng và tạo lại** container để áp dụng thay đổi; các volume được gắn có thể được giữ.

### 5.1. Trường hợp thường khiến Compose recreate

| Thay đổi | Build cần không? | `up` có thể recreate không? | Ghi chú |
|---|---|---|---|
| Image ID khác sau `docker compose build` | Đã build | **Có** | Container cũ vẫn dùng image ID cũ cho đến recreate |
| Tag image service được chuyển tới image ID mới sau `pull` | Không local build | **Có** | Phải `up` để áp dụng image mới |
| `command` hoặc `entrypoint` trong Compose đổi | Không nhất thiết | **Có** | Config runtime được chốt khi tạo container |
| `environment`/`env_file` đã resolve thành giá trị mới | Không nhất thiết | **Có** khi model runtime thay đổi | Có thể phụ thuộc shell, project và source thực |
| `ports`/`volumes`/`networks`/resource limits thay đổi | Không nhất thiết | **Có** | Có thể kéo theo cập nhật network/mount và gián đoạn |
| Chỉ sửa file host qua **bind mount** | Không | **Không nhất thiết** | File có thể hiện ngay bên trong container; app phải reload nếu cần |
| Chỉ sửa source, chưa build và image hiện có không đổi | **Cần build nếu source được đóng gói** | **Không nhất thiết** | Compose không liên tục so sánh mọi file source với image |
| Chỉ thay file `.env` nhưng biến đó **không được dùng** trong resolved model | Không | Không nhất thiết | Tên file thay đổi không đủ; **giá trị cấu hình có hiệu lực** mới quan trọng |
| Chỉ chạy `docker compose restart` | Không | **Không** | Vẫn là container ID/config cũ |
| Cờ `--force-recreate` | Không nhất thiết | **Có**, dù không đổi image/config | Chủ động thay instance |

Cách quyết định không phải một phép so sánh timestamp đơn giản của Dockerfile. Compose xây dựng **model đã merge/interpolate**, kiểm tra metadata của container thuộc đúng Compose project và image hiện có để quyết định hành động. Chi tiết nội bộ có thể khác theo phiên bản, nhưng nguyên tắc vận hành trên là điểm cần nắm.

### 5.2. Dấu vết để kiểm chứng

Chạy trong đúng Compose project:

~~~bash
docker compose ps
docker compose ps -q web
docker compose images
docker compose config
docker compose config --hash
~~~

`docker compose config --hash` (ở các phiên bản Compose hỗ trợ) hiển thị hash của cấu hình service đã được resolve. Nó giúp **so sánh cấu hình**, nhưng **không thay thế kiểm tra image ID, container ID hoặc dữ liệu đang chạy**.

Ở container thực, Compose thường gắn các label quản lý như:

~~~text
com.docker.compose.project
com.docker.compose.service
com.docker.compose.config-hash
com.docker.compose.image
~~~

Những label có thể hữu ích khi điều tra, nhưng không nên viết logic triển khai phụ thuộc vào định dạng metadata nội bộ mà không kiểm soát phiên bản. Lệnh `docker inspect` với container ID và `docker image inspect` với image tag là cách trực tiếp để đối chiếu ảnh đang chạy.

### 5.3. Container cũ không được “nâng cấp tại chỗ”

Khi image thay đổi, Docker **không thay các layer dưới writable layer của container cũ rồi tiếp tục process như chưa có gì xảy ra**. Với recreate:

1. Process cũ được dừng theo stop signal/timeout.
2. Container cũ bị loại bỏ theo quy trình Compose.
3. Container mới được tạo từ image hiện tại với config hiện tại.
4. Mạng/mount/volume được gắn theo định nghĩa mới.
5. Process mới khởi động; health/readiness cần thời gian để đạt trạng thái phục vụ.

Đối với API, database hoặc queue worker, cần tính **graceful shutdown và startup readiness**, không coi recreate là thao tác không có tác dụng phụ.

## 6. Các cờ điều khiển recreate: dùng đúng mục đích

### 6.1. `--force-recreate`: thay container dù không đổi

~~~bash
docker compose up -d --force-recreate web
~~~

Dùng khi bạn **chủ động muốn chạy lại lifecycle tạo container**, ví dụ để kiểm thử startup, sửa một trạng thái runtime không còn phù hợp, hoặc cần instance mới có quy trình reset được kiểm soát.

Cờ này **không tự build image**. Nếu code mới chưa được đóng gói, hãy build trước hoặc thêm `--build`:

~~~bash
docker compose up -d --build --force-recreate web
~~~

**Cẩn trọng:** writable layer của container cũ có thể bị mất, session trong RAM bị ngắt, request in-flight có thể bị ảnh hưởng. `--force-recreate` không phải là “làm mới nhưng giữ nguyên mọi thứ” và cũng không phải giải pháp thay thế zero-downtime rollout.

### 6.2. `--no-recreate`: giữ container đã có

~~~bash
docker compose up -d --no-recreate web
~~~

Nếu container đã tồn tại, Compose không tạo lại nó dù image/config có thay đổi. Cờ này hữu ích khi muốn **tránh gián đoạn có chủ đích**, nhưng cũng có thể khiến bạn tưởng đã triển khai phiên bản mới trong khi container thực tế vẫn dùng image cũ.

Để không build ngoài dự kiến:

~~~bash
docker compose up -d --no-build --no-recreate web
~~~

Không kết hợp `--force-recreate` với `--no-recreate`: hai tùy chọn mâu thuẫn và Compose không cho dùng đồng thời.

### 6.3. `--no-build` khác `--no-recreate`

- **`--no-build`:** không xây image. Container **vẫn có thể** bị recreate khi Compose phát hiện image/config đã có thay đổi.
- **`--no-recreate`:** giữ container hiện có. Việc build image **không tự bị chặn** bởi flag này, nên nếu muốn dứt khoát không build và không recreate, dùng cả hai.

Đây là hai trục khác nhau: **có tạo image không?** và **có tạo container mới không?**

### 6.4. `--no-deps` và dependency scope

~~~bash
docker compose up -d --no-deps --build web
~~~

`--no-deps` hạn chế khởi động các service phụ thuộc được liên kết theo đồ thị Compose khi chạy lệnh. Nó phù hợp khi bạn **đã biết các dependency vẫn khỏe** và chỉ muốn xử lý `web`.

Không suy rằng `--no-deps` vô hiệu mọi tác động đến network/volume chung hoặc tất cả hành vi của Compose. Nếu web cần database chưa chạy, dùng `--no-deps` có thể làm web lỗi khởi động.

Một số phiên bản Compose có `--always-recreate-deps` để recreate các dependency phù hợp với hành động `up`; cần đánh giá phạm vi trước khi dùng, vì database/queue có thể bị gián đoạn không cần thiết.

### 6.5. `--renew-anon-volumes` là thao tác dữ liệu, không phải cờ build

~~~bash
docker compose up -d --renew-anon-volumes web
~~~

Cờ `-V`/`--renew-anon-volumes` làm Compose **tạo anonymous volume mới** thay vì sử dụng lại anonymous volume cũ khi recreate. Điều này có thể khiến dữ liệu trong anonymous volume trước đó **không còn xuất hiện** ở container mới.

Không sử dụng nó để giải quyết lỗi “image chưa cập nhật”. Named volume có vòng đời riêng; phải kiểm tra chính xác nguồn nào đang gắn trước khi chạm vào các tùy chọn volume.

## 7. Lab A — Tạo một project có image, container và named volume riêng

Bài lab từ đây dùng Python HTTP server trong image để quan sát nội dung v1 → v2 qua trình duyệt/curl. Bạn chỉ cần Docker Engine chạy Linux containers, Compose plugin, Internet để pull `python:3.12-alpine` lần đầu (nếu image chưa có), và một thư mục lab **mới**.

**Điều kiện an toàn:** dùng project directory riêng tên `compose-recreate-lab`, không trùng container/volume của dự án khác; không chạy lệnh dọn trên máy production hoặc Docker context remote mà bạn không kiểm soát.

### 7.1. Cấu trúc file

~~~text
compose-recreate-lab/
├── compose.yaml
├── Dockerfile
├── index.html
└── .env              # Tạo sau trong Lab C
~~~

### 7.2. `Dockerfile` — đóng gói index vào image

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /srv/site
COPY index.html ./index.html

EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/srv/site"]
~~~

File `index.html` ban đầu:

~~~html
<!doctype html>
<html lang="vi">
  <meta charset="utf-8">
  <title>Compose recreate lab</title>
  <body><h1>Release v1</h1></body>
</html>
~~~

Trang web không có dependency hoặc secrets. Sửa `index.html` sẽ làm thay **input của lệnh COPY** trong build.

### 7.3. `compose.yaml` — một service và named volume

~~~yaml
services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: compose-recreate-lab:local
    ports:
      - "127.0.0.1:18086:8080"
    environment:
      DEMO_MODE: "${DEMO_MODE:-lab}"
    volumes:
      - lab_data:/data

volumes:
  lab_data:
~~~

Giải thích:

- `build` chỉ nơi tạo image.
- `image` định danh image kết quả của lab.
- `ports` cho truy cập thử ở `http://127.0.0.1:18086/` **trên host**, không phơi ra mọi interface.
- `environment.DEMO_MODE` là biến runtime được nội suy từ shell/`.env` khi Compose dựng model.
- `lab_data` là **named volume** do project Compose quản lý; thư mục đích trong container là `/data`. Server không tự dùng file này; ta ghi thử để chứng minh dữ liệu tồn tại qua recreate.

### 7.4. Build v1 và tạo container lần đầu

Trong thư mục chứa ba file trên:

~~~bash
docker compose config --quiet
docker compose build web
docker compose up -d web
docker compose ps
docker compose images
~~~

Kiểm tra nội dung ở host:

~~~bash
curl -fsS http://127.0.0.1:18086/
~~~

Lệnh dự kiến hiển thị HTML có `Release v1`. Server có thể cần một khoảng ngắn để sẵn sàng sau lệnh `up -d`; nếu curl báo kết nối bị từ chối ngay lập tức, xem `docker compose logs web` và thử lại sau khi tiến trình listen. `up -d` chỉ đưa container chạy nền, không bảo đảm HTTP đã sẵn sàng.

### 7.5. Ghi lại container ID và image ID

Trên Bash/WSL/macOS:

~~~bash
CID_V1="$(docker compose ps -q web)"
echo "container-id: $CID_V1"

docker inspect "$CID_V1" --format 'image-id={{.Image}}'
docker image inspect compose-recreate-lab:local --format 'tag-image-id={{.Id}}'
~~~

`docker compose ps -q web` trả container ID; `.Image` trong inspect của container là image ID gắn với instance đó; `docker image inspect <tag>` cho image ID hiện tại của tag.

**Kết quả dự kiến lúc vừa tạo:** hai image ID tương ứng, container ID được ghi nhớ. Nếu image ID không trùng ngay lúc này, cần xác minh đúng Docker context/project, tag hoặc build đã chạy thế nào trước khi tiếp tục.

### 7.6. Tạo dữ liệu persistent để kiểm tra sau recreate

~~~bash
docker compose exec -T web sh -c 'echo "keep-across-recreate" > /data/keep.txt'
docker compose exec -T web cat /data/keep.txt
~~~

File ở `/data` nằm trong named volume, không nằm trong writable layer của image server. Ta sẽ dùng nó làm bằng chứng rằng recreate **không đồng nghĩa xóa mọi dữ liệu**.

Lệnh `docker compose exec -T` tắt pseudo-TTY, phù hợp cả terminal và nhiều môi trường script. Trên Windows PowerShell, lệnh Docker tương tự hoạt động, nhưng cú pháp gán biến `CID_V1=...` bằng Bash không được dùng nguyên xi; xem phần dành cho PowerShell ở mục 9.

## 8. Lab B — Đã build v2 nhưng container vẫn chạy v1

Đây là bài kiểm tra trung tâm của chủ đề.

### 8.1. Sửa file đã được COPY vào image

Trong `index.html`, thay nội dung:

~~~html
<!doctype html>
<html lang="vi">
  <meta charset="utf-8">
  <title>Compose recreate lab</title>
  <body><h1>Release v2</h1></body>
</html>
~~~

**Không thay file trong container bằng `docker exec`.** Ta muốn sửa **input của builder**, sau đó xem nó ảnh hưởng thế nào tới image và runtime.

### 8.2. Chỉ chạy build

~~~bash
docker compose build web
docker image inspect compose-recreate-lab:local --format '{{.Id}}'
docker compose ps -q web
curl -fsS http://127.0.0.1:18086/
~~~

Kết quả mong đợi:

- Build tạo/cập nhật image local chứa trang `Release v2`.
- `docker image inspect compose-recreate-lab:local` cho image ID mới so với image trước nếu input đã thật sự đổi.
- Container ID của service `web` **vẫn là CID_V1**; lệnh `build` không tạo lại container.
- HTTP vẫn trả `Release v1`, vì container đang chạy từ **image ID cũ**.

So sánh tường minh:

~~~bash
docker inspect "$CID_V1" --format 'running-image-id={{.Image}}'
docker image inspect compose-recreate-lab:local --format 'current-tag-image-id={{.Id}}'
~~~

Image ID đang chạy và image ID dưới tag hiện tại có thể **khác nhau**. Đó không phải lỗi BuildKit; đó là hai vòng đời độc lập.

### 8.3. Chỉ restart container cũ — vẫn là v1

~~~bash
docker compose restart web
docker compose ps -q web
curl -fsS http://127.0.0.1:18086/
~~~

Container ID vẫn giữ nguyên. Nếu server lên lại đúng, kết quả vẫn là `Release v1`. `restart` không thay image ID đã gắn với container khi tạo.

### 8.4. Dùng `up` để áp dụng image mới

~~~bash
docker compose up -d web
docker compose ps -q web
docker compose images
curl -fsS http://127.0.0.1:18086/
~~~

Kết quả mong đợi:

- Compose phát hiện image dành cho service `web` đã khác so với image/container cũ.
- Container `web` được recreate, nên **container ID mới**.
- Trang web trả **Release v2**.
- File `/data/keep.txt` trong named volume vẫn còn.

Kiểm tra:

~~~bash
CID_V2="$(docker compose ps -q web)"
echo "before=$CID_V1"
echo "after=$CID_V2"

docker inspect "$CID_V2" --format 'running-image-id={{.Image}}'
docker compose exec -T web cat /data/keep.txt
~~~

Nếu `CID_V1` và `CID_V2` giống nhau, kiểm tra lại: file index có thật sự đổi không, build có thành công không, lệnh đang dùng đúng Compose project/context không, có `--no-recreate` hoặc cấu hình khác ảnh hưởng không.

### 8.5. Cách làm gộp: `up --build`

Trong lần phát hành tiếp theo, có thể kết hợp:

~~~bash
docker compose up -d --build web
~~~

Lệnh này yêu cầu build service trước rồi đưa Compose project về trạng thái mục tiêu. Nếu image/config sau build **không thay đổi**, Compose có thể không recreate container. Nếu muốn buộc recreate dù không đổi, dùng `--force-recreate` với nhận thức rõ tác động.

**Lưu ý:** `up --build` không tự xử lý zero-downtime, readiness, database migrations hay rollback. Nó là lệnh triển khai tiện dùng cho một Compose project, không phải một hệ thống release orchestration hoàn chỉnh.

## 9. Lab C — Thay biến môi trường: restart khác recreate

Lab trước thay **image**. Lab này giữ nguyên image, chỉ thay **mô hình Compose**.

### 9.1. Tạo file `.env` cho interpolation

Trong thư mục lab, tạo:

~~~dotenv
DEMO_MODE=blue
~~~

Compose file đã có:

~~~yaml
environment:
  DEMO_MODE: "${DEMO_MODE:-lab}"
~~~

Vì Compose có tham chiếu nội suy, `DEMO_MODE` trong `.env` ảnh hưởng **cấu hình môi trường container**. Trước khi thử trên Bash, nếu shell đang có biến cùng tên, hãy làm sạch biến của **phiên lab**:

~~~bash
unset DEMO_MODE
docker compose config --quiet
docker compose config --hash
docker compose up -d web
docker compose exec -T web printenv DEMO_MODE
~~~

Kết quả dự kiến là `blue`. Container có thể bị recreate để áp dụng giá trị mới, nhưng image không cần build lại.

### 9.2. Sửa `.env` từ blue thành green

~~~dotenv
DEMO_MODE=green
~~~

Chạy **chỉ restart**:

~~~bash
docker compose restart web
docker compose exec -T web printenv DEMO_MODE
~~~

Dự kiến container vẫn có `DEMO_MODE=blue` vì `restart` dùng environment đã được chốt lúc tạo container. Việc sửa `.env` không tự biến môi trường của process đang tồn tại thành giá trị mới.

Sau đó chạy:

~~~bash
docker compose config --hash
docker compose up -d web
docker compose exec -T web printenv DEMO_MODE
~~~

Dự kiến thấy `green`. Vì **giá trị environment đã resolve** của service thay đổi, Compose có lý do recreate để áp dụng model mới.

### 9.3. Khi nào sửa `.env` không gây recreate?

Nếu `.env` chứa `UNUSED_FLAG=xyz` nhưng **không có vị trí trong Compose model sử dụng biến này**, thay đổi nó có thể không làm model của service khác đi; Compose không có lý do tự recreate chỉ vì file đổi timestamp.

Ngược lại, một biến môi trường từ shell có thể **ghi đè biến trong `.env` khi nội suy**. Nếu sau sửa .env vẫn nhận giá trị cũ, chạy:

~~~bash
docker compose config --environment
docker compose config
~~~

Hai lệnh có thể hiển thị cấu hình nhạy cảm. Trong lab dùng giá trị minh họa; không in chúng nguyên vẹn ra CI logs production.

## 10. Lab D — Bind mount khác nội dung được đóng gói trong image

Một nguồn gây hiểu nhầm là **chỉnh file host qua bind mount nhưng cứ rebuild image**, hoặc ngược lại **chỉnh source đã COPY nhưng chỉ restart container**.

### 10.1. Cùng đường dẫn file nhưng cơ chế khác

Nếu Dockerfile có:

~~~dockerfile
COPY index.html /srv/site/index.html
~~~

thì file được **đóng gói vào image**. Sửa `index.html` trên host sau build **không tự cập nhật file đã COPY** trong container cũ; cần build image mới và áp dụng container mới.

Nhưng nếu Compose dùng:

~~~yaml
services:
  web:
    build: .
    image: compose-recreate-lab:local
    ports:
      - "127.0.0.1:18086:8080"
    volumes:
      - ./index.html:/srv/site/index.html:ro
      - lab_data:/data

volumes:
  lab_data:
~~~

thì `/srv/site/index.html` trong container là **bind mount từ host**. Nó **che file index.html được COPY trong image** tại cùng target. Khi người học sửa file trên host, web server có thể đọc nội dung mới **ngay trong container hiện có**, không cần build hay recreate.

### 10.2. Cách thử có kiểm soát

Để thử, dùng một **biến thể Compose file trong project lab** (hoặc sửa `compose.yaml` có kiểm soát như ví dụ trên), chạy `docker compose config` rồi `docker compose up -d web` để áp dụng **thay đổi cấu hình mount** lần đầu.

Sau khi bind mount đã được thiết lập, sửa lại nội dung **`index.html` trên host**, không sửa Compose file. Tiếp đó:

~~~bash
docker compose ps -q web
curl -fsS http://127.0.0.1:18086/
docker compose ps -q web
~~~

Nếu server đọc file từ filesystem mỗi request (như Python http.server trong lab), bạn thường thấy nội dung host mới và **container ID không đổi**. Một framework có cache có thể phải reload; điều đó là hành vi ứng dụng, không phải Compose tự recreate.

Bây giờ chạy `docker compose build web` sẽ không khiến nội dung image mới xuất hiện qua mount, vì bind file vẫn **che** file trong image. Để kiểm tra image thật, hãy thử ở container không có bind mount tương ứng hoặc bỏ cấu hình bind theo quy trình và recreate để áp dụng.

### 10.3. `docker compose watch` là một workflow khác

Một số phiên bản Compose hỗ trợ `docker compose watch` hoặc `docker compose up --watch` để **theo dõi thay đổi source**, rồi sync file hoặc rebuild/recreate theo rule đã khai báo.

Đây là một workflow phát triển **có cấu hình theo dõi riêng**, không phải hành vi mặc định của mọi `docker compose up -d`. Đừng viết rằng Docker tự watch mọi thay đổi trong thư mục source chỉ vì project có `build: .`.

### 10.4. Phân biệt ba loại file

| File thay đổi | Cơ chế chính | Cần làm gì? |
|---|---|---|
| File được `COPY`/`ADD` vào image | Build context | Build image mới; `up` để áp dụng khi kết quả thay đổi |
| File được **bind mount** vào container | Host filesystem → mount | Có thể được đọc ngay; app có thể cần reload/restart |
| File nằm trong **named volume** | Data do Docker volume quản lý | Không bị build image tự ghi đè; cần quy trình migration/backup riêng |

**Không cố “sửa lỗi code cũ” bằng cách xóa volume** nếu source thực đang bị mount che. Hãy inspect `.Mounts` của container để xác định file đang đến từ đâu.

## 11. Pull image từ registry: đổi tag/digest và tạo lại runtime

Không phải service nào cũng có `build`. Trong CI/CD, nhiều hệ thống xây image một lần, push registry và production **chỉ pull artifact đã phát hành**.

### 11.1. Compose dùng image có phiên bản

~~~yaml
services:
  api:
    image: registry.example.com/team/api:2.4.0
    ports:
      - "127.0.0.1:18090:8080"
~~~

Ở đây chỉ có `image` và không có `build`, nên **không chạy `docker compose build api` để build source**: Compose không có build context của service này.

Một quy trình thường gặp:

~~~bash
docker compose config --quiet
docker compose pull api
docker compose up -d --no-build api
~~~

`pull` lấy image theo tag/cấu hình từ registry; **không thay container đang chạy**. `up` mới là bước áp dụng runtime nếu image mới khác so với image của container hiện có.

### 11.2. Tag mutable gây sự cố gì?

Nếu production dùng tag `api:latest` và registry được push một image mới dưới cùng tag, chỉ nhìn Compose YAML **không thấy gì thay đổi**. Nhưng khi image được pull và Compose phát hiện image ID khác, container có thể được recreate.

Ngược lại, nếu không thực hiện pull khi policy/Engine chỉ dùng image local cũ, container có thể **tiếp tục chạy phiên bản cũ** dù tag trong registry đã thay đổi.

Vì thế:

- Dùng tag version có chính sách bất biến, ví dụ `api:2.4.0`, thay vì lệ thuộc `latest`.
- Khi cần xác định artifact chính xác, tham chiếu image **bằng digest** (ví dụ `repository@sha256:...`) phù hợp quy trình.
- Ghi lại image digest/commit/CI build và xác minh artifact đã chạy.
- Không ghi đè tag production cùng lúc nhiều pipeline mà không có cơ chế kiểm soát release.
- Phân biệt `docker compose pull` với `docker compose up --pull always`: một lệnh lấy image riêng, lệnh kia yêu cầu chính sách pull khi thực hiện up.

### 11.3. `pull_policy` ảnh hưởng lựa chọn nguồn image

Khi Compose service có `image`, hoặc vừa có `build` vừa có `image`, Compose có thể áp dụng **`pull_policy`** để quyết định pull, build hoặc dùng image đã có theo khả năng/policy của phiên bản đang chạy.

Ví dụ định hướng cho môi trường **chỉ chạy artifact registry**:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:2.4.0
    pull_policy: always
~~~

`pull_policy: always` có thể làm Compose cố pull mỗi lần theo semantics hiện hành. Không áp đặt lựa chọn này cho service chỉ build local mà chưa có image ở registry: khi có `build` và `image`, cần chọn policy phù hợp và kiểm tra hành vi bằng `docker compose config`/log thực tế.

Trong production, pin digest thường rõ ràng hơn việc để một tag mutable quyết định phiên bản tại lúc up.

## 12. Project, service, dependency và container identity

### 12.1. Một Compose project là một phạm vi quản lý

Compose thường xác định project name từ thư mục hoặc từ tham số/config. Project name ảnh hưởng đến tên network, volume và label quản lý container.

Ví dụ:

~~~bash
docker compose -p lab-one ps
docker compose -p lab-two ps
~~~

Hai lệnh có thể xem **hai project khác nhau**, ngay cả khi dùng cùng `compose.yaml`. Nếu build ở project/context này nhưng xem container của project khác, bạn có thể tưởng build không có tác dụng.

### 12.2. Docker context có thể trỏ sang Engine khác

~~~bash
docker context show
docker context ls
docker compose ps
~~~

Nếu CLI trỏ tới remote Docker Engine, image local của một Engine khác **không tự có ở remote Engine**. Build/pull/up cần diễn ra trong đúng môi trường Engine/builder và project của mục tiêu.

Với Buildx, builder có thể ở nơi khác; kết quả `docker buildx build` có thể cần `--load` hoặc `--push` tùy driver/output để image sẵn sàng cho `docker compose up`. Đừng kết luận đã có image local chỉ từ việc BuildKit báo “build succeeded” khi output chưa được đưa vào image store mà Engine sẽ dùng.

### 12.3. Dùng nhiều Compose file

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
docker compose -f compose.yaml -f compose.prod.yaml up -d
~~~

File được khai báo sau có thể override nhiều trường theo quy tắc merge Compose. Nếu bạn chỉ dùng `-f compose.yaml` ở lệnh build nhưng production `up` lại dùng thêm file production, **build context, image tag, build args hoặc service config thực tế có thể khác**.

Hãy luôn dùng **cùng bộ `-f`, project name, profile, env nguồn và Docker context** ở các bước build/validate/deploy. `docker compose config` là nơi xem model cuối cùng trước khi áp dụng.

### 12.4. `run` tạo one-off container, không chứng minh service `up` đã đổi

~~~bash
docker compose run --rm web sh -c 'cat /srv/site/index.html'
~~~

Lệnh `run` tạo một container cho tác vụ một lần, có thể dùng image hiện có của service. Nó **không thay thế container web đang được quản lý bởi `up`**. Một one-off container hiển thị v2 không chứng minh service đang publish port 18086 cũng đã chạy v2.

Để kiểm tra instance thật đang phục vụ, dùng `docker compose ps -q web`, `docker inspect`, `docker compose exec web ...` và một HTTP request tới published port.

### 12.5. Scaling có thể làm số lượng ID nhiều hơn một

Trong dịch vụ có nhiều replica, `docker compose ps -q web` có thể trả **nhiều container IDs**. Các ví dụ lưu `CID_V1` trong lab giả định **một replica**, một host port cố định.

Để vận hành có nhiều replica và rolling deployment, cần proxy/ingress/service discovery cùng quản lý sức chứa và health. Không dùng giả định “một service = đúng một container” cho mọi Compose project.

## 13. Dữ liệu và mạng sau recreate: giữ gì, mất gì?

### 13.1. Writable layer, named volume và anonymous volume

| Loại dữ liệu | Khi restart cùng container | Khi Compose recreate |
|---|---|---|
| File chỉ có trong writable layer, không mount | Vẫn tồn tại ở container cũ | **Không tự chuyển** sang writable layer mới |
| File trong named volume gắn lại đúng tên | Được giữ | Thường được giữ nếu volume không bị xóa và mount tương ứng không đổi |
| File qua bind mount | Nằm ở nguồn host | Được truy cập từ host source tương ứng, nếu path/permission không đổi |
| Anonymous volume | Theo vòng đời container và chính sách tạo/xóa | Compose có thể tái sử dụng khi recreate; `--renew-anon-volumes` yêu cầu dùng volume mới |
| Dữ liệu trong tmpfs | Có thể tồn tại trong thời gian container chạy tùy vòng đời | **Không bền vững** khi container bị thay |
| Memory của process | Process restart nên biến mất | Biến mất và không được tự khôi phục |

Một named volume không tự là backup. Nếu image v2 chứa schema khác hoặc ứng dụng mới làm migration phá tương thích, dữ liệu trên volume có thể thay đổi theo chương trình; quay lại image v1 chưa chắc đọc được dữ liệu đã được v2 sửa.

### 13.2. Compose up giữ mounted volumes, nhưng phải hiểu “giữ” trong phạm vi nào

Tài liệu Docker mô tả việc `up` recreate sẽ bảo toàn những mounted volumes theo hành vi thông thường. Tuy nhiên:

- **Đổi tên nguồn volume** sang volume mới thì container mới có thể thấy dữ liệu khác.
- **Đổi project name** làm named volume do Compose đặt tên theo project có thể khác.
- **`docker compose down --volumes`** có thể xóa named/anonymous volumes thuộc phạm vi dự án theo policy; không dùng tùy tiện.
- **External volume** thường được quản lý ngoài Compose lifecycle, nhưng vẫn cần backup/bảo vệ ở tầng storage.
- **Anonymous volumes** không có tên người dùng ổn định; dùng `--renew-anon-volumes` có thể khiến dữ liệu cũ không được đưa vào instance mới.
- Bind mount có thể **che file trong image** sau rebuild, khiến bạn nhầm build thất bại.

### 13.3. `down` khác `stop`

~~~bash
docker compose stop
docker compose start
~~~

Hai lệnh này thao tác container đã có, không xóa toàn bộ project.

~~~bash
docker compose down
docker compose up -d
~~~

`down` xóa container và network do project quản lý theo phạm vi lệnh; `up` sau đó phải tạo container mới. Named volumes thường **không bị xóa** bởi `down` mặc định, nhưng các tùy chọn `--volumes` có phạm vi xóa khác.

**Không dùng `down && up` như cách thay image mặc định ở production** nếu `up` đã đủ để nhận diện thay đổi; bạn có thể mở rộng thời gian gián đoạn và ảnh hưởng service không cần thiết.

## 14. Recreate và thời gian gián đoạn: không tự có rolling update

Với một API chỉ có **một container** publish port host, việc Compose stop/recreate thường có thể tạo một khoảng **không có instance healthy phục vụ**. `docker compose up -d --build` hoặc `--force-recreate` không tự tránh điều đó.

### 14.1. Một rollout an toàn cần nhiều bước

~~~mermaid
flowchart LR
    CI["Build/test/scan image v2"] --> PUBLISH["Lưu tag/digest v2"]
    PUBLISH --> START["Tạo instance v2<br/>không ngắt v1"]
    START --> READY{"v2 ready và smoke test đạt?"}
    READY -->|"Không"| KEEP["Giữ v1 phục vụ<br/>điều tra, rollback"]
    READY -->|"Có"| ROUTE["Router/proxy chuyển traffic"]
    ROUTE --> DRAIN["v1 ngừng nhận request mới"]
    DRAIN --> STOP["SIGTERM + stop grace<br/>hoàn thành in-flight"]
    STOP --> DONE["v2 phục vụ"]
~~~

Để triển khai thật cần **capacity chạy chồng v1/v2**, load balancer/reverse proxy biết readiness, session/queue strategy, healthcheck, version pin, dừng mềm và kế hoạch rollback.

Docker Compose **không tự cung cấp toàn bộ start-first rolling update/cutover** cho một service local một replica. Cấu hình `depends_on: condition: service_healthy` hỗ trợ chờ dependency khi startup, nhưng không tự biến `up` thành deployment không gián đoạn.

### 14.2. Healthcheck có ích nhưng không đủ

~~~yaml
services:
  api:
    image: team/api:2.4.0
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 20s
    stop_grace_period: 30s
~~~

Đây là **mẫu cấu hình**, không phải runnable image thật: binary `/app/healthcheck` phải tồn tại trong image và kiểm tra readiness phù hợp.

`docker compose up --wait` trên phiên bản hỗ trợ có thể đợi service `running/healthy` trước khi trả về, nhưng **không bảo đảm zero downtime** trong lúc thay container. `stop_grace_period` cho process thời gian xử lý SIGTERM, nhưng không tự chuyển traffic sang instance mới.

### 14.3. Dữ liệu phải tương thích khi rollback

Một bản image mới có thể chạy migration và thay nội dung named volume/database. Khi rollback:

- Kiểm tra schema/data có còn dùng được với binary cũ.
- Ưu tiên migration **tương thích hai chiều trong giai đoạn rollout** (expand/contract) khi phù hợp.
- Backup/restore và transaction semantics phải được thiết kế trước, không phải sau khi app lỗi.
- Ghi tag/digest, cấu hình Compose và nguồn env của bản trước để có thể triển khai lại đúng artifact.

## 15. Quy trình vận hành chuẩn trước khi thay image

### 15.1. Bước 1 — Xác nhận scope và trạng thái hiện tại

~~~bash
docker context show
docker compose config --quiet
docker compose ps
docker compose images
docker compose logs --tail 30 web
~~~

Nếu container production đang nhận traffic, cần lịch bảo trì hoặc cơ chế rolling phù hợp. Đừng làm trực tiếp ở Engine dùng chung trước khi biết service/volume sẽ bị ảnh hưởng.

### 15.2. Bước 2 — Biết mình đang build hay pull

| Cấu hình | Nguồn artifact dự kiến | Bước tương ứng |
|---|---|---|
| Có `build`, dùng local development | Source trong build context | `docker compose build service` |
| Chỉ có `image: registry/...:version` | Registry | `docker compose pull service` |
| Vừa có `build` vừa có `image` | Phụ thuộc `pull_policy` và CLI | Quyết định rõ build hoặc pull, rồi kiểm tra image |
| Buildx builder remote | Registry hoặc output/load được cấu hình | Xác minh image đã có ở Engine sẽ chạy service |

### 15.3. Bước 3 — Xác minh artifact

~~~bash
docker compose config --images
docker compose images
docker image inspect compose-recreate-lab:local \
  --format '{{.Id}}'
~~~

Tham số `compose-recreate-lab:local` là tên image của **lab**. Với production, thay bằng image/tag/digest thật. `docker compose config --images` (ở Compose hỗ trợ) in tên image từ model, không chứng minh container đang chạy image đó.

### 15.4. Bước 4 — Áp dụng có kiểm soát

Với service buildable lab:

~~~bash
docker compose up -d --build web
~~~

Với artifact từ registry:

~~~bash
docker compose pull api
docker compose up -d --no-build api
~~~

Ở production, thêm bước readiness/health, rà soát dependency, version tracking và kiểm tra dữ liệu. Không dùng `--force-recreate`, `-V`, `--remove-orphans` hoặc `down --volumes` trừ khi đã xác nhận mục đích và phạm vi.

### 15.5. Bước 5 — Xác minh container thật

~~~bash
docker compose ps -q web
docker compose logs --tail 50 web
docker compose ps
~~~

Sau đó kiểm tra **container ID**, image ID đang chạy, health, endpoint version, ứng dụng nghiệp vụ và dữ liệu trong volume. Một câu “Started” ở terminal không đủ chứng minh phiên bản mới đang phục vụ.

### 15.6. Bước 6 — Có kế hoạch dừng/rollback

Nếu version mới thất bại:

1. Không xóa artifact cũ, logs hoặc dữ liệu cần điều tra.
2. Ghi lại image ID/digest của phiên bản mới và cũ.
3. Khôi phục Compose config, env, image version theo kế hoạch.
4. Recreate/đổi route có kiểm soát; tránh làm gián đoạn service khác.
5. Kiểm tra database schema, named volume và health sau rollback.

## 16. Khắc phục sự cố: build xong nhưng “vẫn code cũ”

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| `docker compose build` thành công, HTTP vẫn v1 | Chưa recreate container đang chạy | So image ID của tag với `docker inspect CONTAINER .Image`, chạy `up` |
| `restart` xong vẫn v1 | Restart không thay image/config | `docker compose ps -q` giữ ID, dùng `up` để áp dụng |
| `up --build` xong ID không đổi | Build cho kết quả image/config không khác, hoặc source sửa không vào image | Build logs, Dockerfile COPY, build context/.dockerignore |
| Build logs toàn `CACHED` | Input bước build không đổi hoặc cache dùng đúng | Kiểm tra file thực được dùng, `--no-cache` chỉ khi cần |
| Đổi `.env` nhưng app vẫn giá trị cũ | Shell ghi đè interpolation, biến chưa được tham chiếu hoặc restart thay vì recreate | `docker compose config --environment`, `config`, `inspect` |
| `docker compose run` hiển thị v2, web vẫn v1 | One-off container khác service container | `docker compose ps -q web`, kiểm tra port/instance |
| Image ID sau build đổi nhưng `up` không dùng nó | Nhầm Compose context/project/image tag, `--no-recreate` hoặc policy pull/build khác | `docker context show`, `config`, `images`, `inspect` |
| Source code sửa nhưng image không đổi | File ngoài build context, bị `.dockerignore` loại, không COPY | Xem Dockerfile/build context đúng |
| Đổi image rồi file config vẫn cũ | Bind mount hoặc named volume che file trong image | `docker inspect ... .Mounts`, xem source thực |
| `--force-recreate` rồi vẫn code cũ | Image sử dụng vẫn cũ hoặc bind mount che nội dung | Build/pull đúng artifact, inspect image ID |
| `up` gây lỗi `port is already allocated` | Một container khác giữ host port, scale/blue-green xung đột | `docker compose ps`, `docker ps`, bind address |
| File trong container “biến mất” sau up | File chỉ ở writable layer cũ, không mount | Xác minh volume/bind source, backup trước recreate |
| Named volume không có dữ liệu cũ | Đổi Compose project name/volume source, dùng `down -v` hoặc -V | `docker volume ls`, `docker inspect .Mounts` |
| Image registry mới nhưng container không cập nhật | Không pull hoặc tag mutable/cache policy | `docker compose pull`, image ID/digest, `up` |
| Buildx build thành công nhưng `up` không thấy image | Output builder không load/push vào Engine đúng | Kiểm tra Buildx driver, `--load`/`--push` và Engine |
| `docker compose up` thay cả dependency không mong muốn | Chạy không chọn service/thiếu đánh giá đồ thị dependency | Dùng service selection, `--no-deps` khi phù hợp |
| API bị gián đoạn sau recreate | Một replica, stop/recreate trước khi instance mới ready | Health/readiness, graceful shutdown, nhiều replica/router |
| Container mới unhealthy | App startup, env, dependency, network hoặc image lỗi | `docker compose logs`, `docker inspect .State.Health` |

### 16.1. Một trình tự điều tra hiệu quả

1. **Xác định Docker context và project đúng chưa?**
2. **Container cũ có ID gì, đang tham chiếu image ID nào?**
3. **Compose model đã resolve có những gì?** Kiểm tra `config` và nguồn env.
4. **Build/pull thực sự tạo image nào?** So tag, ID, digest và build logs.
5. **Compose đã chạy `up` hay chỉ `build`/`restart`?**
6. **Có cờ hạn chế `--no-recreate` hay policy pull/build khác không?**
7. **Có bind mount/named volume che file mới trong image không?**
8. **Nếu đã recreate, container ID có đổi và app đã ready chưa?**
9. **Nếu gặp lỗi dữ liệu, source có nằm ngoài writable layer không?**
10. **Nếu production có lỗi, khả năng rollback về artifact và config cũ thế nào?**

Không dùng `docker system prune -a --volumes` để “chữa mọi lỗi stale image”. Nó có thể xóa image/volume/cache mà service khác cần và không thay thế việc tìm hiểu cấu hình sai.

## 17. CI/CD và an toàn chuỗi cung ứng khi build/recreate

### 17.1. Build một lần, triển khai artifact có danh tính rõ

Một pipeline production đáng tin thường tách:

~~~mermaid
flowchart TD
    SRC["Commit source"] --> TEST["Test + lint + scan"]
    TEST --> BUILD["BuildKit build image"]
    BUILD --> META["Ghi image tag/digest<br/>SBOM/provenance nếu có"]
    META --> PUSH["Push registry"]
    PUSH --> DEPLOY["Compose dùng image digest/version"]
    CFG["Compose config + env có kiểm soát"] --> DEPLOY
    DEPLOY --> VERIFY["Up + health/readiness<br/>kiểm tra đúng instance"]
    VERIFY --> RB["Giữ artifact/plan rollback"]
~~~

Điều này giúp tránh tình huống production build từ source **khác** commit đã test, hoặc tag mutable bị cập nhật trong khi deploy.

### 17.2. Vì sao không nên phụ thuộc `latest` và build lại ngẫu nhiên?

- Tag mutable có thể trỏ tới image mới dù Compose YAML không đổi.
- Rebuild với base image/dependency không pin có thể tạo artifact khác lần trước.
- Một container cũ có thể tiếp tục chạy image ID trước đó trong khi tag đã trỏ sang image mới.
- Không có digest/commit mapping sẽ khó xác minh rollback dùng đúng binary.
- `--no-cache` không thay các kiểm soát provenance/scanning/secrets.

Sử dụng **tag version và digest** phù hợp; ghi lại builder, source commit, dependency lockfile, thời điểm build và kết quả kiểm thử bảo mật.

### 17.3. Bí mật build và runtime

- Không đưa token/password trong Dockerfile `ARG` hoặc `ENV`; dùng BuildKit secret mount khi cần trong build.
- Không in toàn bộ `docker compose config` hoặc `docker inspect .Config.Env` vào CI log công khai nếu có thể chứa secrets.
- Dùng Compose secrets hoặc secret manager khi app hỗ trợ, hạn chế quyền truy cập Docker Engine.
- Không dùng `--force-recreate` làm “biện pháp bảo mật” thay cho cập nhật dependency, scan image và rotate secret.

### 17.4. Kiểm tra sau deploy, không chỉ sau build

Build có thể hoàn tất nhưng ứng dụng mới không khởi động được do config/runtime, permission, volume/schema hoặc dependency không tương thích. Pipeline nên xác minh:

- Tag và image ID/digest của container sau recreate.
- Health/readiness và endpoint version thực tế.
- Error rate, request latency, queue/transaction health.
- Dữ liệu volume/database không bị mất/migration không tương thích.
- Khả năng đưa traffic trở lại bản trước nếu rollout thất bại.

## 18. Checklist áp dụng trước khi nhấn Enter

Trước một lệnh thao tác Compose trong môi trường có dữ liệu quan trọng:

- [ ] Đang dùng đúng Docker Engine/context và Compose project.
- [ ] Đã kiểm tra chính xác `compose.yaml`, các file `-f`, project name, profile và env.
- [ ] Biết service dùng **build context** hay **image registry**, policy nào áp dụng.
- [ ] Đã xác nhận source/Dockerfile/.dockerignore có chứa file vừa sửa.
- [ ] Đã xác định build cache có hợp lý hay thật sự cần `--no-cache`/`--pull`.
- [ ] Hiểu `build` không tự recreate; `restart` không áp dụng image/config mới.
- [ ] Biết `up` sẽ so sánh image/config hiện tại và có thể recreate.
- [ ] Chỉ dùng `--force-recreate` khi đã chấp nhận làm mất writable layer.
- [ ] Không dùng `--renew-anon-volumes`, `down --volumes` hay `prune --volumes` khi chưa xác minh dữ liệu.
- [ ] Có backup hoặc kế hoạch giữ named volumes cho database và file upload.
- [ ] Healthcheck, graceful stop, network/port mapping, dependency đã được đánh giá.
- [ ] Có đủ capacity và routing phù hợp nếu yêu cầu tránh downtime.
- [ ] Đã ghi image ID/digest, container ID và cấu hình phiên bản trước.
- [ ] Có kiểm tra health/version/log/dữ liệu sau thay đổi và quy trình rollback.

## 19. Bài tập tổng hợp và tự đánh giá

**Tình huống:** một nhóm Java chạy API và PostgreSQL qua Docker Compose. Họ sửa code Java, chạy `docker compose build api`, rồi `docker compose restart api`. Endpoint vẫn trả version cũ. Một thành viên định chạy `docker compose down --volumes` để “xóa cache”; trong khi PostgreSQL đang lưu dữ liệu người dùng ở named volume. Cùng lúc, người khác sửa `DB_URL` trong `.env` nhưng chỉ restart container API. Hãy xác định sai lầm và xây lại quy trình triển khai an toàn.

### 19.1. Bài tập theo trình tự

| Bước | Minh chứng/việc phải làm | Câu hỏi cần giải thích |
|---|---|---|
| 1 | Vẽ source → build → image → container → volume | Vì sao image mới không thay được process container cũ ngay lập tức? |
| 2 | Xem `docker compose config` và build context | Code vừa sửa có thực sự được đưa vào image không? |
| 3 | Chạy Lab A và ghi container ID, image ID | Phân biệt identity của image và container |
| 4 | Chạy `build` sau khi sửa index v1 → v2 | Tại sao HTTP vẫn trả v1? |
| 5 | Chạy `restart` rồi kiểm tra lại | Vì sao ID và code vẫn cũ? |
| 6 | Chạy `up -d` để áp dụng image mới | Khi nào ID đổi? Named volume có còn file không? |
| 7 | Đổi `.env` rồi chỉ `restart` | Tại sao container có thể vẫn giữ giá trị cũ? |
| 8 | Xem `config --hash` và chạy lại `up` | Khi nào config có hiệu lực làm Compose recreate? |
| 9 | Bật bind mount cùng đường dẫn file đã COPY | Vì sao rebuild có thể không thay file đang thấy trong container? |
| 10 | So sánh `--build`, `--force-recreate`, `--no-build`, `--no-recreate` | Mỗi cờ điều khiển build/recreate ở tầng nào? |
| 11 | Thiết kế pull image version/digest từ registry | Vì sao pull không đồng nghĩa container đã cập nhật? |
| 12 | Lập phương án bảo vệ PostgreSQL volume và rollout | Vì sao `down --volumes` không phải giải pháp sửa cache? |

### 19.2. Câu hỏi tự kiểm tra nhanh

- **`docker compose build` có thay ngay image đang dùng bởi container đang chạy không?** Không. Nó xây image; container cũ vẫn tham chiếu image ID cũ.
- **`docker compose restart` có tự dùng image được build sau khi container đã tạo không?** Không; restart là cùng container.
- **`docker compose up -d` có thể làm gì nếu image hoặc service config thay đổi?** Dừng và recreate container để áp dụng trạng thái mới.
- **`up -d --build` có luôn tạo container ID mới không?** Không; build có thể cho kết quả image/config không khác.
- **Muốn recreate dù image/config không đổi dùng gì?** `docker compose up -d --force-recreate SERVICE`.
- **`--force-recreate` có đồng nghĩa rebuild image không?** Không; muốn build thì dùng `--build` hoặc `build` riêng.
- **`--no-build` có giống `--no-recreate` không?** Không; một cờ chặn build, cờ kia chặn thay container đã có.
- **Thay `.env` rồi restart có tự nạp lại environment container không?** Không; cần model thay đổi có hiệu lực và áp dụng qua recreate.
- **Thay file host được bind mount có cần build lại image không?** Không nhất thiết; container đọc từ host mount. Ứng dụng có thể cần reload.
- **Thay file được `COPY` vào image có cần build không?** Có, nếu muốn nội dung mới nằm trong image.
- **`--no-cache` có làm container tự recreate không?** Không; nó là tùy chọn của builder.
- **`docker compose pull` có thay container cũ ngay không?** Không; vẫn cần `up` để áp dụng.
- **Dùng cùng tag nhưng image ID đã đổi có thể làm Compose recreate không?** Có; tag trỏ image ID mới, Compose có thể phát hiện thay đổi.
- **Một named volume có chắc mất sau `up` recreate không?** Không; thông thường nó được giữ nếu không bị xóa và vẫn gắn cùng nguồn.
- **Vì sao `docker compose down --volumes` nguy hiểm?** Nó có thể xóa dữ liệu volume thuộc project.
- **Thế nào là bằng chứng tốt rằng service đang chạy v2?** Container ID/image ID/digest tương ứng, endpoint version, health và log/runtime đã kiểm tra.
- **Nếu cần zero-downtime deployment thì chỉ dùng `up --build` đã đủ chưa?** Chưa; cần instance song song, routing, readiness, graceful stop và rollback.

**Kết luận:** **Build hoặc pull tạo/cập nhật image; restart chỉ khởi động lại container cũ; còn `docker compose up` mới đối chiếu image và cấu hình để quyết định giữ hay recreate container.** Việc recreate đổi container ID và writable layer, nhưng named volume/bind mount có vòng đời riêng. Để vận hành an toàn, hãy kiểm tra đúng context/project, đo bằng image ID và container ID, phân biệt cache với mount, bảo vệ dữ liệu, và triển khai phiên bản mới theo quy trình có healthcheck, dừng mềm và khả năng rollback.

## Tài liệu tham khảo chính thức

- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): điều kiện recreate khi cấu hình/image thay đổi và các cờ `--build`, `--force-recreate`, `--no-recreate`, `--no-build`, `-V`.
- [Docker Docs — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/): build/rebuild service, `--no-cache`, `--pull` và build args.
- [Docker Docs — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/): restart không áp dụng các thay đổi cấu hình Compose mới.
- [Docker Docs — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/): pull image nhưng chưa thay container đang chạy.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): render cấu hình cuối, hash, image list và nội suy biến môi trường.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/): dùng cache, Dockerfile, `.dockerignore` và phân biệt `--pull`/`--no-cache`.
- [Docker Docs — Compose Build Specification](https://docs.docker.com/reference/compose-file/build/): build context, Dockerfile, build args, target, build cache và policy liên quan.

Các khả năng như `config --hash`, `up --wait`, `watch` và semantics `pull_policy` có thể phụ thuộc phiên bản Docker Compose/Engine. Khi triển khai hệ thống thật, luôn đối chiếu `docker compose version` và kết quả của chính câu lệnh dùng trong môi trường đích.
