# Đổi tên repository và cập nhật remote URL

Trong một nhóm phát triển, repository có thể cần đổi tên khi sản phẩm tái định vị, nhóm tách dịch vụ, sửa lỗi chính tả hoặc thống nhất quy ước đặt tên. Ví dụ, kho mã `payment-api` được đổi thành `checkout-service`. Trên Bitbucket, tên repository có thể tham gia vào **đường dẫn Git (clone URL)**; vì vậy đổi tên trên giao diện quản trị thường kéo theo việc điều chỉnh **remote URL** của từng bản sao Git đã clone, job CI/CD và hệ thống tích hợp.

Bài học thuộc chương **Kho mã** của mô-đun **COLLABORATION_BITBUCKET**. Người học sẽ thực hành an toàn trên Bitbucket Cloud, nhận diện khác biệt với Bitbucket Data Center và giữ cho quy trình cộng tác qua branch, pull request, code review, merge checks, Pipelines, webhook và runner tiếp tục hoạt động sau khi đổi tên.

> **Nguyên tắc cốt lõi:** Đổi tên repository ở Bitbucket và cập nhật URL của `origin` trong Git là **hai thao tác khác nhau**. Đổi tên trong Bitbucket không tự sửa cấu hình Git của mọi máy phát triển hoặc mọi công cụ tích hợp.

## 1. Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Phân biệt **repository name**, **repository slug**, **địa chỉ trên trình duyệt** và **remote URL** trong Git.
2. Đổi tên repository với quyền quản trị thích hợp trên Bitbucket Cloud hoặc Data Center, đồng thời xác định chính xác URL mới.
3. Dùng các lệnh `git remote -v`, `git remote set-url`, `git ls-remote`, `git fetch` để cập nhật và kiểm tra kết nối.
4. Phát hiện và xử lý **remote URL dành riêng cho push**, cấu hình HTTPS/SSH và các nguồn tham chiếu URL khác.
5. Rà soát quyền truy cập, Pipelines, webhook, runner, CI/CD bên ngoài, submodule, tài liệu và đường dẫn PR sau khi đổi tên.
6. Lập kế hoạch thử nghiệm và quay lại tên cũ khi có sự cố, tránh mất commit hoặc ngắt luồng phát hành.

## 2. Các khái niệm không được nhầm lẫn

| Khái niệm | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| Repository name | Tên hiển thị, được quản trị trên Bitbucket | `Checkout Service` |
| Repository slug | Định danh dùng trong đường dẫn URL, được sinh từ tên theo quy tắc của Bitbucket | `checkout-service` |
| Workspace ID (Cloud) | Định danh workspace đứng trước slug trong URL của Bitbucket Cloud | `team-payments` |
| Project key (Data Center) | Định danh project xuất hiện trong đường dẫn clone/REST API của Data Center | `PAY` |
| Clone URL | Địa chỉ HTTPS hoặc SSH dùng để lấy hoặc đẩy Git | `git@bitbucket.org:team-payments/checkout-service.git` |
| Git remote | Tên và cấu hình kết nối repository cục bộ với repository bên ngoài | `origin`, `upstream` |
| Thư mục clone cục bộ | Tên thư mục trên máy đã clone Git | `payment-api/` |
| Branch | Nhánh Git dùng phát triển, kiểm thử hoặc phát hành | `main`, `feature/cart` |

**Tên hiển thị khác với slug.** Trong Bitbucket Cloud, slug được sinh từ tên theo quy tắc URL: chữ hoa có thể trở thành chữ thường và dấu cách có thể thành dấu gạch ngang. Slug phải duy nhất trong **cùng workspace**; nếu hai tên khác nhau nhưng sinh cùng slug thì không thể sử dụng cả hai. Cần kiểm tra **URL thật sau khi lưu**, không tự kết luận slug chỉ bằng cách nối các từ.

**Đổi tên repository khác đổi tên branch.** Đổi `payment-api` thành `checkout-service` không tự đổi `main` thành `trunk`, không tạo commit mới và không đổi các đường dẫn tệp trong Git history. **Đổi tên repository** cũng khác với **chuyển quyền sở hữu sang workspace khác** (Cloud) hoặc **chuyển repository sang project khác** (Data Center); các thao tác chuyển này có thể tác động đến quyền và đường dẫn sâu hơn.

### Ví dụ trước và sau khi đổi tên

~~~text
Bitbucket Cloud, trước:
  Tên hiển thị: Payment API
  Workspace ID: team-payments
  Repo slug: payment-api
  SSH:   git@bitbucket.org:team-payments/payment-api.git
  HTTPS: https://bitbucket.org/team-payments/payment-api.git

Bitbucket Cloud, sau:
  Tên hiển thị: Checkout Service
  Workspace ID: team-payments
  Repo slug: checkout-service
  SSH:   git@bitbucket.org:team-payments/checkout-service.git
  HTTPS: https://bitbucket.org/team-payments/checkout-service.git
~~~

Các tên và URL trong ví dụ chỉ dùng để học; hãy lấy URL thực tế bằng nút **Clone** của repository sau đổi tên.

