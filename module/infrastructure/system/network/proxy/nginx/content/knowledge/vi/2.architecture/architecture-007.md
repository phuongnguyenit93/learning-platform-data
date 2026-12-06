# Vai trò của tiến trình quản lý và nạp lại bộ nhớ đệm trong Nginx

Trong kiến trúc Nginx, các **worker process** phục vụ kết nối HTTP/HTTPS và trao đổi dữ liệu với backend. Khi Nginx được cấu hình **cache trên đĩa**, hệ thống còn có hai tiến trình phụ chuyên trách: **cache manager** và **cache loader**. Chúng không trực tiếp trả HTTP response cho client nhưng quyết định việc cache được dọn dẹp, kiểm soát dung lượng và tái sử dụng sau khi dịch vụ khởi động.

Bài học thuộc chương **Kiến trúc** của module `NETWORK_PROXY_NGINX`. Mục tiêu là hiểu nhiệm vụ, vòng đời và sự phối hợp giữa master, worker, cache manager, cache loader, vùng nhớ dùng chung và hệ thống tệp. Từ đó, người học có thể cấu hình, quan sát và chẩn đoán cache khi vận hành Nginx làm web server hoặc reverse proxy trước các backend. Các nội dung như virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, WebSocket, gRPC, giới hạn lưu lượng và logging sẽ được liên hệ ở những nơi chúng ảnh hưởng đến đường đi của request.

## 1. Đặt hai tiến trình vào mô hình master–worker

Trong cách chạy phổ biến, Nginx có một **master process** và một hoặc nhiều **worker process**:

- **Master process:** đọc và đánh giá cấu hình, quản lý vòng đời các tiến trình con; khi reload hợp lệ, khởi tạo worker mới và yêu cầu worker cũ hoàn tất các kết nối đang xử lý.
- **Worker process:** nhận và xử lý kết nối, chọn `server`/`location`, phục vụ tệp tĩnh, proxy tới upstream, kiểm tra cache và ghi/đọc nội dung cache.
- **Cache manager process:** định kỳ theo dõi và dọn các tệp cache, dựa trên giới hạn dung lượng, dung lượng trống và thời gian không được truy cập.
- **Cache loader process:** sau khi Nginx khởi động hoặc nạp lại cấu hình, đọc **metadata của các tệp cache đã tồn tại trên đĩa** vào vùng nhớ dùng chung; nó là tiến trình ngắn hạn.

Hai tiến trình cache là **helper process** do Nginx điều phối khi có đường dẫn cache tương ứng. Chúng có nhiệm vụ khác worker và thường không cần tồn tại trong triển khai Nginx chưa bật cache trên đĩa.

```mermaid
flowchart TB
    M["Master process<br/>Đọc cấu hình, quản lý tiến trình"]
    W1["Worker 1<br/>HTTP, TLS, proxy, cache lookup"]
    W2["Worker 2<br/>HTTP, TLS, proxy, cache lookup"]
    CM["Cache manager<br/>Dọn tệp / kiểm soát dung lượng"]
    CL["Cache loader<br/>Khôi phục metadata sau khởi động"]
    Z[("Shared memory: keys_zone<br/>Chỉ mục, trạng thái cache")]
    D[("Disk: cache files<br/>Response body + metadata lưu trên tệp")]
    B["Backend / upstream"]

    M --> W1
    M --> W2
    M --> CM
    M --> CL
    W1 <--> Z
    W2 <--> Z
    W1 <--> D
    W2 <--> D
    W1 <--> B
    W2 <--> B
    CM <--> Z
    CM -->|"Xóa tệp cũ"| D
    CL -->|"Nạp metadata"| Z
    D -->|"Quét tệp cache"| CL
```

**Phân định quan trọng:** cache loader không có nhiệm vụ tải trước dữ liệu từ backend; nó chỉ khôi phục thông tin về những đối tượng *đã được cache* trong hệ thống tệp. Cache manager cũng không thay worker gửi request đến backend hay trả nội dung cho trình duyệt.

Có thể hình dung worker là người đọc và ghi tài liệu trong kho, cache manager là người loại bỏ tài liệu cũ để giữ kho trong giới hạn, còn cache loader là người lập lại danh mục tìm kiếm khi hệ thống bắt đầu một chu kỳ hoạt động.

## 2. Một cache của Nginx được tổ chức như thế nào?

Khi dùng `proxy_cache`, Nginx thường phối hợp hai tầng lưu trữ:

| Thành phần | Vị trí | Nội dung chính | Vai trò |
| --- | --- | --- | --- |
| **Cache key** | Được tính cho từng request | Định danh response cần tìm theo URI, host, query string hoặc biến cấu hình | Phân biệt đối tượng |
| **`keys_zone`** | Shared memory giữa tiến trình Nginx | Chỉ mục/metadata, trạng thái và thông tin phục vụ tra cứu cache | Giúp nhiều worker phối hợp truy cập |
| **Cache files** | Hệ thống tệp (disk/SSD) | Dữ liệu response đã được cache cùng metadata liên quan | Giữ nội dung qua việc khởi động lại nếu thư mục vẫn tồn tại |
| **Temporary files** | Theo `use_temp_path` và cấu hình tệp tạm | Dữ liệu đang được ghi trước khi trở thành entry cache | Hỗ trợ ghi response an toàn |
| **Cache manager** | Tiến trình phụ | Không sở hữu riêng nội dung cache | Dọn tệp và cập nhật trạng thái liên quan |
| **Cache loader** | Tiến trình phụ | Không sở hữu riêng nội dung cache | Đọc metadata từ tệp vào `keys_zone` |

Cấu hình tối thiểu để định nghĩa một vùng cache ở ngữ cảnh `http`:

```nginx
proxy_cache_path /var/cache/nginx/public
                 levels=1:2
                 keys_zone=public_cache:20m
                 max_size=2g
                 inactive=30m
                 use_temp_path=off;
```

Cần hiểu đúng các giá trị:

- `/var/cache/nginx/public` là **đường dẫn trên đĩa** để lưu các entry; `levels=1:2` phân tán tệp qua cây thư mục, giảm số tệp trong mỗi thư mục.
- `public_cache:20m` khai báo vùng **shared memory** mang tên `public_cache`, dung lượng 20 MiB cho metadata/chỉ mục. Đây **không phải** giới hạn 20 MiB dành cho nội dung response.
- `max_size=2g` đặt ngưỡng dung lượng cache trên đĩa mà manager hướng tới.
- `inactive=30m` cho phép loại bỏ entry không được truy cập trong 30 phút, **ngay cả khi thời hạn HTTP freshness còn hiệu lực**.
- `use_temp_path=off` khiến tệp tạm cho cache được tạo trong cây thư mục cache, tránh thao tác copy tốn kém giữa hai hệ thống tệp khác nhau.

Tên tệp cache trên đĩa được tạo từ **MD5 của cache key** theo cấu trúc mà Nginx quản lý; không nên coi tên tệp là một URL hoặc chỉnh sửa chúng trực tiếp như phương thức vận hành thường ngày.

### Phân biệt ba khái niệm dễ nhầm

Giả sử entry ảnh `/public/banner.png` đã được cache:

1. **Freshness/TTL:** response còn được xem là mới để phục vụ client mà không phải lấy lại từ backend hay chưa; có thể do header của upstream hoặc `proxy_cache_valid`.
2. **`inactive`:** entry có được yêu cầu lại trong khoảng thời gian đã cấu hình hay không; nếu không, manager có thể xóa kể cả khi response vẫn còn fresh.
3. **`max_size`:** tổng dung lượng cache trên đĩa có cần được thu hẹp bằng cơ chế loại bỏ entry ít được sử dụng gần đây hay không.

Ví dụ một response được cache với TTL 24 giờ nhưng `inactive=30m`: nếu không ai truy cập trong 30 phút, entry vẫn có thể bị dọn trước khi hết TTL. Ngược lại, entry hết TTL nhưng có request liên tục chưa chắc bị xóa khỏi đĩa ngay; Nginx có thể thực hiện cập nhật hoặc xác thực lại theo chính sách đang dùng.

## 3. Worker thực sự làm gì khi gặp một request có cache?

Ví dụ client truy cập `GET /public/logo.svg` qua một `location` đã bật `proxy_cache public_cache`:

```mermaid
flowchart TD
    A["Client gửi GET /public/logo.svg"]
    W["Worker: chọn server/location, tính cache key"]
    Q{"Entry trong cache<br/>có dùng được?"}
    HIT["HIT: đọc nội dung cache và trả client"]
    FETCH["MISS / cần cập nhật:<br/>yêu cầu backend theo chính sách"]
    SAVE["Nếu được phép cache:<br/>worker ghi tệp và cập nhật metadata"]
    R["Gửi response cho client"]
    A --> W --> Q
    Q -->|"Có, còn fresh"| HIT --> R
    Q -->|"Không"| FETCH --> SAVE --> R
```

Trong thực tế, còn các trạng thái như `EXPIRED`, `BYPASS`, `STALE`, `UPDATING` hay `REVALIDATED` tùy cấu hình và response. Sơ đồ nêu luồng cơ bản để thấy nhiệm vụ tra cứu/ghi cache thuộc về worker; hai helper process chủ yếu thực hiện bảo trì hoặc khôi phục chỉ mục.

