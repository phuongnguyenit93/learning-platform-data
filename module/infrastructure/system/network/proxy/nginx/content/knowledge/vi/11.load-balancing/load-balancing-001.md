# Nhóm upstream và cách phân phối yêu cầu giữa nhiều máy chủ

## 1. Bài toán: một URL, nhiều máy chủ ứng dụng

Giả sử website công khai tại `https://shop.example.test` có ba máy chủ ứng dụng xử lý cùng một API:

```text
                    Client
                      │
                      │ HTTPS
                      ▼
                 Nginx :443
                 Reverse proxy
                      │
          ┌───────────┼───────────┐
          ▼           ▼           ▼
      Backend A   Backend B   Backend C
      :3000       :3000       :3000
```

Người dùng chỉ biết một tên miền. Nginx chịu trách nhiệm nhận request, chọn một backend phù hợp, gửi request và trả response. **Cân bằng tải (load balancing)** giúp sử dụng nhiều máy chủ ứng dụng thay vì đưa mọi lưu lượng vào một máy duy nhất. Nhóm những backend có thể nhận request được mô tả bằng khối **`upstream`** trong cấu hình Nginx HTTP.

Bài thuộc chương **Cân bằng tải** của module `NETWORK_PROXY_NGINX`. Module tập trung thực hành Nginx làm web server/reverse proxy với virtual host, `location`, `upstream`, TLS/HTTPS và những tính năng mở rộng như cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi backend. Trong bài này, trọng tâm là **cách Nginx biểu diễn một nhóm backend và quyết định chuyển request đến thành viên nào**; các kỹ thuật tối ưu nâng cao sẽ được liên hệ ở mức cần thiết để dùng đúng cơ chế nền tảng.

Một số mục tiêu có thể đạt được khi nhiều backend cùng phục vụ một ứng dụng:

- **Phân phối lưu lượng:** giảm tải dồn vào một instance, tận dụng tài nguyên CPU/RAM của nhiều máy.
- **Khả năng mở rộng:** bổ sung backend khi nhu cầu tăng, đồng thời cân nhắc năng lực thực tế và cơ chế khám phá dịch vụ.
- **Khả năng chịu lỗi:** khi một backend gặp lỗi, Nginx có thể thử hoặc chọn backend khác trong những điều kiện cho phép.
- **Triển khai linh hoạt:** chuyển dần lưu lượng hoặc giữ một backend dự phòng.
- **Quan sát vận hành:** log máy chủ upstream nhận request, status và độ trễ để điều tra sự cố.

Tuy nhiên, một nhóm `upstream` **không tự bảo đảm hệ thống luôn sẵn sàng**. Backend có thể dùng chung cơ sở dữ liệu bị lỗi, trạng thái session có thể chỉ nằm trong RAM một máy, hoặc mạng giữa Nginx và tất cả backend có thể đứt. Cân bằng tải là một phần của kiến trúc độ tin cậy, không thay thế thiết kế ứng dụng và giám sát.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa nhóm `upstream` và kết nối nhóm đó với `proxy_pass`.
2. Phân biệt backend, proxy, request, kết nối và thuật toán chọn thành viên.
3. Giải thích **weighted round-robin** mặc định và các phương án `least_conn`, `ip_hash`, `hash`.
4. Hiểu tham số `weight`, `backup`, `down`, `max_fails` và `fail_timeout` ở mức thực hành.
5. Phân biệt loại bỏ backend tạm thời, thử lại request và health check chủ động.
6. Tạo lab Nginx với các backend giả lập, gửi nhiều request bằng `curl` và quan sát kết quả.
7. Tránh hiểu nhầm khi có upstream keepalive, session, CDN/proxy trước Nginx và nhiều worker.
8. Dùng `$upstream_addr`, `$upstream_status` và `$upstream_response_time` để chẩn đoán.

## 2. Upstream là gì? Phân biệt với location và proxy_pass

Trong ngữ cảnh HTTP của Nginx, `upstream` **đặt tên cho một nhóm máy chủ có thể nhận request**. Một khối `server` ứng dụng chọn backend và có thể thêm tham số cho từng thành viên.

Ví dụ cơ bản:

```nginx
# Nằm trong ngữ cảnh http:
upstream app_pool {
    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
    server 10.0.0.13:3000;
}

server {
    listen 80;
    server_name shop.example.test;

    location /api/ {
        proxy_pass http://app_pool;
        proxy_set_header Host $host;
    }
}
```

Các địa chỉ `10.0.0.11`, `10.0.0.12` và `10.0.0.13` là **địa chỉ minh họa**, chỉ dùng được nếu bạn có backend thật lắng nghe các cổng tương ứng.

Ba thành phần có nhiệm vụ khác nhau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| `server` phía ngoài | Virtual host Nginx nhận request từ client | `listen 80; server_name shop.example.test;` |
| `location` | Chọn cách xử lý theo URI | `location /api/ { ... }` |
| `upstream` | Nhóm backend có thể được chọn | `upstream app_pool { server ...; }` |
| `proxy_pass` | Gửi HTTP request đến đích hoặc nhóm upstream | `proxy_pass http://app_pool;` |

Một request `GET /api/orders` trước hết đi vào `server` Nginx, rồi vào `location /api/`, sau đó module proxy dùng nhóm `app_pool` để chọn backend.

**Không nhầm hai từ khóa `server`:** `server { ... }` ở ngữ cảnh `http` là virtual server đón request; còn `server 10.0.0.11:3000;` bên trong `upstream` khai báo **một thành viên backend**. Chúng có ý nghĩa và ngữ cảnh khác nhau.

Một backend có thể nằm trên máy khác, trong container hoặc cùng máy ở một cổng riêng. Điều kiện là từ nơi chạy Nginx, địa chỉ/cổng backend phải truy cập được bằng giao thức mà `proxy_pass` sử dụng.

### Có bắt buộc khai báo upstream không?

