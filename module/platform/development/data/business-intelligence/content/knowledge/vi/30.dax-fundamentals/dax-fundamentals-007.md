# Dùng IF và SWITCH để phân loại chỉ số theo ngưỡng nghiệp vụ

Cuối tháng, quản lý vùng cần biết chi nhánh nào đã đạt mục tiêu doanh thu, chi nhánh nào đang ở sát ngưỡng và chi nhánh nào cần hành động. Một con số doanh thu đơn lẻ chưa trả lời được câu hỏi đó. Báo cáo cần áp dụng cùng một bộ ngưỡng cho từng chi nhánh, từng tháng và từng lựa chọn bộ lọc; khi người dùng đổi kỳ hoặc chọn một vùng, nhãn đánh giá phải được tính lại theo dữ liệu đang hiển thị.

Trong chương **DAX cơ bản** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn dùng IF và SWITCH để chuyển một chỉ số thành nhãn nghiệp vụ. Người học sẽ xây measure tỷ lệ thực hiện mục tiêu, phân loại bằng IF cho điều kiện đơn giản, dùng SWITCH(TRUE()) cho nhiều khoảng ngưỡng và dùng SWITCH thông thường để ánh xạ mã trạng thái. Bài học cũng giải thích thứ tự điều kiện, cách xử lý BLANK, mục tiêu bằng 0, ngữ cảnh bộ lọc và cách kiểm tra kết quả trước khi đưa nhãn lên dashboard.

> **Nguyên tắc:** Ngưỡng phải xuất phát từ quy định nghiệp vụ, có đơn vị và biên so sánh rõ ràng. DAX chỉ thực thi quy tắc đã thống nhất; một nhãn đẹp nhưng dùng sai ngưỡng hoặc che dữ liệu thiếu vẫn dẫn tới quyết định sai.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của IF, SWITCH và SWITCH(TRUE()) trong DAX.
2. Xác định khi nào nên dùng measure và khi nào cần calculated column.
3. Tạo measure doanh thu, mục tiêu và tỷ lệ thực hiện mục tiêu.
4. Phân loại KPI theo nhiều ngưỡng có thứ tự ưu tiên.
5. Ánh xạ mã trạng thái sang nhãn dễ hiểu bằng SWITCH.
6. Xử lý trường hợp thiếu doanh thu, thiếu mục tiêu hoặc mục tiêu bằng 0.
7. Phân biệt BLANK với số 0 và tránh gộp các trường hợp khác nhau vào cùng một nhãn.
8. Kiểm tra các giá trị nằm đúng tại biên ngưỡng.
9. Dùng nhãn phân loại trong Card, Table, Matrix và Conditional Formatting.

## 2. Tình huống và dữ liệu thực hành

Một doanh nghiệp bán lẻ theo dõi tỷ lệ hoàn thành mục tiêu doanh thu theo chi nhánh trong tháng. Bộ phận kinh doanh đã thống nhất bốn mức đánh giá:

| Tỷ lệ thực hiện mục tiêu | Nhãn nghiệp vụ |
|---|---|
| Từ **110% trở lên** | Vượt xa mục tiêu |
| Từ **100% đến dưới 110%** | Đạt mục tiêu |
| Từ **90% đến dưới 100%** | Cần theo dõi |
| Dưới **90%** | Chưa đạt mục tiêu |

Quy ước biên:

- Đúng 110% thuộc nhóm **Vượt xa mục tiêu**.
- Đúng 100% thuộc nhóm **Đạt mục tiêu**.
- Đúng 90% thuộc nhóm **Cần theo dõi**.
- Dưới 90% thuộc nhóm **Chưa đạt mục tiêu**.

Các tỷ lệ được lưu trong DAX dưới dạng số thập phân: 110% là 1.10, 100% là 1.00, 90% là 0.90. Khi hiển thị, định dạng measure là Percentage để người dùng nhìn thấy phần trăm.

### 2.1. Mô hình dữ liệu tối thiểu

Ví dụ sử dụng các bảng:

| Bảng | Độ hạt | Trường chính |
|---|---|---|
| **DimBranch** | Một dòng cho mỗi chi nhánh | BranchKey, BranchName |
| **DimMonth** | Một dòng cho mỗi tháng báo cáo | MonthKey, MonthName |
| **FactSales** | Một dòng cho mỗi dòng bán hàng | SalesLineKey, BranchKey, MonthKey, NetSalesVND, OrderStatus |
| **FactTarget** | Một dòng cho mỗi chi nhánh và tháng | BranchKey, MonthKey, TargetVND |

