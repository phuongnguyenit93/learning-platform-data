# Cấu hình nhánh mặc định và thông tin repository trên Bitbucket

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định **nhánh mặc định** (*default branch/main branch*) của một repository Bitbucket và phân biệt nhánh này với nhánh local đang làm việc.
2. Kiểm tra, cập nhật thông tin repository như **tên hiển thị, mô tả, project, quyền riêng tư và địa chỉ Git remote**, trong phạm vi quyền được cấp.
3. Tạo nhánh đích trước khi đổi nhánh mặc định và thực hiện quá trình chuyển từ `master` sang `main` có kiểm soát.
4. Kiểm tra tác động của thay đổi đến **pull request, branch restrictions, merge checks, Bitbucket Pipelines, webhook, runner** và các công cụ triển khai liên quan.
5. Xác minh kết quả bằng giao diện Bitbucket và lệnh Git, đồng thời khắc phục những lỗi cấu hình thường gặp.

Bài thuộc chương **Kho mã** của mô-đun **COLLABORATION_BITBUCKET**. Việc cấu hình repository chuẩn xác tạo nền tảng cho cộng tác qua branch, pull request và code review; đồng thời giúp nhóm kiểm soát thay đổi và phát hành an toàn trong quy trình DevOps.

> **Phạm vi:** Các thao tác giao diện minh họa cho **Bitbucket Cloud**. Vị trí menu, tên trường, quyền quản trị và các tính năng có thể thay đổi theo phiên bản/gói dịch vụ; Bitbucket Data Center có thể sử dụng giao diện khác. Người học cần kiểm tra cài đặt thật trong workspace của mình. Không thực hành đổi nhánh mặc định trên repository đang phục vụ production khi chưa có kế hoạch và quyền phê duyệt.

## 1. Nhánh mặc định là gì?

Một repository Git có thể chứa nhiều nhánh: `main`, `develop`, `feature/add-login` và `hotfix/payment-timeout`. Trong số đó, **nhánh mặc định trên Bitbucket** là nhánh được nền tảng xem là điểm bắt đầu chính cho nhiều thao tác như xem mã, mở repository và gợi ý đích cho một số quy trình cộng tác.

Nhóm thường chọn `main` làm nhánh mặc định vì nó đại diện cho dòng mã tích hợp ổn định. Tuy nhiên:

- Tên nhánh **không bắt buộc phải là** `main`: repository cũ có thể dùng `master` hoặc tên khác.
- Nhánh mặc định **không tự động được bảo vệ** chỉ vì được chọn làm nhánh mặc định.
- Nhánh mặc định **không đồng nghĩa nhánh phát hành** hoặc môi trường production; tổ chức có thể triển khai từ commit/tag hoặc nhánh khác.
- Thay đổi lựa chọn nhánh mặc định **không tự hợp nhất commit**, không tự đổi tên nhánh và không đưa mã vào môi trường chạy.

### 1.1. Phân biệt các loại “nhánh hiện tại”

| Khái niệm | Thuộc về | Ý nghĩa | Cách kiểm tra |
| --- | --- | --- | --- |
| **Nhánh mặc định của repository** | Bitbucket remote | Nhánh chính mà repository công bố cho các thao tác mặc định | Xem repository settings hoặc kiểm tra thông tin HEAD của remote. |
| **Nhánh đang checkout** | Máy local | Nơi lệnh `git commit` ghi commit tiếp theo (trong trạng thái nhánh thông thường) | `git branch --show-current`. |
| **Upstream/tracking branch** | Cấu hình Git local | Nhánh remote mà một nhánh local theo dõi | `git branch -vv`. |
| **`origin/HEAD`** | Bản tham chiếu local đến remote | Con trỏ symbolic ref mà Git local lưu về nhánh mặc định của `origin` | `git symbolic-ref refs/remotes/origin/HEAD` (nếu đã tồn tại). |
| **Branching model** | Cài đặt Bitbucket | Quy ước/kiểu nhánh và một số thiết lập hỗ trợ cách tổ chức nhánh | Xem mục Branching model nếu có. |

**Điểm dễ nhầm:** Sau khi quản trị viên đổi nhánh mặc định từ `master` sang `main` trên Bitbucket, máy của bạn **không tự checkout sang `main`**. Local branch và tracking branch vẫn giữ cấu hình trước đó cho đến khi bạn chủ động cập nhật.

### 1.2. Cách nhánh mặc định tác động đến công việc

```mermaid
flowchart LR
    A["Repository Bitbucket"] --> B["Nhánh mặc định<br/>main"]
    A --> C["Nhánh tính năng<br/>feature/order-check"]
    C --> D["Tạo pull request"]
    B --> D
    D --> E["Review + kiểm thử CI"]
    E --> F["Merge theo chính sách"]
    F --> B
    B --> G["Pipeline/phát hành<br/>theo cấu hình riêng"]
```

Nhánh mặc định cung cấp một điểm tham chiếu chung, nhưng những bước **review, merge và deploy** cần các quy tắc độc lập. Ví dụ, chọn `main` làm nhánh mặc định chưa bảo đảm PR phải được duyệt, pipeline chạy thành công hay chỉ maintainer được merge.

## 2. Kiểm kê repository trước khi thay đổi

