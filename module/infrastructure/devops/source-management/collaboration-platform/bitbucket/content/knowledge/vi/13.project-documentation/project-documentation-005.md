# Chia sẻ đoạn mã bằng snippets và kiểm soát quyền riêng tư

## Mục tiêu bài học

Trong mô-đun **COLLABORATION_BITBUCKET**, nhóm phát triển thường cần chia sẻ đoạn mã ngắn, lệnh triển khai, ví dụ cấu hình, truy vấn SQL hoặc mẫu request để trao đổi nhanh. Không phải mọi nội dung đều cần trở thành repository đầy đủ. **Bitbucket Snippets** cung cấp nơi lưu và chia sẻ các đoạn mã hoặc tệp độc lập, có lịch sử phiên bản dựa trên Git và hỗ trợ bình luận.

Tuy nhiên, snippet công khai có thể được xem bởi người không đăng nhập. Snippet riêng tư thuộc workspace có thể được xem bởi các thành viên workspace. Vì vậy, chọn đúng **owner**, **public/private** và phương thức chia sẻ là phần quan trọng của việc bảo vệ mã nguồn.

Sau bài học, bạn có thể:

1. Phân biệt **Snippet**, **Repository**, **Wiki** và tệp tài liệu trong repository.
2. Tạo snippet mới, chọn owner cá nhân/workspace, thêm một hoặc nhiều tệp và đặt quyền riêng tư.
3. Hiểu ai có thể xem hoặc chỉnh sửa snippet public/private theo tài liệu Bitbucket Cloud.
4. Clone snippet về máy, sửa nội dung, commit và push đúng nhánh được hỗ trợ.
5. Chia sẻ liên kết, dùng comment/watch và theo dõi lịch sử phiên bản.
6. Sử dụng REST API và scope phù hợp để đọc, tạo, cập nhật hoặc xóa snippet.
7. Xử lý rủi ro rò rỉ secret, chọn sai owner, chia sẻ nhầm công khai và quyền truy cập không còn phù hợp.

> **Phạm vi:** Bài học áp dụng cho **Bitbucket Cloud** tại https://bitbucket.org. Bitbucket Data Center có thể có giao diện và API khác. Tên workspace, tệp, người dùng và URL trong ví dụ là giả lập. Không đưa mật khẩu, API token, private key, dữ liệu khách hàng hoặc cấu hình production nhạy cảm vào snippet để minh họa.

## 1. Snippet là gì?

### 1.1. Snippet dùng để chia sẻ nội dung nhỏ

**Snippet** là một đối tượng trên Bitbucket Cloud dùng để chia sẻ một hoặc nhiều đoạn mã/tệp với chính bạn, thành viên workspace hoặc mọi người trên Internet. Snippet phù hợp cho nội dung có phạm vi nhỏ và có thể trao đổi độc lập với repository chính, ví dụ:

- Đoạn lệnh Bash/PowerShell để kiểm tra môi trường.
- Ví dụ JSON request/response của một API.
- Truy vấn SQL minh họa không chứa dữ liệu thật.
- Đoạn cấu hình YAML mẫu đã loại bỏ secret.
- Mẫu script hỗ trợ chẩn đoán lỗi hoặc thao tác lặp lại.
- Tệp Markdown giải thích một cách xử lý cụ thể.

Bitbucket Snippets có các đặc điểm:

- Hỗ trợ **nhiều tệp trong một snippet**, không chỉ một đoạn văn bản.
- Hỗ trợ cả tệp văn bản và tệp nhị phân.
- Có thể hiển thị nội dung theo cú pháp của ngôn ngữ phù hợp.
- Được xây dựng trên Git nên có lịch sử phiên bản; người dùng có thể clone và push thay đổi.
- Hỗ trợ bình luận, theo dõi và REST API.

### 1.2. Snippet khác repository và wiki thế nào?

| Loại tài nguyên | Phù hợp với | Quyền truy cập và cộng tác |
| --- | --- | --- |
| **Snippet** | Đoạn mã, ví dụ, script hoặc nhóm tệp nhỏ cần chia sẻ nhanh | Chọn public/private; hỗ trợ clone, lịch sử phiên bản và bình luận |
| **Repository** | Mã nguồn sản phẩm/dịch vụ, nhiều branch, commit, PR và CI/CD | Có quyền Read/Write/Admin, branch restrictions, pull request, merge checks, Pipelines |
| **Wiki** | Tài liệu dự án, hướng dẫn vận hành và nội dung giải thích | Tổ chức theo trang; quyền phụ thuộc wiki/repository |
| **Tệp trong repository** | Tài liệu hoặc cấu hình đi cùng vòng đời mã nguồn | Được review qua branch/PR và lưu cùng lịch sử repository |

Ví dụ:

