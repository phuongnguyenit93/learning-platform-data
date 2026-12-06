# Chọn tệp index và kiểm soát danh sách thư mục

## 1. Khi client truy cập một thư mục, Nginx trả về nội dung nào?

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Với web server phục vụ tệp tĩnh, hai quyết định ảnh hưởng trực tiếp đến trải nghiệm và bảo mật là: khi client yêu cầu một thư mục, Nginx chọn tệp mặc định nào; và nếu thư mục không có tệp mặc định, Nginx có được phép hiển thị danh sách tệp hay phải từ chối.

Nginx xử lý hai việc này bằng hai module HTTP:

- **ngx_http_index_module** với chỉ thị **index**: chọn tệp index theo thứ tự cấu hình.
- **ngx_http_autoindex_module** với chỉ thị **autoindex**: tạo danh sách thư mục khi không tìm thấy tệp index và việc liệt kê được bật.

Cấu hình thường gặp:

~~~nginx
server {
    listen 8080;
    server_name static.example.test;

    root /srv/www/site;
    index index.html index.htm;

    location / {
        autoindex off;
    }

    location /downloads/ {
        autoindex on;
    }
}
~~~

Với cấu hình trên, request **/** được kiểm tra **index.html**, rồi **index.htm** trong document root. Request **/downloads/** được kiểm tra tệp index trong thư mục tương ứng. Nếu không tìm thấy index, Nginx có thể sinh danh sách tệp vì location này bật **autoindex on**. Các thư mục khác không tự động được liệt kê vì **autoindex** mặc định là **off**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cách Nginx chọn tệp index và thứ tự kiểm tra.
2. Cấu hình nhiều tệp index cho website hoặc từng location.
3. Hiểu internal redirect xảy ra khi Nginx tìm thấy tệp index.
4. Phân biệt **index**, **autoindex** và **try_files**.
5. Ánh xạ URI tới filesystem bằng **root** và **alias**.
6. Bật danh sách thư mục có chọn lọc bằng **autoindex**.
7. Chọn định dạng HTML, XML hoặc JSON cho danh sách thư mục.
8. Bảo vệ danh sách và tệp bên trong bằng xác thực hoặc allow/deny.
9. Nhận diện rủi ro lộ tệp ẩn, bản sao lưu, symlink và nội dung riêng tư.
10. Kiểm thử kết quả bằng curl, log và cấu hình Nginx thực tế.

## 2. Luồng xử lý request thư mục

Khi client yêu cầu URI kết thúc bằng dấu gạch chéo, chẳng hạn **/manual/**, Nginx cần xác định URI đó trỏ tới thư mục nào trên filesystem.

Với cấu hình:

~~~nginx
server {
    root /srv/www/site;
    index index.html index.htm;
}
~~~

Request **GET /manual/** được ánh xạ tới thư mục **/srv/www/site/manual/**.

Luồng xử lý khái quát:

~~~mermaid
flowchart TD
    A["Client yêu cầu /manual/"]
    B["Nginx ánh xạ URI tới thư mục"]
    C["Index module kiểm tra danh sách index"]
    D{"Có tệp index phù hợp?"}
    E["Internal redirect tới URI tệp index"]
    F["Xử lý tệp theo location mới"]
    G{"autoindex on?"}
    H["Sinh danh sách thư mục"]
    I["Trả lỗi 403 nếu không có index và không cho liệt kê"]
    A --> B --> C --> D
    D -->|Có| E --> F
    D -->|Không| G
    G -->|Có| H
    G -->|Không| I
~~~

Thứ tự tư duy:

1. Nginx chọn virtual server và location phù hợp.
2. Nginx ánh xạ URI thành đường dẫn filesystem bằng **root** hoặc **alias**.
3. Với request thư mục kết thúc bằng **/**, index module kiểm tra các tên tệp trong chỉ thị **index**.
4. Nếu tìm thấy tệp, Nginx thực hiện internal redirect tới URI tệp index.
5. Nếu không tìm thấy tệp index, autoindex module có thể tạo directory listing khi được bật.
6. Nếu không có index và autoindex bị tắt, request thư mục thường kết thúc bằng **403 Forbidden**.

**index** và **autoindex** xử lý request thư mục kết thúc bằng dấu **/**. Chúng không phải cơ chế liệt kê nội dung cho mọi URI tùy ý.

### 2.1. Vì sao dấu / ở cuối quan trọng?

Các request sau có ý nghĩa khác nhau:

~~~text
/manual
/manual/
~~~

**/manual/** thể hiện rõ client yêu cầu tài nguyên thư mục. Index module và autoindex module xử lý các request kết thúc bằng dấu **/**.

Khi URI không có dấu gạch chéo nhưng filesystem path tương ứng là một thư mục, Nginx thường chuẩn hóa URL bằng redirect tới URI có dấu **/** trong các trường hợp phục vụ thư mục. Tuy nhiên, location, rewrite và các directive proxy có thể ảnh hưởng cách xử lý. Hãy kiểm tra status và Location header trong môi trường thực tế.

Kiểm tra:

~~~bash
curl -i http://127.0.0.1:8080/manual
curl -i http://127.0.0.1:8080/manual/
~~~

Nếu nhận **301** ở request đầu, kiểm tra header **Location** và tiếp tục thử URI có dấu **/**.

## 3. Chọn tệp index bằng chỉ thị index

Chỉ thị:

~~~nginx
index index.html;
~~~

có cú pháp:

~~~nginx
index file ...;
~~~

Các đặc điểm:

- Có thể khai báo trong **http**, **server** hoặc **location**.
- Giá trị mặc định là **index.html**.
- Có thể khai báo nhiều tên tệp.
- Nginx kiểm tra tệp theo đúng thứ tự được liệt kê.
- Tên tệp có thể chứa biến.
- Phần tử cuối cùng của danh sách có thể là đường dẫn tuyệt đối.

Ví dụ:

~~~nginx
server {
    root /srv/www/site;
    index index.html index.htm default.html;
}
~~~

Khi client yêu cầu **/docs/**, Nginx lần lượt kiểm tra:

1. **/srv/www/site/docs/index.html**
2. Nếu không có, **/srv/www/site/docs/index.htm**
3. Nếu vẫn không có, **/srv/www/site/docs/default.html**

Tệp đầu tiên phù hợp được chọn. Nginx không ghép nội dung của nhiều tệp index.

### 3.1. Thứ tự danh sách có ý nghĩa

Giả sử thư mục có cả:

~~~text
/srv/www/site/manual/index.html
/srv/www/site/manual/index.htm
~~~

và cấu hình:

~~~nginx
index index.htm index.html;
~~~

Nginx sẽ chọn **index.htm** trước vì nó đứng đầu danh sách. Nếu muốn **index.html** là trang chính, đặt nó trước:

~~~nginx
index index.html index.htm;
~~~

Thứ tự này cũng hữu ích khi triển khai chuyển đổi giữa các tên file mặc định. Hãy xóa hoặc thay đổi tệp cũ sau khi kiểm tra rằng không còn phụ thuộc vào nó.

