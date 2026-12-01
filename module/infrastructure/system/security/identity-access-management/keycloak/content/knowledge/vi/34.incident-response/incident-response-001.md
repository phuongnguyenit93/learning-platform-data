# Tài khoản quản trị bị chiếm và cô lập quyền truy cập

## 1. Mục tiêu ứng phó

Tài khoản quản trị Keycloak bị chiếm có thể ảnh hưởng vượt xa một lần đăng nhập. Tùy quyền thực tế, kẻ tấn công có thể sửa client, thay authentication flow, đặt lại credentials, cấp quyền cho tài khoản khác, tạo service account hoặc thay đổi nguồn danh tính được tin cậy. Vì vậy, đổi mật khẩu tài khoản bị nghi ngờ chỉ là một phần của ứng phó.

Mục tiêu của bài học là xây dựng cách cô lập quyền truy cập, giành lại quyền quản trị đáng tin cậy, đánh giá phạm vi và phục hồi có kiểm chứng. Nội dung áp dụng cho Keycloak như một nền tảng quản lý danh tính chung, không phụ thuộc ngôn ngữ hay framework ứng dụng.

Sau bài học, người học có thể:

- Phân loại tài khoản quản trị và phạm vi realm chịu ảnh hưởng.
- Cô lập đường quản trị mà vẫn có kênh xử lý sự cố đáng tin cậy.
- Phân biệt khóa đăng nhập mới, thu hồi quyền, kết thúc phiên và xử lý token đã phát hành.
- Rà soát các thay đổi duy trì quyền truy cập ngoài tài khoản ban đầu.
- Lập tiêu chí kiểm chứng trước khi mở lại truy cập quản trị.

Đây là runbook học thuật cần được điều chỉnh theo phiên bản, topology và quyền vận hành của tổ chức. Các thao tác được mô tả phải thực hiện trong phạm vi hệ thống mình quản lý. Không áp dụng hàng loạt lệnh vào production chỉ từ một dấu hiệu chưa được phân loại.

## 2. Nhận diện sự cố và mức độ tin cậy

Các dấu hiệu đáng điều tra:

- Đăng nhập quản trị từ thiết bị, vị trí hoặc thời điểm không phù hợp hoạt động đã biết.
- Tài khoản quản trị mới, service account mới hoặc quyền quản trị được cấp ngoài quy trình.
- MFA, email hoặc credentials của một quản trị viên bị thay đổi bất ngờ.
- Client redirect, client authentication, identity provider hoặc flow bị chỉnh sửa không có thay đổi được phê duyệt.
- Admin events bị tắt, thời gian lưu log bị rút ngắn hoặc lịch sử không còn liên tục.
- Một quản trị viên không còn đăng nhập được trong khi vẫn có thao tác quản trị phát sinh dưới danh tính đó.

Một IP lạ hoặc user-agent khác chưa tự chứng minh tài khoản bị chiếm. Cần đối chiếu VPN, proxy, lịch làm việc và thay đổi hợp lệ. Ngược lại, không có cảnh báo đăng nhập lạ cũng không loại trừ việc token hoặc cookie phiên đã bị lấy cắp.

Phân loại thông tin đang có:

| Mức | Ví dụ | Ý nghĩa vận hành |
| --- | --- | --- |
| Dấu hiệu chưa xác minh | Đăng nhập từ IP mới | Mở điều tra, kiểm tra bằng chứng và chuẩn bị cô lập |
| Nghi ngờ có cơ sở | User phủ nhận phiên, có thay đổi quyền không có hồ sơ | Ưu tiên hạn chế đường quản trị và kiểm tra danh tính |
| Đã xác nhận hành vi trái phép | Cấu hình bị sửa hoặc quyền được cấp bởi phiên không hợp lệ | Cô lập, thu hồi và rà soát phạm vi ngay |
| Mất tin cậy rộng hơn | Có chứng cứ xâm nhập host, database hoặc hệ thống triển khai | Mở rộng ứng phó ra ngoài tài khoản Keycloak |

Ghi rõ điều gì đã biết, điều gì là giả thuyết và điều gì chưa kiểm chứng. Thời điểm thấy cảnh báo không nhất thiết là thời điểm bắt đầu bị chiếm.

## 3. Xác định đúng phạm vi quyền

### 3.1. Quản trị viên không phải một loại quyền duy nhất

