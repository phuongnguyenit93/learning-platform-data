# Đọc diff theo tệp và nhận diện phần thay đổi cần chú ý

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, **code review** là bước kiểm tra thay đổi trước khi tích hợp mã qua **pull request (PR)**. Người review cần hiểu không chỉ dòng mã nào được thêm hoặc xóa, mà còn tác động của chúng đến logic nghiệp vụ, bảo mật, dữ liệu, khả năng tương thích và quy trình phát hành. Một PR có thể chứa mã ứng dụng, test, cấu hình Bitbucket Pipelines, webhook, runner và các tệp phụ thuộc; bỏ sót một tệp nhỏ đôi khi gây hậu quả lớn hơn một thay đổi dài.

Sau bài học trong chương **Rà soát mã**, bạn sẽ:

- Đọc được **diff theo từng tệp** trong tab **Files changed** của Bitbucket Cloud.
- Hiểu dấu `+`, `-`, dòng ngữ cảnh, hunk `@@`, số dòng cũ/mới và ý nghĩa của các loại thay đổi tệp.
- Dùng file tree, bộ lọc, tìm kiếm, unified/side-by-side, chế độ bỏ/hiện whitespace và **Viewed** để review có hệ thống.
- Ưu tiên những thay đổi rủi ro: phân quyền, API, dữ liệu, migration, dependency, CI/CD, secrets, log và concurrency.
- Đối chiếu diff với **mã đầy đủ**, commit, yêu cầu nghiệp vụ, test và trạng thái build.
- Viết bình luận theo dòng/tệp có thể hành động, tạo task khi cần và kiểm tra lại phần đã thay đổi sau review.

> **Phạm vi:** Hướng dẫn áp dụng cho **Bitbucket Cloud**. Tên nút hoặc bố cục có thể thay đổi theo phiên bản giao diện. Người đọc giả định đã có ít nhất quyền **Read** trên repository private được giao. Bài này tập trung vào **phân tích diff và phát hiện vấn đề**, không tự động kết luận thay đổi nào là lỗi khi chưa có đủ bối cảnh.

## 2. Hiểu diff trong pull request

**Diff** là cách trình bày chênh lệch giữa hai trạng thái mã. Trong PR, các thay đổi trên **source branch** được đề xuất để đưa vào **destination branch**. Ví dụ:

```text
Repository: nhom-san-pham/api-service

             A---B---C  main (destination)
                  \
                   D---E  feature/access-check (source)

PR: feature/access-check  -->  main
Review: những thay đổi mà PR đề xuất so với nhánh đích
```

Điều đầu tiên cần kiểm tra là **đúng repository, source branch và destination branch**. Nếu tác giả định đưa thay đổi từ `feature/access-check` vào `develop` nhưng PR trỏ tới `main`, diff hiển thị có thể lớn hơn dự kiến hoặc chứa những thay đổi không thuộc phạm vi phát hành.

### 2.1. Diff không phải toàn bộ mã của tệp

Diff thông thường chỉ hiển thị những vùng có thay đổi và một số **dòng ngữ cảnh** xung quanh. Hai dòng nằm cách nhau nhiều vị trí có thể thuộc những **hunk** khác nhau. Vì vậy, dòng trông đúng trong diff vẫn có thể sai khi xét điều kiện gọi hàm, transaction hoặc hệ thống quyền ở nơi khác.

Trong Bitbucket Cloud, có thể mở **View entire file** từ menu của từng file diff để xem nội dung đầy đủ, hoặc **Open in source** để xem tệp trong Source. Với thay đổi có ảnh hưởng lớn, nên đọc ngữ cảnh rộng hơn trước khi bình luận.

### 2.2. Các trạng thái tệp thường gặp

| Kiểu thay đổi | Dấu hiệu / ý nghĩa | Câu hỏi reviewer cần đặt |
| --- | --- | --- |
| **Added** | Tệp mới trong phiên bản đích của thay đổi | Tệp có cần thiết, có chứa secret, mã được sao chép hoặc cấu hình không an toàn không? |
| **Modified** | Một hay nhiều dòng hoặc metadata của tệp được thay đổi | Logic, test, quyền và hành vi trước/sau thay đổi ra sao? |
| **Deleted** | Tệp bị xóa | Có đường dẫn import, job, tài liệu hoặc cấu hình khác còn phụ thuộc không? |
| **Renamed / Moved** | Đường dẫn hoặc tên tệp thay đổi; Git có thể nhận diện rename dựa trên độ tương đồng | Đây chỉ là đổi tên hay đi kèm thay đổi logic? Các import và đường dẫn build đã được cập nhật chưa? |
| **File mode changed** | Quyền thực thi hoặc metadata Git thay đổi, nội dung có thể giữ nguyên | Tại sao script trở thành executable hoặc ngược lại? |
| **Binary / generated / large file** | Có thể không có diff từng dòng đọc được trên giao diện | Có cần kiểm tra artifact, nguồn sinh, kích thước, license, dữ liệu nhạy cảm và ảnh hưởng đóng gói không? |

