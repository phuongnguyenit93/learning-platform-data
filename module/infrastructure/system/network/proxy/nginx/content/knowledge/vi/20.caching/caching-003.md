# Khai báo vùng lưu bằng proxy_cache_path và lựa chọn nơi đặt dữ liệu

## 1. Kiến trúc của Nginx proxy cache

Nginx có thể lưu response nhận từ upstream để phục vụ request sau mà không phải gọi backend mỗi lần. Cơ chế này phù hợp với nội dung có thể dùng lại giữa nhiều request, chẳng hạn danh mục công khai, trang tin, metadata hoặc API đọc ít thay đổi.

Một cache zone có hai thành phần:

- **Shared memory:** giữ cache key và metadata để các worker Nginx tra cứu trạng thái cache.
- **Filesystem:** chứa response body dưới dạng cache file.

Directive `proxy_cache_path` khai báo đường dẫn lưu file và shared-memory zone. Directive `proxy_cache` trong location chọn zone đó để dùng cho request.

```text
                 HTTP request
                      |
                      v
                Nginx location
                      |
                 proxy_cache
                      |
              +-------+--------+
              |                |
          Cache lookup      Cache MISS
              |                |
          +---+---+            v
          |       |        Application
        HIT     MISS          upstream
          |       |            |
          v       +<--- response
       Client           |
                        v
              Cache file on disk
              + key/metadata in
              shared-memory zone
```

Khi cache hit, Nginx trả response đã lưu. Khi cache miss, Nginx gọi upstream; response đủ điều kiện sẽ được lưu lại. Cache là dữ liệu có thể tái tạo, không phải database hay nguồn dữ liệu có thẩm quyền. Ứng dụng phải tiếp tục hoạt động khi cache rỗng hoặc bị xóa.

Bài thuộc chương **Bộ nhớ đệm** của module `NETWORK_PROXY_NGINX`. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của `proxy_cache_path` và `proxy_cache`.
2. Phân biệt metadata trong shared memory với response body trên disk.
3. Khai báo `keys_zone`, `levels`, `inactive`, `max_size` và `use_temp_path`.
4. Chọn filesystem, mount point, dung lượng và quyền truy cập phù hợp.
5. Bật cache trong location reverse proxy.
6. Thiết kế cache key tránh trộn response giữa host, URI hoặc người dùng.
7. Cấu hình TTL, bypass, no-cache, cache lock, stale và revalidation.
8. Quan sát trạng thái `HIT`, `MISS`, `BYPASS` và các trạng thái khác.

## 2. proxy_cache_path khai báo ở đâu?

`proxy_cache_path` thuộc **context `http`**. Không đặt directive này trong `server` hoặc `location`.

```nginx
http {
    proxy_cache_path /var/cache/nginx/api
        levels=1:2
        keys_zone=api_cache:64m
        inactive=60m
        max_size=20g
        use_temp_path=off;

    upstream api_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 80;
        server_name api.example.test;

        location /catalog/ {
            proxy_pass http://api_backend;
            proxy_cache api_cache;
        }
    }
}
```

Trong ví dụ:

- `/var/cache/nginx/api` là thư mục chứa cache file.
- `levels=1:2` tạo cấu trúc thư mục con dựa trên hash.
- `keys_zone=api_cache:64m` đặt tên vùng metadata và cấp 64 MB shared memory.
- `inactive=60m` cho phép cache manager xóa item không được truy cập trong 60 phút.
- `max_size=20g` đặt mục tiêu giới hạn cache disk ở 20 GB.
- `use_temp_path=off` ghi file tạm trực tiếp trong cache directory.

Directive `proxy_cache api_cache;` trong location tham chiếu tên zone đã khai báo. Chỉ khai báo path không làm mọi request tự động được cache.

### 2.1. Phân biệt các directive

| Directive | Context | Vai trò |
|---|---|---|
| `proxy_cache_path` | `http` | Khai báo đường dẫn, shared-memory zone và quản lý cache file |
| `proxy_cache` | `http`, `server`, `location` | Bật một cache zone cho request |
| `proxy_cache_key` | `http`, `server`, `location` | Xác định key của response |
| `proxy_cache_valid` | `http`, `server`, `location` | Đặt thời gian cache theo status |
| `proxy_cache_bypass` | `http`, `server`, `location` | Bỏ qua việc đọc cache khi điều kiện đúng |
| `proxy_no_cache` | `http`, `server`, `location` | Ngăn lưu response khi điều kiện đúng |

Nhiều location có thể tham chiếu cùng zone. Cùng zone không có nghĩa mọi response dùng chung một entry; cache key quyết định response nào tương ứng với request nào.

## 3. Các tham số chính của proxy_cache_path

Cú pháp rút gọn:

```nginx
proxy_cache_path path
    [levels=levels]
    [use_temp_path=on|off]
    keys_zone=name:size
    [inactive=time]
    [max_size=size]
    [min_free=size];
```

