# Cách server_name khớp tên chính xác, wildcard và biểu thức chính quy

Một máy Nginx có thể phục vụ nhiều website và API trên cùng địa chỉ IP và cổng. Chẳng hạn, cả `shop.example.test`, `api.example.test` và `docs.example.test` đều trỏ đến cổng 443 của cùng một reverse proxy, nhưng mỗi tên miền cần quy tắc TLS, `location`, nội dung tĩnh, upstream và log riêng. Nginx giải quyết phần chọn **virtual host** bằng các khối `server`; directive `server_name` cho biết những **tên host** nào được khối ấy nhận.

Bài học thuộc chương **Virtual host** của module `NETWORK_PROXY_NGINX`, nơi thực hành cấu hình Nginx làm web server và reverse proxy với `server`, `location`, `upstream`, cân bằng tải và TLS/HTTPS; những kiến thức này còn hỗ trợ triển khai cache, WebSocket, gRPC, kiểm soát truy cập, rate limiting, logging và xử lý lỗi. Trọng tâm ở đây là **thứ tự chọn server khi tên miền khớp chính xác, wildcard hoặc regex**, cùng cách kiểm thử để tránh đưa request đến nhầm backend.

Sau khi học, bạn có thể:

- Giải thích vì sao Nginx chọn **nhóm `server` theo địa chỉ IP/cổng lắng nghe trước**, rồi mới so khớp tên.
- Dự đoán virtual host được chọn khi nhiều `server_name` có thể khớp cùng một hostname.
- Viết đúng tên chính xác, wildcard đầu/cuối, dạng `.example.test` và regex bắt đầu bằng `~`.
- Phân biệt `server_name`, `default_server`, `Host`/`:authority`, TLS SNI và `location`.
- Dùng `nginx -t`, `nginx -T`, `curl -H Host`, `curl --resolve` cùng access log để xác minh cấu hình.

## 1. Chọn virtual host là một bước trước khi chọn location

Trong một `http` có thể chứa nhiều khối `server`:

```nginx
http {
    server {
        listen 80;
        server_name shop.example.test;
        # Phục vụ website bán hàng
    }

    server {
        listen 80;
        server_name api.example.test;
        # Chuyển request đến backend API
    }
}
```

Khi request đi tới Nginx, có hai quyết định khác nhau:

1. **Chọn virtual host:** Nginx xét socket/địa chỉ lắng nghe tương ứng với request, sau đó chọn khối `server` phù hợp với hostname.
2. **Chọn cách xử lý URI:** sau khi đã xác định ngữ cảnh `server`, Nginx xét các `location` và directive liên quan, rồi trả file, phản hồi trực tiếp hoặc dùng `proxy_pass`/`grpc_pass` để chuyển đến backend.

```mermaid
flowchart TD
    A["Client gửi request"] --> B["Chọn địa chỉ IP:port / listen tương ứng"]
    B --> C{"Có server_name khớp?"}
    C -->|Có| D["Chọn server theo thứ tự ưu tiên tên"]
    C -->|Không| E["Dùng default server của listen đó"]
    D --> F["Chọn location theo URI"]
    E --> F
    F --> G{"Cách xử lý"}
    G --> H["Trả file tĩnh"]
    G --> I["Reverse proxy đến upstream"]
    G --> J["return / rewrite / chặn truy cập"]
```

Một request đến `shop.example.test/api/orders` có thể được chọn theo `server_name shop.example.test;`, sau đó mới so khớp `location /api/`. Vì vậy **`server_name` không dùng để khớp đường dẫn URI**, còn `location` không quyết định hostname nào được server nhận.

### 1.1. Địa chỉ và cổng là bộ lọc đầu tiên

Hai khối sau có cùng `server_name` nhưng lắng nghe cổng khác nhau:

```nginx
server {
    listen 8080;
    server_name shop.example.test;
    return 200 "shop trên cổng 8080\n";
}

server {
    listen 8081;
    server_name shop.example.test;
    return 200 "shop trên cổng 8081\n";
}
```

Request đến cổng 8080 không được Nginx lấy khối lắng nghe **chỉ** trên cổng 8081 để phục vụ, dù hostname giống hệt nhau.

Nếu cấu hình có cả `listen 127.0.0.1:8080;`, `listen 192.0.2.10:8080;` hoặc các socket IPv4/IPv6, Nginx còn phải xét địa chỉ nhận kết nối. Trong các ví dụ tiếp theo, để thấy rõ thứ tự khớp tên, mọi virtual host đều dùng **cùng một `listen 8080;`**, và ta giả định Nginx nhận request trên socket ấy.

## 2. Thứ tự ưu tiên chính thức của server_name

Khi nhiều virtual host cùng thuộc nhóm địa chỉ/cổng lắng nghe và hostname khớp nhiều mẫu, Nginx ưu tiên theo thứ tự:

1. **Tên chính xác (exact name)**: khớp hostname đầy đủ.
2. **Wildcard bắt đầu bằng dấu `*`:** chọn mẫu **dài nhất** trong số các mẫu phù hợp, ví dụ `*.example.test`.
3. **Wildcard kết thúc bằng dấu `*`:** chọn mẫu **dài nhất**, ví dụ `api.*`.
4. **Biểu thức chính quy (regex):** dùng **regex đầu tiên khớp** theo thứ tự xuất hiện của các cấu hình liên quan.
5. **Không khớp:** dùng **default server** của địa chỉ/cổng tương ứng.