Trước khi sửa cài đặt, người thực hiện cần biết **mình đang thao tác ở đúng repository** và nhánh nào đang chứa phiên bản mã cần giữ.

### 2.1. Xác minh trên Bitbucket

Mở repository trong đúng workspace, tìm các thông tin:

1. **Workspace** và **project** đang chứa repository.
2. **Tên hiển thị** và **slug** (định danh dùng trong URL) của repository.
3. **Mô tả**, mức truy cập Private/Public và thông tin liên hệ chủ sở hữu.
4. **Nhánh mặc định hiện tại**, danh sách branch và các commit mới nhất.
5. Branch restrictions, merge checks, default reviewers hoặc chính sách duyệt đang có.
6. Pipeline, webhook, runner, ứng dụng tích hợp và cấu hình triển khai có tham chiếu tên nhánh.

Chỉ chỉnh sửa cài đặt khi tài khoản có quyền quản trị tương ứng theo mô hình phân quyền của workspace/repository. Người có quyền đọc hoặc tạo PR **không mặc nhiên** có quyền thay đổi cài đặt repo.

### 2.2. Kiểm tra bằng Git (không làm thay đổi lịch sử remote)

Mở terminal trong bản clone được cấp phép:

```bash
git status
git remote -v
git branch -a
git branch -vv
git remote show origin
git ls-remote --symref origin HEAD
```

Ý nghĩa:

- `git remote -v` cho biết URL fetch/push: xác nhận đúng workspace và repo.
- `git branch -a` hiển thị các nhánh local và các remote-tracking branch đã biết.
- `git branch -vv` cho thấy nhánh local theo dõi nhánh nào và có chênh lệch commit hay không.
- `git remote show origin` thường hiển thị dòng **HEAD branch**; lệnh này cần truy cập remote để lấy thông tin mới.
- `git ls-remote --symref origin HEAD` hỏi remote về symbolic ref `HEAD` mà máy chủ công bố, chẳng hạn:

```text
ref: refs/heads/main HEAD
9f2a...          HEAD
```

Chuỗi `9f2a...` là SHA minh họa. Lệnh này xác nhận remote đang quảng bá `main`, **không chứng minh** rằng máy local đã chuyển nhánh. Tùy khả năng của Git server/protocol, phản hồi có thể khác; kiểm tra trực tiếp Bitbucket nếu thông tin chưa rõ.

> **Nguyên tắc an toàn:** Trước khi đổi nhánh mặc định, cần biết nhánh mới đã tồn tại, có commit mong muốn, các PR đang mở trỏ đi đâu và ai phải xác nhận thay đổi.

## 3. Cấu hình thông tin repository

Metadata giúp người khác hiểu repository dùng để làm gì và ai chịu trách nhiệm. Cấu hình rõ ràng còn giảm khả năng mở PR hoặc gửi pipeline đến nhầm repo.

### 3.1. Những trường thông tin quan trọng

| Trường | Ý nghĩa | Ví dụ cho repo thử nghiệm |
| --- | --- | --- |
| **Repository name** | Tên hiển thị trên giao diện | Checkout API |
| **Repository slug** | Định danh thường xuất hiện trong URL Git | `checkout-api` |
| **Description** | Mô tả ngắn về chức năng và phạm vi | “REST API xác thực và xử lý đơn hàng của Commerce.” |
| **Project** | Nhóm các repository theo sản phẩm hoặc năng lực | Commerce |
| **Visibility/Access** | Công khai hay giới hạn người được xem repository | Private |
| **Default/Main branch** | Nhánh chính mà repository công bố | `main` |
| **Workspace** | Không gian quản lý repository | `acme-engineering` |
| **Website/Related links** | Liên kết tài liệu hoặc sản phẩm, nếu trường này được hỗ trợ | Tài liệu API/Runbook nội bộ |

Không phải trường nào cũng có thể chỉnh trực tiếp trong mọi giao diện/gói dịch vụ. **Tên hiển thị, slug, đường dẫn URL và quyền truy cập là những khái niệm khác nhau**; không suy luận rằng đổi một trường sẽ luôn tự cập nhật tất cả trường còn lại hoặc giữ nguyên redirect.

### 3.2. Cập nhật metadata qua giao diện

Với tài khoản được cấp quyền:

1. Mở đúng repository trên Bitbucket Cloud và kiểm tra tên workspace/repo ở phần đầu trang.
2. Mở **Repository settings**. Trong phần **Repository details** (hoặc mục cấu hình tương ứng), tìm các trường tên, mô tả, project, nhánh chính và mức truy cập.
3. Nhập mô tả ngắn nêu **chức năng**, **phạm vi hệ thống** và **nhóm phụ trách**. Ví dụ: “Dịch vụ Checkout của Commerce; mã nguồn API đặt hàng; chủ sở hữu kỹ thuật: Checkout Team.”
4. Đối chiếu project, trạng thái riêng tư và các liên kết trước khi lưu.
5. Lưu bằng nút xác nhận của giao diện và mở lại trang repository để kiểm tra dữ liệu hiển thị.

**Lưu ý:** Chỉ thay đổi trạng thái repo từ Private sang Public nếu có phê duyệt phù hợp, vì thao tác này có thể mở quyền xem mã và lịch sử Git cho người ngoài. Ngược lại, chuyển repo sang Private có thể làm gián đoạn người dùng, webhook hoặc dịch vụ bên ngoài chưa được cấp quyền.

