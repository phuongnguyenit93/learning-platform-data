# Cấu hình quyền riêng tư và chính sách cho phép fork

## Mục tiêu và phạm vi

Trong mô-đun **COLLABORATION_BITBUCKET**, một repository Git không chỉ là nơi lưu mã: nó còn là ranh giới truy cập của thành viên, nguồn cho branch, pull request và code review, cùng đầu vào của merge checks, Bitbucket Pipelines, webhook, runner và các hoạt động phát hành. Quyết định **repository được công khai hay riêng tư** và **người dùng có được fork hay không** tác động trực tiếp đến cách nhóm chia sẻ mã, tiếp nhận đóng góp và kiểm soát dữ liệu.

Bài học thuộc chương **Kho mã** và tập trung vào **Bitbucket Cloud** tại https://bitbucket.org. Sau khi học, bạn có thể:

1. Phân biệt public/private, các mức quyền Read/Write/Admin và ba tùy chọn forking của repository.
2. Cấu hình **Access level** và **Forking** qua giao diện Bitbucket Cloud, đồng thời nhận biết chính sách workspace/project có mức ưu tiên cao hơn.
3. Chọn chính sách phù hợp cho repository nội bộ, thư viện mở và nhóm cần đóng góp qua pull request.
4. Kiểm tra hậu quả bảo mật của việc đổi từ private sang public hoặc cho phép public fork.
5. Kiểm chứng quyền truy cập và fork trên môi trường thực hành, lập bảng ghi nhận cấu hình và xử lý tình huống thường gặp.

> **Lưu ý về thời điểm:** Từ **01/07/2026**, Bitbucket Cloud ngừng hỗ trợ tạo **fork mới sang workspace khác** và tách liên kết cha–con của những fork cũ nằm ở workspace khác. Fork mới chỉ được tạo trong workspace của repository gốc. Các tùy chọn **Allow forks / Allow only private forks / No forks** vẫn được tài liệu Atlassian mô tả ở cấp repository; cần áp dụng đồng thời với giới hạn workspace hiện hành. Tài liệu chính thức: [Fork a repository](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/).

## 1. Hiểu bốn khái niệm trước khi cấu hình

### 1.1. Repository private và public

| Tính chất | **Private repository** | **Public repository** |
| --- | --- | --- |
| Ai đọc được mã? | Chỉ người/tích hợp được cấp quyền hợp lệ | Bất kỳ ai, kể cả người không đăng nhập |
| Clone qua Git | Cần quyền truy cập và phương thức xác thực phù hợp | Có thể clone mã công khai |
| Cấp quyền cộng tác | Quản lý qua người dùng/nhóm, project và workspace | Vẫn cần quyền phù hợp để **ghi, quản trị**; công khai mã không đồng nghĩa cho mọi người push |
| Fork trên Bitbucket | Phụ thuộc **Forking** và các chính sách cấp trên | Người đọc có thể fork; không có tùy chọn repo-level chặn public fork khi repo vẫn public |
| Rủi ro khi đổi trạng thái | Thu hẹp người xem trong tương lai, nhưng không thu hồi bản sao đã tải | Có thể phơi lộ mã, lịch sử commit và thông tin nhạy cảm đã đưa vào Git |

**Private không có nghĩa là chỉ chủ repository được xem.** Người có quyền từ workspace, project hoặc repository và một số tích hợp được cấp quyền vẫn có thể đọc. Ngược lại, **public không có nghĩa là mọi người được sửa**; quyền ghi, branch restrictions và quy tắc merge vẫn được quản lý riêng.

Khi tạo repository trong Bitbucket Cloud, nên để **Private** nếu chưa chủ đích công khai. Khi thay đổi quyền riêng tư của một kho có lịch sử, phải xem xét **toàn bộ lịch sử Git**, không chỉ các file còn trên branch chính. Việc chuyển lại private không xóa các bản clone/fork đã tồn tại ngoài quyền kiểm soát của nhóm.

### 1.2. Fork khác clone và branch thế nào?

