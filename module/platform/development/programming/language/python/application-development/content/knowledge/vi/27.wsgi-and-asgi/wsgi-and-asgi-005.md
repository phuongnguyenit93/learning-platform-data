# Chọn máy chủ WSGI như Gunicorn hoặc Waitress theo môi trường

> **Trọng tâm bài học:** Chọn Gunicorn hoặc Waitress theo giao thức ứng dụng, môi trường thực thi và mô hình process/thread, thay vì theo tên framework. **Nguyên tắc cốt lõi:** Xác nhận callable WSGI trước, rồi kiểm tra tài nguyên và vòng đời vận hành; tăng worker hay thread không tự sửa được sai giao thức hoặc phụ thuộc đang nghẽn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định ứng dụng cần WSGI hay ASGI trước khi chọn máy chủ.
- Giải thích khi nào chọn Gunicorn, khi nào chọn Waitress theo môi trường thực thi.
- Phân biệt process, thread, kết nối HTTP và kết nối cơ sở dữ liệu.
- Đọc một lệnh khởi động, kiểm tra phản hồi cục bộ và lập danh sách việc còn thiếu trước khi phát hành.

Một ứng dụng Python chạy được bằng máy chủ phát triển chưa có nghĩa là đã sẵn sàng phục vụ người dùng. Khi phát hành dịch vụ web, cần chọn máy chủ ứng dụng phù hợp với hệ điều hành, giao thức, tài nguyên và cách vận hành. Gunicorn và Waitress đều là lựa chọn cho ứng dụng WSGI, nhưng mô hình xử lý và điều kiện triển khai không giống nhau.

Bài này tập trung vào quyết định chọn máy chủ WSGI trong quy trình xây dựng và phát hành ứng dụng Python. Những ví dụ bên dưới là bài tập cục bộ, không cần cơ sở dữ liệu, tài khoản hay dịch vụ bên ngoài. Các con số worker và thread là điểm xuất phát minh họa, không phải cấu hình tối ưu đã đo.

## 1. Bắt đầu từ giao thức, không phải tên framework

