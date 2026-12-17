# Phát hiện khóa trùng khiến tra cứu chỉ trả về một trong nhiều kết quả

## 1. Vấn đề: tìm thấy một kết quả chưa chắc đã tra cứu đúng

Trong **BUSINESS_INTELLIGENCE**, nhóm phân tích thường dùng Excel để nối danh sách bán hàng với danh mục sản phẩm, mã cửa hàng, nhóm khách hàng hoặc kế hoạch doanh thu. Công thức như `XLOOKUP`, `VLOOKUP` hay `INDEX` kết hợp `MATCH` có thể trả về một nhãn trông hoàn toàn hợp lý. Nhưng nếu **khóa tra cứu xuất hiện nhiều lần** trong bảng tham chiếu, kết quả đó có thể chỉ là **một trong nhiều kết quả khả dĩ**, chứ chưa phải kết quả được nghiệp vụ công nhận.

Ví dụ, mã sản phẩm `P02` có hai dòng trong danh mục: một dòng ghi **Điện tử**, dòng kia ghi **Gia dụng**. `XLOOKUP` có thể trả về **Điện tử** vì đó là dòng khớp đầu tiên. Khi thứ tự dữ liệu thay đổi, một phép tra cứu đầu tiên có thể cho câu trả lời khác dù bản thân đơn bán không thay đổi. Nếu báo cáo doanh thu theo nhóm hàng dùng kết quả này mà không kiểm tra khóa trùng, phân tích cơ cấu sản phẩm sẽ thiếu tin cậy.

Điểm cần nhớ: **khóa trùng trong bảng tra cứu không luôn là lỗi dữ liệu**. Đó có thể là thay đổi theo thời gian, một quan hệ một–nhiều có chủ đích, hay hai tenant dùng chung mã. Vấn đề thực sự là **đặt sai giả định “một khóa chỉ có một kết quả” khi thiết kế phép tra cứu**.

Bài học thuộc chương **Tra cứu và đối chiếu Excel**, gắn với mục tiêu chuẩn hóa dữ liệu, lập mô hình, kiểm tra số liệu và xây báo cáo bằng Excel, Power BI, Tableau hoặc Looker. Sau bài, người học có thể:

1. Giải thích tại sao `XLOOKUP`, `VLOOKUP` và `INDEX/MATCH` có thể âm thầm che giấu khóa trùng.
2. Dùng `COUNTIF`, `COUNTIFS` và `FILTER` phát hiện khóa trùng, xem mọi kết quả khớp và kiểm tra xung đột.
3. Phân biệt **khóa thiếu**, **khóa duy nhất**, **khóa trùng kỹ thuật**, **lịch sử hợp lệ** và **quan hệ một–nhiều**.
4. Thiết kế cột trạng thái an toàn trước khi cho phép ánh xạ nhóm hàng hay chỉ số lên dashboard.
5. Đối soát **số dòng, số khóa và số tiền**, tránh kết luận sai khi một phép nối nhân dòng hoặc đánh rơi dòng.
6. Chọn khóa ghép hoặc khóa có hiệu lực theo thời gian thay vì tùy tiện xóa trùng hay lấy bản mới nhất.

## 2. Một tra cứu một giá trị khác với một phép nối dữ liệu

Giả sử bảng `Sales` chứa mã sản phẩm của từng dòng bán, còn `Map` chứa nhóm hàng theo mã sản phẩm. Một phép tra cứu dạng:

```excel
=XLOOKUP(C2,Map!$A$2:$A$7,Map!$B$2:$B$7,"NOT_FOUND",0)
```

có nghĩa: tìm `C2` trong cột mã của `Map`, rồi trả về **một giá trị** ở cột nhóm hàng. Đối số cuối `0` yêu cầu **khớp chính xác**, nhưng **không yêu cầu khóa là duy nhất**. Mặc định, XLOOKUP tìm từ trên xuống và trả về **kết quả khớp đầu tiên**.

Các hàm cần phân biệt:

| Công cụ/hàm | Với nhiều dòng cùng khóa | Điều phải kiểm tra |
| --- | --- | --- |
| `XLOOKUP` (khớp chính xác, tìm đầu tiên) | Trả **một** giá trị, thường ở dòng đầu tiên khớp | Có bao nhiêu dòng khớp? Chúng có cùng nghĩa không? |
| `XLOOKUP` với `search_mode=-1` | Trả **một** giá trị khớp từ cuối lên | “Dòng cuối” có thực sự là bản được duyệt không? |
| `VLOOKUP(...,FALSE)` hoặc `VLOOKUP(...,0)` | Trả giá trị đầu tiên tìm được trong cột khóa đầu bảng | Đừng nhầm khớp chính xác với khóa duy nhất |
| `INDEX(...,MATCH(...,0))` | `MATCH` chỉ trả **vị trí khớp đầu** | Cần kiểm tra số lần khóa xuất hiện riêng |
| `FILTER` | Có thể trả **tất cả các dòng** phù hợp điều kiện | Kết quả nhiều dòng cần được xử lý/đánh giá, không tự chọn một |
| Power Query `Merge` | Có thể tạo **nhiều dòng sau khi mở rộng** bảng đối chiếu | Mối quan hệ một–nhiều sẽ nhân bản ghi bên trái |

**Khớp chính xác ≠ khớp duy nhất.** Tăng độ chính xác cho `VLOOKUP` bằng `FALSE` chỉ ngăn tình huống tìm gần đúng theo thứ tự, không ngăn một mã có hai nhóm hàng.

### 2.1. “Đúng một kết quả” là một hợp đồng dữ liệu

Trước khi tra cứu, phải xác định **grain của bảng tham chiếu**:

- Nếu bảng là **danh mục nhóm hiện hành**, mong đợi một dòng cho mỗi `ProductCode` trong đúng tenant/phạm vi.
- Nếu bảng là **lịch sử phân nhóm**, grain có thể là `ProductCode + EffectiveFrom` hoặc một phiên bản riêng; khóa sản phẩm **được phép lặp qua các kỳ**.
- Nếu một sản phẩm thuộc **nhiều chiến dịch**, nhiều dòng cho cùng sản phẩm có thể là hợp lệ; phép tra cứu một giá trị không đủ biểu diễn quan hệ.
- Nếu cùng mã sản phẩm được dùng ở **hai công ty/tenant**, khóa đúng có thể là `TenantID + ProductCode`, không chỉ `ProductCode`.

Đừng chọn thuật toán tra cứu trước khi trả lời: **bảng này cam kết quan hệ 1–1, nhiều–1 hay 1–nhiều ở mức chi tiết nào?**

## 3. Ví dụ dữ liệu giả định: một mã có hai nhóm hàng

Tạo hai sheet Excel là **`Sales`** và **`Map`**. Đây là dữ liệu minh họa cho thực hành, không phải dữ liệu doanh nghiệp thật. Các giao dịch đều là dòng bán đã được xác nhận hoàn tất trong tháng **11/2026**, đơn vị tiền **VND chưa VAT**; mỗi `LineID` chỉ xuất hiện một lần và không có yếu tố hoàn tiền trong ví dụ.

### 3.1. Sheet Sales: 6 dòng bán

Đặt các cột ở hàng 1, nhập dữ liệu vào **hàng 2–7**:

| Hàng | A – LineID | B – SaleDate | C – ProductCode | D – Qty | E – UnitPriceVND | F – AmountVND |
| ---: | --- | --- | --- | ---: | ---: | ---: |
| 2 | L01 | 01/11/2026 | P01 | 2 | 100.000 | **200.000** |
| 3 | L02 | 02/11/2026 | P02 | 1 | 300.000 | **300.000** |
| 4 | L03 | 03/11/2026 | P02 | 2 | 300.000 | **600.000** |
| 5 | L04 | 04/11/2026 | P03 | 1 | 400.000 | **400.000** |
| 6 | L05 | 05/11/2026 | P04 | 1 | 600.000 | **600.000** |
| 7 | L06 | 06/11/2026 | P05 | 1 | 100.000 | **100.000** |
| **Tổng** | **6 dòng** | | | | | **2.200.000** |

Ở `F2`, nhập `=D2*E2` rồi kéo đến `F7`. Kiểm tra tổng:

```excel
=SUM(Sales!$F$2:$F$7)
```

Kết quả: **2.200.000 VND**. Đây là **tổng nguồn** dùng để đối soát. Chưa có lý do gì để thay tổng tiền chỉ vì một mã hàng chưa tìm được nhóm.

### 3.2. Sheet Map: 6 bản ghi nhóm hàng

Nhập vào `Map!A1:C7`:

| Hàng | A – ProductCode | B – ProductGroup | C – MappingNote |
| ---: | --- | --- | --- |
| 2 | P01 | Phụ kiện | Đã được duyệt |
| 3 | **P02** | **Điện tử** | Nguồn A ghi nhận |
| 4 | **P02** | **Gia dụng** | Nguồn B ghi nhận, chưa phân xử |
| 5 | P03 | Điện tử | Đã được duyệt |
| 6 | P04 | Phụ kiện | Đã được duyệt |
| 7 | P06 | Khác | Đã được duyệt, chưa có bán |

Trong phạm vi minh họa:

- `P02` xuất hiện **hai lần** và hai nhãn **mâu thuẫn**. Chưa có phê duyệt chọn nhãn nào.
- `P05` **không tồn tại** trong Map, dù có một dòng bán.
- `P06` có trong Map nhưng **không phát sinh doanh thu** trong Sales.
- Mã `P01`, `P03` và `P04` có **đúng một** nhóm được duyệt.

Điều cần phát hiện không phải “danh mục có sáu dòng” mà là **một trong các khóa P02 có nhiều bản ghi và không thể ánh xạ chắc chắn**.

## 4. Nhìn rõ bẫy: XLOOKUP vẫn trả kết quả có vẻ hợp lệ

Trong `Sales!G1` đặt tiêu đề `FirstMatchGroup`. Ở `Sales!G2`:

```excel
=XLOOKUP(C2,Map!$A$2:$A$7,Map!$B$2:$B$7,"NOT_FOUND",0)
```

Sao chép xuống `G7`. Với thứ tự Map đang có:

| Sales LineID | ProductCode | FirstMatchGroup | Có an toàn để công bố? |
| --- | --- | --- | --- |
| L01 | P01 | Phụ kiện | Có, sau kiểm tra khóa duy nhất |
| L02 | P02 | **Điện tử** | **Không**: Map có cả “Gia dụng” |
| L03 | P02 | **Điện tử** | **Không**: cùng vấn đề với L02 |
| L04 | P03 | Điện tử | Có, sau kiểm tra |
| L05 | P04 | Phụ kiện | Có, sau kiểm tra |
| L06 | P05 | NOT_FOUND | **Không**: thiếu ánh xạ |

Khi thay đổi thứ tự hai dòng `P02` trong Map, công thức có thể trả về **Gia dụng** cho cả L02 và L03. Dữ liệu bán hàng không đổi nhưng số theo nhóm hàng đổi:

- Nếu chọn **Điện tử** đầu tiên, điện tử được cộng `300.000 + 600.000 + 400.000 = 1.300.000 VND`.
- Nếu chọn **Gia dụng** đầu tiên, điện tử chỉ còn `400.000 VND`, còn gia dụng thành `900.000 VND`.
- Doanh thu phụ kiện vẫn `200.000 + 600.000 = 800.000 VND`.
- L06 còn `100.000 VND` chưa ánh xạ.

**Tổng tiền 2.200.000 VND có thể vẫn khớp trong cả hai phương án** khi giữ nhóm NOT_FOUND, nhưng **phân bổ theo nhóm sai hoặc chưa được xác nhận**. Do đó, đối soát tổng tiền **không thể thay thế** kiểm tra khóa và định nghĩa phân loại.

### 4.1. VLOOKUP và INDEX/MATCH cũng không tự khắc phục

Hai công thức tương đương về rủi ro:

```excel
=IFNA(VLOOKUP(C3,Map!$A$2:$B$7,2,FALSE),"NOT_FOUND")

=IFNA(INDEX(Map!$B$2:$B$7,MATCH(C3,Map!$A$2:$A$7,0)),"NOT_FOUND")
```

Ở `C3=P02`, chúng đều có thể trả nhãn đầu tiên **Điện tử**. `FALSE` và `MATCH(...,0)` chỉ xác nhận **khớp đúng mã**, không xác nhận rằng chỉ có **một** dòng chứa mã đó.

**Không dùng** `XLOOKUP` với chế độ tìm từ cuối lên (`search_mode=-1`) như một cách “giải quyết trùng” nếu không có quy tắc chọn bản đã phê duyệt. “Dòng cuối cùng sau khi sắp xếp” không có nghĩa “bản ghi hợp lệ nhất”.

## 5. Phát hiện khóa trùng bằng COUNTIF trước khi sử dụng kết quả

### 5.1. Kiểm tra trực tiếp trên bảng Map

Trong `Map!D1` đặt tiêu đề `KeyOccurrences`, tại `Map!D2`:

```excel
=COUNTIF($A$2:$A$7,A2)
```

Kéo đến `D7`. Kết quả theo thứ tự sáu dòng là **1, 2, 2, 1, 1, 1**. Dòng nào `KeyOccurrences > 1` cần phân loại tiếp.

Trong `Map!E1` đặt `KeyStatus`, tại `Map!E2`:

```excel
=IF(TRIM(A2)="","EMPTY_KEY",IF(D2>1,"DUPLICATE_KEY","UNIQUE_KEY"))
```

Kéo đến `E7`. Hai dòng của `P02` được đánh dấu `DUPLICATE_KEY`. Nếu dùng Excel 365 có dynamic arrays, danh sách **mã trùng, không lặp lại**:

```excel
=UNIQUE(FILTER(Map!$A$2:$A$7,Map!$D$2:$D$7>1,"KHÔNG CÓ"))
```

Kết quả là một mã **P02**. Công thức cần vị trí trống để **spill**; nếu bị chặn, Excel có thể hiện `#SPILL!`. Ở các phiên bản không hỗ trợ `FILTER/UNIQUE`, có thể dùng PivotTable đếm số dòng theo mã, sắp xếp giảm dần và lọc số đếm lớn hơn 1.

**Lưu ý quan trọng:** bảng Map có **2 dòng P02** nhưng chỉ **1 khóa bị trùng**. Phân biệt ba số: **số bản ghi danh mục**, **số khóa duy nhất** và **số khóa vi phạm ràng buộc duy nhất**.

### 5.2. Kiểm tra ngay trên từng dòng Sales

Đặt trong `Sales`:

- `H1 = KeyCount`: có bao nhiêu dòng trong Map khớp mã đang bán.
- `I1 = MappingStatus`: trạng thái đủ điều kiện ánh xạ.
- `J1 = ApprovedGroup`: chỉ đưa nhóm hàng vào báo cáo khi có đúng một bản ghi phù hợp.

Ở `Sales!H2`:

```excel
=COUNTIF(Map!$A$2:$A$7,C2)
```

Ở `Sales!I2`:

```excel
=IF(TRIM(C2)="","EMPTY_KEY",IF(H2=0,"MISSING_KEY",IF(H2=1,"OK","DUPLICATE_KEY")))
```

Ở `Sales!J2`:

```excel
=IF(I2="OK",G2,"CẦN XÁC MINH")
```

Kéo cả ba công thức đến hàng 7. Kết quả:

| Sales LineID | KeyCount | MappingStatus | ApprovedGroup |
| --- | ---: | --- | --- |
| L01 | 1 | OK | Phụ kiện |
| L02 | **2** | **DUPLICATE_KEY** | CẦN XÁC MINH |
| L03 | **2** | **DUPLICATE_KEY** | CẦN XÁC MINH |
| L04 | 1 | OK | Điện tử |
| L05 | 1 | OK | Phụ kiện |
| L06 | **0** | **MISSING_KEY** | CẦN XÁC MINH |

Trong ví dụ, `G` vẫn được giữ để người học **nhìn thấy bẫy “khớp đầu tiên”**. Nhưng **J mới là cột an toàn để thử đưa vào báo cáo**, với điều kiện các dòng OK đã đạt thêm tiêu chí chất lượng và đúng phạm vi doanh nghiệp.

**Ô ProductCode trống:** phải kiểm tra `TRIM(C2)=""` **trước** khi áp trạng thái. Nếu cả Sales và Map có khóa trống, một phép đếm/tra cứu có thể tạo kết quả gây hiểu nhầm; khóa bắt buộc thiếu không được xem là một mã sản phẩm hợp lệ.

### 5.3. Xem mọi kết quả khớp thay vì lấy một