### 3.3. Metadata trong giao diện và tài liệu trong repository

Mô tả ngắn trong giao diện là điểm nhận diện; README mô tả chi tiết cách sử dụng. Một repo có thể quy định README tối thiểu:

```markdown
# Checkout API

Dịch vụ xử lý đơn hàng của Commerce Platform.

## Chủ sở hữu
- Nhóm kỹ thuật: Checkout Engineering
- Đầu mối hỗ trợ: kênh Checkout nội bộ

## Chạy thử
Xem hướng dẫn phát triển và kiểm thử của nhóm.

## Đóng góp
Tạo nhánh tính năng, mở pull request vào nhánh chính
và chờ kiểm tra tự động cùng code review.
```

Khi áp dụng, thay thông tin minh họa bằng đầu mối thật. Không đưa mật khẩu, private key hoặc token vào README. Nếu quy trình vận hành cần liên kết runbook nội bộ, chỉ gắn URL mà đúng đối tượng có quyền truy cập.

### 3.4. Đổi tên hoặc chuyển project có thể ảnh hưởng gì?

Tên/slug repository thường hiện diện trong remote URL và cấu hình tích hợp. Trước khi thay slug, chuyển workspace hoặc chuyển project:

- Kiểm kê URL Git được developer, CI server và công cụ triển khai đang sử dụng.
- Kiểm tra phân quyền, branch restrictions, merge checks và nhóm reviewer tại đích.
- Kiểm tra liên kết issue, webhook, trạng thái pipeline, secrets, runner và các ứng dụng API có phụ thuộc định danh cũ.
- Xác định chính xác hành vi redirect/di chuyển được **phiên bản Bitbucket hiện tại** hỗ trợ; không mặc định mọi liên kết cũ sẽ còn hoạt động.
- Thử clone/fetch/push được phép sau thay đổi và cập nhật tài liệu quản trị.

Nếu URL của repository đã đổi có chủ đích, cập nhật trong bản clone local:

```bash
git remote -v
# Chỉ thay bằng URL thật lấy từ nút Clone của repository sau khi đổi.
git remote set-url origin git@bitbucket.org:acme-engineering/checkout-api.git
git ls-remote origin
```

Đổi URL remote **không đổi** nhánh mặc định. Hai công việc này có phạm vi và cách kiểm tra riêng.

## 4. Đặt nhánh mặc định cho repository mới

Với repo mới, nên thống nhất một nhánh tích hợp trước khi nhiều người bắt đầu tạo PR.

### 4.1. Trường hợp repo đã có commit khởi tạo

Ví dụ khi tạo repository với README, Bitbucket đã tạo một nhánh đầu tiên. Nếu nhánh mong muốn là `main`:

1. Mở repository và kiểm tra trong danh sách **Branches** xem `main` có tồn tại không.
2. Xác minh `main` chứa nội dung cần dùng làm gốc. Có thể xem commit SHA ở giao diện và so sánh với bản local.
3. Mở **Repository settings** và tìm cấu hình **Main branch/Default branch** (thường nằm trong **Repository details** hoặc phần cấu hình branch, tùy giao diện).
4. Chọn `main` từ danh sách nhánh hiện có, lưu thay đổi.
5. Về trang Source hoặc repository overview để xác nhận `main` được mở theo mặc định.
6. Kiểm tra remote HEAD và thử tạo PR trong repo thực hành; xác nhận nhánh đích được chọn đúng.

Nếu `main` **chưa tồn tại**, không thể kỳ vọng thao tác chọn nhánh mặc định sẽ tự tạo nhánh và dữ liệu. Hãy tạo nhánh và push commit trước.

### 4.2. Trường hợp repository trống

Một repository remote hoàn toàn trống chưa có lịch sử commit/nhánh để chọn. Trên máy cá nhân, tạo repository Git local và commit đầu tiên. Ví dụ Git hỗ trợ `git init -b`:

```bash
mkdir bitbucket-branch-lab
cd bitbucket-branch-lab
git init -b main
```

Tạo tệp `README.md` bằng trình soạn thảo:

```markdown
# Bitbucket Branch Lab

Repository thử nghiệm cấu hình nhánh mặc định.
```

Sau đó:

```bash
git add README.md
git commit -m "docs: initialize branch lab"
git remote add origin git@bitbucket.org:acme-engineering/bitbucket-branch-lab.git
git push -u origin main
```

URL chỉ minh họa, phải thay bằng URL **thực** lấy từ nút Clone của repo trống và dùng đúng phương thức xác thực SSH/HTTPS. Trước lệnh push, kiểm tra `git remote -v` để tránh đẩy nhầm. Nếu Git cũ không hỗ trợ `git init -b main`, có thể khởi tạo bằng `git init` và đặt tên nhánh bằng `git branch -M main` sau khi tạo commit đầu tiên.

Sau push, truy cập Bitbucket kiểm tra nhánh `main`; nếu cần, đặt `main` làm nhánh mặc định trong Repository settings. **Không giả định mọi repo trống tự chọn đúng tên nhánh theo mong muốn sau lần push đầu**; xác minh cấu hình thực tế.

## 5. Đổi nhánh mặc định từ master sang main an toàn

