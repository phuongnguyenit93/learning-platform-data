# So sánh proxy_pass có và không có URI bằng yêu cầu kiểm chứng

Hai cấu hình Nginx có thể chỉ khác một dấu gạch chéo nhưng gửi request tới backend với URI khác nhau. **proxy_pass http://app_backend;** không có phần URI sẽ giữ URI request theo quy tắc của Nginx; còn **proxy_pass http://app_backend/;** có phần URI là dấu gạch chéo, nên Nginx thay phần URI khớp với prefix của location bằng dấu gạch chéo đó.

Nếu không kiểm chứng, ứng dụng có thể nhận đường dẫn lặp prefix như **/api/api/users**, mất prefix mà backend cần, hoặc nhận URI khác với dự kiến. Những lỗi này thường xuất hiện sau khi đổi location, thêm dấu gạch chéo vào proxy_pass hoặc chuyển route sang upstream khác.

Bài thực hành này dựng một backend echo đơn giản, cấu hình ba location với ba dạng proxy_pass, gửi request có path và query string, rồi so sánh URI mà backend thực sự nhận. Sau đó, người học thử các trường hợp thiếu dấu gạch chéo, rewrite URI và regex location để hiểu giới hạn của quy tắc thay thế.

## 1. Mục tiêu và kiến thức cần có

Sau bài thực hành, người học có thể:

- Giải thích sự khác nhau giữa proxy_pass có URI và không có URI.
- Dự đoán URI upstream từ cặp location/proxy_pass.
- Kiểm chứng kết quả bằng request thật và response của backend.
- Hiểu vai trò của dấu gạch chéo cuối ở location và proxy_pass.
- Phân biệt request URI ban đầu, URI chuẩn hóa và query string.
- Nhận diện trường hợp rewrite, regex location và named location ảnh hưởng cách dùng proxy_pass.
- Sửa lỗi route bị lặp prefix hoặc mất prefix mà không thay đổi nhầm query string.
- Kiểm tra cấu hình bằng nginx -t trước khi reload.

Kiến thức cần có: server block, location prefix, upstream, proxy_pass, curl và cách đọc cấu hình Nginx. Bài dùng HTTP nội bộ để tập trung vào phép biến đổi URI; khi áp dụng vào hệ thống thật, vẫn cần giữ đúng cấu hình TLS, Host và forwarded headers của kiến trúc triển khai.

## 2. Quy tắc cần kiểm chứng

### 2.1. proxy_pass không có URI

Khi proxy_pass chỉ chỉ định scheme, hostname và port/upstream mà không có phần URI:

~~~nginx
location /api/ {
    proxy_pass http://app_backend;
}
~~~

Với request:

~~~http
GET /api/users?id=7 HTTP/1.1
Host: app.example.com
~~~

Nginx chuyển request tới upstream với URI **/api/users?id=7** nếu URI không bị thay đổi trước đó. Prefix **/api/** vẫn còn trong URI được gửi đi.

Khi xử lý request ban đầu, URI được chuyển tiếp theo dạng ban đầu mà client gửi. Nếu URI đã được thay đổi trong quá trình xử lý, quy tắc chuyển tiếp sẽ dùng URI đã chuẩn hóa theo hành vi rewrite tương ứng.

### 2.2. proxy_pass có URI

Khi proxy_pass có phần URI sau hostname/upstream:

~~~nginx
location /api/ {
    proxy_pass http://app_backend/;
}
~~~

Phần URI request khớp với prefix location được thay bằng URI ghi trong proxy_pass. Với request **/api/users?id=7**, phần **/api/** được thay bằng **/**, nên upstream nhận:

~~~http
GET /users?id=7 HTTP/1.1
~~~

Nếu dùng URI đích **/internal/**:

~~~nginx
location /api/ {
    proxy_pass http://app_backend/internal/;
}
~~~

thì request **/api/users?id=7** được chuyển thành **/internal/users?id=7**.

### 2.3. Bảng so sánh cốt lõi

| Location | proxy_pass | URI upstream mong đợi |
|---|---|---|
| /keep/ | http://app_backend | /keep/users?id=7 |
| /strip/ | http://app_backend/ | /users?id=7 |
| /map/ | http://app_backend/internal/ | /internal/users?id=7 |

Query string **id=7** được giữ lại trong các ví dụ này vì proxy_pass không chỉ định query string mới.

Phần URI trong proxy_pass được dùng để thay phần URI khớp với location. Nó không đơn giản là “thêm một prefix” vào toàn bộ request. Muốn dự đoán đúng kết quả, phải xem cả prefix location và URI đích.