Với Excel Microsoft 365 hoặc phiên bản hỗ trợ dynamic arrays, nhập công thức tại một vùng trống để xem **tất cả nhãn** cho mã đang ở `Sales!C3`:

```excel
=FILTER(Map!$B$2:$B$7,Map!$A$2:$A$7=Sales!C3,"KHÔNG CÓ")
```

Khi `Sales!C3=P02`, kết quả trải xuống **hai ô**: **Điện tử** và **Gia dụng**. Có thể hiển thị trên một ô:

```excel
=TEXTJOIN(" | ",TRUE,FILTER(Map!$B$2:$B$7,Map!$A$2:$A$7=Sales!C3,"KHÔNG CÓ"))
```

Kết quả hiển thị **“Điện tử | Gia dụng”** giúp người phụ trách thấy sự xung đột; **nó không phải công thức chọn nhóm được duyệt**. Nếu hai nhãn bằng nhau, vẫn phải kiểm tra nguyên nhân dòng trùng (nạp lặp, lịch sử hay grain khác) thay vì lập tức cho qua.

### 5.4. COUNTIF kiểm tra đúng khóa đã chuẩn hóa, không chỉ chữ hiển thị

Hai mã nhìn giống nhau có thể khác vì khoảng trắng, ký tự không ngắt (NBSP), kiểu chữ hoặc kiểu dữ liệu. Có thể tạo **cột mã chuẩn hóa có kiểm soát** trong cả Sales và Map:

```excel
=UPPER(TRIM(CLEAN(SUBSTITUTE(A2,CHAR(160)," "))))
```

Đoạn trên minh họa **mã nguồn trong `A2`** của Map: đổi NBSP thành khoảng trắng, loại một số ký tự điều khiển, cắt khoảng trắng dư và đưa về chữ hoa. Với Sales, thay `A2` bằng ô ProductCode tương ứng. Sau chuẩn hóa, phải **đếm trùng lại trên cột khóa chuẩn hóa** chứ không chỉ cột gốc.

Không chuẩn hóa mù quáng: mã `"0012"` và số `12` có thể là **hai định danh khác nhau**; chuyển toàn bộ mã sang số sẽ làm mất số 0 đầu. Một số quy tắc mã **phân biệt chữ hoa–thường**, trong khi `COUNTIF` và các tra cứu thông thường không phân biệt chữ hoa–thường; khi đó cần giải pháp so sánh chính xác theo đặc tả, chẳng hạn kiểm thử với `EXACT`. Ký tự `*` và `?` còn là wildcard trong tiêu chí `COUNTIF`: nếu mã có những ký tự này, phải có quy tắc escape/phương pháp so khớp đúng ký tự.

## 6. Đếm sai ở cấp khóa hay ở cấp dòng bán?

Một câu hỏi quan trọng là **“có bao nhiêu khóa bị trùng?”** khác với **“có bao nhiêu dòng doanh thu bị ảnh hưởng?”**. Trong ví dụ:

| Thước đo | Giá trị | Ý nghĩa |
| --- | ---: | --- |
| Dòng trong Map | **6** | Số bản ghi danh mục |
| ProductCode duy nhất trong Map | **5** | P01, P02, P03, P04, P06 |
| Khóa Map có nhiều hơn một dòng | **1** | P02 |
| Dòng Sales thuộc mã trùng P02 | **2** | L02, L03 |
| Doanh thu Sales thuộc mã trùng P02 | **900.000 VND** | 300.000 + 600.000 |
| Dòng Sales thiếu Map | **1** | L06, mã P05 |
| Doanh thu Sales thiếu Map | **100.000 VND** | L06 |
| Dòng Sales đủ một khóa Map | **3** | L01, L04, L05 |
| Doanh thu Sales đã ánh xạ duy nhất | **1.200.000 VND** | 200.000 + 400.000 + 600.000 |

Các công thức đối chiếu trong `Sales`:

```excel
=COUNTIF($I$2:$I$7,"OK")
=COUNTIF($I$2:$I$7,"DUPLICATE_KEY")
=COUNTIF($I$2:$I$7,"MISSING_KEY")

=SUMIFS($F$2:$F$7,$I$2:$I$7,"OK")
=SUMIFS($F$2:$F$7,$I$2:$I$7,"DUPLICATE_KEY")
=SUMIFS($F$2:$F$7,$I$2:$I$7,"MISSING_KEY")
```

Kết quả đếm lần lượt là **3, 2, 1**, tổng bằng **6 dòng**. Kết quả tiền lần lượt **1.200.000, 900.000, 100.000 VND**, tổng đúng **2.200.000 VND**. Các phân loại phải **loại trừ nhau và bao phủ đủ** phạm vi đang kiểm tra. Nếu có thêm `EMPTY_KEY` hoặc trạng thái lỗi, phải đưa chúng vào phương trình đối soát thay vì bỏ qua.

**Hai tỷ lệ chất lượng khác nhau:**

- Tỷ lệ dòng bán đủ ánh xạ duy nhất: `3/6 = 50%`.
- Tỷ lệ **doanh thu** đủ ánh xạ duy nhất: `1.200.000/2.200.000 ≈ 54,55%`.

Không được dùng “50% số dòng” để khẳng định “50% doanh thu”; các dòng có giá trị khác nhau. Một tiêu chí phát hành báo cáo theo **nhóm sản phẩm** có thể phải kiểm tra cả **số dòng chưa xử lý** lẫn **giá trị tiền chưa phân loại**.

### 6.1. Đối soát tổng không tự bảo đảm cơ cấu đúng

