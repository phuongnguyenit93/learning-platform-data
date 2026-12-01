# HEALTHCHECK và cấu hình kiểm tra sức khỏe

## 1. Vì sao container đang chạy vẫn có thể không khỏe?

Một container được Docker Engine báo cáo là `running` chỉ có nghĩa **tiến trình khởi đầu của container vẫn đang chạy**. Điều đó không chứng minh ứng dụng bên trong đang đáp ứng yêu cầu sử dụng. Ví dụ: tiến trình HTTP vẫn tồn tại nhưng không còn nhận request, pool kết nối bị kẹt, một worker quan trọng đã chết, hoặc API trả lỗi liên tục.

Dockerfile cho phép khai báo chỉ thị **`HEALTHCHECK`** để cung cấp một phép kiểm tra thực thi định kỳ **bên trong container**. Docker Engine sử dụng kết quả để gắn nhãn sức khỏe cho container: `starting`, `healthy` hoặc `unhealthy`. Đây là tín hiệu giám sát, **không phải cơ chế tự sửa lỗi**.

Trong chương **Dockerfile** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, hiểu `HEALTHCHECK` giúp kết nối Docker Engine, image, container, BuildKit và Compose với các hoạt động triển khai, giám sát, kiểm soát tài nguyên và chẩn đoán sự cố.

Sau khi học, bạn có thể:

- Giải thích sự khác nhau giữa **trạng thái vòng đời container** và **trạng thái sức khỏe ứng dụng**.
- Viết `HEALTHCHECK` đúng cú pháp shell/exec, biết khi nào dùng `HEALTHCHECK NONE`.
- Thiết kế endpoint/lệnh healthcheck có ý nghĩa, nhẹ, giới hạn thời gian và không rò rỉ bí mật.
- Chọn `interval`, `timeout`, `retries`, `start-period` và `start-interval` theo đặc tính startup/runtime.
- Quan sát health status, kết quả probe và sự kiện bằng `docker ps`, `docker inspect` và `docker events`.
- Ghi đè healthcheck tại `docker run`/Compose và hiểu giới hạn của `depends_on: condition: service_healthy`.
- Khoanh vùng ứng dụng không khỏe mà không nhầm `HEALTHCHECK` với restart policy hoặc cơ chế điều phối.

## 2. Phép kiểm tra nằm ở đâu trong kiến trúc Docker?

`HEALTHCHECK` được khai báo ở **image** bởi Dockerfile, hoặc cấu hình/ghi đè khi tạo **container**. Docker Engine lên lịch thực thi lệnh kiểm tra trong môi trường của container và lưu kết quả gần đây trong metadata sức khỏe. Kết quả được phản ánh trong output Docker CLI và sự kiện chuyển trạng thái.

```mermaid
flowchart TB
    DF["Dockerfile: HEALTHCHECK CMD ..."] --> B["BuildKit / docker build"]
    B --> IMG["Image chứa healthcheck mặc định"]
    IMG --> CT["Container"]
    OV["docker run / Compose: ghi đè healthcheck"] --> CT
    D["Docker Engine"] -->|"Lên lịch và thực thi probe"| CT
    CT -->|"Exit code + output"| D
    D --> HS["Health status: starting / healthy / unhealthy"]
    HS --> CLI["docker ps / inspect / events"]
    HS --> ORCH["Giám sát hoặc điều phối bên ngoài, nếu có"]
```

**Điểm phân biệt quan trọng:**

- `HEALTHCHECK` không được chạy **trong khi build image** chỉ vì có mặt trong Dockerfile. Nó được lưu thành cấu hình image và được Engine dùng khi container chạy.
- Probe chạy trong **môi trường container**: filesystem, network namespace, runtime tools và quyền được cấu hình. Vì vậy, `127.0.0.1` trong HTTP healthcheck thường là **chính container đó**, không phải host hoặc container khác.
- Một container chạy từ image có thể **ghi đè hoặc tắt** healthcheck mặc định khi tạo; container khác dùng cùng image có thể có healthcheck khác.
- Không có healthcheck thì container không mang trạng thái `healthy/unhealthy` theo cơ chế này. `running` không tự đồng nghĩa `healthy`.
- Docker Engine độc lập **không tự restart container chỉ vì `unhealthy`**. Muốn tự thay thế, loại khỏi tải hoặc cảnh báo cần cơ chế phù hợp ở lớp ứng dụng, giám sát hay điều phối.

### 2.1 Vòng đời và sức khỏe là hai trục khác nhau

| Vòng đời Docker container | Health status | Ý nghĩa |
| --- | --- | --- |
| `running` | `starting` | Ứng dụng đang được kiểm tra, chưa đủ bằng chứng khỏe hoặc đang trong giai đoạn khởi động |
| `running` | `healthy` | Probe gần đây thành công theo quy tắc được cấu hình |
| `running` | `unhealthy` | Probe thất bại đủ ngưỡng; PID 1 vẫn có thể đang chạy |
| `running` | Không có trạng thái health | Container không có healthcheck đang được áp dụng |
| `exited` / `dead` | Không còn là một container chạy khỏe | Tiến trình/container đã kết thúc; xem `State` và exit code để tìm nguyên nhân |

Trạng thái `healthy` chỉ nói rằng **phép kiểm tra đã thành công**, không chứng minh mọi tính năng, transaction, dependency và yêu cầu bảo mật của ứng dụng đều tốt.

## 3. Cú pháp `HEALTHCHECK` trong Dockerfile

Có hai dạng chính:

```dockerfile
# Dạng khai báo một phép kiểm tra
HEALTHCHECK [OPTIONS] CMD command

# Tắt healthcheck kế thừa từ base image
HEALTHCHECK NONE
```

`command` ở đây là ký hiệu cú pháp, không phải câu lệnh cần chạy nguyên văn. Dockerfile không chạy cả hai dòng cùng lúc để có “hai healthcheck”; **chỉ healthcheck cuối cùng có hiệu lực** trong cấu hình image, kể cả trường hợp `HEALTHCHECK NONE`.

