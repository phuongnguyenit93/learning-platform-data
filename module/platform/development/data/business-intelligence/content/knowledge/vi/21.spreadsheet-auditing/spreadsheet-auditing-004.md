# Phân biệt lỗi cần xử lý với lỗi đang bị IFERROR che khuất

## 1. Vì sao một workbook không hiện lỗi vẫn có thể sai?

Một bảng tính bán hàng dùng công thức:

~~~excel
=IFERROR([@Qty]*[@UnitPriceVND]*(1-[@DiscountRate]),0)
~~~

Người tạo báo cáo thấy không còn `#N/A` hay `#VALUE!`, tổng doanh thu vẫn hiển thị và PivotTable vẫn chạy. Nhưng nếu mã sản phẩm chưa có trong danh mục hoặc số lượng bị nhập thành chữ `"hai"`, công thức có thể trả về **0**. Tổng báo cáo vì thế thấp hơn thực tế mà không ai biết có dòng cần điều tra.

Đây là rủi ro của việc dùng **`IFERROR` như một chiếc khăn che mọi lỗi**. Hàm có ích khi lỗi là một trường hợp đã dự kiến và có cách trình bày thay thế phù hợp; nhưng nếu dùng để thay mọi lỗi bằng 0 hoặc chuỗi rỗng, nó có thể biến lỗi dữ liệu, lỗi tham chiếu, lỗi công thức và lỗi nghiệp vụ thành một kết quả trông có vẻ hợp lệ.

Trong module **BUSINESS_INTELLIGENCE**, bảng tính Excel thường là một mắt xích của quy trình chuẩn hóa chỉ số, đối soát số liệu và xây báo cáo trên Excel, Power BI, Tableau hoặc Looker. Kiểm toán bảng tính vì vậy cần trả lời:

1. **Lỗi nào là trạng thái nghiệp vụ đã dự kiến?** Ví dụ mã sản phẩm chưa có trong danh mục, mẫu số bằng 0 hoặc không có giao dịch trong kỳ.
2. **Lỗi nào cho thấy công thức hoặc dữ liệu bị hỏng?** Ví dụ tham chiếu bị xóa, số nhập thành text, khóa danh mục trùng, hoặc phép tính sai kiểu.
3. **Làm sao để báo cáo vẫn dễ đọc mà người kiểm tra không mất dấu lỗi?** Cần có cột trạng thái, danh sách ngoại lệ, số dòng bị ảnh hưởng và tổng đối soát.

Sau bài học, người học có thể phân loại lỗi Excel, giải thích khác biệt giữa `IFERROR` và `IFNA`, thiết kế trạng thái kiểm tra trước khi tính KPI, phát hiện lỗi bị che, lần theo công thức và lập checklist nghiệm thu workbook.

## 2. Phân biệt lỗi Excel, ngoại lệ dữ liệu và kết quả nghiệp vụ hợp lệ

Không phải mọi trường hợp “không có kết quả” đều là lỗi công thức. Cần tách ít nhất ba nhóm:

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| **Lỗi tính toán/tham chiếu** | `#VALUE!` vì nhân text; `#REF!` vì công thức tham chiếu ô đã bị xóa; `#DIV/0!` ngoài dự kiến | Điều tra nguyên nhân và sửa nguồn/công thức. Không đổi thành 0 để báo cáo chạy tiếp. |
| **Ngoại lệ dữ liệu cần nghiệp vụ xử lý** | Mã SKU chưa có trong danh mục; thiếu CustomerID; ngày không hợp lệ; số lượng bằng 0 trong giao dịch bán | Gắn trạng thái cụ thể, giữ bản ghi và chuyển danh sách ngoại lệ cho chủ dữ liệu. |
| **Kết quả hợp lệ theo nghiệp vụ** | Không có đơn trong một ngày; khách chưa mua trong kỳ; một vùng không phát sinh doanh thu | Hiển thị 0, trống có giải thích hoặc “Không phát sinh” theo định nghĩa KPI. |

Ví dụ, **doanh thu bằng 0** có thể hợp lệ khi một vùng không phát sinh đơn; nhưng doanh thu bằng 0 do `IFERROR(...,0)` bắt lỗi tra SKU lại không phải kết quả kinh doanh. Hai giá trị có thể giống nhau trên thẻ KPI nhưng ý nghĩa hoàn toàn khác.

### 2.1. Những mã lỗi Excel thường gặp

| Mã lỗi | Nguyên nhân thường gặp | Câu hỏi kiểm tra |
|---|---|---|
| **`#N/A`** | Hàm tra cứu không tìm thấy khóa; hàm tìm kiếm không có kết quả | Khóa có tồn tại, đúng kiểu và đã chuẩn hóa chưa? |
| **`#VALUE!`** | Dùng sai kiểu dữ liệu trong phép tính hoặc đối số | Số lượng/giá trị có đang là text, ngày có hợp lệ không? |
| **`#DIV/0!`** | Chia cho 0 hoặc ô mẫu số rỗng | Mẫu số 0 là trạng thái hợp lệ hay nguồn bị thiếu? |
| **`#REF!`** | Tham chiếu không còn hợp lệ, vùng/cột bị xóa hoặc workbook nguồn không sẵn sàng | Công thức đang phụ thuộc vào ô, cột hoặc file nào? |
| **`#NAME?`** | Sai tên hàm, tên vùng, thiếu dấu ngoặc kép hoặc hàm không được phiên bản hỗ trợ | Tên hàm/Name Manager/phiên bản Excel có đúng không? |
| **`#NUM!`** | Giá trị số không hợp lệ hoặc phép tính vượt giới hạn | Đầu vào có nằm trong miền nghiệp vụ cho phép không? |
| **`#NULL!`** | Dùng sai toán tử giao vùng hoặc tham chiếu vùng không giao nhau | Cú pháp địa chỉ vùng có đúng không? |
| **`#SPILL!`** | Mảng động không thể tràn vì ô cản trở hoặc cấu trúc không hỗ trợ | Vùng dự kiến có trống và không bị gộp ô không? |
| **`#CALC!`** | Một số phép tính mảng không tạo được kết quả, ví dụ `FILTER` không có dòng mà không có nhánh thay thế | Tập kết quả rỗng có được xử lý theo hợp đồng không? |