> Git không lưu một hành động “rename” như một thực thể cố định; công cụ so sánh thường suy ra rename dựa trên nội dung tương đồng. Vì vậy một lần di chuyển lớn có thể xuất hiện thành **xóa + thêm tệp**, tùy độ thay đổi và cách hiển thị.

## 3. Đọc cấu trúc một diff theo dòng

Xem diff giả định trong một PR sửa kiểm tra quyền truy cập:

```diff
diff --git a/src/security/access.ts b/src/security/access.ts
index 1a2b3c4..5d6e7f8 100644
--- a/src/security/access.ts
+++ b/src/security/access.ts
@@ -24,7 +24,7 @@ export function canRead(user, resource) {
   if (!user.active) {
     return false;
   }
-  if (user.tenantId !== resource.tenantId) return false;
+  if (user.tenantId === resource.tenantId) return false;
   return user.permissions.includes("read");
 }
```

| Thành phần | Cách đọc |
| --- | --- |
| `diff --git a/... b/...` | Đường dẫn tệp ở phiên bản trước/sau. |
| `--- a/...` | Phía **cũ** (before). |
| `+++ b/...` | Phía **mới** (after). Đây là dòng metadata, không phải dòng mã vừa thêm. |
| `@@ -24,7 +24,7 @@` | Một hunk: từ dòng 24 của bản cũ, 7 dòng; từ dòng 24 của bản mới, 7 dòng. |
| Dòng bắt đầu bằng `-` | Dòng bị xóa hoặc được thay thế từ phiên bản cũ. |
| Dòng bắt đầu bằng `+` | Dòng mới được thêm hoặc thay thế trong phiên bản mới. |
| Dòng bắt đầu bằng khoảng trắng | Dòng **ngữ cảnh**, không đổi tại hunk này. |

Trong ví dụ, chỉ một ký tự thay đổi: điều kiện **`!==`** thành **`===`**. Nhưng tác động rất lớn: mã mới có thể từ chối người cùng tenant và cho người khác tenant đi tiếp tới kiểm tra `permissions`. Một reviewer chỉ nhìn “2 dòng thay đổi” hoặc “1 tệp thay đổi” dễ đánh giá sai mức độ rủi ro.

**Cách đọc thực tế:** Xác định trước/sau, diễn đạt lại hành vi ở dạng câu tự nhiên, lập bảng các trường hợp đúng/sai, rồi tìm test tương ứng. Với thay đổi điều kiện phân quyền, cần ưu tiên kiểm tra **trường hợp bị từ chối** bên cạnh trường hợp được cho phép.

### 3.1. Số dòng và hai phía của diff

Trong chế độ **side-by-side**, cột trái thường là mã cũ, cột phải là mã mới; mỗi bên có số dòng riêng. Trong **unified**, hai phiên bản được xen kẽ với tiền tố `-`/`+`. Bình luận ở dòng cũ và dòng mới có thể đề cập hai ý khác nhau: *vì sao bỏ logic cũ* so với *vì sao thêm logic mới*.

Nếu đang báo lỗi, nên trích ngắn đoạn mã mới và dẫn tới **dòng mới trong PR**, kèm tình huống tái hiện. Không dùng số dòng cố định của diff như định danh vĩnh viễn: sau commit mới, vị trí dòng có thể dịch chuyển.

### 3.2. Whitespace và thay đổi định dạng

Diff có thể lớn do đổi tab/space, line endings hoặc format lại tệp. Trong Bitbucket, tùy chọn **Whitespace changes** quyết định có hiển thị thay đổi khoảng trắng hay không. Tắt hiển thị có thể giúp tập trung vào logic, nhưng đừng bỏ qua whitespace ở nơi nó **mang ý nghĩa**, chẳng hạn YAML, Python, Makefile hoặc chuỗi nhiều dòng.

Khi nghi diff trống vì thay đổi định dạng, bật lại **Whitespace changes** trước khi kết luận tệp không đổi.

## 4. Mở và điều hướng Files changed trong Bitbucket Cloud

