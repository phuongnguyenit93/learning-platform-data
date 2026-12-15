# Cấu hình branching model và quy ước tên nhánh

## 1. Mục tiêu bài học

Khi nhiều người cùng phát triển một repository Git trên **Bitbucket Cloud**, nếu mỗi thành viên tạo nhánh theo một kiểu riêng, nhóm sẽ khó xác định nhánh nào dùng để phát triển tính năng, sửa lỗi, chuẩn bị phát hành hoặc sửa lỗi khẩn cấp trên production. Một **branching model** thống nhất giúp Bitbucket gợi ý loại nhánh, tiền tố đặt tên và nhánh nguồn/đích phù hợp khi tạo nhánh hoặc pull request (PR). Quy ước tên nhánh giúp đồng nghiệp, người review, Bitbucket Pipelines và công cụ tích hợp như Jira nhận diện thay đổi dễ hơn.

Bài thuộc chương **Nhánh và fork** của module cộng tác phát triển trên Bitbucket. Sau bài học, bạn có thể:

- Phân biệt **branch**, **branching model**, **default branch**, **branch restrictions** và **merge checks**.
- Chọn mô hình phù hợp giữa nhánh tích hợp đơn giản và mô hình có `develop`, `release`, `hotfix`.
- Thiết lập branching model ở **repository** hoặc **project** trên Bitbucket Cloud, đúng quyền quản trị.
- Định nghĩa quy ước tên nhánh ngắn, nhất quán, có thể gắn **Jira issue key**.
- Tạo nhánh qua giao diện Bitbucket hoặc Git CLI, kiểm tra tên hợp lệ và mở PR tới đúng đích.
- Kiểm tra sự tương thích giữa quy ước nhánh với branch restrictions, merge checks, Pipelines và các hệ thống tự động hóa.

> **Phạm vi:** Các hướng dẫn giao diện dành cho **Bitbucket Cloud** tại https://bitbucket.org, không áp dụng nguyên xi cho Bitbucket Data Center. Tên nút có thể khác khi Atlassian cập nhật giao diện. Tên repository, project, workspace, Jira issue và phiên bản trong ví dụ đều là giả định.

## 2. Hiểu đúng vai trò của branching model

### 2.1. Nhánh Git và mô hình nhánh

**Branch** là một tên tham chiếu tới chuỗi commit trong Git. Ví dụ, `main` giữ bản tích hợp chính và `feature/APP-123-search` giữ các commit phát triển chức năng tìm kiếm. Các nhánh nằm trong cùng một repository; một **fork** là bản sao repository độc lập, có thể thuộc người hoặc workspace khác. Branching model của một repo không tự biến các fork thành nhánh.

**Branching model** trên Bitbucket là cấu hình mô tả **vai trò và mẫu tiền tố nhánh**, giúp giao diện có các lựa chọn như `Feature`, `Release`, `Hotfix` khi tạo nhánh, cũng như gợi ý nhánh nguồn/đích cho workflow tạo PR. Nó không tự tạo một lịch sử Git mới hay bắt mọi người phải dùng chính xác một cú pháp khi gõ lệnh Git CLI.

| Khái niệm | Dùng để làm gì? | Ví dụ |
| --- | --- | --- |
| **Default branch** | Nhánh mặc định khi mở source/clone theo thiết lập Git và repository. | `main` |
| **Development branch** trong branching model | Nhánh tích hợp thường xuyên cho feature và đích PR mặc định trong workflow. | `main` hoặc `develop` |
| **Production branch** | Nhánh đại diện mã được phát hành theo quy trình của đội. | `main` trong mô hình Gitflow |
| **Branch type/prefix** | Phân loại và gợi ý cách đặt tên khi tạo nhánh. | `feature/`, `release/` |
| **Branch restriction/permission** | Điều khiển ai được ghi, merge, xóa hoặc viết lại lịch sử trên nhánh/tên mẫu. | Chặn push trực tiếp vào `main` |
| **Merge checks** | Kiểm tra approvals, tasks, build và điều kiện khác trước merge. | Yêu cầu build thành công |
| **Pipelines branch rule** | Chọn công việc CI/CD chạy dựa trên tên nhánh/PR. | Pipeline cho `release/*` |

**Điểm cốt lõi:** Chọn `feature/` trong branching model giúp người dùng tạo nhánh nhất quán. Nếu cần **bắt buộc** tuân thủ giới hạn push/merge, phải cấu hình **branch restrictions** tương ứng. Nếu cần kiểm thử trước merge, phải cấu hình **merge checks** và pipeline riêng; chỉ bật branching model không tạo ra các biện pháp bảo vệ đó.

### 2.2. Hai luồng Git thường gặp

**Luồng A — phát triển trên một nhánh chính, PR ngắn hạn (trunk-based/feature branching đơn giản):**

