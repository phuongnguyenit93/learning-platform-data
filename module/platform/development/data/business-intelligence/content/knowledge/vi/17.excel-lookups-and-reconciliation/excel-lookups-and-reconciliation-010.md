# Kiểm chứng kết quả tra cứu bằng tổng kiểm soát và mẫu đối chiếu thủ công

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **tra cứu ra kết quả** với **tra cứu đúng và đủ**; nhận diện các lỗi mã không tìm thấy, khóa trùng, chọn nhầm bản ghi, giá trị tham chiếu không hợp lệ và dùng sai phiên bản dữ liệu.
2. Thiết lập phép kiểm tra **trước–sau tra cứu** cho số dòng, số mã khớp/không khớp, tổng tiền, tổng theo nhóm và chênh lệch từng dòng trên Excel.
3. Dùng `XLOOKUP`, `VLOOKUP`, `INDEX/MATCH`, `COUNTIF(S)` và `SUMIF(S)` với quy tắc **khớp chính xác**, trạng thái ngoại lệ rõ ràng và giới hạn phù hợp.
4. Thiết kế **mẫu đối chiếu thủ công theo rủi ro kết hợp chọn mẫu bổ sung**, so sánh với chứng từ và danh mục độc lập, ghi nhận bằng chứng và xử lý sai lệch.
5. Giải thích vì sao **tổng kiểm soát bằng nhau không chứng minh từng dòng đúng**, và xây tiêu chí nghiệm thu trước khi đưa dữ liệu vào Excel, Power BI, Tableau hoặc Looker.

## 1. Vì sao công thức tra cứu trả về giá trị chưa đủ để tin báo cáo?

Trong module **BUSINESS_INTELLIGENCE**, dữ liệu từ nhiều hệ thống thường cần tra cứu để gắn **nhóm sản phẩm, đơn giá, chủ cửa hàng, khu vực, mục tiêu doanh thu hoặc mã khách hàng chuẩn**. Kết quả này được dùng để chuẩn hóa KPI, lập mô hình dữ liệu, làm bảng tính và dashboard phục vụ quyết định kinh doanh.

Một công thức tra cứu có thể chạy **không báo lỗi** nhưng vẫn trả về giá trị sai:

- Dùng chế độ **khớp gần đúng** thay vì khớp chính xác, khiến SKU không tồn tại được gán nhầm mã gần nhất.
- Danh mục có **hai dòng cùng mã**, hàm lấy một dòng đầu tiên nhưng không cho biết dữ liệu tham chiếu đang mâu thuẫn.
- Mã `"00123"` bị đổi thành số `123`; sau đó một giao dịch được nối vào thực thể khác.
- Công thức tham chiếu **lệch vùng trả kết quả** khi kéo xuống, chép từ bảng có thứ tự khác hoặc danh mục đổi cột.
- Giá đúng nhưng thuộc **phiên bản bảng giá khác thời điểm** hoặc khác kênh bán.
- Bản ghi không tra cứu được bị `IFERROR(...,0)` biến thành giá trị 0, khiến tổng báo cáo thấp đi mà không có cảnh báo.

**Kiểm chứng kết quả tra cứu** phải trả lời ba câu hỏi độc lập:

1. **Đủ:** mọi dòng cần xử lý có được giữ nguyên, phân loại thành khớp hay ngoại lệ, không bị biến mất/nhân bản?
2. **Đúng:** giá trị tra ra có khớp với danh mục có thẩm quyền và chứng từ nguồn theo khóa, phiên bản, đơn vị, thời điểm hiệu lực?
3. **Đối soát được:** tổng và từng dòng có giải thích được sự khác nhau giữa nguồn, phần đã ánh xạ và phần chưa giải quyết?

**Tổng kiểm soát (control total)** hỗ trợ phát hiện sai lệch quy mô hoặc thiếu dữ liệu. **Mẫu đối chiếu thủ công (manual spot check)** xác minh cách hệ thống gán từng bản ghi bằng bằng chứng độc lập. Hai phương pháp bổ sung nhau nhưng **không thay thế** kiểm tra tự động ở cấp dòng và quản lý ngoại lệ.

## 2. Xác nhận mức hạt và nguồn chuẩn trước khi tra cứu

Giả sử có bảng giao dịch ở mức **một dòng bán hàng**, và bảng danh mục ở mức **một sản phẩm có hiệu lực tại một thời điểm**. Công việc tra cứu cần ghi:

| Thành phần | Quyết định trước khi làm | Rủi ro nếu không xác nhận |
|---|---|---|
| **Khóa giao dịch** | Mỗi `LineID` là một dòng nguồn duy nhất | Đếm trùng hoặc mất dòng sau ghép |
| **Khóa tra cứu** | `SKU` là mã văn bản; có được phân biệt hoa/thường, dấu cách và số 0 đầu không? | Ghép nhầm hoặc không tìm được mã |
| **Mức hạt danh mục** | Một SKU có một dòng hiện hành hay nhiều phiên bản theo ngày/kênh? | `XLOOKUP` trả về dòng đầu tiên sai hiệu lực |
| **Nguồn tham chiếu có thẩm quyền** | Danh mục nào được phê duyệt, ai sở hữu, phiên bản có hiệu lực? | So với file cũ hoặc file chưa phê duyệt |
| **Số liệu kiểm soát độc lập** | Tổng số dòng/tổng tiền nguồn lấy từ đâu, có trước khi tra cứu không? | Lấy hai tổng từ cùng một lỗi nên vẫn “khớp” |
| **Quy tắc tiền** | Giá đã gồm thuế/giảm giá/phí chưa; tiền VND hay nghìn VND? | Coi chênh lệch hợp lệ là lỗi hoặc bỏ sót lỗi thực |
| **Cách xử lý ngoại lệ** | Mã thiếu, khóa trùng, giá không hợp lệ được cách ly hay chặn? | Bản ghi bị tự gán 0 hoặc loại âm thầm |
| **Thời điểm chốt** | Dữ liệu nguồn và danh mục thuộc phiên bản nào? | Không tái dựng được kết quả báo cáo kỳ trước |

**Lưu ý:** trong thực tế, đơn giá giao dịch có thể khác giá niêm yết vì khuyến mại, giá sỉ, hợp đồng, thuế và hoàn trả. Chỉ dùng công thức `số lượng × đơn giá danh mục = tiền nguồn` khi **nghiệp vụ xác nhận điều kiện đó đúng cho phạm vi đang kiểm tra**. Nếu không, phải đối soát theo công thức đã duyệt và có các trường chiết khấu, thuế, điều chỉnh tương ứng.

## 3. Bộ dữ liệu xuyên suốt: tám dòng bán và một mã chưa ánh xạ

Đây là **dữ liệu giả định** cho học tập, không phải dữ liệu doanh nghiệp thật. Trong ví dụ:

- Kỳ báo cáo: **tháng 11/2026**; toàn bộ tám dòng đã ghi nhận và được phép dùng cho bài tập.
- Tiền tính bằng **VND**, số lượng bằng **chiếc**, không có chiết khấu, thuế bổ sung, hoàn trả hay phí vận chuyển.
- `SourceAmountVND` đã ghi nhận độc lập trong hệ thống nguồn; trong phạm vi bài, nếu mã hợp lệ thì số tiền được kỳ vọng bằng `Qty × UnitPriceVND` của danh mục đã chốt.
- Mã SKU là **văn bản**, mã sản phẩm không phân biệt chữ hoa/thường trong ví dụ; danh mục có **một dòng trên mỗi SKU**, chưa có thay đổi giá trong kỳ.
- Không sửa nguồn, không tự đoán SKU thay thế cho mã chưa tồn tại.

### 3.1. Danh mục chuẩn (`tblCatalog`)

| SKU | ProductGroup | UnitPriceVND |
|---|---|---:|
| P01 | Dụng cụ | 100.000 |
| P02 | Văn phòng | 200.000 |
| P03 | Dụng cụ | 150.000 |
| P04 | Văn phòng | 80.000 |
| P05 | Đồ khác | 50.000 |

`P05` chưa có giao dịch trong bộ dữ liệu này. **Một mã danh mục không được dùng không phải là lỗi tra cứu**; lỗi cần điều tra là mã giao dịch không có bản ghi tham chiếu phù hợp hoặc danh mục có khóa trùng/sai hiệu lực.

### 3.2. Dữ liệu bán gốc (`tblSales`)

| LineID | SKU | Qty (chiếc) | SourceAmountVND | Diễn giải |
|---|---|---:|---:|---|
| L01 | P01 | 2 | 200.000 | Giao dịch thường |
| L02 | P02 | 1 | 200.000 | Giao dịch thường |
| L03 | P03 | 3 | 450.000 | Giao dịch thường |
| L04 | P01 | 1 | 100.000 | Giao dịch thường |
| L05 | P04 | 4 | 320.000 | Giao dịch thường |
| L06 | P02 | 2 | 400.000 | Giao dịch thường |
| **L07** | **P99** | **1** | **90.000** | Mã chưa có trong danh mục |
| L08 | P03 | 2 | 300.000 | Giao dịch thường |
| **Tổng** | | **16** | **2.060.000** | **8 dòng nguồn** |

Tổng tiền độc lập từ nguồn:

~~~text
200.000 + 200.000 + 450.000 + 100.000
+ 320.000 + 400.000 + 90.000 + 300.000
= 2.060.000 VND.
~~~

**Không sửa L07 thành P04 hoặc tự bỏ L07** để làm cho tổng Excel trông hợp lý. Đây là giao dịch 90.000 VND đang chờ xác minh mã tham chiếu; cần ghi rõ trạng thái trước khi quyết định có được đưa vào KPI nào.

## 4. Chuẩn bị dữ liệu và khóa trước khi viết công thức

Trong Excel, nên chuyển hai vùng thành **Excel Tables** và đặt tên lần lượt `tblCatalog` và `tblSales`. Tên cột có thể đặt đúng như bảng mẫu để công thức structured reference tự mở rộng khi thêm dòng.

### 4.1. Những kiểm tra nên chạy trước tra cứu

1. **Đếm bản ghi nguồn:** tám `LineID` và tổng tiền 2.060.000 VND phải được ghi vào bảng kiểm soát **trước khi tính XLOOKUP**.
2. **Kiểm tra LineID duy nhất:** không loại dòng chỉ vì hai SKU giống nhau; L01 và L04 đều P01 nhưng là hai giao dịch hợp lệ khác nhau.
3. **Kiểm tra SKU danh mục duy nhất:** một SKU không được xuất hiện hai lần trong **phiên bản danh mục một dòng/mã**.
4. **Kiểm tra kiểu và đơn vị:** `Qty` là số nguyên dương trong tình huống này; `SourceAmountVND` và `UnitPriceVND` là số, không phải chuỗi “100.000” nhập theo locale mâu thuẫn.
5. **Xác minh quy tắc mã:** không làm mất số 0 đầu, không ép số thành văn bản hoặc ngược lại tùy tiện, không tự xóa ký tự có ý nghĩa của SKU.

Kiểm tra khóa dòng:

~~~excel
=COUNTIF(tblSales[LineID],[@LineID])
~~~

Với dữ liệu mẫu, mọi dòng phải cho **1**. Khi một `LineID` xuất hiện hai lần, phải điều tra xem nguồn xuất trùng, có nhiều phiên bản bản ghi hay mức hạt đã định nghĩa sai. Không mặc định dùng **Remove Duplicates** trước khi hiểu nguyên nhân.

Kiểm tra khóa danh mục bằng cột phụ `KeyCount` ngay trong `tblCatalog`:

~~~excel
=COUNTIF(tblCatalog[SKU],[@SKU])
~~~

Trong danh mục ví dụ, cả năm dòng cho **1**. Nếu có mã cho kết quả lớn hơn 1, **chưa được mặc định chọn dòng đầu tiên**, vì có thể hai giá/nhóm khác nhau hoặc danh mục có nhiều hiệu lực thời gian.

### 4.2. Chuẩn hóa mã có kiểm soát

Nếu nguồn có khoảng trắng thông thường hoặc ký tự NBSP (khoảng trắng không ngắt), có thể tạo **cột khóa chuẩn hóa riêng**, ví dụ:

~~~excel
=UPPER(TRIM(SUBSTITUTE([@SKU],CHAR(160)," ")))
~~~

Chỉ dùng công thức này khi quy tắc nghiệp vụ xác nhận mã SKU **không phân biệt hoa/thường** và có thể bỏ khoảng trắng ngoài mã. Phải chuẩn hóa **cả nguồn và danh mục** bằng cùng chính sách, đồng thời giữ cột mã gốc để truy vết.

Không được xóa số 0 đầu nếu `"00123"` và `"123"` là hai mã khác nhau. `TRIM` cũng không giải quyết mọi ký tự Unicode vô hình. Các hàm `COUNTIF`/`XLOOKUP` không được xem như cơ chế kiểm tra tính tương đương phức tạp của mọi hệ thống mã.

## 5. Tra cứu có trạng thái và quy tắc kiểm tra từng dòng

### 5.1. Kiểm tra giá tham chiếu hợp lệ

Trong `tblCatalog`, tạo cột `PriceCheck`:

~~~excel
=IF(AND(ISNUMBER([@UnitPriceVND]),[@UnitPriceVND]>=0),
    "OK","BAD_PRICE")
~~~

Trong tình huống này, giá phải là **số VND không âm**. Giá bằng 0 không tự động là lỗi nếu nghiệp vụ cho phép hàng tặng; ở bài tập chính không có giá 0. Nếu giá danh mục bị trống hoặc là chuỗi không hợp lệ, kết quả cần là `BAD_PRICE` thay vì âm thầm dùng số 0.

Ngoài giá, cột `ProductGroup` cũng phải được kiểm tra đầy đủ trước khi dùng để phân tích cơ cấu. Việc giá hợp lệ **không tự chứng minh** nhóm sản phẩm đã được gán đúng.

