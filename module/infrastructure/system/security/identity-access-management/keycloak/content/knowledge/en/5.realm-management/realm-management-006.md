# Yêu cầu HTTPS và thiết lập bảo mật của realm

## 1. Một realm an toàn cần nhiều lớp kiểm soát

Keycloak quản lý mật khẩu, phiên SSO, mã xác thực, token và các hành động khôi phục tài khoản. Khi thiết lập một realm, cần bảo vệ cả đường truyền, cách trình duyệt xử lý trang đăng nhập và cách hệ thống phản ứng trước các hành vi đăng nhập bất thường.

Các thiết lập không nằm ở cùng một lớp:

| Lớp | Ví dụ | Phạm vi trách nhiệm |
|---|---|---|
| Hạ tầng kết nối | Chứng chỉ TLS, listener HTTPS, reverse proxy | Tạo và bảo vệ các chặng kết nối |
| Chính sách realm | Require SSL/HTTPS, chính sách đăng nhập, chống brute force | Quy định điều kiện chấp nhận và xử lý trong realm |
| Client | Redirect URI, Web Origins, luồng được phép | Giới hạn từng tích hợp |
| Ứng dụng và API | Kiểm tra token, quyền tài nguyên, cookie phiên ứng dụng | Bảo vệ các hệ thống sử dụng Keycloak |

Bật yêu cầu HTTPS của realm không tự tạo chứng chỉ TLS. Một chứng chỉ hợp lệ cũng không tự cấu hình chống brute force hoặc giới hạn redirect URI. Bài học tập trung các thiết lập của realm và cách phối hợp chúng với hạ tầng, không phụ thuộc một ngôn ngữ hay framework ứng dụng.

## 2. HTTPS bảo vệ điều gì trong luồng đăng nhập?

Trong một luồng OIDC thông thường, dữ liệu nhạy cảm xuất hiện ở nhiều chặng:

```text
Trình duyệt → Keycloak: thông tin xác thực và cookie
Trình duyệt → ứng dụng: kết quả quay về callback
Ứng dụng/client → Keycloak: đổi code, làm mới token
Client → API: access token
```

TLS giúp bảo vệ bí mật và tính toàn vẹn của dữ liệu trên chặng truyền, đồng thời cho bên gọi xác minh danh tính dịch vụ đích. Thiếu TLS trên một chặng quan trọng có thể làm lộ thông tin xác thực dù những chặng khác đã dùng HTTPS.

Realm có chính sách yêu cầu kết nối bảo mật cho các thao tác liên quan, nhưng thiết kế phải xét toàn luồng. Callback ứng dụng, API hoặc SMTP không tự được bảo vệ chỉ vì realm đã bật Require SSL.

Không chữa lỗi chứng chỉ bằng cách tắt kiểm tra hostname hoặc chấp nhận mọi chứng chỉ ở phía client. Khi đó dữ liệu có thể được mã hóa với một đầu bên kia chưa được xác minh.

## 3. Phân biệt TLS thực tế và chính sách `sslRequired`

### 3.1. TLS là khả năng của endpoint và đường mạng

Để có endpoint HTTPS, cần thành phần thực sự thực hiện TLS:

- Keycloak trực tiếp giữ chứng chỉ và khóa rồi phục vụ HTTPS.
- Hoặc reverse proxy/load balancer kết thúc TLS ở phía người dùng.
- Hoặc proxy kết thúc TLS rồi thiết lập một chặng TLS khác đến Keycloak.

Chứng chỉ, khóa riêng, cổng lắng nghe, DNS và trust của các bên gọi là cấu hình hạ tầng/máy chủ. Chúng không được tạo chỉ bằng cách sửa một field trong realm.

### 3.2. `sslRequired` là điều kiện chính sách của realm

Trong cấu hình realm, trường thường được biểu diễn là `sslRequired`; trên giao diện có thể xuất hiện dưới tên Require SSL hoặc một nhãn tương đương.

Ba lựa chọn quen thuộc là:

| Lựa chọn | Ý nghĩa tổng quát | Điều cần lưu ý |
|---|---|---|
| `none` | Realm không yêu cầu kết nối bảo mật theo cơ chế này | Chỉ phù hợp những tình huống phát triển được giới hạn rõ; không tự bảo vệ dữ liệu truyền qua HTTP |
| `external` | Yêu cầu kết nối bảo mật với các yêu cầu được phân loại là bên ngoài | Cần hiểu cách Keycloak xác định ngữ cảnh và địa chỉ yêu cầu, nhất là sau proxy |
| `all` | Yêu cầu kết nối bảo mật cho mọi yêu cầu thuộc phạm vi kiểm tra của chính sách | Phải chuẩn bị HTTPS và ngữ cảnh proxy đúng trước khi áp dụng |

Tên và vị trí trên giao diện có thể thay đổi theo phiên bản. Khi dùng API/export, các giá trị chuỗi thường có dạng chữ thường như trong bảng; cần đối chiếu schema và hành vi của phiên bản đang triển khai.

Ví dụ biểu diễn một lựa chọn:

```json
{
  "sslRequired": "all"
}
```

Đoạn JSON chỉ minh họa field, không phải toàn bộ cấu hình realm hoặc một hướng dẫn thay thế mọi field khác bằng một payload mới.

### 3.3. Chính sách này không phải bộ chuyển hướng HTTP toàn cục

Không hiểu `all` là “mọi URL HTTP đều tự trả 301 sang HTTPS”. Tùy endpoint và lớp kiểm tra, yêu cầu không phù hợp có thể bị từ chối, và một số tài nguyên không phải phép thử thích hợp cho chính sách đăng nhập.

Nếu muốn ép toàn bộ truy cập công khai sang HTTPS hoặc chặn HTTP, cần cấu hình listener/proxy tương ứng. Việc một file tĩnh hoặc metadata còn trả lời qua một đường HTTP không đủ để kết luận các thao tác xác thực cũng được phép theo cùng cách.

Ngược lại, chỉ thấy proxy redirect HTTP sang HTTPS chưa chứng minh realm đã được cấu hình đúng. Hai lớp phải được kiểm tra riêng.

## 4. Vì sao lựa chọn `external` cần được hiểu cẩn thận?

Keycloak có thể phân loại một số địa chỉ loopback hoặc mạng riêng là không thuộc nhóm external theo cơ chế của phiên bản triển khai. Không nên diễn giải điều đó thành một quy tắc nghiệp vụ rằng “mọi người trong công ty đều an toàn khi dùng HTTP”.

Địa chỉ mà Keycloak nhìn thấy có thể là:

- Địa chỉ người dùng khi truy cập trực tiếp.
- Địa chỉ proxy nếu không dùng cơ chế chuyển tiếp phù hợp.
- Địa chỉ được lấy từ header chuyển tiếp nếu hệ thống được cấu hình tin nguồn đó.

Nếu mọi yêu cầu công khai đều đến Keycloak qua một proxy có địa chỉ riêng, cách cấu hình proxy ảnh hưởng trực tiếp ngữ cảnh mà máy chủ đánh giá. Không dựa vào mặc định hoặc đoán từ sơ đồ mạng.

Với một dịch vụ danh tính công khai có chủ đích chỉ chấp nhận HTTPS, nên có chính sách rõ ràng ở cả lớp ingress và realm thay vì dựa vào giả định về địa chỉ “nội bộ”. Những yêu cầu cách ly đặc biệt cần kiểm tra theo đúng phiên bản và đường truy cập thực tế.

## 5. Phối hợp với reverse proxy mà không tin header tùy ý

### 5.1. Một mô hình kết thúc TLS phổ biến

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant P as Reverse proxy tin cậy
    participant K as Keycloak
    B->>P: HTTPS đến sso.example.vn
    P->>P: Xác minh tuyến, xử lý header đầu vào
    P->>K: Chuyển tiếp theo cấu hình nội bộ
    Note over P,K: Ngữ cảnh scheme/host được chuyển qua cơ chế đã cấu hình
    K->>K: Đánh giá URL công khai và chính sách realm
    K-->>P: Phản hồi xác thực
    P-->>B: Phản hồi qua HTTPS
