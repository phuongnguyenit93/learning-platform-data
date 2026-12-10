# Thiết kế test từ định dạng, cấu trúc hoặc ngữ pháp đầu vào

Một hệ thống thường nhận dữ liệu qua biểu mẫu, API, tệp nhập, thông điệp hoặc ngôn ngữ truy vấn. Dữ liệu có thể chứa đúng giá trị nhưng sai cách viết; có thể đúng cú pháp nhưng thiếu trường bắt buộc; cũng có thể đúng cấu trúc nhưng vi phạm quy tắc nghiệp vụ. Nếu chỉ kiểm tra một vài ví dụ hợp lệ, nhóm dễ bỏ sót lỗi phân tích cú pháp, xử lý kiểu dữ liệu, kiểm tra miền giá trị hoặc diễn giải sai đầu vào.

Thiết kế test từ định dạng, cấu trúc và ngữ pháp giúp kiểm tra một cách có hệ thống những đầu vào mà sản phẩm chấp nhận hoặc từ chối. Cách làm này đặc biệt hữu ích với API JSON/XML, tệp CSV, biểu mẫu nhiều trường, bộ lọc tìm kiếm, biểu thức cấu hình và các giao thức trao đổi dữ liệu.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mỗi test cần liên kết đầu vào cụ thể với quy tắc và kết quả kỳ vọng. Bài viết này phân biệt miền dữ liệu với cú pháp, mô tả các lớp kiểm tra đầu vào và hướng dẫn tạo test từ schema hoặc grammar, bao gồm cả trường hợp hợp lệ, không hợp lệ và ranh giới.

## 1. Phân biệt miền dữ liệu, cú pháp và cấu trúc

Ba khái niệm có liên quan nhưng trả lời những câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Miền dữ liệu (data domain) | Giá trị nào được phép? | Số lượng là số nguyên dương; trạng thái thuộc `DRAFT`, `SUBMITTED`, `APPROVED` |
| Cú pháp (syntax) | Giá trị phải được viết và sắp xếp như thế nào? | Ngày theo `YYYY-MM-DD`; chuỗi phải đặt trong dấu nháy; dấu phẩy phân tách trường CSV |
| Cấu trúc (structure/schema) | Các thành phần nào phải có, có kiểu gì và quan hệ lồng nhau ra sao? | JSON có `customerId`, `items` là mảng và mỗi item có `sku`, `quantity` |
| Ngữ nghĩa (semantics) | Dữ liệu có ý nghĩa và nhất quán trong ngữ cảnh nghiệp vụ không? | Ngày kết thúc không trước ngày bắt đầu; tổng tiền khớp các dòng hàng |

Ví dụ, chuỗi `"2026-02-31"` có thể khớp hình thức `YYYY-MM-DD` nhưng không biểu diễn một ngày lịch hợp lệ. Một JSON có thể phân tích được nhưng thiếu `customerId`. Một đối tượng có đủ trường và đúng kiểu vẫn có thể chứa `quantity = -2`, vi phạm miền dữ liệu. Vì vậy, cần xác định rõ hệ thống kiểm tra điều gì ở từng lớp.

### 1.1. Ví dụ cùng một đầu vào qua nhiều lớp

Giả sử API nhận một yêu cầu tạo đơn hàng:

```json
{
  "customerId": "CUS-1042",
  "currency": "VND",
  "items": [
    { "sku": "SKU-01", "quantity": 2 }
  ]
}
```

Đầu vào này có thể được kiểm tra theo nhiều câu hỏi:

- **Định dạng:** body có phải JSON hợp lệ và dùng encoding được hỗ trợ không?
- **Cấu trúc:** root có là object không; `customerId`, `currency`, `items` có đúng kiểu không; `items` có chứa object đúng cấu trúc không?
- **Miền dữ liệu:** `quantity` có phải số nguyên dương; `currency` có thuộc danh sách hỗ trợ không?
- **Ngữ nghĩa:** SKU có tồn tại và được phép bán; khách hàng có thể mua mặt hàng này; số lượng có nằm trong giới hạn tồn kho không?
- **Quy tắc nghiệp vụ:** tài khoản có quyền tạo đơn; đơn có đáp ứng điều kiện tối thiểu hoặc hạn mức không?

Các lớp có thể được triển khai ở nhiều thành phần khác nhau. Khi thiết kế test, hãy xác định hợp đồng đầu vào và kết quả được công bố ở mỗi lớp, tránh giả định rằng mọi lỗi đều phải trả cùng một mã hoặc thông báo.