## 3. Tại sao đổi tên có thể ảnh hưởng cả nhóm?

~~~mermaid
flowchart TD
    A["Admin đổi tên repository trong Bitbucket"] --> B["Tên / slug trong URL có thể thay đổi"]
    B --> C["Clone trên máy lập trình viên"]
    B --> D["Job CI/CD lấy mã bằng URL cố định"]
    B --> E["Webhook, API, bot và tài liệu chứa URL cũ"]
    C --> F["Cập nhật Git remote"]
    D --> G["Cập nhật job, credential và kiểm thử build"]
    E --> H["Sửa endpoint/tham chiếu và thử sự kiện"]
    F --> I["Kiểm chứng clone, fetch, push, PR và phát hành"]
    G --> I
    H --> I
~~~

Một thay đổi ở Bitbucket có thể tác động đến các nơi sau:

| Hạng mục | Rủi ro khi vẫn dùng địa chỉ cũ | Việc cần xác minh |
| --- | --- | --- |
| Clone trên máy nhà phát triển | `git fetch` / `git push` lỗi “repository not found” hoặc không tìm đúng repo | URL fetch/push mới và xác thực HTTPS/SSH |
| Công cụ quản lý Git/IDE | IDE vẫn trỏ đến remote cũ hoặc cache liên kết trình duyệt | Cấu hình Git remote và liên kết mở repository |
| Pull request và code review | Các bookmark/đường dẫn PR trên hệ thống khác trỏ sang slug cũ | Mở PR bằng URL mới; kiểm tra comments, reviewer và merge checks |
| Bitbucket Pipelines (Cloud) | Script tự xây URL Git hoặc cấu hình tích hợp ngoài dùng slug cũ | Trigger build, đường dẫn checkout, biến tích hợp và release |
| Runner tự lưu trữ | Job cần đọc repo/URL hoặc credential cũ | Runner còn online, được chọn đúng nhãn, job thành công |
| Jenkins/Bamboo hoặc CI khác | Job SCM configuration không còn lấy được mã | Sửa repository URL, xác thực và chạy build thử |
| Webhook/bot | Bộ nhận sự kiện kiểm tra repository slug/full_name cũ | Kiểm tra payload `repo:updated` và các sự kiện push/PR mới |
| API hoặc script quản trị | Endpoint chứa workspace ID/project key và slug cũ | Cập nhật endpoint, config, secrets và kiểm tra phản hồi |
| Submodule / dependency | File `.gitmodules` còn tham chiếu repo cũ | Sửa URL, đồng bộ lại submodule và chạy build |
| Tài liệu / badge / links | README, wiki, dashboard, issue tracker dẫn về URL cũ | Sửa link clone, PR, pipeline và các badge |

**Không dựa vào khả năng redirect của URL cũ.** Atlassian lưu ý việc đổi tên có thể làm bản sao Git và CI dùng URL cũ không push/fetch đúng; Data Center cũng ghi nhận đường dẫn cũ có thể ngừng hoạt động khi slug đổi. Hãy thay bằng URL mới đã được xác minh.

## 4. Trước khi đổi tên: chuẩn bị thay đổi có thể kiểm chứng

### 4.1. Kiểm tra quyền, quy tắc tên và phạm vi

- Tài khoản thực hiện cần có **repository administration** hoặc quyền quản trị phù hợp theo nền tảng/chính sách project.
- Chọn tên ngắn, dễ hiểu, không chứa dữ liệu mật, mã khách hàng nhạy cảm hoặc ký tự đặc biệt khó dùng trong URL.
- Xác minh slug mới không trùng với repository khác trong cùng workspace Cloud; trên Data Center kiểm tra quy tắc slug và phạm vi project.
- Kiểm tra liệu mục tiêu chỉ là **đổi tên repository** hay còn cần **chuyển project/workspace**. Nếu có chuyển, phải mở rộng kế hoạch kiểm tra quyền.
- Liệt kê các nhánh/PR đang hoạt động, hệ thống deploy, webhook, runner, external CI, submodule và liên kết tài liệu.
- Thông báo thời điểm thay đổi cho nhóm; giảm push/deploy trong thời gian cập nhật các tích hợp.

### 4.2. Ghi nhận trạng thái hiện tại

Tại một bản clone cục bộ đang hoạt động, chạy:

~~~bash
git status --short --branch
git remote -v
git remote get-url origin
git remote get-url --push origin
git branch -vv
~~~

**Giải thích:**

- `git status --short --branch` cho biết nhánh hiện tại, file thay đổi chưa commit và trạng thái ngắn gọn; đổi tên repository không đòi hỏi xóa hay tạo lại chúng.
- `git remote -v` hiện URL fetch/push của các remote; không phải repo nào cũng dùng tên `origin`.
- `git remote get-url origin` xem URL fetch; `git remote get-url --push origin` xem URL dùng push. Hai URL có thể khác nhau nếu người dùng cấu hình riêng.
- `git branch -vv` giúp thấy upstream branch hiện có, phục vụ kiểm tra sau khi cập nhật.

