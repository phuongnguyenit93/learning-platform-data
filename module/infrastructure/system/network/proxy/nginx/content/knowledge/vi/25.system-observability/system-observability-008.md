# Theo dõi tỷ lệ cache hit và chi phí truy cập origin

Cache giúp Nginx trả lại nội dung đã lưu mà không phải yêu cầu backend tạo response cho mọi request. Khi cache hoạt động tốt, backend nhận ít request hơn, dữ liệu phải truyền từ origin giảm và thời gian phản hồi có thể ổn định hơn. Tuy nhiên, chỉ bật proxy cache không chứng minh hệ thống đã tiết kiệm tài nguyên: cache có thể thường xuyên MISS, BYPASS do cookie hoặc query string, hết hạn quá sớm, hoặc tạo ra lượng truy cập origin lớn khi nhiều request cùng làm mới một đối tượng.

Để đánh giá hiệu quả, cần theo dõi **trạng thái cache theo request**, **số byte được phục vụ từ cache**, **lượng request và dữ liệu đi tới origin**, cùng chi phí tài nguyên ở backend. Cần phân biệt số liệu theo request với số liệu theo byte; một cache có hit ratio cao vẫn có thể truyền phần lớn dung lượng từ origin nếu các response lớn thường xuyên MISS.

Bài học này hướng dẫn cách ghi nhận trạng thái cache, tính các tỷ lệ có mẫu số rõ ràng, theo dõi origin traffic, phân biệt nguồn số liệu của NGINX Open Source và NGINX Plus, rồi dùng kết quả để điều chỉnh TTL, cache key và chính sách làm mới.

## 1. Cache hit và origin request là gì?

Trong reverse proxy, Nginx có thể lưu response của upstream vào cache. Khi request sau có cache key tương ứng và bản lưu vẫn có thể sử dụng, Nginx trả response từ cache. Nếu không có bản lưu phù hợp hoặc chính sách yêu cầu bỏ qua cache, Nginx cần gọi upstream.

Các trạng thái chính của biến **$upstream_cache_status**:

| Trạng thái | Ý nghĩa | Tác động thường gặp tới origin |
|---|---|---|
| **HIT** | Response phù hợp được lấy từ cache | Không cần lấy response từ origin cho request đó |
| **MISS** | Không tìm thấy response phù hợp trong cache | Request được chuyển tới origin để lấy nội dung |
| **BYPASS** | Chính sách yêu cầu bỏ qua cache | Request đi tới origin; response thường không được lưu nếu có cấu hình no-cache tương ứng |
| **EXPIRED** | Bản cache đã hết hạn | Nginx cần hỏi origin để lấy response mới |
| **STALE** | Nginx trả bản cũ vì một điều kiện cho phép dùng dữ liệu stale | Có thể có lỗi hoặc timeout ở origin; response client vẫn lấy từ cache |
| **UPDATING** | Nginx trả bản cũ trong khi một request khác đang cập nhật cache | Một luồng refresh có thể đang gọi origin |
| **REVALIDATED** | Nginx xác thực lại bản cache với origin và có thể tiếp tục dùng nội dung đã lưu | Có truy cập origin để kiểm tra tính hợp lệ, nhưng có thể không cần tải lại toàn bộ body |

Các trạng thái này không đồng nghĩa hoàn toàn với việc có hay không có byte đi qua origin. Ví dụ, REVALIDATED có thể chỉ cần một trao đổi xác thực ngắn; UPDATING có thể trả stale cho nhiều client trong khi một request khác làm mới; BYPASS có thể được chủ động áp dụng cho nội dung cá nhân hóa.

Vì vậy, khi nói “cache hit ratio”, phải định nghĩa rõ đang đo **HIT trực tiếp**, **response được phục vụ từ cache**, hay **lượng byte tiết kiệm được**.

## 2. Tính tỷ lệ cache hit đúng cách

### 2.1. Request hit ratio

Một cách đo phổ biến là tỷ lệ request có trạng thái HIT trong nhóm request thực sự được đưa qua cache:

~~~text
Strict HIT ratio (%) =
    số request có cache_status = HIT
    -------------------------------- × 100
    tổng request được đánh giá cache
~~~

Để tránh mẫu số mơ hồ, có thể định nghĩa nhóm request được đánh giá cache gồm:

- HIT
- MISS
- EXPIRED
- STALE
- UPDATING
- REVALIDATED

