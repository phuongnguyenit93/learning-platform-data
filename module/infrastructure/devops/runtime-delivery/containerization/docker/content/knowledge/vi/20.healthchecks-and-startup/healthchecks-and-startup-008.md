# Khởi động chậm, làm nóng ứng dụng và điều kiện nhận lưu lượng

Một container API vừa được khởi chạy, `docker ps` đã hiển thị trạng thái `Up`, cổng 8080 cũng đã được publish, nhưng người dùng đầu tiên liên tục nhận HTTP 503. Ứng dụng còn đang tải mô hình ML, thiết lập connection pool, khôi phục cache hoặc nạp cấu hình. Vài chục giây sau, cùng request lại thành công. Trong một hệ thống khác, container được đánh dấu `healthy` ngay khi process HTTP lắng nghe, dù cơ sở dữ liệu chưa kết nối xong; reverse proxy đã chuyển request tới quá sớm.

Vấn đề không chỉ là “container có chạy không?” mà còn là **“ứng dụng đã đạt đủ điều kiện để nhận lưu lượng thật chưa?”**. Docker cung cấp `HEALTHCHECK` để đánh giá sức khỏe từ bên trong container. Tuy nhiên, cơ chế đó phải được thiết kế đúng với các giai đoạn khởi động, và **trạng thái healthy không tự động trở thành cơ chế chặn/chuyển lưu lượng ở mọi môi trường**.

Bài học thuộc chương **Sức khỏe và khởi động** của module Docker. Nội dung gắn với Docker Engine, Dockerfile, BuildKit, Compose, giới hạn tài nguyên và triển khai nhiều service: xác định tín hiệu sẵn sàng, chịu đựng cold start, không báo khỏe giả, tránh restart sai cách và phối hợp với thành phần điều phối nhận lưu lượng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **process running**, **liveness**, **readiness** và giai đoạn **startup/warm-up**.
2. Giải thích các trạng thái `starting`, `healthy`, `unhealthy` và giới hạn của `docker ps`/`docker inspect` khi đánh giá ứng dụng.
3. Cấu hình `HEALTHCHECK` với `--interval`, `--timeout`, `--start-period`, `--retries`; biết khi nào cần `--start-interval` ở các phiên bản hỗ trợ.
4. Thiết kế endpoint `/live` và `/ready` với điều kiện trả HTTP phù hợp; biết vì sao chỉ kiểm tra TCP port chưa đủ.
5. Thực hành một dịch vụ HTTP khởi động nhanh nhưng **giả lập warm-up chậm**, quan sát `503`, trạng thái Docker health và thời điểm chuyển sang `healthy`.
6. Dùng Compose `depends_on: condition: service_healthy` để điều phối **thời điểm khởi động** service phụ thuộc mà không nhầm nó với điều phối traffic liên tục.
7. Giải thích tại sao publish port, restart policy và Docker health status là những cơ chế khác nhau.
8. Lập quy trình chẩn đoán khi ứng dụng khởi động chậm do migration, cache, DNS, dependency, CPU, memory hoặc image/runtime configuration.

## 1. Container “Up” không đồng nghĩa ứng dụng đã sẵn sàng

Xem ba trạng thái thực tế của cùng một ứng dụng:

| Quan sát | Nó chứng minh điều gì? | Điều chưa được chứng minh |
| --- | --- | --- |
| `docker ps` ghi `Up` | Tiến trình chính của container chưa kết thúc | API có trả kết quả đúng không? DB đã kết nối chưa? |
| TCP port 8080 chấp nhận kết nối | Có listener đang tiếp nhận TCP ở địa chỉ/cổng đó | Handler, cache, auth, schema hoặc dependency đã sẵn sàng chưa? |
| HTTP `GET /ready` trả 200 theo hợp đồng đã thiết kế | Ứng dụng tự đánh giá đã đáp ứng điều kiện nhận request | Không chứng minh mọi request nghiệp vụ đều luôn thành công |
| Docker health status `healthy` | Healthcheck được cấu hình đã **thành công gần đây** | Docker Engine tự chặn request hoặc cân bằng tải chưa? |
| Request thật thành công qua gateway | Một đường end-to-end đang hoạt động | Không bảo đảm mọi node/replica hoặc mọi chức năng đều tương đương |

Trong Docker, container có thể **đang chạy nhưng `unhealthy`**. Ngược lại, container chưa có healthcheck vẫn có thể xử lý request bình thường; khi không định nghĩa healthcheck, Docker không có bằng chứng nội bộ chuẩn để gắn nhãn healthy/unhealthy theo cơ chế này.

### Các giai đoạn khởi động điển hình

```mermaid
flowchart LR
    A["Container được tạo"] --> B["Process khởi chạy"]
    B --> C["Mở socket HTTP"]
    C --> D["Đọc config / kết nối DB"]
    D --> E["Khởi tạo cache / tải model"]
    E --> F["Ứng dụng sẵn sàng"]
    F --> G["Nhận traffic thực"]
```

Các bước không nhất thiết diễn ra đúng thứ tự ở mọi framework. Nhiều dịch vụ mở socket **trước** khi warm-up hoàn tất. Một số dịch vụ chỉ bind port sau khi khởi tạo xong. Hai cách đều có thể hợp lệ, miễn là hệ thống nhận lưu lượng hiểu **tín hiệu sẵn sàng thực sự**.

**Nguyên tắc:** không dùng số giây chờ cố định thay thế hoàn toàn cho điều kiện readiness. `sleep 30` có thể quá ngắn trên máy tải nặng và quá dài trên máy nhanh; cần một phép kiểm tra phản ánh trạng thái thật.

## 2. Liveness, readiness và startup giải quyết ba câu hỏi khác nhau

Ba khái niệm thường gặp trong các hệ thống điều phối, nhưng **Docker Engine có một cơ chế healthcheck chung**, không tách thành ba probe độc lập như một số nền tảng orchestration.

| Khái niệm | Câu hỏi | Ví dụ tín hiệu | Điều gì có thể xảy ra nếu thiết kế sai? |
| --- | --- | --- | --- |
| **Liveness** | Process còn có khả năng hoạt động hay đã mắc kẹt? | `/live` trả 200 khi event loop/request handler còn phản hồi | Restart vô ích khi dependency tạm thời lỗi |
| **Readiness** | Có nên gửi **request mới** tới instance này không? | `/ready` trả 200 sau khi ứng dụng sẵn sàng phục vụ | Nhận traffic quá sớm hoặc bị rút khỏi pool quá nhạy |
| **Startup** | Quá trình khởi động dài có còn trong phạm vi được chờ không? | Trạng thái khởi tạo, thời gian dự kiến, kết quả warm-up | Đánh dấu fail hoặc restart trước khi cold start kết thúc |

### Ví dụ: API còn sống nhưng chưa ready

Một HTTP server đang trả:

```text
GET /live  -> HTTP 200 (alive)
GET /ready -> HTTP 503 (warming up)
```

Đây là tình huống hoàn toàn hợp lý. `/live` thể hiện process vẫn hoạt động; `/ready` ngăn traffic nghiệp vụ vào khi ứng dụng chưa hoàn tất chuẩn bị.

Khi warm-up hoàn tất:

```text
GET /live  -> HTTP 200
GET /ready -> HTTP 200 (ready)
```

