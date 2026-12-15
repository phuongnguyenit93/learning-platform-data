# Cấu hình kiểm toán và lưu trữ sự kiện quản trị

Trong Bitbucket Data Center, **audit log** ghi lại những hoạt động quan trọng như thay đổi cấu hình hệ thống, quản lý người dùng/nhóm, cấp quyền, thay đổi repository/project, cấu hình branch và merge checks, các thao tác bảo mật và một số hoạt động Git/pull request. Nhật ký giúp quản trị viên xác định ai đã thực hiện thay đổi, thay đổi diễn ra trên node nào và khi nào; đồng thời hỗ trợ điều tra sự cố, phát hiện truy cập trái phép và đáp ứng yêu cầu kiểm toán.

Để audit log có giá trị trong vận hành, nhóm phải cấu hình đồng thời **phạm vi sự kiện**, **thời gian lưu trong database**, **số file audit được giữ trên từng node** và **chuyển tiếp log tới hệ thống tập trung**. Chỉ bật audit log trong giao diện là chưa đủ: dữ liệu cũ có thể bị xóa khi đạt giới hạn database hoặc log rotation; trong cluster, mỗi node có file audit cục bộ riêng; còn các sự kiện Git có tần suất cao có thể chỉ được ghi khi chọn mức coverage phù hợp.

Bài học thuộc chương **Vận hành Data Center** của mô-đun **COLLABORATION_BITBUCKET**. Trong môi trường cộng tác phát triển trên Bitbucket, audit log giúp theo dõi việc quản lý workspace/repository, phân quyền, branch, pull request, code review, merge checks, Pipelines, webhook, runner và những thay đổi cấu hình có thể ảnh hưởng đến quy trình phát triển, kiểm thử và phát hành theo nhóm.

> **Phạm vi:** Tập trung vào **Bitbucket Data Center tự quản lý**, theo tài liệu Atlassian Data Center 10.5 được đối chiếu tháng 12/2026. Tên menu, loại sự kiện và thuộc tính có thể khác theo phiên bản; kiểm tra tài liệu đúng phiên bản trước khi triển khai. Ví dụ node, user, project, thời gian lưu và quy tắc cảnh báo là giả lập. Không chỉnh sửa trực tiếp database hoặc xóa file audit để thử nghiệm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mục đích của audit log và phân biệt audit log với application log, access log và Git history.
2. Xác định các nhóm sự kiện quản trị, người dùng, phân quyền, bảo mật, project/repository và hoạt động Git/PR.
3. Phân biệt các mức coverage **Off, Base, Advanced và Full**.
4. Cấu hình coverage cho từng khu vực theo yêu cầu giám sát và khả năng lưu trữ.
5. Thiết lập thời gian lưu audit events trong database.
6. Hiểu giới hạn database 10 triệu sự kiện và vì sao retention period dài không đồng nghĩa lưu trữ vô hạn.
7. Cấu hình số lượng file audit và dung lượng rotation trên mỗi application node.
8. Thu thập JSON audit log từ tất cả node và chuyển tiếp tới Splunk, ELK/Filebeat hoặc CloudWatch.
9. Xuất CSV, tìm kiếm và lọc sự kiện phục vụ điều tra.
10. Thiết kế cảnh báo, kiểm thử audit pipeline và lập quy trình bảo quản evidence.

## 2. Audit log bảo vệ điều gì?

Audit log tập trung vào **sự kiện có ý nghĩa đối với quản trị, quyền truy cập, cấu hình và hoạt động của hệ thống**. Ví dụ:

- Ai thay đổi Base URL, mail server, license hoặc cấu hình SSH?
- Ai thêm/xóa người dùng khỏi nhóm?
- Ai cấp hoặc thu hồi Global, Project hay Repository permission?
- Ai xóa repository hoặc thay đổi default branch?
- Ai thay branch restriction, default reviewers hoặc required build merge check?
- Ai thay đổi webhook, SSH access key, token hoặc secret scanning rule?
- Có ai đăng nhập thất bại, truy cập tài nguyên không được phép hoặc vô hiệu hóa cấu hình logging?
- PR nào được mở, phê duyệt, decline hoặc merge nếu coverage được bật ở mức tương ứng?

### 2.1. Audit log không thay thế các nguồn dữ liệu khác

| Nguồn | Mục đích chính | Ví dụ |
| --- | --- | --- |
| **Audit log** | Truy vết hành động quản trị, bảo mật và một số hoạt động người dùng | Thay permission, branch restriction, cấu hình SSH, PR merge |
| **Application log** | Chẩn đoán lỗi và hoạt động bên trong ứng dụng | Exception, plugin error, database timeout |
| **Access log** | Theo dõi request HTTP tới ứng dụng | URL, status code, client/request information |
| **Git history** | Truy vết nội dung mã nguồn và commit | Commit SHA, author, branch, tag |
| **Pipelines/build log** | Theo dõi CI/CD | Build step, test result, deployment output |
| **SIEM/security platform** | Tập hợp, tương quan và lưu trữ log từ nhiều hệ thống | Bitbucket + IdP + firewall + endpoint logs |

**Audit log không phải bản ghi toàn bộ thao tác của một người dùng.** Mức coverage quyết định nhiều sự kiện nào được ghi. Ví dụ, sự kiện repository push/clone/pull và PR comments có thể chỉ xuất hiện ở mức Full. Git commit history vẫn cần dùng để phân tích thay đổi nội dung mã.

### 2.2. Những trường thông tin có thể xuất hiện

Khi mở rộng một event trong giao diện, thông tin có thể gồm:

- **IP address:** IP của người thực hiện; không phải event hệ thống nào cũng có IP người dùng, đôi khi hiển thị IP node.
- **Node ID:** node Bitbucket xử lý hành động.
- **Method:** Browser đối với thao tác qua giao diện người dùng hoặc System đối với tiến trình hệ thống.
- **Target:** thuộc tính legacy đại diện đối tượng đích.
- **Details:** thuộc tính legacy chứa thông tin bổ sung.
- **Load balancer/proxy:** thông tin liên quan proxy/LB khi triển khai qua lớp trung gian.

Một số trường không có trong các event được ghi bởi Bitbucket 6.x. Vì vậy, khi điều tra lịch sử sau nâng cấp, không được giả định mọi event cũ có đầy đủ Source, Node ID hoặc Method.

## 3. Kiến trúc lưu audit log trong Bitbucket Data Center

Bitbucket Data Center ghi audit events vào **database** và **file log trên filesystem**.

