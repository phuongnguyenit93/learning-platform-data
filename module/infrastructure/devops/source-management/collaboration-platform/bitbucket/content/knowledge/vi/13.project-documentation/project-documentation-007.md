# Liên kết tài liệu với commit và quy trình cập nhật mã nguồn

## 1. Mục tiêu bài học và tình huống

Trong một dự án dùng **Bitbucket Cloud**, cùng một hướng dẫn API có thể đúng với bản `v2.4.0` nhưng sai khi nhóm phát hành `v2.5.0`. Nếu tài liệu chỉ nằm trong tin nhắn Slack, ổ đĩa cá nhân hoặc một trang được sửa độc lập, người đọc rất khó trả lời: **“Tài liệu này mô tả phiên bản mã nào, ai đã duyệt, và thay đổi từ khi nào?”**

Giải pháp thường dùng là **docs-as-code**: lưu tài liệu dự án bằng Markdown hoặc định dạng văn bản phù hợp **trong Git repository** và đưa những sửa đổi tài liệu qua **commit, branch, pull request (PR), code review, merge checks và CI** tương tự mã nguồn. Khi cần tra cứu tại một thời điểm cố định, dùng **commit SHA** hoặc **release tag** để mở đúng phiên bản tài liệu.

Bài thuộc chương **Tài liệu dự án** của module cộng tác phát triển trên Bitbucket, kết hợp workspace, repository, Jira, nhánh, PR, Bitbucket Pipelines, webhook/runner và nguyên tắc bảo mật khi lưu tri thức nhóm.

Sau bài học, bạn có thể:

1. Phân biệt tài liệu trong repository, README, repository wiki và tài liệu ở hệ thống ngoài.
2. Giải thích tại sao commit Git cho phép ghép **phiên bản tài liệu và phiên bản mã nguồn** để truy vết.
3. Tạo liên kết Bitbucket tới tài liệu **theo branch**, **theo commit SHA** hoặc **theo release tag**, và chọn loại link đúng mục đích.
4. Lấy bằng chứng từ `git log`, `git show`, `git diff` và giao diện Source/Commits/PR.
5. Tổ chức một PR cập nhật code **kèm tài liệu liên quan**, reviewers, Jira work item, test và checklist.
6. Đặt các tiêu chí kiểm tra tài liệu trong CI/Pipelines; hiểu điều gì chỉ là kiểm tra cú pháp và điều gì cần review chuyên môn.
7. Xử lý link hỏng, tài liệu sai version, thay đổi nhánh mặc định, repo private, file bị rename và nội dung nhạy cảm.
8. Áp dụng bài thực hành có minh chứng commit, PR và phiên bản tài liệu tương ứng.

> **Phạm vi:** Sử dụng **Bitbucket Cloud** tại https://bitbucket.org và Git. Mọi workspace, repository, Jira key, commit SHA và version trong ví dụ đều giả định. Chỉ thực hành trên repository lab mà bạn được phép sửa; không thêm bí mật hoặc dữ liệu khách hàng vào tài liệu/ảnh chụp.

## 2. Tài liệu nào nên gắn với lịch sử mã nguồn?

### 2.1. Đặt tài liệu ở đâu?

| Nơi lưu | Ví dụ | Phù hợp khi | Điểm cần lưu ý |
| --- | --- | --- | --- |
| **README trong repository** | `README.md` | Hướng dẫn khởi động, cấu trúc repo, cách test và liên kết tới tài liệu chi tiết. | Nên ngắn, có đường dẫn rõ; README quá dài khó tìm thông tin. |
| **Thư mục tài liệu trong cùng Git repo** | `docs/architecture.md`, `docs/api.md`, `docs/runbooks/deploy.md` | Thông tin thay đổi song song với code, hợp đồng API, kiến trúc, quy trình build/release. | Có thể đưa qua cùng PR, ghi lịch sử commit và tạo link theo SHA. |
| **Repository wiki của Bitbucket** | Trang `Home`, hướng dẫn hỗ trợ | Nội dung hướng dẫn hợp tác hoặc kiến thức ít bị ràng buộc với một code commit cụ thể. | Wiki có lịch sử/chức năng biên tập riêng; **không mặc định** một lần sửa wiki nằm trong commit/PR của source repo. |
| **Jira** | `APP-317`, yêu cầu/acceptance criteria | Quyết định công việc, phạm vi yêu cầu, trạng thái thực hiện và liên kết hoạt động phát triển. | Ticket không thay thế tài liệu kỹ thuật đã được version hóa. |
| **Confluence hoặc hệ thống ngoài** | Quy chế vận hành, kiến trúc liên nhóm | Nội dung cần nhiều nhóm cùng quản lý, không thuộc một repo duy nhất. | Phiên bản tài liệu ngoài có thể thay đổi độc lập; cần link, owner, ngày rà soát và release applicability. |

Bitbucket Cloud có khả năng hiển thị nhiều định dạng README, trong đó **`README.md` được xử lý như Markdown**; README có thể được tạo/sửa trực tiếp trên Bitbucket hoặc trên máy qua Git. <https://support.atlassian.com/bitbucket-cloud/docs/readme-content/>

**Nguyên tắc lựa chọn:** Nếu thay đổi code có thể khiến một hướng dẫn **trở nên sai ngay**, ưu tiên lưu hướng dẫn đó **cùng repository và trong cùng PR**. Với nội dung quy định liên tổ chức, có thể giữ ở hệ thống chuyên quản, nhưng README/docs cần trỏ tới nguồn chính thức và mô tả phạm vi áp dụng.

### 2.2. Cấu trúc tham khảo

~~~text
checkout-api/
├── README.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── src/
│   └── payment/
├── test/
│   └── payment/
├── docs/
│   ├── index.md
│   ├── architecture.md
│   ├── api.md
│   ├── decisions/
│   │   └── 0001-idempotency-keys.md
│   ├── guides/
│   │   └── local-development.md
│   └── runbooks/
│       └── release.md
└── bitbucket-pipelines.yml
~~~

Đây là **quy ước do nhóm tự chọn**, không phải cấu trúc bắt buộc của Bitbucket. Tên file tài liệu nên phản ánh **người đọc và mục đích**:

- `README.md`: “Đây là repo gì, chạy thế nào, bắt đầu đọc ở đâu?”.
- `CONTRIBUTING.md`: quy trình tạo branch, commit, PR và tiêu chí review.
- `docs/api.md`: endpoint, input/output, lỗi, tương thích và ví dụ.
- `docs/architecture.md`: thành phần, dữ liệu, phụ thuộc, giới hạn thiết kế.
- `docs/decisions/`: kiến trúc quyết định (ADR) kèm bối cảnh, lựa chọn và hệ quả.
- `docs/runbooks/`: cách vận hành, theo dõi, triển khai, xử lý sự cố và rollback.
- `CHANGELOG.md`: mô tả thay đổi hướng tới người dùng/đơn vị vận hành, theo chính sách phát hành.

### 2.3. “Cùng commit” và “cùng PR” có ý nghĩa khác nhau

**Một commit** là một snapshot Git của **toàn bộ cây file được theo dõi**. Nếu commit `C` chứa code mới và `docs/api.md` tương ứng, ta có thể tra lại cả hai tại `C`.

**Một PR** là quá trình review/tích hợp có thể chứa **nhiều commit**. Ví dụ commit 1 sửa code, commit 2 sửa test, commit 3 sửa docs; sau khi merge, một commit ở nhánh đích chứa **trạng thái tổng hợp** phù hợp. Không nhất thiết nhồi tất cả file vào một commit, nhưng nên đưa những thay đổi **liên quan** vào **cùng PR** để reviewer kiểm tra tính nhất quán.

Không đồng nhất “commit đã push” với “tài liệu đã phát hành”: chỉ khi PR được merge vào nhánh phù hợp và bản triển khai/release thực sự chọn commit tương ứng, tài liệu đó mới là bằng chứng chính xác cho version đã chạy.

## 3. Hiểu mối liên hệ giữa tài liệu, commit, branch và tag

### 3.1. Commit là mốc cố định; branch là điểm tham chiếu động

Một commit được Git định danh bằng mã SHA (ở Git thông dụng là một chuỗi hexa, có thể hiển thị dạng rút gọn). Khi lịch sử phát triển tiến lên, tên branch `main` trỏ tới commit mới, còn SHA của commit cũ vẫn xác định snapshot cũ nếu object còn được giữ và truy cập được.

~~~mermaid
flowchart LR
    A["Commit A: API v1 + docs v1"] --> B["Commit B: thêm trường response + docs mới"]
    B --> C["Commit C: fix + test + docs"]
    C --> D["main — trỏ vào commit mới nhất"]
    B --> T["tag v2.4.0 (mốc phát hành, ví dụ)"]
    A -. "Link theo SHA A" .-> H1["Đọc tài liệu ở snapshot A"]
    C -. "Link theo SHA C" .-> H2["Đọc tài liệu ở snapshot C"]
~~~

| Link trỏ tới | Kết quả sau khi branch được cập nhật | Trường hợp nên dùng |
| --- | --- | --- |
| **Branch** như `main` | Nội dung có thể thay đổi khi commit mới được merge. | README “đọc bản hiện tại”, onboarding đang phát triển. |
| **Commit SHA** | Nội dung cố định ở snapshot đó, miễn commit/file còn được lưu và truy cập. | Postmortem, audit, bug report, release validation, code review có đối chiếu lịch sử. |
| **Tag phát hành** như `v2.4.0` | Trỏ tới commit được đặt tên; **nên coi tag đã công bố là bất biến**. | Hướng dẫn dành riêng cho bản phát hành. |
| **PR URL** | Trỏ tới cuộc thảo luận và quyết định review (có thể có commit mới trong thời gian PR Open). | Theo dõi vì sao/sao lại đổi tài liệu; không thay thế link file theo SHA. |
| **Jira work item** | Trỏ tới yêu cầu/ngữ cảnh nghiệp vụ và trạng thái công việc. | Truy vết lý do và acceptance criteria. |

**Tag không tự bất biến về mặt kỹ thuật:** Người có quyền phù hợp có thể thay hoặc xóa tag tùy cấu hình. Vì mục đích kiểm toán/release, nhóm cần quy định **không di chuyển release tag đã công bố**, bảo vệ credential và lưu bằng chứng commit SHA/artifact.

### 3.2. Chọn loại link theo câu hỏi người đọc

| Câu hỏi | Link phù hợp |
| --- | --- |
| “Hướng dẫn chạy bản development hiện tại ở đâu?” | Link README/docs theo `main` hoặc nhánh development thực tế. |
| “Tài liệu đã mô tả API như thế nào khi phát hành v2.4.0?” | Link tới **tag v2.4.0** và kiểm chứng SHA của tag. |
| “Đúng dòng code/tài liệu nào gây hiểu nhầm trong sự cố hôm qua?” | Link **commit SHA + file + dòng**, lấy từ giao diện Bitbucket. |
| “Ai đã phê duyệt cách thay đổi API này?” | Link PR, reviewer/comments và ADR; liên kết commit được merge. |
| “Vì sao thay đổi?” | Jira issue và tài liệu quyết định có version. |

## 4. Cách tạo liên kết tài liệu trên Bitbucket Cloud

### 4.1. Cấu trúc đường dẫn source

Tài liệu Atlassian mô tả URL tới một file source theo mẫu:

~~~text
https://bitbucket.org/<workspace>/<repository_slug>/src/<commitish>/<file_path>
~~~

Trong đó:

- `workspace`: định danh workspace đang sở hữu repository.
- `repository_slug`: slug của repo, **không nhất thiết bằng tên hiển thị**.
- `commitish`: tên branch, tên tag hoặc commit SHA.
- `file_path`: đường dẫn file trong snapshot đã chọn, ví dụ `docs/api.md`.

Ví dụ minh họa:

~~~text
Theo branch main:
https://bitbucket.org/engineering-demo/checkout-api/src/main/docs/api.md

Theo release tag:
https://bitbucket.org/engineering-demo/checkout-api/src/v2.4.0/docs/api.md

Theo commit SHA giả định:
https://bitbucket.org/engineering-demo/checkout-api/src/0123456789abcdef0123456789abcdef01234567/docs/api.md
~~~

**Đường dẫn chỉ là mẫu, không phải tài nguyên đang tồn tại.** Khi copy để sử dụng, thay bằng URL của repo thật và SHA thật từ Bitbucket/Git. Với tên branch chứa dấu `/` như `feature/APP-317-docs`, tài liệu của Atlassian có giới hạn trong cách mã hóa `commitish` của URL source: **không tự ghép URL bằng tên branch chứa slash** rồi giả định nó hoạt động. Hãy mở file từ giao diện Bitbucket và **copy URL thực tế**, hoặc dùng **commit SHA** để link ổn định.