Các request BYPASS được báo cáo riêng vì chúng được loại khỏi cache theo chính sách hoặc điều kiện request. Nếu mục tiêu là đánh giá toàn bộ traffic của website, hãy báo thêm tỷ lệ BYPASS trên tổng request; không âm thầm bỏ nhóm này khỏi báo cáo.

Ví dụ trong một khoảng thời gian:

| Cache status | Số request |
|---|---:|
| HIT | 7.200 |
| MISS | 1.500 |
| EXPIRED | 400 |
| STALE | 100 |
| UPDATING | 300 |
| REVALIDATED | 500 |
| BYPASS | 1.000 |

Tổng request được đánh giá cache là 10.000. Strict HIT ratio là:

~~~text
7.200 / 10.000 × 100 = 72%
~~~

Tỷ lệ BYPASS trên tổng tất cả request là:

~~~text
1.000 / 11.000 × 100 ≈ 9,1%
~~~

Hai con số trả lời hai câu hỏi khác nhau. Strict HIT ratio cho biết mức độ có HIT trực tiếp trong nhóm request cache; BYPASS ratio cho biết bao nhiêu traffic đã đi vòng qua cache.

### 2.2. Cache-served ratio

Một response có thể được phục vụ từ nội dung đã lưu dù trạng thái không phải HIT. STALE, UPDATING và REVALIDATED thường vẫn dùng body đã có trong cache. Nếu muốn đo tỷ lệ response có body được lấy từ cache, có thể định nghĩa:

~~~text
Cache-served ratio (%) =
    HIT + STALE + UPDATING + REVALIDATED
    ------------------------------------- × 100
    tổng request được đánh giá cache
~~~

Với ví dụ trên:

~~~text
(7.200 + 100 + 300 + 500) / 10.000 × 100 = 81%
~~~

Đây là chỉ số do đội vận hành định nghĩa từ các trạng thái, không phải một công thức duy nhất bắt buộc của Nginx. Cần ghi rõ cách phân loại trong dashboard để người xem hiểu REVALIDATED và UPDATING được tính là response-served-from-cache.

Không gộp EXPIRED vào cache-served ratio nếu response mới phải được lấy từ origin. Nếu origin trả 304 trong một lần xác thực lại, Nginx có thể ghi trạng thái REVALIDATED; trường hợp đó được phân loại riêng.

### 2.3. Request hit ratio không phải byte hit ratio

Một response HTML 5 KiB và một gói cài đặt 500 MiB đều được tính là một request. Vì vậy, request hit ratio có thể cao nhưng lượng byte phải tải từ origin vẫn lớn nếu các file dung lượng lớn thường xuyên MISS.

Có thể đo thêm **byte hit ratio**:

~~~text
Byte hit ratio (%) =
    số byte body gửi cho client từ response được phục vụ bằng cache
    --------------------------------------------------------------- × 100
    tổng số byte body gửi cho client trong nhóm nội dung được đo
~~~

Để tính chỉ số này, log cần có số byte response và cache status. Ví dụ, có thể cộng body_bytes_sent của các request được phân loại HIT, STALE, UPDATING hoặc REVALIDATED, rồi chia cho tổng body_bytes_sent trong nhóm cache-eligible. Cần thống nhất cách xử lý response lỗi, HEAD request, Range request và các request BYPASS.

Byte hit ratio cũng không trực tiếp bằng phần trăm chi phí origin tiết kiệm. Khi REVALIDATED, Nginx vẫn liên hệ origin nhưng có thể chỉ tải header; khi UPDATING, một request refresh có thể lấy nội dung mới từ origin trong lúc các request khác nhận bản stale. Muốn ước lượng origin traffic, phải đo riêng dữ liệu thực sự trao đổi với upstream.

## 3. Ghi nhận cache status trong access log

### 3.1. Tạo log format phục vụ phân tích

Biến **$upstream_cache_status** cho biết trạng thái cache của request. Có thể kết hợp nó với thời gian, địa chỉ upstream và byte để phân tích:

~~~nginx
log_format cache_ops
    '$time_iso8601 '
    'request_id=$request_id '
    'host=$host '
    'method=$request_method '
    'uri="$uri" '
    'status=$status '
    'cache=$upstream_cache_status '
    'request_time=$request_time '
    'upstream_addr=$upstream_addr '
    'upstream_status=$upstream_status '
    'upstream_response_time=$upstream_response_time '
    'body_bytes_sent=$body_bytes_sent '
    'upstream_bytes_received=$upstream_bytes_received';

access_log /var/log/nginx/cache-ops.log cache_ops;
~~~

Các trường có ý nghĩa:

- **$upstream_cache_status:** HIT, MISS, BYPASS và những trạng thái cache khác.
- **$request_time:** tổng thời gian Nginx xử lý request cho tới khi ghi log sau khi gửi response.
- **$upstream_addr:** địa chỉ backend được gọi, nếu request có đi qua upstream.
- **$upstream_status:** status nhận từ upstream; có thể rỗng nếu không gọi upstream.
- **$upstream_response_time:** thời gian nhận response từ upstream; có thể có nhiều giá trị nếu Nginx thử nhiều peer.
- **$body_bytes_sent:** số byte body đã gửi tới client.
- **$upstream_bytes_received:** số byte nhận từ upstream, nếu phiên bản Nginx hỗ trợ biến này.

Các biến upstream có thể chứa nhiều giá trị khi có retry hoặc nhiều lần chuyển tiếp. Không giả định một request luôn chỉ có một upstream address hoặc một thời gian. Kiểm tra phiên bản Nginx nếu biến upstream bytes chưa được hỗ trợ.

Nếu URL có thể chứa token hoặc dữ liệu cá nhân, dùng URI đã chuẩn hóa thay vì ghi toàn bộ request URI và query string. Không đưa Authorization, Cookie hoặc request body vào log cache chỉ để thuận tiện phân tích.

### 3.2. Dùng log để phân biệt cache và origin

Một dòng log minh họa:

~~~text
2026-12-06T10:15:30+07:00 request_id=abc123 uri="/assets/app.js" status=200 cache=HIT request_time=0.002 upstream_addr=- upstream_status=- upstream_response_time=- body_bytes_sent=184320 upstream_bytes_received=-
~~~

Dòng này cho thấy response được lấy từ cache và Nginx không cần đọc response từ upstream trong request đó.

Một dòng MISS có thể trông như sau:

~~~text
2026-12-06T10:16:02+07:00 request_id=def456 uri="/assets/app.js" status=200 cache=MISS request_time=0.045 upstream_addr=10.0.2.15:8080 upstream_status=200 upstream_response_time=0.041 body_bytes_sent=184320 upstream_bytes_received=184950
~~~

Trong ví dụ này, request đi tới upstream và Nginx nhận dữ liệu từ backend. Chênh lệch giữa upstream bytes và body bytes có thể đến từ response header, framing hoặc cách Nginx đo byte; không coi hai trường là cùng một đại lượng.

Một request HIT không có nghĩa hệ thống không phát sinh bất kỳ chi phí nào. Nginx vẫn phải nhận request, tra cache key, đọc metadata hoặc file cache, gửi response và ghi log. Cache giúp giảm công việc ở origin; nó vẫn tiêu thụ CPU, memory, disk I/O và network tại proxy.

### 3.3. Kiểm tra response header trong môi trường thử nghiệm

Trong staging, có thể thêm header chẩn đoán:

~~~nginx
location /assets/ {
    add_header X-Cache-Status $upstream_cache_status always;
    proxy_pass http://app_origin;
}
~~~

Client có thể đọc X-Cache-Status để biết request nhận HIT, MISS hoặc trạng thái khác. Header này hữu ích khi thử nghiệm, nhưng không nhất thiết phải công khai trong production. Nếu response chứa thông tin nội bộ hoặc header giúp suy luận cấu trúc cache, hãy giới hạn hiển thị và bỏ header sau khi kiểm tra.

Nếu ứng dụng hoặc upstream đã phát header cùng tên, kiểm tra quy tắc kế thừa và header trùng lặp trước khi thêm header chẩn đoán.

## 4. Đo chi phí truy cập origin

Tỷ lệ cache hit là một chỉ số hiệu quả, nhưng mục tiêu vận hành thường là giảm lượng công việc và dữ liệu phải lấy từ backend. Nên theo dõi ít nhất bốn nhóm:

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Request tới origin | Origin request rate, số MISS, EXPIRED, BYPASS và refresh | Backend phải xử lý bao nhiêu lượt lấy hoặc xác thực nội dung |
| Dữ liệu từ origin | Upstream bytes received, network throughput | Dung lượng Nginx tải từ backend |
| Thời gian backend | Upstream response time, connect time, header time | Chi phí thời gian mà proxy chờ origin |
| Tài nguyên backend | CPU, RAM, DB queries, queue depth, connection pool | Mức tải thực tế mà origin phải chịu |

Một cache có hit ratio tăng nhưng origin request rate không giảm có thể đang có nhiều request BYPASS, nhiều cache key khác nhau hoặc background refresh thường xuyên. Ngược lại, origin request rate có thể giữ nguyên nhưng byte transfer giảm đáng kể nếu response lớn được cache.

