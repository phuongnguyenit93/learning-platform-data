# Kết nối Bitbucket Cloud với Jira Cloud hoặc Jira Data Center

Trong một nhóm phát triển phần mềm, **Bitbucket Cloud** lưu và quản lý mã nguồn, còn **Jira** theo dõi yêu cầu nghiệp vụ, lỗi, nhiệm vụ và quy trình giao việc. Nếu hai hệ thống tách rời, người quản lý chỉ thấy issue `PAY-142` mà không biết branch nào đang sửa, pull request (PR) nào chờ review và commit nào đã được tích hợp. Ngược lại, lập trình viên đọc một PR nhưng thiếu bối cảnh yêu cầu và điều kiện chấp nhận. **Kết nối Bitbucket Cloud với Jira** tạo luồng thông tin liên kết giữa công việc và hoạt động phát triển để các bên theo dõi thay đổi trên cùng một ngữ cảnh.

Bài học thuộc chương **Jira và cộng tác** trong mô-đun **`COLLABORATION_BITBUCKET`**. Nội dung kết hợp quản lý workspace, repository Git, branch, PR, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật với cách hiển thị thông tin phát triển trên Jira. Hai đích kết nối được phân biệt rõ: **Jira Cloud** và **Jira Data Center**, vì chúng có đường dẫn quản trị và cách cấp quyền khác nhau.

> **Phạm vi:** Ví dụ sử dụng Bitbucket Cloud và các hướng dẫn Atlassian cho Jira Cloud/Jira Data Center. Giao diện, tên `issue/work item`, phiên bản DVCS connector, loại OAuth, quyền và tính năng có thể thay đổi. Đặc biệt, Jira Data Center có tài liệu cũ nói về OAuth 1.0; đối với bản Jira DC hỗ trợ phương án hiện đại, hãy ưu tiên **OAuth 2.0** theo tài liệu **đúng phiên bản Jira đang chạy**, thay vì sao chép hướng dẫn kết nối cũ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích thông tin nào được đồng bộ giữa Bitbucket Cloud và Jira, cũng như giới hạn của cơ chế đồng bộ.
2. Phân biệt **Bitbucket Cloud → Jira Cloud** với **Bitbucket Cloud → Jira Data Center** theo điều kiện, giao diện và OAuth.
3. Kết nối workspace Bitbucket với site Jira Cloud bằng quyền quản trị được ủy quyền.
4. Mô tả cách cấu hình OAuth consumer và DVCS accounts để Jira Data Center nhận hoạt động phát triển từ Bitbucket Cloud.
5. Gắn issue key vào branch, commit và tiêu đề PR để Jira nhận diện đúng thay đổi.
6. Xác minh kết nối và chẩn đoán tình huống repository không được đồng bộ, issue không hiển thị code hoặc webhook không tới được Jira.
7. Xác định những kiểm soát bảo mật cần thiết đối với quyền OAuth, webhook, secret, runner và phát hành.

## 2. Mô hình tích hợp: Jira cần biết điều gì?

Hai sản phẩm phục vụ hai nguồn dữ liệu khác nhau:

| Nguồn | Dữ liệu được quản lý | Vai trò trong cộng tác |
| --- | --- | --- |
| **Jira Cloud / Jira Data Center** | Issue/work item, sprint, trạng thái công việc, người phụ trách, yêu cầu chấp nhận. | Trả lời “cần làm gì, vì sao và ai chịu trách nhiệm?”. |
| **Bitbucket Cloud** | Workspace, repository, branch, commit, PR, reviewer, các thay đổi mã. | Trả lời “mã nào được sửa, ai review và thay đổi đã tới đâu?”. |
| **Bitbucket Pipelines và tích hợp CI/CD** | Build, test, artifact và có thể có deployment. | Cung cấp bằng chứng kiểm thử/phát hành khi dữ liệu được kết nối hỗ trợ. |
| **DVCS connector / integration** | Liên kết repository và metadata phát triển giữa hai sản phẩm. | Giúp Jira liên hệ hoạt động Git/PR với issue key tương ứng. |

Sau khi kết nối và tham chiếu issue đúng cách, trang Jira có thể hiển thị các **branches, commits và pull requests** liên quan. Với Jira Cloud, build/deployment cũng có thể xuất hiện khi kết nối với nguồn CI/CD tương thích, chẳng hạn Bitbucket Pipelines, và metadata đáp ứng điều kiện liên kết.

~~~mermaid
flowchart LR
    DEV["Developer: branch/commit/PR PAY-142"] --> BB["Bitbucket Cloud workspace"]
    BB --> CODE["Git repositories"]
    BB --> CI["Pipelines / build"]
    BB --> SYNC{"Đích Jira?"}
    SYNC -->|"Jira Cloud"| JC["Liên kết workspace và Jira site"]
    SYNC -->|"Jira Data Center"| DC["DVCS connector + OAuth"]
    JC --> ISSUE["Jira work item PAY-142"]
    DC --> ISSUE
    CI -. "Metadata phát triển nếu được tích hợp" .-> ISSUE
~~~

Sơ đồ mô tả **dòng dữ liệu tổng quát**, không có nghĩa một webhook tự động cho phép merge hoặc triển khai. Jira ghi nhận liên hệ giữa công việc và mã; **quyền ghi Git, branch restrictions, reviewer approval, merge checks và quyền deployment** vẫn thuộc những lớp kiểm soát riêng.

### 2.1. Issue key là cầu nối quan trọng

Giả sử Jira có issue `PAY-142`. Tên này gồm project key `PAY` và số issue `142`. Khi team dùng issue key trong hoạt động Git, Jira có cơ sở ghép dữ liệu:

~~~text
Branch:         feature/PAY-142-refund-authorization
Commit message: PAY-142 Verify refund owner before creating refund
PR title:       PAY-142 Validate authenticated refund ownership
~~~

