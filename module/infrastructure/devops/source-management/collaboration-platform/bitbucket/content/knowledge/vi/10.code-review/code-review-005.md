# Phê duyệt, rút phê duyệt và yêu cầu sửa đổi khi được hỗ trợ

Trong một nhóm phát triển, pull request (PR) không chỉ là nơi hiển thị những dòng mã mới. Đây còn là nơi **người rà soát (reviewer) đưa ra quyết định**: thay đổi đã đủ tốt để tích hợp hay cần chỉnh sửa trước khi chấp thuận. Ba thao tác thường gặp là **Approve** (phê duyệt), **Unapprove/Remove approval** (rút phê duyệt) và **Request changes** (yêu cầu sửa đổi). Chúng có ý nghĩa khác nhau đối với người viết mã, người duyệt và điều kiện merge.

Bài học thuộc chương **Rà soát mã** của mô-đun **COLLABORATION_BITBUCKET**. Nội dung đặt các quyết định review trong quy trình cộng tác qua workspace, repository Git, phân quyền, branch, PR, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật phát hành. Hướng dẫn chính dùng **Bitbucket Cloud**; những điểm khác biệt trên **Bitbucket Data Center** được trình bày riêng.

> **Quy tắc quan trọng:** **Approve không phải Merge**; **Request changes không phải Decline PR**; **Unapprove không xóa lịch sử review hay commit**. Mọi quyết định phải dựa trên nội dung và phiên bản mã thực sự đã xem, không chỉ dựa vào màu biểu tượng cạnh tên reviewer.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **Approved**, **Changes requested**, **chưa đưa ra quyết định**, **Unapproved** và trạng thái vòng đời PR.
2. Kiểm tra diff, commit, bình luận, task và trạng thái build trước khi phê duyệt.
3. Thực hiện **Approve** trên Bitbucket Cloud và xác nhận approval xuất hiện trong giao diện.
4. Rút approval của **chính mình** khi không còn đồng ý với nội dung thay đổi; phân biệt thao tác thủ công với reset approvals tự động.
5. Dùng **Request changes** hoặc cơ chế tương đương **khi sản phẩm/giao diện hỗ trợ**, kèm nhận xét có thể thực hiện được.
6. Đọc merge checks và giải thích vì sao nhiều approval vẫn chưa chắc cho phép merge.
7. Xử lý vòng lặp reviewer phản hồi → tác giả push commit → reviewer kiểm tra lại, kể cả PR nháp và CI/CD.

## 2. Review status khác với trạng thái của PR

**PR** đề xuất tích hợp một **source branch** vào một **destination branch**. Reviewer đưa ra ý kiến về nội dung, trong khi PR có vòng đời độc lập.

| Thuộc tính | Giá trị thường thấy | Ý nghĩa |
| --- | --- | --- |
| Vòng đời PR | **Open** | PR còn đang được xem xét |
| Vòng đời PR | **Merged** | PR đã được hợp nhất vào nhánh đích |
| Vòng đời PR | **Declined** | Đề xuất bị đóng mà không hợp nhất |
| Mức sẵn sàng | **Draft** | PR đang thực hiện, chưa đủ điều kiện merge |
| Quyết định reviewer | **Approved** | Người đó đã xem và đồng ý với thay đổi đang được xét |
| Quyết định reviewer | **Changes requested / Request changes** | Người đó yêu cầu tác giả chỉnh sửa trước khi đồng ý |
| Quyết định reviewer | **No status / Unapproved** | Chưa có approval hiện hành của người đó; không đồng nghĩa PR đã bị từ chối |

Một PR có thể đồng thời là **Open + Ready for review**, có **hai approval** và **một Changes requested** từ các reviewer khác nhau. PR cũng có thể là **Open + Draft** và đã được một người approve sớm; dù vậy, draft chưa đủ điều kiện merge.

### Phân biệt sáu hành động dễ nhầm

| Hành động | Tác động trực tiếp | Điều không nên suy diễn |
| --- | --- | --- |
| **Approve** | Ghi nhận reviewer đồng ý; có thể góp phần đạt số approvals yêu cầu | Không tự merge, không chứng minh test đạt |
| **Unapprove** | Rút approval hiện tại của chính reviewer; giảm số approvals đang được tính nếu trước đó có tính | Không hủy PR hoặc xóa comment/commit |
| **Request changes** | Đánh dấu cần sửa và gửi tín hiệu rõ tới tác giả; có thể ảnh hưởng merge checks | Không đóng PR, không tự sửa mã |
| **Comment** | Trao đổi/góp ý tại PR, file hoặc dòng code | Không mặc nhiên đặt trạng thái Changes requested |
| **Resolve task/comment** | Ghi nhận một nhiệm vụ/thread đã được xử lý | Không tự Approve hay xóa trạng thái Changes requested |
| **Decline PR** | Kết thúc vòng đời PR không merge | Không phải cách thông thường yêu cầu sửa rồi tiếp tục review |

**Không dùng Decline để diễn đạt “mình chưa duyệt vì còn lỗi”.** Đối với Bitbucket Cloud, tài liệu Atlassian nêu PR đã Declined không thể mở lại; muốn đề xuất lần nữa cần tạo PR mới. Dùng comment, task và Request changes khi muốn tác giả tiếp tục sửa **trong cùng PR**.

## 3. Cách tổ chức review trong nhóm

