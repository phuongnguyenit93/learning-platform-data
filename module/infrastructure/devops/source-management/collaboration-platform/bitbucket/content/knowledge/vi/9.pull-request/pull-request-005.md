# Cấu hình mô tả mặc định cho pull request

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, một **pull request (PR)** đưa các thay đổi trên branch nguồn đến branch đích để đồng đội xem xét trước khi merge. Mô tả PR chất lượng giúp reviewer biết **vì sao thay đổi**, **phạm vi ảnh hưởng**, **cách kiểm thử** và **điều kiện triển khai**. Nếu mỗi tác giả viết mô tả theo cách khác nhau, thông tin quan trọng như test, ảnh minh họa, liên kết công việc hoặc tác động đến bảo mật dễ bị bỏ sót.

Bitbucket Cloud hỗ trợ thiết lập **mô tả mặc định** để điền sẵn nội dung khi tạo PR. Đây là một phần của workflow cộng tác qua workspace, repository Git, branch, code review và merge checks; nội dung mô tả cũng giúp reviewer hiểu kết quả Bitbucket Pipelines, webhook hoặc runner khi thay đổi có liên quan.

Sau bài học thuộc chương **Pull request**, bạn sẽ:

- Hiểu mô tả PR mặc định hoạt động như thế nào và khác gì với title, commit message, reviewer hay merge checks.
- Cấu hình **Default description** trong Repository settings bằng tài khoản có quyền quản trị.
- Tạo tệp Markdown `.bitbucket/pull_request_template.md` trong Git để quản lý template theo branch.
- Thiết kế template có hướng dẫn rõ ràng về mục tiêu, thay đổi, kiểm thử, rủi ro và cách rollback.
- Biết cách sử dụng biến `{{commit_messages}}` ở cấu hình repository và hiểu giới hạn với template tệp.
- Kiểm tra kết quả trên PR thử nghiệm, xử lý các tình huống mô tả không được điền như mong đợi.
- Phối hợp template với quyền repository, default reviewers, merge checks và CI mà không nhầm lẫn chức năng của chúng.

> **Phạm vi:** Bài dùng **Bitbucket Cloud** tại https://bitbucket.org. Cách đặt tên và vị trí menu có thể đổi theo giao diện Atlassian. **Bitbucket Data Center** có cơ chế cấu hình template ở cấp project/repository khác; không áp dụng nguyên xi đường dẫn của Data Center cho Cloud.

## 2. Mô tả mặc định là gì và xuất hiện khi nào?

Khi bạn tạo PR, Bitbucket hiển thị form có **Source repository/branch**, **Destination repository/branch**, **Title**, **Description** và các tùy chọn reviewer. Phần **Description** giải thích bối cảnh review và có thể sử dụng Markdown, liên kết, ảnh chụp màn hình, checklist. **Mô tả mặc định** là đoạn văn bản được Bitbucket điền sẵn trong trường này để tác giả hoàn thiện.

Nếu **không cấu hình template**, hành vi mặc định được Atlassian mô tả như sau:

- PR có **một commit**: Description thường trống.
- PR có **nhiều commit**: Description tự điền danh sách tổng hợp các commit message liên quan.
- Tác giả có thể sửa mô tả trong form tạo PR và sửa lại sau khi PR đã được tạo.

Nếu repository sử dụng template, phần điền sẵn sẽ phản ánh cách cấu hình tương ứng. Người tạo PR vẫn phải cập nhật các chỗ giữ chỗ, xóa nội dung không áp dụng và bổ sung thông tin thay đổi cụ thể.

| Thành phần | Mục đích | Có bị thay thế khi đặt mô tả mặc định không? |
| --- | --- | --- |
| **PR title** | Tên ngắn gọn của thay đổi | Không; title được đặt và chỉnh riêng. |
| **Default description** | Khung thông tin cần tác giả hoàn thiện | Có thể được điền vào form Description khi tạo PR. |
| **Commit messages** | Lịch sử và nội dung commit | Vẫn tồn tại trong tab Commits; có thể đưa vào Description theo cơ chế tương ứng. |
| **Default reviewers** | Tự thêm người review được cấu hình | Không; là tính năng riêng của repository. |
| **Merge checks** | Kiểm tra điều kiện để merge | Không; template không tự trở thành điều kiện bắt buộc. |
| **Pipelines / build status** | Chạy test và cung cấp trạng thái CI | Không; nội dung template không tự chạy Pipelines. |

