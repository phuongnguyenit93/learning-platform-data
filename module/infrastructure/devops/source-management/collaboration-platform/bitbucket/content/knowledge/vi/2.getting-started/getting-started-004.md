# Nhận diện các khu vực mã nguồn, pull request và cấu hình trong Bitbucket

> **Phạm vi:** Bitbucket Cloud, trong chương **Bắt đầu** của lộ trình **COLLABORATION_BITBUCKET**. Bài học tập trung vào cách định vị và đọc giao diện trước khi thay đổi mã hoặc cấu hình. Tên và vị trí một số nút có thể thay đổi theo phiên bản giao diện, quyền truy cập và gói dịch vụ.

Bitbucket là nền tảng cộng tác phát triển dựa trên Git. Một nhóm thường dùng **workspace** để tập hợp thành viên và dự án, **repository** để lưu mã cùng lịch sử Git, **branch** để phát triển thay đổi, **pull request (PR)** để thảo luận và xét duyệt trước khi gộp mã, và các khu vực **Settings/Pipelines** để quản trị quy trình làm việc. Biết mỗi khu vực trả lời câu hỏi gì sẽ giúp bạn kiểm tra thay đổi mà không nhầm lẫn giữa mã nguồn, phiên bản đang xem, quyền truy cập và trạng thái triển khai.

## Kết quả học tập

Sau bài này, bạn có thể:

1. Đi từ workspace đến project, repository, nhánh và tệp mã nguồn cụ thể.
2. Phân biệt **Source**, **Commits**, **Branches** và **Pull requests**; giải thích dữ liệu hiển thị ở từng khu vực.
3. Mở một PR, nhận diện nhánh nguồn/đích, phần khác biệt mã, thảo luận, người review và trạng thái kiểm tra.
4. Xác định nơi tìm các cấu hình ở cấp workspace, project, repository và trong tệp Git, tránh thay đổi sai phạm vi.
5. Tìm vị trí theo dõi Pipeline, webhook và runner khi cần điều tra quy trình CI/CD.

**Điều kiện thực hành:** Có tài khoản Bitbucket Cloud và quyền xem một repository mẫu. Các thao tác đọc giao diện không yêu cầu quyền quản trị; việc tạo branch, PR, sửa cấu hình hoặc merge tùy thuộc quyền được cấp.

## 1. Bản đồ điều hướng: từ nhóm đến tệp mã

Hãy hình dung một nhóm đang phát triển dịch vụ `payment-api`:

```text
Bitbucket Cloud
└── Workspace: acme-platform
    ├── Project: BACKEND
    │   ├── Repository: payment-api
    │   │   ├── Source
    │   │   │   ├── branch: main
    │   │   │   └── src/, tests/, README.md, bitbucket-pipelines.yml
    │   │   ├── Commits
    │   │   ├── Branches
    │   │   ├── Pull requests
    │   │   ├── Pipelines / Deployments (nếu được bật)
    │   │   └── Repository settings
    │   └── Repository: invoice-worker
    └── Workspace settings
```

Đây là **ví dụ minh họa**, không phải tên workspace hoặc repository có sẵn của người học. Project là nơi nhóm các repository liên quan; repository là một kho Git độc lập, chứa file, branch, commit và các PR của chính nó. Cùng một tài khoản có thể tham gia nhiều workspace, vì vậy luôn kiểm tra workspace hiện tại trước khi thao tác.

Một URL repository Bitbucket Cloud thường có cấu trúc:

```text
https://bitbucket.org/<workspace-id>/<repo-slug>/
```

Ví dụ khi cần báo lỗi, gửi URL của **đúng repository/PR/commit** để đồng đội mở cùng vị trí; tên tệp đơn lẻ không đủ vì nhiều branch có thể có cùng tệp.

| Cấp/khu vực | Đối tượng quản lý hoặc hiển thị | Câu hỏi thực tế |
| --- | --- | --- |
| **Workspace** | Thành viên, nhóm, project và các repository thuộc không gian làm việc | Tôi đang ở workspace nào? Ai quản lý phạm vi chung? |
| **Project** | Tập hợp repository và có thể có quyền theo project | Repository của dịch vụ này thuộc nhóm dự án nào? |
| **Repository** | Mã nguồn Git, lịch sử và thiết lập của một kho mã | Tôi đã mở đúng kho mã cần làm việc chưa? |
| **Source** | Cây thư mục/tệp ở branch hoặc commit được chọn | Phiên bản nào của tệp đang được hiển thị? |
| **Commits / Branches** | Lịch sử thay đổi / các nhánh phát triển | Thay đổi đã được commit chưa, nằm ở nhánh nào? |
| **Pull requests** | Đề nghị gộp mã, review, nhận xét, kiểm tra | Nhóm đang đề xuất gộp điều gì vào nhánh nào? |
| **Settings** | Phân quyền, chính sách nhánh, tự động hóa, tích hợp | Cần điều chỉnh quy tắc nào, ở cấp nào? |