~~~mermaid
flowchart TD
    A["Tác giả tạo PR từ feature vào main"] --> B["Reviewer mở Diff, Commits, CI"]
    B --> C{"Đánh giá kết quả"}
    C -->|"Đạt"| D["Approve"]
    C -->|"Cần sửa"| E["Request changes hoặc task/comment"]
    C -->|"Chưa đủ dữ liệu"| F["Comment và chưa Approve"]
    E --> G["Tác giả sửa trên source branch và push"]
    F --> G
    G --> H["CI chạy trên commit mới"]
    H --> B
    D --> I{"Có commit mới hoặc phát hiện vấn đề?"}
    I -->|"Có"| J["Rút approval / review lại theo policy"]
    J --> B
    I -->|"Không"| K["Kiểm tra mọi merge checks"]
    K -->|"Đạt + có quyền"| L["Merge theo quy trình"]
    K -->|"Chưa"| B
~~~

Nên phân công rõ vai trò:

- **Tác giả:** mô tả mục đích, rủi ro, test, ảnh hưởng migration, phản hồi bình luận và cập nhật mã.
- **Reviewer:** đọc thay đổi, đưa ý kiến cụ thể, cập nhật trạng thái review theo kết quả thực tế.
- **Project/repository admin:** cấu hình default reviewers, branch restrictions và merge checks theo chính sách.
- **Người merge/release maintainer:** xác nhận các điều kiện merge và phát hành; không coi một approval là giấy phép bỏ qua CI.

## 4. Trước khi Approve: kiểm tra cái gì?

Giả sử Bitbucket Cloud có repository private `commerce/checkout-api`, source `feature/PAY-247-discount`, destination `main`, và yêu cầu hai reviewer khác nhau.

### 4.1. Xác minh PR và quyền

1. Mở đúng **workspace → repository → Pull requests → PR**.
2. Xác minh **source repository/branch** và **destination repository/branch**; với fork workflow, hai repo có thể khác nhau.
3. Kiểm tra PR **Draft hay Ready** và còn Open hay không.
4. Đọc **Title/Description**: mục đích, phạm vi, cách kiểm thử, rủi ro và rollback.
5. Đọc **Files changed**, **Commits**, bình luận cũ, task còn mở và **build status**.

Theo tài liệu Bitbucket Cloud, người có **Read permission hoặc cao hơn** có thể approve một PR. Tuy nhiên, quyền **merge** phụ thuộc quyền và branch restrictions khác; có thể đọc/approve nhưng không được merge. **Tác giả tự approve** có thể thấy trạng thái approval, nhưng **không được tính** vào điều kiện “Minimum number of approvals” của merge check Cloud.

### 4.2. Kiểm tra nội dung bằng checklist

| Nhóm kiểm tra | Câu hỏi cần trả lời |
| --- | --- |
| Đúng yêu cầu | Thay đổi có khớp ticket/spec và chỉ tác động module liên quan? |
| Luồng lỗi | Đã kiểm tra giá trị rỗng, sai định dạng, timeout, retry và trường hợp ngoài dự kiến? |
| Dữ liệu | Có xử lý phân quyền, validation, transaction, migration/rollback đúng? |
| Bảo mật | Có secret, token, dữ liệu cá nhân, truy cập trái phép, injection hoặc lộ log nhạy cảm? |
| Tính nhất quán | Naming, API contract, thiết kế exception, coding conventions đã phù hợp? |
| Kiểm thử | Test mới có kiểm tra yêu cầu, regression, negative cases? Build cuối có thành công? |
| Vận hành | Có cấu hình Pipelines, runner, webhook, deployment variables hoặc cảnh báo cần cập nhật? |
| Tác động phát hành | Có breaking change, feature flag, migration, backward compatibility, rollback? |

Nếu **diff quá lớn**, bị ẩn một số file hoặc có file binary/LFS, không phê duyệt chỉ dựa vào phần code đã tải trên giao diện. Dùng tùy chọn tải riêng file hoặc Git CLI để kiểm tra những phần chưa thấy.

### 4.3. Dùng Git để kiểm tra phạm vi trước khi review

Trong một bản clone đã có quyền đọc:

~~~bash
git status --short --branch
git remote -v
git fetch origin

# Commit chỉ có trên feature so với main
git log --oneline origin/main..origin/feature/PAY-247-discount

# Diff của feature từ merge base tới đầu source branch
git diff --stat origin/main...origin/feature/PAY-247-discount
git diff origin/main...origin/feature/PAY-247-discount
~~~

`git diff main...feature` so sánh từ **merge base đến feature**, khác với `git diff main feature` so sánh hai snapshot hiện tại. Khi source branch được cập nhật, cần **fetch lại** trước khi kiểm tra; một bản clone cũ không phản ánh commit cuối của PR.

## 5. Approve một pull request trên Bitbucket Cloud

### 5.1. Approve trực tiếp

1. Mở PR cần review và kiểm tra nhánh nguồn, đích, commit cuối.
2. Chọn **Files changed** và đọc toàn bộ phần thay đổi liên quan. Có thể xem file theo unified/side-by-side, lọc file hoặc chọn phiên bản diff phù hợp.
3. Đọc **Commits** và **Overview/Activity**, phản hồi các vấn đề còn mở.
4. Xem **Tasks**, kết quả Pipelines/CI và merge checklist.
5. Khi mã đã đáp ứng tiêu chí review, chọn **Approve** ở góc trên của PR.
6. Xác minh trạng thái reviewer hiển thị **Approved** (dấu xác nhận/biểu tượng tương ứng), và hoạt động phê duyệt được ghi vào PR.

Theo tài liệu Atlassian, nút Approve ở **góc trên bên phải** trên giao diện Cloud hiện hành. Giao diện phiên bản khác có thể thay đổi vị trí; xác nhận **người đang đăng nhập chính là reviewer dự kiến** trước khi thao tác.

**Approve là đánh giá cá nhân của reviewer**, không là một lệnh Git và không tự thay đổi nội dung branch. Tác giả có thể tiếp tục push commit mới; khi đó phải xem xét liệu approval còn hợp lệ theo chính sách repo hay không.