### 2.4. Dấu gạch chéo cuối là một phần của URI

Các cấu hình sau không tương đương:

~~~nginx
location /api/ {
    proxy_pass http://app_backend;
}
~~~

và:

~~~nginx
location /api/ {
    proxy_pass http://app_backend/;
}
~~~

Ở ví dụ đầu, proxy_pass không có URI. Ở ví dụ sau, URI đích là **/**. Một dấu gạch chéo làm thay đổi quy tắc chuyển URI.

Khi location prefix kết thúc bằng dấu gạch chéo và request được xử lý bởi proxy_pass hoặc một số directive proxy tương ứng, Nginx có xử lý đặc biệt: request khớp chính xác prefix nhưng thiếu dấu gạch chéo cuối thường nhận redirect 301 để thêm dấu gạch chéo. Ví dụ, location **/api/** có thể redirect **/api** sang **/api/**.

Không tự ý thêm hoặc xóa dấu gạch chéo để “cho đẹp”. Hãy dự đoán URI upstream và kiểm thử request có cũng như không có dấu gạch chéo cuối.

## 3. Chuẩn bị môi trường thử nghiệm

Bài thực hành dùng Docker Compose với hai container Nginx:

- **backend:** Nginx echo lại URI mà nó nhận.
- **proxy:** Nginx phía trước với ba location dùng ba dạng proxy_pass.

Tạo một thư mục làm việc:

~~~text
nginx-proxy-pass-lab/
  compose.yaml
  backend.conf
  proxy.conf
~~~

Không mount cấu hình vào hệ thống Nginx đang phục vụ production. Chạy bài trong môi trường local hoặc staging riêng.

### 3.1. File compose.yaml

~~~yaml
services:
  backend:
    image: nginx:stable-alpine
    volumes:
      - ./backend.conf:/etc/nginx/conf.d/default.conf:ro
    expose:
      - "8080"

  proxy:
    image: nginx:stable-alpine
    depends_on:
      - backend
    ports:
      - "8080:80"
    volumes:
      - ./proxy.conf:/etc/nginx/conf.d/default.conf:ro
~~~

Compose tạo network riêng để service **proxy** truy cập backend bằng DNS service name **backend**. Cổng 8080 trên máy host được ánh xạ tới port 80 của proxy. Backend chỉ expose port trong network Compose, không publish trực tiếp ra host.

Tag **nginx:stable-alpine** giúp lab dễ chạy trên nhiều máy, nhưng có thể thay đổi theo thời gian. Khi cần tái lập kết quả chính xác, ghi lại image digest hoặc pin phiên bản image đã được nhóm kiểm thử phê duyệt.

### 3.2. File backend.conf

~~~nginx
server {
    listen 8080;
    server_name _;

    default_type text/plain;

    location / {
        return 200 "request_uri=$request_uri | uri=$uri | args=$args | host=$host";
    }
}
~~~

Backend không xử lý nghiệp vụ. Nó trả lại các biến:

- **$request_uri:** URI request mà backend nhận, bao gồm query string.
- **$uri:** URI hiện tại đã được Nginx chuẩn hóa, không bao gồm query string.
- **$args:** query string hiện tại.
- **$host:** host mà backend nhìn thấy.

Phản hồi này giúp quan sát trực tiếp đường dẫn đã được proxy chuyển tiếp. Nếu cần, có thể xem thêm access log của backend để đối chiếu.

### 3.3. File proxy.conf

~~~nginx
upstream echo_backend {
    server backend:8080;
}

server {
    listen 80;
    server_name _;

    proxy_set_header Host $host;

    location /keep/ {
        proxy_pass http://echo_backend;
    }

    location /strip/ {
        proxy_pass http://echo_backend/;
    }

    location /map/ {
        proxy_pass http://echo_backend/internal/;
    }
}
~~~

Ba location có cùng cấu trúc prefix nhưng phần URI của proxy_pass khác nhau:

- **/keep/** không khai báo URI đích nên giữ prefix.
- **/strip/** khai báo URI đích là **/** nên thay prefix bằng root.
- **/map/** khai báo URI đích là **/internal/** nên thay prefix bằng path mới.

Directive **proxy_set_header Host $host** đặt ở server context để cả ba location gửi cùng Host cho backend. Không khai báo thêm proxy_set_header riêng trong từng location của bài này, vì directive cùng loại ở context con có quy tắc kế thừa cần được xem xét.

## 4. Khởi động và kiểm tra cú pháp

Tại thư mục có compose.yaml, chạy:

~~~bash
docker compose config
docker compose up -d
docker compose ps
~~~

Xác nhận hai service đã chạy. Kiểm tra cấu hình bên trong từng container:

~~~bash
docker compose exec backend nginx -t
docker compose exec proxy nginx -t
~~~

Xem log nếu container không khởi động:

~~~bash
docker compose logs backend
docker compose logs proxy
~~~

Nếu Docker Compose không tìm thấy file cấu hình, kiểm tra tên file, thư mục hiện tại và bind mount. Trên Windows, đường dẫn mount và quyền truy cập file có thể phụ thuộc cách Docker Desktop chia sẻ thư mục.

Không tiếp tục kiểm thử request nếu Nginx proxy chưa khởi động hoặc nginx -t báo lỗi. Sửa lỗi trước, rồi chạy lại lệnh kiểm tra.

## 5. Thử nghiệm 1: proxy_pass không có URI

Gửi request tới location **/keep/**:

~~~bash
curl -i "http://127.0.0.1:8080/keep/users?id=7"
~~~

Response body dự kiến có dạng:

~~~text
request_uri=/keep/users?id=7 | uri=/keep/users | args=id=7 | host=127.0.0.1
~~~

Backend nhận đầy đủ prefix **/keep/**. Query string **id=7** cũng được giữ nguyên.

Ghi kết quả:

| Trường | Giá trị quan sát |
|---|---|
| URI client gửi | /keep/users?id=7 |
| Location được chọn | /keep/ |
| proxy_pass có URI? | Không |
| URI backend nhận | /keep/users?id=7 |
| Query string | id=7 |

Nếu backend nhận **/keep/users?id=7**, kết quả phù hợp với quy tắc proxy_pass không có URI.