Đây là ví dụ. Chỉ thêm `PAY-142` vào **mô tả PR hoặc comment** có thể **không đủ** để mọi chế độ liên kết của Jira/Bitbucket nhận dạng; đặt key trong **tên branch, commit message hoặc PR title** theo hướng dẫn hỗ trợ của Atlassian. Kiểm tra key thực sự tồn tại trên Jira site được kết nối, không nhầm hai Jira project khác nhau có khóa giống nhau giữa các site.

### 2.2. Những điều tích hợp không làm thay

- Kết nối Jira không tự cấp quyền đọc repository riêng tư cho người chỉ có quyền xem Jira issue.
- Việc Jira hiển thị PR không tự chấp thuận review hoặc vượt qua merge checks.
- Issue đổi trạng thái không mặc nhiên chứng minh code đã chạy test, merge hoặc phát hành.
- Tích hợp development information không phải cơ chế sao lưu Git, phục hồi repository hay di chuyển toàn bộ issue.
- Các trường hợp chuyển issue tự động/Smart Commits cần cấu hình, quyền và workflow Jira hợp lệ; **không mặc nhiên xảy ra** chỉ vì đã kết nối.

## 3. Chọn đúng quy trình kết nối

| Tiêu chí | **Jira Cloud** | **Jira Data Center** |
| --- | --- | --- |
| **Jira được lưu ở đâu?** | Site SaaS do Atlassian vận hành. | Instance/cluster do tổ chức tự quản lý. |
| **Cơ chế phổ biến** | Kết nối **Bitbucket workspace ↔ Jira Cloud site** qua phần tích hợp và đồng ý cấp quyền. | **DVCS connector** trong Jira DC kết nối Bitbucket Cloud workspace/account thông qua OAuth consumer. |
| **Điểm bắt đầu** | Bitbucket Cloud Workspace settings → Jira, hoặc trang tích hợp Development/DVCS trong Jira Cloud. | Tạo OAuth consumer ở Bitbucket Cloud, sau đó Jira DC Administration → Applications → DVCS accounts. |
| **Điều kiện quản trị** | Workspace admin tại Bitbucket; Jira site admin nên tham gia. | Quyền quản trị Bitbucket workspace và **Jira DC system/application administrator** được ủy quyền. |
| **Credential/cấp quyền** | Thường cấp quyền trong luồng kết nối tương tác giữa hai sản phẩm; không cần tự tạo consumer OAuth như quy trình DC. | Cần OAuth consumer **riêng tư** và Key/Secret cho DVCS connector; lựa chọn OAuth 2.0 tùy phiên bản DC. |
| **Dữ liệu hiển thị** | Branch/commit/PR và dữ liệu phát triển khác tùy nguồn tích hợp. | Branch/commit/PR theo DVCS synchronization; các dữ liệu CI/CD khác phụ thuộc tích hợp riêng. |
| **Quản lý và chẩn đoán** | Jira Cloud DVCS accounts, Bitbucket Workspace settings → Jira. | Jira DC DVCS accounts, trạng thái đồng bộ, OAuth, webhook và kết nối mạng. |

**Không nhầm** Jira Data Center với **Bitbucket Data Center**. Bài này giữ **Bitbucket ở Cloud** trong cả hai kịch bản; chỉ **Jira** thay đổi vị trí triển khai. Việc kết nối **Bitbucket Data Center → Jira** có thể sử dụng cơ chế khác như Application Links và không thuộc quy trình DVCS Cloud nêu ở đây.

## 4. Chuẩn bị chung trước khi kết nối

### 4.1. Xác định đúng workspace, Jira site và phạm vi repository

Ví dụ môi trường thử nghiệm:

| Thành phần | Giá trị minh họa | Cần xác nhận |
| --- | --- | --- |
| Bitbucket workspace | `acme-engineering` | Đúng workspace sở hữu các repository cần đồng bộ. |
| Repository | `payments-api`, `payments-web` | Đúng kho; tránh đưa các kho không liên quan vào phạm vi rộng. |
| Jira Cloud site | `https://acme-example.atlassian.net` | Site đúng của nhóm, có dự án/issue `PAY-142`. |
| Jira Data Center | `https://jira.example.internal` | URL Jira DC được tổ chức công bố; phiên bản và DVCS connector đang được hỗ trợ. |
| Tài khoản quản trị | Admin được ủy quyền ở cả hai phía | Đủ quyền cấp kết nối; có chủ sở hữu và người phê duyệt. |

Những tên miền và đường dẫn trên chỉ là ví dụ. **Không dùng URL giả để kết nối thật.** Cần xác minh repository nào là nhạy cảm, có quyền sở hữu ra sao, Jira site nào được phép nhận metadata và ai quản lý kết nối lâu dài.

### 4.2. Kiểm tra điều kiện kỹ thuật

- **Jira Cloud:** Có site/subscription phù hợp, quyền quản trị workspace Bitbucket và sự tham gia của quản trị viên Jira; tài khoản đăng nhập nhìn thấy đúng Jira site.
- **Jira DC:** Có tính năng **DVCS accounts** ở phiên bản Jira Software/Data Center đang dùng, kết nối mạng để Jira gọi được API Bitbucket Cloud qua HTTPS; cấu hình proxy, DNS, TLS và webhook phải do nhóm hạ tầng kiểm tra.
- **Cả hai:** Nhóm sử dụng issue key nhất quán trong branch/commit/PR; reviewer và người dùng cuối có quyền xem thông tin phát triển trong Jira theo phân quyền dự án/ứng dụng.
- **Bảo mật:** Người tạo kết nối đã được duyệt; có nơi cất giữ secret, lịch luân chuyển và quy trình thu hồi khi tách hệ thống.

