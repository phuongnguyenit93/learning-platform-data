# Tách mã và chuỗi nhiều thành phần bằng TEXTSPLIT

## 1. Khi một ô chứa nhiều trường, vấn đề không chỉ là tách dấu

Trong công việc **Business Intelligence (BI)**, dữ liệu nhận từ POS, ERP, CRM, cổng thương mại điện tử hoặc các file Excel thủ công đôi khi chứa nhiều thuộc tính trong **một chuỗi mã ghép**:

```text
POS|000123|2026-12-14|OD-001
WEB|000124|2026-12-14|OD-002
```

Theo hợp đồng dữ liệu giả định, bốn phần theo thứ tự là **kênh bán**, **mã cửa hàng sáu chữ số**, **ngày nghiệp vụ** và **mã đơn**. Người phân tích cần tách chúng ra để lọc theo kênh, nối danh mục cửa hàng, nhóm doanh thu theo ngày và đối chiếu số đơn.

Nếu chỉ tách chuỗi cho “đẹp bảng”, rất dễ tạo sai sót:

- Mã cửa hàng `000123` bị Excel chuyển thành Number `123`, làm sai khóa nối dữ liệu.
- Chuỗi `POS||2026-12-14|OD-001` bị bỏ phần rỗng, khiến **ngày** trượt sang vị trí **mã cửa hàng**.
- Một mã đơn chứa dấu `|` không được khai báo có thể làm chuỗi vỡ thành năm trường thay vì bốn.
- Dòng không tách được bị bỏ đi, còn dashboard vẫn hiển thị tổng tiền của các dòng còn lại như **tổng đầy đủ**.
- Công thức **mảng động** tràn vào cột đang có dữ liệu, báo `#SPILL!` hoặc tạo một bảng có kích thước khác dự kiến.

Hàm **`TEXTSPLIT`** giúp tách chuỗi thành các thành phần theo **dấu phân cách cột** và tùy chọn **dấu phân cách hàng**, trả về một **mảng động** (*dynamic array*) tự đổ kết quả ra những ô liền kề. Đây là công cụ hữu ích để **chuẩn bị dữ liệu báo cáo**, không phải phép xác nhận rằng dữ liệu nguồn đã chính xác.

Bài học thuộc chương **Mảng động trong Excel** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, mô hình dữ liệu, bảng tính, dashboard, đối soát và cập nhật dữ liệu trong Excel, Power BI, Tableau hoặc Looker.

Sau bài này, người học có thể:

1. Hiểu cú pháp và các tùy chọn của `TEXTSPLIT`, gồm dấu phân cách cột/hàng, trường rỗng, so khớp và giá trị đệm.
2. Tách một mã gồm nhiều thành phần thành các trường riêng **mà không làm mất số 0 đầu**.
3. Nhận diện khác biệt giữa **mảng tràn**, **ô chứa công thức gốc**, **vùng tràn `#`** và Excel Table.
4. Xây **cổng kiểm tra cấu trúc** trước khi nối dữ liệu, chuyển ngày và tổng hợp tiền.
5. Phân biệt dòng hợp lệ, thiếu thành phần, thừa dấu, sai mã và nguồn chưa đủ; không biến lỗi thành 0.
6. Thiết kế quy trình từ chuỗi gốc → parse → kiểm tra master → đối soát → PivotTable/dashboard.
7. Xử lý tình huống dữ liệu lớn, ký tự phân cách bên trong giá trị và workbook cần tương thích Excel cũ.

## 2. Chốt hợp đồng chuỗi nguồn trước khi viết công thức

Không phải mọi dấu `|` hoặc `-` đều có cùng ý nghĩa. Trước khi dùng `TEXTSPLIT`, cần có **quy tắc định dạng** (*parsing contract*) từ chủ dữ liệu.

Ví dụ xuyên suốt:

| Thành phần | Vị trí | Quy tắc | Ví dụ |
|---|---:|---|---|
| `channel_id` | 1 | Một trong `POS`, `WEB`, phân biệt chính xác theo chuẩn nguồn | `POS` |
| `store_code` | 2 | **Text**, đúng **6 chữ số ASCII**, có thể bắt đầu bằng 0 | `000123` |
| `business_date_text` | 3 | Chuỗi `YYYY-MM-DD` của **ngày nghiệp vụ tại Việt Nam** | `2026-12-14` |
| `order_code` | 4 | Ví dụ một mã dạng `OD-` cộng ba chữ số; không chứa dấu `|` | `OD-001` |
| Dấu phân cách | Giữa các phần | Một ký tự `|`, không có cơ chế escape trong ví dụ | `|` |
| Số trường | Toàn bộ mã | **Chính xác 4**, không ít hoặc nhiều hơn | 4 |
| Khoảng trắng | Quanh các thành phần | **Không được phép** nếu chưa có quy tắc chuẩn hóa được duyệt | `POS`, không phải ` POS ` |

Chuỗi hợp lệ:

```text
POS|000123|2026-12-14|OD-001
```

Những chuỗi cần xử lý ngoại lệ:

```text
POS||2026-12-14|OD-001          // Thiếu store_code
POS|000123|2026-12-14|          // Thiếu order_code
WEB|00|0125|2026-12-15|OD-006   // Thừa dấu |, thành 5 trường
 POS |000124|2026-12-15|OD-007  // Dư khoảng trắng
POS|000123|2026-02-31|OD-008    // Ngày không tồn tại
POS|000999|2026-12-15|OD-009    // Đúng cấu trúc nhưng có thể không tồn tại trong master
```

**Điều kiện cần:** nếu một phần dữ liệu được phép chứa chính dấu `|`, không thể chỉ tách đơn giản mà vẫn khôi phục đúng mọi trường. Nguồn phải có cơ chế escape/quote rõ ràng hoặc cung cấp các trường tách riêng. Không tự đoán “phần thứ hai và ba thuộc cùng cửa hàng” chỉ vì số trường nhiều hơn dự kiến.

## 3. Cú pháp TEXTSPLIT và phiên bản Excel

Hàm có cú pháp:

```excel
=TEXTSPLIT(
    text,
    col_delimiter,
    [row_delimiter],
    [ignore_empty],
    [match_mode],
    [pad_with]
)
```

| Đối số | Vai trò | Giá trị / nguyên tắc đáng nhớ |
|---|---|---|
| `text` | Chuỗi nguồn cần tách | Có thể là ô, kết quả công thức hoặc hằng chuỗi |
| `col_delimiter` | Dấu tách sang **cột** | Ví dụ `"|"`, `"-"`, `","` |
| `row_delimiter` | Dấu tách sang **hàng** | Tùy chọn; ví dụ `";"` hoặc `CHAR(10)` |
| `ignore_empty` | Có bỏ thành phần rỗng không? | Mặc định **FALSE**: giữ trường rỗng; TRUE: bỏ chúng |
| `match_mode` | Kiểu so khớp dấu phân cách | **0**: phân biệt hoa/thường (mặc định); **1**: không phân biệt |
| `pad_with` | Giá trị đệm khi các hàng tách ra có số cột khác nhau | Mặc định **`#N/A`**; có thể dùng giá trị đệm nhưng không nên che dữ liệu thiếu |

Ví dụ cơ bản:

```excel
=TEXTSPLIT("POS|000123|2026-12-14|OD-001","|")
```

Kết quả là **một hàng, bốn cột**:

| Thành phần 1 | Thành phần 2 | Thành phần 3 | Thành phần 4 |
|---|---|---|---|
| `POS` | `000123` | `2026-12-14` | `OD-001` |

Trên các phiên bản Excel có mảng động và `TEXTSPLIT` (như các bản Microsoft 365 hoặc Excel mới được trang bị hàm này), kết quả tự **tràn** vào các ô kế bên. **Không mặc định** mọi máy có Excel 2016, 2019 hoặc workbook `.xls` đều hiểu `TEXTSPLIT`; cần xác nhận phiên bản máy nhận và kế hoạch tương thích trước khi gửi.

**Lưu ý về ký hiệu công thức:** bài dùng tên hàm tiếng Anh và dấu phẩy giữa đối số. Với Excel dùng `;` để ngăn đối số, công thức tương đương là:

```excel
=TEXTSPLIT("POS|000123|2026-12-14|OD-001";"|")
```

Dấu `|` trong chuỗi là **dữ liệu nguồn**, không đổi theo cấu hình dấu phẩy/chấm phẩy của Excel.

## 4. Từ một ô tới mảng tràn: hiểu kết quả trước khi xử lý

Giả sử ô `B2` chứa Text:

```text
POS|000123|2026-12-14|OD-001
```

Đặt công thức ở `F2`:

```excel
=TEXTSPLIT(B2,"|")
```

Khi `F2:I2` còn trống và đủ không gian, Excel tạo bốn giá trị:

| Ô | Giá trị | Kiểu mong đợi sau tách |
|---|---|---|
| `F2` | `POS` | Text |
| `G2` | `000123` | Text |
| `H2` | `2026-12-14` | Text, **chưa phải Date** |
| `I2` | `OD-001` | Text |

Chỉ ô `F2` **chứa công thức gốc**. Các ô `G2:I2` là kết quả tràn của cùng công thức, không phải ba công thức độc lập. Nếu người dùng nhập thủ công vào `H2`, ô đó có thể chặn vùng tràn và khiến công thức ở `F2` báo `#SPILL!`.

### 4.1. Tham chiếu tới vùng tràn bằng ký hiệu `#`

Nếu `F2` là ô gốc của một mảng tràn hợp lệ:

```excel
=COLUMNS(F2#)
// 4

=INDEX(F2#,1,2)
// "000123"

=INDEX(F2#,1,4)
// "OD-001"
```

Ký hiệu `F2#` chỉ **toàn bộ vùng tràn hiện tại**. Khi chuỗi B2 thay đổi và số thành phần tăng/giảm, kích thước vùng này có thể đổi. Do đó không thiết kế các ô báo cáo ở ngay bên phải nếu chưa chắc số cột tối đa, và **không cho phép cấu trúc thay đổi âm thầm** trong dữ liệu chính thức.

### 4.2. Giữ mã số 0 đầu

`TEXTSPLIT` trả về các **đoạn văn bản** của chuỗi đầu vào. Phần `000123` cần tiếp tục được xem là **mã Text**, không nên đổi sang Number rồi dùng Custom Format `000000` chỉ để nhìn giống nguồn.

```excel
=ISTEXT(INDEX(TEXTSPLIT(B2,"|"),1,2))
// TRUE với mã được tách từ chuỗi

=LEN(INDEX(TEXTSPLIT(B2,"|"),1,2))
// 6 với "000123"
```

Nếu **trước khi TEXTSPLIT**, dữ liệu đã bị nguồn hoặc Excel làm mất chữ số, hàm không thể phục hồi. Ví dụ nguồn giao `123` thay vì `000123` thì phải đối chiếu hợp đồng mã/master, không tự tạo mã mới rồi cho rằng đó là bản gốc.

## 5. Tách theo cột, theo hàng và thành bảng hai chiều

### 5.1. Tách theo cột

```excel
=TEXTSPLIT("A|B|C","|")
```

Kết quả một hàng:

| Cột 1 | Cột 2 | Cột 3 |
|---|---|---|
| A | B | C |

### 5.2. Tách theo hàng

Khi muốn mỗi thành phần nằm trên một dòng, bỏ dấu phân cách cột bằng đối số rỗng và chỉ định `row_delimiter`:

```excel
=TEXTSPLIT("A;B;C",,";")
```

Kết quả một cột gồm ba hàng: **A**, **B**, **C**. Chú ý có **hai dấu phẩy** sau tham số text vì đối số `col_delimiter` đang được bỏ qua.

### 5.3. Tách thành ma trận hai chiều

```excel
=TEXTSPLIT("POS|000123|OD-001;WEB|000124|OD-002","|",";")
```

| Hàng | Cột 1: Kênh | Cột 2: Cửa hàng | Cột 3: Đơn |
|---:|---|---|---|
| 1 | `POS` | `000123` | `OD-001` |
| 2 | `WEB` | `000124` | `OD-002` |

Trường hợp này phù hợp khi **một ô chứa nhiều bản ghi** và dấu `;` được hợp đồng dùng để phân cách bản ghi. Tuy nhiên, chuỗi chứa xuống dòng trong mô tả sản phẩm hoặc các dấu `;` xuất hiện tự do cần bộ giải mã chuyên dụng hơn, không thể tự coi mỗi dấu `;` là ranh giới bản ghi.

Nếu các bản ghi phân cách bằng ký tự xuống dòng LF, có thể cân nhắc:

```excel
=TEXTSPLIT(A2,"|",CHAR(10))
```

Nhưng nếu tệp sử dụng CRLF (`CHAR(13)&CHAR(10)`), ký tự `CHAR(13)` có thể còn lại và phải được xử lý theo **quy tắc nguồn đã xác nhận**. Không xóa ký tự điều khiển trên toàn bộ dữ liệu khi chúng có thể là nội dung hợp lệ của trường.

### 5.4. Khi số cột giữa các hàng không đều

```excel
=TEXTSPLIT("A|B;C|D|E","|",";")
```

Hàng đầu chỉ có **2 phần**, hàng thứ hai có **3 phần**. Mảng kết quả là 2 × 3; ô còn thiếu ở hàng đầu thường nhận **`#N/A` mặc định** từ `pad_with`. Có thể chỉ định `pad_with` khác, chẳng hạn:

```excel
=TEXTSPLIT("A|B;C|D|E","|",";",FALSE,0,"MISSING_FIELD")
```

Giá trị đệm ở đây là **nhãn kỹ thuật** để phát hiện bản ghi lệch cấu trúc, không phải dữ liệu thật. Dùng `""` để đệm có thể làm bảng nhìn gọn hơn nhưng **dễ che thiếu trường**; khi dữ liệu phục vụ quyết định, phải có cột trạng thái đi kèm.

## 6. Các trường rỗng: ignore_empty có thể thay đổi ý nghĩa cột

Đây là lựa chọn đặc biệt quan trọng khi tách **mã ghép có vị trí cố định**.

```excel
=TEXTSPLIT("POS||OD-001","|",,FALSE)
```

Giữ trường rỗng: kết quả có **3 vị trí** — `POS`, chuỗi rỗng, `OD-001`.

```excel
=TEXTSPLIT("POS||OD-001","|",,TRUE)
```

Bỏ trường rỗng: chỉ còn **2 vị trí** — `POS` và `OD-001`.

Trong bài toán kênh–cửa hàng–ngày–đơn, `ignore_empty=TRUE` có thể khiến trường số 3 bị hiểu thành trường số 2. Đây là sai lệch có thể dẫn đến **gán nhầm cửa hàng, nối sai dữ liệu và nhân hoặc mất doanh thu**.

**Khuyến nghị đối với schema cố định:** sử dụng `ignore_empty=FALSE`, kiểm tra chính xác **số trường** và **từng trường không rỗng**. Không bỏ trường rỗng để cho công thức “chạy qua” một bản ghi thiếu thông tin.

### 6.1. Kiểm tra có bao nhiêu thành phần

```excel
=COLUMNS(TEXTSPLIT(B2,"|",,FALSE))
```

Với mã hợp lệ ở phần 4, kết quả bằng **4**. Với chuỗi:

```text
WEB|00|0125|2026-12-15|OD-006
```

kết quả bằng **5**, nên không được lấy bốn cột đầu rồi bỏ qua `OD-006`. Với trường rỗng nhưng vẫn đủ dấu phân cách, phép đếm có thể vẫn trả **4**; cần thêm kiểm tra độ dài ở phần 10.

### 6.2. Không nhầm số phần với số dấu

Với cấu trúc bốn trường và dấu `|` không được xuất hiện trong nội dung, một chuỗi hợp lệ phải có **ba dấu `|`**. Nhưng **có đúng ba dấu không đủ chứng minh hợp lệ**: `POS||2026-12-14|OD-001` vẫn có ba dấu và thiếu cửa hàng. Cần cả phép đếm trường, kiểm tra rỗng, kiểu và miền hợp lệ.

## 7. Nhiều dấu phân cách, so khớp hoa/thường và chuỗi bất quy tắc

### 7.1. Nhiều ký tự phân cách thay thế nhau

Khi hợp đồng nói **dấu `|` hoặc dấu `/` đều là ranh giới trường**, `TEXTSPLIT` có thể nhận **mảng các delimiter**:

```excel
=TEXTSPLIT("POS|000123/OD-001",{"|","/"})
```

Kết quả ba thành phần: `POS`, `000123`, `OD-001`. Ví dụ dùng **array constant** theo cách viết tiếng Anh; dấu phân cách phần tử trong mảng hằng có thể khác theo locale. Nếu môi trường không chấp nhận cú pháp này, cần chỉnh theo phiên bản và thiết lập khu vực.

