# Mô hình dữ liệu và cách chọn những thuộc tính cần biểu diễn

> **Chương:** Mô hình dữ liệu  
> **Trọng tâm:** Chuyển nhu cầu thực tế thành các thực thể, thuộc tính, quan hệ và ràng buộc dữ liệu; lựa chọn thông tin đủ để trả lời câu hỏi nghiệp vụ và bảo vệ tính đúng đắn, nhưng tránh lưu những thuộc tính thừa, mơ hồ hoặc không thể duy trì nhất quán.

Một hệ thống thư viện muốn trả lời ba câu hỏi: “Thư viện có sách *Nhập môn thuật toán* không?”, “Hiện còn bao nhiêu **bản** có thể cho mượn?” và “Ai đang giữ **bản có mã tem CP-018**?”. Nếu chỉ lưu mỗi **tên sách** và **số lượng**, hệ thống có thể trả lời câu hỏi đầu tiên, nhưng rất khó trả lời chính xác câu hỏi về từng bản và người đang mượn.

Vấn đề không bắt đầu ở việc chọn SQL hay NoSQL. Nó bắt đầu trước đó: **thế giới thực có những đối tượng nào, chúng khác nhau ra sao và cần ghi lại những thuộc tính nào để giải được bài toán?**

Mô hình dữ liệu là một cách **trừu tượng hóa** thế giới thực thành cấu trúc đủ rõ cho con người suy luận và cho chương trình xử lý. Một mô hình tốt không ghi chép mọi điều có thể quan sát; nó giữ lại **những thông tin cần thiết** cùng các quy tắc để dữ liệu luôn mang ý nghĩa.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dữ liệu**, **thông tin**, **đối tượng nghiệp vụ**, **mô hình dữ liệu** và **cách lưu trữ vật lý**.
2. Xác định thực thể, thuộc tính, quan hệ, khóa định danh, kiểu dữ liệu, miền giá trị và những ràng buộc quan trọng.
3. Chọn thuộc tính bằng cách xuất phát từ câu hỏi nghiệp vụ, thao tác cần hỗ trợ và những bất biến phải kiểm soát.
4. Phân biệt thuộc tính **bắt buộc**, **tùy chọn**, **dẫn xuất**, **lịch sử** và **nhạy cảm**; xử lý đúng giá trị thiếu, giá trị không áp dụng và giá trị 0.
5. Thiết kế mô hình thư viện phân biệt **đầu sách**, **bản sách**, **người mượn** và **phiếu mượn**.
6. Giải thích các lựa chọn giữa mô hình quan hệ, tài liệu JSON, khóa–giá trị và đồ thị, cũng như giữa chuẩn hóa và phi chuẩn hóa.
7. Đánh giá ảnh hưởng của mô hình tới thuật toán, truy vấn, hệ điều hành, mạng, cơ sở dữ liệu và tính nhất quán khi dữ liệu thay đổi.
8. Kiểm chứng một mô hình bằng tình huống biên, dữ liệu mẫu, câu truy vấn và tiêu chí chấp nhận.

## 2. Dữ liệu, thông tin và mô hình dữ liệu

**Dữ liệu** là những giá trị hoặc ký hiệu được ghi lại theo một cách biểu diễn: chuỗi `"000127"`, số `3`, thời điểm `2026-11-29T09:00:00Z` hay một trạng thái `"ACTIVE"`.

**Thông tin** là ý nghĩa mà ta có thể rút ra từ dữ liệu trong một ngữ cảnh. Số `3` tự nó chưa cho biết điều gì: đó là ba bản sách, ba ngày trễ hay trạng thái số 3? Chỉ khi đặt vào **thuộc tính và quy tắc** thích hợp, giá trị mới có nghĩa đối với chương trình và người dùng.

**Mô hình dữ liệu** mô tả những loại đối tượng nào được ghi nhận, mỗi đối tượng có thuộc tính gì, chúng liên hệ với nhau thế nào và những trạng thái nào được xem là hợp lệ.

Ví dụ:

```text
Đối tượng: BẢN_SÁCH
  mã_bản: "CP-018"
  đầu_sách: "BK-127"
  tình_trạng_vật_lý: "GOOD"

Đối tượng: LƯỢT_MƯỢN
  mã_lượt: "LN-910"
  mã_bản: "CP-018"
  mã_người_mượn: "U-007"
  thời_điểm_mượn: 2026-11-29T09:00:00Z
  thời_hạn_trả:   2026-12-13T09:00:00Z
  thời_điểm_kết_thúc: chưa có
```

Một đối tượng `LƯỢT_MƯỢN` đang mở có thể cho biết `CP-018` đang được mượn. Nếu truy vấn được định nghĩa rõ, ta không cần lưu thêm một cờ “đang mượn” ở nhiều nơi một cách tùy tiện.

### 2.1. Dữ liệu khác với cấu trúc chứa dữ liệu

Hai mô hình có thể biểu diễn cùng thực tế bằng những cấu trúc khác nhau:

- Các **bảng quan hệ** có khóa và khóa ngoại.
- Một **tài liệu JSON** chứa các đối tượng lồng nhau.
- Một **đồ thị** gồm nút và cạnh.
- Một **ánh xạ khóa–giá trị** phục vụ tra cứu.

Thay đổi biểu diễn có thể làm thuật toán truy vấn nhanh hoặc chậm hơn, nhưng phải giữ được những **câu trả lời nghiệp vụ** đã cam kết. Chuyển danh sách bản sách sang một số lượng tổng hợp có thể giúp đếm nhanh, nhưng sẽ làm mất khả năng xác định chính xác từng bản nếu không giữ dữ liệu chi tiết ở nơi khác.

### 2.2. Mô hình là một sự lựa chọn có chủ đích

Không có mô hình duy nhất đúng cho mọi mục đích. Một hệ thống quản lý thư viện cần theo dõi từng bản sách; một ứng dụng thống kê xuất bản có thể chỉ cần tên tác phẩm, tác giả và số lần mượn theo tháng.

Mô hình khác nhau vì **câu hỏi khác nhau**, không nhất thiết vì một bên thiết kế tốt hơn bên kia.

## 3. Ba mức mô hình: khái niệm, logic và vật lý

Để tránh trộn lẫn ý nghĩa nghiệp vụ với chi tiết triển khai, có thể phân tích ba mức:

| Mức | Câu hỏi trung tâm | Ví dụ |
| --- | --- | --- |
| **Khái niệm** (*conceptual*) | Có những khái niệm và quan hệ nghiệp vụ nào? | Một đầu sách có nhiều bản sách; một người dùng có thể tạo nhiều lượt mượn. |
| **Logic** (*logical*) | Các khái niệm được tổ chức thành những trường, bảng, khóa, ràng buộc nào? | `Book(id,title)`, `Copy(id,book_id)`, `Loan(id,copy_id,user_id,...)`. |
| **Vật lý** (*physical*) | Hệ quản trị lưu, đánh chỉ mục, phân vùng và truy xuất ra sao? | B-tree trên `book_id`, phân vùng bảng lịch sử, nén dữ liệu. |

Mức khái niệm có thể tồn tại trước khi chọn hệ quản trị cơ sở dữ liệu. Mức logic cần thể hiện chính xác những quan hệ và quy tắc mà chương trình dựa vào. Mức vật lý ảnh hưởng hiệu năng và khả năng vận hành nhưng không nên làm thay đổi tùy ý **ý nghĩa** của dữ liệu.

### 3.1. Sơ đồ khái niệm của một thư viện

```mermaid
erDiagram
    BOOK ||--o{ COPY : "co nhieu ban"
    USER ||--o{ LOAN : "thuc hien"
    COPY ||--o{ LOAN : "duoc muon qua thoi gian"
    BOOK {
        string book_id
        string title
    }
    COPY {
        string copy_id
        string book_id
        string physical_condition
    }
    USER {
        string user_id
        string display_name
    }
    LOAN {
        string loan_id
        string copy_id
        string user_id
        datetime borrowed_at
        datetime due_at
        datetime ended_at
    }
```

Sơ đồ nêu:

- Một **đầu sách** có thể có 0 hoặc nhiều **bản sách**.
- Một **người dùng** có thể có 0 hoặc nhiều **lượt mượn**.
- Một **bản sách** có thể xuất hiện trong nhiều lượt mượn **theo thời gian**.

Sơ đồ **chưa tự thể hiện** ràng buộc “một bản không thể có hai lượt mượn đang mở cùng lúc”; ràng buộc ấy cần ghi rõ và thực thi ở mức thích hợp.

### 3.2. Không suy mô hình chỉ từ tên bảng

Tên `Book` hoặc `Loan` là ký hiệu. Quan trọng hơn là:

- “Book” biểu diễn **tác phẩm**, **ấn bản** hay **đầu sách theo danh mục nội bộ**?
- Một `Copy` là **bản vật lý**, **giấy phép điện tử** hay **một suất sử dụng**?
- Một `Loan` bắt đầu khi **yêu cầu được duyệt** hay khi **bản sách được giao**?

Nếu không thống nhất nghĩa, hai đội có thể xây schema có cùng tên trường nhưng hiểu khác nhau, tạo lỗi tích hợp khó phát hiện.

## 4. Bắt đầu từ câu hỏi và thao tác, không bắt đầu từ cột

Phương pháp đáng tin cậy nhất để chọn thuộc tính là **đi từ nhu cầu sử dụng trở lại dữ liệu cần có**.

Giả sử hệ thống có các yêu cầu:

1. Tìm một đầu sách theo mã hoặc tên.
2. Hiển thị số bản sách hiện có thể cho mượn.
3. Ghi nhận chính xác ai mượn bản nào, khi nào và đến hạn ngày nào.
4. Từ chối một lượt mượn mới nếu bản đang được cho mượn.
5. Hiển thị lịch sử mượn của một người dùng.
6. Xác định các lượt mượn quá hạn chưa kết thúc.
7. Giải thích một thay đổi trạng thái hoặc xử lý khiếu nại.

Ta lập bảng truy vết:

| Câu hỏi hoặc thao tác | Dữ liệu tối thiểu liên quan | Quy tắc cần lưu ý |
| --- | --- | --- |
| Tìm đầu sách | `book_id`, `title`, có thể `search_terms`. | Mã định danh ổn định; tìm tên có thể không duy nhất. |
| Đếm số bản | `Copy.book_id` và điều kiện đủ khả dụng. | Đếm **bản**, không phải số đầu sách. |
| Mượn một bản | `loan_id`, `copy_id`, `user_id`, `borrowed_at`, `due_at`. | Một bản không có hai lượt mượn đang hoạt động cùng lúc. |
| Trả sách | `loan_id`, `ended_at`, có thể lý do kết thúc. | Chỉ kết thúc lượt mượn hợp lệ. |
| Lịch sử theo người | `Loan.user_id` và thời điểm. | Phải phân biệt lượt mượn trước đây và hiện tại. |
| Kiểm tra quá hạn | `due_at`, `ended_at`, thời điểm kiểm tra. | “Quá hạn” là điều kiện phụ thuộc thời gian. |
| Giải quyết tranh chấp | Sự kiện hoặc bản ghi thay đổi cần thiết. | Có thể cần dấu thời gian, người thao tác và lý do. |

