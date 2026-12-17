# TLS, reverse proxy và thông tin yêu cầu được chuyển tiếp

> **Trọng tâm bài học:** Xác định chặng nào dùng TLS và cách reverse proxy chuyển ngữ cảnh HTTPS, hostname, địa chỉ máy khách đến ứng dụng Python. **Nguyên tắc cốt lõi:** Chỉ diễn giải thông tin chuyển tiếp khi nguồn kết nối, quy tắc tạo từng header và cấu hình máy chủ/middleware khớp cùng một hợp đồng tin cậy; header không tự chứng minh nguồn gốc hay trạng thái mã hóa của kết nối.

## Mục tiêu học tập

- Phân biệt kết nối TLS công khai với kết nối proxy–backend và nêu bằng chứng kiểm tra cho từng chặng.
- Thiết kế hợp đồng chuyển tiếp scheme, host và địa chỉ máy khách cho một reverse proxy xác định.
- Cấu hình Nginx và Werkzeug ProxyFix nhất quán với backend WSGI chỉ bind loopback.
- Chẩn đoán URL sai, chuyển hướng lặp, IP log sai và tiền tố đường dẫn sai từ ranh giới cấu hình liên quan.
- Kiểm chứng ngữ cảnh yêu cầu bằng fixture trong bộ nhớ và kiểm tra HTTPS hợp lệ mà không mô phỏng khai thác.

Một ứng dụng Python có thể nhận HTTP qua socket nội bộ nhưng vẫn phục vụ người dùng bằng HTTPS. Điều này xảy ra khi một reverse proxy đứng trước máy chủ WSGI hoặc ASGI và kết thúc kết nối TLS. Nếu ứng dụng chỉ nhìn kết nối nội bộ, nó có thể tạo URL sai giao thức, chuyển hướng lặp hoặc ghi nhầm địa chỉ máy khách. Nếu ứng dụng tin mọi header chuyển tiếp, nó lại có thể dùng thông tin do bên không đáng tin cung cấp.

Bài học này giải quyết đồng thời hai yêu cầu: bảo vệ đường truyền và khôi phục đúng ngữ cảnh yêu cầu tại ứng dụng. Mục tiêu không phải là bật một tùy chọn “tin proxy”, mà là xác định chính xác proxy nào được tin, proxy đó tạo dữ liệu nào và ứng dụng được phép diễn giải dữ liệu ấy ra sao.

## 1. Vẽ đường đi của yêu cầu trước khi cấu hình

Xét một ứng dụng quản lý công việc có địa chỉ công khai là `https://app.example.test`. Miền `.test` dành cho ví dụ và môi trường thử nghiệm; triển khai thực tế cần thay bằng miền do đơn vị vận hành kiểm soát cùng chứng thư phù hợp.

```mermaid
flowchart TD
    C["Trình duyệt"] -->|"HTTPS tới app.example.test:443"| N["Nginx kết thúc TLS"]
    N --> H["Nginx tạo header canonical"]
    H -->|"HTTP tới 127.0.0.1:8000"| S["Máy chủ WSGI hoặc ASGI"]
    S --> M["Lớp được giao khôi phục ngữ cảnh"]
    M --> A["Ứng dụng Python đọc scheme, host và client"]
```

Có hai kết nối khác nhau, không phải một kết nối HTTPS chạy xuyên suốt:

- Trình duyệt thiết lập TLS với Nginx, xác minh chứng thư của Nginx và gửi HTTP bên trong kết nối đã mã hóa.
- Nginx đọc yêu cầu, áp dụng chính sách định tuyến rồi mở kết nối mới đến máy chủ Python.

Trong mô hình này, máy chủ Python quan sát trực tiếp peer là `127.0.0.1` và giao thức của kết nối nội bộ là HTTP. Thông tin “người dùng đã truy cập HTTPS” phải được proxy truyền thêm theo một hợp đồng rõ ràng.

### Reverse proxy làm gì, không làm gì?

Reverse proxy nhận yêu cầu thay cho một hay nhiều dịch vụ phía sau. Nó có thể quản lý TLS, giới hạn kích thước yêu cầu, phân phối tải, phục vụ tài nguyên tĩnh và chuẩn hóa header trước khi chuyển tiếp. Máy chủ WSGI hoặc ASGI vẫn chịu trách nhiệm giao tiếp với ứng dụng Python theo giao diện tương ứng.

Không dùng development server của framework làm máy chủ Internet chỉ vì phía trước đã có Nginx. Proxy không thay thế quản lý tiến trình, kiểm thử, xác thực, phân quyền hay xử lý lỗi của ứng dụng.

### Hai loại danh tính phải tách biệt

| Câu hỏi | Dữ liệu phù hợp | Ý nghĩa |
|---|---|---|
| Ai vừa kết nối trực tiếp với máy chủ Python? | Địa chỉ peer của kết nối nội bộ | Dùng để kiểm tra có phải proxy được phép không |
| Yêu cầu ban đầu đến từ địa chỉ nào? | Địa chỉ máy khách sau khi xử lý chuỗi proxy đáng tin | Phục vụ quan sát, giới hạn lưu lượng theo chính sách |
| Người dùng đang đăng nhập là ai? | Phiên, token và dữ liệu xác thực đã kiểm tra | Dùng cho xác thực, phân quyền nghiệp vụ |

Địa chỉ IP chuyển tiếp không phải danh tính tài khoản. Nhiều người có thể dùng chung IP qua NAT; một người có thể đổi IP giữa các yêu cầu.

## 2. TLS bảo vệ từng chặng, không tự bảo vệ toàn bộ hệ thống

TLS cung cấp tính bí mật, tính toàn vẹn của dữ liệu trên kết nối và xác thực máy chủ khi máy khách kiểm tra chứng thư đúng cách. HTTPS là HTTP chạy qua TLS. Việc nhìn thấy một header có giá trị `https` không chứng minh kết nối hiện tại được mã hóa.

### 2.1. Chứng thư, tên máy chủ và vòng đời vận hành

Một cấu hình HTTPS cần bảo đảm:

1. Chứng thư có tên phù hợp với hostname mà máy khách truy cập, còn hiệu lực và có chuỗi chứng thực được máy khách tin cậy.
2. Private key được giới hạn quyền đọc cho tiến trình cần dùng, không đưa vào kho mã hay log.
3. Có cơ chế gia hạn, nạp lại chứng thư sau gia hạn và cảnh báo trước khi hết hạn.
4. Chỉ bật các phiên bản TLS phù hợp với chính sách hiện hành; cấu hình hiện đại thường dùng TLS 1.2 và TLS 1.3.
5. Kiểm tra HTTPS từ phía máy khách, không chỉ kiểm tra rằng tiến trình proxy đã khởi động.

Trong môi trường thử nghiệm, có thể dùng CA nội bộ được cài đặt rõ ràng vào kho tin cậy của máy khách kiểm thử. Không biến việc bỏ kiểm tra chứng thư thành cách vận hành thường xuyên.

