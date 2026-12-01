# Chuẩn bị tên miền thử nghiệm, trình duyệt và công cụ HTTP

Một môi trường thực hành Keycloak dễ kiểm chứng cần những địa chỉ ổn định, trình duyệt có trạng thái kiểm soát được và công cụ HTTP giúp quan sát phản hồi ngoài giao diện. Nếu mỗi lần thử lại dùng một hostname khác, lỗi issuer, redirect URI hoặc cookie có thể bị nhầm thành lỗi cấu hình xác thực.

Bài học này chuẩn bị lớp nền trước khi chạy các bài cấu hình realm và client. Kết quả cần đạt là một bộ tên miền thử nghiệm có quy ước rõ ràng, kế hoạch HTTPS phù hợp, một hồ sơ trình duyệt riêng và khả năng kiểm tra lần lượt phân giải tên, kết nối, TLS và HTTP. Các thao tác áp dụng cho hệ thống tích hợp Keycloak nói chung, không phụ thuộc ngôn ngữ lập trình.

## 1. Chốt sơ đồ địa chỉ trước khi tạo client

Giả sử tất cả thành phần của lab chạy trên máy cá nhân. Ta chọn ba tên miền dưới `.test` và dùng các cổng cao để dễ tách dịch vụ:

| Thành phần | URL bên ngoài mà người học sẽ dùng | Vai trò |
| --- | --- | --- |
| Keycloak | `https://id.auth-lab.test:8443` | Đăng nhập, endpoint OIDC và giao diện quản trị lab |
| Ứng dụng thử nghiệm | `https://app.auth-lab.test:3443` | Khởi tạo đăng nhập, nhận callback |
| API thử nghiệm | `https://api.auth-lab.test:9443` | Nhận access token và trả tài nguyên |

Tên `.test` dành cho thử nghiệm, tránh dùng tên miền của một tổ chức khác. Các tên trong bảng không tự có dịch vụ phía sau; chúng cần được ánh xạ và cần có tiến trình lắng nghe ở đúng địa chỉ, cổng.

Realm của ví dụ sau này là `lab`, do đó issuer dự kiến có dạng:

```text
https://id.auth-lab.test:8443/realms/lab
```

Một redirect URI của ứng dụng có thể là:

```text
https://app.auth-lab.test:3443/callback
```

Các giá trị này là hợp đồng của lab. Khi cấu hình Keycloak, ứng dụng và API, cần dùng nhất quán hostname, scheme, cổng và đường dẫn thực tế.

### 1.1. URL, origin và issuer khác nhau thế nào?

- **URL** xác định một địa chỉ đầy đủ, có thể gồm đường dẫn và query.
- **Origin** gồm scheme, hostname và cổng; nó không chứa đường dẫn.
- **Issuer** là định danh của bên phát hành token; API phải so khớp theo giá trị được tin cậy và metadata thực tế.

Ví dụ, origin của ứng dụng là `https://app.auth-lab.test:3443`, còn redirect URI chứa thêm `/callback`. Khai báo một origin không thay thế đăng ký redirect URI, và cho phép CORS không làm một redirect URI bất kỳ trở nên hợp lệ.

Các địa chỉ sau không nên được dùng thay thế tùy tiện trong cùng một lab:

```text
http://localhost:8080
http://127.0.0.1:8080
https://id.auth-lab.test:8443
```

Chúng khác hostname, scheme hoặc cổng. Sự khác biệt có thể tác động đến issuer, origin, cookie, chứng chỉ và redirect URI.

## 2. Ánh xạ tên miền về máy lab

Với một máy cá nhân, có thể thêm các bản ghi sau vào file `hosts`:

```text
127.0.0.1 id.auth-lab.test
127.0.0.1 app.auth-lab.test
127.0.0.1 api.auth-lab.test
```

Các vị trí thông dụng:

| Hệ điều hành | File cần chỉnh |
| --- | --- |
| Windows | `C:\Windows\System32\drivers\etc\hosts` |
| Linux hoặc macOS | `/etc/hosts` |

Việc ghi file hệ thống thường cần quyền quản trị của máy. Chỉ thêm hoặc điều chỉnh các dòng thuộc lab và giữ lại nội dung khác. Không lưu file thành `hosts.txt`.