Nếu database bị mất kết nối vài giây sau đó, `/live` có thể vẫn trả 200, còn `/ready` có thể trả 503 **nếu** hợp đồng readiness của ứng dụng yêu cầu kết nối database đang hoạt động. Lựa chọn này phải dựa trên thực tế: có dịch vụ vẫn phục vụ nội dung cache khi DB lỗi, nên đánh dấu toàn bộ instance not-ready có thể không tối ưu.

### Docker healthcheck nên dùng endpoint nào?

Docker chỉ có một health status cho mỗi container. Bạn cần lựa chọn theo mục tiêu vận hành:

- Dùng `/ready` làm Docker healthcheck nếu muốn **Compose đợi ứng dụng sẵn sàng** trước khi khởi động service phụ thuộc.
- Dùng `/live` nếu bạn chỉ muốn phát hiện process không còn phản hồi và có **một cơ chế riêng** để quản lý readiness/traffic.
- Nếu sử dụng load balancer/orchestrator bên ngoài, cấu hình component đó kiểm tra `/ready` theo khả năng thật sự của nó. Không giả định Docker `HEALTHCHECK` được tự động diễn giải thành readiness gate.

Không có lựa chọn duy nhất phù hợp mọi hệ thống. Điều quan trọng là **định nghĩa tín hiệu, ai sử dụng tín hiệu, và hành động khi tín hiệu thay đổi**.

## 3. Docker HEALTHCHECK hoạt động thế nào?

Bạn có thể khai báo phép kiểm tra ngay trong Dockerfile:

```dockerfile
HEALTHCHECK --interval=10s --timeout=2s --start-period=30s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8080/ready || exit 1
```

Ví dụ yêu cầu image đã có `curl`. Healthcheck được Docker Engine thực thi **bên trong môi trường container**, theo cấu hình image/runtime; không phải một lệnh `curl` chạy từ máy host.

Một healthcheck được đánh giá chủ yếu bằng **exit code**:

- `0`: kiểm tra thành công.
- `1`: kiểm tra thất bại.
- `2`: giá trị được Docker dành riêng, không nên dùng làm kết quả healthcheck thường ngày.

Đối với HTTP endpoint, phép kiểm tra cần trả lỗi khi HTTP status không đạt tiêu chí. `curl -f` giúp coi các HTTP 4xx/5xx là thất bại, còn `-sS` giảm nhiễu nhưng vẫn hiển thị lỗi. Một lệnh chỉ in ra nội dung mà **luôn exit 0** dù server trả 503 sẽ tạo **false positive**.

### Ý nghĩa các tùy chọn

| Tùy chọn | Ý nghĩa | Hướng lựa chọn |
| --- | --- | --- |
| `--interval` | Chu kỳ chạy healthcheck | Đủ thường xuyên để phát hiện lỗi nhưng không gây tải quá lớn |
| `--timeout` | Thời gian tối đa cho mỗi lần chạy kiểm tra | Không ngắn hơn latency hợp lý của probe; không kéo dài quá mức |
| `--retries` | Số lần thất bại liên tiếp cần thiết trước khi chuyển `unhealthy` (sau khi đủ điều kiện tính) | Tránh phản ứng với nhiễu ngắn hạn |
| `--start-period` | Khoảng ân hạn sau khi container bắt đầu; các thất bại trong giai đoạn này thường không bị tính vào ngưỡng `unhealthy` | Phản ánh cold start chậm nhất trong điều kiện vận hành dự kiến |
| `--start-interval` | Khoảng giữa các lần kiểm tra trong start period ở Docker Engine hỗ trợ | Hữu ích để phát hiện ready sớm mà không phải chờ interval dài |
| `CMD` / `CMD-SHELL` | Cách chạy lệnh kiểm tra | Chọn theo công cụ thực có trong image và nhu cầu shell |

**Phiên bản:** `--start-interval` được hỗ trợ ở các bản Docker Engine mới (từ dòng 25.0); khi viết image cho nhiều môi trường, cần kiểm tra khả năng hỗ trợ của Engine và Dockerfile frontend thay vì coi tùy chọn này luôn sẵn có.

Ví dụ nâng cao khi môi trường hỗ trợ:

```dockerfile
HEALTHCHECK --interval=30s --start-interval=3s \
  --timeout=2s --start-period=60s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8080/ready || exit 1
```

Ở đây người vận hành muốn kiểm tra thường xuyên trong giai đoạn khởi động, rồi kiểm tra thưa hơn khi ổn định.

### Start period không phải “đợi xong mới kiểm tra”

**Healthcheck vẫn có thể được chạy trong `start-period`.** Các lần fail trong khoảng ân hạn thường không làm tăng bộ đếm thất bại để đánh dấu unhealthy. Nhưng nếu một lần healthcheck **thành công ngay trong start period**, container được đánh dấu `healthy` sớm và **các lần fail tiếp theo có thể được tính** thay vì tiếp tục được miễn hết cả thời gian ân hạn.

Điều này có hai hệ quả:

1. Không đặt `start-period=60s` rồi nghĩ rằng Docker sẽ **không kiểm tra** trước giây 60.
2. Không để `/ready` trả 200 nhất thời khi ứng dụng mới mở cổng rồi trở lại 503 trong lúc warm-up; thành công sớm có thể chấm dứt giai đoạn ân hạn thực tế.

### HEALTHCHECK không phải lệnh khởi động ứng dụng

`CMD`/`ENTRYPOINT` xác định tiến trình chính. `HEALTHCHECK` là lệnh Docker thực thi **định kỳ** để đánh giá tiến trình/container. Nếu Dockerfile chứa nhiều chỉ dẫn HEALTHCHECK, **chỉ chỉ dẫn HEALTHCHECK cuối cùng** là cấu hình hiệu lực trong image.

Có thể vô hiệu healthcheck kế thừa từ base image bằng:

```dockerfile
HEALTHCHECK NONE
```

Chỉ dùng khi có lý do rõ ràng và một cơ chế giám sát khác; xóa healthcheck để “hết đỏ” không sửa được lỗi ứng dụng.

## 4. Trạng thái starting, healthy, unhealthy và vòng đời container

Khi container có healthcheck và vừa được khởi động, trạng thái sức khỏe thường bắt đầu ở `starting`. Docker thực thi các lần kiểm tra theo cấu hình; một lần kiểm tra thành công có thể chuyển trạng thái sang `healthy`. Nếu liên tiếp thất bại đủ ngưỡng sau quy tắc start period, trạng thái chuyển `unhealthy`. Khi kiểm tra thành công trở lại, trạng thái có thể chuyển lại `healthy`.

```mermaid
flowchart TD
    A["Container running + health: starting"] -->|"Probe exit 0"| B["running + healthy"]
    A -->|"Đủ lỗi được tính"| C["running + unhealthy"]
    B -->|"Đủ lỗi liên tiếp"| C
    C -->|"Probe exit 0"| B
    A -->|"Process chính thoát"| E["Container exited"]
    B -->|"Process chính thoát"| E
    C -->|"Process chính thoát"| E
```

**Nhớ:** `running` và `healthy` là hai chiều trạng thái khác nhau. Docker CLI có thể hiển thị:

```text
Up 20 seconds (health: starting)
Up 45 seconds (healthy)
Up 2 minutes (unhealthy)
```

