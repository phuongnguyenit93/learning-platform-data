# Dữ liệu người dùng, phiên và yêu cầu riêng tư

## Mục tiêu và phạm vi

Keycloak tập trung nhiều thông tin nhạy cảm: danh tính, credential, quan hệ tổ chức, phiên đăng nhập và hoạt động xác thực. Việc tập trung giúp quản lý truy cập nhất quán, đồng thời tạo trách nhiệm xác định rõ dữ liệu được thu thập, chia sẻ, giữ lại và xóa ở đâu.

Bài học thuộc chương **Dữ liệu và cấu hình**, giúp bạn:

- Lập bản đồ dữ liệu người dùng, phiên, token và sự kiện trong hệ thống Keycloak.
- Phân biệt thời gian hiệu lực xác thực với thời gian lưu dữ liệu.
- Giảm dữ liệu hồ sơ và claim được chia sẻ cho ứng dụng.
- Thiết kế quy trình tiếp nhận yêu cầu truy cập, sửa hoặc xóa dữ liệu theo chính sách áp dụng.
- Phối hợp Keycloak với LDAP, IdP ngoài, ứng dụng, log và backup.
- Kiểm chứng việc hạn chế truy cập và xử lý dữ liệu thay vì chỉ nhìn một nút xóa tài khoản.

Ví dụ sử dụng một nền tảng học tập đa tenant với học viên, giảng viên và nhân viên hỗ trợ. Nội dung tập trung kiến trúc, bảo mật và vận hành chung, độc lập ngôn ngữ/framework. Yêu cầu pháp lý và thời hạn cụ thể phải được xác định theo phạm vi hoạt động, vai trò của tổ chức và quy trình riêng tư đã được phê duyệt.

## 1. Bắt đầu bằng bản đồ dữ liệu

### 1.1. Một người có nhiều bản biểu diễn

Một học viên có thể có:

- Hồ sơ local trong Keycloak.
- Tài khoản nguồn trong LDAP hoặc IdP ngoài.
- Quan hệ liên kết giữa tài khoản nguồn và tài khoản broker.
- Phiên SSO, client session, offline grant và token tại ứng dụng.
- Hồ sơ học tập, hóa đơn hoặc nội dung do người đó tạo trong các dịch vụ nghiệp vụ.
- Dấu vết trong user events, admin events, log proxy, SIEM và hệ thống hỗ trợ.
- Bản sao trong export, snapshot và backup.

Xóa hoặc sửa một bản không tự chứng minh các bản còn lại đã được xử lý.

```mermaid
flowchart LR
    S[LDAP / IdP nguồn] --> K[Keycloak]
    K --> A[Ứng dụng / API]
    K --> E[Sự kiện / Log / SIEM]
    K --> B[Database backup / Export]
    A --> D[Dữ liệu nghiệp vụ]
    A --> L[Log và backup ứng dụng]
```

Mỗi mũi tên cần có mục đích, dữ liệu được truyền, bên nhận, quyền đọc và chính sách lưu phù hợp.

### 1.2. Các nhóm dữ liệu cần kiểm kê

| Nhóm | Ví dụ | Vấn đề cần quản lý |
|---|---|---|
| Hồ sơ | Username, email, tên, ngôn ngữ, thuộc tính tùy chỉnh | Tính cần thiết, nguồn sở hữu, quyền xem/sửa |
| Quan hệ truy cập | Role, group, tenant, membership | Thẩm quyền cấp, độ chính xác, dữ liệu có thể suy ra tổ chức |
| Credential | Dữ liệu xác thực mật khẩu, OTP, recovery, WebAuthn metadata | Bảo vệ nghiêm ngặt, không xuất nhầm, vòng đời thu hồi |
| Liên kết danh tính | IdP alias, external subject, liên kết tài khoản | Khả năng tương quan một người giữa hệ thống |
| Phiên | Thời điểm, client liên quan, trạng thái, thông tin nguồn theo cấu hình | Thời hạn, nơi lưu và người được quan sát |
| Token/assertion | Subject, email, role, tenant và claim được mapper thêm | Ai nhận, thời hạn, sao chép và log ngoài ý muốn |
| Sự kiện/audit | Đăng nhập, thất bại, thay đổi hồ sơ, hành động quản trị | Mục đích an ninh, retention và truy cập |
| Bản sao | Realm export, database backup, snapshot, dump | Phạm vi dữ liệu, bảo vệ, phục hồi và lịch hết hạn |