```mermaid
flowchart TD
    S["Hostname đã xác định trong nhóm listen"] --> E{"Khớp tên chính xác?"}
    E -->|Có| E1["Chọn exact server"]
    E -->|Không| W1{"Khớp wildcard bắt đầu bằng *?"}
    W1 -->|Có| W1A["Chọn mẫu wildcard dài nhất"]
    W1 -->|Không| W2{"Khớp wildcard kết thúc bằng *?"}
    W2 -->|Có| W2A["Chọn mẫu wildcard dài nhất"]
    W2 -->|Không| R{"Regex nào khớp?"}
    R -->|Có| RA["Chọn regex khớp đầu tiên"]
    R -->|Không| D["Chọn default server"]
```

**Hệ quả quan trọng:** không có chuyện regex “linh hoạt hơn” nên ưu tiên trước wildcard. Một regex có thể khớp rất chính xác về mặt ký tự, nhưng nếu hostname đồng thời khớp wildcard thì **wildcard vẫn thắng**.

Bảng ví dụ:

| Host client yêu cầu | Các mẫu có thể khớp | Server thắng |
| --- | --- | --- |
| `shop.example.test` | `shop.example.test`, `*.example.test`, regex `~^shop\.example\.test$` | Exact `shop.example.test` |
| `news.example.test` | `*.example.test`, regex `~^news\.example\.test$` | Wildcard bắt đầu bằng `*` |
| `api.example.test` | `*.example.test`, `api.*`, regex khác nếu có | `*.example.test` (wildcard đầu ưu tiên trước wildcard cuối) |
| `api.other.test` | `api.*` | Wildcard kết thúc bằng `*` |
| `admin-27.lab.test` | Regex số và regex tổng quát cho `admin-*` | Regex **đầu tiên** khớp |
| `unknown.other.test` | Không có mẫu nào | Default server của listen |

Cần thêm một chi tiết: “dài nhất” ở hai nhóm wildcard có nghĩa ưu tiên **mẫu tên khớp cụ thể hơn**, không phải chọn theo thứ tự các khối `server` được viết trong file. Với regex, thứ tự cấu hình **mới là yếu tố quyết định khi có nhiều mẫu cùng khớp**.

## 3. Tên chính xác: dễ dự đoán và được ưu tiên cao nhất

Ví dụ:

```nginx
server {
    listen 8080;
    server_name api.example.test;
    return 200 "exact: api.example.test\n";
}
```

`api.example.test` là tên chính xác. Nó không tự bao gồm:

- `www.api.example.test`;
- `staging.api.example.test`;
- `api.other.test`;
- `example.test`.

Muốn một virtual host xử lý nhiều tên chính xác, đặt chúng trên cùng directive hoặc nhiều directive `server_name` trong đúng khối cấu hình theo cú pháp được hỗ trợ:

```nginx
server {
    listen 8080;
    server_name example.test www.example.test shop.example.test;
    return 200 "site dùng chung\n";
}
```

Đây là một `server` với ba tên hợp lệ, **không phải ba virtual host độc lập**. Các tên không nằm trong `server_name` và không khớp wildcard/regex sẽ được xử lý bởi server khác phù hợp hoặc server mặc định.

Tên hostname thông thường được so khớp không phân biệt chữ hoa/chữ thường. Khi thực hành, vẫn nên viết tên miền chữ thường cho dễ quản lý. Với hostname quốc tế hóa (IDN), cấu hình và công cụ có thể cần dùng dạng ASCII/Punycode thích hợp; nên kiểm tra cách client gửi tên thực tế.

### 3.1. Exact thắng wildcard dù wildcard khai báo trước

```nginx
server {
    listen 8080;
    server_name *.example.test;
    return 200 "wildcard\n";
}

server {
    listen 8080;
    server_name api.example.test;
    return 200 "exact\n";
}
```

Khi gửi `Host: api.example.test`, Nginx chọn **exact server**, dù nó xuất hiện **sau** wildcard. Đảo thứ tự hai khối này không thay đổi kết quả đối với exact và wildcard.

### 3.2. Điều cần tránh: trùng exact name trên cùng listen

Nếu hai khối `server` cùng cố khai báo `server_name api.example.test;` trên cùng địa chỉ/cổng, Nginx có thể báo cảnh báo kiểu `conflicting server name ... ignored`. Đừng dựa vào thứ tự file để cố “chia ngẫu nhiên” request giữa hai khối; cân bằng tải phải được cấu hình ở tầng `upstream` hoặc cơ chế thích hợp.

Khi muốn nhiều ứng dụng trên cùng domain, thường dùng **một virtual host** và các `location` khác nhau:

```nginx
server {
    listen 8080;
    server_name api.example.test;

    location /users/ {
        proxy_pass http://127.0.0.1:9001;
    }

    location /orders/ {
        proxy_pass http://127.0.0.1:9002;
    }
}
```

## 4. Wildcard bắt đầu bằng dấu *: nhận các tên miền con

Mẫu phổ biến nhất:

```nginx
server {
    listen 8080;
    server_name *.example.test;
    return 200 "wildcard-subdomains\n";
}
```

Mẫu này có thể khớp:

- `www.example.test`;
- `api.example.test`;
- `blue.apps.example.test` (Nginx wildcard có thể khớp nhiều nhãn bên trái).

Nhưng **không khớp `example.test`** khi dùng dạng `*.example.test`. Muốn nhận cả domain gốc, thêm tên chính xác:

```nginx
server_name example.test *.example.test;
```

Hoặc dùng cú pháp đặc biệt bắt đầu bằng dấu chấm:

```nginx
server_name .example.test;
```

Trong `server_name`, `.example.test` là dạng tên wildcard đặc biệt, tương đương nhận **`example.test` và `*.example.test`**. Nó không phải chuỗi hostname có dấu chấm ở đầu mà client phải gửi.

### 4.1. Wildcard có phần cố định dài hơn được ưu tiên

```nginx
server {
    listen 8080;
    server_name *.example.test;
    return 200 "wildcard rong\n";
}

server {
    listen 8080;
    server_name *.svc.example.test;
    return 200 "wildcard rieng cho svc\n";
}
```

Với `db.svc.example.test`, cả hai wildcard đều khớp; Nginx chọn `*.svc.example.test` vì phần cố định dài hơn. Với `www.example.test`, chỉ `*.example.test` phù hợp.

### 4.2. Wildcard phải đúng vị trí và ranh giới nhãn

Các dạng đúng cho `server_name` wildcard:

```nginx
server_name *.example.test;
server_name .example.test;
server_name api.*;
```

Những dạng sau **không phải wildcard hợp lệ theo quy tắc `server_name`**:

```nginx
# Các ví dụ KHÔNG dùng làm cấu hình thật:
# server_name www.*.example.test;
# server_name *example.test;
# server_name api*;
# server_name *;
```

Nginx yêu cầu dấu `*` của wildcard tên server nằm ở đầu hoặc cuối, phù hợp ranh giới dấu chấm. Nếu cần khớp mẫu phức tạp như `api-<số>.example.test` hoặc đoạn ký tự ở giữa tên, hãy dùng **regex**. Không dùng dấu `*` như glob tùy ý trong mọi vị trí.

## 5. Wildcard kết thúc bằng dấu *: nhận phần đuôi khác nhau

Ví dụ:

```nginx
server {
    listen 8080;
    server_name api.*;
    return 200 "wildcard-suffix\n";
}
```

Mẫu `api.*` có thể nhận `api.example.test`, `api.other.test` và các tên phù hợp bắt đầu bằng `api.`. Không nên diễn giải nó như một công thức xác thực tất cả domain hợp lệ; nó chỉ là mẫu chọn virtual host. Bạn vẫn phải quản lý DNS, certificate, quyền truy cập và quy tắc ứng dụng.

Khi có cả:

```nginx
server_name *.example.test;
```

và ở server khác:

```nginx
server_name api.*;
```

thì `api.example.test` khớp cả hai. **Wildcard đầu `*.example.test` được ưu tiên**, dù `api.*` có vẻ tập trung vào nhãn `api` hơn. Ngược lại, `api.other.test` chỉ khớp `api.*` trong ví dụ này.

Trong cùng nhóm wildcard kết thúc bằng `*`, mẫu dài hơn thắng khi đều khớp:

```nginx
server_name mail.*;
# so với server khác:
server_name mail.internal.*;
```

Với `mail.internal.test`, mẫu `mail.internal.*` cụ thể hơn và được chọn.

## 6. Regex: linh hoạt nhưng ưu tiên sau exact và wildcard

Khi cần tên miền có số, nhóm tenant, nhãn riêng hoặc quy tắc phức tạp, `server_name` hỗ trợ **biểu thức chính quy**. Để Nginx hiểu đây là regex, mẫu phải bắt đầu bằng ký tự `~`:

```nginx
server {
    listen 8080;
    server_name ~^admin-[0-9]+\.lab\.test$;
    return 200 "admin-numbered\n";
}
```

Mẫu trên nhận `admin-1.lab.test` và `admin-27.lab.test`; không nhận `admin-dev.lab.test`.

Ý nghĩa các thành phần:

| Thành phần | Nghĩa |
| --- | --- |
| `~` | Báo cho `server_name` rằng phần tiếp theo là regex |
| `^` | Bắt đầu chuỗi hostname |
| `admin-` | Tiền tố cố định |
| `[0-9]+` | Một hoặc nhiều chữ số |
| `\.` | Một dấu chấm **thật** (dấu chấm regex trần có nghĩa rộng hơn) |
| `lab\.test` | Phần domain cố định |
| `$` | Kết thúc chuỗi hostname |

Nên dùng `^` và `$` để buộc khớp toàn tên dự kiến. Regex thiếu neo có thể vô tình nhận một hostname dài hơn hoặc chứa chuỗi phù hợp ở vị trí không mong muốn.

### 6.1. Regex được xét theo thứ tự, mẫu đầu tiên thắng

```nginx
# Server 1: mẫu hẹp
server {
    listen 8080;
    server_name ~^admin-[0-9]+\.lab\.test$;
    return 200 "regex: numeric-admin\n";
}

# Server 2: mẫu rộng
server {
    listen 8080;
    server_name ~^admin-.*\.lab\.test$;
    return 200 "regex: any-admin\n";
}
```

Ở ví dụ này, không có exact/wildcard nào khớp những hostname `admin-*.lab.test`:

| Host | Regex server 1? | Regex server 2? | Kết quả |
| --- | --- | --- | --- |
| `admin-27.lab.test` | Có | Có | Server 1, do regex xuất hiện trước |
| `admin-dev.lab.test` | Không | Có | Server 2 |
| `admin.lab.test` | Không | Không | Default server nếu không có mẫu khác |

