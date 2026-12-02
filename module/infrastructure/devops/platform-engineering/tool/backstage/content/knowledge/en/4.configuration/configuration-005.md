# Thiết lập app.baseUrl, backend.baseUrl, CORS và origin

## Mục tiêu học tập

Sau bài học thuộc chương **Cấu hình** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Phân biệt URL công khai của frontend, URL backend mà trình duyệt gọi và địa chỉ mà backend thực sự lắng nghe.
2. Giải thích origin theo quy tắc same-origin của trình duyệt và cách CORS cho phép frontend gọi backend khác origin.
3. Cấu hình đúng **app.baseUrl**, **backend.baseUrl**, **backend.listen** và **backend.cors.origin** cho môi trường phát triển, reverse proxy và production.
4. Nhận diện lỗi do sai hostname, scheme, port, đường dẫn proxy, preflight request hoặc cookie credentials.
5. Kiểm chứng cấu hình bằng Backstage CLI, browser DevTools và HTTP request, đồng thời giới hạn CORS theo nguyên tắc tối thiểu.

## 1. Bối cảnh: vì sao Backstage cần nhiều URL?

Một ứng dụng Backstage thường gồm frontend để lập trình viên truy cập và backend cung cấp API cho Catalog, Scaffolder, TechDocs, auth và các plugin. Trong môi trường phát triển, frontend thường chạy ở cổng 3000 còn backend chạy ở cổng 7007. Khi triển khai thật, người dùng có thể chỉ nhìn thấy một hostname qua HTTPS và reverse proxy.

Điều đó tạo ra ba địa chỉ cần phân biệt:

- **URL frontend công khai:** địa chỉ người dùng nhập vào trình duyệt.
- **URL backend công khai:** địa chỉ mà JavaScript trong trình duyệt dùng để gọi API Backstage.
- **Địa chỉ backend lắng nghe:** interface và port mà tiến trình Node.js bind bên trong máy hoặc container.

Backstage biểu diễn các địa chỉ này qua những cấu hình khác nhau. Nếu đặt nhầm localhost, dùng HTTP trong khi người dùng truy cập HTTPS, hoặc khai báo CORS theo hostname không đúng, portal có thể tải được giao diện nhưng không gọi được API, đăng nhập lỗi hoặc chỉ hỏng khi đưa qua reverse proxy.

Bài học này tập trung vào bốn khóa cấu hình thường gặp:

| Khóa | Trả lời câu hỏi | Được sử dụng bởi |
| --- | --- | --- |
| **app.baseUrl** | Người dùng truy cập frontend tại URL nào? | Frontend, auth flow và những thành phần cần URL gốc của app |
| **backend.baseUrl** | Trình duyệt truy cập backend qua URL nào? | Frontend và các client cần khám phá API backend |
| **backend.listen** | Backend bind vào interface/port nào trong môi trường chạy? | Tiến trình backend |
| **backend.cors.origin** | Origin frontend nào được phép gọi backend từ trình duyệt? | CORS middleware của backend |

Các giá trị phải được xác định theo **đường đi thực tế của request**, không theo tên service trong Docker Compose hoặc Kubernetes. Ví dụ, http://backstage-backend:7007 có thể là địa chỉ nội bộ mà reverse proxy dùng để kết nối, nhưng không nhất thiết là URL mà trình duyệt của người dùng có thể truy cập.

## 2. Hiểu URL, origin và same-origin policy

### 2.1. Cấu trúc URL

Một URL web có thể có dạng:

~~~text
https://portal.example.com:443/catalog/default/component/payment-api?view=overview
|      |                  |   |                                      |
scheme host               port path                                   query
~~~

Trình duyệt xác định **origin** từ ba thành phần:

\[
\text{origin} = (\text{scheme}, \text{host}, \text{port})
\]

Vì vậy:

| URL | Origin |
| --- | --- |
| https://portal.example.com/catalog | https://portal.example.com |
| https://portal.example.com/docs | https://portal.example.com |
| https://portal.example.com:8443 | https://portal.example.com:8443 |
| http://portal.example.com | http://portal.example.com |
| https://api.example.com | https://api.example.com |

