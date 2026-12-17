# Quản lý tài khoản, quyền truy cập và bàn giao dữ liệu

## Mục tiêu học tập

Sau bài này, người học có thể:

- Lập danh mục tài khoản, hệ thống và tài sản dữ liệu phục vụ hoạt động SEO.
- Xác định chủ sở hữu nghiệp vụ, quản trị viên, người sử dụng và đơn vị chịu trách nhiệm dữ liệu.
- Cấp quyền theo vai trò và nguyên tắc quyền tối thiểu, có thời hạn và có người phê duyệt.
- Quản lý vòng đời cấp quyền, thay đổi quyền, rà soát định kỳ và thu hồi quyền khi nhân sự hoặc nhà cung cấp rời dự án.
- Chuẩn bị gói bàn giao dữ liệu SEO có nguồn gốc, định nghĩa chỉ số, khoảng thời gian, bộ lọc và kiểm tra chất lượng.
- Chuyển dữ liệu qua kênh phù hợp, bảo vệ thông tin cá nhân và bí mật truy cập.
- Xác nhận bàn giao, xử lý sai lệch, duy trì khả năng tiếp tục vận hành và lưu dấu vết kiểm toán.

## 1. Vì sao quản lý tài khoản và bàn giao dữ liệu quan trọng với SEO?

Một hoạt động SEO thường phụ thuộc vào nhiều hệ thống cùng lúc: Search Console, Analytics, Tag Manager, CMS, hosting, DNS, CDN/WAF, công cụ crawl, nền tảng theo dõi thứ hạng, hệ thống backlink, dashboard, CRM, kho tài liệu, tài khoản doanh nghiệp địa phương và các dịch vụ của agency. Mỗi hệ thống có chủ sở hữu, phạm vi quyền, cách xuất dữ liệu và rủi ro riêng.

Nếu tài khoản chỉ do một cá nhân nắm giữ, dự án có thể mất quyền truy cập khi người đó nghỉ việc hoặc mất thiết bị xác thực. Nếu agency dùng chung một tài khoản với nhân viên, doanh nghiệp khó biết ai đã thay đổi cấu hình. Nếu cấp quyền quản trị cho tất cả thành viên, một thao tác nhầm có thể xóa người dùng, thay đổi tracking, chỉnh DNS hoặc làm mất dữ liệu. Nếu bàn giao một tập CSV không có định nghĩa, nhóm tiếp nhận có thể đọc sai chỉ số và đưa ra quyết định sai.

Quản lý truy cập và dữ liệu vì thế là một phần của vận hành SEO. Mục tiêu không chỉ là “ai đăng nhập được”, mà còn là:

- Doanh nghiệp giữ quyền kiểm soát các tài sản số và dữ liệu quan trọng.
- Mỗi người chỉ có quyền cần thiết để hoàn thành nhiệm vụ.
- Thay đổi có người phê duyệt và có thể truy lại.
- Khi nhân sự hoặc nhà cung cấp rời đi, quyền được thu hồi đúng hạn.
- Nhóm tiếp nhận hiểu dữ liệu đến từ đâu, được tính như thế nào và có giới hạn gì.
- Công việc có thể tiếp tục mà không phụ thuộc vào một cá nhân duy nhất.

## 2. Phân biệt tài khoản, quyền truy cập và tài sản

Ba khái niệm này liên quan nhưng không giống nhau:

| Khái niệm | Ý nghĩa | Ví dụ trong SEO |
|---|---|---|
| Tài khoản / danh tính (identity) | Người hoặc hệ thống dùng để xác thực | Tài khoản Google Workspace của nhân viên; tài khoản dịch vụ chạy báo cáo |
| Quyền truy cập (access) | Phạm vi thao tác mà danh tính được phép thực hiện trên một tài sản | Viewer trong GA4; quyền đọc hoặc publish trong GTM |
| Tài sản (asset) | Hệ thống, property, container, website hoặc dữ liệu cần quản lý | Search Console property, GA4 property, GTM container, domain, CMS, dashboard |

Một người có thể có nhiều danh tính trong các hệ thống khác nhau. Một tài khoản có thể có quyền ở nhiều tài sản. Một tài sản có thể được chia sẻ cho nhiều người và nhóm. Vì vậy, danh sách nhân sự không thay thế được danh mục tài sản và danh mục quyền.

### Nhóm tài sản thường gặp

| Nhóm | Tài sản tiêu biểu | Tác động nếu mất quyền |
|---|---|---|
| Tìm kiếm và hiện diện | Google Search Console, Bing Webmaster Tools, hồ sơ doanh nghiệp, nền tảng địa phương | Mất dữ liệu hiệu suất, khả năng quản lý xác minh và thông tin hiển thị |
| Phân tích và đo lường | GA4, Tag Manager, consent platform, server-side tagging, dashboard | Sai lệch đo lường, mất lịch sử hoặc không thể sửa tracking |
| Website và hạ tầng | CMS, hosting, DNS, CDN/WAF, repository, deployment, sitemap | Không thể sửa nội dung, cấu hình crawl, redirect hoặc vận hành website |
| Nghiên cứu và giám sát | Công cụ crawl, rank tracking, backlink, log analysis, keyword research | Mất dữ liệu lịch sử, cấu hình dự án hoặc báo cáo định kỳ |
| Nội dung và cộng tác | Kho tài liệu, bảng kế hoạch, thư viện ảnh, hệ thống biên tập | Mất brief, nghiên cứu, lịch sử phê duyệt hoặc tài nguyên nội dung |
| Kinh doanh và khách hàng | CRM, form lead, call tracking, e-commerce, booking | Không nối được hiệu quả SEO với lead, đơn hàng và doanh thu |
| Tài chính và hợp đồng | Billing, subscription, hợp đồng agency, hóa đơn | Dịch vụ có thể ngừng, chi phí không được kiểm soát hoặc tranh chấp quyền sở hữu |

Không phải mọi tài sản đều cần cùng một mức kiểm soát. DNS, hosting, Tag Manager publish và tài khoản quản trị có thể tạo thay đổi diện rộng, nên cần phê duyệt chặt hơn quyền xem báo cáo.

## 3. Xác định chủ sở hữu và trách nhiệm

Mỗi tài sản quan trọng cần có người chịu trách nhiệm ở cấp doanh nghiệp và người quản trị vận hành. Không nên để agency hoặc một nhân viên cá nhân trở thành chủ sở hữu duy nhất của tài sản do doanh nghiệp sử dụng.

Các vai trò thường dùng:

- **Business owner:** chịu trách nhiệm mục đích sử dụng, ngân sách, rủi ro và quyết định ai cần truy cập.
- **Asset owner:** đại diện doanh nghiệp chịu trách nhiệm đối với một tài sản cụ thể như domain, Search Console property hoặc GA4 property.
- **Administrator:** quản lý cấu hình và quyền người dùng trong phạm vi được giao.
- **Data steward:** duy trì định nghĩa dữ liệu, chất lượng, nguồn gốc, quyền sử dụng và quy tắc lưu trữ.
- **Contributor / operator:** thực hiện công việc SEO, nội dung, phân tích hoặc kỹ thuật theo quyền được cấp.
- **Reviewer / approver:** kiểm tra và phê duyệt các thay đổi có rủi ro.
- **Vendor / agency:** bên ngoài thực hiện dịch vụ theo hợp đồng, thời hạn và phạm vi được cấp.

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng các quyết định nhạy cảm vẫn nên có người kiểm tra độc lập khi khả thi. Ví dụ, người đề xuất thay đổi DNS không nên là người duy nhất tự phê duyệt và triển khai thay đổi đó.