~~~mermaid
flowchart LR
  M["main: nhánh tích hợp"] --> F1["feature/APP-123-search"]
  M --> F2["fix/APP-124-typo"]
  F1 -->|"PR + review + CI"| M
  F2 -->|"PR + review + CI"| M
  M -->|"Tag + triển khai"| P["Phát hành"]
~~~

Phù hợp khi nhóm tích hợp và phát hành thường xuyên; `main` là nhánh ổn định, các feature branch có vòng đời ngắn. Nếu áp dụng kiểu này, chọn **development branch** phù hợp với `main`; việc phát hành có thể dựa vào tag/deployment riêng và cần được thống nhất khi cấu hình production branch trong Bitbucket.

**Luồng B — Gitflow rút gọn với nhánh tích hợp và nhánh phát hành:**

~~~mermaid
flowchart TD
  MAIN["main: production"] --> DEV["develop: phát triển"]
  DEV --> FEAT["feature/APP-123-search"]
  FEAT -->|"PR"| DEV
  DEV --> REL["release/2.4.0"]
  REL -->|"PR kiểm thử phát hành"| MAIN
  REL -->|"Đồng bộ điều chỉnh release"| DEV
  MAIN --> HOT["hotfix/OPS-45-timeout"]
  HOT -->|"PR khẩn cấp"| MAIN
  HOT -->|"Đưa bản sửa quay lại"| DEV
~~~

Phù hợp với đội có chu kỳ release rõ và cần cách tách mã đang phát triển với mã đã triển khai. Đội phải xác định cách đưa sửa lỗi từ `release`/`hotfix` quay lại `develop` để tránh thất lạc thay đổi. Các mũi tên biểu diễn chính sách mong muốn; Git không tự thực hiện merge chỉ vì chọn branching model.

| Tiêu chí | Luồng một nhánh tích hợp | Luồng `main` + `develop` |
| --- | --- | --- |
| Nhánh dài hạn | Thường `main` | `main` và `develop` |
| Đích PR feature | `main` | `develop` |
| Cách phát hành | Từ commit/tag trên `main` theo pipeline | Từ `release` tới `main`, sau đó đồng bộ lại |
| Độ phức tạp | Thấp, ít thao tác merge bổ sung | Cao hơn, cần quản lý các nhánh release/hotfix |
| Phù hợp | Triển khai liên tục, feature branch ngắn | Release định kỳ, có giai đoạn ổn định riêng |

Đội nên chọn **một luồng chính** trước khi cấu hình, tránh đặt tên `develop` trên giao diện nhưng lại luôn mở PR vào `main` theo thói quen.

## 3. Các loại nhánh được Bitbucket Cloud hỗ trợ

Trong branching model của Bitbucket Cloud, các loại phổ biến được Atlassian mô tả như sau:

| Branch type | Mục đích | Tiền tố gợi ý | Ví dụ |
| --- | --- | --- | --- |
| **Development** | Tích hợp công việc feature, thường là đích PR. | Tên nhánh cụ thể, thường `main` hoặc `develop` | `develop` |
| **Production** | Đại diện dòng mã phát hành. | Tên nhánh cụ thể theo nhóm | `main` |
| **Feature** | Tính năng hoặc cải tiến thông thường. | `feature/` | `feature/APP-123-search` |
| **Release** | Chuẩn bị một phiên bản/nhánh bảo trì. | `release/` | `release/2.4.0` |
| **Bugfix** | Sửa lỗi trong luồng release/ổn định phiên bản. | `bugfix/` | `bugfix/APP-124-fix-login` |
| **Hotfix** | Sửa khẩn cấp lỗi trên production. | `hotfix/` | `hotfix/OPS-45-timeout` |

Theo tài liệu Atlassian, **tiền tố của Feature, Release, Bugfix, Hotfix có thể điều chỉnh**, còn Development/Production là các nhánh được chọn theo tên cụ thể, không phải mẫu tiền tố cần đổi. Đừng hiểu mọi nhánh tên `bugfix/...` đều mặc định có đặc quyền khác `feature/...`: chính sách quyền phải cấu hình riêng.

**Phân biệt Bugfix và Hotfix:** Nhóm có thể thống nhất `bugfix/` cho lỗi phát hiện trước khi release và `hotfix/` cho lỗi đã ảnh hưởng môi trường đang chạy. Nếu nhóm phát hành liên tục trên `main`, có thể không cần dùng `release/` hay `bugfix/`; đừng kích hoạt nhiều loại chỉ vì Bitbucket cho phép.

## 4. Thiết kế quy ước tên nhánh của nhóm

### 4.1. Mẫu đề xuất

Một mẫu dễ đọc, dễ tìm kiếm và có liên kết công việc:

~~~text
<branch-type>/<JIRA-KEY>-<short-description>
~~~

