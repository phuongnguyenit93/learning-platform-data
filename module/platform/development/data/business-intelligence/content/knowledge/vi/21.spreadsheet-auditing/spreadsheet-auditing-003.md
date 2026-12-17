# Dùng Evaluate Formula để tìm bước đầu tiên cho kết quả ngoài dự kiến

## 1. Kiểm toán công thức là tìm nguyên nhân, không phải sửa cho ra số đẹp

Trong một hệ thống **Business Intelligence (BI)**, Excel có thể là nơi lập báo cáo quản trị, đối chiếu Actual với Plan, kiểm tra số liệu trước khi đưa lên Power BI hoặc cung cấp một mô hình tính toán cho đội kinh doanh. Một ô KPI có thể chứa công thức lồng nhiều `IF`, `SUMIFS`, `INDEX`, `MATCH`, `IFERROR` và tham chiếu tới các sheet khác. Khi kết quả sai, việc nhìn một lần vào công thức dài thường không đủ để biết **phần nào sai trước**.

Ví dụ, một bảng theo dõi kênh WEB báo doanh thu vượt kế hoạch **13,57%**, trong khi sổ kiểm soát đầy đủ chỉ ra mức vượt đúng **2,86%**. Người sửa công thức có thể vội điều chỉnh kết quả bằng cách trừ một khoản tiền cố định, nhưng cách đó sẽ sai ngay khi chuyển sang tháng tiếp theo. Điều cần làm là xác định **phép tính trung gian đầu tiên không còn khớp với kỳ vọng đã kiểm chứng**, sau đó tìm về **điều kiện lọc, dữ liệu nguồn, khóa hoặc công thức** tạo ra nó.

Tính năng **Evaluate Formula** trong Excel cho phép xem quá trình tính một công thức theo từng bước. Excel sẽ lần lượt hiển thị những tham chiếu, hàm và biểu thức trung gian đang được đánh giá. Người phân tích có thể so sánh chúng với **giá trị kỳ vọng độc lập**, thay vì chỉ đối chiếu con số cuối cùng.

Đây là bài thuộc chương **Kiểm toán bảng tính** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, mô hình dữ liệu, bảng tính và bảng điều khiển; kiểm tra số liệu và tổ chức cập nhật báo cáo bằng **Excel, Power BI, Tableau hoặc Looker**.

Kết thúc bài, người học có thể:

1. Mở và điều khiển Evaluate Formula, hiểu ý nghĩa của `Evaluate`, `Step In`, `Step Out` và `Restart`.
2. Lập bảng **kỳ vọng – giá trị thực tế – điểm lệch đầu tiên** khi phân tích công thức lồng nhau.
3. Phân biệt **lỗi logic công thức**, **lỗi dữ liệu**, **lỗi bộ lọc/ngữ cảnh**, **lỗi tham chiếu** và **lỗi cập nhật**.
4. Điều tra các ca `IFERROR` che lỗi, `MATCH` tra gần đúng, `SUMIFS` sai điều kiện, số lưu dạng Text và mẫu số bằng 0.
5. Kết hợp Evaluate Formula với **Trace Precedents, Watch Window, Show Formulas, Error Checking** và dữ liệu kiểm soát độc lập.
6. Ghi bằng chứng trước–sau và kiểm thử hồi quy để không sửa một ô rồi làm hỏng kỳ hoặc nhóm khác.
7. Giải một tình huống BI có refund, bản gửi trùng, PivotTable và đối soát kế hoạch.

## 2. “Bước đầu tiên sai” thực sự có nghĩa gì?

Với một công thức phức tạp, giá trị cuối là kết quả của **nhiều phép biến đổi và điều kiện**:

```text
Nguồn dữ liệu → tham chiếu ô/vùng → phép lọc/tra cứu
             → tổng/phép toán trung gian → điều kiện
             → công thức KPI cuối → định dạng hiển thị
```

**Bước đầu tiên cho kết quả ngoài dự kiến** là bước sớm nhất **trong luồng phụ thuộc và kiểm tra đang thực hiện** mà giá trị Excel trả về khác với giá trị đã xác định theo **định nghĩa KPI và dữ liệu đối chứng**. Đây không có nghĩa là “hàm nằm ngoài cùng bên trái trên thanh công thức” hoặc “dòng đầu tiên có số âm”.

Ví dụ:

```excel
=IFERROR((Actual-Plan)/Plan,0)
```

Nếu `Actual=1.410.000` và `Plan=1.450.000`, kết quả đúng là:

```text
Actual - Plan = -40.000
-40.000 / 1.450.000 ≈ -0,027586
Hiển thị Percentage ≈ -2,76%
```

Nếu Evaluate Formula cho thấy `Plan=0` trong khi hợp đồng kế hoạch nói `Plan=1.450.000`, **điểm lệch cần điều tra là giá trị Plan trả về 0**, không phải kết quả cuối cùng do `IFERROR` đổi thành 0%. Cần tìm nguyên nhân tại **nguồn Plan hoặc phép tra kế hoạch**.

Lưu ý: Excel quyết định **thứ tự đánh giá** các biểu thức theo công thức và cơ chế tính của nó. Không nên suy đoán mọi hàm đều được tính tuần tự từ trái sang phải, và không nên coi mọi biểu thức trong một nhánh `IF` không được chọn đều phải có giá trị. Với mỗi bước quan sát được, so **đúng ý nghĩa và đúng phạm vi**.

### 2.1. Hai cấp độ sai khác cần tách biệt

| Cấp độ | Ví dụ | Cách kiểm tra |
|---|---|---|
| **Tính toán nội bộ của Excel** | Công thức chọn sai vùng, `MATCH` thiếu tham số khớp chính xác, mẫu số là 0 | Evaluate Formula, tham chiếu, công thức phụ |
| **Định nghĩa và dữ liệu kinh doanh** | Chỉ tổng SALE mà bỏ refund; Plan bị lặp theo từng dòng giao dịch; thiếu batch cửa hàng | Hợp đồng KPI, grain, số liệu nguồn, bảng ngoại lệ, đối soát độc lập |

**Evaluate Formula rất mạnh ở cấp thứ nhất nhưng không thể tự biết cấp thứ hai.** Excel có thể tính hoàn toàn chính xác một công thức **sai nghiệp vụ**. Người kiểm toán phải chủ động lập **giá trị kỳ vọng** từ nguồn và định nghĩa đã duyệt.

## 3. Chuẩn bị môi trường trước khi bấm Evaluate Formula

Để một phiên kiểm toán có thể tái hiện, cần ghi lại:

- **Workbook, worksheet và địa chỉ ô** có kết quả đáng ngờ, ví dụ `BaoCao!G8`.
- **Công thức gốc** và kiểu dữ liệu trong các ô tham chiếu; không chỉ ghi giá trị đã hiển thị.
- **Kỳ, múi giờ, kênh, cửa hàng, đơn vị tiền và phiên kế hoạch** đang dùng.
- **Bộ lọc, slicer, Pivot cache, phiên dữ liệu và thời điểm refresh** nếu ô phụ thuộc PivotTable/Power Query.
- **Nguồn đối chứng** cùng kỳ và phạm vi; kết quả kỳ vọng từ một cách tính có thể giải thích.
- **Chế độ tính toán Excel** (Automatic/Manual) và có liên kết tới workbook ngoài không.

**Đừng sửa công thức trước khi ghi lại tình trạng lỗi.** Hãy lưu một bản kiểm toán hoặc ghi lại công thức và số trước sửa. Với workbook chứa dữ liệu nhạy cảm, tuân thủ quyền sao chép/xuất dữ liệu và giới hạn cột cần chia sẻ.

### 3.1. Kiểm tra hình dạng và kiểu của dữ liệu

Trước khi phân tích sâu, xác nhận những cột đáng lẽ là **số tiền** đang lưu dạng Number, **ngày** là Date thật, **mã đơn/mã cửa hàng** là Text khi cần giữ số 0 đầu. Một công thức có thể không báo lỗi dù `SUM` bỏ qua chuỗi số trong vùng tham chiếu.

Các kiểm tra nhanh:

```excel
=ISNUMBER(D2)
=ISTEXT(D2)
=LEN(B2)
=COUNT(D2:D100)
=COUNTA(D2:D100)
```

`COUNT` đếm các giá trị Number thực, trong khi `COUNTA` đếm nhiều loại nội dung, kể cả chuỗi số. Không dùng chênh `COUNTA−COUNT` làm số dòng lỗi một cách máy móc nếu vùng còn có công thức trả chuỗi rỗng, tiêu đề hoặc trạng thái không phải số.

