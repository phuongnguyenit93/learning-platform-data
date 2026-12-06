# Khác biệt của proxy_pass có và không có URI phía sau địa chỉ

## 1. Vì sao chỉ một dấu gạch chéo có thể đổi đường dẫn backend?

Trong Nginx, directive `proxy_pass` giúp chuyển yêu cầu HTTP từ client đến một máy chủ hoặc nhóm `upstream` phía sau. Đây là thành phần cốt lõi khi Nginx làm **reverse proxy**, đồng thời có thể kết hợp virtual host, `location`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC qua các cơ chế tương ứng, kiểm soát truy cập và ghi log.

Hai cấu hình dưới đây trông gần giống nhau nhưng **không có cùng ngữ nghĩa**:

```nginx
# Không có phần URI sau địa chỉ upstream:
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}

# Có phần URI "/" sau địa chỉ upstream:
location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
```

Với request `GET /api/products?id=42`, trong trường hợp thông thường không có rewrite:

- **Không có URI sau địa chỉ**: backend nhận `/api/products?id=42`.
- **Có URI `/` sau địa chỉ**: backend nhận `/products?id=42`.

Dấu `/` cuối không chỉ để “viết URL đẹp hơn”. Nó tạo ra **một phần URI** cho `proxy_pass` và kích hoạt quy tắc **thay thế prefix của location** trong trường hợp Nginx xác định được phần URI cần thay.

Bài học thuộc chương **Reverse proxy** của module `NETWORK_PROXY_NGINX`. Mục tiêu là giải thích chính xác cơ chế định tuyến này để tránh lỗi 404 khi chuyển từ public URL sang URL backend, đồng thời nắm được các ngoại lệ khi dùng `rewrite`, regex location, biến và URI chuẩn hóa.

Sau bài học, bạn có thể:

1. Phân biệt `proxy_pass` có URI và không có URI, không nhầm dấu `/` ở cuối.
2. Dự đoán đường dẫn và query string backend nhận khi dùng prefix location.
3. Giải thích vai trò của `$uri`, `$request_uri` và URI chuẩn hóa.
4. Xác định cách dùng `proxy_pass` trong regex/named location và khi có `rewrite ... break`.
5. Tạo phép thử cục bộ bằng Nginx và `curl` để quan sát đường dẫn thực tế mà backend nhận.
6. Chẩn đoán các lỗi sai prefix, mất dấu slash, 301 ngoài dự kiến, 404 hoặc 502.

## 2. Nhận diện phần địa chỉ và phần URI trong proxy_pass

Cú pháp tổng quát:

```nginx
proxy_pass URL;
```

Ví dụ:

```nginx
proxy_pass http://backend;
proxy_pass http://backend/;
proxy_pass http://backend/service/;
proxy_pass http://127.0.0.1:9000;
proxy_pass http://127.0.0.1:9000/;
proxy_pass https://api.example.test/v2/;
```

Đối với những URL này:

| Giá trị của `proxy_pass` | Địa chỉ upstream | Phần URI sau địa chỉ |
|---|---|---|
| `http://backend` | `backend` | Không có |
| `http://backend/` | `backend` | Có, bằng `/` |
| `http://backend/service/` | `backend` | Có, bằng `/service/` |
| `http://127.0.0.1:9000` | `127.0.0.1:9000` | Không có |
| `http://127.0.0.1:9000/` | `127.0.0.1:9000` | Có, bằng `/` |
| `https://api.example.test/v2/` | `api.example.test` qua HTTPS | Có, bằng `/v2/` |

Cần phân biệt **địa chỉ upstream** với **URI của request tới upstream**. Thay tên máy chủ, cổng hoặc `http`/`https` không tự quyết định việc bỏ prefix. Việc Nginx có thay phần đường dẫn nào hay không chủ yếu phụ thuộc **proxy_pass có URI hay không** và dạng `location`/các bước xử lý request.

Chữ `backend` ở ví dụ là hostname được hệ thống phân giải phù hợp hoặc tên nhóm `upstream` được khai báo trong Nginx. Khi dùng địa chỉ hostname, cần bảo đảm việc phân giải DNS hoạt động theo kiểu cấu hình đang sử dụng.

### Một quy tắc dễ nhớ

```text
Client: GET /api/products?limit=10

location /api/ {
    proxy_pass http://backend;
}
                 └─────────────> Backend: /api/products?limit=10

location /api/ {
    proxy_pass http://backend/;
}
                 └─────────────> Backend: /products?limit=10
```

Trong ví dụ này, `/api/` là **prefix khớp của location**. `/` ở cuối `proxy_pass` là **URI thay thế**.

## 3. Trường hợp không có URI: proxy_pass http://backend;

Cấu hình:

```nginx
server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

`proxy_pass` chỉ có **scheme + địa chỉ**; không có dấu `/` hoặc một đường dẫn nào phía sau địa chỉ.

Nếu Nginx nhận:

```http
GET /api/products?page=2 HTTP/1.1
Host: api.example.test

