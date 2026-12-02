# Cấu hình SMTP và kiểm tra gửi email

Keycloak cần gửi email cho những hành trình như xác minh địa chỉ và khôi phục mật khẩu. Một cấu hình SMTP sai có thể khiến người dùng đăng nhập được nhưng không hoàn tất đăng ký hoặc không phục hồi được tài khoản khi cần.

Bài học thuộc chương **Quản lý realm**, hướng dẫn cấu hình email theo từng realm, thử gửi bằng hộp thư sandbox và phân biệt các mức kiểm chứng từ kết nối SMTP đến hoàn tất một hành động tài khoản. Nội dung áp dụng cho hệ thống danh tính dùng chung, độc lập với ngôn ngữ hay framework của ứng dụng tích hợp.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Xác định đúng SMTP host, port, cơ chế mã hóa và xác thực.
- Phân biệt địa chỉ From, Reply-To và envelope sender.
- Cấu hình SMTP trong đúng realm và kiểm tra gửi thử.
- Tìm đúng người nhận của phép thử, không nhầm với một user bất kỳ.
- Kiểm chứng email xác minh hoặc đặt lại mật khẩu bằng tài khoản tổng hợp.
- Khoanh vùng lỗi mạng, TLS, credential, chính sách relay và URL trong email.
- Bảo vệ password SMTP và link hành động khi ghi log hoặc chia sẻ kết quả.

Ví dụ chính dùng realm `acme-mail-lab` và SMTP sandbox. Không gửi mail đến người nhận thật ngoài phạm vi thử nghiệm đã thống nhất.

## 2. Đường đi của một email Keycloak

```mermaid
sequenceDiagram
    participant U as Người dùng / quản trị viên
    participant K as Keycloak realm
    participant S as SMTP server / relay
    participant M as Hộp thư hoặc sandbox
    U->>K: Yêu cầu hành động cần email
    K->>K: Xác định người nhận và dựng nội dung
    K->>S: Kết nối, TLS và AUTH theo cấu hình
    K->>S: Gửi envelope và nội dung thông điệp
    S-->>K: Chấp nhận hoặc từ chối qua SMTP
    S->>M: Lưu trong sandbox hoặc xử lý phát thư
    U->>M: Mở thư
    U->>K: Mở link hành động
    K->>K: Kiểm tra link và điều kiện hành động
```

Có ít nhất bốn mức thành công khác nhau:

1. Keycloak kết nối và xác thực được với SMTP server.
2. SMTP server chấp nhận thông điệp.
3. Thông điệp xuất hiện ở hộp thư mong đợi.
4. Link và hành động trong thư hoạt động đúng.

Không gộp bốn mức thành một câu “email hoạt động”. Relay chấp nhận thư chưa bảo đảm thư đã vào Inbox; thư nhìn đúng chưa bảo đảm URL trở về đúng realm.

