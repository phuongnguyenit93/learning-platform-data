# Hostname cố định và issuer nhất quán

Trong một hệ thống đăng nhập tập trung, địa chỉ công khai của Keycloak là một phần của cấu hình tin cậy. Ứng dụng không chỉ cần tới được máy chủ; nó còn phải xác định đúng hệ thống phát hành token, tải đúng metadata và gửi người dùng tới đúng địa chỉ đăng nhập.

Một cụm Keycloak có thể có nhiều node, nhiều IP và nhiều đường mạng nội bộ, nhưng một realm dùng cùng danh tính phát hành phải có **issuer nhất quán**. Nếu issuer thay đổi theo node, request header hoặc đường đi qua proxy, đăng nhập có thể lỗi không ổn định và việc kiểm tra nguồn token có thể bị cấu hình sai.

Bài học thuộc chương **Bảo vệ sản xuất**, trình bày cách chọn hostname chuẩn, phối hợp TLS và reverse proxy, kiểm chứng issuer, đồng thời quản lý thay đổi địa chỉ mà không làm suy yếu xác thực. Các nguyên tắc áp dụng cho ứng dụng web, ứng dụng di động, API, gateway và dịch vụ nền sử dụng Keycloak, không phụ thuộc framework.

## 1. Hostname, URL công khai và issuer khác nhau thế nào?

Giả sử địa chỉ công khai của Keycloak là:

```text
https://sso.example.com
```

Realm phục vụ nền tảng học tập là `learning`. Issuer OIDC thường có dạng:

```text
https://sso.example.com/realms/learning
```

Discovery document của realm được lấy tại:

```text
https://sso.example.com/realms/learning/.well-known/openid-configuration
```

Trong mô hình này:

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| Hostname công khai | `sso.example.com` | Tên DNS mà các bên dùng để truy cập dịch vụ |
| Public base URL | `https://sso.example.com` | Scheme, hostname, port nếu có và đường dẫn gốc được công bố |
| Realm | `learning` | Miền cấu hình và danh tính thuộc Keycloak |
| Issuer | `https://sso.example.com/realms/learning` | Định danh chính xác của bên phát hành token cho realm |
| Backend address | `http://kc-node-1.internal:8080` | Địa chỉ vận chuyển giữa proxy và node, thường không phải issuer công khai |
| Client redirect URI | `https://app.example.com/oidc/callback` | Nơi ứng dụng nhận kết quả đăng nhập, thuộc cấu hình client |

Issuer không chỉ là hostname. Khác scheme, port hoặc path cũng có thể tạo ra một issuer khác. Việc đổi tên realm cũng tác động tới issuer theo đường dẫn realm.

### Issuer là một chuỗi định danh cần khớp chính xác

Các giá trị sau không được tự coi là cùng issuer:

```text
https://sso.example.com/realms/learning
http://sso.example.com/realms/learning
https://sso.example.com:8443/realms/learning
https://sso.example.com/auth/realms/learning
https://sso-alias.example.com/realms/learning
```

Ứng dụng phải dùng quy tắc so khớp issuer theo giao thức/thư viện tương ứng, không tự bỏ qua scheme, port hoặc path để “làm cho đăng nhập chạy được”. Cũng không nên tự chuẩn hóa dấu gạch chéo cuối hoặc thành phần URL khác rồi làm nới điều kiện xác thực.

## 2. Vì sao hostname cố định là yêu cầu bảo mật?

### 2.1. Ổn định ranh giới tin cậy

Resource server thường kiểm tra `iss` của access token. Ứng dụng OIDC dùng metadata và kiểm tra issuer của ID token theo flow. Nếu mỗi node phát hành một issuer khác nhau, bên nhận có thể gặp lỗi xác thực tùy node phục vụ request.

Một cách sửa sai nguy hiểm là tắt kiểm tra issuer hoặc chấp nhận mọi issuer kết thúc bằng tên realm. Điều này làm mất ràng buộc giữa token và đúng hệ thống phát hành.

Hostname cố định giúp hệ thống giữ được một danh tính công khai dù hạ tầng bên dưới thay đổi.