Giả sử một repo lâu năm có nhánh chính `master`, nhóm đã thống nhất dùng `main` cho các thay đổi mới. Mục tiêu là giữ nguyên lịch sử và quyền kiểm soát trong lúc chuyển.

### 5.1. Quyết định và kiểm tra trước khi đổi

Trước khi thực hiện, người phụ trách cần:

1. Có **phê duyệt** của owner/maintainer có thẩm quyền cho repo thật.
2. Xác định số PR còn mở với destination `master` và các nhánh dài hạn còn phụ thuộc.
3. Kiểm tra branch restrictions, merge checks, default reviewers, branching model.
4. Tìm cấu hình CI/CD tham chiếu `master` (ví dụ `bitbucket-pipelines.yml`, Jenkinsfile, scripts, webhook receiver, deployment).
5. Xác nhận commit hiện tại của `master` là phiên bản dự định dùng làm nền cho `main`; kiểm tra trạng thái build/test của commit này.
6. Chọn thời điểm ít ảnh hưởng và thông báo cho các thành viên cần cập nhật local tracking.
7. Có phương án quay lại `master` nếu thay đổi làm đứt luồng tích hợp, và **giữ nhánh cũ** cho đến khi xác minh xong.

> **Thận trọng:** Nếu `main` đã tồn tại và có commit riêng, không tự ghi đè hoặc force push. Cần đối chiếu lịch sử và thống nhất phương án merge/rebase theo quy trình nhóm trước khi chọn làm nhánh chính.

### 5.2. Tạo main từ master khi chưa có main

Trên một bản clone sạch, xác nhận bạn có quyền push nhánh mới:

```bash
git status
git remote -v
git fetch origin
git switch master
git pull --ff-only origin master
git switch -c main
git rev-parse master
git rev-parse main
git push -u origin main
```

Ví dụ giả định bạn có local branch `master`, có thể cập nhật fast-forward và remote chưa có `main`. Hai lệnh `git rev-parse` phải cho cùng commit SHA nếu `main` vừa được tách từ `master` mà không phát sinh thay đổi. Nếu `git switch master` báo không có nhánh local, cần kiểm tra `origin/master` và tạo nhánh tracking phù hợp, thay vì chạy lệnh đổi tên nhánh một cách tùy ý.

Sau push, hai nhánh `master` và `main` cùng tồn tại trên Bitbucket. Việc tạo `main` **chưa thay đổi** default branch của repository. Nếu yêu cầu bảo vệ nhánh cấm push trực tiếp hoặc chỉ một số người được tạo branch, hãy nhờ maintainer thực hiện theo quy trình được phép.

### 5.3. Thiết lập bảo vệ và quy trình trước khi chuyển chính thức

Trước thời điểm đổi default branch, quản trị viên cần rà soát cách áp dụng các cấu hình:

| Cấu hình | Việc cần kiểm tra |
| --- | --- |
| **Branch restrictions** | Các pattern từng áp dụng cho `master` có bao phủ `main` không? Ai được push/merge? |
| **Merge checks** | Điều kiện review, task và pipeline/build có được thực thi cho PR đích `main` không? |
| **Default reviewers** | Reviewer mặc định có được áp dụng cho luồng PR mới không? |
| **Branching model** | Nhánh development/production và tên loại branch có tham chiếu nhánh cũ không? |
| **Pipeline triggers** | Các bước chỉ chạy trên `master` có cần chạy trên `main` không? |
| **Deployment permissions** | Quyền triển khai có giới hạn theo nhánh, môi trường hoặc người phê duyệt không? |
| **Webhook và external CI** | Bộ lọc sự kiện, script và job có so tên branch cũ không? |
| **Tài liệu và automation** | Hướng dẫn clone, PR template, script release, badge, URL hoặc cấu hình build có bị hard-code `master` không? |

**Thứ tự khuyến nghị:** Chuẩn bị điều kiện bảo vệ/tích hợp cho `main` → thử CI với `main` → chuyển default branch → xác minh PR và phát hành → xử lý nhánh `master` theo kế hoạch. Không nên xóa `master` ngay sau khi chuyển, vì các công cụ và thành viên có thể còn tham chiếu nhánh cũ.

### 5.4. Đổi nhánh mặc định trong Bitbucket

Người có quyền quản trị thực hiện:

1. Mở đúng repository và chọn **Repository settings**.
2. Tại **Main branch/Default branch**, chọn `main` đã có commit mong muốn.
3. Xem kỹ thay đổi, lưu cấu hình.
4. Quay lại Source/Branches để xác nhận `main` là nhánh mặc định mới.
5. Trên một máy có quyền đọc Git, xác nhận:

   ```bash
   git ls-remote --symref origin HEAD
   git remote show origin
   ```

6. Mở hoặc xem một PR thử nghiệm để kiểm tra destination branch thực sự là `main`, không chỉ dựa vào giá trị gợi ý trên giao diện.

Bitbucket có thể yêu cầu quyền bổ sung hoặc không hiển thị tùy chọn trong một số ngữ cảnh. Nếu bị chặn, kiểm tra role/restrictions và nhờ quản trị viên phù hợp; không dùng force push hay thay đổi quyền trái quy trình.

### 5.5. Hướng dẫn developer cập nhật máy local

Thành viên đã clone repo từ trước cần chủ động đồng bộ thông tin branch:

```bash
git fetch origin
git remote set-head origin -a
git remote show origin
```