**Không bật nhiều delimiter tùy tiện** nếu dấu `/` có thể xuất hiện trong mã đơn, mã sản phẩm hoặc tên. Các dấu phân cách cần được **nguồn công bố** và kiểm thử bằng ca có ký tự phân cách nằm trong giá trị.

### 7.2. Phân biệt hay không phân biệt hoa/thường

```excel
=TEXTSPLIT("aXXbxxc","xx",,FALSE,0)
// Phân biệt hoa/thường: chỉ tách tại "xx".

=TEXTSPLIT("aXXbxxc","xx",,FALSE,1)
// Không phân biệt: tách tại cả "XX" và "xx".
```

`match_mode` ở đây liên quan tới **việc nhận diện dấu phân cách**, không tự chuẩn hóa các phần mã. Với `channel_id`, nguồn giả định chỉ chấp nhận `POS` và `WEB`; `"pos"` không tự được phê duyệt chỉ vì đã tách thành công.

### 7.3. Khoảng trắng, NBSP và ký tự ẩn

Chuỗi `" POS |000123|..."` có thể sinh kênh `" POS "`. Công thức:

```excel
=TRIM(INDEX(TEXTSPLIT(B2,"|"),1,1))
```

có thể chuẩn hóa khoảng trắng thường **nếu chính sách cho phép**. Nhưng `TRIM` không loại mọi khoảng trắng Unicode; dấu cách không ngắt dòng `U+00A0` thường cần:

```excel
=TRIM(SUBSTITUTE(INDEX(TEXTSPLIT(B2,"|"),1,1),CHAR(160)," "))
```

Nên giữ **raw**, đánh dấu `WHITESPACE` và chỉ tạo **giá trị chuẩn hóa riêng** sau khi được duyệt. Nếu mã chứa dấu cách có ý nghĩa, việc TRIM tự động có thể làm hai mã khác nhau trùng nhau.

## 8. Giới hạn quan trọng: TEXTSPLIT không phải bộ đọc CSV/JSON tổng quát

`TEXTSPLIT` chia văn bản tại delimiter, nhưng không tự hiểu toàn bộ quy tắc escape, quoting, Unicode và cấu trúc lồng nhau của những định dạng dữ liệu thực tế.

Ví dụ nguồn mô tả:

```text
WEB|"Bộ sạc | loại cao cấp"|OD-002
```

Nếu dấu `|` bên trong dấu nháy kép là **một phần tên hàng**, tách trực tiếp theo `|` sẽ tạo nhiều trường hơn hợp đồng. Không thể sửa đúng bằng cách chỉ lấy bốn trường đầu rồi ghép tùy ý.

Tương tự:

- **CSV chuẩn** có dấu phẩy trong trường được trích dẫn bằng dấu nháy kép và có cơ chế thoát dấu nháy.
- **JSON** có cấu trúc object/array lồng nhau và ký tự escape.
- **URL/query string** có mã hóa phần trăm; một số ký tự phân cách có thể xuất hiện dưới dạng mã hóa.
- **Log nhiều dòng** có thể chứa xuống dòng nằm trong nội dung trường.

**Quy tắc:** chỉ dùng `TEXTSPLIT` trực tiếp khi dữ liệu tuân theo **delimiter đơn giản và không nhập nhằng**, hoặc khi đã có bước parse chuẩn từ nguồn. Nếu có quoting/escape/định dạng phức tạp, ưu tiên **Power Query, parser CSV/JSON phù hợp, SQL hoặc công cụ tích hợp dữ liệu** và đối soát kết quả.

## 9. Mảng tràn, lỗi #SPILL! và vùng làm việc an toàn

`TEXTSPLIT` tạo một vùng kết quả có kích thước phụ thuộc nội dung. Excel phải có đủ ô trống để đặt toàn bộ mảng. Các nguyên nhân thường gặp của `#SPILL!`:

| Nguyên nhân | Ví dụ | Cách xử lý |
|---|---|---|
| **Ô vùng tràn có dữ liệu** | Đặt công thức F2 nhưng H2 đang có nhãn hay số | Di chuyển nhãn ra ngoài vùng, không ghi đè giá trị khác |
| **Ô gộp (merged cells)** | G:H được merge | Bỏ merge hoặc đặt công thức sang vùng khác |
| **Mảng cần tràn ra ngoài mép sheet** | Bắt đầu ở cột cuối nhưng cần bốn cột | Chuyển điểm đặt công thức |
| **Đặt công thức spill bên trong Excel Table** | Cột công thức Table trả nhiều ô | Đặt công thức **ngoài Table** hoặc dùng phép tách theo từng cột |
| **Kích thước đầu ra quá lớn/không xác định** | Dữ liệu sinh vùng mảng vượt giới hạn sheet | Giảm phạm vi, chia batch hoặc dùng Power Query |

### 9.1. Excel Table và TEXTSPLIT

**Spilled array formulas không được hỗ trợ bên trong phần thân Excel Table** theo cách chúng tự tràn ra các ô khác. Có thể:

1. Lưu dữ liệu gốc trong Table có tên `RawOrders`.
2. Đặt `TEXTSPLIT` trên một vùng lưới **ngoài Table**, tại nơi có chỗ cho kết quả.
3. Hoặc dùng công thức **trả một giá trị** cho từng cột trong Table:

```excel
=INDEX(TEXTSPLIT([@composite_code],"|"),1,2)
```

Ví dụ trả **mã cửa hàng**; vì `INDEX` chỉ lấy một phần tử nên không cần tràn bốn cột. Tuy nhiên, công thức scalar này **không tự kiểm tra số thành phần**. Cần cột trạng thái cấu trúc và chỉ chấp nhận kết quả khi bản ghi có đúng bốn trường.

### 9.2. Kiểm soát vị trí đặt công thức

Khi đang thử dữ liệu chưa sạch, nên dùng một sheet `Scratch` riêng để xem vùng tràn, không đặt kết quả vào giữa bảng tiền/metadata. Sau khi hiểu cấu trúc, hãy đưa vào pipeline có cột trạng thái để không bị tình huống mã bất ngờ có năm phần làm tràn vào cột kế bên.

Không dùng `IFERROR(TEXTSPLIT(...),"")` để che mọi `#SPILL!`: nếu ô bị chặn, lý do là **bố cục workbook** cần sửa, không phải “dữ liệu trống hợp lệ”.

## 10. Thiết kế cổng kiểm tra cấu trúc trước khi lấy trường

Một quy trình ổn định gồm:

```mermaid
flowchart LR
    A[Chuỗi raw] --> B[TEXTSPLIT giữ trường rỗng]
    B --> C{Đúng số trường?}
    C -->|Không| X[FIELD_COUNT_ERROR]
    C -->|Có| D{Có thành phần rỗng?}
    D -->|Có| Y[EMPTY_COMPONENT]
    D -->|Không| E{Có khoảng trắng vi phạm?}
    E -->|Có| Z[WHITESPACE]
    E -->|Không| F[Tách thành phần]
    F --> G[Kiểm tra channel / store / date / order]
    G --> H{Master và giá trị hợp lệ?}
    H -->|Có| I[VALID: đủ điều kiện đối soát]
    H -->|Không| J[Quarantine và điều tra]
```

### 10.1. Công thức LET kiểm tra số trường, rỗng và khoảng trắng

Giả sử ô `B2` chứa mã ghép. Công thức ở `E2`:

```excel
=LET(
    parts,TEXTSPLIT(B2,"|",,FALSE),
    n,COLUMNS(parts),
    IF(
        n<>4,
        "FIELD_COUNT_ERROR",
        IF(
            MIN(LEN(parts))=0,
            "EMPTY_COMPONENT",
            IF(
                SUM(--(parts<>TRIM(parts)))>0,
                "WHITESPACE",
                "STRUCTURE_OK"
            )
        )
    )
)
```

**Giải thích:**

- `parts` giữ một mảng bốn hoặc nhiều phần theo dấu `|` và **không bỏ phần rỗng**.
- `COLUMNS(parts)` kiểm tra số thành phần thực tế.
- `MIN(LEN(parts))=0` phát hiện ít nhất một trường rỗng.
- `SUM(--(parts<>TRIM(parts)))>0` phát hiện trường chứa khoảng trắng thường bị thay đổi khi TRIM.
- Chỉ khi các cổng đều đạt, kết quả là `STRUCTURE_OK`.

Đây là **kiểm tra cấu trúc**, chưa khẳng định các trường có giá trị nghiệp vụ hợp lệ. Nó không tự bắt mọi ký tự vô hình như NBSP; hợp đồng thực tế có thể cần thêm phép kiểm Unicode/canonicalization.

