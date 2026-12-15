# Phân biệt Git, dịch vụ lưu trữ kho mã và nền tảng cộng tác

Khi bắt đầu làm việc nhóm, người học thường gặp ba cách nói: “dùng Git”, “đẩy mã lên Bitbucket” và “tạo pull request để review”. Ba hoạt động này liên quan với nhau nhưng thuộc **ba lớp chức năng khác nhau**. Phân biệt đúng giúp nhóm biết công việc nào thực hiện trên máy cá nhân, công việc nào cần máy chủ và công việc nào cần quy trình cộng tác.

Trong mô-đun **Bitbucket**, chúng ta sẽ sử dụng Git để quản lý lịch sử mã nguồn, sử dụng kho mã từ xa để đồng bộ công việc và sử dụng các tính năng của Bitbucket để phối hợp qua workspace, repository, phân quyền, branch, pull request (PR), code review, merge checks, Pipelines, webhook và runner.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của **Git**, **dịch vụ lưu trữ kho mã Git** và **nền tảng cộng tác phát triển phần mềm**, đồng thời chỉ ra phần giao nhau của chúng.
2. Phân biệt `commit`, `branch`, `merge`, `push`, `fetch` là thao tác Git với pull request, reviewer, quyền truy cập và merge checks là chức năng do nền tảng cung cấp.
3. Mô tả luồng làm việc của hai lập trình viên với Bitbucket: chỉnh sửa cục bộ → đẩy nhánh → mở PR → review, kiểm thử → hợp nhất.
4. Chọn đúng lớp công cụ khi cần chia sẻ mã, bảo vệ nhánh chính, tự động kiểm thử hoặc tích hợp hệ thống khác.

## 2. Ba lớp chức năng: Git → lưu trữ → cộng tác

| Lớp | Bản chất | Giải quyết câu hỏi | Ví dụ | Không nên hiểu nhầm |
| --- | --- | --- | --- | --- |
| **Git** | Hệ thống quản lý phiên bản phân tán (distributed version control system) | “Mã đã thay đổi như thế nào, ai tạo commit nào, tạo/ghép nhánh ra sao?” | `git init`, `git add`, `git commit`, `git log`, `git switch`, `git merge` | Cài Git không tự tạo workspace, trang PR, reviewer hay CI/CD. |
| **Dịch vụ lưu trữ kho mã Git** | Cung cấp kho Git từ xa có thể truy cập qua mạng, thường kèm xác thực, phân quyền và vận hành máy chủ | “Nhóm đặt kho chung ở đâu; ai được đọc và đẩy commit?” | Git server tự quản, kho Git trên Bitbucket/GitHub/GitLab | `origin` chỉ là tên remote do Git đặt trong cấu hình, không phải tên một dịch vụ. |
| **Nền tảng cộng tác** | Kết hợp lưu trữ kho mã với quản trị nhóm và quy trình phát triển | “Ai được duyệt, khi nào được merge, chạy kiểm thử ở đâu và theo dõi thay đổi thế nào?” | Bitbucket Cloud, Bitbucket Data Center, GitHub, GitLab | Pull request và phần bình luận của review không phải đối tượng gốc của Git. |

Các lớp **có quan hệ bao hàm về dịch vụ nhưng không đồng nhất về khái niệm**. Bitbucket là một nền tảng cộng tác có cung cấp lưu trữ Git; còn Git là công nghệ quản lý phiên bản được dùng bên dưới. Một máy chủ Git tối giản vẫn có thể đáp ứng nhu cầu đồng bộ mã mà không có giao diện PR. Ngược lại, một nền tảng cộng tác thường bao gồm cả lưu trữ, phân quyền, giao diện review và khả năng tích hợp tự động hóa.

```mermaid
flowchart LR
    A["Máy lập trình viên A<br/>Git và kho cục bộ"]
    B["Máy lập trình viên B<br/>Git và kho cục bộ"]
    R["Kho Git từ xa<br/>lưu commit, branch, tag"]
    P["Bitbucket<br/>PR, review, quyền, merge checks"]
    C["Pipelines / runner<br/>build, test, deploy"]
    I["Webhook / tích hợp<br/>Jira và hệ thống khác"]
    A <-->|"git push / git fetch"| R
    B <-->|"git push / git fetch"| R
    R --- P
    P --> C
    P --> I
```

