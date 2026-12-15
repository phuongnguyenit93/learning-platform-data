# Kết nối Jira, Bamboo hoặc Jenkins trong hệ thống tự quản lý

## 1. Mục tiêu và phạm vi

Bitbucket Data Center quản lý Git repositories, branches, pull requests và code review trong hạ tầng do tổ chức vận hành. Trong quy trình phát triển hoàn chỉnh, Jira Software quản lý issues và tiến độ công việc; Bamboo hoặc Jenkins thực hiện build, test và deployment. Khi các hệ thống được kết nối đúng cách, developer có thể theo dõi luồng từ issue đến commit, pull request, build result và release tại nơi họ đang làm việc.

Bài học hướng dẫn kết nối Bitbucket Data Center với:

- **Jira Software Data Center:** liên kết issue keys với branches, commits, pull requests và build/deployment information.
- **Bamboo Data Center:** lấy source từ Bitbucket, kích hoạt builds khi repository thay đổi và gửi build status/test results trở lại Bitbucket.
- **Jenkins:** nhận webhook, checkout source, chạy Jenkins Pipeline và công bố build status để Bitbucket hiển thị kết quả trong commit và pull request.

Bài thuộc chương **Data Center** của module **COLLABORATION_BITBUCKET**. Module tập trung vào cộng tác phát triển qua workspace, repository Git, phân quyền, branch, pull request và code review; người học áp dụng merge checks, webhook, runner và biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm.

Sau bài học, bạn có thể:

1. Mô tả luồng tích hợp giữa Bitbucket, Jira Software và hệ thống CI.
2. Tạo và kiểm tra Application Links giữa các Atlassian Data Center applications.
3. Chọn OAuth authentication hoặc OAuth with impersonation theo user directory và yêu cầu truy cập.
4. Liên kết Bitbucket với Jira để hiển thị development information trên issue.
5. Cấu hình Bamboo sử dụng Bitbucket repository và nhận push/branch events.
6. Cài đặt Jenkins Bitbucket Server Integration plugin và cấu hình instance, credentials, consumer và webhook.
7. Phân biệt webhook trigger với build status callback.
8. Cấp quyền tối thiểu cho service accounts, tokens và users.
9. Cấu hình Required Builds merge check để chặn merge khi CI chưa thành công.
10. Chẩn đoán lỗi URL, TLS, OAuth, permissions, webhook delivery và build status.
11. Hoàn thành lab từ issue Jira đến pull request có build status trên Bitbucket.

> **Phạm vi sản phẩm:** Bài dành cho Bitbucket Data Center tự quản lý. Bitbucket Data Center không có Bitbucket Pipelines native như Bitbucket Cloud; CI thường được cung cấp bởi Bamboo, Jenkins hoặc hệ thống tương đương. Ví dụ giao diện có thể khác theo product version và plugin version. Các mốc tương thích trong bài được đối chiếu ngày **15/12/2026**; trước khi triển khai production, kiểm tra supported-version matrix của đúng bản đang chạy.

## 2. Kiến trúc tích hợp và luồng dữ liệu

### 2.1. Vai trò của từng hệ thống

| Hệ thống | Trách nhiệm | Dữ liệu được chia sẻ |
| --- | --- | --- |
| Bitbucket Data Center | Git repositories, branches, pull requests, reviews và merge policy | Commit SHA, branch, PR, issue key, webhook events, build status |
| Jira Software | Issues, backlog, workflow, project permissions và development panel | Issue keys, branches, commits, PRs, builds và deployments |
| Bamboo | Build plans, plan branches, tests, artifacts và deployments | Source checkout, build result, test summary, build URL |
| Jenkins | Freestyle jobs, Pipeline, Multibranch Pipeline và build automation | Source checkout, webhook events, build status, test summary, build URL |
| Application Links | Thiết lập trust và authentication giữa các applications | OAuth authorization, application identity, request/response |
| Webhooks | Thông báo event từ repository đến CI | Push, branch và pull request events |
| Build status API/plugin | Gửi kết quả CI về commit | SUCCESSFUL, FAILED, INPROGRESS, URL, build key và test summary |

Application Link và webhook giải quyết hai việc khác nhau. Application Link tạo kết nối xác thực giữa applications; webhook thông báo event cụ thể để CI bắt đầu công việc. Build status là phản hồi từ CI về commit sau khi build chạy. Chỉ tạo webhook mà không cấu hình build status sẽ khiến Jenkins có thể chạy nhưng Bitbucket không hiển thị kết quả. Ngược lại, gửi build status không tự tạo trigger khi có push.

### 2.2. Luồng tổng thể

~~~mermaid
flowchart TD
    A["Developer tạo issue Jira"] --> B["Tạo branch và commit có issue key"]
    B --> C["Push source lên Bitbucket Data Center"]
    C --> D["Bitbucket liên kết issue và phát event"]
    D --> E["Bamboo hoặc Jenkins nhận event"]
    E --> F["Checkout commit và chạy build/test"]
    F --> G{"Build thành công?"}
    G -->|Yes| H["Gửi SUCCESSFUL build status"]
    G -->|No| I["Gửi FAILED build status"]
    H --> J["Bitbucket cập nhật commit và PR"]
    I --> J
    J --> K["Merge checks đánh giá PR"]
    K --> L{"Đủ approvals và required builds?"}
    L -->|No| M["Giữ PR chưa thể merge"]
    L -->|Yes| N["Reviewer/maintainer merge PR"]
    N --> O["Jira hiển thị development progress"]
~~~

### 2.3. Luồng theo chiều

- **Bitbucket → Jira:** issue key trong branch, commit hoặc pull request giúp Jira liên kết development information với issue.
- **Bitbucket → Bamboo/Jenkins:** push hoặc pull request event kích hoạt build.
- **Bamboo/Jenkins → Bitbucket:** CI gửi trạng thái build, test summary và link tới kết quả.
- **Bitbucket → developer:** commit và pull request hiển thị build status, giúp reviewer biết commit đã được kiểm thử chưa.
- **Bitbucket merge checks:** kiểm tra approvals, tasks, build status và các điều kiện khác trước khi cho merge.

## 3. Kiểm tra version và compatibility trước khi kết nối

Không nên bắt đầu bằng cách cài plugin hoặc tạo link ngay. Trước hết, lập bảng version của tất cả applications và plugin.

### 3.1. Mốc tương thích cần biết

