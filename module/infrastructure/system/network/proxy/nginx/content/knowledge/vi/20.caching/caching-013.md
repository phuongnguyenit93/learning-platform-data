# Quản lý dung lượng, inactive và vòng đời tệp cache

## 1. Vì sao cache cần được quản lý vòng đời?

Trong chương **Bộ nhớ đệm** của module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS. Phạm vi module mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

Sau khi bật `proxy_cache`, Nginx ghi response vào filesystem để tái sử dụng. Nếu không quản lý dung lượng và vòng đời, cache có thể chiếm hết đĩa, làm cạn inode, tạo nhiều file ít được dùng hoặc khiến việc khởi động lại phải nạp metadata quá lâu.

Ba khái niệm thường bị nhầm lẫn:

- **Freshness/TTL** quyết định một response cache còn được xem là mới và có thể trả trực tiếp hay không.
- **`inactive`** quyết định một cache entry không được truy cập bao lâu thì bị loại bỏ, kể cả khi TTL chưa hết.
- **`max_size` và `min_free`** điều khiển cache manager dọn cache khi dung lượng cache quá lớn hoặc filesystem còn quá ít chỗ trống.

Tệp cache hết TTL không nhất thiết bị xóa ngay. Nó có thể vẫn nằm trên đĩa dưới dạng stale để được revalidate hoặc thay thế khi có request mới. Ngược lại, một entry còn fresh vẫn có thể bị xóa nếu không được truy cập đủ lâu hoặc cache manager cần giải phóng dung lượng.

Sau bài này, bạn có thể:

1. Giải thích cấu trúc cache path, cache file và shared memory zone.
2. Phân biệt TTL, `inactive`, `max_size` và `min_free`.
3. Mô tả vai trò cache manager và cache loader.
4. Cấu hình `levels`, `use_temp_path`, `manager_*` và `loader_*`.
5. Ước lượng dung lượng, số entry, inode và vùng nhớ metadata.
6. Quan sát cache files, disk usage, free space và cache status.
7. Lập kế hoạch dọn cache, restart và thay đổi cache path an toàn.
8. Thực hành giới hạn dung lượng và kiểm tra inactive bằng hai cache zone độc lập.

## 2. Một cache entry được lưu ở đâu?

### 2.1. Cache path và cache zone

Nginx proxy cache có hai thành phần lưu trữ:

- **Cache files trên đĩa:** chứa response đã cache.
- **Shared memory zone:** chứa key và metadata giúp worker tra cứu cache entry.

Khai báo `proxy_cache_path` trong context `http`:

```nginx
http {
    proxy_cache_path /var/cache/nginx/catalog
        levels=1:2
        keys_zone=CATALOG:50m
        max_size=5g
        inactive=30m
        use_temp_path=off;
}
```

`proxy_cache_path` không đặt trong `server` hoặc `location`. Cache zone được kích hoạt tại location bằng:

```nginx
location /catalog/ {
    proxy_pass http://catalog_backend;
    proxy_cache CATALOG;
}
```

Một cache zone gắn với một cache path. Có thể khai báo nhiều zone cho các workload có chính sách dung lượng, inactive hoặc cache path khác nhau. Tên zone phải nhất quán giữa `keys_zone` và `proxy_cache`.

### 2.2. Nginx đặt tên file cache như thế nào?

Tên file cache được tạo từ MD5 của cache key. Với cấu hình:

```nginx
proxy_cache_key "$scheme|$host|$request_uri";
```

Nginx tính hash của chuỗi key rồi dùng hash đó để định vị file cache. Nginx không tạo cây thư mục theo URI hoặc tên file do client gửi.

Tham số `levels` chia hash thành các cấp thư mục:

```nginx
proxy_cache_path /var/cache/nginx/cache
    levels=1:2
    keys_zone=MYCACHE:20m;
```

Một cấu trúc minh họa:

```text
/var/cache/nginx/cache/
└── c/
    └── 29/
        └── b7f54b2df7773722d382f4809d65029c
```

`levels=1:2` tạo một cấp thư mục lấy một ký tự hash và một cấp lấy hai ký tự tiếp theo. Có thể dùng tối đa ba cấp; mỗi cấp có độ sâu một hoặc hai ký tự. Chia thư mục giúp tránh đặt quá nhiều file trong cùng một thư mục.

Không nên cố tìm cache entry bằng cách đoán tên file từ URI. Hãy dùng cache key, log và công cụ kiểm tra dung lượng để vận hành.

### 2.3. keys_zone không chứa toàn bộ response

Ví dụ `keys_zone=CATALOG:50m` cấp 50 MB shared memory cho metadata/key của zone. Nội dung response vẫn nằm trên đĩa.

Tài liệu Nginx mô tả mức tham khảo khoảng 8.000 cache key trên mỗi MB shared memory zone ở bản open source; con số thực tế thay đổi theo phiên bản, cấu trúc metadata và cách dùng. Không lấy con số này làm bảo đảm capacity. Theo dõi số entry và mức sử dụng bộ nhớ khi workload tăng.

| Thành phần | Nơi lưu | Chứa gì? |
| --- | --- | --- |
| Cache response | Filesystem | Header và body response đã cache |
| Cache key/index metadata | Shared memory zone | Key, trạng thái và metadata tra cứu |
| Temporary file | Cache path hoặc proxy temp path | Response đang được ghi trước khi hoàn tất |
| Log | Access/error log | Trạng thái cache và lỗi vận hành |

## 3. Vòng đời của một cache file

