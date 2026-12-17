# Ghi nhật ký truy cập, rà soát quyền và thu hồi khi thay đổi nhân sự

> **Chương:** Bảo mật  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một nhân viên chuyển bộ phận hoặc nghỉ việc có thể vẫn truy cập được dashboard, file Excel, data source, lịch gửi báo cáo hoặc API token nếu tổ chức chỉ cập nhật danh sách nhân sự mà không rà soát các quyền đã cấp trong từng hệ thống BI. Ngược lại, thu hồi quá sớm mà không chuyển quyền sở hữu có thể làm hỏng refresh, lịch gửi và nội dung dùng chung.

Bài này hướng dẫn xây dựng quy trình ghi nhận hoạt động truy cập, rà soát quyền định kỳ và thu hồi quyền khi nhân sự thay đổi. Mục tiêu là biết ai đã truy cập hoặc thay đổi quyền gì, quyền nào còn cần thiết, tài sản BI nào phụ thuộc vào tài khoản sắp bị vô hiệu hóa và làm sao xác minh việc thu hồi đã hoàn tất.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt access log, audit log, activity log và access review.
2. Xác định các sự kiện cần ghi nhận trong hệ thống BI.
3. Thiết kế bản ghi audit có actor, action, resource, timestamp, outcome và correlation ID.
4. Tổ chức lưu trữ log tập trung, chuẩn hóa timezone và kiểm soát quyền xem log.
5. Kiểm tra quyền theo người dùng, nhóm, workspace, project, folder, semantic model và nguồn dữ liệu.
6. Phát hiện quyền dư thừa, tài khoản không hoạt động và quyền cấp trực tiếp ngoài nhóm.
7. Thực hiện rà soát quyền khi nhân viên chuyển vai trò hoặc nghỉ việc.
8. Thu hồi session, token, API key, quyền ứng dụng và quyền dữ liệu theo đúng thứ tự.
9. Chuyển quyền sở hữu dashboard, workbook, lịch gửi và kết nối trước khi vô hiệu hóa tài khoản.
10. Lưu bằng chứng và xác nhận việc thu hồi quyền bằng tài khoản thử nghiệm hoặc log.

## 2. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Access log | Ghi nhận hoạt động truy cập | Ai đã đăng nhập, mở hoặc tải nội dung nào? |
| Audit log | Ghi nhận hoạt động và thay đổi có ý nghĩa kiểm soát | Ai đã cấp quyền, đổi role, chia sẻ hoặc xóa nội dung? |
| Activity log | Dữ liệu hoạt động của nền tảng, có thể gồm truy vấn, sử dụng và hiệu năng | Người dùng và hệ thống đã làm gì? |
| Access review | Quy trình xác nhận quyền hiện tại còn cần thiết hay không | Người này còn nên giữ quyền đó không? |
| Offboarding | Quy trình kết thúc quyền truy cập khi nhân sự rời tổ chức | Đã khóa tất cả đường truy cập và xử lý tài sản phụ thuộc chưa? |

Log cung cấp bằng chứng về sự kiện đã xảy ra; access review đánh giá quyền đang tồn tại; offboarding thực hiện thay đổi để kết thúc quyền. Ba hoạt động bổ trợ nhau, không thay thế nhau.

Một dòng log “đã đăng nhập thành công” không chứng minh người đó được phép xem mọi báo cáo. Một dòng log “đã xóa khỏi nhóm” cũng chưa chứng minh session cũ, API token hoặc quyền cấp trực tiếp đã bị thu hồi.

## 3. Các lớp quyền trong hệ thống BI

Quyền truy cập thường được phân bổ ở nhiều lớp:

1. **Identity provider:** tài khoản công ty, trạng thái đăng nhập, MFA, nhóm và session.
2. **BI platform:** tenant/site, workspace, project, role và license.
3. **Content:** folder, dashboard, report, workbook, Look, data source và file.
4. **Semantic layer:** model access, permission set, user attribute, access filter và RLS.
5. **Data source:** database role, schema, table, view và row/column policy.
6. **Automation:** schedule, subscription, webhook, service account, API key và credential.
7. **File collaboration:** SharePoint, OneDrive, Google Drive, Shared Drive và quyền chia sẻ ngoài tổ chức.

Người dùng chỉ cần được cấp đúng lớp quyền phục vụ công việc. Ví dụ, một quản lý có thể cần xem dashboard và dữ liệu đã lọc theo Region nhưng không cần quyền chỉnh sửa workspace, truy cập bảng nguồn hoặc tải toàn bộ dữ liệu.

### 3.1. Quyền hiệu lực không chỉ là quyền được cấp trực tiếp

Quyền hiệu lực có thể đến từ:

- Vai trò được gán trực tiếp cho tài khoản.
- Thành viên của một hoặc nhiều nhóm.
- Quyền kế thừa từ workspace, project hoặc folder.
- Quyền chia sẻ trực tiếp trên từng nội dung.
- Quyền truy cập data source hoặc semantic model.
- User attribute được dùng trong access filter hoặc RLS.
- Nhóm mặc định như All Users hoặc nhóm được đồng bộ từ LDAP, SAML, OpenID Connect hay identity provider.

Khi rà soát, cần xem quyền hiệu lực và nguồn gốc của quyền. Xóa một grant trực tiếp không giúp ích nếu người dùng vẫn nhận quyền qua nhóm khác.

## 4. Những sự kiện cần ghi nhật ký

Thiết kế danh mục sự kiện tối thiểu:

| Nhóm sự kiện | Ví dụ |
|---|---|
| Authentication | Đăng nhập thành công/thất bại, MFA, session bị thu hồi |
| Content access | Mở dashboard, chạy Explore, xem workbook, tải báo cáo |
| Data access | Chạy query, truy cập data source, export underlying data |
| Sharing | Chia sẻ link, thêm người nhận, cấp quyền file hoặc dashboard |
| Permission change | Thêm/xóa thành viên nhóm, đổi role, đổi quyền folder/workspace |
| Security configuration | Đổi RLS, access filter, user attribute, sensitivity label |
| Content lifecycle | Publish, replace, move, delete hoặc đổi owner |
| Automation | Tạo/sửa/xóa schedule, subscription, alert hoặc webhook |
| Credential | Tạo, xoay vòng, vô hiệu hóa API key hoặc database credential |
| Data operations | Refresh, extract build, query error và thay đổi connection |

Không phải nền tảng nào cũng ghi được toàn bộ các sự kiện trên. Hãy lập bảng coverage theo nền tảng, phiên bản, license và nguồn log đang có; không giả định rằng một trang Activity là đầy đủ cho mọi yêu cầu kiểm toán.

## 5. Trường dữ liệu cần có trong một audit event

Một sự kiện có ích cho điều tra nên cho biết:

| Trường | Mô tả |
|---|---|
| event_id | ID duy nhất của sự kiện |
| event_time_utc | Thời điểm xảy ra theo UTC |
| actor_id | Tài khoản thực hiện hành động |
| actor_type | User, service account, application hoặc system |
| action | View, export, share, add_member, remove_role, delete... |
| resource_type | Report, dashboard, workbook, folder, data source... |
| resource_id | ID ổn định của tài nguyên |
| target_id | Người dùng/nhóm bị tác động nếu là thay đổi quyền |
| outcome | Success, failure hoặc partial |
| source_ip / client | IP, ứng dụng hoặc client nếu nền tảng cung cấp |
| correlation_id | ID liên kết các sự kiện cùng một yêu cầu/quy trình |
| change_detail | Giá trị trước/sau nếu log hỗ trợ và chính sách cho phép |

Ví dụ bản ghi minh họa:

~~~json
{
  "event_id": "evt-20261215-00042",
  "event_time_utc": "2026-12-15T02:15:30Z",
  "actor_id": "user-1048",
  "actor_type": "user",
  "action": "remove_group_member",
  "resource_type": "bi_group",
  "resource_id": "sales-north-viewers",
  "target_id": "user-1048",
  "outcome": "success",
  "correlation_id": "offboard-2026-118"
}
~~~

Đây là schema minh họa, không phải định dạng xuất log nguyên bản của Power BI, Tableau, Looker hay Google Workspace. Khi ingest log thực tế, giữ nguyên raw event và tạo lớp chuẩn hóa riêng để không làm mất field đặc thù của nền tảng.

## 6. Kiến trúc thu thập và lưu trữ log

Một luồng audit có thể được tổ chức như sau:

~~~text
Identity Provider     BI Platforms      Data Sources      File Services
       |                   |                  |                 |
       +-------------------+------------------+-----------------+
                                   |
                                   v
                          Log collectors / APIs
                                   |
                                   v
                           Raw immutable storage
                                   |
                                   v
                        Normalize IDs and UTC time
                                   |
                                   v
                         Search / SIEM / Audit mart
                                   |
                    +--------------+--------------+
                    |              |              |
                    v              v              v
                Alerts        Access review    Investigation
~~~

Nguyên tắc vận hành:

- Thu thập từ identity provider, BI platform, data warehouse và hệ thống file.
- Giữ bản raw để có thể kiểm tra lại dữ liệu gốc.
- Chuẩn hóa thời gian về UTC; khi hiển thị cho người dùng có thể chuyển sang timezone địa phương.
- Dùng ID ổn định để liên kết user, group, resource và event.
- Theo dõi độ trễ ingest, lỗi collector và khoảng thời gian log bị thiếu.
- Giới hạn người được xem log vì log có thể chứa tên người dùng, IP, tên báo cáo, truy vấn hoặc bộ lọc nhạy cảm.
- Thiết lập retention theo yêu cầu pháp lý, hợp đồng và chính sách tổ chức.
- Bảo vệ log khỏi sửa/xóa trái phép; phân quyền ghi và đọc riêng biệt.

Không ghi password, access token, API secret hoặc nội dung nhạy cảm không cần thiết vào log. Nếu cần lưu query text hoặc filter values, xác định ai được xem và thời hạn lưu trước.

## 7. Retention, độ trễ và giới hạn của log

Không có một thời hạn lưu log chung cho mọi nền tảng:

- Power BI activity log API cho phép truy xuất tối đa 28 ngày lịch sử. Nếu cần điều tra dài hơn, phải xuất và lưu dữ liệu theo chính sách riêng; Microsoft Purview có thể có chính sách lưu trữ khác tùy license và cấu hình.
- Power BI event thường xuất hiện trong khoảng 30 phút, nhưng có thể trễ tới 60 phút. Không dùng log chưa kịp đồng bộ để kết luận chắc chắn rằng hành động chưa xảy ra.
- Tableau Activity Log và Admin Insights phụ thuộc license/edition và cơ chế truy cập; Activity Log chi tiết có yêu cầu Advanced Management ở các triển khai tương ứng. Admin Insights cập nhật theo chu kỳ, không phải log thời gian thực.
- Looker System Activity có giới hạn về retention và độ chi tiết; dữ liệu này hữu ích để bổ sung monitoring nhưng không thay thế chiến lược compliance/audit riêng. Standard audit logging cũng không nhất thiết cung cấp lịch sử chi tiết từng dashboard view.
- Google Workspace Drive log events phụ thuộc edition, quyền quản trị và loại sự kiện được hỗ trợ.