Các dòng trên là ví dụ minh họa, không phải kết quả cố định. Khi container không có healthcheck, `docker ps` thường chỉ mô tả trạng thái process, không có nhãn healthy/unhealthy.

### HEALTHCHECK có làm container restart tự động không?

**Không, Docker Engine standalone không tự restart container chỉ vì health status chuyển sang `unhealthy`.** Restart policy như `--restart=always`, `unless-stopped` hoặc `on-failure` chủ yếu xử lý tình huống **tiến trình chính thoát** theo quy tắc chính sách tương ứng; nó không tự biến mọi healthcheck failure thành restart event.

Vì thế:

- `unhealthy` không mặc nhiên là `exited`.
- Đừng đặt `restart: always` trong Compose rồi kỳ vọng lỗi healthcheck tự động reset tiến trình.
- Một orchestrator, supervisor hoặc công cụ bên ngoài **có thể** theo dõi health status và chủ động thay thế/restart; đó là chính sách của thành phần điều phối, không phải tác dụng tự thân của Dockerfile `HEALTHCHECK`.
- Restart liên tục có thể nguy hiểm nếu nguyên nhân chỉ là DB tạm thời quá tải; nó làm mất cache ấm, gây thundering herd và khiến hệ thống phục hồi chậm hơn.

## 5. Thiết kế readiness endpoint đáng tin cậy

Một endpoint readiness tốt trả lời nhanh và theo hợp đồng rõ ràng:

```text
HTTP 200 /ready    -> có thể nhận request theo tiêu chí đã định
HTTP 503 /ready    -> chưa nên nhận request mới
HTTP 200 /live     -> process còn đáp ứng cơ bản
```

Đây là một quy ước phổ biến, không phải Docker tự bắt buộc endpoint phải mang tên `/ready` hay `/live`. Có thể dùng đường dẫn khác hoặc TCP/exec probe khi công cụ phía nhận hỗ trợ.

### Những điều nên kiểm tra ở readiness

Với một API thực tế, các điều kiện có thể gồm:

- Cấu hình bắt buộc đã được nạp, validate và không thiếu giá trị quan trọng.
- HTTP router đã được khởi tạo.
- Database schema hoặc migration bắt buộc ở phiên bản ứng dụng đã tương thích.
- Connection pool/driver đã sẵn sàng để tiếp nhận truy vấn cần thiết.
- Mô hình ML, bộ từ điển, bảng index hoặc cache thiết yếu đã được nạp.
- Đã đăng ký endpoint với các thành phần khác theo quy trình triển khai, nếu là yêu cầu thật.

Không cần đưa **mọi dependency xa** vào readiness. Nếu một dịch vụ tùy chọn (analytics, email) tạm không hoạt động nhưng API vẫn phục vụ request chính, làm `/ready` trả 503 có thể gây mất khả dụng không cần thiết.

### Điều kiện không nên dùng đơn lẻ

| Probe quá đơn giản | Rủi ro |
| --- | --- |
| `pgrep java` | Process tồn tại nhưng deadlock, đang warm-up hoặc API không phản hồi |
| Kiểm tra file `/tmp/started` | File có thể được tạo trước khi hệ thống thật sự ready |
| TCP port open | Process listen nhưng handler trả 503 hoặc chưa nạp config |
| `GET /` luôn trả 200 | Chỉ chứng minh trang tĩnh, chưa xác nhận khả năng nhận request nghiệp vụ |
| `sleep 30; exit 0` | Báo healthy sau một khoảng đoán trước bất kể ứng dụng lỗi |
| Query DB rất nặng mỗi giây | Healthcheck trở thành nguồn tải và có thể khiến DB càng khó phục hồi |
| Gọi external API không có timeout | Probe bị treo, health chuyển sai hoặc chồng chất resource |

**Một probe phải rẻ, có timeout, không thay đổi dữ liệu nghiệp vụ và có khả năng chẩn đoán.** Với database, tránh dùng một transaction gây lock hoặc sửa state chỉ để trả lời câu hỏi “đã sẵn sàng chưa”.

## 6. Khởi động chậm: từ warm-up đến điều kiện nhận traffic

Khởi động chậm không phải một loại lỗi duy nhất. Hãy phân loại trước khi tăng thời gian chờ:

| Giai đoạn | Ví dụ nguyên nhân chậm | Tín hiệu nên quan sát |
| --- | --- | --- |
| Trước khi ứng dụng lắng nghe | Bootstrap framework, parse config, tải module | Process logs, open port, exit code |
| Sau khi đã mở HTTP port | Đang nạp cache/model, chờ connection pool | `/live` có thể 200, `/ready` vẫn 503 |
| DB/schema chưa tương thích | Migration chưa chạy, index chưa hoàn tất | Mã lỗi dependency, migration state, bounded retries |
| Scale từ 0 lên nhiều replicas | Pull image, giải nén, JIT, page cache lạnh | Startup latency, CPU, disk I/O, network |
| Host/VM thiếu tài nguyên | CPU throttling, memory pressure, disk full, DNS timeout | `docker stats`, host metrics, OOM/ENOSPC |
| Dịch vụ ngoài tạm mất | DNS, TLS, auth, network hoặc rate limit | Error class, retry budget và readiness response |

### Chờ theo điều kiện, không chờ mù

Thay vì:

```sh
sleep 30
start-api
```

hãy thiết kế ứng dụng/entrypoint thực hiện các bước khởi tạo thật, giới hạn thời gian thử lại và ghi log nguyên nhân nếu không thể sẵn sàng. Sau khi phục vụ được nghiệp vụ theo hợp đồng, mới đánh dấu readiness thành công.

**Không nhầm retry ở startup với retry vô hạn.** Nếu cấu hình sai hoặc thiếu secret, việc tiếp tục báo `starting`/`unhealthy` mãi mà không log nguyên nhân sẽ gây khó chẩn đoán. Hãy có deadline vận hành, cảnh báo và chính sách xử lý lỗi cấu hình.

### Warm-up không phải chỉ “đủ giây”

Các ứng dụng thực tế có thể warm-up bằng:

- Khởi tạo kết nối tới DB, message broker hoặc cache.
- Load các model/từ điển/index cần thiết.
- JIT compile hoặc nạp module.
- Đọc config/feature flags, kiểm tra schema version.
- Pre-fetch một lượng dữ liệu thường dùng để giảm latency cho request đầu.

Chỉ khi các bước **bắt buộc** hoàn tất mới đánh dấu ready. Một endpoint dựa hoàn toàn trên đồng hồ chỉ phù hợp để **mô phỏng** và dạy hành vi healthcheck, không phải thiết kế readiness production có tính xác thực.

## 7. Lab tự chứa: HTTP server sống ngay nhưng ready sau warm-up

Lab này cố tình mô phỏng một ứng dụng **mở port ngay lập tức** nhưng chỉ trả HTTP 200 ở `/ready` sau một khoảng warm-up cấu hình được. Bạn sẽ quan sát trạng thái `starting` → `healthy`; ở thí nghiệm thứ hai, có thể quan sát `unhealthy` nếu warm-up lâu hơn grace period.

Yêu cầu: Docker Engine hoặc Docker Desktop chạy Linux containers, quyền tải `python:3.12-alpine` nếu chưa có, Dockerfile và một file `app.py` trong một thư mục lab trống. Không cần đăng nhập registry hoặc chạy database.