| Thành phần | Ý nghĩa |
|---|---|
| `path` | Đường dẫn filesystem lưu cache file |
| `levels` | Số cấp thư mục con và độ dài mỗi cấp theo hash |
| `use_temp_path` | Chọn nơi ghi file tạm trước khi lưu cache |
| `keys_zone` | Tên và dung lượng shared memory chứa key/metadata |
| `inactive` | Thời gian item không được truy cập trước khi bị xem là inactive |
| `max_size` | Mục tiêu giới hạn dung lượng cache trên filesystem |
| `min_free` | Dung lượng trống tối thiểu cần giữ trên filesystem; có từ Nginx 1.19.1 |

### 3.1. path và levels

`path` là thư mục filesystem Nginx dùng để lưu response. Ví dụ:

```nginx
proxy_cache_path /var/cache/nginx/proxy
    levels=1:2
    keys_zone=proxy_cache:32m;
```

Cache key được băm để tạo tên file. `levels=1:2` tạo hai cấp thư mục con: cấp đầu dùng một ký tự hash, cấp tiếp theo dùng hai ký tự. Nginx hỗ trợ tối đa ba cấp; mỗi cấp dùng một hoặc hai ký tự.

```text
/var/cache/nginx/proxy/
├── a/
│   ├── 3f/
│   │   └── cache-object
│   └── 91/
│       └── cache-object
└── b/
    └── 0c/
        └── cache-object
```

Cây trên chỉ minh họa cấu trúc, không phải tên file cố định. Không cần tự tạo thư mục con theo hash bằng script. Cấu hình không có `levels` vẫn hợp lệ.

### 3.2. keys_zone — vùng shared memory

Ví dụ `keys_zone=api_cache:64m`:

- `api_cache` là tên zone được tham chiếu bởi `proxy_cache api_cache;`.
- `64m` là dung lượng shared memory để giữ key và metadata.
- Response body được lưu trong cache file trên disk, không nằm toàn bộ trong 64 MB này.

Shared memory được chia sẻ giữa các worker của cùng một Nginx instance. Đây không phải distributed cache giữa nhiều máy. Nếu có nhiều proxy node, mỗi node có vùng nhớ và cache local riêng.

Tài liệu Nginx ước tính 1 MB zone có thể lưu metadata cho khoảng 8.000 cache key; đây là con số gần đúng, phụ thuộc phiên bản, nền tảng và metadata. Hãy dự trù theo số lượng object. Tăng shared memory không làm tăng dung lượng disk; tăng `max_size` cũng không tự cấp thêm metadata memory.

### 3.3. inactive, max_size và min_free

`inactive` là thời gian item không được truy cập trước khi cache manager xem là không hoạt động và có thể xóa. Mặc định là 10 phút nếu không khai báo.

`inactive` không phải TTL freshness. Response có TTL 24 giờ nhưng không được request lại trong 60 phút vẫn có thể bị xóa vì `inactive=60m`. Ngược lại, item được truy cập thường xuyên vẫn có thể hết freshness và cần revalidate hoặc fetch lại.

`max_size` đặt mục tiêu giới hạn dung lượng cache trên disk. Khi vượt giới hạn, cache manager dọn các file ít được dùng gần đây. Việc quản lý diễn ra nền nên dung lượng thực tế có thể vượt ngưỡng trong một khoảng thời gian. Đây không phải quota filesystem cứng.

`min_free` yêu cầu cache manager giữ lượng dung lượng trống tối thiểu trên filesystem chứa cache. Tham số này có từ Nginx 1.19.1; kiểm tra phiên bản trước khi dùng. Nó bổ sung cho `max_size` chứ không thay thế giám sát dung lượng và inode.

## 4. use_temp_path và cách ghi file tạm

Khi nhận response upstream, Nginx có thể ghi dữ liệu tạm trước khi chuyển thành cache file. `use_temp_path` quyết định vị trí các file tạm đó.

### 4.1. use_temp_path=on

```nginx
proxy_cache_path /var/cache/nginx/proxy
    keys_zone=proxy_cache:32m
    use_temp_path=on;
```

Khi bật, file tạm được ghi vào thư mục khai báo bởi `proxy_temp_path`. Đây là hành vi mặc định. Sau đó Nginx chuyển file sang cache path.

Nếu thư mục temporary và cache path nằm trên hai filesystem khác nhau, thao tác chuyển file có thể cần copy dữ liệu thay vì rename. Với response lớn, việc copy có thể tạo thêm I/O.

### 4.2. use_temp_path=off

```nginx
proxy_cache_path /var/cache/nginx/proxy
    keys_zone=proxy_cache:32m
    use_temp_path=off;
```

File tạm được đặt trực tiếp trong cache directory. Cách này có thể tránh copy giữa hai filesystem khi ghi response lớn, vì file tạm và file cache cùng nằm trên filesystem đó.

`off` thường là lựa chọn hợp lý khi muốn đơn giản hóa đường ghi cache và không cần temp path riêng. Tuy nhiên, hãy bảo đảm cache directory có đủ dung lượng và quyền ghi cho cả file tạm lẫn cache object.