```

và request chưa bị đổi URI trong quá trình xử lý, upstream sẽ nhận request target tương ứng với URI gốc:

```http
GET /api/products?page=2 HTTP/1.1
```

Điều quan trọng: đây là hành vi **không có URI** của `proxy_pass`, không phải do `location /api/` tự quyết định giữ hay bỏ prefix. Với URI chưa bị đổi, Nginx chuyển request URI **ở dạng client đã gửi**, theo quy tắc của proxy module.

Trường hợp này phù hợp khi:

- Backend tự định nghĩa route dưới `/api/`, giống URL công khai.
- Nginx chỉ là điểm vào và không cần ánh xạ lại cấu trúc đường dẫn.
- Backend cần nhận URI gốc để phục vụ routing, kiểm tra hoặc ký request theo một quy ước đã được xác lập.

Nhưng có ngoại lệ quan trọng: **nếu URI hiện tại đã được thay đổi trong lúc xử lý request**, `proxy_pass` không có URI có thể gửi **URI hiện tại đã được chuẩn hóa và thay đổi**, thay vì dạng URI gốc. Điều này đặc biệt liên quan đến `rewrite` và internal redirect, được giải thích riêng ở phần sau.

Không nên diễn giải câu “không có URI thì luôn giữ nguyên byte-for-byte URL gốc trong mọi tình huống”. Với cấu hình có rewrite, điều đó có thể không đúng.

## 4. Trường hợp có URI: proxy_pass http://backend/;

Cấu hình:

```nginx
server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:9000/;
    }
}
```

Dấu `/` ở cuối địa chỉ là **phần URI** được khai báo trong `proxy_pass`.

Trong **prefix location thông thường**, Nginx xác định phần URI đã chuẩn hóa khớp với location, rồi thay phần đó bằng URI được viết trong `proxy_pass`:

```text
URI client đang xử lý: /api/products
Prefix của location:   /api/
URI của proxy_pass:    /
Phần còn lại:          products

URI gửi upstream:      /products
```

Nếu request có query `?page=2` và không có rewrite thay đổi arguments, backend sẽ nhận:

```http
GET /products?page=2 HTTP/1.1
```

Một cách mô tả trực quan cho **prefix location đơn giản**:

```text
URI upstream = URI trong proxy_pass
             + phần đường dẫn còn lại sau prefix location
             + query string phù hợp
```

Đây là **quy tắc ghép đường dẫn**, không phải phép nối tùy ý toàn bộ URL của client. Nó áp dụng khi Nginx xác định được prefix cần thay trên URI chuẩn hóa. Các trường hợp regex/named location, rewrite `break` và biến trong `proxy_pass` có quy tắc riêng.

### Thay bằng prefix khác

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/internal/v2/;
}
```

Với `/api/products`:

```text
/api/products
      │
      └── Bỏ phần prefix /api/
          rồi thay bằng /internal/v2/

Backend nhận: /internal/v2/products
```

Bạn có thể dùng mẫu này khi public API muốn đường dẫn đơn giản, còn backend định tuyến dưới `/internal/v2/`.

## 5. Dấu slash cuối trong cả location và proxy_pass

Hai dấu slash thường bị nhầm:

- Dấu slash cuối `location /api/` là **một phần prefix cần khớp**.
- Dấu slash cuối `proxy_pass http://backend/;` là **một phần URI thay thế**.

### 5.1. Bảng so sánh bốn cấu hình

Giả sử client gửi `GET /api/products`, Nginx dùng **prefix location** và không có rewrite:

| Location | `proxy_pass` | URI backend thường nhận |
|---|---|---|
| `/api/` | `http://backend` | `/api/products` |
| `/api/` | `http://backend/` | `/products` |
| `/api/` | `http://backend/v2/` | `/v2/products` |
| `/api/` | `http://backend/v2` | `/v2products` |

Dòng cuối thường là **lỗi do thiếu dấu `/` phân cách**. Nginx ghép URI thay thế `/v2` với phần còn lại `products`, tạo `/v2products`, chứ không tự thêm slash.

So sánh kỹ hai cách viết:

```nginx
# Phần còn lại "products" được ghép vào "/v2/":
location /api/ {
    proxy_pass http://backend/v2/;
}

# Phần còn lại "products" bị ghép sát vào "/v2":
location /api/ {
    proxy_pass http://backend/v2;
}
```

Khi muốn ánh xạ một thư mục con, quy ước thực dụng thường là **prefix location kết thúc bằng `/` và URI đích cũng kết thúc bằng `/`**. Nếu backend cần giữ nguyên prefix `/api/`, hãy **bỏ hoàn toàn phần URI** ở `proxy_pass`.

### 5.2. Prefix không có slash cuối có thể khớp ngoài ý định

```nginx
location /api {
    proxy_pass http://backend/;
}
```

Prefix `/api` còn khớp `/apix` và `/apiary` vì đây chỉ là phép so khớp prefix chuỗi. Khi đó việc thay prefix có thể tạo URI không mong đợi.

Nếu mục tiêu là nhóm route dưới `/api/`, hãy viết `location /api/` và xử lý riêng `/api` khi cần. Ngoài ra, cách Nginx tự redirect đường dẫn thiếu slash cũng cần chú ý.

### 5.3. Request đúng bằng /api có thể nhận 301

Khi một prefix location **kết thúc bằng slash** và sử dụng `proxy_pass` hoặc một số cơ chế pass tương tự, Nginx có thể tự trả **301** để thêm slash cuối cho request bằng đúng đường dẫn prefix bỏ slash:

```nginx
location /api/ {
    proxy_pass http://backend/;
}
```

Client gửi `GET /api` có thể nhận 301 đến `/api/` theo cơ chế tự động này. Nó không phải lỗi backend. Nếu muốn hành vi khác, cấu hình exact location rõ ràng:

```nginx
location = /api {
    return 301 /api/;
}

location /api/ {
    proxy_pass http://backend/;
}
```

Trong ví dụ, exact location nêu chủ đích redirect ra ngoài rõ ràng. Nếu muốn backend trực tiếp xử lý `/api`, thay `return` bằng handler phù hợp; cần kiểm tra URI backend nhận.

## 6. Quy tắc URI chuẩn hóa và URL gốc

Một điểm sâu hơn là Nginx phân biệt:

- **URI gốc client gửi**, có thể xem qua `$request_uri`.
- **URI hiện tại đã chuẩn hóa**, có thể quan sát gần đúng qua `$uri` và `$args`.
- **URI upstream được dựng**, phụ thuộc `proxy_pass` và trạng thái xử lý request.

Ví dụ client gửi đường dẫn có hai dấu slash liên tiếp:

```text
GET /api//products?x=1
```

Với thiết lập phổ biến `merge_slashes on`, Nginx chuẩn hóa đường dẫn để chọn location và xử lý thành `/api/products`.

- `proxy_pass http://backend;` **không có URI** và request chưa bị thay đổi có thể chuyển tiếp dạng URI gốc `/api//products?x=1` mà client đã gửi.
- `proxy_pass http://backend/;` **có URI** sẽ thay prefix trên URI đã chuẩn hóa, nên thường chuyển thành `/products?x=1`.

Trong môi trường thực tế, URL có `%XX`, dấu chấm hoặc nhiều slash còn có thể được chuẩn hóa theo quy tắc Nginx. Vì vậy, sự khác biệt không chỉ là “bỏ prefix” mà còn có thể liên quan **dạng URI được gửi tới backend**.

**Không nên đặt chính sách xác thực chỉ ở một tầng dựa vào giả định rằng frontend và backend sẽ luôn chuẩn hóa mọi dạng URI giống nhau.** Khi routing vào backend có ý nghĩa bảo mật, hãy kiểm tra các URI có mã hóa ký tự, đường dẫn lạ và quy tắc chuẩn hóa ở từng tầng.

### Bộ biến hữu ích khi kiểm tra

| Biến | Giá trị và mục đích |
|---|---|
| `$request_uri` | URI ban đầu client gửi, thường gồm query string |
| `$uri` | URI path hiện tại đã chuẩn hóa, có thể đổi do rewrite/internal redirect |
| `$args` | Query string hiện tại, có thể được thay đổi |
| `$upstream_addr` | Địa chỉ backend thực sự được liên hệ |
| `$upstream_status` | Trạng thái của backend trong giai đoạn upstream |

**Lưu ý:** `$uri` hiển thị ở Nginx phía trước không nhất thiết chính là URI backend nhận khi `proxy_pass` có URI. Phần URI của `proxy_pass` có thể tạo đường dẫn upstream khác **mà không làm `$uri` của frontend tự đổi thành đường dẫn đó**. Muốn chắc chắn, cần log hoặc phản chiếu **request target tại backend**.

## 7. Query string có bị mất khi cắt prefix không?

Trong các ví dụ prefix location thông thường, việc có hoặc không có URI sau `proxy_pass` **không mặc nhiên loại bỏ query string**.

```nginx
location /api/ {
    proxy_pass http://backend/;
}
```

Request:

```http
GET /api/products?page=2&sort=asc HTTP/1.1
```

thường trở thành:

```http
GET /products?page=2&sort=asc HTTP/1.1
```

Nếu không có phần URI sau upstream:

```nginx
location /api/ {
    proxy_pass http://backend;
}
```

backend nhận `/api/products?page=2&sort=asc` nếu request chưa bị đổi URI.

Bảng phân biệt:

| Thành phần | Không URI (`http://backend`) | Có URI (`http://backend/`) |
|---|---|---|
| Path ban đầu | `/api/products` | `/api/products` |
| Path gửi backend | `/api/products` | `/products` |
| Query string ban đầu | `page=2&sort=asc` | `page=2&sort=asc` |
| Query backend thường nhận | `page=2&sort=asc` | `page=2&sort=asc` |

Khi `rewrite` cố ý đổi `$args`, khi replacement có dấu `?` hoặc khi `proxy_pass` sử dụng biến/URI phức tạp, hành vi query có thể khác. Cần xác định chính xác **ai tạo query string cuối cùng**.

Ví dụ, `rewrite ^/old$ /new? last;` bỏ query cũ theo cú pháp rewrite; đó là tác động **của rewrite**, không phải do việc `proxy_pass` có hoặc không có dấu slash cuối.

## 8. Thực hành hoàn chỉnh với backend phản chiếu URI

Cách chắc chắn nhất để hiểu `proxy_pass` là tạo một backend chỉ trả về đường dẫn mà nó nhận, rồi so sánh từng loại proxy.

### 8.1. Cấu hình hai Nginx server logic trên cùng máy

