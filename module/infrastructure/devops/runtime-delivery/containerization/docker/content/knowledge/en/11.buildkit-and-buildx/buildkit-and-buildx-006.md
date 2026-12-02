# Bind mount trong bước dựng và phạm vi tồn tại

Khi đóng gói ứng dụng bằng Dockerfile, không phải file nào cần **đọc lúc build** cũng phải được **sao chép vào image**. Mã nguồn, bộ kiểm thử, schema hay tài nguyên đầu vào đôi khi chỉ phục vụ việc biên dịch hoặc tạo artifact. BuildKit cho phép đưa những file đó vào **một lệnh `RUN`** dưới dạng **bind mount tạm thời**, sau đó chỉ giữ lại kết quả được ghi **ngoài** vùng mount.

Kỹ thuật này khác với bind mount khi chạy container bằng `docker run -v` hoặc `docker compose up`. Nó cũng khác cache mount dùng để tái sử dụng dữ liệu qua nhiều lần build. Hiểu rõ **nguồn dữ liệu, nơi được mount, quyền ghi và thời điểm mount bị tháo** giúp tránh Dockerfile tạo image thiếu file, build không tái lập hoặc làm lộ dữ liệu không cần thiết.

Bài này thuộc chương **BuildKit và Buildx** của mô-đun Docker. Sau khi học, bạn có thể sử dụng `RUN --mount=type=bind`, phân biệt `source`/`target`/`from`/`rw`, giải thích vì sao dữ liệu trong bind mount không tồn tại ở bước `RUN` kế tiếp, kết hợp cache mount khi cần, và chẩn đoán lỗi khi build trên máy cá nhân hoặc CI.

## 1. Bind mount trong bước dựng là gì?

**Bind mount trong build** là cách BuildKit đưa một file hoặc thư mục từ **build context**, **build stage**, **image** hoặc **named build context** vào filesystem của môi trường đang thực hiện một lệnh `RUN`. Tiến trình chạy lệnh đó có thể đọc dữ liệu tại đường dẫn đã mount mà không phải tạo một lớp `COPY` chứa toàn bộ dữ liệu nguồn.

Ví dụ tối giản:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23
RUN mkdir -p /out
RUN --mount=type=bind,source=input.txt,target=/input.txt,readonly \
    cp /input.txt /out/result.txt
CMD ["cat", "/out/result.txt"]
```

Ở ví dụ này:

- `input.txt` là file trong **build context** được cung cấp cho lệnh build.
- `/input.txt` là nơi file xuất hiện **bên trong môi trường thực thi của lệnh `RUN`**.
- `readonly` xác nhận chỉ đọc, cũng là chế độ mặc định của bind mount khi build.
- `/out/result.txt` nằm **ngoài mount**, vì vậy file được tạo có thể trở thành một phần của kết quả build.
- Sau khi lệnh `RUN` kết thúc, `/input.txt` **không còn được mount** ở bước kế tiếp và không tự xuất hiện trong image cuối cùng.

Để build thành công, bạn phải có file `input.txt` trong thư mục build context, ví dụ cùng thư mục với Dockerfile, rồi chạy:

```bash
docker buildx build --load -t bind-hello:1.0 .
docker run --rm bind-hello:1.0
```

Lệnh `--load` phù hợp cho ví dụ **một nền tảng** để đưa image vào image store của Docker Engine đang sử dụng. Kết quả chạy sẽ in nội dung `input.txt` đã được sao chép sang `/out/result.txt`; bản thân mount `/input.txt` không được lưu trong image.

### Mô hình các vùng dữ liệu

```mermaid
flowchart TB
    CTX["Build context: input.txt, src/"] --> BM["Bind mount tạm vào /inputs"]
    STG["Filesystem của build stage"] --> RUN["RUN: đọc /inputs, tạo /out/app"]
    BM --> RUN
    RUN --> LAYER["Kết quả layer: /out/app"]
    LAYER --> NEXT["RUN tiếp theo hoặc COPY --from"]
    BM -.->|Tháo khi RUN kết thúc| X["Không còn hiện diện"]
```

**Điểm phân biệt:** filesystem của build stage và các thay đổi được ghi vào layer của nó **không cùng phạm vi tồn tại** với nội dung mount tạm. Mặc dù trong một lệnh `RUN` chúng cùng xuất hiện dưới một cây đường dẫn, BuildKit quản lý chúng khác nhau.

## 2. Cú pháp `RUN --mount=type=bind` và ý nghĩa từng tùy chọn

Cú pháp thường dùng:

```dockerfile
RUN --mount=type=bind,source=<source-path>,target=<destination-path>,readonly \
    <command>