Không. Với một backend đơn lẻ:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
```

Nginx có thể proxy trực tiếp, không cần nhóm được đặt tên. `upstream` trở nên hữu ích khi có **nhiều backend**, muốn khai báo thuật toán phân phối, trọng số, kết nối dùng lại, tham số lỗi hoặc muốn tách danh sách backend khỏi cấu hình `location`.

### Phân biệt URI với tên nhóm

```nginx
location /api/ {
    proxy_pass http://app_pool;
}
```

Dạng trên **không có URI** sau địa chỉ, thường chuyển đường dẫn `/api/orders` nguyên dạng đến backend khi không có rewrite.

Trong khi đó:

```nginx
location /api/ {
    proxy_pass http://app_pool/;
}
```

có phần URI `/` sau tên nhóm; với prefix location thông thường, Nginx thay `/api/` bằng `/`, khiến backend nhận `/orders`. **Việc thay URI và thuật toán chọn backend là hai quyết định độc lập.** Cân bằng tải đúng nhưng gửi sai path vẫn có thể khiến tất cả backend trả 404.

## 3. Weighted round-robin: cơ chế phân phối mặc định

Khi khai báo nhiều thành viên mà không chỉ định thuật toán khác, Nginx HTTP upstream thường sử dụng **weighted round-robin**. Nếu không có `weight` riêng, trọng số mặc định của các thành viên thông thường là **1**.

```nginx
upstream app_pool {
    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
    server 10.0.0.13:3000;
}
```

Trong điều kiện các backend đều đủ điều kiện nhận request, thuật toán phân phối lượng request xấp xỉ đồng đều theo số lượt chọn qua thời gian.

```text
Minh họa luồng chọn, không phải lịch chạy được bảo đảm:

Request 1 ──> A
Request 2 ──> B
Request 3 ──> C
Request 4 ──> A
Request 5 ──> B
Request 6 ──> C
...
```

**Đây là sơ đồ minh họa**. Thứ tự và số lượt quan sát thực tế có thể khác khi Nginx có nhiều worker, thay đổi trạng thái backend, retry, kết nối đang diễn ra, cấu hình trọng số hoặc các điều kiện vận hành khác. Không lấy một chuỗi vài request làm bằng chứng rằng thuật toán phải luôn chọn A → B → C chính xác.

### 3.1. Trọng số bằng weight

Ví dụ backend A mạnh hơn backend B:

```nginx
upstream app_pool {
    server 10.0.0.11:3000 weight=3;
    server 10.0.0.12:3000 weight=1;
}
```

Trong điều kiện bình thường, Nginx hướng tới tỷ lệ chọn gần **3:1**: khoảng 75% lượt chọn vào A, 25% vào B trên nhiều request. Trọng số không phải giới hạn CPU, không đo công suất máy theo thời gian thực và không bảo đảm tỷ lệ chính xác trên mẫu nhỏ.

| Backend | Trọng số | Tỷ phần lý thuyết khi ổn định |
|---|---:|---:|
| A | 3 | 3 / (3 + 1) = 75% |
| B | 1 | 1 / (3 + 1) = 25% |

Khi thay `weight=3` thành `weight=5`, tỷ lệ lý thuyết mới là 5:1. Đây là **trọng số tương đối**, không phải số request tối đa hoặc “5 request đồng thời”.

### 3.2. Khi nào nên dùng trọng số khác nhau?

Một backend có thể có nhiều CPU/RAM hơn, hoặc bạn muốn chuyển một phần lưu lượng sang nhóm máy mới. Nhưng `weight` chỉ là tín hiệu lựa chọn; nó không đo chính xác độ trễ hay độ khỏe của từng backend. Cần đối chiếu throughput, thời gian xử lý, tỷ lệ lỗi và tài nguyên backend trước khi tăng trọng số.

Với hệ thống có endpoint rất khác nhau về chi phí (ví dụ request đọc nhẹ và request báo cáo nặng), chia cùng số lượng request **không đồng nghĩa chia cùng khối lượng công việc**. Có thể cần thuật toán khác hoặc tách nhóm upstream theo loại traffic.

## 4. least_conn: ưu tiên máy có ít kết nối hoạt động hơn

Nginx hỗ trợ `least_conn` trong nhóm upstream để lựa chọn dựa trên số **kết nối đang hoạt động** tới mỗi backend, có xét trọng số khi cấu hình.

```nginx
upstream app_pool {
    least_conn;

    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
    server 10.0.0.13:3000;
}
```

Ý tưởng: nếu A đang có nhiều kết nối hoạt động hơn B, B có thể được ưu tiên cho một request/kết nối upstream mới. Khi số kết nối có tính ngang nhau theo thuật toán, các tiêu chí round-robin có thể tham gia chọn thành viên.

```text
Thời điểm chọn (minh họa):
A: 10 kết nối hoạt động
B:  4 kết nối hoạt động
C:  7 kết nối hoạt động