DimBranch và DimMonth lọc cả FactSales lẫn FactTarget qua các quan hệ một–nhiều. FactTarget phải có tối đa một mục tiêu cho mỗi cặp BranchKey–MonthKey trong ví dụ này. Nếu mục tiêu có nhiều phiên bản hoặc nhiều loại KPI, cần bổ sung khóa và quy tắc chọn mục tiêu trước khi viết measure.

~~~mermaid
flowchart TD
    B["DimBranch"] -->|"1 : *"| S["FactSales"]
    B -->|"1 : *"| T["FactTarget"]
    M["DimMonth"] -->|"1 : *"| S
    M -->|"1 : *"| T
~~~

Hai bảng fact cùng nhận bộ lọc từ dimension dùng chung. Không nối FactSales trực tiếp với FactTarget theo BranchKey vì cả hai có thể có nhiều dòng cho một chi nhánh qua các kỳ hoặc các giao dịch.

### 2.2. Dữ liệu tổng hợp để đối chiếu

Sau khi áp dụng bộ lọc tháng và chi nhánh, số liệu minh họa:

| Chi nhánh | Doanh thu hoàn tất | Mục tiêu | Tỷ lệ thực hiện |
|---|---:|---:|---:|
| HCM | 1.150.000.000 | 1.000.000.000 | 115% |
| Hà Nội | 1.020.000.000 | 1.000.000.000 | 102% |
| Đà Nẵng | 920.000.000 | 1.000.000.000 | 92% |
| Cần Thơ | 750.000.000 | 1.000.000.000 | 75% |
| Hải Phòng | 400.000.000 | 0 | Không xác định |
| Vũng Tàu | *(không có dữ liệu)* | 1.000.000.000 | Không xác định |

Hải Phòng có mục tiêu bằng 0 nên không thể tính tỷ lệ thực hiện bằng phép chia thông thường. Vũng Tàu có mục tiêu nhưng chưa có dòng doanh thu hoàn tất trong kỳ. Hai trường hợp này cần nhãn riêng, không nên tự động xếp vào nhóm chưa đạt.

## 3. Tạo các measure nền

Trước khi phân loại, cần tạo measure số liệu gốc. Các ví dụ giả định quan hệ DimBranch/DimMonth với hai bảng fact đã hoạt động đúng.

### 3.1. Doanh thu hoàn tất

~~~dax
Sales Revenue =
CALCULATE (
    SUM ( FactSales[NetSalesVND] ),
    FactSales[OrderStatus] = "COMPLETED"
)
~~~

Measure chỉ cộng các dòng có OrderStatus = COMPLETED. Bộ lọc chi nhánh và tháng từ dimension vẫn được áp dụng.

Nếu người dùng cần slicer theo OrderStatus và muốn bộ lọc đó giao với điều kiện COMPLETED, có thể dùng KEEPFILTERS:

~~~dax
Sales Revenue (Keep Status Filter) =
CALCULATE (
    SUM ( FactSales[NetSalesVND] ),
    KEEPFILTERS (
        FactSales[OrderStatus] = "COMPLETED"
    )
)
~~~

CALCULATE với biểu thức lọc trực tiếp trên OrderStatus có thể thay thế bộ lọc hiện có trên cùng cột; KEEPFILTERS yêu cầu giao với bộ lọc hiện tại. Chọn cách phù hợp với thiết kế slicer của báo cáo.

### 3.2. Mục tiêu doanh thu

~~~dax
Revenue Target =
SUM ( FactTarget[TargetVND] )
~~~

Trong ví dụ, mỗi chi nhánh có một mục tiêu cho mỗi tháng. Nếu FactTarget có nhiều bản ghi cho cùng BranchKey–MonthKey do lưu lịch sử điều chỉnh, cần chọn phiên bản có hiệu lực hoặc được phê duyệt trước; không cộng tất cả phiên bản mục tiêu.

### 3.3. Tỷ lệ thực hiện mục tiêu

~~~dax
Achievement Rate =
DIVIDE (
    [Sales Revenue],
    [Revenue Target]
)
~~~

DIVIDE trả BLANK khi mẫu số bằng 0 hoặc không có giá trị, trừ khi chỉ định kết quả thay thế. Ở đây để trống giúp phân biệt trường hợp không tính được tỷ lệ với tỷ lệ bằng 0%.

