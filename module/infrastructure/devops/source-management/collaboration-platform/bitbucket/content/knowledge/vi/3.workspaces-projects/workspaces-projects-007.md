# Cấu hình mặc định ở project và kiểm tra ảnh hưởng tới repository

Trong Bitbucket Cloud, project là lớp tổ chức nằm giữa workspace và repository. Quản trị viên có thể đặt quyền truy cập, branch restrictions, branching model, default reviewers và merge strategy ở cấp project để nhiều repository cùng tuân theo một cách làm thống nhất.

Tuy nhiên, **không phải mọi thiết lập project đều được áp dụng theo cùng một cách**. Project permissions và project branch restrictions được áp dụng trên các repository trong project; default reviewers được thêm vào pull request theo quy tắc của project và repository; merge strategy được phản ánh tự động trên repository mới nhưng repository được thêm vào sau cần chủ động kế thừa cài đặt project. Nếu không phân biệt các hành vi này, nhóm có thể tưởng rằng đã bảo vệ tất cả repository trong khi một số repository cũ vẫn dùng cấu hình riêng.

Bài này tập trung vào Bitbucket Cloud Projects. Bạn sẽ thiết lập các giá trị mặc định, xác định repository nào chịu ảnh hưởng, kiểm tra ngoại lệ ở cấp repository và xác minh quyền/luồng pull request sau khi thay đổi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích quan hệ workspace → project → repository trong Bitbucket Cloud.
2. Phân biệt cấu hình project details với cấu hình ảnh hưởng tới repository.
3. Mô tả cách project permissions áp dụng cho repository hiện có và repository mới.
4. Chọn đúng quyền Admin, Create, Write và Read cho user/group.
5. Cấu hình default reviewers và xác minh reviewer được thêm vào pull request.
6. Thiết lập branching model ở cấp project và hiểu vai trò branch types.
7. Cấu hình branch restrictions theo branch name hoặc pattern.
8. Phân biệt branch permissions với merge checks và hiểu yêu cầu gói Premium.
9. Thiết lập project merge strategy và nhận biết repository nào cần inherit project settings.
10. Kiểm tra tác động của project-level defaults trên repository hiện có, repository mới và repository được chuyển vào project.
11. Phát hiện cấu hình trùng lặp hoặc ngoại lệ ở cấp repository.
12. Lập kế hoạch thay đổi, kiểm thử và lưu bằng chứng trước khi áp dụng rộng.

## 2. Cấu trúc workspace, project và repository

Một workspace có thể chứa nhiều project; mỗi project nhóm các repository có cùng sản phẩm, nhóm phát triển hoặc quy trình.

```mermaid
flowchart TD
    W["Workspace: acme-engineering"] --> P1["Project: PAYMENTS"]
    W --> P2["Project: IDENTITY"]
    P1 --> R1["payments-api"]
    P1 --> R2["payments-web"]
    P1 --> R3["payments-infra"]
    P2 --> R4["identity-api"]
    P2 --> R5["identity-ui"]
```

| Cấp | Vai trò | Ví dụ |
| --- | --- | --- |
| Workspace | Ranh giới tổ chức, thành viên, nhóm và các project. | `acme-engineering` |
| Project | Nhóm các repository có liên quan và áp dụng một số quy tắc chung. | `PAYMENTS` |
| Repository | Nơi lưu Git history, branches, tags, pull requests và cấu hình riêng. | `payments-api` |

Project không phải repository và không chứa một Git history chung. Mỗi repository vẫn có mã nguồn, branch, pull request và các thiết lập riêng. Project giúp quản trị nhiều repository có cùng chính sách.

## 3. Phân loại project settings theo phạm vi tác động

Đây là phần quan trọng nhất khi kiểm tra ảnh hưởng tới repository.

| Cấu hình ở project | Ảnh hưởng chính | Có cần kiểm tra repository riêng? |
| --- | --- | --- |
| Project permissions | Cấp quyền trên các repository hiện có và mới trong project. | Có, để phát hiện quyền bổ sung ở workspace/repository. |
| Project branch restrictions | Áp dụng branch permissions và merge settings cho mọi repository trong project. | Có, để tìm rule trùng, pattern overlap và ngoại lệ. |
| Default reviewers | Tự động thêm reviewer vào PR trong các repository của project, trừ khi repository settings quy định khác. | Có, để kiểm tra reviewer riêng và thành viên đủ quyền. |
| Branching model | Định nghĩa branch types, naming conventions và nhánh development/production của project. | Có, để kiểm tra quy trình branch thực tế của từng repo. |
| Project merge strategy | Được phản ánh trên repository tạo mới trong project; repository được thêm vào cần inherit project settings. | **Bắt buộc** kiểm tra repo được chuyển vào project. |
| Delete source branch by default | Đặt lựa chọn mặc định cho PR mới khi merge. | Có; PR đã tồn tại không tự nhận lại lựa chọn mặc định. |
| Project details/privacy | Thay đổi tên, key, mô tả, avatar và khả năng hiển thị của project. | Có, để xác nhận visibility và đường dẫn repository. |

