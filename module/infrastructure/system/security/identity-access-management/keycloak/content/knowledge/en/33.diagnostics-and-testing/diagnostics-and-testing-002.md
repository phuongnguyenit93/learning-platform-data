# Issuer sai khi đặt sau reverse proxy

## 1. Vì sao issuer là thông tin bảo mật quan trọng?

Keycloak thường nằm sau một reverse proxy, ingress hoặc load balancer. Người dùng truy cập địa chỉ công khai như `https://sso.example.com`, trong khi proxy kết nối đến Keycloak bằng địa chỉ nội bộ như `http://keycloak:8080`.

Sự khác nhau này là bình thường. Vấn đề xuất hiện khi Keycloak công bố địa chỉ nội bộ hoặc một URL không đúng làm danh tính của bên phát hành token.

Trong OpenID Connect, **issuer** xác định bên phát hành và là một phần của quan hệ tin cậy giữa ứng dụng với hệ thống danh tính. Với một realm tên `partners`, issuer công khai thường có dạng:

```text
https://sso.example.com/realms/partners
```

Giá trị này xuất hiện trong metadata khám phá OIDC và trong claim `iss` của các token liên quan. Ứng dụng hoặc API phải kiểm tra issuer theo cấu hình tin cậy và quy tắc giao thức tương ứng.

Nếu token có `iss` là `http://keycloak:8080/realms/partners`, một API được cấu hình tin `https://sso.example.com/realms/partners` cần từ chối token đó, dù chữ ký hợp lệ.

Bài học giúp người học chẩn đoán nguồn gốc sai issuer, sửa ranh giới giữa URL công khai và kết nối nội bộ, rồi kiểm chứng từ các vị trí thực tế trong hệ thống. Nội dung áp dụng cho mọi loại client và API, không phụ thuộc ngôn ngữ lập trình.

## 2. Phân biệt các URL thường bị nhầm

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Public base URL | Địa chỉ công khai mà hệ thống danh tính tự công bố | `https://sso.example.com` |
| Issuer của realm | Danh tính OIDC của realm | `https://sso.example.com/realms/partners` |
| Discovery URL | Địa chỉ lấy metadata OIDC của realm | `https://sso.example.com/realms/partners/.well-known/openid-configuration` |
| Authorization endpoint | Nơi trình duyệt bắt đầu xác thực và ủy quyền | URL thuộc đường dẫn OIDC của realm |
| Token endpoint | Nơi client đổi code hoặc thực hiện luồng cấp token được phép | URL được metadata công bố |
| JWKS URI | Nơi công bố khóa công khai để kiểm tra chữ ký | URL được trường `jwks_uri` chỉ ra |
| Upstream URL | Địa chỉ proxy sử dụng để kết nối đến Keycloak | `http://keycloak:8080` |
| Redirect URI của ứng dụng | Địa chỉ ứng dụng nhận phản hồi đăng nhập | `https://portal.example.com/callback` |

Issuer không phải redirect URI, không phải JWKS URI và không phải địa chỉ IP của nút Keycloak.

Tên miền được client sử dụng để tải khóa cũng không tự quyết định issuer được tin. Tải được đúng khóa và kiểm tra chữ ký thành công mới chỉ giải quyết một phần xác thực token; issuer, audience, thời hạn và những điều kiện cần thiết khác vẫn phải được kiểm tra.

### 2.1. So sánh chính xác chuỗi issuer

Không sửa issuer ở phía API bằng cách tự bỏ scheme, cổng hoặc đường dẫn rồi so sánh “gần giống”. Các giá trị sau thể hiện những chuỗi khác nhau:

```text
https://sso.example.com/realms/partners
http://sso.example.com/realms/partners
https://sso.example.com:8443/realms/partners
https://sso.example.com/auth/realms/partners
https://sso.example.com/realms/employees
```

Dấu gạch chéo cuối và cách biểu diễn URL cũng cần tuân theo quy tắc issuer của giao thức và thư viện sử dụng. Không tự thêm phép chuẩn hóa để che một lỗi cấu hình.

Hai realm khác nhau có thể cùng nằm trên một cụm Keycloak nhưng là hai issuer khác nhau. Không mở rộng danh sách issuer chỉ vì chúng dùng chung hạ tầng hoặc khóa có thể được truy cập từ cùng máy chủ.