Origin không chứa path, query string hay fragment. Scheme, hostname hoặc port khác nhau sẽ tạo ra origin khác nhau. Port mặc định của HTTP/HTTPS thường được chuẩn hóa theo quy tắc URL, nhưng khi cấu hình nên ghi rõ origin mà trình duyệt thực sự gửi.

**Hai URL cùng domain chưa chắc cùng origin.** http://portal.example.com và https://portal.example.com khác scheme; https://portal.example.com và https://portal.example.com:8443 khác port.

### 2.2. Same-origin policy

Trình duyệt áp dụng same-origin policy để giới hạn cách một trang web truy cập tài nguyên ở origin khác. Ví dụ:

- Frontend http://localhost:3000 gọi API http://localhost:7007: khác port nên khác origin.
- Frontend https://backstage.example.com gọi API qua cùng hostname và scheme: cùng origin nếu port hiệu lực cũng giống nhau.
- Frontend https://portal.example.com gọi API https://api.example.com: khác hostname nên khác origin.

Khi frontend gọi backend khác origin, trình duyệt yêu cầu backend trả các header CORS phù hợp. CORS là cơ chế để server tuyên bố những origin nào được phép đọc phản hồi trong trình duyệt.

### 2.3. CORS không phải xác thực hay phân quyền

CORS thường bị hiểu nhầm là lớp bảo vệ API. Thực tế:

- CORS được trình duyệt thực thi khi một trang web gọi tài nguyên khác origin.
- curl, script backend-to-backend hoặc client không phải trình duyệt không bị same-origin policy của trình duyệt áp dụng.
- CORS không chứng minh người gọi là ai và không quyết định người dùng có được deploy hay đọc dữ liệu nhạy cảm hay không.
- Backend vẫn phải xác thực credential và kiểm tra quyền trên từng API.

Ví dụ, nếu chỉ cho phép https://portal.example.com qua CORS thì một script ngoài trình duyệt vẫn có thể gửi request đến backend. Backend phải tự từ chối request không có credential hoặc không có quyền phù hợp.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as Backstage Frontend
    participant API as Backstage Backend
    B->>F: Mở https://portal.example.com
    F->>API: GET API với Origin
    API-->>F: Response + Access-Control-Allow-Origin
    F-->>B: Hiển thị dữ liệu nếu response hợp lệ
    Note over B,API: CORS chỉ kiểm soát quyền đọc response trong trình duyệt
    Note over API: Authentication và authorization vẫn phải được kiểm tra ở backend
~~~

## 3. Vai trò của từng cấu hình

### 3.1. app.baseUrl: địa chỉ gốc frontend

**app.baseUrl** là URL gốc mà ứng dụng frontend Backstage được phục vụ tới người dùng. Giá trị phải phản ánh địa chỉ mà người dùng nhìn thấy trên thanh địa chỉ trình duyệt.

~~~yaml
app:
  baseUrl: https://backstage.example.com
~~~

Trong phát triển cục bộ, frontend thường chạy ở http://localhost:3000:

~~~yaml
app:
  baseUrl: http://localhost:3000
~~~

Giá trị này có ý nghĩa trong các luồng cần xác định origin của frontend, bao gồm một số bước đăng nhập qua popup. Nếu người dùng truy cập bằng hostname khác với app.baseUrl, auth flow có thể báo origin không được phép hoặc popup không gửi được kết quả về cửa sổ ban đầu.

**Quy tắc thực tế:** chọn một hostname canonical cho portal và cấu hình app.baseUrl theo URL đó. Nếu có domain alias, ưu tiên redirect alias về hostname canonical. Chỉ duy trì nhiều origin khi có yêu cầu sản phẩm rõ ràng và đã kiểm tra toàn bộ luồng đăng nhập, cookie, callback và CORS.

### 3.2. backend.baseUrl: địa chỉ backend mà client truy cập