Nếu chuyển server 2 lên trước, `admin-27.lab.test` sẽ đi vào **server 2** do regex rộng chiếm trước. Điều này trái với exact/wildcard: thứ tự file chỉ quyết định **giữa các regex cùng khớp**, sau khi các nhóm ưu tiên cao hơn đều không khớp.

Khi virtual host được chia trong nhiều file `include`, cần kiểm tra **thứ tự cấu hình thực sự Nginx nạp**. Không đoán thứ tự regex chỉ từ cách file hiện ra trong trình quản lý tệp; xem `nginx -T` và quản lý cấu trúc include nhất quán.

### 6.2. Wildcard có thể “che” regex

Giả sử cấu hình:

```nginx
server {
    listen 8080;
    server_name *.example.test;
    return 200 "wildcard\n";
}

server {
    listen 8080;
    server_name ~^admin-[0-9]+\.example\.test$;
    return 200 "regex\n";
}
```

Request `admin-27.example.test` **luôn được wildcard `*.example.test` đón trước regex** trong nhóm listen này. Đổi vị trí hai khối cũng không khiến regex thắng.

Nếu cần dành riêng một hostname, hãy khai báo **tên chính xác**. Nếu cần phân loại nhiều hostname động theo regex, hãy thiết kế phạm vi wildcard không bao phủ chúng, hoặc xử lý phân nhánh trong cùng server với cơ chế thích hợp thay vì mong regex vượt ưu tiên wildcard.

### 6.3. Regex capture và ứng dụng thực tế

Regex có thể sử dụng **named capture** để lấy phần hostname:

```nginx
server {
    listen 8080;
    server_name ~^(?<tenant>[a-z0-9-]+)\.apps\.lab\.test$;

    default_type text/plain;
    return 200 "tenant=$tenant\n";
}
```

Với `blue.apps.lab.test`, biến `$tenant` trong request có giá trị `blue`. Ví dụ này giúp hiểu cơ chế; không có nghĩa Nginx tự xác thực tenant hoặc tự chuyển tới backend đúng quyền.

**Không nên** dùng hostname từ client trực tiếp để dựng đường dẫn tệp chứa dữ liệu riêng tư hoặc địa chỉ upstream tùy ý mà thiếu allowlist, xác thực và kiểm soát truy cập. Nếu dùng named capture cho định tuyến đa tenant, hãy giới hạn mẫu ký tự, xác thực tenancy ở ứng dụng và định nghĩa mapping đáng tin cậy.

Một số biểu thức regex chứa ký tự đặc biệt như `{` và `}` có thể cần đặt trong dấu ngoặc kép để bộ phân tích cấu hình không hiểu chúng như cú pháp khối. Luôn kiểm tra `nginx -t` sau khi viết mẫu.

## 7. Default server: nơi xử lý tên không khớp

`default_server` là tham số của **`listen`**, không phải một tên trong `server_name`:

```nginx
server {
    listen 8080 default_server;
    server_name _;
    return 404;
}
```

Những điều cần nhớ:

- Server mặc định được xác định **cho từng địa chỉ/cổng listen**. Có thể có default riêng cho IPv4/IPv6 hoặc các địa chỉ đích khác nhau.
- Nếu trên một địa chỉ/cổng không có khối nào ghi `default_server`, Nginx dùng **server được khai báo đầu tiên** cho địa chỉ/cổng đó làm mặc định.
- `server_name _;` chỉ khai báo một tên literal ít khi là hostname hợp lệ; ký tự `_` **không phải wildcard thần kỳ**. Chính `listen ... default_server` mới làm khối này đón request không khớp.
- Nginx không cho đặt hai `default_server` tranh chấp trên cùng địa chỉ/cổng; `nginx -t` sẽ báo lỗi.
- Nếu hostname không khớp, Nginx không “tự động chuyển tới server gần giống nhất”: kết quả phụ thuộc default server đã chọn.

### 7.1. Trường hợp request thiếu hoặc có Host khác dự kiến

Ở HTTP/1.1, `Host` là header bắt buộc theo giao thức; request sai cú pháp có thể bị Nginx từ chối bằng `400` trước khi bạn thấy response của default server. Một request **hợp lệ nhưng có hostname không khớp** là cách dễ nhất để thử default server.

Nginx còn có tên rỗng `server_name "";` để xử lý tình huống không có tên server trong những trường hợp phù hợp (ví dụ client HTTP/1.0 không gửi Host). Đây là một cơ chế chọn tên riêng; không nên dựa vào việc bỏ trống Host trong curl HTTP/1.1 để khẳng định request chắc chắn đi đến default.

### 7.2. Từ virtual host catch-all tới kiểm soát truy cập

Một default server trả 404 giúp tránh tình huống không có hostname khớp mà client vẫn nhận nội dung của site đầu tiên tình cờ xuất hiện trong cấu hình. Tùy chính sách, server mặc định có thể trả trạng thái khác hoặc dùng `return 444;` để Nginx đóng kết nối mà không gửi HTTP response (mã `444` là cơ chế riêng của Nginx). Khi cần client thấy mã HTTP rõ ràng trong lab, dùng `404` cho dễ kiểm tra.

Default server **không thay thế** xác thực, ACL hoặc chính sách an toàn Host header của ứng dụng. Request với Host khớp một virtual host vẫn phải đi qua lớp kiểm soát truy cập tương ứng.

## 8. Ví dụ hoàn chỉnh: xem Nginx chọn server nào