### 3.1 Shell form: thuận tiện cho điều kiện đơn giản

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD curl --fail --silent --show-error --max-time 2 http://127.0.0.1:8080/health || exit 1
```

Lệnh trên minh họa một ứng dụng HTTP trên cổng 8080:

- `curl --fail` trả mã lỗi khi phản hồi HTTP biểu thị lỗi (phần lớn trường hợp 4xx/5xx).
- `--max-time 2` giới hạn thời gian do `curl` tự quản lý; `--timeout=3s` là giới hạn do Docker đặt lên **toàn bộ healthcheck**.
- `--silent --show-error` hạn chế output tiến trình khi bình thường nhưng vẫn có thông tin lỗi.
- `|| exit 1` biến lỗi probe thành exit code khác 0 rõ ràng.
- Lệnh chạy qua shell theo ngữ nghĩa Dockerfile trên Linux; image **phải có shell và curl**.

Nếu image không chứa `curl` (ví dụ nhiều image Alpine tối giản, distroless, `scratch`), đây sẽ là healthcheck sai. Không được cho rằng chỉ vì Dockerfile build thành công thì lệnh healthcheck cũng chạy được.

### 3.2 Exec form: tránh phụ thuộc cú pháp shell

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
```

Với dạng JSON array, Docker thực thi trực tiếp chương trình được chỉ định, không cần shell để phân tích `&&`, `||` hoặc biến môi trường dạng shell. Điều kiện: `python` và file `/app/healthcheck.py` có sẵn trong image, quyền chạy và các dependency đầy đủ.

**Không viết** `|| exit 1` bên trong exec-form array rồi kỳ vọng Docker tự hiểu toán tử shell. Nếu muốn logic điều kiện, hãy viết chương trình kiểm tra hoặc chủ động gọi shell trong image có shell.

### 3.3 `HEALTHCHECK NONE` và kế thừa cấu hình

Image nền có thể chứa healthcheck riêng. Nếu Dockerfile tạo image mới bằng `FROM` image đó, cấu hình healthcheck có thể được kế thừa. Bạn có thể thay bằng healthcheck phù hợp ứng dụng hoặc tắt nó:

```dockerfile
FROM some-base-image:verified
HEALTHCHECK NONE
```

`HEALTHCHECK NONE` chỉ **vô hiệu hóa cấu hình healthcheck của image đầu ra**, không tắt ứng dụng, không sửa image nền trên registry. Nó thích hợp khi healthcheck của base không phù hợp và bạn có cơ chế thay thế rõ ràng; không nên tắt healthcheck chỉ để che tình trạng unhealthy của ứng dụng.

### 3.4 Một image không có nhiều healthcheck độc lập

Nếu trong một stage có hai chỉ thị `HEALTHCHECK`, Docker dùng chỉ thị cuối cùng (các trình kiểm tra Dockerfile có thể cảnh báo về chỉ thị lặp). Muốn kiểm tra nhiều điều kiện, một script healthcheck có thể kết hợp các phép thử, hoặc chọn một endpoint tổng hợp được ứng dụng quản lý.

Không nên gom tất cả dependency không quan trọng vào một phép kiểm tra đến mức chỉ một dịch vụ phụ gặp lỗi cũng khiến container bị coi không khỏe trong mọi kịch bản.

## 4. Các tùy chọn thời gian và ngưỡng thất bại

Cú pháp minh họa đầy đủ:

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --start-period=30s \
            --start-interval=5s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
```

`--start-interval` được hỗ trợ trong các phiên bản Docker Engine mới (từ Docker Engine 25.0); nếu Engine/build tool hoặc Dockerfile frontend cũ không nhận tùy chọn này, hãy bỏ nó và kiểm tra khả năng hỗ trợ thực tế.

| Tùy chọn Dockerfile | Vai trò | Cách chọn |
| --- | --- | --- |
| `--interval=30s` | Khoảng thời gian giữa các lần kiểm tra khi chạy bình thường; mốc lập lịch gắn với việc hoàn tất lần kiểm tra trước | Đủ nhanh để phát hiện lỗi nhưng không tạo tải đáng kể |
| `--timeout=3s` | Thời gian tối đa cho một lần chạy healthcheck trước khi bị coi thất bại | Phù hợp mức trễ hợp lý của phép kiểm tra |
| `--retries=3` | Số lần kiểm tra thất bại liên tiếp cần đạt ngưỡng để đổi sang `unhealthy` sau giai đoạn khởi động | Giảm báo động giả vì lỗi ngắn |
| `--start-period=30s` | Thời gian ưu đãi khi container mới bắt đầu; các thất bại trong giai đoạn này chưa tính vào ngưỡng như thông thường | Chọn theo thời gian warm-up thực tế |
| `--start-interval=5s` | Khoảng kiểm tra ngắn hơn trong giai đoạn `start-period` trên phiên bản hỗ trợ | Phát hiện khởi động thành công sớm mà không phải kiểm tra quá dày khi ổn định |

Các mặc định phổ biến của Dockerfile healthcheck là `interval` 30 giây, `timeout` 30 giây, `retries` 3, `start-period` 0 giây; khi hỗ trợ `start-interval` mặc định thường 5 giây. Khi cần áp dụng chính xác cho hạ tầng, phải kiểm tra phiên bản Engine/Compose đang dùng thay vì giả định tất cả bản cài đặt giống nhau.

### 4.1 `start-period` không phải nút hoãn mọi phép kiểm tra

Một hiểu lầm thường gặp là đặt `start-period=60s` nghĩa là Docker **đợi 60 giây rồi mới chạy probe**. Không phải: probe vẫn có thể được thực hiện trong khoảng này. Các thất bại lúc ứng dụng đang warm-up được xử lý ưu đãi để không vội kết luận unhealthy.

Đặc biệt, nếu có **một lần probe thành công trong `start-period`**, container được coi đã bắt đầu khỏe; các thất bại về sau có thể được tính vào ngưỡng dù chưa hết khoảng start-period. Vì thế không nên thiết kế endpoint trả thành công quá sớm rồi lập tức rơi vào lỗi.

### 4.2 `interval` và `timeout` khác nhau

`interval` quyết định **tần suất thăm dò**; `timeout` quyết định **giới hạn thời gian một lần thăm dò**. Không nên đặt mỗi giây kiểm tra một lần đối với endpoint thực hiện truy vấn nặng trên database.

Ví dụ, một endpoint phục vụ trong 200 ms có thể dùng interval 20–30 giây và timeout vài giây, nhưng con số tối ưu phải dựa trên mục tiêu phát hiện lỗi, tải hệ thống và hành vi ứng dụng thực tế. Probe thất bại một lần không nhất thiết có nghĩa dịch vụ bị hỏng lâu dài; `retries` giúp tránh chuyển unhealthy quá nhạy.

### 4.3 Ước lượng thời gian phát hiện lỗi

Giả sử đã hết startup period, mỗi probe cách nhau khoảng 10 giây và `retries=3`. Khi ứng dụng hỏng ngay sau một lần thành công, Docker thường cần đợi tới các lần kiểm tra tiếp theo rồi ghi nhận ba thất bại liên tiếp trước khi chuyển unhealthy.

Không lấy phép nhân cứng `interval × retries` làm SLA chính xác: thời điểm lỗi xảy ra, thời gian chạy probe, timeout, lập lịch, trạng thái trước đó và phiên bản Engine đều có thể làm mốc thực tế khác nhau.

## 5. Exit code, output và chuyển trạng thái

### 5.1 Quy ước exit code

Docker giải thích exit code từ lệnh healthcheck theo quy ước:

| Exit code | Ý nghĩa |
| --- | --- |
| `0` | Probe thành công; container có thể chuyển sang hoặc duy trì `healthy` |
| `1` | Probe thất bại; Docker cập nhật số lần thất bại liên tiếp |
| `2` | Giá trị dành riêng, **không nên dùng** trong healthcheck tự viết |

Nên cho chương trình healthcheck trả rõ ràng **0 khi thành công, 1 khi thất bại**. Không dùng exit code của một lệnh phụ không liên quan một cách vô ý; ví dụ script có ba lệnh nhưng chỉ dòng `echo` cuối thành công có thể luôn trả 0 dù phép kiểm tra chính thất bại.

Output tiêu chuẩn và lỗi của lệnh có thể được Docker giữ một phần trong thông tin sức khỏe để chẩn đoán, nhưng **chỉ có bộ đệm giới hạn cho các kết quả gần đây**. Vì vậy không coi healthcheck logs là hệ thống application logging đầy đủ.

### 5.2 Các trạng thái cơ bản

```mermaid
flowchart TD
    NEW["Container vừa chạy + có healthcheck"] --> ST["starting"]
    ST -->|"Probe thành công"| HE["healthy"]
    ST -->|"Thất bại quá ngưỡng sau startup period"| UN["unhealthy"]
    HE -->|"Đủ số thất bại liên tiếp"| UN
    UN -->|"Probe thành công"| HE
    ST -->|"PID 1 thoát"| EX["Container kết thúc"]
    HE -->|"PID 1 thoát"| EX
    UN -->|"PID 1 thoát"| EX