## 6. Thử nghiệm 2: proxy_pass có URI là dấu gạch chéo

Gửi request tới location **/strip/**:

~~~bash
curl -i "http://127.0.0.1:8080/strip/users?id=7"
~~~

Response body dự kiến:

~~~text
request_uri=/users?id=7 | uri=/users | args=id=7 | host=127.0.0.1
~~~

Prefix **/strip/** đã được thay bằng URI **/** trong proxy_pass. Backend chỉ nhận **/users?id=7**.

Ghi kết quả:

| Trường | Giá trị quan sát |
|---|---|
| URI client gửi | /strip/users?id=7 |
| Location được chọn | /strip/ |
| URI trong proxy_pass | / |
| URI backend nhận | /users?id=7 |
| Query string | id=7 |

Đây là mẫu thường dùng khi muốn public prefix ở Nginx được bỏ trước khi chuyển tới ứng dụng. Ví dụ client gọi **/api/users**, còn backend chỉ có route **/users**.

## 7. Thử nghiệm 3: thay prefix bằng một URI khác

Gửi request tới location **/map/**:

~~~bash
curl -i "http://127.0.0.1:8080/map/users?id=7"
~~~

Response body dự kiến:

~~~text
request_uri=/internal/users?id=7 | uri=/internal/users | args=id=7 | host=127.0.0.1
~~~

Prefix **/map/** được thay bằng **/internal/**. Backend nhận **/internal/users?id=7**.

Ghi kết quả:

| Trường | Giá trị quan sát |
|---|---|
| URI client gửi | /map/users?id=7 |
| Location được chọn | /map/ |
| URI trong proxy_pass | /internal/ |
| URI backend nhận | /internal/users?id=7 |
| Query string | id=7 |

Mẫu này hữu ích khi public route khác với route nội bộ của ứng dụng. Cần thống nhất mapping giữa Nginx và backend để không tạo route trùng hoặc chuyển nhầm endpoint.

## 8. So sánh kết quả của ba thử nghiệm

| Client request | Location | proxy_pass | Backend nhận |
|---|---|---|---|
| /keep/users?id=7 | /keep/ | http://echo_backend | /keep/users?id=7 |
| /strip/users?id=7 | /strip/ | http://echo_backend/ | /users?id=7 |
| /map/users?id=7 | /map/ | http://echo_backend/internal/ | /internal/users?id=7 |

Trả lời các câu hỏi:

1. Trường hợp nào giữ nguyên prefix client gửi?
2. Trường hợp nào loại bỏ prefix?
3. Trường hợp nào thay prefix bằng một path khác?
4. Query string có thay đổi không?
5. Nếu backend chỉ định nghĩa route **/users**, location nào phù hợp?
6. Nếu backend định nghĩa route **/internal/users**, location nào phù hợp?

