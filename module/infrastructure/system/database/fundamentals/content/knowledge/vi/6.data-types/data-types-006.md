# Unicode, bộ mã ký tự và quy tắc đối chiếu chuỗi (collation)

Một cửa hàng lưu tên khách hàng là **“Nguyễn Thị Hòa”**, nhưng khi tìm **“Nguyen Thi Hoa”** hệ thống không trả kết quả. Một bảng khác cho phép tạo hai tài khoản có tên nhìn giống hệt nhau; ở hệ thống mới, hai tên đó lại bị coi là trùng. Khi xuất dữ liệu sang CSV, chữ **“Tiếng Việt”** biến thành chuỗi ký tự khó đọc.

Ba hiện tượng trên có thể liên quan đến những lớp xử lý văn bản khác nhau: **Unicode xác định ký tự**, **bộ mã ký tự và cách mã hóa xác định cách ký tự được biểu diễn thành byte**, còn **collation quy định cách so sánh hoặc sắp xếp chuỗi trong một ngữ cảnh**. Ngoài ra, **chuẩn hóa Unicode (normalization)** ảnh hưởng đến việc hai chuỗi trông giống nhau có cùng biểu diễn ký tự hay không.

Hiểu các lớp này giúp lựa chọn kiểu dữ liệu văn bản, thiết kế khóa và ràng buộc duy nhất, viết truy vấn SQL, xây chỉ mục tìm kiếm, nhập xuất dữ liệu và vận hành cơ sở dữ liệu an toàn với tiếng Việt lẫn nhiều ngôn ngữ khác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **ký tự**, **điểm mã Unicode**, **đơn vị mã**, **byte** và **ký tự người dùng cảm nhận**.
- Giải thích vai trò của Unicode, UTF-8, UTF-16, charset và collation.
- Nhận biết hai dạng Unicode có thể hiển thị giống nhau và biết khi nào cần áp dụng **NFC/NFD**.
- Dự đoán tác động của collation có hoặc không phân biệt hoa–thường, dấu và ngôn ngữ đến `WHERE`, `ORDER BY`, `UNIQUE` và chỉ mục.
- Lựa chọn chính sách lưu và so sánh tên hiển thị, mã tài khoản, mã nghiệp vụ và dữ liệu nhập từ hệ thống khác.
- Đề xuất các bước xử lý lỗi chữ tiếng Việt, sai thứ tự sắp xếp và thay đổi collation mà không làm sai dữ liệu hiện có.

## 2. Tình huống xuyên suốt: một hệ thống khách hàng đa ngôn ngữ

Giả sử một ứng dụng bán hàng có các trường:

| Trường | Dữ liệu ví dụ | Nhu cầu nghiệp vụ |
|---|---|---|
| `display_name` | `Nguyễn Thị Hòa` | Hiển thị đúng tên người dùng đã cung cấp. |
| `account_code` | `KH-001-A` | Định danh chính xác, không trùng theo chính sách mã. |
| `search_name` (nếu có) | Dạng phục vụ tìm kiếm của tên | Cho phép tìm kiếm thuận tiện theo chính sách đã chọn. |
| `notes` | `Giao hàng sau 18 giờ – gọi trước.` | Giữ nguyên nội dung và dấu câu. |

Người dùng yêu cầu bốn thao tác khác nhau:

1. **Lưu:** chữ `Đ`, `ă`, `ơ` và emoji phải được lưu và đọc lại đúng.
2. **Tìm kiếm:** nhập `hoa` có nên khớp `Hòa` không? Nhập `Nguyen` có khớp `Nguyễn` không?
3. **So sánh:** hai mã `KH-001-A` và `kh-001-a` có được coi là một mã?
4. **Sắp xếp:** danh sách tên cần theo thứ tự tiếng Việt hay theo mã số ký tự?

Không thể giải quyết cả bốn yêu cầu bằng một câu “chọn UTF-8”. UTF-8 xử lý **cách mã hóa**, trong khi **ý nghĩa bằng nhau, tìm kiếm và sắp xếp** còn tùy collation và quy tắc ứng dụng.

## 3. Bốn tầng khái niệm cần phân biệt

| Tầng | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Unicode** | “Đang nói đến ký tự/điểm mã nào?” | Chữ `đ` có điểm mã `U+0111`. |
| **Character encoding (mã hóa ký tự)** | “Biến chuỗi điểm mã thành các đơn vị lưu/truyền thế nào?” | UTF-8 biểu diễn `đ` bằng hai byte. |
| **Normalization (chuẩn hóa Unicode)** | “Những cách biểu diễn Unicode tương đương được đưa về dạng nào?” | `é` có dạng tiền hợp thành và dạng `e` + dấu sắc kết hợp. |
| **Collation (quy tắc đối chiếu chuỗi)** | “Hai chuỗi so sánh, bằng nhau hoặc đứng trước/sau nhau theo quy tắc gì?” | Có thể coi `Hòa` và `Hoa` khác nhau hoặc tương đương trong một kiểu so sánh. |

Bốn tầng liên quan nhau nhưng không thay thế nhau. **Đúng encoding không bảo đảm đúng collation; đúng collation cũng không tự động sửa dữ liệu đã bị đọc sai encoding.**

### 3.1. Ký tự, điểm mã và byte

Unicode gán **điểm mã (code point)** cho nhiều loại ký tự. Điểm mã thường được viết ở dạng `U+XXXX`, ví dụ:

| Ký tự | Điểm mã | UTF-8 (số byte) |
|---|---|---:|
| `A` | `U+0041` | 1 |
| `đ` | `U+0111` | 2 |
| `ắ` | `U+1EAF` | 3 |
| `😀` | `U+1F600` | 4 |

