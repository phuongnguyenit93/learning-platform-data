# Liên kết nhánh, commit và pull request bằng khóa công việc Jira

Trong một nhóm phát triển, **Jira issue** cho biết công việc cần thực hiện và tiêu chí hoàn thành, còn **Bitbucket Cloud** lưu mã Git, lịch sử commit và các pull request (PR) dùng để đưa thay đổi vào nhánh chung. Nếu hai hệ thống được kết nối, việc đặt **khóa công việc Jira (issue key)** đúng chỗ trong tên nhánh, commit message và tiêu đề PR giúp mọi người lần theo chuỗi: **yêu cầu → mã đã sửa → review → kết quả kiểm tra → merge**.

Bài thuộc chương **Jira và cộng tác** của mô-đun **COLLABORATION_BITBUCKET**. Đây là một mắt xích trong quy trình cộng tác qua workspace, repository Git, phân quyền, branch, code review, merge checks, Bitbucket Pipelines, webhook và runner. **Mục tiêu chính** là tạo ra liên kết phát triển có thể kiểm chứng, chứ không phải chỉ gõ một mã ticket vào văn bản.

> **Phạm vi:** Ví dụ sử dụng **Jira Software Cloud** và **Bitbucket Cloud** đã được tích hợp. Các tên tài khoản, project, repository và issue chỉ để minh họa. Giao diện, quyền hiển thị và một số tự động hóa có thể khác theo cấu hình, gói dịch vụ và phiên bản hiện hành.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện **issue key** hợp lệ như `SHOP-214` và phân biệt nó với issue title, URL, mã commit hoặc tên nhánh.
- Giải thích điều kiện để Jira hiển thị thông tin phát triển từ Bitbucket Cloud.
- Đặt issue key vào **branch name**, **Git commit message** và **pull request title** theo một quy ước nhất quán.
- Tạo branch từ Jira hoặc Git CLI, đẩy commit lên Bitbucket và mở PR có thể truy vết.
- Đối chiếu **Development** trên Jira với **Commits / Branches / Pull requests** trên Bitbucket.
- Phân biệt **liên kết phát triển** và **Smart Commits / Jira Automation** có thể tác động tới trạng thái issue.
- Tìm nguyên nhân khi Jira không hiển thị commit, branch hay PR mong đợi.
- Tránh lộ bí mật qua commit message, tên branch, PR và thông báo Jira.

## 2. Hiểu đúng issue key và ý nghĩa liên kết

### 2.1. Issue key là gì?

Một công việc Jira thường có một **khóa định danh** theo dạng `PROJECTKEY-123`. Ví dụ:

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Jira project key | `SHOP` | Mã dự án Jira, không phải tên hiển thị của project. |
| Issue number | `214` | Số định danh issue trong project. |
| Jira issue key | `SHOP-214` | Khóa đầy đủ để tham chiếu một công việc cụ thể. |
| Issue summary | `Kiểm tra địa chỉ giao hàng` | Tên mô tả công việc, không thay thế issue key. |
| URL minh họa | `https://your-site.atlassian.net/browse/SHOP-214` | Đường dẫn có thể mở issue trong Jira khi site và quyền truy cập phù hợp. |

**Khóa issue thường có dấu gạch nối `-`, không phải dấu gạch dưới `_`**. Ví dụ `SHOP_214` không tương đương `SHOP-214`. Hãy **sao chép key từ Jira**, không suy đoán key theo tên project, vì tổ chức có thể sử dụng mã project khác với tên mà nhóm quen gọi.

Một issue key có thể được dùng ở nhiều vị trí trong Git/Bitbucket:

```text
Jira issue:       SHOP-214
Branch:           feature/SHOP-214-validate-shipping-address
Commit message:   SHOP-214 fix: reject invalid shipping address
Pull request:     SHOP-214: Validate shipping addresses
```

Trong ví dụ này, ba đối tượng đều mang cùng **`SHOP-214`**. Nhờ đó thành viên nhìn vào bất kỳ đối tượng nào cũng nhận ra yêu cầu nghiệp vụ liên quan.

### 2.2. Có issue key thì tự động liên kết chưa?

**Chưa chắc.** Việc chỉ ghi `SHOP-214` vào Git không đảm bảo Jira sẽ hiển thị dữ liệu phát triển nếu **Jira và Bitbucket chưa được kết nối đúng cách**, repository không nằm trong phạm vi tích hợp hoặc tài khoản không có quyền xem.

