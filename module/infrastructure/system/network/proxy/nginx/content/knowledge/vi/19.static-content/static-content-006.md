# Định tuyến ứng dụng SPA và tránh trả HTML cho tài nguyên bị thiếu

Ứng dụng Single Page Application (SPA) thường dùng client-side router để điều hướng giữa các màn hình mà không tải lại toàn bộ trang. Khi người dùng mở trực tiếp một URL như `/projects/42` hoặc refresh trang đó, trình duyệt gửi request tới Nginx. URL này có thể không tương ứng với một file hay thư mục thật trên máy chủ, dù đó là route hợp lệ trong ứng dụng. Nginx cần trả về `index.html` để JavaScript của SPA khởi động và xử lý route.

Vấn đề xuất hiện khi dùng fallback quá rộng. Nếu file JavaScript, CSS, ảnh hoặc font bị thiếu mà Nginx cũng trả `index.html`, trình duyệt nhận HTML ở nơi mong đợi một tài nguyên tĩnh. Request có thể mang HTTP 200 nên lỗi triển khai bị che khuất; ứng dụng sau đó báo lỗi MIME type, lỗi tải chunk hoặc giao diện trắng. Một cấu hình SPA tốt cần phân biệt **route do client xử lý**, **API do backend xử lý** và **tài nguyên tĩnh phải tồn tại trên đĩa**.

Bài học thuộc chương **Nội dung tĩnh** của module **NETWORK_PROXY_NGINX**. Bạn sẽ thực hành cấu hình Nginx phục vụ build SPA, định tuyến history mode, tách API/assets, trả 404 đúng cho tài nguyên thiếu, quản lý cache khi deploy và kiểm thử bằng curl cùng Developer Tools.

Sau bài học, bạn có thể:
- Giải thích vì sao refresh một route SPA có thể trả 404 nếu Nginx không có fallback.
- Cấu hình `try_files` để route hợp lệ của client nhận `index.html`.
- Tách prefix API và thư mục assets khỏi fallback của SPA.
- Bảo đảm file JS/CSS/ảnh/font bị thiếu trả HTTP 404 thay vì HTML với HTTP 200.
- Thiết lập cache phù hợp cho HTML shell và file assets có content hash.
- Chẩn đoán lỗi MIME, cache cũ, build thiếu file và sai đường dẫn deploy.
## 1. Vì sao SPA cần fallback ở web server?

### 1.1. Client-side routing và history mode

SPA thường tải một HTML shell ban đầu, sau đó JavaScript khởi tạo router. Router đọc pathname và hiển thị màn hình tương ứng. Ví dụ:

| URL | Route do ứng dụng xử lý |
|---|---|
| `/` | Trang chủ |
| `/projects` | Danh sách dự án |
| `/projects/42` | Chi tiết dự án |
| `/settings/profile` | Cài đặt hồ sơ |

Khi điều hướng bằng liên kết nội bộ, JavaScript có thể dùng History API để đổi URL mà không gửi request tải trang mới. Nhưng khi người dùng dán URL `/projects/42` vào thanh địa chỉ, mở bookmark hoặc refresh, trình duyệt gửi một HTTP request mới tới Nginx.

Nếu Nginx tìm file `/projects/42` trong document root và không thấy, nó có thể trả 404. Server không tự biết đây là route hợp lệ bên trong JavaScript application.

### 1.2. Luồng request khi refresh một route

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant N as Nginx
    participant F as Filesystem
    participant A as SPA application
    B->>N: GET /projects/42
    N->>F: Tìm file /projects/42
    F-->>N: Không có file tương ứng
    N->>F: Dùng fallback /index.html
    F-->>N: index.html
    N-->>B: 200 text/html
    B->>B: Tải JS/CSS và khởi tạo SPA
    B->>A: Router xử lý /projects/42
    A-->>B: Hiển thị màn hình dự án
~~~