### 2.2. Giảm phụ thuộc vào header do request mang tới

Khi một hệ thống xây URL từ `Host`, `Forwarded` hoặc `X-Forwarded-*` mà không có ràng buộc tin cậy phù hợp, người gửi có thể tác động tới địa chỉ được sinh ra.

Tùy chức năng và cấu hình, hệ quả có thể liên quan tới redirect, liên kết gửi email, metadata hoặc các URL khác. Cố định hostname và chỉ tin header do proxy được kiểm soát cung cấp giúp giảm bề mặt này.

Hostname cố định không thay thế cho kiểm tra redirect URI của client. Hai cấu hình bảo vệ hai quan hệ khác nhau: địa chỉ của identity provider và đích chuyển hướng về ứng dụng.

### 2.3. Hạn chế lộ topology nội bộ

Nếu discovery hoặc redirect chứa `kc-node-2.internal:8080`, trình duyệt người dùng có thể không truy cập được và đồng thời nhận thông tin không cần thiết về mạng nội bộ.

Địa chỉ backend nên phục vụ vận chuyển nội bộ. Metadata công khai phải phản ánh kiến trúc truy cập đã được lựa chọn và kiểm chứng.

## 3. Chọn một địa chỉ chuẩn trước khi triển khai

Một lựa chọn tốt cần ổn định đủ lâu để các ứng dụng và đối tác cấu hình tin cậy. Trước khi chốt địa chỉ, xác định:

- Domain thuộc quyền quản lý của tổ chức và có kế hoạch duy trì.
- HTTPS với chứng thư hợp lệ cho hostname được công bố.
- Port công khai và có hay không có path prefix.
- Realm tương ứng với môi trường, tenant và mô hình phân tách danh tính.
- Ứng dụng, API và đối tác nào cần truy cập discovery, JWKS và các endpoint khác.
- Cách người dùng bên ngoài và workload nội bộ đi tới cùng danh tính issuer.

Ví dụ phân tách môi trường:

| Môi trường | Địa chỉ công khai | Issuer realm ví dụ |
|---|---|---|
| Production | `https://sso.example.com` | `https://sso.example.com/realms/learning` |
| Staging | `https://sso.staging.example.com` | `https://sso.staging.example.com/realms/learning` |
| Development dùng chung | `https://sso.dev.example.com` | `https://sso.dev.example.com/realms/learning` |

Tên realm giống nhau không làm các môi trường trở thành cùng issuer. Bên nhận production không nên chấp nhận issuer staging chỉ vì chúng có cùng cấu trúc claim hoặc dùng cùng phần mềm.

Không dùng hostname của một pod hoặc một máy ảo làm địa chỉ công khai của realm nếu dịch vụ sẽ được thay node hoặc mở rộng cụm.

## 4. Reverse proxy phải bảo toàn địa chỉ công khai

Một kiến trúc thường gặp:

```mermaid
flowchart LR
    USER[Trình duyệt hoặc ứng dụng] -->|HTTPS sso.example.com| EDGE[Reverse proxy / Load balancer]
    EDGE -->|Kết nối backend được kiểm soát| KC1[Keycloak node 1]
    EDGE -->|Kết nối backend được kiểm soát| KC2[Keycloak node 2]
    KC1 --> DB[(Database)]
    KC2 --> DB
    API[Resource server] -->|Discovery / JWKS theo địa chỉ chuẩn| EDGE
```

TLS có thể kết thúc ở proxy hoặc tiếp tục được mã hóa đến Keycloak. Lựa chọn đó phải đi cùng cấu hình scheme công khai và ranh giới mạng đúng.

### Ví dụ cấu hình minh họa

Với các phiên bản Keycloak có mô hình hostname và proxy options tương ứng, một ví dụ không dùng path prefix là:

```text
KC_HOSTNAME=https://sso.example.com
KC_HOSTNAME_STRICT=true
KC_PROXY_HEADERS=xforwarded
KC_HTTP_ENABLED=true
```

Ý nghĩa của ví dụ:

- Khai báo đầy đủ URL công khai để tránh suy scheme/port công khai từ request một cách không cần thiết.
- Dùng hostname cố định thay vì cho phép định danh công khai thay theo request.
- Chọn đúng họ header mà reverse proxy thực sự tạo ra.
- Cho phép HTTP ở backend trong mô hình TLS kết thúc tại proxy.

Đây là phần cấu hình minh họa cho kiến trúc cụ thể, không phải cấu hình production đầy đủ. Cần kiểm tra tùy chọn và hành vi trên phiên bản đang chạy, đồng thời cấu hình database, credential, tài nguyên và những thành phần liên quan.

Nếu backend dùng HTTP, mạng phải ngăn người dùng truy cập trực tiếp listener này; chỉ các proxy hoặc thành phần được phép mới được đi tới. Khi mạng backend không đủ đáng tin hoặc yêu cầu bảo mật đòi hỏi, dùng TLS tới Keycloak thay vì suy rằng HTTP nội bộ luôn an toàn.

### Ví dụ proxy ghi đè header

Đoạn Nginx minh họa dưới đây giả định Nginx là điểm nhận HTTPS trực tiếp từ client và chỉ phục vụ hostname đã chọn:

```nginx
upstream keycloak_backend {
    server kc-node-1.internal:8080;
    server kc-node-2.internal:8080;
}

server {
    listen 443 ssl;
    server_name sso.example.com;

    ssl_certificate     /etc/tls/sso.fullchain.pem;
    ssl_certificate_key /etc/tls/sso.private-key.pem;

    location / {
        proxy_pass http://keycloak_backend;

        proxy_set_header Host sso.example.com;
        proxy_set_header X-Forwarded-Host sso.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

Điểm cần chú ý là proxy tạo ra các header theo dữ liệu mà nó kiểm soát. Không chuyển nguyên `X-Forwarded-Host` hoặc `X-Forwarded-Proto` do client ngoài gửi vào rồi coi đó là thông tin đáng tin cậy.

Nếu Nginx đứng sau một load balancer khác, `$remote_addr` là địa chỉ peer nhìn thấy tại tầng này, không nhất thiết là IP người dùng. Khi đó cần thiết kế chuỗi proxy tin cậy, xử lý địa chỉ nguồn và chính sách ghi đè header tương ứng. Không dùng cấu hình ví dụ như một mô hình đúng cho mọi chuỗi nhiều proxy.

Proxy cũng cần từ chối hoặc xử lý an toàn hostname không được phục vụ, thay vì để một virtual host mặc định vô tình đưa mọi `Host` vào backend. Kiểm soát này bổ sung cho cấu hình hostname của Keycloak.

## 5. Không được tin forwarded header từ mọi nơi

`Forwarded` và `X-Forwarded-*` chỉ có ý nghĩa tin cậy khi request đến từ thành phần được phép khai báo chúng.

Các điều kiện cần đồng thời được đáp ứng:

1. Keycloak chỉ nhận lưu lượng backend từ các nguồn đã chọn, bằng chính sách mạng hoặc cơ chế phù hợp.
2. Proxy loại bỏ hoặc ghi đè các header có thể bị client ngoài cung cấp.
3. Keycloak được cấu hình đúng loại header đang dùng.
4. Nếu phiên bản có cơ chế giới hạn proxy tin cậy theo địa chỉ, cấu hình đó phù hợp với topology thực tế.
5. Các đường truy cập phụ không bỏ qua ranh giới proxy đã thiết kế.

Không coi việc backend nằm trong một subnet “nội bộ” là đủ. Một workload bị chiếm quyền trong subnet đó có thể gửi request trực tiếp với header tự chọn nếu chính sách mạng cho phép.

Hostname cố định bảo vệ cách xác định một số URL công khai, nhưng forwarded header còn có thể liên quan tới địa chỉ client, kiểm tra origin hoặc quyết định khác. Vì vậy vẫn phải bảo vệ ranh giới header ngay cả khi issuer đã ổn định.

## 6. Path prefix phải nhất quán từ ngoài vào trong

Một số tổ chức công bố Keycloak dưới:

```text
https://identity.example.com/auth
```

Khi đó issuer realm có thể là:

```text
https://identity.example.com/auth/realms/learning
```

Có hai mô hình triển khai cần phân biệt:

- Backend phục vụ cùng prefix và proxy giữ nguyên đường dẫn.
- Proxy nhận prefix bên ngoài rồi viết lại đường dẫn trước khi chuyển backend, với cấu hình URL công khai tương ứng.

Mỗi mô hình cần cấu hình Keycloak/proxy phù hợp. Không trộn lẫn cách viết lại path ở proxy với một cấu hình backend cũng tự thêm prefix, vì có thể tạo URL lặp `/auth/auth/...`. Ngược lại, thiếu prefix có thể khiến discovery hoặc redirect chỉ tới đường dẫn không tồn tại.

Các tùy chọn hostname và HTTP relative path có vai trò khác nhau: địa chỉ được công bố và đường dẫn server thực sự phục vụ. Phải kiểm chứng cả hai thay vì suy rằng thêm prefix vào một nơi sẽ tự sửa mọi tầng.

Trước khi mở dịch vụ, kiểm tra ít nhất:

- URL discovery công khai.
- `issuer`, authorization endpoint, token endpoint và JWKS URI được trả về.
- Trang đăng nhập, tài nguyên giao diện và callback của client.
- Logout và các liên kết gửi qua email nếu được sử dụng.
- Đường đi từ mạng nội bộ lẫn trình duyệt bên ngoài.

## 7. Frontchannel, backchannel và địa chỉ quản trị

### 7.1. Frontchannel

Frontchannel là các tương tác đi qua trình duyệt, chẳng hạn chuyển người dùng tới trang đăng nhập. Các URL này cần truy cập được từ thiết bị người dùng và phù hợp với HTTPS công khai.

Một URL nội bộ chỉ truy cập được từ máy chủ ứng dụng không phù hợp để chuyển trình duyệt người dùng Internet tới đăng nhập.

### 7.2. Backchannel

Backchannel là tương tác giữa các máy chủ, như đổi code lấy token, introspection hoặc tải JWKS. Một số triển khai có đường mạng nội bộ riêng cho các thao tác này.

**Đường mạng khác không đồng nghĩa với issuer khác.** Có thể dùng DNS phân vùng hoặc định tuyến nội bộ để cùng hostname chuẩn đi tới địa chỉ phù hợp. Khi dùng cách này, vẫn phải bảo đảm chứng thư, SNI, kiểm tra TLS và endpoint công bố đúng.

Nếu chọn khả năng backchannel động mà phiên bản Keycloak hỗ trợ, cần cấu hình và kiểm thử rõ tác động tới metadata và URL. Không bật nó chỉ để che một cấu hình hostname công khai sai.

Không sửa `iss` hoặc tắt kiểm tra issuer ở resource server vì workload gọi token endpoint qua mạng nội bộ. Resource server phải kiểm tra danh tính phát hành đã được thống nhất.

### 7.3. Hostname quản trị

Có thể công bố giao diện quản trị qua một hostname riêng theo khả năng của phiên bản đang chạy, ví dụ:

```text
https://admin-sso.example.com
```

Địa chỉ quản trị riêng giúp tổ chức đường truy cập, nhưng **không tự là biện pháp chặn truy cập quản trị qua các đường khác**. Cần áp dụng chính sách tại proxy, mạng, phương thức xác thực và phân quyền quản trị.

Cũng cần phân biệt giao diện/API quản trị với listener hoặc endpoint quản lý hạ tầng như health và metrics. Không vô tình đưa các cổng hoặc endpoint phục vụ vận hành ra Internet chỉ vì đã thiết kế một hostname quản trị riêng.

## 8. Nhiều node và nhiều vùng vẫn phải có cùng issuer

Trong một cụm cùng realm và cùng danh tính phát hành, mọi node cần thống nhất cấu hình URL công khai. Các giá trị lấy từ biến môi trường, chart, manifest hoặc cấu hình triển khai phải được kiểm tra giữa các replica.

Những khác biệt thường gây lỗi:

- Một node vẫn dùng HTTP hoặc port backend làm URL công khai.
- Một vùng dùng prefix `/auth`, vùng khác dùng `/`.
- Một bản triển khai còn cấu hình cũ hoặc một realm có giá trị frontend URL riêng không còn đúng.
- Proxy ở hai vùng tạo forwarded header khác nhau.
- Một node nhận request trực tiếp ngoài đường load balancer chuẩn.

Không cấu hình mỗi node với hostname công khai riêng để giải quyết cân bằng tải. Load balancer hoặc lớp định tuyến nên chọn node, trong khi danh tính công khai vẫn ổn định.

Trong mô hình nhiều vùng, DNS hoặc traffic manager có thể chuyển `sso.example.com` sang vùng dự phòng. Việc chuyển địa chỉ IP không cần làm thay issuer, nhưng dữ liệu, khóa, phiên, phiên bản và cấu hình tin cậy vẫn cần kế hoạch đồng bộ/phục hồi riêng.

Hai hệ thống độc lập tình cờ dùng cùng URL không tự trở thành một authority an toàn. Nếu chúng không thống nhất dữ liệu, khóa và quy trình vận hành, việc chia sẻ issuer có thể gây lỗi hoặc làm mờ ranh giới tin cậy.

## 9. Kiểm chứng discovery và token

### 9.1. Đọc discovery công khai

Các lệnh dưới đây chỉ đọc metadata của hostname ví dụ; thay bằng môi trường được phép khảo sát:

```bash
curl --fail --silent --show-error \
  'https://sso.example.com/realms/learning/.well-known/openid-configuration' \
  | jq '{issuer, authorization_endpoint, token_endpoint, jwks_uri, end_session_endpoint}'