### Ma trận trách nhiệm mẫu

| Hoạt động | Business owner | Asset owner / Admin | SEO lead | Data steward | Agency |
|---|---|---|---|---|---|
| Xác định nhu cầu truy cập | A | C | R | C | I |
| Phê duyệt quyền đặc quyền | A | R | C | I | I |
| Cấp hoặc thu hồi quyền | I | A/R | C | I | I |
| Định nghĩa KPI và dữ liệu | C | C | A/R | R | C |
| Xuất và bàn giao dữ liệu | I | C | A | R | R |
| Xác nhận chất lượng bàn giao | I | C | A | R | C |
| Rà soát quyền định kỳ | A | R | C | I | I |

R = thực hiện, A = chịu trách nhiệm cuối cùng, C = tham vấn, I = được thông báo. Mỗi hoạt động chỉ nên có một A rõ ràng.

## 4. Nguyên tắc cấp quyền

### Danh tính riêng cho từng người

Mỗi nhân viên, cộng tác viên hoặc nhà cung cấp nên dùng danh tính riêng được tổ chức nhận diện. Không dùng chung một email đăng nhập cho cả nhóm để tránh mất khả năng xác định ai đã thực hiện thao tác.

Tài khoản dùng chung cho một hệ thống tự động chỉ nên được tạo khi nền tảng yêu cầu và có biện pháp kiểm soát riêng: chủ sở hữu, mục đích, nơi lưu bí mật, người được phép vận hành, lịch xoay vòng và quy trình thu hồi. Không dùng một tài khoản chia sẻ mật khẩu như giải pháp mặc định cho nhân sự.

### Quyền tối thiểu

Chỉ cấp những quyền cần cho nhiệm vụ hiện tại. Người cần đọc báo cáo không mặc nhiên cần quyền chỉnh sửa; người cần chỉnh sửa nội dung không mặc nhiên cần quyền publish container; agency SEO không mặc nhiên cần quyền quản trị domain, thanh toán hoặc CRM.

Nguyên tắc least privilege được NIST mô tả là chỉ cho phép truy cập cần thiết để hoàn thành nhiệm vụ được giao. Có thể áp dụng nguyên tắc này ở cấp tài khoản, tài sản, thư mục, dữ liệu và API.

### Phân tách nhiệm vụ

Tách các quyền có thể tạo xung đột hoặc rủi ro lớn: đề xuất và phê duyệt; sửa và publish; quản lý quyền và kiểm toán; triển khai DNS và xác nhận thay đổi. Với nhóm nhỏ, có thể dùng bước review của người thứ hai trước thao tác quan trọng.

### Quyền có thời hạn

Quyền của agency, freelancer, chuyên gia tư vấn và nhà cung cấp nên có ngày bắt đầu, ngày hết hạn hoặc mốc rà soát. Không để quyền tạm thời tồn tại vô thời hạn sau khi dự án kết thúc.

### Duy trì khả năng khôi phục

Tài sản trọng yếu cần có ít nhất hai người quản trị đáng tin cậy hoặc một cơ chế khôi phục đã kiểm tra. Tránh để một tài khoản cá nhân là quản trị viên duy nhất. Với các nền tảng có yêu cầu chủ sở hữu xác minh, phải duy trì quyền sở hữu hợp lệ và quản lý token xác minh.

### Xác thực mạnh

Ưu tiên SSO của tổ chức, MFA và phương thức chống phishing khi nền tảng hỗ trợ, đặc biệt với tài khoản quản trị, email, DNS, hosting, kho mã và nơi lưu bản sao lưu. Không gửi mã OTP, mã khôi phục hoặc thông báo phê duyệt đăng nhập cho người khác.

### Không dùng quyền cao để tiện thao tác

Quyền Administrator, Owner, Super Admin hoặc quyền publish chỉ cấp khi nhiệm vụ yêu cầu. Nếu một thao tác chỉ cần một lần, hãy cân nhắc cấp quyền tạm thời hoặc nhờ admin thực hiện theo ticket đã phê duyệt.

## 5. Quản lý vòng đời nhân sự và quyền truy cập

Quyền truy cập cần được quản lý xuyên suốt ba giai đoạn: tiếp nhận (joiner), thay đổi nhiệm vụ (mover) và rời tổ chức/dự án (leaver). Việc cấp quyền không nên phụ thuộc vào trí nhớ hoặc tin nhắn riêng; cần có yêu cầu và dấu vết phê duyệt.

### Khi nhân sự bắt đầu

1. Quản lý trực tiếp xác nhận vai trò, nhiệm vụ, tài sản cần dùng và thời hạn nếu là hợp đồng.
2. Asset owner kiểm tra danh tính tổ chức và cấp quyền theo ma trận vai trò.
3. Người dùng bật MFA, thiết lập phương thức khôi phục theo chính sách và hoàn tất hướng dẫn bảo mật.
4. Admin kiểm tra quyền thực tế sau khi cấp, gồm quyền kế thừa từ nhóm hoặc cấp tài khoản cao hơn.
5. Ghi nhận người phê duyệt, người cấp, ngày cấp, phạm vi và ngày rà soát.

### Khi nhân sự đổi vai trò

- So sánh quyền hiện có với nhiệm vụ mới.
- Gỡ quyền cũ không còn cần thiết trước hoặc cùng thời điểm cấp quyền mới.
- Kiểm tra quyền kế thừa từ nhóm, tài khoản cấp cao hoặc tổ chức.
- Cập nhật người chịu trách nhiệm với dashboard, API, lịch báo cáo và tài sản đang quản lý.
- Xác nhận các tài liệu và công việc đang mở đã có người tiếp nhận.

Không chỉ cộng thêm quyền mới vào quyền cũ. Đây là nguyên nhân phổ biến khiến nhân sự tích lũy quyền rộng hơn nhiều so với công việc hiện tại.

### Khi nhân sự hoặc nhà cung cấp rời đi

1. Nhận thông báo nghỉ việc hoặc kết thúc hợp đồng từ bộ phận có thẩm quyền.
2. Xác định thời điểm thu hồi theo mức rủi ro và yêu cầu vận hành.
3. Thu hồi phiên đăng nhập, tài khoản, nhóm, token, API key, SSH key, VPN, app password và quyền truy cập kho dữ liệu.
4. Xóa hoặc chuyển quyền sở hữu dashboard, tài liệu, lịch chạy, container, repository và các tài sản do người đó tạo.
5. Xoay vòng bí mật nếu người rời đi từng biết hoặc lưu trữ bí mật dùng chung.
6. Kiểm tra quyền trực tiếp và quyền được kế thừa ở tất cả nền tảng.
7. Xác nhận tài sản trọng yếu vẫn có người quản trị và phương thức khôi phục.
8. Lưu biên bản hoàn tất và các ngoại lệ cần theo dõi.

Thu hồi quyền phải bao gồm cả tài khoản nhà cung cấp phụ, tài khoản cá nhân được mời vào hệ thống, token xác minh và tích hợp OAuth. Chỉ xóa email khỏi một nhóm không bảo đảm người đó đã mất mọi quyền ở các hệ thống khác.

## 6. Ma trận quyền truy cập cho đội SEO

Ma trận dưới đây là điểm khởi đầu. Tên role và khả năng của từng nền tảng có thể thay đổi; hãy kiểm tra trong trang quản trị hiện hành trước khi cấp quyền.