Request mới -> ưu tiên B
```

**Không đồng nhất “số kết nối” với “số request cần xử lý” hoặc CPU đang sử dụng.** Một request có thể tốn CPU nhiều dù kết nối ngắn, trong khi một kết nối WebSocket có thể tồn tại lâu nhưng dùng CPU không nhiều. `least_conn` quan sát tải dưới góc độ kết nối, chứ không phải hàng đợi tác vụ hay mức dùng RAM.

### Khi nào least_conn có ích?

- Request hoặc kết nối đến backend có thời gian xử lý chênh lệch lớn.
- Backend có nhiều kết nối kéo dài.
- Muốn tránh đổ thêm kết nối vào backend đang có nhiều kết nối mở.

Tuy nhiên, nếu backend giới hạn tài nguyên theo *request*, hoặc có nhiều loại workload, cần đo kết quả thực tế. Không có thuật toán duy nhất tốt nhất cho mọi ứng dụng.

### least_conn với weight

```nginx
upstream app_pool {
    least_conn;
    server 10.0.0.11:3000 weight=3;
    server 10.0.0.12:3000 weight=1;
}
```

Trọng số làm thay đổi cách thuật toán so sánh và lựa chọn. Không nên diễn giải đơn giản rằng backend A luôn được chọn 3 trong mỗi 4 request như weighted round-robin; thuật toán còn xét **kết nối hoạt động ở thời điểm chọn**.

## 5. ip_hash: giữ sự gắn kết dựa trên địa chỉ client

`ip_hash` chọn backend dựa trên địa chỉ IP mà Nginx coi là client:

```nginx
upstream app_pool {
    ip_hash;

    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
}
```

Mục tiêu thường là để request của cùng một client được chọn **cùng backend trong điều kiện nhóm ổn định**. Cách này có thể hữu ích cho ứng dụng cũ còn lưu session trong bộ nhớ của từng instance, nhưng cần nhận rõ hạn chế.

### 5.1. IP không phải định danh phiên

- Nhiều người dùng có thể cùng một IP công khai do NAT, mạng công ty hoặc nhà mạng.
- Một người dùng có thể đổi IP khi chuyển mạng Wi-Fi/di động hoặc khi đi qua nhiều lối ra.
- Nginx nằm sau CDN/load balancer có thể chỉ thấy IP của **proxy phía trước**.
- Khi backend bị loại bỏ, thêm/bớt thành viên hoặc topology đổi, mapping có thể thay đổi.

Vì vậy, `ip_hash` **không bảo đảm session bền vững tuyệt đối**, và có thể phân phối lệch nếu nhiều client bị gom dưới cùng địa chỉ.

### 5.2. Khi ở sau một proxy khác

Nếu Nginx nhận mọi kết nối từ một load balancer tại `10.0.0.5`, Nginx có thể thấy `$remote_addr=10.0.0.5` cho nhiều người dùng. Dùng `ip_hash` trong tình huống đó có thể khiến lưu lượng tập trung không mong muốn.

Muốn xác định IP logic của client, cần thiết kế **trusted proxy** và Real IP module chính xác. Không đơn thuần tin `X-Forwarded-For` mà client tự gửi; hành vi lựa chọn backend có thể bị thao túng nếu nguồn IP không tin cậy.

### 5.3. Phương án kiến trúc tốt hơn cho session

Với ứng dụng có thể thay đổi, ưu tiên lưu session trong kho dùng chung hoặc thiết kế dịch vụ stateless, để request đến bất kỳ backend khỏe nào cũng được xử lý đúng. Nếu yêu cầu sticky session thực sự, cần xem kỹ cơ chế session affinity phù hợp với sản phẩm/phiên bản Nginx và thiết kế failover; `ip_hash` chỉ là một phương án dựa IP.

## 6. hash: ánh xạ request theo một khóa

`hash` cho phép chọn backend bằng giá trị của một biểu thức khóa, thay vì chỉ dựa IP:

```nginx
upstream cache_pool {
    hash $request_uri consistent;

    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
    server 10.0.0.13:3000;
}
```

Trong ví dụ, URI gốc của request là khóa. Hai request có cùng giá trị khóa có xu hướng được chọn về cùng backend khi nhóm còn nguyên trạng và thành viên đủ điều kiện. Từ khóa `consistent` sử dụng một biến thể **consistent hashing** nhằm giảm số khóa bị ánh xạ lại khi cấu trúc nhóm thay đổi, so với cách băm theo tập máy đơn giản.

```text
Khóa /catalog/items/42 -> hash -> Backend B
Khóa /catalog/items/43 -> hash -> Backend A
Khóa /catalog/items/42 -> hash -> Backend B
```

Đây chỉ là sơ đồ khái niệm, không phải kết quả tính hash của Nginx trên IP minh họa.

### Chọn khóa hash đúng bài toán

| Khóa | Tác dụng và rủi ro |
|---|---|
| `$request_uri` | Cùng URI gốc thường cùng backend; query thay đổi có thể tạo khóa khác |
| `$uri` | Dựa trên URI hiện tại; rewrite/internal redirect có thể ảnh hưởng |
| `$host$uri` | Kết hợp host và URI; cần phân biệt các tên miền |
| `$cookie_session` | Có thể tạo affinity theo session cookie khi giá trị hiện diện và được kiểm soát |

**Không dùng khóa có cardinality hoặc phân phối kém mà không đo lường.** Ví dụ nếu mọi request có cùng URI `/api/search` và hash chỉ theo `$uri`, chúng có thể bị dồn vào một backend; còn khi có query ngẫu nhiên thì phân phối có thể khác rất nhiều.

Một cookie do client tự tạo không đương nhiên là session hợp lệ. Nếu dùng để tạo affinity, cần tránh khóa rỗng hoặc có thể bị thao túng dẫn đến điểm nóng. Hash không thay thế authentication, kiểm tra session hay thiết kế HA.

## 7. So sánh các cách phân phối request

| Phương thức | Tham số trong upstream | Quy tắc chính | Thường phù hợp khi |
|---|---|---|---|
| Weighted round-robin (mặc định) | `server ... weight=N;` | Phân phối theo trọng số tương đối | Các backend tương đối giống nhau, request không quá lệch chi phí |
| Least connections | `least_conn;` | Xem số kết nối hoạt động và trọng số | Có kết nối dài hoặc thời lượng xử lý chênh lệch |
| IP hash | `ip_hash;` | Dựa IP client mà Nginx dùng | Cần affinity theo IP, hiểu rõ NAT/proxy |
| Generic hash | `hash <key> [consistent];` | Dựa khóa request, có thể dùng consistent hash | Muốn cùng khóa hướng tới cùng backend, ví dụ cache affinity |

Chỉ nên cấu hình **một cơ chế lựa chọn chính** phù hợp cho một upstream group. Không ghép `least_conn` và `ip_hash` trong cùng nhóm với kỳ vọng cả hai cùng điều khiển; cú pháp/module có những hạn chế kết hợp.

Các thuật toán tùy chọn hoặc nâng cao như random, chọn theo thời gian phản hồi hoặc stickiness theo cookie có thể phụ thuộc **phiên bản, module hoặc phiên bản thương mại**. Khi dùng cần kiểm tra Nginx thực tế có hỗ trợ, thay vì giả định mọi tính năng đều có sẵn trong bản open-source.

### Cân bằng tải dựa trên request hay connection?

Trong HTTP reverse proxy thông thường, Nginx chọn upstream peer khi bắt đầu xử lý yêu cầu cần proxy. Một request có thể dùng lại kết nối upstream đang giữ bằng keepalive; **kết nối vật lý và HTTP request không phải cùng một đơn vị**. Vì vậy:

- Không dùng số TCP connection duy nhất để suy ra chính xác số HTTP request đã phân phối.
- Không cho rằng một kết nối từ trình duyệt qua Nginx phải gắn cố định với một backend.
- Một request streaming/WebSocket có thể giữ kết nối lâu; request HTTP ngắn có thể hoàn tất rất nhanh.
- HTTP/2 phía client có thể có nhiều stream trên một kết nối; điều đó không bắt buộc mọi request đi cùng backend.

## 8. Các tham số của thành viên upstream

Trong mỗi nhóm, các dòng `server` có thể có tham số điều khiển lựa chọn, lỗi và dự phòng:

```nginx
upstream app_pool {
    server 10.0.0.11:3000 weight=3 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:3000 weight=1 max_fails=2 fail_timeout=10s;
    server 10.0.0.13:3000 backup;
}
```

| Tham số | Ý nghĩa cơ bản | Điều cần tránh hiểu nhầm |
|---|---|---|
| `weight=N` | Trọng số tương đối khi chọn backend | Không phải số request tối đa hay giới hạn CPU |
| `max_fails=N` | Số lần thử không thành công được tính trong khoảng quan sát để có thể tạm xem server không khả dụng | Không đếm mọi status HTTP là lỗi theo cùng một quy tắc |
| `fail_timeout=10s` | Khoảng quan sát thất bại và khoảng tạm thời tránh server theo cơ chế passive | Không phải thời gian request timeout hay thời gian kiểm tra health chủ động |
| `backup` | Đánh dấu backend dự phòng để dùng khi các backend chính không khả dụng | Không đồng nghĩa luôn dùng một tỷ lệ request cố định |
| `down` | Đánh dấu thành viên không được chọn để phục vụ | Không tự khôi phục theo active health check |
| `max_conns=N` | Giới hạn kết nối hoạt động đến thành viên theo cơ chế/module hỗ trợ | Không tự là giới hạn request/giây hay tổng số socket tuyệt đối trong mọi cấu hình |

Một số tham số có hạn chế kết hợp với những thuật toán như `ip_hash`/`hash`; phải kiểm tra cú pháp được phiên bản Nginx cụ thể chấp nhận. Không kết hợp tùy tiện mọi tùy chọn chỉ vì mỗi dòng riêng lẻ trông hợp lệ.

### 8.1. Backup không phải một “máy mạnh thêm”

Nếu backend C là `backup`, Nginx ưu tiên các backend chính A/B trong điều kiện chúng còn được coi là khả dụng. Khi nhóm chính không phục vụ, C có thể nhận request theo quy tắc backup. Cần kiểm tra quy tắc failover và năng lực C: nếu C chỉ đủ phục vụ một phần tải, backup không giúp hệ thống giữ nguyên hiệu năng trong mọi trường hợp.

### 8.2. Down giúp loại khỏi phân phối một cách tường minh

```nginx
upstream app_pool {
    server 10.0.0.11:3000;
    server 10.0.0.12:3000 down;
}
```

Trong ví dụ, B không được chọn theo cấu hình hiện tại. Dạng này có thể dùng trong thao tác có kiểm soát, nhưng **không phải một quy trình drain kết nối hoàn chỉnh**: các kết nối/request đã chạy và các phiên dài cần chính sách xử lý riêng.

Không sửa cấu hình production để đánh dấu `down` mà chưa có kế hoạch kiểm soát thay đổi và đánh giá năng lực các máy còn lại.

## 9. Passive health check: Nginx biết backend lỗi như thế nào?

Trong nhiều cấu hình Nginx HTTP upstream open-source phổ biến, cơ chế cơ bản là **phát hiện lỗi thụ động (passive)**. Nginx nhận biết từ những lần thử kết nối/gửi request/nhận response thật và dùng quy tắc `max_fails`/`fail_timeout` để tạm tránh một peer.

Ví dụ:

```nginx
upstream app_pool {
    server 10.0.0.11:3000 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:3000 max_fails=2 fail_timeout=10s;
}
```

Ý nghĩa khái niệm: nếu một backend có đủ số lần thử được xem là không thành công trong khoảng quan sát, Nginx có thể tạm không chọn backend đó trong thời gian `fail_timeout`, sau đó thử dùng lại theo cơ chế passive.

**Không phải mọi HTTP status 4xx/5xx đều mặc nhiên khiến peer bị đánh dấu lỗi.** Những loại thử nào được tính là không thành công có quan hệ với `proxy_next_upstream`; ví dụ lỗi kết nối và timeout được xử lý khác với HTTP 404. Không nên dựa vào một response 404 nghiệp vụ để suy rằng Nginx sẽ tự loại backend.

### 9.1. Một thành viên là trường hợp đặc biệt

Đối với nhóm chỉ có một backend, Nginx có quy tắc đặc biệt: các tham số `max_fails` và `fail_timeout` của server đó không hoạt động như trong một nhóm nhiều peer; server đơn lẻ không được loại hẳn khỏi việc chọn theo cùng cách. Vì không còn peer khác, “tự động chuyển qua máy khác” không thể xảy ra.

Muốn có failover thực sự cần **ít nhất một đích thay thế khả dụng**, đồng thời chuẩn bị dữ liệu và session để nó xử lý được request.

### 9.2. Active health check khác passive health check

**Active health check** là việc proxy chủ động gọi endpoint như `/healthz` theo lịch ngay cả khi không có request người dùng, rồi dùng kết quả để đánh giá trạng thái backend. Đây là khả năng cần phân biệt với passive health check từ traffic thật.

Trong nhiều bản Nginx open-source mặc định, việc chỉ viết:

```nginx
location = /healthz {
    return 200 "ok\n";
}
```

**không tự kích hoạt** một bộ kiểm tra sức khỏe chủ động cho nhóm `upstream`. Một số tính năng active health check có trong NGINX Plus hoặc module/giải pháp khác tùy cách triển khai. Không ghi rằng cấu hình `max_fails`/`fail_timeout` sẽ tự đi ping `/healthz`.

Endpoint health vẫn hữu ích cho load balancer tầng ngoài, Kubernetes/probe hoặc hệ thống giám sát được cấu hình riêng.

### 9.3. Zone và trạng thái upstream trong nhiều worker

Một số trạng thái hoạt động và thống kê cân bằng tải có thể cần được chia sẻ giữa các Nginx worker. Directive `zone` trong upstream cung cấp vùng bộ nhớ chia sẻ để lưu trạng thái/cấu hình runtime của nhóm theo chức năng được hỗ trợ:

```nginx
upstream app_pool {
    zone app_pool 64k;

    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
}
```

`zone` không đồng nghĩa đã bật health check chủ động. Nó cũng không phải vùng đệm response hoặc nơi lưu session của ứng dụng. Kích thước vùng nhớ cần phù hợp số peer và tính năng thực tế; ví dụ 64 KiB chỉ để minh họa.

Không có `zone`, một số trạng thái có thể được quản lý theo từng worker, dẫn đến góc nhìn không hoàn toàn đồng nhất. Khi cần quan sát tỷ lệ/lỗi trên production có nhiều worker, hãy kiểm tra các giá trị tổng hợp theo thời gian và đặc điểm cấu hình.

## 10. Thử lại request: proxy_next_upstream và giới hạn an toàn

Khi một backend gặp lỗi, Nginx có thể thử một peer khác nếu còn lựa chọn và **request còn đủ điều kiện thử lại**. Directive `proxy_next_upstream` điều khiển các loại tình huống được phép cân nhắc thử peer tiếp theo.

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://app_pool;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 5s;
}
```

