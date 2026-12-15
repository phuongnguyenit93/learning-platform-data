# Tạo, sửa và commit tệp qua giao diện web

## Mục tiêu và bối cảnh

Trong chương **Duyệt và sửa mã** của mô-đun **COLLABORATION_BITBUCKET**, việc thay đổi mã nguồn thường diễn ra qua Git trên máy cá nhân, sau đó đưa lên Bitbucket Cloud để review và tích hợp. Tuy nhiên, đôi khi nhóm chỉ cần chỉnh một dòng tài liệu, sửa hướng dẫn chạy ứng dụng, thêm tệp Markdown hoặc xử lý một thay đổi nhỏ. Bitbucket Cloud có **trình chỉnh sửa trực tiếp trên website**, cho phép tạo, sửa và commit tệp mà không cần clone repository về máy.

Bài này hướng dẫn quy trình trong hệ thống cộng tác có **workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và phát hành**. Sau bài học, bạn có thể:

1. Mở đúng repository và branch trên trang **Source**, phân biệt nội dung đang xem với nội dung được phép ghi.
2. Tạo tệp văn bản mới qua **Add file**, chỉnh sửa tệp hiện có qua **Edit** và xem **View diff**.
3. Viết commit message rõ ý nghĩa, xác nhận commit đã xuất hiện trên đúng branch và trong lịch sử Git.
4. Chọn quy trình **branch → commit → pull request → review** thay vì ghi thẳng vào nhánh bảo vệ.
5. Nhận biết giới hạn của trình sửa web, tác động tới Pipelines/webhooks và lỗi thường gặp do quyền truy cập hoặc branch restrictions.

> **Phạm vi:** Hướng dẫn áp dụng cho **Bitbucket Cloud** tại https://bitbucket.org. Giao diện có thể thay đổi tên/vị trí nút theo thời điểm, quyền tài khoản hoặc trạng thái repository. Các ví dụ `team-platform/docs-demo` và tên người dùng đều giả lập. Chỉ thực hành tạo commit trên repository thử nghiệm mà bạn được phép sửa.

## 1. Hiểu thao tác sửa tệp trên web

### 1.1. Source, branch, file và commit

Bitbucket hiển thị nội dung repository theo một **branch** hoặc commit cụ thể. Ví dụ khi xem `Source` trên branch `main`, bạn đang nhìn trạng thái tệp ở commit hiện hành của `main`. Nếu đổi lựa chọn branch sang `docs/web-edit-practice`, cùng tên tệp có thể có nội dung khác.

| Thành phần trên giao diện | Tác dụng | Điều cần kiểm tra |
| --- | --- | --- |
| **Workspace / repository** | Xác định kho mã đang thao tác | Đúng nhóm và repository, không phải fork hoặc kho sản xuất nhầm |
| **Source** | Xem cây thư mục và nội dung tệp | Đúng đường dẫn tệp và branch |
| **Branch selector** | Chọn nhánh để xem/sửa | Ưu tiên nhánh làm việc, không sửa `main` trực tiếp |
| **Add file** | Tạo một tệp mới trong repository | Tên file/đường dẫn, nội dung, branch đích |
| **Edit** | Mở trình soạn thảo cho tệp hiện có | Đang sửa phiên bản mong muốn |
| **View diff** | So sánh nội dung mới với phiên bản đang lưu | Kiểm tra từng dòng thêm/bớt |
| **Commit** | Lưu thay đổi thành một commit Git trên Bitbucket | Commit message, nơi lưu, tùy chọn PR |
| **Commits / History** | Xem lịch sử và commit vừa tạo | Commit mới xuất hiện trên đúng branch |
| **Pull requests** | Đề nghị hợp nhất thay đổi sau review | Source/destination, reviewer, kiểm tra build |

**Commit trên web khác commit local:** Khi dùng trình soạn thảo của Bitbucket và xác nhận `Commit`, thay đổi được ghi vào repository trên Bitbucket ngay theo luồng đã chọn. Bạn **không cần chạy `git add`, `git commit` hoặc `git push`** trên laptop. Nếu đã có bản clone local, bản clone **không tự nhận** commit mới; bạn vẫn cần fetch/pull thích hợp trước khi làm tiếp.

~~~mermaid
flowchart LR
    A["Source trên Bitbucket<br/>chọn đúng branch"] --> B["Add file hoặc Edit"]
    B --> C["View diff<br/>kiểm tra thay đổi"]
    C --> D["Commit changes"]
    D --> E["Commit trên branch<br/>trong Bitbucket"]
    E --> F["Pull request / review"]
    F --> G["Merge sau khi đạt điều kiện"]
~~~

### 1.2. Quyền nào cần có?