SNI và `Host` liên quan đến hostname nhưng nằm ở hai lớp khác nhau: SNI giúp chọn cấu hình TLS/chứng thư trong quá trình bắt tay; `Host` hoặc authority của yêu cầu HTTP phục vụ định tuyến ở lớp HTTP. Cấu hình virtual host cần xử lý tên không được phép ở cả ranh giới phù hợp, thay vì cho mọi tên rơi vào ứng dụng mặc định.

### 2.2. Chọn nơi kết thúc TLS

| Mô hình | Đặc điểm | Điểm cần kiểm soát |
|---|---|---|
| TLS kết thúc tại proxy, HTTP qua loopback | Đơn giản khi proxy và ứng dụng cùng máy | Backend chỉ bind loopback; quyền truy cập máy chủ phải được kiểm soát |
| TLS kết thúc tại proxy, TLS mới đến backend | Hai chặng TLS độc lập | Proxy phải xác minh CA và tên chứng thư của backend |
| TLS đi xuyên đến backend | Backend tự kết thúc TLS | Proxy ở lớp truyền tải không sửa được header HTTP bên trong kết nối |

HTTP qua loopback trong ví dụ không đồng nghĩa HTTP qua mạng nội bộ luôn đủ an toàn. Khi backend ở máy khác, mạng dùng chung hoặc chính sách yêu cầu mã hóa nội bộ, cần đánh giá chặng proxy–backend như một kết nối độc lập. “Cùng VPC” hay “địa chỉ private” không tự tạo ra TLS hoặc quyền tin cậy header.

Nếu dùng HTTPS từ Nginx đến backend, cần cấu hình tên dùng để xác minh chứng thư, CA được tin và việc gửi SNI khi cần. Không chỉ đổi `http://` thành `https://` rồi coi như đã xác thực backend. Nếu dùng mTLS, backend còn xác minh chứng thư của proxy để giới hạn bên được kết nối; việc cấp và thu hồi chứng thư cũng trở thành một phần vận hành.

### 2.3. Chuyển HTTP sang HTTPS, HSTS và cookie

Ba cơ chế này bổ sung cho nhau nhưng không thay thế nhau:

- **Chuyển hướng HTTP sang HTTPS:** đưa yêu cầu sang URL HTTPS. Đích chuyển hướng nên dùng hostname công khai đã xác định, không ghép một hostname tùy ý từ yêu cầu chưa được kiểm tra.
- **HSTS:** sau khi nhận chính sách qua HTTPS hợp lệ, trình duyệt ghi nhớ rằng hostname phải dùng HTTPS. HSTS không sửa chứng thư sai và không bảo vệ lần truy cập HTTP đầu tiên khi trình duyệt chưa có chính sách phù hợp.
- **Cookie `Secure`:** chỉ cho trình duyệt gửi cookie qua kết nối được xem là an toàn. `HttpOnly` và `SameSite` giải quyết các khía cạnh khác; cần cấu hình riêng theo chức năng ứng dụng.

Chỉ bật HSTS khi HTTPS đã vận hành ổn định. Có thể triển khai với `max-age` ngắn rồi tăng dần. Không thêm `includeSubDomains` hoặc đăng ký preload nếu chưa bảo đảm toàn bộ phạm vi tên miền liên quan đều đáp ứng yêu cầu, vì chính sách có thể ảnh hưởng lâu dài đến những dịch vụ khác.

## 3. Những thông tin cần được chuyển tiếp

Các tên phổ biến gồm họ header chuẩn `Forwarded` và họ `X-Forwarded-*`. Chúng biểu diễn ngữ cảnh yêu cầu ban đầu, không phải bằng chứng tự xác thực.

| Thông tin | Biểu diễn thường gặp | Ứng dụng dùng để làm gì? |
|---|---|---|
| Giao thức bên ngoài | `Forwarded: proto=https`, `X-Forwarded-Proto` | Tạo URL tuyệt đối, nhận biết yêu cầu HTTPS |
| Hostname bên ngoài | `Forwarded: host=app.example.test`, `X-Forwarded-Host`, hoặc `Host` được proxy đặt lại | Tạo liên kết, chuyển hướng, định tuyến tenant nếu được thiết kế |
| Địa chỉ máy khách | `Forwarded: for=192.0.2.45`, `X-Forwarded-For` | Log, phân tích và các chính sách phụ thuộc IP |
| Cổng bên ngoài | Trong authority hoặc `X-Forwarded-Port` | Tạo URL đúng khi không dùng cổng mặc định |
| Tiền tố đường dẫn | `X-Forwarded-Prefix` theo quy ước hệ thống | Nhận biết ứng dụng được gắn dưới một đường dẫn con |

Ví dụ một bộ header hợp lệ do proxy trong mô hình một chặng tạo ra:

```http
Host: app.example.test
X-Forwarded-Host: app.example.test
X-Forwarded-Proto: https
X-Forwarded-For: 192.0.2.45
```

Địa chỉ `192.0.2.45` thuộc dải dùng cho tài liệu. Trong cấu hình thực, proxy lấy địa chỉ này từ kết nối mà nó trực tiếp quan sát, không lấy nguyên văn một header do máy khách cung cấp.

### Đừng tự viết bộ phân tích chuỗi header

`Forwarded` có cú pháp cho nhiều phần tử, giá trị được trích dẫn, địa chỉ IPv6 và các định danh không phải IP thông thường. `X-Forwarded-For` cũng có thể chứa danh sách nhiều địa chỉ. Không dùng thao tác tách chuỗi sơ sài rồi mặc định phần tử đầu tiên là địa chỉ đáng tin.

Lựa chọn một họ header làm nguồn chuẩn và cấu hình proxy, máy chủ, middleware thống nhất với lựa chọn đó. Nếu proxy dùng `X-Forwarded-*`, không để một middleware khác ưu tiên `Forwarded` còn sót lại từ đầu vào. Tương tự, không suy luận rằng framework sẽ tự hiểu mọi biến thể chỉ vì tên header trông tương đương.

### Ngữ cảnh được khôi phục tại WSGI và ASGI

Với WSGI, middleware thường điều chỉnh các giá trị như `wsgi.url_scheme`, `HTTP_HOST`, `REMOTE_ADDR` hoặc `SCRIPT_NAME`. Với ASGI, máy chủ hay middleware có thể điều chỉnh `scope['scheme']`, `scope['client']` hoặc ngữ cảnh đường dẫn, tùy triển khai.

Ứng dụng đọc API yêu cầu của framework sau khi lớp tin cậy đã chuẩn hóa ngữ cảnh. Không rải thao tác đọc trực tiếp `X-Forwarded-For` ở từng endpoint, vì các endpoint rất dễ áp dụng quy tắc khác nhau.

## 4. Hợp đồng tin cậy giữa proxy và ứng dụng

Một thiết kế có thể được mô tả bằng bốn cam kết:

1. **Chỉ các proxy được phép mới kết nối đến cổng backend.** Dùng bind loopback, Unix socket hoặc chính sách mạng phù hợp. Trong container, cần xét cả việc publish cổng ra host và các workload khác cùng mạng.
2. **Proxy đầu tiên thuộc miền tin cậy làm sạch dữ liệu chuyển tiếp từ bên ngoài.** Nó tạo hoặc chuẩn hóa đúng những header mà hệ thống chọn dùng.
3. **Mỗi proxy bên trong chỉ nhận dữ liệu đã được chuẩn hóa từ peer được phép.** Nếu có đường truy cập khác, phải có chính sách riêng, không được giả định cùng một chuỗi.
4. **Ứng dụng chỉ tin đúng dữ liệu do chuỗi đó tạo ra.** Số chặng, danh sách proxy và tập header được tin phải khớp với triển khai thật.

### 4.1. Vì sao số chặng không phải một con số tùy chọn?

Với middleware đếm proxy từ bên phải của danh sách, cấu hình một chặng nghĩa là tin giá trị gần backend nhất mà hợp đồng quy định. Nó không có nghĩa “header này an toàn ở mọi nguồn”. Bản thân cơ chế đếm không ngăn được việc truy cập trực tiếp backend.

Trong mô hình chỉ có một Nginx nhận kết nối Internet, cách đơn giản là Nginx **ghi đè** `X-Forwarded-For` bằng `$remote_addr`. Kết quả phía ứng dụng có đúng một giá trị do Nginx tạo.

Khi có nhiều proxy, việc thêm địa chỉ vào danh sách chỉ đúng nếu từng chặng tin cậy đã được xác định. Không sao chép nguyên mẫu “thêm vào header có sẵn” từ mô hình nhiều chặng sang proxy biên đang nhận dữ liệu chưa được chuẩn hóa.

Ngoài ra, mỗi header có thể có quy tắc khác nhau. Một chuỗi có hai proxy không bắt buộc `X-Forwarded-For`, `X-Forwarded-Proto` và `X-Forwarded-Host` đều chứa hai giá trị. Phải kiểm tra hợp đồng cho từng trường; không suy ra mọi tham số cấu hình từ một số lượng proxy duy nhất.

### 4.2. Hostname là đầu vào cần giới hạn

Hostname ảnh hưởng đến URL tuyệt đối, callback, liên kết trong email và đôi khi cả lựa chọn tenant. Với một ứng dụng chỉ có một hostname công khai, đặt hostname canonical ở proxy và cấu hình URL nền tường minh cho tác vụ chạy ngoài yêu cầu là lựa chọn dễ kiểm soát.

Với ứng dụng nhiều hostname, kiểm tra allowlist các miền đã đăng ký trước khi dùng chúng. Không coi `X-Forwarded-Host` là danh sách miền được phép. Phân biệt kiểm tra hostname với CORS: CORS không phải cơ chế thay thế việc kiểm tra host hay xác thực người dùng.

### 4.3. Tránh diễn giải lại nhiều lần

Một số máy chủ ứng dụng đã hỗ trợ xử lý proxy header; một số framework có middleware riêng. Ghi rõ lớp nào chịu trách nhiệm cho scheme, địa chỉ máy khách, host và tiền tố đường dẫn. Nếu nhiều lớp cùng tham gia, cấu hình của chúng phải nhất quán và không được đếm lại chuỗi đã xử lý theo một quy tắc khác.

Đặc biệt, việc để máy chủ ASGI tin IP proxy không đồng nghĩa nó đã kiểm tra hostname hoặc hiểu `X-Forwarded-Prefix`. Chỉ bật các tùy chọn mà tài liệu của máy chủ xác nhận hỗ trợ, rồi kiểm tra kết quả ở lớp yêu cầu mà ứng dụng thực sự sử dụng.

## 5. Ví dụ hoàn chỉnh: một Nginx, backend WSGI cùng máy

### 5.1. Giả định triển khai

Ví dụ dưới đây có hợp đồng cố định:

- Nginx trực tiếp nhận kết nối từ máy khách, không đứng sau CDN hoặc load balancer khác.
- Chỉ phục vụ hostname `app.example.test`, ứng dụng nằm ở `/`, không có tiền tố đường dẫn.
- TLS kết thúc tại Nginx. Backend WSGI chỉ lắng nghe `127.0.0.1:8000` trên cùng máy.
- Proxy tạo một giá trị cho mỗi trường `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`.
- Ứng dụng dùng họ `X-Forwarded-*`; không dùng `Forwarded`, `X-Real-IP` hay các biến thể scheme khác làm nguồn thay thế.
- Ví dụ chỉ khai báo listener IPv4. Nếu mở thêm IPv6, phải có virtual host mặc định và chính sách mạng tương ứng, không để xuất hiện một đường vào thiếu kiểm soát.

Nếu một giả định thay đổi, cần thiết kế lại phần liên quan trước khi dùng cấu hình, không chỉ tăng số chặng trong middleware.

### 5.2. Nginx kết thúc TLS và tạo header canonical

Đây là các directive đặt trong khối `http` của cấu hình Nginx. Các đường dẫn chứng thư là đường dẫn minh họa; phải thay bằng full chain và private key đã được cấp cho hostname của môi trường triển khai.

```nginx
# Trong khối http. Cần bản dựng Nginx/OpenSSL hỗ trợ TLS 1.3.
ssl_protocols TLSv1.2 TLSv1.3;

# HTTP đến hostname không được phục vụ: không chuyển tiếp vào backend.
server {
    listen 80 default_server;
    server_name _;
    return 400;
}

server {
    listen 80;
    server_name app.example.test;
    return 308 https://app.example.test$request_uri;
}

# HTTPS mặc định không chuyển tiếp vào ứng dụng.
# Máy khách dùng tên khác có thể dừng ở bước kiểm tra chứng thư.
server {
    listen 443 ssl default_server;
    server_name _;

    ssl_certificate     /etc/nginx/tls/app.example.test/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app.example.test/privkey.pem;

    return 400;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/app.example.test/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app.example.test/privkey.pem;

    # Kiểm tra tên HTTP tại khối phục vụ, không chỉ dựa vào chọn server qua SNI.
    if ($host != app.example.test) {
        return 400;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        # Một hostname công khai duy nhất, không lấy host tùy ý từ đầu vào.
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Nginx trực tiếp nhận máy khách: tạo lại một giá trị duy nhất.
        proxy_set_header X-Forwarded-For $remote_addr;

        # Không dùng các nguồn cạnh tranh hoặc trường không thuộc hợp đồng.
        proxy_set_header Forwarded "";
        proxy_set_header X-Real-IP "";
        proxy_set_header X-Forwarded-Port "";
        proxy_set_header X-Forwarded-Prefix "";
        proxy_set_header X-Forwarded-SSL "";
        proxy_set_header X-Forwarded-Protocol "";
    }
}
```

Các điểm cần đọc kỹ:

- `proxy_pass` không có phần đường dẫn phía sau địa chỉ backend, nên ví dụ không yêu cầu thao tác bỏ hay thêm tiền tố URL.
- `$scheme` là giao thức mà Nginx quan sát ở listener hiện tại. Backend chỉ nhận lưu lượng từ khối HTTPS nên giá trị chuyển tiếp ở đây là `https`.
- `$remote_addr` là peer Nginx quan sát. Giả định này không còn nguyên vẹn nếu cấu hình thêm cơ chế thay đổi địa chỉ thực hoặc đặt Nginx sau một proxy khác.
- Giá trị rỗng trong `proxy_set_header` làm Nginx không gửi trường đó đến upstream. Những header không có trong hợp đồng vẫn không được ứng dụng tự ý dùng làm nguồn danh tính.
- `server_name _` không tự nó mang nghĩa “bắt mọi tên”; `default_server` chọn ngữ cảnh mặc định cho listener. HTTPS có thể chọn cấu hình theo SNI trước khi xử lý hostname HTTP, nên khối phục vụ còn kiểm tra `$host` đã được Nginx chuẩn hóa bằng một nhánh chỉ `return 400`; không dựa riêng vào server mặc định để kiểm tra hostname.
- Với HTTP 308, phương thức và nội dung yêu cầu được giữ khi máy khách theo chuyển hướng. API client vẫn nên gọi thẳng URL HTTPS, không dùng chuyển hướng làm cơ chế bảo vệ dữ liệu đã gửi qua HTTP.

Trước khi nạp cấu hình thật, người vận hành cần kiểm tra cú pháp bằng `nginx -t`, xác nhận listener/backend và thử chứng thư từ máy khách được phép. Ví dụ không bật HSTS sẵn vì đó là quyết định triển khai riêng cần kiểm tra phạm vi tên miền.

### 5.3. Khôi phục ngữ cảnh yêu cầu bằng Werkzeug ProxyFix

Ví dụ WSGI tối giản dưới đây dùng Werkzeug để làm rõ nơi thông tin được biến đổi. Nó không phải ứng dụng nghiệp vụ hoàn chỉnh. Endpoint chẩn đoán chỉ dùng trong môi trường học tập hoặc staging được giới hạn truy cập, không để công khai như một tính năng mặc định.

Để dùng các đoạn mã của ví dụ, chuẩn bị môi trường Python riêng có các gói `Werkzeug`, `gunicorn` và `pytest`; lưu ứng dụng thành `webapp.py` và kiểm thử ở mục 7 thành `test_webapp.py`. Dự án thực tế cần khóa phiên bản đã kiểm tra theo quy trình quản lý phụ thuộc, không đưa private key vào cùng mã nguồn.

```python
# webapp.py
import json

from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.wrappers import Request, Response

CANONICAL_HOST = "app.example.test"


def web_app(environ, start_response):
    request = Request(environ)

    # Kiểm tra ở ứng dụng bổ sung cho chính sách virtual host của proxy.
    if request.host != CANONICAL_HOST:
        response = Response("Hostname không được phục vụ\n", status=400)
        return response(environ, start_response)

    if request.path != "/diagnostics/request":
        response = Response("Not found\n", status=404)
        return response(environ, start_response)

    payload = {
        "scheme": request.scheme,
        "host": request.host,
        "client_ip": request.remote_addr,
        "external_base_url": request.url_root,
    }
    response = Response(
        json.dumps(payload, ensure_ascii=False),
        content_type="application/json; charset=utf-8",
    )
    response.headers["Cache-Control"] = "no-store"
    return response(environ, start_response)


application = ProxyFix(
    web_app,
    x_for=1,
    x_proto=1,
    x_host=1,
    x_port=0,
    x_prefix=0,
)
```

Ở đây `x_for=1`, `x_proto=1`, `x_host=1` khớp với đúng một giá trị do Nginx tạo cho từng header. Không bật xử lý cổng hay tiền tố vì hệ thống không truyền hai thông tin đó.

**ProxyFix không kiểm tra IP của peer trước khi tin header.** Ranh giới bảo vệ bắt buộc của ví dụ là backend chỉ có thể được tiếp cận qua loopback trong phạm vi máy chủ được quản trị. Những tiến trình khác trên cùng máy vẫn có thể kết nối loopback; nếu chúng không cùng miền tin cậy, cần cách ly phù hợp, chẳng hạn Unix socket có quyền truy cập hạn chế hoặc ranh giới mạng/tiến trình chặt hơn.

Có thể chạy ứng dụng này bằng một máy chủ WSGI triển khai được, ví dụ Gunicorn trên nền tảng nó hỗ trợ:

```sh
gunicorn --bind 127.0.0.1:8000 --workers 2 --forwarded-allow-ips=127.0.0.1 webapp:application
```

Số worker chỉ để minh họa cách khởi chạy, không phải công thức tính tài nguyên. Lệnh đặt tường minh nguồn mà Gunicorn được phép dùng để diễn giải secure scheme header là peer loopback IPv4 của Nginx. Gunicorn có thể nhận biết scheme qua `X-Forwarded-Proto`, nhưng cấu hình này không khôi phục client IP từ `X-Forwarded-For`. ProxyFix vì vậy đọc một giá trị IP do Nginx tạo, đồng thời đặt host và cùng scheme theo hợp đồng; không tăng số chặng vì máy chủ cũng nhận biết scheme. Cấu hình máy chủ phải được kiểm tra cùng middleware; không mở rộng quyền tin proxy ra mọi địa chỉ để khắc phục nhanh một lỗi triển khai. Tham số này cũng không thay thế bind loopback hay kiểm soát tiến trình cùng máy.

Trong ứng dụng framework thực tế, bọc đối tượng WSGI tương ứng bằng middleware theo cách framework hỗ trợ. Cookie phiên vẫn cần `Secure`, `HttpOnly` và chính sách `SameSite` phù hợp. Việc sửa scheme không tự thay mọi cấu hình cookie, URL nền hay callback đã được đặt cứng.

### 5.4. Đọc kết quả mong đợi

Một yêu cầu HTTPS hợp lệ qua proxy sẽ cho ứng dụng thấy dữ liệu dạng:

```json
{
  "scheme": "https",
  "host": "app.example.test",
  "client_ip": "192.0.2.45",
  "external_base_url": "https://app.example.test/"
}
```

Địa chỉ máy khách thực tế thay đổi theo kết nối. Dữ liệu trên là kết quả minh họa, không phải yêu cầu rằng mọi môi trường đều phải có cùng IP. Socket backend vẫn là HTTP loopback dù `request.scheme` đã được khôi phục thành `https`: đó là ngữ cảnh bên ngoài do proxy đáng tin xác nhận, không phải thay đổi trạng thái mã hóa của socket.

### 5.5. Phân tích thiết kế và nhánh ngoại lệ

Ba quyết định gắn cấu hình với đầu ra có thể kiểm chứng:

1. **Tách bảo vệ đường truyền và phục hồi ngữ cảnh:** Nginx giữ chứng thư/private key, còn Python nhận HTTP loopback. Nhờ vậy việc gia hạn chứng thư không đòi sửa logic endpoint; đồng thời người vận hành vẫn phải kiểm tra riêng chặng backend.
2. **Thu gọn hợp đồng ở biên:** Nginx đặt host cố định, lấy scheme từ listener và tạo lại IP từ peer. ProxyFix vì thế dùng ba giá trị `1` riêng biệt và hai giá trị `0`, thay vì suy luận số chặng hay phân tích chuỗi tại endpoint.
3. **Giới hạn khả năng quan sát:** Endpoint chỉ trả bốn trường đã chọn và có `Cache-Control: no-store`. Cách này đủ đối chiếu ngữ cảnh nhưng không thu gom token hay cookie; giới hạn truy cập staging vẫn bắt buộc vì IP và thông tin triển khai không nên công khai.

