# Sửa lỗi PivotTable tự chọn Count khi cột số tiền chứa dữ liệu dạng chữ

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích vì sao Excel PivotTable đôi khi tự chọn **Count of Amount** thay vì **Sum of Amount** và phân biệt đếm bản ghi với cộng tiền.
2. Kiểm tra cột số tiền chứa **số thật, số lưu dạng văn bản, ô trống, giá trị lỗi, ký hiệu tiền tệ hoặc dấu phân cách không đồng nhất**.
3. Chuyển các chuỗi tiền thành số theo **quy tắc định dạng nguồn** bằng công cụ Excel hoặc Power Query, giữ nguyên dữ liệu gốc và ghi cờ cho dòng chưa xác minh.
4. Cấu hình PivotTable/PivotChart dùng **Sum** sau khi dữ liệu đã chuẩn, làm mới nguồn và đọc đúng tổng theo cửa hàng, thời gian.
5. Đối soát số dòng, tổng tiền, kết quả nhóm và ngoại lệ trước khi công bố báo cáo trong **BUSINESS_INTELLIGENCE**.

## 1. Hiện tượng: kéo cột tiền vào Values nhưng nhận được Count

Nhóm BI muốn xem **tổng doanh thu thuần theo cửa hàng**. Trên PivotTable, người dùng kéo cột `AmountVND` vào vùng **Values** nhưng Excel hiển thị:

~~~text
Rows        Count of AmountVND
A           4
B           2
C           3
Grand Total 9
~~~

Các số 4, 2, 3 ở đây là **số ô có dữ liệu trong cột tiền**, không phải doanh thu VND. Nếu người dùng đặt lại định dạng tiền cho các số đếm, màn hình có thể thành “4 VND”, “2 VND”, “3 VND”, càng gây hiểu lầm.

Khi thêm một trường vào vùng **Values**, PivotTable thông thường chọn **Sum** nếu dữ liệu nguồn được nhận là số và chọn **Count** nếu cột chứa giá trị văn bản hoặc có ô trống. Hành vi cụ thể còn phụ thuộc kiểu nguồn, cache và cấu hình PivotTable. Một trường tiền có số lưu dưới dạng chữ, kể cả chỉ một phần dòng, có thể khiến Excel suy đoán phép tổng hợp **Count**.

**Lưu ý:** Excel **không khẳng định dữ liệu đã sai về nghiệp vụ** chỉ vì nó tự chọn Count. Đây là **dấu hiệu cần kiểm tra kiểu dữ liệu và định nghĩa measure**. Mặt khác, việc PivotTable hiển thị **Sum of AmountVND** cũng chưa chứng minh mọi dòng nguồn đã được cộng đầy đủ.

Trong hệ thống BI triển khai bằng **Excel, Power BI, Tableau hoặc Looker**, cùng một cột tiền có thể trở thành nguồn cho nhiều báo cáo. Vì thế cần sửa **cách dữ liệu được chuyển thành số và định nghĩa phép tổng hợp**, không chỉ đổi nhãn hay hình thức hiển thị của một PivotChart.

### Hai câu hỏi khác nhau

| Câu hỏi | Phép tổng hợp thích hợp | Ví dụ |
|---|---|---|
| “Có bao nhiêu giao dịch có giá trị tiền được ghi?” | **Count** trên cột tiền, với quy tắc ô trống rõ ràng | 9 ô không trống |
| “Có bao nhiêu dòng giao dịch?” | **Count** trên mã dòng duy nhất hoặc đếm số dòng nguồn | 10 dòng |
| “Doanh thu thuần đã xác minh là bao nhiêu?” | **Sum** trên cột số tiền **dạng số**, có phạm vi trạng thái hợp lệ | 5.900.000 VND trong ví dụ |
| “Có bao nhiêu dòng cần xác minh tiền?” | **Count** theo cờ lỗi, không gán tiền còn thiếu bằng 0 | 2 dòng |

Vì vậy, **đổi Count thành Sum là bước giao diện**, còn **chuẩn hóa cột tiền và đối soát nguồn mới là cách sửa nguyên nhân**.

## 2. Điều gì khiến cột tiền trở thành hỗn hợp kiểu dữ liệu?

Excel thường lưu số tiền hợp lệ ở dạng **number**; cách nhìn thấy dấu chấm, dấu phẩy và ký hiệu “₫” có thể chỉ là định dạng hiển thị. Nhưng dữ liệu nhập từ CSV, ERP, POS hoặc người dùng dán vào có thể là **text**, dù trông như con số.

| Giá trị nhìn thấy | Kiểu dữ liệu có thể có | Cần xác minh |
|---|---|---|
| `1.200.000` | Number được định dạng phân tách hàng nghìn | Nếu là số thật thì có thể cộng trực tiếp |
| `'800.000` | Text do người nhập thêm dấu nháy đầu hoặc nguồn CSV xuất chuỗi | Nguồn dùng dấu chấm để nhóm hàng nghìn hay làm dấu thập phân? |
| `1.500.000 ₫` | Text kèm ký hiệu tiền tệ | Đơn vị là VND, có khoảng trắng thừa hoặc NBSP không? |
| `-200.000` | Text hoặc số âm | Hoàn trả/điều chỉnh có được phép âm không? |
| `500,000` | Text có dấu phẩy | Dấu phẩy biểu thị nhóm nghìn theo chuẩn Mỹ hay phần thập phân? |
| *(ô thật sự rỗng)* | Thiếu dữ liệu | Chưa có giá trị hay nghiệp vụ quy định bằng 0? |
| `N/A` | Text báo chưa có thông tin | Phải xác minh nguồn, không tự thay bằng 0 |
| `0` | Number hoặc text `"0"` | Doanh thu 0 hợp lệ khác với thiếu dữ liệu |

**Số lưu dạng chữ** có thể nhận biết qua biểu tượng cảnh báo của Excel, kiểu căn lề mặc định hoặc thử phép tính, nhưng đây chỉ là **dấu hiệu**: căn lề bị định dạng tùy ý và biểu tượng cảnh báo không luôn xuất hiện. Cần kiểm tra bằng công thức.