`127.0.0.1` luôn trỏ về chính máy đang thực hiện kết nối. Nếu lab chạy trên máy chủ khác, các dòng phải dùng IP có thể tiếp cận của máy chủ đó, đồng thời phải điều chỉnh chính sách mạng cho phạm vi người học.

Chỉ thêm ánh xạ IPv6 `::1` nếu dịch vụ thực sự lắng nghe trên IPv6 loopback. Thêm tên vào cả IPv4 lẫn IPv6 trong khi tiến trình chỉ hỗ trợ một phía có thể tạo lỗi kết nối khó đọc.

### 2.1. Kiểm tra bằng bộ phân giải của hệ điều hành

Trên PowerShell, có thể kiểm tra:

```powershell
[System.Net.Dns]::GetHostAddresses('id.auth-lab.test')
```

Kết quả trong mô hình một máy phải chứa `127.0.0.1` theo bản ghi đã đặt. Trên Linux, một công cụ phù hợp là:

```bash
getent hosts id.auth-lab.test
```

Các công cụ truy vấn DNS trực tiếp có thể không phản ánh file `hosts` theo cách ứng dụng sử dụng bộ phân giải hệ điều hành. Vì vậy, kết quả không có bản ghi từ một lệnh hỏi DNS công cộng chưa đủ để kết luận trình duyệt không phân giải được tên lab.

Nếu vừa sửa `hosts` mà ứng dụng vẫn dùng địa chỉ cũ, xem xét cache của hệ điều hành, trình duyệt và proxy đang sử dụng. Đóng kết nối cũ hoặc khởi động lại hồ sơ trình duyệt có thể cần thiết, tùy môi trường.

### 2.2. Cẩn thận với container và máy ảo

File `hosts` trên máy cá nhân chỉ tác động đến môi trường sử dụng file đó. Nó không tự cập nhật container, máy ảo hoặc một thiết bị khác.

```mermaid
flowchart LR
    B[Trình duyệt trên máy cá nhân]
    H[Phân giải tên trên máy cá nhân]
    P[Proxy / dịch vụ được xuất bản tại loopback]
    K[Keycloak trong container hoặc tiến trình]
    A[Ứng dụng trong container khác]
    B --> H
    H --> P
    P --> K
    A -->|Cần đường mạng và phân giải tên riêng| K
```

Trong container, `localhost` là chính container đó. Ứng dụng backend chạy trong một container không thể dùng `localhost` để mặc định truy cập Keycloak ở container khác.

Đồng thời, issuer công khai vẫn phải nhất quán. Nếu trình duyệt thấy issuer là `https://id.auth-lab.test:8443/realms/lab`, backend không nên tự thay nó bằng một issuer mang tên dịch vụ nội bộ chỉ để kết nối thuận tiện. Cần thiết kế phân giải tên và đường truy cập phù hợp, hoặc cấu hình cơ chế truy cập backend được hỗ trợ mà vẫn giữ hợp đồng issuer đúng.

## 3. Chuẩn bị HTTPS cho tên miền thử nghiệm

HTTPS giúp thực hành các hành vi gần môi trường thật hơn: cookie bảo mật, kiểm tra chứng chỉ, chuyển hướng và những tính năng của trình duyệt yêu cầu secure context.

Tên `.test` trỏ về loopback không khiến HTTP trên tên đó tự được trình duyệt coi như HTTPS. Ngoại lệ secure context dành cho một số địa chỉ như `localhost` không nên được suy rộng tùy tiện sang mọi hostname tự đặt.

Một lựa chọn phù hợp cho máy cá nhân là tạo chứng chỉ do một CA cục bộ được tin cậy ký. Chứng chỉ phải có Subject Alternative Name chứa các hostname thực tế; cổng không phải một phần của tên trong chứng chỉ.

### 3.1. Ví dụ tạo chứng chỉ bằng công cụ CA cục bộ

Nếu đã có `mkcert` trong môi trường, một chuỗi lệnh minh họa là:

```text
mkcert -install
mkcert -cert-file auth-lab.pem -key-file auth-lab-key.pem id.auth-lab.test app.auth-lab.test api.auth-lab.test
```

Lệnh đầu đăng ký CA cục bộ vào các kho tin cậy được công cụ và hệ điều hành hỗ trợ; quá trình này có thể yêu cầu quyền quản trị. Lệnh sau tạo một chứng chỉ dùng cho các tên đã liệt kê cùng khóa riêng của chứng chỉ đó.