## 2. Các lớp xử lý đầu vào

Một pipeline phổ biến có thể gồm các bước sau. Thứ tự thực tế tùy kiến trúc, nhưng việc tách lớp giúp xác định nguồn lỗi và expected result.

1. **Tiếp nhận và giải mã:** kiểm tra kích thước, encoding, content type và khả năng đọc dữ liệu.
2. **Phân tích từ vựng (lexical analysis):** nhận diện token, ký tự, dấu phân cách, số, chuỗi và từ khóa.
3. **Phân tích cú pháp (parsing):** kiểm tra các token có tuân theo ngữ pháp hoặc định dạng hay không.
4. **Kiểm tra cấu trúc:** kiểm tra trường bắt buộc, kiểu, số lượng phần tử, cấu trúc lồng nhau và quy tắc schema.
5. **Kiểm tra miền và ngữ nghĩa:** kiểm tra giá trị, quan hệ giữa các trường, tham chiếu và điều kiện nghiệp vụ.
6. **Thực thi hoặc chuyển đổi:** chuẩn hóa, lưu trữ, tính toán hoặc chuyển dữ liệu sang hệ thống khác theo hợp đồng.

Không phải hệ thống nào cũng tách riêng lexical analysis và parsing trong mã nguồn. Đây là cách phân loại hữu ích cho thiết kế test. Một test có thể đi qua nhiều lớp, nhưng expected result cần xác định lớp nào chịu trách nhiệm từ chối và hệ thống phải biểu hiện kết quả ra sao.

### 2.1. Phân biệt lỗi cú pháp và lỗi ngữ nghĩa

| Đầu vào | Cú pháp / cấu trúc | Miền / ngữ nghĩa | Kết quả kỳ vọng minh họa |
|---|---|---|---|
| `{"quantity": 2}` | JSON hợp lệ, object hợp lệ | Số lượng hợp lệ | Chấp nhận nếu các điều kiện khác thỏa mãn |
| `{"quantity": }` | JSON sai cú pháp | Chưa đến bước kiểm tra miền | Từ chối lỗi phân tích JSON |
| `{"quantity": "two"}` | JSON hợp lệ, kiểu trường sai nếu schema yêu cầu integer | Không đúng kiểu miền | Từ chối lỗi kiểu dữ liệu |
| `{"quantity": -2}` | JSON hợp lệ, đúng cấu trúc và kiểu số | Vi phạm miền số lượng dương | Từ chối lỗi giá trị |
| `{"quantity": 2, "sku": "UNKNOWN"}` | Cú pháp và cấu trúc hợp lệ | Tham chiếu SKU không tồn tại | Từ chối lỗi nghiệp vụ hoặc tham chiếu |

Thông báo lỗi và mã lỗi cụ thể phải theo API contract. Bảng trên mô tả loại lỗi, không áp đặt một định dạng phản hồi chung cho mọi sản phẩm.

## 3. Xác định miền giá trị của từng trường

Với mỗi trường, hãy ghi kiểu dữ liệu, miền hợp lệ, giá trị mặc định, tính bắt buộc, giới hạn và quan hệ với các trường khác. Một mô tả miền nên đủ cụ thể để người kiểm thử chọn được đại diện và giá trị biên.

| Thuộc tính cần xác định | Câu hỏi | Ví dụ |
|---|---|---|
| Kiểu | Chuỗi, số nguyên, decimal, boolean, ngày hay enum? | `quantity` là integer |
| Tính bắt buộc | Có thể bỏ trường, gửi `null` hoặc chuỗi rỗng không? | `customerId` bắt buộc và không chấp nhận null |
| Miền giá trị | Giá trị nhỏ nhất/lớn nhất hoặc tập giá trị được phép? | `quantity` từ 1 đến 100 |
| Độ dài | Chuỗi có giới hạn ký tự hoặc byte không? | `sku` tối đa 32 ký tự |
| Định dạng | Có pattern hoặc chuẩn biểu diễn không? | Mã khách hàng theo `CUS-` và chữ số |
| Tính duy nhất | Có được trùng trong bản ghi hoặc trong một request không? | Mỗi SKU chỉ xuất hiện một dòng sau khi gộp |
| Quan hệ | Trường này phụ thuộc trường khác như thế nào? | `endDate` không trước `startDate` |
| Chuẩn hóa | Có trim, đổi hoa/thường hoặc chuẩn hóa Unicode không? | Mã định danh được so sánh không phân biệt hoa thường theo hợp đồng |