| Thành phần | Mốc tài liệu đối chiếu ngày 15/12/2026 | Ý nghĩa |
| --- | --- | --- |
| Bitbucket Data Center | 11.0 phát hành ngày 08/12/2026 | Ví dụ tính năng và REST API trong bài dùng tài liệu 11.0 khi có sẵn. |
| Application Links trên Bitbucket 11.0 | AppLinks 12.0.6 được liệt kê trong version matrix | Kiểm tra AppLinks bundled version trên cả hai phía. |
| OAuth 2.0 cho Bitbucket | Bitbucket 10.1+ | Có thể dùng OAuth 2.0 cho Application Links khi phía còn lại cũng hỗ trợ. |
| OAuth 2.0 cho Jira Software | Jira Software 11.2+ | Jira cũ hơn có thể cần phương thức OAuth tương thích với version đó. |
| OAuth 2.0 cho Bamboo | Bamboo 12.0+ | Kiểm tra AppLinks và Bamboo release tương ứng. |
| Bamboo Data Center | Tài liệu Bamboo latest hiển thị 13.0 | Dùng integration guide theo version thực tế; không chỉ dựa vào nhãn latest. |
| Required Builds với Bamboo | Bamboo 7.1+ | Cần build integration được hỗ trợ để tạo required build status. |
| Required Builds với Jenkins | Bitbucket Server Integration plugin 2.0.0+ | Dùng plugin hỗ trợ Integrated CI/CD, không mặc định mọi Jenkins webhook plugin đều tương đương. |
| Jenkins Bitbucket Server Integration plugin | Jenkins 2.492.3+, Bitbucket Server 8.19+, Java 17+ theo trang plugin hiện tại | Xác minh plugin release/compatibility với Jenkins và Bitbucket đang dùng. |

Bitbucket Data Center 11.0 đi kèm AppLinks 12.0.6 theo version matrix. Các sản phẩm Atlassian có thể sử dụng các phiên bản AppLinks khác nhau, nhưng vẫn phải kiểm tra danh sách incompatibilities. Nếu một bên đang dùng AppLinks rất cũ, việc tạo link với bên còn lại có thể lỗi hoặc yêu cầu nâng cấp.

### 3.2. Hai lưu ý về version

1. OAuth 2.0 chỉ hoạt động khi **cả hai phía** đáp ứng phiên bản hỗ trợ. Ví dụ Bitbucket 11.0 không làm cho Jira 10.x tự động hỗ trợ OAuth 2.0.
2. Jenkins plugin có quy trình Application Link riêng. Không áp dụng máy móc hướng dẫn OAuth 2.0 dành cho hai Atlassian applications vào plugin Jenkins; tài liệu plugin hiện hành nêu rõ loại External Product dựa trên OAuth 2.0 không được plugin này hỗ trợ.

Trước production, ghi lại product version, AppLinks version, plugin version, Java runtime và compatibility evidence. Không chỉ kiểm tra rằng plugin có thể cài đặt; phải kiểm tra cả webhook, checkout, build status và PR merge checks.

## 4. Điều kiện hạ tầng và quyền quản trị

### 4.1. Chuẩn bị URL và network

Mỗi application cần một Base URL ổn định, ví dụ:

~~~text
Bitbucket: https://bitbucket.example.com
Jira:      https://jira.example.com
Bamboo:    https://bamboo.example.com
Jenkins:   https://jenkins.example.com
~~~

Đây là hostname minh họa. Dùng public Base URL mà các applications thực sự nhìn thấy, kể cả context path nếu có.

Kiểm tra:

- DNS phân giải đúng từ các application nodes.
- Reverse proxy chuyển tiếp đúng scheme, host và context path.
- TLS certificate hợp lệ, hostname khớp và certificate chain đầy đủ.
- Bitbucket có thể gọi endpoint của Jira, Bamboo hoặc Jenkins theo luồng cần thiết.
- CI có thể checkout repository từ Bitbucket qua SSH hoặc HTTPS.
- Webhook receiver có thể nhận request từ Bitbucket.
- Firewall chỉ mở các kết nối cần thiết; không mở rộng inbound access chỉ để thử nghiệm.
- Các hệ thống không bị redirect về hostname nội bộ hoặc địa chỉ localhost.

Nếu các applications chạy cùng máy, phải dùng context paths khác nhau để tránh xung đột session và OAuth callback. Ví dụ Jira và Bamboo không nên cùng chiếm một root context trên cùng host/port.

### 4.2. Quyền cần chuẩn bị

| Vai trò | Quyền cần có |
| --- | --- |
| Bitbucket administrator | Quản lý Application Links và cấu hình hệ thống |
| Jira System Administrator | Tạo link ngược và cấu hình Jira integration |
| Bamboo administrator | Tạo link, cấu hình linked repositories và build plans |
| Jenkins administrator | Cài plugin, cấu hình credentials, instance và consumers |
| Project administrator | Quản lý project permissions và linked repositories theo policy |
| Repository administrator | Quản lý webhooks, repository settings và Required Builds |
| Developer/reviewer | Quyền đọc repository, xem PR và thực hiện review theo vai trò |
| CI service identity | Quyền đọc source, gửi build status và truy cập API cần thiết |

Để tạo Application Link hai chiều, thông thường cần administrator trên cả hai instances. Nếu chỉ có quyền admin một phía, có thể tạo link một chiều trong một số luồng, nhưng các tính năng yêu cầu callback hoặc link ngược sẽ không đầy đủ.

## 5. Application Links và mô hình xác thực

### 5.1. Application Link là gì?

Application Links là thành phần tích hợp được đóng gói trong các Atlassian applications. Link lưu mối quan hệ giữa local application và remote application, hỗ trợ xác thực các request và cho phép các ứng dụng trao đổi thông tin theo permission của người dùng hoặc integration identity.

Application Link không tự động cấp quyền xem mọi repository, Jira issue hay Bamboo plan. Người dùng vẫn phải có quyền ở application đích.

### 5.2. Tạo Application Link hai chiều

Có thể bắt đầu từ Bitbucket hoặc Jira. Ví dụ tạo link từ Bitbucket:

1. Đăng nhập Bitbucket bằng system administrator.
2. Mở **Administration → Application Links**.
3. Nhập Base URL của Jira Software.
4. Chọn **Create new link**.
5. Kiểm tra thông tin application được phát hiện.
6. Chọn tạo link ngược từ Jira về Bitbucket nếu wizard cung cấp lựa chọn đó.
7. Đăng nhập Jira bằng System Administrator để hoàn tất reciprocal link.
8. Chọn authentication mode phù hợp.
9. Lưu link và chạy test connection/diagnostics nếu có.
10. Mở Application Links ở cả hai phía để xác nhận hai chiều.

Khi kết nối Bamboo, thực hiện tương tự từ Bitbucket đến Bamboo. Với Jenkins, tuân thủ consumer registration flow riêng của plugin ở phần 8.

### 5.3. OAuth authentication và OAuth with impersonation

Application Links có hai mô hình OAuth chính:

| Mô hình | Cách hoạt động | Khi nào dùng |
| --- | --- | --- |
| OAuth authentication | Người dùng được chuyển tới application từ xa để xác thực; request sử dụng quyền của account đã xác thực ở phía remote | Hai applications có user directories khác nhau hoặc username không đồng nhất |
| OAuth with impersonation | Local application gửi request trên danh nghĩa user đang đăng nhập; remote application áp dụng quyền của user đó | Hai Atlassian applications dùng chung userbase, thường qua LDAP/Crowd/identity directory |

OAuth with impersonation yêu cầu hai phía là Atlassian applications và chia sẻ cùng userbase. Không chọn chế độ này chỉ vì username của một vài users tình cờ giống nhau.

Với Jira Software Development panel, tài liệu Application Links yêu cầu OAuth authentication để hiển thị đầy đủ development details. Nếu dùng impersonation hoặc cấu hình authentication không phù hợp, người dùng có thể chỉ thấy thông tin tổng hợp hoặc thiếu chi tiết.

### 5.4. OAuth 2.0 và phương thức cũ