## 4. Mở Evaluate Formula trong Excel

Trên **Excel desktop có hỗ trợ tính năng**, thường theo đường dẫn:

1. Mở workbook và chọn **ô chứa công thức cần kiểm tra**. Không chọn một ô chỉ lưu giá trị tĩnh.
2. Chọn tab **Formulas**.
3. Trong nhóm **Formula Auditing**, chọn **Evaluate Formula**.
4. Hộp thoại xuất hiện với công thức và một phần **được gạch chân** — đó là biểu thức/tham chiếu Excel sẽ đánh giá tiếp theo.
5. Bấm **Evaluate** từng lần để xem phần được gạch chân được thay bằng giá trị trung gian.
6. Khi có thể, dùng **Step In** để xem công thức trong ô tham chiếu, sau đó **Step Out** để trở về công thức đang kiểm tra.
7. **Restart** để đánh giá lại chuỗi bước; **Close** để đóng hộp thoại.

Tên nút hoặc tính khả dụng có thể khác theo phiên bản, hệ điều hành, ngôn ngữ giao diện, loại kết nối và loại công thức. Trên **Excel for the web hoặc một số môi trường không hỗ trợ hộp thoại này**, cần chuyển sang bản Excel desktop phù hợp hoặc dùng **cột tính trung gian có kiểm soát**.

### 4.1. Ý nghĩa các nút trong quá trình kiểm toán

| Nút | Hành động | Khi nào hữu ích? |
|---|---|---|
| **Evaluate** | Tính phần biểu thức đang được gạch chân rồi hiển thị kết quả | Lần theo thứ tự biến đổi, ghi số trung gian |
| **Step In** | Đi sâu vào ô tham chiếu chứa công thức, **nếu tham chiếu đó hỗ trợ** | Muốn biết một ô tổng phụ tính thế nào |
| **Step Out** | Trở ra biểu thức gọi sau khi xem ô tham chiếu | Tiếp tục kiểm tra KPI chính |
| **Restart** | Bắt đầu lại trình tự đánh giá | Kiểm lại một bước hoặc chụp bằng chứng |
| **Close** | Đóng hộp thoại | Kết thúc một vòng, ghi nhận kết luận |

Không phải tham chiếu nào cũng có thể **Step In**: liên kết ngoài, một số cấu trúc công thức, hoặc lần xuất hiện lặp lại của một tham chiếu có thể bị giới hạn. Nếu nút không khả dụng, hãy mở trực tiếp ô nguồn và kiểm tra bằng cách khác; đó **không tự là lỗi dữ liệu**.

### 4.2. Evaluate Formula không tự sửa công thức

Bấm `Evaluate` chỉ giúp **quan sát phép tính**. Nếu phát hiện sai, bạn vẫn cần sửa công thức tại ô nguồn hoặc sửa dữ liệu/logic upstream theo quy trình thay đổi được duyệt. Đừng cho rằng bước đánh giá cho giá trị đúng là PivotTable hoặc dashboard đã được cập nhật.

## 5. Thực hành nhanh: một công thức nhỏ có kết quả dễ gây hiểu sai

Giả sử trong worksheet `KPI`:

| Ô | Giá trị lưu | Ý nghĩa |
|---|---:|---|
| B2 | **750** | Actual (triệu VND) |
| C2 | **0** | Plan do phép tra kế hoạch trả sai; **không phải Plan được duyệt** |
| D2 | `=IFERROR((B2-C2)/C2,0)` | Tỷ lệ chênh kế hoạch |

Người quản lý nhìn D2 được định dạng phần trăm là **0,00%** và tưởng doanh thu vừa đúng kế hoạch.

Một vòng Evaluate Formula có các giá trị trung gian tương đương:

| Biểu thức đang xét | Giá trị Excel có thể cho thấy | Đánh giá của kiểm toán viên |
|---|---|---|
| `B2` | 750 | Hợp với Actual đã kiểm chứng |
| `C2` | **0** | **Sai từ bước tra Plan** nếu kế hoạch được duyệt không bằng 0 |
| `750-0` | 750 | Phép trừ đúng theo ô nhưng sai về ngữ nghĩa |
| `750/0` | `#DIV/0!` | Mẫu số không hợp lệ |
| `IFERROR(#DIV/0!,0)` | **0** | Cơ chế che lỗi, không chứng minh đạt kế hoạch |

**Điểm lệch đầu tiên cần điều tra là ô C2 trả 0 thay vì giá trị Plan được duyệt.** Đừng sửa D2 thành một số phần trăm tự nhập. Đọc công thức C2, truy nguồn Plan, kiểm kiểu ngày/kênh và phiên kế hoạch; sau khi xác minh Plan thật, tính lại tỷ lệ.

Nếu Plan thực sự bằng 0 theo chính sách, tỷ lệ `(Actual-Plan)/Plan` **không xác định**; cách hiển thị thích hợp thường là **N/A hoặc “Không có Plan”**, không tự 0%.

## 6. Ví dụ 1: INDEX/MATCH trả đơn giá của sai sản phẩm

Đây là một lỗi điển hình mà Evaluate Formula có thể **định vị ngay ở bước tra cứu**.

### 6.1. Dữ liệu danh mục

Sheet `Price` có mã SKU **Text sáu chữ số**, sắp tăng dần; cột D là đơn giá tham chiếu VND:

| Dòng | `Price!A`: sku_code | `Price!D`: reference_price_vnd |
|---:|---|---:|
| 2 | `000101` | 120.000 |
| 3 | `000102` | 80.000 |
| 4 | `000104` | 90.000 |
| 5 | `000105` | 65.000 |

Trên sheet `Check`:

| Ô | Giá trị |
|---|---|
| B2 | SKU Text `000103` |
| C2 | Quantity Number **2** |
| D2 | Discount Number **20.000 VND** |

**Không có SKU `000103` trong danh mục**. Theo quy trình BI, dòng này phải ở trạng thái **UNMAPPED** cho đến khi có nguồn master hợp lệ.

### 6.2. Công thức đang dùng và kết quả bất thường

```excel
=IFERROR(
    C2*INDEX(
        Price!$D$2:$D$5,
        MATCH(B2,Price!$A$2:$A$5)
    )-D2,
    0
)
```

Vấn đề không nằm ở phép nhân hay phép trừ: **`MATCH` không có đối số thứ ba**. Khi bỏ `match_type`, `MATCH` mặc định tra gần đúng kiểu `1`, yêu cầu danh sách đã sắp xếp và có thể lấy **giá trị đứng trước** thay vì báo không thấy.

Vì `000103` nằm giữa `000102` và `000104` trong danh sách Text tăng dần, kết quả tra gần đúng của bộ mẫu:

```text
MATCH("000103", A2:A5)  → 2
INDEX(D2:D5, 2)          → 80.000
2 × 80.000 − 20.000      → 140.000 VND
```

Một báo cáo không kiểm soát có thể nhận **140.000 VND là tiền kỳ vọng** cho SKU chưa có trong master.

### 6.3. Tìm điểm đầu tiên ngoài dự kiến

Chọn ô chứa công thức → Formulas → Evaluate Formula. Khi tới bước `MATCH`, ghi:

| Bước/biểu thức | Excel trả | Kỳ vọng theo hợp đồng | Kết luận |
|---|---|---|---|
| Đọc SKU B2 | `"000103"` | `"000103"` | Khớp |
| Đọc vùng `Price!A2:A5` | Bốn mã `000101, 000102, 000104, 000105` | Cùng master đã duyệt | Khớp |
| **`MATCH(B2,Price!A2:A5)`** | **2** | **Không có khớp chính xác** | **Bước đầu tiên lệch** |
| `INDEX(Price!D2:D5,2)` | 80.000 | Không được xác định cho mã không có master | Hệ quả |
| Phép nhân/trừ | 140.000 | Không được công bố | Hệ quả |
| `IFERROR` | 140.000 | Không được xem là xác minh | Không bắt lỗi vì công thức không phát sinh lỗi |

**Chính việc MATCH gần đúng trả số 2 làm mọi phép tính sau hợp lý về số học nhưng sai nghiệp vụ.**

### 6.4. Sửa đúng nguyên nhân và thêm cổng kiểm tra

Đặt `match_type=0` để tra **chính xác**:

```excel
=MATCH(B2,Price!$A$2:$A$5,0)
// #N/A khi 000103 không tồn tại
```

Không nên chỉ giữ `IFERROR(...,0)`, vì số 0 sẽ làm dòng unmapped giống sản phẩm có đơn giá 0. Nên có cột `match_count`:

```excel
=COUNTIF(Price!$A$2:$A$5,B2)
// 0: không tìm thấy; 1: một khóa; >1: khóa trùng
```

Với trạng thái ô E2 là count và dữ liệu Quantity/Discount đã qua kiểm tra:

```excel
=IF(
    E2=0,
    "UNMAPPED",
    IF(E2>1,"DUPLICATE_MASTER","READY_TO_CALCULATE")
)
```

Chỉ khi `READY_TO_CALCULATE`, kiểu dữ liệu hợp lệ và bảng giá đúng **ngày hiệu lực**, mới dùng:

```excel
=C2*INDEX(
    Price!$D$2:$D$5,
    MATCH(B2,Price!$A$2:$A$5,0)
)-D2
```

Nếu master có nhiều phiên bản giá theo ngày, tra chỉ bằng SKU dù `match_type=0` cũng **chưa đủ**: phải chọn bản giá có hiệu lực tại ngày giao dịch và kiểm tra khoảng hiệu lực không chồng lấn.

## 7. Ví dụ 2: SUMIFS tính đúng kỹ thuật nhưng bỏ nhầm hoàn tiền

### 7.1. Hợp đồng doanh thu cho ví dụ

Một bảng BI cần so **Actual thuần** và **Plan** theo kênh cho **tháng 11/2026**, dùng VND chưa VAT, ngày nghiệp vụ Việt Nam. Mỗi dòng `tblLedger` là một **sự kiện** có `event_id` duy nhất và `net_effect_vnd` có dấu:

```text
SALE: net_effect_vnd = gross_vnd − discount_vnd
REFUND đã duyệt: net_effect_vnd = −approved_refund_vnd

Actual của kỳ = SUM(net_effect_vnd) của SALE + REFUND hợp lệ
Plan của kỳ   = Plan từ một phiên đã được duyệt
Variance %    = (Actual − Plan) / Plan, khi Plan khác 0.
```

Một đơn có thể có nhiều dòng bán; một refund không tạo đơn mới. Nguồn giả định đã đủ, không có retry và không có ngoại tệ; mục đích ví dụ là tìm **lỗi lọc sai loại sự kiện**.

### 7.2. Dữ liệu giao dịch

`tblLedger`:

| event_id | channel_id | event_type | net_effect_vnd |
|---|---|---|---:|
| S01 | POS | SALE | **700.000** |
| S02 | POS | SALE | **350.000** |
| S03 | WEB | SALE | **810.000** |
| S04 | WEB | SALE | **540.000** |
| R05 | WEB | REFUND | **−150.000** |
| S06 | POS | SALE | **400.000** |
| S07 | WEB | SALE | **240.000** |

`tblPlan` có đúng **một dòng Plan được duyệt cho mỗi kênh** trong kỳ đã chọn:

| channel_id | plan_vnd |
|---|---:|
| POS | **1.500.000** |
| WEB | **1.400.000** |

Trong mô hình thật, cần thêm `month_start` và `plan_version` vào cả công thức và bảng tương ứng; ở ví dụ nhỏ này mọi dòng đã được **giới hạn về đúng tháng và phiên được duyệt** để tập trung vào Evaluate Formula.

### 7.3. Kỳ vọng độc lập

```text
POS Actual = 700.000 + 350.000 + 400.000
           = 1.450.000

WEB Actual = 810.000 + 540.000 − 150.000 + 240.000
           = 1.440.000

Grand Actual = 1.450.000 + 1.440.000 = 2.890.000
Grand Plan   = 1.500.000 + 1.400.000 = 2.900.000
Grand Gap    = −10.000 VND

WEB Gap      = 1.440.000 − 1.400.000 = +40.000 VND
WEB Gap %    = 40.000/1.400.000 ≈ +2,86%.
```

### 7.4. Công thức báo cáo đang bị lỗi

Ô `B3` chứa mã kênh `WEB`. Một người đã viết:

```excel
=IFERROR(
    (
        SUMIFS(
            tblLedger[net_effect_vnd],
            tblLedger[channel_id],$B$3,
            tblLedger[event_type],"SALE"
        )
        -
        SUMIFS(
            tblPlan[plan_vnd],
            tblPlan[channel_id],$B$3
        )
    )
    /
    SUMIFS(
        tblPlan[plan_vnd],
        tblPlan[channel_id],$B$3
    ),
    0
)
```

Vì `SUMIFS` có điều kiện **`event_type="SALE"`**, công thức cố tình chỉ lấy bán hàng và bỏ refund:

```text
Actual WEB do công thức tính = 810.000 + 540.000 + 240.000
                           = 1.590.000

Variance sai = (1.590.000 − 1.400.000) / 1.400.000
             ≈ +13,57%.

Variance đúng = (1.440.000 − 1.400.000) / 1.400.000
              ≈ +2,86%.
```

### 7.5. Dùng Evaluate Formula để xác định đúng vị trí lệch

Chọn ô KPI rồi bước từng lần. Các kết quả trung gian dưới đây thể hiện **các mốc đánh giá quan trọng**; hộp thoại thực tế có thể hiển thị thêm bước nội bộ hoặc thứ tự khác:

| Biểu thức | Kết quả quan sát | Kỳ vọng | Kết luận |
|---|---:|---:|---|
| `$B$3` | WEB | WEB | Khớp |
| **`SUMIFS(tblLedger[net_effect_vnd],..., "SALE")`** | **1.590.000** | **1.440.000** | **Điểm lệch đầu tiên** |
| `SUMIFS(tblPlan[plan_vnd],...,WEB)` | 1.400.000 | 1.400.000 | Plan đúng |
| `1.590.000−1.400.000` | 190.000 | 40.000 | Sai theo Actual đã lọc |
| `190.000/1.400.000` | 0,135714… | 0,028571… | Hệ quả |
| Ô hiển thị | +13,57% | +2,86% | Sai KPI |

**Không sửa bằng cách trừ cố định 150.000** vào công thức: tháng sau refund có thể khác hoặc nằm ở kênh khác. Phải loại điều kiện chỉ SALE khi KPI bao gồm cả refund, đồng thời kiểm tra `net_effect_vnd` đã có dấu và đúng kỳ:

```excel
=IF(
    SUMIFS(tblPlan[plan_vnd],tblPlan[channel_id],$B$3)=0,
    NA(),
    (
        SUMIFS(tblLedger[net_effect_vnd],
               tblLedger[channel_id],$B$3)
        -
        SUMIFS(tblPlan[plan_vnd],
               tblPlan[channel_id],$B$3)
    )
    /
    SUMIFS(tblPlan[plan_vnd],tblPlan[channel_id],$B$3)
)
```

Đoạn công thức minh họa dùng `NA()` để báo không xác định khi Plan bằng 0; trong hệ thống thực phải **phân biệt rõ Plan thật bằng 0 và Plan chưa được nạp** bằng cột trạng thái/kiểm tra bao phủ. Nó cũng phải bổ sung điều kiện **tháng/phiên Plan** nếu bảng chứa nhiều kỳ; không được giữ công thức chỉ lọc kênh rồi dùng cho dữ liệu nhiều tháng.

### 7.6. Kiểm tra sửa lỗi không tạo lỗi mới

| Kênh | Actual đúng | Plan | Variance VND | Variance % |
|---|---:|---:|---:|---:|
| POS | 1.450.000 | 1.500.000 | −50.000 | −3,33% |
| WEB | 1.440.000 | 1.400.000 | +40.000 | +2,86% |
| **Tổng** | **2.890.000** | **2.900.000** | **−10.000** | **−0,34%** |

Tỷ lệ tổng = `−10.000 / 2.900.000≈−0,34%`, **không lấy trung bình** `(−3,33%+2,86%)/2`. Khi sửa KPI WEB, kiểm cả tổng toàn báo cáo, Plan phiên đã duyệt, cùng mọi bộ lọc kênh và thời gian.

## 8. Dùng ô công thức phụ để kiểm tra điều Evaluate Formula đang cho thấy

Với công thức dài hoặc hộp thoại khó theo dõi, lập một **sheet kiểm toán riêng** để hiển thị từng thành phần:

| Cell kiểm toán | Nội dung | Kỳ vọng của ví dụ WEB |
|---|---|---:|
| `Audit!B2` | `=SUMIFS(tblLedger[net_effect_vnd],tblLedger[channel_id],"WEB")` | 1.440.000 |
| `Audit!B3` | `=SUMIFS(tblLedger[net_effect_vnd],tblLedger[channel_id],"WEB",tblLedger[event_type],"SALE")` | 1.590.000 |
| `Audit!B4` | `=SUMIFS(tblPlan[plan_vnd],tblPlan[channel_id],"WEB")` | 1.400.000 |
| `Audit!B5` | `=B2-B4` | 40.000 |
| `Audit!B6` | `=IF(B4=0,NA(),B5/B4)` | ≈ 2,86% |
| `Audit!B7` | `=B3-B2` | **150.000** |

`B7` chính là chênh giữa **SALE-only** và **bao gồm refund**, tương ứng với khoản hoàn **−150.000**. Một công thức đơn giản trên sheet kiểm toán giúp kiểm chứng nhanh kết quả trung gian. Tuy nhiên, khi cùng đọc `tblLedger`, sheet này chỉ độc lập với **cấu trúc công thức KPI**, không độc lập với **nguồn dữ liệu**.

Muốn kết luận dữ liệu đầy đủ, cần đối soát **event_id, số sự kiện nguồn, tổng tiền đã duyệt và file/batch kỳ vọng** từ nguồn nghiệp vụ.

## 9. Đừng chỉ nhìn số cuối: lập bảng “expected – observed – first divergence”

Hãy ghi mốc đánh giá theo thứ tự quan hệ phụ thuộc:

| Thứ tự | Thành phần | Expected | Observed | PASS/FAIL | Việc tiếp theo |
|---:|---|---|---|---|---|
| 1 | Chọn kỳ và kênh | Tháng 11/2026, WEB | Đúng kỳ, WEB | PASS | Đánh giá Actual |
| 2 | Tổng tác động doanh thu | 1.440.000 | **1.590.000** | **FAIL** | Kiểm bộ lọc refund |
| 3 | Plan đã duyệt | 1.400.000 | 1.400.000 | PASS | Không sửa Plan |
| 4 | Chênh VND | +40.000 | +190.000 | FAIL (hệ quả) | Không sửa ngọn |
| 5 | Chênh % | +2,86% | +13,57% | FAIL (hệ quả) | Tính lại sau sửa nguồn logic |

Không nhất thiết phải bấm hết mọi bước khi đã thấy sai ở mốc 2 và tìm được điều kiện lọc sai; nhưng trước khi kết luận phải **xác minh bút toán hoàn và hồi quy các cấp tổng**.

### 9.1. Phân biệt ba kiểu giá trị “ngoài dự kiến”

1. **Sai giá trị:** `MATCH` cho vị trí 2 khi mã chưa tồn tại.
2. **Sai kiểu:** một ô trả `"150000"` Text trong khi phải là Number 150000; nhìn màn hình có thể khó phân biệt.
3. **Sai phạm vi:** `SUMIFS` trả số học đúng 1.590.000 cho SALE-only nhưng KPI cần cả REFUND, nên **sai ngữ nghĩa**.

Khi phân tích, luôn đặt câu hỏi: *Excel đang tính gì?* và *nghiệp vụ thực sự muốn tính gì?*.

## 10. IF, IFERROR, ISERROR: nhánh được chọn và lỗi bị che

Các lỗi khó phát hiện thường xuất hiện khi công thức đã có lớp xử lý lỗi:

```excel
=IFERROR(INDEX(Master!D:D,MATCH(B2,Master!A:A,0)),0)
```

Với mã không có trong master, `MATCH` trả `#N/A`, `IFERROR` đổi thành **0**. Nếu 0 là một giá trị có nghĩa (giá/tiền 0), công thức đã **che bản ghi không ánh xạ**.

Thay vì “mọi lỗi đều = 0”, nên có cột trạng thái:

```excel
=IF(
    COUNTIF(Master!$A$2:$A$100,B2)=0,
    "UNMAPPED",
    IF(
        COUNTIF(Master!$A$2:$A$100,B2)>1,
        "DUPLICATE_MASTER",
        "MAPPED"
    )
)
```

Chỉ dùng giá tra cho dòng `MAPPED`, và kiểm giá trong master là Number. **Một mã có nhiều giá ở các ngày khác nhau** cần thêm điều kiện thời gian; `COUNTIF` trên mã không phân phiên bản có thể đánh dấu trùng hợp lệ về lịch sử, vì vậy phải xác định trước **grain danh mục đang sử dụng**.

### 10.1. Vì sao một nhánh IF có thể không hiện ra như mong đợi?

Trong công thức:

```excel
=IF(B2>0,100/B2,"N/A")
```

Nếu `B2=0`, Excel đi theo nhánh không chia và trả `N/A` dạng Text. Evaluate Formula có thể không đi sâu vào **nhánh không được chọn**, hoặc thể hiện ký hiệu trung gian theo cơ chế đánh giá riêng. Không nên thấy một nhánh không được mở rồi kết luận Excel đã bỏ sót dữ liệu. Hãy xác định **điều kiện IF được đánh giá ra TRUE hay FALSE** có đúng không, rồi điều tra nhánh thực sự được dùng.

### 10.2. Bẫy của IFERROR

| Công thức | Kết quả nhìn thấy | Thông tin bị mất |
|---|---|---|
| `=IFERROR(A2/B2,0)` với `B2=0` | 0 | Không phân biệt chia 0 với tỷ lệ thật 0 |
| `=IFERROR(MATCH(Code,Master,0),0)` với mã thiếu | 0 | Mã chưa ánh xạ |
| `=IFERROR(VALUE(C2),0)` với chuỗi tiền sai | 0 | Lỗi chuyển kiểu |
| `=IFERROR(XLOOKUP(...),0)` với công cụ cũ không hỗ trợ hàm | Có thể báo `#NAME?` hoặc lỗi khác tùy môi trường | Không sửa được vấn đề tương thích |

Khi kiểm toán, ưu tiên **phát hiện lỗi gốc trước khi lớp xử lý lỗi thay thế nó**. Nếu cần trạng thái người dùng dễ hiểu, tạo **trạng thái riêng** `MISSING`, `UNMAPPED`, `DIV_ZERO`, `INVALID_TEXT` hoặc `PENDING`; không giả vờ đây là một số 0 đã xác minh.

## 11. SUM, SUMIFS, COUNTIFS: kiểm tra phạm vi trước khi kiểm phép cộng

`SUMIFS` có cú pháp:

```excel
=SUMIFS(sum_range,criteria_range1,criteria1,
        [criteria_range2,criteria2],...)
```

Những lỗi phổ biến khi Evaluate Formula cho kết quả tổng bất ngờ:

| Lỗi | Triệu chứng | Bước điều tra |
|---|---|---|
| Bỏ một điều kiện | Số tổng cao hơn mức kỳ/kênh | Liệt kê đầy đủ điều kiện bắt buộc |
| Thêm điều kiện sai như `event_type="SALE"` | Bỏ refund hoặc các sự kiện cần tính | So tập event với hợp đồng KPI |
| `sum_range` khác grain hoặc nhầm cột | Cộng gross thay vì net, nhân Plan theo đơn | Kiểm grain, tên cột, giá trị từng dòng |
| Ngày là Text nhưng tiêu chí là Date | Kết quả có thể 0/thiếu hoặc so khớp bất thường | Kiểm `ISNUMBER`/`ISTEXT`, parse và kỳ |
| Khóa Text có số 0 đầu bị chuyển Number | Giao dịch bị rơi khỏi nhóm | Kiểm `LEN`/`ISTEXT` hai phía |
| Số tiền lưu Text | Một phần giá trị bị bỏ qua khi Sum | Kiểm cột kiểu và chuyển theo locale |
| Vùng điều kiện và vùng tổng không tương ứng | Lỗi hoặc cộng sai dòng tùy bố trí | So cùng độ dài, thứ tự, nguồn |
| Dòng subtotal nằm cùng dữ liệu chi tiết | Grand total bị cộng hai lần | Tách fact gốc khỏi dòng trình bày |

### 11.1. Kiểm tra số dòng trước khi kiểm số tiền

Nếu KPI WEB cần bốn sự kiện (ba SALE, một REFUND):

```excel
=COUNTIFS(tblLedger[channel_id],"WEB")
// 4 sự kiện trong bộ mẫu.

=COUNTIFS(tblLedger[channel_id],"WEB",
          tblLedger[event_type],"SALE")
// 3 sự kiện.

=COUNTIFS(tblLedger[channel_id],"WEB",
          tblLedger[event_type],"REFUND")
// 1 sự kiện.
```