Đây là cách kiểm tra mô hình theo **khả năng trả lời**, không chỉ theo vẻ ngoài của bảng dữ liệu.

### 4.1. Từ động từ nghiệp vụ đến mô hình

Trong yêu cầu, các **danh từ** thường gợi ý thực thể hoặc giá trị; các **động từ** gợi ý quan hệ và hành động:

- “Người dùng **mượn** bản sách” → quan hệ có thời gian, có thể cần thực thể `Loan`.
- “Đầu sách **gồm** nhiều bản” → quan hệ một–nhiều.
- “Người dùng **được phép** mượn” → cần điều kiện quyền/trạng thái, không chỉ một cờ bất kỳ.
- “Lượt mượn **đến hạn**” → cần mốc thời gian và quy tắc so sánh.

Đây là **gợi ý khám phá**, không phải quy tắc máy móc “mỗi danh từ thành một bảng”. Chẳng hạn “màu bìa” có thể là một thuộc tính, không cần thành một thực thể nếu không có nghiệp vụ độc lập liên quan đến màu.

### 4.2. Câu hỏi về thời gian thường quyết định thiết kế

Hãy hỏi rõ:

- Cần biết **trạng thái hiện tại** hay **lịch sử trạng thái**?
- Có cần biết **ai thay đổi** và **vào lúc nào**?
- Có cần đọc lại trạng thái tại **một thời điểm trong quá khứ**?
- Nếu có sửa dữ liệu, bản ghi cũ được **ghi đè** hay cần lưu như một sự kiện?

Nếu hệ thống chỉ lưu cờ `is_borrowed=True` trên bản sách, nó có thể biết hiện tại bản đang bị mượn, nhưng không đủ dữ liệu để trả lời ai mượn trước đây, mượn lúc nào hoặc bao nhiêu lần.

## 5. Thực thể, thuộc tính, quan hệ và miền giá trị

### 5.1. Thực thể là đối tượng có danh tính nghiệp vụ

**Thực thể** (*entity*) là đối tượng có thể được nhận diện và theo dõi độc lập qua thời gian theo phạm vi hệ thống.

Ví dụ:

- `Book`: một đầu sách trong danh mục.
- `Copy`: một bản có mã tem riêng.
- `User`: một tài khoản người mượn.
- `Loan`: một lượt mượn cụ thể.

Một lượt mượn của cùng người và cùng bản sách ở hai thời điểm khác nhau là **hai thực thể Loan khác nhau**, không phải một bản ghi bị thay thế.

### 5.2. Thuộc tính là điều ta ghi nhận về thực thể

Thuộc tính có thể là:

- **Định danh:** `copy_id`, `loan_id`.
- **Mô tả:** `title`, `display_name`.
- **Trạng thái:** `physical_condition`, `ended_at`.
- **Thời gian:** `borrowed_at`, `due_at`.
- **Quan hệ tham chiếu:** `book_id` trong `Copy`; `copy_id`, `user_id` trong `Loan`.
- **Dẫn xuất:** `is_overdue` tính từ hạn trả và thời điểm hiện tại.

Không phải thuộc tính nào cũng nên lưu **thành một cột vật lý**. Có những giá trị có thể tính lại từ nguồn có thẩm quyền.

### 5.3. Quan hệ thể hiện liên kết và số lượng

Các quan hệ phổ biến:

| Quan hệ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **1–1** | Mỗi đối tượng phía này gắn tối đa một đối tượng phía kia trong phạm vi đã định. | Một tài khoản gắn một cấu hình tùy chọn, nếu đó là quy tắc hệ thống. |
| **1–nhiều** | Một đối tượng có nhiều đối tượng liên quan. | Một đầu sách có nhiều bản sách. |
| **nhiều–nhiều** | Mỗi phía có thể liên kết với nhiều đối tượng phía còn lại. | Nhiều tác giả viết nhiều đầu sách. |

Với quan hệ nhiều–nhiều giữa `Author` và `Book`, mô hình quan hệ có thể dùng bảng liên kết `BookAuthor(book_id, author_id, role)`. Thuộc tính `role` có ý nghĩa vì vai trò tác giả/biên tập viên **thuộc quan hệ** giữa người và đầu sách, không nhất thiết là thuộc tính cố định của một người.

### 5.4. Miền giá trị và bất biến

Một thuộc tính không chỉ có tên. Nó còn cần:

- Kiểu dữ liệu, chẳng hạn chuỗi, số nguyên hoặc thời điểm.
- Miền hợp lệ, chẳng hạn số lượng không âm.
- Quy tắc thiếu giá trị hoặc không áp dụng.
- Quy tắc duy nhất và tham chiếu.
- Những tương quan với thuộc tính khác.

Ví dụ:

\[
\mathrm{due\_at}\ge\mathrm{borrowed\_at}
\]

và, với một lượt mượn đã kết thúc:

\[
\mathrm{ended\_at}\ge\mathrm{borrowed\_at}.
\]

Đây là **bất biến dữ liệu** theo một chính sách thời gian đã định. Với nghiệp vụ có ngoại lệ (chỉnh sửa sai sót, dữ liệu lịch sử nhập lại), có thể phải nêu quy trình hiệu chỉnh riêng thay vì âm thầm cho phép mọi giá trị.

## 6. Chọn những thuộc tính nào: phép thử về sự cần thiết

Với mỗi thuộc tính đề xuất, hãy trả lời:

1. **Câu hỏi nào cần giá trị này?** Có chức năng, báo cáo, kiểm tra hay nghĩa vụ lưu giữ cụ thể không?
2. **Ai tạo và chịu trách nhiệm về giá trị?** Có một nguồn dữ liệu có thẩm quyền không?
3. **Độ chính xác cần thiết là bao nhiêu?** Chỉ cần ngày hay phải có thời điểm UTC? Số tiền có đơn vị nào?
4. **Bao giờ nó thay đổi?** Nếu thay đổi, có cần lịch sử hay thông báo đồng bộ không?
5. **Có thể dẫn xuất đáng tin cậy không?** Nếu có, tính lại hay lưu cache với chính sách làm mới nào?
6. **Nếu thiếu, có nghĩa gì?** Không biết, chưa xảy ra, không áp dụng hay lỗi nhập liệu?
7. **Có rủi ro quyền riêng tư hay bảo mật không?** Có thật sự cần lưu giá trị nhạy cảm?
8. **Có đang gộp hai khái niệm khác nhau vào một trường?** Ví dụ `status` có đang trộn cả hư hỏng và đang mượn không?

### 6.1. Bảng phân loại thuộc tính đề xuất

| Thuộc tính đề xuất | Có nên lưu? | Lý do và điều kiện |
| --- | --- | --- |
| `Copy.copy_id` | **Có** | Nhận diện một bản sách cụ thể. |
| `Copy.book_id` | **Có** | Liên kết bản sách với đầu sách. |
| `Book.title` | **Có** | Hiển thị/tìm kiếm danh mục. |
| `Loan.borrowed_at` | **Có** | Lịch sử, xác định thời điểm mượn. |
| `Loan.due_at` | **Có** | Kiểm tra thời hạn trả theo cam kết của từng lượt. |
| `Loan.ended_at` | **Có, tùy chọn theo trạng thái** | Chưa có khi lượt mượn còn mở; có khi kết thúc. |
| `Loan.is_overdue` | **Thường không lưu cố định** | Phụ thuộc `due_at`, `ended_at` và thời điểm hiện tại; dễ lỗi thời. |
| `Book.available_count` | **Cân nhắc** | Có thể đếm từ bản sách và lượt mượn; nếu cache cần đồng bộ. |
| `User.home_address` | **Không mặc định** | Chỉ thu thập nếu có chức năng/ nghĩa vụ rõ ràng, ví dụ giao sách tận nhà. |
| `User.favorite_color` | **Không mặc định** | Không cần cho nghiệp vụ mượn/trả thông thường. |
| `Loan.operator_id` | **Tùy nhu cầu truy vết** | Hữu ích nếu cần xác định nhân viên thực hiện thao tác. |

**Không có danh sách cột cố định áp dụng cho mọi thư viện.** Chẳng hạn thư viện chỉ cho đọc tại chỗ có thể không cần `due_at`; thư viện giao sách có thể cần địa chỉ giao hàng nhưng không cần lưu địa chỉ lâu dài sau khi hết mục đích theo chính sách.

### 6.2. Nguyên tắc đủ dùng, không phải càng ít càng tốt

**Thiếu thuộc tính** gây mất khả năng trả lời đúng: không lưu mã bản sách thì có thể không biết chính xác bản nào đã cho mượn.

**Thừa thuộc tính** tăng rủi ro: nhiều bản sao của cùng một trạng thái phải đồng bộ; dữ liệu nhạy cảm không dùng tới vẫn tạo nghĩa vụ bảo vệ.

Mục tiêu là **đủ cho những câu hỏi, ràng buộc và yêu cầu vận hành đã được chấp nhận**, không phải tối thiểu hóa số cột bằng mọi giá.

## 7. Danh tính, khóa và thuộc tính mô tả

### 7.1. Tên hiển thị thường không phải khóa tốt

Hai người có thể cùng tên. Hai đầu sách có thể cùng nhan đề. Một người dùng có thể đổi tên hiển thị. Nếu chọn `display_name` hoặc `title` làm định danh, hệ thống dễ gộp sai hai thực thể hoặc gặp khó khăn khi đổi tên.

Một khóa định danh tốt thường cần:

- **Duy nhất** trong phạm vi đã định.
- **Ổn định** qua những thay đổi mô tả thông thường.
- Có quy tắc phát sinh, kiểm tra và tái sử dụng rõ ràng.
- Không làm rò rỉ thông tin không cần thiết nếu xuất ra bên ngoài.

Ví dụ, `user_id="U-007"` là định danh tài khoản; `display_name="Minh"` là thuộc tính hiển thị.

### 7.2. Khóa tự nhiên và khóa thay thế

**Khóa tự nhiên** (*natural key*) đến từ dữ liệu nghiệp vụ, ví dụ mã sách do tổ chức cấp. **Khóa thay thế** (*surrogate key*) là giá trị tạo riêng để nhận diện bản ghi, ví dụ UUID hoặc số nguyên định danh nội bộ.

| Lựa chọn | Lợi ích | Điều cần lưu ý |
| --- | --- | --- |
| Khóa tự nhiên | Gần với quy tắc nhận diện nghiệp vụ. | Có thể đổi, không chắc duy nhất hoặc có định dạng đặc biệt. |
| Khóa thay thế | Tách danh tính nội bộ khỏi mô tả/khóa nghiệp vụ thay đổi. | Vẫn phải kiểm tra tính duy nhất của khóa nghiệp vụ nếu cần. |
| Khóa ghép | Tổ hợp nhiều thuộc tính xác định duy nhất quan hệ. | Các thành phần phải thực sự đủ và ổn định theo phạm vi. |