Atlassian khuyến nghị OAuth 2.0 cho Application Links giữa các product versions hỗ trợ. Theo tài liệu hiện hành:

- Jira Software 11.2+ hỗ trợ OAuth 2.0 cho Application Links.
- Bitbucket Data Center 10.1+ hỗ trợ OAuth 2.0.
- Bamboo Data Center 12.0+ hỗ trợ OAuth 2.0.

Trusted Applications và Basic Access không còn được Application Links 5.2+ hỗ trợ. Với hệ thống cũ hơn, hãy kiểm tra version matrix và hướng dẫn nâng cấp authentication. Không chuyển sang Basic authentication chỉ để làm cho link hoạt động tạm thời.

### 5.5. Kiểm tra trạng thái Application Link

Application Links có thể hiển thị các trạng thái như:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| CONNECTED | Link hoạt động với loại connection được hỗ trợ | Tiếp tục kiểm tra permission ở từng application |
| CONFIGURED | OAuth 2.0 link đã được cấu hình nhưng chưa xác minh được trạng thái tự động | Dùng More → Test connection |
| Authenticate to see status | Cần xác thực với remote application trước khi hiển thị trạng thái | Thực hiện authorization |
| UPGRADE CONFIG | Link có thể dùng authentication type cũ/deprecated | Chuyển sang phương thức được hỗ trợ theo version matrix |

Một trạng thái CONFIGURED không đồng nghĩa mọi workflow đã hoạt động. Hãy kiểm thử một thao tác thực tế như mở Jira issue từ Bitbucket, checkout repository trong Bamboo hoặc tạo webhook Jenkins.

## 6. Kết nối Bitbucket Data Center với Jira Software Data Center

### 6.1. Tạo link từ Bitbucket

1. Mở **Bitbucket Administration → Application Links**.
2. Nhập URL của Jira Software Data Center.
3. Chọn Create link.
4. Hoàn tất wizard và bật link-back từ Jira về Bitbucket.
5. Chọn OAuth authentication hoặc OAuth with impersonation theo userbase.
6. Xác nhận Application Link xuất hiện ở cả hai applications.

Tài liệu Bitbucket nêu rằng full integration cần automatic link-back từ Jira về Bitbucket. Việc tạo link một chiều có thể đủ cho một số request, nhưng không nên xem đó là cấu hình hoàn chỉnh cho development integration.

### 6.2. Liên kết issue key với development work

Bitbucket nhận diện Jira issue keys trong development work. Ví dụ:

~~~text
Jira issue: PAY-123
Branch:     feature/PAY-123-add-validation
Commit:     PAY-123 Add validation for payment request
Pull request title: [PAY-123] Add payment validation
~~~

Khi issue key được nhận diện, Jira có thể hiển thị:

- Branch liên quan đến issue.
- Commits có chứa issue key.
- Pull request liên quan.
- Review và trạng thái PR.
- Build/deployment information nếu CI được tích hợp.

Bitbucket bắt đầu quét commit messages để tìm issue keys sau lần push đầu tiên kể từ khi tạo Application Link. Việc đồng bộ có thể mất một khoảng thời gian; không kết luận integration hỏng ngay khi vừa tạo link.

### 6.3. Quyền ở Jira và Bitbucket

Để người dùng thấy Development panel trong Jira:

- Người dùng cần quyền **View Development Tools** trong Jira.
- Người dùng cần Browse Projects hoặc quyền xem issue tương ứng.
- Bitbucket phải cho người dùng đọc repository, branch hoặc pull request cần xem.
- Jira permissions vẫn được áp dụng; người không có quyền transition issue sẽ không thấy các thao tác transition từ Bitbucket.

Các plugin hệ thống cần thiết cho Jira development integration phải được bật. Trên Bitbucket, các plugin điều hướng và development summary được đóng gói và thường bật mặc định; nếu bị disable, kiểm tra lại trong Manage apps/System plugins.

### 6.4. Jira Software Cloud là một luồng riêng

Nếu Jira là Jira Software Cloud nhưng Bitbucket vẫn tự quản lý:

- Application Link có thể dùng để hiển thị issue context và một số tính năng tương tác.
- OAuth credential riêng có thể được dùng để gửi development information từ Bitbucket Data Center lên Jira Cloud.
- Nếu Bitbucket nằm sau firewall, Atlassian khuyến nghị dùng Application Tunnel khi phù hợp.
- Nếu không dùng tunnel, server cần SSL certificate hợp lệ và có thể được Atlassian Cloud truy cập theo hướng dẫn firewall/IP ranges.

Không dùng cấu hình Jira Data Center như thể Jira Cloud là một server nội bộ. Với Jira Cloud, tạo OAuth credentials và scopes theo tài liệu Jira Cloud hiện hành.

## 7. Kết nối Bitbucket Data Center với Bamboo

### 7.1. Tạo Application Link

1. Đăng nhập Bitbucket bằng administrator.
2. Mở **Bitbucket → Application Links**.
3. Nhập Base URL của Bamboo.
4. Chọn Create new link.
5. Hoàn tất reciprocal link nếu cần full integration.
6. Chọn authentication phù hợp với userbase.
7. Kiểm tra Bamboo xuất hiện trong danh sách linked applications.

### 7.2. Tạo linked repository trong Bamboo

Atlassian khuyến nghị cấu hình linked source repository ở global level để các plans có thể dùng chung repository connection được quản trị tập trung.

Trong Bamboo:

1. Mở **Administration → Linked repositories** hoặc khu vực quản lý source repositories tương ứng version.
2. Chọn Add repository.
3. Chọn repository host **Bitbucket Data Center** hoặc nhãn cũ **Stash** tùy version.
4. Chọn Bitbucket instance đã được liên kết.
5. Chọn project, repository và branch.
6. Kiểm tra authentication/checkout access.
7. Test repository connection và lưu.

Nếu chỉ một plan cần repository, có thể cấu hình ở plan/job level; tuy nhiên global linked repository thường dễ quản trị credential và reuse hơn.

### 7.3. SSH và HTTPS checkout

Bamboo cần checkout source từ Bitbucket:

- Native Bitbucket Data Center integration có thể yêu cầu SSH access được bật trên Bitbucket.
- Nếu SSH chưa được bật hoặc không phù hợp với network policy, cấu hình HTTP repository type và credentials được hỗ trợ.
- Kiểm tra Bamboo agent có thể kết nối tới Bitbucket hostname/port.
- Nếu dùng SSH, cài trusted host key và private key phù hợp trên agent theo chính sách bảo mật.
- Không đặt private key trực tiếp trong plan script hoặc repository.

### 7.4. Push trigger và plan branches

Sau khi linked repository được cấu hình đúng, Bamboo có thể:

- Tự động chạy build khi developer push changes.
- Tự động tạo/cập nhật plan branches khi branch được tạo hoặc cập nhật.
- Đồng bộ thay đổi khi branch bị xóa.
- Hiển thị commits trong build details.
- Gửi build results và test feedback về Bitbucket.

Bamboo 6.0+ hỗ trợ tạo plan branches từ pull requests theo integration guide. Tài liệu Bamboo có giới hạn đối với forked repositories; kiểm tra behavior của phiên bản đang dùng nếu workflow phụ thuộc PR từ fork.