### Vì sao dùng shared memory?

Nhiều worker độc lập có thể cùng xử lý các request cho một URL. `keys_zone` cung cấp vùng thông tin cache dùng chung, thay vì mỗi worker tự quản lý một danh mục riêng. Nội dung response chủ yếu nằm trên hệ thống tệp, do vậy cache có thể lớn hơn rất nhiều so với dung lượng `keys_zone`.

Cần tính toán dung lượng RAM cho metadata và số lượng entry dự kiến. Nhiều tệp rất nhỏ tạo áp lực lên số entry và chỉ mục khác với vài tệp lớn tạo áp lực lên dung lượng disk. Tăng `max_size` không đồng nghĩa hệ thống sẽ có thêm chỗ trong `keys_zone`; hai giới hạn xử lý hai nguồn tài nguyên khác nhau.

## 4. Cache manager: theo dõi dung lượng và dọn dẹp

### Nhiệm vụ

Cache manager chạy định kỳ để duy trì cache trong phạm vi mong muốn:

- Loại entry không được truy cập quá thời hạn `inactive`.
- Nếu dung lượng cache vượt `max_size`, loại bỏ dữ liệu theo chính sách gần với **least recently used (LRU)**.
- Nếu có cấu hình `min_free` và dung lượng trống của hệ thống tệp thấp hơn ngưỡng, tiếp tục loại bỏ các entry phù hợp.
- Cập nhật trạng thái liên quan để các worker không tiếp tục coi entry đã bị dọn là còn sẵn sàng.

Hoạt động dọn dẹp không nhất thiết xử lý toàn bộ danh sách cache trong một lượt. Nó được chia thành **nhiều đợt (iterations)** để tránh dồn I/O quá lớn lên ổ đĩa.

Các tham số kiểm soát nhịp dọn của `proxy_cache_path`:

| Tham số | Giá trị mặc định trong tài liệu Nginx | Ý nghĩa |
| --- | --- | --- |
| `manager_files` | `100` | Số mục tối đa được xóa trong một đợt |
| `manager_threshold` | `200ms` | Ngân sách thời gian tối đa cho một đợt |
| `manager_sleep` | `50ms` | Khoảng nghỉ giữa các đợt |
| `max_size` | Không có giá trị mặc định cố định trong directive | Ngưỡng tổng kích thước cần quản lý nếu được đặt |
| `min_free` | Chỉ có hiệu lực khi được cấu hình | Ngưỡng dung lượng trống tối thiểu trên hệ thống tệp |
| `inactive` | `10m` | Thời gian không có truy cập trước khi entry có thể bị loại |

Ví dụ tăng khoảng nghỉ giữa các đợt nếu ổ lưu cache chia sẻ I/O với ứng dụng và có dấu hiệu tranh chấp tài nguyên:

```nginx
proxy_cache_path /var/cache/nginx/public
                 levels=1:2
                 keys_zone=public_cache:20m
                 max_size=2g
                 inactive=30m
                 manager_files=100
                 manager_threshold=200ms
                 manager_sleep=100ms;
```

Đây là **ví dụ minh họa cách điều chỉnh**, không phải khuyến nghị chung cho mọi máy. Đổi các tham số này thay đổi tốc độ dọn và mức tải I/O; cần đo dung lượng, độ trễ và hiệu năng thực tế trước khi tinh chỉnh.

**Giới hạn `max_size` không phải quota cứng được áp dụng tức thời.** Khi có nhiều response mới ghi liên tục, cache có thể tạm vượt ngưỡng vì manager cần thời gian thực hiện các đợt xóa. Nếu ổ đĩa còn rất ít dung lượng trống, việc chỉ đặt `max_size` rồi bỏ qua giám sát filesystem có thể vẫn gây sự cố.

### Tình huống vận hành

Một proxy có `max_size=2g`, `inactive=30m`, và lưu các response ảnh có lượng truy cập không đồng đều. Sau đợt quảng bá, nhiều ảnh ít được xem thêm nhưng tệp vẫn nằm trên đĩa. Manager sẽ dọn các entry lâu không dùng hoặc entry ít được truy cập gần đây khi cần giảm dung lượng. Không cần tự viết cron xóa ngẫu nhiên các tệp cache bên dưới Nginx.

Nếu đĩa vẫn tăng nhanh, phải kiểm tra tổng dung lượng của **toàn bộ** cache zone, log, temporary files, các ứng dụng khác và giới hạn của filesystem; manager chỉ quản lý các cache path mà Nginx đã cấu hình.

## 5. Cache loader: khôi phục chỉ mục từ cache đã có

### Vì sao cần loader?

