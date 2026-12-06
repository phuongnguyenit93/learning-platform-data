# Lựa chọn mã chuyển hướng 301, 302, 307 và 308

Khi một địa chỉ URL thay đổi, Nginx có thể yêu cầu trình duyệt hoặc HTTP client **gửi một request mới đến URL khác**. Phản hồi như vậy được gọi là **HTTP redirect**, thường mang một mã trạng thái thuộc nhóm 3xx và header **Location**. Tuy nhiên, các mã 301, 302, 307 và 308 **không tương đương**. Chúng khác nhau ở hai câu hỏi rất quan trọng: **đường dẫn mới là thay thế lâu dài hay tạm thời**, và **client có được phép đổi phương thức POST thành GET khi đi theo chuyển hướng hay không**.

Sự khác biệt này xuất hiện rõ nhất khi Nginx làm **web server và reverse proxy** cho giao diện web, API và các backend phía sau. Chọn sai mã có thể biến một request gửi dữ liệu thành request lấy trang, làm mất body của API, khiến client tiếp tục truy cập URL cũ do cache, hoặc tạo vòng lặp HTTP/HTTPS. Bài học thuộc chương **URI và rewrite** của module **NETWORK_PROXY_NGINX**; trọng tâm là chọn đúng mã redirect, viết cấu hình Nginx, kiểm thử bằng curl và chẩn đoán hệ quả trên backend.

## 1. Redirect thực sự làm gì?

Giả sử người dùng truy cập URL cũ:

~~~http
GET /old-products HTTP/1.1
Host: shop.example.test
~~~

Nginx có thể trả:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://shop.example.test/products
Content-Length: 0
~~~

Nếu client quyết định đi theo redirect, **client tạo request tiếp theo** đến URL trong Location:

~~~http
GET /products HTTP/1.1
Host: shop.example.test
~~~

Luồng được minh họa:

~~~mermaid
sequenceDiagram
    participant C as Trình duyệt / HTTP client
    participant N as Nginx
    participant A as Ứng dụng backend
    C->>N: GET /old-products
    N-->>C: 301 + Location: /products
    Note over C: Quyết định có đi theo redirect không
    C->>N: GET /products
    N->>A: proxy_pass /products nếu cấu hình
    A-->>N: 200 + nội dung
    N-->>C: 200 + nội dung
~~~

Ở bước đầu, Nginx có thể trả 301 ngay mà **không gửi request tới backend**. Vì thế, backend có thể không hề nhận URI cũ. Redirect khác hoàn toàn với hai thao tác sau:

| Cơ chế | Ai tạo request tiếp theo? | URL trên trình duyệt có đổi? | Ví dụ |
| --- | --- | --- | --- |
| **HTTP redirect 3xx + Location** | Client thực hiện nếu chấp nhận đi theo | Thường có | URL cũ chuyển sang URL mới |
| **rewrite nội bộ** dùng last/break | Nginx thay URI trong quá trình xử lý | Không vì rewrite nội bộ | /old xử lý như /new trong cùng Nginx |
| **reverse proxy** dùng proxy_pass | Nginx gửi request tới backend thay client | Không chỉ vì proxy_pass | /api/ gửi tới upstream ứng dụng |

**Redirect không tự chuyển dữ liệu tại Nginx**. Nó yêu cầu client tạo một request khác. Việc client có tự theo Location hay không phụ thuộc môi trường: trình duyệt thường tự làm, trong khi curl mặc định không theo redirect nếu chưa bật tùy chọn phù hợp.

## 2. Bảng quyết định: hai trục lâu dài và giữ phương thức

| Mã | Ý nghĩa HTTP | Chuyển hướng tạm thời/vĩnh viễn | POST có thể đổi thành GET? | Có yêu cầu giữ method và body? | Tình huống tiêu biểu |
| --- | --- | --- | --- | --- | --- |
| **301** | Moved Permanently | **Vĩnh viễn** | **Có thể**; nhiều client đổi POST thành GET theo hành vi tương thích lịch sử | **Không bảo đảm** | URL trang web đã đổi lâu dài, canonical hostname |
| **302** | Found | **Tạm thời** | **Có thể**; nhiều client đổi POST thành GET | **Không bảo đảm** | Chuyển hướng tạm cho GET tới trang khác |
| **307** | Temporary Redirect | **Tạm thời** | **Không** | **Có**; client tự động theo redirect phải giữ method và body | Di chuyển tạm API cần giữ POST/PUT/PATCH |
| **308** | Permanent Redirect | **Vĩnh viễn** | **Không** | **Có**; client tự động theo redirect phải giữ method và body | Di chuyển lâu dài endpoint API hoặc nâng cấp scheme mà phải giữ method |

Lưu ý thuật ngữ **“có thể đổi POST thành GET”**: với **301 và 302**, chuẩn HTTP cho phép user agent đổi **POST thành GET** khi tự đi theo redirect, phục vụ tương thích lịch sử. Điều này **không có nghĩa mọi client bắt buộc phải đổi**, cũng không có nghĩa tất cả phương thức đều tự động biến thành GET. Với **307 và 308**, client tự động theo redirect **không được đổi phương thức**; nội dung request phải được giữ theo ngữ nghĩa của việc chuyển tiếp đó.