Đặt định dạng measure Percentage với một hoặc hai chữ số thập phân. Không nhân kết quả với 100 trong measure nếu đã dùng định dạng Percentage.

## 4. Dùng IF cho điều kiện đơn giản

IF kiểm tra một biểu thức logic và trả một giá trị khi điều kiện đúng, một giá trị khác khi điều kiện sai.

### 4.1. Cú pháp

~~~dax
IF (
    <logical_test>,
    <value_if_true>,
    <value_if_false>
)
~~~

Ví dụ:

~~~dax
Sales Target Flag =
IF (
    [Sales Revenue] >= [Revenue Target],
    "Đạt mục tiêu",
    "Chưa đạt mục tiêu"
)
~~~

Measure này ngắn, nhưng chưa xử lý mục tiêu bằng 0 hoặc thiếu doanh thu. Nếu Revenue Target là 0, doanh thu không âm có thể bị gắn nhãn đạt dù tỷ lệ thực hiện không có ý nghĩa. Nếu doanh thu là BLANK, điều kiện so sánh cũng có thể cho kết quả không phù hợp với ý nghĩa báo cáo.

### 4.2. IF có kiểm tra dữ liệu trước

~~~dax
Sales Target Flag (Checked) =
VAR Actual = [Sales Revenue]
VAR Target = [Revenue Target]
RETURN
    IF (
        ISBLANK ( Target ) || Target <= 0,
        "Chưa có mục tiêu hợp lệ",
        IF (
            ISBLANK ( Actual ),
            "Chưa có dữ liệu",
            IF (
                Actual >= Target,
                "Đạt mục tiêu",
                "Chưa đạt mục tiêu"
            )
        )
    )
~~~

Đọc theo thứ tự:

1. Nếu mục tiêu trống hoặc không dương, chưa thể đánh giá.
2. Nếu mục tiêu hợp lệ nhưng chưa có doanh thu, trả nhãn chưa có dữ liệu.
3. Nếu đã có cả hai số liệu, so sánh doanh thu với mục tiêu.

Các nhánh trả về đều là text. Trong một measure phân loại, nên giữ kiểu dữ liệu đầu ra nhất quán giữa các nhánh.

### 4.3. Khi nào nên dùng IF?

Dùng IF khi:

- Chỉ có hai trạng thái nghiệp vụ.
- Có một điều kiện đúng/sai rõ ràng.
- Có một vài điều kiện lồng nhau và người đọc vẫn dễ theo dõi.

Khi số mức tăng lên, nhiều IF lồng nhau làm khó kiểm tra thứ tự và biên. Lúc đó SWITCH(TRUE()) thường dễ đọc hơn.

## 5. Dùng SWITCH(TRUE()) cho nhiều ngưỡng

SWITCH(TRUE()) là mẫu phổ biến để kiểm tra nhiều điều kiện theo thứ tự. Mỗi điều kiện được đánh giá lần lượt; nhánh đầu tiên có kết quả TRUE sẽ được trả về.

### 5.1. Measure phân loại tỷ lệ thực hiện

~~~dax
Revenue Performance Label =
VAR Actual = [Sales Revenue]
VAR Target = [Revenue Target]
VAR Rate = [Achievement Rate]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( Target ) || Target <= 0,
            "Chưa có mục tiêu hợp lệ",
        ISBLANK ( Actual ),
            "Chưa có dữ liệu",
        Rate >= 1.10,
            "Vượt xa mục tiêu",
        Rate >= 1.00,
            "Đạt mục tiêu",
        Rate >= 0.90,
            "Cần theo dõi",
        "Chưa đạt mục tiêu"
    )
~~~

TRUE() làm giá trị so sánh chung. Mỗi cặp tiếp theo là điều kiện và kết quả tương ứng. Giá trị cuối cùng là nhánh mặc định khi không điều kiện nào đúng.

### 5.2. Vì sao phải xếp ngưỡng từ cao xuống thấp?

Với các điều kiện:

~~~dax
SWITCH (
    TRUE (),
    Rate >= 0.90, "Cần theo dõi",
    Rate >= 1.00, "Đạt mục tiêu",
    Rate >= 1.10, "Vượt xa mục tiêu",
    "Chưa đạt mục tiêu"
)
~~~

Rate = 1.15 thỏa ngay điều kiện Rate >= 0.90, nên kết quả là **Cần theo dõi**. Hai nhánh phía sau không được xét. Đây là lỗi thứ tự điều kiện.