| Điều kiện | Gợi ý |
|---|---|
| Temp path và cache path ở cùng filesystem | Cả hai chế độ có thể phù hợp; đo I/O thực tế |
| Hai path ở filesystem khác nhau | Cân nhắc `use_temp_path=off` để tránh copy |
| Muốn cô lập file tạm ở volume riêng | Có thể dùng `on`, nhưng tính thêm dung lượng và I/O |
| Response lớn, cache write nhiều | Đo throughput, latency và mức ghi đĩa |
## 5. Chọn nơi đặt cache trên filesystem

Đường dẫn cache ảnh hưởng đến hiệu năng, độ ổn định và khả năng vận hành. Nên quyết định theo workload và môi trường triển khai.

| Vị trí | Ưu điểm | Điểm cần cân nhắc |
|---|---|---|
| SSD/NVMe local riêng | I/O ngẫu nhiên nhanh, latency thấp | Dung lượng, wear, monitoring và cache riêng theo node |
| Volume/block device riêng | Dễ giới hạn dung lượng và cô lập khỏi root filesystem | Cần mount trước khi Nginx khởi động |
| Persistent volume trong container | Cache có thể tồn tại qua lần thay container | Tùy loại storage và latency |
| Ephemeral disk | Có thể rẻ và nhanh; không cần giữ cache qua restart | Cache mất khi instance thay thế hoặc pod reschedule |
| NFS/shared filesystem | Có thể dùng chung dữ liệu trong một số kiến trúc | Latency, locking, semantics và failover cần kiểm thử kỹ |

Cache local trên SSD/NVMe thường là điểm bắt đầu tốt. Mỗi node tự xây cache giúp giảm phụ thuộc vào storage mạng; đổi lại, node mới có thể cần thời gian warm cache.

Không giả định shared-memory zone đồng bộ giữa nhiều máy. Nếu nhiều node dùng chung một NFS cache directory, cần kiểm tra filesystem semantics, file locking, độ trễ, failover và hành vi cache manager/loader. Đây không phải distributed cache tự động.

### 5.1. Tách cache khỏi document root và root filesystem

Một bố cục dễ quản lý:

```text
/var/cache/nginx/
└── api/
    └── cache files...

/var/log/nginx/
└── access.log
    error.log

/srv/www/site/public/
└── static website files
```

Cache nên ở volume hoặc mount point có thể giám sát riêng. Không đặt cache directory bên trong document root; cache file không phải nội dung public và việc ánh xạ nhầm vào URL có thể làm lộ response đã lưu.

Tránh phân vùng hệ thống nhỏ có thể khiến log hoặc dịch vụ khác hết dung lượng. Cache có thể tái tạo nên không cần backup như database, nhưng mount point phải được quản lý ổn định nếu muốn giữ cache qua lần restart.

### 5.2. Quyền truy cập và mount

Nginx worker process cần quyền traverse thư mục cha, đọc/ghi cache file, tạo thư mục con theo `levels` và truy cập file tạm nếu dùng temp path riêng.

Tên user chạy worker tùy package và cấu hình. Kiểm tra process thực tế; không giả định mọi hệ thống đều dùng user `nginx` hoặc `www-data`.

Ví dụ kiểm tra:

```bash
ps -eo user,pid,comm | grep nginx
namei -l /var/cache/nginx/api
df -h /var/cache/nginx
df -i /var/cache/nginx
```

`df -h` cho biết dung lượng byte còn trống; `df -i` cho biết inode còn trống. Volume có thể còn nhiều GB nhưng hết inode nếu chứa quá nhiều file nhỏ.

Không dùng `chmod -R 777` để chữa lỗi permission. Cấp quyền tối thiểu cho user/group worker và kiểm tra SELinux/AppArmor nếu quyền Unix đã đúng nhưng Nginx vẫn không truy cập được.

Nếu cache path nằm trên volume riêng, volume phải được mount trước khi Nginx sử dụng. Trong container, mount phải có sẵn trước khi process Nginx khởi động. Nếu volume chưa mount, Nginx có thể ghi vào thư mục cùng tên trên filesystem gốc tùy cấu hình và quyền; hãy kiểm tra mount point khi khởi động và trong monitoring.

## 6. Cache key và response nào được cache?

Chỉ khai báo zone chưa đủ. Một location cần bật cache:

```nginx
location /public-api/ {
    proxy_pass http://api_backend;
    proxy_cache api_cache;
}
```

Nếu không cấu hình `proxy_cache_key`, Nginx dùng key mặc định tương đương:

```nginx
proxy_cache_key $scheme$proxy_host$request_uri;
```

Key mặc định gồm scheme, proxy host và request URI. `$request_uri` giữ URI ban đầu cùng query string. Vì vậy `/catalog?id=1` và `/catalog?id=2` tạo cache entry khác nhau.

Nếu nhiều virtual host cùng proxy tới một upstream nhưng response thay đổi theo Host, cần bảo đảm host được phân biệt trong key. Một key tùy chỉnh có thể dùng:

```nginx
proxy_cache_key "$scheme|$host|$request_uri";
```