Trong sơ đồ, kho Git từ xa là **thành phần được Bitbucket lưu trữ**; ô Bitbucket thể hiện các dịch vụ cộng tác bao quanh kho đó. Sơ đồ tách chúng ra để nhìn rõ trách nhiệm từng lớp, không ngụ ý phải có hai hệ thống máy chủ độc lập.

## 3. Git thực sự làm gì?

### 3.1. Kho Git cục bộ là nơi tạo lịch sử

Git lưu phiên bản của dự án dưới dạng các **commit** liên kết với nhau. Mỗi commit ghi nhận một trạng thái của tệp và tham chiếu tới commit cha; `branch` là một tham chiếu có thể di chuyển tới commit. Nhờ vậy, lập trình viên có thể làm việc trên nhánh tính năng, xem khác biệt, hoàn tác hoặc hợp nhất lịch sử mà không phải gửi từng bản sao thư mục qua lại.

Một chuỗi thao tác đơn giản, chưa cần đăng nhập Bitbucket:

```bash
mkdir demo-git
cd demo-git
git init -b main
echo "# Demo Git" > README.md
git add README.md
git commit -m "Khởi tạo dự án"
git log --oneline
```

Lệnh `git commit` tạo commit **trong kho cục bộ**. Chưa có lệnh `git push` thì commit mới chưa được gửi tới máy chủ; nếu chưa khai báo remote, kho này vẫn hoạt động bình thường. Lệnh commit cần Git có cấu hình tên và email tác giả từ trước; tên/email trong metadata không tự chứng minh danh tính người tạo commit.

Những thao tác cốt lõi của Git gồm:

- **Theo dõi thay đổi:** `git status`, `git diff`, `git add`, `git commit`.
- **Quản lý lịch sử và nhánh:** `git log`, `git branch`, `git switch`, `git merge`, `git rebase`.
- **Trao đổi với kho khác:** `git clone`, `git fetch`, `git pull`, `git push`.
- **Đánh dấu phiên bản:** `git tag` (tag chỉ xuất hiện trên remote khi được đẩy lên nếu chưa có ở đó).

Git là hệ thống **phân tán**: một bản clone thông thường có kho đối tượng và lịch sử riêng, đủ để tạo commit và đọc phần lịch sử đã tải về khi mất mạng. Git không bắt buộc có máy chủ trung tâm; tuy nhiên, nhóm thường chọn một remote chung để điều phối công việc.

### 3.2. Local branch, remote-tracking branch và remote

Ba khái niệm dễ bị trộn lẫn:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Nhánh cục bộ | `main`, `feat/validate-cart` | Tham chiếu nhánh trong máy của người đang làm. |
| Nhánh theo dõi remote | `origin/main` | Tham chiếu cục bộ phản ánh trạng thái nhánh từ remote sau lần fetch gần nhất; không phải “nhánh đang chạy trên máy chủ”. |
| Remote | `origin` | Tên cấu hình trỏ tới địa chỉ kho khác, thường dùng với `fetch`/`push`; có thể đặt tên khác `origin`. |

`git fetch origin` cập nhật các tham chiếu theo dõi remote mà không tự hợp nhất vào nhánh đang làm. `git pull` thực hiện fetch rồi tích hợp thay đổi (merge hoặc rebase tùy cấu hình/tùy chọn). `git push` gửi các đối tượng/tham chiếu phù hợp lên remote nếu được máy chủ cho phép; thao tác này **không tự đồng nghĩa với code review hoặc phát hành**.

## 4. Dịch vụ lưu trữ kho mã cung cấp gì?

Để nhiều người trao đổi commit, nhóm cần một địa chỉ kho Git chung có thể truy cập qua **SSH hoặc HTTPS**. Dịch vụ lưu trữ xử lý nhiều nhu cầu vận hành mà Git chạy trên máy cá nhân không tự giải quyết:

- **Khả dụng và lưu trữ:** duy trì kho từ xa, hệ thống máy chủ, sao lưu và khả năng phục hồi theo phương án vận hành của nhà cung cấp/đơn vị quản trị.
- **Xác thực và cấp quyền:** kiểm tra người dùng/khóa/token nào được đọc hoặc ghi kho; thiết lập phạm vi quyền theo repository, project hoặc nhóm tùy sản phẩm.
- **Chia sẻ địa chỉ kho:** giúp cả nhóm clone và đồng bộ cùng một kho; hỗ trợ quy ước về nhánh hoặc tag chung.
- **Vận hành mạng:** tiếp nhận yêu cầu `clone`, `fetch` và `push` qua các giao thức được hỗ trợ.