Sắp xếp từ ngưỡng cao xuống thấp:

1. Rate >= 1.10.
2. Rate >= 1.00.
3. Rate >= 0.90.
4. Mặc định dưới 0.90.

Khi dùng khoảng có cả cận dưới và cận trên, viết rõ cả hai phía, ví dụ Rate >= 1.00 && Rate < 1.10. Tuy nhiên với các ngưỡng liên tiếp, kiểm tra từ cao xuống thấp thường ngắn và ít lặp hơn.

### 5.3. Bảng kiểm thử các ngưỡng

| Tỷ lệ | Kết quả mong đợi | Lý do |
|---:|---|---|
| 125% | Vượt xa mục tiêu | Lớn hơn 110%. |
| 110% | Vượt xa mục tiêu | Chạm đúng ngưỡng 110%. |
| 109,99% | Đạt mục tiêu | Dưới 110%, nhưng từ 100% trở lên. |
| 100% | Đạt mục tiêu | Chạm đúng ngưỡng 100%. |
| 99,99% | Cần theo dõi | Dưới 100%, nhưng từ 90% trở lên. |
| 90% | Cần theo dõi | Chạm đúng ngưỡng 90%. |
| 89,99% | Chưa đạt mục tiêu | Dưới 90%. |
| 0% | Chưa đạt mục tiêu | Có mục tiêu hợp lệ nhưng doanh thu bằng 0. |

Các giá trị ở đúng biên rất quan trọng. Chỉ kiểm tra một ví dụ ở giữa mỗi khoảng có thể bỏ sót lỗi dùng > thay cho >= hoặc sắp xếp sai điều kiện.

### 5.4. Kết quả trên dữ liệu chi nhánh

| Chi nhánh | Tỷ lệ | Revenue Performance Label |
|---|---:|---|
| HCM | 115% | Vượt xa mục tiêu |
| Hà Nội | 102% | Đạt mục tiêu |
| Đà Nẵng | 92% | Cần theo dõi |
| Cần Thơ | 75% | Chưa đạt mục tiêu |
| Hải Phòng | BLANK | Chưa có mục tiêu hợp lệ |
| Vũng Tàu | BLANK | Chưa có dữ liệu |

Hai dòng cuối được phân biệt bởi các điều kiện kiểm tra Target và Actual trước khi xét Rate.

## 6. Dùng SWITCH để ánh xạ mã trạng thái

Không phải mọi phân loại đều dựa trên ngưỡng số. Khi cần ánh xạ một mã sang nhãn, dùng SWITCH với biểu thức đầu vào và các giá trị cần so sánh.

### 6.1. Cú pháp

~~~dax
SWITCH (
    <expression>,
    <value1>, <result1>,
    <value2>, <result2>,
    ...,
    <else>
)
~~~

### 6.2. Ánh xạ mã trạng thái đơn hàng

Giả sử bảng DimOrderStatus chứa mã trạng thái:

| StatusCode | Ý nghĩa |
|---|---|
| COMPLETED | Hoàn tất |
| PENDING | Đang xử lý |
| CANCELLED | Đã hủy |
| RETURNED | Đã hoàn trả |

Tạo measure:

~~~dax
Order Status Label =
VAR StatusCode =
    SELECTEDVALUE (
        DimOrderStatus[StatusCode],
        "MULTIPLE_OR_NONE"
    )
RETURN
    SWITCH (
        StatusCode,
        "COMPLETED", "Hoàn tất",
        "PENDING", "Đang xử lý",
        "CANCELLED", "Đã hủy",
        "RETURNED", "Đã hoàn trả",
        "MULTIPLE_OR_NONE", "Nhiều trạng thái hoặc chưa chọn",
        "Trạng thái khác"
    )
~~~

SELECTEDVALUE trả về mã khi ngữ cảnh có đúng một giá trị phân biệt. Nếu không có giá trị duy nhất, nó trả chuỗi thay thế MULTIPLE_OR_NONE. Nhánh cuối của SWITCH xử lý mã chưa có trong danh sách.

### 6.3. SWITCH thông thường và SWITCH(TRUE()) khác nhau

| Cách viết | Dùng khi | Ví dụ |
|---|---|---|
| SWITCH(expression, value, result, ...) | So sánh một biểu thức với các giá trị cụ thể. | COMPLETED → Hoàn tất. |
| SWITCH(TRUE(), condition, result, ...) | Kiểm tra nhiều biểu thức logic hoặc khoảng số. | Rate >= 1.10 → Vượt xa. |