Có thể ghi nhớ bằng ma trận hai chiều:

| | **Có thể đổi POST thành GET** | **Phải giữ phương thức** |
| --- | --- | --- |
| **Tạm thời** | 302 | **307** |
| **Vĩnh viễn** | 301 | **308** |

Điểm then chốt là **tính lâu dài của URL** và **tính toàn vẹn phương thức/body** là hai chiều độc lập. Chọn mã theo cả hai, không chỉ theo việc redirect “có hoạt động” trong trình duyệt.

## 3. 301 Moved Permanently — thay thế địa chỉ lâu dài

**301** thông báo tài nguyên đã chuyển tới URL mới mang tính lâu dài. Nó phù hợp khi đổi cấu trúc đường dẫn website, chuẩn hóa tên miền hoặc chuyển trang công khai sang URL đích ổn định.

Ví dụ trên Nginx:

~~~nginx
server {
    listen 80;
    server_name old.example.test;
    return 301 https://shop.example.test$request_uri;
}
~~~

Request **http://old.example.test/catalog?page=2** nhận Location **https://shop.example.test/catalog?page=2**. Biến **$request_uri** giữ đường dẫn và chuỗi query như request Nginx nhận, nên có thể dùng khi muốn bảo toàn phần path/query trong redirect tới cùng cấu trúc URL trên hostname mới.

Một trường hợp khác là đổi một trang nội dung cụ thể:

~~~nginx
server {
    listen 80;
    server_name shop.example.test;

    location = /old-guide {
        return 301 https://shop.example.test/guides/nginx;
    }
}
~~~

Ở ví dụ thứ hai, nếu muốn bảo toàn query string, cần thêm phần tương ứng vào đích, ví dụ **$is_args$args**; không mặc định rằng mọi biến thể của return tự ghép lại query cũ.

**Khi nên chọn 301:**

- Đường dẫn cũ không còn là địa chỉ chính thức của trang HTML.
- Chuẩn hóa **www** sang hostname chính hoặc ngược lại với quyết định lâu dài.
- Chuẩn hóa slash, đường dẫn hoặc domain cho traffic chủ yếu là GET/HEAD.
- Chuyển HTTP sang HTTPS cho trang web GET khi chính sách URL đã ổn định.

**Hạn chế quan trọng:** với request POST, một số client chuyển POST thành GET khi đi theo 301, nên backend đích có thể **không nhận body**. Đối với API nhận POST/PUT/PATCH cần giữ phương thức, thường chọn **308** nếu việc di chuyển vĩnh viễn, hoặc **307** nếu tạm thời.

301 còn có thể được cache theo ngữ nghĩa HTTP nếu không bị các chỉ thị cache ngăn cản. Trình duyệt hoặc cache trung gian có thể nhớ chuyển hướng này, khiến việc đảo ngược thay đổi khó hơn. Vì vậy đừng dùng 301 để thử một đích chưa chắc chắn hoặc chỉ phục vụ bảo trì ngắn hạn.

## 4. 302 Found — chuyển hướng tạm thời linh hoạt

**302** cho biết địa chỉ đích chỉ là lựa chọn **tạm thời**. Client nên tiếp tục xem URL ban đầu là địa chỉ được sử dụng cho các request tương lai, thay vì coi Location như URL thay thế cố định.

Ví dụ:

~~~nginx
server {
    listen 80;
    server_name shop.example.test;

    location = /campaign {
        return 302 https://shop.example.test/campaigns/winter;
    }
}
~~~

Thích hợp khi:

- Trang quảng bá tạm đi đến trang chiến dịch khác.
- Một URL giao diện được chuyển sang nơi hiển thị tạm thời trong giai đoạn thử nghiệm.
- Muốn thay đổi đích trong thời gian ngắn mà không biểu đạt rằng URL mới là thay thế vĩnh viễn.

Với **POST**, 302 cho phép hành vi đổi POST thành GET của client, vì vậy **không nên dựa vào 302 để chuyển tiếp nguyên vẹn nội dung POST sang API mới**. Nếu muốn chuyển một POST sang trang kết quả bằng GET sau khi backend xử lý thành công, mã HTTP chuyên dụng là **303 See Other**; đây là mô hình POST/Redirect/GET và là trường hợp khác với nhu cầu giữ nguyên request ban đầu.

302 không được xem là redirect vĩnh viễn và thông thường không được cache theo cách suy đoán mặc định như 301/308. Tuy nhiên, **302 vẫn có thể được cache khi có header cache thích hợp hoặc theo chính sách client**, nên đừng hiểu “tạm thời” là bảo đảm mọi request sẽ luôn đi về server cũ để kiểm tra lại.

## 5. 307 Temporary Redirect — tạm thời nhưng giữ POST/body

**307** có ý nghĩa tạm thời như 302, nhưng thêm quy tắc rõ: client **không được đổi phương thức** khi tự đi theo redirect.

Ví dụ, hệ thống đang chuyển một API sang endpoint mới trong thời gian bảo trì:

~~~nginx
server {
    listen 80;
    server_name api.example.test;

    location = /v1/submit {
        return 307 https://api.example.test/v2/submit;
    }
}
~~~

