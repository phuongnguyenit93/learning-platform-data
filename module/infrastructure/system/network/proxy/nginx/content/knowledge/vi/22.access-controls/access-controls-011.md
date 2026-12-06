# Chặn tệp ẩn, bản sao cấu hình và thư mục không được công khai

## 1. Vì sao cần chặn các tệp và thư mục nhạy cảm?

Web root thường chứa HTML, CSS, JavaScript, hình ảnh và các tài nguyên được phép công khai. Trong quá trình phát triển hoặc triển khai, cùng thư mục đó có thể vô tình chứa thêm:

- Tệp ẩn như `.env`, `.git/config`, `.htpasswd` hoặc `.DS_Store`.
- Bản sao do editor hoặc công cụ triển khai tạo ra như `config.php.bak`, `settings.yml.old`, `index.html~`, `.index.html.swp`.
- Tệp cấu hình, log, bản dump cơ sở dữ liệu, khóa riêng và tệp chứng thực.
- Thư mục nội bộ như `backup/`, `private/`, `secrets/`, `logs/` hoặc thư mục quản lý mã nguồn.
- Mã nguồn hoặc tệp include mà server không được cấu hình để thực thi đúng cách.

Nếu Nginx phục vụ trực tiếp những tệp này, người truy cập có thể tải chúng qua HTTP khi biết hoặc đoán được URL. Tệp `.env` có thể chứa database password, API token hoặc secret key; tệp `.git` có thể làm lộ lịch sử và mã nguồn; bản sao cấu hình có thể chứa thông tin xác thực cũ.

Nginx có thể chặn request theo URI bằng các quy tắc `location` và `return`/`deny`. Tuy nhiên, lớp bảo vệ hiệu quả nhất bắt đầu từ cách tổ chức filesystem: chỉ đặt tài nguyên public trong document root, giữ secret và bản sao triển khai bên ngoài web root, sau đó dùng Nginx làm lớp phòng vệ bổ sung.

```mermaid
flowchart TD
    Q["HTTP request tới một đường dẫn"]
    L["Nginx chọn location theo URI"]
    H{"URI có chứa tệp ẩn,<br/>backup hoặc thư mục riêng?"}
    B["Chặn request<br/>403 hoặc 404"]
    P["Kiểm tra file public<br/>root / alias / try_files"]
    F{"Tệp có tồn tại và<br/>được phép phục vụ?"}
    R["Trả tài nguyên public"]
    N["Trả 404"]
    Q --> L --> H
    H -->|Có| B
    H -->|Không| P --> F
    F -->|Có| R
    F -->|Không| N
```

Bài thuộc chương **Kiểm soát truy cập** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập:**

- Nhận diện tệp ẩn, bản sao cấu hình, tệp tạm, log, dump và thư mục nội bộ có nguy cơ bị công khai.
- Viết các quy tắc `location` để chặn nhóm URI nhạy cảm.
- Hiểu thứ tự chọn location và vì sao quy tắc chặn phải đứng trước regex phục vụ static asset.
- Xử lý ngoại lệ ACME challenge trong `.well-known/acme-challenge/` có giới hạn.
- Tránh để `root`, `alias`, symlink hoặc cấu hình PHP làm lộ tệp ngoài dự kiến.
- Kiểm tra bằng `curl`, `nginx -T`, access log và một bộ URI thử nghiệm.

## 2. Những loại tệp và thư mục cần bảo vệ

Không có một danh sách extension duy nhất phù hợp với mọi ứng dụng. Hãy lập danh mục dựa trên công nghệ và quy trình build/deploy của website.