Khi sử dụng native Bitbucket Data Center integration, không cần cấu hình polling định kỳ cho mỗi branch hoặc tự tạo webhook riêng nếu cơ chế tích hợp đã tự đăng ký event. Kiểm tra plan repository configuration và event flow trước khi thêm webhook thủ công để tránh build trùng.

### 7.5. Build status và test results

Bamboo có thể gửi build result, test summary và link tới build logs/artifacts về Bitbucket. Kết quả hiển thị trong commit, branch và pull request views.

Một số thao tác từ Bitbucket sang Bamboo yêu cầu user authorize actions. Mỗi user thực hiện authorization theo quy trình trên giao diện. Quyền thực tế phụ thuộc cấu hình Bamboo và permission của user; Application Link không cấp quyền chạy mọi build cho tất cả developers.

## 8. Kết nối Bitbucket Data Center với Jenkins

### 8.1. Chọn đúng plugin

Để sử dụng Integrated CI/CD với Bitbucket Data Center, đánh giá plugin **Atlassian Bitbucket Server Integration** trên Jenkins. Dù tên plugin còn chứa từ Server, trang plugin hiện hành mô tả tích hợp với Bitbucket Server/Data Center.

Plugin hỗ trợ:

- Jenkins Freestyle jobs.
- Jenkins Pipeline.
- Multibranch Pipeline.
- Secure credential management để clone/fetch source.
- Tạo repository webhooks tự động.
- Gửi build statuses về Bitbucket.
- Hiển thị test summary, duration và link đến build logs.

Trang plugin hiện liệt kê các yêu cầu tối thiểu Jenkins 2.492.3+, Bitbucket Server 8.19+ và Java 17+. Kiểm tra release/plugin compatibility hiện hành trước khi nâng cấp hoặc cài đặt.

Không nhầm plugin này với plugin tên **Bitbucket** dùng webhook endpoint tổng quát. Plugin tổng quát có thể kích hoạt job khi push, nhưng không mặc nhiên cung cấp đầy đủ Application Links, build actions và Required Builds integration.

### 8.2. Cài plugin

Trong Jenkins:

1. Mở **Manage Jenkins → Plugins**.
2. Tìm **BitBucket Server Integration**.
3. Kiểm tra plugin publisher, version và compatibility.
4. Cài plugin theo change window.
5. Kiểm tra trạng thái cài đặt và restart nếu plugin version yêu cầu.

Không cài plugin không rõ nguồn hoặc plugin đã ngừng cập nhật vào Jenkins production.

### 8.3. Khai báo Bitbucket instance trong Jenkins

1. Mở **Manage Jenkins → Configure System**.
2. Tìm phần Bitbucket Server Integration.
3. Chọn Add a Bitbucket Server instance.
4. Nhập instance name và Bitbucket Base URL.
5. Chọn HTTP access token đã được tạo riêng cho integration.
6. Lưu token trong Jenkins Credentials Store.
7. Chọn Test connection.
8. Lưu cấu hình.

Plugin yêu cầu ít nhất một Bitbucket HTTP access token có project admin permission để tự động cấu hình build triggers khi tạo Jenkins job. Quyền này khá rộng; nên giới hạn token vào account/service identity riêng, theo dõi việc sử dụng và rotate/revoke khi integration thay đổi. Không dùng token cá nhân của administrator làm credential dùng chung lâu dài.

### 8.4. Tạo Application Link consumer theo hướng dẫn Jenkins plugin

Plugin có một quy trình consumer registration riêng:

**Trong Jenkins**

1. Mở **Manage Jenkins → Manage Bitbucket Server consumers**.
2. Chọn Register new consumer.
3. Nhập Consumer name.
4. Tạo Consumer key duy nhất.
5. Tạo Shared secret đủ mạnh.
6. Nhập Callback URL là Base URL của Jenkins hoặc callback URL theo cấu hình plugin.
7. Lưu và giữ trang Application Link details để dùng ở bước tiếp theo.

**Trong Bitbucket**

1. Mở **Administration → Application Links**.
2. Nhập application URL được cung cấp từ Jenkins consumer details.
3. Chọn Create new link.
4. Với Bitbucket Data Center 7.21+, plugin guide yêu cầu chọn loại **Atlassian Product**.
5. Trong form tiếp theo, chọn Application Type là Generic Application.
6. Điền Consumer Key, Shared Secret, Request Token URL, Access Token URL và Authorize URL theo trang Jenkins Application Link details.
7. Để Create incoming link không được chọn nếu plugin guide yêu cầu như vậy.
8. Lưu và kiểm tra linked application.

**Lưu ý quan trọng:** plugin guide nêu rõ lựa chọn External Product dựa trên OAuth 2.0 không được plugin này hỗ trợ. Hãy làm theo consumer flow của đúng plugin version, không tự thay bằng một OAuth 2.0 Application Link tổng quát.

### 8.5. Tạo Jenkins job

Với Freestyle job:

1. Chọn New Item.
2. Trong Source Code Management, chọn Bitbucket Server.
3. Chọn instance đã cấu hình.
4. Chọn project/repository/branch.
5. Trong Build Triggers, chọn Bitbucket webhook trigger.
6. Chọn trigger cho all pushes hoặc pull request opened/source branch updated.
7. Thêm build steps.
8. Lưu job và kiểm tra webhook được tạo ở repository.

Với Pipeline hoặc Multibranch Pipeline:

- Thêm Jenkinsfile vào repository/branch.
- Tạo Pipeline hoặc Multibranch Pipeline job.
- Chọn Bitbucket Server SCM integration.
- Bật trigger/discovery phù hợp với plugin version.
- Xác nhận Jenkins tìm thấy branch và PR cần build.

### 8.6. Jenkinsfile minh họa

Ví dụ dưới đây minh họa một pipeline Maven đơn giản. Giả sử agent có JDK và Maven phù hợp:

~~~groovy
pipeline {
    agent any

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Build and test') {
            steps {
                sh 'mvn -B -ntp clean verify'
            }
        }

        stage('Package evidence') {
            steps {
                archiveArtifacts artifacts: 'target/*.jar',
                                 fingerprint: true
            }
        }
    }
}
~~~

Plugin Bitbucket Server Integration có thể gửi build status về commit tương ứng. Nếu dùng plugin hoặc API khác để cập nhật build status, phải đảm bảo trạng thái gắn với đúng commit SHA và build key.

## 9. Webhook: trigger build đúng lúc

### 9.1. Khi nào cần webhook?

Webhook chuyển event từ Bitbucket đến CI để kích hoạt công việc. Các event thường dùng:

- Push vào branch.
- Branch được tạo hoặc xóa.
- Pull request được mở.
- Source branch của PR được cập nhật.
- Pull request được merged hoặc declined nếu workflow cần xử lý tiếp.

Native Bamboo integration và Jenkins plugin có thể tự quản lý webhook. Trước khi tạo webhook thủ công, kiểm tra integration có tự tạo webhook hay chưa.

### 9.2. Kiểm tra webhook trên Bitbucket

Repository administrator có thể mở **Repository settings → Webhooks** để:

1. Xem webhook đã được tạo.
2. Xác nhận endpoint đúng Base URL.
3. Xác nhận webhook đang active.
4. Xác nhận event types cần thiết đã được chọn.
5. Kiểm tra SSL verification.
6. Xem delivery history/response nếu giao diện và version hỗ trợ.
7. Gửi test event nếu có tính năng test.

Webhook endpoint cần HTTPS và certificate hợp lệ. Không dùng endpoint công khai không xác thực nếu CI server cho phép bảo vệ endpoint bằng cơ chế phù hợp.

### 9.3. Quản lý webhook bằng REST API

Bitbucket Data Center REST API có endpoint repository webhooks:

~~~text
GET  /rest/api/latest/projects/{projectKey}/repos/{repositorySlug}/webhooks
POST /rest/api/latest/projects/{projectKey}/repos/{repositorySlug}/webhooks
~~~

Tạo webhook yêu cầu REPO_ADMIN permission trên repository. Nếu quản lý webhook qua API, kiểm tra payload, event names và authentication theo REST API reference của đúng version. Không sao chép payload từ Bitbucket Cloud sang Data Center mà không xác minh schema.

## 10. Build status và REST API

### 10.1. Build status gắn với commit

Build status là kết quả CI gắn với một commit cụ thể. Bitbucket có thể hiển thị trạng thái:

- INPROGRESS.
- SUCCESSFUL.
- FAILED.
- CANCELLED hoặc UNKNOWN tùy version/API.

Một build status nên có build key ổn định, URL đến kết quả CI, commit SHA và thông tin plan/job. Có thể gửi thêm duration, testResults, ref và description.

### 10.2. Endpoint lưu build status

Với Bitbucket Data Center 11.0, REST resource dùng để lưu build status có dạng:

~~~text
POST /rest/api/latest/projects/{projectKey}/repos/{repositorySlug}/commits/{commitId}/builds
~~~

Ví dụ JSON:

~~~json
{
  "key": "PAY-VERIFY",
  "state": "SUCCESSFUL",
  "url": "https://jenkins.example.com/job/PAY/job/COREBUILDS/42/",
  "name": "Payment verification",
  "parent": "PAY/COREBUILDS",
  "ref": "refs/heads/feature/PAY-123",
  "buildNumber": "42",
  "description": "Unit and integration tests passed",
  "testResults": {
    "successful": 128,
    "failed": 0,
    "skipped": 2
  }
}
~~~

Các field bắt buộc gồm key, state và url. Field parent định danh plan/job cha và rất quan trọng khi dùng Required Builds merge check.

### 10.3. Ví dụ gọi REST API

Ví dụ với personal HTTP access token:

~~~bash
curl --request POST \
  --user "$BB_USER:$BB_PERSONAL_HTTP_TOKEN" \
  --url "$BB_BASE_URL/rest/api/latest/projects/PAY/repos/payments-api/commits/$COMMIT_SHA/builds" \
  --header "Content-Type: application/json" \
  --data @build-status.json
~~~

Nếu dùng project-level hoặc repository-level HTTP access token, dùng Bearer authentication theo tài liệu token của Bitbucket Data Center:

~~~bash
curl --request POST \
  --url "$BB_BASE_URL/rest/api/latest/projects/PAY/repos/payments-api/commits/$COMMIT_SHA/builds" \
  --header "Authorization: Bearer $BB_PROJECT_TOKEN" \
  --header "Content-Type: application/json" \
  --data @build-status.json
~~~

Không đưa token trực tiếp vào URL, commit hoặc build log. Lưu token trong Jenkins Credentials Store hoặc secret manager.

### 10.4. Quyền và giới hạn của build status API

Theo REST API Bitbucket Data Center 11.0:

- User được xác thực cần REPO_READ permission trên repository để lưu build status.
- Build status endpoint có thể dùng anonymous 2-legged OAuth theo tài liệu API.
- Forge apps và OAuth2 apps không thể gọi resource này.
- Field parent được dùng để Required Builds merge check hoạt động.
- Xóa build status yêu cầu REPO_ADMIN.

Không giả định AppLinks OAuth 2.0 credential có thể dùng cho mọi REST resource. Nếu custom integration nhận 401/403, kiểm tra loại token, API version và giới hạn authentication của endpoint.

## 11. Required Builds và Pull Request merge checks

### 11.1. Các merge checks phổ biến

Bitbucket Data Center có thể chặn merge PR khi chưa đạt các điều kiện:

- All reviewers approve.
- Minimum approvals.
- Minimum successful builds.
- No changes requested.
- No incomplete tasks.
- Required builds cho các build cụ thể.
- Code Insights report requirements.

Merge checks có thể được cấu hình ở project level và kế thừa xuống repositories. Repository admin có thể override nếu project policy cho phép.

### 11.2. Cấu hình Required Builds

Required Builds có sẵn với Bitbucket Data Center license. Để cấu hình:

1. Mở repository.
2. Vào **Repository settings → Required builds**.
3. Chọn Add required builds.
4. Nhập build key của CI plan/job.
5. Chọn target branches cần bảo vệ.
6. Xác định source branches được miễn trừ nếu policy thực sự cho phép.
7. Lưu và kiểm thử bằng PR.

Yêu cầu version:

- Bamboo 7.1+; hoặc
- Bitbucket Server Integration plugin 2.0.0+ cho Jenkins.

### 11.3. Build key của Bamboo và Jenkins

Ví dụ build key:

| CI system | Cấu trúc | Ví dụ |
| --- | --- | --- |
| Bamboo | Project key + plan key | PROJ-COREBUILDS |
| Jenkins | Folder/job path | PROJ/COREBUILDS |

Build status phải được gửi về đúng commit. Với Required Builds, build status cần có parent key tương ứng. Nếu status chỉ có key nhưng thiếu parent, status có thể xuất hiện ở commit nhưng không được nhận diện đúng trong Required Builds.

### 11.4. Kiểm thử merge check

Thực hiện hai tình huống:

1. Build FAILED: PR không được merge vào protected target branch.
2. Build SUCCESSFUL trên latest commit: PR có thể đạt điều kiện build, nhưng vẫn phải đáp ứng approvals, tasks và các checks khác.

Đừng chỉ thử một PR cũ đã có build status. Required Builds cần trạng thái thành công trên commit mới nhất của source branch.

## 12. Quyền truy cập theo từng integration

### 12.1. Jira Software

| Đối tượng | Quyền hoặc điều kiện |
| --- | --- |
| Application Link setup | Jira System Administrator và Bitbucket System Administrator cho reciprocal link |
| Jira issue viewer | Browse Projects và View Development Tools |
| Jira workflow transition | Quyền transition issue theo Jira workflow |
| Bitbucket development data | User có quyền đọc repository/PR liên quan |

### 12.2. Bamboo

| Đối tượng | Quyền hoặc điều kiện |
| --- | --- |
| Application Link | Administrator hai applications để tạo reciprocal link |
| Linked repository | Bamboo cần truy cập repository và branch |
| Build plan | User cần quyền xem/chạy plan theo Bamboo permissions |
| Build result notification | Integration phải được cấu hình để gửi status về Bitbucket |
| Bamboo actions từ Bitbucket | User phải authorize và có quyền ở Bamboo |

### 12.3. Jenkins

