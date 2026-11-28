# Identity synchronization: kiểm kê và bảo vệ luồng đồng bộ danh tính

**Identity synchronization** là quá trình trao đổi và cập nhật thông tin danh tính giữa các hệ thống, chẳng hạn nguồn dữ liệu nhân sự (HR), thư mục doanh nghiệp, nhà cung cấp danh tính (IdP), nền tảng SaaS, ứng dụng nội bộ và tài khoản cloud. Dữ liệu được đồng bộ có thể gồm hồ sơ người dùng, trạng thái làm việc, nhóm, vai trò, thuộc tính tổ chức và quan hệ thành viên.

Đồng bộ danh tính giúp người dùng được cấp quyền khi bắt đầu làm việc, được điều chỉnh quyền khi đổi vai trò và bị thu hồi quyền khi không còn nhu cầu. Tuy nhiên, luồng đồng bộ cũng tạo ra một đường tin cậy có thể ảnh hưởng đến nhiều hệ thống cùng lúc. Nếu nguồn dữ liệu sai, mapping thuộc tính quá rộng, connector bị chiếm quyền hoặc sự kiện ngừng việc không được xử lý, quyền truy cập có thể được cấp sai hoặc tiếp tục tồn tại sau khi không còn hợp lệ.

**Identity synchronization inventory** là danh mục mô tả các nguồn và đích đồng bộ, loại dữ liệu, hướng truyền, danh tính kỹ thuật, giao thức, quy tắc mapping, chu kỳ, cơ chế xử lý lỗi, owner và biện pháp giám sát. Mục tiêu là hiểu dữ liệu danh tính đi qua những ranh giới nào, hệ thống nào có thẩm quyền quyết định từng thuộc tính và cách xác minh thay đổi được áp dụng đúng nơi, đúng thời điểm.

## 1. Phân biệt đồng bộ danh tính với xác thực và phân quyền

Ba hoạt động này liên quan nhưng giải quyết các câu hỏi khác nhau:

| Hoạt động | Câu hỏi chính | Ví dụ |
|---|---|---|
| Đồng bộ / provisioning | Tài khoản và thuộc tính nào cần được tạo, cập nhật, vô hiệu hóa ở hệ thống đích? | HR cập nhật trạng thái nhân viên; IdP tạo hoặc vô hiệu hóa tài khoản SaaS qua SCIM |
| Xác thực (*authentication*) | Người hoặc workload đang truy cập là ai? | Đăng nhập qua SSO bằng OIDC hoặc SAML |
| Phân quyền (*authorization*) | Danh tính đã xác thực được phép làm gì trên tài nguyên nào? | Role cho phép nhân viên đọc hồ sơ trong phạm vi phòng ban |

OIDC và SAML thường được dùng cho liên kết đăng nhập và trao đổi thông tin xác thực. SCIM được thiết kế cho việc quản lý và provisioning danh tính, người dùng và nhóm. LDAP hoặc giao thức riêng của nhà cung cấp cũng có thể được dùng để đọc hoặc cập nhật thư mục. Một tổ chức có thể dùng nhiều cơ chế trong cùng kiến trúc.

Đăng nhập SSO thành công không chứng minh tài khoản ở mọi ứng dụng đã được cập nhật đúng. Ngược lại, tài khoản đã được tạo qua SCIM không có nghĩa người dùng được phép đăng nhập hoặc có quyền truy cập mọi chức năng. Inventory cần mô tả riêng luồng provisioning, luồng xác thực và chính sách phân quyền, sau đó liên kết chúng với cùng danh tính.

## 2. Vì sao identity synchronization thuộc bề mặt tấn công?

Một luồng đồng bộ có thể tạo, sửa, vô hiệu hóa tài khoản hoặc thay đổi thành viên nhóm trên nhiều hệ thống. Tài khoản connector thường có quyền rộng để thực hiện những thao tác này. Vì vậy, luồng đồng bộ là điểm có thể gây tác động lớn dù không cung cấp giao diện trực tiếp cho người dùng cuối.

Kiểm kê identity synchronization giúp tổ chức:

- Xác định nguồn dữ liệu có thẩm quyền đối với từng thuộc tính danh tính.
- Biết hệ thống nào nhận dữ liệu và có thể thay đổi tài khoản hoặc quyền.
- Phát hiện connector, token hoặc service account có quyền vượt nhu cầu.
- Đảm bảo thay đổi vị trí công việc và trạng thái nhân sự được phản ánh đúng.
- Rút ngắn thời gian thu hồi quyền khi người dùng rời tổ chức hoặc có sự cố.
- Tìm tài khoản mồ côi, trùng lặp, không có owner hoặc không còn được đồng bộ.
- Phát hiện thay đổi bất thường về nhóm, role, trạng thái và thuộc tính đặc quyền.
- Đối chiếu dữ liệu giữa nguồn, IdP và ứng dụng đích để phát hiện drift.