```

Kết quả cần được đối chiếu với thiết kế. Trong mô hình chỉ dùng địa chỉ công khai chuẩn, không được xuất hiện hostname node, HTTP ngoài dự kiến, port backend hoặc prefix sai.

Không dùng tùy chọn bỏ kiểm tra chứng thư TLS để biến một phép thử thất bại thành thành công. Lỗi chứng thư là một phần của vấn đề cần xử lý.

### 9.2. Đối chiếu issuer của token

Với token lấy qua một flow kiểm thử hợp lệ:

1. Xác thực chữ ký theo tập khóa của issuer đã cấu hình.
2. Kiểm tra `iss` khớp issuer dự kiến theo yêu cầu giao thức.
3. Kiểm tra audience, thời gian, loại token và các điều kiện của flow.
4. Đối chiếu issuer với giá trị trong discovery.

Giải mã payload JWT để nhìn thấy `iss` chỉ là đọc dữ liệu do token mang theo, chưa phải xác thực. Không lấy một issuer bất kỳ từ token chưa xác thực rồi tự tải khóa ở đó và tin nó.

### 9.3. Kiểm tra tính ổn định qua nhiều đường đi

Thực hiện kiểm tra qua load balancer, các vùng phục vụ và những tình huống failover được cho phép. Nếu cần kiểm tra từng node, duy trì ngữ cảnh host/TLS đúng và dùng đường chẩn đoán được bảo vệ, tránh mở backend công khai chỉ để thử.

Một lần đọc discovery thành công không chứng minh mọi replica có cùng cấu hình. Cần kết hợp cấu hình triển khai và những lần kiểm tra được định tuyến có chủ đích.

### 9.4. Kiểm tra header giả mạo

Trong phạm vi kiểm thử được cho phép, gửi request metadata với header forwarded do client cố ý cung cấp, chẳng hạn:

```bash
curl --fail --silent --show-error \
  --header 'X-Forwarded-Host: untrusted.example.invalid' \
  --header 'X-Forwarded-Proto: http' \
  'https://sso.example.com/realms/learning/.well-known/openid-configuration' \
  | jq '{issuer, authorization_endpoint, token_endpoint, jwks_uri}'