Diễn giải:

- `error`: các lỗi giao tiếp với upstream thuộc nhóm được phép thử tiếp.
- `timeout`: timeout ở các giai đoạn liên quan upstream theo phạm vi directive.
- `http_502`, `http_503`, `http_504`: những status upstream được liệt kê để cân nhắc thử peer tiếp theo.
- `proxy_next_upstream_tries 2`: giới hạn **tổng số lần thử upstream cho request** ở mức tối đa tương ứng, bao gồm lần đầu, theo điều kiện thực tế.
- `proxy_next_upstream_timeout 5s`: giới hạn thời gian dành cho chuỗi thử upstream theo directive, không thay mọi timeout kết nối/đọc riêng lẻ.

Không có khả năng thử tiếp khi chỉ có một peer khả dụng, khi dữ liệu request không thể gửi lại an toàn hoặc khi response đã được gửi một phần cho client. Cơ chế retry có nhiều điều kiện hơn việc “thấy 503 thì chắc chắn gửi lại”.

### Cẩn trọng với POST và tác vụ có tác dụng phụ

Giả sử backend đã ghi đơn hàng vào database nhưng Nginx bị ngắt kết nối trước khi nhận response. Gửi lại cùng POST đến backend khác có thể tạo **đơn hàng trùng** nếu ứng dụng không hỗ trợ idempotency.