### Công thức nhận diện

Giả sử cột tiền gốc ở `D2`:

~~~excel
=ISNUMBER(D2)
=ISTEXT(D2)
=LEN(TRIM(D2&""))
~~~

- `ISNUMBER` trả **TRUE** nếu ô chứa số; tiền âm hoặc 0 thật đều là số.
- `ISTEXT` trả **TRUE** nếu ô là văn bản.
- `LEN(TRIM(D2&""))` giúp nhận diện giá trị rỗng/chuỗi rỗng và khoảng trắng thông thường; dấu cách đặc biệt có thể cần làm sạch thêm.

**Không dùng `ISNUMBER` một mình để công nhận mọi số là tiền VND**. Giá trị 1.200.000 có thể có đơn vị khác, bị nhân nghìn hoặc thuộc sai kỳ. Kiểu số đúng chỉ là **một điều kiện** của kết quả BI đáng tin.

## 3. Bộ dữ liệu xuyên suốt: cột tiền trộn số và chữ

Giả sử một doanh nghiệp bán lẻ có ba cửa hàng **A, B, C**. Mỗi bản ghi là một **sự kiện doanh thu đã hạch toán** có `TxnID` duy nhất. Tất cả thuộc **tháng 11/2026**, ngày được lưu đúng kiểu ngày; số tiền nguồn gồm bán hàng và một khoản hoàn trả. Đây là **dữ liệu giả định phục vụ học tập**, không phải dữ liệu doanh nghiệp thật.

Quy ước:

- Đơn vị thống nhất sau chuyển đổi là **VND**.
- Bản ghi âm là **khoản hoàn/điều chỉnh giảm doanh thu** và được phép cộng có dấu.
- `RawAmount` giữ **nguyên trạng** giá trị nhận từ nguồn.
- `SourceFormat` là thông tin **đã được xác nhận từ hợp đồng dữ liệu của nguồn**, không phải phỏng đoán dựa trên cách một ô trông như thế nào. Trong tình huống học tập, dùng các nhãn `NUMBER`, `VI_GROUP`, `VI_CURRENCY`, `US_GROUP` để chỉ định cách đọc chuỗi.
- Với `VI_GROUP`, dấu **chấm** nhóm hàng nghìn, dấu **phẩy** là dấu thập phân. Với `US_GROUP`, quy tắc ngược lại. Chuỗi tiền minh họa không có phần lẻ.
- Hai bản ghi chưa xác minh phải giữ ở **danh sách ngoại lệ**, không coi mặc định là tiền bằng 0.

### 3.1. Nguồn giao dịch ban đầu

| TxnID | Cửa hàng | Ngày hạch toán | RawAmount (hiển thị) | Kiểu lưu | SourceFormat |
|---|---|---|---:|---|---|
| R01 | A | 01/11/2026 | 1.200.000 | **Số thật** | NUMBER |
| R02 | A | 02/11/2026 | `800.000` | **Văn bản** | VI_GROUP |
| R03 | A | 03/11/2026 | 500.000 | **Số thật** | NUMBER |
| R04 | B | 01/11/2026 | `1.500.000 ₫` | **Văn bản** | VI_CURRENCY |
| R05 | B | 02/11/2026 | 700.000 | **Số thật** | NUMBER |
| R06 | B | 02/11/2026 | *(trống)* | **Thiếu giá trị** | MISSING |
| R07 | A | 04/11/2026 | `-200.000` | **Văn bản** | VI_GROUP |
| R08 | C | 03/11/2026 | 900.000 | **Số thật** | NUMBER |
| R09 | C | 04/11/2026 | `500,000` | **Văn bản** | US_GROUP |
| R10 | C | 05/11/2026 | `N/A` | **Văn bản lỗi** | INVALID |
| **Tổng dòng** | | | | **10** | |

Ghi chú: các giá trị được đánh dấu “Văn bản” phải **thực sự có kiểu text trong ô nguồn**, không chỉ trông giống số theo định dạng hiển thị. Nếu tự tạo bảng thử trong Excel, có thể nhập văn bản với **dấu nháy đơn đầu** hoặc nạp từ tệp có cột được khai báo Text; dấu nháy đầu chỉ là thao tác nhập và không thuộc giá trị tiền.

### 3.2. PivotTable có thể hiển thị thế nào khi dùng RawAmount?

Thao tác: chọn nguồn dữ liệu → **Insert → PivotTable** → kéo `Store` vào **Rows** và `RawAmount` vào **Values**. Nếu Excel mặc định đếm các ô không trống, kết quả ví dụ là:

| Cửa hàng | Count of RawAmount | Giải thích |
|---|---:|---|
| A | **4** | R01, R02, R03, R07 đều có giá trị, kể cả số lưu kiểu text |
| B | **2** | R04, R05 có dữ liệu; R06 trống nên không được đếm |
| C | **3** | R08, R09, R10 đều không trống; `N/A` cũng là text |
| **Grand Total** | **9** | 9 ô tiền có nội dung, không phải 9 giao dịch hay 9 VND |

**Đếm toàn bộ giao dịch phải là 10**, vì `TxnID` không trống. Đây là khác biệt giữa **Count của cột tiền** và **Count của khóa bản ghi**.

Nếu người dùng chỉ đổi **Value Field Settings → Summarize Values By → Sum** trên chính cột hỗn hợp này, Excel có thể **bỏ qua giá trị tiền kiểu text**. Khi chỉ bốn ô số thật được cộng:

| Cửa hàng | Sum of RawAmount khi chưa sửa kiểu (VND) | Số tiền chưa được tính do còn dạng text |
|---|---:|---|
| A | **1.700.000** | R02 +800.000 và R07 −200.000, tổng ròng **+600.000** |
| B | **700.000** | R04 **+1.500.000** |
| C | **900.000** | R09 **+500.000** |
| **Tổng** | **3.300.000** | **+2.600.000** tiền ở các chuỗi có thể chuyển |

**Tuyệt đối không kết luận doanh thu toàn công ty là 3.300.000 VND** từ phép Sum như vậy. Đây chỉ là tổng phần được Excel nhận là số trước khi làm sạch.