Bảng trên dùng **các ký tự đơn có một điểm mã**. Một chuỗi hiển thị như **“é”** cũng có thể được tạo bằng **hai điểm mã**: `U+0065` (chữ `e`) và `U+0301` (dấu sắc kết hợp), dù người đọc thấy một chữ có dấu.

Trong UTF-8, các điểm mã Unicode được mã hóa bằng chuỗi byte có độ dài thay đổi. Với UTF-16, nhiều điểm mã phổ biến dùng một **đơn vị mã 16 bit**, còn các điểm mã ngoài mặt phẳng đa ngôn ngữ cơ bản như nhiều emoji cần **cặp surrogate** gồm hai đơn vị mã 16 bit. UTF-16 còn có vấn đề **thứ tự byte** khi lưu/truyền ở dạng byte, thường được biểu thị bằng UTF-16LE hoặc UTF-16BE.

**Không được đánh đồng “một chữ nhìn thấy”, “một code point”, “một đơn vị mã” và “một byte”.** Bốn đại lượng có thể khác nhau.

### 3.2. Ký tự người dùng nhìn thấy (grapheme cluster)

Một đơn vị mà người dùng cảm nhận khi gõ hoặc xóa có thể gồm nhiều code point; thuật ngữ thường dùng là **grapheme cluster**. Ví dụ, một chữ có dấu kết hợp hoặc một emoji tạo thành từ nhiều code point vẫn có thể được hiển thị như một hình duy nhất.

Điều này ảnh hưởng đến:

- **Giới hạn độ dài:** “tối đa 50 ký tự” cần làm rõ là 50 byte, code point, grapheme cluster hay đơn vị theo cách DBMS đếm.
- **Cắt chuỗi:** cắt giữa base character và dấu kết hợp có thể làm chữ hiển thị sai.
- **Di chuyển con trỏ/xóa ký tự:** không nên mặc định mỗi lần xóa chỉ là bỏ một byte.
- **Tìm kiếm:** thứ tự và số lượng byte không đủ mô tả thứ người dùng coi là “một chữ”.

Hàm đo độ dài ở các DBMS khác nhau có thể đếm **byte** hoặc **ký tự theo định nghĩa của hệ**. Ngay cả hàm “đếm ký tự” cũng chưa chắc đếm grapheme cluster. Cần kiểm tra tài liệu của DBMS/driver trước khi dựa vào độ dài chuỗi để thực thi quy tắc nghiệp vụ.

## 4. Unicode, charset và các dạng mã hóa ký tự

### 4.1. Unicode là hệ thống mã ký tự, UTF-8 là cách mã hóa

**Unicode** đưa ra hệ thống điểm mã và nhiều quy tắc xử lý văn bản. **UTF-8** là một cách mã hóa các điểm mã Unicode thành byte. **UTF-16** là cách mã hóa khác. Hai chuỗi byte UTF-8 và UTF-16 có thể cùng biểu diễn **một chuỗi Unicode**.

Một số DBMS dùng khái niệm **character set (charset)** để chỉ tập ký tự và cơ chế mã hóa hỗ trợ cho cột hoặc kết nối. Tên charset có thể gắn với UTF-8 hoặc các bộ mã khác theo sản phẩm. Vì thế, **không suy ra cấu hình thực từ tên trường dữ liệu**; cần kiểm tra tài liệu và cấu hình của hệ quản trị.

Ví dụ phổ biến:

- Trong PostgreSQL, một cơ sở dữ liệu có `server_encoding = UTF8` sẽ dùng UTF-8 để lưu văn bản ở phía server, còn `client_encoding` quyết định cách chuyển mã trong giao tiếp với client.
- Trong MySQL 8.x, charset `utf8mb4` dùng để lưu Unicode theo UTF-8 với tối đa bốn byte trên một code point. Tên charset cũ `utf8`/`utf8mb3` có thể là một biến thể giới hạn ba byte và không biểu diễn đủ các ký tự như nhiều emoji; cần kiểm tra phiên bản và cấu hình cụ thể.
- Trong SQL Server, `NVARCHAR` lưu Unicode theo cách biểu diễn UTF-16; một số phiên bản/collation hỗ trợ UTF-8 cho `VARCHAR`. Không thể suy luận rằng tất cả DBMS đều dùng cùng kiểu cột cho Unicode.

Vì vậy, khi trao đổi về lựa chọn kiểu dữ liệu, hãy nêu rõ **DBMS, phiên bản, encoding và kiểu cột**, thay vì áp dụng một quy tắc cú pháp SQL cho mọi hệ.

### 4.2. Đường đi của một chuỗi từ ứng dụng tới cơ sở dữ liệu

```mermaid
flowchart LR
    U["Người dùng gõ: Nguyễn Thị Hòa"] --> A["Ứng dụng giữ chuỗi Unicode"]
    A --> D["Driver / giao thức kết nối"]
    D --> E["Encoding của kết nối và DBMS"]
    E --> S[("Cột văn bản trong database")]
    S --> Q["So sánh / ORDER BY theo collation"]
    Q --> R["Kết quả trả về ứng dụng"]
```

Các điểm có thể gây lỗi:

- Ứng dụng **đọc byte UTF-8 như một encoding khác** và tạo ra chuỗi sai ngay từ đầu.
- Tệp CSV có nội dung UTF-8 nhưng công cụ nhập dữ liệu dùng bộ mã khác.
- Driver hoặc kết nối khai báo encoding không phù hợp, gây chuyển mã sai hoặc từ chối ký tự.
- Cột dữ liệu dùng kiểu/charset không biểu diễn được các ký tự dự kiến.
- Dữ liệu lưu đúng nhưng collation được chọn cho so sánh/sắp xếp không phù hợp.