Một cách khoanh vùng là so `COUNTIFS` theo trạng thái trước, rồi dùng `SUMIFS` xem nhóm nào tạo ra chênh. Nếu nguồn có bản retry trùng, `COUNTIFS` đếm **số dòng** chứ không chứng minh **số sự kiện duy nhất**; cần kiểm `event_id` theo namespace.

### 11.2. Các tình huống cần thận trọng với phép tính trung gian

Với một công thức tự viết `SUMIFS`, Evaluate Formula có thể **hiển thị kết quả của cả hàm là một giá trị**, không nhất thiết liệt kê mỗi dòng được chọn. Vì vậy công cụ này chỉ giúp định vị “**SUMIFS là bước trả số sai**”. Để tìm bản ghi cụ thể, dùng bộ lọc nguồn, `FILTER`, PivotTable Show Details, Power Query, hoặc trích danh sách sự kiện đủ quyền rồi đối chiếu từng mã.

## 12. Tham chiếu tương đối, tuyệt đối và công thức kéo xuống

Một công thức đúng ở dòng đầu có thể sai ở dòng thứ mười vì tham chiếu bị trôi:

```excel
=C2*INDEX(Price!D2:D100,
          MATCH(B2,Price!A2:A100,0))
```

Khi kéo xuống dòng 3, vùng có thể chuyển thành `Price!D3:D101` và `Price!A3:A101`. Một mã nằm ở dòng 2 của danh mục sẽ biến mất khỏi vùng hoặc vị trí trả về không còn như dự kiến.

Phiên bản an toàn hơn:

```excel
=C2*INDEX(Price!$D$2:$D$100,
          MATCH(B2,Price!$A$2:$A$100,0))
```

| Tham chiếu | Cột khi kéo ngang | Hàng khi kéo xuống | Dùng cho |
|---|---|---|---|
| `B2` | Thay đổi | Thay đổi | Khóa theo dòng |
| `$B2` | Cố định | Thay đổi | Khóa SKU khi sao chép ngang |
| `B$2` | Thay đổi | Cố định | Nhãn kỳ ở đầu bảng |
| `$B$2` | Cố định | Cố định | Ô bộ lọc/định nghĩa dùng chung |
| `$A$2:$A$100` | Vùng cố định | Vùng cố định | Danh mục tra đã kiểm soát |

Trong Evaluate Formula, nếu một tham chiếu trả giá trị bất ngờ, **kiểm địa chỉ thực tế mà công thức đang dùng**, không chỉ kiểm con số ở ô mà người viết **nghĩ** công thức đang chỉ tới.

### 12.1. Sửa một ô không có nghĩa đã sửa cả cột

Nếu một ô công thức là ngoại lệ so với các ô cùng cột:

- Bật **Show Formulas** để nhìn các công thức trên cùng vùng.
- So cấu trúc tương đối và dấu `$`, vùng bảng, tham chiếu chéo sheet.
- Kiểm ô bị **ghi đè bằng hằng số** hay khác công thức chuẩn.
- Trước khi điền lại toàn cột, xác minh có **các dòng ngoại lệ được thiết kế hợp lệ** không.

**Không Fill Down hoặc Paste Formula toàn cột một cách mù quáng** khi chưa hiểu lý do các dòng khác nhau; có thể làm mất ngoại lệ đã duyệt hoặc công thức theo phân nhóm.

## 13. Phối hợp Evaluate Formula với các công cụ Formula Auditing khác

| Công cụ | Dùng để trả lời câu gì? | Giới hạn |
|---|---|---|
| **Evaluate Formula** | Công thức tại ô đang tạo các giá trị trung gian nào? | Không tự đánh giá nghiệp vụ, không liệt kê toàn bộ dòng trong `SUMIFS` |
| **Trace Precedents** | Ô/vùng nào cấp dữ liệu cho ô này? | Mũi tên không chứng minh giá trị đúng hay dữ liệu đã đủ |
| **Trace Dependents** | Ô kết quả này ảnh hưởng tới ô nào khác? | Không thay kiểm tra hồi quy toàn hệ thống |
| **Show Formulas** | Các ô tương ứng có công thức nhất quán không? | Không cho thấy giá trị trung gian |
| **Error Checking** | Excel nhận ra lỗi công thức hoặc một số bất thường gì? | Không bắt được mọi KPI sai nhưng không báo lỗi |
| **Watch Window** | Theo dõi nhiều ô quan trọng khi chỉnh hoặc chuyển sheet | Không cho thấy quy tắc nguồn và đối soát độc lập |
| **F9 trong thanh công thức** | Xem nhanh một phần biểu thức được chọn | **Dễ biến phần chọn thành giá trị nếu xác nhận sửa**, phải thận trọng |
| **PivotTable Show Details** | Những bản ghi nào đóng góp vào một ô tổng Pivot? | Chỉ phản ánh cache/filter/nguồn hiện hành, có thể thiếu bản bị lọc |
| **Power Query Applied Steps** | Dữ liệu bị đổi kiểu, lọc hoặc merge ở bước nào? | Không thay công thức Excel ở lớp báo cáo |

### 13.1. Trình tự phối hợp hợp lý

1. **Trace Precedents** để biết KPI phụ thuộc vùng/ô nào.
2. **Evaluate Formula** để thấy phép tính nào cho giá trị trung gian ngoài kỳ vọng.
3. Nếu sai từ một ô tham chiếu chứa công thức, **Step In** hoặc mở ô đó để đánh giá sâu.
4. Nếu sai từ **dữ liệu nguồn hoặc phép lọc nhiều dòng**, dùng công cụ đối chiếu tập bản ghi.
5. **Trace Dependents** để biết sửa lỗi ảnh hưởng những KPI và sheet nào.
6. Chạy lại kịch bản kiểm thử, **không chỉ kiểm ô đã sửa**.

### 13.2. Cẩn trọng khi dùng F9

Khi đang chỉnh sửa một công thức, có thể chọn một biểu thức con trong thanh công thức và bấm **F9** để xem kết quả được tính. Tuy nhiên cách này có thể **thay biểu thức được chọn bằng hằng giá trị ngay trong công thức đang sửa**; nếu nhấn Enter không kiểm tra, workbook có thể bị thay đổi ngoài ý muốn.

Để an toàn: dùng **Evaluate Formula** làm công cụ chính, hoặc nếu dùng F9 để chẩn đoán, **bấm Esc để hủy chỉnh sửa** và xác minh công thức gốc vẫn nguyên. Không dùng F9 thay cho một quy trình kiểm toán được ghi lại khi workbook quan trọng.

## 14. Những trường hợp Evaluate Formula có giới hạn

Không phải công thức nào cũng được hộp thoại hiển thị từng bước một cách dễ hiểu như `A1+B1`.

### 14.1. Hàm biến động và dữ liệu có thể thay đổi giữa các lần đánh giá

`RAND`, `RANDBETWEEN`, `NOW`, `TODAY` và các công thức phụ thuộc refresh/external connections có thể tạo ra giá trị khác khi tính lại hoặc khi chuyển mốc thời gian. Nếu một hàm biến động được tính lại, hai lần Evaluate có thể không cho cùng giá trị. **Đừng giả sử các số trung gian thuộc cùng một phiên snapshot** nếu công thức/nguồn có thể thay đổi.

Đối với báo cáo định kỳ, chốt **mốc thời gian/phiên dữ liệu** và hạn chế hàm biến động trong phép tính KPI chính; dùng snapshot hoặc biến kiểm soát đã được duyệt.

### 14.2. Mảng động, LET, LAMBDA và các hàm hiện đại

Với `FILTER`, `SORT`, `UNIQUE`, `TEXTSPLIT`, `LET` hoặc `LAMBDA`, công thức có thể trả **mảng nhiều phần tử** hoặc sử dụng biểu thức đặt tên nội bộ. Khả năng xem chi tiết từng phần bằng Evaluate Formula tùy phiên bản và kiểu công thức; đừng kỳ vọng luôn có thể bước vào **mọi phần tử** như một bảng giao dịch riêng.

Ví dụ:

```excel
=SUM(FILTER(tblSales[net_vnd],
            tblSales[channel_id]="WEB"))
```

Khi tổng sai, hãy kiểm **mảng được lọc có bao nhiêu dòng**, có sự kiện REFUND hay không và tổng từ dữ liệu nguồn; không chỉ nhìn kết quả cuối của `SUM`.

### 14.3. Data Model, measure DAX và PivotTable