Fallback chỉ giúp browser nhận được ứng dụng để router chạy. Nó không chứng minh route đó tồn tại hoặc người dùng có quyền truy cập. Router và backend vẫn phải xử lý route không hợp lệ, authentication và authorization.

### 1.3. Hash routing và history routing

Hai kiểu URL thường gặp:

- **Hash routing:** route nằm sau dấu `#`, ví dụ `/#/projects/42`. Phần fragment không được gửi trong HTTP request nên server thường chỉ nhận `/`. Cách này ít cần rewrite phía server.
- **History routing:** route nằm trong pathname, ví dụ `/projects/42`. URL gọn và dễ chia sẻ hơn, nhưng server phải fallback tới HTML shell cho những route ứng dụng hợp lệ.

Bài học tập trung vào history routing, vì đây là trường hợp cần định tuyến SPA ở Nginx.

## 2. Ba loại request cần được phân biệt

Nginx không nên xử lý mọi URL theo cùng một fallback. Hãy xác định nhóm request dựa trên prefix và hợp đồng URL của ứng dụng.

| Nhóm | Ví dụ | Hành vi đúng khi không tìm thấy |
|---|---|---|
| SPA route | `/projects/42` | Trả `index.html` để client router xử lý |
| API | `/api/projects/42` | Chuyển tới backend; backend quyết định 404/401/403 |
| Static asset | `/assets/app.a81c2.js` | Trả file nếu tồn tại, nếu thiếu thì HTTP 404 |
| File tĩnh ở root | `/favicon.ico`, `/robots.txt` | Trả file hoặc 404 |
| Health endpoint | `/healthz` | Trả trạng thái health đã định nghĩa |

Nếu request API bị chuyển thành HTML, client có thể báo lỗi parse JSON hoặc lỗi content type. Nếu asset bị chuyển thành HTML, browser có thể từ chối thực thi script hoặc stylesheet. Vì vậy, route API và static assets cần location riêng trước khi định nghĩa fallback cho SPA.

## 3. try_files và cơ chế fallback

### 3.1. Cú pháp cơ bản

Directive `try_files` kiểm tra các đường dẫn theo thứ tự:

~~~nginx
location / {
    try_files $uri $uri/ /index.html;
}
~~~

Nginx lần lượt:

1. Kiểm tra file tương ứng với `$uri` trong document root.
2. Kiểm tra thư mục tương ứng với `$uri/`.
3. Nếu không có mục nào khớp, thực hiện internal redirect tới `/index.html`.

Internal redirect diễn ra bên trong Nginx; trình duyệt vẫn giữ URL đang mở, chẳng hạn `/projects/42`. Nginx phục vụ nội dung HTML shell tại URL đó để router của SPA đọc pathname ban đầu.

Với ứng dụng chỉ dùng file và không cần xử lý URL tương ứng với thư mục thật, có thể dùng dạng ngắn:

~~~nginx
location / {
    try_files $uri /index.html;
}
~~~

Dạng có `$uri/` phù hợp khi ứng dụng có thư mục thật cần được phục vụ theo index file. Chọn theo cấu trúc build và quy ước URL của ứng dụng.

### 3.2. Tham số cuối của try_files

Tham số cuối có thể là URI để internal redirect hoặc mã trả lỗi. Ví dụ:

~~~nginx
location ^~ /assets/ {
    try_files $uri =404;
}
~~~

Nếu file không tồn tại, Nginx trả 404 ngay. Trong khi đó:

~~~nginx
location / {
    try_files $uri $uri/ /index.html;
}
~~~

sẽ chuyển request chưa khớp file/thư mục sang SPA shell. Hai hành vi này giải quyết hai loại URL khác nhau.

### 3.3. Không dùng fallback toàn cục cho mọi lỗi 404

Một cấu hình dễ gây lỗi là:

~~~nginx
# Không áp dụng chung cho mọi request của site:
error_page 404 /index.html;
~~~