**Điểm quan trọng:** Mô tả mặc định là **lời nhắc và cấu trúc hỗ trợ review**, không phải một cơ chế cấp quyền, chặn merge, tạo approval hay bảo đảm thông tin đã được kiểm chứng. Tác giả cần hoàn thiện; reviewer và hệ thống CI cần kiểm tra độc lập.

## 3. Hai cách cấu hình trong Bitbucket Cloud

Bitbucket Cloud cung cấp hai cơ chế chính:

| Phương pháp | Nơi lưu | Người thường thực hiện | Khi phù hợp |
| --- | --- | --- | --- |
| **Default description** trong Repository settings | Cấu hình của repository trên Bitbucket | Repository admin hoặc người có quyền quản trị tương ứng | Muốn áp dụng mẫu văn bản mặc định khi tạo PR của repository, không cần commit thêm tệp. |
| **Tệp `.bitbucket/pull_request_template.md`** | Tệp Markdown được commit vào Git | Người có quyền thay đổi branch và thông qua quy trình review | Muốn quản lý template như mã nguồn, review bằng PR và có thể thay đổi template theo source branch. |

Với template dạng tệp, tài liệu Atlassian xác nhận **source branch** quyết định nội dung được lấy. Khi source branch không có tệp template, Bitbucket dùng mô tả mặc định tương ứng; nếu source và destination đều có tệp, bản **ở source** được dùng.

Nếu repository đồng thời có **Default description** trong settings và **tệp template**, đừng giả định Bitbucket sẽ tự ghép hai mẫu. Tài liệu về hai cơ chế không mô tả đầy đủ thứ tự ưu tiên trong mọi biến thể giao diện. **Chọn một nguồn chuẩn** cho nhóm; nếu cần vận hành đồng thời, kiểm thử trên PR nháp ở repository thử nghiệm và ghi nhận kết quả trước khi triển khai rộng.

## 4. Cách A — Cấu hình Default description trong Repository settings

### 4.1. Điều kiện chuẩn bị

Cần có quyền **Admin** hoặc quyền quản lý thiết lập trên repository đích. Thành viên chỉ có Read/Write có thể viết và sửa mô tả PR khi được phép tạo PR, nhưng thường **không** thể thay đổi cấu hình Default description cho cả repository.

Trước khi cấu hình, thống nhất trong nhóm về các mục bắt buộc nên được nhắc đến (mục tiêu, kiểm thử, tác động, rủi ro, rollback). Nếu có quy định bảo mật, tuyệt đối không yêu cầu người dùng chèn secret, token, mật khẩu, dữ liệu khách hàng hoặc nội dung log chứa thông tin nhạy cảm.

### 4.2. Thao tác trên giao diện

1. Đăng nhập đúng Atlassian account và mở workspace/repository cần cấu hình, ví dụ `nhom-san-pham/api-service`.
2. Trong thanh bên của repository, chọn **More actions (… ) → Settings** hoặc **Repository settings** (tùy giao diện).
3. Tìm nhóm thiết lập **Pull requests** và mở **Default description**.
4. Nhập mẫu mô tả bằng Markdown. Bắt đầu bằng những phần ngắn, rõ ràng để tác giả không phải xóa quá nhiều.
5. Nếu muốn kèm lịch sử commit, đặt biến **`{{commit_messages}}`** tại vị trí cần liệt kê commit message.
6. Chọn **Save** nếu giao diện yêu cầu, kiểm tra nội dung đã được lưu.
7. Tạo một PR thử nghiệm từ branch phù hợp để xác nhận mô tả được điền sẵn. Xóa hoặc decline PR thử nghiệm theo quy trình nếu không cần lưu.

Theo tài liệu Atlassian, biến `{{commit_messages}}` được thay bằng **danh sách không thứ tự** gồm commit messages khi tạo PR. Không tự diễn giải các cú pháp như `{{author}}`, `{{branch}}` hoặc điều kiện template tùy ý là tính năng được hỗ trợ. Nếu cần dữ liệu khác, tác giả điền thủ công hoặc dùng công cụ automation đã được tổ chức phê duyệt.

### 4.3. Mẫu đề xuất cho repository settings

Nội dung dưới đây là **Markdown để dán vào trường Default description** (không phải tệp cấu hình trong repo đang làm bài):