Một lỗi có thể xuất hiện từ công thức, từ kiểu dữ liệu hoặc từ cấu trúc workbook. **Mã lỗi chỉ là dấu hiệu**, không phải chẩn đoán cuối cùng.

## 3. Dữ liệu mẫu: giao dịch, danh mục và những ngoại lệ có chủ đích

Ta dùng một workbook giả định có hai bảng: `tblProducts` là danh mục sản phẩm và `tblSales` là các dòng giao dịch. Đơn vị tiền là **VND**; tỷ lệ giảm giá là số phần trăm Excel (10% được lưu là 0,10). Mỗi dòng giao dịch là **một dòng hàng** có khóa `LineID` duy nhất. Dữ liệu chỉ phục vụ học tập, không phải số liệu doanh nghiệp thực tế.

### 3.1. Danh mục sản phẩm — tblProducts

| ProductID | ProductName | UnitPriceVND | UnitCostVND |
|---|---|---:|---:|
| P01 | Bộ quét mã | 100.000 | 60.000 |
| P02 | Giá đỡ | 200.000 | 120.000 |
| P03 | Dây cáp | 150.000 | 90.000 |

Mỗi `ProductID` phải xuất hiện đúng **một lần** trong danh mục. Đó là điều kiện để phép tra giá/giá vốn trả về một sản phẩm xác định. Nếu mã bị lặp, `XLOOKUP` có thể lấy kết quả khớp đầu tiên và che xung đột danh mục.

### 3.2. Bảng giao dịch — tblSales

| LineID | OrderID | ProductID | Qty | DiscountRate | OrderStatus |
|---|---|---|---:|---:|---|
| L001 | O101 | P01 | 2 | 10% | PAID |
| L002 | O101 | P02 | 1 | 0% | PAID |
| L003 | O102 | P01 | 1 | 0% | PAID |
| L004 | O103 | P03 | 3 | 10% | PAID |
| L005 | O104 | P02 | 1 | 5% | PAID |
| L006 | O105 | P99 | 1 | 0% | PAID |
| L007 | O106 | P01 | `"hai"` | 0% | PAID |
| L008 | O107 | P03 | 2 | 0% | CANCELLED |
| L009 | O108 | P01 | 0 | 0% | PAID |

Khi tái tạo, nhập `LineID`, `OrderID`, `ProductID` và `OrderStatus` dưới dạng **Text**; `Qty` là Number ngoại trừ L007 cố ý nhập text; `DiscountRate` là Percentage. Chọn mỗi vùng và tạo Excel Table, đặt tên chính xác `tblProducts` và `tblSales`.

Các ngoại lệ đã cài vào dữ liệu:

- **L006:** P99 không có trong danh mục.
- **L007:** số lượng là text `"hai"`, không phải số 2.
- **L008:** đơn đã hủy, không được tính doanh thu đã thanh toán.
- **L009:** số lượng bằng 0; theo quy tắc bài học, một dòng bán phải có Qty lớn hơn 0.

### 3.3. Doanh thu chuẩn nếu chỉ tính dòng READY

| LineID | Cách tính | Doanh thu thuần (VND) | Giá vốn (VND) | Lãi gộp (VND) |
|---|---|---:|---:|---:|
| L001 | 2 × 100.000 × (1 − 10%) | 180.000 | 120.000 | 60.000 |
| L002 | 1 × 200.000 × (1 − 0%) | 200.000 | 120.000 | 80.000 |
| L003 | 1 × 100.000 × (1 − 0%) | 100.000 | 60.000 | 40.000 |
| L004 | 3 × 150.000 × (1 − 10%) | 405.000 | 270.000 | 135.000 |
| L005 | 1 × 200.000 × (1 − 5%) | 190.000 | 120.000 | 70.000 |
| **Tổng READY** | | **1.075.000** | **690.000** | **385.000** |

Chỉ có **5 dòng READY**, thuộc **4 đơn duy nhất** (O101 xuất hiện hai dòng), doanh thu thuần **1.075.000 VND**. L006, L007, L009 cần xử lý; L008 là dòng **EXCLUDED_STATUS** vì đơn đã hủy. Không đưa các dòng đó vào doanh thu PAID chỉ vì công thức có thể tạo ra một số.

## 4. IFERROR làm gì và vì sao có thể nguy hiểm?

`IFERROR(value, value_if_error)` trả về giá trị thứ hai khi biểu thức đầu tiên phát sinh **bất kỳ lỗi Excel nào**. Hàm này có thể bắt `#N/A`, `#VALUE!`, `#DIV/0!`, `#REF!` và những lỗi khác.

~~~excel
=IFERROR(1/0,0)
~~~

Kết quả là **0**, dù phép chia không thực hiện được. Công thức không cho biết vì sao mẫu số bằng 0.