### 10.2. Vì sao dùng LET?

Với `LET`, người học đặt tên `parts` cho kết quả `TEXTSPLIT`, tránh viết lại cùng thao tác nhiều lần trong một công thức và giúp đọc rõ luồng điều kiện. Tuy nhiên `LET` cũng là hàm của Excel hiện đại; nếu cần Excel cũ, chuyển việc tách về **Power Query hoặc cột hỗ trợ** rồi phát hành một workbook tương thích. Không dùng `LET` khi phiên bản đích không hỗ trợ.

### 10.3. Chỉ tách các dòng qua cổng cấu trúc

Giả sử `F2:I2` là bốn cột đích còn trống. Tại `F2`:

```excel
=IF(E2="STRUCTURE_OK",
    TEXTSPLIT(B2,"|",,FALSE),
    "")
```

Kết quả hợp lệ sẽ tràn **bốn cột F:I**. Với bản ghi sai cấu trúc, chỉ ô F nhận chuỗi rỗng và các ô còn lại trống — không có nguy cơ một trường thừa tràn vào cột `J` chứa kiểm tra hoặc phép tính.

Khi sao chép công thức xuống các dòng mới, phải **để trống vùng F:I** ở những dòng dự kiến; không đặt các công thức khác vào `G:I`. Nếu cần một công thức cho từng ô trong Excel Table, dùng `INDEX(TEXTSPLIT(...),1,n)` kết hợp cột `E` kiểm tra như phần 9.

## 11. Ví dụ xuyên suốt: chuẩn bị mã ghép bán hàng để đối soát

### 11.1. Dữ liệu và giả định

Tình huống mô phỏng thuộc nhóm báo cáo doanh thu cửa hàng. Trong sheet `RawOrders`:

- **Cột A:** `record_id`, mỗi dòng trong file có một mã kiểm toán riêng.
- **Cột B:** `composite_code` dạng `channel|store_code|business_date|order_code`.
- **Cột C:** `gross_vnd`, Number.
- **Cột D:** `discount_vnd`, Number.
- Không có hoàn tiền trong bộ mẫu; KPI ở bài là **`sales_after_discount_vnd = gross_vnd − discount_vnd`**, **không tự gọi là doanh thu thuần sau hoàn**.
- Mỗi mã đơn hợp lệ thuộc đúng **một cửa hàng, một kênh và một ngày**. Giá trị ngày là chuỗi nguồn dạng `YYYY-MM-DD` theo **ngày nghiệp vụ Việt Nam**.
- Nguồn cung cấp danh mục cửa hàng hợp lệ `000123`, `000124`, `000125`, đều là **Text sáu chữ số**, mỗi mã có đúng một dòng master.
- Dữ liệu có thể có trường sai, khoảng trắng và dấu phân cách dư. **Không tự làm sạch rồi coi như hợp lệ** khi chưa có bằng chứng nghiệp vụ.

| record_id | composite_code trong B | Gross VND (C) | Discount VND (D) |
|---|---|---:|---:|
| T001 | `POS\|000123\|2026-12-14\|OD-001` | 1.200.000 | 100.000 |
| T002 | `WEB\|000124\|2026-12-14\|OD-002` | 850.000 | 0 |
| T003 | `POS\|000123\|2026-12-15\|OD-003` | 400.000 | 50.000 |
| T004 | `WEB\|000125\|2026-12-15\|OD-004` | 600.000 | 0 |
| T005 | `POS\|000123\|2026-12-15\|` | 250.000 | 0 |
| T006 | `WEB\|00\|0125\|2026-12-15\|OD-006` | 100.000 | 0 |
| T007 | ` POS \|000124\|2026-12-15\|OD-007` | 300.000 | 0 |
| T008 | `POS\|000125\|2026-12-15\|OD-008` | 500.000 | 25.000 |
| **Tổng raw** | | **4.200.000** | **175.000** |

**Về dấu `\|` trong bảng Markdown:** ký hiệu `\|` là cách hiển thị an toàn trong ô bảng; **chuỗi thực tế trong Excel dùng dấu `|`**, không có dấu gạch chéo ngược.

Các hàng cần đặc biệt chú ý:

- **T005:** có dấu phân cách cuối nhưng **không có mã đơn** → `EMPTY_COMPONENT`.
- **T006:** có một dấu `|` thừa làm thành **năm thành phần** → `FIELD_COUNT_ERROR`.
- **T007:** chuỗi bắt đầu bằng ` POS ` có khoảng trắng không được phép → `WHITESPACE`.
- **T001–T004, T008:** bốn trường hợp lệ về cấu trúc và sẽ được kiểm tra nghiệp vụ tiếp.

### 11.2. Bảng master cửa hàng

Trên sheet `StoreMaster`:

| Ô | A: store_code (Text) | B: store_name |
|---|---|---|
| A2/B2 | `000123` | Cửa hàng A |
| A3/B3 | `000124` | Cửa hàng B |
| A4/B4 | `000125` | Cửa hàng C |

Master phải được kiểm tra **không trùng, đúng thời điểm hiệu lực và có nguồn phê duyệt**. Một mã đúng sáu ký tự nhưng không có trong danh mục là **UNMAPPED**, không được lấy cửa hàng có số gần nhất.

## 12. Xây worksheet từng bước: cột raw, cột parse, cột trạng thái

### 12.1. Bố cục đề xuất

| Cột | Tên | Công thức/nguồn |
|---|---|---|
| A | `record_id` | Raw |
| B | `composite_code` | Raw Text |
| C | `gross_vnd` | Raw Number |
| D | `discount_vnd` | Raw Number |
| E | `structure_status` | `LET + TEXTSPLIT` phần 10 |
| F | `channel_id` | Thành phần 1 của spill |
| G | `store_code` | Thành phần 2, giữ Text |
| H | `business_date_text` | Thành phần 3, giữ Text trước khi kiểm tra |
| I | `order_code` | Thành phần 4, giữ Text |
| J | `store_match_count` | Số dòng master khớp |
| K | `date_is_valid` | Kiểm tra ngày bằng round-trip |
| L | `record_status` | Cổng nghiệp vụ |
| M | `sales_after_discount_vnd` | Tiền chỉ tính khi VALID |

Sau khi ghi công thức tại dòng 2, sao chép xuống dòng 9. **Không điền công thức riêng vào G:I** nếu F đang là công thức mảng tràn bốn cột. Cần bố trí vùng F:I đủ trống.

### 12.2. Đếm mã cửa hàng trong master

Tại `J2`:

```excel
=IF(E2="STRUCTURE_OK",
    COUNTIF(StoreMaster!$A$2:$A$4,G2),
    "")
```

- `0`: mã chưa có trong master; cần xác minh.
- `1`: có đúng một bản trong phạm vi danh mục đang chọn.
- `>1`: master trùng khóa/thiếu điều kiện thời gian; phải điều tra.

Kiểm tra `ISTEXT(G2)` và `LEN(G2)=6` riêng trước khi tin vào kết quả. `COUNTIF` không giải quyết tự động lỗi kiểu, số 0 đầu hoặc mapping lịch sử.

### 12.3. Chuyển ngày ISO thành Date nhưng không nhận ngày giả

Tại `K2`, kiểm tra chuỗi `YYYY-MM-DD` và ngăn tình huống `DATE(2026,2,31)` tự chuẩn hóa thành ngày khác:

```excel
=IF(
    E2<>"STRUCTURE_OK",
    FALSE,
    IFERROR(
        LET(
            s,H2,
            dt,DATE(
                --LEFT(s,4),
                --MID(s,6,2),
                --RIGHT(s,2)
            ),
            AND(
                LEN(s)=10,
                TEXT(dt,"yyyy-mm-dd")=s
            )
        ),
        FALSE
    )
)
```

Với `2026-12-14` kết quả TRUE; với `2026-02-31` kết quả FALSE. Phép so sánh chuỗi định dạng sau khi dựng Date giúp bắt ngày được tự động “cuộn” sang tháng sau. Nếu doanh nghiệp dùng **lịch tài chính hoặc ngày nghiệp vụ khác múi giờ**, phải xử lý quy tắc đó riêng; `TEXTSPLIT` không chuyển timestamp UTC thành ngày địa phương.

Khi cần cột Date thật (ví dụ `N2`) cho những dòng đã kiểm tra:

```excel
=IF(
    AND(E2="STRUCTURE_OK",K2),
    DATE(--LEFT(H2,4),--MID(H2,6,2),--RIGHT(H2,2)),
    ""
)
```

