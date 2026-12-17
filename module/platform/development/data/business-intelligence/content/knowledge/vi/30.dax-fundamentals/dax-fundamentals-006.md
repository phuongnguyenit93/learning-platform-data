# Tính tỷ lệ bằng DIVIDE và quyết định cách hiển thị khi mẫu số bằng 0

## 1. Vì sao cần DIVIDE khi tính tỷ lệ?

Trong báo cáo kinh doanh, nhiều chỉ số được biểu diễn dưới dạng tỷ lệ:

- Tỷ lệ chuyển đổi = số đơn chuyển đổi / số cơ hội đủ điều kiện.
- Tỷ lệ hoàn thành mục tiêu = doanh số thực tế / mục tiêu.
- Biên lợi nhuận = lợi nhuận / doanh thu.
- Tỷ lệ hàng trả = số lượng hàng trả / số lượng hàng bán.
- Tỷ lệ giao đúng hạn = số đơn giao đúng hạn / tổng số đơn đến hạn.

Một công thức tỷ lệ thường có dạng:

\[
\text{Tỷ lệ}=\frac{\text{Tử số}}{\text{Mẫu số}}
\]

Trong dữ liệu BI, mẫu số có thể bằng 0 hoặc không có dữ liệu. Ví dụ, một cửa hàng chưa phát sinh đơn hàng trong kỳ; một chiến dịch chưa có lượt truy cập; một tháng chưa được giao mục tiêu. Nếu dùng phép chia thông thường mà không kiểm soát trường hợp này, measure có thể trả kết quả không phù hợp hoặc gây lỗi khi tính toán.

Trong DAX, hàm **DIVIDE** được thiết kế để thực hiện phép chia có xử lý mẫu số bằng 0:

~~~dax
DIVIDE ( <numerator>, <denominator> [, <alternateResult>] )
~~~

- **numerator**: tử số.
- **denominator**: mẫu số.
- **alternateResult**: kết quả thay thế khi mẫu số bằng 0 hoặc BLANK; tham số này không bắt buộc.
- Nếu bỏ tham số thứ ba, DIVIDE trả về **BLANK()** khi mẫu số bằng 0 hoặc BLANK.

Điểm quan trọng của bài học không chỉ là nhớ cú pháp. Người thiết kế báo cáo phải quyết định **khi không có mẫu số thì chỉ số nên để trống, hiển thị 0%, hay được đánh dấu là không áp dụng**. Đây là quyết định về định nghĩa KPI và cách diễn giải, không nên chọn theo thói quen.

Bài thuộc chương **DAX cơ bản** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật bằng Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Viết measure tỷ lệ bằng DIVIDE.
2. Giải thích hành vi mặc định của DIVIDE khi mẫu số bằng 0 hoặc BLANK.
3. Phân biệt tỷ lệ thực sự bằng 0 với trường hợp không có mẫu số.
4. Chọn cách hiển thị BLANK, 0% hoặc trạng thái không áp dụng theo định nghĩa KPI.
5. Định dạng measure thành phần trăm đúng cách.
6. Xây dựng tỷ lệ từ các measure tử số và mẫu số có cùng filter context.
7. Hiểu vì sao tổng tỷ lệ thường phải tính từ tổng tử số chia tổng mẫu số.
8. Phát hiện mẫu số bằng 0 do dữ liệu thiếu, mục tiêu chưa được thiết lập hoặc bộ lọc quá hẹp.
9. Tách giá trị số dùng cho tính toán khỏi nhãn giải thích cho người xem.
10. Kiểm tra measure trên card, matrix, chart và các cấp tổng hợp.

## 2. Cú pháp và hành vi của DIVIDE

Cú pháp:

~~~dax
DIVIDE ( Numerator, Denominator [, AlternateResult] )
~~~

Ví dụ đơn giản:

~~~dax
Conversion Rate =
DIVIDE ( [Converted Orders], [Eligible Orders] )
~~~

Nếu [Eligible Orders] lớn hơn 0, DAX tính tử số chia cho mẫu số. Nếu mẫu số bằng 0 hoặc BLANK, measure trả về BLANK vì không truyền AlternateResult.

Ví dụ có kết quả thay thế:

~~~dax
Conversion Rate (Zero Policy) =
DIVIDE ( [Converted Orders], [Eligible Orders], 0 )
~~~

Khi mẫu số bằng 0 hoặc BLANK, measure trả về số 0. Cách này chỉ phù hợp nếu chủ sở hữu KPI đã quy định rằng trường hợp không có mẫu số phải được biểu diễn là 0.

### 2.1. So sánh hai cách viết

