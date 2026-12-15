# Áp dụng quy trình nhánh tính năng trong repository Bitbucket

Một nhóm phát triển không nên để mọi thành viên sửa trực tiếp nhánh đang dùng để tích hợp hoặc phát hành phần mềm. Thay vào đó, mỗi thay đổi được thực hiện trên **nhánh tính năng** (*feature branch*): lập trình viên tạo nhánh từ điểm xuất phát đã thống nhất, viết mã và kiểm thử, đẩy nhánh lên Bitbucket, mở **pull request (PR)**, nhận review và chỉ hợp nhất sau khi đáp ứng điều kiện của nhóm.

Bài học thuộc mô-đun **COLLABORATION_BITBUCKET**, nơi người học tổ chức cộng tác qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm. Các bước minh họa dành cho **Bitbucket Cloud** và một repository **Git**. Với Bitbucket Data Center, hãy đối chiếu menu, quyền và tính năng với phiên bản đang vận hành.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vòng đời của một feature branch từ nhánh gốc tới khi PR được merge.
2. Chọn nhánh xuất phát, đặt tên nhánh nhất quán và phân biệt nhánh cục bộ với nhánh trên remote.
3. Tạo, checkout, commit, push và cập nhật một nhánh tính năng bằng Git hoặc giao diện Bitbucket.
4. Mở PR đúng **source branch** và **destination branch**, xử lý góp ý review và kết quả kiểm thử.
5. Đồng bộ nhánh khi nhánh đích có commit mới, nhận biết xung đột và xử lý mà không làm mất lịch sử của người khác.
6. Áp dụng branch restrictions, merge checks và Pipelines ở mức phù hợp; kết thúc vòng đời nhánh sau khi merge.
7. Giải thích khi nào nên dùng **branch** và khi nào cần một **fork**.

## 2. Feature branch giải quyết vấn đề gì?

**Nhánh Git** là một tham chiếu tới commit có thể thay đổi khi tạo commit mới. Tạo feature branch giúp phân tách công việc đang phát triển khỏi nhánh tích hợp như `main`. Lập trình viên vẫn có thể thử nghiệm, commit và đẩy mã để đồng đội xem mà chưa làm thay đổi trạng thái `main`.

Ví dụ hai thành viên cùng làm repository `checkout-api`:

```mermaid
flowchart LR
    A["C0<br/>main ban đầu"]
    B["C1<br/>main cập nhật"]
    F1["F1<br/>feature/cart-validation"]
    F2["F2<br/>thêm kiểm thử"]
    PR["Pull request<br/>review + CI"]
    M["M<br/>main sau merge"]
    A --> B
    A --> F1
    F1 --> F2
    F2 --> PR
    B --> M
    PR --> M
```

Sơ đồ biểu diễn luồng thay đổi theo khái niệm. **Commit thực tế sau merge phụ thuộc chiến lược merge** mà nhóm chọn: merge commit, squash hoặc fast-forward. PR là đối tượng cộng tác trong Bitbucket, không phải một loại commit của Git.

### 2.1. Ba nơi cần phân biệt

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Local branch** | `feature/cart-validation` | Nhánh ở máy lập trình viên; có thể chứa commit chưa ai khác thấy. |
| **Remote branch** | `feature/cart-validation` trên Bitbucket | Nhánh được repository từ xa lưu sau khi push, giúp người khác fetch và mở PR. |
| **Remote-tracking reference** | `origin/feature/cart-validation` | Tham chiếu cục bộ do lần fetch gần nhất cập nhật; không phải một nhánh mà Git đang checkout trên máy chủ. |

`git commit` tạo lịch sử **cục bộ**; `git push` mới gửi các commit và cập nhật branch trên Bitbucket; `git fetch` cập nhật thông tin từ remote; `git switch` thay đổi nhánh **trên máy đang làm**. Mở nhánh trong trang Source của Bitbucket chỉ đổi phiên bản đang xem trên web, không tự chạy `git switch` ở máy cá nhân.

### 2.2. Nhánh tính năng khác fork

| Tiêu chí | Feature branch trong repository chung | Fork repository |
| --- | --- | --- |
| Nơi chứa thay đổi trên Bitbucket | Trong chính repository gốc. | Một repository riêng có quan hệ với repository gốc. |
| Quyền thường cần để push | Quyền Write trên repository chung và quyền nhánh tương ứng. | Quyền ghi trên repository fork; có thể không có Write trên repository gốc. |
| PR thông thường | Từ feature branch vào nhánh đích trong repository. | Từ một nhánh trong fork về repository gốc, nếu quan hệ fork và chính sách cho phép. |
| Khi phù hợp | Nhóm nội bộ tin cậy, cùng sở hữu repository, vòng lặp review nhanh. | Cần tách repository hoặc mô hình đóng góp ngoài nhóm theo phạm vi cho phép. |

**Lưu ý hiện hành cho Bitbucket Cloud:** Từ **01/07/2026**, Atlassian ngừng tạo mới các **cross-workspace forks**. Quan hệ fork liên workspace cũ bị tách; PR liên workspace đã tạo trước đó vẫn có thể được xem và merge, nhưng không thể tạo PR mới từ fork sang repository gốc sau khi quan hệ bị tách. Với nhóm dùng một workspace và repository chung, **feature branch** là lựa chọn trực tiếp cho quy trình của bài này. Chi tiết về fork phụ thuộc chính sách workspace và repository.

