# Dùng INDEX và MATCH khi workbook cần tương thích với Excel đời cũ

## 1. Vì sao vẫn cần INDEX và MATCH trong báo cáo BI?

Trong một dự án **Business Intelligence (BI)**, nhóm phân tích có thể nhận các workbook Excel từ cửa hàng, kế toán, nhà cung cấp hoặc đại lý. Một số máy sử dụng Excel 2010, 2013, 2016 hoặc phiên bản cũ hơn; các hàm hiện đại như `XLOOKUP`, `XMATCH`, `FILTER` hoặc mảng động không nhất thiết được hỗ trợ. Khi một công thức mới không chạy trên máy người nhận, báo cáo có thể trả lỗi `#NAME?`, mất phép tra cứu hoặc ngừng cập nhật.

**`INDEX` kết hợp `MATCH`** là phương pháp tra cứu đã có từ các thế hệ Excel cũ, giúp tìm dòng theo **khóa nghiệp vụ** và lấy giá trị từ cột tương ứng. Phương pháp này đặc biệt hữu ích khi workbook cần **chạy được trên nhiều phiên bản**, cần tra cứu **sang trái**, hoặc muốn tránh phụ thuộc vào **số thứ tự cột** của `VLOOKUP`.

Tuy nhiên, công thức chạy được không đồng nghĩa kết quả đã đáng tin. Nếu bảng danh mục có **trùng mã**, mã có **số 0 đầu** bị đổi kiểu, hoặc bảng giao dịch thiếu mã ánh xạ, `INDEX` và `MATCH` vẫn có thể trả một giá trị nhìn hợp lý nhưng không đủ căn cứ để công bố doanh thu.

Bài học thuộc chương **Tra cứu và đối chiếu Excel** của mô-đun **BUSINESS_INTELLIGENCE**, hướng đến chuẩn hóa dữ liệu, xây bảng tính và bảng điều khiển, kiểm tra kết quả kinh doanh và chuẩn bị dữ liệu đồng nhất khi chuyển sang **Power BI, Tableau hoặc Looker**.

Sau bài, người học có thể:

1. Viết tra cứu chính xác bằng `INDEX` và `MATCH`, cố định vùng tham chiếu để sao chép công thức.
2. Giải thích khác biệt với `VLOOKUP` và `XLOOKUP` theo yêu cầu tương thích phiên bản.
3. Tra cứu sang trái, tra cứu hai chiều và tìm theo **khóa ghép** bằng cách phù hợp với Excel cũ.
4. Phát hiện `#N/A`, khóa trùng, khóa thiếu, kiểu không khớp và giá trị tra cứu không hợp lệ.
5. Đối chiếu **đơn giá danh mục với tiền thực tế**, tính số dòng/tiền có thể xác minh và tách ngoại lệ.
6. Kiểm tra hiệu năng, liên kết ngoài workbook, quy tắc cập nhật và tính nhất quán khi xuất sang BI.

## 2. Xác định yêu cầu tương thích trước khi chọn công thức

| Công cụ/hàm | Vai trò | Lưu ý về tương thích |
|---|---|---|
| `INDEX` | Lấy giá trị tại một vị trí trong vùng dữ liệu | Có trên các phiên bản Excel lâu đời |
| `MATCH` | Tìm vị trí tương đối của khóa trong một dãy | Có trên các phiên bản Excel lâu đời |
| `VLOOKUP` | Tra giá trị ở cột bên phải cột khóa trong bảng | Có từ lâu; dễ lệ thuộc chỉ số cột |
| `COUNTIF` / `SUMIF` | Kiểm tra trùng khóa, đếm/sum theo điều kiện đơn | Có từ lâu, tiện để đặt cổng kiểm tra |
| `IF` / `ISNA` / `ISNUMBER` / `ISTEXT` | Điều kiện và phân loại kiểu/lỗi | Phù hợp nhiều workbook cũ |
| `IFERROR` | Xử lý lỗi công thức | Có từ Excel 2007; **không có trong Excel 2003** |
| `COUNTIFS` / `SUMIFS` | Nhiều tiêu chí | Có từ Excel 2007 |
| `IFNA` | Bắt riêng lỗi `#N/A` | Có từ Excel 2013 |
| `XLOOKUP` / `XMATCH` | Tra cứu linh hoạt hơn | Không có ở nhiều bản Excel cũ; không dùng khi bắt buộc tương thích |
| Dynamic arrays, `FILTER`, `UNIQUE` | Tạo kết quả tràn (*spill*) | Không coi là khả dụng trên Excel cũ |

**Phạm vi chính của bài:** công thức lõi dùng được trên Excel 2007/2010/2013/2016/2019 và nhiều bản cũ hơn. Khi minh họa `IFERROR` hoặc Excel Table, bài sẽ nêu giới hạn tương thích. Nếu phải hỗ trợ **Excel 2003**, nên ưu tiên `INDEX`, `MATCH`, `IF`, `ISNA`, `COUNTIF` và vùng ô truyền thống; tránh dựa vào `IFERROR`, `SUMIFS`, `COUNTIFS` hay cấu trúc Table hiện đại.

Các ví dụ viết theo **tên hàm tiếng Anh** và dấu phẩy để ngăn đối số. Máy dùng thiết lập vùng Việt Nam có thể yêu cầu dấu **chấm phẩy `;`** giữa các đối số. Điều đó không thay đổi ý nghĩa phép tra cứu.

### Tương thích còn bao gồm điều gì?

Ngoài tên hàm, cần kiểm tra **định dạng tệp `.xls`/`.xlsx`**, cách lưu liên kết ngoài, bảng tên (*named ranges*), giới hạn số hàng của phiên bản cũ, quyền truy cập tệp nguồn và khả năng cập nhật dữ liệu. Một công thức `INDEX/MATCH` hợp lệ vẫn thất bại nếu workbook tham chiếu đến đường dẫn mạng đã đổi hoặc dữ liệu mới nằm ngoài vùng tham chiếu cố định.

## 3. Hiểu riêng INDEX và MATCH trước khi kết hợp

### 3.1. MATCH trả về vị trí, không trả về bản ghi

Cú pháp:

```excel
=MATCH(lookup_value, lookup_array, match_type)
```

Với `match_type=0`, Excel tìm giá trị **khớp chính xác theo cơ chế so khớp của MATCH** trong một hàng hoặc cột và trả về **vị trí tương đối** của phần tử đầu tiên khớp.

Giả sử ô `DanhMuc!A2:A6` chứa:

| Ô | Mã SKU (Text) |
|---|---|
| A2 | `000101` |
| A3 | `000102` |
| A4 | `000103` |
| A5 | `000104` |
| A6 | `000105` |

```excel
=MATCH("000103",DanhMuc!$A$2:$A$6,0)
// Kết quả: 3
```

Kết quả **3** nghĩa là phần tử thứ ba **trong A2:A6**, tức ô A4, **không phải** dòng số 3 trên worksheet. Nếu không tìm thấy, `MATCH` trả `#N/A`.

**Luôn viết tham số `0` khi tra mã định danh.** Nếu bỏ `match_type`, mặc định thường là `1` (tra gần đúng trên dữ liệu phải được sắp đúng thứ tự); với SKU hoặc mã cửa hàng, việc lấy một mã “gần nhất” có thể âm thầm gán sai đơn giá, doanh thu hoặc bộ phận.

> Lưu ý: `MATCH(...,0)` không phân biệt chữ hoa/chữ thường khi so chuỗi, và chuỗi tìm có thể sử dụng wildcard `*`/`?` trong một số trường hợp. Nếu hợp đồng mã yêu cầu phân biệt hoa/thường hoặc chứa ký tự wildcard như ký tự thường, phải thiết kế kiểm tra riêng; `match_type=0` không đồng nghĩa mọi phép so khớp đều nghiêm ngặt từng byte.