```

Kỳ vọng là proxy loại bỏ/ghi đè dữ liệu đó hoặc từ chối request theo chính sách, và hệ thống không công bố URL của bên ngoài ý muốn. Đánh giá thêm các đường redirect và email bằng quy trình kiểm thử phù hợp; một endpoint đúng không chứng minh mọi URL khác đều đúng.

## 10. Bảng kiểm thử trước khi đưa vào phục vụ

| Tình huống | Kết quả mong đợi |
|---|---|
| Đọc discovery qua hostname chuẩn | Issuer và endpoint đúng kiến trúc |
| Lấy token qua flow hợp lệ | `iss` ổn định và token được bên nhận đúng cấu hình chấp nhận |
| Token từ staging đưa vào API production | Bị từ chối vì không thuộc issuer tin cậy |
| Gửi forwarded header giả từ client ngoài | Không thay địa chỉ được công bố hoặc làm vượt ranh giới tin cậy |
| Truy cập backend trực tiếp từ mạng không được phép | Bị chính sách mạng ngăn chặn |
| Chuyển request sang node/vùng khác | Không đổi issuer hoặc scheme/prefix ngoài ý muốn |
| Truy cập bằng hostname alias chưa được hỗ trợ | Bị từ chối hoặc xử lý theo thiết kế rõ ràng, không tạo issuer tùy biến |
| Truy cập giao diện quản trị ngoài mạng cho phép | Bị chặn bởi biện pháp kiểm soát thực sự |
| Cấp lại chứng thư TLS hoặc đổi IP | Issuer không đổi và kiểm tra TLS vẫn thành công |
| Gửi email thao tác tài khoản trong môi trường kiểm thử | Liên kết trỏ đúng địa chỉ chuẩn, không lộ node nội bộ |

Các phép thử không thay thế việc xem cấu hình và ranh giới mạng. Chúng cung cấp bằng chứng rằng các thành phần đang thực hiện hành vi đã thiết kế.

## 11. Chẩn đoán các lỗi thường gặp

### `issuer mismatch`

So sánh ba giá trị: issuer cấu hình ở client/API, `issuer` trong discovery và `iss` trong token. Tiếp theo kiểm tra scheme, hostname, port, prefix, realm và dấu gạch chéo.

Nếu lỗi chỉ xảy ra một phần lưu lượng, kiểm tra từng replica, vùng triển khai và cache metadata. Không tắt issuer validation để giảm lỗi tạm thời.

### Redirect về HTTP dù người dùng vào HTTPS

Kiểm tra mô hình kết thúc TLS, public URL đầy đủ, loại proxy header và việc proxy có ghi đè scheme đúng không. Một tầng proxy ở giữa có thể làm mất hoặc sửa thông tin trước khi request tới Keycloak.

### Discovery chứa hostname nội bộ

Kiểm tra hostname cố định, cấu hình frontend URL ở realm nếu có, backchannel và đường truy cập đang dùng. Đừng sửa response discovery bằng thao tác thay chuỗi tại proxy rồi để token vẫn chứa issuer khác.

### Đăng nhập được nhưng callback hoặc logout lỗi

Kiểm tra redirect URI của client, prefix, scheme và endpoint được công bố. Hostname của Keycloak đúng không chứng minh callback của ứng dụng cũng đúng.

### Chỉ môi trường nội bộ gọi thất bại

Kiểm tra DNS, route, SNI, trust store và khả năng truy cập hostname chuẩn. Tránh chuyển ứng dụng sang issuer nội bộ chỉ để đi vòng một lỗi mạng có thể sửa trực tiếp.

### Đổi cấu hình rồi vẫn có URL cũ

Kiểm tra node chưa restart/reload theo yêu cầu, cấu hình realm riêng, cache của client/gateway và cấu hình triển khai ghi đè. Phân biệt URL cũ trong token đã phát hành với URL mà hệ thống đang phát hành mới.

## 12. Đổi hostname là thay đổi quan hệ tin cậy

Chuyển từ:

```text
https://old-sso.example.com/realms/learning
```

sang:

```text
https://sso.example.com/realms/learning
```

không chỉ là đổi DNS. Token mới có thể mang issuer mới, trong khi token cũ vẫn có issuer cũ. Client, API, gateway, ứng dụng di động và đối tác có thể đang pin issuer hoặc lưu discovery trong cache.

Kế hoạch chuyển đổi cần bao gồm:

1. Danh mục các bên đang tin issuer cũ và cách cập nhật cấu hình của họ.
2. DNS, chứng thư, proxy, path và endpoint ở địa chỉ mới.
3. Những client có cấu hình callback/logout hoặc liên kết phụ thuộc địa chỉ cũ.
4. Cách xử lý token và session được tạo trước khi chuyển đổi.
5. Khoảng thời gian hỗ trợ chuyển tiếp nếu có, với các issuer được liệt kê rõ ràng và kiểm tra đầy đủ.
6. Tiêu chí kết thúc địa chỉ/issuer cũ và kế hoạch rollback có thể kiểm chứng.

Một HTTP redirect từ hostname cũ sang hostname mới không sửa `iss` bên trong token đã phát hành và không buộc mọi thư viện tự chấp nhận issuer mới. Những tương tác backchannel cũng không nên được giả định sẽ tự theo redirect theo cùng cách trình duyệt.

Nếu trong giai đoạn chuyển đổi một API phải tin hai issuer, cần cấu hình rõ từng issuer, nguồn khóa và chính sách audience tương ứng. Không thay bằng “chấp nhận bất kỳ issuer nào cùng domain” hoặc “bỏ qua `iss` trong vài ngày”.

Không dùng lại domain cũ cho bên khác khi còn ứng dụng hoặc đối tác có thể tiếp tục truy cập và tin nó. Việc quản lý vòng đời domain là một phần của vòng đời danh tính phát hành.

## 13. Ví dụ: failover mà không đổi issuer

Một nền tảng học tập có hai vùng phục vụ, cùng kế hoạch dữ liệu và khóa đã được thiết kế cho mục tiêu phục hồi. Cả hai dùng URL công khai:

```text
https://sso.example.com
```

Khi vùng chính ngừng hoạt động, traffic manager chuyển hostname này tới vùng dự phòng. Ứng dụng vẫn cấu hình issuer:

```text
https://sso.example.com/realms/learning
```

Những điều cần xác nhận trong diễn tập:

- Chứng thư của điểm phục vụ dự phòng hợp lệ cho hostname chuẩn.
- Node dự phòng phát hành cùng issuer dự kiến.
- Public key, trạng thái dữ liệu và chính sách phiên phù hợp với kế hoạch phục hồi.
- Discovery/JWKS và token endpoint truy cập được từ cả người dùng và dịch vụ nội bộ.
- Không phát sinh URL chứa hostname riêng của vùng dự phòng.

Nếu failover tạo issuer `https://sso-dr.example.com/realms/learning` ngoài kế hoạch, đó là thay đổi danh tính phát hành. Không xử lý bằng cách tắt issuer validation tại API; cần sửa cấu hình hoặc thực hiện một kế hoạch chuyển đổi issuer có chủ đích.

## 14. Tiêu chí hoàn thành cấu hình

Một cấu hình hostname và issuer sẵn sàng phục vụ cần có bằng chứng rằng:

- Địa chỉ công khai, scheme, port, prefix và realm đã được chốt rõ.
- Discovery và token mới công bố cùng issuer dự kiến.
- Mọi node/vùng phục vụ giữ được danh tính đó.
- Reverse proxy không tin nguyên header forwarded từ client ngoài.
- Backend và đường quản trị có biện pháp hạn chế truy cập phù hợp.
- Ứng dụng/API kiểm tra issuer cùng chữ ký, audience và các điều kiện giao thức cần thiết.
- Đường nội bộ, đường công khai và failover đã được kiểm thử.
- Thay đổi hostname được quản lý như thay đổi quan hệ tin cậy.

Hostname cố định tạo ra một điểm nhận diện ổn định cho Keycloak. Issuer nhất quán giúp mọi bên xác thực tiếp tục biết chính xác hệ thống nào đang được tin, kể cả khi proxy, node và địa chỉ mạng bên dưới thay đổi.