Không thêm hoặc bỏ query parameter khỏi key tùy tiện. Nếu tham số ảnh hưởng response mà bị bỏ khỏi key, Nginx có thể trả nội dung của request này cho request khác.

Nếu response thay đổi theo ngôn ngữ, encoding, tenant hoặc header khác, cache phải phân biệt các biến thể. Nginx hỗ trợ xử lý response `Vary` từ upstream; `Vary: *` khiến response không được cache. Chỉ thêm các chiều thật sự ảnh hưởng representation và kiểm thử để tránh cache fragmentation.

### 6.1. Phương thức và TTL

Mặc định Nginx cache GET và HEAD. Có thể khai báo rõ:

```nginx
proxy_cache_methods GET HEAD;
proxy_cache_convert_head on;
proxy_cache_valid 200 10m;
proxy_cache_valid 301 302 1h;
proxy_cache_valid 404 30s;
```

`proxy_cache_convert_head` mặc định bật; HEAD có thể được chuyển đổi theo cách tương thích với cache GET. Không cache POST hoặc phương thức thay đổi trạng thái chỉ để tăng tỷ lệ hit. Chỉ mở rộng phương thức nếu ứng dụng có ngữ nghĩa idempotent và key/invalidation được thiết kế rõ.

`proxy_cache_valid` đặt thời gian cache theo status code. Nếu không có chỉ thị cache từ upstream, các giá trị này quyết định freshness cho status được nêu. Cache 404 ngắn hoặc không cache tùy workload; 404 giữ quá lâu có thể che khuất object vừa được tạo.

### 6.2. Header từ upstream

Nginx mặc định tôn trọng các response header như:

- `X-Accel-Expires`: thời gian cache riêng cho Nginx.
- `Expires` và `Cache-Control`: freshness và chỉ thị cache.
- `Set-Cookie`: response có cookie có thể không được lưu theo mặc định.
- `Vary`: phân biệt representation theo request header.

Các chỉ thị `private`, `no-cache`, `no-store` và `Vary: *` ảnh hưởng việc response có được lưu hay không. Không dùng `proxy_ignore_headers` để bỏ qua các chỉ thị này nếu chưa hiểu tác động dữ liệu và bảo mật.

`proxy_cache_min_uses 2;` có thể yêu cầu một key được request nhiều lần trước khi lưu. Điều này giúp tránh lấp cache bằng URL chỉ được truy cập một lần, nhưng làm các request đầu tiên luôn đi tới upstream.

## 7. Bypass và không lưu response

Hai directive thường cần dùng cùng nhau:

- `proxy_cache_bypass`: không đọc và dùng cache cho request khi điều kiện đúng; request đi tới upstream.
- `proxy_no_cache`: không ghi response nhận được vào cache khi điều kiện đúng.

Ví dụ bỏ qua cache cho request có Authorization:

```nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_cache api_cache;
    proxy_cache_bypass $http_authorization;
    proxy_no_cache $http_authorization;
}
```

Nếu chỉ dùng `proxy_cache_bypass`, request có Authorization không lấy response từ cache nhưng response từ upstream vẫn có thể được lưu. Nếu chỉ dùng `proxy_no_cache`, request vẫn có thể nhận response từ cache cũ. Với dữ liệu cá nhân, cần cả hai hành vi.

Có thể khai báo map trong context `http`:

```nginx
map $http_authorization $skip_authorized_cache {
    default 1;
    ""      0;
}
```

Sau đó dùng `$skip_authorized_cache` cho cả hai directive. Nếu ứng dụng dùng cookie session, cần thêm điều kiện dựa trên đúng tên cookie xác thực của ứng dụng; không nên đoán tên cookie hoặc bỏ qua mọi cookie nếu điều đó làm cache miss không cần thiết.

Không cache response có dữ liệu theo user chỉ vì URL giống nhau. Đặc biệt cẩn trọng với hồ sơ, lịch sử giao dịch, giỏ hàng, quyền người dùng, response theo tenant và response có session cookie. Mặc định an toàn là không cache response nhạy cảm.
 
## 8. Cache stampede, stale và revalidation

Khi một key chưa có hoặc vừa hết hạn, nhiều request đồng thời có thể cùng gọi backend. Hiện tượng này thường gọi là cache stampede. Directive `proxy_cache_lock on;` cho phép một request đi lấy object trong khi các request khác cùng key chờ kết quả cache.
### 8.1. Cache lock

`proxy_cache_lock on` cho phép một request đi lấy object trong khi các request khác cùng key chờ kết quả cache:

```nginx
location /catalog/ {
    proxy_pass http://catalog_backend;
    proxy_cache catalog_cache;

    proxy_cache_lock on;
    proxy_cache_lock_timeout 5s;
    proxy_cache_lock_age 10s;
}
```

`proxy_cache_lock_timeout` giới hạn thời gian request chờ khóa. `proxy_cache_lock_age` cho phép request khác bắt đầu lấy object nếu request đang giữ khóa kéo dài quá thời gian quy định. Lock giúp giảm tải upstream nhưng không thay thế capacity planning.