| Nhóm | Ví dụ URI/tên file | Rủi ro khi public |
| --- | --- | --- |
| Environment/config | `.env`, `.env.production`, `config.php.bak` | Lộ password, token, connection string |
| Source control | `.git/`, `.svn/`, `.hg/` | Lộ source, lịch sử commit, metadata nội bộ |
| Editor backup | `index.html~`, `config.swp`, `settings.old` | Lộ nội dung trước/sau chỉnh sửa |
| Backup archive | `site.zip`, `database.sql.gz`, `backup.tar` | Lộ toàn bộ mã nguồn hoặc dữ liệu |
| Config và log | `nginx.conf`, `app.ini`, `debug.log` | Lộ cấu trúc hệ thống, đường dẫn, lỗi hoặc secret |
| Database dump | `dump.sql`, `users.sqlite`, `snapshot.db` | Lộ dữ liệu người dùng và dữ liệu vận hành |
| Private key | `server.key`, `id_rsa`, `bundle.p12` | Có thể cho phép giả mạo dịch vụ hoặc giải mã nếu key còn hiệu lực |
| Auth files | `.htpasswd`, `authorized_keys` | Lộ metadata xác thực hoặc cấu hình truy cập |
| Internal folders | `backup/`, `private/`, `secrets/`, `logs/` | Lộ tài liệu, file nội bộ và log |

### Không phải mọi tệp có đuôi cấu hình đều luôn nhạy cảm

Một website có thể chủ động public file JSON cấu hình giao diện hoặc YAML tài liệu. Vì vậy, quy tắc chặn extension cần phù hợp với nội dung thực tế. Những file chứa secret, database dump, private key và bản sao cấu hình nên nằm ngoài web root; quy tắc Nginx chỉ là lớp dự phòng nếu ai đó vô tình đặt chúng vào thư mục public.

Tương tự, thư mục có tên `private` hoặc `logs` có thể là đường dẫn hợp lệ trong một ứng dụng. Chỉ thêm tên thư mục vào danh sách chặn khi đã xác nhận chúng không cần public.

## 3. Cách Nginx chọn location và ảnh hưởng đến quy tắc chặn

Nginx không áp dụng tất cả các `location` cùng lúc. Với một URI, Nginx tìm location phù hợp theo các bước chính:

1. Kiểm tra exact match `location = /path`; nếu khớp thì dùng ngay.
2. Tìm prefix location dài nhất.
3. Nếu prefix dài nhất có `^~`, Nginx không xét các regex location.
4. Nếu không có `^~`, Nginx xét regex location theo thứ tự khai báo và dùng regex đầu tiên khớp.
5. Nếu không regex nào khớp, dùng prefix location đã chọn.

Quy tắc này quan trọng vì website thường có regex phục vụ file tĩnh:

```nginx
location ~* \.(?:css|js|png|jpg|svg|woff2)$ {
    expires 30d;
}
```

Nếu quy tắc chặn tệp ẩn được đặt sau regex này, một URI như `/assets/.debug.js` có thể khớp regex static asset trước và được phục vụ. Vì vậy các regex chặn phải đặt trước regex tổng quát phục vụ tài nguyên.

### Cẩn trọng với prefix ^~

Ví dụ:

```nginx
location ^~ /assets/ {
    expires 30d;
}
```

Prefix `^~` khiến Nginx bỏ qua regex location. Khi đó quy tắc regex chặn `.env` hoặc file backup có thể không được xét cho URI dưới `/assets/`.

Nếu dùng `^~`, hãy bảo đảm prefix đó chỉ chứa nội dung đã được kiểm soát hoặc thêm quy tắc chặn phù hợp trong thiết kế location. Không đặt secret, source backup hoặc file upload không tin cậy trong thư mục assets được miễn regex.

### Exact location cũng cần được rà soát

Một exact location như `location = /.env { ... }` được chọn trước regex. Đừng vô tình khai báo exact/prefix location cho URI nhạy cảm rồi cấu hình phục vụ file bên trong. Dùng `nginx -T` để kiểm tra toàn bộ cấu hình đã include.

## 4. Chặn dotfiles và thư mục ẩn

Một quy tắc phổ biến để chặn các URI chứa segment bắt đầu bằng dấu chấm:

```nginx
location ~ /\.(?!well-known/acme-challenge/) {
    deny all;
}
```

Giải thích biểu thức:

- `~` yêu cầu Nginx so khớp URI bằng regular expression phân biệt hoa/thường.
- `/\.` tìm dấu chấm bắt đầu một segment sau dấu slash.
- `(?!well-known/acme-challenge/)` là negative lookahead: không áp dụng quy tắc chặn cho prefix ACME challenge đã chỉ định.
- `deny all;` từ chối mọi địa chỉ client khi URI khớp, thường trả HTTP 403.

