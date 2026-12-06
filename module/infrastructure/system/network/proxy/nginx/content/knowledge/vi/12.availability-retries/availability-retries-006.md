# Tính lũy đẳng của phương thức HTTP và rủi ro lặp tác vụ khi retry

## 1. Vấn đề: một lần bấm nút có thể tạo hai đơn hàng

Giả sử một người dùng nhấn **Thanh toán** trong ứng dụng:

~~~text
Client                  Nginx gateway                    Orders API
   │ POST /orders            │                                │
   ├────────────────────────>│───────────────────────────────>│
   │                         │                  Tạo đơn hàng #501
   │                         │                  Trừ tồn kho
   │                         │<──── response 201 ─────────────┤
   │                         X  Mất kết nối / không nhận được   │
   │                         │     phản hồi đầy đủ             │
   │  502 hoặc timeout       │                                │
   │<────────────────────────┤                                │
   │                         │                                │
   │  Thử lại POST /orders   │                                │
   ├────────────────────────>│───────────────────────────────>│
   │                         │                  Tạo đơn hàng #502
   │                         │                  Trừ tồn kho lần 2
   │                         │                                │
~~~

Request thứ nhất **có thể đã được xử lý thành công ở backend** dù client nhận 502/504, mất mạng hoặc không nhận được phản hồi. Nếu client hoặc tầng proxy thử lại một thao tác tạo đơn hàng mà không có cơ chế chống lặp, hệ thống có thể tạo hai đơn, trừ kho hai lần hoặc gửi hai lệnh thanh toán.

Ngược lại, một request **GET** thuần đọc dữ liệu thường có thể được thử lại khi lỗi kết nối nếu server thực sự chỉ đọc. Điểm khác biệt liên quan đến **tính lũy đẳng (idempotency)** của phương thức HTTP và cách ứng dụng thực thi nghiệp vụ.

Bài thuộc chương **Khả dụng và thử lại** của mô-đun **NETWORK_PROXY_NGINX**. Người học thực hành Nginx làm web server và reverse proxy với `server`, `location`, `upstream`, cân bằng tải, TLS/HTTPS; nội dung còn liên hệ cache, WebSocket, gRPC, kiểm soát truy cập, rate limit, logging và chẩn đoán lỗi ở backend.

**Sau bài này, người học có thể:**

1. Phân biệt phương thức HTTP **safe**, **idempotent** và **cacheable**.
2. Giải thích vì sao lặp PUT/DELETE thường khác lặp POST/PATCH, và tại sao response có thể khác dù thao tác lũy đẳng.
3. Đọc và cấu hình `proxy_next_upstream`, giới hạn số lần thử và điều kiện chuyển sang upstream khác.
4. Phân biệt lỗi **trước khi backend nhận request** với kết quả **không chắc chắn sau khi backend có thể đã commit**.
5. Thiết kế `Idempotency-Key` để ngăn lặp thao tác tạo đơn hàng hoặc thanh toán.
6. Kiểm thử retry, timeout, failover, body buffering, request ID và logging trên nhiều backend.

## 2. Ba thuộc tính HTTP dễ bị nhầm

### 2.1. Safe: yêu cầu không nhằm thay đổi trạng thái nghiệp vụ

Một phương thức được gọi là **safe** khi ngữ nghĩa yêu cầu của client về cơ bản là đọc/quan sát, không yêu cầu thay đổi trạng thái tài nguyên được mô tả. Ví dụ `GET /products/42` hoặc `HEAD /products/42`.

Server vẫn có thể ghi access log, tăng bộ đếm thống kê hoặc cập nhật metric khi xử lý GET. Những tác dụng phụ phục vụ vận hành không làm GET trở thành thao tác “ghi đơn hàng” theo chủ đích. Nhưng API nào dùng `GET /delete?id=42` để xóa dữ liệu thì **đã vi phạm ngữ nghĩa safe**; nó nguy hiểm vì cache, crawler, trình duyệt hoặc phần mềm giám sát có thể tự gửi GET.

Các phương thức được định nghĩa safe phổ biến là **GET, HEAD, OPTIONS và TRACE**. TRACE có cân nhắc bảo mật riêng, nhiều hệ thống không cung cấp/không bật TRACE; nó không cần thiết cho ứng dụng web thông thường.

### 2.2. Idempotent: làm lại cùng thao tác không làm tăng thêm tác động mong muốn

Một phương thức **idempotent** khi **tác động mong muốn đối với trạng thái server** của N request giống hệt nhau tương đương tác động của một request.

Nếu ký hiệu `f` là thao tác đối với trạng thái `S`, trực giác của idempotency là:

\[
f(f(S)) = f(S)
\]

Ví dụ:

~~~http
PUT /users/42/preferences HTTP/1.1
Content-Type: application/json

{"theme":"dark"}
~~~

Nếu server triển khai PUT đúng ngữ nghĩa thay thế/thiết lập một trạng thái xác định, gửi request này 5 lần vẫn khiến sở thích của người dùng cuối cùng là `theme=dark`. Đó là tính lũy đẳng của **tác động được yêu cầu**.

Ngược lại:

~~~http
POST /wallets/42/transactions HTTP/1.1
Content-Type: application/json

{"type":"debit","amount":100}
~~~

Nếu mỗi POST tạo một giao dịch trừ 100, gửi hai lần làm số dư giảm 200. Request này **không lũy đẳng theo cách triển khai thông thường**.

**Không nhầm với “response giống nhau”:** lần DELETE đầu có thể trả `204 No Content`, lần DELETE sau có thể trả `404 Not Found`, nhưng trạng thái tài nguyên sau cả hai vẫn là “đã bị xóa”. Idempotency không buộc status code hoặc response body của mọi lần gọi phải bằng nhau.

### 2.3. Cacheable là thuộc tính khác

Một số response GET/HEAD có thể được cache tùy header và chính sách. Có trường hợp POST response có ngữ nghĩa cacheable theo đặc tả nhưng không phải mọi proxy mặc định cache POST.

- **Safe** nói về yêu cầu không gây thay đổi trạng thái nghiệp vụ theo chủ đích.
- **Idempotent** nói về tác động của request lặp.
- **Cacheable** nói về khả năng tái sử dụng response theo quy tắc cache.

Không suy ra “có thể retry” chỉ vì response được cache, hoặc “idempotent” chỉ vì một URL đã có `Cache-Control`.

## 3. Bảng ngữ nghĩa các phương thức HTTP

