# Phân biệt cờ last và break trong rewrite

## 1. Tình huống: cùng đổi URI nhưng request đi đến hai nơi khác nhau

Trong Nginx, chỉ thị `rewrite` có thể đổi **URI đang được xử lý** mà không yêu cầu trình duyệt gửi request mới. Hai cờ `last` và `break` thường bị nhầm vì đều kết thúc việc xử lý các chỉ thị rewrite hiện tại. Khác biệt quan trọng nằm ở việc **Nginx có tìm lại `location` cho URI mới hay không**.

Xét một web server kiêm reverse proxy phục vụ đường dẫn cũ `/old/products/42` và cần xử lý nội bộ dưới đường dẫn `/products/42`:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /products/$1 last;
}

location /products/ {
    proxy_pass http://127.0.0.1:3000;
}
~~~

Khi `rewrite` khớp, `last` khiến Nginx **tìm một location mới** cho `/products/42`. Request có thể đi vào `location /products/` và được proxy tới backend.

Nếu thay cờ `last` bằng `break`, Nginx thay URI nhưng **tiếp tục dùng cấu hình của location hiện tại** ở bước này. Khi đó request không tự nhảy sang `location /products/` chỉ vì URI đã đổi. Một content handler, chẳng hạn `proxy_pass`, đang được cấu hình tại location ban đầu sẽ tiếp tục xử lý.

Bài thuộc chương **URI và rewrite** trong mô-đun **NETWORK_PROXY_NGINX**. Khi xây dựng Nginx làm web server và reverse proxy, hiểu chính xác hai cờ này giúp triển khai virtual host và `location`, định tuyến upstream, giữ tương thích URL cũ, xử lý TLS/HTTPS, cache, WebSocket, gRPC, giới hạn truy cập, logging và chẩn đoán request đi sai backend.

**Mục tiêu học tập:**

1. Mô tả được cú pháp `rewrite regex replacement [flag];` và sự khác nhau giữa URI nội bộ với URL mà client nhìn thấy.
2. Giải thích chính xác tác động của `last` và `break` đối với việc chọn `location`.
3. Dự đoán được location nào xử lý request và backend nhận URI gì trong các ví dụ có `proxy_pass`.
4. Theo dõi `$uri`, `$request_uri`, `$args` và cách query string được giữ hoặc thay đổi.
5. Nhận biết vòng lặp internal redirect, lỗi chọn location, sai prefix và cách kiểm thử trước khi reload.

## 2. Trước hết cần phân biệt request URI, location và content handler

Nginx HTTP xử lý request qua nhiều giai đoạn. Ở mức khái quát, sau khi chọn virtual server bằng địa chỉ/cổng và hostname, Nginx xác định location phù hợp, thực hiện các chỉ thị rewrite liên quan, rồi chọn cách tạo response.

~~~mermaid
flowchart TD
    A["Request HTTP: GET /old/item?lang=vi"] --> B["Virtual server đã chọn"]
    B --> C["Chọn location ban đầu"]
    C --> D["rewrite khớp regex và đổi URI"]
    D --> E{"Cờ sử dụng?"}
    E -->|"last"| F["Tìm lại location cho URI mới"]
    E -->|"break"| G["Giữ location hiện tại ở bước này"]
    F --> H["Handler của location mới"]
    G --> I["Handler của location hiện tại"]
    H --> J["Response hoặc upstream"]
    I --> J
~~~

Sơ đồ giản lược hành vi trong **ngữ cảnh `location`**. Trong thực tế còn có server rewrite phase, các module khác và khả năng phát sinh internal redirect tiếp theo từ `try_files`, `index` hoặc `error_page`. Vì vậy “`break` không tìm lại location” nghĩa là **bản thân bước rewrite có cờ `break` không khởi động vòng tìm location mới**, chứ không cam kết request sẽ không bao giờ có internal redirect ở một bước khác.

Ba khái niệm cần tách rõ:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| URI của request | Nginx đang xử lý đường dẫn nào? | `/old/item` rồi đổi thành `/new/item` |
| Location | Bộ quy tắc cấu hình nào đang áp dụng? | `location /old/` hoặc `location /new/` |
| Content handler | Thành phần nào cuối cùng tạo response? | Tệp tĩnh, `return`, `proxy_pass`, `grpc_pass` |

**Thay URI không đồng nghĩa thay location**. Đó chính là điểm phân biệt `last` với `break`.

## 3. Cú pháp và ý nghĩa của `rewrite`

Cú pháp HTTP rewrite module:

~~~nginx
rewrite regex replacement [flag];
~~~

- **`regex`**: biểu thức chính quy so với URI đã được Nginx chuẩn hóa, không trực tiếp so với toàn bộ URL gồm scheme/host.
- **`replacement`**: URI hoặc URL thay thế khi regex khớp; có thể dùng nhóm bắt `$1`, `$2` và biến Nginx.
- **`flag`**: điều khiển bước tiếp theo, thường là `last`, `break`, `redirect` hoặc `permanent`.

Ví dụ:

~~~nginx
rewrite ^/legacy/(.*)$ /v2/$1 last;
~~~

- `^` đánh dấu đầu URI.
- `/legacy/` là tiền tố cần so khớp.
- `(.*)` bắt phần đường dẫn còn lại.
- `$1` tái sử dụng nhóm bắt đầu tiên.
- `last` yêu cầu Nginx tìm location theo URI mới.