Nhánh biên thông thường: một yêu cầu hợp lệ qua cùng proxy đến đường dẫn chưa được ứng dụng định nghĩa sẽ nhận `404`, không phải JSON chẩn đoán. Nếu phát hiện cấu hình chứng thư hết hạn hoặc backend không còn bind loopback, dừng đưa bản triển khai đó vào phục vụ và sửa đúng chứng thư/ranh giới kết nối; không dùng bỏ xác minh TLS hay tăng mức tin header làm lối đi tắt. Có thể xác nhận các điều kiện này bằng đọc cấu hình và phép kiểm tra HTTPS hợp lệ, không cần tạo đầu vào khai thác.

## 6. Khi kiến trúc thay đổi

### 6.1. Thêm CDN hoặc load balancer

Với chuỗi `máy khách → edge → Nginx → ứng dụng`, Nginx có thể chỉ nhìn thấy IP của edge. Cần trả lời lại các câu hỏi sau:

- Cổng Nginx nào chỉ cho phép edge kết nối, và chính sách đó được duy trì bằng cách nào?
- Edge cung cấp trường địa chỉ máy khách nào, có ghi đè đầu vào không và chỉ trường nào được tin?
- HTTPS có kết thúc ở edge, ở Nginx, hay cả hai chặng? Scheme công khai cần lấy từ nguồn đã được xác thực nào?
- Nginx chuẩn hóa thông tin thành một bộ giá trị canonical hay tiếp tục duy trì một chuỗi nhiều phần tử?
- Có đường health check hoặc đường quản trị đi vòng qua edge không? Chúng có cần nhận cùng ngữ cảnh hay dùng một endpoint riêng?

Nếu Nginx đã kiểm tra nguồn edge và thu gọn dữ liệu thành một giá trị canonical cho mỗi trường, middleware ở ứng dụng vẫn có thể nhận đúng một giá trị. Nếu giữ chuỗi nhiều phần tử, phải cấu hình quy tắc duyệt đúng với từng header. Chỉ đếm số hộp trên sơ đồ rồi tăng tham số middleware là chưa đủ.

Khi thay đổi topology, cập nhật đồng thời sơ đồ, chính sách mạng, hợp đồng header, cấu hình ứng dụng và kiểm thử triển khai. Thực hiện thay đổi như một đơn vị có thể kiểm chứng, tránh khoảng thời gian một phía đã dùng hợp đồng mới còn phía kia vẫn diễn giải theo hợp đồng cũ.

### 6.2. Triển khai dưới một tiền tố đường dẫn

Nếu URL công khai là `https://app.example.test/tasks/` nhưng backend xử lý từ `/`, cần quyết định lớp nào bỏ `/tasks` khỏi đường dẫn và lớp nào ghi nhận tiền tố đó để tạo URL.

Trong WSGI, cặp `SCRIPT_NAME` và `PATH_INFO` phải mô tả đúng vị trí mount và phần đường dẫn còn lại. Trong ASGI, cần phối hợp `root_path`, routing và hành vi proxy. `X-Forwarded-Prefix` không được mọi máy chủ hay framework xử lý giống nhau.

Không bật `x_prefix=1` khi proxy chưa tạo tiền tố canonical. Kiểm tra URL tài nguyên tĩnh, đường dẫn callback và chuyển hướng có giữ đúng một tiền tố, không thiếu cũng không lặp. Cấu hình ở mục 5 chủ ý không bao gồm trường hợp mount dưới đường dẫn con.

### 6.3. Tác vụ nền và URL ngoài ngữ cảnh yêu cầu

Một worker nền gửi email thường không có đối tượng request để đọc scheme hoặc host. Với một miền công khai cố định, đặt URL nền trong cấu hình triển khai, ví dụ `PUBLIC_BASE_URL=https://app.example.test`, rồi dùng cơ chế xây dựng URL phù hợp.

Không mong middleware proxy sửa một URL được tạo trong tiến trình nền, và không lấy hostname tùy ý từ một yêu cầu trước đó làm cấu hình toàn hệ thống. Với nhiều tenant, lưu hostname đã xác minh theo từng tenant và áp dụng chính sách phát sinh URL tương ứng.

## 7. Kiểm thử đúng hợp đồng mà không cần tái hiện sự cố bảo mật

Nên tách kiểm thử ngữ cảnh ứng dụng khỏi kiểm tra đường đi thật qua proxy. Các ví dụ sau chỉ dùng yêu cầu hợp lệ và dữ liệu tài liệu, không mở dịch vụ ra Internet hay tạo lưu lượng bất thường.

### 7.1. Kiểm thử WSGI trong bộ nhớ

```python
# test_webapp.py
import json

from werkzeug.test import Client
from werkzeug.wrappers import Response

from webapp import application


def test_trusted_single_proxy_contract():
    client = Client(application, Response)
    response = client.get(
        "/diagnostics/request",
        base_url="http://127.0.0.1:8000",
        headers={
            "X-Forwarded-For": "192.0.2.45",
            "X-Forwarded-Proto": "https",
            "X-Forwarded-Host": "app.example.test",
        },
        environ_overrides={"REMOTE_ADDR": "127.0.0.1"},
    )

    assert response.status_code == 200
    data = json.loads(response.get_data(as_text=True))
    assert data == {
        "scheme": "https",
        "host": "app.example.test",
        "client_ip": "192.0.2.45",
        "external_base_url": "https://app.example.test/",
    }
    assert response.headers["Cache-Control"] == "no-store"
```

Đây là mô phỏng dữ liệu mà proxy đã được tin cậy cung cấp, chỉ chạy trong tiến trình kiểm thử. `environ_overrides` mô tả peer cho fixture; nó không biến ProxyFix thành middleware kiểm tra peer. Kiểm thử này xác nhận cách ứng dụng đọc ngữ cảnh, không chứng minh chứng thư, firewall hoặc Nginx ngoài đời đã đúng.

### 7.2. Kiểm tra tích hợp qua HTTPS

Trong staging có DNS và chứng thư thử nghiệm hợp lệ, gửi một yêu cầu thông thường:

```sh
curl --cacert ./test-ca.pem https://app.example.test/diagnostics/request
```

`test-ca.pem` ở đây là CA công khai của môi trường thử nghiệm đã được người vận hành tin cậy, không chứa private key. Khi dùng chứng thư được kho CA của hệ thống tin cậy, không cần chỉ định CA riêng. Không bỏ qua kiểm tra chứng thư để biến kết quả lỗi thành kết quả thành công.

Đối chiếu kết quả với ba nhóm bằng chứng:

| Lớp kiểm tra | Điều cần thấy |
|---|---|
| Kết nối công khai | TLS được xác minh; URL và hostname đúng; HTTP thông thường chuyển sang địa chỉ HTTPS canonical |
| Ngữ cảnh ứng dụng | Scheme là HTTPS, host đúng, URL tuyệt đối không lộ địa chỉ hay cổng nội bộ |
| Biên triển khai | Cấu hình listener, socket và chính sách mạng chỉ cho nguồn được phép tới backend |

Việc xác nhận biên triển khai có thể bắt đầu bằng đọc cấu hình bind, danh sách listener và chính sách mạng trong môi trường được ủy quyền. Không cần tạo yêu cầu không hợp lệ hoặc mô phỏng khai thác để chứng minh một cấu hình loopback đã được áp dụng.

Với ứng dụng có đăng nhập, kiểm tra thêm cookie phiên nhận được qua HTTPS và các chuyển hướng sau đăng nhập. Với tác vụ nền, kiểm tra riêng liên kết được sinh ra vì nó không đi qua request middleware.

### 7.3. Giữ dấu vết nhưng không ghi thừa dữ liệu

Log tại proxy nên cho biết peer trực tiếp và mã yêu cầu để đối chiếu với log ứng dụng. Log ứng dụng có thể ghi scheme, host đã chuẩn hóa và địa chỉ máy khách theo chính sách dữ liệu của hệ thống. Nếu cần so sánh địa chỉ peer trước và sau middleware, dùng cơ chế lưu ngữ cảnh gốc mà middleware cung cấp hoặc log từ máy chủ, không tự đoán lại từ chuỗi header.

Không ghi token, cookie phiên hoặc toàn bộ header một cách mặc định. Địa chỉ IP cũng cần chính sách thời hạn lưu và quyền truy cập thích hợp. Việc có nhiều thông tin chẩn đoán không đồng nghĩa mọi thông tin ấy nên xuất hiện ở endpoint công khai.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chuyển hướng HTTPS lặp | Ứng dụng luôn thấy HTTP nội bộ và tiếp tục yêu cầu chuyển hướng dù máy khách đang dùng HTTPS | Đối chiếu `X-Forwarded-Proto` do listener tạo với `x_proto=1` trong mô hình mục 5; kiểm tra URL cuối qua HTTPS hợp lệ, không tắt TLS để né vòng lặp |
| URL chứa `127.0.0.1:8000` hoặc hostname nội bộ | Host/authority chưa được khôi phục, hoặc URL nền của tác vụ ngoài request đặt sai, khiến liên kết không dùng được từ máy khách | Nginx đặt host canonical; ProxyFix dùng `x_host=1`; worker nền dùng URL công khai được cấu hình riêng |
| Mọi log ứng dụng đều ghi IP của Nginx | Trường đang ghi là peer trực tiếp, chưa phải địa chỉ máy khách sau lớp chuẩn hóa; thống kê khách bị gộp vào một IP | Phân biệt tên trường peer/client; với hợp đồng một giá trị, dùng địa chỉ sau `x_for=1` cho client và giữ log peer tại proxy để đối chiếu |
| IP không khớp môi trường dự kiến sau đổi topology | NAT, CDN hoặc một chặng mới làm thay đổi peer mà Nginx quan sát; tiếp tục dùng `$remote_addr` như IP người dùng sẽ sai ý nghĩa | Vẽ lại đường đi, xác nhận nguồn edge được phép và quy tắc tạo từng header; không tự chọn phần tử đầu chuỗi |
| Mất hoặc lặp tiền tố URL | Proxy và router cùng bỏ/thêm tiền tố, làm hỏng link tài nguyên hay callback | Ghi rõ lớp bỏ tiền tố và cấu hình `SCRIPT_NAME`/`root_path` tương ứng; chỉ dùng `x_prefix` khi proxy tạo tiền tố canonical |
| Hành vi thay đổi sau khi thêm một middleware proxy nữa | Nhiều lớp diễn giải scheme hoặc chuỗi header theo hợp đồng khác nhau, khiến ngữ cảnh không nhất quán | Chỉ định lớp chịu trách nhiệm từng trường; bỏ xử lý trùng không cần thiết hoặc cấu hình nhất quán, rồi kiểm tra fixture trước khi triển khai |
| HTTPS đến backend báo lỗi chứng thư nhưng chỉ đổi `proxy_pass` sang HTTPS | Thiếu CA được tin, sai tên xác minh hoặc thiếu chuỗi chứng thư, nên proxy không xác thực được backend | Cấu hình `proxy_ssl_verify on`, CA, tên xác minh và SNI khi cần; sửa chứng thư/chuỗi, không tắt xác minh để lấy kết quả thành công |
| Cookie phiên không được gửi như mong đợi dù endpoint báo scheme đúng | Domain, path, `Secure`, `SameSite` hoặc ngữ cảnh truy cập không phù hợp; sửa scheme không tự sửa thuộc tính cookie | Đối chiếu thuộc tính cookie và URL công khai trong trình duyệt kiểm thử; đặt chính sách cookie phù hợp chức năng thay vì chỉ sửa middleware |

Thứ tự điều tra hiệu quả là: sơ đồ kết nối → listener và nguồn được phép → header proxy thực sự tạo → cấu hình máy chủ/middleware → URL, cookie và hành vi của framework. Cách này tránh sửa nhiều nơi cùng lúc mà không biết nơi nào quyết định kết quả.

## Bài thực hành

Các bài độc lập dưới đây chỉ yêu cầu biên tập sơ đồ, cấu hình hoặc fixture trong bộ nhớ. Không mở dịch vụ mới, quét mạng, bỏ xác minh chứng thư hay tạo yêu cầu khai thác.

### Bài 1. Lập hợp đồng một proxy

**Đầu vào:** Dịch vụ tại `https://app.example.test/`, Nginx trực tiếp nhận máy khách có địa chỉ tài liệu `192.0.2.45`, backend WSGI cùng máy bind `127.0.0.1:8000`. Không có CDN, cổng HTTPS tùy biến hay tiền tố đường dẫn. Nginx tạo lại đúng một giá trị cho ba header For, Proto, Host như mục 5.

**Đầu ra:** Lập bảng hai kết nối, chặng dùng TLS, peer backend nhìn thấy và nguồn của scheme/host/client mà ứng dụng được tin. Ghi đủ năm giá trị cấu hình ProxyFix và giải thích tại sao bind loopback vẫn cần thiết.

### Bài 2. Đổi backend sang máy riêng

**Đầu vào:** Nginx nay chuyển đến `https://backend.example.test:8443`. Backend có chứng thư còn hiệu lực cho `backend.example.test`, được CA nội bộ trực tiếp ký; tệp CA công khai tin cậy nằm tại `/etc/nginx/ca/backend-ca.pem`. Đội vận hành đã xác định chỉ proxy được phép kết nối backend và backend hỗ trợ SNI. Host công khai của ứng dụng vẫn là `app.example.test`.

**Đầu ra:** Viết nhóm directive Nginx cho kết nối upstream có xác minh chứng thư, không đổi host công khai. Liệt kê bốn bằng chứng cần duyệt trước phát hành, gồm cả cách xử lý nếu chứng thư hoặc tên không khớp. Chỉ cần cấu hình minh họa, không kết nối tới hostname ví dụ.

