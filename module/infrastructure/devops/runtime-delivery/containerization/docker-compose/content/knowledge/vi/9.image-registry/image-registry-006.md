# Đẩy image bằng Compose trong phạm vi service có cấu hình phù hợp

Trong chương **Image và registry**, sau khi đã biết cách khai báo hoặc build image cho service, bước tiếp theo là **đẩy (push) image lên registry** để máy khác, môi trường CI hoặc hệ thống triển khai có thể tải lại bằng cùng tên image. Docker Compose cung cấp lệnh `docker compose push`, nhưng lệnh này chỉ làm việc đúng khi **service có tham chiếu image phù hợp, image đã tồn tại cục bộ, registry có thể truy cập và tài khoản có quyền ghi**.

Điểm dễ nhầm là `docker compose push` **không đóng gói toàn bộ project**. Nó không đẩy network, named volume, dữ liệu database, secret, các container đang chạy hoặc tệp Compose lên registry. Nó làm việc với **image của những service được chọn**. Bài này giải thích điều kiện cần, cách khoanh phạm vi service, quy trình build → push → kiểm tra registry và các lỗi hay gặp khi dùng Compose cho stack phát triển hoặc kiểm thử tích hợp có thể tái tạo.

## 1. Từ source code tới image trên registry

Một registry là nơi lưu các image theo **repository** và **tag** hoặc **digest**. Docker Hub, các registry của nhà cung cấp cloud và registry nội bộ đều phục vụ mục đích này. Tên image thường có dạng:

~~~text
<registry-host>[:port]/<namespace>/<repository>:<tag>
~~~

Ví dụ minh họa:

~~~text
registry.example.com/team/echo-api:1.0.0
localhost:5000/compose-lab/echo-api:1.0.0
~~~

Trong đó `registry.example.com` hoặc `localhost:5000` là địa chỉ registry, `team/echo-api` hay `compose-lab/echo-api` là đường dẫn repository và `1.0.0` là tag. Với Docker Hub, các tên image ngắn như `redis:7-alpine` hoặc `nginx:alpine` được hiểu theo quy tắc mặc định của Docker; không có nghĩa project Compose sở hữu repository đó.

Một quy trình phát hành image cơ bản:

~~~mermaid
flowchart LR
    S["Source code + Dockerfile"] --> B["docker compose build app"]
    B --> L["Image trong Docker Engine<br/>registry/namespace/app:tag"]
    L --> P["docker compose push app"]
    P --> R[("Registry lưu manifest và layer")]
    R --> Q["docker compose pull app<br/>ở môi trường nhận"]
    Q --> U["docker compose up -d app"]
~~~

**Build** tạo image cục bộ, **push** chuyển image tới registry, **pull** lấy image về nơi tiêu thụ và **up** tạo/khởi động container. Đây là các hành động riêng. Một image đã push thành công không đồng nghĩa service đang chạy được cập nhật; muốn thay đổi runtime, môi trường triển khai phải pull/apply image phù hợp bằng quy trình của mình.

### Phân biệt image, container và dữ liệu ứng dụng

| Đối tượng | Ví dụ | Có được `docker compose push` gửi đi? |
| --- | --- | --- |
| Image đã build | `registry.example.com/team/api:1.0.0` | **Có**, nếu service được chọn và có quyền push. |
| Container đang chạy | `myproject-api-1` | **Không**; container là hiện thực runtime của image. |
| Dockerfile và build context | `./api/Dockerfile`, mã nguồn | **Không trực tiếp**; các file được build vào image theo Dockerfile mới xuất hiện trong các layer image. |
| Network Compose | `myproject_default` | **Không**. |
| Named volume có dữ liệu | `myproject_db_data` | **Không**. |
| Secret runtime | `/run/secrets/db_password` | **Không**; secret phải được cấp riêng tại môi trường chạy. |
| Tệp `compose.yaml` và `.env` | Cấu hình môi trường | **Không**; cần quản lý/phân phối qua mã nguồn hoặc cơ chế triển khai riêng. |

Vì vậy, việc registry có image mới chỉ giải quyết phần **đóng gói và phân phối ứng dụng**. Tính tái tạo của một stack nhiều container còn phụ thuộc version của các image khác, biến môi trường, network, volume, dữ liệu bền vững, secret, healthcheck và thứ tự khởi động.

## 2. Service nào có thể được Compose push?

Cú pháp cơ bản:

~~~bash
docker compose push [OPTIONS] [SERVICE...]
~~~