### 8.2. Trả stale khi backend lỗi

```nginx
location /catalog/ {
    proxy_pass http://catalog_backend;
    proxy_cache catalog_cache;

    proxy_cache_use_stale
        error
        timeout
        invalid_header
        updating
        http_500
        http_502
        http_503
        http_504;
}
```

Nginx có thể trả response stale đã có khi điều kiện tương ứng xảy ra. `updating` cho phép dùng stale trong khi một request khác đang cập nhật object.

Stale response là dữ liệu cũ. Chỉ dùng khi nghiệp vụ chấp nhận độ trễ cập nhật; không dùng cho trạng thái thanh toán, tồn kho chính xác, quyền truy cập hoặc dữ liệu cần nhất quán tức thời.

### 8.3. Background update

```nginx
proxy_cache_background_update on;
proxy_cache_use_stale updating error timeout http_500 http_502 http_503 http_504;
```

`proxy_cache_background_update on` cho phép Nginx khởi chạy subrequest nền để cập nhật object stale, trong khi client có thể nhận stale response theo policy `updating`.

### 8.4. Revalidation

```nginx
proxy_cache_revalidate on;
```

`proxy_cache_revalidate on` cho phép Nginx dùng điều kiện như `If-Modified-Since` và `If-None-Match` khi object cache hết freshness nhưng có validator. Nếu nội dung chưa đổi, upstream có thể trả 304 và Nginx tiếp tục dùng body cache hiện có.

Revalidation vẫn cần request tới upstream. Nó khác cache hit hoàn toàn, nơi Nginx trả response mà không liên hệ backend.

## 9. Cache manager, loader và trạng thái cache

Nginx có các tiến trình nền:

- **Cache manager:** kiểm tra giới hạn như `max_size` và `inactive`, sau đó dọn cache file khi cần.
- **Cache loader:** sau khi Nginx khởi động, đọc metadata cache file trên disk để đưa trạng thái cần thiết vào shared-memory zone.

Các tham số `manager_files`, `manager_sleep`, `manager_threshold`, `loader_files`, `loader_sleep` và `loader_threshold` điều chỉnh nhịp làm việc. Chỉ tinh chỉnh khi đã quan sát số lượng file, thời gian warm cache và tải I/O; thông số mặc định thường là điểm bắt đầu phù hợp.

Biến `$upstream_cache_status` cho biết kết quả xử lý cache. Có thể thêm response header trong môi trường kiểm thử:

```nginx
location /catalog/ {
    proxy_pass http://catalog_backend;
    proxy_cache catalog_cache;
    add_header X-Cache-Status $upstream_cache_status always;
}
```

| Trạng thái | Ý nghĩa |
|---|---|
| `MISS` | Không có object phù hợp; Nginx gọi upstream |
| `HIT` | Response được lấy từ cache |
| `BYPASS` | Điều kiện bypass ngăn đọc cache |
| `EXPIRED` | Object đã hết freshness; Nginx xử lý lại với upstream |
| `STALE` | Nginx trả object cũ theo stale policy |
| `UPDATING` | Object stale được trả trong khi đang cập nhật |
| `REVALIDATED` | Upstream xác nhận object chưa đổi và cache được dùng lại |

Header chẩn đoán hữu ích khi lab, nhưng cân nhắc bỏ hoặc giới hạn ở production nếu không muốn tiết lộ chi tiết hạ tầng. Không ghi Authorization token, cookie hoặc payload nhạy cảm vào log.

Ví dụ access log:

```nginx
log_format cache_diag
    '$remote_addr "$request" status=$status '
    'cache=$upstream_cache_status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'response_time=$upstream_response_time '
    'request_time=$request_time';

access_log /var/log/nginx/cache_access.log cache_diag;
```

Nếu status luôn MISS, kiểm tra key có thay đổi theo query, cookie/header, response header, TTL và request method hay không.

## 10. Lựa chọn storage theo quy mô triển khai

### 10.1. Một Nginx node

Một node có thể dùng local SSD:

```nginx
proxy_cache_path /var/cache/nginx/api
    levels=1:2
    keys_zone=api_cache:32m
    inactive=30m
    max_size=8g
    use_temp_path=off;
```

Ưu điểm là đường đọc/ghi ngắn và không cần dịch vụ storage mạng. Khi node restart, cache file có thể còn trên disk và loader khôi phục metadata theo cơ chế Nginx. Nếu node bị thay mới hoặc disk bị xóa, cache cold start; backend cần chịu được đợt miss ban đầu.

### 10.2. Nhiều Nginx node

```text
                 Load balancer
                 /           \
                v             v
          Nginx node A   Nginx node B
          local cache    local cache
                |             |
                +------v------+
                   API backend
```

Mỗi node có cache local và shared-memory zone riêng. Một request có thể MISS trên node A nhưng HIT trên node B. Đây là hành vi bình thường khi cache không được chia sẻ.