Hash mật khẩu, subject hoặc một mã định danh thay email không tự làm dữ liệu trở thành ẩn danh. Nếu còn có khả năng liên kết với người hoặc tài khoản, cần xem xét nó trong mô hình dữ liệu cá nhân của tổ chức.

## 2. Mục đích xử lý phải rõ trước khi chọn thời hạn

### 2.1. Thu thập vừa đủ

Keycloak cần dữ liệu để xác thực, liên kết danh tính và cấp quyền. Nó không nhất thiết cần toàn bộ hồ sơ học tập, giấy tờ, thông tin sức khỏe hoặc lịch sử hành vi của sản phẩm.

Với mỗi thuộc tính, hỏi:

```text
Dùng cho quyết định xác thực/phân quyền nào?
Client hoặc đội vận hành nào thực sự cần?
Nguồn nào có thẩm quyền cập nhật?
Có thể dùng tham chiếu thay vì sao chép dữ liệu chi tiết không?
Khi mục đích kết thúc, xử lý giá trị và bản sao thế nào?
```

Không lưu dữ liệu nhạy cảm vào một custom attribute chỉ vì thao tác thêm field dễ. Một thuộc tính có thể đi vào token, event representation, export hoặc các tích hợp sau này nếu cấu hình thay đổi.

### 2.2. Xác định yêu cầu riêng tư trong bối cảnh áp dụng

Một khung thường gặp gồm giới hạn mục đích, giảm thiểu dữ liệu, độ chính xác, thời hạn lưu, an toàn và trách nhiệm giải trình. Khi GDPR áp dụng, Điều 5 và các điều về quyền của chủ thể dữ liệu là nguồn tham chiếu chính thức; quyền xóa có điều kiện và ngoại lệ, không phải lệnh xóa mọi bản ghi trong mọi trường hợp. Xem [Regulation (EU) 2016/679 trên EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679).

Không coi một cấu hình Keycloak là bằng chứng tự động đáp ứng mọi quy định. Chủ sở hữu dữ liệu và nhóm phụ trách riêng tư cần xác định mục đích, căn cứ, thời hạn, trường hợp giữ lại và người nhận phù hợp với hoạt động thực tế.

Trong nền tảng học tập, dữ liệu danh tính đăng nhập và dữ liệu chứng nhận/kết quả học tập có thể có mục đích lưu khác nhau. Cần thiết kế ranh giới thay vì buộc mọi dữ liệu dùng chung một nút “xóa tài khoản”.

## 3. Phiên, token và lịch sử là các vòng đời khác nhau

### 3.1. Phân biệt những gì đang tồn tại

| Thành phần | Vai trò | Khi hết hạn/kết thúc chưa chứng minh điều gì? |
|---|---|---|
| Authentication session | Trạng thái của quá trình xác thực đang diễn ra | Không chứng minh hồ sơ hoặc sự kiện đã bị xóa |
| User SSO session | Ghi nhớ lần đăng nhập và các client tham gia | Không xóa dữ liệu ứng dụng hoặc mọi token đã phát hành |
| Client session | Trạng thái liên quan ứng dụng trong phiên | Không tự xóa bản sao claim tại client |
| Access token | Mang quyền/claim cho bên nhận trong thời hạn | Hết hiệu lực không làm chuỗi token biến mất khỏi log/cache/backup |
| Refresh token | Cho phép lấy token mới theo chính sách | Không phải bản sao đầy đủ của dữ liệu người dùng |
| Offline access | Cho phép truy cập theo vòng đời offline được cấp | Không mặc định kết thúc theo logout trình duyệt |
| User/admin events | Lịch sử hoạt động phục vụ mục đích đã chọn | Không tự hết hạn theo session timeout |

Tài liệu quản trị Keycloak mô tả phiên, timeout và offline access trong [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/). Cần xem cả override của client và cấu hình realm, không chỉ một con số SSO timeout.

### 3.2. Không giả định phiên chỉ nằm trong bộ nhớ