```

Một lần probe thành công thường đưa trạng thái về `healthy` và đặt lại chuỗi thất bại. Các thất bại liên tiếp mới dần đưa đến `unhealthy` theo ngưỡng cấu hình. Việc PID 1 thoát là sự kiện vòng đời container, không chỉ là sự kiện healthcheck.

### 5.3 Không khỏe không đồng nghĩa bị restart

Docker restart policy (`no`, `on-failure`, `always`, `unless-stopped`) chủ yếu phản ứng với **việc container kết thúc** và các điều kiện quản lý vòng đời. `HEALTHCHECK` chỉ phân loại sức khỏe của một container đang chạy.

Do đó:

- `unhealthy` **không tự làm** Docker Engine standalone gửi `SIGTERM` hoặc tạo lại container.
- Một container có `restart: always` và probe thất bại vẫn có thể đứng ở trạng thái `running (unhealthy)` lâu dài nếu PID 1 không thoát.
- Muốn restart/replace khi unhealthy cần cơ chế điều phối hoặc giám sát riêng có chính sách rõ ràng.
- Khởi động lại không tự sửa cấu hình sai, secret hết hạn, memory leak hay lỗi nghiệp vụ; cần điều tra nguyên nhân.

## 6. Thiết kế lệnh kiểm tra có ý nghĩa

Một healthcheck tốt cần trả lời câu hỏi **“container này còn đáp ứng điều kiện tối thiểu để phục vụ vai trò của nó hay không?”** mà không gây tác dụng phụ đáng kể.

### 6.1 Các mức kiểm tra

| Mức kiểm tra | Ví dụ | Có thể phát hiện | Điều còn bỏ sót |
| --- | --- | --- | --- |
| Process check | `pgrep` hoặc kiểm tra PID của worker | Một tiến trình cụ thể còn tồn tại | Tiến trình bị treo, ứng dụng trả lỗi |
| TCP connect | Kết nối socket `127.0.0.1:8080` | Cổng đã mở và chấp nhận kết nối | HTTP endpoint sai, xử lý nghiệp vụ thất bại |
| HTTP endpoint | `GET /health` trả 200 | Ứng dụng HTTP thực sự xử lý được một yêu cầu tối giản | Một số tính năng nghiệp vụ khác có thể lỗi |
| Readiness tổng hợp | Kiểm tra app và những dependency **bắt buộc** | Dịch vụ có thể phục vụ vai trò hiện tại | Dễ báo unhealthy hàng loạt khi dependency chung gặp lỗi |
| Kiểm tra nghiệp vụ thật | Truy vấn DB, tạo rồi xóa record | Có thể phát hiện lỗi sâu hơn | Tốn tài nguyên, dễ gây tác dụng phụ, tăng tải và độ nhạy lỗi giả |

Không có một health endpoint đúng cho mọi hệ thống. Với web API, HTTP 200 của một endpoint được thiết kế rõ là lựa chọn phổ biến. Với worker đọc queue, HTTP có thể không có; thay vào đó có thể dùng một script kiểm tra trạng thái worker, heartbeat nội bộ hoặc kết nối cần thiết.

### 6.2 Liveness khác readiness

**Liveness** hỏi liệu tiến trình có còn hoạt động đủ để tiếp tục hay cần khởi động lại. **Readiness** hỏi liệu instance **có nên nhận thêm lưu lượng/công việc hay chưa**. Hai câu hỏi thường khác nhau, chẳng hạn:

- Một API đang warm-up cache có thể **còn sống** nhưng **chưa sẵn sàng** nhận request.
- Một worker có thể đang chạy đúng nhưng tạm ngừng lấy thêm message để bảo trì.
- Một dependency không bắt buộc gặp lỗi có thể không nên làm toàn bộ service bị loại khỏi lưu lượng.

Dockerfile `HEALTHCHECK` cơ bản cung cấp **một trạng thái health**, không phải bộ liveness/readiness/startup probe riêng biệt như một số orchestrator. Nếu kiến trúc cần quản lý traffic theo readiness riêng, hãy dùng công cụ điều phối, load balancer hoặc hệ thống giám sát có hỗ trợ và thiết kế endpoint phù hợp.

### 6.3 Đặc tính của một phép kiểm tra an toàn

Nên bảo đảm:

1. **Nhẹ và ngắn:** không chạy migration, backup, quét toàn bộ disk hay query lớn mỗi vài giây.
2. **Không tạo side effect:** ưu tiên phép đọc/idempotent; tránh ghi đơn hàng, gửi email hoặc làm thay đổi trạng thái nghiệp vụ.
3. **Timeout rõ ràng:** đặt timeout ở cả công cụ kiểm tra, khi phù hợp, và Docker `--timeout` để tránh treo.
4. **Không phụ thuộc mạng ngoài khi không cần:** gọi `127.0.0.1` của chính container để kiểm tra ứng dụng cục bộ; chỉ kiểm tra dependency ngoài nếu thực sự quyết định khả năng phục vụ.
5. **Không rò rỉ secrets:** không đưa mật khẩu/token trực tiếp vào câu lệnh hay output; các cấu hình image và inspect có thể lộ chuỗi lệnh.
6. **Không giả định có curl/sh:** chọn tool đã được đóng gói thực sự trong runtime image.
7. **Trả exit code có chủ đích:** công cụ hoặc script phải trả 0/1 chính xác, không vô tình nuốt lỗi.
8. **Không bị nhầm do giao diện mạng:** lệnh chạy trong container, nên `localhost` thuộc network namespace của container.
9. **Không làm tăng tải khi hỏng:** khi dependency lỗi hàng loạt, nhiều container có thể đồng thời kiểm tra; chọn tần suất và ngưỡng hợp lý.

### 6.4 Chọn endpoint HTTP

Một endpoint `/health` dùng cho lệnh trong Dockerfile nên có ngữ nghĩa được mô tả rõ. Chẳng hạn:

- **200** nếu tiến trình HTTP đang hoạt động và những thành phần cốt lõi còn khả dụng.
- **503** nếu ứng dụng xác nhận không thể phục vụ.
- Không yêu cầu đăng nhập bằng tài khoản quản trị hoặc tiết lộ chi tiết cấu hình/secrets trong response.
- Không truy vấn sâu mỗi lần nếu chi phí cao; có thể duy trì trạng thái nội bộ rồi cho endpoint đọc nhanh.
- Hạn chế truy cập vào endpoint theo nhu cầu; không tự động publish cổng chỉ để Docker gọi nó từ cùng container.

## 7. Một Dockerfile HTTP healthcheck có thể thực hành

Giả sử ứng dụng Python đơn giản chạy cổng 8080. Để tránh phụ thuộc `curl`, ta dùng **Python standard library** cho cả HTTP server và probe.

### 7.1 File `app.py`

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")
        else:
            self.send_error(404)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Đây là HTTP server tối giản cho thực hành, chưa phải ứng dụng production. `0.0.0.0` giúp ứng dụng lắng nghe trên các interface trong container, còn healthcheck có thể kết nối `127.0.0.1:8080`.

### 7.2 File `healthcheck.py`

```python
import sys
from urllib import error, request

