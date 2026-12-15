# Cấu hình branch permissions và merge checks theo phiên bản

## Mục tiêu bài học

Trong mô-đun **COLLABORATION_BITBUCKET**, các nhóm dùng workspace, repository Git, phân quyền, branch, pull request (PR), code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để quản lý thay đổi mã. Với **Bitbucket Data Center**, quản trị viên có thể kiểm soát quyền thao tác trên nhánh ở cấp project/repository và đặt điều kiện bắt buộc trước khi merge PR.

Hai nhóm cấu hình này liên quan chặt chẽ nhưng giải quyết hai câu hỏi khác nhau:

- **Branch permissions:** Ai được push, xóa, sửa lịch sử hoặc tạo một nhánh thuộc pattern được bảo vệ?
- **Merge checks:** PR cần đáp ứng những điều kiện nào để được merge, chẳng hạn approvals, build thành công, task hoàn tất hoặc Code Insights report đạt yêu cầu?

Một quy trình PR an toàn thường cần cả hai. Nếu chỉ đặt merge checks mà vẫn cho phép direct push, người có quyền ghi có thể đi vòng qua PR. Nếu chỉ chặn direct push mà không có merge checks, PR vẫn có thể được merge khi thiếu review hoặc CI chưa đạt.

Sau bài học, bạn có thể:

1. Phân biệt global permissions, project/repository permissions, branch permissions và merge checks.
2. Cấu hình branch permissions ở cấp project cho nhiều repository hoặc ở cấp repository cho một ngoại lệ hẹp.
3. Chọn branch name, branch pattern hoặc branching model làm phạm vi áp dụng.
4. Hiểu các restriction: Prevent all changes, Prevent branch creation, Prevent deletion, Prevent rewriting history và Prevent changes without a pull request.
5. Thiết kế exemptions cho users, groups và SSH access keys mà không làm mất ý nghĩa của policy.
6. Cấu hình năm merge checks mặc định, Code Insights checks, required builds và custom merge checks.
7. Phân biệt kế thừa project với override repository; hiểu các thay đổi quan trọng ở Bitbucket 8.10, 9.4 và 10.2.
8. Kiểm thử effective behavior bằng PR/Git operation trên sandbox và dùng REST API để kiểm kê.
9. Xây dựng baseline, quy trình phê duyệt ngoại lệ, audit và rollback theo phiên bản cài đặt.

> **Phạm vi và mốc tài liệu:** Bài dành cho **Bitbucket Data Center**, không phải Bitbucket Cloud. Tại ngày **15/12/2026**, bài dùng bộ tài liệu Bitbucket Data Center **11.0** làm mốc đối chiếu hiện hành đã tra cứu và chỉ rõ các tính năng được giới thiệu ở các phiên bản trước. Giao diện và khả năng cụ thể phải được xác minh trên đúng phiên bản đang cài đặt. Các tên project, repository, branch và groups đều là ví dụ giả lập. Không thử force push, xóa nhánh, thay merge policy hoặc nâng cấp production chỉ để hoàn thành bài học.

## 1. Phân biệt branch permissions và merge checks

### 1.1. Branch permissions kiểm soát thao tác Git trên refs

Branch permission là một **restriction** được áp dụng sau khi Bitbucket đã xác định user có quyền project/repository hay không. Nó giới hạn các thao tác trên một branch, branch type, pattern hoặc ref phù hợp.

Nếu repository không có branch permissions, người đã có commit access có thể push lên các nhánh theo quyền ghi của họ. Khi có restriction, Bitbucket kiểm tra người thực hiện có được phép cập nhật ref đó hay không và từ chối Git operation nếu không đáp ứng.

Ví dụ:

~~~text
Repository: orders-api

Project permission:
  group backend-dev = Write