```

| Tùy chọn | Ý nghĩa | Giá trị điển hình |
| --- | --- | --- |
| `type=bind` | Chọn bind mount cho lệnh `RUN`; với `RUN --mount`, `bind` là loại mặc định nếu không nêu `type` | `type=bind` |
| `target`, `dst`, `destination` | Đường dẫn **trong môi trường build** nơi dữ liệu được mount | `target=/src`, `target=/tmp/input.json` |
| `source` | File/thư mục nguồn **bên trong nguồn được chỉ bởi `from`** | `source=.`, `source=src`, `source=/artifacts` |
| `from` | Build context, stage, image hoặc named context được lấy làm gốc nguồn; bỏ trống thì mặc định là **build context hiện tại** | `from=builder`, `from=assets` |
| `readonly` hoặc `ro` | Chỉ cho phép đọc trong mount | `readonly` |
| `rw` hoặc `readwrite` | Cho phép ghi **tạm trong lệnh `RUN`**, nhưng nội dung được ghi không được lưu vào layer/image | `rw` |

Một số quy tắc thực hành:

1. `target` là **đường dẫn bên trong build container**, không phải đường dẫn trên máy phát triển.
2. Khi không có `from`, `source` được hiểu trong **build context**, không phải đường dẫn host tùy ý bên ngoài context.
3. Khi có `from=builder`, `source` được lấy từ filesystem của build stage `builder`, không còn mặc định là context.
4. Một lệnh `RUN` có thể có **nhiều `--mount`**, chẳng hạn một bind mount chỉ đọc cho mã nguồn và hai cache mount cho compiler.
5. Không nên dùng `rw` chỉ vì lệnh báo lỗi ghi file. Hãy cân nhắc để artifact cần giữ ở đường dẫn **ngoài mount**.

### Build context không nhất thiết là thư mục chứa Dockerfile

Ví dụ:

```bash
# Dockerfile ở docker/Dockerfile; dấu chấm cuối là context gốc của dự án.
docker buildx build -f docker/Dockerfile --load -t sample:1.0 .
```

Nếu Dockerfile có `source=src`, nó đọc từ `src/` của **build context `.`**, không mặc nhiên từ `docker/src/`. Việc thay đổi `-f` chỉ thay file định nghĩa build, không tự thay đổi đường dẫn gốc của context.

Nếu muốn cung cấp một nguồn bên ngoài context mặc định, hãy khai báo **named build context** bằng cơ chế Buildx hỗ trợ, thay vì giả định `source=C:\somewhere` hay `source=/home/me/secret` sẽ mount tùy ý từ host.

## 3. Phạm vi tồn tại: chỉ trong đúng một lệnh `RUN`

Đây là đặc tính quan trọng nhất của build-time bind mount:

| Thời điểm | File nguồn trong bind mount | File output ghi ngoài mount |
| --- | --- | --- |
| Trước lệnh `RUN --mount` | Chưa được mount vào stage tại `target` | Chưa có nếu chưa tạo |
| Trong lệnh `RUN --mount` | Đọc được; có thể ghi tạm nếu khai báo `rw` | Được tạo/sửa như file bình thường của build stage |
| Ngay khi `RUN` kết thúc | **Mount bị tháo**; dữ liệu nguồn không tự được commit vào layer | Kết quả có thể được lưu trong layer của stage |
| Lệnh `RUN` kế tiếp | Không còn mount cũ trừ khi khai báo mount mới | Có thể dùng output từ lệnh trước |
| Image cuối cùng / khi `docker run` | Không có mount build-time | Có output nếu nằm trong final stage hoặc được `COPY --from` |

Hình dung mỗi lệnh `RUN --mount` như một **phiên mượn dữ liệu đầu vào**, không phải thao tác “thêm ổ đĩa vào image vĩnh viễn”.

### 3.1. Ghi ở trong mount và ghi ở ngoài mount

```dockerfile
RUN --mount=type=bind,source=.,target=/src,readonly \
    sh -c 'cat /src/message.txt > /out/result.txt'
```

Lệnh đọc `/src/message.txt` và tạo `/out/result.txt` **ngoài mount**. Nếu `/out` đã tồn tại và có quyền ghi, file kết quả được lưu trong layer.

Ngược lại:

```dockerfile
RUN --mount=type=bind,source=.,target=/src,readonly \
    sh -c 'echo generated > /src/generated.txt'
```

Lệnh này sẽ thất bại do bind mount mặc định **chỉ đọc**. Nếu chuyển thành `rw`, lệnh có thể ghi tạm, nhưng file `/src/generated.txt` **không trở thành output bền vững**. Không thể dùng lệnh `RUN` kế tiếp để đọc file vừa tạo trong mount nếu chưa sao chép nó ra ngoài.

### 3.2. Mount có thể che nội dung thư mục đích

Giả sử build stage đã có file `/workspace/original.txt`. Nếu một lệnh `RUN` mount build context vào `/workspace`, file `original.txt` có thể **tạm thời không nhìn thấy** vì mount che nội dung thư mục đích. Khi lệnh kết thúc và mount bị tháo, nội dung stage ban đầu lại xuất hiện.

Đây không phải lỗi `COPY` hay dữ liệu bị xóa. Nó là hành vi mount thường gặp ở Linux. Khi chọn `target`, nên dùng đường dẫn riêng như `/src` hoặc `/inputs` để tránh che file của build stage ngoài ý muốn.

## 4. Lab 1 — Kiểm chứng mount tạm, thư mục bị che và output được giữ

Phòng lab dùng `alpine:3.23` và chỉ cần Docker Engine/Buildx có khả năng chạy Linux image, tải image cơ sở và thực thi BuildKit. Các lệnh nhiều dòng được viết theo cú pháp shell POSIX/Bash; nếu dùng PowerShell, hãy đổi cú pháp nối dòng hoặc viết lệnh trên một dòng.

### Bước 1. Tạo thư mục dự án

```text
bind-mount-lab/
├── Dockerfile
├── .dockerignore
└── message.txt
```

Nội dung `message.txt`:

```text
Xin chao tu build context!
```

Nội dung `.dockerignore`:

```dockerignore
.git
*.log
tmp/
.env
.env.*
```

Các quy tắc trên chỉ là mẫu cho bài lab; dự án thực cần giữ lại những file thực sự phục vụ build. Không ignore `message.txt` vì ví dụ cần bind mount file đó.

### Bước 2. Viết Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

# Dữ liệu có sẵn trong filesystem của stage:
RUN mkdir -p /inputs /out \
    && printf 'original stage file\n' > /inputs/original.txt

# Khi mount context lên /inputs, original.txt bị che trong RUN này.
RUN --mount=type=bind,source=.,target=/inputs,readonly \
    sh -eu -c '\
      test -f /inputs/message.txt; \
      test ! -e /inputs/original.txt; \
      cp /inputs/message.txt /out/copied-message.txt; \
      printf "inside mount: "; cat /inputs/message.txt'

# Mount đã biến mất; nội dung stage ban đầu được nhìn thấy lại.
RUN test -f /inputs/original.txt \
    && test ! -e /inputs/message.txt \
    && test -f /out/copied-message.txt

CMD ["cat", "/out/copied-message.txt"]
```

**Giải thích từng bước:**

- `RUN` thứ nhất tạo `/inputs/original.txt` và thư mục `/out` trong layer của stage.
- `RUN --mount` gắn **build context** vào `/inputs`. Trong bước này, `message.txt` có sẵn; `original.txt` bị che tạm.
- `cp` đưa file cần giữ từ `/inputs` sang `/out`, tức đường dẫn **ngoài** mount.
- `RUN` tiếp theo xác nhận mount đã tháo, `original.txt` trở lại, `message.txt` không còn tại `/inputs`, nhưng `/out/copied-message.txt` vẫn tồn tại.

### Bước 3. Build và chạy

Từ thư mục `bind-mount-lab`:

```bash
docker buildx build --progress=plain --load \
  -t bind-mount-lab:1.0 .

docker run --rm bind-mount-lab:1.0
```