### 3.2. Khai báo index theo từng location

Có thể dùng index chung cho website và thay đổi ở một khu vực:

~~~nginx
server {
    root /srv/www/site;
    index index.html;

    location /legacy/ {
        index home.html index.html;
    }

    location /docs/ {
        index index.html index.htm;
    }
}
~~~

Ví dụ:

- **/** dùng **index.html**.
- **/legacy/** thử **home.html**, sau đó **index.html**.
- **/docs/** thử **index.html**, sau đó **index.htm**.

Hãy nhớ quy tắc kế thừa: nếu location có khai báo index riêng, danh sách index của location đó là danh sách được sử dụng ở cấp hiện tại. Khai báo rõ những tên tệp cần dùng thay vì giả định một tên từ cấp cha vẫn được cộng thêm.

### 3.3. Dùng biến trong tên index

Tên tệp index có thể chứa biến. Ví dụ một website có trang mặc định theo ngôn ngữ:

~~~nginx
map $http_accept_language $site_language {
    default en;
    ~*^vi vi;
    ~*^en en;
}

server {
    root /srv/www/site;
    index index.$site_language.html index.html;
}
~~~

Nginx thử tệp theo ngôn ngữ được map, rồi fallback về **index.html**.

Cần kiểm soát giá trị biến bằng map hoặc allowlist. Không ghép trực tiếp chuỗi do client gửi vào đường dẫn index nếu giá trị đó chưa được kiểm tra. Mục tiêu là chọn giữa các tệp đã biết, không cho request quyết định một đường dẫn filesystem tùy ý.

### 3.4. Đường dẫn tuyệt đối trong danh sách index

Phần tử cuối của danh sách index có thể là đường dẫn tuyệt đối:

~~~nginx
index index.html index.htm /fallback/index.html;
~~~

Nếu không tìm thấy hai tệp đầu trong thư mục đang yêu cầu, Nginx có thể dùng đường dẫn tuyệt đối ở phần tử cuối. Cách này cần được kiểm thử với cấu trúc filesystem và quyền truy cập của worker process. Chỉ dùng khi có lý do rõ ràng; cấu hình index theo document root thường dễ bảo trì hơn.

## 4. Internal redirect khi tìm thấy tệp index

Một chi tiết quan trọng: khi index module tìm thấy tệp index, Nginx thực hiện **internal redirect**. Request được xử lý lại với URI của tệp index.

Ví dụ:

~~~nginx
server {
    root /srv/www/site;
    index index.html;

    location = / {
        # Xử lý riêng request gốc.
    }

    location / {
        # Xử lý các URI còn lại.
    }

    location ~* \.(?:css|js|png|jpg)$ {
        expires 7d;
    }
}
~~~

Client gửi **GET /**. Nginx tìm thấy **/srv/www/site/index.html**, sau đó thực hiện internal redirect tương đương tới **/index.html**. Nginx tìm location phù hợp lại cho URI mới. Trong ví dụ, URI **/index.html** có thể khớp location **/** hoặc một location regex xử lý phần mở rộng HTML nếu có.

### 4.1. Internal redirect không phải redirect trình duyệt

| Cơ chế | Ai thực hiện? | Client có nhận Location header không? |
| --- | --- | --- |
| HTTP redirect 301/302 | Nginx yêu cầu client truy cập URI khác | Có |
| Internal redirect | Nginx đổi URI xử lý ở bên trong | Không phải redirect HTTP tới client |

Với internal redirect, client vẫn chỉ gửi request ban đầu. Nginx tự chuyển sang URI nội bộ để tiếp tục xử lý.

### 4.2. Vì sao cần chú ý location sau internal redirect?

Nếu request thư mục được bảo vệ ở một location nhưng URI index sau redirect đi vào location khác, cấu hình bảo vệ có thể không được áp dụng như người vận hành dự kiến.

Ví dụ cần kiểm tra:

~~~nginx
server {
    root /srv/www/site;
    index index.html;

    location /private/ {
        auth_basic "Private area";
        auth_basic_user_file /etc/nginx/htpasswd;
    }

    location ~* \.html$ {
        # Nếu location này được chọn sau internal redirect,
        # hãy kiểm tra chính sách xác thực có còn áp dụng không.
    }
}
~~~

Không chỉ kiểm tra URL thư mục. Hãy thử trực tiếp **/private/**, **/private/index.html** và một tệp con như **/private/report.pdf**. Mọi đường truy cập tới cùng nội dung cần tuân thủ cùng chính sách.

Có thể đặt bảo vệ ở cấp server phù hợp, dùng location prefix được thiết kế rõ ràng, hoặc khai báo lại quy tắc trong mọi location có khả năng phục vụ nội dung đó.

### 4.3. Index động như index.php

Một website PHP có thể dùng:

~~~nginx
index index.php index.html;
~~~

Khi request tới thư mục có **index.php**, Nginx internal redirect tới URI PHP. URI mới phải được xử lý bởi location PHP/FastCGI phù hợp.

Không để một location PHP vô tình trả mã nguồn nếu PHP-FPM không hoạt động hoặc cấu hình FastCGI sai. Kiểm tra trực tiếp URI PHP, quyền truy cập và fallback error. Với website chỉ phục vụ tệp tĩnh, không thêm index.php nếu không có handler PHP tương ứng.

## 5. root và alias: ánh xạ URI tới filesystem

Để hiểu index và autoindex, cần biết Nginx tìm thư mục ở đâu.

### 5.1. root nối URI vào document root

Cấu hình:

~~~nginx
server {
    root /srv/www/site;
}
~~~

Nginx tạo đường dẫn bằng cách nối URI vào giá trị **root**.

| URI | Đường dẫn filesystem |
| --- | --- |
| / | /srv/www/site/ |
| /index.html | /srv/www/site/index.html |
| /manual/ | /srv/www/site/manual/ |
| /manual/index.html | /srv/www/site/manual/index.html |
| /downloads/a.zip | /srv/www/site/downloads/a.zip |

Ví dụ:

~~~nginx
location /manual/ {
    root /srv/www/site;
    index index.html;
    autoindex off;
}
~~~

Request **/manual/start.html** ánh xạ tới **/srv/www/site/manual/start.html**.

### 5.2. alias thay thế phần URI khớp location

Chỉ thị **alias** thay thế phần URI khớp location bằng một đường dẫn filesystem khác.

~~~nginx
location /downloads/ {
    alias /srv/storage/public-downloads/;
    index index.html;
    autoindex on;
}
~~~

Request **/downloads/manual.zip** được ánh xạ tới **/srv/storage/public-downloads/manual.zip**.

So sánh:

| Cấu hình | Request URI | Đường dẫn |
| --- | --- | --- |
| root /srv/www/site; | /downloads/a.zip | /srv/www/site/downloads/a.zip |
| alias /srv/storage/files/; trong location /downloads/ | /downloads/a.zip | /srv/storage/files/a.zip |