Branch permission:
  main = Prevent changes without a pull request
  release/** = Prevent rewriting history + Prevent deletion

Kết quả mong muốn:
  backend-dev vẫn có thể push feature branch
  backend-dev không push trực tiếp lên main
  backend-dev không force push hoặc xóa release/*
  thay đổi main đi qua PR và merge checks
~~~

Branch permissions không thay thế project/repository permissions. User vẫn phải có quyền đọc/ghi phù hợp trước khi branch restriction có ý nghĩa.

### 1.2. Merge checks kiểm soát thao tác merge PR

Merge check là điều kiện Bitbucket đánh giá khi một PR được merge. Các điều kiện có thể dựa trên số reviewer đã approve, tất cả reviewer đã approve hay chưa, reviewer có đánh dấu Changes requested hay không, PR tasks đã hoàn tất chưa, có đủ build thành công hay không, Code Insights report có đạt yêu cầu không hoặc kết quả của merge check plugin do tổ chức cài đặt.

Ví dụ:

~~~text
PR: feature/order-export -> main

Review:
  2 approvals required
  no reviewer has selected Changes requested

Tasks:
  all tasks resolved

CI:
  orders-api-unit = SUCCESSFUL
  orders-api-security = SUCCESSFUL

Merge:
  allowed only when all required checks pass
~~~

Merge check không tự ngăn một người push trực tiếp lên main. Muốn bắt buộc thay đổi đi qua PR, cần branch permission phù hợp.

### 1.3. Bảng phân biệt

| Câu hỏi | Branch permissions | Merge checks |
| --- | --- | --- |
| Chặn direct push vào main | Có, dùng Prevent changes without a pull request | Không |
| Chặn force push/rewrite history | Có, dùng Prevent rewriting history | Không trực tiếp |
| Chặn xóa branch/tag | Có, dùng Prevent deletion | Không |
| Chặn tạo branch mới theo pattern | Có từ 9.4 với restriction riêng Prevent branch creation | Không |
| Yêu cầu 2 approvals | Không | Có |
| Yêu cầu default reviewers approve | Không | Có thể kết hợp default reviewers và approval check |
| Yêu cầu build cụ thể pass | Không | Có, dùng Required builds |
| Yêu cầu Code Insights report pass | Không | Có |
| Phạm vi cấu hình | Project hoặc repository | Project hoặc repository; một số check có cơ chế riêng |
| Tác động khi push Git | Kiểm tra quyền cập nhật ref | Không phải cơ chế kiểm tra direct push |
| Tác động khi merge PR | Restriction có thể giới hạn thao tác cập nhật nhánh | Kiểm tra điều kiện merge của PR |

**Quy tắc thiết kế:** Branch permission bảo vệ đường ghi vào branch; merge checks bảo vệ chất lượng và sự chấp thuận của thay đổi trước khi merge.

## 2. Phạm vi quyền trong Bitbucket Data Center

### 2.1. Global, project và repository permissions

Bitbucket có nhiều lớp quyền:

| Lớp | Phạm vi | Ví dụ |
| --- | --- | --- |
| **Global permissions** | Toàn instance Bitbucket | Licensed user, tạo project, admin, system admin |
| **Project permissions** | Tất cả repositories trong project | Read, Write, Admin |
| **Repository permissions** | Một repository | Read, Write, Admin |
| **Branch permissions** | Một branch, branch pattern hoặc branch type trong project/repo | Chặn push trực tiếp vào main |
| **Merge checks** | Điều kiện merge PR trong project/repo | Tối thiểu 2 approvals |

Global permission không phải một bộ branch rule toàn instance. Branch permissions được tạo ở **project** hoặc **repository**; global permissions là lớp quyền tổng thể của tài khoản.

### 2.2. Branch permission là restriction được kiểm tra sau quyền ghi

Giả sử user có Repository Write nhưng bị branch permission chặn cập nhật main:

~~~text
User: developer-a
Repository: orders-api
Repository permission: Write

Branch restrictions:
  main:
    Prevent changes without a pull request

Thử:
  git push origin HEAD:main

Kết quả:
  Bitbucket từ chối cập nhật main
  User vẫn có thể push feature branch nếu không bị rule khác chặn
~~~

Không cấp Repository Admin chỉ để cho một developer vượt branch restriction. Ngoại lệ phải được cấp cho user/group/access key cụ thể và có lý do, owner cùng ngày rà soát.

### 2.3. Cấp project và repository có quan hệ cộng dồn

- **Project branch permissions** áp dụng cho tất cả repositories thuộc project.
- **Repository branch permissions** bổ sung thêm restrictions cho repository cụ thể.
- Tạo rule ở repository không xóa rule project.
- Một exemption trong repository rule chỉ liên quan đến rule đó; không tự miễn user khỏi project rule.
- Nếu nhiều rules cùng match một ref, phải đánh giá tất cả rules và exemptions tương ứng.

Ví dụ:

~~~text
Project CORE:
  main -> Prevent changes without a pull request
  main -> Prevent deletion

Repository payments-api:
  main -> Prevent rewriting history

Effective policy trên payments-api/main:
  direct push bị chặn
  branch deletion bị chặn
  history rewrite bị chặn
~~~

Đây là lý do phải kiểm tra **effective behavior**, không chỉ nhìn danh sách rule tại repository.

## 3. Xác định nhánh cần bảo vệ

### 3.1. Ba cách chọn phạm vi

Khi tạo branch permission, Bitbucket cho phép chọn Branch name, Branch pattern hoặc Branching model:

1. **Branch name:** một nhánh cụ thể, ví dụ `main`.
2. **Branch pattern:** nhiều nhánh theo pattern, ví dụ `release/**`.
3. **Branching model:** một branch type đã được định nghĩa trong branching model, ví dụ Release hoặc Development.

| Lựa chọn | Khi dùng | Điểm cần kiểm tra |
| --- | --- | --- |
| Branch name | Bảo vệ main hoặc nhánh production cố định | Repository có đúng tên branch không |
| Branch pattern | Bảo vệ mọi nhánh release/hotfix | Pattern có match nhánh lồng nhau và tags ngoài dự kiến không |
| Branching model | Tổ chức đã chuẩn hóa Feature/Release/Hotfix | Branching model có cấu hình và nhất quán giữa repos không |

### 3.2. Hiểu cú pháp pattern

Bitbucket sử dụng pattern tương tự Apache Ant:

| Wildcard | Ý nghĩa |
| --- | --- |
| `?` | Một ký tự, không bao gồm dấu phân cách path |
| `*` | Không hoặc nhiều ký tự, không vượt qua dấu phân cách path |
| `**` | Không hoặc nhiều path segments |

Ví dụ:

| Pattern | Phạm vi ví dụ |
| --- | --- |
| `main` | Nhánh main |
| `release/*` | `release/2.1`, `release/3.0` |
| `release/**` | `release/2.1`, `release/2026/q4`, `release/customer/a` |
| `hotfix/**` | Các nhánh hotfix ở nhiều cấp |
| `*` | Pattern rộng, cần kiểm tra kỹ trước khi dùng |
| `tags/**` | Có thể match refs trong namespace tags/tên phù hợp |

**Lưu ý quan trọng:** Pattern branch permissions có thể match cả branch và tag refs. Không giả định rule chỉ ảnh hưởng nhánh. Khi bảo vệ `release/**`, kiểm tra cả các tag hoặc ref lồng nhau có thể khớp pattern.

Các pattern match theo suffix của fully qualified ref. Một branch Git có tên `main` được biểu diễn dưới dạng `refs/heads/main`; tag có dạng `refs/tags/{tag-name}`.

### 3.3. Kiểm thử pattern trước khi áp dụng

Dùng bảng thử:

| Ref cần kiểm tra | Có nên match `release/**`? |
| --- | --- |
| `refs/heads/release/2.1` | Có |
| `refs/heads/release/2026/q4` | Có |
| `refs/heads/feature/release-note` | Không |
| `refs/heads/main` | Không |
| `refs/tags/release/2.1` | Có thể match theo namespace/pattern; phải xác minh |

Không dùng pattern quá rộng rồi mới kiểm tra production. Tạo sandbox có các branch/tag tên tương tự, kiểm tra rule trong UI và thử push với tài khoản có quyền khác nhau.

## 4. Các loại branch permission

### 4.1. Prevent all changes

Ngăn push vào branch/branches được chọn và hạn chế tạo branch mới trùng với branch hoặc pattern đó.

Dùng khi một ref phải hoàn toàn bất biến trong workflow, ví dụ nhánh đã khóa để lưu snapshot hoặc nhánh được kiểm soát bằng quy trình đặc biệt.

Không chọn Prevent all changes cho main nếu nhóm vẫn cần merge PR bình thường mà chưa kiểm thử cơ chế merge. Để bắt buộc thay đổi đi qua PR, cân nhắc **Prevent changes without a pull request**.

### 4.2. Prevent branch creation — từ Bitbucket 9.4

Restriction này ngăn tạo branch mới match branch name hoặc pattern được chỉ định.

Ví dụ:

~~~text
release/**:
  Prevent branch creation
  Exemption: release-managers

hotfix/**:
  Prevent branch creation
  Exemption: incident-commanders
~~~

Ứng dụng: chỉ release managers tạo release branches; chỉ nhóm điều phối incident tạo hotfix branches; tránh người dùng tạo branch release ngoài quy trình.

**Version boundary:** Bitbucket Data Center **9.4** giới thiệu permission riêng để hạn chế tạo branch mới theo branch pattern hoặc branching model. Trong các phiên bản cũ hơn, không được giả định branch permissions thông thường sẽ chặn branch creation; tài liệu phiên bản cũ mô tả restrictions chủ yếu áp dụng lên updates của branch/tag đã tồn tại.

### 4.3. Prevent deletion

Ngăn xóa branch hoặc tag được chọn. Dùng cho main, production branches, release branches cần giữ phục vụ maintenance và release tags dùng cho audit/rollback.

Tránh bảo vệ tất cả feature branches vô thời hạn. Branch đã merge có thể được dọn theo retention policy, trong khi release tags quan trọng vẫn cần giữ.

### 4.4. Prevent rewriting history

Ngăn rewrite lịch sử trên branch được chọn, ví dụ force push hoặc rebase làm thay đổi lịch sử đã công bố.

Dùng cho main, production/release branches, branch chia sẻ bởi nhiều đội và refs được CI/CD hoặc deployment systems sử dụng.

Không bật ngoại lệ force push rộng cho một nhóm developer. Nếu cần sửa lịch sử, lập change window, backup, thông báo contributor và dùng owner có thẩm quyền.

### 4.5. Prevent changes without a pull request

Ngăn direct push thay đổi vào branch được chọn; thay đổi phải đi qua PR.

Đây thường là restriction cốt lõi cho branch tích hợp hoặc production:

~~~text
main:
  Prevent changes without a pull request

release/**:
  Prevent changes without a pull request
  Prevent rewriting history
  Prevent deletion
~~~

Developer vẫn có thể push branch nguồn feature nếu có quyền Write. Sau đó mở PR, review, chạy CI và merge khi checks đạt.

### 4.6. Exemptions cho user, group và access key

Khi tạo rule, quản trị viên có thể miễn restriction cho user cụ thể, group hoặc SSH access key.

Exemption có nghĩa rule đó không áp dụng cho danh tính/credential được chọn. Nếu không khai báo exemption, restriction áp dụng cho mọi người thuộc phạm vi match.

Ví dụ:

~~~text
Rule:
  Branch: main
  Restriction: Prevent changes without a pull request
  Exemptions:
    - group: release-automation

Lý do:
  Bot release cần cập nhật version metadata qua quy trình được kiểm soát.

Điều kiện:
  credential riêng, owner rõ ràng, scope tối thiểu,
  audit log, rotation và kiểm thử pipeline.
~~~

Không tạo exemption chỉ vì một pipeline đang lỗi. Xác định source branch, credential, job và nhu cầu push trước khi thay đổi policy.

## 5. Cấu hình branch permissions ở cấp project

### 5.1. Khi nào nên dùng project-level rules?

Dùng project-level branch permissions khi nhiều repositories cùng cần một baseline, ví dụ mọi repo thuộc project CORE đều bảo vệ main, mọi repo thuộc project PLAT đều bảo vệ release branches hoặc một team quản lý cùng workflow branch.

Project rule giúp giảm số cấu hình lặp lại và tránh một repository mới bị bỏ sót.

### 5.2. Các bước cấu hình

Cần quyền **Project Admin**:

1. Mở project trong Bitbucket Data Center.
2. Chọn **Project settings**.
3. Chọn **Branch permissions**.
4. Chọn **Add permission**.
5. Chọn phạm vi theo Branch name, Branch pattern hoặc Branching model.
6. Chọn Restriction cần áp dụng.
7. Thêm exemptions cho user/group/access key nếu có lý do.
8. Kiểm tra lại phạm vi và exemptions.
9. Chọn Create.
10. Ghi nhận change ticket, người phê duyệt, project và ngày rà soát.

### 5.3. Ví dụ baseline project

~~~text
Project: CORE

Rule 1
  Matcher: main
  Restriction: Prevent changes without a pull request
  Exemptions: none

Rule 2
  Matcher: main
  Restriction: Prevent rewriting history
  Exemptions: none

Rule 3
  Matcher: main
  Restriction: Prevent deletion
  Exemptions: none

Rule 4
  Matcher: release/**
  Restriction: Prevent rewriting history
  Exemptions: release-managers (nếu policy cần)

Rule 5
  Matcher: release/**
  Restriction: Prevent deletion
  Exemptions: none
~~~

Đây là mẫu minh họa, không phải cấu hình tự động do Bitbucket tạo. Kiểm tra workflow của từng repo trước khi áp dụng.

### 5.4. Quyền và phạm vi tác động

- Project Admin có thể tạo branch permissions cho tất cả repositories trong project.
- Repository Admin có thể thêm branch permission riêng.
- Project rule có thể ảnh hưởng đến repositories mới được thêm vào project.
- Thay đổi project rule cần thông báo cho tất cả team sở hữu repository trong project.
- Branch permission không thay thế repository/project access control.

## 6. Cấu hình branch permissions ở cấp repository

### 6.1. Khi nào cần repository-level rules?

Dùng repository-level rule cho ngoại lệ có lý do, ví dụ một repo cần thêm bảo vệ cho production, repo có release branches với naming convention riêng, một repo cần bảo vệ stable branches hoặc có automation identity đặc biệt được duyệt.

Repository rule **bổ sung** vào branch permissions được đặt ở cấp project. Không dùng repository-level exemption để giả định có thể xóa một restriction của project.

### 6.2. Các bước cấu hình

Cần quyền **Repository Admin**:

1. Mở repository.
2. Chọn **Repository settings**.
3. Chọn **Branch permissions**.
4. Chọn **Add permission**.
5. Chọn branch name/pattern/branching model.
6. Chọn restriction.
7. Thêm exemptions nếu có phê duyệt.
8. Chọn Create.
9. Kiểm tra project rules vẫn được áp dụng.
10. Thử operation trên sandbox hoặc branch kiểm thử.

### 6.3. Ví dụ project + repository rules

~~~text
Project CORE:
  main:
    Prevent changes without a pull request
    Prevent deletion

Repository payments-api:
  production:
    Prevent rewriting history
    Prevent deletion

Repository orders-api:
  release/**:
    Prevent branch creation (nếu phiên bản hỗ trợ)
~~~

Nếu payments-api có branch main và production, mỗi branch chịu các rule phù hợp theo matcher. Kiểm tra effective access thay vì kết luận theo tên repository.

## 7. Version boundary của branch permissions

### 7.1. Bitbucket trước 9.4

Tài liệu của các phiên bản cũ mô tả branch permissions là restrictions được kiểm tra sau project/repository permissions. Chúng ngăn push hoặc xóa không được phép và được áp dụng theo branch name, pattern hoặc branching model.

Tuy nhiên, tài liệu trước khi có restriction riêng cho branch creation nêu rằng branch permissions không tự chặn việc tạo branch mới; chúng được kiểm tra khi cập nhật branch/tag đã tồn tại.

Khi quản trị instance cũ:

- Không giả định Prevent changes without a pull request cũng khóa tạo branch.
- Không giả định Prevent deletion ngăn mọi loại tạo ref.
- Dùng project/repository permissions để kiểm soát ai có thể tạo branch theo khả năng phiên bản.
- Nếu cần hạn chế branch creation theo pattern, xác minh phiên bản hỗ trợ; lập kế hoạch nâng cấp nếu đây là yêu cầu bắt buộc.

### 7.2. Từ Bitbucket Data Center 9.4

Atlassian bổ sung restriction **Prevent branch creation**.

Có thể áp dụng theo branch name, branch pattern hoặc branching model. Restriction này hữu ích cho quy trình cascading merge hoặc quy trình release cần giới hạn người tạo nhánh.

**Không nhầm:** Prevent all changes có thể chặn push và hạn chế tạo branch trùng pattern; Prevent branch creation là restriction riêng để chặn tạo nhánh mới theo matcher.

### 7.3. Từ Bitbucket Data Center 8.10: kiểm soát thay đổi cấu hình

Bitbucket 8.10 bổ sung cơ chế quản trị nghiêm ngặt hơn đối với một số cấu hình cấp project:

- Merge checks.
- Merge strategies.
- Branch settings (chẳng hạn branching model).
- Hooks.

Với các setting được hỗ trợ, project admin có thể chọn **Don't allow changes** ở cấp repository. Khi bật restriction, cấu hình custom đã lưu ở repository cho setting đó có thể bị xóa và repository kế thừa cấu hình project.

**Phân biệt rõ:** Đây là cơ chế khóa customization cho các loại setting được Atlassian nêu; không nên coi nó là một nút khóa chung cho mọi loại branch permission ACL. Branch permissions project/repository vẫn phải được kiểm tra theo rule riêng.

### 7.4. Từ Bitbucket Data Center 10.2: merge queues

Merge queues được giới thiệu trong Bitbucket Data Center **10.2**.

Chúng không thay thế branch permissions hay merge checks. Merge queue thêm bước xếp PR vào hàng đợi, tạo merge result commit và chạy required builds/checks trên nội dung dự kiến sẽ đi vào target branch.

### 7.5. Bitbucket Data Center 11.0 — mốc tài liệu hiện hành

Tài liệu 11.0 tiếp tục mô tả branch permissions ở project và repository, năm default merge checks, kế thừa project và override repository, restrict repository-level merge check customization từ 8.10, Code Insights merge checks, required builds và merge queues.

Khi đối chiếu một instance, luôn xem **version/build number thực tế** và documentation tương ứng. Tài liệu của phiên bản mới không bảo đảm mọi menu hoặc feature tồn tại trên instance cũ.

## 8. Branch permissions theo workflow

### 8.1. Baseline cho main

Một baseline thông dụng:

| Restriction | Mục tiêu |
| --- | --- |
| Prevent changes without a pull request | Không cho direct push vào main |
| Prevent rewriting history | Không force push/rebase lịch sử main |
| Prevent deletion | Không xóa main |
| Merge checks | Yêu cầu approvals, CI, tasks hoàn tất |

Cần kiểm tra cách các branch permissions tương tác với server-side merge. Dùng sandbox PR và tài khoản có quyền khác nhau để xác nhận rằng nhóm review/release vẫn merge được đúng quy trình.

### 8.2. Baseline cho release branches

~~~text
Matcher: release/**

Restrictions:
  Prevent rewriting history
  Prevent deletion

Optional:
  Prevent changes without a pull request
  Prevent branch creation (9.4+)
~~~

Một số tổ chức tạo release branch từ release automation; nhóm khác để release manager tạo. Chọn restriction theo mô hình phát hành, không áp dụng tất cả chỉ vì tên branch có chữ release.

### 8.3. Baseline cho feature branches

Feature branches thường cần cho developer push thường xuyên. Có thể để người có Write push lên feature branch, đồng thời dùng PR để tích hợp vào main.

Không nên đặt Prevent all changes cho toàn bộ feature branches nếu workflow yêu cầu developer cập nhật branch thường xuyên.

### 8.4. Baseline cho hotfix

~~~text
hotfix/**:
  Prevent rewriting history
  Prevent deletion
  Optional: Prevent branch creation
  Exemptions: incident-commanders / release-managers
~~~

Hotfix cần tốc độ, nhưng vẫn cần kiểm soát người tạo branch, reviewer, build và người merge. Quy trình khẩn cấp phải có audit và review sau incident.

### 8.5. Bảng gợi ý theo loại branch

| Branch type | Direct push | Force push | Delete | PR/merge checks |
| --- | --- | --- | --- | --- |
| main | Chặn | Chặn | Chặn | Bắt buộc |
| release/** | Theo policy; thường qua PR | Chặn | Chặn | Bắt buộc |
| hotfix/** | Có thể hạn chế theo incident owner | Chặn sau khi chia sẻ | Chặn trong thời gian release | Bắt buộc hoặc emergency workflow |
| feature/** | Cho phép với Write | Theo policy | Cho phép dọn sau merge | PR khi tích hợp |
| experiment/** | Theo sandbox policy | Có thể cho phép | Cho phép | Không dùng cho production |

Đây là baseline gợi ý; điều chỉnh theo phân loại dữ liệu và quy trình release.

## 9. Năm merge checks mặc định

### 9.1. All reviewers approve

Yêu cầu tất cả reviewers trên PR approve trước khi merge.

Dùng khi danh sách reviewer đã được xác định có chủ đích. Nếu PR thêm nhiều người vào reviewer list, check này có thể tạo bottleneck vì tất cả đều phải approve.

### 9.2. Minimum approvals

Yêu cầu số lượng approvals tối thiểu.

Ví dụ:

~~~text
Minimum approvals: 2

PR reviewers:
  reviewer-a: Approved
  reviewer-b: Approved
  reviewer-c: Unapproved

Điều kiện số lượng approvals:
  PASS (2 approvals)
~~~

Minimum approvals không tự bảo đảm một nhóm chuyên môn cụ thể đã review. Nếu cần reviewer từ team security hoặc platform, kết hợp default reviewers, reviewer groups hoặc CODEOWNERS workflow.

### 9.3. Minimum successful builds

Yêu cầu số lượng build thành công tối thiểu trước khi merge.

Ví dụ:

~~~text
Minimum successful builds: 2

Build statuses on PR:
  unit-tests: SUCCESSFUL
  integration-tests: SUCCESSFUL
  security-scan: FAILED

Nếu chỉ kiểm tra số lượng successful builds:
  2 builds thành công có thể đáp ứng điều kiện số lượng.

Nếu policy bắt buộc security-scan phải pass:
  cần Required builds hoặc merge check riêng theo build key.
~~~

Điểm quan trọng: **Minimum successful builds** kiểm tra số lượng build thành công; nó không nhất thiết xác định đúng build job nào cần pass. Khi cần ràng buộc job cụ thể, dùng Required builds.

### 9.4. No Changes requested

Chặn merge nếu reviewer đã đánh dấu PR là **Changes requested**.

Trong các phiên bản cũ, nhãn trạng thái này được gọi là **Needs work**. Bitbucket 8.10 đổi tên thành **Changes requested**.

Không nhầm trạng thái này với một comment bình thường. Đây là trạng thái review có thể làm merge check fail.

### 9.5. No incomplete tasks

Yêu cầu tất cả PR tasks được resolve trước khi merge.

Dùng tasks cho các việc cần sửa hoặc xác nhận trong review: xử lý lỗi, bổ sung test, cập nhật tài liệu, xác minh migration hoặc kiểm tra quyền/secret.

Không đánh dấu task complete chỉ để merge PR. Reviewer phải xác nhận nội dung đã được xử lý.

### 9.6. Default reviewers kết hợp approvals

Atlassian nêu rõ nếu cấu hình cả default reviewers và minimum approvals, **cả hai điều kiện đều cần đạt**.

Ví dụ:

~~~text
Default reviewers:
  platform-reviewers

Minimum approvals:
  2

PR:
  reviewer-a (default reviewer) = Approved
  reviewer-b = Approved
  reviewer-c = Unapproved

Nếu default reviewers chỉ gồm reviewer-a:
  default reviewer requirement = PASS
  minimum approvals = PASS
~~~

Nếu một default reviewer chưa approve, PR có thể vẫn không đạt dù số approvals tối thiểu đã đủ.

## 10. Required builds: bắt buộc build cụ thể

### 10.1. Khác gì Minimum successful builds?

| Minimum successful builds | Required builds |
| --- | --- |
| Yêu cầu số lượng build thành công | Yêu cầu build key cụ thể thành công |
| Có thể đủ khi có số build pass, không xác định job nào | Chỉ định build jobs cần pass |
| Phù hợp yêu cầu CI cơ bản | Phù hợp critical branches và pipeline nhiều job |
| Cần build statuses từ CI | Cần build statuses và key đúng với tích hợp |

Ví dụ:

~~~text
Required builds for main:
  CORE-UNIT
  CORE-INTEGRATION
  SECURITY-SCAN

Merge allowed only if all required build keys pass.
~~~

Không dùng một build job tổng hợp không có kiểm soát để thay thế các checks chuyên biệt nếu policy yêu cầu từng loại kiểm thử.

### 10.2. Điều kiện sử dụng theo tài liệu Atlassian

Required builds merge check:

- Có trong Bitbucket Data Center với license phù hợp.
- Tài liệu yêu cầu Bamboo 7.1+ hoặc Bitbucket Server Integration Plugin 2.0.0+ cho tích hợp CI được mô tả.
- CI phải publish build status lên commit phù hợp.
- Build key phải trùng với key mà Required builds cấu hình.

Tài liệu có ví dụ build key cho Bamboo và Jenkins. Với Jenkins hoặc CI khác, kiểm tra plugin/tích hợp đang dùng và cách nó publish build status; không suy luận rằng cài CI là Bitbucket tự nhận build.

### 10.3. Cấu hình Required builds

Theo UI tài liệu:

1. Mở repository.
2. Chọn **Repository settings**.
3. Chọn **Required builds** hoặc mục tương ứng trong Pull requests tùy phiên bản.
4. Chọn **Add required builds**.
5. Nhập build keys cần pass.
6. Chọn branch/ref matcher hoặc target branches.
7. Cấu hình exemption nếu workflow có lý do.
8. Lưu và tạo PR thử.
9. Xác minh build status được nhận trên commit.
10. Kiểm tra merge bị từ chối khi thiếu build bắt buộc.

Required builds có thể được định nghĩa theo target branch/pattern. Không dùng tên job hiển thị trên CI nếu build key mà Bitbucket nhận được khác.

## 11. Code Insights merge checks

### 11.1. Code Insights cung cấp báo cáo cho commit

CI hoặc công cụ phân tích có thể gửi Code Insights report và annotations về commit. Ví dụ loại report: unit test summary, security scan, dependency vulnerability scan, code quality/lint, coverage và license/compliance scan.

Merge check có thể yêu cầu một report key cụ thể phải tồn tại, report phải có trạng thái yêu cầu hoặc annotation không vượt severity cho phép.

### 11.2. Annotation chỉ chặn khi nằm trên diff

Atlassian lưu ý annotations chỉ chặn merge khi annotation nằm **trên phần diff của PR**. Annotation ở vị trí khác của file đã thay đổi hoặc ở file không thay đổi có thể không chặn merge theo rule này.

Khi cấu hình Code Insights merge check:

1. Xác định report key chính xác.
2. Chọn trạng thái report cần thiết.
3. Chọn mức độ annotation cần chặn.
4. Tạo PR có annotation trên dòng thay đổi để test.
5. Tạo PR có annotation ngoài diff để kiểm tra khác biệt.
6. Ghi nhận behavior theo version.

### 11.3. Cấu hình ở project/repository

Project admin có thể cấu hình Code Insights merge checks tại **Project settings → Code Insights**. Repository admin có thể cấu hình ở **Repository settings → Code Insights**.

Khi dùng chung report keys giữa nhiều repos, cần chuẩn hóa naming và đảm bảo CI integration gửi report cho đúng repository/commit.

## 12. Custom merge checks

### 12.1. Marketplace merge check

System admin có thể cài merge check từ Atlassian Marketplace. Sau khi cài, project/repository admin có thể bật hoặc tắt check theo phạm vi hỗ trợ.

Quy trình:

1. System admin xem xét app/plugin, quyền và khả năng tương thích version.
2. Cài đặt plugin theo quy trình change management.
3. Mở Project settings → Merge checks.
4. Chọn Add merge check.
5. Tìm và cài merge check cần dùng.
6. Enable ở project hoặc repository.
7. Tạo PR thử đạt và không đạt điều kiện.
8. Kiểm tra behavior sau upgrade.

Không cài plugin merge check trực tiếp vào production mà chưa xác minh tương thích với phiên bản Bitbucket Data Center và các plugin khác.

### 12.2. Tự phát triển merge check plugin

Bitbucket Data Center cho phép phát triển custom merge check plugin thông qua API/plugin framework.

Một custom merge check có thể kiểm tra ticket liên quan, commit message, file nhạy cảm, security scan report, người chịu trách nhiệm hoặc policy riêng theo repository/team.

Developer plugin cần hiểu `RepositoryMergeCheck`, lifecycle hook, hiệu năng và lỗi khi merge. Merge check chạy trên đường merge PR; không dùng nó để thay thế mọi kiểm tra Git push ở branch permission.

## 13. Kế thừa merge checks từ project và override repository

### 13.1. Hành vi mặc định

Merge check settings ở project được **inherit bởi repositories** theo mặc định.

Repository admin có thể để check Inherited từ project, override bằng cách Enable hoặc override bằng cách Disable.

Khi project admin thay đổi merge check, chỉ repository đang inherit thay đổi theo. Repository có override riêng không tự cập nhật.

Ví dụ:

~~~text
Project CORE:
  Minimum approvals = 2

Repo orders-api:
  Inherited = 2

Repo payments-api:
  Override = 1

Repo ledger-service:
  Inherited = 2

Project admin đổi CORE minimum approvals = 3

Kết quả:
  orders-api = 3
  payments-api = 1 (vẫn giữ override)
  ledger-service = 3
~~~

### 13.2. Kiểm tra trạng thái Inherited

Trên repository:

1. Mở **Repository settings → Merge checks**.
2. Xem trạng thái từng check.
3. Nếu đang override, kiểm tra owner và lý do.
4. Nếu muốn theo project, chọn **More actions → Inherit from project**.
5. Kiểm tra giá trị sau khi inherit.
6. Lưu evidence.

Không giả định project đã bật check nghĩa là mọi repo đều dùng cùng giá trị.

### 13.3. Khóa repository-level customization từ 8.10

Từ Bitbucket Data Center 8.10, project admin có thể ngăn repository admin tùy chỉnh một merge check:

1. Mở **Project settings → Merge checks**.
2. Chọn More actions của merge check.
3. Chọn Enable/Disable theo baseline.
4. Chọn **Don't allow** để ngăn repository-level customization.

Khi bật restriction, custom settings đã lưu tại repository cho merge check đó bị xóa và repository inherit cấu hình project.

**Cảnh báo thay đổi:** Đây không chỉ là khóa thao tác tương lai. Cấu hình override cũ có thể bị xóa khi áp dụng. Trước khi bật, export/inventory repo-level settings, xác định repository có exception hợp lệ, thông báo team owner, chuyển ngoại lệ thành policy/project tách riêng nếu cần, xin approval, thử trên sandbox và kiểm tra PR đang mở.

### 13.4. Phân biệt lock merge checks và branch settings

Bitbucket 8.10 cũng bổ sung controls cho hooks, merge strategies và branch settings để chuẩn hóa cấu hình project.

Không coi **Don't allow** là cơ chế khóa mọi loại branch permission. Cần xác định chính xác loại setting trong UI:

| Setting | Cơ chế |
| --- | --- |
| Merge checks | Inherit/override; có thể khóa repo customization từ 8.10 |
| Branching model/project branch settings | Có cơ chế inherit/custom và restriction theo version |
| Branch permissions | Rules ở project và repository; repository rules bổ sung project rules |
| Merge strategies | Project settings có thể được inherit/override; 8.10 bổ sung khóa customization |
| Hooks | Project/repository configuration; có stricter controls từ 8.10 |

## 14. Merge queues từ Bitbucket Data Center 10.2

### 14.1. Merge queue giải quyết vấn đề gì?

Khi nhiều PR cùng merge vào main, mỗi PR có thể pass CI trên trạng thái source/target mà chưa bao gồm PR khác vừa merge. Hai PR đều xanh riêng lẻ nhưng khi ghép lại có thể tạo lỗi tích hợp.

Merge queue giúp kiểm tra **merge result commit** trước khi cập nhật target branch.

~~~mermaid
flowchart TD
    A["PR được review và sẵn sàng"] --> B["Add to merge queue"]
    B --> C["Bitbucket tạo merge result commit"]
    C --> D["Required builds và checks chạy"]
    D --> E{"Tất cả checks pass?"}
    E -->|Có| F["Cập nhật target branch và merge PR"]
    E -->|Không| G["PR rời queue, không merge"]
~~~

### 14.2. Merge result commit

Merge result commit là commit tạm biểu diễn kết quả kết hợp PR với trạng thái mới nhất của target branch và có thể gồm các PR đứng trước trong queue. CI cần chạy trên commit này để kiểm tra đúng nội dung dự kiến sẽ vào main.

### 14.3. Cấu hình merge queue

Có thể cấu hình ở project và repository:

1. Project settings → Pull requests → Merge queue.
2. Add merge queue setting.
3. Chọn target branch: Any branch, Default branch, Branch name hoặc Branch pattern.
4. Đặt merge timeout.
5. Đặt số lượng concurrent builds.
6. Xác định repo inherit hay override.
7. Cấu hình required builds cho PR/merge queue execution types.
8. Kiểm tra quyền bypass và quy trình khẩn cấp.

### 14.4. Required build execution types

Tài liệu merge queues mô tả các lựa chọn:

| Execution type | Yêu cầu |
| --- | --- |
| Pull request and merge queue | Build pass trên commit PR mới nhất và merge result commit |
| Pull request | Chỉ yêu cầu build pass trên commit PR mới nhất |
| Merge queue | Yêu cầu build pass trên merge result commit |

Khi dùng merge queue cho main/production, cần cân nhắc kiểm tra merge result commit để xác nhận các thay đổi ghép chung không làm hỏng target branch.

### 14.5. Bypass và vận hành

Merge queue có thể cho repository admin bypass tùy cấu hình. System admin có thể đặt `mergequeue.bypass=false` trong `bitbucket.properties` để tắt khả năng bypass theo tài liệu.

Không xem bypass là phương án xử lý CI lỗi mặc định. Nếu có emergency exception, phải ghi incident/ticket, người phê duyệt, commit và kiểm tra hậu merge.

## 15. Version matrix: tính năng và thay đổi đáng chú ý

| Phiên bản | Thay đổi | Ý nghĩa cho quản trị |
| --- | --- | --- |
| Trước 8.10 | Merge check project có thể bị repository override; label Needs work | Kiểm tra repo-level overrides và tên trạng thái cũ |
| **8.10** | Restrict repository-level customization cho merge checks; stricter controls cho hooks, merge strategies và branch settings; Needs work đổi thành Changes requested | Lập inventory trước khi khóa override; cập nhật runbook/UI labels |
| **9.4** | Thêm Prevent branch creation permission | Có thể hạn chế tạo branch mới theo pattern/branching model |
| **10.2** | Giới thiệu merge queues; 10.2 là LTS release | Kiểm tra merge result commit và required-build execution types |
| **11.0** | Tài liệu hiện hành tại 15/12/2026 | Dùng docs 11.0 khi xác minh UI/API mới |

### 15.1. Trước 8.10: kiểm tra override thủ công

Nếu instance đang ở phiên bản trước 8.10:

- Repository admin có thể override merge check ở cấp repository.
- Project admin không có cơ chế Don't allow như phiên bản mới.
- Khi đổi project-level check, repo đã override vẫn giữ cấu hình riêng.
- Reviewer status có thể hiển thị nhãn Needs work.

Không copy hướng dẫn UI của 11.0 sang instance cũ mà không đối chiếu menu.

### 15.2. 8.10: chuẩn hóa và tác động dữ liệu

Khi nâng cấp lên 8.10+:

- Có thêm stricter controls cho merge checks, merge strategies, hooks và branch settings.
- Project admin có thể chọn Don't allow cho merge check.
- Repository custom settings của check bị khóa có thể bị xóa và trở thành inherited.
- Needs work được đổi thành Changes requested.

Nên tạo báo cáo before/after cho từng repository và không bật khóa toàn project trong một lần nếu chưa review exceptions.

### 15.3. 9.4: branch creation restriction

Khi dùng 9.4+:

- Có restriction riêng Prevent branch creation.
- Có thể bảo vệ branch pattern như `release/**`.
- Có thể áp dụng theo branch type/branching model.
- Các instance cũ hơn không có restriction riêng này theo release notes.

Nếu cần feature này, xác định version support và kế hoạch nâng cấp trước khi thiết kế workflow.

### 15.4. 10.2+: merge queues

Merge queue hỗ trợ PR traffic lớn, giúp test trạng thái thực sự được merge. Required builds cần cấu hình đúng execution type. Chỉ dùng queue khi CI có khả năng xử lý concurrency và build result commit.

### 15.5. Version docs và support lifecycle

Tài liệu của một version vẫn có thể truy cập sau khi version đó hết support. Trước khi áp dụng policy:

1. Kiểm tra version/build number của instance.
2. Kiểm tra Atlassian end-of-support policy.
3. Kiểm tra license và plugin compatibility.
4. Đối chiếu feature boundary.
5. Chạy thử trên staging/sandbox.
6. Lập kế hoạch upgrade nếu feature bắt buộc không có ở version hiện tại.

## 16. Thiết kế baseline theo mức độ quan trọng

### 16.1. Tier Critical

Ví dụ: payment, identity, production infrastructure, customer data.

| Control | Baseline gợi ý |
| --- | --- |
| main direct push | Prevent changes without a pull request |
| main history rewrite | Prevent rewriting history |
| main deletion | Prevent deletion |
| release branch | Protect delete/history rewrite |
| branch creation | Restrict release/hotfix branch creation từ 9.4+ |
| approvals | Ít nhất 2 reviewers theo policy |
| default reviewers | Code owner + service/platform owner |
| Changes requested | Bắt buộc không có status Changes requested |
| tasks | Không incomplete tasks |
| required builds | Unit, integration, security, policy checks |
| Code Insights | Report key và trạng thái bắt buộc |
| merge queue | Cân nhắc cho main có PR throughput cao |
| exceptions | Có expiry, owner, approval và audit |

### 16.2. Tier Standard

Ví dụ: service nội bộ, ứng dụng không xử lý dữ liệu trọng yếu.

| Control | Baseline gợi ý |
| --- | --- |
| main direct push | Prevent changes without a pull request |
| history rewrite | Chặn trên main |
| deletion | Chặn main |
| approvals | 1 hoặc theo risk |
| builds | Minimum successful builds hoặc Required builds theo CI |
| tasks | No incomplete tasks |
| reviewer | Ít nhất một reviewer phù hợp |
| exceptions | Team owner phê duyệt |

### 16.3. Sandbox/Lab

- Cho phép branch linh hoạt theo nhu cầu thử nghiệm.
- Không đưa production secrets vào sandbox.
- Không dùng sandbox làm nguồn phát hành production.
- Có owner và thời hạn dọn repository.
- Không để sandbox group có quyền ghi vào project critical.

## 17. Quy trình cấu hình end-to-end

### 17.1. Giai đoạn 1 — Inventory

Lập danh sách Bitbucket Data Center version/build, projects và repositories, default branch của từng repo, project/repository permissions, project/repository branch permissions, branch patterns và branching model, exemptions, project/repository merge checks, inherited/override state, default reviewers, CI build keys và integration, Code Insights report keys, required builds và merge queue settings nếu version hỗ trợ.

### 17.2. Giai đoạn 2 — Desired state

Ví dụ desired state cho project CORE:

~~~yaml
# Example policy for documentation/audit only.
# Not a Bitbucket Data Center configuration file.
project: CORE
version_baseline: "2026-12"

branches:
  main:
    - prevent_changes_without_pull_request
    - prevent_rewriting_history
    - prevent_deletion
  release:
    pattern: "release/**"
    restrictions:
      - prevent_rewriting_history
      - prevent_deletion

merge_checks:
  all_reviewers_approve: false
  minimum_approvals: 2
  minimum_successful_builds: 0
  no_changes_requested: true
  no_incomplete_tasks: true
  required_builds:
    - CORE-UNIT
    - CORE-INTEGRATION
    - CORE-SECURITY

exceptions:
  approval_required: true
  owner_required: true
  expiry_days: 30
~~~

File này là **mô tả policy nội bộ**, không phải file YAML mà Bitbucket tự nạp. Muốn enforcement, admin phải cấu hình trong UI/API và xác minh thực tế.

### 17.3. Giai đoạn 3 — Thử trên sandbox

1. Tạo project/repo thử nghiệm.
2. Tạo groups có quyền khác nhau.
3. Thử branch name, branch pattern và branch type.
4. Thử direct push vào branch được bảo vệ.
5. Thử force push và delete trên nhánh sandbox.
6. Thử tạo branch mới khi có/không có Prevent branch creation.
7. Tạo PR chưa đủ approvals.
8. Tạo PR có Changes requested.
9. Tạo PR có incomplete task.
10. Tạo PR thiếu build status.
11. Thử Required builds với build key đúng/sai.
12. Kiểm tra Code Insights report và annotation trên diff.
13. Nếu có merge queue, thử merge result commit và fail path.

### 17.4. Giai đoạn 4 — Rollout có kiểm soát

- Chọn một project ít rủi ro làm canary.
- Thông báo team owner và release manager.
- Áp dụng một nhóm restrictions/checks mỗi lần.
- Theo dõi Git push failures, blocked PR và CI integration.
- Sửa policy hoặc tài liệu khi có false positive.
- Mở rộng sang project khác sau khi kiểm chứng.
- Với Critical, yêu cầu Security/Platform sign-off.

### 17.5. Giai đoạn 5 — Audit định kỳ

| Chu kỳ | Việc cần làm |
| --- | --- |
| Hàng tuần | Xem PR bị block, merge exceptions và build status |
| Hàng tháng | Rà soát branch permissions, exemptions, stale branches |
| Hàng quý | Rà soát project/repo merge check inheritance và required builds |
| Trước upgrade | So sánh feature/version, plugin, branch settings và API |
| Sau incident | Kiểm tra bypass, force push, branch deletion và audit log |

## 18. REST API phục vụ inventory và kiểm tra

### 18.1. Khi nào dùng REST API?

Với nhiều project/repositories, UI thủ công dễ bỏ sót. REST API Bitbucket Data Center 11.0 hỗ trợ đọc branch restrictions, required builds, build statuses và Code Insights.

Dùng API để kiểm kê project restrictions, repository restrictions, required builds, build status trên commit, Code Insights reports/annotations và PR mergeability.

**Bắt đầu bằng GET/read-only.** Không dùng API automation ghi/xóa restrictions trong bài thực hành.

### 18.2. Đọc project branch restrictions

Mẫu endpoint:

~~~http
GET https://bitbucket.example.internal/rest/branch-permissions/latest/projects/CORE/restrictions
Accept: application/json
~~~

Tài liệu API yêu cầu **PROJECT_ADMIN hoặc quyền global cao hơn** để tìm restrictions của project.

### 18.3. Đọc repository branch restrictions

~~~http
GET https://bitbucket.example.internal/rest/branch-permissions/latest/projects/CORE/repos/orders-api/restrictions
Accept: application/json
~~~

Tài liệu API yêu cầu **REPO_ADMIN hoặc cao hơn** cho các resource restriction của repository.

### 18.4. Đọc required builds

~~~http
GET https://bitbucket.example.internal/rest/required-builds/latest/projects/CORE/repos/orders-api/conditions
Accept: application/json
~~~

Tài liệu 11.0 mô tả endpoint này trả danh sách required-build conditions; quyền đọc được yêu cầu theo resource là REPO_READ. Kết quả có thể phân trang qua start và limit.

### 18.5. Đọc build status của commit

~~~http
GET https://bitbucket.example.internal/rest/api/latest/projects/CORE/repos/orders-api/commits/<commitId>/builds
Accept: application/json
~~~

Kiểm tra build key, state (SUCCESSFUL, FAILED, INPROGRESS, CANCELLED hoặc UNKNOWN), URL kết quả CI và build parent key nếu dùng required builds.

Build status phải gắn với commit/ref đúng. Nếu CI báo pass cho commit cũ trong khi PR đã có commit mới, required check vẫn có thể fail.

### 18.6. Kiểm tra PR có thể merge hay không

~~~http
GET https://bitbucket.example.internal/rest/api/latest/projects/CORE/repos/orders-api/pull-requests/123/merge
Accept: application/json
~~~

Endpoint kiểm tra mergeability có thể cho biết PR không merge được do conflict hoặc merge checks đã veto merge. Tài liệu yêu cầu REPO_READ đối với repository target.

Không dùng endpoint này để thay thế UI testing; nó là bằng chứng bổ sung để audit.

### 18.7. Lưu ý authentication và API version

- Dùng HTTPS.
- Dùng account/service identity có đúng quyền cần thiết.
- Không ghi access token trong script/repository/log.
- Kiểm tra endpoint theo phiên bản instance, không chỉ theo docs latest.
- Xử lý 401, 403, 404 và rate limiting.
- Đọc pagination hết các trang.
- Không chạy POST/PUT/DELETE khi mục tiêu chỉ là inventory.
- Không giả định endpoint có cùng scope/permission trên tất cả major versions.

## 19. RACI và trách nhiệm vận hành

Quy ước: **R** = thực hiện, **A** = chịu trách nhiệm cuối, **C** = tham vấn, **I** = được thông báo.

| Công việc | System admin | Project admin | Repository admin | Security | CI/Platform |
| --- | --- | --- | --- | --- | --- |
| Ban hành baseline branch policy | A | R | C | A/C | C |
| Tạo project branch permissions | I | A/R | C | C | C |
| Tạo repo-specific branch restriction | I | C | A/R | C | C |
| Cấu hình project merge checks | I | A/R | C | C | C |
| Cấu hình repo override | I | C | A/R | C | C |
| Cài Marketplace/custom merge check | A/R | C | I | C | C |
| Publish build status | I | I | C | C | A/R |
| Cấu hình required builds | I | C | A/R | C | R |
| Cấu hình merge queue | C | A/R | R | C | R |
| Phê duyệt exception | I | A | R | A/C | C |
| Audit restrictions/checks | C | A/R | R | C | R |
| Rollback policy incident | A/C | R | R | C | R |

Tổ chức cần chọn rõ người phê duyệt cuối cho từng loại policy. RACI là mô hình quản trị, không tự tạo quyền trong Bitbucket.

## 20. Tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Developer push main bị từ chối | Prevent changes without a PR đang áp dụng | Mở PR theo workflow |
| Developer không tạo được release branch | Prevent branch creation hoặc project/repo permissions | Kiểm tra version, matcher và exemptions |
| Repo admin không xóa được project restriction | Branch permission được đặt ở cấp project | Yêu cầu Project Admin xem xét |
| Repo-specific rule không thay project rule | Repository rule là additional restriction | Kiểm tra toàn bộ project + repo rules |
| Force push bị từ chối | Prevent rewriting history | Dùng PR và quy trình sửa lỗi hợp lệ |
| Xóa tag bị từ chối | Prevent deletion matcher bao gồm tag | Kiểm tra pattern có match refs/tags |
| PR không merge dù đủ 2 approvals | Default reviewer chưa approve hoặc check khác fail | Xem từng merge check |
| PR bị chặn do Changes requested | Reviewer đã chọn status Changes requested | Xử lý review feedback rồi cập nhật trạng thái |
| PR bị chặn do task | Có incomplete task | Hoàn tất task thực tế |
| CI xanh nhưng required build fail | Sai build key, commit hoặc build parent key | Kiểm tra build integration/status |
| Minimum builds pass nhưng security job fail | Check chỉ đếm số builds thành công | Dùng Required builds cho job cụ thể |
| Code Insights check không chặn annotation | Annotation nằm ngoài diff | Kiểm tra vị trí annotation trên PR diff |
| Project admin đổi check nhưng repo không đổi | Repo đang override | Chuyển về Inherit hoặc xử lý exception |
| Sau khi chọn Don't allow, repo setting thay đổi | Repository override bị xóa và chuyển inherit | Khôi phục theo approval nếu cần; kiểm tra change log |
| Instance 8.9 không thấy Don't allow | Feature restriction được bổ sung ở 8.10 | Kiểm tra version/upgrade path |
| Không thấy Prevent branch creation | Instance cũ hơn 9.4 | Xác minh version; lập kế hoạch nâng cấp nếu cần |
| Merge queue không merge dù PR pass | Merge result commit build fail hoặc queue conflict/timeout | Kiểm tra build trên merge result commit |
| Merge queue bypass ngoài ý muốn | Bypass được phép cho repository admin | Đánh giá mergequeue.bypass và policy |
| API trả 403 | User thiếu PROJECT_ADMIN/REPO_ADMIN hoặc scope | Cấp đúng role hoặc report Unknown |
| API inventory thiếu rule | Chưa xử lý pagination hoặc sai endpoint | Đọc tất cả trang và kiểm tra resource path |
| Branch pattern bảo vệ cả tag ngoài ý muốn | Pattern match refs branch và tag | Thu hẹp pattern, kiểm tra sandbox |
| Pipeline không publish build status | CI integration/plugin/token lỗi | Kiểm tra integration và commit association |

## 21. Bài thực hành A — Thiết kế branch permissions cho project

**Chỉ làm trên giấy hoặc sandbox được cấp phép.**

### Bối cảnh

~~~text
Project: CORE
Repositories:
  orders-api
  payments-api
  customer-profile

Groups:
  core-dev
  core-reviewers
  release-managers
  platform-admins

Branches:
  main
  feature/*
  release/*
  hotfix/*
~~~

### Nhiệm vụ

1. Xác định branch nào cho developer direct push.
2. Chọn branch permissions cho main.
3. Chọn restriction cho release branches.
4. Có cần Prevent branch creation không? Phiên bản nào hỗ trợ?
5. Chọn exemption cho release managers nếu workflow yêu cầu.
6. Giải thích vì sao repo-level rule không xóa project-level rule.
7. Viết test matrix cho push, force push, delete và branch creation.
8. Nêu ai phê duyệt exception.
9. Đề xuất lịch rà soát exemptions.
10. Viết runbook khi developer bị chặn push nhầm.

### Gợi ý

| Branch | Restriction gợi ý |
| --- | --- |
| main | Prevent changes without a pull request; Prevent rewriting history; Prevent deletion |
| release/** | Prevent rewriting history; Prevent deletion; Prevent branch creation theo policy/version |
| hotfix/** | Hạn chế tạo nhánh; giới hạn người push/merge |
| feature/** | Cho developer có Write push theo project/repo policy |

**Tiêu chí đạt:** Phân biệt được quyền ghi repository và restriction branch; không dùng Prevent all changes khi mục tiêu là bắt buộc PR.

## 22. Bài thực hành B — Thiết kế merge checks theo version

### Bối cảnh

Tổ chức đang nâng cấp Bitbucket Data Center:

~~~text
Current: Bitbucket Data Center 8.9
Target: Bitbucket Data Center 11.0

Project: PAYMENTS
Repositories:
  payments-api
  settlement-worker
  ledger-service

Current:
  project minimum approvals = 1
  payments-api override = 0
  settlement-worker override = 1
  ledger-service inherited = 1
  CI builds = unit, integration, security
~~~

### Nhiệm vụ

1. Giải thích sự khác biệt về merge-check customization giữa 8.9 và 11.0.
2. Liệt kê dữ liệu phải kiểm kê trước khi chọn Don't allow.
3. Xác định repository nào đang override.
4. Thiết kế baseline 2 approvals cho project.
5. Chọn Required builds cho unit/integration/security.
6. Giải thích khác biệt giữa Minimum successful builds và Required builds.
7. Nêu tác động đổi nhãn Needs work sang Changes requested.
8. Thiết kế kế hoạch canary trước khi khóa repository overrides.
9. Nếu sau khi khóa, repo cần exception, đề xuất cách quản trị.
10. Nêu evidence sau upgrade.

### Bảng mẫu

| Repository | Before | After target | Hành động |
| --- | --- | --- | --- |
| payments-api | Override 0 | Inherit 2 | Review exception trước khi khóa |
| settlement-worker | Override 1 | Inherit 2 | Xác minh owner |
| ledger-service | Inherited 1 | Inherit 2 | Dự kiến tự cập nhật |

**Tiêu chí đạt:** Không bật Don't allow trước khi inventory các overrides; hiểu cấu hình repository cũ có thể bị xóa.

## 23. Bài thực hành C — Required builds và merge queue

### Bối cảnh

~~~text
Bitbucket Data Center: 10.2+
Project: PLATFORM
Target branch: main
PR volume: 40 PR/ngày

Builds:
  PLATFORM-UNIT
  PLATFORM-INTEGRATION
  PLATFORM-SECURITY
~~~

### Nhiệm vụ

1. Thiết kế branch permission để main chỉ nhận thay đổi qua PR.
2. Thiết kế approvals và no incomplete tasks.
3. Cấu hình Required builds cho ba build keys.
4. Thiết kế merge queue cho main.
5. Chọn execution type Pull request and merge queue.
6. Giải thích merge result commit.
7. Đề xuất concurrency/timeout phù hợp.
8. Kiểm tra behavior khi một build fail.
9. Xác định ai được bypass và cách audit.
10. Viết runbook khi queue bị kẹt.

### Gợi ý

- Branch permission: Prevent changes without a pull request, Prevent rewriting history và Prevent deletion trên main.
- Merge checks: minimum approvals, no Changes requested, no incomplete tasks.
- Required builds: từng build key cần thiết.
- Merge queue: validate merge result commit trước khi update main.
- Bypass: chỉ cho emergency process có approval và audit.

**Tiêu chí đạt:** Không nhầm build status của source commit với build status của merge result commit.

## 24. Câu hỏi tự kiểm tra

1. Branch permissions kiểm soát thao tác nào?
2. Merge checks kiểm soát thao tác nào?
3. Vì sao cần cả branch permissions và merge checks?
4. Branch permission được kiểm tra trước hay sau project/repository permissions?
5. Project branch permissions áp dụng cho phạm vi nào?
6. Repository branch permissions có thay thế project rules không?
7. Có những cách nào chọn branch matcher?
8. `*` và `**` khác nhau ra sao?
9. Branch permission patterns có thể match tag refs không?
10. Prevent changes without a pull request làm gì?
11. Prevent rewriting history ngăn loại thao tác nào?
12. Prevent deletion bảo vệ những refs nào?
13. Restriction nào được giới thiệu trong Bitbucket 9.4 để chặn tạo branch?
14. Vì sao không được giả định branch permissions trước 9.4 chặn branch creation?
15. Default merge checks gồm những gì?
16. All reviewers approve khác minimum approvals thế nào?
17. Vì sao default reviewers và minimum approvals có thể cần đồng thời?
18. No Changes requested chặn PR khi nào?
19. No incomplete tasks kiểm tra gì?
20. Minimum successful builds khác Required builds thế nào?
21. Required builds cần CI publish thông tin gì?
22. Code Insights merge check có thể kiểm tra report và annotation nào?
23. Vì sao annotation ngoài diff có thể không chặn merge?
24. Project merge check có được repository override không?
25. Từ phiên bản nào project admin có thể chọn Don't allow repository-level merge check customization?
26. Khi chọn Don't allow, repository override cũ có thể ra sao?
27. Phiên bản nào đổi Needs work thành Changes requested?
28. Merge queues được giới thiệu trong phiên bản nào?
29. Merge result commit là gì?
30. Required builds execution type Pull request and merge queue kiểm tra những commit nào?
31. Ai có quyền cấu hình branch permission cấp project?
32. Ai có quyền cấu hình branch permission cấp repository?
33. REST endpoint nào đọc project branch restrictions?
34. REST endpoint nào đọc required builds conditions?
35. Nếu API trả 403, có được kết luận không có branch rules không?
36. Vì sao phải test trên sandbox trước khi khóa merge checks?
37. Khi nào nên tạo exemption cho access key?
38. Làm thế nào xử lý emergency bypass?
39. Vì sao version docs không đồng nghĩa phiên bản đó còn được support?
40. Những evidence nào cần lưu sau thay đổi?

### Gợi ý đáp án trọng tâm

- **Câu 1:** Push, delete, history rewrite, branch creation theo restriction và matcher.
- **Câu 2:** Điều kiện merge PR.
- **Câu 3:** Một lớp chặn direct ref updates; một lớp kiểm tra chất lượng PR.
- **Câu 4:** Sau project/repository permissions.
- **Câu 6:** Không; repository rules bổ sung project rules.
- **Câu 8:** `*` không vượt path separator; `**` có thể match nhiều path segments.
- **Câu 9:** Có.
- **Câu 13:** Prevent branch creation.
- **Câu 14:** Feature được thêm ở 9.4.
- **Câu 16:** All reviewers yêu cầu mọi reviewer approve; minimum approvals chỉ yêu cầu số lượng tối thiểu.
- **Câu 20:** Một check đếm số builds thành công; Required builds chỉ định build key cụ thể.
- **Câu 25:** 8.10.
- **Câu 26:** Có thể bị xóa và repository inherit project setting.
- **Câu 27:** 8.10.
- **Câu 28:** 10.2.
- **Câu 29:** Commit tạm đại diện nội dung PR ghép với trạng thái target branch mới nhất.
- **Câu 30:** Commit PR mới nhất và merge result commit.
- **Câu 31:** Project Admin.
- **Câu 32:** Repository Admin.
- **Câu 35:** Không; có thể thiếu quyền hoặc sai endpoint.
- **Câu 39:** Phải kiểm tra end-of-support policy.
- **Câu 40:** Version/build, desired/actual state, approvals, exemptions, test PR, build statuses và change ticket.

## 25. Checklist trước khi đưa policy vào production

- [ ] Đã xác định chính xác Bitbucket Data Center version/build.
- [ ] Đã phân biệt global/project/repository permissions.
- [ ] Đã kiểm kê project branch permissions và repository branch permissions.
- [ ] Đã kiểm tra branch matcher theo tên, pattern hoặc branching model.
- [ ] Đã kiểm tra pattern có match tags ngoài dự kiến không.
- [ ] Đã bảo vệ main khỏi direct push nếu workflow yêu cầu PR.
- [ ] Đã bảo vệ main khỏi history rewrite và deletion.
- [ ] Đã đánh giá Prevent branch creation theo version.
- [ ] Exemptions có owner, lý do, scope và ngày rà soát.
- [ ] Đã phân biệt branch permissions với merge checks.
- [ ] Đã chọn default merge checks phù hợp risk.
- [ ] Đã cấu hình minimum approvals/all reviewers/default reviewers đúng nhu cầu.
- [ ] Đã bật no Changes requested và no incomplete tasks khi policy yêu cầu.
- [ ] Đã phân biệt Minimum successful builds với Required builds.
- [ ] CI publish build status trên commit/ref đúng.
- [ ] Required build keys khớp tích hợp CI.
- [ ] Code Insights report key/status/annotation được kiểm tra.
- [ ] Marketplace/custom merge check tương thích version.
- [ ] Đã inventory project/repository merge-check inheritance.
- [ ] Đã review repo overrides trước khi bật Don't allow.
- [ ] Đã hiểu thay đổi nhãn Needs work/Changes requested từ 8.10.
- [ ] Nếu dùng merge queue 10.2+, đã test merge result commit.
- [ ] Bypass được kiểm soát và có audit.
- [ ] REST API audit dùng đúng quyền, pagination và endpoint.
- [ ] Có sandbox/canary, approval, change window và rollback.
- [ ] Có lịch rà soát branch rules, exemptions và merge checks.

## Tài liệu Atlassian chính thức

- [Bitbucket Data Center 10.5 — Using branch permissions](https://confluence.atlassian.com/bitbucketserver105/using-branch-permissions-1904480508.html): branch permissions, project/repository scope, restriction types và exemptions.
- [Bitbucket Data Center — Branch permission patterns](https://confluence.atlassian.com/bitbucketserver076/branch-permission-patterns-1026534831.html): cú pháp ?, * và **, refs và tag matching.
- [Bitbucket Data Center 9.4 — Release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-9-4-release-notes-1455890554.html): giới thiệu Prevent branch creation.
- [Bitbucket Data Center 11.0 — Checks for merging pull requests](https://confluence.atlassian.com/bitbucketserver/checks-for-merging-pull-requests-776640039.html): default merge checks, project inheritance, repository overrides, Code Insights và Required builds.
- [Bitbucket Data Center 8.10 — Release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-and-server-8-10-release-notes-1188781991.html): stricter settings, rename Needs work thành Changes requested.
- [Bitbucket Data Center 10.2 — Release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-10-2-release-notes-1738146526.html): merge queues và tính năng LTS.
- [Bitbucket Data Center 10.4 — Manage pull requests with merge queues](https://confluence.atlassian.com/bitbucketserver104/manage-pull-requests-with-merge-queues-1822591199.html): merge result commit, project/repository queue settings, required-build execution types.
- [Bitbucket Data Center — Enhancements to your code review workflow](https://confluence.atlassian.com/bitbucketserver/enhancements-to-your-code-review-workflow-1014275076.html): lịch sử tính năng PR theo version.
- [Atlassian Developer — Repository Hooks and Merge Checks Guide](https://developer.atlassian.com/server/bitbucket/how-tos/hooks-merge-checks-guide/): custom merge check plugin.
- [Bitbucket Data Center REST API 11.0 — Project](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-project/): project branch restrictions và project permissions.
- [Bitbucket Data Center REST API 11.0 — Repository](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-repository/): repository branch restrictions và repository settings.
- [Bitbucket Data Center REST API 11.0 — Builds and Deployments](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-builds-and-deployments/): build status, Code Insights và Required builds endpoints.
- [Bitbucket Data Center REST API 11.0 — Pull Requests](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-pull-requests/): kiểm tra PR mergeability và merge operations.
- [Bitbucket Data Center — Release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-release-notes-872139866.html): phiên bản hiện hành và lịch phát hành.

> **Ghi nhớ:** Branch permissions quyết định ai được cập nhật branch/ref; merge checks quyết định PR có đủ điều kiện merge hay không. Project rules cung cấp baseline cho nhiều repositories, repository rules bổ sung nhu cầu riêng. Khi đọc tài liệu theo version, chú ý ba mốc: **8.10** cho stricter configuration controls và đổi tên Changes requested, **9.4** cho Prevent branch creation, **10.2** cho merge queues. Luôn inventory trước khi khóa overrides, test bằng PR/Git operations trên sandbox và lưu evidence trước khi áp dụng production.