| Vai trò công việc | Search Console | GA4 | Tag Manager | CMS | DNS / Hosting |
|---|---|---|---|---|---|
| Lãnh đạo / chủ sở hữu | Restricted hoặc Full khi cần | Viewer hoặc Analyst | Read | Không mặc định | Không mặc định |
| SEO lead | Full user nếu cần thao tác | Analyst / Marketer; Editor khi cần cấu hình | Read hoặc Edit; Publish chỉ khi chịu trách nhiệm triển khai | Editor theo phạm vi SEO | Không mặc định |
| SEO analyst | Restricted / Full tùy nhiệm vụ | Analyst / Viewer | Read | Read | Không |
| Content editor | Không mặc định | Viewer nếu cần đọc hiệu suất | Không | Editor nội dung | Không |
| Developer / technical SEO | Full user hoặc owner khi chịu trách nhiệm xác minh | Analyst hoặc Editor tùy cấu hình tracking | Edit / Approve / Publish theo phân tách triển khai | Developer role | Quyền kỹ thuật đúng phạm vi; DNS riêng nếu cần |
| Agency SEO | Restricted / Full theo deliverable | Analyst / Viewer | Read; Edit có thời hạn nếu cần | Không mặc định | Không mặc định |
| Data analyst / BI | Restricted nếu cần dữ liệu Search | Analyst | Read nếu cần debug | Không | Không |

Không dùng bảng này như cấu hình cứng cho mọi tổ chức. Ví dụ, một agency được giao triển khai tracking có thể cần quyền Edit trong container cụ thể, nhưng không cần quyền quản trị toàn bộ tài khoản Tag Manager hoặc quyền DNS.

## 7. Lưu ý quyền ở các nền tảng SEO phổ biến

### Google Search Console

Search Console phân biệt verified owner, delegated owner, Full user, Restricted user và Associate. Owner có quyền rộng nhất, bao gồm quản lý người dùng và cài đặt; Full user có thể xem dữ liệu và thực hiện một số hành động; Restricted user chủ yếu có quyền xem hạn chế. Một property phải duy trì ít nhất một verified owner hợp lệ để tránh mất khả năng quản trị.

Khi bàn giao:

- Kiểm tra danh sách owner và user trong Settings > Users and permissions.
- Phân biệt verified owner với delegated owner.
- Kiểm tra các token xác minh cũ hoặc không còn nhận diện được.
- Nếu một owner không nhận diện được, xem đây là dấu hiệu cần điều tra bảo mật, không chỉ đơn thuần xóa người dùng.
- Khi chuyển domain, hosting hoặc phương thức xác minh, xác nhận token và quyền sở hữu vẫn hoạt động.

Không cấp Owner cho agency chỉ để họ xem báo cáo. Dùng Full hoặc Restricted tùy nhiệm vụ. Nếu agency phải xác minh property, thỏa thuận rõ ai kiểm soát token và cách gỡ khi hợp đồng kết thúc.

### Google Analytics 4

GA4 có các role như Administrator, Editor, Marketer, Analyst và Viewer, cùng các quyền hạn chế dữ liệu trong những trường hợp hỗ trợ. Quyền có thể được cấp ở cấp account hoặc property. Quyền cấp ở cấp account có thể được kế thừa xuống các property; quyền cấp cao ở cấp trên có thể không bị hạ xuống ở cấp dưới.

Khi cấp quyền:

- Ưu tiên property-level nếu công việc chỉ liên quan một property.
- Kiểm tra effective permissions, không chỉ nhìn role được gán trực tiếp.
- Tách quyền quản trị người dùng khỏi quyền đọc báo cáo.
- Xem xét data restrictions khi chia sẻ dữ liệu chi phí hoặc doanh thu.
- Trước khi xóa admin, xác nhận còn admin khác và có thể khôi phục quyền.

### Google Tag Manager

Tag Manager có thể cấp quyền ở cấp account và container. Quyền container thường được chia thành Read, Edit, Approve và Publish. Người cần xem cấu hình không mặc nhiên cần quyền publish. Người có quyền publish có thể đưa thay đổi tracking lên website, nên phải có quy trình review và rollback.

Luôn duy trì ít nhất hai quản trị viên hoạt động trong tài khoản trọng yếu để tránh khóa quyền quản trị khi một người không còn khả dụng. Tách quyền quản lý account khỏi quyền chỉnh sửa một container cụ thể.

### CMS, DNS, hosting và CDN/WAF

CMS nên có role riêng cho biên tập, SEO, developer và administrator. Không cấp quyền sửa template hoặc plugin cho người chỉ viết nội dung. Với DNS, hosting, CDN và WAF, giới hạn người được phép thay đổi cấu hình, yêu cầu ticket và lưu bản ghi trước/sau thay đổi.

Đặc biệt, không để agency SEO là chủ sở hữu duy nhất của domain registrar, DNS, hosting hoặc tài khoản thanh toán. Doanh nghiệp cần giữ quyền khôi phục và thông tin hợp đồng của các tài sản nền tảng.

### Công cụ bên thứ ba và API

Với công cụ crawl, rank tracking, backlink, dashboard và API:

- Gán tài khoản cho người dùng riêng hoặc nhóm theo vai trò.
- Xác định giới hạn số dự án, website, keyword và dữ liệu được phép xem.
- Ghi lại token, scope, người tạo, nơi lưu, ngày hết hạn và quy trình xoay vòng trong hệ thống quản lý bí mật.
- Thu hồi token khi không còn dùng hoặc khi nghi ngờ bị lộ.
- Không đưa API key, mật khẩu hoặc mã khôi phục vào file bàn giao, ticket công khai hay bảng tính chia sẻ rộng.

## 8. Danh mục tài khoản và quyền truy cập

Tạo một access register làm nguồn kiểm soát chính. Mỗi dòng nên đại diện cho một danh tính được cấp quyền trên một tài sản hoặc một nhóm quyền cụ thể.

| Trường | Nội dung |
|---|---|
| asset_id | Mã tài sản duy nhất |
| asset_name | Tên hệ thống / property / container |
| platform | Google, Microsoft, CMS, hosting, vendor... |
| business_owner | Người chịu trách nhiệm nghiệp vụ |
| asset_admin | Quản trị viên được chỉ định |
| identity | Email hoặc định danh tổ chức; không ghi mật khẩu |
| identity_type | Nhân viên, agency, contractor, service account |
| role_scope | Role và phạm vi account/property/container |
| purpose | Nhiệm vụ cần quyền |
| approved_by | Người phê duyệt |
| granted_at | Ngày cấp quyền |
| expires_at | Ngày hết hạn hoặc mốc rà soát |
| mfa_sso_state | Trạng thái xác thực theo chính sách |
| last_reviewed | Ngày rà soát gần nhất |
| status | Active, suspended, revoked, exception |
| evidence | Ticket hoặc bản ghi phê duyệt |

Không lưu mật khẩu, OTP, recovery code, private key, session cookie hoặc API secret trong access register. Register chỉ ghi vị trí tham chiếu tới vault hoặc hệ thống quản lý bí mật nếu cần.

### Rà soát quyền định kỳ

Lịch tham khảo:

- Tài khoản đặc quyền, DNS, hosting, Tag Manager publish và quyền quản lý danh tính: rà soát ít nhất hằng tháng hoặc sau mỗi thay đổi nhân sự quan trọng.
- Tài khoản nhân viên và agency: rà soát theo quý và khi kết thúc hợp đồng.
- Tài khoản dịch vụ và API: rà soát theo lịch xoay vòng, thay đổi hệ thống và khi owner rời vai trò.
- Tài sản có dữ liệu nhạy cảm hoặc rủi ro cao: rà soát theo chính sách bảo mật của tổ chức.

