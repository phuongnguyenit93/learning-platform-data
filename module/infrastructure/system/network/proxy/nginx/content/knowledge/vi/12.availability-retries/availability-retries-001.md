# Phát hiện lỗi thụ động bằng max_fails và fail_timeout

## 1. Vì sao reverse proxy phải nhận biết backend đang gặp lỗi?

Trong chương **Khả dụng và thử lại** của module **NETWORK_PROXY_NGINX**, Nginx đóng vai trò web server và reverse proxy đứng trước nhiều backend. Ngoài cấu hình virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS, người vận hành còn phải tính đến cache, WebSocket, gRPC, chính sách truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi.

Giả sử ba API instance cùng phục vụ ứng dụng:

```text
Client
   |
   v
Nginx reverse proxy
   |---- api-1: 10.0.0.11:8080 (khỏe)
   |---- api-2: 10.0.0.12:8080 (không kết nối được)
   '---- api-3: 10.0.0.13:8080 (khỏe)
```

Nếu Nginx tiếp tục phân phối request cho `api-2` như các instance còn lại, một phần request sẽ gặp kết nối bị từ chối hoặc timeout. Nginx có thể **quan sát những lần giao tiếp thất bại với upstream** và tạm thời ngừng chọn server có lỗi quá ngưỡng. Cơ chế này được gọi là **phát hiện lỗi thụ động** (*passive health checking*).

Hai tham số trọng tâm ở directive `server` bên trong `upstream`:

- `max_fails`: số lần giao tiếp không thành công được cho phép trong một cửa sổ thời gian trước khi backend bị coi là không khả dụng.
- `fail_timeout`: vừa xác định **độ dài cửa sổ đếm lần thất bại**, vừa xác định **thời gian backend bị xem là không khả dụng** sau khi đạt ngưỡng.

Sau bài học, bạn có thể:

1. Viết cấu hình `upstream` với `max_fails` và `fail_timeout` đúng context.
2. Phân biệt **lỗi upstream được tính** với lỗi nghiệp vụ HTTP thông thường.
3. Giải thích sự liên hệ giữa `proxy_next_upstream` (retry) và thống kê lỗi thụ động.
4. Hiểu giới hạn của nhóm chỉ có **một backend**, của nhiều worker Nginx và nhiều instance Nginx.
5. Thực hành cho một backend dừng hoạt động, quan sát request được retry và backend được đưa vào lựa chọn trở lại.
6. Chẩn đoán bằng `$upstream_addr`, `$upstream_status`, error log và request thử, thay vì coi mọi 502/503 là một trạng thái health giống nhau.

> **Phạm vi:** Ví dụ trong bài là HTTP reverse proxy dùng `ngx_http_upstream_module` cùng `proxy_pass`. Các module TCP/UDP (`stream`), gRPC, FastCGI, Ingress Controller và Nginx Plus có những directive hoặc cơ chế kiểm tra sức khỏe khác. Không chuyển nguyên cấu hình HTTP này sang các giao thức khác mà không kiểm tra module tương ứng.

## 2. Passive health check khác active health check

### 2.1. Phát hiện lỗi thụ động

Nginx **không cần liên tục gửi request kiểm tra riêng**. Nó dựa vào các request thật của client để ghi nhận:

1. Backend có nhận được kết nối không?
2. Backend có trả response hợp lệ và kịp thời không?
3. Một loại lỗi HTTP được cấu hình có được coi là giao tiếp không thành công không?

Khi một server đủ số lần thất bại theo ngưỡng, Nginx tạm loại server đó khỏi nhóm ứng viên lựa chọn. Sau khoảng `fail_timeout`, server có thể được chọn lại; request thực tế tiếp theo sẽ giúp Nginx quan sát nó có phục hồi hay chưa.

```mermaid
flowchart TD
    A["Backend đang được lựa chọn"] --> B["Client request được phân tới backend"]
    B --> C{"Lần thử upstream?"}
    C -->|Thành công / không phải lỗi tính điểm| A
    C -->|Lỗi được tính| D["Ghi nhận thất bại trong cửa sổ fail_timeout"]
    D --> E{"Đạt max_fails?"}
    E -->|Chưa| A
    E -->|Đã đạt| F["Tạm coi backend không khả dụng"]
    F --> G["Hết thời gian fail_timeout"]
    G --> A
```

Sơ đồ chỉ khái quát vòng đời một peer; việc request client có được **thử ở peer khác** hay không là quyết định riêng, chịu ảnh hưởng bởi `proxy_next_upstream`, số peer khả dụng, phương thức HTTP và thời điểm lỗi.

### 2.2. Kiểm tra chủ động

*Active health check* định kỳ gửi probe tới endpoint như `/healthz`, đánh giá response rồi đưa backend vào/ra vòng chọn. Tính năng health check chủ động tích hợp của NGINX Plus có đặc điểm và phạm vi hỗ trợ khác với cơ chế thụ động phổ biến ở Nginx Open Source; nhiều hệ thống cũng kiểm tra chủ động từ Kubernetes, load balancer hoặc công cụ giám sát bên ngoài.

| Tiêu chí | Passive health checking | Active health checking |
| --- | --- | --- |
| Nguồn quan sát | Request thật đến upstream | Probe riêng theo lịch |
| Khi backend ít nhận traffic | Có thể phát hiện lỗi chậm | Có thể vẫn kiểm tra định kỳ |
| Điều kiện kết luận | Lỗi kết nối, timeout, response thuộc loại được tính | Hợp đồng endpoint và điều kiện probe |
| Chi phí | Không cần probe riêng nhưng có thể làm một số request thật thất bại | Tốn request probe, dễ kiểm tra readiness hơn |
| Khi hết thời gian loại bỏ | Có thể thử backend lại khi có request | Có thể đợi probe đạt tùy cơ chế |
| Điều không chứng minh | Backend đã sẵn sàng nghiệp vụ | Một probe đơn giản cũng không bảo đảm mọi API đều khỏe |

**Không đồng nhất “backend mở TCP port” với “dịch vụ sẵn sàng xử lý nghiệp vụ”.** Một server vẫn có thể trả 200 cho `/healthz` nhưng trả lỗi trên API quan trọng; ngược lại, nhiều 404 từ client gửi sai URL không có nghĩa backend bị hỏng.

## 3. Cú pháp max_fails và fail_timeout trong upstream

Ví dụ tối giản:

```nginx
http {
    upstream api_pool {
        server 10.0.0.11:8080 max_fails=3 fail_timeout=15s;
        server 10.0.0.12:8080 max_fails=3 fail_timeout=15s;
        server 10.0.0.13:8080 max_fails=3 fail_timeout=15s;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
```

Trong `upstream`, `server` là **directive đơn giản** dùng để khai báo một peer; `max_fails` và `fail_timeout` là tham số của directive đó. Cấu hình đặt sai context như:

```nginx
# SAI: không dùng max_fails/fail_timeout kiểu upstream server tại HTTP location.
location /api/ {
    max_fails 3;
    fail_timeout 15s;
    proxy_pass http://api_pool;
}
```

sẽ không hợp lệ. Phải đặt trong dòng `server` của khối `upstream`.

### 3.1. max_fails: ngưỡng thất bại giao tiếp

`max_fails=3` nghĩa là Nginx theo dõi các lần giao tiếp không thành công với **peer cụ thể**; khi đạt ngưỡng trong khoảng `fail_timeout`, peer được xem là không khả dụng trong thời gian tương ứng.

Ví dụ:

```nginx
server 10.0.0.12:8080 max_fails=3 fail_timeout=15s;
```

Tư duy đúng:

- Đếm **lần thử giao tiếp upstream không thành công**, không đơn giản đếm mọi response 4xx/5xx mà client nhìn thấy.
- Áp dụng **theo peer**; `api-2` bị loại không có nghĩa `api-1` hoặc `api-3` tự động bị loại.
- Không giả định đây luôn là “ba request liên tiếp” theo đúng nghĩa người dùng nhìn thấy. Cơ chế quan sát dựa trên các lần thất bại trong cửa sổ cấu hình, với hành vi xử lý trạng thái thực tế do module upstream quản lý.

Giá trị mặc định của `max_fails` đối với HTTP upstream server thông thường là **1**. Đặt `max_fails=0` để **tắt việc đếm thất bại theo cơ chế này** cho peer. Đây không phải lựa chọn nên áp dụng rộng rãi nếu muốn cách ly peer hỏng.

### 3.2. fail_timeout có hai vai trò khác nhau

Với:

```nginx
server 10.0.0.12:8080 max_fails=3 fail_timeout=15s;
```

`fail_timeout=15s` vừa là:

1. **Cửa sổ quan sát 15 giây:** thời gian trong đó những lần thử giao tiếp thất bại được tính để đánh giá ngưỡng `max_fails`.
2. **Khoảng tạm loại 15 giây:** khi Nginx đã đánh giá peer là không khả dụng, nó tạm tránh phân phối request tới peer trong khoảng này.

Đây là **hai mục đích của cùng một tham số**, không phải hai giá trị cấu hình riêng. Nếu không cấu hình, `fail_timeout` mặc định thường là **10 giây**.

### 3.3. Bảng so sánh cấu hình

| Cấu hình peer | Diễn giải |
| --- | --- |
| `server 10.0.0.11:8080;` | Mặc định `max_fails=1`, `fail_timeout=10s` trong trường hợp upstream nhiều peer |
| `server 10.0.0.11:8080 max_fails=3 fail_timeout=15s;` | Ngưỡng 3 lỗi trong khoảng 15 giây; khi đạt, tạm loại khoảng 15 giây |
| `server 10.0.0.11:8080 max_fails=1 fail_timeout=30s;` | Một lần thất bại đủ để tạm loại 30 giây; nhạy với lỗi thoáng qua |
| `server 10.0.0.11:8080 max_fails=5 fail_timeout=5s;` | Đòi nhiều lần lỗi trong cửa sổ ngắn; có thể ít cách ly hơn khi traffic thấp |
| `server 10.0.0.11:8080 max_fails=0;` | Vô hiệu việc đếm lỗi thụ động theo `max_fails` cho peer này |

**Không có một bộ số tối ưu cho mọi ứng dụng.** `max_fails=1 fail_timeout=30s` có thể bảo vệ nhanh khỏi backend thực sự chết, nhưng sẽ loại peer quá lâu vì một kết nối lỗi thoáng qua. Ngược lại, `max_fails=5 fail_timeout=5s` có thể khiến nhiều request thật gặp lỗi trước khi đạt ngưỡng trên một hệ thống ít traffic.

## 4. Ví dụ diễn tiến theo thời gian

Giả sử `api-2` được cấu hình:

```nginx
server 10.0.0.12:8080 max_fails=3 fail_timeout=15s;
```

Và Nginx quan sát những lần thử thất bại sau đây (minh họa về mặt ý tưởng):

| Mốc | Sự kiện ở api-2 | Tác động |
| --- | --- | --- |
| `t = 0s` | Không kết nối được lần 1 | Ghi nhận lỗi |
| `t = 4s` | Không kết nối được lần 2 | Tiếp tục ghi nhận |
| `t = 7s` | Không kết nối được lần 3 | Đạt ngưỡng trong cửa sổ 15 giây |
| Ngay sau ngưỡng | Peer bị coi tạm thời không khả dụng | Thường không được chọn cho request mới trong khoảng loại bỏ |
| Sau khoảng loại bỏ | Peer có thể trở lại danh sách ứng viên | Request thật tiếp theo mới quan sát được khả năng phục hồi |

Nếu không có đủ số lần thất bại trong cửa sổ cấu hình, không thể suy ra peer sẽ bị loại chỉ vì “từng lỗi nhiều lần trong cả ngày”. Cũng không thể khẳng định peer **đã khỏe** khi thời gian tạm loại hết: chỉ biết Nginx có thể cho thử lại.

```text
Khỏe/được chọn     Đạt ngưỡng thất bại      Tạm loại            Có thể thử lại
      |-------------------->|------------------------>|---------------->
                             max_fails                 fail_timeout
```

### 4.1. Tại sao fail_timeout không phải chu kỳ probe?

Nginx không gửi một request riêng đến server đúng vào lúc hết 15 giây chỉ vì `fail_timeout` hết. Trong cơ chế thụ động, cần có **lưu lượng thật** hoặc một cơ chế kiểm tra chủ động ở tầng khác để quan sát sự phục hồi.

Nếu peer phục hồi trong thời gian tạm loại, nó vẫn có thể chưa được dùng ngay. Nếu peer chưa phục hồi khi khoảng tạm loại hết, một lần thử mới có thể gặp lỗi và peer sẽ tiếp tục bị đánh giá theo cấu hình.