Có thể dùng một công cụ hoặc CA nội bộ khác nếu môi trường đã có quy trình tương đương. Điều kiện cần kiểm chứng vẫn là hostname khớp, chuỗi tin cậy hợp lệ và tiến trình HTTPS sử dụng đúng chứng chỉ.

Các file có vai trò khác nhau:

- `auth-lab.pem`: chứng chỉ phía server.
- `auth-lab-key.pem`: khóa riêng phía server, cần bảo vệ và không đưa vào kho mã nguồn công khai.
- Chứng chỉ CA gốc: dùng để thiết lập tin cậy cho client.
- Khóa riêng CA gốc: có khả năng ký chứng chỉ mới, cần bảo vệ chặt hơn và không phân phối cho các client.

Một nhóm học viên không cần trao đổi khóa riêng CA gốc để tin cùng môi trường. Việc tin một CA là quyết định có tác động đến thiết bị, nên dùng CA dành riêng cho lab và phạm vi được kiểm soát.

### 3.2. Nơi kết thúc TLS

Có hai cách thường gặp:

1. Mỗi dịch vụ tự phục vụ HTTPS trên cổng đã chọn.
2. Một reverse proxy phục vụ HTTPS rồi chuyển tiếp đến dịch vụ lab ở phía sau.

Cách nào cũng cần làm cho URL bên ngoài trong bảng địa chỉ hoạt động đúng. Với reverse proxy, việc cấu hình hostname và header chuyển tiếp của Keycloak phải phù hợp để URL và issuer được tạo ra không trỏ về địa chỉ nội bộ.

Bài này chuẩn bị tên, chứng chỉ và công cụ. Khi các dịch vụ được khởi động ở các bài tiếp theo, người học gắn chứng chỉ vào đúng listener hoặc proxy và kiểm tra lại toàn bộ đường đi.

### 3.3. Kiểm tra kho tin cậy của từng client

Trình duyệt và công cụ HTTP không nhất thiết dùng cùng một kho CA. Một trình duyệt có thể chấp nhận chứng chỉ trong khi một bản `curl` báo lỗi, hoặc ngược lại.

Sau khi thiết lập CA:

- Kiểm tra tên xuất hiện trong chứng chỉ có đúng hostname đang truy cập không.
- Kiểm tra thời gian hệ thống và thời hạn chứng chỉ.
- Xác nhận trình duyệt hoặc thư viện HTTP đã tin CA tương ứng.
- Khởi động lại ứng dụng cần thiết nếu nó chỉ nạp kho tin cậy khi khởi chạy.

Không dùng việc bỏ qua kiểm tra chứng chỉ làm cấu hình chuẩn của lab. Nếu chỉ tắt xác minh, người học sẽ không phát hiện được sai hostname hoặc chuỗi tin cậy vốn có thể gây lỗi khi tích hợp thật.

## 4. Chuẩn bị hồ sơ trình duyệt riêng

Tạo một hồ sơ trình duyệt dành riêng cho lab giúp phân biệt phiên của người dùng với phiên quản trị và tránh cookie từ các thử nghiệm trước.

Một cách tổ chức đơn giản:

| Hồ sơ hoặc phiên | Mục đích |
| --- | --- |
| `Keycloak Lab Admin` | Thao tác quản trị realm và client |
| `Keycloak Lab User` | Kiểm tra đăng nhập của người dùng ứng dụng |
| Phiên riêng tư hoặc hồ sơ thứ ba | Kiểm tra người dùng khác, lần đăng nhập mới hoặc hành vi không có phiên |

Tên hồ sơ chỉ là quy ước quản lý. Hồ sơ riêng tư thường vẫn áp dụng chính sách TLS, proxy và một số thiết lập của trình duyệt; nó không phải cơ chế bỏ qua kiểm tra bảo mật.

### 4.1. Các công cụ cần dùng trong Developer Tools

Mở Developer Tools và làm quen với:

- **Network:** quan sát request, mã HTTP, redirect và endpoint được gọi.
- **Application hoặc Storage:** kiểm tra cookie và dữ liệu lưu trong origin của lab.
- **Console:** xem lỗi JavaScript, CORS hoặc secure context.
- **Security hoặc thông tin chứng chỉ:** xem trạng thái HTTPS và tên chứng chỉ.