Ví dụ `docker compose push api` chỉ yêu cầu đẩy image cho **service `api`** trong project được chọn. Có thể nêu nhiều tên: `docker compose push api worker`. Nếu không chỉ định service, Compose xét phạm vi các service liên quan trong cấu hình/đang kích hoạt; điều này có thể làm nó cố đẩy cả những image bạn không sở hữu.

Điều kiện then chốt là trường **`image:`** cung cấp tên repository/tag đích. Với service build từ source, cấu hình dễ hiểu nhất là có **cả `build:` và `image:`**:

~~~yaml
services:
  api:
    image: registry.example.com/team/echo-api:1.0.0
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

`docker compose build api` xây image theo `./api/Dockerfile` rồi gắn tag `registry.example.com/team/echo-api:1.0.0`. Sau đó `docker compose push api` dùng tên ấy làm đích push. Tên `api` là **service key trong YAML**, còn tên `registry.example.com/team/echo-api:1.0.0` là **định danh image**; hai tên có thể khác nhau.

### Bốn tình huống cấu hình cần phân biệt

| Cấu hình của service | Khi chạy `docker compose push <service>` | Đánh giá |
| --- | --- | --- |
| Có `build` và `image` | Có tên image đích; cần build/tag image trước, rồi push. | Phù hợp cho image tự phát triển. |
| Chỉ có `build`, không có `image` | Compose cảnh báo hoặc bỏ qua vì không có tên image registry để push. | Thêm `image` đúng repository/tag. |
| Chỉ có `image` | Có thể cố push image theo tên đã khai báo nếu image tương ứng có trong local Engine. | Chỉ push nếu bạn sở hữu image/tag và có quyền ghi. |
| Không có `build` lẫn `image` | Không có nguồn image phù hợp cho service. | Cấu hình service không đầy đủ cho tình huống này. |

**Cảnh báo:** một service `db` khai báo `image: postgres:16-alpine` nhằm **kéo** image PostgreSQL từ registry. Điều đó **không** có nghĩa bạn có quyền **đẩy** image tới repository chính thức của PostgreSQL. Chạy `docker compose push` không nêu service có thể cố push cả các image bên thứ ba và gây lỗi `denied` hoặc `insufficient_scope`. Với stack gồm app tự xây + database/redis có sẵn, thường chỉ push **app của bạn** bằng `docker compose push app`.

Lệnh push **không tự build source mới**. Nếu chưa từng build, hoặc local tag không tồn tại, push sẽ thất bại hoặc không có image phù hợp. Nếu tag đã có từ bản build cũ, push có thể gửi bản cũ. Do đó, trước phát hành nên chạy bước build một cách tường minh và đối chiếu chính xác tag.

## 3. Lab không cần tài khoản bên ngoài: một local registry và một API

Để kiểm chứng được việc push mà không cần quyền ghi lên Docker Hub hoặc registry công ty, ta dùng một registry **chỉ phục vụ lab trên máy đang chạy Docker**. Compose tạo:

- Service `registry` dùng image có sẵn `registry:2` và volume để lưu image được push.
- Service `app` được build từ Dockerfile Python và đặt tên image đích `localhost:5000/compose-lab/echo-api:1.0.0`.
- Network Compose mặc định để quản lý hai service, cổng API xuất bản trên loopback và healthcheck để quan sát khi chạy.
- Tệp `.env` cho phép đổi tag image giữa các lần thực hành.

Lab dùng **registry HTTP trên loopback**, không có xác thực, chỉ phù hợp môi trường học tập cục bộ. Khi dùng registry thật, cần HTTPS, xác thực và kiểm soát quyền truy cập phù hợp. Đường dẫn `localhost:5000` ở tên image được **Docker Engine** dùng khi push/pull; với Docker Engine đặt trên máy từ xa, địa chỉ đó trỏ về **máy chạy daemon**, không nhất thiết là máy đang gõ lệnh. Nếu daemon không truy cập được registry qua địa chỉ này, phải dùng tên/IP có thể truy cập từ daemon và thiết lập TLS/chính sách registry thích hợp.

### 3.1. Chuẩn bị thư mục và ứng dụng

Tạo cấu trúc:

~~~text
compose-push-lab/
├── compose.yaml
├── .env
└── app/
    ├── Dockerfile
    └── app.py
~~~

Nội dung `app/app.py`:

~~~python
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            payload = {"status": "ok"}
        elif self.path == "/":
            payload = {"message": "hello from the pushed image"}
        else:
            self.send_error(404, "Not found")
            return

        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Ứng dụng dùng Python standard library nên không cần cài gói ngoài. Endpoint `/health` chỉ kiểm tra HTTP server, không đại diện cho mọi phụ thuộc ứng dụng thực tế.

Nội dung `app/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py .

USER 10001:10001
EXPOSE 8000

CMD ["python", "app.py"]
~~~

Image này chứa mã nguồn ứng dụng và Python runtime. `USER 10001:10001` cho tiến trình chạy bằng UID/GID không đặc quyền. Bản thực tế nên pin base image theo digest khi yêu cầu tái tạo chính xác, và có quy trình cập nhật bảo mật định kỳ.

### 3.2. Cấu hình Compose

Nội dung `compose.yaml`:

~~~yaml
name: compose-push-lab

services:
  registry:
    image: registry:2
    ports:
      - "127.0.0.1:5000:5000"
    volumes:
      - registry_data:/var/lib/registry

  app:
    image: "localhost:5000/compose-lab/echo-api:${APP_VERSION:-1.0.0}"
    build:
      context: ./app
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:8080:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

volumes:
  registry_data: {}
~~~

Nội dung `.env`:

~~~dotenv
APP_VERSION=1.0.0
~~~

Cần hiểu đúng các quyết định:

1. **`registry.image: registry:2`** là image bên thứ ba để chạy server registry. Bài lab **không** có ý định push `registry:2`.
2. **`app.build`** cho biết Compose build ứng dụng từ `./app/Dockerfile`.
3. **`app.image`** cho biết tên **đích push**. Trong lab đó là `localhost:5000/compose-lab/echo-api:1.0.0` sau nội suy. `APP_VERSION` đổi tag, không tự tạo image mới.
4. **`registry_data`** là named volume chứa dữ liệu **của registry**, khác với image layer cục bộ trong cache Docker Engine. `docker compose down` mặc định giữ volume này; `down --volumes` sẽ xóa nó.
5. Không khai báo `networks` thì Compose tạo default network cho project, nhưng **hoạt động push được Docker Engine thực hiện tới registry bằng địa chỉ trong tên image**. Không nên giả định hostname nội bộ `registry` sẽ tự là hostname registry cho lệnh `docker compose push` chạy qua daemon.
6. Hai cổng được publish lên `127.0.0.1` để hạn chế truy cập từ mạng bên ngoài máy lab. `app` không cần `depends_on: registry`: ứng dụng HTTP không dùng registry làm phụ thuộc runtime; registry chỉ là nơi lưu image.

**Điều kiện môi trường:** Docker Engine cần truy cập được registry tại `localhost:5000`. Một số cấu hình daemon hoặc ngữ cảnh Docker từ xa có thể yêu cầu thiết lập địa chỉ registry/TLS bổ sung. Không biến một registry HTTP mở trên mạng công cộng thành giải pháp production.

## 4. Chạy registry, build image và chỉ push service app

Thực hiện trong thư mục `compose-push-lab`.

### Bước 1 — Xem mô hình trước khi tạo tài nguyên

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose config --services
~~~

`docker compose config` sẽ hiển thị image của `app` sau nội suy `APP_VERSION`; dự kiến là `localhost:5000/compose-lab/echo-api:1.0.0`. `config -q` kiểm tra lỗi cấu hình cơ bản mà không in toàn bộ mô hình. Nó **không build hoặc push image**.

Khi dùng tệp `.env`, nhớ biến nội suy lấy từ shell hoặc nguồn cấu hình theo quy tắc ưu tiên Compose; biến trong shell có thể làm `APP_VERSION` khác giá trị bạn nhìn thấy trong file `.env`. Hãy dùng `config` làm điểm xác nhận cuối trước phát hành.

### Bước 2 — Chạy local registry

~~~bash
docker compose up -d registry
docker compose ps
docker compose logs --tail=50 registry
~~~

Nếu port `5000` đang bị chiếm, thay mapping và tên image cho phù hợp; việc chỉ sửa cổng published trong `ports` mà giữ `localhost:5000` ở `app.image` sẽ khiến push trỏ sai đích.

Có thể xác minh registry API trả phản hồi. Trên Linux/macOS dùng `curl`; trên Windows PowerShell có thể dùng `curl.exe` hoặc `Invoke-RestMethod`:

~~~bash
curl -i http://127.0.0.1:5000/v2/
~~~

~~~powershell
Invoke-WebRequest -Uri "http://127.0.0.1:5000/v2/"
~~~

Một registry V2 không yêu cầu xác thực trong lab thường trả HTTP `200 OK` tại `/v2/`. Nếu bị lỗi kết nối, hãy kiểm tra `docker compose ps`, log registry và địa chỉ/port thực tế trước khi push.

### Bước 3 — Build service app

~~~bash
docker compose build app
docker image ls localhost:5000/compose-lab/echo-api
~~~

Lệnh build dùng Dockerfile trong `./app`, tạo image cục bộ và gắn tên/tag theo trường `image`. Kết quả `docker image ls` dự kiến có repository `localhost:5000/compose-lab/echo-api` và tag `1.0.0`. Bạn có thể kiểm tra image:

~~~bash
docker image inspect localhost:5000/compose-lab/echo-api:1.0.0
~~~

**Quan trọng:** sau bước này image mới chỉ nằm ở Docker Engine cục bộ. Việc nhìn thấy image trong `docker image ls` **chưa chứng minh** image đã lên registry.

### Bước 4 — Push đúng service

~~~bash
docker compose push app
~~~

Compose lấy `app.image` rồi yêu cầu Docker Engine đẩy manifest và các layer cần thiết lên `localhost:5000`. Lần đầu có thể cần đẩy nhiều layer; những lần sau registry có thể đã có một số layer nên lượng dữ liệu truyền ít hơn. Kết quả thành công thường hiển thị hoạt động push và digest của manifest.

**Không dùng `docker compose push` không có tên service trong lab này**: nó có thể cố push image `registry:2` do service `registry` khai báo. Repository `registry:2` thuộc nơi phát hành image bên thứ ba, bạn không có quyền ghi và cũng không cần ghi. Việc khoanh phạm vi bằng `app` là một phần của quy trình phát hành có kiểm soát.

### Bước 5 — Xác minh image đã thực sự xuất hiện trên registry

Kiểm tra tag ở Registry HTTP API:

~~~bash
curl http://127.0.0.1:5000/v2/compose-lab/echo-api/tags/list
~~~

~~~powershell
Invoke-RestMethod -Uri "http://127.0.0.1:5000/v2/compose-lab/echo-api/tags/list"
~~~

Nếu push thành công, response sẽ tương tự:

~~~json
{
  "name": "compose-lab/echo-api",
  "tags": ["1.0.0"]
}
~~~

Kết quả có thể chứa thêm tag nếu trước đó đã push phiên bản khác vào volume của registry. **Đây là bằng chứng từ registry**; trái với `docker image ls` chỉ phản ánh cache image trên Engine.

Có thể kiểm tra pull theo tag vừa push:

~~~bash
docker pull localhost:5000/compose-lab/echo-api:1.0.0
~~~

Lệnh `pull` liên hệ registry và đồng bộ image với bản được chỉ định; nếu local image đã giống bản remote, Docker có thể cho biết đã up-to-date. Nếu gặp `manifest unknown` hoặc `not found`, hãy kiểm tra đúng repository/tag và registry thực tế.

### Bước 6 — Chạy container từ image đã build

~~~bash
docker compose up -d app
docker compose ps
docker compose logs --tail=50 app
~~~

Lúc này `app` chạy trên host loopback cổng `8080`. Kiểm tra:

~~~bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

Dự kiến endpoint `/` trả:

~~~json
{"message":"hello from the pushed image"}
~~~

và endpoint `/health` trả:

~~~json
{"status":"ok"}
~~~

Nếu dùng PowerShell, thay `curl` bằng `Invoke-RestMethod -Uri "http://127.0.0.1:8080/"` hoặc dùng `curl.exe`. Service `app` có thể healthy sau khi healthcheck chạy, nhưng **healthy tại runtime không chứng minh image đã push**; bước kiểm tra Registry API ở trên mới xác nhận việc đó.

## 5. Đổi tag và phát hành phiên bản tiếp theo

Giả sử bạn sửa thông điệp trong `app/app.py` để trả:

~~~python
payload = {"message": "hello from version 1.0.1"}
~~~

Đồng thời đổi `.env`:

~~~dotenv
APP_VERSION=1.0.1
~~~

Sau đó chạy:

~~~bash
docker compose config
docker compose build app
docker compose push app
~~~

Kết quả mong muốn là repository `localhost:5000/compose-lab/echo-api` có **cả** tag `1.0.0` và `1.0.1`. Registry không tự xóa tag cũ chỉ vì bạn push tag mới; chính sách retention/garbage collection phụ thuộc registry và cấu hình riêng.

Để chạy image mới trong Compose project hiện tại:

~~~bash
docker compose up -d app
docker compose ps
~~~

Vì tag image của service thay đổi, Compose sẽ áp dụng cấu hình mới và có thể tạo lại container `app`. Container ID có thể đổi; volume `registry_data` của service registry vẫn tiếp tục chứa nội dung đã push.

### Tag không phải ID bất biến

Tag như `1.0.0` hoặc `latest` là **tên tham chiếu có thể bị gắn lại** cho manifest khác nếu registry cho phép. Digest theo dạng `sha256:...` gắn với nội dung manifest cụ thể và phù hợp khi muốn cố định artifact đã phát hành. Với CI/CD đáng tin cậy:

- Gắn tag gắn với một commit, build number hoặc phiên bản release rõ ràng.
- Hạn chế ghi đè tag đã phát hành; cấu hình chính sách bất biến nếu registry hỗ trợ.
- Ghi nhận digest được registry trả sau push và dùng digest để triển khai khi cần tái tạo chính xác.
- Build/test xong mới push; không hiểu một tag giống nhau trên hai môi trường là bằng chứng image giống nhau.
- Không dùng `latest` làm nguồn sự thật duy nhất cho việc rollback hoặc truy vết.

**Phân biệt:** đổi `APP_VERSION` trong `.env` chỉ đổi **tên/tag được khai báo**. Muốn nội dung code mới nằm trong image, phải build. Muốn registry có tag mới, phải push. Muốn container chạy image mới, phải cập nhật runtime bằng `up` hoặc quy trình triển khai tương ứng.

## 6. Push một service hay nhiều service?

Một project phát triển thường có nhiều service:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.2.0
    build: ./api

  worker:
    image: registry.example.com/team/worker:1.2.0
    build: ./worker

  db:
    image: postgres:16-alpine

  cache:
    image: redis:7-alpine
~~~

Sau khi đã build và có quyền ghi lên registry của nhóm:

~~~bash
docker compose build api worker
docker compose push api worker
~~~

Hai lệnh trên chỉ chọn `api` và `worker`. Các service `db` và `cache` dùng image bên thứ ba, được kéo về khi chạy stack; không nằm trong phạm vi image cần phát hành. Khi dùng registry thật, phải thay `registry.example.com/team` bằng registry và namespace có quyền ghi thực tế.

### Tùy chọn lệnh push cần biết

| Cú pháp/tùy chọn | Ý nghĩa | Khuyến nghị |
| --- | --- | --- |
| `docker compose push api` | Push service `api`. | Mặc định tốt khi phát hành một app. |
| `docker compose push api worker` | Push hai service cụ thể. | Phù hợp CI nhiều image tự xây. |
| `docker compose push` | Để Compose xét nhiều service trong project. | Chỉ dùng khi đã kiểm tra mọi service/image sẽ được push. |
| `docker compose push --include-deps api` | Bao gồm service phụ thuộc theo Compose. | Cẩn thận: dependency có thể là image bên thứ ba. |
| `docker compose push --ignore-push-failures api` | Tiếp tục/bỏ qua một số lỗi push. | Không phù hợp pipeline cần đảm bảo mọi image được xuất bản. |
| `docker compose push --quiet api` | Giảm log push. | Chỉ dùng khi output ít là cần thiết; vẫn phải kiểm tra mã thoát. |

Tùy chọn hiện có có thể khác giữa các phiên bản Compose CLI v2; kiểm tra `docker compose push --help` trên máy đang sử dụng. Việc dùng `--ignore-push-failures` khi publish release có thể khiến pipeline đi tiếp dù một image chưa có trên registry. Với phát hành chính thức, nên **cho bước push thất bại rõ ràng** và dừng bước triển khai phụ thuộc.

## 7. Xác thực và quyền ghi vào registry thật

Local registry trong lab không dùng tài khoản để minh họa cơ chế. Registry của tổ chức thường yêu cầu HTTPS, xác thực và phân quyền theo namespace/repository.

Quy trình tổng quát:

~~~bash
docker login registry.example.com
docker compose config
docker compose build api
docker compose push api
~~~

`docker login` thiết lập xác thực để Docker Engine/CLI sử dụng khi truy cập registry. Nhiều dịch vụ hỗ trợ access token hoặc cơ chế đăng nhập khác; hãy làm theo hướng dẫn của registry cụ thể. Không dán mật khẩu/token vào `compose.yaml`, Dockerfile, lệnh shell được ghi lịch sử hoặc output CI. Trong automation, dùng secret store của CI và cách cấp credentials phù hợp với công cụ/registry.

**Quyền push gắn với repository đích**. Đăng nhập thành công không đảm bảo có quyền ghi `registry.example.com/team/api`. Nếu gặp `denied`, `unauthorized` hoặc `insufficient_scope`, cần đối chiếu repository path, tài khoản và quyền đẩy. Không sửa tag sang một image bên thứ ba để “thử” nếu bạn không sở hữu namespace đó.

### Cẩn trọng với secret build và secret runtime

Một image đã push sẽ được nơi khác tải về. Nếu Dockerfile dùng `COPY . .` mà build context chứa `.env`, token hoặc file mật khẩu, nội dung đó có thể vô tình trở thành layer image. Kể cả khi xóa file ở layer sau, dữ liệu nhạy cảm có thể vẫn tồn tại ở layer cũ.

Để giảm rủi ro:

- Dùng `.dockerignore` để loại file bí mật, dữ liệu không cần thiết và artifact local khỏi build context.
- Không truyền token qua `ARG`/`ENV` trong Dockerfile chỉ để download dependency; khi cần secret trong build, dùng cơ chế BuildKit secret mount phù hợp.
- Dùng `services.<service>.secrets` hoặc hệ quản lý secret của môi trường chạy để cấp secret runtime.
- Kiểm tra nội dung image và pipeline trước khi push tới registry chia sẻ.
- Nếu đã phát hành image lộ secret, phải xử lý và xoay vòng secret theo quy trình tổ chức; chỉ xóa tag không chắc xóa được mọi layer đã được sao chép.

Đẩy image thành công nghĩa là registry nhận artifact, **không** chứng minh image an toàn, đã được kiểm thử hoặc có nguồn gốc đáng tin cậy. CI thường bổ sung unit test, integration test, quét bảo mật, ghi nhận SBOM/provenance, chính sách ký image và phê duyệt phát hành khi phù hợp.

## 8. Push, pull và up trong quy trình nhiều môi trường

Một nhóm thường **build một lần** ở CI rồi cho các môi trường khác **pull đúng artifact** để tránh khác biệt do build lại:

~~~mermaid
flowchart TD
    A["Commit + Dockerfile"] --> B["CI: test + build"]
    B --> C["CI: docker compose push api"]
    C --> D[("Registry: api:release-tag + digest")]
    D --> E["Môi trường test: pull"]
    D --> F["Môi trường staging/prod: pull"]
    E --> G["Compose up và chạy integration test"]
    F --> H["Compose up + giám sát"]
~~~

Ở môi trường **nhận image**, có thể khai báo service chỉ dùng `image`, không có `build`:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.2.0
    environment:
      APP_ENV: "staging"
    ports:
      - "127.0.0.1:8080:8000"
~~~

Sau đó:

~~~bash
docker compose pull api
docker compose up -d api
docker compose ps
~~~

`pull` tải image được chỉ định về Docker Engine của môi trường nhận; `up` áp dụng cấu hình service và chạy container. Nếu dùng registry private, môi trường này cần **quyền đọc** và credentials tương ứng, dù không có quyền push.

Những thứ cần cấu hình riêng giữa các môi trường có thể gồm: DNS, host port, secret, network, endpoint DB, mount dữ liệu, healthcheck, giới hạn tài nguyên và lịch migration. Việc cùng dùng image digest giúp thống nhất **mã và artifact**, còn tính nhất quán của cả stack đòi hỏi quản lý các thành phần còn lại.

### Còn image của database và các service khác?

Trong stack nhiều container, Docker Compose cũng cần image cho Redis/PostgreSQL/Nginx hoặc các phụ thuộc khác. Nếu muốn tăng tính tái tạo, ghi rõ tag/digest của chúng và thực hiện pull theo chính sách. Nhưng không vì thế mà phải tự push lại image chính thức về registry nhà phát hành. Nếu doanh nghiệp cần mirror image sang registry nội bộ, hãy có quy trình mirror/retag được cấp quyền và kiểm soát rõ ràng, không chạy push tùy tiện trên toàn bộ project.

## 9. Chẩn đoán lỗi khi push image

Đi từ cấu hình Compose → image local → registry → trạng thái runtime:

~~~bash
docker compose config
docker compose config --services
docker compose build app
docker image ls localhost:5000/compose-lab/echo-api
docker compose push app
docker compose ps -a
docker compose logs --tail=100 registry
~~~

Trong lab, lệnh `build`/`push` có thể chạy lặp lại để điều tra; đừng chạy lại nhiều lần trên một registry thật nếu đang xử lý lỗi quyền, quota hoặc mạng mà chưa xác định nguyên nhân.

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh/khắc phục |
| --- | --- | --- |
| Compose cảnh báo không push được service có `build` | Thiếu trường `image` nên không có tên repository đích | Thêm `image: registry/namespace/repo:tag` rồi build/push lại. |
| `No such image` hoặc không có tag local | Chưa build, build lỗi, hoặc image tag sau nội suy khác tên local | Đọc `docker compose config`, `docker image ls`; build service phù hợp. |
| `denied` / `insufficient_scope` | Không có quyền ghi namespace/repository đích | Kiểm tra `docker login`, tài khoản, quyền push và tên repository. |
| `connection refused` với `localhost:5000` | Registry chưa chạy, sai cổng hoặc Docker Engine không tới được địa chỉ đó | `docker compose ps registry`, log registry, thử `/v2/`; kiểm tra Docker context. |
| `http: server gave HTTP response to HTTPS client` | Daemon đang kỳ vọng TLS nhưng endpoint là HTTP | Với registry thật dùng HTTPS đúng cấu hình; với lab loopback kiểm tra chính sách daemon và endpoint. Không tắt xác thực/TLS bừa bãi cho môi trường thật. |
| `manifest unknown` khi pull | Tag/repository chưa được push hoặc pull sai địa chỉ | Kiểm tra API `/tags/list`, tên image trong `config` và tag sau nội suy. |
| Push thành công nhưng app ở nơi khác vẫn chạy bản cũ | Môi trường nhận chưa pull/apply image mới, hoặc dùng tag cũ | Pull đúng tag/digest rồi `up`; kiểm tra image/container ở môi trường nhận. |
| Push thành công nhưng nội dung vẫn cũ | Thay source mà quên build; đã push lại tag của image cũ | Build rõ ràng trước push, kiểm tra artifact và commit/version. |
| Lệnh push cố đẩy `redis:7-alpine` | Không chỉ định service hoặc dùng `--include-deps` ngoài ý định | Giới hạn `docker compose push api worker`; không push image bên thứ ba. |
| Registry giữ image nhưng không thấy tag mong đợi | Sai project `-p`, biến tag từ shell, dùng nhiều tệp `-f`, tag bị ghi đè | Dùng `docker compose config` đúng tham số; kiểm tra API tags và digest. |
| Image chạy trên máy khác báo lỗi kiến trúc | Build/push image không tương thích nền tảng máy nhận | Kiểm tra kiến trúc image và máy đích; tổ chức build multi-platform khi cần. |

**Thứ tự chẩn đoán gợi ý:**

1. Kiểm tra `docker compose config` để đọc chính xác `image` và `build` sau khi hợp nhất/nội suy.
2. Xác nhận Docker đã build/tag image cục bộ bằng `docker image inspect` hoặc `docker image ls`.
3. Xác nhận registry hoạt động và tài khoản được phép ghi.
4. Chạy `docker compose push <service>` có giới hạn và đọc lỗi/mã thoát.
5. Xác minh registry có repository/tag bằng API hoặc giao diện registry, sau đó thử `pull`.
6. Ở môi trường chạy, kiểm tra `docker compose ps`, log, healthcheck và image/container ID nếu có lỗi ứng dụng.

## 10. Những nhầm lẫn thường gặp

**“Có `build` là Compose tự biết push lên đâu.”** Không. `build` chỉ mô tả cách tạo image. Thêm `image` để cung cấp repository/tag đích có thể push.

**“`docker compose push` tự build Dockerfile mới nhất.”** Không. Build là bước riêng. Image local cũ vẫn có thể được push nếu giữ cùng tag.

**“Push không ghi service thì Compose chỉ đẩy image do mình xây.”** Không nên dựa vào giả định này. Project có thể chứa service khai báo image bên thứ ba; phải chọn rõ những service được phát hành.

**“Tên service cũng là tên image trên registry.”** Không. `services.api` là key của Compose; `image: registry.example.com/team/api:1.2.0` là tên image đích. Có thể trùng phần tên repository nhưng không bị buộc phải giống.

**“Đổi tag trong .env đủ để phát hành bản code mới.”** Không. Đổi tag là đổi tham chiếu; cần build artifact chứa mã mới, rồi push tag mới.

**“Image trên registry chứa data volume và secret.”** Không. Volume và secret được quản lý theo runtime riêng. Hơn nữa, Dockerfile có thể vô tình đưa secret vào layer image nếu build context chứa file nhạy cảm, nên phải kiểm soát Dockerfile/`.dockerignore`.

**“Push xong là tất cả server tự chạy image mới.”** Không. Các server cần pull và triển khai theo quy trình. Docker Compose không phải hệ thống tự cập nhật tất cả máy chỉ vì registry có tag mới.

**“Local registry ở service `registry` thì image phải đặt tên `registry:5000/...`.”** Không nhất thiết. Push từ Docker Engine dùng hostname mà **daemon** truy cập được. DNS service Compose `registry` chỉ có hiệu lực trong mạng container phù hợp, không tự trở thành DNS của daemon. Lab dùng cổng host `localhost:5000` để đơn giản hóa, và cần điều chỉnh nếu dùng remote Docker context.

## 11. Bài tập thực hành

**Bài 1 — Chọn service được push.** Từ ví dụ có service `api`/`worker` tự build và `db`/`cache` dùng image chính thức, hãy viết lệnh build và push chỉ hai image tự phát triển. Giải thích vì sao `docker compose push` không nêu service có thể dẫn đến lỗi quyền.

**Bài 2 — Phân tích đủ điều kiện.** Với các cấu hình sau, chỉ ra service nào có tên image rõ ràng để push và service nào cần thêm `image`:

~~~yaml
services:
  one:
    build: ./one
  two:
    image: registry.example.com/team/two:1.0
    build: ./two
  three:
    image: nginx:alpine
~~~

Giải thích tại sao `three` có `image` nhưng không nên push nếu bạn không sở hữu repository của nó.

**Bài 3 — Thực hành local registry.** Dựng lab mục 3, chạy `up -d registry`, `build app`, `push app` và gọi API `/v2/compose-lab/echo-api/tags/list`. Ghi lại repository/tag mà registry trả về. Vì sao `docker image ls` chưa đủ chứng minh push thành công?

**Bài 4 — Thay đổi source và tag.** Sửa nội dung response của API, đổi `APP_VERSION` sang `1.0.1`, build và push lại. Kiểm tra registry có cả hai tag. Nếu chỉ sửa `APP_VERSION` rồi push mà không build, kết quả có thể là gì?

**Bài 5 — Quan sát triển khai.** Sau khi push `1.0.1`, chạy `docker compose up -d app` và so container ID, image tag, endpoint HTTP với bản trước. Giải thích vì sao push và triển khai là hai bước độc lập.

**Bài 6 — Chẩn đoán quyền ghi.** Giả sử `docker compose push api` trả `denied: requested access to the resource is denied`. Nêu các điểm cần kiểm tra: registry hostname, namespace/repository, credentials, quyền push và tag local. Vì sao đăng nhập Docker thành công vẫn có thể không đủ quyền?

**Bài 7 — Dữ liệu và bảo mật.** Sau khi push image `app`, chạy `docker compose down` và kiểm tra volume `registry_data`. Điều gì xảy ra với dữ liệu registry nếu dùng `down --volumes`? Nếu ứng dụng thật có mật khẩu DB, tại sao không nên đưa file secret vào build context?

**Bài 8 — Quy trình phát hành.** Phác thảo một pipeline gồm unit test → build image API → push theo tag release → ghi nhận digest → pull ở môi trường test → chạy Compose và kiểm tra health/integration test. Nêu rõ bước nào thao tác với image và bước nào thao tác với container/runtime.

**Tiêu chí đạt:** bạn giải thích được yêu cầu `image` của service khi push, chỉ định đúng service trong `docker compose push`, phân biệt build/push/pull/up, xác minh tag trên registry thay vì chỉ xem cache local, xử lý lỗi quyền và địa chỉ registry, quản lý tag/digest và biết image push không bao gồm network/volume/secret của stack.

## Ghi nhớ

`docker compose push <service>` đẩy **image được tham chiếu bởi service** lên registry theo tên `image` đã khai báo, với điều kiện image local và quyền ghi phù hợp. Với image tự phát triển, một quy trình rõ ràng là **`build` → `push` → xác minh registry → `pull`/`up` ở môi trường nhận**. Hãy chọn service cụ thể để tránh push image bên thứ ba, quản lý tag/digest để truy vết phiên bản, giữ secret khỏi Docker image và nhớ rằng volume, network, healthcheck cùng dữ liệu runtime vẫn cần được cấu hình và vận hành riêng.