## 4. Đường chẩn đoán lỗi Count thay vì Sum

~~~mermaid
flowchart TD
    A["PivotTable hiển thị Count of RawAmount"] --> B["Kiểm tra vài ô gốc bằng ISNUMBER/ISTEXT"]
    B --> C{"Có text, blank hoặc lỗi?"}
    C -->|"Có"| D["Xác nhận định dạng nguồn và lý do thiếu"]
    D --> E["Chuyển sang số có kiểm tra; gắn cờ ngoại lệ"]
    E --> F["Tạo bảng dữ liệu hợp lệ với kiểu Number"]
    C -->|"Không"| G["Kiểm tra Value Field Settings và nguồn Pivot/cache"]
    F --> H["Refresh; chọn Sum và kiểm tra lại Values"]
    G --> H
    H --> I["Đối soát tổng, số giao dịch, từng cửa hàng và ngoại lệ"]
    I --> J{"Tất cả kiểm tra đạt?"}
    J -->|"Không"| D
    J -->|"Có"| K["Công bố đúng phạm vi và trạng thái dữ liệu"]
~~~

Một thứ tự kiểm tra phù hợp:

1. **Đọc tên trong Values:** `Count of RawAmount` hay `Sum of RawAmount`? Tên tự đặt “Doanh thu” không phản ánh chắc chắn phép tính bên dưới.
2. **Kiểm tra kiểu nguồn:** dùng `ISNUMBER`/`ISTEXT` trên một số dòng, gồm giá trị âm, text có tiền tệ, dòng trống.
3. **Kiểm tra dấu phân cách:** `800.000` của nguồn Việt Nam không phải tám trăm với ba số lẻ; `500,000` của nguồn Mỹ không phải năm trăm nếu dấu phẩy là dấu nhóm nghìn.
4. **Kiểm tra nguồn dữ liệu PivotTable:** có đang trỏ đúng bảng mới làm sạch hay vẫn là vùng cũ?
5. **Kiểm tra cache:** sau khi chuyển cột nguồn thành số, phải **Refresh**; nếu vẫn còn Count thì xem lại **Value Field Settings**, trường đã kéo và việc cần bỏ rồi thêm lại trường.
6. **Đối soát:** ngay cả khi Sum hiển thị và định dạng VND đẹp, cần biết có bao nhiêu dòng bị loại, bao nhiêu tiền được xác minh.

## 5. Chuyển số tiền văn bản theo định dạng nguồn

### 5.1. Vì sao không nên tìm cách sửa chỉ bằng định dạng Number?

Vào **Home → Number Format → Number/Currency** chỉ đổi **hình thức hiển thị** của giá trị mà Excel đã nhận là số; không chắc chuyển chuỗi văn bản hiện có thành số. Tương tự, bấm biểu tượng **Increase Decimal** không làm cho `"800.000"` trở thành 800.000 VND kiểu number.

Không dùng thao tác **Find and Replace bỏ toàn bộ dấu chấm/phẩy** cho dữ liệu hỗn hợp nếu chưa biết quy tắc nguồn. Xóa dấu phẩy của `"12,50"` có thể biến mười hai phẩy năm thành một nghìn hai trăm năm mươi; xóa dấu chấm của `"1.5"` có thể biến một phẩy năm thành mười lăm.

### 5.2. Công thức NUMBERVALUE với dấu phân cách tường minh

`NUMBERVALUE(text, decimal_separator, group_separator)` dùng quy ước dấu phân cách chỉ định, giúp giảm phụ thuộc thiết lập vùng của máy. Ví dụ:

~~~excel
=NUMBERVALUE("800.000",",",".")
   → 800000

=NUMBERVALUE("-200.000",",",".")
   → -200000

=NUMBERVALUE(TRIM(SUBSTITUTE("1.500.000 ₫","₫","")),",",".")
   → 1500000

=NUMBERVALUE("500,000",".",",")
   → 500000
~~~

**Các dòng `→ ...` chỉ giải thích kết quả, không phải cú pháp nhập vào ô Excel.** Với máy dùng dấu chấm phẩy phân tách tham số, cần thay các dấu phẩy **ngăn đối số** bằng dấu chấm phẩy phù hợp. Các dấu phân cách **bên trong chuỗi dấu nháy** như `","` và `"."` vẫn giữ nguyên.

**Tách riêng quy tắc VI và US** là rất quan trọng. Nếu phân tích sai `"500,000"` theo kiểu Việt Nam, nó có thể được hiểu là 500 với phần thập phân 000 thay vì 500.000. Ngược lại, `"800.000"` theo kiểu Mỹ có thể bị hiểu là 800. Một công thức có thể trả về **số hợp lệ nhưng sai nghĩa**, nguy hiểm hơn lỗi `#VALUE!` dễ nhận thấy.

### 5.3. Giữ cột gốc và tạo cột kiểm chứng

Chuyển vùng dữ liệu thành Excel Table đặt tên `tblRawSales`, gồm:

~~~text
TxnID | Store | PostingDate | RawAmount | SourceFormat
      | AmountCandidateVND | ParseStatus
~~~

Đặt `AmountCandidateVND` là **giá trị đề xuất để kiểm tra**, chưa dùng trực tiếp làm trường tổng Pivot. Ví dụ công thức trong một dòng Table:

~~~excel
=IF([@SourceFormat]="NUMBER",
    IF(ISNUMBER([@RawAmount]),[@RawAmount],NA()),
    IF([@SourceFormat]="VI_GROUP",
        NUMBERVALUE([@RawAmount],",","."),
        IF([@SourceFormat]="VI_CURRENCY",
            NUMBERVALUE(
                TRIM(SUBSTITUTE([@RawAmount],"₫","")),
                ",","."
            ),
            IF([@SourceFormat]="US_GROUP",
                NUMBERVALUE([@RawAmount],".",","),
                NA()
            )
        )
    )
)
~~~

Với `MISSING` hoặc `INVALID`, công thức chủ động trả lỗi `#N/A`; nếu người dùng gắn sai `SourceFormat` và chuỗi không chuyển được, công thức cũng báo lỗi thay vì tự thay bằng 0. **Dùng cột này trong giai đoạn kiểm tra**, không lấy Pivot nguồn trực tiếp từ cột còn lỗi.