Evaluate Formula là công cụ kiểm tra **công thức trong ô Excel**. Một **DAX measure** của Power Pivot/Power BI, kết quả truy vấn Looker hoặc biểu đồ Tableau không được Evaluate Formula “đi xuyên” theo đúng logic semantic của chúng. Có thể xem giá trị ô liên quan, nhưng để kiểm measure cần **định nghĩa measure, filter context, mô hình quan hệ và truy vấn phục vụ**, không chỉ một hộp thoại Excel.

### 14.4. Workbook ngoài và quyền truy cập

Với liên kết tới workbook ngoài, tham chiếu có thể trả giá trị cache hoặc không cho Step In theo cách mong muốn. Nếu tệp nguồn đã di chuyển, chưa cập nhật, hoặc người dùng không có quyền, phải xác minh **nguồn, đường dẫn, phiên bản, quyền và thời gian làm mới**.

### 14.5. Không phải lỗi nào cũng có biểu hiện “#”

Một công thức có thể **trả số đẹp, không lỗi và hoàn toàn sai** do lựa chọn sai phạm vi. Ví dụ `MATCH` gần đúng trả một sản phẩm khác, `SUMIFS` bỏ refund, hoặc `SUM(plan)` nhân Plan sau JOIN. Đây là lý do không chỉ dùng **Error Checking**; cần **kỳ vọng độc lập theo KPI**.

## 15. Chế độ tính toán Manual, Refresh và những thay đổi không nằm trong công thức

Một số báo cáo sai vì **kết quả cũ**, chứ không vì biểu thức bị viết sai:

| Tình huống | Triệu chứng | Hành động |
|---|---|---|
| Calculation Mode = Manual | Dữ liệu nguồn đổi nhưng KPI chưa cập nhật | Kiểm chế độ tính, tái tính theo quy trình, lưu mốc |
| Power Query chưa Refresh | Bảng dùng dữ liệu batch cũ | Kiểm Applied Steps, Refresh và số dòng |
| PivotTable/PivotCache chưa Refresh | Ô Pivot và chart vẫn hiển thị nguồn trước đó | Refresh Pivot, xác nhận source range và filter |
| File mới có thêm dòng ngoài nguồn cố định | SUM/Pivot không bao gồm bản ghi mới | Xác nhận Excel Table hoặc mở rộng vùng đúng |
| Workbook ngoài bị đóng/di chuyển | Giá trị cache hoặc lỗi liên kết | Kiểm Update Links và phiên nguồn |
| Plan đổi phiên từ V1 sang V2 | So Actual với bản kế hoạch không mong muốn | Gắn phiên và ngày hiệu lực |
| Sự kiện hoàn đến muộn | Báo cáo cùng tháng khác nhau giữa hai mốc `as_of` | Backfill/ghi nhận theo chính sách và tái đối soát |

Không nên bấm Refresh toàn workbook **trước khi lưu bằng chứng của trạng thái sai** nếu đang điều tra một sự cố; làm mới có thể xóa ngữ cảnh cần tái hiện. Sau khi ghi bản lỗi, mới làm mới trong một bản kiểm tra phù hợp và so số trước–sau.

### 15.1. Lưu ý lỗi vòng tham chiếu

Nếu công thức dẫn tới **circular reference**, quá trình đánh giá có thể không đi theo một chuỗi phụ thuộc đơn giản. Cần xem thông báo Circular References, cài đặt **iterative calculation** và thiết kế mô hình, không suy kết luận từ một số trung gian bất kỳ.

### 15.2. Hiển thị khác giá trị thực

Một ô được định dạng **0,00%** có thể hiển thị 0,00% trong khi giá trị thật rất nhỏ, ví dụ **0,00004** (tương đương **0,004%**). Khi kiểm toán:

- Ghi cả **giá trị chưa làm tròn** lẫn giá trị hiển thị.
- Kiểm đơn vị: VND, nghìn VND, triệu VND, tỷ lệ số thập phân hay điểm phần trăm.
- Kiểm dấu âm/dương và trường hợp hiển thị dấu “—” cho 0, NULL hoặc không áp dụng.

Không kết luận hai số giống nhau chỉ vì **cùng hiển thị 0,00** sau định dạng.

## 16. Quy trình 8 bước kiểm toán một công thức KPI

```mermaid
flowchart TD
    A["1. Phát hiện KPI ngoài dự kiến"] --> B["2. Lưu công thức, scope, phiên dữ liệu"]
    B --> C["3. Xác định giá trị kỳ vọng độc lập"]
    C --> D["4. Evaluate Formula theo bước"]
    D --> E{"Trung gian có khớp kỳ vọng?"}
    E -->|Có| F["Bước kế: tham chiếu/hàm tiếp theo"]
    F --> E
    E -->|Không| G["5. Xác định bước lệch sớm nhất"]
    G --> H["6. Truy về công thức/nguồn/điều kiện"]
    H --> I["7. Sửa có kiểm soát và chạy hồi quy"]
    I --> J["8. Đối soát và lưu kết luận"]
```

### Bước 1 — Xác định độ lớn và hậu quả

Một KPI sai **+150.000 VND** có thể đảo từ “không đạt” thành “đạt” kế hoạch. Ghi **Actual quan sát, Actual kỳ vọng, Plan, chênh tuyệt đối và tỷ lệ**, để ưu tiên theo mức độ rủi ro quyết định.

### Bước 2 — Đóng băng bối cảnh

Lưu công thức, file, ô, kỳ, bộ lọc, mốc dữ liệu và phiên bản. Dùng bản sao dành cho kiểm tra khi thao tác có thể thay đổi workbook.

### Bước 3 — Tính kỳ vọng từ nguồn có thể kiểm chứng

Không lấy chính ô lỗi làm đầu vào để “chứng minh” nó. Dùng định nghĩa KPI, danh sách nguồn, master và control totals. Nếu chưa có đủ nguồn thì ghi **EXPECTED_PENDING** chứ không tự chọn một số mong muốn.

### Bước 4 — Đánh giá công thức theo từng bước

Mở Evaluate Formula, ghi mốc quan trọng, đặc biệt **hàm lọc/tra cứu**, kiểu và giá trị của tham chiếu, mẫu số và các nhánh điều kiện.

### Bước 5 — Dừng tại bước lệch sớm nhất

Ví dụ `SUMIFS` trả **1.590.000** thay vì **1.440.000** là điểm điều tra. Chênh % phía sau không phải nguyên nhân độc lập.

### Bước 6 — Truy về đúng lớp lỗi

Nếu lỗi ở `MATCH`: kiểm chế độ khớp, mã và master. Nếu lỗi ở `SUMIFS`: kiểm điều kiện, dấu tiền, số dòng. Nếu lỗi ở tham chiếu Plan: kiểm dữ liệu và phiên kế hoạch. Nếu lỗi do cache: kiểm refresh.

### Bước 7 — Sửa và kiểm hồi quy

Sửa **quy tắc**, không viết đè kết quả. Kiểm ít nhất dòng đang lỗi, một dòng hợp lệ và **cấp tổng**; bổ sung trường hợp 0, thiếu, trùng và kỳ khác.

### Bước 8 — Ghi kết luận và quyết định phát hành

Lưu giá trị trước–sau, nguyên nhân đã được xác minh, dữ liệu bị ảnh hưởng, người phê duyệt, trạng thái và điều kiện tiếp tục theo dõi.

## 17. Mẫu biên bản kiểm toán công thức

| Trường | Ví dụ điền |
|---|---|
| `audit_id` | `AUD-202611-WEB-01` |
| `workbook / sheet / cell` | `SalesReview.xlsx / Summary / G8` |
| `metric / period` | Chênh Actual–Plan % / tháng 11/2026 |
| `source_version / as_of` | `ledger_batch_202611_final` / mốc chốt đã xác nhận |
| `observed_value` | **+13,57%** |
| `expected_value` | **+2,86%** |
| **First divergence** | `SUMIFS` của Actual trả **1.590.000** thay vì **1.440.000** |
| `root_cause` | Điều kiện `event_type="SALE"` loại refund đã duyệt |
| `affected_event_id` | `R05`, tác động **−150.000 VND** |
| `fix` | Bỏ điều kiện lọc sai và giữ `net_effect_vnd` có dấu |
| `regression` | WEB +2,86%; POS −3,33%; total −0,34% |
| `owner / reviewer` | Người sửa công thức / người kiểm soát |
| `release_status` | Chỉ PASS sau đối soát cùng kỳ, phạm vi và phiên dữ liệu |