**Cách tự định vị:** từ avatar hoặc danh sách workspace chọn workspace phù hợp; mở **Projects** hoặc **Repositories**, chọn repository; sau đó dùng thanh điều hướng của repository để vào **Source**, **Commits**, **Branches** hay **Pull requests**. Tùy bố cục, các mục có thể nằm ở thanh bên hoặc menu khác.

## 2. Nhận diện khu vực mã nguồn (Source)

Mở repository và chọn **Source**. Đây là nơi xem **nội dung của một phiên bản Git** trong trình duyệt.

Bạn cần quan sát bốn thành phần:

- **Bộ chọn branch/commit:** thường ở phần trên của cây tệp. Nếu đang chọn `main`, bạn xem trạng thái tệp của nhánh `main`; đổi sang `feature/validate-payment` có thể thấy nội dung khác.
- **Cây thư mục và đường dẫn (breadcrumb):** cho biết vị trí tệp, ví dụ `src/api/payment.ts`. Nhấn thư mục để đi sâu, nhấn breadcrumb để quay lên.
- **Khung nội dung tệp:** hiển thị mã hoặc bản xem trước, có thể có tùy chọn xem lịch sử hoặc chỉnh sửa khi đủ quyền.
- **Thông tin commit:** liên kết đến commit liên quan, hữu ích để biết thay đổi đã được ghi nhận trong Git.

Ví dụ một repository dịch vụ có thể gồm:

```text
payment-api/
├── README.md                 # Hướng dẫn dự án
├── src/                      # Mã ứng dụng
│   └── api/payment.ts
├── tests/                    # Kiểm thử
│   └── payment.test.ts
├── .gitignore                # Các mẫu tệp Git bỏ qua
└── bitbucket-pipelines.yml   # Định nghĩa quy trình CI/CD nếu sử dụng Pipelines
```

Các tên thư mục `src/`, `tests/` chỉ là quy ước của dự án ví dụ, **không phải** cấu trúc bắt buộc của Bitbucket.

### Một tệp, hai phiên bản

Giả sử `main` có:

```typescript
export const isValidAmount = (amount: number) => amount > 0;
```

Còn `feature/validate-payment` có:

```typescript
export const isValidAmount = (amount: number) =>
  Number.isFinite(amount) && amount > 0;
```

Trong **Source**, bạn chọn từng branch để xem **toàn bộ trạng thái tệp** tại branch đó. Để nhìn rõ dòng nào được thêm, xóa hoặc sửa trong đề xuất thay đổi, hãy mở **Pull requests → Files changed**, hoặc chọn một commit để xem diff của commit.

> **Cần phân biệt:** Source của Bitbucket không hiển thị các thay đổi chưa commit trong máy bạn. Tệp đã sửa cục bộ nhưng chưa `git commit` và `git push` sẽ chưa xuất hiện trên repository từ xa.

## 3. Đọc Commits và Branches

**Commits** là lịch sử các ảnh chụp thay đổi được ghi trong Git. Danh sách thường giúp nhận biết mã commit rút gọn, thông điệp, tác giả, thời điểm và nhánh có liên quan. Mở một commit để xem nội dung khác biệt do commit đó tạo ra.

**Branches** liệt kê các nhánh; tại đây bạn tìm tên nhánh và có thể kiểm tra nhánh phát triển của một tính năng. Branch thực chất là một tham chiếu đến commit trong Git, không phải một repository thứ hai.

| Mục | Thể hiện | Khi nào nên mở |
| --- | --- | --- |
| **Source** | Trạng thái tệp tại branch/commit đang chọn | Đọc mã hoặc tìm file cấu hình |
| **Commits** | Từng commit và diff của commit | Tìm thay đổi nào đã được ghi nhận, do ai thực hiện |
| **Branches** | Danh sách nhánh trong repository | Xác định nhánh tính năng, nhánh đích, nhánh đã tồn tại |
| **Pull requests** | Tập hợp thay đổi dự kiến gộp từ source vào destination | Review toàn bộ thay đổi và thảo luận trước khi merge |