### 5.2. Phê duyệt khi dùng Start review / Finish review

Bitbucket Cloud hỗ trợ **review theo đợt** để tránh gửi email riêng cho từng comment:

1. Trong PR, chọn **Start review**.
2. Duyệt **Files changed** và thêm inline comments hoặc tasks. Các mục thuộc review đang soạn được giữ ở trạng thái **pending** cho đến lúc gửi.
3. Chọn **View all pending comments and tasks** để kiểm tra lại.
4. Chọn **Finish review**.
5. Trong phần **Approval status**, chọn trạng thái phù hợp như **Approve**, **Request changes** hoặc **No status**, tùy lựa chọn được giao diện cung cấp.
6. Gửi review và kiểm tra comment/task được công bố cùng trạng thái reviewer.

**Không nhầm Start review với gửi review.** Nếu chưa chọn **Finish review**, đồng đội có thể chưa thấy các pending comments. Cách gửi gộp giúp tập hợp nội dung và giảm nhiễu thông báo.

### 5.3. Khi nào chưa nên Approve?

Ví dụ reviewer tìm thấy đoạn mã:

~~~ts
export function applyDiscount(total: number, discount: number) {
  return total - discount;
}
~~~

Hàm chưa kiểm tra **discount âm**, discount lớn hơn total hoặc kiểu số không hợp lệ. Không nên approve chỉ vì test trên một happy path đã xanh. Reviewer có thể gửi bình luận:

> Hàm đang cho phép discount âm hoặc lớn hơn tổng tiền. Hãy thêm validation, test giá trị biên và xác định lỗi trả về theo contract trước khi merge.

Khi đây là lỗi chặn tính năng, reviewer nên **Request changes** nếu có chức năng và policy phù hợp; hoặc ghi **task cần giải quyết** và giữ trạng thái chưa Approve. Không tạo approval với kỳ vọng “người khác sẽ tự nhận ra”.

## 6. Rút phê duyệt (Unapprove / Remove approval)

**Unapprove** nghĩa là **rút lại sự đồng ý trước đó**. Lý do phổ biến: phát hiện lỗi sau khi approve, PR nhận commit mới chưa review, thay đổi yêu cầu sản phẩm hoặc security scan cho kết quả mới.

### 6.1. Rút approval thủ công trên Cloud

1. Mở lại **đúng PR** đang Open và xác nhận approval trước đó do **chính tài khoản của bạn** đưa ra.
2. Kiểm tra trạng thái của bạn trong vùng **Reviewers** hoặc hành động review ở đầu PR.
3. Nếu giao diện hiển thị **Remove approval**, **Unapprove** hoặc nút trạng thái approval có thể bật/tắt, dùng thao tác đó để rút approval. Một số phiên bản giao diện trình bày thao tác này bằng menu/hành động khác.
4. Nếu không thấy tùy chọn trong giao diện, **không tự đoán nút Decline**; dùng tài liệu hiện hành hoặc REST API chính thức theo quyền được cấp (mục 6.3).
5. Xác nhận reviewer không còn được đánh dấu Approved, kiểm tra hoạt động PR và thông báo cho tác giả lý do rút approval.

**Rút approval không xóa comment, task hoặc commit.** Nó cũng không đồng nghĩa **Request changes**: nếu cần tác giả sửa phần cụ thể, hãy gửi comment/task và đặt trạng thái Changes requested theo giao diện hỗ trợ.

### 6.2. Vì sao approval biến mất dù reviewer không tự rút?

Bitbucket Cloud có merge check tùy chọn **Reset approvals when the source branch is modified** (Premium). Khi bật, commit mới trên source branch làm những approval trước đó bị reset để reviewer xem lại. Có thể cấu hình **Keep approvals if there is no change to the diff** nhằm tránh reset khi chỉ có thay đổi lịch sử mà diff hiệu lực không đổi.

Điều quan trọng:

- **Không mặc định** mọi push sẽ làm mất approval trong mọi workspace/gói.
- Cần kiểm tra setting tại **Repository/Project settings → Branch restrictions / Merge checks** và chính sách áp dụng cho destination branch.
- Reset approvals tự động khác với hành động thủ công của reviewer; cả hai có thể khiến số lượng approvals còn hiệu lực giảm.
- Nếu review/merge automation phụ thuộc approval, bot cần đánh giá **trạng thái hiện tại**, không chỉ dựa vào một webhook approved cũ.

### 6.3. REST API xác thực cho trường hợp giao diện khác nhau

Bitbucket Cloud có API rút approval của **chính tài khoản xác thực**:

~~~text
DELETE /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/approve
~~~

Ví dụ với **workspace/repository/PR minh họa** và token được quản lý trong kho secrets:

~~~bash
# Không điền token thật vào URL, lịch sử shell hoặc tài liệu.
# BB_ACCESS_TOKEN phải được cấp từ secret manager và có quyền API phù hợp.
curl --request DELETE \
  --header "Authorization: Bearer $BB_ACCESS_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/commerce/checkout-api/pullrequests/42/approve"
~~~

Nếu thành công, API trả về **204 No Content**. Lệnh chỉ rút approval của **người được token xác thực**, không phải rút tùy ý approval của người khác. Kiểm tra API scopes: với OAuth/Connect là **`pullrequest:write`**; với scoped API token/Forge thường là **`write:pullrequest:bitbucket`** theo tài liệu endpoint. Cơ chế gắn token với người dùng/ứng dụng, phạm vi quyền và policy phải được kiểm tra trước khi tự động hóa.