Một ví dụ khác:

~~~excel
=IFERROR(
  XLOOKUP("P99",tblProducts[ProductID],tblProducts[UnitPriceVND]),
  0
)
~~~

Kết quả là **0** vì P99 không có trong danh mục. Nếu kết quả đó được dùng như đơn giá, doanh thu L006 có thể bị ghi thành 0 thay vì được báo **UNKNOWN_SKU**. Nếu tham chiếu danh mục bị xóa làm công thức thành `#REF!`, cùng một `IFERROR` cũng trả 0, che mất lỗi cấu trúc nghiêm trọng hơn.

**Rủi ro cốt lõi:** cùng một giá trị thay thế có thể gộp nhiều nguyên nhân khác nhau thành một trạng thái không thể điều tra. Giá trị 0 có thể bị đưa vào PivotTable, biểu đồ hoặc KPI như một kết quả kinh doanh bình thường.

### 4.1. IFERROR không kiểm tra logic nghiệp vụ

`IFERROR` chỉ kiểm tra **biểu thức có trả mã lỗi Excel hay không**. Nó không biết:

- Mã sản phẩm có được phê duyệt để bán không.
- Số lượng 0 có hợp lệ không.
- Đơn đã hủy có được tính doanh thu không.
- Một khách có bị nhân đôi bởi phép JOIN không.
- Một tổng doanh thu có thiếu dòng vì filter sai không.
- Một kết quả 0 là thật hay do công thức thay lỗi bằng 0.

Ví dụ `=IFERROR(2*0,0)` trả 0 mà không có lỗi Excel nào xảy ra. Nhưng nếu nghiệp vụ yêu cầu Qty phải lớn hơn 0, công thức vẫn tạo ra **một giá trị số hợp lệ về cú pháp nhưng sai quy tắc**. Vì thế cần validation riêng.

## 5. Phân biệt IFERROR và IFNA

`IFNA(value, value_if_na)` chỉ thay thế lỗi `#N/A`; những lỗi khác vẫn được hiển thị. Điều này hữu ích khi **không tìm thấy khóa** là một trạng thái đã dự kiến và cần ghi nhãn cụ thể.

| Hàm | Bắt lỗi gì? | Dùng khi nào? |
|---|---|---|
| **IFERROR** | Mọi lỗi Excel mà hàm hỗ trợ bắt | Chỉ khi mọi lỗi trong biểu thức đều có một cách xử lý thay thế đã được kiểm soát và vẫn có chẩn đoán riêng. |
| **IFNA** | Chỉ `#N/A` | Tra cứu không có khóa, nếu “không tìm thấy” là một trạng thái được phân loại. |
| **ISERROR** | Trả TRUE nếu đối số là bất kỳ lỗi nào | Tạo cột kiểm tra hoặc đánh dấu ô lỗi. |
| **ISNA** | Trả TRUE nếu đối số là `#N/A` | Phân biệt lỗi tra cứu không khớp với các lỗi khác. |
| **IF** | Rẽ nhánh theo điều kiện nghiệp vụ | Kiểm tra Qty, trạng thái đơn, mẫu số hoặc điều kiện đủ chuẩn trước khi tính. |

Ví dụ tra cứu P99 có thể viết:

~~~excel
=IF(
  [@ProductID]="",
  "MISSING_SKU",
  IFNA(
    XLOOKUP(
      [@ProductID],
      tblProducts[ProductID],
      tblProducts[ProductName],
      NA(),
      0
    ),
    "UNKNOWN_SKU"
  )
)
~~~

Kết quả P99 là `UNKNOWN_SKU`. Nếu vùng trả về hoặc tên bảng bị xóa khiến công thức phát sinh `#REF!`, `IFNA` **không** biến nó thành `UNKNOWN_SKU`; lỗi tham chiếu vẫn hiện ra để người kiểm tra sửa.

**Lưu ý:** đối số `if_not_found` của `XLOOKUP` cũng có thể trả trực tiếp một nhãn:

~~~excel
=XLOOKUP(
  [@ProductID],
  tblProducts[ProductID],
  tblProducts[ProductName],
  "UNKNOWN_SKU",
  0
)
~~~

Đây là cách gọn nếu chỉ cần thông báo không tìm thấy. Tuy nhiên, nếu báo cáo cần phân biệt **MISSING_SKU**, **UNKNOWN_SKU** và **DUPLICATE_MASTER_KEY**, hãy tạo cột trạng thái kiểm tra riêng; một nhãn từ XLOOKUP không thay thế kiểm toán khóa danh mục.

`XLOOKUP` có trong các phiên bản Excel hiện đại như Microsoft 365/Excel 2021 trở lên; nếu workbook phải chạy trên phiên bản cũ không có hàm này, dùng `INDEX`/`MATCH` với khớp chính xác và xử lý riêng `#N/A`. Dù dùng hàm nào, vẫn cần kiểm tra khóa danh mục duy nhất trước khi tính tiền.

## 6. Thiết kế cột kiểm tra thay vì che lỗi ở công thức kết quả

Một bảng kiểm soát tốt giữ riêng **dữ liệu gốc**, **kết quả tra cứu**, **trạng thái kiểm tra** và **chỉ số được phép tính**. Có thể thêm các cột vào `tblSales`:

| Cột mới | Mục đích |
|---|---|
| `ProductMatchCount` | Đếm số mã cùng khóa trong danh mục. |
| `UnitPriceVND` | Tra giá bán từ danh mục. |
| `UnitCostVND` | Tra giá vốn từ danh mục. |
| `ValidationStatus` | Phân loại dòng READY, lỗi dữ liệu hoặc trạng thái loại trừ. |
| `NetRevenueVND` | Chỉ tính doanh thu khi dòng READY. |
| `GrossMarginVND` | Chỉ tính lãi gộp khi dòng READY. |

### 6.1. Đếm khóa danh mục trước khi tra cứu

Ở cột `ProductMatchCount`:

~~~excel
=IF(
  [@ProductID]="",
  0,
  COUNTIF(tblProducts[ProductID],[@ProductID])
)
~~~

Kết quả `0` là không có mã; `1` là đúng một kết quả; lớn hơn `1` là khóa danh mục bị trùng. Không để `XLOOKUP` tự chọn kết quả đầu tiên khi khóa master không duy nhất.

### 6.2. Tra giá nhưng giữ lỗi tham chiếu có thể nhìn thấy

Ở `UnitPriceVND`:

~~~excel
=IF(
  [@ProductID]="",
  "",
  XLOOKUP(
    [@ProductID],
    tblProducts[ProductID],
    tblProducts[UnitPriceVND],
    "",
    0
  )
)
~~~

Ở `UnitCostVND`:

~~~excel
=IF(
  [@ProductID]="",
  "",
  XLOOKUP(
    [@ProductID],
    tblProducts[ProductID],
    tblProducts[UnitCostVND],
    "",
    0
  )
)
~~~

Đối với P99, giá và giá vốn trả chuỗi rỗng vì không tìm thấy; cột `ProductMatchCount` cho 0 và trạng thái sẽ chỉ ra **UNKNOWN_SKU**. Nếu tham chiếu `tblProducts[UnitPriceVND]` bị hỏng, công thức có thể trả `#REF!` thay vì một giá trị 0; **đừng bọc thêm IFERROR(...,0)** ở đây.

### 6.3. Phân loại dòng trước khi tính tiền

Ở `ValidationStatus` (Excel hỗ trợ `LET` như Microsoft 365/Excel 2021 trở lên), dùng:

~~~excel
=LET(
  sku,[@ProductID],
  skuCount,[@ProductMatchCount],
  qty,[@Qty],
  discount,[@DiscountRate],
  orderStatus,[@OrderStatus],
  IF(sku="","MISSING_SKU",
    IF(skuCount=0,"UNKNOWN_SKU",
      IF(skuCount>1,"DUPLICATE_MASTER_KEY",
        IF(NOT(ISNUMBER(qty)),"INVALID_QTY_TYPE",
          IF(qty<=0,"INVALID_QTY",
            IF(NOT(ISNUMBER(discount)),"INVALID_DISCOUNT_TYPE",
              IF(OR(discount<0,discount>=1),"INVALID_DISCOUNT",
                IF(orderStatus<>"PAID","EXCLUDED_STATUS","READY")
              )
            )
          )
        )
      )
    )
  )
)
~~~

Quy tắc của bài:

- ProductID trống → **MISSING_SKU**.
- Không có mã trong danh mục → **UNKNOWN_SKU**.
- Có từ hai mã cùng khóa trong danh mục → **DUPLICATE_MASTER_KEY**.
- Qty không phải số → **INVALID_QTY_TYPE**.
- Qty nhỏ hơn hoặc bằng 0 → **INVALID_QTY**.
- DiscountRate không phải số hoặc nằm ngoài khoảng **[0, 1)** → trạng thái giảm giá không hợp lệ.
- Đơn không có trạng thái PAID → **EXCLUDED_STATUS**.
- Chỉ khi qua tất cả kiểm tra → **READY**.

Trong dữ liệu mẫu, kết quả:

| LineID | ValidationStatus | Giải thích |
|---|---|---|
| L001–L005 | **READY** | Mã hợp lệ, giá/giá vốn tồn tại, số lượng và chiết khấu hợp lệ, đơn PAID. |
| L006 | **UNKNOWN_SKU** | P99 chưa có trong danh mục. |
| L007 | **INVALID_QTY_TYPE** | `"hai"` là text, không phải số. |
| L008 | **EXCLUDED_STATUS** | CANCELLED, không phải doanh thu PAID. |
| L009 | **INVALID_QTY** | Qty bằng 0 theo quy tắc bài học. |

Nếu dùng Excel cũ không hỗ trợ `LET`, có thể chia từng kiểm tra thành cột phụ hoặc dùng IF lồng nhau; không nên duy trì một công thức dài khó đọc mà không có bộ test. Dấu phân cách tham số trong ví dụ dùng dấu phẩy; một số thiết lập vùng Excel cần dùng dấu chấm phẩy.

## 7. Tính doanh thu và lãi gộp chỉ khi dòng READY

Ở `NetRevenueVND`:

~~~excel
=IF(
  [@ValidationStatus]<>"READY",
  "",
  [@Qty]*[@UnitPriceVND]*(1-[@DiscountRate])
)
~~~

Ở `GrossMarginVND`:

~~~excel
=IF(
  [@ValidationStatus]<>"READY",
  "",
  [@NetRevenueVND]-[@Qty]*[@UnitCostVND]
)
~~~

Các công thức này trả chuỗi rỗng cho những dòng **đã được phân loại là không đủ điều kiện**, trong khi cột `ValidationStatus` giữ nguyên lý do. Nếu một dòng READY gặp lỗi tham chiếu giá do công thức hỏng, lỗi đó vẫn có thể truyền ra kết quả để người kiểm tra nhìn thấy.