Đặt các khối sau trong ngữ cảnh `http`, chẳng hạn một file `conf.d/vhosts-lab.conf` được `nginx.conf` include vào `http`. Toàn bộ ví dụ dùng **HTTP port 8080**, không yêu cầu TLS certificate trong lab.

```nginx
# 1. Default
server {
    listen 8080 default_server;
    server_name _;
    add_header X-Selected-VHost "default" always;
    return 200 "default\n";
}

# 2. Exact
server {
    listen 8080;
    server_name shop.example.test;
    add_header X-Selected-VHost "exact-shop" always;
    return 200 "exact-shop\n";
}

# 3. Wildcard bắt đầu bằng *
server {
    listen 8080;
    server_name *.example.test;
    add_header X-Selected-VHost "wildcard-prefix" always;
    return 200 "wildcard-prefix\n";
}

# 4. Wildcard kết thúc bằng *
server {
    listen 8080;
    server_name api.*;
    add_header X-Selected-VHost "wildcard-suffix" always;
    return 200 "wildcard-suffix\n";
}

# 5. Regex hẹp
server {
    listen 8080;
    server_name ~^admin-[0-9]+\.lab\.test$;
    add_header X-Selected-VHost "regex-numeric" always;
    return 200 "regex-numeric\n";
}

# 6. Regex rộng
server {
    listen 8080;
    server_name ~^admin-.*\.lab\.test$;
    add_header X-Selected-VHost "regex-general" always;
    return 200 "regex-general\n";
}
```

Trong một file cấu hình thật, đừng đặt các khối lab này trùng tên và cổng với virtual host đã tồn tại mà chưa biết tác động. Mẫu đang minh họa **chọn server** bằng header `X-Selected-VHost` và response body tĩnh, nên không cần backend chạy.

Kết quả mong đợi:

| Host gửi tới Nginx | `X-Selected-VHost` | Giải thích |
| --- | --- | --- |
| `shop.example.test` | `exact-shop` | Exact thắng `*.example.test` |
| `docs.example.test` | `wildcard-prefix` | Khớp wildcard đầu |
| `api.example.test` | `wildcard-prefix` | Khớp cả `*.example.test` và `api.*`; wildcard đầu ưu tiên hơn |
| `api.other.test` | `wildcard-suffix` | Khớp `api.*` |
| `admin-7.lab.test` | `regex-numeric` | Cả hai regex khớp; regex đầu thắng |
| `admin-dev.lab.test` | `regex-general` | Chỉ regex rộng khớp |
| `example.test` | `default` | `*.example.test` không bao gồm domain gốc |
| `unknown.other.test` | `default` | Không có mẫu nào phù hợp |

Nếu thử thay `server_name *.example.test;` bằng `server_name .example.test;`, hostname `example.test` cũng sẽ được server wildcard đó tiếp nhận (trừ khi có exact hoặc cấu hình khác với ưu tiên cao hơn).

### 8.1. Dùng curl kiểm thử không cần DNS thực

Với Nginx lab đã chạy ở `127.0.0.1:8080`:

```bash
# Exact
curl -i -H 'Host: shop.example.test' http://127.0.0.1:8080/

# Wildcard đầu
curl -i -H 'Host: docs.example.test' http://127.0.0.1:8080/

# Wildcard cuối
curl -i -H 'Host: api.other.test' http://127.0.0.1:8080/

# Regex
curl -i -H 'Host: admin-7.lab.test' http://127.0.0.1:8080/

# Default
curl -i -H 'Host: unknown.other.test' http://127.0.0.1:8080/
```

Quan sát response header `X-Selected-VHost` và body. Khi gặp kết quả khác dự đoán, xác nhận đúng Nginx instance/port, kiểm tra cả các server khác có trong cấu hình, và đọc `nginx -T` để thấy thứ tự thực tế.

### 8.2. Không nhầm DNS với server_name

DNS chỉ giúp client **tìm IP**. Nginx không tự dùng bản ghi DNS để quyết định khối `server` sẽ được chọn; nó phân tích thông tin tên host trong request và đối chiếu cấu hình của socket nhận kết nối. Dùng `curl -H 'Host: ...'` qua IP loopback là cách thử quy tắc HTTP `server_name` mà không cần tạo bản ghi DNS.

Nếu DNS trỏ đúng IP nhưng Nginx trả site sai, vẫn cần kiểm tra `listen`, `server_name`, default server và Host/`:authority`. Ngược lại, nếu server chọn đúng bằng curl trong lab mà trình duyệt từ bên ngoài không kết nối được, cần xem DNS, firewall, port mapping và mạng trước khi kết luận cấu hình tên server sai.

## 9. TLS/HTTPS: SNI xảy ra trước HTTP Host

Ở cổng 443, có **hai tên** có thể xuất hiện trên các bước khác nhau:

1. **TLS SNI (Server Name Indication)**: client thường gửi tên đích khi bắt đầu TLS handshake, để Nginx chọn ngữ cảnh TLS/certificate phù hợp trước khi đọc HTTP request.
2. **HTTP Host** (HTTP/1.1) hoặc **`:authority`** (HTTP/2): thông tin tên trong HTTP request, dùng cho chọn virtual host xử lý HTTP.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx :443
    Note over C,N: TCP connection thiết lập
    C->>N: TLS ClientHello, SNI = shop.example.test
    N-->>C: Certificate được chọn theo TLS/SNI context
    Note over C,N: Hoàn tất TLS handshake
    C->>N: HTTPS request: Host / :authority = shop.example.test
    N-->>C: Xử lý request theo server/location HTTP