- **Clone**: sao chép repository từ Bitbucket xuống máy, ví dụ `git clone https://bitbucket.org/team-platform/payments-api.git`; bản clone trên máy không tự xuất hiện như một fork trên Bitbucket.
- **Branch**: nhánh mã nằm trong **cùng repository**, ví dụ `feature/retry-payment`. Thành viên có quyền ghi thường làm việc bằng branch và pull request.
- **Fork**: repository **riêng trên Bitbucket Cloud**, có mối liên hệ với repository gốc (*upstream/parent*). Người có quyền phù hợp có thể phát triển ở fork rồi đề xuất pull request về repository cha, trong giới hạn workspace và chính sách hiện hành.

~~~mermaid
flowchart TD
    A["Repository gốc<br/>team-platform/payments-api"] --> B["Branch feature/limit-retry<br/>trong cùng repository"]
    A --> C["Fork được phép<br/>trong cùng workspace"]
    A --> D["Git clone trên laptop"]
    B --> E["Pull request vào nhánh đích"]
    C --> E
    D -. "git push nếu có quyền" .-> B
~~~

**Giới hạn cần hiểu đúng:** Tùy chọn **No forks** ngăn thao tác *fork do Bitbucket Cloud quản lý*. Nó **không ngăn** người đã được phép đọc mã thực hiện `git clone`, tải mã hoặc tạo bản sao bằng công cụ khác. Vì vậy, chống rò rỉ phải bắt đầu từ việc hạn chế **quyền đọc**, quản lý danh tính và bảo vệ dữ liệu, không chỉ tắt nút Fork.

### 1.3. Read, Write, Admin không phải ba chế độ riêng tư

Quyền người dùng/nhóm được cấu hình khác với public/private:

| Quyền | Quyền thực tế cần ghi nhớ |
| --- | --- |
| **Read** | Xem và clone repository riêng tư được cấp quyền; có thể fork nếu chính sách cho phép; không push vào repository gốc |
| **Write** | Có thể đóng góp mã và push trong phạm vi branch policies cho phép |
| **Admin** | Quản lý thiết lập repository, phân quyền và thao tác quản trị được Bitbucket cho phép |

Một người có **Read** không tự động được fork khi repository đặt **No forks**. Một người có **Write** vẫn có thể bị từ chối push lên `main` do branch restrictions hoặc quy trình pull request. Quyền truy cập có thể xuất phát từ workspace/project/user group, nên luôn đánh giá **quyền hiệu lực**, không chỉ một dòng trong danh sách repository.

## 2. Ba tùy chọn chính sách cho phép fork ở cấp repository

Đối với repository **private**, vào mục **Forking** trong Repository details để chọn:

| Tùy chọn hiển thị | Ý nghĩa | Khi nào cân nhắc |
| --- | --- | --- |
| **Allow forks** | Cho phép fork; fork có thể được đặt **public** nếu các ràng buộc cấp trên không chặn | Nguồn mã được phép phát hành rộng hoặc quy trình chủ ý chấp nhận public fork |
| **Allow only private forks** | Cho phép tạo fork, nhưng fork **phải private** | Nhóm cần mô hình đóng góp qua fork nhưng mã vẫn cần kiểm soát |
| **No forks** | Không cho tạo fork thông qua Bitbucket | Repo nội bộ nhạy cảm hoặc nhóm chỉ phát triển qua branch trong cùng repo |

**Điểm then chốt:** Nếu repository **public**, ai cũng có thể đọc và fork theo cơ chế public repo của Bitbucket. Muốn áp dụng hạn chế forking ở cấp repository, trước tiên phải đặt repository thành **private**. Một workspace có thể bổ sung chính sách chặn fork ra ngoài, nhưng không thể dùng việc ẩn nút fork để biến mã public thành mã bí mật.

Ví dụ cho một repository nội bộ:

~~~text
Workspace: team-platform
Project:   BACKEND (private)
Repo:      payments-api (private)
Forking:   Allow only private forks
~~~

Cấu hình này phù hợp khi nhóm cần fork để tách quá trình phát triển, nhưng không muốn các fork của `payments-api` được công khai. Sau ngày 01/07/2026, fork Bitbucket Cloud mới phải đặt trong **workspace chứa parent repo**, ngoài điều kiện private của fork.

### 2.1. Cách chọn fork policy theo quy trình phát triển