| Phương thức | Safe theo ngữ nghĩa? | Idempotent theo ngữ nghĩa? | Ví dụ đúng | Cạm bẫy |
|---|---|---|---|---|
| **GET** | Có | Có | Đọc danh sách sản phẩm | Dùng GET để xóa hoặc ghi giao dịch |
| **HEAD** | Có | Có | Đọc metadata response mà không lấy body | Handler vô tình tạo dữ liệu |
| **OPTIONS** | Có | Có | Tìm phương thức/tùy chọn được hỗ trợ | Xử lý CORS không nhất quán |
| **TRACE** | Có | Có | Chẩn đoán khi được cho phép | Không nên bật khi không cần vì cân nhắc bảo mật |
| **PUT** | Không | Có | Thiết lập nội dung tài nguyên thành trạng thái xác định | Mỗi PUT lại cộng bộ đếm/gửi email như một giao dịch mới |
| **DELETE** | Không | Có | Đảm bảo tài nguyên không còn tồn tại | Mỗi DELETE lại tạo side effect độc lập |
| **POST** | Không | Không được bảo đảm | Tạo đơn hàng, thanh toán | Retry có thể tạo hai tác vụ |
| **PATCH** | Không | Không được bảo đảm | Thay đổi một phần tài nguyên | Lệnh tăng số lượng không lũy đẳng; thao tác gán có thể lũy đẳng |

Bảng mô tả **ngữ nghĩa tiêu chuẩn**, không phải lời hứa rằng mọi ứng dụng thực tế đều triển khai đúng. Một API viết sai vẫn có thể làm GET thay đổi nghiệp vụ hoặc làm PUT tạo bản ghi mới liên tục.

### 3.1. PUT: gửi lại trạng thái đích

~~~http
PUT /devices/15/config HTTP/1.1
Content-Type: application/json

{"enabled":true,"mode":"standard"}
~~~

Nếu PUT diễn đạt “đặt cấu hình thành đúng giá trị này”, request giống hệt lặp lại sẽ không bật/tắt nhiều lần. Trả `200` ở lần đầu, `204` ở lần sau vẫn có thể hợp lệ.

Tuy nhiên, nếu server diễn giải mỗi PUT là “tạo job cấu hình mới” và gọi một dịch vụ bên ngoài mỗi lần, tác dụng phụ nghiệp vụ đó có thể bị lặp. Lúc này hệ thống cần sửa thiết kế hoặc bổ sung deduplication, thay vì tin vào tên phương thức.

### 3.2. DELETE: trạng thái cuối cùng giống nhau

~~~http
DELETE /sessions/abc HTTP/1.1
~~~

Lần đầu xóa session, lần sau thấy session không tồn tại. Trạng thái cuối “session abc không còn tồn tại” là như nhau.

**Chú ý:** Nếu DELETE cũng tạo tác vụ tính phí, gửi email hoặc kích hoạt refund cho mỗi lần gọi, phần nghiệp vụ đó không tự lũy đẳng. Tính lũy đẳng phải được kiểm chứng theo các **hiệu ứng nghiệp vụ có ý nghĩa**, không chỉ theo việc có còn tài nguyên hay không.

### 3.3. POST: có thể được làm lũy đẳng ở tầng ứng dụng

POST không được bảo đảm idempotent theo ngữ nghĩa phương thức. Nhưng **một API POST cụ thể có thể được thiết kế để có hành vi lũy đẳng** bằng idempotency key hoặc định danh thao tác đã biết.

Ví dụ: hai POST tạo đơn hàng cùng `Idempotency-Key` và cùng payload có thể dẫn tới một đơn duy nhất, dù request HTTP đã được gửi hai lần. Điều này là **hợp đồng do ứng dụng cung cấp**, không phải bảo đảm tự có của Nginx hoặc phương thức POST.

### 3.4. PATCH: phụ thuộc phép biến đổi

Hai yêu cầu sau khác nhau:

~~~text
PATCH đặt stock = 20       → lặp nhiều lần, stock vẫn bằng 20
PATCH tăng stock thêm 5    → lặp hai lần, stock tăng 10
~~~

PATCH không được khai báo idempotent một cách tổng quát; một patch document cụ thể có thể lũy đẳng tùy loại thao tác. Với JSON Patch, `replace` một giá trị cố định có thể khác `add` vào một danh sách, còn `test` có thể dùng để kiểm tra điều kiện thay đổi.

## 4. Vì sao timeout không cho biết thao tác đã thất bại?

Xét hai timeline.

### 4.1. Lỗi trước khi backend nhận request

~~~text
Client     Nginx            Backend A           Backend B
   │          │                   │                   │
   │ GET      │                   │                   │
   ├─────────>│ TCP connect lỗi   X                   │
   │          │──────────────────>X                   │
   │          │ retry trước khi xử lý                  │
   │          ├──────────────────────────────────────>│
   │          │                    200                │
   │<─────────┴───────────────────────────────────────┤
~~~

Khi Nginx không thể mở kết nối tới A, request chưa đến ứng dụng A. Thử backend khác có thể giảm lỗi cho client mà không tạo tác dụng phụ ở A (giả sử không có hành vi khác trước kết nối).

### 4.2. Lỗi sau khi backend có thể đã commit

~~~text
Client        Nginx              Backend A
   │ POST       │                    │
   ├───────────>│───────────────────>│
   │            │                    ├─ ghi giao dịch
   │            │                    ├─ commit database
   │            │                    └─ gửi response 201
   │            │<── mất kết nối ────X
   │            │                    │
   │<── 502/504 │                    │
   │            │                    │
   │ POST lại   │                    │
   ├───────────>│───────────────────>│
   │            │                    └─ nguy cơ tạo lần 2
~~~

Client không nhận được response **không suy ra** backend chưa thực hiện nghiệp vụ. Lỗi 502/504, connection reset hoặc client timeout có thể để kết quả trong trạng thái **không xác định đối với client** (*ambiguous outcome*).

Đây là nguồn gốc của nhiều sự cố “khách bị tính tiền hai lần” hoặc “API trả lỗi nhưng đơn hàng vẫn tồn tại”.

### 4.3. Mã HTTP phản ánh điều gì?

| Mã/hiện tượng | Diễn giải thận trọng | Có nên tự retry? |
|---|---|---|
| `502 Bad Gateway` | Gateway nhận phản hồi không hợp lệ hoặc lỗi khi giao tiếp upstream | Tùy nguyên nhân, method và khả năng đã có side effect |
| `503 Service Unavailable` | Dịch vụ tạm không sẵn sàng | Có thể theo `Retry-After` và chính sách; kiểm tra idempotency |
| `504 Gateway Timeout` | Gateway không nhận phản hồi upstream kịp thời | Có thể backend vẫn xử lý hoặc đã commit |
| `429 Too Many Requests` | Đang bị giới hạn tần suất | Tôn trọng `Retry-After`/backoff; không retry tức thì hàng loạt |
| `408 Request Timeout` | Request không hoàn tất theo timeout phía server | Xác minh trạng thái và client behavior |
| `499` trong Nginx log | Client đóng trước khi server trả xong | Không phải HTTP response chính thức; backend có thể vẫn xử lý |
| Client báo timeout không có status | Không nhận response theo deadline của client | Không đủ thông tin để kết luận thao tác chưa chạy |
| `400/401/403/404` | Thường là lỗi request/quyền/tài nguyên | Không retry mù quáng, trừ trường hợp đặc biệt có cơ sở |

