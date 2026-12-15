# Tìm kiếm mã nguồn bằng phạm vi và bộ lọc hỗ trợ trên Bitbucket

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mở **Code Search** trên Bitbucket Cloud và chọn đúng phạm vi tìm kiếm: một repository hoặc các repository được phép truy cập trong workspace.
2. Sử dụng từ khóa, cụm từ và các bộ lọc hỗ trợ như `repo:`, `path:`, `extension:`, `lang:` và `forks:true` để tìm vị trí khai báo, cách sử dụng hoặc tệp cấu hình liên quan.
3. Kết hợp điều kiện bằng các toán tử **AND, OR, NOT**, nhóm điều kiện bằng dấu ngoặc và phân biệt wildcard trong bộ lọc với wildcard của từ khóa.
4. Giải thích các giới hạn quan trọng của Code Search, đặc biệt là **chỉ tìm trên nhánh mặc định** và **chỉ trả về nội dung người dùng được quyền xem**.
5. Chuyển từ kết quả tìm kiếm sang đọc mã, kiểm tra nhánh/commit, pull request và lịch sử Git, đồng thời dùng công cụ tìm kiếm local khi tính năng web không đáp ứng.

Bài thuộc chương **Duyệt và sửa mã** của mô-đun **COLLABORATION_BITBUCKET**. Tìm đúng mã giúp người học hiểu repository trước khi tạo branch, sửa lỗi, mở pull request, code review và kiểm tra ảnh hưởng đến Bitbucket Pipelines, webhook, runner hoặc phát hành theo nhóm.

> **Phạm vi:** Các ví dụ sau dành cho **Bitbucket Cloud** và giao diện Code Search được Atlassian mô tả tại tài liệu tham khảo cuối bài. Bitbucket Data Center, một giao diện mới hoặc các tính năng tìm kiếm bằng AI/Rovo có thể có cú pháp và phạm vi khác. Các tên workspace, repo, file và hàm bên dưới đều **giả định**; hãy dùng tài nguyên mà bạn được phép truy cập. Bài không yêu cầu sửa mã production.

## 1. Chọn đúng loại tìm kiếm

Giả sử hệ thống thương mại điện tử có các repository `checkout-api`, `catalog-api` và `shared-libraries`. Nhóm muốn biết **hàm nào kiểm tra số lượng đơn hàng trước khi thanh toán**, nhưng chưa rõ nó nằm trong repo nào.

Có nhiều thao tác được gọi chung là “tìm kiếm”, nhưng phục vụ những mục tiêu khác nhau:

| Nhu cầu | Công cụ phù hợp | Phạm vi / đầu ra |
| --- | --- | --- |
| Tìm repository theo tên | Ô tìm kiếm Bitbucket hoặc trang **Repositories** | Danh sách repository phù hợp và người dùng có thể truy cập. |
| Tìm chuỗi/hàm trong mã nguồn | **Code Search** của Bitbucket | File chứa thuật ngữ trong phạm vi workspace/repo được chọn, chủ yếu ở nhánh mặc định. |
| Tìm tên file hoặc thư mục | Tìm file trong repo hoặc truy vấn theo tên file/`path:` | Vị trí file theo tên/đường dẫn. |
| Tìm đoạn thay đổi trong PR | **Files changed → Search changes** | Dòng mã xuất hiện trong **diff của PR**, không phải toàn bộ codebase. |
| Tìm trên feature branch hoặc lịch sử Git | `git grep`, `git log`, `git blame` trên bản clone | Nội dung ở revision/branch cụ thể hoặc lịch sử thay đổi. |
| Tìm trong working tree bằng công cụ editor | Tìm kiếm của IDE hoặc `rg` khi đã cài | Bao gồm nội dung local chưa commit, tùy công cụ và file bị bỏ qua. |

**Quy trình tốt:** Bắt đầu bằng phạm vi hẹp nhất hợp lý; mở rộng sang workspace nếu chưa biết repo; sau khi tìm được file, xác nhận **branch và commit** trước khi kết luận hành vi hiện tại của hệ thống.

```mermaid
flowchart TD
    A["Cần tìm một hàm,<br/>chuỗi hoặc file"] --> B{"Biết repository chưa?"}
    B -- "Có" --> C["Tìm Code trong repository"]
    B -- "Chưa" --> D["Tìm ở workspace có quyền truy cập"]
    C --> E["Thêm repo/path/<br/>extension/lang"]
    D --> E
    E --> F{"Có kết quả phù hợp?"}
    F -- "Có" --> G["Mở file và kiểm tra<br/>branch, commit, ngữ cảnh"]
    F -- "Không" --> H["Kiểm tra quyền, nhánh<br/>chỉ mục, từ khóa"]
    H --> I["Thử query khác hoặc<br/>tìm Git local"]
    I --> G
    G --> J["Đối chiếu với PR,<br/>test và ảnh hưởng DevOps"]
```

## 2. Phạm vi tìm kiếm trên Bitbucket Cloud

### 2.1. Tìm từ workspace

Trong workspace của nhóm, ô tìm kiếm có thể trả mã từ **các repository trong workspace mà tài khoản có quyền xem**. Cách này hữu ích khi chưa biết thành phần nào chứa logic cần tìm, chẳng hạn `OrderValidator` có thể được định nghĩa trong thư viện dùng chung.

Thao tác cơ bản:

1. Đăng nhập Bitbucket Cloud bằng tài khoản được cấp quyền.
2. Chuyển đến **đúng workspace**.
3. Chọn ô **Search Bitbucket** trên thanh điều hướng, hoặc dùng phím `/` khi shortcut được bật.
4. Nhập từ khóa liên quan; quan sát gợi ý repo, loại kết quả và phạm vi đang hiển thị.
5. Dùng bộ lọc `repo:` hoặc `path:` để thu hẹp khi có quá nhiều kết quả.

Khi chưa biết repository, đừng đặt `repo:` ngay từ đầu theo một tên phỏng đoán. Tìm từ khóa trước, đọc danh sách repo trong kết quả, rồi giới hạn những repo có khả năng liên quan.

### 2.2. Tìm bên trong một repository

Khi đã biết repo, mở repository đó rồi chọn ô tìm kiếm. Theo tài liệu Bitbucket Cloud, ở giao diện tìm trong repo, menu thả xuống thường đang là **Files**; chọn **Code** để tìm nội dung mã. Tên mục có thể được điều chỉnh theo giao diện.

Ví dụ đang trong `checkout-api`:

```text
OrderValidator
```

Kết quả được giới hạn theo **repository đang mở**. Nếu bạn muốn tìm cùng một tên trên nhiều repository, hãy quay lại phạm vi workspace hoặc sử dụng bộ lọc nhiều repo.

**Không nhầm “Files” với “Code”:** Chế độ Files thiên về tìm tên/đường dẫn tệp; Code Search dùng để tìm thuật ngữ xuất hiện trong nội dung và cũng có thể giúp tìm file theo tên.

### 2.3. Phạm vi không tương đương quyền truy cập

Tìm ở workspace **không vượt qua phân quyền repository**. Repo private không được cấp Read sẽ không tự xuất hiện chỉ vì bạn biết tên workspace hoặc gõ đúng từ khóa. Nếu bạn biết đồng nghiệp tìm thấy file nhưng bạn không thấy, cần kiểm tra:

- Bạn đang ở đúng workspace/tài khoản không?
- Repo có thuộc workspace đó và bạn có quyền **Read** không?
- Chuỗi cần tìm có tồn tại trong **nhánh mặc định** đang được Code Search lập chỉ mục không?
- File đó có được hỗ trợ/lập chỉ mục và đã kịp cập nhật sau push chưa?

Không xin hoặc chia sẻ tài khoản/token của người khác để mở rộng kết quả tìm kiếm. Việc cấp quyền đọc mã phải theo chính sách workspace và nhu cầu công việc.

## 3. Tìm bằng từ khóa và cụm từ chính xác

### 3.1. Một từ khóa

Nếu bạn nhớ tên class hoặc hàm, bắt đầu bằng một từ có tính phân biệt cao:

```text
OrderValidator
```

Hoặc tên hằng liên quan:

```text
INVALID_QUANTITY
```

Từ khóa cụ thể thường hữu ích hơn `order` vì giảm số file không liên quan. Trong một số trường hợp, thuật ngữ có thể xuất hiện trong tên file, comment hoặc tài liệu: cần mở kết quả để xác định thực sự là **định nghĩa**, **lời gọi** hay một ví dụ minh họa.

### 3.2. Nhiều từ và cụm từ

Theo cú pháp hiện tại, các từ thông thường đặt cạnh nhau được hiểu là yêu cầu cùng xuất hiện trong file, **không bắt buộc đứng cạnh nhau**:

```text
retry payment
```

Nếu cần các từ xuất hiện theo đúng thứ tự như một cụm, dùng dấu ngoặc kép:

```text
"payment failed"
```

Không coi tìm kiếm cụm từ là phân tích ngữ nghĩa của hàm. Một file chứa `payment failed` trong comment cũng có thể là kết quả; cần đọc code để biết xử lý thực tế.

### 3.3. Tìm tên file

Một truy vấn như:

```text
package.json
```

có thể giúp tìm file có tên đó. Tuy nhiên truy vấn tìm file cũng có thể trùng với nội dung mã; kết quả chưa chứng minh file tên `package.json` nằm ở đúng thư mục mong muốn. Kết hợp `path:` hoặc mở kết quả để xem đường dẫn.

## 4. Bộ lọc (modifiers) được hỗ trợ

Trong Bitbucket Cloud, một bộ lọc tìm kiếm có dạng **`key:value`**. Tên `key` phân biệt chữ hoa/chữ thường, nên dùng `repo:`, không dùng `REPO:`. Theo hướng dẫn Code Search hiện hành, các nhóm sau được hỗ trợ:

| Bộ lọc | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `repo:` hoặc `repository:` | `repo:checkout-api OrderValidator` | Chỉ repo có slug `checkout-api`. |
| `path:` | `path:src OrderValidator` | Chỉ file có đường dẫn khớp phần `src`. |
| `extension:` | `extension:ts OrderValidator` | Chỉ file có phần mở rộng `.ts`. |
| `lang:` hoặc `language:` | `lang:javascript retry` | Chỉ file thuộc ngôn ngữ được nhận diện. |
| `forks:true` | `forks:true payment` | Bao gồm cả kết quả ở repo fork; mặc định fork được loại trừ. |