Biên bản cần đủ để một người khác **tái hiện lỗi ban đầu**, thấy lý do sửa, so với nguồn và chứng minh các KPI liên quan không bị hỏng. Đừng chỉ chụp ảnh ô báo cáo sau khi đã sửa mà không lưu bối cảnh trước sửa.

## 18. Áp dụng trong hệ sinh thái BI

| Công cụ/lớp | Evaluate Formula hỗ trợ trực tiếp ở đâu? | Cách kiểm tra bổ sung |
|---|---|---|
| **Excel công thức ô** | **Có**, khi dùng phiên bản hỗ trợ | Trace Precedents, ô phụ, Watch Window, Error Checking |
| **Excel PivotTable/PivotChart** | Không trực tiếp bước vào phép tổng Pivot như một công thức ô thường | Show Details, filter, PivotCache, GETPIVOTDATA và nguồn |
| **Power Query** | Không đánh giá từng bước M qua hộp thoại Evaluate Formula | Applied Steps, bảng ngoại lệ, truy vết thay đổi kiểu |
| **Power Pivot/Power BI DAX** | Không kiểm toàn bộ measure bằng Evaluate Formula Excel | DAX measure, filter context, quan hệ và kiểm thử measure |
| **Tableau** | Không dùng hộp thoại này để đi vào calculation trong Tableau | Calculated fields, LOD, nguồn và kiểm tra tổng |
| **Looker** | Không dùng Evaluate Formula để kiểm semantic metric trên Looker | Định nghĩa measure, SQL, join grain và đối soát |

Trên mọi nền tảng, tư duy chung vẫn là **đóng băng bối cảnh → tách phép tính → đối chiếu trung gian với kỳ vọng → sửa nguyên nhân → kiểm hồi quy**. Nhưng mỗi công cụ có cách xem truy vấn, ngữ cảnh lọc và mô hình số liệu riêng; **không giả định hộp thoại Excel có thể kiểm toán toàn bộ hệ thống BI**.

### 18.1. Từ lỗi Excel sang cổng kiểm tra dữ liệu chung

Nếu một mẫu báo cáo thường xuyên mất refund khi lọc, đừng chỉ sửa một cell. Hãy:

1. Cập nhật **hợp đồng KPI** và từ điển dữ liệu.
2. Đưa phép kiểm **số sự kiện SALE/REFUND, tổng ảnh hưởng dấu âm và control** vào pipeline.
3. Tạo **measure chuẩn** để Excel/Power BI/Tableau/Looker không tự viết lại công thức trái nghĩa.
4. Theo dõi sự khác biệt sau thay đổi phiên dữ liệu, đặc biệt các khoản đến muộn.

Như vậy lỗi tìm thấy bằng Evaluate Formula được chuyển thành **biện pháp ngăn tái diễn**, thay vì chỉ sửa một workbook.

## 19. Bài thực hành độc lập: tìm điểm lệch đầu tiên và giải thích KPI đảo chiều

**Tình huống riêng**, không cộng số với ví dụ ở phần 7. Nhóm BI kiểm tra báo cáo tháng **12/2026** của hai kênh `POS` và `WEB`. Tiền VND chưa VAT; `SALE` là một **dòng sản phẩm bán hoàn tất**; `REFUND` là **sự kiện hoàn đã duyệt** trong tháng và mang tác động âm. Một đơn có thể có nhiều dòng, nhưng `source_event_id` xác định từng sự kiện gốc. Không có đổi ngoại tệ và ngày nghiệp vụ theo giờ Việt Nam.

Nguồn kiểm toán cho biết `T07` là **bản retry trùng nội dung và cùng source_event_id với T06**, không phải doanh thu mới. Cần giữ **một** sự kiện `EV-006` sau khi xác nhận bằng chứng; các dòng khác đều là sự kiện riêng.

### 19.1. Dữ liệu nguồn

| batch_row | source_event_id | channel_id | event_type | order_id | net_effect_vnd |
|---|---|---|---|---|---:|
| T01 | EV-001 | POS | SALE | O-51 | **600.000** |
| T02 | EV-002 | POS | SALE | O-51 | **400.000** |
| T03 | EV-003 | WEB | SALE | O-52 | **750.000** |
| T04 | EV-004 | WEB | SALE | O-53 | **550.000** |
| T05 | EV-005 | WEB | REFUND | O-52 | **−100.000** |
| T06 | EV-006 | WEB | SALE | O-54 | **250.000** |
| T07 | EV-006 | WEB | SALE | O-54 | **250.000** |

**Kế hoạch được duyệt**, cùng kỳ và cùng phạm vi:

| Kênh | Plan (VND) |
|---|---:|
| POS | 950.000 |
| WEB | 1.500.000 |
| **Tổng** | **2.450.000** |

Một PivotTable nguồn raw bị cấu hình **`event_type=SALE`** và chưa khử retry T07. Người tạo báo cáo dùng công thức ở ô `Summary!H5`, với `$B$3="WEB"`:

```excel
=IFERROR(
    (
        SUMIFS(
            tblTx[net_effect_vnd],
            tblTx[channel_id],$B$3,
            tblTx[event_type],"SALE"
        )
        -
        SUMIFS(
            tblPlan[plan_vnd],
            tblPlan[channel_id],$B$3
        )
    )
    /
    SUMIFS(tblPlan[plan_vnd],tblPlan[channel_id],$B$3),
    0
)
```

**Bảng giả định cho công thức** có đúng các cột và tên Table như trên. Cả `tblTx` và `tblPlan` trong bài chỉ chứa đúng **tháng 12/2026**, `tblPlan` có đúng một phiên được duyệt. Khi đưa vào workbook dùng nhiều kỳ, phải thêm `month_start` và `plan_version` vào điều kiện; không dùng nguyên công thức chỉ lọc kênh.

### 19.2. Nhiệm vụ

1. Viết **kỳ vọng đúng** cho tổng Actual của POS, WEB và cả hai kênh sau khi khử bản retry và giữ refund đã duyệt.
2. Tính **Actual mà công thức/Pivot SALE-only chưa khử trùng** sẽ sử dụng; tính WEB variance % hiển thị và chênh Plan tổng sai.
3. Nêu vị trí **bước đầu tiên ngoài dự kiến** khi Evaluate Formula chạy công thức `Summary!H5`. Phân biệt `SUMIFS` trả sai phạm vi với `IFERROR`.
4. Dùng `COUNTIFS` hoặc một bảng sự kiện để phân biệt **một đơn có hai dòng hợp lệ** (T01/T02) và **một sự kiện bị gửi lại** (T06/T07). Tại sao không xóa T02 chỉ vì cùng `order_id` với T01?
5. Tính số **đơn bán duy nhất** trong tập chấp nhận. Không đếm REFUND như đơn mới.
6. Đối soát `raw = accepted + duplicate` theo `net_effect_vnd`; giải thích vì sao tổng sai từ Pivot và tổng raw là **hai phạm vi khác nhau**.
7. Viết lại logic để tính đúng variance và bảo vệ trường hợp Plan bằng 0 hoặc chưa nạp.
8. Nếu công thức cho kết quả đúng nhưng PivotChart vẫn sai, liệt kê những bước cần kiểm về **refresh, filter, source range và cache**.
9. Nêu ít nhất **sáu ca kiểm thử hồi quy** trước khi công bố báo cáo cho lãnh đạo.

### 19.3. Gợi ý tự đối chiếu

**Tập chấp nhận sau đối soát event_id:** giữ T01, T02, T03, T04, T05, T06; loại T07 là retry đã xác minh.

```text
POS accepted = 600.000 + 400.000
             = 1.000.000 VND

WEB accepted = 750.000 + 550.000 − 100.000 + 250.000
             = 1.450.000 VND

Grand accepted = 1.000.000 + 1.450.000
               = 2.450.000 VND

Plan grand = 950.000 + 1.500.000
           = 2.450.000 VND

POS gap = 1.000.000 − 950.000 = +50.000
WEB gap = 1.450.000 − 1.500.000 = −50.000
Grand gap = 0 VND
Grand variance % = 0%.
```

**Nếu dùng SALE-only và chưa loại T07:**

```text
POS sai = 600.000 + 400.000 = 1.000.000

WEB sai = 750.000 + 550.000 + 250.000 + 250.000
        = 1.800.000

Grand sai = 1.000.000 + 1.800.000 = 2.800.000

WEB gap sai = 1.800.000 − 1.500.000 = +300.000
WEB variance % sai = 300.000/1.500.000 = +20%.

Grand gap sai = 2.800.000 − 2.450.000 = +350.000
Grand variance % sai = 350.000/2.450.000 ≈ +14,29%.
```