Không dùng SWITCH thông thường với các điều kiện khoảng như Rate >= 1.10 đặt vào vị trí value, vì SWITCH dạng này so sánh kết quả expression với từng value, không tự đánh giá từng value như một điều kiện độc lập.

## 7. Xử lý BLANK, số 0 và mục tiêu không hợp lệ

Trong DAX, BLANK() không đồng nghĩa với số 0. Cần quyết định ý nghĩa nghiệp vụ của từng trường hợp trước khi gắn nhãn.

### 7.1. Các tình huống khác nhau

| Doanh thu | Mục tiêu | Tỷ lệ với DIVIDE | Cách hiểu |
|---:|---:|---:|---|
| 0 | 1.000.000 | 0% | Có mục tiêu và doanh thu bằng 0. |
| 500.000 | 0 | BLANK | Không thể chia cho mục tiêu bằng 0. |
| 500.000 | BLANK | BLANK | Chưa có mục tiêu. |
| BLANK | 1.000.000 | BLANK | Chưa có doanh thu trong ngữ cảnh. |
| 500.000 | 1.000.000 | 50% | Tỷ lệ hợp lệ. |

Nếu thay Achievement Rate bằng COALESCE(Achievement Rate, 0) ngay trong logic phân loại, ba tình huống không tính được tỷ lệ có thể bị gộp thành 0% và bị gắn nhãn Chưa đạt mục tiêu. Chỉ dùng COALESCE khi quy tắc nghiệp vụ xác nhận BLANK có nghĩa là 0.

### 7.2. Thứ tự kiểm tra dữ liệu

Trong measure Revenue Performance Label:

1. Kiểm tra Target trống hoặc <= 0.
2. Kiểm tra Actual trống.
3. Sau đó mới so sánh Rate với các ngưỡng.

Thứ tự này tạo ra nhãn giải thích được. Nếu muốn ưu tiên thông báo thiếu doanh thu trước thiếu mục tiêu, có thể đảo hai điều kiện đầu, nhưng phải thống nhất với người dùng báo cáo.

### 7.3. Không thay dữ liệu thiếu bằng 0 trong bảng nguồn chỉ để đơn giản hóa DAX

Nếu nguồn không có dòng bán hàng, để measure phản ánh BLANK có thể giúp phân biệt:

- Không phát sinh giao dịch.
- Có giao dịch nhưng doanh thu thực bằng 0.
- Dữ liệu chưa được nạp.

Nếu doanh nghiệp muốn xem chi nhánh không phát sinh là 0, có thể tạo measure hiển thị riêng:

~~~dax
Sales Revenue Display =
COALESCE (
    [Sales Revenue],
    0
)
~~~

Giữ measure nền Sales Revenue để dùng trong kiểm tra chất lượng và phân loại. Không mặc định dùng measure hiển thị thay cho measure nghiệp vụ.

## 8. Ngữ cảnh bộ lọc và measure phân loại

Measure được tính lại theo filter context của visual. Đây là điểm khiến measure phù hợp để phân loại KPI theo chi nhánh, tháng, vùng hoặc bộ lọc người dùng chọn.

### 8.1. Một measure, nhiều ngữ cảnh

Khi đặt DimBranch[BranchName] vào Rows của Matrix:

- Dòng HCM tính doanh thu và mục tiêu của HCM.
- Dòng Hà Nội tính doanh thu và mục tiêu của Hà Nội.
- Dòng Đà Nẵng tính doanh thu và mục tiêu của Đà Nẵng.
- Grand Total tính lại doanh thu và mục tiêu trong ngữ cảnh toàn bộ các chi nhánh đang chọn.

Revenue Performance Label không cộng các nhãn của từng chi nhánh. Nó đánh giá tỷ lệ thực hiện ở chính ngữ cảnh hiện tại.

### 8.2. Vì sao Grand Total có thể khác suy nghĩ cộng từng nhãn?

Giả sử hai chi nhánh:

| Chi nhánh | Doanh thu | Mục tiêu | Tỷ lệ |
|---|---:|---:|---:|
| A | 1.150.000 | 1.000.000 | 115% |
| B | 750.000 | 1.000.000 | 75% |
| **Tổng** | **1.900.000** | **2.000.000** | **95%** |