## 3. Mô hình đúng khi kết thúc TLS tại proxy

Một kiến trúc thường gặp:

```mermaid
flowchart LR
    B[Trình duyệt hoặc client] -->|HTTPS sso.example.com| P[Reverse proxy kết thúc TLS]
    P -->|HTTP trên mạng riêng| K[Keycloak]
    K --> D[(Cơ sở dữ liệu)]
    A[API kiểm tra token] -->|Discovery và JWKS theo cấu hình| P
```

Trong mô hình này:

- Bên ngoài nhìn thấy HTTPS và tên miền công khai.
- Proxy có thể kết nối bằng HTTP đến Keycloak trong mạng được bảo vệ.
- Keycloak vẫn phải công bố URL phù hợp với danh tính công khai đã chọn.
- Chỉ proxy tin cậy được phép cung cấp thông tin chuyển tiếp mà Keycloak sử dụng.

HTTP ở chặng nội bộ không có nghĩa issuer phải dùng HTTP. Tương tự, cổng upstream `8080` không phải cổng cần xuất hiện trong issuer công khai.

Nếu TLS được giữ nguyên xuyên qua proxy hoặc được mã hóa lại đến Keycloak, cấu hình sẽ khác. Trước khi sửa, cần xác định rõ proxy kết thúc TLS, chuyển tiếp TLS hay thiết lập một phiên TLS mới đến upstream.

## 4. Thu thập bằng chứng trước khi thay đổi

Ghi lại một giao dịch lỗi cụ thể và thời điểm xảy ra. Không cần sao chép toàn bộ token vào ticket hoặc log.

Các dữ liệu hữu ích gồm:

1. Phiên bản và bản phân phối Keycloak.
2. Realm, client hoặc API đang gặp lỗi.
3. Issuer mà client/API được cấu hình tin cậy.
4. Trường `issuer` trong discovery khi truy cập từ ngoài.
5. Claim `iss` của token mới được cấp trong giao dịch lỗi.
6. Tên miền, scheme, cổng và path công khai thực tế.
7. URL upstream và cách proxy xử lý prefix đường dẫn.
8. Cấu hình hostname và proxy headers có hiệu lực trên từng nút.
9. Thay đổi gần nhất: ingress, TLS, DNS, image, realm hoặc cấu hình client.

Nếu cần xem claim của token, sử dụng công cụ cục bộ hoặc công cụ đã được tổ chức chấp thuận. Việc giải mã payload để đọc `iss` không phải kiểm tra tính hợp lệ của token. Không gửi token thật vào một trang web giải mã công khai.

Một bảng đối chiếu ngắn thường đủ để nhận diện loại sai lệch:

| Nguồn | Issuer quan sát được |
|---|---|
| Hợp đồng cấu hình của API | `https://sso.example.com/realms/partners` |
| Discovery công khai | `http://keycloak:8080/realms/partners` |
| Token mới | `http://keycloak:8080/realms/partners` |
| Metadata cache của một client | `https://sso-old.example.com/realms/partners` |

Ví dụ này cho thấy đồng thời có URL công bố sai và metadata cũ ở client. Sửa một phía có thể chưa làm mọi lỗi biến mất ngay.

## 5. Kiểm tra discovery từ ngoài vào trong

Discovery là một điểm quan sát hữu ích vì không cần token người dùng để đọc các trường URL công khai của realm.

Ví dụ sau dành cho môi trường có `curl` và `jq`; thay tên miền và realm bằng giá trị của môi trường thử nghiệm:

```bash
curl --fail --silent --show-error \
  'https://sso.example.com/realms/partners/.well-known/openid-configuration' \
  | jq '{issuer, authorization_endpoint, token_endpoint, jwks_uri}'
```

Đối chiếu:

- `issuer` có đúng scheme, host, cổng và prefix không?
- `authorization_endpoint` có truy cập được từ trình duyệt không?
- `token_endpoint` và `jwks_uri` có phù hợp với vị trí mạng của client cần sử dụng không?
- Có endpoint nào vô tình trỏ về tên service nội bộ không?

