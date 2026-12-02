# TLS, chứng thư và nguồn thư mục được tin cậy

Khi Keycloak sử dụng LDAP hoặc Active Directory làm nguồn người dùng, kết nối đến thư mục trở thành một phần của đường xác thực. Qua kết nối này có thể đi thông tin tài khoản bind, truy vấn hồ sơ, thuộc tính nhóm và thông tin phục vụ kiểm tra mật khẩu. Vì vậy, việc một người dùng truy cập trang đăng nhập bằng HTTPS chưa đủ để bảo vệ toàn bộ luồng đăng nhập.

Bài học tập trung vào cách xác lập niềm tin giữa Keycloak và nguồn thư mục trong user federation: chọn chế độ TLS, kiểm tra chứng thư máy chủ, quản lý CA, giới hạn nguồn thư mục và vận hành khi chứng thư thay đổi hoặc kết nối thất bại. Các nguyên tắc áp dụng cho triển khai Keycloak độc lập với công nghệ viết ứng dụng phía sau.

## 1. Phân biệt các ranh giới tin cậy

Một hệ thống có thể có nhiều kết nối TLS độc lập:

```mermaid
flowchart LR
    U[Trình duyệt] -->|HTTPS| P[Ingress hoặc reverse proxy]
    P -->|Kết nối nội bộ được bảo vệ| K[Keycloak]
    K -->|LDAPS hoặc LDAP với StartTLS| D[LDAP / Active Directory]
    K -->|Kết nối riêng| DB[(Cơ sở dữ liệu)]
```

Chứng thư của trang đăng nhập Keycloak không tự bảo vệ kết nối từ Keycloak tới LDAP. Cấu hình HTTPS ở ingress cũng không làm cho Keycloak tự tin cậy CA của Active Directory.

Cần trả lời riêng bốn câu hỏi:

1. **Đúng máy chủ không?** Chứng thư có hợp lệ và khớp tên máy chủ mà Keycloak kết nối hay không?
2. **Có bảo vệ đường truyền không?** TLS đã được thiết lập trước khi truyền bí mật hay chưa?
3. **Ai được phép đọc thư mục?** Tài khoản bind có quyền tối thiểu nào?
4. **Dữ liệu nào được dùng để cấp quyền?** Những nhánh, người dùng, nhóm và thuộc tính nào được phép đi vào realm?

TLS chủ yếu giải quyết hai câu đầu. TLS thành công không chứng minh rằng mọi nhóm trong thư mục đều được phép trở thành role quản trị của Keycloak hoặc ứng dụng.

## 2. LDAPS và LDAP với StartTLS

Có hai cách phổ biến để bảo vệ kết nối LDAP bằng TLS.

| Cách kết nối | Diễn biến | Cổng thường gặp | Điều kiện an toàn |
|---|---|---|---|
| LDAPS | Bắt tay TLS ngay khi mở kết nối, rồi mới trao đổi LDAP | 636 | Chứng thư hợp lệ, kiểm tra tên máy chủ và chuỗi tin cậy |
| LDAP với StartTLS | Mở kết nối LDAP, yêu cầu nâng cấp lên TLS rồi mới thực hiện thao tác chứa bí mật | 389 | StartTLS phải bắt buộc thành công trước bind; thất bại phải đóng kết nối |
| LDAP thuần | Trao đổi LDAP không có TLS ở tầng giao thức | 389 | Không phù hợp với simple bind chứa mật khẩu qua mạng không được bảo vệ |

Các cổng trên là quy ước, không phải bằng chứng rằng TLS đã hoạt động. Một dịch vụ ở cổng 636 vẫn có thể bị cấu hình sai; một kết nối `ldap://` có thể được nâng cấp an toàn bằng StartTLS nếu cả máy chủ và client thực sự thực hiện đúng.

Với Keycloak, lựa chọn phải tương ứng giữa URL của LDAP provider, tùy chọn StartTLS nếu phiên bản đang triển khai hỗ trợ và chính sách của máy chủ thư mục. Không bật StartTLS trên một kết nối vốn đã dùng LDAPS như một bước “tăng bảo mật” bổ sung.