```

Nếu proxy gọi HTTP ở chặng nội bộ, Keycloak có thể cần được cấu hình để hiểu yêu cầu gốc là HTTPS theo cơ chế proxy được hỗ trợ. Điều này không có nghĩa chặng nội bộ tự được mã hóa; mô hình bảo vệ chặng đó phải được quyết định riêng.

`sslRequired=all` không đo trực tiếp rằng từng byte trên mọi chặng vật lý đều đã đi qua TLS. Nó đánh giá yêu cầu trong ngữ cảnh mà máy chủ có được. Do đó, độ tin cậy của cấu hình proxy là một phần của chính sách.

### 5.2. Header chuyển tiếp phải có nguồn tin cậy

Các header như `Forwarded` hoặc `X-Forwarded-*` có thể mô tả scheme, host và địa chỉ phía trước. Chúng chỉ có ý nghĩa bảo mật khi:

- Keycloak được cấu hình dùng đúng cơ chế header của triển khai.
- Proxy xử lý hoặc ghi lại header theo chính sách, không giữ nguyên dữ liệu giả mạo từ client ngoài.
- Chỉ các đường và nguồn được dự kiến có thể tiếp cận listener nội bộ phù hợp.
- Cấu hình nguồn proxy tin cậy được áp dụng theo khả năng của phiên bản.

Không cho phép một yêu cầu HTTP trực tiếp tự khai `X-Forwarded-Proto: https` rồi được đối xử như kết nối đã được bảo vệ. Cũng không dựng liên kết đăng nhập/khôi phục từ một hostname tùy ý do client gửi.

### 5.3. Hostname công khai phải nhất quán

Ví dụ địa chỉ công bố:

```text
https://sso.example.vn/realms/learning
```

Keycloak cần công bố issuer, endpoint và liên kết phù hợp địa chỉ đó. Nếu người dùng truy cập HTTPS nhưng callback hoặc email được tạo thành `http://keycloak-internal:8080/...`, cần sửa cấu hình hostname/proxy, không hạ chính sách realm để che lỗi.

Thử nghiệm phải bao gồm trình duyệt và các backend đổi code/token. Trình duyệt tin một CA không đảm bảo mọi backend cũng đã tin CA đó.

## 6. Chuẩn bị trước khi bật yêu cầu HTTPS mạnh hơn

Một thay đổi `sslRequired` có thể làm đăng nhập dừng hoạt động nếu HTTPS chưa sẵn sàng. Quy trình nên kiểm tra theo thứ tự:

1. Hostname công khai đã được xác định và DNS hoạt động từ các nơi cần truy cập.
2. Endpoint HTTPS phục vụ chứng chỉ đúng tên, còn hạn và chuỗi tin cậy phù hợp.
3. Reverse proxy và các nguồn được tin đã được cấu hình đúng.
4. Metadata và redirect do Keycloak tạo phù hợp URL công khai.
5. Client ứng dụng có callback HTTPS đúng môi trường.
6. Backend và các công cụ quản trị được phép có thể truy cập qua đường an toàn.
7. Đã có cách khôi phục cấu hình theo quy trình vận hành nếu thay đổi sai.

Cách khôi phục không nên là công bố một cổng quản trị không bảo vệ cho mọi nguồn. Cần một đường quản trị được kiểm soát, quyền tối thiểu và thủ tục rõ ràng.

Phải kiểm tra realm đang chọn. Thay `learning` không phải thay `master`; ngược lại, làm mất đường đăng nhập realm quản trị có thể ảnh hưởng khả năng sửa cấu hình các realm khác bằng giao diện.

## 7. Các header bảo vệ trang của realm

Nhiều thiết lập header nằm trong khu vực Security Defenses hoặc phần tương đương của realm. Các header giúp trình duyệt xử lý tài liệu an toàn hơn, nhưng không thay thế xác thực hoặc phân quyền.