~~~mermaid
flowchart TD
    A["Bitbucket application nodes"]
    B["Audit event generation"]
    C["Shared audit configuration"]
    D["Database audit records"]
    E1["Node 1 local home /log/audit"]
    E2["Node 2 local home /log/audit"]
    E3["Node N local home /log/audit"]
    F["Admin Audit log UI / CSV export"]
    G["Log agent on each node"]
    H["Central SIEM / log platform"]
    A --> B
    C --> B
    B --> D
    B --> E1
    B --> E2
    B --> E3
    D --> F
    E1 --> G
    E2 --> G
    E3 --> G
    G --> H
~~~

### 3.1. Database audit events

Database hỗ trợ:
- Hiển thị và tìm kiếm event trong giao diện Audit log.
- Lọc sự kiện theo các bộ lọc có sẵn.
- Xuất CSV.
- Áp dụng database retention period.

Giới hạn quan trọng: database có giới hạn cứng **10.000.000 audit events**. Khi chạm giới hạn, các record cũ nhất sẽ bị xóa khi cần, bất kể retention period được đặt dài đến đâu.

### 3.2. Audit log file trên mỗi node

Đường dẫn mặc định tương đối:

~~~text
<local Bitbucket home>/log/audit/
~~~

Trong cluster:
- Mỗi application node tạo audit log file riêng trong **local home** của node đó.
- Đường dẫn thư mục tương đối cần nhất quán giữa các node để công cụ thu thập dễ cấu hình.
- File không phải một file chung tự động gom tất cả node.
- Cần cài/cấu hình log agent trên **từng application node** để tránh thiếu sự kiện từ node không được theo dõi.

File log được ghi theo định dạng JSON, **mỗi dòng tương ứng một event**. Định dạng line-oriented này phù hợp với các công cụ thu thập log như Splunk, Filebeat/ELK, CloudWatch và Sumo Logic.

### 3.3. Vì sao phải dùng cả database và file?

| Nơi lưu | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| Database | Xem, tìm kiếm, lọc, export qua giao diện | Giới hạn 10 triệu record; retention theo thời gian |
| File local trên node | JSON theo dòng, thuận tiện cho log agent và SIEM | Rotation xóa file cũ; mỗi node có file riêng |
| SIEM/kho log tập trung | Tương quan đa nguồn, lưu dài hạn, cảnh báo và phân quyền tập trung | Phải triển khai ingestion, retention, parser, storage và kiểm soát truy cập |

**Không coi database là kho lưu trữ compliance duy nhất.** Nếu cần lưu log dài hơn thời gian giữ trên database hoặc cần tập trung log từ nhiều node, phải cấu hình forwarding và retention ở nền tảng bên ngoài.

## 4. Các khu vực coverage và loại sự kiện

Bitbucket Data Center tổ chức sự kiện theo **coverage areas** và **categories**. Mỗi coverage area có thể được cấu hình mức logging riêng.

### 4.1. Các mức coverage

| Mức | Nội dung | Tác động |
| --- | --- | --- |
| **Off** | Không ghi event thuộc coverage area đó | Giảm volume nhưng mất khả năng audit khu vực |
| **Base** | Ghi các event cốt lõi, tần suất thấp và một số event cốt lõi tần suất cao | Mức nền cho giám sát quan trọng |
| **Advanced** | Gồm Base và các event bổ sung có sẵn, gồm event tần suất thấp/trung bình | Tăng độ chi tiết và dung lượng |
| **Full** | Gồm Base, Advanced và các event bổ sung để kiểm toán toàn diện hơn | Volume có thể tăng đáng kể |

Các mức Base, Advanced và Full có trong Bitbucket Data Center. **Không nên đặt Full cho mọi coverage area theo thói quen** nếu chưa đánh giá dung lượng, tải database, log volume và nhu cầu điều tra. Một số hoạt động Git và PR có tần suất cao, nên việc nâng coverage có thể làm tăng nhanh log volume.

### 4.2. Global configuration and administration

Một số event tiêu biểu:

| Mức | Event ví dụ | Giá trị kiểm toán |
| --- | --- | --- |
| Base | Base URL changed | Phát hiện thay đổi địa chỉ public |
| Base | Database migration started/failed/succeeded | Theo dõi migration và thay đổi nền tảng |
| Base | Product license changed | Truy vết thay đổi license |
| Base | SSH key global expiry/minimum length changed | Theo dõi chính sách SSH |
| Advanced | Application link created/edited/deleted | Phát hiện thay đổi tích hợp |
| Advanced | SSH settings changed | Theo dõi thay đổi Git-over-SSH |
| Advanced | Logging settings enabled/disabled | Phát hiện thay đổi trạng thái logging |
| Advanced | Secret scanning rule created/updated/deleted | Truy vết chính sách phát hiện secret |
| Advanced | Rate limiting settings changed | Theo dõi thay đổi giới hạn truy cập |

### 4.3. User management và permissions

| Khu vực | Event ví dụ | Rủi ro được theo dõi |
| --- | --- | --- |
| User management | User created/deleted/renamed | Thay đổi danh tính |
| User management | User added to/deleted from group | Thay đổi thành viên nhóm |
| User management | User group created/updated/deleted | Thay đổi nhóm |
| User management | Personal access token created/changed/deleted | Thay đổi credential |
| User management | SSH key created/deleted | Thay đổi khóa truy cập |
| Permissions | Global permission granted/revoked | Thay đổi quyền toàn instance |
| Permissions | Project permission granted/revoked | Thay đổi quyền project |
| Permissions | Repository permission granted/revoked | Thay đổi quyền repository |

Các sự kiện cấp/thu hồi permission thường thuộc Base vì đây là hành động quan trọng cần truy vết. Dùng chúng để phát hiện việc cấp quyền Admin ngoài change window hoặc thu hồi quyền của owner không có ticket.

### 4.4. Local configuration and administration

Các event quan trọng với nhóm phát triển:

| Đối tượng | Event ví dụ |
| --- | --- |
| Project | Project created/deleted/settings changed |
| Project | Project branch model changed |
| Project | Project branch permission added/updated/deleted |
| Project | Project default reviewers changed |
| Project | Project webhook created/changed/deleted |
| Repository | Repository created/deleted/imported/forked |
| Repository | Default branch changed |
| Repository | Repository settings changed |
| Repository | Repository branch permission added/updated/deleted |
| Repository | Required build merge check created/updated/deleted |
| Repository | Default reviewers changed |
| Repository | Repository webhook created/changed/deleted |
| Repository | SSH access key added/edited/deleted |
| Repository | Secret scanning rule changed |

Nhiều event cấu hình project/repository được ghi ở Base; một số event nâng cao như merge configuration hoặc reviewer groups có thể thuộc Advanced. Hãy đối chiếu bảng **Audit log events** của đúng phiên bản để xác định mức chính xác.