### 2.1. Vì sao không được tự động hạ cấp?

Giả sử hệ thống thử StartTLS, nhận lỗi, rồi tiếp tục simple bind trên kết nối LDAP ban đầu. Khi đó tài khoản bind hoặc mật khẩu người dùng có thể bị lộ dù quản trị viên nghĩ rằng mình đã bật TLS.

Hành vi mong muốn là:

```text
Kết nối LDAP
  → Yêu cầu StartTLS
  → Xác minh chứng thư và thiết lập TLS
  → Chỉ sau đó mới bind và truy vấn

Nếu nâng cấp TLS hoặc xác minh thất bại
  → Đóng kết nối
  → Báo lỗi vận hành
```

Không thêm một URL LDAP thuần làm phương án dự phòng cho URL LDAPS lỗi. Khi cần nhiều endpoint, mọi endpoint phải đáp ứng cùng một chính sách bảo vệ.

## 3. Chứng thư máy chủ phải chứng minh điều gì?

Một chứng thư được ký số không tự động trở thành chứng thư được tin cậy. Client phải đánh giá nhiều điều kiện cùng lúc.

### 3.1. Chuỗi chứng thư dẫn đến CA được tin cậy

Chuỗi thông thường có dạng:

```text
CA gốc được Keycloak tin cậy
  └─ CA trung gian được phép cấp chứng thư
      └─ Chứng thư máy chủ ldap.corp.example
```

Máy chủ thường gửi chứng thư của mình và các chứng thư trung gian cần thiết. CA gốc được cài đặt trong tập tin cậy của client; máy chủ không thể khiến client tin một CA mới chỉ bằng việc gửi CA đó trong quá trình bắt tay.

Khi chuỗi không đầy đủ, một số công cụ trên máy quản trị có thể vẫn kiểm tra thành công nhờ có sẵn chứng thư trung gian. Container Keycloak mới khởi tạo có thể không có chứng thư đó và thất bại. Vì vậy, phải kiểm tra từ đúng môi trường chạy và bảo đảm phía máy chủ cung cấp chuỗi thích hợp.

### 3.2. Tên endpoint khớp danh tính trong chứng thư

Nếu LDAP provider kết nối tới:

```text
ldaps://ldap.corp.example:636
```

thì chứng thư cần có danh tính tương ứng, thông thường là DNS name `ldap.corp.example` trong Subject Alternative Name, viết tắt là SAN.

Một chứng thư hợp lệ cho `dc01.corp.example` chưa chắc hợp lệ cho bí danh `ldap.corp.example`. Nếu kết nối bằng địa chỉ IP, cần danh tính IP phù hợp trong SAN; không giả định DNS SAN cho tên máy chủ sẽ tự khớp địa chỉ IP.

Không thiết kế mới dựa vào khả năng client chấp nhận Common Name cũ. Dùng SAN rõ ràng và kiểm tra hành vi xác minh hostname của chính bản Keycloak đang triển khai. Một phép kiểm tra bằng công cụ bên ngoài thành công chưa chứng minh client Keycloak cũng kiểm tra hostname với cùng chính sách.

### 3.3. Thời hạn và mục đích sử dụng phù hợp

Cần kiểm tra:

- Thời điểm hiện tại nằm trong khoảng hiệu lực của chứng thư; đồng hồ hệ thống được đồng bộ.
- Chứng thư máy chủ phù hợp để xác thực máy chủ TLS theo chính sách PKI, bao gồm các ràng buộc Key Usage và Extended Key Usage khi được sử dụng.
- Chuỗi tuân thủ các ràng buộc của CA và thuật toán được môi trường cho phép.
- Phiên bản TLS và bộ mã hóa được hai bên thương lượng đáp ứng chính sách bảo mật.