Một lỗi mapping đơn giản có thể ảnh hưởng đến nhiều người dùng. Ví dụ, nếu mọi nhân viên được ánh xạ vào nhóm quản trị do dùng sai thuộc tính phòng ban, lỗi có thể lan đến nhiều ứng dụng qua một chu kỳ đồng bộ. Cần đánh giá cả độ tin cậy của nguồn, logic chuyển đổi và quyền của connector.

## 3. Mô hình nguồn, đích và hướng đồng bộ

Trước khi cấu hình hoặc rà soát, hãy xác định hệ thống nào là nguồn chuẩn (*authoritative source*) cho từng loại dữ liệu. Không phải lúc nào cũng có một nguồn duy nhất cho mọi thuộc tính.

Ví dụ:

- HR là nguồn chuẩn cho mã nhân viên, trạng thái làm việc, ngày bắt đầu và ngày kết thúc.
- Directory doanh nghiệp là nguồn chuẩn cho một số thuộc tính tài khoản và nhóm nội bộ.
- IdP là nguồn chuẩn cho thông tin đăng nhập, phương thức xác thực và trạng thái liên kết SSO.
- Ứng dụng nghiệp vụ có thể là nguồn chuẩn cho quyền riêng của ứng dụng hoặc quan hệ với khách hàng.
- Hệ thống quản lý nhà cung cấp có thể là nguồn chuẩn cho danh tính bên ngoài và thời hạn hợp đồng.

Không nên cho phép hai hệ thống tự do ghi đè cùng một thuộc tính mà không có quy tắc phân xử. Nếu HR quản lý trạng thái nhân viên nhưng ứng dụng đích cho phép người dùng tự sửa trạng thái đó, lần đồng bộ tiếp theo có thể ghi đè thay đổi hoặc tạo xung đột.

### 3.1. Các mô hình đồng bộ phổ biến

| Mô hình | Cách hoạt động | Điểm cần kiểm soát |
|---|---|---|
| Source-to-target push | Nguồn hoặc IdP gửi thay đổi đến hệ thống đích | Quyền connector, xác thực đích, retry và xác nhận kết quả |
| Target pull | Hệ thống đích định kỳ truy vấn nguồn | Quyền đọc, phạm vi dữ liệu, lịch chạy và bảo vệ thông tin xác thực |
| Directory synchronization | Đồng bộ người dùng/nhóm giữa các thư mục | Quy tắc lọc, OU/group scope, mật khẩu và trạng thái tài khoản |
| Just-in-time (JIT) provisioning | Tạo hoặc cập nhật tài khoản khi người dùng đăng nhập lần đầu | Điều kiện tạo, liên kết tài khoản và quyền mặc định |
| Event-driven provisioning | Sự kiện HR/IdP kích hoạt cập nhật gần thời gian thực | Xác thực sự kiện, thứ tự, trùng lặp và xử lý sự kiện thất bại |
| Periodic reconciliation | Đối chiếu định kỳ trạng thái nguồn với đích | Phát hiện drift, xóa/vô hiệu hóa và xử lý ngoại lệ |

Đồng bộ một chiều thường dễ xác định quyền sở hữu dữ liệu hơn, nhưng vẫn cần hiểu các thay đổi tại đích. Đồng bộ hai chiều chỉ nên dùng khi có nhu cầu rõ ràng và quy tắc phân xử cho từng thuộc tính. Nếu không, một thay đổi sai có thể được lan ngược về nguồn hoặc ghi đè liên tục giữa hai hệ thống.

### 3.2. Sơ đồ luồng danh tính

```mermaid
flowchart LR
    HR[HR system<br/>Nguồn chuẩn nhân sự] -->|Sự kiện và thuộc tính nhân sự| DIR[Directory doanh nghiệp]
    DIR -->|Người dùng và nhóm| IDP[Identity provider]
    IDP -->|SCIM provisioning| SAAS[SaaS applications]
    IDP -->|Provisioning / API| CLOUD[Cloud accounts]
    IDP -->|OIDC / SAML sign-in| APP[Ứng dụng liên kết SSO]
    APP --> AUTHZ[Quyền trong ứng dụng]
    AUDIT[Audit và monitoring] -. theo dõi .-> DIR
    AUDIT -. theo dõi .-> IDP
    AUDIT -. theo dõi .-> SAAS
```

Sơ đồ chỉ minh họa một mô hình phổ biến. Thực tế có thể có hệ thống trung gian, nhiều IdP, nhiều tenant, thư mục cloud và connector riêng. Cần ghi nhận hướng dữ liệu, giao thức và owner cho từng mũi tên; mũi tên đăng nhập SSO không đồng nghĩa với provisioning tài khoản.