Bạn phải phân biệt **có thể mở trình soạn thảo** với **có thể ghi commit vào repository gốc**.

| Tình huống | Kết quả dự kiến |
| --- | --- |
| Có quyền **Write** trên repository và được phép ghi vào branch đã chọn | Có thể lưu commit trực tiếp lên branch được phép; tùy luồng có thể chọn tạo pull request |
| Có quyền **Read** nhưng không có Write | Nút `Edit` có thể vẫn hiện; Bitbucket có thể đề nghị tạo fork, commit vào fork rồi mở PR trở lại repo gốc **nếu cơ chế fork khả dụng** |
| Repository hoặc workspace không cho fork / người dùng không thể tạo fork phù hợp | Không thể mặc định dùng luồng “Edit với Read” để đóng góp; cần người quản trị cấp quy trình hợp lệ |
| Có **Write** nhưng branch bị hạn chế (ví dụ `main`) | Commit trực tiếp có thể bị từ chối; hãy tạo branch được phép và mở PR |
| Không có quyền đọc repository private | Không thể xem/sửa nội dung repo đó |
| Chỉ có quyền **Read** vào repository public | Đọc được source, nhưng không đồng nghĩa được commit vào nhánh của repo gốc |

Tài liệu Atlassian giải thích rằng người chỉ có quyền Read có thể thấy `Edit`; khi commit, sản phẩm có thể dùng luồng **fork + pull request** thay vì ghi vào repository gốc. Tuy nhiên, từ **01/07/2026**, Bitbucket Cloud không còn hỗ trợ tạo **fork mới ở workspace khác**; fork mới phải nằm trong workspace chứa repository cha và chịu ràng buộc quyền tạo repository/chính sách forking. Do đó bài thực hành dưới đây sử dụng tài khoản được cấp **Write** trên repository thử nghiệm và branch riêng.

**Nguyên tắc:** Bài học về sửa web không thay thế quy trình phân quyền. Việc tạo commit được cho phép vẫn phải tôn trọng branch restrictions, review và merge checks của nhóm.

## 2. Chuẩn bị repository và nhánh thực hành

### 2.1. Điều kiện đầu vào

Chuẩn bị một repository Git **riêng cho thực hành**, ví dụ:

~~~text
Workspace: team-platform
Project:   LEARNING
Repository: docs-demo
Visibility: Private
Default branch: main  (chỉ là ví dụ, repo thực có thể dùng tên khác)
Account:   tài khoản Atlassian có quyền Write trên docs-demo
~~~

Repository nên có ít nhất một tệp đã commit, ví dụ `README.md`. Một số luồng `Add file` trong giao diện chỉ hiển thị sau khi repository có ít nhất một file/commit; nếu repo hoàn toàn trống, hãy chọn cách khởi tạo README khi tạo repository hoặc làm theo hướng dẫn khởi tạo repository trước khi mở `Source`.

Kiểm tra trước khi thao tác:

1. Đăng nhập Bitbucket Cloud bằng đúng Atlassian account của bạn.
2. Chọn workspace và mở repository thực hành.
3. Ở sidebar repository, chọn **Source**.
4. Kiểm tra tên workspace, repository và **branch hiện hành**; đừng suy đoán tên nhánh mặc định luôn là `main`.
5. Đảm bảo bạn có thể mở tệp `README.md` hoặc một tệp văn bản khác.

### 2.2. Tạo branch mới bằng giao diện web

Nếu nhóm yêu cầu review, nên tạo branch **trước** khi thay đổi tệp:

1. Trên repository, chọn **Create → Branch** (có thể nằm trong menu **This repository**).
2. Chọn **Branch type** nếu repository có branching model.
3. Đặt tên ngắn gọn, ví dụ `docs/web-editor-practice`.
4. Kiểm tra nhánh gốc mà branch mới được tạo từ đó; chọn nhánh đang ổn định theo quy định nhóm.
5. Chọn **Create**.
6. Quay lại **Source**, chọn `docs/web-editor-practice` trong bộ chọn branch nếu chưa được chọn.
7. Kiểm tra tên branch hiển thị **ngay trước khi** chọn Add file hoặc Edit.

Tên branch nên dùng chữ, số, dấu `-`, `_`, `/` và `.` theo quy ước của nhóm; hạn chế ký tự gây nhầm lẫn. Nếu có branch restrictions chặn thao tác tạo/ghi trên một nhánh, nhờ owner xác định nhánh được phép dùng.

~~~text
main (nhánh gốc, được bảo vệ)
 |
 +-- docs/web-editor-practice (nhánh thực hành)
       |
       +-- commit: docs: add editing practice note
       +-- commit: docs: clarify web editing steps
       |
       +-- pull request → main
~~~