Kết quả cuối cùng dự kiến:

```text
Xin chao tu build context!
```

Nếu điều kiện kiểm thử ở `RUN` thứ ba không đúng, quá trình build thất bại ngay tại bước đó. Đây là một **assertion có chủ đích** để chứng minh phạm vi mount.

### Bước 4. Kiểm tra image sau build

```bash
docker run --rm bind-mount-lab:1.0 \
  sh -c 'ls -la /inputs /out; cat /out/copied-message.txt'
```

Trong image cuối, `/inputs` chỉ còn dữ liệu của stage, còn file `message.txt` từ context không nằm trực tiếp tại đó. File `/out/copied-message.txt` có mặt vì đã được **chủ động sao chép ra ngoài mount**.

**Rút ra:** “Bind mount không tồn tại trong image” **không có nghĩa** ứng dụng không thể đưa nội dung từ mount vào image. Nếu lệnh `RUN` sao chép, giải nén, biên dịch hoặc ghi dữ liệu ra ngoài mount, **output đó vẫn được lưu**. Vì vậy vẫn cần đánh giá nguy cơ lộ dữ liệu trong output build.

## 5. Lab 2 — `rw` cho phép ghi tạm, không tạo output bền

Một số công cụ build cố ghi file tạm ngay vào cây mã nguồn. BuildKit hỗ trợ `rw` hoặc `readwrite` trên bind mount, nhưng các thay đổi bên trong mount **được loại bỏ sau lệnh `RUN`** và **không ghi ngược về build context gốc**.

Trong thư mục Lab 1, tạo thêm file `Dockerfile.rw`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

RUN mkdir -p /export

RUN --mount=type=bind,source=.,target=/source,rw \
    sh -eu -c '\
      printf "temporary\n" > /source/generated.txt; \
      test -f /source/generated.txt; \
      cp /source/message.txt /export/kept.txt'

# File tạm trong mount không còn ở RUN tiếp theo.
RUN test ! -e /source/generated.txt \
    && test -s /export/kept.txt

CMD ["cat", "/export/kept.txt"]
```

Build:

```bash
docker buildx build --progress=plain --load \
  -f Dockerfile.rw -t bind-mount-rw-lab:1.0 .

docker run --rm bind-mount-rw-lab:1.0
```

Quan sát:

- Trong `RUN --mount`, file `/source/generated.txt` tồn tại vì mount khai báo `rw`.
- Ở `RUN` tiếp theo, file đó **không tồn tại**. Việc tạo file `/source/generated.txt` không biến nó thành layer của image.
- `/export/kept.txt` **tồn tại**, vì được ghi ngoài mount.
- Trong thư mục dự án trên host, bạn không nên thấy file `generated.txt` mới do BuildKit phản hồi ngược từ `rw`. Đây không phải runtime bind mount hai chiều tới host.

Khi sử dụng `rw`, cần phân biệt **đã ghi được file trong lúc lệnh thực thi** với **file được giữ làm output**. Với compiler có tùy chọn thư mục output, thường an toàn và rõ ràng hơn nếu giữ mã nguồn chỉ đọc và cấu hình output sang `/out`.

**Không dùng `rw` để lưu dependency, cache package hay artifact cần tái sử dụng.** Những nhu cầu đó thuộc về layer output, cache mount hoặc nơi xuất artifact được thiết kế riêng.

## 6. Lab 3 — Dùng source mount để biên dịch Go mà không COPY cả project

Kịch bản thực tế điển hình là dùng mã nguồn làm **đầu vào tạm** cho compiler, sau đó chỉ đưa binary vào runtime image. Phòng lab này sử dụng Go vì có thể biên dịch một chương trình nhỏ thành executable dễ kiểm chứng.

### Bước 1. Chuẩn bị dự án Go

```text
go-bind-demo/
├── Dockerfile
├── go.mod
├── main.go
└── .dockerignore
```

File `go.mod`:

```go
module example.com/go-bind-demo

go 1.25
```

File `main.go`:

```go
package main

import "fmt"

func main() {
    fmt.Println("BuildKit bind mount: hello")
}
```

File `.dockerignore`:

```dockerignore
.git
*.log
tmp/
bin/
.env
.env.*
```

### Bước 2. Tạo Dockerfile dùng bind mount

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.25-alpine AS build

WORKDIR /work
RUN mkdir -p /out

# Mã nguồn chỉ có mặt trong RUN này.
RUN --mount=type=bind,source=.,target=/src,readonly \
    --mount=type=cache,target=/root/.cache/go-build \
    sh -eu -c 'cd /src && CGO_ENABLED=0 go build -trimpath -o /out/hello .'

# Stage cuối không mang Go toolchain hoặc cây mã nguồn.
FROM scratch
COPY --from=build /out/hello /hello
ENTRYPOINT ["/hello"]
```

**Vì sao cách này hoạt động?**

1. BuildKit tạm đưa `main.go` và `go.mod` từ context vào `/src` của stage `build`.
2. Compiler làm việc trong `/src` nhưng đặt binary tại `/out/hello`, **ngoài bind mount**.
3. `/out/hello` tồn tại trong filesystem của build stage sau khi `RUN` hoàn thành.
4. `COPY --from=build` mang **binary đã biên dịch** vào image `scratch` cuối cùng.
5. Runtime image **không chứa toàn bộ mã nguồn** chỉ vì compiler từng đọc nó qua bind mount.

Ở đây `--mount=type=cache,target=/root/.cache/go-build` là **cache mount khác loại**, hỗ trợ compiler cache qua các lần build; nó **không làm thay đổi vòng đời** của source bind mount. Chương trình không có dependency ngoài nên không cần mount module cache trong ví dụ cơ bản.

### Bước 3. Build và chạy

```bash
docker buildx build --progress=plain --load \
  -t go-bind-demo:1.0 .

docker run --rm go-bind-demo:1.0
```

Đầu ra dự kiến:

```text
BuildKit bind mount: hello
```

### Bước 4. Tìm hiểu image cuối

Image `scratch` không có shell, nên lệnh như `docker run go-bind-demo:1.0 sh` hoặc `docker exec ... ls` **không phải cách kiểm tra phù hợp**. Có thể xem metadata và lịch sử:

```bash
docker image inspect \
  --format 'OS={{.Os}} ARCH={{.Architecture}} CMD={{json .Config.Cmd}}' \
  go-bind-demo:1.0

docker image history go-bind-demo:1.0
```