Theo hành vi mặc định, Nginx có hạn chế thử lại các phương thức **không idempotent** như `POST`/`PATCH`/`LOCK` khi request đã được gửi tới upstream, trừ khi cấu hình cho phép riêng. Không bật tùy chọn retry non-idempotent chỉ để giảm tỷ lệ lỗi mà không có cơ chế idempotency key, deduplication hay giao dịch ứng dụng.

Lưu ý `proxy_request_buffering off` có thể làm Nginx chuyển request body dần tới backend, từ đó **hạn chế khả năng thử lại** sau khi đã bắt đầu truyền body. Bài toán retry phải xét cả phương thức, body, giai đoạn truyền dữ liệu và trạng thái phản hồi.

## 11. Upstream keepalive: dùng lại kết nối không phải chọn lại request

Nginx có thể giữ các kết nối HTTP đã mở đến backend để giảm chi phí tạo TCP connection cho các request tiếp theo.

Ví dụ theo kiểu cấu hình rõ ràng, tương thích với nhiều phiên bản:

```nginx
upstream app_pool {
    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
    keepalive 32;
}

server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_pass http://app_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
    }
}
```

`keepalive 32;` trong upstream liên quan đến số **kết nối upstream nhàn rỗi được giữ trong cache** theo cơ chế Nginx, không phải giới hạn tổng 32 kết nối, cũng không phải 32 request/giây. Các phiên bản Nginx mới có thể thay đổi một số mặc định cho HTTP upstream; hãy xét các directive thực tế đang hoạt động thay vì dựa vào mặc định cũ của bản khác.

Cần phân biệt:

| Khái niệm | Đơn vị | Ví dụ |
|---|---|---|
| Request HTTP | Một yêu cầu ứng dụng | `GET /api/orders` |
| Kết nối client–Nginx | TCP/TLS hoặc HTTP/2 connection đến reverse proxy | Một client keepalive |
| Kết nối Nginx–backend | Kết nối upstream có thể được dùng lại | TCP đến `10.0.0.11:3000` |
| Keepalive pool | Cache kết nối upstream nhàn rỗi | `keepalive 32;` |
| Trọng số backend | Tỷ lệ tương đối chọn peer | `weight=3` |
| Hoạt động của least_conn | Số kết nối upstream đang hoạt động khi chọn | 10 so với 4 |

**Không phải “mỗi client một backend”** khi bật upstream keepalive. Một client HTTP/1.1 gửi nhiều request có thể được phân phối đến nhiều backend qua các request, tùy thuật toán và cơ chế affinity. Ở chiều ngược lại, một kết nối backend có thể được tái sử dụng cho nhiều request theo thời gian.

Khi dùng WebSocket hoặc streaming response dài, cần chú ý kết nối bị chiếm trong thời gian lâu hơn và tác động đến thuật toán/công suất.

## 12. Lab: quan sát cân bằng tải với ba server Nginx cùng máy

Lab dưới đây không cần một ứng dụng Node.js/Python riêng. Một Nginx đóng vai **reverse proxy** tại cổng `18080` và đồng thời có hai **backend mô phỏng** lắng nghe tại `19001` và `19002`. Mỗi backend trả về tên riêng để người học quan sát bên nào được chọn.

Ví dụ giả định Nginx đã cài trên Linux và `curl` có sẵn. Cấu hình dưới đây nằm **bên trong ngữ cảnh `http`**. Nếu bản cài include `/etc/nginx/conf.d/*.conf` từ `http`, bạn có thể đặt các khối `upstream` và `server` trong một file thử nghiệm tại đó; **không chèn thêm một khối `http` lồng nhau**. Không ghi đè cấu hình production.

### 12.1. Cấu hình upstream và hai backend thử nghiệm

```nginx
# Nhóm backend với thuật toán round-robin mặc định.
upstream lab_pool {
    server 127.0.0.1:19001;
    server 127.0.0.1:19002;
}

# Backend A.
server {
    listen 127.0.0.1:19001;
    server_name backend-a.test;

    location / {
        default_type text/plain;
        add_header X-Lab-Backend "A" always;
        return 200 "backend=A\nuri=$request_uri\n";
    }
}

# Backend B.
server {
    listen 127.0.0.1:19002;
    server_name backend-b.test;

    location / {
        default_type text/plain;
        add_header X-Lab-Backend "B" always;
        return 200 "backend=B\nuri=$request_uri\n";
    }
}

# Frontend Nginx reverse proxy.
server {
    listen 127.0.0.1:18080;
    server_name lb.test;

    location / {
        proxy_pass http://lab_pool;
        proxy_set_header Host $host;
    }
}
```

Với `proxy_pass http://lab_pool;` (không có URI ở sau tên nhóm), các backend giả lập thường nhận request target giống URI client gửi khi không có rewrite.

Cổng `18080`, `19001`, `19002` chỉ dành cho lab. Nếu đang được service khác sử dụng, thay bằng cổng rảnh và cập nhật tất cả nơi tham chiếu. Backend A/B không proxy tiếp; chúng trả response ngay nên không tạo vòng proxy.

### 12.2. Kiểm tra cấu hình

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19001|:19002'
```

Chỉ reload nếu `nginx -t` thành công. Nếu chạy Nginx trong container, địa chỉ loopback thuộc namespace của container và lệnh `curl` cần chạy trong môi trường mạng phù hợp, không mặc nhiên ở host.

### 12.3. Gửi nhiều request, quan sát backend trả lời

```bash
for i in $(seq 1 12); do
    curl -sS -H 'Host: lb.test' \
      'http://127.0.0.1:18080/api/orders?limit=10'
done
```

Mỗi response có dạng:

```text
backend=A
uri=/api/orders?limit=10
```

hoặc:

```text
backend=B
uri=/api/orders?limit=10
```

Khi không có backend lỗi và trọng số đều bằng 1, trên đủ nhiều request bạn thường quan sát được cả hai backend nhận lưu lượng. Không nhất thiết chuỗi response phải A/B luân phiên hoàn hảo trong mọi lần chạy.

Kiểm tra thêm header:

```bash
curl -i -H 'Host: lb.test' \
  'http://127.0.0.1:18080/api/orders'