Nếu sử dụng `FirstMatchGroup` để lập PivotTable, toàn bộ **2.200.000 VND** có thể vẫn hiện đủ nếu giữ nhóm `NOT_FOUND`. Dù vậy, **900.000 VND** của P02 vẫn chưa có nhóm chính thức. Số theo nhóm **Điện tử** là **1.300.000 VND** trong một thứ tự Map và chỉ **400.000 VND** trong thứ tự khác. Vì vậy, nghiệm thu phải đồng thời thỏa:

1. **Kiểm tra tổng:** doanh thu theo các nhóm và nhóm chưa ánh xạ không làm mất/nhân doanh thu.
2. **Kiểm tra khóa và nhãn:** mỗi dòng công bố đã được gắn nhóm theo khóa, phạm vi và phiên bản danh mục được duyệt.
3. **Kiểm tra ngoại lệ:** doanh thu chưa ánh xạ hoặc bị xung đột phải được hiển thị/cách ly, không tự coi là đã phân loại.

## 7. Khi Power Query hoặc SQL JOIN: trùng khóa có thể nhân doanh thu

Excel `XLOOKUP` trả **một kết quả** nên dễ làm **sai nhóm**. Trong Power Query, thao tác **Merge** rồi **Expand** quan hệ một–nhiều có thể làm **nhân dòng**. Kết quả phụ thuộc loại join:

| Bước | Số dòng | Tổng AmountVND | Giải thích |
| --- | ---: | ---: | --- |
| Sales trước khi nối | **6** | **2.200.000** | Mỗi LineID một dòng |
| `LEFT JOIN` Sales → Map rồi mở rộng | **8** | **3.100.000** | L02 và L03 mỗi dòng khớp **hai** dòng Map; L06 được giữ với nhóm null |
| `INNER JOIN` Sales → Map | **7** | **3.000.000** | Hai dòng P02 bị nhân, L06 thiếu Map bị loại |
| Tra cứu một kết quả với XLOOKUP | **6** | **2.200.000** | Không nhân dòng nhưng có thể **sai phân nhóm P02** |

Phép tính:

- Dòng P02 mang `300.000 + 600.000 = 900.000 VND`.
- `LEFT JOIN` tạo thêm **một bản sao** của mỗi dòng P02: `2.200.000 + 900.000 = 3.100.000 VND`.
- `INNER JOIN` đồng thời mất L06 **100.000 VND**: `3.100.000 − 100.000 = 3.000.000 VND`.

Đây là **khác biệt giữa phép tra cứu một giá trị và phép nối quan hệ**. Nếu chỉ kiểm tra `COUNT` trên bảng đầu vào, có thể bỏ lỡ việc nhân dòng sau merge. Nếu chỉ kiểm tra tổng tiền, trong một số dữ liệu **doanh thu nhân đôi và doanh thu bị loại có thể vô tình bù nhau**. Vì vậy phải so cả **số dòng, khóa duy nhất, tổng tiền và số dòng không khớp**.

### 7.1. Quy trình kiểm tra Power Query trước khi Expand

1. Kiểm tra **grain và khóa** của bảng `Map` trước khi merge; dùng **Group By** trên ProductCode (và tenant/ngày hiệu lực nếu cần) để đếm số dòng.
2. Tạo bảng ngoại lệ các nhóm có `Count Rows > 1`, xem nguyên nhân trùng/xung đột; không xóa hoặc Remove Duplicates chưa có quy tắc.
3. Merge Sales với Map bằng **đúng cột khóa**, chọn loại join đúng nhu cầu. Trước khi Expand, kiểm tra cột bảng lồng nhau có số bản ghi khớp bao nhiêu.
4. Sau Expand, đối soát số dòng **LineID duy nhất** và tổng AmountVND với Sales gốc. Dòng bị nhân phải được xử lý theo hợp đồng quan hệ.
5. Dùng **Left Anti join** hoặc kiểm tra null phía Map để lập danh sách Sales chưa có mã; đối soát giá trị tiền thiếu ánh xạ.
6. Chỉ tải vào PivotTable/dashboard sau khi bảng ánh xạ đã được duyệt hoặc các ngoại lệ được tách riêng có nhãn rõ.

Nếu quan hệ một–nhiều là **hợp lệ** (một sản phẩm thuộc nhiều chiến dịch), không ép nó thành một–một chỉ để tránh nhân dòng. Thay vào đó, dùng bảng liên kết (*bridge*) và, nếu cần phân bổ doanh thu, áp **trọng số cộng thành 100% theo dòng fact** đã được nghiệp vụ phê duyệt. Một doanh thu 300.000 thuộc hai chiến dịch không tự có nghĩa được tính thành 600.000 doanh thu.

### 7.2. Sơ đồ kiểm soát tra cứu

```mermaid
flowchart TD
    A["Sales: mỗi LineID một dòng"] --> B["Xác định khóa và grain của Map"]
    M["Map: bảng tham chiếu nguồn"] --> B
    B --> C["Đếm khớp bằng COUNTIF / COUNTIFS"]
    C --> D{"Số dòng khớp?"}
    D -->|0| E["MISSING_KEY: cách ly, báo owner"]
    D -->|1| F["Kiểm tra kiểu dữ liệu, phạm vi, phiên bản"]
    D -->|Nhiều hơn 1| G["DUPLICATE_KEY: xem mọi dòng, xác minh nguyên nhân"]
    G --> H{"Trùng kỹ thuật, lịch sử hay 1-nhiều?"}
    H --> I["Sửa nạp trùng / khóa ghép / tra cứu theo hiệu lực / bridge"]
    I --> C
    F --> J["OK: ánh xạ khi đã được duyệt"]
    E --> K["Đối soát số dòng, tiền, ngoại lệ"]
    J --> K
    K --> L{"Đạt điều kiện phát hành?"}
    L -->|Đạt| N["Công bố bảng/biểu đồ BI"]
    L -->|Chưa| O["Giữ bảng chốt cũ hoặc hiển thị cảnh báo"]
```