Việc có cơ chế thu hồi chứng thư không đồng nghĩa client đang thực sự kiểm tra thu hồi. Nếu tổ chức yêu cầu CRL hoặc OCSP, phải xác minh sự hỗ trợ, cấu hình và khả năng truy cập của môi trường chạy; kiểm thử cả trường hợp nguồn kiểm tra thu hồi không sẵn sàng. Không coi kiểm tra thời hạn là kiểm tra thu hồi.

## 4. Thiết lập tập CA tin cậy cho Keycloak

Tập CA tin cậy, thường được gọi là truststore hoặc trust bundle, xác định các tổ chức cấp chứng thư mà Keycloak chấp nhận trong phạm vi cấu hình đó.

Tên tùy chọn, định dạng file và phạm vi sử dụng của cơ chế truststore có thể khác nhau giữa các phiên bản Keycloak. Khi triển khai, cần đối chiếu tài liệu đúng phiên bản để xác định cấu hình nào thực sự được LDAP provider sử dụng. Không suy luận rằng cài CA vào hệ điều hành hoặc vào trình duyệt sẽ tự động làm kết nối LDAP của Keycloak tin cậy CA ấy.

### 4.1. Chọn CA theo phạm vi cần thiết

Một cấu hình phù hợp thường bắt đầu từ CA nội bộ đã được tổ chức phê duyệt để cấp chứng thư cho thư mục.

Không nên đưa hàng loạt chứng thư lấy từ máy chủ vào tập tin cậy mà không xác minh nguồn. Nếu một kẻ tấn công thay endpoint và trình bày một chứng thư bất kỳ, việc tải chứng thư đó về rồi tin ngay sẽ biến lần kết nối đầu thành bước chấp nhận kẻ tấn công.

Quy trình nhận CA nên gồm:

1. Nhận CA qua kênh quản lý PKI hoặc cấu hình đã được phê duyệt.
2. Đối chiếu fingerprint bằng một nguồn xác minh độc lập với endpoint đang kiểm tra.
3. Xác định CA đó có phạm vi cấp chứng thư phù hợp với hệ thống thư mục.
4. Đưa CA vào cấu hình triển khai có kiểm soát phiên bản và người chịu trách nhiệm.
5. Xác minh từ chính các instance Keycloak sẽ phục vụ đăng nhập.

### 4.2. Tin CA hay tin một chứng thư máy chủ?

| Lựa chọn | Lợi ích | Đánh đổi |
|---|---|---|
| Tin CA được phê duyệt | Máy chủ có thể gia hạn chứng thư mà không phải thay cấu hình client ở mỗi lần | Cần quản lý chặt CA và phạm vi sử dụng; các chứng thư khác do CA cấp cũng có thể được chấp nhận nếu đáp ứng kiểm tra danh tính |
| Tin trực tiếp một chứng thư máy chủ | Phạm vi hẹp hơn trong một số mô hình được client hỗ trợ | Gia hạn hoặc thay khóa dễ làm kết nối hỏng; cần quy trình xoay vòng phối hợp |

Tin trực tiếp chứng thư máy chủ không đồng nghĩa đã triển khai cơ chế certificate pinning với ngữ nghĩa giống nhau trên mọi client. Hãy kiểm tra cơ chế cụ thể thay vì chỉ đặt tên cho phương án.

Trong phần lớn hệ thống có PKI nội bộ được quản trị tốt, tin CA phù hợp và xác minh hostname là lựa chọn dễ vận hành hơn. Với môi trường nhiều realm dùng chung cụm, cần hiểu truststore có được dùng chung cho các kết nối ra ngoài khác hay không. Thêm một CA có thể mở rộng phạm vi tin cậy vượt quá một LDAP provider.

### 4.3. Tách CA công khai khỏi bí mật

Chứng thư CA và chứng thư máy chủ là dữ liệu công khai về mặt mật mã; tính toàn vẹn và nguồn gốc của chúng vẫn phải được bảo vệ. Khóa riêng của máy chủ, khóa riêng của client khi dùng mTLS và mật khẩu bind là bí mật.

Trong cấu hình triển khai:

- Cấp CA bundle cho Keycloak bằng cơ chế quản lý cấu hình phù hợp và hạn chế quyền sửa.
- Cấp mật khẩu bind bằng cơ chế quản lý bí mật; không ghi vào ví dụ cấu hình được đưa lên kho mã.
- Nếu có mTLS, quản lý khóa riêng của client như bí mật và chỉ cấp cho workload cần dùng.
- Kiểm tra quyền đọc file, đường dẫn mount và cơ chế cập nhật trên từng instance.

Không sao chép khóa riêng của LDAP server sang Keycloak để “làm cho chứng thư được tin cậy”. Xác minh chứng thư máy chủ chỉ cần thông tin công khai và tập CA tin cậy thích hợp.

## 5. Nguồn thư mục được tin cậy không chỉ là một URL

Một LDAP server có TLS hợp lệ vẫn có thể chứa dữ liệu không phù hợp để nhập vào realm. Phạm vi tin cậy cần bao gồm endpoint, nhánh tìm kiếm, quyền đọc và cách ánh xạ thuộc tính.

Ví dụ một realm dành cho nhân viên chỉ cần đọc:

```text
Endpoint:   ldaps://ldap.corp.example:636
Users DN:   ou=employees,dc=corp,dc=example
Groups DN:  ou=application-groups,dc=corp,dc=example
Bind DN:    cn=keycloak-reader,ou=service-accounts,dc=corp,dc=example
```

Các giá trị trên minh họa cấu trúc LDAP; tên tài khoản và thuộc tính thực tế phụ thuộc loại thư mục và schema đang dùng.

### 5.1. Giới hạn quyền của tài khoản bind

Tài khoản bind nên có đủ quyền tìm kiếm và đọc những thuộc tính cần thiết cho federation. Không dùng tài khoản quản trị miền chỉ để vượt qua lỗi truy cập.

Nếu yêu cầu nghiệp vụ chỉ cho đọc, thiết kế provider theo hướng không ghi ngược và kiểm chứng ACL của thư mục cũng không cho phép ghi. Cài đặt trên Keycloak và ACL phía thư mục là hai lớp khác nhau; chỉ tắt một tùy chọn giao diện chưa thay thế việc giới hạn quyền trên nguồn dữ liệu.

Khi cần cập nhật mật khẩu hoặc thuộc tính từ Keycloak, cấp đúng quyền cho đúng nhánh và thao tác, đồng thời đánh giá lại quy trình kiểm toán. TLS bảo vệ đường truyền của thao tác ghi nhưng không giới hạn quyền ghi.

### 5.2. Kiểm soát referral và endpoint thứ cấp

Thư mục có thể trả referral hướng client sang máy chủ khác. Nếu client theo referral, đường truy vấn thực tế có thể vượt ra ngoài endpoint ban đầu.

Phải xác định rõ:

- Có cho phép theo referral hay không và LDAP provider xử lý chúng như thế nào.
- Máy chủ đích có thuộc danh sách được phê duyệt và có TLS hợp lệ hay không.
- Có trường hợp client chuyển tiếp hoặc sử dụng lại thông tin xác thực ở kết nối tiếp theo hay không.
- Network policy có giới hạn kết nối ra ngoài tới các máy chủ thư mục cần thiết hay không.

Không bật theo referral chỉ để làm mất thông báo lỗi mà chưa hiểu đích đến. Cùng nguyên tắc đó, mọi URL dự phòng hoặc node LDAP phía sau bộ cân bằng tải đều phải được đưa vào phạm vi kiểm tra.

### 5.3. Kiểm soát nguồn cấp quyền

Người có quyền sửa nhóm hoặc thuộc tính LDAP có thể ảnh hưởng đến quyền trong ứng dụng nếu mapper chuyển dữ liệu đó thành group hoặc role của Keycloak.

Ví dụ, ánh xạ mọi nhóm có tên bắt đầu bằng `admin-` thành role quản trị sẽ tạo rủi ro nếu người quản lý một OU thông thường được phép tạo nhóm mới trong phạm vi tìm kiếm. Chứng thư TLS hoàn toàn hợp lệ vẫn không ngăn được việc cấp quyền sai này.