Nhánh mới không tự thay đổi `main`. Tệp được tạo hoặc sửa trên branch thực hành chỉ xuất hiện trên nhánh đó cho đến khi thay đổi được hợp nhất.

## 3. Tạo tệp mới trực tiếp trên trang Source

### 3.1. Các bước trên web

Atlassian hướng dẫn thêm tệp mới từ **Source → More actions (…) → Add file**:

1. Mở đúng repository → **Source**.
2. Chọn branch `docs/web-editor-practice` trong bộ chọn branch.
3. Tìm **More actions (…)** hoặc menu thao tác tại trang Source và chọn **Add file**.
4. Ở màn hình tạo tệp, xác nhận trường **Branch with new file** hoặc nhánh đích đang là `docs/web-editor-practice`. Nếu là `main`, quay lại chọn đúng branch.
5. Nhập tên tệp mới `WEB_EDITING_LAB.md`. Kiểm tra không trùng với tệp đã có.
6. Trong vùng soạn thảo, nhập nội dung Markdown minh họa bên dưới.
7. Chọn **Syntax mode** tương ứng (Markdown nếu có) để dễ đọc; điều này điều chỉnh cách hiển thị cú pháp, không tự chuyển đổi nội dung.
8. Dùng **View diff/preview** nếu giao diện cung cấp để kiểm tra tệp sẽ được thêm.
9. Chọn **Commit**; khi hộp thoại **Commit changes** xuất hiện, nhập thông điệp rõ ràng và chọn **Commit** lần nữa.
10. Chờ chuyển về chi tiết commit hoặc Source; xác minh tên tệp có trong cây tệp của branch mới.

Nội dung mẫu để dán vào tệp:

~~~markdown
# Thực hành sửa tệp qua Bitbucket Cloud

## Mục đích
Ghi nhận một thay đổi tài liệu nhỏ qua giao diện Source.

## Quy trình
1. Chọn đúng branch.
2. Kiểm tra nội dung trước khi commit.
3. Mở pull request để được review.
~~~

Gợi ý commit message:

~~~text
docs: add web editing practice note
~~~

**Lưu ý:** Nếu bạn đang xem một thư mục con, chú ý **đường dẫn file** nơi tệp sẽ được lưu. Tên có dấu `/` trong một số trường có thể thể hiện đường dẫn thư mục; với bài thực hành ban đầu, tạo tệp ở thư mục gốc để kiểm tra dễ dàng. Không vô tình tạo file `WEB_EDITING_LAB.md` ở một project/repository khác chỉ vì các tab trình duyệt có tên gần giống nhau.

### 3.2. Một commit mới có những gì?

Git commit ghi lại một thay đổi có thể tham chiếu bằng **commit hash**. Sau khi tạo tệp qua web:

- Branch `docs/web-editor-practice` có thêm một commit với thông điệp trên.
- Lịch sử `Commits` hoặc `History` cho biết commit và nội dung thay đổi.
- Tệp `WEB_EDITING_LAB.md` xuất hiện ở Source khi xem đúng branch.
- Branch `main` vẫn giữ nguyên cho đến khi có merge.
- Nếu có build được cấu hình chạy theo branch/push, Bitbucket Pipelines hoặc webhook **có thể được kích hoạt** do commit mới. Tác động thực tế phụ thuộc trigger/filter của repository.

Đừng nhầm **nội dung đang soạn nhưng chưa commit** với **thay đổi đã lưu trên Git**. Việc chuyển trang hoặc đóng trình duyệt trước khi xác nhận commit có thể làm mất phần chỉnh sửa chưa được lưu.

## 4. Sửa tệp đã tồn tại bằng trình soạn thảo web

### 4.1. Mở đúng tệp và nhánh

1. Vào **Source** của repository và chọn branch `docs/web-editor-practice`.
2. Chọn tệp `WEB_EDITING_LAB.md` trong cây file. Nếu có nhiều file, dùng **Filter files** để tìm.
3. Nhấn **Edit** trên màn hình xem nội dung.
4. Quan sát các tùy chọn editor: **Syntax mode**, **Indent mode**, **Indent size** (khi dùng Spaces) và **Line wrap**.
5. Thay đổi nội dung tệp. Chỉ sửa phần liên quan đến nhiệm vụ; tránh đổi định dạng toàn bộ tệp vì sẽ gây diff khó review.

Ví dụ sửa mục **Quy trình** từ:

~~~markdown
## Quy trình
1. Chọn đúng branch.
2. Kiểm tra nội dung trước khi commit.
3. Mở pull request để được review.
~~~

thành:

~~~markdown
## Quy trình
1. Chọn đúng repository và branch thực hành.
2. Xem diff trước khi xác nhận commit.
3. Viết commit message mô tả mục đích thay đổi.
4. Mở pull request và mời reviewer phù hợp.
~~~