- Một lệnh SQL minh họa có thể được chia sẻ bằng **snippet**.
- Tài liệu kiến trúc của dịch vụ nên nằm trong thư mục docs của repository hoặc Wiki để có owner, review và phiên bản gắn với dự án.
- Mã nguồn ứng dụng cần test, branch, PR, merge checks và Pipelines nên nằm trong **repository**.

**Không dùng snippet làm nơi thay thế repository cho mã sản phẩm.** Snippet không cung cấp cùng workflow branch/PR, bảo vệ nhánh và CI/CD như repository thông thường.

### 1.3. Snippet cũng có lịch sử Git

Khi nội dung snippet được thay đổi, Bitbucket ghi nhận revision/commit. Điều này giúp xem lại thay đổi trước đó, nhưng không đồng nghĩa snippet có workflow Git giống repository đầy đủ.

Một snippet có thể chứa nhiều file, ví dụ:

~~~text
deployment-example/
├── README.md
├── deploy.sh
└── sample-config.yaml
~~~

Các tệp trong cùng snippet được chia sẻ như một đơn vị. Khi cập nhật, người xem có thể kiểm tra lịch sử và nội dung thay đổi của snippet.

## 2. Hiểu owner và quyền riêng tư trước khi tạo

Đây là quyết định quan trọng vì **owner của snippet không thể đổi sau khi snippet được lưu lần đầu**.

### 2.1. Chọn nơi sở hữu trong mục Create in

Khi chọn **Create → Snippet**, Bitbucket hiển thị mục **Create in** để chọn owner:

- **Tài khoản cá nhân:** snippet thuộc về tài khoản của bạn.
- **Workspace:** snippet thuộc workspace của nhóm/tổ chức.

Hãy quyết định nơi sở hữu trước khi bấm Create snippet. Tài liệu Atlassian lưu ý sau lần lưu đầu tiên, bạn không thể đổi workspace sở hữu snippet. Vì vậy, nếu snippet là tài sản dùng chung của nhóm, nên chọn workspace được quản lý phù hợp ngay từ đầu, thay vì tạo dưới tài khoản cá nhân rồi dự định chuyển sau.

Việc chọn workspace owner cũng không có nghĩa mọi thành viên tự động có cùng quyền chỉnh sửa trong mọi trường hợp. Cần phân biệt quyền nhìn thấy nội dung với quyền sửa nội dung.

### 2.2. Public và private

Bitbucket Cloud có hai chế độ hiển thị:

| Chế độ | Ai có thể xem? | Hệ quả |
| --- | --- | --- |
| **Public** | Bất kỳ ai trên Bitbucket, kể cả người không đăng nhập | Nội dung có thể được mở qua liên kết công khai và chia sẻ rộng |
| **Private** | Chỉ thành viên của workspace | Người ngoài workspace không thể xem nội dung riêng tư |

REST API thể hiện trạng thái này qua thuộc tính `is_private`:

- `is_private = false`: snippet public, mọi người kể cả anonymous user có thể xem.
- `is_private = true`: snippet private, chỉ thành viên workspace có thể xem.

**Private không có nghĩa chỉ riêng người tạo được xem.** Với snippet private thuộc workspace, thành viên workspace có thể xem nội dung. Nếu workspace có nhiều đội hoặc nhiều nhà thầu, phạm vi thành viên có thể rộng hơn nhóm dự án trực tiếp.

Đối với snippet public do workspace sở hữu, tài liệu Atlassian nêu **mọi thành viên workspace có thể chỉnh sửa snippet**. Với quyền chỉnh sửa của các trường hợp owner/visibility khác, hãy kiểm tra quyền thực tế trong giao diện hoặc API và không suy diễn chỉ từ việc có thể xem. Quyền API write cũng chỉ cho phép sửa những snippet mà danh tính được xác thực có quyền chỉnh sửa.

### 2.3. Chọn chế độ nào?

| Tình huống | Owner gợi ý | Privacy gợi ý |
| --- | --- | --- |
| Ví dụ mã cá nhân, không có thông tin nhạy cảm | Tài khoản cá nhân | Private nếu chỉ dùng riêng; Public nếu chủ động chia sẻ rộng |
| Đoạn script dùng chung trong nhóm DevOps | Workspace của nhóm | Private |
| Mẫu API công khai đã được duyệt phát hành | Workspace hoặc owner phù hợp với quy trình duy trì | Public |
| Ví dụ cấu hình cho khách hàng nội bộ | Workspace dự án | Private |
| Nội dung có token, mật khẩu, private key hoặc dữ liệu khách hàng | Không tạo snippet với nội dung thật | Loại bỏ/ẩn dữ liệu nhạy cảm trước khi chia sẻ |

**Nguyên tắc an toàn:** Nếu chưa chắc nội dung có thể công khai, không chọn Public. Tuy nhiên, Private cũng không thay thế kiểm soát quyền theo từng repository/group: thành viên workspace vẫn có thể xem snippet private thuộc workspace.

### 2.4. Workspace privacy và snippet privacy là hai lớp khác nhau

