# Từ mã nguồn đến image và tiến trình phục vụ trong container

## 1. Một ứng dụng đi qua Docker như thế nào?

Khi triển khai một dịch vụ, mã nguồn chỉ là điểm xuất phát. Dịch vụ còn cần phiên bản runtime, thư viện, cấu hình khởi động, hệ thống tệp và một tiến trình thực sự nhận yêu cầu. Docker giúp **đóng gói môi trường chạy thành image** và **khởi động image dưới dạng container** với các thiết lập về mạng, tài nguyên và quyền truy cập.

Luồng tổng quát:

```mermaid
flowchart LR
    A["Mã nguồn + tệp cấu hình"] --> B["Dockerfile + build context"]
    B --> C["Docker build / BuildKit"]
    C --> D["Image: layers + config"]
    D --> E["Docker Engine tạo container"]
    E --> F["Tiến trình chính (PID 1)"]
    F --> G["Dịch vụ lắng nghe cổng trong container"]
    G --> H["Khách truy cập qua cổng được publish"]
```

Cần phân biệt hai thời điểm:

- **Build time:** Docker đọc Dockerfile và build context, thực hiện các chỉ thị cần thiết rồi tạo image. Kết quả là một tạo tác có thể lưu, gắn thẻ, chuyển qua registry và sử dụng lại.
- **Run time:** Docker Engine tạo container từ image, thiết lập filesystem và cách ly, áp dụng cấu hình chạy rồi khởi động tiến trình ứng dụng. Chỉ lúc này dịch vụ mới có thể nhận request.

Một image có thể dùng để tạo nhiều container độc lập. Ngược lại, một container có thể dừng hoặc bị xóa mà image vẫn tồn tại. Việc build thành công **không chứng minh** dịch vụ đã khởi động thành công; việc container đang `running` cũng **không chứng minh** ứng dụng đáp ứng request đúng cách.

## 2. Bốn đối tượng cần nhận diện

| Đối tượng | Chứa hoặc đại diện cho | Điều cần nhớ |
|---|---|---|
| **Mã nguồn / build context** | Tệp ứng dụng, Dockerfile, tài nguyên cần đưa vào bản dựng | `.dockerignore` giới hạn những tệp được gửi vào ngữ cảnh build. |
| **Image** | Các lớp filesystem chỉ đọc và metadata: lệnh mặc định, biến môi trường, người dùng, cổng khai báo... | Tag như `demo/web:1.0` là tên tham chiếu, có thể được trỏ lại sang image khác; muốn định danh nội dung chính xác, dùng digest. |
| **Container** | Một thực thể được tạo từ image, có cấu hình riêng, filesystem ghi tạm, mạng và vòng đời riêng | Xóa container thường làm mất dữ liệu chỉ nằm trong lớp ghi của container. |
| **Tiến trình phục vụ** | Chương trình thực thi bên trong container, ví dụ Python web server | Tiến trình chính kết thúc thì container dừng; muốn phục vụ HTTP, ứng dụng phải thực sự lắng nghe cổng. |

Trên Linux, container dùng các cơ chế của hệ điều hành như **namespaces** để tách phạm vi nhìn thấy của tiến trình/mạng và **cgroups** để theo dõi hoặc giới hạn tài nguyên. Container vẫn chia sẻ kernel của máy Linux đang chạy Docker Engine; nó không mặc nhiên là một máy ảo riêng. Khi dùng Linux container trên Docker Desktop cho Windows hoặc macOS, kernel Linux nằm trong môi trường ảo hóa do Docker Desktop quản lý.

## 3. Ví dụ xuyên suốt: một dịch vụ HTTP tối giản

Ta sẽ chạy một dịch vụ trả về JSON. Ví dụ chỉ dùng thư viện chuẩn Python, để tập trung vào đường đi từ mã nguồn đến tiến trình đang chạy mà không cần cài thêm package.