### 5.2. Đếm số bản ghi tham chiếu khớp

Trong `tblSales`, tạo cột `MatchCount`:

~~~excel
=COUNTIF(tblCatalog[SKU],[@SKU])
~~~

Ở ví dụ:

- L01–L06 và L08 có `MatchCount = 1`.
- L07 có `MatchCount = 0`.
- Không có dòng nào lớn hơn 1.

Tạo `LookupStatus`:

~~~excel
=IF([@MatchCount]=0,"MISSING",
    IF([@MatchCount]>1,"DUPLICATE_KEY",
        IF(
            XLOOKUP([@SKU],
                    tblCatalog[SKU],
                    tblCatalog[PriceCheck],
                    "BAD_PRICE",0)="OK",
            "MATCHED",
            "INVALID_PRICE"
        )
    )
)
~~~

Thứ tự kiểm tra có chủ đích: **không tìm thấy → khóa trùng → dữ liệu tham chiếu lỗi → khớp hợp lệ**. Với bảng ví dụ, **bảy dòng MATCHED, một dòng MISSING**. Nếu bản Excel không có `XLOOKUP`, kiểm tra giá bằng cách khác có kiểm soát, nhưng không được bỏ kiểm tra số lượng khóa khớp.

Lưu ý rằng `COUNTIF` không phân biệt chữ hoa/chữ thường theo cách tra cứu thông dụng của Excel; nếu mã phân biệt hoa/thường, phải thiết kế quy tắc so khớp tương ứng (ví dụ kiểm tra `EXACT` cùng phương pháp phù hợp), không mặc nhiên dùng các công thức trên.

### 5.3. Dùng XLOOKUP khớp chính xác

Tạo cột `LookupPriceVND`:

~~~excel
=IF([@LookupStatus]="MATCHED",
    XLOOKUP([@SKU],
            tblCatalog[SKU],
            tblCatalog[UnitPriceVND],
            NA(),0),
    "")
~~~

Tham số `0` yêu cầu **exact match**. `NA()` ở đối số “nếu không tìm thấy” là dấu hiệu lỗi bất ngờ khi trạng thái đã báo MATCHED nhưng dữ liệu tham chiếu thay đổi giữa các bước. Với các dòng ngoại lệ, công thức trả chuỗi rỗng để **không tạo ra một giá giả**; trạng thái ngoại lệ vẫn được giữ ở `LookupStatus`.

Tạo cột `ProductGroupLookup` tương tự:

~~~excel
=IF([@LookupStatus]="MATCHED",
    XLOOKUP([@SKU],
            tblCatalog[SKU],
            tblCatalog[ProductGroup],
            NA(),0),
    "UNMAPPED")
~~~

**Không viết:**

~~~excel
=IFERROR(XLOOKUP([@SKU],tblCatalog[SKU],
                 tblCatalog[UnitPriceVND]),0)
~~~

Vì nếu không tìm thấy P99, công thức gán **0 VND** như thể đây là đơn giá thực. Sau đó tổng tiền tra cứu bị giảm mà người dùng có thể không thấy bất kỳ cờ cảnh báo nào. `IFERROR` có thể hữu ích cho giao diện nhưng không được dùng để **che giấu ngoại lệ cần đối soát**.

### 5.4. Đối chiếu số tiền ở cấp dòng

Tạo `CalculatedAmountVND`:

~~~excel
=IF([@LookupStatus]="MATCHED",
    [@Qty]*[@LookupPriceVND],
    "")
~~~

Tạo `DeltaVND` — chênh lệch **giá trị tra cứu tính lại trừ giá trị nguồn**:

~~~excel
=IF([@LookupStatus]="MATCHED",
    [@CalculatedAmountVND]-[@SourceAmountVND],
    "")
~~~

Tạo `RowCheck`:

~~~excel
=IF([@LookupStatus]<>"MATCHED","REVIEW",
    IF([@DeltaVND]=0,"OK","AMOUNT_MISMATCH"))
~~~

Các công thức này giả định **`Qty` và `SourceAmountVND` đã được kiểm tra là số hợp lệ**. Trong dữ liệu thực, nên thêm cờ kiểu dữ liệu, lượng âm, thuế/chiết khấu, phiên bản giá và quy tắc làm tròn trước khi chấm RowCheck. Nếu dùng số thập phân, chỉ đặt **dung sai** theo chính sách tiền tệ đã chốt, không tự bỏ qua mọi chênh lệch nhỏ.

### 5.5. Kết quả tra cứu đúng trên dữ liệu mẫu

| LineID | SKU | LookupStatus | LookupPriceVND | CalculatedAmountVND | SourceAmountVND | RowCheck |
|---|---|---|---:|---:|---:|---|
| L01 | P01 | MATCHED | 100.000 | 200.000 | 200.000 | OK |
| L02 | P02 | MATCHED | 200.000 | 200.000 | 200.000 | OK |
| L03 | P03 | MATCHED | 150.000 | 450.000 | 450.000 | OK |
| L04 | P01 | MATCHED | 100.000 | 100.000 | 100.000 | OK |
| L05 | P04 | MATCHED | 80.000 | 320.000 | 320.000 | OK |
| L06 | P02 | MATCHED | 200.000 | 400.000 | 400.000 | OK |
| **L07** | **P99** | **MISSING** | — | — | **90.000** | **REVIEW** |
| L08 | P03 | MATCHED | 150.000 | 300.000 | 300.000 | OK |

**Quan trọng:** `CalculatedAmountVND` của L07 được để **chưa xác định**, không gán 0. Số **90.000 VND** là số tiền nguồn của L07 đã biết; **đơn giá chuẩn và nhóm sản phẩm chưa được xác minh**. Hai điều này khác nhau.

### 5.6. Nếu chỉ có VLOOKUP hoặc INDEX/MATCH

Với thứ tự cột danh mục **SKU | ProductGroup | UnitPriceVND | PriceCheck**, có thể tra giá bằng:

~~~excel
=VLOOKUP([@SKU],tblCatalog[[SKU]:[UnitPriceVND]],3,FALSE)
~~~

Hoặc:

~~~excel
=INDEX(tblCatalog[UnitPriceVND],
       MATCH([@SKU],tblCatalog[SKU],0))
~~~

Trong `VLOOKUP`, đối số `FALSE` yêu cầu **khớp chính xác**; trong `MATCH`, đối số `0` có ý nghĩa tương ứng. Không bỏ đối số cuối của `VLOOKUP` khi bài toán yêu cầu tra mã chính xác: chế độ gần đúng có thể dẫn đến trả về mã khác mà không lỗi. `INDEX/MATCH` và `XLOOKUP` vẫn cần kiểm tra **khóa trùng, hiệu lực thời gian và kiểu dữ liệu**; chọn hàm khác không tự giải quyết chất lượng danh mục.

Các công thức minh họa dùng dấu phẩy để phân cách tham số. Với Excel có thiết lập vùng dùng dấu chấm phẩy, cần đổi dấu phân cách theo môi trường. `XLOOKUP` yêu cầu phiên bản Excel có hỗ trợ hàm này.