Ví dụ quy trình Git ở máy phát triển:

```bash
git switch main
git pull
git switch -c feature/validate-payment
# Sửa tệp và chạy kiểm thử tại máy
git add src/api/payment.ts tests/payment.test.ts
git commit -m "Validate payment amount"
git push -u origin feature/validate-payment
```

Sau khi push, kiểm tra **Branches** để tìm `feature/validate-payment`, **Commits** để tìm commit mới, rồi tạo PR để đề nghị gộp vào `main`. Tên nhánh đích thực tế phụ thuộc quy ước repository; nhiều dự án không dùng `main`.

## 4. Nhận diện khu vực Pull requests và code review

Một **pull request (PR)** đề nghị gộp thay đổi từ **source branch** vào **destination branch**. PR không phải một bản sao repository, cũng không tự có nghĩa là mã đã được merge hoặc triển khai.

Ví dụ:

```text
Repository: payment-api
Source:      feature/validate-payment
             │
             └── Pull request #42: "Validate payment amount"
                                      │
Destination: main  ◄──────────────────┘
```

### 4.1. Danh sách PR

Từ repository, mở **Pull requests**. Tùy giao diện, bạn có thể tìm, lọc PR đang mở hoặc đã hoàn thành. Trên trang danh sách hoặc trang chi tiết, đọc tối thiểu:

- **Title / Description:** lý do thay đổi, bối cảnh và cách xác minh.
- **Source → Destination:** nhánh đưa mã đi và nhánh nhận mã; đây là thông tin phải xác nhận trước khi merge.
- **Author / Reviewers:** người tạo đề nghị và những người được nhờ review.
- **State:** thường gặp `Open`, `Merged`, `Declined`; `Open` vẫn có thể cần sửa hoặc còn chờ điều kiện.
- **Build status / Merge checks:** dấu hiệu kiểm tra tự động hoặc điều kiện gộp mã, nếu repository được cấu hình.

Không suy ra “sẵn sàng phát hành” chỉ vì PR đã được approve. Việc release còn phụ thuộc kiểm thử, quy trình triển khai và chính sách nhóm.

### 4.2. Ba vùng quan trọng trong một PR

Các PR của Bitbucket Cloud hiện có các vùng **Overview**, **Files changed** và **Commits**; vị trí cụ thể có thể được điều chỉnh theo giao diện.

| Vùng trong PR | Nội dung cần xem | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Overview** | Mô tả, hoạt động (Activity), trao đổi, trạng thái review và các task | Vì sao sửa? Những vấn đề nào chưa được giải quyết? |
| **Files changed** | Diff của các tệp, cây file, bình luận tại dòng/tệp | Dòng nào thay đổi và ảnh hưởng logic gì? |
| **Commits** | Các commit thuộc PR | Có những lần bổ sung hoặc sửa đổi nào? |

Khi review **Files changed**:

1. Xác nhận source/destination trước, tránh review nhầm nhánh.
2. Dùng cây tệp để xem hết các file bị tác động, kể cả kiểm thử và cấu hình.
3. Trong diff, dấu `+` thường chỉ dòng được thêm, dấu `-` chỉ dòng bị xóa; có thể chuyển cách xem *unified* hoặc *side-by-side*.
4. Đọc thay đổi cùng ngữ cảnh và mở cả file nếu đoạn diff chưa đủ.
5. Góp ý đúng dòng hoặc cả tệp; với việc cần xử lý, tạo **task** nếu nhóm sử dụng.
6. Khi tác giả push commit bổ sung, kiểm tra phần diff mới và các trao đổi còn mở trước khi kết luận.

**Approve** biểu thị ý kiến chấp thuận của người review. **Merge** là hành động gộp thay đổi vào nhánh đích. **Decline** đóng đề nghị hiện tại mà không gộp. Việc approve có bắt buộc trước merge hay không do merge checks và quyền của repository quyết định; nút Merge có thể bị hạn chế bởi quyền, xung đột hoặc kiểm tra chưa đạt.

### 4.3. Ví dụ đọc PR có kiểm tra chưa đạt

Giả sử PR #42 hiển thị:

```text
Title: Validate payment amount
Source: feature/validate-payment  → Destination: main
Files changed: 2
Review: 1 reviewer approved
Pipeline: failed
Outstanding tasks: 1
```