Ví dụ sau dùng Nginx làm **cả proxy và backend mô phỏng**, không cần cài ứng dụng Node.js/Python. Backend sẽ lắng nghe `127.0.0.1:19000`; proxy lắng nghe `127.0.0.1:18080`. Các cổng này chỉ là ví dụ và phải đang rảnh.

Đặt các khối `server` bên trong ngữ cảnh `http` của một cấu hình thử nghiệm Nginx. Ở một số bản cài Linux, file `/etc/nginx/conf.d/*.conf` đã được include từ khối `http` nên không lồng thêm `http` mới vào file đó.

```nginx
# Backend giả lập: in đúng URI mà nó đã nhận.
server {
    listen 127.0.0.1:19000;
    server_name backend.test;
    default_type text/plain;

    location / {
        return 200 "backend_request_uri=$request_uri\nbackend_uri=$uri\nbackend_args=$args\n";
    }
}

# Reverse proxy thử nghiệm.
server {
    listen 127.0.0.1:18080;
    server_name proxy.test;

    # Không có URI: giữ prefix /no-uri/ khi chưa rewrite.
    location /no-uri/ {
        proxy_pass http://127.0.0.1:19000;
        proxy_set_header Host backend.test;
    }

    # Có URI "/": thay prefix /with-uri/ bằng "/".
    location /with-uri/ {
        proxy_pass http://127.0.0.1:19000/;
        proxy_set_header Host backend.test;
    }

    # Thay prefix bằng một đường dẫn có slash phân cách.
    location /with-prefix/ {
        proxy_pass http://127.0.0.1:19000/internal/;
        proxy_set_header Host backend.test;
    }

    # Cố tình thiếu slash trong URI thay thế.
    location /without-separator/ {
        proxy_pass http://127.0.0.1:19000/internal;
        proxy_set_header Host backend.test;
    }
}
```

Sau khi lưu cấu hình vào vị trí được Nginx thực sự nạp:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19000'
```

Chỉ reload nếu `nginx -t` thành công. Nếu Nginx đã có service đang dùng các cổng đó, sửa cả `listen` và `proxy_pass` cho thống nhất trước khi thử.

### 8.2. Gửi bốn request để quan sát path

```bash
curl -i -H 'Host: proxy.test' \
  'http://127.0.0.1:18080/no-uri/orders?page=2'

curl -i -H 'Host: proxy.test' \
  'http://127.0.0.1:18080/with-uri/orders?page=2'

curl -i -H 'Host: proxy.test' \
  'http://127.0.0.1:18080/with-prefix/orders?page=2'

curl -i -H 'Host: proxy.test' \
  'http://127.0.0.1:18080/without-separator/orders?page=2'
```

Backend phản chiếu `$request_uri` trong body. Dự đoán:

| Đường dẫn client gửi tới proxy | `backend_request_uri` kỳ vọng |
|---|---|
| `/no-uri/orders?page=2` | `/no-uri/orders?page=2` |
| `/with-uri/orders?page=2` | `/orders?page=2` |
| `/with-prefix/orders?page=2` | `/internal/orders?page=2` |
| `/without-separator/orders?page=2` | `/internalorders?page=2` |

Đây là phép thử dễ kiểm chứng vì backend thực sự đọc request mới từ proxy. Nếu một proxy upstream khác hoặc rewrite chen vào, kết quả có thể khác; trong môi trường bài thực hành này không có các bước đó.

### 8.3. Kiểm tra query và sự khác nhau giữa biến ở hai phía

```bash
curl -i -H 'Host: proxy.test' \
  'http://127.0.0.1:18080/with-uri/orders?limit=10&sort=asc'
```

Backend sẽ báo `backend_request_uri=/orders?limit=10&sort=asc` theo cấu hình mẫu. Tại proxy, `$request_uri` ban đầu vẫn là `/with-uri/orders?limit=10&sort=asc`. Việc một upstream nhận `/orders` **không đồng nghĩa** biến `$request_uri` ở proxy cũng đã bị thay.

### 8.4. Thử trường hợp URI không bình thường

Nếu `curl` hỗ trợ `--path-as-is`, có thể kiểm tra cách xử lý hai slash:

```bash
curl --path-as-is -i -H 'Host: proxy.test' \
  'http://127.0.0.1:18080/no-uri//orders'

curl --path-as-is -i -H 'Host: proxy.test' \
  'http://127.0.0.1:18080/with-uri//orders'
```

Mục tiêu là quan sát **bản gốc được gửi qua trường hợp không có URI** và **đường dẫn đã qua chuẩn hóa, thay prefix trong trường hợp có URI**. Nếu máy đang cấu hình `merge_slashes off`, kết quả thay đổi; cần xem cấu hình thực tế trước khi kết luận.

## 9. Rewrite và proxy_pass không có URI

Khi `rewrite` thay URI, câu “không có URI thì giữ nguyên URI client” cần được bổ sung điều kiện.

Ví dụ:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name legacy.test;

    location /legacy/ {
        rewrite ^/legacy/(.*)$ /internal/$1 break;
        proxy_pass http://127.0.0.1:9000;
    }
}
```

Giả sử client yêu cầu `/legacy/orders?x=1`. Trong location này:

1. `rewrite` đổi URI hiện tại từ `/legacy/orders` thành `/internal/orders`.
2. Cờ `break` giữ cấu hình location hiện tại để tiếp tục xử lý request.
3. `proxy_pass` **không có URI** sẽ chuyển **URI đã thay đổi** tới upstream, tức `/internal/orders?x=1`.