### Bước 1 — Xác nhận bối cảnh PR

1. Đăng nhập đúng tài khoản Atlassian và mở repository chứa PR.
2. Chọn **Pull requests** rồi mở PR được giao.
3. Đọc **Title, Description, Source, Destination**, link công việc, người tạo và trạng thái PR.
4. Mở tab **Files changed** để xem diff theo tệp. Dùng tab **Commits** khi cần biết từng lần chỉnh sửa; xem **Overview → Activity** để đọc thảo luận và trạng thái.

Nếu PR đang ở nhánh đích khác dự kiến hoặc thay đổi không khớp ticket, hãy làm rõ trước khi duyệt chi tiết.

### Bước 2 — Dùng file tree và bộ lọc

Tab **Files changed** có **file tree** để mở nhanh từng tệp. Có thể:

- Chọn tên tệp trong cây để nhảy tới diff tương ứng.
- Dùng **Filter files** để lọc theo tên/đường dẫn. Bắt đầu bằng `!` để loại các tệp khớp từ khóa tìm kiếm.
- Dùng **Search changes** để tìm nội dung trong các dòng thay đổi; chọn kết quả để nhảy tới dòng tương ứng.
- Sắp xếp theo vị trí trong cây hoặc theo bình luận gần đây tùy tùy chọn của giao diện.
- Chọn **Comments** để chuyển nhanh tới bình luận chưa giải quyết hoặc đã giải quyết.

Ví dụ, reviewer phụ trách bảo mật có thể tìm `auth`, `permission`, `token` trong tên tệp rồi dùng Search changes tìm `role` hoặc `tenantId` trong diff. Đây là cách định hướng, **không bảo đảm tìm được mọi vấn đề**: mã có thể thay đổi hành vi qua file cấu hình, đổi tên hàm hoặc một file không có từ khóa.

### Bước 3 — Chọn chế độ hiển thị phù hợp

Trong **Files changed**, mở **Settings** ở góc trên của trang để đặt tùy chọn diff:

| Tùy chọn | Dùng khi nào? |
| --- | --- |
| **Unified** | Đọc thay đổi theo một luồng, phù hợp màn hình hẹp và comment theo đoạn. |
| **Side-by-side** | So sánh chi tiết trước/sau, hữu ích với sửa điều kiện hoặc thay đổi cấu trúc. |
| **Syntax highlighting** | Dễ nhận biết cú pháp mã; không thay thế đánh giá logic. |
| **Whitespace changes** | Bật khi cần thấy thay đổi khoảng trắng/indentation, tắt tạm khi diff bị nhiễu do format. |
| **Word diff** | Làm rõ phần ký tự/từ được sửa trong một dòng. |
| **Color accessibility** | Tăng khả năng phân biệt các vùng thay đổi với người cần hỗ trợ về màu. |
| **Load files: All at once / Individually** | Xem tất cả hoặc từng tệp, đặc biệt hữu ích khi PR lớn. |
| **File view: Tree / List** | Chọn cách liệt kê tệp dễ định hướng. |

Menu **More options (…)** của mỗi file diff còn có thể cung cấp **View side-by-side**, **View entire file**, **Open in source**, **Add comment**, **Collapse/Expand**. Khi cần kiểm tra mối liên hệ với phần không đổi, hãy mở **entire file**.

### Bước 4 — Phân biệt toàn bộ thay đổi với thay đổi mới

Trong Files changed, Bitbucket Cloud cho phép chọn **All changes**, **Changes since last review** hoặc một commit/một nhóm commit từ danh sách **Commits**. Khi review lại sau khi tác giả sửa theo góp ý, nên bắt đầu bằng **Changes since last review** để xem phần mới, rồi đối chiếu **toàn bộ diff** trước khi chốt.

Đánh dấu **Viewed** trên header tệp sau khi đã đọc xong. Bitbucket thu gọn tệp đó và nhớ trạng thái; nếu commit mới tiếp tục thay đổi tệp đã xem, trạng thái Viewed của tệp được đặt lại để reviewer nhận biết cần kiểm tra thêm.

> **Viewed không đồng nghĩa Approve.** Đánh dấu một tệp đã đọc không xác nhận PR an toàn hoặc thay thế approval và merge checks.

## 5. Quy trình review theo tệp: đọc có chủ đích

Một cách làm hiệu quả là **đọc ở hai cấp**: trước tiên dựng bản đồ tác động của toàn PR, sau đó đọc sâu từng tệp theo mức rủi ro.