Khi tích hợp hoạt động và dữ liệu được đồng bộ, Jira Software có thể hiển thị ở khu vực **Development** các branch, commit, pull request và trạng thái liên quan đến issue. Tên trường/nút tùy giao diện. Từ Bitbucket, thành viên cũng có thể truy cập liên kết issue Jira khi hệ thống nhận diện được khóa.

**Liên kết không phải là xác thực:** một chuỗi `SHOP-214` trong commit message không chứng minh người tạo commit là người được giao issue, không có nghĩa PR đã được phê duyệt và không tự chuyển Jira issue sang **Done**.

### Sơ đồ hành trình truy vết

```mermaid
flowchart TD
    A["Jira Software: SHOP-214\nYêu cầu và acceptance criteria"]
    B["Bitbucket branch\nfeature/SHOP-214-validate-shipping-address"]
    C["Git commits\nSHOP-214 fix: ..."]
    D["Pull request\nSHOP-214: Validate shipping addresses"]
    E["Review, merge checks và Pipelines"]
    F["Branch đích / phát hành"]
    A -->|"Issue key và tích hợp Jira–Bitbucket"| B
    B --> C
    C --> D
    D --> E
    E --> F
    B -. "Liên kết Development" .-> A
    C -. "Liên kết Development" .-> A
    D -. "Liên kết Development" .-> A
```

Các mũi tên nét đứt biểu diễn thông tin phát triển **được liên kết về Jira** khi kết nối và quyền truy cập phù hợp. Kết quả **build/deployment** có được đưa vào Jira hay không còn phụ thuộc tích hợp và cấu hình dữ liệu phát triển tương ứng.

## 3. Điều kiện trước khi thực hành

Bạn cần kiểm tra ít nhất bốn điều kiện:

1. **Jira Software Cloud và Bitbucket Cloud đã được kết nối.** Quản trị viên thiết lập kết nối theo quy trình hỗ trợ của Atlassian. Đăng nhập được cả hai sản phẩm bằng cùng tài khoản **không đồng nghĩa** chúng đã tích hợp.
2. **Repository nằm trong phạm vi kết nối.** Nếu công ty có nhiều workspace hoặc nhiều Jira site, không mặc định mọi repository đều báo dữ liệu về đúng site/project bạn đang xem.
3. **Bạn có quyền phù hợp:** xem issue Jira, xem/clone repository private, push source branch và tạo PR theo phân quyền hiện hành. Người chỉ có quyền đọc không nhất thiết được push mã.
4. **Issue thực sự tồn tại:** `SHOP-214` phải là công việc đang dùng, không phải mã giả chưa tạo trên Jira. Với bài thực hành, dùng issue và repository sandbox được cấp quyền.

### Kiểm tra tích hợp từ giao diện

- **Tại Jira:** mở issue → tìm khu vực **Development** hoặc thông tin phát triển tương đương. Nếu không thấy, cần kiểm tra loại project, quyền, kết nối ứng dụng và thiết lập theo site.
- **Tại Bitbucket:** vào repository → xem các commit/PR đã mang issue key có liên kết tới Jira hay không. Người quản trị có thể kiểm tra mục tích hợp Jira tại cài đặt workspace/repository hoặc phía Jira theo giao diện hiện tại.
- **Nếu thiếu dữ liệu:** đừng thử khắc phục bằng cách đặt lại hàng loạt tên nhánh ngay. Trước tiên xác nhận Jira site, Bitbucket workspace, repository và quyền truy cập đã đúng.

Trong môi trường tổ chức, việc thiết lập/sửa kết nối phải do người có quyền quản trị phù hợp thực hiện; người học không nên kết nối repository công ty với Jira site cá nhân để thử nghiệm.

## 4. Quy ước đặt khóa Jira trong nhánh, commit và PR

Một quy ước có ích phải **dễ đọc, nhất quán và không làm lộ thông tin nhạy cảm**.

