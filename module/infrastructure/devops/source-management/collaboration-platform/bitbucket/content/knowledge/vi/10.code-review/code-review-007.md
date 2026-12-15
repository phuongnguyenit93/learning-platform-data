# Cấu hình code owners theo cú pháp Bitbucket Cloud

> **Mô-đun:** `COLLABORATION_BITBUCKET` — học cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; kết hợp merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Rà soát mã  
> **Phạm vi:** Tính năng **Code owners tích hợp sẵn của Bitbucket Cloud**, không phải một ứng dụng Code Owners trên Atlassian Marketplace hay cú pháp CODEOWNERS của GitHub/GitLab. Ví dụ dùng workspace giả định `acme-engineering` và repository `checkout-api`.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả cách Code owners đề xuất reviewer theo **đường dẫn file thay đổi** trong pull request (PR).
2. Đặt chính xác file `.bitbucket/CODEOWNERS` và viết các quy tắc owner theo cú pháp Bitbucket Cloud.
3. Sử dụng địa chỉ email, `@username`, workspace group và nhóm tùy chỉnh `@teams/...`.
4. Giải thích quy tắc **dòng khớp cuối cùng được ưu tiên** và cách kết hợp kết quả khi PR sửa nhiều file.
5. Cấu hình các chiến lược chọn reviewer `random`, `least_busy`, `all` và file `.bitbucket/teams.yaml`.
6. Kiểm tra CODEOWNERS trên PR mới, phân biệt tự gán reviewer với yêu cầu approval/merge checks và xử lý tình huống không gán được reviewer.

## 1. Code owners giải quyết bài toán gì?

Repository thực tế có thể chứa frontend, backend, hạ tầng, API schema và cấu hình triển khai. Một developer sửa file liên quan thanh toán chưa chắc biết ai hiểu rõ retry, idempotency hoặc contract với nhà cung cấp dịch vụ. Nếu chỉ chọn reviewer thủ công, PR dễ thiếu người có chuyên môn.

**Code owners** là cấu hình dạng mã trong repository: mỗi quy tắc nối **một pattern đường dẫn** với **một hoặc nhiều cá nhân/nhóm**. Khi mở PR, Bitbucket Cloud đối chiếu các file thay đổi với quy tắc này để đề xuất và thêm reviewer phù hợp.

```mermaid
flowchart LR
    PR["Tạo pull request"] --> DIFF["Danh sách file thay đổi"]
    TARGET["CODEOWNERS từ nhánh đích"] --> MATCH["Khớp đường dẫn"]
    DIFF --> MATCH
    MATCH --> OWN["Chọn owner theo quy tắc"]
    OWN --> REVIEW["Reviewer được đề xuất/thêm"]
    REVIEW --> DISCUSS["Review, comment, task, approve"]
    DISCUSS --> CHECK["Merge checks + CI + branch restrictions"]
    CHECK --> RESULT["Merge khi đáp ứng chính sách"]
```

Ví dụ, thay đổi `src/payments/gateway.ts` nên được xem bởi nhóm phụ trách thanh toán, còn `infra/terraform/main.tf` nên mời người hiểu hạ tầng. Tự động chọn reviewer **không thay thế** quyền truy cập repository, kiểm thử, bảo vệ nhánh hay quyết định merge.

### Phân biệt các cơ chế liên quan

| Cơ chế | Mục đích | Điểm quan trọng |
| --- | --- | --- |
| **Code owners** | Tự đề xuất reviewer theo file/path thay đổi | Cấu hình bằng `.bitbucket/CODEOWNERS` và tùy chọn `teams.yaml` |
| **Default reviewers** | Thêm những reviewer mặc định cho mọi PR trong phạm vi cấu hình | Reviewer từ default reviewers **được cộng thêm** với Code owners |
| **Repository/project permissions** | Quyết định ai có quyền xem/ghi/quản trị mã | Có tên trong CODEOWNERS không tự cấp quyền |
| **Branch restrictions** | Hạn chế thao tác push/merge/xóa nhánh theo chính sách | Không được thay thế bằng một dòng CODEOWNERS |
| **Merge checks** | Xác nhận approvals, task, build hay điều kiện khác trước merge | Cần cấu hình riêng và kiểm tra khả năng thực thi theo gói |
| **Pipelines/runner** | Chạy build/test/deploy | Build thành công không đồng nghĩa owner đã approve |

Nguồn đối chiếu: [Atlassian — Set up and use code owners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/) và [Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/).

## 2. Vị trí file và nguyên tắc đọc cấu hình

Bitbucket Cloud tìm cấu hình tại đường dẫn **chính xác**:

```text
checkout-api/
├── .bitbucket/
│   ├── CODEOWNERS
│   └── teams.yaml        # Tùy chọn nếu dùng @teams
├── src/
│   ├── payments/
│   └── catalog/
├── infra/
├── docs/
├── tests/
└── README.md
```

- Tên thư mục: `.bitbucket`, nằm ở **gốc repository**.
- Tên file: `CODEOWNERS`, viết đúng chữ hoa; không đặt mặc định ở `.github/CODEOWNERS`, `docs/CODEOWNERS` hoặc `CODEOWNERS.md`.
- Nếu dùng nhóm tự định nghĩa, file `teams.yaml` nằm **cùng thư mục `.bitbucket`**.
- Hai file là tài sản repository có thể review, commit và quản lý thay đổi cùng Git.