## 8. Khi nào khóa trùng là hợp lệ? Chọn khóa đúng thay vì xóa trùng

### 8.1. Khóa ghép theo công ty, cửa hàng hoặc phạm vi

Giả sử hệ thống có hai công ty cùng dùng `ProductCode = P02`:

| TenantID | ProductCode | ProductGroup |
| --- | --- | --- |
| A | P02 | Điện tử |
| B | P02 | Gia dụng |

Lúc này `P02` trùng **trên toàn bộ bảng**, nhưng **không trùng theo khóa ghép `(TenantID, ProductCode)`**. Nếu Sales có `TenantID=A`, nhãn đúng là **Điện tử**. Đếm theo đúng khóa:

```excel
=COUNTIFS(Map!$A$2:$A$1000,Sales!A2,
          Map!$B$2:$B$1000,Sales!C2)
```

Ví dụ này **độc lập với dữ liệu ở phần 3**: giả sử Map có cột A là TenantID và cột B là ProductCode; Sales có cột A là TenantID, cột C là ProductCode. Kết quả `1` cho biết có đúng một dòng theo khóa ghép. Nếu người dùng chỉ `XLOOKUP` theo P02 mà bỏ TenantID, có thể nhận phân nhóm của công ty khác.

Khi tra cứu nhiều tiêu chí, Excel 365 có thể dùng `FILTER` với các điều kiện:

```excel
=FILTER(Map!$C$2:$C$1000,
        (Map!$A$2:$A$1000=Sales!A2)*
        (Map!$B$2:$B$1000=Sales!C2),
        "KHÔNG CÓ")
```

Trước khi lấy một kết quả từ `FILTER`, **vẫn phải kiểm tra số bản ghi khớp bằng đúng khóa ghép**. Không ghép hai mã thành chuỗi thiếu dấu phân cách hay không có quy tắc escape (chẳng hạn `A|BC` và `AB|C`) nếu có nguy cơ va chạm.

### 8.2. Lịch sử thay đổi theo thời gian (SCD Type 2)

Giả sử bảng phân nhóm đã được phê duyệt có lịch sử:

| ProductCode | ProductGroup | ValidFrom | ValidTo (loại trừ) |
| --- | --- | --- | --- |
| P02 | Điện tử | 01/01/2026 | 01/12/2026 |
| P02 | Gia dụng | 01/12/2026 | *(đang hiệu lực)* |

**Đây là một tình huống khác**, không phải bằng chứng rằng hai dòng P02 **mâu thuẫn chưa được duyệt** ở phần 3 là hợp lệ. Với dữ liệu lịch sử đã được xác nhận, một đơn bán ngày **20/11/2026** thuộc **Điện tử**, còn đơn bán ngày **05/12/2026** thuộc **Gia dụng** nếu doanh nghiệp áp phân loại **tại ngày bán**.

Điều kiện tra cứu đúng cần đủ ba điều kiện:

```text
ProductCode trùng
VÀ SaleDate >= ValidFrom
VÀ (SaleDate < ValidTo HOẶC ValidTo đang mở)
```

Sử dụng khoảng **nửa mở `[ValidFrom, ValidTo)`** để giao dịch đúng ngày 01/12 chỉ khớp phiên bản mới. Mỗi `ProductCode + SaleDate` phải khớp **đúng một phiên bản**. Nếu có **hai khoảng hiệu lực chồng lấn**, không được tự chọn bản mới nhất; cần đưa vào danh sách ngoại lệ và sửa lịch sử nguồn.

Trong Power Query hoặc mô hình dữ liệu, có thể thực hiện phép nối theo mã rồi lọc khoảng hiệu lực **trước khi tổng hợp**, đồng thời kiểm tra mỗi dòng bán còn đúng một kết quả. Với Excel, có thể dùng `FILTER` cùng ba điều kiện khi thiết kế đã được kiểm thử, nhưng cần xử lý ngày thật, ô ValidTo mở và trạng thái không có/nhiều bản khớp. Đừng dùng một `XLOOKUP` chỉ theo mã nếu KPI cần **lịch sử tại ngày giao dịch**.

### 8.3. Những trường hợp cần xử lý khác

| Dạng trùng | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Nạp lại cùng bản ghi | Hai dòng giống hệt do pipeline chạy lại | Kiểm chứng hash/ID nguồn, đối soát rồi khử trùng có kiểm soát |
| Hai bản ghi cùng khóa, giá trị mâu thuẫn | P02 = Điện tử và Gia dụng tại cùng phạm vi/mốc | Cách ly, yêu cầu chủ danh mục phê duyệt; không chọn tùy thứ tự |
| Nhiều phiên bản có hiệu lực khác nhau | P02 thay nhóm từ 01/12 | Chọn theo ngày hiệu lực, kiểm tra khoảng không chồng lấn |
| Hai tenant dùng mã giống nhau | A:P02 và B:P02 | Dùng khóa ghép TenantID + ProductCode |
| Một đối tượng hợp lệ thuộc nhiều nhóm | Sản phẩm tham gia nhiều chiến dịch | Thiết kế quan hệ nhiều–nhiều/bridge; không dùng tra cứu một giá trị để đại diện đầy đủ |
| Hai dòng trùng do khoảng trắng/kiểu mã | `"P02"` và `" P02 "` | Chuẩn hóa theo quy tắc, giữ giá trị gốc và kiểm tra trùng sau chuẩn hóa |

## 9. Kiểm soát số liệu trước khi công bố báo cáo BI