**Phạm vi an toàn:** cổng host 18080 chỉ publish trên loopback `127.0.0.1` của daemon host, phù hợp môi trường lab hỗ trợ. Nếu Docker daemon từ xa, địa chỉ loopback đó thuộc host chạy daemon, không phải laptop CLI. Không dùng tên `warmup-lab` nếu một container khác đã sở hữu tên ấy.

### 7.1. Tạo `app.py`

```python
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STARTED = time.monotonic()
WARMUP_SECONDS = max(0.0, float(os.getenv("WARMUP_SECONDS", "15")))


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, message):
        body = (message + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/live":
            self.reply(200, "alive")
            return

        if path == "/ready":
            remaining = WARMUP_SECONDS - (time.monotonic() - STARTED)
            if remaining > 0:
                self.reply(503, f"warming up; seconds_remaining={remaining:.1f}")
            else:
                self.reply(200, "ready")
            return

        self.reply(404, "not found")


if __name__ == "__main__":
    print(f"Simulated warm-up: {WARMUP_SECONDS}s", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Giải thích chính xác phạm vi lab:**

- Server mở cổng 8000 và bắt đầu nhận HTTP request **trước khi thời gian mô phỏng kết thúc**.
- `/live` trả 200 khi handler xử lý được request.
- `/ready` trả 503 trong giai đoạn warm-up và 200 sau đó.
- Không có DB, mô hình ML hay cache thật; thời gian chỉ mô phỏng trạng thái readiness để kết quả lặp lại dễ quan sát.
- `0.0.0.0:8000` cho phép request từ Docker network/port mapping; gọi `127.0.0.1:8000` **bên trong container** vẫn hợp lệ cho healthcheck nội bộ.

### 7.2. Tạo Dockerfile với HEALTHCHECK

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY app.py /app/app.py

ENV PYTHONUNBUFFERED=1
ENV WARMUP_SECONDS=15

EXPOSE 8000

HEALTHCHECK --interval=3s --timeout=2s --start-period=20s --retries=2 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=1).read()"]

CMD ["python", "/app/app.py"]
```

Tại sao dùng `urllib.request`? Vì Python standard library đã có sẵn trong image; không cần cài `curl` hoặc `wget` để chạy healthcheck. Khi `/ready` trả HTTP 503, `urlopen` phát sinh lỗi và Python kết thúc với exit code khác 0; khi trả HTTP 200, kiểm tra kết thúc thành công.

Các khoảng thời gian được chọn để **dễ quan sát trong lab**, không phải công thức mặc định cho production. `--timeout=2s` lớn hơn timeout nội bộ 1 giây của request để tránh bị Docker cắt khi client đang chờ.

### 7.3. Build và chạy container

Tại thư mục chứa `Dockerfile` và `app.py`:

```bash
docker build -t health-warmup-lab:dev .

docker run -d \
  --name warmup-lab \
  -e WARMUP_SECONDS=15 \
  -p 127.0.0.1:18080:8000 \
  health-warmup-lab:dev
```

Dùng terminal khác ở **cùng host mà cổng được publish có thể truy cập**:

```bash
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready
```

Ngay sau khi container bắt đầu, bạn có thể thấy:

```text
/live  -> HTTP 200
/ready -> HTTP 503, warming up
```

Sau khi warm-up mô phỏng kết thúc, `/ready` chuyển sang HTTP 200. Nếu bạn chạy lệnh khi warm-up đã hoàn tất thì cả hai endpoint đều có thể trả 200; đây là khác biệt thời điểm quan sát, không phải lỗi lab.

**Quan sát quan trọng:** Docker đã publish port ngay khi container chạy. Nó **không đợi health status healthy rồi mới mở đường tới cổng 18080**. Endpoint `/ready` của ứng dụng tự trả 503, chứ không phải Docker firewall tự chặn lưu lượng trước khi healthy.

### 7.4. Quan sát health status và lịch sử kiểm tra

```bash
docker ps --filter name=warmup-lab

docker inspect warmup-lab \
  --format 'state={{.State.Status}} health={{.State.Health.Status}}'

docker inspect warmup-lab \
  --format '{{json .State.Health}}'

docker logs --tail 30 warmup-lab
```

Đầu ra health có thể gồm:

- `Status`: `starting`, `healthy` hoặc `unhealthy`.
- `FailingStreak`: số lần thất bại liên tiếp được ghi nhận theo quy tắc healthcheck.
- `Log`: một số kết quả kiểm tra gần nhất với thời gian bắt đầu/kết thúc, exit code và output; lịch sử này có giới hạn, **không phải hệ thống lưu trữ log đầy đủ**.

`docker logs` ghi lại log ứng dụng (ở đây gồm các HTTP request do `BaseHTTPRequestHandler` log ra stdout/stderr), còn `.State.Health.Log` ghi kết quả **thực thi lệnh healthcheck**. Hai nguồn thông tin bổ sung cho nhau, không đồng nhất.

### 7.5. Thử warm-up lâu hơn start period

Sau khi xác nhận `warmup-lab` chỉ là container lab, thay nó bằng một lần chạy có warm-up dài hơn:

```bash
docker rm -f warmup-lab

docker run -d \
  --name warmup-lab \
  -e WARMUP_SECONDS=50 \
  -p 127.0.0.1:18080:8000 \
  health-warmup-lab:dev
```

Quan sát nhiều lần:

```bash
docker inspect warmup-lab \
  --format 'state={{.State.Status}} health={{.State.Health.Status}}'

docker inspect warmup-lab \
  --format '{{json .State.Health.Log}}'
```

Vì warm-up 50 giây vượt `--start-period=20s`, các probe fail **sau giai đoạn ân hạn** có thể tích lũy đủ `--retries=2` và chuyển `unhealthy`. Khi endpoint `/ready` bắt đầu trả 200, một lần probe thành công kế tiếp có thể đưa trạng thái trở lại `healthy` **mà không cần restart container**.

Thời điểm chính xác phụ thuộc lịch probe và thời gian thực thi; không khẳng định health luôn đổi trạng thái đúng giây 20 hay giây 50.

### 7.6. Dọn lab

```bash
docker rm -f warmup-lab
docker image rm health-warmup-lab:dev
```

Chỉ chạy nếu đúng container/image của thí nghiệm và không còn được dự án khác dùng. Không dùng `docker system prune` để xóa toàn bộ dữ liệu Docker chỉ vì đã hoàn thành bài lab.

## 8. Từ startup đến Compose: đợi service healthy trước khi bắt đầu dependency

Docker Compose có thể điều phối thứ tự **khởi động ban đầu** của service dựa trên health status của service phụ thuộc.

Dùng lại `Dockerfile` và `app.py` trong lab, tạo `compose.yaml`:

```yaml
services:
  api:
    build: .
    environment:
      WARMUP_SECONDS: "15"
    ports:
      - "127.0.0.1:18080:8000"

  consumer:
    image: alpine:3.21
    depends_on:
      api:
        condition: service_healthy
    command:
      - sh
      - -c
      - |
        set -e
        wget -qO- http://api:8000/ready
        echo "consumer started after api became healthy"
```

Chạy:

```bash
docker compose config
docker compose up --build
```

Compose tạo `api` và đợi healthcheck của API báo `healthy` trước khi **khởi động service `consumer`**, trên phiên bản Compose hỗ trợ long-form `depends_on` với `service_healthy`.