## 3. Thiết kế quy trình nhánh trước khi thực hành

Không phải mọi nhóm đều cần Gitflow với nhiều nhánh dài hạn. Hãy bắt đầu bằng mô hình **một nhánh tích hợp + các nhánh ngắn hạn**, sau đó thêm `develop`, `release/*` hoặc `hotfix/*` chỉ khi vòng đời phát hành cần thiết.

### 3.1. Chọn nhánh xuất phát và đích merge

| Kiểu nhóm | Nhánh xuất phát cho feature | Nhánh đích PR | Ghi chú |
| --- | --- | --- | --- |
| Nhóm nhỏ, triển khai thường xuyên | `main` | `main` | Mô hình đơn giản, nhánh feature có vòng đời ngắn. |
| Nhóm có nhánh tích hợp riêng | `develop` | `develop` | `main` thường chỉ nhận thay đổi đã qua tích hợp/phát hành. |
| Sửa lỗi ở phiên bản đã phát hành | Nhánh `release/*` hoặc nhánh duy trì được chỉ định | Nhánh release/maintenance phù hợp | Cần kế hoạch đưa bản sửa ngược về nhánh tích hợp. |

Trong ví dụ xuyên suốt, nhóm chọn **`main` là nhánh tích hợp**, mọi feature xuất phát từ `main` và kết thúc bằng PR vào `main`. Đây là quy ước của **ví dụ**, không phải mặc định bắt buộc của mọi Bitbucket repository.

### 3.2. Quy ước đặt tên nhánh

Tên nên giải thích loại việc và vấn đề được xử lý, đủ ngắn để nhận diện trong giao diện:

| Loại | Tên ví dụ | Dùng khi |
| --- | --- | --- |
| Feature | `feature/checkout-validation` | Thêm khả năng kiểm tra giỏ hàng. |
| Bug fix | `bugfix/cart-rounding` | Sửa lỗi trên nhánh tích hợp. |
| Hotfix | `hotfix/payment-timeout` | Khắc phục khẩn cấp trên nhánh dùng cho production. |
| Release | `release/2.4.0` | Chuẩn bị, kiểm thử bản phát hành riêng. |
| Có mã công việc | `feature/PAY-184-cart-validation` | Nhóm liên kết Bitbucket với Jira và quy định mã ticket. |

Atlassian khuyến nghị ưu tiên tên gồm chữ cái, số, dấu chấm, gạch nối, gạch dưới và dấu gạch chéo; nên bắt đầu bằng chữ cái, hạn chế khoảng trắng và ký tự đặc biệt. Tên nhánh phân biệt chữ hoa/thường. Hãy **chọn một quy ước duy nhất** trong nhóm (ví dụ `feature/`, không dùng lúc `feat/` lúc `feature/`) và tránh tên như `new`, `test` hoặc `final2`.

### 3.3. Cấu hình Branching model trên Bitbucket Cloud

Bitbucket Cloud có **Branching model** để xác định loại nhánh, tiền tố tên nhánh và các nhánh development/production. Repository admin có thể vào:

1. Mở repository, chọn **More actions (…) → Settings**.
2. Trong **Workflow**, chọn **Branching model**.
3. Chọn nhánh tích hợp/production phù hợp và các loại nhánh nhóm muốn sử dụng.
4. Điều chỉnh prefix nếu cần, sau đó chọn **Save**.

Ở cấp project, cấu hình Branching model tương ứng có thể giúp các repository dùng cùng quy ước theo chính sách của nhóm. **Branching model hỗ trợ đặt tên và gợi ý nhánh nguồn/đích; nó không thay thế branch restrictions hoặc merge checks.** Người có thể cấu hình mô hình ở cấp repository/project cần quyền quản trị tương ứng theo tài liệu Bitbucket Cloud.

## 4. Điều kiện trước khi tạo feature branch

Giả định workspace `acme-eng` sở hữu repository private `checkout-api`, remote tên `origin` và Git đã được cài trên máy:

- Tài khoản có quyền **Read** để clone/fetch và **Write** để push feature branch; Git HTTPS dùng phương thức xác thực hợp lệ của Bitbucket Cloud hoặc Git SSH dùng SSH key đã được cấp.
- Repository có nhánh `main` và lịch sử Git; URL ví dụ `https://bitbucket.org/acme-eng/checkout-api.git` chỉ là **địa chỉ giả định**, không phải repository công khai.
- Nhóm đã thống nhất cách đặt tên feature branch, nhánh đích PR, reviewer và chính sách bảo vệ `main`.
- Có công cụ chạy kiểm thử phù hợp với dự án. Nếu sử dụng Pipelines, nhóm đã cấu hình dự án và file `bitbucket-pipelines.yml`.
- Working tree sạch trước khi chuyển nhánh hoặc cập nhật lịch sử để tránh trộn thay đổi đang làm dở vào task mới.

Kiểm tra trên máy bằng:

```bash
git --version
git status
git remote -v
git branch -a
```