Nginx gửi URI mới chứ không nhất thiết `/legacy/orders?x=1`. Query `x=1` được giữ vì `rewrite` ví dụ không đổi arguments.

Đối chiếu:

| Tình huống | URI upstream |
|---|---|
| Không rewrite, `proxy_pass http://backend;` | URI gốc mà client gửi trong cách xử lý thông thường |
| Rewrite `/legacy/orders` → `/internal/orders` bằng `break`, `proxy_pass http://backend;` | URI hiện tại đã đổi, `/internal/orders` |
| Rewrite và tìm lại location bằng `last` | Phụ thuộc location mới và `proxy_pass` được chọn tại location đó |

Điều này xảy ra bởi `proxy_pass` không URI có hai trường hợp: **URI client gốc nếu request gốc được xử lý**, hoặc **URI hiện tại đã chuẩn hóa nếu request đang xử lý một URI đã đổi**.

## 10. Rewrite break trong location có proxy_pass kèm URI

Nginx có một ngoại lệ quan trọng: nếu URI được thay đổi bằng `rewrite ... break` **ngay trong một location có proxy**, URI viết trong `proxy_pass` có thể bị **bỏ qua**, và toàn bộ URI đã rewrite được gửi tới backend.

Ví dụ có chủ đích minh họa:

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /internal/$1 break;

    # "/ignored/" được ghi ở đây để minh họa ngoại lệ.
    proxy_pass http://127.0.0.1:9000/ignored/;
}
```

Với `GET /legacy/orders`, trong tình huống này backend nhận **`/internal/orders`**, chứ không nhận `/ignored/orders`.

Quy tắc trên không mâu thuẫn với cơ chế thay prefix thông thường: cơ chế đó áp dụng khi URI trong `proxy_pass` xác định được phần thay thế; ở đây Nginx đã chuyển URI trong **cùng proxied location** và `break` giữ handler cũ, nên hành vi đặc biệt được dùng.

Trong cấu hình thực tế, nếu phải dùng `rewrite ... break` và proxy ở cùng location, nên viết rõ:

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /internal/$1 break;
    proxy_pass http://127.0.0.1:9000;
}
```

Cách này phản ánh trực tiếp ý định gửi URI đã rewrite. Đừng dựa vào một URI hậu tố mà Nginx sẽ bỏ qua.

### Phân biệt với last

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /internal/$1 last;
}

location /internal/ {
    proxy_pass http://127.0.0.1:9000/;
}
```

`last` làm Nginx **tìm lại location** cho URI mới `/internal/orders`, rồi location `/internal/` mới áp dụng `proxy_pass` có URI `/`, đưa backend đến `/orders`.

Cùng một rewrite target `/internal/orders`, nhưng cờ `break`/`last` và location áp dụng proxy có thể quyết định upstream nhận đường dẫn rất khác nhau.

## 11. Regex location và named location: không nên khai báo URI trong proxy_pass

Ví dụ:

```nginx
location ~ ^/api/v[0-9]+/ {
    proxy_pass http://127.0.0.1:9000;
}
```

Regex location không có một prefix cố định để Nginx xác định chính xác phần URI nào cần thay. Vì vậy, **`proxy_pass` trong regex location nên không có phần URI**.

Ví dụ dạng cần tránh:

```nginx
location ~ ^/api/v[0-9]+/ {
    # Sai quy tắc cho regex location:
    proxy_pass http://127.0.0.1:9000/;
}
```

Nginx có thể báo lỗi cấu hình rằng `proxy_pass` không được có phần URI trong regex location. Với **named location** (`location @fallback`) cũng áp dụng nguyên tắc không dùng phần URI theo cách thay prefix này.

Ví dụ named location trong fallback:

```nginx
location / {
    try_files $uri @app;
}

location @app {
    proxy_pass http://127.0.0.1:9000;
}
```

Handler `@app` được gọi qua internal redirect khi `try_files` không tìm được tài nguyên; không dùng `proxy_pass http://127.0.0.1:9000/;` ở named location.

Nếu cần định tuyến lại URI trong regex location, có thể sử dụng `rewrite` với capture và `break`, hoặc tổ chức prefix location rõ ràng hơn. Cần kiểm tra lại URI cuối cùng và tránh tạo vòng lặp `last`.

## 12. Dùng biến trong proxy_pass thay đổi quy tắc xử lý URI

`proxy_pass` có thể nhận giá trị có biến trong những trường hợp được hỗ trợ, ví dụ để lựa chọn host/upstream hoặc một phần URL. Khi có biến trong tham số, **quy tắc xử lý URI khác** với cách thay prefix đơn giản của một `proxy_pass` cố định.

Theo ngữ nghĩa proxy module, khi trong `proxy_pass` có biến và URL chứa **phần URI**, phần URI đó được chuyển đến server **như đã chỉ định**, thay cho request URI gốc. Không nên giả định Nginx tiếp tục tự cắt prefix location như trong ví dụ `proxy_pass http://backend/;` cố định.

Ví dụ chỉ để so sánh cú pháp:

```nginx
set $backend_origin "http://127.0.0.1:9000";

# Khi value của proxy_pass được mở rộng bằng biến,
# việc tạo URI cần được kiểm chứng riêng.
proxy_pass $backend_origin;
```