**Đừng dùng giá trị rỗng thay cho trạng thái.** Một ô rỗng trong `NetRevenueVND` chỉ có thể được hiểu khi người xem đồng thời biết dòng đó là UNKNOWN_SKU, INVALID_QTY hoặc EXCLUDED_STATUS. Trong dashboard, hiển thị số dòng theo từng trạng thái và tổng doanh thu chỉ tính READY.

### 7.1. Các tổng kiểm soát

| Kiểm soát | Công thức gợi ý | Kết quả mong đợi |
|---|---|---:|
| Tổng số dòng nguồn | `=ROWS(tblSales[LineID])` | **9** |
| Số dòng READY | `=COUNTIF(tblSales[ValidationStatus],"READY")` | **5** |
| UNKNOWN_SKU | `=COUNTIF(tblSales[ValidationStatus],"UNKNOWN_SKU")` | **1** |
| INVALID_QTY_TYPE | `=COUNTIF(tblSales[ValidationStatus],"INVALID_QTY_TYPE")` | **1** |
| INVALID_QTY | `=COUNTIF(tblSales[ValidationStatus],"INVALID_QTY")` | **1** |
| EXCLUDED_STATUS | `=COUNTIF(tblSales[ValidationStatus],"EXCLUDED_STATUS")` | **1** |
| Doanh thu READY | `=SUMIFS(tblSales[NetRevenueVND],tblSales[ValidationStatus],"READY")` | **1.075.000 VND** |
| Giá vốn READY | `=SUMIFS(tblSales[TotalCostVND],tblSales[ValidationStatus],"READY")` sau khi tạo cột TotalCostVND | **690.000 VND** |

Giá vốn cần được tính ở **mức dòng hàng** bằng `Qty × UnitCostVND`. Có thể thêm `TotalCostVND`:

~~~excel
=IF(
  [@ValidationStatus]<>"READY",
  "",
  [@Qty]*[@UnitCostVND]
)
~~~

Rồi tổng giá vốn READY:

~~~excel
=SUMIFS(
  tblSales[TotalCostVND],
  tblSales[ValidationStatus],
  "READY"
)
~~~

Kết quả **690.000 VND**; lãi gộp READY **385.000 VND**. Đối soát: **1.075.000 − 690.000 = 385.000**. Dòng tổng ở bảng kiểm soát phải có cả **số dòng bị loại/chờ xử lý**, không chỉ có một số doanh thu.

## 8. IFERROR che khuất lỗi như thế nào trong dữ liệu mẫu?

Thử thay công thức doanh thu có kiểm soát bằng một công thức đơn giản nhưng nguy hiểm:

~~~excel
=IFERROR(
  [@Qty]*XLOOKUP(
    [@ProductID],
    tblProducts[ProductID],
    tblProducts[UnitPriceVND]
  )*(1-[@DiscountRate]),
  0
)
~~~

Kết quả có thể gây ra các vấn đề:

| Dòng | Tình huống | Biểu thức không xử lý | IFERROR(...,0) | Vấn đề |
|---|---|---|---:|---|
| L006 | P99 không tồn tại | `#N/A` ở XLOOKUP | **0** | Mất dấu mã SKU chưa được duyệt. |
| L007 | Qty = `"hai"` | `#VALUE!` khi nhân | **0** | Số lượng text bị coi như một dòng có doanh thu 0. |
| L008 | Đơn CANCELLED | Phép tính vẫn ra số nếu không lọc trạng thái | **300.000** | Đây không phải lỗi Excel; IFERROR không biết đơn đã hủy. |
| L009 | Qty = 0 | Phép nhân trả 0 hợp lệ về cú pháp | **0** | Quy tắc Qty > 0 bị vi phạm nhưng không phát sinh mã lỗi. |

Chỉ riêng L008 và L009 cho thấy **IFERROR không phải bộ kiểm tra nghiệp vụ**: không có lỗi Excel nào cần bắt, nhưng dữ liệu vẫn không đủ điều kiện vào KPI. L006 và L007 cho thấy thay lỗi bằng 0 còn làm biến mất dấu vết điều tra.

### 8.1. Khi nào IFERROR có thể được dùng?

Có thể dùng `IFERROR` ở **lớp trình bày** nếu:

- Lỗi đã được phân loại ở một cột trạng thái hoặc nhật ký riêng.
- Giá trị thay thế không thể bị hiểu nhầm là một số liệu kinh doanh hợp lệ.
- Có tổng số trường hợp bị thay thế và người chịu trách nhiệm xử lý.
- Quy tắc được kiểm thử; thay thế không làm thay đổi tổng doanh thu hay mẫu số mà không có giải thích.

Ví dụ hiển thị thông báo thân thiện cho một phép tính tùy chọn:

~~~excel
=IFERROR(
  [@GrossMarginVND]/[@NetRevenueVND],
  "KHÔNG TÍNH ĐƯỢC — KIỂM TRA MẪU SỐ"
)
~~~

Nhưng **không dùng cột hiển thị này làm nguồn số học**; giữ measure/giá trị số và trạng thái kiểm tra riêng. Nếu cần tỷ lệ biên lợi nhuận, nên chủ động kiểm tra mẫu số:

~~~excel
=IF(
  [@ValidationStatus]<>"READY",
  "",
  IF(
    [@NetRevenueVND]=0,
    "ZERO_REVENUE_BASE",
    [@GrossMarginVND]/[@NetRevenueVND]
  )
)
~~~