**Đừng xử lý lỗi encoding bằng cách tự động thay đổi collation.** Collation chỉ ảnh hưởng cách các giá trị được so sánh/sắp xếp theo cơ chế DBMS, không sửa byte đã bị giải mã sai thành ký tự khác.

### 4.3. Tại sao dữ liệu tiếng Việt bị “vỡ chữ”?

Giả sử một tệp chứa byte UTF-8 của `Tiếng Việt` nhưng chương trình đọc theo một bộ mã khác. Văn bản có thể hiển thị thành các tổ hợp ký tự như `Tiáº¿ng Viá»‡t`. Đây là ví dụ **mojibake** — ký tự rác do không thống nhất cách mã hóa/giải mã.

Quy trình xử lý nên bắt đầu từ **nguồn byte gốc**:

1. Xác định tệp, giao thức hoặc cột nào chứa dữ liệu hỏng.
2. Kiểm tra encoding mà **nguồn ghi** thực sự dùng và encoding mà **bên đọc** đang giả định.
3. Phân biệt **dữ liệu gốc vẫn còn đúng byte** với **dữ liệu đã bị chuyển mã sai rồi lưu đè**.
4. Thử cách giải mã/chuyển mã trên **bản sao dữ liệu**, so sánh với chuỗi chuẩn, rồi mới lên kế hoạch chuyển đổi có kiểm chứng.
5. Đảm bảo các bước xuất/nhập tiếp theo thống nhất encoding, không chỉ sửa kết quả hiển thị tạm thời.

Không nên áp dụng hàng loạt lệnh `REPLACE` các ký tự lạ để “chữa tiếng Việt” khi chưa biết lỗi xảy ra ở đâu: cách sửa này có thể làm mất dữ liệu gốc và phá hỏng những chuỗi vốn đã đúng.

## 5. Chuẩn hóa Unicode: cùng hình thức, khác chuỗi điểm mã

### 5.1. Vì sao có nhiều cách biểu diễn cùng ký tự?

Unicode cho phép một số ký tự có dấu được biểu diễn dưới dạng **ký tự tiền hợp thành** hoặc **chuỗi ký tự cơ sở và dấu kết hợp**.

Ví dụ:

| Hình thức | Chuỗi điểm mã | Trình bày |
|---|---|---|
| Tiền hợp thành | `U+00E9` | `é` |
| Phân rã | `U+0065 U+0301` | `e` + dấu sắc kết hợp, hiển thị gần như `é` |
| Tiền hợp thành cho `ắ` | `U+1EAF` | `ắ` |
| Phân rã cho `ắ` | `U+0061 U+0306 U+0301` | `a` + dấu breve + dấu sắc |

Hai biểu diễn tương đương về mặt chuẩn hóa có thể **khác dãy code point và byte**. Nếu ứng dụng so sánh byte thuần túy, chúng khác nhau; nếu xử lý chuẩn hóa hoặc collation hỗ trợ tương đương phù hợp, chúng có thể được coi là tương đương.

### 5.2. NFC, NFD, NFKC và NFKD

| Dạng | Ý nghĩa chính | Cách sử dụng cần lưu ý |
|---|---|---|
| **NFD** | Phân rã chuẩn tắc (*canonical decomposition*). | Thuận tiện cho một số tác vụ xử lý ký tự và dấu kết hợp. |
| **NFC** | Phân rã chuẩn tắc rồi hợp thành theo quy tắc Unicode. | Lựa chọn phổ biến để chuẩn hóa văn bản đầu vào mà vẫn bảo toàn tương đương chuẩn tắc. |
| **NFKD** | Phân rã cả những dạng tương thích (*compatibility decomposition*). | Có thể làm mất các khác biệt ký tự quan trọng theo nghiệp vụ. |
| **NFKC** | Phân rã tương thích rồi hợp thành. | Hữu ích trong một số chính sách định danh/tìm kiếm, nhưng phải đánh giá tác động đến ý nghĩa dữ liệu. |

Ví dụ, **NFKC** có thể làm một số ký tự tương thích như `①` chuyển về chuỗi có ý nghĩa tương tự `1`. Vì thế, **không nên áp dụng NFKC cho mọi trường dữ liệu chỉ vì muốn “chuẩn hóa Unicode”**. Tên pháp lý, mã được cấp từ hệ khác, văn bản người dùng nhập và chuỗi có ý nghĩa bảo toàn hình thức có thể có nhu cầu khác nhau.

Chuẩn hóa Unicode **không phải** phép xóa dấu tiếng Việt, chuyển tất cả thành chữ thường, hoặc dịch ngôn ngữ. NFC không biến `Hòa` thành `Hoa`, cũng không tự quyết định `An` và `an` bằng nhau.

### 5.3. Chính sách chuẩn hóa trong hệ thống

Một chính sách có thể là:

- Chuẩn hóa **NFC** khi tiếp nhận các chuỗi do ứng dụng quản lý, trước khi tính khóa tìm kiếm hoặc kiểm tra trùng, nếu phù hợp với hợp đồng dữ liệu.
- Lưu bản **hiển thị** theo nhu cầu nghiệp vụ; nếu cần, tạo thêm **khóa tra cứu chuẩn hóa** và ghi rõ quy tắc sinh khóa.
- Áp dụng cùng quy tắc cho giao diện, API, nhập liệu, xử lý batch và các dịch vụ sử dụng chung dữ liệu.
- Khi đổi chính sách của dữ liệu đang tồn tại, phát hiện va chạm trước khi cập nhật chỉ mục/khóa duy nhất.