Có thể dùng consistent routing hoặc warm cache theo node để cải thiện hit ratio, nhưng phải cân nhắc phân bố tải, node failure và topology. Không coi local cache là nguồn dữ liệu có thẩm quyền.

### 10.3. Container và Kubernetes

- Dùng volume/mount path rõ ràng cho cache.
- Nếu cache có thể mất sau restart, dùng ephemeral storage có giới hạn và giám sát.
- Nếu cần giữ cache qua lần thay container, chọn persistent volume và kiểm thử latency/throughput.
- Đặt resource limit phù hợp cho disk ephemeral và memory của keys_zone.
- Bảo đảm worker UID/GID trong container có quyền ghi volume.
- Đảm bảo volume được mount trước khi Nginx chạy.

Trong Kubernetes, cache local theo Pod thường mất khi Pod bị thay thế hoặc reschedule. Đây có thể là lựa chọn phù hợp vì cache có thể tái tạo; hãy bảo đảm backend đủ capacity để xử lý cold cache.

### 10.4. Dự trù dung lượng

Để chọn `max_size`, ước lượng số lượng object, kích thước response, TTL, tốc độ thay đổi dữ liệu, tỷ lệ request cacheable, dung lượng file tạm và khoảng trống an toàn cho cache manager.

Nếu response trung bình nhỏ nhưng có hàng triệu URL với query khác nhau, metadata và inode có thể trở thành nút thắt trước dung lượng byte. Nếu response có nhiều file lớn, throughput và dung lượng disk quan trọng hơn số lượng key. Cần đo workload thực tế.
## 11. Cấu hình hoàn chỉnh và lab kiểm thử

Ví dụ cho API catalog công khai:

```nginx
http {
    proxy_cache_path /var/cache/nginx/catalog
        levels=1:2
        keys_zone=catalog_cache:64m
        inactive=45m
        max_size=15g
        use_temp_path=off;

    upstream catalog_backend {
        server 10.0.0.11:9000;
        server 10.0.0.12:9000;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name api.example.test;

        ssl_certificate     /etc/nginx/tls/api-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/api.key;

        location /catalog/ {
            proxy_pass http://catalog_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_cache catalog_cache;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 10m;
            proxy_cache_valid 404 30s;

            proxy_cache_lock on;
            proxy_cache_revalidate on;
            proxy_cache_use_stale error timeout updating http_500 http_502 http_503 http_504;
            proxy_cache_background_update on;

            proxy_cache_bypass $http_authorization;
            proxy_no_cache $http_authorization;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

Trước khi dùng cấu hình này, xác nhận cache path nằm trên volume đủ dung lượng, worker có quyền đọc/ghi, backend chỉ trả dữ liệu có thể chia sẻ công khai, response header phù hợp TTL, key phân biệt host/scheme/query và đã kiểm thử hit/miss/bypass/stale.

`http2 on;` phụ thuộc phiên bản Nginx frontend. Với phiên bản cũ, cú pháp bật HTTP/2 có thể khác; cơ chế cache không phụ thuộc cách khai báo HTTP/2.

### 11.1. Lab: tạo cache zone và backend đếm request

Lab dùng một Node.js backend đếm request, Nginx proxy cache và curl. Các lệnh là hướng dẫn thực hành; chưa được chạy trên môi trường thực tế khi biên soạn bài.

Tạo thư mục lab:

```bash
mkdir -p /tmp/nginx-cache-lab/cache
```

Chạy backend đếm request:

```bash
node -e '
const http = require("http");
let count = 0;

http.createServer((req, res) => {
  count += 1;
  res.writeHead(200, {
    "Content-Type": "application/json",
    "Cache-Control": "public, max-age=20"
  });
  res.end(JSON.stringify({
    backend_requests: count,
    path: req.url,
    authenticated: Boolean(req.headers.authorization)
  }) + "\n");
}).listen(19000, "127.0.0.1", () => {
  console.log("cache lab backend on 127.0.0.1:19000");
});
'
```

Backend tăng bộ đếm mỗi lần nhận request và trả `Cache-Control` cho phép cache 20 giây. Nó chỉ phục vụ loopback và không triển khai authentication thực tế.

Trong context `http`, khai báo:

```nginx
proxy_cache_path /tmp/nginx-cache-lab/cache
    levels=1:2
    keys_zone=lab_cache:10m
    inactive=2m
    max_size=100m
    use_temp_path=off;

upstream cache_lab_backend {
    server 127.0.0.1:19000;
}

server {
    listen 127.0.0.1:18080;
    server_name cache-lab.test;

    location /api/ {
        proxy_pass http://cache_lab_backend;

        proxy_cache lab_cache;
        proxy_cache_key "$scheme|$host|$request_uri";
        proxy_cache_methods GET HEAD;
        proxy_cache_valid 200 20s;
        proxy_cache_lock on;

        proxy_cache_bypass $http_authorization;
        proxy_no_cache $http_authorization;

        add_header X-Cache-Status $upstream_cache_status always;
    }
}
```

Kiểm tra và reload:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19000'
```