Workspace có thể được đặt là **Public** hoặc **Private**, nhưng workspace public vẫn có thể chứa nội dung private. Một workspace private cũng có thể chứa nội dung public nếu không có chính sách ngăn public content.

Với **Bitbucket Cloud Premium**, quản trị viên có thể bật **Do not allow public content inside this workspace** để yêu cầu nội dung trong workspace phải private. Tùy chọn **Access controls** cũng có thể yêu cầu người dùng bật two-step verification hoặc giới hạn IP được phép truy cập nội dung private.

Khi chia sẻ snippet của tổ chức, hãy kiểm tra cả:

1. Privacy của chính snippet.
2. Owner (cá nhân hay workspace).
3. Membership và chính sách của workspace.
4. Chính sách Access controls/Privacy enforcement nếu tổ chức sử dụng Premium.

Không giả định đặt workspace là Private sẽ tự động biến tất cả snippet hiện có thành Private. Hãy kiểm tra trạng thái của từng tài nguyên và chính sách workspace đang bật.

## 3. Tạo snippet qua giao diện Bitbucket Cloud

### 3.1. Chuẩn bị nội dung

Trước khi tạo snippet:

- Chọn mục đích và người nhận.
- Xác định owner sẽ là cá nhân hay workspace.
- Xác nhận nội dung có thể chia sẻ trong phạm vi Public hoặc Private đã chọn.
- Xóa token, password, cookie, private key, URL có credential và dữ liệu khách hàng.
- Đặt tên tệp rõ ràng, chọn ngôn ngữ/cú pháp phù hợp.
- Nếu có nhiều file, gom các file liên quan vào cùng snippet.

Ví dụ nội dung an toàn:

~~~bash
# Kiểm tra dịch vụ API mẫu trong môi trường thử nghiệm.
curl --fail --silent --show-error \
  https://api.example.invalid/health
~~~

Domain `example.invalid` chỉ là tên giả lập; đoạn lệnh không chứa token hay dữ liệu production.

### 3.2. Các bước tạo snippet

Theo hướng dẫn **Snippets overview** của Atlassian:

1. Đăng nhập Bitbucket Cloud.
2. Chọn nút **Create** ở thanh điều hướng.
3. Chọn **Snippet** từ danh sách.
4. Dán đoạn mã vào vùng soạn thảo hoặc kéo tệp từ máy vào trang.
5. Chọn **Create in** để xác định owner cá nhân hoặc workspace.
6. Chọn quyền **Public** hoặc **Private**.
7. Nhập tên/tựa đề và kiểm tra danh sách file được thêm.
8. Xem lại nội dung, quyền riêng tư và owner.
9. Chọn **Create snippet**.
10. Mở trang snippet vừa tạo để kiểm tra URL, nội dung và trạng thái hiển thị.

Sau lần lưu đầu tiên, owner/workspace của snippet không thể thay đổi. Nếu chọn sai owner, hãy trao đổi với quản trị viên và tạo một snippet mới đúng nơi sở hữu; không dựa vào việc đổi owner sau đó.

### 3.3. Tạo snippet nhiều tệp

Một snippet có thể gom nhiều tệp có liên quan:

~~~text
api-diagnostic/
├── README.md
├── health-check.sh
├── request-example.json
└── expected-response.json
~~~

Ví dụ:

**README.md**

~~~markdown
# API diagnostic example

Mục đích: minh họa cách kiểm tra health endpoint của môi trường thử nghiệm.

- Không chứa token.
- Không dùng dữ liệu khách hàng thật.
- Thay endpoint bằng địa chỉ sandbox được cấp.
~~~

**health-check.sh**

~~~bash
#!/usr/bin/env bash
set -euo pipefail

API_BASE_URL="https://api.example.invalid"
curl --fail --silent --show-error \
  "$API_BASE_URL/health"
~~~

**request-example.json**

~~~json
{
  "requestId": "demo-001",
  "action": "validate"
}
~~~

Khi kéo nhiều tệp vào trang tạo snippet, kiểm tra tên và nội dung từng file trước khi lưu. Không thêm file `.env` hoặc tệp chứa secret chỉ vì chúng nằm cạnh mã nguồn trong thư mục làm việc.

## 4. Chia sẻ snippet và kiểm soát người xem

### 4.1. Chia sẻ liên kết

Sau khi tạo snippet:

1. Mở trang snippet.
2. Sao chép URL từ trình duyệt hoặc chức năng chia sẻ nếu có.
3. Gửi URL qua kênh được tổ chức cho phép.
4. Ghi rõ snippet là Public hay Private và người nhận cần thuộc workspace nào.
5. Kiểm tra bằng một tài khoản phù hợp để xác nhận người nhận xem được.

Đối với snippet Public, người nhận có thể mở mà không cần đăng nhập Bitbucket. Đối với snippet Private, người nhận cần đăng nhập bằng Atlassian account là thành viên workspace có quyền xem.