### 3.1. Từ request đầu tiên tới cache HIT

Một vòng đời đơn giản:

```mermaid
flowchart TD
    A["Client request"] --> B["Tính cache key"]
    B --> C{"Cache entry tồn tại và fresh?"}
    C -->|Có| D["Trả response HIT"]
    C -->|Không| E["Gửi request tới upstream"]
    E --> F{"Response có đủ điều kiện cache?"}
    F -->|Không| G["Trả response, không lưu"]
    F -->|Có| H["Ghi temporary cache file"]
    H --> I["Hoàn tất và rename vào cache path"]
    I --> J["Cập nhật metadata trong keys_zone"]
    J --> K["Request sau có thể HIT"]
```

Nginx ghi response vào temporary file trước, sau đó rename file vào vị trí cache cuối cùng. Rename trên cùng filesystem thường rẻ hơn copy file. Vì vậy, tài liệu Nginx khuyến nghị cache path và thư mục temporary file nên nằm trên cùng filesystem khi dùng temporary path riêng.

### 3.2. Khi entry hết TTL

TTL là thời hạn freshness. Khi entry hết hạn:

1. File cache có thể vẫn còn trên đĩa.
2. Request tiếp theo xem entry là stale.
3. Nginx có thể lấy response mới từ upstream.
4. Nếu bật `proxy_cache_revalidate` và có validator, Nginx có thể gửi conditional request.
5. Nếu upstream trả `304 Not Modified`, Nginx có thể tiếp tục dùng body đã lưu và cập nhật freshness.
6. Nếu upstream trả nội dung mới và response đủ điều kiện cache, entry được cập nhật.

Ví dụ:

```nginx
location /catalog/ {
    proxy_pass http://catalog_backend;
    proxy_cache CATALOG;
    proxy_cache_valid 200 5m;
    proxy_cache_revalidate on;
}
```

`proxy_cache_valid 200 5m` điều khiển freshness của response 200 trong trường hợp không có chính sách expiration từ upstream có hiệu lực. `proxy_cache_revalidate on` cho phép xác thực lại entry hết hạn bằng `If-Modified-Since` hoặc `If-None-Match` khi có validator phù hợp.

### 3.3. Cache file hết hạn không đồng nghĩa file bị xóa

Phân biệt ba trạng thái:

| Trạng thái | Ý nghĩa | Có thể còn trên đĩa? |
| --- | --- | --- |
| Fresh | Còn thời hạn sử dụng | Có |
| Stale/expired | Hết freshness, cần fetch hoặc revalidate | Có |
| Evicted/deleted | Đã bị cache manager hoặc quy trình dọn loại bỏ | Không |

Nếu response stale được phép dùng trong điều kiện lỗi hoặc update, Nginx có thể tiếp tục trả bản cũ theo policy:

```nginx
proxy_cache_use_stale error timeout updating
    http_500 http_502 http_503 http_504;
```

Stale là chiến lược phục vụ dữ liệu cũ trong điều kiện đã chỉ định; nó không bảo đảm file stale luôn còn trên đĩa. Cache manager vẫn có thể xóa entry vì `inactive`, `max_size` hoặc `min_free`.

## 4. inactive: loại bỏ entry ít được truy cập

### 4.1. inactive đo thời gian không được truy cập

`inactive` là tham số của `proxy_cache_path`:

```nginx
proxy_cache_path /var/cache/nginx/cache
    keys_zone=MYCACHE:20m
    inactive=30m;
```

Nếu cache data không được truy cập trong khoảng thời gian `inactive`, entry sẽ bị loại khỏi cache **bất kể response còn fresh hay đã stale**. Giá trị mặc định là 10 phút nếu không khai báo `inactive`.

Ví dụ:

- Response có TTL 24 giờ.
- `inactive=30m`.
- Không ai truy cập entry trong 30 phút.
- Cache manager có thể xóa entry dù response vẫn còn fresh theo TTL.

Nếu entry được truy cập thường xuyên, nó có thể tồn tại trên đĩa lâu hơn TTL. Khi đó, request sau TTL vẫn phải revalidate hoặc lấy nội dung mới trước khi được trả như một HIT fresh.

### 4.2. inactive không phải TTL và không phải max age

| Cấu hình | Câu hỏi được trả lời |
| --- | --- |
| `proxy_cache_valid 200 10m` | Response 200 được xem là fresh trong bao lâu? |
| `inactive=30m` | Không được truy cập bao lâu thì entry bị loại khỏi cache? |
| `max_size=5g` | Cache manager cố giữ tổng dung lượng cache trong giới hạn nào? |
| `min_free=1g` | Filesystem cần giữ tối thiểu bao nhiêu dung lượng trống? |

Không đặt `inactive` ngắn chỉ để ép TTL. Nếu mục tiêu là nội dung hết hạn nhanh, hãy đặt TTL phù hợp bằng `proxy_cache_valid` hoặc header cache của upstream. Nếu mục tiêu là dọn các entry hiếm khi dùng, điều chỉnh `inactive`.

### 4.3. Chọn inactive theo workload

| Loại nội dung | Đặc điểm truy cập | Cách cân nhắc |
| --- | --- | --- |
| Catalog công khai | Nhiều request lặp lại, có thể ít truy cập theo mùa | `inactive` theo chu kỳ truy cập dự kiến |
| File tải xuống phổ biến | Có thể được tải nhiều lần trong một khoảng ngắn | Giữ entry đủ lâu để tận dụng lượt truy cập tiếp theo |
| API ít dùng | Nhiều key chỉ được gọi một lần | Chọn inactive ngắn hoặc cân nhắc `proxy_cache_min_uses` |
| Báo cáo theo ngày | Có thể chỉ được xem vào một khung giờ | Inactive phải bao phủ khoảng cách giữa các lần xem |
| Nội dung phiên/user | Không nên chia sẻ cache nếu phụ thuộc danh tính | Thiết kế cache riêng hoặc không cache |