Để dùng dữ liệu ánh xạ trong Excel, Power BI, Tableau hay Looker, cần có **hợp đồng ánh xạ**:

- **Định nghĩa khóa:** mã nào, có tenant/đơn vị/hiệu lực thời gian không; giá trị text có phân biệt hoa–thường hay số 0 đầu không.
- **Grain:** mỗi bản ghi Map đại diện cho một mã hiện hành, một phiên bản hiệu lực hay một quan hệ nhiều–nhiều.
- **Nguồn có thẩm quyền:** danh mục ERP, chủ sản phẩm, bản phê duyệt hay hệ thống khác; xử lý xung đột ở đâu.
- **Quy tắc ngoại lệ:** MISSING, DUPLICATE, EMPTY, xung đột cùng hiệu lực; ai chịu trách nhiệm giải quyết.
- **Phiên bản và lần cập nhật:** ngày hiệu lực, phiên bản mapping, nguồn, run ID, người duyệt và cách tái xử lý kỳ bị ảnh hưởng.
- **Phát hành KPI:** khi nào cho phép dùng nhóm sản phẩm trong phân tích, khi nào phải gắn “chưa phân loại” hoặc tạm ngừng công bố.

### 9.1. Bảng đối soát tối thiểu

| Chỉ tiêu kiểm soát | Trong ví dụ | Tiêu chí nghiệm thu |
| --- | ---: | --- |
| Dòng Sales nguồn | 6 | Không mất hoặc nhân sau ánh xạ |
| Doanh thu Sales nguồn | 2.200.000 VND | Tổng phát hành phải đối soát cùng phạm vi |
| Dòng có ánh xạ duy nhất | 3 | Có khóa đầy đủ, đúng phạm vi và nguồn được duyệt |
| Dòng mã trùng | 2 | Không tự dùng nhãn khớp đầu tiên |
| Dòng thiếu Map | 1 | Có danh sách ngoại lệ và người xử lý |
| Doanh thu đã phân loại chắc chắn | 1.200.000 VND | Chỉ cộng vào nhóm chính thức khi đã kiểm tra |
| Doanh thu chờ phân xử mã trùng | 900.000 VND | Được theo dõi riêng, không giấu trong Điện tử/Gia dụng |
| Doanh thu thiếu nhóm | 100.000 VND | Giữ để đối soát nhưng gắn trạng thái chưa ánh xạ |
| Tổng tiền ba nhánh | **2.200.000 VND** | **1.200.000 + 900.000 + 100.000 = 2.200.000** |

Một báo cáo nội bộ có thể cần hiển thị các nhóm **“Chờ xác minh”** và **“Thiếu ánh xạ”** để người sử dụng không nhầm chúng với nhóm sản phẩm đã duyệt. Khi mức độ lỗi vượt ngưỡng nghiệp vụ, cần **chặn công bố báo cáo phân nhóm** hoặc dán nhãn chưa đầy đủ; không đặt ngưỡng dựa trên cảm tính của người làm Excel.

### 9.2. Checklist nghiệm thu và kiểm thử ranh giới

1. **Kiểm tra duy nhất theo khóa đúng:** có bao nhiêu dòng trùng khi xét tenant, ngày hiệu lực, mã sản phẩm?
2. **Kiểm tra thiếu:** từng mã Sales không có Map phải được liệt kê, cùng số dòng và tổng doanh thu ảnh hưởng.
3. **Kiểm tra xung đột:** nhiều dòng cùng khóa có giá trị khác nhau hay chỉ là bản sao kỹ thuật đã được xác nhận?
4. **Kiểm tra thứ tự:** nếu đảo thứ tự Map, kết quả báo cáo **không được thay đổi** khi đã sử dụng mapping được phê duyệt.
5. **Kiểm tra kiểu mã:** mã chữ, khoảng trắng, NBSP, số 0 đầu, ký tự wildcard và quy tắc hoa–thường không bị ép sai.
6. **Kiểm tra join:** số dòng Sales sau merge, số `LineID` duy nhất, tổng AmountVND và doanh thu thiếu Map khớp mong đợi.
7. **Kiểm tra SCD:** không có hai khoảng hiệu lực cùng khớp một dòng bán; không có khoảng trống nếu nghiệp vụ yêu cầu phân loại liên tục.
8. **Kiểm tra trạng thái:** các nhóm chưa xác minh không âm thầm xuất hiện trong danh mục “đã phân loại”.
9. **Kiểm tra refresh:** khi Map được cập nhật, các dòng liên quan được tính lại theo phiên bản mới có ghi nhận thay đổi và đối soát.
10. **Kiểm tra bảo mật:** không kéo dữ liệu khách hàng nhạy cảm hoặc quyền của tenant khác qua công thức tra cứu.

### 9.3. Vấn đề phát hiện muộn: không sửa trực tiếp một ô dashboard

Nếu báo cáo tháng đã công bố với P02 thuộc Điện tử nhưng sau đó nhóm dữ liệu xác nhận nó thuộc Gia dụng trong kỳ:

1. Lưu bằng chứng của bản danh mục cũ, mã sản phẩm, mốc hiệu lực và thay đổi được phê duyệt.
2. Sửa **nguồn mapping có thẩm quyền**, không sửa thủ công một ô tổng trên PivotTable.
3. Tái chạy/refresh bảng dữ liệu bị ảnh hưởng, kiểm tra tổng tiền **không đổi** trong trường hợp chỉ thay nhóm, nhưng số theo nhóm **dịch chuyển đúng 900.000 VND**.
4. Nếu báo cáo đã dùng để ra quyết định, ghi rõ phiên bản và thời điểm **điều chỉnh lịch sử**; không làm kết quả cũ thay đổi âm thầm.
5. Giữ người sở hữu, nguyên nhân, hành động khắc phục và biện pháp ngăn khóa trùng tái diễn.