**Giới hạn quan trọng:** Tài liệu Bitbucket Cloud về trải nghiệm tìm kiếm mới ghi nhận **project-level modifier đang được xây dựng lại**. Không coi `project:COMMERCE` là bộ lọc hiện được bảo đảm hỗ trợ. Nếu cần tìm trong một project, xác định các repo thuộc project bằng giao diện Repositories/Project, rồi tìm bằng một hoặc nhiều `repo:` phù hợp.

### 4.1. Lọc đúng repository

```text
repo:checkout-api OrderValidator
```

Tìm trong repository có slug **đúng bằng** `checkout-api`. Không có wildcard, `repo:checkout` không tự tìm `checkout-api`.

Muốn tìm các repository có tiền tố `checkout-`:

```text
repo:checkout-* OrderValidator
```

Đối với kết quả cùng tên ở các workspace khác nhau, hãy bắt đầu ở **đúng workspace** và xác minh đường dẫn kết quả. `repo:` sử dụng repository slug, không phải tên hiển thị của project.

### 4.2. Lọc theo đường dẫn

Ví dụ:

```text
path:src OrderValidator
```

Tìm các file có **thành phần đường dẫn** khớp `src` và chứa `OrderValidator`. Nếu chỉ muốn các file ở đường dẫn có hai thành phần liên tiếp:

```text
path:src/main OrderValidator
```

**Cách khớp thông thường không phải tìm chuỗi con tùy ý:** `path:mai` không khớp thành phần `main`; với tên file cần nêu đủ tên và phần mở rộng, ví dụ `path:OrderValidator.ts`. Khi muốn mẫu gần đúng, dùng wildcard hợp lệ của `path:`:

```text
path:*/src/*/handlers/* validate
```

Trong các mẫu wildcard của `path:`, dấu `*` khớp một chuỗi ký tự có thể bao gồm dấu `/`; `?` khớp đúng một ký tự. Vì vậy cần đọc kỹ pattern để tránh loại nhầm file.

### 4.3. Lọc theo phần mở rộng và ngôn ngữ

```text
extension:ts OrderValidator
```

**Không thêm dấu chấm** trong giá trị extension: viết `extension:go`, không viết `extension:.go`.

Lọc theo ngôn ngữ:

```text
lang:typescript OrderValidator
```

Ngôn ngữ được hệ thống nhận diện và ánh xạ với phần mở rộng file; bộ lọc `lang:` **không liên quan đến phần “Language” hiển thị trong cấu hình repository**. Một ngôn ngữ có thể tương ứng với nhiều extension. Nếu không rõ alias ngôn ngữ có được hỗ trợ, bắt đầu bằng `extension:` của file cụ thể.

### 4.4. Forks

```text
forks:true retry
```

Theo tài liệu hiện hành, `forks:true` là một **top-level modifier**, chỉ nhận giá trị `true` và không được nhóm với các modifier khác qua `AND`, `OR` hoặc phủ định. Nếu không cần mã của các repo fork, hãy để hành vi mặc định loại trừ fork để giảm nhiễu.

## 5. Kết hợp bộ lọc và toán tử

### 5.1. Nhiều bộ lọc ngầm kết hợp bằng AND

```text
repo:checkout-api path:src extension:ts OrderValidator
```

Ý nghĩa: tìm file **thuộc `checkout-api`**, có đường dẫn khớp `src`, có phần mở rộng `.ts` và chứa `OrderValidator`.

Bạn có thể viết `AND` giữa các modifier, nhưng không cần:

```text
repo:checkout-api AND extension:ts OrderValidator
```

Điểm khác biệt quan trọng: `AND`/`OR`/`NOT` được dùng với **modifiers**, không được đặt tùy ý giữa các từ khóa thông thường như biểu thức Boolean của một công cụ grep.

### 5.2. OR cho nhiều repository

Truy vấn hợp lệ:

```text
OrderValidator (repo:checkout-api or repo:shared-libraries)
```

Đây là cách tìm ở **một trong hai** repo. Viết:

```text
repo:checkout-api repo:shared-libraries OrderValidator
```

sẽ không cho kết quả mong muốn, vì điều kiện ngầm là file phải cùng lúc thuộc **hai repository khác nhau**.

Kết hợp nhiều nhóm OR:

```text
OrderValidator (repo:checkout-api or repo:shared-libraries) (extension:ts or extension:js)
```

Ý nghĩa: mã chứa `OrderValidator` nằm trong một trong hai repo và thuộc một trong hai loại file `.ts` hoặc `.js`. Với điều kiện trong ngoặc, hãy ghi rõ toán tử; `(repo:A repo:B)` không phải cách nhóm hợp lệ.

### 5.3. Loại trừ bằng NOT hoặc dấu trừ

Muốn tìm mã nhưng bỏ file có đường dẫn `test`:

```text
OrderValidator repo:checkout-api NOT path:test
```

Tương đương về ý tưởng với:

```text
OrderValidator repo:checkout-api -path:test
```

Muốn bỏ hai repository:

```text
OrderValidator -(repo:old-checkout or repo:checkout-sandbox)
```

**Không viết `NOT OrderValidator`** với ý định phủ định từ khóa, vì toán tử phủ định trong cú pháp này dùng cho **modifier**, không phải từ khóa tự do.

### 5.4. Phân biệt wildcard của bộ lọc và wildcard của từ khóa

Hợp lệ trong modifier:

```text
repo:payment-* retry
path:*/styles/*.css class
```