| Bối cảnh | Visibility gợi ý | Forking gợi ý | Luồng cộng tác |
| --- | --- | --- | --- |
| Dịch vụ thanh toán nội bộ, mã nhạy cảm | Private | **No forks** | Nhánh feature trên repo gốc → PR → review/merge checks |
| Ứng dụng nội bộ có nhóm cộng tác nhiều nhánh, cần fork để thử nghiệm | Private | **Allow only private forks** | Fork private cùng workspace → PR về repo gốc |
| SDK mã nguồn mở đã được phê duyệt công bố | Public | Public forks vốn được phép | Fork/branch → PR công khai, thực hiện code review |
| Repository nghiên cứu chưa được phép chia sẻ ra ngoài | Private | **No forks** cho giai đoạn đầu | Chỉ người được cấp quyền được đọc và đề xuất thay đổi |

Đây là **mẫu chính sách đề xuất** để trao đổi trong nhóm, không phải trạng thái mặc định luôn đúng của Bitbucket. Cần xét quyền sở hữu mã, nghĩa vụ cấp phép, quy định bảo mật và khả năng quản trị.

## 3. Mối quan hệ giữa repository, project và workspace

Các tầng cấu hình tạo thành ranh giới truy cập:

~~~mermaid
flowchart TD
    W["Workspace<br/>Chính sách forking / private content"] --> P["Project<br/>Public hoặc private"]
    P --> R["Repository<br/>Private/Public + Forking"]
    R --> U["Người dùng, nhóm, bot<br/>Read / Write / Admin"]
    R --> C["Branch restrictions + merge checks<br/>kiểm soát thay đổi mã"]
~~~

### 3.1. Workspace forking policy có mức ưu tiên cao hơn

Quản trị viên workspace có thể bật tùy chọn:

`Do not allow forking of private repositories to other workspaces`

trong Workspace settings, rồi lưu bằng **Update workspace**. Mặc dù tên tùy chọn nhắc đến *private repositories*, tài liệu Atlassian mô tả khi bật chính sách này thì fork **ra workspace khác** bị chặn cho cả repository private và public; fork **trong cùng workspace** còn phụ thuộc chính sách của repository. Khi chính sách workspace chặn fork ra ngoài có hiệu lực, **Allow forks** có thể biến mất khỏi dropdown cấp repository; Atlassian yêu cầu rà soát các repository trước đó đang dùng lựa chọn này.

**Lưu ý cập nhật 2026:** Kể từ 01/07/2026, Bitbucket Cloud đã ngừng hỗ trợ tạo **cross-workspace forks** trên toàn dịch vụ. Vì vậy checkbox nói trên là một lớp chính sách quản trị nhưng **không phải cách để bật lại** hành vi cross-workspace fork đã bị ngừng hỗ trợ. Giao diện và trạng thái của lựa chọn có thể thay đổi; cần kiểm tra tài liệu hiện hành và chính sách workspace trước khi chọn phương án.

### 3.2. Project private giới hạn khả năng public repository

- **Public project** có thể chứa repository private.
- **Private project** chỉ chứa các repository private. Nếu muốn chuyển project thành private, trước tiên cần rà soát và đưa các repository thuộc project về private theo yêu cầu của Bitbucket.
- Khi project đang private, không thể dùng checkbox ở một repository để tự ý mở public trái với điều kiện của project.

Phần này khác với quyền **Read/Write/Admin** của từng nhóm. Một project được ẩn không mặc định có nghĩa mọi người trong workspace có quyền xem nội dung của mọi repository trong project.

### 3.3. Workspace Premium có thể chặn toàn bộ public content

Đối với gói **Bitbucket Cloud Premium**, quản trị viên có thể bật `Do not allow public content inside this workspace`. Tùy chọn này buộc nội dung workspace ở chế độ private. Nếu có nội dung public hiện hữu, hệ thống sẽ hướng dẫn quản trị viên kiểm tra và chuyển các project/repository liên quan về private trước khi hoàn thành.

Có thể xem chính sách hiệu lực như sau:

~~~text
Workspace không cho phép public content?
  Có  → Không mở repository thành public.
  Không:
    Project đang private?
      Có → Repo trong project phải private.
      Không → Repo admin có thể lựa chọn private/public trong giới hạn quyền.

Repo private và cần fork?
  Không → No forks.
  Có:
    Có yêu cầu mọi fork phải private? → Allow only private forks.
    Có cho phép public fork và cấp trên cho phép? → Allow forks.
  Luôn kiểm tra giới hạn fork cùng workspace của Bitbucket Cloud hiện hành.
~~~

## 4. Cấu hình quyền riêng tư của repository