Ngay cả khi retry một request đọc dữ liệu, vẫn cần giới hạn thời gian/tần suất để không làm tình trạng backend quá tải trầm trọng hơn.

## 5. Retry ở Nginx: proxy_next_upstream

### 5.1. Khi nào Nginx thử một backend khác?

Trong HTTP reverse proxy, `proxy_next_upstream` xác định các tình huống Nginx có thể chuyển request tới upstream server kế tiếp. Ví dụ:

~~~nginx
upstream catalog_backend {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
}

server {
    listen 8080;
    server_name api.example.test;

    location /catalog/ {
        proxy_pass http://catalog_backend;

        proxy_connect_timeout 2s;
        proxy_read_timeout 15s;

        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 5s;
    }
}
~~~

Điều này cho phép Nginx **cân nhắc** thử backend khác trong một số trường hợp kết nối lỗi, timeout hoặc response code được liệt kê. Không có nghĩa Nginx **luôn** retry đúng hai lần: phải còn backend phù hợp, chưa hết giới hạn, chưa gửi response cho client và những điều kiện về request/method/body phải cho phép.

- `proxy_next_upstream error`: lỗi trong giao tiếp với upstream theo các pha được Nginx hỗ trợ.
- `timeout`: timeout trong những pha tương ứng.
- `http_502 http_503 http_504`: coi các response code này là điều kiện có thể chuyển sang upstream khác.
- `proxy_next_upstream_tries 2`: giới hạn tổng số lượt thử upstream tối đa theo chỉ thị.
- `proxy_next_upstream_timeout 5s`: giới hạn khoảng thời gian cho việc chuyển sang server kế tiếp; không phải deadline tổng end-to-end của client.
- `proxy_connect_timeout 2s`: giới hạn thời gian thiết lập kết nối tới upstream.

Trong cấu hình này `proxy_read_timeout 15s` vẫn áp dụng theo pha đọc; các giới hạn của client, LB và ứng dụng phải được xem cùng nhau.

### 5.2. Giá trị mặc định không đồng nghĩa mọi 5xx sẽ được retry

`proxy_next_upstream` có mặc định thường gặp là:

~~~nginx
proxy_next_upstream error timeout;
~~~

Nghĩa là một số lỗi kết nối/timeout có thể dẫn tới thử upstream khác; **không tự bao gồm mọi mã 500/502/503/504** chỉ vì response là 5xx. Muốn mở rộng theo HTTP status phải cấu hình cụ thể.

Một số tình huống như `error`, `timeout` và `invalid_header` được Nginx coi là lượt thử upstream thất bại theo quy tắc health/fail accounting; mã HTTP tùy chọn như 500/502/503/504/429 chỉ được tính theo quy tắc khi cấu hình tương ứng. `403` và `404` không được coi là “lượt thử không thành công” theo cơ chế chuyển server của chỉ thị này.

Cần phân biệt:
- **Chọn upstream khác** cho một request đang xử lý;
- **Đánh dấu server lỗi tạm thời** theo `max_fails`/`fail_timeout`;
- **Health check chủ động** trong một số sản phẩm/phiên bản;
- **Client tự gửi request mới** sau khi nhận 502/504.

Đó là các cơ chế khác nhau, có thể xảy ra liên tiếp.

### 5.3. Giới hạn cực kỳ quan trọng: response đã gửi cho client

Nginx chỉ có thể thử server kế tiếp nếu **chưa gửi gì cho client** trong response đang xử lý. Nếu backend đã gửi response header hoặc một phần body và Nginx đã chuyển tiếp dữ liệu cho client, không thể thu hồi chúng rồi thay bằng response mới từ một backend khác một cách trong suốt.

Điều này liên quan tới `proxy_buffering` ở **chiều response**, nhưng không nên suy ra rằng bật buffering sẽ luôn cho phép retry mọi lỗi. Các điều kiện trạng thái request, method và bytes đã gửi phải được xem riêng.

### 5.4. Phương thức không lũy đẳng bị hạn chế retry

Nginx có xử lý thận trọng với những method không được xem là idempotent, ví dụ **POST, PATCH, LOCK**. Các request loại này thông thường không được chuyển sang server kế tiếp **nếu request đã được gửi tới upstream**.

Chỉ thị có tham số:

~~~nginx
proxy_next_upstream error timeout non_idempotent;
~~~

cho phép nới điều kiện retry đối với những phương thức như vậy khi các điều kiện khác được đáp ứng. **Không bật `non_idempotent` tùy tiện** trên các endpoint tạo đơn hàng, thanh toán, chuyển tiền hoặc gửi email, vì một lần backend đã xử lý thành công nhưng bị lỗi khi trả response có thể trở thành thao tác thứ hai trên server khác.

Đồng thời, không nên khẳng định “POST tuyệt đối không bao giờ được thử lại” chỉ vì thiếu `non_idempotent`: nếu lỗi xảy ra **trước khi request được gửi tới upstream**, Nginx vẫn có thể thử kết nối server khác theo chính sách.

### 5.5. Request buffering cũng ảnh hưởng tới khả năng retry

Với upload POST lớn:

~~~nginx
proxy_request_buffering on;
~~~

Nginx có thể giữ body trước khi gửi upstream, có lợi cho một số tình huống retry khi chưa gửi body.

Ngược lại:

~~~nginx
proxy_request_buffering off;
~~~

giúp backend nhận body theo luồng, nhưng khi Nginx **đã bắt đầu gửi request body** tới một upstream, khả năng chuyển request cùng body sang upstream khác rất hạn chế. Không thể chỉ thêm `proxy_next_upstream http_502;` rồi mong Nginx replay các byte đã stream một cách an toàn.

**Nhớ:** buffering chỉ giải quyết khả năng lưu/truyền lại dữ liệu ở proxy; nó **không tạo ra idempotency cho nghiệp vụ backend**.

## 6. Cấu hình mẫu: retry thận trọng cho đọc dữ liệu, hạn chế retry tác vụ ghi

Giả sử cùng một ứng dụng có route đọc danh mục và route tạo thanh toán. Đây là **mẫu cấu hình định hướng chính sách**, cần đặt vào `http` của Nginx hiện có; địa chỉ backend chỉ minh họa:

~~~nginx
upstream app_backend {
    server 10.0.0.11:9000 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:9000 max_fails=2 fail_timeout=10s;
}