Trong tab Network, bật giữ lại bản ghi qua chuyển trang khi cần quan sát chuỗi redirect. Tên tùy chọn thường tương tự `Preserve log`, tùy trình duyệt.

Cần phân biệt các dạng lỗi:

```text
Không phân giải được tên
    -> Chưa đi tới bước kết nối dịch vụ

Kết nối bị từ chối hoặc hết thời gian
    -> Kiểm tra listener, cổng, firewall và đường mạng

Lỗi chứng chỉ
    -> Kết nối đã tới TLS nhưng chưa thiết lập tin cậy đúng

HTTP 404, 401 hoặc 403
    -> Đã nhận phản hồi HTTP; cần xem endpoint và chính sách

CORS trong trình duyệt
    -> Cần xem origin và phản hồi preflight hoặc request liên quan
```

Một lỗi CORS không chứng minh server ngừng hoạt động. Một lệnh HTTP ngoài trình duyệt có thể giúp tách lỗi trình duyệt khỏi lỗi kết nối hoặc endpoint.

### 4.2. Quản lý trạng thái giữa các lần thử

Khi muốn kiểm tra một lần đăng nhập mới, hãy xác định rõ cần xóa trạng thái ở đâu: ứng dụng, cookie Keycloak hay cả phiên phía server. Xóa local storage của ứng dụng không tự kết thúc mọi phiên SSO tại Keycloak.

Khi muốn quan sát SSO, giữ trạng thái theo chủ đích. Khi muốn kiểm tra người dùng khác, dùng hồ sơ riêng thay vì sửa qua lại một phiên đang đăng nhập mà không ghi nhận.

Các file HAR, ảnh chụp Network và lệnh `Copy as cURL` có thể chứa cookie, authorization code, token hoặc header nhạy cảm. Trước khi chia sẻ, phải loại bỏ các giá trị này. Không dán token lab lên một website bên ngoài chỉ để giải mã.

## 5. Chuẩn bị công cụ HTTP

Một công cụ dòng lệnh như `curl` đủ để kiểm tra nhiều lớp giao tiếp. Nếu thích giao diện đồ họa, có thể dùng một HTTP client tương đương, miễn nó cho phép kiểm soát method, URL, header, body, TLS và redirect.

Trên Windows PowerShell, gọi `curl.exe` để chỉ rõ chương trình cURL, tránh nhầm với alias của môi trường. Kiểm tra khả năng chạy:

```powershell
curl.exe --version
```

Trên hệ điều hành khác:

```bash
curl --version
```

Thông tin phiên bản giúp nhận biết bản công cụ và thư viện TLS đang sử dụng. Không cần đưa đầu ra này vào log có token.

### 5.1. Một request kiểm tra có giới hạn thời gian

Sau khi Keycloak được khởi động và realm `lab` đã tồn tại, có thể dùng:

```powershell
curl.exe --connect-timeout 3 --max-time 10 --include "https://id.auth-lab.test:8443/realms/lab/.well-known/openid-configuration"
```

Ý nghĩa:

- `--connect-timeout 3` giới hạn thời gian thiết lập kết nối.
- `--max-time 10` giới hạn tổng thời gian của thao tác.
- `--include` hiển thị header phản hồi cùng body.

Trong bài chuẩn bị, nếu chưa có tiến trình chạy thì lỗi kết nối là kết quả có thể dự kiến. Không đánh dấu endpoint đạt chỉ vì tên đã phân giải đúng; cần thực hiện lại khi dịch vụ sẵn sàng.

### 5.2. Chỉ định CA cho công cụ HTTP

Nếu bản cURL chưa tin CA cục bộ qua kho của nó, có thể chỉ định chứng chỉ CA công khai:

```powershell
curl.exe --cacert "<THU_MUC_CA>\rootCA.pem" --connect-timeout 3 --max-time 10 --include "https://id.auth-lab.test:8443/realms/lab/.well-known/openid-configuration"
```

Thay `<THU_MUC_CA>` bằng thư mục thực tế. Với `mkcert`, lệnh sau cho biết thư mục CA:

```text
mkcert -CAROOT
```

Tham số `--cacert` cần chứng chỉ CA, không phải khóa riêng CA. Không sao chép khóa riêng CA vào thư mục ứng dụng chỉ để công cụ HTTP xác minh được server.

### 5.3. Kiểm tra một ánh xạ tên tạm thời