**Đừng chạy DELETE lên PR thật chỉ để thử cú pháp.** Đây là thao tác thay đổi trạng thái review; hãy dùng PR thử trong workspace đào tạo hoặc làm khi có lý do nghiệp vụ hợp lệ và được phép.

## 7. Yêu cầu sửa đổi (Request changes) khi được hỗ trợ

**Request changes** là trạng thái review cho biết **PR cần chỉnh sửa trước khi reviewer có thể chấp thuận**. Đây là tín hiệu mạnh hơn một comment chung “có vẻ chưa ổn”.

### 7.1. Quy trình trên Bitbucket Cloud

1. Mở PR và kiểm tra source/destination, commit và kết quả CI hiện tại.
2. Đọc **Files changed**; xác định lỗi chặn, bằng chứng và hướng sửa hợp lý.
3. Viết **comment inline** gắn đúng đoạn code, hoặc tạo task cho việc phải làm.
4. Nếu giao diện hiện **Request changes** ở vùng hành động review, chọn nó; khi đang **Start review**, dùng **Finish review → Request changes** theo lựa chọn trạng thái hiển thị.
5. Xác nhận reviewer có trạng thái **Changes requested** và thông báo đủ rõ để tác giả hiểu việc cần sửa.
6. Sau khi tác giả push commit, xem lại **diff kể từ lần review trước** hoặc toàn bộ diff, xác nhận task và test trước khi Approve.

Tính năng Request changes hiện có trên **Bitbucket Cloud**, được Atlassian ghi nhận trong tài liệu review và webhook. Tuy nhiên, **khả năng nhìn thấy nút và nhãn cụ thể** có thể khác theo phiên bản UI/quyền/tích hợp. Nếu môi trường không cung cấp hành động Request changes, dùng **comment/task rõ ràng và không Approve**; đừng mô tả một bình luận thường như đã tạo trạng thái Changes requested.

### 7.2. Viết yêu cầu sửa có thể thực hiện

Một yêu cầu tốt nên có **vị trí**, **vấn đề**, **rủi ro**, **tiêu chí hoàn tất**.

| Cách diễn đạt chưa tốt | Cách diễn đạt có thể thực hiện |
| --- | --- |
| “Code này sai.” | “Ở `applyDiscount`, discount âm làm tổng tiền tăng. Thêm guard cho khoảng 0..total và unit test giá trị -1, 0, total+1.” |
| “Thiếu test.” | “Vui lòng bổ sung test khi coupon hết hạn và khi payment service timeout; expected HTTP status theo contract API.” |
| “Cần bảo mật hơn.” | “Không ghi access token vào debug log ở `payment-client.ts`; thay bằng giá trị masked và kiểm tra log CI.” |
| “Cần tối ưu.” | “Truy vấn này chạy trong vòng lặp N+1; hãy đo với 1.000 đơn hàng và đề xuất batch query nếu vượt ngưỡng.” |
| “Không thích tên này.” | “Đặt tên `expiresAtUtc` thay `time` để thể hiện múi giờ vì giá trị truyền qua nhiều service.” |

**Phân biệt mức độ góp ý:** góp ý về style nhỏ có thể là comment không chặn; lỗ hổng bảo mật, sai số tiền hoặc thiếu validation quan trọng thường là **blocking request**. Nhóm nên có quy ước rõ về mức độ thay vì coi mọi comment đều chặn merge.

### 7.3. Sau khi tác giả sửa, trạng thái Changes requested có tự biến mất?

Trên Bitbucket Cloud, merge checks có tùy chọn **Reset requested changes when the source branch is modified**, tự reset trạng thái yêu cầu sửa khi nhánh nguồn được cập nhật. Việc tùy chọn này tồn tại **không có nghĩa nó luôn được bật** hoặc mọi push đã thực sự sửa đúng lỗi.

Quy trình an toàn:

1. Tác giả đẩy commit mới lên source branch và phản hồi từng yêu cầu.
2. Reviewer đọc diff mới, chạy/kiểm tra kết quả test và xác nhận đã xử lý.
3. Nếu yêu cầu đã được đáp ứng, reviewer **gỡ trạng thái Changes requested** hoặc đổi sang **Approve** bằng chức năng mà giao diện cung cấp.
4. Nếu yêu cầu chưa đạt, giữ trạng thái yêu cầu sửa và nêu chỗ còn thiếu.
5. Kiểm tra merge checklist và quyền trước khi merge.

**Một webhook hoặc push commit không phải bằng chứng lỗi đã được sửa**; tính đúng đắn phải được kiểm tra trên mã mới.

### 7.4. API hỗ trợ trạng thái yêu cầu sửa

REST API Cloud có các endpoint riêng:

~~~text
POST   /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/request-changes
DELETE /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/request-changes
~~~

Các endpoint này đại diện cho **yêu cầu sửa đổi** và **gỡ yêu cầu sửa đổi** của người được xác thực, không phải hành động Decline. Chỉ dùng khi hệ thống tích hợp có quyền, token scope và quy trình kiểm soát phù hợp; để thêm giải thích cho tác giả, sử dụng comment/task song song.

## 8. Data Center: Approve, Unapprove và Request changes

Bitbucket Data Center dùng cấu trúc **instance → project → repository** và giao diện review có thể khác Cloud. Theo tài liệu **Bitbucket Data Center 11.0**:

1. Mở PR của project/repository tương ứng.
2. Đọc **Overview**, **Diff** và **Commits**, cùng các comment, tasks và build status.
3. Trong phần status của reviewer ở đầu PR, chọn **Approve** nếu đồng ý.
4. Chọn **Request changes** nếu cần tác giả sửa; bổ sung comment rõ về vấn đề.
5. **Nhấn lại chính nút trạng thái đang chọn** hoặc chọn trạng thái khác để đổi/gỡ trạng thái review, theo hướng dẫn giao diện Data Center.
6. Kiểm tra trạng thái reviewer và các merge checks trước khi chuyển trách nhiệm cho tác giả/người merge.