## 6. Tổng kiểm soát: đếm đúng tập và đối soát tiền

### 6.1. Tạo bảng kiểm soát có nguồn độc lập

Đừng chỉ tính tổng sau tra cứu. Hãy lưu các giá trị **trước tra cứu** và đối chiếu với kết quả:

| Chỉ tiêu kiểm soát | Công thức hoặc nguồn | Kỳ vọng |
|---|---|---:|
| Số dòng nguồn | `COUNTA(tblSales[LineID])`; đối chiếu số dòng gốc | **8** |
| Tổng số lượng nguồn | `SUM(tblSales[Qty])` | **16 chiếc** |
| Tổng tiền nguồn | `SUM(tblSales[SourceAmountVND])` | **2.060.000 VND** |
| Số dòng MATCHED | `COUNTIF(tblSales[LookupStatus],"MATCHED")` | **7** |
| Số dòng MISSING | `COUNTIF(tblSales[LookupStatus],"MISSING")` | **1** |
| Số dòng DUPLICATE_KEY / INVALID_PRICE | `COUNTIF` theo từng trạng thái | **0** |
| Tổng tiền nguồn của dòng MATCHED | `SUMIFS` theo trạng thái | **1.970.000 VND** |
| Tổng tiền tính lại của dòng MATCHED | `SUMIFS` theo trạng thái | **1.970.000 VND** |
| Tiền nguồn của dòng MISSING | `SUMIFS` theo trạng thái | **90.000 VND** |
| Số dòng có AMOUNT_MISMATCH | `COUNTIF(tblSales[RowCheck],"AMOUNT_MISMATCH")` | **0** |

Ví dụ các công thức tổng hợp:

~~~excel
=COUNTA(tblSales[LineID])
=SUM(tblSales[SourceAmountVND])
=COUNTIF(tblSales[LookupStatus],"MATCHED")
=COUNTIF(tblSales[LookupStatus],"MISSING")
=COUNTIF(tblSales[LookupStatus],"DUPLICATE_KEY")
=COUNTIF(tblSales[LookupStatus],"INVALID_PRICE")
=COUNTIF(tblSales[RowCheck],"AMOUNT_MISMATCH")

=SUMIFS(tblSales[SourceAmountVND],
        tblSales[LookupStatus],"MATCHED")

=SUMIFS(tblSales[CalculatedAmountVND],
        tblSales[LookupStatus],"MATCHED")

=SUMIFS(tblSales[SourceAmountVND],
        tblSales[LookupStatus],"MISSING")
~~~

**Quan hệ đối soát trong ví dụ:**

~~~text
8 dòng nguồn = 7 MATCHED + 1 MISSING + 0 DUPLICATE_KEY
              + 0 INVALID_PRICE

2.060.000 VND nguồn
    = 1.970.000 VND nguồn thuộc các dòng MATCHED
    +    90.000 VND nguồn thuộc dòng MISSING

1.970.000 VND tính lại từ tra cứu
    - 1.970.000 VND nguồn thuộc các dòng MATCHED
    = 0 VND chênh lệch tổng trong phạm vi MATCHED
~~~

**Không được so tổng 1.970.000 VND sau tra cứu với 2.060.000 VND nguồn rồi kết luận công thức bị sai đúng 90.000 VND.** Chênh lệch đó ở đây là **giá trị nguồn chưa được ánh xạ**, có danh sách ngoại lệ riêng. Việc thiếu mã tham chiếu cần điều tra, nhưng không nhất thiết chứng minh giao dịch nguồn sai hoặc số tiền nguồn bị mất.

### 6.2. Tỷ lệ phủ tra cứu phải có cả số dòng và giá trị

~~~text
Tỷ lệ khớp theo số dòng = 7 / 8 * 100% = 87,50%
Tỷ lệ khớp theo tiền nguồn = 1.970.000 / 2.060.000 * 100%
                           ≈ 95,63%
Giá trị nguồn chưa ánh xạ = 90.000 VND ≈ 4,37% tổng tiền
~~~

Hai tỷ lệ khác nhau: có một dòng chưa khớp nhưng giá trị dòng đó nhỏ so với tổng. Điều này **không** có nghĩa có thể bỏ qua nó. Một giao dịch chưa ánh xạ có thể thuộc dòng sản phẩm rủi ro cao, hoặc quy tắc báo cáo có thể yêu cầu **100% khóa hợp lệ**.

Trong trường hợp có **hoàn tiền âm** hoặc giá trị có dấu, tỷ lệ khớp theo **tổng tiền ròng** có thể bất ổn vì các khoản dương/âm bù trừ. Khi đó cần cân nhắc đo thêm **tổng giá trị tuyệt đối** theo quy tắc được duyệt, và luôn ghi rõ mẫu số.

### 6.3. Tổng kiểm soát theo phân nhóm

Từ danh mục chuẩn, các dòng đã khớp tạo tổng:

| Nhóm sản phẩm | Cấu phần | Doanh thu đã ánh xạ |
|---|---|---:|
| Dụng cụ | P01: 300.000 + P03: 750.000 | **1.050.000 VND** |
| Văn phòng | P02: 600.000 + P04: 320.000 | **920.000 VND** |
| Đồ khác | P05 không có giao dịch | **0 VND** |
| **Tổng đã ánh xạ** | | **1.970.000 VND** |
| **Chưa có nhóm (P99)** | L07 | **90.000 VND nguồn** |
| **Tổng nguồn** | | **2.060.000 VND** |

Phép kiểm tra theo nhóm giúp phát hiện phân bổ sai **giữa các nhóm**, ngay cả khi tổng công ty bằng nhau. Tuy nhiên, nếu cả hai mã bị gán sai giá nhưng đều ở cùng nhóm và có giá trị bù nhau, tổng nhóm vẫn có thể khớp. **Cần giữ phép đối chiếu cấp dòng và kiểm tra chứng từ**.

Đừng dùng công thức kéo tất cả mã không tìm thấy vào nhóm `"Khác"` nếu “Khác” là **nhóm kinh doanh hợp lệ**. Nên dùng trạng thái tách biệt `UNMAPPED` để tránh làm sai cơ cấu sản phẩm.

### 6.4. Kiểm tra bảo toàn dòng sau JOIN hoặc Power Query Merge

`XLOOKUP` thông thường trả một kết quả cho mỗi dòng yêu cầu, nhưng một **Merge/Join** sang danh mục chứa khóa trùng có thể **nhân số dòng**. Ví dụ L02 có SKU P02, nếu bảng tham chiếu chứa hai P02, một JOIN một-nhiều có thể tạo hai dòng cho L02, khiến `SUM(SourceAmountVND)` bị nhân lên.

Vì vậy sau mọi phép Merge/Join cần đối soát:

- **Số `LineID` nguồn** trước và sau; kiểm tra `LineID` nào xuất hiện nhiều lần.
- Tổng tiền gốc đã tải so với tổng tiền ở bảng sau ghép, trên cùng phạm vi.
- Số khóa tham chiếu không khớp, trùng hoặc thiếu giá.
- Cùng quy tắc trạng thái, ngày, đơn vị, phiên bản dữ liệu.

