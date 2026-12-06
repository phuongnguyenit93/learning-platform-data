# Vai trò của bộ nhớ dùng chung giữa các worker

## 1. Vấn đề kiến trúc: nhiều worker, một dịch vụ Nginx

Nginx thường chạy theo mô hình **một master process quản lý nhiều worker process**. Master đọc cấu hình, khởi tạo tài nguyên, điều phối khởi động và nạp lại cấu hình. Các worker thực hiện phần lớn công việc xử lý kết nối, request và response theo mô hình hướng sự kiện. Có thể chạy một worker hoặc nhiều worker; `worker_processes auto;` để Nginx tự xác định số worker theo môi trường.

Mỗi worker là một **tiến trình hệ điều hành độc lập**. Bộ nhớ thông thường của worker này không tự đồng bộ với worker kia. Tuy nhiên, những chính sách như “mỗi địa chỉ IP chỉ được gửi tối đa một lượng request nhất định” hoặc “các worker cùng biết trạng thái của backend để cân bằng tải” cần nhìn thấy trạng thái chung. Nginx giải quyết một phần nhu cầu đó bằng **shared memory (bộ nhớ dùng chung)**, thường được cấu hình dưới dạng **shared memory zone**.

Đây là nội dung của chương **Kiến trúc** trong mô-đun **NETWORK_PROXY_NGINX**: hiểu shared memory giúp giải thích cách Nginx hoạt động nhất quán khi làm web server và reverse proxy, đồng thời chuẩn bị cho việc cấu hình upstream, cân bằng tải, cache, TLS/HTTPS, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi. Các ứng dụng WebSocket và gRPC vẫn đi qua worker, nhưng không phải mọi trạng thái của những giao thức đó đều được chia sẻ qua zone.

### Sơ đồ tổng thể

~~~mermaid
flowchart TB
    M["Master process\nĐọc cấu hình, quản lý worker"]
    M --> W1["Worker 1\nKết nối, request, socket riêng"]
    M --> W2["Worker 2\nKết nối, request, socket riêng"]
    M --> W3["Worker 3\nKết nối, request, socket riêng"]
    W1 <--> Z[("Shared memory zones\nTrạng thái được chia sẻ")]
    W2 <--> Z
    W3 <--> Z
    W1 --> U["Upstream / Backend"]
    W2 --> U
    W3 --> U
    Z -.-> C[("Cache metadata / rate-limit state /\ntrạng thái upstream / TLS sessions")]
~~~

Các mũi tên giữa worker và shared memory mô tả quyền truy cập vào vùng dữ liệu chung. Chúng **không** hàm ý mọi request đều được chuyển qua master, cũng không có nghĩa ba worker cùng dùng một vùng nhớ chứa toàn bộ request hay tất cả socket.

Để hiểu rõ lợi ích, giả sử Nginx có bốn worker và muốn giới hạn một IP ở **5 request/giây**. Nếu mỗi worker chỉ đếm request của mình, một client gửi request phân tán đến bốn worker có thể vượt chính sách 5 request/giây của cả dịch vụ. Khi các worker dùng **cùng một zone** cho cùng một khóa IP, Nginx có thể áp dụng giới hạn theo trạng thái chung thay vì bốn bộ đếm độc lập.

> Shared memory giúp các worker **phối hợp trên dữ liệu được định nghĩa là chia sẻ**. Nó không làm mọi cấu trúc dữ liệu, mọi kết nối hay toàn bộ RAM của worker trở thành dữ liệu dùng chung.

## 2. Bộ nhớ riêng và bộ nhớ dùng chung khác nhau thế nào?

### Bộ nhớ riêng của mỗi worker

Hệ điều hành cấp cho mỗi tiến trình không gian địa chỉ riêng. Trong Nginx, phần lớn hoạt động xử lý tức thời thuộc về từng worker:

- Trạng thái của một request đang được worker xử lý, bộ đệm request và response thông thường.
- Kết nối TCP/HTTP đang được worker quản lý; socket của một kết nối không tự chuyển qua worker khác.
- Những kết nối keepalive tới backend được giữ trong bộ đệm kết nối của từng worker khi dùng cơ chế upstream keepalive.
- Các biến, cấu trúc dữ liệu và bộ đếm mà một module không chủ động đặt trong shared memory.

Ví dụ, worker 1 giữ một kết nối HTTP keepalive đến backend A không có nghĩa worker 2 có thể lấy ngay kết nối ấy để dùng. Một số vùng nhớ hoặc tài nguyên được hệ điều hành kế thừa lúc fork có thể được tối ưu nhờ cơ chế copy-on-write, nhưng **copy-on-write không phải cơ chế đồng bộ trạng thái liên tục** giữa các worker.