`git remote set-head origin -a` cố gắng cập nhật tham chiếu `origin/HEAD` local theo nhánh HEAD mà remote công bố. Lệnh này không checkout nhánh mới. Nếu chưa có remote-tracking ref của nhánh mặc định, hãy fetch trước và kiểm tra lại.

Nếu chưa có local branch `main`:

```bash
git switch -c main --track origin/main
git status -sb
```

Nếu đã có local branch `main`:

```bash
git switch main
git branch -vv
```

Nếu upstream của local `main` chưa đúng, chỉ sau khi kiểm tra nhánh/commit, có thể cấu hình:

```bash
git branch --set-upstream-to=origin/main main
```

Nhánh tính năng đang mở PR vào `master` có thể cần đổi destination sang `main` trong giao diện, hoặc điều chỉnh điểm gốc theo quy trình nhóm. **Không rebase hoặc force push nhánh đang có người cùng sử dụng** khi chưa thống nhất, vì việc viết lại lịch sử có thể gây mất dấu commit và làm rối quá trình review.

### 5.6. Khi nào xóa master?

Chỉ xem xét sau khi:

- Không còn PR chưa xử lý cần `master`.
- CI/CD, job triển khai và webhook hoạt động với `main`.
- Branch protections/merge checks đã được kiểm tra thực tế.
- Developer và script tự động không còn phụ thuộc nhánh cũ.
- Có người chịu trách nhiệm cho quyết định xóa nhánh và phương án khôi phục.

**Xóa nhánh không phải bước bắt buộc** để hoàn tất thay đổi nhánh mặc định. Giữ một nhánh cũ trong thời gian chuyển tiếp có thể giảm rủi ro; nhưng cũng cần thông báo rõ rằng nhánh đó không còn là nơi nhận thay đổi mới.

## 6. Tác động đến pull request và code review

Pull request có **source branch** và **destination branch**. Khi tạo PR từ `feature/order-validation`, người tạo cần chọn đúng nhánh đích mà nhóm đang tích hợp.

Sau đổi default branch:

- Giao diện có thể gợi ý nhánh mới cho PR, nhưng **vẫn phải đọc trường destination trước khi tạo**.
- PR đã mở trước khi đổi có thể vẫn giữ destination cũ; không giả định nền tảng sẽ tự sửa tất cả PR.
- Các nhận xét và approval từng gắn với diff cũ có thể cần xem lại khi đổi đích PR, vì phạm vi thay đổi được so sánh đã khác.
- Default reviewers và merge checks có thể phụ thuộc cấu hình cụ thể; kiểm tra xem chính sách có thực sự áp dụng trên PR đích mới.
- Nếu có quy tắc merge dựa trên trạng thái build, chỉ xác nhận khi build liên quan đến **commit/diff cần merge** có kết quả phù hợp.

**Ví dụ:** PR từ `fix/order-rounding` đang trỏ vào `master`. Sau khi nhóm chuyển `main`, maintainer kiểm tra sự khác nhau giữa hai nhánh rồi đổi destination của PR sang `main` nếu chính sách cho phép. Reviewer đọc lại diff và pipeline chạy trên thay đổi mới trước khi phê duyệt.

Tránh tình huống “PR approved nhưng merge nhầm nhánh”: trường source/destination, commit SHA, trạng thái CI và người phê duyệt phải được xác minh cùng nhau.

## 7. Tác động đến Bitbucket Pipelines và tích hợp DevOps

Bitbucket Pipelines lấy cấu hình từ `bitbucket-pipelines.yml` trong repository. Nhiều nhóm giới hạn job theo tên nhánh, chẳng hạn:

```yaml
# Ví dụ cho một dự án Node.js có script test
image: node:22

pipelines:
  branches:
    main:
      - step:
          name: Test main
          script:
            - npm ci
            - npm test
```

Ví dụ này sẽ áp dụng nhánh `main` theo cấu hình **branches**; không có nghĩa mọi repository đã cài Node.js hoặc tự chạy được `npm test`. Cần bật Pipelines, có `package.json` và các dependency/script phù hợp. **Khai báo tên branch phải khớp nhánh thực tế**.

### 7.1. Đừng nhầm pipelines.default với nhánh Git mặc định

Trong YAML có thể xuất hiện:

```yaml
pipelines:
  default:
    - step:
        name: Run checks
        script:
          - echo "Running checks"
```

Khóa `pipelines.default` định nghĩa pipeline mặc định theo quy tắc chọn cấu hình của Bitbucket Pipelines; **nó không khai báo hoặc đổi default branch của Git repository**. Đổi default branch trên Bitbucket không có nghĩa phải đổi tên khóa `default` trong YAML.

### 7.2. Checklist khi đổi branch ảnh hưởng CI/CD