Khi nhận `/legacy/orders/9`, replacement là `/v2/orders/9`. Nếu regex không khớp, dòng rewrite này không thay URI và những bước xử lý thích hợp tiếp tục theo cấu hình.

### Hai nhóm cờ rất khác nhau

| Cờ | Loại tác động | Client thấy HTTP redirect? | Có tìm lại location? |
| --- | --- | --- | --- |
| `last` | Rewrite nội bộ, kết thúc tập rewrite hiện tại. | Không tự sinh 3xx. | **Có**, với URI mới. |
| `break` | Rewrite nội bộ, kết thúc tập rewrite hiện tại. | Không tự sinh 3xx. | **Không** do bước rewrite này. |
| `redirect` | Redirect phía client, thường status **302**. | Có. | Client có thể gửi request mới. |
| `permanent` | Redirect phía client, status **301**. | Có. | Client có thể gửi request mới. |

Các cờ `redirect` và `permanent` dùng để gửi phản hồi chuyển hướng khi replacement phù hợp; trong những trường hợp chỉ muốn redirect đơn giản, `return 301 ...` hoặc `return 308 ...` thường dễ đọc hơn. Không dùng `last` hay `break` với mong đợi trình duyệt đổi URL trên thanh địa chỉ.

## 4. `last`: đổi URI rồi chạy lại tìm location

Ví dụ độc lập bên trong một HTTP `server` block:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    default_type text/plain;
    return 200 "Handled by NEW location\n";
}
~~~

Request `GET /old/page?lang=vi` đi qua các bước:

1. Nginx chọn `location /old/` theo URI ban đầu.
2. Rewrite khớp và đổi URI hiện tại từ `/old/page` thành `/new/page`.
3. `last` dừng tập rewrite đang thực thi và yêu cầu tìm lại location cho `/new/page`.
4. Nginx chọn `location /new/` nếu không có location khác có độ ưu tiên cao hơn.
5. Handler của location mới tạo response.

Điều đáng chú ý: **các directive xử lý nội dung của location `/old/` không phải handler cuối cùng** khi `last` đã chuyển sang location mới.

~~~mermaid
flowchart LR
    R["/old/page"] --> O["location /old/"]
    O -->|"rewrite ... last"| U["URI mới /new/page"]
    U --> N["Tìm lại location"]
    N --> L["location /new/"]
    L --> X["Handler của /new/"]
~~~

### Vòng tìm location mới có tuân theo độ ưu tiên không?

Có. Nginx chạy logic chọn location cho URI mới. Vì thế một location chính xác `location = /new/page` hoặc một regex location phù hợp có thể ảnh hưởng đích thực tế, tùy quy tắc ưu tiên. Không nên khẳng định `last` nhất định chọn `location /new/` chỉ vì tên gần giống.

Ví dụ:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    return 200 "prefix\n";
}

location = /new/page {
    return 200 "exact\n";
}
~~~

Với `/old/page`, URI mới `/new/page` khớp **location chính xác**, vì vậy phản hồi từ `location = /new/page`. Khi chuyển sang URI mới, cần đánh giá **toàn bộ tập location**, không chỉ location xuất hiện ngay dưới dòng rewrite.

### Khi nào dùng `last`?

Dùng khi **URI mới phải được xử lý theo một location khác**:

- Chuyển route cũ vào một khu vực route mới đã có handler riêng.
- Chuyển URL của phiên bản API cũ vào location xử lý API mới.
- Muốn location đích áp dụng `root`, `try_files`, cache, proxy hoặc chính sách phù hợp riêng.
- Muốn tận dụng các quy tắc location có sẵn, thay vì nhân bản chúng ở nơi nhận request cũ.

## 5. `break`: đổi URI nhưng tiếp tục ở location hiện tại

Ví dụ độc lập:

~~~nginx
location /old-api/ {
    rewrite ^/old-api/(.*)$ /v2/$1 break;

    proxy_set_header Host $host;
    proxy_pass http://127.0.0.1:4000;
}

location /v2/ {
    return 200 "A different location\n";
}
~~~

Request `GET /old-api/users?id=1`:

1. Nginx chọn `location /old-api/`.
2. Rewrite đổi URI hiện tại thành `/v2/users` và kết thúc tập rewrite bằng `break`.
3. Nginx **không tìm lại location `/v2/`** do bước rewrite ấy.
4. `proxy_pass` ở chính `location /old-api/` tiếp tục xử lý.
5. Với cấu hình proxy không có phần URI như trên, upstream thường nhận `/v2/users?id=1` trong trường hợp URI đã bị rewrite.

~~~mermaid
flowchart LR
    R["/old-api/users"] --> L["location /old-api/"]
    L -->|"rewrite ... break"| U["URI hiện tại /v2/users"]
    U --> C["Giữ context location /old-api/"]
    C --> P["proxy_pass backend :4000"]
~~~

Việc URI hiện tại là `/v2/users` không làm Nginx tự chuyển sang `location /v2/`. Nếu muốn location mới quyết định backend, cache hoặc response, hãy dùng `last`.

### `break` có dừng mọi xử lý của request không?

Không. `break` ngừng xử lý **tập chỉ thị thuộc rewrite module** đang chạy, nhưng Nginx vẫn tiếp tục những giai đoạn thích hợp của request trong cùng location, chẳng hạn xử lý nội dung bằng proxy hoặc phục vụ tài nguyên tĩnh. Vì vậy `break` không tương đương `return` và không tự tạo response.

Ngược lại, khi người học viết:

~~~nginx
location /old-api/ {
    rewrite ^/old-api/(.*)$ /v2/$1 break;

    proxy_pass http://127.0.0.1:4000;
}
~~~

Ý nghĩa không phải là “dừng request ngay sau rewrite”; request vẫn tiếp tục tới backend với URI đã được xử lý lại.

### Khi nào dùng `break`?

Dùng khi **chỉ cần đổi URI trước khi thực hiện handler đang được cấu hình ở location hiện tại**:

- Bỏ hoặc thay một prefix trước khi proxy tới backend đã chọn.
- Chuẩn hóa URI phục vụ nội bộ mà vẫn dùng chính sách proxy hoặc cache của location hiện tại.
- Giữ nguyên đích upstream của location ban đầu dù URI mới có thể trùng prefix với một location khác.

Nếu không cần regex hay xử lý URI phức tạp, có thể giải quyết bài toán bỏ prefix bằng `proxy_pass` có phần URI trong một prefix location; không nhất thiết dùng `rewrite`.

## 6. Bảng so sánh trực diện `last` và `break`

Giả sử hai location phía sau đã được cấu hình:

~~~nginx
location /v2/ {
    proxy_pass http://127.0.0.1:5000;
}

location /old/ {
    proxy_pass http://127.0.0.1:4000;
}
~~~

Đây là hai location mẫu để hình dung đích. Nếu thêm vào `location /old/` một dòng rewrite và thay đổi cờ, kết quả sẽ khác:

| Nội dung trong `location /old/` | URI sau rewrite | Location xử lý tiếp | Backend theo ví dụ |
| --- | --- | --- | --- |
| `rewrite ^/old/(.*)$ /v2/$1 last;` | `/v2/users` | Chọn lại, thường là `/v2/` | `:5000` |
| `rewrite ^/old/(.*)$ /v2/$1 break;` | `/v2/users` | Giữ `/old/` | `:4000` |
| Không có rewrite | `/old/users` | Giữ `/old/` | `:4000` |

Trong hai trường hợp có rewrite, trình duyệt vẫn có thể hiển thị URL `/old/users`. Kết quả proxy khác nhau do **location xử lý cuối cùng**, không phải do Nginx mở cổng hoặc chọn virtual host khác.

**Ghi nhớ:** `last` = “viết lại rồi **tìm location mới**”; `break` = “viết lại rồi **xử lý tiếp tại location hiện tại**”.

## 7. Tương tác giữa rewrite và `proxy_pass`: nguồn lỗi thực tế

Đây là phần rất quan trọng khi dùng Nginx làm reverse proxy.

### 7.1. `proxy_pass` không có phần URI

~~~nginx
location /api/ {
    rewrite ^/api/(.*)$ /internal/$1 break;

    proxy_pass http://127.0.0.1:4000;
}
~~~

Đích `proxy_pass http://127.0.0.1:4000;` **không kèm URI** sau host/cổng. Khi URI đã được đổi bằng `rewrite ... break` trong location này, Nginx gửi **URI đã thay đổi** tới upstream, ví dụ:

| URI client gửi | URI sau rewrite | URI backend thường nhận |
| --- | --- | --- |
| `/api/users` | `/internal/users` | `/internal/users` |
| `/api/users?lang=vi` | `/internal/users` | `/internal/users?lang=vi` |
| `/api/health` | `/internal/health` | `/internal/health` |

Nếu không có rewrite hay biến đổi URI, dạng `proxy_pass` không có phần URI thường chuyển request URI theo quy tắc proxy tương ứng. Nhưng khi URI đã bị rewrite, phải xét rõ cách Nginx sử dụng **URI hiện tại**.

### 7.2. `proxy_pass` có phần URI: chú ý trường hợp rewrite `break`

Một prefix location bình thường có thể dùng:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:4000/;
}
~~~

Khi đó Nginx thường thay phần URI khớp `/api/` bằng `/`, nên `/api/users` trở thành `/users` ở upstream.

Nhưng nếu trong **cùng location** đã rewrite URI bằng `break`:

~~~nginx
location /api/ {
    rewrite ^/api/(.*)$ /internal/$1 break;

    proxy_pass http://127.0.0.1:4000/;
}
~~~

Nginx **bỏ qua phần URI `/` được chỉ định trong `proxy_pass`** ở tình huống URI đã được thay đổi bằng `rewrite ... break` và vẫn dùng location đó. Nó chuyển tiếp **toàn bộ URI đã được rewrite**. Với request `/api/users`, backend có thể nhận `/internal/users`, không phải `/users`.

Đây là hành vi đặc biệt được mô tả trong ngữ nghĩa `proxy_pass` của Nginx. Vì dễ gây nhầm, cấu hình học tập và vận hành nên chọn một cách làm rõ ràng:

- **Chỉ cần bỏ prefix:** dùng `location /api/ { proxy_pass http://backend/; }` nếu phù hợp.
- **Cần rewrite tùy biến:** dùng `rewrite ... break` với `proxy_pass http://backend;` và kiểm tra URI backend nhận được.
- **Cần đổi location và backend:** dùng `rewrite ... last` rồi đặt `proxy_pass` tại location mới.

**Không** dựa vào dấu slash ở cuối `proxy_pass` để suy đoán URI backend trong mọi trường hợp. Regex location, named location, biến trong `proxy_pass` và rewrite làm thay đổi những quy tắc đơn giản.

### 7.3. So sánh với `last` khi có hai upstream