**Không dùng `Remove Duplicates` để chữa số bị nhân** trước khi biết vì sao quan hệ tạo ra nhiều dòng. Có thể cần sửa khóa, áp dụng phiên bản hiệu lực hoặc tổng hợp bảng phụ về đúng mức hạt.

## 7. Vì sao hai lỗi bù trừ có thể qua mặt tổng kiểm soát?

Giả sử công thức ở một bản workbook khác bị **lệch vùng giá trả về** hoặc người vận hành dán đè sai kết quả cho **hai dòng đã MATCHED**:

| LineID | SKU đúng | Đơn giá đúng | Đơn giá tra ra **sai** | Tiền nguồn | Tiền tính sai | Chênh lệch (sai − nguồn) |
|---|---|---:|---:|---:|---:|---:|
| **L02** | P02 | 200.000 | **100.000** | 200.000 | 100.000 | **−100.000** |
| **L04** | P01 | 100.000 | **200.000** | 100.000 | 200.000 | **+100.000** |
| **Hai dòng** | | | | **300.000** | **300.000** | **0** |

Các dòng MATCHED còn lại giữ nguyên. Khi đó:

~~~text
Tổng tiền nguồn trong tập MATCHED:          1.970.000 VND
Tổng tiền tính sai trong tập MATCHED:       1.970.000 VND
Chênh lệch tổng:                                   0 VND

Nhưng L02 sai -100.000 và L04 sai +100.000.
Số dòng AMOUNT_MISMATCH:                            2
Tổng trị tuyệt đối các chênh lệch dòng:       200.000 VND
~~~

**Tổng khớp không chứng minh từng dòng đúng.** Trong trường hợp này cả `SUM` đầu ra và nguồn đã MATCHED vẫn bằng 1.970.000 VND, nhưng phân bổ giá trị và báo cáo theo SKU/nhóm có thể sai. Chênh lệch tổng bằng 0 chỉ cho biết **các sai lệch dương/âm đã bù trừ**.

Để tăng sức kiểm tra:

1. Kiểm tra **từng dòng** qua `RowCheck = AMOUNT_MISMATCH`; trong tình huống bù trừ, cả L02 và L04 bị gắn cờ.
2. Đếm số dòng sai thay vì chỉ lấy `SUM(DeltaVND)`.
3. Nếu cần đo quy mô sai lệch, tính `ABS(DeltaVND)` theo dòng hợp lệ rồi cộng **giá trị tuyệt đối**; không tính `ABS(SUM(DeltaVND))`.
4. Đối soát **theo SKU, cửa hàng, kỳ, nhóm**, vì sai lệch ở một chiều có thể bị che ở tổng.
5. **Kiểm chứng thủ công** những dòng rủi ro hoặc bất thường bằng danh mục có thẩm quyền và chứng từ gốc, thay vì chỉ đọc lại chính giá trị Excel đã tra cứu.

Nếu chỉ sai **nhóm sản phẩm** mà tiền nguồn và đơn giá đều đúng, `RowCheck` theo số tiền có thể vẫn là OK. Phép kiểm chứng nhóm phải so độc lập **SKU → ProductGroup**. Đây là lý do cần nhiều lớp kiểm tra chứ không một chỉ tiêu “chênh tiền = 0”.

## 8. Mẫu đối chiếu thủ công: chọn thế nào để phát hiện lỗi có ý nghĩa?

### 8.1. Đối chiếu với bằng chứng độc lập

Một mẫu thủ công không phải là thao tác mở file rồi nhìn hai ô Excel có giống nhau không. Mỗi dòng mẫu phải đi được:

~~~text
LineID nguồn
   → SKU gốc và số lượng trên chứng từ/hệ thống giao dịch
   → mã SKU chuẩn theo quy tắc được phê duyệt
   → danh mục giá và nhóm sản phẩm có hiệu lực đúng thời điểm
   → giá/nhóm trả về bởi công thức tra cứu
   → số tiền tính lại và chênh lệch
   → kết luận, bằng chứng, người kiểm tra và trạng thái xử lý
~~~

**Độc lập tương đối của bằng chứng là quan trọng.** Nếu cả danh mục “để đối chiếu” và công thức tra cứu đều lấy từ cùng một file sai mà không qua kiểm tra, hai bên giống nhau không chứng minh mã thực sự đúng. Dùng chứng từ gốc, phiên bản bảng giá được phê duyệt, dữ liệu chủ có quản lý hoặc một nguồn có thẩm quyền theo chính sách.

### 8.2. Chọn mẫu theo rủi ro và bổ sung mẫu không thiên lệch

Trước khi xem kết quả chi tiết, nên lập **quy tắc chọn mẫu** và ghi mã dòng đã chọn. Một kế hoạch thực tế có thể gồm:

- **Kiểm tra toàn bộ ngoại lệ:** mọi mã `MISSING`, `DUPLICATE_KEY`, `INVALID_PRICE` và `AMOUNT_MISMATCH` phải có quy trình xác minh. Không coi chúng là “mẫu ngẫu nhiên”.
- **Dòng có giá trị cao:** ưu tiên các giao dịch lớn hoặc khác thường, vì hậu quả số tiền có thể lớn.
- **Dòng ở ranh giới thay đổi:** SKU mới, đổi nhóm, đổi giá, thay phiên bản danh mục hoặc phát sinh gần ngày hiệu lực.
- **Mã dễ nhầm:** khác nhau bởi số 0 đầu, dấu cách, ký tự tương tự hoặc mã có nhiều phiên bản.
- **Mẫu bổ sung được chọn khách quan:** chọn ngẫu nhiên hoặc theo phương pháp có quy tắc từ tập **đã MATCHED và chưa có cờ**, để tránh chỉ kiểm tra các dòng “trông nguy hiểm” mà bỏ sai lệch âm thầm.
- **Đủ các phân khúc liên quan:** không chỉ chọn giao dịch một cửa hàng nếu báo cáo phục vụ nhiều vùng/kênh.

Nếu dùng `RAND()` để bốc mẫu, giá trị có thể **thay đổi khi tính lại workbook**. Khi cần tái dựng kiểm toán, hãy **lưu cố định danh sách `LineID` đã chọn, thời điểm và nguyên tắc chọn**, thay vì chỉ giữ cột RAND động. Không chọn mẫu theo tiện tay hoặc chỉ chọn các dòng mà công thức cho kết quả đẹp.

Một **mẫu theo rủi ro** thường không đại diện ngẫu nhiên cho toàn tập. Vì thế không được nói “2/5 dòng mẫu sai nghĩa là 40% mọi giao dịch sai” nếu quy trình chọn đã cố tình ưu tiên dòng nghi ngờ. Chỉ khi có thiết kế lấy mẫu xác suất phù hợp mới có cơ sở ước lượng tỷ lệ lỗi toàn thể với độ không chắc chắn đã tính.

### 8.3. Phiếu đối chiếu cho một dòng