Nên lưu danh sách URL cũ/mới trong phiếu thay đổi nội bộ **mà không lưu token hoặc mật khẩu**. Nếu có local commit chưa push, hãy giữ nguyên bản clone: clone lại từ URL mới không tự mang theo những commit chưa được đẩy.

## 5. Đổi tên repository trên Bitbucket Cloud

### 5.1. Quy trình trên giao diện quản trị

1. Đăng nhập Bitbucket Cloud và mở đúng **workspace → repository**.
2. Chọn **Repository settings** (hoặc **More actions (…) → Settings**, tùy giao diện).
3. Trong **Repository details**, tìm trường **Name** / **Repository name**.
4. Nhập tên mới, ví dụ **Checkout Service**. Kiểm tra không có xung đột slug theo quy tắc của Cloud.
5. Chọn **Save repository details** hoặc nút lưu tương đương.
6. Mở lại trang repository và xem tên, slug hiển thị trong địa chỉ trình duyệt.
7. Chọn **Clone**, lần lượt xem HTTPS và SSH, sao chép **đúng URL mới**.
8. Kiểm tra lại quyền, danh sách nhánh, pull request, trạng thái Pipelines và webhook.

Bitbucket Cloud sinh URL repository từ **workspace ID + repository slug**. Khi đổi Name, slug có thể đổi, do đó URL trên trình duyệt và clone URL thay đổi theo. Nếu hệ thống từ chối lưu, kiểm tra tên/slug trùng, quy tắc đặt tên hoặc quyền quản trị. Với các thay đổi chỉ ở chữ hoa/chữ thường hay ký tự mà quy tắc slug chuẩn hóa giống nhau, cần **kiểm tra thực tế** xem URL có đổi không.

### 5.2. Không nhầm rename với transfer

| Hành động trong Cloud | Phần có thể thay đổi | Hệ quả cần kiểm tra |
| --- | --- | --- |
| Đổi tên repo | Name, và thường slug/URL | Remote URL, tài liệu, API, CI/webhook phụ thuộc slug |
| Chuyển repo sang project khác trong cùng workspace | Project gắn với repo | Project permissions và các chính sách liên quan; không suy rằng slug đổi |
| Transfer repo sang workspace khác | Workspace owner và phần đầu URL | Remote URL, groups/permissions, Pipelines variables và tích hợp; cần kế hoạch riêng |
| Đổi workspace ID | Đường dẫn của nhiều repository trong workspace | Tất cả clone URL, CI, webhook và tài liệu có liên quan |

Bài này chỉ thực hành **rename trong cùng workspace**. Nếu nhu cầu là đổi owner hoặc chuyển workspace, hãy sử dụng quy trình chuyển giao tương ứng vì tác động quyền lớn hơn.

## 6. Đổi tên repository trên Bitbucket Data Center

Bitbucket Data Center do tổ chức tự vận hành, dùng cấu trúc **instance → project → repository**. Clone URL thường chứa **project key** và **repository slug**, khác Cloud không có project key trong clone URL.

### 6.1. Quy trình thực hiện

1. Mở instance Bitbucket Data Center của tổ chức.
2. Vào đúng project và repository, mở **Repository settings / Repository details** hoặc trang quản lý repository tương đương theo phiên bản.
3. Với quyền **Repository Admin**, sửa trường **Name** theo quy trình giao diện được hệ thống cho phép rồi lưu.
4. Sau khi đổi tên, mở **Clone** để lấy URL HTTPS/SSH mới; xác nhận slug có đổi hay không.
5. Kiểm tra quyền project/repository, branch permissions, PR, merge checks, hook và tích hợp CI.

Atlassian ghi rõ slug Data Center được sinh từ name; khi name đổi, slug **có thể** đổi, khiến browser URL và clone URL thay đổi. Nếu hệ thống có quy trình quản trị tập trung hoặc plugin kiểm soát đổi tên, hãy tuân thủ cấu hình đang áp dụng.

### 6.2. Minh họa khác biệt URL

~~~text
Trước:
  Instance: bitbucket.corp.example
  Project key: PAY
  Repo slug: payment-api
  HTTPS: https://bitbucket.corp.example/scm/PAY/payment-api.git
  SSH:   ssh://git@bitbucket.corp.example:7999/PAY/payment-api.git

Sau khi đổi tên thành Checkout Service:
  Project key: PAY
  Repo slug: checkout-service
  HTTPS: https://bitbucket.corp.example/scm/PAY/checkout-service.git
  SSH:   ssh://git@bitbucket.corp.example:7999/PAY/checkout-service.git
~~~

Đường dẫn và cổng **7999** ở đây chỉ là cấu hình ví dụ thường gặp. Instance Data Center có thể dùng tên miền, reverse proxy, cổng SSH hoặc prefix URL khác; **không tự lắp URL** nếu chưa kiểm tra nút Clone.