Tạo `ParseStatus`:

~~~excel
=IF(LEN(TRIM([@RawAmount]&""))=0,
    "SOURCE_MISSING",
    IF(ISERROR([@AmountCandidateVND]),
        "BAD_FORMAT",
        IF(ISNUMBER([@AmountCandidateVND]),
            "OK",
            "BAD_FORMAT"
        )
    )
)
~~~

Cột `ParseStatus` trả lời **dòng nào đã chuyển thành số, dòng nào chưa đủ điều kiện**. Nếu công thức kiểu tiền cho ra số nhưng **lệch đơn vị**, `ParseStatus=OK` vẫn chưa đủ: cần kiểm tra nguồn độc lập, giá trị bất thường và tổng đối soát.

**Quan trọng về Pivot:** đừng đặt `=IFERROR(...,"")` trên toàn cột tiền rồi kỳ vọng Pivot tự chọn Sum. Giá trị công thức trả về **chuỗi rỗng** có thể vẫn khiến trường mang hỗn hợp số/văn bản hoặc tác động tới kiểu tổng hợp và cache. Cách an toàn là **tách bảng đầu vào có đủ bằng chứng**, sau đó tạo **bảng sạch với cột tiền chỉ chứa giá trị số thật**; dòng chưa xác minh đi vào bảng ngoại lệ riêng.

### 5.4. Dùng công cụ Convert to Number hoặc Text to Columns khi nào?

Với **một cột thực sự đồng nhất về kiểu chuỗi**, ví dụ mọi dòng đều dùng dấu chấm nhóm nghìn và không kèm tiền tệ:

- Có thể dùng cảnh báo **Number Stored as Text → Convert to Number** nếu Excel nhận định đúng **giá trị và đơn vị**; phải kiểm tra lại các mẫu có số lớn, số âm và dấu thập phân.
- **Data → Text to Columns** có thể giúp chuyển kiểu; trong trình hướng dẫn, các tùy chọn **Advanced** về dấu thập phân/nhóm nghìn cần được đặt theo quy ước nguồn.
- **Paste Special → Multiply by 1** đôi khi ép text thành số, nhưng với chuỗi tiền hỗn hợp và locale khác nhau nó **không phải giải pháp tổng quát**, có thể biến đổi sai hoặc bỏ qua lỗi.

Trong bộ dữ liệu này có **hai chuẩn dấu phân cách**, ký hiệu tiền tệ, dòng trống và văn bản `N/A`. Không chọn một thao tác ép toàn cột rồi tin kết quả. Cần tách xử lý theo nguồn/`SourceFormat` hoặc dùng Power Query có quy tắc rõ.

## 6. Quy trình Power Query phù hợp để tạo nguồn Pivot sạch

**Power Query** thường hữu ích khi mỗi tháng lại nhận tệp mới. Bạn có thể lưu các bước chuyển kiểu, kiểm soát lỗi và làm mới dữ liệu, tránh sửa thủ công từng ô.

Một quy trình tham khảo:

1. Đưa nguồn vào Table `tblRawSales`, giữ các cột `TxnID`, `Store`, `PostingDate`, `RawAmount` và `SourceFormat`.
2. Chọn **Data → From Table/Range** để mở Power Query. **Không tự động Change Type** cột tiền theo locale máy nếu tệp có nhiều chuẩn tiền.
3. Giữ `RawAmount` gốc; thêm cột chuyển đổi có điều kiện `AmountVND` bằng quy tắc theo định dạng nguồn. Với chuỗi chỉ có một locale, có thể dùng **Change Type → Using Locale** (kiểu Decimal Number, locale phù hợp). Với nhiều locale, xử lý từng nhánh rõ ràng.
4. Thêm `ParseStatus`: `OK` khi tiền được xác nhận là số hợp lệ, `MISSING` nếu nguồn trống, `BAD_FORMAT` hoặc ngoại lệ tương ứng nếu không chuyển được.
5. Kiểm tra khóa `TxnID`, dòng trùng, ngày hạch toán, đơn vị VND, các ngoại lệ và tổng nhóm. Không dùng `Remove Errors` rồi coi các dòng bị xóa là không tồn tại.
6. Tạo **hai đầu ra**: bảng `tblValidSales` gồm những dòng `OK` có cột `AmountVND` kiểu **Number**; bảng `tblSalesExceptions` chứa những dòng còn lại, giữ `TxnID`, tiền gốc và lý do chưa xác minh.
7. **Close & Load** ra các Table/nguồn phù hợp, tạo PivotTable từ `tblValidSales`, giữ bảng ngoại lệ hoặc một KPI chất lượng dữ liệu để cảnh báo về phạm vi chưa hoàn chỉnh.
8. Lần cập nhật sau, dùng **Refresh All**, kiểm tra cả Power Query và PivotTable đã làm mới, rồi so lại control totals.

### 6.1. Ví dụ logic Power Query M

Giả sử `RawAmount` có kiểu `any` trong bước đầu, `SourceFormat` được xác nhận. Một custom column có thể trả về **record** gồm số tiền và trạng thái; sau đó **Expand Record** thành hai cột. Ví dụ M minh họa:

~~~powerquery
let
    raw = [RawAmount],
    fmt = [SourceFormat],
    s = if raw = null then "" else Text.Trim(Text.From(raw)),
    parsed = try (
        if fmt = "NUMBER" and Value.Is(raw, type number) then
            Number.From(raw)
        else if fmt = "VI_GROUP" then
            Number.FromText(s, "vi-VN")
        else if fmt = "VI_CURRENCY" then
            Number.FromText(
                Text.Trim(Text.Replace(s, "₫", "")),
                "vi-VN"
            )
        else if fmt = "US_GROUP" then
            Number.FromText(s, "en-US")
        else
            error "Unknown source format"
    ),
    result =
        if s = "" then
            [AmountVND = null, ParseStatus = "MISSING"]
        else if parsed[HasError] then
            [AmountVND = null, ParseStatus = "BAD_FORMAT"]
        else
            [AmountVND = parsed[Value], ParseStatus = "OK"]