Ví dụ trên chỉ có thể đặt trong ngữ cảnh location phù hợp và khi biến được gán đúng trước khi dùng. Trong hệ thống thật, định tuyến động bằng tên host cũng có thể yêu cầu **resolver** tại runtime; các tên host tĩnh được Nginx phân giải lúc nạp cấu hình có thể có hành vi khác tên host được tạo từ biến.

**Không dùng query/header của client làm host proxy tùy ý.** Cấu hình như `proxy_pass http://$arg_target;` khi `$arg_target` do client tự chọn có thể tạo SSRF hoặc truy cập tài nguyên mạng nội bộ. Nên dùng tập upstream cho phép, ánh xạ cố định và kiểm soát đầu vào.

Nếu nhu cầu chỉ là chuyển `/api/` sang `/` trên một backend cố định, không cần biến: cấu hình prefix location với `proxy_pass http://backend/;` dễ hiểu hơn.

## 13. Cách chọn cấu hình theo mong muốn của backend

Giả sử frontend cung cấp `https://shop.example.test/api/orders`, nhưng backend chỉ chạy HTTP tại `127.0.0.1:9000`.

### Trường hợp A: backend cũng có route /api/orders

Dùng **không URI**:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_set_header Host $host;
}
```

Backend nhận `/api/orders`. Đây là lựa chọn tốt nếu backend đã định nghĩa route với prefix `/api/`.

### Trường hợp B: backend chỉ có route /orders

Dùng **URI `/`**:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/;
    proxy_set_header Host $host;
}
```

Backend nhận `/orders`. Nginx đã loại bỏ prefix public `/api/`.

### Trường hợp C: backend chạy dưới /service/v2/orders

Dùng URI đích tương ứng:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/service/v2/;
    proxy_set_header Host $host;
}
```

Backend nhận `/service/v2/orders`.

### Trường hợp D: backend cần một URI rewrite phức tạp

Ví dụ public URL `/legacy/orders`, backend cần `/internal/orders`; có thể dùng rewrite có chủ đích:

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /internal/$1 break;
    proxy_pass http://127.0.0.1:9000;
}
```

Đây là trường hợp cần phân biệt URI mới với URI gốc, không chỉ dùng slash cuối.

### Trường hợp E: proxy đến upstream có nhiều backend

```nginx
upstream app_pool {
    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
}

server {
    listen 80;
    server_name shop.example.test;

    location /api/ {
        proxy_pass http://app_pool/;
        proxy_set_header Host $host;
    }
}
```

`upstream` và `server` nằm trong ngữ cảnh `http`. `proxy_pass http://app_pool/;` vẫn có phần URI `/`, nên vẫn thay prefix `/api/` trong trường hợp thông thường. **Cân bằng tải không làm thay đổi ngữ nghĩa URI**; nó chỉ quyết định backend nào được chọn.

Các địa chỉ `10.0.0.11` và `10.0.0.12` là ví dụ; cần thay bằng backend thật.

## 14. HTTPS/TLS và các giao thức mở rộng

Khi Nginx nhận HTTPS từ client:

```text
Client --HTTPS--> Nginx --HTTP hoặc HTTPS--> Backend
                    |
                    +-- location và proxy_pass quyết định URI
```

TLS termination và phép thay prefix là hai cơ chế riêng. Ví dụ client tới `https://shop.example.test/api/orders`:

- `proxy_pass http://app_pool;` giữ prefix `/api/` trong trường hợp thường.
- `proxy_pass http://app_pool/;` bỏ prefix `/api/` trong trường hợp thường.

Nếu proxy tiếp tục dùng HTTPS tới upstream, cấu hình:

```nginx
location /api/ {
    proxy_pass https://api-backend.example.test/;
    proxy_ssl_server_name on;
}
```

vẫn có phần URI `/`, nên quy tắc thay prefix như trên tiếp tục áp dụng. Khi sử dụng HTTPS đến backend thật, cần cấu hình kiểm tra chứng chỉ/CA, tên máy chủ TLS và chính sách bảo mật phù hợp; chỉ `proxy_ssl_server_name on` chưa đồng nghĩa đã cấu hình đầy đủ xác minh chứng chỉ upstream.

Với **WebSocket**, Nginx cũng dùng `proxy_pass` HTTP nhưng cần xử lý các header `Upgrade`/`Connection` và timeout phù hợp. Việc có hay không có URI sau `proxy_pass` vẫn ảnh hưởng path đưa vào backend cho request mở đầu kết nối WebSocket.

Với **gRPC**, Nginx sử dụng `grpc_pass` thay vì `proxy_pass` trong cấu hình gRPC thông thường; không nên sao chép máy móc quy tắc thay URI của `proxy_pass` sang mọi directive khác.

Với **cache**, `proxy_cache_key` có thể sử dụng các biến URI. Nếu backend nhận URI sau thay prefix nhưng cache key dùng URI client gốc, cần hiểu đây là hai dạng URI khác nhau và thiết kế cache key phù hợp, tránh trộn response của các route có nghĩa khác nhau.

## 15. Ghi log để chẩn đoán sai đường dẫn

Nếu frontend trả `404` dù Nginx vẫn kết nối được backend, hãy kiểm tra **đúng URI mà backend nhận** trước khi thay timeout, worker hay thuật toán cân bằng tải.