| Loại chủ thể | Phạm vi cần điều tra |
| --- | --- |
| User có `admin` trong master realm | Có thể quản trị mọi realm trên hệ thống theo mô hình quyền của Keycloak |
| Admin từ master chỉ được cấp một số realm | Các realm và thao tác được cấp thực tế |
| Realm admin của realm nghiệp vụ | Realm đó và những hệ thống bị ảnh hưởng qua cấu hình/credentials của realm |
| Admin được ủy quyền hạn chế | Đối tượng và thao tác mà permission/role cho phép |
| Service account có quyền quản trị | Client credentials, quy trình tự động và các realm được quản trị |

Keycloak phân biệt superuser ở master realm và quản trị viên theo realm; quyền còn có thể đi qua group và composite role. Không suy phạm vi chỉ từ tên tài khoản hoặc việc nó mở được Admin Console. [Quyền quản trị trong Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_per_realm_admin_permissions)

Tài khoản nằm trong master realm không tự động có mọi quyền. Ngược lại, một tài khoản tên “automation-reader” vẫn có thể nguy hiểm nếu được cấp quyền rộng ngoài tên gọi.

### 3.2. Vẽ chuỗi ảnh hưởng

```mermaid
flowchart TD
    A[Chủ thể quản trị bị chiếm] --> R[Quyền hiệu lực và realm]
    R --> U[User, group, role và credentials]
    R --> C[Client, service account và secret]
    R --> F[Flow, MFA và recovery]
    R --> I[Identity provider và federation]
    R --> K[Khóa và cấu hình tin cậy]
    R --> E[Audit và cấu hình vận hành liên quan]
    U --> D[Phiên và dữ liệu ở ứng dụng]
    C --> D
    I --> D
    K --> D
```

Điều tra cả đối tượng mà chủ thể có thể tác động và những thay đổi đã xảy ra. Có quyền đọc một secret không chứng minh secret đã bị lấy, nhưng nếu không thể loại trừ việc truy cập thì phải đưa nó vào quyết định thay thế credentials theo phạm vi rủi ro.

## 4. Ưu tiên ban đầu: có kênh quản trị sạch

Không xử lý bằng chính trình duyệt hoặc máy trạm đang bị nghi lấy cookie/credentials. Dùng thiết bị và kênh truy cập được tin cậy; xác minh danh tính người vận hành qua kênh đã biết.

Trước khi khóa tài khoản hoặc thu hẹp mạng, xác nhận có ít nhất một đường quản trị phục hồi hợp lệ do nhóm ứng phó kiểm soát. Đường đó có thể là tài khoản khẩn cấp đã chuẩn bị, tài khoản quản trị khác đã được xác minh hoặc quyền truy cập hạ tầng để thực hiện quy trình recovery chính thức.

Các nguyên tắc:

- Quyền xử lý sự cố phải được giới hạn về người dùng, nguồn mạng và thời gian.
- Không chia sẻ một access token quản trị qua chat để nhiều người cùng thao tác.
- Ghi lại chủ thể và mục đích của các thay đổi ứng phó để phân biệt với hành vi tấn công.
- Hạn chế thay đổi không liên quan trong thời gian điều tra để giảm nhiễu.
- Không tạo một tài khoản quản trị tạm rồi để tồn tại như quyền thường trực.

Nếu đang có thao tác phá hoại hoặc mở rộng quyền, ưu tiên ngăn tác động tiếp diễn. Thu thập bằng chứng tối thiểu và bảo toàn nguồn log có thể thực hiện trong khi tổ chức cô lập; không chờ hoàn thành mọi báo cáo mới hạn chế truy cập.

Cách phối hợp phát hiện, ứng phó và phục hồi phải được chuẩn bị từ trước như một phần quản trị rủi ro, không chỉ là một chuỗi thao tác kỹ thuật lúc sự cố xảy ra. [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final)

## 5. Cô lập đường quản trị ở lớp ngoài Keycloak

### 5.1. Chặn đúng bề mặt quản trị

Nếu có quyền quản trị hạ tầng độc lập, giới hạn đường Admin Console và Admin REST API chỉ còn nguồn xử lý sự cố đã xác minh. Với sự cố liên quan master realm, xem xét cả đường xác thực của realm quản trị theo thiết kế của tổ chức.