Hãy giới hạn Groups DN, bộ lọc tìm kiếm và mapper theo nhu cầu thực tế. Quyền quản trị realm, client nhạy cảm và cấu hình federation cần có chính sách riêng; không cấp chúng chỉ vì người dùng xuất hiện trong một thư mục đã kết nối được.

## 6. Quy trình cấu hình có thể kiểm chứng

### Bước 1: Xác định hợp đồng kết nối

Ghi nhận FQDN, cổng, chế độ TLS, CA chịu trách nhiệm cấp chứng thư, phạm vi DN và chủ sở hữu vận hành. Chọn trước hành vi khi TLS lỗi, thời gian chờ kết nối và yêu cầu đối với các endpoint dự phòng.

Nếu dùng load balancer, xác định TLS kết thúc ở đâu:

- Với TLS passthrough, Keycloak nhận chứng thư của LDAP backend; mọi backend phải cung cấp danh tính phù hợp với tên endpoint mà client dùng.
- Với TLS termination, Keycloak xác minh chứng thư của load balancer; kết nối từ load balancer đến LDAP cần một chính sách bảo vệ và xác thực riêng.

### Bước 2: Chuẩn bị CA và chứng thư phía máy chủ

Kiểm tra SAN, thời hạn, chuỗi trung gian và quyền dùng khóa riêng phía LDAP. Cài CA được phê duyệt vào cơ chế tin cậy mà Keycloak thực sự sử dụng.

Không sửa URL sang địa chỉ IP hoặc tắt kiểm tra hostname để chữa lỗi SAN. Sửa chứng thư hoặc tên endpoint cho thống nhất với thiết kế danh tính.

### Bước 3: Kiểm tra đường TLS từ môi trường chạy

Những lệnh sau là ví dụ chẩn đoán bằng OpenSSL. Chạy trong môi trường kiểm tra có đường mạng và CA tương ứng với workload Keycloak. `/etc/pki/corp-directory-ca.pem` là đường dẫn minh họa; thay bằng file CA đã được phê duyệt trong môi trường của bạn.

Kiểm tra LDAPS:

```bash
openssl s_client \
  -connect ldap.corp.example:636 \
  -servername ldap.corp.example \
  -verify_hostname ldap.corp.example \
  -verify_return_error \
  -CAfile /etc/pki/corp-directory-ca.pem \
  -showcerts </dev/null
```

Kiểm tra LDAP với StartTLS:

```bash
openssl s_client \
  -connect ldap.corp.example:389 \
  -starttls ldap \
  -servername ldap.corp.example \
  -verify_hostname ldap.corp.example \
  -verify_return_error \
  -CAfile /etc/pki/corp-directory-ca.pem </dev/null
```

`-servername` gửi tên dùng cho SNI; nó không thay thế `-verify_hostname`. `-verify_return_error` giúp phép kiểm tra thất bại rõ ràng khi xác minh chứng thư lỗi. Cần đọc cả kết quả xác minh và mã thoát, không kết luận chỉ vì thấy một chứng thư được in ra màn hình.

OpenSSL sử dụng cấu hình của chính nó. Phép kiểm tra này giúp phân biệt lỗi mạng, chuỗi và hostname, nhưng chưa chứng minh cấu hình truststore bên trong Keycloak đã đúng.

### Bước 4: Kiểm tra bind và phạm vi truy vấn

Sau khi TLS thành công, dùng một công cụ LDAP với cấu hình xác minh chứng thư bắt buộc để kiểm tra tài khoản bind và DN tìm kiếm. Tránh đưa mật khẩu vào đối số lệnh, vì chúng có thể xuất hiện trong lịch sử shell hoặc danh sách tiến trình.

Ví dụ với công cụ OpenLDAP, tùy chọn `-W` yêu cầu nhập mật khẩu tương tác:

```bash
LDAPTLS_CACERT=/etc/pki/corp-directory-ca.pem \
LDAPTLS_REQCERT=demand \
ldapsearch -x \
  -H ldaps://ldap.corp.example:636 \
  -D 'cn=keycloak-reader,ou=service-accounts,dc=corp,dc=example' \
  -W \
  -b 'ou=employees,dc=corp,dc=example' \
  -s base '(objectClass=*)' dn
```

Đây là phép tìm kiếm giới hạn tại base DN, chưa xác nhận người dùng và nhóm bên dưới đều đọc được. Tiếp tục bằng truy vấn nhỏ, có bộ lọc và giới hạn phù hợp; tránh xuất cả danh bạ để chẩn đoán một kết nối.

Khi kiểm tra bằng `ldapsearch` trên URL `ldap://`, dùng chế độ bắt buộc StartTLS của công cụ, chẳng hạn `-ZZ` trong OpenLDAP. Một chế độ chỉ thử nâng cấp mà vẫn tiếp tục khi thất bại không chứng minh được yêu cầu fail closed.

### Bước 5: Xác minh bằng chính Keycloak

Cấu hình LDAP provider trong realm với endpoint, chế độ TLS, DN, credential và trust policy đã xác định. Dùng các chức năng kiểm tra kết nối và xác thực mà phiên bản triển khai cung cấp, rồi thực hiện một lần đăng nhập bằng tài khoản thử nghiệm có kiểm soát.

Cần phân biệt:

- Kết nối TLS thành công.
- Bind của tài khoản dịch vụ thành công.
- Tìm được người dùng đúng bộ lọc và DN.
- Kiểm tra thông tin xác thực người dùng thành công.
- Nhóm và role nhận được đúng mong đợi.

Mỗi bước kiểm tra một phần khác nhau. Nút kiểm tra kết nối thành công không thay thế toàn bộ kịch bản đăng nhập và phân quyền.

## 7. Kiểm thử cả những trường hợp phải thất bại

Một cấu hình tin cậy chỉ có ý nghĩa khi nó từ chối đúng đối tượng không hợp lệ. Thực hiện các kiểm thử âm trong môi trường thử nghiệm hoặc với endpoint thử nghiệm được kiểm soát.

| Tình huống | Kết quả mong đợi |
|---|---|
| Chứng thư do CA không nằm trong tập tin cậy cấp | Kết nối bị từ chối trước thao tác chứa bí mật |
| Chứng thư hợp lệ nhưng SAN không khớp endpoint | Kết nối bị từ chối do danh tính máy chủ không hợp lệ |
| Chứng thư hết hạn hoặc chưa có hiệu lực | Kết nối bị từ chối và có thông tin chẩn đoán phù hợp |
| StartTLS bị từ chối | Kết nối đóng; không tiếp tục simple bind trên LDAP thuần |
| Tài khoản bind sai mật khẩu | TLS có thể thành công nhưng bind thất bại |
| Tài khoản bind thiếu quyền đọc nhánh cần thiết | Truy vấn hoặc luồng federation thất bại theo quyền thực tế |
| Một backend có chuỗi chứng thư sai | Phát hiện được lỗi ở backend đó, không chỉ thử một lần qua VIP |
| Nhóm ngoài phạm vi được phê duyệt | Không được ánh xạ thành quyền trong realm hoặc ứng dụng |

Không làm sai chứng thư hoặc thay CA trực tiếp trên hệ thống đang phục vụ người dùng chỉ để chạy kiểm thử âm. Dùng cấu hình và tài khoản thử nghiệm để quan sát rõ hành vi từ chối.

## 8. Vận hành trong cụm Keycloak có tính sẵn sàng cao

### 8.1. Đồng nhất niềm tin trên mọi instance

Nếu chỉ một pod hoặc node có CA mới, hệ thống có thể đăng nhập thành công lúc này và thất bại lúc khác tùy instance xử lý yêu cầu. Tình trạng tương tự xảy ra khi một backend LDAP chưa được gia hạn chứng thư.