## 4. Các trường cần có trong identity synchronization inventory

Nên tạo bản ghi cho từng quan hệ nguồn-đích hoặc connector. Nếu một connector đồng bộ nhiều nhóm thuộc tính hoặc nhiều tenant với quyền khác nhau, có thể cần tách thành nhiều bản ghi để đánh giá rõ phạm vi.

| Nhóm thông tin | Trường nên ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Định danh | Sync ID, tên luồng, connector ID, phiên bản cấu hình | Đây là luồng đồng bộ nào? |
| Nguồn | Hệ thống nguồn, tenant, owner, authoritative attributes | Ai quyết định dữ liệu gốc? |
| Đích | Ứng dụng, directory, tenant, cloud account | Dữ liệu được gửi đến đâu? |
| Hướng truyền | Push, pull, một chiều hoặc hai chiều | Hệ thống nào có thể ghi dữ liệu? |
| Giao thức | SCIM, LDAP, API riêng, file exchange, event | Dữ liệu được trao đổi bằng cách nào? |
| Danh tính kỹ thuật | Service account, OAuth client, certificate, managed identity | Ai thực hiện đồng bộ? |
| Phạm vi | Người dùng, nhóm, OU, domain, ứng dụng, tenant | Những đối tượng nào nằm trong scope? |
| Mapping | Thuộc tính nguồn-đích, transform, default, filter | Dữ liệu được chuyển đổi ra sao? |
| Lifecycle | Create, update, disable, delete, rehire, transfer | Các sự kiện vòng đời được xử lý thế nào? |
| Lịch và độ trễ | Event-driven, interval, last/next run, SLA | Thay đổi mất bao lâu để đến đích? |
| Bảo mật | TLS, token scope, secret storage, network restriction | Luồng và thông tin xác thực được bảo vệ ra sao? |
| Xử lý lỗi | Retry, dead-letter, alert, reconciliation | Thay đổi thất bại được phát hiện và phục hồi thế nào? |
| Audit | Log, correlation ID, retention, alerting | Có thể truy vết ai/luồng nào thay đổi tài khoản không? |
| Ownership | Owner team, vận hành, security contact | Ai chịu trách nhiệm khi có sai lệch? |
| Vòng đời | Active, paused, deprecated, last review | Luồng còn cần thiết và được rà soát khi nào? |

Nếu thông tin chưa có, ghi `unknown` hoặc `pending-validation` và giao owner xác minh. Không coi tên connector hoặc tên ứng dụng là bằng chứng về phạm vi quyền thực tế.

## 5. Mapping thuộc tính và định danh ổn định

Mapping xác định thuộc tính nào từ nguồn được chuyển sang thuộc tính nào ở đích, có biến đổi gì và khi nào được cập nhật. Mapping sai có thể gây nhầm lẫn danh tính, cấp quyền sai hoặc ghi đè dữ liệu hợp lệ.

### 5.1. Dùng định danh bất biến để liên kết tài khoản

Email hoặc username có thể thay đổi, được tái sử dụng hoặc khác nhau giữa các hệ thống. Nên dùng định danh ổn định do nguồn có thẩm quyền cấp, chẳng hạn employee ID hoặc subject identifier được quản lý, làm khóa liên kết tài khoản khi phù hợp.

Không tự động liên kết hai tài khoản chỉ vì email giống nhau nếu chưa xác minh quy tắc và độ tin cậy của nguồn. Việc ghép nhầm có thể khiến một người nhận quyền hoặc dữ liệu của người khác. Cần xử lý riêng trường hợp đổi email, đổi tên, tái tuyển dụng, chuyển công ty con và tài khoản khách.

### 5.2. Mapping thuộc tính phổ biến

| Thuộc tính nguồn | Thuộc tính đích | Lưu ý |
|---|---|---|
| Employee ID | External ID / immutable ID | Dùng làm khóa liên kết nếu được quản lý ổn định |
| Work email | User name / email | Xác minh tính duy nhất, thay đổi và xác nhận địa chỉ |
| Given name / family name | Name fields | Xử lý Unicode, tên hiển thị và chuẩn hóa |
| Department | Department / organizational unit | Không tự động coi tên phòng ban là role bảo mật |
| Manager ID | Manager reference | Cần xử lý quan hệ chưa tồn tại hoặc cập nhật theo thứ tự |
| Employment status | Active / inactive | Định nghĩa rõ trạng thái nghỉ việc, nghỉ dài hạn và tạm đình chỉ |
| Start / end date | Activation / deactivation schedule | Xác định múi giờ và thời điểm hiệu lực |
| Group membership | Group / entitlement | Mapping nhóm phải có owner và kiểm tra quyền kế thừa |
| Location | Office / region | Tránh dùng thuộc tính này làm yếu tố duy nhất để cấp quyền nhạy cảm |

