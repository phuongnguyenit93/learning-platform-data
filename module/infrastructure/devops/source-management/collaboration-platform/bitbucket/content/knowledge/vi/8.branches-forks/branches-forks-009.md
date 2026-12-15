# Phối hợp nhánh tính năng, nhánh sửa lỗi gấp và tag phát hành

## 1. Mục tiêu và bối cảnh

Trong một nhóm phát triển, các thay đổi không đến theo thứ tự lý tưởng: lập trình viên đang làm tính năng mới, QA đang kiểm thử phiên bản kế tiếp, còn hệ thống production có thể phát sinh lỗi cần sửa ngay. Nếu tất cả thay đổi đều được đưa trực tiếp vào một nhánh, nhóm dễ vô tình phát hành tính năng chưa hoàn tất hoặc quên mang bản sửa khẩn cấp trở lại luồng phát triển chính.

Với **Bitbucket Cloud**, nhóm có thể phối hợp công việc bằng Git branch, pull request (PR), code review, branch restrictions, merge checks và Pipelines; **Git tag** ghi lại chính xác commit đã chọn để phát hành. Bài thuộc chương **Nhánh và fork** của module cộng tác phát triển trên Bitbucket.

Sau bài học, bạn có thể:

1. Phân biệt **feature branch**, **hotfix branch**, **release branch** (tùy chọn) và **release tag**.
2. Chọn đúng nhánh cơ sở và nhánh đích cho thay đổi thường ngày, sửa lỗi production và chuẩn bị phát hành.
3. Dùng Git CLI tạo, push và kiểm tra branch/tag; dùng Bitbucket tạo PR, lấy review và merge theo quyền được cấp.
4. Đưa bản sửa hotfix trở lại nhánh phát triển hoặc nhánh phát hành còn được bảo trì để tránh lỗi tái xuất hiện.
5. Tạo **annotated tag** sau khi xác định commit phát hành, push đúng một tag và kiểm tra tính nhất quán với bản build.
6. Kết hợp merge checks, Pipelines, webhook và runner mà không bỏ qua quy trình bảo mật khi có tình huống khẩn cấp.
7. Phân biệt lỗi workflow và đề xuất cách xử lý an toàn, có thể kiểm chứng.

> **Phạm vi:** Hướng dẫn dùng **Bitbucket Cloud** tại https://bitbucket.org và Git CLI. Ví dụ dựa trên repo giả định có `main`, `develop`; nếu nhóm chỉ dùng `main` thì áp dụng cách đơn giản ở phần 3. Tên file, Jira issue, version và workspace chỉ là ví dụ. Không chạy lệnh tạo nhánh, push hoặc tag trên repository thật khi chưa được giao quyền.

## 2. Ba đối tượng cần phối hợp

| Đối tượng | Vai trò | Vòng đời và kết quả |
| --- | --- | --- |
| **Feature branch** `feature/APP-317-search` | Phát triển chức năng mới tách khỏi dòng mã ổn định. | Bắt đầu từ nhánh phát triển; qua PR và kiểm thử; thường xóa sau merge. |
| **Hotfix branch** `hotfix/OPS-58-timeout` | Sửa sự cố production cấp bách mà không kéo theo các tính năng chưa sẵn sàng. | Bắt đầu từ commit production đang dùng hoặc nhánh production phù hợp; qua PR vào dòng phát hành; đồng bộ bản sửa về development. |
| **Release tag** `v2.4.1` | Gắn tên phiên bản vào **một commit cụ thể** để xây dựng, kiểm thử lại hoặc truy vết bản phát hành. | Nên ổn định lâu dài; tag không thay đổi khi branch tiếp tục có commit mới. |

**Branch** là một tham chiếu Git có thể tiến về commit mới khi được cập nhật. **Tag** là một tham chiếu đặt tên cho mốc commit; theo quy ước phát hành, sau khi công bố phải coi nó là **bất biến**. Việc đặt tên tag không tự bảo đảm mã đã được build, deploy hoặc kiểm thử thành công.

Sơ đồ Gitflow rút gọn:

~~~mermaid
flowchart TD
    M["main — mã production"] --> H["hotfix/OPS-58-timeout"]
    H -->|"PR hotfix vào main"| M2["main — commit sửa production"]
    M2 --> T["tag v2.4.1 — mốc phát hành"]
    D["develop — tính năng kế tiếp"] --> F["feature/APP-317-search"]
    F -->|"PR + review"| D2["develop — tích hợp tính năng"]
    M2 -. "Backport/forward-port bản sửa qua PR" .-> D2
    D2 --> R["release/2.5.0 — tùy chọn"]
    R -->|"PR phát hành"| M3["main — phiên bản 2.5.0"]
    M3 --> T2["tag v2.5.0"]
~~~

Sơ đồ biểu thị **quy trình quyết định**; không phải Bitbucket sẽ tự merge từ `main` sang `develop`, tự tạo tag hoặc tự triển khai khi một PR được chấp thuận.

## 3. Chọn mô hình phát triển phù hợp

### 3.1. Mô hình một nhánh chính

Nếu nhóm tích hợp liên tục và phát hành từ `main`, các nhánh ngắn hạn đều bắt đầu từ `main`:

~~~text
feature/APP-317-search   -> PR -> main
hotfix/OPS-58-timeout    -> PR -> main
v2.4.1                  -> tag vào commit trên main sau khi fix đã merge
~~~

