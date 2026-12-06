# Thêm header phản hồi bằng add_header và kiểm tra tác dụng của always

## 1. Mục tiêu và tình huống sử dụng

Trong chương **Header và IP gốc** của module **NETWORK_PROXY_NGINX**, Nginx có thể thêm các HTTP response header trước khi trả nội dung cho client. Những header này được dùng để mô tả chính sách cache, hỗ trợ chẩn đoán, đưa thông tin truy vết hoặc truyền các chính sách bảo mật mà trình duyệt hiểu.

Chỉ thị trọng tâm của bài là **`add_header`** và tham số **`always`**:

```nginx
add_header X-Lab-Result "nginx" always;
```

Vấn đề hay gặp là người vận hành đã khai báo `add_header`, test một trang 200 thấy header đầy đủ, nhưng lúc ứng dụng trả 404/500 thì header lại biến mất. Nguyên nhân không nhất thiết nằm ở reverse proxy hay backend: theo mặc định, `add_header` **chỉ áp dụng trên một tập mã trạng thái HTTP nhất định**. Thêm `always` thay đổi điều kiện này.

Trong module, Nginx còn làm web server, virtual host, `location`, reverse proxy qua `proxy_pass`, upstream/cân bằng tải và điểm kết thúc TLS/HTTPS. Vì vậy, hiểu header cuối cùng được trả cho client là điều kiện hữu ích khi triển khai cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi.

Sau bài học, người học có thể:

1. Viết `add_header` đúng ngữ cảnh và phân biệt response header với request header.
2. Nêu chính xác các mã trạng thái mà `add_header` thông thường áp dụng, và mô tả tác dụng của `always`.
3. Dựng lab tạo phản hồi 200, 302, 401, 404, 500, kiểm chứng bằng `curl -i` và `curl -D -`.
4. Giải thích kế thừa `add_header` giữa `http`, `server` và `location`; tránh vô tình làm mất header ở một location con.
5. Áp dụng có trách nhiệm với header bảo mật, cache hoặc CORS, và biết các trường hợp `always` không thể bảo đảm có phản hồi HTTP.

## 2. HTTP response header là gì?

Một response HTTP thông thường có status line, các header và body:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Cache-Control: no-store
X-Lab-Result: nginx

hello
```

- **Status:** ví dụ 200, 302, 404, 500.
- **Header:** các trường như `Content-Type`, `Cache-Control`, `Location` và `X-Lab-Result`.
- **Body:** nội dung trả cho client (không phải status nào cũng có body, ví dụ 204).

Header có thể do Nginx tạo hoặc do backend trả về rồi Nginx chuyển tiếp. Khi Nginx làm reverse proxy, có hai hướng rất dễ nhầm:

```text
 Client                               Backend
   |                                     ^
   | HTTP request                        |
   v                                     |
 Nginx -- (proxy_set_header) ----------> |
   ^                                     |
   | <------------- upstream response --- |
   |
   +-- (add_header) --> HTTP response --> Client
```

| Nhu cầu | Chỉ thị thường dùng | Chiều dữ liệu |
| --- | --- | --- |
| Đặt header trên request gửi tới backend HTTP | `proxy_set_header` | Nginx → backend |
| Bổ sung header vào response trả về client | `add_header` | Nginx → client |
| Ẩn một header từ response của HTTP upstream | `proxy_hide_header` | Lọc backend → client |
| Cấu hình giá trị response khi Nginx tự trả | `return`, `add_header` và các module tương ứng | Nginx → client |

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;

    # Header request gửi đến backend.
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    # Header response được thêm khi Nginx trả cho client.
    add_header X-Gateway "nginx-api" always;
}
```

Backend có thể nhận `X-Forwarded-Proto` nhưng client không mặc nhiên nhận header đó. Ngược lại, `X-Gateway` xuất hiện trên response cho client mà không có nghĩa Nginx đã gửi nó vào request tới backend.

**Lưu ý:** `add_header` dùng để **bổ sung** trường phản hồi, không phải công cụ thay thế mọi header đang tồn tại. Nếu upstream đã gửi cùng tên header, cần kiểm tra nguy cơ xuất hiện hai giá trị hoặc nhiều trường cùng tên và thiết kế một nguồn quản lý thống nhất.

## 3. Cú pháp và ngữ cảnh của add_header

Cú pháp:

```nginx
add_header name value [always];
```

Trong đó:

- `name`: tên header, ví dụ `X-Lab-Mode` hoặc `Cache-Control`.
- `value`: chuỗi hay giá trị có sử dụng biến Nginx, ví dụ `"no-store"` hoặc `$request_id`.
- `always`: tham số tùy chọn, yêu cầu áp dụng trên response bất kể mã trạng thái, khi request đã đi tới giai đoạn tạo response có xử lý chỉ thị này.

Những ngữ cảnh thường gặp: `http`, `server`, `location` và một số trường hợp `if` **bên trong `location`**. Không được đặt `add_header` tùy ý vào mọi khối `if` ở mọi vị trí. Trong thực hành, ưu tiên đặt ở `server` hoặc `location` rõ ràng để dễ dự đoán.

Ví dụ:

```nginx
server {
    listen 127.0.0.1:18092;
    server_name headers.lab.test;

    # Header có thể áp dụng trên các location kế thừa.
    add_header X-Lab-Scope "server" always;

    location = /health {
        default_type text/plain;
        return 200 "healthy\n";
    }
}
```

Ví dụ trên trả header `X-Lab-Scope: server` khi request vào `/health`, vì location không định nghĩa `add_header` riêng và có thể kế thừa chỉ thị từ `server`.

### 3.1. Giá trị biến động và giá trị rỗng

Nginx hỗ trợ biến trong giá trị:

```nginx
add_header X-Lab-Request-ID $request_id always;
```

`$request_id` là một biến Nginx được dùng để nhận diện request. Tuy nhiên, muốn theo dõi xuyên nhiều proxy và backend, phải có quy ước tạo và chuyển ID thống nhất, không chỉ thêm một response header là hoàn tất truy vết.

Nếu giá trị một `add_header` sau khi đánh giá là **chuỗi rỗng**, Nginx không gửi header đó. Vì thế `always` không thể buộc một header có giá trị rỗng xuất hiện. Hãy kiểm tra biến đang sử dụng khi thấy header không có dù đã thêm `always`.

### 3.2. Header tên tùy chỉnh và header chuẩn

Trong lab có thể dùng `X-Lab-Mode` để nhận diện kết quả. Với hệ thống thực, thường dùng header chuẩn khi có thể, chẳng hạn `Cache-Control`, `Content-Security-Policy`, `Strict-Transport-Security` hoặc `Vary`. Tiền tố `X-` vẫn dùng được cho mục đích riêng nhưng không có nghĩa header đó đã được chuẩn hóa hay có cơ chế bảo mật đặc biệt.

## 4. add_header mặc định áp dụng lên status nào?

Nếu **không có `always`**, Nginx chỉ bổ sung header cho các mã phản hồi sau:

**200, 201, 204, 206, 301, 302, 303, 304, 307 và 308.**

Danh sách này quan trọng hơn cách gọi chung “chỉ trên request thành công”: nó bao gồm một số mã chuyển hướng và 304 Not Modified, không chỉ 2xx.

| Status | Tình huống | `add_header` không `always` | `add_header ... always` |
| --- | --- | --- | --- |
| **200 OK** | Thành công | Có | Có |
| **201 Created** | Tạo tài nguyên | Có | Có |
| **204 No Content** | Thành công, không có body | Có | Có |
| **206 Partial Content** | Phản hồi một phần nội dung | Có | Có |
| **301/302/303** | Chuyển hướng | Có | Có |
| **304 Not Modified** | Kiểm tra cache | Có | Có |
| **307/308** | Chuyển hướng giữ method theo chuẩn | Có | Có |
| **400 Bad Request** | Yêu cầu không hợp lệ | Không | Có* |
| **401 Unauthorized** | Cần xác thực | Không | Có* |
| **403 Forbidden** | Từ chối truy cập | Không | Có* |
| **404 Not Found** | Không tìm thấy | Không | Có* |
| **429 Too Many Requests** | Vượt giới hạn tần suất | Không | Có* |
| **500 Internal Server Error** | Lỗi máy chủ | Không | Có* |
| **502/503/504** | Lỗi đường upstream hoặc dịch vụ | Không | Có* |

Dấu * nghĩa là response phải đi qua cấu hình/header filter tương ứng và thật sự được gửi tới client. Ví dụ request bị ngắt ở mức TCP/TLS hoặc cấu hình `return 444` (đóng kết nối mà không gửi HTTP response) thì không có header để thêm. `always` không biến mọi loại lỗi mạng thành một HTTP response.

**Điểm cần nhớ:** `always` không làm đổi mã 404 thành 200; nó chỉ thay quy tắc **đính kèm header** khi Nginx tạo response.