try:
    with request.urlopen("http://127.0.0.1:8080/health", timeout=1.5) as response:
        sys.exit(0 if response.status == 200 else 1)
except (error.URLError, TimeoutError, OSError):
    sys.exit(1)
```

Script có trách nhiệm duy nhất: gọi endpoint cục bộ, yêu cầu status chính xác 200 và trả exit code 0/1. `urlopen` xử lý nhiều lỗi HTTP dưới dạng exception, do đó script bắt cả lỗi URL, timeout và I/O.

Ở ứng dụng thực tế, nên thêm thông điệp lỗi ngắn không nhạy cảm nếu cần chẩn đoán, nhưng không in token hay thông tin tài khoản vào output healthcheck.

### 7.3 Dockerfile hoàn chỉnh

```dockerfile
FROM python:3.13-slim-bookworm
WORKDIR /app

COPY app.py healthcheck.py ./
USER 65532:65532

EXPOSE 8080

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]

CMD ["python", "/app/app.py"]
```

- Image Python có sẵn interpreter cần thiết cho probe.
- `COPY` đặt hai file trong `/app`; user số `65532` có thể đọc các file mặc định thông thường. Ứng dụng không cần ghi file để vận hành mẫu này.
- `EXPOSE` **chỉ khai báo cổng dự kiến** trong metadata của image; nó không tự publish cổng ra host.
- `HEALTHCHECK` được lưu trong cấu hình image và chạy **sau khi container được khởi động**.
- `CMD` dùng exec form để tiến trình Python nhận tín hiệu runtime trực tiếp khi không có wrapper/init khác.

Để đáp ứng yêu cầu chuỗi cung ứng, quy trình thật cần chọn base image còn hỗ trợ, kiểm tra tag/digest, quét lỗ hổng, quản lý quyền và có kế hoạch cập nhật định kỳ. Ví dụ dùng tag dễ đọc phục vụ học tập, chưa cố định digest.

### 7.4 Build, chạy và quan sát

Trong thư mục có đúng ba file `Dockerfile`, `app.py` và `healthcheck.py`:

```bash
docker context show
docker build --pull -t health-http-012:demo .
docker run -d --name health-http-012 -p 127.0.0.1:8080:8080 health-http-012:demo
docker ps --filter name=health-http-012
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' health-http-012
```

Cổng host 8080 phải chưa được sử dụng; với Engine từ xa, published port thuộc host chạy daemon, không tự nằm trên laptop CLI. Có thể bỏ `-p ...` nếu chỉ muốn kiểm tra sức khỏe nội bộ Docker Engine và không cần gọi HTTP từ host.

`docker inspect` ban đầu có thể trả `running starting`, sau các lần probe thành công sẽ có `running healthy`. Vì probe lên lịch theo interval/start-period, kết quả tức thời không nhất thiết đã là healthy.

Đọc các lần probe gần đây:

```bash
docker inspect --format '{{json .State.Health}}' health-http-012
docker logs --tail 50 health-http-012
```

Trường `State.Health.Log` thường chứa thông tin như `Start`, `End`, `ExitCode` và `Output` cho một số lần healthcheck gần đây. `docker logs` là log ứng dụng và **không thay thế** nhật ký probe trong health metadata.

Dọn container:

```bash
docker rm -f health-http-012
```

Image `health-http-012:demo` vẫn có thể tồn tại; chỉ xóa image nếu chắc chắn không còn dùng. Không sử dụng `docker system prune` cho bài lab nhỏ.

## 8. Thực hành chuyển `starting` → `unhealthy` → `healthy`

Bài thực hành này tạo một container chỉ chạy `sleep`, còn sức khỏe phụ thuộc việc có file `/tmp/ready`. Mục đích là quan sát state machine, **không phải thiết kế healthcheck cho production**.

### Bước 1 — Dockerfile thử nghiệm

Trong **thư mục lab riêng** có file `Dockerfile`:

```dockerfile
FROM alpine:3.21
HEALTHCHECK --interval=5s --timeout=2s --start-period=5s --retries=2 \
  CMD test -f /tmp/ready || exit 1