WSGI là giao diện giữa máy chủ và ứng dụng Python, không phải giao thức mà trình duyệt nói trực tiếp. Một callable WSGI nhận `environ` và `start_response`, rồi trả về một iterable chứa các khối `bytes`. Nhờ giao diện chung này, có thể đổi máy chủ mà không nhất thiết phải viết lại phần nghiệp vụ. Xem [đặc tả WSGI trong PEP 3333](https://peps.python.org/pep-3333/).

```mermaid
flowchart TD
    A["Trình duyệt hoặc HTTP client"] -->|HTTPS| B["Reverse proxy hoặc load balancer"]
    B -->|HTTP nội bộ hoặc Unix socket| C["Máy chủ ứng dụng WSGI"]
    C -->|Gọi callable WSGI| D["Ứng dụng Python"]
    D --> E["Cơ sở dữ liệu, API hoặc hàng đợi tác vụ"]
    F["Trình quản lý dịch vụ"] -.-> C
```

Trong sơ đồ này:

- **Framework** cung cấp cấu trúc ứng dụng, routing và các tiện ích nghiệp vụ.
- **Máy chủ WSGI** nhận HTTP và gọi ứng dụng theo giao diện WSGI.
- **Reverse proxy** là lớp đứng trước ứng dụng, có thể xử lý TLS, tài nguyên tĩnh và chính sách HTTP.
- **Trình quản lý dịch vụ** chịu trách nhiệm giữ tiến trình hoạt động và khởi động lại khi cần.

Chỉ đổi máy chủ không tự thêm xác thực, sao lưu dữ liệu hay tính bền vững cho tác vụ nền.

### Ranh giới với ASGI

Nếu điểm vào là ứng dụng ASGI, hoặc yêu cầu bắt buộc có WebSocket theo chuẩn ASGI, cần chọn đường phục vụ ASGI tương ứng. Waitress không biến ứng dụng ASGI thành WSGI. Tương tự, chọn worker WSGI `sync` hoặc `gthread` của Gunicorn không biến chúng thành worker ASGI.

Không nên kết luận rằng mọi phiên bản Gunicorn đều chỉ có WSGI: tài liệu hiện hành có worker ASGI riêng. Khả năng đó phải được kiểm tra theo phiên bản và worker thực sự cài đặt. Bài này chỉ cấu hình đường WSGI. Tham khảo [hướng dẫn ASGI Worker chính thức của Gunicorn](https://gunicorn.org/asgi/).

Việc một framework cho phép viết view bằng `async def` chưa đủ để kết luận toàn bộ ứng dụng đang chạy bằng ASGI. Hãy kiểm tra chính callable được truyền cho máy chủ và tài liệu triển khai của framework.

## 2. Chọn theo môi trường thực thi

Đừng chỉ hỏi “máy tính của lập trình viên dùng hệ điều hành gì?”. Điều quyết định là **tiến trình phục vụ ứng dụng thực sự chạy ở đâu**.

| Môi trường đích | Lựa chọn khởi đầu hợp lý | Điều cần xác nhận |
|---|---|---|
| Máy chủ Linux/Unix, ứng dụng WSGI, đội vận hành quen quản lý nhiều process | Gunicorn | RAM cho các worker, vòng đời tiến trình, proxy phía trước |
| Windows nguyên bản, không có môi trường Linux cho dịch vụ | Waitress | Cách cài thành dịch vụ, log, restart và reverse proxy |
| Container Linux chạy ứng dụng WSGI | Gunicorn hoặc Waitress | CPU/RAM giới hạn của container, số replica, số process mỗi replica |
| Máy Windows nhưng ứng dụng chạy bên trong WSL hoặc container Linux | Đánh giá theo môi trường Linux bên trong | WSL/container không phải là Gunicorn chạy nguyên bản trên Windows |
| Cần cùng một máy chủ WSGI trên cả Windows và Unix | Waitress là ứng viên thuận tiện | Phụ thuộc của chính ứng dụng vẫn phải tương thích cả hai nền tảng |
| Ứng dụng ASGI hoặc yêu cầu WebSocket ASGI | Không dùng cấu hình WSGI trong bài | Chọn máy chủ/worker ASGI tương thích |

Gunicorn được dự án mô tả là máy chủ WSGI HTTP cho Unix; không chọn nó như một máy chủ chạy nguyên bản trên Windows. Xem [thông tin dự án Gunicorn](https://pypi.org/project/gunicorn/). Waitress là máy chủ WSGI thuần Python, hỗ trợ Windows và Unix; tài liệu nhánh stable được đối chiếu ở đây mang phiên bản 3.0.2. Xem [giới thiệu chính thức Waitress](https://docs.pylonsproject.org/projects/waitress/en/stable/).

Các tiêu chí tiếp theo quan trọng hơn một bảng xếp hạng tốc độ chung:

1. **Giao thức:** callable WSGI có đúng là đầu vào của máy chủ không?
2. **Tài nguyên:** ứng dụng chiếm bao nhiêu RAM sau khi nạp và khi xử lý yêu cầu?
3. **Đặc tính công việc:** thời gian chủ yếu dùng CPU hay chờ cơ sở dữ liệu/API?
4. **An toàn đồng thời:** thư viện, đối tượng dùng chung và session dữ liệu có dùng an toàn qua thread không?
5. **Vận hành:** ai quản lý restart, cập nhật, log và dừng dịch vụ?
6. **Hạ tầng:** nền tảng có sẵn proxy, TLS và health check hay phải tự bố trí?

Cả hai máy chủ có thể phù hợp cho một API WSGI nhỏ. “Dùng được” không đồng nghĩa “đội hiện tại vận hành tốt nhất”.

## 3. Hiểu mô hình đồng thời trước khi tăng con số

### Gunicorn: quản lý nhiều worker process

Gunicorn dùng mô hình pre-fork: tiến trình điều phối quản lý các worker process. Với worker `sync`, mỗi worker xử lý một yêu cầu tại một thời điểm. Với `gthread`, mỗi worker có một nhóm thread. Vì vậy, `2` worker `sync` và `2` worker `gthread` có `4` thread mỗi worker không phải cùng một cấu hình. Xem [thiết kế worker Gunicorn](https://gunicorn.org/design/).

Các process có không gian bộ nhớ riêng. Một biến Python toàn cục không phải kho dữ liệu được chia sẻ đáng tin cậy giữa các worker. Nếu hai yêu cầu vào hai worker khác nhau, bộ đếm lưu trong biến toàn cục có thể cho hai kết quả khác nhau. Dùng cơ sở dữ liệu hoặc kho trạng thái phù hợp cho dữ liệu cần nhất quán.

Nhiều process giúp giới hạn ảnh hưởng của lỗi làm chết một worker, nhưng không loại bỏ lỗi chung như hết RAM hoặc cơ sở dữ liệu ngừng hoạt động.

### Waitress: thread pool xử lý ứng dụng

Trong một tiến trình Waitress thông thường, phần I/O mạng được điều phối riêng, còn logic WSGI được giao cho nhóm thread cố định. Khi các thread đều bận, công việc phải chờ thread trống. I/O mạng bất đồng bộ nội bộ không có nghĩa là Waitress thực thi giao diện ASGI. Xem [thiết kế của Waitress](https://docs.pylonsproject.org/projects/waitress/en/stable/design.html).

Thread trong cùng process chia sẻ bộ nhớ. Điều đó tiết kiệm việc nhân bản dữ liệu nhưng đòi hỏi quản lý trạng thái dùng chung cẩn thận. Không chia sẻ tùy tiện một cursor hoặc session cơ sở dữ liệu đang dùng giữa nhiều yêu cầu. Cách tạo và đóng session phải theo hướng dẫn của thư viện dữ liệu.

Một lệnh `waitress-serve` không cung cấp mô hình master và nhiều worker process giống Gunicorn. Nếu cần nhiều tiến trình Waitress độc lập, phải bố trí các instance và cơ chế phân phối yêu cầu ở lớp triển khai.

### Thread không phải lời giải chung cho CPU

Thread hữu ích khi công việc phải chờ I/O. Với bản CPython thông thường có GIL, thêm thread không làm mã Python thuần tính toán nặng chạy song song trên nhiều lõi như nhiều process. Các bản dựng free-threaded và thư viện native có đặc điểm khác, nên cần xác định runtime đang dùng. Xem [tài liệu Python về threading](https://docs.python.org/3/library/threading.html).

Với tác vụ tạo báo cáo lớn hoặc xử lý dữ liệu lâu, thường nên tách thành tác vụ nền có lưu trạng thái. Chuyển tác vụ ấy sang một thread trong web process không bảo đảm nó sống sót khi triển khai lại dịch vụ.

### Ước lượng tài nguyên bằng giả định rõ ràng

Với worker `gthread`, số lượt thực thi WSGI đồng thời danh nghĩa có thể ước lượng bằng:

```text
số worker process × số thread mỗi worker
```

Đây không phải số người dùng, số socket hay thông lượng cam kết. Với `2 × 2`, có khoảng bốn vị trí thực thi ứng dụng, nhưng cả bốn có thể cùng phải chờ một tài nguyên giới hạn khác.

Ví dụ giả định: mỗi worker có pool cơ sở dữ liệu riêng, pool tối đa `3` kết nối và không có overflow. Hai worker trên mỗi replica, ba replica sẽ có trần cấu hình là:

```text
3 kết nối/pool × 2 worker/replica × 3 replica = 18 kết nối
```

Con số thực mở có thể thấp hơn; migration, job nền và công cụ quản trị còn cần phần dự phòng. Tăng worker từ hai lên bốn mà giữ nguyên các tham số khác sẽ nâng trần này lên `36`, dù mã xử lý yêu cầu không đổi. Đây là lý do phải xem máy chủ web và phụ thuộc dữ liệu như một hệ thống chung.

## 4. Sản phẩm mẫu: cùng một callable, hai cách phục vụ

Một nhóm cần kiểm tra điểm vào WSGI trước khi tích hợp vào dịch vụ thật: thành viên dùng Linux/Unix và Windows nguyên bản, chỉ có Python cùng terminal cục bộ. Đầu vào là các yêu cầu `GET`, `HEAD`, `POST` tới `/healthz` và đường dẫn không tồn tại; không có cơ sở dữ liệu hay tác vụ nền. Sản phẩm bàn giao gồm tệp `wsgi_demo.py` hoàn chỉnh, một lệnh phục vụ phù hợp hệ điều hành và bảng phản hồi để nghiệm thu. Chỉ chọn một nhánh máy chủ tại một thời điểm.

### Chuẩn bị ứng dụng nhỏ

Dùng một thư mục thực hành riêng và Python tương thích với bản máy chủ được chọn. Môi trường minh họa có thể dùng Python 3.12 trở lên. Trước khi áp dụng cho dự án thực, kiểm tra yêu cầu Python của đúng bản phát hành; không coi ngưỡng phiên bản trong một bài học là cam kết vĩnh viễn. Tài liệu [cài đặt Gunicorn](https://gunicorn.org/install/) mô tả việc cài trong môi trường ảo.

Tạo tệp `wsgi_demo.py` trong thư mục thực hành:

```python
"""Ứng dụng WSGI cục bộ, không truy cập dịch vụ bên ngoài."""


def application(environ, start_response):
    method = environ.get("REQUEST_METHOD", "GET")
    path = environ.get("PATH_INFO", "/")
    extra_headers = []

    if method not in {"GET", "HEAD"}:
        status = "405 Method Not Allowed"
        body = b"method not allowed\n"
        extra_headers.append(("Allow", "GET, HEAD"))
    elif path == "/healthz":
        status = "200 OK"
        body = b"ok\n"
    else:
        status = "404 Not Found"
        body = b"not found\n"

    headers = [
        ("Content-Type", "text/plain; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("Cache-Control", "no-store"),
    ]
    start_response(status, headers + extra_headers)
    return [] if method == "HEAD" else [body]
```

Callable không có biến trạng thái thay đổi giữa các yêu cầu. `Content-Length` tính trên `bytes`, không tính trên số ký tự Unicode. Với `HEAD`, ứng dụng gửi header tương ứng nhưng không gửi body.

Endpoint `/healthz` chỉ xác nhận đường HTTP đến ứng dụng còn phản hồi. Nó **không** chứng minh cơ sở dữ liệu sẵn sàng hoặc nghiệp vụ hoạt động đúng. Có thể tách kiểm tra sống của tiến trình và kiểm tra sẵn sàng nhận việc khi thiết kế ứng dụng thật.

### Nhánh A: Gunicorn trên Linux/Unix

Các lệnh sau dùng shell kiểu POSIX, đứng tại thư mục chứa `wsgi_demo.py`:

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install gunicorn
./.venv/bin/gunicorn --version
./.venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 --worker-class sync --access-logfile - --error-logfile - wsgi_demo:application
```

Trong `wsgi_demo:application`, phần trước dấu `:` là tên module Python, không có đuôi `.py`; phần sau là đối tượng ứng dụng. Cần đứng đúng thư mục hoặc cài package để Python import được module. Cú pháp điểm vào và factory được mô tả trong [hướng dẫn chạy Gunicorn](https://gunicorn.org/run/).

Muốn minh họa mô hình thread, trước hết dừng lệnh trên bằng `Ctrl+C`, rồi thay bằng:

```bash
./.venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 --worker-class gthread --threads 2 --access-logfile - --error-logfile - wsgi_demo:application
```

Ghi rõ `gthread` giúp người đọc biết chủ ý cấu hình, thay vì suy đoán từ các giá trị mặc định. Hai lệnh là phương án thay thế, không chạy đồng thời trên cùng cổng.

### Nhánh B: Waitress trên Windows nguyên bản

Các lệnh một dòng sau dùng PowerShell, cũng đứng tại thư mục chứa `wsgi_demo.py`:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install waitress
.\.venv\Scripts\python.exe -m pip show waitress
.\.venv\Scripts\waitress-serve.exe --listen=127.0.0.1:8000 --threads=4 --no-expose-tracebacks wsgi_demo:application
```

Không cần kích hoạt môi trường ảo vì các lệnh đã gọi đúng executable bên trong nó. Trên Unix, Waitress cũng dùng được; đường executable tương ứng thường là `./.venv/bin/waitress-serve`.

Waitress nhận điểm vào `MODULE:OBJECT`; nếu đối tượng là factory cần gọi để lấy ứng dụng thì dùng tùy chọn `--call`, không tự chép nguyên cú pháp factory của Gunicorn. Xem [tài liệu waitress-serve](https://docs.pylonsproject.org/projects/waitress/en/stable/runner.html).

Cả hai nhánh đều ghi rõ địa chỉ `127.0.0.1`, chỉ phục vụ trên loopback. Đặc biệt, không bỏ tùy chọn listen của Waitress rồi mặc định rằng nó chỉ nhận kết nối từ máy mình. Không dùng `0.0.0.0` hay `*` cho bài tập này.

### Kiểm tra có giới hạn

Khi một máy chủ đang chạy ở terminal thứ nhất, dùng terminal thứ hai để gửi từng yêu cầu cục bộ:

```bash
curl --max-time 3 -i http://127.0.0.1:8000/healthz
curl --max-time 3 -I http://127.0.0.1:8000/healthz
curl --max-time 3 -i http://127.0.0.1:8000/missing
curl --max-time 3 -i -X POST http://127.0.0.1:8000/healthz
```

Trên PowerShell, có thể dùng `curl.exe` để chỉ rõ chương trình curl thay vì alias của shell. Kỳ vọng lần lượt:

| Yêu cầu | Kết quả ứng dụng mong đợi |
|---|---|
| `GET /healthz` | `200 OK`, body `ok` kèm ký tự xuống dòng |
| `HEAD /healthz` | `200 OK`, `Content-Length: 3`, không có body |
| `GET /missing` | `404 Not Found`, body `not found` kèm ký tự xuống dòng |
| `POST /healthz` | `405 Method Not Allowed`, header `Allow: GET, HEAD`, body `method not allowed` kèm ký tự xuống dòng |

Các header do máy chủ bổ sung có thể khác nhau. Một phản hồi `404` đúng thiết kế không phải lỗi khởi động. Các kiểm tra này chỉ là smoke test, không phải benchmark hoặc kiểm chứng khả năng chịu tải. Kết thúc bằng `Ctrl+C` ở terminal máy chủ; nếu dịch vụ vẫn còn chạy, xác nhận lại đúng tiến trình trước khi dừng.

Những đoạn lệnh là hướng dẫn cho người học, không phải báo cáo rằng chúng đã được chạy trong môi trường của bạn. Với bản phát hành thật, ghi nhận phiên bản đã kiểm thử vào cơ chế khóa phụ thuộc của dự án và triển khai lại từ cùng bộ phụ thuộc đó.

### Phân tích thiết kế và nhánh biên

1. **Giữ nguyên callable khi đổi máy chủ:** Cùng tệp và cùng ma trận phản hồi giúp tách quyết định chọn máy chủ khỏi thay đổi nghiệp vụ. Linux/Unix chọn nhánh Gunicorn, Windows nguyên bản chọn nhánh Waitress; không cần sửa mã ứng dụng để đổi hai nhánh WSGI này.
2. **Không giữ trạng thái thay đổi trong bộ nhớ:** Ví dụ vẫn nhất quán khi yêu cầu rơi vào hai process hoặc hai thread khác nhau. Đây là lựa chọn có chủ đích để kiểm tra giao diện, không phải một mẫu lưu dữ liệu nghiệp vụ.
3. **Giới hạn phạm vi kiểm chứng:** Bind loopback và timeout ba giây cho từng lệnh client giữ việc kiểm tra ở máy thực hành. Phản hồi `/healthz` chỉ nghiệm thu đường phục vụ WSGI, chưa đủ để kết luận sẵn sàng phát hành.

Nhánh biên `HEAD /healthz` phải giữ `Content-Length: 3` nhưng không trả body; đường dẫn lạ trả `404`, còn phương thức không hỗ trợ trả `405` cùng `Allow`. Nếu nhận `Address already in use`, chưa gửi bộ kiểm tra: dừng đúng máy chủ của nhánh trước bằng `Ctrl+C`, rồi khởi động lại nhánh đã chọn để không nghiệm thu nhầm tiến trình.

## 5. Đừng gán cùng ý nghĩa cho các tùy chọn khác tên

| Khái niệm | Gunicorn | Waitress | Cách hiểu khi chọn cấu hình |
|---|---|---|---|
| Process xử lý ứng dụng | `workers` | Không có tùy chọn master/worker tương đương trong một lần chạy thông thường | Không đổi máy chủ bằng cách đổi tên một cờ |
| Thread xử lý ứng dụng | `threads` với `gthread` | `threads` | Chỉ tăng khi ứng dụng và phụ thuộc dùng thread an toàn |
| Worker không phản hồi | `timeout` theo cơ chế giám sát worker | Không đồng nhất với `channel_timeout` | Không coi mọi timeout là hạn chót của endpoint |
| Dừng worker có thời gian chờ | `graceful_timeout` | Phải phối hợp với cơ chế dừng của dịch vụ và nền tảng | Kiểm thử hành vi triển khai lại với yêu cầu đang chạy |
| Log truy cập | Có tùy chọn access log | Cần proxy hoặc middleware cho log lưu lượng | Log lỗi không thay thế access log |

Ở Gunicorn, `timeout` giám sát worker im lặng; với worker không phải `sync`, nó không đơn giản là thời lượng tối đa của từng yêu cầu. `sync` cũng không dùng HTTP keep-alive theo cách của `gthread`. Tra cứu đúng ý nghĩa trong [tham chiếu cấu hình Gunicorn](https://gunicorn.org/reference/settings/), không sao chép một bộ timeout cho mọi worker.

Ở Waitress, `channel_timeout` liên quan đến kết nối không hoạt động, không phải cơ chế cưỡng bức hủy một hàm nghiệp vụ đang chạy. Các thiết lập `threads`, `connection_limit` và `backlog` điều khiển những loại tài nguyên khác nhau. Mô tả và mặc định theo phiên bản nằm trong [tham chiếu tham số Waitress](https://docs.pylonsproject.org/projects/waitress/en/stable/arguments.html).

Dù dùng máy chủ nào, cần đặt giới hạn chờ ở nơi thực sự thực hiện I/O: HTTP client, truy vấn dữ liệu, chờ lấy connection từ pool. Ví dụ, nếu nghiệp vụ chỉ cho phép một yêu cầu mất vài giây, một HTTP client không giới hạn thời gian đọc có thể giữ chỗ xử lý quá lâu. Tăng số thread chỉ làm nhiều yêu cầu cùng mắc kẹt hơn.

Thiết kế ngân sách thời gian từ trong ra ngoài: phần gọi phụ thuộc cần kết thúc đủ sớm để ứng dụng còn thời gian trả lỗi có kiểm soát trước khi proxy bỏ cuộc. Ngắt kết nối từ proxy không bảo đảm truy vấn đã hủy hoặc giao dịch đã rollback. Cần thiết kế giao dịch và khả năng thử lại phù hợp với nghiệp vụ.

## 6. Đặt máy chủ trong kiến trúc phát hành an toàn

Ví dụ loopback trong bài chưa phải cấu hình public hoàn chỉnh. Trước khi công bố dịch vụ, xác định rõ:

1. Lớp nào nhận kết nối từ bên ngoài và cung cấp HTTPS?
2. Lớp nào giới hạn kích thước yêu cầu, tốc độ và thời gian chờ?
3. Ai có thể kết nối trực tiếp tới backend, bỏ qua proxy?
4. Lớp nào kiểm tra host hợp lệ và ghi nhận địa chỉ người dùng?
5. Dịch vụ chạy bằng tài khoản nào, có quyền ghi vào những nơi nào?

Gunicorn khuyến nghị có reverse proxy phía trước; với worker `sync`, proxy cần đệm lưu lượng từ client chậm theo hướng dẫn triển khai. Điều này không được thay bằng việc chỉ tăng worker. Xem [triển khai Gunicorn](https://gunicorn.org/deploy/).

Waitress không hỗ trợ TLS nguyên bản, nên cần một lớp kết thúc TLS phù hợp khi phục vụ HTTPS. Xem [Waitress phía sau reverse proxy](https://docs.pylonsproject.org/projects/waitress/en/stable/reverse-proxy.html). Không suy ra rằng mọi máy chủ WSGI đều có cùng giới hạn TLS.

### Chỉ tin header chuyển tiếp từ đúng proxy

Header như `X-Forwarded-Proto` chỉ đáng tin khi được proxy hợp lệ kiểm soát. Nếu client có thể tự gửi header ấy trực tiếp vào backend, ứng dụng có thể hiểu sai nguồn hoặc scheme của yêu cầu.

- Với Gunicorn, rà soát `forwarded_allow_ips` và cấu hình scheme tương ứng. Không coi tùy chọn này như cơ chế tự động biến mọi header IP thành địa chỉ client đã xác thực.
- Với Waitress, xác định `trusted_proxy`, số proxy tin cậy và tập `trusted_proxy_headers` cần dùng; giữ việc loại bỏ header proxy không tin cậy.
- Không dùng wildcard tin cậy mọi nguồn chỉ để chữa lỗi URL sinh ra sai scheme.
- Chặn đường đi vòng qua proxy bằng thiết kế mạng hoặc quyền truy cập phù hợp.

Nếu proxy và ứng dụng chạy trên hai container khác nhau, loopback của container ứng dụng không phải loopback của container proxy. Lúc đó cần thiết kế mạng nội bộ cụ thể; không sửa `127.0.0.1` thành địa chỉ lắng nghe mọi interface mà bỏ qua quyền truy cập cổng.

### Nguyên tắc đặc quyền tối thiểu

Chạy dịch vụ bằng tài khoản không có quyền quản trị. Không bật debug tương tác hoặc trả traceback cho người dùng. Giữ bí mật ngoài mã nguồn, không đưa mật khẩu vào lệnh có thể xuất hiện trong lịch sử shell hay danh sách process. Tệp upload và tệp tạm phải có hạn mức, quyền và nơi lưu thích hợp; worker nhiều hơn không tạo thêm dung lượng đĩa.

## 7. Vận hành, dữ liệu và tác vụ nền

### Quản lý vòng đời

Một lệnh chạy trong terminal có ích để học nhưng không thay thế việc quản lý dịch vụ:

- Khởi động lại khi process chết, nhưng tránh vòng lặp restart quá nhanh che khuất lỗi.
- Ghi rõ thư mục làm việc, executable, biến môi trường và quyền truy cập.
- Khi triển khai, ngừng chuyển yêu cầu mới tới instance sắp dừng, cho yêu cầu đang chạy thời gian kết thúc trong giới hạn.
- Chỉ đưa instance mới vào phục vụ sau khi kiểm tra sẵn sàng đạt yêu cầu.
- Chuẩn bị đường quay lại bản phát hành trước nếu lỗi xuất hiện.

Gunicorn có cơ chế điều phối worker của riêng nó; vẫn cần lớp quản lý bên ngoài nếu toàn bộ dịch vụ chết hoặc máy chủ khởi động lại. Với Waitress, việc giám sát process và thay instance cần được bố trí ở lớp dịch vụ/nền tảng. Trong container, để tiến trình chạy foreground cho nền tảng quản lý thay vì tự daemon hóa bên trong.

Không bật tự động reload mã nguồn làm chiến lược phát hành production. Trình quản lý dịch vụ có thể gửi tín hiệu dừng khác với việc nhấn `Ctrl+C`; cần kiểm tra hành vi thật của môi trường đích trước khi cam kết không gián đoạn.

### Khởi tạo phải phù hợp process và thread

Đừng đặt migration dữ liệu hoặc lịch gửi email trong lúc import module ứng dụng: mỗi worker hoặc mỗi lần restart có thể chạy lại. Chạy migration bằng bước phát hành riêng có kiểm soát. Tác vụ cần bền vững nên có hàng đợi và worker nền thích hợp, không dựa vào một thread vô danh của web process.

Với mô hình fork, kiểm tra hướng dẫn của thư viện trước khi tạo connection hoặc đối tượng nền ở process cha. Đừng mặc định có thể kế thừa một connection đang mở để nhiều worker dùng chung. Không bật preload chỉ vì nghĩ nó luôn tiết kiệm RAM mà chưa đánh giá vòng đời tài nguyên.

### Quan sát đúng lớp

Gunicorn có thể ghi access log theo cấu hình. Waitress ghi lỗi và thông tin vận hành nhưng không tự ghi từng lượt truy cập; cần proxy hoặc middleware phù hợp. Xem [tài liệu access logging của Waitress](https://docs.pylonsproject.org/projects/waitress/en/stable/logging.html).

Theo dõi tối thiểu: số lỗi HTTP, độ trễ p95, CPU, RAM, restart, mức bận của pool dữ liệu và dấu hiệu công việc xếp hàng. Khi có request ID, liên kết log proxy với log ứng dụng. Tránh ghi token, cookie, mật khẩu và dữ liệu nhạy cảm chỉ để chẩn đoán một lỗi timeout.

## 8. Cách so sánh mà không tự đánh lừa mình

Không kết luận “Gunicorn nhanh hơn” hay “Waitress nhẹ hơn” từ một lần gọi `/healthz`. Endpoint này không đại diện cho truy vấn dữ liệu, serialization hoặc lời gọi API trong ứng dụng thật.

Một so sánh có ích cần giữ cố định:

- Phiên bản ứng dụng, Python và các phụ thuộc liên quan.
- Giới hạn CPU/RAM, dữ liệu thử và chính sách proxy.
- Cơ chế log và trạng thái cache có ảnh hưởng đáng kể.
- Chỉ tiêu chấp nhận: độ trễ, tỷ lệ lỗi, tài nguyên và khả năng khôi phục.

Thay một biến mỗi lần: tăng worker hoặc thread ở mức nhỏ, quan sát, rồi quyết định giữ hay quay lại. Nếu RAM tăng mạnh trong khi p95 xấu đi, thêm worker không phải cải thiện. Nếu phần lớn độ trễ là chờ connection, xem lại pool và truy vấn trước khi đổi máy chủ.

Chỉ thực hiện đo tải trong môi trường thử nghiệm do bạn quản lý, có mức yêu cầu và thời gian chạy được giới hạn trước. Bài này không yêu cầu chạy đo tải, tạo nhiều kết nối hay gửi lưu lượng tới hệ thống thực.

Một ghi nhận lựa chọn ngắn nên có dạng:

> Ứng dụng dùng WSGI; môi trường đích là Windows nguyên bản; chọn Waitress để không thêm lớp Linux chỉ phục vụ máy chủ web. Bắt đầu với bốn thread trong môi trường thử nghiệm, quản lý bằng dịch vụ, đặt sau lớp HTTPS. Chưa tăng thread trước khi kiểm tra tính an toàn của thư viện dữ liệu và mức dùng pool. Xem lại quyết định nếu giao thức hoặc yêu cầu mở rộng thay đổi.

Đây là lập luận theo điều kiện cụ thể, không phải tuyên bố một máy chủ tốt hơn trong mọi hoàn cảnh.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cố chạy Gunicorn trên Windows nguyên bản rồi tăng worker khi lỗi | Chọn sai môi trường hỗ trợ; con số worker không sửa được khác biệt nền tảng | Chọn Waitress hoặc chuyển tiến trình sang môi trường Linux đã được chấp thuận; xác nhận lại nơi thực thi |
| `ModuleNotFoundError` hoặc không tìm thấy callable; đổi tên file ngẫu nhiên | Sai môi trường ảo, đường import, tên object hoặc nhầm object với factory khiến máy chủ không nạp được ứng dụng | Đứng đúng thư mục, dùng executable trong `.venv` và kiểm tra `wsgi_demo:application`, không thêm `.py`; chỉ dùng `--call` của Waitress khi thật sự là factory |
| `Address already in use`; dừng hàng loạt process để giải phóng cổng | Nhánh trước hoặc process khác đang giữ cổng; có thể dừng nhầm công việc không liên quan | Xác nhận đúng tiến trình đã khởi động, dừng nhánh trước bằng `Ctrl+C` rồi chỉ khởi chạy một nhánh |
| Trình duyệt ngoài máy không vào được ví dụ; định mở cổng public | Bind loopback cố ý không nhận kết nối từ máy khác; mở rộng listen sẽ đổi phạm vi truy cập | Giữ `127.0.0.1:8000` và dùng client trên cùng máy; yêu cầu triển khai mạng phải được thiết kế riêng |
| Chậm dù CPU rảnh; tăng thread hoặc tắt mọi timeout | Chờ dữ liệu/API hoặc cạn pool giữ chỗ thực thi; tăng đồng thời có thể làm phụ thuộc nghẽn hơn | Xem độ trễ truy vấn và thời gian chờ pool, đặt timeout ở client dữ liệu/API, chỉ đổi worker/thread sau khi có số đo |
| Bộ đếm toàn cục trả kết quả khác nhau giữa các yêu cầu | Các worker process có bộ nhớ riêng; dữ liệu nghiệp vụ trở nên không nhất quán | Chuyển trạng thái cần chia sẻ sang kho dữ liệu thích hợp; quản lý session theo yêu cầu thay vì chia sẻ tùy tiện |
| URL sai scheme sau proxy; định tin mọi nguồn bằng wildcard | Scheme gốc hoặc header proxy sai; tin nguồn không xác định có thể nhận giá trị do client tự gửi | Kiểm tra header do proxy ghi lại, giới hạn proxy tin cậy và chặn đường truy cập trực tiếp backend trước khi sửa ứng dụng |
| Không có log từng request ở Waitress nên kết luận không có lưu lượng | Log vận hành không phải access log; thiếu dữ liệu để truy vết yêu cầu | Bố trí access log ở proxy hoặc middleware, kiểm tra một yêu cầu cục bộ và giữ token/cookie ngoài log |

Khi một thay đổi khiến lỗi xuất hiện, ghi nhận cấu hình trước/sau và quay lại cấu hình đã biết nếu cần. Chẩn đoán theo lớp: import ứng dụng, khởi động máy chủ, phản hồi loopback, rồi mới tới proxy và mạng ngoài.

## Bài thực hành

Các tình huống sau độc lập và giả định, không cần khởi chạy dịch vụ.

1. **Chọn theo hệ điều hành:** Một ứng dụng WSGI chạy trên máy chủ Windows nguyên bản. Đội vận hành đã có quy trình dịch vụ Windows và không muốn đưa thêm Linux vào hệ thống. Viết quyết định gồm tên máy chủ, lý do và ít nhất bốn thành phần vận hành còn cần bổ sung.
2. **Tính ngân sách dữ liệu:** Mỗi worker có pool dữ liệu riêng tối đa bốn connection, không overflow. Có ba worker mỗi replica và hai replica. Tính trần cấu hình connection, chưa tính công cụ quản trị và job nền; giải thích có luôn quan sát được đúng số đó đang mở hay không.
3. **Xử lý tình huống nghẽn:** Một ứng dụng WSGI trên Linux dùng hai worker `gthread`, mỗi worker hai thread. Đội dự án muốn tăng mỗi worker lên tám thread vì cơ sở dữ liệu phản hồi chậm. Nêu ba việc phải kiểm tra trước khi tăng, số vị trí thực thi danh nghĩa trước/sau thay đổi và một dấu hiệu để quay lại cấu hình cũ.
4. **Thiết kế lại lựa chọn giao thức:** Một dịch vụ mới bắt buộc có WebSocket theo giao diện ASGI, trong khi kế hoạch cũ dùng Waitress. Viết ghi nhận quyết định 3–5 câu: tăng thread có giải quyết được không, phải đổi đường phục vụ thế nào, và nếu cân nhắc Gunicorn thì cần xác minh những thông tin nào trước khi chấp nhận. Không cần viết lệnh ASGI.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Waitress** là lựa chọn khởi đầu hợp lý vì hỗ trợ Windows nguyên bản, phù hợp quy trình hiện có. Còn cần quản lý dịch vụ, restart, log, TLS/proxy, health check và quyền chạy phù hợp. Không cần chuyển hệ điều hành chỉ để dùng một tên máy chủ quen thuộc.
2. `4 × 3 × 2 = 24` connection theo cấu hình. Phải dành thêm ngân sách cho các thành phần ngoài web worker. Không khẳng định luôn có đúng 24 connection đang mở vì pool có thể chỉ tạo hoặc sử dụng một phần khả năng tối đa tùy thời điểm và cách triển khai.
3. Kiểm tra **nguyên nhân chậm của truy vấn**, **giới hạn/pool connection**, và **tính an toàn qua thread của tài nguyên dùng chung**. Số vị trí thực thi tăng từ `2 × 2 = 4` lên `2 × 8 = 16`, không có nghĩa truy vấn nhanh gấp bốn. Đồng thời quan sát RAM, hàng đợi và timeout; nếu độ trễ p95 hoặc tỷ lệ lỗi xấu đi trong cùng điều kiện thử nghiệm đã giới hạn, quay lại cấu hình đã biết vì thêm thread đang không cải thiện mục tiêu.
4. Không giữ Waitress chỉ bằng cách tăng thread, vì thread không đổi giao thức WSGI thành ASGI. Cần máy chủ hoặc worker phục vụ callable ASGI và WebSocket tương thích. Nếu dùng Gunicorn, xác minh phiên bản cài đặt, tài liệu worker ASGI của phiên bản đó và điểm vào ứng dụng. Không dùng `sync`/`gthread` như thể đó là ASGI; chỉ chấp nhận quyết định sau khi kế hoạch kiểm chứng tương thích đã rõ.

</details>

## Câu hỏi tự kiểm tra

1. Hai worker `sync` và hai worker `gthread`, mỗi worker hai thread, khác nhau thế nào về số vị trí thực thi ứng dụng danh nghĩa?
2. Tại sao `channel_timeout` của Waitress không thể thay cho timeout khi gọi API bên ngoài?
3. `/healthz` trả `200` có chứng minh ứng dụng sẵn sàng xử lý nghiệp vụ cần cơ sở dữ liệu không? Vì sao?
4. Vì sao `HEAD /healthz` trong sản phẩm mẫu không trả body nhưng vẫn có `Content-Length: 3`?
5. Nếu backend nhận trực tiếp header `X-Forwarded-Proto` từ client không tin cậy, điều gì có thể sai và cần xác định ranh giới tin cậy ở đâu?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Hai worker `sync` có hai vị trí, mỗi worker xử lý một yêu cầu tại một thời điểm; hai worker `gthread` với hai thread mỗi worker có bốn vị trí. Đây chỉ là khả năng thực thi danh nghĩa, không phải số người dùng hay thông lượng được bảo đảm.
2. `channel_timeout` xử lý kết nối mạng không hoạt động, không cưỡng bức dừng hàm nghiệp vụ đang chờ API. Cần đặt timeout ngay trong HTTP client để giới hạn thời gian chiếm thread và trả lỗi có kiểm soát.
3. Không, vì endpoint mẫu chỉ trả một body cố định và không truy vấn cơ sở dữ liệu. Muốn quyết định sẵn sàng phải có kiểm tra phù hợp với các phụ thuộc cần thiết, tách khỏi kiểm tra sống khi thích hợp.
4. `HEAD` trả metadata tương ứng với `GET` nhưng không gửi body. Body của `GET` là ba byte `ok` kèm ký tự xuống dòng, nên độ dài biểu diễn vẫn là ba, không phải không.
5. Ứng dụng có thể suy ra sai scheme gốc và sinh URL sai nếu tin giá trị do client tự đặt. Phải xác định proxy được phép ghi header, cấu hình tập proxy tin cậy ở máy chủ/middleware phù hợp và ngăn đường đi vòng trực tiếp tới backend.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận điểm vào là callable WSGI; nếu yêu cầu ASGI/WebSocket thì chọn đường phục vụ khác, không dùng hai lệnh WSGI mẫu.
- [ ] Ghi rõ hệ điều hành thực thi, phiên bản Python và phiên bản máy chủ đã kiểm thử trong bộ phụ thuộc có thể tái tạo.
- [ ] Kiểm tra tên `MODULE:OBJECT`, thư mục làm việc và executable trong môi trường ảo; phân biệt object với factory.
- [ ] Đối chiếu đủ kết quả `GET`, `HEAD`, đường dẫn lạ và phương thức không hỗ trợ theo bảng sản phẩm mẫu, trên loopback và từng yêu cầu có timeout.
- [ ] Giữ ví dụ ở `127.0.0.1`; với triển khai thật, xác định lớp HTTPS, quyền truy cập backend và phạm vi proxy tin cậy, không mở wildcard để chữa lỗi.
- [ ] Ghi số process/thread, xác nhận tài nguyên dùng thread an toàn và tính trần pool dữ liệu qua mọi worker/replica, có dự phòng ngoài web worker.
- [ ] Đặt giới hạn chờ cho I/O phụ thuộc; không dùng timeout giám sát worker hoặc kết nối như hạn chót duy nhất của nghiệp vụ.
- [ ] Xác định tài khoản chạy không có quyền quản trị, giữ debug/traceback tắt và kiểm tra bí mật không xuất hiện trong lệnh hoặc log.
- [ ] Bố trí log lỗi và access log phù hợp từng máy chủ; xác nhận nơi quan sát độ trễ, lỗi, RAM, restart và pool mà không ghi token/cookie.
- [ ] Ghi quy trình giám sát, dừng có giới hạn, restart và quay lại bản cũ; tách migration và tác vụ bền vững khỏi import hoặc thread của web process.

## Kết luận

Chọn giao thức trước, môi trường thực thi sau, rồi mới chọn mô hình đồng thời và thông số. Gunicorn thường thuận tiện cho WSGI trên Unix với nhu cầu điều phối nhiều worker; Waitress thuận tiện cho Windows nguyên bản và những triển khai WSGI muốn mô hình thread pool đơn giản. Quyết định đúng còn bao gồm proxy, giới hạn tài nguyên, dữ liệu, log và vòng đời phát hành, không chỉ một câu lệnh khởi động.

## Tài liệu tham khảo

- [PEP 3333 – Python Web Server Gateway Interface v1.0.1](https://peps.python.org/pep-3333/): Tra cứu hợp đồng callable WSGI, kiểu `bytes`, `start_response` và xử lý phản hồi.
- [Gunicorn – Design](https://gunicorn.org/design/): Tra cứu mô hình pre-fork, worker `sync`, `gthread` và căn cứ chọn mô hình đồng thời.
- [Gunicorn – Settings](https://gunicorn.org/reference/settings/): Tra ý nghĩa tùy chọn worker/thread, timeout, log và proxy theo tài liệu phiên bản áp dụng.
- [Waitress – Tài liệu chính thức](https://docs.pylonsproject.org/projects/waitress/en/stable/): Tra nền tảng/Python được hỗ trợ và các mục thiết kế, CLI, log, reverse proxy; nhánh stable đối chiếu trong bài là 3.0.2.
- [Waitress – waitress-serve](https://docs.pylonsproject.org/projects/waitress/en/stable/runner.html): Tra cú pháp `MODULE:OBJECT`, factory `--call`, listen và cờ không lộ traceback.
- [Waitress – Arguments to waitress.serve](https://docs.pylonsproject.org/projects/waitress/en/stable/arguments.html): Tra giới hạn thread, kết nối, timeout và các thiết lập proxy tin cậy.