Tại sao `consumer` gọi `http://api:8000/ready` thay vì `localhost:18080`?

- `api` là tên service trên Compose network chung.
- `8000` là **container port** mà API lắng nghe.
- `18080` chỉ là **host published port**.
- `localhost` bên trong `consumer` trỏ về chính `consumer`, không phải service API.

Khi consumer kết thúc, API có thể vẫn đang chạy, tùy cách bạn khởi động/điều phối. Dừng Compose bằng `Ctrl+C` rồi:

```bash
docker compose down
```

Lệnh `down` dọn resources của project theo chính sách Compose. Ví dụ này không định nghĩa named volume chứa dữ liệu nghiệp vụ.

### Điều kiện `service_healthy` không tương đương traffic gating liên tục

`depends_on: condition: service_healthy` giúp **trì hoãn việc khởi động service phụ thuộc** cho tới khi healthcheck thỏa điều kiện. Nó **không** bảo đảm:

- API sẽ luôn healthy trong toàn bộ vòng đời `consumer`.
- `consumer` tự dừng khi API chuyển unhealthy sau đó.
- Compose tự động ngừng route traffic từ host hoặc reverse proxy tới API unhealthy.
- Mọi request từ consumer thành công; mạng, database và application auth vẫn có thể lỗi.
- Một thao tác runtime `docker restart` hoặc health transition luôn tái chạy dependency logic như khi Compose khởi động ban đầu.

Một số tùy chọn Compose có hành vi restart phụ thuộc khi thao tác quản lý được thực hiện tường minh, nhưng không nên nhầm chúng với **phục hồi liên tục sau healthcheck failure**. Mỗi service vẫn cần timeout, retry có giới hạn và xử lý lỗi nghiệp vụ.

## 9. Traffic gating: thành phần nào thực sự quyết định nhận request?

Đây là điểm dễ nhầm nhất khi triển khai production.

Docker Engine thông thường có thể:

1. Chạy process container.
2. Publish cổng container ra host.
3. Thực thi healthcheck và ghi trạng thái `starting/healthy/unhealthy`.

Nhưng Docker Engine **không tự động chặn port đã publish chỉ vì container unhealthy**. Muốn chỉ gửi traffic tới những instance sẵn sàng, cần một **thành phần điều phối/gateway/load balancer** có khả năng thực sự dựa vào readiness.

```mermaid
flowchart LR
    U["Người dùng"] --> LB{"Gateway / Load balancer"}
    LB -->|"Chỉ khi đạt readiness policy"| A["API A: ready"]
    LB -. "Không gửi request mới" .-> B["API B: warming / not ready"]
    A --> DB["Dịch vụ phụ thuộc"]
    B --> DB
    A --> H1["/ready -> 200"]
    B --> H2["/ready -> 503"]
```

**Sơ đồ là mục tiêu kiến trúc**, không phải behavior mặc định của mọi proxy. Muốn đạt được, phải kiểm tra tính năng của gateway/orchestrator đang dùng, loại health probe, ngưỡng fail/recover, tần suất kiểm tra và cơ chế cập nhật upstream.

### Hai cách triển khai phổ biến

**Cách A: gateway kiểm tra endpoint của ứng dụng.** Gateway chủ động thăm dò `/ready` của từng instance; chỉ đưa instance ready vào tập upstream. Đây là cách cần hỗ trợ thực sự ở gateway/phiên bản/license hoặc bộ điều khiển đứng trước gateway.

**Cách B: orchestrator quản lý endpoints của service.** Hệ thống điều phối có readiness mechanism riêng để đưa/rút endpoint khỏi danh sách nhận traffic. Trong trường hợp đó, readiness probe của orchestrator có thể khác Dockerfile healthcheck. Đừng giả định một cấu hình Dockerfile sẽ tự biến thành probe của mọi nền tảng.

### Quy tắc an toàn khi mở traffic

Một rollout điển hình:

```text
pull image -> start container -> initialize -> readiness passes
           -> register/add instance to serving pool
           -> gradually shift traffic -> observe errors/latency
```

Khi một instance mất readiness:

```text
readiness fails -> stop sending new requests to that instance
                -> allow in-flight requests to drain when supported
                -> investigate/recover or replace via orchestrator
```

**Dừng nhận request mới** không giống **giết process ngay**. Nếu ứng dụng đang phục vụ request dài hoặc transaction đang chạy, cần có thời gian drain và shutdown signal handling đúng cách.

## 10. Readiness không nên phụ thuộc vào mọi thứ, liveness không nên chỉ là readiness đổi tên

Một anti-pattern:

```text
GET /health -> kiểm tra DB, Redis, mail server, analytics, queue,
               payment API, toàn bộ downstream trong một request
```

Nếu một service phụ không quan trọng bị gián đoạn, tất cả API replicas có thể đồng thời trả `unhealthy`. Load balancer rút toàn bộ instance và tạo **self-inflicted outage** ngay cả khi nhiều chức năng vẫn chạy được.

Hãy phân loại dependencies:

| Dependency | Có chặn readiness không? | Lý do cần cân nhắc |
| --- | --- | --- |
| Config bắt buộc chưa load | Thường **có** | Chưa thể xử lý request đúng |
| Database chính cho tất cả nghiệp vụ | Có thể **có**, nếu không thể phục vụ khi mất DB | Nhưng nếu mọi replica cùng lỗi, rút tất cả có thể không cải thiện availability |
| Cache tăng tốc, có thể fallback | Thường **không cần** nếu ứng dụng có đường fallback | Ready vẫn có thể phục vụ với latency cao hơn |
| Analytics/telemetry không bắt buộc | Thường **không** | Không nên gây outage vì công cụ quan sát |
| Migration/schema incompatibility | **Có** nếu request sẽ thất bại hoặc gây hỏng dữ liệu | Cần điều phối migration trước rollout |
| Model/từ điển cần để trả kết quả | **Có** tới khi tải xong | Mở cổng không đủ để nhận yêu cầu |

Một mô hình tốt có thể có:

- `/live`: phép kiểm tra nhẹ xem process vẫn đáp ứng được vòng xử lý cơ bản.
- `/ready`: đã hoàn tất khởi tạo bắt buộc và có năng lực phục vụ theo hợp đồng.
- `/health/details`: chẩn đoán nội bộ với dữ liệu hạn chế và xác thực phù hợp, **không** public toàn bộ trạng thái DB/credential.

Đừng sử dụng endpoint chi tiết chứa hostnames, version nội bộ, stack trace hay secrets làm public health endpoint.

## 11. Khởi động chậm do resource limits và cold start

Tăng `start-period` có thể tránh bị đánh dấu unhealthy quá sớm, nhưng **không giải quyết nguyên nhân khởi động chậm thực sự**.

Một số nguyên nhân và cách tiếp cận:

| Nguyên nhân | Triệu chứng | Cách xác minh/cải thiện |
| --- | --- | --- |
| CPU throttling do quota thấp | JIT/init kéo dài khi CPU bận | `docker stats`, cgroup CPU metrics; đặt resource request/limit phù hợp |
| Memory pressure/OOM | Process exit, bị kill hoặc lặp khởi động | `docker inspect .State.OOMKilled`, log, memory metrics |
| Disk I/O chậm hoặc gần đầy | Cache restore, migration, file scan rất lâu | `df`/`iostat`/storage metrics trên host được phép |
| Pull image lớn | Container chưa được tạo/chạy hoặc start chậm từ góc nhìn deploy | Thời gian pull/verify image, registry/cache, kích thước layers |
| DNS/CA/proxy lỗi | Timeout kết nối dependency khi startup | Resolve DNS, TLS certificate, proxy, network từ đúng container |
| Tải mô hình lớn | Memory/CPU tăng mạnh trước ready | Metrics và log model load, chia artifact, prewarm có kiểm soát |
| Quá nhiều replicas warm cùng lúc | DB/cache bị dồn tải, thundering herd | Rolling rollout, giới hạn concurrency, retry jitter/backoff |

### Start period phải phản ánh cold start có thể chấp nhận

Nếu startup thông thường mất 10 giây, nhưng ở máy yếu có thể mất 45 giây, `start-period=15s` dễ đánh dấu `unhealthy` tạm thời. Tuy nhiên việc đặt `start-period=15m` trên mọi trường hợp cũng có thể che giấu lỗi cấu hình nghiêm trọng.

Bạn cần:

1. Đo phân phối thời gian khởi động thực tế (cold/warm, phiên bản, node).
2. Phân biệt bước chờ hợp lệ với lỗi không thể phục hồi.
3. Đặt grace period và timeout phù hợp yêu cầu triển khai.
4. Theo dõi **thời gian tới ready**, không chỉ thời gian process chạy.
5. Cảnh báo nếu startup vượt ngân sách, không tự động coi thời gian chờ dài là thành công.

### Chiến lược warm-up an toàn

- Làm nóng tài nguyên **thật sự cần thiết** trước khi trả ready.
- Dùng concurrency limit khi tải dependencies, tránh tất cả replicas đánh DB cùng lúc.
- Có retry với exponential backoff/jitter cho lỗi tạm thời; đặt deadline rõ ràng.
- Ưu tiên image nhỏ, cache dependency có kiểm soát và artifact đóng gói chuẩn từ BuildKit.
- Không load toàn bộ dữ liệu vô hạn vào RAM chỉ để cải thiện request đầu.
- Giữ cache/migration theo chính sách, không tự xóa dữ liệu bền vững khi warm-up.

## 12. Healthcheck là workload; thiết kế để nó không tạo thêm lỗi

Healthcheck chạy định kỳ trong container và cũng sử dụng tài nguyên.

### Timeout ở cả hai lớp

Nếu Docker `--timeout=2s`, HTTP client trong probe nên có timeout phù hợp (ví dụ 1 giây) để tránh treo hoặc bị Docker cắt một cách khó giải thích. Không dùng:

```dockerfile
HEALTHCHECK CMD curl http://127.0.0.1:8080/ready
```

trên image thiếu `curl` hoặc probe không kiểm tra HTTP status đúng cách. Lệnh healthcheck mà công cụ không tồn tại sẽ luôn thất bại, dù ứng dụng chạy tốt.

### Probe không được gây tải nặng

Không nên:

- Chạy migration hoặc tạo schema mỗi lần healthcheck.
- Tạo bản ghi DB thực, xóa dữ liệu hoặc chạy batch nghiệp vụ.
- Quét toàn bộ đĩa, build lại index hay tải model trong mỗi probe.
- In secret ra stdout/stderr của healthcheck.
- Gửi một request đến dịch vụ bên ngoài không có giới hạn thời gian.
- Đặt interval quá nhỏ tới mức probe tự chiếm CPU/connection pool.

Healthcheck nên **read-only theo nghĩa nghiệp vụ**, rẻ, có hạn mức và trả response tối giản.

### Exec form và shell form

Với Dockerfile:

```dockerfile
# Shell form: cần shell và khả năng xử lý toán tử ||.
HEALTHCHECK CMD wget -q -O /dev/null http://127.0.0.1:8080/ready || exit 1
```

Với JSON exec form:

```dockerfile
# Exec form: chạy trực tiếp chương trình, không xử lý shell operators.
HEALTHCHECK CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1)"]
```

Chọn theo công cụ có trong image. Với distroless/scratch, không có shell/curl/Python sẵn; ứng dụng có thể cung cấp lệnh `app healthcheck` hoặc một binary kiểm tra nhỏ phù hợp. **Không cài nhiều công cụ vào production image chỉ để sửa một probe viết sai**; nên chọn giao diện health phù hợp với kiến trúc image.

## 13. Khi startup còn dependency: không dùng depends_on như chiếc đũa thần

Compose `depends_on` giúp điều phối **thứ tự và một số điều kiện khởi động**, nhưng nó không thay đổi yêu cầu tự phục hồi của ứng dụng.

Ví dụ các tình huống:

| Tình huống | Compose có thể giúp gì? | Ứng dụng vẫn phải làm gì? |
| --- | --- | --- |
| DB container chưa healthy lúc API bắt đầu | Đợi DB báo `healthy` bằng `condition: service_healthy` | Retry khi DB mất/restart sau đó |
| Migration cần chạy một lần | Chạy service/job migration và dùng `service_completed_successfully` khi phù hợp | Quản lý schema version, idempotency và tránh race |
| Cache đang warm-up | Đợi cache service healthy nếu thật sự cần | Định nghĩa readiness của chính API đúng lúc cache dùng được |
| API bắt đầu nhận traffic từ host | Compose không tự chặn cổng published cho tới ready | Gateway/entrypoint/readiness/traffic control riêng |
| DB bị unhealthy sau startup | Không tự suy ra consumer sẽ stop/restart | Resilience, pool reconnect, timeout và backoff |

### Ví dụ migration là một bước riêng

```yaml
services:
  migrate:
    image: example-app:release
    command: ["app", "migrate"]
    restart: "no"

  api:
    image: example-app:release
    depends_on:
      migrate:
        condition: service_completed_successfully
    command: ["app", "serve"]
```

Đây là mô hình khai báo **có tính minh họa**, yêu cầu image thật có lệnh `app migrate` và `app serve`. Nó chỉ minh họa việc migration phải hoàn tất trước khi API được khởi động; không nói rằng chạy migrations đồng thời trên nhiều replicas là an toàn.

Không đưa lệnh migration có thay đổi schema vào `HEALTHCHECK`. Một probe chạy lặp lại và không được thiết kế để biến đổi dữ liệu.

## 14. Chẩn đoán: container Up nhưng request vẫn 503 hoặc timeout

Quy trình nên đi từ **process → healthcheck → HTTP endpoint → đường mạng/gateway → dependency**.

```mermaid
flowchart TD
    A["Request lỗi khi container vừa start"] --> B["docker ps + docker inspect State"]
    B --> C{"Process còn running?"}
    C -->|"Không"| D["Logs, exit code, OOMKilled, restart policy"]
    C -->|"Có"| E{"Có healthcheck?"}
    E -->|"Không"| F["Thiết kế probe readiness/liveness rõ ràng"]
    E -->|"Có"| G["Inspect State.Health / Health.Log"]
    G --> H{"Health đang starting/unhealthy?"}
    H -->|"Có"| I["Kiểm tra lệnh probe, start-period, warm-up, dependency"]
    H -->|"Không"| J["Kiểm tra traffic path, host port, proxy/LB"]
    I --> K["Thử /live và /ready từ đúng nơi"]
    J --> K
    K --> L["Phân biệt DNS, TCP, HTTP 503, TLS/auth"]
    L --> M["Đo startup, log, resource và chỉnh đúng tầng"]
```