## 5. Khi nào một lần thử được tính là thất bại?

Đây là điểm quyết định của bài học. `max_fails` không đếm mọi response lỗi HTTP như nhau. Đối với HTTP proxy, Nginx dựa vào **các trường hợp được coi là giao tiếp upstream không thành công**; chúng gắn chặt với cơ chế `proxy_next_upstream`.

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://api_pool;

    proxy_next_upstream error timeout invalid_header http_502 http_503 http_504;
}
```

Ý nghĩa các nhóm chính:

| Trường hợp | Có được tính là lần thử không thành công? | Ghi chú |
| --- | --- | --- |
| `error` | **Có**, luôn được coi là unsuccessful attempt | Lỗi khi thiết lập kết nối, gửi request hoặc đọc header response upstream |
| `timeout` | **Có**, luôn được coi là unsuccessful attempt | Timeout khi kết nối/gửi request/đọc header response |
| `invalid_header` | **Có**, luôn được coi là unsuccessful attempt | Header response từ upstream rỗng/không hợp lệ theo cách xử lý của Nginx |
| Upstream trả HTTP `500` | **Chỉ khi** liệt kê `http_500` trong `proxy_next_upstream` | Không mặc định cứ 500 là làm peer bị đánh dấu lỗi |
| Upstream trả HTTP `502` | **Chỉ khi** liệt kê `http_502` | Cần phân biệt 502 do upstream trả và 502 Nginx tạo vì lỗi kết nối |
| Upstream trả HTTP `503` | **Chỉ khi** liệt kê `http_503` | Có thể phản ánh quá tải/sự cố dịch vụ |
| Upstream trả HTTP `504` | **Chỉ khi** liệt kê `http_504` | Phụ thuộc cách upstream phát mã |
| Upstream trả HTTP `429` | **Chỉ khi** liệt kê `http_429` | Thường là rate limiting; cân nhắc trước khi dùng để loại cả backend |
| Upstream trả HTTP `403` hoặc `404` | **Không** được coi là unsuccessful attempt theo cơ chế này | Không nên coi request sai quyền/đường dẫn là peer hỏng |

**Quy tắc cốt lõi:** `error`, `timeout` và `invalid_header` luôn được xem là giao tiếp không thành công **ngay cả khi không liệt kê chúng trong `proxy_next_upstream`**. Các mã `500/502/503/504/429` chỉ được tính theo cơ chế này nếu được liệt kê. `403` và `404` không được tính là lỗi peer.

Các status mà **client cuối cùng nhận được** còn chịu ảnh hưởng bởi retry, intercept errors và backend được chọn sau đó; chúng không tương đương một-một với số lỗi của một peer.

### 5.1. Phân biệt response lỗi do upstream với lỗi do proxy

Ví dụ backend thực sự trả:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: text/plain

temporarily overloaded
```

Nếu cấu hình có `proxy_next_upstream http_503;`, Nginx có thể tính đây là một lần giao tiếp không thành công và cân nhắc backend khác khi các điều kiện retry cho phép.

Ngược lại, nếu không kết nối được tới `10.0.0.12:8080`, Nginx có thể tạo `502 Bad Gateway` cho client khi không có lựa chọn thay thế. Lúc này **lỗi kết nối** là trường hợp `error` được tính; không cần chỉ vì client thấy 502 mà kết luận đã có một response HTTP 502 từ upstream.

### 5.2. Không đánh dấu peer hỏng bởi mọi lỗi nghiệp vụ

Một API khỏe mạnh vẫn có thể trả:

- `404` khi client yêu cầu tài nguyên không tồn tại;
- `403` khi người dùng không có quyền;
- `429` khi giới hạn quota/tốc độ cho người dùng.

Nếu ta coi mọi mã này là backend hỏng, Nginx có thể chuyển lưu lượng sang những instance khác chỉ vì client gọi sai URL hoặc vượt quota. Chuyển ngang request 429 còn có nguy cơ **làm yếu chính sách rate limit** nếu quota là cục bộ từng backend. Hãy chọn những mã được tính lỗi dựa trên ý nghĩa dịch vụ, không chỉ vì mã thuộc nhóm 4xx/5xx.

## 6. max_fails không đồng nghĩa với số lần retry

Có hai quyết định liên quan nhưng **khác nhau**:

1. **Đánh giá trạng thái peer:** một lần thử upstream có được coi là không thành công và cộng vào ngưỡng `max_fails` không?
2. **Xử lý request client hiện tại:** Nginx có được thử một peer khác trước khi trả response cho client không?

Quyết định thứ hai chịu ảnh hưởng của `proxy_next_upstream`, `proxy_next_upstream_tries`, `proxy_next_upstream_timeout`, phương thức/request body và việc response đã bắt đầu truyền đến client hay chưa.

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://api_pool;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 5s;
}
```

- `proxy_next_upstream` chỉ định những trường hợp có thể chuyển sang peer khác; các mã HTTP được liệt kê cũng tham gia thống kê lỗi như phần 5.
- `proxy_next_upstream_tries 2;` giới hạn số lần thử upstream cho **một request**. Không đồng nghĩa `max_fails=2`.
- `proxy_next_upstream_timeout 5s;` giới hạn khoảng thời gian được phép dùng cho việc thử peer khác, **không phải một deadline tổng quát cho mọi hoạt động của request**.
- Nếu đã gửi một phần response đến client, Nginx **không thể an toàn chuyển sang upstream khác để viết lại phần đã gửi**.
- Nếu không còn peer phù hợp hoặc vượt giới hạn retry, client vẫn có thể nhận lỗi.

```mermaid
flowchart LR
    A["Client GET /api/orders"] --> B["Chọn api-2"]
    B --> C["Kết nối thất bại"]
    C --> D["Ghi lỗi thụ động cho api-2"]
    C --> E{"Retry còn được phép?"}
    E -->|Có| F["Thử api-1"]
    F --> G["200 OK tới client"]
    E -->|Không| H["Lỗi tới client"]