Ba lệnh sau yêu cầu đang đứng **trong thư mục của một Git repository**. Nếu chưa clone, thực hiện bước clone bên dưới trước. `git status` cho biết còn tệp được sửa chưa commit; `git remote -v` giúp xác nhận đang trỏ đúng workspace/repository và không để lộ token trong URL.

## 5. Quy trình A: Tạo nhánh tính năng từ máy lập trình viên

Đây là quy trình dễ áp dụng khi người học đã có Git CLI và quyền Write. Ví dụ tạo nhánh `feature/checkout-validation` từ `main`.

### Bước 1 — Clone repository và cập nhật main

Nếu chưa có repository trên máy:

```bash
git clone https://bitbucket.org/acme-eng/checkout-api.git
cd checkout-api
```

Khi đã có bản clone:

```bash
git status
git fetch origin
git switch main
git pull --ff-only origin main
```

Lệnh `git pull --ff-only origin main` chỉ cập nhật `main` nếu Git có thể fast-forward. Nếu có commit cục bộ khiến lịch sử phân kỳ, lệnh sẽ dừng để người học kiểm tra thay vì tự tạo merge commit không dự kiến.

**Trước khi chạy:** xử lý công việc chưa commit hoặc ghi nhận nó an toàn ở nhánh tương ứng. Không dùng `git reset --hard` hay `git clean` để “làm sạch cho nhanh”, vì những lệnh đó có thể xóa công việc chưa lưu.

### Bước 2 — Tạo và checkout feature branch

```bash
git switch -c feature/checkout-validation
git branch --show-current
git status
```

`git switch -c` vừa tạo **nhánh cục bộ** vừa chuyển sang nhánh đó. Nếu tên nhánh đã tồn tại cục bộ, hãy kiểm tra lịch sử rồi dùng `git switch feature/checkout-validation`, không cố tạo đè.

Lưu ý: feature branch được tạo **từ commit mà HEAD đang trỏ tới**. Nếu bạn tạo từ `release/2.4.0` hoặc từ một nhánh cũ không chủ đích, PR sau đó có thể chứa các thay đổi ngoài phạm vi. Vì vậy, phải chắc chắn vừa cập nhật và checkout đúng nhánh gốc.

### Bước 3 — Thay đổi mã và tạo commit nhỏ, rõ nghĩa

Giả sử nhiệm vụ là thêm kiểm tra số lượng sản phẩm trước thanh toán. Sau khi chỉnh sửa tệp được dự án cho phép, ví dụ `src/checkout/validate-cart.ts`, dùng:

```bash
git status --short
git diff
git add src/checkout/validate-cart.ts
git diff --cached
git commit -m "Validate cart quantities before checkout"
git log --oneline -3
```

`git diff` xem thay đổi chưa stage; `git diff --cached` xem **đúng nội dung sẽ nằm trong commit**. Ưu tiên stage tệp liên quan bằng đường dẫn cụ thể thay vì tự động `git add .` khi working tree có nhiều tệp; tránh commit secret, `.env`, tệp build hoặc dữ liệu cá nhân. Nếu cần test, chạy lệnh theo công nghệ của repository (chẳng hạn `npm test` với dự án Node.js đã khai báo script này).

Commit có thông điệp mô tả hành động, ví dụ `Validate cart quantities before checkout`. Nếu tính năng gồm nhiều thay đổi logic độc lập, nên dùng nhiều commit có ý nghĩa; không cần tạo một commit cho từng dòng.

### Bước 4 — Push feature branch lên Bitbucket

```bash
git push -u origin feature/checkout-validation
git status -sb
```

`-u` thiết lập upstream, giúp `git push` hoặc `git pull` về sau biết nhánh remote tương ứng trong trường hợp cấu hình Git cho phép. Sau khi push, branch xuất hiện trong **Branches** hoặc bộ chọn branch ở **Source** trên Bitbucket. Việc push **không mặc nhiên mở PR** và **không đưa mã vào `main`**.

Lúc này, bạn có thể chia sẻ liên kết tới branch cho đồng đội. Nếu không thấy branch, kiểm tra có push đúng remote `origin`, đúng repository và đúng tên nhánh hay không.

## 6. Quy trình B: Tạo nhánh trên giao diện Bitbucket trước

Nếu nhóm liên kết Jira với Bitbucket hoặc muốn dùng **Branching model** để đặt tên chuẩn, có thể tạo remote branch trước trong giao diện:

1. Mở đúng repository trên Bitbucket Cloud.
2. Chọn **Create → Branch**.
3. Chọn **Type: Feature** nếu repository đã cấu hình Branching model.
4. Chọn **Branch from** là `main` (hoặc nhánh tích hợp do nhóm quy định).
5. Nhập tên `feature/checkout-validation` theo quy ước thực tế và chọn **Create**.
6. Về máy có bản clone, cập nhật remote rồi checkout nhánh vừa tạo.

Ví dụ:

```bash
git fetch origin
git switch --track origin/feature/checkout-validation
git branch -vv
```

`git switch --track` thường tạo nhánh cục bộ và cấu hình upstream theo remote-tracking branch, với điều kiện nhánh cục bộ chưa tồn tại. Sau đó làm việc, commit và `git push` như Quy trình A. Nếu nhánh đã tồn tại trên máy, hãy chuyển tới nhánh đó và xem `git branch -vv` thay vì tạo lại.