**Quan trọng nhất: Bitbucket đọc CODEOWNERS và teams.yaml từ nhánh *đích* của PR.** Nếu PR nhắm vào `main`, cấu hình được xét là phiên bản đã có trên `main`, **không phải** phiên bản chỉ vừa được thêm vào nhánh nguồn. Một PR đầu tiên thêm CODEOWNERS vào `main` thường chưa thể dùng chính cấu hình mới đó để chọn reviewer; cần mời reviewer phù hợp thủ công, merge an toàn, rồi kiểm tra bằng một **PR mới**. <https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/>

### Trước khi bắt đầu

1. Xác nhận repository, nhánh đích thường dùng và nhóm sở hữu từng vùng mã.
2. Có quyền tạo branch và PR; thay đổi file cấu hình cần được review như các thay đổi khác.
3. Xác minh danh tính Bitbucket của reviewer qua email/username; kiểm tra họ có quyền đọc repository.
4. Nếu dùng **workspace group**, nhóm phải tồn tại và thuộc workspace phù hợp.
5. Nếu dùng **@teams**, có thể định nghĩa nhóm trong `teams.yaml` mà không cần tạo workspace group.
6. Xác định rõ Code owners là **chọn reviewer**, còn yêu cầu approval phải được kiểm soát qua quy trình review/merge checks.

## 3. Cú pháp cơ bản của CODEOWNERS

Mỗi dòng không phải comment có dạng:

```text
<pattern-đường-dẫn> <owner-1> [<owner-2> ...] [# chú thích]
```

Ví dụ:

```text
# Owner mặc định cho những file chưa được rule phía dưới ghi đè
* lead@example.com

# Reviewer cho file TypeScript
*.ts @backend-maintainer

# Một file nhạy cảm có hai owner
/infra/terraform/main.tf sre@example.com sec@example.com
```

### 3.1. Comment

- Dòng bắt đầu bằng `#` là comment.
- Comment cũng có thể đặt **cuối dòng** để giải thích quy tắc.
- Không dùng dấu `\#` để escape một pattern bắt đầu bằng `#` như trong một số trường hợp của `.gitignore`: **Bitbucket Cloud CODEOWNERS không hỗ trợ kiểu escape này**.

```text
# Đây là comment
*.md doc-owner@example.com # Reviewer tài liệu
```

### 3.2. Pattern đường dẫn

Pattern tuân theo **phần lớn** cú pháp `.gitignore`, nhưng **không phải toàn bộ**. Những trường hợp sau **không được hỗ trợ** trong CODEOWNERS Bitbucket Cloud:

- Pattern phủ định bắt đầu bằng `!`, ví dụ `!docs/generated/*`.
- Character range dùng `[ ]`, ví dụ `file[0-9].ts`.
- Escape dấu `#` đầu pattern bằng `\#` để coi đó là tên file.

Các pattern thông thường nên dùng:

| Pattern | Cách hiểu thực hành |
| --- | --- |
| `*` | Quy tắc owner tổng quát; thường đặt **đầu file** làm fallback |
| `*.md` | File Markdown khớp mẫu |
| `*.tf` | File Terraform khớp mẫu |
| `/src/payments/` | Thư mục `src/payments` tại gốc và nội dung bên trong |
| `/docs/` | Thư mục tài liệu dưới gốc |
| `/infra/terraform/main.tf` | File cụ thể |
| `/.bitbucket/CODEOWNERS` | Bản thân cấu hình code owners |
| `/.bitbucket/teams.yaml` | File nhóm code owners |

Nếu cần pattern phức tạp (ví dụ nhiều cấp thư mục, kết hợp ký tự đặc biệt), đừng tự giả định mọi quy tắc `.gitignore` đều chạy trong CODEOWNERS. Hãy **mở PR thử** có thay đổi đúng đường dẫn và xác minh reviewer được chọn.

### 3.3. Owner hợp lệ

Bitbucket Cloud cho phép bốn dạng tham chiếu:

| Dạng | Ví dụ | Ghi chú |
| --- | --- | --- |
| **Email** | `alice@example.com` | Email nhận diện tài khoản reviewer |
| **Bitbucket username** | `@alice-dev` | Dùng **một** dấu `@` trước username |
| **Workspace group** | `@acme-engineering/backend-reviewers` | `@<workspace-slug>/<group-slug>`; không dùng tên hiển thị tùy ý |
| **Team trong repository** | `@teams/payment` | Phải có team `payment` trong `.bitbucket/teams.yaml` |

Một rule có thể liệt kê **nhiều owner cách nhau bằng khoảng trắng**. **Không tách owner của cùng rule sang dòng kế tiếp**, vì mỗi dòng mới được phân tích như một rule riêng. Không dùng cú pháp `@org/team` theo thói quen GitHub nếu thực tế đó không phải workspace group Bitbucket Cloud đúng slug.

Ví dụ hợp lệ:

```text
/src/payments/ pay-owner@example.com @acme-engineering/payment-reviewers:least_busy(2)
```

Dòng này xác định một cá nhân và một nhóm có chiến lược chọn 2 thành viên ít PR đang review nhất. Người được chọn phải là tài khoản hợp lệ có quyền truy cập repository, nếu không sẽ không thể đảm nhiệm review thực tế.

## 4. Quy tắc ưu tiên: dòng khớp cuối cùng thắng