**Không dùng URL khó đoán như một biện pháp bảo mật.** Nếu nội dung cần giới hạn người xem, đặt Private và quản lý membership/workspace; không dựa vào việc chỉ gửi liên kết cho một số người.

### 4.2. Snippet private không có danh sách ACL riêng như repository

Repository Bitbucket có thể cấp quyền Read/Write/Admin cho từng user/group. Snippet có mô hình chia sẻ khác:

- Public: bất kỳ ai cũng xem được.
- Private: thành viên workspace có thể xem.
- Snippet thuộc workspace: phạm vi người xem gắn với membership workspace.
- Quyền chỉnh sửa phụ thuộc owner và quyền thực tế của người dùng; API write chỉ tác động lên snippet mà người dùng có quyền chỉnh sửa.

Nếu cần chỉ cho **một nhóm nhỏ** trong workspace xem nội dung, snippet private có thể chưa đủ hẹp vì mọi workspace member thuộc phạm vi xem. Trong trường hợp đó, cân nhắc repository private với quyền user/group phù hợp, hoặc một hệ thống tài liệu có ACL chi tiết hơn.

### 4.3. Không chia sẻ bí mật qua snippet

Không đưa các nội dung sau vào snippet, kể cả Private:

- Password, API token, app credential, access token hoặc cookie phiên đăng nhập.
- SSH private key, GPG private key, certificate private key.
- File cấu hình production có secret hoặc connection string chứa mật khẩu.
- Dữ liệu cá nhân/khách hàng, bản ghi giao dịch hoặc thông tin chưa được phép chia sẻ.
- Source code hoặc tài liệu có ràng buộc NDA/license chưa được phê duyệt.

Private snippet vẫn được xem bởi thành viên workspace. Một người có thể clone nội dung về máy, nên thay đổi privacy sau đó không thu hồi được bản sao đã tải.

Nếu secret đã được đưa vào snippet:

1. Thu hồi hoặc rotate secret ngay tại hệ thống phát hành.
2. Đánh giá ai có thể đã xem, clone hoặc tải nội dung.
3. Xóa/điều chỉnh nội dung trên snippet theo quy trình quản trị.
4. Kiểm tra lịch sử phiên bản và các bản sao đã được chia sẻ.
5. Ghi nhận sự cố và cập nhật quy trình tránh lặp lại.

Chỉ xóa secret khỏi phiên bản hiện tại **không chứng minh** secret chưa từng lộ ở revision cũ hoặc bản sao bên ngoài.

## 5. Chỉnh sửa, lịch sử và bình luận snippet

### 5.1. Sửa nội dung trên Bitbucket

Mở snippet đã tạo và sử dụng các thao tác sửa tương ứng trong giao diện:

1. Mở trang snippet.
2. Chọn chức năng **Edit** nếu tài khoản có quyền sửa.
3. Cập nhật tiêu đề hoặc nội dung file cần thay đổi.
4. Kiểm tra nội dung và file đính kèm.
5. Lưu thay đổi.
6. Mở lại snippet để xác nhận revision mới và nội dung đã cập nhật.

Quyền nhìn thấy snippet không tự động đảm bảo quyền sửa. Nếu không có thao tác Edit hoặc bị từ chối khi lưu, kiểm tra owner, membership và quyền của danh tính đang đăng nhập.

### 5.2. Theo dõi revision

Snippets được xây dựng trên Git nên các thay đổi được lưu thành revision/commit. Trang snippet cung cấp lịch sử để người dùng xem các phiên bản và thay đổi.

Dùng lịch sử khi cần:

- Xác định nội dung nào được cập nhật.
- So sánh hai phiên bản.
- Kiểm tra ai tạo commit và thông điệp thay đổi.
- Quay lại nội dung cũ để tham khảo hoặc khôi phục thủ công.

Lịch sử phiên bản không thay thế quy trình phê duyệt của repository. Nếu nội dung ảnh hưởng tới sản phẩm hoặc cấu hình phát hành, nên chuyển vào repository và xử lý bằng branch/PR.

### 5.3. Bình luận và theo dõi

Bitbucket Snippets hỗ trợ bình luận và theo dõi:

- **Comment:** trao đổi về nội dung snippet, đặt câu hỏi hoặc giải thích ví dụ.
- **Reply:** trả lời bình luận hiện có theo luồng.
- **Watch:** theo dõi snippet để nhận thông báo khi có hoạt động.
- **Unwatch:** ngừng theo dõi nếu không còn cần thông báo.
- **Watchers:** có thể xem danh sách người đang theo dõi theo quyền/API phù hợp.

Bình luận không phải quyền sửa nội dung. Nếu người xem có thể comment nhưng không thể edit, đó là hai thao tác có quyền riêng.

## 6. Clone snippet về máy và cập nhật an toàn

### 6.1. Clone bằng URL do Bitbucket cung cấp

Atlassian hướng dẫn:

1. Chọn **Snippets** ở sidebar.
2. Mở tiêu đề snippet cần clone.
3. Chọn **Clone** ở góc trên bên phải trang snippet.
4. Sao chép URL hoặc lệnh clone được hiển thị.
5. Mở terminal, chuyển đến thư mục làm việc và chạy lệnh clone.

Ví dụ minh họa:

~~~bash
git clone https://bitbucket.org/snippets/team-platform/abcd12
cd abcd12
git status
git remote -v
~~~

URL `team-platform/abcd12` chỉ là ví dụ. Hãy dùng URL thật từ nút **Clone** của snippet. Với snippet private, bạn cần xác thực bằng tài khoản có quyền xem/clone và credential được Bitbucket hỗ trợ.

### 6.2. Sửa và commit trên máy

Sau khi clone:

~~~bash
# Kiểm tra trạng thái ban đầu.
git status

# Chỉnh sửa file bằng editor của bạn.
# Sau đó xem các thay đổi:
git diff

# Đưa file cần cập nhật vào staging.
git add README.md

# Commit với thông điệp mô tả thay đổi.
git commit -m "docs: clarify diagnostic snippet usage"

# Kiểm tra lịch sử local.
git log --oneline -5
~~~

Chỉ commit các file cần thiết. Dùng `git status` và `git diff` trước khi commit để tránh đưa thêm file tạm, log, secret hoặc dữ liệu không liên quan.

### 6.3. Snippet không hỗ trợ push branch

Đây là điểm quan trọng khác với repository thông thường:

- Bạn **không thể push branch** của snippet lên Bitbucket Cloud.
- Có thể tạo branch local để làm việc, nhưng trước khi push phải **merge thay đổi về nhánh main local**.
- Thử push một branch khác ngoài main sẽ thất bại.

Ví dụ:

~~~bash
# Tạo nhánh local để thử thay đổi.
git switch -c docs/update-example

# Sửa file, sau đó:
git add README.md
git commit -m "docs: update snippet example"

# Trở lại main và hợp nhất nhánh local.
git switch main
git merge --ff-only docs/update-example

# Kiểm tra kết quả trước khi push.
git status
git log --oneline -5

# Push thay đổi của main lên snippet.
git push origin main
~~~

Nếu Git báo không thể fast-forward, dừng lại và kiểm tra lịch sử/nhánh. Không dùng reset mạnh hoặc force push để ép cập nhật nếu chưa hiểu tác động. Nếu snippet local dùng tên nhánh chính khác, hãy kiểm tra nhánh mặc định từ trạng thái clone và tài liệu giao diện thay vì đoán.

**Không chạy `git push origin docs/update-example`:** Bitbucket Snippets không nhận push branch riêng. Hãy hợp nhất thay đổi vào main local trước khi push.

### 6.4. Nếu có nhiều người cùng sửa snippet

Trước khi push, cập nhật trạng thái remote:

~~~bash
git fetch origin
git status
git log --oneline --decorate --all -10
~~~

Nếu main remote đã có commit mới trong khi local cũng thay đổi, hãy tích hợp thay đổi theo quy trình Git phù hợp, giải quyết conflict và kiểm tra diff. Sau đó mới push main.

Với snippet quan trọng có nhiều người cùng thay đổi, nên thống nhất người phụ trách cập nhật hoặc chuyển nội dung vào repository. Snippet không có đầy đủ workflow branch/PR để điều phối review song song như repository.

## 7. Quản lý snippet qua REST API

### 7.1. Các endpoint thường dùng

Bitbucket Cloud REST API cung cấp nhóm endpoint Snippets. Một số endpoint chính:

| Nhu cầu | HTTP method và endpoint |
| --- | --- |
| Tạo snippet dưới tài khoản đang xác thực | `POST /2.0/snippets` |
| Liệt kê snippet của workspace | `GET /2.0/snippets/{workspace}` |
| Tạo snippet dưới workspace | `POST /2.0/snippets/{workspace}` |
| Đọc một snippet | `GET /2.0/snippets/{workspace}/{encoded_id}` |
| Cập nhật snippet | `PUT /2.0/snippets/{workspace}/{encoded_id}` |
| Xóa snippet | `DELETE /2.0/snippets/{workspace}/{encoded_id}` |
| Đọc bình luận | `GET /2.0/snippets/{workspace}/{encoded_id}/comments` |
| Tạo bình luận | `POST /2.0/snippets/{workspace}/{encoded_id}/comments` |
| Xem revision/commit | `GET /2.0/snippets/{workspace}/{encoded_id}/commits` |
| Xem danh sách watchers | `GET /2.0/snippets/{workspace}/{encoded_id}/watchers` |

Trong JSON representation, thuộc tính `is_private` thể hiện trạng thái riêng tư. Khi tạo snippet dưới workspace, dùng endpoint có `{workspace}`; endpoint không có workspace tạo snippet dưới tài khoản người dùng đang xác thực.