| Thành phần | Nguy cơ | Cách kiểm tra |
| --- | --- | --- |
| **Pipeline branch filter** | Job chỉ chạy khi push vào `master` | Cập nhật rule cho `main` và chạy job thử. |
| **Pull request pipelines** | CI kiểm tra sai nhánh đích hoặc policy cũ | Tạo PR thử, xác minh commit/nhánh và kết quả test. |
| **Deployment permissions** | Job deploy không được phép chạy từ nhánh mới | Kiểm tra quyền và phê duyệt theo môi trường. |
| **Webhook** | Dịch vụ nhận bỏ qua sự kiện vì lọc `master` | Xem cấu hình receiver và thử sự kiện push/PR. |
| **Self-hosted runner** | Job bị từ chối hoặc không tìm thấy runner phù hợp | Kiểm tra runner online, labels/scope và quyền thực thi. |
| **External CI/CD** | Jenkins/GitHub Actions/ứng dụng khác còn checkout nhánh cũ | Cập nhật branch specifier, script và token nếu cần. |
| **Chứng nhận/phát hành** | Quy trình dựng tag/artifact tham chiếu nhánh cũ | Kiểm thử quy trình phát hành trong staging trước. |

Chuyển nhánh mặc định **không mặc nhiên cấp quyền** cho runner, webhook hoặc môi trường production. Quyền truy cập và bí mật phải tiếp tục tuân theo nguyên tắc tối thiểu; không đưa token vào file pipeline hoặc log để khắc phục lỗi nhanh.

## 8. Bảo vệ nhánh mặc định

Sau khi chọn `main`, cần kiểm tra chính sách của repository:

| Biện pháp | Mục đích |
| --- | --- |
| **Branch restrictions** | Giới hạn ai được push/merge/thực hiện thao tác trên nhánh được bảo vệ, theo khả năng phiên bản/gói. |
| **Merge checks** | Yêu cầu điều kiện review/test trước khi merge, nếu tính năng kiểm soát đó được hỗ trợ và cấu hình để chặn. |
| **Default reviewers** | Gợi ý/đặt reviewer theo quy trình; không thay thế việc kiểm tra chất lượng thực tế. |
| **Pipelines/test status** | Cung cấp bằng chứng tự động về lint, unit test, build, security scan. |
| **Phân quyền repository** | Chỉ người phù hợp được sửa settings, cấu hình tích hợp và quyền merge. |

Một chính sách cơ bản cho nhóm nhiều người:

1. Developer làm việc trên `feature/*` hoặc `fix/*`, mở PR về `main`.
2. Reviewer phù hợp xem code và xác nhận các thay đổi trọng yếu.
3. Các phép kiểm tra bắt buộc chạy trên đúng phiên bản mã cần merge và phải đạt kết quả mong muốn.
4. Chỉ người được cấp quyền merge theo chính sách thực tế mới đưa mã vào `main`.
5. Khi cần xử lý hotfix khẩn cấp, nhóm có quy trình exception có ghi nhận và rà soát lại.

**Phân biệt cảnh báo và cưỡng chế:** Tùy gói dịch vụ/cài đặt, một số merge checks có thể hiển thị nhắc nhở nhưng không chặn hoàn toàn; cần thử trên repo thực hành để biết tính năng có đang được thực thi hay không. Nếu bạn không có quyền quản trị, đề xuất cấu hình cho maintainer thay vì tự mở rộng quyền.

## 9. Quy trình vận hành mẫu khi chỉnh sửa repository

Để không bỏ sót tác động, nhóm có thể sử dụng quy trình sau cho **bất kỳ thay đổi nhánh mặc định hoặc metadata nhạy cảm nào**:

```mermaid
flowchart TD
    A["Xác định repository và<br/>lý do thay đổi"] --> B["Kiểm kê branch, PR,<br/>quyền và tích hợp"]
    B --> C{"Đủ quyền và<br/>được phê duyệt?"}
    C -- "Không" --> D["Chuyển yêu cầu tới<br/>maintainer/admin"]
    C -- "Có" --> E["Chuẩn bị nhánh và<br/>cấu hình phụ thuộc"]
    E --> F["Áp dụng thay đổi<br/>trong Bitbucket"]
    F --> G["Kiểm tra Git HEAD,<br/>PR, CI/CD và quyền"]
    G --> H{"Các kiểm tra đạt?"}
    H -- "Không" --> I["Khắc phục hoặc quay lại<br/>cấu hình cũ an toàn"]
    I --> G
    H -- "Có" --> J["Cập nhật tài liệu,<br/>thông báo và chốt"]
```

### 9.1. Trường hợp thực tế: chuyển đổi cho checkout-api

Nhóm Checkout quản lý repository `checkout-api` trong project Commerce. Repo đang dùng `master`; ba developer và một hệ thống CI bên ngoài làm việc với nó. Nhóm muốn thống nhất `main` để mọi repo mới có chung cách đặt tên.

| Giai đoạn | Ai phụ trách | Kết quả cần có |
| --- | --- | --- |
| Chuẩn bị | Tech lead + maintainer | Danh sách PR vào `master`, script CI dùng tên nhánh, chính sách bảo vệ hiện tại. |
| Phê duyệt | Service owner/nhóm quản lý | Quyết định và thời điểm thay đổi, người xử lý nếu có lỗi. |
| Tạo main | Developer được cấp quyền | `main` tồn tại với commit đã được xác minh; `master` vẫn giữ nguyên. |
| Cập nhật chính sách | Repository admin | Branch restrictions, merge checks và review policy hợp lệ trên `main`. |
| Chuyển default | Repository admin | Bitbucket hiển thị `main` là nhánh chính; remote HEAD phản ánh thay đổi. |
| Kiểm tra tích hợp | CI/CD owner | Push/PR thử, pipeline và webhook chạy đúng; deployment staging được xác minh. |
| Bàn giao | Tech lead | Hướng dẫn cập nhật local tracking, thông báo PR cần đổi đích, cập nhật README/runbook. |