### 5.1. Vòng 1 — Quét toàn bộ danh sách tệp

Trước khi xem từng dòng, đọc **PR Description**, danh sách tệp, số dòng thêm/xóa, đường dẫn và loại thay đổi. Nhóm tệp theo vai trò:

| Nhóm tệp | Ví dụ | Rủi ro cần chú ý |
| --- | --- | --- |
| **Business logic** | `src/order/pricing.ts`, `src/auth/permissions.ts` | Điều kiện biên, xử lý lỗi, quyền truy cập, tính đúng của dữ liệu. |
| **API / contract** | Controller, schema JSON, OpenAPI, protobuf | Breaking change, mã lỗi, validation, tương thích client. |
| **Database** | SQL migration, ORM schema, script seed | Mất dữ liệu, lock, migration không đảo được, hiệu năng truy vấn. |
| **Authentication / authorization** | JWT validation, role, scope, ACL | Bypass, lộ dữ liệu giữa tenant, đặc quyền quá mức. |
| **Secrets / cấu hình** | `.env.example`, config, IAM policy | Token bị lộ, mặc định không an toàn, quyền rộng hơn cần thiết. |
| **CI/CD và hạ tầng** | `bitbucket-pipelines.yml`, Dockerfile, runner, webhook config | Triển khai sai môi trường, truy cập secret, pipeline không chạy, nguồn mã không tin cậy. |
| **Dependencies** | Package manifest, lockfile | Phiên bản thay đổi, thư viện không dùng, rủi ro chuỗi cung ứng. |
| **Tests** | Unit, integration, contract tests | Test có bắt đúng hành vi mới, cả trường hợp thất bại và hồi quy không? |
| **Documentation / generated** | README, mã sinh, snapshot | Hướng dẫn sai, thay đổi khó review, phần generated che mất thay đổi thật. |

Các tệp chỉ chứa vài dòng như `bitbucket-pipelines.yml` hoặc chính sách phân quyền thường phải **ưu tiên cao** dù kích thước diff nhỏ. Ngược lại, lockfile có hàng nghìn dòng cần đối chiếu với manifest và thay đổi dependency dự kiến, không nhất thiết đọc từng hash khi đã có bằng chứng rõ ràng về nguồn sinh.

### 5.2. Vòng 2 — Đọc từng tệp theo sáu câu hỏi

Với mỗi tệp, trả lời:

1. **Vì sao tệp này phải đổi?** Có thuộc mục tiêu PR và ticket không?
2. **Hành vi trước/sau là gì?** Đọc cặp dòng `-`/`+` và lời gọi/hàm xung quanh.
3. **Đầu vào nào có thể gây lỗi?** Null, rỗng, sai định dạng, số rất lớn, race condition, quyền không đủ.
4. **Điều gì bị ảnh hưởng ở nơi khác?** Caller, API consumer, schema, cache, cấu hình, backward compatibility.
5. **Có test cho tình huống quan trọng không?** Happy path, lỗi, biên, phân quyền, migration hoặc rollback khi cần.
6. **Có tác động vận hành và bảo mật không?** Secret, log, thay đổi quyền, release, webhook, runner, Pipelines.

Nếu chỉ hiểu được 1–2 câu, nên mở **View entire file**, tìm caller qua Source hoặc kiểm tra commit/tài liệu thay vì phê duyệt theo cảm giác.

### 5.3. Vòng 3 — Đối chiếu với PR và CI

Từ **Overview/Description**, xem tác giả mô tả mục đích, test và rủi ro thế nào. Trong **Commits**, xem lịch sử cập nhật và commit nào giải quyết góp ý. Đối chiếu kết quả Bitbucket Pipelines với loại test thực sự đã chạy; một build xanh chỉ chứng tỏ những check được cấu hình đã thành công.

**Merge checks** có thể yêu cầu approvals, build thành công hoặc giải quyết PR tasks. Các điều kiện này phụ thuộc cấu hình repository/gói dịch vụ. Review bằng mắt và CI bổ sung cho nhau; không có cái nào tự bảo đảm toàn bộ hành vi mới an toàn.

## 6. Nhận diện thay đổi cần chú ý theo mức độ rủi ro

Không phải mọi diff đều cần thời gian như nhau. Đọc cẩn thận những thay đổi có thể phá **bất biến nghiệp vụ** hoặc làm rộng phạm vi truy cập.

### 6.1. Điều kiện logic và quyền truy cập