Không được hỗ trợ để mở rộng nội dung từ khóa:

```text
retr*
val?date
```

Bitbucket Code Search không hỗ trợ regex cho phần truy vấn mã nguồn. Nếu cần biểu thức chính quy hoặc tìm nhiều mẫu phức tạp, cân nhắc `rg`/`git grep` trên một bản clone có quyền truy cập.

### 5.5. Bảng nhanh: cú pháp đúng và những nhầm lẫn

| Truy vấn | Đánh giá | Lý do |
| --- | --- | --- |
| `repo:checkout-api validate` | Đúng | Giới hạn một repo, tìm từ khóa. |
| `extension:ts path:src validate` | Đúng | Kết hợp hai modifier bằng AND. |
| `validate (repo:checkout-api or repo:catalog-api)` | Đúng | OR giữa hai modifier cùng loại. |
| `validate -extension:md` | Đúng | Loại file Markdown khỏi kết quả. |
| `REPO:checkout-api validate` | Sai | Tên modifier phân biệt hoa/thường. |
| `extension:.ts validate` | Sai về giá trị | Dùng `extension:ts`, không kèm dấu chấm. |
| `validate OR retry` | Không được hỗ trợ theo cách này | OR không dùng trực tiếp giữa hai từ khóa thường. |
| `repo:A repo:B validate` | Thường không cho kết quả mong đợi | AND ngầm yêu cầu file cùng thuộc hai repo. |
| `project:COMMERCE validate` | Không nên dùng làm điều kiện đã được bảo đảm | Modifier project chưa được triển khai trong trải nghiệm tìm kiếm mới tại thời điểm tham khảo. |

## 6. Quy trình thực tế: tìm nơi kiểm tra số lượng đơn hàng

### Bối cảnh

Lỗi được báo: một số đơn hàng có số lượng bằng `-1` vẫn vượt qua bước kiểm tra đầu vào. Nhóm chưa biết nơi cần sửa thuộc `checkout-api` hay thư viện `shared-libraries`. Bạn có quyền Read hai repository và được yêu cầu **xác định vị trí mã**, chưa phải sửa trực tiếp.

### Bước 1 — Tìm từ khóa có ý nghĩa

Ở phạm vi workspace, thử:

```text
INVALID_QUANTITY
```

Nếu không thấy, thử tên hàm/kiểu dữ liệu:

```text
OrderValidator
```

Không gõ hàng chục từ khóa rộng cùng lúc. Hãy dùng tên lỗi, hàm, endpoint hoặc thông báo người dùng đã biết để tăng khả năng xác định mã liên quan.

### Bước 2 — Thu hẹp repository

Khi kết quả tập trung ở hai repo:

```text
OrderValidator (repo:checkout-api or repo:shared-libraries)
```

Đọc slug repo trong kết quả; tránh nhầm mã ví dụ trong `checkout-tests` với định nghĩa đang chạy trong `checkout-api`.

### Bước 3 — Lọc đường dẫn và extension

Nếu dịch vụ dùng TypeScript:

```text
OrderValidator repo:checkout-api path:src extension:ts
```

Nếu cần xem test đang đề cập cùng symbol:

```text
OrderValidator repo:checkout-api path:test
```

Không có kết quả ở `path:test` có thể do repo dùng thư mục `tests` hoặc `__tests__`. Hãy quan sát cấu trúc thật trước khi kết luận “không có test”.

### Bước 4 — Mở file và xem ngữ cảnh

Với file tìm thấy, ghi lại:

1. **Workspace, repository slug và đường dẫn file**, ví dụ `src/orders/order-validator.ts`.
2. **Nhánh đang xem**; Code Search tiêu chuẩn lập chỉ mục nhánh mặc định.
3. Tên hàm/class và vai trò: khai báo, lời gọi, xử lý lỗi hay test.
4. Các vị trí **gọi hàm** và những trường hợp đầu vào cần xem xét.
5. Commit SHA hoặc liên kết tới revision cụ thể khi cần gửi bằng chứng cho reviewer.

Không đọc chỉ một dòng khớp rồi tự kết luận đây là nơi gây lỗi; hàm có thể chỉ là wrapper, comment hoặc đoạn mã không còn được sử dụng.

### Bước 5 — Đối chiếu PR và CI/CD

Nếu phát hiện `OrderValidator` nằm trong một file vừa sửa ở PR chưa merge:

- Mở PR, xem **Files changed** và nhánh **source/destination**.
- Dùng **Search changes** nếu cần tìm chuỗi trong **diff của PR**.
- Đọc thảo luận review, trạng thái test và commit mới nhất liên quan.
- Nếu thay đổi ảnh hưởng đường kiểm tra trước thanh toán, xem unit/integration tests, kết quả Bitbucket Pipelines và tác động đến môi trường staging.

Với báo cáo lỗi production, cần đối chiếu commit/tag đang **được triển khai thực tế**; code trên nhánh mặc định chưa chắc trùng artifact đang chạy.

### Bước 6 — Ghi kết quả truy vết

Một ghi chú có thể gồm:

| Trường | Ví dụ minh họa |
| --- | --- |
| Repository | `checkout-api` |
| File | `src/orders/order-validator.ts` |
| Ký hiệu | `OrderValidator.validateQuantity` |
| Revision | SHA hoặc liên kết commit đã kiểm tra |
| Dấu hiệu | Hàm được gọi từ luồng tạo đơn; kiểm tra test với giá trị âm |
| Liên quan PR | PR sửa validation (nếu có) và trạng thái CI |
| Giới hạn | Chưa xác minh phiên bản đang chạy ở production |