Tạo một thư mục `python-web-demo` gồm:

```text
python-web-demo/
├── app.py
├── Dockerfile
└── .dockerignore
```

### 3.1. Viết mã nguồn `app.py`

```python
import json
import signal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


should_stop = False


def request_stop(signum, frame):
    global should_stop
    should_stop = True


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            payload = {"status": "ok"}
        elif self.path == "/":
            payload = {"message": "Xin chao tu Docker!"}
        else:
            self.send_error(404, "Not found")
            return

        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    server.timeout = 0.5
    print("Listening on 0.0.0.0:8080", flush=True)

    try:
        while not should_stop:
            server.handle_request()
    finally:
        server.server_close()
        print("Server stopped", flush=True)
```

Mã nguồn có ba hành vi quan trọng:

1. `GET /` trả lời JSON, còn `GET /health` tạo điểm kiểm tra tình trạng cơ bản; đường dẫn khác trả `404`.
2. Server lắng nghe **`0.0.0.0:8080` bên trong container**. `0.0.0.0` biểu thị tất cả giao diện mạng trong không gian mạng của container. Nếu chỉ lắng nghe `127.0.0.1` của container, yêu cầu đi qua cổng publish từ host thông thường sẽ không tới được dịch vụ.
3. Tiến trình nhận `SIGTERM`/`SIGINT`, ngừng vòng lặp nhận request và đóng server. Điều này minh họa cách hợp tác với thao tác `docker stop`. Trong dịch vụ thật, còn cần quản lý các kết nối đang xử lý và thời hạn shutdown.

### 3.2. Khai báo cách đóng gói bằng `Dockerfile`

```dockerfile
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY --chown=10001:10001 app.py ./app.py

USER 10001:10001
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2).close()"

CMD ["python", "app.py"]
```

| Chỉ thị | Vai trò trong ví dụ |
|---|---|
| `FROM` | Dùng image nền đã có Python và thư viện chuẩn; Docker tải image nền nếu chưa có ở máy. |
| `ENV` | Tắt tạo tệp `.pyc` và cho log Python xuất ra nhanh, thuận tiện quan sát qua `docker logs`. |
| `WORKDIR` | Chọn thư mục làm việc mặc định `/app` cho các bước tiếp theo và lúc chạy. |
| `COPY` | Chép `app.py` từ build context vào filesystem image, đặt chủ sở hữu UID/GID cụ thể. |
| `USER` | Chạy ứng dụng bằng UID/GID không phải `root`; cần bảo đảm ứng dụng có quyền với tệp và thư mục cần dùng. |
| `EXPOSE` | Ghi metadata rằng ứng dụng dự kiến dùng cổng `8080/tcp`; **không tự mở cổng ra host**. |
| `HEALTHCHECK` | Chạy một lệnh kiểm tra định kỳ từ trong container; thất bại lặp lại có thể đưa trạng thái health sang `unhealthy`. |
| `CMD` | Chỉ định lệnh mặc định để khởi động ứng dụng, ở dạng mảng **exec form** để Python trực tiếp nhận tín hiệu. |

Ở đây không có `RUN pip install` vì ứng dụng chỉ dùng thư viện chuẩn. Với dự án có dependency, bước cài đặt thường xuất hiện trong Dockerfile và cần khóa phiên bản thư viện để giảm khác biệt giữa các lần build. Tag `python:3.13-slim` minh họa cách chọn phiên bản nhưng nội dung tag vẫn có thể được cập nhật; với quy trình yêu cầu tái lập chính xác, cần pin image nền bằng **digest**, đồng thời cập nhật digest định kỳ để nhận bản vá.

### 3.3. Thu hẹp build context bằng `.dockerignore`

```dockerignore
.git
.env
.venv
__pycache__/
*.pyc
*.log
```