| Biểu thức | Mẫu số lớn hơn 0 | Mẫu số bằng 0 hoặc BLANK |
|---|---|---|
| DIVIDE(N, D) | N / D | BLANK |
| DIVIDE(N, D, 0) | N / D | 0 |
| N / D | Phép chia thông thường | Không có tham số alternate result; mẫu số 0 có thể tạo Infinity hoặc NaN, khó kiểm soát cách hiển thị. |

Trong measure tỷ lệ, ưu tiên DIVIDE vì hành vi khi mẫu số không hợp lệ được thể hiện ngay trong công thức.

### 2.2. AlternateResult phải là giá trị cố định

Tham số thứ ba của DIVIDE là kết quả thay thế dạng hằng số, không phải một measure hoặc biểu thức cần tính theo filter context.

Ví dụ hợp lệ:

~~~dax
Rate =
DIVIDE ( [Numerator], [Denominator], 0 )
~~~

Nếu cần logic khác nhau cho BLANK và 0, hãy kiểm tra mẫu số trước bằng IF hoặc SWITCH rồi mới gọi DIVIDE.

## 3. Phân biệt tỷ lệ bằng 0 và không có mẫu số

Đây là điểm nghiệp vụ quan trọng nhất.

Giả sử một cửa hàng có 100 đơn đủ điều kiện nhưng không có đơn nào chuyển đổi:

\[
\frac{0}{100}=0\%
\]

Đây là tỷ lệ bằng 0 có ý nghĩa: có 100 cơ hội nhưng không có kết quả chuyển đổi.

Ngược lại, nếu cửa hàng không có đơn đủ điều kiện:

\[
\frac{0}{0}
\]

Không thể kết luận tỷ lệ chuyển đổi là 0%. Không có mẫu số để đo tỷ lệ. Trường hợp này thường nên hiển thị BLANK hoặc “Không có dữ liệu/Không áp dụng” tùy định nghĩa báo cáo.

| Tử số | Mẫu số | Ý nghĩa | Cách hiển thị thường phù hợp |
|---:|---:|---|---|
| 0 | 100 | Có 100 cơ hội, không có chuyển đổi. | 0%. |
| 25 | 100 | Có 25 chuyển đổi trên 100 cơ hội. | 25%. |
| 0 | 0 | Không có cơ hội trong phạm vi đo. | BLANK hoặc Không áp dụng. |
| BLANK | 100 | Chưa có dữ liệu tử số hoặc không xác định. | Cần kiểm tra định nghĩa; thường BLANK. |
| 25 | BLANK | Không có mẫu số đáng tin cậy. | BLANK và kiểm tra dữ liệu. |

**Không đồng nhất “không có kết quả” với “không có cơ hội để tạo kết quả”.** Hai trường hợp có ý nghĩa quản trị khác nhau.

## 4. Chọn BLANK hay 0 khi mẫu số bằng 0

Không có một lựa chọn đúng cho mọi KPI. Hãy xét ý nghĩa của mẫu số và quy tắc báo cáo.

### 4.1. Chọn BLANK khi tỷ lệ không xác định hoặc không áp dụng

Ví dụ:

- Cửa hàng chưa được giao mục tiêu trong kỳ.
- Chưa có đơn hàng đủ điều kiện để tính tỷ lệ chuyển đổi.
- Không có sản phẩm bán ra để tính tỷ lệ hàng trả.
- Không có đơn đến hạn nên chưa thể tính tỷ lệ giao đúng hạn.

Khi đó:

~~~dax
Sales Attainment % =
DIVIDE ( [Actual Sales], [Sales Target] )
~~~

Nếu [Sales Target] bằng 0 hoặc BLANK, measure trả BLANK. Đây thường là lựa chọn an toàn khi chưa có cơ sở để diễn giải tỷ lệ.

### 4.2. Chọn 0 khi quy tắc nghiệp vụ xác nhận kết quả bằng 0

Có những KPI được định nghĩa rõ rằng nếu không có mẫu số thì báo cáo phải hiển thị 0 theo chính sách vận hành. Ví dụ một dashboard nội bộ quy định tất cả nhóm chưa có cơ hội trong kỳ đều được thể hiện là 0% để thống nhất bố cục.

Khi quy tắc đó đã được phê duyệt:

~~~dax
Conversion Rate (Show Zero) =
DIVIDE ( [Converted Orders], [Eligible Orders], 0 )
~~~

Tuy nhiên, người xem có thể hiểu 0% là “đã có cơ hội nhưng không thành công”. Vì vậy nên có chú giải hoặc chỉ báo trạng thái nếu trường hợp không phát sinh cơ hội cần được phân biệt.

### 4.3. Không chọn 100% theo cảm tính