Cách này có thể biến 404 của API, ảnh, file tải xuống hoặc endpoint khác thành HTML. Hơn nữa, cấu hình error page có thể tác động tới nhiều location ngoài phạm vi route SPA mà bạn dự định.

Ưu tiên đặt fallback trong đúng location phục vụ route client. Đặt API và assets ở location riêng, dùng `try_files ... =404` cho tài nguyên tĩnh.
## 4. Cấu hình Nginx đầy đủ cho SPA

Giả sử bản build được triển khai tại `/srv/www/portal/current` với cấu trúc:

~~~text
/srv/www/portal/current/
├── index.html
├── favicon.ico
├── robots.txt
└── assets/
    ├── app.8f31a2.js
    ├── app.12bc09.css
    └── logo.7aa201.svg
~~~

Một cấu hình mẫu:

~~~nginx
upstream portal_api {
    server 10.50.0.21:8080;
    server 10.50.0.22:8080;
}

server {
    listen 80;
    server_name portal.example.test;

    root /srv/www/portal/current;
    index index.html;

    location = /healthz {
        default_type text/plain;
        return 200 "ok\n";
    }

    location ^~ /api/ {
        proxy_pass http://portal_api;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location = /index.html {
        try_files $uri =404;
        add_header Cache-Control "no-cache" always;
        add_header X-Content-Type-Options "nosniff" always;
    }

    location ^~ /assets/ {
        try_files $uri =404;
        add_header Cache-Control "public, max-age=31536000, immutable";
        add_header X-Content-Type-Options "nosniff" always;
    }

    location = /favicon.ico {
        try_files $uri =404;
    }

    location = /robots.txt {
        try_files $uri =404;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

Đây là ví dụ HTTP để minh họa routing. Khi triển khai HTTPS, cấu hình listener/certificate phù hợp cho domain. Thay hostname, IP backend và document root bằng giá trị của môi trường thực tế.

### 4.1. Vì sao location API dùng ^~?

`location ^~ /api/` chọn prefix này và ngăn Nginx tiếp tục xét các regex location. Điều đó giúp request API không bị một regex bắt phần mở rộng file hoặc quy tắc khác làm lệch khỏi backend.

`proxy_pass http://portal_api;` không có URI phía sau hostname nên giữ URI request theo quy tắc proxy_pass không kèm URI. Nếu viết:

~~~nginx
location ^~ /api/ {
    proxy_pass http://portal_api/;
}
~~~

Nginx thay phần URI khớp prefix `/api/` bằng `/` khi gửi upstream. Ví dụ `/api/projects/42` được chuyển thành `/projects/42`. Chọn dạng nào dựa trên route backend thực sự cung cấp.

Prefix `/api/` không khớp chính xác URL `/api` vì URL này không có dấu slash cuối. Nếu client có thể gọi cả hai dạng, khai báo thêm exact location, chẳng hạn `location = /api { return 308 /api/; }`, hoặc proxy `/api` trực tiếp theo hợp đồng backend. Nếu bỏ qua trường hợp này, `/api` có thể rơi xuống SPA fallback.

### 4.2. Vì sao location assets dùng ^~?

Với `location ^~ /assets/`, mọi request dưới prefix assets được xử lý tại location này, không bị regex location khác giành quyền. `try_files $uri =404;` đảm bảo file build thiếu không rơi xuống SPA fallback.

Chỉ dùng cache một năm và `immutable` khi tên file có content hash hoặc version không thay đổi sau mỗi lần build. Nếu file có tên cố định như `/assets/app.js`, browser có thể giữ nội dung cũ quá lâu; khi đó hãy dùng thời hạn cache ngắn hơn hoặc bỏ `immutable`.

### 4.3. Location index.html và cache

`index.html` thường tham chiếu tới tên bundle cụ thể của một bản build. Khi deploy bản mới, HTML cần được kiểm tra lại để browser nhận danh sách asset mới. `Cache-Control: no-cache` cho phép lưu bản sao nhưng yêu cầu revalidation trước khi dùng lại; nếu muốn tránh lưu HTML, cân nhắc `no-store` theo chính sách.

`add_header` ở location có quy tắc kế thừa riêng: khi location khai báo `add_header`, các `add_header` ở cấp cha không tự động được kế thừa theo cách cộng dồn. Khi bổ sung security/cache headers ở server context, kiểm tra lại các location có `add_header` riêng để tránh mất header.
## 5. Trả 404 đúng cho asset bị thiếu

### 5.1. Lỗi do fallback quá rộng

Giả sử HTML tham chiếu:

~~~html
<script src="/assets/app.8f31a2.js"></script>
<link rel="stylesheet" href="/assets/app.12bc09.css">
~~~

Nếu file JS đã bị xóa trong quá trình deploy nhưng Nginx dùng fallback SPA cho mọi request, request:

~~~http
GET /assets/app.8f31a2.js HTTP/1.1
~~~

có thể nhận:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
~~~

Body thực tế là `index.html`, không phải JavaScript. Trình duyệt có thể báo lỗi như “expected a JavaScript module script but the server responded with a MIME type of text/html”, không tải được module hoặc báo lỗi chunk.

Điểm nguy hiểm là HTTP 200 khiến kiểm tra uptime đơn giản tưởng rằng file đã tải thành công. Log và monitoring cần phân biệt URL asset, status và content type.

### 5.2. Dùng try_files để giữ đúng semantics

~~~nginx
location ^~ /assets/ {
    try_files $uri =404;
}
~~~

Kết quả mong muốn:

- Asset tồn tại: Nginx trả file với MIME type phù hợp.
- Asset không tồn tại: Nginx trả HTTP 404.
- Không có internal redirect sang `/index.html`.
- Browser và monitoring có thể nhận biết build đang thiếu file.

Nếu build đặt một số tài nguyên ở root, khai báo location exact cho chúng hoặc một regex giới hạn phần mở rộng đã biết:

~~~nginx
location ~* \.(?:js|mjs|css|map|png|jpe?g|gif|svg|ico|webp|avif|woff2?|ttf|eot)$ {
    try_files $uri =404;
}
~~~

Chỉ dùng regex này khi những đuôi file liệt kê thực sự là tài nguyên tĩnh của site. Regex location được xét sau prefix location thông thường, trừ prefix có `^~`; hãy kiểm tra thứ tự matching nếu cấu hình có nhiều regex. Đưa asset vào `/assets/` vẫn là cách dễ kiểm soát nhất.

### 5.3. Không để API nhận HTML fallback

Ví dụ API gọi tới route không tồn tại:

~~~http
GET /api/orders/unknown HTTP/1.1
Accept: application/json
~~~

Request phải tới backend và nhận response API, ví dụ JSON 404. Nếu API rơi xuống `index.html`, client thường nhận HTML nhưng lại cố parse JSON, tạo lỗi khó hiểu ở frontend.

Đặt `location ^~ /api/` trước khi xem xét SPA fallback và bảo đảm backend có quy ước lỗi API nhất quán. Không dùng một `error_page 404 /index.html` toàn server để sửa refresh SPA.

## 6. MIME type và header bảo vệ trình duyệt

### 6.1. MIME type phải khớp loại file

Nginx dùng bảng MIME type để ánh xạ phần mở rộng sang `Content-Type`. Thường cấu hình chính có:

~~~nginx
http {
    include       mime.types;
    default_type  application/octet-stream;

    # Các server và upstream khác...
}
~~~

Kiểm tra response của file `.js`, `.css`, `.svg`, `.woff2` có MIME type phù hợp. Nếu file tồn tại nhưng trả `application/octet-stream` hoặc loại không đúng, kiểm tra `mime.types`, phần mở rộng thực tế và cấu hình `types` trong các context liên quan.

Không sửa lỗi asset bằng cách ép mọi response thành `text/html` hoặc mọi response thành JavaScript. MIME phải mô tả nội dung thật.

### 6.2. X-Content-Type-Options nosniff

Header:

~~~nginx
add_header X-Content-Type-Options "nosniff" always;
~~~

yêu cầu browser không tự đoán một số loại nội dung khi MIME type không khớp. Điều này giúp lỗi cấu hình được bộc lộ rõ và giảm một số rủi ro MIME sniffing. Header này không biến HTML thành JavaScript; nếu server trả sai nội dung, cần sửa routing và file.

### 6.3. Không dùng default_type để che lỗi fallback

Nếu asset thiếu nhưng Nginx trả `index.html`, thay `default_type` không giải quyết nguyên nhân. Body vẫn là HTML. Hãy sửa location và `try_files` để file tĩnh thiếu trả 404; chỉ sau đó mới kiểm tra MIME của file thực sự tồn tại.

## 7. Cache HTML và cache assets theo version

### 7.1. HTML shell và hashed assets có vòng đời khác nhau

Một build SPA thường tạo:

- `index.html`: tên cố định, thay đổi khi phát hành bản mới.
- JS/CSS có content hash: tên thay đổi khi nội dung thay đổi.
- Ảnh/font: có thể được hash hoặc tên cố định tùy build.

| Tài nguyên | Cache phù hợp |
|---|---|
| `index.html` | `no-cache` hoặc chính sách revalidation ngắn |
| JS/CSS có content hash | `public, max-age=31536000, immutable` |
| File cố định như favicon | Cache ngắn/trung bình tùy tần suất đổi |
| API response | Theo cache policy riêng của API |
| Missing asset 404 | Không cache dài; kiểm tra deployment/CDN trước |

`immutable` chỉ hợp lý nếu cùng một URL luôn đại diện cùng một nội dung. Không dùng một năm cho tên file không hash.

### 7.2. Ví dụ cache cho assets có hash

~~~nginx
location ^~ /assets/ {
    try_files $uri =404;
    add_header Cache-Control "public, max-age=31536000, immutable";
}
~~~

### 7.3. Ví dụ cache cho index

~~~nginx
location = /index.html {
    try_files $uri =404;
    add_header Cache-Control "no-cache" always;
}
~~~

Không nhầm `no-cache` với `no-store`: `no-cache` cho phép browser lưu nhưng cần xác thực lại trước khi dùng; `no-store` yêu cầu không lưu response. Chọn theo chính sách nội dung và bảo mật.

### 7.4. Tránh deploy làm HTML trỏ tới asset đã bị xóa

Một tình huống phổ biến:

1. Browser nhận `index.html` của build A.
2. Deploy build B thay toàn bộ thư mục và xóa assets của A.
3. Tab cũ hoặc CDN vẫn giữ HTML của A.
4. Browser tải `/assets/app-A.hash.js`, nhưng file đã bị xóa.
5. Nếu Nginx fallback asset sang index B, browser nhận HTML sai MIME; nếu trả 404, lỗi được nhận diện rõ hơn.

Để giảm lỗi chuyển phiên bản, giữ lại các assets đã phát hành trong một khoảng thời gian, deploy thư mục release bất biến và chuyển symlink/current một cách nguyên tử. CDN cache cần được purge/revalidate đúng policy. Ứng dụng có thể hiển thị thông báo cập nhật/reload khi phát hiện chunk cũ không còn.
## 8. Thứ tự matching location của Nginx

Nginx chọn location theo quy tắc, không đơn giản là “đọc từ trên xuống”:

1. Exact match `location = /path` được ưu tiên ngay.
2. Nginx tìm prefix location dài nhất.
3. Nếu prefix dài nhất có `^~`, regex location không được xét tiếp.
4. Nếu không có `^~`, Nginx xét regex location theo thứ tự khai báo; regex đầu tiên khớp được chọn.
5. Nếu không regex nào khớp, prefix dài nhất được dùng.

Ví dụ:

~~~nginx
location = /index.html {
    add_header Cache-Control "no-cache" always;
}

location ^~ /api/ {
    proxy_pass http://portal_api;
}

location ^~ /assets/ {
    try_files $uri =404;
}

location / {
    try_files $uri $uri/ /index.html;
}
~~~

Với request `/api/missing`, prefix `/api/` xử lý request. Với `/assets/missing.js`, prefix `/assets/` trả 404. Với `/projects/42`, location `/` thực hiện fallback. Với `/index.html`, exact location đặt cache policy riêng.

Nếu thêm regex location cho file extension, hãy xác minh nó không chiếm route mà ứng dụng cần xử lý. Dùng `nginx -T` để xem cấu hình sau include, không chỉ đọc một snippet.

## 9. Giới hạn fallback theo namespace ứng dụng

Nếu cùng một domain phục vụ SPA, tài liệu tĩnh, file tải xuống và API, fallback toàn bộ `/` có thể quá rộng. Cân nhắc đặt SPA dưới một prefix riêng:

~~~nginx
location ^~ /app/api/ {
    proxy_pass http://portal_api/;
}

location ^~ /app/assets/ {
    try_files $uri =404;
}

location = /app/index.html {
    try_files $uri =404;
    add_header Cache-Control "no-cache" always;
}

location /app/ {
    try_files $uri $uri/ /app/index.html;
}
~~~

Ví dụ này giả định build thực sự được triển khai dưới prefix `/app/` và root/path đã được tổ chức tương ứng. Nếu build tạo asset URL tuyệt đối như `/assets/...`, cần cấu hình base path của bundler để URL khớp nơi triển khai. Không sao chép nguyên snippet nếu app đang được build cho root `/`.

Một lựa chọn khác là dùng subdomain riêng cho SPA, ví dụ `portal.example.test`, còn API ở `api.example.test`. Phân tách host giúp policy routing và cache rõ hơn, nhưng cần cấu hình CORS, cookie domain và authentication phù hợp.

### 9.1. Khi nào fallback toàn bộ root là phù hợp?

Fallback tại `location /` thường phù hợp khi domain chỉ phục vụ một SPA, API đã có prefix riêng, assets tập trung trong thư mục riêng và các file tĩnh root đã được khai báo rõ. Nếu cùng host còn phục vụ trang tài liệu, file download hoặc nhiều ứng dụng, hãy giới hạn namespace để tránh biến lỗi 404 của các dịch vụ đó thành SPA shell.

### 9.2. Route không tồn tại trong SPA

Nginx không biết danh sách route JavaScript. Vì vậy, một URL không có trong client router vẫn có thể nhận HTTP 200 và `index.html`; sau đó router hiển thị màn hình “Not Found”. Đây là hành vi phổ biến của SPA thuần client.

Nếu yêu cầu SEO, crawler hoặc hệ thống giám sát cần HTTP 404 thực cho route không tồn tại, cân nhắc server-side rendering (SSR), prerendering hoặc một tầng routing có hiểu biết về route. Không thể suy ra route hợp lệ chỉ từ việc file `index.html` tồn tại.

## 10. Những lỗi cấu hình thường gặp

| Cấu hình/vấn đề | Hậu quả | Cách xử lý |
|---|---|---|
| Fallback SPA ở toàn server qua `error_page 404` | API/asset thiếu bị trả HTML | Đặt fallback trong location SPA |
| Không có fallback cho history route | Refresh route hợp lệ trả 404 | `try_files` về `index.html` |
| Assets nằm cùng fallback location | JS/CSS thiếu nhận HTML 200 | Tách `/assets/`, dùng `try_files $uri =404` |
| API không có location riêng | API route có thể nhận HTML shell | Route `/api/` tới backend |
| HTML cache quá lâu | Browser giữ manifest/build cũ | Revalidate `index.html` |
| `immutable` cho file tên cố định | Browser giữ asset cũ sau deploy | Chỉ dùng cho content-hashed URL |
| Sai `root` hoặc deploy path | Nhiều file bị coi là missing | Kiểm tra document root và quyền đọc |
| Sai MIME type | Browser từ chối module/script hoặc stylesheet | Kiểm tra `mime.types` và response header |
| Dùng regex quá rộng | Một số SPA route bị xử lý như file | Giới hạn extension hoặc dùng assets prefix |
| Deploy xóa assets cũ ngay | Tab cũ không tải được chunk | Giữ assets cũ theo retention policy |

### 10.1. root và alias không giống nhau

`root` ghép URI vào document root. Ví dụ với `root /srv/www/portal/current;`, request `/assets/app.js` tìm file `/srv/www/portal/current/assets/app.js`.

`alias` thay phần prefix location bằng đường dẫn được chỉ định. Ví dụ:

~~~nginx
location /assets/ {
    alias /srv/www/shared-assets/;
}
~~~

Khi dùng `alias`, cần kiểm tra kỹ dấu slash ở cuối prefix và alias path, vì `alias` thay prefix URI bằng đường dẫn vật lý. Static file handler vẫn trả 404 nếu file được alias không tồn tại. Nếu kết hợp `try_files` với `alias`, kiểm thử đường dẫn vật lý trong môi trường thật thay vì copy nguyên cách viết từ location dùng `root`. Với SPA đơn giản, giữ một document root thống nhất thường dễ kiểm soát hơn.

## 11. Kiểm thử bằng curl và trình duyệt

### 11.1. Kiểm tra route SPA

~~~bash
curl -i https://portal.example.test/projects/42
~~~

Kỳ vọng: HTTP 200, `Content-Type: text/html` và body là SPA shell. URL trên thanh địa chỉ vẫn là `/projects/42`; Nginx không redirect browser về `/index.html`.

### 11.2. Kiểm tra asset tồn tại

~~~bash
curl -i https://portal.example.test/assets/app.8f31a2.js
~~~

Kỳ vọng: HTTP 200 và MIME type JavaScript phù hợp. Body phải là nội dung JS, không phải HTML.

### 11.3. Kiểm tra asset bị thiếu

~~~bash
curl -i https://portal.example.test/assets/does-not-exist.js
~~~

Kỳ vọng: HTTP 404. Body không được là `index.html`. Đây là test quan trọng nhất để phát hiện fallback quá rộng.

### 11.4. Kiểm tra API route

~~~bash
curl -i https://portal.example.test/api/orders/not-found
~~~

Kỳ vọng: request tới API backend và nhận response theo hợp đồng backend, ví dụ JSON 404. Nếu response là HTML shell, hãy kiểm tra location matching và `proxy_pass`.

### 11.5. Kiểm tra cache header

~~~bash
curl -I https://portal.example.test/index.html
curl -I https://portal.example.test/assets/app.8f31a2.js
~~~

Kỳ vọng: HTML có `Cache-Control: no-cache`; hashed asset có `max-age` dài và `immutable`. Dùng đúng tên file đang có trong build.

### 11.6. Kiểm tra cấu hình Nginx

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` kiểm tra cú pháp và các tham chiếu file cần thiết. `nginx -T` in cấu hình đã nạp sau include để xem location thực tế, thứ tự regex và các directive được kế thừa. Sau khi test thành công, reload theo cách quản lý dịch vụ của môi trường, ví dụ:

~~~bash
sudo systemctl reload nginx
~~~

Nếu Nginx chạy trong container, dùng cơ chế reload của container/process tương ứng thay cho `systemctl`.

### 11.7. Quan sát trên Developer Tools

Trong tab Network của trình duyệt:

- Mở trực tiếp một route sâu rồi refresh.
- Kiểm tra document request trả HTML shell.
- Kiểm tra JS/CSS có status và MIME type phù hợp.
- Tạo URL asset giả để xác nhận 404.
- Kiểm tra API response có đúng JSON/status.
- Tắt cache trong DevTools và thử lại để loại trừ bản cache cũ.
- Xem Console để tìm MIME error, failed chunk hoặc lỗi JavaScript khởi tạo router.

Không chỉ kiểm tra trang chủ `/`; route sâu và asset thiếu mới bộc lộ phần lớn lỗi SPA fallback.
## 12. Bài tập thực hành và tự kiểm tra

1. Vì sao mở trực tiếp `/projects/42` có thể trả 404 dù điều hướng tới trang này từ trang chủ vẫn hoạt động?
2. Giải thích khác biệt giữa hash routing và history routing ở góc nhìn request gửi tới Nginx.
3. Viết location SPA dùng `try_files` để fallback về `/index.html`.
4. Một route `/settings/profile` không phải file thật. Mô tả các bước Nginx xử lý request này.
5. Vì sao `try_files $uri $uri/ /index.html` đặt ở location `/` có thể gây lỗi khi một file JS bị thiếu?
6. Viết location `/assets/` để file có thật được phục vụ và file thiếu trả 404.
7. Viết location `/api/` proxy tới backend và giải thích khác biệt giữa `proxy_pass http://backend;` với `proxy_pass http://backend/;`.
8. Một request `/api/orders/42` trả `index.html`. Những phần nào trong cấu hình location cần kiểm tra?
9. Giải thích vì sao HTTP 200 với `Content-Type: text/html` cho URL `.js` là lỗi routing, không phải lỗi JavaScript source.
10. Tại sao nên đặt `index.html` với `Cache-Control: no-cache` nhưng assets có content hash có thể cache một năm?
11. Khi nào không nên dùng `immutable`?
12. Giải thích vai trò của `^~` trong location `/api/` và `/assets/`.
13. Một regex location bắt tất cả file `.json`. Điều gì có thể xảy ra với route SPA kết thúc bằng `.json`?
14. Tại sao `error_page 404 /index.html` ở cấp server có thể che lỗi API và asset?
15. Nginx trả 404 cho file JS tồn tại trong build. Kiểm tra `root`, `alias`, quyền đọc và đường dẫn deploy như thế nào?
16. Trình duyệt báo MIME type `text/html` khi tải module JavaScript. Hãy dùng curl để tìm nguyên nhân.
17. Một tab mở từ build A nhưng deploy đã chuyển sang build B. Vì sao cần giữ lại asset cũ trong một khoảng thời gian?
18. Thiết kế test matrix cho route hợp lệ, route không tồn tại, asset có thật, asset thiếu, API thành công, API 404, favicon và index.html cache.
19. Nếu SPA được mount dưới `/app/`, cần đồng bộ base path của bundler, URL assets và Nginx location ra sao?
20. Vì sao health endpoint nên có location riêng thay vì dùng SPA fallback?
21. Dùng `nginx -T` để xác định location nào xử lý `/assets/missing.js`; trình bày quy tắc matching liên quan.
22. Hãy cấu hình một SPA domain và một API subdomain. Những vấn đề CORS/cookie nào cần kiểm tra?
23. Một CDN giữ `index.html` cũ sau deploy. Cần kiểm tra cache key, revalidation và purge như thế nào?
24. Viết các lệnh curl kiểm tra route SPA, asset có thật, asset thiếu, API 404 và cache header.
25. Giải thích cách cấu hình Nginx để một route client hợp lệ nhận HTML shell trong khi tài nguyên tĩnh không tồn tại luôn trả 404.

Khi hoàn tất lab, lưu lại **URL request**, **location được chọn**, **file trên disk**, **HTTP status**, **Content-Type**, **Cache-Control** và **body thực nhận**. Những thông tin này cho biết request được xử lý như route SPA, API hay static asset, và giúp phát hiện trường hợp Nginx trả nhầm HTML cho một tài nguyên bị thiếu.