Ví dụ `BookAuthor(book_id,author_id)` có thể dùng cặp làm khóa ghép nếu mỗi cặp chỉ được xuất hiện một lần. Nếu cùng tác giả có thể đóng **nhiều vai trò** trong một đầu sách, cần cân nhắc khóa có gồm `role` hay thiết kế một thực thể quan hệ có ID riêng.

### 7.3. Mã định danh có số 0 ở đầu

Mã `"000127"` khác về **biểu diễn định danh** với `"127"` nếu hệ thống quy định phải giữ đủ sáu ký tự hoặc hai chuỗi là hai khóa khác nhau. Chuyển sang số nguyên 127 có thể vô tình làm mất ý nghĩa.

Do đó, mã sách, mã bưu chính, số điện thoại hoặc các ID có định dạng thường nên được cân nhắc là **chuỗi**, không tự động chọn kiểu số chỉ vì toàn chữ số.

Đừng dùng số điện thoại làm khóa chính của người dùng nếu họ có thể đổi số hoặc nhiều người có thể chia sẻ một số trong phạm vi nghiệp vụ.

### 7.4. Danh tính không phải quyền truy cập

Biết `user_id` không đồng nghĩa người gọi được phép truy cập toàn bộ thông tin của người đó. Trong API, hệ thống phải xác thực người gọi và kiểm tra quyền trên từng đối tượng theo chính sách thích hợp.

Khóa định danh có thể được tiết lộ trong URL hoặc nhật ký; bản thân việc khóa khó đoán **không thay thế** cơ chế phân quyền.

## 8. Đơn vị, kiểu dữ liệu và miền hợp lệ

Một mô hình dễ sai khi chỉ chọn loại dữ liệu “`int` hay `string`” mà không định nghĩa **đơn vị và ngữ nghĩa**.

### 8.1. Cùng là số nhưng không cùng ý nghĩa

Xét ba trường:

- `available_copies = 3`: số bản có thể cho mượn, là số nguyên không âm.
- `late_fee = 30000`: số tiền phạt theo một đơn vị tiền đã định.
- `duration = 3`: ba ngày, ba giờ hay ba giây?

Các trường đều có thể lưu dạng số nguyên nhưng **không thể thay thế nhau**.

Một hợp đồng dữ liệu nên ghi:

| Thuộc tính | Kiểu gợi ý | Đơn vị / miền | Quy tắc |
| --- | --- | --- | --- |
| `copy_count` | Integer | Số bản, \(\ge0\) | Không âm. |
| `fine_amount_minor` | Integer hoặc decimal | Đơn vị tiền nhỏ nhất | Có mã tiền tệ và quy tắc làm tròn. |
| `loan_period_days` | Integer | Ngày theo chính sách | Thời hạn tối thiểu/tối đa cần được nêu. |
| `due_at` | Timestamp có quy tắc múi giờ | Thời điểm | Không so với chuỗi hiển thị tùy định dạng. |
| `isbn` | String | Mã sách theo chuẩn áp dụng | Không dùng làm ID duy nhất của bản vật lý. |
| `language_code` | String/enum hoặc bảng tham chiếu | Mã ngôn ngữ | Có quy tắc hợp lệ và phiên bản danh mục. |

### 8.2. Số thực và tiền

Số dấu phẩy động nhị phân không biểu diễn chính xác mọi phân số thập phân. Với tiền, việc dùng kiểu số nguyên ở **đơn vị nhỏ nhất** hoặc kiểu thập phân phù hợp thường giúp quản lý phép cộng/trừ và chính sách làm tròn rõ hơn.

Ví dụ, nếu quy ước 1 đơn vị tiền = 100 đơn vị nhỏ nhất:

```text
Giá hiển thị: 12.50
Giá lưu:      1250 (đơn vị nhỏ nhất)
```

Không được mặc định mọi đơn vị tiền tệ có cùng số chữ số thập phân. Quy tắc phải xuất phát từ nghiệp vụ và đơn vị được sử dụng.

### 8.3. Thời điểm và ngày lịch

Phân biệt:

- **Ngày lịch** `2026-12-13`.
- **Thời điểm** `2026-12-13T09:00:00Z`.
- **Thời lượng** “14 ngày”.
- **Giờ địa phương** “09:00 tại một múi giờ đã định”.

Một thời điểm UTC có thể đổi sang nhiều giờ địa phương; một **ngày hạn trả** theo giờ đóng cửa thư viện lại cần chính sách riêng về múi giờ và lịch làm việc.

Không nên lưu một chuỗi `"13/12/26"` rồi để mọi dịch vụ tự đoán định dạng. Với dữ liệu đi qua mạng, hãy thống nhất định dạng, quy tắc múi giờ và độ chính xác.

### 8.4. Kiểu liệt kê và vòng đời thay đổi

Một thuộc tính `physical_condition` có thể nhận `GOOD`, `DAMAGED`, `LOST`. Nên mô tả rõ mỗi giá trị có nghĩa gì và những chuyển trạng thái nào hợp lệ.

Về sau, nếu thêm `UNDER_REPAIR`, các dịch vụ cũ cần biết nên xử lý giá trị mới ra sao. Enum không tự giải quyết vấn đề **tương thích phiên bản**.

## 9. Giá trị thiếu: phân biệt “chưa biết”, “không có” và “không áp dụng”

Một trong những lỗi dữ liệu phổ biến nhất là dùng cùng một giá trị để biểu diễn nhiều tình huống khác nhau.

Ví dụ:

- `ended_at = NULL` có thể có nghĩa lượt mượn **chưa kết thúc**.
- `phone_number = NULL` có thể có nghĩa **chưa được cung cấp**.
- `middle_name = NULL` có thể có nghĩa **không có tên đệm** hoặc **không biết**.
- `available_copies = 0` là **đã biết chắc có không bản khả dụng**, khác với chưa thu thập số lượng.

### 9.1. Ba tình trạng cần phân biệt

| Tình trạng | Diễn giải | Ví dụ |
| --- | --- | --- |
| **Giá trị hiện diện** | Giá trị được biết và hợp lệ. | `available_copies = 0`. |
| **Chưa biết/chưa ghi nhận** | Thuộc tính có ý nghĩa nhưng chưa có dữ liệu. | Chưa đo được độ ẩm kho. |
| **Không áp dụng** | Thuộc tính không có ý nghĩa với đối tượng này. | Ngày giao hàng cho hình thức nhận tại quầy. |

Một số mô hình tách rõ bằng `status`, kiểu tổng hợp (*sum type*) hoặc đối tượng chứa lý do vắng mặt. Chỉ thêm nhiều cột nullable không tự làm rõ ý nghĩa các trạng thái.

### 9.2. NULL không phải số 0 hay chuỗi rỗng

Trong SQL, `NULL` đại diện cho giá trị thiếu/không biết theo ngữ nghĩa dữ liệu đã định. Nhiều phép so sánh với NULL cho kết quả **UNKNOWN**, không phải TRUE hay FALSE:

```sql
-- Không nên dùng:
WHERE ended_at = NULL

-- Kiểm tra thiếu giá trị trong SQL:
WHERE ended_at IS NULL
```

Một bảng có `fine_amount = NULL` không có nghĩa phí bằng 0, trừ khi mô hình **quy định rõ** phép diễn giải ấy và mọi thành phần đều dùng nhất quán.

### 9.3. Bắt buộc và tùy chọn theo trạng thái

Thuộc tính `ended_at` có thể tùy chọn về mặt lưu trữ nhưng **bắt buộc** khi một lượt mượn được đánh dấu kết thúc. Nếu có trường `state` và `ended_at`, phải có quy tắc tương thích:

```text
state = OPEN     => ended_at không có
state = CLOSED   => ended_at phải có
```

Ngược lại, ta có thể **không lưu `state`** nếu định nghĩa mọi lượt chưa có `ended_at` là đang mở. Quyết định tùy thuộc các loại kết thúc khác (đã trả, mất sách, hủy, chuyển quyền) và quy trình nghiệp vụ.

## 10. Thuộc tính lưu trực tiếp, thuộc tính dẫn xuất và dữ liệu lịch sử

### 10.1. Thuộc tính dẫn xuất

Giả sử một lượt mượn còn mở khi `ended_at IS NULL` và được coi là quá hạn khi thời điểm hiện tại đã vượt `due_at`. Khi đó:

\[
\mathrm{overdue}(loan,now)
= (\mathrm{ended\_at}=\text{missing})
\land(now>\mathrm{due\_at}).
\]

Theo chính sách này, `is_overdue` là **thuộc tính dẫn xuất** từ các giá trị đã lưu và một tham số thời gian.

Nếu lưu cố định `is_overdue=False` và quên cập nhật sau ngày hạn, dữ liệu sẽ mâu thuẫn. Vì vậy tính khi đọc thường là cách khởi đầu rõ ràng, đặc biệt nếu số lượng dữ liệu còn phù hợp.

### 10.2. Khi nào lưu giá trị tổng hợp?

Giả sử có một triệu bản sách và hàng nghìn yêu cầu liên tục hỏi “còn bao nhiêu bản khả dụng?”. Tính lại bằng cách đếm mọi bản và mọi lượt mượn có thể tốn tài nguyên.

Ta có thể giữ `available_count` như một **dữ liệu tổng hợp** hoặc cache, nhưng phải ghi rõ:

- Giá trị này được tính từ những dữ liệu nguồn nào?
- Sự kiện nào làm tăng hoặc giảm?
- Ai được phép thay đổi?
- Có bảo đảm nhất quán ngay tức thời hay chấp nhận trễ?
- Nếu sai lệch, cách đối soát và khôi phục là gì?

Thêm thuộc tính tổng hợp có thể là **tối ưu truy vấn**, không phải nguồn sự thật mới độc lập. Nếu lưu cả trạng thái từng bản và bộ đếm, cần cơ chế đảm bảo chúng nhất quán.

### 10.3. Trạng thái hiện tại khác lịch sử

Giả sử hệ thống chỉ lưu:

```text
Copy CP-018:
    current_holder = U-007
```

Khi sách được trả, trường này bị xóa. Nếu trước đó không lưu lịch sử, ta mất thông tin ai đã mượn và khi nào.

Nếu yêu cầu truy vết, hãy biểu diễn từng **lượt mượn** như một bản ghi có danh tính riêng. Một bản có nhiều lượt mượn nối tiếp:

```text
CP-018
  ├─ Loan LN-101: U-002, đã kết thúc
  ├─ Loan LN-104: U-005, đã kết thúc
  └─ Loan LN-110: U-007, đang mở
```

Mô hình này trả lời được câu hỏi lịch sử, tính tổng số lần mượn và truy ngược một sự kiện. Nhưng vẫn cần chính sách lưu giữ: lịch sử không có nghĩa phải giữ vô hạn mọi dữ liệu cá nhân.