Ưu điểm là ít nhánh dài hạn và **không có bước đồng bộ riêng về `develop`**. Nhóm vẫn phải xác định commit đang chạy ở production: nếu `main` đã có thay đổi chưa phát hành, hotfix cần xuất phát từ **tag/commit production thực tế** và được hợp nhất có kiểm soát để tránh kéo tính năng chưa phát hành vào bản sửa.

### 3.2. Mô hình `main` và `develop`

Trong mô hình Gitflow rút gọn:

- `main` là đường mã production; chỉ chấp nhận thay đổi đã qua quy trình release hoặc hotfix.
- `develop` tích hợp tính năng tiếp theo; feature branches thường mở PR vào đây.
- `release/x.y.z` (nếu dùng) tách việc ổn định phiên bản khỏi tính năng mới.
- `hotfix/...` xử lý lỗi hiện tại và phải được mang trở lại `develop` cùng các nhánh release đang bảo trì.
- Tag `vX.Y.Z` đánh dấu **commit chính xác** đã duyệt để phát hành, thường nằm trên `main`.

| Tiêu chí | Một nhánh tích hợp | `main` + `develop` |
| --- | --- | --- |
| Feature PR đích | `main` | `develop` |
| Hotfix PR đích | `main` hoặc nhánh sản xuất có chủ đích | `main` |
| Đồng bộ hotfix sau khi sửa production | Tính năng kế tiếp cùng dòng `main`; kiểm tra các nhánh bảo trì khác | Phải mang bản sửa trở lại `develop` và release branch còn liên quan |
| Release | Chọn commit trên `main` rồi gắn tag | Từ release/`develop` hợp nhất vào `main`, kiểm tra, rồi gắn tag |
| Độ phức tạp | Thấp hơn | Nhiều luồng PR và kiểm soát phiên bản |

Không có mô hình nào tốt nhất cho mọi đội. **Chọn một quy trình, ghi rõ source/destination của PR và điểm tạo tag**, rồi cấu hình Branching model của Bitbucket để hỗ trợ thói quen đó.

## 4. Quy ước tên và phân công trách nhiệm

Ví dụ nhóm có repository private `commerce-api` thuộc workspace `engineering-demo`, đang vận hành phiên bản `v2.4.0` và chuẩn bị `v2.5.0`:

| Thành phần | Giá trị ví dụ | Vai trò |
| --- | --- | --- |
| Workspace/repository | `engineering-demo/commerce-api` | Repo Git cần phối hợp. |
| Production branch | `main` | Chỉ chứa phiên bản được nhóm xác nhận phát hành. |
| Development branch | `develop` | Dòng tích hợp tính năng tiếp theo. |
| Feature branch | `feature/APP-317-search` | Công việc mới, chưa phát hành. |
| Hotfix branch | `hotfix/OPS-58-timeout` | Sửa timeout production hiện tại. |
| Release branch tùy chọn | `release/2.5.0` | Chuẩn bị bản 2.5.0. |
| Tag cũ | `v2.4.0` | Mốc version production trước sự cố. |
| Tag hotfix | `v2.4.1` | Mốc version đã sửa lỗi. |
| Tag bản tiếp theo | `v2.5.0` | Mốc version sau khi release kế tiếp được duyệt. |

**Vai trò phối hợp:**

- **Developer:** làm việc trên feature/hotfix branch, chạy test, lập PR rõ ràng và xử lý phản hồi.
- **Reviewer/tech lead:** đánh giá phạm vi, rủi ro, test và các đường thay đổi có thể ảnh hưởng production.
- **Release manager/người được giao:** xác nhận commit release, phiên bản, tạo và công bố tag theo quy trình.
- **DevOps/CI owner:** kiểm tra Pipelines, runner, biến triển khai, khả năng tái tạo artifact, webhook và hành vi rollback.
- **Repository/project admin:** bảo đảm quyền Write/Merge và các branch restrictions, merge checks phù hợp; xem xét thay đổi rule khi có yêu cầu đã được phê duyệt.

Đừng coi `hotfix` là lý do bỏ qua code review. Với sự cố khẩn cấp, nhóm có thể dùng **quy trình review rút gọn đã được phê duyệt trước**, ưu tiên những người có chuyên môn và test liên quan; các ngoại lệ phải được ghi lại.

### 4.1. Quy ước nhánh và version

~~~text
feature/<JIRA-KEY>-<muc-tieu-ngan>
bugfix/<JIRA-KEY>-<mo-ta>
hotfix/<JIRA-KEY>-<mo-ta-su-co>
release/<major.minor.patch>
v<major.minor.patch>
~~~

Ví dụ: `feature/APP-317-search`, `hotfix/OPS-58-timeout`, `release/2.5.0` và `v2.4.1`. Tên `v2.4.1` là **tag**, không phải nhánh `release/2.4.1`. Nếu tổ chức dùng version theo ngày hoặc có thêm build metadata, thống nhất quy ước riêng trước khi phát hành.

Áp dụng semantic versioning như một hướng dẫn nếu sản phẩm tuân thủ nó: patch (`2.4.0 → 2.4.1`) cho sửa lỗi tương thích; minor cho tính năng tương thích; major cho thay đổi không tương thích. Đây là **quy ước phiên bản**, không phải tính năng tự động của Git.

## 5. Chuẩn bị trước khi thay đổi hoặc sửa production