```markdown
## Mục đích
<!-- Vấn đề được giải quyết, liên kết ticket hoặc yêu cầu nghiệp vụ -->

## Những thay đổi chính
- 

## Cách kiểm thử
- [ ] Đã chạy kiểm thử liên quan.
- [ ] Đã kiểm tra trường hợp lỗi/biên.
- [ ] Đã xem kết quả Bitbucket Pipelines (nếu có).

## Tác động và rủi ro
<!-- API, database, cấu hình, bảo mật, tương thích ngược? -->

## Cách triển khai / rollback
<!-- Điền nếu thay đổi ảnh hưởng đến release hoặc vận hành -->

## Bằng chứng
<!-- Ảnh chụp đã che dữ liệu nhạy cảm, log đã xử lý, tài liệu -->

## Commit trong PR
{{commit_messages}}
```

Với PR nhỏ, người viết có thể ghi **“Không áp dụng”** cho rollback hoặc ảnh chụp, nhưng không nên để nguyên tất cả placeholder. Với PR thay đổi webhook, runner, pipeline hoặc secret handling, phần tác động và cách rollback cần mô tả rõ cấu hình và phương án khôi phục **mà không tiết lộ bí mật**.

## 5. Cách B — Quản lý template bằng tệp Markdown trong repository

Đây là lựa chọn tốt khi nhóm muốn **version control** template, review việc thay đổi hướng dẫn và có thể dùng các mẫu khác nhau giữa các nhánh đang phát triển.

### 5.1. Đúng tên và đúng vị trí tệp

Theo hướng dẫn Bitbucket Cloud, đường dẫn chính xác tính từ **gốc repository** là:

```text
.bitbucket/
└── pull_request_template.md
```

Tên tệp viết thường, có dấu gạch dưới và đuôi `.md`. Những tên như `PULL_REQUEST_TEMPLATE.md` ở thư mục gốc, `.github/pull_request_template.md` hoặc `.bitbucket/pull-request-template.md` **không phải** đường dẫn được hướng dẫn cho chức năng này trong Bitbucket Cloud.

### 5.2. Tạo tệp qua Git CLI

Trong bản clone của repository mà bạn có quyền sửa branch, làm việc trên **branch tính năng** rồi mở PR để review thay đổi template. Ví dụ:

```bash
# Trong bản clone Git hợp lệ:
git fetch origin
git switch main
git pull --ff-only origin main

# Làm việc trên branch riêng:
git switch -c docs/pr-description-template

# Tạo thư mục (trong shell có hỗ trợ cú pháp này):
mkdir -p .bitbucket

# Dùng trình soạn thảo của bạn để tạo:
# .bitbucket/pull_request_template.md

git add .bitbucket/pull_request_template.md
git commit -m "docs: add pull request description template"
git push -u origin docs/pr-description-template
```

Lệnh `mkdir -p` là ví dụ trong shell kiểu Bash; trên PowerShell có thể dùng `New-Item -ItemType Directory -Force .bitbucket`. Sau khi push, mở PR để reviewer duyệt nội dung template trước khi merge vào `main`. Không push trực tiếp vào nhánh được bảo vệ và không chỉnh repository khác ngoài phạm vi được giao.

### 5.3. Mẫu cho tệp `.bitbucket/pull_request_template.md`

```markdown
## Bối cảnh
<!-- Vì sao cần thay đổi? Link tới ticket hoặc issue -->

## Tóm tắt thay đổi
- 

## Kiểm thử đã thực hiện
- [ ] Unit test
- [ ] Integration test / kiểm thử thủ công nếu phù hợp
- [ ] Kiểm tra trạng thái CI / Bitbucket Pipelines

## Ảnh hưởng và tương thích
<!-- Có thay đổi public API, dữ liệu, migration, webhook, runner? -->

## Rủi ro và phương án rollback
<!-- Cách phát hiện sự cố và hoàn nguyên an toàn -->

## Ghi chú cho reviewer
<!-- File cần chú ý, quyết định thiết kế và câu hỏi còn mở -->
```

Đây là **mẫu tĩnh**. Theo giải đáp của nhân viên Atlassian về template Markdown, tệp này không có cơ chế được xác nhận để chèn tự động các commit message giống biến `{{commit_messages}}` của **Repository settings**. Đừng sao chép biến đó vào tệp rồi kỳ vọng nó luôn được nội suy; nếu cần lịch sử commit, reviewer có thể xem tab **Commits** hoặc tác giả cập nhật thủ công.