### 7.2. Đọc một snippet qua API

Ví dụ HTTP request:

~~~http
GET https://api.bitbucket.org/2.0/snippets/team-platform/abcd12
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
~~~

Token chỉ là placeholder. Ứng dụng nên lấy bí mật từ secret manager và gửi qua Authorization header; không hardcode token trong source, URL hoặc log.

Response JSON có thể chứa metadata như title, owner, creator, created/updated timestamps và `is_private`. Nội dung file có link riêng. API cũng hỗ trợ response dạng `multipart/related` để lấy nhiều phần nội dung trong một response.

### 7.3. Scope API token

Với **Atlassian API token cá nhân** dùng cho Bitbucket Cloud, các scope liên quan Snippets gồm:

| Thao tác | Scope |
| --- | --- |
| Đọc snippet | `read:snippet:bitbucket` |
| Tạo/cập nhật snippet | `write:snippet:bitbucket` và scope đọc nếu endpoint yêu cầu |
| Xóa snippet | `delete:snippet:bitbucket` |
| OAuth/Connect app đọc snippet | `snippet` |
| OAuth/Connect app tạo/cập nhật snippet | `snippet:write` |

**Write không tự bao gồm Read.** Tạo hoặc cập nhật snippet qua API token có thể yêu cầu cả `read:snippet:bitbucket` và `write:snippet:bitbucket` theo tài liệu endpoint. Xóa snippet dùng scope Delete riêng. Chỉ cấp scope thực sự cần cho ứng dụng.

Nếu automation chỉ cần liệt kê và đọc snippet, không cấp Write/Delete. Nếu một job chỉ cập nhật snippet đã được quản lý, hãy xác minh endpoint và permission cụ thể trước khi cấp scope.

### 7.4. Liệt kê snippet theo vai trò

Endpoint liệt kê workspace hỗ trợ tham số `role`:

- `owner`: snippet thuộc workspace cá nhân của người dùng hiện tại.
- `contributor`: snippet người dùng theo dõi hoặc đã cộng tác.
- `member`: tất cả snippet thuộc workspace nếu người dùng là thành viên; nếu không phải thành viên thì chỉ các snippet public mà họ đang theo dõi có thể xuất hiện theo mô tả API.

Kết quả là danh sách phân trang. Nếu người gọi không phải thành viên workspace, API chỉ trả snippet public của workspace đó, bất kể role filter. Vì vậy, không dùng một trang kết quả rỗng để kết luận workspace không có snippet; trước hết kiểm tra quyền và danh tính gọi API.

## 8. Quy trình quản trị và rà soát quyền riêng tư

### 8.1. Checklist trước khi chia sẻ

| Câu hỏi | Nếu câu trả lời là “không chắc” |
| --- | --- |
| Nội dung có được phép chia sẻ cho đối tượng dự kiến không? | Không tạo Public; xác minh owner và privacy |
| Có secret hoặc dữ liệu cá nhân không? | Loại bỏ và kiểm tra toàn bộ file |
| Owner đã đúng workspace/tài khoản chưa? | Dừng và xác nhận trước lần lưu đầu tiên |
| Private có đủ hẹp không? | Xem xét repository private hoặc hệ thống ACL chi tiết |
| Người xem có thực sự cần chỉnh sửa không? | Chỉ cấp quyền/credential write cho người hoặc automation cần thiết |
| Snippet có cần nhiều branch/PR/review không? | Chuyển nội dung vào repository |
| Link sẽ được gửi ở kênh nào? | Chọn kênh nội bộ phù hợp và nêu rõ privacy |

### 8.2. Rà soát snippet đã chia sẻ

Định kỳ kiểm tra:

1. Danh sách snippet do workspace sở hữu.
2. Snippet nào đang Public và có nội dung phù hợp để công khai không.
3. Snippet private có còn cần thiết và đúng owner không.
4. Nội dung có token/secret hoặc thông tin cũ không còn hợp lệ không.
5. Ai đang theo dõi hoặc cộng tác trên snippet nếu thông tin đó cần quản lý.
6. Các ứng dụng/API token có scope Snippet không còn sử dụng hay không.
7. Các liên kết được đưa vào wiki, README, issue, chat hoặc tài liệu dự án có còn đúng không.

Workspace Premium có thể dùng Access controls để yêu cầu two-step verification và giới hạn IP truy cập nội dung private. Nếu tổ chức bật chính sách không cho phép public content, cần xác minh snippet public hiện có đã được xử lý theo quy định.

### 8.3. Xóa hoặc thay thế snippet

Trước khi xóa:

- Xác nhận owner và người phụ trách nội dung.
- Kiểm tra liên kết đang được tài liệu hoặc automation sử dụng.
- Lưu lại phiên bản cần thiết theo chính sách lưu trữ của tổ chức.
- Thông báo cho người đang sử dụng snippet nếu việc xóa ảnh hưởng quy trình.
- Thu hồi token hoặc credential liên quan nếu có dấu hiệu lộ bí mật.