Nếu repository được **move** sang project khác, project key cũng có thể đổi và Data Center sẽ áp dụng quyền của project đích theo cơ chế tương ứng. Không nhầm move với rename, đặc biệt khi hệ thống có dự án chứa dữ liệu nhạy cảm.

## 7. Cập nhật remote URL trên máy đã clone Git

### 7.1. Ví dụ đầy đủ với Bitbucket Cloud và SSH

Giả sử kho mã đã được clone ở thư mục `payment-api`, dùng `origin` trỏ đến URL cũ. Sau khi quản trị viên đổi tên trên Bitbucket và sao chép URL mới:

~~~bash
# Đứng trong thư mục Git đã clone (không bắt buộc đổi tên thư mục)
cd payment-api

# 1. Xem remote cũ
git remote -v

# Ví dụ kết quả trước khi đổi:
# origin  git@bitbucket.org:team-payments/payment-api.git (fetch)
# origin  git@bitbucket.org:team-payments/payment-api.git (push)

# 2. Sửa URL của remote origin
git remote set-url origin git@bitbucket.org:team-payments/checkout-service.git

# 3. Xác minh cả fetch và push URL
git remote -v
git remote get-url origin
git remote get-url --push origin

# 4. Kiểm tra kết nối và đồng bộ thông tin nhánh
git ls-remote --heads origin
git fetch origin
git status --short --branch
~~~

Ví dụ URL sau khi cập nhật:

~~~text
origin  git@bitbucket.org:team-payments/checkout-service.git (fetch)
origin  git@bitbucket.org:team-payments/checkout-service.git (push)
~~~

**Ý nghĩa quan trọng:** `git remote set-url` sửa cấu hình local ở `.git/config`; nó **không chuyển commit sang repository khác**, không tạo pull request, không đổi nhánh hiện hành và không đổi nội dung file. Với một bản clone bình thường, đây là cách nhẹ nhất để sửa kết nối.

**Không cần xóa thư mục cũ rồi clone lại.** Nếu có thay đổi chưa commit hoặc commit chưa push, clone lại vào thư mục mới có thể khiến chúng không xuất hiện ở bản clone mới. Hãy giữ bản clone gốc và cập nhật URL, trừ khi có lý do rõ ràng để tạo một bản clone thứ hai.

### 7.2. Nếu đang dùng HTTPS

Sau khi sao chép HTTPS URL từ nút Clone:

~~~bash
git remote set-url origin https://bitbucket.org/team-payments/checkout-service.git
git remote -v
git ls-remote --heads origin
git fetch origin
~~~

Git sẽ sử dụng cơ chế xác thực HTTPS đã cấu hình. Với Bitbucket Cloud, nên dùng cơ chế credential được Atlassian hỗ trợ hiện hành (ví dụ Git Credential Manager và token thích hợp); không thêm mật khẩu hoặc token vào URL được lưu trong tài liệu, ảnh chụp hoặc lịch sử lệnh. Nếu chuyển giữa HTTPS và SSH, hãy xác minh khóa SSH/credential và chính sách mạng riêng của giao thức mới.

### 7.3. Nếu đang dùng Bitbucket Data Center

Lệnh Git tương tự, chỉ URL thay đổi theo môi trường thực tế:

~~~bash
git remote set-url origin ssh://git@bitbucket.corp.example:7999/PAY/checkout-service.git
git remote -v
git ls-remote --heads origin
git fetch origin
~~~

Nếu host dùng HTTPS, URL có thể ở dạng `https://bitbucket.corp.example/scm/PAY/checkout-service.git`. Cần dùng đúng chứng chỉ TLS và chính sách xác thực của tổ chức; **không tắt kiểm tra chứng chỉ** để bỏ qua lỗi TLS.

### 7.4. Trường hợp fetch URL và push URL khác nhau

Git cho phép remote có URL riêng dành cho push. Ví dụ:

~~~bash
git remote -v
# origin  git@bitbucket.org:team-payments/payment-api.git (fetch)
# origin  ssh://git@git-proxy.example/PAY/payment-api.git (push)
~~~

Nếu chỉ chạy `git remote set-url origin NEW_FETCH_URL`, cấu hình `pushurl` hiện hữu có thể **vẫn trỏ đến URL cũ**. Hãy lấy URL push mới hợp lệ từ cấu hình của hệ thống đích, rồi cập nhật và kiểm tra cả hai:

~~~bash
git remote set-url origin git@bitbucket.org:team-payments/checkout-service.git
git remote set-url --push origin ssh://git@git-proxy.example/PAY/checkout-service.git
git remote -v
git remote get-url --push origin
~~~

Đây là ví dụ cho tổ chức có proxy riêng; đừng dùng host `git-proxy.example` nếu tổ chức không có hệ thống này. Với nhiều `pushurl` cho cùng một remote, cần kiểm kê và cập nhật **từng URL**, tránh thao tác thay nhầm hoặc đẩy mã vào đích không dự kiến.

### 7.5. Nếu remote không có tên origin

`origin` chỉ là tên mặc định thường được đặt khi clone Git. Một số quy trình dùng `upstream` hoặc `company`:

~~~bash
git remote -v
# upstream  git@bitbucket.org:team-payments/payment-api.git (fetch)
# upstream  git@bitbucket.org:team-payments/payment-api.git (push)

git remote set-url upstream git@bitbucket.org:team-payments/checkout-service.git
git ls-remote --heads upstream
~~~

Không sử dụng `git remote add origin ...` nếu remote `origin` đã tồn tại; lệnh thêm mới sẽ báo lỗi **remote origin already exists**. Chọn đúng remote hiện có bằng `git remote -v`.

## 8. Kiểm tra kết nối, phân quyền và luồng PR sau đổi tên

### 8.1. Các bước kiểm tra không làm thay đổi mã

~~~bash
# Quan sát cấu hình Git
git remote -v
git remote get-url origin
git remote get-url --push origin

# Kiểm tra khả năng truy cập và liệt kê nhánh remote
git ls-remote --heads origin

# Tải thông tin nhánh về local (không tự merge vào branch hiện tại)
git fetch origin

# Xem trạng thái local và nhánh tracking
git status --short --branch
git branch -vv
~~~

`git ls-remote --heads origin` là một phép kiểm tra đọc từ remote; nó không chứng minh tài khoản có quyền **push**. `git fetch origin` chỉ cập nhật dữ liệu/ref theo cơ chế fetch của Git, không tự động merge vào nhánh làm việc. Nếu phép kiểm tra thất bại, hãy xác định vấn đề là **URL**, **mạng**, **xác thực** hay **quyền** trước khi thay đổi thêm.

### 8.2. Kiểm tra push bằng nhánh được phép

Trong môi trường thử nghiệm, có thể dùng:

~~~bash
# Không gửi thay đổi thật lên server
git push --dry-run origin HEAD:refs/heads/feature/rename-check
~~~

`--dry-run` hữu ích để xem Git chuẩn bị gửi gì, nhưng **không bảo đảm** đã kiểm tra đủ các hook, chính sách branch hoặc quyền merge trên server. Nếu cần chứng minh khả năng push, hãy thực hiện một push thật trên nhánh thử đã được phê duyệt, theo quy trình PR của nhóm; không thử `--force` hoặc ghi vào `main` chỉ để kiểm tra.

Sau khi đọc/ghi hoạt động, tạo hoặc mở một PR thử thích hợp, xem reviewer, build status, comment, branch restrictions và merge checks. Đường dẫn PR được chia sẻ ở tài liệu/issue tracker cần được cập nhật nếu chứa slug cũ.

## 9. Rà soát phụ thuộc: Pipelines, runner, webhook, API và submodule

### 9.1. Bitbucket Pipelines (Cloud)

Với rename trong **cùng repository** của Bitbucket Cloud, file `bitbucket-pipelines.yml` vẫn nằm trong Git như trước; không cần tạo lại file chỉ vì tên kho mã thay đổi. Tuy nhiên:

- Rà soát script trong Pipeline có **hardcode** URL clone, tên repo hoặc endpoint API.
- Kiểm tra biến/tên dịch vụ được cấu hình bằng tay; những biến hệ thống mô tả repository như `BITBUCKET_REPO_SLUG` có thể phản ánh slug mới và làm thay đổi điều kiện/script dựa trên tên repo.
- Kiểm tra **Repository variables**, **Deployment variables**, quyền deployment và token dùng cho bước phát hành.
- Chạy một pipeline thử theo nhánh/PR phù hợp và xác minh phần checkout, build, test, artifact, release.
- Nếu chạy trên **self-hosted runner**, kiểm tra runner còn online, được chọn đúng nhãn và vẫn truy cập dependency/registry/mạng cần thiết.

Đổi tên repository không phải là lý do để cấp thêm quyền quản trị hay bỏ qua merge checks. Các kiểm tra branch/PR và chính sách deploy cần tiếp tục hoạt động như trước.

### 9.2. CI bên ngoài: Jenkins, Bamboo và các công cụ khác

Một job Jenkins có thể lưu URL cũ ở mục SCM, shared library, pipeline code, webhook hoặc credential mapping. Sau rename:

1. Mở cấu hình repository source của job và thay URL mới.
2. Xác minh khóa SSH/token hoặc tài khoản dịch vụ được phép đọc repository.
3. Cập nhật đường dẫn nhận webhook hoặc bộ lọc repository slug nếu có.
4. Thử checkout/build từ một branch cho phép và kiểm tra build status trả về Bitbucket.
5. Kiểm tra điều kiện merge checks nếu chúng yêu cầu build thành công trước merge.

Trên Data Center, cùng nguyên tắc này áp dụng cho hook, app tích hợp và các hệ thống CI kết nối project key/repo slug cụ thể.

### 9.3. Webhook và tích hợp REST API

Bitbucket Cloud có sự kiện **`repo:updated`** khi dữ liệu repository thay đổi, với các trường như `changes.name` và `changes.full_name` phản ánh giá trị cũ/mới. Những consumer kiểm tra chính xác chuỗi `workspace/old-slug` có thể bỏ qua hoặc xử lý sai event sau rename.