Dữ liệu cache trên disk có thể sống qua một lần Nginx dừng và chạy lại. Trong khi đó, vùng `keys_zone` là **shared memory của phiên vận hành**, không phải cơ sở dữ liệu bền vững trên ổ đĩa.

Sau khi Nginx bắt đầu chạy với đường dẫn cache, loader được kích hoạt theo lịch và quét các tệp đã tồn tại để **nạp thông tin cache vào vùng nhớ dùng chung**. Nhờ vậy, worker có thể biết lại các entry cũ và tiếp tục sử dụng dữ liệu hợp lệ khi chỉ mục được phục hồi.

Theo tài liệu Nginx, cache loader thường bắt đầu **khoảng một phút sau khi Nginx khởi động**. Nó làm theo đợt để hạn chế ảnh hưởng I/O, rồi kết thúc công việc thay vì chạy liên tục như manager. Tài liệu phát triển Nginx cũng mô tả path loader chạy sau khi khởi động hoặc reload cấu hình.

| Tham số | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `loader_files` | `100` | Số mục tối đa được nạp trong một đợt |
| `loader_threshold` | `200ms` | Giới hạn thời gian của một đợt |
| `loader_sleep` | `50ms` | Khoảng nghỉ giữa các đợt |

Ví dụ cấu hình nhịp phục hồi:

```nginx
proxy_cache_path /var/cache/nginx/public
                 levels=1:2
                 keys_zone=public_cache:20m
                 max_size=2g
                 inactive=30m
                 loader_files=100
                 loader_threshold=200ms
                 loader_sleep=50ms;
```

**Loader không làm nóng cache bằng cách gọi upstream.** Nếu chưa có tệp cache cho một URI, loader không tự gửi request để tạo nội dung. Khi có request mà entry chưa được nạp vào chỉ mục, worker có thể xử lý như cache miss và lấy dữ liệu từ backend theo cơ chế cache thông thường.

### Một dòng thời gian điển hình

```text
T0: Nginx được khởi động
    - Worker bắt đầu phục vụ request.
    - Disk có thể vẫn chứa tệp cache từ lần chạy trước.
    - Chỉ mục shared memory phải ở trạng thái được thiết lập cho chu kỳ mới.

T0 đến khoảng T0+60s:
    - Request vẫn được xử lý bình thường.
    - Không nên mặc định toàn bộ cache cũ đã được index.

Khoảng T0+60s:
    - Cache loader bắt đầu xử lý các tệp còn trên disk.
    - Nạp metadata từng đợt; giữa các đợt có nghỉ.

Sau khi hoàn tất:
    - Loader kết thúc.
    - Worker tiếp tục đọc/ghi cache trên đường request.
    - Cache manager tiếp tục bảo trì dung lượng và entry không hoạt động.
```

Thời điểm và thời lượng thực tế phụ thuộc phiên bản, số lượng entry, cấu hình và tải hệ thống. Với cache lớn, quá trình nạp có thể chưa hoàn tất trong ít phút đầu tiên. Do đó, tỷ lệ `HIT` thấp ngay sau khi dịch vụ mới khởi động **chưa đủ để kết luận cache file đã mất**.

### Khởi động lại, reload cấu hình và xóa cache khác nhau thế nào?

| Thao tác | Điều thường xảy ra | Có xóa nội dung cache trên disk không? |
| --- | --- | --- |
| `nginx -s reload` / `systemctl reload nginx` | Master nạp cấu hình mới hợp lệ; worker cũ rút dần, worker mới xử lý request; các helper được điều phối theo vòng đời cấu hình | Không tự động xóa cache file |
| Restart dịch vụ Nginx | Các tiến trình của lần chạy trước kết thúc; phiên mới thiết lập lại runtime state, loader hỗ trợ nhận diện cache file có sẵn | Không, nếu cache directory và dữ liệu vẫn tồn tại |
| Xóa cache directory hoặc cache volume | Các tệp đã lưu biến mất; request sau đó phải tạo cache mới theo chính sách | Có; đây là thao tác dữ liệu riêng |
| Thay `proxy_cache_key` hoặc path cache | Entry cũ có thể không còn khớp key/path mới | Không nhất thiết xóa tệp cũ, nhưng có thể dẫn đến nhiều `MISS` |

Với reload, Nginx có thể tái sử dụng vùng shared memory phù hợp. Vì vậy không được suy diễn rằng **mọi reload đều xóa index, làm mọi request đầu tiên thành `MISS`**, cũng không được xem reload như lệnh purge cache. Nếu thay đổi kích thước vùng nhớ, tên zone hoặc định dạng/cấu trúc cache, cần kiểm tra tác động theo phiên bản Nginx và môi trường cụ thể.