Trong mỗi lần rà soát, hỏi: người này còn làm việc không, nhiệm vụ còn cần không, scope có quá rộng không, quyền có thời hạn không, admin dự phòng có hoạt động không, và có quyền kế thừa nào không rõ nguồn gốc không?

## 9. Phân loại dữ liệu trước khi bàn giao

Không phải mọi dữ liệu SEO đều có cùng mức nhạy cảm. Trước khi xuất hoặc chia sẻ, phân loại dữ liệu theo chính sách của tổ chức.

| Mức phân loại tham khảo | Ví dụ | Cách xử lý |
|---|---|---|
| Công khai | URL công khai, nội dung đã xuất bản, tài liệu công khai, sitemap | Có thể chia sẻ rộng theo giấy phép và quyền sử dụng |
| Nội bộ | Keyword plan, báo cáo hiệu suất nội bộ, audit kỹ thuật, kế hoạch nội dung | Chỉ chia sẻ với nhóm và nhà cung cấp được phê duyệt |
| Bảo mật | Doanh thu, chi phí quảng cáo, pipeline, chiến lược chưa công bố, hợp đồng, thông tin hiệu suất theo khách hàng | Giới hạn người nhận, kênh chuyển và thời hạn lưu |
| Hạn chế cao | Dữ liệu cá nhân, thông tin xác thực, API secret, token, dữ liệu khách hàng thô, log có định danh | Chỉ xử lý khi có căn cứ và quyền phù hợp; dùng kho bảo mật, giảm thiểu dữ liệu và kiểm soát chặt |

Phân loại có thể khác nhau theo tổ chức và hợp đồng. Nếu chưa rõ, tạm xử lý theo mức nhạy cảm cao hơn cho tới khi Data steward hoặc bộ phận phụ trách xác nhận.

### Nguyên tắc bảo vệ dữ liệu

- **Mục đích rõ ràng:** chỉ thu thập và bàn giao dữ liệu cần cho nhiệm vụ.
- **Tối thiểu hóa:** không xuất thông tin cá nhân hoặc dữ liệu khách hàng nếu báo cáo tổng hợp đã đủ.
- **Đúng người nhận:** xác minh người nhận và quyền truy cập trước khi chia sẻ.
- **Kênh phù hợp:** dùng kho được tổ chức quản lý, mã hóa khi cần và có quyền theo danh tính.
- **Thời hạn:** xác định thời gian lưu, thời điểm xóa và người chịu trách nhiệm.
- **Nguồn gốc:** giữ thông tin nguồn, cách trích xuất, bộ lọc, thời điểm và người tạo.
- **Tính toàn vẹn:** kiểm tra số dòng, schema, định dạng và checksum khi gói dữ liệu quan trọng.
- **Không đưa bí mật vào tài liệu:** mật khẩu, token, cookie, recovery code và private key phải được quản lý riêng.

Với dữ liệu cá nhân hoặc dữ liệu có thể nhận diện khách hàng, cần kiểm tra chính sách quyền riêng tư, hợp đồng xử lý dữ liệu và yêu cầu pháp lý áp dụng trước khi chuyển cho agency hoặc bên thứ ba. Bài này là hướng dẫn vận hành, không thay thế đánh giá pháp lý hoặc chính sách bảo mật của doanh nghiệp.

## 10. Danh mục dữ liệu cần bàn giao trong một dự án SEO

Gói bàn giao nên phản ánh đúng phạm vi dự án. Không cần xuất mọi thứ nếu nhóm tiếp nhận không sử dụng; nhưng phải ghi rõ những dữ liệu quan trọng không có hoặc không thể chuyển.

| Nhóm dữ liệu | Thành phần | Thông tin đi kèm |
|---|---|---|
| Tài sản và quyền | Danh sách domain, property, container, CMS, vendor, owner và quyền hiện có | Asset register, owner, admin dự phòng, quyền còn hiệu lực |
| Search performance | Search Console exports, query/page/country/device/date, sitemap và trạng thái index liên quan | Property, loại tìm kiếm, bộ lọc, date range, múi giờ |
| Analytics | GA4 reports, events, conversions/key events, channel definitions, landing pages | Property, data stream, attribution settings, consent, data retention |
| Tracking | GTM container export, tag/trigger/variable map, version history, consent configuration | Workspace, version đang publish, thay đổi chưa publish, owner |
| Website kỹ thuật | Crawl export, robots.txt, sitemap, canonical, redirect map, structured data, log samples | Công cụ, cấu hình crawl, user agent, ngày crawl, giới hạn |
| Từ khóa và nội dung | Keyword map, topic cluster, content inventory, brief, lịch biên tập, internal links | Search intent, thị trường, page mapping, trạng thái nội dung |
| Cạnh tranh và liên kết | Competitor set, backlink exports, disavow history nếu có, outreach log | Nguồn công cụ, ngày xuất, định nghĩa domain/page |
| Chuyển đổi và kinh doanh | Lead, form, booking, transaction hoặc revenue ở mức phù hợp | Định nghĩa event, attribution, quyền truy cập và mức tổng hợp |
| Báo cáo và quyết định | Dashboard, KPI dictionary, decision log, experiment log, issue backlog | Owner, định nghĩa, baseline, trạng thái và hành động tiếp theo |
| Hợp đồng và nhà cung cấp | Subscription, ngày gia hạn, phạm vi dịch vụ, quyền dữ liệu và điều khoản bàn giao | Chủ tài khoản, thanh toán, thời hạn, nghĩa vụ xóa/trả dữ liệu |

### Gói bàn giao tối thiểu

Với dự án SEO thường xuyên, một gói tối thiểu nên gồm:

1. Danh mục tài sản, người sở hữu và quyền truy cập.
2. Báo cáo baseline và KPI dictionary.
3. Bản xuất dữ liệu Search Console và Analytics trong khoảng thời gian đã thống nhất.
4. Cấu hình tracking đang hoạt động và lịch sử thay đổi quan trọng.
5. Crawl/audit gần nhất cùng cấu hình và ngày thu thập.
6. Keyword map, content inventory và backlog kỹ thuật/nội dung.
7. Decision log, thử nghiệm, việc đang làm và rủi ro chưa xử lý.
8. Danh sách vendor, subscription, ngày gia hạn và người liên hệ.
9. Biên bản bàn giao và xác nhận của bên nhận.

Không đưa mật khẩu hoặc token vào gói này. Nếu cần chuyển quyền, thực hiện qua cơ chế mời người dùng của nền tảng hoặc kho bí mật được phê duyệt.

## 11. Chuẩn hóa định nghĩa dữ liệu SEO

Một file CSV có thể mở được nhưng vẫn không thể sử dụng nếu thiếu định nghĩa. Mỗi bảng dữ liệu nên đi kèm data dictionary và metadata trích xuất.

### Metadata cần ghi

- Tên báo cáo và mục đích.
- Hệ thống nguồn, account/property/container và owner.
- Ngày bắt đầu, ngày kết thúc, múi giờ và thời điểm xuất.
- Bộ lọc, phân đoạn, search type, country, device và page scope.
- Đơn vị dòng dữ liệu: URL, query, session, event, domain hoặc ngày.
- Tên cột, kiểu dữ liệu, đơn vị đo và cách tính.
- Quy tắc loại trừ, threshold, sampling hoặc giới hạn API nếu có.
- Phiên bản truy vấn, script hoặc dashboard dùng để tạo dữ liệu.
- Người xuất, người kiểm tra và trạng thái phê duyệt.