**Thứ tự rule rất quan trọng.** Với **một file thay đổi**, nếu nhiều pattern cùng khớp, **rule khớp cuối cùng** được ưu tiên; các owner từ rule khớp trước **không tự được cộng dồn cho file đó**.

Ví dụ:

```text
* general@example.com
*.ts @acme-engineering/backend-reviewers:random(1)
/src/payments/ @acme-engineering/payment-reviewers:least_busy(2)
/src/payments/gateway.ts security-owner@example.com
```

Kết quả mong muốn:

| File thay đổi | Rule cuối cùng khớp | Ai được chọn theo CODEOWNERS? |
| --- | --- | --- |
| `README.md` | `*` | `general@example.com` |
| `src/catalog/service.ts` | `*.ts` | 1 người ngẫu nhiên từ backend reviewers |
| `src/payments/timeout.ts` | `/src/payments/` | 2 người ít PR review đang mở từ payment reviewers |
| `src/payments/gateway.ts` | `/src/payments/gateway.ts` | `security-owner@example.com` |
| `infra/deploy.yml` | `*` | `general@example.com` |

**Bẫy thường gặp:** vì `gateway.ts` cũng khớp `*.ts` và `/src/payments/`, người học có thể tưởng rằng backend, payment và security đều là owner. Không đúng: **rule cuối** cho file này thắng. Nếu cần cả payment và security review, hãy đặt **cả hai** owner trên **cùng rule cuối**:

```text
/src/payments/gateway.ts security-owner@example.com @acme-engineering/payment-reviewers:all
```

### Khi PR thay đổi nhiều file

Bitbucket xét **từng file thay đổi**, rồi tổng hợp reviewer từ các quy tắc thắng ứng với các file đó. Ví dụ PR sửa cả `README.md` và `src/payments/timeout.ts` sẽ dẫn đến reviewer từ fallback `*` cho README cùng reviewer nhóm payment cho file timeout. Không phải chỉ rule cuối cùng của **toàn bộ PR** được dùng.

```mermaid
flowchart TB
    PR["PR sửa 3 file"] --> F1["README.md"]
    PR --> F2["src/catalog/service.ts"]
    PR --> F3["src/payments/timeout.ts"]
    F1 --> R1["Fallback: general"]
    F2 --> R2["Backend reviewers"]
    F3 --> R3["Payment reviewers"]
    R1 --> ALL["Tổng hợp reviewer cho PR"]
    R2 --> ALL
    R3 --> ALL
```

Quy tắc fallback `*` hữu ích để tránh file không có owner, nhưng không nên đặt cuối file vì sẽ ghi đè mọi rule chuyên biệt. Muốn có một reviewer **luôn xuất hiện trên mọi PR** ngoài các owner đặc thù, dùng **Default reviewers** ở repository hoặc bổ sung người đó vào từng rule tương ứng, thay vì kỳ vọng fallback `*` luôn được cộng dồn.

## 5. Ví dụ hoàn chỉnh cho repository nhiều thành phần

Giả sử `checkout-api` chứa backend thanh toán, catalogue, IaC và tài liệu; workspace là `acme-engineering`. Có các workspace groups:

- `backend-reviewers`
- `payment-reviewers`
- `platform-reviewers`
- `security-reviewers`

Cấu hình `.bitbucket/CODEOWNERS`:

```text
# .bitbucket/CODEOWNERS — Bitbucket Cloud native Code owners

# Fallback cho những file không có rule cụ thể
* general-reviewer@example.com

# Tài liệu
*.md @teams/docs:random(1)

# Mã backend chung
*.ts @acme-engineering/backend-reviewers:least_busy(2)

# Vùng thanh toán đặc biệt; rule phía dưới ghi đè rule *.ts
/src/payments/ @acme-engineering/payment-reviewers:least_busy(2)

# Thay đổi contract gateway phải được nhóm payment và security xem
/src/payments/gateway.ts @acme-engineering/payment-reviewers:random(1) @acme-engineering/security-reviewers:all

# IaC và pipeline
*.tf @acme-engineering/platform-reviewers:least_busy(2)
/bitbucket-pipelines.yml @acme-engineering/platform-reviewers:all

# Cấu hình chọn reviewer phải do nhóm quản trị review
/.bitbucket/CODEOWNERS @acme-engineering/security-reviewers:all
/.bitbucket/teams.yaml @acme-engineering/security-reviewers:all
```

**Đây là cấu hình mẫu**, không phải các tài khoản/nhóm đã tồn tại. Để dùng thật, thay `acme-engineering`, tên group và email bằng danh tính đã xác minh. Nếu repository không có file TypeScript, Terraform hoặc pipeline, chỉ giữ các rule phục vụ codebase thực tế.

### Những điểm cần kiểm tra

1. Rule cho `src/payments/gateway.ts` nằm **sau** `*.ts` và `/src/payments/`; do đó nó được ưu tiên.
2. `*.md` áp dụng reviewer docs cho file Markdown, nhưng không làm fallback reviewer được thêm mặc định vào mọi PR sửa Markdown.
3. Rule cuối cho `.bitbucket/CODEOWNERS` và `teams.yaml` tạo cơ hội để nhóm bảo mật kiểm tra thay đổi cấu hình owner.
4. Đặt CODEOWNERS dưới version control không ngăn người có quyền sửa nó. Muốn bảo vệ việc thay đổi chính sách, phải kết hợp **branch restrictions**, **merge checks**, reviewer phù hợp và có thể các kiểm soát bổ sung theo rủi ro.
5. Nếu nhóm `payment-reviewers` hoặc `security-reviewers` thiếu thành viên đủ quyền, việc chọn reviewer có thể không đạt mong đợi. Luôn kiểm tra khi tạo PR.