Quản lý cùng một phiên bản CA bundle và cấu hình trên toàn cụm. Kiểm tra đường mạng, DNS, file mount và hành vi tải lại truststore của bản triển khai; không giả định sửa file là mọi tiến trình sẽ dùng ngay nội dung mới.

Các kiểm tra cần bao phủ cả hai chiều phân bố:

```text
Mọi instance Keycloak
        ×
Mọi endpoint hoặc backend LDAP có thể được chọn
```

Không cần liên tục thực hiện đăng nhập thật với mật khẩu người dùng để giám sát. Có thể kết hợp kiểm tra TLS, truy vấn bằng tài khoản giám sát giới hạn quyền và kiểm thử đăng nhập tổng hợp với tần suất phù hợp.

### 8.2. Gia hạn chứng thư cùng CA

Khi CA không đổi và tên máy chủ vẫn đúng, gia hạn chứng thư máy chủ thường không đòi hỏi thay tập CA của client. Tuy nhiên, vẫn phải kiểm tra chuỗi trung gian, khóa, SAN và cách triển khai trên tất cả backend.

Kết nối LDAP đã mở có thể tiếp tục tồn tại trong pool. Một lần đăng nhập thành công qua kết nối cũ chưa chứng minh các kết nối mới sẽ bắt tay được với chứng thư vừa thay. Quy trình kiểm chứng sau gia hạn cần tạo được kết nối TLS mới theo cách có kiểm soát.

### 8.3. Thay CA theo giai đoạn

Một trình tự thường dùng khi chuyển CA có kế hoạch:

1. Phân phối tập tin cậy gồm CA cũ và CA mới tới mọi instance Keycloak.
2. Xác nhận cấu hình mới được nạp và kết nối hiện tại vẫn hoạt động.
3. Triển khai chứng thư máy chủ được CA mới cấp trên các backend LDAP.
4. Kiểm tra các kết nối mới và luồng đăng nhập qua từng đường kết nối.
5. Sau khi không còn backend phụ thuộc CA cũ và hết giai đoạn chuyển tiếp đã phê duyệt, loại CA cũ khỏi tập tin cậy.

Nếu CA cũ bị xâm phạm, không áp dụng máy móc giai đoạn tin cậy chồng lấp kéo dài. Xử lý như sự cố PKI, thu hẹp thời gian chấp nhận CA cũ theo quyết định ứng cứu và đánh giá ảnh hưởng đến đăng nhập.

### 8.4. Không coi cache là phương án thay TLS

Khi LDAP mất kết nối, hành vi đăng nhập phụ thuộc vào cách federation, nhập người dùng, cache, lưu credential và flow đã được cấu hình. Không khẳng định rằng mọi người dùng đã từng đăng nhập sẽ tiếp tục đăng nhập được; cũng không khẳng định rằng lỗi LDAP sẽ tự hủy mọi phiên hiện hữu.

Phiên SSO đã tồn tại và token đã cấp có vòng đời riêng. Sự cố TLS trên đường LDAP không tự động thu hồi chúng. Nếu sự cố liên quan đến nguồn danh tính bị xâm phạm, cần đánh giá thêm việc thu hồi phiên, token và thay credential theo phạm vi ảnh hưởng.

## 9. Chẩn đoán lỗi theo từng tầng