**backend.baseUrl** là URL gốc công khai để frontend và các client liên quan gọi Backstage backend. Trong môi trường dev tiêu chuẩn, frontend chạy ở port 3000 còn backend chạy ở port 7007:

~~~yaml
backend:
  baseUrl: http://localhost:7007
~~~

Trong production, giá trị này phải là URL mà **trình duyệt có thể truy cập**. Không đặt địa chỉ DNS nội bộ của Kubernetes hoặc hostname chỉ có thể phân giải trong container nếu frontend chạy trên máy người dùng.

Ví dụ hai cách triển khai:

- Frontend và backend được công bố qua cùng hostname, reverse proxy định tuyến các đường dẫn API đến backend.
- Frontend và backend có hostname riêng, chẳng hạn https://portal.example.com và https://api.example.com.

Đừng nhầm backend.baseUrl với URL nội bộ dùng giữa các pod. Một reverse proxy có thể kết nối đến http://backstage-backend:7007, trong khi client của người dùng phải gọi https://api.example.com.

### 3.3. backend.listen: địa chỉ bind của tiến trình

**backend.listen** điều khiển địa chỉ và port mà backend thực sự lắng nghe. Ví dụ:

~~~yaml
backend:
  listen:
    host: 0.0.0.0
    port: 7007
~~~

- host 0.0.0.0 cho phép tiến trình nhận kết nối qua các network interface của container/host.
- port 7007 là port nội bộ mà server bind.

Trong phát triển local, có thể dùng loopback tùy cách khởi chạy. Trong container, nếu muốn reverse proxy hoặc pod khác truy cập backend, thường cần bind vào interface phù hợp như 0.0.0.0.

**backend.listen không phải địa chỉ frontend dùng để gọi API.** Nó có thể là 0.0.0.0:7007 trong khi backend.baseUrl là https://backstage.example.com.

### 3.4. backend.cors.origin: origin được phép từ trình duyệt

**backend.cors.origin** là giá trị hoặc danh sách origin mà backend chấp nhận khi xử lý request cross-origin. Với một frontend duy nhất:

~~~yaml
backend:
  cors:
    origin: https://portal.example.com
~~~

Với môi trường phát triển, frontend origin có thể là http://localhost:3000:

~~~yaml
backend:
  cors:
    origin: http://localhost:3000
~~~

Nếu có nhiều frontend origin thật sự cần được hỗ trợ, cấu hình allowlist theo schema của phiên bản Backstage đang dùng. Ví dụ dạng danh sách:

~~~yaml
backend:
  cors:
    origin:
      - https://portal.example.com
      - https://portal-staging.example.com
~~~

Origin không bao gồm path. Ví dụ https://portal.example.com/backstage vẫn có origin là https://portal.example.com; không đưa /backstage vào giá trị CORS origin.

Cấu hình CORS phải dựa trên Origin header mà browser gửi. Nếu frontend và backend được reverse proxy đưa về cùng origin, request là same-origin và không cần CORS để trình duyệt đọc response. Tuy vậy, app.baseUrl và backend.baseUrl vẫn cần chính xác cho routing và auth.

## 4. Mối quan hệ giữa bốn khóa

Hãy xét frontend dev tại port 3000 và backend tại port 7007:

~~~mermaid
flowchart LR
    U["Browser<br/>http://localhost:3000"] --> F["Frontend<br/>app.baseUrl"]
    F -->|"API request"| B["Backend public URL<br/>backend.baseUrl"]
    B -->|"Reverse proxy / network"| L["Backend process<br/>backend.listen"]
    F -. "Origin header" .-> C["CORS allowlist<br/>backend.cors.origin"]
    C -. "Cho phép origin phù hợp" .-> L
~~~

| Cấu hình | Giá trị dev | Ý nghĩa |
| --- | --- | --- |
| app.baseUrl | http://localhost:3000 | Người dùng mở frontend tại đây |
| backend.baseUrl | http://localhost:7007 | Browser gọi backend qua đây |
| backend.listen.host | 0.0.0.0 hoặc 127.0.0.1 | Backend bind interface |
| backend.listen.port | 7007 | Backend bind port |
| backend.cors.origin | http://localhost:3000 | Backend cho phép frontend origin gọi cross-origin |