Trường hợp doanh thu bằng 0 được thể hiện là **ZERO_REVENUE_BASE**, không phải tỷ lệ 0% hoặc một lỗi bị che. Nếu doanh nghiệp có sản phẩm miễn phí/khuyến mại với doanh thu 0 hợp lệ, KPI tỷ lệ phải có quy tắc riêng được duyệt.

## 9. IFERROR, IFNA và xử lý tra cứu có trách nhiệm

Một công thức tra cứu có thể thiết kế theo ba mức:

**Mức 1 — Không xử lý:** lỗi hiển thị trực tiếp để người lập workbook phát hiện.

~~~excel
=XLOOKUP(
  [@ProductID],
  tblProducts[ProductID],
  tblProducts[ProductName],
  ,
  0
)
~~~

Nếu P99 không có trong danh mục, Excel hiển thị `#N/A`. Cách này phù hợp khi đang phát triển và kiểm thử công thức.

**Mức 2 — Xử lý riêng trường hợp không tìm thấy:** dùng `IFNA` hoặc đối số `if_not_found` của `XLOOKUP`.

~~~excel
=IFNA(
  XLOOKUP(
    [@ProductID],
    tblProducts[ProductID],
    tblProducts[ProductName],
    NA(),
    0
  ),
  "UNKNOWN_SKU"
)
~~~

Không có SKU trả nhãn UNKNOWN_SKU; lỗi `#REF!` do vùng nguồn bị xóa vẫn phải hiện.

**Mức 3 — Có trạng thái kiểm tra trước khi tra:** kiểm tra rỗng, số lần xuất hiện trong danh mục và trạng thái nguồn, sau đó mới cho phép dòng vào measure. Đây là cách dùng trong workbook báo cáo vì có thể tổng hợp số dòng theo nguyên nhân và không đưa lỗi vào doanh thu.

Không nên dùng `IFERROR(...,"")` cho mọi phép tra cứu. Một ô trống không cho biết là **thiếu mã**, **không tìm thấy**, **công thức hỏng**, hay **không cần tra**. Nếu cần một ô hiển thị trống cho giao diện, phải có cột trạng thái hoặc nhật ký kiểm toán đi kèm.

## 10. Lỗi mẫu số 0 và lỗi phép tính khác nhau ra sao?

Một ví dụ thường gặp:

~~~excel
=IFERROR([@GrossMarginVND]/[@NetRevenueVND],0)
~~~

Nếu `NetRevenueVND` bằng 0, công thức trả 0. Nhưng 0 có thể bị hiểu là **biên lợi nhuận bằng 0%**, trong khi thực tế tỷ lệ **không xác định do không có doanh thu làm mẫu số**. Cần phân biệt:

| Trạng thái | Ý nghĩa | Cách hiển thị |
|---|---|---|
| Doanh thu > 0, lãi gộp = 0 | Biên lợi nhuận thực bằng 0% | **0,00%** |
| Doanh thu = 0, lãi gộp = 0 | Không có mẫu số để tính tỷ lệ | **N/A — ZERO_REVENUE_BASE** |
| Doanh thu < 0 do hoàn/điều chỉnh | Phụ thuộc chính sách ghi nhận | Hiển thị trạng thái và quy tắc đã duyệt; không tự ép về 0. |
| Ô doanh thu là text hoặc lỗi tham chiếu | Lỗi dữ liệu/công thức | **INVALID_REVENUE_TYPE** hoặc giữ mã lỗi để điều tra. |

`IFERROR` không phân biệt được các trường hợp này; **IF theo điều kiện nghiệp vụ** hoặc cột status mới làm được. Tương tự, số khách không có giao dịch trong kỳ nên được hiển thị “Không có khách mua” hoặc 0 theo định nghĩa, chứ không phải lỗi chia cho 0 bị biến thành số.

## 11. Quy trình kiểm toán workbook từ đầu đến cuối

Một quy trình thực tế có thể đi theo các bước:

1. **Đóng băng bản kiểm tra:** lưu một bản sao có ngày/phiên bản; ghi nguồn, thời điểm refresh và người lập. Không sửa workbook đang phát hành mà không lưu dấu.
2. **Kiểm tra cấu trúc nguồn:** tên Table, số dòng, kiểu cột, khóa duy nhất, dòng trống, vùng dữ liệu ngoài Table.
3. **Kiểm tra công thức:** tìm `IFERROR`, `IFNA`, hàm tra cứu, công thức chia, công thức mảng và tham chiếu external workbook. Ghi các trường hợp thay lỗi bằng 0 hoặc chuỗi rỗng.
4. **Phân loại trạng thái dữ liệu:** READY, UNKNOWN_SKU, INVALID_QTY_TYPE, INVALID_QTY, EXCLUDED_STATUS, MISSING_KEY hoặc nhóm cụ thể theo nghiệp vụ.
5. **Tính các tổng kiểm soát:** số dòng nguồn, số dòng READY, số dòng ngoại lệ, doanh thu/giá vốn/lãi gộp và số đơn phân biệt.
6. **Lần theo phụ thuộc:** kiểm tra công thức đầu vào, vùng danh mục, named range, query và workbook liên kết.
7. **Thử các ca biên:** không có kết quả, mẫu số 0, khóa trùng, dữ liệu text, hàng mới, tham chiếu bị đổi, refresh lỗi.
8. **Đối chiếu độc lập:** so với nguồn giao dịch, báo cáo hệ thống hoặc phép tính thứ hai không dùng cùng công thức.
9. **Ghi kết luận và người xử lý:** vấn đề nào đã sửa, vấn đề nào được chấp nhận, vấn đề nào chặn phát hành, thời hạn và chủ sở hữu.