in
    result
~~~

**Chú ý về dữ liệu thực:** đây là đoạn **Custom Column** minh họa, không phải truy vấn hoàn chỉnh có bước `Source`. Cần kiểm tra locale và phân tích cú pháp đối với phiên bản Power Query đang sử dụng, đặc biệt ký tự khoảng trắng đặc biệt hoặc cách hệ thống biểu thị các khoản âm. **Kết quả parse thành số không chứng minh nguồn đã đúng đơn vị**. Bảng đầu ra `tblValidSales` cần kiểm tra `AmountVND` có kiểu số và phép đối soát khớp.

Trong các bản ghi chưa xác minh, `AmountVND=null` là **chưa biết**, không phải tiền bằng 0. Bảng ngoại lệ phải được giữ để yêu cầu người sở hữu dữ liệu xử lý; không biến `null` thành 0 để “cho Pivot chạy”.

### 6.2. Nếu chỉ làm Excel mà không dùng Power Query

Có thể tạo **bảng trung gian** với `AmountCandidateVND` và `ParseStatus` như mục 5, rồi **lọc chỉ `OK`**, sao chép **giá trị số thật** sang một vùng/Table hợp lệ riêng theo quy trình có ghi lại lần chạy. Tuy nhiên, cách này dễ lỗi khi số dòng thay đổi, vùng Pivot không tự mở rộng hoặc người dùng quên lọc trạng thái. Phải đặt kiểm tra bảo toàn số dòng, cập nhật và chặn công bố nếu ngoại lệ chưa được xử lý theo chính sách.

Trong Excel hỗ trợ hàm mảng động, `FILTER` có thể hiển thị danh sách dòng `OK`, nhưng vùng kết quả spill không mặc nhiên là **nguồn PivotTable tự mở rộng và được làm mới đúng** trong mọi phiên bản/cấu hình. Cần xác minh cách kết nối nguồn thay vì coi sao chép công thức là đủ.

## 7. Sửa trực tiếp PivotTable sau khi chuẩn hóa dữ liệu

### 7.1. Thao tác trên PivotTable

Khi đã có bảng `tblValidSales` với `AmountVND` **chỉ gồm số thật**, thực hiện:

1. Chọn một ô trong bảng sạch → **Insert → PivotTable** (hoặc sửa **Change Data Source** của Pivot hiện có để trỏ tới đúng bảng).
2. Đặt `Store` vào **Rows**, `AmountVND` vào **Values**, `TxnID` vào Values nếu muốn xem số sự kiện.
3. Trong vùng Values, mở menu trường `AmountVND` → **Value Field Settings**.
4. Ở **Summarize Values By**, chọn **Sum**, không phải **Count**.
5. Nhấn **Number Format** trong Value Field Settings, đặt định dạng tiền **VND** với dấu phân cách phù hợp; bước định dạng chỉ hỗ trợ đọc số, **không thay đổi phép cộng**.
6. Đổi tên trường hiển thị thành **“Doanh thu thuần đã xác minh (VND)”** để người xem biết cả chỉ số lẫn phạm vi.
7. Dùng **PivotTable Analyze → Refresh** hoặc **Data → Refresh All** sau khi thay nguồn. Nếu Pivot vẫn giữ Count, kiểm tra nguồn/cột đúng là number, mở lại Value Field Settings; có thể bỏ trường Values cũ và thêm lại sau khi Refresh.
8. Đọc kết quả theo từng cửa hàng và **Grand Total**; đối chiếu với bảng kiểm soát và danh sách dòng chưa xác minh.

**Nếu đổi Sum mà Excel vẫn ra sai:** đừng chỉ lặp thao tác làm mới. Kiểm tra trường đang dùng có phải `RawAmount` cũ, bảng sạch có trả chuỗi `""`/`#N/A` hay không, liệu workbook có nhiều Pivot/cache, và tổng ở nguồn làm sạch đã khớp chưa.

### 7.2. Bảng Pivot mong đợi với dữ liệu đã xác minh

| Cửa hàng | Sum of AmountVND (VND) | Count of TxnID trong tập OK |
|---|---:|---:|
| **A** | **2.300.000** | **4** |
| **B** | **2.200.000** | **2** |
| **C** | **1.400.000** | **2** |
| **Grand Total** | **5.900.000** | **8** |

Kiểm tra trực tiếp:

~~~text
A = 1.200.000 + 800.000 + 500.000 - 200.000
  = 2.300.000 VND

B = 1.500.000 + 700.000
  = 2.200.000 VND

C = 900.000 + 500.000
  = 1.400.000 VND

Tổng đã xác minh = 2.300.000 + 2.200.000 + 1.400.000
                 = 5.900.000 VND
~~~

**Phạm vi:** đây là **tổng tiền của tám giao dịch đã xác minh**, chưa phải tổng doanh thu hoàn chỉnh của cả mười dòng nguồn. R06 thiếu tiền và R10 có `N/A`; chưa có chứng cứ để cộng hai dòng ấy vào kết quả cuối cùng. Không tự gắn nhãn **“doanh thu tháng 11 đã chốt”** nếu nguồn còn ngoại lệ ảnh hưởng chỉ số.

### 7.3. Tại sao số giao dịch cũng cần tra riêng?

Trong tập gốc có **10 mã `TxnID`**; số ô tiền không trống là **9**; số dòng đã xác minh số tiền là **8**. Cả ba số đều có ý nghĩa riêng:

| Chỉ tiêu | Giá trị | Cách tính |
|---|---:|---|
| Số giao dịch nguồn | **10** | Đếm khóa `TxnID` gốc |
| Ô RawAmount có dữ liệu | **9** | Count trên tiền gốc, bao gồm text `N/A` |
| Dòng chuyển tiền thành công | **8** | Đếm `ParseStatus=OK` |
| Ngoại lệ chưa xác minh | **2** | R06, R10 |