Có thể ghi nhớ theo chuỗi:

1. Người dùng mở app.baseUrl.
2. Frontend gọi API tại backend.baseUrl.
3. Network/reverse proxy chuyển request đến tiến trình bind ở backend.listen.
4. Nếu request khác origin, backend kiểm tra CORS theo backend.cors.origin.
5. Sau CORS, backend tiếp tục xác thực và phân quyền request như bình thường.

## 5. Cấu hình mẫu cho môi trường phát triển

Một cấu hình local điển hình:

~~~yaml
app:
  title: Engineering Portal
  baseUrl: http://localhost:3000

organization:
  name: Example Engineering

backend:
  baseUrl: http://localhost:7007
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: http://localhost:3000
    methods:
      - GET
      - HEAD
      - PATCH
      - POST
      - PUT
      - DELETE
~~~

Trong cấu hình này:

- Frontend phát triển ở localhost:3000.
- Backend chạy ở localhost:7007.
- Browser gửi request từ origin http://localhost:3000.
- Backend cho phép origin đó thực hiện các phương thức được liệt kê.

Không sao chép port của frontend vào backend.baseUrl nếu backend vẫn chạy ở 7007. Cũng không đưa http://localhost:7007 vào backend.cors.origin khi frontend thực tế chạy ở 3000.

### 5.1. Khi nào cần credentials?

Một số luồng xác thực dựa vào cookie. Khi frontend và backend khác origin, browser có thể cần gửi cookie cùng request; khi đó CORS cần cho phép credential và client phải gửi request với chế độ credentials phù hợp.

Ví dụ cấu hình:

~~~yaml
backend:
  cors:
    origin: http://localhost:3000
    credentials: true
~~~

Chỉ bật credentials: true khi auth/session flow thực sự cần. Khi cho phép credentials, không sử dụng wildcard * cho allowed origin. Backend phải phản hồi origin cụ thể và header cho phép credentials; browser cũng cần cookie đáp ứng thuộc tính SameSite, Secure, domain và path phù hợp.

CORS credentials không thay thế token hoặc permission check. Cookie có thể được gửi nhưng backend vẫn phải xác thực session và quyền của người dùng.

### 5.2. Methods và headers

CORS preflight có thể xuất hiện khi request dùng method hoặc header không thuộc nhóm đơn giản của browser. Khi đó browser gửi request OPTIONS trước request thực tế để hỏi backend có chấp nhận method/header hay không.

Nếu cần tùy chỉnh, có thể cấu hình:

~~~yaml
backend:
  cors:
    origin: http://localhost:3000
    methods:
      - GET
      - HEAD
      - PATCH
      - POST
      - PUT
      - DELETE
    allowedHeaders:
      - Authorization
      - Content-Type
      - Accept
      - X-Requested-With
    credentials: true
~~~

Chỉ khai báo allowedHeaders khi có nhu cầu rõ ràng; danh sách phải bao gồm các header thực tế mà client gửi. Nếu cấu hình quá hẹp, preflight có thể thất bại dù origin đã đúng. Đối chiếu request trong DevTools trước khi bổ sung header.

## 6. Triển khai production sau reverse proxy

### 6.1. Mô hình một hostname

Đây là mô hình thường dễ vận hành: người dùng chỉ truy cập https://backstage.example.com. Reverse proxy phục vụ frontend và chuyển các request API đến backend nội bộ.

~~~mermaid
flowchart TB
    B["Browser<br/>https://backstage.example.com"] --> RP["Ingress / Reverse Proxy<br/>TLS termination"]
    RP -->|"UI / static assets"| FE["Frontend assets"]
    RP -->|"/api/*"| BE["Backstage backend<br/>internal:7007"]
    BE --> DB["Database / integrations"]
~~~