### Bộ lệnh điều tra

```bash
docker ps -a
docker inspect CONTAINER \
  --format 'running={{.State.Running}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'

docker inspect CONTAINER \
  --format '{{json .State.Health}}'

docker inspect CONTAINER \
  --format '{{json .Config.Healthcheck}}'

docker inspect CONTAINER \
  --format '{{json .HostConfig.RestartPolicy}}'

docker logs --tail 100 CONTAINER
docker stats --no-stream CONTAINER
```

Thay `CONTAINER` bằng tên thực. `.State.Health` có thể không tồn tại ở container **không có healthcheck**. Nếu query trả `<no value>` hoặc dữ liệu rỗng, hãy kiểm tra cấu hình thay vì kết luận container unhealthy.

### Phân biệt healthcheck sai và ứng dụng thật sự chưa ready

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `Up (health: starting)` kéo dài | Warm-up lâu, probe chưa thành công, start-period lớn hoặc command lỗi | Health log, startup duration, HTTP endpoint |
| `Up (unhealthy)` nhưng app trả HTTP bình thường | Probe thiếu binary, sai path/port, dùng HTTPS/HTTP sai, localhost sai | Chạy đúng probe trong container, kiểm tra exit code |
| `/live` 200, `/ready` 503 | Đang warm-up hoặc dependency bắt buộc chưa sẵn sàng | Log state, cache/migration/DB readiness |
| `healthy` nhưng user vẫn 503 | Gateway/app route lỗi, request nghiệp vụ khác endpoint probe, server overload | End-to-end test qua đúng upstream, metrics |
| Probe `curl` không tìm thấy | Minimal image không chứa `curl` | Dùng công cụ có sẵn hoặc lệnh healthcheck của ứng dụng |
| Probe timeout dù CPU idle | Deadlock, DNS/TLS, service đang đợi dependency, timeout quá ngắn | Trace latency và bước probe |
| `unhealthy` nhưng container không restart | Docker Engine không restart chỉ vì health fail | Xem exit code, restart policy và orchestrator policy |
| Container restart liên tục | Process chính exit, OOM, cấu hình sai, crash loop | `docker logs`, `State.ExitCode`/`OOMKilled`, limits |
| Compose consumer chạy quá sớm | Dùng short `depends_on` không đợi healthy hoặc API thiếu healthcheck đúng | Compose `condition: service_healthy` và health status API |
| Compose consumer chờ mãi | Dependency không bao giờ healthy | Probe logs, service startup, readiness hợp đồng |
| Sau deploy đầu tiên lỗi nhưng lần sau hết | Cold cache, warm-up chưa đủ, listener mở sớm | Readiness gate, startup timing, rollout policy |
| Cổng đã publish khi chưa healthy | Hành vi Docker port publishing bình thường | Đặt readiness ở app/gateway; không trông chờ Docker block |
| Health flapping khi DB chậm | Probe phụ thuộc truy vấn DB nhạy hoặc timeouts quá thấp | Thiết kế readiness có hysteresis/retries phù hợp |
| Scale-out khiến khởi động chậm hơn | Nhiều replicas đồng thời tải dữ liệu/DB | Resource metrics, jitter, rollout concurrency |

### Health log và application log khác nhau

`docker logs` ghi stdout/stderr của process, còn `docker inspect .State.Health.Log` ghi output/exit code các lần probe gần đây. Nếu probe thất bại trước khi app log đầy đủ, hai nguồn giúp khoanh vùng “app chết” hay “lệnh kiểm tra viết sai”.

Các bản ghi health log có giới hạn, **không phải nơi lưu vĩnh viễn dữ liệu giám sát**. Với production, nên kết hợp metrics như thời gian từ container start đến ready, số lần fail, tỉ lệ HTTP 503, latency và trạng thái service dependencies.

## 15. Bảo mật và khả năng vận hành của health endpoint

Health endpoint thường được gọi tự động, đôi khi với tần suất cao, nên cần thiết kế như một bề mặt API nghiêm túc:

- **Không trả secret** như password, bearer token, connection string hoặc thông tin tài khoản trong body.
- Tránh lộ **chi tiết hệ thống nội bộ** không cần thiết trên endpoint public; chỉ trả trạng thái tổng quát.
- Dùng `127.0.0.1` trong probe nội bộ khi listener hỗ trợ để tránh phát request qua các proxy không cần thiết.
- Khi gateway cần health endpoint qua mạng, bảo đảm đường đi và access control phù hợp; không mặc định endpoint health nội bộ luôn được truy cập từ bên ngoài.
- Kiểm tra TLS, DNS, host header và port phù hợp; một probe gọi HTTP loopback có thể khác với client thật dùng HTTPS qua gateway.
- Đặt timeout và tần suất hợp lý để health endpoint không thành điểm gây DoS đối với chính dịch vụ.
- **Không đặt lệnh thay đổi dữ liệu hoặc migration trong probe** vì Docker chạy lại nó nhiều lần.
- Ghi log vừa đủ để chẩn đoán; tránh in thông tin nhạy cảm vào Docker health logs hoặc application logs.
- Định nghĩa cảnh báo dựa trên **thời gian unhealthy** và tác động đến traffic, không cảnh báo ồn mỗi khi cold start ngắn được dự kiến xảy ra.

Với hệ thống yêu cầu kiểm chứng chuỗi cung ứng, việc base image có sẵn healthcheck **không chứng minh** readiness của ứng dụng đóng gói phía trên. Dockerfile có thể cần thay hoặc vô hiệu healthcheck kế thừa để bảo đảm kiểm tra đúng service và không cài thêm các dependency không cần thiết.

## 16. Các hiểu nhầm phổ biến

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “`docker ps` ghi `Up` thì ứng dụng ready.” | **Sai** | Process còn chạy không bảo đảm đã warm-up |
| “Port TCP mở là service đã nhận traffic được.” | **Sai** | Handler/dependency có thể chưa sẵn sàng |
| “`start-period` làm Docker chờ hết grace period mới chạy probe.” | **Sai** | Probe vẫn có thể chạy; fail trong grace được xử lý đặc biệt |
| “Trong start period, healthcheck pass rồi fail vẫn được miễn toàn bộ thời gian.” | **Sai** | Thành công sớm có thể khiến các fail tiếp theo được tính |
| “Docker Engine tự restart container khi `unhealthy`.” | **Sai** | Restart policy chủ yếu áp dụng khi process exit |
| “Compose `depends_on` short form bảo đảm readiness.” | **Sai** | Chỉ điều phối khởi động theo điều kiện mặc định, không đợi healthy như long-form |
| “Compose `service_healthy` tự ngăn traffic tới service sau startup.” | **Sai** | Điều kiện khởi động, không phải continuous LB gating |
| “Healthcheck HTTP 503 có thể coi thành công nếu process curl vẫn chạy.” | **Sai** | Phải kiểm tra exit code/status đúng |
| “Dùng `/ready` làm liveness luôn tốt hơn.” | **Sai** | Dependency outage có thể kích hoạt restart cascade |
| “`HEALTHCHECK` phải cài `curl` trong image.” | **Sai** | Có thể dùng binary/lệnh khác, kể cả ứng dụng tự kiểm tra |
| “Docker health luôn phản ánh kết quả mọi request thực.” | **Sai** | Probe chỉ kiểm tra những điều được thiết kế |
| “Đặt `start-period` thật lớn sửa được database lỗi.” | **Sai** | Chỉ thay cách tính health, không sửa lỗi |
| “Warm-up thời gian cố định chính là readiness production.” | **Sai** | Thời gian không chứng minh dependencies đã ready |
| “Một container healthy thì gateway chắc chắn tự thêm vào upstream.” | **Sai** | Gateway/orchestrator phải được cấu hình dùng tín hiệu đó |
| “HEALTHCHECK có thể tự chạy migration nhiều lần cho an toàn.” | **Sai** | Probe phải nhẹ và không thay đổi dữ liệu |
| “Restart liên tục khi DB lỗi sẽ luôn phục hồi nhanh hơn.” | **Sai** | Có thể tạo thêm tải và phá warm cache |