Ví dụ URL của một kho trên Bitbucket Cloud:

```text
git@bitbucket.org:acme-eng/checkout-api.git
https://bitbucket.org/acme-eng/checkout-api.git
```

`acme-eng` và `checkout-api` chỉ là **tên giả định** cho ví dụ. URL đầu dùng SSH; URL sau dùng HTTPS. Việc sử dụng được mỗi URL phụ thuộc vào quyền truy cập và phương thức xác thực đã cấu hình. Tạo kho private ngăn truy cập công khai theo chính sách dịch vụ, nhưng không thay thế quản lý quyền, bảo vệ bí mật hay sao lưu có kiểm chứng.

Git tự nó không yêu cầu Bitbucket: nhóm vẫn có thể vận hành một kho “bare” trên máy chủ có SSH hoặc đồng bộ qua các cơ chế Git khác. Điểm khác biệt là **dịch vụ lưu trữ** làm cho kho đó có địa chỉ, quyền truy cập và vận hành ổn định cho cả nhóm.

## 5. Bitbucket bổ sung lớp cộng tác như thế nào?

Trong bối cảnh mô-đun này, Bitbucket đóng vai trò **nền tảng cộng tác phát triển**. Ngoài lưu trữ commit Git, Bitbucket tổ chức con người, quy tắc hợp nhất mã và tự động hóa quy trình.

| Nhu cầu của nhóm | Vai trò của Bitbucket | Ranh giới với Git |
| --- | --- | --- |
| Tổ chức nhiều sản phẩm/đội | Bitbucket Cloud tổ chức tài nguyên theo **workspace → project → repository**. | `git init` không tạo workspace hay project. |
| Kiểm soát ai được đọc/ghi | Quyền truy cập repository, project, nhóm và giới hạn thao tác trên branch. | Máy chủ/nền tảng thực thi quyền; Git client chỉ gửi yêu cầu. |
| Đề nghị đưa nhánh vào nhánh chính | **Pull request** với nhánh nguồn, nhánh đích, tiêu đề, mô tả, reviewer và thảo luận. | Git có `merge` nhưng không có đối tượng PR chuẩn. |
| Kiểm tra trước khi merge | **Code review, branch restrictions, merge checks** như yêu cầu approval hoặc kết quả build tùy cấu hình. | Git không có bộ quy tắc bắt buộc reviewer mặc định. |
| Tự động build/test/deploy | **Bitbucket Pipelines** trên Bitbucket Cloud; runner có thể thực thi công việc trong hạ tầng tự quản theo cấu hình. | Git không tự khởi chạy pipeline khi commit. |
| Báo cho hệ thống bên ngoài | **Webhook, API, tích hợp Jira hoặc công cụ CI/CD**. | Đây là sự kiện/tính năng của dịch vụ, không phải lệnh Git. |

### 5.1. Workspace, project và repository không phải branch

Trong **Bitbucket Cloud**, workspace là không gian sở hữu và tổ chức các project/repository; project giúp nhóm các repository theo hệ thống hoặc mục đích; repository là đơn vị chứa kho Git và cấu hình liên quan. Ví dụ:

```text
Workspace: acme-eng
└── Project: PAYMENTS
    ├── Repository: checkout-api
    └── Repository: billing-worker
```

Nhánh `main` hay `feat/validate-cart` tồn tại **bên trong một Git repository**, không nằm cùng cấp với workspace/project. Không nên coi project trong giao diện Bitbucket là đồng nghĩa với một thư mục Git hoặc một branch.

**Lưu ý về phiên bản:** Bitbucket Cloud là dịch vụ do Atlassian vận hành; Bitbucket Data Center là sản phẩm tự quản trị hạ tầng với mô hình quản trị và khả năng tích hợp có những điểm khác. Bitbucket Pipelines là dịch vụ CI/CD tích hợp của **Bitbucket Cloud**; không nên mặc nhiên áp dụng chỉ dẫn bật Pipelines của Cloud cho một máy chủ Data Center. Quyền, menu thiết lập và các merge checks cụ thể cũng có thể phụ thuộc sản phẩm, gói dịch vụ và chính sách của tổ chức.

### 5.2. Pull request là quy trình cộng tác, không phải lệnh Git

PR thường gồm một nhánh nguồn và nhánh đích, bản diff cần xem xét, người review, nhận xét, yêu cầu sửa đổi và trạng thái kiểm thử. Nhóm có thể yêu cầu đủ số người phê duyệt, hoàn thành task review hoặc build thành công trước khi merge, tùy cấu hình và quyền quản trị.