### 8.1. Tên trạng thái qua các phiên bản

Tài liệu các bản Data Center cũ từng dùng nhãn **Needs work**; ở bản mới, giao diện dùng **Request changes**. Theo REST API Data Center, mã nội bộ **`NEEDS_WORK`** vẫn được sử dụng, dù giao diện từ phiên bản **8.10** hiển thị **Requested changes**. Các giá trị API thường gặp là:

~~~text
APPROVED    - Reviewer đã chấp thuận
UNAPPROVED  - Reviewer chưa có approval
NEEDS_WORK  - Reviewer yêu cầu tác giả sửa (UI: Request changes)
~~~

Không tự sao chép JSON/API URL của Bitbucket Cloud để thao tác Data Center: **endpoint, cách xác thực, permission và phiên bản REST API khác nhau**. Nếu Data Center dùng plugin riêng cho quy trình review, cần kiểm tra tính năng tương ứng trước khi hướng dẫn đồng nghiệp.

### 8.2. So sánh Cloud và Data Center

| Nội dung | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Approve | Nút Approve và tùy chọn trong **Finish review** | Status indicator **Approve** |
| Rút approval | Hành động remove/unapprove theo UI hiện có hoặc REST API DELETE approve | Nhấn lại trạng thái đã chọn hoặc đổi status |
| Yêu cầu sửa | **Request changes** khi UI hỗ trợ; có API riêng | **Request changes**, bản cũ có nhãn **Needs work** |
| Review comment theo đợt | **Start review → Finish review** | Tùy tính năng/phiên bản instance |
| Reset approvals | Theo tùy chọn merge checks Cloud, một số chỉ có Premium | Theo cấu hình reviewer/merge check của Data Center |
| API review status | Endpoint Cloud /2.0/repositories/... | REST API instance với project key/repository slug |
| Gói và khả năng enforce | Cloud Premium cho một số merge checks bắt buộc | Phụ thuộc phiên bản, licensing, quyền và cấu hình server |

## 9. Merge checks: reviewer quyết định nhưng không thay thế kiểm soát

Một PR có thể có đủ approvals nhưng vẫn không được merge vì **source branch quá cũ**, build chưa xanh, còn unresolved tasks, Changes requested của một reviewer khác hoặc quyền merge không hợp lệ.

### 9.1. Những merge checks phổ biến trên Cloud

| Merge check | Câu hỏi cần kiểm tra |
| --- | --- |
| **Minimum number of approvals** | Đã có đủ số approval hợp lệ từ reviewer theo cấu hình? |
| **Minimum approvals from default reviewers** | Có đủ ý kiến của nhóm reviewer mặc định? |
| **No changes are requested** | Còn reviewer nào đang ở trạng thái Changes requested? |
| **No unresolved pull request tasks** | Các task bắt buộc đã xử lý hết? |
| **Minimum successful builds on last commit** | Commit cuối đã đạt số build thành công yêu cầu, không có build lỗi đang chặn? |
| **Maximum commits behind destination** | Source branch có quá xa nhánh đích theo ngưỡng? |
| **Reset approvals after new source commits** | Approval cũ có bị reset theo chính sách? |
| **Reset requested changes after source update** | Trạng thái yêu cầu sửa có được reset theo chính sách? |

**Phân biệt cảnh báo và thực thi bắt buộc.** Theo tài liệu Cloud, các merge checks thông dụng có thể hiện **warning** ở gói không hỗ trợ enforce; tính năng **Prevent a merge with unresolved merge checks** là một thiết lập **Premium** để chặn merge nếu check chưa đạt. Do đó, không khẳng định “PR không merge được” chỉ vì thấy một warning đỏ mà chưa kiểm tra gói và chính sách.

Ngay cả khi không có enforce kỹ thuật, nhóm vẫn phải tuân thủ quy trình. Trong môi trường được quản trị nghiêm ngặt, project/repository admin nên cấu hình branch restrictions và merge checks để giảm khả năng bypass.

### 9.2. Ví dụ đếm approvals

Giả sử PR có:

~~~text
Tác giả: Minh        -> tự Approve
Reviewer A: Lan      -> Approved
Reviewer B: Huy      -> Changes requested
Reviewer C: An       -> Chưa review
Yêu cầu: tối thiểu 2 approvals, không còn Changes requested
~~~

Theo quy tắc Cloud, **approval của chính tác giả không được tính** cho merge check minimum approvals. Như vậy mới có **1 approval hợp lệ** từ Lan, vẫn có **Changes requested** của Huy. Không nên merge. Sau khi tác giả sửa, Huy cần review lại và có thể approve, An cũng có thể đánh giá, tùy người được yêu cầu và chính sách default reviewers.

### 9.3. Tác động của commit mới

~~~mermaid
sequenceDiagram
    participant R as Reviewer
    participant B as Bitbucket
    participant A as Tác giả PR
    participant C as CI/Pipelines
    R->>B: Request changes + task
    B-->>A: Gửi phản hồi
    A->>B: Push commit mới lên feature
    B->>C: Xét trigger build theo cấu hình
    C-->>B: Build status của commit mới
    B-->>R: Cập nhật diff/review state theo policy
    R->>B: Review lại, Approve nếu đạt
    B-->>A: Review status và merge checklist mới
~~~

Khi xem lại, dùng **Files changed → changes since last review** (nếu giao diện cung cấp) để tập trung phần mới, rồi kiểm tra cả **effective diff** và các điểm bảo mật liên quan. Một test thành công ở commit cũ **không chứng minh** commit mới đã đạt.