### Ví dụ data dictionary

| Field | Định nghĩa | Nguồn | Đơn vị / giới hạn |
|---|---|---|---|
| date | Ngày ghi nhận trong báo cáo | Search Console | Pacific Time hoặc múi giờ được ghi rõ |
| page | URL được báo cáo | Search Console | Có thể được chuẩn hóa về canonical |
| query | Truy vấn tìm kiếm được báo cáo | Search Console | Một số truy vấn có thể bị ẩn vì quyền riêng tư |
| clicks | Số lượt nhấp được ghi nhận | Search Console | Không phải sessions hoặc users |
| impressions | Số lần hiển thị được ghi nhận | Search Console | Theo định nghĩa của bề mặt và loại kết quả |
| sessions | Số phiên theo cấu hình analytics | GA4 | Phụ thuộc consent, tagging và attribution |
| key_events | Số lần event được đánh dấu là key event | GA4 | Cần ghi event name và cấu hình trong kỳ |
| landing_page | Trang đích của phiên | GA4 | Có thể khác URL trong Search Console do redirect hoặc query parameters |

### Không trộn các chỉ số cùng tên nhưng khác định nghĩa

Clicks của Search Console không bằng sessions của GA4. Impressions không phải số người duy nhất. Average position không phải thứ hạng cố định mà mọi người đều nhìn thấy. Backlink count của các công cụ khác nhau có thể dùng cách phát hiện và chuẩn hóa khác nhau. Rank tracking phụ thuộc bộ từ khóa, địa điểm, thiết bị, ngôn ngữ và thời điểm đo.

Khi bàn giao dữ liệu từ nhiều công cụ, hãy giữ nguồn và định nghĩa riêng. Nếu tạo chỉ số tổng hợp, ghi rõ công thức và không gán tên khiến người đọc tưởng đó là chỉ số chuẩn của nền tảng.

## 12. Quy trình bàn giao dữ liệu có kiểm soát

### Bước 1: Xác định phạm vi và người nhận

Ghi rõ dự án, mục đích, thời gian dữ liệu, hệ thống nguồn, người bàn giao, người nhận và người phê duyệt. Xác định người nhận có quyền hợp lệ với loại dữ liệu đó không. Nếu bàn giao cho agency mới, kiểm tra điều khoản hợp đồng về quyền sở hữu, quyền sử dụng, bảo mật, lưu trữ và xóa dữ liệu.

### Bước 2: Kiểm kê và chốt danh sách tài sản

Đối chiếu access register với hệ thống thực tế. Ghi rõ:

- Tài sản đang hoạt động, tài sản đã ngừng và tài sản không rõ owner.
- Người có quyền quản trị và người có quyền xem/sửa.
- Tài khoản cá nhân, tài khoản tổ chức và service account.
- Token/API key hoặc tích hợp đang hoạt động, chỉ ghi metadata và vị trí vault.
- Subscription, billing owner, ngày gia hạn và giới hạn sử dụng.

Không giả định danh sách trong spreadsheet là đúng. Cần kiểm tra trực tiếp trong từng hệ thống hoặc nhờ admin có thẩm quyền xác nhận.

### Bước 3: Xuất dữ liệu và cấu hình

Xuất đúng phạm vi đã thống nhất. Với báo cáo, lưu định dạng gốc nếu có thể và một bản định dạng dễ phân tích. Với cấu hình, lưu bản export hoặc snapshot có thể khôi phục, kèm phiên bản và ngày xuất. Với dữ liệu lớn, chia file theo thời gian hoặc loại dữ liệu và ghi rõ cách chia.

### Bước 4: Kiểm tra chất lượng trước khi chuyển

Kiểm tra số lượng dòng, cột bắt buộc, định dạng ngày, encoding, đơn vị, giá trị null, duplicate, bộ lọc và tổng đối chiếu. Với file quan trọng, tạo checksum để xác nhận file không bị thay đổi trong quá trình chuyển.

### Bước 5: Chuyển qua kênh được phê duyệt

Dùng kho lưu trữ do tổ chức quản lý, quyền truy cập theo danh tính, thời hạn chia sẻ và mã hóa khi cần. Tránh gửi file nhạy cảm qua liên kết công khai hoặc tài khoản lưu trữ cá nhân. Nếu cần chuyển bí mật truy cập, dùng vault hoặc cơ chế mời người dùng của nền tảng.

### Bước 6: Người nhận xác nhận

Người nhận mở file, kiểm tra quyền, định dạng, số lượng, metadata và khả năng sử dụng. Ghi nhận thiếu sót, file lỗi, trường chưa rõ và dữ liệu không thể chuyển. Chỉ xác nhận hoàn tất khi đã nhận đủ những hạng mục trong phạm vi.

### Bước 7: Chuyển quyền và kiểm tra vận hành

Thực hiện thay đổi owner, admin, user, nhóm, tích hợp và lịch chạy theo kế hoạch. Kiểm tra người nhận có thể truy cập, xem báo cáo, xuất dữ liệu hoặc vận hành nhiệm vụ cần thiết. Không thu hồi quyền cũ trước khi quyền mới được xác nhận nếu điều đó có thể làm gián đoạn hoạt động, trừ trường hợp cần thu hồi khẩn cấp vì rủi ro bảo mật.

### Bước 8: Thu hồi quyền cũ và đóng bàn giao

Thu hồi quyền của người rời dự án, agency cũ và tài khoản tạm thời. Xoay vòng bí mật có nguy cơ bị biết. Đóng ticket, lưu biên bản, cập nhật access register và đặt lịch rà soát tiếp theo.

## 13. Kiểm tra chất lượng và tính toàn vẹn của dữ liệu

Kiểm tra dữ liệu theo ba lớp: cấu trúc, nội dung và khả năng sử dụng.

### Kiểm tra cấu trúc

- File có mở được và đúng định dạng không?
- Encoding có giữ nguyên tiếng Việt, dấu và ký tự đặc biệt không?
- Tên cột, kiểu dữ liệu và thứ tự cột có đúng data dictionary không?
- Ngày tháng có đúng định dạng và múi giờ không?
- Có dòng trùng, thiếu hoặc bị cắt do giới hạn xuất không?
- Có dữ liệu bị chuyển thành scientific notation, mất số 0 đầu hoặc làm tròn sai không?

### Kiểm tra nội dung

- Khoảng thời gian có đúng không?
- Property, domain, country, device, search type và bộ lọc có đúng không?
- Tổng số liệu có hợp lý so với báo cáo nguồn không?
- Các giá trị null, zero, not available và not applicable có được phân biệt không?
- Có dữ liệu cá nhân hoặc trường nhạy cảm không cần thiết không?
- Nội dung export có đúng owner, đúng tài sản và đúng môi trường production/test không?

### Kiểm tra khả năng sử dụng

- Người nhận có thể mở dữ liệu bằng công cụ đã thống nhất không?
- Có đủ metadata để tái tạo báo cáo hoặc hiểu các phép tính không?
- Có link tới dashboard hoặc nguồn gốc không?
- Các file cấu hình có thể import hoặc khôi phục trong môi trường tương ứng không?
- Người nhận có biết ai trả lời câu hỏi về từng bảng dữ liệu không?

### Đối chiếu số liệu

Không yêu cầu mọi tổng số giữa các nền tảng phải bằng nhau. Thay vào đó, xác nhận từng chỉ số khớp với nguồn và định nghĩa của nó. Ví dụ, Search Console clicks có thể khác GA4 sessions do khác cách ghi nhận, consent, tải trang, redirect, attribution và múi giờ. Chênh lệch cần được giải thích, không tự ý điều chỉnh một hệ thống để ép khớp hệ thống kia.