### 10.4. Thời gian hiệu lực và thời gian ghi nhận

Trong hệ thống có dữ liệu được sửa hoặc nhập lại, có thể cần phân biệt:

- **Thời gian hiệu lực** (*valid time*): khi sự thật nghiệp vụ có hiệu lực.
- **Thời gian ghi nhận** (*transaction time*): khi hệ thống ghi hoặc biết về sự thật ấy.

Ví dụ, nhân viên hôm nay nhập bổ sung rằng sách thực tế được trả từ hôm qua. Nếu chỉ giữ một dấu thời gian, sẽ khó phân biệt **thời điểm nghiệp vụ xảy ra** với **thời điểm hệ thống biết được**.

Mô hình có hai chiều thời gian hữu ích cho kiểm toán và truy xuất lịch sử, nhưng chỉ nên bổ sung khi có yêu cầu thực sự; nó làm tăng đáng kể độ phức tạp của truy vấn và hiệu chỉnh.

## 11. Chuyển từ mô hình khái niệm sang schema quan hệ

Giả sử thư viện chọn **cơ sở dữ liệu quan hệ** để quản lý các bản sách vật lý. Ta cần chuyển các thực thể và bất biến thành bảng, cột, khóa và những ràng buộc có thể thực thi.

### 11.1. Schema minh họa

Ví dụ sau dùng **cú pháp theo PostgreSQL**. `TIMESTAMPTZ` và chỉ mục duy nhất có điều kiện `WHERE ...` không có cú pháp giống nhau ở mọi hệ quản trị; đây là mô hình minh họa, không phải chỉ thị chạy trên cơ sở dữ liệu đang có.

```sql
CREATE TABLE books (
    book_id VARCHAR(32) PRIMARY KEY,
    title TEXT NOT NULL,
    edition_label TEXT,
    CHECK (char_length(trim(title)) > 0)
);

CREATE TABLE users (
    user_id VARCHAR(32) PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE copies (
    copy_id VARCHAR(32) PRIMARY KEY,
    book_id VARCHAR(32) NOT NULL REFERENCES books(book_id),
    physical_condition VARCHAR(16) NOT NULL DEFAULT 'GOOD',
    is_retired BOOLEAN NOT NULL DEFAULT FALSE,
    CHECK (physical_condition IN ('GOOD', 'DAMAGED', 'LOST'))
);

CREATE TABLE loans (
    loan_id VARCHAR(32) PRIMARY KEY,
    copy_id VARCHAR(32) NOT NULL REFERENCES copies(copy_id),
    user_id VARCHAR(32) NOT NULL REFERENCES users(user_id),
    borrowed_at TIMESTAMPTZ NOT NULL,
    due_at TIMESTAMPTZ NOT NULL,
    ended_at TIMESTAMPTZ,
    CHECK (due_at > borrowed_at),
    CHECK (ended_at IS NULL OR ended_at >= borrowed_at)
);

-- PostgreSQL: tối đa một lượt mượn chưa kết thúc cho mỗi bản sách.
CREATE UNIQUE INDEX one_open_loan_per_copy
ON loans(copy_id)
WHERE ended_at IS NULL;
```

Schema nêu rõ một số quy tắc:

- Mỗi `books.book_id` và `copies.copy_id` là một định danh duy nhất.
- Mỗi bản sách tham chiếu một đầu sách hiện có; mỗi lượt mượn tham chiếu một bản và một người dùng hiện có.
- Hạn trả phải sau thời điểm mượn.
- Lượt mượn đã kết thúc phải có thời điểm kết thúc không trước thời điểm mượn.
- Không thể có hai bản ghi `Loan` **đồng thời đang mở** cho cùng một `Copy` theo quy ước `ended_at IS NULL`.

**Quan trọng:** đây là mô hình **lượt mượn đã được chấp nhận và bắt đầu**. Một **yêu cầu xin mượn đang chờ duyệt**, một **đặt trước** hoặc một **đơn bị hủy** nên có mô hình riêng hoặc vòng đời được thiết kế rõ. Nếu nhét mọi yêu cầu vào `Loan` rồi coi mọi `ended_at IS NULL` đều là lượt mượn đang hoạt động, dữ liệu sẽ sai ngữ nghĩa.

### 11.2. Ràng buộc cột chưa đủ cho mọi bất biến nghiệp vụ

Chỉ mục `one_open_loan_per_copy` ngăn hai lượt mượn mở của cùng bản. Nhưng nó **chưa bảo đảm**:

- Bản sách đang có trạng thái vật lý phù hợp để cho mượn.
- Bản không bị đánh dấu ngừng khai thác.
- Người dùng còn quyền mượn và chưa vượt hạn mức.
- Giao dịch tạo phiếu và cập nhật các trạng thái liên quan là một đơn vị nhất quán.

Các điều kiện này có thể cần kiểm tra nhiều bảng, dữ liệu bên ngoài hoặc quy tắc theo thời gian; phải được thực thi trong một luồng giao dịch có khả năng chống tranh chấp thích hợp.

Đây là nguyên tắc quan trọng: **một trường hay một ràng buộc chỉ biểu diễn một phần của đặc tả, không thay thế toàn bộ logic nghiệp vụ.**

### 11.3. Tính số bản có thể cho mượn

Trong mô hình ví dụ, một bản được coi là khả dụng nếu:

1. Không bị ngừng khai thác.
2. Tình trạng vật lý là `GOOD`.
3. Không có lượt mượn đang mở.

Ta có thể biểu diễn truy vấn:

```sql
SELECT c.book_id, COUNT(*) AS available_copies
FROM copies AS c
WHERE c.is_retired = FALSE
  AND c.physical_condition = 'GOOD'
  AND NOT EXISTS (
      SELECT 1
      FROM loans AS l
      WHERE l.copy_id = c.copy_id
        AND l.ended_at IS NULL
  )
GROUP BY c.book_id;
```

Truy vấn chỉ trả những đầu sách có **ít nhất một bản khả dụng**; để hiển thị cả đầu sách có 0 bản, có thể bắt đầu từ bảng `books` rồi dùng phép nối trái và quy tắc đếm thích hợp.

Ví dụ này cho thấy một chỉ số `available_count` **không nhất thiết phải là thuộc tính lưu sẵn**. Nó có thể là câu trả lời từ quan hệ giữa thực thể, trạng thái vật lý và lịch sử mượn.

### 11.4. Cùng một bản bị mượn đồng thời

Giả sử hai yêu cầu cùng thấy bản `CP-018` đang rảnh. Nếu cả hai cùng tạo phiếu dựa trên kiểm tra trạng thái không được đồng bộ, hệ thống có thể vi phạm quy tắc “tối đa một lượt mượn mở”.

Chỉ mục duy nhất có điều kiện trong ví dụ PostgreSQL là **một lớp bảo vệ ở cơ sở dữ liệu**: hai bản ghi mở trùng `copy_id` không thể cùng được chấp nhận trong trạng thái cuối hợp lệ. Nhưng một giao dịch đầy đủ còn phải xử lý điều kiện sách hư hỏng, quyền mượn, thông báo thất bại và những thay đổi liên quan khác.

Lý do thiết kế cần nêu **bất biến ở mức mô hình** trước khi chọn mã nguồn là để hệ thống vẫn biết điều gì phải đúng khi có đồng thời, thử lại qua mạng hay nhiều dịch vụ thao tác.

## 12. Mô hình trong chương trình: kiểu và ràng buộc

Schema cơ sở dữ liệu không phải nơi duy nhất cần mô hình. Trong bộ nhớ, các kiểu cấu trúc giúp chương trình đọc hiểu và thao tác dữ liệu chính xác.

### 12.1. Ví dụ Python dùng kiểu có cấu trúc

```python
from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class TinhTrang(Enum):
    GOOD = "GOOD"
    DAMAGED = "DAMAGED"
    LOST = "LOST"


@dataclass(frozen=True)
class DauSach:
    book_id: str
    title: str

    def __post_init__(self) -> None:
        if not self.book_id or not self.title.strip():
            raise ValueError("Mã và tên đầu sách không được rỗng")


@dataclass(frozen=True)
class BanSach:
    copy_id: str
    book_id: str
    physical_condition: TinhTrang
    is_retired: bool = False


@dataclass(frozen=True)
class LuotMuon:
    loan_id: str
    copy_id: str
    user_id: str
    borrowed_at: datetime
    due_at: datetime
    ended_at: datetime | None = None

    def __post_init__(self) -> None:
        times = [self.borrowed_at, self.due_at]
        if self.ended_at is not None:
            times.append(self.ended_at)

        if any(t.utcoffset() is None for t in times):
            raise ValueError("Cần các thời điểm có múi giờ")
        if self.due_at <= self.borrowed_at:
            raise ValueError("Hạn trả phải sau thời điểm mượn")
        if self.ended_at is not None and self.ended_at < self.borrowed_at:
            raise ValueError("Không thể kết thúc trước khi bắt đầu")


def dang_qua_han(loan: LuotMuon, now: datetime) -> bool:
    if now.utcoffset() is None:
        raise ValueError("now phải có múi giờ")
    return loan.ended_at is None and now > loan.due_at
```

Trong ví dụ này:

- `DauSach` chỉ chứa thông tin của đầu sách, không trộn với lượt mượn.
- `BanSach` giữ định danh bản và thuộc tính vật lý.
- `LuotMuon` lưu quan hệ có thời gian giữa bản sách và người dùng.
- `dang_qua_han` là **hàm tính**, không phải cột bắt buộc phải lưu.

**Giới hạn:** `dataclass` và khai báo kiểu của Python **không tự kiểm tra đầy đủ kiểu dữ liệu tại thời điểm chạy**. Hàm `__post_init__` trên mới kiểm tra một số bất biến; dữ liệu nhập từ mạng còn cần xác thực kiểu, độ dài, định danh tham chiếu, quyền và quy tắc khác trước khi đi vào logic nghiệp vụ.

### 12.2. Vì sao kiểu riêng có ích?

Nếu một hàm nhận ba chuỗi `str` tên là `book_id`, `copy_id` và `user_id`, trình biên dịch hoặc bộ kiểm tra kiểu có thể không tự phát hiện khi lập trình viên truyền nhầm thứ tự.

Trong hệ thống lớn, có thể tạo **kiểu giá trị riêng** (*value object*), ví dụ `BookId`, `CopyId` và `UserId`, hoặc dùng hệ thống kiểu hỗ trợ phân biệt những loại ID. Điều này giảm lỗi hoán đổi định danh.

Không cần tạo lớp cho mọi chuỗi. Nên cân nhắc khi kiểu có **quy tắc bất biến riêng**, xuất hiện rộng rãi và rất dễ bị dùng nhầm.

### 12.3. Bất biến nào đặt ở đâu?