Trước khi nhận một nhánh, xác nhận workspace, repository, nhánh đích và danh tính Git:

~~~bash
git remote -v
git branch --show-current
git status
git fetch origin
git branch -a
git tag --list 'v2.4.*'
~~~

Ở máy được cấp quyền, kiểm tra mã commit của nhánh production:

~~~bash
git log -1 --format="%h %s" origin/main
git log -1 --format="%h %s" origin/develop
git ls-remote --tags origin 'refs/tags/v2.4.0'
~~~

Nhóm phải biết **phiên bản đang chạy thực tế** lấy từ hệ thống deploy/release record. `main` có thể đã có commit mới chưa deploy; **không suy rằng HEAD mới nhất của `main` bằng code đang chạy**. Nếu có tag production đã xác nhận, dùng nó làm điểm tham chiếu để chọn nhánh hotfix hoặc xác định commit cần backport.

### 5.1. Checklist điều phối

| Câu hỏi | Vì sao cần xác minh? |
| --- | --- |
| Production đang chạy build và tag/commit nào? | Tránh sửa nhầm cơ sở hoặc phát hành tính năng chưa sẵn sàng. |
| Có PR feature chưa merge hay release branch đang ổn định không? | Tránh kéo thay đổi ngoài phạm vi vào hotfix. |
| Nhánh nào được bảo vệ, ai được phép merge? | Không dùng quyền ghi rộng hoặc force push để vượt rule. |
| CI nào chạy cho PR, branch và tag? | Tránh hiểu nhầm PR xanh với artifact production đã được kiểm chứng. |
| Ai xác nhận version và tạo tag? | Tránh hai người đặt cùng tag vào các commit khác nhau. |
| Có runner, secret deployment, webhook hoặc tài nguyên production riêng không? | Cần kiểm soát thao tác phát hành và thông báo. |
| Có cách rollback, giám sát và thông báo sau deploy không? | Rút ngắn thời gian khôi phục nếu hotfix có vấn đề. |

Đối với repository production đang hoạt động, thông báo rõ **cửa sổ phát hành**, người trực hỗ trợ và tiêu chí go/no-go; đây là công việc phối hợp giữa các thành viên, không thể được thay thế chỉ bằng lệnh Git.

## 6. Luồng 1 — Feature branch không chặn sửa lỗi khẩn cấp

Giả sử nhóm dùng `develop` để tích hợp tính năng. Developer làm tính năng APP-317 trong nhánh riêng.

### 6.1. Tạo feature branch từ development

~~~bash
git switch develop
git pull --ff-only origin develop
git switch -c feature/APP-317-search
git branch --show-current
~~~

Sau khi sửa code hoặc tài liệu và chạy các test tương ứng:

~~~bash
git status
git diff
git diff --check
git add src/search.js
git diff --cached
git commit -m "feat: add search filter (APP-317)"
git push -u origin feature/APP-317-search
~~~

`src/search.js` chỉ là **file ví dụ**; thay bằng file thật trong repository của nhóm. Không dùng `git add .` khi chưa kiểm tra các file mới, secret hoặc thay đổi ngoài phạm vi.

### 6.2. Tạo PR vào đúng nhánh

Trên Bitbucket, mở repository rồi chọn **Create → Pull request**. Kiểm tra:

~~~text
Source:      feature/APP-317-search
Destination: develop
Title:       feat: add search filter (APP-317)
Reviewers:   thành viên được phân công
~~~

Mô tả PR cần có vấn đề, thay đổi, cách kiểm thử và rủi ro. Reviewer xem **Diff/Commits**, trao đổi, thêm task nếu cần; Pipelines có thể chạy test/lint theo cấu hình. Nếu còn lỗi, developer commit và push tiếp **trên cùng nhánh nguồn**, không mở nhánh mới chỉ để trả lời một comment.

Khi PR đáp ứng chính sách và người có quyền merge xác nhận, merge vào `develop`. **Không merge feature này vào `main`** chỉ vì nhóm có hotfix đang xảy ra. Feature chưa sẵn sàng không được đi kèm bản sửa production.

### 6.3. Khi hotfix diễn ra cùng lúc

Giả sử feature PR vẫn đang review thì production gặp lỗi timeout. Người xử lý hotfix tạo **nhánh khác từ mã production**, còn feature developer tiếp tục làm việc trên `feature/APP-317-search`. Hai luồng có thể diễn ra song song:

| Luồng | Đích chính | Điều cần giữ |
| --- | --- | --- |
| Feature APP-317 | `develop` | Có thể chưa deploy; không lẫn vào hotfix. |
| Hotfix OPS-58 | `main`/dòng production | Chỉ chứa thay đổi tối thiểu để sửa sự cố. |
| Đồng bộ hotfix | `develop` và release branch liên quan | Mã phát triển sau này cũng có sửa lỗi; tránh hồi quy. |
| Tag hotfix | Commit đã hợp nhất trên dòng phát hành | Chính xác version cần build/deploy. |

## 7. Luồng 2 — Sửa lỗi production bằng hotfix branch

### 7.1. Xác định commit cơ sở an toàn

Nếu quy trình đảm bảo `main` khớp phiên bản production:

~~~bash
git switch main
git pull --ff-only origin main
git switch -c hotfix/OPS-58-timeout
~~~