Với alias, phần khớp **/downloads/** được thay bằng thư mục alias. Hãy đặt dấu **/** cuối location và alias nhất quán để tránh tạo đường dẫn ngoài ý muốn.

### 5.3. Không thay root bằng alias theo cảm tính

Dùng **root** khi cấu trúc filesystem phản ánh URI, ví dụ URI **/assets/logo.svg** tương ứng file **/srv/www/site/assets/logo.svg**.

Dùng **alias** khi một URI công khai ánh xạ tới thư mục khác, ví dụ URI **/downloads/manual.zip** tương ứng file **/mnt/releases/manual.zip**.

Alias được khai báo trong location. Với location regex, alias phải xác định đường dẫn hoàn chỉnh và thường cần dùng capture group đúng cách. Nếu URI có cùng phần prefix với đường dẫn filesystem, root thường đơn giản hơn.

## 6. Phân biệt index, autoindex và try_files

Ba cơ chế có liên quan nhưng giải quyết ba vấn đề khác nhau:

| Directive | Câu hỏi nó trả lời | Hành vi |
| --- | --- | --- |
| **index** | Khi URI là thư mục, tệp mặc định nào được chọn? | Kiểm tra các tên tệp theo thứ tự và internal redirect tới tệp đầu tiên tìm thấy. |
| **autoindex** | Nếu thư mục không có tệp index, có hiển thị danh sách không? | Sinh directory listing nếu bật và request phù hợp. |
| **try_files** | Trong các đường dẫn/tệp ứng viên, mục nào tồn tại? Nếu không có thì làm gì? | Kiểm tra lần lượt file/directory rồi xử lý trong context hiện tại, internal redirect hoặc trả mã lỗi. |

### 6.1. try_files kiểm tra file hoặc directory

Ví dụ:

~~~nginx
location / {
    try_files $uri $uri/ =404;
}
~~~

Nginx kiểm tra tệp tương ứng với URI, sau đó kiểm tra thư mục tương ứng vì ứng viên thứ hai có dấu **/** cuối. Nếu không có ứng viên nào tồn tại, trả **404**.

Với thư mục đã tồn tại, xử lý có thể tiếp tục tới index module và autoindex theo cấu hình.

### 6.2. SPA fallback

Một ứng dụng single-page application thường dùng:

~~~nginx
location / {
    try_files $uri /index.html;
}
~~~

Nếu URI không trỏ tới tệp tồn tại, Nginx chuyển nội bộ về **/index.html** để frontend router xử lý.

Không phải ứng dụng nào cũng nên thêm **$uri/** vào danh sách:

~~~nginx
location / {
    try_files $uri $uri/ /index.html;
}
~~~

Nếu một thư mục thật tồn tại nhưng không có index, ứng viên **$uri/** có thể khiến Nginx tiếp tục xử lý như request thư mục. Khi autoindex tắt, client có thể nhận 403 thay vì SPA fallback. Hãy chỉ kiểm tra thư mục nếu ứng dụng thực sự cần hành vi directory index.

### 6.3. try_files không thay thế index

Ví dụ:

~~~nginx
location / {
    try_files $uri $uri/ =404;
    index index.html index.htm;
    autoindex off;
}
~~~

**try_files** xác định URI có tồn tại dưới dạng file/directory và fallback nếu không tồn tại. **index** tiếp tục chọn tệp mặc định khi request trỏ tới thư mục. **autoindex** quyết định có liệt kê nếu không tìm thấy index hay không.

Không dùng một directive để thay thế chức năng của hai directive còn lại.

## 7. Bật và tắt danh sách thư mục bằng autoindex

Chỉ thị:

~~~nginx
autoindex on;
~~~

có cú pháp:

~~~nginx
autoindex on | off;
~~~

Giá trị mặc định:

~~~nginx
autoindex off;
~~~

Có thể khai báo trong **http**, **server** hoặc **location**.

Khi bật, Nginx tạo directory listing cho request thư mục kết thúc bằng **/** nếu index module không tìm thấy tệp index phù hợp.

Ví dụ:

~~~nginx
location /public-files/ {
    root /srv/www/site;
    autoindex on;
}
~~~

Request **GET /public-files/**, nếu thư mục không có tệp index theo cấu hình, sẽ được trả về dưới dạng directory listing.

### 7.1. autoindex on không phải chức năng upload hoặc file manager

Directory listing cho phép client xem các mục trong thư mục và truy cập URL của chúng. Nó không cung cấp upload, xóa, đổi tên, chỉnh sửa nội dung, quản lý quyền filesystem hoặc phân quyền theo từng tệp dựa trên user của ứng dụng.

Đây là cách trình bày danh sách nội dung có sẵn. Nếu cần quản lý tệp, hãy dùng ứng dụng chuyên dụng với xác thực, phân quyền và audit phù hợp.

### 7.2. autoindex không tự bật đệ quy

Danh sách được tạo cho thư mục đang yêu cầu. Nếu có thư mục con, client có thể mở thư mục con bằng một request khác. Nginx không tự tạo một cây đệ quy chứa toàn bộ nội dung mọi thư mục.

### 7.3. autoindex off không làm tệp trở nên riêng tư

Tắt directory listing chỉ ngăn Nginx tạo danh sách thư mục. Nếu client biết URL chính xác của một tệp công khai, Nginx vẫn có thể phục vụ tệp đó.

Ví dụ:

~~~nginx
location /downloads/ {
    autoindex off;
}
~~~

Không có nghĩa là request **/downloads/manual.zip** bị cấm. Nếu tệp tồn tại và không có quy tắc access nào chặn, request trực tiếp vẫn có thể được phục vụ.

Muốn bảo vệ dữ liệu, phải cấu hình access control cho cả listing và các URL tệp con.

## 8. Các định dạng directory listing

Nginx hỗ trợ chỉ thị:

~~~nginx
autoindex_format html;
~~~

Các định dạng:

| Định dạng | Mục đích |
| --- | --- |
| **html** | Danh sách HTML có thể mở bằng trình duyệt; là mặc định. |
| **xml** | Danh sách XML để hệ thống khác xử lý hoặc biến đổi. |
| **json** | Danh sách JSON cho client/API. |
| **jsonp** | JSONP với callback được chỉ định bằng query argument. |

Chỉ thị **autoindex_format** có từ **Nginx 1.7.9**.

**ngx_http_autoindex_module** thường được build cùng Nginx, nhưng có thể bị loại khỏi binary bằng tùy chọn **--without-http_autoindex_module**. Nếu cấu hình báo **unknown directive autoindex**, kiểm tra **nginx -V** và package/module đang chạy; đừng nhầm lỗi thiếu module với việc directive nằm sai context.

Ví dụ:

~~~nginx
location /artifact-index/ {
    root /srv/www/site;
    autoindex on;
    autoindex_format json;
}
~~~

Khi client truy cập thư mục không có index, Nginx trả directory listing theo JSON.

### 8.1. JSON không biến autoindex thành API quản lý tệp