### 3.2. INDEX trả về giá trị tại vị trí

Dạng thường dùng:

```excel
=INDEX(array, row_num, [column_num])
```

Giả sử `DanhMuc!D2:D6` chứa đơn giá. Công thức:

```excel
=INDEX(DanhMuc!$D$2:$D$6,3)
// Lấy giá trị thứ ba của D2:D6, tức ô D4.
```

Đối với bảng nhiều cột:

```excel
=INDEX(DanhMuc!$A$2:$E$6,3,4)
// Lấy hàng thứ ba, cột thứ tư trong vùng: D4.
```

Trong dạng `INDEX(array,...)`, các chỉ số hàng/cột phải tương ứng với **vùng array đã chọn**; đặt sai điểm bắt đầu hoặc để vùng MATCH và INDEX lệch hàng sẽ lấy sai sản phẩm.

### 3.3. Ghép hai hàm

```excel
=INDEX(DanhMuc!$D$2:$D$6,
       MATCH(B2,DanhMuc!$A$2:$A$6,0))
```

Excel tìm mã từ `B2` trong dãy `DanhMuc!A2:A6`, lấy vị trí rồi dùng vị trí đó để trả về **đơn giá ở `D2:D6`**.

**Điều kiện:** hai dãy `A2:A6` và `D2:D6` phải cùng số hàng và cùng thứ tự bản ghi. Dữ liệu danh mục nên có một dòng hợp lệ cho mỗi mã SKU ở phạm vi và thời điểm đối chiếu.

## 4. Ví dụ xuyên suốt: kiểm tra đơn giá bán theo danh mục

Tình huống giả định: nhóm BI nhận một workbook chứa **danh mục sản phẩm** và **dòng bán hàng đã hoàn tất**. Mục tiêu là tra **đơn giá tham chiếu**, tính **số tiền kỳ vọng** và tìm dòng cần giải trình. Đơn giá danh mục trong bài là giá tham chiếu **chưa VAT, chưa áp dụng giảm giá riêng của từng giao dịch**; chênh có thể do khuyến mại hợp lệ hoặc lỗi, chưa kết luận ngay là thất thoát.

### 4.1. Worksheet `DanhMuc`: mỗi SKU một dòng

Giá bán và giá vốn minh họa đều là VND/chiếc:

| Dòng Excel | A: sku_code | B: product_name | C: product_group | D: reference_unit_price_vnd | E: unit_cost_vnd |
|---:|---|---|---|---:|---:|
| 2 | `000101` | Bình nước | Phụ kiện | 120.000 | 75.000 |
| 3 | `000102` | Sổ tay | Văn phòng | 45.000 | 28.000 |
| 4 | `000103` | Tai nghe | Điện tử | 350.000 | 240.000 |
| 5 | `000104` | Cáp sạc | Điện tử | 90.000 | 55.000 |
| 6 | `000105` | Túi vải | Phụ kiện | 65.000 | 40.000 |

**Yêu cầu nguồn:** mã SKU được lưu **Text đúng sáu chữ số**, đơn giá và giá vốn được lưu **Number**, danh mục đã được kiểm tra không có khóa trùng và áp dụng cho đúng kỳ giao dịch. Không dùng tên sản phẩm làm khóa, vì tên có thể đổi hoặc trùng.

### 4.2. Worksheet `GiaoDich`: một dòng bán đã xác nhận

| Dòng Excel | A: line_id | B: sku_code | C: quantity | D: actual_amount_vnd |
|---:|---|---|---:|---:|
| 2 | `L01` | `000101` | 2 | 240.000 |
| 3 | `L02` | `000103` | 1 | 350.000 |
| 4 | `L03` | `000102` | 3 | 135.000 |
| 5 | `L04` | `000104` | 2 | 170.000 |
| 6 | `L05` | `000105` | 1 | 65.000 |
| 7 | `L06` | `000999` | 1 | 50.000 |
| **Tổng raw** | | | **10** | **1.010.000** |

Tập dữ liệu có **6 dòng giao dịch**, không phải 6 đơn hàng (vì `line_id` là mã dòng, không có mã đơn trong bảng mẫu). Tất cả dòng đều có lượng dương và số tiền nhập hợp lệ, nhưng dòng `L06` dùng SKU `000999` **không có trong danh mục**. Không được tự chọn sản phẩm có mã gần nhất.

### 4.3. Các cột bổ sung để đối chiếu

Trong `GiaoDich`, đặt:

| Cột | Tên | Ý nghĩa |
|---|---|---|
| E | `lookup_price_vnd` | Đơn giá tra từ `DanhMuc` |
| F | `expected_amount_vnd` | `quantity × lookup_price` nếu dòng hợp lệ |
| G | `variance_vnd` | `actual_amount − expected_amount` |
| H | `check_status` | `OK`, `UNMAPPED`, `DUPLICATE_MASTER`, `INVALID_SKU_TYPE`... |
| I | `product_name` | Tên sản phẩm tra được |
| J | `master_key_count` | Số dòng danh mục khớp mã SKU |

Lưu cột tiền dưới dạng Number, mã SKU dưới dạng Text, kết quả lỗi không ép thành 0. Cột trạng thái là điều kiện **có thể dùng kết quả để đối soát**, không chỉ là cách trang trí bảng.

## 5. Tra cứu đơn giá từng bước và cố định vùng tham chiếu

### Bước 1: Kiểm tra có bao nhiêu mã khớp trong danh mục

Tại `GiaoDich!J2`:

```excel
=COUNTIF(DanhMuc!$A$2:$A$6,B2)
```

Sao chép đến `J7`. Với bộ mẫu, kết quả lần lượt là **1, 1, 1, 1, 1, 0**.

Nếu kết quả:

- **0**: không tìm thấy mã; cần ngoại lệ `UNMAPPED`.
- **1**: ứng viên tra cứu đơn trị trong danh mục.
- **lớn hơn 1**: danh mục **trùng khóa**, `MATCH` thường chỉ lấy **dòng khớp đầu tiên**; không được tự chọn kết quả đó làm đơn giá chính thức.

`COUNTIF` là kiểm tra thuận tiện cho dữ liệu mã đã chuẩn hóa, nhưng **không thay thế kiểm tra toàn vẹn kiểu và từng ký tự**. Một số hàm Excel có cơ chế so khớp/ép kiểu với chuỗi nhìn giống số; phải xác nhận **cả hai cột SKU là Text theo hợp đồng**, không có khoảng trắng ẩn, mã sai độ dài hoặc chuẩn viết hoa cần phân biệt.

### Bước 2: Tra đơn giá khi khóa chỉ khớp một dòng

Tại `GiaoDich!E2`:

```excel
=IF(
    J2=1,
    INDEX(DanhMuc!$D$2:$D$6,
          MATCH(B2,DanhMuc!$A$2:$A$6,0)),
    ""
)
```

Sao chép tới `E7`. Với `L01`, `MATCH("000101",A2:A6,0)=1`, nên `INDEX(D2:D6,1)` trả **120.000 VND**. Với `L04`, giá tham chiếu là **90.000 VND**. Với `L06`, `J7=0` nên `E7` trống và trạng thái phải chỉ rõ `UNMAPPED`.

**Vì sao dùng `$A$2:$A$6` và `$D$2:$D$6`?** Khi kéo công thức xuống, hai vùng danh mục vẫn giữ nguyên; chỉ `B2` và `J2` chuyển thành `B3`/`J3`... Không cố định `B$2` nếu muốn tra theo dòng.