Chạy lệnh build tại thư mục `python-web-demo`: dấu `.` trong lệnh là **đường dẫn build context**, không phải tên image. Dockerfile chỉ `COPY` tệp mà builder nhìn thấy trong context. Bỏ qua các file không cần thiết giúp giảm dữ liệu truyền vào builder và hạn chế nguy cơ vô tình đưa tệp bí mật vào image. Không ghi mật khẩu/token trực tiếp vào Dockerfile hoặc dùng `ARG`/`ENV` để chứa bí mật của quá trình build; khi cần secret ở build time, dùng cơ chế secret mount của BuildKit.

## 4. Build: Dockerfile biến thành image

```bash
docker version
docker build -t demo/python-web:1.0 .
docker image ls demo/python-web
docker image inspect demo/python-web:1.0
```

Khi thực hiện `docker build`, Docker CLI trao đổi với Docker Engine/builder; BuildKit (trên Docker hiện đại) xử lý đồ thị các bước build, giải quyết image nền, thực hiện chỉ thị, dùng cache khi phù hợp và xuất image. Kết quả bao gồm nội dung filesystem theo lớp và cấu hình image. Tùy chỉ thị và builder, không phải mỗi dòng Dockerfile đều tạo ra một lớp filesystem mới; chẳng hạn `CMD`, `USER` và `EXPOSE` chủ yếu thiết lập metadata.

Hãy đọc log build để xác định bước nào dùng cache (`CACHED`) và bước nào chạy lại. Khi sửa `app.py`, lần build tiếp theo sẽ thay đổi kết quả của `COPY` và các bước phụ thuộc; một số lớp nền có thể dùng lại. Với ứng dụng có dependency lớn, nên sắp xếp `COPY` và bước cài thư viện sao cho sửa mã ứng dụng không bắt buộc cài lại toàn bộ dependency.

`demo/python-web:1.0` là một **tag cục bộ** trỏ tới image vừa build; tự đặt tên và tag không đưa image lên registry. Nếu cần phân phối cho máy khác, có thể tag/push lên registry đã cấu hình và để máy đích pull image. Trong CI/CD, image digest thường là định danh đáng tin cậy hơn tag cho triển khai cố định.

Để nhận diện image cụ thể, xem `docker image inspect` (trường `Id`, `Config`, `RootFS`...) và `docker image history demo/python-web:1.0`. Các lệnh này quan sát artifact đã build, chưa tạo hoặc khởi chạy container.

## 5. Run: từ image sang một tiến trình đang phục vụ

```bash
docker run -d --rm --name python-web -p 127.0.0.1:8080:8080 --memory 256m --cpus 1 demo/python-web:1.0
docker ps
docker logs python-web
```

Giải thích các tham số:

- `-d`: chạy ở chế độ tách khỏi terminal; tiến trình ứng dụng **vẫn chạy ở foreground bên trong container**.
- `--name python-web`: đặt tên dễ tham chiếu cho container.
- `--rm`: tự xóa container sau khi nó dừng (image không bị xóa).
- `-p 127.0.0.1:8080:8080`: ánh xạ `host IP : host port : container port`. Ở đây dịch vụ chỉ được publish trên địa chỉ loopback của máy host, phù hợp khi thử nghiệm cục bộ. Nếu dùng `-p 8080:8080`, Docker thường publish trên nhiều/all interface của host tùy cấu hình, nên phải cân nhắc quyền truy cập mạng.
- `--memory 256m --cpus 1`: áp dụng giới hạn tài nguyên để minh họa khả năng kiểm soát lúc chạy; giới hạn này không trở thành nội dung image.

Docker Engine thực hiện nhiều việc khi chạy lệnh trên: lấy image đã chọn, tạo lớp filesystem ghi cho container, áp dụng các thiết lập cách ly và mạng, cấu hình cổng publish, rồi khởi động lệnh mặc định `python app.py`. Về mặt vòng đời, `docker run` có thể hiểu như thao tác tạo rồi khởi động container (`docker create` và `docker start`) được gộp trong một lệnh.