Ví dụ minh họa logic của consumer (không phải webhook payload đầy đủ):

~~~json
{
  "event": "repo:updated",
  "old_full_name": "team-payments/payment-api",
  "new_full_name": "team-payments/checkout-service"
}
~~~

Trong payload thật của Bitbucket Cloud, event key thường đến từ header của webhook; cấu trúc chi tiết dùng **`repository`** và **`changes`**, không phải ba trường minh họa ở trên. Vì vậy, **đọc schema sự kiện chính thức và quan sát payload thực tế** trước khi sửa parser hoặc bộ lọc.

Đối với API: đường dẫn Cloud thường có dạng `/2.0/repositories/{workspace}/{repo_slug}`; Data Center có dạng tài nguyên project/repository riêng, ví dụ `/rest/api/1.0/projects/{projectKey}/repos/{repositorySlug}`. Sau rename, cập nhật slug trong code và biến cấu hình. Nếu tích hợp có thể dùng **ID ổn định** thay vì tên/slug (và API hỗ trợ trường đó), hãy xem xét để giảm phụ thuộc vào đường dẫn hiển thị.

### 9.4. Submodule, Git LFS và các tham chiếu khác

Repo A có thể khai báo repo B là submodule trong file `.gitmodules`. Nếu B đổi tên, cập nhật URL trong file cấu hình này bằng quy trình commit/review bình thường. Ví dụ:

~~~ini
[submodule "libs/payment-sdk"]
    path = libs/payment-sdk
    url = git@bitbucket.org:team-payments/checkout-sdk.git
~~~

Trên bản clone của repo chứa submodule, sau khi đã thay URL và đồng bộ thay đổi:

~~~bash
git submodule sync --recursive
git submodule update --init --recursive
~~~

Không sửa `.gitmodules` chỉ trong máy riêng mà quên commit/push qua PR; các thành viên và runner khác vẫn đọc cấu hình cũ. Nếu dùng **Git LFS** với URL tùy chỉnh, kiểm tra riêng cấu hình `lfs.url` và kết nối LFS; không giả định URL LFS luôn giống remote Git. Kiểm tra thêm các quy tắc rewrite Git như `url.*.insteadOf`, mirror, deploy key, container build context, README badge, wiki và công cụ theo dõi issue.

## 10. Bảng chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `fatal: repository ... not found` | URL chứa slug cũ, sai workspace/project hoặc thiếu quyền | Copy URL mới từ Clone; kiểm tra `git remote -v`, quyền và trạng thái repo |
| `remote: Permission denied (publickey)` | SSH key chưa được gắn vào đúng tài khoản, host/key khác | Kiểm tra khóa SSH và xác thực theo hướng dẫn Bitbucket, không tắt bảo vệ |
| `Authentication failed` với HTTPS | Credential cũ/sai, token hết hạn hoặc thiếu scope | Xác minh account, credential manager, token/quyền hiện hành |
| Fetch thành công nhưng push thất bại | Chỉ có quyền Read, push URL khác, branch restrictions hoặc hook | Xem `git remote get-url --push origin` và chính sách nhánh; không force push |
| `remote origin already exists` | Đang dùng `git remote add` thay vì sửa URL | Dùng `git remote set-url origin URL_MOI` |
| `not a git repository` | Chạy lệnh ngoài thư mục clone hoặc thiếu `.git` | Chuyển đến đúng thư mục dự án; kiểm tra vị trí Git |
| Jenkins không checkout được nhưng máy cá nhân fetch được | Job SCM vẫn dùng URL cũ hoặc credential của máy build thiếu quyền | Cập nhật job và test bằng tài khoản dịch vụ của CI |
| Pipeline chạy nhưng fail khi gọi API | Script/token phụ thuộc slug cũ | Sửa endpoint, biến, điều kiện và quyền API |
| Webhook tới nhưng bot “không nhận đúng repo” | Bộ lọc đang so sánh chuỗi repo đầy đủ cũ | Xem payload thực tế, cập nhật mapping và chạy event thử |
| Submodule không tải được | `.gitmodules` hoặc cache cấu hình submodule còn URL cũ | Sửa URL, commit thay đổi và `git submodule sync --recursive` |
| Link PR cũ không mở đúng | URL đã đổi, đường dẫn được lưu tĩnh | Mở PR ở Bitbucket hiện tại và cập nhật link trong tài liệu/ticket |
| URL trông đúng nhưng Git vẫn kết nối máy chủ khác | Cấu hình `insteadOf`/`pushInsteadOf`, proxy hoặc DNS | Kiểm tra config Git theo scope và cấu hình mạng; không tự sửa global của người khác |

**Lưu ý với SSH lần đầu:** nếu Git/SSH thông báo một host chưa được tin cậy, hãy đối chiếu fingerprint theo tài liệu chính thức hoặc chính sách quản trị nội bộ **trước khi chấp nhận**. Không xem cảnh báo host key là một bước cần bỏ qua để hoàn tất đổi tên.