Giả sử client gửi:

~~~http
POST /v1/submit HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":42}
~~~

Nginx trả:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://api.example.test/v2/submit
~~~

Nếu client đi theo 307, request kế tiếp vẫn là **POST**, nội dung gửi tương ứng vẫn phải được bảo toàn:

~~~http
POST /v2/submit HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":42}
~~~

307 phù hợp khi:

- API được **chuyển tạm** trong lúc bảo trì, di chuyển hạ tầng hoặc chạy thử luồng mới.
- Client phải giữ phương thức **POST, PUT, PATCH, DELETE** và body khi đi theo redirect.
- Đích thay đổi trong thời gian ngắn; URL cũ vẫn là URL chính thức.

Một lưu ý: **giữ nguyên phương thức** không có nghĩa **mọi client chắc chắn tự đi theo redirect**. Một số HTTP library, upload stream không thể phát lại hoặc chính sách an toàn client có thể khiến redirect không được tự động thực hiện. Việc phát lại body, đặc biệt với file/stream lớn, phải được kiểm thử trong client thực tế.

**307 cũng không làm request trở thành idempotent.** Khi thực hiện thao tác có tác dụng phụ, backend cần cơ chế như idempotency key, ràng buộc dữ liệu hoặc mã giao dịch để tránh xử lý trùng nếu có retry ở các tầng khác.

## 6. 308 Permanent Redirect — lâu dài và không được đổi phương thức

**308** kết hợp hai đặc tính:

1. Địa chỉ tài nguyên đã chuyển **vĩnh viễn**.
2. Khi tự đi theo redirect, client **không được chuyển POST thành GET** hoặc bỏ request body.

Ví dụ di chuyển phiên bản API:

~~~nginx
server {
    listen 80;
    server_name api.example.test;

    location = /v1/payments {
        return 308 https://api.example.test/v2/payments;
    }
}
~~~

Nếu một client gửi POST /v1/payments có body JSON, 308 chỉ ra rằng endpoint **/v2/payments** là đích lâu dài và phải giữ method/body khi client chọn đi theo.

**Khi nên chọn 308:**

- Đổi URL một API có thao tác ghi dữ liệu và yêu cầu giữ phương thức.
- Chuẩn hóa đường dẫn/host/scheme lâu dài khi các client có thể gửi request không phải GET.
- Thay một endpoint bằng endpoint mới lâu dài mà muốn semantics của request gốc được duy trì.

**Cần cân nhắc:** 308 có thể được cache theo ngữ nghĩa HTTP tương tự 301; chọn nó khi thực sự tin đích là ổn định. Một số client cũ hoặc thành phần trung gian có thể không hỗ trợ 308 đầy đủ, nên cần kiểm tra môi trường triển khai. Bản Nginx hiện đại hỗ trợ **return 308**; nếu hệ thống dùng phiên bản rất cũ, cần kiểm tra khả năng nhận dạng 308 và kế hoạch tương thích trước khi phát hành.

308 không bắt buộc client gửi lại request đã thực hiện mà client không thể replay. Đặc biệt khi chuyển POST qua host khác, client có thể áp dụng chính sách riêng về Authorization, cookie, CORS hoặc quyền truy cập mạng. **Đảm bảo không đổi phương thức không đồng nghĩa bảo đảm phiên đăng nhập, token hay thông tin xác thực được mang qua mọi origin.**

## 7. Chọn mã theo yêu cầu thực tế

Quy trình quyết định đơn giản:

~~~mermaid
flowchart TD
    A["Cần redirect client tới URL khác?"] --> B{"Đích là thay thế lâu dài?"}
    B -->|"Có"| C{"Có yêu cầu giữ method/body?"}
    B -->|"Không"| D{"Có yêu cầu giữ method/body?"}
    C -->|"Có"| E["308 Permanent Redirect"]
    C -->|"Không; chủ yếu GET/HEAD"| F["301 Moved Permanently"]
    D -->|"Có"| G["307 Temporary Redirect"]
    D -->|"Không; giao diện GET"| H["302 Found"]
~~~

| Tình huống | Mã thường phù hợp | Giải thích |
| --- | --- | --- |
| Trang bài viết cũ chuyển sang URL chuẩn mới vĩnh viễn | **301** | GET/HEAD, mục tiêu canonical ổn định |
| Chuyển domain cho website đọc nội dung, lâu dài | **301** | Thông báo URL mới là địa chỉ chính |
| Thử trang khuyến mãi ở URL khác trong một tuần | **302** | Chuyển tạm các request lấy trang |
| Chuyển tạm API nhận POST giữa hai endpoint | **307** | Giữ method/body, URL cũ vẫn hợp lệ về lâu dài |
| API thanh toán chuyển vĩnh viễn sang đường dẫn mới | **308** | Giữ method/body và biểu đạt đích lâu dài |
| Nâng cấp HTTP → HTTPS cho API có POST/PUT/PATCH | **308**, khi client hỗ trợ và chính sách ổn định | Tránh nguy cơ POST biến thành GET trong redirect |
| Nâng cấp HTTP → HTTPS cho website chỉ dùng GET/HEAD | **301** hoặc **308** tùy yêu cầu giữ method | Cần kiểm tra redirect loop và tên miền chuẩn |
| POST thành công rồi đưa người dùng tới trang kết quả bằng GET | **303 See Other** | Chủ động đổi sang GET, khác với 307/308 |
| Backend lỗi hoặc quá tải, không có URL thay thế thực sự | Thường **không nên dùng redirect** | Có thể cần 503/Retry-After hoặc xử lý tại hạ tầng |