CMD ["sleep", "300"]
```

`test` là shell builtin/công cụ có sẵn trong môi trường Alpine phù hợp. Healthcheck kiểm tra một file; nó không cần curl, network hoặc tiến trình HTTP.

### Bước 2 — Build và tạo container thử nghiệm

```bash
docker build -t health-lab-012:demo .
docker run -d --name health-lab-012 health-lab-012:demo
docker ps --filter name=health-lab-012
docker inspect --format '{{.State.Health.Status}}' health-lab-012
```

Nếu container có tên trùng, **không xóa đối tượng không thuộc lab**. Đổi tên lab đồng nhất trong toàn bộ lệnh.

Ban đầu có thể thấy `starting`. Khi sau giai đoạn khởi động không tìm được file `/tmp/ready` đủ lần liên tiếp, trạng thái thường chuyển sang `unhealthy`; container vẫn có thể `running` vì lệnh `sleep 300` chưa kết thúc.

### Bước 3 — Tạo điều kiện để healthcheck thành công

```bash
docker exec health-lab-012 touch /tmp/ready
docker inspect --format '{{json .State.Health}}' health-lab-012
```

File mới được tạo trong writable layer của container. Khi probe tiếp theo chạy, lệnh `test -f /tmp/ready` thành công; trạng thái có thể chuyển sang `healthy`. Nếu inspect ngay sau `docker exec` mà vẫn thấy `unhealthy`, nguyên nhân thường là chưa tới lượt probe tiếp theo.

### Bước 4 — Làm probe thất bại trở lại

```bash
docker exec health-lab-012 rm /tmp/ready
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' health-lab-012
```

Sau đủ lần kiểm tra thất bại liên tiếp, health status có thể quay lại `unhealthy`. Bạn sẽ thấy vòng đời và health status độc lập: `running unhealthy` là một trạng thái hợp lệ.

Nếu muốn theo dõi event chuyển trạng thái, mở terminal khác **trước khi** tạo/xóa file:

```bash
docker events --filter 'type=container' --filter 'container=health-lab-012'
```

Engine có thể phát sự kiện như `health_status: healthy` hoặc `health_status: unhealthy`. Kết thúc stream bằng `Ctrl+C`. Không phải toàn bộ các probe liên tiếp đều phát một event chuyển trạng thái: cần phân biệt **kết quả mỗi probe** với **sự kiện trạng thái thay đổi**.

### Bước 5 — Dọn thí nghiệm

```bash
docker rm -f health-lab-012
```

Việc xóa container không xóa mọi image đã pull/build. Nếu cần, có thể gỡ riêng image lab khi không còn container nào dùng:

```bash
docker image rm health-lab-012:demo
```

Không nên dùng `docker volume rm` hoặc prune trên Engine chung để dọn bài thử này; thí nghiệm không yêu cầu volume.

## 9. Quan sát và chẩn đoán sức khỏe container

### 9.1 Kiểm tra Docker CLI

```bash
docker ps -a
docker inspect --format '{{json .Config.Healthcheck}}' my-container
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' my-container
docker inspect --format '{{json .State.Health.Log}}' my-container
docker logs --tail 100 my-container
```

Thay `my-container` bằng tên hoặc ID thực tế. Những dòng trên giả định container **có healthcheck**. Với container không có healthcheck, truy cập `.State.Health.Status` có thể lỗi hoặc trả giá trị không có ý nghĩa; hãy xem `docker inspect` đầy đủ hoặc kiểm tra xem `State.Health` có tồn tại trước.

Giải thích:

- `Config.Healthcheck` cho biết cấu hình probe thực tế của container.
- `State.Status` phản ánh vòng đời (`running`, `exited`...).
- `State.Health.Status` phản ánh đánh giá sức khỏe theo probe.
- `State.Health.Log` chứa các lần kiểm tra gần đây, exit code và output đã giới hạn.
- `docker logs` cho thêm bằng chứng từ ứng dụng; một probe thất bại không bắt buộc khiến ứng dụng in stack trace ra container log.

### 9.2 Kiểm tra bằng `docker events`

```bash
docker events \
  --filter 'type=container' \
  --filter 'container=my-container'