## 6. Chọn reviewer từ workspace group

Khi dùng dạng `@workspace-slug/group-slug`, CODEOWNERS có thể quyết định **cách lấy thành viên** từ nhóm bằng hậu tố chiến lược.

| Cú pháp | Ý nghĩa |
| --- | --- |
| `@acme-engineering/backend-reviewers` | Mặc định: chọn ngẫu nhiên 1 người |
| `@acme-engineering/backend-reviewers:random` | Chọn ngẫu nhiên 1 người |
| `@acme-engineering/backend-reviewers:random(2)` | Chọn ngẫu nhiên 2 người |
| `@acme-engineering/backend-reviewers:least_busy` | Chọn 1 người có ít PR review đang mở nhất |
| `@acme-engineering/backend-reviewers:least_busy(3)` | Chọn 3 người có ít PR review đang mở nhất |
| `@acme-engineering/backend-reviewers:all` | Chọn toàn bộ thành viên phù hợp của nhóm |

**Ba chiến lược:**

- **`random(N)`**: lấy N người từ nhóm theo cách chọn ngẫu nhiên, hữu ích khi reviewer có cùng chuyên môn và có thể thay nhau.
- **`least_busy(N)`**: ưu tiên N người ít PR đang được giao review nhất theo chỉ số của hệ thống; chỉ số này không đo tổng độ phức tạp công việc hay lịch nghỉ phép.
- **`all`**: đề nghị tất cả thành viên nhóm review; hữu ích cho nhóm cực nhỏ hoặc cấu hình nhạy cảm, nhưng dễ tạo nhiều thông báo nếu nhóm lớn.

Nếu không ghi `(N)` cho `random` hoặc `least_busy`, giá trị mặc định là **1**. Không áp dụng `(N)` cho `all`. Chiến lược chọn reviewer **không bảo đảm** mọi người được chọn sẽ approve, cũng không có nghĩa `least_busy` luôn chọn người có chuyên môn nhất cho thay đổi.

### Workspace group và phân quyền

- Người hoặc nhóm có tên trong CODEOWNERS **không tự được cấp Read/Write/Admin**.
- Cần cấp membership và repository/project access phù hợp **trước** khi mong họ tham gia review.
- Người có quyền sửa CODEOWNERS không nhất thiết có quyền quản lý workspace group; nếu cần kiểm soát tập reviewer ngay trong repo, dùng `teams.yaml`.
- Khi nhân viên chuyển nhóm hoặc nghỉ việc, cập nhật group membership; sau đó kiểm tra owner rules và PR mới để tránh tài khoản không còn phù hợp.
- Đối với repository private chứa mã nhạy cảm, kiểm tra yêu cầu bảo mật trước khi thêm tài khoản bên ngoài vào nhóm reviewer.

## 7. Tự định nghĩa nhóm bằng .bitbucket/teams.yaml

Bitbucket Cloud cho phép khai báo các **team reviewer trong chính repository** bằng file `.bitbucket/teams.yaml`, nằm cạnh CODEOWNERS. Cách này đặc biệt hữu ích khi maintainer repo không có quyền tạo hoặc quản lý workspace group.

Ví dụ:

```yaml
# .bitbucket/teams.yaml
docs:
  contributors:
    - "@alice-docs"
    - "bob@example.com"
  reviews:
    strategy: random
    select: 1

payments:
  contributors:
    - "@pay-a"
    - "@pay-b"
    - "pay-c@example.com"
  reviews:
    strategy: least_busy
    select: 2

security:
  contributors:
    - "@security-a"
    - "security-b@example.com"
  reviews:
    strategy: all
```

**Lưu ý cú pháp YAML:**

- Mỗi key ở cấp đầu là **tên team**, ví dụ `docs`, `payments`, `security`.
- `contributors` là danh sách tài khoản qua email hoặc username Bitbucket.
- Username có dấu `@` phải **đặt trong dấu nháy** ở YAML, ví dụ `"@pay-a"`, để an toàn và đúng cú pháp.
- `reviews.strategy` là `random`, `least_busy` hoặc `all`.
- `reviews.select` là số reviewer chọn khi dùng `random` hoặc `least_busy`; không cần `select` với `all`.
- Tham chiếu team trong CODEOWNERS bằng `@teams/<team-name>`.

Ví dụ CODEOWNERS tương ứng:

```text
* @teams/docs
/src/payments/ @teams/payments
/src/payments/gateway.ts @teams/payments:all @teams/security:all
```

Rule `/src/payments/` dùng mặc định trong `teams.yaml` của team `payments`: chọn **2** người `least_busy`. Trong rule riêng cho gateway, hậu tố `:all` **ghi đè** chiến lược `least_busy` được định nghĩa trong `teams.yaml`. Chiến lược ở CODEOWNERS có **ưu tiên hơn** cấu hình mặc định của team.

**Đừng nhầm `@teams/payments` với workspace group `@acme-engineering/payment-reviewers`.** Cái đầu là nhóm khai báo trong file của repository; cái sau là nhóm do workspace quản lý. Việc sửa `teams.yaml` phải qua PR như thay đổi khác; người review cấu hình cần kiểm tra xem có thêm người không được phép hay giảm mức kiểm soát ở những đường dẫn nhạy cảm.