Các lệnh này chỉ cho thông tin metadata/hình thức build; muốn xác minh chính xác nội dung image có thể dùng công cụ inspect filesystem chuyên dụng hoặc tạo test phù hợp trong pipeline. Với chương trình minh họa, việc chạy thành công và Dockerfile `COPY --from=build /out/hello` cho thấy binary đã được đưa sang final stage.

**Lưu ý về đa kiến trúc:** ví dụ build mặc định cho platform mà builder đang dùng. Nếu muốn publish cả `linux/amd64` và `linux/arm64`, cần cấu hình Buildx và cách biên dịch Go theo `TARGETOS`/`TARGETARCH`, rồi kiểm thử các biến thể. Bind mount **không tự giải quyết** bài toán kiến trúc CPU.

## 7. Bind mount so với `COPY`: nên chọn cách nào?

`COPY` và bind mount phục vụ hai ý định khác nhau:

| Tiêu chí | `COPY`/`ADD` trong Dockerfile | `RUN --mount=type=bind` |
| --- | --- | --- |
| Mục đích | **Thêm dữ liệu vào filesystem của stage** | **Đọc dữ liệu tạm trong một RUN** |
| Phạm vi tồn tại | File được sao chép có thể có mặt ở các bước sau và layer tương ứng | Mount biến mất ngay sau RUN |
| Dữ liệu trong cache/layer | Đầu vào được đưa vào kết quả snapshot/layer theo thiết kế build | Nội dung mount **không tự trở thành layer**, chỉ output ngoài mount được lưu |
| Dùng khi | File cần hiện diện ở runtime hoặc ở nhiều bước build | File chỉ cần làm đầu vào cho một thao tác |
| Thay đổi file nguồn | Có thể làm invalidation của bước COPY và bước phụ thuộc | Có thể làm invalidation của RUN dùng mount |
| Rủi ro | COPY rộng dễ đưa file dư thừa/secret vào image | RUN vẫn có thể **cố ý hoặc vô tình** sao chép secret ra ngoài mount |
| Có tự đưa dữ liệu về host không? | Không | Không, kể cả `rw` trong build-time bind mount |

### Khi `COPY` phù hợp hơn

```dockerfile
FROM alpine:3.23
WORKDIR /app
COPY config.yml ./config.yml
CMD ["cat", "/app/config.yml"]
```

Nếu ứng dụng thực sự cần `config.yml` khi chạy, file phải có mặt trong image hoặc được cấp qua mount/config lúc chạy. Bind mount chỉ dùng trong `RUN` **không đáp ứng** nhu cầu đọc file tại runtime.

### Khi bind mount phù hợp hơn

```dockerfile
FROM alpine:3.23
RUN mkdir -p /out
RUN --mount=type=bind,source=source.txt,target=/tmp/source.txt,readonly \
    sh -c 'tr "[:lower:]" "[:upper:]" < /tmp/source.txt > /out/upper.txt'
CMD ["cat", "/out/upper.txt"]
```

File `source.txt` chỉ phục vụ chuyển đổi. Image chỉ cần `/out/upper.txt`. Dùng bind mount giúp không phải sao chép file nguồn vào layer chỉ để chạy một lệnh xử lý.

### Không có bảo đảm “bind mount luôn nhanh hơn”

Bind mount có thể **giảm dữ liệu trung gian trong layer/cache** và hữu ích với source tree lớn, nhưng thời gian build còn phụ thuộc tải context, mạng tới remote builder, hiệu năng filesystem, compiler và cache của các bước khác. Nếu chỉ mount một file nhỏ hoặc build rất đơn giản, khác biệt có thể không đáng kể.

Tối ưu nên dựa trên mục tiêu: **giữ image/cache không chứa source không cần thiết**, giảm work lặp và tăng khả năng tái lập, chứ không phải thay mọi `COPY` bằng bind mount.

## 8. Tác động đến cache khi file trong mount thay đổi

Một hiểu nhầm phổ biến là vì file được mount tạm và không nằm trong layer nên **thay đổi file đó không ảnh hưởng cache**. Trên thực tế, BuildKit xem các đầu vào của lệnh `RUN --mount=type=bind` khi quyết định có tái sử dụng cache kết quả hay không.

Ví dụ:

```dockerfile
RUN --mount=type=bind,source=src,target=/src,readonly \
    sh -c 'my-compiler /src/main.src -o /out/app'
```

Nếu file đầu vào có liên quan thay đổi, kết quả cũ có thể không còn phù hợp và bước build phải chạy lại. Đây là hành vi **đúng**: nếu không, image có nguy cơ chứa binary không phản ánh mã nguồn mới.

| Tình huống | Kỳ vọng hợp lý | Lưu ý |
| --- | --- | --- |
| Build lại cùng Dockerfile và input, cache còn tồn tại | `RUN` có thể được báo `CACHED` | Không nhất thiết mount/compile lại khi đã có kết quả cache phù hợp |
| Sửa nội dung file được dùng bởi bind mount | Bước phụ thuộc cần được tính lại | Kiểm tra bằng `--progress=plain` |
| Sửa file nằm ngoài context hoặc bị `.dockerignore` loại trừ | Không trở thành đầu vào của mount context thông thường | Nếu build phụ thuộc file đó, cần cung cấp qua context thích hợp |
| Đổi build argument ảnh hưởng compiler | Có thể làm cache miss ở bước sử dụng argument | Cần khai báo biến và dependency rõ ràng |
| Đổi builder hoặc CI runner mới không có cache | Có thể chạy lại dù không đổi file | Cache là tối ưu hóa, không phải một phần logic bắt buộc |
| Dùng `--no-cache` | Buộc bỏ qua instruction cache thông thường | Hữu ích khi điều tra nhưng không phải giải pháp tối ưu hằng ngày |

Đối với `RUN` có bind mount, Docker tính checksum dựa trên metadata liên quan của các file tham gia. **Thay đổi chỉ riêng mtime không nhất thiết làm mất cache**; nên sửa nội dung có chủ đích khi muốn kiểm chứng việc invalidation.

### Dùng Buildx để quan sát

```bash
docker buildx build --progress=plain --load -t bind-mount-lab:1.0 .
```

Chạy lệnh lần hai với đầu vào giữ nguyên, rồi sửa nội dung `message.txt` và chạy lại. Theo dõi:

- Lần hai có thể hiển thị `CACHED` cho bước `RUN --mount`.
- Sau khi sửa `message.txt`, bước dùng source có thể chạy lại và output `/out/copied-message.txt` được cập nhật.
- Các bước không phụ thuộc vào thay đổi có thể tiếp tục dùng cache.

**Đừng xem một dòng `CACHED` là bằng chứng rằng compiler đã chạy lại.** Cache hit nghĩa là BuildKit đã dùng kết quả có sẵn; muốn kiểm tra artifact, chạy image hoặc so sánh nội dung output.

## 9. `.dockerignore` và đường biên của build context

Bind mount từ build context chỉ nhìn thấy dữ liệu mà BuildKit nhận qua cơ chế context. File bị loại bằng `.dockerignore` **không tự xuất hiện** trong mount chỉ vì file đó đang có trên máy phát triển.

Ví dụ:

```dockerignore
.git
node_modules
.env
.env.*
*.log
tmp/
```

Nếu Dockerfile yêu cầu:

```dockerfile
RUN --mount=type=bind,source=.env,target=/run/input.env,readonly \
    cat /run/input.env
```

Lệnh có thể thất bại vì `.env` **không nằm trong build context**, do đã bị ignore. Nhưng **đừng bỏ ignore và mount bí mật bằng `type=bind` chỉ để chữa lỗi**. Nếu file là secret, dùng `type=secret` với cơ chế cung cấp secret của Buildx.

### Build context khác đường dẫn tùy ý trên host

Lệnh:

```bash
docker buildx build -f docker/Dockerfile .
```

chỉ định context gốc là `.`. Ngay cả khi Dockerfile ở `docker/`, `source=src` vẫn giải quyết từ **context gốc**, không phải thư mục chứa Dockerfile. Với remote builder, context có thể được chuyển tới builder qua một kênh khác; mount trong build **không đơn giản là mở trực tiếp thư mục tuyệt đối của host chạy CLI**.

Một số nguồn có thể là Git context, named context hay image/stage. Vì vậy, khi điều tra đường dẫn nguồn, phải xác nhận **loại context** và quyền truy cập thực tế của builder.

## 10. Mount từ build stage và named build context

`from` mở rộng kỹ thuật này ngoài context mặc định. Nó cho phép dùng **artifact của một stage trước** hoặc một **context được đặt tên** như đầu vào tạm.

### 10.1. Mount từ một stage đã tạo artifact

Ví dụ độc lập:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23 AS generator
RUN mkdir -p /artifacts \
    && printf 'release=1.0\n' > /artifacts/build-info.txt

FROM alpine:3.23 AS final
RUN mkdir -p /result
RUN --mount=type=bind,from=generator,source=/artifacts,target=/inputs,readonly \
    cp /inputs/build-info.txt /result/build-info.txt
CMD ["cat", "/result/build-info.txt"]
```

Ở đây `source=/artifacts` được lấy từ stage `generator`. Trong stage `final`, các file chỉ có mặt tại `/inputs` **khi lệnh `RUN` chạy**; file `/result/build-info.txt` được giữ lại vì đã sao chép ra ngoài mount.

**So sánh `COPY --from=generator`:** nếu mục tiêu chỉ là lấy `build-info.txt` vào final image, `COPY --from=generator /artifacts/build-info.txt /result/build-info.txt` thường đơn giản hơn. Bind mount có ích khi chỉ cần đọc nhiều dữ liệu từ stage trước để **tạo ra một artifact khác**, không muốn đưa toàn bộ input đó vào filesystem layer.

### 10.2. Mount từ named build context

Giả sử dự án có hai thư mục:

```text
project/
├── Dockerfile
├── source.txt
└── resources/
    └── settings.txt
```

File `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23
RUN mkdir -p /out
RUN --mount=type=bind,from=resources,source=.,target=/resources,readonly \
    cp /resources/settings.txt /out/settings.txt
CMD ["cat", "/out/settings.txt"]
```

Gọi Buildx từ `project/`:

```bash
docker buildx build \
  --build-context resources=./resources \
  --progress=plain --load \
  -t named-context-demo:1.0 .

docker run --rm named-context-demo:1.0
```

`resources` là **tên context Buildx được khai báo**, không phải Docker volume hay Docker Compose service. Cách này giúp chỉ định rõ nguồn bổ sung thay vì phụ thuộc vào một đường dẫn ngoài build context không khai báo.

**Lưu ý:** khi đã có named context `resources`, `source=.` trong ví dụ được giải quyết **bên trong context đó**. Nếu không truyền `--build-context resources=...`, Docker không biết nguồn `resources` mà Dockerfile cần và build có thể thất bại hoặc thử giải quyết tên theo một cơ chế khác; phải khai báo nguồn rõ ràng.

## 11. So sánh các loại `RUN --mount` của BuildKit

Tên `mount` có thể gây nhầm lẫn vì BuildKit hỗ trợ nhiều loại khác nhau.

| Loại | Mục đích chính | Phạm vi dữ liệu | Có mặc định ghi được không? |
| --- | --- | --- | --- |
| `type=bind` | Cho lệnh `RUN` đọc file từ context/stage/image | Chỉ hiện diện trong một `RUN`; dữ liệu nguồn **không được commit** | **Không**, mặc định chỉ đọc; `rw` chỉ ghi tạm |
| `type=cache` | Lưu cache package/compiler giữa các lần build | Dữ liệu cache có thể được builder giữ và chia sẻ qua các lần build; có thể bị dọn | **Có**, tùy cấu hình `sharing`/quyền |
| `type=tmpfs` | Vùng tạm trong bộ nhớ cho một `RUN` | Biến mất sau bước, không thành layer | Thường có thể ghi, phụ thuộc cấu hình/quyền |
| `type=secret` | Cấp file/biến môi trường chứa secret cho build step | Tạm thời trong bước, không tự đưa secret vào image | Thường là nguồn đọc bí mật |
| `type=ssh` | Cho build step dùng SSH agent/key theo cơ chế an toàn hơn | Kết nối/khả năng xác thực trong bước | Phụ thuộc cơ chế SSH mount |

### Bind mount khác cache mount ở đâu?

```dockerfile
RUN --mount=type=bind,source=.,target=/src,readonly \
    --mount=type=cache,target=/root/.cache/go-build \
    sh -c 'cd /src && go build -o /out/app .'