server {
    listen 8080;
    server_name api.example.test;

    access_log /var/log/nginx/api-access.log;

    # Endpoint đọc dữ liệu; cần chắc rằng ứng dụng thực sự chỉ đọc.
    location /catalog/ {
        proxy_pass http://app_backend;
        proxy_set_header Host app.internal.test;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 2s;
        proxy_read_timeout 10s;
        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 4s;
    }

    # Endpoint có side effect nhạy cảm.
    location = /payments {
        proxy_pass http://app_backend;
        proxy_set_header Host app.internal.test;
        proxy_set_header X-Request-ID $request_id;

        proxy_request_buffering on;
        proxy_connect_timeout 2s;
        proxy_read_timeout 20s;

        # Không tự chuyển cùng request sang server khác.
        proxy_next_upstream off;
    }

    location / {
        return 404;
    }
}
~~~

Mẫu này minh họa hai quyết định **khác nhau**:

- `/catalog/` ưu tiên khả dụng bằng cách thử backend khác trong những lỗi phù hợp. Dù đặt trong route đọc, nên bảo đảm server không dùng GET để tạo tác vụ ghi.
- `/payments` tránh retry tự động tại Nginx. Tuy nhiên nó **không ngăn client, SDK, CDN hoặc load balancer khác tự gửi lại request**. Ứng dụng thanh toán vẫn phải cung cấp cơ chế chống trùng nghiệp vụ.

`proxy_next_upstream off` đánh đổi bớt tính sẵn sàng trong một request lấy giảm khả năng proxy phát lại một thao tác nguy hiểm. Lựa chọn cuối cùng phụ thuộc hợp đồng API và yêu cầu nghiệp vụ, không phải quy tắc rằng mọi POST đều phải tắt mọi retry.

**Tách chính sách theo phương thức khi một route hỗ trợ cả đọc và ghi:** Nginx `location` khớp URI, không tự phân chia GET/POST thành hai đường nghiệp vụ. Nếu `/catalog/` cũng nhận POST tạo dữ liệu, đừng coi tất cả request dưới prefix đó là an toàn chỉ vì tên route gợi ý “catalog”. Cần chính sách theo API contract, hạn chế phương thức hoặc tách route phù hợp.

## 7. Retry không phải một quyết định duy nhất ở Nginx

Một request có thể bị retry ở **nhiều tầng**:

~~~text
Browser / mobile SDK (retry 3)
           │
           ▼
CDN / Load balancer (retry 2)
           │
           ▼
Nginx gateway (tries 2)
           │
           ▼
Application SDK gọi payment provider (retry 3)
~~~

Trong trường hợp xấu, các vòng retry lồng nhau có thể khuếch đại số lần gọi tới backend. Ví dụ ba tầng, mỗi tầng tối đa ba lượt thử có thể tạo tối đa **27 lượt thử** ở tầng sâu trong một chuỗi lỗi nếu cơ chế thực sự lồng như vậy. Đây là minh họa về *retry amplification*, không phải dự báo số lần chính xác của một cấu hình Nginx.

### 7.1. Vì sao retry quá nhiều làm dịch vụ kém khả dụng hơn?

Khi backend đang quá tải:

1. Request đầu timeout.
2. Client hoặc proxy retry ngay lập tức.
3. Backend nhận thêm request, dù request cũ có thể vẫn đang chạy.
4. Queue, connection pool và database càng quá tải.
5. Nhiều request mới timeout, tạo vòng retry khuếch đại.

Cách giảm:

- Giới hạn **số lần thử** và thời gian/ngân sách tổng.
- Ưu tiên retry ở **một tầng được quản trị rõ ràng** thay vì để mọi tầng tự retry tối đa.
- Dùng **exponential backoff và jitter** ở client/SDK phù hợp; `proxy_next_upstream` không phải thư viện backoff tổng quát có jitter.
- Tôn trọng `Retry-After` cho các response phù hợp, nhất là 429/503 theo hợp đồng dịch vụ.
- Cân nhắc circuit breaker, hạn chế đồng thời và load shedding ở tầng thích hợp.
- Đặt một deadline end-to-end: retry không nên vượt thời gian mà client còn cần kết quả.

### 7.2. Minh họa backoff có jitter

Một client nhận 503 ở thao tác **được phép retry** có thể dùng lịch ví dụ:

~~~text
Lần đầu:   gửi request ngay
Retry #1:  chờ ngẫu nhiên trong khoảng 0–0,5 giây
Retry #2:  chờ ngẫu nhiên trong khoảng 0–1,0 giây
Retry #3:  chờ ngẫu nhiên trong khoảng 0–2,0 giây
Dừng khi hết deadline hoặc số lần thử tối đa
~~~

Các khoảng thời gian chỉ minh họa; tham số thật cần điều chỉnh theo SLO, latency và hướng dẫn của upstream. Với POST có hiệu ứng ghi, chỉ dùng lịch retry sau khi backend hỗ trợ cơ chế idempotency và có cách xác minh kết quả.

## 8. Idempotency-Key: nền tảng chống lặp nghiệp vụ cho POST

### 8.1. Phần nào trong request xác định một thao tác duy nhất?

Client tạo **một khóa duy nhất cho một ý định nghiệp vụ**, ví dụ tạo một đơn hàng:

~~~http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: "order-2f6e1b3d-4a9c-4e02-8d5d-10c2f850be0c"

{"sku":"BK-42","quantity":1}
~~~

Nếu không nhận response, client **thử lại với cùng khóa và cùng payload**, không tạo khóa mới chỉ vì đây là attempt thứ hai.

~~~text
Logical operation: tạo một đơn với sku BK-42
         │
         ├─ Attempt 1  Idempotency-Key = K
         ├─ Attempt 2  Idempotency-Key = K
         └─ Attempt 3  Idempotency-Key = K

Kết quả mong muốn: tối đa một đơn hàng được commit cho K.
~~~

Header `Idempotency-Key` được nhiều API sử dụng nhưng hành vi cụ thể phải được **đặc tả trong API contract**: định dạng khóa, phạm vi, thời gian giữ, phản hồi khi trùng, việc xử lý payload khác nhau và lỗi khi tác vụ còn đang thực hiện.

Đừng dùng `X-Request-ID` do Nginx tự tạo cho mỗi request làm idempotency key. Mỗi lần client gửi lại sẽ có request ID mới, còn idempotency key phải **giữ nguyên qua các attempt của cùng thao tác logic**.

### 8.2. Phạm vi của key phải đủ chặt

Một key thường được gắn với:

- User/tenant hoặc chủ sở hữu đã được xác thực.
- Tên hành động/endpoint có side effect.
- Khóa `Idempotency-Key` client gửi.
- Dấu vân tay của nội dung yêu cầu (body và một số tham số liên quan).
- Thời hạn lưu hồ sơ idempotency theo hợp đồng.

Ví dụ khóa logic:

~~~text
(scope) = tenant=acme, operation=create_order
key     = 2f6e1b3d-4a9c-4e02-8d5d-10c2f850be0c
hash    = SHA-256(canonicalized relevant request)
~~~

Nếu cùng tenant, operation và key được dùng lại với **payload khác**, backend không nên âm thầm coi request mới là request cũ hoặc tạo thao tác khác. Có thể trả lỗi xung đột (chẳng hạn 409/422 theo hợp đồng) và yêu cầu client tạo key mới cho thao tác nghiệp vụ mới.

**Không dùng key như thông tin xác thực.** Một key không chứng minh người gửi có quyền truy cập đơn hàng. Quyền truy cập phải được xác minh từ principal/tenant hợp lệ.

### 8.3. Lưu trạng thái idempotency bền vững và nguyên tử

Một luồng xử lý tối giản:

~~~text
POST /orders (key=K, body=B)
         │
         ▼
Xác thực user/tenant và kiểm tra request
         │
         ▼
Tra cứu (tenant, operation, K)
         │
         ├── Chưa có ──> Giành quyền xử lý nguyên tử
         │                 │
         │                 ▼
         │              IN_PROGRESS
         │                 │
         │                 ▼
         │              Thực hiện nghiệp vụ
         │                 │
         │                 ▼
         │              COMMITTED + kết quả tham chiếu
         │                 │
         │                 └── Trả 201/200
         │
         ├── Đã COMMITTED, fingerprint khớp
         │                 └── Trả lại kết quả theo contract
         │
         ├── IN_PROGRESS
         │                 └── Đợi có kiểm soát hoặc báo retry sau
         │
         └── Fingerprint khác
                           └── Báo xung đột key/payload
~~~

Điểm quyết định là **khóa và tác động nghiệp vụ phải được phối hợp nguyên tử**. Không đủ nếu viết:

~~~text
if key not found:
    create_order()
    insert_key()
~~~

Hai request đồng thời có thể cùng thấy “chưa có key”, cùng tạo đơn rồi mới lưu key. Cần unique constraint/transaction/locking hoặc cơ chế kiểm soát đồng thời tương ứng tại data store. Bảng idempotency và bản ghi order có thể cần cập nhật trong cùng transaction database.

Nếu nghiệp vụ gọi **dịch vụ bên ngoài** như cổng thanh toán, transaction DB nội bộ không thể tự làm giao dịch với bên ngoài thành nguyên tử. Cần sử dụng idempotency support của payment provider, outbox/saga, transaction reference và quy trình reconciliation để tránh trừ tiền hai lần.

### 8.4. Phản hồi cho các lần gọi lặp

Một API có thể định nghĩa:

| Tình huống | Hành vi hợp lý |
|---|---|
| Key mới + payload hợp lệ | Tạo thao tác, trả 201/202 hoặc status thích hợp |
| Key cũ + payload giống + đã commit | Trả kết quả đã lưu hoặc tham chiếu đến thao tác ban đầu |
| Key cũ + payload khác | Lỗi xung đột/không hợp lệ theo API contract |
| Key cũ + thao tác đang chạy | 409/202 hoặc cơ chế chờ/status endpoint theo hợp đồng |
| Key hết hạn | Quy định rõ có thể xem như key mới; tránh rủi ro lặp không mong muốn |

Không có một mã HTTP duy nhất bắt buộc cho mọi triển khai idempotency key. Quan trọng là tài liệu API và hành vi client/backend nhất quán.

### 8.5. Key hết hạn và retry quá muộn

Nếu hệ thống chỉ lưu key 24 giờ, nhưng client gửi lại sau 48 giờ, backend có thể không còn biết thao tác cũ và tạo thao tác mới. Với nghiệp vụ tài chính, cần thời hạn giữ key và cơ chế xác minh kết quả đủ phù hợp, đôi khi cần tham chiếu giao dịch bền vững dài hạn.

Ngoài key, nên cung cấp endpoint tra cứu trạng thái theo **business operation ID** để client hỏi “đơn này đã tạo chưa?” thay vì gửi POST mù quáng sau timeout.

## 9. Một request ID không giống idempotency key hoặc trace ID

| Loại ID | Ai thường tạo? | Dùng để làm gì? | Giữ qua các attempt? |
|---|---|---|---|
| `X-Request-ID` | Edge Nginx/gateway hoặc ứng dụng | Nối log của một request | Thường khác nhau giữa những HTTP request riêng |
| `Idempotency-Key` | Client theo một thao tác logic | Chống side effect lặp | **Phải giữ nguyên** cho các attempt cùng thao tác |
| Trace ID | Instrumentation/tracer | Liên kết spans trong distributed tracing | Tùy cách client tiếp tục trace; không tự là khóa nghiệp vụ |
| Business operation ID | Ứng dụng | Tra cứu trạng thái đơn hàng/giao dịch | Thường bền vững lâu dài |

Ví dụ:

~~~text
operation ID = order-intent-882
idempotency key = K

attempt 1: request_id=R1, key=K, operation=882, timeout
attempt 2: request_id=R2, key=K, operation=882, 200 cached result

Backend: chỉ tạo order #501 một lần.
~~~

Nếu backend log chỉ request ID R1 nhưng không liên kết business operation, việc tra cứu theo R2 có thể không cho biết nguyên nhân ban đầu. Vì vậy structured logging nên ghi cả `request_id`, `idempotency_key` **dưới dạng hạn chế/đã kiểm soát**, business operation ID và trạng thái commit.

Tránh ghi nguyên key nếu nó có thể mang dữ liệu nhạy cảm hoặc bị lạm dụng; có thể log hash/phiên bản rút gọn theo chính sách bảo mật.

## 10. Client retry và server retry khác nhau

### 10.1. Client có thể gửi request mới sau khi nhận 502/504

Dù cấu hình Nginx `proxy_next_upstream off;`, client/mobile SDK vẫn có thể gửi lại:

~~~http
POST /payments HTTP/1.1
Idempotency-Key: "payment-K"
Content-Type: application/json

{"order_id":"501","amount":100}
~~~

Nếu client không có cơ chế key/tra cứu trạng thái, backend phải xử lý nguy cơ tạo tác vụ trùng. Tránh giả định “Nginx không retry thì không ai retry”.

### 10.2. Retry tự động của thư viện HTTP

Một số HTTP client mặc định chỉ retry các method được coi là idempotent và một số lỗi mạng, nhưng hành vi khác nhau giữa thư viện, phiên bản và tùy chọn. Khi viết client:

- Đọc chính sách retry của SDK, reverse proxy và CDN đang sử dụng.
- Không retry tự động những lỗi xác thực hoặc validation như 401/403/400.
- Với 429/503, tôn trọng `Retry-After` và retry budget.
- Với timeout sau khi gửi body, coi kết quả là **chưa rõ** cho đến khi có xác nhận từ server.
- Cùng một thao tác tạo dữ liệu phải giữ idempotency key và payload nhất quán.
- Khi client hủy request, backend có thể tiếp tục một phần; cần API xác minh trạng thái.