## 10. Tích hợp Bitbucket Pipelines, runner và webhook

### 10.1. Approval không thay thế build và security checks

**Bitbucket Pipelines** chạy theo cấu hình trigger trong `bitbucket-pipelines.yml`, không phải mặc định đợi đến khi reviewer chọn Approve. Jenkins/Bamboo và các hệ thống bên ngoài phụ thuộc webhook/polling và cấu hình job tương ứng.

Ví dụ tối giản cho dự án Node.js đã có `package-lock.json`:

~~~yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: PR lint and tests
          script:
            - npm ci
            - npm run lint
            - npm test
~~~

Đây là ví dụ cấu hình, **chỉ chạy nếu dự án thật có các scripts tương ứng** và Pipelines đã được kích hoạt. Reviewer nên kiểm tra build status của **commit cuối** và các kết quả scan cần thiết trước Approve. Nếu dùng **self-hosted runner**, xem thêm trạng thái runner, network và quyền secrets; runner offline là lỗi thực thi job, không phải lý do tự động Approve mã chưa được kiểm thử.

### 10.2. Webhook về trạng thái reviewer

Bitbucket Cloud có sự kiện webhook giúp các bot/CI nhận biết thay đổi review:

| Sự kiện webhook | Ý nghĩa |
| --- | --- |
| `pullrequest:approved` | Một người approve PR |
| `pullrequest:unapproved` | Một approval được rút |
| `pullrequest:changes_request_created` | Một yêu cầu sửa đổi được tạo |
| `pullrequest:changes_request_removed` | Một yêu cầu sửa đổi được gỡ |
| `pullrequest:updated` | PR cập nhật theo các trường hợp liên quan khác |
| `pullrequest:fulfilled` | PR đã merge |

Hai sự kiện **Changes Request created/removed** được Atlassian công bố hỗ trợ đăng ký webhook vào **tháng 6/2026**. Không giả định mọi bot/integration cũ đã xử lý các event này; cần cập nhật subscription và logic consumer.

Webhook có thể giao lại, đến trễ hoặc không theo thứ tự mong muốn. Trước một hành động nhạy cảm (như tự merge hoặc deploy), bot cần **kiểm tra trạng thái hiện tại bằng API** và tất cả merge checks, không chỉ dựa vào event Approved được lưu trong cache.

### 10.3. Tách quyền bot khỏi quyền reviewer người thật

Một bot chỉ đọc PR không cần quyền Admin repository. Nếu bot thực hiện review qua REST API, cần token và scope có quyền tương ứng; mọi credential phải nằm trong secret manager, không hardcode trong config được commit. Khi PR đến từ fork hoặc người đóng góp không tin cậy, không trao token có quyền ghi production cho job chỉ vì PR đã được Approve.

## 11. Những tình huống đặc biệt

### 11.1. PR nháp (Draft)

Trong Cloud, reviewer **có thể review, Approve hoặc Request changes** một draft PR theo tài liệu Atlassian. Những trạng thái review này có thể được giữ khi tác giả chọn **Mark as ready**, nhưng Draft **không đủ điều kiện merge**. Tác giả vẫn phải kiểm tra chính sách reset approvals và CI trên mã sau cùng.

### 11.2. Reviewer phê duyệt rồi nhận thấy có lỗ hổng

Nếu phát hiện secret xuất hiện trong diff:

1. **Rút approval ngay** nếu trước đó đã Approve.
2. **Request changes** và để lại comment/task, tránh lặp lại giá trị secret trong nội dung bình luận.
3. Thông báo kênh bảo mật phù hợp; đề nghị rotate/revoke credential đã lộ theo quy trình.
4. Chờ bản sửa, kiểm tra Git history và tác động; xóa một dòng trong commit mới **không đảm bảo** secret biến mất khỏi history.
5. Chỉ Approve lại khi biện pháp xử lý được xác minh và các kiểm tra liên quan đạt.

### 11.3. Author push commit mới sau khi PR đã được approve

Không suy rằng “đã approve trước đó” có nghĩa **mọi commit thêm sau đều được chấp nhận**. Nhóm có thể bật **Reset approvals on source modification** (Cloud Premium) hoặc yêu cầu reviewer tự rút rồi review lại. Mục tiêu là bảo đảm quyết định cuối cùng áp dụng cho **mã thực sự sẽ được merge**.

### 11.4. Một reviewer vẫn yêu cầu sửa, người khác đã Approve

Không dùng số lượng approvals thuần túy để bỏ qua yêu cầu sửa nghiêm trọng. Cấu hình **No changes are requested** và unresolved tasks khi tổ chức cần chặn merge kỹ thuật. Nếu Cloud không có enforce do gói hiện tại, nhóm vẫn phải xử lý mâu thuẫn reviewer theo quy trình người chịu trách nhiệm.

### 11.5. Thiếu nút Request changes hoặc Unapprove

Có thể do quyền không đủ, PR đã Merged/Declined, đang ở chế độ xem khác, phiên bản UI hoặc tích hợp không hỗ trợ. Hướng xử lý:

- Xác nhận đã đăng nhập đúng tài khoản có quyền đọc PR.
- Mở PR trên **trình duyệt** thay vì chỉ xem plugin trong IDE.
- Kiểm tra có **Start review / Finish review** và trường Approval status không.
- Với Unapprove, xem nút trạng thái reviewer/menu hoặc REST API được sản phẩm hỗ trợ.
- Nếu không có Request changes, dùng **bình luận/task** và không Approve; không tự chuyển PR thành Declined.
- Với Data Center, xem phiên bản và nhãn **Needs work / Request changes**.

## 12. Thực hành tình huống: sửa logic giảm giá