Quy tắc này chặn các ví dụ:

- `/.env` và `/.env.production`.
- `/.git/config`, `/.svn/entries` và `/.hg/store/`.
- `/assets/.secret.js`.
- `/images/private/.source.psd`.
- `/folder/.htpasswd`.

Nó cũng chặn một segment ẩn ở sâu trong đường dẫn, không chỉ dotfile ở đầu URI.

### Ngoại lệ ACME challenge

Một số quy trình cấp chứng thư dùng HTTP-01 challenge qua đường dẫn `/.well-known/acme-challenge/<token>`. Nếu chặn mọi URI bắt đầu bằng dấu chấm, Nginx có thể làm hỏng quá trình xác thực domain.

Biểu thức trên chỉ loại trừ prefix `/.well-known/acme-challenge/`. Có thể cấu hình location phục vụ token từ một thư mục riêng:

```nginx
location /.well-known/acme-challenge/ {
    root /var/www/acme;
    default_type text/plain;
    try_files $uri =404;
}
```

Với `root /var/www/acme`, URI challenge được ánh xạ tới thư mục `/var/www/acme/.well-known/acme-challenge/`. Chỉ đặt token challenge do ACME client tạo trong cây thư mục này; không dùng nó làm nơi chứa website, file upload hoặc backup.

Không dùng prefix `^~` cho ngoại lệ nếu muốn các regex bảo vệ khác tiếp tục được xét. Quy tắc dotfile phía trên đã tự loại trừ đúng prefix challenge; các regex chặn backup/private key vẫn có thể được đặt tiếp sau và áp dụng cho đường dẫn đó.

Nếu không sử dụng HTTP-01 challenge, có thể bỏ ngoại lệ well-known và chặn mọi dotfile.

## 5. Chặn bản sao cấu hình và file tạm

Các công cụ editor và thao tác triển khai thường để lại file có hậu tố như `~`, `.bak`, `.old`, `.orig`, `.save`, `.swp` hoặc `.tmp`. Những file này có thể chứa secret cũ hoặc source code.

Ví dụ chặn các extension backup phổ biến:

```nginx
location ~* \.(?:bak|backup|old|orig|save|swp|swo|tmp|temp|sql|dump|sqlite|db|conf|ini|log|zip|7z|rar|tar|tgz)(?:\.(?:gz|bz2|xz))?(?:$|~)$ {
    deny all;
}
```

Quy tắc trên chặn các file kết thúc bằng extension liệt kê, kể cả dạng như `nginx.conf~` hoặc `database.sql.bak`. `~*` so khớp không phân biệt chữ hoa/thường.

Một số editor tạo file backup chỉ có dấu ngã ở cuối tên mà không có extension, ví dụ `index.html~`. Dùng thêm quy tắc:

```nginx
location ~* (?:~|\.sw[opx])$ {
    deny all;
}
```

Có thể gộp hậu tố editor vào một regex duy nhất nếu muốn. Tách thành hai location giúp người đọc dễ nhận diện nhóm file bị chặn. Nếu gộp, bảo đảm regex mới vẫn được đặt trước regex phục vụ static assets.

### Chặn tệp chứa private key và thông tin xác thực

Các tệp khóa riêng hoặc keystore không được đặt trong document root. Có thể thêm lớp chặn theo extension:

```nginx
location ~* \.(?:pem|key|p12|pfx|jks|keystore)$ {
    deny all;
}
```

Một số tệp nhạy cảm không có extension đặc trưng hoặc có tên riêng. Có thể chặn cụ thể:

```nginx
location ~* (?:^|/)(?:wp-config\.php|config\.php|database\.ya?ml|secrets?\.(?:json|ya?ml)|authorized_keys|id_(?:rsa|ed25519))$ {
    deny all;
}
```

Danh sách này là ví dụ cho các hệ thống có những tên file tương ứng. Thêm/bớt theo framework và cách đặt tên của ứng dụng; tránh chặn file public hợp lệ một cách ngoài ý muốn.