| Trường nhật ký | Nội dung ví dụ |
|---|---|
| `CheckID` / `LineID` | MC-202611-02 / L02 |
| Thời điểm và người kiểm tra | Ghi theo phiên kiểm thử thực tế |
| `RawSKU`, `NormalizedSKU` | P02 / P02 |
| Danh mục chuẩn và phiên bản | Bảng giá được phê duyệt có hiệu lực tháng 11/2026 |
| Chứng từ độc lập | Đường dẫn/mã tham chiếu hóa đơn hoặc bản ghi gốc có phân quyền |
| Giá/nhóm đúng từ danh mục | 200.000 VND / Văn phòng |
| Giá/nhóm Excel đang trả | 100.000 VND / Văn phòng trong kịch bản lỗi |
| Tiền nguồn và tiền tính | 200.000 / 100.000 VND |
| Kết luận | FAIL: lỗi tra giá, chênh −100.000 VND |
| Giả thuyết nguyên nhân | Vùng trả giá lệch hoặc công thức/dán đè sai; cần xác minh |
| Chủ sở hữu xử lý, phê duyệt, phiên bản sửa | Ghi theo quy trình thực tế; không tự đặt tên người duyệt |
| Kiểm tra lại | Cập nhật giá đúng, chênh 0, tổng và nhóm được đối soát lại |

Không công bố chứng từ có dữ liệu cá nhân hoặc giá hợp đồng nhạy cảm trong bản tổng hợp dashboard. Nhật ký có thể chứa **mã tham chiếu** dẫn tới kho chứng từ có phân quyền, không cần sao chép toàn bộ nội dung chứng từ vào file Excel.

### 8.4. Áp dụng cho bộ dữ liệu ví dụ

Một mẫu kiểm chứng **minh họa, được chọn cố định**:

| Dòng | Lý do chọn | Điều cần đối chiếu | Kết quả giả định nếu workbook gặp lỗi bù trừ ở mục 7 |
|---|---|---|---|
| **L07** | Bắt buộc xử lý vì `MISSING` | SKU P99 có mã chuẩn hoặc chứng từ đổi mã không? | **UNRESOLVED** đến khi chủ nguồn xác minh |
| **L02** | Kiểm tra mã lặp xuất hiện tại nhiều giao dịch | SKU P02 phải có giá 200.000, Qty 1 | **FAIL**, Excel đang cho 100.000 |
| **L04** | Kiểm tra SKU P01 cùng nhóm nhưng khác dòng | SKU P01 phải có giá 100.000, Qty 1 | **FAIL**, Excel đang cho 200.000 |
| **L03** | Kiểm tra giao dịch giá trị cao trong dữ liệu mẫu | 3 × 150.000 = 450.000 | **PASS** |
| **L08** | Kiểm tra bổ sung một dòng đã MATCHED | 2 × 150.000 = 300.000 | **PASS** |

Ở bản dữ liệu **đúng** của mục 5, L02 và L04 phải PASS; bảng trên **chỉ** là một thử nghiệm phát hiện lỗi được **cố tình đưa vào** ở mục 7. Không gộp hai kịch bản thành một bảng báo cáo thực tế.

Trong vận hành, lỗi cấp dòng nên được phát hiện tự động bằng `RowCheck` trước; mẫu thủ công giúp **xác minh cơ chế sai, kiểm tra các trường như nhóm sản phẩm mà phép kiểm tra số tiền không bao quát và kiểm tra bằng nguồn độc lập**. Mẫu không thể thay thế kiểm tra toàn bộ ngoại lệ đã phát hiện.

## 9. Quy trình xử lý khi đối soát thất bại

~~~mermaid
flowchart TD
    A["Chốt tổng và số dòng nguồn"] --> B["Kiểm tra khóa, XLOOKUP và cờ trạng thái"]
    B --> C["Tính tổng kiểm soát, chênh dòng và phân nhóm"]
    C --> D["Đối chiếu mẫu thủ công với chứng từ độc lập"]
    D --> E{"Có chênh lệch hay ngoại lệ?"}
    E -->|"Không"| F["Ghi phiên bản, kết quả và người xác nhận"]
    E -->|"Có"| G["Khoanh vùng lỗi: nguồn, khóa, danh mục, công thức, ngày hiệu lực"]
    G --> H["Chủ sở hữu xác minh và phê duyệt cách khắc phục"]
    H --> I["Sửa tại nguồn hoặc tầng xử lý có ghi vết"]
    I --> J["Chạy lại kiểm tra dòng, tổng, mẫu và báo cáo bị ảnh hưởng"]
    J --> E
~~~

### 9.1. Phân loại lỗi để không sửa nhầm

| Dấu hiệu | Cách điều tra | Hành động đúng |
|---|---|---|
| `MISSING` | Mã gốc có bị thiếu, nhập sai hoặc chưa thêm vào danh mục chưa? | Giữ ngoại lệ; yêu cầu chủ nguồn xác nhận trước khi ánh xạ |
| `DUPLICATE_KEY` | Có hai dòng danh mục cùng thời điểm/kênh hay nhiều phiên bản hợp lệ? | Chốt khóa kết hợp/hiệu lực; không lấy ngẫu nhiên dòng đầu |
| `INVALID_PRICE` | Giá trống, kiểu văn bản sai, đơn vị tiền khác? | Sửa dữ liệu chủ theo quy trình, ghi phiên bản |
| `AMOUNT_MISMATCH` | Qty, giá, giảm giá, thuế và điều kiện bán có cùng quy tắc không? | Xác minh nguồn và quy tắc trước khi sửa |
| Tổng nguồn khác tổng đã ánh xạ | Có nhóm chưa khớp, dòng bị loại, trùng sau JOIN? | Phân rã thành matched/missing/duplicate, không ép tổng bằng nhau |
| Tổng tiền khớp nhưng báo cáo cơ cấu sai | Gán sai ProductGroup/SKU, lỗi dương âm bù trừ | Đối soát theo dòng, SKU, nhóm; rà nguồn độc lập |
| Số tháng trước thay đổi | Danh mục đổi, tham chiếu dùng giá hiện tại cho lịch sử? | Phiên bản hóa danh mục và quy tắc ngày hiệu lực |

### 9.2. Tra cứu theo ngày hiệu lực khi danh mục thay đổi

Giả sử bảng giá không còn **một SKU/một dòng**, mà có nhiều bản ghi với các khoảng hiệu lực:

~~~text
SKU | ValidFrom  | ValidTo (không bao gồm) | UnitPriceVND
P02 | 01/10/2026 | 01/12/2026             | 200.000
P02 | 01/12/2026 | 01/02/2027             | 210.000
~~~

Khi đó tra cứu theo **SKU đơn lẻ** có thể lấy sai phiên bản. Khóa logic phải là **SKU + ngày giao dịch nằm trong [ValidFrom,ValidTo)**, cùng kênh/hợp đồng nếu bảng giá yêu cầu. Nếu dùng một bảng giá có tên `tblPriceHistory` và cột thời gian là ngày Excel thật, có thể **đếm số bản ghi có hiệu lực** bằng:

~~~excel
=COUNTIFS(tblPriceHistory[SKU],[@SKU],
          tblPriceHistory[ValidFrom],"<="&[@PostingDate],
          tblPriceHistory[ValidTo],">"&[@PostingDate])
~~~

Với mô hình mỗi SKU chỉ có **một khoảng hiệu lực hợp lệ tại một thời điểm**, kết quả phải là **1**: `0` nghĩa là không có phiên bản phù hợp, `>1` là chồng lấn hiệu lực. Công thức trên giả định `ValidTo` **luôn được điền** và không bao gồm ngày cuối. Nếu nguồn dùng ngày kết thúc bao gồm, có ô trống cho bản hiện hành hoặc thời gian có giờ, phải điều chỉnh quy tắc rõ ràng trước khi sử dụng.

Việc lấy **giá đầu tiên** của danh mục phiên bản không có tiêu chí thời gian là sai thiết kế. Cần đảm bảo đúng quan hệ và truy vết phiên bản ngay cả khi tổng tiền hiện tại trùng với số nguồn.

### 9.3. Quy tắc sửa và phát hành

1. **Lưu bản gốc:** giữ SKU, số lượng, tiền, mã chứng từ và lần trích xuất. Không ghi đè các trường nguồn nhằm làm công thức khớp.
2. **Ghi hồ sơ lỗi:** mã dòng, trạng thái, mức chênh, quy tắc phát hiện, bằng chứng và người xử lý.
3. **Phê duyệt cách khắc phục:** sửa SKU tại nguồn, danh mục, khóa kết hợp hay công thức tra cứu; không tự gán “gần đúng”.
4. **Chạy lại toàn bộ phép kiểm tra liên quan:** số dòng, khóa, trạng thái, tổng tiền, tổng nhóm, giá trị tuyệt đối chênh và mẫu chứng từ.
5. **Kiểm tra tác động:** KPI, bảng Pivot, Power BI, Tableau hoặc Looker có dùng kết quả ấy không? Kỳ đã công bố có cần tái tính hoặc thông báo thay đổi không?
6. **Lưu phiên bản:** dữ liệu nguồn, danh mục, công thức, lịch cập nhật và người xác nhận. Không công bố “đã đúng” chỉ vì một số tổng bằng 0.

Nếu còn ngoại lệ trọng yếu chưa xử lý, có thể **tạm hoãn phát hành** hoặc công bố với nhãn **chưa hoàn chỉnh** theo quy trình nghiệp vụ. Không tự loại mã chưa khớp khỏi báo cáo tổng rồi hiển thị con số như thể toàn bộ nguồn đã được xử lý.

## 10. Bảng kiểm nghiệm thu để đưa dữ liệu vào dashboard

| Kiểm tra | Kỳ vọng trên dữ liệu mẫu chuẩn | Tại sao cần |
|---|---|---|
| Số dòng nguồn độc lập | **8** | Phát hiện thiếu hoặc nhân bản dòng |
| Khóa `LineID` | Mỗi dòng **duy nhất** | Giữ đúng mức hạt |
| Khóa SKU danh mục | Mỗi SKU **duy nhất trong phiên bản này** | Không để hàm lấy dòng đầu tùy ý |
| Tổng tiền nguồn | **2.060.000 VND** | Mốc kiểm soát độc lập |
| Số MATCHED / MISSING | **7 / 1** | Biết chính xác độ phủ |
| Giá trị nguồn trong MATCHED | **1.970.000 VND** | So cùng phạm vi với kết quả tính lại |
| Tiền tính lại MATCHED | **1.970.000 VND** | Xác nhận tổng phần tra cứu |
| Tiền MISSING | **90.000 VND** | Không giấu giá trị chưa ánh xạ |
| Số AMOUNT_MISMATCH | **0** sau khi dữ liệu đúng | Chặn sai cấp dòng dù tổng bằng nhau |
| Tổng theo nhóm MATCHED | **1.050.000 + 920.000 = 1.970.000 VND** | Kiểm soát phân loại sản phẩm |
| Mẫu đối chiếu | Mọi dòng mẫu PASS hoặc ngoại lệ có hồ sơ | Có bằng chứng độc lập |
| Tình huống lỗi bù trừ | **2 dòng lỗi**, dù tổng lệch **0 VND** | Kiểm tra phát hiện sai lệch ẩn |
| Tình huống có phiên bản giá | Có đúng **1 bản ghi hiệu lực**/SKU/ngày | Tránh dùng giá sai thời điểm |
| Quyền và thời gian làm mới | Nhìn thấy phiên bản/kỳ; không lộ danh mục nhạy cảm | Báo cáo đáng tin và có kiểm soát |

### Khi dựng KPI theo trạng thái kiểm chứng

Một trang giám sát chất lượng BI có thể trình bày:

| KPI giám sát | Ý nghĩa |
|---|---|
| **Tỷ lệ khớp theo dòng** | `7/8 = 87,50%` trong dữ liệu mẫu |
| **Tổng tiền nguồn chưa ánh xạ** | **90.000 VND**, không tự xem là mất doanh thu |
| **Số mã trùng / giá không hợp lệ** | Các lỗi của danh mục tham chiếu |
| **Số dòng lệch tiền** | Sai lệch cấp dòng sau khi áp dụng quy tắc đúng |
| **Tổng trị tuyệt đối chênh tiền** | Cho biết có sai lệch bù trừ hay không |
| **Số ngoại lệ chưa duyệt** | Trạng thái cần giải quyết trước công bố |
| **Mốc nguồn, danh mục và lần kiểm tra** | Để tái dựng kết quả khi nguồn thay đổi |

**Không gọi “tỷ lệ khớp 87,5%” là “độ chính xác tra cứu 87,5%”.** Trong tám dòng, bảy dòng tìm được khóa, nhưng độ đúng của giá/nhóm còn phụ thuộc đối soát từng dòng và chứng từ. Một dòng khớp SKU vẫn có thể mang sai giá hoặc sai phiên bản.

## 11. Lỗi Excel thường gặp cần tránh