Bạn có thể kết luận **một người đã approve**, nhưng PR **chưa nên được xem là đạt yêu cầu của nhóm** vì pipeline đang lỗi và còn task. Nếu merge checks được đặt bắt buộc, Bitbucket có thể chặn merge. Người thực hiện cần mở **Pipelines** để xem log, xử lý task, push commit sửa và kiểm tra lại.

Một lỗi thường gặp là chỉ nhìn thông báo approval mà bỏ qua nhánh đích hoặc các tệp cấu hình nằm cuối danh sách diff.

## 5. Tìm đúng khu vực cấu hình

Trong Bitbucket, từ **Settings** có thể chỉ nhiều cấp. Trước khi thay đổi, hãy xác định phạm vi ảnh hưởng:

| Phạm vi | Cách tìm thông thường trên Bitbucket Cloud | Ví dụ cấu hình |
| --- | --- | --- |
| **Workspace settings** | Chọn workspace, mở menu **Settings** / biểu tượng bánh răng rồi vào **Workspace settings** | Nhóm người dùng, quản trị workspace, biến dùng chung cho Pipelines |
| **Project settings** | Mở **Projects**, chọn project, menu **… → Settings** | **Project permissions** cho các repository thuộc project |
| **Repository settings** | Mở repository, chọn **…** cạnh tên repository ở thanh bên rồi **Settings** | Quyền repo, quyền branch, merge checks, webhook, cấu hình Pipelines |
| **Tệp trong Source** | Mở tệp tại đúng branch trong repository | `.gitignore`, `README.md`, `bitbucket-pipelines.yml`, mã hoặc file cấu hình ứng dụng |

**Quy tắc định hướng:** muốn chỉnh chính sách đối với **repository**, bắt đầu ở Repository settings; muốn quyền áp dụng **cả project**, kiểm tra Project settings; muốn quản lý **nhóm thành viên/biến chung**, kiểm tra Workspace settings. Cấu hình lưu trong Git được review và thay đổi theo commit như mã thông thường.

### 5.1. Quyền truy cập và quy tắc branch

Trong **Repository settings**, người có quyền quản trị có thể gặp:

- **Repository permissions:** quyền xem (`Read`), đóng góp (`Write`) và quản trị (`Admin`) cho người dùng/nhóm. Quyền ở project có thể được áp dụng cho nhiều repository.
- **Branch restrictions:** hạn chế ai được push hoặc merge vào các branch hay mẫu branch, ví dụ `main` hoặc `release/*`.
- **Merge checks:** khuyến nghị hoặc bắt buộc các điều kiện trước merge như approval, task đã giải quyết hoặc trạng thái build thành công, tùy cấu hình/gói.
- **Default reviewers / Pull request settings:** hỗ trợ tổ chức người review và cách nhóm xét duyệt thay đổi.
- **Merge strategies:** cách tạo lịch sử khi gộp, chẳng hạn merge commit hoặc các chiến lược được repository cho phép.

Cụ thể, quyền `Write` không bảo đảm được push thẳng vào `main`: branch restrictions có thể giới hạn hành động đó. Nếu không tìm thấy menu Settings hoặc không chỉnh sửa được, hãy kiểm tra quyền và vai trò trước; không tìm cách né chính sách branch.

### 5.2. Phân biệt cấu hình Pipeline trong Git với thiết lập trong Bitbucket

**Bitbucket Pipelines** là chức năng chạy các bước CI/CD; pipeline thường được định nghĩa trong tệp `bitbucket-pipelines.yml` ở repository. Có hai nơi cần kiểm tra:

| Câu hỏi | Mở ở đâu? |
| --- | --- |
| Pipeline cần chạy những lệnh build/test nào? | **Source → `bitbucket-pipelines.yml`** trên branch liên quan |
| Lần chạy gần nhất thành công hay thất bại? | **Pipelines** của repository, chọn run rồi xem từng step và log |
| Biến môi trường repo hoặc thông tin cấu hình triển khai lưu ở đâu? | **Repository settings → Pipelines → Repository variables / Deployments** |
| Có biến dùng chung cho nhiều repository không? | **Workspace settings → Pipelines → Workspace variables** |
| Job có chạy bằng runner do nhóm quản lý không? | Khu vực **Runners** trong thiết lập Pipelines phù hợp, nếu được bật |