Mở trình duyệt tại `http://127.0.0.1:8080/` và `http://127.0.0.1:8080/health`, hoặc thử:

```bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
```

Với Windows PowerShell 5.1, có thể thay `curl` bằng `Invoke-WebRequest http://127.0.0.1:8080/health` (hoặc dùng `curl.exe`). Kết quả mong đợi từ `/health` là `{"status": "ok"}`. Nếu nhận được phản hồi đó, ta đã kiểm chứng cả quá trình khởi động tiến trình, lắng nghe HTTP và đi qua cổng publish.

### 5.1. Đường đi của một HTTP request

```mermaid
sequenceDiagram
    participant C as Trình duyệt / curl
    participant H as Host:127.0.0.1:8080
    participant N as Mạng container
    participant P as Python PID 1
    C->>H: GET /health
    H->>N: Chuyển đến container:8080 theo -p
    N->>P: TCP + HTTP request
    P-->>N: HTTP 200, JSON
    N-->>H: Phản hồi
    H-->>C: {"status":"ok"}
```

`localhost` ở **host** và `localhost` ở **container** không phải cùng một địa chỉ mạng. Docker thiết lập cách đi từ cổng host đến cổng container khi dùng `-p`; ứng dụng vẫn cần lắng nghe đúng địa chỉ và cổng **bên trong container**. `EXPOSE 8080` trong Dockerfile chỉ diễn đạt ý định, không thay thế được `-p`.

### 5.2. Vì sao tiến trình chính (PID 1) quan trọng?

Container sống cùng vòng đời của **tiến trình chính** được Docker khởi động. Trong không gian PID của container, tiến trình đó thường mang số PID 1; bên ngoài host nó có PID khác. Với Dockerfile ví dụ, lệnh exec form `CMD ["python", "app.py"]` khiến Python là tiến trình chính thay vì được bọc thêm trong một shell.

Khi chạy `docker stop python-web`, Docker gửi tín hiệu kết thúc (thông thường `SIGTERM`) tới tiến trình chính, chờ một khoảng thời gian rồi có thể cưỡng bức kết thúc nếu tiến trình chưa thoát. Vì thế ứng dụng nên nhận tín hiệu, ngừng nhận việc mới, đóng tài nguyên và thoát trong thời gian cho phép. Nếu dùng shell form không phù hợp hoặc chạy ứng dụng kiểu `command &` rồi để shell thoát, việc nhận tín hiệu và vòng đời container có thể sai lệch.

Một container có thể chứa nhiều tiến trình, nhưng cần quản lý rõ tiến trình chính và các tiến trình con. `docker ps` cho biết trạng thái container; `docker top python-web` cho biết các tiến trình liên quan từ phía Docker host. `docker logs` hiển thị dữ liệu ứng dụng viết ra stdout/stderr qua cơ chế logging được cấu hình.

### 5.3. Kiểm tra tình trạng thực tế

```bash
docker ps
docker top python-web
docker logs --tail 30 python-web
docker inspect python-web
```

Trong `docker inspect`, xem các trường `State.Status`, `State.ExitCode`, `State.Health`, `Config.Cmd`, `HostConfig.PortBindings` và `NetworkSettings` theo mục đích chẩn đoán. Dockerfile đã khai báo `HEALTHCHECK`, vì vậy trạng thái health có thể lần lượt là `starting`, `healthy` hoặc `unhealthy`. Trạng thái `running` chỉ chứng tỏ tiến trình chính chưa kết thúc; `healthy` cho biết phép kiểm tra đã thành công theo định nghĩa hiện tại. Endpoint `/health` ở ví dụ chỉ chứng minh HTTP server còn đáp ứng, chưa chứng minh mọi dependency của ứng dụng thật đều sẵn sàng.

## 6. Thay đổi mã nguồn có tự cập nhật container không?