Không có một giá trị inactive phù hợp cho mọi hệ thống. Đo khoảng cách giữa các lần truy cập cùng key, kích thước working set và chi phí fetch lại từ backend.

### 4.4. proxy_cache_min_uses giảm entry chỉ dùng một lần

`proxy_cache_min_uses` đặt số request tối thiểu trước khi response được cache:

```nginx
location /reports/ {
    proxy_pass http://report_backend;
    proxy_cache MYCACHE;
    proxy_cache_min_uses 3;
    proxy_cache_valid 200 10m;
}
```

Với cấu hình này, response chỉ được cache sau khi key được request đủ số lần. Các request đầu tiên vẫn đi tới upstream. Directive này có thể giảm cache pollution khi có nhiều URL chỉ được gọi một lần, nhưng tăng số lần backend phải xử lý trước khi entry được tạo.

## 5. max_size và min_free: quản lý dung lượng đĩa

### 5.1. max_size là giới hạn mục tiêu cho cache

Ví dụ:

```nginx
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=CATALOG:50m
    max_size=5g
    inactive=30m;
```

`max_size=5g` đặt ngưỡng dung lượng cache mà cache manager theo dõi. Khi cache vượt ngưỡng, cache manager loại bỏ dữ liệu ít được dùng gần đây nhất (LRU) theo từng vòng xử lý.

Không nên hiểu `max_size` là hard quota đồng bộ chính xác từng byte. Cache manager làm việc nền theo chu kỳ; dung lượng có thể vượt ngưỡng tạm thời trước khi các vòng dọn hoàn tất. Hãy chừa headroom cho temporary files, response đang ghi, log, dữ liệu ứng dụng và các workload khác trên filesystem.

### 5.2. min_free giữ dung lượng trống cho filesystem

`min_free` đặt mức dung lượng trống tối thiểu cần giữ trên filesystem chứa cache. Ví dụ:

```nginx
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=CATALOG:50m
    max_size=5g
    min_free=2g
    inactive=30m;
```

Hai tham số khác nhau:

- `max_size=5g`: giới hạn mục tiêu cho dữ liệu cache.
- `min_free=2g`: yêu cầu filesystem giữ tối thiểu 2 GB trống; khi free space xuống dưới ngưỡng, cache manager dọn LRU.

`min_free` được hỗ trợ từ Nginx 1.19.1. Kiểm tra phiên bản trước khi dùng; bản cũ có thể báo lỗi cấu hình nếu không nhận directive này.

Không đặt `min_free` lớn hơn khả năng thực tế của volume. Nếu filesystem có tổng dung lượng 10 GB nhưng ứng dụng khác cần 7 GB, đặt `min_free=5g` có thể khiến cache liên tục bị dọn.

### 5.3. LRU eviction

Khi cần giảm dung lượng cache hoặc khôi phục free space, cache manager loại bỏ dữ liệu theo thứ tự ít được sử dụng gần đây nhất. Đây là eviction theo hoạt động truy cập, không phải thứ tự TTL ngắn nhất.

Một entry có TTL dài vẫn có thể bị xóa nếu ít được truy cập. Một entry gần hết TTL nhưng đang được truy cập thường xuyên có thể được giữ lại cho đến khi cần revalidate hoặc cache manager cần chỗ.

Do đó, cache hit ratio phụ thuộc cả freshness lẫn working set và dung lượng đĩa. Nếu cache quá nhỏ so với tập key hoạt động, entry bị đẩy ra rồi lại phải fetch, làm tăng churn.

### 5.4. Dung lượng cache và inode

Filesystem có hai loại tài nguyên cần theo dõi:

- **Dung lượng byte:** tổng kích thước file cache.
- **Inode:** số lượng file/directory có thể tạo.

Một cache chứa hàng triệu file nhỏ có thể hết inode dù `df -h` vẫn còn nhiều GB. Kiểm tra cả hai:

```bash
df -h /var/cache/nginx
df -i /var/cache/nginx
du -sh /var/cache/nginx
```

`du` cho biết dung lượng cây thư mục đang dùng; `df` cho biết tình trạng filesystem; `df -i` cho biết inode còn lại. Cần xem cả cache files lẫn temporary files, không chỉ số liệu trong shared memory zone.

## 6. Cache manager và cache loader

### 6.1. Cache manager dọn dữ liệu nền

Nginx tạo một cache manager process để theo dõi `max_size` và `min_free`. Khi cache vượt ngưỡng hoặc filesystem thiếu free space, manager xóa các entry LRU theo từng vòng.

Các tham số điều khiển nhịp dọn:

| Tham số | Mặc định | Ý nghĩa |
| --- | ---: | --- |
| `manager_files` | 100 | Số item tối đa xóa trong một vòng |
| `manager_threshold` | 200 ms | Thời lượng tối đa của một vòng |
| `manager_sleep` | 50 ms | Thời gian nghỉ giữa các vòng |

Ví dụ:

```nginx
proxy_cache_path /var/cache/nginx/cache
    keys_zone=MYCACHE:50m
    max_size=10g
    manager_files=200
    manager_threshold=200ms
    manager_sleep=50ms;
```