### 4.2. Xem diff trước khi commit

Chọn **View diff** để xem sự khác biệt giữa nội dung đang soạn và phiên bản hiện có trên Bitbucket. Khi muốn quay lại chỉnh sửa, chọn **Edit file**.

Diff thường biểu diễn:

- Dòng bắt đầu bằng `-`: nội dung bị xóa khỏi phiên bản trước.
- Dòng bắt đầu bằng `+`: nội dung được thêm vào.
- Các dòng ngữ cảnh: phần nội dung xung quanh để reviewer hiểu thay đổi.

Ví dụ minh họa:

~~~diff
 ## Quy trình
-1. Chọn đúng branch.
-2. Kiểm tra nội dung trước khi commit.
-3. Mở pull request để được review.
+1. Chọn đúng repository và branch thực hành.
+2. Xem diff trước khi xác nhận commit.
+3. Viết commit message mô tả mục đích thay đổi.
+4. Mở pull request và mời reviewer phù hợp.
~~~

**Bộ câu hỏi khi duyệt diff:**

- Có dòng nào bị xóa hoặc sửa ngoài ý muốn không?
- Markdown, YAML, JSON hay mã nguồn vẫn giữ đúng cú pháp và thụt dòng chứ?
- Có lộ password, token, đường dẫn nội bộ hay dữ liệu khách hàng trong nội dung mới không?
- Thay đổi này nằm trong branch dành cho công việc, đúng repository, đúng file không?
- Với tệp cấu hình `bitbucket-pipelines.yml`, webhook hoặc deployment, thay đổi có làm chạy job/triển khai ngoài dự kiến không?

### 4.3. Commit phần chỉnh sửa

1. Quay lại editor và chọn **Commit**.
2. Kiểm tra hộp thoại **Commit changes**, nhập commit message mô tả thay đổi: `docs: clarify web editing steps`.
3. Nếu hộp thoại cho chọn **Create a pull request for this change**, hãy chọn theo workflow nhóm; nếu nhóm yêu cầu gom nhiều commit trên branch trước khi PR, có thể commit trên branch và tạo PR riêng sau đó.
4. Xác nhận nhánh đích vẫn là `docs/web-editor-practice`; **không mặc định đồng ý** commit trực tiếp vào nhánh protected.
5. Chọn **Commit** để ghi vào Bitbucket.
6. Xem `Commits` hoặc `History` để xác nhận commit mới và kiểm tra lại file trong **Source**.

Thao tác `Commit` trên web có thể xuất hiện **hai lần**: lần đầu mở hộp thoại, lần sau xác nhận ghi. Đừng cho rằng chỉ bấm lần đầu là đã có commit; hãy kiểm chứng bằng lịch sử.

### 4.4. Các tùy chọn của editor có ý nghĩa gì?

| Tùy chọn | Mục đích | Khuyến nghị |
| --- | --- | --- |
| **Syntax mode** | Hiển thị tô màu cú pháp theo ngôn ngữ | Chọn đúng Markdown/YAML/JSON hoặc loại tương ứng; không xem là công cụ xác thực cú pháp |
| **Indent mode: Tabs / Spaces** | Quyết định cách chèn thụt dòng | Tôn trọng chuẩn dự án; YAML và nhiều công cụ yêu cầu spaces |
| **Indent size** | Số khoảng trắng khi indent mode là Spaces | Không đổi tùy tiện giữa file nếu repo có quy ước |
| **Line wrap** | Xuống dòng khi hiển thị | Thay đổi cách nhìn, không tự đồng nghĩa sửa nội dung Git |
| **View diff** | Kiểm tra dòng thay đổi | Luôn xem trước commit, nhất là file cấu hình |
| **History** | Xem các phiên bản trước của file | Dùng kiểm tra commit trước/sau |
| **Edit file** | Quay về editor sau khi xem diff | Sửa lại nếu phát hiện sai |

Không nên dùng editor web để thực hiện một đợt **refactor nhiều tệp, thay đổi binary/LFS, đổi tên hàng loạt hoặc giải quyết merge conflict phức tạp**. Những việc đó thường phù hợp hơn với local Git, IDE, test suite và pull request có nhiều file.

## 5. Tạo pull request sau khi commit trên branch

Sau khi hoàn thành các thay đổi nhỏ trên branch thực hành:

1. Chọn **Create → Pull request** trong repository (hoặc dùng lựa chọn tạo PR ngay trong luồng commit nếu có).
2. Chọn **Source** là `docs/web-editor-practice` của repository thử nghiệm.
3. Chọn **Destination** là `main` hoặc nhánh tích hợp mà nhóm quy định.
4. Nhập tiêu đề, ví dụ `docs: add web editor exercise`.
5. Ghi mô tả nêu mục đích, tệp đổi, cách tự kiểm tra và rủi ro.
6. Chọn reviewer phụ trách; nếu repo có cấu hình default reviewers, xác nhận đúng người.
7. Kiểm tra tab **Diff** và **Commits** để chắc chắn PR chỉ chứa những thay đổi dự định.
8. Chọn **Create pull request** và chờ review/build theo quy định.

Ví dụ nội dung mô tả PR:

~~~markdown
## Mục đích
Thêm hướng dẫn thực hành chỉnh sửa tài liệu qua Source editor.

## Thay đổi
- Tạo WEB_EDITING_LAB.md.
- Làm rõ bước chọn branch, xem diff và viết commit message.

## Kiểm tra
- Đã xem diff của hai commit trên branch docs/web-editor-practice.
- Kiểm tra Markdown hiển thị đúng.

## Rủi ro
Chỉ thay đổi tài liệu thực hành; không sửa mã chạy hoặc cấu hình triển khai.
~~~

PR là **đề nghị hợp nhất thay đổi**, chưa phải là commit lên `main`. Người có quyền phù hợp sẽ review, có thể yêu cầu sửa, rồi merge khi điều kiện được đáp ứng. Nếu reviewer yêu cầu chỉnh, bạn có thể tiếp tục sửa tệp trên cùng branch bằng web editor; commit mới sẽ xuất hiện trong PR đang mở.

### 5.1. Kết hợp branch restrictions và merge checks

Một repository nhóm có thể dùng:

| Kiểm soát | Tác dụng |
| --- | --- |
| **Write restriction** trên `main` | Hạn chế người được push/ghi trực tiếp vào nhánh |
| **Merge via pull request restriction** | Giới hạn ai được merge PR |
| **Default reviewers** | Gợi ý/ngầm phân công người review |
| **Merge checks** | Đề xuất hoặc yêu cầu phê duyệt, build thành công, không còn task |
| **Bitbucket Pipelines / external CI** | Tự chạy kiểm tra khi thay đổi commit/PR theo trigger |

Atlassian phân biệt **recommended merge checks** với khả năng **enforce** trên **Bitbucket Cloud Premium**. Nếu workspace không có Premium, một số kiểm tra chỉ hiển thị cảnh báo mà **không chặn** merge. Để bảo vệ thực tế, nhóm còn cần cấu hình branch restrictions và giới hạn ai được merge.

Không coi việc chỉnh sửa web là ngoại lệ được bỏ qua review. Một commit sửa `bitbucket-pipelines.yml`, tệp IaC hoặc mã ứng dụng qua browser vẫn có thể gây tác động lớn tương tự commit từ local Git.

## 6. Theo dõi commit và kiểm tra kết quả

### 6.1. Kiểm tra hoàn tất trên giao diện

Sau khi bấm `Commit`, hãy xác nhận:

1. Tệp mới/chỉnh sửa xuất hiện trong **Source** khi chọn đúng branch.
2. Tab **Commits** có commit message `docs: add web editing practice note` và `docs: clarify web editing steps` nếu thực hiện hai bước.
3. Khi mở commit, diff khớp nội dung dự kiến.
4. `main` chưa xuất hiện nội dung mới nếu PR chưa merge.
5. PR (nếu tạo) hiển thị đúng source/destination, file changed, reviewer và build status.
6. Không có sự kiện Pipelines/webhook/deployment bất thường phát sinh do thay đổi.

Một commit hash có thể xuất hiện dạng rút gọn, ví dụ `a1b2c3d`. Mỗi commit thật sẽ có mã riêng; **đừng dùng hash ví dụ** trong tài liệu dự án.

### 6.2. Đồng bộ về bản sao local sau khi edit web

Nếu đồng nghiệp đã clone repo trước đó, commit trên web **không được tự tải về**. Trên máy đã có local clone và không có thay đổi chưa lưu, có thể kiểm tra:

~~~bash
# Chạy trong local clone của đúng repository.
git status
git fetch origin
git log --oneline --decorate -5 origin/docs/web-editor-practice
~~~

Nếu cần chuyển local sang branch thực hành để làm tiếp, áp dụng workflow của nhóm; ví dụ khi chưa có branch local trùng tên:

~~~bash
git switch --track origin/docs/web-editor-practice
git status
~~~

Lệnh `git switch --track` có thể thất bại nếu branch local đã tồn tại; trường hợp đó cần cập nhật branch đang có theo quy trình Git phù hợp. **Không chạy `git reset --hard` hoặc `git push --force`** chỉ để “khớp” commit trên web vì có thể mất thay đổi của bản thân/đồng đội.