Không yêu cầu mọi endpoint luôn phải có host giống issuer trong mọi kiến trúc. Nếu có sự khác nhau có chủ đích, nó phải phù hợp với giao thức, cấu hình Keycloak, khả năng của client và chính sách mạng. Sự khác nhau ngoài dự kiến là tín hiệu cần điều tra.

### 5.1. Không che lỗi TLS khi chẩn đoán issuer

Chứng chỉ và hostname TLS cần được kiểm tra bình thường. Không thêm tùy chọn bỏ kiểm tra chứng chỉ chỉ để làm lệnh thành công rồi coi kết quả là đạt.

Nếu cần kiểm tra một địa chỉ mới trước khi đổi DNS, có thể giữ hostname và SNI mong muốn bằng cơ chế phân giải tạm thời của công cụ. Ví dụ:

```bash
curl --fail --silent --show-error \
  --resolve 'sso.example.com:443:203.0.113.10' \
  'https://sso.example.com/realms/partners/.well-known/openid-configuration' \
  | jq '.issuer'
```

`203.0.113.10` là địa chỉ minh họa dành cho tài liệu. Trong thực tế, thay bằng địa chỉ kiểm thử thích hợp. Điểm quan trọng là giữ URL công khai khi kiểm tra một đích mạng cụ thể, thay vì đổi URL thành IP rồi gặp một tập vấn đề khác.

### 5.2. Kiểm tra từ nhiều vị trí

Thực hiện cùng phép kiểm tra từ:

- Máy ở ngoài hệ thống, tương tự trình duyệt người dùng.
- Mạng của backend hoặc API.
- Vị trí gần proxy hoặc ingress cần chẩn đoán.

Nếu cùng một URL trả về metadata khác nhau, kiểm tra DNS phân tách, cache, nhiều ingress, nhiều cụm hoặc nhiều nút có cấu hình khác nhau.

Truy cập trực tiếp upstream bằng URL nội bộ có thể cho kết quả khác nếu cấu hình URL còn phụ thuộc request. Kết quả đó là bằng chứng để hiểu cách server suy ra địa chỉ; nó không phải lý do để thay issuer tin cậy của toàn hệ thống thành URL nội bộ.

## 6. Cây chẩn đoán theo kiểu sai lệch

| Dấu hiệu | Nguyên nhân cần kiểm tra trước |
|---|---|
| `http` thay vì `https` | Server không biết scheme bên ngoài; hostname chưa cố định đủ; proxy header sai hoặc không được dùng |
| Host là `keycloak`, tên pod hoặc IP nội bộ | Host công khai chưa được cấu hình; proxy chuyển Host nội bộ; URL được suy ra từ request không mong muốn |
| Cổng `8080` hoặc cổng upstream xuất hiện | Hostname có cổng sai; `X-Forwarded-Port` sai; cấu hình proxy nhiều lớp không thống nhất |
| Thiếu hoặc thừa `/auth` | Prefix công khai, context path của server và rewrite ở proxy chưa khớp |
| Sai realm | Client lấy metadata/token từ realm khác hoặc cấu hình issuer nhầm |
| Chỉ lỗi một phần yêu cầu | Nhiều nút, ingress, cache hoặc phiên bản cấu hình không đồng nhất |
| Discovery mới đúng, token đang dùng vẫn sai | Token được cấp trước khi sửa hoặc đến từ endpoint/cluster khác |
| Token mới đúng nhưng client vẫn báo issuer cũ | Client cấu hình tĩnh hoặc cache metadata chưa được cập nhật |

Đây là các giả thuyết để xác minh, không phải kết luận tự động. Một lỗi có thể có nhiều nguyên nhân cùng lúc, đặc biệt sau khi đổi tên miền hoặc chuyển ingress.

## 7. Hostname và proxy headers có vai trò khác nhau

Trong các bản Keycloak sử dụng cấu hình hostname hiện hành, có thể khai báo hostname công khai bằng một URL đầy đủ. Ví dụ về chủ đích cấu hình:

```yaml
environment:
  KC_HOSTNAME: "https://sso.example.com"
  KC_PROXY_HEADERS: "xforwarded"
  KC_HTTP_ENABLED: "true"
```