Nguồn chính thức: [Hyperlink to source code in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/hyperlink-to-source-code-in-bitbucket/).

### 4.2. Lấy liên kết từ giao diện Bitbucket

1. Mở đúng **workspace → repository → Source**.
2. Chọn nhánh hoặc tag ở bộ chọn ref hiện hành.
3. Điều hướng tới file `docs/api.md`.
4. Để link **snapshot đang xem**, xác định commit SHA của ref hoặc mở commit liên quan tại **Commits**, rồi duyệt source theo commit nếu giao diện hỗ trợ.
5. Để link **đến dòng cụ thể**, dùng thao tác chọn số dòng như hướng dẫn Atlassian rồi copy **URL trên trình duyệt**; không tự đoán fragment/anchor.
6. Mở URL vừa copy trong một tab khác bằng **tài khoản được phép truy cập** để xác minh đúng file, commit và dòng.

Atlassian hỗ trợ chọn một hoặc nhiều số dòng trong source view để tạo link theo vùng code. Trên Windows có thể dùng Shift/Ctrl, trên macOS Shift/Command tùy thao tác chọn dòng của trang. Link tới số dòng cần gắn với **commit** nếu báo cáo yêu cầu nội dung dòng ổn định, vì các dòng có thể dịch chuyển khi branch thay đổi.

### 4.3. Link theo branch: tiện nhưng có thể đổi nghĩa

Một README có thể trỏ đến tài liệu đang dùng:

~~~markdown
## Bắt đầu

- [Kiến trúc hệ thống](docs/architecture.md)
- [Hợp đồng API](docs/api.md)
- [Hướng dẫn chạy local](docs/guides/local-development.md)
~~~

Các đường dẫn tương đối phù hợp cho navigation nội bộ repo vì tên workspace/repo không phải lặp trong mỗi file; **cần render/nhấp thử** trên Bitbucket và trong môi trường xuất bản tài liệu thực tế. Cách xử lý link tương đối hoặc anchor có thể khác nhau giữa Markdown renderer, wiki và static site generator.

Nếu đưa link theo branch `main` vào tài liệu cho bản production `v2.4.0`, một lần merge mới trên `main` có thể khiến link đó mô tả **code của tương lai** thay vì bản đang chạy. Với bài kiểm toán/incident/release, ưu tiên **tag/SHA** đã xác minh.

### 4.4. Link theo commit SHA: phục vụ truy vết

Ví dụ viết trong báo cáo thay đổi:

~~~markdown
Tài liệu giao tiếp API tại commit đã duyệt:
[docs/api.md — snapshot release v2.4.0](
https://bitbucket.org/engineering-demo/checkout-api/src/0123456789abcdef0123456789abcdef01234567/docs/api.md
)
~~~

Nếu Markdown renderer không chấp nhận xuống dòng trong link ở ví dụ minh họa, đặt URL và dấu ngoặc trên **cùng một dòng** khi đưa vào tài liệu thật:

~~~markdown
[API tại commit cố định](https://bitbucket.org/engineering-demo/checkout-api/src/0123456789abcdef0123456789abcdef01234567/docs/api.md)
~~~

**Khác biệt thực tế:** Với link theo SHA, việc branch `main` đi tiếp **không** tự làm nội dung link đổi. Tuy nhiên nếu file chưa tồn tại ở commit đó, path đã đổi, repository đổi slug/quyền hoặc commit bị loại bỏ khỏi lịch sử có thể truy cập, link vẫn có thể lỗi. “Permalink theo commit” nghĩa là **đích nội dung cố định**, không phải hứa hẹn URL tồn tại vĩnh viễn.

### 4.5. Link theo tag phát hành

Một hướng dẫn có thể trỏ tới bản đã phát hành:

~~~markdown
- [Tài liệu API bản v2.4.0](https://bitbucket.org/engineering-demo/checkout-api/src/v2.4.0/docs/api.md)
- [Runbook triển khai bản v2.4.0](https://bitbucket.org/engineering-demo/checkout-api/src/v2.4.0/docs/runbooks/release.md)
~~~

Trước khi công bố link, xác minh tag có thật, trỏ đúng **commit của artifact đã phát hành** và không bị di chuyển. Khi có bản v2.5.0, thêm link mới thay vì âm thầm đổi `v2.4.0` sang commit khác.

### 4.6. Quyền đọc vẫn áp dụng với link

Link Bitbucket **không cấp quyền**. Người không được cấp quyền xem repository private có thể nhận URL nhưng vẫn không truy cập được file/commit/PR. Không chuyển nội dung nhạy cảm của repo sang một ứng dụng wiki công khai chỉ để “mọi người đọc được”; hãy xin quyền đúng cấp hoặc tạo tài liệu được duyệt cho đối tượng bên ngoài.

## 5. Tìm commit liên quan đến một thay đổi tài liệu

### 5.1. Xem lịch sử một file trên Git CLI

Giả sử bạn đã clone repo và đang ở đúng branch:

~~~bash
git remote -v
git status
git fetch origin
git log --oneline -- docs/api.md
git log --follow --oneline -- docs/api.md
~~~

- `git log -- docs/api.md`: những commit ảnh hưởng path này theo lịch sử có thể quan sát.
- `git log --follow -- docs/api.md`: hỗ trợ lần theo lịch sử qua **một số trường hợp đổi tên file**, nhưng khả năng phát hiện rename phụ thuộc nội dung/heuristics; không bảo đảm nhận ra mọi lần di chuyển/chia nhỏ.
- `git remote -v` và `git status`: xác nhận đang ở repo/branch/working tree mong muốn.

Để xem bản thay đổi của một commit cụ thể:

~~~bash
git show --stat <commit-sha>
git show <commit-sha> -- docs/api.md
git show <commit-sha>:docs/api.md
~~~

**Hai dạng lệnh cuối không giống nhau:**

- `git show <sha> -- docs/api.md` hiển thị thay đổi trong commit liên quan file (nếu có).
- `git show <sha>:docs/api.md` in **nội dung toàn file tại snapshot đó** (nếu file tồn tại), hữu ích để đối chiếu tài liệu với API được build.

Với CLI/Git version thông thường, dùng SHA thật (có thể lấy từ `git rev-parse HEAD`). Không chạy ví dụ có chữ `<commit-sha>` nguyên văn trong shell; hãy thay bằng mã commit có thật.

### 5.2. Kiểm tra version theo release tag

~~~bash
git fetch origin --tags
git tag --list 'v2.4.*'
git rev-list -n 1 v2.4.0
git show v2.4.0:docs/api.md
git show v2.5.0:docs/api.md
~~~

Chỉ chạy các lệnh `git show` cho tag **thực sự tồn tại**. `git rev-list -n 1 v2.4.0` giúp lấy commit mà tag cuối cùng tham chiếu; rất quan trọng với **annotated tag**, nơi SHA của tag object khác SHA commit.

Để so sánh tài liệu giữa hai phiên bản:

~~~bash
git diff v2.4.0 v2.5.0 -- docs/api.md
git log --oneline v2.4.0..v2.5.0 -- docs/api.md
~~~

Nếu code thay đổi giữa hai tag nhưng docs không đổi, đó **không tự động là lỗi**, song cần xem thay đổi có tác động đến hành vi/tài liệu hay không. Với migration, auth, API contract hoặc quy trình vận hành, việc docs không cập nhật thường là dấu hiệu cần review.

### 5.3. Lấy SHA và kiểm tra file có tồn tại ở snapshot

~~~bash
git rev-parse HEAD
git rev-parse origin/main
git cat-file -e origin/main:docs/api.md
git ls-tree -r --name-only origin/main -- docs/
~~~

`git cat-file -e` trả mã thoát 0 khi object theo biểu thức tồn tại; mã lỗi thường biểu thị sai path/ref hoặc object không có. Lệnh này phù hợp cho script kiểm tra file tài liệu ở snapshot; không chứng minh nội dung đúng về mặt kỹ thuật.

### 5.4. Kiểm tra trên giao diện Bitbucket

1. Mở **Commits**, tìm commit theo SHA rút gọn hoặc thời điểm/author từ Git.
2. Mở commit, xem files changed, commit message và liên kết PR/Jira nếu có.
3. Nếu cần nội dung **file hoàn chỉnh tại commit**, mở Source với ref commit SHA hoặc dùng URL `/src/<sha>/docs/api.md` đã xác nhận.
4. Nếu file đã được rename, tìm path đúng tại commit và so lịch sử Git.
5. Ghi **full commit SHA** trong audit record; link PR/comment có thể dùng SHA rút gọn để dễ đọc nhưng không thay bằng đoán ký tự.

## 6. Quy trình cập nhật tài liệu cùng mã nguồn

### 6.1. “Definition of Done” phải có tác động tài liệu

Trước khi viết code, người phụ trách ticket cần xác định **những người đọc nào bị ảnh hưởng bởi thay đổi**:

| Thay đổi mã nguồn | Tài liệu cần xem xét | Người kiểm tra |
| --- | --- | --- |
| Thêm/sửa endpoint REST | `docs/api.md`, ví dụ request/response, lỗi và quyền. | API owner + reviewer backend. |
| Đổi config/env variable | `README.md`, local setup, deployment runbook. | DevOps/maintainer. |
| Đổi schema/migration | Architecture, migration plan, rollback, data contract. | Database owner + release owner. |
| Đổi login hoặc authorization | Security notes, hướng dẫn admin, threat model/test case. | Security/domain reviewer. |
| Thêm feature flag | Hướng dẫn bật/tắt, thời gian bỏ cờ và rollback. | Product/ops owner. |
| Sửa bug chỉ tác động nội bộ | Release note khi cần; test/giải thích liên quan. | Author + reviewer. |
| Tối ưu code không đổi hành vi | Có thể không cần tài liệu ngoài; cập nhật ADR nếu đổi thiết kế. | Reviewer đánh giá lý do bỏ qua. |
| Thay Pipelines/runner/webhook | CI config, quyền secret, runbook và ảnh hưởng release. | CI/DevOps owner. |

**Đề xuất quy ước nhóm:** Trong mỗi PR, author phải ghi **“Docs updated” hoặc “No docs change needed” kèm lý do**. Như vậy reviewer có thể kiểm tra tác động tài liệu thay vì bỏ sót vì không thấy file Markdown trong diff.

### 6.2. Workflow từ Jira đến commit và PR

~~~mermaid
flowchart TD
    J["Jira APP-317: thay đổi API"] --> B["Tạo branch feature/APP-317-api"]
    B --> C["Sửa code + tests + docs"]
    C --> L["Tự xem git diff và links"]
    L --> P["Push và mở PR"]
    P --> R["Review code + review tài liệu"]
    R --> Q["Pipelines/merge checks"]
    Q --> M["Merge nhánh đích được phép"]
    M --> V["Lấy commit SHA / release tag"]
    V --> D["Công bố link tài liệu đúng phiên bản"]
~~~

Trong Bitbucket Cloud, nhóm cần cấu hình **Jira ↔ Bitbucket integration** nếu muốn Development panel trong Jira tự hiển thị branch, commit và PR. Theo Atlassian, việc đặt **Jira work item key** trong tên branch, commit message hoặc PR title hỗ trợ liên kết; điều kiện là hệ thống đã kết nối và người dùng có quyền tương ứng.

### 6.3. Ví dụ thay API và tài liệu trong cùng branch

Giả sử repo có nhánh `main` và ticket `APP-317` yêu cầu thêm trường `request_id` vào response:

~~~bash
git clone git@bitbucket.org:engineering-demo/checkout-api.git
cd checkout-api
git switch main
git pull --ff-only origin main
git switch -c feature/APP-317-request-id
~~~

**Chỉ là URL giả định;** cần clone URL thật từ Bitbucket và xác thực bằng SSH personal key/token phù hợp, không dùng credential được chia sẻ trái phép. Nếu repo đã được clone và có Git worktree đang dùng, không clone lại chỉ để tạo branch.

Sau khi chỉnh source, test và `docs/api.md` bằng editor, kiểm tra:

~~~bash
git status
git diff -- src/ test/ docs/api.md
git diff --check
git add src/ test/ docs/api.md
git diff --cached --stat
git diff --cached
git commit -m "APP-317 Document request_id in API response"
git push -u origin feature/APP-317-request-id
~~~

Nếu trong repo không có `test/` hoặc `src/` như ví dụ thì thay bằng các file thực tế; tránh stage cả thư mục khi chưa kiểm tra secret, generated artifact và file ngoài phạm vi. **Không copy/paste ví dụ rồi giả định lệnh chạy thành công ở mọi repository.**

Khi mở PR trên Bitbucket:

~~~text
Title:       APP-317 Add request_id to API response and documentation
Source:      feature/APP-317-request-id
Destination: main
Summary:     API contract and example responses updated together
Docs:        docs/api.md (new field + migration guidance)
Validation:  unit/integration test results; examples reviewed
~~~

Reviewer kiểm tra **nội dung API thực tế** khớp với tài liệu, không chỉ xem Markdown có render đúng không. Nếu PR bị reject hoặc sửa tiếp, cập nhật code/docs trong cùng source branch; sau merge, kiểm tra **commit trên destination** vì chiến lược Squash có thể tạo SHA khác với commit gốc của feature branch.

### 6.4. Tạo PR chỉ đổi tài liệu có được không?

**Có.** Một lỗi sai trong README hoặc runbook có thể sửa bằng PR docs-only; không cần chỉnh code nếu code đã đúng. Tuy nhiên PR cần trả lời:

- Tài liệu này áp dụng từ version/commit nào?
- Sửa lỗi chính tả hay đổi hướng dẫn vận hành có thể ảnh hưởng người dùng?
- Có ví dụ/lệnh cần chạy thử không?
- Hướng dẫn cũ có tồn tại trong release docs đã công bố và cần sửa/ghi chú riêng không?
- Người sở hữu hệ thống có xác nhận nội dung đúng?

PR docs-only không nên tự đòi quyền push trực tiếp vào `main` chỉ vì “không thay code”; vẫn tuân thủ branch restrictions và review policy.

## 7. Liên kết Jira, commit, PR và tài liệu một cách có chủ đích

### 7.1. Chuỗi truy vết

~~~text
Jira work item APP-317
        |
        v
Branch feature/APP-317-request-id
        |
        v
Commit(s): code + tests + docs
        |
        v
Bitbucket PR #57: diff, reviewers, approvals, build
        |
        v
Commit trên main sau merge (SHA cuối cùng)
        |
        v
docs/api.md tại commit đó hoặc tag phát hành tương ứng
~~~

Một bản ghi đủ tốt cho audit hoặc phát hành có thể gồm:

| Trường | Giá trị ví dụ | Chức năng |
| --- | --- | --- |
| Issue | `APP-317` | Nguyên nhân/yêu cầu nghiệp vụ. |
| PR | `checkout-api/#57` | Thảo luận và review. |
| Destination | `main` | Đích đã merge. |
| Merge commit SHA | `01234567…` | Snapshot cuối được duyệt. |
| Docs path | `docs/api.md` | File cần truy vết. |
| Release tag | `v2.5.0` | Mốc bản phát hành khi có. |
| Build/artifact digest | Theo CI/CD thực tế | Xác định bản đã build/deploy. |
| Validation | API tests/docs link checks + reviewers | Bằng chứng chất lượng. |

Để Jira Cloud hiển thị hoạt động development, administrator phải kết nối công cụ phát triển và người dùng cần quyền xem thông tin đó. Dùng issue key **đúng chữ hoa/số**, ví dụ `APP-317`. Tự thêm key trong tên branch **không đủ** nếu chưa cấu hình tích hợp.

Nguồn: [Reference work items in your development spaces](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/).

### 7.2. Không lấy issue ID làm phiên bản tài liệu

Một Jira issue có thể chứa nhiều commits/PR, và một commit cũng có thể sửa nhiều phần liên quan. Vì vậy `APP-317` giúp tìm **lý do thay đổi**, còn **SHA/tag** mới là cách xác định nội dung tài liệu được version hóa. Đừng viết “xem tài liệu trong Jira APP-317” mà không có URL tài liệu cụ thể nếu người đọc cần thực hiện đúng lệnh cho phiên bản đã deploy.

### 7.3. Khi link đặt trong PR, issue hoặc runbook

Ưu tiên:

1. **Trong README hiện tại:** link tương đối sang docs để dẫn đường.
2. **Trong PR:** link đến file thay đổi trong PR hoặc source branch đang review; sau merge bổ sung SHA/tag trong release record nếu cần.
3. **Trong Jira:** link PR/commit cho truy vết, link tài liệu SHA/tag cho phạm vi phiên bản.
4. **Trong runbook incident:** link SHA chính xác của code và tài liệu đã dùng khi sự cố xảy ra.
5. **Trong release notes:** link tag version, commit SHA và artifact được phê duyệt.

Không yêu cầu người dùng mở liên kết Git theo branch của feature đã bị xóa sau merge; link theo **commit trong destination** hoặc release tag sẽ bền hơn cho hồ sơ lâu dài.

## 8. Review tài liệu như review code

### 8.1. Checklist của author trước khi gửi PR

- **Đúng version:** các lệnh, file path và output áp dụng cho branch/commit đang đề xuất?
- **Đúng nghiệp vụ:** thuật ngữ, API field, mã lỗi, authentication, authorization và migration nhất quán với code?
- **Có thể làm theo:** người đọc mới có đủ prerequisite, ví dụ thực tế và expected result?
- **Link hợp lệ:** README, link tương đối, link theo tag/SHA và anchor có thể mở đúng bằng tài khoản phù hợp?
- **Không rò rỉ secret:** không có API key, token, private SSH key, dữ liệu production hoặc thông tin nhận dạng nhạy cảm.
- **Không ghi sai công cụ:** lệnh Git/Git Bash khác PowerShell? Ví dụ cần xác định OS và môi trường khi quan trọng.
- **Không hứa quá mức:** PR merged không nghĩa deployed; pipeline xanh không thay thế review security.
- **Tài liệu dài:** có heading/index/anchor hợp lý, không lặp thông tin ở nhiều nơi mà thiếu owner.
- **Khả năng bảo trì:** tài liệu có owner, trigger phải sửa và chỉ rõ version applicability khi cần.

### 8.2. Checklist của reviewer

| Tiêu chí | Câu hỏi review |
| --- | --- |
| **Mục đích** | Docs sửa đúng nội dung mà thay đổi code yêu cầu không? |
| **Tính chính xác** | Tên command, URL, trạng thái, schema, flag, quyền và examples có khớp implementation? |
| **Khả năng tái lập** | Một người khác có thể làm theo trên môi trường lab với quyền hợp lệ không? |
| **Bảo mật** | Có lộ credential hay khuyến nghị tắt xác thực, force push, bỏ merge checks không? |
| **Tính phiên bản** | Link nên dùng branch, commit SHA hay release tag? |
| **Tài liệu liên quan** | README/index/changelog/runbook có cần cập nhật cùng không? |
| **Tác động vận hành** | Runbook cũ, rollout, rollback và incident workflow có còn đúng không? |
| **PR hygiene** | Diff docs có quá rộng, generated code gây nhiễu hoặc link tới nguồn chưa duyệt không? |

Không phê duyệt PR chỉ vì tài liệu “viết đẹp”: tài liệu sai hướng dẫn rollback, SQL migration hoặc cấu hình quyền có thể nguy hiểm hơn lỗi chính tả. Với thay đổi hệ thống production, cần **người quản lý hệ thống hoặc domain owner** xác minh nội dung.

### 8.3. Mẫu mô tả PR docs-as-code

Bitbucket Cloud hỗ trợ mẫu mô tả PR bằng file **`.bitbucket/pull_request_template.md`** theo tài liệu Atlassian. Mẫu lấy từ **source branch** nếu có; kiểm tra version file mẫu khi thay đổi quy trình review.

~~~markdown
## Mục đích
- Jira/work item:
- Thay đổi mã nguồn:

## Ảnh hưởng tài liệu
- [ ] README / docs / runbook / changelog đã cập nhật
- [ ] Không cần sửa docs (giải thích):
- Đường dẫn file tài liệu:
- Phiên bản/nhánh áp dụng:

## Kiểm thử
- [ ] Tests code/API đã chạy
- [ ] Ví dụ/lệnh trong docs đã thử trên môi trường phù hợp
- [ ] Link/anchor đã mở thử và không dẫn sai version
- [ ] Không có credential/dữ liệu riêng trong docs

## Review & phát hành
- Reviewer code:
- Reviewer docs/domain owner:
- Cần migration/rollback/changelog:
- PR hoặc release khác phụ thuộc:
~~~

**Cần phân biệt:** PR template giúp author không quên khai báo thay đổi tài liệu, nhưng **không phải merge check tự động**. Các checkbox có thể chưa được đánh dấu dù mô tả được tự nạp. Muốn enforce điều kiện cơ học, cần CI/custom checks phù hợp, quyền quản trị và plan hỗ trợ.

Nguồn: [Pull Request templates in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/pull-request-templates-in-bitbucket-cloud/).

## 9. Bitbucket Pipelines hỗ trợ kiểm tra tài liệu

### 9.1. Những việc CI có thể kiểm tra

| Lớp kiểm tra | Ví dụ | Không thể kết luận |
| --- | --- | --- |
| **File presence** | Có `README.md` và `docs/index.md`. | File có nội dung chính xác. |
| **Markdown syntax/lint** | Heading, code fence, danh sách và style. | Lệnh hoặc kiến trúc được mô tả là đúng. |
| **Internal link check** | Đường dẫn tài liệu/file tồn tại tại commit được build. | Link external có thể truy cập cho mọi người. |
| **External link check** | Endpoint trả phản hồi hợp lệ nếu mạng/quyền cho phép. | Tài liệu bên ngoài còn đúng nội dung; website có thể chặn bot/rate limit. |
| **Examples test** | Script mẫu, JSON schema hoặc snippet chạy được. | Không bảo đảm môi trường production giống lab. |
| **API/schema compatibility** | So sánh OpenAPI/contract với implementation/test. | Không tự bao trùm mọi hành vi nghiệp vụ. |
| **Docs build preview** | Static site generator render được. | Người đọc hiểu đúng, hoặc mọi secret đã được lọc. |

### 9.2. Pipeline minh họa tối giản

Ví dụ file `bitbucket-pipelines.yml` trên repo **lab**, thêm step kiểm tra sự hiện diện của tài liệu. Không chạy deploy:

~~~yaml
pipelines:
  pull-requests:
    "**":
      - step:
          name: Check documentation presence
          script:
            - test -s README.md
            - test -s docs/index.md
            - echo "Basic documentation files exist"
~~~

Điều kiện của ví dụ: Pipelines đã được bật; container/runner có shell hỗ trợ `test`, repository chứa các file được nêu và cấu hình YAML này hợp lệ đối với pipeline của tổ chức. **Đây chỉ là kiểm tra file tồn tại/không rỗng**; không lint Markdown, không phát hiện link hỏng và không đảm bảo docs đã được cập nhật khi code đổi.

Đối với dự án thật, nhóm có thể bổ sung tool link checker/linter và kiểm thử ví dụ được **pin version**; không cài gói chưa được phê duyệt hoặc gửi nội dung private repository tới dịch vụ kiểm tra link công khai.

### 9.3. Kiểm tra PR diff và merge checks

Trong PR, reviewer cần đối chiếu:

1. Branch nguồn/đích và file docs có thay đổi cùng code hay không.
2. Pipeline test/lint/docs checks có chạy trên **latest commit** phù hợp.
3. Reviewers và unresolved tasks.
4. Branch restrictions cho nhánh đích; người có quyền merge.
5. Kết quả tích hợp nếu nhánh đích đã nhận thêm commit, tránh semantic conflict giữa code và docs.

**Merge checks** trong Bitbucket Cloud có thể chỉ mang tính **khuyến nghị**; chế độ chặn merge khi checks chưa đạt phụ thuộc gói/tính năng, ví dụ Premium. Đừng nói “đã enforce tài liệu” chỉ vì có checkbox cảnh báo. Muốn chặn direct push bypass PR, cần cấu hình branch restrictions riêng.

Nguồn: [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/).

### 9.4. Khi nào dùng runner hoặc webhook?

- **Self-hosted runner** phù hợp khi tài liệu cần build với tool nội bộ hoặc dữ liệu không được rời hạ tầng quản lý; phải giới hạn secret/network và không chạy code không tin cậy cùng credential production.
- **Webhook** có thể thông báo PR merged hoặc build status tới một tài liệu site/deployment pipeline. Endpoint phải xác thực chữ ký hoặc cơ chế bảo vệ được nền tảng hỗ trợ, xử lý retry/duplicate và không để payload riêng tư trôi vào log công khai.
- **Tự xuất bản docs** nên dựa vào đúng nhánh/tag được phép, build artifact có truy vết SHA và phương án rollback; PR docs merged không nhất thiết đồng nghĩa trang tài liệu public đã được xuất bản.

## 10. Xử lý tài liệu theo phiên bản khi phát hành

### 10.1. Tránh “docs của main” trở thành docs của production

Giả sử production đang chạy `v2.4.0`, trong khi `main` đã có commit mở API mới chưa được triển khai. Nếu trang hỗ trợ khách hàng trỏ tới `src/main/docs/api.md`, người dùng có thể thấy response field chưa có trên production.

**Phương án phù hợp:**

- Dùng **release tag v2.4.0** hoặc permalink **SHA** cho hỗ trợ bản đó.
- Trong site tài liệu, có **version selector** nếu nhóm phục vụ nhiều bản API.
- Trong README hiện tại, ghi rõ đây là tài liệu cho nhánh đang phát triển.
- Khi phát hành v2.5.0, chọn tag tương ứng và giữ bản v2.4.0 có thể truy cập theo quy định.

### 10.2. Checkpoint trước release

| Checkpoint | Bằng chứng |
| --- | --- |
| Code, tests và docs đã merge ở đúng nhánh | PR URL + SHA destination. |
| Release candidate đã kiểm thử | Pipeline/build report gắn với SHA cụ thể. |
| Tag phát hành gắn đúng commit | `git rev-list -n 1 <tag>`, đối chiếu release record. |
| Tài liệu API/runbook đúng version | Link tag/SHA được mở và review. |
| Artifact phù hợp commit | Build metadata hoặc digest đúng. |
| Quy trình rollback rõ | Runbook và owner được xác nhận. |
| Link public/internal đúng người đọc | Kiểm tra quyền, không lộ thông tin private. |

Tag là một **mốc tham chiếu**, không có nghĩa đã triển khai thành công. Nếu release thất bại, giữ lịch sử tag/commit để điều tra và ghi rõ trạng thái deploy/rollback; không âm thầm sửa tag đã công bố.

## 11. Những lỗi thường gặp khi liên kết tài liệu

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Link README luôn hiện tài liệu mới dù người đọc cần bản cũ | Link theo `main` là **động**. | Thay bằng link theo tag/SHA đúng phiên bản. |
| Link `/src/<sha>/docs/api.md` báo không tìm thấy | Path không tồn tại ở snapshot; sai repo/sha/quyền. | Chạy `git show <sha>:docs/api.md`; kiểm tra URL và quyền. |
| Link theo tên branch `feature/APP-317-api` sai đường dẫn | Tên ref chứa slash tạo ambiguity trong URL tự ghép. | Copy link từ UI hoặc dùng SHA để tránh tự đoán URL. |
| File đổi tên, link cũ lỗi | Path đã thay ở các commit mới. | Sửa index/README và liên kết liên quan; dùng `git log --follow` để lần lịch sử. |
| Link tới dòng cụ thể trỏ sai đoạn | Dòng dịch chuyển trên nhánh động. | Copy link theo commit SHA và chọn dòng đúng trong source view. |
| Link mở được với author nhưng 404/denied với người khác | Repo private, thiếu quyền hoặc workspace/repo đổi. | Xác minh quyền của người đọc; không công khai tài liệu private để né permission. |
| README render khác preview trên máy | Renderer khác nhau, anchor/relative link hoặc extension khác. | Kiểm tra trên Bitbucket và hệ thống publish mục tiêu; hạn chế syntax đặc thù nếu cần di động. |
| Tài liệu có mặt ở PR nhưng không có trên release | PR chưa merge đúng đích, tag trỏ commit cũ hoặc release branch chưa nhận docs. | Kiểm tra SHA/tag và nội dung `git show <tag>:<path>`. |
| PR code xanh nhưng ví dụ API sai | CI chỉ kiểm tra code/file presence, không kiểm tra nội dung docs. | Thêm contract/example tests và reviewer domain. |
| Tài liệu bị lặp giữa README, wiki và Confluence | Không xác định source of truth/owner. | Chọn nguồn chuẩn, link các bản còn lại và ghi ngày/phiên bản áp dụng. |
| Jira issue có PR nhưng không hiện development | Chưa kết nối Jira–Bitbucket, key sai hoặc thiếu quyền. | Kiểm tra tích hợp, issue key và quyền Development panel. |
| Commit SHA link thiếu file vì history rewrite | Commit không còn truy cập hoặc repo di chuyển/quyền thay đổi. | Dùng release artifact/archive được duyệt, giữ record SHA, tránh rewrite nhánh dùng để audit. |
| Docs build chạy trên self-hosted runner bị lỗi quyền | Runner thiếu tài nguyên, scope/secret hoặc môi trường đúng. | Xem log an toàn, kiểm tra runner identity và cấu hình dự án. |
| URL chứa token hoặc cookie bị dán vào Markdown | Copy nhầm URL nhạy cảm hoặc log xác thực. | Thu hồi/rotate credential bị lộ, sửa nội dung và kiểm tra lịch sử đã lan truyền. |

### Khi tài liệu và code mâu thuẫn

Không mặc định “code luôn đúng” hoặc “docs luôn đúng”. **Hợp đồng nghiệp vụ, test được duyệt và phiên bản đang phục vụ** mới là căn cứ kết luận. Có thể code là regression, hoặc docs là lỗi thời. Ghi issue/PR sửa thích hợp và cập nhật cả test lẫn hướng dẫn nếu cần.

## 12. Bài thực hành: Đổi hợp đồng API và chứng minh phiên bản tài liệu

**Bối cảnh:** Repository private **lab** `training-team/checkout-lab` chứa một API giả lập với response:

~~~json
{
  "order_id": "ORD-001",
  "status": "confirmed"
}
~~~

Yêu cầu giả định `APP-317`: bổ sung trường `request_id` để hỗ trợ đối chiếu truy vấn. Nhóm muốn người xem phiên bản cũ thấy đúng response cũ, còn bản mới có tài liệu phản ánh trường mới.

### Phần A — Chuẩn bị

1. Xác nhận có quyền đọc/ghi repository lab, nhánh đích và chính sách PR/merge checks.
2. Tạo `README.md`, `docs/index.md` và `docs/api.md` với nội dung ban đầu (nếu lab đã chuẩn bị sẵn thì không tạo trùng).
3. Commit snapshot ban đầu và ghi **SHA A**. Nếu bài lab sử dụng tag `v1.0.0`, xác minh tag trỏ đúng A.
4. Xem `git show A:docs/api.md` để xác nhận docs cũ mô tả response chưa có `request_id`.

### Phần B — Thay code và docs qua cùng PR

1. Tạo branch `feature/APP-317-request-id` từ nhánh đích đã cập nhật.
2. Sửa code giả lập/test để response có thêm `request_id`.
3. Sửa `docs/api.md`: thêm field, ý nghĩa, ví dụ hợp lệ và ghi chú tương thích nếu có.
4. Nếu README liệt kê trực tiếp các field, cập nhật nội dung/relative link phù hợp.
5. Chạy test và `git diff --check`; kiểm tra các file sẽ stage.
6. Commit có `APP-317` và push branch. Mở PR với Title, mô tả thay đổi, checklist docs, test và người review.
7. Trong Bitbucket PR, reviewer xác nhận code, test và docs khớp; giải quyết comments/tasks và CI trước khi merge.

**Ví dụ response mới mong muốn:**

~~~json
{
  "order_id": "ORD-001",
  "status": "confirmed",
  "request_id": "req-lab-001"
}
~~~

### Phần C — Đối chiếu lịch sử và liên kết

1. Sau merge, xác định **SHA B** trên destination; không giả định SHA branch cũ là SHA merge vì có thể dùng Squash.
2. Chạy `git show A:docs/api.md` và `git show B:docs/api.md`; ghi khác biệt.
3. Tạo link Bitbucket source theo **SHA A** và **SHA B** tới `docs/api.md` bằng URL chính xác; mở thử cả hai.
4. Tạo link theo nhánh đích hiện tại, so sánh sau khi một commit docs-only khác được merge.
5. Nếu lab có release tag, đối chiếu `git rev-list -n 1 <tag>` với SHA version tương ứng.
6. Mở PR và Jira Development panel nếu site đã kết nối; xác nhận các liên kết issue/commit/PR.
7. Nếu Jira chưa được tích hợp, ghi **NOT RUN** cho bước Jira, không tự nhận là đã liên kết.

### Phần D — Giám sát và chất lượng

1. Kiểm tra PR có file docs và những kiểm tra CI liên quan.
2. Chạy thử internal relative links từ README trên Bitbucket.
3. Thử một URL cố ý sai path trong tài liệu lab và ghi cách phát hiện link hỏng.
4. Nếu có external docs publishing pipeline, đối chiếu commit SHA/tag và build; **không deploy production**.
5. Ghi owner tài liệu và quy tắc cập nhật khi thay API lần tiếp theo.

### Mẫu báo cáo

~~~text
Workspace / Repository: ...
Jira work item: APP-317 / Không có tích hợp
Branch nguồn -> đích: ...
PR URL / trạng thái: ...
Commit SHA A (docs cũ): ...
Commit SHA B (docs mới trên destination): ...
Đường dẫn tài liệu: docs/api.md
Link theo branch: ...
Link theo SHA A: ...
Link theo SHA B: ...
Tag đã đối chiếu (nếu có): ...
So sánh nội dung tại A/B: ...
Code/API test thực tế: PASS / FAIL / NOT RUN
Link render và quyền truy cập: PASS / FAIL / NOT RUN
Pipelines/merge checks: ...
Reviewer docs/domain: ...
Thông tin có nhạy cảm không: ...
Owner và thời điểm cần cập nhật tiếp: ...
Blockers và hành động tiếp theo: ...
~~~

### Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Cùng nguồn phiên bản** | Code, test và tài liệu mới được review trong PR phù hợp. |
| **Link chính xác** | Có link theo branch và hai link theo SHA, chứng minh nội dung khác nhau như dự kiến. |
| **Truy vết** | Ghi được issue/PR, SHA A/B, nhánh đích và tag nếu có. |
| **Review tài liệu** | Người phù hợp xác nhận request/response, lệnh và ví dụ đều đúng. |
| **CI/checks** | Biết giới hạn của file-presence/lint và kiểm tra hành vi thực tế khi yêu cầu. |
| **Release applicability** | Phân biệt docs cho development với docs cho bản đã phát hành. |
| **An toàn** | Không dùng repo production, không lộ secret hoặc cấp quyền ngoài phạm vi. |
| **Hậu kiểm** | Có owner, bước xử lý link hỏng và lịch cập nhật docs khi code đổi. |

## 13. Ghi nhớ

- **Docs-as-code** giúp tài liệu và mã nguồn cùng đi qua **Git commit, PR, review và CI**; một snapshot có thể được tra cứu lại theo SHA.
- **Link theo branch** thuận tiện cho hướng dẫn hiện tại nhưng **nội dung thay đổi**; **link theo commit SHA** ổn định ở snapshot, còn **tag** phục vụ version phát hành khi được giữ bất biến.
- Cấu trúc URL source của Bitbucket Cloud có phần **`/src/<commitish>/<file_path>`**; với branch có dấu slash nên **copy URL từ UI hoặc dùng SHA**, không tự ghép bừa.
- PR nên có **code + test + docs** khi thay đổi hành vi ảnh hưởng người đọc; docs-only PR vẫn cần đúng quy trình review.
- Jira key hỗ trợ **truy vết công việc** khi Bitbucket đã tích hợp Jira, nhưng **không thay commit SHA/tag** trong hồ sơ phiên bản.
- Pipelines có thể phát hiện file thiếu, cú pháp và link hỏng, nhưng **người review domain** vẫn cần xác nhận tài liệu đúng về kỹ thuật, vận hành và bảo mật.
- Một PR đã merge hoặc một tài liệu ở `main` **không đồng nghĩa** version đó đã được triển khai production; luôn đối chiếu release tag/SHA và artifact.

## Tài liệu tham khảo chính thức

- [Atlassian — README content](https://support.atlassian.com/bitbucket-cloud/docs/readme-content/)
- [Atlassian — Add, edit, and commit to source files](https://support.atlassian.com/bitbucket-cloud/docs/add-edit-and-commit-to-source-files/)
- [Atlassian — Hyperlink to source code in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/hyperlink-to-source-code-in-bitbucket/)
- [Atlassian — Create or edit a wiki page](https://support.atlassian.com/bitbucket-cloud/docs/create-or-edit-a-wiki-page/)
- [Atlassian — Pull Request templates in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/pull-request-templates-in-bitbucket-cloud/)
- [Atlassian — Use Jira Cloud with Bitbucket](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/)
- [Atlassian — Reference work items in your development spaces](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Git — git-show](https://git-scm.com/docs/git-show)
- [Git — git-log](https://git-scm.com/docs/git-log)
- [Git — git-rev-parse](https://git-scm.com/docs/git-rev-parse)