API hỗ trợ `DELETE /2.0/snippets/{workspace}/{encoded_id}` và yêu cầu scope delete tương ứng. Xóa snippet trên Bitbucket không xóa bản sao đã clone, file tải về, log hoặc bản sao do người khác lưu. Nếu có secret, vẫn phải rotate/revoke tại hệ thống gốc.

## 9. Tình huống thực tế

### Tình huống A — Chia sẻ script kiểm tra API nội bộ

Nhóm DevOps có script kiểm tra health endpoint. Nhiều developer cần dùng, nhưng không cần tạo repository riêng.

**Thiết kế phù hợp:**

- Owner: workspace DevOps.
- Privacy: Private.
- Nội dung: script mẫu dùng endpoint sandbox, không chứa token.
- Chỉnh sửa: chỉ người có quyền chỉnh sửa theo cấu hình thực tế.
- Chia sẻ: gửi URL cho thành viên workspace và mô tả cách clone/chạy.
- Rà soát: kiểm tra nội dung và link theo chu kỳ.

Nếu workspace có hàng trăm thành viên và chỉ nhóm DevOps được phép xem, snippet private có thể quá rộng. Hãy cân nhắc repository private có quyền group cụ thể.

### Tình huống B — Công bố ví dụ mã nguồn mở

Một nhóm muốn công bố ví dụ request/response đã được làm sạch cho cộng đồng.

**Thiết kế phù hợp:**

1. Xác nhận quyền công bố mã và giấy phép.
2. Xóa dữ liệu khách hàng, token và URL nội bộ.
3. Chọn owner có trách nhiệm duy trì lâu dài.
4. Chọn **Public** sau khi nội dung được duyệt.
5. Kiểm tra liên kết trong trình duyệt không đăng nhập để xác nhận khả năng xem công khai.
6. Theo dõi comment/watch và cập nhật khi ví dụ thay đổi.

Vì public snippet có thể được xem bởi anonymous users, không sử dụng dữ liệu giả có cấu trúc giống dữ liệu khách hàng thật nếu có nguy cơ bị hiểu nhầm.

### Tình huống C — Snippet private nhưng người ngoài vẫn xem được?

Một developer gửi URL snippet cho đối tác. Đối tác mở được nội dung dù developer nghĩ snippet là private.

**Cách điều tra:**

1. Mở snippet và kiểm tra trạng thái Public/Private.
2. Kiểm tra owner là workspace nào hay tài khoản cá nhân.
3. Kiểm tra người nhận có phải thành viên workspace hoặc đang dùng một account khác đã được cấp quyền không.
4. Xem workspace privacy và Premium privacy enforcement nếu có.
5. Nếu snippet thực sự Public, chuyển sang quy trình xử lý nội dung công khai; kiểm tra lịch sử và bản sao đã được chia sẻ.
6. Nếu có secret, thu hồi/rotate ngay, không chỉ đổi privacy.

### Tình huống D — Không push được branch lên snippet

Developer clone snippet, tạo branch `feature/update-doc`, sửa file rồi chạy:

~~~bash
git push origin feature/update-doc
~~~

Git từ chối vì Snippets không hỗ trợ push branch riêng.

**Cách xử lý:**

~~~bash
git switch main
git merge --ff-only feature/update-doc
git push origin main
~~~

Nếu nhánh local không thể fast-forward, kiểm tra lịch sử và hợp nhất theo quy trình an toàn. Nếu nhóm cần nhiều branch, review, merge checks và pipeline, chuyển nội dung thành repository thay vì cố mô phỏng workflow PR trong snippet.

## 10. Bài thực hành

### Chuẩn bị

- Có quyền truy cập một workspace sandbox.
- Dùng một Atlassian account được cấp quyền phù hợp.
- Chuẩn bị hai tệp không nhạy cảm: `README.md` và `health-check.sh`.
- Không sử dụng endpoint production, credential hoặc dữ liệu thật.

### Phần A — Tạo snippet private thuộc workspace

1. Chọn **Create → Snippet**.
2. Dán nội dung README và health-check vào editor hoặc kéo hai tệp vào.
3. Trong **Create in**, chọn workspace sandbox.
4. Chọn **Private**.
5. Kiểm tra owner, privacy, file names và nội dung.
6. Chọn **Create snippet**.
7. Mở trang snippet và xác nhận trạng thái private.

### Phần B — Kiểm tra quyền xem

1. Dùng tài khoản thành viên workspace để mở snippet.
2. Dùng tài khoản không thuộc workspace (nếu có môi trường test phù hợp) để thử mở URL.
3. So sánh kết quả và ghi nhận trạng thái truy cập.
4. Không thay đổi quyền workspace thật để làm bài tập.

### Phần C — Clone và cập nhật