Ví dụ tệp Pipeline đơn giản để nhận biết trong Source:

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Test
        script:
          - npm ci
          - npm test
```

Đây là **ví dụ minh họa**, chỉ phù hợp với repository có dự án Node.js và lệnh `npm test`. Chỉnh sửa `bitbucket-pipelines.yml` là thay đổi mã có thể cần PR và review; thay giá trị **Repository variables** là thao tác cấu hình trên giao diện, cần quyền phù hợp và được kiểm soát riêng.

**Bảo mật:** không đặt token, mật khẩu hay khóa bí mật trực tiếp trong tệp YAML hoặc commit. Sử dụng cơ chế biến bảo mật và giới hạn người có quyền quản trị; không chép giá trị bí mật vào mô tả PR hoặc log.

### 5.3. Webhooks, runners và deployments nằm ở đâu?

- **Webhooks:** thường ở **Repository settings → Webhooks** (có thể thuộc nhóm *Workflow*). Webhook gửi sự kiện như push hoặc PR đến URL nhận; kiểm tra sự kiện đăng ký, endpoint và secret nếu tích hợp cần xác thực. Chỉ quản trị viên repository mới có thể tạo webhook.
- **Runners:** là tác nhân thực thi job của Pipelines trên hạ tầng được nhóm quản lý. Xem khu vực **Pipelines → Runners** trong thiết lập repository hoặc workspace tùy loại runner và quyền; đừng nhầm runner với code trong Source.
- **Deployments:** xem các môi trường/hoạt động triển khai trong phần **Deployments** của repository. Thiết lập môi trường và biến triển khai nằm ở khu vực cấu hình Pipelines/Deployments; khả năng hạn chế triển khai có thể phụ thuộc gói dịch vụ.

Cần phân biệt ba khái niệm: **Pipeline run** là quá trình chạy job; **webhook** là thông báo sự kiện gửi đến dịch vụ khác; **runner** là nơi một số job được thực thi. Sự xuất hiện của Pipeline thành công không tự chứng minh rằng phiên bản đang chạy trong môi trường production đã được cập nhật.

## 6. Một hành trình đọc giao diện từ đầu đến cuối

Tình huống: đồng đội nhờ bạn kiểm tra thay đổi “xác thực số tiền thanh toán” trước khi merge.

1. **Xác định phạm vi:** chuyển đến workspace `acme-platform`, project `BACKEND`, repository `payment-api`; kiểm tra tiêu đề repository để chắc chắn đúng kho.
2. **Đọc mã hiện tại:** mở **Source**, chọn nhánh đích `main`, tìm `src/api/payment.ts`; ghi nhớ cách ứng dụng hiện xử lý số tiền.
3. **Tìm nhánh tính năng:** vào **Branches**, tìm `feature/validate-payment`; nhánh này phải thuộc repository đang xem.
4. **Kiểm tra commit:** vào **Commits** hoặc mở danh sách commit của branch/PR; quan sát thông điệp và những lần bổ sung.
5. **Mở PR:** vào **Pull requests**, tìm PR có source `feature/validate-payment`, destination `main`; đọc tiêu đề, mô tả và người review.
6. **Đọc diff:** mở **Files changed**, xem thay đổi trong mã lẫn file kiểm thử; thêm comment nếu cần làm rõ điều kiện `NaN` hoặc trường hợp đầu vào bất thường.
7. **Đối chiếu review:** đọc **Overview**, các task chưa giải quyết, trạng thái approval và tiến trình thảo luận.
8. **Kiểm tra CI:** nếu có build status, mở **Pipelines** để xác nhận kết quả test; nếu pipeline lỗi, xem log của step thất bại.
9. **Tìm quy định merge:** nếu có quyền, xem **Repository settings → Branch restrictions / Merge checks**; nếu không có quyền thì hỏi repository admin về chính sách áp dụng.
10. **Kết luận review:** nêu rõ nguồn/đích, các tệp quan trọng, kết quả test và vấn đề còn mở; chỉ approve khi đã đọc và thấy phù hợp với tiêu chí nhóm.

Một ghi chú review tốt có thể là:

> PR #42 `feature/validate-payment` → `main`: đã xem 2 tệp thay đổi. Hàm kiểm tra có xử lý `NaN`; cần bổ sung trường hợp kiểm thử cho `Infinity`. Pipeline hiện thất bại ở bước test nên cần sửa và chạy lại trước khi đề nghị merge.

Ghi chú này liên hệ trực tiếp **vị trí** (repo/PR), **chứng cứ** (diff/test) và **hành động tiếp theo**, tránh nhận xét chung chung như “cần kiểm tra lại”.

## 7. Tra cứu nhanh khi bị lạc trong giao diện

| Bạn muốn biết… | Hãy tìm ở… | Điểm cần nhớ |
| --- | --- | --- |
| File `README.md` của nhánh `main` viết gì? | **Source**, chọn `main` | Kiểm tra branch selector trước khi đọc |
| Ai tạo ra một thay đổi cụ thể? | **Commits**, mở commit tương ứng | Người commit và người tạo PR có thể khác nhau |
| Những nhánh nào đang tồn tại? | **Branches** | Tên branch không đồng nghĩa đã có PR |
| PR đang sửa chính xác dòng nào? | **Pull requests → Files changed** | Diff thể hiện thay đổi so với nhánh đích |
| Reviewer đã trao đổi và còn task gì? | **Pull requests → Overview** | Review/comment/approval là các tín hiệu khác nhau |
| Tại sao không merge được? | **PR checks/status** và **Repository settings → Merge checks/Branch restrictions** | Có thể do quyền, xung đột, task, approval hoặc build |
| Ai có quyền push vào repository? | **Repository settings → Repository permissions**, kiểm tra cả project | Quyền repo có thể kết hợp với chính sách project/branch |
| Vì sao bài test trên CI lỗi? | **Pipelines**, chọn run và step | Log CI khác với nội dung Source |
| Tệp nào quyết định lệnh CI? | **Source → `bitbucket-pipelines.yml`** | Tệp phải tồn tại ở branch đang dùng |
| Sự kiện push được gửi sang hệ thống nào? | **Repository settings → Webhooks** | Xem trigger và endpoint |
| Pipeline sử dụng bí mật môi trường nào? | **Repository/Workspace settings → Pipelines variables** | Không cần và không nên sao chép giá trị bí mật để kiểm tra vị trí |
| Tôi không thấy một menu? | Kiểm tra workspace/repo, menu **…**, quyền và tính năng được bật | Giao diện có thể thay đổi theo vai trò hoặc gói |

## 8. Bài thực hành tự kiểm tra

**Bài A — Chỉ đọc, không tác động repository**

Dùng một repository mà bạn có quyền xem, thực hiện và tự ghi nhận:

1. Tên workspace, project, repository và branch mặc định.
2. Đường dẫn của một tệp mã nguồn và một tệp kiểm thử (nếu có).
3. Mã rút gọn và thông điệp của commit gần nhất trên branch đang xem.
4. Tên hai branch đang tồn tại, hoặc giải thích repository chỉ có một branch nếu đúng.
5. Một PR đang mở (nếu có): source, destination, trạng thái, số file thay đổi và nơi xem comment. Nếu không có PR, mô tả nơi bạn sẽ mở danh sách PR.
6. Đường dẫn dẫn tới **Repository settings**, **Pipelines** và **Webhooks** nếu quyền của bạn cho phép nhìn thấy.

**Bài B — Thực hành trên repository thử nghiệm của nhóm (nếu được cho phép)**

Tạo branch `feature/readme-navigation`, sửa một dòng trong `README.md`, commit/push rồi mở PR về branch mặc định. Trong PR, chỉ ra sự khác nhau giữa **Source**, **Files changed** và **Commits**. Nhờ một người review và kiểm tra trạng thái Pipeline nếu tính năng đã bật. Không merge hoặc thay cấu hình bảo vệ nhánh nếu đó không phải nhiệm vụ được giao.

### Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể trả lời mà không đoán:

- “Tôi đang xem repository và branch nào?”
- “Đây là nội dung file hiện tại, diff của một commit hay diff của PR?”
- “PR này đề nghị gộp từ đâu vào đâu, ai review và còn điều kiện gì?”
- “Cấu hình cần tìm nằm trong Git, repository settings, project settings hay workspace settings?”
- “Tôi phải mở trang nào để kiểm tra một lần chạy CI và sự kiện webhook?”

## Tài liệu tham khảo chính thức

- [Configure repository settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-repository-settings/)
- [Add, edit, and commit to source files — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/add-edit-and-commit-to-source-files/)
- [List branches in a repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/list-branches-in-a-repository/)
- [Create a pull request for review — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Review code in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Manage webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