Không mở tường lửa hoặc cấp quyền workspace admin cho mọi thành viên để khắc phục lỗi đồng bộ. Phải xác định vấn đề nằm ở **OAuth**, **mạng/webhook**, **phạm vi repository**, **issue key** hay **quyền xem Jira**.

## 5. Cách A — Kết nối Bitbucket Cloud với Jira Cloud

### 5.1. Kết nối từ Bitbucket Cloud

Theo quy trình Atlassian cho Bitbucket Cloud:

1. Đăng nhập vào Bitbucket bằng tài khoản **workspace admin** và mở đúng workspace, ví dụ `acme-engineering`.
2. Chọn **Settings → Workspace settings** (hoặc cấu trúc menu tương ứng với giao diện).
3. Trong **Atlassian Integrations**, mở **Jira**.
4. Chọn Jira Cloud site cần kết nối; kiểm tra domain trước khi bấm **Connect**.
5. Làm theo luồng **Grant access** để cấp Jira quyền truy cập Bitbucket workspace.
6. Hoàn tất chiều cấp quyền còn lại để Bitbucket truy cập Jira, khi giao diện yêu cầu.
7. Xem lựa chọn **tự đồng bộ repository** và **Smart Commits**; theo hướng dẫn Atlassian, các lựa chọn này có thể được bật mặc định. Xác định chính sách đội trước khi xác nhận.
8. Lưu/hoàn tất và kiểm tra kết nối xuất hiện trong màn hình tích hợp.

Việc mở một site Jira có cùng tài khoản Atlassian **không đồng nghĩa** site đó đã được nối đúng workspace. Hãy kiểm tra tên workspace và URL Jira site ở bước cấp quyền. Với repository có dữ liệu nhạy cảm, cần đánh giá phạm vi metadata trước khi cho phép đồng bộ toàn bộ workspace.

Tài liệu chính thức: [Connect Bitbucket Cloud to Jira Cloud](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/).

### 5.2. Kết nối từ Jira Cloud

Cũng có thể bắt đầu từ Jira Cloud nếu quản trị viên đang làm việc trong Jira:

1. Đăng nhập Jira Cloud bằng tài khoản có quyền **Jira admin** thích hợp.
2. Với không gian phát triển phần mềm, vào khu vực **Development → Connections** hoặc mục kết nối development tool tương ứng.
3. Chọn **Connect Bitbucket**, chọn workspace và thực hiện luồng Connect/Grant access.
4. Tại các khu vực quản trị khác, có thể vào **Jira settings → Products → Integrations → DVCS accounts**, sau đó liên kết Bitbucket Cloud workspace.
5. Kiểm tra workspace đã kết nối và danh sách repository được phát hiện.

Đường dẫn Jira Cloud có thể khác giữa **software/business/service space** và các thay đổi giao diện Jira, vì vậy không cố tìm một nhãn menu giống nhau ở mọi site. Nếu không tìm thấy phần kết nối, kiểm tra loại Jira, vai trò admin và tài liệu giao diện hiện hành.