## 10. Bài thực hành và phần tự đối chiếu

**Tình huống độc lập** với ví dụ sản phẩm P01–P06. Bộ phận bán hàng cần ánh xạ mã khách sang vùng quản lý để lập báo cáo doanh thu. Dữ liệu đã đối soát, đơn vị **nghìn VND**, mỗi dòng bán có khóa duy nhất. Dữ liệu Mapping chưa được xác nhận đầy đủ.

**Sheet `Transactions`:**

| Dòng bán | CustomerCode | Doanh thu (nghìn VND) |
| --- | --- | ---: |
| T01 | C01 | 100 |
| T02 | C02 | 200 |
| T03 | C02 | 300 |
| T04 | C03 | 400 |
| T05 | C04 | 500 |

**Sheet `CustomerMap`:**

| CustomerCode | Region | Ghi chú |
| --- | --- | --- |
| C01 | Bắc | Duyệt |
| C02 | **Nam** | Nguồn 1 |
| C02 | **Trung** | Nguồn 2, chưa phân xử |
| C03 | Bắc | Duyệt |
| C05 | Tây | Không phát sinh bán |

Giả sử `Transactions` có `CustomerCode` tại `B2:B6` và doanh thu ở `C2:C6`; `CustomerMap` có mã ở `A2:A6`, vùng ở `B2:B6`. Hãy:

1. Viết công thức `XLOOKUP` khớp chính xác để lấy vùng của `Transactions!B3=C02`. Nêu vì sao kết quả đầu tiên không đủ để công bố.
2. Dùng `COUNTIF` để xác định số dòng Map khớp từng giao dịch; đếm số **khóa bị trùng**, số **dòng bán ảnh hưởng**, số dòng thiếu Map.
3. Dùng `FILTER` hoặc PivotTable tìm tất cả vùng được ghi cho C02; phân loại bản ghi nào cần chủ dữ liệu xác nhận.
4. Tính tổng doanh thu nguồn, doanh thu có ánh xạ duy nhất, doanh thu bị trùng và doanh thu thiếu Map.
5. Nếu Power Query Merge **LEFT JOIN** rồi mở rộng bảng vùng, hãy tính số dòng và tổng doanh thu đầu ra. Nếu dùng **INNER JOIN**, hãy tính tương tự và giải thích vì sao chỉ so tổng tiền có thể bỏ sót lỗi.
6. Giải thích cách xử lý nếu hai bản ghi C02 thực ra thuộc **hai kỳ hiệu lực khác nhau** hoặc **hai tenant khác nhau**, và đề xuất ba kiểm tra ngăn lỗi tái diễn.

**Tự đối chiếu sau khi làm:**

- Tra cứu khớp chính xác: `=XLOOKUP(B3,CustomerMap!$A$2:$A$6,CustomerMap!$B$2:$B$6,"NOT_FOUND",0)` trả **Nam** với thứ tự đang có, nhưng C02 còn vùng **Trung**. Đổi thứ tự có thể đổi nhãn, nên chưa được xem là ánh xạ duy nhất.
- Khóa bị trùng trong CustomerMap là **C02** (một khóa, hai bản ghi); nó xuất hiện ở **hai dòng bán T02/T03**, giá trị doanh thu **500 nghìn VND**. `C04` là khóa **thiếu Map**, ảnh hưởng một dòng **500 nghìn VND**.
- Các giao dịch có ánh xạ duy nhất là T01/C01 và T04/C03: **2/5 dòng**, doanh thu **100 + 400 = 500 nghìn VND**. Tổng nguồn **100 + 200 + 300 + 400 + 500 = 1.500 nghìn VND**; ba nhánh đối soát: **500 duy nhất + 500 trùng + 500 thiếu = 1.500**.
- `LEFT JOIN` làm T02/T03 mỗi dòng xuất hiện hai lần, nhưng vẫn giữ T05/C04 chưa ánh xạ: **7 dòng**, tổng **2.000 nghìn VND**. `INNER JOIN` loại T05 đồng thời nhân C02: **6 dòng**, tổng **1.500 nghìn VND**, *tình cờ khớp tổng Sales* vì cộng thêm 500 và mất 500 cùng lúc. Vì vậy **tổng tiền khớp không chứng minh join đúng**.
- Nếu C02 thuộc các kỳ hiệu lực khác nhau, cần thêm ngày giao dịch và khoảng `[ValidFrom, ValidTo)`; nếu thuộc hai tenant thì dùng khóa `(TenantID,CustomerCode)`. Không tùy tiện chọn bản đầu, cuối hoặc xóa trùng mà chưa xác nhận grain.
- Kiểm tra trọng yếu: **duy nhất theo khóa đúng**, **dòng không tìm được Map**, **số dòng/tiền bị nhân sau join**, kiểm tra xung đột nhãn và quản lý phiên bản đã duyệt.

**Ghi nhớ:** `XLOOKUP` hay `VLOOKUP` trả về **một kết quả** không có nghĩa bảng tra cứu chỉ có **một dòng khớp**. Hãy **đếm khóa bằng COUNTIF/COUNTIFS, xem các kết quả với FILTER, phân loại thiếu–trùng–duy nhất và đối soát cả số dòng lẫn số tiền** trước khi dùng ánh xạ trong báo cáo BI. Khi trùng là lịch sử hoặc quan hệ một–nhiều hợp lệ, phải sửa **mô hình khóa và logic nối**, không đơn giản xóa dòng hoặc chọn kết quả đầu tiên.