Ví dụ hợp lệ theo quy ước:

~~~text
feature/APP-123-add-search-filter
bugfix/APP-124-fix-validation
hotfix/OPS-45-retry-timeout
release/2.4.0
feature/add-search-filter
~~~

Trong đó:

- **Branch type** cho biết ý nghĩa thay đổi, dùng tiền tố được nhóm cấu hình trong branching model.
- **Jira issue key** như `APP-123` nên giữ đúng ký tự và mã issue thật nếu dự án có Jira liên kết; không tự bịa mã hoặc dùng issue của dự án khác. Nếu không dùng Jira, có thể chọn `feature/add-search-filter` hoặc dùng ID của hệ thống quản lý công việc thực tế.
- **Short description** nên là 2–6 từ ASCII không dấu, phân cách bằng dấu gạch ngang `-`, mô tả một mục tiêu rõ ràng.
- **Phiên bản release** nên theo quy ước phát hành của nhóm, ví dụ `release/2.4.0`; tránh đặt một release branch có ý nghĩa không xác định như `release/new`.

Mẫu đơn giản không có Jira cũng có thể dùng:

~~~text
feature/add-search-filter
fix/timeout-on-checkout
docs/update-onboarding
chore/refresh-dependencies
~~~

**Lưu ý:** `fix/`, `docs/` và `chore/` là **quy ước bổ sung do nhóm tự đặt**. Chúng không mặc nhiên là những loại mặc định trong branching model của Bitbucket. Nếu muốn giao diện Bitbucket nhận diện một loại, hãy kiểm tra loại nhánh mà UI thực tế hỗ trợ và tiền tố đã cấu hình; còn quy ước bổ sung có thể được nhóm ghi trong CONTRIBUTING/README hay CI lint.

### 4.2. Tiêu chí tên nhánh tốt

| Nguyên tắc | Nên làm | Tránh |
| --- | --- | --- |
| Dễ hiểu | `feature/APP-123-search-filter` | `feature/update`, `test1` |
| Có mục tiêu | Một nhánh cho một nhiệm vụ hoặc nhóm thay đổi liên quan | Gộp nhiều feature không liên quan vào một tên |
| Nhất quán | Dùng tiền tố thống nhất `feature/` hoặc `hotfix/` | `feat/` và `feature/` lẫn lộn khi chưa thống nhất |
| Phù hợp Git | Chữ, số, `-`, `/`, `.` trong những vị trí hợp lệ | Dấu cách, ký tự lệnh shell hoặc chuỗi ref không hợp lệ |
| Dễ tự động hóa | Tên dự đoán được cho CI và review | Tên đổi liên tục hoặc đụng với pattern bảo vệ |
| Không rò rỉ dữ liệu | Mã issue/miêu tả chung | Mật khẩu, token, tên khách hàng nhạy cảm trong tên nhánh |

Tên nhánh là một phần có thể xuất hiện trên PR, log build, URL, webhook payload và thông báo nhóm. Tránh đưa thông tin nhạy cảm vào tên vì việc **xóa branch không đảm bảo xóa dấu vết khỏi toàn bộ tích hợp và log đã nhận sự kiện**.

### 4.3. Quy tắc Git và cách xác minh trước khi tạo

Tên nhánh phải là một **Git ref hợp lệ**. Git từ chối nhiều ký tự/mẫu như khoảng trắng, `~`, `^`, `:`, `?`, `*`, `[`, chuỗi `..`, `@{`, hoặc tên thành phần kết thúc bằng `.lock`. Không đặt tên bắt đầu bằng dấu `-` hay có dấu `/` ở đầu/cuối. Tránh tạo hai nhánh có tiền tố xung đột kiểu `feature` và `feature/APP-123` trên cùng ref namespace.

Kiểm tra trên máy:

~~~bash
git check-ref-format --branch "feature/APP-123-add-search-filter"
git check-ref-format --branch "feature/APP-123 add search"
~~~

Lệnh đầu phải thành công; lệnh thứ hai bị từ chối vì có khoảng trắng. Nếu script tự động sinh branch từ tiêu đề Jira, hãy chuyển ký tự không phù hợp sang dạng an toàn và **kiểm tra kết quả cuối**, thay vì ghép nguyên tiêu đề vào lệnh shell.

**Git cho phép** nhiều tên khác với quy ước đội; chẳng hạn `experiment-x` có thể hợp lệ về cú pháp. `git check-ref-format` chỉ kiểm tra **tính hợp lệ Git**, không tự kiểm tra compliance với branching model của đội.

### 4.4. Liên kết Jira và tính truy vết