Điểm quan trọng: **nội dung commit/branch được lưu trong Git; nhận xét, approval, trạng thái PR và cấu hình merge checks do Bitbucket quản lý**. Vì vậy, `git clone` mang lịch sử Git về máy nhưng không phải thao tác sao chép toàn bộ lịch sử bình luận của pull request. Một PR có thể được merge bằng thao tác trên giao diện, nhưng thao tác Git tương ứng vẫn là thay đổi lịch sử và tham chiếu nhánh trong kho.

**Branch restrictions** và **merge checks** cũng không hoàn toàn giống nhau. Restrictions có thể giới hạn **ai được push/merge vào nhánh nào**; merge checks xác định **điều kiện phải đạt khi merge PR**. Nếu nhánh được bảo vệ để tránh push trực tiếp, lập trình viên sẽ đẩy lên nhánh riêng rồi mở PR. Chỉ “đề nghị mọi người review” mà không cấu hình chính sách phù hợp chưa tạo ra cơ chế kiểm soát bắt buộc.

### 5.3. Pipelines, runner và webhook ở đâu trong kiến trúc?

- **Pipelines:** quy định các bước build, test hoặc deploy bằng file `bitbucket-pipelines.yml` được lưu trong repository; Bitbucket Cloud đọc cấu hình và điều phối chạy theo trigger được cấu hình.
- **Runner:** một phương án dùng môi trường thực thi do nhóm tự vận hành cho các job Pipelines phù hợp, chẳng hạn khi cần kết nối tài nguyên nội bộ; runner không thay thế kho Git hay pull request.
- **Webhook:** khi sự kiện xảy ra (ví dụ push hoặc cập nhật PR), Bitbucket gửi HTTP request tới endpoint đã cấu hình. Webhook là cơ chế thông báo/tích hợp; endpoint nhận cần xác thực và xử lý sự kiện phù hợp, không nên tin mọi request đến.

Một ví dụ CI đơn giản cho dự án Node.js trên **Bitbucket Cloud** (giả sử repository có `package-lock.json` và script `npm test`):

```yaml
# bitbucket-pipelines.yml tại thư mục gốc repository
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Run unit tests
          script:
            - npm ci
            - npm test
```

File này là mã cấu hình được Git theo dõi; **dịch vụ Pipelines** mới là nơi tiếp nhận sự kiện và chạy công việc. Để dùng được, nhóm phải kích hoạt/cấu hình Pipelines, có quyền thích hợp và đáp ứng các điều kiện thực thi của workspace. Build xanh cũng không tự động đồng nghĩa đã review đủ hoặc được phép merge; chính sách PR quyết định mối liên hệ giữa các trạng thái.

## 6. Ví dụ xuyên suốt: hai người làm tính năng giỏ hàng

Giả sử đội phát triển có repository riêng tư `checkout-api`, nhánh chính `main` và quy định các thay đổi tính năng phải được review trước khi hợp nhất.

**Bước 1 — Quản trị viên chuẩn bị trên Bitbucket.** Tổ chức repository trong project `PAYMENTS` của workspace `acme-eng`, cấp quyền cho hai thành viên, cấu hình bảo vệ `main` và quy tắc merge theo yêu cầu của nhóm. Đây là phần của **dịch vụ/nền tảng**, không thể hoàn thành chỉ bằng `git init`.

**Bước 2 — Lập trình viên A làm việc bằng Git.** Sau khi đã cấu hình quyền SSH, A chạy:

```bash
git clone git@bitbucket.org:acme-eng/checkout-api.git
cd checkout-api
git switch -c feat/validate-cart

# Sau khi chỉnh sửa và lưu các tệp của tính năng:
git status
git add .
git commit -m "Validate cart before checkout"
git push -u origin feat/validate-cart
```

`git clone` tải kho về máy; `git switch -c` tạo nhánh cục bộ; `git commit` lưu thay đổi **tại máy A**; `git push` mới cập nhật kho từ xa và thiết lập upstream cho nhánh này. Dòng chú thích về chỉnh sửa tệp là thao tác do người học tự thực hiện, không phải lệnh tạo chức năng.

**Bước 3 — A tạo PR trong Bitbucket.** A chọn nhánh nguồn `feat/validate-cart`, nhánh đích `main`, viết mô tả thay đổi, liên kết công việc liên quan và mời B review. Đẩy nhánh bằng Git **không tự tạo PR**, trừ khi nhóm có automation riêng thực hiện việc đó.