**Giới hạn:** vùng cố định đến dòng 6 **không tự bao gồm mã mới được thêm ở dòng 7, 8...**. Khi danh mục tăng, phải mở rộng vùng hoặc dùng tên vùng/Excel Table phù hợp phiên bản, sau đó kiểm tra lại các dòng `UNMAPPED`. Công thức tham chiếu không được xem là đúng mãi vì nó từng đúng với năm SKU đầu tiên.

### Bước 3: Phân loại dòng bằng nhiều điều kiện

Tại `GiaoDich!H2`:

```excel
=IF(B2="","MISSING_SKU",
   IF(NOT(ISTEXT(B2)),"INVALID_SKU_TYPE",
      IF(J2=0,"UNMAPPED",
         IF(J2>1,"DUPLICATE_MASTER",
            IF(AND(ISNUMBER(C2),C2>0,
                   ISNUMBER(D2),ISNUMBER(E2)),
               "OK",
               "INVALID_VALUE"
            )
         )
      )
   )
)
```

Sao chép tới `H7`. Trạng thái `OK` trong ví dụ nghĩa là **mã đã kiểm tra kiểu, có một khóa tương ứng, lượng/tiền/giá là Number**. Trước khi công bố thực tế vẫn cần **danh mục đúng kỳ**, trạng thái giao dịch, số dòng/batch nguồn và kiểm tra nguồn giá.

Nếu dữ liệu có **dòng hoàn tiền với lượng âm**, quy tắc `C2>0` trong ví dụ bán hàng này **không phù hợp**; phải tách luồng hoàn hoặc sửa hợp đồng và kiểm thử theo grain đúng, không tự coi hoàn là `INVALID_VALUE` trong mọi hệ thống.

### Bước 4: Tính tiền kỳ vọng và chênh lệch khi dòng đủ điều kiện

Tại `F2`:

```excel
=IF(H2="OK",C2*E2,"")
```

Tại `G2`:

```excel
=IF(H2="OK",D2-F2,"")
```

Tại `I2`, lấy tên sản phẩm từ danh mục cùng mã:

```excel
=IF(H2="OK",
    INDEX(DanhMuc!$B$2:$B$6,
          MATCH(B2,DanhMuc!$A$2:$A$6,0)),
    "")
```

Sao chép toàn bộ `F2:I2` đến dòng 7. Phép trừ dùng quy ước:

```text
variance_vnd = actual_amount_vnd - expected_amount_vnd

Chênh âm: thực thu theo dòng thấp hơn giá tham chiếu × lượng.
Chênh dương: thực thu theo dòng cao hơn giá tham chiếu × lượng.
```

**Chênh khác 0 không tự chứng minh lỗi kế toán.** Có thể có giảm giá, phí, chính sách giá theo khách, thời điểm giá thay đổi hoặc quy tắc làm tròn. Đối chiếu chỉ giúp **phát hiện dòng cần giải thích** theo hợp đồng giá đang dùng.

## 6. Kết quả đúng của bộ mẫu và phép đối soát

Sau khi áp dụng các công thức:

| line_id | SKU | Giá tra (VND) | Tiền kỳ vọng | Tiền thực tế | Chênh Actual−Expected | Trạng thái |
|---|---|---:|---:|---:|---:|---|
| L01 | `000101` | 120.000 | 240.000 | 240.000 | 0 | `OK` |
| L02 | `000103` | 350.000 | 350.000 | 350.000 | 0 | `OK` |
| L03 | `000102` | 45.000 | 135.000 | 135.000 | 0 | `OK` |
| L04 | `000104` | 90.000 | 180.000 | 170.000 | **−10.000** | `OK`, cần giải thích giá |
| L05 | `000105` | 65.000 | 65.000 | 65.000 | 0 | `OK` |
| L06 | `000999` | — | — | 50.000 | — | `UNMAPPED` |
| **Tổng 5 dòng có mã hợp lệ** | | | **970.000** | **960.000** | **−10.000** | |

Kết quả quan trọng:

```text
Số dòng raw = 6
Số dòng OK = 5
Số dòng UNMAPPED = 1

Tổng actual toàn nguồn = 1.010.000 VND
Tổng actual của 5 dòng OK = 960.000 VND
Tổng expected của 5 dòng OK = 970.000 VND
Tổng chênh (Actual - Expected) = -10.000 VND

Tiền actual chưa ánh xạ = 50.000 VND

Đối soát phân loại actual:
1.010.000 = 960.000 (OK) + 50.000 (UNMAPPED)
```

**Không công bố 960.000 VND là tổng doanh thu đầy đủ của 6 dòng**, vì vẫn có giao dịch `L06` trị giá 50.000 VND chưa ánh xạ. **Không công bố −10.000 VND là tổn thất đã xác minh**: đó là chênh giá tham chiếu cần giải thích, không phải kết luận nguyên nhân.

### Các công thức kiểm tra tổng

```excel
=COUNTIF(H2:H7,"OK")
// 5

=COUNTIF(H2:H7,"UNMAPPED")
// 1

=SUM(D2:D7)
// 1010000

=SUMIF(H2:H7,"OK",D2:D7)
// 960000

=SUMIF(H2:H7,"OK",F2:F7)
// 970000

=SUMIF(H2:H7,"OK",G2:G7)
// -10000

=SUMIF(H2:H7,"UNMAPPED",D2:D7)
// 50000
```

`SUMIF` và `COUNTIF` phù hợp với các bản Excel cũ. Khi nguồn có nhiều trạng thái lỗi, có thể tạo **bảng thống kê theo trạng thái** để bảo đảm tổng thực tế từ các nhóm loại trừ nhau bằng tổng raw. Không chỉ kiểm tra chênh giá trên nhóm OK; còn cần biết **tổng tiền và số dòng chưa giải quyết**.

## 7. INDEX/MATCH so với VLOOKUP và XLOOKUP

### 7.1. Cùng một tra cứu đơn giá

```excel
// INDEX/MATCH
=INDEX(DanhMuc!$D$2:$D$6,
       MATCH(B2,DanhMuc!$A$2:$A$6,0))

// VLOOKUP tương đương khi SKU nằm ở cột đầu của bảng
=VLOOKUP(B2,DanhMuc!$A$2:$D$6,4,FALSE)
```

Hai công thức cùng trả đơn giá nếu danh mục đúng điều kiện. Nhưng:

| Tiêu chí | `INDEX/MATCH` | `VLOOKUP` | `XLOOKUP` |
|---|---|---|---|
| Dùng trên Excel cũ | **Có** | **Có** | Không trên nhiều bản cũ |
| Tra cứu sang trái | Có, chọn vùng kết quả độc lập | Không trực tiếp khi cột kết quả ở bên trái khóa | Có |
| Phụ thuộc số thứ tự cột | Không cần số cột khi INDEX một dãy | Có, dễ lệch nếu sửa bố cục bảng | Không |
| Tra chính xác | `MATCH(...,0)` | `FALSE` hoặc `0` | Có thể chỉ định chế độ khớp |
| Xử lý nhiều kết quả | Mặc định một vị trí đầu tiên | Mặc định một kết quả đầu tiên | Có nhiều cơ chế hơn nhưng không giải quyết tự động khóa trùng |
| Kiểm tra mã trùng | **Phải bổ sung riêng** | **Phải bổ sung riêng** | **Phải bổ sung riêng** |

Nếu người nhận bắt buộc dùng Excel 2010, không nên gửi workbook phụ thuộc `XLOOKUP` dù tác giả đang làm trên Microsoft 365. Có thể giữ bản hiện đại riêng, nhưng **bản tương thích phải được thử thực sự** trên môi trường đích hoặc bộ kiểm thử phiên bản phù hợp.