## 8. Tạo, commit và kích hoạt cấu hình

Thực hiện trên **repository thực hành** bạn có quyền sửa và được phép mở PR. Ví dụ hệ thống dùng nhánh đích `main`.

### Bước 1 — Tạo nhánh cấu hình

```bash
git clone <URL-clone-thuc-te-tu-Bitbucket>
cd checkout-api
git fetch origin
git switch main
git pull --ff-only origin main

git switch -c chore/REV-101-codeowners
mkdir -p .bitbucket
```

`git clone` là ví dụ: thay placeholder bằng URL thực tế. Lệnh `mkdir -p` hoạt động trên Unix/Git Bash; trong PowerShell có thể dùng `New-Item -ItemType Directory -Force .bitbucket`. Không ghi đè cấu hình đang tồn tại; nếu repo đã có `CODEOWNERS` hoặc `teams.yaml`, đọc và sửa bằng PR theo chính sách nhóm.

### Bước 2 — Tạo file CODEOWNERS

Tạo `.bitbucket/CODEOWNERS` bằng trình soạn thảo, ví dụ đơn giản:

```text
* core-owner@example.com
/src/payments/ @acme-engineering/payment-reviewers:least_busy(2)
/docs/ @teams/docs:random(1)
/.bitbucket/CODEOWNERS @acme-engineering/security-reviewers:all
/.bitbucket/teams.yaml @acme-engineering/security-reviewers:all
```

Nếu dùng `@teams/docs`, tạo `.bitbucket/teams.yaml` theo mục 7. Kiểm tra các nhóm và username đã tồn tại và có quyền repo; không commit cấu hình có email khách hàng hay người ngoài tổ chức chỉ để thử nghiệm.

### Bước 3 — Kiểm tra file trước commit

```bash
git status --short
git diff --check
git add .bitbucket/CODEOWNERS .bitbucket/teams.yaml
git diff --cached --stat
git diff --cached
git commit -m "chore: define path-based code reviewers"
git push -u origin chore/REV-101-codeowners
```

Chỉ `git add ...teams.yaml` khi file đó có thật; nếu không dùng custom team, bỏ đường dẫn khỏi lệnh. Kiểm tra đầy đủ diff, thứ tự pattern và danh tính reviewer. Không thêm scripts/token hoặc thông tin cá nhân không cần thiết vào cấu hình.

### Bước 4 — Mở PR cấu hình vào main

Từ Bitbucket Cloud:

1. Chọn repository → **Pull requests → Create pull request**.
2. Source: `chore/REV-101-codeowners`; destination: `main`.
3. Mô tả phạm vi đường dẫn, owner mới, chiến lược chọn reviewer và cách rollback cấu hình.
4. **Chọn reviewer thủ công** (ví dụ maintainer/security owner) cho PR đầu tiên; `main` chưa có phiên bản CODEOWNERS mới nên không dùng rule mới để tự gán.
5. Chạy CI nếu có, đảm bảo merge checks và review đạt yêu cầu.
6. Merge vào `main` khi được phép, xác minh đúng file xuất hiện tại `main:.bitbucket/CODEOWNERS` và `main:.bitbucket/teams.yaml`.

### Bước 5 — Mở PR mới để kiểm tra tính năng

Tạo một PR **mới sau khi cấu hình đã nằm trên nhánh đích**, ví dụ sửa `src/payments/timeout.ts` hoặc `docs/guide.md`. Khi mở PR, kiểm tra reviewer được đề xuất/chọn đúng theo owner rule.

**Không chỉ push thêm commit vào PR bootstrap để “test” CODEOWNERS mới**, vì cấu hình vẫn chưa nằm ở destination branch. Nếu PR đã mở từ trước khi file owner được cập nhật, cách rõ ràng nhất để xác minh là tạo **PR mới** sau khi cấu hình đã có ở nhánh đích.

## 9. Thử nghiệm luật khớp bằng bảng kiểm

Sau khi merge CODEOWNERS vào `main`, dùng repository thực hành để tạo các PR nhỏ thay đổi đúng file. Bạn không cần chỉnh sửa production hay tạo dữ liệu bí mật; có thể dùng tài liệu hoặc file code test.

| Kịch bản thử | Thay đổi trong PR | Reviewer dự kiến | Cần xác minh |
| --- | --- | --- | --- |
| Fallback | `README.md` khi chưa có rule Markdown ghi đè | Owner mặc định ở rule `*` | PR chọn owner chung |
| Path-specific | `src/payments/timeout.ts` | Nhóm payment theo chiến lược chỉ định | Số người, danh tính, quyền repo |
| File ghi đè | `src/payments/gateway.ts` | Owner trên rule gateway cuối | Không tự cộng owner ở rule `*.ts` trước đó |
| Hỗn hợp | `docs/guide.md` và `src/payments/timeout.ts` | Hợp các reviewer từ hai rule thắng | Không bỏ sót nhóm chuyên môn |
| Đổi CODEOWNERS | `.bitbucket/CODEOWNERS` | Security/config reviewer trong **bản cấu hình trên main** | Không dùng bản đang sửa trong source |
| Thêm team | `.bitbucket/teams.yaml` | Owner cấu hình được quy định trên main | Có reviewer kiểm soát membership mới |
| Target khác main | PR vào `release/1.x` | Rules từ `release/1.x` | Không mặc định áp dụng rules main |