**Bước 4 — B review; hệ thống kiểm thử.** B đọc diff trên PR và để lại nhận xét, yêu cầu chỉnh sửa nếu cần. Nếu Pipelines được cấu hình, job kiểm thử chạy theo trigger. A sửa code, commit và push thêm lên cùng nhánh; PR có thể hiển thị những commit mới mà không cần mở PR khác.

**Bước 5 — Hợp nhất khi thỏa điều kiện.** Người có quyền merge xác nhận review và build đáp ứng quy tắc, xử lý xung đột Git nếu phát sinh, rồi merge PR. Thành viên khác cập nhật nhánh chính:

```bash
git switch main
git pull --ff-only origin main
```

Lệnh cuối giả định working tree sạch và lịch sử `main` cục bộ có thể fast-forward. Nếu không, Git sẽ báo để người học xử lý; không nên ép merge khi chưa hiểu trạng thái kho.

Đọc lại quy trình theo ba lớp:

| Tình huống cụ thể | Công cụ/lớp chịu trách nhiệm chính |
| --- | --- |
| A tạo commit khi đang mất mạng. | Git cục bộ. |
| A gửi nhánh lên địa chỉ mà B có thể fetch. | Git trao đổi dữ liệu + dịch vụ lưu trữ Git. |
| B được yêu cầu review, để lại comment trên từng dòng và approve. | Nền tảng Bitbucket. |
| Không cho merge `main` trước khi có approval/build đạt yêu cầu. | Cấu hình quyền/merge checks trên Bitbucket; nguồn kết quả build từ CI. |
| B cập nhật commit mới về máy sau khi PR merge. | Git (fetch/pull) kết nối tới remote. |

## 7. Chọn đúng giải pháp cho từng vấn đề

**Vấn đề 1: “Tôi muốn lưu lịch sử và quay lại phiên bản cũ khi làm một mình.”** Bắt đầu với Git cục bộ. Có thể thêm remote để sao lưu/chia sẻ, nhưng không cần tạo quy trình PR nếu chưa có nhu cầu cộng tác.

**Vấn đề 2: “Ba người cần cùng tải và đẩy source code.”** Cần một kho Git chung và cơ chế xác thực/phân quyền. Git cung cấp thao tác clone/fetch/push; dịch vụ lưu trữ cung cấp địa chỉ và vận hành kho.

**Vấn đề 3: “Mã vào `main` phải có hai người duyệt và kiểm thử thành công.”** Đây là quy tắc ở **lớp nền tảng cộng tác**. Tạo PR, cấu hình quyền nhánh, merge checks và tích hợp CI phù hợp; chỉ đặt quy ước trong README không đủ bảo đảm kỹ thuật.

**Vấn đề 4: “Sau khi merge, hệ thống triển khai cần được thông báo.”** Cân nhắc Pipelines hoặc webhook/tích hợp phù hợp với quy trình triển khai. Git là nguồn dữ liệu phiên bản, còn trigger và việc triển khai thuộc hệ thống tự động hóa.

**Vấn đề 5: “Nhóm muốn chuyển nhà cung cấp Git hosting.”** Commit, branch, tag và phần lớn lịch sử Git có thể trao đổi theo giao thức Git. Tuy nhiên, PR, bình luận, quyền, pipeline logs, webhook, thiết lập merge checks và liên kết tích hợp là metadata/cấu hình theo nền tảng; cần kế hoạch di chuyển riêng, không chỉ `git push --mirror`.

## 8. Những nhầm lẫn dễ gặp và lưu ý an toàn

| Nhận định | Đánh giá chính xác |
| --- | --- |
| “Có Git nghĩa là có Bitbucket.” | Sai. Git chạy độc lập; Bitbucket là một dịch vụ sử dụng Git. |
| “Đã commit là đồng đội đã thấy thay đổi.” | Sai. Commit cục bộ cần được truyền qua remote hoặc cơ chế chia sẻ khác. |
| “Push là mở PR.” | Sai. Push cập nhật tham chiếu trên remote; PR là đối tượng cộng tác được tạo trên nền tảng. |
| “Merge chỉ làm được trong Bitbucket.” | Sai. Git hỗ trợ merge cục bộ; Bitbucket bổ sung quy trình thẩm định và quyền. |
| “Branch restriction, merge check và CI đều là một.” | Sai. Chúng lần lượt tập trung vào quyền thao tác, điều kiện hợp nhất và quá trình chạy kiểm thử/build. |
| “Repository private hoặc tên/email commit đủ bảo đảm an toàn.” | Sai. Cần kiểm soát danh tính, quyền, token/SSH key, bí mật, lịch sử và quy trình bảo vệ nhánh. |