### 6.3. Kiểm tra commit đã ghi đúng file hay chưa

| Bằng chứng | Thao tác | Điều mong đợi |
| --- | --- | --- |
| File mới | Source → branch thực hành → `WEB_EDITING_LAB.md` | Có tệp với nội dung đã tạo |
| File sau sửa | Mở file trên cùng branch | Có mục Quy trình đã sửa |
| Commit mới | Commits → chọn commit | Thông điệp và diff đúng |
| Không sửa `main` | Source → chọn `main` | Không có thay đổi thực hành trước khi merge |
| PR | Pull requests → PR mới | Hai commit và file thay đổi đúng |
| Build | Tab builds/checks hoặc Pipelines | Không có lỗi ngoài phạm vi; kiểm tra nếu repo có CI |

## 7. Bảo mật và chất lượng khi chỉnh trực tiếp trên web

### 7.1. Nguyên tắc an toàn

- **Không đưa secret vào Git:** mật khẩu, private key, API token, file `.env`, thông tin khách hàng hoặc dữ liệu production. Nếu lộ, cần thu hồi/rotate secret; xóa ở commit sau **không loại bỏ** nội dung khỏi lịch sử Git.
- **Không coi file nhỏ là thay đổi rủi ro thấp:** một dòng trong `bitbucket-pipelines.yml`, Dockerfile, cấu hình runner hoặc mã build có thể ảnh hưởng CI/CD và phát hành.
- **Tránh ghi vào nhánh bảo vệ:** tạo branch, xem diff và dùng PR. Việc bạn có thể bấm Commit không tự có nghĩa đã đúng quy trình nhóm.
- **Không bỏ qua test:** trình sửa web có tô màu cú pháp nhưng không thay thế linter, unit test hay kiểm tra cấu hình.
- **Kiểm tra danh tính:** nếu có nhiều Atlassian accounts hoặc tabs, xác nhận workspace/repository trước khi lưu.
- **Không nhầm Preview với Save:** sau mỗi commit cần kiểm tra lại lịch sử và file trên Bitbucket.

### 7.2. Khi nào nên dùng web editor?

| Nhu cầu | Web editor phù hợp? | Lý do |
| --- | --- | --- |
| Sửa một lỗi chính tả trong README | **Có** | Một file, ít dòng, dễ xem diff |
| Thêm hướng dẫn vận hành Markdown nhỏ | **Có** | Có thể review qua PR sau commit |
| Sửa một cấu hình YAML đơn giản | **Có điều kiện** | Phải kiểm tra cú pháp, pipeline, môi trường và quy trình review |
| Refactor 30 file source code | **Không ưu tiên** | Cần IDE, test và kiểm soát diff nhiều tệp |
| Upload/đổi tệp binary hoặc Git LFS lớn | **Không ưu tiên** | Editor web hướng tới nội dung văn bản |
| Sửa bug cần chạy ứng dụng để xác nhận | **Không ưu tiên** | Cần chạy test/IDE/local để kiểm chứng |
| Khắc phục production khẩn cấp | **Theo runbook được phê duyệt** | Vẫn cần danh tính, review, quyền nhánh và audit |
| Giải quyết merge conflict phức tạp | **Không ưu tiên** | Dùng Git/IDE và kiểm thử đầy đủ |

### 7.3. Thay đổi qua web có liên quan đến CI/CD và webhook thế nào?

Một commit được tạo trên Bitbucket Cloud là commit Git thực sự. Khi pipeline có rule chạy theo branch hoặc pull request, commit mới **có thể kích hoạt pipeline**. Webhook cũng có thể phát ra sự kiện theo cấu hình; runner có thể nhận job từ Pipelines nếu được cấu hình để xử lý. Vì vậy:

- Kiểm tra `bitbucket-pipelines.yml` và các trigger nếu repository đang dùng Pipelines.
- Dùng branch thử nghiệm được phép và tránh tạo commit “thử” trên branch phát hành.
- Xem trạng thái build và log đã được làm sạch secret.
- Nếu một thay đổi nhỏ cần triển khai, để quy trình phát hành/deployment do người có quyền điều khiển.
- Không sửa webhook URL/runner setting chỉ để một commit tài liệu hoạt động; đó là phần quản trị riêng.