**Lưu ý:** một DBMS hoặc collation có thể tự xử lý một số dạng tương đương khi so sánh, nhưng không thể mặc định mọi DBMS đều chuẩn hóa nội dung **khi lưu**. Cần phân biệt **giá trị gốc**, **kết quả chuẩn hóa** và **quy tắc so sánh**.

## 6. Collation: quy tắc so sánh và sắp xếp chuỗi

### 6.1. Collation quyết định điều gì?

**Collation** là tập quy tắc giúp DBMS so sánh hoặc sắp xếp chuỗi. Trong các hệ quản trị khác nhau, collation có thể ảnh hưởng đến:

- **Thứ tự sắp xếp** của `ORDER BY`.
- **Quan hệ bằng nhau và thứ tự** khi dùng `=`, `<`, `>`, `DISTINCT` hoặc `GROUP BY`, tùy DBMS và loại collation.
- **Khóa duy nhất (UNIQUE)** của cột văn bản, nếu DBMS dùng ngữ nghĩa so sánh của collation khi kiểm tra trùng.
- **Chỉ mục** và khả năng sử dụng chỉ mục khi truy vấn có phép so sánh chuỗi.

Các quy tắc thường phụ thuộc **ngôn ngữ/vùng (locale)** và các mức độ phân biệt khác nhau. Chẳng hạn, một cách sắp xếp theo tiếng Việt có thể cần xử lý chữ `đ`, các nguyên âm có dấu và biến thể dấu thanh phù hợp với thứ tự tiếng Việt, thay vì chỉ sắp theo số của code point.

**Không có một “thứ tự Unicode duy nhất” phù hợp cho mọi ngôn ngữ.** Thứ tự code point hoặc byte khác với thứ tự từ điển theo ngôn ngữ.

### 6.2. Phân biệt hoa–thường và dấu

Hai thuộc tính thường gặp của collation là:

- **Case-sensitive (CS):** có phân biệt chữ hoa và chữ thường; **case-insensitive (CI):** có thể coi các biến thể hoa/thường tương đương.
- **Accent-sensitive (AS):** có phân biệt dấu; **accent-insensitive (AI):** có thể bỏ qua một số khác biệt dấu khi so sánh.

Ví dụ về **ý định so sánh**, không phải kết quả được bảo đảm giống nhau trong mọi DBMS:

| Hai chuỗi | So sánh phân biệt dấu và hoa/thường | So sánh không phân biệt hoa/thường | So sánh không phân biệt dấu |
|---|---|---|---|
| `An` – `an` | Khác | Có thể bằng | Vẫn có thể khác nếu còn phân biệt hoa/thường |
| `Hoa` – `Hòa` | Khác | Vẫn khác nếu phân biệt dấu | Có thể bằng |
| `Hòa` – `hòa` | Khác | Có thể bằng | Còn tùy quy tắc phân biệt hoa/thường |
| `đ` – `d` | Khác | Thường vẫn khác chỉ vì chuyển hoa/thường | Phụ thuộc ngôn ngữ và bộ quy tắc đối chiếu cụ thể |
| `é` tiền hợp thành – `e` + dấu sắc kết hợp | Khác nếu so theo code point thô | Chưa đủ kết luận | Có thể tương đương nếu collation hỗ trợ |

Các nhãn `CI`/`AI` thường xuất hiện trong tên collation của một số DBMS, nhưng **không được dự đoán chính xác mọi cặp ký tự chỉ từ hậu tố đó**. Ví dụ, cách coi chữ `đ` so với `d` là khác nhau hay tương đương có thể phụ thuộc ngôn ngữ và bộ quy tắc collation. Với dữ liệu tiếng Việt, phải kiểm thử những cặp có dấu điển hình thay vì suy luận rằng “bỏ dấu” nghĩa là bỏ mọi dấu và mọi nét chữ.

### 6.3. So sánh nhị phân và so sánh ngôn ngữ

Có hai hướng thường được nhắc đến:

1. **So sánh nhị phân hoặc theo thứ tự mã ký tự:** nhấn mạnh sự khác nhau về biểu diễn; phù hợp với những định danh phải phân biệt rõ các dạng ký tự theo quy tắc hệ thống. Cơ chế chính xác của “binary collation” khác nhau theo DBMS; không đồng nhất tuyệt đối với phép so từng byte trong mọi bối cảnh.
2. **So sánh ngôn ngữ (linguistic collation):** dựa trên quy tắc thứ tự và mức phân biệt theo ngôn ngữ hoặc chuẩn đối chiếu Unicode. Thích hợp cho danh sách tên hiển thị hoặc tìm kiếm mang tính ngôn ngữ.

Đối với cột `display_name`, một collation ngôn ngữ có thể giúp sắp xếp hợp lý hơn. Đối với `account_code`, doanh nghiệp có thể cần một chính sách xác định chính xác mã nào trùng, độc lập với cách người dùng cảm nhận chữ cái. **Không nên gán chung một collation cho mọi cột mà không xét ý nghĩa**.

### 6.4. Collation có phạm vi áp dụng

Tùy sản phẩm DBMS, collation có thể được đặt hoặc kế thừa ở nhiều cấp như **server, database, schema, bảng, cột, biểu thức truy vấn hoặc kết nối**. Thứ tự ưu tiên và khả năng ghi đè khác nhau giữa các DBMS.

Ví dụ, hai cột cùng kiểu `VARCHAR` có thể dùng collation khác nhau:

- `display_name`: sắp xếp/tìm theo ngôn ngữ phù hợp, có thể không phân biệt hoa/thường.
- `account_code`: so sánh theo mã định danh, áp dụng quy tắc phân biệt chính xác đã được xác nhận.