### 4.1. Ước lượng origin request ratio

Một cách đơn giản là đo số request thực sự gọi upstream chia cho tổng request thuộc phạm vi cache:

~~~text
Origin request ratio (%) =
    số request có upstream interaction
    ----------------------------------- × 100
    tổng request thuộc phạm vi cache
~~~

Trong access log, upstream address/status/time là dấu hiệu hữu ích để xác định request có đi tới backend. Tuy nhiên, cần lưu ý:

- Một request có thể thử nhiều upstream peer.
- REVALIDATED có thể gọi origin nhưng chỉ nhận phản hồi xác thực ngắn.
- UPDATING có thể phục vụ stale cho nhiều client trong khi một request refresh chạy nền.
- Một số request BYPASS có chủ đích vẫn phải đi tới origin.
- Nếu request được xử lý nội bộ hoặc bị từ chối trước proxy_pass, không có origin interaction.

Do đó, định nghĩa chính xác cần xét cách hệ thống bật background update, revalidation, retry và các nhánh xử lý. Nếu cần đếm số lần gọi origin ở mức backend, đối chiếu access log của Nginx với request log hoặc metric của backend.

### 4.2. Ước lượng dữ liệu truyền từ origin

Biến **$upstream_bytes_received** có thể giúp ước lượng số byte Nginx nhận từ upstream cho mỗi request. Khi tổng hợp, cần xử lý dấu gạch ngang, nhiều lần upstream và counter reset trong hệ thống metric.

Nếu exporter hoặc log pipeline tạo một counter tổng hợp, có thể truy vấn tốc độ byte origin theo thời gian. Ví dụ tên metric dưới đây là metric tùy biến được tạo từ log, không phải metric mặc định có sẵn trong mọi Nginx exporter:

~~~promql
sum(rate(nginx_origin_bytes_received_total[5m]))
~~~

Tương tự, nếu pipeline tạo counter request gọi origin:

~~~promql
sum(rate(nginx_origin_requests_total[5m]))
~~~

Không coi các tên metric minh họa là chuẩn mặc định. Phải kiểm tra schema mà log collector hoặc metrics adapter thực sự phát ra.

Để đánh giá chi phí origin đầy đủ, cần thêm metric của backend như CPU, truy vấn DB, thời gian xử lý và network egress. Byte nhận tại Nginx không bao gồm mọi chi phí nội bộ của ứng dụng.

## 5. Nguồn số liệu theo NGINX Open Source và NGINX Plus

### 5.1. NGINX Open Source

NGINX Open Source có thể ghi cache status vào access log bằng biến **$upstream_cache_status**. Đây là cách phổ biến để phân tích cache khi dùng proxy_cache.

Tuy nhiên, **stub_status không cung cấp thống kê cache zone**. Nó chỉ cung cấp counter kết nối và request tổng. Vì vậy, không thể lấy stub_status rồi tính trực tiếp cache hit ratio.

Các cách thu thập thường dùng:

1. Ghi access log có cache status, byte và upstream timing.
2. Dùng log collector để parse và tổng hợp theo cache status.
3. Đưa log vào hệ thống phân tích như Loki hoặc Elasticsearch để truy vấn theo thời gian.
4. Nếu cần metric Prometheus, dùng log-to-metrics adapter hoặc exporter phù hợp để tạo counter và histogram.
5. Nếu sử dụng module bên thứ ba để xuất cache zone metrics, xác minh nguồn, bảo trì, tương thích phiên bản và cách build trước khi triển khai.

Không giả định một exporter chỉ đọc stub_status sẽ tự có cache metrics. Hãy xác định metric đến từ log, module mở rộng hay một nguồn khác.

### 5.2. NGINX Plus

NGINX Plus Monitoring API có thể cung cấp thống kê cache zone chi tiết hơn khi cache được cấu hình và API version hỗ trợ các trường tương ứng. Các số liệu thường cần xem gồm kích thước cache, trạng thái zone và các bộ đếm hit, miss, stale, updating, revalidated, expired hoặc bypass.

Tên endpoint, cấu trúc trường và cách exporter chuyển chúng thành metric phụ thuộc API version và exporter release. Hãy kiểm tra tài liệu đúng release và endpoint API của môi trường. Không dùng dashboard cho API version khác mà chưa đối chiếu schema.

NGINX Plus API giúp xem cache zone ở cấp Nginx, nhưng không thay thế log theo request khi cần xác định một URI, client hoặc response cụ thể. Kết hợp cache zone counters với access log và backend metrics để hiểu cả xu hướng lẫn nguyên nhân.