## 6. Cấu hình thực hành hoàn chỉnh: reverse proxy có cache

Giả sử Nginx đứng trước backend HTTP `127.0.0.1:8080`. Backend cung cấp hình ảnh công khai dưới `/public/`; dữ liệu không chứa thông tin cá nhân và không thay đổi theo người đăng nhập. Mục tiêu là giới hạn tổng cache 2 GiB, loại mục không được xem trong 30 phút và quan sát trạng thái cache qua log.

Cấu hình dưới đây đặt trong **ngữ cảnh `http`** (ví dụ file được include từ khối `http`). Chỉ áp dụng sau khi tạo directory cache và cấp quyền phù hợp cho tiến trình Nginx.

```nginx
# Trong context http:
proxy_cache_path /var/cache/nginx/public
                 levels=1:2
                 keys_zone=public_cache:20m
                 max_size=2g
                 inactive=30m
                 use_temp_path=off
                 manager_files=100
                 manager_threshold=200ms
                 manager_sleep=50ms
                 loader_files=100
                 loader_threshold=200ms
                 loader_sleep=50ms;

log_format cache_diag
    '$remote_addr "$request" status=$status '
    'upstream=$upstream_addr upstream_time=$upstream_response_time '
    'cache=$upstream_cache_status request_time=$request_time';

server {
    listen 80;
    server_name cache.example.test;

    access_log /var/log/nginx/cache-access.log cache_diag;
    error_log  /var/log/nginx/cache-error.log warn;

    location /public/ {
        proxy_pass http://127.0.0.1:8080;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_cache public_cache;
        proxy_cache_key "$scheme$host$request_uri";
        proxy_cache_valid 200 10m;
        proxy_cache_valid 404 30s;
        proxy_cache_lock on;

        # Đối với demo chỉ cache nội dung công khai:
        # request có Cookie/Authorization không tra/ghi cache dùng chung.
        proxy_cache_bypass $http_authorization $http_cookie;
        proxy_no_cache    $http_authorization $http_cookie;

        add_header X-Cache-Status $upstream_cache_status always;
    }

    location / {
        proxy_pass http://127.0.0.1:8080;
    }
}
```

Giải thích điểm liên hệ trực tiếp đến manager/loader:

1. `proxy_cache_path` tạo **vùng cache có đường dẫn disk và `keys_zone`**. Chính đường dẫn này là đối tượng mà cache manager/cache loader quản lý.
2. `proxy_cache public_cache` trong `location /public/` bật việc đọc/ghi cache ở worker cho những request phù hợp.
3. `proxy_cache_valid` đặt thời gian fresh của những status code được chỉ định **khi không bị chính sách header upstream có ưu tiên cao hơn ngăn cản**.
4. `max_size` và `inactive` ảnh hưởng việc **manager dọn**; chúng không quyết định một response có private hay nên cache hay không.
5. `loader_*` ảnh hưởng nhịp **khôi phục metadata từ disk** khi loader thực hiện công việc; chúng không thay `proxy_cache_valid`.
6. `proxy_cache_lock on` có thể giảm số request đồng thời cùng đi đến backend khi đang tạo cache cho một key chưa có, nhưng không bảo đảm mọi đợt tải cao đều chỉ có một request tới upstream.
7. `$upstream_cache_status` cho phép quan sát hành vi cache của worker, thường gồm `MISS`, `HIT`, `BYPASS`, `EXPIRED`, `STALE`, `UPDATING` và `REVALIDATED` tùy tình huống.

Tên `cache.example.test` thuộc miền dành cho thử nghiệm; muốn truy cập từ trình duyệt thực tế cần dùng domain phù hợp, DNS và (nếu chạy công khai) TLS/HTTPS. Ví dụ chỉ minh họa HTTP trên loopback/môi trường lab; khi triển khai HTTPS thật, cơ chế cache trên đĩa vẫn là cùng nguyên lý, còn `server` và kết nối sẽ bổ sung cấu hình TLS.

### Kiểm chứng nhanh

Trước tiên xác minh backend tồn tại, Nginx nạp cấu hình được và directory cache có thể ghi được:

```bash
curl -I http://127.0.0.1:8080/public/logo.svg

sudo nginx -t
sudo systemctl reload nginx
```

Dùng `--resolve` để truy cập đúng virtual host trên máy local, không cần tạo DNS:

```bash
curl -I --resolve cache.example.test:80:127.0.0.1 \
  http://cache.example.test/public/logo.svg

curl -I --resolve cache.example.test:80:127.0.0.1 \
  http://cache.example.test/public/logo.svg
```