Nhóm Checkout có repository private `commerce/checkout-api`, PR số 42 từ `feature/PAY-247-discount` vào `main`. Hai reviewer là Lan (nghiệp vụ) và Huy (bảo mật). Quy tắc nhóm là **ít nhất hai approvals hợp lệ**, **không có Changes requested**, **không còn task chặn** và **build cuối xanh**. Giả sử Cloud Premium đã bật **Prevent a merge with unresolved merge checks**.

### Lần review 1

1. Lan đọc diff và phát hiện phép trừ không giới hạn discount. Lan chọn **Request changes**, tạo task cho validation và test giá trị biên.
2. Huy kiểm tra quyền truy cập và logging, không thấy vấn đề ở commit hiện tại; Huy **Approve**.
3. Merge checklist vẫn chưa đạt vì Lan đang **Changes requested**, chỉ có một approval và task chưa giải quyết.

### Tác giả sửa mã

Tác giả cập nhật mã:

~~~ts
export function applyDiscount(total: number, discount: number): number {
  if (!Number.isFinite(total) || !Number.isFinite(discount)) {
    throw new Error("Invalid monetary amount");
  }
  if (total < 0 || discount < 0 || discount > total) {
    throw new Error("Discount out of range");
  }
  return total - discount;
}
~~~

Đoạn mã là **minh họa kiểm tra đầu vào**, không phải giải pháp tiền tệ sản xuất hoàn chỉnh: với số tiền cần độ chính xác chặt, nên dùng đơn vị nhỏ nhất dưới dạng số nguyên hoặc thư viện decimal theo quy tắc domain. Tác giả thêm test cho discount âm/lớn hơn total và đẩy commit mới; Bitbucket cập nhật PR.

### Lần review 2

1. Lan đọc diff mới, xem test và trạng thái build; khi yêu cầu đã đáp ứng, Lan **Approve** hoặc gỡ Changes requested theo giao diện.
2. Huy kiểm tra commit mới; nếu chính sách reset approval đang bật, Huy phải **Approve lại**. Nếu không tự reset, nhóm vẫn yêu cầu Huy xác nhận ảnh hưởng bảo mật của commit mới.
3. Tất cả reviewer kiểm tra tasks, build status và merge checklist.
4. Chỉ khi các điều kiện cần thiết đều đạt, người có quyền merge mới tiến hành Merge.

### Bài tập bổ sung: rút approval

Giả sử Lan đã Approve nhưng sau đó phát hiện test vẫn dùng dữ liệu giả, không kiểm tra đường lỗi. Lan cần **rút approval**, để lại nhận xét cụ thể, rồi đợi một commit khác. Nếu Cloud UI không có nút Unapprove rõ ràng, dùng cơ chế được tổ chức hỗ trợ hoặc endpoint DELETE approve với credential **của chính Lan** và quyền hợp lệ trong môi trường thực hành.

## 13. Bảng lỗi và cách xử lý

| Triệu chứng | Khả năng nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Reviewer không thấy PR trong danh sách | Chưa được thêm reviewer, bộ lọc sai, thiếu quyền repo | Kiểm tra PR URL, Reviewers, quyền Read và bộ lọc |
| Không có nút Approve | Xem qua plugin/UI khác, PR kết thúc, tài khoản thiếu quyền | Mở PR trên Bitbucket, kiểm tra status/quyền |
| Đã comment nhưng reviewer vẫn chưa có trạng thái | Comment **không tự là approval/request changes** | Gửi **Finish review** hoặc chọn trạng thái review tường minh |
| Pending comment không hiển thị cho tác giả | Đã Start review nhưng chưa Finish review | Kiểm tra và submit review |
| Approve xong, số approvals không tăng như dự kiến | Tác giả tự approve, approval đã reset, default reviewer rules | Kiểm tra reviewer hợp lệ và merge checks |
| Approval biến mất sau push | **Reset approvals** được bật | Reviewer xem lại commit cuối và approve lại |
| Request changes không bị xóa dù tác giả đã sửa | Reset tùy chọn chưa bật hoặc reviewer chưa xác nhận | Reviewer đọc diff mới và gỡ/đổi status |
| Có đủ approvals nhưng merge vẫn bị chặn | Changes requested, task, build lỗi, conflict hoặc branch restriction | Xem merge checklist theo từng hạng mục |
| Không thấy Request changes | UI/quyền/phiên bản không hỗ trợ tùy chọn hiện tại | Dùng comment/task, không Approve; kiểm tra tài liệu |
| Data Center hiện Needs work thay Request changes | Khác biệt nhãn theo phiên bản | Xem tài liệu instance; ý nghĩa là cần sửa |
| REST API Unapprove trả `401` / `403` | Token sai/hết hạn/thiếu scope hoặc sai người dùng | Kiểm tra tài khoản và scope; không in secret |
| Bot vẫn báo PR “approved” sau khi rút approval | Chỉ xử lý approved, không xử lý unapproved | Đăng ký event phù hợp, đọc lại status PR qua API |
| Pipeline xanh nhưng reviewer phản đối | CI chỉ xác minh các kiểm tra tự động | Xử lý phản hồi review, không ép merge |
| Comment bị đánh dấu outdated | Source branch đã đổi đoạn code được bình luận | Xem lịch sử comment và diff mới, không tự coi yêu cầu đã xong |

## 14. Checklist dành cho reviewer

**Trước khi đưa ra quyết định:**

- [ ] Đúng workspace, repository, PR, source và destination.
- [ ] Đã xem toàn bộ file/commit liên quan, bao gồm diff ẩn hoặc binary.
- [ ] Đã hiểu yêu cầu nghiệp vụ và trường hợp lỗi quan trọng.
- [ ] Đã đối chiếu unit/integration test, status build của commit cuối.
- [ ] Không có secret, lỗi truy cập, dữ liệu nhạy cảm hoặc rủi ro vận hành chưa xử lý.
- [ ] Comment/task chặn đều có nội dung cụ thể, người chịu trách nhiệm và tiêu chí hoàn tất.