Có thể dùng `--resolve` để kiểm tra một hostname với IP cụ thể mà không sửa thêm file `hosts`:

```powershell
curl.exe --resolve "id.auth-lab.test:8443:127.0.0.1" --connect-timeout 3 --max-time 10 --include "https://id.auth-lab.test:8443/realms/lab/.well-known/openid-configuration"
```

URL vẫn dùng hostname cần kiểm tra, nên tên server trong TLS và kiểm tra chứng chỉ vẫn liên quan đến `id.auth-lab.test`. Đây là cách khác với đổi URL thành `https://127.0.0.1:8443`, vốn có thể tạo lỗi tên chứng chỉ và thay đổi thông tin host.

`--resolve` chỉ tác động đến lệnh đó. Trình duyệt và các tiến trình khác vẫn cần cơ chế phân giải tên riêng.

### 5.4. Quan sát redirect trước khi tự động đi theo

Khi kiểm tra đăng nhập, nên xem phản hồi chuyển hướng và header `Location` để biết request đi tới đâu. Chỉ bật tự động theo redirect khi đã hiểu chuỗi đích và cách công cụ chuyển tiếp credential.

Một HTTP client không mặc nhiên tái hiện đầy đủ JavaScript, cookie và trải nghiệm tương tác của trình duyệt. Việc tải được trang đăng nhập bằng cURL không đồng nghĩa đã hoàn tất luồng OIDC, MFA hoặc SSO.

## 6. Chuẩn bị workspace của HTTP client

Một workspace lab có thể chứa các biến sau:

```text
identity_base = https://id.auth-lab.test:8443
realm = lab
issuer = https://id.auth-lab.test:8443/realms/lab
app_origin = https://app.auth-lab.test:3443
redirect_uri = https://app.auth-lab.test:3443/callback
api_base = https://api.auth-lab.test:9443
```

Đây là các biến mô tả địa chỉ, chưa có credential. Với công cụ có tính năng environment hoặc collection, tách giá trị địa chỉ khỏi token và secret.

Khi các bài sau cần client secret hoặc token:

- Lưu chúng trong vùng riêng tư hoặc cơ chế secret của công cụ nếu có.
- Không đưa chúng vào bản export chia sẻ cho lớp học hoặc kho mã nguồn.
- Không đồng bộ sang tài khoản hoặc không gian làm việc ngoài phạm vi được phép.
- Dùng dữ liệu người dùng giả và credential dành riêng cho lab.

Nếu dùng chức năng OAuth tích hợp trong một HTTP client, redirect URI mà công cụ sử dụng phải được xem là một lựa chọn client riêng. Không thêm wildcard redirect rộng chỉ để làm cho công cụ hết báo lỗi.

## 7. Kiểm tra theo thứ tự DNS, TCP, TLS, HTTP và giao thức

Khi có lỗi, đi theo thứ tự giúp giảm việc sửa nhầm cấu hình.

| Lớp | Câu hỏi cần trả lời | Ví dụ bằng chứng |
| --- | --- | --- |
| Phân giải tên | Hostname có trỏ đến IP đúng trong môi trường đang gọi không? | Kết quả bộ phân giải hệ điều hành hoặc ánh xạ `--resolve` |
| Kết nối | Có tiến trình nhận kết nối tại IP và cổng không? | Kết nối thành công hoặc lỗi refused/timeout |
| TLS | Tên và chuỗi chứng chỉ có hợp lệ không? | Công cụ không báo lỗi chứng chỉ; SAN khớp hostname |
| HTTP | Route có tồn tại và phản hồi gì? | Status, header và body |
| OIDC/SAML | Metadata và thông điệp có đúng hợp đồng không? | Issuer, endpoint, redirect URI và kết quả kiểm tra luồng |

Ví dụ, nhận HTTP `404` ở discovery có thể do realm `lab` chưa được tạo hoặc đường dẫn sai. Nó khác với lỗi tên không phân giải được. Nhận một trang HTML của proxy thay vì JSON cũng chưa chứng minh Keycloak discovery hoạt động.

Khi realm đã sẵn sàng, một phép kiểm tra discovery thành công cần xem cả nội dung:

```text
issuer trả về đúng URL đã chọn
các endpoint dùng hostname và scheme dự kiến
jwks_uri trỏ đến endpoint khóa công khai của realm
không có địa chỉ container hoặc cổng nội bộ lọt ra ngoài dự kiến
```