### 5.4. Điểm dễ nhầm: template lấy từ source branch

Giả sử nhánh `main` có template phiên bản A, còn nhánh `feature/payment` có template phiên bản B:

```text
Repository: nhom-san-pham/api-service

main
  .bitbucket/pull_request_template.md  (mẫu A)
           |
           |  tạo branch rồi sửa template
           v
feature/payment
  .bitbucket/pull_request_template.md  (mẫu B)

PR: feature/payment  -->  main
Mẫu được điền: mẫu B từ SOURCE branch
```

Nếu source branch **chưa có tệp** (ví dụ branch cũ tạo trước khi template được thêm vào `main`), template tệp sẽ không được dùng và Bitbucket quay về cơ chế mô tả mặc định áp dụng cho trường hợp đó. Vì vậy sau khi merge một template mới vào `main`, các branch cũ cần cập nhật commit liên quan để có tệp trong source branch nếu muốn dùng cùng mẫu.

**Đừng sửa trực tiếp template trên `main` chỉ để thay đổi mô tả của một PR đang mở.** Mô tả PR đã tạo không nhất thiết tự đồng bộ khi tệp template thay đổi. Khi cần cập nhật nội dung của PR hiện hữu, mở PR và dùng **Edit** để chỉnh trực tiếp.

## 6. Thiết kế template giúp code review hiệu quả

Template là công cụ nhắc người viết cung cấp thông tin, nên ưu tiên **ngắn, đủ kiểm chứng và phù hợp loại repository**. Một mẫu dài hàng trăm dòng hoặc nhiều ô phải điền vô nghĩa sẽ khiến người dùng sao chép/để trống và reviewer khó tìm dữ kiện.

| Mục | Người tạo PR nên trả lời | Reviewer được lợi gì? |
| --- | --- | --- |
| **Mục đích / ticket** | Vấn đề nào được giải quyết, phạm vi yêu cầu? | Xác định thay đổi có đáp ứng mục tiêu hay không. |
| **Tóm tắt thay đổi** | File/hành vi/API nào đổi? | Chọn khu vực cần review kỹ, không phải đoán từ commit messages. |
| **Kiểm thử** | Đã chạy test nào, kết quả gì, đường dẫn build? | Đối chiếu kết quả thực với trạng thái Pipelines. |
| **Tác động/compatibility** | Có migration, thay đổi schema, breaking change, quyền mới? | Phát hiện rủi ro tích hợp và khả năng tương thích. |
| **Rủi ro/rollback** | Nếu deploy lỗi, quay về trạng thái ổn định thế nào? | Đánh giá mức độ an toàn khi merge và phát hành. |
| **Ảnh/tài liệu** | Minh họa UI hoặc tài liệu được phép chia sẻ? | Giảm lượt hỏi lại trong code review. |
| **Ghi chú reviewer** | Quyết định kỹ thuật nào còn tranh luận? | Tập trung câu hỏi và phản hồi có giá trị. |

### 6.1. Mẫu phù hợp với loại thay đổi

Đối với **PR sửa lỗi**, ưu tiên: biểu hiện lỗi, các bước tái hiện, nguyên nhân, test hồi quy, thay đổi hành vi. Đối với **PR cập nhật bảo mật**, ưu tiên: phạm vi ảnh hưởng, quyền được thay đổi, cách xác minh an toàn; không ghi secret hoặc chi tiết khai thác chưa được phép công khai. Đối với **PR hạ tầng/CI**, nêu thay đổi `bitbucket-pipelines.yml`, runner, webhook, biến môi trường, phạm vi triển khai và hướng rollback.

Chỉ hỏi những điều cần cho reviewer: ví dụ PR sửa câu chữ không cần một kế hoạch rollback phức tạp, nhưng PR database migration thì cần phân tích khả năng rollback và mất dữ liệu.

### 6.2. Checklist Markdown và các quy ước trình bày

Trong trường Description và tệp `.md`, bạn có thể viết:

```markdown
## Kiểm thử
- [x] Unit tests
- [ ] Test trên môi trường staging

Liên kết: [Ticket công việc](https://example.invalid/issues/ABC-123)

Ví dụ đường dẫn: `src/payments/service.ts`
```