### 10.3. Retry ở một tầng không đảm bảo đúng một lần xử lý

Trong hệ thống phân tán, các tầng có thể mất gói, mất phản hồi hoặc crash sau khi commit. Chuyển từ **at-least-once attempts** sang **một tác động nghiệp vụ duy nhất** đòi hỏi deduplication, ràng buộc dữ liệu và quy trình xác nhận.

Không nên hứa “exactly-once network delivery” chỉ nhờ `Idempotency-Key` hoặc `proxy_next_upstream off`. Mục tiêu thực tiễn là **effectively-once business outcome** trong phạm vi và thời hạn mà API cam kết.

## 11. Logging và quan sát từng attempt upstream

### 11.1. Log format gợi ý cho lab

Đặt ở `http`:

~~~nginx
log_format retry_audit
    'rid=$request_id method=$request_method host=$host uri="$request_uri" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_ct="$upstream_connect_time" '
    'upstream_rt="$upstream_response_time" '
    'rt=$request_time';
~~~

Trong `server`/`location`:

~~~nginx
access_log /var/log/nginx/retry-audit.log retry_audit;
~~~

Đây là hai đoạn cấu hình đặt trong **ngữ cảnh phù hợp**, không thêm khối `http` lồng nhau. Không ghi raw request body, token hoặc thông tin thanh toán nhạy cảm vào access log.

### 11.2. Một request có thể tạo nhiều mục upstream trong log

Giả sử Nginx thử server A rồi B:

~~~text
rid=R1 method=GET status=200
upstream="10.0.0.11:9000, 10.0.0.12:9000"
upstream_status="502, 200"
upstream_rt="0.004, 0.021"
~~~

Các giá trị chỉ minh họa. Nginx có thể biểu diễn nhiều lượt thử/upstream bằng danh sách có dấu phẩy hoặc dấu phân cách khác tùy tình huống internal redirect/upstream groups.

**Một `status=200` cuối cùng không có nghĩa không có lần thử thất bại.** Khi điều tra retry, đọc `$upstream_addr` và `$upstream_status` cùng nhau; đối chiếu các backend log bằng request ID/correlation context để xem backend nào đã nhận và xử lý request.

### 11.3. Biến nào giúp chẩn đoán?

| Biến | Ý nghĩa | Lưu ý |
|---|---|---|
| `$request_id` | ID của HTTP request tại Nginx hiện tại | Mỗi client retry thường tạo request mới, ID mới |
| `$request_method` | GET/POST/PUT/DELETE... | Không tự chứng minh ứng dụng idempotent |
| `$upstream_addr` | Backend đã thử | Có thể chứa nhiều giá trị |
| `$upstream_status` | Status của từng upstream nếu có | Không phải mọi lỗi đều có HTTP response hợp lệ |
| `$upstream_connect_time` | Thời gian kết nối từng upstream | Không bằng thời gian xử lý nghiệp vụ |
| `$upstream_response_time` | Thời gian liên quan response từng upstream | Có thể phản ánh timeout/retry |
| `$request_time` | Tổng thời gian request ở Nginx | Có thể gồm thời gian chờ client |
| `$status` | Status cuối Nginx ghi | Client cancel có thể là 499 |

Với POST nhạy cảm, thêm event log nghiệp vụ: key được kiểm tra, có conflict hay không, order ID, thời điểm commit và phản hồi provider. Không chỉ dựa vào access log để kết luận không có side effect.

## 12. Kiểm thử bằng curl và môi trường staging