### 4.5. Security và authentication

| Mức | Event ví dụ | Cách dùng |
| --- | --- | --- |
| Base | Audit log configuration updated | Cảnh báo khi thay đổi cấu hình kiểm toán |
| Base | Audit log exported/search performed | Truy vết thao tác xem/xuất log |
| Base | Websudo authentication failed | Phát hiện thất bại khi nâng quyền admin |
| Base | Secret detected / scanning incomplete | Theo dõi secret scanning |
| Base | Two-step verification configuration changed | Theo dõi thay đổi 2SV |
| Advanced | User login failed | Điều tra đăng nhập thất bại |
| Advanced | SSH login failed | Điều tra xác thực Git qua SSH |
| Advanced | Unauthorized access to a resource | Phát hiện truy cập không được phép |
| Full | User logged in | Ghi nhận đăng nhập thành công |
| Full | User logged in (SSH) | Ghi nhận đăng nhập SSH thành công |

### 4.6. End user activity: Git và pull request

Đây là khu vực cần lưu ý nếu tổ chức muốn điều tra **ai đọc, clone, push hoặc thao tác PR**.

| Mức | Event ví dụ | Ý nghĩa |
| --- | --- | --- |
| Base | Repository accessed by user | Có truy cập repository |
| Base | Pull request opened/merged/declined | Truy vết vòng đời PR |
| Base | Pull request approved/reviewed | Truy vết review |
| Advanced | Branch created/deleted | Theo dõi thay đổi branch |
| Advanced | Diff succeeded | Theo dõi hoạt động xem diff |
| Advanced | Pull request rebased | Theo dõi thao tác rebase PR |
| Full | Changes pushed to repository | Theo dõi push |
| Full | Repository cloned/pulled | Theo dõi clone/pull |
| Full | Changes read/written to repository | Theo dõi hoạt động đọc/ghi |
| Full | Pull request comments/tasks created/changed/deleted | Truy vết thảo luận và task trong review |

Nếu yêu cầu kiểm toán bắt buộc ghi nhận push/clone/pull và PR comment, phải kiểm tra coverage tương ứng ở mức Full hoặc cấu hình legacy-event option phù hợp. **Không mặc định Base ghi mọi hoạt động Git.**

### 4.7. Legacy events và cấu hình ép coverage

Bitbucket Data Center có thuộc tính:

~~~properties
audit.legacy.events.logging.forced=true
~~~

Tài liệu Atlassian mô tả thuộc tính này có thể chuyển một số event legacy từ Full sang Base, ví dụ:
- Plugin container/module availability events.
- User login success/failure, bao gồm SSH.
- Repository read/write/pull/push, Git hook activity và repository clone.

Cách này có thể giúp các event cụ thể xuất hiện ở Base, nhưng **có thể làm audit log lớn hơn đáng kể**. Chỉ cân nhắc sau khi đối chiếu phiên bản, event cần thu thập, dung lượng và hiệu năng; không bật chỉ để thay thế việc thiết kế coverage.

## 5. Mở Audit log và xem sự kiện

### 5.1. Audit log toàn instance

1. Đăng nhập Bitbucket Data Center bằng tài khoản có quyền quản trị phù hợp.
2. Mở khu vực Administration.
3. Chọn **Audit log** dưới nhóm **Accounts**.
4. Tìm kiếm/lọc event theo các bộ lọc được giao diện cung cấp.
5. Mở rộng một event để xem chi tiết như actor, thời điểm, IP, node và method nếu có.

Audit log toàn instance hữu ích khi điều tra thay đổi liên quan nhiều project/repository hoặc thao tác quản trị hệ thống.

### 5.2. Project và repository audit log

Người dùng có vai trò administrator, system administrator hoặc delegated administrator có thể xem audit log theo project/repository:
1. Mở project hoặc repository cần kiểm tra.
2. Vào **Settings**.
3. Chọn **Audit log** dưới khu vực **Security**.
4. Tìm event liên quan đối tượng.

Audit log tại project/repository chỉ hiển thị **một tập con** các event được ghi trong audit log file. Khi điều tra toàn instance, đối chiếu cả global audit log và file log của node.

### 5.3. Đọc event có hệ thống

Khi xem event, ghi:
- Event name/type và coverage area.
- Actor hoặc system process.
- Timestamp và timezone.
- Node ID và IP.
- Method Browser/System.
- Target và details.
- Project/repository liên quan.
- Thay đổi trước/sau nếu event cung cấp.
- Change ticket hoặc incident liên quan.

Không chỉ chụp màn hình một event rồi kết luận điều tra hoàn tất. Cần đối chiếu chuỗi sự kiện trước/sau và nguồn độc lập như IdP, reverse proxy, firewall, Git history, PR activity và CI logs.

## 6. Cấu hình coverage và database retention

### 6.1. Mở Audit log settings

Theo giao diện Bitbucket Data Center 10.5:
1. Vào Administration → **Audit log**.
2. Trên trang Audit log, mở menu dấu ba chấm ở góc phải.
3. Chọn **Settings**.
4. Xem các coverage areas và mức logging hiện tại.
5. Chọn mức phù hợp cho từng coverage area.
6. Thiết lập **Database retention period**.
7. Chọn **Save**.
8. Ghi change ticket, người thay đổi và thời điểm.

Tên hoặc vị trí menu có thể khác nhẹ theo phiên bản.

### 6.2. Chọn coverage theo mục tiêu

Ví dụ chính sách cho một hệ thống phát triển nội bộ:

| Coverage area | Mức mẫu | Lý do |
| --- | --- | --- |
| Global configuration and administration | Advanced | Cần theo dõi thay đổi hệ thống, SSH, integrations và logging |
| User management | Base | Theo dõi user, group, token, SSH key |
| Permissions | Base | Mọi cấp/thu hồi quyền quan trọng cần ghi nhận |
| Local configuration and administration | Advanced | Theo dõi project/repo settings, branch rules, reviewers, webhooks |
| Security | Advanced | Theo dõi auth failures và unauthorized access |
| End user activity | Full | Tổ chức cần theo dõi clone/pull/push và PR comments/tasks |

Đây là **cấu hình ví dụ**, không phải cấu hình mặc định của Atlassian. Với hệ thống có volume Git lớn, Full trên End user activity có thể tạo nhiều log; cần đo thử trong staging và lập ngân sách lưu trữ.

### 6.3. Thiết lập Database retention period

Trong **Audit log → ... → Settings**:
1. Tìm trường **Database retention period**.
2. Chọn khoảng thời gian theo chính sách lưu trữ đã được phê duyệt.
3. Chọn Save.
4. Xác minh giá trị đã được lưu.
5. Kiểm tra dung lượng database và xu hướng số lượng event.