Nếu không thể khẳng định đích lâu dài, một redirect tạm thời thường dễ sửa hơn sau khi thử nghiệm. Nếu hệ thống nhận cả request ghi dữ liệu, ưu tiên hiểu **hành vi của client cụ thể** trước khi dùng 301/302.

## 8. Viết redirect trong Nginx: return và rewrite

### 8.1. Dùng return cho các redirect rõ ràng

Cú pháp:

~~~nginx
return <status-code> <destination-url>;
~~~

Ví dụ các dạng redirect phù hợp từng mục đích:

~~~nginx
# Website cũ chuyển domain chính thức.
server {
    listen 80;
    server_name old.example.test;
    return 301 https://shop.example.test$request_uri;
}

# Một đường dẫn GET chuyển tạm tới trang chiến dịch.
server {
    listen 80;
    server_name shop.example.test;
    location = /promo {
        return 302 https://shop.example.test/promotions/winter;
    }
}
~~~

Ví dụ 307 và 308 trong các location của một server HTTPS có cấu hình TLS phù hợp:

~~~nginx
# Đặt trong server { ... } nhận các request HTTPS của api.example.test.
location = /old-upload {
    return 307 https://api.example.test/new-upload;
}

location = /v1/orders {
    return 308 https://api.example.test/v2/orders;
}
~~~

Lệnh **return** có thể dùng trong server hoặc location theo ngữ cảnh phù hợp. Với các redirect đơn giản, return thường dễ đọc và ít gây nhầm lẫn hơn rewrite có biểu thức chính quy.

### 8.2. Dùng rewrite khi cần ánh xạ đường dẫn theo mẫu

Nginx cung cấp cờ **permanent** và **redirect** của chỉ thị rewrite:

~~~nginx
# Các ví dụ đặt bên trong server block thích hợp.
rewrite ^/old-docs/(.*)$ /docs/$1 permanent;  # 301
rewrite ^/try/(.*)$ /preview/$1 redirect;     # 302
~~~

**permanent** trả **301**; **redirect** trả **302**. Hai cờ này không có phiên bản tương đương để yêu cầu 307 hoặc 308. Muốn trả 307/308, thường dùng **return** với mã tương ứng; nếu cần giữ phần đường dẫn động, có thể kết hợp **regex location/capture** hoặc một cấu trúc định tuyến được thiết kế rõ ràng.

~~~nginx
# Trong server block xử lý hostname được chỉ định.
location ~ ^/v1/items/(.+)$ {
    return 308 https://api.example.test/v2/items/$1$is_args$args;
}
~~~

Trong ví dụ này, **$1** là phần được regex location bắt từ URI đã so khớp; **$is_args$args** bảo toàn query string hiện tại khi có. Cần xét ký tự mã hóa trong URI và cấu trúc path thực tế, tránh tạo URL không đúng hoặc redirect tới nơi không dự kiến. Với biến rewrite, phải thử các đường dẫn chứa dấu cách đã mã hóa, ký tự Unicode, dấu hỏi và nhiều đoạn slash trên môi trường thật.

### 8.3. Phân biệt external redirect với internal rewrite

~~~nginx
# Client nhận 301 và phải tạo HTTP request mới.
rewrite ^/old/(.*)$ /new/$1 permanent;

# Nginx đổi URI trong nội bộ và tìm location lại.
rewrite ^/old/(.*)$ /new/$1 last;

# Nginx thay URI và tiếp tục xử lý tại ngữ cảnh hiện tại.
rewrite ^/old/(.*)$ /new/$1 break;
~~~

Chỉ thị **last** và **break** trong ví dụ không tạo response 3xx chỉ vì có rewrite. Kết quả cuối phụ thuộc location, proxy_pass và những chỉ thị xử lý tiếp theo. Nếu bạn muốn **thông báo client sử dụng URL mới**, hãy trả mã redirect rõ ràng; nếu muốn **giữ URL client nhưng đổi nội bộ Nginx**, hãy dùng rewrite nội bộ hoặc proxy_pass thích hợp.

## 9. Một lab để nhìn thấy method sau redirect

Ví dụ sau tách máy nhận redirect và máy đích thành **hai cổng trên localhost**. Nó chỉ cần Nginx có thể nghe 127.0.0.1:8097 và 127.0.0.1:8098; không cần DNS, HTTPS hoặc backend thật. Đặt các server block trong ngữ cảnh **http** của Nginx trên môi trường thử nghiệm.

~~~nginx
server {
    listen 127.0.0.1:8097;
    server_name _;

    location = /old-301 {
        return 301 http://127.0.0.1:8098/destination;
    }

    location = /old-302 {
        return 302 http://127.0.0.1:8098/destination;
    }

    location = /old-307 {
        return 307 http://127.0.0.1:8098/destination;
    }

    location = /old-308 {
        return 308 http://127.0.0.1:8098/destination;
    }
}