| Sai lầm | Hậu quả | Cách phòng ngừa |
|---|---|---|
| Dùng `VLOOKUP` không có `FALSE` | Có thể trả mã gần đúng ngoài ý muốn | Dùng exact match và kiểm tra khóa |
| Coi kết quả `XLOOKUP` khác lỗi là đúng | Có thể lấy dòng đầu trong khóa trùng | Kiểm tra `MatchCount` và hiệu lực |
| `IFERROR(lookup,0)` ở mọi dòng | Giấu mã không tìm thấy thành giá 0 | Giữ `MISSING`/`UNMAPPED` riêng |
| Không bảo toàn mã số 0 đầu | Ghép nhầm sản phẩm hoặc khách hàng | Lưu mã dạng văn bản, kiểm tra chuẩn hóa |
| Nhân bản dòng sau Merge | Tổng nguồn có thể bị thổi phồng | Đối soát `LineID` và số dòng sau ghép |
| Chỉ so hai tổng tiền | Lỗi dương/âm có thể bù trừ | Kiểm tra từng dòng, trị tuyệt đối chênh và mẫu độc lập |
| Chỉ kiểm tra dòng có lỗi công thức | Bỏ qua các kết quả sai nhưng không báo lỗi | Mẫu bổ sung từ các dòng đã MATCHED |
| Dùng giá hiện tại cho giao dịch lịch sử | Sai doanh thu/kết quả phân loại theo kỳ | Lookup theo phiên bản và ngày hiệu lực |
| Cộng tỷ lệ phủ theo phòng ban | Nhầm trọng số nhóm | Tính lại tử số/mẫu số tại tổng toàn phạm vi |
| Bỏ hết ngoại lệ để tổng khớp | Che giấu dữ liệu chưa được xác minh | Đối soát nguồn = matched + unresolved |
| Cho rằng mẫu thủ công chứng minh 100% đúng | Mẫu hữu hạn có thể bỏ sót lỗi | Kết hợp tự động toàn bộ và mẫu có thiết kế |
| Không giữ số nguồn độc lập | Có thể đối chiếu cùng lỗi ở hai nơi | Chốt control totals từ dữ liệu trước tra cứu |

## 12. Bài thực hành: tổng khớp nhưng vẫn có dòng tra cứu sai

Sử dụng **bộ dữ liệu giả định mới**, không cộng với tình huống ở mục 3.

### 12.1. Danh mục chuẩn

Giả sử trong kỳ đang xét, một SKU chỉ có một giá hợp lệ; không giảm giá hay thuế bổ sung:

| SKU | UnitPriceVND |
|---|---:|
| K01 | 50.000 |
| K02 | 120.000 |
| K03 | 80.000 |

### 12.2. Dòng bán nguồn

| LineID | SKU | Qty | SourceAmountVND |
|---|---|---:|---:|
| S1 | K01 | 2 | 100.000 |
| S2 | K02 | 1 | 120.000 |
| S3 | K03 | 3 | 240.000 |
| S4 | K02 | 2 | 240.000 |
| S5 | **K99** | 1 | 70.000 |
| S6 | K01 | 1 | 50.000 |

Một bản workbook bị lỗi **giả định** có kết quả tra giá:

- Dòng **S2** tra ra **50.000 VND/chiếc** thay vì 120.000.
- Dòng **S6** tra ra **120.000 VND/chiếc** thay vì 50.000.
- Các dòng MATCHED còn lại có đơn giá đúng; S5 không có mã trong danh mục.

**Yêu cầu:**

1. Xác định số dòng nguồn, tổng số lượng và tổng tiền nguồn **trước tra cứu**.
2. Phân loại số dòng `MATCHED` và `MISSING`; tính tổng tiền nguồn thuộc mỗi nhóm và tỷ lệ phủ theo số dòng.
3. Tính tổng tiền được tra cứu từ **kết quả bị lỗi** (chỉ các dòng MATCHED), so với tổng tiền nguồn trên chính các dòng ấy. Kết luận có sai lệch hay không khi chỉ nhìn tổng?
4. Tính `DeltaVND = CalculatedAmountVND − SourceAmountVND` cho S2 và S6. Tính **tổng chênh**, **tổng trị tuyệt đối chênh** và số dòng sai.
5. Nêu cách chọn mẫu thủ công nhằm phát hiện S2, S6 và xử lý S5; giải thích vì sao một mẫu theo rủi ro không được suy rộng tỷ lệ lỗi.
6. Nếu danh mục xuất hiện thêm một dòng **K02 giá 125.000 VND** nhưng không có trường thời gian hiệu lực, `COUNTIF` và `LookupStatus` cần phản ánh thế nào? Có nên để `XLOOKUP` lấy dòng đầu tiên không?
7. Đề xuất một bảng nghiệm thu tối thiểu có số dòng, số khớp, số không khớp, tổng nguồn, tổng đã ánh xạ và kết quả đối chiếu thủ công.

### Gợi ý tự đối chiếu

1. **6 dòng nguồn**, tổng số lượng **10 chiếc** (`2+1+3+2+1+1`); tổng tiền **820.000 VND** (`100.000+120.000+240.000+240.000+70.000+50.000`).
2. **5 MATCHED, 1 MISSING** (S5 K99); tỷ lệ khớp theo dòng **5/6 ≈ 83,33%**. Tổng tiền nguồn của MATCHED là **750.000 VND**, của MISSING là **70.000 VND**; 750.000 + 70.000 = 820.000.
3. Workbook lỗi trả số tiền MATCHED: S1 **100.000**, S2 **50.000**, S3 **240.000**, S4 **240.000**, S6 **120.000**, tổng **750.000 VND**. Như vậy, **tổng sai trừ tổng nguồn MATCHED vẫn bằng 0**, nhưng đây là kết quả **bù trừ sai lệch**, chưa phải bằng chứng các dòng đúng.
4. S2 có `DeltaVND = 50.000 − 120.000 = −70.000 VND`; S6 có `DeltaVND = 120.000 − 50.000 = +70.000 VND`. Tổng chênh **0**, tổng trị tuyệt đối chênh **140.000 VND**, có **2 dòng AMOUNT_MISMATCH**.
5. Phải xác minh **toàn bộ S5** vì không tìm thấy mã; ưu tiên S2/S6 trong mẫu so giá với danh mục/phê duyệt và thêm một số dòng MATCHED khác theo quy tắc khách quan. Không coi tỷ lệ lỗi trong mẫu rủi ro là tỷ lệ lỗi tổng thể.
6. Khi danh mục có **hai dòng K02**, `MatchCount` của S2/S4 thành **2** và trạng thái phải là **DUPLICATE_KEY**, chặn việc chấp nhận giá tùy ý. Cần xác minh xem đây là bản ghi trùng sai hay phiên bản cần thêm khóa ngày/kênh; không chọn bừa dòng đầu.
7. Bảng nghiệm thu tối thiểu: `6 nguồn = 5 MATCHED + 1 MISSING`; `820.000 = 750.000 nguồn đã ánh xạ + 70.000 chưa ánh xạ`; hai dòng sai cần khắc phục; đối soát thủ công xác minh giá K02/K01; chỉ kết luận hoàn tất sau khi sửa và chạy lại kiểm tra.

## Ghi nhớ

**Một phép tra cứu đáng tin phải đúng khóa, đúng bản ghi tham chiếu, đúng giá trị, đúng phạm vi thời gian và được kiểm chứng độc lập.** Tổng kiểm soát giúp phát hiện thiếu hoặc nhân dòng và đối soát nguồn với phần đã ánh xạ, nhưng tổng bằng nhau **không loại trừ lỗi bù trừ**. Vì vậy, cần kết hợp **kiểm tra khóa trước tra cứu, trạng thái ngoại lệ, chênh lệch từng dòng, tổng theo phân nhóm và mẫu thủ công dựa trên chứng từ có thẩm quyền**. Khi nguồn, danh mục và phiên bản phép tra cứu có thể truy vết, dữ liệu đầu ra mới đủ cơ sở để tạo KPI, bảng tính và dashboard BI phục vụ quyết định kinh doanh.