```

Từ góc nhìn client, request có thể thành công **200** sau retry dù một backend đã thất bại và bị cộng bộ đếm lỗi. Vì vậy, chỉ theo dõi tỷ lệ 5xx trả cho client sẽ **bỏ sót lỗi upstream đã được che bởi retry**.

### 6.1. POST, PATCH và tác dụng phụ

Retry một request có tác dụng phụ (đặt hàng, thanh toán, ghi dữ liệu) có thể tạo **thao tác trùng lặp**. Mặc định, Nginx hạn chế chuyển những request không idempotent như POST, LOCK, PATCH sang peer khác nếu request đã được gửi tới upstream. Tùy cấu hình và thời điểm lỗi, tình huống chưa gửi request cũng có thể được xử lý khác.

Tùy chọn `non_idempotent` của `proxy_next_upstream` cho phép hành vi retry rộng hơn đối với các phương thức này, nhưng **không nên bật chỉ để giảm 502**: có thể backend đã xử lý tác vụ nhưng response bị mất trước khi tới Nginx.

Với nghiệp vụ ghi dữ liệu, phải thiết kế **idempotency key, transaction và chống xử lý trùng ở backend**, rồi mới quyết định retry ở gateway. `max_fails` là cơ chế chọn peer, không phải cam kết đúng một lần thực thi nghiệp vụ.

### 6.2. Streaming, WebSocket và response đã bắt đầu

Request tải file lớn, Server-Sent Events hoặc WebSocket có thể tồn tại lâu. Khi response headers/body hoặc luồng WebSocket đã truyền tới client, việc đổi sang peer khác giữa luồng thường không khả thi bằng một retry HTTP đơn giản. Cơ chế passive health và chọn peer mới có thể giúp các request sau, nhưng không “cứu” một phiên kết nối đang hoạt động đã đứt.

Nếu ứng dụng dùng gRPC, phải tham chiếu các directive riêng (`grpc_next_upstream` và cơ chế upstream của module phù hợp) thay vì mặc định `proxy_next_upstream` của HTTP proxy sẽ áp dụng trực tiếp.

## 7. Lưu ý đặc biệt: chỉ một server trong upstream

Một bẫy quan trọng:

```nginx
upstream api_pool {
    server 127.0.0.1:9001 max_fails=1 fail_timeout=30s;
}
```

Khi nhóm upstream chỉ có **một server**, Nginx HTTP upstream thường **bỏ qua các tham số `max_fails` và `fail_timeout` cho mục đích đánh dấu server ấy không khả dụng**; server này không bị tạm loại theo cơ chế passive fail counter như một nhóm có nhiều peer.

Lý do thực tế: nếu server duy nhất bị loại, không còn nơi nào để gửi request. Đừng thử một upstream một peer rồi kết luận cơ chế `max_fails` đã hỏng vì Nginx vẫn tiếp tục cố kết nối tới server đó.

Để học cách tạm loại, nên dùng **ít nhất hai server khả dụng trong cấu hình upstream** và kiểm tra rõ peer nào thực tế nhận request. Trong production, nếu chỉ có một backend, cần xử lý khả dụng ở tầng kiến trúc (nhiều instance, load balancer, failover, circuit breaker ở ứng dụng) chứ không trông chờ hai tham số này tạo ra tính sẵn sàng từ một server đơn lẻ.

## 8. Nhiều worker Nginx: trạng thái lỗi được chia sẻ thế nào?

Nginx thường chạy một master và nhiều worker. Nếu trạng thái upstream không nằm trong vùng shared memory, thống kê số lần thất bại và thời điểm peer bị xem là không khả dụng có thể được duy trì **riêng theo từng worker**.

Tình huống:

```text
              Nginx master
                   |
        +----------+----------+
        |                     |
     Worker A              Worker B
   fail count api-2      fail count api-2
        |                     |
        +----------+----------+
                   |
                api-2
```

Nếu worker A đã quan sát đủ lỗi còn worker B chưa, hai worker có thể có quyết định lựa chọn khác nhau. Trong lab traffic ít, điều này có thể khiến bạn thấy “vừa tạm loại xong mà request sau vẫn thử peer lỗi”.

Nginx hỗ trợ **shared memory zone cho upstream group** trên những phiên bản/module phù hợp:

```nginx
upstream api_pool {
    zone api_pool 64k;

    server 10.0.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=2 fail_timeout=10s;
}
```

`zone api_pool 64k;` cấp vùng bộ nhớ dùng chung để các worker trong **cùng instance Nginx** chia sẻ thông tin cấu hình/trạng thái runtime của nhóm upstream, giúp việc quan sát peer nhất quán hơn. Kích thước zone phải đủ với số peer và cấu hình thực tế; `nginx -t` giúp phát hiện một số lỗi cấu hình/kích thước.

**Giới hạn:** zone không đồng bộ bộ đếm lỗi giữa hai máy Nginx độc lập hoặc giữa các pod riêng. Nếu hai edge proxy cùng đứng sau load balancer, chúng vẫn có thể có nhận định khác nhau về một backend.

## 9. Cấu hình tham khảo cho HTTP reverse proxy có hai backend

Ví dụ dưới đây được đặt trong file Nginx chính của một môi trường minh họa:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    log_format upstream_health
        '$remote_addr "$request" status=$status '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_response_time="$upstream_response_time" '
        'request_time=$request_time';

    upstream api_pool {
        zone api_pool 64k;

        # Hai backend để phát hiện lỗi thụ động có ý nghĩa.
        server 127.0.0.1:9001 max_fails=2 fail_timeout=10s;
        server 127.0.0.1:9002 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 8080;
        server_name api.example.test;

        access_log /var/log/nginx/api-upstream-health.log upstream_health;

        location /api/ {
            # Giữ nguyên prefix /api/ khi không rewrite URI.
            proxy_pass http://api_pool;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 1s;
            proxy_send_timeout 5s;
            proxy_read_timeout 5s;

            # Có thể thử peer khác với lỗi mạng/timeout
            # hoặc upstream HTTP 502/503/504.
            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;
        }
    }
}
```

**Giải thích lựa chọn:**