Cũng có thể dùng collation riêng trong một truy vấn `ORDER BY`; tuy nhiên, đổi collation ở thời điểm truy vấn có thể ảnh hưởng khả năng sử dụng chỉ mục sẵn có và kết quả phân trang. Cần đo trước khi dùng cho luồng có dữ liệu lớn.

## 7. Ví dụ SQL trong các DBMS cụ thể

**SQL không có một cách khai báo charset/collation hoàn toàn thống nhất giữa các sản phẩm.** Các ví dụ dưới đây được gắn tên DBMS để tránh hiểu nhầm thành cú pháp dùng chung.

### 7.1. MySQL 8.x: charset và collation trên từng cột

Một ví dụ minh họa:

```sql
-- MySQL 8.x
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,

    display_name VARCHAR(160)
        CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci
        NOT NULL,

    account_code VARCHAR(48)
        CHARACTER SET utf8mb4 COLLATE utf8mb4_bin
        NOT NULL,

    UNIQUE KEY uq_customers_account_code (account_code)
);
```

Phân tích:

- `utf8mb4` cho phép lưu chuỗi Unicode bằng UTF-8, gồm các ký tự ngoài mặt phẳng cơ bản như nhiều emoji.
- `utf8mb4_0900_ai_ci` là một collation của MySQL 8, với quy tắc không phân biệt dấu và chữ hoa/thường theo Unicode Collation Algorithm được sản phẩm hỗ trợ. Điều này có thể hữu ích cho **tìm kiếm tên**, nhưng không bảo đảm thứ tự riêng của tiếng Việt nếu chưa chọn đúng locale.
- `utf8mb4_bin` có ngữ nghĩa so sánh nhị phân theo charset của MySQL; dùng ở đây để **phân biệt mã theo quy tắc kỹ thuật**. Cần lưu ý các chi tiết như khoảng trắng cuối chuỗi, normalization và phiên bản collation; đừng tự động coi nó là bộ so sánh byte tuyệt đối cho mọi tình huống.
- `UNIQUE` bảo vệ `account_code` khỏi trùng theo **ngữ nghĩa so sánh của collation được dùng**. Nếu yêu cầu mã không cho phép hai cách mã hóa trông giống nhau, ứng dụng còn phải xác định chính sách normalization và bộ ký tự hợp lệ.

Dữ liệu mẫu:

```sql
INSERT INTO customers (customer_id, display_name, account_code)
VALUES
    (1, 'Nguyễn Thị Hòa', 'KH-001-A'),
    (2, 'Nguyen Thi Hoa', 'KH-001-a');

SELECT customer_id, display_name
FROM customers
ORDER BY display_name;
```

Hai mã `KH-001-A` và `KH-001-a` có thể cùng tồn tại vì khác chữ hoa/thường theo collation đã chọn cho mã. **Nếu nghiệp vụ muốn coi chúng là một**, phải đổi chính sách định danh trước khi đưa vào vận hành, thay vì hi vọng DBMS tự đoán ý định.

Có thể kiểm tra cấu hình của kết nối/DBMS:

```sql
-- MySQL 8.x: xem nhóm thiết lập liên quan tới charset và collation
SHOW VARIABLES LIKE 'character_set_%';
SHOW VARIABLES LIKE 'collation_%';
```

Các giá trị trả về cần được phân tích theo **kết nối đang dùng**. Không nên chỉ đọc cấu hình server rồi kết luận tất cả ứng dụng, tệp nhập và cột dữ liệu đều đồng nhất.

### 7.2. PostgreSQL: encoding và collation của môi trường

Ví dụ kiểm tra encoding:

```sql
-- PostgreSQL
SHOW server_encoding;
SHOW client_encoding;
```

PostgreSQL cho phép khai báo collation ở cột hoặc dùng trong biểu thức truy vấn. Ví dụ về **mẫu cú pháp**:

```sql
-- PostgreSQL: thay <ten_collation> bằng collation thật
-- đã được kiểm tra là có trên hệ thống, chẳng hạn
-- một collation ICU cho locale phù hợp khi được cài đặt.
SELECT display_name
FROM customers
ORDER BY display_name COLLATE "<ten_collation>";
```

Khối trên **không chạy nguyên dạng**: `<ten_collation>` là chỗ cần thay và dấu nháy kép định danh tên collation. PostgreSQL có những collation được cung cấp bởi môi trường và, khi hỗ trợ, ICU; tên và ngữ nghĩa phải kiểm tra trong hệ cụ thể. Cách kiểm tra danh sách trên môi trường có thể dùng:

```sql
-- PostgreSQL
SELECT collname, collprovider
FROM pg_collation
ORDER BY collname;
```

Ở nhiều hệ DBMS, collation mặc định hoặc collation có so sánh “xác định” (*deterministic*) có thể xử lý tương đương Unicode khác với collation không xác định (*nondeterministic*). **Không nên mặc định `=` sẽ coi hai dạng Unicode khác byte là bằng nhau chỉ vì cùng hiển thị giống nhau.** Hãy kiểm thử truy vấn bằng dữ liệu thật và cấu hình thật.

### 7.3. Truy vấn minh họa và kết quả không thể suy ra chỉ từ SQL

Xem các câu lệnh khái quát:

```sql
SELECT customer_id, display_name
FROM customers
WHERE display_name = :name_input;

SELECT customer_id, display_name
FROM customers
ORDER BY display_name;

CREATE UNIQUE INDEX uq_users_login_name
ON users (login_name);
```

Những câu SQL này có thể trông giống nhau giữa các DBMS, nhưng:

- `=` có thể phân biệt hoặc không phân biệt hoa/thường, dấu và một số khác biệt ký tự.
- `ORDER BY` có thể trả thứ tự khác nhau nếu collation/locale khác nhau.
- `UNIQUE` có thể coi hai tên trùng theo ngữ nghĩa collation trong một hệ nhưng cho phép cả hai trong hệ khác.

Đối với khóa đăng nhập, **định nghĩa chính sách “trùng” quan trọng hơn chọn mặc định kỹ thuật**. Ví dụ, nếu hệ thống muốn `Anh` và `anh` là một tên đăng nhập, phải xác định chính sách case folding, normalization và quy tắc kiểm tra trùng, rồi dùng cơ chế dữ liệu bảo đảm đúng cả khi có nhiều yêu cầu đăng ký đồng thời.

## 8. Ảnh hưởng đến khóa, ràng buộc, chỉ mục và truy vấn

### 8.1. Cột hiển thị và cột định danh có nhiệm vụ khác nhau

Một tên người dùng có thể có dấu, khoảng trắng và biến thể cách viết. Tên hiển thị **không nên mặc định là khóa chính**. Thiết kế thông dụng là:

```text
customers
  customer_id        -> khóa chính ổn định
  display_name       -> tên người dùng cung cấp
  account_code       -> mã định danh nghiệp vụ nếu có
  search_name        -> khóa tìm kiếm dẫn xuất nếu nghiệp vụ cần
```

- `customer_id` là định danh ổn định, thường dùng trong quan hệ khóa ngoại.
- `display_name` được giữ để hiển thị trung thực và có thể thay đổi.
- `account_code` có chính sách rõ ràng về chữ hoa, dấu, định dạng, chuẩn hóa và điều kiện duy nhất.
- `search_name` nếu được dùng phải có **thuật toán tạo nhất quán** ở mọi nơi nhập/sửa, kế hoạch cập nhật khi thay đổi thuật toán, và tránh coi nó là dữ liệu gốc.

Để bảo vệ tên đăng nhập không trùng, chỉ kiểm tra trước bằng `SELECT` là **chưa đủ khi có yêu cầu đồng thời**: hai tiến trình có thể cùng thấy tên chưa tồn tại rồi cùng ghi. Cần ràng buộc duy nhất hoặc cơ chế giao dịch tương đương theo đúng quy tắc so sánh.

### 8.2. Đổi collation có thể đổi kết quả của UNIQUE

Giả sử một bảng từng cho phép `Hoa` và `Hòa` là hai giá trị khác nhau. Nếu đổi sang collation không phân biệt dấu, **hai giá trị có thể trở thành tương đương** theo quy tắc mới. Khi đó việc tạo hoặc xây lại chỉ mục `UNIQUE` có thể thất bại vì dữ liệu đang có xung đột.

Tương tự, đổi từ so sánh phân biệt hoa/thường sang không phân biệt hoa/thường có thể làm `An` và `an` thành hai giá trị trùng. Quy trình migration phải **phát hiện và giải quyết xung đột** trước khi áp dụng ràng buộc mới.

### 8.3. Chỉ mục không hoàn toàn độc lập với collation

Một chỉ mục B-tree trên chuỗi sử dụng một **thứ tự so sánh**. Thay collation trong truy vấn, dùng hàm `LOWER()` hoặc chuẩn hóa bằng một biểu thức khác có thể khiến DBMS **không sử dụng được chỉ mục hiện có cho dạng truy vấn đó**, tùy sản phẩm và kế hoạch thực thi.

Có thể cần:

- Chỉ mục phù hợp với **collation thực tế** của truy vấn.
- Chỉ mục biểu thức hoặc cột dẫn xuất cho **khóa tìm kiếm chuẩn hóa** nếu DBMS và kiến trúc hỗ trợ.
- Chỉ mục/ngôn ngữ tìm kiếm chuyên dụng khi cần xử lý dấu, tách từ, lỗi chính tả hoặc gần đúng.
- Kiểm tra kế hoạch truy vấn trước và sau thay đổi (`EXPLAIN` hoặc công cụ tương đương).

**Collation không đồng nghĩa full-text search.** Một collation có thể quyết định hai chuỗi so sánh thế nào, nhưng việc tìm từ viết sai, tìm từng từ trong đoạn văn, gợi ý từ khóa hoặc bỏ dấu theo quy tắc riêng thường đòi hỏi một lớp tìm kiếm khác.

### 8.4. Thay đổi phiên bản bộ quy tắc collation

Một số DBMS dùng thư viện hoặc dữ liệu đối chiếu từ hệ điều hành/ICU. Sau khi nâng cấp DBMS, hệ điều hành hoặc ICU, quy tắc thứ tự ký tự có thể thay đổi. Điều đó có thể ảnh hưởng **chỉ mục đã xây**, kết quả so sánh hoặc thứ tự phân trang.

Đối với cơ sở dữ liệu cần nâng cấp, đội vận hành phải kiểm tra cảnh báo phiên bản collation và quy trình làm mới chỉ mục/metadata theo hướng dẫn của DBMS. **Không tự ý đổi collation trong môi trường sản xuất mà chưa kiểm tra dữ liệu và kế hoạch phục hồi.**

## 9. Các tình huống tiếng Việt cần quyết định rõ

### 9.1. Tìm tên không dấu có phải luôn đúng?

Khách tên `Hòa` có thể muốn được tìm thấy khi người khác gõ `Hoa`. Với **tìm kiếm hỗ trợ người dùng**, cách khớp không dấu có thể hữu ích. Nhưng `Hoa` và `Hòa` **không phải cùng một tên pháp lý**; dùng so sánh bỏ dấu để gộp danh tính hoặc ràng buộc tên duy nhất sẽ gây lỗi nghiệp vụ.