1. Mở snippet và chọn **Clone**.
2. Clone vào thư mục thực hành.
3. Sửa README, kiểm tra `git status` và `git diff`.
4. Commit với thông điệp `docs: clarify health check usage`.
5. Push commit lên main của snippet.
6. Nếu thử branch local, merge vào main trước khi push; không push branch riêng.

### Phần D — Thử nghiệm API ở mức đọc (tùy chọn)

Nếu có API token được cấp hợp lệ với scope đọc Snippet, có thể gọi endpoint GET của snippet sandbox. Không tạo token thật chỉ để hoàn thành bài tập nếu bạn không có quyền quản lý credential.

~~~http
GET https://api.bitbucket.org/2.0/snippets/WORKSPACE/ENCODED_ID
Authorization: Bearer <TOKEN_FROM_SECRET_MANAGER>
Accept: application/json
~~~

Xác nhận metadata `is_private` và danh sách liên kết file. Không đưa token vào tài liệu, command history hoặc ảnh chụp màn hình.

### Kết quả cần xác nhận

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| Owner | Snippet thuộc workspace sandbox được chọn ngay từ đầu |
| Privacy | Snippet đặt Private |
| Nội dung | Hai file mẫu không chứa secret |
| Access | Thành viên workspace xem được; account ngoài workspace không được xem snippet private |
| Clone | Clone thành công bằng URL Bitbucket cung cấp |
| Commit | Nội dung sửa được ghi thành revision/commit |
| Push | Push main thành công; không push branch riêng |
| API (nếu thực hành) | GET trả metadata và trạng thái is_private đúng |
| Quy trình | Biết khi nào nên dùng snippet và khi nào cần repository |

### Câu hỏi tự kiểm tra

1. Snippet khác repository ở điểm nào về branch, PR, merge checks và CI/CD?
2. Public snippet có thể được xem bởi người không đăng nhập không?
3. Private snippet thuộc workspace cho phép những ai xem nội dung?
4. Tại sao phải chọn đúng owner trước lần lưu đầu tiên?
5. Vì sao private snippet có thể chưa đủ hẹp nếu workspace có nhiều thành viên?
6. Snippet có hỗ trợ nhiều file và tệp nhị phân không?
7. Vì sao không thể push branch riêng lên snippet?
8. Khi làm việc local trên branch, phải làm gì trước khi push cập nhật snippet?
9. Scope nào dùng để đọc, tạo/cập nhật và xóa snippet qua API token?
10. Nếu secret đã được đưa vào snippet, tại sao chỉ xóa nội dung hiện tại chưa đủ?

### Checklist hoàn thành

- [ ] Tôi phân biệt được Snippet, Repository và Wiki.
- [ ] Tôi biết chọn owner cá nhân hoặc workspace trong Create in.
- [ ] Tôi hiểu public có thể xem ẩn danh, private chỉ thành viên workspace xem được.
- [ ] Tôi biết quyền nhìn thấy và quyền chỉnh sửa là hai việc khác nhau.
- [ ] Tôi biết owner/workspace không thể đổi sau lần lưu đầu tiên.
- [ ] Tôi biết tạo snippet nhiều file, clone, commit và push.
- [ ] Tôi biết snippet không hỗ trợ push branch riêng.
- [ ] Tôi biết dùng comment, watch và lịch sử phiên bản.
- [ ] Tôi hiểu các scope API đọc, ghi và xóa snippet.
- [ ] Tôi biết không lưu secret hoặc dữ liệu nhạy cảm trong snippet, kể cả Private.
- [ ] Tôi biết cân nhắc repository private nếu cần ACL hẹp, PR, branch và CI/CD.

## Tài liệu tham khảo chính thức

- [Atlassian Support — Snippets overview](https://support.atlassian.com/bitbucket-cloud/docs/snippets-overview/): cách tạo snippet, owner, public/private, clone và giới hạn push branch.
- [Atlassian Developer — Bitbucket Cloud REST API: Snippets](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-snippets/): endpoint tạo, đọc, cập nhật, xóa, bình luận, revision, watcher và trường is_private.
- [Atlassian Support — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): quyền Read/Write/Delete dành cho Snippets và các scope tương ứng.
- [Atlassian Developer — Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/): phạm vi đọc và ghi Snippets của ứng dụng.
- [Atlassian Support — Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/): Access controls, two-step verification, IP allowlist và workspace privacy enforcement.
- [Atlassian Support — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): quản lý thành viên workspace và phạm vi truy cập.
- [Atlassian Support — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): so sánh mô hình quyền repository với cách chia sẻ snippet.

> **Ghi nhớ:** Snippet là cách chia sẻ đoạn mã/tệp nhỏ có lịch sử phiên bản Git. Public cho phép mọi người xem; Private chỉ cho thành viên workspace xem. Hãy chọn đúng owner trước khi tạo, kiểm tra phạm vi người xem, không lưu secret và dùng repository khi cần quyền chi tiết cùng workflow branch/PR/CI.