server {
    listen 127.0.0.1:8098;
    server_name _;
    default_type text/plain;

    location = /destination {
        return 200 "destination-method=$request_method\n";
    }
}
~~~

Kiểm tra file và áp dụng theo cách quản lý Nginx của máy lab:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Quan sát 3xx mà **không tự theo redirect**:

~~~bash
curl -i http://127.0.0.1:8097/old-301
curl -i http://127.0.0.1:8097/old-302
curl -i http://127.0.0.1:8097/old-307
curl -i http://127.0.0.1:8097/old-308
~~~

Bạn sẽ thấy **Location: http://127.0.0.1:8098/destination** cùng mã phản hồi tương ứng. Sau đó dùng **-L** để yêu cầu curl đi theo redirect, kết hợp **-d** để tạo POST:

~~~bash
curl -i -L -d 'order=42' http://127.0.0.1:8097/old-301
curl -i -L -d 'order=42' http://127.0.0.1:8097/old-302
curl -i -L -d 'order=42' http://127.0.0.1:8097/old-307
curl -i -L -d 'order=42' http://127.0.0.1:8097/old-308
~~~

Với hành vi curl thông thường, sau khi theo redirect:

| Request đầu | Phương thức ở /destination thường quan sát được | Giải thích |
| --- | --- | --- |
| POST đến /old-301 | **GET** | Curl có thể đổi POST thành GET khi theo 301 |
| POST đến /old-302 | **GET** | Curl có thể đổi POST thành GET khi theo 302 |
| POST đến /old-307 | **POST** | 307 yêu cầu giữ method |
| POST đến /old-308 | **POST** | 308 yêu cầu giữ method |

**Đừng thêm -X POST** vào các lệnh lab khi muốn quan sát cơ chế tự chọn method của curl: tùy cách dùng, **-X** có thể ép tên phương thức được gửi và làm bạn hiểu nhầm hành vi redirect. Lệnh **-I** lại tạo request HEAD, nên phù hợp xem header Location nhưng không chứng minh chuyện gì xảy ra với POST. Muốn quan sát cả body có được phát lại, hãy dùng một backend echo an toàn ghi cả method và body; cấu hình Nginx trên chỉ chứng minh method ở đích.

Nếu một client/library cụ thể theo 301/302 bằng POST thay vì GET, đó chưa chắc là lỗi của client: các chuẩn HTTP cho phép hành vi tương thích lịch sử. Cần dựa trên phép thử thực tế và yêu cầu giao thức của hệ thống.

## 10. Redirect và bộ nhớ đệm: vì sao khó hoàn tác 301/308?

**301 và 308 mang ngữ nghĩa vĩnh viễn** và là các status có thể được lưu cache theo chính sách HTTP, kể cả trong những điều kiện cho phép cache suy đoán khi không có thông tin thời hạn tường minh. Trình duyệt có thể tiếp tục tự đi thẳng đến URL đích sau khi từng nhận redirect vĩnh viễn.

Một tình huống vận hành điển hình:

1. Nginx trả 301 từ /old sang /new.
2. Trình duyệt hoặc cache lưu lại chuyển hướng.
3. Bạn sửa cấu hình để /old trả 200 hoặc chuyển sang /newer.
4. Một số client vẫn tiếp tục đi đến /new do sử dụng redirect đã lưu, không hỏi lại Nginx theo cách bạn kỳ vọng.

Vì thế, trước khi triển khai 301/308 quy mô lớn, hãy xác nhận tên miền, scheme, đường dẫn và hành vi backend đích đã ổn định. Khi thử nghiệm, có thể dùng URL riêng cho mỗi lượt kiểm tra hoặc một client mới để giảm nhiễu từ cache. **Xóa cache ở một client không đồng nghĩa xóa cache ở tất cả client/CDN.**

Redirect tạm 302/307 **không mang mặc định ý nghĩa URL mới là địa chỉ vĩnh viễn**, nhưng có thể cache nếu response có các header phù hợp. Nếu phải hạn chế cache trong một giai đoạn chuyển hướng thử nghiệm, xem xét chính sách **Cache-Control** và kiểm tra nó ở cả Nginx, CDN và client. Không dựa vào mỗi mã trạng thái để khẳng định cache sẽ hoàn toàn bị vô hiệu hóa.

Ví dụ một redirect tạm với chính sách không lưu response:

~~~nginx
location = /temporary-info {
    add_header Cache-Control "no-store" always;
    return 302 https://shop.example.test/announcements;
}
~~~

Không áp dụng chính sách này một cách máy móc cho mọi redirect: cache redirect lâu dài có thể hữu ích để giảm request và cải thiện hiệu năng. Điểm cần chọn là **khả năng thay đổi đích** và **cách client lưu thông tin chuyển hướng**.

## 11. HTTP → HTTPS: chọn 301 hay 308?

Nginx thường được dùng làm điểm nhận HTTPS hoặc đứng sau một tầng TLS termination. Chuyển HTTP sang HTTPS là một ứng dụng quan trọng của redirect:

~~~nginx
server {
    listen 80;
    server_name shop.example.test;
    return 301 https://shop.example.test$request_uri;
}
~~~