```

**Chứng chỉ đã được gửi trong TLS handshake trước khi Nginx nhận HTTP Host.** Vì vậy chỉnh `-H 'Host: ...'` trong một HTTPS request **không thay đổi SNI mà client dùng** khi bắt đầu TLS; nếu chỉ thay Host, bạn có thể nhận chứng chỉ sai hoặc gặp khác biệt giữa TLS server và HTTP virtual host.

Một số cấu hình còn áp dụng kiểm tra sự nhất quán giữa SNI, authority/Host và virtual host, có thể từ chối request không phù hợp (ví dụ status `421 Misdirected Request` trong những trường hợp tương ứng). Không nên mặc định mọi request có Host khác SNI vẫn sẽ được Nginx phục vụ.

### 9.1. Mô hình HTTPS có nhiều tên

```nginx
# Minh họa hai HTTPS virtual host cùng listen.
server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop-privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8081;
        proxy_set_header Host $host;
    }
}

server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api-privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8082;
        proxy_set_header Host $host;
    }
}
```

Các đường dẫn certificate là ví dụ, không phải file tồn tại trên mọi máy. Thực tế, certificate phải hợp lệ với **hostname client truy cập**. Certificate wildcard như `*.example.test` có quy tắc khớp tên của TLS/X.509 riêng: **không nên suy ra nó khớp mọi số cấp subdomain giống wildcard `server_name` của Nginx**. Chẳng hạn certificate `*.example.test` thông thường bảo vệ `api.example.test`, nhưng không tự bảo vệ `x.y.example.test` hay apex `example.test`.

### 9.2. Dùng curl --resolve để thử SNI và HTTP host đồng nhất

```bash
# Giả sử Nginx HTTPS lab lắng nghe trên 127.0.0.1:443
# Tên trong URL quyết định SNI và tên HTTP, --resolve chỉ định IP đích.
curl -v \
  --resolve shop.example.test:443:127.0.0.1 \
  https://shop.example.test/

curl -v \
  --resolve api.example.test:443:127.0.0.1 \
  https://api.example.test/
```

Với HTTPS, nên dùng certificate được client tin cậy hoặc tùy chọn `--cacert` trỏ tới CA của lab. Chỉ dùng `-k` để tạm bỏ kiểm tra certificate trong lab khi biết rõ mục đích; việc bỏ kiểm tra certificate không phản ánh trạng thái HTTPS an toàn của triển khai thật.

Để kiểm tra SNI/certificate trực tiếp, có thể dùng:

```bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername shop.example.test \
  -showcerts
```

Quan sát certificate được gửi và so với hostname dự định. Cần kiểm tra riêng HTTP response bằng curl vì `openssl s_client` ở bước này chủ yếu xác minh TLS handshake.

## 10. Quan sát Host, tên server đã chọn và hostname tại TLS

Nginx cung cấp những biến hữu ích cho logging:

| Biến | Ý nghĩa chính | Lưu ý khi đọc |
| --- | --- | --- |
| `$http_host` | Giá trị HTTP header `Host` đã nhận (nếu có) | Có thể chứa port; phản ánh dữ liệu request client |
| `$host` | Tên host do Nginx xác định, ưu tiên từ request line, tiếp đến Host, cuối cùng là tên server phù hợp | Không luôn trùng byte-for-byte với `$http_host`; thường không kèm port |
| `$server_name` | Tên của virtual server xử lý request theo cấu hình | Không đồng nghĩa Host do client nhập; với server có nhiều tên chỉ là tên cấu hình đại diện |
| `$ssl_server_name` | Tên TLS SNI mà client gửi, nếu có | Có thể rỗng khi HTTP thường hoặc client TLS không gửi SNI |
| `$server_port` | Cổng của server nhận request | Dùng để đối chiếu nhóm `listen` |
| `$upstream_addr` | Backend được chọn khi request có upstream | Không có giá trị upstream với request trả trực tiếp |

Ví dụ log đặt trong `http`:

```nginx
log_format vhost_trace
    'remote=$remote_addr port=$server_port '
    'host="$http_host" effective_host="$host" '
    'selected="$server_name" sni="$ssl_server_name" '
    'status=$status uri="$request_uri" upstream="$upstream_addr"';

access_log /var/log/nginx/vhost-trace.log vhost_trace;
```

Nếu dùng config trên, kiểm tra sự khác nhau giữa `host` client đưa vào và `selected` Nginx thực sự dùng. Với regex server, giá trị `$server_name` có thể là tên/mẫu được khai báo; đừng dựa vào nó để thay thế toàn bộ phép suy luận về nhóm khớp, đặc biệt khi dùng nhiều tên trong một server.

Đây là một ví dụ minh họa log, không phải output chuẩn từ hệ thống bất kỳ:

```text
remote=127.0.0.1 port=8080 host="shop.example.test" effective_host="shop.example.test" selected="shop.example.test" sni="" status=200 uri="/" upstream="-"
remote=127.0.0.1 port=8080 host="unknown.other.test" effective_host="unknown.other.test" selected="_" sni="" status=200 uri="/" upstream="-"
```

Ở dòng hai, `selected="_"` **không chứng minh dấu gạch dưới là wildcard**; nó chỉ cho biết request được xử lý bởi default server được đặt tên `_` trong cấu hình ví dụ.

Lưu ý log có thể ghi hostname do client khai báo, vốn **không phải nguồn tin cậy**. Nếu dùng hostname để tạo redirect, cache key hoặc nhiều tenant, cần giới hạn domain hợp lệ và thiết kế trust boundary rõ ràng.

## 11. Ví dụ reverse proxy: server_name chọn virtual host, upstream chọn backend

Hai hệ thống chọn đích là hai việc độc lập:

- `server_name`: chọn **server block Nginx** tiếp nhận request của domain nào.
- `upstream` và `proxy_pass`: sau khi đã chọn server/location, Nginx mới chọn **backend** nào xử lý request.

```mermaid
flowchart LR
    C["Client"] -->|"Host: api.example.test"| N["Nginx listen :8080"]
    N -->|"exact server_name"| L["server api.example.test<br/>location /api/"]
    L -->|"proxy_pass"| U["upstream api_pool"]
    U --> B1["Backend :9001"]
    U --> B2["Backend :9002"]