**Đối tượng thực hiện:** Người có quyền quản trị repository hoặc quyền quản trị phù hợp trong workspace/project. Nếu chỉ có Read/Write và không thấy mục thiết lập, hãy yêu cầu quản trị viên xử lý.

### 4.1. Thao tác qua giao diện

1. Mở https://bitbucket.org và đăng nhập đúng Atlassian account.
2. Vào **workspace → project → repository** cần thiết lập.
3. Ở sidebar repository, chọn **More actions (…) → Settings**; mở **Repository details** nếu chưa được chọn.
4. Tìm **Access level**, kiểm tra checkbox **This is a private repository**.
5. **Bật checkbox** nếu muốn repository chỉ người có quyền mới xem được. **Bỏ checkbox** nếu muốn công khai và đã có phê duyệt.
6. Chọn **Save repository details**, chờ Bitbucket xác nhận lưu.
7. Mở lại **Repository details** để xem trạng thái sau lưu; với repo được phép public, có thể dùng cửa sổ riêng tư của trình duyệt để kiểm tra khả năng đọc ẩn danh.

| Trước khi lưu | Kết quả dự kiến |
| --- | --- |
| `This is a private repository` **được chọn** | Repository private |
| `This is a private repository` **không được chọn** | Repository public, nếu chính sách project/workspace cho phép |

**Không thử đổi sang public trên repository chứa mã công ty thật chỉ để làm bài thực hành.** Một lần công khai có thể cho người khác tải lịch sử Git và dữ liệu đó không nhất thiết thu hồi được khi đổi lại private.

### 4.2. Kiểm tra trước khi phê duyệt chuyển private → public

Đây là thay đổi có tác động lớn hơn một lần sửa mô tả repository. Người quản trị nên xác nhận:

- **Quyền phát hành:** Nhóm sở hữu mã có cho phép công khai? Mã bên thứ ba, giấy phép, dữ liệu khách hàng và hợp đồng có ràng buộc gì?
- **Lịch sử Git:** Có từng commit mật khẩu, token, khóa riêng, file `.env`, kết xuất cơ sở dữ liệu, thông tin cá nhân, endpoint nội bộ hay dữ liệu nhạy cảm không?
- **Cấu hình CI/CD:** Bí mật của Bitbucket Pipelines, webhook và runner vẫn được quản lý ở nơi phù hợp, không in vào artifact/log hoặc đưa vào repository.
- **Nội dung kèm theo:** README, tài liệu vận hành, file test, fixture, đường dẫn nội bộ và issue/PR cần được xem lại theo phạm vi hiển thị thực tế.
- **An toàn truy cập:** Group permissions, branch restrictions, merge checks và quy tắc bảo vệ nhánh vẫn phải được kiểm tra vì public chỉ thay đổi ai *đọc* mã.

Nếu phát hiện secret trong lịch sử, **thu hồi/rotate secret ngay** và xử lý lịch sử theo quy trình bảo mật. Chỉ xóa file ở commit mới không đảm bảo secret cũ biến mất khỏi lịch sử hoặc những bản clone đã được tải.

## 5. Thiết lập chính sách Forking

### 5.1. Thao tác tại Repository details

1. Mở repository cần cấu hình bằng tài khoản có quyền quản trị.
2. Chọn **More actions (…) → Settings → Repository details**.
3. Đảm bảo **This is a private repository** được chọn nếu bạn muốn hạn chế forking.
4. Tìm dropdown **Forking** và chọn:
   - **Allow forks**,
   - **Allow only private forks**, hoặc
   - **No forks**.
5. Chọn **Save repository details**.
6. Mở lại phần thiết lập để xác nhận lựa chọn đã lưu, sau đó kiểm tra với tài khoản thử nghiệm có quyền Read nếu được phép.

Nếu **Forking** không xuất hiện, hãy kiểm tra repository có đang public không. Nếu **Allow forks** không xuất hiện dù repo private, hãy kiểm tra chính sách cấp workspace. Nếu thiết lập không lưu được hoặc tùy chọn bị khóa, có thể có ràng buộc cấp project/workspace hoặc quyền quản trị chưa đủ.

### 5.2. Bật chính sách hạn chế fork ở workspace

Thao tác này cần **workspace admin** và có thể tác động nhiều repository, nên phải thống nhất phạm vi trước:

1. Mở **Workspace settings** của workspace sở hữu repository.
2. Tìm mục **Repository forking policy**.
3. Chọn `Do not allow forking of private repositories to other workspaces` khi chính sách này có sẵn và nhóm cần giới hạn fork ra ngoài workspace.
4. Chọn **Update workspace** để lưu.
5. Rà soát các repository có forking option cũ `Allow forks` và xác minh tùy chọn hiệu lực sau khi chính sách mới được áp dụng.
6. Kiểm tra luồng fork/PR **trong cùng workspace** bằng một repository thử nghiệm thích hợp.

Không suy ra rằng tắt checkbox trên sẽ cho phép tạo fork khác workspace sau 01/07/2026; hạn chế sản phẩm đã có hiệu lực độc lập với lựa chọn của workspace.

### 5.3. Quy trình fork được phép để cộng tác

Giả sử repository `team-platform/payments-api` là **private**, chính sách **Allow only private forks**:

1. Thành viên đã có quyền đọc và quyền tạo repository trong workspace mở trang repository gốc.
2. Chọn **More actions → Fork this repository**.
3. Chọn **workspace của repository gốc**, project được phép chứa fork và tên fork mới, ví dụ `payments-api-experiment`.
4. Kiểm tra **Access level = Private**. Trong hộp thoại fork, Bitbucket có thể kế thừa quyền người dùng/nhóm từ repository gốc; cần kiểm tra danh sách quyền và bỏ quyền không phù hợp trước khi lưu.
5. Chọn **Fork repository**. Khi fork đã tạo, sao chép URL Git của fork bằng nút **Clone**.
6. Làm việc trong fork, push nhánh được phép và tạo pull request về repository gốc; người review xác nhận mã, pipeline và merge checks.

~~~bash
# URL ví dụ; chỉ chạy nếu bạn có quyền tại repo thực.
git clone https://bitbucket.org/team-platform/payments-api-experiment.git
cd payments-api-experiment

# Kiểm tra remote của fork.
git remote -v

# Có thể đăng ký remote của repository cha để lấy cập nhật.
git remote add upstream https://bitbucket.org/team-platform/payments-api.git
git remote -v
~~~

**Lưu ý:** `git remote add upstream` chỉ thêm một remote vào local Git, **không thay đổi** danh sách quyền hay chính sách fork trên Bitbucket. Tài liệu này không yêu cầu push lên repo thật trong quá trình luyện tập.

### 5.4. Thay đổi cross-workspace fork từ 01/07/2026

Atlassian công bố rằng từ **01/07/2026**:

- Không thể tạo **fork mới** từ repository sang workspace khác; fork mới nằm trong workspace của parent repository.
- Các **mối liên kết fork–parent cũ** ở các workspace khác bị tách; Atlassian không tự chuyển fork sang workspace của parent.
- Pull request **cross-workspace đã tạo trước** vẫn có thể xem và merge. Khi liên kết fork cũ bị tách, không thể tạo **PR mới** từ fork nằm khác workspace về parent theo mô hình đó.

Với tổ chức trước đây dùng fork cá nhân ở workspace riêng, hãy chuyển quy trình sang **branch trong repo gốc** (khi có quyền ghi) hoặc **private fork trong cùng workspace** (khi được quyền tạo repo), rồi kiểm thử PR, review, Pipelines và permission trong mô hình mới.

Không tự gọi thao tác **Detach fork** để xử lý thử: Atlassian mô tả đây là thao tác **một chiều, không thể hoàn tác**.

## 6. Quy tắc chọn cấu hình cho nhóm phát triển

Một chính sách thực tế cần xác định **loại mã**, **người được phép đọc**, **cách nhận đóng góp**, **người duyệt merge** và **chính sách workspace**.

| Câu hỏi | Nếu câu trả lời là “có” | Hướng cấu hình |
| --- | --- | --- |
| Mã có chứa logic bí mật hoặc mã thuộc quyền sở hữu nội bộ? | Cần giới hạn người đọc | Repo **private** và quyền cấp theo nhóm |
| Có nghĩa vụ công bố mã/open source? | Có phê duyệt và kiểm tra dữ liệu | Repo **public**, chấp nhận việc đọc/fork công khai |
| Nhóm chỉ cần feature branch trong repo gốc? | Có quy trình PR/merge checks | Repo private và **No forks** là lựa chọn đơn giản |
| Nhóm cần fork để thử nghiệm độc lập? | Người dùng có quyền và workspace cho phép | **Allow only private forks** |
| Muốn người khác tạo public fork từ mã hiện đang private? | Đã đánh giá rủi ro công bố | **Allow forks**, nếu khả dụng theo chính sách cấp trên |
| Workspace được yêu cầu không có bất kỳ nội dung public nào? | Có chính sách tổ chức phù hợp | Workspace Premium private-content enforcement; kiểm tra project/repo |