### 12.1. Kiểm tra đúng Nginx đang được cấu hình

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` xác nhận cú pháp và một số điều kiện file/tham chiếu; `nginx -T` in cấu hình đã đọc, giúp rà soát `proxy_next_upstream` và các `include`. Hai lệnh không thử failover hoặc chứng minh logic chống lặp của backend.

Sau khi rà soát, áp dụng theo cơ chế môi trường, ví dụ systemd:

~~~bash
sudo systemctl reload nginx
~~~

Với container/Kubernetes, cần test cấu hình trong đúng image và xác nhận config đã được triển khai tới replica; không suy ra production đang dùng cấu hình mới chỉ vì một lệnh `nginx -T` trên máy lab thành công.

### 12.2. Thử GET khi một upstream lỗi

Giả sử đã tạo **backend mô phỏng** A trả 502 cho `GET /catalog/items` và backend B trả 200; Nginx cấu hình retry `http_502`, tối đa hai lượt thử.

~~~bash
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/catalog/items
~~~

Kết quả có thể là 200 nếu Nginx thử B sau A. Vì upstream được chọn theo thuật toán cân bằng tải và tình trạng server, **không bảo đảm mọi lần gọi sẽ đi qua A trước**. Xem `$upstream_addr`/`$upstream_status` để xác nhận thực sự có retry, thay vì chỉ nhìn `200`.

### 12.3. Kiểm tra cùng Idempotency-Key cho hai POST

Đây là **phép thử backend staging** sau khi API có hỗ trợ idempotency; không dùng cổng thanh toán thật hoặc tạo giao dịch mất tiền:

~~~bash
curl -i -X POST \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: "test-order-001"' \
  -d '{"sku":"BK-42","quantity":1}' \
  http://127.0.0.1:8080/orders
~~~

Gửi lại **chính xác cùng request và cùng key**:

~~~bash
curl -i -X POST \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: "test-order-001"' \
  -d '{"sku":"BK-42","quantity":1}' \
  http://127.0.0.1:8080/orders
~~~

Kiểm tra database/trạng thái backend, không chỉ HTTP status: phải chỉ có **một đơn hàng nghiệp vụ** cho key đó trong phạm vi hợp đồng.

Sau đó giữ key nhưng đổi payload:

~~~bash
curl -i -X POST \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: "test-order-001"' \
  -d '{"sku":"BK-42","quantity":2}' \
  http://127.0.0.1:8080/orders
~~~

API cần phản hồi theo chính sách xung đột của mình, không tạo đơn khác bằng một key đã dùng với payload khác.

### 12.4. Thử hai request đồng thời

Hai POST cùng key đến gần như cùng lúc là phép thử quan trọng: nếu ứng dụng kiểm tra `key tồn tại` nhưng thiếu unique constraint/transaction, cả hai có thể cùng đi vào phần tạo đơn.

Trên staging, dùng công cụ kiểm thử concurrency hoặc hai client đồng thời gửi cùng key. Quan sát trạng thái `IN_PROGRESS`, unique key, số transaction được commit và việc trả kết quả cho request đến sau. Không gửi thử loại này tới hệ thống giao dịch thật nếu không có dữ liệu/thao tác mô phỏng được phép.

### 12.5. Thử trường hợp commit xong nhưng response bị mất

Kịch bản có giá trị nhất để chứng minh chống lặp:

1. Backend nhận POST và **commit** đơn hàng.
2. Backend hoặc kết nối lỗi **trước khi client nhận response**.
3. Client tưởng request thất bại và gửi lại cùng key.
4. Backend phát hiện key cũ, trả trạng thái/kết quả phù hợp thay vì tạo đơn thứ hai.

Muốn mô phỏng cần công cụ test/backend fixture có kiểm soát, không chỉ `curl` đơn thuần. Sau thử nghiệm, đối chiếu database, event log, provider call và response của client.

## 13. Rủi ro khi upload lớn hoặc stream request body

Một POST upload có thể gửi hàng trăm MiB hoặc vài GiB:

~~~nginx
location /upload/ {
    proxy_pass http://upload_backend;
    proxy_request_buffering off;
    proxy_next_upstream error timeout;
}
~~~

Với `proxy_request_buffering off`, Nginx chuyển body dần khi client gửi. Nếu backend A đã nhận một phần byte, Nginx không có bảo đảm có thể gửi lại toàn bộ body sang B. Ngay cả khi client có thể retry cả request, backend A có thể đã ghi file tạm.

Thiết kế upload cần:

- Upload session ID và quyền sở hữu phiên.
- Multipart/resumable upload và checksum từng part.
- Một commit/finalize step lũy đẳng.
- Cleanup phần file dở dang; TTL và quota lưu tạm.
- Trạng thái để client hỏi đã nhận được bao nhiêu byte hoặc đã commit chưa.

**Đừng nhầm request retry với upload resume:** retry request nguyên khối là phát lại thao tác; resume chỉ gửi phần còn thiếu theo giao thức được thỏa thuận.

## 14. Quan hệ với cache, rate limit, TLS, WebSocket và gRPC

### 14.1. Cache không chứng minh idempotency

GET thường có thể cache, nhưng một backend GET thực hiện ghi nghiệp vụ vẫn nguy hiểm dù response được cache. Cache có thể che số lần backend được gọi, khiến test bề mặt khó nhìn thấy side effect.

Không đưa `Idempotency-Key` vào cache key công khai một cách máy móc; khóa tạo mỗi thao tác có thể làm giảm cache hit hoặc vô tình trộn dữ liệu nếu cache không tách user/authorization. Cơ chế chống lặp POST thường nằm ở application/data store, không phải proxy cache response thông thường.

### 14.2. Rate limit và Retry-After

Khi backend trả `429` hoặc `503`, retry ngay từ hàng nghìn client có thể làm tăng nghẽn. Cần tôn trọng `Retry-After`, giới hạn số attempt và jitter. `limit_req` tại Nginx có thể giảm tải theo khóa, nhưng cũng có thể khiến những attempt retry từ một client chạm giới hạn sớm.

### 14.3. TLS và lỗi kết nối

Một handshake TLS tới upstream thất bại có thể ngăn request HTTP đến backend. Tuy nhiên một lỗi đọc TLS hoặc reset kết nối **sau khi gửi request** lại có thể xảy ra khi backend đã xử lý.

Đừng gom mọi “TLS error” vào nhóm an toàn để retry. Phân biệt connect/handshake trước HTTP request với lỗi sau khi body đã gửi, và kiểm tra SNI, certificate, `proxy_ssl_verify`, timeout cùng trạng thái xử lý ở backend.

### 14.4. WebSocket

WebSocket bắt đầu bằng HTTP handshake rồi trở thành kênh giao tiếp hai chiều. Việc “retry” kết nối WebSocket **không tự phát lại an toàn các message đã gửi**. Nếu client reconnect và gửi lại lệnh tạo đơn trong message, hệ thống vẫn cần message/operation ID, deduplication và ack protocol ở tầng ứng dụng.

### 14.5. gRPC

gRPC có status, deadline và cơ chế retry riêng; Nginx dùng module `grpc_pass` với chỉ thị tương ứng, không áp dụng `proxy_next_upstream` của HTTP proxy module như một công thức chung. Cần xem **gRPC retry policy, method idempotency và streaming semantics** của service; một gRPC method tạo giao dịch vẫn có thể bị thực thi hai lần nếu request được replay ở tầng khác.

## 15. Lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Dùng GET để xóa dữ liệu | Crawler/prefetch/retry có thể kích hoạt tác vụ | Dùng method phù hợp, xác thực và CSRF protection |
| Cho rằng POST không bao giờ bị gửi lại | Client/SDK/CDN vẫn có thể retry | Dùng idempotency key + dedup phía server |
| Bật `non_idempotent` cho mọi route | Có thể phát lại POST/PATCH đã tạo side effect | Chỉ dùng khi API thật sự chống lặp |
| Cho rằng 504 nghĩa là backend chưa commit | Có thể tạo thanh toán hai lần khi retry | Truy vấn trạng thái hoặc retry cùng key |
| Tạo key mới mỗi attempt | Backend coi là thao tác mới | Giữ nguyên key theo một ý định nghiệp vụ |
| Chỉ cache response, không có transaction/unique constraint | Hai POST đồng thời vẫn tạo hai bản ghi | Khóa nguyên tử và lưu trạng thái bền vững |
| Dùng `$request_id` làm idempotency key | Mỗi HTTP retry có request ID khác | Tách request ID và operation key |
| Retry nhiều tầng không giới hạn | Tăng tải khi backend đang quá tải | Retry budget, backoff/jitter, một tầng điều phối |
| Không giới hạn tổng deadline | Client đã bỏ đi nhưng retry vẫn kéo dài | Giới hạn số lần/thời gian thử |
| Retry POST upload đã stream body | Tệp dở dang hoặc trùng | Session, checksum, resumable upload |
| Coi response giống nhau là định nghĩa idempotency | Bỏ sót side effect nghiệp vụ | Kiểm tra trạng thái và tác động thực |
| Chỉ đọc `$status` cuối cùng | Che mất upstream attempt thất bại | Ghi `$upstream_addr`/`$upstream_status` |
| Chỉ thử trên một backend khỏe | Không thấy failover/duplicate | Dùng staging tạo lỗi trước/sau commit |
| TTL idempotency quá ngắn | Retry muộn có thể tạo tác vụ mới | Xác định retention và endpoint tra cứu |

## 16. Bài tập áp dụng và đáp án gợi ý

### Bài 1 — GET tạo tác vụ?

Endpoint `GET /send-invoice?id=42` vừa trả thông tin vừa gửi email hóa đơn mỗi lần được gọi. Client HTTP tự retry GET sau timeout.

**Hỏi:** Đây có phải GET safe/idempotent đúng ngữ nghĩa không?

**Gợi ý:** Không nếu mỗi lần GET đều chủ động gửi thêm email. Chuyển việc tạo/gửi email sang thao tác được thiết kế riêng, có xác thực và idempotency key; GET chỉ đọc trạng thái.

### Bài 2 — DELETE trả 204 rồi 404

Lần đầu `DELETE /files/7` trả 204; lần thứ hai trả 404 vì file đã mất.

**Hỏi:** Hai response khác nhau có chứng minh DELETE không lũy đẳng?

**Gợi ý:** Không. Trạng thái đích “file 7 không tồn tại” vẫn giống nhau. Cần kiểm tra các side effect khác có bị lặp không.

### Bài 3 — PUT và side effect phụ

`PUT /users/7/preferences` đặt `theme=dark` nhưng mỗi lần gọi lại cộng một “lần thay đổi” vào hóa đơn.

**Hỏi:** Hệ thống đã thực thi lũy đẳng về mặt nghiệp vụ chưa?

**Gợi ý:** Chưa, vì side effect tăng hóa đơn mỗi request. Cần thiết kế lại nghiệp vụ/dedup; không đủ để chỉ nói PUT vốn idempotent.

### Bài 4 — Nginx thử hai upstream

Một GET tới `/catalog/items` có log:

~~~text
upstream_addr="10.0.0.11:9000, 10.0.0.12:9000"
upstream_status="502, 200"
status=200
~~~

**Hỏi:** Có retry không và client thấy gì?

**Gợi ý:** Có hai lần thử upstream trong ví dụ. Lần đầu 502, lần sau 200, Nginx cuối cùng trả 200. Phải xem log nhiều attempt, không chỉ status cuối.

### Bài 5 — Timeout sau commit

POST tạo order đã commit ở backend, nhưng phản hồi bị mất. Client nhận timeout.

**Hỏi:** Có nên gửi POST với key hoàn toàn mới?

**Gợi ý:** Không nếu đó vẫn là cùng ý định tạo đơn. Kiểm tra operation status hoặc retry với **cùng** idempotency key và payload theo hợp đồng, để tránh tạo đơn thứ hai.

### Bài 6 — Hai POST đồng thời cùng key

Hai request cùng tenant, key và payload được gửi gần như cùng thời điểm. Backend chỉ làm `SELECT key` rồi `INSERT order`.

**Hỏi:** Rủi ro ở đâu?

**Gợi ý:** Race condition giữa kiểm tra key và tạo đơn. Cần unique constraint/transaction/locking và lưu trạng thái xử lý nguyên tử.

### Bài 7 — non_idempotent

Một vận hành viên thêm:

~~~nginx
proxy_next_upstream error timeout http_502 non_idempotent;
~~~

vào reverse proxy trước endpoint thanh toán chưa có idempotency key.

**Hỏi:** Có hợp lý không?

**Gợi ý:** Rủi ro phát lại request sau khi backend đã nhận, gây trùng giao dịch. Không bật khi thiếu cơ chế dedup và hợp đồng retry rõ ràng.

### Bài 8 — Retry amplification

Ba tầng, mỗi tầng cho tối đa ba attempt cho cùng một thao tác khi timeout.

**Hỏi:** Vì sao có thể khiến outage kéo dài?

**Gợi ý:** Các retry lồng nhau làm tăng request xuống backend, trong ví dụ lý thuyết có thể tới 27 lần thử sâu. Đặt retry budget, deadline, backoff/jitter và thống nhất tầng thực hiện retry.

### Bài 9 — POST upload streaming

Nginx đã gửi 80% body của một file tới backend A thì A chết; backend B còn khỏe.

**Hỏi:** Có thể tự retry y hệt request trên B không?

**Gợi ý:** Không được giả định. Tác vụ có thể đã ghi phần file tại A, body không thể tùy ý replay. Cần resumable upload, checksum, session, cleanup và endpoint kiểm tra trạng thái.

### Bài 10 — Thiết kế checklist trước triển khai

Một API `POST /payments` chạy sau CDN, Nginx và hai backend, dùng provider thanh toán bên ngoài.

**Yêu cầu:** Nêu tối thiểu tám tình huống cần thử.

**Gợi ý:** Request mới; retry cùng key/payload; trùng key nhưng payload khác; hai request đồng thời; timeout trước connect; timeout sau commit DB; provider commit nhưng app crash; CDN/client retry; key hết hạn; backend A hỏng khi đang xử lý; database mất kết nối; logger ghi đúng operation ID; không rò dữ liệu nhạy cảm; backoff và quota phù hợp. Đối chiếu **số giao dịch provider thật** chứ không chỉ status HTTP.

## 17. Tổng kết

1. **Safe** nghĩa là client không yêu cầu thay đổi trạng thái; **idempotent** nghĩa là lặp cùng thao tác không làm tăng thêm tác động mong muốn; **cacheable** là một thuộc tính khác.
2. GET/HEAD/OPTIONS/TRACE có ngữ nghĩa safe và idempotent; PUT/DELETE idempotent nhưng không safe; POST/PATCH không có bảo đảm lũy đẳng theo phương thức.
3. **Idempotency không yêu cầu response giống nhau.** DELETE có thể trả 204 rồi 404 nhưng trạng thái cuối vẫn như nhau.
4. **502/504/timeout không chứng minh backend chưa commit**. Retry mù quáng POST có thể tạo hai đơn hoặc hai giao dịch.
5. **`proxy_next_upstream`** quy định điều kiện thử backend khác; giới hạn bởi thời điểm gửi request/body, trạng thái response, method, tries và timeout. `non_idempotent` là lựa chọn rủi ro nếu backend chưa chống lặp.
6. **`Idempotency-Key`** cần được tạo theo một ý định nghiệp vụ và giữ nguyên qua các attempt, với dedup bền vững, atomicity, fingerprint và thời hạn lưu phù hợp.
7. **`X-Request-ID`, trace ID và Idempotency-Key khác nhau.** Request ID để nối log; key để chống trùng side effect.
8. **Retry phải có budget và backoff**; nhiều tầng retry đồng thời có thể làm backend quá tải hơn.
9. **Kiểm chứng bằng staging:** lỗi trước/sau commit, concurrency, retry HTTP, upload streaming, log upstream nhiều lượt thử và trạng thái nghiệp vụ cuối cùng.

Chính sách retry tốt không nhằm gửi request càng nhiều càng tốt mà nhằm **nâng khả dụng trong giới hạn an toàn của nghiệp vụ**. Nginx có thể thử backend khác, nhưng chỉ ứng dụng và các phụ thuộc có cơ chế lưu trạng thái/idempotency rõ ràng mới bảo đảm rằng lỗi mạng hoặc retry không biến một hành động của người dùng thành nhiều tác động không mong muốn.