Nếu Bitbucket Cloud được kết nối với Jira, tạo nhánh trực tiếp từ một Jira work item/issue có thể đưa người dùng tới màn hình tạo branch trong Bitbucket, gợi ý type/name theo mô hình đã cấu hình. Đặt Jira key đúng trong tên nhánh giúp người review dễ liên hệ branch, commit và PR tới công việc tương ứng. Kết nối tích hợp và quy tắc nhận diện thực tế tùy cách Jira/Bitbucket đã được cấu hình; không giả định chỉ đặt tên là đủ để thiết lập liên kết khi hai hệ thống chưa được tích hợp.

## 5. Cấu hình branching model ở mức repository

Người thực hiện cần **quyền Repository admin**. Ví dụ có workspace `acme-dev`, project `APP` và repository `checkout-api`. Nhóm chọn mô hình có nhánh phát triển `develop` và nhánh sản xuất `main`.

### Bước 1: Kiểm tra dữ liệu hiện có

1. Mở đúng repository trong Bitbucket Cloud.
2. Vào **Branches** để xác nhận các nhánh thực tế đang có, nhất là `develop` và `main`.
3. Kiểm tra **Repository settings** và nhánh mặc định hiện tại. Nếu dự án chưa có `develop`, cần tạo nhánh thực sự theo quy trình Git trước khi chọn nó trong branching model.
4. Xác định trước mô hình sẽ dùng, các branch type cần bật và tiền tố chính xác của từng loại.
5. Kiểm tra quyền quản trị và các rule branch restriction/Pipelines đang có để tránh cấu hình mới mâu thuẫn.

### Bước 2: Mở và lưu cấu hình

1. Từ tên repository ở thanh bên, chọn **More actions (⋯) → Settings**.
2. Dưới **Workflow**, chọn **Branching model**.
3. Chọn **development branch** và **production branch** theo kế hoạch của nhóm, ví dụ `develop` và `main`.
4. Chọn các loại nhánh cần cung cấp, chẳng hạn **Feature, Release, Bugfix, Hotfix**.
5. Kiểm tra hoặc chỉnh các prefix, ví dụ `feature/`, `release/`, `bugfix/` và `hotfix/`, rồi chọn **Save**.
6. Tải lại trang cấu hình để xác nhận những lựa chọn đã lưu đúng.

Tài liệu chính thức: [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/).

### Bước 3: Thử tạo branch qua giao diện

1. Trở lại repository và chọn **Create → Branch**.
2. Chọn **Type: Feature** nếu mô hình đang bật.
3. Chọn nhánh bắt đầu đúng theo workflow, ví dụ `develop`.
4. Nhập tên mô tả theo quy ước (UI có thể tự ghép prefix), chẳng hạn `APP-123-add-search-filter`.
5. Kiểm tra tên **đầy đủ** mà UI chuẩn bị tạo: `feature/APP-123-add-search-filter`; chọn **Create**.
6. Mở **Branches** để xác nhận nhánh tồn tại và có tên đúng.

Nếu Bitbucket báo tên đã tồn tại hoặc không hợp lệ, chọn tên khác phù hợp và kiểm tra có ref trùng prefix. Bitbucket có thể thay ký tự không phù hợp khi tạo từ UI/Jira; **đọc lại tên nhánh được tạo**, không dựa vào tên ban đầu đã gõ.

### Bước 4: Xác minh ý nghĩa của cấu hình

Trên trang tạo PR, kiểm tra Bitbucket gợi ý source/destination theo workflow; **vẫn phải xác nhận nhánh đích bằng mắt**. Với Gitflow ví dụ, PR từ `feature/APP-123-add-search-filter` thường vào `develop`, không vào `main`. Việc gợi ý không đồng nghĩa PR sẽ được tạo hoặc merge tự động.

Nếu nhóm áp dụng một nhánh chính duy nhất, development branch có thể là `main`; cần đặt mục tiêu production trong mô hình và phương thức deploy cho nhất quán với hướng dẫn triển khai của nhóm.

## 6. Cấu hình branching model ở mức project

Nếu nhiều repository trong cùng project dùng chung một workflow, nên cấu hình ở project để nhóm có một chuẩn chung.

### 6.1. Quyền và quy trình

Theo hướng dẫn Atlassian hiện hành, **chỉ Workspace admin** có quyền cấu hình **branching model của project**. Đừng suy từ việc có quyền Repo admin rằng bạn có thể thay quy ước cho mọi repo thuộc project.

1. Vào **Projects** của workspace và mở project mong muốn, ví dụ `APP`.
2. Bên cạnh tên project ở thanh bên, chọn **More actions (⋯) → Settings**.
3. Trong **Workflow**, chọn **Branching model**.
4. Chọn development/production branch, loại nhánh và prefix phù hợp với cách làm việc chung.
5. Chọn **Save** rồi xem lại cấu hình.

Tài liệu: [Atlassian — Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/).

### 6.2. Chọn project hay repository?