~~~nginx
upstream old_api {
    server 127.0.0.1:4000;
}

upstream new_api {
    server 127.0.0.1:5000;
}

server {
    listen 8080;
    server_name api.example.test;

    location /legacy/ {
        rewrite ^/legacy/(.*)$ /v2/$1 last;
        proxy_pass http://old_api;
    }

    location /v2/ {
        proxy_pass http://new_api;
    }
}
~~~

Request `/legacy/users` khớp rewrite, Nginx chọn lại location cho `/v2/users`. Trong cấu hình minh họa, handler ở `location /v2/` sẽ gửi request tới `new_api`. Dòng `proxy_pass http://old_api;` trong `location /legacy/` **không phải** handler cuối cùng của request đã rewrite `last` thành công.

Nếu muốn giữ backend cũ mà chỉ đổi URI, thay cờ thành `break`; tuy nhiên phải kiểm tra những tình huống regex không khớp và các chính sách được áp dụng tại location ban đầu.

## 8. URI gốc, URI hiện tại và query string

Chỉ đọc `$request_uri` có thể khiến bạn tưởng rewrite “không chạy”, vì biến này biểu diễn request URI **gốc** từ client.

| Biến | Ý nghĩa | Ví dụ khi client gửi `/old/items?lang=vi` |
| --- | --- | --- |
| `$request_uri` | Request URI gốc, thường gồm query string. | `/old/items?lang=vi` |
| `$uri` | URI **hiện tại đã chuẩn hóa**, không gồm query string; có thể thay đổi do rewrite/internal redirect. | `/old/items` trước rewrite, `/new/items` sau rewrite. |
| `$args` | Chuỗi query string hiện tại. | `lang=vi` |
| `$request_method` | Phương thức HTTP hiện tại. | `GET` |
| `$upstream_addr` | Backend được liên hệ, nếu có. | `127.0.0.1:4000` |

Ví dụ:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    default_type text/plain;
    return 200 "original=$request_uri current=$uri args=$args\n";
}
~~~

Với `GET /old/items?lang=vi`, response minh họa:

~~~text
original=/old/items?lang=vi current=/new/items args=lang=vi
~~~

**Internal rewrite không tự làm đổi URL hiển thị của trình duyệt**. Nếu muốn client chuyển sang URL mới, dùng external redirect có chủ đích.

### 8.1. Giữ query string cũ

Khi replacement **không** ghi đè các tham số query, Nginx thường giữ lại chuỗi query hiện có:

~~~nginx
rewrite ^/old/(.*)$ /new/$1 last;
~~~

`/old/list?page=2` có thể tiếp tục thành `/new/list?page=2` bên trong Nginx, còn `$request_uri` vẫn là giá trị gốc.

### 8.2. Thêm query parameter mới

Nếu replacement có query mới, Nginx **nối các tham số cũ phía sau** theo quy tắc rewrite:

~~~nginx
rewrite ^/search/(.*)$ /find?term=$1 last;
~~~

Ví dụ request `/search/nginx?lang=vi` được rewrite sang URI đích với query:

~~~text
/find?term=nginx&lang=vi
~~~

Trong thực tế, cần kiểm tra encoding, trường hợp có ký tự đặc biệt và khả năng trùng tên parameter nếu lấy nhóm bắt từ đường dẫn rồi chèn thẳng vào query. Không dùng regex/rewrite như bộ giải mã URL hoặc bộ kiểm tra dữ liệu đầu vào có tính bảo mật.

### 8.3. Bỏ query string cũ khi cần

Thêm dấu `?` ở **cuối replacement** để Nginx không tự nối query cũ:

~~~nginx
rewrite ^/search/(.*)$ /find?term=$1? last;
~~~

Request `/search/nginx?lang=vi` lúc này có thể được xử lý với query mới chỉ còn `term=nginx`. Dấu `?` cuối cùng là cú pháp điều khiển hành vi nối query, không phải một ký tự bắt buộc xuất hiện trong URL phía client.

Nếu cần **xóa toàn bộ query**, một replacement kết thúc bằng `?` cũng thường được dùng:

~~~nginx
rewrite ^/clean/(.*)$ /items/$1? last;
~~~

Hãy thử nghiệm chính xác những URL có và không có query để tránh xóa thông tin cần thiết của API.

### 8.4. Chú ý ký tự chuẩn hóa và regex

Regex trong `rewrite` so khớp trên URI mà Nginx dùng để xử lý, thường là dạng đã chuẩn hóa. Việc decode percent-encoding, hợp nhất dấu slash và xử lý đường dẫn có thể ảnh hưởng chuỗi so khớp. `$request_uri` biểu diễn request gốc và có thể khác `$uri` ngay cả khi chưa áp dụng một rewrite tùy chỉnh.

Không viết quy tắc kiểm soát truy cập dựa hoàn toàn vào giả định rằng regex đang nhìn thấy chính xác chuỗi byte trên thanh địa chỉ. Khi routing có yếu tố bảo mật, cần xác minh URI chuẩn hóa, canonicalization và thứ tự các location liên quan.

## 9. Tác động của `last`/`break` đến các chính sách khác trong location

Một location không chỉ có `proxy_pass`. Nó còn có thể chứa policy về cache, header, authentication, giới hạn request, quyền truy cập và logging.

Giả sử:

~~~nginx
location /public-old/ {
    rewrite ^/public-old/(.*)$ /private/$1 last;
}