Nếu production chạy `v2.4.0` nhưng `main` đã đi trước với thay đổi chưa phát hành, cần **tách nhánh từ commit/tag production đã xác minh** theo kế hoạch release:

~~~bash
git fetch origin
git tag --list v2.4.0
git switch -c hotfix/OPS-58-timeout v2.4.0
~~~

Lệnh từ tag phải được dùng **chỉ khi tag v2.4.0 thật sự trỏ đến bản production và tên nhánh hotfix chưa tồn tại**. Nhánh tạo từ tag vẫn là nhánh Git bình thường và có thể nhận commit mới. Lúc merge lại vào `main`, phải xem diff/đồ thị lịch sử vì đích có thể đã tiến lên; chỉ đưa đúng bản sửa vào phiên bản đang bảo trì. Nếu có nhiều dòng release đang vận hành, cần quyết định nhánh bảo trì nào nhận fix và cách tránh phát hành lẫn tính năng khác.

### 7.2. Thay đổi tối thiểu, có khả năng kiểm thử

Ví dụ lỗi timeout ở đường gọi dịch vụ thanh toán, người phụ trách:

1. Tạo/điều chỉnh test tái hiện lỗi trong môi trường an toàn.
2. Sửa đúng đoạn liên quan và kiểm tra không làm thay đổi hành vi ngoài phạm vi.
3. Chạy test hồi quy, unit test, lint/build và kiểm tra cấu hình cần thiết.
4. Ghi rõ ảnh hưởng của bản sửa lên tương thích API, migration, dữ liệu và cơ chế rollback.

Các lệnh ví dụ sau khi đã sửa file trong editor:

~~~bash
git status
git diff --check
git add src/payment/timeout.js test/payment/timeout.test.js
git diff --cached
git commit -m "fix: handle payment timeout (OPS-58)"
git push -u origin hotfix/OPS-58-timeout
~~~

Những đường dẫn chỉ minh họa; dùng đúng file của dự án. **Không commit khóa bí mật, file `.env` thật hoặc log chứa dữ liệu khách hàng.**

### 7.3. Mở PR hotfix và giữ nguyên các kiểm soát quan trọng

Trong Bitbucket Cloud:

~~~text
Source:      hotfix/OPS-58-timeout
Destination: main
Title:       fix: production timeout (OPS-58)
Priority:    incident/hotfix theo quy trình đội
~~~

Mô tả PR cần ghi: symptom và tác động, nguyên nhân, phạm vi thay đổi, test tái hiện, test hồi quy, nguy cơ và phương án xử lý sau deploy. Người review nên kiểm tra **Diff**, commit, quyền truy cập, kết quả build và tác động đến feature chưa phát hành.

Bitbucket có thể cấu hình **branch restrictions** hạn chế push trực tiếp vào `main` và **merge checks** đối với approvals/build/tasks. Khả năng **enforce** checks phụ thuộc tính năng/gói dịch vụ; nếu chỉ ở chế độ cảnh báo, không được tuyên bố rằng hệ thống chặn mọi merge chưa đạt.

Nếu hotfix gấp và không thể chờ toàn bộ quy trình thông thường, dùng **cơ chế ngoại lệ được tổ chức phê duyệt**: ghi người phê duyệt, rủi ro, phạm vi và phần kiểm thử chưa hoàn tất. Không tùy tiện tắt restrictions, bỏ mã qua direct push hoặc chia sẻ token quản trị.

### 7.4. Merge và xác minh trên production branch

Khi review và checks đạt, người có quyền chọn **Merge** trên PR, xác nhận destination và merge strategy. Sau đó đồng bộ bản clone:

~~~bash
git switch main
git pull --ff-only origin main
git status
git log -3 --oneline
~~~

Kiểm tra **mã commit cuối cùng trên `main`**. Nếu PR dùng **Squash**, mã commit trên `main` có thể khác commit hotfix ban đầu; nếu dùng **Merge commit**, commit đầu nhánh có thể là commit merge. Chính commit trên dòng phát hành (hoặc commit được người phụ trách xác nhận) mới là mục tiêu để gắn tag.

> **Chưa hoàn tất hotfix** chỉ vì PR đã hiển thị `Merged`: nhóm còn phải tạo mốc version, đưa bản sửa về nhánh phát triển, triển khai/kiểm chứng môi trường thật và ghi trạng thái sự cố.

## 8. Đưa bản sửa hotfix trở lại các nhánh phát triển

Đây là bước dễ bị bỏ sót nhất. Nếu `develop` chưa có sửa lỗi OPS-58, bản phát hành `v2.5.0` sau này có thể đưa lỗi cũ trở lại production. Vì vậy, phải có **một PR backport/forward-port riêng hoặc một PR đồng bộ có review**.

### 8.1. Trường hợp có thể mở PR từ nhánh hotfix

Khi hotfix branch vẫn còn và diff vào `develop` chỉ chứa đúng sửa lỗi, có thể tạo PR:

~~~text
Source:      hotfix/OPS-58-timeout
Destination: develop
Title:       backport: apply timeout fix to development (OPS-58)
~~~

Trước khi tạo, dùng **Compare branches/tags** trên Bitbucket để xem các commit và file thay đổi. Nếu merge nhánh hotfix từ production cũ vào `develop` gây ra diff không mong muốn, **không merge theo cảm tính**. Chuyển sang tạo một nhánh backport từ `develop` và cherry-pick đúng commit sửa lỗi.