Một số chỉ số có tên như “tỷ lệ lỗi”, “tỷ lệ vi phạm” hoặc “tỷ lệ hoàn thành” khiến người viết muốn đặt 100% hoặc 0% khi mẫu số bằng 0. Điều này chỉ đúng nếu định nghĩa KPI quy định rõ như vậy.

Ví dụ không có đơn đến hạn không tự động có nghĩa là tỷ lệ giao đúng hạn bằng 100%. Không có trường hợp cần đánh giá có thể là “không áp dụng”, chứ không phải thành tích hoàn hảo.

### 4.4. Ma trận quyết định hiển thị

| Câu hỏi | Nếu câu trả lời là Có | Hành động gợi ý |
|---|---|---|
| Có mẫu số và tử số bằng 0? | Có | Hiển thị 0%. |
| Không có mẫu số vì không phát sinh đối tượng đo? | Có | BLANK hoặc Không áp dụng. |
| Mẫu số bằng 0 do thiếu mục tiêu/dữ liệu đáng lẽ phải có? | Có | BLANK kèm cảnh báo chất lượng dữ liệu. |
| Chủ KPI đã phê duyệt chính sách hiển thị 0 khi mẫu số bằng 0? | Có | Dùng alternate result 0 và ghi rõ quy tắc. |
| Chưa rõ nguyên nhân mẫu số bằng 0? | Có | Không tự gán 0%; tạo chỉ báo kiểm tra. |

## 5. Xây dựng measure tử số và mẫu số trước

Một measure tỷ lệ dễ đọc khi tử số và mẫu số được định nghĩa riêng. Điều này giúp kiểm tra số lượng gốc và tái sử dụng trong các measure khác.

Giả sử FactOrders có:

- OrderID: mã đơn.
- Status: trạng thái đơn.
- IsEligible: đơn có đủ điều kiện tính chuyển đổi hay không.

Measure số đơn đủ điều kiện:

~~~dax
Eligible Orders =
CALCULATE (
    DISTINCTCOUNT ( FactOrders[OrderID] ),
    KEEPFILTERS ( FactOrders[IsEligible] = TRUE () )
)
~~~

Measure số đơn chuyển đổi:

~~~dax
Converted Orders =
CALCULATE (
    DISTINCTCOUNT ( FactOrders[OrderID] ),
    KEEPFILTERS ( FactOrders[IsEligible] = TRUE () ),
    KEEPFILTERS ( FactOrders[Status] = "CONVERTED" )
)
~~~

Measure tỷ lệ:

~~~dax
Conversion Rate % =
DIVIDE ( [Converted Orders], [Eligible Orders] )
~~~

Sau khi tạo measure, chọn measure Conversion Rate % trong Model view hoặc Measure tools và đặt **Format = Percentage**. Chọn số chữ số thập phân phù hợp, ví dụ 1 hoặc 2.

Không nhân kết quả với 100 nếu đã định dạng measure thành Percentage. Ví dụ DIVIDE trả 0,25; định dạng Percentage hiển thị 25%. Nếu vừa nhân 100 vừa định dạng Percentage, kết quả có thể hiển thị sai thành 2.500%.

### 5.1. Giữ tử số và mẫu số cùng định nghĩa

Tử số thường phải là một tập con của mẫu số. Với conversion rate, số đơn chuyển đổi phải thuộc tập đơn đủ điều kiện.

Nếu tử số đếm mọi đơn CONVERTED còn mẫu số chỉ đếm đơn đủ điều kiện, công thức có thể vượt 100% do hai tập không cùng định nghĩa. Hãy xác minh:

- Cùng grain: đếm đơn hay đếm dòng đơn?
- Cùng phạm vi thời gian.
- Cùng điều kiện cửa hàng/kênh.
- Tử số có thuộc tập mẫu số không?
- Trạng thái bị hủy, hoàn hoặc thử nghiệm được xử lý thế nào?

DIVIDE bảo vệ phép chia; nó không sửa định nghĩa KPI sai.

## 6. Ví dụ tỷ lệ đạt mục tiêu doanh số

Một doanh nghiệp theo dõi doanh số thực tế so với mục tiêu theo cửa hàng.

Measure doanh số:

~~~dax
Actual Sales =
SUM ( FactSales[NetSalesVND] )
~~~

Measure mục tiêu:

~~~dax
Sales Target =
SUM ( FactTarget[TargetVND] )
~~~

Measure tỷ lệ đạt:

~~~dax
Sales Attainment % =
DIVIDE ( [Actual Sales], [Sales Target] )
~~~

Giả sử dữ liệu:

| Cửa hàng | Actual Sales | Sales Target | Sales Attainment % |
|---|---:|---:|---:|
| HN | 80.000.000 | 100.000.000 | 80% |
| DN | 0 | 50.000.000 | 0% |
| CT | 0 | 0 | BLANK |