```

Có thể quan sát các sự kiện chuyển `health_status`. Lệnh nhận luồng từ **Docker daemon mà CLI đang kết nối**; trên nhiều Engine cần thu thập ở đúng từng nguồn. Docker events và health log không phải kho lịch sử bền vững dài hạn; muốn lưu chứng cứ, cần pipeline logging/monitoring riêng.

### 9.3 Bảng xử lý lỗi thường gặp

| Hiện tượng | Khả năng chính | Kiểm tra và xử lý |
| --- | --- | --- |
| Container `running (unhealthy)` nhưng PID 1 không thoát | Probe lỗi, ứng dụng chưa sẵn sàng hoặc logic healthcheck sai | Xem `State.Health.Log` và app logs; không mặc định restart policy bị lỗi |
| `starting` kéo dài bất thường | Startup mất thời gian, probe không thành công hoặc timing không phù hợp | Kiểm tra `start-period`, `start-interval`, logs và trạng thái port |
| Healthcheck báo `curl: not found` | Runtime image không chứa curl | Đưa tool cần thiết vào image hợp lý hoặc dùng chương trình/script có sẵn |
| Probe HTTP trả 404 | Sai đường dẫn hoặc ứng dụng không cung cấp endpoint | Kiểm tra route, host/port và nội dung health endpoint |
| Probe gọi `localhost` nhưng kết nối sai dịch vụ | Nhầm namespace; cổng ứng dụng không lắng nghe như dự kiến | Kiểm tra app listen trên container port, `127.0.0.1` và socket |
| Probe thường xuyên timeout | Ứng dụng treo, CPU/RAM cạn, endpoint quá nặng | Xem metric, thời gian thực thi, giảm chi phí probe, điều chỉnh timing có cơ sở |
| Container healthy dù API lỗi nghiệp vụ | Endpoint quá nông hoặc luôn trả 200 | Thiết kế tín hiệu readiness và monitoring nghiệp vụ bổ sung |
| Container unhealthy vì DB phụ tạm lỗi | Healthcheck phụ thuộc quá nhiều thành phần ngoài | Phân biệt dependency bắt buộc và không bắt buộc, giảm cascading failure |
| Container unhealthy nhưng không restart | Docker Engine không tự restart chỉ vì unhealthy | Cấu hình giám sát/orchestrator nếu cần hành vi phục hồi |
| Healthcheck chạy được khi root nhưng lỗi ở image non-root | Quyền file/socket hoặc executable không phù hợp `USER` | Kiểm tra quyền chạy, mount, socket, UID/GID; tránh cấp root bừa bãi |
| `docker ps` không thấy health status | Image/container không có healthcheck hoặc chưa áp dụng | Xem `Config.Healthcheck`, Dockerfile cuối cùng, Compose/run overrides |
| Đã sửa Dockerfile HEALTHCHECK nhưng container cũ không đổi | Dockerfile build lại chưa đồng nghĩa container được tạo lại | Build image mới, redeploy/recreate container và kiểm tra metadata |
| `docker compose up` báo phụ thuộc chưa healthy | Dependency chưa đáp ứng healthcheck hoặc probe lỗi | Xem status/log của dependency, `docker compose config`, sửa startup/readiness |
| Tài nguyên tăng do healthcheck | Probe quá dày hoặc thực hiện tác vụ nặng | Giảm tần suất/chi phí, đặt timeout, giám sát tài nguyên |

### 9.4 Cách phân lớp nguyên nhân

Khi thấy `unhealthy`, xử lý từ ngoài vào trong:

1. **Đúng Engine và container?** Kiểm tra `docker context show` và container ID/name.
2. **Docker thực sự chạy healthcheck nào?** Xem `Config.Healthcheck`, không chỉ Dockerfile trên máy phát triển.
3. **Probe thất bại vì kỹ thuật hay ứng dụng?** Dùng `State.Health.Log`: tool không tồn tại, permission denied, connection refused, timeout hay HTTP 503.
4. **Ứng dụng có log tương ứng không?** Kiểm tra `docker logs`, metrics và trace.
5. **Timing có hợp lý không?** Xem startup period, retry, CPU/RAM, network và giai đoạn warm-up.
6. **Có cần thay cấu hình và tạo lại container?** Chỉnh Dockerfile/Compose rồi xây và triển khai lại có kiểm soát. Không dùng `docker restart` làm cách áp dụng mọi thay đổi cấu hình image.
7. **Đã bảo vệ dữ liệu chưa?** Không xóa volume hoặc chạy prune để “sửa healthcheck”.

## 10. Cấu hình HEALTHCHECK bằng Docker run và Docker Compose

### 10.1 Override tại `docker run`

Docker CLI cho phép một số tham số healthcheck khi tạo container, ví dụ:

```bash
docker run -d --name health-override-012 \
  --health-cmd='test -f /tmp/ready' \
  --health-interval=10s \
  --health-timeout=2s \
  --health-retries=3 \
  alpine:3.21 sleep 300
```

Ở đây healthcheck được chỉ định **khi tạo container**, không được ghi ngược vào image `alpine:3.21`. Ví dụ chỉ dùng để học; lệnh `sleep 300` không tự tạo file `/tmp/ready` nên probe sẽ thất bại cho tới khi file được tạo bằng thao tác phù hợp.

Các tùy chọn runtime có thể bổ sung `--health-start-period` và ở phiên bản hỗ trợ `--health-start-interval`. Dùng `docker run --help` của CLI đang cài và xem tương thích Engine trước khi yêu cầu tham số mới.

Muốn tắt healthcheck mặc định được kế thừa từ image cho một lần chạy:

```bash
docker run --no-healthcheck --rm alpine:3.21 true
```

Cú pháp này minh họa tùy chọn disable; Alpine mặc định có thể không khai báo healthcheck nên không khác biệt quan sát được. Nếu muốn chứng minh disable, phải sử dụng image đã có `HEALTHCHECK` và kiểm tra cấu hình container.

### 10.2 Compose healthcheck

Docker Compose có cấu hình tương ứng:

```yaml
services:
  api:
    image: health-http-012:demo
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "python", "/app/healthcheck.py"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s
```

- `test: ["CMD", ...]` là cú pháp **Compose** cho exec form. Khác với cú pháp `HEALTHCHECK CMD ["python", ...]` trong Dockerfile.
- `test: ["CMD-SHELL", "curl ... || exit 1"]` là lựa chọn khác nếu runtime image có shell/curl.
- `test: ["NONE"]` có thể tắt healthcheck kế thừa trong mô hình Compose.
- `restart: unless-stopped` không có nghĩa Docker sẽ restart container vì `unhealthy`.
- `start_interval` là thuộc tính Compose mới hơn trên phiên bản hỗ trợ; tránh đưa vào cấu hình nếu môi trường thực tế chưa hỗ trợ.

Trước khi chạy:

```bash
docker compose config
docker compose up -d
docker compose ps
```

Các lệnh này chỉ áp dụng khi đang ở một dự án Compose có mô hình và image hợp lệ; `up -d` có thể tạo/thay thế container thật nên chỉ chạy trên môi trường được phép. Khi thay healthcheck trong Compose file, cần áp dụng mô hình mới và thường phải **tạo lại container** để metadata healthcheck thực tế thay đổi. `docker compose restart` đơn thuần không tự cập nhật mọi thay đổi trong cấu hình service.

### 10.3 `depends_on: condition: service_healthy`

Compose có thể chờ dependency được xác nhận khỏe trước khi khởi động dịch vụ phụ thuộc, khi phiên bản Compose hỗ trợ cú pháp này.

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: example-only-do-not-use-in-production
      POSTGRES_DB: app
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d app"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: registry.example.com/team/api:1.0
    depends_on:
      db:
        condition: service_healthy
```