| Header/nhóm | Mục đích | Điểm cần đánh giá |
|---|---|---|
| `Content-Security-Policy` | Giới hạn nguồn và hành vi nội dung theo directive | Phải phù hợp trang đăng nhập, theme và tích hợp thực tế |
| `X-Frame-Options` hoặc CSP `frame-ancestors` | Giảm việc nhúng trang trái phép và clickjacking | Kiểm tra các flow có iframe được hỗ trợ |
| `X-Content-Type-Options` | Giảm suy đoán loại nội dung sai | Cần MIME type đúng cho tài nguyên |
| `Strict-Transport-Security` | Chỉ dẫn trình duyệt ưu tiên HTTPS cho hostname theo chính sách | Có hiệu lực ở cấp host, cần kiểm soát thời hạn và phạm vi |
| `Referrer-Policy` | Giới hạn thông tin referrer gửi tiếp | Đánh giá URL và trang có thể chứa dữ liệu nhạy cảm |

Không sao chép một chuỗi header từ hệ thống khác mà chưa kiểm tra. Một chính sách quá rộng có thể không bảo vệ như mong muốn; một chính sách không phù hợp có thể làm hỏng trang đăng nhập.

### 7.1. CSP cần tương thích với nội dung thật

Một theme hoặc trang xác thực có thể dùng script, style và tài nguyên theo cơ chế riêng. Việc tự đặt `script-src 'self'` mà không hiểu nonce/hash và cách trang được tạo có thể làm mã hợp lệ không chạy.

Nên bắt đầu từ cấu hình được bản phân phối hỗ trợ, xác định nguồn nào thật sự cần và kiểm chứng từng flow. Khi thêm tài nguyên ngoài, phải xét cả sự phụ thuộc và quyền mà trình duyệt cấp cho nguồn đó.

Không mở `*`, cho phép script tùy ý hoặc bỏ toàn bộ chính sách chỉ để làm một tài nguyên tải được. Xem lỗi cụ thể trong Console và Network, rồi sửa theo nhu cầu đã xác định.

### 7.2. Chống nhúng trang và các luồng có iframe

Trang nhập mật khẩu cần được bảo vệ khỏi clickjacking. Một tích hợp có chức năng kiểm tra SSO trong iframe có thể dùng endpoint và điều kiện khác trang đăng nhập thông thường.

Không vì một luồng iframe thất bại mà cho phép mọi website nhúng mọi trang Keycloak. Cần xác định endpoint, origin và cơ chế được client/Keycloak hỗ trợ, đồng thời xét hạn chế cookie của trình duyệt.

### 7.3. HSTS có phạm vi host, không có phạm vi realm path

Giả sử hai realm cùng được công bố dưới:

```text
https://sso.example.vn/realms/a
https://sso.example.vn/realms/b
```

HSTS được trình duyệt lưu theo hostname, không chỉ theo đường dẫn `/realms/a`. Vì vậy, không thể coi một giá trị HSTS như chính sách hoàn toàn độc lập cho riêng realm A khi các realm dùng cùng host.

`includeSubDomains`, nếu dùng, mở rộng tác động đến các hostname con theo quy tắc HSTS. Thời hạn dài và các cơ chế preload cần được đánh giá ở cấp quản trị miền, không thử tùy tiện trong một realm rồi xem là thay đổi cục bộ.

HSTS chỉ có ý nghĩa theo điều kiện trình duyệt tiếp nhận chính sách qua HTTPS và các quy tắc liên quan. Nó không sửa chứng chỉ sai, không bảo vệ một backend không dùng trình duyệt và không thay thế thiết kế TLS.

### 7.4. Xác định nơi sở hữu header

Proxy cũng có thể thêm hoặc sửa security header. Nếu Keycloak và proxy cùng đặt các giá trị khác nhau, kết quả có thể khó hiểu và một số header có cách kết hợp riêng.

Cần quy định nơi sở hữu từng header rồi kiểm tra phản hồi cuối cùng mà trình duyệt nhận được. Không chỉ đọc cấu hình trong Admin Console và giả định đó là giá trị duy nhất trên đường truyền.

## 8. Chống brute force trong realm

Chức năng chống brute force xử lý các chuỗi đăng nhập sai theo chính sách cấu hình. Tùy phiên bản, có thể có lựa chọn tạm thời, tăng thời gian chờ, đặt lại bộ đếm hoặc khóa lâu dài.

Các nhóm thông số cần hiểu gồm:

- Điều kiện để bắt đầu phản ứng sau các lần thất bại.
- Khoảng chờ ban đầu và cách tăng thời gian chờ.
- Giới hạn tối đa của thời gian chờ.
- Cách xử lý những lần thử quá gần nhau.
- Thời gian hoặc điều kiện đặt lại bộ đếm.
- Phạm vi khóa và cách người quản trị khôi phục.

Không chọn giá trị chỉ để làm một màn hình thử nghiệm nhanh. Chính sách phải cân bằng chống đoán mật khẩu với nguy cơ kẻ tấn công cố tình làm người dùng hợp lệ bị khóa.

### Brute force protection không thay thế các lớp khác

Chức năng này không bao phủ mọi hình thức lạm dụng. Một hệ thống còn có thể cần giới hạn tốc độ ở ingress, kiểm soát tải, MFA và phát hiện các mẫu phân tán trên nhiều tài khoản/địa chỉ.

Không giả định rằng bật một công tắc realm sẽ giới hạn mọi endpoint quản trị, gửi email hoặc API theo cùng một cách. Cần hiểu phạm vi thực tế của cơ chế và giám sát những hành trình khác.

### Kiểm thử trong phạm vi nhỏ

Dùng một tài khoản lab riêng, một chính sách đã ghi nhận và số lần thử có kiểm soát. Tránh thử nhiều lần trên tài khoản quản trị hoặc realm đang có người dùng thật.

Khi gặp thông báo đăng nhập thất bại, người dùng cuối không nhất thiết được biết chi tiết “không có tài khoản” hay “tài khoản bị khóa”. Thông tin đủ để điều tra nên nằm trong sự kiện/log có quyền truy cập phù hợp, giảm việc lộ danh sách tài khoản.

## 9. Các chính sách đăng nhập và khôi phục cần đi cùng

Bảo vệ đường truyền chưa đủ nếu quy trình cấp hoặc khôi phục tài khoản yếu. Khi rà soát realm, cần xem các lựa chọn liên quan nhau:

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Tự đăng ký | Có cho phép đăng ký công khai không, ai kiểm soát dữ liệu và quyền ban đầu? |
| Email | Địa chỉ email có cần được xác minh, SMTP có hoạt động và liên kết có đúng hostname? |
| Quên mật khẩu | Ai có thể khởi tạo, thông điệp có làm lộ tài khoản, token có hạn dùng phù hợp không? |
| Chính sách mật khẩu | Có phù hợp rủi ro và nguồn credential đang sử dụng không? |
| MFA/credential mạnh | Flow nào yêu cầu, cách đăng ký và khôi phục có bảo đảm cùng mức tin cậy không? |
| Remember Me | Tác động đến thiết bị dùng chung và tuổi thọ phiên là gì? |
| Liên kết IdP | Điều kiện tin email, liên kết tài khoản và MFA từ nguồn ngoài là gì? |
| Phiên và token | Idle/max lifetime và tuổi thọ token có phù hợp hành trình không? |

Không bật quên mật khẩu qua email mà chưa kiểm tra SMTP và an toàn của liên kết. Cũng không coi việc bật xác minh email là bằng chứng mọi địa chỉ do IdP ngoài đưa vào đều đạt cùng tiêu chuẩn nếu mapping/chính sách tin cậy chưa được xác định.

Các thay đổi role, flow hoặc phiên có thể không tự viết lại token đã phát hành. Khi cần hiệu lực thu hồi nhanh, phải đánh giá cả cơ chế xác minh phía ứng dụng/API và chính sách token.

## 10. Thiết lập realm không thay thế bảo mật client

Một realm yêu cầu HTTPS vẫn có thể chứa một client cấu hình sai. Cần kiểm tra riêng:

- Redirect URI được phép có cụ thể và đúng môi trường không?
- Web Origins có giới hạn theo nhu cầu thật không?
- Client dùng public hay confidential theo khả năng giữ bí mật?
- Luồng được bật có đúng mục đích, có bật thừa các khả năng không dùng không?
- Authorization Code và PKCE được triển khai phù hợp với client không?
- Client secret/khóa được giữ và luân chuyển thế nào?