| Tình huống | Mức cấu hình nên cân nhắc | Điều cần xác minh |
| --- | --- | --- |
| Năm service cùng release theo mô hình Gitflow | **Project** | Có nhánh `develop`/`main` tương ứng ở các repo và chính sách đồng nhất. |
| Một repo thử nghiệm triển khai liên tục, khác các repo khác | **Repository** | Các lựa chọn thực tế và việc kế thừa model từ project; quyền quản trị repo. |
| Tổ chức có hàng chục project khác workflow | **Project theo nhóm sản phẩm** | Tránh ép một workflow duy nhất lên repo không phù hợp. |
| Nhóm chỉ muốn ngăn push vào `main` | **Branch restrictions** | Branching model đơn lẻ không phải công cụ enforcement. |

Nếu repository hiển thị một mô hình được kế thừa từ project, hãy kiểm tra giao diện xem đang sử dụng cấu hình project hay tùy chỉnh riêng; thống nhất việc override với người phụ trách project. Không nên cấu hình lệch chỉ để tiện một PR rồi quên đưa quy tắc về chuẩn chung.

### 6.3. Chọn hành vi mặc định khi merge PR: xóa source branch

Bitbucket Cloud cho phép admin chọn **Delete source branch by default** tại phần branching model của project/repository:

- **Off:** checkbox xóa source branch sau merge không được chọn mặc định; tài liệu Atlassian ghi đây là trạng thái mặc định.
- **On:** checkbox được chọn mặc định cho **PR tạo mới** sau khi bật, nhưng người merge có thể thay đổi lựa chọn nếu được phép.

Tùy chọn này không áp dụng ngược cho PR đã tồn tại trước đó; cũng không áp dụng nếu branch permission cấm xóa nhánh. Xóa nhánh **remote** sau merge không xóa nhánh **local** trên máy đồng đội và không thay thế kiểm tra rằng thay đổi đã có trên nhánh đích.

Với `feature/` ngắn hạn, có thể bật On nếu đội đồng ý. Với `release/`, `main`, `develop` hay nhánh bảo trì dài hạn, cần bảo vệ khỏi xóa ngoài ý muốn.

## 7. Tạo và sử dụng nhánh đúng mô hình qua Git CLI

### 7.1. Trường hợp tạo feature branch ở local

Giả sử repo được clone về máy, Git/SSH hoặc HTTPS đã xác thực, nhánh tích hợp là `develop`:

~~~bash
git switch develop
git pull --ff-only origin develop
git switch -c feature/APP-123-add-search-filter
git branch --show-current
~~~

Nếu `develop` chưa tồn tại ở local nhưng có trên remote, dùng `git fetch origin` rồi checkout/switch theo Git hiện có; không tạo một `develop` hoàn toàn mới từ nhánh sai. Ví dụ:

~~~bash
git fetch origin
git switch --track origin/develop
~~~

Sau khi chỉnh sửa, test và kiểm tra diff:

~~~bash
git status
git diff
git diff --check
git add src/search-filter.js
git diff --cached
git commit -m "feat: add search filter (APP-123)"
git push -u origin feature/APP-123-add-search-filter
~~~

**Các file và commit message chỉ là ví dụ.** Chỉ stage file thật sự được giao; với repo không có `src/search-filter.js` thì thay bằng file thực tế. Không đưa secret, dữ liệu khách hàng hoặc file ngoài phạm vi vào commit.

### 7.2. Trường hợp branch đã được tạo trên Bitbucket/Jira

Khi đồng đội hoặc người học đã dùng **Create → Branch** ở web, branch tồn tại trên remote; hãy **fetch và switch tới branch đó**, thay vì tạo thêm một branch có cùng tên từ cơ sở khác.

~~~bash
git fetch origin
git switch --track origin/feature/APP-123-add-search-filter
git branch -vv
~~~

Sau khi checkout thành công, có thể commit và `git push` theo upstream. Nếu local branch đã tồn tại, chuyển bằng `git switch feature/APP-123-add-search-filter`; không cần chạy `--track` lần nữa.

### 7.3. Mở PR và xác minh nhánh đích

Trên Bitbucket Cloud:

1. Chọn **Create → Pull request** hoặc mở mục **Pull requests** rồi tạo PR theo UI.
2. Đặt **source** là `feature/APP-123-add-search-filter` và **destination** là `develop` cho ví dụ Gitflow, hoặc `main` cho mô hình một nhánh.
3. Ghi mục đích, Jira key nếu có, danh sách thay đổi, test đã chạy và người review.
4. Xem tab **Diff/Commits**, kiểm tra không có thay đổi ngoài phạm vi.
5. Chờ code review, merge checks và Pipelines theo chính sách trước khi merge.