### 5.3. So sánh hai cách thu thập

| Tiêu chí | NGINX Open Source | NGINX Plus |
|---|---|---|
| Cache status theo request | Access log qua $upstream_cache_status | Access log và các nguồn giám sát khác |
| Cache zone statistics | Thường cần log pipeline hoặc module/exporter bổ sung | Có thể lấy qua Monitoring API tùy API version |
| Origin response time | Access log qua upstream timing | Access log và API/metric phù hợp |
| Upstream peer details | Access log cho biết peer được chọn theo request | API cung cấp thống kê peer phong phú hơn |
| Cache size/zone state | Phụ thuộc module hoặc công cụ bổ sung | Có thể được API công bố |
| Tương thích phiên bản | Nginx, module và log schema | Nginx Plus release, API version, exporter version |

Điểm cần giữ nhất quán là định nghĩa metric. Nếu dashboard OSS tính HIT trực tiếp từ log còn dashboard Plus lấy cache zone counter, hãy xác nhận hai nguồn dùng cùng mẫu số và cùng cách phân loại BYPASS, REVALIDATED, STALE và UPDATING trước khi so sánh.

## 6. Những yếu tố làm giảm cache hit ratio

### 6.1. Cache key quá khác nhau

Cache key xác định request nào dùng chung một bản cache. Nếu key chứa query string, hai URL khác query có thể tạo hai entry dù nội dung thực tế giống nhau. Điều này có thể cần thiết với API tìm kiếm, nhưng lãng phí với tài nguyên tĩnh nếu query chỉ chứa tham số tracking không ảnh hưởng nội dung.

Nginx thường dùng cache key mặc định có dạng:

~~~nginx
proxy_cache_key $scheme$proxy_host$request_uri;
~~~

Nếu thay đổi cache key để loại bỏ query parameter, phải chắc chắn các tham số bị bỏ không làm thay đổi response. Không loại bỏ locale, phiên bản file, bộ lọc, quyền truy cập hoặc các tham số nghiệp vụ chỉ để tăng hit ratio.

### 6.2. TTL quá ngắn hoặc nội dung thường xuyên thay đổi

TTL thấp làm cache hết hạn nhanh, tăng số request phải quay lại origin. TTL cao có thể phục vụ dữ liệu cũ lâu hơn yêu cầu nghiệp vụ.

Có thể đặt thời hạn theo status code:

~~~nginx
proxy_cache_valid 200 301 302 10m;
proxy_cache_valid 404 1m;
~~~

Ví dụ đặt response 200/301/302 trong 10 phút và 404 trong 1 phút. Đây chỉ là giá trị minh họa. TTL nên dựa trên tần suất cập nhật nội dung, yêu cầu freshness và header cache của origin.

Nginx có thể tôn trọng các header như Cache-Control, Expires, Set-Cookie và Vary từ upstream. Không dùng proxy_ignore_headers để bỏ qua các chỉ dẫn này nếu chưa hiểu tác động bảo mật và tính đúng đắn của dữ liệu.

### 6.2.1. Phân biệt TTL với thời gian inactive của cache

Trong proxy_cache_path, một số tham số điều khiển dung lượng và vòng đời lưu trữ:

| Tham số | Ý nghĩa |
|---|---|
| levels | Chia file cache vào các cấp thư mục để tránh quá nhiều file trong một thư mục |
| keys_zone | Vùng shared memory lưu metadata và key của cache; dung lượng vùng không phải dung lượng body cache trên đĩa |
| max_size | Mức dung lượng đĩa cache mục tiêu; cache manager có thể xóa object cũ để đưa dung lượng về giới hạn |
| inactive | Thời gian object không được truy cập trước khi bị xem là inactive và có thể bị loại bỏ |
| use_temp_path | Điều khiển nơi Nginx ghi file tạm trước khi đưa vào cache |

**TTL** quyết định response còn mới và được phép dùng theo chính sách cache trong bao lâu. **inactive** đo thời gian object không được truy cập; object có thể bị loại bỏ do inactive ngay cả khi TTL chưa hết. Ngược lại, object có thể hết TTL nhưng vẫn còn trên đĩa cho tới khi được truy cập lại hoặc cache manager dọn dẹp. Vì vậy, không dùng inactive như một cách thay thế TTL.