Thay địa chỉ minh họa bằng hệ thống thực tế của tổ chức. Khi dùng checklist, **dấu tích là thông tin do tác giả cung cấp**; nó không tự chứng minh CI pass hoặc đã có approval. Reviewer vẫn phải đọc trạng thái build, diff và merge checks trong Bitbucket.

### 6.3. Nên làm gì với mô tả có nhiều commit?

Khi repository dùng **Default description** trong Settings, thêm `{{commit_messages}}` nếu nhóm thật sự cần liệt kê commit. Nếu commit messages không đầy đủ ý nghĩa, đừng dùng chúng thay cho **Mục đích** và **Tóm tắt**.

Với template từ **tệp Git**, hãy giữ mẫu mô tả tĩnh và yêu cầu tác giả tự thêm những commit đặc biệt cần chú ý. Hiện các hướng dẫn chính thức không xác nhận biến template tổng quát có khả năng dựng thông tin PR tùy ý trong tệp.

## 7. Kiểm tra cấu hình trước khi áp dụng cho nhóm

Thực hiện trên **repository thử nghiệm hoặc branch được phép**, tránh tạo PR gây nhiễu trong repository sản xuất nếu nhóm chưa đồng ý:

1. Chọn một trong hai cơ chế **Repository settings** hoặc **tệp Markdown** làm nguồn mẫu.
2. Với cách Settings, lưu mẫu và kiểm tra biến `{{commit_messages}}` bằng PR có nhiều commit nếu cần.
3. Với cách tệp, xác nhận đường dẫn `.bitbucket/pull_request_template.md` **tồn tại trong source branch** của PR dự định tạo.
4. Chuẩn bị branch tính năng với một thay đổi nhỏ, kiểm tra source/destination, mở form **Create pull request**.
5. Xác nhận trường **Description** có đúng tiêu đề và mục theo thiết kế, đúng mẫu tương ứng với source branch. Điền giá trị còn trống.
6. Kiểm tra **Markdown preview** (nếu có), các liên kết, checklist và ảnh minh họa; bảo đảm không lộ thông tin nhạy cảm.
7. Nếu cần kiểm tra vòng đời thực tế, tạo PR thử nghiệm theo quy định, rồi chỉnh sửa mô tả bằng **Edit**. Cuối cùng decline/xóa branch thử nghiệm khi được phép.
8. Nhờ một reviewer đọc mẫu: nội dung nào thừa, mục nào thiếu và thời gian hoàn thiện có hợp lý không?

**Kết quả mong đợi:** Một PR mới tự hiển thị khung mô tả phù hợp; tác giả dễ điền đầy đủ; reviewer có dữ kiện để đối chiếu code, kết quả Pipelines, yêu cầu nghiệp vụ và các merge checks.

> **Lưu ý:** Thêm template không hồi tố và không tự chỉnh mô tả của các PR đã tạo. Việc thay đổi template cần được thông báo cho nhóm nếu nó ảnh hưởng quy trình review.

## 8. Kết hợp với phân quyền, review và bảo mật

Mô tả PR mặc định tác động đến **chất lượng trao đổi**, còn các cơ chế khác phụ trách **quyền và điều kiện thực thi**:

| Cơ chế | Chức năng chính | Phân biệt với mô tả mặc định |
| --- | --- | --- |
| **Repository permissions** | Ai được Read/Write/Admin với repo private. | Có thể xem PR hoặc sửa settings tùy quyền; văn bản template không cấp quyền. |
| **Branch restrictions** | Ai được push trực tiếp hoặc merge vào nhánh nhất định. | Tạo mẫu không mở quyền push `main` hay merge PR. |
| **Default reviewers** | Tự chọn người review khi tạo PR. | Cấu hình riêng; viết tên reviewer trong Description không thay thế thiết lập này. |
| **Merge checks** | Điều kiện review, build, tác vụ PR trước merge. | Tích một checklist trong Description không thay thế build/approval thực tế. |
| **Bitbucket Pipelines** | Thực thi build/test/deploy. | Trường “đã kiểm thử” để tác giả giải thích, không tự chạy pipeline. |
| **Webhook / runner** | Gọi hệ thống bên ngoài hoặc chạy job trên hạ tầng thích hợp. | Template chỉ giúp nêu tác động và bảo vệ bí mật, không tạo webhook/runner. |