Không kết luận dựa trên tên location. URI được gửi tới upstream phụ thuộc vào cả location matching và URI trong proxy_pass.

## 9. Thử nghiệm dấu gạch chéo cuối của location

Gửi request không có dấu gạch chéo cuối:

~~~bash
curl -i "http://127.0.0.1:8080/keep"
~~~

Vì cấu hình có location prefix **/keep/** và request được xử lý bằng proxy_pass, Nginx có thể trả **301** với Location thêm dấu gạch chéo:

~~~http
HTTP/1.1 301 Moved Permanently
Location: http://127.0.0.1:8080/keep/
~~~

Kiểm tra tương tự:

~~~bash
curl -i "http://127.0.0.1:8080/strip"
curl -i "http://127.0.0.1:8080/map"
~~~

Quan sát status và Location. Có thể dùng tùy chọn **-L** nếu muốn curl tự theo redirect:

~~~bash
curl -i -L "http://127.0.0.1:8080/keep"
~~~

Redirect này là hành vi đặc biệt của prefix location kết thúc bằng dấu gạch chéo khi dùng proxy_pass và một số directive proxy khác. Nếu cần xử lý URI không có slash theo chính sách riêng, khai báo location exact tương ứng thay vì giả định location prefix sẽ tự xử lý theo cách mong muốn.

Ví dụ có thể khai báo rõ:

~~~nginx
location = /keep {
    return 301 /keep/;
}

location /keep/ {
    proxy_pass http://echo_backend;
}
~~~

Khi đó, hành vi với **/keep** được mô tả tường minh. Chỉ thêm location exact nếu đây là chính sách route mong muốn.

## 10. Thử nghiệm query string

Query string không tham gia vào việc chọn prefix location. Nó thường được giữ lại khi proxy_pass thay phần path như các ví dụ ở trên.

Thử nhiều tham số:

~~~bash
curl -i "http://127.0.0.1:8080/map/users?role=admin&page=2&sort=name"
~~~

Backend dự kiến nhận:

~~~text
request_uri=/internal/users?role=admin&page=2&sort=name | uri=/internal/users | args=role=admin&page=2&sort=name | host=127.0.0.1
~~~

Thử request không có query:

~~~bash
curl -i "http://127.0.0.1:8080/map/users"
~~~

Backend nhận **/internal/users** và **$args** rỗng.

Trong bài này proxy_pass không khai báo query string mới, vì vậy các tham số gốc được giữ lại. Khi proxy_pass có URI kèm tham số riêng hoặc cấu hình rewrite thay đổi args, quy tắc có thể khác; cần kiểm tra tài liệu directive và thử bằng request cụ thể thay vì suy đoán.

## 11. Thử nghiệm URI đã được rewrite

Khi request URI đã được thay đổi bằng rewrite trong location và dùng cờ **break**, cách xử lý proxy_pass có thể khác với trường hợp thay prefix thông thường.

Thêm location thử nghiệm vào server block proxy:

~~~nginx
location /rewrite/ {
    rewrite ^/rewrite/(.*)$ /v2/$1 break;
    proxy_pass http://echo_backend/ignored/;
}
~~~

Kiểm tra cú pháp rồi reload:

~~~bash
docker compose exec proxy nginx -t
docker compose exec proxy nginx -s reload
~~~

Gửi request:

~~~bash
curl -i "http://127.0.0.1:8080/rewrite/users?id=7"
~~~

Vì rewrite đã thay URI thành **/v2/users** và dùng **break**, phần URI ghi trong proxy_pass bị bỏ qua; Nginx chuyển URI đã thay đổi tới upstream. Backend dự kiến nhận:

~~~text
request_uri=/v2/users?id=7 | uri=/v2/users | args=id=7 | host=127.0.0.1
~~~

Đây là ngoại lệ quan trọng: không suy ra rằng mọi cấu hình proxy_pass có URI đều luôn thay prefix location theo cùng cách. Khi rewrite URI và dùng break, hãy kiểm tra URI cuối cùng sau rewrite.

Nếu dùng cờ **last**, Nginx thực hiện tìm location lại với URI mới. Hành vi lúc đó phụ thuộc location mới được chọn và proxy_pass ở location đó. Hãy tạo thử nghiệm riêng nếu hệ thống dùng rewrite last.

## 12. Regex location và named location