Nên phân biệt:

- **Hiển thị và lưu bản gốc:** bảo toàn tên được cung cấp.
- **Tìm kiếm:** có thể hỗ trợ cách gõ thiếu dấu, kết hợp thứ tự ưu tiên kết quả.
- **Định danh:** dựa trên mã ổn định hoặc thông tin đã xác thực thay vì suy đoán tên giống nhau.

### 9.2. Viết hoa, viết thường và ngôn ngữ

Không phải mọi phép chuyển chữ thường đều tương ứng một-một theo mọi ngôn ngữ. Ví dụ, một số chữ trong tiếng Thổ Nhĩ Kỳ có quy tắc chữ `I`/`i` khác với cách chuyển hoa/thường thông thường trong tiếng Anh. **Case folding** phục vụ so sánh không phân biệt hoa/thường khác với thao tác hiển thị chữ thường đơn giản.

Đối với hệ có nhiều ngôn ngữ, hãy chọn locale và thuật toán theo phạm vi yêu cầu; không dùng mặc định vùng máy chủ cho mọi người dùng.

### 9.3. Ký tự nhìn giống nhau nhưng không giống nhau

Một số chữ thuộc các hệ chữ khác nhau có hình thức rất gần nhau, ví dụ **Latin `A`** và **Cyrillic `А`**. Chuẩn hóa NFC **không khiến mọi ký tự nhìn giống nhau trở thành một**. Đây là rủi ro khi dùng tên hiển thị làm tên đăng nhập, đường dẫn hoặc mã được cấp quyền.

Với định danh nhạy cảm, cần một chính sách ký tự được phép, kiểm tra trùng, cơ chế nhận diện và xác thực riêng. Không nên tùy tiện thay thế mọi ký tự “giống” vì có thể làm sai tên thật của người dùng.

### 9.4. Dữ liệu từ CSV, API và ứng dụng cũ

Một luồng nhập dữ liệu thường có nhiều điểm cấu hình:

```text
Tệp/API bên ngoài
   -> xác định encoding và định dạng
   -> giải mã thành chuỗi Unicode
   -> kiểm tra dữ liệu và chính sách normalization
   -> truyền qua driver/connection
   -> lưu vào cột với charset và collation đã chọn
   -> truy vấn, sắp xếp, xuất dữ liệu
```

Nếu dữ liệu cũ dùng bộ mã khác, cần **chuyển đổi encoding một lần theo kế hoạch** và kiểm tra kết quả. Không thể “bật UTF-8” ở tầng cơ sở dữ liệu rồi mong mọi tệp cũ tự biến thành Unicode chính xác.

## 10. Quy trình chọn chính sách chuỗi cho một hệ thống

Đối với từng nhóm thuộc tính văn bản, nên làm theo các bước sau.

1. **Xác định ý nghĩa:** đây là tên hiển thị, văn bản tự do, mã kỹ thuật, mã nghiệp vụ, địa chỉ, hay khóa đăng nhập?
2. **Chọn khả năng biểu diễn ký tự:** mọi ngôn ngữ/ký tự nào có thể xuất hiện? Kiểu dữ liệu, charset của DBMS, driver và tệp nhập phải lưu được chúng.
3. **Định nghĩa normalization:** có cần thống nhất về NFC khi nhập và tạo khóa tìm kiếm không? Có phải bảo toàn hình thức nguyên gốc không?
4. **Định nghĩa quan hệ bằng nhau:** `An` với `an` có là một? `Hoa` với `Hòa` có là một? Chuỗi tiền hợp thành với chuỗi có dấu kết hợp có là một?
5. **Chọn collation theo thao tác:** sắp xếp tên theo ngôn ngữ gì, tìm kiếm có phân biệt dấu không, định danh cần phân biệt ở mức nào?
6. **Chọn ràng buộc và chỉ mục:** khóa chính/khóa ngoại, `UNIQUE`, điều kiện truy vấn, index phù hợp, dữ liệu nhập sai cần được báo thế nào?
7. **Kiểm thử và vận hành:** chạy bộ dữ liệu thử nhiều ngôn ngữ, xem kế hoạch thực thi, thử chuyển mã CSV, kiểm tra quy trình migration và nâng cấp phiên bản collation.

### Bộ dữ liệu kiểm thử tối thiểu

| Nhóm thử | Hai giá trị nên kiểm tra | Mục tiêu |
|---|---|---|
| Hoa/thường | `An` / `an` | Xác định quy tắc case sensitivity. |
| Dấu tiếng Việt | `Hoa` / `Hòa` | Xác định quy tắc accent sensitivity. |
| Chữ cái tiếng Việt | `d` / `đ` | Kiểm tra quy tắc ngôn ngữ thay vì suy luận chung. |
| Tương đương Unicode | `U+00E9` / `U+0065 U+0301` | Kiểm tra chuẩn hóa và ngữ nghĩa so sánh. |
| Ký tự nhiều byte | `ắ` / `😀` | Kiểm tra lưu trữ, round-trip, giới hạn độ dài. |
| Khoảng trắng | `ABC` / `ABC ` | Kiểm tra chính sách trim/padding và tính duy nhất. |
| Ký tự gần giống | Latin `A` / Cyrillic `А` | Kiểm tra an toàn định danh. |
| Nhiều ngôn ngữ | `I` / `i` / `İ` / `ı` | Kiểm tra quy tắc chuyển hoa/thường theo locale. |

**Kết quả mong đợi phải được định nghĩa theo từng trường**. Ví dụ, tên hiển thị có thể cho phép tất cả các giá trị, nhưng mã tài khoản có thể từ chối một số ký tự hoặc gộp một số cách viết sau chuẩn hóa. Sau đó mới thiết lập DBMS để bảo vệ quy tắc.