## 5. Lab: cùng một header, khác mã trạng thái

### 5.1. Điều kiện thực hành

Sử dụng máy Linux có Nginx và curl. Chọn cổng lab **18092** trên `127.0.0.1` để không ảnh hưởng dịch vụ 80/443. Hostname `headers.lab.test` chỉ dùng thử, không cần DNS công khai.

Kiểm tra phiên bản và các file include:

```bash
nginx -v
curl --version
sudo nginx -T
```

Trên nhiều bản cài, file trong `/etc/nginx/conf.d/*.conf` được include **bên trong ngữ cảnh `http`**. Hãy xác nhận bằng `nginx -T` trước khi thêm cấu hình, không bọc `http { }` thứ hai vào file đã nằm trong `http`.

### 5.2. Cấu hình mẫu đầy đủ

Giả sử `/etc/nginx/conf.d/add-header-lab.conf` được include từ `http`, nội dung:

```nginx
server {
    listen 127.0.0.1:18092 default_server;
    server_name headers.lab.test;
    default_type text/plain;

    # Nhóm A: add_header không có "always".
    location = /ordinary-200 {
        add_header X-Lab-Mode "ordinary";
        return 200 "ordinary 200\n";
    }

    location = /ordinary-302 {
        add_header X-Lab-Mode "ordinary";
        return 302 /always-200;
    }

    location = /ordinary-404 {
        add_header X-Lab-Mode "ordinary";
        return 404 "ordinary 404\n";
    }

    location = /ordinary-500 {
        add_header X-Lab-Mode "ordinary";
        return 500 "ordinary 500\n";
    }

    # Nhóm B: add_header có "always".
    location = /always-200 {
        add_header X-Lab-Mode "always" always;
        return 200 "always 200\n";
    }

    location = /always-302 {
        add_header X-Lab-Mode "always" always;
        return 302 /always-200;
    }

    location = /always-401 {
        add_header X-Lab-Mode "always" always;
        return 401 "always 401\n";
    }

    location = /always-404 {
        add_header X-Lab-Mode "always" always;
        return 404 "always 404\n";
    }

    location = /always-500 {
        add_header X-Lab-Mode "always" always;
        return 500 "always 500\n";
    }

    location = /always-204 {
        add_header X-Lab-Mode "always" always;
        return 204;
    }
}
```

Mỗi `location = ...` khớp chính xác URI. Các phản hồi 404 và 500 được tạo **có chủ đích** cho lab, không đại diện một lỗi thật của backend. Cấu hình này không cần backend vì Nginx tự trả response qua `return`.

Kiểm tra cấu hình trước khi nạp:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

Nếu dịch vụ chưa chạy, cần khởi động bằng công cụ quản lý dịch vụ tương ứng. Trên môi trường không dùng systemd, một Nginx đang chạy có thể được reload bằng `sudo nginx -s reload`. Nếu cổng 18092 đã bị chiếm, chọn một cổng khác và đổi đồng bộ trong file cùng lệnh thử.

### 5.3. Test 200: hai cách đều có header

Không cần sửa DNS vì `curl --resolve` ép hostname/cổng về loopback:

```bash
curl --noproxy '*' -i \
  --resolve 'headers.lab.test:18092:127.0.0.1' \
  'http://headers.lab.test:18092/ordinary-200'
```

Trích phản hồi mong đợi:

```http
HTTP/1.1 200 OK
X-Lab-Mode: ordinary

ordinary 200
```

Thử phiên bản có `always`:

```bash
curl --noproxy '*' -i \
  --resolve 'headers.lab.test:18092:127.0.0.1' \
  'http://headers.lab.test:18092/always-200'
```

Kết quả phải có `HTTP/1.1 200 OK` và `X-Lab-Mode: always`.

**Kết luận:** Với 200, cả hai cấu hình đều gửi header. Chỉ test 200 thì chưa chứng minh được tác dụng của `always`.

### 5.4. Test 404: đây là khác biệt cốt lõi

Không có `always`:

```bash
curl --noproxy '*' -i \
  --resolve 'headers.lab.test:18092:127.0.0.1' \
  'http://headers.lab.test:18092/ordinary-404'
```

Kết quả: mã **404**, nhưng **không có `X-Lab-Mode: ordinary`**.

Có `always`:

```bash
curl --noproxy '*' -i \
  --resolve 'headers.lab.test:18092:127.0.0.1' \
  'http://headers.lab.test:18092/always-404'
```

Trích kết quả:

```http
HTTP/1.1 404 Not Found
X-Lab-Mode: always

always 404
```

Mã 404 vẫn giữ nguyên. Giá trị `always` chỉ làm header hiện diện trong response mà client nhận.

### 5.5. Test 500 và 401

```bash
curl --noproxy '*' -i \
  --resolve 'headers.lab.test:18092:127.0.0.1' \
  'http://headers.lab.test:18092/ordinary-500'

curl --noproxy '*' -i \
  --resolve 'headers.lab.test:18092:127.0.0.1' \
  'http://headers.lab.test:18092/always-500'

curl --noproxy '*' -i \
  --resolve 'headers.lab.test:18092:127.0.0.1' \
  'http://headers.lab.test:18092/always-401'
```

Dự kiến:

- `ordinary-500`: status 500, không có `X-Lab-Mode`.
- `always-500`: status 500, có `X-Lab-Mode: always`.
- `always-401`: status 401, có `X-Lab-Mode: always`.

`return 401` trong lab chỉ minh họa mã trạng thái. Một endpoint xác thực HTTP thật thường cần thêm thách thức xác thực (như `WWW-Authenticate`) hoặc cơ chế ứng dụng tương ứng; bài lab **không** triển khai hệ xác thực.

### 5.6. Test 302: không cần always vẫn có header

```bash
curl --noproxy '*' -i \
  --resolve 'headers.lab.test:18092:127.0.0.1' \
  'http://headers.lab.test:18092/ordinary-302'
```

Kết quả mong đợi có **302**, `Location` và **`X-Lab-Mode: ordinary`**. Mã 302 nằm trong danh sách mặc định của `add_header`.

Ở bước này **không dùng `-L`**. Nếu dùng `curl -L -i`, output sẽ chứa response 302 đầu tiên và response 200 tiếp theo; dễ nhầm header thuộc response nào. Khi cần kiểm tra đích redirect, sử dụng riêng:

```bash
curl --noproxy '*' -i -L --max-redirs 3 \
  --resolve 'headers.lab.test:18092:127.0.0.1' \
  'http://headers.lab.test:18092/ordinary-302'
```

Trình duyệt có thể ghi nhớ redirect vĩnh viễn; lab dùng 302 để tránh nhầm với các redirect 301/308 đã được cache.

### 5.7. Test 204: có header nhưng không có body

```bash
curl --noproxy '*' -i \
  --resolve 'headers.lab.test:18092:127.0.0.1' \
  'http://headers.lab.test:18092/always-204'
```

Dự kiến trả **204 No Content** và `X-Lab-Mode: always`; **không có response body**. Đừng kết luận header không tồn tại chỉ vì body rỗng.

### 5.8. Chỉ xem headers mà không đổi method

Khi muốn xem header trong một request GET thông thường:

```bash
curl --noproxy '*' -sS -D - -o /dev/null \
  --resolve 'headers.lab.test:18092:127.0.0.1' \
  'http://headers.lab.test:18092/always-404'
```

- `-D -` in headers ra stdout.
- `-o /dev/null` bỏ qua body.
- `-sS` giảm tiến trình hiển thị nhưng vẫn cho thấy lỗi.

`curl -I` gửi request HEAD, không phải GET. HEAD rất hữu ích để xem metadata, nhưng một ứng dụng/backend có thể xử lý HEAD khác GET; vì vậy hãy dùng `-D - -o /dev/null` nếu cần đánh giá response của GET.

## 6. Ma trận nghiệm thu lab

| Test | URI | Status | Header `X-Lab-Mode` kỳ vọng |
| --- | --- | --- | --- |
| T1 | `/ordinary-200` | 200 | `ordinary` |
| T2 | `/always-200` | 200 | `always` |
| T3 | `/ordinary-302` | 302 | `ordinary` |
| T4 | `/always-302` | 302 | `always` |
| T5 | `/ordinary-404` | 404 | **Không có** |
| T6 | `/always-404` | 404 | `always` |
| T7 | `/ordinary-500` | 500 | **Không có** |
| T8 | `/always-500` | 500 | `always` |
| T9 | `/always-401` | 401 | `always` |
| T10 | `/always-204` | 204 | `always`; body rỗng |

Có thể chạy tuần tự bằng shell:

```bash
for path in ordinary-200 always-200 ordinary-302 always-302 \
            ordinary-404 always-404 ordinary-500 always-500 \
            always-401 always-204; do
    printf '\n=== /%s ===\n' "$path"
    curl --noproxy '*' -sS -D - -o /dev/null \
      --resolve 'headers.lab.test:18092:127.0.0.1' \
      "http://headers.lab.test:18092/$path"
done
```