Đừng gộp các trường hợp bỏ trường, `null`, chuỗi rỗng và chuỗi chỉ có khoảng trắng nếu hệ thống xử lý chúng khác nhau. Tương tự, số `0`, chuỗi `"0"` và `false` là các giá trị khác kiểu trong JSON; không được coi chúng tương đương nếu hợp đồng không quy định chuyển đổi.

### 3.1. Phân lớp miền và chọn giá trị đại diện

Giả sử `quantity` phải là số nguyên từ 1 đến 100. Các lớp ban đầu có thể là:

| Lớp | Giá trị | Mục tiêu |
|---|---|---|
| Dưới miền | Số nguyên nhỏ hơn 1 | Kiểm tra từ chối giá trị quá nhỏ |
| Hợp lệ | Số nguyên từ 1 đến 100 | Kiểm tra xử lý bình thường |
| Trên miền | Số nguyên lớn hơn 100 | Kiểm tra từ chối giá trị quá lớn |
| Sai kiểu | Chuỗi, số thực, boolean, object hoặc array | Kiểm tra ràng buộc kiểu |
| Thiếu / rỗng | Bỏ trường, null hoặc giá trị rỗng theo hợp đồng | Kiểm tra tính bắt buộc và quy tắc rỗng |

Các lớp cần được chia nhỏ hơn nếu hành vi khác nhau. Ví dụ, `null` có thể mang nghĩa “không xác định”, trong khi bỏ trường có nghĩa “dùng mặc định”. Hãy kiểm tra riêng khi đặc tả phân biệt hai trường hợp.

## 4. Thiết kế test từ định dạng và cấu trúc

Schema hoặc đặc tả định dạng là nguồn tốt để sinh test có hệ thống. Với mỗi cấu trúc, hãy kiểm tra cả trường hợp hợp lệ, thiếu thành phần, sai kiểu, thừa thành phần và cấu trúc lồng nhau không đúng.

### 4.1. Trường bắt buộc, tùy chọn và nullable

Với từng trường, xác định ba câu hỏi riêng:

- Có bắt buộc phải xuất hiện không?
- Nếu xuất hiện, có được nhận giá trị `null` không?
- Nếu có giá trị, giá trị rỗng có hợp lệ không?

Ví dụ, `middleName` có thể tùy chọn nhưng không chấp nhận `null`; `deliveryNote` có thể vắng mặt, null hoặc chuỗi rỗng; `customerId` có thể bắt buộc và không chấp nhận cả ba trường hợp thiếu, null, rỗng. Một bảng test nên thể hiện rõ từng dạng thay vì chỉ có một trường hợp “thiếu dữ liệu”.

### 4.2. Kiểu dữ liệu và ép kiểu

Kiểm tra kiểu dữ liệu đúng và sai ở cả giao diện lẫn API. Các trường hợp đáng chú ý gồm:

- Integer so với decimal: `2` và `2.0` có được xem là cùng kiểu hợp lệ không?
- Number so với numeric string: `2` và `"2"` có được tự chuyển đổi không?
- Boolean so với chuỗi: `true` và `"true"` có khác nhau không?
- Mảng một phần tử so với giá trị đơn: `["A"]` có được chấp nhận ở trường yêu cầu string không?
- Object rỗng so với null: `{}` và `null` có hành vi gì?
- Số lớn vượt khả năng biểu diễn của parser hoặc kiểu lưu trữ.

Không mặc định rằng hệ thống sẽ tự ép kiểu. Nếu có coercion, hãy kiểm tra rõ giá trị sau chuyển đổi, trường hợp không thể chuyển đổi và cách xử lý khi chuyển đổi làm mất thông tin.

### 4.3. Trường thừa và trường lặp

Với schema có danh sách trường xác định, cần biết hệ thống xử lý trường không được khai báo như thế nào: từ chối, bỏ qua hay giữ lại. Với định dạng cho phép khóa lặp hoặc có cách diễn giải khác nhau giữa parser, cần xác định chính sách rõ ràng. Ví dụ, JSON object có hai khóa trùng tên có thể được các thư viện xử lý khác nhau; API nên quy định cách từ chối hoặc diễn giải để tránh kết quả không nhất quán giữa các thành phần.