```

Trong cùng lệnh:

- `/src` là **đầu vào mã nguồn tạm** từ context.
- `/root/.cache/go-build` là vùng **cache compiler** mà builder có thể dùng lại, không phải nơi phát hành artifact cuối.
- `/out/app` là **output thực tế** cần giữ trong filesystem stage.

Nếu cache compiler bị dọn, build phải vẫn có khả năng tạo đúng kết quả từ source và dependency hợp lệ. Không được coi dữ liệu cache là đầu vào bắt buộc để chương trình hoạt động.

### Bind mount khác secret mount ở đâu?

Không nên dùng:

```dockerfile
# KHÔNG khuyến nghị cho file chứa token:
RUN --mount=type=bind,source=.npmrc,target=/root/.npmrc,readonly \
    npm ci
```

Để lệnh trên đọc được file, người viết thường phải đưa `.npmrc` vào build context; điều đó tăng nguy cơ file bí mật bị xử lý ngoài ý muốn. Hãy dùng BuildKit secret:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev
```

Ví dụ build khi có file secret trên máy chạy CLI:

```bash
docker buildx build \
  --secret id=npmrc,src=.npmrc \
  --progress=plain --load -t app-with-private-deps:1.0 .
```

Vẫn phải có `package.json`/`package-lock.json` hợp lệ trong context cho ví dụ. Secret mount làm secret **không tự được lưu** vào layer; tuy nhiên một lệnh `RUN` không an toàn vẫn có thể cố tình in secret ra log hoặc ghi nó ra ngoài mount. Cần bảo vệ logging, đầu ra và quyền truy cập builder.

## 12. Build-time bind mount khác bind mount khi container chạy

Hai cú pháp có chữ `bind` nhưng **không cùng vòng đời**:

```dockerfile
# Bind mount trong quá trình BUILD:
RUN --mount=type=bind,source=.,target=/src,readonly \
    sh -c 'ls -la /src'
```

```bash
# Bind mount khi container đã được TẠO và CHẠY (ví dụ Linux host):
docker run --rm \
  --mount type=bind,src=/absolute/path/on/host,dst=/workspace \
  alpine:3.23 sh -c 'ls -la /workspace'
```

| Khía cạnh | Bind mount trong `RUN` của Dockerfile | Bind mount trong `docker run`/Compose |
| --- | --- | --- |
| Thời điểm | **Build image** | **Tạo và chạy container** |
| Nguồn | Context/stage/image/named context của BuildKit | Đường dẫn host được runtime/daemon mount hoặc cơ chế tương ứng |
| Vòng đời | **Một lệnh `RUN`** | Gắn theo cấu hình container khi container tồn tại/chạy |
| Quyền ghi mặc định | **Chỉ đọc** | Bind mount runtime thường **đọc/ghi** nếu không khai báo `readonly` |
| Dữ liệu ghi trong mount | `rw` cho phép ghi tạm, nhưng ghi bị bỏ sau `RUN` | Ghi lên bind mount có thể thay đổi file host và còn sau khi container bị xóa |
| Có trong image sau build không? | **Không** nếu chưa đưa dữ liệu ra ngoài mount | Runtime mount không sửa image gốc |
| Cấu hình ở đâu? | Dockerfile `RUN --mount` và tham số Buildx/context | `docker run --mount`, `-v` hoặc Compose `services.*.volumes` |

### Compose: `build.context` khác `services.*.volumes`

```yaml
services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
    image: bind-mount-lab:1.0
    volumes:
      - ./runtime-data:/data
```

`build.context` quy định **dữ liệu đầu vào cho quá trình build**; lệnh `RUN --mount=type=bind` trong Dockerfile sử dụng context đó. `volumes` ở service lại là **runtime mount**, chỉ được gắn khi container service được tạo và chạy, không tự xuất hiện khi `docker compose build` thực thi Dockerfile.

Lệnh minh họa:

```bash
docker compose build
docker compose run --rm app
```

Nếu Dockerfile cần `/data/config.json` ở bước build, không thể mặc định đọc từ `services.app.volumes`. Phải cung cấp thông tin cần thiết dưới dạng build context/named context hoặc secret phù hợp. Không nên dùng runtime volume như cơ chế lách phạm vi build.

## 13. Những lỗi thường gặp khi dùng build bind mount

### Quy trình kiểm tra nhanh

1. Xác định **lệnh build** và context cuối câu lệnh; kiểm tra `docker buildx build ... .` đang dùng thư mục nào làm context.
2. Kiểm tra `source` nằm trong nguồn nào: mặc định build context, hay `from=stage/named-context`.
3. Kiểm tra `.dockerignore` có loại file cần mount không.
4. Kiểm tra `target` là đường dẫn bên trong stage, có che thư mục sẵn có hay không.
5. Kiểm tra lệnh cần **đọc** hay cần **ghi**; bind mặc định chỉ đọc.
6. Kiểm tra output có được tạo **ngoài mount** để dùng cho bước sau không.
7. Build với `--progress=plain` để xem bước lỗi; nếu bị cache bỏ qua, điều tra bằng build có chủ đích thay vì sửa ngẫu nhiên.

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Build báo không thấy `source` | File nằm ngoài context, sai đường dẫn hoặc bị `.dockerignore` loại | Xác nhận context, đường dẫn tương đối và ignore rules |
| `/src/file.go` thấy ở một `RUN`, bước sau báo không có | Mount chỉ tồn tại **trong một RUN** | Khai báo mount lại hoặc lưu **output cần thiết** ra ngoài mount |
| `Read-only file system` khi compiler tạo file dưới `/src` | Bind mount mặc định `ro` | Chuyển output sang `/out`; chỉ dùng `rw` khi hiểu tính tạm thời |
| Đã dùng `rw` nhưng generated file mất | Ghi nằm trong mount nên bị bỏ khi RUN kết thúc | Sao chép artifact ra thư mục ngoài mount **ngay trong RUN đó** |
| File có sẵn ở `target` đột nhiên “mất” | Bind mount tạm **che nội dung thư mục đích** | Dùng đích mount riêng; kiểm tra lại sau RUN |
| Không có file nguồn trong runtime image | Bind mount không phải `COPY` | `COPY` file cần runtime hoặc copy output từ build stage |
| Có source mount nhưng vẫn build sai phiên bản | Cấu hình cache, ARG hoặc compiler dùng artifact cũ | Kiểm tra `--progress=plain`, input, cache key và output thực tế |
| Build trên local được nhưng CI không thấy file | CI có context, ignore rules hoặc named context khác | Khai báo đúng `--build-context`, xác định nguồn trong runner |
| File ở `services.*.volumes` không thấy trong Dockerfile | Nhầm runtime bind mount với build context | Dùng build context hoặc BuildKit mount thích hợp |
| Muốn đọc file host ngoài context bằng `source=/host/path` | `source` không tự cấp quyền truy cập host bất kỳ | Dùng named build context/secret có chủ đích |
| Dùng bind mount để cấp token | Dữ liệu nhạy cảm bị đưa vào context/đầu ra không kiểm soát | Dùng `type=secret` hoặc `type=ssh` |
| Build có `CACHED` dù mong compiler chạy lại | Cache kết quả RUN được tái sử dụng | Xác định input thực sự đổi chưa; dùng `--no-cache` có chủ đích khi kiểm thử |