```

Nginx proxy thường chuyển header `X-Lab-Backend` từ backend về client, nên response có thể chứa `X-Lab-Backend: A` hoặc `X-Lab-Backend: B`.

### 12.4. Thay trọng số thành 3:1

Thay **duy nhất phần upstream của lab** thành:

```nginx
upstream lab_pool {
    server 127.0.0.1:19001 weight=3;
    server 127.0.0.1:19002 weight=1;
}
```

Kiểm tra và reload lại cấu hình, sau đó gửi nhiều request. Trên tập mẫu đủ lớn, tỷ lệ lựa chọn A thường cao hơn B, hướng tới tỷ lệ trọng số 3:1 khi không có lỗi. Vì mỗi lần `curl` không bảo đảm cùng một worker hay trạng thái, chỉ nên coi phép thử này là quan sát thực nghiệm, không phải chứng minh tỷ lệ chính xác từng nhóm bốn request.

Nếu cần đếm phản hồi, có thể lọc body trong shell Linux:

```bash
for i in $(seq 1 100); do
    curl -sS -H 'Host: lb.test' \
      'http://127.0.0.1:18080/demo'
done | grep '^backend=' | sort | uniq -c
```

Lệnh trên đo các response nhận được, **không phải** bản ghi chính xác của thuật toán nội bộ khi có retry/lỗi. Nếu xảy ra lỗi kết nối, cần xem mã HTTP và log để không vô tình bỏ qua request thất bại.

### 12.5. Thử least_conn ở mức nhận thức

Có thể thay phần upstream bằng:

```nginx
upstream lab_pool {
    least_conn;
    server 127.0.0.1:19001;
    server 127.0.0.1:19002;
}
```

Do cả A/B đều trả `return 200` rất nhanh, số kết nối đồng thời trong lab thường ít, nên **không nên kỳ vọng thấy lợi ích khác biệt rõ ràng** của `least_conn`. Muốn kiểm tra thuật toán dưới tải thực cần backend có độ trễ, nhiều client đồng thời và quan sát trạng thái kết nối; đó là bài kiểm thử tải riêng.

### 12.6. Thử backend không khả dụng

Sau khi đã hiểu lab bình thường, có thể **tạm** đổi một dòng upstream trong môi trường thử nghiệm thành một cổng không có service:

```nginx
upstream lab_pool {
    server 127.0.0.1:19001;
    server 127.0.0.1:19999 max_fails=1 fail_timeout=10s;
}
```

Khi `19999` thực sự không có listener, Nginx có thể gặp lỗi kết nối tới peer đó, tùy chọn retry và cơ chế passive; response cuối có thể vẫn thành công nhờ backend A hoặc có lỗi nếu không thể thử tiếp. **Không tự suy rằng mọi request phải trả cùng status**. Xem error log và `$upstream_addr` để biết lần nào đã thử peer lỗi.

Sau phép thử, **khôi phục cấu hình upstream lab ban đầu** và reload khi hợp lệ. Không dùng `19999` trong cấu hình production.

## 13. Ghi log: biết request đã tới backend nào

Trong hệ thống có nhiều backend, điều tra “request lúc được lúc lỗi” sẽ khó nếu không có thông tin upstream.

Có thể tạo `log_format` trong ngữ cảnh `http`:

```nginx
log_format upstream_diag
    '$remote_addr "$request" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time" '
    'request_time=$request_time';