Ví dụ chỉ minh họa cú pháp, **không triển khai production nguyên trạng** vì mật khẩu là giá trị công khai mẫu và image API là placeholder. Với ứng dụng thật, secret cần được cấp qua cơ chế an toàn, image cần được xác minh và định nghĩa service đầy đủ.

**Những gì `service_healthy` không làm:**

- Không tạo hệ thống điều phối liên tục thay thế toàn bộ instance khi database chuyển `unhealthy` sau khi API đã chạy.
- Không tự bảo đảm database chấp nhận mọi truy vấn hoặc schema đúng cho API; `pg_isready` chỉ kiểm tra mức sẵn sàng PostgreSQL theo tiêu chí của công cụ.
- Không thay thế retry có giới hạn/backoff trong code khi dependency mất kết nối tạm thời sau khởi động.
- Không bảo đảm ứng dụng sẽ không gặp lỗi nghiệp vụ hoặc dữ liệu hỏng.

Compose hỗ trợ thêm các điều kiện như `service_started` và `service_completed_successfully` cho nhu cầu khác nhau; chọn đúng ngữ nghĩa, không dùng healthcheck để thay cho bài toán migration hay transaction.

## 11. Runtime image tối giản, nhiều stage và bảo mật

### 11.1 Distroless và scratch

Nhiều runtime image tối giản không có `/bin/sh`, `curl`, `wget`, `ps` hoặc Python. Một Dockerfile build đa giai đoạn có thể sử dụng một base đầy đủ ở **build stage** nhưng thiếu tool đó ở **runtime stage**.

Ví dụ sau sẽ **không hoạt động** trong runtime image không có shell/curl:

```dockerfile
FROM scratch
COPY --from=build /out/server /server
HEALTHCHECK CMD curl -f http://127.0.0.1:8080/health || exit 1
ENTRYPOINT ["/server"]
```

Đây chỉ là ví dụ lỗi cấu hình. Để dùng `scratch`/distroless đúng cách:

- Ứng dụng có thể cung cấp một **lệnh subcommand kiểm tra** bằng chính binary, ví dụ `/server healthcheck` trả exit code 0/1, không cần shell.
- Hoặc dùng binary kiểm tra tĩnh được xây và đưa vào runtime image có chủ đích, phù hợp CPU/OS, quyền và dependency.
- Cân nhắc sử dụng tín hiệu sức khỏe/giám sát từ lớp orchestrator thay vì ép image cực tối giản mang thêm công cụ.
- Đảm bảo CA/certificate và quyền filesystem nếu probe cần TLS hoặc file.

