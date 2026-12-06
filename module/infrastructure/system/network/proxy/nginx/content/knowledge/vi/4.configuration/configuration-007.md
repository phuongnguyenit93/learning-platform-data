# Ý nghĩa của sites-available, sites-enabled và conf.d trong từng cách đóng gói

## 1. Mục tiêu và tình huống mở đầu

Bạn vừa cài Nginx để phục vụ `app.example.test`. Một hướng dẫn bảo bạn tạo tệp trong `/etc/nginx/sites-available/` rồi liên kết sang `sites-enabled/`; hướng dẫn khác lại yêu cầu đặt `app.conf` trong `/etc/nginx/conf.d/`. Máy của bạn chỉ có `conf.d`, không hề có `sites-available`. Cách nào đúng?

**Cả hai có thể đúng trong môi trường phù hợp.** Nginx không tự gán ý nghĩa đặc biệt cho các tên thư mục `sites-available`, `sites-enabled` hay `conf.d`. Nginx đọc cấu hình chính và những đường dẫn được đưa vào bằng chỉ thị **`include`**. Các thư mục trên chủ yếu là **quy ước tổ chức tệp** của bản đóng gói, người quản trị hoặc image/container.

Bài thuộc chương **Cấu hình** của mô-đun **NETWORK_PROXY_NGINX**. Hiểu cơ chế nạp tệp là bước cần thiết trước khi cấu hình virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi reverse proxy.

Sau bài học, người học có thể:

1. Giải thích chính xác chức năng của `sites-available`, `sites-enabled` và `conf.d`.
2. Phân biệt bố cục cấu hình thường thấy ở gói Debian/Ubuntu, họ RHEL/Fedora, gói chính thức nginx.org và container Nginx.
3. Kiểm tra **tệp nào thực sự được Nginx nạp** thay vì đoán từ tên thư mục.
4. Bật/tắt một virtual host bằng symlink khi có quy ước `sites-enabled`, hoặc quản lý `*.conf` khi dùng `conf.d`.
5. Đưa cấu hình vào đúng ngữ cảnh `main`, `events`, `http`, `server`, `location` và áp dụng thay đổi an toàn.

> Các đường dẫn trong bài phản ánh **mẫu đóng gói phổ biến**, không phải cam kết về mọi phiên bản hay mọi máy. Khi vận hành, hãy lấy cấu hình và service unit đang tồn tại trên máy làm nguồn xác nhận.

## 2. Nguyên tắc gốc: Nginx chỉ nạp tệp khi cấu hình yêu cầu

Thông thường Nginx bắt đầu từ một tệp cấu hình chính, hay gặp ở `/etc/nginx/nginx.conf`. Từ tệp này, chỉ thị `include` có thể đưa các tệp khác vào cấu hình đang được phân tích cú pháp.

Ví dụ minh họa **một phần** tệp `nginx.conf`:

~~~nginx
# Các chỉ thị ở ngữ cảnh main.
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;

    # Nếu hai dòng sau có mặt, cả hai nhóm tệp có thể được nạp.
    include /etc/nginx/conf.d/*.conf;
    include /etc/nginx/sites-enabled/*;
}
~~~

Sơ đồ minh họa:

~~~mermaid
flowchart TD
    A["nginx.conf (điểm vào)"] --> H["Khối http"]
    H --> B["include conf.d/*.conf"]
    H --> C["include sites-enabled/*"]
    B --> D["conf.d/app.conf"]
    B --> E["conf.d/api.conf"]
    C --> F["sites-enabled/shop"]
    F -. "symlink trỏ tới" .-> G["sites-available/shop"]
    Z["sites-available/old-site\nKhông được include"] -. "Không tự động được nạp" .-> H
~~~

Trong sơ đồ, tệp `sites-available/old-site` không được nạp chỉ vì nó tồn tại. Tệp `sites-enabled/shop` được Nginx đọc khi mẫu `sites-enabled/*` khớp với liên kết đó, và liên kết phải trỏ đến một tệp đọc được.

### `include` có ý nghĩa gì?

- `include /etc/nginx/conf.d/*.conf;`: nạp những tệp khớp mẫu `*.conf` trong đúng thư mục đó.
- `include /etc/nginx/sites-enabled/*;`: nạp các mục khớp mẫu `*`, thường gồm những symlink mà người quản trị tạo trong thư mục.
- `include /path/to/site.conf;`: chỉ định một tệp cụ thể.
- Nếu không có dòng `include` tương ứng, thư mục có thể tồn tại nhưng **không tham gia cấu hình đang chạy**.
- Một tệp có thể được nạp qua nhiều đường `include`, gây khai báo trùng hoặc xung đột.

Các wildcard trên xét những tệp khớp mẫu theo quy tắc nạp của Nginx; `*.conf` không có ý nghĩa như “mọi tệp cấu hình ở mọi thư mục con”. Đừng mặc định nó duyệt thư mục con.

**Vị trí của `include` quyết định ngữ cảnh các directive được phép sử dụng.** Nếu `include` đặt **bên trong `http { }`**, nội dung các tệp được nạp phải hợp lệ trong ngữ cảnh `http`. Một tệp chứa thêm `http { ... }` hoặc `events { ... }` không thể được đặt bừa trong `conf.d/*.conf` ở vị trí này.

### Cấu hình chính nằm ở đâu?

`/etc/nginx/nginx.conf` là đường dẫn thông dụng, nhưng Nginx có thể được biên dịch với đường dẫn mặc định khác hoặc khởi chạy với `-c` để chọn tệp khác, `-p` để đổi prefix. Kiểm tra thông tin biên dịch:

~~~bash
nginx -V
~~~

Trong đầu ra, chú ý những tham số như `--conf-path=...` và `--prefix=...`. Tuy nhiên **đường dẫn biên dịch không nhất thiết là đường dẫn mà service hiện tại dùng**, vì service có thể truyền tham số lúc khởi chạy. Nếu Nginx do systemd quản lý:

~~~bash
systemctl cat nginx.service
~~~

Hãy đối chiếu `ExecStart` và các tham số cấu hình trước khi kết luận đang chỉnh đúng instance.

## 3. Ba thư mục thường gặp và chức năng thực tế

| Đường dẫn phổ biến | Vai trò theo quy ước | Tự động có hiệu lực không? |
| --- | --- | --- |
| `/etc/nginx/sites-available/` | Nơi **lưu** cấu hình website, kể cả site chưa bật. | **Không**; phải được tham chiếu qua `include`/symlink hoặc một đường nạp khác. |
| `/etc/nginx/sites-enabled/` | Nơi đặt **symlink** tới những site muốn bật; thường được `nginx.conf` include bằng `*`. | Chỉ khi đường dẫn tương ứng thực sự được `include`. |
| `/etc/nginx/conf.d/` | Nơi đặt các mảnh cấu hình, thường là tệp `*.conf` được include từ `nginx.conf`. | Chỉ khi đường dẫn tương ứng thực sự được `include`. |

Không có chỉ thị Nginx nào tên `sites-enabled` hay `sites-available`. Hai thư mục này là cách quản lý **danh sách cấu hình** thông qua filesystem; `conf.d` là một quy ước phổ biến khác.

Tên `conf.d` không đảm bảo rằng chỉ được chứa virtual host. Nội dung hợp lệ phụ thuộc nơi nó được include. Khi được include trong `http`, thư mục này có thể chứa:

- Khối `server { ... }` định nghĩa virtual host hoặc reverse proxy.
- Khối `upstream { ... }` định nghĩa backend và chính sách cân bằng tải.
- Chỉ thị `map`, `log_format`, `limit_req_zone` hoặc `proxy_cache_path` ở ngữ cảnh `http`, nếu module hỗ trợ.
- Các `include` khác để dùng chung một mảnh cấu hình.

Ngược lại, không phải mọi directive đều hợp lệ trong `conf.d`: `worker_processes` thuộc ngữ cảnh `main`; `worker_connections` thuộc `events`; `proxy_pass` thường đặt trong `location` của HTTP reverse proxy; `server_name` thuộc HTTP `server`.

## 4. Debian và Ubuntu: quy ước sites-available / sites-enabled

Trên nhiều bản cài Nginx từ gói do Debian hoặc Ubuntu cung cấp, bố cục thường gặp:

~~~text
/etc/nginx/
├── nginx.conf
├── conf.d/
│   └── *.conf
├── sites-available/
│   ├── default
│   └── app.example.test
├── sites-enabled/
│   ├── default -> /etc/nginx/sites-available/default
│   └── app.example.test -> /etc/nginx/sites-available/app.example.test
├── snippets/
└── ...
~~~

**Giả định của ví dụ:** `nginx.conf` include `/etc/nginx/conf.d/*.conf` và `/etc/nginx/sites-enabled/*` bên trong `http`, như cách bố trí thường thấy. Không phải mọi image hoặc gói cài trên Debian/Ubuntu đều dùng cấu trúc này.

Ý tưởng:

1. Tệp **gốc** của một site được lưu trong `sites-available`. Việc chỉ có tệp ở đây **chưa bật site**.
2. Để bật site, tạo một **symlink** trong `sites-enabled` trỏ tới tệp gốc.
3. Nginx nạp nội dung của symlink đó vì `nginx.conf` có dòng `include /etc/nginx/sites-enabled/*;`.
4. Để tắt site, xóa **symlink** tương ứng trong `sites-enabled` và reload; giữ tệp gốc ở `sites-available` để có thể bật lại sau.

Ví dụ site có cấu hình độc lập:

~~~nginx
# /etc/nginx/sites-available/app.example.test
upstream app_backend {
    server 127.0.0.1:3000;
    server 127.0.0.1:3001;
}

server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://app_backend;
    }
}
~~~

Đoạn cấu hình này hợp lệ **khi được include trong `http`** và hai backend tồn tại tại địa chỉ đã khai báo. Đây là cấu hình lab HTTP; dịch vụ công khai cần thêm TLS, bảo mật và giám sát theo yêu cầu triển khai.

### Bật site bằng symlink

Trước khi thao tác, xác minh thư mục và dòng include tồn tại trên máy. Sau đó, nếu tệp gốc đã được chuẩn bị và chưa có symlink cùng tên:

~~~bash
sudo ln -s /etc/nginx/sites-available/app.example.test \
  /etc/nginx/sites-enabled/app.example.test

sudo nginx -t
sudo systemctl reload nginx
~~~

**Chỉ thực hiện reload sau khi `nginx -t` thành công.** Những dòng trên là các bước riêng cần kiểm tra kết quả từng bước; trong script, hãy dừng ngay nếu bước kiểm tra trả mã lỗi khác 0.

Để xem symlink đã trỏ đúng:

~~~bash
ls -l /etc/nginx/sites-enabled/
readlink -f /etc/nginx/sites-enabled/app.example.test
~~~

Đường dẫn sau `readlink -f` phải dẫn tới tệp nguồn được dự kiến. Nếu đường dẫn không tồn tại hoặc bị gõ sai, đó có thể là **broken symlink**, và Nginx có thể không đọc được tệp cấu hình khi chạy `nginx -t`.

### Tắt site mà vẫn giữ cấu hình

Sau khi xác định đúng symlink cần tắt:

~~~bash
ls -l /etc/nginx/sites-enabled/app.example.test
sudo rm /etc/nginx/sites-enabled/app.example.test
sudo nginx -t
sudo systemctl reload nginx
~~~

`rm` trong ví dụ xóa đúng **mục liên kết** trong `sites-enabled` nếu đó thực sự là symlink; nó không xóa tệp mà symlink trỏ tới. Trước khi chạy, cần chắc chắn mục đó không phải tệp thật do người khác tạo và bạn đang vận hành đúng service. Trong môi trường production, hãy bảo đảm đã có hướng xử lý lưu lượng vì tắt site có thể đưa request tới default server hoặc làm website không truy cập được.

**Lưu ý về tên tệp:** Nếu `nginx.conf` dùng `sites-enabled/*` thì tên `site.conf.backup`, `site.disabled` hay `site~` vẫn có thể khớp mẫu và **bị nạp**. Di chuyển bản sao lưu ra khỏi thư mục được include nếu không muốn chúng có hiệu lực; chỉ đổi đuôi tệp không đủ để “tắt site” ở mẫu `*`.

### Có thể bỏ qua sites-available không?

Có. Nếu cấu hình được lưu trực tiếp trong `sites-enabled` dưới dạng tệp thật, Nginx vẫn có thể nạp nó theo `include`. Nhưng khi đội ngũ đã áp dụng quy ước symlink, dùng đúng cơ chế đó giúp tách biệt “định nghĩa đã lưu” với “site đang bật”. Không nhất thiết phải tạo thêm hai thư mục này ở mọi máy.

## 5. RHEL, Fedora, Rocky Linux và các bản đóng gói kiểu conf.d

Trên nhiều bản cài Nginx từ kho gói thuộc họ **RHEL/Fedora**, cách tổ chức thường gặp là:

~~~text
/etc/nginx/
├── nginx.conf
├── conf.d/
│   ├── app.example.test.conf
│   └── api.example.test.conf
└── ...
~~~

Trong mô hình này, `nginx.conf` thường có dòng:

~~~nginx
http {
    include /etc/nginx/conf.d/*.conf;
}
~~~

Tệp virtual host đặt thẳng trong `conf.d`, ví dụ:

~~~nginx
# /etc/nginx/conf.d/app.example.test.conf
server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Với cách nạp `*.conf`:

- Tạo `app.example.test.conf` trong thư mục được include sẽ khiến cấu hình trở thành ứng viên được Nginx nạp ở **lần đọc cấu hình tiếp theo**; không cần symlink sang `sites-enabled`.
- Tệp `app.example.test.conf.disabled` hoặc `app.example.test.bak` **không khớp** mẫu `*.conf`, nếu không có một dòng include khác nạp nó.
- Tệp `backup.conf` **vẫn khớp** mẫu và sẽ được đọc, dù tên của nó gợi ý “backup”.
- Cấu hình đã lưu vào đĩa chỉ có hiệu lực sau khi Nginx khởi động/nạp lại thành công. Nó không thay đổi ngay worker đang xử lý request.

Việc một máy RHEL/Fedora **không có `sites-available` là bình thường**. Đừng tạo các thư mục theo hướng dẫn Ubuntu rồi tin rằng Nginx sẽ tự động đọc chúng. Nếu muốn dùng cơ chế hai thư mục trên, người quản trị phải chủ động tổ chức lại và thêm `include` phù hợp; đó là một quyết định cấu hình, không phải điều kiện bắt buộc.

**Chú ý:** một số gói, bản phát hành và cấu hình do đội vận hành tùy chỉnh vẫn có thể chứa cả `conf.d` lẫn `sites-enabled`. Kết luận cuối cùng luôn dựa trên nội dung `nginx.conf` mà instance thực sự dùng.

## 6. Gói chính thức nginx.org, container và cách cài khác

Từ cùng mã nguồn Nginx, các đơn vị phân phối có thể tạo ra bố cục khác nhau:

| Kiểu triển khai | Quy ước hay gặp | Điều cần tự kiểm chứng |
| --- | --- | --- |
| **Nginx từ gói Debian/Ubuntu** | `sites-available`, `sites-enabled`; thường có cả `conf.d/*.conf` | Có dòng include cả hai nhóm không? Tệp `default` có đang được bật không? |
| **Nginx từ kho RHEL/Fedora và các bản tương tự** | Các tệp `*.conf` trong `conf.d` | File `nginx.conf` include mẫu nào? Có virtual host mặc định ở đâu? |
| **Gói Nginx từ nginx.org** | Thường dùng `nginx.conf` và `conf.d/*.conf`, tùy gói/nền tảng | Không suy luận bố cục chỉ dựa vào hệ điều hành: xem gói thực tế. |
| **Image Nginx chính thức dạng container** | Thường có `/etc/nginx/nginx.conf` include `/etc/nginx/conf.d/*.conf`, với tệp mẫu `default.conf` | Image/tag cụ thể có gì, bind mount/volume nào đang ghi đè tệp? |
| **Cài từ mã nguồn, build tùy chỉnh, Helm/chart hoặc hệ thống cấu hình tự động** | Có thể dùng đường dẫn và layout riêng, kể cả một tệp tổng hợp | `nginx -V`, lệnh khởi chạy, template và nội dung `include` thực tế. |

### Container: không có sites-enabled có phải thiếu chức năng?

Không. Trong một image Nginx thường gặp, ta có thể mount file cấu hình site vào đường dẫn như:

~~~text
/etc/nginx/conf.d/app.conf
~~~

Nếu `nginx.conf` đã include `/etc/nginx/conf.d/*.conf` trong `http`, Nginx sẽ đọc nó theo cơ chế thông thường. Sự hiện diện hay vắng mặt của `sites-enabled` **không ảnh hưởng** đến khả năng làm reverse proxy, TLS hay cân bằng tải.

Tuy nhiên cần kiểm tra **tệp mặc định** của image, chẳng hạn `/etc/nginx/conf.d/default.conf`. Thêm một tệp mới vào `conf.d` không tự xóa hoặc vô hiệu hóa virtual host mặc định; request không khớp tên máy chủ có thể được xử lý bởi default server khác với mong đợi. Tùy mô hình deployment, có thể thay thế tệp mặc định bằng cấu hình phù hợp hoặc quản lý rõ `default_server`.

Một container cũng có thể **không chạy systemd**. Việc áp dụng cấu hình khi đó phụ thuộc cách quản lý container: reload Nginx bên trong tiến trình đang chạy khi phù hợp, hoặc triển khai lại container theo quy trình của nền tảng. Không áp dụng máy móc `systemctl reload nginx` nếu systemd không phải service manager của môi trường đó.

### Khi dùng cấu hình được sinh tự động

Với các hệ thống như container orchestration, configuration management hoặc image build, tệp trong `conf.d` có thể được **tạo từ template**. Chỉnh trực tiếp trong container đang chạy đôi khi không bền vững sau khi container thay thế. Cần xác định **nguồn cấu hình được quản lý** trước khi sửa: tệp trên máy, bind mount, ConfigMap hay template build/triển khai.

## 7. Kiểm tra chính xác Nginx đang nạp những tệp nào

Không thể xác nhận “thư mục nào có hiệu lực” chỉ bằng việc chạy `ls`. Cách kiểm tra tốt nhất là xem **cấu hình hiệu lực được Nginx phân tích từ tệp khởi đầu**.

### Bước 1: Xem cú pháp và cấu hình ghép

~~~bash
sudo nginx -t
sudo nginx -T
~~~

Hai lệnh có vai trò khác nhau:

| Lệnh | Tác dụng |
| --- | --- |
| `nginx -t` | Kiểm tra cấu hình và một số tài nguyên được tham chiếu; trả trạng thái thành công/thất bại. |
| `nginx -T` | Kiểm tra rồi in nội dung cấu hình từ các tệp được nạp theo `include`, thường có chú thích tên tệp nguồn. |

Đầu ra của `nginx -T` có thể có các đoạn:

~~~text
# configuration file /etc/nginx/nginx.conf:
...
# configuration file /etc/nginx/conf.d/app.example.test.conf:
...
# configuration file /etc/nginx/sites-enabled/store:
...
~~~

Đây chỉ là **đầu ra minh họa**. Nếu không thấy `sites-enabled/store` trong cấu hình in ra, kiểm tra có dòng `include` phù hợp, symlink có tồn tại và có trỏ đúng không.

**Bảo mật:** `nginx -T` có thể in cấu hình chứa thông tin nhạy cảm nếu các giá trị đó được đặt trực tiếp trong file (ví dụ chuỗi xác thực hoặc token). Chỉ chia sẻ đầu ra đã rà soát và lược bỏ bí mật; không đăng nguyên văn lên kênh công khai.

### Bước 2: Đối chiếu Nginx đang chạy với Nginx đang kiểm tra

~~~bash
nginx -V
systemctl cat nginx.service
systemctl status nginx.service --no-pager
~~~

`nginx -V` cho biết tùy chọn biên dịch và đường dẫn cấu hình mặc định. `systemctl cat` cho biết lệnh service sử dụng. Nếu tồn tại nhiều phiên bản Nginx, nhiều container hoặc một service chạy với `-c` riêng, `sudo nginx -T` không chắc đang xem **cùng** cấu hình với instance tiếp nhận lưu lượng. Phải đối chiếu executable, `-c`, `-p` và môi trường.

### Bước 3: Kiểm tra symlink và tên file

~~~bash
ls -l /etc/nginx/sites-enabled/
ls -l /etc/nginx/conf.d/
~~~

Chỉ chạy những lệnh cho thư mục thực sự tồn tại trên môi trường hiện tại. Với symlink cần kiểm tra cụ thể:

~~~bash
readlink -f /etc/nginx/sites-enabled/app.example.test
~~~

Đừng dựa vào tên file đơn thuần: `sites-available/app.example.test` có thể không được nạp, trong khi `conf.d/app.conf` có thể được nạp; hoặc cả hai có thể đang được nạp và gây xung đột.

### Bước 4: Kiểm tra request với host cụ thể

Khi cấu hình có virtual host lắng nghe cổng 80 và Nginx ở máy cục bộ:

~~~bash
curl -i -H 'Host: app.example.test' http://127.0.0.1/
~~~

Nếu Nginx phục vụ HTTPS, chỉ đặt header `Host` không đủ để kiểm tra tên dùng cho TLS SNI. Dùng tên miền đúng trong URL và ánh xạ địa chỉ thử nghiệm nếu cần:

~~~bash
curl -i --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/
~~~

Ví dụ HTTPS yêu cầu cấu hình lắng nghe 443 và chứng chỉ được máy thử tin cậy. Trạng thái `nginx -t` thành công không chứng minh chứng chỉ khớp tên miền, backend đang chạy hoặc website trả nội dung đúng.

## 8. Đúng ngữ cảnh: nội dung đặt trong site hay conf.d là gì?

Nginx có nhiều **configuration context**. Đây là lý do một file được nạp nhưng vẫn báo lỗi cú pháp “directive is not allowed here”.

~~~mermaid
flowchart TD
    MAIN["main (nginx.conf)"] --> EVENTS["events { ... }"]
    MAIN --> HTTP["http { ... }"]
    HTTP --> UP["upstream { ... }"]
    HTTP --> SERVER["server { ... }"]
    SERVER --> LOC["location /api/ { ... }"]
    HTTP --> INC["include conf.d/*.conf"]
    HTTP --> INC2["include sites-enabled/*"]
    INC -. "Nội dung ghép vào http" .-> HTTP
    INC2 -. "Nội dung ghép vào http" .-> HTTP
~~~

| Directive hoặc cấu trúc | Ngữ cảnh thường cần | Ví dụ mục đích |
| --- | --- | --- |
| `worker_processes` | `main` | Số lượng worker Nginx. |
| `events { ... }` | `main` | Cấu hình xử lý sự kiện. |
| `worker_connections` | `events` | Số kết nối tối đa mỗi worker theo giới hạn cấu hình. |
| `log_format` | `http` | Định dạng HTTP access log. |
| `upstream { ... }` | `http` | Nhóm backend để cân bằng tải. |
| `proxy_cache_path` | `http` | Định nghĩa vùng cache và nơi lưu trên đĩa. |
| `limit_req_zone` | `http` | Vùng trạng thái dùng cho giới hạn tốc độ. |
| HTTP `server { ... }` | `http` | Virtual host lắng nghe và xử lý HTTP/HTTPS. |
| `server_name` | HTTP `server` | Tên host mà virtual server phục vụ. |
| `location { ... }` | HTTP `server` (hoặc một số trường hợp lồng hợp lệ) | Quy tắc chọn cách xử lý URI. |
| `proxy_pass` | Các context HTTP proxy được module hỗ trợ, thường là `location` | Chuyển request HTTP tới backend. |
| `ssl_certificate` | HTTP `server` hoặc `http` trong cấu hình phù hợp | Chứng chỉ TLS. |

Ví dụ, nếu `/etc/nginx/conf.d/app.conf` được include bên trong `http` thì nội dung sau **sai**:

~~~nginx
# Sai khi tệp này đã được include bên trong http { ... }
http {
    server {
        listen 80;
        server_name app.example.test;
    }
}
~~~

Lỗi ở đây là **lồng thêm `http` vào `http`**. Cấu hình đúng trong tệp được include sẽ bắt đầu trực tiếp bằng `server { ... }`:

~~~nginx
# Đúng khi được include bên trong http { ... }
server {
    listen 80;
    server_name app.example.test;

    location / {
        return 200 "Hello from app.example.test\n";
    }
}
~~~

Một số gói có thể đặt thêm cấu hình `stream { ... }` ở ngữ cảnh `main` để proxy TCP/UDP, nhưng **không** được giả định các file `conf.d/*.conf` vốn đang được include trong `http` có thể chứa cấu hình `stream`. Với gRPC, proxy HTTP/2, WebSocket hay HTTP reverse proxy, vẫn phải tuân thủ context đúng của từng directive và module tương ứng.

### Phân biệt tệp virtual host với snippet dùng lại

Một file ở `sites-available` hoặc `conf.d` thường chứa **toàn bộ** `server` hoặc `upstream`. Một snippet nhỏ có thể chỉ chứa các directive dành cho một `location`, ví dụ:

~~~nginx
# /etc/nginx/snippets/proxy_headers.conf
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

Tệp snippet trên chỉ hợp lệ khi được include ở vị trí cho phép `proxy_set_header`, chẳng hạn:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    location /api/ {
        include /etc/nginx/snippets/proxy_headers.conf;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Nếu đặt `proxy_headers.conf` trực tiếp vào thư mục được `http` include tự động, nội dung có thể không phù hợp với cấu trúc dự kiến hoặc vô tình ảnh hưởng mọi site. Tách snippet vào thư mục riêng và include ở **đúng ngữ cảnh** giúp tránh lỗi và giữ chính sách có chủ đích.

## 9. Chuyển đổi giữa hai cách tổ chức mà không gây xung đột

Giả sử một máy đang có cả hai dòng trong `http`:

~~~nginx
include /etc/nginx/conf.d/*.conf;
include /etc/nginx/sites-enabled/*;
~~~

Nhóm vận hành muốn thống nhất cấu hình `app.example.test` theo một cách duy nhất.

**Điều quan trọng là biết hiện đang có bao nhiêu định nghĩa cùng tên site được nạp.** Việc có `app.example.test.conf` trong `conf.d` và symlink `sites-enabled/app.example.test` cùng lúc có thể khiến cả hai tệp định nghĩa cùng `server_name` và cùng cặp `listen`. Nginx có thể phát cảnh báo **conflicting server name ... ignored**, làm cho một định nghĩa không được sử dụng như mong đợi. Một số xung đột nghiêm trọng hơn (như khai báo `default_server` trùng trên cùng địa chỉ/cổng) có thể làm kiểm tra cấu hình thất bại.

### Cách triển khai an toàn

1. Xác nhận đường dẫn cấu hình đang nạp bằng `nginx -T` và kiểm tra có trùng site hay không.
2. Chọn **một vị trí quản lý** cho site: hoặc một tệp `*.conf` trong `conf.d`, hoặc tệp trong `sites-available` với symlink ở `sites-enabled`.
3. Chuẩn bị cấu hình mới cùng với quy tắc tránh nạp hai định nghĩa cùng lúc. Nếu dùng cơ chế thay thế tệp, đảm bảo việc cập nhật được điều phối phù hợp để không có giai đoạn cấu hình trùng.
4. Chạy `sudo nginx -t`; đọc cả **warning** lẫn **error**, không chỉ exit code.
5. Khi cấu hình đạt yêu cầu, chạy `sudo systemctl reload nginx` trong môi trường systemd, sau đó kiểm tra request thật và log.
6. Giữ bản sao lưu ngoài những thư mục khớp wildcard include, để không vô tình nạp lại cấu hình đã tắt.

Không nhất thiết phải “chuyển hết sang sites-enabled” chỉ vì một tài liệu dùng cách đó. Chọn một quy ước ổn định giúp automation, review và chẩn đoán dễ dự đoán hơn.

## 10. Các lỗi phổ biến liên quan đến thư mục cấu hình

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/xử lý |
| --- | --- | --- |
| Tạo tệp trong `sites-available` nhưng site không hoạt động | Chưa có symlink trong `sites-enabled` hoặc không có include đến đó | Xem `nginx.conf`, `nginx -T`, danh sách symlink. |
| Tạo `/etc/nginx/sites-enabled` trên một bản cài chỉ dùng `conf.d` mà site vẫn không được nạp | Tên thư mục không có ý nghĩa đặc biệt; không có dòng `include` | Đặt cấu hình đúng vùng được include hoặc cấu hình lại cơ chế nạp có chủ đích. |
| Nginx kiểm tra lỗi khi đọc symlink | Symlink trỏ tới đường dẫn không tồn tại hoặc không đọc được | `ls -l`, `readlink -f`, kiểm tra quyền tệp và đường dẫn. |
| “Tắt site” bằng cách đổi `app` thành `app.disabled` trong `sites-enabled` nhưng vẫn chạy | Wildcard `*` vẫn khớp mọi tên | Gỡ symlink ra khỏi thư mục được include. |
| Tệp `conf.d/app.conf.bak` không được nạp | `*.conf` chỉ khớp tệp có phần cuối là `.conf` | Đặt tên/tệp trong đúng mẫu nạp nếu muốn bật; không coi đây là lỗi nếu đó là backup. |
| Tệp `conf.d/backup.conf` lại gây xung đột | Đuôi `.conf` khiến backup vẫn được nạp | Chuyển backup ra ngoài thư mục include. |
| `"http" directive is not allowed here` | File include trong `http` lại chứa `http { ... }` | Bỏ wrapper `http` hoặc sửa vị trí include phù hợp. |
| `"location" directive is not allowed here` | Đặt `location` trực tiếp ở `http` | Đặt `location` bên trong một `server` HTTP hợp lệ. |
| `conflicting server name ... ignored` | Có nhiều `server_name` xung đột trên cùng `listen` | Dùng `nginx -T` tìm các site/định nghĩa bị nạp trùng. |
| Request đi vào trang mặc định thay vì site mới | `Host`/SNI/`listen` không khớp; default virtual server nhận request | Kiểm tra `server_name`, `listen`, `default_server`, thử với hostname thật. |
| `nginx -t` thành công nhưng `502 Bad Gateway` | Nginx đã nạp cấu hình nhưng backend không reachable hoặc lỗi | Xem `proxy_pass`, kết nối tới upstream và error log. |
| Sửa file nhưng reload không thấy tác dụng | Sửa sai instance, tệp không được include, reload thất bại hoặc cache trả nội dung cũ | Đối chiếu unit, `nginx -T`, journal/error log, thử request không qua cache. |
| Nginx trong container không có `sites-available` | Image dùng `conf.d` hoặc nguồn cấu hình khác | Kiểm tra `nginx.conf` trong đúng container/tag. |

### Lỗi `default_server` và site mặc định

Trong một tổ hợp `listen`, Nginx có một virtual server mặc định; có thể chỉ định tường minh bằng `default_server`. Việc **xóa symlink `sites-enabled/default`** trên một bản cài Debian/Ubuntu không đảm bảo rằng mọi request không khớp hostname sẽ bị từ chối. Nếu không còn virtual server mặc định được khai báo tường minh, Nginx vẫn chọn một server mặc định cho địa chỉ/cổng theo quy tắc của nó.

Nếu cần chính sách rõ ràng cho hostname không được nhận diện, hãy thiết kế default server phù hợp; không dựa vào thứ tự tên tệp để đưa ra quyết định bảo mật. Với HTTPS, còn phải xét chứng chỉ và TLS SNI ở bước bắt tay trước khi xử lý HTTP request.

### Lỗi trùng upstream hoặc zone

Hai file cấu hình khác nhau có thể khai báo cùng tên `upstream app_backend { ... }` hoặc các shared zone không tương thích. Nếu cả hai được include, bạn có thể gặp lỗi cấu hình. Với cấu hình mở rộng sang cache (`proxy_cache_path`), rate limit (`limit_req_zone`) và upstream zone (`zone`), nên xác định **nơi khai báo một lần** và **nơi tham chiếu**. Thư mục chỉ là cơ chế tổ chức file; nó không tự giải quyết xung đột tên.

## 11. Bài thực hành: hai kiểu tổ chức, cùng kết quả reverse proxy

Mục tiêu: cấu hình `app.example.test` chuyển request tới backend `127.0.0.1:3000`, dùng một trong hai cách tổ chức. Thực hành trên máy lab có Nginx cài sẵn, cấu hình `http` hợp lệ và backend phục vụ HTTP cổng 3000.

### Cấu hình site dùng chung

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    access_log /var/log/nginx/app-access.log;
    error_log /var/log/nginx/app-error.log warn;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

**Phương án A — máy có `sites-enabled/*` được include:**

- Lưu đoạn trên vào `/etc/nginx/sites-available/app.example.test`.
- Tạo symlink `/etc/nginx/sites-enabled/app.example.test` trỏ tới tệp gốc.
- Xác nhận `nginx -T` thấy đường dẫn `sites-enabled/app.example.test` và nội dung cấu hình đúng.

**Phương án B — máy có `conf.d/*.conf` được include:**

- Lưu đoạn trên vào `/etc/nginx/conf.d/app.example.test.conf`.
- Không cần tạo symlink `sites-enabled` nếu không dùng quy ước đó.
- Xác nhận `nginx -T` thấy đường dẫn `conf.d/app.example.test.conf`.

**Chọn một phương án, không triển khai đồng thời cả hai** cho cùng một site, nếu hai vị trí đều được include.

Sau đó kiểm tra:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
curl -i -H 'Host: app.example.test' http://127.0.0.1/
~~~

`systemctl` chỉ áp dụng nếu Nginx được quản lý qua systemd. Trong mọi trường hợp, **chỉ reload khi `nginx -t` đạt**, và cần xác minh Nginx thực sự đang nghe cổng 80 trên địa chỉ thử nghiệm.

Nếu nhận HTTP `502`, thử backend trực tiếp:

~~~bash
curl -i http://127.0.0.1:3000/
~~~

Nếu không nhận được phản hồi từ backend, lỗi nằm ở kết nối tới ứng dụng hoặc chính ứng dụng, không phải nhất thiết do việc chọn `sites-enabled` hay `conf.d`. Nếu nhận trang khác mong đợi, kiểm tra `server_name`, `Host`, cổng và virtual host mặc định.

### Tình huống mở rộng

Khi site cần nhiều backend, bạn có thể đặt `upstream app_backend { ... }` trong cùng tệp site hoặc một tệp khai báo chung được include **một lần** trong `http`. Khi site cần TLS, đưa `listen 443 ssl`, `ssl_certificate` và `ssl_certificate_key` vào đúng `server`. Khi cần rate limiting, định nghĩa `limit_req_zone` ở `http` và áp dụng `limit_req` tại `server`/`location` phù hợp. Với cache, WebSocket hoặc gRPC, nội dung directive khác đi nhưng nguyên tắc **cấu hình được include đúng nơi** vẫn giữ nguyên.

Điều phải giữ bất biến là: **chỉ một tập cấu hình hợp lệ được Nginx nạp cho instance đang chạy**, rồi kiểm tra được request thực tế.

## 12. Tự kiểm tra

1. Nginx có tự nạp mọi file trong `sites-available` chỉ vì thư mục tồn tại không?
2. Máy chỉ có `conf.d`, không có `sites-enabled`, có bắt buộc tạo hai thư mục kiểu Debian để cấu hình virtual host không?
3. Nếu `nginx.conf` có `include /etc/nginx/sites-enabled/*;`, đổi tên symlink `app` thành `app.disabled` đã tắt site chưa?
4. Nếu `nginx.conf` có `include /etc/nginx/conf.d/*.conf;`, tệp `app.conf.bak` có được nạp không? Còn `old-backup.conf`?
5. Vì sao đặt nguyên khối `http { ... }` vào `conf.d/app.conf` có thể gây lỗi?
6. Khi `nginx -t` thành công nhưng request `app.example.test` vẫn tới trang mặc định, bạn sẽ kiểm tra những yếu tố nào?
7. Khi dùng Docker image với tệp `default.conf` và thêm `api.conf`, Nginx có tự tắt `default.conf` không?
8. Vì sao việc khai báo `app.example.test` cùng lúc trong `sites-enabled` và `conf.d` có thể gây lỗi hoặc cảnh báo?
9. Lệnh nào giúp kiểm tra nội dung những tệp Nginx **thực sự** nạp, và vì sao không nên chia sẻ toàn bộ kết quả một cách tùy tiện?
10. Nếu service dùng một tệp cấu hình qua tham số `-c`, có nên mặc định `nginx -T` đang đọc đúng tệp mà service đó dùng không?

**Đáp án gợi ý:**

1. Không; phải có đường nạp `include` hoặc cách tham chiếu khác.
2. Không; dùng tệp `*.conf` theo bố cục hiện có nếu đúng include.
3. Chưa chắc; `*` vẫn khớp `app.disabled`.
4. `app.conf.bak` không khớp `*.conf`; `old-backup.conf` có khớp.
5. Vì tệp đã được include trong `http` thì không thể chứa một `http` lồng bên trong.
6. Kiểm tra `listen`, `Host`/`:authority`, `server_name`, default virtual server và SNI nếu dùng HTTPS.
7. Không; mọi tệp khớp include vẫn có thể được nạp.
8. Vì Nginx có thể nạp hai định nghĩa xung đột cùng `listen`/`server_name` hoặc các thành phần cấu hình khác.
9. `nginx -T`; đầu ra có thể chứa dữ liệu nhạy cảm trong file cấu hình.
10. Không; cần đối chiếu lệnh khởi chạy và tham số `-c`/`-p` thực tế của instance.

Quy tắc quan trọng nhất khi quản lý cấu hình Nginx là **theo dấu chuỗi `nginx.conf → include → tệp được nạp → ngữ cảnh directive`**. `sites-available`, `sites-enabled` và `conf.d` chỉ là những cách tổ chức để quản trị chuỗi đó. Khi hiểu chính xác Nginx đang đọc gì, bạn có thể áp dụng cùng các kiến thức virtual host, reverse proxy, TLS và upstream trên nhiều bản phân phối mà không phụ thuộc vào tên thư mục trong một hướng dẫn bất kỳ.