- `max_fails=2 fail_timeout=10s` cho phép quan sát ngắn và tạm loại peer khi đủ số lần giao tiếp thất bại.
- `zone` chia sẻ trạng thái giữa worker trong cùng instance.
- `proxy_next_upstream_tries 2` giúp giới hạn việc thử lại một request; không chuyển sang peer vô hạn.
- `proxy_connect_timeout 1s` giúp tránh đợi quá lâu ở kết nối mới tới backend không phản hồi. Đây là ví dụ lab, không phải con số khuyến nghị tuyệt đối cho production.
- `proxy_read_timeout 5s` là timeout **giữa hai lần đọc liên tiếp**, không phải thời gian tổng thể để tải một response. Backend streaming dài hạn cần chính sách khác.
- Mã `502/503/504` được tính khi **upstream trả chúng** bởi vì đã khai báo ở `proxy_next_upstream`. `404` vẫn không làm peer bị đánh dấu lỗi.
- `proxy_set_header Connection "";` bỏ trường Connection ở request upstream, phù hợp với mục tiêu tái sử dụng kết nối trong những cấu hình HTTP/1.1 phù hợp. Nếu muốn keepalive upstream thực sự, còn phải cấu hình/đánh giá việc quản lý kết nối theo phiên bản Nginx.
- `access_log` ghi request cuối cùng cùng chuỗi upstream đã thử. Trường `$upstream_addr` và `$upstream_status` có thể chứa **nhiều giá trị** khi request được thử qua nhiều peer.

Trong môi trường đã có `nginx.conf` với `http { ... }`, **không** dán thêm toàn bộ khối `http` vào một khối `http` khác. Đặt `log_format` và `upstream` ở `http`, `server` bên trong `http`; kiểm tra mọi tệp `include` đang được tải.

### 9.1. Vì sao không luôn thêm http_500 hoặc http_429?

`http_500` có thể báo lỗi nghiêm trọng, nhưng cũng có thể là một lỗi nghiệp vụ có tính quyết định từ dữ liệu đầu vào, xuất hiện ở tất cả backend. Nếu cứ retry, hệ thống tạo thêm tải mà không tăng khả năng thành công.

`http_429` có thể là **giới hạn tốc độ chủ động**. Thử server khác có thể làm sai mục tiêu bảo vệ của quota nếu trạng thái giới hạn không được chia sẻ. Do đó, chỉ coi các mã này là dấu hiệu peer hỏng khi hợp đồng backend và chiến lược điều phối thật sự yêu cầu.

## 10. Lab: làm một backend ngừng phục vụ rồi quan sát fail_timeout

Lab này dùng **hai HTTP server Python đơn giản** làm backend và một Nginx dành riêng cho việc thử nghiệm. Mọi dịch vụ bind loopback để không phơi bày thư mục thử ra mạng.

> Các lệnh dưới đây là hướng dẫn để người học chạy **trong môi trường lab**, không phải yêu cầu thực hiện trên hạ tầng đang vận hành. Chọn cổng không trùng dịch vụ hiện có và chỉ thao tác trong thư mục thử nghiệm.

### 10.1. Chuẩn bị hai backend trên hai terminal

Tạo dữ liệu trả về:

```bash
mkdir -p /tmp/nginx-passive-a /tmp/nginx-passive-b
printf 'backend-a\n' > /tmp/nginx-passive-a/index.html
printf 'backend-b\n' > /tmp/nginx-passive-b/index.html
```

Terminal A:

```bash
cd /tmp/nginx-passive-a
python3 -m http.server 19001 --bind 127.0.0.1
```

Terminal B:

```bash
cd /tmp/nginx-passive-b
python3 -m http.server 19002 --bind 127.0.0.1
```

Kiểm tra từng backend khi cả hai đang chạy:

```bash
curl -i http://127.0.0.1:19001/
curl -i http://127.0.0.1:19002/
```

Kết quả kỳ vọng: HTTP 200, lần lượt body `backend-a` và `backend-b`. Nếu Python không được cài, có thể thay bằng bất kỳ HTTP server lab nào trả 200 tại `/`; mục tiêu là có thể chủ động dừng một trong hai backend.

### 10.2. File cấu hình Nginx riêng cho lab

Lưu nội dung sau thành `/tmp/nginx-passive-lab.conf` bằng trình soạn thảo ở máy lab:

```nginx
worker_processes 2;
pid /tmp/nginx-passive-lab.pid;
error_log /tmp/nginx-passive-lab-error.log notice;

events {
    worker_connections 512;
}

http {
    log_format upstream_demo
        '"$request" status=$status '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time"';

    access_log /tmp/nginx-passive-lab-access.log upstream_demo;

    upstream demo_pool {
        zone demo_pool 64k;

        server 127.0.0.1:19001 max_fails=2 fail_timeout=10s;
        server 127.0.0.1:19002 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location / {
            proxy_pass http://demo_pool;

            proxy_connect_timeout 1s;
            proxy_read_timeout 3s;

            proxy_next_upstream error timeout;
            proxy_next_upstream_tries 2;
        }
    }
}
```

Kiểm tra và khởi động **đúng instance lab**:

```bash
sudo nginx -t -c /tmp/nginx-passive-lab.conf
sudo nginx -c /tmp/nginx-passive-lab.conf
```

Nếu đã có một process Nginx lab với cùng PID/cổng, không khởi động thêm lần nữa; reload nó theo cấu hình đã kiểm tra. Khi lab kết thúc, dừng đúng process này:

```bash
sudo nginx -s quit -c /tmp/nginx-passive-lab.conf
```

### 10.3. Quan sát cân bằng tải khi cả hai backend khỏe

Gửi nhiều request:

```bash
for i in 1 2 3 4 5 6; do
  curl -sS http://127.0.0.1:18080/
done

# Đọc log của instance lab.
tail -n 30 /tmp/nginx-passive-lab-access.log
```

Với thuật toán round robin mặc định và hai backend đang khỏe, thường sẽ thấy cả `backend-a` và `backend-b` được chọn theo các request. Không dùng chính xác thứ tự body trong ví dụ như một hợp đồng cứng, vì kết nối, worker, lần thử lại và trạng thái runtime có thể ảnh hưởng quan sát.

### 10.4. Dừng backend A và tạo thất bại thụ động

Tại terminal A, nhấn **Ctrl+C** để dừng server cổng 19001. Terminal B vẫn chạy.

Gửi một loạt request trong thời gian ngắn:

```bash
for i in 1 2 3 4 5 6 7 8; do
  curl -sS -o /dev/null -w 'request=%{http_code}\n' \
    http://127.0.0.1:18080/
done

tail -n 50 /tmp/nginx-passive-lab-access.log
tail -n 50 /tmp/nginx-passive-lab-error.log
```

Điều cần tìm:

1. Một số lần Nginx thử `127.0.0.1:19001` và gặp **connection refused**, được tính vào bộ đếm lỗi peer.
2. Với `proxy_next_upstream error timeout` và peer B còn khỏe, request có thể thử tiếp `127.0.0.1:19002` và trả 200; vì vậy client **không nhất thiết nhìn thấy 502**.
3. Khi peer A đủ hai lần giao tiếp không thành công trong cửa sổ 10 giây, Nginx tạm coi A không khả dụng. Trong khoảng loại bỏ, các request mới thường hướng tới B.
4. Log `upstream_addr` có thể cho thấy chuỗi hai địa chỉ khi có retry: đây là bằng chứng rõ hơn việc nhìn status cuối ở client.

Vì lịch điều phối và thời gian trôi qua thực tế ảnh hưởng số lần thử, **không coi số thứ tự vòng lặp là mốc chính xác peer bị loại**. Dựa vào log và timestamp để đối chiếu.

### 10.5. Kiểm tra sau khi fail_timeout hết

Để A **vẫn đang tắt**, quan sát sau khoảng 10 giây kể từ khi nó bị tạm loại:

```bash
# Chạy sau khi khoảng loại peer đã kết thúc.
curl -i http://127.0.0.1:18080/
tail -n 30 /tmp/nginx-passive-lab-error.log
```

Nginx có thể thử A lại khi A trở thành ứng viên, rồi tiếp tục quan sát lỗi nếu kết nối vẫn bị từ chối. **Không nhất thiết request đầu tiên ngay sau mốc giờ sẽ vào A**; lựa chọn còn phụ thuộc phân phối và trạng thái peer.

Khởi động lại Python HTTP server A ở cổng 19001; sau khi đủ điều kiện thử lại, request qua Nginx có thể thấy body `backend-a` trở lại. Hãy quan sát log để có bằng chứng.

### 10.6. Những thử nghiệm mở rộng

- Đổi `max_fails` từ 2 thành 1 và so sánh tốc độ tạm loại khi A ngừng chạy.
- Đổi `fail_timeout` từ 10s thành 30s, so sánh khoảng loại và thời gian peer có thể được thử lại.
- Tạm bỏ `zone demo_pool 64k;` để thấy việc quan sát có thể khác giữa hai worker; **không suy ra ngưỡng chỉ từ một request riêng lẻ**.
- Dùng **một** backend trong `upstream` và kiểm tra sự khác biệt của cơ chế tạm loại.
- Cấu hình một backend trả HTTP 404 hợp lệ và quan sát rằng 404 **không** làm Nginx coi peer thất bại theo cơ chế passive health này.

Mọi thay đổi trong lab đều cần:

```bash
sudo nginx -t -c /tmp/nginx-passive-lab.conf
sudo nginx -s reload -c /tmp/nginx-passive-lab.conf
```

## 11. Quan sát thực tế bằng access log và error log

### 11.1. Những biến cần ghi

| Biến | Ý nghĩa |
| --- | --- |
| `$status` | Mã HTTP cuối Nginx gửi client; có thể là 200 dù trước đó có peer lỗi |
| `$upstream_addr` | Danh sách địa chỉ upstream đã tương tác; có thể có nhiều giá trị khi retry |
| `$upstream_status` | Các status tương ứng từng lần tương tác upstream, hữu ích để thấy chuỗi thử lại |
| `$upstream_connect_time` | Thời gian kết nối tới upstream |
| `$upstream_header_time` | Thời gian tới khi nhận header upstream, nếu có |
| `$upstream_response_time` | Thời gian tương tác upstream |
| `$request_time` | Thời gian xử lý request ở Nginx |
| `$request_id` | Mã để liên kết log nếu được sử dụng thống nhất giữa các hop |

Một request có thể có **nhiều entry upstream** trong các biến `$upstream_*` khi Nginx thử nhiều backend. Giá trị còn phụ thuộc tình huống lỗi: không phải mọi peer lỗi đều phát một HTTP response status có thể đọc được.

Vì `max_fails` ảnh hưởng peer trong **nhiều request**, điều cần quan sát là **chuỗi sự kiện theo thời gian** thay vì chỉ một dòng log.

### 11.2. Error log giúp nhận diện loại lỗi

Một số dấu hiệu quen thuộc:

```text
connect() failed ... while connecting to upstream
upstream timed out ... while connecting to upstream
upstream timed out ... while reading response header from upstream
upstream sent invalid header ... while reading response header from upstream
no live upstreams while connecting to upstream
```

Đây là **các dạng thông báo minh họa**; câu chữ và mã lỗi chính xác phụ thuộc phiên bản/hệ điều hành/tình huống. Khi thấy `no live upstreams`, cần kiểm tra đã hết peer phù hợp, peer bị tạm loại hoặc các điều kiện lựa chọn khác. Đừng vội kết luận tất cả backend thật sự đều bị tắt.