Nếu tổ chức muốn **bắt buộc** mọi PR có các mục Description nhất định, template tự thân **không thực thi được**. Có thể đánh giá merge checks có thể cấu hình, custom merge checks hoặc quy trình review tự động phù hợp với khả năng của gói dịch vụ; cần kiểm tra giới hạn thực tế trước khi cam kết. Không kết luận “đã điền checklist” tương đương “PR đủ điều kiện merge”.

## 9. Xử lý sự cố phổ biến

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không thấy mục **Default description** trong Repository settings | Tài khoản không có quyền quản trị, đang ở nhầm repo hoặc giao diện thay đổi. | Xác nhận repo và vai trò Admin, mở menu **… → Settings**; nhờ admin kiểm tra. |
| Mô tả PR vẫn là danh sách commit cũ | Chưa lưu mẫu, cấu hình ở repo khác, source branch không có template hoặc cơ chế áp dụng khác dự kiến. | Kiểm tra Settings, đường dẫn tệp, source/destination và thử một PR mới. |
| Tệp đã commit trên `main` nhưng PR từ branch cũ không nhận mẫu | Tệp template **phụ thuộc source branch**; branch cũ chưa có tệp. | Xem cây tệp trên source branch, cập nhật branch theo quy trình rồi mở lại form PR. |
| Source và destination có hai template khác nhau | Bitbucket ưu tiên template tệp trong **source branch** theo tài liệu. | Mở `.bitbucket/pull_request_template.md` ở source branch và đối chiếu nội dung. |
| Biến `{{commit_messages}}` hiện nguyên văn trong template tệp | Biến được xác nhận ở Default description trong Settings, không được tài liệu xác nhận cho tệp Markdown. | Chuyển phần liệt kê commit sang Settings hoặc dùng tab Commits/điền thủ công. |
| PR hiện hữu không đổi khi admin sửa template | Template chỉ giúp **điền sẵn lúc tạo PR**. | Mở PR hiện tại, chọn **Edit**, cập nhật mô tả theo mẫu mới. |
| Mẫu bị trùng phần hoặc nội dung không đúng khi có cả hai cơ chế | Hai cách cấu hình cùng hiện diện, thứ tự áp dụng chưa được tài liệu mô tả đầy đủ. | Chọn một nguồn chuẩn, thử trên PR riêng và bỏ cấu hình không dùng. |
| Checkbox được tích nhưng merge vẫn bị chặn | Merge checks yêu cầu approval, build hoặc giải quyết task khác. | Xem trạng thái merge checks, reviewer và Bitbucket Pipelines của PR. |
| PR không có mặc định reviewers | Default reviewers là chức năng khác với Description. | Kiểm tra **Repository settings → Default reviewers** và quyền truy cập reviewer. |
| Nội dung Markdown hiển thị không đúng | Sai cú pháp Markdown, dấu xuống dòng, liên kết hoặc ảnh không truy cập được. | Xem Preview, điều chỉnh heading/list/code fence, thử trên PR mẫu. |

Khi nhờ hỗ trợ, cung cấp workspace, repository, source branch, destination branch, đường dẫn template hoặc mục settings, kết quả form mới và ảnh chụp **đã che dữ liệu nhạy cảm**. Không gửi access token, SSH private key, cookie, thông tin cá nhân hoặc secret của CI.

## 10. Bài thực hành có hướng dẫn

**Bối cảnh:** Nhóm backend quản lý repository private `nhom-san-pham/api-service`. Các PR gần đây thiếu cách kiểm thử và tác động khi đổi API. Quản trị viên muốn một mẫu mô tả chung để reviewer dễ nắm bối cảnh.

### Phương án A — Cấu hình qua Settings

1. Quản trị viên mở **Repository settings → Default description**.
2. Dán mẫu gồm các mục **Mục đích, Tóm tắt, Kiểm thử, Ảnh hưởng, Rollback**.
3. Thêm `{{commit_messages}}` nếu nhóm cần giữ danh sách commit.
4. Lưu lại và mở form PR thử nghiệm từ `feature/auth-validation` vào `main`.
5. Kiểm tra mô tả hiển thị đúng, tác giả điền đủ mục, reviewer xác nhận có thể đọc và hiểu.

### Phương án B — Cấu hình qua Git