Tăng `manager_files` có thể giúp dọn nhanh hơn khi cache tăng đột biến, nhưng cũng có thể làm tăng I/O và hoạt động filesystem. Giảm quá thấp có thể khiến cache vượt `max_size` lâu hơn. Chỉ điều chỉnh sau khi quan sát tốc độ ghi, độ trễ I/O và tốc độ dọn thực tế.

Các tham số `manager_files`, `manager_threshold` và `manager_sleep` xuất hiện từ Nginx 1.11.5.

### 6.2. Cache loader nạp metadata sau restart

Cache files có thể vẫn tồn tại trên đĩa sau khi Nginx restart nếu cache path và filesystem được giữ nguyên. Khi khởi động, Nginx cần nạp metadata của các file cache cũ vào shared memory zone để tra cứu.

Cache loader bắt đầu khoảng một phút sau khi Nginx khởi động và nạp theo từng vòng. Các tham số:

| Tham số | Mặc định | Ý nghĩa |
| --- | ---: | --- |
| `loader_files` | 100 | Số item tối đa nạp trong một vòng |
| `loader_threshold` | 200 ms | Thời lượng tối đa của một vòng |
| `loader_sleep` | 50 ms | Thời gian nghỉ giữa các vòng |

Ví dụ:

```nginx
proxy_cache_path /var/cache/nginx/cache
    keys_zone=MYCACHE:50m
    max_size=10g
    loader_files=200
    loader_threshold=200ms
    loader_sleep=50ms;
```

Loader khôi phục metadata từ cache files có sẵn; nó không gọi upstream để tạo lại response. Cache lớn với hàng triệu file có thể cần thời gian để loader quét và nạp. Đừng đánh giá cache sau restart chỉ từ vài giây đầu; theo dõi log và cache status trong giai đoạn khởi động.

Các tham số `loader_files`, `loader_threshold` và `loader_sleep` cũng xuất hiện từ Nginx 1.11.5.

### 6.3. Không nhầm cache manager với cache loader

| Process | Công việc | Khi nào hữu ích |
| --- | --- | --- |
| Cache manager | Dọn entry inactive/LRU để đáp ứng dung lượng và free space | Cache tăng quá ngưỡng hoặc cần giải phóng đĩa |
| Cache loader | Đọc cache files có sẵn và đưa metadata vào zone | Sau khi Nginx khởi động lại |

Manager quản lý việc loại bỏ; loader khôi phục chỉ mục. Cả hai hoạt động theo vòng có giới hạn để tránh chiếm toàn bộ tài nguyên trong một lần xử lý.

## 7. Temporary files và filesystem

### 7.1. Nginx ghi response qua temporary file

Khi upstream trả response cacheable, Nginx có thể ghi response vào temporary file rồi rename vào cache path sau khi hoàn tất. Thư mục tạm được xác định bởi `use_temp_path` và `proxy_temp_path`.

Mặc định `use_temp_path` là `on`, khi đó Nginx dùng `proxy_temp_path` cho location. Nếu đặt `off`, temporary files được ghi trực tiếp trong cache directory:

```nginx
proxy_cache_path /var/cache/nginx/cache
    levels=1:2
    keys_zone=MYCACHE:20m
    use_temp_path=off;
```

Nếu temporary path và cache path nằm trên hai filesystem khác nhau, Nginx phải copy dữ liệu qua thay vì rename rẻ trên cùng filesystem. Với response lớn, việc copy có thể tăng I/O và dung lượng tạm cần thiết.

### 7.2. Chọn cache filesystem

Khi thiết kế cache storage, cân nhắc:

- Đặt cache trên volume có dung lượng và IOPS phù hợp.
- Không để cache chiếm hết filesystem chứa hệ điều hành, log hoặc database.
- Chừa dung lượng cho temporary files và response đang ghi.
- Theo dõi inode, không chỉ byte.
- Dùng mount ổn định nếu cần giữ cache qua restart/redeploy.
- Với container, khai báo volume/cache mount và quyền worker rõ ràng.
- Nếu cache là dữ liệu có thể tái tạo, xác định rõ tác động khi volume bị xóa hoặc node thay thế.

Cache là bản sao có thể tái tạo từ upstream, nhưng mất cache có thể làm tăng tải backend đột ngột. Khi xóa cache lớn, cân nhắc warm-up hoặc rate limit để tránh cache stampede sau đó.

### 7.3. Quyền truy cập cache directory

Worker/cache manager phải có quyền truy cập cache directory và các thư mục cha. Ví dụ worker `www-data`:

```bash
sudo install -d -o www-data -g www-data -m 0750 /var/cache/nginx/cache
```

Không dùng `chmod -R 777`. Nếu cache directory bị `Permission denied`, kiểm tra owner/group/mode, ACL, SELinux/AppArmor, systemd sandbox và container mount.

## 8. Ước lượng dung lượng và cardinality

### 8.1. Ước lượng working set

Bắt đầu bằng ước lượng:

```text
cache working set
≈ số cache key thường xuyên được truy cập
  × kích thước response trung bình
```

Ví dụ 30.000 key hoạt động, response trung bình 80 KB:

```text
30.000 × 80 KB ≈ 2.4 GB
```

Đây là ước lượng sơ bộ. Cần cộng overhead filesystem, cache metadata, temporary files, response có kích thước lớn, biến thể theo query/header và dung lượng dự phòng.

### 8.2. Cardinality của cache key

Một endpoint có thể tạo nhiều cache key do:

- Path và query string.
- Host/virtual host.
- Ngôn ngữ qua `Vary: Accept-Language`.
- Định dạng response theo `Accept`.
- Các dimension khác được đưa vào key.

Key cardinality tăng làm tăng số cache files, inode, metadata và khả năng cache pollution. Không thêm mọi header vào key một cách tùy tiện; chỉ đưa vào các chiều thực sự làm thay đổi response và bảo đảm backend có hợp đồng `Vary` đúng.

### 8.3. Chọn zone và disk budget riêng

Ví dụ một máy có volume cache 20 GB. Không nên đặt `max_size=20g` nếu volume còn phải chứa temporary files hoặc dữ liệu khác. Có thể dành 12 GB làm mục tiêu cache, 2 GB free-space floor và phần còn lại làm headroom; các con số cần dựa trên workload, không phải mặc định áp dụng cho mọi hệ thống.

Ví dụ:

```nginx
proxy_cache_path /mnt/nginx-cache/catalog
    levels=1:2
    keys_zone=CATALOG:100m
    max_size=12g
    min_free=2g
    inactive=2h
    use_temp_path=off;
```

Trước khi dùng `min_free`, xác nhận Nginx từ 1.19.1 trở lên. Cần đo working set thực tế và theo dõi eviction; nếu cache manager liên tục xóa rồi tạo lại cùng key, tăng dung lượng hoặc giảm cardinality/TTL/entry size theo yêu cầu nghiệp vụ.

## 9. Quan sát và chẩn đoán vòng đời cache

### 9.1. Cache status trong access log

Dùng `$upstream_cache_status`:

```nginx
log_format cache_lifecycle
    '$time_iso8601 "$request" status=$status '
    'cache=$upstream_cache_status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time '
    'upstream_time="$upstream_response_time"';

server {
    access_log /var/log/nginx/cache-lifecycle.log cache_lifecycle;
}
```

Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `MISS` | Không có entry dùng được; lấy response từ upstream |
| `HIT` | Trả response từ cache |
| `EXPIRED` | Entry đã hết freshness và cần cập nhật |
| `STALE` | Trả response cũ theo policy cho phép |
| `UPDATING` | Trả stale trong lúc entry được cập nhật |
| `REVALIDATED` | Entry stale được xác thực lại và vẫn dùng được |
| `BYPASS` | Request bỏ qua cache theo điều kiện |
| `-` | Không có trạng thái cache tương ứng |

### 9.2. Theo dõi dung lượng và inode

Các lệnh Linux thường dùng:

```bash
df -h /var/cache/nginx
df -i /var/cache/nginx
du -sh /var/cache/nginx
find /var/cache/nginx -type f | wc -l
```

- `df -h`: dung lượng và free space của filesystem.
- `df -i`: inode còn lại.
- `du -sh`: tổng dung lượng cây cache.
- `find ... | wc -l`: số file hiện có, có thể tốn I/O với cây rất lớn.

Với cache hàng triệu file, tránh chạy `find` toàn cây liên tục trong giờ cao điểm. Dùng metrics filesystem, dashboard hoặc job kiểm kê có giới hạn tần suất.

### 9.3. Cache manager không dọn đủ nhanh

Triệu chứng: `du` cho thấy cache vẫn vượt `max_size` trong một khoảng thời gian.

Kiểm tra:

1. Manager có đang chạy và có lỗi filesystem không?
2. `manager_files`, `manager_threshold`, `manager_sleep` có quá thấp so với tốc độ tạo file?
3. Disk I/O có bị nghẽn?
4. Temporary files có chiếm nhiều dung lượng?
5. Cache path có chứa file khác ngoài cache?
6. Có nhiều cache zone hoặc process khác dùng chung filesystem?

Không tăng `manager_files` quá lớn ngay lập tức; thay đổi có thể tạo burst xóa file và I/O. Điều chỉnh từng bước và đo tác động.

### 9.4. Cache loader mất nhiều thời gian sau restart

Nếu cache path có rất nhiều file, loader cần quét và nạp metadata theo vòng. Kiểm tra startup log, tốc độ filesystem và số entry. Không xóa cache files chỉ để làm loader nhanh hơn nếu backend không đủ capacity chịu cache cold start.

Nếu cache không cần tồn tại sau deploy, có thể chọn chiến lược cache path mới theo release hoặc dọn cache có kiểm soát, nhưng phải lập kế hoạch warm-up và bảo vệ backend khỏi lượng MISS tăng đột ngột.

### 9.5. Phân biệt lỗi dung lượng với lỗi quyền

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Cache không ghi thêm file | Disk full, inode full, permission denied | `df -h`, `df -i`, error log |
| Cache vượt `max_size` | Manager dọn theo chu kỳ, tốc độ ghi lớn | Theo dõi `du`, manager log và I/O |
| Cache entries biến mất dù TTL còn dài | `inactive` hoặc LRU eviction | Kiểm tra truy cập, `inactive`, `max_size`, `min_free` |
| Nhiều MISS sau restart | Loader chưa nạp xong, cache path mới hoặc cache file không còn | Startup log, cache path và filesystem mount |
| Một số node có HIT, node khác MISS | Cache local từng node hoặc path không chia sẻ | Kiểm tra topology và cache volume |
| Cache directory có nhiều file tạm | Response lớn/chưa hoàn tất hoặc temp path riêng | Kiểm tra `use_temp_path`, `proxy_temp_path`, upstream |
| Cache hit ratio giảm liên tục | Working set lớn, key cardinality cao, eviction | Key design, TTL, `inactive`, disk budget |
| `min_free` liên tục kích hoạt | Volume còn ít chỗ hoặc ngưỡng đặt quá cao | `df -h`, dung lượng các workload cùng volume |