## 8. Xử lý sự cố thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy **Add file** | Repo còn trống/chưa có commit hoặc đang ở màn hình khác | Khởi tạo README/commit đầu tiên bằng quy trình được phép; trở lại Source |
| Không thấy **Edit** | Đang mở binary, view khác, thiếu quyền hoặc giao diện không hỗ trợ | Kiểm tra loại file, trang Source, quyền repository |
| Có **Edit** nhưng không commit được vào repo gốc | Chỉ có Read; Bitbucket chuyển sang fork/PR hoặc bị policy chặn | Xin Write/branch phù hợp, hoặc dùng luồng fork cùng workspace nếu hợp lệ |
| Bấm Commit nhưng không thấy file | Chưa xác nhận lần hai, chọn nhánh khác hoặc tên file sai | Kiểm tra dialog, branch selector và Commits |
| Commit bị từ chối trên `main` | Branch restrictions chặn ghi trực tiếp | Tạo branch công việc, commit rồi PR |
| Commit nằm ở branch sai | Chọn nhánh không đúng trước khi sửa | Dừng thao tác; trao đổi owner để chuyển thay đổi đúng cách, tránh force push |
| Diff có rất nhiều dòng thay đổi | Editor đổi indent/line endings hoặc định dạng ngoài ý muốn | Quay lại Edit file, giới hạn thay đổi, soát diff |
| Không thấy branch mới khi dùng local Git | Chưa fetch commit/branch từ remote | `git fetch origin` rồi kiểm tra branch remote |
| PR báo conflict | Nhánh đích đã thay đổi trùng phần bạn sửa | Đồng bộ/giải quyết conflict bằng Git theo hướng dẫn nhóm |
| PR có merge checks chưa đạt | Chưa đủ approval, build failed hoặc task chưa giải quyết | Khắc phục đúng điều kiện; không tìm cách bypass |
| Job Pipelines chạy ngoài mong muốn | Trigger theo push/branch/PR của repository | Kiểm tra cấu hình CI; dùng branch thử nghiệm theo chính sách |
| Người Read không tạo được fork | Repo đặt No forks, thiếu quyền tạo fork trong workspace hoặc giới hạn sản phẩm | Làm việc với repository admin để chọn quy trình cộng tác được hỗ trợ |
| File dính secret sau khi commit | Nội dung nhạy cảm đã vào Git history | Thu hồi/rotate secret, báo người chịu trách nhiệm và xử lý lịch sử theo quy trình |

## 9. Bài thực hành trọn vẹn

**Đầu bài:** Trên một repository **sandbox** mà bạn có **Write**, tạo tệp Markdown qua Bitbucket Cloud, chỉnh sửa tệp đó và tạo pull request. Không cần máy cài Git, không tác động vào repository sản phẩm.

### Phần A — Tạo file và commit lần 1

1. Mở repository thực hành → **Source**; kiểm tra đúng workspace/repository.
2. Tạo branch `docs/web-editor-practice` từ nhánh mặc định.
3. Chuyển Source sang branch vừa tạo.
4. Chọn **Add file**, đặt tên `WEB_EDITING_LAB.md` và dán nội dung mẫu ở mục 3.
5. Xem diff, nhập commit message `docs: add web editing practice note` và xác nhận commit.
6. Mở **Commits** để xác minh commit đã tạo.

### Phần B — Sửa file và commit lần 2

1. Trên cùng branch, mở `WEB_EDITING_LAB.md` và chọn **Edit**.
2. Cập nhật mục **Quy trình** theo ví dụ ở mục 4.
3. Chọn **View diff**; chắc chắn chỉ có các dòng mục Quy trình thay đổi.
4. Chọn **Commit**, nhập `docs: clarify web editing steps` rồi xác nhận.
5. Kiểm tra **History/Commits** thấy hai commit của bài thực hành.

### Phần C — PR và nghiệm thu

1. Chọn **Create → Pull request** từ branch thực hành về nhánh đích được nhóm cho phép.
2. Ghi tiêu đề, mô tả và mời reviewer.
3. Mở tab Diff/Commits: PR phải chứa **một file Markdown**, hai commit và không có thay đổi ngoài ý muốn.
4. Xem trạng thái build nếu sandbox có CI; không tự merge nếu bài thực hành chỉ yêu cầu tạo PR.
5. Ghi lại URL PR/commit trong sổ học tập nội bộ; không cần công bố repository công khai.

**Bằng chứng đầu ra mong đợi:**

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| Repository | Sandbox đúng workspace và quyền |
| Branch | `docs/web-editor-practice` tồn tại |
| File | `WEB_EDITING_LAB.md` được tạo trên branch mới |
| Commit 1 | Thông điệp `docs: add web editing practice note` |
| Commit 2 | Thông điệp `docs: clarify web editing steps` |
| Diff | Chỉ thay đổi dự kiến trong file thực hành |
| PR | Nguồn và đích đúng, có reviewer, chưa merge khi chưa được duyệt |
| An toàn | Không có secret, không sửa branch sản xuất |

### Phân tích tình huống

**Tình huống 1:** Bạn có Read trên `payments-api`, nút Edit vẫn hiện. Có nên nhấn Commit và cho rằng hệ thống đã ghi trực tiếp vào `main`?