Đối với CSV, hãy kiểm tra số cột ở từng dòng, tiêu đề trùng, cột không biết và dòng thiếu/thừa cột. Với XML, kiểm tra phần tử không được khai báo, namespace, thứ tự phần tử nếu schema yêu cầu và thuộc tính bắt buộc.

## 5. Thiết kế test từ ngữ pháp đầu vào

Ngữ pháp (grammar) mô tả cách ghép token thành biểu thức hoặc cấu trúc hợp lệ. Nó thường dùng cho bộ lọc tìm kiếm, ngôn ngữ cấu hình, biểu thức tính toán, lệnh, truy vấn hoặc định dạng có cú pháp lồng nhau.

Một ngữ pháp có thể được viết bằng BNF hoặc EBNF. Ví dụ, bộ lọc đơn giản cho danh sách đơn hàng:

```text
filter      = condition, { whitespace, logicalOp, whitespace, condition } ;
condition   = field, whitespace, operator, whitespace, value ;
field       = "status" | "createdAt" | "total" ;
logicalOp   = "AND" | "OR" ;
operator    = "=" | "!=" | ">" | ">=" | "<" | "<=" ;
value       = quotedString | number | date ;
quotedString = "\"", { character }, "\"" ;
number      = digit, { digit }, [ ".", digit, { digit } ] ;
date        = digit, digit, digit, digit, "-", digit, digit, "-", digit, digit ;
```

Ngữ pháp trên chỉ mô tả hình thức cơ bản. Nó chưa nói rằng `total` chỉ được so sánh với số, `createdAt` phải dùng toán tử phù hợp hoặc `status` chỉ nhận một số giá trị enum. Những điều kiện đó thuộc kiểm tra ngữ nghĩa và miền dữ liệu.

### 5.1. Sinh test từ các luật ngữ pháp

Với mỗi production hoặc luật, hãy tạo ít nhất một trường hợp hợp lệ thể hiện luật đó. Nếu luật có lựa chọn, kiểm tra từng nhánh. Nếu có lặp, kiểm tra số phần tử tối thiểu, một phần tử và nhiều phần tử. Nếu có đệ quy hoặc lồng nhau, kiểm tra độ sâu đại diện và giới hạn được hỗ trợ.

Ví dụ với grammar ở trên:

| Luật | Đầu vào mẫu | Mục tiêu |
|---|---|---|
| `condition` với field `status` | `status = "APPROVED"` | Kiểm tra field và chuỗi có nháy |
| `condition` với field `total` | `total >= 1000` | Kiểm tra toán tử và số |
| `condition` với field `createdAt` | `createdAt >= 2026-01-01` | Kiểm tra ngày theo định dạng |
| `filter` có một điều kiện | `status = "DRAFT"` | Kiểm tra trường hợp tối thiểu |
| `filter` có nhiều điều kiện | `status = "PAID" AND total > 0` | Kiểm tra luật lặp và toán tử logic |
| `logicalOp` nhánh OR | `status = "PAID" OR total >= 1000` | Kiểm tra nhánh lựa chọn khác |

Bao phủ luật ngữ pháp không thay thế kiểm tra miền và ngữ nghĩa. Ví dụ, `total = "abc"` có thể đúng hình thức nếu grammar cho phép chuỗi, nhưng không hợp lệ theo quy tắc kiểu của trường `total`.

### 5.2. Tạo test không hợp lệ bằng cách biến đổi

Sau khi có đầu vào hợp lệ, tạo các biến thể sai có chủ đích để kiểm tra parser từ chối đúng và không làm hỏng trạng thái:

- Bỏ token bắt buộc, chẳng hạn `status =`.
- Đảo thứ tự token, chẳng hạn `= status "PAID"`.
- Dùng toán tử không thuộc grammar, chẳng hạn `status ~~ "PAID"`.
- Bỏ dấu nháy đóng hoặc escape không hợp lệ.
- Chèn toán tử logic ở đầu hoặc cuối biểu thức.
- Lặp toán tử hoặc tạo hai toán tử liền nhau.
- Thêm dấu ngoặc không cân bằng nếu grammar có hỗ trợ ngoặc.
- Dùng token không xác định hoặc ký tự ngoài tập được hỗ trợ.

Với mỗi biến thể, ghi rõ parser phải từ chối ở đâu, phản hồi lỗi cần có thông tin gì và hệ thống có giữ nguyên dữ liệu hay không. Tránh test chỉ xác nhận “có lỗi” nếu hợp đồng yêu cầu mã lỗi, vị trí ký tự hoặc thông điệp cụ thể.