Mỗi response có thể có thêm các header như `Server`, `Date` hoặc `Content-Length`. Chỉ dùng mã trạng thái và `X-Lab-Mode` để đối chiếu tiêu chí của bài.

Không tự cho rằng mã 404/500 do `return` và mã 404/500 do một ứng dụng bên ngoài tạo sẽ luôn có cùng tập header: cấu hình `location`, internal redirect, các module xử lý response và kế thừa `add_header` có thể khác nhau. Những trường hợp đó được kiểm tra ở phần tiếp theo.

## 7. Quy tắc kế thừa add_header: lỗi thường gặp thứ hai

Ở các cấu hình Nginx truyền thống, một ngữ cảnh con chỉ kế thừa các `add_header` ở ngữ cảnh cha **nếu ngữ cảnh con không khai báo một `add_header` nào của riêng mình**. Chỉ cần thêm một `add_header` trong `location`, các `add_header` từ `server` có thể không còn được kế thừa.

Đây là quy tắc rất quan trọng với header bảo mật. Các phiên bản Nginx mới có thêm tùy chọn điều chỉnh hành vi kế thừa; vì vậy luôn kiểm tra phiên bản và các chỉ thị thực tế của hệ thống. Ví dụ dưới đây giả định cơ chế kế thừa mặc định.

### 7.1. Ví dụ header ở server bị mất trong location

```nginx
server {
    listen 127.0.0.1:18093;
    server_name inherit.lab.test;

    add_header X-Lab-Parent "from-server" always;
    add_header X-Content-Type-Options "nosniff" always;

    location = /inherited {
        return 200 "INHERITED\n";
    }

    location = /child-only {
        add_header X-Lab-Child "from-location" always;
        return 200 "CHILD ONLY\n";
    }

    location = /explicit-both {
        add_header X-Lab-Parent "from-server" always;
        add_header X-Content-Type-Options "nosniff" always;
        add_header X-Lab-Child "from-location" always;
        return 200 "EXPLICIT BOTH\n";
    }
}
```

Dự kiến với kế thừa mặc định:

- `/inherited`: có `X-Lab-Parent` và `X-Content-Type-Options`.
- `/child-only`: có `X-Lab-Child` nhưng **không có** hai header ở server.
- `/explicit-both`: có cả ba do đã khai báo tường minh trong location.

Như vậy, thiếu header chưa chắc do thiếu `always`. Có thể header không còn trong tập chỉ thị hiệu lực vì **ngữ cảnh con đã thay thế kế thừa**.

### 7.2. Làm sao tránh lặp không kiểm soát?

Một số hướng tiếp cận:

1. Tập trung các response header áp dụng chung tại `server` hoặc `http`, hạn chế khai báo `add_header` cục bộ nếu không cần.
2. Khi cần header riêng cho `location`, lặp có chủ đích những header chung, hoặc dùng một file `include` chứa các chỉ thị `add_header` chung và include ở các ngữ cảnh phù hợp. Không assume file include là một cơ chế “merge” tự động.
3. Với phiên bản Nginx hỗ trợ điều chỉnh kế thừa, nghiên cứu cú pháp của chính phiên bản đó và chọn chiến lược phù hợp. Kiểm tra kết quả bằng `nginx -T` và request thật.
4. Thêm các trường hợp kiểm thử ở `location` đặc biệt (API, static, error page, redirect) để phát hiện mất header sau khi thay cấu hình.

**Lưu ý khi tái hiện lab:** ví dụ cổng 18093 là một server **bổ sung**, không thay thế server 18092. Nếu hệ thống đã có listener trùng cổng, chọn cổng riêng khác và kiểm tra `nginx -t`.

## 8. add_header trong reverse proxy và response lỗi từ backend

Giả sử backend HTTP chạy tại `127.0.0.1:3000`. Cấu hình:

```nginx
server {
    listen 127.0.0.1:18094;
    server_name api.lab.test;

    location /api/ {
        proxy_pass http://127.0.0.1:3000/;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        add_header X-Gateway "nginx" always;
        add_header X-Content-Type-Options "nosniff" always;
    }
}
```

Nginx nhận request đến `/api/orders` và chuyển sang backend tại URI `/orders` do URI `/` cuối `proxy_pass` thay tiền tố `/api/`. Các header `X-Gateway` và `X-Content-Type-Options` được thêm ở **response trả cho client**, không phải request gửi đến backend.