Không chỉ tìm mã `200`, vì một proxy có thể trả trang mặc định với cùng mã đó.

## 8. Những vấn đề thường gặp trong lab

### Tên phân giải đúng nhưng kết nối bị từ chối

Kiểm tra tiến trình đã chạy chưa, cổng có đúng không và listener có bind vào địa chỉ phù hợp không. Nếu dịch vụ nằm trong container, kiểm tra cổng có được xuất bản về máy host như dự kiến.

### Trình duyệt vào được nhưng công cụ HTTP lỗi chứng chỉ

So sánh kho CA và cấu hình proxy của hai client. Dùng đúng chứng chỉ CA công khai cho công cụ HTTP khi cần. Không kết luận server phải đổi chứng chỉ chỉ từ việc hai chương trình có kho tin cậy khác nhau.

### HTTP client hoạt động nhưng trình duyệt báo CORS

Kiểm tra origin đầy đủ của ứng dụng, bao gồm cổng. Xem request nào bị chặn, có preflight hay không và phản hồi của endpoint tương ứng. HTTP client ngoài trình duyệt thường không thực thi chính sách CORS giống trình duyệt.

### Callback về `localhost` dù mở bằng tên miền lab

Kiểm tra URL ứng dụng, redirect URI gửi trong authorization request và cấu hình hostname hoặc proxy. Một giá trị cũ trong environment có thể khiến ứng dụng trộn hai bộ địa chỉ.

### Backend không truy cập được discovery

Xác định backend chạy trên máy host, container hay máy ảo. Kiểm tra phân giải tên và đường mạng ngay trong môi trường đó. Kết quả truy cập từ trình duyệt trên máy cá nhân không đại diện cho kết nối của container.

### Nhầm trạng thái đăng nhập giữa người dùng và quản trị

Sử dụng các hồ sơ đã chuẩn bị và ghi rõ hồ sơ nào cho vai trò nào. Trước mỗi thử nghiệm, xác định muốn dùng lại SSO hay bắt đầu phiên mới.

### Lab đi qua proxy doanh nghiệp ngoài dự kiến

Kiểm tra cấu hình proxy của hệ điều hành, trình duyệt và biến môi trường của công cụ HTTP. Nếu cần bỏ qua proxy cho hostname lab, áp dụng ngoại lệ đúng phạm vi và theo chính sách môi trường. Không tắt toàn bộ cơ chế mạng của thiết bị để xử lý một tên thử nghiệm.

## 9. Tiêu chí hoàn thành chuẩn bị

Ở thời điểm chưa triển khai dịch vụ, người học cần có:

- Bảng địa chỉ thống nhất cho Keycloak, ứng dụng và API.
- Cách phân giải ba hostname trong từng môi trường sẽ thực hiện request.
- Chứng chỉ và kế hoạch tin cậy CA cho các client sử dụng HTTPS.
- Hồ sơ trình duyệt riêng cho quản trị và người dùng.
- Công cụ HTTP chạy được và các biến môi trường địa chỉ đã được đặt.
- Hiểu rõ dịch vụ nào chưa chạy, để không nhầm lỗi kết nối với lỗi xác thực.

Sau khi triển khai Keycloak và tạo realm ở các bài tiếp theo, hoàn tất xác nhận:

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Trình duyệt truy cập Keycloak | HTTPS hợp lệ, hostname đúng |
| HTTP client truy cập discovery | Nhận JSON của đúng realm |
| Issuer | Khớp URL đã thống nhất |
| Endpoint trong metadata | Không rò địa chỉ nội bộ ngoài thiết kế |
| Redirect của ứng dụng | Trở về URI đã đăng ký chính xác |
| Trạng thái trình duyệt | Phân biệt được phiên quản trị với phiên người dùng |
| Dữ liệu chia sẻ | Không chứa password, secret, cookie hoặc token thực |

Một môi trường lab ổn định giúp mỗi lỗi có ngữ cảnh rõ ràng. Khi tên miền, HTTPS, trình duyệt và công cụ HTTP được chuẩn bị nhất quán, người học có thể tập trung quan sát cách Keycloak cấp token, quản lý phiên và bảo vệ tài nguyên thay vì liên tục thay đổi địa chỉ để thử cho đến khi hoạt động.