### Bộ nhớ dùng chung

Shared memory là vùng nhớ được ánh xạ để nhiều tiến trình truy cập cùng một dữ liệu. Trong Nginx, các module có thể đặt cấu trúc dữ liệu điều phối vào zone, ví dụ:

| Nhu cầu | Cấu hình Nginx phổ biến | Dữ liệu được chia sẻ |
| --- | --- | --- |
| Hạn chế tốc độ request | `limit_req_zone` | Trạng thái phục vụ thuật toán giới hạn theo khóa, chẳng hạn IP. |
| Giới hạn số request đồng thời | `limit_conn_zone` | Số request/“connection” đang được tính theo khóa trong phạm vi module. |
| Bộ nhớ metadata cho proxy cache | `proxy_cache_path ... keys_zone=...` | Khóa cache và metadata quản lý các mục cache. |
| Phối hợp trạng thái nhóm backend | `upstream ... { zone ...; }` | Trạng thái runtime và cấu hình của nhóm upstream do module hỗ trợ chia sẻ. |
| Tái sử dụng phiên TLS | `ssl_session_cache shared:NAME:SIZE` | Thông tin phiên TLS phục vụ cơ chế session resumption, tùy phiên bản/giao thức. |

Đây là **các zone khác nhau, phục vụ mục đích khác nhau**. Khai báo một zone cho rate limit không tạo bộ đếm chung cho upstream hoặc TLS. Không có một “kho shared memory toàn năng” duy nhất mà mọi module tự động sử dụng.

### Tình huống có và không có chia sẻ

| Tình huống | Nếu dữ liệu chỉ nằm trong từng worker | Khi module dùng shared memory phù hợp |
| --- | --- | --- |
| Client lần lượt được nhiều worker tiếp nhận | Mỗi worker chỉ biết lịch sử riêng của client | Các worker áp dụng hạn mức từ cùng trạng thái theo khóa. |
| Nhiều worker quan sát backend lỗi | Thông tin lỗi có thể được ghi nhận riêng lẻ | Trạng thái nhóm upstream có thể được dùng chung theo cấu hình. |
| Một worker đã tạo mục cache | Dữ liệu metadata không nhất quán nếu chỉ lưu trong bộ nhớ tiến trình | Các worker có thể tra cứu mục cache trong cùng vùng chỉ mục. |
| Một worker giữ socket upstream keepalive | Socket vẫn thuộc worker đó | Shared memory zone **không** biến socket keepalive thành tài nguyên dùng chung. |

## 3. Shared memory zone hoạt động ra sao?

### 3.1. Zone có tên và kích thước

Nhiều module yêu cầu cấu hình gồm **tên zone** và **dung lượng**, chẳng hạn:

~~~nginx
limit_req_zone $binary_remote_addr zone=per_ip_requests:10m rate=5r/s;
~~~

Ý nghĩa:

- `$binary_remote_addr`: dữ liệu dùng làm **khóa**, ở đây là địa chỉ IP dạng nhị phân của peer mà Nginx xác định.
- `per_ip_requests`: **tên** vùng nhớ để tham chiếu ở những vị trí áp dụng giới hạn.
- `10m`: dung lượng shared memory zone, **không phải** 10 MB RAM dành cho mỗi IP và cũng không phải 10 MB cho mỗi worker.
- `rate=5r/s`: chính sách giới hạn tốc độ, không phải kích thước zone.

Với một instance Nginx có nhiều worker, tất cả worker sử dụng cấu hình này truy cập cùng một zone tên `per_ip_requests`. Dữ liệu được định danh theo từng khóa IP trong zone, cho phép cộng dồn hoạt động của một IP qua các worker.

### 3.2. Vì sao phải có cơ chế đồng bộ?

Giả sử hai worker đồng thời muốn cập nhật trạng thái của cùng một IP:

1. Worker A đọc thời điểm và mức sử dụng hiện tại của IP.
2. Worker B cũng đọc trạng thái đó.
3. Nếu cả hai tự cập nhật mà không phối hợp, một phần thay đổi có thể bị ghi đè hoặc trạng thái bị sai.

Nginx và các module liên quan sử dụng những cơ chế đồng bộ được triển khai trong lõi/module, bao gồm khóa hoặc thao tác nguyên tử khi thích hợp, để bảo vệ dữ liệu được chia sẻ. Các module Nginx thường quản lý cấp phát vùng nhớ chia sẻ qua **slab allocator**; chi tiết cấu trúc lưu trữ phụ thuộc module.