- HN có doanh số bằng 80% mục tiêu.
- DN có mục tiêu 50 triệu nhưng không phát sinh doanh số: 0%.
- CT chưa có mẫu số mục tiêu: không thể kết luận tỷ lệ đạt là 0%.

Nếu CT được giao mục tiêu nhưng giá trị bị nhập 0 do lỗi dữ liệu, BLANK không được hiểu là “mọi thứ bình thường”. Cần có một measure trạng thái mục tiêu để cảnh báo.

### 6.1. Tạo measure trạng thái mẫu số

~~~dax
Sales Target Status =
VAR TargetValue = [Sales Target]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( TargetValue ), "THIEU_MUC_TIEU",
        TargetValue = 0, "MUC_TIEU_BANG_0",
        "CO_MUC_TIEU"
    )
~~~

Measure này phân biệt:

- Không có bản ghi mục tiêu hoặc measure trả BLANK.
- Có giá trị mục tiêu bằng 0.
- Có mục tiêu dương hoặc âm theo dữ liệu.

Nếu mục tiêu âm không hợp lệ theo chính sách, bổ sung trạng thái riêng cho giá trị âm. Không dùng tỷ lệ để thay thế kiểm tra chất lượng dữ liệu mục tiêu.

## 7. BLANK khác 0 như thế nào trong báo cáo?

Trong DAX:

- **0** là một giá trị số cụ thể.
- **BLANK()** thể hiện không có giá trị kết quả trong ngữ cảnh đang xét.

Sự khác biệt ảnh hưởng tới visual và phép tổng hợp.

| Khía cạnh | BLANK | 0 |
|---|---|---|
| Card | Có thể hiển thị trống hoặc nhãn Blank tùy visual/format. | Hiển thị 0 hoặc 0,0%. |
| Table/Matrix | Ô có thể trống; một số visual có thể ẩn nhóm chỉ có giá trị blank. | Hiển thị giá trị 0. |
| Chart | Điểm trống có thể không được vẽ hoặc tạo khoảng trống. | Có điểm tại mức 0. |
| Average | Giá trị BLANK thường bị bỏ qua trong phép tính trung bình. | Số 0 được tính vào trung bình. |
| Diễn giải | Không có kết quả/không xác định theo quy tắc. | Có kết quả số bằng không. |

Ví dụ, ba cửa hàng có tỷ lệ:

- HN: 80%.
- DN: 0%.
- CT: BLANK vì không có mục tiêu.

Trung bình các tỷ lệ có dữ liệu là 40% nếu chỉ lấy HN và DN. Nếu thay BLANK của CT thành 0, trung bình ba cửa hàng là 26,67%. Việc thay BLANK bằng 0 đã làm thay đổi ý nghĩa thống kê.

### 7.1. Dùng COALESCE có chủ đích

COALESCE trả về biểu thức đầu tiên không phải BLANK:

~~~dax
Sales Attainment Display Zero =
COALESCE ( [Sales Attainment %], 0 )
~~~

Cách này biến mọi BLANK của measure thành 0. Nó hữu ích khi quy tắc hiển thị yêu cầu zero-fill, nhưng có thể che đi trường hợp thiếu mục tiêu hoặc không có đối tượng đo.

Không dùng COALESCE chỉ để làm dashboard “đẹp” hoặc loại ô trống. Hãy xác định rõ các BLANK nào được phép chuyển thành 0.

## 8. Tổng tỷ lệ: chia tổng tử số cho tổng mẫu số

Một lỗi thường gặp là nghĩ tổng ở dòng Total của Matrix phải bằng trung bình cộng các tỷ lệ từng cửa hàng.

Trong đa số KPI tỷ lệ, tổng toàn doanh nghiệp nên được tính lại theo filter context tổng:

\[
\text{Tỷ lệ tổng}=\frac{\text{Tổng tử số}}{\text{Tổng mẫu số}}
\]

Ví dụ:

| Cửa hàng | Đơn chuyển đổi | Đơn đủ điều kiện | Tỷ lệ |
|---|---:|---:|---:|
| HN | 80 | 100 | 80% |
| DN | 0 | 50 | 0% |
| CT | 0 | 0 | BLANK |
| **Tổng** | **80** | **150** | **53,33%** |

Tỷ lệ tổng:

\[
\frac{80}{150}=53,33\%
\]

Trung bình cộng hai tỷ lệ có mẫu số:

\[
\frac{80\%+0\%}{2}=40\%
\]

Hai con số trả lời hai câu hỏi khác nhau:

- **53,33%**: tỷ lệ chuyển đổi trên toàn bộ 150 đơn đủ điều kiện.
- **40%**: trung bình không trọng số của tỷ lệ hai cửa hàng có dữ liệu.

Measure DIVIDE từ hai measure gốc thường tự tính lại đúng ở cấp Total:

~~~dax
Conversion Rate % =
DIVIDE ( [Converted Orders], [Eligible Orders] )
~~~

Không tạo một cột tỷ lệ rồi lấy AVERAGE một cách máy móc nếu KPI cần tỷ lệ tổng có trọng số theo mẫu số.

### 8.1. Khi nào cần trung bình tỷ lệ theo đơn vị?

Một số báo cáo thật sự muốn mỗi cửa hàng có trọng số ngang nhau, bất kể quy mô. Khi đó có thể dùng AVERAGEX trên các cửa hàng có tỷ lệ hợp lệ:

~~~dax
Average Store Conversion Rate % =
AVERAGEX (
    FILTER (
        VALUES ( DimStore[StoreKey] ),
        NOT ISBLANK ( [Conversion Rate %] )
    ),
    [Conversion Rate %]
)
~~~

Measure này trả trung bình không trọng số của tỷ lệ từng cửa hàng có giá trị. Đây là KPI khác với Conversion Rate % toàn doanh nghiệp. Đặt tên rõ để người dùng không nhầm.

## 9. Phân biệt mẫu số bằng 0 với mẫu số bị thiếu

Một measure mẫu số có thể trả về:

- 0 vì đã có bản ghi nhưng tổng giá trị bằng 0.
- BLANK vì không có bản ghi trong ngữ cảnh.
- BLANK vì logic DAX chủ động trả về BLANK.
- 0 vì một bước xử lý đã thay dữ liệu thiếu bằng 0.

Những trường hợp này không nhất thiết có cùng ý nghĩa. Nếu báo cáo cần phân biệt, hãy tạo measure trạng thái hoặc kiểm tra dữ liệu nguồn.

Ví dụ:

~~~dax
Eligible Orders Status =
VAR Denominator = [Eligible Orders]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( Denominator ), "NO_DATA",
        Denominator = 0, "ZERO_DENOMINATOR",
        "HAS_DENOMINATOR"
    )
~~~

Dùng ISBLANK để kiểm tra BLANK trước khi so sánh với 0. Một số phép so sánh DAX có thể chuyển đổi ngầm giữa BLANK và giá trị số, vì vậy không nên dựa vào một điều kiện duy nhất nếu cần phân biệt hai trạng thái.

### 9.1. Không để DIVIDE che mất lỗi dữ liệu

Giả sử Sales Target bằng 0 vì người quản lý chưa nhập mục tiêu. DIVIDE trả BLANK là hành vi an toàn cho phép tính, nhưng không thông báo vì sao mẫu số bằng 0.

Hãy bổ sung kiểm soát:

- Đếm số cửa hàng chưa có mục tiêu.
- Đếm số cửa hàng có mục tiêu bằng 0.
- Đối chiếu số cửa hàng phải được giao mục tiêu với số cửa hàng có mục tiêu.
- Hiển thị trạng thái dữ liệu bên cạnh tỷ lệ.

Một measure BLANK không phải là bằng chứng dữ liệu sạch.

## 10. Dùng biến VAR để công thức dễ đọc

Với công thức đơn giản, có thể gọi trực tiếp các measure. Khi logic có nhiều điều kiện, dùng VAR:

~~~dax
Conversion Rate % =
VAR Converted = [Converted Orders]
VAR Eligible = [Eligible Orders]
RETURN
    DIVIDE ( Converted, Eligible )
~~~

Nếu cần phân biệt mẫu số thiếu và bằng 0:

~~~dax
Conversion Rate with Status Policy =
VAR Converted = [Converted Orders]
VAR Eligible = [Eligible Orders]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( Eligible ), BLANK (),
        Eligible = 0, BLANK (),
        DIVIDE ( Converted, Eligible )
    )
~~~

Ví dụ này vẫn trả BLANK cho cả mẫu số thiếu và bằng 0, nhưng cấu trúc giúp người viết thêm logic hoặc comment cho từng trường hợp. Nếu hai trường hợp cần hiển thị khác nhau, hãy tạo thêm measure trạng thái; không ép một measure tỷ lệ số trả về text.

## 11. Vì sao nên giữ measure tỷ lệ ở dạng số?

Không nên dùng FORMAT chỉ để biến tỷ lệ thành chuỗi phần trăm:

~~~dax
Conversion Rate Text =
FORMAT ( [Conversion Rate %], "0.0%" )
~~~

FORMAT trả về text. Khi đó:

- Visual có thể sắp xếp theo chữ thay vì theo giá trị số.
- Không thể dùng measure như một số trong phép tính khác.
- Conditional formatting và trục số có thể không hoạt động như mong đợi.

Nên giữ measure số:

~~~dax
Conversion Rate % =
DIVIDE ( [Converted Orders], [Eligible Orders] )
~~~

Sau đó đặt Format = Percentage và điều chỉnh decimal places trong model.

Nếu cần thông báo “Không có dữ liệu”, tạo measure nhãn riêng:

~~~dax
Conversion Rate Status =
VAR Eligible = [Eligible Orders]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( Eligible ), "Chưa có dữ liệu mẫu số",
        Eligible = 0, "Mẫu số bằng 0",
        "Đã tính được tỷ lệ"
    )
~~~

Có thể đặt measure trạng thái trong tooltip hoặc cột thông tin của bảng. Measure tỷ lệ vẫn giữ kiểu số để dùng trong chart và tính toán.

## 12. Các ví dụ tỷ lệ thường dùng trong BI

### 12.1. Tỷ lệ chuyển đổi

~~~dax
Converted Orders =
CALCULATE (
    DISTINCTCOUNT ( FactOrders[OrderID] ),
    KEEPFILTERS ( FactOrders[IsEligible] = TRUE () ),
    KEEPFILTERS ( FactOrders[Status] = "CONVERTED" )
)
~~~

~~~dax
Eligible Orders =
CALCULATE (
    DISTINCTCOUNT ( FactOrders[OrderID] ),
    KEEPFILTERS ( FactOrders[IsEligible] = TRUE () )
)
~~~

~~~dax
Conversion Rate % =
DIVIDE ( [Converted Orders], [Eligible Orders] )
~~~

Nếu có đơn đủ điều kiện nhưng không có đơn chuyển đổi, kết quả là 0%. Nếu không có đơn đủ điều kiện, kết quả là BLANK theo mặc định.

### 12.2. Biên lợi nhuận

~~~dax
Net Sales =
SUM ( FactSales[NetSalesVND] )
~~~

~~~dax
Gross Profit =
[Net Sales] - SUM ( FactSales[COGSVND] )
~~~

~~~dax
Gross Margin % =
DIVIDE ( [Gross Profit], [Net Sales] )
~~~

Nếu doanh thu bằng 0, biên lợi nhuận không được tự động xem là 0%. Cần xem đó là kỳ không phát sinh doanh thu hay dữ liệu doanh thu bị thiếu. Nếu doanh thu âm do trả hàng/điều chỉnh, cần xác minh định nghĩa KPI và cách diễn giải tỷ lệ âm.

### 12.3. Tỷ lệ hàng trả

~~~dax
Returned Quantity =
CALCULATE (
    SUM ( FactSales[Quantity] ),
    FactSales[LineStatus] = "RETURNED"
)
~~~

~~~dax
Sold Quantity =
CALCULATE (
    SUM ( FactSales[Quantity] ),
    FactSales[LineStatus] = "SOLD"
)
~~~

~~~dax
Return Rate % =
DIVIDE ( [Returned Quantity], [Sold Quantity] )
~~~

Nếu không có số lượng bán trong kỳ, mẫu số bằng 0 và tỷ lệ trả hàng để BLANK theo mặc định. Nếu có bán nhưng không có hàng trả, tỷ lệ là 0%.

### 12.4. Tỷ lệ đạt mục tiêu

~~~dax
Sales Attainment % =
DIVIDE ( [Actual Sales], [Sales Target] )
~~~

Nếu chưa được giao mục tiêu, không thể diễn giải tỷ lệ đạt. Tạo thêm measure trạng thái mục tiêu để phân biệt “chưa có mục tiêu” với “mục tiêu bằng 0”.

## 13. Kiểm tra measure trên visual

Sau khi tạo measure, kiểm tra ít nhất các trường hợp sau:

| Trường hợp kiểm thử | Tử số | Mẫu số | Kết quả mong đợi khi dùng DIVIDE mặc định |
|---|---:|---:|---|
| Có dữ liệu bình thường | 25 | 100 | 25%. |
| Không có kết quả nhưng có cơ hội | 0 | 100 | 0%. |
| Không có cơ hội | 0 | 0 | BLANK. |
| Không có mẫu số trong ngữ cảnh | 0 | BLANK | BLANK. |
| Mẫu số âm | 10 | -100 | -10%, nếu định nghĩa KPI cho phép. |

### 13.1. Kiểm tra theo cấp tổng hợp

Đặt measure vào:

- Card cho toàn doanh nghiệp.
- Matrix theo cửa hàng.
- Matrix theo tháng và cửa hàng.
- Line chart theo thời gian.
- Slicer trạng thái, kênh, sản phẩm và khu vực.

Xác minh:

- Dòng có mẫu số bằng 0 có hiển thị đúng chính sách không?
- Cửa hàng không có dữ liệu có bị biến thành 0% ngoài ý muốn không?
- Total có tính lại theo tổng tử số/tổng mẫu số không?
- Bộ lọc có làm mẫu số thay đổi đúng định nghĩa không?
- Có trường hợp tỷ lệ vượt 100% hoặc âm bất thường cần điều tra không?

### 13.2. Kiểm tra bằng bảng dữ liệu nhỏ

Có thể tạo bảng kiểm thử tạm trong Power BI hoặc dùng dữ liệu mẫu đã biết. So sánh kết quả DAX với phép tính thủ công cho từng trường hợp. Sau khi xác nhận, xóa hoặc không Load bảng thử nghiệm khỏi semantic model chính thức.

## 14. Lỗi thường gặp khi dùng DIVIDE

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Tất cả ô không có mẫu số hiển thị 0% | Đã truyền alternate result 0 hoặc dùng COALESCE. | Xác nhận chính sách KPI; bỏ tham số thứ ba nếu cần BLANK. |
| Tỷ lệ 0% bị hiểu là không có dữ liệu | Đang dùng BLANK cho trường hợp tử số bằng 0 dù mẫu số dương. | Kiểm tra tử số; nếu có mẫu số và tử số bằng 0, giữ 0%. |
| Tổng tỷ lệ không bằng trung bình các cửa hàng | Measure được tính lại ở total context. | Xác định KPI là ratio-of-sums hay average-of-ratios. |
| Tỷ lệ đạt mục tiêu trống | Mục tiêu bằng 0/BLANK hoặc không có bản ghi mục tiêu. | Kiểm tra Sales Target và measure trạng thái mục tiêu. |
| Tỷ lệ vượt 100% | Tử số không phải tập con của mẫu số, grain khác nhau hoặc dữ liệu trùng. | Kiểm tra định nghĩa, khóa và filter context. |
| Tỷ lệ hiển thị 2.500% thay vì 25% | Nhân 100 trong DAX rồi lại định dạng Percentage. | Bỏ phép nhân 100; thông thường giữ số thập phân và dùng Percentage. |
| Không thể dùng measure trong chart số | Đã dùng FORMAT và trả về text. | Giữ measure số, đặt format ở model; tạo measure nhãn riêng. |
| Không biết mẫu số bằng 0 do đâu | Chỉ có measure DIVIDE, không có kiểm tra dữ liệu. | Tạo measure trạng thái và kiểm soát số dòng nguồn. |
| Average thấp bất thường | BLANK đã bị chuyển thành 0 trước AVERAGEX. | Kiểm tra COALESCE/alternate result và chính sách loại BLANK. |

## 15. Bài tập độc lập: chọn cách hiển thị khi mẫu số bằng 0

Một doanh nghiệp theo dõi tỷ lệ chuyển đổi đơn hàng theo cửa hàng trong tháng 12/2026. Định nghĩa:

- Tử số: số đơn có trạng thái CONVERTED.
- Mẫu số: số đơn có IsEligible = TRUE.
- Tỷ lệ = tử số / mẫu số.
- Nếu không có đơn đủ điều kiện, tỷ lệ không áp dụng và hiển thị BLANK.
- Nếu có đơn đủ điều kiện nhưng không có đơn chuyển đổi, tỷ lệ hiển thị 0%.

Dữ liệu:

| Store | Converted Orders | Eligible Orders |
|---|---:|---:|
| HN | 25 | 100 |
| DN | 0 | 50 |
| CT | 0 | 0 |
| AG | 12 | 40 |

### 15.1. Yêu cầu

1. Viết measure Conversion Rate % bằng DIVIDE.
2. Xác định tỷ lệ từng cửa hàng.
3. Giải thích vì sao DN là 0% nhưng CT là BLANK.
4. Tính tỷ lệ tổng doanh nghiệp theo ratio-of-sums.
5. Tính trung bình không trọng số của các cửa hàng có mẫu số dương.
6. Viết phiên bản measure dùng alternate result 0 và nêu rủi ro.
7. Nêu cách hiển thị thông báo khi mẫu số bằng 0 mà vẫn giữ measure tỷ lệ dạng số.

### 15.2. Đáp án tự đối chiếu

Measure:

~~~dax
Conversion Rate % =
DIVIDE ( [Converted Orders], [Eligible Orders] )
~~~

Kết quả theo cửa hàng:

| Store | Tỷ lệ |
|---|---:|
| HN | 25% |
| DN | 0% |
| CT | BLANK |
| AG | 30% |