```

Trong `server` frontend Nginx:

```nginx
access_log /var/log/nginx/upstream_diag.log upstream_diag;
```

Các biến quan trọng:

| Biến | Ý nghĩa thường dùng |
|---|---|
| `$upstream_addr` | Địa chỉ của backend Nginx đã liên hệ |
| `$upstream_status` | Status từ các lần xử lý upstream |
| `$upstream_connect_time` | Thời gian kết nối upstream |
| `$upstream_response_time` | Thời gian phản hồi upstream |
| `$request_time` | Thời gian xử lý request tại Nginx |
| `$status` | HTTP status Nginx gửi client |

Ví dụ minh họa:

```text
198.51.100.27 "GET /api/orders HTTP/1.1" status=200 upstream_addr="10.0.0.11:3000" upstream_status="200" upstream_connect_time="0.001" upstream_response_time="0.015" request_time=0.016
```

Địa chỉ `198.51.100.27` và `10.0.0.11` dùng cho tài liệu. Khi có **nhiều lần thử upstream**, các biến `$upstream_addr`/`$upstream_status`/thời gian có thể chứa **nhiều giá trị**, không chỉ một địa chỉ. Khi phân tích phân phối, phải biết request được xử lý cuối cùng bởi backend nào và có retry hay không.

Ví dụ:

```text
upstream_addr="10.0.0.11:3000, 10.0.0.12:3000"
upstream_status="502, 200"
```

Dòng này là minh họa cho một chuỗi thử, không phải giá trị mà lab chắc chắn tạo ra. Nếu upstream status 200 sau một lần 502, client có thể chỉ thấy 200, trong khi hệ thống vẫn có một backend gặp lỗi cần điều tra.

**Lưu ý:** các biến upstream rỗng nếu request được phục vụ trực tiếp tại Nginx mà không liên hệ backend. Đường dẫn log và quyền ghi phụ thuộc bản cài Linux. Không ghi body hoặc token nhạy cảm vào access log chỉ để khảo sát thuật toán.

### Khi nào dùng metric thay vì chỉ nhìn log?

Để đánh giá thuật toán, xem theo một khoảng thời gian đủ dài:

- Tỷ lệ request/response mỗi backend.
- HTTP 5xx, timeout, kết nối bị từ chối và số lần retry.
- Thời gian phản hồi p50/p95/p99 theo backend.
- CPU, RAM, hàng đợi, kết nối đang hoạt động và giới hạn ứng dụng.
- Sự thay đổi khi một backend bị tạm loại hoặc thêm vào nhóm.

**Cân bằng số request** không bảo đảm **cân bằng tài nguyên**. Một backend có thể nhận ít request hơn nhưng xử lý những request tốn thời gian hơn.

## 14. Quan hệ với session, cache, WebSocket và gRPC

### 14.1. Session ứng dụng

Nếu phiên đăng nhập chỉ tồn tại trong bộ nhớ backend A, một request tiếp theo đến B có thể mất trạng thái. Round-robin không tự chuyển session từ A sang B.

Giải pháp kiến trúc thường là lưu session dùng chung, dùng token có thể xác minh ở mọi backend hoặc thiết kế affinity có giới hạn và cơ chế failover. `ip_hash` có thể giúp một số bài toán cũ, nhưng rủi ro NAT, IP thay đổi và backend lỗi vẫn còn.

### 14.2. Cache

Nếu Nginx dùng `proxy_cache` ở tầng trước, request **cache hit** có thể không cần chọn backend. Khi đo tải upstream, hãy phân biệt số request client gửi Nginx với số request thực sự tới các backend. Một chính sách cache có thể giảm mạnh lưu lượng vào `upstream` mà không phải vì thuật toán phân phối đã thay đổi.

Nếu cache nằm tại **từng backend**, hash theo khóa có thể tăng cơ hội cùng nội dung đến cùng một máy và giữ cache nóng; nhưng cũng có nguy cơ lệch tải nếu khóa phân phối không đều.

### 14.3. WebSocket và kết nối dài

WebSocket thường mở đầu bằng một HTTP request nâng cấp, sau đó duy trì kết nối lâu. Backend được chọn tại lúc thiết lập kết nối không được Nginx tùy ý thay giữa chừng theo round-robin như với mỗi HTTP request riêng lẻ.

Với hệ thống có nhiều kết nối WebSocket dài, hãy cân nhắc thuật toán, số kết nối, timeout, tài nguyên backend và chia sẻ trạng thái giữa các node. Một cơ chế broadcast/chat theo nhóm người dùng thường cần message bus hoặc kho trạng thái chung; cân bằng tải không tự đồng bộ tin nhắn giữa các backend.

### 14.4. gRPC

Nginx HTTP có module và directive `grpc_pass` để proxy gRPC dựa trên HTTP/2. Cơ chế upstream cũng có thể được sử dụng với cấu hình gRPC tương ứng, nhưng không sao chép nguyên những directive HTTP/1.1 như `proxy_set_header Connection` sang gRPC.

Một stream gRPC có thể tồn tại lâu và mang nhiều message; đừng coi từng message là một request HTTP độc lập được phân phối lại tới nhiều backend. Cần thiết kế routing/session và đánh giá tải theo đặc điểm của stream.

### 14.5. TLS và các chặng

Có thể kết thúc HTTPS ở Nginx rồi dùng HTTP tới backend:

```text
Client ──HTTPS──> Nginx ──HTTP──> app_pool
```

Hoặc dùng HTTPS cả chặng upstream:

```nginx
location / {
    proxy_pass https://app_pool;
    proxy_ssl_server_name on;
}
```

Với upstream TLS thật, cần thiết lập tin cậy CA, tên máy chủ, xác minh chứng chỉ và cấu hình bảo mật phù hợp; `proxy_ssl_server_name on` chỉ là một phần của quy trình. Số backend không làm thay đổi quy tắc cơ bản về bảo vệ từng kết nối.

## 15. Những lỗi và hiểu nhầm thường gặp

| Hiện tượng | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| Tất cả request vào một backend | `ip_hash` với IP chung, hash khóa cố định, weight lệch hoặc backend khác bị loại | `nginx -T`, IP client thực, thuật toán, log upstream |
| Tỷ lệ 3:1 không thấy trên 4 request đầu | Weighted RR không bảo đảm mẫu nhỏ chính xác | Test nhiều request và đối chiếu log |
| Nginx trả 502/504 ngẫu nhiên | Một vài backend lỗi, timeout hoặc giao thức sai | `$upstream_addr`, `$upstream_status`, error log |
| Backend trả 404 dù upstream kết nối tốt | Sai `proxy_pass` URI hoặc rewrite | So URI backend nhận và `location` |
| Session “lúc có lúc mất” | Session chỉ nằm trong RAM từng node | Shared session/token hoặc affinity phù hợp |
| Backend backup không nhận request khi A/B khỏe | Hành vi dự phòng theo thiết kế | Cấu hình `backup` và trạng thái primary |
| Đặt max_fails nhưng vẫn có lỗi | Cơ chế passive cần traffic, có cửa sổ lỗi và giới hạn retry | `max_fails`, `fail_timeout`, `proxy_next_upstream` |
| Chỉ một peer nhưng mong tự failover | Không có đích thay thế đủ điều kiện | Bổ sung backend thực sự |
| CPU backend A cao dù số request bằng B | Khác chi phí request, cache hoặc dữ liệu | So p95 CPU, request type, thời gian xử lý |
| Thêm keepalive tưởng giới hạn kết nối | `keepalive` chủ yếu cache kết nối nhàn rỗi | Phân biệt pool và `max_conns` |
| CDN làm ip_hash phân phối lệch | Nginx nhìn thấy địa chỉ proxy | Real IP với nguồn tin cậy, kiểm tra NAT |
| Retry tạo tác vụ trùng | Lặp lại request có tác dụng phụ | Idempotency, giới hạn retry và giám sát |

### Một quy trình chẩn đoán thực tế

**Bước 1 — Kiểm tra cấu hình Nginx thực sự nạp.**

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -t` xác nhận cú pháp; `nginx -T` in cấu hình sau các file include. Chỉ xem output trên môi trường có quyền vì cấu hình có thể chứa dữ liệu triển khai.

**Bước 2 — Xác nhận DNS, IP/port và kết nối từ phía Nginx.** Nginx phải truy cập được từng backend; kiểm tra backend thực sự listen và firewall cho phép. Nếu có TLS upstream, kiểm tra giao thức/chứng chỉ tương ứng.

**Bước 3 — Kiểm tra request có vào đúng server/location.** Một virtual host khác hoặc regex location có thể dùng `proxy_pass` tới upstream khác, khiến bạn tưởng thuật toán không phân phối.

**Bước 4 — Bật log có upstream_addr/status/time.** Đối chiếu một request bị lỗi với từng backend đã thử, không chỉ nhìn HTTP status cuối cùng.

**Bước 5 — Thử một mẫu đủ lớn.** Gửi request bằng `curl`, đo phản hồi, lưu ý cache hit hoặc retry có thể làm số liệu không giống tổng client request.

**Bước 6 — Chỉ thay một yếu tố mỗi lần.** Ví dụ giữ nguyên backend nhưng đổi thuật toán, hoặc giữ thuật toán và thay weight. Ghi kết quả trước/sau để biết thay đổi nào hữu ích.

## 16. Bài tập tự kiểm tra

### Bài 1 — Phân biệt upstream với server public

Có:

```nginx
upstream api_pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
}

server {
    listen 80;
    server_name api.example.test;
    location / {
        proxy_pass http://api_pool;
    }
}
```

**Câu hỏi:** Nginx lắng nghe cổng nào từ client, có bao nhiêu backend và directive nào chọn nhóm?

**Đáp án:** Nginx public lắng nghe cổng 80; có hai backend ở cổng 9000; `proxy_pass http://api_pool;` chọn nhóm upstream để module proxy thực hiện lựa chọn peer.

### Bài 2 — Phân phối có trọng số