Chỉ đồng bộ thuộc tính cần thiết cho mục đích nghiệp vụ. Tránh chuyển toàn bộ hồ sơ HR sang mọi ứng dụng nếu ứng dụng chỉ cần mã nhân viên, email công việc và trạng thái tài khoản.

### 5.3. Chuẩn hóa và xử lý giá trị rỗng

Quy tắc transform cần xác định cách xử lý chữ hoa/thường, khoảng trắng, Unicode, múi giờ, giá trị null và thuộc tính không có trong nguồn. Không tự điền giá trị mặc định mang tính đặc quyền. Ví dụ, nếu `department` bị thiếu, không nên mặc định đưa người dùng vào nhóm quản trị hoặc nhóm truy cập rộng.

Với dữ liệu mâu thuẫn, xác định hệ thống nào có quyền ghi thuộc tính đó. Nếu không thể phân xử tự động, đưa bản ghi vào hàng đợi xử lý và cảnh báo owner thay vì ghi đè qua lại.

## 6. Provisioning và deprovisioning theo vòng đời nhân sự

Quy trình danh tính cần bao phủ toàn bộ vòng đời, không chỉ tạo tài khoản khi người dùng bắt đầu làm việc.

### 6.1. Joiner: người mới bắt đầu

Khi có sự kiện tuyển dụng hoặc bắt đầu hợp đồng, nguồn chuẩn gửi các thuộc tính đã được phê duyệt. Quy trình có thể tạo tài khoản directory, kích hoạt IdP, gán nhóm cơ bản và provision tài khoản ứng dụng cần thiết.

Kiểm soát nên gồm:

- Xác minh sự kiện đến từ nguồn HR hoặc nguồn có thẩm quyền.
- Dùng định danh ổn định để tránh tạo tài khoản trùng.
- Chỉ cấp quyền theo vai trò công việc và nhu cầu đã được phê duyệt.
- Đặt thời điểm kích hoạt phù hợp với ngày bắt đầu.
- Không cấp quyền quản trị mặc định chỉ vì người dùng thuộc một phòng ban.
- Ghi nhận tài khoản và nhóm đã được tạo ở từng hệ thống đích.

### 6.2. Mover: thay đổi vị trí hoặc vai trò

Khi nhân viên chuyển phòng ban, chức danh, đơn vị hoặc địa điểm, cần đánh giá cả quyền mới và quyền cũ. Chỉ thêm nhóm mới mà không gỡ nhóm cũ có thể khiến quyền tích lũy theo thời gian (*privilege accumulation*).

Quy trình mover nên xác định:

1. Thuộc tính nào thay đổi và thời điểm có hiệu lực.
2. Nhóm/role nào cần được cấp thêm.
3. Nhóm/role nào phải thu hồi.
4. Ứng dụng nào không còn cần truy cập.
5. Quyền đặc quyền hoặc quyền tạm thời có cần phê duyệt lại không.
6. Cách xác minh trạng thái cuối cùng ở từng hệ thống đích.

### 6.3. Leaver: nghỉ việc hoặc kết thúc hợp đồng

Khi người dùng rời tổ chức, việc vô hiệu hóa tài khoản cần được thực hiện theo SLA và chính sách đã định. Cần xem xét directory, IdP, SaaS, cloud, VPN, ứng dụng nội bộ, token, API key cá nhân, chứng thư, phiên đăng nhập và quyền được cấp trực tiếp.

Vô hiệu hóa tài khoản ở một hệ thống không tự động thu hồi mọi session hoặc token đã phát hành. Cần có bước thu hồi refresh token, session, credential và quyền liên kết theo khả năng của từng nền tảng. Với ứng dụng có tài khoản local hoặc connector không hỗ trợ deprovisioning, phải có quy trình thủ công được giao owner và theo dõi hoàn tất.

### 6.4. Rehire và tài khoản ngoại lệ

Người được tuyển lại có thể có mã nhân sự, email hoặc tài khoản cũ. Cần xác định chính sách tái kích hoạt, liên kết định danh và rà soát quyền cũ trước khi mở lại. Không mặc định khôi phục toàn bộ quyền từng có.

Tài khoản nhà thầu, khách, tài khoản khẩn cấp và service account có vòng đời khác nhân viên chính thức. Chúng cần owner, sponsor, mục đích, ngày hết hạn và quy trình gia hạn hoặc thu hồi riêng; không đưa vào luồng nhân sự chung nếu mapping không phù hợp.

## 7. SCIM và các giao thức provisioning