| Biểu hiện | Tầng nên kiểm tra trước | Hướng xử lý |
|---|---|---|
| Timeout hoặc connection refused | DNS, route, firewall, cổng và listener | Kiểm tra từ mạng của workload Keycloak |
| Unknown CA hoặc không dựng được chuỗi | Trust bundle và chuỗi phía máy chủ | Xác minh CA đúng nguồn, intermediate đầy đủ và cấu hình đã được nạp |
| Hostname mismatch | URL, SAN và danh tính backend | Đồng nhất FQDN sử dụng với SAN được cấp |
| Certificate expired hoặc not yet valid | Thời hạn và đồng hồ | Kiểm tra NTP, gia hạn và triển khai đồng nhất |
| TLS handshake failure | Giao thức, thuật toán, mTLS và chính sách máy chủ | Đối chiếu cấu hình hai bên; không hạ chuẩn chỉ để kết nối được |
| Invalid credentials sau khi TLS thành công | Bind DN, mật khẩu, trạng thái tài khoản | Kiểm tra credential và chính sách khóa tài khoản |
| Bind thành công nhưng không tìm thấy người dùng | Base DN, filter, scope và ACL | Kiểm tra truy vấn nhỏ theo đúng phạm vi |
| Lỗi chỉ xuất hiện một phần số lần đăng nhập | Cấu hình giữa các node hoặc backend khác nhau | Đối chiếu CA, chứng thư, DNS và đường kết nối trên từng node |

Log chẩn đoán cần đủ thông tin để phân biệt các tầng nhưng không ghi mật khẩu, khóa riêng hoặc toàn bộ dữ liệu danh bạ. Chỉ tăng mức log chi tiết trong khoảng thời gian kiểm soát và đánh giá dữ liệu có thể bị ghi lại.

mTLS, nếu được yêu cầu và được thành phần triển khai hỗ trợ, bổ sung xác thực client ở tầng TLS. Nó không tự thay thế LDAP bind, ACL thư mục hoặc kiểm tra quyền người dùng. Cần xác định máy chủ có ánh xạ danh tính chứng thư client sang cơ chế xác thực LDAP nào hay vẫn yêu cầu bind riêng.

## 10. Tình huống thực tế

Một tổ chức đưa Keycloak ra sau ingress HTTPS và kết nối Active Directory qua `ldaps://directory.corp.example:636`. Trên máy quản trị, OpenSSL bắt tay được, nhưng một nửa số lần đăng nhập qua Keycloak báo lỗi.

Điều tra cho thấy có hai vấn đề độc lập:

- CA nội bộ chỉ được mount vào một trong hai instance Keycloak.
- Load balancer chuyển đến hai directory server, trong đó một server thiếu chứng thư trung gian trong chuỗi gửi cho client.

Cách xử lý là phân phối cấu hình CA đồng nhất tới mọi instance, sửa chuỗi chứng thư trên backend và kiểm tra các kết nối mới theo từng tổ hợp đường đi. Không tắt xác minh chứng thư hoặc đổi sang LDAP thuần để làm lỗi biến mất.

Sau đó, nhóm vận hành phát hiện Groups DN đang trỏ vào toàn bộ cây thư mục. Họ giới hạn lại nhánh nhóm của ứng dụng và kiểm tra mapper. Đây là một quyết định về quyền và nguồn dữ liệu, không phải phần có thể được TLS giải quyết thay.

## 11. Tiêu chí hoàn thành

Một cấu hình federation được bảo vệ cần có bằng chứng cho các điều kiện sau:

- Endpoint LDAP và mọi đường dự phòng thuộc phạm vi đã phê duyệt.
- TLS được thiết lập trước khi truyền bí mật; lỗi StartTLS không dẫn đến LDAP thuần.
- Keycloak xác minh được CA, chuỗi, thời hạn và danh tính máy chủ theo chính sách đã xác nhận.
- Tài khoản bind, DN tìm kiếm và mapper giới hạn dữ liệu cùng quyền được đưa vào realm.
- Mọi instance Keycloak dùng cấu hình tin cậy nhất quán và được kiểm tra với mọi backend liên quan.
- Có giám sát thời hạn chứng thư, quy trình gia hạn hoặc thay CA và kiểm thử kết nối mới sau thay đổi.
- Kịch bản từ chối chứng thư không hợp lệ đã được kiểm chứng trong môi trường kiểm soát.

Kết quả cần đạt là một đường xác thực có thể giải thích và kiểm chứng: Keycloak biết mình đang nói chuyện với nguồn thư mục nào, bảo vệ dữ liệu trên đường truyền và chỉ sử dụng dữ liệu trong phạm vi đã được cấp quyền.