Hướng dẫn reverse proxy của Keycloak khuyến nghị chỉ mở nội bộ `/admin/` và, trong mô hình master realm mặc định, giới hạn `/realms/master/` khỏi public internet. Khi có context path, phải tính cả prefix thực tế. [Các đường dẫn công khai và quản trị](https://www.keycloak.org/server/reverseproxy)

Một chính sách cô lập cần kiểm tra:

| Đường đi | Cần chứng minh |
| --- | --- |
| Hostname quản trị riêng | Chỉ nguồn đã cho phép truy cập được |
| Hostname đăng nhập công khai | Không còn một đường Admin API tương đương bị bỏ sót |
| Địa chỉ backend trực tiếp | Không thể đi vòng qua proxy/ingress |
| Các ingress/load balancer khác | Cùng thực thi chính sách cô lập |
| Context path và rewrite | Không tạo một route thay thế ngoài phạm vi kiểm soát |
| Nguồn xử lý sự cố | Vẫn có đường quản trị hợp lệ và được giám sát |

Chỉ ẩn link tới Admin Console hoặc chặn trang console không chặn được token đang gọi Admin REST API.

### 5.2. Hostname quản trị không tự tạo cách ly

`hostname-admin` giúp xác định URL quản trị, nhưng không tự ngăn Admin REST API được truy cập qua frontend URL. Hạn chế truy cập cần được thực thi ở proxy/lớp mạng phù hợp. [Giới hạn của hostname-admin](https://www.keycloak.org/server/hostname)

Đây là điểm cần kiểm chứng bằng request thực tế từ nguồn được phép và nguồn bị chặn. Không coi việc đổi domain quản trị là bằng chứng đã cô lập.

### 5.3. Giữ dịch vụ theo phạm vi rủi ro

Ưu tiên cô lập đường quản trị khi có thể giữ các luồng nghiệp vụ an toàn. Tuy nhiên, nếu attacker vẫn có đường phát hành token hoặc thay đổi cấu hình gây hại, có thể cần hạn chế thêm một realm, client hoặc nhóm dịch vụ.

Ghi rõ lựa chọn và tác động: ai bị yêu cầu đăng nhập lại, tích hợp nào bị dừng, liệu còn token cũ tại API và có đường phục hồi nào. Không tắt toàn bộ hệ thống chỉ vì đó là thao tác dễ làm nhất, cũng không giữ mọi truy cập mở khi chưa kiểm soát được đường quản trị.

## 6. Thu hồi chủ thể và phương tiện truy cập

### 6.1. Bốn hành động khác nhau

| Hành động | Mục tiêu | Giới hạn cần nhớ |
| --- | --- | --- |
| Disable tài khoản | Ngăn đăng nhập mới theo trạng thái user | Không phải bằng chứng mọi token/phiên ở mọi dịch vụ đã vô hiệu |
| Thu hồi quyền quản trị | Loại bỏ khả năng quản trị qua role/permission | Cần xét group, composite và chủ thể khác được cấp quyền |
| Kết thúc phiên | Ngắt phiên liên quan và khả năng tiếp tục theo thiết kế | Phải xét phiên online, offline và phiên cục bộ ứng dụng |
| Thay credentials | Loại bí mật hoặc yếu tố đã bị lộ/đăng ký trái phép | Không tự xóa quyền duy trì qua một tài khoản khác |

Với tài khoản đã xác nhận bị chiếm, có thể disable và thu hồi quyền theo phạm vi ứng phó, kết thúc phiên và xử lý credentials sau khi có kênh quản trị sạch. Giữ định danh và dữ liệu cần điều tra; xóa user ngay lập tức có thể làm mất quan hệ hoặc khó đối chiếu bằng chứng.

### 6.2. Kiểm tra quyền hiệu lực

Rà soát:

- Role gán trực tiếp cho user.
- Role được cấp qua group và group kế thừa.
- Composite role có chứa quyền quản trị.
- Permission quản trị được ủy quyền trên user/client/realm cụ thể.
- Quyền mà attacker vừa cấp cho user hoặc service account khác.
- Những thay đổi ở nguồn federation hoặc broker làm quyền quay trở lại khi đăng nhập.

Chỉ bỏ một direct role mà quyền vẫn đi qua group không đạt mục tiêu. Đổi tên tài khoản cũng không thay đổi quyền của nó.

### 6.3. Phiên online, refresh và offline access

Dùng khả năng quản lý phiên của đúng phiên bản Keycloak để kết thúc các phiên liên quan, rồi kiểm chứng kết quả. Admin REST API có thao tác user logout; API và giao diện còn có các thao tác đối với consent/offline access theo phạm vi cụ thể. Đối chiếu tên realm, user ID và client ID nội bộ trước khi gọi. [User sessions và consent trong Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html)

Không giả định logout online tự thu hồi mọi offline token. Offline access được thiết kế có vòng đời khác phiên SSO online, vì vậy phải kiểm kê và xử lý riêng nếu chủ thể hoặc client bị ảnh hưởng có khả năng đó.

Kiểm tra sau thu hồi:

```text
Đăng nhập mới bằng tài khoản bị cô lập -> bị từ chối
Refresh dựa vào phiên bị thu hồi -> không tiếp tục cấp quyền ngoài dự kiến
Offline access thuộc phạm vi -> đã bị xử lý và kiểm chứng riêng
Admin API từ nguồn bị chặn -> không thể tiếp cận theo chính sách cô lập
```

Không dùng token bị lấy cắp thật trong một công cụ bên ngoài để kiểm tra. Khi cần xác minh hành vi thu hồi, dùng phương pháp kiểm thử nội bộ được kiểm soát và tránh đưa credentials vào log.

### 6.4. Access token đã phát hành

Resource server xác minh JWT cục bộ có thể còn chấp nhận token đã phát hành tới khi hết hạn nếu không có cơ chế trạng thái/thu hồi bổ sung. Hành vi tại Admin API của Keycloak và tại một API nghiệp vụ không nhất thiết giống nhau.

Với not-before/revocation policy, phải xác định thành phần nào thực sự thực thi. Không mặc định một thư viện JWT bất kỳ sẽ biết mốc thu hồi mới chỉ vì Keycloak đã cập nhật chính sách. Nếu cần chặn nhanh, có thể cần biện pháp tại gateway/resource server hoặc cơ chế kiểm tra trạng thái đã được thiết kế.

Trong khi chưa chứng minh các token cũ đã hết tác dụng, giữ lớp cô lập bên ngoài đối với bề mặt quản trị. Đây là lý do đổi mật khẩu rồi mở lại Admin API ngay là kết luận quá sớm.

## 7. Khôi phục và thay credentials một cách đáng tin cậy

### 7.1. Đừng chỉ đổi mật khẩu

Xem những yếu tố attacker có thể đã kiểm soát:

| Thành phần | Điều cần rà soát |
| --- | --- |
| Mật khẩu quản trị | Đã lộ, bị reset hay bị tái sử dụng ở nơi khác? |
| OTP/WebAuthn/passkey | Có credential mới không thuộc chủ tài khoản? |
| Recovery codes | Có khả năng bị đọc, tái tạo hoặc sử dụng trái phép? |
| Email/recovery path | Địa chỉ có bị đổi hoặc tài khoản email có bị chiếm? |
| Federated identity link | Có liên kết ngoài dự kiến tới IdP khác? |
| Phiên máy trạm | Cookie/token có thể tiếp tục bị lấy sau khi reset? |

Xác minh chủ tài khoản qua kênh tin cậy rồi đăng ký lại các yếu tố cần thiết. Không gửi credentials mới qua email hoặc máy trạm vẫn đang bị nghi ngờ bị kiểm soát.

Nếu nguồn danh tính nằm ở LDAP hoặc IdP khác, phối hợp xử lý ở nguồn có thẩm quyền. Reset một giá trị cục bộ trong Keycloak không tự sửa tài khoản nguồn hoặc phiên ở IdP bên ngoài.

### 7.2. Service account và automation

Nếu bị chiếm là service account, tập trung vào client credentials, khóa, grant được cho phép, role và pipeline sử dụng nó. Service account không được bảo vệ bằng việc buộc một người dùng nhập OTP ở Browser flow.

Nếu client secret hoặc private key có khả năng bị lộ, thay thế theo quy trình triển khai phù hợp, xác nhận mọi instance đã nạp credentials mới và loại bỏ credentials cũ theo chính sách. Trong thời gian chuyển tiếp, quyền quản trị của client phải được giới hạn hoặc client bị vô hiệu hóa nếu cần ngăn tác động tiếp diễn.

Không chỉ regenerate secret rồi giữ nguyên một pipeline có thể tiếp tục làm lộ secret mới. Kiểm tra kho secrets, CI/CD, máy chạy tác vụ và quyền đọc credentials.

### 7.3. Recovery khi không còn admin hợp lệ

Keycloak có quy trình bootstrap/recovery tạo user hoặc service account quản trị tạm. Việc dùng lệnh recovery phải tuân thủ điều kiện của đúng phiên bản, cấu hình database và trạng thái các node; đây không phải cách tạo thêm admin trong khi bỏ qua mọi bước vận hành. [Bootstrap và recovery admin chính thức](https://www.keycloak.org/server/bootstrap-admin-recovery)

Một trình tự kiểm soát cần có:

1. Xác minh quyền hạ tầng và máy thực thi là đáng tin cậy.
2. Bảo toàn dữ liệu/log liên quan và xác định ảnh hưởng của cửa sổ bảo trì.
3. Thực hiện recovery theo tài liệu phiên bản, bao gồm yêu cầu dừng các node khi dùng công cụ yêu cầu thao tác offline.
4. Tạo lại đường quản trị an toàn với quyền cần thiết và MFA/chính sách phù hợp.
5. Xóa thủ công tài khoản/service account tạm sau khi đã khôi phục quyền quản trị bền vững.
6. Kiểm tra không còn bootstrap credentials hoặc secret tạm trong cấu hình triển khai.

Không sửa trực tiếp bảng cơ sở dữ liệu để tự gán quyền theo một đoạn hướng dẫn không phù hợp phiên bản. Nó có thể làm mất tính nhất quán, bỏ sót cấu trúc liên quan và khó đối chiếu audit.

## 8. Bảo toàn bằng chứng và dựng timeline

### 8.1. Những nguồn cần giữ

| Nguồn | Câu hỏi có thể hỗ trợ |
| --- | --- |
| User events | Đăng nhập, lỗi, thay đổi credentials và hành vi phiên nào được ghi? |
| Admin events | Tài nguyên nào được tạo/sửa/xóa, bởi chủ thể nào? |
| Reverse proxy/ingress | Request từ đâu, tới path nào, lúc nào? |
| Hệ thống quan sát độc lập | Log có tiếp tục sau khi audit nội bộ bị thay đổi không? |
| Cấu hình/backup đã biết tốt | Những khác biệt nào xuất hiện trong thời gian nghi ngờ? |
| CI/CD, secret manager và hạ tầng | Có truy cập hoặc thay đổi ngoài Keycloak không? |
| Ứng dụng sử dụng danh tính | Có phiên, quyền hoặc thao tác nghiệp vụ bất thường không? |

Admin events ghi nhận thao tác quản trị qua Admin Console/REST khi tính năng audit được cấu hình. Include representation có thể thêm nội dung tài nguyên vào sự kiện; cần bảo vệ dữ liệu đó và không tự bật thu thập rộng mà chưa xét thông tin nhạy cảm. [Auditing admin events](https://www.keycloak.org/docs/latest/server_admin/index.html#_admin_events)

Nếu attacker có quyền quản trị audit, log trong Keycloak không nên là nguồn duy nhất được tin cậy. Việc không tìm thấy sự kiện có thể do chưa bật lưu, hết retention hoặc log bị ảnh hưởng; nó không chứng minh không có thay đổi.

### 8.2. Bảo quản có nguồn gốc

Bản thu thập cần có thời điểm, timezone, nguồn, người thực hiện và dấu kiểm tra tính toàn vẹn theo quy trình của tổ chức. Giữ bản gốc ở nơi được kiểm soát truy cập; phân tích trên bản làm việc. Backup/export có thể chứa secrets và dữ liệu cá nhân nên cần bảo vệ tương xứng.

Không xóa log hoặc khôi phục ghi đè trước khi xác định dữ liệu nào cần giữ, trừ khi ngăn tác động đang xảy ra đòi hỏi hành động khẩn cấp. Khi phải hành động trước, ghi lại quyết định và khoảng bằng chứng bị hạn chế.

### 8.3. Timeline phải có nhiều mốc

```text
T_last_good: mốc cấu hình/hoạt động cuối đã biết tốt
T_first_suspicious: dấu hiệu sớm nhất đang điều tra
T_first_confirmed: hành vi trái phép sớm nhất đã xác nhận
T_containment: lớp cô lập bắt đầu có hiệu lực
T_revocation: các thu hồi quan trọng được thực hiện
T_validation: kiểm thử chứng minh đường cũ bị chặn
T_recovery: mở lại truy cập theo giai đoạn
```

Không gộp `T_first_suspicious` và `T_first_confirmed` nếu chứng cứ khác mức tin cậy. Kiểm tra độ lệch đồng hồ giữa nguồn log trước khi xếp thứ tự các thao tác sát nhau.

## 9. Tìm các đường duy trì quyền truy cập

Sau khi chủ thể ban đầu bị cô lập, so sánh cấu hình hiện tại với baseline đáng tin cậy. Không chỉ tìm tài khoản được tạo sau cảnh báo; attacker có thể sửa một đối tượng đã tồn tại.

### 9.1. Danh tính và quyền

- User mới, user được bật lại hoặc credentials bị thay.
- Group được gắn admin role hoặc user được thêm vào group đó.
- Composite role bị mở rộng.
- Service account được cấp quyền quản trị.
- Quyền quản trị hạn chế bị nới rộng hoặc gán cho chủ thể khác.
- Hành vi impersonation và những tài khoản đích liên quan nếu có.

### 9.2. Client và token issuance

- Redirect URI, Web Origins hoặc post-logout redirect bị mở rộng.
- Client authentication hoặc grant bị thay đổi.
- Client secret, khóa xác thực client hoặc cấu hình service account được thêm/thay.
- Client scope, protocol mapper và role scope mapping bị sửa.
- Client dùng cho tự động hóa quản trị không có chủ sở hữu rõ ràng.

Một client cũ với secret mới và quyền lớn có thể tạo ra đường truy cập lâu dài mà không cần tài khoản quản trị ban đầu.

### 9.3. Flow, MFA và recovery

- Flow binding hoặc override của client bị đổi.
- Bước MFA, required action hoặc điều kiện xác thực bị hạ yêu cầu.
- Quy trình reset/recovery bị sửa.
- Cấu hình SMTP hoặc email của user bị thay.
- Session/token lifetime bị kéo dài ngoài baseline.

Không chỉ kiểm tra một trang flow có đúng tên hay không; đối chiếu nội dung thực thi và client đang sử dụng flow nào.

### 9.4. Nguồn danh tính và cấu hình tin cậy

- Identity provider mới hoặc URL/khóa của provider hiện có bị đổi.
- Mapper từ IdP hoặc LDAP cấp thêm quyền không chủ định.
- Federation configuration, sync mode hoặc nguồn dữ liệu bị thay.
- Cấu hình khóa ký/xác minh có khác baseline không.
- Event listener, cấu hình audit và những thành phần có khả năng xuất dữ liệu bị thay đổi.

Rà soát theo quyền mà attacker có thể thực hiện, không tự kết luận mọi loại thành phần đều bị sửa. Mỗi phát hiện phải có chủ thể/tài nguyên/thời điểm và mức chứng cứ.

## 10. Quyết định thay secrets và khóa theo phạm vi

### 10.1. Không đồng nhất admin compromise với mọi khóa đều bị lộ

Một tài khoản quản trị bị chiếm chưa tự chứng minh private key của realm đã bị lấy. Tuy nhiên, khả năng sửa cấu hình khóa hoặc quyền truy cập host/database có thể làm thay đổi đánh giá tin cậy.

| Bằng chứng/phạm vi | Hướng xử lý cần đánh giá |
| --- | --- |
| Chỉ phiên của admin bị lấy, chưa thấy truy cập secrets | Thu hồi phiên, phục hồi credentials và rà soát thay đổi/phạm vi quyền |
| Client secret có thể đã được đọc | Đưa client đó vào kế hoạch thay credentials và chặn credentials cũ |
| Bind/SMTP/IdP credentials có thể lộ | Thay ở hệ thống nguồn và cập nhật các bên dùng |
| Cấu hình khóa bị thay trái phép | Khôi phục trust và kiểm tra token/assertion do khóa liên quan tạo |
| Private key hoặc kho chứa khóa bị xâm nhập | Thực hiện quy trình compromised-key và phối hợp toàn bộ bên xác minh |
| Host/database/CI bị kiểm soát | Phục hồi trên nền tảng đáng tin cậy, không chỉ reset user |

Không xoay hàng loạt mọi secret mà không biết nơi sử dụng rồi tạo gián đoạn khó kiểm soát. Cũng không loại bỏ một secret khỏi phạm vi chỉ vì log chưa ghi nhận thao tác đọc khi khả năng quan sát không đầy đủ.

### 10.2. Khóa ký bị nghi lộ là một nhánh riêng

Khi xác nhận hoặc có cơ sở coi khóa ký bị lộ, cần phối hợp thay khóa và loại bỏ khóa không còn tin cậy theo hướng dẫn Keycloak, cùng kế hoạch cho JWKS cache và bên xác minh. Chỉ thêm khóa mới nhưng vẫn tin khóa bị lộ không loại bỏ khả năng chấp nhận dữ liệu do khóa cũ tạo.

Ngược lại, xóa khóa ngay có thể làm những token/assertion hợp lệ cũ bị từ chối và ảnh hưởng dịch vụ. Quyết định khẩn cấp cần được ghi cùng phạm vi và cách kiểm chứng. Không giả định mọi API sẽ tải lại JWKS tức thời khi Keycloak thay cấu hình.

## 11. Khôi phục cấu hình bằng baseline đáng tin cậy

Không khôi phục toàn bộ một snapshot chỉ vì nó có trước thời điểm cảnh báo. Cần đánh giá mốc snapshot có trước thời điểm xâm nhập thực sự hay không và những thay đổi hợp lệ nào sẽ bị mất.

Một cách phục hồi có kiểm soát:

1. Giữ bản trạng thái hiện tại để điều tra.
2. Xác định baseline từ quản lý cấu hình/backup đã được xác minh.
3. Phân loại khác biệt thành hợp lệ, trái phép và chưa rõ.
4. Loại bỏ hoặc sửa đối tượng trái phép theo thứ tự phụ thuộc.
5. Thay credentials liên quan mà không đưa bí mật cũ trở lại từ backup.
6. Kiểm thử trên môi trường phục hồi trước khi mở phạm vi truy cập rộng hơn nếu điều kiện cho phép.
7. Đối chiếu trạng thái sau thay đổi với mục tiêu và log ứng phó.

Nếu host/runtime bị mất tin cậy, một cấu hình realm sạch trên cùng nền tảng bị xâm nhập chưa đủ. Cần phục hồi từ nền tảng và chuỗi triển khai đáng tin cậy, đồng thời điều tra quyền hạ tầng đã bị ảnh hưởng.

## 12. Kiểm chứng cô lập và điều kiện mở lại

### 12.1. Kiểm tra từ nhiều phía

| Phép kiểm tra | Điều cần chứng minh |
| --- | --- |
| Nguồn ngoài danh sách quản trị | Không tới được Admin API/Console theo chính sách cô lập |
| Nguồn xử lý sự cố được phép | Quản trị viên sạch vẫn làm được thao tác cần thiết |
| Tài khoản ban đầu | Không đăng nhập hoặc lấy thêm quyền quản trị ngoài kế hoạch |
| Quyền kế thừa | Không còn đường group/composite cấp lại quyền đã thu hồi |
| Service account liên quan | Credentials và quyền cũ đã bị chặn theo phạm vi |
| Phiên/refresh/offline access | Không tiếp tục duy trì quyền ngoài quyết định ứng phó |
| Cấu hình client/flow/IdP | Khớp baseline đã phê duyệt |
| Ứng dụng nghiệp vụ | Không giữ phiên/quyền trái phép theo cam kết thu hồi |
| Audit độc lập | Thao tác quản trị mới được ghi và quan sát được |

Dùng tài khoản và token thử nghiệm có kiểm soát để kiểm tra cơ chế; không phát tán credentials bị chiếm để “mọi người cùng xác minh”. Một phản hồi HTTP từ proxy cần được phân biệt với phản hồi xác thực/ủy quyền từ Keycloak để biết lớp nào đang ngăn truy cập.

### 12.2. Cổng quyết định mở lại

Chỉ mở lại theo giai đoạn khi có cơ sở rằng:

- Đường xâm nhập hoặc điều kiện cho phép chiếm tài khoản đã được xử lý trong phạm vi biết được.
- Chủ thể và credentials trái phép không còn quyền tiếp tục.
- Những thay đổi có khả năng duy trì quyền truy cập đã được rà soát và xử lý.
- Các token/phiên cũ đã bị chặn hoặc giới hạn còn lại đã được xác định rõ.
- Đường quản trị mới có MFA, quyền tối thiểu và giới hạn mạng phù hợp.
- Giám sát tăng cường có thể phát hiện lại hành vi quan trọng.

Không dùng “không thấy thêm cảnh báo trong vài phút” làm bằng chứng duy nhất. Thời gian quan sát và phạm vi mở lại cần dựa trên rủi ro, mức chứng cứ và khả năng phát hiện.

## 13. Mẫu hồ sơ ứng phó

```text
Incident ID:
Người điều phối:
Thời điểm và timezone:

Chủ thể bị ảnh hưởng:
Realm và quyền hiệu lực:
Dấu hiệu đã xác nhận:
Giả thuyết đang điều tra:
Khoảng thời gian cần rà soát:

Biện pháp cô lập:
    đối tượng/đường dẫn/nguồn mạng
    thời điểm có hiệu lực
    người thực hiện
    kết quả kiểm chứng

Thu hồi và phục hồi:
    user, role, group, session, client, credentials
    trạng thái trước/sau
    bằng chứng không chứa bí mật

Đối tượng thay đổi trái phép:
Secrets/khóa trong phạm vi đánh giá:
Ảnh hưởng tới dịch vụ và người dùng:
Giới hạn bằng chứng:
Điều kiện mở lại:
Việc còn phải làm và người phụ trách:
```

Hồ sơ phải phân biệt hành vi attacker với thao tác do nhóm ứng phó thực hiện. Ghi nhận quyết định không thay một secret hoặc không thu hồi cả realm cũng quan trọng nếu quyết định đó dựa trên chứng cứ và giới hạn đã đánh giá.

## 14. Tình huống minh họa

Một quản trị viên của realm `workforce` phát hiện MFA của mình bị thay đổi. Admin events cho thấy phiên cùng chủ thể đã tạo một client có service account và cấp role quản trị. Chưa có chứng cứ host hoặc database bị xâm nhập.

Trình tự hợp lý:

1. Dùng máy sạch và admin khác đã xác minh, đồng thời giới hạn đường quản trị tại ingress.
2. Bảo toàn log liên quan và trạng thái user/client mới.
3. Disable tài khoản bị chiếm, thu hồi quyền/phiên và kiểm tra offline access theo phạm vi.
4. Vô hiệu hóa chủ thể service account trái phép và xử lý credentials/quyền của nó.
5. Rà soát khoảng thời gian liên quan để tìm những thay đổi client, flow, IdP, group và role khác.
6. Phục hồi credentials của chủ tài khoản qua kênh tin cậy, xác minh thiết bị và email recovery.
7. Kiểm tra quyền cũ không dùng được, cấu hình mới khớp baseline và đường quản trị chỉ mở cho nguồn được phép.
8. Mở lại từng phần kèm giám sát, ghi rõ điều gì chưa chứng minh được.

Nếu chỉ đổi mật khẩu user ban đầu, service account mới có thể vẫn là đường quản trị. Nếu chỉ xóa client mới mà không kiểm tra phiên và credentials của admin, attacker vẫn có thể tiếp tục sửa cấu hình. Tình huống cho thấy cần xử lý cả chủ thể, phương tiện truy cập và thay đổi đã để lại.

## 15. Bài thực hành

Trên realm và hạ tầng thử nghiệm, mô phỏng một thay đổi trái phép bằng tài khoản kiểm thử có phạm vi rõ ràng; không dùng tài khoản quản trị sản xuất.

Chuẩn bị hai admin thử nghiệm, một client và log độc lập. Đưa vào kịch bản một quyền gán qua group và một service account để buộc người học kiểm tra quyền hiệu lực thay vì chỉ direct roles.

Thực hiện:

1. Phân loại dấu hiệu và xác định phạm vi quyền của chủ thể giả lập bị chiếm.
2. Lập bảng các đường truy cập quản trị, gồm frontend URL và backend trực tiếp nếu có.
3. Thiết kế cô lập còn giữ kênh quản trị sạch; thử nguồn được phép và nguồn bị chặn.
4. Thu hồi các phương tiện truy cập của chủ thể thử nghiệm trong phạm vi bài lab.
5. Tìm quyền kế thừa và chủ thể mới còn có thể quản trị.
6. Đối chiếu cấu hình, phiên và audit trước/sau.
7. Viết điều kiện mở lại cùng giới hạn của kết quả.

Bài thực hành đạt yêu cầu khi người học chứng minh được đường quản trị trái phép đã bị chặn, quyền không quay lại qua nguồn khác và dữ liệu cần điều tra được giữ có nguồn gốc. Kết quả cũng phải chỉ ra phần chưa kiểm chứng, đặc biệt là token cũ ở resource server, offline access và phạm vi tin cậy của hạ tầng.