Chỉ reload khi `nginx -t` thành công. Nếu Nginx chạy trong container, `127.0.0.1` bên trong container không mặc nhiên trỏ tới host hoặc container backend khác.

Gửi cùng request nhiều lần:

```bash
curl -i http://127.0.0.1:18080/api/items?id=1
curl -i http://127.0.0.1:18080/api/items?id=1
curl -i http://127.0.0.1:18080/api/items?id=1
```

Kỳ vọng request đầu có `X-Cache-Status: MISS` và body có `backend_requests: 1`. Request sau có `HIT` và body giữ nguyên bộ đếm. Query `id=2` tạo key khác nên có thể MISS.

Thử bypass:

```bash
curl -i -H 'Authorization: Bearer lab-token' \
  'http://127.0.0.1:18080/api/items?id=1'
```

Request có Authorization đi tới backend và không lấy response từ cache. Sau đó gọi lại request không Authorization; object public đã cache trước đó vẫn có thể trả HIT. Response có Authorization không được lưu vì có cả `proxy_cache_bypass` và `proxy_no_cache`.

Quan sát hết TTL:

```bash
sleep 22
curl -i 'http://127.0.0.1:18080/api/items?id=1'
```

Nginx xử lý object hết freshness với upstream. Trạng thái có thể là `EXPIRED` hoặc `MISS` tùy tình huống và object còn được giữ trong cache hay không.

Dọn lab: dừng backend bằng `Ctrl+C`, gỡ riêng server block và cache path directive, chạy `nginx -t` rồi reload cấu hình hợp lệ. Chỉ xóa thư mục lab do bạn tạo sau khi không còn cấu hình tham chiếu; không xóa cache path production.
## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `unknown directive "proxy_cache_path"` | Đặt sai context hoặc binary thiếu HTTP proxy module | Kiểm tra `nginx -V`, vị trí trong `http` và `nginx -t` |
| Zone cache không tồn tại | Tên zone sai hoặc `proxy_cache_path` chưa được nạp | So sánh `keys_zone` và `proxy_cache` |
| Permission denied | Worker không có quyền traverse/ghi hoặc SELinux/AppArmor chặn | `namei -l`, process user và error log |
| Cache path mất sau restart | Mount chưa sẵn sàng hoặc thư mục nằm trên ephemeral storage | Kiểm tra mount, startup order và volume |
| Disk đầy dù có max_size | Manager dọn bất đồng bộ, file tạm hoặc dữ liệu khác chiếm chỗ | `df -h`, `df -i`, temp path và manager |
| Luôn MISS | Key thay đổi, response không cacheable, TTL hết hoặc request bị bypass | Cache status, key, method, headers và TTL |
| Response user A xuất hiện ở user B | Key/policy không phân biệt dữ liệu riêng tư | Bypass auth/session, rà soát key và response |
| Backend quá tải khi cold start | Cache rỗng hoặc nhiều request cùng miss | Cache lock, warm-up có kiểm soát và capacity |
| Response cũ được trả khi backend lỗi | Stale policy cho phép dùng dữ liệu cũ | Kiểm tra nghiệp vụ có chấp nhận stale không |
| Shared memory zone đầy | Quá nhiều key so với dung lượng zone | Số lượng object và dung lượng keys_zone |

### Quy trình chẩn đoán

1. Chạy `nginx -t` để xác nhận directive và context.
2. Dùng `nginx -T` để xem `proxy_cache_path` và `proxy_cache` thực sự được nạp.
3. Kiểm tra filesystem mount, dung lượng byte, inode và quyền worker.
4. Xem `X-Cache-Status` hoặc `$upstream_cache_status`.
5. So sánh cache key, method, query, Authorization/cookie và response header.
6. Kiểm tra TTL từ `proxy_cache_valid`, `Cache-Control`, `Expires` hoặc `X-Accel-Expires`.
7. Nếu backend lỗi, kiểm tra stale policy và xác nhận dữ liệu cũ có được phép trả không.

`nginx -t` kiểm tra cấu hình; nó không chứng minh cache path còn đủ dung lượng, backend khỏe hoặc response được cache đúng theo nghiệp vụ.

## 13. Bài tập tự kiểm tra

### Bài 1 — Context của proxy_cache_path

Có thể khai báo `proxy_cache_path` trong `location /api/` không?

**Đáp án:** không. Directive này thuộc context `http`; `proxy_cache` mới là directive được dùng trong location để chọn zone.

### Bài 2 — Hai nơi lưu dữ liệu

`keys_zone=api_cache:64m` có nghĩa response body được lưu trong 64 MB RAM không?

**Đáp án:** không. Đây là shared memory chứa key và metadata. Response body nằm trong cache file trên filesystem.

### Bài 3 — TTL và inactive

Một object có TTL 24 giờ nhưng không được truy cập trong 60 phút; `inactive=60m`. Điều gì có thể xảy ra?

**Đáp án:** cache manager có thể xóa object vì inactive, dù freshness TTL chưa hết. Inactive và TTL là hai khái niệm khác nhau.

### Bài 4 — max_size