Ví dụ cú pháp cho binary hỗ trợ subcommand:

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD ["/server", "healthcheck"]
```

Lệnh này chỉ có ý nghĩa nếu `/server` thực sự nhận subcommand `healthcheck` và trả exit status đúng; không có tính năng Docker tự hiểu subcommand đó.

### 11.2 Healthcheck chịu quyền runtime

Nếu Dockerfile đặt `USER 10001:10001`, chương trình healthcheck thường chạy trong môi trường người dùng đó. Những lỗi như không đọc được certificate, không mở file hoặc không truy cập socket có thể làm probe thất bại dù ứng dụng chính vẫn hoạt động.

Tránh sửa lỗi bằng cách cấp quyền root rộng cho cả container. Hãy xác định tài nguyên cần kiểm tra, điều chỉnh quyền đọc/chạy tối thiểu hoặc thay phép kiểm tra.

### 11.3 Không đưa bí mật vào HEALTHCHECK

Không đặt username/password, API token hoặc connection string bí mật trực tiếp trong dòng `HEALTHCHECK` của Dockerfile. Nội dung chỉ thị có thể xuất hiện trong metadata image, lịch sử cấu hình hoặc Docker inspect; output của healthcheck cũng có thể được lưu trong `State.Health.Log`.

Một phép kiểm tra sức khỏe tốt thường không cần truy cập bằng quyền quản trị. Nếu cần kiểm tra dependency có xác thực, dùng cơ chế cấp secret phù hợp và bảo vệ log; tránh in giá trị bí mật khi probe thất bại.

### 11.4 Healthcheck là một phần tối ưu vận hành

Thêm một chương trình kiểm tra vào runtime image có thể làm tăng dung lượng và bề mặt tấn công; chạy probe quá dày có thể tạo thêm CPU, network I/O và log. Vì vậy cần cân bằng giữa **khả năng chẩn đoán/tính sẵn sàng** và **chi phí vận hành**.

Quản lý cache BuildKit và kích thước image vẫn quan trọng, nhưng không nên loại bỏ toàn bộ cơ chế quan sát chỉ để tối ưu vài megabyte. Một image gọn mà không thể phát hiện container hỏng có thể đắt hơn trong vận hành.

## 12. Những sai lầm thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Docker báo running nghĩa là API khỏe.” | `running` phản ánh vòng đời tiến trình chính; sức khỏe cần probe/metric phù hợp. |
| “Unhealthy sẽ tự restart nhờ `--restart=always`.” | Docker Engine độc lập không restart chỉ vì unhealthy. |
| “`start-period` là thời gian Docker không chạy kiểm tra.” | Probe vẫn có thể chạy; những thất bại lúc khởi động được xử lý ưu đãi. |
| “Một probe thất bại luôn làm container unhealthy.” | Còn phụ thuộc `retries` và giai đoạn startup; trước đó container có thể đang healthy. |
| “`HEALTHCHECK` đã chạy khi `docker build` thành công.” | Dockerfile lưu cấu hình; Engine thực hiện probe khi container chạy. |
| “`HEALTHCHECK CMD curl ...` chạy được trên mọi image.” | Phải có curl và shell phù hợp trong runtime image. |
| “Có health endpoint 200 thì mọi chức năng đều tốt.” | Phép kiểm tra chỉ đại diện cho điều kiện đã thiết kế, không chứng minh toàn bộ nghiệp vụ. |
| “`localhost` trong healthcheck là host máy tính.” | Thông thường `127.0.0.1` trong container là chính container đó. |
| “Sửa Dockerfile rồi restart container là đủ.” | Cần build image mới và tạo lại container để áp dụng metadata image mới. |
| “Compose `depends_on: service_healthy` thay thế mọi retry.” | Nó chủ yếu điều phối thứ tự ban đầu, không sửa lỗi dependency phát sinh về sau. |
| “Healthcheck phải kiểm tra database bằng truy vấn nặng liên tục.” | Probe cần nhẹ và có ý nghĩa; chỉ xét dependency thực sự bắt buộc. |
| “Có thể ghi password trực tiếp vào probe vì chỉ Docker đọc.” | Cấu hình/output có thể bị lộ qua image/inspect/log. |
| “Không cần log ứng dụng vì đã có healthcheck.” | Healthcheck chỉ đưa tín hiệu, còn log/traces/metrics giúp điều tra nguyên nhân. |

## 13. Quy trình triển khai healthcheck có kiểm soát

1. **Xác định vai trò workload:** web API, worker, database, scheduler, batch job hay service khác.
2. **Định nghĩa khỏe là gì:** quy tắc quan sát được, liên quan khả năng phục vụ và không quá phụ thuộc dịch vụ không cần thiết.
3. **Chọn lệnh probe phù hợp runtime:** tool có sẵn, quyền non-root, đúng network namespace, đúng đường dẫn/cổng.
4. **Đặt exit code rõ ràng:** 0/1; bảo vệ thời gian thực thi và tránh output bí mật.
5. **Đặt timing theo dữ liệu:** đo thời gian startup, mức trễ bình thường và tải; chọn interval/timeout/retries/start-period phù hợp.
6. **Gắn vào Dockerfile hoặc cấu hình container:** hiểu kế thừa và quyền override từ Compose/run.
7. **Build và chạy thử:** quan sát `starting`, `healthy`; cố tình gây lỗi an toàn để kiểm chứng `unhealthy` và phục hồi.
8. **Phân biệt policy:** chỉ định restart policy theo vòng đời; cần tự phục hồi khi unhealthy thì thiết kế cơ chế riêng.
9. **Bổ sung monitoring:** alert khi unhealthy kéo dài, dashboard metric, application logs và event stream.
10. **Kiểm soát bảo mật/chi phí:** tránh credentials trong image, hạn chế probe nặng và cập nhật base image theo chính sách.
11. **Triển khai lại có kế hoạch:** khi thay probe, build image hoặc áp dụng Compose/config mới và tạo lại container theo quy trình.
12. **Kiểm tra sau deploy:** health status phản ánh đúng tình trạng thực, không làm dịch vụ rơi vào restart loop hoặc tạo false positive hàng loạt.

## 14. Câu hỏi tự kiểm tra

1. **HEALTHCHECK có thay thế `CMD`/`ENTRYPOINT` không?** Không. Nó định nghĩa phép kiểm tra định kỳ ngoài tiến trình chính; ứng dụng vẫn chạy theo CMD/ENTRYPOINT.
2. **Container có thể `running (unhealthy)` không?** Có. PID 1 vẫn chạy nhưng probe thất bại đủ ngưỡng.
3. **Một lệnh `HEALTHCHECK` trong Dockerfile có chạy trong lúc build không?** Không; cấu hình được lưu vào image để Engine áp dụng lúc chạy container.
4. **Exit code nào được dùng cho probe thành công/thất bại?** 0 thành công, 1 thất bại; 2 dành riêng, không nên sử dụng.
5. **`--start-period` có ngăn probe chạy không?** Không. Nó cho phép xử lý ưu đãi thất bại khi ứng dụng đang khởi động.
6. **Nếu probe thành công sớm trong `start-period` rồi thất bại thì sao?** Docker có thể bắt đầu tính các lần thất bại tiếp theo theo ngưỡng bình thường.
7. **`--interval` khác `--timeout` thế nào?** Một tham số điều chỉnh tần suất, tham số kia giới hạn thời gian mỗi lần kiểm tra.
8. **Tại sao `curl -f` không chạy trên distroless?** Image có thể không có curl/shell; cần script/binary phù hợp với image runtime.
9. **`HEALTHCHECK NONE` có xóa healthcheck khỏi image nền trên registry không?** Không. Nó vô hiệu hóa cấu hình kế thừa ở image đầu ra.
10. **Docker Engine standalone có tự restart container vì `unhealthy` không?** Không. Cần xử lý riêng nếu muốn phục hồi tự động.
11. **`docker inspect` trường nào cho biết health status và kết quả gần đây?** `State.Health.Status` và `State.Health.Log` khi container có healthcheck.
12. **`docker logs` có luôn chứa các kết quả probe không?** Không. Xem `State.Health.Log` và event; application logs là nguồn khác.
13. **`depends_on: service_healthy` có tự khôi phục API khi DB mất kết nối sau startup không?** Không. Ứng dụng cần retry/timeout và/hoặc điều phối phù hợp.
14. **Tại sao không nên query toàn bộ bảng dữ liệu trong healthcheck mỗi 5 giây?** Vì tốn tài nguyên, tăng phụ thuộc và có thể làm hệ thống quá tải khi đang lỗi.
15. **Sửa `HEALTHCHECK` trong Dockerfile rồi chỉ `docker restart` container cũ có nhận được probe mới không?** Không. Phải build image mới và triển khai/tạo lại container theo cấu hình mới.

**Ghi nhớ:** `HEALTHCHECK` giúp Docker Engine **quan sát điều kiện sức khỏe** của container bằng lệnh chạy định kỳ; nó không chứng minh mọi nghiệp vụ hoạt động và không tự phục hồi ứng dụng khi unhealthy. Hãy thiết kế probe **nhẹ, chính xác, an toàn, có timeout**, hiểu rõ `starting/healthy/unhealthy` và phối hợp với logs, metrics, restart policy, Compose hoặc orchestrator phù hợp.