### Bài 3. Mở rộng kiểm chứng ngữ cảnh

**Đầu vào:** Đối tượng `application` trong `webapp.py` ở mục 5. Hai fixture được proxy tin cậy tạo có IP tài liệu `192.0.2.10` và `198.51.100.20`; cả hai dùng scheme `https`, host `app.example.test`, peer `127.0.0.1` và đường dẫn `/diagnostics/request`.

**Đầu ra:** Viết một kiểm thử tham số hóa trong bộ nhớ xác nhận IP riêng của từng fixture, scheme, host, URL gốc và `no-store`. Bổ sung hai hàng kế hoạch kiểm tra triển khai: một hàng HTTPS công khai, một hàng ranh giới backend. Mỗi hàng phải nêu kết quả mong đợi và giới hạn của bằng chứng đó.

### Bài 4. Thiết kế thay đổi topology và URL nền

**Đầu vào:** Kiến trúc mới là máy khách → edge → Nginx → WSGI; URL công khai duy nhất vẫn là `https://app.example.test/`, không có tiền tố hoặc cổng tùy biến. Máy khách–edge và edge–Nginx đều dùng HTTPS với xác minh CA/tên ở phía máy khách tương ứng; Nginx–WSGI vẫn là HTTP loopback. Chính sách mạng chỉ cho edge kết nối listener ứng dụng của Nginx. Edge làm sạch dữ liệu chuyển tiếp, Nginx kiểm tra nguồn edge rồi chuẩn hóa thành đúng một giá trị cho mỗi header For, Proto, Host. Worker nền tạo liên kết báo cáo `/reports/42` và không có request.

**Đầu ra:** Mô tả ba kết nối và lớp chịu trách nhiệm từng trường, chọn năm giá trị ProxyFix, chỉ ra nguồn URL cho worker và liên kết cuối. Lập kế hoạch thay đổi đồng bộ tối thiểu bốn thành phần; không mặc định tăng số chặng middleware chỉ vì thêm edge.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Bảng kết nối và nguồn dữ liệu:

| Thành phần | Kết quả đúng và lý do |
|---|---|
| Máy khách → Nginx | HTTPS, có TLS; máy khách xác minh chứng thư của proxy |
| Nginx → WSGI | HTTP loopback; socket này không có TLS dù scheme công khai là HTTPS |
| Peer của backend | `127.0.0.1`, vì bên mở kết nối đến WSGI là Nginx cùng máy |
| Scheme / host / client tại ứng dụng | `https` từ listener Nginx / `app.example.test` từ cấu hình canonical / `192.0.2.45` từ peer Nginx quan sát |

Chọn `x_for=1, x_proto=1, x_host=1, x_port=0, x_prefix=0`: mỗi trường trong ba trường đầu có một giá trị do proxy tạo, hai trường cuối không thuộc hợp đồng. Bind loopback giới hạn đường vào backend; ProxyFix chỉ diễn giải header chứ không kiểm tra peer. Nếu tiến trình không tin cậy dùng chung máy, cần thêm cách ly hoặc Unix socket có phân quyền.

**Bài 2.** Trong `location` proxy tương ứng, thay kết nối upstream nhưng giữ các directive tạo host/scheme/client công khai theo hợp đồng:

```nginx
proxy_pass https://backend.example.test:8443;
proxy_ssl_server_name on;
proxy_ssl_name backend.example.test;
proxy_ssl_trusted_certificate /etc/nginx/ca/backend-ca.pem;
proxy_ssl_verify on;

proxy_set_header Host app.example.test;
proxy_set_header X-Forwarded-Host app.example.test;
```

Tên xác minh TLS là tên backend; host HTTP công khai vẫn là tên ứng dụng, vì hai trường phục vụ hai mục đích khác nhau. Với giả định CA trực tiếp ký, không có chuỗi intermediate bổ sung cần khai báo cho bài này. Bốn bằng chứng cần duyệt: (1) chính sách mạng và bind chỉ cho proxy dự kiến vào backend; (2) chứng thư còn hạn, SAN khớp tên backend và CA tin cậy đúng; (3) cấu hình hiệu lực có xác minh TLS/SNI phù hợp và kiểm tra cú pháp thành công; (4) một yêu cầu HTTPS staging hợp lệ cho đầu ra scheme/host/URL công khai đúng. Nếu tên/chuỗi/hạn không đạt, chặn phát hành và sửa chứng thư hoặc tên xác minh hợp lệ, không tắt `proxy_ssl_verify`. Khi mạng nội bộ có chính sách mạnh hơn, đánh giá thêm mTLS và vòng đời chứng thư proxy; IP private không thay thế những quyết định này.

**Bài 3.** Một lời giải fixture độc lập, lưu cạnh mã ví dụ khi thực hành:

```python
import pytest
from werkzeug.test import Client
from werkzeug.wrappers import Response

from webapp import application


@pytest.mark.parametrize("client_ip", ["192.0.2.10", "198.51.100.20"])
def test_canonical_request_context(client_ip):
    client = Client(application, Response)
    response = client.get(
        "/diagnostics/request",
        base_url="http://127.0.0.1:8000",
        headers={
            "X-Forwarded-For": client_ip,
            "X-Forwarded-Proto": "https",
            "X-Forwarded-Host": "app.example.test",
        },
        environ_overrides={"REMOTE_ADDR": "127.0.0.1"},
    )
    assert response.status_code == 200
    assert response.get_json() == {
        "scheme": "https",
        "host": "app.example.test",
        "client_ip": client_ip,
        "external_base_url": "https://app.example.test/",
    }
    assert response.headers["Cache-Control"] == "no-store"
```

Kiểm thử hai fixture tách biệt giúp xác nhận ứng dụng không cố định nhầm IP mẫu; nó vẫn không kiểm tra nguồn kết nối thực, TLS hay firewall.

| Kiểm tra triển khai | Kết quả mong đợi | Giới hạn bằng chứng |
|---|---|---|
| Yêu cầu HTTPS hợp lệ trong staging, dùng CA được tin | Chứng thư được xác minh; scheme, host, URL không lộ địa chỉ nội bộ; kiểm tra riêng HTTP thông thường dẫn đến URL HTTPS canonical | Không chứng minh mọi đường vào backend đã bị giới hạn hoặc chức năng phân quyền đúng |
| Đọc cấu hình bind, listener và chính sách mạng được ủy quyền | WSGI chỉ bind loopback; không có publish cổng hay đường vào ngoài hợp đồng | Không chứng minh máy khách ngoài thực sự xác minh chứng thư hoặc cookie có thuộc tính đúng |

**Bài 4.** Ba chặng lần lượt là HTTPS, HTTPS và HTTP loopback. Edge chịu trách nhiệm dữ liệu đầu vào đã làm sạch; Nginx chỉ nhận từ nguồn edge đã cho phép và tạo bộ canonical cho ứng dụng; ProxyFix đọc bộ đó. Chọn `x_for=1, x_proto=1, x_host=1, x_port=0, x_prefix=0`, vì mỗi header đến ứng dụng vẫn chỉ có một giá trị. Đây không phải đếm lại toàn bộ số proxy trên sơ đồ.