| Đối tượng | Mẫu khuyến nghị | Ví dụ |
| --- | --- | --- |
| Branch tính năng | `feature/ISSUEKEY-mo-ta-ngan` | `feature/SHOP-214-validate-shipping-address` |
| Branch sửa lỗi | `fix/ISSUEKEY-mo-ta-ngan` | `fix/SHOP-214-empty-postal-code` |
| Branch hotfix | `hotfix/ISSUEKEY-mo-ta-ngan` | `hotfix/SHOP-214-reject-bad-address` |
| Commit message | `ISSUEKEY type: nội dung ngắn` | `SHOP-214 fix: validate postal code` |
| PR title | `ISSUEKEY: mô tả thay đổi` | `SHOP-214: Validate shipping address input` |
| PR description | Link issue + phạm vi + test | `Jira: SHOP-214` và các bước kiểm chứng |

Đây là **quy ước của nhóm**, không phải quy tắc tên branch bắt buộc của Git/Bitbucket. Bạn có thể dùng `feature/SHOP-214` hoặc cấu trúc khác, miễn được nhóm thống nhất và Jira nhận diện khóa.

**Tránh những trường hợp sau:**

- Thiếu mã project: `feature/214-fix-address` — không cho biết Jira issue key đầy đủ.
- Viết sai dấu phân cách: `SHOP_214` thay cho `SHOP-214`.
- Đưa key của issue khác vào PR để “lấy link”, khiến truy vết sai phạm vi.
- Cho mã khách hàng nhạy cảm, số hợp đồng, mật khẩu, token hoặc dữ liệu cá nhân vào branch/commit/PR title — các giá trị này có thể được ghi log và gửi qua thông báo.

### Một commit cho nhiều issue?

Về mặt kỹ thuật, một commit message hoặc PR có thể nhắc đến **nhiều issue key**. Khi đó liên kết có thể xuất hiện trên nhiều issue và làm khó việc đánh giá tác động. Nếu công việc lớn thực sự trải trên nhiều issue, nhóm nên ghi rõ issue chính, issue phụ thuộc và phạm vi trên PR. **Không cố thêm mọi issue vào mọi commit**; ưu tiên commit gắn với thay đổi mà nó thực sự thực hiện.

## 5. Cách 1 — Tạo branch trực tiếp từ issue Jira

Khi Jira Software Cloud đã kết nối với Bitbucket và người dùng có quyền cần thiết, bạn có thể tạo branch ngay trong ngữ cảnh issue:

1. Mở Jira issue, ví dụ `SHOP-214`.
2. Tìm phần **Development** hoặc hành động **Create branch**.
3. Chọn repository Bitbucket đúng workspace/project và chọn **nhánh nền** (ví dụ `develop` hoặc `main` theo quy trình nhóm).
4. Đặt tên branch chứa `SHOP-214`. Tùy giao diện, Jira có thể gợi ý sẵn tên bao gồm issue key.
5. Hoàn tất tạo branch; mở Bitbucket để xác nhận tên nhánh được tạo và nguồn Git đích.
6. Clone/fetch branch về máy nếu cần phát triển.

**Phải kiểm tra nhánh nền:** Tạo branch từ `main` trong khi công việc lẽ ra dựa vào `develop` có thể làm PR sai phạm vi hoặc thiếu thay đổi nền. Jira issue key **không quyết định** source/destination branch thay bạn.

Nếu nút **Create branch** không có, không suy ngay rằng Jira bị lỗi. Có thể kết nối chưa cấu hình, bạn thiếu quyền trên repository, giao diện khác hoặc project không có chức năng tương ứng. Khi đó có thể tạo branch bằng Git CLI như phần tiếp theo.

## 6. Cách 2 — Tạo branch có khóa Jira bằng Git CLI

Giả sử repository Bitbucket có URL HTTPS `https://bitbucket.org/acme-dev/orders-api.git` và dùng `develop` làm nhánh tích hợp. Đã xác nhận bạn có quyền clone/push.

```bash
# Chỉ dùng URL của repository đã được cấp quyền
git clone https://bitbucket.org/acme-dev/orders-api.git
cd orders-api

# Đồng bộ các remote-tracking refs
git fetch origin

# Dùng đúng nhánh nền được nhóm thống nhất
git switch -c feature/SHOP-214-validate-shipping-address origin/develop
```

Lệnh `git switch -c <new-branch> <start-point>` tạo nhánh mới từ `origin/develop`. Nếu repository thực tế không có `develop`, thay bằng nhánh tích hợp đúng; không đoán theo ví dụ.

Sau khi sửa mã, kiểm tra những tệp chuẩn bị đưa vào commit:

```bash
git status
git diff
git add src/shipping/address-validator.ts
git add test/shipping/address-validator.spec.ts
git diff --cached
git commit -m "SHOP-214 fix: validate shipping address"
git push -u origin feature/SHOP-214-validate-shipping-address
```

**Trước `git add` hoặc commit:** xem `.gitignore`, không đưa `.env`, API key, token, private key, dữ liệu khách hàng hay file build không cần thiết vào repository. Lệnh và đường dẫn ví dụ chỉ dùng với file bạn thực sự có; nếu không có các file này, thay bằng file thực tế.

### Vì sao cần gắn issue key cả vào branch lẫn commit message?

Hai cách thể hiện bổ sung nhau:

- **Tên branch** giúp người nhìn repository biết mục đích của nhánh và có thể giúp Jira hiển thị thông tin nhánh liên quan.
- **Commit message** gắn key với những thay đổi cụ thể, kể cả khi branch sau này được merge, xóa hoặc commit được đưa sang nhánh khác.
- **PR title** giúp reviewer và người phát hành biết PR đang giải quyết yêu cầu nào, đồng thời hỗ trợ liên kết và tìm kiếm trong công cụ cộng tác.

Khi review code, **đừng chỉ dựa vào tên branch**. Một branch có thể chứa nhiều commit ngoài phạm vi, và một commit có thể đến từ cherry-pick hoặc rebase; hãy kiểm tra **diff**, issue key trong commit và nội dung PR.

## 7. Tạo pull request gắn issue Jira

Sau khi push source branch lên Bitbucket:

1. Mở đúng repository `orders-api` trong Bitbucket Cloud.
2. Chọn **Pull requests → Create pull request**.
3. Chọn source `feature/SHOP-214-validate-shipping-address` và destination `develop` (hoặc nhánh đích đúng của nhóm).
4. Đặt tiêu đề có issue key, ví dụ **`SHOP-214: Validate shipping address input`**.
5. Trong description, dẫn issue Jira cùng phạm vi thay đổi, test và những điều nằm ngoài phạm vi.
6. Kiểm tra tab **Commits** và **Diff/Files changed** để tránh mã ngoài ý muốn.
7. Mời reviewer phù hợp, tạo PR rồi kiểm tra PR đã liên kết tới issue Jira hay chưa.

Ví dụ mô tả PR:

```markdown
## Jira
SHOP-214 — Kiểm tra dữ liệu địa chỉ giao hàng

## Thay đổi
- Kiểm tra mã bưu chính và trường địa chỉ bắt buộc.
- Trả lỗi xác thực đầu vào khi dữ liệu không hợp lệ.
- Thêm unit test cho mã bưu chính rỗng.

## Kiểm thử
- Unit test: pass (đối chiếu kết quả Pipelines của commit mới nhất).
- Đã thử đầu vào hợp lệ và không hợp lệ.

## Ngoài phạm vi
- Không thay đổi schema cơ sở dữ liệu hoặc logic thanh toán.
```

Nhờ tiêu đề có `SHOP-214`, người xem danh sách PR dễ nhận ra công việc liên quan. Link issue trong description giúp đọc yêu cầu thuận tiện; nhưng **liên kết phát triển tự động** còn tùy nguồn dữ liệu được tích hợp và cách hệ thống nhận diện key. Vì thế cần xác minh bằng màn hình Jira thay vì chỉ nhìn thấy chữ `SHOP-214`.

### PR title không thay thế quy tắc code review

Có Jira key trong PR **không đồng nghĩa** với:

- PR đã được reviewer phê duyệt;
- test hoặc Bitbucket Pipelines đã chạy thành công;
- merge checks đã đạt/có chế độ cưỡng chế;
- người tạo PR được quyền merge vào nhánh được bảo vệ;
- issue Jira tự chuyển trạng thái `Done` sau khi PR được tạo hoặc merge.

Jira giúp **truy vết nghiệp vụ**; Git và Bitbucket giúp **kiểm soát thay đổi mã**. Nếu muốn tự động chuyển issue dựa trên sự kiện phát triển, cần thiết lập Jira Automation, Smart Commits hoặc cơ chế được tổ chức chấp nhận — đó là các thiết lập riêng.

## 8. Kiểm tra liên kết từ Jira và từ Bitbucket

### Tại issue Jira