Chi nhánh A là Vượt xa mục tiêu; B là Chưa đạt mục tiêu. Nhưng Grand Total là 95%, nên nhãn tổng là **Cần theo dõi**. Measure tính tỷ lệ tổng bằng tổng doanh thu chia tổng mục tiêu, không lấy trung bình đơn giản của 115% và 75%.

### 8.3. Measure là kết quả động, không phải cột phân nhóm

Revenue Performance Label là measure text. Nó phù hợp để hiển thị trong Card, Table hoặc Matrix theo filter context. Measure không thể được dùng như một cột dimension thông thường để tạo trục phân loại hoặc slicer.

Nếu cần người dùng chọn một nhóm trạng thái trên slicer hoặc dùng nhóm làm trục biểu đồ, cần thiết kế bảng trạng thái rời (disconnected table) và measure đếm/tính KPI theo từng nhóm, hoặc tạo phân loại cố định ở cấp dòng nếu quy tắc thực sự không phụ thuộc ngữ cảnh.

### 8.4. Measure hay calculated column?

| Tiêu chí | Measure | Calculated column |
|---|---|---|
| Thời điểm tính | Khi visual truy vấn theo filter context | Khi refresh mô hình |
| Ngữ cảnh chính | Filter context | Row context tại từng dòng |
| Thay đổi khi chọn slicer | Có | Giá trị cột không tự thay đổi |
| Phù hợp | Phân loại KPI theo tháng/chi nhánh/vùng đang chọn | Phân loại cố định cho từng dòng giao dịch |
| Lưu trữ | Không lưu một kết quả cho từng dòng | Lưu giá trị trong mô hình, tăng kích thước dữ liệu |

Với tỷ lệ hoàn thành mục tiêu theo chi nhánh và tháng, dùng measure vì cả doanh thu và mục tiêu đều thay đổi theo filter context.

## 9. Ví dụ phân loại một KPI khác bằng ngưỡng

Ngoài KPI càng cao càng tốt như tỷ lệ hoàn thành doanh thu, có KPI càng thấp càng tốt, ví dụ tỷ lệ đơn giao trễ.

Giả sử doanh nghiệp quy định:

| Tỷ lệ giao trễ | Đánh giá |
|---|---|
| Dưới 2% | Tốt |
| Từ 2% đến dưới 5% | Cần theo dõi |
| Từ 5% trở lên | Rủi ro cao |

Measure nền:

~~~dax
Late Order Rate =
DIVIDE (
    [Late Orders],
    [Completed Orders]
)
~~~

Measure phân loại:

~~~dax
Late Delivery Label =
VAR Rate = [Late Order Rate]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( Rate ), "Chưa đủ dữ liệu",
        Rate >= 0.05, "Rủi ro cao",
        Rate >= 0.02, "Cần theo dõi",
        "Tốt"
    )
~~~

Với KPI càng thấp càng tốt, vẫn có thể sắp xếp các điều kiện theo thứ tự giảm dần để tránh nhánh rộng bắt trước nhánh hẹp. Các biên ở đây:

- 5% thuộc Rủi ro cao.
- 2% thuộc Cần theo dõi.
- Dưới 2% thuộc Tốt.

Không tái sử dụng ngưỡng doanh thu cho tỷ lệ giao trễ. Mỗi KPI cần định nghĩa riêng về chiều tốt/xấu, đơn vị, kỳ đo và ngưỡng.

## 10. Hiển thị kết quả trên dashboard

### 10.1. Table hoặc Matrix

Đưa các trường sau vào visual:

- Rows: DimBranch[BranchName].
- Values: [Sales Revenue], [Revenue Target], [Achievement Rate], [Revenue Performance Label].

Định dạng:

- Doanh thu và mục tiêu: VND, dấu phân tách hàng nghìn.
- Achievement Rate: Percentage.
- Revenue Performance Label: text.

### 10.2. Conditional Formatting

Có thể dùng nhãn hoặc measure số để tô màu:

~~~dax
Revenue Performance Color =
VAR Actual = [Sales Revenue]
VAR Target = [Revenue Target]
VAR Rate = [Achievement Rate]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( Target ) || Target <= 0, "#808080",
        ISBLANK ( Actual ), "#808080",
        Rate >= 1.10, "#16834A",
        Rate >= 1.00, "#3B8D5A",
        Rate >= 0.90, "#D49A22",
        "#C44747"
    )
~~~