| Đối tượng | Quyền hoặc điều kiện |
| --- | --- |
| Plugin configuration | Jenkins administrator |
| Bitbucket instance token | HTTP access token có project admin permissions theo plugin setup để tự tạo triggers |
| Repository checkout | Credential có quyền đọc repository |
| Webhook creation | Token/identity đủ quyền quản lý webhook |
| Build execution | Jenkins job permissions và agent permissions |
| Build status | Plugin/API identity có quyền gửi status theo endpoint được sử dụng |

Không dùng một token có Admin toàn instance cho mọi Jenkins job. Tách token theo integration, giới hạn scope, đặt expiry và rotate định kỳ.

## 13. Bảo mật tích hợp

### 13.1. Authentication và secret storage

- Dùng OAuth 2.0 cho Atlassian Application Links khi cả hai product versions hỗ trợ.
- Chỉ dùng OAuth with impersonation khi hai applications chia sẻ cùng userbase.
- Tránh Basic Access và Trusted Applications trên AppLinks versions không còn hỗ trợ.
- Với Jenkins plugin, làm theo consumer flow và loại link được plugin hỗ trợ; không chuyển sang External Product OAuth2 nếu plugin không hỗ trợ.
- Dùng HTTP access tokens có expiry và scope tối thiểu cho REST/checkout.
- Lưu tokens và shared secrets trong Jenkins Credentials Store hoặc secret manager.
- Rotate consumer secret/token khi nghi ngờ bị lộ hoặc khi thay đổi owner.
- Không commit credentials trong Jenkinsfile, Bamboo Specs, scripts hoặc repository.

### 13.2. Network và TLS

- Dùng HTTPS với certificate hợp lệ.
- Xác minh hostname và certificate chain trên cả hai chiều.
- Hạn chế firewall rules theo source/destination cần thiết.
- Không expose Jenkins/Bamboo admin interfaces ra Internet nếu không cần.
- Nếu dùng reverse proxy, cấu hình Base URL, forwarded headers và callback URL nhất quán.
- Kiểm tra DNS từ application nodes và CI agents.
- Dùng allowlist và network segmentation theo kiến trúc tổ chức.

### 13.3. Webhook security

- Dùng HTTPS endpoint.
- Giới hạn quyền tạo/sửa webhook cho repository admins.
- Chỉ bật event types mà CI cần.
- Kiểm tra delivery logs và nguồn request.
- Tránh ghi token, shared secret hoặc payload nhạy cảm vào log.
- Xử lý webhook duplicate theo hướng idempotent để một event không tạo nhiều build không cần thiết.
- Cập nhật endpoint và certificate khi đổi hostname hoặc reverse proxy.

### 13.4. Build status integrity

Build status ảnh hưởng trực tiếp tới quyết định merge. Vì vậy:

- Chỉ CI identity được ủy quyền mới được gửi build status.
- Build status phải gắn với đúng commit SHA.
- Build key phải ổn định và phân biệt từng job.
- Required Builds phải map đúng parent key.
- Không cho user không tin cậy tự gửi SUCCESSFUL status cho commit protected.
- Theo dõi việc thay đổi Required Builds và merge policy.

## 14. Troubleshooting Application Links

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không tạo được link | Base URL sai, DNS hoặc TLS lỗi | Mở Base URL từ application node; kiểm tra certificate và redirect |
| Link chỉ hoạt động một chiều | Chưa tạo reciprocal link hoặc thiếu admin phía remote | Kiểm tra Application Links trên cả hai applications |
| OAuth authorization thất bại | Sai userbase, callback URL hoặc OAuth version | So sánh OAuth mode, consumer/client settings và callback URL |
| 401 Unauthorized | Token hết hạn, consumer secret sai hoặc user chưa xác thực | Rotate/refresh credential và test lại |
| 403 Forbidden | User thiếu quyền ở application đích | Kiểm tra permissions của user thực hiện request |
| 404 Not Found | Context path/Base URL sai hoặc proxy rewrite không đúng | So sánh public Base URL và internal URL |
| SSL handshake error | Certificate không được tin cậy hoặc hostname không khớp | Kiểm tra CA chain và truststore của JVM |
| Link CONFIGURED nhưng không CONNECTED | OAuth 2.0 connection chưa được xác minh | Chọn Test connection và đọc diagnostics |
| Development panel thiếu dữ liệu | Link thiếu OAuth, issue key không đúng hoặc user thiếu permission | Kiểm tra issue key, View Development Tools và Browse Projects |

Dùng Application Links diagnostics để xem trạng thái từng link. Khi cần, so sánh logs của hai phía cùng timestamp và request correlation ID.

## 15. Troubleshooting Jira integration

### 15.1. Issue không xuất hiện trong Bitbucket

Kiểm tra:

1. Issue key có tồn tại trong Jira không.
2. Commit message/branch/PR có chứa issue key đúng format không.
3. Application Link có hoạt động hai chiều không.
4. User có quyền Browse Project trong Jira không.
5. Bitbucket Dev Summary system plugin có đang enabled không.
6. Jira development panel có yêu cầu View Development Tools permission không.

Mặc định Bitbucket nhận diện issue keys theo format như PAY-123. Nếu tổ chức dùng custom issue key format, kiểm tra cấu hình custom issue keys và hướng dẫn của đúng version.

### 15.2. Không thấy Development panel trong Jira

- Kiểm tra View Development Tools permission.
- Kiểm tra Jira Browse Projects.
- Kiểm tra OAuth authentication của Application Link.
- Xác nhận branch/commit/PR thực sự tham chiếu issue key.
- Kiểm tra đồng bộ development information sau lần push đầu tiên.
- Kiểm tra system plugins liên quan đến development summary.

### 15.3. Trùng development information

Nếu Jira Cloud nhận development information qua cả Application Link và OAuth connection, có thể xuất hiện dữ liệu trùng. Kiểm tra cấu hình Smart Commits/development tool data và làm theo hướng dẫn Atlassian để chọn một luồng hiển thị phù hợp.

## 16. Troubleshooting Bamboo integration

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Bamboo không thấy repository | Application Link chưa hoàn tất hoặc user không có quyền | Kiểm tra linked applications và repository permissions |
| Build không chạy khi push | Plan không dùng linked Bitbucket repository hoặc event integration chưa hoạt động | Kiểm tra source repository của plan và integration logs |
| Checkout qua SSH thất bại | SSH access chưa bật, host key hoặc key sai | Kiểm tra SSH service, port, key và agent |
| Checkout qua HTTP thất bại | Credential hoặc token sai | Kiểm tra HTTP repository type và token scope |
| Build chạy nhưng Bitbucket không có status | Notification/integration bị lỗi hoặc build plan mapping sai | Kiểm tra Bamboo notification, Bitbucket link và commit mapping |
| Không thấy test summary | Test parser hoặc report path chưa được cấu hình | Kiểm tra test result parser và report files |
| PR plan branch không tạo | Bamboo version hoặc plan branch detection chưa phù hợp | Kiểm tra Bamboo version và branch/PR plan configuration |
| User không thể trigger build từ Bitbucket | Chưa authorize actions hoặc Bamboo permission thiếu | Thực hiện authorization và kiểm tra plan permissions |

Với native integration, không vội tạo thêm polling hoặc webhook thủ công. Trước hết xác nhận plan đã chọn đúng linked repository và Bamboo nhận repository events.