location /private/ {
    auth_basic "Restricted";
    auth_basic_user_file /etc/nginx/private.htpasswd;
    proxy_pass http://127.0.0.1:5000;
}
~~~

Với `last`, Nginx tìm lại location `/private/` và các quy tắc tại location đó có thể được áp dụng. Tuy nhiên việc thiết kế truy cập an toàn phải xem toàn bộ cấu hình và cơ chế kế thừa, không mặc định chỉ đổi URI là đủ để bảo vệ endpoint.

Nếu dùng `break` thay vì `last`, request có thể tiếp tục ở location `/public-old/`, nơi **không tự động thừa hưởng** mọi directive khai báo tại `/private/`. Đây có thể là lỗi bảo mật nếu bạn nghĩ rewrite đã đưa request sang location bảo vệ.

### Những tác động cần kiểm tra

| Tính năng | Với `last` | Với `break` |
| --- | --- | --- |
| `proxy_pass` | Handler của location **mới** có thể được dùng. | Handler trong location **hiện tại** vẫn được dùng ở bước rewrite. |
| `root` / `alias` / `try_files` | Cần xét cấu hình location được chọn lại. | Tiếp tục theo context hiện tại, nhưng module khác vẫn có thể tạo redirect sau đó. |
| Access control / authentication | Chính sách location mới có thể thay đổi. | Không tự nhảy sang chính sách của location khác. |
| Rate limiting | Xem chính sách áp dụng ở location được chọn cuối cùng và pha xử lý. | Xem chính sách tại context hiện tại; tránh giả định quota của location khác. |
| Cache | Cache policy của handler/location cuối cùng quyết định việc cache. | Cache policy của handler hiện tại có thể tiếp tục được sử dụng. |
| Logging | Log có thể được quyết định bởi context xử lý cuối. | Log theo context hiện tại, trừ thay đổi xử lý về sau. |

Không nên dùng `rewrite` làm ranh giới bảo mật duy nhất. Đặc biệt khi routing giữa nhiều ứng dụng hoặc backend, hãy kiểm tra cả `auth_request`, `allow`/`deny`, header được chuyển tiếp, trusted proxies và cache policy tại handler cuối cùng.

### URI rewrite và TLS/virtual host

`last` và `break` hoạt động **sau** khi Nginx đã tiếp nhận kết nối và xác định ngữ cảnh HTTP của request. Chúng không phải công cụ chọn chứng chỉ TLS trong quá trình SNI handshake; cũng không tự đổi DNS, `listen` hoặc chuyển sang một virtual server của hostname khác.

Nếu cần đổi hostname công khai, nên thiết kế external redirect với `Location` hợp lệ thay vì chỉ sửa URI nội bộ và mong trình duyệt truy cập tên miền mới.

## 10. Nguy cơ vòng lặp khi dùng `last`

Do `last` yêu cầu tìm lại location, một rewrite đưa request về URI vẫn khớp quy tắc cũ có thể tạo vòng lặp.

Ví dụ **cố tình sai**:

~~~nginx
location /loop/ {
    rewrite ^/loop/(.*)$ /loop/$1 last;
}
~~~

Với `/loop/item`, URI sau rewrite vẫn là `/loop/item`. Nginx lại tìm `location /loop/`, lại áp dụng rewrite và lặp. Nginx giới hạn số lần rewrite/internal redirect; khi vượt ngưỡng, request có thể kết thúc với HTTP **500** và error log ghi dạng thông báo `rewrite or internal redirection cycle`.

Một ví dụ nguy hiểm khác:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    rewrite ^/new/(.*)$ /old/$1 last;
}
~~~

Request có thể quay giữa `/old/` và `/new/` nếu cả hai regex cùng áp dụng liên tục. Không nên thay `last` thành `break` một cách cơ học để che vòng lặp nếu ý đồ ban đầu thực sự cần chuyển tới handler khác. Hãy thiết kế **điểm dừng** rõ ràng và kiểm tra từng URI.

### Các phương pháp tránh vòng lặp

1. Bảo đảm URI sau rewrite không tiếp tục khớp một rewrite tương tự mà không có điều kiện dừng.
2. Nếu đích là handler tại location hiện tại, cân nhắc `break`.
3. Nếu cần tìm location mới, phân biệt rõ prefix nguồn và đích hoặc dùng exact/named location thích hợp.
4. Ghi log `$request_uri`, `$uri`, `$status` và xem error log khi có 500.
5. Hạn chế số rule rewrite chồng lấn và tránh chuỗi chuyển đổi hai chiều ngoài ý muốn.

## 11. Bài thực hành: quan sát `last` và `break` trên một Nginx

Bài lab sau **không cần ứng dụng bên ngoài**. Nginx sẽ có một server block ở cổng **18080** nhận request công khai từ loopback và một server block ở cổng **18081** đóng vai backend giả lập. Cách này giúp thấy rõ đường xử lý và URI mà upstream nhận được.

**Điều kiện:** Nginx đã cài; các cổng 18080/18081 chưa bị chiếm; cấu hình này được đặt đúng ngữ cảnh `http`; tệp access log có thư mục và quyền phù hợp. Chỉ dùng trên máy thử nghiệm hoặc cấu hình tách biệt đã kiểm tra xung đột với môi trường hiện có.

### 11.1. Cấu hình lab

~~~nginx
# Các khối dưới đây đặt bên trong http { ... }.
log_format rewrite_trace
    'host=$host method=$request_method '
    'original="$request_uri" current="$uri" args="$args" '
    'status=$status upstream="$upstream_addr"';