Measure màu trả mã HEX. Trong Power BI, chọn Conditional formatting → Background color hoặc Font color → Format style = Field value → chọn [Revenue Performance Color]. Màu chỉ là tín hiệu phụ; luôn giữ nhãn chữ để báo cáo vẫn dễ hiểu khi in đen trắng hoặc với người khó phân biệt màu.

Nếu tổ chức có design system riêng, thay mã màu bằng bảng màu đã được phê duyệt.

### 10.3. Card tổng quan

Một Card có thể hiển thị:

- [Achievement Rate] ở ngữ cảnh tổng đang chọn.
- [Revenue Performance Label] để diễn giải.
- [Sales Revenue] và [Revenue Target] để người đọc kiểm tra căn cứ.

Không chỉ hiển thị nhãn mà ẩn số liệu nền. Người dùng cần biết vì sao một chi nhánh được xếp loại.

## 11. Lỗi thường gặp khi dùng IF và SWITCH

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đặt ngưỡng thấp trước ngưỡng cao trong SWITCH(TRUE()) | Nhánh rộng bắt trước, nhánh cao không bao giờ được chạy. | Sắp xếp ngưỡng theo thứ tự phù hợp, thường từ cao xuống thấp. |
| Dùng > thay vì >= ở biên đã thống nhất | Giá trị đúng ngưỡng rơi vào nhóm kế tiếp. | Kiểm thử giá trị ngay tại từng biên. |
| Không kiểm tra BLANK hoặc mục tiêu bằng 0 | Dữ liệu thiếu bị gắn nhãn như KPI thấp. | Kiểm tra Target và Actual trước khi xét tỷ lệ. |
| Dùng COALESCE(rate, 0) trong logic phân loại | Không phân biệt thiếu dữ liệu với 0%. | Chỉ thay BLANK bằng 0 khi nghiệp vụ cho phép. |
| Dùng SWITCH thường cho điều kiện khoảng | Biểu thức không được đánh giá như chuỗi điều kiện. | Dùng SWITCH(TRUE()). |
| Trả kiểu dữ liệu khác nhau giữa các nhánh | Measure khó định dạng hoặc gây lỗi kiểu. | Giữ kết quả cùng kiểu, ví dụ tất cả là text. |
| Dùng calculated column cho KPI phải đổi theo slicer | Nhãn không cập nhật theo kỳ/vùng đang chọn. | Dùng measure. |
| Dùng measure text làm slicer | Không thể dùng như dimension column thông thường. | Dùng bảng trạng thái rời và measure tương ứng. |
| Dùng trung bình tỷ lệ để tính Grand Total | Tổng KPI có thể sai trọng số. | Tính tổng tử số chia tổng mẫu số theo định nghĩa KPI. |
| Không xác định đơn vị ngưỡng | So sánh 90 với 0,90 có thể sai 100 lần. | Thống nhất tỷ lệ lưu dạng decimal và format Percentage. |
| Nhãn màu không có chữ | Khó hiểu khi in hoặc với người khó phân biệt màu. | Luôn hiển thị nhãn văn bản. |

## 12. Bài thực hành có đáp án

Một doanh nghiệp có các chi nhánh với doanh thu hoàn tất và mục tiêu trong tháng như sau. Tỷ lệ thực hiện được tính bằng doanh thu chia mục tiêu. Ngưỡng đã được phê duyệt: từ 110% là Vượt xa mục tiêu; từ 100% đến dưới 110% là Đạt mục tiêu; từ 90% đến dưới 100% là Cần theo dõi; dưới 90% là Chưa đạt mục tiêu.

| Chi nhánh | Doanh thu | Mục tiêu |
|---|---:|---:|
| A | 1.150.000 | 1.000.000 |
| B | 1.020.000 | 1.000.000 |
| C | 920.000 | 1.000.000 |
| D | 750.000 | 1.000.000 |
| E | 400.000 | 0 |
| F | BLANK | 1.000.000 |

### Yêu cầu

1. Viết measure Achievement Rate dùng DIVIDE.
2. Viết measure dùng SWITCH(TRUE()) để phân loại theo bốn ngưỡng và xử lý mục tiêu không hợp lệ.
3. Xác định nhãn của A, B, C, D, E và F.
4. Nếu tỷ lệ bằng đúng 100%, nhãn nào được trả về? Vì sao?
5. Nếu đặt điều kiện Rate >= 0.90 trước Rate >= 1.10, chuyện gì xảy ra với chi nhánh A?
6. Nếu tổng doanh thu hai chi nhánh là 1.900.000 và tổng mục tiêu là 2.000.000, tỷ lệ Grand Total là bao nhiêu?
7. Nêu một tình huống nên dùng SWITCH(expression, value, result, ...) thay vì SWITCH(TRUE()).