## 11. Tự kiểm tra qua tình huống

**Tình huống 1 — Chữ tiếng Việt bị sai khi nhập tệp.** Một tệp CSV hiển thị đúng trong trình soạn thảo nhưng khi import trở thành `Nguyá»…n`. Thay collation của cột sang tiếng Việt có sửa được không?

**Gợi ý:** không chắc và thường không. Trước hết cần kiểm tra byte của CSV, encoding thực tế của tệp, công cụ import và cấu hình kết nối. Collation phục vụ so sánh/sắp xếp, không phải phép khôi phục chuỗi đã giải mã sai.

**Tình huống 2 — Tên nhìn giống nhau nhưng `UNIQUE` không nhận là trùng.** Hai tên chứa ký tự `é` tiền hợp thành và chuỗi `e` + dấu sắc kết hợp. Vì sao có hệ coi chúng khác nhau?

**Gợi ý:** chuỗi có dãy code point/byte khác nhau; cách so sánh của collation hoặc DBMS có thể giữ sự khác biệt đó. Cần xác định chính sách NFC và kiểm tra ngữ nghĩa collation, không chỉ nhìn kết quả hiển thị.

**Tình huống 3 — Đổi collation khiến migration bị lỗi.** Bảng `users` đang có hai tên đăng nhập `Minh` và `minh`. Khi chuyển sang collation không phân biệt hoa/thường, chỉ mục duy nhất không tạo được. Phải làm gì?

**Gợi ý:** phân tích các cặp xung đột theo quy tắc mới, xác định chính sách đổi tên hoặc hợp nhất tài khoản có kiểm soát, bảo vệ quan hệ khóa ngoại và dữ liệu liên quan, rồi mới chuyển đổi và xây lại ràng buộc.

**Tình huống 4 — Độ dài ký tự.** Một ứng dụng giới hạn tên hiển thị 10 “ký tự” bằng cách cắt 10 byte UTF-8. Tại sao có thể cắt hỏng tên tiếng Việt?

**Gợi ý:** ký tự tiếng Việt có dấu có thể được mã hóa bằng nhiều byte; còn một chữ hiển thị có thể gồm nhiều code point. Cắt theo byte có thể rơi giữa chuỗi mã hóa hoặc dấu kết hợp. Cần xác định đơn vị độ dài mong muốn và dùng thư viện Unicode phù hợp.

**Tình huống 5 — Tìm kiếm không dấu.** Người dùng tìm `Hoa` nhưng muốn có cả `Hòa` và `Hoa` trong kết quả, trong khi hệ thống vẫn phải giữ tên pháp lý chính xác. Nên dùng một cột duy nhất làm tất cả nhiệm vụ không?

**Gợi ý:** nên tách yêu cầu **lưu bản gốc**, **tìm kiếm thân thiện** và **định danh**. Collation hoặc khóa tìm kiếm dẫn xuất có thể hỗ trợ tra cứu, nhưng không dùng kết quả bỏ dấu để khẳng định hai cá nhân là một.

**Tình huống 6 — Tối ưu truy vấn.** Sau khi sửa `WHERE name = :value` thành `WHERE LOWER(name) = LOWER(:value)`, truy vấn chậm hơn rõ rệt. Có thể có nguyên nhân gì?

**Gợi ý:** phép biến đổi ở cột có thể làm chỉ mục gốc không đáp ứng truy vấn; cần xem kế hoạch thực thi, cân nhắc collation phù hợp hoặc chỉ mục biểu thức/cột dẫn xuất được DBMS hỗ trợ. `LOWER()` không giải quyết mặc định toàn bộ khác biệt dấu và chuẩn hóa Unicode.

**Tình huống 7 — Bảo vệ mã tài khoản.** Chính sách nghiệp vụ quy định `KH-01-A` và `kh-01-a` phải được coi là trùng, nhưng tên hiển thị `An` và `an` có thể thuộc hai người khác nhau. Có thể gán cùng quy tắc cho cả hai trường không?

**Gợi ý:** không nên. Định nghĩa quy tắc bằng nhau theo **ý nghĩa từng thuộc tính**, tạo khóa mã đã chuẩn hóa hoặc dùng collation/ràng buộc phù hợp cho mã tài khoản, và giữ tên hiển thị như dữ liệu người dùng cung cấp.

## Tổng kết

**Unicode** cung cấp hệ điểm mã; **UTF-8 và UTF-16** quy định cách biểu diễn chúng thành các đơn vị mã và byte; **normalization** xử lý những dạng biểu diễn Unicode tương đương; **collation** quyết định cách so sánh và sắp xếp chuỗi theo các quy tắc được chọn. Những lớp này phải phối hợp, nhưng mỗi lớp giải quyết một vấn đề khác nhau.

Trong thiết kế cơ sở dữ liệu quan hệ, lựa chọn kiểu cột văn bản và collation tác động trực tiếp đến **khóa duy nhất, ràng buộc toàn vẹn, điều kiện SQL, chỉ mục, tìm kiếm, nhập xuất và thay đổi lược đồ**. Với dữ liệu tiếng Việt, hãy kiểm tra các cặp chữ có/không dấu, chữ hoa/thường và các dạng Unicode tương đương bằng **chính DBMS và phiên bản đang dùng**. Quy tắc tốt nhất là quy tắc xuất phát từ **ý nghĩa nghiệp vụ của từng trường dữ liệu**, được thực thi nhất quán từ ứng dụng tới cơ sở dữ liệu và có kiểm thử trước khi vận hành.