**Lưu ý khi kiểm thử:** `random` có thể chọn người khác giữa các PR, vì vậy chỉ cần xác minh người được chọn thuộc nhóm phù hợp và số lượng đúng theo điều kiện thực tế. Nếu có default reviewers, họ sẽ xuất hiện **cùng** các reviewer từ CODEOWNERS; đừng coi đó là lỗi vì “quá nhiều” reviewer.

### Bảng đối chiếu rule như test case

Giả sử có:

```text
* general@example.com
*.ts @teams/backend
/src/payments/ @teams/payments
/src/payments/gateway.ts @teams/payments:all security@example.com
```

| File | Rule thắng |
| --- | --- |
| `README.md` | `*` |
| `src/catalog/item.ts` | `*.ts` |
| `src/payments/service.ts` | `/src/payments/` |
| `src/payments/gateway.ts` | `/src/payments/gateway.ts` |

Nếu hệ thống cho kết quả khác dự kiến, kiểm tra file CODEOWNERS ở **nhánh đích**, thứ tự rule, đường dẫn thực tế và tài khoản/nhóm được tham chiếu trước khi kết luận parser bị lỗi.

## 10. Code owners có bắt buộc approve hay không?

**Không mặc định.** Mục tiêu cốt lõi của CODEOWNERS trong Bitbucket Cloud là **tự chọn/thêm reviewer** thích hợp khi tạo PR. Có tên trong CODEOWNERS **không đồng nghĩa** rằng:

- Người đó đã approve.
- Người đó có quyền Write hoặc Admin.
- Nhánh được tự bảo vệ.
- PR sẽ bị chặn nếu không có đúng người code owner approve.
- Build/test sẽ tự chạy hoặc tự pass.
- Thay đổi an toàn để deploy production.

Theo tài liệu Atlassian, **Default reviewers và Code owners là hai nguồn cộng thêm reviewer**. Các **merge checks** cần cấu hình riêng để kiểm soát số approval, build, task và các điều kiện được hỗ trợ; tính năng **bắt buộc thực thi** một số kiểm tra phụ thuộc gói và cài đặt. Không tuyên bố rằng Code owners tự tạo quy tắc “mọi file nhạy cảm phải được chính owner đó duyệt” nếu chưa có cơ chế kiểm tra tương ứng.

### Ví dụ chính sách review đầy đủ

| Thành phần | Cách cấu hình | Giá trị |
| --- | --- | --- |
| CODEOWNERS | `/src/payments/ @acme-engineering/payment-reviewers:least_busy(2)` | PR có file payment được mời đúng chuyên môn |
| Default reviewers | Repository settings → Default reviewers | Maintainer chung có mặt trên mọi PR |
| Branch restrictions | Bảo vệ `main`, hạn chế direct push | Thay đổi đi qua PR |
| Merge checks | Yêu cầu review, task được xử lý và CI theo khả năng gói | Chỉ merge khi đạt điều kiện được hỗ trợ |
| Pipelines | Test/build trên PR và commit mới nhất | Chứng minh thay đổi đáp ứng kiểm tra kỹ thuật |
| Vận hành | Quy trình release, secret management, webhook/runner permission | Không đánh đồng merge với triển khai |

Nếu tổ chức có yêu cầu pháp lý hoặc bảo mật buộc **đúng owner** phải approve từng file, cần đánh giá liệu **merge checks có sẵn** đáp ứng được không; nếu không, thiết kế thêm **custom merge check/ứng dụng** được phê duyệt hoặc quy trình review kiểm soát phù hợp. Không suy diễn từ một trường reviewer tự động rằng chính sách đó đã được thực thi.

## 11. Quản lý thay đổi CODEOWNERS an toàn

CODEOWNERS ảnh hưởng người được mời review các thay đổi sau này; do đó đây là **cấu hình quản trị mã nguồn**, không đơn thuần file thông tin.

### Quy tắc duy trì

1. Có **owner quản trị** cho `.bitbucket/CODEOWNERS` và `teams.yaml`.
2. Với file hạ tầng, bảo mật, auth, thanh toán, deployment và CI/CD, gán reviewer chuyên môn rõ ràng.
3. Đặt fallback `*` ở đầu; đưa rule càng cụ thể xuống dưới.
4. Tránh workspace group quá rộng với `:all` khiến PR bị gửi cho hàng chục người.
5. Kiểm tra group membership và danh tính khi onboarding/offboarding; không để email cũ hoặc tài khoản không có access.
6. Không dùng CODEOWNERS làm nơi chia sẻ token, credentials, nội dung production hoặc danh sách email người ngoài không được phép.
7. Review thay đổi file cấu hình bởi maintainer và nhóm có trách nhiệm; bảo vệ nhánh đích bằng quyền và merge checks phù hợp.
8. Khi đổi cấu trúc thư mục, chuyển module hoặc đổi tên file, cập nhật rule và thêm bài thử khớp mới.
9. Trên các nhánh bảo trì dài hạn như `release/1.x`, kiểm tra CODEOWNERS **đang có trên chính nhánh đích đó**.
10. Ghi rõ mục tiêu: tự mời người có chuyên môn, giảm review sai người, không tự động bỏ trách nhiệm của author hay QA.

### Quy trình cập nhật mẫu