Các dấu hiệu thường cần kiểm tra sâu: thay `&&` bằng `||`, `===` bằng `!==`, đổi giá trị mặc định, bỏ điều kiện phủ định, thay thứ tự kiểm tra, thay `return`/`throw`, thêm catch bỏ qua lỗi. Với logic bảo mật, hỏi: “Người **không có quyền** có thể đi qua nhánh mới không?”

```typescript
// Trước: chỉ cho đọc tài nguyên trong cùng tenant.
if (user.tenantId !== resource.tenantId) return false;

// Sau: điều kiện đảo chiều, có nguy cơ cho phép cross-tenant.
if (user.tenantId === resource.tenantId) return false;
```

Đây là tín hiệu cần **test cho cả cùng tenant và khác tenant**, không phải lý do để kết luận luôn tác giả đã gây sự cố: đôi khi yêu cầu nghiệp vụ thực sự thay đổi. Reviewer cần yêu cầu giải thích và bằng chứng.

### 6.2. API, dữ liệu và transaction

Đọc kỹ khi PR thay:

- Schema hoặc kiểu dữ liệu; khả năng client cũ không đọc được response mới.
- Validation, giá trị mặc định, mã trạng thái HTTP, phân trang hoặc format timestamp.
- SQL migration xóa cột/đổi loại dữ liệu, tạo index nặng, backfill không có phương án an toàn.
- Ranh giới transaction, idempotency, retry, timeout và đồng thời hóa.
- Serialize/deserialize dữ liệu người dùng, escape, xử lý encoding hoặc đường dẫn tệp.

Ví dụ thêm một cột `NOT NULL` vào bảng lớn có thể cần kế hoạch backfill và triển khai từng bước. Diff chỉ cho biết lệnh SQL được thêm; reviewer cần hỏi **dữ liệu hiện có** và **quy trình rollout**.

### 6.3. Pipeline, runner, webhook và secrets

Với `bitbucket-pipelines.yml` hoặc các tệp triển khai, kiểm tra:

- Trigger nào đổi: `default`, `branches`, `pull-requests`, `tags`, deployment.
- Runner nào được chọn, quyền truy cập network, image và các lệnh shell được thực thi.
- Biến nhạy cảm có được gọi đúng từ **secured variables**/secret store không; có bị in ra log hoặc chuyển vào artifact không.
- Lệnh deploy chạy vào **môi trường nào**, có điều kiện branch/tag cần thiết không.
- Webhook gửi event đến endpoint nào, có xác minh chữ ký/nguồn phù hợp với hệ thống nhận không.
- PR từ nguồn không tin cậy có thể kích hoạt code chạy với credential đặc quyền hay không.

Không đưa token, mật khẩu, private key hoặc nội dung log chứa secret vào bình luận PR. Khi phát hiện bí mật đã được commit, báo theo quy trình xử lý secret của tổ chức; chỉ xóa khỏi phiên bản mới không làm nó biến mất khỏi Git history.

### 6.4. Dependency, file mode và mã sinh

Khi manifest thay `package.json` hoặc `pom.xml`, xem lockfile có khớp không và lý do nâng phiên bản. Tệp executable mới có thể mở đường chạy code ngoài dự kiến. Với file generated/minified, xem nguồn sinh và cách tái tạo thay vì “approve mù” chỉ vì diff khó đọc.

Nếu tệp đã bị xóa/rename, kiểm tra import, script, pipeline path, Docker build context, tham chiếu từ cấu hình và test. Tên tệp bị đổi có thể gây lỗi trên hệ điều hành phân biệt hoa/thường.

## 7. Viết bình luận review đúng ngữ cảnh

Bitbucket Cloud hỗ trợ bình luận ở ba mức: **toàn PR**, **một tệp** và **một hoặc nhiều dòng**. Trong tab Files changed, chọn dấu **`+`** bên cạnh dòng cần góp ý, hoặc kéo chọn nhiều dòng nếu giao diện hỗ trợ. Với vấn đề của toàn tệp, dùng **Add comment** ở header file; với vấn đề kiến trúc/toàn bộ PR, bình luận ở **Overview → Activity**.

### 7.1. Bình luận nên cụ thể và có thể hành động

Một bình luận tốt gồm **quan sát → rủi ro → câu hỏi/đề xuất → cách kiểm chứng**.

Ví dụ:

> “Điều kiện `===` ở đây có vẻ đảo logic giới hạn tenant trước đó. Với người thuộc tenant khác nhưng có permission `read`, hàm có thể trả `true`. Mình đề xuất giữ kiểm tra `!==` hoặc bổ sung test cho cả hai tenant và giải thích thay đổi yêu cầu nghiệp vụ.”