### 8.2. Trường hợp PR hotfix đã Squash hoặc cần backport có chọn lọc

Chỉ chọn **commit thường, không phải merge commit**, có nội dung fix đã được kiểm chứng; xác minh bằng `git show` trước:

~~~bash
git fetch origin
git log --oneline origin/main
git show --stat <commit-sua-loi-khong-phai-merge>
git switch develop
git pull --ff-only origin develop
git switch -c backport/OPS-58-timeout
git cherry-pick <commit-sua-loi-khong-phai-merge>
~~~

Với merge commit, thao tác `git cherry-pick` có thể cần xác định parent và có rủi ro chọn sai thay đổi; không tự dùng `-m` để thử. Nếu commit trên `main` chứa nhiều sửa đổi khác, hãy tách đúng nội dung sửa hoặc tạo patch được review.

Nếu cherry-pick báo xung đột:

1. Chạy `git status` để xác định các file cần giải quyết.
2. Chỉnh conflict trên bản clone, loại bỏ các marker `<<<<<<<`, `=======`, `>>>>>>>`.
3. Chạy test, stage file đã giải quyết rồi `git cherry-pick --continue`.
4. Nếu không thể giải quyết an toàn, dùng `git cherry-pick --abort` để hủy thao tác đang dang dở và trao đổi với maintainer.

Khi nội dung đúng:

~~~bash
git diff --check
git log -1 --oneline
git push -u origin backport/OPS-58-timeout
~~~

Mở PR từ `backport/OPS-58-timeout` vào `develop`, yêu cầu review và test. Nếu `release/2.5.0` đã tách từ `develop` trước khi fix được đưa vào, cần kiểm tra và chuyển **cùng bản sửa** sang release branch đó nếu bản phát hành vẫn cần nó.

**Tránh hai bản sửa trùng nhau:** Sau khi merge, kiểm tra diff và test của `develop`/release branch; nếu code đã được sửa tương đương bằng cách khác, không tự cherry-pick lặp lại. Ghi nhận trong PR và issue OPS-58 những nhánh đã áp dụng fix.

## 9. Gắn annotated tag cho đúng commit phát hành

### 9.1. Chỉ tạo tag sau khi chốt commit

Theo Git, **annotated tag** chứa metadata người tạo, thời gian và thông điệp; phù hợp để đánh dấu phát hành. **Lightweight tag** chỉ là tên tham chiếu đơn giản. Atlassian khuyến nghị thao tác với annotated tags cho Bitbucket; nên sử dụng annotated tag nhất quán trong quy trình release.

Trước khi gắn `v2.4.1`, release manager xác nhận:

- PR hotfix đã merge vào dòng mã sẽ dùng để build bản phát hành.
- Test, approvals và các điều kiện release đã đạt hoặc có ngoại lệ được phê duyệt.
- Commit SHA đã được đối chiếu với build/artifact mục tiêu; `main` không bị thay đổi ngoài kế hoạch.
- Tên tag `v2.4.1` **chưa tồn tại trên remote** và không bị trùng với mốc khác.
- Quyền và tài khoản được dùng để push tag phù hợp với quy trình quản trị.

### 9.2. Kiểm tra mã commit trước khi tag

Trong bản clone có quyền:

~~~bash
git fetch origin
git switch main
git pull --ff-only origin main
git status
git log -1 --format="%H %s"
git tag --list 'v2.4.1'
git ls-remote --tags origin 'refs/tags/v2.4.1'
~~~

Nếu `git status` chưa sạch hoặc tag đã tồn tại, dừng để kiểm tra. Hai lệnh cuối giúp phát hiện tên tag **ở local và remote**; đừng chỉ dựa vào lệnh `git tag --list` ở máy vì đồng đội có thể đã push tag mới lên Bitbucket.

### 9.3. Tạo tag và push duy nhất tag đó

Giả sử đã xác nhận HEAD của `main` là commit chính xác để phát hành:

~~~bash
git tag -a v2.4.1 -m "Release v2.4.1: production timeout fix" HEAD
git show --no-patch --format=fuller v2.4.1
git rev-list -n 1 v2.4.1
git push origin refs/tags/v2.4.1
~~~

`git tag -a` tạo **annotated tag tại máy**; `git push origin refs/tags/v2.4.1` đưa **đúng một tag** lên remote. Lệnh `git push origin main` thông thường **không tự đẩy tag**. Tránh `git push --tags` nếu repo có tag thử nghiệm hoặc tag cũ chưa được kiểm tra, vì lệnh đó gửi nhiều tag.

### 9.4. Đối chiếu trên Bitbucket và kiểm tra tag

~~~bash
git ls-remote --tags origin 'refs/tags/v2.4.1*'
git rev-list -n 1 v2.4.1
git log -1 --oneline main
~~~

Với **annotated tag**, `git ls-remote --tags` có thể trả về cả ref tag object và dòng bóc tách `^{}` trỏ tới commit; đó là hành vi bình thường. So sánh SHA **commit** của tag (`git rev-list -n 1`) với SHA release được phê duyệt, không so trực tiếp SHA tag object với commit.

Trên Bitbucket Cloud, vào **Commits → Tags** hoặc phần Tags/Compare branches or tags tương ứng để tìm `v2.4.1`. Xem commit, thông điệp, thay đổi giữa `v2.4.0` và `v2.4.1`, và kiểm tra artifact/build được tạo từ đúng SHA.