Sau đó định dạng `N` là **Date**; không dùng `DATEVALUE` một cách mù quáng với chuỗi khác locale. Trên Excel đặt ngôn ngữ/vùng khác nhau, cách hiểu chuỗi ngày và mã định dạng `TEXT` phải được kiểm thử trước khi triển khai đại trà.

### 12.4. Kiểm tra nghiệp vụ theo thứ tự ưu tiên

Tại `L2`:

```excel
=IF(
    E2<>"STRUCTURE_OK",
    E2,
    IF(
        AND(F2<>"POS",F2<>"WEB"),
        "BAD_CHANNEL",
        IF(
            NOT(AND(ISTEXT(G2),LEN(G2)=6)),
            "BAD_STORE_FORMAT",
            IF(
                J2<>1,
                "UNMAPPED_OR_DUPLICATE_STORE",
                IF(
                    NOT(K2),
                    "BAD_DATE",
                    IF(
                        NOT(AND(
                            LEN(I2)=6,
                            LEFT(I2,3)="OD-",
                            IFERROR(ISNUMBER(--RIGHT(I2,3)),FALSE)
                        )),
                        "BAD_ORDER",
                        IF(
                            NOT(AND(
                                ISNUMBER(C2),ISNUMBER(D2),
                                C2>=0,D2>=0,D2<=C2
                            )),
                            "BAD_AMOUNT",
                            "VALID"
                        )
                    )
                )
            )
        )
    )
)
```

Đây là **cổng tối thiểu cho bộ ví dụ**, không phải parser bảo mật tổng quát:

- `POS/WEB` phải đúng miền giá trị.
- `store_code` phải là **Text dài sáu ký tự** và khớp đúng một master. Master được giả định đã kiểm tra chỉ chứa sáu chữ số; nếu chưa, phải kiểm tra từng ký tự `0–9` riêng.
- Chuỗi ngày có thể dựng thành Date đúng chính xác ký tự ban đầu.
- Mã đơn có dạng `OD-001`. Đây là quy tắc chỉ dành cho ví dụ; thực tế có thể cần mã hệ thống riêng, ký tự đặc biệt hoặc namespace.
- Gross và discount phải là Number và **0 ≤ discount ≤ gross** theo hợp đồng bài tập; với hoàn tiền âm, điều chỉnh kế toán hoặc dòng phí đặc biệt cần thiết kế trạng thái khác.

Hàm `AND` không phải luôn đánh giá ngắn mạch đối với mọi biểu thức; vì thế `IFERROR` bao quanh phép chuyển mã số ở `RIGHT(I2,3)` để ngăn lỗi chuyển kiểu phá cả nhánh kiểm tra.

### 12.5. Chỉ tính tiền cho dòng hợp lệ

Tại `M2`:

```excel
=IF(L2="VALID",C2-D2,"")
```

**Quan trọng:** chuỗi rỗng ở đây có nghĩa **không công bố giá trị của dòng lỗi**; không phải 0 tiền. Các dòng `MISSING`, `INVALID` phải được thống kê riêng với **số tiền thô bị ảnh hưởng**, không bị quên trong `SUM(M2:M9)`.

Trong một quy trình đầy đủ, còn phải kiểm tra **mã đơn duy nhất** theo grain đã duyệt và số dòng/batch nguồn; phép tách bốn trường chưa bảo đảm không có đơn bị gửi lại hai lần.

## 13. Kết quả của bộ mẫu và đối soát số liệu

Sau khi chạy cổng cấu trúc và nghiệp vụ:

| Dòng | Kênh | Mã cửa hàng | Ngày | Mã đơn | Trạng thái | Bán sau giảm (VND) |
|---|---|---|---|---|---|---:|
| T001 | POS | `000123` | 2026-12-14 | OD-001 | `VALID` | **1.100.000** |
| T002 | WEB | `000124` | 2026-12-14 | OD-002 | `VALID` | **850.000** |
| T003 | POS | `000123` | 2026-12-15 | OD-003 | `VALID` | **350.000** |
| T004 | WEB | `000125` | 2026-12-15 | OD-004 | `VALID` | **600.000** |
| T005 | — | — | — | — | `EMPTY_COMPONENT` | — |
| T006 | — | — | — | — | `FIELD_COUNT_ERROR` | — |
| T007 | — | — | — | — | `WHITESPACE` | — |
| T008 | POS | `000125` | 2026-12-15 | OD-008 | `VALID` | **475.000** |

Các trường F:I của dòng lỗi được để trống vì cổng cấu trúc chưa đạt; các cột raw B–D vẫn giữ nguyên để điều tra.

### 13.1. Kiểm tra từng mức

```text
Tổng raw gross      = 4.200.000 VND
Tổng raw discount   =   175.000 VND
Tổng raw bán sau giảm = 4.025.000 VND

Dòng VALID: T001, T002, T003, T004, T008
Số dòng VALID       = 5
Gross của VALID     = 3.550.000 VND
Discount của VALID  =   175.000 VND
Bán sau giảm VALID  = 3.375.000 VND

Dòng chưa đạt: T005, T006, T007
Số dòng chưa đạt    = 3
Gross chưa đạt      = 650.000 VND
Discount chưa đạt   = 0 VND
Bán sau giảm chưa đạt (chưa công bố) = 650.000 VND

Đối soát raw theo trạng thái:
4.025.000 = 3.375.000 + 650.000 VND.
```

**Không được báo “doanh thu tháng là 3.375.000 VND” như kết quả đầy đủ** khi còn ba dòng chưa xử lý. Đó mới là **bán sau giảm giá của năm dòng đủ điều kiện kiểm tra**; 650.000 VND còn lại đang ở vùng ngoại lệ. Cũng không được tự nhận 4.025.000 VND là tổng doanh thu chính thức khi chưa xác minh hợp đồng nguồn, trùng đơn và số liệu đối soát ngoài file.

### 13.2. Tổng theo kênh và ngày trên dữ liệu VALID

| Chiều nhóm | Nhóm | Bán sau giảm (VND) |
|---|---|---:|
| Theo kênh | POS | **1.925.000** |
| Theo kênh | WEB | **1.450.000** |
| Theo ngày | 2026-12-14 | **1.950.000** |
| Theo ngày | 2026-12-15 | **1.425.000** |

Kiểm tra: `1.925.000 + 1.450.000 = 3.375.000` và `1.950.000 + 1.425.000 = 3.375.000`. Hai cách nhóm từ **cùng tập VALID** phải khớp.

### 13.3. Công thức Excel kiểm soát

```excel
=COUNTA(A2:A9)
// 8 record_id, nếu mọi record_id đều có dữ liệu.

=COUNTIF(L2:L9,"VALID")
// 5

=COUNTIF(L2:L9,"EMPTY_COMPONENT")
// 1

=COUNTIF(L2:L9,"FIELD_COUNT_ERROR")
// 1

=COUNTIF(L2:L9,"WHITESPACE")
// 1

=SUM(C2:C9)
// 4200000

=SUM(D2:D9)
// 175000

=SUMIF(L2:L9,"VALID",M2:M9)
// 3375000

=SUMIFS(M2:M9,L2:L9,"VALID",F2:F9,"POS")
// 1925000

=SUMIFS(M2:M9,L2:L9,"VALID",F2:F9,"WEB")
// 1450000
```

Ở đây `SUMIFS` trên cột M chỉ cộng những giá trị đã được tính từ dòng VALID. **Để đối soát phần ngoại lệ**, nên tính thêm `SUMIF` trên C/D theo từng trạng thái, không chỉ tính tổng đã chuyển đổi. Nếu status sai hoặc raw amount là Text, những công thức trên có thể không phát hiện hết lỗi — cần kiểm tra kiểu và nguồn.

## 14. Phân biệt tách chuỗi thành công với nhận dạng thực thể đúng

Một chuỗi như `POS|000999|2026-12-15|OD-099` có thể **đủ bốn phần và đúng định dạng**, nhưng mã `000999` chưa chắc có trong danh mục. Tương tự:

| Mức kiểm | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| **Cú pháp** | Có đúng bốn phần, không rỗng, không dư dấu? | `POS||2026-12-15|OD-001` |
| **Miền giá trị** | Kênh, ngày, mã có hợp quy tắc? | `APP` không thuộc POS/WEB, ngày 31/02 |
| **Định danh** | Store có trong master đúng phiên? | `000999` không tìm thấy |
| **Duy nhất** | Một record/order có bị lặp? | Tệp gửi lại cùng đơn hai lần |
| **Ngữ nghĩa** | Ngày thực sự là ngày hoàn tất hay ngày nhận file? | Nhóm nhầm tháng doanh thu |
| **Đối soát** | Số tiền và số dòng khớp control nguồn? | Thiếu một tệp POS của cửa hàng |
| **Bảo mật** | Kết quả có phù hợp quyền người dùng? | Export dữ liệu đơn ngoài phạm vi được cấp |