CORS, redirect URI và realm Require SSL trả lời những câu hỏi khác nhau. Mở `Web Origins` không hợp lệ hóa callback, còn bật HTTPS không ngăn một callback được cho phép quá rộng trở thành điểm rò rỉ kết quả đăng nhập.

Ở API, tiếp tục kiểm tra issuer, audience, thời gian và quyền tài nguyên. Security header của trang Keycloak không thay cho những kiểm tra đó.

## 11. Bài thực hành trên realm lab

### 11.1. Chuẩn bị

Dùng realm riêng, ví dụ `security-lab`, và một tài khoản người dùng thử nghiệm. Không thay đổi realm quản trị chính chỉ để quan sát lỗi.

Trước khi chuyển sang yêu cầu HTTPS mạnh hơn, môi trường phải có một đường HTTPS lab hoạt động:

```text
https://sso-lab.example.test
```

Tên trên là ví dụ; người học cần có phân giải tên và chứng chỉ phù hợp trong môi trường của mình. Nếu lab hiện chỉ có HTTP trên localhost, hãy chuẩn bị TLS/proxy trước. Không bật `all` rồi mong cấu hình đó tự tạo HTTPS.

Ghi lại:

```text
Realm đang chọn
Giá trị sslRequired hiện tại
Hostname công khai
Thành phần kết thúc TLS
Cơ chế proxy/header đang dùng
Các security header trước thay đổi
Cách khôi phục cấu hình của đúng lab
```

### 11.2. Áp dụng và kiểm chứng HTTPS

Trong Admin Console, chọn đúng realm rồi tìm trường Require SSL/HTTPS tương ứng. Áp dụng giá trị theo mục tiêu lab sau khi các điều kiện chuẩn bị đã đạt.

Thực hiện một luồng đăng nhập hợp lệ qua HTTPS, chẳng hạn mở Account Console của realm. Quan sát authorization request và việc trở về client.

Sau đó kiểm tra hành vi HTTP theo mô hình lab:

- Nếu proxy redirect HTTP, ghi nhận phản hồi của proxy và URL cuối cùng.
- Nếu HTTP bị chặn ở ingress, ghi nhận việc không đến được thao tác xác thực.
- Nếu đang kiểm tra chính sách realm trên một đường lab được kiểm soát, quan sát thao tác xác thực bị xử lý thế nào khi ngữ cảnh không đáp ứng HTTPS.

Không chỉ thử trang metadata hoặc tài nguyên tĩnh rồi suy ra toàn bộ chính sách đăng nhập. Không mở đường nội bộ ra ngoài để tạo phép thử trên hệ thống thật.

### 11.3. Kiểm tra header trình duyệt

Mở DevTools, giữ log qua điều hướng và xem phản hồi của các trang đăng nhập thực tế. Ghi lại các security header cuối cùng.

Kiểm tra:

1. Giá trị có đúng nơi sở hữu đã thống nhất không?
2. Có giá trị trùng hoặc mâu thuẫn do proxy thêm không?
3. Console có báo CSP chặn tài nguyên cần thiết không?
4. Đăng nhập, MFA, required action và logout có còn hoạt động không?
5. Callback và liên kết email có đúng hostname/scheme không?

Không đưa cookie, mật khẩu, authorization code hoặc token vào ảnh chụp/log chia sẻ.

### 11.4. Kiểm thử chống brute force có giới hạn

Trên tài khoản lab riêng, chọn một cấu hình thử đã biết và thực hiện số lần đăng nhập sai tối thiểu cần để quan sát phản ứng. Xem sự kiện ở phía quản trị rồi xác nhận cách tài khoản hoạt động sau khoảng chờ hoặc thao tác khôi phục đã định.

Không dùng số lần thử lớn hoặc tự động bắn yêu cầu. Mục tiêu của bài là hiểu chính sách và bằng chứng, không gây tải lên hệ thống.

## 12. Chẩn đoán theo triệu chứng