Với website chủ yếu dùng **GET/HEAD**, 301 là lựa chọn phổ biến để chuẩn hóa URL HTTPS lâu dài. Nếu cùng endpoint nhận **POST/PUT/PATCH** và client phải giữ phương thức khi tự đi theo redirect, **308** thể hiện yêu cầu rõ ràng hơn:

~~~nginx
server {
    listen 80;
    server_name api.example.test;
    return 308 https://api.example.test$request_uri;
}
~~~

Tuy vậy, **redirect HTTPS không thay thế việc client chủ động dùng HTTPS ngay từ đầu**. Nếu client đã gửi POST chứa bí mật tới URL **http://**, request ban đầu có thể đã đi qua mạng không mã hóa trước khi Nginx trả redirect. Đối với tài khoản, token hoặc thanh toán, cần thiết kế URL HTTPS từ nguồn, dùng chính sách HSTS thích hợp cho trình duyệt khi phù hợp, và không dựa vào redirect để bảo vệ dữ liệu đã gửi tới HTTP.

### 11.1. Vòng lặp khi có CDN hoặc load balancer

Sơ đồ có thể là:

~~~text
Trình duyệt --HTTPS--> CDN/LB --HTTP nội bộ--> Nginx --HTTP--> Backend
~~~

Nếu Nginx luôn thấy request đến qua HTTP nội bộ và cứ redirect sang HTTPS, trình duyệt có thể liên tục được chuyển tới cùng URL HTTPS rồi tiếp tục đi qua CDN/LB vào Nginx bằng HTTP, tạo **redirect loop**. Cần xác định điểm kết thúc TLS, chính sách HTTPS giữa các tầng và header chuyển tiếp được tin cậy. Không nên tin một **X-Forwarded-Proto** tùy ý do client trực tiếp gửi, vì nó có thể bị giả mạo.

Thiết kế điểm redirect chuẩn hóa nên được thống nhất giữa CDN/LB, Nginx và backend để tránh nhiều tầng cùng trả redirect trái nhau.

## 12. Chuyển hướng an toàn với Host, query và cross-origin

### 12.1. Tránh tạo URL chuyển hướng từ dữ liệu client không được kiểm soát

Cấu hình sau khá phổ biến:

~~~nginx
return 301 https://$host$request_uri;
~~~

Tuy nhiên, **$host** là tên lấy từ request hoặc fallback theo quy tắc Nginx. Khi hệ thống chấp nhận nhiều Host lạ, việc dùng trực tiếp nó để tạo Location có thể tạo kết quả không mong muốn. Nếu muốn đưa toàn bộ traffic về **một hostname chuẩn**, cấu hình rõ đích:

~~~nginx
server {
    listen 80 default_server;
    server_name _;
    return 404;
}

server {
    listen 80;
    server_name shop.example.test;
    return 301 https://shop.example.test$request_uri;
}
~~~

Ví dụ trên chặn Host không thuộc virtual host dự kiến và redirect Host chính thức. Cần xem tương tự cho IPv6, cổng HTTPS và các alias hợp lệ của hệ thống.

### 12.2. Không biến tham số return URL thành open redirect

Ví dụ rủi ro:

~~~nginx
# Không dùng trực tiếp với tham số chưa được kiểm chứng.
location = /go {
    return 302 $arg_next;
}
~~~

Client có thể truyền **?next=https://untrusted.example/** và khiến Nginx trả Location theo giá trị không tin cậy. Một **open redirect** có thể bị dùng để giả mạo luồng đăng nhập hoặc đưa người dùng đến nơi độc hại dưới vỏ một domain tin cậy.

Giải pháp là chỉ chấp nhận URL đích thuộc danh sách cho phép hoặc các đường dẫn tương đối đã được kiểm tra chặt chẽ, đồng thời cân nhắc xử lý tại backend nếu cần quy tắc phức tạp. Trong Nginx, có thể dùng map với các giá trị đích cố định, nhưng không nên coi phép kiểm tra chuỗi đơn giản là đủ cho mọi URL.

### 12.3. Redirect sang origin khác có thể ảnh hưởng xác thực

Khi Location trỏ sang hostname hoặc scheme khác:

- Client có thể không gửi cookie vì phạm vi domain/path hoặc SameSite.
- HTTP library có thể không chuyển header Authorization sang origin mới.
- JavaScript fetch hoặc trình duyệt có thể gặp ràng buộc **CORS**, preflight hay credential mode.
- Chuyển POST tới origin không tin cậy có thể làm lộ body nếu client tự đi theo.

Do đó, 307/308 bảo toàn **method/body**, nhưng **không cam kết giữ mọi header bảo mật** và không bảo đảm một request cross-origin sẽ được client chấp nhận.

## 13. Redirect trong API: cẩn thận với retry và request body

Với API ghi dữ liệu, hãy phân biệt ba hoạt động:

| Hoạt động | Ai quyết định? | Rủi ro cần quản lý |
| --- | --- | --- |
| **Redirect 307/308** | Nginx hoặc backend trả Location; client chọn có theo không | Client gửi method/body đến URL đích, có thể không phát lại được stream |
| **Retry do timeout/lỗi** | Client, proxy hoặc thư viện tùy cấu hình | Có thể lặp một thao tác gây tác dụng phụ |
| **Idempotency** | Backend và tầng dữ liệu | Đảm bảo cùng một yêu cầu logic không tạo kết quả nghiệp vụ trùng lặp |

Ví dụ khi thanh toán, POST có thể đã tới backend A và được xử lý dù client mất kết nối trước khi nhận response. Nếu client tự retry sau timeout hoặc điều hướng, việc bảo toàn POST không ngăn được hai lần trừ tiền. Backend cần **idempotency key**, ràng buộc duy nhất, kiểm tra trạng thái giao dịch và cơ chế phục hồi phù hợp.

Nếu phải di chuyển endpoint API, cần thử với:

1. **Client thực tế** (trình duyệt, mobile app, CLI, HTTP SDK).
2. **Các method thật**: POST, PUT, PATCH và những request có body.
3. **Body lớn/streaming** mà client có thể không phát lại.
4. **Xác thực và CORS** khi chuyển sang origin khác.
5. **Chuỗi nhiều redirect**: tránh 307 → 302 khiến phương thức mất tính bảo toàn ở bước sau.

Đối với WebSocket, gRPC hoặc các giao thức streaming, không suy từ thí nghiệm curl HTTP thông thường rằng mọi client sẽ tự đi theo 3xx như trình duyệt. Nginx cần cơ chế proxy/upgrade hoặc grpc_pass phù hợp; việc redirect các luồng này phụ thuộc hỗ trợ giao thức và client cụ thể.

## 14. Debug chuyển hướng trong Nginx

Các biểu hiện thường gặp:

| Hiện tượng | Khả năng | Bước kiểm tra |
| --- | --- | --- |
| API POST tới đích thành GET | Đã dùng 301/302 và client chọn đổi POST thành GET | Xem status 3xx trung gian, kiểm tra method tại backend |
| URL mới chỉ là thử nghiệm nhưng client cứ đi đến đó | 301/308 đã được cache | Kiểm tra cache client/CDN, Location và chính sách cache |
| Client không theo 307/308 | Client tắt auto-follow, không hỗ trợ hoặc body không thể phát lại | Đọc cấu hình HTTP library, response Location và lỗi client |
| Redirect lặp liên tục | HTTP↔HTTPS hoặc nhiều tầng redirect trái nhau | Dùng curl -v -L --max-redirs và xem chuỗi Location |
| URL bị mất query string | Return/rewrite tạo đích nhưng không mang phần query | Kiểm tra $request_uri, $is_args$args và URL được sinh |
| Client tới domain lạ | Dùng $host hoặc tham số đích chưa được kiểm tra | Kiểm tra Host và cấu hình Location |
| HTTP thành HTTPS nhưng token đã lộ trên chặng đầu | Client gửi thông tin nhạy cảm bằng HTTP ban đầu | Sửa URL ở nguồn, HTTPS/HSTS và chính sách bí mật |
| 404 sau redirect | Đích không tồn tại, route sai hoặc chuyển slash không đúng | Gọi trực tiếp URL trong Location, kiểm tra server_name/location/upstream |
| 502 sau redirect | Request mới tới đúng host nhưng backend đích lỗi | Kiểm tra access/error log, upstream và backend |
| API chạy khi gọi trực tiếp nhưng lỗi qua redirect | Body/method/header hoặc CORS thay đổi qua một hoặc nhiều hop | So sánh request đầu và request đến backend đích |

### 14.1. Xem response 3xx trước khi đi theo

~~~bash
curl -i http://127.0.0.1:8097/old-308
~~~

Quan sát **status** và **Location**. Lệnh curl này không tự theo redirect.

### 14.2. Xem cả chuỗi chuyển hướng

~~~bash
curl -v -L --max-redirs 10 https://shop.example.test/old-path
~~~

Đối chiếu từng response 3xx với URL kế tiếp. Nếu chuỗi có nhiều tầng (CDN, Nginx, backend), xác định tầng nào trả mã và Location nào. **-v** có thể ghi header nhạy cảm ra màn hình; khi chia sẻ log cần loại bỏ Authorization, cookie và dữ liệu cá nhân.

### 14.3. Ghi log thông tin định tuyến cần thiết

Ví dụ trong ngữ cảnh **http**:

~~~nginx
log_format redirect_trace
    '"$request" status=$status host="$host" '
    'request_uri="$request_uri" sent_location="$sent_http_location" '
    'upstream="$upstream_addr" upstream_status="$upstream_status"';

access_log /var/log/nginx/redirect-trace.log redirect_trace;
~~~

**$sent_http_location** là Location thực tế Nginx đã gửi trong response (nếu có); **$upstream_addr** có thể rỗng nếu Nginx tự return 3xx mà không gọi backend. Nếu backend trả 3xx qua proxy, xem thêm **$upstream_status**. Đây là điểm giúp phân biệt **redirect do Nginx tạo** với **redirect do backend tạo**.

Đối với thay đổi cấu hình, kiểm tra bằng **nginx -t** rồi **reload**, sau đó thử từ client với trạng thái cache phù hợp. Nginx có thể ghi redirect thành công nhưng client không theo do chính sách, hoặc backend đích vẫn trả lỗi: cần quan sát đầy đủ các chặng.