**Điểm lệch đầu tiên trong Evaluate Formula:** `SUMIFS` Actual theo WEB và chỉ SALE trả **1.800.000** trong khi nguồn được xác minh yêu cầu **1.450.000**. Phần chênh **350.000** gồm hai nguyên nhân **có bằng chứng riêng**:

- **T05 = −100.000** bị loại vì filter `SALE`; khi bỏ nó, tổng tăng **100.000**.
- **T07 = +250.000** là retry của EV-006 nhưng vẫn được cộng; tổng tăng thêm **250.000**.

Vì vậy `1.800.000−1.450.000 = 350.000`. `IFERROR` không báo gì vì phép chia không lỗi; nó **không phát hiện sai phạm vi dữ liệu**.

**Đối soát tập raw:**

```text
Raw POS = 1.000.000
Raw WEB = 750.000 + 550.000 − 100.000 + 250.000 + 250.000
        = 1.700.000
Raw grand = 2.700.000 VND

Accepted = 2.450.000
Retry bị loại = 250.000
Kiểm tra: 2.450.000 + 250.000 = 2.700.000 (raw).
```

**Chú ý:** `2.800.000` của Pivot sai **cao hơn raw 2.700.000 đúng 100.000**, vì Pivot bỏ sự kiện hoàn âm T05. Nhưng so với **accepted 2.450.000**, Pivot sai **cao hơn 350.000** do kết hợp **bỏ hoàn + nhân retry**. Hai cách so sánh có **mẫu số/phạm vi khác nhau**; phải chú giải đúng thay vì chọn một con số “chênh” chung.

**Đếm đơn:** T01/T02 cùng `O-51` là hai dòng hợp lệ trong cùng đơn; WEB có `O-52`, `O-53`, `O-54`; T05 refund không là đơn mới; T07 retry không tạo đơn mới. Tổng **4 đơn bán duy nhất**.

**Kiểm thử hồi quy gợi ý:** đối soát nguồn/batch đủ; kiểm `source_event_id` duy nhất theo namespace; phân biệt line và order; đưa refund vào KPI; Plan đúng phiên và không fanout; mẫu số 0/Plan thiếu; tiền Number/đúng đơn vị; bộ lọc tháng/kênh đúng; Pivot refresh và cache; RLS/quyền xuất; kết quả tổng theo kênh khớp grand total từ tập accepted.

## 20. Sai lầm hay gặp khi dùng Evaluate Formula

| Sai lầm | Vì sao nguy hiểm | Thực hành đúng |
|---|---|---|
| Thấy giá trị cuối sai rồi sửa trực tiếp thành hằng số | Không sửa được logic, kỳ sau lại sai | Truy bước trung gian và sửa nguyên nhân |
| Coi biểu thức trái nhất là “bước đầu tiên” | Không phản ánh luồng đánh giá/phụ thuộc | Theo phần được gạch chân và các mốc mong đợi |
| Dùng `IFERROR(...,0)` để làm hết lỗi | Che `#N/A`, mẫu số 0, loại nguồn | Cột trạng thái riêng và truy lỗi gốc |
| Chỉ so với một ô tổng khác cùng nguồn | Cả hai có thể cùng thiếu batch | So control độc lập và tập event |
| Bỏ tham số `0` trong `MATCH` | Có thể lấy mã gần đúng | Tra mã chính xác, kiểm trùng master |
| Đổ lỗi cho `SUMIFS` khi điều kiện đúng theo công thức | Vấn đề nằm ở định nghĩa KPI | So hợp đồng nghiệp vụ với điều kiện |
| Không kiểm kiểu mã và tiền | SUM bỏ numeric text, lookup lệch | `ISTEXT`/`ISNUMBER`, schema và locale |
| Bấm Refresh trước khi lưu trạng thái sai | Mất chứng cứ bối cảnh lỗi | Lưu công thức, bộ lọc, nguồn và thời điểm trước |
| Chỉ sửa ô G8, bỏ qua tổng và kỳ khác | Có thể sửa một nơi, hỏng nơi khác | Trace Dependents và hồi quy nhiều kịch bản |
| Coi Step In không khả dụng là lỗi nguồn | Nhiều loại tham chiếu có giới hạn | Mở ô/nguồn trực tiếp và kiểm tra đường khác |
| Nhấn F9 rồi Enter khi đang sửa công thức | Biểu thức bị đổi thành giá trị cứng | Hủy bằng Esc, kiểm công thức sau thử |
| Chỉ đánh giá số hiển thị đã làm tròn | Có thể bỏ qua sai số hoặc đơn vị | Đọc giá trị gốc, kiểu và độ chính xác |
| Sửa Plan ở cấp dòng giao dịch | Có nguy cơ nhân Plan theo nhiều event | Tổng hợp Plan theo grain được duyệt |
| Dùng Evaluate Formula để kết luận DAX/Pivot đúng | Không bước qua semantic model như công thức ô | Kiểm measure, cache, grain và truy vấn |

## 21. Checklist kiểm toán công thức trước khi phát hành

- [ ] Xác định ô KPI, địa chỉ, file, kỳ, đơn vị, bộ lọc và đối tượng đọc báo cáo.
- [ ] Ghi nguyên **công thức đang lỗi** và giá trị hiện hành trước khi sửa.
- [ ] Có định nghĩa KPI được phê duyệt và **giá trị kỳ vọng có căn cứ** từ đúng kỳ/phạm vi.
- [ ] Đã xác minh **nguồn dữ liệu, phiên kế hoạch, độ đầy đủ và `as_of`** phù hợp.
- [ ] Kiểm kiểu **mã định danh, ngày, tiền và tỷ lệ**, số 0 đầu và số tiền lưu dưới dạng Text.
- [ ] Đã sử dụng Evaluate Formula để quan sát biểu thức trung gian, không chỉ kết quả cuối.
- [ ] Xác định rõ **bước đầu tiên lệch kỳ vọng**: ô tham chiếu, tra cứu, SUMIFS, mẫu số hay điều kiện.
- [ ] Nếu Step In không khả dụng, đã kiểm ô nguồn qua phương pháp thay thế và ghi giới hạn.
- [ ] Phân biệt lỗi **logic công thức**, **schema/kiểu**, **dữ liệu nguồn**, **filter/permission** và **refresh/cache**.
- [ ] `MATCH` tra mã chính xác, master không trùng ngoài quy tắc và có xử lý ngày hiệu lực.
- [ ] `SUMIFS` sử dụng đúng `sum_range`, tiêu chí trạng thái, tháng/kênh và không nhân dòng khác grain.
- [ ] `IFERROR` không biến lỗi quan trọng thành **0 đã xác minh** hoặc che tình trạng chưa có Plan.
- [ ] Sự kiện hoàn/điều chỉnh, bản retry, đơn nhiều dòng và các ngoại lệ được tính đúng grain.
- [ ] Nếu công thức xử lý Plan, **mẫu số đúng Plan đã duyệt**, không tự trung bình % chênh của nhóm.
- [ ] Đã kiểm **Automatic/Manual calculation**, Refresh, liên kết ngoài, Pivot cache và phiên nguồn.
- [ ] Đã dùng Trace Precedents/Dependents, Watch Window, Show Formulas hoặc kiểm dòng nguồn khi cần.
- [ ] Sửa tại đúng lớp và chạy **hồi quy** trên ô bị lỗi, dòng hợp lệ, nhóm liên quan và grand total.
- [ ] Tổng tiền, số dòng, trạng thái và mã giao dịch đã **đối soát với nguồn độc lập** theo phạm vi thống nhất.
- [ ] Báo cáo/dashboard không bị công bố như dữ liệu đầy đủ khi còn **MISSING, DUPLICATE, UNMAPPED hoặc FAILED_CHECK** chưa xử lý.
- [ ] Có biên bản gồm lỗi trước–sau, điểm lệch, nguyên nhân, bằng chứng, owner và kết luận phát hành.

**Kết luận:** **Evaluate Formula giúp nhìn thấy con đường từ công thức tới kết quả**, nhưng giá trị kiểm toán nằm ở việc chủ động so **mỗi mốc trung gian với kỳ vọng nghiệp vụ có bằng chứng**. Khi dừng đúng **bước đầu tiên ngoài dự kiến**, truy về tham chiếu/nguồn tạo ra nó, sửa quy tắc thay vì sửa số và kiểm lại các KPI liên quan, người phân tích có thể biến một lỗi Excel khó thấy thành một kết luận BI rõ nguyên nhân, tái hiện được và đủ tin cậy để ra quyết định.