SCIM (System for Cross-domain Identity Management) là tiêu chuẩn HTTP để tự động hóa việc quản lý danh tính giữa các miền hoặc hệ thống. SCIM thường dùng JSON và các endpoint tài nguyên như `Users` và `Groups`, cho phép tạo, truy vấn, cập nhật và vô hiệu hóa đối tượng theo mô hình chuẩn.

### 7.1. Những thao tác SCIM thường gặp

| Thao tác | Ý nghĩa | Kiểm soát cần xem xét |
|---|---|---|
| `POST` | Tạo user hoặc group | Kiểm tra quyền tạo, khóa liên kết và chống tạo trùng |
| `GET` | Đọc tài nguyên hoặc tìm kiếm | Giới hạn phạm vi, thuộc tính trả về và quyền đọc |
| `PUT` | Thay thế tài nguyên theo semantics của endpoint | Tránh vô tình xóa thuộc tính không được gửi |
| `PATCH` | Thay đổi một phần thuộc tính hoặc thành viên | Kiểm tra path, operation, quyền và kết quả cuối |
| `DELETE` | Xóa tài nguyên theo semantics của dịch vụ | Xác minh chính sách xóa, giữ dữ liệu và tác động phụ thuộc |

Trong nhiều triển khai, deprovisioning được thực hiện bằng cách đặt thuộc tính `active` thành `false` thay vì xóa ngay đối tượng. Cách xử lý cụ thể phụ thuộc hợp đồng của hệ thống đích. Cần xác định liệu thao tác disable có thu hồi session, token, nhóm và quyền hay chỉ ngăn đăng nhập mới.

### 7.2. Bảo vệ SCIM connector

SCIM connector có thể giữ bearer token hoặc OAuth credential với quyền tạo và cập nhật tài khoản. Cần:

- Dùng TLS và xác minh chứng thư máy chủ.
- Cấp token riêng cho từng ứng dụng hoặc tenant.
- Giới hạn scope và quyền đến đúng loại đối tượng, thao tác và thuộc tính.
- Lưu credential trong secrets manager; không đưa vào mã nguồn hoặc log.
- Xoay vòng, thu hồi token và xác minh connector ngừng dùng không còn quyền.
- Giới hạn mạng hoặc nguồn gọi khi nền tảng hỗ trợ, kết hợp xác thực ở lớp ứng dụng.
- Ghi audit cho create, update, deactivate, delete và thay đổi group membership.
- Kiểm soát quyền đọc và ghi ở cả nguồn lẫn đích.

Không xem việc endpoint SCIM nằm trong mạng riêng là đủ để tin cậy. Cần xác minh danh tính connector và quyền cho từng thao tác.

### 7.3. LDAP, directory sync và API riêng

LDAP/Active Directory synchronization có thể đồng bộ đối tượng và nhóm theo phạm vi OU hoặc bộ lọc. Cần ghi rõ tài khoản bind, quyền đọc/ghi, domain, OU, bộ lọc, thuộc tính mật khẩu nếu có và cách xử lý xóa/tombstone. Không dùng tài khoản domain admin cho tác vụ đồng bộ thông thường.

API riêng hoặc file exchange cần có xác thực, mã hóa khi truyền và khi lưu, kiểm tra tính toàn vẹn, giới hạn dữ liệu và quy trình xử lý file lỗi. Nếu dùng CSV hoặc batch file, cần bảo vệ vùng trung gian, quyền truy cập và cơ chế xóa sau khi xử lý.

## 8. Nhất quán dữ liệu, thứ tự sự kiện và reconciliation

Đồng bộ thường có độ trễ và có thể nhận sự kiện trùng, đến sai thứ tự hoặc thất bại tạm thời. Thiết kế cần xác định cách hệ thống duy trì trạng thái đúng khi các tình huống này xảy ra.

### 8.1. Idempotency và xử lý sự kiện lặp

Một sự kiện có thể được gửi lại khi connector không nhận được xác nhận. Xử lý tạo tài khoản cần dùng định danh ổn định và logic idempotent để lần chạy lại không tạo tài khoản trùng. Cập nhật thuộc tính cần xác định trạng thái đích mong muốn thay vì cộng dồn thao tác không kiểm soát.

### 8.2. Sự kiện đến sai thứ tự

Ví dụ, sự kiện chuyển phòng ban có thể đến sau sự kiện nghỉ việc do hàng đợi hoặc connector chậm. Nếu xử lý mover sau leaver mà không kiểm tra phiên bản hoặc thời điểm hiệu lực, tài khoản có thể bị kích hoạt lại ngoài ý muốn.

Có thể dùng version, sequence number, timestamp có nguồn tin cậy hoặc trạng thái vòng đời để phát hiện sự kiện cũ. Quy tắc xử lý phải xác định rõ nguồn nào có quyền quyết định trạng thái cuối cùng.

### 8.3. Reconciliation và phát hiện drift