## 15. Bài tập chọn mã và thực hành

### Tình huống A — Chuyển bài viết sang URL mới

Đường dẫn **/articles/nginx-intro** sẽ được thay vĩnh viễn bằng **/guides/nginx-intro**, dùng cho trang HTML công khai. Đề xuất mã redirect, viết một location Nginx và giải thích ảnh hưởng của caching với người dùng đã truy cập URL cũ.

**Gợi ý:** **301**, vì URI nội dung GET thay đổi lâu dài. Cấu hình có thể dùng **location =** cùng **return 301** tới URL mới. Sau khi phát hành, việc hoàn tác có thể bị ảnh hưởng bởi cache redirect.

### Tình huống B — Giao diện dùng trang khuyến mãi tạm

Trong một tuần, URL **/promo** chuyển sang **/winter-sale**; sau tuần đó, /promo sẽ hiển thị nội dung cũ. Người dùng truy cập bằng GET. Bạn chọn mã nào? Vì sao không dùng 301 chỉ vì nó cũng hiện đúng trang?

**Gợi ý:** **302** thể hiện đích tạm thời. Với đích có thể thay đổi nhanh, cần xem chính sách cache phù hợp.

### Tình huống C — Chuyển tạm API nhập dữ liệu

Ứng dụng mobile gửi **POST /api/v1/import** với JSON lớn. Trong giai đoạn di chuyển server, endpoint mới **/api/v2/import** chỉ hoạt động tạm thời. Ứng dụng phải giữ POST và body. Chọn mã nào và cần thử những gì trong SDK?

**Gợi ý:** **307**. Ngoài phương thức, thử body stream có phát lại được không, xác thực có hợp lệ ở đích không và client có tự theo redirect hay không.

### Tình huống D — Di chuyển vĩnh viễn API đặt hàng

**POST /v1/orders** được thay lâu dài bằng **POST /v2/orders**. Client tự theo redirect và backend phải nhận nguyên phương thức cùng nội dung. Chọn mã nào? Nếu client mất kết nối sau khi backend xử lý nhưng trước khi nhận response, cơ chế nào ngăn đơn trùng?

**Gợi ý:** **308**; backend vẫn cần cơ chế **idempotency** và bảo vệ dữ liệu, vì redirect không xử lý vấn đề retry nghiệp vụ.

### Tình huống E — HTTPS và proxy phía trước

Client kết nối HTTPS tới CDN; CDN dùng HTTP nội bộ gọi Nginx. Tại Nginx có rule luôn redirect sang **https://shop.example.test$request_uri**. Người dùng thấy vòng lặp redirect.

Hãy vẽ đường đi qua CDN/Nginx và đề xuất nơi cần xử lý canonical HTTPS, cách nhận diện scheme bên ngoài qua proxy đáng tin cậy và lý do không nên tin một X-Forwarded-Proto tùy ý.

### Tình huống F — Thử bằng curl

Sử dụng lab phần 9, đoán phương thức cuối khi gửi POST tới bốn đường dẫn /old-301, /old-302, /old-307 và /old-308. Sau đó thử lần lượt bằng **curl -i -L -d**. Vì sao **-X POST** có thể làm kết quả kiểm thử gây hiểu nhầm?

### Câu hỏi tự kiểm tra

1. Hai chiều độc lập khi chọn trong bốn mã 301, 302, 307 và 308 là gì?
2. Mã nào thể hiện chuyển hướng lâu dài nhưng phải bảo toàn POST/body?
3. Mã nào phù hợp với chuyển hướng tạm của một API nhận PATCH?
4. Vì sao POST qua 301/302 có thể đến backend thành GET?
5. Redirect nào có thể bị cache và điều này ảnh hưởng rollback thế nào?
6. Phân biệt **return 301** với **rewrite ... last** và **proxy_pass**.
7. Hai cờ **permanent** và **redirect** trong rewrite tương ứng mã nào?
8. Tại sao không nên dùng **return 302 $arg_next** trực tiếp cho tham số do người dùng cung cấp?
9. 307/308 có bảo đảm Authorization/cookie được chuyển giữa các origin không?
10. Vì sao redirect HTTP sang HTTPS không tự bảo vệ body POST đã gửi trên kết nối HTTP ban đầu?
11. Khi curl báo 200 cuối cùng, làm sao biết trước đó đã có redirect và body/method có thể đã thay đổi?
12. Trong một hệ thống có CDN, cần kiểm tra gì nếu client mắc vòng lặp 301/308?

Khi cấu hình Nginx, hãy xác định trước **URL đích có thay thế lâu dài không** và **client có được đổi POST thành GET không**. Từ đó chọn **301 = lâu dài, có thể đổi POST; 302 = tạm thời, có thể đổi POST; 307 = tạm thời, giữ method; 308 = lâu dài, giữ method**. Sau khi khai báo return hoặc rewrite, luôn kiểm tra Location, chuỗi redirect, phương thức tại backend, khả năng caching và điểm TLS termination để việc chuyển URL không làm thay đổi ý nghĩa nghiệp vụ ngoài dự kiến.