## 6. Chặn thư mục nội bộ và directory listing

Ngay cả khi đã chặn dotfiles và hậu tố backup, một số thư mục nội bộ không bắt đầu bằng dấu chấm. Ví dụ `backup/`, `private/`, `secrets/`, `logs/` hoặc `tmp/`.

Có thể chặn các segment đó ở bất kỳ vị trí nào trong URI:

```nginx
location ~* /(?:backup|backups|private|secrets|logs|tmp)(?:/|$) {
    deny all;
}
```

Quy tắc này chặn cả `/backup/file.zip` lẫn `/uploads/private/document.pdf`. Dấu slash hoặc kết thúc chuỗi phía sau giúp tránh chặn nhầm từ có chứa tên thư mục, ví dụ `/backup-tools/`.

Nếu website có thư mục public hợp lệ trùng một trong các tên này, hãy đổi danh sách thành các đường dẫn cụ thể hoặc tổ chức lại document root. Đừng thêm tên thư mục rộng vào production mà chưa rà URI của ứng dụng.

Nginx mặc định tắt directory listing. Có thể ghi rõ:

```nginx
autoindex off;
```

`autoindex off` ngăn Nginx tự tạo danh sách nội dung thư mục khi không tìm thấy index file. Nó không chặn người dùng tải một file nếu họ biết URL trực tiếp. Vì vậy directory listing off không thay thế ACL hoặc quy tắc chặn file nhạy cảm.

## 7. Cấu hình tổng hợp cho một static web server

Ví dụ sau đặt các quy tắc chặn ở đầu server, trước regex static asset. Các URI nhạy cảm trả 403; URI không tồn tại trả 404.