### 7.2. Vì sao INDEX/MATCH bền hơn khi chèn cột?

`VLOOKUP` dùng chỉ số `4` để chỉ “cột kết quả thứ tư trong vùng A:D”. Khi thay đổi bố cục, chỉ số này có thể không còn đại diện đúng trường đơn giá. Với `INDEX/MATCH`, vùng trả kết quả chỉ rõ cột `D`; Excel thường điều chỉnh tham chiếu khi người dùng chèn cột vào worksheet.

Tuy nhiên, **không có công thức nào miễn nhiễm với thay đổi schema**. Nếu người tạo workbook xóa, thay tên, di chuyển dữ liệu bằng thao tác không giữ tham chiếu hoặc nhập lại file khác cấu trúc, cần kiểm tra kết quả và cập nhật contract.

## 8. Tra cứu sang trái mà không cần sắp xếp lại bảng nguồn

Giả sử một bảng `CuaHang` có **vùng** ở cột A và **mã cửa hàng** ở cột B:

| Dòng | A: region_name | B: store_code |
|---:|---|---|
| 2 | Bắc | `000201` |
| 3 | Bắc | `000202` |
| 4 | Nam | `000203` |
| 5 | Nam | `000204` |

Người dùng có mã cửa hàng ở `F2` và muốn lấy vùng:

```excel
=INDEX(CuaHang!$A$2:$A$5,
       MATCH(F2,CuaHang!$B$2:$B$5,0))
```

Đây là **tra sang trái** vì cột cần trả `A` nằm **trước** cột khóa `B`. `VLOOKUP` chuẩn không lấy trực tiếp cột ở bên trái khóa, trừ khi tạo vùng hỗ trợ hoặc sắp xếp lại.

**Điều kiện nghiệp vụ:** mỗi mã cửa hàng trong bảng được dùng phải có đúng một vùng trong phạm vi hiệu lực. Nếu cửa hàng đổi vùng theo thời gian, một mã có thể có nhiều phiên bản; `MATCH` chỉ theo mã sẽ chọn bản đầu tiên và có thể gán giao dịch tháng trước vào vùng sai. Khi cần **vùng tại thời điểm bán**, phải sử dụng mapping/dimension có ngày hiệu lực và quy tắc lựa chọn phiên bản, không dùng bảng vùng hiện hành như lời giải cho mọi kỳ.

## 9. Tra cứu hai chiều bằng hai MATCH

`INDEX/MATCH/MATCH` có thể tìm đúng **hàng và cột** khi bảng kế hoạch đặt cửa hàng/SKU theo hàng, tháng theo cột. Đây là mẫu tra cứu hữu dụng trước khi có các hàm hiện đại.

Giả sử worksheet `KeHoach` là số lượng kế hoạch theo SKU, **đơn vị chiếc**:

|   | A | B | C | D |
|---|---|---:|---:|---:|
| **Dòng 1** | `sku_code` | 01/2027 | 02/2027 | 03/2027 |
| **Dòng 2** | `000101` | 100 | 120 | 140 |
| **Dòng 3** | `000102` | 200 | 210 | 220 |
| **Dòng 4** | `000103` | 300 | 310 | 330 |

Lưu ý: ô `B1:D1` là **giá trị Date thực** lần lượt 01/01/2027, 01/02/2027 và 01/03/2027, chỉ hiển thị dạng tháng/năm. `A2:A4` là mã Text.

Giả sử trên sheet `BaoCao`, ô `A8` có SKU `000102` và ô `B7` là Date 01/02/2027. Để tra kế hoạch:

```excel
=INDEX(KeHoach!$B$2:$D$4,
       MATCH($A8,KeHoach!$A$2:$A$4,0),
       MATCH(B$7,KeHoach!$B$1:$D$1,0))
// Kết quả: 210 chiếc
```

- `MATCH($A8,KeHoach!$A$2:$A$4,0)` trả **2**.
- `MATCH(B$7,KeHoach!$B$1:$D$1,0)` trả **2**.
- `INDEX(B2:D4,2,2)` trả ô `C3 = 210`.

`$A8` khóa cột A khi kéo sang phải, còn `B$7` khóa dòng 7 khi kéo xuống. Hai dãy tháng và mã phải có **kiểu và giá trị chuẩn**; chuỗi `"02/2027"` không mặc nhiên bằng Date 01/02/2027.

### Nếu tháng không có trong header

`MATCH(...,0)` trả `#N/A`. Không tự lấy tháng gần nhất khi đang đối chiếu Plan/Actual; nếu yêu cầu dự báo dùng tháng tương đương thì phải có chính sách và nhãn khác. Khi Plan chưa tồn tại, báo cáo nên hiển thị **Chưa có kế hoạch** chứ không tự xem Plan là 0.

## 10. Tra theo hai hoặc nhiều điều kiện trên Excel đời cũ

Trong BI, khóa chỉ duy nhất khi gồm nhiều trường. Ví dụ số đơn `000175` có thể xuất hiện trên cả POS và WEB; cần phân biệt (`source_system`, `source_order_id`). `MATCH` chỉ một điều kiện trên một cột sẽ không bảo đảm đúng.

### 10.1. Cách dễ bảo trì: tạo khóa ghép phụ

Giả sử sheet `MasterOrder` có:

- Cột A: `source_system`.
- Cột B: `source_order_id`, lưu Text.
- Cột C: `amount_vnd`.
- Cột D: `lookup_key`.

Tại `D2`:

```excel
=A2&"|"&B2
```

Tạo khóa tương tự trên sheet cần tra ở ô `E2`, sau đó:

```excel
=INDEX(MasterOrder!$C$2:$C$200,
       MATCH(E2,MasterOrder!$D$2:$D$200,0))
```

Kết quả chỉ đáng dùng khi:

- Dấu `|` không được phép xuất hiện trong thành phần mã theo hợp đồng nguồn; nếu có, dùng **cấu trúc mã hóa an toàn** thay vì nối tùy ý.
- Hai thành phần đã chuẩn hóa **kiểu, khoảng trắng, chữ hoa/thường theo quy tắc nghiệp vụ**.
- Mỗi khóa ghép có **tối đa một bản ghi hợp lệ** ở đúng grain/phiên bản.
- Có kiểm tra trùng bằng `COUNTIF` hoặc kiểm tra dữ liệu độc lập.

Nếu mã có thể chứa dấu `|`, hai tổ hợp khác nhau có thể tạo chuỗi giống nhau khi ghép. Một cách tổng quát hơn là mã hóa có **độ dài cho từng phần** hoặc lưu khóa thành nhiều cột trong kho dữ liệu; đừng chỉ thay dấu phân cách mà không kiểm tra miền ký tự.

### 10.2. Công thức mảng không có cột phụ: khi nào cân nhắc?

Excel cũ cũng có cách dùng `MATCH` trên nhiều điều kiện thông qua phép nhân mảng logic, ví dụ:

```excel
=INDEX(MasterOrder!$C$2:$C$200,
       MATCH(1,
             (MasterOrder!$A$2:$A$200=F2)*
             (MasterOrder!$B$2:$B$200=G2),
             0))
```

Trên nhiều phiên bản Excel **trước mảng động**, cần xác nhận công thức bằng **Ctrl+Shift+Enter** thay vì chỉ Enter. Nếu người nhận không hiểu hoặc công thức dễ bị phá khi chỉnh sửa, nên **ưu tiên cột khóa ghép phụ**: dễ kiểm tra trùng, dễ giải thích, thường dễ tối ưu hơn. Không gửi công thức mảng đòi CSE trong workbook cũ mà chưa thử trên phiên bản nhận.

## 11. Xử lý lỗi #N/A và các lỗi khác mà không che vấn đề