Nếu cache size thường xuyên chạm max_size và object bị loại bỏ, hit ratio có thể giảm do cache churn. Nếu keys_zone quá nhỏ so với số lượng key, metadata có thể không được lưu như kỳ vọng. Theo dõi cả disk usage, số object, eviction và trạng thái zone nếu nguồn metric hỗ trợ.

### 6.3. Cookie và Authorization làm request không phù hợp cache

Trang cá nhân hóa, trang có session hoặc response phụ thuộc quyền người dùng thường không nên dùng chung cache entry giữa các tài khoản.

Ví dụ có thể bỏ qua cache và không lưu response khi request có Authorization hoặc cookie session:

~~~nginx
location /private/ {
    proxy_cache content_cache;
    proxy_cache_bypass $http_authorization $cookie_session;
    proxy_no_cache $http_authorization $cookie_session;

    proxy_pass http://app_origin;
}
~~~

Hai directive có vai trò khác nhau:

- **proxy_cache_bypass** yêu cầu Nginx không lấy response từ cache cho request phù hợp điều kiện.
- **proxy_no_cache** ngăn response nhận được được lưu vào cache nếu điều kiện đúng.

Chỉ dùng tên cookie đã xác định và kiểm tra chính sách session thực tế. Không giả định mọi cookie đều nhạy cảm hoặc mọi response có cookie đều an toàn để cache. Tránh chia sẻ response cá nhân hóa giữa người dùng.

### 6.4. Vary và response header từ origin

Nếu response phụ thuộc Accept-Encoding, ngôn ngữ hoặc header khác, origin có thể dùng Vary để phân biệt representation. Nginx cần giữ đúng biến thể theo cơ chế cache.

Không xóa hoặc bỏ qua Vary chỉ để tăng hit ratio. Nếu hai request khác nhau về nội dung nhưng dùng chung cache key, cache có thể trả sai phiên bản cho client.

### 6.5. Cache stampede khi nhiều request cùng MISS

Khi một object hết hạn hoặc chưa có trong cache, nhiều request đồng thời có thể cùng gọi origin để lấy một nội dung. Điều này tạo ra đợt tải tăng đột ngột.

Có thể dùng cache lock để chỉ một request đi lấy object trong khi các request khác chờ hoặc xử lý theo chính sách:

~~~nginx
location /assets/ {
    proxy_cache content_cache;
    proxy_cache_lock on;
    proxy_cache_lock_timeout 5s;
    proxy_cache_lock_age 10s;

    proxy_pass http://app_origin;
}
~~~

Các giá trị timeout/age chỉ là ví dụ. Cần chọn dựa trên thời gian origin tạo response và hành vi client. Nếu chờ quá lâu, request có thể timeout; nếu lock age quá ngắn, nhiều request có thể cùng lấy nội dung.

Có thể kết hợp stale serving và background update để giảm thời gian chờ:

~~~nginx
location /assets/ {
    proxy_cache content_cache;
    proxy_cache_background_update on;
    proxy_cache_use_stale error timeout updating
                            http_500 http_502 http_503 http_504;

    proxy_pass http://app_origin;
}
~~~

Khi phù hợp, Nginx có thể trả bản stale trong lúc cập nhật nền hoặc khi origin gặp một số lỗi. Chỉ dùng chính sách này cho nội dung mà nghiệp vụ cho phép phục vụ bản cũ; không áp dụng tùy tiện cho dữ liệu tài khoản, tồn kho hoặc trạng thái giao dịch cần tính mới.

## 7. Đánh giá cache bằng dashboard

Một dashboard hữu ích nên có các biểu đồ cùng khoảng thời gian:

| Biểu đồ | Câu hỏi |
|---|---|
| Strict HIT ratio | Bao nhiêu request cache-eligible có HIT trực tiếp? |
| Cache-served ratio | Bao nhiêu response được phục vụ từ body cache, kể cả stale/revalidated? |
| BYPASS ratio | Bao nhiêu request bỏ qua cache theo chính sách? |
| MISS và EXPIRED rate | Bao nhiêu request cần lấy nội dung mới từ origin? |
| Origin request rate | Backend nhận bao nhiêu request từ proxy? |
| Origin bytes received | Proxy tải bao nhiêu byte từ backend? |
| Upstream response time | Origin phản hồi nhanh hay chậm? |
| Cache size và eviction | Cache có bị thiếu dung lượng hoặc thay thế object thường xuyên? |
| Backend CPU/DB/queue | Lợi ích cache có giảm tải thực tế ở origin không? |

Nếu dữ liệu được chuyển thành metric từ log, nên dùng labels có cardinality thấp như cache status, service, environment và route template. Không đưa URI đầy đủ, query string, session ID hoặc user ID thành label.