```nginx
server {
    listen 8080;
    server_name static.example.test;
    root /srv/www/public;

    autoindex off;

    # 1. Chặn mọi segment ẩn, ngoại trừ ACME HTTP-01 challenge.
    location ~ /\.(?!well-known/acme-challenge/) {
        deny all;
    }

    # 2. Chặn thư mục nội bộ.
    location ~* /(?:backup|backups|private|secrets|logs|tmp)(?:/|$) {
        deny all;
    }

    # 3. Chặn file cấu hình, dump và backup theo extension.
location ~* \.(?:bak|backup|old|orig|save|swp|swo|tmp|temp|sql|dump|sqlite|db|conf|ini|log|zip|7z|rar|tar|tgz)(?:\.(?:gz|bz2|xz))?(?:$|~)$ {
        deny all;
    }

    # 4. Chặn hậu tố backup editor không có extension.
    location ~* (?:~|\.sw[opx])$ {
        deny all;
    }

    # 5. Chặn private key và keystore.
    location ~* \.(?:pem|key|p12|pfx|jks|keystore)$ {
        deny all;
    }

    # 6. Chặn tên file cấu hình nhạy cảm đã biết.
    location ~* (?:^|/)(?:wp-config\.php|config\.php|database\.ya?ml|secrets?\.(?:json|ya?ml)|authorized_keys|id_(?:rsa|ed25519))$ {
        deny all;
    }

    # 7. Phục vụ ACME challenge từ thư mục riêng.
    location /.well-known/acme-challenge/ {
        root /var/www/acme;
        default_type text/plain;
        try_files $uri =404;
    }

    # 8. Regex phục vụ static asset phải đặt sau các regex chặn.
    location ~* \.(?:css|js|png|jpg|jpeg|svg|webp|woff2)$ {
        expires 30d;
        try_files $uri =404;
    }

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Các location regex được kiểm tra theo thứ tự khai báo; quy tắc chặn đặt trước regex static asset. Location prefix cho ACME challenge không dùng `^~` nên regex chặn khác vẫn được xét. Regex dotfile tự bỏ qua đúng prefix challenge.

Trong cấu hình thật, thêm các location ứng dụng hiện có vào server block và bảo đảm không có regex/exact/prefix location khác đi trước hoặc dùng `^~` để vô hiệu hóa các rule bảo vệ. Nếu có PHP, FastCGI, upload hoặc alias, phải kiểm tra các đường dẫn đó riêng.

### Chọn 403 hay 404?

`deny all` thường trả 403 Forbidden. Nếu muốn che sự tồn tại của file, có thể dùng `return 404;` trong location chặn:

```nginx
location ~ /\.(?!well-known/acme-challenge/) {
    return 404;
}
```

Cả hai đều chặn truy cập. Chọn một cách thống nhất với logging và chính sách của website; 404 không thay thế việc xóa secret khỏi document root.

## 8. root, alias và document root

Nginx ánh xạ URI tới filesystem bằng `root` hoặc `alias`. Hai directive có quy tắc ghép đường dẫn khác nhau:

- `root` nối URI vào đường dẫn root.
- `alias` thay phần URI khớp location bằng đường dẫn alias.

Ví dụ:

```nginx
server {
    root /srv/www/public;

    location /downloads/ {
        alias /srv/files/public-downloads/;
    }
}
```

Request `/downloads/report.pdf` được ánh xạ tới `/srv/files/public-downloads/report.pdf`. File đó có thể nằm ngoài `/srv/www/public` nhưng vẫn được Nginx phục vụ qua alias.

Do đó, kiểm tra document root thôi chưa đủ. Rà mọi location có `alias`, `root` khác nhau, `try_files` và internal redirect để xác định file vật lý nào có thể truy cập từ bên ngoài.

### Không map thư mục private thành URI public

Tránh cấu hình kiểu:

```nginx
location /files/ {
    alias /srv/app/private/;
}
```

nếu thư mục vật lý chứa dữ liệu riêng tư. Việc đặt tên URI là `/files/` hoặc không bật directory listing không làm các file trong đó trở nên riêng tư.

Tốt hơn, lưu file nhạy cảm ngoài các đường dẫn Nginx có thể phục vụ. Khi ứng dụng cần trả file đã được phân quyền, có thể dùng cơ chế internal redirect như `X-Accel-Redirect` với location `internal` và kiểm tra quyền ở backend trước khi phát header đó.

## 9. Tệp upload, symlink và source code động

### Upload directory

Tệp người dùng tải lên là dữ liệu không tin cậy. Không cho phép upload tùy ý vào cùng thư mục chứa mã nguồn hoặc cấu hình ứng dụng.

Một số nguyên tắc:

- Lưu file upload ngoài document root nếu không cần public trực tiếp.
- Nếu cần public, dùng thư mục riêng và allowlist loại file/extension được phép.
- Không cho client tự quyết định tên filesystem path.
- Xác minh loại file và nội dung ở ứng dụng; extension không chứng minh MIME type hoặc độ an toàn.
- Chặn các dotfile, backup và private key trong khu vực upload như ở các location khác.

Nếu dùng `alias` để phục vụ upload, kiểm tra URI mapping và các location regex có thể bị bỏ qua bởi prefix `^~`.

### Symlink

Một symlink bên trong document root có thể trỏ tới tệp nằm ngoài thư mục public. Tùy chính sách, cân nhắc directive:

```nginx
server {
    disable_symlinks on;
}
```

`disable_symlinks on` yêu cầu Nginx kiểm tra thành phần đường dẫn khi mở file và từ chối đường dẫn có symlink theo hỗ trợ của nền tảng. Có thể ảnh hưởng hiệu năng vì phải kiểm tra filesystem; đánh giá trên hệ điều hành và cấu trúc thư mục thật trước khi bật rộng.

Cấu hình filesystem vẫn cần phân quyền owner/group và không cho process deploy đặt symlink tùy ý vào document root. Không coi directive này là thay thế việc tách secret khỏi web root.

### PHP hoặc script source

Nếu Nginx chuyển PHP sang FastCGI, kiểm tra cấu hình location PHP và giới hạn đường dẫn script hợp lệ. Một cấu hình FastCGI sai hoặc fallback không mong muốn có thể làm source code được trả như static file.

Ví dụ nếu site không chạy PHP và không có lý do public file PHP:

```nginx
location ~* \.(?:php|phtml|phar)$ {
    return 404;
}
```

Nếu ứng dụng có PHP, không dùng quy tắc trên cho toàn server. Hãy bảo đảm PHP handler chỉ thực thi script hợp lệ, dùng `try_files`/`SCRIPT_FILENAME` phù hợp và chặn file cấu hình/backup trước regex PHP handler.

## 10. Kiểm thử các URI nhạy cảm

Sau khi cấu hình, hãy kiểm tra cả file có thật và đường dẫn không tồn tại. Ví dụ tạo bộ file thử trong staging:

```text
/srv/www/public/index.html
/srv/www/public/.env
/srv/www/public/.git/config
/srv/www/public/config.php.bak
/srv/www/public/index.html~
/srv/www/public/database.sql
/srv/www/public/server.key
/srv/www/public/backup/archive.zip
/srv/www/public/private/report.pdf
/srv/www/public/assets/app.js
/srv/www/public/.well-known/acme-challenge/test-token
```

Kỳ vọng:

| URI | Kết quả | Lý do |
| --- | --- | --- |
| `/` hoặc `/index.html` | 200 nếu file tồn tại | Tài nguyên public |
| `/.env` | 403 | Dotfile |
| `/.git/config` | 403 | Thư mục ẩn |
| `/config.php.bak` | 403 | Backup extension |
| `/index.html~` | 403 | Editor backup suffix |
| `/database.sql` | 403 | Database dump |
| `/server.key` | 403 | Private key |
| `/backup/archive.zip` | 403 | Thư mục nội bộ |
| `/private/report.pdf` | 403 | Thư mục nội bộ |
| `/assets/app.js` | 200 nếu tồn tại | Static asset hợp lệ |
| `/.well-known/acme-challenge/test-token` | 200 nếu token tồn tại | Ngoại lệ ACME challenge |

Nếu dùng `return 404` thay `deny all`, các URI bị chặn sẽ trả 404 thay cho 403. Không kiểm tra chỉ bằng URL không tồn tại; phải tạo các tệp thử có nội dung giả trong staging để chứng minh Nginx không trả file.

### Dùng curl để kiểm tra status và header

```bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/.env
curl -i http://127.0.0.1:8080/.git/config
curl -i http://127.0.0.1:8080/config.php.bak
curl -i http://127.0.0.1:8080/index.html~
curl -i http://127.0.0.1:8080/database.sql
curl -i http://127.0.0.1:8080/server.key
curl -i http://127.0.0.1:8080/backup/archive.zip
curl -i http://127.0.0.1:8080/assets/app.js
curl -i http://127.0.0.1:8080/.well-known/acme-challenge/test-token
```

Dùng `-I` nếu chỉ muốn xem header, nhưng `-i` hữu ích khi cần xác minh body không bị trả ra. Trong lab, dùng nội dung giả, không dùng secret thật.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `/.env` vẫn trả 200 | Regex chặn đặt sau regex static asset hoặc bị prefix `^~` bỏ qua | Kiểm tra thứ tự regex và các prefix location; đặt rule chặn trước regex phục vụ |
| `/.git/config` trả 200 | Rule chỉ kiểm tra dotfile ở đầu URI hoặc regex không bao phủ segment lồng | Dùng regex tìm `/.` ở bất kỳ segment nào |
| `config.php.bak` vẫn tải được | Chưa chặn hậu tố backup hoặc regex chỉ chặn .bak nhưng không chặn .conf~ | Kiểm tra extension và editor suffix; bổ sung rule tương ứng |
| `index.html~` vẫn public | Chưa có rule cho dấu `~` cuối tên file | Thêm regex hậu tố ~$ |
| Tệp trong `/backup/` vẫn truy cập | Chỉ chặn dotfiles, chưa chặn thư mục tên thường | Thêm danh sách segment nội bộ đã xác nhận |
| ACME HTTP-01 challenge trả 403 | Rule dotfile chặn cả .well-known | Thêm ngoại lệ đúng `/.well-known/acme-challenge/` và location phục vụ token |
| File trong ACME path vẫn bị chặn | Regex backup/private-key khác khớp đường dẫn hoặc root/try_files sai | Kiểm tra từng regex và file vật lý |
| File trong `/assets/` không bị chặn | Prefix `^~ /assets/` khiến regex bảo vệ không được xét | Bỏ `^~` nếu không cần hoặc thêm bảo vệ trong thiết kế prefix |
| Directory listing vẫn hiện | autoindex on ở context khác hoặc location riêng | Kiểm tra `nginx -T`; đặt `autoindex off` đúng context |
| File ngoài web root vẫn tải được | Một location dùng alias hoặc root khác ánh xạ tới file đó | Rà mọi root/alias và internal redirect |
| PHP source được tải xuống | PHP handler thiếu/sai hoặc location regex khác được chọn | Kiểm tra FastCGI config, thứ tự regex và chặn script nếu không dùng PHP |
| Symlink làm lộ file ngoài root | Document root chứa symlink tới thư mục nhạy cảm | Bỏ symlink, tách secret khỏi web root, cân nhắc `disable_symlinks` |
| Rule chặn cả file public hợp lệ | Regex extension hoặc tên thư mục quá rộng | Thu hẹp allowlist/denylist theo nội dung ứng dụng; kiểm thử regression |
| `nginx -t` báo duplicate location hoặc context error | Snippet được include nhiều lần hoặc directive đặt sai context | Kiểm tra `nginx -T`, include và vị trí khai báo |

### Trình tự khoanh vùng

1. Xác nhận request đi vào đúng virtual host và server block.
2. Dùng `nginx -T` để xem thứ tự location sau khi include.
3. Xác định exact/prefix/regex location nào thực sự được chọn; chú ý `^~`.
4. Kiểm tra URI đã chuẩn hóa, root/alias và file vật lý tương ứng.
5. Thử bằng file giả có thật trong staging; xem status, body và access log.
6. Chạy `nginx -t`, reload và lặp lại toàn bộ test.
7. Xóa file thử, backup và secret khỏi document root; không chỉ dựa vào rule chặn.

## 12. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1.** Vì sao `autoindex off` không đủ để bảo vệ file `.env`?

*Gợi ý:* Nó chỉ tắt danh sách thư mục tự động. Nếu biết URL trực tiếp và không có rule chặn, file vẫn có thể được tải.

**Bài 2.** Quy tắc `location ~ /\.(?!well-known/acme-challenge/) { deny all; }` chặn những gì?

*Gợi ý:* Chặn các URI có segment bắt đầu bằng dấu chấm, ngoại trừ prefix ACME HTTP-01 challenge đã nêu.

**Bài 3.** Vì sao quy tắc chặn dotfile phải đứng trước regex phục vụ `.js`/`.css`?

*Gợi ý:* Nginx chọn regex location đầu tiên khớp. Regex static asset đặt trước có thể nhận URI chứa dotfile trước rule bảo vệ.

**Bài 4.** Prefix `location ^~ /assets/` ảnh hưởng gì đến regex chặn file ẩn?

*Gợi ý:* `^~` khiến Nginx bỏ qua regex location cho prefix đó; rule dotfile có thể không được xét.

**Bài 5.** `index.html~` có bị regex chỉ chặn extension `.bak` không?

*Gợi ý:* Không. Cần rule riêng cho dấu `~` cuối tên file hoặc gộp vào regex backup.

**Bài 6.** Vì sao cần chặn thư mục `backup/` dù đã chặn dotfiles?

*Gợi ý:* backup không bắt đầu bằng dấu chấm nên không khớp regex dotfile.

**Bài 7.** Khi nào cần ngoại lệ `.well-known/acme-challenge/`?

*Gợi ý:* Khi dùng ACME HTTP-01 để chứng minh quyền kiểm soát domain qua token được phục vụ bằng HTTP.

**Bài 8.** `alias` có thể làm lộ file nằm ngoài document root không?

*Gợi ý:* Có. Alias ánh xạ URI sang đường dẫn filesystem riêng, vì vậy cần rà toàn bộ alias và quyền truy cập.

**Bài 9.** Tại sao private key phải nằm ngoài web root dù đã có regex chặn `.key`?

*Gợi ý:* Quy tắc có thể bị thay đổi, bị bypass bởi location khác hoặc sai extension; tách secret khỏi public filesystem giảm rủi ro gốc.

**Bài 10.** `disable_symlinks on` giải quyết vấn đề gì?

*Gợi ý:* Yêu cầu Nginx từ chối mở đường dẫn qua symlink theo hỗ trợ nền tảng; vẫn cần quản lý filesystem và quyền triển khai.

**Bài 11.** Nếu PHP handler không hoạt động, điều gì có thể xảy ra?

*Gợi ý:* Nginx có thể trả source PHP như static file nếu location/fallback cấu hình sai. Cần kiểm tra FastCGI và giới hạn script hợp lệ.

**Bài 12.** Vì sao phải tạo file giả có thật trong staging để test?

*Gợi ý:* Một URL không tồn tại trả 404 không chứng minh quy tắc chặn đã bảo vệ file nhạy cảm. Cần xác nhận file có thật vẫn bị chặn.

## 13. Checklist triển khai và kết luận

- [ ] Chỉ đặt tài nguyên public trong document root; giữ secret, backup và database dump bên ngoài.
- [ ] Chặn mọi dotfile/hidden directory, chỉ mở ngoại lệ ACME challenge nếu thực sự cần.
- [ ] Chặn hậu tố editor backup như `~`, `.swp`, `.swo`, `.bak`, `.old`, `.orig`, `.save`.
- [ ] Chặn file config, log, database dump, private key và keystore theo nhu cầu ứng dụng.
- [ ] Chặn các thư mục nội bộ như backup/private/secrets/logs/tmp sau khi xác nhận URI hợp lệ.
- [ ] Đặt regex bảo vệ trước regex static asset; rà exact location và prefix `^~`.
- [ ] Giữ ACME challenge trong thư mục riêng chỉ chứa token, không dùng làm thư mục public tổng hợp.
- [ ] Rà `root`, `alias`, upload directory, PHP/FastCGI và symlink.
- [ ] Giữ `autoindex off`, nhưng không xem đây là biện pháp chặn tải file trực tiếp.
- [ ] Dùng `nginx -T` để kiểm tra cấu hình đã include và `nginx -t` trước reload.
- [ ] Kiểm thử bằng file giả có thật trong staging và xác minh status/body qua curl.
- [ ] Xóa secret/backup khỏi document root và kiểm tra lại sau mỗi lần deploy.

**Kết luận:** Nginx có thể chặn URI tới tệp ẩn, bản sao cấu hình, private key và thư mục nội bộ bằng các regex location được đặt đúng thứ tự. Quy tắc dotfile phải được phối hợp với ngoại lệ ACME challenge khi cần; regex chặn cần đứng trước regex static asset và không bị prefix `^~` vô hiệu hóa. `autoindex off` chỉ tắt directory listing, còn `root`, `alias`, PHP handler và symlink đều có thể tạo đường truy cập khác tới filesystem. Hãy giữ secret và backup ngoài document root, dùng Nginx làm lớp phòng vệ bổ sung và kiểm chứng bằng các file thử có thật trước khi triển khai.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_http_core_module: location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): quy tắc chọn exact, prefix và regex location.
- [NGINX — ngx_http_core_module: root](https://nginx.org/en/docs/http/ngx_http_core_module.html#root): ánh xạ URI sang filesystem.
- [NGINX — ngx_http_core_module: alias](https://nginx.org/en/docs/http/ngx_http_core_module.html#alias): ánh xạ URI bằng alias path.
- [NGINX — ngx_http_autoindex_module](https://nginx.org/en/docs/http/ngx_http_autoindex_module.html): directory listing tự động.
- [NGINX — ngx_http_core_module: disable_symlinks](https://nginx.org/en/docs/http/ngx_http_core_module.html#disable_symlinks): kiểm soát việc mở file qua symlink.
- [Let's Encrypt — Challenge Types](https://letsencrypt.org/docs/challenge-types/): ACME HTTP-01 và đường dẫn challenge.
- [OWASP — Web Security Testing Guide: Review Webserver Metafiles for Information Leakage](https://owasp.org/www-project-web-security-testing-guide/): rà soát tệp metadata và thông tin bị lộ.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): lưu trữ và phục vụ file upload an toàn.