### 5.3. Kiểm tra cấu trúc lồng nhau và độ sâu

Với grammar đệ quy như biểu thức có ngoặc, JSON lồng object/array hoặc XML có phần tử con, số cấu trúc có thể tăng rất nhanh. Chọn độ sâu đại diện: không lồng, lồng một cấp, lồng nhiều cấp hợp lệ, đúng giới hạn và vượt giới hạn.

Kiểm tra cả cấu trúc lồng đúng nhưng sai ngữ nghĩa, ví dụ một object con hợp lệ về cú pháp nhưng tham chiếu tới ID không tồn tại. Nếu có giới hạn kích thước hoặc độ sâu để bảo vệ tài nguyên, expected result cần xác định hệ thống từ chối có kiểm soát thay vì treo hoặc hết bộ nhớ.

## 6. Ví dụ theo các định dạng phổ biến

### 6.1. JSON

Với JSON, kiểm tra cú pháp, encoding, cấu trúc object/array, kiểu giá trị, trường bắt buộc, trường thừa, null, số lớn, chuỗi escape và độ sâu lồng. Ví dụ:

| Trường hợp | Ví dụ | Lớp kiểm tra |
|---|---|---|
| JSON hợp lệ | `{"id":"A1","active":true}` | Chấp nhận cú pháp |
| Thiếu dấu phẩy | `{"id":"A1" "active":true}` | Từ chối cú pháp |
| Sai kiểu | `{"id":10,"active":true}` khi id phải là string | Từ chối schema/kiểu |
| Thiếu trường bắt buộc | `{"active":true}` | Từ chối cấu trúc |
| Giá trị ngoài miền | `{"id":"A1","quantity":-1}` | Từ chối miền |
| Chuỗi escape | `{"note":"line1\nline2"}` | Giải mã chuỗi đúng theo JSON |

Kiểm tra riêng body rỗng, `null` ở root, array ở root và object ở root nếu API yêu cầu một kiểu root cụ thể. Không nhầm JSON hợp lệ với request hợp lệ.

### 6.2. CSV

CSV tưởng đơn giản nhưng có nhiều quy tắc về dấu phân cách, dấu nháy, xuống dòng và encoding. Hãy xác định dialect mà hệ thống hỗ trợ: dấu phẩy hay dấu chấm phẩy, quy tắc quote, escape dấu nháy, CRLF hay LF, có header hay không và cách xử lý BOM.

Các trường hợp nên kiểm tra:

- Dòng tiêu đề đúng, thiếu, thừa hoặc có tên cột trùng.
- Dòng có đúng số cột, thiếu cột hoặc thừa cột.
- Trường có dấu phẩy nằm trong dấu nháy.
- Trường có dấu nháy được escape theo dialect.
- Trường rỗng, khoảng trắng và dòng trống.
- Dữ liệu Unicode, ký tự tiếng Việt và encoding không được hỗ trợ.
- Dòng cuối tệp không có ký tự xuống dòng.
- Tệp lớn, dòng quá dài hoặc số lượng dòng vượt giới hạn.

Ví dụ `"Nguyen, An",HCM,100` phải được phân tích thành ba trường nếu dialect quy định dấu phẩy trong dấu nháy là nội dung của trường. Nếu parser tách thành bốn cột, dữ liệu đã bị diễn giải sai dù tệp vẫn là văn bản đọc được.

### 6.3. XML

Với XML, cần tách kiểm tra well-formedness (cú pháp XML đúng) khỏi validation theo XSD hoặc schema. XML well-formed vẫn có thể thiếu phần tử bắt buộc, sai kiểu theo schema hoặc vi phạm quy tắc nghiệp vụ. Kiểm tra namespace, thuộc tính, thứ tự phần tử khi có quy định, encoding, phần tử rỗng và cấu trúc lồng. Nếu hệ thống không cần xử lý DTD hoặc external entity, kiểm tra chính sách từ chối hoặc vô hiệu hóa các cấu trúc đó theo yêu cầu bảo mật.

### 6.4. Ngày, giờ và định dạng địa phương

Định dạng ngày có thể mơ hồ giữa `03/04/2026` (ngày 3 tháng 4 hay tháng 3 ngày 4). Ưu tiên một định dạng được xác định rõ như ISO 8601 nếu hợp đồng cho phép. Test cần phân biệt:

- Đúng hình thức và đúng ngày lịch.
- Đúng hình thức nhưng ngày không tồn tại, ví dụ ngày 31 của tháng chỉ có 30 ngày.
- Năm nhuận và ngày 29 tháng 2.
- Múi giờ, offset và thời điểm chuyển ngày.
- Timestamp có hoặc không có phần giây lẻ.
- Chuỗi rỗng, null, thiếu trường và định dạng địa phương không được hỗ trợ.

Nếu hệ thống lưu thời điểm theo UTC nhưng hiển thị theo múi giờ người dùng, hãy kiểm tra giá trị lưu và giá trị hiển thị theo hai quy tắc riêng. Đừng so sánh timestamp bằng chuỗi nếu hợp đồng quy định so sánh thời điểm.

## 7. Kiểm tra chuẩn hóa và tương đương biểu diễn

Một giá trị có thể được viết theo nhiều cách nhưng được hệ thống xem là tương đương, hoặc có vẻ giống nhau nhưng thực chất khác nhau. Hãy xác định chính sách chuẩn hóa trước khi tạo test.

Các yếu tố thường gặp:

- Khoảng trắng ở đầu/cuối và nhiều khoảng trắng ở giữa.
- Chữ hoa/chữ thường trong mã định danh hoặc enum.
- Unicode dạng ký tự dựng sẵn và dạng ký tự kết hợp dấu.
- Dấu phân cách thập phân và hàng nghìn theo locale.
- BOM và encoding của tệp.
- Dấu xuống dòng LF/CRLF.
- URL encoding hoặc escape trong chuỗi.

Ví dụ, hai chuỗi tiếng Việt có thể hiển thị giống nhau nhưng khác chuỗi mã Unicode do cách biểu diễn dấu. Nếu nghiệp vụ yêu cầu so sánh không phân biệt dạng chuẩn Unicode, hệ thống cần chuẩn hóa trước khi so sánh. Nếu không có yêu cầu đó, test không nên tự áp đặt hành vi chuẩn hóa.

Với mỗi quy tắc chuẩn hóa, kiểm tra đầu vào gốc, giá trị sau chuẩn hóa, kết quả so sánh và giá trị được lưu hoặc trả về. Chuẩn hóa không được làm thay đổi dữ liệu theo cách mất ý nghĩa, ví dụ tự cắt khoảng trắng bên trong mã hoặc làm mất số 0 đầu của định danh.

## 8. Kỹ thuật tạo tập test từ schema và grammar

Có thể kết hợp các kỹ thuật sau để tạo tập test có độ bao phủ rõ ràng:

1. **Bao phủ trường (field coverage):** mỗi trường bắt buộc, tùy chọn và nullable đều có test phù hợp.
2. **Bao phủ kiểu (type coverage):** mỗi kiểu được kiểm tra với giá trị đúng kiểu và một số kiểu sai đại diện.
3. **Bao phủ miền (domain coverage):** mỗi lớp hợp lệ/không hợp lệ, giá trị biên và giá trị đặc biệt có đại diện.
4. **Bao phủ luật grammar (production coverage):** mỗi luật và mỗi nhánh lựa chọn của grammar xuất hiện ít nhất một lần.
5. **Bao phủ cấu trúc (structure coverage):** các dạng object, array, lồng nhau, phần tử rỗng và số lượng phần tử quan trọng được kiểm tra.
6. **Bao phủ quan hệ (semantic/constraint coverage):** các ràng buộc giữa trường, tham chiếu và quy tắc nghiệp vụ được xác minh.
7. **Mutation-based negative testing:** biến đổi một đầu vào hợp lệ bằng cách xóa, thay, đảo hoặc lặp token/trường để tạo đầu vào không hợp lệ có chủ đích.
8. **Combinatorial testing:** dùng pairwise hoặc t-way khi nhiều trường có tương tác, có xét các ràng buộc hợp lệ.

Không có một tỷ lệ bao phủ duy nhất đại diện cho tất cả các lớp. Báo cáo cần ghi rõ đang đo field, type, domain, production, structure hay semantic coverage. Đạt 100% production coverage không có nghĩa mọi chuỗi đầu vào hoặc mọi giá trị miền đã được kiểm tra.

### 8.1. Dùng công cụ sinh dữ liệu

Với schema lớn hoặc grammar phức tạp, công cụ sinh dữ liệu có thể tạo nhiều đầu vào hợp lệ và không hợp lệ. Công cụ nên được cấu hình bằng schema/grammar đã xác nhận, giới hạn kích thước và độ sâu, cùng các ràng buộc nghiệp vụ cần thiết.