Giả sử đổi thông điệp trong `app.py` thành `"Ban phat hanh moi"`. Container đang chạy vẫn dùng nội dung đã được đóng gói từ image ở lần khởi chạy trước. Muốn cập nhật theo quy trình image-based:

```bash
docker build -t demo/python-web:1.1 .
docker stop python-web
docker run -d --rm --name python-web -p 127.0.0.1:8080:8080 --memory 256m --cpus 1 demo/python-web:1.1
```

Sau đó gọi lại `/`. Đây là ba thao tác khác nhau: **build phiên bản mới → dừng/xóa container cũ → tạo container mới từ image mới**. `docker restart python-web` chỉ khởi động lại cùng container và filesystem hiện có; nó không tự chuyển sang image đã rebuild. Nếu hệ thống cần thay nhiều bản sao mà không gián đoạn dịch vụ, cần cơ chế triển khai/điều phối phù hợp; lệnh minh họa trên chỉ dành cho một container thực hành.

Tệp phát sinh lúc runtime nằm trong lớp ghi của container và sẽ mất khi container bị xóa nếu không được lưu ngoài. Vì vậy dữ liệu bền vững như dữ liệu database, file upload cần volume hoặc dịch vụ lưu trữ thích hợp. Image nên mô tả thứ cần thiết để chạy ứng dụng; không nên phụ thuộc vào các chỉnh sửa thủ công bên trong một container đang sống.

## 7. Các lỗi thường gặp trong chuỗi build → run → serve

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Build lỗi `COPY ... not found` | Đứng sai thư mục khi build, tệp nằm ngoài context hoặc bị `.dockerignore` loại trừ | Kiểm tra vị trí dấu `.` và nội dung `.dockerignore`; đảm bảo `app.py` thuộc build context. |
| Image build được nhưng container thoát ngay | Lệnh `CMD` lỗi, thiếu tệp/permission, ứng dụng kết thúc, cổng bị lỗi khi bind | Xem `docker ps -a`, `docker logs <container>` và `State.ExitCode`; thử khởi chạy foreground để thấy lỗi. Với `--rm`, container có thể đã tự bị xóa nên log/inspect không còn. |
| Container `running` nhưng không truy cập được HTTP | Quên `-p`, ánh xạ sai cổng, app chỉ bind `127.0.0.1` trong container, hoặc cổng host bị chặn/đã dùng | Đối chiếu lệnh `docker run`, `docker ps`, địa chỉ ứng dụng lắng nghe và log. |
| HTTP trả lời nhưng health `unhealthy` | Endpoint sai, phép kiểm tra lỗi, startup chậm, thời gian chờ quá ngắn | Gọi `/health`, kiểm tra `State.Health.Log`; phân biệt lỗi ứng dụng với lỗi câu lệnh healthcheck. |
| Đã sửa mã nhưng vẫn thấy nội dung cũ | Chưa build image mới, hoặc vẫn chạy container tạo từ image cũ | Build lại, xem image đang dùng rồi tạo container mới; kiểm tra đúng tag/digest. |
| `Permission denied` khi ghi tệp | Ứng dụng chạy non-root nhưng thư mục hoặc volume không cho UID tương ứng ghi | Chọn vị trí ghi phù hợp, cấp quyền tại build/deploy; đừng mặc định chuyển về root để tránh lỗi. |
| Container bị dừng khi tăng tải | Vượt giới hạn RAM/CPU, tiến trình lỗi, hoặc phép kiểm tra ngoài gây restart | Xem `docker inspect` (`State.OOMKilled`, exit code), log, CPU/RAM và hành vi ứng dụng. HEALTHCHECK của Docker Engine đơn lẻ không tự động restart container. |

Khi cần giữ lại container lỗi để chẩn đoán, hãy chạy thử **không có `--rm`**, rồi dùng `docker ps -a`, `docker logs` và `docker inspect`. Tránh đưa API key hoặc dữ liệu nhạy cảm vào log khi thu thập bằng chứng.