# Nginx đóng vai reverse proxy chính.
server {
    listen 127.0.0.1:18080;
    server_name rewrite.example.test;

    access_log /var/log/nginx/rewrite-lab-access.log rewrite_trace;

    # LAST: URI mới được tra lại trong hệ thống location.
    location ^~ /old/ {
        rewrite ^/old/(.*)$ /target/$1 last;
    }

    # BREAK: đổi URI nhưng vẫn proxy ở location /stay/.
    location ^~ /stay/ {
        rewrite ^/stay/(.*)$ /target/$1 break;

        proxy_set_header Host $host;
        proxy_set_header X-Original-URI $request_uri;
        proxy_pass http://127.0.0.1:18081;

        add_header X-Lab-Route "break-proxy" always;
    }

    # Handler được tìm lại sau LAST, không tự chạy vì BREAK.
    location /target/ {
        default_type text/plain;
        add_header X-Lab-Route "target-location" always;
        return 200 "target uri=$uri args=$args original=$request_uri\n";
    }
}

# Nginx đóng vai backend echo đơn giản.
server {
    listen 127.0.0.1:18081;
    server_name backend.example.test;

    location / {
        default_type text/plain;
        return 200 "backend uri=$uri args=$args original-header=$http_x_original_uri\n";
    }
}
~~~

**Giải thích hai cổng:** listener 18080 là reverse proxy nhận request từ client; listener 18081 là backend giả lập cũng do Nginx phục vụ. Khi backend giả lập nhận request, `$uri` của nó phản ánh URI phía proxy gửi tới. Header `X-Original-URI` chỉ có trong nhánh `break` vì được đặt trong location tương ứng.

Các điểm có chủ đích:

- `location ^~ /old/` và `location ^~ /stay/` chỉ bắt những prefix tương ứng. `^~` khiến Nginx không xét regex location sau khi prefix dài nhất này được chọn.
- `last` chuyển `/old/item` thành `/target/item`, sau đó location `/target/` tạo response ngay tại listener 18080.
- `break` chuyển `/stay/item` thành `/target/item` nhưng giữ location `/stay/`, rồi proxy tới listener 18081.
- `proxy_pass` trong nhánh `break` không có phần URI. Đây là cách giảm nhầm lẫn về việc gửi URI đã rewrite.
- Header `X-Lab-Route` giúp biết response đến từ handler nào; đây là **marker cho lab**, không phải header cần thiết trong ứng dụng thực.

### 11.2. Kiểm tra cấu hình và áp dụng

Trong môi trường Nginx có systemd:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

**Chỉ reload nếu `nginx -t` thành công** và đây là đúng instance Nginx bạn đang cấu hình. Nếu Nginx chưa chạy, cần khởi động theo quy trình môi trường. Trong container không có systemd, dùng cơ chế quản lý tiến trình/container tương ứng.

Quan sát listener:

~~~bash
sudo ss -ltnp
~~~

Tìm địa chỉ `127.0.0.1:18080` và `127.0.0.1:18081`. Nếu không có, xem error log và kiểm tra xung đột với listener khác.

### 11.3. Thử `last`

~~~bash
curl -i --resolve rewrite.example.test:18080:127.0.0.1 \
  'http://rewrite.example.test:18080/old/item?lang=vi'
~~~

Response minh họa:

~~~http
HTTP/1.1 200 OK
X-Lab-Route: target-location
Content-Type: text/plain

target uri=/target/item args=lang=vi original=/old/item?lang=vi
~~~

Vì `last` tìm lại location theo `/target/item`, handler `location /target/` tạo response. Trong luồng này **không có proxy tới 18081**, và log phía reverse proxy thường có `upstream="-"`.

### 11.4. Thử `break`

~~~bash
curl -i --resolve rewrite.example.test:18080:127.0.0.1 \
  'http://rewrite.example.test:18080/stay/item?lang=vi'
~~~

Response minh họa:

~~~http
HTTP/1.1 200 OK
X-Lab-Route: break-proxy
Content-Type: text/plain

backend uri=/target/item args=lang=vi original-header=/stay/item?lang=vi
~~~

Mặc dù URI ở backend là `/target/item`, request vẫn đi qua handler proxy thuộc `location /stay/` ở Nginx đầu vào. Header `X-Lab-Route: break-proxy` cho thấy response được xử lý bởi nhánh ấy. Đây là bằng chứng thực tế rằng **URI mới không bắt buộc đồng nghĩa location mới**.

### 11.5. Thử request không khớp rewrite

Ví dụ:

~~~bash
curl -i --resolve rewrite.example.test:18080:127.0.0.1 \
  'http://rewrite.example.test:18080/unknown'
~~~

Trong lab không khai báo một handler rõ ràng cho `/unknown`, Nginx có thể trả 404 theo cấu hình mặc định/đường dẫn tệp. Mục tiêu là nhận ra rằng `rewrite` ở `/old/` hay `/stay/` **không chạy cho request không đi vào các location ấy**.

### 11.6. Đọc log và xác định đường đi

~~~bash
sudo tail -n 50 /var/log/nginx/rewrite-lab-access.log
~~~

Dòng log minh họa:

~~~text
host=rewrite.example.test method=GET original="/old/item?lang=vi" current="/target/item" args="lang=vi" status=200 upstream="-"
host=rewrite.example.test method=GET original="/stay/item?lang=vi" current="/target/item" args="lang=vi" status=200 upstream="127.0.0.1:18081"
~~~