Nếu chỉ xem Pivot từ `tblValidSales` mà không có bảng kiểm soát toàn bộ nguồn, người dùng có thể tưởng **chỉ có tám giao dịch**, trong khi có mười sự kiện nguồn và hai dòng chưa rõ giá trị. Chính vì vậy **báo cáo tốt cần hiển thị cả KPI chất lượng dữ liệu**, không che các dòng chưa khớp.

## 8. Kiểm tra PivotChart và bộ lọc sau khi sửa

PivotChart dùng các giá trị tổng hợp do PivotTable cung cấp. Nếu PivotTable đang ở **Count**, PivotChart cũng đang thể hiện **số dòng**, dù biểu đồ có nhãn “Doanh thu”.

Sau khi sửa:

1. Chọn PivotTable hợp lệ → **PivotTable Analyze → PivotChart**.
2. Chọn **biểu đồ cột/thanh** khi muốn so doanh thu A/B/C. Trục giá trị cần có đơn vị **VND**, không dùng ký hiệu % hoặc “số giao dịch”.
3. Tiêu đề rõ: **“Doanh thu thuần đã xác minh theo cửa hàng — tháng 11/2026”**.
4. Với dòng hoàn tiền âm R07, phải giữ dấu âm trong phép cộng, không chuyển thành giá trị tuyệt đối. Nếu muốn trực quan hóa hoàn trả, tạo measure riêng có định nghĩa và chú giải.
5. Nếu thêm bộ lọc `PostingDate`, `Store` hoặc slicer, kiểm tra Pivot và chart vẫn dùng **Sum of AmountVND**, không thay thành Count hoặc đếm trên cột khác.
6. Khi người dùng lọc **A**, kết quả phải là **2.300.000 VND, 4 dòng đã xác minh**. Khi lọc **B**, kết quả phải là **2.200.000 VND, 2 dòng đã xác minh**; đồng thời bảng ngoại lệ phải cho biết B còn R06 chưa có tiền.
7. Kiểm tra **Grand Total** trước/sau lọc và việc làm mới. Số tổng của chart có thể phụ thuộc cài đặt hiển thị Grand Total nhưng không được suy diễn bằng cách cộng một trường Count thành Sum.

**Không chỉ dựa vào màu biểu đồ để kết luận đạt mục tiêu.** Nếu muốn so với kế hoạch, cần dữ liệu mục tiêu độc lập cùng kỳ/cửa hàng và measure phần trăm đạt kế hoạch được tính trên **tổng tiền đúng**.

## 9. Đối soát để biết đã sửa đúng nguyên nhân

Một công việc BI cần chứng minh dữ liệu được giữ đúng từ nguồn qua làm sạch đến Pivot:

| Phép kiểm soát | Dữ liệu gốc | Sau chuyển đổi | Cách diễn giải |
|---|---:|---:|---|
| Tổng số dòng nguồn | **10** | **10** khi tính cả bảng ngoại lệ | Không xóa/nhân dòng âm thầm |
| Số ô tiền gốc không trống | **9** | Không dùng làm mẫu số tiền | Text `N/A` không phải giá trị doanh thu |
| Dòng số thật ngay từ nguồn | **4** | **4** giá trị được giữ nguyên | Không chuyển lại làm đổi đơn vị |
| Dòng text chuyển hợp lệ | **4** | **4** giá trị số mới | R02, R04, R07, R09 |
| Dòng chưa xác minh | **2** | **2** dòng ngoại lệ | R06 thiếu, R10 `N/A` |
| Tổng tiền ở bốn ô số thật | **3.300.000** | **3.300.000** | Mốc kiểm tra phần số nguồn |
| Tiền ròng từ bốn chuỗi hợp lệ | Chưa cộng được đúng bằng Sum thô | **+2.600.000** | R02 +800k; R04 +1.5m; R07 −200k; R09 +500k |
| Tổng tiền đã xác minh | Không thể tin Sum thô = 3.3m | **5.900.000** | Chỉ trên 8 dòng OK |
| Ngoại lệ chưa biết tiền | **2 dòng** | **2 dòng** | Không thể kết luận tổng cả 10 dòng |

**Hai tổng kiểm soát phải được lấy từ những phép tính có ý nghĩa độc lập** khi có thể: tổng theo dữ liệu nguồn đã xác minh, chi tiết chứng từ và tổng sau làm sạch. Nếu chỉ đọc cùng một cột lỗi qua hai Pivot, việc hai tổng khớp chưa chứng minh được nghiệp vụ đúng.

### 9.1. Kiểm tra từng nhóm và từng trạng thái

Đảm bảo:

~~~text
10 dòng nguồn = 8 OK + 1 MISSING + 1 BAD_FORMAT.

8 OK = 4 dòng nguồn vốn là Number
     + 4 dòng tiền văn bản đã được chuyển hợp lệ.

5.900.000 VND = 3.300.000 VND số thật
              + 2.600.000 VND tiền text chuyển được.

5.900.000 VND = 2.300.000 A + 2.200.000 B + 1.400.000 C.
~~~

Để phát hiện lỗi **gấp 1.000 lần** hoặc đảo dấu, hãy đối chiếu các dòng mẫu độc lập, đặc biệt R02, R04, R07 và R09. Ví dụ R04 phải là **1.500.000 VND**, không phải **1.500 VND**; R07 phải là **−200.000 VND**, không phải +200.000 VND.

### 9.2. Trường hợp tính ra tổng khớp nhưng vẫn chưa an toàn

Hai lỗi chuyển tiền có thể **bù trừ ở tổng**. Giả sử R02 bị chuyển thiếu **100.000 VND**, còn R04 bị chuyển thừa **100.000 VND**: tổng 5.900.000 VND vẫn khớp, nhưng doanh thu A giảm sai 100.000 và B tăng sai 100.000. Vì vậy cần:

- So **theo từng `TxnID`** với giá trị nguồn/chứng từ có thẩm quyền.
- Đối soát **theo cửa hàng, kỳ, loại sự kiện**, không chỉ Grand Total.
- Kiểm tra tổng **trị tuyệt đối chênh lệch** và số dòng sai để tìm lỗi bù trừ.
- Lấy **mẫu thủ công theo rủi ro** (số tiền lớn, tiền âm, hai chuẩn locale, chuỗi tiền tệ), và bổ sung mẫu từ những dòng trông bình thường.