### Cách đọc lỗi “không có file sau build”

Ví dụ sai:

```dockerfile
FROM alpine:3.23
RUN --mount=type=bind,source=src,target=/src,readonly \
    sh -c 'ls -la /src'
CMD ["cat", "/src/config.txt"]
```

`RUN` đọc được `/src` nên build có thể thành công; nhưng khi container chạy, `/src/config.txt` có thể không tồn tại vì mount đã tháo. Cách sửa phụ thuộc mục tiêu:

- Nếu ứng dụng **cần file khi chạy**, dùng `COPY src/config.txt /app/config.txt` hoặc mount runtime đúng cách.
- Nếu chỉ cần **artifact sinh từ file**, trong `RUN` hãy tạo output ngoài mount và dùng output đó.
- Nếu là **secret runtime**, không đưa vào image; dùng secret manager/secret mount phù hợp khi triển khai.

### Lỗi do giả định `rw` phản ánh ngược file vào máy phát triển

`RUN --mount=type=bind,...,rw` khác với `docker run -v path:path`. Đừng xây pipeline với kỳ vọng compiler bên trong build sẽ tạo file `dist/` trực tiếp trên máy phát triển qua `rw`. Để **xuất artifact về host** từ Buildx, dùng cơ chế output thích hợp:

```bash
# Ví dụ Buildx xuất filesystem của final stage ra thư mục host.
# Chỉ dùng nếu Dockerfile/final stage có artifact cần export.
docker buildx build --output type=local,dest=./exported .
```

`--output type=local` đưa nội dung filesystem của kết quả build tới thư mục đích do CLI/builder hỗ trợ; đây là **chức năng export**, không phải tác dụng phụ của bind mount. Với Dockerfile multi-stage, nên tạo stage xuất artifact riêng và chọn `--target` để tránh xuất cả runtime filesystem ngoài ý muốn.

## 14. Tính tái lập, bảo mật và hiệu năng trong CI/CD

### 14.1. Đầu vào phải được khai báo rõ

Để build tái lập, nên xác định rõ **context**, **file nguồn**, **base image**, **cấu hình công cụ** và **platform**. Nếu dùng named context, thông tin về đường dẫn/repository/commit phải được ghi trong pipeline hoặc cấu hình build để người khác tái chạy được.

BuildKit không thể bảo đảm đầu ra giống nhau nếu compiler tải dữ liệu không ghim phiên bản từ Internet, nếu dependency thay đổi ngoài kiểm soát hoặc nếu build phụ thuộc môi trường bên ngoài không được khai báo.

### 14.2. Không xem bind mount là cơ chế bảo vệ bí mật

Việc file chỉ hiện diện trong một `RUN` không tự bảo đảm an toàn. Lệnh build có thể:

- Đọc nội dung file và ghi trực tiếp vào output ngoài mount.
- In nội dung ra stdout/stderr trong log build.
- Ghi dữ liệu vào artifact, cache hoặc báo cáo nếu thiết kế không cẩn thận.

Do đó, dùng `type=secret`, `type=ssh`, phân quyền CI và chính sách logging tương ứng khi làm việc với credential. Tránh đưa secret vào build context hoặc đặt token trong Dockerfile/`ARG`.

### 14.3. Đo hiệu quả bằng cache hit/miss và artifact

Một phép kiểm tra khả thi:

1. Build lần đầu với `docker buildx build --progress=plain --load ...` và ghi nhận các bước thực sự chạy.
2. Build lại không sửa đầu vào; quan sát cache hit.
3. Sửa file **được bind mount** và build lại; xác minh output thay đổi tương ứng.
4. So sánh image/builder cache khi dùng `COPY . .` và `RUN --mount`, chú ý dữ liệu source không còn trong artifact cuối.
5. Chạy smoke test của image để tránh tối ưu cache nhưng làm thiếu file runtime.

**Không nên xóa cache của mọi builder để thử nghiệm khi không cần.** Build cache là tài nguyên dùng chung và có thể ảnh hưởng pipeline khác. Nếu phải kiểm tra cold build, hãy dùng builder hoặc môi trường thử nghiệm riêng được phép.

### 14.4. Không hứa hẹn “mount không truyền dữ liệu”

Source từ context vẫn phải được builder truy cập/cung cấp theo cơ chế build context và giao thức của BuildKit. Dùng bind mount có thể tránh tạo layer snapshot chứa source, nhưng **không đồng nghĩa** không cần đưa hoặc truy cập dữ liệu đầu vào trong quá trình build.

`.dockerignore`, lựa chọn context hẹp và hạn chế quyền truy cập builder vẫn quan trọng để giảm dữ liệu ngoài ý muốn, thời gian truyền và bề mặt rủi ro.

## 15. Checklist chọn bind mount trong một bước build

Trước khi quyết định dùng `RUN --mount=type=bind`, tự trả lời:

- **File chỉ cần trong một bước xử lý?** Nếu đúng, bind mount thường phù hợp.
- **Bước sau hoặc runtime có cần file gốc?** Nếu có, hãy dùng `COPY` hoặc tạo artifact bền trong stage.
- **Compiler ghi output vào đâu?** Ưu tiên **ngoài** `target` của bind mount.
- **File nằm ở nguồn nào?** Context gốc, stage, image hay named context; kiểm tra `from`/`source`.
- **File có bị `.dockerignore` loại không?** Nếu có, chọn nguồn hợp lệ thay vì bỏ ignore bí mật.
- **Đường dẫn `target` có che dữ liệu có sẵn không?** Dùng thư mục riêng khi có thể.
- **Có đang nhầm `rw` với persistent write?** Ghi vào bind mount lúc build chỉ tạm thời.
- **Có chứa credential?** Chuyển sang secret/SSH mount và bảo vệ log.
- **Cache có được kiểm tra đúng không?** Sửa đầu vào và đo output thực tế, không dựa vào cảm giác.
- **Build chạy ở CI/remote builder không?** Khai báo context và đường dẫn độc lập với giả định host cá nhân.

## 16. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** `RUN --mount=type=bind` khác `COPY` như thế nào về phạm vi tồn tại của dữ liệu?

**Câu 2.** Trong Dockerfile có `RUN --mount=type=bind,source=src,target=/src ls /src`. Lệnh `RUN` kế tiếp có mặc nhiên đọc được `/src` không? Vì sao?

**Câu 3.** Compiler đọc `/src/main.go` qua bind mount, ghi binary vào `/src/bin/app` rồi build xong. Binary có xuất hiện trong image không? Cần sửa gì?

**Câu 4.** `rw` trên build bind mount cho phép điều gì? Vì sao nó không giống runtime bind mount `docker run -v`?

**Câu 5.** Stage có `/workspace/old.txt`. Trong một `RUN`, bạn mount context lên `/workspace` và không còn thấy `old.txt`. File có bị xóa khỏi layer không?

**Câu 6.** Một dự án có Dockerfile ở `docker/Dockerfile`, được build với `-f docker/Dockerfile .`. `source=src` lấy dữ liệu từ đâu?

**Câu 7.** Tại sao dùng bind mount không làm compiler cache và package cache tự động tồn tại giữa các lần build? Loại mount nào phục vụ mục tiêu này?

**Câu 8.** File `.env` bị ignore. Có nên bỏ ignore rồi dùng `RUN --mount=type=bind,source=.env,...` để tải package private không?

**Câu 9.** Một file nguồn được bind mount thay đổi nội dung. BuildKit có thể tiếp tục dùng cache result cũ mà không quan tâm thay đổi không? Cách kiểm tra?

**Câu 10.** Trong Compose, `services.app.volumes` trỏ tới `./code:/app`. Lệnh `docker compose build` có tự dùng mount đó trong `RUN` không?

**Câu 11.** Làm sao mount tạm một file từ **stage `generator`** vào stage `final` mà không COPY toàn bộ stage?

**Câu 12.** Nêu cách build image từ mã nguồn Go qua bind mount nhưng final image chỉ có executable, và giải thích tại sao artifact còn lại sau khi mount đã biến mất.

### Gợi ý đáp án

1. `COPY` lưu file vào filesystem của stage; build bind mount chỉ cung cấp file trong **một lệnh `RUN`**, không tự tạo layer chứa nguồn.
2. **Không.** Mount được tháo khi `RUN` kết thúc. Phải khai báo mount lại hoặc dùng file output đã được ghi ngoài mount.
3. **Không nên kỳ vọng.** Output nằm trong bind mount và sẽ mất. Ghi binary vào `/out/app` nằm ngoài mount, rồi `COPY --from` sang final stage.
4. `rw` cho phép ghi **tạm trong RUN**; thay đổi bị loại sau bước và không phản hồi về context host. Runtime bind mount có thể sửa dữ liệu host bền vững.
5. **Không.** Mount đang che nội dung stage; sau khi tháo, file gốc lại được nhìn thấy nếu không có thay đổi khác.
6. Từ `src/` của **build context `.`**, thường là thư mục dự án nơi đặt context, không tự lấy từ `docker/src/`.
7. Source bind mount không phải cache mount. Sử dụng `type=cache` cho cache compiler/package, với lưu ý cache có thể bị dọn.
8. **Không.** Dùng `type=secret` hoặc `type=ssh`, giữ dữ liệu nhạy cảm ngoài context và kiểm soát log.
9. Thay đổi đầu vào có liên quan có thể làm cache của bước sử dụng mount **mất hiệu lực**. Dùng `--progress=plain`, sửa nội dung thực và kiểm tra output.
10. **Không.** `volumes` ở service áp dụng khi chạy container; build phải dùng `build.context`, named context hoặc loại mount BuildKit thích hợp.
11. Dùng `RUN --mount=type=bind,from=generator,source=/path,target=/input,readonly ...` và tạo output ngoài `/input`.
12. Dùng stage Go chạy compiler với source bind mount tại `/src` và output `/out/app`; final stage `COPY --from=build /out/app /app`. Output ngoài mount được commit vào stage, còn source không.

## Tài liệu tham khảo chính thức

- [Docker Docs — Dockerfile reference, RUN --mount=type=bind](https://docs.docker.com/reference/dockerfile/#run---mounttypebind): cú pháp, `source`/`target`/`from` và `rw`.
- [Docker Docs — Optimize cache usage in builds](https://docs.docker.com/build/cache/optimize/): cơ chế bind mount tạm, tác động tới layer/cache và so sánh với cache mount.
- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): cách tính cache key cho `COPY` và `RUN` có bind mount.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/): context gốc, named contexts và cách cung cấp dữ liệu cho builder.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): tách stage biên dịch khỏi image runtime.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): dùng `type=secret` hoặc `type=ssh` thay cho bind mount chứa credential.
- [Docker Docs — Bind mounts at runtime](https://docs.docker.com/engine/storage/bind-mounts/): phân biệt mount khi chạy container và quyền đọc/ghi đối với filesystem host.
- [Docker Docs — docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--build-context`, `--progress`, `--output` và `--load`.

**Điểm cần ghi nhớ:** `RUN --mount=type=bind` là cách **mượn file nguồn đúng trong một bước build**, mặc định **chỉ đọc**. Mount không được giữ trong image hay bước tiếp theo; `rw` cũng chỉ ghi tạm. Muốn giữ artifact, ghi nó **ngoài đường dẫn mount**, rồi đưa qua các stage bằng `COPY --from` khi cần. Tách bạch bind mount lúc build với cache mount, secret mount và runtime bind mount là nền tảng để viết Dockerfile đúng, tối ưu BuildKit và vận hành đáng tin cậy.