Một số kiểm tra có thể xuất hiện ở nhiều tầng để bảo vệ người dùng và dữ liệu:

| Tầng | Ví dụ kiểm tra | Vai trò |
| --- | --- | --- |
| **Giao diện/API** | Trường bắt buộc, độ dài, định dạng ngày. | Phản hồi lỗi sớm, dễ hiểu. |
| **Mô hình nghiệp vụ** | Hạn trả sau khi mượn, trạng thái hợp lệ. | Bảo vệ ý nghĩa và thao tác trong ứng dụng. |
| **Cơ sở dữ liệu** | Khóa duy nhất, khóa ngoại, `CHECK`, ràng buộc đồng thời. | Giữ tính toàn vẹn tại nguồn lưu trữ. |
| **Quy trình vận hành** | Quyền truy cập, đối soát, khôi phục dữ liệu. | Giảm lỗi vượt phạm vi một hàm hoặc một bảng. |

Kiểm tra trùng ở nhiều tầng không nhất thiết là thừa: chúng phục vụ mục đích khác nhau. Nhưng điều kiện phải được định nghĩa thống nhất để không xảy ra tình trạng API chấp nhận dữ liệu mà cơ sở dữ liệu luôn từ chối.

## 13. Chuẩn hóa: giữ một sự thật ở nơi thích hợp

Một bảng “thuận tiện” có thể chứa quá nhiều thông tin:

```text
loan_id | copy_id | book_title | user_name | due_at | ended_at
LN-001  | CP-018  | Thuật toán  | Minh      | ...    | ...
LN-002  | CP-018  | Thuật toán  | Hương     | ...    | ...
LN-003  | CP-019  | Thuật toán  | Minh      | ...    | ...
```

Ở đây, `book_title` được chép vào từng lượt mượn, `user_name` cũng vậy. Nếu cập nhật tên sách trong danh mục, các dòng lịch sử có thể bị lệch nếu chỉ sửa một phần.

### 13.1. Những bất thường khi lưu trùng

- **Bất thường cập nhật:** một đầu sách được đổi tên nhưng nhiều dòng khác vẫn giữ tên cũ.
- **Bất thường thêm:** muốn đăng ký một đầu sách mới nhưng chưa có lượt mượn nên không có nơi thích hợp để ghi.
- **Bất thường xóa:** xóa lượt mượn cuối cùng vô tình làm mất luôn thông tin đầu sách.

**Chuẩn hóa dữ liệu** (*normalization*) là cách tổ chức các quan hệ theo phụ thuộc giữa thuộc tính, giảm các dư thừa và những bất thường không mong muốn.

### 13.2. Phụ thuộc hàm và nguồn sự thật

Một **phụ thuộc hàm** \(X\to Y\) nói rằng nếu hai bản ghi có cùng giá trị \(X\), chúng phải có cùng giá trị \(Y\) trong quan hệ đang xét.

Ví dụ, với định nghĩa `book_id` là mã duy nhất cho một đầu sách và mỗi đầu sách có một nhan đề hiện tại:

\[
\mathrm{book\_id}\to\mathrm{title}.
\]

Với một bản sách:

\[
\mathrm{copy\_id}\to\mathrm{book\_id}.
\]

Các quan hệ như vậy gợi ý tách:

```text
Book(book_id, title)
Copy(copy_id, book_id, physical_condition, is_retired)
User(user_id, display_name)
Loan(loan_id, copy_id, user_id, borrowed_at, due_at, ended_at)
```

Khi cần tên sách của một lượt mượn, ta đi qua `Loan → Copy → Book`. Mô hình giữ `title` ở nơi có quan hệ phụ thuộc trực tiếp với `book_id`.

### 13.3. Các dạng chuẩn ở mức nhập môn

| Dạng chuẩn | Trực giác thiết kế | Lưu ý |
| --- | --- | --- |
| **1NF** | Các cột được tổ chức thành giá trị theo miền xác định của quan hệ, không dùng những nhóm lặp “book1, book2, book3” tùy số lượng. | Khái niệm giá trị nguyên tử phụ thuộc miền và mô hình quan hệ sử dụng. |
| **2NF** | Khi có khóa ứng viên ghép, thuộc tính không khóa không được phụ thuộc vào **một phần thực sự** của một khóa ứng viên. | Đặc biệt hữu ích với bảng khóa ghép. |
| **3NF** | Giảm phụ thuộc bắc cầu không thích hợp giữa thuộc tính không khóa, theo định nghĩa phụ thuộc hàm. | Không chỉ đơn giản là “tách hết mọi bảng”; còn phải bảo toàn phụ thuộc và khả năng nối. |

Ví dụ, bảng `Enrollment(student_id, course_id, student_name, grade)` có khóa ghép `(student_id,course_id)` nếu một học viên chỉ có một bản ghi cho mỗi khóa học. `student_name` phụ thuộc vào `student_id`, không phải toàn bộ cặp, nên nếu dùng bảng này làm nguồn lưu tên, sẽ gây lặp dữ liệu; ta nên có một quan hệ `Student(student_id, student_name)` riêng.

Không nên học thuộc dạng chuẩn chỉ bằng mẹo mà bỏ qua **định nghĩa khóa và phụ thuộc**. Hai hệ thống khác nhau có thể có các quy tắc danh tính khác nhau.

### 13.4. Khi nào phi chuẩn hóa có chủ đích?

Một màn hình danh mục phải tải nhanh có thể lưu **tổng số bản khả dụng** đã tính sẵn; một bản in hóa đơn có thể lưu **tên và giá tại thời điểm giao dịch** để giữ lịch sử dù tên/giá hiện tại thay đổi.

Đây là hai trường hợp khác:

- **Cache/dữ liệu tổng hợp:** có nguồn để tính lại; cần quy tắc đồng bộ.
- **Ảnh chụp lịch sử tại thời điểm nghiệp vụ:** giá trị gắn với **sự kiện cụ thể**, không phải bản sao sai của giá trị hiện tại.

Phi chuẩn hóa không đồng nghĩa thiết kế sai. Nó cần **lý do truy vấn/lịch sử rõ ràng**, chính sách cập nhật hoặc bảo toàn thời điểm, và kiểm thử nhất quán.

## 14. Chọn mô hình lưu trữ theo hình dạng truy vấn

Sau khi hiểu thực thể và quan hệ, ta mới cân nhắc cách lưu và truy xuất. Một vài mô hình phổ biến:

| Kiểu mô hình / lưu trữ | Cách tổ chức điển hình | Phù hợp khi | Đánh đổi cần xét |
| --- | --- | --- | --- |
| **Quan hệ** (*relational*) | Bảng, hàng, khóa, ràng buộc, phép nối. | Dữ liệu có quan hệ và cần toàn vẹn mạnh. | Phải thiết kế schema và truy vấn nối thích hợp. |
| **Tài liệu** (*document*) | Các đối tượng JSON hoặc tương đương. | Đối tượng có cấu trúc lồng và thường được đọc theo một khối. | Tham chiếu chéo, trùng dữ liệu và cập nhật nhiều tài liệu cần được quản lý. |
| **Khóa–giá trị** (*key–value*) | Mỗi khóa ánh xạ một giá trị. | Tra cứu chính xác hoặc cache theo khóa. | Không tự hỗ trợ truy vấn quan hệ phức tạp nếu thiếu cơ chế khác. |
| **Đồ thị** (*graph*) | Nút, cạnh, thuộc tính. | Truy vấn liên kết nhiều bước, đường đi, quan hệ. | Cần chọn cách lưu và thuật toán đồ thị phù hợp. |
| **Dữ liệu cột/phân tích** (*column-oriented/analytical*) | Tổ chức dữ liệu tối ưu cho đọc tập lớn theo cột. | Tổng hợp, thống kê, phân tích khối lượng lớn. | Có thể khác hệ giao dịch về mô hình cập nhật và độ trễ. |

Đây là **phân loại theo cách dùng phổ biến**, không phải ranh giới cứng. Nhiều hệ quản trị hiện đại hỗ trợ JSON, chỉ mục, giao dịch hoặc truy vấn đồ thị ở các mức khác nhau. Không nên kết luận “dùng NoSQL thì không có giao dịch” hoặc “dùng SQL thì mọi truy vấn đều chậm”.

### 14.1. Một đối tượng có lồng danh sách: nhúng hay tham chiếu?

Ví dụ một tài liệu đầu sách có thể chứa trực tiếp nhiều bản sách:

```json
{
  "book_id": "BK-127",
  "title": "Nhập môn thuật toán",
  "copies": [
    {"copy_id": "CP-018", "condition": "GOOD"},
    {"copy_id": "CP-019", "condition": "DAMAGED"}
  ]
}
```

Đọc thông tin đầu sách cùng các bản của nó có thể rất tiện. Nhưng khi từng `Copy` được cập nhật độc lập hoặc cần giữ lịch sử mượn với nhiều tài liệu tham chiếu, việc **nhúng tất cả quan hệ** có thể làm tài liệu phình to và tăng rủi ro cập nhật phức tạp.

Thường nên cân nhắc **nhúng** khi dữ liệu con có vòng đời gắn chặt với cha, quy mô bị giới hạn và thường được đọc cùng nhau. Cân nhắc **tham chiếu** khi dữ liệu con có danh tính riêng, được truy vấn độc lập, số lượng lớn hoặc được nhiều đối tượng cùng dùng.

### 14.2. Mô hình đồ thị cho quan hệ nhiều bước

Nếu câu hỏi là “những đầu sách liên quan tới tác giả cùng viết với tác giả này trong tối đa ba bậc quan hệ?”, mô hình dạng đồ thị có thể tự nhiên:

```mermaid
flowchart LR
    A1["Tác giả A"] --> B1["Sách X"]
    A2["Tác giả B"] --> B1
    A2 --> B2["Sách Y"]
    A3["Tác giả C"] --> B2
```

Các nút là tác giả hoặc đầu sách; cạnh là quan hệ “tham gia viết”. Thuật toán BFS/DFS có thể duyệt liên kết. Tuy nhiên, dữ liệu quan hệ cũng có thể biểu diễn những cạnh này qua bảng nối; cần đánh giá **mẫu truy vấn và năng lực hệ thống**, không chọn công nghệ chỉ vì biểu đồ trông giống đồ thị.

## 15. Biểu diễn ảnh hưởng trực tiếp đến thuật toán

Một tập dữ liệu có thể hỗ trợ các thao tác với chi phí rất khác nhau tùy cấu trúc:

| Cấu trúc | Truy cập/tra cứu thường gặp | Hạn chế |
| --- | --- | --- |
| Mảng chưa sắp xếp | Quét tìm khóa \(O(n)\) trong trường hợp xấu nhất. | Không có thứ tự để loại nửa dữ liệu. |
| Mảng đã sắp xếp | Tìm nhị phân \(O(\log n)\) nếu truy cập theo chỉ số \(O(1)\). | Chèn/xóa thường phải dời phần tử \(O(n)\). |
| Bảng băm | Tra cứu chính xác theo khóa \(O(1)\) kỳ vọng. | Không cung cấp thứ tự khóa một cách tự nhiên để tìm theo khoảng. |
| Cây tìm kiếm cân bằng | Tìm/chèn/xóa theo khóa \(O(\log n)\) với mô hình phù hợp. | Có chi phí nút, con trỏ và tái cân bằng. |
| Danh sách kề đồ thị | Duyệt quan hệ tới các nút kề trong \(O(V+E)\) cho BFS/DFS. | Kiểm tra cạnh bất kỳ có thể không \(O(1)\). |

Các bậc chi phí trên phụ thuộc giả định về bộ nhớ, so sánh khóa và cấu trúc dữ liệu; Big O không phản ánh toàn bộ hằng số, độ trễ truy cập mạng hoặc ổ lưu trữ.

### 15.1. Câu hỏi nào cần chỉ mục?

Nếu ứng dụng thường xuyên tìm `Copy` theo `copy_id`, chỉ mục theo mã bản là tự nhiên. Nếu thường xuyên truy vấn lịch sử `Loan` theo `user_id` và thời gian, có thể cần chỉ mục hỗ trợ mẫu truy vấn đó.

Một chỉ mục là **biểu diễn bổ sung** giúp lấy dữ liệu nhanh hơn, nhưng:

- Cần lưu trữ.
- Cần cập nhật khi dữ liệu gốc thay đổi.
- Không bảo đảm mọi truy vấn đều sử dụng nó.
- Có thể làm ghi dữ liệu chậm hơn vì phải duy trì thêm cấu trúc.

Đừng tạo chỉ mục cho mọi cột chỉ vì “truy vấn sẽ nhanh”. Hãy xem thống kê truy vấn, tần suất cập nhật và kế hoạch thực thi thực tế.

### 15.2. Mô hình quyết định được bất biến nào cần kiểm tra

Nếu chỉ lưu `available_count` mà không có bản sách hoặc lịch sử mượn, hệ thống có thể kiểm tra “số lượng không âm” nhưng khó xác minh **bản nào** đang bị mượn hai lần.

Khi biểu diễn từng `Copy` và từng `Loan`, bất biến “mỗi bản có tối đa một lượt mượn mở” trở nên diễn đạt được bằng truy vấn hoặc ràng buộc duy nhất.

**Lựa chọn mô hình ảnh hưởng cả khả năng chứng minh chương trình đúng**, không chỉ hiệu năng.

## 16. Biến đổi mô hình khi yêu cầu thay đổi

Một schema không đứng yên mãi. Hệ thống có thể cần:

- Quản lý nhiều **ấn bản** khác nhau cùng một tác phẩm.
- Phân biệt sách giấy với giấy phép đọc điện tử.
- Thêm tính năng đặt trước, gia hạn hoặc xử lý mất sách.
- Lưu lịch sử sửa hạn trả và lý do.
- Hỗ trợ nhiều chi nhánh thư viện.

### 16.1. Ví dụ phát hiện thiếu thực thể

Ban đầu, mỗi `Book` là một đầu sách có `title` và `isbn`. Về sau hệ thống phải quản lý:

- Tác phẩm “Cấu trúc dữ liệu”.
- Ấn bản năm 2023 và ấn bản năm 2026, có ISBN khác nhau.
- Mỗi ấn bản có nhiều bản vật lý.

Ta có thể cần phân biệt:

```text
Work (tác phẩm)
  └─ Edition (ấn bản)
       └─ Copy (bản vật lý)
            └─ Loan (các lượt mượn qua thời gian)
```

Nếu không tách `Work` và `Edition`, thông tin năm xuất bản, nhà xuất bản hoặc ISBN có thể bị gắn nhầm vào cấp “tác phẩm” quá chung. Nhưng nếu không có yêu cầu theo dõi nhiều ấn bản, việc tạo đủ bốn lớp từ đầu cũng có thể là phức tạp không cần thiết.

**Thiết kế tiến hóa** nghĩa là mô hình đủ rõ để mở rộng mà không đánh đổi tính đúng của dữ liệu hiện có.

### 16.2. Thay schema cần giữ hợp đồng cũ trong giai đoạn chuyển đổi

Giả sử bảng `Loan` đang lưu `due_date` dạng ngày, sau đó muốn chuyển thành `due_at` dạng thời điểm. Không thể cứ đổi tên cột và tự suy ra “hết ngày” theo một múi giờ bất kỳ.

Một quy trình chuyển đổi cần:

1. Xác định ý nghĩa của dữ liệu cũ.
2. Quy định cách chuyển chính xác sang biểu diễn mới, kể cả những trường hợp thiếu múi giờ.
3. Phát triển dữ liệu và mã nguồn theo trình tự tương thích.
4. Kiểm tra kết quả trước/sau trên những bản ghi đại diện.
5. Chuẩn bị phương án xử lý lỗi hoặc khôi phục trong phạm vi có thể.

Không thể kết luận dữ liệu “đã chuyển đúng” chỉ vì một câu lệnh `ALTER TABLE` chạy thành công.

### 16.3. Thêm trường mới và tương thích API

Nếu một dịch vụ bắt đầu gửi thêm `copy_condition` trong JSON, dịch vụ nhận cần có chính sách với **trường chưa biết**. Nếu sau đó đổi ý nghĩa `available_count` từ “số bản vật lý” thành “số bản còn có thể mượn”, đây là thay đổi **ngữ nghĩa**, có thể phá hỏng ứng dụng cũ dù tên và kiểu dữ liệu vẫn giữ nguyên.

Hãy ghi rõ phiên bản hợp đồng, quy tắc mặc định, chuyển đổi dữ liệu cũ và trách nhiệm cập nhật của từng hệ thống.

## 17. Quyền riêng tư và bảo mật ngay từ giai đoạn chọn thuộc tính

Chọn thuộc tính không chỉ là quyết định kỹ thuật. Nếu một trường lưu thông tin nhạy cảm, hệ thống còn phải bảo vệ giá trị ấy trong suốt vòng đời.

Ví dụ, để cho phép người dùng **mượn sách tại quầy**, có thể chỉ cần định danh tài khoản, trạng thái quyền mượn và lịch sử giao dịch. **Địa chỉ nhà, thông tin định vị liên tục hoặc chi tiết giấy tờ tùy thân** không nên được thu thập mặc định nếu chưa có mục đích nghiệp vụ cụ thể.

### 17.1. Tối thiểu hóa dữ liệu

Với mỗi thuộc tính cá nhân, hãy hỏi:

- Có cần để **thực hiện chức năng đã cam kết** không?
- Có thể dùng định danh nội bộ hoặc giá trị đã giảm chi tiết thay cho dữ liệu gốc không?
- Ai cần đọc, sửa hoặc xuất thông tin?
- Cần lưu bao lâu; khi hết mục đích thì xử lý như thế nào?
- Giá trị có xuất hiện trong URL, nhật ký, bản sao lưu hoặc báo cáo không?

**Không lưu** một trường không cần thiết thường an toàn hơn cố bảo vệ một trường mà hệ thống không có lý do sử dụng.

### 17.2. Phân biệt ID với bí mật

`user_id` giúp nhận diện bản ghi, nhưng không nên là bí mật duy nhất để cho phép truy cập thông tin người dùng. Quy tắc quyền truy cập phải được kiểm tra **theo người yêu cầu và đối tượng cụ thể**.

Nếu có dữ liệu xác thực như mật khẩu, đừng thiết kế trường lưu mật khẩu rõ. Mô hình xác thực cần chính sách lưu trữ và xác minh an toàn riêng; một bài học về cấu trúc dữ liệu không thể coi thông tin xác thực là chuỗi thông thường để ghi nhật ký hoặc xuất ra API.

### 17.3. Dữ liệu lịch sử phải có chính sách vòng đời

Lưu lịch sử lượt mượn hỗ trợ kiểm toán và giải quyết tranh chấp, nhưng cũng làm tăng thông tin về hoạt động cá nhân. Nên xác định:

- Mục đích cần giữ lịch sử.
- Phạm vi người được xem.
- Thời gian lưu giữ và quy tắc xóa/ẩn danh theo yêu cầu áp dụng.
- Dữ liệu nào cần giữ lâu dài dưới dạng **thống kê không gắn danh tính cá nhân**.

Ví dụ, muốn biết “số lượt mượn theo thể loại trong năm” có thể dùng dữ liệu tổng hợp không chứa danh tính người dùng trong bảng phân tích, nếu mục tiêu chỉ là thống kê.

### 17.4. Cẩn thận với dữ liệu tưởng là vô hại

Kết hợp một số trường ít nhạy cảm riêng lẻ có thể làm tăng khả năng nhận diện một cá nhân. Vì vậy việc bổ sung thuộc tính cho “tiện phân tích sau này” cần được đánh giá theo **tập dữ liệu tổng thể**, không chỉ từng trường riêng.

## 18. Kiểm tra chất lượng mô hình bằng dữ liệu và câu hỏi thật

Một mô hình trên sơ đồ có thể nhìn rất hợp lý nhưng vẫn sai khi gặp dữ liệu biên. Nên kiểm chứng qua nhiều cấp.

### 18.1. Kiểm tra khả năng biểu diễn trường hợp bình thường

Hãy tạo một bộ dữ liệu nhỏ:

```text
Book BK-127: "Nhập môn thuật toán"
  Copy CP-018: GOOD, đang mượn bởi U-007
  Copy CP-019: GOOD, chưa được mượn
  Copy CP-020: DAMAGED, chưa được mượn

User U-007: "Minh"

Loan LN-101:
  copy_id = CP-018
  user_id = U-007
  borrowed_at = thời điểm T0
  due_at = thời điểm T1 với T1 > T0
  ended_at = NULL
```

Theo quy tắc khả dụng ở mục 11:

- BK-127 có **3 bản vật lý**.
- Có **1 bản khả dụng**: `CP-019`.
- Có **1 bản đang mượn**: `CP-018`.
- Có **1 bản hư hỏng**: `CP-020`.

Nếu mô hình chỉ lưu `book_count = 3` hoặc `available_count = 1` mà không biết bản nào có trạng thái gì, nó không đủ để trả lời tất cả các câu hỏi về bản sách.

### 18.2. Kiểm tra trường hợp biên

| Trường hợp | Câu hỏi đánh giá |
| --- | --- |
| Đầu sách chưa có bản vật lý | Hệ thống có cho phép Book tồn tại khi số Copy bằng 0 không? |
| Hai đầu sách cùng nhan đề | Có nhầm nhan đề với khóa duy nhất không? |
| Mã `"000127"` và `"127"` | Có giữ đúng quy tắc định danh không? |
| Người đổi tên hiển thị | Các lượt mượn cũ có còn tham chiếu đúng tài khoản không? |
| Bản sách bị mất khi đang mượn | Trạng thái vật lý và trạng thái lượt mượn có được mô hình hóa độc lập không? |
| Trả sách đúng hạn | Hệ thống có phân biệt thời điểm chính xác với ngày lịch không? |
| Hai yêu cầu mượn cùng bản | Ràng buộc nào ngăn đồng thời tạo hai lượt đang mở? |
| Giá trị `NULL` | Có được hiểu là chưa biết/chưa xảy ra thay vì 0 hoặc False không? |
| Xóa một đầu sách | Điều gì xảy ra với bản vật lý và lượt mượn lịch sử? |
| Một tác giả viết nhiều sách | Có mô tả quan hệ nhiều–nhiều đúng không? |