Người nhận ghi chú có thể mở đúng code, kiểm tra giả thuyết và quyết định thay đổi thông qua branch, PR, review.

## 7. Các giới hạn cần hiểu trước khi tin vào “không có kết quả”

Theo hướng dẫn Code Search Bitbucket Cloud được tham khảo:

| Giới hạn | Hệ quả thực tế | Cách xử lý |
| --- | --- | --- |
| **Chỉ tìm nhánh mặc định** | Mã chỉ nằm trên feature branch không xuất hiện trong Code Search thông thường. | Chọn branch để xem file trong giao diện hoặc dùng Git local tìm theo revision. |
| **Chỉ mục file nhỏ hơn 512 KB** theo tài liệu hiện hành | File lớn có thể bị bỏ qua trong kết quả. | Mở file trực tiếp hoặc kiểm tra trên clone; đối chiếu giới hạn phiên bản thực tế. |
| **Không tìm từ khóa bằng `*`/`?`** | `handl*` không thay được việc thử các từ khóa khác. | Dùng thuật ngữ đầy đủ hoặc công cụ local hỗ trợ mẫu. |
| **Không hỗ trợ regular expression** | Không dùng `[A-Z]+` hoặc biểu thức phức tạp như grep trong query. | Dùng `rg` hoặc `git grep`. |
| **Không phân biệt hoa/thường ở phần lớn thuật ngữ** | Kết quả có thể bao gồm biến thể về chữ hoa. | Đọc vị trí khớp; chú ý wildcard `repo:`/`path:` có phân biệt hoa/thường. |
| **Giới hạn theo quyền xem** | Không thấy kết quả trong repo private chưa được cấp quyền. | Xin quyền Read hợp lệ hoặc nhờ owner tra cứu. |
| **Chỉ mục có thể cập nhật không tức thời** | Commit vừa push có thể chưa hiện ngay. | Kiểm tra branch/commit trực tiếp, rồi thử lại sau. |
| **Fork bị loại trừ theo mặc định** | Có thể bỏ sót mã trong repo fork. | Chỉ dùng `forks:true` nếu việc tìm ở fork thực sự cần thiết. |

**Không đồng nhất giới hạn của các phiên bản tài liệu:** Nếu một bài Knowledge Base cũ nêu kích thước file, chiều dài query hoặc quy tắc khác, ưu tiên tài liệu Code Search hiện hành và kiểm tra lại hành vi tại workspace thật.

### 7.1. Không có kết quả chưa chắc là không tồn tại mã

Ví dụ bạn tìm `feature/payment-retry` trên Code Search nhưng chức năng mới chưa merge vào `main`. Việc tìm không thấy tên hàm `retryPayment` có thể xuất phát từ **giới hạn nhánh mặc định**, không có nghĩa feature branch không chứa mã ấy.

Tương tự, một truy vấn quá chặt như `repo:checkout-api path:test extension:go retry` có thể trả rỗng vì repo dùng `tests` và TypeScript. Nới bộ lọc theo từng bước giúp xác định **điều kiện nào làm mất kết quả**.

## 8. Tìm mã trên nhánh khác và trong lịch sử Git

Khi cần kiểm tra nhánh tính năng chưa merge hoặc revision đã phát hành, hãy clone repository mà bạn được cấp quyền rồi dùng công cụ local. Đây là **tìm kiếm có tham chiếu revision rõ ràng**, khác với Code Search trên nhánh mặc định.

### 8.1. Chuẩn bị bản clone

```bash
# URL ví dụ, thay bằng URL Clone thực của repository bạn được phép đọc
git clone git@bitbucket.org:devops-lab/checkout-api.git
cd checkout-api
git fetch origin
git branch -a
git status -sb
```

Hãy dùng SSH/HTTPS theo chính sách nhóm. `git fetch` cập nhật các tham chiếu remote-tracking, không tự merge code vào nhánh local đang checkout. Trước khi tìm, xác minh repo đúng và nhánh `origin/feature/payment-retry` thực sự tồn tại.

### 8.2. Tìm chuỗi trên nhánh mặc định hoặc feature branch

```bash
# Tìm chuỗi cố định trên snapshot origin/main
git grep -n -F "retryPayment" origin/main -- src/

# Tìm trên nhánh tính năng nếu remote-tracking branch tồn tại
git grep -n -F "retryPayment" origin/feature/payment-retry -- src/
```

`-F` tìm **chuỗi cố định**, `-n` hiển thị số dòng. Phần `-- src/` giới hạn vào thư mục `src` nếu thư mục đó thực sự có trong revision. `git grep` khi nhận revision sẽ tìm trong tree của revision được chỉ định, cho phép so sánh nhánh khác nhau mà không nhất thiết phải checkout.

Nếu không rõ thư mục, bỏ bộ lọc `src/`:

```bash
git grep -n -F "retryPayment" origin/feature/payment-retry
```

Đối với tìm theo mẫu chính quy hỗ trợ bởi Git:

```bash
git grep -n -E "retry(Payment|Order)" origin/main -- src/
```