Các phiên bản và tính năng Keycloak có cách lưu trạng thái khác nhau. Hướng dẫn hiện hành mô tả phiên người dùng được lưu bền mặc định, cùng các chế độ và thay đổi theo release. Xem [Keycloak: Configuring distributed caches](https://www.keycloak.org/server/caching).

Vì vậy, restart cụm không phải quy trình xóa phiên hoặc dữ liệu riêng tư. Cũng không được suy dữ liệu đã mất chỉ vì cache trên một node không còn entry.

Bản đồ dữ liệu cần ghi trạng thái nào ở database, cache, client và nguồn ngoài với cấu hình đang triển khai thực tế.

### 3.3. Logout không đồng nghĩa thu hồi mọi access token

Một API xác minh JWT cục bộ có thể tiếp tục chấp nhận access token còn hạn nếu không có cơ chế thu hồi bổ sung được tích hợp. Đăng xuất tại Keycloak cũng không tự xóa hồ sơ ở ứng dụng.

Keycloak lưu ý thao tác sign out all active sessions không tự thu hồi các access token còn hiệu lực trong mọi kiểu client. Cần kiểm tra cơ chế logout/revocation thực tế của từng bên nhận; xem [Keycloak: Managing user sessions](https://www.keycloak.org/docs/latest/server_admin/).

Đối với một yêu cầu ngừng truy cập hoặc sự cố tài khoản, cần tách kế hoạch kết thúc phiên, xử lý refresh/offline access và hiệu lực access token tại API. Đối với yêu cầu xóa dữ liệu, còn cần xử lý dữ liệu lưu và các bản sao.

## 4. Giảm dữ liệu chia sẻ qua token và giao thức

### 4.1. Chỉ đưa claim cần thiết cho đúng client

Ví dụ:

| Client | Dữ liệu có thể cần | Dữ liệu cần hỏi lại vì sao phải nhận |
|---|---|---|
| Portal học viên | Subject, tên hiển thị, ngôn ngữ | Mã nhân sự nội bộ hoặc ghi chú hỗ trợ |
| API khóa học | Subject, quyền và tenant đã được quản lý | Địa chỉ nhà hoặc thông tin liên hệ chi tiết |
| Hệ thống báo cáo | Định danh phù hợp và quyền tác vụ | Toàn bộ group và mọi thuộc tính hồ sơ |
| Backoffice | Dữ liệu đúng chức năng quản trị | Credential và dữ liệu tenant ngoài phạm vi |

Protocol mapper và client scope phải được kiểm kê. Một scope mặc định gắn cho mọi client có thể làm dữ liệu đi rộng hơn dự kiến. Không dùng mapper “xuất mọi thuộc tính” như cách mặc định để hỗ trợ ứng dụng mới.

### 4.2. JWT ký không mặc định là dữ liệu được mã hóa

Một token có chữ ký vẫn có thể được bên cầm token đọc nội dung, tùy định dạng/cơ chế bảo vệ đang dùng. Không đặt dữ liệu vào claim với kỳ vọng nó bí mật chỉ vì chuỗi trông khó đọc.

Mỗi lần token được gửi tới ứng dụng, dữ liệu có thể được sao chép vào session, log hoặc kho phân tích của ứng dụng đó. Giảm claim tại nguồn giúp giảm phạm vi bản sao, nhưng không xử lý hồi tố những bản đã được phát hành.

### 4.3. Quyền User Profile không thay chính sách xuất dữ liệu

Ẩn một thuộc tính khỏi màn hình hồ sơ không tự bảo đảm nó vắng trong token, UserInfo hoặc SAML assertion. Cần kiểm tra riêng quyền quản lý hồ sơ và các mapper xuất dữ liệu.

Ngược lại, cho người dùng xem một thuộc tính không có nghĩa họ được sửa nó. Các giá trị ảnh hưởng quyền như tenant, trạng thái nhân viên hoặc entitlement cần nguồn cấp đáng tin cậy, dù có thể được hiển thị để người dùng hiểu tài khoản của mình.

## 5. Retention: lập lịch cho từng lớp dữ liệu

### 5.1. Một bảng retention cần nhiều hơn con số ngày

| Nhóm dữ liệu | Mục đích | Điểm bắt đầu tính | Hành động khi hết hạn | Chủ sở hữu |
|---|---|---|---|---|
| Phiên hoạt động | Duy trì đăng nhập hợp lệ | Theo idle/max và chính sách client | Kết thúc phiên theo cơ chế hỗ trợ | Nhóm danh tính |
| Offline grant | Tác vụ được ủy quyền dài hạn | Theo vòng đời grant và hoạt động | Thu hồi/hết hạn theo chính sách | Nhóm danh tính + client |
| User events | Phát hiện và điều tra an ninh | Thời điểm sự kiện | Xóa/hết hạn theo chính sách | Nhóm an ninh |
| Admin events | Trách nhiệm quản trị | Thời điểm thao tác | Xử lý theo lịch/ngoại lệ được duyệt | Nhóm vận hành |
| Log/SIEM | Quan sát và điều tra | Thời điểm thu thập | Xóa/giảm nhận dạng theo mục đích | Đơn vị nhận log |
| Export tạm | Xử lý yêu cầu hoặc migration | Khi tạo/hoàn thành công việc | Hủy bản tạm theo lịch | Người thực hiện |
| Backup | Khôi phục sự cố | Điểm sao lưu | Hết hạn và tiêu hủy theo vòng đời | Nhóm database/backup |

Thời hạn phải có lý do và khả năng thực thi. Không có một giá trị mặc định phù hợp cho mọi hệ thống hay mọi loại dữ liệu.

### 5.2. Event expiration không quản lý mọi bản sao

Keycloak cho phép cấu hình lưu user events, loại sự kiện và thời gian lưu tương ứng. Hướng dẫn thao tác nằm trong [Keycloak: Auditing user events](https://www.keycloak.org/docs/latest/server_admin/).

Thời gian hết hạn tại Keycloak không tự áp dụng cho log proxy, event listener gửi ra ngoài, SIEM hoặc backup database. Nếu có admin event representation, cần đánh giá dữ liệu hồ sơ có thể xuất hiện trong nội dung đó.

Không xóa toàn bộ events của realm để xử lý yêu cầu của một người khi chưa xác định phạm vi và yêu cầu giữ lại. Một thao tác quá rộng có thể làm mất bằng chứng cần thiết của các đối tượng khác.

### 5.3. Retention phải có kiểm chứng và ngoại lệ

Theo dõi việc job cleanup thực sự chạy và dữ liệu cũ không còn trong hệ thống hoạt động ngoài chính sách. Những dữ liệu phải giữ theo một quyết định có thẩm quyền cần có phạm vi, người chịu trách nhiệm và thời điểm rà soát.

Giữ vô thời hạn vì “có thể cần sau này” không phải mô hình mục đích rõ ràng. Xóa tất cả không phân biệt cũng có thể phá yêu cầu điều tra hoặc nghĩa vụ lưu trữ hợp lệ. Thiết kế cần thể hiện quyết định, thay vì để dung lượng ổ đĩa quyết định vòng đời dữ liệu.

## 6. Tiếp nhận yêu cầu về dữ liệu người dùng

### 6.1. Xác minh danh tính với lượng dữ liệu tối thiểu

Một yêu cầu lấy dữ liệu có thể trở thành đường chiếm đoạt thông tin nếu chỉ dựa vào email tự nhận. Cần xác minh người yêu cầu và thẩm quyền phù hợp, đồng thời tránh thu thập thêm giấy tờ không cần thiết.

Với nền tảng đa tenant, xác định đúng realm/issuer và định danh tài khoản. Email hoặc tên có thể thay đổi, trùng hoặc được tái sử dụng. Giữ khóa đối chiếu nội bộ đúng ngữ cảnh, không tìm rồi xóa mọi tài khoản có chuỗi email giống nhau.

### 6.2. Phân loại yêu cầu

| Loại yêu cầu | Câu hỏi kỹ thuật |
|---|---|
| Truy cập/bản sao dữ liệu | Dữ liệu của người này nằm ở đâu và có dữ liệu người khác lẫn trong không? |
| Sửa/cập nhật | Nguồn nào có thẩm quyền, có bị LDAP/IdP ghi đè lại không? |
| Xóa | Phạm vi nào được xóa, phạm vi nào có căn cứ giữ và xử lý truy cập ra sao? |
| Hạn chế/ngừng một mục đích | Có thể tách xử lý mục đích đó khỏi chức năng đăng nhập không? |
| Rút một ủy quyền | Consent/grant nào, client nào và dữ liệu ngoài hệ thống nào cần phối hợp? |
| Chuyển giao dữ liệu nếu áp dụng | Định dạng, phạm vi và điều kiện nào đã được xác định? |

Không suy rằng mọi trường hợp đều có cùng quyền, cùng hạn xử lý hoặc cùng cách xác minh. Phần kỹ thuật phải thực hiện theo quyết định đã được người phụ trách chính sách xác định.

### 6.3. Theo dõi tiến độ có thể kiểm toán

Một hồ sơ yêu cầu nên có:

```text
Mã yêu cầu, loại yêu cầu và phạm vi đã xác nhận
Cách xác minh và kết quả, không lưu dư credential
Realm/issuer và định danh đối tượng
Hệ thống/nơi lưu liên quan và chủ sở hữu
Quyết định xử lý hoặc ngoại lệ có thẩm quyền
Các hành động, kết quả và lỗi cần xử lý tiếp
Bằng chứng giao dữ liệu/xóa/hạn chế theo phạm vi
Thời điểm hoàn thành và lịch xử lý bản sao còn lại
```

Hồ sơ yêu cầu cũng chứa dữ liệu cá nhân. Nó cần quyền truy cập và retention riêng, không trở thành một kho danh tính thứ hai lưu vĩnh viễn.

## 7. Cung cấp dữ liệu mà không xuất nhầm bí mật

### 7.1. Không dùng raw export làm gói trả lời mặc định

Realm export, Admin API response, database dump và log có mục đích khác nhau. Chúng có thể chứa cấu hình client, dữ liệu người khác hoặc vật liệu nhạy cảm ngoài phạm vi yêu cầu.

Cần tạo một gói dữ liệu theo phạm vi đã phê duyệt, gồm những trường cần cung cấp và thông tin giải thích phù hợp. Tránh vô tình gửi password hash, OTP seed, recovery secret, token đang dùng hoặc private key trong một bản xuất kỹ thuật.

Nếu cần mô tả credential, dữ liệu metadata như loại phương thức, nhãn hoặc thời điểm có thể phục vụ một mục đích nhất định mà không lộ vật liệu xác thực. Phạm vi chính xác phải được xác định trong quy trình, không để người vận hành tự gửi toàn bộ row.

### 7.2. Bảo vệ kênh giao và bản tạm

- Chỉ người được phép tạo và tải gói dữ liệu.
- Xác minh người nhận trước khi gửi.
- Dùng kênh có bảo vệ phù hợp, thời hạn truy cập và kiểm soát tải nếu thiết kế cần.
- Không gửi bearer token hoặc liên kết quản trị làm cách truy cập dữ liệu.
- Hủy file tạm, bản làm việc và bản sao trong ticket theo lịch.

Không cần đưa gói dữ liệu vào log để chứng minh đã giao. Giữ metadata và mã tương quan an toàn cho audit.

### 7.3. Export không bao phủ mọi trạng thái

Hướng dẫn Keycloak nêu giới hạn của realm import/export; một số dữ liệu như events và persisted sessions không được export theo cơ chế đó. Xem [Importing and exporting realms](https://www.keycloak.org/server/importExport).

Do vậy, có một file realm JSON không chứng minh đã thu thập đầy đủ dữ liệu của một người; cũng không chứng minh backup/restore bao phủ mọi trạng thái. Quy trình riêng tư cần dựa vào bản đồ dữ liệu, không chỉ một loại artifact.

## 8. Sửa dữ liệu phải theo nguồn sở hữu

### 8.1. Tài khoản local

Với dữ liệu local, dùng chức năng được hỗ trợ và quyền tối thiểu. Các trường định danh/liên hệ có thể cần xác minh lại hoặc ảnh hưởng đăng nhập/liên kết tài khoản; không coi đổi email tương đương đổi tên hiển thị.

Kiểm tra protocol mapper, client cache và dữ liệu ứng dụng sẽ cập nhật khi nào. Token đã cấp chứa giá trị cũ không tự thay nội dung sau một lần sửa hồ sơ.

### 8.2. LDAP và IdP ngoài

Nếu nguồn sở hữu là LDAP hoặc IdP, sửa local có thể bị đồng bộ ghi đè ở lần đăng nhập sau. Một trường local chỉ đọc tại Keycloak cũng có thể sửa được bởi chủ thể khác ở nguồn.

Cần ghi rõ nơi yêu cầu được thực thi, nơi nào là bản sao và cách kiểm tra sau đồng bộ. Không báo đã sửa hoàn toàn chỉ vì một trang Admin Console hiển thị giá trị mới trong vài phút.

### 8.3. Tránh tạo quyền ngoài ý muốn

Yêu cầu sửa dữ liệu không cho phép người dùng tự đổi tenant, role hoặc trạng thái đặc quyền. Có thể hiển thị giá trị và tiếp nhận phản hồi, nhưng thay đổi cần được nguồn có thẩm quyền xác nhận.

Tầng backend hỗ trợ hồ sơ không được chuyển toàn bộ JSON của người yêu cầu sang Admin API bằng một service account rộng quyền. Cần allowlist và kiểm tra đối tượng/hành động phù hợp từng loại yêu cầu.

## 9. Xóa hoặc hạn chế dữ liệu là quy trình nhiều hệ thống

### 9.1. Đừng đồng nhất disable, logout và delete

| Thao tác | Mục đích chính | Không tự chứng minh |
|---|---|---|
| Disable tài khoản | Ngăn một số đường đăng nhập theo chính sách | Dữ liệu đã xóa hoặc token cũ bị mọi API từ chối ngay |
| Logout/revoke session | Kết thúc phiên/ủy quyền trong phạm vi cơ chế | Hồ sơ/log/backup đã bị xóa |
| Xóa tài khoản qua chức năng hỗ trợ | Xử lý đối tượng người dùng theo provider và phiên bản | Dữ liệu nguồn/ứng dụng/SIEM/backup đã được xử lý |
| Giảm nhận dạng | Giảm khả năng liên kết trong phạm vi thiết kế | Tự động đạt ẩn danh không thể đảo ngược |

Không thực hiện sửa/xóa trực tiếp bảng nội bộ như một đường xử lý thông thường. Nó có thể bỏ qua provider, cache, quan hệ dữ liệu và audit.

### 9.2. Thứ tự xử lý tham khảo

1. Xác nhận đối tượng, phạm vi, quyết định xóa/hạn chế và những dữ liệu cần giữ có lý do.
2. Phối hợp nguồn danh tính để tránh tái tạo hoặc tiếp tục cấp quyền ngoài ý định.
3. Xử lý phiên, refresh/offline access và quyền truy cập theo nhu cầu đã xác định.
4. Thực hiện hành động trên Keycloak bằng cơ chế được hỗ trợ, với quyền và audit phù hợp.
5. Phối hợp dữ liệu ứng dụng, log, SIEM, export và hệ thống ngoài trong phạm vi.
6. Áp dụng lịch/biện pháp đối với backup và dữ liệu phải giữ lại.
7. Kiểm chứng kết quả, thử tái đồng bộ/tái đăng nhập theo thiết kế và ghi phần còn lại.

Đây là khung kỹ thuật, không phải một thứ tự bắt buộc cho mọi trường hợp. Một số hệ thống cần giữ mapping tối thiểu trong lúc điều phối để biết bản ghi nào thuộc người yêu cầu; cần bảo vệ mapping và xử lý nó theo chính sách.

### 9.3. Ngăn tài khoản tái xuất hiện từ federation

Nếu tài khoản LDAP/IdP vẫn hoạt động và provisioning vẫn cấp lại, xóa local có thể chỉ có tác dụng tạm thời. Lần đồng bộ hoặc đăng nhập sau có thể tạo một bản biểu diễn mới.

Ngược lại, hành vi xóa qua Keycloak đối với người dùng federation có thể phụ thuộc provider, chế độ và quyền. Không mặc định nó chỉ xóa local hoặc luôn xóa cả nguồn. Thử bằng tài khoản chuyên dùng và đối chiếu tài liệu của tích hợp đang triển khai.

Cần một quyết định lifecycle thống nhất giữa các bên: ngừng provision, ngừng truy cập hoặc xử lý bản ghi nguồn theo phạm vi được phép. Tránh tạo một danh sách chặn chứa dư dữ liệu và lưu mãi mà không có mục đích/thời hạn rõ.

### 9.4. Dữ liệu nghiệp vụ có quan hệ tham chiếu

Ứng dụng có thể tham chiếu subject vào khóa học, bình luận, chứng chỉ hoặc giao dịch. Xóa user Keycloak không tự quyết định phải xóa, giảm nhận dạng hay giữ từng bản ghi nghiệp vụ.

Chủ sở hữu nghiệp vụ và riêng tư cần định nghĩa cách xử lý, giữ tính toàn vẹn và giới hạn truy cập. Không tái gán nội dung của người cũ cho một người mới chỉ vì email được tái sử dụng.

## 10. Log, backup và nguy cơ dữ liệu quay lại

### 10.1. Các hệ thống nhận log có trách nhiệm riêng

Nếu Keycloak gửi sự kiện tới SIEM, request xóa tại Keycloak không tự gọi quy trình xóa ở SIEM. Tương tự, reverse proxy có thể ghi IP/URL và ứng dụng có thể ghi claim.

Cần danh sách bên nhận, khóa đối chiếu được bảo vệ và cơ chế xử lý theo chính sách từng kho. Không để một event listener trở thành kênh xuất toàn bộ hồ sơ ngoài mục đích.

### 10.2. Backup không phải datastore hoạt động bình thường

Với backup, xác định chính sách hết hạn, giới hạn truy cập, điều kiện khôi phục và cách xử lý các yêu cầu đã hoàn thành trước khi restore. Không hứa “đã xóa khỏi mọi backup” nếu thực tế chỉ xóa row trong database đang chạy.

Nếu phải giữ bản sao trong một thời hạn đã được duyệt, cần ghi rõ phạm vi và biện pháp ngăn dùng nó cho mục đích khác. Quyết định pháp lý/chính sách cần có thẩm quyền, không do tiện ích backup tự quyết.

### 10.3. Phục hồi có thể làm sống lại dữ liệu đã xử lý

Giả sử hôm nay đã hoàn thành một yêu cầu, ngày mai phục hồi snapshot của tuần trước. Tài khoản, phiên hoặc dữ liệu cũ có thể quay lại theo nội dung backup.

Runbook restore cần bước đối chiếu các quyết định lifecycle/riêng tư còn hiệu lực và áp dụng lại xử lý trước khi mở dịch vụ theo thiết kế. Danh sách đối chiếu cũng phải tối thiểu, có quyền và thời hạn, không trở thành một kho lưu vĩnh viễn mọi người từng yêu cầu xóa.

Thử diễn tập bằng dữ liệu tổng hợp: tạo tài khoản, thực hiện quy trình, restore bản cũ vào môi trường cách ly và kiểm tra bước ngăn tái xuất hiện hoạt động.

## 11. Phân quyền và khả năng quan sát

### 11.1. Chỉ cấp quyền dữ liệu cần thiết

Nhân viên hỗ trợ có thể cần xem trạng thái tài khoản hoặc phiên, nhưng không cần mọi thuộc tính hay khả năng impersonation. Tác vụ xử lý riêng tư cần quyền đủ dùng và có audit, tránh dùng credential quản trị toàn hệ thống cho mọi bước.

Với đa tenant, kiểm tra người thực hiện không đọc hoặc xử lý dữ liệu của tenant khác. User ID trong request không tự chứng minh actor có quyền thao tác lên đối tượng đó.

### 11.2. Chỉ số hữu ích mà không thành hệ thống theo dõi dư thừa

Có thể theo dõi:

- Số yêu cầu đang mở/hoàn thành theo nhóm và thời gian xử lý.
- Job cleanup/retention thành công hay thất bại.
- Tuổi bản export tạm và số bản quá lịch.
- Phạm vi kho dữ liệu đã đối chiếu và bước còn thiếu.
- Restore drill và kết quả áp dụng lại quyết định lifecycle.

Không dùng email, token hay dữ liệu cá nhân làm nhãn metrics. Không cần sao chép toàn bộ hồ sơ vào dashboard để biết một yêu cầu đã xử lý xong.

## 12. Ma trận nghiệm thu riêng tư

Dùng tài khoản và dữ liệu thử được kiểm soát. Không xóa tài khoản thật chỉ để chứng minh quy trình.

| Phép thử | Bằng chứng cần có |
|---|---|
| Lập bản đồ một tài khoản local | Tìm đúng hồ sơ, phiên, client liên quan và kho sự kiện |
| Tài khoản federation | Xác định nguồn, bản local, mapper và nguy cơ re-provision |
| Thu thập bản sao dữ liệu | Đúng đối tượng, không lẫn người khác hoặc vật liệu xác thực |
| Sửa dữ liệu local/nguồn | Sau login và sync, giá trị vẫn đúng theo thẩm quyền |
| Logout/revoke | Hiểu giới hạn access token và offline access tại từng client |
| Xóa/hạn chế | Hệ thống hoạt động và ứng dụng xử lý đúng phạm vi |
| Token/claim tối thiểu | Mỗi client chỉ nhận dữ liệu cần thiết |
| Event/log retention | Dữ liệu quá lịch được xử lý ở từng kho, không chỉ Keycloak |
| Đa tenant | Actor A không truy cập hoặc xử lý người của B ngoài thẩm quyền |
| Export tạm | Kênh giao, quyền tải và hủy bản tạm hoạt động |
| Restore bản cũ | Không mở lại tài khoản/dữ liệu trái quyết định còn hiệu lực |
| Trường hợp có dữ liệu phải giữ | Có quyết định, phạm vi truy cập và lịch rà soát rõ |

Một phép thử đạt cần đối chiếu trạng thái trước/sau và quyền thực tế. Một thông báo “user deleted” chưa thay thế được kết quả ở các hệ thống liên quan.

## 13. Bài tập tình huống

Một học viên yêu cầu xử lý dữ liệu của mình theo quy trình riêng tư của tổ chức. Hệ thống dùng LDAP, Keycloak, portal và SIEM. Người vận hành xóa user trong Keycloak rồi báo hoàn thành. Tuy nhiên:

- Tài khoản nguồn vẫn được provision.
- Portal giữ hồ sơ và các token trong session của nó.
- SIEM giữ sự kiện theo chính sách riêng.
- Có file export ở thư mục chia sẻ.
- Backup tuần trước có tài khoản và các trạng thái cũ.

**Yêu cầu:** chỉ ra phần chưa được xác định và đề xuất quy trình có bằng chứng.

**Hướng phân tích:**

1. Trước hết xác nhận quyết định xử lý áp dụng loại dữ liệu nào, dữ liệu nào có lý do giữ và phạm vi hệ thống. Không tự kết luận mọi thông tin học tập đều phải xóa hoặc đều phải giữ.
2. Phối hợp nguồn LDAP/provisioning để tài khoản không tự xuất hiện trở lại ngoài ý định. Kiểm tra hành vi provider trước thao tác nguồn.
3. Xử lý phiên/token/ủy quyền theo nhu cầu, đồng thời phối hợp portal về dữ liệu nghiệp vụ và bản sao claim.
4. Gửi yêu cầu phù hợp tới chủ sở hữu SIEM/log theo chính sách, xử lý file export và kênh chia sẻ.
5. Ghi lịch và biện pháp cho backup, bổ sung đối chiếu trong runbook restore.
6. Kiểm thử bằng dữ liệu thử tương ứng và lưu metadata kết quả, không giữ dư hồ sơ trong ticket.

Mẫu bản ghi kiểm kê cho một tập dữ liệu:

```text
Tên dữ liệu và mục đích:
Nguồn có thẩm quyền:
Nơi lưu hoạt động / cache / log / backup:
Định danh dùng đối chiếu và phạm vi issuer/realm/tenant:
Ai được xem, sửa, xuất và xử lý:
Client/hệ thống nhận bản sao:
Vòng đời phiên/token liên quan:
Retention và sự kiện bắt đầu tính:
Cách xử lý yêu cầu và ngoại lệ có thẩm quyền:
Cách ngăn tái tạo hoặc phục hồi ngoài ý định:
Bằng chứng kiểm thử và chủ sở hữu:
```

Quản lý riêng tư trong hệ thống danh tính đòi hỏi theo dõi cả **dữ liệu**, **quyền truy cập** và **bản sao theo thời gian**. Keycloak cung cấp các chức năng quản lý hồ sơ và phiên, còn quy trình hoàn chỉnh phải nối chúng với nguồn danh tính, ứng dụng, log và phục hồi của toàn hệ thống.