## 17. Câu hỏi và bài tập tự kiểm tra

**Bài 1 – Running và ready.** Một API `docker ps` báo `Up` và cổng 8080 trả HTTP 503 trong 40 giây đầu. Bạn sẽ kiểm tra những thông tin nào để phân biệt lỗi với warm-up hợp lệ?

**Bài 2 – Start period.** Dockerfile khai báo `HEALTHCHECK --interval=5s --start-period=30s --retries=2 ...`. Nếu probe đầu tiên fail rồi lần kế tiếp pass ở giây 10, sau đó fail nhiều lần trước giây 30, có thể giả định tất cả fail sau đều được bỏ qua không? Vì sao?

**Bài 3 – Liveness vs readiness.** API còn phục vụ trang cache nhưng DB đang down. Nếu `/live` và `/ready` cùng trả 503 chỉ vì DB lỗi, hậu quả nào có thể xảy ra nếu hệ thống bên ngoài restart container theo health?

**Bài 4 – Container unhealthy nhưng vẫn nhận request.** Docker host đã publish `-p 8080:8000`. Container chuyển `unhealthy`, nhưng browser vẫn gọi được cổng host. Đây có phải Docker lỗi không? Muốn ngừng gửi request mới nên cấu hình nơi nào?

**Bài 5 – Compose.** Web phụ thuộc API đã warm-up xong. Viết `depends_on` long form để Compose đợi API `healthy` khi khởi động. Nếu API mất DB sau 5 phút, web có tự dừng không?

**Bài 6 – Healthcheck sai.** Image distroless không có shell hoặc curl nhưng Dockerfile kế thừa `HEALTHCHECK CMD curl ...`. App vẫn phục vụ request. Bạn sẽ sửa như thế nào mà không biến image thành một môi trường debug nặng nề?

**Bài 7 – Warm-up duration.** Trên laptop API warm-up 8 giây, trên CI node tải nặng mất 35 giây. Bạn chọn start-period và cách đo đạc ra sao để tránh false unhealthy mà không che lỗi vĩnh viễn?

**Bài 8 – Traffic path.** Healthcheck `GET http://127.0.0.1:8000/ready` trả 200, nhưng request qua reverse proxy bị TLS error. Điều đó nói gì về phạm vi của probe?

**Bài 9 – Migration.** Database migration cần làm trước khi API bắt đầu nhận traffic. Có nên đưa migration vào lệnh chạy healthcheck mỗi 10 giây? Nêu phương án Compose và các điều kiện an toàn.

**Bài 10 – Security.** Một endpoint `/health/details` trả hostname DB, username, token debug và stack trace khi lỗi. Rủi ro gì và cách thiết kế một probe công khai/riêng tư tốt hơn?

### Đáp án định hướng

1. Kiểm tra `.State.Health`/`Health.Log`, app logs, readiness endpoint, thời gian startup, dependencies, CPU/memory và có lỗi cấu hình lặp lại hay không.
2. Không. Một lần pass có thể đưa container sang healthy và các fail tiếp theo được tính, kể cả trước khi hết thời gian ân hạn.
3. Restart loop/cascade có thể tăng áp lực lên DB và làm mất phần API vốn vẫn phục vụ được; liveness nên tránh phụ thuộc vào mọi downstream tạm thời.
4. Không. Docker health không tự chặn published port. Gateway/LB/orchestrator hoặc ứng dụng phải dùng readiness để quản lý traffic.
5. `depends_on: {api: {condition: service_healthy}}` theo cấu trúc Compose; không, đây chủ yếu là điều kiện khởi động ban đầu.
6. Dùng lệnh healthcheck có sẵn trong image như `app healthcheck` hoặc một binary tối giản phù hợp, hoặc thay/disable healthcheck nếu đã có cơ chế khác; không giữ probe chắc chắn lỗi.
7. Đo phân phối startup time theo môi trường, đặt grace period dựa trên ngân sách thực tế và alert khi vượt deadline; probe dựa trên tín hiệu readiness thật, không chỉ sleep.
8. Probe loopback kiểm tra nội bộ, không kiểm tra TLS/certificate/proxy ở đường end-to-end; cần kiểm thử gateway và client path riêng.
9. Không. Tạo migration job riêng, điều phối `service_completed_successfully` khi phù hợp, bảo đảm idempotency, migration locking và schema compatibility.
10. Có thể lộ secrets/topology và hỗ trợ tấn công. `/live`/`/ready` trả trạng thái tối thiểu, chi tiết debug để endpoint nội bộ có xác thực/giới hạn quyền.

## Tài liệu tham khảo

- [Docker Docs – Dockerfile HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): cú pháp, options và exit code của healthcheck.
- [Docker Docs – Docker run health checks](https://docs.docker.com/reference/cli/docker/container/run/#healthchecks): health status và tùy chọn runtime.
- [Docker Docs – Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, `service_healthy` và `service_completed_successfully`.
- [Docker Docs – Compose services](https://docs.docker.com/reference/compose-file/services/): thuộc tính `healthcheck`, `depends_on`, giới hạn/phiên bản của một số tùy chọn.
- [Docker Docs – Container restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/): restart khi tiến trình kết thúc và hành vi chính sách restart.

## Kết luận

**Khởi động thành công không đồng nghĩa sẵn sàng nhận lưu lượng.** Một container có thể chạy, mở cổng, thậm chí trả lời HTTP, nhưng ứng dụng vẫn đang warm-up hoặc chờ dữ liệu thiết yếu. Hãy tách liveness khỏi readiness, dùng healthcheck phản ánh điều kiện thật, cấu hình `start-period`/`interval`/`timeout`/`retries` phù hợp và quan sát kết quả bằng `docker inspect .State.Health`.

Docker `HEALTHCHECK` cho biết trạng thái được kiểm tra; Compose `service_healthy` hỗ trợ **đợi lúc khởi động**; còn **quyết định nhận request mới** cần thuộc về ứng dụng hoặc thành phần gateway/orchestrator được cấu hình rõ ràng. Đừng coi healthcheck là cơ chế restart, firewall hoặc bảo đảm nghiệp vụ toàn diện.

Khi kết hợp warm-up có kiểm soát, kiểm thử theo tín hiệu readiness, điều phối service dependencies, giới hạn tài nguyên hợp lý và chính sách rollout/drain/rollback, hệ thống Docker có thể giảm lỗi cold start, tránh nhận traffic quá sớm và phục hồi ổn định hơn trước các thay đổi môi trường.