Reconciliation là quá trình đối chiếu định kỳ trạng thái ở nguồn với trạng thái thực tế tại hệ thống đích. Nó giúp tìm tài khoản không được tạo, cập nhật thất bại, nhóm sai, tài khoản mồ côi hoặc tài khoản vẫn active sau khi nguồn đã inactive.

Khi phát hiện drift:

1. Xác định nguồn và đích, thời điểm quan sát cùng phiên bản dữ liệu.
2. Kiểm tra thay đổi có được phê duyệt hoặc thực hiện thủ công hay không.
3. Xác định nguồn chuẩn của thuộc tính bị lệch.
4. Đánh giá tác động của việc sửa tự động, đặc biệt với quyền đặc biệt và tài khoản dùng chung.
5. Sửa trạng thái theo quy trình và lưu audit.
6. Tìm nguyên nhân gốc để ngăn lỗi lặp lại.

Không tự động ghi đè mọi khác biệt. Một số tài khoản đặc biệt hoặc thuộc tính do ứng dụng quản lý có thể được miễn đồng bộ có chủ đích; ngoại lệ cần owner và thời hạn rà soát.

## 9. Lỗi đồng bộ và cơ chế phục hồi

Luồng đồng bộ có thể thất bại do token hết hạn, thay đổi schema, quota API, mạng gián đoạn, dữ liệu không hợp lệ, xung đột định danh hoặc hệ thống đích không sẵn sàng. Inventory cần ghi nhận cách phát hiện, retry, cách ly và phục hồi.

| Tình huống | Hậu quả có thể xảy ra | Cách xử lý cần có |
|---|---|---|
| Connector credential hết hạn | Tài khoản không được cập nhật hoặc thu hồi | Cảnh báo trước hạn, quy trình xoay vòng và kiểm tra sau thay đổi |
| API đích trả `429` hoặc `5xx` | Hàng đợi thay đổi tăng và trạng thái bị trễ | Backoff có giới hạn, retry và cảnh báo độ trễ |
| Thuộc tính không hợp lệ | Một số bản ghi bị từ chối | Cách ly bản ghi, báo owner và không bỏ qua âm thầm |
| Định danh trùng | Ghép nhầm hoặc tạo tài khoản trùng | Quy tắc matching ổn định và quy trình xử lý thủ công |
| Sự kiện đến sai thứ tự | Kích hoạt lại tài khoản hoặc giữ quyền cũ | Kiểm tra version/thời điểm và trạng thái vòng đời |
| Connector bị dừng | Không cập nhật hoặc deprovisioning | Theo dõi heartbeat, last successful run và SLA |
| Mapping bị thay đổi sai | Cấp quyền hoặc cập nhật thuộc tính hàng loạt sai | Versioning, phê duyệt, canary và rollback cấu hình |
| Xóa nhầm hàng loạt | Mất tài khoản hoặc gián đoạn dịch vụ | Dry-run, ngưỡng thay đổi, approval và khả năng phục hồi |

Retry cần có backoff và giới hạn; retry liên tục không có kiểm soát có thể làm tăng tải hoặc lặp thao tác. Với thay đổi quyền lớn, nên dùng ngưỡng bất thường hoặc bước phê duyệt bổ sung trước khi áp dụng hàng loạt.

## 10. Giám sát và audit luồng đồng bộ

Một luồng đồng bộ cần được giám sát cả ở mức job lẫn từng đối tượng. Log nên giúp trả lời: ai khởi tạo thay đổi, nguồn nào cung cấp, connector nào thực hiện, đối tượng nào bị tác động, thuộc tính hoặc nhóm nào thay đổi, kết quả ra sao và khi nào hoàn tất.

Các sự kiện nên được ghi nhận gồm:

- Tạo, cập nhật, vô hiệu hóa, xóa hoặc kích hoạt lại tài khoản.
- Thay đổi group membership, role và entitlement.
- Thay đổi mapping, filter, scope hoặc cấu hình connector.
- Tạo, xoay vòng, sử dụng và thu hồi credential đồng bộ.
- Job bắt đầu/kết thúc, số bản ghi thành công/thất bại và độ trễ.
- Thay đổi thủ công tại hệ thống đích ngoài luồng đồng bộ.
- Reconciliation phát hiện drift hoặc tài khoản không có nguồn.

Không ghi mật khẩu, bearer token, private key hoặc toàn bộ thuộc tính cá nhân vào log. Dùng định danh đối tượng và mã tham chiếu, giới hạn quyền truy cập log, đặt thời hạn lưu giữ và bảo vệ tính toàn vẹn. Nếu cần lưu snapshot để điều tra, phải có mục đích, phạm vi và kiểm soát dữ liệu rõ ràng.

Các cảnh báo quan trọng gồm:

- Số lượng tài khoản bị vô hiệu hóa hoặc thêm vào nhóm đặc quyền tăng bất thường.
- Connector thay đổi mapping hoặc scope ngoài quy trình.
- Một job không chạy hoặc không thành công trong thời gian vượt SLA.
- Độ trễ deprovisioning vượt ngưỡng.
- Tài khoản active ở đích nhưng inactive hoặc không còn tồn tại ở nguồn.
- Tài khoản không có nguồn chuẩn hoặc có nhiều bản ghi cùng định danh.
- Credential đồng bộ được dùng từ nguồn hoặc thời điểm không dự kiến.
- Thay đổi hàng loạt từ một connector hoặc actor không quen thuộc.

## 11. Ưu tiên rủi ro và biện pháp gia cố

Ưu tiên dựa trên phạm vi tác động của connector, mức độ nhạy cảm của dữ liệu, quyền ghi, khả năng thu hồi và độ tin cậy của nguồn.

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Connector có quyền quản trị toàn tenant | Token bị lộ có thể thay đổi nhiều tài khoản và nhóm | Thu hẹp scope, tách connector theo ứng dụng và thao tác |
| Không có nguồn chuẩn cho thuộc tính quyền | Quyền có thể bị ghi đè hoặc cấp sai | Xác định authority và quy tắc phân xử theo thuộc tính |
| Leaver không được deprovision ở một ứng dụng | Quyền còn tồn tại sau khi người dùng rời tổ chức | Bổ sung connector hoặc quy trình thu hồi có owner và SLA |
| Mapping phòng ban sang role quá rộng | Một thay đổi tổ chức có thể cấp quyền không phù hợp | Dùng entitlement được phê duyệt và rà soát mapping |
| Matching chỉ dựa trên email | Có thể liên kết nhầm tài khoản khi email đổi hoặc tái sử dụng | Dùng immutable ID và xác minh quy tắc account linking |
| Đồng bộ hai chiều không có phân xử | Dữ liệu bị ghi đè qua lại hoặc lan truyền sai | Quy định hướng ghi theo từng thuộc tính |
| Token SCIM không được xoay vòng | Credential bị lộ có thể tiếp tục được dùng | Lưu trong secret manager, xoay vòng và thu hồi |
| Không có reconciliation | Tài khoản và quyền sai lệch tồn tại lâu | Đối chiếu định kỳ và cảnh báo drift |
| Tài khoản đặc biệt nằm trong mapping chung | Break-glass hoặc service account bị vô hiệu hóa ngoài ý muốn | Tách scope, owner và quy trình riêng |
| Không giám sát thay đổi nhóm đặc quyền | Tăng quyền bất thường khó được phát hiện | Audit membership, cảnh báo và rà soát định kỳ |

Một connector cấp quyền rộng cho nhiều ứng dụng thường cần được ưu tiên hơn một connector chỉ đồng bộ thuộc tính hồ sơ ít nhạy cảm. Tuy nhiên, đánh giá cần tính cả dữ liệu và quyền mà connector có thể thay đổi, không chỉ số lượng tài khoản.

## 12. Ví dụ bản ghi identity synchronization

Ví dụ dưới đây mô tả luồng từ HR qua IdP đến một ứng dụng SaaS. Các giá trị chỉ nhằm minh họa cấu trúc inventory.

```yaml
identity_sync:
  id: SYNC-HR-SAAS-001
  name: Employee lifecycle to collaboration platform
  source:
    system: hr-platform
    authoritative_for:
      - employee_id
      - employment_status
      - department
      - manager_id
  intermediary:
    system: corporate-idp
  target:
    system: collaboration-saas
    tenant: company-production
  direction: source-to-target
  protocol: SCIM-2.0
  scope:
    population: active-employees-and-approved-contractors
    groups:
      - collaboration-basic
      - collaboration-project-access
  identity:
    connector: collaboration-provisioner
    credential_type: scoped-oauth-token
    secret_storage: managed-secrets-vault
  mapping:
    immutable_key: employee_id
    user_name: work_email
    department: department
    active: employment_status
    group_membership: approved-entitlements
  lifecycle:
    joiner: create-and-assign-baseline
    mover: reconcile-and-remove-obsolete-groups
    leaver: deactivate-and-revoke-sessions
    rehire: manual-review-before-reactivation
  operations:
    mode: event-driven-with-daily-reconciliation
    retry: bounded-exponential-backoff
    failure_queue: enabled
    alert_on_deprovision_delay: true
  audit:
    account_and_group_changes: enabled
    credential_values_in_logs: prohibited
  ownership:
    owner_team: identity-platform
    business_owner: people-operations
  lifecycle_state:
    status: active
    last_reviewed: "2026-11-28"
  evidence:
    source: idp-provisioning-config-and-saas-audit
    validation_status: owner-confirmed
```