Ví dụ, giả sử log pipeline tạo counter tùy biến **nginx_cache_requests_total** với label **cache_status**. Có thể tính strict HIT ratio như sau:

~~~promql
sum(rate(nginx_cache_requests_total{cache_status="HIT"}[5m]))
/
clamp_min(
  sum(rate(nginx_cache_requests_total{
    cache_status=~"HIT|MISS|EXPIRED|STALE|UPDATING|REVALIDATED"
  }[5m])),
  1
)
~~~

Metric này chỉ là ví dụ của một pipeline đã được xây dựng; nó không tự xuất hiện trong mọi Nginx exporter. Dashboard cần ghi rõ mẫu số loại BYPASS và cách phân loại trạng thái.

Khi phân tích, xem đồng thời các đường:

- HIT ratio tăng và origin request rate giảm: dấu hiệu cache giảm được lượt gọi origin.
- HIT ratio tăng nhưng origin bytes không giảm: có thể nội dung lớn vẫn MISS hoặc refresh/revalidation truyền nhiều dữ liệu.
- HIT ratio giảm cùng MISS tăng sau deploy: kiểm tra cache key, TTL, header và thay đổi URI.
- BYPASS tăng: kiểm tra cookie, Authorization, điều kiện bypass và response header.
- HIT ratio cao nhưng backend CPU vẫn cao: có thể workload không cacheable vẫn tốn tài nguyên, hoặc backend có tác vụ nền độc lập.
- Cache size ổn định nhưng MISS cao: có thể object thay đổi liên tục, TTL ngắn hoặc cache key có cardinality cao.

Không đặt mục tiêu hit ratio tối đa bằng mọi giá. Với nội dung cá nhân hóa, giao dịch hoặc dữ liệu cần freshness cao, BYPASS có thể là hành vi đúng. Đánh giá thành công bằng giảm chi phí origin mà vẫn giữ đúng dữ liệu và trải nghiệm.

## 8. Quy trình điều tra khi origin traffic tăng

Khi origin request rate hoặc upstream bytes tăng bất thường, có thể điều tra theo trình tự:

1. Xác định thời điểm bắt đầu tăng và nhóm service/route bị ảnh hưởng.
2. So sánh HIT, MISS, EXPIRED, BYPASS, STALE, UPDATING và REVALIDATED trước/sau.
3. Kiểm tra deploy gần nhất có thay đổi cache key, TTL, response header hoặc URI rewrite không.
4. Kiểm tra phân bố query string, cookie, Authorization và Vary; xác định request nào không thể dùng chung cache.
5. Đối chiếu upstream address, upstream response time và upstream bytes để xem backend nào nhận tải.
6. Kiểm tra cache zone size, inactive time, max_size, disk usage và eviction nếu nguồn số liệu hỗ trợ.
7. Kiểm tra nhiều request cùng MISS cho một object có gây cache stampede hay không.
8. Đối chiếu backend CPU, DB query, queue và lỗi để xác định chi phí origin thực tế.
9. Điều chỉnh một yếu tố chính như TTL, cache key hoặc cache lock trong staging; đo lại cùng workload.
10. Triển khai có theo dõi và so sánh cùng định nghĩa metric sau thay đổi.

Không xóa toàn bộ cache chỉ để “làm sạch” khi chưa đánh giá tác động. Cold cache có thể tạo một đợt MISS lớn và đẩy tải về origin. Nếu cần purge hoặc invalidate, dùng cơ chế đã được thiết kế và giới hạn phạm vi object cần làm mới.

## 9. Bài thực hành: đo cache hit ratio và origin traffic

**Tình huống:** Nginx reverse proxy phục vụ file tĩnh và một số endpoint công khai từ backend. Nhóm vận hành muốn xác định proxy cache có giảm request và byte truyền từ origin hay không.

**Thực hiện:**