1. Mở `SHOP-214`.
2. Tìm khu vực **Development**.
3. Kiểm tra mục **Branches** có `feature/SHOP-214-validate-shipping-address` hay không.
4. Kiểm tra **Commits** có commit `SHOP-214 fix: validate shipping address` hay không.
5. Kiểm tra **Pull requests** có PR vừa tạo cùng trạng thái hiện tại hay không.
6. Mở từng mục để xác nhận chúng dẫn đến **đúng repository** và đúng source/destination.

### Tại Bitbucket

1. Mở danh sách branch và xác nhận branch chứa `SHOP-214`.
2. Mở commit để đọc message và diff; đối chiếu hash với thông tin xuất hiện trong Jira.
3. Mở PR, xem title, description, danh sách commit, nguồn/đích và phần review/Pipelines.
4. Nếu giao diện có liên kết Jira trên trang commit hoặc PR, kiểm tra rằng nó mở **đúng Jira site** và issue `SHOP-214`.

### Ma trận kết quả kỳ vọng

| Đối tượng đã tạo | Đâu là bằng chứng chính? | Điều cần xác minh thêm |
| --- | --- | --- |
| Branch chứa `SHOP-214` | Branch tồn tại trên Bitbucket; Jira Development có mục Branches khi được kết nối. | Đúng workspace/repository và nhánh nền. |
| Commit message chứa `SHOP-214` | Commit đã push lên remote; Jira Development có mục Commits khi đồng bộ. | Đúng commit hash, diff và người/nhóm có quyền truy cập. |
| PR title chứa `SHOP-214` | PR tồn tại; Jira Development có mục Pull requests khi được hỗ trợ/đồng bộ. | Đúng source/destination, trạng thái PR, reviewer và build. |
| PR đã merge | Bitbucket ghi trạng thái merged và branch đích đã nhận thay đổi. | Jira hiển thị trạng thái phát triển tương ứng; trạng thái **issue workflow** là câu chuyện riêng. |

**Không nhầm việc Jira hiển thị commit với việc danh tính tác giả đã được xác minh.** Author/Committer trong Git là metadata; người push, người review và người merge là các vai trò khác có thể cần đối chiếu hoạt động Bitbucket.

## 9. Liên kết phát triển khác Smart Commits như thế nào?

Việc đặt `SHOP-214` vào tên branch, commit message hoặc PR chủ yếu nhằm **liên kết và truy vết**. **Smart Commits** là một cơ chế khác: khi được hỗ trợ và cấu hình, cú pháp đặc biệt trong commit message có thể yêu cầu Jira **ghi bình luận, theo dõi thời gian hoặc chuyển trạng thái issue**.

Ví dụ cú pháp *minh họa*:

```text
SHOP-214 #comment Đã bổ sung unit test cho địa chỉ giao hàng.
SHOP-214 #time 30m #comment Hoàn tất kiểm tra đầu vào.
```

**Lưu ý quan trọng:**

- Các lệnh Smart Commits chỉ hoạt động khi tích hợp/tính năng được hỗ trợ và **tài khoản thực thi có quyền Jira tương ứng**. Cơ chế nhận diện người tạo commit có thể dựa trên ánh xạ email/tài khoản; kiểm tra cài đặt hiện hành.
- `#comment` có thể tạo bình luận trên Jira issue, nơi người có quyền xem issue hoặc người nhận thông báo có thể đọc. **Không ghi bí mật hoặc dữ liệu cá nhân** trong nội dung này.
- `#time` cần chức năng theo dõi thời gian và quyền phù hợp; tổ chức có thể không cho phép nhập worklog qua commit.
- Cú pháp `#transition` nếu được dùng phải tương ứng bước workflow và quyền thực tế; không mặc định tên `Done` hay lệnh chuyển trạng thái giống nhau ở mọi dự án.
- Commit chứa issue key **nhưng không có lệnh Smart Commit** không tự comment, không log thời gian, không chuyển trạng thái Jira chỉ vì key xuất hiện.

Nhóm có thể thay thế Smart Commits bằng **Jira Automation** dựa trên sự kiện branch/PR/merge nếu tích hợp và quyền cho phép. Cần thiết kế điều kiện chặt chẽ, tránh tự động đóng issue quá sớm khi PR vừa được mở hoặc merge vào nhánh không phải nhánh phát hành.