Bitbucket Data Center cho phép đặt database retention period tối đa **99 năm**. Tuy nhiên:
- Retention period dài làm tăng dung lượng database và có thể ảnh hưởng hiệu năng.
- Database có giới hạn cứng **10 triệu audit events**.
- Khi đạt giới hạn, event cũ nhất có thể bị xóa để nhường chỗ cho event mới.
- Vì vậy 99 năm là giới hạn thời gian cấu hình, **không phải cam kết giữ 99 năm trong mọi trường hợp**.

Nếu rút ngắn database retention period, event vượt quá khoảng thời gian mới sẽ bị xóa khỏi database và không còn xuất hiện trong UI. Những event đó vẫn có thể còn trong audit log file cho tới khi file bị rotation/xóa.

### 6.4. Chọn thời gian lưu theo yêu cầu thực tế

Trước khi chọn retention:
- Xác định nghĩa vụ compliance, thời gian điều tra sự cố và policy nội bộ.
- Ước lượng số event/ngày theo coverage.
- Ước lượng tăng trưởng database.
- Đo volume file trên từng node.
- Quyết định phần nào lưu trong database để tìm kiếm nhanh, phần nào lưu lâu dài trong SIEM.
- Xác định quy trình legal hold hoặc incident preservation nếu tổ chức có yêu cầu.
- Lập owner và lịch review retention.

Ví dụ minh họa:

| Lớp lưu trữ | Chính sách ví dụ | Mục đích |
| --- | --- | --- |
| Database | 180 ngày | Tìm kiếm nhanh và xem trong UI |
| File audit local | Theo giới hạn rotation đã cấu hình | Buffer log tại node |
| SIEM | 2 năm hoặc theo policy được phê duyệt | Điều tra dài hạn, tương quan sự kiện |
| Incident evidence archive | Theo hồ sơ sự cố | Giữ bản sao bất biến theo quy trình nội bộ |

Không sao chép ví dụ này thành yêu cầu pháp lý. Thời gian lưu thực tế phải được chủ sở hữu dữ liệu, security và compliance phê duyệt.

## 7. Cấu hình file retention và log rotation

### 7.1. Cơ chế rotation mặc định

Audit log file được archive khi:
- Đồng hồ của node tới **00:00 (nửa đêm)**, hoặc
- File audit hiện tại đạt **100 MB**.

Mặc định giữ **100 file**, bao gồm file hiện tại và 99 file archive. Khi đạt giới hạn, file cũ nhất bị xóa.

Với giới hạn mặc định 100 MB/file và 100 file, nên dự trù khoảng **10 GB dung lượng cho audit log trên mỗi application node**. Đây là dung lượng tham chiếu tối thiểu theo giới hạn cấu hình, chưa bao gồm log khác, filesystem overhead hoặc dự phòng tăng trưởng.

### 7.2. Thuộc tính cấu hình

Trong file `bitbucket.properties`, Atlassian tài liệu hóa:

~~~properties
com.atlassian.audit.file.max.file.size=100
com.atlassian.audit.file.max.file.count=100
~~~

| Thuộc tính | Ý nghĩa | Mặc định |
| --- | --- | ---: |
| `com.atlassian.audit.file.max.file.size` | Kích thước tối đa của audit file hiện tại trước khi archive, tính bằng MB | 100 |
| `com.atlassian.audit.file.max.file.count` | Tổng số file audit được giữ, gồm file hiện tại và archive | 100 |

Ví dụ tăng số file:

~~~properties
com.atlassian.audit.file.max.file.size=100
com.atlassian.audit.file.max.file.count=150
~~~

Khi đặt 150 file ở giới hạn 100 MB/file, cần dự trù ít nhất khoảng 15 GB cho audit log trên **mỗi application node**. Thực tế cần cộng thêm headroom và theo dõi volume theo coverage.

Thực hiện thay đổi qua quy trình quản lý cấu hình được phê duyệt:
1. Ghi lại giá trị hiện tại.
2. Tính dung lượng dự kiến trên từng node.
3. Kiểm tra filesystem còn đủ dung lượng.
4. Thay đổi thuộc tính trong cấu hình đúng vị trí theo phiên bản.
5. Áp dụng/restart theo hướng dẫn cấu hình của phiên bản đang chạy.
6. Xác minh rotation và số file sau khi có event mới.
7. Ghi lại kết quả và kế hoạch rollback.

### 7.3. Không dùng logback để cấu hình audit retention

Audit log được quản lý bởi audit component riêng. Thay đổi các appender trong `logback-spring.xml` hoặc `logback.xml` để điều chỉnh application/access log **không thay đổi filename, retention hoặc rolling policy của Bitbucket Audit log**.

Phân biệt:
- `atlassian-bitbucket.log`: application log.
- `atlassian-bitbucket-access.log`: access log.
- `<local-home>/log/audit/`: audit log.

Tài liệu Atlassian ghi nhận mặc định application log có retention 31 ngày và access log 10 ngày, nhưng các giá trị này thuộc hệ thống log khác. Không lấy retention của chúng làm retention của audit log.

### 7.4. Thời gian hệ thống và thứ tự sự kiện

Trong cluster:
- Đồng bộ NTP/time service trên mọi node.
- Dùng timezone thống nhất theo chính sách vận hành; SIEM nên chuẩn hóa timestamp về UTC.
- Lưu Node ID và nguồn host khi ingest.
- Không sắp xếp event chỉ bằng thứ tự dòng giữa các file node khác nhau.
- Khi điều tra nhiều node, đối chiếu timestamp, node ID, proxy/load balancer và request context.

Sai lệch đồng hồ giữa các node có thể khiến timeline điều tra bị đảo thứ tự hoặc tạo khoảng trống giả.

## 8. Chuyển audit log tới SIEM hoặc hệ thống log tập trung

Atlassian khuyến nghị dùng log file để tích hợp với nền tảng logging bên thứ ba. Những hệ thống thường dùng gồm:
- Splunk Enterprise/Cloud.
- Elastic Stack (ELK) qua Filebeat.
- Amazon CloudWatch Logs.
- Sumo Logic.

### 8.1. Nguyên tắc thu thập trong cluster

1. Xác định local home trên **từng node**.
2. Cài agent trên mỗi node.
3. Theo dõi thư mục `<local-home>/log/audit/`.
4. Gửi log tới hệ thống tập trung qua kênh mã hóa và xác thực.
5. Gắn metadata như hostname, node ID, environment, application và cluster.
6. Parse mỗi dòng JSON thành một event.
7. Kiểm tra rotation không làm mất event hoặc tạo ingestion gap.
8. Đối chiếu event trong UI với event đã đến SIEM.