1. Trên branch `docs/pr-description-template`, tạo `.bitbucket/pull_request_template.md` với mẫu mục tương tự.
2. Commit và mở PR để nhóm review chính tệp template.
3. Merge thay đổi theo branch restrictions và merge checks đang áp dụng.
4. Tạo source branch **đã có tệp template** (ví dụ branch mới xuất phát từ `main` sau merge), rồi mở form PR thử nghiệm.
5. Xác minh mô tả được điền theo template của source branch. Nếu cần thay đổi mẫu riêng ở branch đó, sửa tệp và thử lại.

Không cần thực hiện cả hai phương án trên cùng repository trong bài thực hành. Nếu cố ý thực hiện cả hai để nghiên cứu, phải ghi kết quả thực tế và thống nhất nguồn mẫu được ưu tiên.

### Biên bản kết quả

| Điều kiểm tra | Kết quả cần ghi |
| --- | --- |
| Repository và tài khoản | Repo thử nghiệm, quyền tài khoản |
| Nguồn template | Repository settings **hoặc** tệp Markdown |
| Source/destination branch | Tên branch dùng tạo PR |
| Các mục Description xuất hiện | Mục nào đúng, thiếu, trùng hoặc khác bản mẫu |
| Commit messages | Có được chèn theo cơ chế đã chọn không? |
| Mức độ hữu ích | Reviewer có đủ bối cảnh để đánh giá thay đổi không? |
| Rủi ro bảo mật | Có nội dung nhạy cảm, link nội bộ không nên chia sẻ không? |

### Câu hỏi tự kiểm tra

1. Mô tả PR mặc định có thay thế merge checks hoặc default reviewers không?
2. Đường dẫn chính xác của template Markdown trong Bitbucket Cloud là gì?
3. Khi source và destination đều có tệp template, tệp ở nhánh nào được sử dụng?
4. Vì sao branch tạo trước khi thêm tệp template vào `main` có thể không nhận mô tả mới?
5. Biến `{{commit_messages}}` được xác nhận cho cơ chế nào? Có nên dùng nó trong file template không?
6. Tại sao PR đã mở không tự cập nhật Description khi template thay đổi?
7. Đâu là ba nội dung thiết yếu trong mô tả một PR sửa lỗi ảnh hưởng sản xuất?
8. Nếu cần bắt buộc mọi PR phải có CI xanh, bạn phải cấu hình ở đâu?

## 11. Checklist hoàn thành

- [ ] Tôi giải thích được vai trò của Description khi tạo PR và hành vi mặc định khi chưa có mẫu.
- [ ] Tôi phân biệt được **Default description** trong settings và tệp `.bitbucket/pull_request_template.md`.
- [ ] Tôi biết quyền Admin cần thiết khi chỉnh thiết lập repository và quyền Write để đề xuất sửa tệp.
- [ ] Tôi biết viết template Markdown ngắn, đủ thông tin cho reviewer.
- [ ] Tôi hiểu cơ chế lấy template **theo source branch**.
- [ ] Tôi biết sử dụng `{{commit_messages}}` trong Default description và giới hạn của tệp template.
- [ ] Tôi biết kiểm tra trường Description trên PR mới, sửa PR hiện hữu và xử lý các lỗi phổ biến.
- [ ] Tôi hiểu template không thay thế quyền repository, default reviewers, Pipelines hay merge checks.
- [ ] Tôi không đưa secret, dữ liệu nhạy cảm hoặc log chưa làm sạch vào mô tả PR.

Khi mẫu mô tả PR được thiết kế và kiểm thử hợp lý, thành viên nhóm có thể cung cấp bối cảnh review nhất quán; quá trình code review, merge checks và Bitbucket Pipelines cũng dễ được đối chiếu trước khi thay đổi mã đi vào nhánh phát hành.

## Tài liệu tham khảo chính thức

- [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Pull Request templates in Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/pull-request-templates-in-bitbucket-cloud/)
- [Understanding the Default Pull Request Title, Description and Merge Commit Message — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/understanding-the-default-pull-request-title-description-and-merge-commit-message/)
- [Create a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/)
- [Review code in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Save time with default pull request descriptions — Atlassian](https://www.atlassian.com/blog/bitbucket/save-time-with-default-pull-request-descriptions)
- [Where is the documentation for the pull request template syntax? — Atlassian Community, câu trả lời của Bitbucket Cloud Support](https://community.atlassian.com/forums/discussion/3000899/where-is-the-documentation-for-the-pull-request-template-syntax)