## 10. Tìm lỗi khi Jira không nhận diện branch, commit hoặc PR

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra phù hợp |
| --- | --- | --- |
| Jira không có khu vực **Development**. | Chưa có tích hợp Jira Software–Bitbucket, dự án/giao diện/role không hỗ trợ hoặc thiếu quyền. | Xác minh app connection và quyền bằng quản trị viên; thử issue thuộc project được tích hợp. |
| Branch đã tạo nhưng không xuất hiện trên Jira. | Thiếu key đúng dạng, branch chỉ ở local, sai workspace/repository, đồng bộ chưa hoàn tất. | Kiểm tra tên branch, `git branch -r`, remote URL và phạm vi integration. |
| Commit có key nhưng Jira không hiển thị. | Chưa push lên remote, commit ở repo chưa kết nối, issue key sai hoặc hệ thống đang cập nhật. | Xác nhận commit hash trên Bitbucket và issue key trong message; kiểm tra kết nối. |
| PR có chữ `SHOP-214` nhưng Jira không hiện. | PR ở repo/fork chưa được tích hợp, dùng Jira site khác, không đồng bộ hoặc key nằm ngoài nguồn nhận diện. | Kiểm tra đúng repo nguồn/đích, title, branch, issue URL và Development. |
| Jira hiển thị sai issue. | Gõ nhầm mã project/issue, dùng key của công việc khác hoặc nhắc nhiều key không rõ mục đích. | Đối chiếu trực tiếp issue trong Jira; sửa branch/PR title nếu phù hợp, ghi rõ key chính. |
| PR hiển thị đúng nhưng không tự chuyển issue sang Done. | Liên kết phát triển **không tự điều khiển workflow**. | Kiểm tra workflow, Smart Commits, Automation rule và quyền chuyển trạng thái. |
| Smart Commit không tạo comment hoặc worklog. | Cú pháp sai, tài khoản không được ánh xạ hoặc thiếu quyền, tính năng chưa bật. | Kiểm tra chính xác cú pháp/tính năng và quyền Jira; xem log/hướng dẫn tích hợp. |
| Người dùng thấy issue nhưng không mở được repo từ Development. | Repo private hoặc thiếu quyền Bitbucket; hai hệ thống có phân quyền riêng. | Xin quyền đúng vai trò; không biến repository private thành public để sửa lỗi hiển thị. |
| Sau squash merge, commit/PR không giống hash ban đầu. | Squash tạo commit mới; rebase/cherry-pick có thể viết lại hash. | Tìm PR, commit nguồn, message issue key và commit trên branch đích; không kết luận mất liên kết chỉ từ hash. |
| Có nhiều Jira site với cùng kiểu key. | Kết nối/định tuyến tới site khác hoặc công việc có cùng mã ở site khác. | Kiểm tra site URL `...atlassian.net`, cấu hình kết nối và issue đích. |

### Chuỗi kiểm tra kỹ thuật an toàn

```bash
# Xác nhận đang ở đúng repository Bitbucket
git remote -v

# Xác nhận branch local hiện tại
git branch --show-current

# Lấy thông tin branch đã đẩy
git fetch origin
git branch -r

# Tìm những commit trong source branch có key SHOP-214
git log origin/feature/SHOP-214-validate-shipping-address \
  --oneline --grep='SHOP-214'
```

Lệnh `git log --grep` chỉ tìm chuỗi trong **commit message tại ref đã chỉ định**. Nếu commit không xuất hiện, kiểm tra tên branch và trạng thái push; nếu xuất hiện, bạn mới chứng minh rằng key có trong **Git history của remote đang xem**, chưa chứng minh Jira đã đồng bộ.

Để kiểm tra những commit có trên source nhưng chưa có trên destination:

```bash
git log origin/develop..origin/feature/SHOP-214-validate-shipping-address --oneline
git diff --stat origin/develop...origin/feature/SHOP-214-validate-shipping-address
```

Những lệnh này hữu ích khi PR chứa quá nhiều commit hoặc nhắm sai nhánh đích. `git diff A...B` so sánh từ merge-base tới `B`, không đồng nghĩa PR chắc chắn sẽ merge thành công; vẫn cần xem conflict, review và merge checks trên Bitbucket.

## 11. Trường hợp đặc biệt: nhiều nhánh, nhiều PR và thay đổi phát hành

### Một issue có nhiều PR

Ví dụ `SHOP-214` cần sửa backend và frontend trong hai repository:

```text
orders-api:  feature/SHOP-214-shipping-validation
shop-web:    feature/SHOP-214-shipping-error-message
```