Bitbucket cũng hỗ trợ tạo tag từ một commit trong giao diện; tuy nhiên đối với quy trình release có kiểm soát, nhóm nên thống nhất **một người hoặc job tạo tag, một nguồn phiên bản và một cách ghi bằng chứng** để tránh trùng.

### 9.5. Tag ký số và nguyên tắc không sửa lại tag

Nếu tổ chức yêu cầu xác thực nguồn gốc phát hành, có thể sử dụng **signed annotated tags** theo cấu hình Git phù hợp (GPG hoặc backend được tổ chức quy định):

~~~bash
git tag -s v2.4.1 -m "Release v2.4.1"
git tag -v v2.4.1
~~~

Đây là **phương án thay thế cho bước tạo annotated tag**, không chạy cả `git tag -a` lẫn `git tag -s` với cùng tên. Ký tag chỉ thành công khi máy đã cấu hình khóa ký và hệ thống xác minh tin cậy; không sử dụng chữ ký giả để đạt hình thức.

Sau khi tag được công bố, **không di chuyển, xóa hoặc force-push thay nó** chỉ vì phát hiện lỗi. Nếu bản `v2.4.1` có sai sót, tạo bản sửa và phiên bản mới (`v2.4.2`) hoặc áp dụng kế hoạch rollback đã được duyệt. Các tool, webhook và máy build có thể đã ghi nhận mã SHA cũ; thay tag sẽ gây mất khả năng truy vết.

> **Bảo mật tag:** Branch restrictions bảo vệ các nhánh Git không nên được mặc định xem là **chính sách bảo vệ tag** trong Bitbucket Cloud. Tách quyền push của job release, kiểm kê người có Write, kiểm tra quy trình CI/CD trước khi triển khai và lưu SHA tag/artifact làm bằng chứng.

## 10. Khi có release branch riêng

Nếu phiên bản `v2.5.0` cần giai đoạn kiểm thử ổn định, nhóm có thể tách `release/2.5.0` từ `develop`:

~~~bash
git switch develop
git pull --ff-only origin develop
git switch -c release/2.5.0
git push -u origin release/2.5.0
~~~

Sau đó:

1. Chỉ nhận sửa lỗi và điều chỉnh release đã được duyệt; tránh đưa feature mới vào nhánh đang ổn định.
2. Chạy test theo version, xác minh migration, tài liệu release, cấu hình và artifact tương ứng.
3. Tạo PR từ `release/2.5.0` vào `main` (hoặc nhánh sản xuất đã được quy định).
4. Khi PR được review/merge, kiểm tra commit thực tế của `main` rồi mới tạo tag `v2.5.0`.
5. Mang các sửa đổi phát sinh trong `release/2.5.0` về `develop` nếu chưa có ở đó; xác nhận bằng PR và test.
6. Dọn nhánh release theo chính sách. Nếu tổ chức duy trì nhiều phiên bản, giữ các maintenance branches cần thiết thay vì xóa nhầm.

**Release branch không thay thế release tag:** Nhánh `release/2.5.0` có thể nhận thêm commit trong giai đoạn kiểm thử; tag `v2.5.0` đại diện **một commit chốt** được xác nhận phát hành.

## 11. Tự động hóa bằng Bitbucket Pipelines, webhook và runner

Bitbucket Pipelines có thể chạy theo **branch**, **pull request** hoặc **tag**. Theo tài liệu Atlassian, `pipelines: tags:` chọn pipeline khi **tag được push/tạo** theo pattern; khác với `pipelines: branches:` chạy khi commit được push lên nhánh.

Ví dụ tối giản minh họa điều kiện chạy, **chỉ in thông tin**:

~~~yaml
pipelines:
  branches:
    "feature/*":
      - step:
          name: Feature checks
          script:
            - echo "Validate feature branch"
    "hotfix/*":
      - step:
          name: Hotfix checks
          script:
            - echo "Validate hotfix branch"
  pull-requests:
    "**":
      - step:
          name: Pull request checks
          script:
            - echo "Validate pull request"
  tags:
    "v*":
      - step:
          name: Verify release tag
          script:
            - echo "Validate release tag"
~~~

Trong dự án thật, thay các lệnh `echo` bằng test/lint/build hợp lệ; nếu cần deploy, thêm **approval thủ công**, kiểm tra đúng môi trường và secret được quản lý an toàn. Pattern `v*` khá rộng, có thể khớp cả tag không theo SemVer; job phát hành cần **kiểm tra version và SHA** trước khi dùng artifact. Với nhiều điều kiện pipeline trùng nhau, có thể có nhiều job chạy; rà soát các rule và chi phí build thực tế.

| Tín hiệu | Ý nghĩa đối với nhóm |
| --- | --- |
| **Feature PR pipeline** | Kiểm tra thay đổi trước khi hợp nhất vào `develop`/`main`. |
| **Hotfix PR pipeline** | Chạy bộ test quan trọng trước khi đưa sửa lỗi vào production branch. |
| **Tag pipeline** | Xử lý commit release được định danh bằng tag; có thể tạo artifact, ký hoặc chuẩn bị deploy nếu đã cấu hình. |
| **Merge checks** | Liên kết build status/review/task với khả năng merge; mức bắt buộc phụ thuộc plan/chính sách. |
| **Webhook** | Gửi sự kiện push, PR, tag/build tới dịch vụ ngoài; phải kiểm tra idempotency và bảo mật endpoint. |
| **Runner** | Cung cấp môi trường chạy một số job; cần quyền và secret phù hợp, không mặc định có quyền production. |