## 10. Dọn cache và thay đổi cache path an toàn

### 10.1. Không xóa thủ công file cache đang được sử dụng

Không dùng lệnh xóa đệ quy trên cache directory đang được Nginx phục vụ như một cách dọn thường xuyên. Xóa file ngoài cơ chế quản lý có thể làm lệch trạng thái metadata, tạo lỗi cạnh tranh với worker hoặc gây I/O đột biến.

Ưu tiên:

- Để `inactive`, `max_size` và `min_free` điều khiển eviction tự động.
- Dùng TTL/revalidation để điều khiển freshness.
- Dùng key versioning khi nội dung thay đổi theo release.
- Nếu cần xóa toàn bộ cache, lập kế hoạch dừng hoặc cô lập instance, xác minh đúng cache path, dọn có kiểm soát rồi khởi động lại và warm-up.

### 10.2. Đổi cache path

Khi đổi `proxy_cache_path`, Nginx sẽ dùng path mới. Cache cũ không tự động được chuyển sang path mới. Nếu giữ path cũ, dữ liệu có thể vẫn còn trên đĩa nhưng không được zone mới sử dụng.

Quy trình thay đổi:

1. Ghi nhận cấu hình zone, path, dung lượng và quyền hiện tại.
2. Tạo cache directory mới với owner/group/mode đúng.
3. Kiểm tra mount, free space, inode và policy bảo mật.
4. Thay đổi `proxy_cache_path` và zone reference trong cấu hình được quản lý.
5. Chạy `nginx -t`.
6. Reload đúng instance.
7. Theo dõi MISS, backend load, disk usage và error log.
8. Chỉ dọn path cũ sau khi xác minh không còn instance nào sử dụng và có kế hoạch phục hồi phù hợp.

Không dùng `mv` một cây cache đang hoạt động sang filesystem khác rồi giả định mọi file/metadata được giữ nguyên và worker không bị ảnh hưởng.

### 10.3. Cache purge và phiên bản triển khai

Directive `proxy_cache_purge` trong tài liệu Nginx chính thức hiện được đánh dấu là chức năng thuộc commercial subscription. Không giả định directive này có sẵn trong mọi bản Nginx open source.

Một cách triển khai phổ biến là version hóa URL/key của tài nguyên bất biến, ví dụ `/assets/app.a1b2c3.js`; release mới có key mới nên không phụ thuộc vào việc xóa từng file cache cũ. Với nội dung động cần invalidation tức thời, thiết kế API purge được bảo vệ hoặc cơ chế quản lý cache phù hợp với phiên bản/module được triển khai.

Không công khai endpoint purge mà không xác thực và giới hạn quyền; kẻ tấn công có thể làm cache miss hàng loạt và tăng tải backend.

## 11. Lab: quan sát max_size và inactive bằng hai cache zone

Lab tạo backend Python trả timestamp và body có kích thước điều khiển được. Nginx có hai cache zone riêng:

- `SIZE`: `max_size` nhỏ để quan sát cache manager dọn entry LRU.
- `IDLE`: `inactive` ngắn để quan sát entry bị xóa dù TTL vẫn còn.

Chạy trong Linux lab có Nginx và Python. Thay user/group `www-data` bằng danh tính worker thực tế.

### 11.1. Tạo backend

```bash
mkdir -p /tmp/nginx-cache-lifecycle-lab
cd /tmp/nginx-cache-lifecycle-lab
```

Tạo file `backend.py`:

```python
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)

        try:
            requested_size = int(query.get("bytes", ["1024"])[0])
        except ValueError:
            requested_size = 1024

        size = max(128, min(requested_size, 256 * 1024))
        generated = datetime.now(timezone.utc).isoformat()
        prefix = (
            f"path={parsed.path}\n"
            f"query={parsed.query}\n"
            f"generated_at={generated}\n"
        ).encode("utf-8")

        body = (prefix + b"x" * size)[:size]
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        # Không gửi Cache-Control/Expires để dùng proxy_cache_valid.
        self.end_headers()
        self.wfile.write(body)
        print(f"generated {self.path} at {generated}, bytes={len(body)}")

    def log_message(self, fmt, *args):
        print(fmt % args)

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 19081), Handler)
    print("backend listening on 127.0.0.1:19081")
    server.serve_forever()
```

Chạy backend trong terminal riêng:

```bash
python3 backend.py
```

Backend chỉ bind loopback và không có authentication; chỉ dùng trong lab cục bộ.

### 11.2. Tạo hai cache directory

Ví dụ worker user/group là `www-data`:

```bash
sudo install -d -o www-data -g www-data -m 0750 /tmp/nginx-cache-lifecycle-lab/size
sudo install -d -o www-data -g www-data -m 0750 /tmp/nginx-cache-lifecycle-lab/idle
```

Nếu worker chạy bằng user khác, thay owner/group tương ứng. Không cấp quyền `0777`.

### 11.3. Cấu hình Nginx lab

Tạo `/tmp/nginx-cache-lifecycle-lab.conf`:

```nginx
user www-data www-data;
worker_processes 1;
pid /tmp/nginx-cache-lifecycle-lab.pid;
error_log /tmp/nginx-cache-lifecycle-lab-error.log info;

events {
    worker_connections 256;
}

http {
    proxy_cache_path /tmp/nginx-cache-lifecycle-lab/size
        levels=1:2
        keys_zone=SIZE:10m
        max_size=2m
        inactive=10m
        manager_files=20
        manager_threshold=100ms
        manager_sleep=50ms
        use_temp_path=off;

    proxy_cache_path /tmp/nginx-cache-lifecycle-lab/idle
        levels=1:2
        keys_zone=IDLE:10m
        max_size=50m
        inactive=20s
        manager_files=20
        manager_threshold=100ms
        manager_sleep=50ms
        use_temp_path=off;

    log_format lifecycle_lab
        '$time_iso8601 "$request" status=$status '
        'cache=$upstream_cache_status '
        'upstream="$upstream_addr" '
        'request_time=$request_time';

    access_log /tmp/nginx-cache-lifecycle-lab-access.log lifecycle_lab;

    server {
        listen 127.0.0.1:18085;
        server_name localhost;

        location /size/ {
            proxy_pass http://127.0.0.1:19081;

            proxy_cache SIZE;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_valid 200 10m;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location /idle/ {
            proxy_pass http://127.0.0.1:19081;

            proxy_cache IDLE;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_valid 200 10m;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

Hai zone có TTL 10 phút nhưng `inactive` khác nhau. `SIZE` có max size 2 MB; `IDLE` có inactive 20 giây. Đây là cấu hình cấp `main` độc lập; không dán nguyên khối `events`/`http` vào Nginx production đang chạy.

Kiểm tra và khởi động instance lab:

```bash
sudo nginx -t -c /tmp/nginx-cache-lifecycle-lab.conf
sudo nginx -c /tmp/nginx-cache-lifecycle-lab.conf
```

### 11.4. Quan sát cache HIT của zone IDLE

Gửi request đầu tiên:

```bash
curl -i "http://127.0.0.1:18085/idle/item?id=1"
```

Kỳ vọng `X-Cache-Status: MISS`. Gửi lại cùng request:

```bash
curl -i "http://127.0.0.1:18085/idle/item?id=1"
```

Kỳ vọng `HIT` và timestamp trong body giữ nguyên.

### 11.5. Quan sát inactive dù TTL chưa hết

Chờ lâu hơn 20 giây:

```bash
sleep 35
```

Gửi lại đúng URI:

```bash
curl -i "http://127.0.0.1:18085/idle/item?id=1"
```

Kỳ vọng entry đã bị cache manager loại do `inactive`, nên request phải lấy response mới và thường hiển thị `MISS`. TTL 10 phút vẫn chưa hết; đây là bằng chứng `inactive` độc lập với freshness. Việc xóa diễn ra theo vòng manager nên có thể cần chờ thêm một vài chu kỳ trên máy bận.

### 11.6. Làm SIZE vượt max_size

Mỗi response có khoảng 128 KB. Tạo nhiều key khác nhau bằng query `id`:

```bash
for i in $(seq 1 60); do
    curl -sS -o /dev/null \
      "http://127.0.0.1:18085/size/item?id=$i&bytes=131072"