## 11. Checklist triển khai cho nhóm phát triển

**Trước thay đổi**

- [ ] Xác nhận quyền admin và lý do đổi tên.
- [ ] Kiểm tra quy tắc slug, tránh xung đột tên và xác định đúng workspace/project.
- [ ] Thống kê clone, CI job, Pipelines, runner, webhook, bot, API, submodule, tài liệu, PR liên quan.
- [ ] Ghi URL cũ (không kèm secret) và thông báo lịch đổi tên cho nhóm.
- [ ] Giữ nguyên bản clone có commit chưa push hoặc thay đổi chưa commit.

**Thực hiện**

- [ ] Sửa tên tại repository settings; lưu thành công.
- [ ] Copy clone URL mới từ Bitbucket; xác minh slug thật.
- [ ] Đổi `remote` trên từng bản clone cần dùng, kiểm tra URL fetch và push.
- [ ] Cập nhật cấu hình CI/CD, webhook, consumer API, submodule và liên kết tài liệu.
- [ ] Xác minh quyền Read/Write/Admin, branch restrictions và merge checks không bị bỏ sót.

**Sau thay đổi**

- [ ] `git ls-remote` và `git fetch` hoạt động với URL mới.
- [ ] Push trên nhánh được cho phép và mở PR thử nếu quy trình yêu cầu.
- [ ] Pipelines/CI checkout, test và gửi build status thành công.
- [ ] Webhook, runner, deployment và các bot tích hợp nhận đúng repository mới.
- [ ] Team cập nhật URL trong IDE, wiki, README, ticket và automation.
- [ ] Người phụ trách ghi nhận kết quả kiểm chứng và đóng thay đổi.

## 12. Xử lý sự cố và phương án quay lại

Nếu Git fetch/push thất bại ngay sau rename:

1. **Không xóa bản clone, xóa branch hay force push.** Đầu tiên ghi lại lỗi, URL hiện tại và phạm vi ảnh hưởng.
2. Kiểm tra rename đã thực sự lưu trên Bitbucket, sao chép lại URL từ **Clone**, đối chiếu `git remote -v`.
3. Kiểm tra SSH/HTTPS, quyền repository, cấu hình `pushurl` và branch restrictions.
4. Cập nhật lại job CI/webhook/runner phụ thuộc URL; thử các thao tác đọc trước rồi mới thử push theo nhánh an toàn.
5. Nếu cần khôi phục tên cũ, **repository admin** có thể xem xét đổi tên lại trên Bitbucket sau khi kiểm tra tên/slug cũ còn khả dụng và phối hợp nhóm. Sau đó vẫn cần cập nhật lại remotes, job và liên kết; không có bảo đảm mọi cấu hình bên ngoài tự “quay lui”.

**Khôi phục URL ở máy cá nhân không phải khôi phục rename trên server.** Ví dụ `git remote set-url origin git@bitbucket.org:team-payments/payment-api.git` chỉ đổi cấu hình local; nó sẽ không sửa tên repository trên Bitbucket và có thể tiếp tục lỗi nếu server không còn phục vụ địa chỉ cũ.

## 13. Tình huống thực hành có lời giải

**Bối cảnh:** Nhóm Checkout có repository Bitbucket Cloud:

~~~text
Workspace ID : shop-platform
Tên trước    : Cart Backend
Slug trước   : cart-backend
Tên sau      : Checkout API
Slug dự kiến : checkout-api
Nhánh chính  : main
CI           : Bitbucket Pipelines + một Jenkins job triển khai staging
Tích hợp     : Webhook thông báo PR, submodule của repo smoke-tests
~~~

Bạn là repository admin và có một bản clone trên máy. Yêu cầu hoàn thành đổi tên trong cùng workspace, không mất commit, không nới lỏng chính sách PR có hai reviewer và build thành công.

### Nhiệm vụ

1. Viết thứ tự thực hiện rename, thông báo nhóm và lấy URL mới.
2. Chỉ ra lệnh Git cần chạy để cập nhật `origin` từ SSH URL cũ sang URL mới.
3. Nêu cách kiểm tra kết nối Git **mà chưa push thật**.
4. Liệt kê ít nhất bốn nơi ngoài Bitbucket repository settings cần kiểm tra.
5. Giải thích vì sao không được giải quyết lỗi bằng cách xóa bản clone cũ và dùng `git push --force`.

### Hướng giải tham khảo

**Bước 1:** Xác nhận tên `Checkout API` hợp lệ và slug `checkout-api` chưa bị dùng trong workspace. Kiểm tra commit/PR đang chạy, thông báo nhóm và ghi nhận URL cũ.

**Bước 2:** Vào Bitbucket Cloud → repository → **Repository settings → Repository details** → đổi **Name** thành **Checkout API** → lưu. Mở trang **Clone** để xác nhận URL mới; không chỉ tin slug dự kiến.

**Bước 3:** Trên bản clone local, chạy:

~~~bash
git status --short --branch
git remote -v
git remote set-url origin git@bitbucket.org:shop-platform/checkout-api.git
git remote -v
git remote get-url --push origin
git ls-remote --heads origin
git fetch origin
~~~

Nếu có `pushurl` khác `fetch URL`, cập nhật theo mục **7.4**; nếu dùng HTTPS, thay URL bằng bản HTTPS từ Clone.

**Bước 4:** Rà soát Jenkins SCM URL, webhook consumer đang lọc `shop-platform/cart-backend`, file `.gitmodules` của smoke-tests, đường dẫn tài liệu và cấu hình Pipeline. Sau đó chạy build thử, kiểm tra runner nếu sử dụng và xác minh trạng thái build gắn với PR.

**Bước 5:** Kiểm tra PR và merge checks vẫn yêu cầu hai reviewer/build thành công. Rename không cần viết lại Git history nên **không dùng force push**. Xóa clone có thể đánh mất quyền truy cập thuận tiện tới commit/file chưa đẩy, làm tăng rủi ro thất lạc công việc.

## 14. Câu hỏi tự kiểm tra

1. Repo được đổi tên trên Bitbucket, nhưng `git remote -v` vẫn trỏ URL cũ. Vì sao cần sửa và lệnh phù hợp là gì?
2. `git remote set-url` có làm thay đổi tên folder local, branch hoặc commit history không?
3. Repo Cloud có project A và B. Có thể đặt hai repository khác project nhưng cùng slug trong một workspace hay không?
4. Lệnh nào xem riêng URL dùng để **push** thay vì chỉ fetch?
5. `git ls-remote` thành công có chứng minh tài khoản được phép push vào nhánh `main` không?
6. Đổi repository Cloud sang một workspace khác có giống đổi tên repository trong cùng workspace không?
7. Khi tích hợp webhook bị lỗi sau rename, hai trường hoặc giá trị nào nên kiểm tra trước?

**Đáp án ngắn:** (1) vì Git local giữ URL riêng; dùng `git remote set-url origin URL_MOI`; (2) không; (3) không, slug phải duy nhất trong cùng workspace Cloud; (4) `git remote get-url --push origin`; (5) không; (6) không, transfer còn liên quan quyền/nhóm/owner; (7) repository slug hoặc full name cũ/mới trong payload và bộ lọc consumer.

## 15. Ghi nhớ và tài liệu tham khảo

- **Repository name** có thể tác động đến **slug**, từ đó đổi URL Git và URL trình duyệt. Luôn copy URL mới từ nút **Clone**.
- **Bitbucket Cloud** dùng **workspace ID + repo slug**; **Bitbucket Data Center** thường dùng **project key + repo slug** với host/cổng do doanh nghiệp triển khai.
- **`git remote set-url`** sửa địa chỉ kết nối ở bản clone hiện tại, giữ nguyên commit history và nội dung làm việc.
- Sau khi đổi tên, kiểm tra cả URL **fetch** và **push**, rồi kiểm tra **quyền truy cập, PR/merge checks, Pipelines/runner, webhook, CI và submodule**.
- Rename trong cùng repository **khác** transfer sang workspace/project khác; không suy rằng quyền và tích hợp đều giữ nguyên trong các loại thay đổi khác nhau.

Tài liệu chính thức để đối chiếu khi thực hành:

1. [Atlassian — Change the remote URL to your repository (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/): lệnh `git remote -v`, `git remote set-url` và hai dạng URL SSH/HTTPS.
2. [Atlassian — Consequences and considerations of renaming a Repository](https://support.atlassian.com/bitbucket-cloud/kb/consequences-and-considerations-of-renaming-a-repository/): tác động tới clone, CI/CD, URL và webhook.
3. [Atlassian — What is a repository slug?](https://support.atlassian.com/bitbucket-cloud/kb/what-is-a-repository-slug/): quy tắc slug, giới hạn và tính duy nhất.
4. [Atlassian — Bitbucket Cloud REST API: Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): cập nhật repository name có thể đổi slug/URL.
5. [Atlassian — Event payloads (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/): sự kiện `repo:updated` và trường `changes`.
6. [Atlassian — Advanced repository management (Bitbucket Data Center)](https://confluence.atlassian.com/display/BitbucketServer/Advanced%20repository%20management): quản lý và di chuyển repository ở Data Center.
7. [Atlassian — Bitbucket Data Center REST API](https://developer.atlassian.com/server/bitbucket/rest/): cập nhật repository name/slug và định danh project.
8. [Git — git-remote documentation](https://git-scm.com/docs/git-remote): `set-url`, `get-url`, `pushurl` và quản lý remote.

*Lưu ý thời điểm:* Nội dung được biên soạn dựa trên tài liệu Atlassian/Git tham khảo trong **tháng 12/2026**. Màn hình quản trị, cơ chế xác thực, chính sách quyền và endpoint API có thể thay đổi theo sản phẩm/phiên bản; trước khi triển khai production, dùng đúng tài liệu và URL từ hệ thống đang vận hành.