## 14. Chuyển dữ liệu an toàn

### Kênh chuyển

Ưu tiên kho lưu trữ doanh nghiệp có kiểm soát danh tính và lịch sử truy cập. Với file nhạy cảm, dùng mã hóa khi truyền và khi lưu theo chính sách tổ chức. Nếu dùng liên kết chia sẻ, giới hạn đúng người nhận, đặt thời hạn, tắt quyền tải xuống khi phù hợp và gỡ quyền sau khi xác nhận.

### Bí mật truy cập

- Không đưa mật khẩu, API key, access token, refresh token, private key, cookie hoặc recovery code vào file Markdown, CSV, ticket, email hay bảng quản trị quyền.
- Không gửi mật khẩu và liên kết truy cập trong cùng một kênh.
- Dùng secret manager hoặc password manager được tổ chức phê duyệt.
- Ghi owner, scope, ngày tạo, ngày hết hạn và quy trình xoay vòng của bí mật.
- Thu hồi và tạo mới token khi nhân sự rời đi, vendor đổi người phụ trách hoặc nghi ngờ bị lộ.

### Tài khoản dịch vụ và API

Service account hoặc token API cần có chủ sở hữu, mục đích và scope tối thiểu. Không dùng token của nhân viên cá nhân cho một quy trình tự động lâu dài nếu nền tảng có cơ chế service identity phù hợp. Khi chuyển giao, tạo danh tính dịch vụ thuộc tổ chức nhận, cấp quyền cần thiết, thử chạy, rồi thu hồi danh tính cũ.

### Quyền sở hữu dữ liệu

Hợp đồng với agency nên nêu rõ:

- Dữ liệu gốc, dữ liệu dẫn xuất và cấu hình thuộc về ai.
- Ai được phép sử dụng dữ liệu trong và sau hợp đồng.
- Quy trình bàn giao khi kết thúc.
- Thời hạn lưu bản sao tại agency.
- Cách trả lại hoặc xóa dữ liệu và xác nhận việc xóa.
- Cách xử lý dữ liệu cá nhân và yêu cầu của chủ thể dữ liệu.
- Quyền sử dụng nội dung, hình ảnh, nghiên cứu, dashboard và script.

Không mặc định mọi tài liệu do agency tạo đều tự động thuộc doanh nghiệp. Cần kiểm tra hợp đồng và điều khoản quyền sở hữu trí tuệ.

## 15. Bàn giao trong các tình huống thường gặp

### Nhân sự SEO nghỉ việc

Ưu tiên xác định các tài sản do người đó sở hữu hoặc quản trị: Search Console, GA4, GTM, CMS, dashboard, kho nghiên cứu, lịch crawl, API, tài liệu và subscription. Chuyển owner, xác nhận admin dự phòng, bàn giao việc đang mở và thu hồi quyền sau khi người nhận xác nhận. Kiểm tra cả tài khoản cá nhân được mời vào các nền tảng.

### Thay agency SEO

Yêu cầu agency cũ bàn giao:

- Báo cáo baseline và toàn bộ định nghĩa KPI.
- Danh sách keyword, URL mapping, content inventory và audit.
- Lịch sử thay đổi kỹ thuật, redirect, canonical, robots và tracking.
- Crawl export, cấu hình crawl và ngày thu thập.
- Backlink/outreach log và các chiến dịch đang chạy.
- Dashboard, query/script, lịch báo cáo và tài liệu giải thích.
- Danh sách tài khoản, quyền, API, subscription và chi phí liên quan.
- Các rủi ro, việc đang làm, quyết định chưa chốt và khuyến nghị.

Agency mới chỉ được cấp quyền sau khi phạm vi công việc và người phụ trách được xác nhận. Hạn chế việc hai agency cùng có quyền publish hoặc thay đổi kỹ thuật trong thời gian chuyển tiếp nếu không có quy trình phối hợp rõ.

### Chuyển domain hoặc nền tảng website

Gói bàn giao cần thêm:

- Danh sách domain, subdomain, DNS record, registrar và người quản trị.
- Bản đồ URL cũ/mới và redirect map.
- Sitemap, robots.txt, canonical, hreflang nếu có.
- Cấu hình CDN/WAF, hosting, SSL và môi trường staging/production.
- Tag Manager, GA4, consent, event và conversion mapping.
- Search Console verification và các property liên quan.
- Crawl trước/sau, log mẫu và checklist kiểm tra sau triển khai.

Không chuyển DNS hoặc quyền domain trước khi xác nhận người nhận có quyền khôi phục, thông tin billing và kế hoạch rollback.

### Mất quyền truy cập hoặc nghi ngờ tài khoản bị xâm nhập

1. Báo người phụ trách bảo mật và asset owner theo quy trình nội bộ.
2. Xác định hệ thống, danh tính và thời điểm có dấu hiệu bất thường.
3. Thu hồi phiên/token nghi bị lộ và khóa hoặc reset danh tính liên quan.
4. Kiểm tra owner lạ, user mới, API token, thay đổi cấu hình và log.
5. Khôi phục quyền quản trị từ tài khoản dự phòng hoặc phương thức xác minh đã chuẩn bị.
6. Kiểm tra thay đổi ở DNS, CMS, GTM, redirect, sitemap, robots và tài khoản analytics.
7. Lưu bằng chứng, xác định phạm vi ảnh hưởng và thông báo theo quy trình ứng phó sự cố.
8. Xoay vòng bí mật có liên quan và theo dõi tái diễn.

Không xóa log hoặc sửa cấu hình hàng loạt trước khi lưu bằng chứng cần thiết. Nếu nghi ngờ tài khoản có quyền quản trị bị xâm nhập, xử lý theo quy trình an ninh của tổ chức thay vì chỉ đổi mật khẩu riêng lẻ.

## 16. Quy trình thu hồi quyền (offboarding) chi tiết

Danh sách sau dùng cho người rời tổ chức hoặc nhà cung cấp kết thúc hợp đồng. Điều chỉnh theo tài sản thực tế.

### Danh tính và xác thực

- [ ] Vô hiệu hóa tài khoản tổ chức theo thời điểm đã phê duyệt.
- [ ] Thu hồi session, refresh token, app password, SSH key, VPN và quyền SSO.
- [ ] Thu hồi quyền trong nhóm và ứng dụng không dùng SSO.
- [ ] Xóa phương thức MFA hoặc thiết bị xác thực khỏi danh tính sau khi vô hiệu hóa.
- [ ] Xoay vòng bí mật dùng chung mà người đó từng biết.

### Tài sản SEO và website

- [ ] Search Console: user, owner, token xác minh và owner không nhận diện.
- [ ] Bing Webmaster Tools và các công cụ quản trị tìm kiếm khác.
- [ ] GA4: account/property access, group và quyền kế thừa.
- [ ] Tag Manager: account/container access, workspace và quyền publish.
- [ ] CMS: tài khoản, API, plugin, theme và quyền xuất bản.
- [ ] Domain registrar, DNS, hosting, CDN/WAF, SSL và repository.
- [ ] Công cụ crawl, rank tracking, backlink, dashboard và keyword research.
- [ ] CRM, form, call tracking, e-commerce và các tích hợp dữ liệu.
- [ ] Kho tài liệu, bảng tính, lịch dự án, dashboard và thư mục chia sẻ.

### Quyền sở hữu và tính liên tục