Trường hợp biên giúp phát hiện cả **thiếu thuộc tính** lẫn **thiếu quan hệ/ràng buộc**. Đôi khi lời giải không phải thêm cột mà là tạo một thực thể mới.

### 18.3. Kiểm tra tính nhất quán bằng truy vấn

Với schema PostgreSQL ở mục 11, ta có thể viết câu truy vấn kiểm tra không tồn tại hai lượt mượn mở của một bản:

```sql
SELECT copy_id, COUNT(*) AS open_loans
FROM loans
WHERE ended_at IS NULL
GROUP BY copy_id
HAVING COUNT(*) > 1;
```

Kết quả **phải rỗng** nếu bất biến được tuân thủ. Chỉ mục duy nhất có điều kiện ở mục 11 nhằm bảo vệ chính điều này tại tầng dữ liệu.

Cũng có thể kiểm tra một số quan hệ thời gian:

```sql
SELECT loan_id
FROM loans
WHERE due_at <= borrowed_at
   OR (ended_at IS NOT NULL AND ended_at < borrowed_at);
```

Các truy vấn là minh họa cho cách diễn đạt **điều không được xảy ra**. Chúng không thể tự chứng minh toàn bộ mô hình đúng nếu còn những quy tắc không được biểu diễn trong schema hoặc không được kiểm tra.

### 18.4. Kiểm tra khả năng trả lời yêu cầu

Một tiêu chí chấp nhận hữu ích cho mô hình là:

> “Với một tập dữ liệu thử đại diện, mỗi câu hỏi nghiệp vụ đã nêu đều có thể được trả lời đúng từ những trường được lưu hoặc dẫn xuất, mà không phải đoán trạng thái không có trong dữ liệu.”

Hãy thử viết **truy vấn hoặc thuật toán** trả lời mọi câu hỏi ở mục 4. Nếu phải thêm giả định như “tên sách luôn duy nhất”, trong khi đặc tả không nói vậy, mô hình có thể đang thiếu định danh.

### 18.5. Chất lượng dữ liệu khác chất lượng mô hình

Một schema đúng vẫn có thể chứa dữ liệu sai do nhập liệu, đồng bộ hay chuyển đổi. Ngược lại, một bộ dữ liệu sạch không chứng minh schema sẽ xử lý đúng trường hợp mới.

Nên phân biệt:

- **Chất lượng mô hình:** mô tả đúng khái niệm, ràng buộc và quan hệ.
- **Chất lượng dữ liệu:** giá trị thực tế đầy đủ, hợp lệ, nhất quán và phù hợp thời điểm.
- **Chất lượng triển khai:** mã nguồn, giao dịch, chỉ mục và dịch vụ tuân thủ mô hình.

Ba lớp phải hỗ trợ nhau nhưng không thể thay thế nhau.

## 19. Quy trình thiết kế mô hình từ đầu tới cuối

Ta tổng hợp phương pháp thành tám bước có thể áp dụng cho nhiều lĩnh vực ngoài thư viện.

### Bước 1 — Liệt kê câu hỏi và thao tác

Không bắt đầu bằng việc vẽ mười bảng. Hãy ghi lại hệ thống phải **đọc gì, thay đổi gì, kiểm tra bất biến gì và giải thích được điều gì**.

Ví dụ: tìm sách, mượn một bản, trả một bản, hỏi lịch sử, đếm khả dụng.

### Bước 2 — Xác định khái niệm nghiệp vụ

Làm rõ các danh từ:

```text
ĐẦU_SÁCH ≠ BẢN_SÁCH ≠ LƯỢT_MƯỢN
NGƯỜI_DÙNG ≠ LƯỢT_MƯỢN
```

Phân biệt đối tượng có danh tính độc lập với thuộc tính mô tả, không gộp các đối tượng chỉ vì chúng xuất hiện cùng một màn hình.

### Bước 3 — Vẽ quan hệ và vòng đời

Xác định:

- Quan hệ một–một, một–nhiều, nhiều–nhiều.
- Số lượng tối thiểu/tối đa được phép.
- Trạng thái bắt đầu, thay đổi và kết thúc.
- Thực thể có tồn tại độc lập khi thực thể khác chưa xuất hiện không?

Ví dụ, một đầu sách có thể chưa có bản nào; một lượt mượn phải tham chiếu bản sách và người dùng hợp lệ.

### Bước 4 — Chọn thuộc tính theo truy vấn và bất biến

Với từng thực thể, viết bảng:

```text
Thuộc tính | Vì sao cần | Kiểu/đơn vị | Bắt buộc? |
Nguồn dữ liệu | Khi nào thay đổi | Ràng buộc | Ai được xem?
```

Thuộc tính không có mục đích hoặc nguồn hợp lệ cần được chất vấn trước khi lưu.

### Bước 5 — Xác định khóa và chính sách giá trị thiếu

Kiểm tra danh tính ổn định, không gộp hai thực thể khác nhau. Quyết định rõ `NULL`, 0, chuỗi rỗng và các trạng thái không áp dụng.

### Bước 6 — Chọn biểu diễn logic và vật lý

Nếu dùng cơ sở dữ liệu quan hệ, thiết kế khóa ngoại, `CHECK` và những quan hệ cần giao dịch. Nếu dùng tài liệu lồng nhau, đánh giá cập nhật độc lập và tham chiếu chéo. Thêm chỉ mục khi có bằng chứng nhu cầu truy vấn.

### Bước 7 — Chạy thử các câu hỏi và ca biên

Tạo dữ liệu nhỏ nhưng có thể bộc lộ lỗi:

- Hai người cùng tên.
- Hai bản cùng đầu sách.
- Một bản đang mượn và một bản hư hỏng.
- Lượt mượn cũ, lượt mượn mới, dữ liệu chưa đủ.
- Các thao tác đồng thời.

Nếu không thể biểu diễn một trường hợp hợp lệ, mô hình chưa hoàn thành. Nếu mô hình cho phép một trạng thái bất hợp lệ mà không có cách kiểm soát, cần thêm ràng buộc hoặc quy trình.

### Bước 8 — Xác định cách tiến hóa và vận hành

Quy định ai sở hữu từng dữ liệu, cách đồng bộ, cách sửa sai, cách chuyển phiên bản, chính sách lưu giữ và phương pháp đối soát. Mô hình tốt là mô hình có thể **duy trì đúng qua thời gian**, không chỉ tạo dữ liệu mẫu đúng một lần.

## 20. Những sai lầm thường gặp khi chọn thuộc tính

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Lưu tất cả thông tin “có thể hữu ích sau này”. | Phức tạp, dữ liệu thừa và rủi ro bảo vệ thông tin. | Truy vết thuộc tính về yêu cầu cụ thể. |
| Chỉ lưu tên sách, bỏ mã bản vật lý. | Không theo dõi được từng bản và người đang mượn. | Tách `Book` và `Copy`. |
| Dùng nhan đề hoặc tên người làm khóa. | Va chạm và lỗi khi đổi tên. | Dùng định danh ổn định; giữ tên như thuộc tính. |
| Lưu mã định danh có số 0 đầu bằng kiểu số. | Mất định dạng hoặc gộp mã khác nhau. | Định nghĩa mã là chuỗi theo hợp đồng. |
| Gộp “bị hư” và “đang mượn” vào một trường trạng thái. | Không thể biểu diễn đồng thời hai khía cạnh độc lập. | Tách tình trạng vật lý và quan hệ mượn. |
| Lưu `is_overdue` không có cơ chế cập nhật. | Giá trị lỗi thời khi thời gian trôi qua. | Tính dẫn xuất hoặc lưu cache có chính sách. |
| Dùng `NULL` để chỉ cả “không biết” và “không áp dụng”. | Diễn giải sai ở API và báo cáo. | Định nghĩa trạng thái thiếu rõ ràng. |
| Nhầm `0` với giá trị chưa biết. | Báo còn 0 sách khi chưa kiểm kê. | Biểu diễn trạng thái chưa kiểm kê riêng. |
| Không nêu đơn vị của số/thời gian. | So sánh sai, chuyển đổi sai, tràn hoặc làm tròn. | Ghi kiểu, đơn vị, múi giờ và độ chính xác. |
| Lưu nhiều bản sao một sự thật mà không đồng bộ. | Dữ liệu mâu thuẫn sau cập nhật. | Chọn nguồn sự thật và quy tắc cache/đối soát. |
| Chỉ vẽ quan hệ, không mô tả bất biến. | Hai lượt mượn có thể dùng cùng bản. | Chuyển yêu cầu thành ràng buộc và giao dịch. |
| Gộp tác phẩm, ấn bản và bản vật lý. | Sai lịch sử, ISBN hoặc số lượng từng ấn bản. | Phân tách thực thể theo yêu cầu thực tế. |
| Bỏ lịch sử vì chỉ cần trạng thái hiện tại. | Không thể giải thích quá khứ và tranh chấp. | Xác định nhu cầu truy vết trước khi quyết định ghi đè. |
| Coi mọi loại cơ sở dữ liệu có cùng bảo đảm. | Giả định sai về giao dịch và tính toàn vẹn. | Kiểm tra năng lực hệ quản trị và kiến trúc cụ thể. |
| Đổi tên trường nhưng âm thầm đổi ý nghĩa. | Phá vỡ hợp đồng với dịch vụ cũ. | Quản lý phiên bản, chuyển dữ liệu và kiểm thử tương thích. |
| Xem một schema hợp lệ là toàn bộ bằng chứng đúng. | Bỏ qua quyền, đồng thời và quy tắc đa bản ghi. | Kiểm tra thêm logic nghiệp vụ và dữ liệu thực tế. |

## 21. Bài tập thực hành và hướng giải

### Bài 1 — Tách thực thể từ yêu cầu

Yêu cầu:

> “Một nhà sách bán nhiều đầu sách. Mỗi đầu sách có thể có nhiều ấn bản. Mỗi ấn bản có một mã ISBN, nhưng cùng ấn bản có thể được bán trong nhiều đợt nhập hàng với giá nhập khác nhau.”

Hãy xác định những thực thể cần cân nhắc và giải thích vì sao không nên chỉ dùng `Book(title,isbn,purchase_price)`.