Ví dụ cấu hình minh họa:

~~~yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://backstage.example.com
~~~

Trong mô hình này, reverse proxy cần chuyển đúng các đường dẫn API mà Backstage sử dụng tới backend. Nếu frontend assets cũng được backend phục vụ thì cấu hình proxy có thể đơn giản hơn, tùy mô hình triển khai. Vì browser thấy frontend và API cùng origin nên không cần mở CORS cho một hostname khác.

Địa chỉ upstream nội bộ, ví dụ http://backstage-backend:7007, được cấu hình trong reverse proxy hoặc service discovery. Không đặt hostname đó vào backend.baseUrl nếu browser không thể phân giải/truy cập nó.

### 6.2. Mô hình tách hostname frontend và backend

Một tổ chức có thể tách frontend và backend:

- Frontend: https://portal.example.com
- Backend: https://api.backstage.example.com

Cấu hình minh họa:

~~~yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://api.backstage.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://portal.example.com
    methods:
      - GET
      - HEAD
      - PATCH
      - POST
      - PUT
      - DELETE
~~~

Trong trường hợp này:

- Browser tải app từ portal.example.com.
- Client gọi API từ api.backstage.example.com.
- Hai hostname khác nhau nên browser gửi CORS request.
- Backend chỉ cho phép origin frontend đã định.

Cả hai hostname cần DNS, TLS certificate, ingress và routing đúng. Nếu có auth provider, callback/redirect URL của provider cũng phải khớp địa chỉ public đã cấu hình.

### 6.3. Reverse proxy phải giữ đúng scheme, host và đường dẫn

TLS thường kết thúc tại ingress hoặc load balancer. Backend có thể nhận request HTTP từ proxy dù người dùng truy cập HTTPS. Vì vậy cần cấu hình proxy để chuyển tiếp thông tin host/protocol theo mô hình triển khai, thường qua các header như Host, X-Forwarded-Host và X-Forwarded-Proto.

Nếu ứng dụng hoặc middleware cần tin các header forwarded, chỉ bật cơ chế trust proxy với proxy đáng tin cậy theo hướng dẫn triển khai. Không tin header forwarded do client Internet tự gửi trực tiếp.

Các lỗi proxy thường gặp:

- Proxy chuyển /api sai upstream, làm endpoint Catalog/Auth trả 404.
- Proxy loại bỏ prefix nhưng backend.baseUrl và route không còn khớp.
- Proxy báo scheme HTTP cho backend dù browser truy cập HTTPS, gây redirect hoặc callback sai.
- Proxy ghi đè Host không đúng, khiến auth callback hoặc URL sinh ra trỏ đến hostname nội bộ.
- WebSocket hoặc timeout của request dài bị cấu hình sai nếu plugin sử dụng các kết nối đó.

Hãy xem đường đi của một request từ browser đến backend trước khi sửa CORS. CORS không thể sửa lỗi reverse proxy định tuyến sai.

## 7. Cấu hình nhiều môi trường

Thông thường nên giữ cấu hình nền trong app-config.yaml, sau đó dùng file môi trường để ghi đè những giá trị khác nhau giữa local, staging và production.

Ví dụ:

~~~yaml
# app-config.yaml
app:
  title: Engineering Portal

backend:
  listen:
    host: 0.0.0.0
    port: 7007
~~~

~~~yaml
# app-config.development.yaml
app:
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  cors:
    origin: http://localhost:3000
~~~

~~~yaml
# app-config.production.yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com
  cors:
    origin: https://backstage.example.com
~~~

Backstage có thể ghép nhiều file cấu hình; file được nạp sau có độ ưu tiên cao hơn. Với cơ chế môi trường BACKSTAGE_ENV, cần kiểm tra thứ tự file thực tế và lưu ý file local có thể ghi đè cấu hình môi trường. Cấu hình cũng có thể được cung cấp qua tham số --config.

Có thể dùng biến môi trường để tái sử dụng image giữa các môi trường:

~~~yaml
app:
  baseUrl: ${BACKSTAGE_APP_URL}