| Biểu hiện | Nguyên nhân thường gặp | Bước xác minh |
|---|---|---|
| `#N/A` | Không có khóa, khác kiểu, khoảng trắng ẩn, vùng tìm chưa đủ | Kiểm tra mã gốc/chuẩn, `ISTEXT`/`LEN`, vùng MATCH |
| `#REF!` | Vùng/bảng hoặc cột được tham chiếu bị xóa hay không còn hợp lệ | Kiểm tra sheet, tên vùng, cột và liên kết |
| `#VALUE!` | Dữ liệu/đối số không đúng kiểu, phép tính trên Text không chuyển được | Kiểm tra kiểu của số lượng/đơn giá và công thức |
| `#NAME?` | Tên hàm, named range hoặc cú pháp không nhận diện, ví dụ hàm đời mới trong Excel cũ | Kiểm tra phiên bản, ngôn ngữ hàm và tên |
| Trả số nhưng sai | Mã trùng, tra gần đúng, lệch phạm vi vùng, sai kỳ hiệu lực | Kiểm tra khóa duy nhất, tham số `0`, đối soát |
| Trả 0 bất thường | Ô đích trống, công thức dùng `IFERROR(...,0)` hoặc ép kiểu không đúng | Tách trạng thái nguồn và giá trị thật |

### 11.1. Vì sao `IFERROR(...,0)` thường nguy hiểm?

```excel
=IFERROR(
    INDEX(DanhMuc!$D$2:$D$6,
          MATCH(B2,DanhMuc!$A$2:$A$6,0)),
    0
)
```

Khi `B2=000999` không có trong danh mục, công thức trả **0 VND**. Người đọc có thể hiểu sai rằng sản phẩm có đơn giá thật bằng 0, khiến doanh thu kỳ vọng thấp hơn hoặc tạo chênh lệch giả.

**Cách tốt hơn:** giữ trạng thái `UNMAPPED`, `DUPLICATE_MASTER` hoặc `INVALID_VALUE` như phần 5 và chỉ tính tiền khi `OK`. Nếu muốn dùng `IFERROR` (Excel 2007+), nên trả nhãn ngoại lệ phù hợp sau khi đã xác minh lỗi có thể xảy ra, không gom mọi lỗi thành số 0.

### 11.2. Tương thích với Excel 2003: dùng IF + ISNA

Vì `IFERROR` chưa tồn tại trên Excel 2003, có thể kiểm tra riêng `#N/A`:

```excel
=IF(
    ISNA(MATCH(B2,DanhMuc!$A$2:$A$6,0)),
    "UNMAPPED",
    INDEX(DanhMuc!$D$2:$D$6,
          MATCH(B2,DanhMuc!$A$2:$A$6,0))
)
```

Ví dụ này minh họa xử lý khi **không tìm thấy** nhưng vẫn cần **kiểm tra khóa trùng và kiểu** bằng cột riêng. Việc tính `MATCH` hai lần có thể kém hiệu quả; với bảng lớn hãy dùng cột vị trí hỗ trợ hoặc một luồng làm sạch đã kiểm tra.

`ISNA` chỉ xử lý `#N/A`, không biến tất cả `#REF!`/`#VALUE!` thành giá trị hợp lệ. Đây là lợi ích khi cần phân biệt các nhóm lỗi.

### 11.3. IFNA và XLOOKUP không phải giải pháp cho yêu cầu phiên bản cũ

`IFNA` chỉ bắt `#N/A` và có từ Excel 2013. `XLOOKUP` có tham số `if_not_found` nhưng không có trong nhiều bản Excel cũ. Chọn hàm theo **nền tảng sử dụng thật**; không thay công thức tương thích bằng công thức mới chỉ vì trên máy người viết chạy được.

## 12. Kiểm tra khóa trùng, kiểu dữ liệu và mã có số 0 đầu

### 12.1. Trùng khóa khiến kết quả có vẻ đúng mà vẫn sai

Giả sử `DanhMuc` thêm một dòng thứ sáu có mã `000103` nhưng đơn giá **340.000 VND**, trong khi dòng cũ `000103` có giá **350.000 VND**. Công thức `MATCH("000103",...,0)` sẽ lấy một bản khớp đầu tiên theo thứ tự vùng, không tự quyết định **giá nào có hiệu lực**.

Đối với một danh mục chỉ nên có **một giá áp dụng tại thời điểm tra cứu**, đây là **lỗi hoặc mô hình thiếu ngày/phiên bản**. Khi thêm dòng, phải mở rộng phạm vi tìm và kiểm tra `COUNTIF`:

```excel
=COUNTIF(DanhMuc!$A$2:$A$7,"000103")
// Kỳ vọng: 2 trong tình huống trùng vừa mô tả
```

Không chọn giá 340.000 hay 350.000 chỉ vì một giá xuất hiện trước. Nếu hai dòng có **ngày hiệu lực khác nhau**, cần tra theo **SKU và ngày giao dịch** với khoảng hiệu lực không chồng lấn; `MATCH` đơn điều kiện theo SKU không đủ.

### 12.2. Mã số 0 đầu: đừng chuyển sang Number

Nếu `B2` chứa mã Text `"000101"` nhưng danh mục bị đọc thành số `101`, kết quả tra có thể `#N/A` hoặc so khớp không đúng kỳ vọng. Ngược lại, chỉ dùng định dạng hiển thị `000000` trên số 101 **không biến nó thành khóa Text `"000101"`**.

Trước khi tra:

```excel
=ISTEXT(B2)
// TRUE nếu mã giao dịch đang là Text

=LEN(B2)
// 6 với mã "000101"

=ISTEXT(DanhMuc!A2)
// TRUE nếu mã danh mục đang là Text
```

Nếu Excel đã làm hỏng mã dài **quá 15 chữ số có nghĩa** vì từng coi nó là Number, **không thể khôi phục chắc chắn bằng TEXT hoặc định dạng**. Hãy lấy lại mã gốc từ nguồn và nhập lại như Text.

### 12.3. Khoảng trắng và ký tự ẩn

`"000101"` và `"000101 "` khác độ dài. Có thể chuẩn hóa chuỗi bằng cột phụ:

```excel
=TRIM(SUBSTITUTE(B2,CHAR(160)," "))
```

`CHAR(160)` xử lý khoảng trắng không ngắt dòng thông dụng; nó **không bao phủ mọi ký tự Unicode vô hình**. Chỉ TRIM khi hợp đồng mã **không cho phép khoảng trắng có ý nghĩa**, và phải giữ cột raw để kiểm toán. Không ép mọi mã thành chữ hoa nếu nguồn coi chữ hoa và chữ thường là hai mã khác nhau.

### 12.4. Kiểm tra danh mục trước khi dùng

Một quy trình danh mục nên xác minh:

1. Mã không thiếu; kiểu Text và miền ký tự hợp lệ.
2. Mỗi khóa có **một bản hiện hành** (hoặc các phiên bản ngày hiệu lực không chồng lấn).
3. Đơn giá là Number hợp lệ, cùng VND, cùng cơ sở VAT/giảm giá.
4. Các mã không ánh xạ đã được ghi ngoại lệ và xử lý theo chủ nguồn.
5. Không có `COUNTIF` trùng bất ngờ sau khi hợp nhất dữ liệu nhiều hệ thống.

**Phải kiểm tra nguồn trước khi tin vào kết quả lookup.** Một mã được tìm thấy chưa bảo đảm đúng sản phẩm khi danh mục được cấp mã theo cửa hàng, hệ thống hoặc ngày hiệu lực khác nhau.

## 13. Tham chiếu tuyệt đối, vùng động và hiệu năng workbook

### 13.1. Các kiểu tham chiếu