**Khi quyết định:**

- [ ] Chọn **Approve** chỉ khi đã đồng ý với mã đang review.
- [ ] Chọn **Request changes** khi cần sửa trước merge và chức năng được hỗ trợ; giải thích rõ tại sao.
- [ ] Nếu chỉ cần trao đổi, chọn comment hoặc **No status**, không tạo trạng thái chặn không cần thiết.
- [ ] Nếu phê duyệt cũ không còn đúng, thực hiện **Unapprove** bằng cơ chế được hỗ trợ.
- [ ] Không chọn Decline PR chỉ để yêu cầu sửa tiếp trong cùng PR.

**Trước khi merge:**

- [ ] Đã tính đúng số approvals hợp lệ, không tính self-approval của tác giả vào check Cloud.
- [ ] Không còn Changes requested hoặc unresolved tasks đang chặn.
- [ ] Merge checks, branch restrictions và build của commit cuối đạt.
- [ ] PR không còn Draft và người merge có quyền phù hợp.
- [ ] CI/CD/runner, webhook, secrets và kế hoạch rollback đã được xem xét nếu thay đổi tác động phát hành.

## 15. Câu hỏi tự kiểm tra

1. **Approve có đồng nghĩa PR đã merge không?** Không. Đây chỉ là quyết định của reviewer; merge là một thao tác độc lập có kiểm soát quyền/merge checks.
2. **Rút approval có xóa comment và commit không?** Không. Nó chỉ gỡ trạng thái chấp thuận hiện hành.
3. **Request changes và Decline PR khác nhau thế nào?** Request changes giữ PR mở để tiếp tục sửa; Decline kết thúc đề xuất hiện tại.
4. **Comment “hãy sửa lỗi” có tự tạo Changes requested không?** Không, phải chọn trạng thái review tương ứng nếu tính năng có sẵn.
5. **Nếu author tự Approve, điều kiện Minimum number of approvals trên Cloud có tính không?** Không.
6. **Reviewers có thể Approve draft PR không?** Có, nhưng PR còn Draft không đủ điều kiện merge cho đến khi Mark as ready.
7. **Có phải mọi push đều tự reset approvals?** Không. Phụ thuộc cấu hình; Cloud có tùy chọn reset approvals Premium.
8. **Data Center API dùng tên gì cho yêu cầu sửa?** `NEEDS_WORK`, trong giao diện mới thường là Request changes/Requested changes.
9. **Webhook gì cho Cloud Unapprove?** `pullrequest:unapproved`.
10. **Đã có hai approvals, nhưng còn Changes requested từ reviewer khác thì sao?** Xem merge check **No changes are requested**, xử lý yêu cầu sửa trước merge.

## 16. Tóm tắt và nguồn tham khảo

- **Approve** thể hiện đồng ý với mã tại thời điểm review; **Unapprove** rút đồng ý; **Request changes** biểu thị mã cần sửa. Ba thao tác không đồng nhất với **Merge** hoặc **Decline**.
- Cloud hỗ trợ Approve trực tiếp, **Start review → Finish review**, Request changes, Unapprove qua cơ chế UI/API và merge checks theo chính sách.
- Data Center cho phép chọn **Approve/Request changes** và nhấn lại/đổi status; bản cũ có nhãn **Needs work**.
- **Merge checks** xem số approvals, Changes requested, tasks và build; **Cloud Premium** hỗ trợ ngăn merge khi check chưa đạt và reset approvals khi source branch đổi.
- Review phải dựa trên **commit cuối**, không lấy sự kiện Approved hoặc trạng thái build cũ làm bằng chứng.
- Hãy bảo vệ quyền, secret, Pipelines/runner, webhook và luồng phát hành độc lập với quyết định của từng reviewer.

**Tài liệu Atlassian để đối chiếu khi thực hành:**

1. [Review code in a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/) — Files changed, Start/Finish review, comment/task và Approve.
2. [Review a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/) — cách review và phê duyệt cơ bản.
3. [Suggest or require checks before a merge — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — approval rules, Changes requested, reset approvals và Premium enforcement.
4. [Draft pull requests — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/) — reviewer status khi PR là Draft/Ready.
5. [Decline a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/decline-a-pull-request/) — phân biệt Decline với yêu cầu sửa.
6. [Bitbucket Cloud REST API — Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) — Approve, Unapprove, Request changes, Remove change request và scopes.
7. [Event payloads — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/) — approved/unapproved và changes request events.
8. [Atlassian developer announcement — Request Changes webhooks](https://developer.atlassian.com/cloud/bitbucket/announcement-new-request-changes-webhooks/) — sự kiện bổ sung tháng 6/2026.
9. [Reviewing a pull request — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/reviewing-a-pull-request-808488540.html) — Approve, Request changes và giao diện review.
10. [Bitbucket Data Center REST API — Pull requests](https://developer.atlassian.com/server/bitbucket/rest/v1003/api-group-pull-requests/) — các trạng thái APPROVED, UNAPPROVED và NEEDS_WORK.

*Lưu ý thời điểm:* Nội dung được biên soạn theo tài liệu Bitbucket Cloud/Data Center và REST API đối chiếu **tháng 12/2026**. Vị trí nút bấm, nhãn review status, gói dịch vụ và điều kiện merge có thể khác theo phiên bản/cấu hình. Kiểm tra trực tiếp trên workspace hoặc instance thực tế trước khi thay đổi chính sách production.