Hai request có **`current="/target/item"` giống nhau** nhưng khác nơi xử lý: dòng `last` không kết nối upstream, dòng `break` có kết nối tới cổng 18081.

Dấu thời gian, địa chỉ, số lần gọi và header khác sẽ phụ thuộc môi trường thử nghiệm. Nếu log khác dự kiến, trước tiên xác nhận request đã vào đúng virtual host và cổng, sau đó kiểm tra `nginx -T`, access log và error log của instance thực.

### 11.7. Thử thay cờ trong môi trường lab

Giữ nguyên hai location đích, thay **chỉ cờ** ở nhánh `/stay/`:

~~~nginx
# Ban đầu
rewrite ^/stay/(.*)$ /target/$1 break;

# Thử thay thế, chỉ chọn một:
rewrite ^/stay/(.*)$ /target/$1 last;
~~~

Với `last`, request `/stay/item` sẽ tìm lại `location /target/`, nên bạn kỳ vọng marker `X-Lab-Route: target-location` thay vì `break-proxy`. Sau mỗi chỉnh sửa hãy chạy `nginx -t`, reload hợp lệ, rồi thử cùng URI để so sánh. Không cần thay đổi DNS hoặc backend để quan sát sự khác biệt.

## 12. Phân biệt `rewrite last` với `try_files` và named location

Trong ứng dụng thực, nhiều yêu cầu không cần `rewrite`.

| Nhu cầu | Cách tiếp cận thường rõ nghĩa |
| --- | --- |
| Đổi một URI cũ thành URI mới rồi xử lý theo location của URI mới | `rewrite ... last` |
| Chuẩn hóa URI để proxy với handler tại location hiện tại | `rewrite ... break` |
| Tìm file trước; nếu không có thì chuyển sang handler được đặt tên | `try_files $uri @app;` |
| Trả HTTP redirect cho client đổi URL công khai | `return 301 ...` hoặc `return 308 ...` |
| Chặn/đổi cách xử lý khi backend trả lỗi cụ thể | `error_page ...` và cấu hình intercept phù hợp |
| Chỉ loại bỏ prefix đơn giản trước khi proxy | `proxy_pass` có phần URI trong prefix location khi phù hợp |

Ví dụ dùng named location để fallback:

~~~nginx
location / {
    try_files $uri $uri/ @app;
}

location @app {
    proxy_pass http://127.0.0.1:3000;
}
~~~

`@app` không phải URI; đây là đích internal redirect theo tên và không phải đối tượng mà `rewrite ... last` dùng để tìm lại bằng location matching thông thường. `proxy_pass` trong named location **không được có phần URI** như `http://backend/`.

Những cơ chế này đều liên quan đến luồng điều khiển trong Nginx nhưng giải quyết các điều kiện khác nhau: regex rewrite, file tồn tại, lỗi upstream hoặc nhu cầu redirect phía client. Dùng đúng cơ chế giúp giảm vòng lặp và dễ debug.

## 13. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Khả năng thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Dùng `last` nhưng request đi sang backend khác dự kiến | URI mới khớp location có handler khác. | Ghi `$uri`, xem tất cả location bằng `nginx -T`, kiểm tra exact/prefix/regex. |
| Dùng `break` nhưng tưởng đã vào location đích | `break` giữ context hiện tại ở bước rewrite. | Đặt marker header trong handler hiện tại và handler đích khi thử lab. |
| Backend nhận URI không đúng | Nhầm `proxy_pass` có/không có phần URI; rewrite dùng `break`; query bị nối/loại bỏ. | Log URI phía backend, kiểm tra dấu slash và replacement. |
| `nginx -t` thành công nhưng client vẫn thấy URL cũ | `last` và `break` là internal rewrite. | Nếu mục tiêu là đổi URL trình duyệt, thiết kế external redirect. |
| HTTP 500 và log `rewrite or internal redirection cycle` | Vòng rewrite `last` lặp vào chính location hoặc vòng giữa nhiều location. | Kiểm tra URI đích, điều kiện dừng, quy tắc `rewrite`/`try_files`. |
| Route cũ trả 404 sau rewrite `last` | URI mới không được location đích phục vụ như dự kiến. | Xác minh location, `root`/`alias`, `try_files` và ứng dụng. |
| Rewrite chạy trên site không mong muốn | Request vào default virtual server hoặc block khác. | Kiểm tra `listen`, `Host`/SNI, `server_name` và log. |
| Dữ liệu riêng tư được phục vụ qua route không có xác thực | `break` giữ location không có policy của location bảo vệ, hoặc cấu hình policy sai. | Rà soát auth, ACL và handler thực tế; không coi rewrite là kiểm soát truy cập. |
| Cache trả nội dung khác sau rewrite | Cache key/handler cuối có thể phụ thuộc URI hiện tại, query hoặc policy khác. | Xem `proxy_cache_key`, cache status, request log và dữ liệu cá nhân hóa. |
| Rate limit áp khác dự kiến | Cờ thay đổi location xử lý, policy ở location khác hoặc vùng giới hạn chọn khóa sai. | Xem `limit_req_zone`, `limit_req` và location cuối cùng. |
| WebSocket/gRPC lỗi dù GET bình thường | Handler cuối không có cấu hình Upgrade, HTTP/2 hoặc `grpc_pass` phù hợp. | Xác định handler theo rewrite rồi thử bằng client của giao thức thực. |
| Đổi cấu hình nhưng vẫn thấy hành vi cũ | Chưa reload, sửa sai instance, tệp không được include hoặc có cache/CDN. | `nginx -t`, `nginx -T`, service log, thử trực tiếp với `curl --resolve`. |