Nếu job CI bên ngoài vẫn chỉ checkout `master`, quản trị viên cần sửa cấu hình CI và chạy lại test; **việc PR mới trỏ vào `main` không tự sửa script của CI**. Nếu cần quay lại nhánh mặc định cũ, chỉ thực hiện sau khi xác định `master` còn phù hợp và cập nhật trở lại các bộ lọc CI/quy tắc tương ứng. Không “rollback” bằng force push làm mất commit.

### 9.2. Biên bản thay đổi tối thiểu

Ghi nhận:

- Workspace/project/repository và URL đích.
- Người đề xuất, người phê duyệt, người thực hiện, thời điểm.
- Nhánh mặc định cũ → mới, commit SHA của nhánh mới tại thời điểm chuyển.
- Cấu hình branch restrictions/merge checks và CI/CD đã kiểm tra.
- Danh sách PR, script hoặc developer cần cập nhật.
- Kết quả xác minh và phương án xử lý khi có lỗi.

Không đưa giá trị token, khóa riêng hoặc mật khẩu vào biên bản.

## 10. Các lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng giải quyết |
| --- | --- | --- |
| Không thấy `main` trong danh sách chọn default branch | Nhánh chưa tồn tại trên remote hoặc chưa có commit | Tạo/push nhánh bằng quy trình được phép, xác minh Branches rồi thử lại. |
| Không tìm thấy mục chỉnh sửa repository | Thiếu quyền admin hoặc giao diện/phiên bản khác | Xác minh quyền, tìm trong Repository settings hoặc liên hệ maintainer. |
| Git clone vẫn checkout `master` sau khi đổi | Remote HEAD chưa cập nhật, dùng URL khác hoặc clone cũ | Xác minh repo đúng và `git ls-remote --symref origin HEAD`, kiểm tra lại Bitbucket. |
| Máy local vẫn đang ở `master` | Checkout local không tự đổi khi server đổi default | `git fetch origin`, chọn/tạo nhánh `main`, kiểm tra tracking. |
| `origin/HEAD` local vẫn trỏ `master` | Tham chiếu local chưa cập nhật | `git fetch origin` và `git remote set-head origin -a`. |
| PR mới/vẫn mở vào `master` | Destination đã chọn thủ công hoặc PR tồn tại trước khi đổi | Kiểm tra, chỉnh destination theo chính sách và review lại diff khi cần. |
| Pipeline không chạy trên `main` | Trigger hoặc script chỉ khai báo `master` | Cập nhật rule trong `bitbucket-pipelines.yml`/external CI, thử trên `main`. |
| Không thể merge dù PR có approval | Branch restrictions, merge checks, trạng thái CI hoặc quyền chưa đáp ứng | Đọc thông báo kiểm tra, xử lý đúng điều kiện, không bypass tùy tiện. |
| Không push được nhánh mới | Quyền ghi/branch restriction hoặc xác thực không hợp lệ | Kiểm tra remote, role và policy; nhờ người có quyền thực hiện. |
| `non-fast-forward` hoặc nhánh `main` đã có commit khác | Lịch sử hai nhánh không giống nhau | Fetch, so sánh commit, lập kế hoạch tích hợp; không force push. |
| URL repo cũ không dùng được sau đổi tên | Slug/workspace hoặc quyền truy cập thay đổi | Lấy URL từ Clone, cập nhật `git remote set-url` và kiểm tra quyền. |
| Webhook hoặc deployment ngừng hoạt động | Receiver/runner/secret/filter vẫn phụ thuộc định danh cũ | Kiểm tra log và cấu hình bên nhận, thay đổi có kiểm soát và thử lại. |

### 10.1. Bộ lệnh chẩn đoán nhanh

Trong bản clone của repository cần kiểm tra:

```bash
git remote -v
git status -sb
git branch -vv
git fetch origin
git remote show origin
git ls-remote --symref origin HEAD
```

Các lệnh này giúp quan sát trạng thái và lấy dữ liệu mới. `git fetch` cập nhật remote-tracking refs tại máy local nhưng không tự merge commit vào nhánh đang checkout. Trước khi sửa cài đặt repo, so thông tin từ Git với giao diện Bitbucket.

## 11. Bài thực hành: cấu hình repo và đổi nhánh mặc định

**Bối cảnh:** Một nhóm có repository private `branch-settings-lab` trên workspace thử nghiệm. Repo đã có README với nhánh ban đầu `master`. Người học được quản trị viên cho phép thử đổi nhánh mặc định và sửa mô tả repo.

### Phần A — Ghi nhận trạng thái ban đầu

1. Mở repo trên Bitbucket, ghi lại tên hiển thị, slug, project, mức riêng tư, mô tả và nhánh mặc định.
2. Clone repo vào máy, chạy `git remote -v` và `git ls-remote --symref origin HEAD`.
3. Ghi lại commit SHA của `master`, xem trạng thái branch restrictions và các pipeline đang bật.
4. Nêu ít nhất hai lý do phải giữ repo ở chế độ Private trong bài thực hành.

### Phần B — Cập nhật thông tin