Giả sử backend trả 404:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error":"not_found"}
```

Theo hành vi proxy thường gặp, Nginx chuyển status/body đó về client. Vì có `always`, `X-Gateway: nginx` vẫn được thêm:

```http
HTTP/1.1 404 Not Found
X-Gateway: nginx
X-Content-Type-Options: nosniff
Content-Type: application/json

{"error":"not_found"}
```

Nếu bỏ `always` khỏi hai `add_header` trong location, 404 không nằm trong danh sách mặc định, nên chúng có thể biến mất.

### 8.1. Nếu upstream trả 502 hoặc Nginx tự tạo 502/504

- Backend đóng kết nối hoặc trả HTTP sai định dạng: Nginx có thể trả 502.
- Backend không phản hồi kịp: Nginx có thể trả 504.
- Với `add_header ... always` có hiệu lực ở response cuối, header của gateway có thể vẫn xuất hiện để client nhận diện Nginx.

Nhưng điều này **không** chứng minh backend đã được gọi thành công. Để xác định nguồn lỗi, cần dùng access log, error log và các biến như `$upstream_addr`, `$upstream_status`, `$upstream_response_time`.

### 8.2. Header trùng với header từ backend

Nếu upstream đã có `Cache-Control`, thêm:

```nginx
add_header Cache-Control "no-store" always;
```

có thể tạo thêm một trường `Cache-Control` thay vì đơn giản ghi đè trường cũ. Tùy ngữ nghĩa header, nhiều giá trị có thể hợp lệ, mâu thuẫn hoặc khiến client xử lý không như kỳ vọng. Khi gateway phải thống nhất chính sách, cần kiểm tra header upstream và cân nhắc chặn header upstream bằng `proxy_hide_header` trước khi bổ sung giá trị đã xác định.

Ví dụ **chỉ dùng khi chủ động sở hữu chính sách cache của response API**:

```nginx
location /private-api/ {
    proxy_pass http://127.0.0.1:3000;

    proxy_hide_header Cache-Control;
    add_header Cache-Control "private, no-store" always;
}
```

Cấu hình này không tự giải quyết mọi header khác như `Expires` hoặc `Surrogate-Control`, và cần kiểm tra chính sách cache toàn bộ chuỗi proxy/CDN. Không áp dụng máy móc cho file tĩnh hoặc response được phép cache.

### 8.3. error_page và chuyển xử lý nội bộ

Khi Nginx dùng `error_page` để chuyển lỗi sang URI hoặc named location, request có thể được xử lý trong **location khác** trước khi trả response cuối. Nếu location đích có `add_header` riêng, quy tắc kế thừa có thể làm khác tập header so với location ban đầu.

Vì vậy với error page, hãy kiểm tra **response thực nhận**, không chỉ nhìn một đoạn cấu hình:

```bash
curl --noproxy '*' -i \
  --resolve 'api.lab.test:18094:127.0.0.1' \
  'http://api.lab.test:18094/api/unknown'