Trong regex location hoặc named location, Nginx không thể luôn xác định phần URI prefix cần thay theo cùng cách với prefix location. Vì vậy, khi dùng các location này, **proxy_pass nên được khai báo không có URI**.

Ví dụ regex location:

~~~nginx
location ~ ^/files/(.*)$ {
    proxy_pass http://echo_backend;
}
~~~

Không dùng dạng có URI thay thế như sau trong regex location:

~~~nginx
location ~ ^/files/(.*)$ {
    proxy_pass http://echo_backend/archive/;
}
~~~

Dạng thứ hai không phù hợp với quy tắc proxy_pass có URI trong regex location vì không có prefix cố định để xác định phần cần thay thế. Nếu cần ánh xạ URI, hãy dùng rewrite có kiểm soát rồi proxy_pass không có URI, hoặc chuyển sang prefix location phù hợp.

Named location cũng cần lưu ý:

~~~nginx
location @fallback {
    proxy_pass http://echo_backend;
}
~~~

Không đưa URI vào proxy_pass trong named location. Hãy xác định URI đã được thiết lập trước khi chuyển tới named location.

## 13. Thử nghiệm lỗi thường gặp: lặp prefix hoặc mất route

Giả sử backend định nghĩa route **/api/users**, nhưng cấu hình Nginx là:

~~~nginx
location /api/ {
    proxy_pass http://echo_backend/api/;
}
~~~

Request **/api/users** được thay prefix **/api/** bằng **/api/**, vì vậy backend nhận **/api/users**. Trong trường hợp này mapping giữ cùng path.

Nếu cấu hình vô tình là:

~~~nginx
location /api/ {
    proxy_pass http://echo_backend/api/api/;
}
~~~

backend sẽ nhận **/api/api/users**. Nếu backend chỉ có route **/api/users**, ứng dụng có thể trả 404.

Ngược lại, nếu backend cần **/api/users** nhưng cấu hình là:

~~~nginx
location /api/ {
    proxy_pass http://echo_backend/;
}
~~~

backend chỉ nhận **/users** và có thể trả 404 do prefix bắt buộc đã bị bỏ.

Cách điều tra:

1. Gửi request với path đại diện.
2. Xem **$request_uri** hoặc access log ở backend.
3. So sánh URI client gửi với URI upstream nhận.
4. Đối chiếu route mà backend thực sự khai báo.
5. Chọn một trong ba cách: giữ prefix, bỏ prefix hoặc thay bằng prefix khác.
6. Sửa đúng một biến đổi và gửi lại request.
7. Kiểm tra query string, dấu gạch chéo cuối và route lân cận.

Không sửa lỗi 404 bằng cách thêm rewrite hoặc proxy_redirect khi nguyên nhân thực sự là URI upstream sai. **proxy_redirect** sửa Location trong response; nó không sửa request URI được gửi tới backend.

## 14. Quy trình kiểm chứng trước khi đưa cấu hình vào sử dụng

Với mỗi location proxy, ghi một bảng mapping:

| Thành phần | Cần ghi |
|---|---|
| Client path | URI mà client gọi |
| Location | Block Nginx được chọn |
| Rewrite | Có thay URI trước proxy không |
| proxy_pass | Có URI đích không, URI đó là gì |
| Upstream path | URI backend thực sự nhận |
| Query string | Được giữ, thay hay bỏ |
| Expected backend route | Route backend cần xử lý |
| Observed result | URI và status thực tế |

Các bước kiểm tra:

1. Chạy **nginx -t** trong đúng container hoặc host.
2. Dùng **nginx -T** để xác nhận location và proxy_pass đang có hiệu lực.
3. Gửi request có path đơn giản tới từng location.
4. Gửi request có query string.
5. Gửi request có và không có slash cuối.
6. Kiểm tra một path lồng nhau và một path không khớp.
7. Nếu có rewrite, kiểm tra URI sau rewrite.
8. Nếu có regex/named location, xác nhận proxy_pass không khai báo URI.
9. Đối chiếu URI backend nhận với route ứng dụng.
10. Kiểm tra status, access log và error log.
11. Lặp lại sau reload để xác nhận cấu hình đã được nạp.
12. Ghi lại mapping trong tài liệu triển khai để người khác có thể kiểm chứng.

Khi chạy trong Kubernetes hoặc container orchestration, thực hiện kiểm tra trong đúng image và Pod/container. Cấu hình trên host có thể khác file mount thực tế của workload.

## 15. Bài tập mở rộng

### Bài tập A: chuyển public prefix /v1/ tới backend root