**Không tạo hai nhánh khác nhau cho cùng một nhiệm vụ chỉ vì một nhánh được tạo trên web và một nhánh khác được tạo bằng CLI.** Chọn một trong hai điểm bắt đầu, sau đó dùng Git để làm việc trên đúng một branch.

## 7. Mở Pull request để đề nghị hợp nhất

Khi mã và kiểm thử cục bộ sẵn sàng, mở PR để đồng đội review. Với Bitbucket Cloud:

1. Trong repository, chọn **Create → Pull request**.
2. Chọn **Source** là `feature/checkout-validation` từ repository `checkout-api`.
3. Chọn **Destination** là `main` trong cùng repository (theo quy trình ví dụ).
4. Đặt tiêu đề rõ ý, thêm mô tả, kết quả kiểm thử, rủi ro và liên kết Jira nếu có.
5. Chọn reviewer phù hợp, kiểm tra tab **Diff / Commits** để tránh đưa thay đổi ngoài nhiệm vụ.
6. Chọn **Create pull request**; có thể sử dụng draft PR khi thay đổi còn trong quá trình hoàn thiện nếu chức năng được hỗ trợ.

### 7.1. Mẫu mô tả PR

```markdown
## Mục đích
- Không cho đặt hàng nếu số lượng sản phẩm <= 0.

## Thay đổi
- Kiểm tra quantity trước khi tính tổng giỏ hàng.
- Bổ sung test cho quantity âm và bằng 0.

## Cách kiểm chứng
- Chạy npm test trên nhánh feature/checkout-validation.
- Kiểm tra giỏ hàng hợp lệ vẫn tính tổng bình thường.

## Rủi ro và lưu ý
- Cần xác nhận quy tắc lỗi trả về với API client.

## Liên kết công việc
- PAY-184 (ví dụ, thay bằng issue thực tế)
```

Mẫu này giúp reviewer đánh giá thay đổi theo mục đích và hành vi, không chỉ nhìn diff. Đề nghị PR **nhỏ và có phạm vi rõ**; nhiều chức năng không liên quan nên tách PR nếu có thể kiểm thử độc lập.

### 7.2. Source branch, destination branch và PR diff

| Trường | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| Source | `feature/checkout-validation` | Chứa commit được đề nghị đưa vào nhánh đích. |
| Destination | `main` | Nhánh sẽ nhận thay đổi khi merge. |
| Reviewers | Người kiểm tra nghiệp vụ, code và test | Xem diff, bình luận, yêu cầu chỉnh sửa, approve nếu đạt. |
| Files changed | Những phần khác biệt trong ngữ cảnh PR | Chỗ để đọc/nhận xét code thay đổi, khác với cây tệp Source. |
| Merge checks | Điều kiện cảnh báo hoặc bắt buộc | Có hiệu lực tùy cấu hình repository/project và gói Bitbucket. |

**Kiểm tra kỹ chiều PR.** Nếu chọn ngược `main` vào `feature/...`, PR sẽ không đại diện cho đề nghị đưa tính năng lên nhánh tích hợp.

### 7.3. Sửa theo góp ý reviewer

PR thường được cập nhật khi có commit mới được push lên **cùng source branch**:

```bash
git switch feature/checkout-validation
# Sửa mã theo phản hồi và chạy lại kiểm thử
git add src/checkout/validate-cart.ts
git commit -m "Handle zero quantity in cart validation"
git push
```

Không cần tạo PR mới cho mỗi lượt sửa nếu vẫn là cùng nhiệm vụ và cùng branch. Sau khi push, reviewer xem diff mới và trạng thái kiểm thử mới. Với thay đổi quan trọng, nhóm có thể yêu cầu review lại; một số merge checks có thể làm mới hoặc xóa approval khi branch thay đổi theo cài đặt.

## 8. Bảo vệ main bằng quyền nhánh và merge checks

Quy trình nhánh tính năng chỉ thực sự bảo vệ `main` nếu nhóm cấu hình hạn chế phù hợp. **Repository Write** cho phép push các branch được cấp quyền; nó không nên đồng nghĩa mọi người có thể push trực tiếp vào `main`.

### 8.1. Branch restrictions

Repository admin có thể vào **More actions (…) → Settings → Branch restrictions**, thêm quy tắc cho `main` hoặc mẫu branch rồi cấu hình:

- **Write access:** ai được push trực tiếp vào `main`.
- **Merge access via pull requests:** ai được merge PR vào `main`.
- **Branch pattern/type:** áp dụng quy tắc lên một nhánh cụ thể hoặc nhóm nhánh theo mẫu.

Project admin có thể cấu hình branch restrictions ở **Project settings** để áp dụng cho các repository trong project. Khi quy tắc chồng lấn nhau, phải kiểm tra quyền hiệu lực thay vì tự suy ra quy tắc nào “thắng”. Ví dụ nên giữ quyền push trực tiếp lên `main` thật hẹp, trong khi cho phép nhóm developer push các `feature/*`.

### 8.2. Merge checks