Kết quả sinh tự động vẫn cần được rà soát:

- Có thực sự bao phủ các luật và nhánh cần kiểm tra không?
- Có tạo ra tổ hợp không thể xảy ra mà chưa áp dụng constraint không?
- Có giá trị biên hoặc lớp quan trọng bị thiếu không?
- Đầu vào lỗi có kiểm tra đúng lớp từ chối không?
- Kết quả có thể tái lập bằng seed hoặc fixture cố định không?
- Có giới hạn số lượng, kích thước và thời gian để tránh test tiêu tốn tài nguyên không?

## 9. Ví dụ ma trận test cho API tạo đơn hàng

Giả sử API yêu cầu root là JSON object, có `customerId` dạng chuỗi không rỗng, `currency` thuộc `VND` hoặc `USD`, `items` là mảng có từ 1 đến 50 phần tử; mỗi item có `sku` dạng chuỗi và `quantity` là số nguyên từ 1 đến 100. Các SKU phải tồn tại và khách hàng phải được phép đặt hàng. Đây là đặc tả giả định để minh họa.

| Test ID | Đầu vào / biến thể | Lớp kiểm tra | Kết quả kỳ vọng |
|---|---|---|---|
| ORD-01 | Object JSON hợp lệ, một item hợp lệ | Cú pháp, cấu trúc, miền | Chấp nhận nếu tham chiếu nghiệp vụ hợp lệ |
| ORD-02 | Body thiếu dấu đóng `}` | Cú pháp | Từ chối lỗi JSON |
| ORD-03 | Root là array thay vì object | Cấu trúc | Từ chối sai kiểu root |
| ORD-04 | Thiếu `customerId` | Trường bắt buộc | Từ chối thiếu trường |
| ORD-05 | `customerId: null` | Nullability | Từ chối theo hợp đồng không nullable |
| ORD-06 | `currency: "EUR"` | Miền enum | Từ chối giá trị ngoài tập hỗ trợ |
| ORD-07 | `items: []` | Cardinality | Từ chối vì mảng phải có ít nhất một item |
| ORD-08 | `items` có 51 phần tử | Cardinality boundary | Từ chối vượt số phần tử tối đa |
| ORD-09 | `quantity: 1` và `quantity: 100` | Giá trị biên | Chấp nhận nếu các điều kiện khác hợp lệ |
| ORD-10 | `quantity: 0` hoặc `101` | Giá trị ngoài miền | Từ chối |
| ORD-11 | `quantity: 2.5` hoặc `"2"` | Kiểu dữ liệu | Từ chối nếu schema yêu cầu integer và không coercion |
| ORD-12 | SKU không tồn tại | Tham chiếu/ngữ nghĩa | Từ chối lỗi SKU |
| ORD-13 | Khách hàng bị khóa | Quy tắc nghiệp vụ | Từ chối theo chính sách tài khoản |
| ORD-14 | Có trường không khai báo như `unexpected` | Trường thừa | Từ chối hoặc bỏ qua đúng theo API contract |

Các test trên nên được bổ sung với đầu vào cụ thể, tiền điều kiện, mã yêu cầu, bước thực hiện và bằng chứng. Với ORD-14, expected result phải được xác nhận theo chính sách trường thừa. Với ORD-11, nếu API cho phép coercion, test phải kiểm tra giá trị sau chuyển đổi thay vì áp đặt từ chối.

## 10. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Gộp cú pháp, cấu trúc và ngữ nghĩa | Không rõ lớp nào gây lỗi và khó xác định expected result | Phân lớp kiểm tra và ghi loại lỗi cụ thể |
| Chỉ dùng ví dụ hợp lệ | Không phát hiện parser chấp nhận đầu vào sai hoặc từ chối sai | Tạo negative tests bằng cách biến đổi đầu vào hợp lệ |
| Coi đúng regex là đúng dữ liệu | Chuỗi đúng hình thức có thể không phải ngày hoặc giá trị hợp lệ | Kiểm tra giá trị lịch, miền và quy tắc nghiệp vụ |
| Bỏ qua null và trường bị thiếu | Hệ thống có thể dùng mặc định hoặc xử lý sai | Kiểm tra missing, null, empty và whitespace riêng khi khác hành vi |
| Không xác định coercion | Các lớp hoặc phiên bản có thể xử lý cùng dữ liệu khác nhau | Đặc tả chuyển đổi kiểu và kiểm tra mất thông tin |
| Chỉ kiểm tra từng trường riêng | Bỏ sót ràng buộc giữa trường và cấu trúc lồng nhau | Thêm semantic constraints và test quan hệ |
| Không xét encoding/Unicode | Dữ liệu hiển thị giống nhau nhưng so sánh hoặc lưu khác | Kiểm tra encoding và chuẩn hóa theo hợp đồng |
| Sinh grammar mà không giới hạn độ sâu | Test có thể tiêu tốn quá nhiều tài nguyên | Đặt giới hạn kích thước, độ sâu và thời gian |
| Báo cáo một con số coverage chung | Người đọc hiểu sai phần đã được kiểm tra | Báo cáo riêng từng tiêu chí bao phủ |