## 8. Đặt kiến thức này vào quy trình triển khai thực tế

Trong dự án sản xuất, luồng thao tác thường thêm các bước trước và sau bài thực hành:

```mermaid
flowchart TD
    A["Commit mã nguồn"] --> B["Kiểm thử ứng dụng"]
    B --> C["Build image"]
    C --> D["Kiểm tra image và dependency"]
    D --> E["Push registry"]
    E --> F["Deploy theo tag/digest đã chọn"]
    F --> G["Container chạy + healthcheck"]
    G --> H["Quan sát log, metrics, lỗi"]
    H --> I["Cập nhật phiên bản / rollback khi cần"]
```

Một số nguyên tắc có thể áp dụng ngay:

- **Build có thể lặp lại:** dùng phiên bản dependency xác định, kiểm soát image nền, tách secret khỏi image, thiết kế Dockerfile để cache hiệu quả; cân nhắc multi-stage build khi ứng dụng cần bước biên dịch.
- **Image nhỏ và đủ dùng:** chỉ sao chép sản phẩm chạy thực tế; không đưa `.git`, cache phát triển hay credentials vào image. Thường xuyên rà soát và cập nhật image nền.
- **Quyền tối thiểu:** chạy non-root nếu ứng dụng cho phép; tại runtime có thể bổ sung giới hạn CPU/RAM, filesystem chỉ đọc, capability và chính sách mạng phù hợp.
- **Cấu hình tách khỏi mã:** truyền địa chỉ dịch vụ, chế độ vận hành và cấu hình qua cơ chế runtime phù hợp; secrets dùng kênh quản lý bí mật, tránh đưa vào lớp image hoặc log.
- **Quan sát được:** ghi log qua stdout/stderr, định nghĩa healthcheck phản ánh yêu cầu thực tế, kiểm tra readiness trước khi chuyển lưu lượng và xử lý tín hiệu dừng để giảm request lỗi.
- **Dữ liệu có chủ đích:** phân biệt filesystem image, lớp ghi container và volume; thiết kế backup/restore cho dữ liệu cần giữ lại.

Khi đã chạy xong ví dụ, dừng và dọn container bằng:

```bash
docker stop python-web
```

Do có `--rm`, Docker xóa container khi dừng; các image `demo/python-web:1.0` và `demo/python-web:1.1` vẫn còn cho đến khi bạn chủ động xóa chúng.

## 9. Tự kiểm tra hiểu biết

1. Vì sao `docker build` hoàn tất nhưng URL dịch vụ vẫn chưa truy cập được? Phân biệt phần việc của builder và Docker Engine lúc chạy.
2. Nếu Dockerfile có `EXPOSE 8080` nhưng `docker run` không có `-p`, điều gì xảy ra với việc truy cập từ host?
3. Khi đã sửa `app.py`, vì sao `docker restart` container cũ không cập nhật phản hồi HTTP?
4. Trong lệnh `-p 127.0.0.1:8080:8080`, hai số `8080` thuộc phạm vi mạng nào? Vì sao ứng dụng phải lắng nghe `0.0.0.0` bên trong container?
5. Tiến trình chính nhận tín hiệu gì khi `docker stop`? Vì sao dạng exec form của `CMD` hữu ích?
6. Nếu API trả `200` cho `/health` nhưng kết nối database bị hỏng, trạng thái `healthy` có đủ chứng minh hệ thống sẵn sàng phục vụ không? Nên điều chỉnh phép kiểm tra nào?

Sau bài này, người học có thể lần theo chính xác ranh giới giữa **mã nguồn**, **bản dựng**, **image**, **container** và **tiến trình phục vụ**, đồng thời biết kiểm tra từng chặng khi triển khai Docker không chạy như mong đợi.