Một số nguyên tắc cần nhớ khi áp dụng thực tế:

- Chỉ cấp **quyền tối thiểu cần thiết**; hạn chế push trực tiếp lên nhánh phát hành hoặc nhánh chính theo quy định của nhóm.
- Không commit mật khẩu, API key hay token vào Git. Xóa khỏi phiên bản mới không bảo đảm bí mật đã biến mất khỏi **lịch sử commit** hoặc bản clone cũ.
- Dùng cơ chế xác thực được tổ chức phê duyệt (ví dụ SSH key hoặc token thích hợp), bảo vệ bí mật CI/CD bằng cơ chế quản lý biến/secret của nền tảng và cân nhắc ký commit khi chính sách yêu cầu.
- Đảm bảo người được cấp quyền review và kết quả kiểm thử đủ tin cậy; “PR đã có người bấm approve” không tự bảo đảm phần mềm không có lỗi.
- Khi thu hồi quyền từ xa, các bản clone mà thành viên đã tải về **không tự bị xóa**. Đây là lý do phải quản lý dữ liệu và quyền truy cập ngay từ đầu.

## 9. Tự kiểm tra

**Câu 1.** Máy của bạn không kết nối mạng. Bạn vẫn thực hiện được lựa chọn nào: (a) tạo commit và xem log, (b) mở PR trên Bitbucket Cloud, (c) đẩy commit lên remote?  
**Đáp án:** (a), nếu repository và dữ liệu cần thiết đã có trên máy. (b) và (c) yêu cầu kết nối tới dịch vụ tương ứng.

**Câu 2.** Nhóm có một bare Git repository trên máy chủ SSH, mọi người clone và push được. Như vậy đã có code review dạng PR chưa?  
**Đáp án:** Chưa. Kho từ xa đáp ứng việc chia sẻ lịch sử Git; để có PR, reviewer, bình luận và điều kiện merge cần thêm nền tảng/quy trình hỗ trợ.

**Câu 3.** File `bitbucket-pipelines.yml` đã được commit. Chạy `git log` có làm pipeline thực thi không?  
**Đáp án:** Không. File chỉ lưu cấu hình. Bitbucket Cloud cần được cấu hình để thực thi Pipelines theo trigger, quyền và môi trường phù hợp.

**Câu 4.** Sau khi clone một repository Git sang dịch vụ khác, tại sao không thấy bình luận review cũ?  
**Đáp án:** Bình luận và trạng thái PR là dữ liệu của nền tảng, không nằm trong lịch sử đối tượng Git mà `git clone` tải về.

**Câu 5.** Một nhóm muốn chặn push trực tiếp lên `main` đồng thời bắt buộc CI xanh và review được chấp thuận. Hãy xác định lớp chịu trách nhiệm.  
**Đáp án:** Thiết lập hạn chế nhánh/quyền và merge checks trên Bitbucket, kết hợp công cụ CI (ví dụ Pipelines với Bitbucket Cloud). Git vẫn đảm nhận commit, branch và trao đổi thay đổi.

## 10. Ghi nhớ

**Git quản lý phiên bản. Dịch vụ Git hosting lưu trữ và chia sẻ kho. Bitbucket tổ chức sự cộng tác quanh kho Git.** Trong thực tế, cùng một thao tác phát triển có thể đi qua cả ba lớp: commit bằng Git, push lên remote do Bitbucket lưu trữ, rồi thảo luận và kiểm tra qua pull request trước khi merge.

### Tài liệu tham khảo

- [Git — About Version Control](https://git-scm.com/book/en/v2/Getting-Started-About-Version-Control): nền tảng về quản lý phiên bản phân tán.
- [Atlassian — What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/): cấu trúc workspace trong Bitbucket Cloud.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): branch restrictions, reviewer và merge settings trên Cloud.
- [Atlassian — Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/): cách hoạt động của Pipelines và file cấu hình.
- [Atlassian — Checks for merging pull requests (Data Center)](https://confluence.atlassian.com/bitbucketserver/checks-for-merging-pull-requests-776640039.html): merge checks trong Bitbucket Data Center.