| Cú pháp | Khi sao chép xuống/sang phải | Dùng cho |
|---|---|---|
| `B2` | Cả cột và hàng có thể đổi | SKU của dòng hiện tại |
| `$B2` | Khóa cột B, hàng thay đổi | SKU khi sao chép công thức sang phải |
| `B$2` | Cột thay đổi, khóa hàng 2 | Header tháng khi sao chép ngang |
| `$B$2` | Cả hai cố định | Một ô tham chiếu cấu hình/nguồn |
| `$A$2:$A$6` | Vùng cố định | Danh mục nhỏ có phạm vi đã biết |

Trong tra cứu ở phần 5, chỉ giữ khóa dòng `B2` **tương đối**, còn vùng danh mục **tuyệt đối**. Nếu không có `$`, khi kéo công thức từ dòng 2 xuống dòng 7, Excel có thể đổi vùng tìm từ `A2:A6` sang `A7:A11` và gây `#N/A` hoặc tra nhầm.

### 13.2. Khi danh mục có thêm dữ liệu

Các lựa chọn:

- **Mở rộng vùng có kiểm soát:** cập nhật từ `$A$2:$A$6` sang `$A$2:$A$500` khi data owner xác nhận chiều dài nguồn và kiểm tra phần dư.
- **Excel Table/structured references:** thuận tiện trong Excel 2007+ nếu workbook tương thích với phiên bản nhận; **không dùng khi bắt buộc Excel 2003**.
- **Named range:** đặt tên nguồn, có thể cấu hình mở rộng; phải kiểm tra cách vùng tên cập nhật và file nhận có hỗ trợ.
- **Xử lý upstream:** Power Query/SQL tạo bảng chuẩn và kiểm tra khóa, Excel chỉ trình bày/đối chiếu khi dữ liệu vượt quy mô phù hợp.

**Không nên dùng tham chiếu toàn cột bừa bãi** như `MATCH(B2,DanhMuc!A:A,0)` trong hàng chục nghìn dòng công thức trên máy cũ: có thể làm tính toán chậm hoặc tạo phụ thuộc lớn. Phân vùng dữ liệu thực tế và đo hiệu năng.

### 13.3. Cột vị trí hỗ trợ để giảm tính toán lặp

Nếu bảng lớn, tại `K2` có thể lưu vị trí:

```excel
=IF(J2=1,MATCH(B2,DanhMuc!$A$2:$A$6,0),"")
```

Sau đó đơn giá ở `E2`:

```excel
=IF(ISNUMBER(K2),
    INDEX(DanhMuc!$D$2:$D$6,K2),
    "")
```

Và tên ở `I2` tương tự dùng `INDEX(DanhMuc!$B$2:$B$6,K2)`. Cách này tránh chạy `MATCH` lại cho từng cột kết quả, nhưng phải kiểm tra **K2 không cũ** khi danh mục thay đổi và tham chiếu được cập nhật. Khi có nhiều cột tra và lượng bản ghi lớn, giải pháp xử lý dữ liệu upstream có thể đáng tin hơn công thức dày đặc.

## 14. Liên kết workbook bên ngoài và cập nhật có kiểm soát

Một workbook đối chiếu thường được tách thành:

- `BaoCao_Thang11.xlsx`: kết quả theo kỳ và công thức.
- `DanhMuc_SanPham.xlsx`: master giá, nhóm sản phẩm hoặc thuộc tính.

`INDEX/MATCH` có thể tham chiếu workbook khác, nhưng độ ổn định phụ thuộc vào **đường dẫn, tên tệp, tên sheet, quyền truy cập và phiên bản master**. Khi master đổi đường dẫn hoặc chưa được cập nhật, báo cáo có thể dùng giá cũ hoặc báo lỗi liên kết.

### Thực hành an toàn

1. Có **data owner** và phiên bản master/phạm vi hiệu lực rõ ràng.
2. Trước lần đối soát chính thức, xác nhận **file master là bản được duyệt**, không chỉ là bản gần nhất theo tên tệp.
3. Lưu **nguồn/phiên master, kỳ, as-of và người kiểm tra** trong một vùng metadata.
4. Kiểm tra cài đặt **Update Links** và tình huống nguồn không có sẵn. Không tự cho phép liên kết/nguồn ngoài không đáng tin.
5. Không cố “cho hết lỗi” bằng cách chuyển các công thức đang lỗi thành giá trị 0 hoặc sao chép giá từ kỳ trước mà không gắn nhãn.
6. Với báo cáo đã ký duyệt, lưu **bản chụp dữ liệu tra và kết quả đối chiếu** để có thể tái hiện ngay cả khi master về sau đổi.

**Liên kết ngoài không tạo ra lịch sử nghiệp vụ.** Nếu muốn kiểm tra giá của đơn ngày 15/11, cần đơn giá **có hiệu lực ngày 15/11**, không nhất thiết là giá đang ở file master ngày 15/12.

## 15. Kiểm chứng chéo bằng hai cách tính độc lập

Để kiểm thử workbook, không nên chỉ nhìn thấy giá xuất hiện đúng ở vài dòng. Hãy so cả **từng dòng, tổng tiền, số dòng lỗi và giá trị bị ảnh hưởng**.

### 15.1. Bốn phép kiểm cơ bản

| Phép kiểm | Công thức/logic | Kết quả bộ mẫu phần 6 |
|---|---|---|
| Số dòng raw | `COUNTA(A2:A7)` khi line_id không rỗng | **6** |
| Số dòng đủ điều kiện | `COUNTIF(H2:H7,"OK")` | **5** |
| Số dòng không ánh xạ | `COUNTIF(H2:H7,"UNMAPPED")` | **1** |
| Actual của dòng OK | `SUMIF(H2:H7,"OK",D2:D7)` | **960.000 VND** |
| Expected của dòng OK | `SUMIF(H2:H7,"OK",F2:F7)` | **970.000 VND** |
| Chênh của dòng OK | `SUMIF(H2:H7,"OK",G2:G7)` | **−10.000 VND** |
| Actual không ánh xạ | `SUMIF(H2:H7,"UNMAPPED",D2:D7)` | **50.000 VND** |
| Tổng actual raw | `SUM(D2:D7)` | **1.010.000 VND** |

Một kiểm chứng độc lập khác ở nhóm đã phân loại:

```text
SUM(actual OK) - SUM(expected OK)
  = 960.000 - 970.000
  = -10.000 VND

SUM(variance OK)
  = -10.000 VND

Hai phép tính cùng kết quả trong phạm vi OK.

SUM(actual OK) + SUM(actual UNMAPPED)
  = 960.000 + 50.000
  = 1.010.000 VND
  = tổng actual raw.
```

Đây là **kiểm tra tính nhất quán nội bộ**, chưa chứng minh đủ giao dịch nguồn. Phải đối chiếu số dòng theo file/API, trạng thái đơn, kỳ ghi nhận và control totals của hệ thống nguồn nếu báo cáo dùng để ra quyết định chính thức.

### 15.2. Một giá khác giá tham chiếu chưa đủ để kết luận vi phạm

Dòng `L04` có Actual **170.000 VND** và Expected **180.000 VND**, chênh **−10.000 VND**. Các câu hỏi cần điều tra:

- Có chương trình giảm giá 10.000 VND hoặc chiết khấu ở cấp đơn không?
- Giá catalog có hiệu lực đúng ngày bán không?
- Giá đã gồm/chưa gồm VAT như Actual?
- Có giảm giá được ghi ở cột khác khiến Amount thực tế không nên bằng `quantity × reference_price`?
- Có thay đổi đơn vị đóng gói hoặc quy tắc làm tròn không?