**Ví dụ 1 — Dịch vụ giao dịch nội bộ:** Repo `payments-core` phải private; nhóm chỉ tạo branch và PR; policy **No forks**. Người kiểm thử được cấp Read, developer được cấp Write, chỉ một số maintainer có Admin. Merge checks yêu cầu review và pipeline xanh trước khi merge vào nhánh phát hành.

**Ví dụ 2 — Thư viện dùng chung cho nhiều đội:** Repo `shared-sdk` private, có nhu cầu thử nghiệm trong fork. Dùng **Allow only private forks**, kiểm tra quyền trong fork và tạo PR cùng workspace. Không vì fork private mà tự động coi Pipelines secrets hoặc quyền xuất bản package là an toàn: phải đánh giá riêng.

**Ví dụ 3 — Thư viện công khai:** Repo `open-utils` đã được duyệt public, dùng chính sách dành cho public repository. Contributor có thể đọc/fork mã công khai, nhưng việc hợp nhất vào repository gốc vẫn cần quyền và review/merge checks; nội dung trong PR do người ngoài cung cấp phải được xử lý như đầu vào chưa tin cậy.

## 7. Kiểm tra kết quả và bằng chứng nghiệm thu

### 7.1. Kiểm tra quyền truy cập mà không thay đổi mã

Nên dùng **repository thử nghiệm** chứa dữ liệu không nhạy cảm, tài khoản test phù hợp và trình duyệt riêng tư:

| Kiểm thử | Cách thực hiện | Kỳ vọng |
| --- | --- | --- |
| **Private** | Không đăng nhập, mở URL repo | Không đọc được mã private |
| **Read** | Đăng nhập user test chỉ có Read | Được xem/clone nếu được cấp; không được push |
| **Public** | Không đăng nhập, mở URL repo mẫu public | Đọc được nội dung công khai |
| **No forks** | User test có Read tìm thao tác Fork | Không thể fork bằng tính năng Bitbucket |
| **Allow only private forks** | User được phép thực hiện fork trong cùng workspace | Fork phải private; không được chuyển fork thành public trái chính sách |
| **Allow forks** | Trên repo private được workspace cho phép, kiểm tra tuỳ chọn fork | Tùy chọn fork và phạm vi hiển thị theo policy hiệu lực |
| **Project/workspace** | Kiểm tra khi cấp trên chặn public/fork | Repository không thể vượt chính sách cấp trên |
| **PR/merge checks** | Mở PR thực hành trên nhánh test | Quy trình review/merge checks còn áp dụng như mong đợi |

**Không kiểm thử quyền private bằng chính phiên đăng nhập của admin:** admin thường có quyền xem mã. Hãy sử dụng tài khoản kiểm thử không có quyền và không đăng nhập để phân biệt rõ.

### 7.2. Kiểm tra cấu hình qua REST API (chỉ đọc)

Bitbucket Cloud REST API có các thuộc tính repository tương ứng:

- `is_private`: Boolean thể hiện private hay public.
- `fork_policy`: chính sách forking; ví dụ mã `allow_forks`, `no_public_forks`, `no_forks`.

Ví dụ về **một phần dữ liệu JSON minh họa**, không phải nội dung cần ghi lên Bitbucket:

~~~json
{
  "full_name": "team-platform/payments-api",
  "is_private": true,
  "fork_policy": "no_public_forks"
}
~~~

Các mã `fork_policy` tương ứng với ba lựa chọn giao diện. Nếu tổ chức dùng API để lập báo cáo, phải xác thực với quyền tối thiểu, lấy giá trị hiện tại từ endpoint repository tương ứng, đồng thời xem **chính sách cấp workspace/project**. Hai thuộc tính này **không tự chứng minh** rằng một fork có thể được tạo: quyền người dùng và giới hạn cross-workspace vẫn quyết định kết quả thực tế.