Keycloak dùng SMTP được cấu hình ở realm để phục vụ các email như xác minh địa chỉ hoặc quên mật khẩu. [Hướng dẫn cấu hình email cho realm](https://www.keycloak.org/docs/latest/server_admin/#_email).

## 3. SMTP được cấu hình theo realm

Trong Admin Console, chọn realm cần cấu hình rồi vào **Realm settings → Email** theo giao diện phiên bản đang dùng.

```text
Realm acme-mail-lab → cấu hình SMTP của acme-mail-lab
Realm partners     → cấu hình SMTP của partners
```

Không cho rằng cấu hình trong `master` sẽ tự động áp dụng cho mọi realm khác. Cùng một SMTP relay có thể được nhiều realm sử dụng, nhưng việc quản lý giá trị và quyền truy cập ở từng realm vẫn cần được xác định.

Với nhiều tenant, cần quy định:

- Realm dùng sender và credential riêng hay chia sẻ relay.
- Ai được thay SMTP host hoặc địa chỉ người gửi.
- Giới hạn gửi và khả năng quan sát theo realm.
- Quy trình thay secret mà không làm hỏng các bên dùng chung.

Người có quyền đổi SMTP có thể ảnh hưởng đường nhận email hành động của người dùng. Cấp quyền và truy vết thay đổi tương xứng với tác động đó.

## 4. Hiểu các trường trước khi điền

### 4.1. Danh tính người gửi

| Trường | Mục đích | Ví dụ lab |
|---|---|---|
| From | Địa chỉ hiển thị trong header người gửi | `no-reply@example.test` |
| From display name | Tên dễ đọc đi kèm From | `Acme Identity Lab` |
| Reply to | Địa chỉ nhận khi người dùng trả lời nếu được đặt | `support@example.test` |
| Reply to display name | Tên hiển thị cho địa chỉ trả lời | `Acme Lab Support` |
| Envelope from | Địa chỉ envelope phục vụ xử lý bounce theo cấu hình | Để trống nếu lab không cần |

From và SMTP username không phải lúc nào cũng là cùng một địa chỉ. Relay thật có thể chỉ cho credential gửi với sender đã được xác minh hoặc nằm trong phạm vi được phép.

Reply-To điều khiển nơi thư trả lời được gửi đến, không cấp quyền gửi thư thay địa chỉ đó. Envelope sender thuộc lớp vận chuyển và có thể chịu quy tắc của nhà cung cấp; không dùng nó như một cách bỏ qua chính sách From.

Tài liệu Keycloak mô tả các trường người gửi và địa chỉ envelope trong phần cấu hình email. [Các trường email của realm](https://www.keycloak.org/docs/latest/server_admin/#_email).

### 4.2. Kết nối và xác thực

| Thông tin | Cần lấy từ đâu? | Lỗi dễ gặp |
|---|---|---|
| Host | Cấu hình SMTP server/relay | Dùng URL có `https://` thay hostname |
| Port | Hướng dẫn của server đang dùng | Chọn theo trí nhớ thay vì cơ chế thật |
| TLS mode | Cơ chế server hỗ trợ và yêu cầu | Nhầm implicit TLS với STARTTLS |
| Authentication | Chính sách relay | Tắt AUTH trên relay bắt buộc xác thực |
| Username | Credential SMTP đã cấp | Nhầm với user Keycloak hoặc địa chỉ From |
| Password/credential tương ứng | Kho secret hoặc quy trình cấp phát | Dùng lại password quản trị Keycloak |

Host thường là hostname như `smtp.example.com` hoặc tên dịch vụ nội bộ; trường này không phải URL giao diện web của dịch vụ email.

Nếu provider yêu cầu cơ chế xác thực khác với password cơ bản, kiểm tra khả năng hỗ trợ của phiên bản Keycloak và chính sách provider. Không giả định mọi tài khoản email đều được phép dùng password đăng nhập web cho SMTP.

## 5. Chọn đúng TLS mode

Hai cơ chế cần phân biệt:

| Cơ chế | Khi bắt đầu mã hóa | Cổng thường gặp, không phải quy tắc tuyệt đối |
|---|---|---|
| Implicit TLS | TLS bắt đầu ngay khi mở kết nối | `465` |
| STARTTLS | Kết nối SMTP ban đầu rồi nâng cấp lên TLS | `587` |
| SMTP không mã hóa trong sandbox cô lập | Không có TLS trong mô hình lab này | `1025` ở ví dụ Mailpit |

Các cổng và chế độ phải khớp cấu hình server. Không bật mọi công tắc SSL/STARTTLS để “càng nhiều càng tốt”. Ví dụ, nói chuyện implicit TLS với một cổng chờ SMTP thường có thể gây lỗi handshake hoặc timeout.

Các chuẩn email mô tả implicit TLS trên cổng 465 và triển khai STARTTLS trên 587; mức bảo vệ phụ thuộc đàm phán TLS thành công và cấu hình xác minh đúng. [RFC 8314 về TLS cho email submission](https://www.rfc-editor.org/info/rfc8314/).

Với relay thật, cần kiểm tra chứng thư, hostname và chuỗi tin cậy từ chính nơi Keycloak chạy. Không chữa lỗi chứng thư bằng cách tắt xác minh trên diện rộng.

Ví dụ sandbox không TLS ở phần sau chỉ dành cho mạng lab được giới hạn và dữ liệu tổng hợp. Nó không phải mẫu cấu hình credential SMTP qua mạng công cộng.

## 6. Chuẩn bị một SMTP sandbox

Sandbox nhận và hiển thị thư trong môi trường thử nghiệm giúp kiểm tra nội dung mà không phát thư đến người dùng thật. Ví dụ dùng Mailpit; có thể thay bằng sandbox khác nếu giữ cùng mục tiêu và điều kiện kết nối.

Mailpit mặc định cung cấp SMTP ở cổng `1025` và giao diện web ở `8025`. SMTP mặc định không bật mã hóa hoặc xác thực; cấu hình thử nghiệm phải phản ánh đúng điều đó. [Cấu hình SMTP Mailpit](https://mailpit.axllent.org/docs/configuration/smtp/).

### 6.1. Ví dụ hai container cùng một mạng lab

Giả sử Keycloak lab đã có container `keycloak-lab`. Tạo một mạng riêng cho bài học nếu chưa có mạng tương ứng:

```powershell
docker network create iam-mail-lab
```

Khởi động sandbox, thay placeholder bằng tag hoặc digest đã chọn:

```powershell
docker run --detach --name smtp-lab `
    --network iam-mail-lab `
    --publish 127.0.0.1:8025:8025 `
    axllent/mailpit:<VERSION_DA_KIEM_THU>
```

Kết nối đúng container Keycloak lab vào mạng đó nếu chưa kết nối:

```powershell
docker network connect iam-mail-lab keycloak-lab
```

Nếu tên mạng hoặc container đã tồn tại, kiểm tra quyền sở hữu và kết nối hiện có thay vì xóa chúng để chạy lại lệnh.

Điểm quan trọng của mô hình:

```text
Keycloak container → smtp-lab:1025
Trình duyệt trên host → http://localhost:8025
```

Cổng SMTP không được publish ra host trong ví dụ này. Giao diện xem thư chỉ bind loopback. Không bật forwarding hoặc relay ra ngoài cho bài thực hành nếu không có mục đích thử nghiệm riêng.

Mailpit hỗ trợ image Docker và có thể giao tiếp qua mạng container mà không cần công bố cổng SMTP ra toàn host. [Hướng dẫn Docker của Mailpit](https://mailpit.axllent.org/docs/install/docker/).

### 6.2. Vì sao không đặt SMTP host là localhost?

Trong container Keycloak, `localhost` chỉ chính container Keycloak. SMTP sandbox đang ở container khác nên dùng tên `smtp-lab` trên mạng chung.

Nếu Keycloak chạy trực tiếp trên host hoặc ở Kubernetes, địa chỉ phù hợp sẽ khác. Kiểm tra đường mạng từ **tiến trình Keycloak**, không chỉ từ trình duyệt trên máy cá nhân.

Giao diện web mở được ở `localhost:8025` chỉ chứng minh đường trình duyệt đến UI sandbox hoạt động; chưa chứng minh Keycloak kết nối được SMTP.

## 7. Cấu hình realm cho sandbox

Trong realm `acme-mail-lab`, điền cấu hình minh họa:

| Trường | Giá trị |
|---|---|
| From | `no-reply@example.test` |
| From display name | `Acme Identity Lab` |
| Reply to | `support@example.test` nếu cần thử |
| Host | `smtp-lab` |
| Port | `1025` |
| Enable SSL | Tắt trong mô hình sandbox mặc định này |
| Enable StartTLS | Tắt trong mô hình sandbox mặc định này |
| Authentication | Tắt trong mô hình sandbox mặc định này |

Không nhập SMTP password thật vào sandbox không yêu cầu xác thực. Nếu đã chủ động cấu hình Mailpit với TLS hoặc AUTH, phải dùng thông số tương ứng thay vì bảng trên.

Lưu cấu hình theo giao diện hỗ trợ. Đọc lại để xác nhận đúng realm và các giá trị không bị ghi đè bởi một nguồn cấu hình tự động.

### 7.1. Biểu diễn cấu hình qua Admin REST API

Trong `RealmRepresentation`, SMTP được biểu diễn bằng map `smtpServer`. Ví dụ chỉ chứa cấu hình sandbox không secret:

```json
{
  "smtpServer": {
    "host": "smtp-lab",
    "port": "1025",
    "from": "no-reply@example.test",
    "fromDisplayName": "Acme Identity Lab",
    "replyTo": "support@example.test",
    "ssl": "false",
    "starttls": "false",
    "auth": "false"
  }
}
```

Map SMTP thường dùng giá trị chuỗi như ví dụ. Khi tự động hóa, dùng cấu trúc được tài liệu hóa cho phiên bản đang chạy và kiểm tra rõ tập thuộc tính cần giữ; không giả định việc gửi một map rút gọn luôn giữ mọi trường SMTP đã có.

Nếu đọc API thấy password bị che hoặc không được trả đầy đủ, đừng lấy giá trị che làm secret thật rồi gửi lại. Chỉ cập nhật credential theo cơ chế và quy trình được hỗ trợ.

Việc cấp cấu hình email qua API vẫn cần quyền quản trị realm và HTTPS ở môi trường truy cập qua mạng. [Tham chiếu realm và SMTP test API](https://www.keycloak.org/docs-api/latest/rest-api/).

## 8. Kiểm tra gửi thử từ Admin Console

### 8.1. Chuẩn bị người nhận của phép thử

Trước khi bấm **Test connection**, kiểm tra user quản trị đang thao tác có địa chỉ email phù hợp với sandbox, ví dụ:

```text
admin-lab@example.test
```

Keycloak có API SMTP test mô tả phép thử với người dùng đang đăng nhập. Vì vậy, thiếu email của chủ thể thực hiện có thể làm phép thử thất bại dù SMTP host và port đúng. [API `testSMTPConnection`](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Nếu quản trị viên đăng nhập ở `master` rồi quản lý realm lab, phân biệt email của tài khoản quản trị đó với email của một user nghiệp vụ trong realm lab. Không sửa ngẫu nhiên email của user khác để chữa phép thử gửi đến người đang đăng nhập.

Với service account không có ngữ cảnh người nhận phù hợp, không giả định thao tác test có cùng hành vi với console của quản trị viên dạng user.

### 8.2. Thực hiện và đối chiếu hai phía

1. Xác nhận đang ở `acme-mail-lab`.
2. Kiểm tra các giá trị SMTP cần thử.
3. Bấm Test connection theo giao diện.
4. Ghi nhận thông báo thành công hoặc thất bại.
5. Mở `http://localhost:8025` và tìm thư theo người nhận/thời điểm.
6. Kiểm tra địa chỉ From, người nhận và nội dung thử.

Một thông báo thành công từ console và một thư nhìn thấy trong sandbox tạo bằng chứng rõ hơn chỉ một phía. Nếu GUI hỗ trợ thử giá trị chưa lưu, việc test thành công vẫn chưa chứng minh các giá trị đã được lưu; lưu và đọc lại cấu hình theo quy trình.

Không bấm gửi lặp nhanh nhiều lần. Một lỗi cần được khoanh vùng bằng log và phản hồi, không bằng cách tạo thêm nhiều thư giống nhau.

### 8.3. Dạng request API để nhận diện

Ví dụ không có credential SMTP vì dùng sandbox:

```http
POST /admin/realms/acme-mail-lab/testSMTPConnection HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <token-quan-tri-du-quyen>
Content-Type: application/json

{
  "host": "smtp-lab",
  "port": "1025",
  "from": "no-reply@example.test",
  "ssl": "false",
  "starttls": "false",
  "auth": "false"
}
```

Đây là thao tác có phát sinh thư thử, không chỉ một request đọc cấu hình. Không dùng token thật hoặc password thật trong tài liệu mẫu và log chia sẻ.

## 9. Kiểm tra một email hành động thật của realm

SMTP test chủ yếu kiểm tra đường gửi thử. Tiếp theo cần dùng một hành trình thực tế với user tổng hợp.

### 9.1. Thử xác minh email

Chuẩn bị user lab:

```text
Username: mail-lab-user
Email: learner-lab@example.test
Email verified: chưa xác minh theo trạng thái cần thử
```

Dùng chức năng gửi email xác minh được hỗ trợ trong trang user hoặc hành trình đã cấu hình. Sau đó:

1. Tìm thư gửi đến `learner-lab@example.test` trong sandbox.
2. Kiểm tra subject và nội dung ở ngôn ngữ dự kiến.
3. Đối chiếu link có đúng hostname, scheme, realm và base path không.
4. Mở link trong ngữ cảnh trình duyệt phù hợp của user lab.
5. Hoàn tất hành động nếu hệ thống yêu cầu bước bổ sung.
6. Đọc lại trạng thái user để xác nhận kết quả.

Không đánh dấu thủ công `emailVerified=true` chỉ để báo bài kiểm thử xác minh email đã thành công. Điều đó bỏ qua chính hành trình cần kiểm chứng.

### 9.2. Thử đặt lại mật khẩu nếu thuộc phạm vi lab

Với user tổng hợp và chính sách cho phép, thử luồng quên mật khẩu hoặc hành động cập nhật password do quản trị viên gửi. Xác nhận thư, link và kết quả theo hành trình thực tế.

Một trang phản hồi chung có thể được thiết kế để hạn chế tiết lộ tài khoản tồn tại. Vì vậy, không dùng chỉ câu thông báo trên trang làm bằng chứng thư đã được gửi hoặc user chắc chắn tồn tại.

Không thử vào email của người dùng thật để kiểm tra luồng. Cũng không sử dụng lại link mật khẩu trong báo cáo; link có thể chứa thông tin cho phép thực hiện hành động nhạy cảm trong thời gian hiệu lực.

### 9.3. Link sai URL là lớp lỗi khác SMTP

Ví dụ email đã có trong sandbox nhưng link trỏ đến:

```text
http://keycloak-internal:8080/realms/acme-mail-lab/...
```

Trong khi người dùng phải truy cập:

```text
https://sso.example.com/realms/acme-mail-lab/...
```

Đường SMTP có thể hoạt động đúng, còn cấu hình hostname/proxy sai. Không đổi SMTP password để chữa URL trong nội dung.

Tương tự, hostname `localhost` chỉ dùng được ở máy có dịch vụ tương ứng. Khi người dùng mở thư trên điện thoại, `localhost` là điện thoại, không phải máy thực hành.

## 10. Chuyển sang relay có TLS và xác thực

Khi dùng hệ thống gửi thật hoặc môi trường staging có kiểm soát, thu thập thông tin từ chủ sở hữu relay:

```text
SMTP hostname và port
Implicit TLS hay STARTTLS
Cơ chế xác thực được cho phép
Credential riêng cho dịch vụ Keycloak
Địa chỉ/domain From được phép
Chính sách envelope sender
Giới hạn gửi, người nhận và kích thước thư
Cách quan sát message ID, bounce hoặc từ chối
```

Ví dụ khái niệm cho một relay yêu cầu STARTTLS:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Host | `smtp.example.com` |
| Port | Theo relay, thường là `587` cho mô hình này |
| SSL | Tắt khi cấu hình chọn STARTTLS đúng theo server |
| StartTLS | Bật theo yêu cầu relay |
| Authentication | Bật nếu relay yêu cầu |
| Username/credential | Do quy trình cấp phát riêng cung cấp |
| From | Địa chỉ đã được relay cho phép |

Không coi bảng là cấu hình của một nhà cung cấp cụ thể. Nếu provider yêu cầu implicit TLS, đổi sang mô hình tương ứng và kiểm tra lại.

Credential SMTP cần được bảo vệ như secret: không commit, không đưa vào image và không in toàn bộ cấu hình khi debug. Xoay credential theo quy trình có phối hợp nếu nhiều realm đang dùng chung.

## 11. Phát thư đến hộp thư thật là một phép kiểm chứng khác

Khi SMTP relay đã chấp nhận thư nhưng người nhận không thấy, cần xem:

- Thư đang ở queue, bị trì hoãn hay đã có bounce.
- Chính sách sandbox của nhà cung cấp có giới hạn người nhận không.
- Sender/domain đã đáp ứng yêu cầu xác minh của relay chưa.
- Thư nằm ở Spam/Junk hoặc bị quy tắc hộp thư xử lý không.
- Chủ sở hữu email đã cấu hình các cơ chế xác thực domain theo hệ thống gửi chưa.
- Có rate limit hoặc quota đang tác động không.

Không dùng sandbox nhận cục bộ để kết luận khả năng phát thư qua Internet đã được bảo đảm. Sandbox giúp kiểm tra tích hợp và nội dung; đường phát thật có các hệ thống trung gian và chính sách riêng.

Nếu cần hỗ trợ vận hành, cung cấp thời điểm, realm, loại email và message ID phù hợp thay cho việc gửi toàn bộ nội dung chứa link hành động.

## 12. Chẩn đoán lỗi theo từng tầng

| Hiện tượng | Tầng cần kiểm tra trước | Điều nên đối chiếu |
|---|---|---|
| Không resolve được host | DNS/mạng từ Keycloak | Hostname, network container hoặc service DNS |
| Connection refused | TCP/listener | Server chạy chưa, port đúng chưa |
| Timeout | Đường mạng hoặc chính sách truy cập | Firewall, route, egress và endpoint |
| TLS handshake lỗi | Mã hóa và chứng thư | Mode, port, hostname và chuỗi tin cậy |
| AUTH bị từ chối | Credential hoặc chính sách provider | Đúng user, secret, cơ chế và quyền SMTP chưa |
| Relay từ chối sender | Chính sách gửi | From/envelope sender có được phép không |
| Console test lỗi nhưng host/port đúng | Ngữ cảnh phép thử | Người đang đăng nhập có email hợp lệ không |
| Test thành công nhưng không thấy thư | Phát thư/quan sát | Đúng người nhận, sandbox, queue và thời điểm chưa |
| Mailpit có thư nhưng link không mở được | URL hành động | Hostname, scheme, realm, base path và thiết bị mở |
| Reset password không có email | Hành trình tài khoản | User, policy, trạng thái và log gửi thư |
| Chỉ một replica gửi được | Cấu hình/mạng theo instance | Secret, DNS, egress và cấu hình rollout có đồng nhất không |

Đọc log ở thời điểm đã ghi nhận. Không bật mức debug hoặc protocol trace rồi chia sẻ nguyên bản khi chưa xem dữ liệu nhạy cảm có xuất hiện không.

Một phép thử TCP thành công chỉ chứng minh có kết nối đến cổng, chưa chứng minh TLS, AUTH hoặc quyền gửi. Một SMTP test thành công cũng chưa chứng minh link hành động và policy tài khoản đúng.

## 13. Quan sát và vận hành sau cấu hình

Các email danh tính là một phần trải nghiệm phục hồi tài khoản, cần được theo dõi như chức năng hệ thống:

- Tỷ lệ gửi thất bại và nguyên nhân chính.
- Thời gian hoàn tất gửi theo những chỉ số nền tảng hỗ trợ.
- Quota hoặc giới hạn của relay.
- Lỗi đồng loạt sau thay secret, chứng thư hoặc chính sách nhà cung cấp.
- Sai lệch cấu hình giữa các môi trường hoặc instance.

Không retry vô hạn trên mọi lỗi. Một cấu hình credential sai hoặc sender bị từ chối cần được sửa; gửi lại liên tục chỉ tăng lỗi và có thể chạm giới hạn provider.

Nếu công cụ cấu hình tự động quản lý realm, đưa thay đổi SMTP vào nguồn quản lý tương ứng theo quy trình. Chỉnh Console mà không cập nhật nguồn khai báo có thể bị ghi đè ở lần đồng bộ sau.

Không dùng password quản trị cá nhân làm password SMTP. Tách credential theo mục đích giúp thay thế và thu hồi mà không kéo theo các đường truy cập khác.

## 14. Dọn dữ liệu thử nghiệm

Email sandbox có thể chứa link xác minh hoặc reset password còn hiệu lực. Hộp thư lab cũng cần quyền truy cập và thời hạn giữ phù hợp.

Khi kết thúc:

1. Xóa hoặc xử lý thư của đúng lần chạy trong sandbox.
2. Dọn user tổng hợp và hành động/phiên liên quan theo phạm vi lab.
3. Khôi phục cấu hình SMTP trước đó nếu bài thực hành chỉ tạm thay một realm được quản lý.
4. Thu hồi credential relay riêng nếu không còn dùng.
5. Dừng/xóa đúng sandbox và mạng riêng khi không còn phụ thuộc.
6. Làm sạch log, ảnh chụp và artifact được giữ; không lưu link hành động nguyên vẹn.

Không dừng sandbox dùng chung hoặc xóa cả hộp thư lab của nhóm khi chỉ cần dọn thư của cá nhân. Nếu volume hoặc DB của sandbox giữ thư qua restart, dừng container không tự giải quyết dữ liệu đó.

## 15. Tiêu chí hoàn thành bài thực hành

| Tiêu chí | Bằng chứng không chứa secret |
|---|---|
| Đúng realm | Tên realm, môi trường và phiên bản Keycloak |
| Đúng cấu hình mạng | SMTP host/port nhìn từ Keycloak |
| Đúng mode | Ghi rõ sandbox không TLS hoặc TLS/AUTH theo relay |
| Test connection | Kết quả và thời điểm, đúng email người nhận phép thử |
| Nhìn thấy thông điệp | Người nhận, From và subject trong sandbox |
| Email hành động | Hoàn tất xác minh hoặc luồng được chọn bằng user tổng hợp |
| URL hợp lệ | Đúng scheme, hostname, realm và base path |
| Secret được quản lý | Ghi cơ chế lưu/cấp phát, không ghi giá trị |
| Dữ liệu được xử lý | Thư, user và tài nguyên lab có trạng thái rõ |

Mẫu ghi kết quả:

```text
Realm và môi trường:
SMTP server/port:
Mô hình mạng:
TLS mode và cơ chế xác thực:
From và người nhận phép thử:
Kết quả SMTP test:
Kết quả quan sát thư:
Hành trình email tài khoản đã kiểm thử:
Kết quả kiểm tra link:
Phần chưa kiểm chứng, ví dụ phát thư Internet:
Trạng thái dọn lab:
```

## 16. Câu hỏi tự kiểm tra

1. Vì sao cấu hình SMTP trong `master` không tự chứng minh realm khác gửi được thư?
2. From, SMTP username và envelope sender có thể khác nhau ở đâu?
3. STARTTLS khác implicit TLS ở thời điểm bắt đầu mã hóa như thế nào?
4. Vì sao `localhost` thường là SMTP host sai khi Keycloak và sandbox ở hai container?
5. SMTP test có thể thất bại vì email của người quản trị ở trường hợp nào?
6. Relay chấp nhận thư còn khác việc người dùng nhận và hoàn tất hành động ở đâu?
7. Nếu link trong thư trỏ về hostname nội bộ, cần kiểm tra lớp cấu hình nào?
8. Vì sao email sandbox và HAR có thể là dữ liệu nhạy cảm dù không chứa password dạng rõ?
9. Khi chuyển từ sandbox sang relay thật, những giả định nào phải được kiểm tra lại?

Một cấu hình email hoàn chỉnh cần đúng kết nối, đúng quyền gửi và đúng hành trình người dùng. Thử từng tầng giúp tìm đúng nguyên nhân, đồng thời tránh nhầm một thông báo gửi thành công với khả năng khôi phục tài khoản đã được kiểm chứng.