- [ ] Chuyển owner của tài sản và lịch báo cáo cho người tiếp nhận.
- [ ] Xác nhận ít nhất hai người quản trị đáng tin cậy ở tài sản trọng yếu khi nền tảng hỗ trợ.
- [ ] Kiểm tra billing owner, subscription và ngày gia hạn.
- [ ] Xác nhận API job, scheduled export, webhook và service account vẫn hoạt động.
- [ ] Xác nhận người nhận có thể truy cập dữ liệu và thực hiện nhiệm vụ.
- [ ] Cập nhật access register và biên bản offboarding.

## 17. Kiểm toán, theo dõi và xử lý ngoại lệ

Quản lý quyền không kết thúc sau khi cấp. Cần có lịch rà soát và khả năng phát hiện thay đổi ngoài kế hoạch.

### Nhật ký cần lưu

- Ai yêu cầu, ai phê duyệt và ai thực hiện cấp quyền.
- Tài sản, danh tính, role, scope và thời gian hiệu lực.
- Thay đổi quyền, người thay đổi và lý do.
- Lần đăng nhập hoặc thao tác đặc quyền khi nền tảng có log.
- Export dữ liệu, chia sẻ ngoài tổ chức và thay đổi owner.
- Thu hồi quyền, xoay vòng token và xác nhận hoàn tất.

### Ngoại lệ

Nếu cần cấp quyền rộng hơn ma trận, ghi:

- Lý do nghiệp vụ.
- Rủi ro được chấp nhận.
- Tài sản và thao tác cụ thể.
- Người phê duyệt.
- Thời hạn ngoại lệ.
- Biện pháp giám sát hoặc kiểm tra sau thao tác.

Không để ngoại lệ thành quyền vĩnh viễn chỉ vì dự án đã quen dùng. Khi hết hạn, phải hạ quyền hoặc gia hạn bằng một quyết định mới.

### Chỉ số vận hành

| KPI | Cách tính gợi ý | Ý nghĩa |
|---|---|---|
| Asset inventory coverage | Tài sản quan trọng có owner và register / Tổng tài sản quan trọng | Mức độ kiểm soát tài sản |
| Access review completion | Số quyền được rà soát đúng hạn / Tổng quyền đến hạn rà soát | Kỷ luật kiểm tra quyền |
| Orphan account rate | Tài khoản không có owner hoặc mục đích / Tổng tài khoản đang hoạt động | Rủi ro quyền không được quản lý |
| Privileged access count | Số danh tính có quyền Owner/Admin/Publish | Mức độ tập trung quyền cao |
| Offboarding completion time | Thời gian từ mốc rời đi tới khi thu hồi đầy đủ | Tốc độ giảm rủi ro |
| Handover acceptance rate | Hạng mục được bên nhận xác nhận / Tổng hạng mục trong phạm vi | Chất lượng bàn giao |
| Data quality pass rate | File/bảng vượt kiểm tra chất lượng / Tổng file/bảng được bàn giao | Độ tin cậy dữ liệu |
| Unowned critical assets | Số tài sản trọng yếu chưa có owner rõ | Nguy cơ gián đoạn |

Đặt mục tiêu theo mức rủi ro và quy mô tổ chức. Ví dụ, tài sản trọng yếu cần owner rõ và không có tài khoản admin không nhận diện; quyền của người rời tổ chức phải được thu hồi theo SLA nội bộ. Không dùng một ngưỡng chung cho mọi hệ thống.

## 18. Mẫu biểu quản lý và bàn giao

### Mẫu yêu cầu cấp quyền

~~~text
Mã yêu cầu:
Người yêu cầu:
Quản lý phê duyệt:
Người được cấp quyền:
Tổ chức / nhà cung cấp:
Tài sản:
Phạm vi (account / property / container / folder):
Role / permission:
Mục đích công việc:
Ngày bắt đầu:
Ngày hết hạn / ngày rà soát:
MFA / SSO đã đáp ứng:
Người thực hiện cấp quyền:
Kết quả kiểm tra sau cấp:
Liên kết ticket / bằng chứng:
~~~

### Mẫu biên bản bàn giao dữ liệu SEO

~~~text
Tên dự án:
Đơn vị bàn giao:
Đơn vị tiếp nhận:
Người chịu trách nhiệm hai bên:
Ngày bàn giao:
Phạm vi website / thị trường:
Khoảng thời gian dữ liệu:
Múi giờ:
Danh sách hệ thống nguồn:
Danh sách file / dashboard / cấu hình:
Data dictionary:
Bộ lọc và phương pháp trích xuất:
Giới hạn / dữ liệu thiếu:
Phân loại dữ liệu:
Kênh lưu trữ và quyền người nhận:
Kết quả kiểm tra chất lượng:
Tài sản / quyền đã chuyển:
Quyền cũ đã thu hồi:
Ngoại lệ còn mở:
Ngày rà soát tiếp theo:
Xác nhận bên bàn giao:
Xác nhận bên tiếp nhận:
~~~

### Mẫu nhật ký thay đổi quyền

| Ngày | Người dùng / service identity | Tài sản | Quyền cũ | Quyền mới | Lý do | Người phê duyệt | Người thực hiện | Ticket |
|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |

### Mẫu danh mục dữ liệu

| Data ID | Tên dữ liệu | Nguồn | Owner | Phân loại | Khoảng ngày | Định dạng | Hạn lưu | Người được phép truy cập |
|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |

## 19. Ví dụ thực hành: chuyển giao SEO từ agency cũ sang đội nội bộ

Một doanh nghiệp kết thúc hợp đồng với agency SEO và chuyển hoạt động sang đội nội bộ. Website có Search Console, GA4, GTM, CMS, domain registrar, DNS/CDN, công cụ crawl và dashboard. Agency cũ có hai nhân viên, một tài khoản service dùng để xuất báo cáo và một token API cho công cụ crawl.

### Tình trạng ban đầu

- Một nhân viên agency là delegated owner trong Search Console.
- Một nhân viên khác có quyền Administrator ở GA4.
- Agency có quyền Publish trong GTM container production.
- Tài khoản CMS của agency có quyền sửa nội dung và plugin.
- Thông tin DNS do một cá nhân nội bộ giữ, nhưng không có admin dự phòng được kiểm tra.
- Dashboard có công thức riêng nhưng chưa có data dictionary.
- Token API được lưu trong một script cũ, chưa có owner rõ.

### Rủi ro nhận diện

1. Quyền cao của agency vượt quá nhu cầu sau khi hợp đồng kết thúc.
2. GTM publish có thể thay đổi tracking production.
3. Quyền CMS cho phép sửa plugin ngoài phạm vi nội dung.
4. DNS có nguy cơ gián đoạn nếu người giữ quyền không còn khả dụng.
5. Dữ liệu dashboard khó tiếp tục sử dụng vì thiếu định nghĩa.
6. Token API không có owner và nơi lưu được kiểm soát.

### Kế hoạch bàn giao

| Giai đoạn | Hành động | Người chịu trách nhiệm | Điều kiện hoàn tất |
|---|---|---|---|
| Chuẩn bị | Kiểm kê tài sản, quyền, subscription, dashboard và token | SEO lead + asset owner | Danh sách được hai bên xác nhận |
| Chuyển quyền | Cấp quyền nội bộ, kiểm tra owner Search Console, admin GA4, GTM và DNS dự phòng | Asset owner | Người nhận truy cập và thực hiện được nhiệm vụ |
| Bàn giao dữ liệu | Xuất báo cáo, crawl, keyword map, audit, GTM version, dashboard và data dictionary | Agency + data steward | File mở được, đủ metadata và vượt kiểm tra |
| Kiểm thử | Chạy báo cáo, xác nhận tracking, kiểm tra quyền CMS và thử khôi phục cấu hình | SEO lead + developer | Không có lỗi nghiêm trọng, có rollback |
| Thu hồi | Gỡ quyền agency, xoay token, thu hồi service identity và kiểm tra user list | Asset owner | Không còn quyền ngoài hợp đồng |
| Đóng dự án | Ký biên bản, cập nhật register, lưu ngoại lệ và ngày rà soát | Business owner | Bên nhận xác nhận đủ phạm vi |