Worker dùng cấu hình triển khai `PUBLIC_BASE_URL=https://app.example.test`, kết hợp đường dẫn theo cơ chế xây dựng URL của dự án để ra `https://app.example.test/reports/42`. Request middleware không tồn tại trong tác vụ nền, nên không tự sửa được URL tại đây. Kế hoạch thay đổi đồng bộ gồm: (1) sơ đồ và chính sách mạng cho listener edge–Nginx; (2) chứng thư, CA/tên xác minh trên chặng mới; (3) hợp đồng chuẩn hóa header ở edge/Nginx và trách nhiệm của máy chủ/middleware; (4) fixture, kiểm tra staging và cấu hình URL nền. Phát hành như một đơn vị đã đối chiếu hai phía, tránh một phía dùng hợp đồng mới còn phía kia dùng hợp đồng cũ.

</details>

## Câu hỏi tự kiểm tra

1. Một header `X-Forwarded-Proto: https` có đủ chứng minh socket backend đang mã hóa không? Vì sao?
2. ProxyFix có xác minh IP peer hoặc thay thế chính sách cho phép truy cập cổng backend không?
3. Vì sao cùng một topology có thể cần số giá trị tin cậy khác nhau cho For, Proto và Host?
4. HSTS, cookie `Secure` và xác thực tài khoản giải quyết ba vấn đề khác nhau như thế nào?
5. Vì sao cấu hình CORS không thay thế allowlist hostname và không chứng minh danh tính người dùng?
6. Khi cần đối chiếu log proxy và ứng dụng, nên giữ những trường nào và tránh ghi những gì?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. **Không.** Header mô tả ngữ cảnh bên ngoài theo hợp đồng; trạng thái mã hóa của chặng backend do kết nối HTTP hay TLS thực tế quyết định. Bất kỳ giá trị header nào cũng cần nguồn tin cậy trước khi diễn giải.
2. **Không.** ProxyFix điều chỉnh WSGI environ theo số giá trị đã khai báo cho từng trường. Kiểm soát peer thuộc lớp bind/socket/chính sách mạng hoặc cách ly thích hợp; chỉ đặt số chặng không ngăn đường vào ngoài hợp đồng.
3. Mỗi proxy có thể ghi đè, thêm hoặc không phát sinh một trường. Do đó chuỗi For có thể dài khác chuỗi Proto/Host; cấu hình phải bám quy tắc tạo từng header, không suy từ số hộp proxy.
4. HSTS hướng trình duyệt dùng HTTPS sau khi chính sách hợp lệ được ghi nhớ; `Secure` giới hạn việc gửi cookie qua kết nối an toàn; xác thực xác định tài khoản qua thông tin đã kiểm tra. Không cơ chế nào trong hai cơ chế đầu tự đăng nhập hay phân quyền người dùng.
5. CORS điều khiển việc mã phía trình duyệt đọc phản hồi giữa các origin, không phải bộ kiểm tra hostname của mọi request. Hostname vẫn cần allowlist để tạo URL/định tuyến đúng, còn người dùng cần cơ chế xác thực và phân quyền riêng.
6. Giữ mã yêu cầu để liên kết log, peer tại proxy và scheme/host/client đã chuẩn hóa ở ứng dụng khi cần cho mục đích đã định. Tránh token, cookie phiên và toàn bộ header mặc định, vì chúng làm tăng nguy cơ lộ dữ liệu; IP cũng cần giới hạn truy cập và thời hạn lưu.

</details>

## Checklist trước khi xuất bản

- [ ] Sơ đồ liệt kê đủ mọi chặng, vị trí kết thúc TLS và nguồn được phép kết nối từng listener.
- [ ] Chứng thư đúng hostname, còn hạn, đủ chuỗi; private key có quyền đọc giới hạn và không nằm trong mã nguồn/log.
- [ ] Có lịch gia hạn, bước nạp lại chứng thư và cảnh báo trước hạn đã được người vận hành kiểm chứng.
- [ ] Backend chỉ bind socket/địa chỉ đã duyệt; rà cả publish cổng container, IPv6 và tiến trình cùng máy nếu có.
- [ ] Proxy biên làm sạch dữ liệu chuyển tiếp và tạo đúng các trường thuộc hợp đồng; không dùng nguồn cạnh tranh còn sót lại.
- [ ] Máy chủ và middleware có trách nhiệm rõ cho scheme, host, client, cổng và tiền tố; số giá trị tin cậy khớp từng trường.
- [ ] Yêu cầu HTTPS hợp lệ được xác minh chứng thư, cho scheme/host/URL công khai đúng; HTTP thông thường chuyển tới hostname canonical.
- [ ] Quyết định HSTS đã xét toàn bộ phạm vi tên miền; cookie phiên có `Secure`, `HttpOnly`, `SameSite`, domain và path phù hợp.
- [ ] Fixture trong bộ nhớ có assertion ngữ cảnh; nhánh đường dẫn không tồn tại trả `404`; nếu có mount path thì URL chỉ chứa đúng một tiền tố.
- [ ] Worker nền dùng URL công khai đã cấu hình; endpoint chẩn đoán được giới hạn hoặc gỡ trước sản xuất, log không thu token/cookie và có chính sách lưu IP.

## Tổng kết

Điểm cốt lõi là sự nhất quán: kết nối nào được bảo vệ bằng TLS, proxy nào được quyền khẳng định ngữ cảnh ban đầu, và lớp nào biến khẳng định đó thành dữ liệu yêu cầu của Python phải khớp với nhau. Một header đúng tên chỉ hữu ích khi cả chuỗi tin cậy phía sau nó đã được xác định và thực thi.

## Tài liệu tham khảo

1. [NGINX: Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
   - Tra cấu hình listener TLS, chuỗi chứng thư, private key và lựa chọn chứng thư theo SNI.
2. [NGINX: ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
   - Tra `proxy_pass`, cách đặt/xóa header upstream và nhóm `proxy_ssl_*` khi xác minh backend HTTPS.
3. [Werkzeug: X-Forwarded-For Proxy Fix](https://werkzeug.palletsprojects.com/en/stable/middleware/proxy_fix/)
   - Tra trường WSGI được điều chỉnh, số giá trị tin cậy riêng cho từng header và ngữ cảnh gốc middleware lưu lại.
4. [RFC 7239: Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html)
   - Tra cú pháp `Forwarded`, các tham số `for`/`host`/`proto` và giới hạn về độ tin cậy, quyền riêng tư.
5. [Gunicorn: Settings](https://gunicorn.org/reference/settings/)
   - Tra `bind`, `secure_scheme_headers` và `forwarded_allow_ips` để phối hợp máy chủ WSGI với middleware proxy.
6. [NGINX: Server names](https://nginx.org/en/docs/http/server_names.html)
   - Tra vai trò `default_server`, `server_name` và các giai đoạn chọn virtual server theo SNI, dòng yêu cầu và Host.