```

Một response 404 từ backend được proxy tiếp và một response 404 do `error_page` xử lý lại có thể có đường đi khác nhau. `always` quyết định điều kiện theo status **trong ngữ cảnh có hiệu lực**, không tự đảm bảo mọi location đều mang cùng header.

## 9. Ứng dụng thực tế: bảo mật, cache và CORS

### 9.1. Header bảo mật

Ví dụ thêm header hạn chế trình duyệt đoán kiểu nội dung:

```nginx
add_header X-Content-Type-Options "nosniff" always;
```

Dùng `always` giúp chính sách xuất hiện cả trên response lỗi 4xx/5xx khi các response đó được xử lý trong ngữ cảnh này.

Đối với HTTPS, một ví dụ HSTS:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /path/to/fullchain.pem;
    ssl_certificate_key /path/to/privatekey.pem;

    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

Chỉ áp dụng khi đã có TLS hoạt động đúng và chính sách HTTPS đã được xác định. Giá trị `max-age=300` ngắn để minh họa kiểm thử; production có thể cần giá trị khác sau đánh giá. **Đừng vội bật `includeSubDomains` hoặc `preload`** vì điều đó ảnh hưởng tên miền con và khả năng quay lại HTTP. Trình duyệt chỉ chấp nhận HSTS trên kết nối HTTPS hợp lệ; đặt header trên HTTP không thay thế cấu hình TLS.

Các chính sách phức tạp như `Content-Security-Policy` cần dựa trên tài nguyên thật của ứng dụng; không copy một chuỗi CSP quá chặt hoặc quá lỏng rồi cho rằng site đã an toàn.

### 9.2. Cache-Control

Đối với response nhạy cảm hoặc endpoint không nên lưu cache:

```nginx
location /account/ {
    proxy_pass http://127.0.0.1:3000;
    add_header Cache-Control "no-store" always;
}
```

Như vậy response lỗi trong phạm vi location cũng được gắn `Cache-Control`, trừ các ngoại lệ đã nêu. Tuy nhiên, nếu backend đã gửi Cache-Control, cần xét việc trùng header; và nếu request rơi sang location khác do internal redirect, tập header áp dụng có thể thay đổi.

### 9.3. CORS: có header chưa chắc đã có chính sách đúng

Ví dụ minh họa một origin cố định đã được cho phép:

```nginx
location /public-api/ {
    proxy_pass http://127.0.0.1:3000;

    add_header Access-Control-Allow-Origin "https://app.example.com" always;
    add_header Vary "Origin" always;
}
```

`always` khiến browser nhận header CORS này ngay cả khi API trả 404/500, giúp code phía client đọc được phản hồi khi chính sách CORS cho phép. Tuy vậy:

- Không phản chiếu tùy ý header `Origin` của người dùng thành giá trị allow-origin nếu chưa xác thực bằng danh sách origin được tin cậy.
- Request preflight `OPTIONS` có các yêu cầu riêng như `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers` và response thích hợp; chỉ thêm allow-origin chưa đủ.
- Khi gửi cookie hoặc credentials, không được dùng `Access-Control-Allow-Origin: *` cùng `Access-Control-Allow-Credentials: true`.
- Nếu backend cũng gửi header CORS, tránh nhân đôi hoặc tạo mâu thuẫn.
- CORS là quy tắc browser thực thi, **không phải** cơ chế xác thực/phân quyền API; backend vẫn cần bảo vệ tài nguyên.

Đặc biệt, không đặt các header như `X-Forwarded-For`, `X-Real-IP` lên response chỉ vì chúng được dùng giữa proxy và backend: việc lộ chuỗi IP nội bộ hoặc dữ liệu hạ tầng không phải mục đích của response header.

## 10. Khi always không có tác dụng như mong đợi

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Header có trên 200, mất trên 404 | Thiếu `always` | Kiểm tra chỉ thị hiện hành, status từ `curl -i` |
| Đã có `always` nhưng header vẫn mất | Location khác xử lý, kế thừa bị thay, giá trị rỗng | `nginx -T`, xem location cuối và biến |
| Header xuất hiện hai lần | Backend và Nginx cùng thêm header | `curl -D -`, xem `proxy_hide_header` nếu cần |
| Header trên redirect bị hiểu là header trang đích | `curl -L` tự theo Location và hiển thị nhiều response | Bỏ `-L` để xem từng response riêng |
| Không thấy header khi kết nối lỗi | Không có HTTP response do TCP/TLS lỗi, timeout kết nối hoặc `return 444` | `curl -v`, log kết nối, `ss -lntp` |
| Header chỉ xuất hiện sau reload | Đã sửa file nhưng chưa nạp lại cấu hình | `nginx -t` rồi reload, xác minh `nginx -T` |
| Header bảo mật mất ở location API | `add_header` cục bộ chặn kế thừa từ server | So sánh server và location, khai báo chung có chủ đích |
| CORS 200 chạy nhưng 404 bị browser chặn | Không có CORS header trên response lỗi hoặc origin không được phép | Kiểm tra response bằng curl và kiểm thử preflight từ browser |
| HSTS không có hiệu quả | Truy cập HTTP hoặc TLS/chứng chỉ không hợp lệ | Thử HTTPS hợp lệ, xem chứng chỉ và response |
| Status không giống dự tính | `error_page`, proxy interception, upstream, cache, location khác | Đọc access/error log, upstream status |

### 10.1. Dùng curl kiểm tra response rõ ràng

Lệnh kiểm tra đơn lẻ nên thể hiện cả status và header:

```bash
curl --noproxy '*' -i -v \
  --resolve 'headers.lab.test:18092:127.0.0.1' \
  'http://headers.lab.test:18092/always-404'