Điều này dẫn đến một đánh đổi: trạng thái chung giúp chính sách nhất quán giữa worker, nhưng mọi thao tác không thể tùy tiện ghi cùng vị trí mà bỏ qua đồng bộ. Với số lượng khóa lớn và mức tranh chấp cao, khóa, truy cập bộ nhớ, cấp phát và việc dọn dữ liệu cũ có thể ảnh hưởng đến hiệu năng.

Người quản trị cấu hình Nginx **không cần tự viết mutex** cho các directive chuẩn. Việc cần làm là hiểu phạm vi chia sẻ, chọn khóa thích hợp, cấp dung lượng đủ và theo dõi triệu chứng khi zone bị áp lực.

### 3.3. Zone chứa gì, không chứa gì?

Shared memory không đồng nghĩa với cache các phản hồi web trong RAM. Nội dung của một zone do module quyết định:

- Zone `limit_req` giữ trạng thái cần thiết để tính giới hạn theo khóa; không giữ toàn bộ body HTTP.
- Zone `keys_zone` của proxy cache giữ **khóa và metadata**. Với proxy cache trên filesystem, **nội dung response được cache ở đĩa** trong đường dẫn khai báo.
- Zone `upstream` lưu dữ liệu nhóm backend mà Nginx cần chia sẻ; không chứa ứng dụng backend.
- Zone `ssl_session_cache` giữ dữ liệu phục vụ tái sử dụng phiên TLS; không phải kho chứa toàn bộ request HTTPS.
- Ngay cả khi có shared memory, buffer của request cụ thể và kết nối đang hoạt động vẫn thường do worker đảm nhiệm.

## 4. Ví dụ quan trọng nhất: rate limiting nhất quán giữa worker

Xét một API có Nginx ở phía trước. Mục tiêu là giới hạn mỗi IP ở tốc độ trung bình 5 request/giây, với một lượng burst được phép. Cấu hình minh họa:

~~~nginx
http {
    # Khai báo khóa, dung lượng zone và tốc độ.
    limit_req_zone $binary_remote_addr zone=api_rate:10m rate=5r/s;

    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            # Áp dụng chính sách cho request khớp location.
            limit_req zone=api_rate burst=10 nodelay;
            limit_req_status 429;

            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

**Điểm cần ghi nhớ:**

1. `limit_req_zone` tạo zone chung và định nghĩa cách đo mức sử dụng theo khóa; khai báo ở ngữ cảnh `http`.
2. `limit_req` dùng zone ấy tại `server` hoặc `location`, tức nơi chính sách thực sự có hiệu lực.
3. Khi nhiều worker nhận request của **cùng một IP**, hoạt động của IP đó được hạch toán trên zone chung.
4. `rate=5r/s` là thuật toán giới hạn tốc độ theo thời gian, **không phải bộ đếm cố định được đặt lại đúng mỗi giây**.
5. `burst=10 nodelay` cho phép một số request vượt tốc độ chuẩn được xử lý ngay trong phạm vi burst; request vượt mức cho phép bị từ chối, trong ví dụ dùng HTTP `429`. Bỏ `nodelay` sẽ cho phép trì hoãn các request thuộc burst thay vì xử lý ngay, theo hành vi của module.

Không nên diễn giải ví dụ là “mọi giây chính xác chỉ có tối đa năm response”. Hành vi cụ thể còn phụ thuộc mức burst, nhịp request và cách Nginx hạch toán thời gian.

### Chọn khóa đáng tin cậy

Trong ví dụ, `$binary_remote_addr` biểu diễn địa chỉ IP mà Nginx thấy sau khi áp dụng các cấu hình nhận diện địa chỉ client, nếu có. Khi Nginx chạy **sau CDN, load balancer hoặc một proxy khác**, địa chỉ peer trực tiếp có thể là IP của proxy trước đó. Hậu quả là nhiều người dùng hợp lệ bị gộp thành **một** khóa rate limit.

Có thể cấu hình module Real IP để xác định IP người dùng thực, nhưng chỉ được tin header chuyển tiếp của **những proxy đáng tin cậy**, khai báo bằng `set_real_ip_from` và xử lý `real_ip_header` phù hợp với kiến trúc. Dùng thẳng giá trị `X-Forwarded-For` không được kiểm tra làm khóa có thể cho phép giả mạo hoặc phân mảnh hạn mức.

Ngoài IP, khóa có thể dựa vào danh tính ứng dụng đã được xác thực nếu hệ thống cung cấp giá trị đáng tin cậy. Việc chọn khóa và sự tồn tại của giá trị khóa ảnh hưởng đến ai đang chia sẻ cùng một quota.

### Đừng nhầm với `limit_conn_zone`

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=api_concurrency:10m;

    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            limit_conn api_concurrency 20;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

`limit_req` kiểm soát **tốc độ request**, còn `limit_conn` kiểm soát số request/“kết nối” đang được tính đồng thời theo quy tắc module. Với `limit_conn`, một kết nối chỉ được tính sau khi header request đã được đọc đầy đủ và request đang được xử lý; đối với HTTP/2 hoặc HTTP/3, các request đồng thời có thể được tính riêng. Vì thế `limit_conn 20` **không phải** giới hạn tuyệt đối 20 socket TCP từ một IP ở mọi trạng thái.

Cả hai cơ chế đều cần vùng trạng thái chung để hạn chế hiện tượng các worker áp dụng chính sách riêng lẻ.

## 5. Shared memory trong proxy cache: metadata khác với nội dung

Một cache reverse proxy thường cần đồng thời:

- **Vùng lưu nội dung**: response body, header liên quan và dữ liệu được Nginx cache trên filesystem.
- **Vùng quản lý metadata**: ánh xạ khóa cache tới các mục, thông tin phục vụ tra cứu và điều phối cache, thường ở `keys_zone`.

Ví dụ trong ngữ cảnh `http`:

~~~nginx
proxy_cache_path /var/cache/nginx/assets
    levels=1:2
    keys_zone=assets_meta:20m
    max_size=1g
    inactive=30m
    use_temp_path=off;

server {
    listen 8080;
    server_name static.example.test;

    location /assets/ {
        proxy_cache assets_meta;
        proxy_cache_valid 200 10m;
        proxy_cache_lock on;

        proxy_pass http://127.0.0.1:3000;
        add_header X-Cache-Status $upstream_cache_status always;
    }
}
~~~

Giải thích từng phần:

| Thành phần | Vai trò |
| --- | --- |
| `/var/cache/nginx/assets` | Thư mục trên filesystem để lưu các mục cache; cần tồn tại và có quyền phù hợp. |
| `keys_zone=assets_meta:20m` | Dành 20 MB shared memory cho **khóa và metadata**; không phải 20 MB cho body. |
| `max_size=1g` | Giới hạn tổng kích thước cache trên đĩa ở mức mục tiêu, do cache manager điều tiết; không phải giới hạn RAM của zone. |
| `inactive=30m` | Mục cache không được truy cập trong khoảng thời gian này có thể bị loại bỏ, kể cả khi thời hạn freshness của mục chưa kết thúc. |
| `proxy_cache assets_meta` | Kích hoạt zone cache được đặt tên cho location. |
| `proxy_cache_valid 200 10m` | Đặt thời gian cache cho response mã 200 trong những trường hợp Nginx áp dụng quy tắc này, còn chịu các header và chính sách cache khác. |
| `proxy_cache_lock on` | Điều phối những request đồng thời tới cùng khóa cache khi cần tạo mục cache mới, nhằm giảm số lần cùng đi tới backend. |
| `$upstream_cache_status` | Biến log/header giúp quan sát các trạng thái như `HIT`, `MISS`, `BYPASS` hoặc `EXPIRED`. |

**Sơ đồ luồng cache:**

~~~mermaid
flowchart LR
    R["Request đến worker"] --> K{"Tra khóa\ntrong shared zone"}
    K -->|"Có mục cache dùng được"| D[("Đọc nội dung\ntrên đĩa")]
    D --> O["Response về client"]
    K -->|"MISS hoặc cần cập nhật"| B["Gọi upstream"]
    B --> S["Lưu mục cache nếu đủ điều kiện"]
    S --> K
    S --> O
~~~

Sơ đồ rút gọn luồng xử lý logic; thực tế có kiểm tra hạn dùng, chính sách HTTP, điều phối khóa và các trường hợp không cache.

Khi Nginx khởi động lại, **dữ liệu trên đĩa có thể vẫn còn** trong thư mục cache, nhưng zone shared memory mới không tự mang theo nội dung RAM từ tiến trình cũ. **Cache loader** có thể từng bước nạp lại metadata của dữ liệu cache đang tồn tại trên đĩa; **cache manager** quản lý việc loại bỏ dữ liệu theo chính sách. Vì vậy cần phân biệt “cache bị mất” với “chỉ mục cache đang được dựng lại”.

Trong hệ thống nhiều máy Nginx, mỗi máy thường có cache disk và shared memory riêng. Cùng tên `keys_zone` trên hai máy **không** khiến metadata hay tệp cache được chia sẻ qua mạng.

> Chỉ cache các nội dung phù hợp. Response cá nhân hóa, dữ liệu có cookie, nội dung xác thực hoặc thông tin nhạy cảm cần chính sách cache được kiểm tra kỹ; shared memory không tự giải quyết an toàn dữ liệu cache.

## 6. Shared memory trong nhóm upstream và cân bằng tải

Nginx có thể định nghĩa một nhóm backend:

~~~nginx
upstream api_pool {
    zone api_pool_state 128k;

    server 127.0.0.1:3000 max_fails=3 fail_timeout=10s;
    server 127.0.0.1:3001 max_fails=3 fail_timeout=10s;
}
~~~

Chỉ thị `zone api_pool_state 128k;` tạo vùng nhớ dùng chung dành cho cấu hình và trạng thái runtime của nhóm upstream. Nhờ zone, trạng thái thuộc nhóm upstream mà module hỗ trợ chia sẻ có thể được các worker cùng quan sát và cập nhật. Điều này đặc biệt liên quan đến thông tin về server/backend được chọn, giới hạn kết nối hoặc xử lý lỗi thụ động theo chính sách hiện có.

Với `max_fails=3 fail_timeout=10s`, Nginx theo dõi các lần kết nối/trao đổi không thành công theo quy tắc của upstream module trong một khoảng thời gian để cân nhắc tạm thời không chọn backend. **Cần đọc theo ngữ cảnh:** cách xác định một lần thất bại phụ thuộc `proxy_next_upstream` hoặc directive tương đương; `fail_timeout` còn có ý nghĩa đối với khoảng tạm thời coi backend là không khả dụng. Không nên suy luận rằng ba response HTTP bất kỳ đều luôn khiến Nginx đánh dấu server lỗi.

Một số điểm dễ nhầm:

- **Không khai báo `zone`:** nhiều trạng thái runtime của nhóm upstream có thể do từng worker nắm riêng. Khi đó worker A coi backend có vấn đề không nhất thiết khiến worker B lập tức có cùng cách nhìn.
- **Có khai báo `zone`:** thông tin được module chia sẻ nằm trong vùng chung của **cùng Nginx instance**. Tuy nhiên Nginx không có nghĩa vụ chia sẻ mọi loại trạng thái, mọi thuật toán hay mọi tính năng của mọi module.
- **`keepalive` trong upstream:** cache các kết nối upstream rỗi theo worker; ngay cả khi nhóm upstream có zone chung, socket keepalive rỗi không biến thành nhóm socket dùng chung giữa các worker.
- **Nhiều Nginx replica:** một zone có cùng tên trên hai máy hoặc hai container là hai vùng nhớ riêng biệt; trạng thái lỗi backend không tự đồng bộ liên máy.

Sự khác biệt giữa thông tin chung và thông tin riêng giải thích tại sao cần xem **cả các directive upstream lẫn kiến trúc triển khai** khi đánh giá hành vi cân bằng tải.

## 7. Shared session cache cho TLS/HTTPS

Khi Nginx kết thúc TLS cho nhiều client, cơ chế tái sử dụng phiên TLS có thể giảm chi phí bắt tay lặp lại. Một số thông tin phiên có thể được nhiều worker dùng chung bằng **shared SSL session cache**:

~~~nginx
server {
    listen 443 ssl;
    server_name secure.example.test;

    ssl_certificate /etc/nginx/certs/secure.example.test.crt;
    ssl_certificate_key /etc/nginx/certs/secure.example.test.key;

    ssl_session_cache shared:TLS_SESSIONS:10m;
    ssl_session_timeout 10m;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Ví dụ chỉ minh họa vị trí các chỉ thị; cần chứng chỉ thật, quyền truy cập khóa, DNS, chính sách TLS và cấu hình bảo mật phù hợp trước khi triển khai.

`shared:TLS_SESSIONS:10m` là một vùng cache dùng chung được đặt tên. Khi client kết nối lần đầu tới worker A rồi kết nối tiếp đến worker B, việc chia sẻ dữ liệu phiên phù hợp giúp cơ chế session resumption có thể hoạt động giữa các worker. Hành vi chính xác còn phụ thuộc phiên bản Nginx, thư viện TLS, TLS 1.2/TLS 1.3 và phương pháp resumption đang được sử dụng.

Không nên kết luận từ ví dụ rằng **toàn bộ TLS state** đều được chia sẻ. Trạng thái một kết nối TLS đang tồn tại vẫn do worker phục vụ kết nối đó quản lý. Shared session cache không phải nơi lưu mọi buffer HTTPS, cũng không thay thế quản lý chứng chỉ, private key hay chính sách bảo mật TLS.

Nếu Nginx chạy ở nhiều máy, `shared:TLS_SESSIONS` trên mỗi máy không tự tạo một cache phiên TLS toàn cụm.

## 8. Vòng đời shared memory: khởi động, reload và restart

Đọc đúng vòng đời zone rất quan trọng để tránh chẩn đoán sai.

### Khởi động

Khi khởi động, Nginx đọc cấu hình và thiết lập các zone cần thiết. Worker được tạo ra có thể truy cập những vùng nhớ chung đã được thiết lập. Dung lượng zone là tài nguyên hữu hạn, độc lập với phần lớn bộ nhớ riêng của worker.

### Reload mềm

Khi nạp lại cấu hình hợp lệ bằng `nginx -s reload` hoặc tín hiệu tương ứng, master có thể tạo worker mới và cho worker cũ hoàn tất các kết nối đang xử lý. Với zone tương thích và được tái sử dụng trong cùng master, một số trạng thái chung có thể được giữ qua reload.

Tuy nhiên, **không mặc định mọi dữ liệu trong mọi zone đều tồn tại sau mọi lần reload**. Thay đổi tên zone, kích thước, module/cấu hình liên quan hoặc hành vi triển khai có thể khiến tài nguyên được khởi tạo lại hay gây lỗi cấu hình. Cần kiểm tra log và hành vi của module tương ứng.

### Dừng hẳn rồi khởi động lại

Khi tiến trình Nginx cũ kết thúc hoàn toàn và instance mới bắt đầu, bộ nhớ chia sẻ của instance trước **không phải kho lưu trữ bền vững**. Các bộ đếm rate limit, trạng thái upstream và metadata chỉ nằm trong RAM có thể bắt đầu lại từ trạng thái mới. Đối với proxy cache trên đĩa, tệp cache có thể vẫn tồn tại và được nạp chỉ mục lại.

### Mở rộng nhiều instance/container

~~~mermaid
flowchart TB
    LB["Load balancer / CDN"]
    LB --> N1["Nginx instance A"]
    LB --> N2["Nginx instance B"]
    N1 --> ZA[("Shared zone A\nWorker A1, A2 cùng dùng")]
    N2 --> ZB[("Shared zone B\nWorker B1, B2 cùng dùng")]
~~~

Các worker của instance A có thể dùng chung zone A; worker của instance B dùng zone B. **Không có cạnh nối đồng bộ mặc định giữa zone A và B.** Nếu yêu cầu hạn mức toàn hệ thống, phải thiết kế tầng điều phối chung như API gateway tập trung, giải pháp giới hạn phân tán hoặc dịch vụ trạng thái ngoài Nginx. Shared memory zone chỉ giải quyết chia sẻ **trong phạm vi instance Nginx được cấu hình**, không phải consistency trên toàn cụm.

## 9. Bài thực hành: quan sát các zone trong một reverse proxy

Ví dụ cấu hình tích hợp sau kết hợp ba nhu cầu: giới hạn request theo IP, lưu metadata cache và phối hợp trạng thái của nhóm backend. Có thể dùng như **mẫu học tập** sau khi chỉnh các đường dẫn và chuẩn bị ứng dụng backend.

~~~nginx
worker_processes 2;

events {
    worker_connections 1024;
}

http {
    # Trạng thái rate limit và giới hạn request đồng thời.
    limit_req_zone $binary_remote_addr zone=per_ip_rate:10m rate=5r/s;
    limit_conn_zone $binary_remote_addr zone=per_ip_active:10m;

    # Trạng thái nhóm backend được các worker chia sẻ.
    upstream app_pool {
        zone app_pool_state 128k;
        server 127.0.0.1:3000 max_fails=2 fail_timeout=10s;
        server 127.0.0.1:3001 max_fails=2 fail_timeout=10s;
    }

    # Nội dung cache nằm trên đĩa; metadata nằm trong zone.
    proxy_cache_path /var/cache/nginx/lesson
        levels=1:2
        keys_zone=lesson_cache:20m
        max_size=512m
        inactive=10m
        use_temp_path=off;

    log_format shared_state
        'pid=$pid client=$remote_addr host=$host '
        'status=$status upstream=$upstream_addr '
        'limit=$limit_req_status cache=$upstream_cache_status '
        'request_time=$request_time upstream_time=$upstream_response_time';

    server {
        listen 8080;
        server_name lab.example.test;

        access_log /var/log/nginx/shared_state.log shared_state;

        location /api/ {
            limit_req zone=per_ip_rate burst=5 nodelay;
            limit_req_status 429;
            limit_conn per_ip_active 20;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://app_pool;
        }

        location /assets/ {
            proxy_cache lesson_cache;
            proxy_cache_valid 200 10m;
            proxy_cache_lock on;
            add_header X-Cache-Status $upstream_cache_status always;

            proxy_pass http://app_pool;
        }
    }
}
~~~

**Điều kiện để thử:** Nginx có các module HTTP tương ứng; hai ứng dụng backend đang lắng nghe ở cổng 3000 và 3001; thư mục cache/log tồn tại và tiến trình Nginx có quyền ghi; cấu hình thử nghiệm được đặt đúng ngữ cảnh và không xung đột với cấu hình hiện hành. Các địa chỉ backend `127.0.0.1` là địa chỉ cục bộ của **môi trường chạy Nginx**; nếu Nginx chạy trong container riêng, chúng thường không trỏ đến container backend. Ví dụ chưa cấu hình HTTPS và chưa có chính sách cache cho dữ liệu người dùng, nên chỉ phù hợp môi trường lab với tài nguyên `/assets/` được phép cache công khai.

### Bước 1: Kiểm tra cấu hình

~~~bash
nginx -t
~~~

Nếu cấu hình hợp lệ và bạn đang quản lý đúng instance, có thể nạp lại:

~~~bash
nginx -s reload
~~~

Không thay thế cấu hình production bằng toàn bộ ví dụ này; hãy tích hợp các đoạn phù hợp với hệ thống đang có.

### Bước 2: Gửi request có hostname rõ ràng

Khi thử từ máy có thể truy cập Nginx qua `127.0.0.1:8080`:

~~~bash
curl -i --resolve lab.example.test:8080:127.0.0.1 \
  http://lab.example.test:8080/api/health

curl -i --resolve lab.example.test:8080:127.0.0.1 \
  http://lab.example.test:8080/assets/logo.png
~~~

`--resolve` cho phép chọn IP kết nối và vẫn giữ hostname của HTTP request. Các đường dẫn `/api/health`, `/assets/logo.png` chỉ hoạt động nếu backend cung cấp chúng.

### Bước 3: Quan sát sự khác nhau trong log

Mở access log đã cấu hình, quan sát các trường:

| Trường log | Giúp trả lời câu hỏi |
| --- | --- |
| `pid` | Worker nào đã xử lý request? |
| `client` | IP nào được ghi nhận để làm khóa `$binary_remote_addr`? |
| `limit` | Rate limit đã cho phép, trì hoãn hay từ chối request? |
| `cache` | Mục cache là `MISS`, `HIT` hay trạng thái khác? |
| `upstream` | Backend nào đã được liên hệ? |
| `request_time` / `upstream_time` | Thời gian xử lý request và trao đổi với backend khác nhau thế nào? |

Gửi nhiều request liên tiếp và quan sát các request được các PID khác nhau xử lý. Nếu tốc độ vượt chính sách, trạng thái giới hạn được áp dụng trên **cùng khóa client trong zone dùng chung**, thay vì bắt đầu lại với mỗi PID. Kết quả cụ thể phụ thuộc phân phối kết nối, tốc độ gửi request, burst và hành vi của backend; không phải mỗi lần thử đều có đủ PID khác nhau hoặc ngay lập tức xuất hiện `429`.

Với cache, request đầu tiên cho một tài nguyên đủ điều kiện có thể là `MISS`, các request sau có thể là `HIT` dù được worker khác xử lý. Trường hợp backend gửi header cấm cache hoặc response không đủ điều kiện, không nên mong đợi `HIT`.

### Bước 4: Phân biệt reload với restart

Trong môi trường thử nghiệm, sau khi đã tạo request để hình thành state, thực hiện reload hợp lệ rồi quan sát lại log. Những zone tương thích có thể được tái sử dụng. Sau khi dừng hẳn Nginx và khởi động mới, bộ đếm trong RAM có thể bắt đầu lại; metadata cache có thể cần được nạp từ các tệp còn trên đĩa.

Đừng dùng một request duy nhất để khẳng định toàn bộ shared memory đã được giữ hay mất. Hãy xem hành vi trong một khoảng thời gian và phân biệt **bộ đếm trong RAM**, **chỉ mục cache**, **dữ liệu cache trên đĩa**.

## 10. Giám sát dung lượng và xử lý lỗi

Shared memory zone có kích thước giới hạn. Nếu số lượng khóa cần theo dõi quá lớn hoặc một module cần nhiều metadata hơn dung lượng được cấp, Nginx có thể không thêm được dữ liệu mới, từ chối một số request hay ghi lỗi/cảnh báo tùy module và tình huống.

| Triệu chứng | Khả năng liên quan | Hướng kiểm tra |
| --- | --- | --- |
| Lỗi khi khởi động/nạp lại liên quan zone | Zone không đủ lớn cho cấu hình, tên/định nghĩa không phù hợp, hoặc tài nguyên không cấp được | Kiểm tra thông báo `nginx -t` và error log, tên zone, dung lượng, directive tương ứng. |
| Rate limit trả `429` nhiều hơn dự kiến | Khóa IP sai vì đang thấy IP của CDN/proxy; ngưỡng hoặc burst quá thấp | Xem `$remote_addr`, chuỗi proxy tin cậy, cấu hình `limit_req_zone` và `limit_req`. |
| Tốc độ giới hạn tăng sau khi thêm replica | Mỗi Nginx instance có zone riêng | Xác nhận số instance và điểm áp dụng hạn mức; cân nhắc điều phối tập trung nếu cần giới hạn toàn cụm. |
| Cache `MISS` liên tục | Response không đủ điều kiện cache; khóa thay đổi; zone hoặc nội dung cache không còn | Kiểm tra cache headers, `proxy_cache_key`, quyền đĩa, thời hạn và error log. |
| Tưởng mất toàn bộ cache sau restart | Shared metadata RAM khởi tạo lại, loader cần thời gian; hoặc cache path không còn | Kiểm tra dữ liệu trên đĩa, đường dẫn cache và quá trình nạp chỉ mục. |
| Worker vẫn giữ các kết nối upstream riêng | Kết nối keepalive là tài nguyên cục bộ của worker | Kiểm tra cấu hình keepalive, log kết nối và phân phối request; không dùng shared zone như kho socket chung. |
| Trạng thái backend khác nhau giữa các instance | `upstream zone` chỉ chia sẻ trong một instance | Xác định ranh giới tiến trình, container, VM và mô hình load balancing bên ngoài. |

### Nguyên tắc cấp phát dung lượng

Không có một quy tắc “cứ N worker thì nhân dung lượng zone lên N lần”. Zone dùng chung được cấp theo **nhu cầu lưu dữ liệu** của module và số lượng khóa/đối tượng, không phải số worker nhân dung lượng. Cần:

1. Ước tính số IP, token, khóa cache hoặc backend được quản lý, cùng tốc độ tăng số khóa mới.
2. Dùng tài liệu của module và phiên bản Nginx đang chạy để chọn dung lượng ban đầu; các module có mức tiêu thụ trên mỗi mục khác nhau.
3. Theo dõi error log, tỷ lệ cache hit/miss, phản hồi bị giới hạn, mức dùng đĩa và hiệu năng khi tải thay đổi.
4. Thay đổi kích thước trong môi trường thử nghiệm, xác minh khả năng reload và tính liên tục của state trước khi áp dụng cho môi trường có lưu lượng thực.

Tăng shared memory **không thay thế** thiết kế cache key, hạn mức đúng đối tượng hoặc một kiến trúc phân tán phù hợp.

## 11. Câu hỏi kiểm tra

**Câu 1.** Có bốn worker và `limit_req_zone` đặt cùng tên zone cho một IP. Mỗi worker có được phép xem IP đó như một client hoàn toàn mới để áp dụng quota riêng không?

**Câu 2.** Nginx khai báo `keys_zone=product_meta:20m`. Có thể kết luận response body của tất cả sản phẩm được lưu trọn trong 20 MB shared memory không?

**Câu 3.** Khi bật `zone` trong một upstream, liệu các kết nối keepalive rỗi tới backend có trở thành kết nối dùng chung giữa mọi worker không?

**Câu 4.** Một hệ thống có ba container Nginx, mỗi container có `limit_req_zone ... zone=api:10m`. Vì sao một IP có thể gửi tổng số request lớn hơn hạn mức của một container?

**Câu 5.** Khi Nginx restart hoàn toàn, cache trên đĩa vẫn còn nhưng tỷ lệ `MISS` tăng trong một thời gian. Hiện tượng này có mâu thuẫn với vai trò của shared memory không?

**Đáp án gợi ý:**

1. **Không.** Cùng một zone và khóa nghĩa là các worker chia sẻ trạng thái hạn mức trong instance Nginx đó.
2. **Không.** `keys_zone` quản lý khóa và metadata; nội dung proxy cache thường được lưu trên filesystem theo `proxy_cache_path`.
3. **Không.** Bộ đệm các kết nối keepalive upstream vẫn thuộc từng worker.
4. Vì mỗi container là một instance Nginx với vùng nhớ độc lập; tên zone giống nhau không tạo đồng bộ xuyên container.
5. **Không.** Metadata RAM cần được khởi tạo/nạp lại, còn tệp cache có thể tồn tại trên đĩa.

Shared memory là cơ chế phối hợp **có chủ đích** cho một số trạng thái chung giữa các worker Nginx. Khi đọc cấu hình, hãy hỏi ba điều: **module đang chia sẻ loại dữ liệu gì, zone nằm trong phạm vi tiến trình/instance nào, và dữ liệu cần tồn tại trong RAM hay bền vững trên đĩa?** Trả lời được ba câu hỏi này sẽ giúp thiết kế reverse proxy nhất quán và chẩn đoán chính xác hơn các vấn đề liên quan đến rate limiting, cân bằng tải, cache và TLS.