Tỷ lệ tổng:

\[
\frac{25+0+0+12}{100+50+0+40}
=\frac{37}{190}
\approx 19,47\%
\]

Trung bình không trọng số của ba cửa hàng có mẫu số dương:

\[
\frac{25\%+0\%+30\%}{3}
\approx 18,33\%
\]

Hai kết quả khác nhau vì một bên tính tỷ lệ trên toàn bộ đơn đủ điều kiện, một bên coi mỗi cửa hàng có dữ liệu là một đơn vị trọng số ngang nhau.

Phiên bản hiển thị 0 khi mẫu số bằng 0:

~~~dax
Conversion Rate (Zero Alternate) =
DIVIDE ( [Converted Orders], [Eligible Orders], 0 )
~~~

Khi dùng phiên bản này, CT sẽ hiển thị 0%. Người xem có thể hiểu nhầm rằng CT có cơ hội nhưng không chuyển đổi. Chỉ dùng nếu chính sách KPI đã quy định như vậy.

Measure trạng thái:

~~~dax
Conversion Rate Status =
VAR Eligible = [Eligible Orders]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( Eligible ), "Không có dữ liệu mẫu số",
        Eligible = 0, "Không có đơn đủ điều kiện",
        "Có thể tính tỷ lệ"
    )
~~~

Đưa measure trạng thái vào tooltip hoặc bảng cạnh tỷ lệ. Không đổi measure số thành text chỉ để hiển thị lời giải thích.

## 16. Checklist trước khi công bố measure tỷ lệ

- [ ] Đã định nghĩa rõ tử số và mẫu số.
- [ ] Tử số và mẫu số có cùng grain và phạm vi nghiệp vụ.
- [ ] Đã xác định trường hợp tử số bằng 0, mẫu số bằng 0 và mẫu số BLANK.
- [ ] Đã chọn BLANK, 0 hoặc trạng thái Không áp dụng theo chính sách KPI.
- [ ] Dùng DIVIDE cho phép chia có thể gặp mẫu số bằng 0.
- [ ] AlternateResult là hằng số và đã được phê duyệt.
- [ ] Không dùng COALESCE để thay mọi BLANK thành 0 khi chưa xác định ý nghĩa.
- [ ] Measure tỷ lệ giữ kiểu số, không dùng FORMAT làm mất kiểu số.
- [ ] Đã định dạng Percentage và chọn số chữ số thập phân.
- [ ] Không nhân 100 nếu đã dùng định dạng Percentage.
- [ ] Đã kiểm tra tỷ lệ ở cấp dòng, cửa hàng, tháng và tổng doanh nghiệp.
- [ ] Đã xác định total là ratio-of-sums hay average-of-ratios.
- [ ] Có measure trạng thái nếu mẫu số bằng 0 cần được giải thích.
- [ ] Đã kiểm tra dữ liệu mục tiêu/đối tượng đo bị thiếu.
- [ ] Đã kiểm tra tỷ lệ vượt 100%, âm hoặc bất thường.
- [ ] Tooltip/nhãn hiển thị giúp người dùng hiểu BLANK khác 0.

## 17. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Microsoft hiện hành khi viết và kiểm tra DAX:

1. [DIVIDE function (DAX)](https://learn.microsoft.com/dax/divide-function-dax) — cú pháp, tham số và alternate result.
2. [BLANK function (DAX)](https://learn.microsoft.com/dax/blank-function-dax) — biểu diễn giá trị trống trong DAX.
3. [ISBLANK function (DAX)](https://learn.microsoft.com/dax/isblank-function-dax) — kiểm tra giá trị BLANK.
4. [COALESCE function (DAX)](https://learn.microsoft.com/dax/coalesce-function-dax) — trả về biểu thức đầu tiên không BLANK.
5. [AVERAGEX function (DAX)](https://learn.microsoft.com/dax/averagex-function-dax) — tính trung bình của biểu thức trên một bảng.
6. [DAX overview](https://learn.microsoft.com/dax/dax-overview) — tổng quan ngôn ngữ DAX và cách sử dụng trong mô hình dữ liệu.

**Ghi nhớ:** DIVIDE giúp phép chia an toàn khi mẫu số bằng 0 hoặc BLANK, nhưng không thể tự quyết định ý nghĩa KPI. Có mẫu số dương và tử số bằng 0 thường là 0%; không có mẫu số thường là BLANK hoặc Không áp dụng. Hãy giữ measure ở dạng số, định dạng phần trăm trong model, kiểm tra mẫu số và đối soát kết quả ở cả cấp chi tiết lẫn tổng trước khi công bố báo cáo.