```mermaid
flowchart LR
    CHANGE["Đổi phạm vi module hoặc nhân sự"] --> INVENTORY["Kiểm tra path/group/owner"]
    INVENTORY --> EDIT["Sửa CODEOWNERS / teams.yaml trên branch"]
    EDIT --> REVIEW["PR cấu hình có reviewer thủ công phù hợp"]
    REVIEW --> MERGE["Merge vào nhánh đích"]
    MERGE --> VERIFY["PR mới thử các đường dẫn liên quan"]
    VERIFY --> DOC["Cập nhật hướng dẫn và owner"]
```

Khi có nhân sự nghỉ việc, thu hồi quyền tài khoản/nhóm theo quy trình identity **không phụ thuộc** vào việc cập nhật CODEOWNERS; chỉ cập nhật CODEOWNERS không vô hiệu hóa tài khoản hoặc access token.

## 12. Lỗi thường gặp và cách xử lý

| Hiện tượng | Khả năng cao | Cách kiểm tra và sửa |
| --- | --- | --- |
| PR mới không thêm reviewer | Không có `.bitbucket/CODEOWNERS` trên **destination branch** | Mở file trên nhánh đích; merge cấu hình rồi tạo PR mới |
| File tên `.github/CODEOWNERS` | Dùng vị trí của nền tảng khác | Chuyển sang `.bitbucket/CODEOWNERS` qua PR |
| Quy tắc trông đúng nhưng owner chung xuất hiện thay vì owner chuyên biệt | Rule `*` đặt phía dưới | Đưa fallback lên đầu, rule cụ thể xuống cuối |
| Kỳ vọng rule đầu và rule cuối cùng cho **một file** đều được thêm | Hiểu sai precedence | Ghi nhiều owner trên cùng rule thắng |
| PR sửa nhiều file chỉ được báo một nhóm | File/path không khớp hoặc danh tính chưa đúng | Kiểm tra từng file và last-match rule; xem nhóm |
| `!docs/generated/*` không hoạt động | Negation `!` không được hỗ trợ | Tổ chức lại các rule có phạm vi rõ, kiểm thử bằng PR |
| `file[0-9].ts` không hoạt động | Character range `[ ]` không được hỗ trợ | Dùng pattern được hỗ trợ hoặc rule tường minh |
| `@payment-reviewers` không được hiểu là workspace group | Thiếu workspace slug | Dùng `@acme-engineering/payment-reviewers` với slug thực |
| `@teams/payments` không chọn ai | Team không được định nghĩa, `teams.yaml` sai hoặc người dùng không có quyền | Xem `.bitbucket/teams.yaml` trên nhánh đích, cú pháp và contributors |
| `teams.yaml` báo lỗi parsing | `@username` không được quote hoặc sai indent | Dùng chuỗi YAML `"@username"` và đúng cấp `contributors/reviews` |
| Nhóm có 20 thành viên và PR có 20 reviewers | Dùng `:all` trên nhóm quá lớn | Chọn `least_busy(N)`/`random(N)` nếu phù hợp |
| CODEOWNERS vừa sửa trên feature branch nhưng chưa có tác dụng | Cấu hình đọc từ destination | Merge cấu hình đã review vào destination, tạo PR thử **mới** |
| Default reviewers vẫn xuất hiện | Default reviewers **cộng thêm** với Code owners | Kiểm tra cài đặt default reviewers, không xem là ghi đè |
| Owner được thêm nhưng không thể review | Tài khoản thiếu quyền repo, bị vô hiệu hóa hoặc không đúng danh tính | Kiểm tra group membership, quyền Read và username/email |
| Có Code owners nhưng PR vẫn được merge thiếu approval | Code owners không tự là merge check bắt buộc | Cấu hình và xác minh merge checks/branch restrictions thích hợp |
| Reviewer được chọn khác lần trước | `random` hoặc `least_busy` có tính biến động | Xác minh người được chọn thuộc nhóm hợp lệ, không khóa vào tên cố định |

## 13. Bài thực hành: định tuyến reviewer theo vùng mã

**Bối cảnh:** Nhóm Commerce dùng repository `checkout-api` tại workspace `acme-engineering`. Codebase có ba vùng:

- `src/payments/`: cổng thanh toán, timeout, retry.
- `src/catalog/`: tra cứu sản phẩm.
- `infra/`: Terraform và Bitbucket Pipelines.
- `docs/`: tài liệu kỹ thuật.

Reviewer mong muốn: backend maintainer cho TypeScript chung, nhóm payment cho logic payment, nhóm platform cho Terraform và pipeline, nhóm security cho gateway nhạy cảm và cấu hình chủ sở hữu.

### Nhiệm vụ

1. Đề xuất vị trí chuẩn của CODEOWNERS trong Bitbucket Cloud.
2. Viết ít nhất 6 rule: fallback, Markdown, TypeScript, payment, gateway nhạy cảm, Terraform và CODEOWNERS/teams.yaml.
3. Dùng ít nhất một email, một `@username`, một workspace group và một `@teams/name`.
4. Tạo `teams.yaml` với nhóm `docs` và `payments`; dùng chiến lược khác nhau.
5. Giải thích **vì sao thứ tự rule quan trọng** cho `src/payments/gateway.ts`.
6. Tạo PR bootstrap, xác nhận chủ thể review theo cấu hình **đang có trên nhánh đích**.
7. Sau khi merge, mở PR **mới** chỉ sửa `src/payments/timeout.ts`; kiểm tra reviewer được chọn.
8. Mở PR thứ hai sửa cả `docs/guide.md` và `infra/main.tf`; kiểm tra nhóm reviewer từ **hai rule thắng**.
9. Thử thay rule fallback `*` xuống cuối file trong nhánh thực hành để dự đoán lỗi, rồi sửa lại trước khi merge.
10. Giải thích vì sao CODEOWNERS không đủ để bắt buộc đúng owner approve khi merge.