```nginx
upstream pool {
    server 10.0.0.11:9000 weight=4;
    server 10.0.0.12:9000 weight=1;
}
```

**Câu hỏi:** tỷ lệ lựa chọn lý thuyết trong điều kiện ổn định là bao nhiêu?

**Đáp án:** A:B gần 4:1 trên nhiều request, tương ứng 80% và 20% về mặt trọng số. Không bảo đảm cứ đúng 5 request là A nhận 4, B nhận 1 trong mọi điều kiện.

### Bài 3 — Least connections

Backend A có 20 kết nối đang hoạt động, B có 3 kết nối; cả hai cùng trọng số, đều khả dụng. Với `least_conn`, backend nào có xu hướng được ưu tiên?

**Đáp án:** B, vì có ít kết nối hoạt động hơn. Nhưng thuật toán không đo trực tiếp CPU hoặc thời gian xử lý của từng request.

### Bài 4 — IP hash sau CDN

Nginx nhận hàng nghìn client qua hai IP của CDN. Dùng `ip_hash` có thể gặp vấn đề nào?

**Đáp án:** Nginx có thể thấy chủ yếu IP CDN thay vì IP người dùng, khiến nhiều request vào cùng một số backend. Cần xác định IP logic qua trusted proxy và cân nhắc chiến lược affinity khác hoặc stateless session.

### Bài 5 — Query và hash

```nginx
upstream cache_pool {
    hash $request_uri consistent;
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
}
```

Hai URI `/catalog/items?page=1` và `/catalog/items?page=2` có bắt buộc vào cùng backend không?

**Đáp án:** không. `$request_uri` thường gồm query string, nên hai giá trị khác nhau có thể hash sang backend khác nhau. Chọn khóa phải dựa trên mục tiêu affinity/cache thực tế.

### Bài 6 — Backup và lỗi

```nginx
upstream pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000 backup;
}
```

**Câu hỏi:** B có phải nhận 50% request không?

**Đáp án:** không. B là backup; trong điều kiện A đủ khả dụng, B không được phân chia cùng tỷ lệ như backend chính. B được cân nhắc khi nhóm chính không còn đáp ứng theo cơ chế upstream.

### Bài 7 — Retry POST

Client gửi POST tạo đơn hàng, backend A có thể đã ghi dữ liệu nhưng Nginx mất kết nối trước khi nhận response. Có nên bật retry non-idempotent không điều kiện để giảm lỗi?

**Đáp án:** không. Có nguy cơ tạo đơn hàng trùng. Cần idempotency key/deduplication hoặc thiết kế transaction phù hợp trước khi cho phép retry có tác dụng phụ.

### Bài 8 — Phân biệt lỗi thuật toán và lỗi URL

```nginx
location /api/ {
    proxy_pass http://app_pool/;
}
```

Backend chỉ có route `/api/orders`. Client gọi `/api/orders` và cả hai backend trả 404. Có chắc đây là lỗi round-robin không?

**Đáp án:** không. Trong prefix location thông thường, URI `/api/` bị thay bằng `/`, nên backend nhận `/orders`. Nếu muốn giữ `/api/orders`, bỏ phần URI sau địa chỉ: `proxy_pass http://app_pool;`.

### Bài 9 — Kiểm tra phân phối

Bạn thấy 100 request đến Nginx nhưng log upstream chỉ có 60 request đi backend. Tại sao?

**Gợi ý:** các request còn lại có thể được phục vụ từ cache, trả ngay tại Nginx, bị giới hạn/trả lỗi trước khi proxy hoặc đi vào một location khác. Cần đối chiếu `$status`, `$upstream_addr`, cache status (nếu có) và quy tắc location.

### Bài 10 — Keepalive

`keepalive 32;` trong `upstream` có nghĩa nhóm chỉ được mở tối đa 32 kết nối hay tiếp nhận tối đa 32 request/giây?

**Đáp án:** không. Directive điều khiển cache kết nối upstream nhàn rỗi theo cơ chế Nginx; tổng kết nối đang hoạt động và thông lượng phải xem bằng các chỉ số khác.

## 17. Tổng kết và nguồn tham khảo

**Các điểm cần ghi nhớ:**

- `upstream` trong ngữ cảnh HTTP khai báo **nhóm backend**; `proxy_pass` gắn một route với nhóm đó.
- Mặc định, Nginx thường dùng **weighted round-robin**; `weight` biểu diễn năng lực/tỷ lệ chọn tương đối, không phải giới hạn request.
- `least_conn` ưu tiên theo kết nối đang hoạt động; `ip_hash` dựa IP client; `hash` dựa khóa request. Lựa chọn thuật toán phụ thuộc đặc điểm workload và yêu cầu affinity.
- `max_fails`/`fail_timeout` chủ yếu phục vụ cơ chế phát hiện lỗi **thụ động**, không phải health check chủ động. `backup` cung cấp đích dự phòng khi primary không còn khả dụng.
- `proxy_next_upstream` có thể cho phép thử backend khác, nhưng chịu giới hạn từ thời điểm gửi response/body và an toàn của những phương thức không idempotent.
- `keepalive` upstream giữ kết nối nhàn rỗi để dùng lại; không tự giới hạn tổng số kết nối hoặc bảo đảm sticky session.
- Quan sát thực tế bằng **`$upstream_addr`, `$upstream_status` và thời gian upstream**. Tỷ lệ request không tự phản ánh CPU, độ trễ hay tính đúng đắn của backend.
- Cân bằng tải không thay thế chia sẻ session/dữ liệu, bảo mật mạng, giám sát, cache policy hay khả năng phục hồi ứng dụng.

Tài liệu chính thức để đối chiếu tính năng và ngữ nghĩa theo phiên bản Nginx:

- [Nginx — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): `upstream`, `server`, `weight`, `least_conn`, `ip_hash`, `hash`, `backup` và trạng thái peer.
- [Nginx — HTTP load balancing](https://nginx.org/en/docs/http/load_balancing.html): cách chọn backend và những thuật toán phổ biến.
- [Nginx — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): cách gửi request, phần URI và địa chỉ upstream.
- [Nginx — proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream): điều kiện thử peer khác và giới hạn retry.
- [Nginx — upstream keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive): kết nối upstream được tái sử dụng.

Khi xây dựng nhóm upstream, hãy bắt đầu từ câu hỏi **“các backend có thực sự thay thế được cho nhau và request được phân phối theo tín hiệu nào?”**. Sau đó kiểm chứng bằng backend trả dấu nhận diện riêng, một mẫu `curl` đủ lớn và access log có thông tin upstream. Cách đó giúp hiểu đúng thuật toán và tránh nhầm vấn đề cân bằng tải với lỗi URI, session hay kết nối.