Backend chỉ có route **/users** và **/orders**. Hãy tạo location:

~~~nginx
location /v1/ {
    # Hoàn thiện proxy_pass để bỏ prefix /v1/
}
~~~

Yêu cầu:

- **/v1/users** tới backend dưới dạng **/users**.
- **/v1/orders?page=2** tới backend dưới dạng **/orders?page=2**.
- **/v1** được xử lý theo chính sách slash rõ ràng.
- Có request kiểm chứng cho cả hai route.

### Bài tập B: giữ nguyên public prefix

Backend cũng khai báo route **/api/users**. Hãy tạo location sao cho request **/api/users?id=9** được gửi tới backend với cùng URI.

Giải thích vì sao proxy_pass không có URI phù hợp trong trường hợp này.

### Bài tập C: ánh xạ sang internal prefix

Client gọi **/public/catalog/items**, backend chỉ có route **/internal/catalog/items**.

Hãy chọn location và proxy_pass để thay prefix **/public/** bằng **/internal/**. Kiểm tra thêm query string và đường dẫn lồng nhau.

### Bài tập D: điều tra route 404

Một thay đổi triển khai làm backend nhận **/service/service/orders** thay vì **/service/orders**.

Hãy:

- Tìm location và proxy_pass đang tạo prefix lặp.
- Xác định request client ban đầu.
- Dự đoán URI upstream trước khi sửa.
- Sửa một cấu hình.
- Gửi lại request và ghi URI backend nhận.
- Giải thích vì sao thêm proxy_redirect không thể sửa lỗi này.

## 16. Tiêu chí hoàn thành

- Dựng được backend echo và Nginx proxy trong môi trường thử nghiệm.
- Kiểm tra được cấu hình bằng nginx -t.
- Chứng minh được proxy_pass không có URI giữ prefix location trong trường hợp thông thường.
- Chứng minh được proxy_pass có URI thay prefix location bằng URI đích.
- Giải thích được sự khác nhau giữa **location /api/** với **proxy_pass http://backend** và **proxy_pass http://backend/**.
- Xác nhận được query string được giữ trong các ví dụ.
- Kiểm tra được request thiếu dấu gạch chéo cuối.
- Giải thích được hành vi khi rewrite URI và dùng break.
- Biết vì sao regex/named location nên dùng proxy_pass không có URI.
- Chẩn đoán được lỗi lặp prefix hoặc mất prefix bằng URI backend thực nhận.
- Lập được bảng mapping client path tới upstream path cho route triển khai.

## 17. Câu hỏi tự kiểm tra

1. proxy_pass không có phần URI khác proxy_pass có URI như thế nào?
2. Với **location /api/** và **proxy_pass http://backend/**, request **/api/users?id=7** tới backend thành URI nào?
3. Với cùng location nhưng **proxy_pass http://backend**, backend nhận URI nào?
4. Vì sao dấu gạch chéo cuối trong proxy_pass có thể làm thay đổi route?
5. Query string được xử lý ra sao trong ba ví dụ của bài?
6. Vì sao request **/api** có thể nhận redirect 301 khi location là **/api/**?
7. Khi rewrite URI và dùng break, phần URI trong proxy_pass được xử lý như thế nào?
8. Vì sao regex location không phù hợp với proxy_pass có URI thay thế?
9. Làm thế nào xác định backend thực sự nhận URI nào?
10. Vì sao proxy_redirect không sửa được request path bị lặp prefix?
11. Cần kiểm tra những trường hợp nào trước khi triển khai thay đổi proxy_pass?
12. Vì sao cần kiểm tra cả URI, query string và status response?

Khi cấu hình proxy_pass, hãy xác định rõ backend cần nhận URI nào rồi kiểm chứng bằng request thật. Phần URI có hoặc không có trong proxy_pass quyết định cách Nginx chuyển path qua location; dấu gạch chéo, rewrite và loại location đều có thể làm thay đổi kết quả. Một bảng mapping client path tới upstream path cùng response echo từ backend giúp phát hiện sớm lỗi mất prefix, lặp prefix và sai query string.

## 18. Dọn môi trường thử nghiệm

Sau khi hoàn thành và lưu lại bảng kết quả, dừng các container của lab:

~~~bash
docker compose down
~~~

Lệnh này dừng và xóa các container cùng network do Compose tạo cho project. Các file compose.yaml, backend.conf và proxy.conf trong thư mục làm việc vẫn được giữ lại để có thể chạy lại bài thực hành.