### Đáp án tự đối chiếu

**1. Measure tỷ lệ:**

~~~dax
Achievement Rate =
DIVIDE (
    [Sales Revenue],
    [Revenue Target]
)
~~~

**2. Measure phân loại:**

~~~dax
Revenue Performance Label =
VAR Actual = [Sales Revenue]
VAR Target = [Revenue Target]
VAR Rate = [Achievement Rate]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( Target ) || Target <= 0,
            "Chưa có mục tiêu hợp lệ",
        ISBLANK ( Actual ),
            "Chưa có dữ liệu",
        Rate >= 1.10,
            "Vượt xa mục tiêu",
        Rate >= 1.00,
            "Đạt mục tiêu",
        Rate >= 0.90,
            "Cần theo dõi",
        "Chưa đạt mục tiêu"
    )
~~~

**3. Kết quả:**

| Chi nhánh | Tỷ lệ | Nhãn |
|---|---:|---|
| A | 115% | Vượt xa mục tiêu |
| B | 102% | Đạt mục tiêu |
| C | 92% | Cần theo dõi |
| D | 75% | Chưa đạt mục tiêu |
| E | BLANK | Chưa có mục tiêu hợp lệ |
| F | BLANK | Chưa có dữ liệu |

**4. Đúng 100%:** Đạt mục tiêu vì điều kiện là Rate >= 1.00.

**5. Sai thứ tự:** A có Rate = 1.15, cũng thỏa Rate >= 0.90 nên nhánh Cần theo dõi được trả về trước; các nhánh cao hơn không được xét.

**6. Grand Total:** 1.900.000 / 2.000.000 = 0,95 = **95%**. Đây là tỷ lệ tổng có trọng số theo mục tiêu, không phải trung bình đơn giản của tỷ lệ từng chi nhánh.

**7. SWITCH ánh xạ mã:** Ví dụ ánh xạ COMPLETED → Hoàn tất, PENDING → Đang xử lý, CANCELLED → Đã hủy. Đây là so sánh giá trị cụ thể, không phải kiểm tra khoảng.

## 13. Checklist trước khi đưa phân loại KPI vào báo cáo

- [ ] KPI có định nghĩa, đơn vị, chiều tốt/xấu và kỳ đo rõ ràng.
- [ ] Ngưỡng được chủ sở hữu KPI phê duyệt.
- [ ] Biên trên/dưới dùng > hay >= đã được xác nhận.
- [ ] Tỷ lệ được lưu dạng decimal và định dạng Percentage đúng cách.
- [ ] Measure tử số và mẫu số dùng đúng filter context.
- [ ] Mục tiêu bằng 0, mục tiêu trống và doanh thu trống được xử lý riêng.
- [ ] Các điều kiện trong SWITCH(TRUE()) được sắp xếp đúng thứ tự.
- [ ] Có nhánh mặc định cho mọi trường hợp còn lại.
- [ ] Các nhánh trả về cùng kiểu dữ liệu.
- [ ] Đã kiểm thử đúng tại từng ngưỡng và ngay dưới/ngay trên ngưỡng.
- [ ] Grand Total được tính theo định nghĩa KPI, không cộng nhãn hoặc lấy trung bình sai.
- [ ] Measure được dùng cho KPI động; calculated column chỉ dùng cho phân loại cố định ở cấp dòng.
- [ ] Measure text không bị dùng nhầm làm cột dimension hoặc slicer.
- [ ] Nhãn văn bản luôn đi cùng màu hoặc biểu tượng nếu có.
- [ ] Đã đối soát kết quả với ví dụ tính tay và chủ sở hữu nghiệp vụ.

**Kết luận:** IF phù hợp với phân loại đơn giản; SWITCH ánh xạ mã cụ thể; SWITCH(TRUE()) phù hợp với nhiều điều kiện và ngưỡng. Muốn phân loại KPI đáng tin cậy, cần định nghĩa ngưỡng và biên rõ ràng, kiểm tra BLANK/mục tiêu bằng 0 trước khi so sánh, sắp xếp điều kiện đúng thứ tự và tính measure theo filter context. Hãy kiểm tra cả từng chi nhánh lẫn Grand Total để bảo đảm nhãn trên dashboard phản ánh đúng quy tắc kinh doanh.