### 9.3. Mẫu bảng ngoại lệ không được giấu

| TxnID | Cửa hàng | RawAmount | ParseStatus | Hướng xử lý |
|---|---|---|---|---|
| R06 | B | *(trống)* | MISSING | Xác minh chứng từ/hệ thống nguồn; không tự gán tiền 0 |
| R10 | C | `N/A` | BAD_FORMAT | Xác minh nghĩa mã trạng thái và giá trị nghiệp vụ trước khi tính |

Việc nguồn trống có thể là **không phát sinh tiền**, **chưa ghi nhận** hoặc **lỗi đồng bộ**. Chỉ chủ sở hữu nguồn/quy tắc nghiệp vụ mới xác nhận được. Một trường `AmountVND=null` trong staging chưa đủ để phân biệt các trường hợp ấy.

**Không công bố dashboard tổng doanh thu như số đã chốt** khi hai ngoại lệ chưa được giải quyết nếu quy trình yêu cầu toàn bộ giao dịch đủ điều kiện phải có tiền. Có thể xuất báo cáo tạm tính với nhãn rõ **“Tổng đã xác minh: 5.900.000 VND; còn 2 dòng chưa xác minh”**, theo chính sách phê duyệt.

## 10. Tổ chức dữ liệu cho các lần làm mới định kỳ

Để lỗi Count không quay lại mỗi khi nhận tệp mới:

1. **Chuẩn hóa đầu vào theo hợp đồng dữ liệu:** tiền đã được nạp thành number, đơn vị VND, quy tắc dấu âm và dấu phân cách từ hệ thống nguồn được định nghĩa.
2. **Giữ raw và cleaned tách biệt:** không xóa dấu vết văn bản ban đầu; đầu ra Pivot là cột số có kiểu và dòng hợp lệ.
3. **Tự động hóa bước parse:** lưu các bước Power Query hoặc quy trình Excel được kiểm soát thay vì nhấp từng ô.
4. **Quản lý ngoại lệ:** có mã giao dịch, lý do, người/nhóm xử lý và trạng thái xác minh; không gộp lỗi vào “doanh thu khác”.
5. **Dùng Excel Tables hoặc nguồn dữ liệu có khả năng mở rộng:** Pivot phải nhận thêm dòng khi làm mới; kiểm tra Change Data Source sau thay đổi.
6. **Đồng bộ bước làm mới:** cập nhật nguồn → chạy bước chuyển đổi → nạp bảng hợp lệ/ngoại lệ → Refresh PivotTable/PivotChart → đối soát → công bố.
7. **Đặt kiểm tra số liệu bắt buộc:** count khóa dòng, số dòng OK/lỗi, tổng theo cửa hàng, tổng tiền, kỳ và quyền chia sẻ.
8. **Ghi mốc dữ liệu:** ngày hạch toán, data cutoff, lần làm mới thành công và phiên bản quy tắc parse phải rõ; báo cáo cũ không bị coi là số mới nhất.

### Các lỗi thao tác PivotTable thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| `Count of Amount` | Text hoặc ô trống trong cột nguồn | Kiểm tra kiểu, chuẩn hóa, chọn Sum sau Refresh |
| `Sum of Amount` nhưng tổng quá thấp | Excel bỏ qua text hoặc đã lọc bỏ ngoại lệ | So theo dòng và số tiền nguồn, kiểm tra bảng sạch |
| Pivot vẫn hiện Count sau khi sửa dữ liệu | Cache/nguồn cũ hoặc cài đặt Values vẫn là Count | Refresh, xác minh nguồn, mở Value Field Settings và thêm lại trường |
| Grand Total khác tổng cửa hàng | Lọc, nhóm chồng lặp, nguồn khác nhau, field tính không cộng được | Kiểm tra phạm vi, cấp hạt và phép tổng hợp |
| `#VALUE!` hoặc lỗi sau parse | Sai locale, text tiền tệ, ký tự lạ, công thức lỗi | Gắn cờ lỗi, xác nhận nguồn và chuyển lại đúng quy tắc |
| Tất cả các dòng có tiền 0 | `IFERROR(...,0)` che lỗi hoặc dữ liệu chưa nạp | Phân biệt MISSING/BAD_FORMAT/0 thật; chặn báo cáo nếu cần |
| PivotChart hiện số giao dịch thay vì tiền | Values trỏ Count thay vì Sum | Kiểm tra trường, tiêu đề, đơn vị và Values |
| Kết quả sai khi chọn tháng | Ngày lưu text, số dòng trùng, bộ lọc không áp dụng | Chuẩn hóa ngày, kiểm tra khóa và phạm vi slicer |
| Tổng thay đổi sau Refresh | Dữ liệu mới, sửa ngoại lệ, thay phiên bản nguồn hoặc chuyển sai | Đối soát theo kỳ và ghi lịch sử chốt số |

## 11. Liên hệ các công cụ BI khác

| Công cụ | Tương ứng với bài học | Điều cần kiểm tra |
|---|---|---|
| **Excel PivotTable / PivotChart** | Sum/Count trong Value Field Settings; Excel Table; Power Query | Kiểu cột tiền, phép tổng hợp, nguồn/cache, ngoại lệ |
| **Power BI** | Power Query định kiểu number; DAX measure `SUM`/`COUNT`; visual theo filter context | Mối quan hệ, số liệu text bị bỏ qua, lịch refresh, đơn vị |
| **Tableau** | Field data type, aggregation Sum/Count, worksheet/dashboard | Trường tiền là number hay string, tổng có đúng mức hạt, lọc các trang |
| **Looker** | Dimension/measure có kiểu dữ liệu rõ, `sum`/`count` ở lớp ngữ nghĩa | SQL nguồn, kiểu trường, join fanout, quy tắc NULL và quyền |

**Không suy rằng đổi tên field thành “Doanh thu” làm nó trở thành phép Sum.** Trong mọi công cụ, cần kiểm tra **kiểu dữ liệu → định nghĩa phép tổng hợp → bộ lọc → đối soát**. Các tính năng và tên menu có thể khác theo phiên bản ứng dụng.