```

Ví dụ cấu hình trong ngữ cảnh `http`:

```nginx
upstream api_pool {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
    keepalive 16;
}

server {
    listen 8080;
    server_name api.example.test;

    access_log /var/log/nginx/api-access.log combined;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /health {
        default_type text/plain;
        return 200 "nginx-api-ok\n";
    }
}

server {
    listen 8080;
    server_name static.example.test;
    root /srv/nginx-lab/public;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Trong ví dụ này:

- Request `Host: api.example.test`, `URI: /api/users` đi qua `location /api/` của virtual host API. Nginx chọn backend theo `upstream api_pool`.
- Request `Host: static.example.test`, `URI: /index.html` được phục vụ từ document root của virtual host tĩnh.
- Request `Host: api.example.test`, `URI: /health` được Nginx trả trực tiếp, không mở upstream connection cho request ấy.
- Thêm một backend vào `api_pool` **không làm thay đổi thuật toán khớp `server_name`**.

Với WebSocket, gRPC hoặc cache, cấu hình `location` và các directive tương ứng có thể khác (`proxy_set_header Upgrade`, `grpc_pass`, `proxy_cache`); lựa chọn virtual host vẫn tuân theo trình tự chọn listen/server_name. Một wildcard server dùng chung có thể chuyển request tới nhiều backend khác nhau, nhưng các quy tắc domain và định tuyến vẫn cần được xác định rõ, tránh route theo header Host không kiểm soát.

## 12. Lỗi thường gặp khi dùng exact, wildcard và regex

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và hướng sửa |
| --- | --- | --- |
| `example.test` rơi vào default server, còn `www.example.test` chạy đúng | Chỉ khai báo `*.example.test`, thiếu apex | Thêm exact `example.test` hoặc dùng `.example.test` theo mục đích |
| Regex dành cho `admin-27.example.test` không bao giờ được chọn | Wildcard `*.example.test` đã khớp trước | Xem mức ưu tiên; dùng exact/đổi phạm vi wildcard hoặc tổ chức chung logic |
| `api.example.test` chạy vào wildcard thay vì `api.*` | Wildcard bắt đầu `*` được ưu tiên hơn wildcard kết thúc `*` | Kiểm tra các mẫu khớp đồng thời; thêm exact nếu cần |
| Hai regex cùng khớp nhưng request vào server không mong muốn | Regex rộng được nạp trước regex hẹp | Xem `nginx -T`; sắp xếp regex rõ ràng |
| Thêm file `conf.d/z.conf` nhưng request vẫn vào site cũ | File chưa include, chưa reload, có exact/wildcard ưu tiên cao hơn | `nginx -T`, `nginx -t`, kiểm tra server_name khác |
| Có cảnh báo `conflicting server name ... ignored` | Khai báo trùng tên trên cùng listen | Loại trùng, gom URI vào location hoặc đổi domain |
| Tên miền sai vẫn trả nội dung site chính | Không có default_server tường minh; server đầu tiên trở thành mặc định | Khai báo default rõ ràng với response mong muốn |
| HTTP lab đúng nhưng HTTPS trả certificate sai | SNI, cặp certificate/key hoặc default TLS server không phù hợp | `curl --resolve`, `openssl s_client -servername`, xem `listen 443 ssl` |
| HTTPS đổi Host bằng `-H` nhưng kết quả không giống HTTP | Host HTTP khác SNI/TLS handshake | Kiểm tra SNI riêng, dùng `--resolve` với hostname trong URL |
| `server_name api.example.test` không nhận request ở cổng khác | `listen` không bao gồm địa chỉ/cổng nhận request | Xem port/IP, IPv4/IPv6, socket/container mapping |
| Backend nhận Host không như mong đợi | `proxy_set_header Host`, upstream hoặc default proxy behavior | Xem request header tại backend, phân biệt `$host` và `$proxy_host` |
| Redirect trỏ sai domain hoặc bị ảnh hưởng bởi Host lạ | Dựng URL redirect trực tiếp từ dữ liệu Host client | Dùng domain canonical cố định hoặc allowlist domain hợp lệ |

## 13. Quy trình triển khai và kiểm tra theo bước

Trình tự thực hành cho một site mới:

1. **Kiểm tra cấu hình đã có:** xác định instance và nhóm `listen` cần dùng. Đọc cấu hình thực tế qua `nginx -T`, tìm exact/wildcard/regex có thể khớp domain mới.
2. **Chọn phương pháp tên:** ưu tiên exact cho domain đã biết; wildcard cho nhóm domain con; regex chỉ khi cần một mẫu động cụ thể.
3. **Xác định server mặc định:** có `default_server` cho địa chỉ/cổng cần kiểm soát; chú ý IPv4 và IPv6.
4. **Đặt server_name trước, location sau:** thử chọn đúng server block trước khi ghép `proxy_pass`, cache, WebSocket/gRPC và bảo mật.
5. **Kiểm tra TLS SNI riêng:** nếu dùng HTTPS, đảm bảo certificate bao phủ tên thực tế, cả apex và các cấp subdomain cần phục vụ.
6. **Kiểm tra log:** so sánh `$http_host`, `$host`, `$server_name` và `$ssl_server_name`, cùng mã trạng thái và backend.
7. **Kiểm tra cú pháp và áp dụng:** dùng `nginx -t` rồi mới reload bằng phương pháp phù hợp với instance; thử lại các hostname đại diện và hostname không khớp.

Lệnh thường dùng:

```bash
nginx -v
sudo nginx -t
sudo nginx -T

# Chỉ khi cấu hình hợp lệ và đúng instance:
sudo nginx -s reload
```

Trên máy dùng systemd, quy trình có thể dùng `sudo systemctl reload nginx` thay cho lệnh signal trực tiếp; container cần dùng cách reload thích hợp bên trong hệ thống điều phối. Đừng coi reload là việc có thể thay thế kiểm tra cú pháp.

## 14. Câu hỏi tự luyện và đáp án

**Câu 1.** Cùng `listen 8080` có `server_name api.example.test;` và `server_name *.example.test;`. Khi `Host: api.example.test`, server nào được chọn?

**Đáp án:** Exact `api.example.test` luôn ưu tiên trước wildcard.

**Câu 2.** Chỉ có `server_name *.example.test;`. Domain gốc `example.test` có khớp không? Cách ngắn gọn để nhận cả apex và subdomain?

**Đáp án:** Không. Dùng `server_name example.test *.example.test;` hoặc cú pháp đặc biệt `server_name .example.test;` tùy cách tổ chức.

**Câu 3.** Có `server_name *.example.test;` và `server_name api.*;` ở hai server khác nhau, cùng `listen 8080`. `api.example.test` đi đâu?

**Đáp án:** Vào server có `*.example.test` vì wildcard bắt đầu bằng `*` được ưu tiên trước wildcard kết thúc bằng `*`.

**Câu 4.** Hai regex `~^admin-.*\.lab\.test$` và `~^admin-[0-9]+\.lab\.test$` có cùng khả năng khớp `admin-10.lab.test`. Nếu regex rộng khai báo trước thì server nào thắng?

**Đáp án:** Regex rộng được chọn trước. Với regex, thứ tự cấu hình quyết định trong trường hợp nhiều mẫu khớp, miễn không có exact/wildcard nào khớp.

**Câu 5.** Tại sao `server_name _;` không đủ để tạo catch-all?

**Đáp án:** `_` chỉ là tên được khai báo; request không khớp vẫn do **default server của listen** xử lý. Dùng `listen ... default_server;` để xác định rõ server đón các request còn lại.

**Câu 6.** Dùng `curl -H 'Host: api.example.test' https://127.0.0.1/` và nhận certificate sai. Có thể kết luận `server_name api.example.test` không hoạt động?

**Đáp án:** Chưa. TLS SNI được gửi trong handshake trước khi HTTP Host được xử lý; URL dùng IP có thể không phát SNI tên API. Dùng `curl --resolve api.example.test:443:127.0.0.1 https://api.example.test/` để thử tên URL/SNI/Host nhất quán.

**Câu 7.** Nginx trả 200 từ `/health` trên `api.example.test` nhưng `/api/users` trả 502. Đây có chắc là lỗi `server_name`?

**Đáp án:** Không. Nếu cùng virtual host đã chọn đúng, `/health` có thể trả trực tiếp, còn `/api/users` cần kết nối upstream và có thể lỗi backend/network/timeout. Phân biệt chọn server với xử lý location và backend.

**Câu 8.** Có hai wildcard đầu `*.example.test` và `*.svc.example.test`. `db.svc.example.test` khớp cái nào?

**Đáp án:** Cả hai có thể khớp, nhưng `*.svc.example.test` dài hơn nên được ưu tiên.

## 15. Ghi nhớ để vận hành

Khi phân tích một hostname không đi đúng virtual host, hãy hỏi **Nginx nhận request ở địa chỉ/cổng nào**, sau đó lần lượt đối chiếu **exact → wildcard đầu dài nhất → wildcard cuối dài nhất → regex đầu tiên → default server**. Nếu chọn đúng server nhưng response sai, chuyển sang kiểm tra `location`, `proxy_pass`, TLS, cache, quyền file và backend.

Với HTTPS, kiểm tra thêm **SNI và certificate** vì các bước này diễn ra trước HTTP. Với nhiều site nằm sau Nginx, dùng log thể hiện hostname client gửi và server thực xử lý để phát hiện cấu hình khớp tên chồng lấn. Cách làm này giúp triển khai virtual host ổn định, quản lý upstream rõ ràng và chẩn đoán lỗi mà không nhầm thuật toán khớp `server_name` với định tuyến URI hoặc cân bằng tải.

## Tài liệu tham khảo

- [Nginx — Server names](https://nginx.org/en/docs/http/server_names.html)
- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [Nginx — ngx_http_core_module: server_name](https://nginx.org/en/docs/http/ngx_http_core_module.html#server_name)