Tài liệu endpoint: [Bitbucket Cloud REST API — Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/).

### 7.3. Mẫu biên bản cấu hình

~~~text
Ngày kiểm tra: 2026-12-15
Workspace: team-platform
Project: BACKEND
Repository: payments-api
Mục đích: Mã dịch vụ nội bộ

Repository visibility: Private
Repository forking: No forks
Project visibility: Private
Workspace public-content policy: [Kiểm tra thực tế]
Workspace fork restriction: [Kiểm tra thực tế]

Người duyệt cấu hình: [Admin nhóm]
Bằng chứng: [Đường dẫn hoặc ảnh chụp trang settings đã che thông tin nhạy cảm]
Kiểm thử: [Tài khoản không có quyền không đọc được mã]
Tác động tới CI/PR: [Đã kiểm tra / Chưa kiểm tra]
~~~

Đây là mẫu để ghi kết quả, **không phản ánh trạng thái thật của bất kỳ repository nào**.

## 8. Những sai lầm thường gặp và cách xử lý

| Tình huống | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Không thấy dropdown **Forking** | Repository đang public | Đổi sang private nếu được phép và thật sự cần hạn chế fork |
| **Allow forks** bị ẩn | Chính sách workspace chặn lựa chọn này | Kiểm tra Workspace settings và chọn chính sách tương thích |
| Không thể bỏ dấu chọn **Private** | Project private hoặc workspace có chính sách private-content | Xem ràng buộc cấp trên; không tự cố mở public |
| User có Read nhưng không fork được | Repo đặt No forks; chưa có quyền tạo repo/fork trong workspace; chính sách cấp trên | Kiểm tra quyền và policy hiệu lực, thiết kế lại quy trình branch/fork |
| Fork bắt buộc ở cùng workspace | Quy tắc Bitbucket Cloud từ 01/07/2026 | Dùng branch hoặc fork trong cùng workspace; rà soát mô hình đóng góp cũ |
| Fork đã tạo ngoài workspace không mở PR mới về repo gốc | Mối liên kết cross-workspace cũ đã bị tách | Chuyển sang workflow được hỗ trợ, ví dụ branch/PR hoặc fork cùng workspace |
| Fork private bất ngờ có nhiều người xem | Fork kế thừa quyền user/group được chọn trong hộp thoại tạo | Rà soát permission khi tạo và định kỳ kiểm tra quyền |
| Đặt **No forks** nhưng mã vẫn bị sao chép | Người dùng vẫn có quyền Read/clone; file đã tải không phụ thuộc nút Fork | Rà soát quyền đọc, quy trình bảo mật, kiểm soát token/thiết bị và dữ liệu |
| Chuyển repository về private nhưng secret vẫn lộ | Secret đã nằm trong lịch sử hoặc bản copy | Thu hồi/rotate secret, điều tra phạm vi lộ, xử lý lịch sử theo quy trình |
| Bật public và thấy PR lạ hoặc pipeline từ contributor | Repo mở nhận đóng góp, nhưng mã trong PR có thể chưa tin cậy | Thiết kế review, kiểm soát merge checks và tránh cung cấp secret cho mã chưa tin cậy |

## 9. Bài thực hành tình huống và tự đánh giá

### Tình huống A — Repository nội bộ có dữ liệu khách hàng

Nhóm có repository private `customer-ledger`. Thành viên cần xem mã và sửa branch theo PR; công ty không muốn tạo các bản fork do Bitbucket quản lý.

**Yêu cầu:** Đề xuất visibility, fork policy, quyền thành viên và ba kiểm tra nghiệm thu.

**Một phương án phù hợp:** `Private`, `No forks`, cấp `Read/Write` theo nhiệm vụ; admin hạn chế số người quản lý. Kiểm thử người không có quyền không đọc được mã, thành viên có quyền Read không thể tạo fork trên Bitbucket, contributor có Write vẫn phải tuân thủ branch restrictions và merge checks. Quy trình nội bộ có thể dùng branch thay cho fork.

### Tình huống B — Nhiều đội đóng góp vào thư viện chung

Repository `shared-client` thuộc cùng workspace của nhiều team. Mỗi đội muốn fork riêng để thử nghiệm, sau đó gửi PR vào repository gốc. Mã chưa được phép công khai.