Đọc kỹ ý nghĩa regex và trích dẫn chuỗi phù hợp với shell. Đây là **lệnh Git local**, không phải cú pháp tìm kiếm của Bitbucket web.

### 8.3. Tìm trong working tree bằng ripgrep

Nếu đã cài `rg`:

```bash
rg -n "retryPayment" src
rg -n -g "*.ts" "retryPayment" src
```

`rg` tiện để tìm trong code **đang nằm trên máy** (có thể gồm thay đổi chưa commit) và có hỗ trợ regular expression. Kết quả phụ thuộc file hiện có, file bị bỏ qua và cấu hình của ripgrep. `rg -g "*.ts"` lọc glob file local, **khác** với bộ lọc `extension:ts` của Bitbucket Code Search.

### 8.4. Tìm commit đã thêm hoặc xóa một chuỗi

```bash
git log --oneline -S"retryPayment" -- src/
```

`git log -S` tìm commit nơi **số lần xuất hiện** của chuỗi thay đổi trong phạm vi lịch sử/đường dẫn được xét. Nó hữu ích khi tìm thời điểm một ký hiệu được thêm hoặc xóa, nhưng không phải mọi sửa đổi chứa chuỗi đều được liệt kê nếu số lần xuất hiện không đổi.

Nếu biết file cần điều tra:

```bash
git log --oneline -- src/payments/retry-service.ts
git blame -- src/payments/retry-service.ts
```

`git blame` cung cấp thông tin dòng mã gắn với commit lịch sử; cần đọc cả diff, PR và bối cảnh trước khi kết luận nguyên nhân hoặc trách nhiệm.

> **Lưu ý DevOps:** Khi đối chiếu với sự cố ở production, tìm đúng **commit SHA/tag của artifact đã triển khai**, không chỉ tìm ở `main` hiện tại.

## 9. Tìm trong pull request và phân biệt với Code Search

Trong một PR Bitbucket Cloud, tab **Files changed** phục vụ **code review**. Hai thao tác hữu ích là:

1. **Filter files:** Lọc danh sách file hoặc thư mục trong cây file của PR theo văn bản tên/đường dẫn; giao diện có thể cho dùng dấu `!` để loại các file khớp.
2. **Search changes:** Tìm một chuỗi trong **các dòng mã thay đổi của diff PR**; chọn kết quả để nhảy đến dòng tương ứng.

Hai thao tác này khác Code Search theo workspace:

| Câu hỏi | Dùng gì? |
| --- | --- |
| “Hàm này được khai báo ở repo nào?” | Code Search với phạm vi workspace, `repo:` và `path:`. |
| “Trong PR này file nào tên `validator`?” | Filter files trong PR. |
| “PR này có chỉnh dòng chứa `retryPayment` không?” | Search changes trong PR. |
| “Hàm tồn tại ở feature branch nhưng chưa merge?” | Chọn branch trong repo hoặc `git grep` trên revision của branch. |
| “Ai thêm một điều kiện cụ thể và từ commit nào?” | `git log -S`, `git blame` rồi đối chiếu PR. |

Tìm được một dòng trong diff chưa chứng minh code trong nhánh đích đã chứa thay đổi đó; xem trạng thái PR (mở, đã merge hay từ chối) và SHA thích hợp.

## 10. Bảo mật và hiệu quả khi tìm kiếm mã

Tìm kiếm là thao tác chủ yếu để **đọc và truy vết**, nhưng có liên hệ trực tiếp đến quản trị mã nguồn:

- **Phân quyền:** Kết quả chỉ phản ánh repository mà danh tính có quyền đọc. Nếu cần triage lỗi đa repo, nhờ đúng maintainer cấp quyền phù hợp.
- **Bí mật:** Không sao chép access token, private key hoặc nội dung nhạy cảm vào query, ticket công khai hay ảnh chụp kết quả. Nếu phát hiện secret trong mã, báo đúng kênh bảo mật để thu hồi và xử lý; không đăng lại giá trị bí mật.
- **Nhánh và review:** Code Search có thể chưa bao gồm code trong PR đang mở. Khi đánh giá merge checks và test, kiểm tra source branch và commit của PR.
- **Pipeline và cấu hình:** Tìm `bitbucket-pipelines.yml`, tên job hoặc script triển khai là điểm bắt đầu để hiểu CI/CD; không tự kết luận pipeline đã chạy thành công chỉ từ file cấu hình.
- **Webhook/runner:** Tên endpoint, file script hoặc runner label có thể xuất hiện trong code, nhưng quyền thực thi và secret thường được quản lý ngoài repository. Cần đối chiếu với cấu hình dịch vụ tương ứng.
- **Bản phát hành:** Gắn phát hiện với commit SHA, trạng thái test và artifact đã deploy để tránh điều tra sai phiên bản.

### 10.1. Checklist cho một kết quả đáng tin

Trước khi báo “đã tìm được nơi cần sửa”, xác nhận:

1. Truy vấn có **đúng workspace/repository** và đang xét đúng chế độ Code/File không?
2. Đã biết **nhánh và commit** của mã được mở chưa?
3. File là code thực thi, test, config hay chỉ tài liệu/comment?
4. Đã tìm nơi **gọi hàm** và test liên quan để đánh giá phạm vi tác động chưa?
5. Có PR/commit đang thay đổi cùng đoạn code không?
6. Nếu ảnh hưởng production, đã đối chiếu revision đang triển khai và kết quả pipeline chưa?
7. Ghi chú/bằng chứng có loại bỏ dữ liệu nhạy cảm và chỉ chia sẻ cho người có quyền không?