**Branch type không thay cho đích PR:** Dù Bitbucket đưa ra gợi ý theo branching model, người tạo PR vẫn phải kiểm tra source/destination cuối cùng để tránh merge feature trực tiếp vào nhánh production trong workflow nhiều nhánh.

## 8. Dùng branch restrictions để bảo vệ workflow

### 8.1. Branching model chỉ phân loại; branch restrictions thực thi quyền

Ở **Repository settings → Workflow → Branch restrictions**, người quản trị có thể đặt rule theo **tên nhánh**, **mẫu tên** hoặc **branch type** đã cấu hình. Cấp project cũng có **Branch restrictions** để áp dụng thống nhất cho các repository trong project.

Ví dụ bộ chính sách nhóm:

| Nhánh hoặc mẫu | Quy định mong muốn | Cách thực hiện |
| --- | --- | --- |
| `main` | Chỉ nhóm release có quyền merge; hạn chế push trực tiếp. | Branch restriction cho `main`. |
| `develop` | Developer mở PR vào đây; hạn chế push trực tiếp nếu nhóm yêu cầu. | Branch restriction cho `develop`. |
| `release/*` | Chỉ maintainer/release manager được sửa và merge. | Rule theo branch type hoặc mẫu tên, tùy khả năng UI. |
| `feature/*` | Developer được push branch của mình; PR phải qua review. | Repo Write permission cùng review/merge checks. |
| `hotfix/*` | Chỉ người được giao xử lý production hotfix. | Quyền và quy trình phê duyệt hotfix theo nhóm. |

Trong giao diện Cloud, bước chung là chọn **Add a branch restriction**, chỉ định branch hoặc pattern và cấu hình **Write access**, **Merge access via pull requests** cùng các điều kiện liên quan. Kiểm tra toàn bộ rule trùng nhau; mẫu `*` có thể cùng tác động với rule `main`, nên không đoán rằng rule mới nhất tự ghi đè tất cả rule cũ.

Nguồn: [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/), [Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/).

### 8.2. Merge checks khác branch restrictions

**Branch restrictions** giới hạn ai có thể push/merge/đổi nhánh; **merge checks** đặt điều kiện cho PR (ví dụ đã có approvals, không có unresolved tasks hoặc build thành công). Một số check có thể ở mức **khuyến nghị**, còn chế độ **ngăn merge khi check chưa đạt** phụ thuộc tính năng/gói dịch vụ, chẳng hạn Bitbucket Premium.

Ví dụ nhánh `main` cần:

1. Người merge thuộc nhóm được cấp quyền.
2. PR đã được review theo số lượng yêu cầu.
3. Pipeline test cho commit mới nhất đạt trạng thái thành công.
4. Các task review quan trọng đã giải quyết.

Kiểm tra trong trang PR xem hệ thống đang **gợi ý** hay **bắt buộc** điều kiện. Đừng khẳng định nhánh được bảo vệ đầy đủ chỉ vì một check đang hiển thị cảnh báo.

### 8.3. Cách kiểm thử hiệu lực trên repo lab

1. Chuẩn bị repo **private thử nghiệm** với nhánh `main` hoặc `develop` và hai tài khoản được ủy quyền: developer, maintainer.
2. Xác nhận developer có Write ở repository, nhưng branch restriction ngăn push trực tiếp tới nhánh bảo vệ.
3. Developer tạo `feature/APP-123-add-search-filter` và push một commit test không nhạy cảm.
4. Mở PR vào đúng đích; xác minh restriction/merge checks được hiển thị.
5. Maintainer review và merge khi điều kiện cho phép; xác minh commit đã xuất hiện trên đích.
6. Ghi kết quả thực tế với danh tính, branch và rule cụ thể; dọn branch test theo quy trình nhóm.

Không chạy một lần push thử nghiệm vào `main` của production hoặc dùng `git push --force` để chứng minh rule từ chối. Nếu thiếu quyền để kiểm thử, ghi **NOT RUN** thay cho kết luận chắc chắn.

## 9. Kết nối naming convention với Bitbucket Pipelines

Branching model hỗ trợ con người phân loại branch. **Bitbucket Pipelines** đọc cấu hình `bitbucket-pipelines.yml` trong repository, có thể chạy theo tên branch/PR hoặc điều kiện khác. Hai hệ thống **không tự động đồng bộ quy tắc** chỉ vì có cùng prefix.

Ví dụ pipeline tối giản **chỉ in thông báo** để minh họa các nhánh được chọn; nhóm phải thay lệnh bằng build/test thật và kiểm tra cấu hình theo công nghệ dự án:

~~~yaml
pipelines:
  branches:
    main:
      - step:
          name: Test main
          script:
            - echo "Run checks for main"
    "release/*":
      - step:
          name: Test release branches
          script:
            - echo "Run checks for release"
  pull-requests:
    "**":
      - step:
          name: Check pull requests
          script:
            - echo "Validate PR changes"