### Bảng tổng hợp lỗi và ngoại lệ nên có

| Trạng thái | Số dòng trong mẫu | Xử lý |
|---|---:|---|
| READY | **5** | Cho phép tính doanh thu và lãi gộp. |
| UNKNOWN_SKU | **1** | Kiểm tra danh mục P99; chưa tính doanh thu. |
| INVALID_QTY_TYPE | **1** | Sửa kiểu số lượng từ nguồn, xác minh đơn vị. |
| EXCLUDED_STATUS | **1** | Giữ để truy vết nhưng loại khỏi doanh thu PAID. |
| INVALID_QTY | **1** | Xác minh Qty = 0; không tự sửa thành 1. |
| **Tổng** | **9** | 5 dòng READY + 4 dòng không READY. |

Đây là **bảng kiểm soát nghiệp vụ**, không chỉ là một bảng mã lỗi Excel. Nó cho biết có bao nhiêu dòng được phép đi vào KPI và tại sao các dòng khác chưa được dùng.

## 12. Công cụ kiểm tra công thức trong Excel

Các công cụ dưới đây giúp tìm nguyên nhân; tên và vị trí menu có thể khác giữa phiên bản Excel:

| Công cụ | Công dụng | Cách sử dụng khi kiểm toán |
|---|---|---|
| **Error Checking** | Di chuyển qua một số lỗi công thức mà Excel nhận diện | Mở Formulas → Error Checking; xem từng ô và nguyên nhân gợi ý. |
| **Trace Precedents** | Hiện ô/vùng đang cung cấp dữ liệu cho công thức | Chọn ô tổng sai → Formulas → Trace Precedents; kiểm tra nguồn và cột. |
| **Trace Dependents** | Hiện những ô phụ thuộc vào kết quả hiện tại | Xác định sửa một ô có thể ảnh hưởng KPI/biểu đồ nào. |
| **Evaluate Formula** | Tính từng bước của biểu thức | Chọn ô có công thức lồng nhiều IFERROR/lookup; xem giá trị trung gian. |
| **Show Formulas** | Hiển thị công thức thay cho kết quả | Rà vùng có công thức không nhất quán, ô bị ghi đè bằng giá trị. |
| **Go To Special → Formulas → Errors** | Chọn các ô công thức trả lỗi trong phạm vi | Tạo danh sách lỗi hiện hữu; vẫn phải tìm lỗi đã bị IFERROR che. |
| **Name Manager** | Kiểm tra named range và tham chiếu | Tìm tên vùng trỏ đến `#REF!` hoặc phạm vi cũ. |
| **Queries & Connections** | Kiểm tra query và nguồn cập nhật | Xác nhận Refresh có lỗi, số dòng và kiểu dữ liệu sau nạp. |

**Lưu ý:** Error Checking chỉ nhận diện một số vấn đề công thức; nó không biết một dòng CANCELLED có bị cộng vào doanh thu hay một P99 chưa được phê duyệt. **Không có tam giác xanh hoặc không có mã lỗi không đồng nghĩa workbook đã đúng.**

### 12.1. Tìm các công thức đang che lỗi

Không có một nút Excel duy nhất liệt kê mọi `IFERROR` trong workbook. Có thể:

- Dùng **Find** tìm chuỗi `IFERROR(` trong công thức, đặt phạm vi trong Workbook và Look in: Formulas nếu phiên bản hỗ trợ.
- Kiểm tra công thức trong cột KPI, cột tra cứu và các sheet trung gian; ưu tiên công thức thay lỗi bằng **0**, **`""`** hoặc nhãn chung.
- Dùng **Evaluate Formula** để xem biểu thức bên trong trả lỗi gì trước khi `IFERROR` thay thế.
- So sánh số dòng READY/ngoại lệ với tổng dòng nguồn; tìm chỗ một công thức đã chuyển lỗi thành số.
- Kiểm tra ô có công thức khác biệt giữa các dòng cùng cột, công thức bị ghi đè bằng giá trị và vùng tính toán bị bỏ qua.

Nếu workbook dùng công thức mảng hoặc tham chiếu động, xem cả ô neo và vùng phụ thuộc. Một ô neo bị lỗi có thể ảnh hưởng toàn bộ kết quả tràn, trong khi công thức phụ thuộc bị bọc IFERROR lại hiển thị một giá trị thay thế có vẻ hợp lệ.

## 13. Những mẫu công thức nên tránh và cách viết rõ nghĩa hơn

| Mẫu rủi ro | Điều bị che | Cách thay thế |
|---|---|---|
| `=IFERROR(XLOOKUP(...),0)` | Mã không tồn tại bị biến thành giá 0; `#REF!` cũng có thể thành 0 | Dùng `IFNA`/if_not_found với nhãn UNKNOWN_SKU và cột kiểm tra khóa. |
| `=IFERROR(Qty*Price,0)` | Text số lượng, tham chiếu lỗi hoặc giá lỗi thành 0 | Kiểm tra ISNUMBER/ValidationStatus trước khi tính. |
| `=IFERROR(Revenue/Cost,0)` | Mẫu số 0 bị hiểu là tỷ lệ 0 | Kiểm tra mẫu số và trả trạng thái ZERO_DENOMINATOR. |
| `=IFERROR(VLOOKUP(...),"")` | Không tìm thấy và lỗi vùng tra cứu đều thành rỗng | Dùng XLOOKUP/IFNA, giữ lỗi cấu trúc và trạng thái riêng. |
| `=IFERROR(SUM(range),0)` | Một lỗi trong range bị che thành tổng 0 | Kiểm tra lỗi từng dòng; không công bố tổng nếu nguồn có lỗi chưa giải thích. |
| `=IFERROR(FILTER(...),"")` | Không có kết quả và lỗi công thức/vùng tràn cùng thành rỗng | Dùng nhánh không có kết quả theo nghiệp vụ, theo dõi lỗi khác và số dòng lọc. |