## 12. Bài thực hành: Count xuất hiện trong Pivot dù dữ liệu là tiền

Một bảng giao dịch **giả định khác** có tám dòng ở hai vùng **Bắc (N)** và **Nam (S)**. Đây là bài tập độc lập, **không cộng** với bộ dữ liệu ở mục 3. Ngày hạch toán đều thuộc một kỳ đã thống nhất; một dòng là một sự kiện, tiền tính bằng VND.

| TxnID | Vùng | RawAmount (hiển thị) | Kiểu gốc | SourceFormat |
|---|---|---|---|---|
| X01 | N | 1.000.000 | **Số thật** | NUMBER |
| X02 | N | `300.000` | Text | VI_GROUP |
| X03 | N | `-100.000` | Text, hoàn trả | VI_GROUP |
| X04 | S | 700.000 | **Số thật** | NUMBER |
| X05 | S | `1.200.000 ₫` | Text | VI_CURRENCY |
| X06 | S | *(trống)* | Thiếu dữ liệu | MISSING |
| X07 | S | `250,000` | Text | US_GROUP |
| X08 | N | `N/A` | Text không hợp lệ | INVALID |

### Yêu cầu

1. Giải thích tại sao Pivot có thể tự chọn **Count** nếu kéo `RawAmount` vào Values. Tính **Count of RawAmount** theo vùng và tổng toàn bộ; so với **số dòng giao dịch**.
2. Giả sử ép **Sum** trên cột gốc và Excel chỉ cộng các ô số thật. Tính tổng theo vùng, tổng chung và chỉ ra vì sao kết quả chưa đúng.
3. Chuyển các chuỗi theo `SourceFormat`, giữ dấu âm và ký hiệu tiền đúng quy tắc. Tính số dòng **OK**, **MISSING**, **BAD_FORMAT**.
4. Tính **Sum of AmountVND** của các dòng đã xác minh theo vùng N, S và toàn bộ. Giải thích vì sao không được gọi đó là tổng doanh thu cuối cùng khi X06/X08 còn chưa xác minh.
5. Tính tổng tiền bổ sung từ các chuỗi chuyển được so với phép Sum chỉ trên các số thật. Đề xuất ít nhất **ba phép đối soát** và hai giao dịch nên ưu tiên chọn để kiểm tra thủ công.
6. Viết các bước để tạo PivotTable/PivotChart đúng, kèm cách phát hiện lỗi nếu sau Refresh vẫn hiển thị `Count of RawAmount`.
7. Nếu một người dùng thay `N/A` bằng số 0 để báo cáo “không có lỗi”, cách làm này vi phạm quy tắc nào và cần xử lý ra sao?

### Gợi ý tự đối chiếu

- Có **8 giao dịch**. `Count of RawAmount` khi đếm ô không trống: vùng **N = 4** (X01/X02/X03/X08), vùng **S = 3** (X04/X05/X07), tổng **7**; X06 trống nên không được đếm. `N/A` là text không trống nên được tính vào Count.
- `Sum` trên hai số thật: vùng **N = 1.000.000**, vùng **S = 700.000**, tổng **1.700.000 VND**. Đây là **tổng thiếu** vì chưa cộng các chuỗi tiền chuyển được.
- **6 dòng OK**, gồm X01, X02, X03, X04, X05, X07; **1 MISSING** (X06), **1 BAD_FORMAT** (X08).
- Vùng N = `1.000.000 + 300.000 − 100.000 = 1.200.000 VND`; vùng S = `700.000 + 1.200.000 + 250.000 = 2.150.000 VND`; tổng **3.350.000 VND** từ **6 dòng đã xác minh**. X06/X08 chưa rõ giá trị nên chưa thể kết luận tổng cả tám dòng.
- Các chuỗi chuyển được đóng góp ròng `300.000 − 100.000 + 1.200.000 + 250.000 = +1.650.000 VND`; **1.700.000 + 1.650.000 = 3.350.000 VND**. Kiểm tra số dòng 8 = 6+1+1, nhóm N+S bằng tổng, số âm X03, chuỗi US X07 và giá trị nguồn độc lập. Mẫu thủ công nên ưu tiên X05 (kèm tiền tệ), X07 (locale Mỹ) hoặc X03 (tiền âm), ngoài các ngoại lệ X06/X08 phải xử lý toàn bộ.
- Tạo bảng sạch chứa **chỉ cột tiền số thật** cho dòng OK, giữ ngoại lệ riêng; **Insert → PivotTable**, Rows = vùng, Values = AmountVND, **Value Field Settings → Sum**, định dạng VND, Refresh; chart hiển thị tiền, không phải số dòng. Nếu vẫn thấy Count, kiểm tra nguồn còn trỏ `RawAmount` hoặc cache chưa cập nhật rồi cấu hình lại.
- `N/A` biểu thị **chưa có dữ liệu hợp lệ**, không phải tiền 0; thay 0 sẽ che sai lệch, có thể làm tổng ròng thấp giả. Cần giữ dòng ngoại lệ, đối chiếu chứng từ, chỉ ghi 0 khi có xác nhận nghiệp vụ và lưu vết điều chỉnh.

## Ghi nhớ

**PivotTable tự chọn Count thay vì Sum thường là triệu chứng cột số tiền chưa được Excel nhận hoàn toàn là dữ liệu số, không phải vấn đề chỉ ở định dạng biểu đồ.** Hãy kiểm tra kiểu ô và quy tắc dấu phân cách, chuyển dữ liệu thành số theo nguồn có kiểm chứng, tách các ngoại lệ chưa xác minh, tạo Pivot trên bảng hợp lệ và chọn **Sum** trong Value Field Settings. Sau khi Refresh, đối soát **số dòng, tổng tiền, nhóm và giao dịch mẫu**; luôn phân biệt tiền đã xác minh với tổng còn thiếu. Chỉ khi định nghĩa chỉ số và phạm vi dữ liệu nhất quán, PivotTable và PivotChart mới cung cấp bằng chứng đáng tin cho quyết định kinh doanh.