Mỗi repository có PR riêng và cùng tham chiếu `SHOP-214`. Jira có thể giúp người theo dõi thấy các thay đổi của cùng công việc. Khi review, vẫn phải kiểm tra **từng PR**, vì một PR đã merge không bảo đảm PR khác đã hoàn tất.

### Một PR chứa nhiều issue

Nếu một thay đổi bắt buộc liên quan cả `SHOP-214` và `SHOP-215`, phần mô tả PR nên ghi rõ lý do ghép hai công việc, phạm vi và tiêu chí kiểm thử. Nếu chúng độc lập, tách PR để dễ review và phát hành có kiểm soát. Đừng thêm issue key không liên quan chỉ để “đủ liên kết”.

### Squash, rebase, cherry-pick và backport

- **Squash merge** gom nhiều commit thành một commit mới; cần giữ mô tả công việc/issue key hợp lý trong message cuối để hỗ trợ truy vết về sau.
- **Rebase** có thể tạo hash mới dù nội dung công việc tương tự. Đối chiếu theo PR, diff và metadata thay vì chỉ tìm hash cũ.
- **Cherry-pick/backport** sang nhánh release tạo commit mới cho thay đổi tương tự; nên ghi rõ issue key và phiên bản nhận fix, đồng thời gắn PR release riêng nếu quy trình yêu cầu.
- **Branch bị xóa sau merge** không đồng nghĩa mọi liên kết Jira sẽ biến mất; nhưng không nên dùng branch name là **dấu vết duy nhất**. Commit message và PR có key giúp truy vết bền hơn.

### Trạng thái phát hành và trạng thái Jira issue

Một thay đổi `SHOP-214` đã merge vào `develop` có thể **chưa được phát hành** cho người dùng cuối. Jira workflow nên phân biệt (nếu tổ chức cần) “đã review/merge”, “đã triển khai thử nghiệm” và “đã phát hành”. Không tự động đóng công việc chỉ vì một PR bất kỳ đã merge, trừ khi đó là quy tắc nghiệp vụ đã được xác nhận.

## 12. Bài thực hành: truy vết `SHOP-214` từ Jira tới PR

**Tình huống:** Nhóm xây dựng chức năng kiểm tra địa chỉ giao hàng. Jira issue `SHOP-214` yêu cầu từ chối địa chỉ thiếu mã bưu chính. Repo sandbox Bitbucket được kết nối với Jira và có nhánh `develop`. Nếu không có môi trường tích hợp thực tế, dùng các tên giả để làm bài trên giấy; **không tạo tài nguyên thật ngoài phạm vi được giao**.

### Phần A — Chuẩn bị

1. Mở issue Jira và ghi lại **issue key**, acceptance criteria và trạng thái hiện tại.
2. Kiểm tra có khu vực **Development** hay không; nếu thiếu, ghi nhận đó là điều kiện cần xác minh.
3. Xác định Bitbucket workspace/repository và nhánh nền đúng của nhóm.
4. Chọn quy ước: `feature/SHOP-214-validate-shipping-address`.

### Phần B — Tạo mã và PR

1. Tạo branch từ issue trong Jira hoặc bằng Git như phần 5–6.
2. Sửa một tệp ví dụ/test liên quan; commit với message `SHOP-214 test: reject missing postal code`.
3. Push branch lên Bitbucket, mở PR vào nhánh đích phù hợp.
4. Đặt PR title `SHOP-214: Validate shipping address` và description có link issue, phạm vi, kết quả test và phần ngoài phạm vi.
5. Kiểm tra hai đầu PR, changed files, commits, reviewer và Pipeline; không cần merge thật để hoàn thành bài thực hành.

### Phần C — Đối chiếu bằng chứng

Hoàn thành bảng:

| Nơi kiểm tra | Thông tin cần ghi |
| --- | --- |
| Jira issue | Issue key, URL, acceptance criteria, trạng thái workflow. |
| Bitbucket branch | Tên branch, repository và nhánh nền. |
| Git commit | Hash, commit message chứa issue key, tệp thay đổi. |
| Pull request | PR ID/link, source, destination, title, trạng thái review. |
| Jira Development | Branch/commit/PR nào đã hiển thị; mục nào chưa, và giả thuyết vì sao. |

Sau đó trả lời:

1. Nếu chỉ đặt `SHOP-214` trong branch nhưng commit message không có key, khả năng truy vết thay đổi về sau có nhược điểm gì?
2. Vì sao Jira có thể không hiển thị dữ liệu dù bạn đã push thành công?
3. Commit chứa key và xuất hiện trong Jira có chứng minh bạn là người được giao issue không?
4. Vì sao PR được liên kết Jira vẫn cần reviewer, merge checks và Pipelines?
5. Nếu PR merge vào `develop`, có thể kết luận tính năng đã phát hành chưa?
6. Smart Commit khác một commit message có issue key thông thường ở điểm nào?

**Gợi ý trả lời:** (1) Khi branch bị xóa/squash/backport, ít dấu vết khóa trên commit cụ thể; (2) sai site/repo, tích hợp chưa bật, thiếu quyền, lỗi key hoặc chờ đồng bộ; (3) không, metadata và quyền giao việc là các thông tin riêng; (4) Jira key chỉ tạo liên kết; (5) chưa, cần xác nhận deployment/release; (6) Smart Commits có lệnh đặc biệt có thể tác động tới Jira khi được hỗ trợ và có quyền.

## 13. Checklist dùng trong nhóm

- [ ] Jira issue key được sao chép từ **đúng Jira site** và đúng issue.
- [ ] Workspace/repository Bitbucket nằm trong phạm vi tích hợp đã được quản trị viên xác nhận.
- [ ] Branch name chứa key chính xác và được tạo từ nhánh nền đúng.
- [ ] Commit message mô tả thay đổi và chứa issue key liên quan.
- [ ] PR title/description chỉ rõ issue chính, phạm vi, cách kiểm thử và nhánh đích.
- [ ] PR có diff đúng công việc; không chứa commit/tệp ngoài phạm vi.
- [ ] Jira **Development** đã hiển thị branch/commit/PR như kỳ vọng, hoặc vấn đề đồng bộ đã được ghi nhận.
- [ ] Không nhầm sự xuất hiện của issue key với approval, merge hoặc trạng thái Jira Done.
- [ ] Các điều kiện review, merge checks và Bitbucket Pipelines đã được kiểm tra độc lập.
- [ ] Không có dữ liệu nhạy cảm trong branch name, commit message, PR title, description và Smart Commit.
- [ ] Thông tin phát hành/triển khai được xác nhận từ hệ thống thực tế, không suy ra chỉ từ PR merged.

## 14. Tài liệu tham khảo chính thức

- [Atlassian — Connect Bitbucket Cloud to Jira Software Cloud](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/): kết nối hai nền tảng để theo dõi hoạt động phát triển.
- [Atlassian — View development information for an issue](https://support.atlassian.com/jira-software-cloud/docs/view-development-information-for-an-issue/): cách xem branch, commit và pull request từ Jira.
- [Atlassian — Create a branch from an issue](https://support.atlassian.com/jira-software-cloud/docs/create-a-branch-from-an-issue/): tạo nhánh trong ngữ cảnh Jira issue.
- [Atlassian — Refer to Jira issues in your Git commits](https://support.atlassian.com/bitbucket-cloud/docs/refer-to-jira-issues-in-your-git-commits/): dùng issue key trong Git để hỗ trợ liên kết.
- [Atlassian — Use Smart Commits](https://support.atlassian.com/bitbucket-cloud/docs/use-smart-commits/): cú pháp và giới hạn khi thực hiện hành động trên issue từ commit message.
- [Atlassian — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/): tạo PR, kiểm tra nhánh nguồn/đích và review thay đổi.

## Tổng kết

Để liên kết Jira với Bitbucket hiệu quả, hãy dùng **đúng issue key** trong **branch name**, **commit message** và **PR title**, đảm bảo hai hệ thống đã kết nối rồi **kiểm tra lại Development trong Jira**. Từ đó nhóm có thể lần theo công việc từ yêu cầu đến mã nguồn và hoạt động review. Tuy nhiên, **liên kết không thay thế phân quyền, approval, merge checks, Pipelines hoặc quy trình phát hành**; trạng thái Jira chỉ thay đổi theo thao tác người dùng hay tự động hóa được cấu hình riêng. Sự kết hợp giữa khóa công việc rõ ràng, diff đúng phạm vi và bằng chứng kiểm chứng giúp việc cộng tác và truy vết đáng tin cậy hơn.