backend:
  baseUrl: ${BACKSTAGE_BACKEND_URL}
  cors:
    origin: ${BACKSTAGE_CORS_ORIGIN}
~~~

Backstage hỗ trợ thay thế biến môi trường theo cú pháp ${VARIABLE} trong file cấu hình. Các biến phải tồn tại khi tải cấu hình; nếu thiếu, giá trị có thể không được phân giải như mong muốn và ứng dụng có thể không khởi động.

Ngoài ra, các giá trị riêng lẻ có thể ghi đè bằng biến môi trường có tiền tố APP_CONFIG_, ví dụ APP_CONFIG_app_baseUrl. Dùng cơ chế này có kiểm soát; file cấu hình theo môi trường thường dễ review và theo dõi hơn khi có nhiều khóa liên quan.

**Không lưu secret trong frontend config.** app-config.yaml được chia sẻ giữa frontend và backend, nhưng chỉ các cấu hình có visibility phù hợp mới được phép xuất hiện ở frontend. Hãy dùng schema/visibility của Backstage, cơ chế secret manager và biến môi trường cho credential nhạy cảm.

## 8. Các lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Giao diện tải được nhưng API báo CORS | backend.cors.origin không khớp origin browser | Đọc Origin request header và Access-Control-Allow-Origin response |
| API request đi đến localhost:7007 trên máy người dùng | backend.baseUrl bị đặt thành localhost trong production | Kiểm tra URL request trong Network tab |
| Backend khởi động nhưng proxy không kết nối được | Bind vào loopback hoặc sai backend.listen/port | Kiểm tra container port, service targetPort và listen host |
| Đăng nhập báo origin không được phép | app.baseUrl khác origin người dùng truy cập | So sánh thanh địa chỉ với cấu hình app |
| Popup login mở được nhưng không hoàn tất | Domain alias, scheme hoặc callback URL không nhất quán | Theo dõi redirect và origin của popup |
| Preflight trả 403/405 hoặc không có header mong đợi | Method/header không nằm trong CORS policy hoặc proxy chặn OPTIONS | Xem OPTIONS request, requested method và requested headers |
| Request có cookie nhưng backend không nhận | credentials, SameSite/Secure hoặc domain cookie chưa đúng | Kiểm tra cookie trong browser và request credentials |
| Endpoint /api/... trả 404 | Proxy rewrite/strip prefix sai hoặc backend URL sai | Kiểm tra request path ở proxy và backend |
| Redirect sinh URL HTTP trong khi public URL là HTTPS | Forwarded protocol/host không được chuyển đúng hoặc không được tin cậy theo cấu hình | Kiểm tra response Location và proxy headers |

### 8.1. Lỗi origin trong auth

Một lỗi thường gặp có dạng:

~~~text
Login failed; caused by NotAllowedError:
Origin 'https://portal.example.com' is not allowed
~~~

Hãy kiểm tra:

1. Người dùng thực sự mở portal bằng URL nào?
2. app.baseUrl trong cấu hình backend có cùng origin đó không?
3. Backend có đang nạp đúng file cấu hình production không?
4. Reverse proxy có redirect alias về hostname canonical không?
5. Auth provider có callback/redirect URL tương ứng với public backend URL không?

Backstage có tài liệu về auth.experimentalExtraAllowedOrigins để hỗ trợ một số trường hợp nhiều origin, nhưng đây là cấu hình experimental. Không dùng nó để che giấu việc app.baseUrl đặt sai hostname. Nếu tổ chức thật sự cần nhiều origin, hãy kiểm tra hành vi theo phiên bản Backstage, auth provider và toàn bộ luồng popup trước khi đưa vào production.

### 8.2. Lỗi CORS preflight

Preflight là request OPTIONS mà browser gửi trước request thực tế trong một số trường hợp. Ví dụ frontend gửi Authorization hoặc Content-Type: application/json trong một request cross-origin.

Browser có thể gửi:

~~~http
OPTIONS /api/catalog/entities HTTP/1.1
Host: api.backstage.example.com
Origin: https://portal.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization,content-type
~~~

Backend cần phản hồi các header cho phép origin, method và headers phù hợp. Nếu proxy chặn OPTIONS, hoặc CORS middleware không được áp dụng ở đúng tầng, request thực tế có thể không được gửi.

Không giải quyết bằng cách mở toàn bộ origin và method. Hãy xác định chính xác origin, method và header mà client cần.

## 9. Quy trình kiểm chứng cấu hình

### Bước 1 — Kiểm tra cấu hình đã nạp

Từ thư mục gốc Backstage app, chạy:

~~~bash
yarn backstage-cli config:check
~~~

Lệnh kiểm tra cấu hình theo schema của các package đã cài. Nếu dự án có nhiều file cấu hình hoặc dùng tham số --config, cần chạy kiểm tra với cùng tập file sẽ dùng khi khởi động.

Có thể sinh tài liệu schema cấu hình hiện có:

~~~bash
yarn backstage-cli config:docs
~~~

Điều này giúp kiểm tra khóa nào thực sự được package đang cài hỗ trợ và khóa nào có thể được frontend sử dụng.

### Bước 2 — Đối chiếu URL trên trình duyệt

Mở DevTools → Network:

- Ghi lại URL trang frontend trên thanh địa chỉ.
- Tìm một request API như /api/catalog/entities.
- Kiểm tra Request URL và Origin.
- Kiểm tra response headers, đặc biệt Access-Control-Allow-Origin, Access-Control-Allow-Credentials và status.
- Nếu có OPTIONS, kiểm tra request/response preflight trước request thật.

Không chỉ kiểm tra file YAML; hãy kiểm tra **giá trị thực sự được dùng sau khi ghép cấu hình**.

### Bước 3 — Kiểm tra preflight bằng curl

Ví dụ với frontend https://portal.example.com và backend https://api.backstage.example.com:

~~~bash
curl -i -X OPTIONS "https://api.backstage.example.com/api/catalog/entities" \
  -H "Origin: https://portal.example.com" \
  -H "Access-Control-Request-Method: GET" \
  -H "Access-Control-Request-Headers: authorization,content-type"
~~~

Đọc các header phản hồi:

- Access-Control-Allow-Origin phải khớp origin được cho phép.
- Access-Control-Allow-Methods phải bao gồm method mà browser yêu cầu.
- Access-Control-Allow-Headers phải bao gồm các header được yêu cầu.
- Nếu dùng credential, response phải cho phép credentials và origin phải là origin cụ thể, không phải wildcard.

curl không áp dụng same-origin policy nên lệnh này chỉ giúp kiểm tra phản hồi HTTP. Kết quả thành công với curl chưa chứng minh browser sẽ chấp nhận request; vẫn phải kiểm tra DevTools và cookie thực tế.

### Bước 4 — Kiểm tra routing và backend

Nếu CORS header đã đúng nhưng API vẫn thất bại:

- Kiểm tra upstream của reverse proxy.
- Kiểm tra backend thực sự bind đúng interface/port.
- Kiểm tra path /api/<plugin-id> có được giữ nguyên hay rewrite đúng.
- Đọc log backend để phân biệt 401, 403, 404, 5xx và timeout.
- Kiểm tra request có đi tới đúng instance/môi trường không.

### Bước 5 — Kiểm tra auth end-to-end

Thử một phiên đăng nhập mới từ hostname canonical:

1. Mở portal bằng URL production.
2. Đăng nhập bằng provider được cấu hình.
3. Kiểm tra redirect/callback.
4. Tải lại trang để kiểm tra session refresh.
5. Gọi API cần xác thực.
6. Kiểm tra người dùng không có quyền vẫn nhận 403/401 phù hợp.

Nếu có domain alias, thử redirect alias và xác nhận URL cuối cùng thống nhất với app.baseUrl.

## 10. Checklist trước khi đưa cấu hình lên production