**Không lấy mỗi tên tag làm bằng chứng phát hành thành công.** Quy trình release nên có thêm record: commit SHA, artifact checksum/digest, môi trường, người phê duyệt, trạng thái deploy và kết quả smoke test. Nếu deploy thất bại, tag vẫn đánh dấu commit, còn trạng thái phát hành cần ghi rõ **failed/rolled back**.

## 12. Branch restrictions, merge checks và quyền release

Quản trị viên Bitbucket có thể dùng **Repository settings → Branch restrictions** hoặc cấu hình mức project để bảo vệ `main`, `develop`, `release/*`. Các mục tiêu phổ biến:

| Nhánh | Quyền dự kiến | Điều kiện merge mong muốn |
| --- | --- | --- |
| `main` | Hạn chế push trực tiếp; chỉ nhóm có thẩm quyền được merge PR. | Review, tests, approvals và các rule release. |
| `develop` | Developer có quyền push feature branch; merge vào `develop` theo PR. | Test và code review theo mức của nhóm. |
| `release/*` | Chỉ maintainer/release team chỉnh sửa trong giai đoạn đóng băng tính năng. | Test ổn định, review release notes. |
| `hotfix/*` | Nhóm xử lý sự cố được tạo/push branch riêng. | PR vào nhánh production có kiểm tra rủi ro. |

**Merge checks** có thể gợi ý hoặc chặn merge tùy cấu hình và gói Bitbucket; với Premium và chế độ bắt buộc, PR có checks chưa đạt bị chặn. Một repository có cảnh báo build lỗi nhưng không bật enforce có thể vẫn cho merge: cần kiểm tra hiệu lực thực tế thay vì giả định.

Để tránh lách checks bằng merge cục bộ rồi push vào `main`, hạn chế **direct push** tới nhánh được bảo vệ. Khi cần quyền gắn release tag, nhóm phải thiết kế kiểm soát vận hành riêng cho tag, không suy rằng branch restriction ở `main` tự bảo vệ mọi ref có dạng `refs/tags/*`.

## 13. Các tình huống cần xử lý

### 13.1. Hotfix đã lên production nhưng `develop` vẫn thiếu

**Triệu chứng:** Version `v2.4.1` đã sửa lỗi timeout, nhưng nhánh phát triển vẫn có code cũ.

**Cách xử lý:** Mở PR backport/forward-port bản sửa vào `develop` và các release branch còn liên quan; chạy lại test tái hiện lỗi trên từng dòng. Liên kết các PR với OPS-58. Nếu bản sửa đã có theo cách khác, so sánh **hành vi và diff** để tránh chép trùng.

### 13.2. Tag bị đặt trước khi hotfix merge

**Triệu chứng:** `v2.4.1` chỉ tới commit trước bản sửa, trong khi PR hotfix vẫn mở.

**Cách xử lý:** Chưa công bố/deploy tag đó. Xác định ai đã tạo tag, có job nào đã dùng nó và trạng thái sử dụng. Theo quy trình release của tổ chức, lựa chọn một tên phiên bản **mới chưa sử dụng** hoặc kế hoạch điều chỉnh được kiểm soát; tránh âm thầm force-move tag đã được tiêu thụ.

### 13.3. Tag pipeline chạy nhưng PR checks vẫn đỏ

**Nguyên nhân có thể:** Tag được push độc lập với việc PR đã đạt checks; pipeline cho `tags` khác pipeline cho `pull-requests`. Build tag chạy thành công cũng không có nghĩa các reviewer đã approve.

**Cách xử lý:** Kiểm tra commit SHA được tag, trạng thái PR đã merge, build/test tương ứng; thiết kế tag chỉ được tạo sau release gate đã phê duyệt. Không tự suy từ một pipeline xanh rằng mọi điều kiện chất lượng được đáp ứng.

### 13.4. Hotfix được tạo từ nhánh `main` đang có tính năng chưa triển khai

**Rủi ro:** Bản vá có thể kéo theo thay đổi chưa được phép đưa ra production.

**Cách xử lý:** Xác nhận SHA/tag thực sự đang chạy, tạo nhánh sửa từ điểm đó nếu cần và có kế hoạch tích hợp vào các nhánh đang hoạt động. Xem diff từ tag production trước tới commit dự định deploy; nếu có thay đổi ngoài bản vá, dừng phát hành cho đến khi xác định đúng tập commit.

### 13.5. PR hotfix bị conflict hoặc có thay đổi song song

**Cách xử lý:** Dùng `git fetch` và đối chiếu branch/tags, giải quyết conflict tại branch hotfix hoặc backport theo hướng dẫn của nhóm. Sau khi resolve, chạy lại test, push branch và lấy review mới nếu chính sách yêu cầu. Không dùng `git push --force` trên nhánh dùng chung để né conflict.

### 13.6. Phát hành xong phát hiện lỗi mới

Tag `v2.4.1` vẫn là bằng chứng về code đã phát hành. Nhóm có thể rollback theo hệ thống deploy hoặc tạo PR revert/patch, rồi gắn tag bản tiếp theo nếu phát hành lại. Bitbucket hỗ trợ chức năng **Revert pull request** trong một số trường hợp; với chiến lược squash/fast-forward, chức năng UI có thể có giới hạn nên cần xem lịch sử và cách revert Git phù hợp. Không rewrite lịch sử `main` hoặc xóa release tag để che đi sự cố.