Trước khi đặt SLA cho điều tra, xác nhận:

1. Sự kiện nào thực sự được ghi?
2. Độ trễ từ lúc xảy ra đến khi tìm được trong log?
3. Lịch sử có thể truy xuất trong bao lâu?
4. Có thể export qua API hoặc chỉ xem trên giao diện?
5. Log có thể thiếu dữ liệu khi API/collector lỗi không?
6. Ai được quyền tìm kiếm và export log?

## 8. Ma trận vai trò và quyền truy cập BI

Ví dụ ma trận quyền tối thiểu:

| Nhóm | Report | Semantic model | Data source | Workspace/project |
|---|---|---|---|---|
| Report Consumer | View | Read theo quyền cần thiết | Không cấp trực tiếp nếu không cần | Không có quyền edit |
| Regional Manager | View theo Region | Read + RLS/access filter | Không cấp quyền rộng | Viewer hoặc quyền tương đương |
| Analyst | View, export theo phê duyệt | Explore/Analyze | Read có giới hạn | Quyền phát triển ở môi trường test |
| BI Developer | Edit ở dev/test | Develop theo model | Quyền dev riêng | Không tự động là production admin |
| BI Operator | View/manage refresh theo nhiệm vụ | Quyền vận hành cần thiết | Service access có kiểm soát | Manage theo phạm vi |
| Platform Admin | Admin theo trách nhiệm | Admin | Admin khi cần | Admin |

Ma trận chỉ là mẫu. Role cụ thể của từng nền tảng khác nhau; hãy ánh xạ quyền thực tế và tránh gán role quản trị cho người chỉ cần xem báo cáo.

## 9. Rà soát quyền định kỳ

Rà soát quyền là việc xác nhận người dùng còn cần quyền hiện tại hay không, không chỉ đếm số tài khoản.

Tần suất gợi ý để bắt đầu:

- Quyền admin, owner, service account và quyền truy cập dữ liệu nhạy cảm: hằng tháng hoặc theo chính sách rủi ro.
- Quyền người dùng BI thông thường: hằng quý.
- Tài khoản nhà thầu/đối tác: theo thời hạn hợp đồng và mỗi lần gia hạn.
- Quyền khẩn cấp hoặc tạm thời: có ngày hết hạn và rà soát khi hết hạn.
- Khi chuyển bộ phận, đổi chức danh hoặc thay dự án: rà soát ngay, không đợi kỳ định kỳ.

Đây là lịch mẫu; tổ chức cần chọn tần suất theo phân loại dữ liệu, yêu cầu kiểm soát và mức độ rủi ro.

### 9.1. Quy trình access review

1. Xuất danh sách user, group, role và direct grants từ các nền tảng.
2. Liệt kê quyền theo từng resource: workspace, project, folder, dashboard, model và data source.
3. Đối chiếu với HR roster, bộ phận, quản lý, trạng thái nhân sự và ngày kết thúc hợp đồng.
4. Xác định quyền đến từ group, direct grant, role hay kế thừa.
5. Gửi danh sách cho business owner và data owner xác nhận.
6. Phân loại Keep, Change, Remove hoặc Investigate.
7. Thực hiện thay đổi qua ticket/change record được duyệt.
8. Xác minh quyền hiệu lực sau thay đổi.
9. Lưu người duyệt, người thực hiện, timestamp và bằng chứng.
10. Theo dõi ngoại lệ chưa xử lý đến khi đóng.

### 9.2. Những dấu hiệu cần điều tra

- Người dùng đã nghỉ việc nhưng còn trong nhóm BI.
- Tài khoản không đăng nhập trong thời gian dài nhưng vẫn có quyền dữ liệu nhạy cảm.
- Một người có quyền Admin/Owner mà không có trách nhiệm vận hành.
- Quyền trực tiếp tồn tại ngoài nhóm chuẩn.
- Một user có thể xem nhiều Region dù chỉ phụ trách một Region.
- Tài khoản bên ngoài có quyền truy cập không còn hợp đồng.
- API key hoặc credential thuộc về nhân viên đã rời tổ chức.
- Báo cáo cá nhân hoặc lịch gửi vẫn phụ thuộc vào owner cũ.
- Một nhóm rộng như All Users được cấp quyền export hoặc download dữ liệu.

Không tự động xóa quyền chỉ vì user ít hoạt động. Hãy xác nhận với owner, vì tài khoản có thể là người thay thế, người kiểm toán hoặc vai trò theo mùa vụ.

## 10. Thay đổi nhân sự: Joiner, Mover và Leaver

Quyền cần được quản lý theo ba sự kiện:

| Sự kiện | Ý nghĩa | Hành động |
|---|---|---|
| Joiner | Nhân viên mới vào | Cấp quyền theo nhóm và vai trò đã duyệt |
| Mover | Nhân viên chuyển nhóm/chức năng | Rà soát quyền cũ, thu hồi phần không còn cần và cấp quyền mới |
| Leaver | Nhân viên rời tổ chức | Chặn đăng nhập, thu hồi session/token và xử lý quyền/tài sản phụ thuộc |

Mover là tình huống dễ bị bỏ sót: chỉ thêm quyền mới mà không xóa quyền cũ có thể khiến người chuyển bộ phận tích lũy quyền qua nhiều vai trò.