Không. Read không cho phép ghi vào repository gốc. Bitbucket có thể đề nghị fork và PR nếu policy cho phép, nhưng từ 01/07/2026 chỉ có thể tạo fork mới trong workspace của repository cha. Nếu không có quyền tạo fork hoặc mục tiêu bị bảo vệ, cần xin người quản trị cấp quy trình phù hợp.

**Tình huống 2:** Bạn tạo tệp trên `docs/web-editor-practice`, đồng nghiệp đang xem `main` và nói không thấy tệp. Đây có phải lỗi lưu file?

Chưa chắc. Source hiển thị nội dung theo **branch đã chọn**. Hãy cho đồng nghiệp chuyển sang branch thực hành hoặc mở PR để xem diff; tệp chưa có trên `main` cho đến khi merge.

**Tình huống 3:** Bạn chỉ thay một dòng trong `bitbucket-pipelines.yml` và Commit thành công. Có thể bỏ review vì thay đổi chỉ một dòng?

Không. Một dòng có thể thay đổi lệnh build, artifact, môi trường hoặc cách dùng secret. Cần xem diff, kiểm tra pipeline và tuân thủ quy trình PR/review như với các commit khác.

### Câu hỏi tự kiểm tra

1. Trình sửa web ghi commit ở máy local hay trực tiếp trong repository trên Bitbucket?
2. Vì sao phải kiểm tra branch trước khi chọn Add file/Edit?
3. Hai lần bấm Commit trong giao diện tương ứng với những bước nào?
4. Nút View diff giúp phát hiện những lỗi gì trước khi lưu?
5. Người chỉ có Read có thể ghi thẳng lên repository gốc không? Vì sao đôi khi họ vẫn nhìn thấy Edit?
6. Phân biệt việc commit lên branch với việc merge một pull request vào `main`.
7. Một commit tài liệu qua web có thể kích hoạt Pipelines hoặc webhook không? Điều đó phụ thuộc vào đâu?
8. Nếu local clone chưa có commit vừa tạo trên web, bạn cần làm gì trước khi tiếp tục phát triển?

### Checklist hoàn thành

- [ ] Đã mở đúng workspace/repository và xác định được branch hiện hành.
- [ ] Đã tạo branch riêng cho bài thực hành.
- [ ] Đã tạo tệp Markdown qua Add file và xác nhận commit trong Commits.
- [ ] Đã sửa tệp qua Edit, kiểm tra View diff và commit lần hai.
- [ ] Đã kiểm tra tệp chỉ xuất hiện trên branch đúng trước khi merge.
- [ ] Đã mở PR với source/destination/reviewer phù hợp.
- [ ] Đã hiểu ảnh hưởng của quyền Read/Write và branch restrictions.
- [ ] Đã rà soát rủi ro secret, Pipelines, webhook và CI trước khi lưu thay đổi.
- [ ] Đã xác minh không có thay đổi ngoài ý muốn ở repository sản phẩm.

## Tài liệu tham khảo chính thức

- [Atlassian Support — Add, edit, and commit to source files](https://support.atlassian.com/bitbucket-cloud/docs/add-edit-and-commit-to-source-files/): Editor trên web, View diff, Commit changes và trường hợp người có quyền Read.
- [Atlassian Support — Pull changes from your Git repository on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/pull-changes-from-your-git-repository-on-bitbucket-cloud/): Ví dụ **Source → More actions → Add file** và trường Branch with new file.
- [Atlassian Support — Create a repository and add a teammate](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-and-add-a-teammate/): Tạo repository và thêm tệp từ Source.
- [Atlassian Support — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/): Tạo branch trong Bitbucket và chọn branch trong Source.
- [Atlassian Support — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/): Source/destination, reviewers, Diff và Commits.
- [Atlassian Support — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): Quyền ghi và merge theo branch/branch pattern.
- [Atlassian Support — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): Merge checks và phân biệt gói Premium.
- [Atlassian Support — Fork a repository](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/): Fork policy, giới hạn cross-workspace từ 01/07/2026.
- [Atlassian Support — Why do users with read-only access see the Edit button?](https://support.atlassian.com/bitbucket-cloud/kb/why-do-users-with-read-only-access-see-the-percentE2percent80percent9CeditpercentE2percent80percent9D-button-on-files/): Làm rõ edit với Read có thể dẫn đến fork/PR.

> **Ghi nhớ:** Sửa tệp trên web là một cách tạo **commit Git thực sự**. Quy trình an toàn gồm **chọn đúng branch → chỉnh sửa → kiểm tra diff → commit có thông điệp rõ → xác minh lịch sử → tạo PR và review khi cần**.