Merge checks có thể kiểm tra số lần approve, reviewer mặc định, task chưa xử lý, kết quả build hay độ lệch với nhánh đích. Trong **Bitbucket Cloud**, các checks thông thường có thể đóng vai trò **cảnh báo**; để **chặn merge khi còn check chưa đạt**, cần chức năng cưỡng chế tương ứng trên **Premium** và phải bật tùy chọn phù hợp.

Do đó, **“có một dòng check” không tự bảo đảm PR không thể merge**. Hãy kiểm tra gói dịch vụ và cấu hình thực tế. Ngoài ra, nếu cho phép push trực tiếp vào `main`, một người có quyền có thể cập nhật nhánh bên ngoài quy trình PR; vì vậy branch restrictions và merge checks cần phối hợp.

### 8.3. Kiểm thử tự động với Bitbucket Pipelines

Trong Bitbucket Cloud, file `bitbucket-pipelines.yml` được Git theo dõi trong repository có thể định nghĩa pipeline theo nhánh hoặc PR. Ví dụ dự án Node.js đã có `package-lock.json` và script `npm test`:

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Unit tests
          script:
            - npm ci
            - npm test
```

Pipeline này nhắm các pull request có **source branch** phù hợp mẫu `**`. Trên Bitbucket Cloud, pipeline `pull-requests` hoạt động theo cấu hình trigger; nó có thể chạy **song song với** pipeline branch/default nếu cả hai cùng khớp. Các PR từ **forked repository** không kích hoạt PR pipeline theo cách này. Pipeline chỉ chạy khi Pipelines được bật, có cấu hình hợp lệ và điều kiện thực thi phù hợp.

Một build xanh **không thay thế code review**. Nếu nhóm yêu cầu build thành công trước merge, kết quả đó cần được liên kết với chính sách merge checks thích hợp. Runner là môi trường thực thi pipeline theo cấu hình; runner không phải nơi quyết định ai được merge PR. Webhook có thể gửi sự kiện PR/push ra hệ thống bên ngoài, nhưng không tự đặt ra quyền branch.

## 9. Giữ feature branch cập nhật với main

Trong thời gian PR được review, người khác có thể merge thay đổi mới vào `main`. Feature branch lúc đó **behind** nhánh đích; nếu cùng chỉnh một đoạn mã thì có thể phát sinh conflict. Chủ sở hữu PR cần cập nhật nhánh trước khi merge theo chính sách nhóm.

### 9.1. Cách đồng bộ bằng merge từ main

Trong bản clone có quyền push feature branch, kiểm tra working tree sạch rồi:

```bash
git status
git fetch origin
git switch feature/checkout-validation
git merge origin/main
```

Nếu không có conflict, Git tạo merge commit khi cần. Sau đó chạy lại test và push:

```bash
git status
git diff --check
# Chạy bộ test của dự án trước khi push
git push origin feature/checkout-validation
```

Nếu có conflict, Git dừng merge và đánh dấu tệp mâu thuẫn. Mở từng tệp để **chọn hành vi đúng theo yêu cầu nghiệp vụ**, không tự động lấy toàn bộ “ours” hay “theirs” chỉ để hết lỗi.

Ví dụ dấu phân cách xung đột trong tệp (chỉ là minh họa, không để lại trong mã cuối):

```text
<<<<<<< HEAD
return validateCart(cart);
=======
return validateCheckout(cart);
>>>>>>> origin/main
```

Sau khi sửa tệp để giữ logic phù hợp và bỏ hoàn toàn dấu `<<<<<<<` / `=======` / `>>>>>>>`:

```bash
git status
git add src/checkout/validate-cart.ts
git commit
git push origin feature/checkout-validation
```

Git có thể đề nghị hoặc tự mở trình soạn thảo thông điệp merge commit. **Không chạy `git commit` nếu chưa xử lý xong tất cả conflict và chưa hiểu diff.** Nếu chưa thể xử lý, có thể tham khảo `git merge --abort` để hủy lần merge đang diễn ra, nhưng phải cân nhắc thay đổi đang có và trạng thái working tree trước khi sử dụng.

### 9.2. Dùng rebase khi nào?

Một số nhóm chọn `git rebase origin/main` để đặt các commit của feature branch lên lịch sử mới hơn và giữ lịch sử tuyến tính. Tuy nhiên, rebase **viết lại commit SHA** của các commit được replay. Nếu branch đã được nhiều người khác sử dụng, việc push sau rebase có thể cần cập nhật tham chiếu từ xa và làm đồng đội gặp phân kỳ.

| Chiến lược cập nhật | Ưu điểm | Điểm cần lưu ý |
| --- | --- | --- |
| `git merge origin/main` | Giữ nguyên commit SHA cũ của feature, dễ phối hợp nhánh chia sẻ. | Có thể tạo merge commit trong nhánh. |
| `git rebase origin/main` | Lịch sử thường tuyến tính, dễ đọc với quy ước phù hợp. | Viết lại commit, cần thận trọng nếu đã push/chia sẻ; không force-push tùy tiện. |

Với bài thực hành dành cho nhóm mới, ưu tiên **merge từ main** để tránh viết lại lịch sử đã chia sẻ. Nếu nhóm quy định rebase, hãy làm theo quy trình được duyệt và **không dùng `git push --force` trên branch chung hoặc branch được bảo vệ**. Khi thực sự phải cập nhật nhánh cá nhân sau rebase, cần hiểu `--force-with-lease` và điều kiện cộng tác trước khi thực hiện.

### 9.3. Đồng bộ trên giao diện Bitbucket

Bitbucket Cloud có thể hiển thị trạng thái branch bị chậm hơn nhánh đích và tùy chọn **Sync now** trên trang branch/PR theo ngữ cảnh. Thao tác đồng bộ trên web cũng tạo thay đổi lịch sử phù hợp; nó **không tự cập nhật bản clone cục bộ** của bạn. Sau khi đồng bộ từ web, hãy fetch/pull theo chiến lược của nhóm trước khi tiếp tục chỉnh sửa ở máy.

## 10. Review xong: hợp nhất và dọn nhánh

Người có quyền merge cần xác nhận:

1. PR có đúng **source/destination**, diff và commit không chứa thay đổi ngoài nhiệm vụ.
2. Reviewer đã xử lý nhận xét và approval theo chính sách.
3. Kiểm thử và merge checks đạt yêu cầu được **cưỡng chế** hoặc được nhóm đánh giá thủ công khi chỉ cảnh báo.
4. Không còn conflict; nhánh được đồng bộ khi cần.
5. Đã thống nhất chiến lược merge mà repository cho phép.

### 10.1. Các chiến lược merge thường gặp

| Chiến lược | Kết quả lịch sử | Khi phù hợp |
| --- | --- | --- |
| **Merge commit** | Giữ chuỗi commit nhánh feature và tạo commit hợp nhất khi cần. | Muốn giữ các commit review và ranh giới nhánh rõ. |
| **Squash** | Gộp thay đổi của feature thành một commit mới trên nhánh đích. | Muốn lịch sử `main` gọn, mỗi PR tương ứng một commit. |
| **Fast-forward** | Di chuyển nhánh đích tới commit mới nếu lịch sử cho phép. | Muốn lịch sử tuyến tính, không thêm merge commit. |

Bitbucket cho phép quản trị viên thiết lập các chiến lược merge phù hợp; tên tùy chọn có thể khác theo sản phẩm/gói. Chiến lược phải nhất quán với cách team audit, release và rollback. **Merge PR không đồng nghĩa đã deploy lên production**; bước phát hành phụ thuộc Pipelines và hạ tầng triển khai.

### 10.2. Đóng/xóa feature branch sau khi merge

Bitbucket có lựa chọn **Close branch / Delete source branch** khi merge PR và có thể cấu hình trạng thái mặc định trong Branching model. Xóa branch trên Bitbucket **không tự xóa branch cục bộ** của thành viên khác và không xóa lịch sử đã được merge vào `main`.

Sau khi xác nhận PR merge thành công và `main` đã cập nhật:

```bash
git switch main
git pull --ff-only origin main
git branch -d feature/checkout-validation
git fetch --prune origin
```

`git branch -d` chỉ xóa nhánh cục bộ khi Git đánh giá đã được merge vào nhánh đang theo dõi/HEAD. Nếu PR dùng **squash**, nhánh feature có thể chưa được Git nhận diện là đã merge theo ancestry; khi đó lệnh sẽ từ chối, dù thay đổi đã nằm trên `main`. Hãy xác minh PR/commit và nội dung trước khi cân nhắc thao tác xóa khác. Không tự động dùng `git branch -D` vì có nguy cơ loại bỏ tham chiếu đến commit chưa được giữ ở đâu khác.

Nếu Bitbucket chưa xóa remote feature branch và bạn có quyền, việc xóa có thể thực hiện trong giao diện **Branches → Delete branch**, hoặc với lệnh Git phù hợp theo chính sách. Chỉ xóa khi chắc chắn không còn PR/chỉnh sửa đang phụ thuộc vào nhánh đó và không có branch restriction chặn việc xóa.

## 11. Quy trình thực hành hoàn chỉnh cho hai lập trình viên

### 11.1. Bối cảnh

Nhóm `PAYMENTS` sở hữu repository `checkout-api`, nhánh `main` được bảo vệ. **An** là developer có Write để làm feature branch; **Bình** là reviewer; **Chi** là maintainer có quyền merge khi PR đạt điều kiện. Nhiệm vụ giả định `PAY-184`: chặn giỏ hàng có số lượng âm hoặc bằng không.

**Luồng công việc:**

```mermaid
flowchart TD
    S["Lấy main mới nhất"]
    F["Tạo feature/PAY-184-cart-validation"]
    C["Sửa mã, kiểm thử, commit"]
    P["Push lên Bitbucket"]
    R["Mở PR vào main"]
    Q{"Review và CI đạt?"}
    X["Sửa theo feedback<br/>hoặc đồng bộ main"]
    M["Merge PR theo chính sách"]
    D["Dọn feature branch"]
    S --> F --> C --> P --> R --> Q
    Q -->|"Chưa"| X --> C
    Q -->|"Đạt"| M --> D