Nếu backend trả response được phép cache, key giống nhau và không có điều kiện khác cản trở, request đầu tiên thường có `X-Cache-Status: MISS`, request tiếp theo thường là `HIT`. Dùng `GET` khi cần kiểm tra chắc hơn hành vi lưu nội dung; `HEAD` cũng được Nginx hỗ trợ cache mặc định nhưng có thể chịu tác động từ quy tắc cache/response của ứng dụng.

Nếu chỉ thấy `MISS`, kiểm tra các header `Cache-Control`, `Expires`, `Set-Cookie`, `Vary` của backend, cùng `proxy_cache_bypass`, `proxy_no_cache`, trạng thái HTTP và `proxy_cache_key`. Nginx thường không cache response có `Set-Cookie` hoặc header ngăn cache, trừ khi có cấu hình thay đổi cách xử lý header.

**Lưu ý kiểm soát truy cập:** ví dụ cố ý tránh cache các request có `Cookie` hoặc `Authorization`. Khi ứng dụng tạo response theo người dùng, tuyệt đối không dùng một cache key chung cho dữ liệu riêng tư. Cần tách route public/private, đánh giá header upstream và áp dụng chiến lược cache phù hợp trước khi mở rộng.

## 7. Quan sát tiến trình thật và hoạt động cache

### Nhìn vào bảng tiến trình

Trên Linux, tùy thời điểm và cấu hình, có thể thấy:

```bash
ps -eo pid,ppid,stat,args | grep '[n]ginx:'
```

Ví dụ đầu ra mang tính minh họa:

```text
1001     1  Ss   nginx: master process /usr/sbin/nginx
1002  1001  S    nginx: worker process
1003  1001  S    nginx: worker process
1004  1001  S    nginx: cache manager process
1005  1001  S    nginx: cache loader process
```

Cache loader có thể **không xuất hiện khi quan sát muộn** vì tiến trình này kết thúc sau khi hoàn thành việc quét/nạp metadata. Việc không thấy `cache loader process` trong `ps` **không đủ để xác định loader không từng chạy**. Ngược lại, có cache manager trong process list cũng không chứng minh mọi URL đã bật cache; phạm vi cache vẫn được quyết định bởi `proxy_cache` tại `http`, `server` hoặc `location`.

### Đo những gì?

| Chỉ báo | Cách quan sát | Diễn giải thận trọng |
| --- | --- | --- |
| Trạng thái cache | `X-Cache-Status` trong lab; `$upstream_cache_status` trong log | Biết request đang HIT/MISS/BYPASS/EXPIRED tùy chính sách |
| Thời gian đáp ứng | `$request_time` và `$upstream_response_time` | So sánh latency cache hit và backend; cần tính cả TLS/mạng |
| Dung lượng cache | `du -sh /var/cache/nginx/public` | Kích thước dữ liệu đã lưu trên disk tại thời điểm đo |
| Dung lượng trống | `df -h /var/cache/nginx/public` | Xem filesystem có đủ dung lượng cho cache và các tệp khác |
| Số tệp cache | `find /var/cache/nginx/public -type f | wc -l` | Thể hiện mật độ entry, không thay được đo dung lượng |
| Tiến trình | `ps -eo pid,ppid,stat,args` | Xem worker, manager và loader (nếu đang tồn tại) |
| Log lỗi | `tail -n 100 /var/log/nginx/cache-error.log` | Tìm lỗi quyền truy cập, I/O, disk và upstream |

Những lệnh `du`/`find` đi qua nhiều tệp có thể tốn I/O khi cache lớn; hãy cân nhắc thời điểm đo trên hệ thống đang tải cao. Dùng quyền đọc phù hợp cho đường dẫn cache; các đường dẫn ví dụ không nhất thiết giống cài đặt thực tế.

### Tách vấn đề backend và vấn đề cache

Giả sử endpoint `/public/logo.svg` trả `200` khi gọi thẳng backend, nhưng Nginx luôn trả `MISS`:

- Worker có đang dùng `location` chứa `proxy_cache public_cache` không? Kiểm tra virtual host và đường dẫn.
- Response có header không cho cache hoặc đang mang `Set-Cookie` không?
- Có header `Authorization`/`Cookie` khiến request bị bypass theo chính sách ví dụ không?
- Key có thay đổi do query string hoặc tên host không?
- Cache directory có quyền ghi đúng và filesystem còn chỗ trống không?
- `keys_zone` có đủ dung lượng metadata cho số lượng key dự kiến không?

Nếu `HIT` đang tốt nhưng disk tăng nhanh, kiểm tra `max_size`, `inactive`, tốc độ ghi dữ liệu, số cache path và sức tải I/O của manager. Đây là hai nhóm sự cố khác nhau: **khả năng cache một response** và **khả năng quản lý vòng đời dữ liệu đã cache**.