JSON chỉ thay đổi định dạng biểu diễn danh sách. Nó không thêm authentication, pagination, filtering, search, upload hay permission theo từng bản ghi.

Nếu một ứng dụng dùng JSON listing, vẫn phải kiểm soát quyền truy cập ở location và filesystem. Không để metadata tên tệp, kích thước hoặc thời gian sửa đổi trở thành nguồn rò rỉ thông tin.

### 8.2. JSONP và callback

Khi dùng định dạng **jsonp**, tên callback được lấy từ query argument **callback**. Nếu callback thiếu hoặc rỗng, Nginx dùng JSON.

JSONP là cơ chế cũ dựa trên script callback. Với ứng dụng mới, JSON thông thường thường dễ kiểm soát hơn. Chỉ bật JSONP khi có yêu cầu tương thích cụ thể và đã đánh giá cách callback được sử dụng.

## 9. Điều chỉnh cách hiển thị kích thước và thời gian

Hai directive bổ sung chỉ ảnh hưởng HTML listing.

### 9.1. autoindex_exact_size

~~~nginx
autoindex_exact_size on;
~~~

- Mặc định: **on**.
- **on:** hiển thị kích thước chính xác của tệp.
- **off:** làm tròn kích thước theo KB, MB hoặc GB.

Ví dụ:

~~~nginx
location /downloads/ {
    autoindex on;
    autoindex_exact_size off;
}
~~~

Khi danh sách chứa nhiều file lớn, kích thước làm tròn có thể dễ đọc hơn. Nếu cần kiểm tra chính xác dung lượng, giữ giá trị mặc định hoặc dùng công cụ kiểm kê riêng.

### 9.2. autoindex_localtime

~~~nginx
autoindex_localtime off;
~~~

- Mặc định: **off**.
- **off:** thời gian trong HTML listing được hiển thị theo UTC.
- **on:** thời gian được hiển thị theo múi giờ local của máy Nginx.

Ví dụ:

~~~nginx
location /downloads/ {
    autoindex on;
    autoindex_localtime on;
}
~~~

Nếu nhiều máy chủ ở các múi giờ khác nhau cùng phục vụ nội dung, UTC giúp đối chiếu nhất quán. Nếu người dùng vận hành tại một địa phương, local time có thể dễ đọc hơn.

Hai directive này không thay đổi metadata thực trên filesystem; chúng chỉ điều chỉnh cách HTML listing trình bày thông tin.

## 10. Kiểm soát truy cập vào directory listing

Directory listing có thể tiết lộ tên file và thư mục, cách tổ chức nội dung, tên bản build hoặc phiên bản phát hành, thời gian sửa đổi, kích thước tệp, tệp tạm, tệp backup hoặc tài liệu chưa công bố.

Vì vậy, chỉ bật autoindex cho các thư mục được phép công khai hoặc đã có chính sách bảo vệ.

### 10.1. Bảo vệ bằng HTTP Basic Authentication

Ví dụ:

~~~nginx
location /private-downloads/ {
    alias /srv/storage/private-downloads/;

    autoindex on;
    autoindex_format html;

    auth_basic "Private downloads";
    auth_basic_user_file /etc/nginx/htpasswd;
}
~~~

Nginx yêu cầu username/password khi client truy cập directory listing và các tệp thuộc cùng location.

Tệp **htpasswd** chứa tên người dùng và mật khẩu đã được mã hóa/hash theo định dạng được hỗ trợ. Tạo tệp bằng công cụ phù hợp như **htpasswd** từ Apache HTTP Server utilities; chọn thuật toán hash mạnh được hệ điều hành và Nginx hỗ trợ.

HTTP Basic Authentication chỉ mã hóa credential theo Base64 trong header, không tự mã hóa đường truyền. **Luôn dùng HTTPS** khi truyền Basic Authentication qua mạng không tin cậy.

### 10.2. Giới hạn theo địa chỉ IP

Có thể chỉ cho phép một mạng nội bộ:

~~~nginx
location /internal-files/ {
    alias /srv/storage/internal-files/;

    autoindex on;

    allow 10.20.0.0/16;
    allow 192.0.2.15;
    deny all;
}
~~~

Nginx kiểm tra các quy tắc allow/deny theo thứ tự và dừng ở quy tắc khớp đầu tiên. Trong ví dụ:

- Client thuộc **10.20.0.0/16** được phép.
- Client có IP **192.0.2.15** được phép.
- Các client còn lại bị từ chối.

Hãy bảo đảm Nginx nhìn thấy địa chỉ client đúng. Nếu đứng sau load balancer, **$remote_addr** có thể là IP của proxy; chỉ cấu hình Real IP/trusted proxy khi đã xác định ranh giới tin cậy.

### 10.3. Kết hợp IP và mật khẩu

Theo mặc định, access modules thường yêu cầu các cơ chế cùng cho phép. Ví dụ:

~~~nginx
location /restricted/ {
    alias /srv/storage/restricted/;

    autoindex on;

    allow 10.20.0.0/16;
    deny all;

    auth_basic "Restricted files";
    auth_basic_user_file /etc/nginx/htpasswd;
}
~~~

Với cấu hình này, request cần vượt qua cả giới hạn IP và Basic Authentication.

Nếu muốn **một trong hai** cơ chế là đủ, Nginx có directive **satisfy any**. Hãy dùng có chủ đích vì nó thay đổi logic truy cập:

~~~nginx
location /restricted/ {
    satisfy any;

    allow 10.20.0.0/16;
    deny all;

    auth_basic "Restricted files";
    auth_basic_user_file /etc/nginx/htpasswd;

    autoindex on;
}
~~~

Trong ví dụ, client thuộc mạng allowlist có thể được cho phép theo điều kiện IP; client ngoài mạng cần vượt qua cơ chế xác thực mật khẩu. Kiểm thử cả hai trường hợp trước khi triển khai.

### 10.4. Bảo vệ cả listing lẫn tệp con

Nếu chỉ bảo vệ URL thư mục nhưng một location khác phục vụ tệp con mà không có cùng access control, người dùng có thể bỏ qua trang listing và gọi thẳng URL tệp.

Ví dụ cần thử:

~~~text
/private-downloads/
/private-downloads/manual.zip
/private-downloads/releases/
/private-downloads/releases/build.tar.gz
~~~

Không xem directory listing là lớp bảo mật. Mọi request tới nội dung cần được kiểm tra quyền độc lập theo location và access policy thực tế.

## 11. Ẩn tệp nhạy cảm và nội dung không nên công khai

Một directory listing có thể vô tình làm lộ:

- **.env**
- **.git/**
- **.svn/**
- **backup.zip**
- **database.sql**
- **config.old**
- **debug.log**
- **dump.sql**
- **credentials.txt**

Một quy tắc có thể chặn URI chứa thành phần bắt đầu bằng dấu chấm, ngoại trừ một số đường dẫn well-known được chủ động cho phép:

~~~nginx
location ~ /\.(?!well-known(?:/|$)) {
    deny all;
}
~~~

Đây là một lớp bảo vệ theo URI. Hãy kiểm tra nó với toàn bộ location regex và prefix của website. Một location prefix có modifier **^~** có thể ngăn các location regex được xét sau nó; do đó không thể giả định quy tắc dotfile luôn được áp dụng nếu có cấu hình location ưu tiên khác.

Cách an toàn hơn là:

- Không đặt secret, file backup hoặc repository metadata trong document root.
- Lưu dữ liệu riêng tư ở thư mục ngoài web root.
- Dùng allowlist các loại file có thể phục vụ nếu cần.
- Bảo vệ location chứa tệp bằng auth/allow/deny.
- Kiểm tra URL trực tiếp, không chỉ kiểm tra directory listing.

### 11.1. Tắt autoindex không xóa nội dung khỏi web root

Nếu thư mục có **.env** nhưng autoindex off, người dùng vẫn có thể thử URL trực tiếp **/.env**. Việc tắt listing không chặn request file nếu location và quyền filesystem cho phép.

Đừng dùng autoindex off như một cách giấu dữ liệu nhạy cảm. Dữ liệu không được phép truy cập phải được đặt ngoài document root hoặc bị access policy chặn.

### 11.2. Quyền filesystem của worker process

Nginx worker cần quyền phù hợp để đọc tệp và duyệt thư mục:

- Cần quyền **read** trên file để gửi nội dung.
- Cần quyền **execute/search** trên từng thư mục cha để đi qua đường dẫn.
- Để tạo directory listing, worker thường cần quyền đọc và execute trên thư mục.
- Không cấp quyền ghi cho Nginx worker nếu chỉ cần phục vụ nội dung tĩnh.

Nếu Nginx trả 403 dù file tồn tại, kiểm tra owner/group, mode, ACL, quyền thư mục cha và SELinux/AppArmor nếu hệ thống sử dụng.

### 11.3. Symlink và giới hạn của disable_symlinks

Chỉ thị **disable_symlinks** có thể kiểm soát việc mở đường dẫn chứa symbolic link ở một số hệ điều hành hỗ trợ. Tuy nhiên, tài liệu Nginx ghi rõ autoindex module hiện **bỏ qua disable_symlinks**.

Do đó, nếu directory listing nằm trong cây thư mục có symlink, không dựa vào directive này để bảo đảm listing không đi qua symlink. Hãy kiểm soát cây filesystem, quyền sở hữu, vị trí lưu dữ liệu và các đường dẫn được phép công khai.

## 12. Cấu hình mẫu: website tĩnh chỉ dùng index

Một website công khai thường không cần directory listing.

~~~nginx
server {
    listen 8080;
    server_name static.example.test;

    root /srv/www/static-site;
    index index.html index.htm;

    location / {
        autoindex off;
        try_files $uri $uri/ =404;
    }

    location ~ /\.(?!well-known(?:/|$)) {
        deny all;
    }
}
~~~

Kết quả kỳ vọng:

| Request | Kết quả |
| --- | --- |
| / | Trả index.html nếu tồn tại. |
| /about/ | Trả tệp index của thư mục about nếu tồn tại. |
| /assets/logo.svg | Trả file nếu tồn tại. |
| /missing.html | 404 nếu không tồn tại. |
| /empty-directory/ | 403 nếu thư mục tồn tại nhưng không có index và autoindex tắt. |
| /.env | Bị từ chối bởi location dotfile. |

Đây là cấu hình khởi đầu. Nếu có PHP/FastCGI, upstream, auth hoặc location regex khác, cần đánh giá lại location matching và internal redirect.

## 13. Cấu hình mẫu: thư mục tải xuống có bảo vệ

Một kho tài liệu nội bộ có thể dùng alias để ánh xạ URL công khai tới thư mục lưu trữ riêng.

~~~nginx
server {
    listen 443 ssl;
    server_name files.example.com;

    ssl_certificate /etc/nginx/tls/files-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/files-privkey.pem;

    location /downloads/ {
        alias /srv/storage/releases/;

        index index.html;
        autoindex on;
        autoindex_format html;
        autoindex_exact_size off;
        autoindex_localtime off;

        auth_basic "Release downloads";
        auth_basic_user_file /etc/nginx/htpasswd;

        add_header Cache-Control "no-store";
    }

    location ~ /\.(?!well-known(?:/|$)) {
        deny all;
    }
}
~~~

Ví dụ này:

- Chỉ bật listing tại **/downloads/**.
- Tệp được lấy từ **/srv/storage/releases/**.
- Nếu có **index.html**, Nginx trả index thay vì danh sách.
- Nếu không có index, Nginx tạo listing HTML.
- Listing và tệp trong location đều yêu cầu Basic Authentication.
- Response được gắn **Cache-Control: no-store** để tránh lưu cache ngoài ý muốn.
- Đường dẫn dotfile bị chặn bởi quy tắc riêng; cần kiểm tra location matching để bảo đảm không bị prefix khác bỏ qua.

Không bật directory listing trên một thư mục chứa dữ liệu người dùng tùy ý, file upload chưa kiểm duyệt hoặc bản backup nhạy cảm.

## 14. Cấu hình mẫu: chỉ liệt kê một khu vực công khai

Nếu có một thư mục public để tải tài liệu, có thể bật listing riêng và giữ các phần khác tắt:

~~~nginx
server {
    listen 8080;
    server_name downloads.example.test;

    root /srv/www/site;
    index index.html;

    location / {
        autoindex off;
        try_files $uri $uri/ =404;
    }

    location /public-artifacts/ {
        autoindex on;
        autoindex_format html;
        autoindex_exact_size off;
        autoindex_localtime off;

        add_header Cache-Control "no-store";
    }
}
~~~

Chỉ **/public-artifacts/** được bật listing. Những location khác không tự động hiển thị thư mục.

Nếu muốn giới hạn IP:

~~~nginx
location /public-artifacts/ {
    autoindex on;

    allow 198.51.100.0/24;
    deny all;
}
~~~

Dải IP trong ví dụ là địa chỉ tài liệu minh họa, hãy thay bằng CIDR thực tế được phép truy cập. Đừng sử dụng IP do client gửi trong X-Forwarded-For nếu proxy phía trước chưa được xác thực.

## 15. Log và chẩn đoán request index/autoindex

Một access log cơ bản:

~~~nginx
http {
    log_format static_files
        'time=$time_iso8601 '
        'remote=$remote_addr '
        'request="$request" '
        'uri="$uri" '
        'status=$status '
        'bytes=$body_bytes_sent '
        'request_time=$request_time '
        'referer="$http_referer"';

    server {
        listen 8080;
        server_name static.example.test;

        access_log /var/log/nginx/static-files.log static_files;

        root /srv/www/site;
        index index.html index.htm;
    }
}
~~~

Các biến hữu ích:

| Biến | Ý nghĩa |
| --- | --- |
| **$request** | Dòng request client gửi ban đầu. |
| **$uri** | URI hiện tại sau các xử lý/rewrite nội bộ; có thể khác URI ban đầu. |
| **$status** | HTTP status Nginx trả cho client. |
| **$body_bytes_sent** | Số byte response body đã gửi, không tính response headers. |
| **$request_time** | Thời gian xử lý request. |
| **$remote_addr** | Địa chỉ client theo góc nhìn Nginx, có thể đã được Real IP module điều chỉnh. |
| **$http_referer** | Referer client gửi, nếu có. |

Nếu index module thực hiện internal redirect, **$uri** ở thời điểm log có thể là URI tệp index, còn **$request** vẫn thể hiện request ban đầu. Đây là cách hữu ích để nhận biết request thư mục đã được chuyển tới file nào.

### 15.1. Các mã HTTP thường gặp

| Status | Tình huống có thể gặp | Kiểm tra |
| ---: | --- | --- |
| 200 | Tệp index hoặc directory listing được trả thành công | Kiểm tra URI, index và autoindex. |
| 301 | URI thư mục được chuẩn hóa thêm dấu / hoặc có redirect cấu hình | Kiểm tra Location header và request theo sau. |
| 304 | Client cache có bản nội dung chưa thay đổi | Kiểm tra ETag/Last-Modified và cache policy. |
| 401 | Basic Authentication yêu cầu đăng nhập hoặc thông tin sai | Kiểm tra auth_basic và htpasswd. |
| 403 | Thư mục không có index và autoindex tắt, hoặc access/permission bị từ chối | Kiểm tra autoindex, allow/deny, auth và filesystem permissions. |
| 404 | Tệp hoặc thư mục không tồn tại, hoặc try_files trả 404 | Kiểm tra root/alias và đường dẫn thực. |
| 500 | Lỗi nội bộ hoặc module/logic xử lý khác | Kiểm tra error log. |

Không kết luận 403 luôn là do autoindex off. Nó cũng có thể do deny rule, Basic Authentication, quyền file/thư mục, SELinux hoặc cấu hình location.

### 15.2. Kiểm tra cấu hình hiệu lực

~~~bash
# Kiểm tra cấu hình và file được nạp.
sudo nginx -t

# In cấu hình đang được Nginx nạp.
sudo nginx -T

# Reload sau khi kiểm tra thành công.
sudo nginx -s reload
~~~

Dùng **nginx -T** để tìm server khai báo root, index có hiệu lực, location bật autoindex, quy tắc allow/deny và auth_basic, regex location có thể được chọn sau internal redirect, include file có ghi đè cấu hình dự kiến hay không.

Chỉ reload sau khi **nginx -t** thành công. Trong container, đường dẫn và cách reload có thể khác; chạy lệnh đúng instance đang phục vụ.

## 16. Lab: chọn index và bật directory listing có kiểm soát

Lab dùng Nginx local và một cây thư mục tĩnh. Các lệnh dưới đây giả định môi trường Linux và quyền tạo thư mục dưới **/srv/www**.

### 16.1. Chuẩn bị cây thư mục

~~~bash
sudo mkdir -p /srv/www/site/manual
sudo mkdir -p /srv/www/site/downloads
sudo mkdir -p /srv/www/site/empty
sudo mkdir -p /srv/storage/private-downloads

printf '<h1>Home page</h1>\n' | sudo tee /srv/www/site/index.html
printf '<h1>Manual home</h1>\n' | sudo tee /srv/www/site/manual/index.html
printf 'Guide file\n' | sudo tee /srv/www/site/manual/guide.txt
printf 'Public artifact\n' | sudo tee /srv/www/site/downloads/build.txt
printf 'Private artifact\n' | sudo tee /srv/storage/private-downloads/internal.zip
~~~

Cây thư mục kỳ vọng:

~~~text
/srv/www/site/
├── index.html
├── manual/
│   ├── index.html
│   └── guide.txt
├── downloads/
│   └── build.txt
└── empty/

/srv/storage/private-downloads/
└── internal.zip
~~~

Cấp quyền đọc phù hợp cho Nginx worker và quyền duyệt các thư mục cha. Không dùng chmod rộng như 777 để giải quyết lỗi permission.

### 16.2. Cấu hình Nginx

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name localhost;

    root /srv/www/site;
    index index.html index.htm;

    location / {
        autoindex off;
        try_files $uri $uri/ =404;
    }

    location /downloads/ {
        autoindex on;
        autoindex_format html;
        autoindex_exact_size off;
        autoindex_localtime off;
    }

    location /private-downloads/ {
        alias /srv/storage/private-downloads/;

        autoindex on;
        autoindex_format html;

        auth_basic "Lab private downloads";
        auth_basic_user_file /etc/nginx/htpasswd-lab;
    }
}
~~~

Trong lab này:

- **/** dùng index của website.
- **/manual/** có index nên trả trang manual.
- **/downloads/** không có index nên hiển thị listing.
- **/empty/** không có index và autoindex off nên thường trả 403.
- **/private-downloads/** hiển thị listing sau khi xác thực Basic Auth.

### 16.3. Tạo file mật khẩu lab

Dùng tiện ích **htpasswd** nếu đã cài Apache HTTP Server utilities:

~~~bash
sudo htpasswd -c /etc/nginx/htpasswd-lab labuser
~~~

Lệnh yêu cầu nhập mật khẩu. File htpasswd chứa hash mật khẩu, không lưu mật khẩu dạng rõ. Bảo đảm worker Nginx có quyền đọc file nhưng người dùng không liên quan không có quyền đọc/ghi.

Nếu môi trường chưa có htpasswd, cài công cụ phù hợp theo hệ điều hành hoặc tạo file bằng một phương thức hash được Nginx hỗ trợ. Không dùng scheme PLAIN hoặc SHA-1 không salt cho mật khẩu mới.

### 16.4. Kiểm tra cấu hình

~~~bash
sudo nginx -t
sudo nginx -T
sudo nginx -s reload
~~~

Nếu Nginx đang chạy trong container, dùng đúng lệnh kiểm tra/reload của container đó. Không ghi đè file cấu hình production để làm lab.

### 16.5. Thử chọn index

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/manual/
~~~

Kết quả mong đợi:

- **/** trả HTML của Home page.
- **/manual/** trả HTML của Manual home.
- Listing không xuất hiện vì index file đã tồn tại.

### 16.6. Thử autoindex

~~~bash
curl -i http://127.0.0.1:8080/downloads/
~~~

Kết quả mong đợi: status 200 và HTML listing có mục **build.txt**.

Thử định dạng JSON bằng một location lab riêng hoặc thay tạm:

~~~nginx
location /downloads/ {
    autoindex on;
    autoindex_format json;
}
~~~

Sau khi kiểm tra cú pháp và reload, request **/downloads/** phải trả listing dạng JSON.

### 16.7. Thử autoindex off

~~~bash
curl -i http://127.0.0.1:8080/empty/
~~~

Kết quả mong đợi: thường là **403 Forbidden** vì thư mục tồn tại nhưng không có index và autoindex bị tắt.

Đổi tạm:

~~~nginx
location /empty/ {
    autoindex on;
}
~~~

Sau khi kiểm tra/reload, request **/empty/** có thể trả listing rỗng hoặc danh sách không có file. Ghi nhận khác biệt giữa directory listing rỗng và directory listing bị cấm.

### 16.8. Thử Basic Authentication

~~~bash
# Không gửi credential.
curl -i http://127.0.0.1:8080/private-downloads/

# Gửi credential lab.
curl -i -u labuser http://127.0.0.1:8080/private-downloads/
~~~

Kết quả mong đợi:

- Không có credential hợp lệ: **401 Unauthorized**.
- Có credential hợp lệ: listing hoặc nội dung file được trả về.

Lab dùng HTTP loopback. Nếu thử Basic Authentication qua mạng, hãy dùng HTTPS.

### 16.9. Thử truy cập trực tiếp tệp con

~~~bash
curl -i http://127.0.0.1:8080/downloads/build.txt
curl -i http://127.0.0.1:8080/empty/
~~~

So sánh:

- **autoindex off** ngăn liệt kê thư mục.
- Tệp có URL trực tiếp vẫn có thể truy cập nếu location và filesystem cho phép.
- Quyền truy cập file phải được kiểm soát riêng, không dựa vào việc người dùng có nhìn thấy listing hay không.

### 16.10. Thử internal redirect và location

Thêm log format có cả **$request** và **$uri**:

~~~nginx
log_format index_lab
    'request="$request" uri="$uri" status=$status';

access_log /var/log/nginx/index-lab.log index_lab;
~~~

Gọi:

~~~bash
curl -i http://127.0.0.1:8080/manual/
~~~

Đối chiếu log. Request ban đầu là **/manual/**; URI hiện tại ở thời điểm ghi log có thể là **/manual/index.html** sau internal redirect.