### Logging có chủ đích

Trong ngữ cảnh `http` có thể định nghĩa:

~~~nginx
log_format rewrite_debug
    'server=$server_name host=$host method=$request_method '
    'original="$request_uri" current="$uri" args="$args" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" cache="$upstream_cache_status"';
~~~

Sau đó áp dụng trong server block:

~~~nginx
access_log /var/log/nginx/rewrite-debug.log rewrite_debug;
~~~

Dữ liệu `$request_uri` chứa query string có thể mang token hoặc dữ liệu nhạy cảm, nên không ghi và chia sẻ log tùy tiện trên môi trường thực. Có thể tắt hoặc rút gọn các trường nhạy cảm theo chính sách vận hành.

Log không tự cho biết tên location nào được chạy, nhưng kết hợp `$uri`, `$upstream_addr`, status và marker trong lab thường đủ để suy luận. Với request đi qua nhiều lần xử lý upstream, `$upstream_addr` và `$upstream_status` có thể có nhiều giá trị; cần xem đồng thời error log và log backend.

## 14. Câu hỏi thực hành và tự kiểm tra

**Câu 1.** Trong `location /old/` có `rewrite ^/old/(.*)$ /new/$1 last;`. Có `location /new/` khác. Request `/old/a` có thể được xử lý bởi location nào và tại sao?

**Câu 2.** Nếu chỉ thay `last` bằng `break` ở câu 1, request có tự đi sang `location /new/` không?

**Câu 3.** Sau `rewrite ... break`, các directive content handler như `proxy_pass` trong location hiện tại còn có thể được thực hiện không?

**Câu 4.** Vì sao hai request có `$uri=/target/a` giống nhau vẫn có thể đi tới các backend khác nhau?

**Câu 5.** Khi dùng `rewrite ^/api/(.*)$ /internal/$1 break;` và `proxy_pass http://backend/;` trong cùng prefix location, có thể mặc định backend nhận `/$1` không?

**Câu 6.** `$request_uri` và `$uri` khác nhau thế nào sau một internal rewrite?

**Câu 7.** Với `rewrite ^/search/(.*)$ /find?term=$1 last;`, request `/search/nginx?lang=vi` có thể tạo query gì? Cách nào chặn query cũ bị nối thêm?

**Câu 8.** Rewrite `^/loop/(.*)$ /loop/$1 last;` ở `location /loop/` có rủi ro gì?

**Câu 9.** Vì sao `break` tại một location công khai có thể nguy hiểm nếu người viết nghĩ request sẽ tự đi sang một location có xác thực sau khi URI đổi?

**Câu 10.** Nếu yêu cầu là chuyển người dùng từ `/old` sang `/new` và cập nhật URL trên trình duyệt, nên dùng `last` hay redirect HTTP?

**Câu 11.** Khi `last` đưa URI vào `location /new/`, một `location = /new/item` có thể được chọn thay cho prefix `/new/` không?

**Câu 12.** Trong bài lab với listener 18080 và 18081, dấu hiệu nào cho thấy request `/old/item` đã được xử lý tại `location /target/`, còn `/stay/item` đi qua proxy?

### Đáp án tham khảo

1. Nginx thay URI thành `/new/a` rồi tìm location lại. Nếu không có location ưu tiên hơn, request đi vào `location /new/`.
2. Không. `break` giữ xử lý trong location ban đầu ở bước này.
3. Có. `break` kết thúc tập directive rewrite hiện tại, không phải kết thúc toàn bộ request.
4. Vì location cuối cùng có thể khác nhau: `last` tìm handler mới, `break` giữ handler cũ.
5. Không. Khi rewrite `break` thay URI và giữ location, phần URI của `proxy_pass` bị bỏ qua trong trường hợp đó; cần kiểm tra URI đã rewrite.
6. `$request_uri` thường giữ URI client gửi ban đầu (kèm query); `$uri` là URI hiện tại đã chuẩn hóa và có thể đổi.
7. Thường là `term=nginx&lang=vi`. Dùng replacement `/find?term=$1?` để không nối query cũ.
8. Vòng nội bộ vì URI mới vẫn khớp cùng rewrite; Nginx có thể trả 500 và ghi lỗi cycle.
9. Vì policy tại location có xác thực không tự được áp dụng nếu `break` không chọn location đó. Cần kiểm tra handler và quyền truy cập thực tế.
10. Dùng external HTTP redirect, chẳng hạn `return 301 /new;` hoặc mã phù hợp hợp đồng API. `last` chỉ chuyển nội bộ.
11. Có. Việc chọn lại location tuân theo quy tắc ưu tiên của Nginx.
12. `/old/item` có header `X-Lab-Route: target-location` và không có upstream; `/stay/item` có `X-Lab-Route: break-proxy`, backend nhận URI `/target/item` và log có `upstream_addr` là 18081.

Khi đọc một rewrite rule, hãy phân tích theo trình tự: **regex có khớp không → URI/query mới là gì → cờ có kích hoạt tìm location mới không → handler nào cuối cùng phục vụ request → backend nhìn thấy URI nào**. Thực hiện đúng chuỗi suy luận này sẽ làm rõ hầu hết sự cố liên quan đến `last`, `break`, `proxy_pass` và cơ chế xử lý URI của Nginx.