Khi một khoản chênh đã có bằng chứng hợp lệ, có thể thêm trường `variance_reason` và `approved_by`, nhưng **không sửa đơn giá tham chiếu chỉ để chênh bằng 0**.

## 16. Khi nào INDEX/MATCH không nên là công cụ chính?

`INDEX/MATCH` là giải pháp tra cứu mạnh cho bảng phẳng, nhưng có giới hạn:

| Tình huống | Vì sao lookup một dòng không đủ | Hướng xử lý |
|---|---|---|
| Một mã có nhiều giá theo ngày hiệu lực | `MATCH` lấy bản đầu, không xét khoảng thời gian | Thiết kế master có lịch sử; tra SKU và ngày, kiểm tra một phiên bản hợp lệ |
| Cửa hàng có nhiều vùng trong lịch sử | Dùng vùng hiện tại làm sai báo cáo lịch sử | Dimension SCD2 với ngày hiệu lực, liên kết đúng kỳ |
| Hàng triệu dòng cần tra nhiều cột | Công thức lặp gây chậm, workbook lớn | SQL/Power Query/kho dữ liệu rồi đưa bảng đã đối soát vào Excel |
| Quan hệ nhiều–nhiều hợp lệ | Một khóa có nhiều bản ghi kết quả | Tạo bảng bridge, quy tắc phân bổ và measure phù hợp |
| Mã trùng giữa POS và WEB | Khóa đơn một cột không duy nhất | Ghép namespace, xác minh khóa nguồn |
| Yêu cầu đối soát tài chính có kiểm toán | Một công thức không xác nhận đủ nguồn, phân quyền và phiên bản | Pipeline chất lượng, control totals, log và người duyệt |
| Nhiều người sửa danh mục trực tiếp | Master thay đổi không kiểm soát | Quản trị dữ liệu và quy trình phát hành phiên bản |

**Tương thích với Excel đời cũ không có nghĩa phải cố xử lý toàn bộ ETL trong workbook.** Có thể dùng SQL hoặc Power Query ở nơi hỗ trợ để tạo **tệp nguồn đã làm sạch**, rồi phân phối một workbook Excel cũ chỉ dùng `INDEX/MATCH` và các phép kiểm cần thiết. Cần giữ ranh giới trách nhiệm và tài liệu giải thích nguồn.

## 17. Đưa kết quả vào Excel, Power BI, Tableau và Looker

| Nền tảng | Cách sử dụng hợp lý | Điểm kiểm tra |
|---|---|---|
| **Excel đời cũ** | `INDEX/MATCH`, vùng cố định, cột khóa ghép, `COUNTIF/SUMIF` và trạng thái lỗi | Hàm có được hỗ trợ? Mã có đúng kiểu, không trùng, không mất vùng mới? |
| **Excel mới/Power Query** | Có thể nhập master định dạng chuẩn, tra cứu bằng merge có kiểm tra cardinality; giữ bản công thức tương thích nếu người nhận cần | `Changed Type`, locale, lỗi merge, mapping lịch sử |
| **Power BI** | Mô hình dimension/fact với khóa và measure được định nghĩa; dùng Excel đối chứng mẫu thay vì tái tạo lookup ở từng biểu đồ | RLS, relationship 1–n, bản ghi mồ côi, chênh sau JOIN |
| **Tableau** | Dùng nguồn đã chuẩn hoặc relationship/join được kiểm tra | Dòng trùng, filter theo ngày hiệu lực, tổng tiền trước/sau liên kết |
| **Looker** | Định nghĩa khóa thực và measure trong semantic model trên dữ liệu được chuẩn hóa | Fanout JOIN, số liệu đã đối soát, quyền và phiên bản nguồn |

Một mã `000103` phải giữ **cùng định danh** khi đi từ Excel sang hệ BI, còn phép tính tiền phải có **cùng đơn vị và quy tắc ghi nhận**. Không nên dùng `INDEX/MATCH` để vá thủ công một mapping mà kho dữ liệu hoặc semantic model khác lại dùng quy tắc trái ngược; như vậy hai báo cáo sẽ cho kết quả khó giải thích.

## 18. Bài thực hành: tra đơn giá bằng INDEX/MATCH và đối chiếu tiền

**Tình huống độc lập** với bộ mẫu ở phần 4–6. Một công ty giả định phân phối văn phòng phẩm và phụ kiện. Workbook phải dùng được trên **Excel 2010**, do đó **không dùng `XLOOKUP`, `XMATCH` hoặc các hàm mảng động**. Tệp nhận dữ liệu ngày **15/12/2026**; tiền là VND chưa VAT, giao dịch được xem là dòng bán hoàn tất với lượng dương, không có hoàn tiền hoặc phí khác. Đơn giá danh mục là **đơn giá tham chiếu**, không có nghĩa mọi chênh là sai phạm.

### 18.1. Danh mục đã chốt

Worksheet `DanhMuc`:

| Dòng | A: sku_code (Text) | B: product_name | C: product_group | D: reference_unit_price_vnd |
|---:|---|---|---|---:|
| 2 | `000201` | Bút | Văn phòng | 20.000 |
| 3 | `000202` | Sổ | Văn phòng | 80.000 |
| 4 | `000203` | Bộ sạc | Phụ kiện | 150.000 |
| 5 | `000204` | Bình giữ nhiệt | Phụ kiện | 120.000 |
| 6 | `000205` | Dây cáp | Phụ kiện | 50.000 |

### 18.2. Dòng giao dịch cần kiểm tra

Worksheet `GiaoDich`:

| Dòng | A: line_id | B: sku_code (Text) | C: quantity | D: actual_amount_vnd |
|---:|---|---|---:|---:|
| 2 | Q01 | `000201` | 3 | 60.000 |
| 3 | Q02 | `000202` | 2 | 160.000 |
| 4 | Q03 | `000203` | 1 | 145.000 |
| 5 | Q04 | `000204` | 2 | 240.000 |
| 6 | Q05 | `000205` | 4 | 200.000 |
| 7 | Q06 | `000299` | 1 | 70.000 |
| 8 | Q07 | `000203` | 1 | 150.000 |

Tất cả mã SKU nguồn được giả định đã nhập **Text**, số lượng/tiền là Number hợp lệ. Danh mục ban đầu không có SKU trùng. Dòng `Q06` có mã chưa ánh xạ. **Bộ bài tập là dữ liệu giả định; chưa có chứng cứ đối soát đủ mọi nguồn của doanh nghiệp.**

### 18.3. Nhiệm vụ

1. Viết công thức `MATCH` với `0` để xác định vị trí mã `000203`; giải thích vì sao vị trí không phải số dòng worksheet.
2. Dùng `INDEX/MATCH` lấy đơn giá tham chiếu cho từng dòng; sử dụng `$` phù hợp để sao chép công thức tới dòng 8.
3. Tạo `master_key_count`, `lookup_status`, `expected_amount_vnd` và `variance_vnd`. Nếu mã không có danh mục, **không tạo expected bằng 0**.
4. Tính **tổng actual raw**, **actual/expected của các dòng ánh xạ**, **chênh đối chiếu** và **tiền chưa ánh xạ**.
5. Nêu ý nghĩa của chênh giá trên dòng `Q03` và ba thông tin cần kiểm tra trước khi quyết định lỗi hay giảm giá hợp lệ.
6. Giả sử danh mục được bổ sung **một dòng `000203` khác có giá 149.000 VND**. Trình bày kết quả `MATCH`/`COUNTIF` và cách xử lý; tính số dòng bị ảnh hưởng. **Không chọn tự động giá của bản đứng trước.**
7. Mô tả cách tra cứu **hai điều kiện** (`source_system` và `order_id`) trong Excel 2010, cũng như những điều kiện cần kiểm soát để khóa ghép không va chạm.
8. Nếu phải gửi tệp cho người dùng **Excel 2003**, hãy chỉ ra những công thức/hành vi nên tránh và đề xuất bộ hàm tối thiểu.
9. Nêu ít nhất **sáu kiểm tra** để xác nhận workbook đủ điều kiện phục vụ báo cáo BI định kỳ.