```

### 11.2. Thao tác đề xuất

**An** chọn đúng nhánh gốc, tạo branch theo ticket, thay đổi/kiểm thử mã rồi push:

```bash
git clone https://bitbucket.org/acme-eng/checkout-api.git
cd checkout-api
git switch main
git pull --ff-only origin main
git switch -c feature/PAY-184-cart-validation

# Sửa mã và chạy kiểm thử theo tài liệu của chính repository
git status --short
git diff
git add src/checkout/validate-cart.ts
git commit -m "Reject non-positive cart quantities"
git push -u origin feature/PAY-184-cart-validation
```

**An** vào Bitbucket tạo PR từ `feature/PAY-184-cart-validation` sang `main`, mô tả mục tiêu, cách test, ảnh hưởng API và gắn issue `PAY-184`. **Bình** review diff và có thể yêu cầu bổ sung test cho `quantity = 0`. **An** sửa, push commit mới vào cùng branch rồi theo dõi CI. Nếu `main` tiến thêm commit, An đồng bộ nhánh và giải quyết conflict theo nhu cầu. **Chi** xác nhận chính sách merge rồi thực hiện merge PR.

### 11.3. Tiêu chí hoàn thành

| Kiểm tra | Dấu hiệu đạt |
| --- | --- |
| Nhánh xuất phát | Feature dựa trên nhánh tích hợp được chỉ định và đã cập nhật. |
| Tên nhánh | Theo `feature/PAY-184-...`, dễ gắn ticket. |
| Nội dung commit | Chỉ chứa thay đổi phục vụ PAY-184, không chứa secret/tệp phát sinh. |
| Remote | Có branch tương ứng trên Bitbucket sau `push`. |
| Pull request | Source là feature branch, destination là `main`. |
| Review | Feedback được trả lời và xử lý; approval đúng chính sách. |
| CI | Kết quả build/test được kiểm tra trên commit mới nhất phù hợp. |
| Merge | Chỉ thực hiện khi có quyền và đáp ứng điều kiện. |
| Dọn dẹp | Nhánh đã hoàn thành được đóng/xóa an toàn nếu chính sách cho phép. |

## 12. Tình huống lỗi phổ biến

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `fatal: a branch named ... already exists` | Nhánh cục bộ đã tồn tại. | `git branch` để kiểm tra; `git switch <branch>` thay vì tạo mới. |
| Không tìm thấy nhánh vừa tạo từ giao diện | Chưa fetch hoặc nhầm repository/remote. | `git remote -v`, `git fetch origin`, `git branch -a`. |
| `git push` bị từ chối vì thiếu quyền | Thiếu Repository/Project Write, credential hết hạn, branch restrictions. | Kiểm tra quyền, giao thức xác thực và branch đích; không đổi sang tài khoản Admin để “vượt qua”. |
| Push bị từ chối `non-fast-forward` | Remote branch có commit chưa có trên máy. | Fetch và tích hợp thay đổi đúng cách; tránh force push lên nhánh chia sẻ. |
| PR chứa hàng chục commit/tệp không liên quan | Tạo branch từ sai nhánh gốc hoặc merge nhầm nhánh. | Kiểm tra merge base, lịch sử và diff; phối hợp maintainer để sửa nguồn PR an toàn. |
| PR ngược chiều | Source/destination bị đảo. | Xem lại hai nhánh trước khi tạo; sửa PR hoặc tạo lại nếu nền tảng không hỗ trợ đổi. |
| CI xanh nhưng không merge được | Thiếu approval, branch restrictions, merge checks hoặc quyền merge. | Mở trạng thái PR và kiểm tra từng điều kiện; không dùng push trực tiếp để né review. |
| CI không chạy khi tạo PR từ fork | Cấu hình `pull-requests` của Pipelines không kích hoạt trên PR từ fork theo mặc định. | Kiểm tra loại repository nguồn và dùng cơ chế CI/tích hợp được nhóm phê duyệt. |
| Git báo conflict khi cập nhật `main` | Hai nhánh thay đổi chồng lấn. | Đọc tệp có conflict, phối hợp tác giả khác, kiểm thử sau khi giải quyết. |
| Đã merge PR nhưng `git branch -d` từ chối | PR có thể đã squash, nên commit feature không nằm trong ancestry của `main`. | Xác minh PR đã merge và thay đổi có mặt trên nhánh đích trước khi dọn branch. |
| Người khác không thấy commit mới | Commit chưa push hoặc đã push nhầm remote/branch. | Kiểm tra `git status -sb`, `git log` và `git remote -v`. |

## 13. Nguyên tắc bảo mật và cộng tác

- **Không push trực tiếp vào `main`** chỉ vì tài khoản có quyền; áp dụng branch restrictions theo chính sách để PR và review được thực thi.
- **Không commit secret** như mật khẩu, API token, private key hoặc file `.env`. Xóa secret khỏi commit mới không đảm bảo secret biến mất khỏi Git history hay bản clone cũ; phải xử lý lộ bí mật theo quy trình.
- **Không force-push** lên nhánh đang được đồng đội sử dụng khi chưa có thống nhất về việc viết lại lịch sử.
- **Không để runner/CI có quyền vượt nhu cầu.** Công việc chỉ đọc source không cần quyền ghi; bot đẩy version bump phải bị giới hạn repository/branch và secret tương ứng.
- **Không xem pass của pipeline là điều kiện duy nhất để chấp nhận PR.** Review nghiệp vụ, kiểm thử bổ sung, bảo mật và merge checks đều có vai trò.
- **Không dùng tên branch như bằng chứng triển khai.** Branch `release/*` hoặc tag phát hành không chứng minh build đã triển khai vào production; phải đối chiếu hệ thống phát hành.
- **Không mở PR từ fork sang workspace khác theo hướng dẫn cũ** trên Bitbucket Cloud sau thay đổi chính sách cross-workspace forks ngày 01/07/2026.
- **Tạo nhánh ngắn hạn, nhiệm vụ rõ ràng, PR vừa đủ nhỏ**, cập nhật thường xuyên và dọn sau merge để giảm xung đột.

## 14. Tự kiểm tra

**Câu 1.** Bạn đã chạy `git commit` trên feature branch nhưng đồng đội chưa thấy gì trên Bitbucket. Bước nào còn thiếu?  
**Đáp án:** Cần `git push` đúng remote và branch. Commit cục bộ chưa tự gửi lên Bitbucket.

**Câu 2.** Sau khi tạo `feature/cart-validation` trên giao diện, bạn có tự động đứng ở nhánh đó trong bản clone không?  
**Đáp án:** Không. Phải `git fetch origin` và checkout bằng `git switch --track origin/feature/cart-validation` nếu nhánh cục bộ chưa tồn tại.

**Câu 3.** Khi muốn đưa feature vào `main`, trong PR chọn nguồn và đích như thế nào?  
**Đáp án:** Source là `feature/cart-validation`, destination là `main` (hoặc nhánh tích hợp được nhóm quy định).

**Câu 4.** Tại sao chỉ có merge checks mà không hạn chế push trực tiếp vào `main` vẫn có nguy cơ?  
**Đáp án:** Người được phép push trực tiếp có thể đưa commit vào `main` mà không qua các bước review PR. Cần kết hợp branch restrictions và merge checks.

**Câu 5.** Tài khoản đã được cấp Write vào repository có chắc được push lên `main` không?  
**Đáp án:** Không. Branch restrictions và quyền tương ứng có thể chặn push vào `main` trong khi vẫn cho push feature branch.

**Câu 6.** Bạn cần cập nhật feature branch vì main đã có commit mới; với nhánh chung nên bắt đầu bằng cách nào?  
**Đáp án:** Kiểm tra working tree, `git fetch origin`, chuyển sang feature branch, rồi cân nhắc `git merge origin/main` theo quy trình; xử lý conflict và chạy lại test trước khi push.

**Câu 7.** Vì sao sau squash merge, `git branch -d` có thể từ chối xóa feature branch?  
**Đáp án:** Squash tạo commit mới trên nhánh đích, không giữ quan hệ ancestry của từng commit feature; Git có thể chưa nhận diện branch là đã merge. Cần kiểm tra PR và nội dung trước khi xóa.

**Câu 8.** Trong Bitbucket Cloud không có Premium, một merge check báo chưa đủ approval có nhất thiết chặn merge không?  
**Đáp án:** Không nhất thiết. Các checks có thể chỉ cảnh báo. Muốn cưỡng chế chặn merge cần tính năng và cấu hình phù hợp; phải xác minh quyền/gói hiện tại.

**Câu 9.** Khi nào feature branch trong repository chung hợp lý hơn fork?  
**Đáp án:** Khi nhóm cùng quản lý repository, developer có Write cho branch tính năng và muốn review/merge nhanh vào nhánh tích hợp chung. Fork phù hợp với mô hình cần repository riêng và phải tuân chính sách forking.

**Câu 10.** Một PR được merge vào `main`. Điều đó có nghĩa chức năng đã chạy trên production chưa?  
**Đáp án:** Chưa. Merge chỉ thay đổi lịch sử Git ở nhánh đích; cần kiểm tra Pipelines, deployment và thông tin phát hành thực tế.

## 15. Ghi nhớ

Một feature branch đi qua vòng đời **cập nhật nhánh gốc → tạo nhánh riêng → chỉnh sửa/kiểm thử/commit → push lên Bitbucket → mở PR → review và CI → đồng bộ/giải quyết conflict nếu cần → merge → dọn branch**. Git quản lý commit, branch và đồng bộ; Bitbucket bổ sung cộng tác qua PR, quyền, branch restrictions và merge checks; Pipelines có thể kiểm thử tự động trước khi phát hành. Thiết kế quy trình nhất quán, nhánh ngắn hạn và quyền tối thiểu giúp nhóm tích hợp thay đổi an toàn.

### Tài liệu tham khảo chính thức

- [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/): tạo và checkout branch, Branching model, xóa branch sau merge.
- [Atlassian — Create and push a branch](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/): quy trình tạo branch trên web và đẩy commit.
- [Atlassian — Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/): loại branch và quy ước project.
- [Atlassian — Branch or fork your repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-or-fork-your-repository/): lựa chọn branch hoặc fork.
- [Atlassian — Fork a repository](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/): chính sách cross-workspace forks thay đổi từ 01/07/2026.
- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/): source/destination, reviewer và mô tả PR.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): quyền nhánh và các chiến lược merge.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): cảnh báo và cưỡng chế merge checks.
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): trigger `pull-requests` và các giới hạn đối với fork.
- [Atlassian — Merge a pull request in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request-in-bitbucket-cloud/): đồng bộ nhánh và xử lý conflict trước khi merge.