## 11. Quy trình thiết kế test từ định dạng, cấu trúc và grammar

1. **Thu thập hợp đồng đầu vào:** xác định định dạng, encoding, content type, schema, grammar và phiên bản được hỗ trợ.
2. **Lập danh mục trường và token:** ghi kiểu, tính bắt buộc, nullability, miền, độ dài, pattern, giá trị mặc định và quan hệ.
3. **Tách lớp kiểm tra:** phân biệt decoding, lexical, syntax, structure, domain, semantic và business rules.
4. **Xác định các lớp hợp lệ/không hợp lệ:** chọn giá trị đại diện, biên, dạng thiếu, null, sai kiểu, sai token và cấu trúc lồng.
5. **Sinh test từ schema/grammar:** bao phủ từng trường, production, nhánh lựa chọn, vòng lặp và mức lồng quan trọng.
6. **Tạo negative tests có kiểm soát:** xóa, thay, đảo hoặc lặp một thành phần; xác định lớp nào phải từ chối.
7. **Kiểm tra quan hệ và chuẩn hóa:** xác minh tham chiếu, ngày tháng, tổng số, Unicode, locale và quy tắc chuyển đổi.
8. **Chọn bao phủ tổ hợp theo rủi ro:** dùng pairwise/t-way hoặc test trực tiếp cho các quy tắc liên trường quan trọng.
9. **Ghi expected result và bằng chứng:** nêu phản hồi, mã lỗi, vị trí lỗi nếu có, trạng thái dữ liệu và tác động phụ.
10. **Truy vết và duy trì:** liên kết test với schema/grammar version và yêu cầu; cập nhật khi hợp đồng đầu vào thay đổi.

Trước khi kết thúc thiết kế, hãy tự kiểm tra:

- Đã phân biệt định dạng, cú pháp, cấu trúc, miền dữ liệu và ngữ nghĩa chưa?
- Mọi trường bắt buộc, tùy chọn và nullable có test tương ứng chưa?
- Kiểu, độ dài, cardinality và giá trị biên có được kiểm tra chưa?
- Các luật và nhánh grammar có đại diện chưa?
- Đã kiểm tra cấu trúc lồng, token thiếu, token thừa và token sai thứ tự chưa?
- Các ràng buộc liên trường và tham chiếu nghiệp vụ có test chưa?
- Encoding, Unicode, locale và chuẩn hóa có ảnh hưởng đến đầu vào không?
- Expected result xác định rõ lớp từ chối và phản hồi quan sát được chưa?
- Tiêu chí bao phủ và giới hạn còn lại đã được ghi rõ chưa?

## 12. Kết luận

Thiết kế test từ định dạng, cấu trúc và ngữ pháp bắt đầu bằng việc xác định hệ thống chấp nhận cách biểu diễn nào, cấu trúc nào và giá trị nào. Cú pháp xác định cách viết; schema xác định hình dạng và kiểu; miền dữ liệu xác định giá trị được phép; ngữ nghĩa và quy tắc nghiệp vụ xác định dữ liệu có hợp lý trong ngữ cảnh hay không.

Hãy tạo test hợp lệ từ từng luật và trường, tạo test không hợp lệ bằng cách biến đổi có chủ đích, kiểm tra biên và quan hệ giữa các trường, đồng thời chọn tiêu chí bao phủ phù hợp. Khi mỗi test có đầu vào tái lập, lớp kiểm tra, kết quả kỳ vọng và liên kết tới phiên bản hợp đồng, nhóm có thể phát hiện lỗi phân tích dữ liệu sớm và duy trì bộ test khi định dạng thay đổi.