Không chỉ cài agent ở node 1. Nếu request được load balancer chuyển sang node 2, audit event tương ứng có thể chỉ xuất hiện trong file cục bộ của node 2.

### 8.2. Filebeat/ELK

Atlassian đưa ví dụ cấu hình Filebeat theo thư mục audit:

~~~yaml
filebeat.inputs:
  - type: log
    enabled: true
    paths:
      - /var/atlassian/application-data/bitbucket/log/audit/*
~~~

Đường dẫn chỉ là ví dụ; thay bằng **local home** thực tế trên từng node. Cấu hình Filebeat có thể cần điều chỉnh theo phiên bản Filebeat đang dùng.

Vì mỗi dòng audit là một JSON event:
- Dùng parser JSON/NDJSON tương thích.
- Giữ timestamp gốc và host/node metadata.
- Tránh multiline merge vì một dòng tương ứng một event.
- Theo dõi registry/offset để agent không đọc lại hoặc bỏ qua file đã rotate.
- Đưa lỗi parse vào dead-letter/error index để điều tra.

### 8.3. Splunk Universal Forwarder

Atlassian hướng dẫn cài Splunk Universal Forwarder trên từng application node và monitor thư mục audit.

Ví dụ trên Linux:

~~~bash
./splunk add monitor <local-home>/log/audit/
~~~

Trong Splunk:
- Cấu hình receiver/indexer theo hạ tầng đã triển khai.
- Đặt source type phù hợp cho Atlassian Audit logs.
- Tách host/node và environment.
- Kiểm tra timestamp extraction và line breaking.
- Kiểm tra event count ở từng host.

Tài liệu Atlassian mô tả source type `atlassian-audit` và cách parse timestamp trong JSON audit record. Dùng cấu hình đúng phiên bản Splunk và tài liệu hiện hành; không copy nguyên cấu hình parser cũ mà không kiểm thử.

### 8.4. Amazon CloudWatch

Với Bitbucket Data Center triển khai trên AWS:
- Cài CloudWatch Agent trên từng node.
- Cấu hình file input trỏ đến `<local-home>/log/audit/*`.
- Chọn log group và log stream rõ ràng.
- Gắn metadata stack/cluster/node.
- Đặt retention của CloudWatch log group theo chính sách lưu trữ.

Atlassian Quick Start có thể cấu hình CloudWatch Agent để thu thập audit logs vào log group riêng có tên dạng `bitbucket-<aws-stack-name>-audit`. Nếu triển khai thủ công, vẫn phải kiểm tra log group, stream và agent status trên từng node.

### 8.5. Kiểm tra ingestion

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Agent trên node 1 | Đang chạy và đọc file audit |
| Agent trên node 2 | Đang chạy và đọc file audit |
| File mới được rotate | Agent tiếp tục theo dõi file hiện tại và archive |
| JSON parse | Mỗi dòng thành một event hợp lệ |
| Timestamp | Giữ timestamp gốc, chuẩn hóa timezone |
| Node metadata | Có thể xác định node phát sinh event |
| SIEM search | Tìm thấy event theo actor/time/event type |
| Alert test | Quy tắc cảnh báo nhận được event thử |
| Ingestion gap | Có cảnh báo khi một node ngừng gửi log |

## 9. Export và tìm kiếm audit events

### 9.1. Export CSV từ UI

Trên trang Audit log:
1. Chọn **Export**.
2. Chọn một trong các phạm vi:
   - **Latest 100k events**.
   - **Filtered results** (tùy chọn cho Bitbucket Data Center).
3. Chọn Export.
4. Lưu CSV vào nơi được phép, có ACL và retention phù hợp.

Bitbucket Data Center cho phép xuất tối đa **100.000 events** cho mỗi lần export. Nếu có nhiều hơn, lựa chọn Latest 100k chỉ bao gồm 100.000 event mới nhất. Filtered results cũng giới hạn tối đa 100.000 event theo tìm kiếm hiện tại.

**Không xem CSV 100k là bản export toàn bộ lịch sử.** Khi điều tra khoảng thời gian dài hoặc cần giữ log lâu dài, dùng SIEM/file log và chia truy vấn theo thời gian/phạm vi phù hợp.

### 9.2. Quy trình tìm kiếm khi điều tra

Ví dụ có nghi ngờ một repository bị thay đổi quyền:
1. Xác định repository/project và khoảng thời gian.
2. Tìm event repository permission changed/granted/revoked.
3. Xác định actor, IP, node, method và timestamp.
4. Tìm các event liên quan user/group ngay trước đó.
5. Kiểm tra branch restrictions, required build merge checks và default reviewers.
6. Đối chiếu Git history và PR activity.
7. Đối chiếu IdP/SSO, VPN, proxy và SIEM.
8. Xuất filtered results hoặc lưu evidence theo incident procedure.

### 9.3. Giới hạn lịch sử sau nâng cấp

Event được ghi trước Bitbucket 7.x có thể:
- Chưa hiển thị cho tới khi background migration hoàn tất.
- Xuất hiện thành hai entry riêng.
- Thiếu Source, Node ID và Method.

Khi điều tra lịch sử nâng cấp, ghi nhận khác biệt này để tránh kết luận event duplicate hoặc thiếu actor chỉ dựa trên giao diện mới.

## 10. Thiết kế cảnh báo cho hoạt động quản trị

Audit log trở nên hữu ích hơn khi SIEM có cảnh báo gắn với rủi ro. Các ví dụ sau là rule đề xuất, cần hiệu chỉnh theo tần suất thực tế.

| Tình huống | Event/điều kiện cần theo dõi | Mức ưu tiên mẫu |
| --- | --- | --- |
| Tắt hoặc thay đổi audit logging | Audit log configuration updated; Logging settings disabled | Critical |
| Cấp quyền admin ngoài change window | Global/project/repository permission granted/changed | High |
| Xóa user hoặc thay membership bất thường | User deleted; group membership changed | High |
| Tạo hoặc thay đổi personal access token | Access token created/modified/deleted | High |
| Thay đổi SSH key/access key | SSH key/access key created/deleted/edited | Medium/High |
| Xóa repository hoặc project | Repository/Project deleted | Critical |
| Gỡ branch restriction hoặc required build check | Branch permission deleted; required build merge check deleted | Critical |
| Tắt secret scanning | Secret scanning rule/feature disabled | Critical |
| Nhiều lần authentication failure | User login failed; SSH login failed; 2SV failures | Medium/High |
| Truy cập tài nguyên không được phép | Unauthorized access to a resource | High |
| Thay webhook hoặc Application Link | Webhook/Application link changed | Medium/High |
| Mất log từ một node | Không có event/heartbeat mới từ node trong thời gian bất thường | High |

### 10.1. Chú ý cảnh báo false positive

- Đồng bộ user directory có thể tạo nhiều event user/group tự động.
- CI bot và service accounts có thể tạo event theo lịch.
- Một đợt thay đổi permission lớn có thể là change đã được duyệt.
- Clone/pull/push volume cao có thể là hoạt động bình thường của mirror hoặc build agent.
- Full coverage có thể tạo event dày hơn đáng kể.

Rule nên xét actor, node, repository/project, IP, thời gian, change ticket và mức độ nhạy cảm của tài nguyên. Đừng cảnh báo mọi event như incident; tạo mức độ ưu tiên và quy trình triage.

### 10.2. Cảnh báo log pipeline bị gián đoạn

Ngoài event security, phải theo dõi tình trạng audit ingestion:
- Agent trên node dừng.
- File audit không tăng trong khi hệ thống có hoạt động.
- SIEM không nhận event từ một node.
- JSON parse errors tăng.
- Disk usage của local home gần ngưỡng.
- Số file archive đạt retention limit quá nhanh.
- Clock skew giữa nodes.

Nếu chỉ cảnh báo nội dung event mà không cảnh báo **mất nguồn log**, attacker hoặc lỗi vận hành có thể tạo blind spot mà đội bảo mật không biết.

## 11. Phân biệt audit log với application/access log

Atlassian duy trì các loại log khác nhau:

| File | Mục đích | Ví dụ retention mặc định theo KB |
| --- | --- | --- |
| `atlassian-bitbucket.log` | Application diagnostics | 31 ngày |
| `atlassian-bitbucket-access.log` | HTTP access requests | 10 ngày; có thể rotate theo kích thước |
| `<local-home>/log/audit/` | Audit events | Database retention và audit file rotation riêng |

Tùy chỉnh `logback-spring.xml` cho application/access logs **không tác động tới audit component**. Không dùng cách sửa logback để giải quyết yêu cầu lưu audit events.

Nếu thay đổi vị trí log application bằng thuộc tính log directory, có thể làm log không còn tự động nằm trong support zip. Đây là hành vi của application log, không phải phương án chuyển audit file. Với audit logs, cấu hình log agent trực tiếp trên node theo đường dẫn audit.

Nguồn: [Configure Bitbucket Data Center Logging](https://support.atlassian.com/bitbucket-data-center/kb/configure-bitbucket-data-center-logging/).

## 12. Bảo vệ audit log và evidence

Audit log có thể chứa:
- Username, IP address, node ID.
- Project/repository names.
- Thông tin về thay đổi quyền.
- Event details có thể nhạy cảm với kiến trúc và hoạt động nội bộ.

Biện pháp bảo vệ:
1. Giới hạn ai có thể xem global audit log, file audit và SIEM index.
2. Dùng TLS và credential riêng cho agent-to-SIEM.
3. Bảo vệ local home filesystem bằng quyền tối thiểu.
4. Giới hạn quyền xóa/sửa log; agent thu thập chỉ cần quyền đọc.
5. Lưu trữ tập trung theo retention, encryption và access policy của tổ chức.
6. Dùng immutable/WORM archive nếu chính sách compliance yêu cầu và nền tảng hỗ trợ.
7. Đồng bộ thời gian trên tất cả node và log collector.
8. Theo dõi việc thay đổi cấu hình audit logging.
9. Không đính kèm log chưa lọc vào ticket có quyền đọc rộng.
10. Khi export evidence cho incident, ghi người xuất, thời gian, filter, phạm vi và checksum nếu quy trình yêu cầu.

**Không chỉnh sửa hoặc xóa event trong database/file để làm sạch lịch sử.** Nếu có sự kiện ghi sai hoặc test event, giải thích trong ticket và giữ nguyên log theo policy.

## 13. Kiểm tra cấu hình và giới hạn theo phiên bản

### 13.1. Xác nhận cấu hình qua giao diện

Audit log settings là nơi quản trị viên cấu hình coverage, database retention và file retention. Sau khi lưu:
- Mở lại settings.
- Xác nhận coverage từng area.
- Xác nhận database retention period.
- Xác nhận maximum audit files.
- So sánh với change ticket và baseline trước thay đổi.

### 13.2. Chẩn đoán bằng database

Atlassian có Knowledge Base hướng dẫn truy vấn bảng `plugin_setting` để xem cấu hình audit trong một số phiên bản Bitbucket 7.x/8.x. Đây là nội dung phục vụ chẩn đoán có phạm vi phiên bản cụ thể.

- Không dùng query đó làm giao diện cấu hình chính.
- Không update/delete trực tiếp record trong database.
- Với phiên bản mới, ưu tiên UI và tài liệu đúng phiên bản.
- Nếu cần truy vấn DB để chẩn đoán, dùng quyền read-only, backup/approval và làm theo hướng dẫn DBA/Atlassian Support.

### 13.3. Không nhầm số file với số ngày lưu

File retention cấu hình theo **số file**, không phải số ngày cố định:
- Ngày ít event có thể tạo một file mỗi ngày.
- Ngày nhiều event có thể tạo nhiều archive do chạm ngưỡng 100 MB.
- Vì vậy 100 file không tương đương chính xác 100 ngày.
- Khi event volume tăng, khoảng thời gian được giữ trên filesystem có thể rút ngắn.

Nếu yêu cầu lưu theo số ngày hoặc năm, SIEM/archive có retention policy riêng phù hợp hơn.

## 14. Quy trình triển khai cấu hình audit trong production

### 14.1. Chuẩn bị

- Xác định phiên bản Bitbucket Data Center và đối chiếu tài liệu.
- Liệt kê các node, local home, filesystem capacity và timezone.
- Chụp coverage, database retention, file count/file size hiện tại.
- Ước lượng event volume theo coverage dự kiến.
- Chọn mục tiêu lưu database và SIEM.
- Xác nhận Splunk/ELK/CloudWatch receiver, credential và TLS.
- Chuẩn bị change ticket, người phê duyệt và rollback plan.

### 14.2. Cấu hình

1. Mở Audit log → Settings.
2. Chọn coverage theo từng area.
3. Đặt database retention period.
4. Đặt file retention count.
5. Nếu cần, điều chỉnh file size/count properties theo tài liệu phiên bản.
6. Cài/cấu hình agent trên mọi node.
7. Đưa audit file vào SIEM input.
8. Cấu hình parser JSON, node metadata và timestamp.
9. Thiết lập retention ở SIEM.
10. Thiết lập detection rules và ingestion-gap alert.
11. Lưu cấu hình và evidence thay đổi.

### 14.3. Kiểm thử sau thay đổi

- Tạo event test vô hại trên môi trường staging hoặc project/repository test.
- Xác minh event trong global Audit log.
- Xác minh event trong project/repository audit log nếu thuộc phạm vi.
- Xác minh JSON record trong file audit của node xử lý.
- Xác minh event đã đến SIEM với timestamp và node đúng.
- Kiểm tra CSV export trong giới hạn 100k.
- Kiểm tra rotation khi tới ngưỡng trong môi trường thử nghiệm.
- Xác minh alert test và trạng thái log agent.
- Ghi nhận dung lượng database và filesystem sau khi tăng coverage.

### 14.4. Rollback

Nếu ingestion, database hoặc filesystem có vấn đề:
1. Dừng thay đổi coverage/retention mới theo change procedure.
2. Khôi phục giá trị coverage và retention trước đó.
3. Giữ nguyên log đã phát sinh; không xóa để giải phóng dung lượng trước khi có approval.
4. Kiểm tra SIEM agent và backlog.
5. Đảm bảo node vẫn ghi audit file.
6. Đưa hệ thống về mức logging đã được duyệt.
7. Ghi incident và lập kế hoạch tối ưu lại dung lượng.

Không tắt toàn bộ audit log chỉ để xử lý thiếu dung lượng nếu chưa có phê duyệt rủi ro.

## 15. Ma trận kiểm thử nghiệm thu

Chỉ tạo thay đổi test trên staging hoặc project/repository thử nghiệm.

| ID | Kiểm thử | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- | --- |
| **T01** | Mở global Audit log | Admin xem được event trong phạm vi quyền | Screenshot/CSV |
| **T02** | Xem project audit log | Có subset event phù hợp | Event ID và project |
| **T03** | Đổi setting vô hại trong test | Có event config tương ứng | Event record |
| **T04** | Thay đổi group membership test | Có event user/group | Actor, timestamp |
| **T05** | Cấp/thu hồi repo permission test | Có event permission | Repository/project |
| **T06** | Thay branch restriction test | Có event policy thay đổi | Rule và actor |
| **T07** | Thay default reviewer/merge check test | Event tương ứng được ghi theo coverage | Event type |
| **T08** | Đăng nhập thất bại test | Event xuất hiện nếu Security coverage đủ mức | Actor/IP/method |
| **T09** | SSH authentication test | Event SSH theo coverage được chọn | Node, actor |
| **T10** | Git push test | Push event xuất hiện nếu coverage bao gồm | Repo, actor, timestamp |
| **T11** | PR comment test | Event comment xuất hiện nếu coverage Full | PR ID, event |
| **T12** | Kiểm tra node 1 file | JSON line được ghi | Local audit file |
| **T13** | Kiểm tra node 2 file | JSON line được ghi | Local audit file |
| **T14** | SIEM ingestion | Event từ mọi node được nhận | Search result |
| **T15** | JSON parser | Mỗi dòng parse thành một event | Parse error dashboard |
| **T16** | CSV export | Export đúng filter trong giới hạn 100k | CSV metadata |
| **T17** | Database retention | Setting đã lưu và có hiệu lực theo policy | Settings snapshot |
| **T18** | File rotation | File archive và file count đúng | File listing |
| **T19** | Disk capacity | Có headroom trên từng node | Filesystem metrics |
| **T20** | Ingestion-gap alert | Cảnh báo khi node không gửi log | Alert test |
| **T21** | Audit logging disabled event | SIEM phát hiện thay đổi cấu hình test | Alert/evidence |
| **T22** | Clock consistency | Timestamp giữa node và SIEM hợp lý | NTP/clock check |
| **T23** | Access control | Người không có quyền không xem được log | Negative test |
| **T24** | Retention review | Database/file/SIEM có policy và owner | Approved retention record |

Không cố ý vô hiệu hóa audit logging, xóa repository hoặc thay quyền production để tạo test event. Dùng thao tác test vô hại và dữ liệu giả lập.

## 16. Tình huống thực hành: kiểm toán Bitbucket Data Center của Acme

### 16.1. Bối cảnh

Công ty Acme vận hành Bitbucket Data Center với ba application nodes:
- `bb-node-01`.
- `bb-node-02`.
- `bb-node-03`.

Các nhóm sử dụng:
- Project `PAY` với repository `payments-api`.
- Project `OPS` với repository `deployment-scripts`.
- Branch `main` có branch restrictions và required build merge check.
- Pull requests yêu cầu reviewer.
- Pipelines và runner được dùng để kiểm thử/phát hành.
- SIEM Splunk nhận log từ các máy chủ ứng dụng.

Security team yêu cầu:
1. Ghi nhận mọi thay đổi Global/Project/Repository permissions.
2. Theo dõi thay đổi branch restrictions và merge checks.
3. Phát hiện tạo/xóa token, SSH key và user group.
4. Theo dõi đăng nhập thất bại và truy cập trái phép.
5. Giữ dữ liệu audit trong database để tìm kiếm nhanh.
6. Đẩy audit files từ cả ba node sang Splunk.
7. Lưu trữ tập trung theo chính sách compliance và cảnh báo khi node mất log.

### 16.2. Nhiệm vụ học viên

1. Liệt kê coverage areas và chọn mức phù hợp với yêu cầu.
2. Giải thích vì sao Full trên End user activity có thể tăng volume.
3. Đặt database retention period và tính giới hạn 10 triệu event.
4. Chọn file retention count/size và tính dung lượng cần trên từng node.
5. Xác định đường dẫn local home audit trên cả ba node.
6. Cấu hình Splunk Universal Forwarder trên từng node.
7. Xác minh JSON line parsing và timestamp extraction.
8. Tạo event test cho permission change và branch restriction trên project test.
9. Kiểm tra global audit UI, project/repository audit và SIEM.
10. Tạo cảnh báo cho việc tắt logging, xóa repo, cấp quyền Admin và tạo personal access token.
11. Tạo cảnh báo ingestion gap cho từng node.
12. Xuất CSV filtered results và nêu giới hạn 100k.
13. So sánh application log/access log với audit log.
14. Viết runbook điều tra một thay đổi permission không có change ticket.
15. Nộp báo cáo dung lượng, retention, coverage, test result và owner.

### 16.3. Tiêu chí đánh giá

| Tiêu chí | Mức đạt |
| --- | --- |
| Event coverage | Chọn đúng area/level theo yêu cầu |
| Data retention | Phân biệt DB retention, hard cap 10 triệu và file rotation |
| Cluster logging | Thu thập log từ tất cả nodes |
| SIEM | Parse JSON, giữ timestamp và node metadata |
| Alerting | Phát hiện thay đổi nhạy cảm và ingestion gap |
| Export | Hiểu giới hạn CSV 100k |
| Investigation | Đối chiếu actor, IP, node, event và nguồn ngoài |
| Security | Bảo vệ file/CSV/SIEM access |
| Evidence | Có event test và kết quả đối chiếu |
| Operations | Có owner, change record và rollback |

## 17. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy push event ở Base | Push event nằm ở coverage level cao hơn | Kiểm tra event matrix và chọn Advanced/Full hoặc option phù hợp |
| Global UI có event nhưng project audit không có | Project/repo log hiển thị subset | Dùng global log hoặc file log để điều tra |
| SIEM chỉ nhận event từ node 1 | Chỉ cài agent trên một node | Cài/cấu hình agent trên mọi application node |
| Audit file không xuất hiện ở shared home | File nằm trong local home mỗi node | Kiểm tra đúng local home/log/audit |
| Audit file bị xóa sớm | Chạm file count limit hoặc volume tăng | Tăng file count/size hợp lý và chuyển log ra SIEM |
| Database UI mất event cũ | Retention period hoặc giới hạn 10 triệu record | Kiểm tra database retention và archive tập trung |
| Đặt 99 năm nhưng vẫn mất event cũ | Database hard cap 10 triệu | Dùng SIEM/archive, không dựa vào retention period đơn lẻ |
| CSV không có toàn bộ lịch sử | Export tối đa 100.000 events | Chia filter/time range hoặc truy vấn SIEM |
| Filebeat báo JSON parse error | Parser hoặc file input không khớp JSON line | Kiểm tra encoding, multiline và NDJSON parser |
| Log trùng sau restart agent | Registry/offset hoặc input state bị reset | Kiểm tra agent state và quy trình restart |
| Event timestamp lệch giữa nodes | Clock skew/NTP chưa đồng bộ | Kiểm tra time service, timezone và SIEM normalization |
| Tăng Full làm disk tăng nhanh | Event Git/PR tần suất cao | Đánh giá coverage, file retention và SIEM capacity |
| Sửa logback nhưng audit retention không đổi | Audit component độc lập với application logging | Dùng Audit log settings và audit file properties |
| Thay file count nhưng không đủ dung lượng | Chưa tính dung lượng theo từng node | Tính max file size × max file count × số node |
| Không thấy actor/IP trong event cũ | Event trước Bitbucket 7.x thiếu một số trường | Đối chiếu migration note và nguồn log khác |
| Không có cảnh báo dù audit file còn ghi | Rule/index/ingestion mapping chưa đúng | Kiểm tra parser, index, field mapping và alert condition |
| SIEM có event nhưng không xác định node | Thiếu host/node metadata | Gắn host identity trong log agent và giữ Node ID trong event |

## 18. Checklist vận hành audit log

**Cấu hình sự kiện**
- [ ] Đã xác định coverage area cần audit.
- [ ] Base/Advanced/Full được chọn theo yêu cầu và volume.
- [ ] Event push/clone/pull/PR comments được bật nếu cần.
- [ ] Thay đổi audit configuration có change ticket.
- [ ] Có cảnh báo khi logging bị tắt hoặc thay đổi bất thường.

**Database và file retention**
- [ ] Database retention period có owner phê duyệt.
- [ ] Đã tính tới hard limit 10 triệu event.
- [ ] File max size/count được ghi lại.
- [ ] Disk capacity được tính riêng cho mỗi node.
- [ ] Có cảnh báo disk usage và file rotation.
- [ ] Không dùng logback để thay đổi audit retention.
- [ ] Có lịch chuyển log sang SIEM/archive.

**Cluster và SIEM**
- [ ] Mọi node có audit file local.
- [ ] Mọi node có log agent.
- [ ] SIEM nhận event từ mọi node.
- [ ] JSON line parsing hoạt động.
- [ ] Timestamp/timezone được chuẩn hóa.
- [ ] Có ingestion-gap alert.
- [ ] SIEM retention theo policy.
- [ ] Quyền truy cập và export log được kiểm soát.

**Điều tra và evidence**
- [ ] Có runbook tìm event theo actor, IP, node, project/repo.
- [ ] Biết export CSV tối đa 100k.
- [ ] Biết giới hạn của project/repo audit UI.
- [ ] Đối chiếu với IdP, proxy, Git history, PR và CI logs.
- [ ] CSV/evidence có owner, timestamp và access control.
- [ ] Có kiểm thử định kỳ và signoff.

## 19. Tài liệu Atlassian tham khảo

1. [View and configure the audit log — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/view-and-configure-the-audit-log-1904481403.html) — giao diện global/project/repository audit, database retention, coverage, giới hạn 10 triệu events và CSV export.
2. [Audit log events — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/audit-log-events-1904481420.html) — danh sách event theo coverage areas, categories và mức Base/Advanced/Full.
3. [Audit log integrations — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/audit-log-integrations-996643661.html) — audit JSON file, rotation, properties, Splunk, Filebeat, CloudWatch và Sumo Logic.
4. [Configure Bitbucket Data Center Logging](https://support.atlassian.com/bitbucket-data-center/kb/configure-bitbucket-data-center-logging/) — phân biệt application/access log với audit component và giới hạn logback.
5. [How to query audit log settings in Bitbucket Datacenter?](https://support.atlassian.com/bitbucket-data-center/kb/how-to-query-audit-log-settings-in-bitbucket-datacenter/) — truy vấn chẩn đoán settings trong các phiên bản 7.x/8.x, không thay thế cấu hình qua UI.

## 20. Ghi nhớ

**Audit log phải được cấu hình như một pipeline từ lúc tạo event đến khi lưu trữ và điều tra.** Chọn coverage đúng để ghi những hoạt động quản trị, permission, security, branch, merge checks, Git và PR cần theo dõi; đặt database retention có tính đến giới hạn 10 triệu events; cấu hình file rotation theo dung lượng trên từng application node; và chuyển JSON audit files từ tất cả node sang SIEM. Database retention, file retention và SIEM retention là ba lớp khác nhau. Không dùng application log hoặc access log thay cho audit log, không sửa logback để thay đổi audit retention, và không coi CSV 100k là bản export toàn bộ lịch sử. Khi nghiệm thu, hãy tạo event test, xác minh trong UI, file JSON và SIEM, kiểm tra cảnh báo, dung lượng, timestamp và ingestion gap. **Một cấu hình audit chỉ đáng tin khi sự kiện nhạy cảm được ghi, được giữ đủ lâu, có thể tìm lại và không biến mất khi một application node gặp sự cố.**