| Triệu chứng | Điểm cần kiểm tra |
|---|---|
| Báo cần HTTPS sau khi đổi realm | Đường truy cập thật, TLS đã có chưa, ngữ cảnh scheme sau proxy |
| Trình duyệt mở được nhưng backend đổi code lỗi TLS | Trust store/CA, hostname, chuỗi chứng chỉ và thời gian của backend |
| Redirect chuyển sang HTTP hoặc hostname nội bộ | Hostname công khai và cấu hình proxy/header |
| HTTP vẫn được dùng ở một đường không mong muốn | Ingress/listener, listener nội bộ bị lộ và chính sách realm trên đúng thao tác |
| Trang đăng nhập trắng hoặc script không chạy | CSP, theme, MIME type và header bị proxy sửa |
| Iframe SSO không hoạt động | Endpoint/cơ chế được hỗ trợ, frame policy, SameSite và giới hạn cookie của trình duyệt |
| HSTS ảnh hưởng realm khác cùng host | Phạm vi host của HSTS và nơi thiết lập header |
| Người dùng hợp lệ không đăng nhập được sau các lần sai | Brute force policy, bộ đếm, trạng thái khóa và sự kiện xác thực |
| Khôi phục mật khẩu không hoàn tất | SMTP, hostname liên kết, hạn dùng và required action |

Không giải quyết lỗi bằng cách đồng thời hạ `sslRequired`, mở CORS, bỏ CSP và giảm MFA. Cần xác định lớp gây lỗi rồi sửa đúng cấu hình, vì mỗi cơ chế bảo vệ một ranh giới khác nhau.

## 13. Thay đổi có kiểm soát và phạm vi ảnh hưởng

Một thay đổi bảo mật realm nên có người sở hữu, lý do và tiêu chí kiểm chứng. Với hệ thống nhiều realm, cần xác định đâu là chính sách riêng và đâu là phần dùng chung ở proxy/hostname.

Ví dụ:

| Thay đổi | Phạm vi cần đánh giá |
|---|---|
| `sslRequired` của một realm | Flow xác thực và tích hợp của realm đó, ngữ cảnh proxy liên quan |
| Chứng chỉ của hostname chung | Mọi realm và client gọi qua hostname đó |
| HSTS trên hostname chung | Trình duyệt truy cập hostname và có thể cả các miền con theo chính sách |
| CSP/theme của một realm | Các trang và flow dùng cấu hình đó |
| Chính sách brute force | Người dùng và hoạt động xác thực thuộc phạm vi cơ chế |
| Cấu hình proxy tin cậy | Mọi yêu cầu qua listener/đường triển khai bị tác động |

Trước thay đổi, lưu cấu hình cần thiết theo quy trình an toàn; không tạo một bản export chứa bí mật rồi chia sẻ như tài liệu thông thường. Sau thay đổi, kiểm chứng đăng nhập, MFA, callback, token, khôi phục và quản trị theo phạm vi liên quan.

Khả năng quay lại phải được chuẩn bị theo đúng lớp. Sửa realm không hoàn tác chứng chỉ ở proxy; đổi header ở proxy không sửa một flow xác thực đã bị cấu hình sai. Nếu có sự cố, sử dụng đường quản trị đã kiểm soát và ghi lại thay đổi khắc phục.

## 14. Tiêu chí hoàn thành cấu hình

Một realm đáp ứng mục tiêu bảo mật khi có thể chứng minh:

- Đường HTTPS hoạt động với hostname và chuỗi tin cậy đúng.
- Chính sách Require SSL phù hợp, không dựa vào header giả mạo hoặc giả định sai về proxy.
- URL công bố, callback và liên kết hành động dùng địa chỉ dự kiến.
- Các security header cuối cùng có chủ sở hữu rõ và tương thích với flow hợp lệ.
- Chống brute force, đăng ký, khôi phục và MFA được chọn theo rủi ro, có cách quan sát và vận hành.
- Client và API vẫn thực hiện các kiểm tra thuộc trách nhiệm của mình.
- Thay đổi có thể được kiểm chứng và khôi phục mà không mở một đường truy cập thiếu bảo vệ.

Require SSL là một thành phần của kiến trúc bảo mật realm. Khi kết hợp đúng với TLS, proxy, header trình duyệt và chính sách tài khoản, nó giúp Keycloak duy trì một ranh giới xác thực đáng tin cậy cho các ứng dụng dùng chung nền tảng danh tính.