Đây là phần trích cấu hình cho một mô hình cụ thể: TLS kết thúc tại proxy và proxy nối HTTP đến Keycloak. Nó không phải manifest triển khai đầy đủ.

Trước khi sử dụng, xác nhận tên tùy chọn và hành vi trên đúng phiên bản, bản phân phối đang chạy. Các hướng dẫn cũ có thể dùng tùy chọn proxy hoặc hostname đã thay đổi; không trộn cấu hình từ nhiều thế hệ Keycloak.

Ý nghĩa thiết kế:

- `KC_HOSTNAME` thể hiện URL công khai dự kiến.
- `KC_PROXY_HEADERS` chọn họ header proxy mà server sẽ diễn giải, theo cơ chế được hỗ trợ.
- `KC_HTTP_ENABLED` trong ví dụ cho phép chặng HTTP tới server; cổng này cần nằm sau ranh giới mạng phù hợp.

Hostname cố định đầy đủ giúp hạn chế việc URL công bố bị thay đổi theo request. Tuy vậy, cấu hình proxy vẫn cần đúng vì các thông tin chuyển tiếp còn có thể ảnh hưởng xử lý origin, địa chỉ và các hành vi khác.

Không bật HTTP nội bộ chỉ vì đang sửa issuer nếu kiến trúc thực tế yêu cầu TLS đến tận Keycloak. Hãy giữ cấu hình truyền tải phù hợp với mô hình đã chọn.

### 7.1. Không trộn hai họ header một cách tùy tiện

Hai họ thường gặp là:

```text
Forwarded: proto=https;host=sso.example.com
```

và:

```text
X-Forwarded-Proto: https
X-Forwarded-Host: sso.example.com
X-Forwarded-Port: 443
```

Cấu hình server phải khớp với họ header do proxy đáng tin cậy tạo ra. Không chỉ kiểm tra một header riêng lẻ trong khi các trường khác còn mâu thuẫn.

Trong cách xử lý `xforwarded` của Keycloak, `X-Forwarded-Port` có thể quyết định cổng thay cho cổng được ghi trong `X-Forwarded-Host`. Vì vậy, một cấu hình giữ lại giá trị port sai có thể tiếp tục tạo URL sai dù host đã đúng.

### 7.2. Proxy phải tạo lại thông tin được tin cậy

Không tin trực tiếp header chuyển tiếp do client ngoài Internet tự gửi. Proxy ở ranh giới tin cậy phải ghi đè hoặc xử lý chuỗi header theo chính sách xác định.

Với nhiều lớp proxy, cần biết lớp nào là nguồn tin cậy cho scheme và host bên ngoài. Một proxy bên trong không nên tự đổi `https` thành `http` chỉ vì kết nối nó nhận được từ lớp ngoài là HTTP, nếu hợp đồng chuyển tiếp yêu cầu giữ thông tin truy cập gốc.

Cơ chế giới hạn địa chỉ proxy được tin, nếu phiên bản hỗ trợ và được sử dụng, cần khớp với topo mạng. Dù có cấu hình đó, vẫn phải hạn chế kết nối trực tiếp từ nguồn không tin cậy tới Keycloak.

## 8. Ví dụ proxy một lớp, URL công khai ở root

Ví dụ sau minh họa phần proxy trong một virtual host đã có TLS và chứng chỉ hợp lệ cho `sso.example.com`:

```nginx
location / {
    proxy_pass http://keycloak:8080;

    proxy_set_header Host sso.example.com;
    proxy_set_header X-Forwarded-Host sso.example.com;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-Port 443;
    proxy_set_header X-Forwarded-For $remote_addr;

    proxy_set_header Forwarded "";
}
```

Ví dụ dùng giá trị host và scheme cố định để thể hiện hợp đồng công khai. Nó giả định NGINX là proxy đầu vào duy nhất và nhận kết nối trực tiếp từ client. Khi có CDN hoặc proxy phía trước, cách xác định địa chỉ client và chuỗi proxy cần được thiết kế lại cho topo đó.

Không sao chép nguyên đoạn cấu hình vào mọi virtual host hoặc mọi đường dẫn. Cần bổ sung listener, chứng chỉ, giới hạn mạng và các cấu hình vận hành cần thiết của môi trường.

Sau khi áp dụng, issuer dự kiến của realm `partners` là:

```text
https://sso.example.com/realms/partners
```

Các yêu cầu đến hostname ngoài phạm vi được phục vụ cần bị xử lý theo chính sách virtual host phù hợp. Không để một cấu hình bắt mọi host vô tình trở thành nguồn tạo URL danh tính công khai.

## 9. Chẩn đoán prefix đường dẫn như `/auth`

Nhiều lỗi xuất hiện khi một hệ thống cũ dùng URL:

```text
https://sso.example.com/auth/realms/partners
```

nhưng một cấu hình mới công bố:

```text
https://sso.example.com/realms/partners
```

Hoặc proxy thêm prefix trong khi Keycloak cũng thêm prefix, tạo ra đường dẫn lặp.

Phải thống nhất ba lớp:

| Lớp | Cần biết |
|---|---|
| URL công khai | Người dùng và client thấy prefix nào? |
| Quy tắc proxy | Proxy giữ nguyên, thêm hay bỏ prefix trước khi gửi upstream? |
| Context path của Keycloak và URL được công bố | Server phục vụ ở path nào và tạo endpoint công khai theo path nào? |

Có thể thiết kế proxy giữ nguyên prefix và Keycloak phục vụ cùng context path. Một phương án khác là proxy bỏ prefix và server được cấu hình công bố URL có prefix. Các phương án này có yêu cầu cấu hình khác nhau; chỉ chọn cách được bản triển khai hỗ trợ và kiểm tra toàn bộ endpoint.

Không khắc phục bằng một phép thay chuỗi trong JSON discovery. Discovery có thể trông đúng trong khi token `iss`, redirect, tài nguyên giao diện hoặc endpoint khác vẫn sai. Việc sửa nội dung response ở proxy cũng làm cấu hình khó kiểm chứng hơn.

Tương tự, không viết lại payload JWT tại proxy. Chữ ký bảo vệ payload; thay nội dung sẽ làm chữ ký không còn hợp lệ và không giải quyết nguồn phát hành sai.

Khi giữ lại `/auth` để bảo toàn issuer cũ, kiểm tra cả discovery, token mới, luồng đăng nhập, đăng xuất, callback và tài nguyên giao diện. Khi chủ động bỏ `/auth`, coi đó là thay đổi issuer nếu chuỗi issuer thực sự thay đổi, với kế hoạch chuyển đổi tương ứng.

## 10. Giao tiếp nội bộ không yêu cầu đổi issuer

Một backend trong mạng riêng có thể không muốn đi qua tuyến Internet để lấy discovery, gọi token endpoint hoặc tải JWKS. Nhu cầu này không đồng nghĩa nên cấu hình issuer của backend thành `http://keycloak:8080/realms/partners`.

Có thể xem xét:

- DNS nội bộ phân giải cùng tên miền công khai về địa chỉ nội bộ thích hợp.
- Đường định tuyến riêng vẫn giữ nguyên URL và xác thực TLS đúng hostname.
- Cơ chế backchannel được đúng phiên bản Keycloak và client hỗ trợ, với cấu hình được kiểm chứng.
- Ghi đè địa chỉ endpoint ở client khi giao thức, thư viện và chính sách cho phép, đồng thời vẫn kiểm tra issuer đã xác định.

Các lựa chọn này cần đánh giá riêng. Không phải client nào cũng hỗ trợ tách địa chỉ kết nối với metadata hoặc issuer theo cùng một cách.

Nguyên tắc là phân biệt **địa chỉ mạng để kết nối** với **danh tính issuer được tin cậy**. Cùng một issuer có thể được truy cập qua tuyến mạng khác nhau mà vẫn giữ URL công khai nhất quán.

Nếu sử dụng khả năng backchannel động, xác nhận chính xác những URL nào được phép thay đổi và trong điều kiện nào. Không bật một tùy chọn chỉ vì tên của nó có chữ “backchannel” rồi kỳ vọng mọi vấn đề issuer được giải quyết.

## 11. Kiểm tra token mới và cache sau khi sửa

Discovery đúng là một điều kiện cần, chưa phải toàn bộ kết quả.

Sau khi sửa:

1. Đảm bảo cấu hình đã đến tất cả nút dự kiến.
2. Lấy lại discovery từ vị trí của client và API.
3. Thực hiện một luồng xác thực hoặc cấp token mới bằng tài khoản/client thử nghiệm được phép.
4. Kiểm tra `iss` trong token mới và thực hiện xác thực token bằng cơ chế chuẩn của ứng dụng.
5. Kiểm tra audience, thời hạn và quyền cần thiết để tránh nhầm lỗi tiếp theo với lỗi issuer.
6. Đánh giá cache metadata, cấu hình tĩnh và phiên đang tồn tại ở client.

Một token đã phát hành có nội dung cố định. Sửa hostname không viết lại claim `iss` trong token cũ. Tùy cơ chế ứng dụng và phiên, cần đăng nhập lại hoặc thực hiện quy trình làm mới phù hợp để quan sát kết quả mới.

Không xóa cache một cách ngẫu nhiên trên mọi dịch vụ nếu chưa xác định cache nào liên quan. Ghi lại nguồn metadata, thời gian làm mới và cấu hình mà client thực sự sử dụng.

Nếu một số token mới vẫn có issuer cũ, cần tìm đường cấp token: cụm cũ, endpoint nội bộ, một nút chưa được cập nhật hoặc một realm khác. Đừng chỉ tiếp tục khởi động lại API kiểm tra token.

## 12. Kiểm thử tự động issuer công khai

Có thể thêm một kiểm tra nhỏ vào bước xác minh triển khai để phát hiện sai URL trước khi mở rộng lưu lượng. Ví dụ dưới đây chỉ kiểm tra trường issuer trong discovery:

```bash
EXPECTED_ISSUER='https://sso.example.com/realms/partners'
DISCOVERY_URL='https://sso.example.com/realms/partners/.well-known/openid-configuration'

curl --fail --silent --show-error "$DISCOVERY_URL" \
  | jq --exit-status --arg expected "$EXPECTED_ISSUER" \
      '.issuer == $expected'
```

Kiểm tra này trả thất bại khi issuer không khớp; nó không thay thế kiểm thử cấp token và xác thực đầu cuối.

Một bộ kiểm thử có ý nghĩa còn nên xác nhận:

| Tình huống | Kết quả mong đợi |
|---|---|
| Discovery qua URL công khai chuẩn | Issuer chính xác như hợp đồng |
| Token mới từ luồng thực tế | `iss` đúng và được client/API chấp nhận theo chính sách |
| Token từ realm ngoài phạm vi | API từ chối |
| Token có issuer sai nhưng khóa có thể xác minh | API vẫn từ chối do không đúng trust policy |
| Chuyển yêu cầu giữa các nút | Issuer và hành vi công khai nhất quán |
| Client gửi header proxy giả qua biên ngoài | Không làm thay đổi URL hoặc danh tính công bố ngoài chủ đích |
| Tên miền hoặc path không được phục vụ | Xử lý theo chính sách định tuyến, không tạo một issuer ngoài dự kiến |
| Truy cập trực tiếp upstream từ nguồn không được phép | Bị chặn theo chính sách mạng |

Kiểm thử header giả phải chạy trong phạm vi được phép. Khi có hostname đầy đủ cố định, discovery không đổi chưa đủ chứng minh mọi tác động của header đều an toàn; cần kiểm tra cả cấu hình tin cậy proxy và ranh giới mạng.

## 13. Thay issuer có chủ đích là một cuộc chuyển đổi

Đổi `sso-old.example.com` sang `sso.example.com`, đổi realm hoặc thay prefix có thể thay issuer. Đây không chỉ là thay DNS.

Cần xác định ảnh hưởng tới:

- Cấu hình issuer và discovery của từng ứng dụng/API.
- Redirect URI, web origin và URL đăng xuất liên quan.
- Cookie, phiên trình duyệt và trải nghiệm đăng nhập lại.
- Token đã cấp trước thời điểm chuyển đổi.
- Cache metadata/JWKS và các URL được lưu tĩnh.
- Liên kết nhà cung cấp danh tính hoặc đối tác đang tham chiếu endpoint cũ.
- Realm có tên miền riêng hoặc các tenant dùng các hợp đồng URL khác nhau.