**Không phải lúc nào bỏ IFERROR là đủ.** Một công thức có thể không trả mã lỗi nhưng vẫn sai nghiệp vụ. Cần kiểm tra **giá trị đầu vào, trạng thái, công thức, phạm vi và tổng đối soát** cùng nhau.

## 14. Bài tập thực hành

Dùng đúng hai bảng `tblProducts` và `tblSales` ở mục 3. Giả định quy tắc nghiệp vụ: chỉ đơn PAID, mã sản phẩm phải tồn tại duy nhất, Qty là số lớn hơn 0, DiscountRate là số trong khoảng **0% đến dưới 100%**. Mỗi dòng là một dòng hàng; không tự sửa dữ liệu nguồn.

**Yêu cầu:**

1. Phân loại chín dòng thành READY, UNKNOWN_SKU, INVALID_QTY_TYPE, EXCLUDED_STATUS và INVALID_QTY. Có dòng nào là lỗi công thức Excel ngay từ dữ liệu thô không?
2. Tính doanh thu thuần, giá vốn và lãi gộp của năm dòng READY. Đối soát công thức.
3. Giải thích kết quả của `IFERROR(XLOOKUP(P99,...),0)`. Vì sao 0 không phải kết quả đúng về nghiệp vụ?
4. Nếu thay `IFERROR` bằng `IFNA` trong công thức tra cứu, lỗi nào được xử lý và lỗi nào vẫn hiển thị?
5. Một người viết `=IFERROR(Qty*UnitPrice,0)` cho L007. Kết quả hiển thị là gì và vấn đề gốc là gì?
6. Nếu danh mục bị thêm dòng P02 thứ hai với giá bán khác, điều gì xảy ra nếu dùng XLOOKUP mà không kiểm tra số khóa?
7. Đề xuất ba chỉ số kiểm soát cần đặt cạnh KPI doanh thu để người quản lý biết mức độ đầy đủ của dữ liệu.
8. Nêu ít nhất bốn thao tác kiểm toán Excel có thể dùng để lần theo một tổng doanh thu thấp hơn kỳ vọng.

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | READY: **L001–L005 (5 dòng)**; UNKNOWN_SKU: **L006**; INVALID_QTY_TYPE: **L007**; EXCLUDED_STATUS: **L008**; INVALID_QTY: **L009**. Dữ liệu mẫu có ngoại lệ nghiệp vụ/kiểu, chưa phải tất cả đều là lỗi công thức Excel. |
| 2 | Doanh thu: **1.075.000 VND**; giá vốn: **690.000 VND**; lãi gộp: **385.000 VND**. Kiểm tra: 1.075.000 − 690.000 = 385.000. |
| 3 | XLOOKUP P99 tạo `#N/A`, IFERROR thay bằng **0**. Đây không phải giá bán 0; P99 là mã chưa có trong danh mục, cần trạng thái UNKNOWN_SKU và người xử lý. |
| 4 | `IFNA` chỉ thay `#N/A`. Lỗi `#REF!`, `#VALUE!`, `#DIV/0!` vẫn được hiển thị để điều tra. |
| 5 | Công thức có thể trả **0** vì phép nhân với text tạo `#VALUE!` rồi bị IFERROR bắt. Vấn đề là Qty chứa text `"hai"`, cần xác minh nguồn và kiểu dữ liệu. |
| 6 | XLOOKUP thông thường có thể trả **kết quả khớp đầu tiên**; dữ liệu danh mục không còn duy nhất, giá trả về tùy thứ tự. Cần chặn DUPLICATE_MASTER_KEY trước khi tính. |
| 7 | Ví dụ: **số dòng nguồn**, **số dòng READY**, **số dòng theo từng trạng thái ngoại lệ**; có thể thêm tỷ lệ READY và doanh thu chưa thể định giá. |
| 8 | Error Checking; Trace Precedents/Dependents; Evaluate Formula; Show Formulas; Go To Special → Formulas → Errors; Find `IFERROR(`; Name Manager; kiểm tra Queries & Connections. |

## 15. Nguyên tắc ghi nhớ

**IFERROR là công cụ xử lý hiển thị, không phải công cụ kiểm toán dữ liệu.** Dùng nó để thay mọi lỗi bằng 0 hoặc chuỗi rỗng có thể làm mất dấu mã không tồn tại, số nhập sai, mẫu số 0 và tham chiếu hỏng. Hãy phân biệt **lỗi Excel**, **ngoại lệ nghiệp vụ** và **kết quả hợp lệ**; dùng `IFNA` cho trường hợp `#N/A` đã được xác định, kiểm tra khóa và kiểu dữ liệu trước khi tính, giữ cột trạng thái, đối soát số dòng/tổng tiền và lần theo công thức khi kết quả bất thường. Một workbook đáng tin không phải workbook không hiện lỗi, mà là workbook **giải thích được lỗi nào đang tồn tại, lỗi nào đã được xử lý và số liệu nào đủ điều kiện đi vào quyết định kinh doanh**.