Tránh nhận xét chỉ mang cảm giác như “Sai rồi”, “Code này tệ” hoặc bắt tác giả đổi phong cách không liên quan tiêu chí của nhóm. Nếu là sở thích và không ảnh hưởng correctness, nói rõ đó là **gợi ý không bắt buộc**.

### 7.2. Comment, task và code suggestion

| Công cụ review | Dùng khi nào? | Kết quả |
| --- | --- | --- |
| **Comment** | Hỏi nguyên nhân, đề xuất hoặc thảo luận | Thread giúp trao đổi và có thể resolve/reopen. |
| **Task** | Có việc cụ thể phải sửa hoặc bổ sung test/tài liệu | Theo dõi ở Tasks panel; merge check có thể yêu cầu task được giải quyết. |
| **Code suggestion** | Có đoạn mã sửa ngắn, đủ ngữ cảnh | Tác giả/người có Write có thể áp dụng đề xuất và commit nếu phù hợp. |
| **Approve / Changes requested** | Đưa ra trạng thái review sau khi kiểm tra | Ghi nhận quyết định reviewer; tác động merge phụ thuộc cấu hình check. |

Khi muốn gom nhiều góp ý trong một lần, có thể chọn **Start review**, thêm nhiều comment/task rồi **Finish Review** để gửi review cùng lúc. Nếu tạo task, mô tả điều kiện hoàn thành rõ ràng, ví dụ “Bổ sung test từ chối truy cập chéo tenant” thay vì “Xem lại phần này”.

### 7.3. Theo dõi góp ý đã cũ

Sau khi tác giả push commit mới, vị trí dòng có thể đổi khiến comment trở thành **outdated**. Dùng **Comments** để tìm bình luận unresolved/resolved hoặc mở nhóm bình luận của phiên bản cũ. Đánh dấu **Viewed** của tệp có thể được reset sau khi tệp thay đổi; cần xem lại diff mới và xác nhận task đã thực sự được giải quyết.

Reviewer nên chỉ **Approve** khi đã hiểu những thay đổi quan trọng và các vấn đề cần chặn merge đã được xử lý hoặc được nhóm chấp nhận theo chính sách.

## 8. Đối chiếu bằng Git CLI khi cần

Giao diện Bitbucket thuận tiện cho trao đổi, nhưng Git CLI hữu ích khi diff lớn, muốn xem file mode, kiểm tra whitespace hoặc phân tích một phạm vi tệp. Những lệnh dưới đây chỉ **đọc** từ bản clone, ngoại trừ `git fetch` tải thêm dữ liệu Git về máy.

```bash
# Trong bản clone của repository được phép đọc:
git fetch origin

# Danh sách trạng thái tệp (A/M/D/R...) và thống kê:
git diff --name-status origin/main...origin/feature/access-check
git diff --stat origin/main...origin/feature/access-check

# Diff của riêng một tệp, giới hạn phạm vi:
git diff origin/main...origin/feature/access-check -- src/security/access.ts

# Cảnh báo khoảng trắng bất thường trong diff:
git diff --check origin/main...origin/feature/access-check

# Bỏ qua thay đổi whitespace khi phân tích logic (dùng cẩn thận):
git diff -w origin/main...origin/feature/access-check -- src/security/access.ts
```

Trong `git diff A...B`, ba dấu chấm so sánh từ **merge base của A và B** đến `B`, thường hữu ích khi xem thay đổi do nhánh tính năng mang đến. Đây là cách đối chiếu **gần với mục tiêu review PR**, nhưng không bảo đảm giống hệt giao diện ở mọi thời điểm: Bitbucket có thể tính diff theo trạng thái nhánh và những tùy chọn hiện hành; remote-tracking refs local có thể chưa cập nhật.

Nếu PR đến từ **fork**, remote có thể không có tên `origin/feature/access-check`. Hãy xem `git remote -v` và `git branch -r` để xác định đúng nguồn, thêm/fetch remote chỉ khi được phép, hoặc dùng hash commit phù hợp.

Để xem metadata file mode:

```bash
# Thay mã commit minh họa bằng hash thực tế từ tab Commits:
git show --summary <commit-hash>
git show --stat <commit-hash>
```

Trong hai lệnh cuối, `<commit-hash>` chỉ là chỗ giữ chỗ, cần thay bằng hash thật trước khi chạy. Nếu Bitbucket hiển thị “The diff for this file is empty”, nguyên nhân có thể là **chỉ đổi whitespace đang bị ẩn** hoặc **chỉ đổi file mode**; `git show` sẽ giúp xác định.