**TEXTSPLIT không kiểm tra những điều này.** Nó chỉ cung cấp các phần chuỗi để các bước phía sau có thể xác minh. Người học cần tránh cảm giác “đã có bốn cột nên dữ liệu đã sạch”.

### 14.1. Kiểm tra khóa đơn trùng

Nếu hợp đồng nói mỗi `order_code` chỉ duy nhất trong **(channel, store)**, có thể kiểm tra số lần xuất hiện trong vùng đã parse:

```excel
=COUNTIFS(
    $F$2:$F$9,F2,
    $G$2:$G$9,G2,
    $I$2:$I$9,I2,
    $E$2:$E$9,"STRUCTURE_OK"
)
```

Nếu lớn hơn 1, cần xem **hai dòng là retry trùng bản ghi hay nhiều dòng hàng hợp lệ cùng một đơn**. Công thức trên chỉ thích hợp khi grain đã xác định là **một bản ghi cho một đơn**; nếu grain là **một dòng sản phẩm trong đơn**, nhiều dòng cùng mã đơn là hợp lệ và phải thêm `line_id` hoặc khóa sự kiện.

Trong hệ thống đa nguồn, `source_system` có thể khác `channel_id`; cần phân biệt và thêm namespace nguồn thực nếu mã đơn có thể lặp giữa POS/WEB hoặc nhà cung cấp.

## 15. Sử dụng kết quả với FILTER, UNIQUE và SORT một cách có kiểm soát

Sau khi đã có cột trạng thái và dữ liệu số hợp lệ, các hàm mảng động khác có thể phục vụ báo cáo:

### 15.1. Lọc các dòng đã xác minh

```excel
=FILTER(A2:M9,L2:L9="VALID","Không có dòng hợp lệ")
```

Kết quả là một mảng các dòng VALID. Nếu sheet nguồn đã là Excel Table, có thể tham chiếu cột có tên, nhưng hãy đặt **kết quả spill ngoài Table**. Không lưu cùng lúc một bảng fact gốc, các dòng tổng và bản lọc tràn rồi `SUM` tất cả như những giao dịch độc lập.

**Giới hạn của tham chiếu A:M trong ví dụ:** F:I là các cột kết quả của công thức tràn; cần có bố cục sạch và kiểm tra dữ liệu không bị chặn. Với dữ liệu lớn, dùng bảng phục vụ đã chuẩn hóa thường dễ quản trị hơn.

### 15.2. Danh sách cửa hàng có giao dịch hợp lệ

```excel
=SORT(
    UNIQUE(
        FILTER(G2:G9,L2:L9="VALID")
    )
)
```

Kết quả dự kiến: `000123`, `000124`, `000125`. Đây là **các cửa hàng xuất hiện trong tập VALID**, không phải danh sách toàn bộ cửa hàng đang hoạt động hoặc danh sách được phép hiển thị. Khi nhóm theo cửa hàng, đối chiếu với master/expected population để phân biệt “không phát sinh” và “thiếu nguồn”.

### 15.3. Đếm và sum theo nguồn đã chuẩn

Có thể dùng `SUMIFS` theo kênh/cửa hàng/ngày để tạo bảng tổng. Ví dụ tổng bán sau giảm của `POS`:

```excel
=SUMIFS(M2:M9,F2:F9,"POS",L2:L9,"VALID")
// 1.925.000 VND
```

**Không cộng số đơn từ số dòng** nếu một đơn có nhiều dòng hàng. Chỉ đếm đơn duy nhất theo grain và khóa được phê duyệt; `TEXTSPLIT` không giúp suy ra số đơn chỉ từ số bản ghi.

## 16. Power Query và các công cụ BI: khi nào nên xử lý ở nguồn?

`TEXTSPLIT` rất hữu ích để thử quy tắc, xử lý danh sách vừa/nhỏ và làm việc trực tiếp trong workbook. Nhưng với file đến hằng ngày, hàng trăm nghìn dòng hoặc nhiều chuẩn định dạng, giải pháp bền vững thường là **tách và kiểm soát ở pipeline dữ liệu**.

| Nơi xử lý | Phù hợp với | Ưu điểm | Điều cần kiểm tra |
|---|---|---|---|
| **Excel TEXTSPLIT** | Thử mã nguồn, bảng nhỏ, kiểm tra nhanh | Trực quan, dễ mô tả bằng công thức | #SPILL, phiên bản, thiếu trường, schema biến đổi |
| **Power Query** | Nhập CSV/Excel định kỳ và chuyển kiểu | Applied Steps, kiểu Text/Date/Number, bảng lỗi | Tự động Changed Type, locale, tách trường thiếu, refresh |
| **SQL / ETL / ELT** | Khối lượng lớn, chuẩn hóa từ nhiều nguồn | Quy tắc tập trung, test, log, lịch chạy, đối soát | Khóa, idempotency, version, timezone, nguồn đến muộn |
| **Power BI / Tableau / Looker** | Phân tích và trực quan dữ liệu đã chuẩn | Semantic KPI, bộ lọc, phân quyền | Không viết lại parse khác nghĩa trên từng report |

### 16.1. Một ví dụ Power Query tương đương

Giả sử cột `composite_code` đã là **Text nguyên gốc**, trong Power Query có thể tách thành danh sách rồi kiểm tra số phần:

```powerquery
let
    Raw = Excel.CurrentWorkbook(){[Name="RawOrders"]}[Content],
    KeepText = Table.TransformColumnTypes(
        Raw,
        {{"composite_code", type text}}
    ),
    Parts = Table.AddColumn(
        KeepText,
        "parts",
        each if [composite_code] = null then null
             else Text.Split([composite_code], "|")
    ),
    StructureStatus = Table.AddColumn(
        Parts,
        "structure_status",
        each if [parts] = null then "MISSING_CODE"
             else if List.Count([parts]) <> 4
                  then "FIELD_COUNT_ERROR"
             else if List.AnyTrue(
                 List.Transform(
                     [parts],
                     each _ = null or _ = ""
                 )
             ) then "EMPTY_COMPONENT"
             else if List.AnyTrue(
                 List.Transform(
                     [parts],
                     each _ <> Text.Trim(_)
                 )
             ) then "WHITESPACE"
             else "STRUCTURE_OK",
        type text
    ),
    ParsedChannel = Table.AddColumn(
        StructureStatus,
        "channel_id",
        each if [structure_status] = "STRUCTURE_OK"
             then [parts]{0}
             else null,
        type nullable text
    ),
    ParsedStore = Table.AddColumn(
        ParsedChannel,
        "store_code",
        each if [structure_status] = "STRUCTURE_OK"
             then [parts]{1}
             else null,
        type nullable text
    )
in
    ParsedStore
```

Ví dụ này chỉ minh họa **cổng cấu trúc và hai thành phần đầu**; cần viết thêm kiểm tra ngày, mã đơn, master, số tiền và ngoại lệ trước khi dùng cho báo cáo. **Không thêm bước Changed Type tự động ép store_code thành Number** sau khi tách; `000123` phải tiếp tục là Text.

Trong Excel, kết quả công thức tràn có thể tham chiếu bằng `F2#`; trong Power Query, bảng thường có cấu trúc cột **ổn định hơn** cho việc nạp lại. Dù ở đâu, điều kiện đánh giá dữ liệu vẫn phải thống nhất với hợp đồng nguồn.