1. Chọn một nhóm URL cacheable, có nội dung ổn định và không chứa dữ liệu cá nhân.
2. Cấu hình proxy_cache_path, cache zone, cache key và TTL phù hợp. Xác nhận origin trả header cache đúng.
3. Bật access log có cache status, upstream address/status/timing, body bytes và upstream bytes nếu biến được hỗ trợ.
4. Chạy workload cố định lần đầu để tạo cold cache; ghi số MISS, origin request và byte nhận từ upstream.
5. Lặp lại đúng workload khi cache đã warm; ghi số HIT, origin request, byte từ upstream và thời gian response.
6. Tính strict HIT ratio, cache-served ratio và BYPASS ratio theo định nghĩa đã công bố.
7. Tính byte hit ratio từ body bytes theo cache status; so sánh với upstream bytes nhận được.
8. Thử một request có cookie session hoặc Authorization và xác nhận chính sách bypass/no-cache không làm lộ nội dung cá nhân hóa.
9. Thử nhiều request đồng thời tới một object vừa hết hạn để quan sát cache lock và background update nếu đã cấu hình.
10. Đối chiếu với backend metrics: CPU, request rate, DB queries và upstream latency.
11. Viết kết luận: cache giảm được bao nhiêu request/byte từ origin, nhóm nội dung nào có lợi, nhóm nào cần bypass và rủi ro freshness nào còn lại.

Ví dụ cấu hình minh họa:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx
        levels=1:2
        keys_zone=content_cache:100m
        max_size=10g
        inactive=60m
        use_temp_path=off;

    log_format cache_ops
        '$time_iso8601 request_id=$request_id '
        'uri="$uri" status=$status '
        'cache=$upstream_cache_status '
        'rt=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_time=$upstream_response_time '
        'body_bytes=$body_bytes_sent '
        'upstream_bytes=$upstream_bytes_received';

    upstream app_origin {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        server_name cache.example.test;

        access_log /var/log/nginx/cache-ops.log cache_ops;

        location /assets/ {
            proxy_cache content_cache;
            proxy_cache_key $scheme$proxy_host$request_uri;
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 301 302 10m;
            proxy_cache_valid 404 1m;
            proxy_cache_revalidate on;
            proxy_cache_lock on;
            proxy_cache_background_update on;
            proxy_cache_use_stale error timeout updating
                                    http_500 http_502 http_503 http_504;

            proxy_pass http://app_origin;
        }

        location /private/ {
            proxy_cache content_cache;
            proxy_cache_bypass $http_authorization $cookie_session;
            proxy_no_cache $http_authorization $cookie_session;

            proxy_pass http://app_origin;
        }
    }
}
~~~

Cấu hình trên chỉ là ví dụ để thực hành. Trong môi trường thật, phải kiểm tra cache key, header của origin, quyền truy cập file cache, quyền đọc/ghi thư mục, chính sách cookie/session và tính tương thích với nội dung. Nếu upstream trả dữ liệu cá nhân hóa, cần xác định rõ chính sách không cache hoặc cache theo danh tính đã được xác thực; không dùng chung một cache key cho nhiều người dùng.

**Tiêu chí hoàn thành:**

- Giải thích được HIT, MISS, BYPASS, EXPIRED, STALE, UPDATING và REVALIDATED.
- Tính được strict HIT ratio và nêu rõ mẫu số.
- Phân biệt request hit ratio với byte hit ratio.
- Đo được request và byte đi tới origin bằng log hoặc metric phù hợp.
- Phân biệt được số liệu stub_status, NGINX Plus API và log pipeline.
- Giải thích được ảnh hưởng của cache key, TTL, cookie, Authorization và Vary.
- Đánh giá được cache lock và stale/background update.
- Chứng minh cache giảm tải origin mà vẫn đáp ứng yêu cầu freshness và quyền riêng tư.

## 10. Câu hỏi tự kiểm tra

1. Vì sao cần định nghĩa rõ mẫu số khi tính cache hit ratio?
2. Strict HIT ratio khác cache-served ratio như thế nào?
3. Vì sao request hit ratio cao chưa chắc byte hit ratio cũng cao?
4. BYPASS khác MISS ở điểm nào?
5. REVALIDATED có thể vẫn tạo truy cập origin dù body được lấy từ cache như thế nào?
6. Vì sao stub_status không đủ để tính cache hit ratio?
7. Khi nào cần kết hợp proxy_cache_bypass với proxy_no_cache?
8. Cache key chứa query string có thể làm giảm hit ratio ra sao?
9. Cache lock giúp giảm loại tải đột biến nào ở origin?
10. Vì sao không nên tối ưu hit ratio bằng cách cache mọi response?

Theo dõi cache hiệu quả cần nhìn cả response được phục vụ từ cache và công việc vẫn phải chuyển tới origin. Hãy ghi cache status, byte, upstream timing và trạng thái backend; công bố rõ công thức hit ratio; phân biệt số liệu request với byte; rồi điều chỉnh cache key, TTL và chính sách stale dựa trên yêu cầu nội dung. Một cache tốt làm giảm chi phí origin mà vẫn giữ đúng dữ liệu, quyền truy cập và độ mới mà ứng dụng yêu cầu.