~~~

**Đây chỉ là ví dụ:** Chạy được pipeline cần Bitbucket Pipelines được bật, cấu hình hợp lệ trong repo và runner/khả năng chạy phù hợp. Build status của PR chỉ có ý nghĩa đối với merge check nếu rule đang xét đúng build/status cần thiết.

Khi đổi tiền tố `release/` thành `rel/` trong branching model, cần rà soát:

- Pattern dưới `pipelines: branches:`, các job CI/CD bên ngoài và quy tắc deployment.
- Branch restrictions, reviewers và các merge checks áp dụng theo loại nhánh hoặc pattern.
- Webhook receiver, automation, script release và dashboard phụ thuộc tên branch.
- Quy trình tạo branch từ Jira hoặc IDE và tài liệu hướng dẫn cho người mới.

Không giả định sửa prefix trong giao diện sẽ tự **đổi tên những branch Git đã tồn tại** hoặc cập nhật tất cả pipeline. Đổi tên branch là thay đổi riêng, có thể ảnh hưởng PR, bản clone của đồng nghiệp và đường dẫn tích hợp; cần kế hoạch phối hợp trước khi thực hiện.

## 10. Lỗi thường gặp và cách chẩn đoán

| Tình huống | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Không thấy **Branching model** | Tài khoản không có quyền admin hoặc đang ở trang nhầm cấp repository/project. | Kiểm tra quyền, mở đúng **Settings → Workflow → Branching model**. |
| Project admin không lưu được model cấp project | Tài liệu Cloud hiện yêu cầu **Workspace admin** cho thao tác này. | Nhờ workspace admin cấu hình project; repo admin có thể quản lý ở repo theo quyền. |
| UI không gợi ý prefix mong đợi | Type bị tắt, cấu hình chưa lưu hoặc repo dùng cấu hình khác với project. | Xác nhận type/prefix trên model hiệu lực, tạo branch test qua UI. |
| Branch từ Jira không xuất hiện đúng tên | Kết nối Jira/Bitbucket chưa hoàn chỉnh hoặc tên chứa ký tự phải chuẩn hóa. | Kiểm tra tích hợp, Jira key, tên nhánh thực sự được tạo. |
| `fatal: ... is not a valid branch name` | Tên vi phạm quy tắc Git ref. | Chạy `git check-ref-format --branch` và sửa tên. |
| `cannot lock ref ... 'feature' exists` | Có branch `feature` xung đột với namespace `feature/...`. | Kiểm tra ref trên repo; đổi tên theo kế hoạch, không xóa bừa branch đang được dùng. |
| Git CLI tạo tên không theo tiền tố | Branching model hỗ trợ quy ước/gợi ý; CLI vẫn tạo Git ref hợp lệ theo lệnh. | Đào tạo nhóm, thêm kiểm tra convention ở CI/quy trình nếu cần enforce. |
| Push được feature nhưng không push `main` | Branch restriction bảo vệ nhánh đích. | Đưa thay đổi qua PR theo chính sách; không tìm cách vượt rule. |
| PR tự chọn sai destination | Development branch trong model khác kỳ vọng hoặc người dùng đã chọn nhánh khác. | Kiểm tra source/destination thủ công trước tạo PR. |
| PR cảnh báo thiếu approvals nhưng vẫn merge được | Check có thể ở chế độ recommend, chưa enforce. | Kiểm tra tính năng/gói và cấu hình merge checks. |
| Pipeline release không chạy | Prefix đổi, tên branch không khớp pattern hoặc pipeline chưa bật. | Đối chiếu branch thực tế với `bitbucket-pipelines.yml` và trạng thái pipeline. |
| Xóa branch sau merge không như mong muốn | Tùy chọn delete-by-default chưa bật, chỉ áp dụng PR mới hoặc bị branch permission chặn. | Kiểm tra model, PR đã tạo lúc nào và quy tắc xóa nhánh. |
| Source branch đã xóa remote nhưng vẫn có local | Xóa nhánh trên Bitbucket không xóa local. | Sau khi xác nhận đã merge, dọn local an toàn và cập nhật remote-tracking refs. |

## 11. Bài thực hành: Chuẩn hóa nhánh cho nhóm phát triển

**Bối cảnh:** Một nhóm làm ứng dụng bán hàng có workspace `acme-dev`, project `APP`, repository private `checkout-api`. Nhóm đang dùng hai nhánh dài hạn: `main` chứa mã đã phát hành, `develop` là nhánh tích hợp. Thành viên mới thường tạo branch như `task1`, `bugfix-login` hoặc `new-feature`. Các tên này khó truy vết và pipeline release chưa thống nhất.

**Nhiệm vụ:**