Không nên dùng một câu trả lời chung như “project settings tự động áp dụng cho tất cả repository”. Mỗi loại setting có phạm vi và thời điểm áp dụng khác nhau; hãy kiểm tra đúng bảng và tài liệu Atlassian của từng loại.

## 4. Project details và quyền riêng tư

Project details xác định cách project xuất hiện và được nhìn thấy trong workspace.

Các trường thường gặp:

- **Name:** tên hiển thị trong menu và dashboard.
- **Key:** định danh project dùng trong URL và breadcrumb.
- **Description:** mô tả mục tiêu hoặc phạm vi của project.
- **Privacy:** project public hay private.
- **Avatar:** hình đại diện.

Đường dẫn giao diện:

1. Mở project.
2. Chọn **More actions (…) → Settings** cạnh tên project.
3. Chọn **Project details**.
4. Cập nhật trường cần thay đổi và chọn Save.

### Public và private project

| Loại project | Hành vi |
| --- | --- |
| Private project | Chỉ thành viên workspace và người có quyền phù hợp mới nhìn thấy tên/chi tiết project. Private project chỉ có thể chứa private repositories. |
| Public project | Project hiển thị công khai. Repository bên trong vẫn có thể là private và không hiển thị source cho mọi người. |

**Project public không có nghĩa mọi repository trong project đều public.** Repository có thiết lập privacy riêng. Ngược lại, không thể chuyển một public repository vào private project theo quy trình Add repositories to a project; cần xử lý visibility của repository trước.

Khi đổi project name hoặc key, thông báo cho nhóm đang dùng bookmark, URL, automation hoặc tài liệu có liên kết tới project. Sau thay đổi, kiểm tra breadcrumb và URL của các repository liên quan.