Không dùng `git reset --hard`, force-push hoặc thay đổi branch bảo vệ chỉ để kiểm tra diff. Không chạy script chưa tin cậy hoặc build có quyền truy cập secret chỉ vì PR yêu cầu review.

## 9. Khi diff không đầy đủ hoặc quá lớn

Bitbucket Cloud giới hạn khối lượng dữ liệu có thể hiển thị để bảo đảm hiệu năng. Theo tài liệu hiện hành, giới hạn thường gồm **tối đa 2.000 dòng thay đổi hoặc 100 KB raw diff cho một tệp**, **8.000 dòng thay đổi trên toàn diff** và **200 tệp trong một diff**. Khi vượt ngưỡng, giao diện có thể chuyển sang tải **từng tệp** hoặc không hiển thị toàn bộ nội dung trong một lần.

Những trường hợp cần chú ý:

| Hiện tượng | Việc nên làm |
| --- | --- |
| Diff quá lớn, tệp không tải cùng lúc | Chọn **Load files → Individually**, đi theo file tree; yêu cầu chia PR theo mối quan tâm nếu quá khó review. |
| Tệp xuất hiện trong cây nhưng không có nội dung diff | Kiểm tra **Excluded files** của repository, tùy chọn whitespace, file mode hoặc giới hạn hiển thị. |
| File generated/minified chiếm phần lớn diff | Xem mã nguồn sinh và quy trình tạo; yêu cầu tách commit format/generated khi hợp lý. |
| Tệp binary hoặc ảnh không thể xem diff như text | Tìm preview, bản tạo và tiêu chí kiểm thử phù hợp. |
| Diff bị lỗi trên trình duyệt | Thử tải lại, trình duyệt khác hoặc đọc bằng Git CLI; không kết luận “không có thay đổi”. |

Repository admin có thể cấu hình **Excluded files** bằng pattern để không hiển thị **nội dung diff** của các tệp phù hợp; những tệp này **vẫn có thể hiện trong file tree**. Vì vậy, “không có đoạn diff” không đồng nghĩa “không có thay đổi” hay “đã được review”. Nếu file quan trọng bị loại khỏi view, reviewer nên kiểm tra bằng Source/CLI hoặc trao đổi với admin.

Khi PR quá lớn, nên đề nghị tác giả tách theo **một mục tiêu thay đổi** (ví dụ migration riêng, refactor không đổi hành vi riêng, tính năng riêng), có test và PR phù hợp. Không nên tách một thay đổi có phụ thuộc chặt chẽ theo cách khiến từng PR không build được.

## 10. Bài thực hành: phát hiện thay đổi nhỏ nhưng rủi ro cao

**Bối cảnh:** Nhóm backend đang review PR `feature/access-check` → `main` trong repository private `api-service`. Mô tả PR nói “Tối ưu kiểm tra quyền truy cập và cải thiện pipeline”. PR thay đổi:

```text
M src/security/access.ts
M src/security/access.test.ts
M bitbucket-pipelines.yml
M package.json
M package-lock.json
M docs/access-control.md
```

Reviewer được giao đánh giá **phân quyền**, **test** và **rủi ro triển khai**.

### Nhiệm vụ A — Lập bản đồ tác động

1. Mở PR và xác nhận **source/destination** đúng.
2. Vào **Files changed**, đọc danh sách tệp và xác định tệp cần ưu tiên.
3. Mở `src/security/access.ts`, tìm điều kiện tenant bị thay đổi như ví dụ ở mục 3.
4. Đọc `access.test.ts`: test có trường hợp tenant khác và người dùng inactive chưa?
5. Đọc `bitbucket-pipelines.yml`: có đổi trigger, image, runner, script deploy hoặc quyền truy cập secret không?
6. Đối chiếu `package.json` và lockfile: package mới có cần cho logic quyền truy cập hay xuất hiện do thao tác không liên quan?
7. Đọc `docs/access-control.md`: tài liệu có mô tả hành vi trước/sau và người dùng bị ảnh hưởng không?

### Nhiệm vụ B — Góp ý có thể hành động

Viết ít nhất hai bình luận:

- **Về logic:** nêu sự khác biệt `!==`/`===`, đề nghị xác nhận mục đích và bổ sung test cross-tenant.
- **Về CI:** nếu file Pipelines đổi trigger hoặc quyền chạy, yêu cầu giải thích ảnh hưởng đến kiểm tra PR và triển khai, không suy đoán chỉ từ tên nhánh.