Khi xác minh, cần kiểm tra `employee_id` có ổn định và duy nhất không, `employment_status` được chuyển thành trạng thái SCIM như thế nào, nhóm nào được phép cấp tự động và thao tác deactivation có thu hồi session thật sự hay không. Cần kiểm tra thêm trường hợp nhân viên chuyển phòng ban, tái tuyển dụng, nhà thầu hết hạn và connector mất kết nối.

## 13. Kiểm thử có phạm vi

Kiểm thử identity synchronization cần được phê duyệt vì một thay đổi thử nghiệm có thể tạo, vô hiệu hóa hoặc cấp quyền cho tài khoản thật. Ưu tiên tenant thử nghiệm, tài khoản giả lập và chế độ dry-run nếu nền tảng hỗ trợ.

Các bước xác minh phù hợp gồm:

1. Đối chiếu nguồn chuẩn, scope và mapping với tài liệu đã phê duyệt.
2. Kiểm tra connector chỉ có quyền cần thiết trên hệ thống đích.
3. Dùng tài khoản thử nghiệm để xác minh create, update, group membership và deactivate.
4. Kiểm tra mover thu hồi nhóm cũ trước hoặc cùng lúc với việc cấp quyền mới theo chính sách.
5. Kiểm tra leaver có thu hồi session, token và quyền ở các hệ thống nằm trong scope.
6. Gửi lại một sự kiện thử nghiệm để xác minh xử lý idempotent.
7. Mô phỏng lỗi tạm thời hoặc credential hết hạn trong môi trường kiểm thử để xác minh retry và cảnh báo.
8. Đối chiếu trạng thái nguồn và đích sau reconciliation.
9. Xác minh log ghi được thay đổi nhưng không chứa token hoặc dữ liệu nhạy cảm không cần thiết.
10. Kiểm tra quy trình rollback hoặc phục hồi khi mapping sai gây thay đổi hàng loạt.

Không chạy thử nghiệm hàng loạt trên tài khoản production, vô hiệu hóa người dùng thật hoặc thay đổi nhóm đặc quyền khi chưa có phạm vi và phê duyệt cụ thể. Với kiểm tra deprovisioning production, dùng tài khoản thử nghiệm được chỉ định và xác nhận trước các phụ thuộc liên quan.

## 14. Checklist kiểm kê identity synchronization

- [ ] Đã xác định nguồn chuẩn cho từng thuộc tính danh tính và quyền.
- [ ] Mỗi luồng có source, target, hướng truyền, owner và môi trường rõ ràng.
- [ ] Đã phân biệt provisioning với SSO authentication và authorization.
- [ ] Phạm vi user, group, OU, tenant và ứng dụng được giới hạn.
- [ ] Connector dùng danh tính kỹ thuật riêng với quyền tối thiểu.
- [ ] Token, certificate và secret được lưu, xoay vòng và thu hồi an toàn.
- [ ] Mapping dùng định danh ổn định và quy tắc xử lý email/username thay đổi.
- [ ] Quy tắc null, transform, conflict và thuộc tính có thẩm quyền được xác định.
- [ ] Joiner, mover, leaver và rehire có quy trình cùng SLA.
- [ ] Deprovisioning bao gồm session, refresh token và quyền còn tồn tại khi phù hợp.
- [ ] Tài khoản khách, nhà thầu, break-glass và service account có vòng đời riêng.
- [ ] SCIM/LDAP/API connector được kiểm soát scope, TLS và audit.
- [ ] Retry, idempotency, event ordering và failure queue được xử lý.
- [ ] Reconciliation phát hiện tài khoản mồ côi và drift giữa nguồn với đích.
- [ ] Thay đổi nhóm/role đặc quyền có audit và cảnh báo.
- [ ] Kiểm thử dùng tài khoản và môi trường được phê duyệt.
- [ ] Log không chứa token, mật khẩu hoặc dữ liệu cá nhân vượt nhu cầu.
- [ ] Cấu hình mapping, scope và connector được rà soát định kỳ.

## Kết luận

Identity synchronization là đường truyền dữ liệu và quyền giữa nguồn danh tính với directory, IdP, ứng dụng SaaS và nền tảng cloud. Kiểm kê cần xác định nguồn chuẩn cho từng thuộc tính, hướng đồng bộ, connector, mapping, phạm vi và quy trình vòng đời. Khi dùng định danh ổn định, giới hạn quyền connector, xử lý joiner/mover/leaver đầy đủ, kiểm soát SCIM, đối chiếu drift và giám sát thay đổi nhóm đặc quyền, tổ chức có thể giảm nguy cơ cấp sai quyền hoặc để tài khoản tồn tại sau khi không còn hợp lệ.