## 8. Các tình huống dễ gây hiểu nhầm

### Tình huống A: Restart làm giảm HIT trong vài phút đầu

Một website dùng cache file trên SSD. Sau restart, dữ liệu trên disk vẫn tồn tại nhưng `HIT` giảm, backend tăng CPU.

Cách giải thích hợp lý là vùng metadata cần được thiết lập/khôi phục và loader cần thời gian quét tệp. Tuy nhiên, vẫn phải kiểm tra xem cache path có được mount đúng, quyền đọc có thay đổi và cache key có còn như trước hay không. Tránh kết luận bằng một chỉ số HIT đơn lẻ.

### Tình huống B: Cache vượt `max_size` trong thời gian ngắn

Khi nhiều response lớn được ghi cùng lúc, tốc độ tăng dung lượng có thể vượt tốc độ manager xóa. `max_size` là ngưỡng được **thực thi nền, theo đợt** nên filesystem có thể tạm tăng vượt ngưỡng. Giảm `max_size` không giải phóng toàn bộ dung lượng ngay lập tức.

Cách xử lý là kiểm tra tốc độ ghi cache, dung lượng filesystem và các thông số manager, cân nhắc chính sách cache hoặc tăng tài nguyên đĩa khi phù hợp. Không nên vội xóa cache file thủ công trong lúc Nginx đang phục vụ request.

### Tình huống C: TTL còn dài nhưng entry biến mất

Response có TTL một ngày, song ít người truy cập và `inactive=30m`. Sau thời gian không được dùng, manager có thể dọn entry. Khi có request tiếp theo, worker phải lấy lại từ backend. Điều này tuân theo thiết kế; `inactive` và TTL là hai cơ chế khác nhau.

### Tình huống D: Có worker nhưng không thấy cache loader

Máy chạy ổn định nhiều giờ sau khi khởi động. Loader đã làm việc và thoát nên danh sách tiến trình hiện tại không còn dòng `nginx: cache loader process`. Để đánh giá cache, cần xem cấu hình, file cache, log và trạng thái request; không coi absence của tiến trình ngắn hạn là lỗi mặc định.

### Tình huống E: Reload xong request vẫn HIT

Nginx áp dụng cấu hình mới bằng graceful reload; thư mục cache cũ vẫn tồn tại, shared memory phù hợp có thể được tái sử dụng. Vì thế một số hoặc nhiều request vẫn HIT. Reload không phải một API xóa cache và không đảm bảo làm lại cache từ đầu.

## 9. Ranh giới kiến trúc khi mở rộng hệ thống

Cache trên disk là cache **cục bộ theo Nginx instance/host hoặc volume** trong cách triển khai thông thường. Nếu có hai Nginx node phía sau load balancer, mỗi node dùng disk và `keys_zone` riêng thì tỷ lệ HIT có thể khác nhau, dù cùng một URL. Cache manager và loader của node A không tự đồng bộ file với node B. Cần thiết kế tầng cache dùng chung hoặc CDN nếu bài toán yêu cầu tái sử dụng cache qua nhiều máy, đồng thời đánh giá khả năng nhất quán của dữ liệu.

Việc Nginx cân bằng tải tới nhiều `upstream` không tự làm cache phân tán. `proxy_cache_key` và các header liên quan đến host, scheme, query string, cookie, authorization cần được thiết kế nhất quán, nhất là khi website phục vụ nhiều virtual host hoặc nhiều tenant.

Cache manager/cache loader cũng không phụ trách:

- **TLS/HTTPS:** Nginx xử lý TLS tại endpoint được cấu hình; helper cache không chọn chứng chỉ.
- **WebSocket:** các kết nối nâng cấp giao thức có yêu cầu proxy riêng; không áp dụng mô hình cache HTTP response thông thường cho phiên WebSocket đang hoạt động.
- **gRPC:** cần cấu hình phù hợp với HTTP/2 và `grpc_pass`; nếu sử dụng tính năng cache tương ứng của module, phải phân biệt rõ directive và loại response được cache.
- **Rate limiting / access control:** worker áp dụng quy tắc theo `location`; cache không phải biện pháp phân quyền.
- **Logging:** access/error log và số liệu quan sát giúp chẩn đoán; manager và loader không thay chức năng theo dõi request hoặc ghi log phục vụ client.

### Các nguyên tắc an toàn khi triển khai cache