## 11. Khắc phục lỗi tìm kiếm thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Tìm `OrderValidator` không thấy nhưng đồng nghiệp nhìn thấy | Khác workspace, khác quyền hoặc mã chỉ trên branch khác | Kiểm tra danh tính, repo, nhánh mặc định và quyền Read. |
| `repo:checkout` không tìm thấy `checkout-api` | Bộ lọc cần đúng slug khi không có wildcard | Dùng `repo:checkout-api` hoặc `repo:checkout-*`. |
| `extension:.go` không có kết quả | Có dấu chấm thừa | Đổi thành `extension:go`. |
| `REPO:checkout-api` báo lỗi | Tên modifier phân biệt chữ hoa/thường | Dùng `repo:checkout-api`. |
| `path:valid` không thấy `validator.ts` | Path segment không khớp một phần bất kỳ | Dùng thành phần chính xác hoặc wildcard `path:` phù hợp. |
| `repo:A repo:B` trả rỗng | Hai điều kiện repo được AND ngầm | Dùng `(repo:A or repo:B)`. |
| `foo OR bar` không hoạt động như mong muốn | OR không áp dụng giữa từ khóa tự do | Tìm riêng hoặc kết hợp modifier được hỗ trợ. |
| Không thấy code vừa push lên feature branch | Code Search chỉ lập chỉ mục nhánh mặc định | Mở nhánh trực tiếp hoặc `git grep` tại revision đó. |
| File rất lớn không hiện | Vượt giới hạn lập chỉ mục | Mở file hoặc tìm trên clone local có quyền. |
| Tìm tên file nhưng kết quả có mã không liên quan | Truy vấn tên cũng có thể trả nội dung khớp | Chọn chế độ Files hoặc thêm `path:`, kiểm tra đường dẫn. |
| Tìm ngay sau merge chưa thấy | Có thể có độ trễ lập chỉ mục | Xác nhận commit trên nhánh mặc định, thử lại khi chỉ mục cập nhật. |
| Lọc `project:` không hoạt động | Modifier project chưa có trong trải nghiệm tìm kiếm mới | Xem danh sách repo của project rồi dùng `repo:` hoặc tìm từ workspace. |

### Quy trình chẩn đoán từng bước

1. Bỏ tất cả bộ lọc, tìm **một thuật ngữ đặc trưng** trong đúng workspace.
2. Nếu có kết quả, thêm `repo:` rồi `path:`/`extension:` từng bộ lọc một; ghi lại bộ lọc làm mất kết quả.
3. Nếu không có kết quả, kiểm tra quyền Read, nhánh mặc định và xem trực tiếp file bằng giao diện Bitbucket.
4. Nếu file ở branch không phải default hoặc cần regex/lịch sử, dùng bản clone Git với revision chỉ định.
5. Nếu file đã ở default branch, đúng quyền, kích thước cho phép và vẫn không được lập chỉ mục sau khi chờ phù hợp, cung cấp thông tin đã kiểm chứng cho quản trị viên hoặc Atlassian Support để điều tra.

Không thay đổi quyền repository hoặc vô hiệu bảo vệ nhánh chỉ vì Code Search không trả kết quả.

## 12. Bài thực hành: tìm mã liên quan đến một lỗi và chuẩn bị code review

**Bối cảnh:** Nhóm có một workspace sandbox chứa hai repository giả định: `checkout-api` và `shared-libraries`. Trong đó có các file TypeScript minh họa quy trình xử lý đơn hàng. Học viên được cấp quyền đọc; thay đổi mã chỉ thực hiện trên branch demo nếu được cho phép.

### Phần A — Xác định phạm vi

1. Mở Bitbucket Cloud và chọn workspace đúng.
2. Tìm từ khóa `OrderValidator` trên phạm vi workspace.
3. Mở riêng `checkout-api`, chọn tìm **Code** thay vì chỉ lọc Files.
4. So sánh phạm vi và kết quả hai cách tìm; giải thích khi nào cần tìm trên workspace.

### Phần B — Lọc và giải thích query

Thực hiện hoặc phân tích các truy vấn sau (thay thuật ngữ cho phù hợp code sandbox):

```text
OrderValidator
OrderValidator repo:checkout-api
OrderValidator repo:checkout-api path:src
OrderValidator repo:checkout-api extension:ts
OrderValidator (repo:checkout-api or repo:shared-libraries)
OrderValidator repo:checkout-api NOT path:test
```

Với từng truy vấn, ghi **mục tiêu, phạm vi, số lượng/vị trí kết quả thực tế**, và nguyên nhân nếu không có kết quả. Không tự bịa số lượng khớp; kết quả phụ thuộc nội dung repository của lớp học.

### Phần C — Đối chiếu revision

1. Chọn một file phù hợp, ghi đường dẫn và commit SHA.
2. Kiểm tra xem có feature branch demo chứa thay đổi liên quan không.
3. Nếu có bản clone, dùng `git grep -n -F` trên `origin/main` và branch demo; ghi khác biệt.
4. Mở một PR demo nếu đã có, dùng **Search changes** để xem liệu PR có chỉnh ký hiệu đó.
5. Mô tả test cần kiểm tra trước khi merge và cách xác nhận commit được deploy (nếu bài thực hành có pipeline demo).