done
```

Tổng response lý thuyết lớn hơn 7 MB trong khi `max_size=2m`. Cache manager sẽ dọn entry LRU theo các vòng để đưa cache về ngưỡng mục tiêu. Đợi một vài giây rồi kiểm tra:

```bash
du -sh /tmp/nginx-cache-lifecycle-lab/size
find /tmp/nginx-cache-lifecycle-lab/size -type f | wc -l
df -h /tmp/nginx-cache-lifecycle-lab
df -i /tmp/nginx-cache-lifecycle-lab
```

Dung lượng quan sát có thể cao hơn 2 MB trong thời gian ngắn do manager làm việc nền, temporary files và thời điểm đo. Không kỳ vọng giới hạn hard cap chính xác tức thời.

Thử lại key cũ:

```bash
curl -i "http://127.0.0.1:18085/size/item?id=1&bytes=131072"
```

Nếu entry đã bị LRU eviction, request sẽ MISS và backend tạo response mới. Entry nào bị giữ lại phụ thuộc thứ tự truy cập và nhịp manager.

### 11.7. Đọc log và dừng lab

```bash
tail -n 50 /tmp/nginx-cache-lifecycle-lab-access.log
tail -n 50 /tmp/nginx-cache-lifecycle-lab-error.log
```

Đối chiếu `HIT`, `MISS`, timestamp, dung lượng và số file. Dừng instance Nginx lab:

```bash
sudo nginx -s quit -c /tmp/nginx-cache-lifecycle-lab.conf
```

Dừng Python server bằng Ctrl+C. Chỉ xóa thư mục lab sau khi chắc chắn đúng dữ liệu thử nghiệm và không còn process sử dụng.

## 12. Bài tập thực hành

### Bài tập A — TTL còn nhưng entry bị xóa

Một response có `proxy_cache_valid 200 24h`, cache path có `inactive=30m`. Không có request nào truy cập key trong 45 phút.

**Câu hỏi:** entry có thể bị xóa không?

**Đáp án:** Có. `inactive` loại entry không được truy cập trong 30 phút bất kể response còn fresh. TTL và inactive điều khiển hai khía cạnh khác nhau.

### Bài tập B — Entry stale vẫn còn trên đĩa

Response có TTL 5 phút. Sau 8 phút, `du` vẫn cho thấy cache directory có file tương ứng.

**Câu hỏi:** điều này có sai không?

**Đáp án:** Không. TTL hết chỉ khiến entry stale; file không nhất thiết bị xóa ngay. Request tiếp theo có thể revalidate/fetch hoặc dùng stale theo policy. Cache manager sẽ xóa theo inactive hoặc dung lượng khi cần.

### Bài tập C — max_size và min_free

Filesystem có 20 GB. Cache đặt `max_size=8g min_free=3g`. Một workload khác ghi thêm dữ liệu khiến free space giảm xuống 2 GB.

**Câu hỏi:** cache manager sẽ quan tâm điều kiện nào?

**Đáp án:** Free space đã thấp hơn `min_free=3g`, nên manager có thể xóa dữ liệu cache LRU để khôi phục free space. `max_size` và `min_free` là hai điều kiện độc lập.

### Bài tập D — keys_zone không phải disk quota

Cấu hình `keys_zone=STATIC:100m max_size=10g`.

**Câu hỏi:** có nghĩa cache chỉ dùng 100 MB không?

**Đáp án:** Không. 100 MB là shared memory zone cho metadata/key; `max_size=10g` là ngưỡng dung lượng cache trên filesystem.

### Bài tập E — Cache vượt max_size

Sau khi nạp nhiều file, `du` cho thấy cache 2.4 GB dù `max_size=2g`.

**Câu hỏi:** có nhất thiết cấu hình sai?

**Đáp án:** Không nhất thiết. Cache manager dọn nền theo vòng, nên dung lượng có thể vượt ngưỡng tạm thời. Kiểm tra manager hoạt động, disk I/O, temporary files và xu hướng dung lượng theo thời gian.

### Bài tập F — Cache loader sau restart

Nginx khởi động lại, cache files vẫn nằm trên volume nhưng vài giây đầu có nhiều MISS.

**Câu hỏi:** cần kiểm tra gì?

**Đáp án:** Cache loader bắt đầu khoảng một phút sau startup và nạp metadata theo từng vòng. Kiểm tra cache path, zone, startup log, số file và thời gian loader hoàn tất trước khi kết luận cache bị mất.

### Bài tập G — Hết inode trước hết dung lượng

`df -h` cho thấy còn 40% dung lượng nhưng request cache mới không ghi được file. `df -i` báo 100% inode.

**Câu hỏi:** hướng xử lý?

**Đáp án:** Filesystem hết inode do số lượng file quá lớn. Cần giảm cardinality/cache entry, điều chỉnh inactive/max_size, dùng filesystem phù hợp và theo dõi inode; tăng dung lượng byte đơn thuần không giải quyết được inode exhaustion.

## 13. Checklist vận hành cache

- [ ] `proxy_cache_path` được khai báo trong context `http`.
- [ ] Cache path nằm trên volume có dung lượng, IOPS và inode phù hợp.
- [ ] Worker/cache manager có quyền truy cập cache path và thư mục cha.
- [ ] `keys_zone` được sizing theo số lượng key, không nhầm với disk quota.
- [ ] `levels` phù hợp với số file và cấu trúc filesystem.
- [ ] `use_temp_path` được chọn có xét đến cùng/khác filesystem.
- [ ] `inactive` phản ánh khoảng cách giữa các lần truy cập cùng key.
- [ ] TTL được quản lý riêng bằng `proxy_cache_valid` hoặc response headers.
- [ ] `max_size` chừa headroom cho temporary files và workload khác.
- [ ] `min_free` chỉ dùng khi phiên bản hỗ trợ và đặt theo nhu cầu thật của volume.
- [ ] Cache manager có đủ tốc độ dọn; chỉ điều chỉnh `manager_*` sau khi đo.
- [ ] Cache loader được tính đến khi restart với cache lớn; chỉ điều chỉnh `loader_*` sau khi đo.
- [ ] Đã theo dõi byte, inode, file count, I/O và `$upstream_cache_status`.
- [ ] Stale response chỉ bật cho dữ liệu có thể chấp nhận cũ.
- [ ] Cache lock và `proxy_cache_min_uses` được cân nhắc cho workload phù hợp.
- [ ] Không xóa thủ công cache directory đang hoạt động.
- [ ] Đổi cache path có kế hoạch reload, warm-up và dọn path cũ.
- [ ] Có kế hoạch chống cache stampede khi cache cold start hoặc bị xóa.
- [ ] Đã kiểm tra behavior sau restart, disk full, inode full và upstream failure.

## 14. Tài liệu tham khảo

- [NGINX HTTP Proxy Module — proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path) — cache path, levels, keys_zone, inactive, max_size, min_free, manager và loader.
- [NGINX HTTP Proxy Module — proxy_cache_valid](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_valid) — freshness theo response status và cache headers.
- [NGINX HTTP Proxy Module — proxy_cache_min_uses](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_min_uses) — ngưỡng số lần request trước khi lưu cache.

---

### Ghi nhớ

`proxy_cache_valid` quyết định **response còn fresh bao lâu**; `inactive` quyết định **entry không được truy cập bao lâu thì bị loại**; `max_size` và `min_free` quyết định **khi nào cache manager phải giải phóng dung lượng**. Bốn khái niệm này không thay thế nhau.

Cache manager dọn entry inactive hoặc LRU theo từng vòng; cache loader nạp metadata từ cache files sau khi Nginx khởi động. Cache response nằm trên đĩa, còn `keys_zone` giữ metadata trong shared memory. Hãy theo dõi đồng thời dung lượng byte, inode, số cache key, I/O, manager/loader và cache status để giữ cache trong giới hạn mà không tạo cache churn hoặc làm backend quá tải khi cache bị làm lạnh.