### Điểm kiểm tra trước khi đóng

- Đội nội bộ có thể mở Search Console, GA4 và dashboard.
- GTM production có ít nhất hai quản trị viên nội bộ và quy trình publish rõ.
- DNS/domain có người quản trị chính và phương thức khôi phục.
- CMS đã thu hồi quyền plugin của agency nếu không còn nhiệm vụ.
- Token cũ đã được thu hồi và token mới được lưu trong vault nếu cần.
- Dashboard có data dictionary, khoảng thời gian, múi giờ và nguồn.
- Agency xác nhận hoàn trả hoặc xóa bản sao dữ liệu theo hợp đồng.
- Access register và decision log đã cập nhật.

Không thu hồi quyền của agency trước khi kiểm tra người nhận có thể vận hành, trừ trường hợp có dấu hiệu xâm nhập hoặc rủi ro cần chặn ngay. Khi cần chuyển tiếp, xác định rõ khoảng thời gian hai bên cùng truy cập, người phê duyệt và ngày kết thúc.

## 20. Những lỗi thường gặp

1. **Dùng một tài khoản đăng nhập chung cho cả nhóm.** Không thể xác định người thực hiện và khó thu hồi quyền riêng lẻ.
2. **Để một cá nhân làm admin duy nhất.** Khi người đó mất quyền truy cập, tổ chức có thể bị khóa khỏi tài sản.
3. **Cấp quyền Owner/Admin cho agency chỉ để xem báo cáo.** Quyền cao có thể cho phép quản lý người dùng hoặc thay đổi cấu hình.
4. **Chỉ thu hồi email mà quên token/API/OAuth.** Tích hợp cũ vẫn có thể truy cập dữ liệu hoặc thực hiện tác vụ.
5. **Cộng thêm quyền mà không gỡ quyền cũ khi đổi vai trò.** Người dùng tích lũy quyền vượt quá nhu cầu.
6. **Không kiểm tra quyền kế thừa.** Role cấp ở account hoặc nhóm có thể rộng hơn quyền nhìn thấy ở property.
7. **Đưa mật khẩu hoặc API key vào file bàn giao.** Bí mật có thể bị sao chép và tồn tại lâu hơn dự kiến.
8. **Bàn giao CSV không có định nghĩa.** Người nhận không biết múi giờ, bộ lọc, đơn vị hoặc giới hạn dữ liệu.
9. **Ép Search Console clicks bằng GA4 sessions.** Hai hệ thống đo các bước khác nhau và không nhất thiết khớp.
10. **Chuyển dữ liệu cá nhân không cần thiết.** Tăng rủi ro riêng tư và vi phạm hợp đồng hoặc chính sách.
11. **Không kiểm tra file sau khi chuyển.** File có thể thiếu dòng, sai encoding hoặc hỏng định dạng.
12. **Không chuyển quyền sở hữu subscription và billing.** Dịch vụ có thể ngừng hoặc dữ liệu bị khóa khi hết hạn.
13. **Thu hồi quyền trước khi người nhận có thể vận hành.** Có thể gây gián đoạn nếu không phải tình huống khẩn cấp.
14. **Không ghi ngoại lệ và thời hạn.** Quyền tạm thời trở thành quyền vĩnh viễn.
15. **Không có biên bản xác nhận.** Hai bên có thể hiểu khác nhau về những gì đã được bàn giao.

## 21. Checklist trước khi xác nhận hoàn tất

- [ ] Tài sản SEO và website quan trọng đã có owner, admin và người dự phòng.
- [ ] Danh tính riêng được dùng cho nhân viên, agency và contractor.
- [ ] Quyền được cấp theo nhiệm vụ và phạm vi nhỏ nhất cần thiết.
- [ ] Tài khoản đặc quyền có MFA và cơ chế khôi phục phù hợp.
- [ ] Quyền có thời hạn hoặc lịch rà soát.
- [ ] Danh sách quyền trực tiếp và quyền kế thừa đã được kiểm tra.
- [ ] Search Console owner và token xác minh đã được rà soát.
- [ ] GA4 role và quyền ở cấp account/property đã được kiểm tra.
- [ ] GTM account/container role và quyền publish đã được phân tách.
- [ ] CMS, DNS, hosting, CDN/WAF và domain registrar có người chịu trách nhiệm.
- [ ] API token, service account và OAuth integration có owner và scope rõ.
- [ ] Dữ liệu được phân loại và giảm thiểu trước khi chia sẻ.
- [ ] File bàn giao có data dictionary, metadata, bộ lọc và múi giờ.
- [ ] Đã kiểm tra số dòng, định dạng, encoding, duplicate và checksum khi phù hợp.
- [ ] Dữ liệu được chuyển qua kho/kênh được phê duyệt với quyền người nhận.
- [ ] Người nhận xác nhận mở được dữ liệu và thực hiện được nhiệm vụ.
- [ ] Quyền của người rời dự án và agency cũ đã được thu hồi.
- [ ] Bí mật có nguy cơ bị lộ đã được xoay vòng.
- [ ] Dashboard, lịch chạy, subscription và tài liệu đã có người tiếp nhận.
- [ ] Biên bản bàn giao, ngoại lệ, owner và ngày rà soát tiếp theo đã được ghi.

## 22. Tài liệu tham khảo

- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): khung kiểm soát về quản lý tài khoản, phân tách nhiệm vụ, quyền tối thiểu, xác thực, kiểm toán và bảo vệ dữ liệu.
- [CISA — Secure Cloud Business Applications](https://www.cisa.gov/resources-tools/resources/secure-cloud-business-applications-scuba-project): hướng dẫn bảo mật ứng dụng cloud, quản lý danh tính, MFA và kiểm soát quyền.
- [Google Search Console Help — Managing owners, users, and permissions](https://support.google.com/webmasters/answer/7687615): vai trò verified/delegated owner, Full user, Restricted user, Associate và quản lý quyền property.
- [Google Analytics Help — Add, edit, and delete Analytics users and user groups](https://support.google.com/analytics/answer/9305788): cấp quyền ở cấp account/property, kế thừa quyền, nhóm người dùng và xóa user.
- [Google Analytics Help — Roles](https://support.google.com/analytics/answer/9356045): các role Administrator, Editor, Marketer, Analyst và Viewer.
- [Google Tag Manager Help — Managing users and permissions](https://support.google.com/tagmanager/answer/6107011): quyền ở cấp account/container và các quyền Read, Edit, Approve, Publish.
- [Google Analytics Help — Manage your Google tag users](https://support.google.com/analytics/answer/12015610): vai trò Administrator/User và quyền Read/Publish của Google tag.

---

**Nguyên tắc thực hành:** Doanh nghiệp phải kiểm soát tài sản, danh tính và dữ liệu; mỗi người chỉ nhận quyền cần thiết, có người phê duyệt và có thời hạn rà soát. Một lần bàn giao chỉ hoàn tất khi bên nhận truy cập được, hiểu dữ liệu, vận hành được công việc và quyền cũ đã được xử lý theo kế hoạch.