Với thiếu sót bắt buộc sửa, tạo **task** rõ điều kiện hoàn thành. Đánh dấu Viewed sau khi xem xong từng tệp. Khi tác giả push commit mới, mở **Changes since last review** và kiểm tra lại tệp bị thay đổi.

### Nhiệm vụ C — Quyết định review

Viết một biên bản ngắn:

| Thành phần | Nội dung cần ghi |
| --- | --- |
| PR | URL/ID, source branch, destination branch |
| Phạm vi | Tệp nào đổi và mục tiêu tổng thể |
| Rủi ro cao | Dòng hoặc tệp liên quan, hành vi trước/sau |
| Bằng chứng | Test, commit, mô tả yêu cầu, trạng thái Pipelines |
| Nhận xét | Câu hỏi/đề xuất cụ thể trên dòng hoặc tệp |
| Kết quả | Có thể approve, cần sửa, hay chưa đủ thông tin; nêu lý do |

**Kết quả mong đợi:** Reviewer không dừng ở việc xác nhận “6 tệp đã xem”, mà chứng minh đã phát hiện tác động đến quyền truy cập, kiểm tra test liên quan, hiểu thay đổi CI và có yêu cầu xử lý rõ trước khi approve.

### Câu hỏi tự kiểm tra

1. Trong diff, khác nhau giữa dấu `+++ b/file` và một dòng thêm bắt đầu bằng `+` là gì?
2. Tại sao thay `!==` thành `===` có thể nguy hiểm hơn việc thay hàng trăm dòng tài liệu?
3. Khi nào nên dùng **View entire file** thay vì chỉ đọc hunk?
4. **Viewed** có tương đương **Approve** không? Khi commit mới sửa tệp đã Viewed thì điều gì xảy ra?
5. Nếu diff không có nội dung nhưng file vẫn hiện trong cây, cần kiểm tra những nguyên nhân nào?
6. Vì sao build xanh không bảo đảm điều kiện phân quyền trong code đã đúng?
7. Lúc review lại PR sau khi tác giả push commit mới, nên bắt đầu ở bộ lọc nào?
8. Với file `bitbucket-pipelines.yml`, reviewer cần kiểm tra những tác động gì ngoài cú pháp YAML?

## 11. Checklist hoàn thành

- [ ] Tôi kiểm tra đúng repository, source và destination của PR trước khi đọc diff.
- [ ] Tôi biết đọc `+`, `-`, hunk `@@`, dòng ngữ cảnh và số dòng trước/sau.
- [ ] Tôi phân biệt thêm, sửa, xóa, rename, file mode, binary và generated files.
- [ ] Tôi sử dụng Files changed, file tree, Filter files, Search changes và bộ lọc commit.
- [ ] Tôi biết chuyển unified/side-by-side, bật/tắt whitespace và mở toàn bộ tệp khi cần.
- [ ] Tôi lập được danh sách tệp theo rủi ro thay vì chỉ theo kích thước diff.
- [ ] Tôi đã kiểm tra logic, test, dữ liệu, API, quyền, CI/Pipelines, webhook/runner hoặc secrets khi có liên quan.
- [ ] Tôi viết được bình luận theo dòng/tệp với bằng chứng và đề xuất hành động.
- [ ] Tôi biết dùng comment/task, Viewed và Changes since last review.
- [ ] Tôi hiểu giới hạn hiển thị diff và biết đối chiếu với Source hoặc Git CLI.
- [ ] Tôi chỉ approve sau khi xem các thay đổi quan trọng và đánh giá kết quả review/CI phù hợp.

Đọc diff theo tệp có hệ thống giúp nhóm Bitbucket phát hiện vấn đề trước khi merge, giảm rủi ro phát hành và tận dụng tốt code review, merge checks cùng Bitbucket Pipelines. Mục tiêu của reviewer là hiểu **tác động thực tế của thay đổi** và truyền đạt bằng chứng rõ ràng, không chỉ đánh dấu đã xem đủ các tệp.

## Tài liệu tham khảo chính thức

- [Review code in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Use pull requests for code review — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/)
- [Review a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/)
- [Limits for viewing content and diffs — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/limits-for-viewing-content-and-diffs/)
- [Exclude files from pull request diffs — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/exclude-files-from-pull-request-diffs/)
- [Pull request diff is not shown or shown as empty — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/pull-request-diff-is-not-shown-or-shown-as-empty/)
- [Create a pull request for review — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Git diff — Tài liệu Git](https://git-scm.com/docs/git-diff)