**Yêu cầu:** Chọn fork policy và nêu cách ngăn fork làm lộ mã.

**Một phương án phù hợp:** `Private` và `Allow only private forks`, tạo fork **cùng workspace**, kiểm tra quyền kế thừa và giới hạn nhóm được phép đọc; chạy PR review/merge checks trên repository gốc. Chính sách này không thay thế việc kiểm soát Git clone và quản trị thiết bị của thành viên.

### Tình huống C — Chuẩn bị mở mã nguồn

Team dự định đổi `metrics-tool` từ private sang public để nhận đóng góp từ cộng đồng. Lịch sử Git trước đây có một token đã từng dùng cho thử nghiệm.

**Yêu cầu:** Có thể nhấn bỏ checkbox Private rồi công bố ngay không?

**Câu trả lời:** Không. Phải thu hồi/rotate token, rà soát các bản commit và mọi nội dung có thể công khai, kiểm tra nghĩa vụ bản quyền/giấy phép, quyền phát hành và cấu hình CI/CD, rồi mới phê duyệt chuyển public. Chuyển trạng thái public khi token chưa xử lý có thể làm rò rỉ dữ liệu khó thu hồi.

### Checklist hoàn thành

- [ ] Phân biệt **repo private/public** với **quyền Read/Write/Admin**.
- [ ] Hiểu ba chính sách fork: **Allow forks**, **Allow only private forks**, **No forks**.
- [ ] Biết nơi cấu hình **Access level** và **Forking** trong Repository details.
- [ ] Biết cách kiểm tra chính sách cấp **project/workspace** và giới hạn fork cùng workspace từ 01/07/2026.
- [ ] Giải thích được vì sao **No forks không chặn clone** và private không bảo đảm không ai sao chép dữ liệu.
- [ ] Đã lập được cấu hình đề xuất cho ít nhất một tình huống và ba tiêu chí kiểm thử.
- [ ] Biết cách kiểm tra quyền với tài khoản test không có quyền và thực hiện kiểm chứng sau khi lưu.

**Câu hỏi ôn tập:**

1. Repository public có thể dùng dropdown **No forks** để ngăn mọi người fork không? Vì sao?
2. Người có quyền **Read** trên repository private được tự động fork trong mọi trường hợp hay không?
3. Giữa repo-level `Allow forks` và workspace policy chặn fork ra workspace khác, chính sách nào được ưu tiên?
4. Tại sao sau ngày 01/07/2026 phải điều chỉnh quy trình dùng fork ở workspace cá nhân?
5. Nếu cần mở source code công khai, vì sao phải rà soát **lịch sử Git** thay vì chỉ các file hiện tại?
6. Trong tổ chức chỉ phát triển qua branch + PR, lựa chọn fork policy nào thường ít tạo thêm repository cần quản lý?

## Tài liệu tham khảo chính thức

- [Atlassian — Set repository privacy and forking options](https://support.atlassian.com/bitbucket-cloud/docs/set-repository-privacy-and-forking-options/): Các bước cấu hình **Access level**, **Forking**, ba lựa chọn và ưu tiên chính sách workspace.
- [Atlassian — Fork a repository](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/): Quy trình tạo fork, quyền kế thừa và thay đổi cross-workspace fork từ 01/07/2026.
- [Atlassian — Join or create a workspace](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/): Chính sách **Repository forking policy** và yêu cầu privacy ở workspace.
- [Atlassian — Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/): Phân biệt private/public project; private project chỉ chứa private repositories.
- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): Các mức quyền Read, Write, Admin.
- [Atlassian — Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/): Tùy chọn quản trị workspace Premium liên quan private content và các điều kiện truy cập.
- [Atlassian Developer — Bitbucket Cloud REST API: Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): Các thuộc tính `is_private` và `fork_policy` phục vụ kiểm chứng cấu hình.
- [Atlassian — Branch or fork your repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-or-fork-your-repository/): Khi nào dùng branch hoặc fork.

> **Điểm cần nhớ:** Quyền riêng tư quyết định **ai có thể đọc mã**; fork policy quyết định **ai có thể tạo fork trên Bitbucket**; quyền ghi và merge checks quyết định **ai được thay đổi mã gốc**. Cấu hình an toàn cần đồng thời xét chính sách repository, project, workspace và quy trình cộng tác thực tế.