## 17. Troubleshooting: lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Request thư mục trả 403 | Không tìm thấy index và autoindex off | Kiểm tra index, autoindex và error log. |
| Đã khai báo index nhưng vẫn 403 | Sai tên file, sai root/alias hoặc worker không đọc được file | Kiểm tra đường dẫn filesystem và quyền. |
| Listing không xuất hiện | autoindex chưa bật, request không kết thúc bằng / hoặc index file tồn tại | Kiểm tra URI, location và thứ tự index. |
| Listing xuất hiện ở thư mục không mong muốn | autoindex được bật ở cấp http/server hoặc location quá rộng | Dùng nginx -T để tìm directive kế thừa. |
| Index đúng nhưng cache/header không đúng | Internal redirect chọn location khác | Kiểm tra location cho URI tệp index và log $uri. |
| Request /manual trả 301 | Nginx chuẩn hóa URI thư mục sang có dấu / | Kiểm tra Location và thử /manual/. |
| Tệp con truy cập được dù listing tắt | autoindex off không chặn file URL trực tiếp | Thêm access control cho location phục vụ file. |
| Alias trả 404 | Ghép sai URI và filesystem path, thiếu hoặc lệch dấu / | Tính đường dẫn alias sau khi thay prefix. |
| Root trả sai thư mục | root nối toàn bộ URI vào document root | So sánh URI với filesystem path. |
| Basic Auth không hiện | Request vào location khác không có auth_basic | Kiểm tra location matching và internal redirect. |
| Basic Auth trả 401 liên tục | Sai username/password, file hash không hỗ trợ hoặc Nginx không đọc được file | Kiểm tra htpasswd, error log và quyền file. |
| Allow/deny chặn nhầm người dùng | Nginx nhìn thấy IP proxy thay vì client | Kiểm tra trusted proxy và Real IP. |
| Dotfile vẫn truy cập được | Regex location không được chọn hoặc prefix ^~ bỏ qua regex | Kiểm tra thứ tự/ưu tiên location. |
| Symlink làm lộ dữ liệu | autoindex module bỏ qua disable_symlinks | Kiểm soát filesystem và không để symlink trỏ ra ngoài vùng công khai. |
| Nginx báo unknown directive autoindex | Build thiếu autoindex module | Kiểm tra nginx -V và package/module. |
| Listing JSON không hoạt động | Phiên bản cũ hơn 1.7.9 hoặc module không có | Kiểm tra phiên bản và autoindex_format. |
| SPA route trả 403 thay vì index.html | try_files tìm thấy thư mục qua $uri/ rồi chuyển sang xử lý directory | Cân nhắc bỏ ứng viên $uri/ nếu route không cần directory semantics. |
| File index PHP trả nội dung sai | Internal redirect không vào handler PHP đúng | Kiểm tra location PHP/FastCGI và bảo đảm không phục vụ mã nguồn. |

### Quy trình chẩn đoán

1. Ghi lại URI chính xác, bao gồm dấu **/** cuối.
2. Kiểm tra virtual server và location được chọn.
3. Kiểm tra **root** hoặc **alias** để xác định đường dẫn filesystem.
4. Kiểm tra danh sách **index** theo đúng thứ tự.
5. Kiểm tra file index có tồn tại và worker có quyền đọc không.
6. Nếu index tồn tại, kiểm tra internal redirect và location của URI tệp.
7. Nếu không có index, kiểm tra **autoindex on/off**.
8. Kiểm tra access control áp dụng cho cả listing và file URL trực tiếp.
9. Đối chiếu 403/404/401 với error log và access log.
10. Kiểm tra dotfile, symlink, file backup và quyền thư mục cha.
11. Chạy **nginx -t** và **nginx -T** để xác nhận cấu hình hiệu lực.
12. Sau khi sửa, kiểm thử cả URL thư mục, URL index trực tiếp và URL tệp con.

## 18. Checklist trước khi bật directory listing trên production

### Nội dung

- Chỉ bật listing ở các thư mục được phê duyệt.
- Kiểm tra không có secret, backup, dump, log hoặc file tạm trong cây thư mục.
- Xác định có index file hay listing là hành vi mong muốn.
- Kiểm tra các thư mục con và nội dung mà người dùng có thể truy cập tiếp.
- Chọn HTML/JSON/XML theo nhu cầu thực tế.

### Access control

- Quy định ai được xem listing.
- Quy định ai được tải từng tệp.
- Dùng HTTPS khi Basic Authentication.
- Kiểm tra allow/deny và trusted proxy.
- Kiểm tra internal redirect không làm rơi access policy.
- Không xem autoindex off là một cơ chế bảo vệ file.

### Filesystem

- Nginx worker chỉ có quyền đọc/duyệt cần thiết.
- Dữ liệu riêng tư nằm ngoài document root nếu có thể.
- Kiểm tra symbolic links và quyền sở hữu.
- Không cấp quyền ghi cho worker nếu không cần.
- Kiểm tra file backup và dotfile.

### Vận hành

- Ghi log request URI, status và thời gian phù hợp.
- Không log thông tin nhạy cảm trong tên file hoặc query string nếu không cần.
- Xác nhận cache policy của directory listing và nội dung riêng tư.
- Theo dõi 401/403/404 tăng bất thường.
- Kiểm thử sau mỗi thay đổi location/index/auth.

## 19. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài 1. Chọn index theo thứ tự

Một thư mục có ba file: **index.htm**, **index.html**, **default.html**. Viết cấu hình để Nginx ưu tiên **index.html**, sau đó **index.htm**, cuối cùng **default.html**. Giải thích kết quả nếu cả ba cùng tồn tại.

### Bài 2. Tìm nguyên nhân 403

Một request tới **/manual/** trả 403. Hãy lập danh sách kiểm tra:

- Thư mục có tồn tại không?
- Index file nào được cấu hình?
- File index có tồn tại và worker có đọc được không?
- autoindex có bật không?
- allow/deny hoặc auth có chặn không?
- root/alias ánh xạ tới đâu?

### Bài 3. So sánh root và alias

Với request **/downloads/file.zip**, hãy tính filesystem path trong hai trường hợp:

1. **root /srv/www/site;**
2. **location /downloads/** dùng **alias /srv/files/**.

Giải thích vì sao hai đường dẫn kết quả khác nhau.

### Bài 4. Bảo vệ directory listing

Một thư mục release chứa file công khai và file nội bộ. Hãy đề xuất cấu trúc filesystem và location để chỉ người có quyền mới xem listing/tải file nội bộ. Giải thích vì sao tắt autoindex không đủ.

### Bài 5. Internal redirect

Một request **/docs/** tìm thấy **index.html**. Mô tả internal redirect tới URI nào và vì sao Nginx cần tìm location phù hợp lại. Nêu rủi ro nếu location mới không có cùng access control.

### Bài 6. SPA fallback

Một SPA dùng:

~~~nginx
try_files $uri $uri/ /index.html;
~~~

Một thư mục thật tồn tại nhưng không có index. Giải thích vì sao request có thể đi vào xử lý directory thay vì fallback. Viết phương án phù hợp khi ứng dụng không cần kiểm tra directory.

### Bài 7. JSON autoindex

Viết cấu hình để thư mục **/artifacts/** trả listing dạng JSON, kích thước file làm tròn trong HTML nếu sau này đổi về HTML và thời gian dùng UTC. Nêu rõ directive nào chỉ tác động HTML.

### Bài 8. Access control theo IP

Một directory listing chỉ dành cho mạng **10.20.0.0/16** và một địa chỉ quản trị **192.0.2.10**. Viết allow/deny đúng thứ tự và giải thích quy tắc khớp đầu tiên.

### Bài 9. Tệp ẩn và symlink

Một thư mục listing có **.env**, **backup.sql** và symlink tới thư mục ngoài document root. Hãy giải thích các lớp kiểm soát cần có. Vì sao không dựa riêng vào autoindex off hoặc disable_symlinks?

### Câu hỏi tự kiểm tra

1. Chỉ thị index có giá trị mặc định là gì?
2. Nginx kiểm tra nhiều tên index theo thứ tự nào?
3. Index module xử lý request kết thúc bằng ký tự nào?
4. Tìm thấy index file có gây internal redirect không?
5. Internal redirect khác HTTP 301/302 ở điểm nào?
6. Vì sao cần kiểm tra location của URI index sau redirect?
7. autoindex mặc định bật hay tắt?
8. Khi nào autoindex tạo directory listing?
9. autoindex off có chặn URL tệp trực tiếp không?
10. autoindex_format hỗ trợ những định dạng nào?
11. autoindex_exact_size và autoindex_localtime tác động tới định dạng nào?
12. root nối URI vào đường dẫn như thế nào?
13. alias thay thế phần nào của URI?
14. try_files có thể kiểm tra thư mục bằng cách nào?
15. Vì sao thêm $uri/ vào SPA fallback có thể gây hành vi không mong muốn?
16. Vì sao phải bảo vệ cả listing và URL tệp con?
17. Basic Authentication có mã hóa credential trên đường truyền không?
18. allow/deny được kiểm tra theo thứ tự nào?
19. Vì sao Nginx có thể nhìn thấy IP của load balancer thay vì client?
20. Tại sao autoindex module bỏ qua disable_symlinks là điều cần lưu ý?
21. Cần quyền filesystem nào để đọc file và liệt kê thư mục?
22. Những trường hợp nào thường dẫn tới 403, 404 và 401?

## 20. Kiến thức cần ghi nhớ

- **index** chọn tệp mặc định cho request thư mục kết thúc bằng dấu **/**. Nginx kiểm tra các tên theo thứ tự khai báo; mặc định là **index.html**.
- Khi tìm thấy tệp index, Nginx thực hiện **internal redirect** tới URI tệp đó và có thể chọn location khác để xử lý.
- **autoindex** tạo directory listing khi không tìm thấy index và được bật. Giá trị mặc định là **off**.
- **autoindex_format** hỗ trợ HTML, XML, JSON và JSONP từ Nginx 1.7.9.
- **autoindex_exact_size** và **autoindex_localtime** chỉ điều chỉnh cách HTML listing hiển thị kích thước và thời gian.
- **root** nối URI vào document root; **alias** thay thế phần URI khớp location bằng đường dẫn khác.
- **try_files** kiểm tra file/directory ứng viên và fallback; nó không thay thế chức năng chọn index hoặc sinh listing.
- Tắt autoindex chỉ tắt danh sách thư mục. File URL trực tiếp vẫn có thể truy cập nếu access policy cho phép.
- Bảo vệ listing và các file con bằng auth, allow/deny, quyền filesystem và cấu trúc lưu trữ phù hợp.
- Không để secret, backup, database dump hoặc repository metadata trong vùng công khai.
- Kiểm tra symlink vì autoindex module hiện bỏ qua disable_symlinks.
- Dùng **nginx -t**, **nginx -T**, curl và log để xác minh location, internal redirect, filesystem path và HTTP status.

### Tài liệu chính thức để đối chiếu

- Nginx — Index module: https://nginx.org/en/docs/http/ngx_http_index_module.html
- Nginx — Autoindex module: https://nginx.org/en/docs/http/ngx_http_autoindex_module.html
- Nginx — Core module (root, alias, try_files, disable_symlinks): https://nginx.org/en/docs/http/ngx_http_core_module.html
- Nginx — How nginx processes a request: https://nginx.org/en/docs/http/request_processing.html
- Nginx — HTTP access module: https://nginx.org/en/docs/http/ngx_http_access_module.html
- Nginx — HTTP Basic Authentication module: https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html
- Nginx — Building nginx from sources: https://nginx.org/en/docs/configure.html

Các đường dẫn filesystem, hostname, IP và tài khoản trong ví dụ chỉ để minh họa. Khi triển khai, đối chiếu cấu hình thực tế, quyền của Nginx worker, thứ tự location và chính sách bảo mật của thư mục được công khai.