Một định dạng log hữu ích đặt trong `http`:

```nginx
log_format proxy_path
    '$remote_addr "$request" status=$status '
    'request_uri="$request_uri" current_uri="$uri" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'rt=$request_time urt=$upstream_response_time';
```

Trong `server`:

```nginx
access_log /var/log/nginx/proxy_path.log proxy_path;
```

Đường dẫn log phải phù hợp quyền và cấu hình thực tế.

**Giới hạn của log frontend:** `$request_uri` thường là URI client gửi, `$uri` là URI hiện tại của Nginx. Khi `proxy_pass` có URI, đường dẫn gửi upstream có thể khác cả hai cách hiển thị đó. Muốn xác định thật chắc, hãy xem log backend hoặc dùng backend phản chiếu URI như ở mục thực hành.

Bảng chẩn đoán:

| Hiện tượng | Nguyên nhân đáng kiểm tra |
|---|---|
| Backend báo 404 tại `/api/orders` | Backend chỉ có `/orders`, nhưng `proxy_pass` không có URI |
| Backend báo 404 tại `/orders` | Backend cần prefix `/api/`, nhưng `proxy_pass` đang có URI `/` |
| Backend nhận `/v2orders` | Thiếu dấu slash phân cách trong URI thay thế `/v2` |
| `/api` nhận 301 đến `/api/` | Prefix location kết thúc bằng slash và Nginx tự redirect |
| Backend nhận URI đã rewrite dù `proxy_pass` không URI | URI đã được sửa bằng rewrite/internal redirect |
| `proxy_pass` với `/ignored/` dường như không có tác dụng | Có `rewrite ... break` trong cùng proxied location |
| `nginx -t` lỗi vì `proxy_pass` có URI trong regex location | Nginx không thể xác định prefix cố định để thay |
| Frontend `$uri` khác đường dẫn backend nhận | `proxy_pass` có phần URI đã tạo request URI mới |
| Backend nhận đường dẫn khác nhau với `//` hoặc `%XX` | URI client gốc và URI chuẩn hóa không giống nhau |
| HTTP 502/504 | Lỗi kết nối/giao thức/timeout upstream; cần phân biệt với sai path |

### Quy trình kiểm tra có thứ tự

1. **Kiểm tra cấu hình được nạp:** dùng `sudo nginx -t` và `sudo nginx -T`, tìm đúng `server`/`location`/`proxy_pass`.
2. **Gửi URL và Host chính xác:** dùng `curl -v -H 'Host: ...'` để tránh kiểm tra nhầm virtual host.
3. **Xác nhận handler/location:** kiểm tra `location` prefix/regex, rewrite và internal redirect.
4. **Quan sát tại backend:** log hoặc phản chiếu `$request_uri` ở backend, so với URI kỳ vọng.
5. **Kiểm tra upstream:** nếu có lỗi 502/504, xác nhận địa chỉ/cổng, backend đang chạy, DNS/TLS, timeout và log lỗi.
6. **Chạy lại bộ request đại diện:** kiểm tra path gốc, đường dẫn có query, slash cuối, chữ hoa/thường và các URI cần chuẩn hóa.

Nếu Nginx có nhiều virtual host hoặc những location regex khác, phải chắc chắn request **đã vào đúng location có `proxy_pass` đang phân tích**.

## 16. Các hiểu nhầm thường gặp

**“`proxy_pass http://backend/;` chỉ khác cách trình bày.”** Sai. `/` là phần URI, nên trong prefix location nó kích hoạt cơ chế thay thế phần prefix khớp.

**“Không có URI nghĩa là backend lúc nào cũng nhận đúng byte URL client gửi.”** Không. Khi URI bị thay đổi trong xử lý request, Nginx có thể gửi URI mới đã chuẩn hóa.

**“Nginx tự thêm slash khi ghép đường dẫn.”** Không. URI thay thế `/v2` và phần còn lại `orders` có thể tạo `/v2orders`. Nếu muốn `/v2/orders`, ghi rõ `/v2/`.

**“`proxy_pass` có URI luôn thay prefix trong mọi location.”** Không. Regex/named location và rewrite `break` có quy tắc riêng.

**“`$uri` tại reverse proxy là request target backend nhận.”** Không chắc. `proxy_pass` có URI có thể dựng request target khác mà không làm biến `$uri` của frontend đổi theo.

**“Nếu backend 404 thì Nginx không kết nối được.”** Không. Backend trả 404 là bằng chứng có phản hồi HTTP từ backend trong nhiều trường hợp; có thể URI upstream bị sai. `502`/`504` mới thường gợi ý các vấn đề kết nối, giao thức hoặc thời gian chờ upstream, dù cần đọc log để kết luận.

**“Query string luôn bị mất khi proxy_pass bỏ prefix.”** Không. Với request thông thường, query thường được giữ; rewrite hoặc cấu hình URI động mới có thể thay đổi hành vi.

**“Cân bằng tải hoặc TLS làm thay đổi quy tắc slash.”** Không. Việc chọn một backend trong `upstream` và bảo vệ kết nối TLS là những bước khác với logic thay URI của `proxy_pass`.

## 17. Bài tập tự kiểm tra