## 17. Xử lý lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra/xử lý |
|---|---|---|
| `#NAME?` hoặc `_xlfn.TEXTSPLIT` | Excel nhận không hỗ trợ hàm, tên hàm hoặc cú pháp sai | Kiểm tra phiên bản, thay bằng Power Query/Text to Columns với kiểm soát hoặc file đã tách |
| `#SPILL!` | Vùng đích có nội dung/merge, formula nằm trong Table | Xem vùng viền tràn, dời ô cản, đặt ngoài Table |
| `#N/A` trong ma trận hai chiều | Các hàng có số trường không bằng nhau, `pad_with` mặc định | Kiểm tra từng dòng; không che lỗi bằng giá trị 0 |
| `#VALUE!` | Dữ liệu hoặc đối số không hợp lệ | Kiểm tra text nguồn, delimiter, dấu ngoặc và kiểu |
| Mã mất số 0 đầu | ID bị ép kiểu Number ở bước trước | Trở lại raw và đặt Text trước mọi chuyển kiểu |
| Có 5 cột thay vì 4 | Dấu `|` dư hoặc nằm trong nội dung | Cổng `COLUMNS(parts)`, điều tra hợp đồng escape |
| Mã/ngày bị lệch vị trí | `ignore_empty=TRUE` bỏ trường rỗng | Dùng FALSE và kiểm tra `LEN` từng phần |
| Cột ngày trông như Date nhưng không lọc đúng | Kết quả vẫn là Text | Kiểm tra rồi chuyển thành Date thật |
| Tổng tiền thấp hơn file gốc | Dòng lỗi bị lọc, nguồn thiếu, tiền Text, bản ghi bị loại sai | Đối soát raw/valid/quarantine, control nguồn |
| Hai mã nhìn giống nhau nhưng không JOIN | Khoảng trắng ẩn, Text vs Number, khác Unicode | `ISTEXT`, `LEN`, master và canonical ID |
| Kết quả biến mất sau khi sao chép workbook | Thay phiên Excel, vùng spill bị chặn, nguồn ngoài mất | Kiểm thử máy nhận, cố định phiên bản nguồn và đầu ra |

### 17.1. Vì sao không nên dùng IFERROR cho toàn bộ pipeline?

```excel
=IFERROR(TEXTSPLIT(B2,"|"),"")
```

Cách này có thể tạo cảm giác “mọi dòng đều chạy” trong khi lỗi quan trọng bị biến thành ô trống. Trên một dashboard, ô trống lại dễ bị người dùng hiểu là **không có doanh thu**.

Thay vào đó:

1. Phân loại **FIELD_COUNT_ERROR, EMPTY_COMPONENT, WHITESPACE, BAD_DATE, UNMAPPED...**.
2. Ghi số dòng và số tiền bị ảnh hưởng ở từng loại.
3. Chỉ cho phép công bố khi đủ nguồn và cổng chất lượng đạt hoặc được duyệt ngoại lệ.
4. Giữ dữ liệu raw và bằng chứng để người sở hữu nguồn sửa đúng nguyên nhân.

### 17.2. #SPILL không phải lỗi của dữ liệu nguồn

Nếu bảng tách bị `#SPILL!` do ô đích có sẵn nội dung, **dữ liệu có thể vẫn hợp lệ** nhưng bố cục workbook không cho phép hiển thị. Đừng chuyển lỗi này thành `INVALID_CODE` rồi gửi về nguồn; sửa vị trí đặt công thức hoặc triển khai parse từng cột theo cách an toàn.

## 18. Vận hành, hiệu năng và quản trị khi dùng TEXTSPLIT định kỳ

Khi workbook được dùng mỗi ngày hoặc mỗi tháng:

- **Chuẩn hóa schema trước refresh:** cột composite_code luôn là Text; delimiter, số trường và quy tắc mã không bị thay ngầm.
- **Tránh thao tác thủ công làm hỏng spill:** không chèn dữ liệu vào vùng F:I đang do một công thức `TEXTSPLIT` quản lý.
- **Giữ dữ liệu và phiên bản nguồn:** file/batch, ngày nhận, mốc chốt và định nghĩa trường đi kèm.
- **Không làm tròn hoặc chuyển ID sang Number:** định danh khác số đo; tiền phải là Number/Decimal chính xác theo chính sách.
- **Đo tốc độ:** khi hàng chục nghìn công thức `LET(TEXTSPLIT(...))` làm workbook chậm, cân nhắc nạp và tách bằng Power Query/SQL thay vì thêm nhiều công thức lặp.
- **Quản lý thay đổi:** nếu nguồn từ bốn trường sang năm trường, phải **đổi hợp đồng và công thức có kiểm thử**, không cho phép tự bỏ cột thứ năm.
- **Kiểm tra liên kết:** nếu dùng mảng tràn ở workbook khác, việc truy cập vùng tràn `#` qua tệp đóng và tương thích phiên bản có thể có giới hạn; tốt hơn lưu tập dữ liệu phục vụ ổn định khi phải chuyển hệ.
- **Phân quyền:** mã đơn, cửa hàng hoặc khách hàng có thể là dữ liệu nhạy cảm; tách trường không cho phép tự động công bố mọi ID cho mọi người dùng.

Một pipeline đơn giản có thể dùng các trạng thái:

| Trạng thái công bố | Điều kiện | Hành động |
|---|---|---|
| `VERIFIED` | Đủ file, đúng cấu trúc, mapping hợp lệ, đối soát đạt | Cho phép KPI chính thức |
| `PARTIAL` | Chỉ một số nguồn/cửa hàng đã đủ | Hiển thị số tạm kèm phạm vi, không gọi tổng cuối |
| `BLOCKED` | Lỗi trường, thiếu ID bắt buộc, mã trùng không giải quyết | Điều tra và chưa công bố |
| `STALE` | Batch đúng nhưng cũ hơn mốc yêu cầu | Gắn thời gian dữ liệu và cảnh báo |
| `NOT_APPLICABLE` | Chỉ số/cấp phân tích không có nghĩa | N/A, không tự đặt bằng 0 |

Số dòng đã tách thành công **không đồng nghĩa** số nguồn đã gửi đủ; cần danh mục kỳ vọng theo cửa hàng/ngày/kênh và đối soát với nguồn bên ngoài file.

## 19. Bài thực hành độc lập: tách chuỗi giao dịch và kiểm soát ngoại lệ

**Bối cảnh độc lập** với ví dụ ở phần 11–13, không cộng số của hai bộ dữ liệu. Một nhóm BI nhận dữ liệu của ngày **14–15/12/2026** để làm báo cáo doanh thu bán sau giảm giá. Chuỗi theo hợp đồng `channel|store_code|business_date|order_code`:

- Kênh `POS` hoặc `WEB`, mã cửa hàng **Text sáu chữ số ASCII**, ngày `YYYY-MM-DD` theo giờ Việt Nam.
- Mã đơn có dạng `N-001` trong **bài tập này** (khác mẫu `OD-001` ở phần trước); người học phải sửa quy tắc kiểm tra mã đơn tương ứng.
- Một record đại diện **một đơn hoàn tất**, không phải dòng hàng. Cùng (`channel, `store_code`, `order_code`) phải duy nhất trong toàn bộ batch; nếu cùng đơn xuất hiện lại với dữ liệu giống nhau thì đó là **bản gửi lại cần dedupe có bằng chứng**, không phải một đơn mới.
- Master cửa hàng hợp lệ chỉ gồm `000301`, `000302`, `000303`. Các mã khác phải có trạng thái `UNMAPPED`.
- Không có khoản hoàn/thuế/phí trong bộ mẫu; KPI chỉ là **gross − discount** bằng VND.
- Giả định nguồn đã trích đủ các dòng ở bảng dưới để **kiểm tra phân loại**, nhưng chưa có xác nhận control totals toàn doanh nghiệp.

| record_id | composite_code (Text) | Gross VND | Discount VND |
|---|---|---:|---:|
| E01 | `POS\|000301\|2026-12-14\|N-001` | 700.000 | 50.000 |
| E02 | `WEB\|000302\|2026-12-14\|N-002` | 900.000 | 100.000 |
| E03 | `POS\|000301\|2026-12-15\|N-003` | 400.000 | 0 |
| E04 | `WEB\|000303\|2026-12-15\|N-004` | 200.000 | 0 |
| E05 | `WEB\|\|2026-12-15\|N-005` | 150.000 | 0 |
| E06 | `POS\|000301\|2026-12-15\|N-006\|X` | 250.000 | 0 |
| E07 | `WEB\|000304\|2026-12-15\|N-007` | 350.000 | 25.000 |
| E08 | `POS\|000301\|2026-12-15\|N-003` | 400.000 | 0 |

E08 được nguồn xác nhận là **bản gửi lại giống hệt E03** sau khi kiểm tra event ID và chứng từ, nên chỉ **một bản** được đưa vào KPI, bản còn lại phải được ghi nhận là duplicate trong nhật ký. Chỉ dựa vào việc cùng mã đơn **chưa đủ** để xóa nếu hệ thống thực tế có nhiều dòng hàng/phiên bản — bài tập đã xác nhận grain một record/một đơn.

### 19.1. Yêu cầu thực hành

1. Viết công thức `TEXTSPLIT` tách bốn trường của E01, giữ `store_code="000301"` dạng Text.
2. Viết công thức `LET + TEXTSPLIT` phân loại **sai số trường**, **trường rỗng** và **khoảng trắng**. Nêu lý do dùng `ignore_empty=FALSE`.
3. Tách các bản hợp cấu trúc, kiểm tra mã cửa hàng với master và kiểm tra ngày có thực. Sửa quy tắc `order_code` cho mẫu `N-001`.
4. Phân loại **E05, E06, E07, E08**. Phân biệt lỗi cấu trúc, unmapped và duplicate. Không tự đặt expected/tiền bằng 0.
5. Tính **tổng gross raw**, tổng discount raw và tổng bán sau giảm raw của tám record.
6. Sau khi loại phần chưa được duyệt và **giữ một bản E03 đã xác nhận**, tính số record/đơn được phép đưa vào KPI, tổng gross, discount, bán sau giảm theo **ngày** và **cửa hàng**.
7. Đối soát **raw = phần đã chấp nhận + phần ngoại lệ**, giải thích vì sao tổng raw **không tự là doanh thu đã chốt** khi có duplicate.
8. Nêu cách xử lý khi chuỗi có delimiter `|` nằm trong tên sản phẩm được phép chứa dấu này; TEXTSPLIT có giải quyết quoting không?
9. Nêu ít nhất **sáu kiểm thử** trước khi chuyển dữ liệu sang PivotTable, Power BI, Tableau hoặc Looker.

### 19.2. Gợi ý tự đối chiếu

| record_id | Trạng thái sau kiểm tra | Bán sau giảm (VND) | Ghi chú |
|---|---|---:|---|
| E01 | `VALID` | **650.000** | POS, 000301, 14/12 |
| E02 | `VALID` | **800.000** | WEB, 000302, 14/12 |
| E03 | `VALID_AFTER_VERIFIED_DEDUPE` | **400.000** | Giữ bản đơn N-003 được xác nhận |
| E04 | `VALID` | **200.000** | WEB, 000303, 15/12 |
| E05 | `EMPTY_COMPONENT` | 150.000 raw, **chưa công bố** | Thiếu store_code |
| E06 | `FIELD_COUNT_ERROR` | 250.000 raw, **chưa công bố** | Thừa dấu phân cách |
| E07 | `UNMAPPED_STORE` | 325.000 raw, **chưa công bố** | Mã 000304 không có master |
| E08 | `DUPLICATE_VERIFIED` | 400.000 raw, **loại bản lặp khỏi KPI** | Cùng đơn với E03 đã xác minh |

```text
Tổng gross raw = 3.350.000 VND
Tổng discount raw = 175.000 VND
Tổng bán sau giảm raw = 3.175.000 VND

Bản được chấp nhận: E01, E02, E03, E04
Số đơn có thể đưa vào KPI = 4
Gross hợp lệ = 700.000 + 900.000 + 400.000 + 200.000
              = 2.200.000 VND
Discount hợp lệ = 50.000 + 100.000 = 150.000 VND
Bán sau giảm hợp lệ = 2.050.000 VND

Các dòng chưa đưa vào KPI:
E05 = 150.000 VND
E06 = 250.000 VND
E07 = 350.000 - 25.000 = 325.000 VND
E08 = 400.000 VND (bản duplicate đã xác minh)
Tổng phần loại/ngoại lệ = 1.125.000 VND

Đối soát phân loại:
2.050.000 + 1.125.000 = 3.175.000 VND (raw).
```

**Theo ngày trên tập được chấp nhận:**

| Ngày | Bán sau giảm (VND) | Đơn |
|---|---:|---:|
| 2026-12-14 | **1.450.000** | 2 |
| 2026-12-15 | **600.000** | 2 |
| **Tổng** | **2.050.000** | **4** |

**Theo cửa hàng trên tập được chấp nhận:**

| Cửa hàng | Bán sau giảm (VND) |
|---|---:|
| `000301` | **1.050.000** |
| `000302` | **800.000** |
| `000303` | **200.000** |
| **Tổng** | **2.050.000** |

**Không hiểu nhầm:** E08 là **bản gửi lặp**, nên không được đếm làm đơn thứ năm. Nhưng việc loại E08 không tự khẳng định cả batch đã đầy đủ hoặc các khoản E05–E07 có thể bỏ qua. Chỉ sau khi xử lý đầy đủ ngoại lệ, đối soát nguồn và xác nhận phạm vi mới có thể gọi một tổng là **KPI cuối kỳ**.

Một số kiểm thử bắt buộc: giữ 0 đầu; đúng bốn trường; phân biệt empty với 0; giá trị ngày có thực; kênh/mã đúng miền; master duy nhất; khóa đơn không trùng; tiền là Number và discount hợp lệ; đối soát raw/valid/quarantine; kiểm tra refresh, quyền xuất và thời điểm chốt.

## 20. Checklist trước khi phát hành dữ liệu tách bằng TEXTSPLIT

- [ ] Đã xác nhận **hợp đồng chuỗi nguồn**: thứ tự, số trường, delimiter, quy tắc escape, đơn vị và ngày hiệu lực.
- [ ] Workbook dùng **phiên bản Excel hỗ trợ TEXTSPLIT/dynamic arrays**; có phương án cho máy không hỗ trợ.
- [ ] `composite_code` và các mã định danh được giữ **Text nguyên vẹn**, không bị ép thành Number làm mất số 0 đầu.
- [ ] Hiểu khác biệt giữa **ô công thức gốc**, **mảng tràn** và vùng tham chiếu `#`; vùng đích không có dữ liệu/merge cản trở.
- [ ] Không đặt spill formula bên trong Excel Table theo cách cần tràn sang ô khác.
- [ ] `ignore_empty=FALSE` khi schema cần **vị trí cố định**, không bỏ trường rỗng làm lệch cột.
- [ ] Kiểm tra đúng **số trường** trước khi lấy `INDEX(parts,1,n)` hoặc gán tiêu đề cột.
- [ ] Kiểm tra thành phần rỗng, khoảng trắng, Unicode bất thường, delimiter dư và cấu trúc không khớp.
- [ ] Có cổng nghiệp vụ cho **kênh, mã cửa hàng, mã đơn, ngày ISO và số tiền**.
- [ ] Mã cửa hàng vừa phải đúng hình thức, vừa phải **khớp master duy nhất** ở phiên/kỳ hợp lệ.
- [ ] Ngày từ `TEXTSPLIT` được kiểm tra trước khi chuyển thành **Excel Date**, không để text nhìn giống ngày.
- [ ] Các lỗi `#SPILL!`, `#N/A` và `#VALUE!` được điều tra, không che bằng số 0 hoặc công thức rỗng vô điều kiện.
- [ ] Trường có dấu phân cách trong dữ liệu hoặc quoting/escaping phức tạp được xử lý bằng **parser đúng định dạng**, không tách liều.
- [ ] Đã kiểm tra khóa nghiệp vụ và bản gửi lặp theo **grain đúng**, không đếm dòng hàng thành đơn hàng.
- [ ] Tổng **raw, VALID và ngoại lệ** khớp theo cùng kỳ, currency và trạng thái; biết rõ phần còn chưa được công bố.
- [ ] Có kiểm tra **đủ file, đủ cửa hàng/kênh/ngày và control totals nguồn**, không coi không có dòng là 0 đã xác nhận.
- [ ] Các hàm `FILTER`, `UNIQUE`, `SORT` hoặc PivotTable chỉ sử dụng tập hợp lệ, không làm mất dấu vết dòng lỗi.
- [ ] Khi chuyển sang Excel/Power BI/Tableau/Looker, **định danh, kiểu ngày, phép đo, quyền và định nghĩa KPI** nhất quán.
- [ ] Có người chịu trách nhiệm, `batch_id`, `as_of`, ngày cập nhật, trạng thái đối soát và quy trình xử lý ngoại lệ.

**Kết luận:** `TEXTSPLIT` biến một chuỗi nhiều thành phần thành các cột hoặc hàng để dễ phân tích, nhưng giá trị của nó đối với BI nằm ở **khả năng kiểm soát cách tách**: giữ nguyên mã, bảo vệ vị trí của trường rỗng, kiểm tra số thành phần, xác minh ngày/mã và đối soát phần ngoại lệ. Khi được kết hợp với hợp đồng dữ liệu, mảng động, các cổng chất lượng và lớp báo cáo thống nhất, `TEXTSPLIT` trở thành công cụ hữu ích để chuẩn bị dữ liệu đáng tin cậy cho quyết định kinh doanh.