### Đáp án tham khảo

Ví dụ `.bitbucket/CODEOWNERS`:

```text
* general@example.com
*.md @teams/docs:random(1)
*.ts @backend-maintainer
/src/payments/ @teams/payments:least_busy(2)
/src/payments/gateway.ts @teams/payments:all security@example.com
*.tf @acme-engineering/platform-reviewers:random(2)
/bitbucket-pipelines.yml @acme-engineering/platform-reviewers:all
/.bitbucket/CODEOWNERS @acme-engineering/security-reviewers:all
/.bitbucket/teams.yaml @acme-engineering/security-reviewers:all
```

Ví dụ `.bitbucket/teams.yaml`:

```yaml
docs:
  contributors:
    - "@docs-a"
    - "docs-b@example.com"
  reviews:
    strategy: random
    select: 1

payments:
  contributors:
    - "@payment-a"
    - "@payment-b"
    - "payment-c@example.com"
  reviews:
    strategy: least_busy
    select: 2
```

Với `src/payments/gateway.ts`, rule riêng phía cuối gán **toàn nhóm payments và security@example.com**, không mặc nhiên cộng thêm `@backend-maintainer`. Với PR đổi `docs/guide.md` và `infra/main.tf`, Bitbucket xét từng file và tổng hợp reviewer từ hai rule thắng. Kết quả cuối cùng phụ thuộc tài khoản/nhóm hợp lệ và quyền repo của họ.

### Tiêu chí đạt bài

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| Đúng vị trí file | `.bitbucket/CODEOWNERS` có trên nhánh đích |
| Đúng cú pháp | Mỗi rule gồm pattern và owner trên cùng dòng; không dùng `!` hoặc `[ ]` |
| Thứ tự đúng | Fallback trước, rule cụ thể sau; demo gateway |
| Đúng danh tính | Email, username, workspace group và team refs hợp lệ |
| teams.yaml hợp lệ | `contributors` và `reviews` được khai báo đúng, username có dấu nháy |
| Hiểu chiến lược | Giải thích `random(N)`, `least_busy(N)` và `all` |
| Kiểm thử đúng | Tạo PR mới sau khi config nằm trên destination |
| Phân biệt bảo vệ | Chỉ ra merge checks/branch restrictions khác Code owners |

### Câu hỏi tự kiểm tra

1. Tại sao file `CODEOWNERS` đặt ở gốc hoặc trong `.github` không được dùng như cấu hình Bitbucket Cloud tích hợp sẵn?
2. Nếu `*` nằm sau `*.ts`, điều gì xảy ra với file TypeScript?
3. Làm sao buộc **cùng một rule thắng** mời cả owner payment và security?
4. Vì sao PR thay đổi hai file khác nhau có thể thêm reviewer từ hai rule khác nhau?
5. `@acme-engineering/payments` khác `@teams/payments` thế nào?
6. Khi `@workspace/group` không ghi chiến lược, Bitbucket chọn bao nhiêu người và theo cách nào?
7. Trong `teams.yaml`, vì sao `"@alice"` cần được quote?
8. Nếu team có `reviews.strategy: least_busy` và `select: 2`, thêm `:all` trong CODEOWNERS có tác dụng gì?
9. Vì sao một PR chỉ thêm CODEOWNERS trên source branch chưa tự dùng rule mới để gán reviewer?
10. CODEOWNERS có cấp Read/Write cho người được nêu tên hay không?
11. Vì sao Default reviewers và Code owners vẫn có thể cùng thêm reviewer vào PR?
12. Tại sao cần branch restrictions và merge checks ngay cả khi CODEOWNERS đã hoạt động?

## 14. Tài liệu tham khảo chính thức

- [Atlassian — Set up and use code owners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/): đường dẫn `.bitbucket/CODEOWNERS`, cú pháp path/owner, ưu tiên rule, chiến lược chọn, `teams.yaml` và cách đọc từ nhánh đích.
- [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/): luồng reviewer, approval và cách Default reviewers cộng thêm với Code owners.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): cài đặt default reviewers và điều kiện merge.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): approval, build, task và phạm vi thực thi merge checks.
- [Atlassian — Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/): quản lý workspace group và thành viên.
- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): quyền repo cần có để tham gia review.
- [Atlassian Blog — Automatically assign code owners as pull request reviewers](https://www.atlassian.com/blog/bitbucket/code-owners): ví dụ chính thức về Code owners tích hợp trong Bitbucket Cloud.

> **Ghi nhớ:** Trên Bitbucket Cloud, hãy đặt `.bitbucket/CODEOWNERS` ở gốc repository; khai báo `pattern owner...` với **dòng khớp cuối được ưu tiên**, sử dụng `@workspace/group` hoặc `@teams/team` khi cần phân phối reviewer. Cấu hình luôn được đọc từ **nhánh đích của PR**. Code owners giúp mời đúng người review, còn **quyền, approvals, merge checks, CI/CD và bảo mật** vẫn phải được quản lý riêng.