### 18.4. Gợi ý tự đối chiếu

**Bộ kết quả trước khi thêm dòng danh mục trùng:**

| line_id | Giá tra | Expected | Actual | Actual−Expected | Trạng thái |
|---|---:|---:|---:|---:|---|
| Q01 | 20.000 | 60.000 | 60.000 | 0 | `OK` |
| Q02 | 80.000 | 160.000 | 160.000 | 0 | `OK` |
| Q03 | 150.000 | 150.000 | 145.000 | **−5.000** | `OK`, cần giải thích |
| Q04 | 120.000 | 240.000 | 240.000 | 0 | `OK` |
| Q05 | 50.000 | 200.000 | 200.000 | 0 | `OK` |
| Q06 | — | — | 70.000 | — | `UNMAPPED` |
| Q07 | 150.000 | 150.000 | 150.000 | 0 | `OK` |
| **Tổng các dòng OK** | | **960.000** | **955.000** | **−5.000** | |

```text
Số dòng raw               = 7
Số dòng OK                = 6
Số dòng UNMAPPED          = 1

Actual raw                = 1.025.000 VND
Actual của 6 dòng OK      =   955.000 VND
Expected của 6 dòng OK    =   960.000 VND
Chênh Actual - Expected   =    -5.000 VND
Actual chưa ánh xạ        =    70.000 VND

Kiểm tra: 955.000 + 70.000 = 1.025.000 VND
```

Tra mã `000203` trong `DanhMuc!A2:A6` bằng `MATCH(...,0)` trả **3** (tương ứng ô A4). Hai dòng giao dịch Q03 và Q07 cùng dùng SKU này nhưng là **hai dòng bán riêng**, không phải bản trùng của nhau; không loại một dòng chỉ vì mã SKU giống nhau.

**Khi bổ sung một dòng danh mục trùng `000203`:**

- Phạm vi master mới là `A2:A7`; `COUNTIF` cho mã này trả **2**.
- `MATCH` thông thường vẫn trả **vị trí bản khớp đầu tiên** theo thứ tự vùng, nên không biết giá 150.000 hay 149.000 là giá đúng.
- **Hai dòng Q03 và Q07** đang dùng mã `000203` phải chuyển sang `DUPLICATE_MASTER`, dừng dùng giá tra cho chúng cho tới khi chủ master xác minh phiên bản/ngày hiệu lực.
- Khi tạm giữ hai dòng này ngoài phần đã đối chiếu, actual các dòng `OK` còn lại là `60.000+160.000+240.000+200.000=660.000 VND`, với expected cũng **660.000 VND**. Actual bị tạm giữ do trùng master là **145.000 + 150.000 = 295.000 VND**, ngoài ra **70.000 VND** chưa ánh xạ. Đối soát phân loại: `660.000 + 295.000 + 70.000 = 1.025.000 VND`.

Nếu chỉ sao chép một công thức cũ vẫn có vùng `A2:A6`, nó **không nhận ra dòng danh mục mới ở A7**; đây cũng là lý do phải kiểm soát **phạm vi tra cứu** và quản trị master khi cập nhật.

### 18.5. Bài học từ kết quả

Chênh `−5.000 VND` của Q03 là **cảnh báo cần điều tra chính sách giá**, không tự động là thất thoát. Sau khi master trùng, **không tiếp tục công bố kết quả 955.000/960.000 như đã xác minh**, vì điều kiện duy nhất của khóa không còn được bảo đảm. Chỉ khi xử lý ngoại lệ, đối soát đủ nguồn và có người duyệt mới được sử dụng kết quả trong báo cáo chính thức.

## 19. Checklist khi bàn giao workbook tương thích Excel cũ

- [ ] Đã xác định **phiên bản Excel thấp nhất** phải hỗ trợ và thử các công thức trên phiên đó.
- [ ] Các công thức tra cứu chính sử dụng `INDEX`, `MATCH` và **`match_type=0`** đối với mã định danh.
- [ ] Không dùng `XLOOKUP`, `XMATCH`, `FILTER`, dynamic arrays hoặc các hàm chưa hỗ trợ trong workbook dành cho Excel cũ.
- [ ] Nếu cần Excel 2003, đã tránh `IFERROR`, `SUMIFS`, `COUNTIFS` và phụ thuộc vào Excel Tables/định dạng mới; có phương án `IF` + `ISNA`.
- [ ] Mã SKU/cửa hàng/đơn là **Text**, có số 0 đầu và đủ namespace; kiểu hai bảng tương thích.
- [ ] Các dãy INDEX và MATCH **cùng kích thước, thứ tự**; vùng được khóa bằng `$` khi sao chép.
- [ ] Phạm vi tra cứu có cơ chế **bao gồm danh mục mới** hoặc có cổng phát hiện dữ liệu ngoài phạm vi.
- [ ] Master đã kiểm tra **mỗi khóa có đúng một bản hợp lệ trong kỳ**, không chọn ngẫu nhiên bản đầu khi mã trùng.
- [ ] Dữ liệu nhiều hệ thống có **khóa ghép** an toàn, hoặc dùng mô hình ánh xạ đúng grain/ngày hiệu lực.
- [ ] `#N/A`, `#REF!`, `#VALUE!` và `#NAME?` được phân loại; không dùng `IFERROR(...,0)` để che lỗi quan trọng.
- [ ] Mỗi giao dịch có trạng thái như `OK`, `UNMAPPED`, `DUPLICATE_MASTER` hoặc `INVALID_VALUE` và được thống kê.
- [ ] Expected chỉ tính khi **lượng, đơn giá, mã và phạm vi** hợp lệ; các ngoại lệ không bị mặc định thành doanh thu 0.
- [ ] Đã so **Actual raw = Actual hợp lệ + Actual ngoại lệ** và **Actual OK − Expected OK = tổng variance OK**.
- [ ] Chênh giá tham chiếu có nguyên nhân/bằng chứng trước khi kết luận sai phạm, không chỉ dựa vào dấu số.
- [ ] Liên kết ngoài workbook có quyền, đường dẫn, phiên master và thời điểm cập nhật được xác nhận.
- [ ] Đã kiểm tra tính đủ nguồn, trùng giao dịch, đơn vị tiền, VAT, trạng thái và ngày hiệu lực trước khi công bố KPI.
- [ ] Tệp Excel, Power BI, Tableau và Looker dùng **cùng định danh và định nghĩa chỉ số**, không phát sinh quy tắc tra cứu riêng mâu thuẫn.
- [ ] Có người chịu trách nhiệm, ngày kiểm tra, phiên bản workbook/master và danh sách ngoại lệ chưa giải quyết.

**Kết luận:** `INDEX` và `MATCH` là cặp hàm tra cứu bền vững khi cần chia sẻ workbook cho người dùng **Excel đời cũ**. Giá trị của chúng trong BI không chỉ nằm ở việc thay thế `VLOOKUP` hay `XLOOKUP`, mà ở khả năng thiết kế một chuỗi kiểm tra **mã nguồn → khóa duy nhất → giá trị tham chiếu → chênh lệch → ngoại lệ → đối soát**. Khi công thức chính xác được kết hợp với dữ liệu và quy trình kiểm chứng đúng, workbook Excel cũ vẫn có thể đóng góp vào hệ thống báo cáo đáng tin cậy.