- [ ] app.baseUrl là URL public mà người dùng thực sự truy cập.
- [ ] backend.baseUrl là URL backend mà browser có thể truy cập.
- [ ] backend.listen bind đúng interface và port trong container/host.
- [ ] backend.cors.origin chỉ cho phép frontend origin cần thiết.
- [ ] CORS origin không chứa path hoặc query string.
- [ ] Nếu có nhiều origin, mỗi origin đã được xác định rõ và kiểm tra với schema phiên bản hiện tại.
- [ ] credentials chỉ bật khi auth/session flow cần cookie cross-origin.
- [ ] Không kết hợp wildcard origin với credential.
- [ ] Reverse proxy định tuyến đúng API path và chuyển tiếp scheme/host phù hợp.
- [ ] Auth callback/redirect URL khớp public URL.
- [ ] HTTPS được dùng cho môi trường production.
- [ ] API vẫn xác thực và phân quyền độc lập với CORS.
- [ ] Cấu hình được kiểm tra bằng CLI và xác minh qua browser Network tab.

## 11. Bài tập thực hành

Một đội platform có cấu hình sau:

~~~yaml
app:
  baseUrl: https://portal.company.example

backend:
  baseUrl: http://backstage-backend:7007
  listen:
    host: 127.0.0.1
    port: 7007
  cors:
    origin: http://localhost:3000
~~~

Người dùng truy cập https://portal.company.example. Frontend hiển thị được trang chủ nhưng Catalog không tải; đăng nhập đôi lúc báo origin không được phép.

Hãy trả lời:

1. Có vấn đề gì với backend.baseUrl nếu hostname backstage-backend chỉ phân giải trong cluster?
2. backend.listen.host có phù hợp nếu backend phải nhận kết nối từ proxy trong container/network khác?
3. backend.cors.origin có khớp origin mà browser gửi không?
4. app.baseUrl có đúng với hostname người dùng đang mở không?
5. Nên thiết kế lại cấu hình và reverse proxy như thế nào nếu muốn chỉ dùng một hostname public?

**Gợi ý đối chiếu:** dùng hostname public hoặc cùng-origin proxy URL cho backend.baseUrl; bind backend vào interface mà proxy có thể truy cập; đặt CORS origin theo origin frontend thực tế nếu frontend/backend cross-origin. app.baseUrl phải trùng URL canonical mà người dùng nhìn thấy. Kiểm tra cả route /api và auth redirect sau khi sửa.

## 12. Ghi nhớ

- **app.baseUrl** mô tả URL gốc frontend mà người dùng truy cập.
- **backend.baseUrl** mô tả URL backend client sử dụng; nó có thể khác địa chỉ nội bộ.
- **backend.listen** là interface và port của tiến trình backend.
- **backend.cors.origin** là allowlist origin cho browser cross-origin request; origin chỉ gồm scheme, host và port.
- CORS không thay thế authentication/authorization và không bảo vệ API khỏi client ngoài browser.
- Khi chạy sau reverse proxy, phải kiểm tra URL public, upstream, forwarded headers và path routing như một luồng thống nhất.

## Tài liệu tham khảo

1. [Backstage — Writing Configuration Files](https://backstage.io/docs/conf/writing/) — cấu trúc app-config.yaml, app.baseUrl, backend.baseUrl, cấu hình nhiều file và biến môi trường.
2. [Backstage — Static Configuration](https://backstage.io/docs/conf/) — thứ tự nạp cấu hình, schema và lệnh kiểm tra.
3. [Backstage — Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/) — lỗi origin không khớp với app.baseUrl và cách điều tra auth.
4. [Backstage — Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/) — ví dụ URL public, backend listen và CORS trong triển khai.
5. [Backstage — Http Router Service](https://backstage.io/docs/backend-system/core-services/http-router/) — backend HTTP routing, auth policies và trust proxy.
6. [MDN — Origin](https://developer.mozilla.org/en-US/docs/Glossary/Origin) — định nghĩa origin theo scheme, host và port.
7. [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS) — preflight, credentials và các response headers CORS.