1. Dùng quyền hợp lệ mở Repository settings.
2. Đổi mô tả thành một câu nêu mục đích lab và nhóm chịu trách nhiệm; chỉ thay tên hiển thị nếu yêu cầu thực hành cho phép.
3. Lưu và mở lại trang để xác nhận thông tin đúng.
4. Ghi rõ **trường nào đã đổi** và trường nào vẫn giữ nguyên. Không đổi Public/Private hoặc slug nếu bài tập không yêu cầu.

### Phần C — Chuyển master sang main

1. Từ bản clone sạch, tạo `main` từ `master` khi chưa có nhánh `main`; so sánh commit SHA.
2. Push `main` lên remote. Nếu chính sách bảo vệ từ chối, nhờ maintainer thực hiện theo quy trình.
3. Rà soát branch restrictions, merge checks và trigger CI cho `main`.
4. Dùng quyền admin được cấp đặt `main` làm default branch.
5. Chạy `git ls-remote --symref origin HEAD` và `git remote set-head origin -a`.
6. Tạo một nhánh tính năng `feature/update-lab-readme`; sửa README, commit, push và mở PR đích `main`.
7. Xác minh trạng thái review và pipeline; chỉ merge khi đáp ứng quy tắc repo.
8. Giữ `master` cho đến khi xác nhận mọi phụ thuộc đã xử lý.

**Nếu không có quyền admin:** Làm phần A và các bước local được cấp phép, sau đó viết **đề xuất thay đổi** cùng checklist kiểm tra. Không thực hiện trên repo công ty khi chưa được ủy quyền.

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng cần nộp |
| --- | --- |
| Metadata đúng | Ảnh/chụp thông tin repo hoặc bản ghi tên, mô tả, project và Private. |
| Default branch đúng | Bitbucket hiển thị `main` và lệnh kiểm tra remote HEAD trả về `refs/heads/main` khi server hỗ trợ. |
| Lịch sử được giữ | SHA ban đầu của `master` và `main` trùng nhau tại thời điểm tách nhánh; không force push. |
| PR đích đúng | PR thử nghiệm có destination `main` và source là feature branch. |
| Kiểm soát chất lượng | Kiểm tra branch restrictions/merge checks và trạng thái CI; ghi rõ điều gì được cưỡng chế trong gói đang dùng. |
| DevOps không gián đoạn | Bộ lọc pipeline, webhook/runner và quyền deploy liên quan được xem xét, thử nghiệm nếu có. |
| Có phương án khôi phục | Biết cách chọn lại default branch cũ nếu cần và không xóa nhánh sớm. |

## 12. Câu hỏi tự kiểm tra

**1. Thay nhánh mặc định từ `master` sang `main` có tự đổi tên nhánh cũ không?**  
Không. Phải có `main` trên remote trước, sau đó thay lựa chọn default branch. `master` có thể tiếp tục tồn tại nếu chưa xóa.

**2. Vì sao Bitbucket đang hiển thị `main` mà terminal vẫn báo đang ở `master`?**  
Vì branch đang checkout là trạng thái **local**, không tự chuyển theo cài đặt của Bitbucket. Cần fetch và chủ động checkout/tạo local `main`.

**3. Làm sao xác minh remote công bố nhánh mặc định nào?**  
Dùng trang Repository settings/Branches hoặc `git ls-remote --symref origin HEAD` và xem tham chiếu symbolic `HEAD`, nếu server hỗ trợ.

**4. Đổi default branch có tự buộc các PR phải review hoặc test xanh không?**  
Không. Phải cấu hình branch restrictions, merge checks và pipeline riêng; kiểm tra khả năng cưỡng chế theo gói dịch vụ.

**5. `pipelines.default` có nghĩa pipeline chỉ chạy trên nhánh Git default không?**  
Không. Đây là khóa trong cấu hình lựa chọn Pipelines, không phải nơi đặt default branch của repository.

**6. Vì sao cần rà soát các PR đang mở sau khi đổi từ `master` sang `main`?**  
Vì chúng có thể vẫn trỏ tới nhánh cũ; đổi đích có thể làm thay đổi diff và kết quả kiểm tra cần review.

**7. Đổi tên hiển thị của repository có luôn đồng nghĩa đổi URL clone không?**  
Không thể giả định. Cần phân biệt name và slug, kiểm tra URL Clone hiện hành và đánh giá tác động tới CI/CD, webhook và developer.

**8. Nếu remote `main` đã có lịch sử khác, có nên force push `master` lên `main` để tiết kiệm thời gian?**  
Không. Hãy so sánh commit và phối hợp maintainer chọn cách tích hợp hợp lệ để bảo toàn lịch sử.

## Tóm tắt

**Nhánh mặc định** là một cấu hình quan trọng của repository Bitbucket: nó giúp cả nhóm có điểm tham chiếu chung khi xem mã và tạo pull request. **Thông tin repository** như tên, slug, mô tả, project và mức riêng tư giúp định danh và quản trị kho mã rõ ràng. Khi cấu hình hoặc thay đổi default branch, phải tạo nhánh đúng trước, xác nhận commit, cập nhật quy tắc review/merge và tích hợp DevOps, rồi kiểm tra lại bằng Bitbucket và Git. Quá trình chuyển đổi an toàn giữ nguyên lịch sử cần thiết, duy trì quyền tối thiểu và có phương án xử lý nếu pipeline, PR hoặc phát hành bị ảnh hưởng.