`max_size=10g` có bảo đảm filesystem không bao giờ vượt 10 GB không?

**Đáp án:** không. Cache manager dọn trong nền nên dung lượng thực tế có thể vượt ngưỡng trong một khoảng thời gian; cần giám sát và quota ở cấp filesystem.

### Bài 5 — use_temp_path

Vì sao cân nhắc `use_temp_path=off`?

**Đáp án:** file tạm được ghi trực tiếp vào cache directory, có thể tránh copy khi temp path và cache path nằm trên hai filesystem khác nhau.

### Bài 6 — Cache key và query string

Với key chứa `$request_uri`, hai request `/items?id=1` và `/items?id=2` có dùng cùng cache entry không?

**Đáp án:** không. Query string là một phần của request URI nên tạo key khác nhau.

### Bài 7 — Bypass và no_cache

Vì sao thường cấu hình cả `proxy_cache_bypass` và `proxy_no_cache` cho Authorization?

**Đáp án:** bypass ngăn đọc response từ cache; no_cache ngăn lưu response nhận từ upstream. Thiếu một trong hai có thể tạo hành vi không mong muốn.

### Bài 8 — Cache stampede

Nhiều request đồng thời cùng MISS một key. Directive nào giúp giảm số request trùng tới backend?

**Đáp án:** `proxy_cache_lock on;` kết hợp timeout/age phù hợp.

### Bài 9 — Stale response

Có nên dùng `proxy_cache_use_stale` cho API trả số dư tài khoản không?

**Đáp án:** thường không. Dữ liệu cũ có thể gây quyết định sai; stale chỉ phù hợp khi nghiệp vụ chấp nhận độ trễ và đã đánh giá rủi ro.

### Bài 10 — Nhiều proxy node

Shared-memory zone của Nginx node A có tự đồng bộ với node B không?

**Đáp án:** không. Mỗi Nginx instance có shared memory riêng; cache local có thể khác nhau giữa các node.

### Bài 11 — Response có Set-Cookie

Có nên bỏ qua `Set-Cookie` để cache mọi response không?

**Đáp án:** không. Header có thể biểu thị session hoặc dữ liệu cá nhân; bỏ qua nó có thể gây rò rỉ dữ liệu giữa người dùng.

### Bài 12 — Kiểm tra HIT

Biến nào cho biết request lấy response từ cache?

**Đáp án:** `$upstream_cache_status`; giá trị `HIT` cho biết response được lấy từ cache.

## 14. Checklist và tài liệu tham khảo

Trước khi bật proxy cache, hãy kiểm tra:

- [ ] `proxy_cache_path` được khai báo trong context `http`.
- [ ] Tên `keys_zone` khớp với `proxy_cache` trong location.
- [ ] Đã phân biệt shared-memory metadata và cache file trên disk.
- [ ] `levels` phù hợp với số lượng object và filesystem.
- [ ] `inactive` được hiểu là thời gian không truy cập, không phải TTL freshness.
- [ ] `max_size` và dung lượng trống filesystem được giám sát riêng.
- [ ] `use_temp_path` được chọn dựa trên vị trí temp path và cache path.
- [ ] Cache path nằm trên mount phù hợp, không nằm trong document root.
- [ ] Worker có quyền tối thiểu để đọc/ghi và tạo thư mục con.
- [ ] Có giám sát dung lượng byte, inode, I/O và cache loader/manager.
- [ ] Cache key phân biệt scheme, host, URI, query và biến thể ảnh hưởng response.
- [ ] Response cá nhân hóa hoặc có Authorization/session được bypass và không lưu.
- [ ] TTL phù hợp với `Cache-Control`, `Expires` và yêu cầu nghiệp vụ.
- [ ] Cache lock, stale và background update chỉ bật khi phù hợp.
- [ ] Đã kiểm thử HIT, MISS, BYPASS, hết TTL và backend lỗi.
- [ ] Đã đánh giá cold start khi node hoặc volume được thay mới.
- [ ] `nginx -t` thành công trước reload.

Tài liệu tham khảo:

- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_cache_path`, `proxy_cache`, cache key, TTL, bypass, stale, lock và revalidation.
- [Nginx — proxy cache overview](https://docs.nginx.com/nginx/admin-guide/content-cache/content-caching/): thiết kế cache nội dung và ví dụ triển khai.
- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): các context, filesystem và cấu hình core.
- [Linux — df](https://man7.org/linux/man-pages/man1/df.1.html): kiểm tra dung lượng block và inode.

**Ghi nhớ:** `proxy_cache_path` tạo vùng lưu gồm shared-memory zone cho key/metadata và thư mục filesystem cho response body. Chọn path theo tốc độ I/O, dung lượng, mount lifecycle và quyền worker; dùng `keys_zone`, `levels`, `inactive`, `max_size` và `use_temp_path` để điều khiển cache. Sau đó, `proxy_cache` trong location quyết định request nào sử dụng zone đó. Cache chỉ nên lưu response có thể chia sẻ an toàn, với key và TTL phản ánh đúng nội dung backend trả về.