### 11.3. Kiểm tra cấu hình khác kiểm tra trạng thái runtime

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -t` giúp xác minh cú pháp, context, các tài nguyên cấu hình phải mở; `nginx -T` in cấu hình được đọc từ các file trên đĩa và các `include`. **Hai lệnh này không chứng minh một backend đang sống hoặc hiển thị đầy đủ bộ đếm lỗi passive hiện tại.**

Đối với nhiều ứng dụng, muốn đo tình trạng peer chính xác cần thu thêm số liệu từ backend, log tập trung, hệ thống giám sát hoặc công cụ/phiên bản Nginx cung cấp API trạng thái thích hợp. Không khẳng định mọi bản Nginx Open Source đều có dashboard chứa bộ đếm passive health theo peer.

## 12. Chọn ngưỡng hợp lý trong vận hành

### 12.1. Các yếu tố cần xét

| Yếu tố | Ảnh hưởng tới lựa chọn |
| --- | --- |
| Lưu lượng mỗi peer | Traffic ít có thể khó đạt `max_fails` cao trong cửa sổ ngắn |
| Độ ổn định mạng | Lỗi thoáng qua khiến ngưỡng 1 quá nhạy |
| Thời gian backend phục hồi | `fail_timeout` quá dài có thể bỏ phí capacity đã hồi phục |
| Số instance khỏe còn lại | Loại peer có thể dồn tải lên peer khác và gây lỗi dây chuyền |
| Độ trễ kết nối/response | Timeout quá ngắn tạo false positive |
| API idempotent hay ghi dữ liệu | Retry cần kiểm soát rủi ro thao tác trùng |
| Hệ thống có cache/stream dài không | Một số request không thể retry sau khi response đã bắt đầu |
| Nginx có nhiều worker/replica không | Cân nhắc `zone`, quan sát nhiều instance độc lập |

Không có cách “đặt `max_fails` rất thấp và `fail_timeout` rất dài” luôn tốt. Thử nghiệm qua sự cố thật hoặc chaos test có giới hạn giúp điều chỉnh ngưỡng theo SLA/SLO của hệ thống.

### 12.2. Dùng cấu hình theo loại dịch vụ

Với web API idempotent truy cập thường xuyên, có thể ưu tiên phát hiện nhanh và giới hạn retry. Với một dịch vụ báo cáo tạo file lớn hoặc long polling, `proxy_read_timeout` cần đủ rộng và retry bị giới hạn; nếu không, Nginx có thể hiểu luồng trả chậm là lỗi peer dù backend vẫn đang tạo kết quả hợp lệ.

Với WebSocket, sau khi đã nâng cấp giao thức, kết nối dài hạn không thể được “thay upstream” trong cùng session chỉ bằng `proxy_next_upstream`. `max_fails` giúp đánh giá các lần kết nối/request tương lai, không tự khôi phục mọi socket đã đứt.

### 12.3. Đừng biến passive health thành failover vô hạn

Giả sử backend A và B đều quá tải và trả 503, `proxy_next_upstream http_503;` có thể khiến một request chạm cả hai backend. Nếu traffic cao, retry tạo thêm công việc trong thời điểm hệ thống yếu nhất.

Các biện pháp cần phối hợp:

- Giới hạn số lần thử và thời gian retry.
- Chỉ retry request an toàn với tác dụng phụ được kiểm soát.
- Sử dụng timeout theo đặc điểm endpoint, không đồng loạt đặt quá ngắn.
- Giới hạn concurrency/request ở mức phù hợp và bảo vệ backend khỏi thác lỗi.
- Có readiness/liveness và giám sát chủ động ở tầng điều phối khi cần.
- Theo dõi cả **lỗi upstream trước retry** và **lỗi cuối cùng đến client**.

## 13. Các tình huống sai thường gặp

| Hiện tượng | Khả năng | Cách điều tra |
| --- | --- | --- |
| Đã đặt `max_fails=1` mà một backend chết vẫn được gọi liên tục | Chỉ có **một server** trong upstream, hoặc không đủ cách ly thực tế | Xem số peer, context `upstream` và log |
| Nhiều request 404 nhưng peer không bị loại | 404 không phải unsuccessful attempt theo cơ chế này | Kiểm tra response upstream và quy tắc ở phần 5 |
| Client thấy 200 nhưng error log có kết nối bị từ chối | Retry đã thành công ở peer khác | Xem `$upstream_addr` và `$upstream_status` |
| Backend trả 503 liên tục nhưng không bị đánh dấu lỗi | Chưa cấu hình `http_503` trong `proxy_next_upstream` | Rà soát chính sách status tính lỗi |
| Peer có vẻ bị loại không đồng nhất giữa request | Các worker có bộ đếm riêng khi không có `zone` | Kiểm tra `zone`, số worker và timeline |
| Peer phục hồi nhưng chưa nhận request ngay | Còn trong khoảng `fail_timeout` hoặc chưa được chọn lại | Kiểm tra thời gian và request thực tế |
| Tất cả upstream liên tiếp bị lỗi sau khi bật retry | Retry gây tải lan rộng/timeout quá nhạy | Xem giới hạn retry, concurrency, latency, error type |
| POST ghi trùng dữ liệu sau một lỗi mạng | Retry request có tác dụng phụ hoặc tầng khác retry | Xem idempotency key, transaction, cấu hình retry |
| Báo 502/504 nhưng `nginx -t` vẫn PASS | Cấu hình hợp lệ nhưng backend/network có lỗi runtime | So error log, firewall, DNS, process, timeout |
| Chỉ một pod Nginx vẫn thử backend lỗi | Mỗi replica có trạng thái passive riêng | Kiểm tra từng replica và cơ chế health ở LB/controller |
| WebSocket rớt giữa phiên vẫn không tự nối lại | Không thể retry sau khi kết nối đã nâng cấp và truyền dữ liệu | Xử lý reconnect ở client/ứng dụng |
| Cấu hình `fail_timeout` nhưng backend duy nhất vẫn được chọn | Quy tắc upstream một peer | Thêm capacity thực sự hoặc thay kiến trúc failover |

### 13.1. Chẩn đoán có trình tự

1. **Xác định backend được chọn:** xem `$upstream_addr` thay vì suy từ status cuối.
2. **Đọc error log:** kết nối bị từ chối, DNS, timeout hay header lỗi?
3. **Kiểm tra `proxy_next_upstream`:** response status nào được tính, request nào có thể retry?
4. **Đếm lỗi trong cửa sổ:** `max_fails` và `fail_timeout` có phù hợp với traffic thực tế không?
5. **Kiểm tra số peer và zone:** có phải upstream một peer, nhiều worker không chia sẻ trạng thái, hay nhiều Nginx replica?
6. **So sánh backend trực tiếp:** cổng, health endpoint, latency, mã trả về, log ứng dụng.
7. **Đo hiệu quả thay đổi:** số lần retry, 5xx client, latency p95/p99, tỷ lệ thành công và tải ở peer còn khỏe.

Không bật log chứa token/cookie hoặc toàn bộ body của request nhạy cảm để debug một cách tùy tiện. Trong môi trường multi-tenant, cần giới hạn quyền truy cập, thời gian lưu và xử lý dữ liệu cá nhân trong log.

## 14. Bài tập thực hành

### Bài tập 1: hiểu đúng hai vai trò fail_timeout

Cho cấu hình:

```nginx
upstream api_pool {
    server 10.0.0.11:8080 max_fails=4 fail_timeout=20s;
    server 10.0.0.12:8080 max_fails=4 fail_timeout=20s;
}
```

**Câu hỏi:** `20s` đóng hai vai trò gì? Nếu server A mới lỗi hai lần, có chắc chắn bị tạm loại không?

**Đáp án:** `20s` là khoảng theo dõi số lần giao tiếp thất bại và cũng là khoảng tạm coi peer không khả dụng khi đạt ngưỡng. Hai lần lỗi chưa đạt `max_fails=4`, nên chưa đủ cơ sở kết luận bị tạm loại do ngưỡng này.

### Bài tập 2: xác định loại response nào bị tính lỗi

```nginx
proxy_next_upstream error timeout http_503;
```

Với các tình huống: lỗi TCP connect, timeout đọc header, upstream trả 503, upstream trả 404, upstream trả 500, hãy phân loại.

| Tình huống | Được coi là unsuccessful attempt? |
| --- | --- |
| Lỗi thiết lập kết nối | Có |
| Timeout | Có |
| Upstream trả 503 | Có, vì cấu hình `http_503` |
| Upstream trả 404 | Không |
| Upstream trả 500 | Không, vì chưa cấu hình `http_500` |

### Bài tập 3: phân biệt retry và loại peer

Một request GET được Nginx thử ở A, kết nối thất bại. Nginx retry sang B và nhận 200. Người dùng kết luận: “A vẫn khỏe vì client đã thấy 200”.

**Yêu cầu:** giải thích vì sao kết luận sai và nêu hai biến log để chứng minh.

**Đáp án:** 200 là status **cuối** sau khi B đã thành công; A vẫn có một lần giao tiếp không thành công có thể được đếm theo `max_fails`. Xem `$upstream_addr` và `$upstream_status`, phối hợp với error log.

### Bài tập 4: chọn cách thử passive failure đúng

Một nhóm chỉ cấu hình:

```nginx
upstream api_pool {
    server 127.0.0.1:9001 max_fails=1 fail_timeout=30s;
}
```

Sau khi tắt backend, Nginx vẫn thử kết nối. Hãy sửa **thiết kế bài lab** để quan sát khả năng tạm loại.

**Đáp án:** bổ sung một peer HTTP khác có thể phục vụ request, chạy hai backend độc lập; cho một peer ngừng, giữ peer còn lại khỏe, kiểm tra log trước/sau ngưỡng. Có thể thêm `zone` nếu nhiều worker để quan sát nhất quán.

### Bài tập 5: đánh giá rủi ro retry POST

Một API tạo đơn hàng nhận `POST /orders`. Backend A ghi đơn hàng vào DB nhưng mất kết nối trước khi gửi response. Proxy cấu hình cho phép retry cả request non-idempotent sang B.

**Câu hỏi:** chuyện gì có thể xảy ra? `max_fails` có giải quyết được không?

**Đáp án:** B có thể tạo đơn thứ hai nếu không có idempotency key và kiểm soát giao dịch. `max_fails` chỉ giúp theo dõi peer lỗi; nó không đảm bảo request chỉ được xử lý một lần. Phải thiết kế idempotency/transaction phía ứng dụng và giới hạn retry.

### Bài tập 6: phân tích latency

Một endpoint phải xử lý 40 giây mới trả byte đầu. Nginx dùng:

```nginx
proxy_read_timeout 5s;
proxy_next_upstream error timeout;
```

**Yêu cầu:** dự đoán rủi ro và giải pháp.

**Đáp án:** nếu upstream không gửi dữ liệu trong khoảng 5 giây, Nginx có thể ghi nhận timeout và thử peer khác (khi còn được phép), dù backend đang xử lý công việc hợp lệ. Cần thiết kế endpoint bất đồng bộ/stream tiến độ nếu thích hợp, tăng timeout có kiểm soát hoặc phân tách route; đo độ trễ thực để tránh đánh dấu peer lỗi giả.

### Bài tập 7: thí nghiệm trước và sau zone

Tạo Nginx lab có hai worker và hai backend, một backend không kết nối được. Thử chạy:

1. Không có `zone` trong upstream.
2. Có `zone demo_pool 64k;`.

Ghi lại số request, peer đã thử, lỗi upstream, thời điểm peer được chọn lại. **Không yêu cầu hai thí nghiệm cho đúng một chuỗi status giống nhau**, vì bộ đếm và lịch phân phối thay đổi; điều cần hiểu là trạng thái chia sẻ giữa worker.

## 15. Checklist triển khai

- [ ] Nhóm HTTP `upstream` có nhiều peer thật sự nếu muốn tạm loại và chuyển sang peer khác.
- [ ] `max_fails` và `fail_timeout` được chọn theo traffic và thời gian phục hồi, không chỉ dùng mặc định máy móc.
- [ ] Đã hiểu `fail_timeout` vừa là cửa sổ đếm lỗi vừa là thời gian tạm loại.
- [ ] Biết chính xác những trường hợp `error`/`timeout`/`invalid_header` và mã `500/502/503/504/429` nào được tính.
- [ ] Không coi `403`/`404` là lỗi peer; cân nhắc kỹ trước khi dùng `http_429`.
- [ ] `proxy_next_upstream_tries` và `proxy_next_upstream_timeout` giới hạn retry theo ngân sách chấp nhận được.
- [ ] Không bật retry non-idempotent thiếu idempotency key và kiểm soát tác dụng phụ.
- [ ] Đã kiểm tra `zone` khi có nhiều worker; biết trạng thái không tự đồng bộ giữa nhiều Nginx replica.
- [ ] Có log `$upstream_addr`/`$upstream_status`/timeout và giám sát cả lỗi bị retry che đi.
- [ ] Đã thử fail, phục hồi và thời gian đưa peer trở lại ở môi trường an toàn.
- [ ] `nginx -t` thành công trước reload; smoke test và theo dõi backend sau reload.
- [ ] Có phương án rollback cấu hình và xử lý khi cả nhóm upstream cùng quá tải hoặc không còn peer phù hợp.

---

### Ghi nhớ

**`max_fails` và `fail_timeout` cung cấp phát hiện lỗi thụ động cho các server trong upstream Nginx.** `max_fails` đặt ngưỡng lần giao tiếp không thành công; `fail_timeout` vừa là cửa sổ ghi nhận lỗi vừa là thời gian peer bị tạm coi không khả dụng. Khi khoảng đó hết, Nginx có thể thử peer lại; đây **không phải health probe chủ động và không bảo đảm backend đã khỏe**.

Một request có thể được retry thành công ở peer khác trong khi peer lỗi vẫn bị cộng bộ đếm. Vì vậy phải đọc `proxy_next_upstream`, giới hạn retry và log upstream để hiểu đúng hành vi. Đặc biệt chú ý **nhóm chỉ một peer**, sự khác nhau giữa nhiều worker khi chưa dùng `zone`, và rủi ro retry các request có tác dụng phụ. Những kiến thức này giúp vận hành Nginx reverse proxy ổn định mà không đánh đổi tính đúng đắn của ứng dụng chỉ để giảm số lỗi HTTP người dùng nhìn thấy.