Nếu cần chấp nhận hai issuer trong thời gian chuyển tiếp, phải có chính sách rõ về thời hạn, nguồn tin, audience và cách kết thúc chuyển tiếp. Không thêm mọi URL cũ và nội bộ vào danh sách tin cậy rồi để tồn tại vô thời hạn.

Một reverse proxy có thể chuyển hướng URL cũ sang URL mới, nhưng HTTP redirect không làm token có `iss` cũ trở thành token của issuer mới. Client cũng có thể xử lý redirect của discovery hoặc endpoint theo các cách khác nhau. Vì vậy cần kiểm thử hành vi cụ thể.

## 14. Các cách sửa làm yếu ranh giới tin cậy

| Cách làm | Vấn đề |
|---|---|
| Tắt kiểm tra issuer ở API | Mất một điều kiện xác định nguồn token được phép |
| Chỉ tin chữ ký, bỏ qua issuer | Có thể chấp nhận token ngoài hợp đồng tin cậy |
| Thêm URL nội bộ vào mọi client để hết lỗi | Hợp thức hóa cấu hình sai và mở rộng phạm vi tin cậy |
| Bỏ kiểm tra TLS để backend gọi được | Không còn xác thực đúng đích kết nối |
| Tin mọi `Forwarded` hoặc `X-Forwarded-*` từ Internet | Người gửi có thể tác động thông tin được server coi là tin cậy |
| Sửa JSON discovery ở proxy | Che triệu chứng trong khi token và các URL khác có thể vẫn sai |
| Trộn tùy chọn hostname cũ và mới | Tạo cấu hình không rõ giá trị nào có hiệu lực |
| Chỉ cập nhật một nút trong cụm | Sinh lỗi gián đoạn phụ thuộc đường định tuyến |
| Coi sửa redirect URI là sửa issuer | Tác động đến một quan hệ URL khác, không giải quyết nguồn token |

Hướng sửa là làm cho nguồn phát hành, URL công bố, proxy và cấu hình tin cậy cùng tuân theo một hợp đồng rõ ràng.

## 15. Bài tập chẩn đoán

Một API tin issuer `https://login.example.com/auth/realms/vendors`. Sau khi chuyển Keycloak sang một cụm mới, người dùng vẫn mở được màn hình đăng nhập nhưng API báo token không hợp lệ.

Kết quả thu thập:

```text
Discovery công khai:
  issuer = https://login.example.com/realms/vendors

Token vừa được cấp:
  iss = https://login.example.com/realms/vendors

Proxy:
  Nhận /auth/... từ ngoài và bỏ /auth trước khi gửi upstream

Client API:
  Vẫn tin issuer có /auth
```

Hãy trả lời:

1. Lỗi nằm ở việc kiểm tra chữ ký, audience hay hợp đồng issuer?
2. Tổ chức muốn giữ issuer cũ hay chủ động chuyển issuer?
3. Nếu giữ issuer cũ, cần thống nhất URL công bố, context path và rewrite thế nào?
4. Nếu đổi issuer, những client và dữ liệu cache nào phải được cập nhật?
5. Vì sao thêm cả URL nội bộ vào danh sách issuer không giải quyết đúng nguyên nhân?
6. Cần những phép kiểm tra nào để chắc chắn mọi nút đã phát hành token nhất quán?

Một cách xử lý đúng bắt đầu từ quyết định hợp đồng URL. Nếu giữ URL cũ, cấu hình lại việc công bố và định tuyến để issuer mới cấp ra vẫn khớp hợp đồng cũ. Nếu chuyển URL, thực hiện một kế hoạch thay issuer có kiểm soát. Trong cả hai trường hợp, API tiếp tục kiểm tra issuer theo chính sách tin cậy đã chọn.

## 16. Nguyên tắc ghi nhớ

Issuer là danh tính của bên phát hành, còn địa chỉ upstream là chi tiết kết nối. Reverse proxy phải bảo toàn sự phân biệt này.

Khi chẩn đoán, hãy đối chiếu issuer mong đợi, discovery, token mới và cấu hình hiệu lực trên các đường truy cập thực tế. Sau đó sửa nguồn URL và ranh giới tin cậy proxy, xác nhận toàn cụm và kiểm thử đầu cuối trước khi kết luận sự cố đã được giải quyết.