**Hướng giải:** cân nhắc `Work/Book`, `Edition` và `InventoryBatch` hoặc một thực thể nhập hàng tương đương. Giá nhập theo **đợt nhập**, không nhất thiết là thuộc tính cố định của tác phẩm hoặc ấn bản. Nếu chỉ lưu một giá nhập, hệ thống không thể biểu diễn hai đợt cùng ISBN có giá khác nhau.

### Bài 2 — Thuộc tính bắt buộc, tùy chọn và dẫn xuất

Với một lượt mượn, hãy phân loại:

```text
loan_id, copy_id, user_id,
borrowed_at, due_at, ended_at, is_overdue
```

**Hướng giải:** trong mô hình ví dụ, năm trường đầu là cần thiết khi tạo lượt mượn; `ended_at` chưa có khi lượt đang mở và có khi đã kết thúc; `is_overdue` có thể dẫn xuất từ `due_at`, `ended_at` và thời điểm hiện tại. Nếu nghiệp vụ có đặt trước hoặc trạng thái duyệt, cần điều chỉnh mô hình thay vì áp dụng máy móc cách phân loại này.

### Bài 3 — Phát hiện cách chọn khóa sai

Hệ thống dùng `user_name` làm khóa chính, nhưng có hai người dùng tên “An” và một người đổi tên hiển thị. Đề xuất cải tiến.

**Hướng giải:** tạo `user_id` duy nhất và ổn định, lưu `user_name` như thuộc tính mô tả. Các lượt mượn tham chiếu `user_id`; việc đổi tên không làm thay đổi quan hệ lịch sử. Phân quyền vẫn phải dựa trên danh tính đã xác thực, không chỉ chuỗi ID do khách hàng gửi.

### Bài 4 — Mô hình hóa thuộc tính thiếu

Một ứng dụng quản lý kho ghi:

```text
available_count = 0
```

cho cả kho đã kiểm kê và xác nhận không có hàng, lẫn kho chưa được kiểm kê. Hãy giải thích lỗi và đề xuất mô hình.

**Hướng giải:** hai tình huống có ý nghĩa khác nhau. Có thể dùng `counted_at` để biết đã kiểm kê, hoặc một trạng thái `inventory_state` có các giá trị rõ ràng; chỉ sử dụng số lượng 0 khi **đã biết** là không có hàng. Cần xác định cách cập nhật khi có thao tác mượn/trả và khi kiểm kê lại.

### Bài 5 — Chọn mô hình cho quan hệ nhiều–nhiều

Một đầu sách có thể có nhiều tác giả; một tác giả có thể tham gia nhiều đầu sách. Vai trò người tham gia có thể là tác giả chính hoặc biên tập.

**Hướng giải:** tạo `Author(author_id,name)` và quan hệ `BookContributor(book_id,author_id,role)`. Chọn khóa hoặc ràng buộc duy nhất theo quy tắc “một người có thể giữ mấy vai trò trong cùng một đầu sách”. Không nhét danh sách tác giả dạng chuỗi phân cách bằng dấu phẩy nếu nghiệp vụ cần tìm và quản lý từng người chính xác.

### Bài 6 — Câu hỏi nào không trả lời được?

Cho mô hình:

```text
Book(book_id, title, available_count)
```

Hãy đánh giá khả năng trả lời:

1. “Đầu sách này tên gì?”
2. “Hiện còn bao nhiêu bản?”
3. “Bản có mã tem CP-018 đang ở đâu?”
4. “Người U-007 từng mượn bản nào?”

**Hướng giải:** (1) có thể. (2) có thể nếu định nghĩa `available_count` và cơ chế duy trì đáng tin cậy. (3) và (4) không đủ thông tin vì chưa có thực thể `Copy` hoặc `Loan`. Không thể suy ra vị trí từng bản và lịch sử từ một bộ đếm tổng.

### Bài 7 — Phát hiện trạng thái bất hợp lệ

Với `Loan`, hệ thống nhận:

```text
borrowed_at = 2026-11-29T09:00:00Z
due_at      = 2026-11-28T09:00:00Z
ended_at    = NULL
```

Hãy nêu bất biến bị vi phạm.

**Hướng giải:** `due_at` trước `borrowed_at`, trái với quy tắc hạn trả phải sau lúc mượn. Cần kiểm tra ở tầng nghiệp vụ và/hoặc ràng buộc dữ liệu. Nếu có quy trình chỉnh sửa lịch sử, vẫn phải diễn giải rõ ý nghĩa các mốc thời gian.

### Bài 8 — Phân biệt thuộc tính dẫn xuất và dữ liệu lịch sử

Thư viện muốn biết:

1. Lượt mượn **hiện tại** có quá hạn không?
2. Khi một phiếu được đóng, nhân viên đã **thông báo phí phạt bao nhiêu**?

Có nên chỉ dùng một trường `is_overdue` và tính lại ở mọi thời điểm?

**Hướng giải:** câu (1) có thể tính từ hạn trả và trạng thái hiện tại. Câu (2) có thể cần **bản ghi kết quả nghiệp vụ tại thời điểm đóng** (số tiền, quy tắc tính, người phê duyệt hoặc tham chiếu giao dịch). Tính lại bằng chính sách phí mới không nhất thiết tái tạo đúng quyết định lịch sử. Đây là hai loại dữ liệu khác nhau: **trạng thái dẫn xuất hiện tại** và **sự kiện/giá trị lịch sử được chốt**.

### Bài 9 — Đánh giá việc nhúng dữ liệu

Một dịch vụ lưu mọi bản sách và tất cả lịch sử mượn bên trong **một tài liệu JSON của đầu sách**. Mỗi lần trả một bản đều phải ghi lại tài liệu lớn.

Hãy phân tích khi nào cách này bất lợi.

**Hướng giải:** nếu một đầu sách có nhiều bản, nhiều lượt mượn và các lượt được cập nhật độc lập, tài liệu có thể lớn và bị nhiều yêu cầu ghi tranh chấp. Mô hình tham chiếu `Book → Copy → Loan` có thể phù hợp hơn. Nhưng với dữ liệu con nhỏ, ít thay đổi và luôn đọc cùng cha, nhúng có thể thuận lợi. Không đánh giá chỉ theo một công nghệ hoặc kích thước mẫu nhỏ.

### Bài 10 — Thiết kế kiểm thử cho bất biến “mỗi bản có một lượt đang mở”

Hãy đề xuất các ca kiểm thử:

1. Một bản chưa từng được mượn.
2. Một bản đang có lượt mượn mở.
3. Một bản đã kết thúc lượt mượn trước, sau đó được mượn tiếp.
4. Hai yêu cầu cùng lúc muốn mượn một bản.

**Hướng giải:** (1) có thể tạo lượt đầu tiên nếu đủ điều kiện. (2) không được tạo thêm lượt mở. (3) có thể tạo lượt mới, các bản ghi lịch sử vẫn còn. (4) không thể có trạng thái cuối với hai lượt mở cùng `copy_id`; cần kiểm tra cả kết quả nghiệp vụ và ràng buộc tại nơi lưu trữ có thẩm quyền.

## 22. Bảng kiểm lựa chọn thuộc tính trước khi triển khai

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Đặc tả | Có danh sách truy vấn, thao tác và tình huống biên cần hỗ trợ. |
| Khái niệm | Mỗi thực thể có ý nghĩa rõ và không gộp nhiều đối tượng khác nhau. |
| Danh tính | Khóa duy nhất, ổn định trong phạm vi yêu cầu. |
| Thuộc tính | Mỗi trường có mục đích, kiểu, đơn vị và nguồn dữ liệu rõ ràng. |
| Giá trị thiếu | Phân biệt giá trị 0, chưa biết, chưa xảy ra và không áp dụng. |
| Quan hệ | Có lực lượng 1–1, 1–nhiều, nhiều–nhiều cùng các ràng buộc đi kèm. |
| Bất biến | Nêu rõ trạng thái nào không được phép, cả ở nhiều bản ghi. |
| Trạng thái và lịch sử | Xác định điều gì tính khi đọc, điều gì cần ghi lại qua thời gian. |
| Dữ liệu trùng | Có nguồn sự thật và chính sách đồng bộ/phi chuẩn hóa. |
| Quyền riêng tư | Chỉ thu thập đủ dùng, xác định người được truy cập và vòng đời dữ liệu. |
| Hiệu năng | Đánh giá mẫu truy vấn, cập nhật và chỉ mục khi có bằng chứng tải. |
| Tương thích | Có kế hoạch cho schema/API thay đổi và dữ liệu phiên bản cũ. |
| Kiểm chứng | Truy vấn mẫu, kiểm thử biên và kiểm tra ràng buộc đều có thể thực hiện. |

## 23. Tổng kết

**Mô hình dữ liệu** không phải việc liệt kê thật nhiều cột hay lựa chọn một cơ sở dữ liệu đang phổ biến. Đó là việc **chọn những sự thật cần được biểu diễn** để hệ thống trả lời đúng câu hỏi và duy trì đúng trạng thái qua thời gian.

Các nguyên tắc quan trọng:

- **Bắt đầu từ câu hỏi nghiệp vụ.** Thuộc tính cần có lý do tồn tại: truy vấn, ràng buộc, lịch sử hoặc yêu cầu vận hành.
- **Phân biệt thực thể với thuộc tính.** Đầu sách, bản sách và lượt mượn có danh tính và vòng đời khác nhau.
- **Định nghĩa ngữ nghĩa, không chỉ kiểu dữ liệu.** Một số nguyên có thể là bộ đếm hoặc số tiền; một chuỗi có thể là tên hiển thị hoặc mã định danh phải giữ số 0 đầu.
- **Giữ dữ liệu nhất quán.** Chọn khóa, quan hệ, bất biến; tránh lưu một sự thật ở nhiều nơi không có cơ chế đồng bộ.
- **Phân biệt dữ liệu gốc, dẫn xuất và lịch sử.** Thuộc tính thay đổi theo thời gian không phải lúc nào cũng cần lưu như một cờ cố định; kết quả nghiệp vụ đã chốt có thể cần bản ghi lịch sử riêng.
- **Chọn biểu diễn phù hợp thao tác.** Mô hình quan hệ, tài liệu, đồ thị hay khóa–giá trị có những đánh đổi khác nhau về truy vấn, toàn vẹn và cập nhật.
- **Bảo vệ dữ liệu từ thiết kế.** Thu thập đủ dùng, kiểm soát truy cập, định nghĩa vòng đời lưu giữ và xử lý thay đổi theo chính sách.

Khi chuẩn bị thêm một thuộc tính mới vào hệ thống, hãy hỏi: **“Dữ liệu này giúp trả lời chính xác câu hỏi nào? Nó thuộc về thực thể hay quan hệ nào? Nếu không lưu hoặc nếu giá trị thay đổi, hệ thống sẽ mất khả năng gì? Và làm sao bảo đảm những gì được lưu vẫn đúng?”**. Đặt được những câu hỏi ấy là bước quan trọng từ lập trình với các biến rời rạc sang thiết kế mô hình dữ liệu có thể kiểm chứng và vận hành đáng tin cậy.