Nguồn: [Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/), [Updating project details](https://support.atlassian.com/bitbucket-cloud/docs/updating-project-details/), [Add repositories to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-repositories-to-a-project/).

## 5. Project permissions: quyền áp dụng cho các repository

Project permissions cho phép quản trị viên cấp quyền cho user hoặc group trên tất cả repository trong project mà không phải thêm từng người vào từng repository.

Bitbucket Cloud có bốn mức quyền theo thứ bậc:

| Permission | Khả năng | Phạm vi cần lưu ý |
| --- | --- | --- |
| **Admin** | Quản trị project và repository trong project; thay đổi settings và permissions. | Quyền cao nhất, chỉ cấp cho người thực sự quản trị. |
| **Create** | Tạo repository trong project và có quyền Write trên các repository trong project. | Không chỉ là quyền tạo repository; còn bao gồm Write. |
| **Write** | Truy cập, chỉnh sửa và tạo nội dung trên các repository trong project. | Phù hợp với developer cần push code. |
| **Read** | Đọc nội dung repository. | Phù hợp với reviewer hoặc người chỉ cần xem mã. |

Quyền cao hơn bao gồm các quyền thấp hơn: Admin gồm Create, Write, Read; Create gồm Write và Read.

### Ví dụ nhóm quyền

| Group | Permission đề xuất | Lý do |
| --- | --- | --- |
| `payments-maintainers` | Admin | Quản trị project và repository. |
| `payments-developers` | Write | Push code và cộng tác trên repositories. |
| `payments-readers` | Read | Đọc source và theo dõi dự án. |
| `payments-repo-creators` | Create, chỉ khi cần | Được tạo repository và cũng có Write trên các repo trong project. |

Không cấp Create chỉ vì một người cần tạo một repository thử nghiệm. Vì Create bao gồm Write trên các repository trong project, hãy đánh giá phạm vi quyền trước khi cấp.

### Cấu hình project permissions

1. Mở **Projects → View all projects**.
2. Chọn project cần quản lý.
3. Chọn **More actions (…) → Settings**.
4. Trong phần **General**, chọn **Project permissions**.
5. Chọn **Add users or groups**.
6. Chọn user/group và mức quyền.
7. Chọn Confirm.

Repository admin có thể nhìn thấy project permissions được kế thừa nhưng không chỉnh sửa các quyền đó từ repository settings.

Nguồn: [Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/).

## 6. Kiểm tra quyền hiệu lực: workspace, project và repository

Khi người dùng nói “đã xóa khỏi project nhưng vẫn truy cập được repository”, cần kiểm tra toàn bộ nguồn cấp quyền.

Một user có thể nhận quyền từ:

- Workspace membership hoặc group.
- Project permissions.
- Repository-specific permissions.
- Access thông qua nhóm hoặc cơ chế chia sẻ khác của workspace.

Việc xóa user/group khỏi project **không tự động** xóa họ khỏi workspace và cũng không xóa quyền đã được cấp trực tiếp ở repository.

### Quy trình kiểm tra một user

1. Mở workspace settings và xác định user thuộc group nào.
2. Mở project settings → Project permissions để xem quyền kế thừa.
3. Mở repository settings → User and group access để xem quyền riêng.
4. Kiểm tra user có được cấp quyền thông qua nhiều group không.
5. Kiểm tra repository có public hay không.
6. Thử bằng tài khoản kiểm thử có cùng nhóm quyền hoặc dùng chức năng View Access nếu có.
7. Ghi lại nguồn cấp quyền trước khi thay đổi.

| Hiện tượng | Nơi cần kiểm tra |
| --- | --- |
| User vẫn clone được sau khi bị xóa khỏi project | Workspace permissions, repository-specific permissions, public repository. |
| User có Write dù project chỉ cấp Read | Quyền riêng ở repository hoặc group khác. |
| Repository mới có người truy cập nhiều hơn dự kiến | Project permissions và group membership. |
| Repository admin không sửa được project permission | Đây là quyền kế thừa từ project; sửa ở project settings. |

Không kết luận quyền hiệu lực chỉ bằng cách nhìn một dòng trong Project permissions. Phải kiểm tra cả workspace và repository-level grants.

Nguồn: [Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/), [Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/).

## 7. Default reviewers ở cấp project

Default reviewers cho phép project admin chọn những thành viên sẽ tự động được thêm vào pull request của các repository trong project.

Ví dụ, project `PAYMENTS` có thể thêm:

- Một reviewer thuộc nhóm platform để kiểm tra kiến trúc.
- Một reviewer thuộc nhóm security để xem các thay đổi nhạy cảm.
- Một maintainer phụ trách chuẩn hóa code.

### Cấu hình

1. Mở project → **More actions (…) → Settings**.
2. Trong phần **Pull Requests**, chọn **Default reviewers**.
3. Chọn **Add reviewers**.
4. Chọn thành viên workspace muốn thêm mặc định.
5. Lưu thay đổi.

Reviewer mặc định phải là thành viên workspace chứa project và nên có ít nhất Read permission trên project.

### Ảnh hưởng tới repository

- Reviewer được thêm tự động vào PR trong các repository của project.
- Repository settings có thể chỉ định default reviewers riêng và thay đổi hành vi áp dụng mặc định.
- Reviewer được thêm vào không có nghĩa PR đã được approve.
- Default reviewer không thay thế branch restrictions hoặc merge checks.

Sau khi cấu hình, tạo PR mới trong ít nhất hai repository khác nhau để xác nhận danh sách reviewer. Kiểm tra riêng repository có reviewer settings riêng để tránh hiểu nhầm rằng project setting không hoạt động.

Nguồn: [Add default reviewers to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-default-reviewers-to-a-project/).

## 8. Branching model ở cấp project

Branching model giúp các repository trong project sử dụng quy ước đặt tên và vai trò branch nhất quán.

Đường dẫn:

1. Mở project → **More actions (…) → Settings**.
2. Trong phần **Workflow**, chọn **Branching model**.
3. Chọn branch types và prefix phù hợp.
4. Xác định nhánh development và production.
5. Save.

Theo tài liệu Atlassian, chỉ workspace admins có thể cấu hình branching model.

### Các branch types thường gặp

| Loại branch | Mục đích | Prefix ví dụ |
| --- | --- | --- |
| Development | Nhánh tích hợp công việc phát triển. | `main`, `develop` |
| Production | Nhánh dùng để phát hành. | Tùy workflow |
| Feature | Phát triển tính năng. | `feature/` |
| Release | Chuẩn bị và duy trì phiên bản phát hành. | `release/` |
| Bugfix | Sửa lỗi trên release branch. | `bugfix/` |
| Hotfix | Sửa lỗi khẩn cấp trên production branch. | `hotfix/` |

Branching model giúp Bitbucket nhận diện branch type và gợi ý source/target branch khi tạo branch hoặc PR. Nó không tự động đổi tên toàn bộ branch hiện có trong Git.

### Delete source branch by default

Project admin có thể đặt mặc định xóa source branch sau khi merge PR:

- **Off:** checkbox xóa branch không được chọn mặc định.
- **On:** checkbox xóa branch được chọn mặc định.

Người merge vẫn có thể override lựa chọn trong hộp thoại merge.

Lưu ý:

- Thay đổi này chỉ đặt mặc định cho **PR được tạo mới** sau khi bật.
- Không ảnh hưởng PR đã tồn tại trước đó.
- Không áp dụng cho branch bị branch permission cấm xóa.
- Có thể cấu hình riêng ở repository level.

Nguồn: [Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/).

## 9. Project branch restrictions

Project branch restrictions cho phép áp dụng branch permissions và merge settings trên tất cả repository trong project.

Ví dụ chính sách:

- Chỉ release maintainers được push trực tiếp vào `main`.
- Developer được tạo feature branches nhưng không được merge trực tiếp vào `main`.
- Release branches chỉ được merge bởi nhóm release.
- Pull request phải đáp ứng review và build conditions.

### Cấu hình

1. Mở **Projects → View all projects**.
2. Chọn project.
3. Chọn **More actions (…) → Settings**.
4. Chọn **Branch restrictions**.
5. Chọn **Add a branch restriction**.
6. Chọn branch name, branch type hoặc pattern.
7. Cấu hình write/merge access và merge settings.
8. Save.

### Branch name và branch pattern

| Rule | Nhánh khớp | Ý nghĩa |
| --- | --- | --- |
| `main` | Chỉ nhánh main | Quy tắc bảo vệ nhánh tích hợp chính. |
| `release/*` hoặc pattern tương ứng | Nhánh release | Giới hạn ai được push/merge vào release. |
| `PROJECT-*` | `PROJECT-1234`, `PROJECT-new` | Quy tắc cho branch có mã công việc. |
| Branch type `release` | Các nhánh được nhận diện là release type | Áp dụng theo branching model. |

Kiểm tra kỹ pattern trước khi lưu. Rule `*` có thể khớp rộng hơn dự kiến; nếu đồng thời có rule cho `main`, cả hai restriction có thể được áp dụng trên `main`.

### Thứ tự và chồng lấn rule

Atlassian mô tả một số quy tắc ưu tiên trong branch permission:

- DENY overrides ALLOW.
- Branch-specific rules có thể tác động khác với quyền chung không gắn với branch.
- Các rule chồng lấn phải được kiểm tra cùng nhau; không chỉ đọc rule cụ thể nhất.

Vì vậy, khi user không push được, hãy xem tất cả restriction khớp với branch đó thay vì chỉ nhìn một rule `main`.

Nguồn: [Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/).

## 10. Branch permissions và merge checks khác nhau thế nào?

Hai nhóm thiết lập thường được cấu hình cùng nhau nhưng kiểm soát các khía cạnh khác nhau.

| Thiết lập | Câu hỏi được kiểm soát | Ví dụ |
| --- | --- | --- |
| Branch permissions/restrictions | Ai được push hoặc merge vào branch? | Chỉ release maintainers được merge vào `main`. |
| Merge checks | Điều kiện nào cần đạt trước khi merge PR? | Có ít nhất hai approvals và build thành công. |

Merge checks có thể kiểm tra:

- Số lượng approvals tối thiểu.
- Approvals từ default reviewers.
- Không có reviewer yêu cầu thay đổi.
- Không còn PR tasks chưa giải quyết.
- Số build thành công của commit mới nhất.
- Khoảng cách commit với destination branch.
- Reset trạng thái Changes requested khi source branch thay đổi.
- Cho phép automatic merge khi build thành công.

### Lưu ý về gói Premium

Một số merge checks có thể hiển thị cảnh báo trên các gói không có Premium nhưng người dùng vẫn có thể merge. Tính năng ngăn merge khi còn check chưa đạt và một số điều kiện review nâng cao yêu cầu Bitbucket Premium.

Không ghi tài liệu nội bộ rằng “đã bật merge check” đồng nghĩa merge đã bị khóa. Hãy kiểm tra plan và tùy chọn enforcement cụ thể.

Nguồn: [Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/).

## 11. Project merge strategy

Merge strategy quyết định cách Git commit history được tạo khi pull request được merge vào repository.

Project admin có thể đặt default merge strategy tại project:

1. Mở project → **More actions (…) → Settings**.
2. Trong phần **Workflow**, chọn **Merge strategies**.
3. Chọn **Default merge strategy**.
4. Save.

### Một số merge strategy

| Strategy | Kết quả lịch sử |
| --- | --- |
| Merge commit | Tạo merge commit thể hiện việc hợp nhất hai nhánh. |
| Fast-forward | Di chuyển branch pointer khi target chưa phân kỳ. |
| Rebase, merge | Rebase commit của source lên target rồi tạo merge commit. |
| Rebase, fast-forward | Rebase source rồi fast-forward target. |
| Squash | Gộp các commit source thành một commit khi merge. |
| Squash, fast-forward only | Squash và chỉ chấp nhận nếu có thể fast-forward. |

Chọn strategy dựa trên cách nhóm muốn đọc history, truy vết commit và revert thay đổi. Không có một chiến lược phù hợp cho mọi repository.

### Khác biệt giữa repository mới và repository được thêm vào

Đây là điểm dễ bị bỏ sót:

- Repository **được tạo trong project** sẽ phản ánh project merge strategy.
- Repository **được thêm/chuyển vào project sau đó** cần mở repository settings và chọn inherit project settings để nhận project merge strategy.

Vì vậy, khi di chuyển repository từ project khác hoặc thêm repository cũ vào project, đừng giả định merge strategy tự đổi theo project mới.

Nguồn: [Set up a merge strategy for a project](https://support.atlassian.com/bitbucket-cloud/docs/set-up-a-merge-strategy-for-a-project/), [Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/).

## 12. Khi project setting và repository setting khác nhau

Một số setting có hành vi kế thừa rõ ràng, một số setting được áp dụng đồng thời, và một số có thể được repository cấu hình riêng.

| Trường hợp | Cách xử lý |
| --- | --- |
| Project permissions | Hiển thị ở repository như quyền kế thừa; chỉnh sửa tại project. |
| Project branch restrictions | Áp dụng cho mọi repository trong project; kiểm tra rule trùng và mức hạn chế cao hơn. |
| Default reviewers | Áp dụng theo project; repository settings có thể quy định khác. |
| Project merge strategy | Repo mới nhận mặc định; repo được thêm vào cần inherit project settings. |
| Branch deletion default | Đặt default cho PR mới; repo/branch permission có thể giới hạn hành vi. |
| Repository privacy | Kiểm tra riêng ở từng repository; project public không tự làm mọi repo public. |
| Repository-specific permissions | Có thể tồn tại ngoài project permissions; phải kiểm tra khi thu hồi quyền. |

### Ví dụ: Project restriction không bị repository setting nới lỏng

Giả sử project có restriction chỉ cho nhóm `release-maintainers` merge vào `main`. Một repository admin đặt repository-level rule cho phép mọi người merge vào `main`.

Không được mặc định rằng repository rule sẽ ghi đè project rule. Atlassian giải thích project-level và repository-level branch restrictions/merge checks không phải quan hệ cha-con đơn giản; quy tắc hạn chế hơn vẫn có thể được áp dụng. Hãy kiểm tra effective rule và thử bằng user đại diện.

Nguồn: [Cannot override project level merge check at Repository level](https://support.atlassian.com/bitbucket-cloud/kb/cannot-override-project-level-merge-check-at-repository-level/).

## 13. Thêm repository hiện có vào project

Repository phải thuộc cùng workspace trước khi được thêm vào project.

Có thể thêm từ project mới bằng **Add existing repositories**, hoặc chuyển repository qua repository settings:

1. Mở repository.
2. Chọn **More actions (…) → Settings**.
3. Trong phần repository details, chọn project đích.
4. Chọn **Save repository details**.
5. Mở lại repository và kiểm tra project breadcrumb.

Nếu repository đang public, không thể chuyển trực tiếp vào private project. Cần đánh giá visibility và quyền truy cập trước khi di chuyển.

### Checklist sau khi chuyển repository

- Xác nhận repository xuất hiện trong project đích.
- Kiểm tra project permissions đã áp dụng.
- Kiểm tra project branch restrictions có khớp branch names hiện tại không.
- Kiểm tra default reviewers trên PR mới.
- Mở repository merge strategy và bật inherit project settings nếu cần.
- Kiểm tra branching model và delete-source-branch default.
- Kiểm tra repository-specific permissions, webhooks, Pipelines và integrations.

Nguồn: [Add repositories to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-repositories-to-a-project/).

## 14. Tạo repository mới trong project

Khi tạo repository, chọn đúng workspace và project ngay từ đầu:

1. Chọn **Create → Repository**.
2. Chọn workspace.
3. Chọn project trong dropdown Project.
4. Đặt tên repository.
5. Giữ private nếu không có yêu cầu công khai.
6. Chọn Git làm version control system nếu phù hợp.
7. Chọn Create.

Khi project đã được sử dụng, việc tạo repository trực tiếp trong project giúp các project defaults liên quan được áp dụng theo cơ chế của từng setting.

Sau khi tạo, kiểm tra:

- Project permissions.
- Branch restrictions.
- Branching model.
- Default reviewers.
- Merge strategy.
- Repository privacy.
- Repository-specific exceptions.

Nguồn: [Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/).

## 15. Kiểm chứng tác động trên từng repository

Không chỉ nhìn thấy project settings đã lưu. Cần kiểm chứng hiệu quả ở repository.

### Ma trận kiểm chứng

| Kiểm tra | Repository mới | Repository cũ trong project | Repository vừa chuyển vào |
| --- | --- | --- | --- |
| Project permissions | Có | Có | Có |
| Project branch restrictions | Có | Có | Có |
| Default reviewers | Kiểm tra PR mới | Kiểm tra PR mới và repo-specific settings | Kiểm tra PR mới và repo-specific settings |
| Branching model | Kiểm tra branch type/prefix | Kiểm tra workflow hiện có | Kiểm tra branch model và naming |
| Merge strategy | Project default được phản ánh | Xem trạng thái hiện tại | Cần inherit project settings |
| Delete branch default | Kiểm tra PR mới | Không giả định PR cũ thay đổi | Kiểm tra PR mới sau khi chuyển |

### Kiểm tra bằng tài khoản thử nghiệm

Dùng một tài khoản đại diện cho từng nhóm:

- Read-only user: có thể clone/fetch nhưng không push.
- Developer: có thể push feature branch nhưng không thể merge trực tiếp vào branch được bảo vệ.
- Maintainer: có quyền quản trị phù hợp.
- External collaborator: chỉ có quyền ở repository được chỉ định, nếu có.

Tạo một pull request thử nghiệm và kiểm tra reviewer, merge strategy, merge checks và lựa chọn xóa source branch. Không dùng tài khoản admin duy nhất để xác minh mọi hành vi, vì admin có thể vượt qua hoặc không thể hiện đúng giới hạn của user thông thường.

## 16. Ví dụ cấu hình baseline cho project PAYMENTS

Giả sử workspace `acme-engineering` có project `PAYMENTS` với ba repository:

- `payments-api`
- `payments-web`
- `payments-infra`

Nhóm muốn developer cộng tác trên cả ba repository nhưng bảo vệ nhánh `main`.

### Baseline đề xuất

| Thành phần | Cấu hình project | Tác động |
| --- | --- | --- |
| `payments-maintainers` | Admin | Quản trị project và repositories. |
| `payments-developers` | Write | Push code trên các repo trong project. |
| `payments-readers` | Read | Đọc source. |
| Default reviewers | Platform reviewer và security reviewer | Tự động thêm vào PR theo project/repo setting. |
| Branching model | `main` là development branch, `release/*` là release workflow | Gợi ý branch type và tên branch thống nhất. |
| Branch restrictions | Giới hạn write/merge trên `main` và `release/*` | Bảo vệ các nhánh quan trọng trên mọi repo. |
| Merge checks | Yêu cầu approvals/build checks theo plan | Kiểm soát điều kiện PR. |
| Merge strategy | Squash cho lịch sử feature branch, hoặc chiến lược được nhóm thống nhất | Giữ history nhất quán trên repo mới. |

### Cách kiểm tra

1. Tạo `payments-api` mới trong project.
2. Xác nhận project permissions xuất hiện.
3. Tạo PR từ `feature/payment-status` vào `main`.
4. Xác nhận default reviewers được thêm.
5. Kiểm tra user developer có bị chặn push trực tiếp vào `main` theo branch restriction.
6. Kiểm tra merge checks và trạng thái build.
7. Kiểm tra merge strategy được chọn mặc định.
8. Thêm một repository cũ vào project và xác nhận merge strategy đã inherit project settings.

Kết quả cần được ghi theo từng repository, không ghi một dòng chung “Project baseline applied”.

## 17. Ví dụ: User vẫn truy cập được sau khi bị xóa khỏi project

**Bối cảnh:** User `contractor-a` bị xóa khỏi Project permissions nhưng vẫn clone được `payments-api`.

### Điều tra

1. Kiểm tra user có còn là workspace member không.
2. Kiểm tra user có nằm trong group được cấp workspace/repository access không.
3. Mở repository settings và kiểm tra quyền cấp trực tiếp.
4. Xác nhận repository không phải public.
5. Xác định nguồn cấp quyền còn lại.
6. Thu hồi ở đúng nơi quản lý quyền và kiểm tra lại bằng tài khoản đó.

**Bài học:** Xóa project permission chỉ loại bỏ quyền được cấp từ project; không tự xóa workspace membership hoặc quyền riêng ở repository.

## 18. Ví dụ: Repository cũ không nhận merge strategy mới

**Bối cảnh:** Project đổi default merge strategy từ Merge commit sang Squash. Repository mới dùng Squash, nhưng repository cũ vẫn dùng Merge commit.

### Điều tra

1. Mở project settings → Merge strategies và xác nhận giá trị mới.
2. Mở repository cũ → Settings → Pull request/Merge settings.
3. Kiểm tra repository có đang inherit project settings không.
4. Chọn inherit project settings nếu repository cần tuân theo project default.
5. Mở PR thử nghiệm và xác nhận strategy mặc định.

**Bài học:** Project merge strategy tự phản ánh trên repository tạo mới; repository được thêm vào project cần được cấu hình inherit project settings.

## 19. Ví dụ: Repository mới không tạo được default branch

Một số branch restriction ở cấp project có thể ngăn người tạo repository ghi vào branch mặc định ban đầu.

Nếu repository mới không tạo được branch mặc định:

1. Mở Project settings → Branch restrictions.
2. Kiểm tra restriction áp dụng lên tên branch mặc định dự kiến.
3. Xác nhận user tạo repository có write access cần thiết theo restriction.
4. Kiểm tra branch pattern có quá rộng, ví dụ `*`, không.
5. Chỉnh rule trong môi trường thử nghiệm hoặc theo change process.
6. Tạo repository mới và xác nhận branch mặc định được tạo.

Nguồn: [No default branch is generated when creating a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/no-default-branch-is-generated-when-creating-a-repository-in-bitbucket-cloud/).

## 20. Theo dõi thay đổi project settings bằng audit log

Khi nhiều project admin cùng quản lý một project, audit trail giúp xác định ai đã thay đổi setting và thời điểm nào.

Các hoạt động Bitbucket Cloud có thể ghi nhận:

- Created/updated/deleted project.
- Updated project branching model.
- Updated project merge strategy.
- Updated project pull request setting.
- Updated project member/group permission.
- Updated repository branch restrictions.
- Updated repository permissions.
- Moved repository to another project.

Khi điều tra thay đổi ngoài dự kiến:

1. Xác định thời gian bắt đầu ảnh hưởng.
2. Tìm audit event gần thời điểm đó.
3. Xác định actor và đối tượng thay đổi.
4. Đối chiếu với change request.
5. Kiểm tra repository bị tác động.
6. Khôi phục setting trước đó nếu có phê duyệt và bằng chứng.

Nguồn: [Audit log activities database](https://support.atlassian.com/security-and-access-policies/docs/audit-log-activities-database/).

## 21. Runbook triển khai project defaults

Thực hiện theo thứ tự để giảm rủi ro:

1. **Inventory:** liệt kê repository trong project, privacy, admins, groups, branch names, reviewers và merge strategy.
2. **Chốt baseline:** xác định quyền, reviewer, branch model, branch restrictions, merge checks và merge strategy.
3. **Phân tích ngoại lệ:** đánh dấu repository cần rule riêng do release, compliance hoặc vận hành.
4. **Kiểm tra plan:** xác nhận các merge checks cần enforcement có được hỗ trợ bởi Bitbucket plan không.
5. **Thử nghiệm:** áp dụng trên project/repository sandbox.
6. **Triển khai project settings:** thay đổi một nhóm setting mỗi lần.
7. **Kiểm tra repository:** xác minh cả repository mới, hiện có và vừa được chuyển vào.
8. **Kiểm tra user:** dùng tài khoản Read, Write và Admin để xác nhận effective access.
9. **Kiểm tra PR:** tạo PR thử để xem reviewer, merge check và merge strategy.
10. **Lưu evidence:** ghi project, repo, setting, người xác nhận, thời gian và kết quả.
11. **Theo dõi:** kiểm tra ticket/incident sau khi thay đổi.
12. **Rollback:** khôi phục setting đã ghi nhận nếu workflow quan trọng bị ảnh hưởng.

Không thay đổi nhiều setting cùng lúc rồi mới kiểm tra. Khi có lỗi, thay đổi từng nhóm giúp xác định nguyên nhân nhanh hơn.

## 22. Checklist trước và sau khi thay đổi

### Trước khi cấu hình

- [ ] Xác định đúng workspace và project.
- [ ] Có danh sách repository hiện có trong project.
- [ ] Biết repository nào public/private.
- [ ] Có danh sách workspace groups và project members.
- [ ] Đã rà soát repository-specific permissions.
- [ ] Đã thống nhất branch naming convention.
- [ ] Đã xác định branch nào cần bảo vệ.
- [ ] Đã chọn default reviewers có quyền phù hợp.
- [ ] Đã thống nhất merge strategy.
- [ ] Đã xác nhận plan hỗ trợ enforcement merge checks.

### Sau khi cấu hình

- [ ] Project permissions áp dụng đúng cho repository hiện có và mới.
- [ ] Không có user ngoài phạm vi vẫn truy cập do quyền ở workspace/repository.
- [ ] Project branch restrictions khớp mọi repository cần bảo vệ.
- [ ] Không có branch pattern quá rộng hoặc chồng lấn ngoài ý muốn.
- [ ] Default reviewers xuất hiện trong PR mới.
- [ ] Branching model phản ánh quy ước của nhóm.
- [ ] Merge strategy đúng trên repository mới.
- [ ] Repository được thêm vào đã inherit project merge strategy khi cần.
- [ ] Delete source branch default được kiểm tra trên PR mới.
- [ ] Merge checks hiển thị/enforce đúng theo plan.
- [ ] Đã thử bằng tài khoản có quyền khác nhau.
- [ ] Đã lưu audit/change evidence.

## 23. Bài thực hành

**Bối cảnh:** Workspace `acme-engineering` có project `PAYMENTS`, gồm `payments-api`, `payments-web` và `payments-infra`. Nhóm muốn áp dụng quy tắc chung để bảo vệ `main` và thống nhất pull request.

### Phần A — Thiết kế quyền

1. Tạo ba nhóm `payments-maintainers`, `payments-developers`, `payments-readers`.
2. Chọn permission phù hợp cho từng nhóm.
3. Giải thích vì sao Create có phạm vi lớn hơn quyền tạo repository đơn thuần.
4. Xác định những nơi cần kiểm tra nếu user vẫn truy cập được sau khi bị xóa khỏi project.

### Phần B — Cấu hình PR

1. Thêm hai default reviewers ở project.
2. Tạo PR thử ở `payments-api` và `payments-web`.
3. Xác nhận reviewer được thêm tự động.
4. Tạo repository-level default reviewer khác và quan sát hành vi.
5. Nêu lý do reviewer không đồng nghĩa approval.

### Phần C — Bảo vệ branch

1. Cấu hình branching model cho feature/release/hotfix.
2. Tạo branch restriction cho `main`.
3. Tạo rule cho `release/*`.
4. Kiểm tra pattern overlap với `*`.
5. Thiết lập merge checks phù hợp và xác định điều kiện cần Premium để block merge.

### Phần D — Kiểm tra repository được thêm vào project

1. Chuyển một repository cũ vào `PAYMENTS`.
2. Kiểm tra project permissions và branch restrictions.
3. Kiểm tra default reviewers.
4. Mở repository merge settings và inherit project settings.
5. Tạo PR mới để xác nhận merge strategy.
6. Ghi lại những setting không tự động áp dụng giống nhau.

### Câu hỏi tự kiểm tra

1. Project nằm ở đâu trong cấu trúc workspace/project/repository?
2. Project permissions áp dụng lên repository hiện có hay chỉ repository mới?
3. Create khác Write như thế nào?
4. Xóa user khỏi project có xóa workspace membership không?
5. Xóa project permission có xóa quyền được cấp trực tiếp ở repository không?
6. Default reviewers được thêm vào loại đối tượng nào?
7. Reviewer cần điều kiện quyền nào?
8. Branch restrictions cấp project tác động tới những repository nào?
9. `main` và `*` có thể cùng khớp một branch không?
10. Merge checks khác branch permissions như thế nào?
11. Điều kiện nào để merge checks thực sự ngăn merge?
12. Project merge strategy tự phản ánh trên repository nào?
13. Repository được thêm vào project cần thao tác gì để nhận merge strategy?
14. Branching model giúp gì cho branch naming và PR?
15. Delete source branch default có tác động ngược lên PR cũ không?
16. Public project có bắt buộc mọi repository public không?
17. Có thể chuyển public repository trực tiếp vào private project không?
18. Cần kiểm tra gì sau khi thay đổi project defaults?

**Gợi ý:** (1) Project nằm trong workspace và chứa repository; (2) cả repository cũ và mới; (3) Create tạo repo và có Write trên toàn bộ repo project; (4) không; (5) không; (6) pull requests trong repositories thuộc project; (7) là workspace member và nên có ít nhất Read project permission; (8) mọi repository trong project; (9) có; (10) branch permission giới hạn ai được push/merge, merge checks kiểm tra điều kiện PR; (11) cần gói Premium cho tùy chọn enforce tương ứng; (12) repository được tạo trong project; (13) inherit project settings; (14) chuẩn hóa branch type/prefix và nhánh dev/prod; (15) không, chỉ PR mới; (16) không; (17) không; (18) permissions, restrictions, reviewers, merge strategy, privacy và PR thử.

## 24. Tài liệu Atlassian tham khảo

1. [Configure project settings](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-settings/) — danh mục các thiết lập có thể quản lý ở cấp project.
2. [Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/) — tạo project và phân biệt public/private.
3. [Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/) — quyền Admin/Create/Write/Read và quyền kế thừa.
4. [Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/) — branch permissions, patterns, merge checks và phạm vi project.
5. [Add default reviewers to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-default-reviewers-to-a-project/) — reviewer mặc định trên PR của repositories trong project.
6. [Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/) — branch types, naming, development/production branches và delete-source-branch default.
7. [Set up a merge strategy for a project](https://support.atlassian.com/bitbucket-cloud/docs/set-up-a-merge-strategy-for-a-project/) — project merge strategy và repository inheritance.
8. [Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) — cấu hình PR và merge ở repository level.
9. [Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/) — cách các merge strategies thay đổi Git history.
10. [Add repositories to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-repositories-to-a-project/) — thêm/chuyển repository vào project.
11. [Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/) — workspace groups và quyền truy cập.
12. [Cannot override project level merge check at Repository level](https://support.atlassian.com/bitbucket-cloud/kb/cannot-override-project-level-merge-check-at-repository-level/) — cách project và repository merge restrictions cùng được áp dụng.
13. [Audit log activities database](https://support.atlassian.com/security-and-access-policies/docs/audit-log-activities-database/) — audit events của project và repository.

## Tổng kết

Project settings giúp chuẩn hóa cách nhiều repository được quản lý, nhưng phải hiểu đúng cơ chế tác động của từng loại setting. Project permissions cấp quyền trên các repository trong project; branch restrictions áp dụng trên toàn bộ repository; default reviewers được thêm vào PR theo quy tắc project/repository; branching model chuẩn hóa cách đặt và sử dụng branch; merge strategy có quy tắc kế thừa riêng cho repository mới và repository được chuyển vào. Hãy kiểm tra từng repository bằng tài khoản và PR thử nghiệm, đối chiếu audit log và lưu baseline trước khi thay đổi. Chỉ khi xác minh được effective permissions, branch rules, reviewers và merge behavior mới có thể kết luận project defaults đã được áp dụng đúng.