### Bài tập 1 — Dự đoán URI backend

Có:

```nginx
location /api/ {
    proxy_pass http://backend/v3/;
}
```

Client gửi `/api/users/15?lang=vi`. Backend nhận gì?

**Đáp án:** `/v3/users/15?lang=vi`. Nginx thay `/api/` bằng `/v3/` và giữ query cũ trong trường hợp request thông thường.

### Bài tập 2 — Giữ nguyên prefix

Backend đã có route `/api/orders`. Cấu hình hiện tại:

```nginx
location /api/ {
    proxy_pass http://backend/;
}
```

Vì sao backend trả 404?

**Đáp án:** Nginx chuyển `/api/orders` thành `/orders`. Nếu backend chỉ có `/api/orders`, cần đổi thành `proxy_pass http://backend;` để giữ prefix.

### Bài tập 3 — Lỗi thiếu slash

```nginx
location /public/ {
    proxy_pass http://backend/internal;
}
```

Với `/public/report.pdf`, URI backend là gì?

**Đáp án:** `/internalreport.pdf`, vì phần còn lại `report.pdf` được ghép sát `/internal`. Đổi thành `http://backend/internal/` để nhận `/internal/report.pdf`.

### Bài tập 4 — Rewrite và no-URI proxy_pass

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /new/$1 break;
    proxy_pass http://backend;
}
```

Client gọi `/legacy/items?id=1`. Backend nhận gì?

**Đáp án:** `/new/items?id=1`. `break` giữ location hiện tại nhưng URI đã thay đổi; `proxy_pass` không URI gửi URI mới.

### Bài tập 5 — Rewrite break với proxy_pass có URI

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /new/$1 break;
    proxy_pass http://backend/ignored/;
}
```

Backend có nhận `/ignored/items` không?

**Đáp án:** Không. Trong trường hợp rewrite `break` ở cùng proxied location, URI `/ignored/` của `proxy_pass` bị bỏ qua; URI `/new/items` được chuyển tiếp.

### Bài tập 6 — Regex location

Cấu hình sau hợp lệ không?

```nginx
location ~ ^/api/v[0-9]+/ {
    proxy_pass http://backend/;
}
```

**Đáp án:** Không theo quy tắc dùng `proxy_pass` có URI trong regex location; Nginx không biết phần URI prefix cần thay và có thể báo lỗi khi `nginx -t`. Dùng `proxy_pass http://backend;` và xử lý rewrite riêng khi cần.

### Bài tập 7 — Backend phản chiếu URI

Trong ví dụ mục 8, vì sao nên kiểm tra `backend_request_uri` thay vì chỉ nhìn `$uri` ở frontend?

**Đáp án:** Vì `$uri` phía Nginx là URI đang xử lý tại proxy, còn `proxy_pass` có URI có thể tạo URI khác khi gửi upstream. Backend phản chiếu là bằng chứng về request target thực sự nhận được.

### Bài tập 8 — Lựa chọn cấu hình cho API version

Public URL là `/api/users`, backend chỉ phục vụ `/service/v2/users`. Viết prefix location đơn giản nhất.

**Đáp án:**

```nginx
location /api/ {
    proxy_pass http://backend/service/v2/;
}
```

Trong request thông thường, prefix `/api/` được thay bằng `/service/v2/`.

## 18. Ghi nhớ và nguồn đọc thêm

- **`proxy_pass http://backend;`** không có phần URI: khi xử lý request gốc chưa đổi, Nginx chuyển URI ở dạng client gửi; nếu URI đã đổi trong lúc xử lý, Nginx có thể gửi URI hiện tại đã chuẩn hóa.
- **`proxy_pass http://backend/;`** có phần URI `/`: trong prefix location thông thường, Nginx thay prefix khớp của URI chuẩn hóa bằng URI được viết trong `proxy_pass`.
- Dấu slash cuối của URI thay thế là một ký tự thật: `/v2/` và `/v2` có thể tạo kết quả rất khác.
- Query string thường được giữ trong phép thay prefix đơn giản; cần kiểm tra thêm nếu có rewrite hoặc biến.
- `rewrite ... break` trong cùng proxied location có thể khiến URI của `proxy_pass` bị bỏ qua; `last` có thể chọn location khác với luật proxy riêng.
- Trong regex/named location, không dùng phần URI của `proxy_pass` theo cơ chế thay prefix thông thường.
- Khi có biến trong `proxy_pass`, phải xem lại quy tắc dựng URI và phân giải backend.
- **Đọc log backend hoặc phản chiếu request target** là cách trực tiếp nhất để biết Nginx đã gửi URI nào.

Tài liệu tham khảo chính thức:

- [ngx_http_proxy_module — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): ngữ nghĩa khi có/không có URI, URI chuẩn hóa, rewrite và biến.
- [ngx_http_core_module — location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): cách chọn location và xử lý slash cuối.
- [ngx_http_rewrite_module — rewrite](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#rewrite): tác động của `break`/`last` và thay URI.

Trong triển khai Nginx làm reverse proxy, hãy bắt đầu từ **route mà backend thực sự cung cấp**, sau đó chọn cách có hoặc không có URI trong `proxy_pass` và kiểm tra bằng một request cụ thể. Một dấu `/` có thể là nguyên nhân của toàn bộ lỗi định tuyến.