1. Chỉ cache nội dung phù hợp: xác định rõ public/private, kiểm tra `Set-Cookie`, `Cache-Control`, `Authorization` và cách chọn key.
2. Dùng namespace riêng cho dữ liệu khác phạm vi an toàn; tránh dùng chung key giữa tenant hoặc các host trả nội dung khác nhau.
3. Cấp quyền thư mục cache cho đúng user của Nginx, tránh chia sẻ rộng hoặc dùng disk không được quản lý.
4. Giám sát disk, inode và tỷ lệ HIT/MISS; một ngưỡng `max_size` không thay thế quan sát tài nguyên.
5. Kiểm thử restart/reload trong môi trường đại diện để nhận biết sự thay đổi của HIT, I/O và upstream load.
6. Khi cần chủ động vô hiệu hóa nội dung, thiết kế cơ chế invalidation/purge phù hợp với edition/module đang dùng; không dựa vào cache manager để xóa một URL cụ thể ngay lập tức.

## 10. Bài tập thực hành và câu hỏi kiểm tra

**Bài tập 1 — Nhận diện tiến trình.** Chạy `ps -eo pid,ppid,stat,args` trên máy Nginx có bật disk cache. Hãy phân biệt master, worker, manager, loader; giải thích tại sao loader có thể không xuất hiện trong lần kiểm tra sau.

*Đáp án gợi ý:* Master điều phối, worker phục vụ request, manager dọn dữ liệu định kỳ; loader chạy ngắn hạn để nạp metadata từ tệp cache. Nếu đã hoàn tất công việc, loader không còn là một tiến trình chạy lâu dài.

**Bài tập 2 — Phân biệt các ngưỡng.** Một entry được cache với `proxy_cache_valid 200 24h` nhưng không ai truy cập trong 40 phút; `inactive=30m`. Có chắc entry còn trên đĩa trong 24 giờ không?

*Đáp án gợi ý:* Không. Manager có thể dọn entry theo `inactive` trước khi TTL hết hạn. TTL quyết định freshness, còn `inactive` quyết định thời gian không truy cập được giữ lại.

**Bài tập 3 — Điều tra `MISS` sau restart.** Nginx mới được restart; cache directory vẫn có hàng trăm nghìn tệp, song tỷ lệ HIT thấp. Hãy lập thứ tự kiểm tra ngắn.

*Đáp án gợi ý:* Xác minh directory/volume và quyền truy cập; kiểm tra cache key/path, location và header cản cache; xác nhận quá trình loader chưa hoàn tất hoặc shared memory mới được thiết lập; quan sát `$upstream_cache_status` và tải backend theo thời gian.

**Bài tập 4 — Dung lượng.** `max_size=2g` nhưng lệnh đo disk ghi nhận khoảng 2,2 GiB ngay sau một đợt tải. Có nhất thiết Nginx cấu hình sai không?

*Đáp án gợi ý:* Chưa chắc. Manager dọn cache theo từng đợt, nên có thể vượt ngưỡng tạm thời. Cần đo lại trong một khoảng phù hợp, so sánh tốc độ ghi/xóa, kiểm tra `inactive`, các cache path khác và dung lượng trống.

**Bài tập 5 — Tư duy bảo mật.** Một API trả danh sách đơn hàng khác nhau theo cookie phiên đăng nhập. Có nên bật một `proxy_cache_key` chỉ dựa vào URI cho tất cả request không?

*Đáp án gợi ý:* Không. Response chứa dữ liệu theo người dùng không được lưu chung bằng một key thiếu ngữ cảnh xác thực. Cần bypass cache hoặc thiết kế tách biệt và kiểm soát key, header, quyền truy cập tương ứng.

## 11. Những điểm cần ghi nhớ

- **Worker** phục vụ request và thực hiện tra cứu, đọc, ghi nội dung cache.
- **Cache manager** bảo trì vùng cache trên đĩa: xử lý `inactive`, `max_size` và `min_free` theo các đợt có giới hạn công việc.
- **Cache loader** phục hồi metadata của cache file có sẵn vào `keys_zone` sau khi Nginx bắt đầu chu kỳ vận hành; nó không chủ động gửi request tới backend để làm nóng cache.
- **`keys_zone` là shared memory**, còn nội dung cache nằm trong **file trên disk**. Vì vậy metadata và dữ liệu có vòng đời khác nhau.
- **TTL, `inactive`, giới hạn disk và cache key** giải quyết những vấn đề khác nhau. Hiểu chúng giúp chẩn đoán các hiện tượng `MISS`, cache lớn, cache bị loại sớm và lượng request tăng đột biến đến upstream.

### Tài liệu tham khảo chính thức

- [NGINX — Module ngx_http_proxy_module: proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path): định nghĩa `keys_zone`, `inactive`, `max_size` và các tham số manager/loader.
- [NGINX — Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html): kiến trúc master–worker và cách reload cấu hình.
- [NGINX — Development Guide](https://nginx.org/en/docs/dev/development_guide.html): cơ chế helper process, path manager và path loader.