## 17. Troubleshooting Jenkins integration

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Jenkins không test được Bitbucket instance | URL, token hoặc TLS sai | Kiểm tra Base URL, HTTP access token và certificate |
| Không tự tạo webhook | Token không có project admin permission hoặc plugin không hỗ trợ version | Kiểm tra plugin compatibility và token scope |
| Webhook được tạo nhưng job không chạy | Job không match repository/branch hoặc trigger chưa bật | Kiểm tra SCM URL, trigger option và webhook delivery |
| Push chạy nhưng PR không chạy | Chưa bật PR trigger/discovery hoặc job type không phù hợp | Bật PR opened/source branch updated trigger |
| Multibranch không tìm thấy branch | Thiếu Jenkinsfile hoặc branch discovery configuration | Kiểm tra Jenkinsfile và Multibranch settings |
| Build chạy nhưng Bitbucket không hiện status | AppLink consumer flow chưa hoàn tất hoặc status publisher lỗi | Kiểm tra Jenkins consumer, Bitbucket AppLink và plugin logs |
| Required Builds không nhận build | Plugin cũ, sai build key hoặc thiếu parent field | Kiểm tra plugin >=2.0.0 và build status payload |
| OAuth callback lỗi | Jenkins Base URL/callback URL không khớp reverse proxy | Đồng bộ Jenkins URL, forwarded headers và consumer callback |
| Build status gắn nhầm commit | Pipeline gửi branch HEAD thay vì checkout SHA thực tế | Gửi status theo commit SHA đã checkout trong build |

Đọc Jenkins system log và plugin logs để phân biệt lỗi webhook trigger, SCM checkout và status publishing. Đây là ba phần riêng biệt, có thể một phần hoạt động trong khi phần khác thất bại.

## 18. Bài thực hành: liên kết issue, PR và CI build

### 18.1. Môi trường lab

Dùng một môi trường test có các ứng dụng:

~~~text
Bitbucket Data Center: https://bitbucket.lab.example
Jira Software DC:      https://jira.lab.example
Bamboo DC:             https://bamboo.lab.example
Jenkins:                https://jenkins.lab.example

Project key: PAY
Repository: payments-api
Jira issue: PAY-123
Branch: feature/PAY-123-add-validation
Pull request: [PAY-123] Add payment validation
~~~

Các URL và tên ở trên chỉ là ví dụ. Không sử dụng production credentials hoặc repository chứa dữ liệu nhạy cảm trong lab.

Có thể chọn Bamboo hoặc Jenkins làm CI chính. Nếu muốn so sánh, thực hiện hai nhánh lab riêng để tránh tạo nhiều build triggers trùng nhau trên cùng repository.

### 18.2. Phần A — Tạo Jira issue và repository

1. Tạo project PAY trong Jira.
2. Tạo issue PAY-123.
3. Tạo repository payments-api trong project PAY của Bitbucket.
4. Clone repository về máy phát triển.
5. Tạo branch feature/PAY-123-add-validation.
6. Thêm issue key vào branch name và commit message.

Ví dụ commit:

~~~bash
git switch -c feature/PAY-123-add-validation
git add .
git commit -m "PAY-123 Add payment validation"
git push -u origin feature/PAY-123-add-validation
~~~

### 18.3. Phần B — Kết nối Jira Software

1. Tạo reciprocal Application Link giữa Bitbucket và Jira.
2. Chọn OAuth authentication phù hợp.
3. Kiểm tra trạng thái link.
4. Xác nhận user có Browse Projects và View Development Tools.
5. Mở issue PAY-123.
6. Xác minh branch/commit được hiển thị trong Development panel sau khi đồng bộ.

Nếu không thấy development data, kiểm tra issue key trong commit, quyền Jira và link-back.

### 18.4. Phần C — Kết nối Bamboo

1. Tạo Application Link giữa Bitbucket và Bamboo.
2. Tạo global linked repository trỏ tới payments-api.
3. Tạo Bamboo plan PAY-COREBUILDS.
4. Cấu hình checkout branch mặc định hoặc branch plan.
5. Thêm build/test tasks phù hợp với ứng dụng mẫu.
6. Chọn trigger khi repository có thay đổi.
7. Chạy thử một build.
8. Xác nhận build status và test summary được hiển thị trên Bitbucket commit.
9. Tạo PR để kiểm tra PR build/plan branch behavior.

Build key dùng cho Required Builds có thể là PAY-COREBUILDS.

### 18.5. Phần D — Kết nối Jenkins thay cho Bamboo

1. Cài Atlassian Bitbucket Server Integration plugin tương thích.
2. Tạo HTTP access token riêng cho Jenkins integration.
3. Thêm Bitbucket instance trong Jenkins Configure System.
4. Test connection.
5. Đăng ký Jenkins consumer và tạo Application Link theo hướng dẫn plugin.
6. Tạo Pipeline job có Jenkinsfile hoặc Multibranch Pipeline.
7. Chọn Bitbucket Server SCM và bật push/PR triggers.
8. Xác nhận webhook được tạo trong repository.
9. Push một commit mới và quan sát Jenkins build.
10. Kiểm tra build status trên commit/PR trong Bitbucket.

Build key ví dụ cho Jenkins folder/job có thể là PAY/COREBUILDS.

### 18.6. Phần E — Required Builds merge check

1. Chọn CI đang sử dụng.
2. Xác nhận Bamboo 7.1+ hoặc Jenkins plugin 2.0.0+.
3. Xác nhận build status đã được gửi cho commit mới nhất.
4. Xác nhận build status có parent key đúng.
5. Mở Repository settings → Required builds.
6. Thêm build key PAY-COREBUILDS hoặc PAY/COREBUILDS.
7. Chọn target branch main.
8. Lưu merge check.
9. Tạo PR và kiểm tra trạng thái mergeability.

### 18.7. Phần F — Kiểm thử pass/fail

**Tình huống 1: Build thất bại**

- Tạo một test fail có chủ đích.
- Push branch.
- Xác nhận CI nhận webhook.
- Xác nhận build status FAILED.
- Xác nhận PR không thể merge do Required Builds.

**Tình huống 2: Build thành công**

- Sửa test.
- Push commit mới.
- Xác nhận build status SUCCESSFUL trên commit mới nhất.
- Xác nhận merge check được thỏa mãn.
- Hoàn thành review và merge PR theo policy.

### 18.8. Mẫu báo cáo lab

~~~text
Bitbucket version: ...
Jira version: ...
Bamboo version: ...
Jenkins version/plugin: ...
Application Links: PASS / FAIL
Authentication mode: OAuth / OAuth with impersonation / plugin consumer
Jira issue development panel: PASS / FAIL
Branch and commit issue-key linking: PASS / FAIL
CI repository checkout: PASS / FAIL
Push webhook trigger: PASS / FAIL
Pull Request trigger: PASS / FAIL
Build status on commit: PASS / FAIL
Build status on PR: PASS / FAIL
Test summary visible: PASS / FAIL
Required Builds merge check: PASS / FAIL
Failing build blocks merge: PASS / FAIL
Successful build allows next merge checks: PASS / FAIL
Root cause and remediation: ...
Final result: COMPLETE / BLOCKED
~~~