### Phần D — Kết luận điều tra

Viết một đoạn ngắn cho reviewer gồm:

- Repo, đường dẫn, nhánh/commit đã kiểm tra.
- Vị trí khai báo/lời gọi và lý do nghi liên quan.
- PR hoặc test liên quan (nếu có).
- Phần chưa kiểm chứng: code production, dữ liệu thực tế, test hoặc quyền truy cập.
- Không đính kèm secret hoặc ảnh chụp mã mà người nhận không được phép xem.

### Tiêu chí hoàn thành

| Tiêu chí | Biểu hiện đạt yêu cầu |
| --- | --- |
| Chọn phạm vi đúng | Phân biệt workspace, repository và tìm trong diff PR. |
| Cú pháp bộ lọc | Dùng đúng `repo:`, `path:`, `extension:`/`lang:`; biết OR/NOT áp dụng cho modifier. |
| Hiểu giới hạn | Nêu đúng tìm ở default branch, quyền đọc và giới hạn chỉ mục. |
| Truy vết mã | Ghi đường dẫn, nhánh, SHA và ngữ cảnh hàm thay vì chỉ chụp một dòng khớp. |
| Chọn công cụ thay thế | Biết dùng `git grep`/`rg` khi cần tìm branch khác hoặc regex. |
| Cộng tác an toàn | Có bằng chứng đủ để reviewer/CI kiểm tra, không lộ bí mật. |

## 13. Câu hỏi tự kiểm tra

**1. Tìm ở workspace khác tìm trong một repository ra sao?**  
Ở workspace, tìm được mã từ các repository mà tài khoản có quyền truy cập trong workspace đó; trong repository, phạm vi chỉ là repo đang mở và các đường dẫn thuộc nó.

**2. Cú pháp nào giới hạn code ở repo `checkout-api` và file TypeScript?**  
Ví dụ: `repo:checkout-api extension:ts OrderValidator`.

**3. Vì sao `repo:checkout-api repo:catalog-api foo` thường không trả kết quả?**  
Vì các modifier mặc định kết hợp bằng AND. Dùng `foo (repo:checkout-api or repo:catalog-api)` để tìm ở một trong hai repo.

**4. `path:main` có khớp thư mục `src/main` không?**  
Có, vì `main` là một thành phần đường dẫn hoàn chỉnh; nhưng `path:mai` sẽ không khớp `main`.

**5. Có thể dùng `OR` giữa hai từ khóa như `login OR logout` không?**  
Không theo cú pháp Code Search được mô tả; `OR` dùng giữa các modifier. Tìm riêng hai thuật ngữ hoặc thay đổi bộ lọc cho phù hợp.

**6. Vì sao file chỉ có ở feature branch không được Code Search trả về?**  
Vì Code Search tiêu chuẩn trên Bitbucket Cloud tìm trong nhánh mặc định của repository, không tự quét mọi branch.

**7. Khi cần tìm chuỗi trên một revision cụ thể, lệnh Git nào hữu ích?**  
`git grep -n -F "chuoi" origin/ten-nhanh` trên một bản clone đã fetch và có quyền truy cập.

**8. `Search changes` trong PR có giống Code Search toàn repository không?**  
Không. Nó tìm trong diff của PR đang xem; Code Search tìm mã theo phạm vi workspace/repo và chỉ mục của Bitbucket.

**9. Không thấy kết quả có đủ để kết luận mã không tồn tại không?**  
Không. Có thể sai phạm vi, thiếu quyền, sai bộ lọc, file quá lớn, branch khác hoặc chỉ mục chưa cập nhật.

**10. Vì sao phải kiểm tra commit SHA trước khi mô tả lỗi production?**  
Vì nhánh mặc định có thể đã thay đổi, trong khi hệ thống production đang chạy artifact được xây dựng từ commit/tag khác.

## Tài liệu tham khảo

- [Search in Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/search-in-bitbucket-cloud/) — Phạm vi workspace/repository, cú pháp `repo:`, `path:`, `extension:`, `lang:`, `forks:true`, toán tử và giới hạn tìm kiếm. Đây là nguồn chính để đối chiếu cú pháp hiện hành.
- [Review code in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/) — Tìm file và tìm đoạn thay đổi trong tab Files changed của PR.
- [Keyboard shortcuts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/keyboard-shortcuts/) — Các phím tắt có thể áp dụng trong giao diện Bitbucket.

## Tóm tắt

Để tìm mã hiệu quả trong Bitbucket, hãy **xác định đúng phạm vi**, bắt đầu bằng một từ khóa có ý nghĩa rồi thêm các bộ lọc được hỗ trợ như `repo:`, `path:`, `extension:` và `lang:`. Khi kết hợp nhiều repo hoặc loại file, dùng **OR giữa các modifier** và kiểm tra quy tắc AND mặc định. Luôn nhớ Code Search tiêu chuẩn tìm trên **nhánh mặc định** và chỉ trả về nội dung bạn có quyền xem; kết quả rỗng không chứng minh mã không tồn tại. Với feature branch, regex hoặc lịch sử, dùng Git local và ghi **đường dẫn, nhánh, commit SHA, PR và bằng chứng kiểm thử** để hỗ trợ code review cũng như phát hành an toàn.