```

Với `-v`, các dòng request có tiền tố `>`, response có tiền tố `<` trong trace; `-i` cũng in response headers trong output. Khi cần báo cáo bug, ghi URL, Host, IP:port, status, header và phiên bản Nginx. Không gửi cookie hoặc token thật vào bản ghi chẩn đoán công khai.

Nếu môi trường dùng biến proxy như `HTTP_PROXY` hoặc `HTTPS_PROXY`, `--noproxy '*'` giúp đảm bảo curl gọi trực tiếp máy lab. Nếu URL dùng hostname không có DNS, `--resolve` đúng host/cổng/IP giữ hostname trong URL nhưng ép kết nối về địa chỉ dự kiến.

### 10.2. Xem cấu hình đang có hiệu lực

```bash
sudo nginx -t
sudo nginx -T
sudo ss -lntp
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/access.log
```

Trên một số bản phân phối hoặc container, đường dẫn log khác ví dụ. `nginx -T` in toàn bộ cấu hình đã include, đôi khi chứa header bí mật hoặc đường dẫn chứng chỉ; hãy che thông tin nhạy cảm trước khi chia sẻ.

Nếu cần quan sát header đã phát ra, Nginx hỗ trợ các biến `$sent_http_...` tương ứng với response header. Với header `X-Lab-Mode`, dạng biến thường dùng là `$sent_http_x_lab_mode`. Chỉ log những trường cần thiết và kiểm tra kết quả thực tế của phiên bản đang vận hành.

## 11. Bài tập vận dụng và tiêu chí nghiệm thu

### Bài 1 — Chứng minh default khác always

Chạy đủ T1–T10 trong ma trận. Lập bảng status, có/không `X-Lab-Mode` và giá trị thực tế. Giải thích vì sao 302 có header khi không dùng `always` nhưng 404/500 lại không.

### Bài 2 — Truy tìm header bị mất vì kế thừa

Dùng server cổng 18093 ở mục 7. Kiểm thử `/inherited`, `/child-only` và `/explicit-both`. Chỉ ra cách khai báo một `add_header` tại location con có thể làm mất header bảo mật của cha, ngay cả khi header ở cha đã có `always`. Sau đó sửa cấu hình để cả ba location trả đủ header mong muốn.

### Bài 3 — Kết hợp reverse proxy

Nếu có một backend HTTP ở `127.0.0.1:3000`, cấu hình location `/api/` như mục 8. Kiểm thử endpoint trả 200 và endpoint trả 404. So sánh response trước/sau khi thêm `always`. Đừng dùng mã 404 từ một URL không khớp location `/api/` để kết luận về header ở location này.

### Bài 4 — Phân biệt header hai chiều

Trong một request qua Nginx, xác định header nào Nginx gửi tới backend bằng `proxy_set_header` và header nào Nginx gửi đến client bằng `add_header`. Giải thích vì sao thấy `X-Gateway` ở response không chứng minh backend nhận header đó.

### Bài 5 — Kiểm tra chính sách CORS/cache

Xây dựng một endpoint giả có response 200 và 404. Thêm một header `Cache-Control` hoặc CORS theo yêu cầu ứng dụng và kiểm chứng trên cả hai mã. Kiểm tra các trường hợp header trùng với backend; chỉ giữ những cấu hình có chính sách rõ ràng và an toàn.

**Hoàn thành bài khi người học có thể:**

- Nêu đúng cú pháp `add_header name value [always];` và những ngữ cảnh hợp lệ.
- Ghi nhớ rằng tập mã mặc định có 200/201/204/206, 301/302/303/304/307/308, nhưng không có 401/404/500.
- Dùng `always` để gửi header trên response lỗi khi response thật sự đi qua cấu hình có hiệu lực.
- Phân biệt `add_header` (response) với `proxy_set_header` (request upstream).
- Giải thích kế thừa và tái hiện tình huống một `add_header` ở location con làm mất các header của cha.
- Dùng `curl -i` hoặc `-D - -o /dev/null` để xác minh header thực tế, phân biệt response đầu tiên với response sau redirect.
- Trình bày ngoại lệ khi không có HTTP response, internal redirect sang location khác hoặc header value rỗng.
- Áp dụng CORS, HSTS, cache và header chẩn đoán có xét chính sách bảo mật, tránh lặp header và rò rỉ dữ liệu.

## 12. Tài liệu tham khảo

- [NGINX ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html): cú pháp `add_header`, `always`, mã status, ngữ cảnh và kế thừa.
- [NGINX ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, `proxy_set_header` và `proxy_hide_header`.
- [NGINX ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `server`, `location`, `error_page`.
- [curl manual](https://curl.se/docs/manpage.html): `-i`, `-v`, `-D`, `-L` và `--resolve` để xem response.