## 11. Quy trình thu hồi quyền khi nhân sự nghỉ việc

Thực hiện theo ticket offboarding đã được HR/IT xác nhận. Thứ tự có thể điều chỉnh theo mức độ khẩn cấp và chính sách tổ chức.

### 11.1. Xác nhận và lập danh sách phụ thuộc

Trước khi vô hiệu hóa, hoặc đồng thời trong tình huống khẩn cấp:

1. Xác nhận danh tính, ngày/giờ hiệu lực và phạm vi tài khoản cần thu hồi.
2. Tìm các nhóm, role, workspace, project, folder và content mà user sở hữu hoặc được cấp quyền.
3. Tìm dashboard, workbook, Look, data source, extract, subscription, schedule, alert và automation do user sở hữu.
4. Tìm database credential, API key, OAuth connection, service account và token liên quan.
5. Xác định tài sản phải chuyển owner và người tiếp nhận đã được phê duyệt.

Nếu có dấu hiệu tài khoản bị xâm nhập hoặc rủi ro rò rỉ dữ liệu, ưu tiên chặn đăng nhập và thu hồi session/token ngay theo quy trình incident response; việc chuyển ownership được xử lý song song bởi quản trị viên được ủy quyền.

### 11.2. Chặn đăng nhập và thu hồi session

- Disable/block sign-in ở identity provider theo thời điểm đã duyệt.
- Revoke active sessions và refresh tokens khi nền tảng hỗ trợ.
- Thu hồi phiên đăng nhập trong BI platform nếu có cơ chế riêng.
- Xóa hoặc vô hiệu hóa thiết bị/session được quản lý khi chính sách yêu cầu.
- Kiểm tra tài khoản local, tài khoản đối tác hoặc tài khoản đăng nhập ngoài SSO.

Việc chặn tài khoản ở identity provider có thể không kết thúc mọi phiên ngay tức thì. Một số ứng dụng vẫn chấp nhận access token cho đến khi token hết hạn hoặc trạng thái disable được đồng bộ. Vì vậy, cần kiểm tra cả session và ứng dụng BI thay vì chỉ dựa vào một thao tác disable.

### 11.3. Thu hồi quyền ứng dụng và dữ liệu

- Xóa user khỏi nhóm bảo mật và nhóm BI không còn cần thiết.
- Thu hồi workspace/project/site role và direct content grants.
- Gỡ quyền semantic model, data source, database schema/table và RLS assignment.
- Xóa user attribute hoặc group value cũ nếu nó có thể mở rộng phạm vi dữ liệu.
- Thu hồi quyền export, download, share và publish.
- Kiểm tra quyền truy cập file ở SharePoint, OneDrive, Google Drive và Shared Drive.
- Kiểm tra quyền được kế thừa qua nhóm, group nesting hoặc link sharing.

Không chỉ xóa user khỏi một workspace rồi kết luận đã thu hồi toàn bộ quyền. Người dùng có thể còn quyền qua app audience, folder, project, data source hoặc một nhóm khác.

### 11.4. Chuyển quyền sở hữu và automation

Trước khi xóa tài khoản, kiểm tra:

- Owner của dashboard, workbook, Look và data source.
- Lịch gửi, subscription, alert và người nhận.
- Credentials dùng cho refresh, extract, gateway, Bridge hoặc kết nối database.
- API key, webhook và automation script.
- File nguồn, tài liệu định nghĩa KPI và release notes.
- Các kết nối được dùng bởi nhiều báo cáo.

Chuyển ownership cho người tiếp nhận đã được phê duyệt; xác minh refresh và schedule chạy được dưới danh tính mới. Không chuyển password hoặc token cá nhân của nhân viên cũ cho người khác. Hãy tạo credential/service account mới theo quy trình.

### 11.5. Xác minh và đóng ticket

1. Xác minh trạng thái disable qua admin console; dùng tài khoản kiểm thử có vai trò tương đương để kiểm tra phạm vi truy cập còn lại.
2. Kiểm tra nhóm, role và direct grants đã bị gỡ.
3. Xác minh quyền truy cập data source và file.
4. Kiểm tra session/token và API key.
5. Chạy thử các schedule/refresh đã chuyển owner.
6. Tìm log sự kiện disable, remove membership, revoke session và thay đổi ownership.
7. Ghi kết quả, người thực hiện và thời điểm.
8. Chỉ đóng ticket khi mọi mục bắt buộc đã Pass hoặc có ngoại lệ được phê duyệt.

## 12. Quản lý tài khoản dịch vụ và credential

Service account không phải tài khoản nhân viên và không nên bị thu hồi theo danh sách leaver thông thường. Tuy vậy, phải có owner nghiệp vụ/kỹ thuật và kỳ rà soát riêng.

Với mỗi service account, lưu:

| Trường | Nội dung |
|---|---|
| Account ID | ID định danh ổn định |
| Purpose | Pipeline, refresh, API hoặc automation nào sử dụng |
| Owner | Nhóm chịu trách nhiệm |
| Privileges | Phạm vi quyền và data scope |
| Credential type | Managed identity, OAuth, key hoặc secret |
| Rotation date | Ngày xoay vòng gần nhất |
| Expiry | Ngày hết hạn nếu có |
| Dependencies | Báo cáo, lịch gửi và job phụ thuộc |
| Review date | Ngày rà soát tiếp theo |

Nguyên tắc:

- Dùng danh tính workload/service account thay cho credential cá nhân khi nền tảng hỗ trợ.
- Cấp quyền tối thiểu và giới hạn tài nguyên được truy cập.
- Lưu secret trong secret manager phù hợp; không đặt trong workbook, script hoặc log.
- Xoay vòng credential theo chính sách và khi owner hoặc phạm vi sử dụng thay đổi.
- Thu hồi API key và OAuth grant không còn dùng.
- Kiểm tra pipeline và refresh sau mỗi lần xoay credential.

## 13. Ghi nhật ký và rà soát trong Power BI / Microsoft Fabric

### 13.1. Nguồn log

- **Power BI activity log:** ghi nhận hoạt động của người dùng trên Power BI, có thể truy xuất qua Get Activity Events REST API hoặc Power BI Management PowerShell cmdlet bởi quản trị viên đủ quyền.
- **Microsoft Purview audit:** cung cấp giao diện tìm kiếm unified audit log, bao gồm hoạt động Power BI và workload Microsoft 365 được hỗ trợ.
- **Microsoft Entra sign-in/audit logs:** hỗ trợ điều tra đăng nhập, thay đổi tài khoản, nhóm và session.
- **Workspace access:** kiểm tra role Admin, Member, Contributor và Viewer.

Activity log Power BI có cửa sổ truy xuất tối đa 28 ngày. Nên export định kỳ và lưu vào kho audit theo retention policy nếu cần điều tra dài hạn. Event thường xuất hiện sau một khoảng trễ; không coi log chưa xuất hiện ngay là bằng chứng không có hoạt động.

### 13.2. Rà soát và thu hồi quyền

1. Kiểm tra workspace Manage access và các group được gán.
2. Kiểm tra app audience và quyền semantic model.
3. Kiểm tra report sharing, direct access và link chia sẻ.
4. Kiểm tra RLS bằng tài khoản Viewer đại diện.
5. Kiểm tra export/download permissions và Build permission trên semantic model.
6. Khi offboarding, chặn tài khoản ở Microsoft Entra ID, revoke sessions và loại khỏi nhóm/workspace/app.
7. Kiểm tra các file Excel, OneDrive/SharePoint và dataflow mà user sở hữu.

Lưu ý:

- Power BI RLS áp dụng cho người có workspace role Viewer; Admin, Member và Contributor có quyền chỉnh sửa nội dung không bị giới hạn theo cách người xem Viewer thông thường.
- Thay đổi workspace membership có thể chỉ có hiệu lực khi người dùng đăng nhập lại. Trong offboarding, cần phối hợp disable account và revoke sessions thay vì chỉ xóa workspace role.
- Việc xóa user khỏi workspace không tự động xử lý mọi direct share, app audience, semantic model permission hoặc quyền ở nguồn dữ liệu.

Tài liệu Microsoft:

- [Track user activities in Power BI](https://learn.microsoft.com/power-bi/enterprise/service-admin-auditing)
- [Access the Power BI activity log](https://learn.microsoft.com/power-bi/guidance/admin-activity-log)
- [Give users access to workspaces](https://learn.microsoft.com/power-bi/collaborate-share/service-give-access-new-workspaces)
- [Revoke user access in Microsoft Entra ID](https://learn.microsoft.com/entra/identity/users/users-revoke-access)

## 14. Ghi nhật ký và rà soát quyền trong Tableau

### 14.1. Nguồn log

- **Admin Views:** theo dõi hoạt động site, usage và một số thông tin vận hành.
- **Admin Insights:** nguồn dữ liệu và workbook quản trị để phân tích user, role, sign-in, content và publishing; dữ liệu cập nhật theo chu kỳ.
- **Activity Log:** log sự kiện chi tiết ở cấp tenant/site, gồm đăng nhập, tương tác nội dung và thay đổi quyền; khả năng sử dụng phụ thuộc license/edition, bao gồm Tableau Advanced Management ở các triển khai tương ứng.
- **Identity provider:** ghi nhận xác thực và vòng đời tài khoản.

Activity Log có thể ghi cả thay đổi quyền tường minh trên nội dung và thay đổi quyền hiệu lực do đổi site role, group membership hoặc di chuyển nội dung. Event có actor, thời gian và resource liên quan; có thể kết hợp log với dữ liệu user/content để chuyển ID thành tên dễ đọc.

### 14.2. Rà soát và offboarding

1. Kiểm tra Users, Groups, Site Roles và Project Permissions.
2. Kiểm tra workbook, view, published data source, extract và subscription do user sở hữu.
3. Kiểm tra embedded credentials, refresh owner và Tableau Bridge.
4. Chuyển content ownership cho người tiếp nhận.
5. Xóa user khỏi nhóm hoặc site theo quy trình.
6. Xác minh người dùng không còn truy cập được site/content.
7. Kiểm tra Activity Log để xác nhận thay đổi quyền.

Tableau có thể không cho remove user khỏi site khi user vẫn sở hữu nội dung; trong một số trường hợp site role có thể chuyển thành Unlicensed thay vì xóa hẳn. Hãy xử lý ownership trước, sau đó mới hoàn tất remove/unlicense theo chính sách.

Tài liệu Tableau:

- [Activity Log overview](https://help.tableau.com/current/online/en-us/activity_log_overview.htm)
- [Audit permissions using the Activity Log](https://help.tableau.com/current/online/en-us/activity_log_audit_permissions.htm)
- [Monitor Site Activity](https://help.tableau.com/current/online/en-us/to_adminview_section.htm)
- [View, manage, or remove users](https://help.tableau.com/current/online/en-us/users_view.htm)

## 15. Ghi nhật ký và rà soát quyền trong Looker

### 15.1. Nguồn log

- **System Activity:** dữ liệu về user, group/role, query history, content access, scheduled plans và hiệu năng.
- **Admin > Users:** quản lý tài khoản, nhóm, role và user attributes.
- **Content Access:** quản lý quyền folder và nội dung.
- **Schedules / Schedule History:** xem owner, người nhận, trạng thái và lỗi delivery.
- **Audit logging của Looker (Google Cloud core):** ghi nhận các hoạt động quản trị theo cấu hình; cần xem các giới hạn về loại event và mức chi tiết.

System Activity hữu ích cho điều tra hoạt động và bổ sung monitoring nhưng không thay thế hệ thống compliance log riêng. Một số thông tin như query filters có thể hiển thị cho người có quyền xem System Activity; chỉ cấp quyền xem model này cho nhóm được phép.

### 15.2. Rà soát và offboarding

1. Kiểm tra Admin > Users: trạng thái account, Groups, Roles và Active Credentials.
2. Kiểm tra User Attributes có thể giới hạn dữ liệu.
3. Kiểm tra Content Access và quyền folder.
4. Kiểm tra Schedules, Schedule History, Alerts và External Recipients.
5. Reassign schedule owner trước khi disable hoặc delete người tạo lịch quan trọng.
6. Chuyển Look/dashboard trong personal folder hoặc tài sản cần giữ.
7. Disable user và kiểm tra kết quả.
8. Với Looker (Google Cloud core), thu hồi cả IAM/identity provider access theo cơ chế xác thực; disable user trong trang Looker không tự xóa IAM permission.

Looker khuyến nghị disable user thay vì delete trong phần lớn trường hợp vì có thể giữ lại usage history và nội dung cá nhân để điều tra. Tuy nhiên, schedule do user tạo có thể bị disable; schedule có người dùng đó làm recipient với Run schedule as recipient có thể lỗi ở lần chạy sau. Phải rà soát và chuyển owner/người nhận trước khi vô hiệu hóa.

Tài liệu Looker:

- [System Activity pages](https://docs.cloud.google.com/looker/docs/system-activity-pages)
- [Monitoring Looker usage with System Activity Explores](https://docs.cloud.google.com/looker/docs/usage-reports-with-system-activity-explores)
- [Admin settings: Users](https://docs.cloud.google.com/looker/docs/admin-panel-users-users)
- [Configuring content deliveries for Looker users](https://docs.cloud.google.com/looker/docs/configuring-deliveries)
- [Looker Core user management](https://docs.cloud.google.com/looker/docs/looker-core-user-management)

## 16. Excel, SharePoint, OneDrive và Google Sheets

### 16.1. Excel và Microsoft 365

Với workbook lưu trên SharePoint hoặc OneDrive:

- Rà soát quyền site/library/folder và quyền chia sẻ trực tiếp trên file.
- Kiểm tra link Anyone, People in organization và Specific people theo chính sách.
- Kiểm tra owner, co-owner, người có quyền edit và quyền download.
- Kiểm tra Power Query connection, credentials, refresh owner và file nguồn.
- Kiểm tra workbook được nhúng hoặc liên kết trong Teams, SharePoint page và báo cáo khác.
- Dùng Microsoft Purview audit và log SharePoint/OneDrive phù hợp để điều tra hoạt động file.

Protect Sheet hoặc Protect Workbook không thay thế quyền truy cập file. Một người không có quyền mở file vẫn cần được chặn ở lớp SharePoint/OneDrive; người có quyền mở file có thể còn đọc dữ liệu đã lưu trong workbook ngay cả khi nguồn database đã thu hồi quyền.

### 16.2. Google Sheets và Drive

Với spreadsheet trong Google Drive/Shared Drive:

- Rà soát Viewer, Commenter, Editor, owner/manager và quyền kế thừa từ Shared Drive.
- Kiểm tra direct sharing, group sharing và external sharing.
- Kiểm tra Apps Script, connected data, data connector và trigger chạy theo tài khoản cá nhân.
- Dùng Drive log events để tìm sự kiện chia sẻ, thay đổi visibility và tải xuống nếu sự kiện được hỗ trợ.
- Khi offboarding, chuyển quyền sở hữu hoặc di chuyển file theo chính sách tổ chức trước khi suspend/delete user.

Security investigation tool có thể lọc Drive log events theo actor, thời gian và visibility để tìm file bị chia sẻ ra ngoài. Khả năng điều tra phụ thuộc Google Workspace edition và quyền admin.

Tài liệu Google:

- [Drive log events](https://knowledge.workspace.google.com/admin/reports/drive-log-events)
- [Investigate file sharing](https://knowledge.workspace.google.com/admin/security/investigate-file-sharing)
- [Run a search in the audit and investigation tool](https://knowledge.workspace.google.com/admin/reports/run-a-search-in-the-audit-and-investigation-tool)

## 17. Phát hiện hoạt động bất thường

Một số quy tắc cảnh báo có thể triển khai:

| Tín hiệu | Điều kiện gợi ý | Hành động |
|---|---|---|
| Đăng nhập thất bại tăng | Nhiều lần thất bại trong thời gian ngắn | Kiểm tra identity provider và tài khoản |
| Tải dữ liệu bất thường | Export lớn hoặc nhiều lần ngoài giờ | Xác minh mục đích và quyền export |
| Chia sẻ ra ngoài | Nội dung Confidential được chia sẻ external | Xác minh owner và chính sách |
| Tăng quyền đột ngột | User được thêm Admin/Owner hoặc group nhạy cảm | Yêu cầu phê duyệt và xác nhận actor |
| Thay đổi RLS | Access filter/user attribute bị sửa | Kiểm tra change ticket và chạy test quyền |
| API key mới | Key được tạo bởi user không quản lý API | Xác minh ứng dụng và thu hồi nếu trái phép |
| Tài khoản leaver vẫn hoạt động | Có view/query/export sau thời điểm offboarding | Kích hoạt incident response |
| Lịch gửi đổi người nhận | Báo cáo nhạy cảm gửi tới địa chỉ mới | Xác minh người duyệt và phạm vi dữ liệu |

Quy tắc cảnh báo cần xét ngữ cảnh. Một lượt export lớn có thể hợp lệ trong kỳ kiểm toán; một lần đăng nhập từ IP lạ chưa đủ kết luận có xâm nhập. Điều tra bằng nhiều nguồn log, owner và change record trước khi kết luận.

## 18. Kịch bản rà soát quyền mẫu

Doanh nghiệp có ba nhóm:

| Nhóm | Phạm vi dữ liệu | Quyền |
|---|---|---|
| BI Admins | Toàn công ty | Quản trị nền tảng |
| North Managers | Region = North | Xem dashboard và dữ liệu North |
| South Managers | Region = South | Xem dashboard và dữ liệu South |

Một nhân viên chuyển từ North Managers sang South Managers.

Các bước:

1. HR xác nhận ngày hiệu lực chuyển bộ phận.
2. Business owner xác nhận quyền South cần thiết.
3. Xóa thành viên khỏi North Managers.
4. Thêm vào South Managers.
5. Kiểm tra direct grant, role và user attribute không còn giữ giá trị North.
6. Kiểm tra quyền hiệu lực qua workspace, folder, semantic model và data source.
7. Đăng nhập bằng tài khoản thử nghiệm tương đương để xác nhận chỉ thấy South.
8. Ghi log trước/sau và người duyệt.

Không chỉ thêm user vào nhóm South. Nếu user vẫn thuộc nhóm North hoặc còn direct grant xem toàn bộ dữ liệu, phạm vi truy cập có thể rộng hơn dự kiến.

## 19. Kịch bản offboarding mẫu

Nhân viên analyst-1048 nghỉ việc vào cuối ngày 15/12/2026. Tài khoản này:

- Thuộc nhóm Sales BI Analysts.
- Có quyền Viewer trên workspace Sales.
- Sở hữu một workbook Excel và một Look trong personal folder.
- Tạo hai lịch gửi báo cáo hằng ngày.
- Có API key dùng cho một script xuất dữ liệu.
- Là owner của một kết nối refresh thử nghiệm.

Kế hoạch:

| Hạng mục | Hành động | Bằng chứng hoàn tất |
|---|---|---|
| Identity | Disable sign-in, revoke sessions/tokens | Trạng thái IdP và session log |
| BI groups | Remove Sales BI Analysts | Group membership trước/sau |
| Workspace | Remove Viewer hoặc quyền tương đương | Access list và thử đăng nhập |
| Excel workbook | Chuyển owner và kiểm tra file nguồn | Owner mới, file mở được |
| Look | Chuyển nội dung cần giữ sang folder dùng chung | Link và owner mới |
| Schedules | Reassign hoặc xóa theo quyết định | Schedule owner/recipient và test run |
| API key | Revoke key và cập nhật script bằng credential mới | Key status, job test |
| Refresh connection | Chuyển sang service account được duyệt | Refresh test thành công |
| Audit | Lưu event, timestamp và ticket | Hồ sơ offboarding |

Không chia sẻ lại API key cá nhân cho người thay thế. Tạo credential mới, cấp đúng quyền và kiểm tra job trước khi đóng ticket.

## 20. Tiêu chí nghiệm thu và checklist

### 20.1. Rà soát quyền định kỳ

- [ ] Có danh sách user, group, role và resource hiện tại?
- [ ] Đã tính quyền trực tiếp, kế thừa và quyền qua nhóm?
- [ ] Đã đối chiếu HR roster và trạng thái hợp đồng?
- [ ] Đã rà soát quyền admin, owner, export và data source?
- [ ] Đã kiểm tra RLS/access filter/user attributes?
- [ ] Đã có business owner xác nhận Keep/Change/Remove?
- [ ] Đã lưu ticket, người duyệt, người thực hiện và bằng chứng?
- [ ] Đã kiểm tra lại quyền hiệu lực sau thay đổi?

### 20.2. Offboarding

- [ ] Đã xác nhận danh tính và thời điểm thu hồi?
- [ ] Đã chặn đăng nhập tại identity provider?
- [ ] Đã revoke session/refresh token và kiểm tra độ trễ?
- [ ] Đã gỡ nhóm, role, direct grants và app access?
- [ ] Đã thu hồi API key, OAuth grant và credential cá nhân?
- [ ] Đã xử lý database access, file sharing và data source?
- [ ] Đã chuyển owner của dashboard, workbook, Look và file?
- [ ] Đã chuyển hoặc xóa schedule, subscription và alert?
- [ ] Đã kiểm tra service account và automation phụ thuộc?
- [ ] Đã xác minh người dùng không còn truy cập được?
- [ ] Đã lưu log và đóng ticket với bằng chứng?

### 20.3. Audit logging

- [ ] Có danh mục event cần thu thập?
- [ ] Log có actor, action, resource, timestamp và outcome?
- [ ] Timestamp đã chuẩn hóa UTC?
- [ ] Có giám sát collector/API và khoảng trống dữ liệu?
- [ ] Retention phù hợp chính sách và giới hạn nền tảng?
- [ ] Raw log được bảo vệ khỏi sửa/xóa trái phép?
- [ ] Quyền xem log được giới hạn?
- [ ] Có quy trình điều tra và escalation?

## 21. Ma trận test case cho audit và offboarding

Dùng ma trận dưới đây trong một đợt kiểm thử quy trình. Tài khoản thử nghiệm và dữ liệu phải được phê duyệt; không dùng credential của nhân viên thật để kiểm tra.

| ID | Kịch bản | Thao tác | Kết quả chấp nhận |
|---|---|---|---|
| SEC-01 | Đăng nhập | Tạo một lần đăng nhập thành công và thất bại trong môi trường test | Có actor, timestamp, outcome và nguồn log phù hợp |
| SEC-02 | Đổi quyền | Thêm user vào nhóm BI | Log xác định actor, nhóm và user bị tác động |
| SEC-03 | Gỡ quyền | Xóa user khỏi nhóm BI | Log có sự kiện remove membership và trạng thái thành công |
| SEC-04 | Chia sẻ ngoài | Chia sẻ file test với địa chỉ ngoài tổ chức | Có thể tìm sự kiện external sharing trong nguồn log hỗ trợ |
| SEC-05 | Chuẩn hóa thời gian | So sánh timestamp giữa IdP và BI platform | Có thể đối chiếu theo UTC và correlation/ticket ID |
| SEC-06 | Access review | Một user có quyền qua group và direct grant | Báo cáo review hiển thị cả hai nguồn quyền |
| SEC-07 | Mover | Chuyển user từ North sang South | Không còn quyền North; chỉ còn phạm vi South đã duyệt |
| SEC-08 | Leaver | Disable tài khoản tại IdP | Không thể tạo phiên đăng nhập mới sau khi trạng thái được áp dụng |
| SEC-09 | Session/token | Revoke sessions/refresh tokens | Phiên/token cũ bị vô hiệu theo cơ chế và độ trễ của IdP |
| SEC-10 | BI workspace | Gỡ quyền workspace/app | User không còn truy cập nội dung theo quyền đã thu hồi |
| SEC-11 | RLS | Thử bằng Viewer thuộc North và South | Mỗi tài khoản chỉ thấy dữ liệu được phép |
| SEC-12 | Ownership | Chuyển owner dashboard/workbook | Owner mới mở, chỉnh sửa và vận hành được nội dung |
| SEC-13 | Schedule | Chuyển owner và người nhận lịch gửi | Lịch chạy thành công dưới owner mới và đúng audience |
| SEC-14 | API credential | Revoke API key cũ, cấp credential mới | Key cũ không còn dùng được; job dùng key mới chạy thành công |
| SEC-15 | Service account | Offboard người sở hữu service account | Tài khoản dịch vụ vẫn chạy theo owner/quy trình đã duyệt, không phụ thuộc credential cá nhân |
| SEC-16 | File access | Gỡ quyền SharePoint/Drive | Tài khoản thử nghiệm không còn mở được file sau khi thay đổi có hiệu lực |
| SEC-17 | Audit retention | Tìm lại event cũ theo chính sách lưu trữ | Event nằm trong thời hạn có thể truy xuất hoặc có bản lưu tập trung |
| SEC-18 | Log pipeline | Tạm ngắt collector trong môi trường test | Có cảnh báo về khoảng trống ingest và khả năng backfill |

Mỗi test case phải lưu ngày giờ, môi trường, test account, resource ID, ticket ID, expected result, actual result, log evidence và người xác nhận. Nếu test thất bại, tạo defect và không đánh dấu offboarding hoàn tất cho đến khi xử lý hoặc có ngoại lệ được phê duyệt.

**Ghi nhớ:** Thu hồi quyền không kết thúc ở thao tác disable tài khoản. Cần kiểm tra danh tính, session/token, nhóm, role, direct grants, data source, file, lịch gửi, API key và tài sản do nhân viên sở hữu. Audit log cho biết ai đã làm gì; access review xác nhận quyền nào còn cần; offboarding đóng mọi đường truy cập và bảo toàn tài sản BI cần tiếp tục vận hành.

**Tài liệu tham khảo chính thức:**

- [Power BI: Track user activities](https://learn.microsoft.com/power-bi/enterprise/service-admin-auditing)
- [Power BI: Access the activity log](https://learn.microsoft.com/power-bi/guidance/admin-activity-log)
- [Microsoft Entra: Revoke user access](https://learn.microsoft.com/entra/identity/users/users-revoke-access)
- [Tableau: Activity Log overview](https://help.tableau.com/current/online/en-us/activity_log_overview.htm)
- [Tableau: Audit permissions using Activity Log](https://help.tableau.com/current/online/en-us/activity_log_audit_permissions.htm)
- [Tableau: Remove users](https://help.tableau.com/current/online/en-us/users_view.htm)
- [Looker: System Activity](https://docs.cloud.google.com/looker/docs/system-activity-pages)
- [Looker: Admin settings — Users](https://docs.cloud.google.com/looker/docs/admin-panel-users-users)
- [Looker: Manage content deliveries](https://docs.cloud.google.com/looker/docs/configuring-deliveries)
- [Google Workspace: Drive log events](https://knowledge.workspace.google.com/admin/reports/drive-log-events)
- [Google Workspace: Investigate file sharing](https://knowledge.workspace.google.com/admin/security/investigate-file-sharing)