## 19. Checklist trước khi bàn giao integration

### Application Links và authentication

- [ ] Bitbucket, Jira, Bamboo/Jenkins Base URLs đã được xác minh.
- [ ] DNS, TLS, reverse proxy và firewall hoạt động theo cả hai chiều cần thiết.
- [ ] Reciprocal Application Link đã được tạo khi workflow cần full integration.
- [ ] OAuth mode phù hợp với userbase.
- [ ] OAuth 2.0 chỉ dùng khi cả hai product versions hỗ trợ.
- [ ] Không dùng Trusted Applications hoặc Basic Access cho AppLinks versions không hỗ trợ.
- [ ] Jenkins plugin consumer flow tuân theo đúng plugin documentation.
- [ ] AppLinks diagnostics/Test connection đã được kiểm tra.

### Jira

- [ ] Issue keys được đưa vào branch/commit/PR theo convention.
- [ ] User có Browse Projects và View Development Tools.
- [ ] Jira Application Link hoạt động hai chiều.
- [ ] Development panel hiển thị branches, commits và PRs.
- [ ] Jira workflow permissions vẫn được tôn trọng.

### Bamboo/Jenkins

- [ ] Linked repository trỏ đúng Bitbucket project/repository.
- [ ] CI có quyền checkout source.
- [ ] SSH/HTTPS authentication được kiểm tra.
- [ ] Webhook trigger hoạt động khi push.
- [ ] Pull Request trigger/discovery hoạt động.
- [ ] Build status được gửi về đúng commit SHA.
- [ ] Test summary và build URL hiển thị đúng.
- [ ] Jenkins plugin/version hoặc Bamboo version được xác nhận tương thích.

### Pull Request policy

- [ ] Required Builds có build key đúng.
- [ ] Build status có parent key.
- [ ] Required Builds áp dụng đúng protected target branches.
- [ ] Build fail chặn merge.
- [ ] Build pass vẫn phải đáp ứng approvals/tasks/checks còn lại.
- [ ] Có người sở hữu và quy trình cập nhật build key khi đổi job/plan.

### Security và vận hành

- [ ] Tokens/consumer secrets được lưu trong credential store.
- [ ] Token scope và permissions ở mức tối thiểu.
- [ ] Token có owner, expiry và quy trình rotation.
- [ ] Webhook endpoint dùng HTTPS và được kiểm soát truy cập.
- [ ] Logs không chứa token, shared secret hoặc credentials.
- [ ] Có monitoring cho Application Links, webhook delivery và CI status.
- [ ] Có owner xử lý lỗi từ Bitbucket, Jira, Bamboo và Jenkins.

## 20. Ghi nhớ

- Bitbucket Data Center quản lý Git/PR; Jira quản lý issues; Bamboo hoặc Jenkins thực thi CI/CD.
- Application Link thiết lập trust/authentication; webhook phát event; build status trả kết quả CI về commit.
- Full Jira integration cần reciprocal link; user vẫn phải có permissions ở cả Jira và Bitbucket.
- OAuth authentication phù hợp khi hai applications có userbases khác nhau; OAuth with impersonation yêu cầu hai Atlassian applications dùng chung userbase.
- OAuth 2.0 support phụ thuộc product versions: Jira 11.2+, Bitbucket 10.1+, Bamboo 12.0+ theo tài liệu đối chiếu.
- Bamboo có thể tự nhận push/branch events và gửi build status sau khi linked repository được cấu hình đúng.
- Jenkins Atlassian Bitbucket Server Integration plugin có thể tạo webhook và gửi build status; làm theo consumer/Application Link flow riêng của plugin.
- Required Builds cần Bamboo 7.1+ hoặc Jenkins Bitbucket Integration plugin 2.0.0+.
- Required Builds phải map đúng CI build key; custom build status cần parent field.
- Bitbucket Data Center 11.0 build status REST API yêu cầu REPO_READ; webhook creation cần REPO_ADMIN; OAuth2 apps không gọi được build status resource này.
- Build status phải gắn với đúng commit SHA và chỉ được gửi bởi CI identity được ủy quyền.
- Merge checks là lớp bảo vệ PR; build thành công không thay thế approvals, task completion hoặc các checks khác.
- Không coi việc Application Link hiển thị là Connected như bằng chứng toàn bộ workflow đã được kiểm thử; cần test issue, checkout, webhook, status và PR merge.

## Tài liệu tham khảo chính thức

Các nguồn dưới đây được đối chiếu ngày 15/12/2026. Chọn tài liệu theo đúng version sản phẩm đang vận hành; trang latest có thể mô tả menu hoặc tính năng khác với bản cũ.

- [Atlassian — Integrated CI/CD, Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/integrated-ci-cd-1904481759.html)
- [Atlassian — Link Bitbucket with Jira, Bitbucket Data Center 10.3](https://confluence.atlassian.com/bitbucketserver103/link-bitbucket-with-jira-1822721863.html)
- [Atlassian — Integrating with development tools using AppLinks, Jira Software Data Center 11.2](https://confluence.atlassian.com/adminjiraserver112/integrating-with-development-tools-using-app-links-1688896460.html)
- [Atlassian — Link Atlassian applications to work together, Application Links](https://confluence.atlassian.com/applinks/link-atlassian-applications-to-work-together-785449117.html)
- [Atlassian — OAuth security for application links](https://confluence.atlassian.com/applinks/oauth-security-for-application-links-774045732.html)
- [Atlassian — Application Links version matrix](https://confluence.atlassian.com/applinks/application-links-version-matrix-779174762.html)
- [Atlassian — Application Links diagnostics](https://confluence.atlassian.com/applinks/application-links-diagnostics-790630384.html)
- [Atlassian — Troubleshoot Application Links](https://confluence.atlassian.com/applinks/troubleshoot-application-links-779160796.html)
- [Atlassian — Link Bitbucket with Bamboo, Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/link-bitbucket-with-bamboo-1822592144.html)
- [Atlassian — Link your CI server, Bitbucket Data Center 10.0](https://confluence.atlassian.com/bitbucketserver100/link-your-ci-server-1680279432.html)
- [Atlassian — Bamboo integration, Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/bamboo-integration-776639871.html)
- [Atlassian — Bitbucket Data Center integration, Bamboo Data Center](https://confluence.atlassian.com/bamboo/bitbucket-data-center-779302738.html)
- [Jenkins — Atlassian Bitbucket Server Integration plugin](https://plugins.jenkins.io/atlassian-bitbucket-server-integration/)
- [Jenkins — Bitbucket Server integration](https://www.jenkins.io/solutions/bitbucketserver/)
- [Atlassian — Checks for merging pull requests, Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/checks-for-merging-pull-requests-776640039.html)
- [Atlassian Developer — Build status and deployments REST API, Bitbucket Data Center 11.0](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-builds-and-deployments/)
- [Atlassian Developer — Repository and webhook REST API, Bitbucket Data Center 11.0](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-repository/)
- [Atlassian — HTTP access tokens, Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html)
- [Atlassian — Troubleshooting Jira integration with Bitbucket](https://confluence.atlassian.com/bitbucketserverkb/troubleshooting-jira-integration-779171834.html)
- [Atlassian — Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-release-notes-872139866.html)