## 14. Bài thực hành: Feature đang review thì production xảy ra lỗi

**Bối cảnh:** Repo thực hành private `engineering-demo/commerce-api` có `main` ở version `v2.4.0` và `develop` chứa tính năng đang làm. QA yêu cầu release `v2.5.0` trong thời gian tới. Trong lúc PR `feature/APP-317-search` chưa merge, hệ thống giả lập báo lỗi timeout cần hotfix OPS-58. Bài thực hành chỉ được thực hiện trên **repository lab**, không deploy production thật.

### Phần A — Tính năng

1. Xác nhận SHA của `origin/develop` và tạo `feature/APP-317-search` từ đó.
2. Sửa một file test/tài liệu nhỏ, commit, push và mở PR vào `develop`.
3. Ghi lại source/destination, reviewers và trạng thái Pipelines/merge checks.
4. Để PR ở trạng thái mở trong lúc mô phỏng xử lý hotfix.

### Phần B — Hotfix

1. Xác nhận tag `v2.4.0` và SHA production giả lập, chọn đúng điểm xuất phát cho hotfix.
2. Tạo `hotfix/OPS-58-timeout`, thêm sửa lỗi/test mẫu và mở PR vào `main` hoặc dòng production đã được chỉ định.
3. Nhờ reviewer kiểm tra diff, test và merge checks, sau đó người được cấp quyền merge PR.
4. Xác định **commit cuối cùng trên `main`** và kiểm tra không có file của APP-317 trong bản hotfix.

### Phần C — Release tag và đồng bộ

1. Kiểm tra `v2.4.1` chưa tồn tại, tạo **annotated tag** cho đúng commit release và push **một tag** lên remote.
2. Xem `v2.4.1` trên Bitbucket, đối chiếu commit SHA và so sánh `v2.4.0..v2.4.1`.
3. Đưa bản sửa OPS-58 sang `develop` bằng PR (hoặc cherry-pick vào backport branch nếu diff trực tiếp không phù hợp), rồi xác minh test.
4. Nếu có `release/2.5.0`, kiểm tra nó có chứa fix chưa và tạo PR đồng bộ nếu cần.
5. Ghi nhận ý nghĩa các kết quả Pipelines và webhook; không kích hoạt deploy production.

### Mẫu báo cáo

~~~text
Workspace / Repository: ...
Production branch: ...
Development branch: ...
Feature branch: ...
Feature PR: source -> destination / trạng thái: ...
Hotfix branch và SHA cơ sở: ...
Hotfix PR: source -> destination / trạng thái: ...
Commit được duyệt để phát hành: ...
Release tag và commit SHA: ...
Tag local và remote khớp: Có / Chưa
Đã so sánh tag trước/sau: Có / Chưa
Nhánh đã nhận hotfix: main / develop / release/... / ...
Backport PR và kết quả test: ...
Merge checks và Pipelines: ...
Người phê duyệt release: ...
Vướng mắc và kế hoạch rollback: ...
~~~

### Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| **Tách luồng** | Feature không bị kéo vào hotfix production; PR chọn đúng nguồn/đích. |
| **Điểm xuất phát** | Hotfix bắt đầu từ commit production đã xác minh, không dựa vào giả định `main` luôn trùng deployment. |
| **Kiểm soát chất lượng** | PR có reviewer, test và merge checks theo chính sách repo. |
| **Đồng bộ sửa lỗi** | `develop` và các release branch cần thiết có bản sửa OPS-58, không bị áp dụng trùng. |
| **Tag đúng commit** | Annotated tag `v2.4.1` trỏ đúng commit release, được push riêng và có thể so sánh. |
| **Truy vết** | Có liên kết issue/PR/tag/SHA/build và ghi trạng thái deploy giả lập. |
| **An toàn** | Không force-push/tag rewrite, không chia sẻ secret hoặc thử deploy production. |

## 15. Ghi nhớ

- **Feature branch** cô lập công việc chưa hoàn tất; **hotfix branch** xử lý sự cố từ mã production; **release tag** ghi mốc commit cụ thể.
- Đừng chỉ dựa vào tên `main` để xác định phiên bản đang chạy: phải đối chiếu **tag, SHA và bản triển khai thực tế**.
- Với Gitflow, hotfix cần vào **dòng production** và được đưa về **`develop`/release branch còn liên quan** bằng PR có review.
- Tạo annotated tag **sau khi merge/duyệt release**, kiểm tra SHA trước khi push và tránh di chuyển tag đã công bố.
- Branching model hỗ trợ tên nhánh; **branch restrictions, merge checks và Pipelines** mới thực hiện các kiểm soát phù hợp trong quá trình phát hành.
- Pipeline theo tag không tự chứng minh release thành công; cần ghi nhận **artifact, triển khai, test, phê duyệt và kế hoạch rollback**.

## Tài liệu tham khảo chính thức

- [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/)
- [Atlassian — Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/)
- [Atlassian — Create and push a branch](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/)
- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Atlassian — Review a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/)
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Atlassian — Repository tags](https://support.atlassian.com/bitbucket-cloud/docs/repository-tags/)
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Git — git-tag reference](https://git-scm.com/docs/git-tag)