Tài liệu chính thức: [Connect Jira Cloud to Bitbucket](https://support.atlassian.com/jira-cloud-administration/docs/connect-jira-cloud-to-bitbucket/).

### 5.3. Kiểm tra trong DVCS accounts

Sau khi kết nối, ở Jira Cloud, quản trị viên kiểm tra **DVCS accounts**:

- Có Bitbucket workspace đúng tên hay không?
- Các repository cần đồng bộ có xuất hiện trong danh sách hay chưa?
- Tùy chọn tự động liên kết repository mới có phù hợp chính sách không?
- Smart Commits được bật/tắt ở phạm vi nào?
- Có tùy chọn **Refresh repositories** để cập nhật danh sách kho khi cần không?
- Có kho nào không nên xuất hiện trên Jira site này không?

**Lưu ý phạm vi:** Một workspace có thể có nhiều repository; kết nối workspace và tự đồng bộ có thể đưa metadata phát triển của nhiều kho vào Jira. Nếu nhóm cần tách phạm vi theo yêu cầu bảo mật, xem xét thiết kế workspace trước khi kết nối; không giả định chỉ có thể cấp quyền theo đúng một repository trong mọi giao diện.

### 5.4. Ngắt kết nối và liên kết lại

Nếu cần tách Jira site khỏi workspace:

1. Ghi nhận lý do, phạm vi ảnh hưởng, những automation/workflow đang phụ thuộc vào tích hợp.
2. Kiểm tra liên kết trong **Workspace settings → Jira** hoặc **DVCS accounts** của Jira.
3. Thực hiện **Disconnect** theo chức năng chính thức, có phê duyệt và kế hoạch kiểm tra sau thay đổi.
4. Thu hồi credential hoặc kết nối dư thừa nếu có.
5. Nếu cần kết nối tới Jira site khác, thực hiện quy trình cấp quyền mới và kiểm tra lại issue key, repository, metadata.

Ngắt rồi kết nối lại có thể làm gián đoạn dữ liệu development, làm ảnh hưởng hiển thị và automation; không nên coi đây là “nút refresh” cho mọi lỗi.

## 6. Cách B — Kết nối Bitbucket Cloud với Jira Data Center

**Jira Data Center** thường sử dụng **DVCS connector** để liên kết Bitbucket Cloud. Khác với Jira Cloud, cách này thường yêu cầu tạo một **OAuth consumer** ở Bitbucket Cloud rồi nhập thông tin vào Jira DC.

> **Cập nhật OAuth:** Tài liệu Jira Data Center mới nêu việc **OAuth 1.0 đã bị đánh dấu deprecated** ở các mốc Jira 9.12.31, 10.3.16 và 11.3.1; tổ chức nên chuyển sang **OAuth 2.0** trước khi OAuth 1.0 bị ngừng hỗ trợ. Những bài hướng dẫn cũ có thể chỉ mô tả OAuth 1.0. Hãy xác định **phiên bản Jira DC của bạn** và thực hiện quy trình chính thức tương ứng, đặc biệt khi đang di chuyển một kết nối production.

### 6.1. Bước 1 — Tạo OAuth consumer trong Bitbucket Cloud

Thực hiện bởi người quản trị workspace được ủy quyền:

1. Mở Bitbucket Cloud và vào **Workspace settings** của workspace cần đồng bộ.
2. Trong phần **Apps and features**, mở **OAuth consumers**.
3. Chọn **Add consumer**.
4. Đặt tên mô tả như `Jira DC DVCS - Payments`, ghi rõ hệ thống và owner.
5. Nhập URL/callback URL theo yêu cầu của **phiên bản Jira DC** và cấu hình **private consumer** cho cơ chế OAuth 2.0 tương thích. Theo tài liệu Jira DC mới, callback URL là trường cần có nhưng giá trị đó không được dùng trong luồng xác thực DVCS được mô tả; vẫn phải tuân thủ quy trình bảo mật và tài liệu hiện hành.
6. Chọn các quyền mà Atlassian quy định cho DVCS connector phiên bản đang sử dụng.
7. Lưu, mở consumer và ghi nhận **OAuth Key/Client ID** và **OAuth Secret/Client Secret** trong kênh bảo mật được quản lý; không đưa secret vào mã nguồn, ticket, PR, chat hay log.

Đối với các trang hướng dẫn Jira DC 11.3/10.3 có OAuth 2.0, Atlassian liệt kê nhóm quyền consumer như sau:

| Nhóm quyền OAuth consumer theo tài liệu Jira DC | Quyền được tài liệu yêu cầu | Lưu ý |
| --- | --- | --- |
| **Account** | **Write** | Quyền dịch vụ connector cần; không suy ra Jira muốn ghi nội dung mã. |
| **Repositories** | **Admin**; tài liệu lưu ý không chọn riêng **Repository: Write** để thay thế | Cần cho cơ chế DVCS connector; đánh giá tác động của phạm vi quyền này trước khi cấp. |
| **Pull requests** | **Read** | Đọc metadata PR để liên kết với issue. |
| **Webhooks** | **Read and write** | Connector có thể quản lý webhook phục vụ đồng bộ. |

Bảng là **các quyền do Atlassian nêu cho connector**, không phải đề xuất cấp admin rộng cho mọi bot. Một OAuth consumer phục vụ Jira cần được quản trị riêng, giới hạn người tiếp cận secret, có owner và kế hoạch thu hồi. Không cấp thêm quyền ngoài danh sách được phiên bản connector yêu cầu chỉ để “chắc chắn chạy được”.

Tài liệu chính thức: [Jira DC — Linking Bitbucket Cloud accounts](https://confluence.atlassian.com/adminjiraserver/linking-bitbucket-cloud-accounts-938846899.html).

### 6.2. Bước 2 — Liên kết tài khoản trong Jira DC

Người có quyền quản trị Jira Data Center thực hiện:

1. Đăng nhập vào **đúng Jira DC instance**.
2. Vào **Administration → Applications → DVCS accounts** hoặc đường dẫn tương đương trong phiên bản đang dùng.
3. Chọn **Link an account**.
4. Trong trường Host, chọn tùy chọn **Bitbucket Cloud OAuth 2.0** khi phiên bản Jira DC hỗ trợ và đây là cơ chế đã phê duyệt.
5. Nhập **Client ID** và **Client Secret** lấy từ OAuth consumer của workspace tương ứng.
6. Kiểm tra tùy chọn **Auto Link New Repositories** và **Enable Smart Commits**. Chỉ bật theo chính sách tổ chức; phải hiểu quyền và workflow Jira trước khi cho phép Smart Commits.
7. Xác nhận **Add/Connect** và hoàn tất các bước ủy quyền nếu giao diện yêu cầu.
8. Chờ quá trình đồng bộ theo chức năng của hệ thống và kiểm tra workspace/repository xuất hiện trong danh sách DVCS accounts.

Đối với Jira DC **đời cũ**, màn hình có thể ghi `Bitbucket Cloud` thay vì `Bitbucket Cloud OAuth 2.0`, hoặc yêu cầu thêm workspace/account và bước Grant access. Không chọn ngẫu nhiên Host khác tài liệu phiên bản để vượt lỗi OAuth.

### 6.3. Bước 3 — Kiểm tra mạng, webhook và đồng bộ

DVCS connector cần giao tiếp với Bitbucket Cloud; cơ chế cập nhật có thể sử dụng webhook cùng đồng bộ của Jira.

**Checklist hạ tầng:**
- Jira DC/proxy có thể truy cập các endpoint Bitbucket Cloud cần thiết qua **HTTPS**, DNS và chứng chỉ hợp lệ.
- Các endpoint webhook mà Bitbucket cần gọi được thiết kế để **có thể nhận lưu lượng hợp lệ** theo hướng dẫn phiên bản Jira DC, không tự ý mở toàn bộ instance ra Internet.
- Reverse proxy, WAF và firewall không vô tình chặn callback/webhook hoặc sửa request body làm xác minh thất bại.
- Cơ chế **webhook security/signature** theo tài liệu phiên bản Jira DC được bật khi hỗ trợ; tránh tin hoàn toàn các yêu cầu không xác thực.
- Thời gian hệ thống, cấu hình TLS/proxy và quyền consumer được kiểm tra.
- OAuth secret không bị lộ trong log, màn hình ticket hoặc command line.
- Tài khoản connector có thể nhìn thấy những repository cần đồng bộ và không có quyền vượt phạm vi cho các mục đích khác.

Kết nối mạng outbound từ Jira DC tới Bitbucket **không bảo đảm** webhook inbound từ Bitbucket tới Jira DC hoạt động. Hai chiều và cơ chế cập nhật cần được kiểm tra tách biệt. Với instance nội bộ không thể nhận webhook theo chính sách, phải đối chiếu giải pháp hỗ trợ chính thức thay vì tự viết endpoint không bảo vệ.

### 6.4. Kết nối Jira DC đang dùng OAuth 1.0

Nếu tổ chức đã cấu hình từ phiên bản cũ:

1. Xác định phiên bản Jira DC, tình trạng hỗ trợ OAuth 2.0 và hệ thống/repository đang liên kết.
2. Lưu kế hoạch thay đổi/rollback, thời điểm bảo trì và danh sách automation phụ thuộc.
3. Chuẩn bị consumer OAuth 2.0 tương thích ở Bitbucket và thông tin cần thiết.
4. Thực hiện quy trình **gỡ kết nối OAuth 1.0 rồi tạo kết nối OAuth 2.0** theo tài liệu Jira DC tương ứng; quản lý rủi ro đồng bộ lại và dữ liệu Jira development.
5. Kiểm tra webhook/repository/issue association sau khi kết nối mới hoạt động.
6. Thu hồi credential cũ không còn được sử dụng.

Không khuyên xóa kết nối cũ trước khi có phê duyệt và phương án quay lui. Việc support deprecation **không đồng nghĩa** kết nối đang chạy sẽ dừng ngay tại một ngày cụ thể; xem thông báo và tài liệu của phiên bản để xác nhận mốc hỗ trợ.

## 7. Gắn hoạt động Git với Jira issue sau khi kết nối

Thiết lập kết nối xong **chưa đủ**: người đóng góp phải dùng issue key đúng cách để Jira ghép branch/commit/PR.

### 7.1. Tạo branch có issue key

Ví dụ Jira có issue `PAY-142` về kiểm tra quyền hoàn tiền:

~~~bash
git clone git@bitbucket.org:acme-engineering/payments-api.git
cd payments-api
git fetch origin
git switch -c feature/PAY-142-refund-authorization origin/main
~~~

Sau khi sửa mã và test:

~~~bash
git diff --check
git add -p
git commit -m "PAY-142 Validate refund ownership on server"
git push -u origin feature/PAY-142-refund-authorization
~~~

Đây là ví dụ hoạt động Git của **nhóm đã có quyền ghi repo**. Nếu quyền chỉ đọc hoặc dùng fork, phải đẩy branch lên fork và mở PR về kho gốc theo chính sách Bitbucket. Thao tác kết nối Jira không tự cấp quyền push.

### 7.2. Tạo pull request có key

PR minh họa:

~~~markdown
# PAY-142 Validate authenticated refund ownership

## Mục tiêu
Ngăn người dùng hoàn tiền giao dịch của người khác.

## Thay đổi
- Kiểm tra chủ sở hữu giao dịch bằng danh tính đã xác thực.
- Thêm test cho yêu cầu hoàn tiền trái phép.

## Kiểm thử
- Unit/integration tests và trạng thái Bitbucket Pipelines trên commit cuối.
~~~

Cần đặt `PAY-142` **trong PR title**, tên source branch hoặc commit message; không dựa riêng vào PR description. Sau khi tạo, Jira có thể liên kết PR với issue tương ứng theo dữ liệu được connector thu thập.

### 7.3. Xem Development panel trong Jira

1. Mở Jira issue `PAY-142` trên **site đã kết nối**.
2. Tìm khu vực **Development** hoặc phần thông tin phát triển tương đương.
3. Kiểm tra branch, commit và PR của `payments-api` có được hiển thị.
4. Mở liên kết ngược về Bitbucket để xác nhận đúng repository/commit/PR.
5. Khi có Bitbucket Pipelines hoặc công cụ tương thích, kiểm tra thêm build/deployment nếu các loại dữ liệu đó được tích hợp và quyền xem cho phép.

Không suy ra “không thấy bảng Development” là kết nối hỏng: người dùng có thể thiếu quyền **View development tools** hoặc đang ở loại Jira space/project khác. Cần thử với một tài khoản kiểm tra có quyền thích hợp trước khi kết luận.

Tài liệu chính thức: [Jira Cloud — Reference work items in development](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/).

### 7.4. Smart Commits là khả năng bổ sung

**Smart Commits** có thể cho phép ghi thời gian, thêm comment hoặc chuyển trạng thái Jira issue bằng cú pháp quy định trong commit message, ví dụ:

~~~text
PAY-142 #comment Added authorization test for refund
~~~

Đây là **ví dụ cú pháp Smart Commit**, chỉ có tác dụng khi tính năng được bật, người dùng được ánh xạ và có quyền phù hợp trên issue. Các lệnh chuyển trạng thái tùy workflow Jira và quyền của người thực hiện; không khuyên dùng Smart Commit để đóng issue trước khi review/merge/checks hoàn tất. Với đội có quy trình kiểm soát nghiêm ngặt, có thể tắt Smart Commits hoặc chỉ dùng nhóm lệnh đã được duyệt.

**Lưu ý:** Một commit message bình thường chứa `PAY-142` để liên kết **không đồng nghĩa** đã kích hoạt Smart Commits; Smart Commits dùng thêm từ khóa lệnh như `#comment` và phải thỏa điều kiện xử lý riêng.

## 8. Xác minh kết nối từ đầu đến cuối

Không nên đánh giá thành công chỉ dựa vào nút “Connected”. Dùng một **issue và một repository thử nghiệm đã được phê duyệt** để thực hiện kiểm tra toàn trình.

~~~mermaid
flowchart TD
    A["Workspace Bitbucket được kết nối"] --> B{"Repo xuất hiện trong Jira DVCS?"}
    B -->|"Không"| X["Kiểm tra phạm vi workspace, quyền, OAuth và sync"]
    B -->|"Có"| C["Branch/commit/PR chứa issue key PAY-142"]
    C --> D{"Development panel thấy hoạt động?"}
    D -->|"Không"| Y["Kiểm tra key, quyền người xem, webhook và đồng bộ"]
    D -->|"Có"| E["Mở liên kết ngược tới đúng Bitbucket PR"]
    E --> F["Kiểm tra build/deployment nếu công cụ hỗ trợ"]
    F --> G["Ghi kết quả, owner và giới hạn quan sát"]
~~~

### 8.1. Bảng kiểm thử tích hợp

| Kiểm tra | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **Kết nối** | Mở Workspace settings → Jira hoặc DVCS accounts tương ứng. | Đúng Jira site/instance và workspace được liên kết. |
| **Repository discovery** | Xem danh sách repository phía Jira. | Thấy `payments-api` nếu repo nằm trong phạm vi được duyệt. |
| **Issue key** | Tạo branch `feature/PAY-142-...`, commit với `PAY-142` và PR tiêu đề chứa key. | Metadata có đủ dấu hiệu để Jira liên kết. |
| **Commit/PR sync** | Mở issue `PAY-142` sau khi đồng bộ. | Development hiển thị commit/PR đúng kho. |
| **Link ngược** | Mở PR/commit từ Jira. | Chuyển đến đúng Bitbucket repository, không bị nhầm workspace. |
| **Quyền truy cập** | Kiểm tra bằng người dùng có/không có quyền repo theo chính sách. | Jira không tự tạo quyền xem nội dung private repo cho người không được phép. |
| **CI/CD** | Chạy test trên PR và xem build. | Có dữ liệu build phù hợp nếu nguồn dữ liệu hỗ trợ và đã cấu hình. |
| **Smart Commits (nếu bật)** | Dùng câu lệnh thử được phép trên issue test. | Lệnh được xử lý đúng workflow/permission, không tác động issue production. |
| **An toàn** | Kiểm tra webhook/secret/proxy và danh sách consumer. | Không có credential lộ; kết nối có owner và quyền đúng. |

Sự đồng bộ có thể **không tức thời**. Nếu không thấy dữ liệu ngay, xem log và trạng thái sync trước khi tạo lại toàn bộ kết nối. Với Jira DC, kiểm tra riêng mạng và webhook theo hướng dẫn quản trị; với Jira Cloud, DVCS accounts có chức năng làm mới danh sách repository.

## 9. Phân quyền, bảo mật và phạm vi tích hợp

### 9.1. Quyền để kết nối khác quyền để xem mã

| Tình huống | Quyền hoặc kiểm soát cần nghĩ tới |
| --- | --- |
| Admin thiết lập liên kết workspace ↔ Jira. | Quyền quản trị đúng hệ thống; phê duyệt của owner. |
| Jira DC DVCS connector đọc dữ liệu Bitbucket. | OAuth consumer và các scope chính thức của connector; Key/Secret được bảo vệ. |
| Developer push branch và tạo PR. | Quyền Git/repository và branch restrictions của Bitbucket. |
| Reviewer approve PR. | Quyền truy cập, quy trình review và các checks tương ứng. |
| Thành viên xem Development trong Jira. | Quyền Jira project/space và quyền xem công cụ phát triển. |
| Người xem nội dung repository private. | Quyền Bitbucket độc lập; Jira issue link không thay thế. |
| Pipeline deploy production. | Quyền của runner, secret và môi trường deployment, không suy ra từ trạng thái Jira. |

**Bảo mật theo nguyên tắc ít quyền nhất** không có nghĩa tự giảm OAuth scope dưới mức connector thật sự cần rồi bỏ kiểm soát. Với Jira DC, nếu connector yêu cầu các scope có quyền rộng như Repositories Admin và Webhooks Write, phải quản lý **consumer phục vụ riêng kết nối**, giới hạn số người cầm secret, giám sát và rà soát định kỳ.

### 9.2. Webhook, mạng và secret

- Chỉ dùng HTTPS/TLS hợp lệ, tránh tắt xác minh chứng chỉ để “sửa” lỗi.
- Với Jira DC, cân nhắc ranh giới inbound webhook và outbound API; dùng reverse proxy và firewall được quản trị thay vì mở toàn bộ hệ thống.
- Ưu tiên cơ chế xác minh webhook được Atlassian/Jira DC hỗ trợ; không tin payload chưa được xác thực để kích hoạt quy trình nhạy cảm.
- Lưu OAuth client secret trong hệ thống quản lý secret; không chèn vào `git remote`, script build, log hoặc issue Jira.
- Khi người quản trị rời nhóm, kiểm tra ownership và credential của kết nối; cần có người thay thế và cách thu hồi rõ ràng.
- Không dùng tài khoản workspace admin cá nhân làm “bot tích hợp” cho các công việc khác như build/deploy nếu không cần.
- Rà soát phạm vi repository hiển thị trên Jira; metadata PR/commit có thể chứa tên nhánh hoặc mô tả nhạy cảm dù không tiết lộ toàn bộ source.

### 9.3. Tích hợp không phải cổng chấp thuận phát hành

Một Jira issue chuyển sang `Done` có thể có ý nghĩa nghiệp vụ, nhưng không mặc định chứng minh:
- PR đã được reviewer độc lập chấp thuận.
- Merge checks và branch restrictions đã được thực thi.
- Pipelines test/build trên **đúng commit** đã đạt.
- Runner và secret production được cách ly đúng mức.
- Webhook thông báo triển khai đã được xác minh.
- Deployment đã thành công và có bằng chứng vận hành.

Cần xác định **nguồn xác thực** của từng quyết định. Jira dùng để theo dõi công việc; Bitbucket và CI/CD kiểm soát việc sửa/kiểm thử/merge/phát hành mã trong phạm vi quyền tương ứng.

## 10. Khắc phục lỗi tích hợp thường gặp

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Không nhìn thấy Jira site khi kết nối từ Bitbucket. | Đăng nhập sai tổ chức/site, thiếu quyền Jira admin hoặc site chưa được cấp quyền. | Xác định đúng Jira Cloud site và phối hợp quản trị viên. |
| Không có mục Workspace settings → Jira. | Không có quyền admin hoặc giao diện Bitbucket đã thay đổi. | Kiểm tra quyền workspace và tài liệu giao diện hiện hành. |
| Jira DVCS accounts không liệt kê `payments-api`. | Sai workspace, repo không thuộc phạm vi, auto link tắt hoặc sync chưa cập nhật. | Kiểm tra owner repo và phạm vi, dùng Refresh repositories khi có. |
| Jira issue không thấy commit/PR. | Thiếu issue key trong branch/commit/PR title, key sai site, chưa sync hoặc thiếu quyền xem. | Kiểm tra key `PAY-142`, workspace và account, Development permissions, trạng thái sync. |
| Jira Cloud PR không nhận issue key sau khi sửa mô tả. | Chỉ thêm key vào description/comment, hoặc key được thêm vào PR title sau thời điểm tạo trong một số luồng. | Dùng key trong source branch/commit/tiêu đề ngay khi tạo PR; kiểm tra hướng dẫn hỗ trợ cho tình huống cụ thể. |
| Jira DC báo OAuth authentication/authorization failure. | Sai Key/Secret, consumer không private, scope thiếu, chọn Host/cơ chế OAuth không hợp phiên bản. | Kiểm tra phiên bản Jira, OAuth 2.0, consumer, quyền và hướng dẫn chính thức. |
| Jira DC đồng bộ ban đầu thành công rồi ngừng cập nhật. | Webhook bị chặn, reverse proxy thay đổi, DNS/TLS lỗi hoặc consumer hết quyền. | Đọc trạng thái DVCS/webhook, kiểm tra luồng inbound/outbound, xác minh credential theo quy trình. |
| Jira DC vẫn dùng OAuth 1.0. | Kết nối lịch sử chưa được nâng cấp. | Lên kế hoạch chuyển sang OAuth 2.0 theo tài liệu bản Jira DC; không xóa bừa production connector. |
| Người dùng thấy issue nhưng không thấy Development panel. | Thiếu quyền xem development tools hoặc cấu hình Jira project/space khác. | Kiểm tra permission và thử bằng tài khoản đại diện được cấp quyền. |
| Smart Commit không cập nhật Jira. | Tính năng tắt, cú pháp sai, thiếu quyền trên issue hoặc transition không hợp workflow. | Kiểm tra cài đặt Smart Commits theo repo, quyền user và lệnh được hỗ trợ. |
| Build/deployment không hiển thị dù PR có. | Dữ liệu CI/CD chưa được tích hợp đúng hoặc thiếu issue key/metadata. | Kiểm tra Bitbucket Pipelines, revision, cấu hình và điều kiện liên kết build. |
| Kết nối đến Jira site cũ sau đổi URL. | Liên kết cũ chưa được cập nhật đồng bộ. | Lập kế hoạch ngắt/kết nối lại theo tài liệu xử lý đổi site URL và xác minh hậu thay đổi. |

**Thứ tự chẩn đoán gợi ý:**

1. Đúng Jira site/instance và Bitbucket workspace?
2. Quyền quản trị và OAuth/Grant access có hợp lệ?
3. Repository có trong DVCS accounts?
4. Issue key có trong branch/commit/PR title và issue thực sự tồn tại?
5. Người xem có quyền Jira/Bitbucket cần thiết?
6. Sync và webhook có xử lý hoạt động mới?
7. Build/Smart Commits có được bật và đáp ứng điều kiện riêng?

Không vội cấp quyền admin rộng hoặc ngắt kết nối production trước khi xác định được tầng lỗi.

## 11. Bài tập thực hành theo hai môi trường

### 11.1. Bối cảnh

Nhóm Payments có workspace `acme-engineering`, repository `payments-api` và issue `PAY-142`: *Kiểm tra quyền sở hữu giao dịch trước khi hoàn tiền*. Mục tiêu là khi mở Jira, người quản lý thấy branch, commit và PR liên quan, còn reviewer từ Bitbucket có thể quay lại yêu cầu nghiệp vụ.

### 11.2. Bài tập A — Jira Cloud

1. Trên môi trường thử nghiệm được cấp phép, đăng nhập bằng Bitbucket workspace admin và Jira admin.
2. Kết nối workspace với **đúng Jira Cloud site** qua Workspace settings → Jira hoặc lối kết nối được Jira cung cấp.
3. Kiểm tra workspace và `payments-api` trong DVCS accounts của Jira.
4. Tạo branch `feature/PAY-142-refund-authorization`; commit thông điệp `PAY-142 ...` và push.
5. Mở PR với tiêu đề bắt đầu bằng `PAY-142`, chọn reviewer và chạy test qua Pipelines.
6. Trên Jira issue `PAY-142`, xác minh branch, commit, PR; mở liên kết về Bitbucket và xem kết quả test nếu tích hợp hỗ trợ.
7. Kiểm tra bằng người dùng không có quyền repository: Jira có thể hiển thị metadata được phép nhưng không được xem nguồn riêng tư ngoài quyền.
8. Ghi nhận thời điểm đồng bộ, người sở hữu kết nối và cách thu hồi khi kết thúc thử nghiệm.

**Tiêu chí đạt:** kết nối đúng Jira site và workspace; issue liên kết đúng repo/PR; người dùng không được cấp Git write chỉ vì có quyền Jira.

### 11.3. Bài tập B — Jira Data Center

1. Xác định **phiên bản Jira DC** thử nghiệm và đọc hướng dẫn OAuth 2.0 tương ứng.
2. Người quản trị Bitbucket tạo private OAuth consumer riêng cho DVCS connector với scope theo tài liệu phiên bản.
3. Chuyển Client ID/Secret qua kênh bảo mật được duyệt; không chép vào tài liệu nộp bài.
4. Quản trị viên Jira DC mở Applications → DVCS accounts và kết nối Bitbucket Cloud OAuth 2.0 theo hướng dẫn.
5. Kiểm tra repository được phát hiện, hoạt động đồng bộ và cấu hình webhook/mạng.
6. Dùng issue `PAY-142` cùng branch/commit/PR có key để kiểm chứng hiển thị trong Jira DC.
7. Kiểm tra trường hợp không có issue key và xác định sự khác biệt; bổ sung key đúng nơi, sau đó đánh giá kết quả.
8. Mô tả phương án thu hồi consumer và ảnh hưởng nếu disconnect; không thử gỡ kết nối production.

**Tiêu chí đạt:** Jira DC DVCS account đúng workspace, OAuth tương thích, repository được sync, issue hiển thị dữ liệu code và có biện pháp bảo mật secret/webhook.

### 11.4. Câu hỏi thảo luận

- Nếu hai Jira site có issue trùng key `PAY-142`, làm sao tránh nối sai workspace với site?
- Khi `payments-api` không hiện trong DVCS accounts, nên kiểm tra repository ownership hay issue key trước? Vì sao?
- Vì sao Jira DC phải quản lý riêng OAuth consumer, đặc biệt khi connector đòi quyền đọc/quản trị và webhook?
- Nếu PR từ fork đã có approval nhưng Pipelines fail, Jira issue chuyển Done có đủ để phát hành không?
- Khi một đội chỉ cần nhận metadata của vài repository, việc kết nối cả workspace có tác động bảo mật nào cần đánh giá?

## 12. Checklist triển khai an toàn

**Trước khi kết nối**
- [ ] Biết chính xác workspace, Jira site/instance và repository cần tích hợp.
- [ ] Đã xác định đích là **Jira Cloud** hay **Jira Data Center**.
- [ ] Người thực hiện có quyền quản trị đúng phạm vi và được owner phê duyệt.
- [ ] Có kế hoạch xử lý metadata repository riêng tư.
- [ ] Nếu dùng Jira DC, đã xác minh phiên bản, loại OAuth và cấu hình mạng/webhook.

**Trong khi kết nối**
- [ ] Với Jira Cloud, đã kiểm tra hai chiều Grant access và các lựa chọn auto-sync/Smart Commits.
- [ ] Với Jira DC, private consumer và Client ID/Secret được tạo/lưu an toàn theo hướng dẫn đúng phiên bản.
- [ ] Đã kiểm tra đúng workspace/repository trong DVCS accounts.
- [ ] Không ghi secret vào Git, ticket, chat hay log.
- [ ] Không cấp quyền tài khoản/nhóm rộng chỉ để xử lý lỗi cấu hình.

**Sau khi kết nối**
- [ ] Đã kiểm thử issue key trong branch, commit và PR title.
- [ ] Jira Development hiển thị đúng metadata và link về Bitbucket.
- [ ] Đã xác minh quyền xem ở Jira khác với quyền Git trên Bitbucket.
- [ ] Đã kiểm tra đồng bộ/webhook và trạng thái CI/CD theo yêu cầu.
- [ ] Đã ghi owner, lịch kiểm tra, phương án luân chuyển credential và ngắt kết nối an toàn.
- [ ] Đã phân biệt trạng thái issue với merge checks và quyền deployment.

## 13. Tài liệu tham khảo chính thức

- [Atlassian — Connect Bitbucket Cloud to Jira Cloud](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/): quy trình bắt đầu tại workspace Bitbucket, Grant access, quản lý DVCS accounts.
- [Atlassian — Connect Jira Cloud to Bitbucket](https://support.atlassian.com/jira-cloud-administration/docs/connect-jira-cloud-to-bitbucket/): các lối kết nối từ Jira Cloud.
- [Atlassian — Connect Bitbucket Cloud to Jira Data Center](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-server/): DVCS connector, consumer, đồng bộ và webhook.
- [Atlassian — Jira Data Center: Linking Bitbucket Cloud accounts](https://confluence.atlassian.com/adminjiraserver/linking-bitbucket-cloud-accounts-938846899.html): cách kết nối OAuth 2.0, quyền consumer và hướng nâng cấp OAuth 1.0 theo phiên bản.
- [Atlassian — Jira Cloud: Reference work items in development](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/): điều kiện gắn issue key với branch, commit, PR, build và deployment.
- [Atlassian — Jira Cloud: View development information](https://support.atlassian.com/jira-software-cloud/docs/view-development-information-for-an-issue/): quyền và cách xem Development panel.
- [Atlassian — Smart Commits](https://support.atlassian.com/jira-software-cloud/docs/process-issues-with-smart-commits/): cú pháp và điều kiện xử lý commit commands.

## 14. Ghi nhớ

**Bitbucket Cloud với Jira Cloud** thường kết nối trực tiếp một **workspace** với **Jira Cloud site** qua luồng cấp quyền và quản lý danh sách repository ở **DVCS accounts**. **Bitbucket Cloud với Jira Data Center** dùng **DVCS connector** và **OAuth consumer** của Bitbucket; cần chọn đúng phương án OAuth theo phiên bản DC, ưu tiên OAuth 2.0 khi được hỗ trợ. Sau kết nối, đặt **issue key** trong branch, commit message hoặc PR title để Jira liên kết hoạt động phát triển với công việc. Cuối cùng, kiểm chứng cả **repository discovery, development panel, quyền truy cập, đồng bộ và webhook**, đồng thời giữ riêng các kiểm soát Git, review, merge checks, Pipelines và deployment. Một kết nối kỹ thuật thành công chỉ là nền tảng cho quy trình cộng tác có thể truy vết, không tự động bảo đảm mã đã được kiểm thử hoặc được phép phát hành.