1. Ghi nhận default branch thực tế, danh sách nhánh đang có và những nhánh dài hạn cần bảo vệ.
2. Chọn mô hình **Gitflow rút gọn**: development là `develop`, production là `main`; dùng Feature, Release, Bugfix, Hotfix.
3. Đề xuất prefix `feature/`, `release/`, `bugfix/`, `hotfix/` và quy tắc `<type>/<JIRA-KEY>-<description>` khi có Jira.
4. Với tài khoản có quyền admin, cấu hình model ở **repository lab** và thử **Create → Branch** loại Feature với tên `APP-123-add-discount` từ `develop`. Nếu được phân công chuẩn hóa toàn project, nhờ **Workspace admin** cấu hình mức project.
5. Trên máy, xác nhận tên bằng `git check-ref-format --branch`, fetch branch được tạo hoặc tạo branch riêng nếu chưa tồn tại, sau đó push một commit mẫu.
6. Mở PR với source `feature/APP-123-add-discount` và destination `develop`. Ghi lại gợi ý của UI và xác minh đích chính xác.
7. Xem/thiết kế branch restrictions cho `main`, `develop`, `release/*`; phân biệt rule quyền với merge checks.
8. Kiểm tra cấu hình Pipelines có pattern cho `release/*` và PR theo yêu cầu nhóm (không chạy deploy production trong bài lab).
9. Sau khi được review và merge ở repo lab, xác nhận source branch có được chọn xóa theo cấu hình không.

**Mẫu báo cáo (không chứa secret):**

~~~text
Workspace / Project / Repository: ...
Mô hình nhóm chọn: Một nhánh / main + develop
Default branch thực tế: ...
Development branch: ...
Production branch: ...
Các loại nhánh đã bật: ...
Prefix đã lưu: ...
Tên branch thử nghiệm: ...
git check-ref-format: PASS / FAIL
Branch tạo qua: UI / Jira / Git CLI
PR source → destination: ...
Branch restrictions được kiểm tra: ...
Merge checks: Recommend / Enforce / Không áp dụng
Pipelines rule phù hợp tên nhánh: Có / Chưa / Không áp dụng
Delete source branch by default: On / Off
Đã kiểm tra source branch sau merge: Có / Chưa / Chưa merge
Vướng mắc cần admin giải quyết: ...
~~~

### Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| **Mô hình phù hợp** | Phân biệt được development/production và lý do chọn luồng một nhánh hoặc `main` + `develop`. |
| **Quy ước nhất quán** | Có prefix, Jira key nếu dùng, mô tả ngắn; tên là Git ref hợp lệ. |
| **Cấu hình đúng cấp** | Biết ai có thể chỉnh model repository và project; lựa chọn đã lưu đúng. |
| **Luồng Git/PR** | Tạo branch từ cơ sở đúng và chọn đúng đích khi mở PR. |
| **Kiểm soát thay đổi** | Phân biệt branching model với restrictions và checks; không đẩy thẳng vào nhánh bảo vệ. |
| **CI/CD đồng bộ** | Nhận diện các pattern Pipelines/webhook/automation cần sửa khi đổi prefix. |
| **Vòng đời branch** | Kiểm tra và dọn nhánh ngắn hạn sau merge theo chính sách, không xóa nhánh dài hạn. |

## 12. Ghi nhớ

- **Branching model** cho Bitbucket biết những loại nhánh nhóm dùng, tiền tố gợi ý và nhánh development/production để hỗ trợ tạo branch và PR.
- **Default branch** là thiết lập riêng; chọn development branch trong model không tự tạo `develop`, không tự đổi lịch sử và không thay quyền truy cập.
- Dùng tên có nghĩa, ví dụ `feature/APP-123-add-search-filter`; kiểm tra tên Git bằng `git check-ref-format --branch` và tuân thủ Jira key của công việc thực tế.
- **Project branching model** giúp thống nhất nhiều repository và yêu cầu quyền **Workspace admin** theo tài liệu Atlassian; **repository branching model** yêu cầu **Repository admin**.
- Muốn bảo vệ `main`, `develop` hoặc `release/*`, kết hợp **branch restrictions**, **merge checks** và build status; branching model đơn lẻ không cưỡng chế toàn bộ quy trình.
- Khi thay prefix hoặc đích PR, cần kiểm tra **Bitbucket Pipelines, webhook, runner, script CI/CD và các liên kết Jira** để bảo đảm luồng cộng tác và phát hành không bị lệch.

## Tài liệu tham khảo chính thức

- [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/)
- [Atlassian — Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/)
- [Atlassian — Create and push a branch](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/)
- [Atlassian — Workflow for Git feature branching](https://support.atlassian.com/bitbucket-cloud/docs/workflow-for-git-feature-branching/)
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Create and push a branch from Jira](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/)
- [Atlassian — Pipelines start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
