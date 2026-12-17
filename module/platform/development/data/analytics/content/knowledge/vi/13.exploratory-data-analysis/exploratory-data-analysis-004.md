# Khám phá quan hệ hai biến và quan hệ trong từng phân khúc

Một báo cáo cho thấy **kênh B có tỷ lệ yêu cầu thuê được xác nhận trong 24 giờ là 70%**, còn **kênh A chỉ 50%**. Nhóm kinh doanh có thể vội kết luận: “Kênh B hiệu quả hơn; hãy chuyển ngân sách từ A sang B”. Tuy nhiên, khi tách khách **mới** và **quay lại**, kênh A lại có tỷ lệ xác nhận cao hơn B **trong cả hai nhóm**. Đây không phải lỗi cộng chia; đó là một tình huống mà **thành phần khách hàng giữa các kênh khác nhau làm thay đổi kết quả tổng hợp**.

Trong chương **Khám phá dữ liệu** của module **DATA_ANALYTICS**, phân tích khám phá (*Exploratory Data Analysis — EDA*) giúp biến câu hỏi kinh doanh thành những mô tả và giả thuyết có thể kiểm tra. Xem xét quan hệ giữa **hai biến** là bước đầu: ví dụ kênh tiếp cận với tỷ lệ chuyển đổi, thời gian phản hồi với mức hài lòng, số lần tìm kiếm với doanh thu, hoặc giá với số yêu cầu. Bước tiếp theo là kiểm tra liệu quan hệ đó có giống nhau **trong từng phân khúc** hay không.

Với Python hoặc R, nhà phân tích có thể tính bảng tần suất, tỷ lệ, thống kê theo nhóm, tương quan và biểu đồ, nhưng cần nhớ: **một quan hệ quan sát được không tự động chứng minh nguyên nhân**. EDA giúp phát hiện mẫu hình, bất thường, khác biệt giữa nhóm và câu hỏi cần kiểm định; không thay thế thiết kế thử nghiệm hoặc phương pháp suy luận nhân quả.

Sau bài học, người học có thể:

- Phân loại cặp biến: **định tính–định tính**, **định tính–định lượng**, **định lượng–định lượng**, và **định lượng–kết quả nhị phân**.
- Chọn bảng, biểu đồ và thước đo phù hợp với từng kiểu quan hệ, tránh dùng một hệ số tương quan cho mọi trường hợp.
- Phân biệt tỷ lệ **trên từng nhóm** và tỷ trọng **cấu thành**, nêu rõ mẫu số.
- Xây dựng phân tích theo phân khúc, kiểm tra nhóm nhỏ, dữ liệu thiếu, trùng, ngoại lệ và thời điểm gán nhãn.
- Giải thích cách **nghịch lý Simpson** và thiên lệch lựa chọn khiến kết luận toàn bộ khác kết luận trong nhóm.
- Dùng pandas để tạo bảng hai biến, chuẩn hóa tỷ lệ theo một phân bố phân khúc chung và kiểm tra kết quả bằng số học.
- Biến phát hiện EDA thành giả thuyết, câu hỏi xác minh và khuyến nghị thận trọng.

## 1. “Quan hệ giữa hai biến” thực chất hỏi điều gì?

**Biến X** có thể là kênh tiếp cận, thiết bị, số lần xem, giá, thời gian chờ hoặc phân khúc khách hàng. **Biến Y** có thể là trạng thái xác nhận, doanh thu, thời gian hoàn tất, điểm hài lòng hoặc số lượng yêu cầu.

Các câu hỏi thường gặp:

| X | Y | Câu hỏi EDA | Lưu ý quan trọng |
| --- | --- | --- | --- |
| Kênh tiếp cận | Có xác nhận trong 24 giờ? | Tỷ lệ thành công khác nhau giữa các kênh không? | So cùng quần thể và cửa sổ quan sát |
| Loại khách | Doanh thu 30 ngày | Phân phối doanh thu khác nhau theo loại khách? | Nhiều giá trị 0, đuôi dài, khách chưa đủ 30 ngày |
| Thời gian phản hồi (phút) | Điểm hài lòng | Có xu hướng cùng tăng/giảm không? | Ngoại lệ, quan hệ phi tuyến, độ tin cậy của khảo sát |
| Số lượt xem | Giá trị thuê | Người xem nhiều có xu hướng tạo giao dịch giá trị cao? | Xem xét khách không giao dịch và các lần xem tự động |
| Khu vực | Loại thiết bị | Cơ cấu thiết bị ở các khu vực có khác không? | Chọn mẫu số để không nhầm tỷ trọng vùng với tỷ trọng thiết bị |
| Giá niêm yết | Số yêu cầu nhận được | Có xu hướng giá cao đi cùng ít yêu cầu? | Diện tích, loại tài sản, mùa vụ và lượng hiển thị cũng ảnh hưởng |

Một phân tích đúng bắt đầu bằng **đơn vị quan sát** (*grain*):

- Một hàng là **người dùng**, **yêu cầu thuê**, **giao dịch**, **tài sản** hay **phiên**?
- Một người có nhiều yêu cầu thì được đếm nhiều lần có phù hợp câu hỏi không?
- X và Y được quan sát **cùng kỳ**, hoặc X được biết trước Y?
- Chỉ số Y là số lượng, tỷ lệ, điểm, giá trị tiền, hay kết quả nhị phân?
- Nguồn có bao phủ đầy đủ các đơn vị không?

Nếu mục tiêu là “tỷ lệ **yêu cầu thuê** được xác nhận”, mẫu số là **yêu cầu đủ điều kiện**; đếm người dùng duy nhất sẽ trả lời câu hỏi khác.

## 2. Chốt định nghĩa và thời điểm trước khi nhìn biểu đồ

EDA thường được coi là tự do thử nhiều biểu đồ, nhưng vẫn cần một **bản mô tả đo lường tối thiểu** để kết quả không tùy tiện thay đổi.

| Thành phần | Ví dụ của bài |
| --- | --- |
| Quyết định cần hỗ trợ | Ưu tiên kiểm tra hiệu quả kênh A/B trước khi phân bổ ngân sách |
| Đơn vị | Một yêu cầu thuê hợp lệ, duy nhất |
| X chính | Kênh A hoặc B được gắn tại thời điểm tạo yêu cầu |
| Y chính | Xác nhận hợp lệ trong không quá 24 giờ sau khi tạo |
| Phân khúc | Khách mới / khách quay lại **tại lúc tạo yêu cầu** |
| Quần thể | Yêu cầu trong kỳ, loại test, có đủ 24 giờ quan sát |
| Mẫu số | Số yêu cầu đủ điều kiện của từng kênh/nhóm |
| Tử số | Số yêu cầu trong mẫu số có xác nhận đúng hạn |
| Mốc chốt | Thời điểm dữ liệu được coi đã đủ, có kiểm tra độ trễ nạp |
| Bằng chứng bổ sung | Số lượng, tỷ trọng cấu thành, chất lượng nguồn, thời gian và phân phối theo nhóm |

Không nên dùng phân khúc khách **hiện tại** để giải thích lịch sử nếu khách đã chuyển từ “mới” sang “quay lại” sau sự kiện đang phân tích. Đó có thể là cách gán nhãn sử dụng thông tin **sau kết quả**, dẫn tới so sánh sai.

**Khám phá chưa phải xác nhận giả thuyết.** Có thể tìm thấy một mẫu hình đẹp sau khi thử hàng chục cách cắt nhóm; khi đó cần ghi rằng phát hiện là *exploratory*, không xem p-value tính sau như bằng chứng đã được định trước.

## 3. Chọn phương pháp theo kiểu dữ liệu của hai biến

| Cặp biến | Cách tóm tắt nên có | Trực quan hóa hữu ích | Điều cần cảnh giác |
| --- | --- | --- | --- |
| **Định tính × định tính** | Bảng chéo, số lượng, tỷ lệ theo hàng/cột, chênh lệch pp | Cột nhóm, cột xếp chồng 100%, heatmap tỷ lệ | Mẫu số không nhất quán; nhóm quá nhỏ |
| **Định tính × định lượng** | n, trung bình, trung vị, độ lệch chuẩn, IQR, phân vị | Boxplot, violin, strip/dot plot, histogram theo nhóm | Ngoại lệ kéo trung bình, biến định lượng lệch |
| **Định lượng × định lượng** | Scatter, tương quan Pearson/Spearman, đường xu hướng | Scatter + trục phù hợp; facet theo nhóm | Quan hệ phi tuyến, ngoại lệ, nhiễu do thời gian/nhóm |
| **Định lượng × nhị phân** | Tỷ lệ thành công theo bin hoặc dải X; phân phối X theo kết quả | Binned rate plot với n, boxplot, logistic curve nếu có mô hình | Ranh giới bin, mẫu số nhỏ, suy diễn nhân quả |
| **Thời gian × chỉ số** | Theo ngày/tuần/cohort, lượng quan sát, trung bình trượt khi phù hợp | Line chart với trục thời gian | Mùa vụ, dữ liệu chưa hoàn chỉnh, thay đổi tracking |

Một cặp biến không mặc nhiên có một hệ số đo tốt nhất. Ví dụ:

- **Pearson r** đo mức độ liên hệ tuyến tính của hai biến số; dễ bị ảnh hưởng bởi ngoại lệ.
- **Spearman rho** đo liên hệ đơn điệu trên thứ hạng, hữu ích khi quan hệ không tuyến tính nhưng tăng/giảm nhất quán; vẫn cần lưu ý ties và chất lượng dữ liệu.
- **Chênh lệch tỷ lệ theo điểm phần trăm** thường dễ diễn giải hơn tương quan giữa kênh danh mục và kết quả nhị phân.
- **Trung vị và các phân vị** thường nói rõ trải nghiệm điển hình hơn trung bình khi giá trị giao dịch có đuôi dài.
- **Bảng chéo** và mẫu số thường đủ để phát hiện vấn đề trước khi áp một mô hình phức tạp.

Cần kiểm tra đơn vị đo, độ phân giải, giá trị thiếu và số quan sát; không chỉ dựa vào màu sắc hoặc độ dốc của biểu đồ.

## 4. Hai biến định tính: bảng chéo và mẫu số

Giả sử X là **kênh A/B**, Y là **trạng thái xác nhận trong 24 giờ**. Mỗi yêu cầu chỉ nằm ở một kênh và có một kết quả đã kiểm chứng.

Bảng chéo:

| Kênh | Xác nhận đúng hạn | Không đúng hạn | Tổng yêu cầu | Tỷ lệ đúng hạn |
| --- | ---: | ---: | ---: | ---: |
| A | 50 | 50 | 100 | **50,0%** |
| B | 70 | 30 | 100 | **70,0%** |
| **Tổng** | **120** | **80** | **200** | **60,0%** |

Khi xem bảng này, có thể nói chính xác:

> Trong dữ liệu minh họa, **tỷ lệ xác nhận trong 24 giờ của kênh B cao hơn A 20 điểm phần trăm**.

Nhưng chưa được nói “B **gây ra** tỷ lệ xác nhận cao hơn” vì hai kênh có thể phục vụ khách hàng và khu vực rất khác nhau.

### 4.1. Ba loại phần trăm dễ bị nhầm

Từ bảng trên:

1. **Tỷ lệ thành công trong kênh:** A = 50/100 = 50%; B = 70/100 = 70%. Mẫu số là **tổng yêu cầu của mỗi kênh**.
2. **Tỷ trọng kênh trong toàn bộ yêu cầu:** A = 100/200 = 50%; B = 100/200 = 50%. Mẫu số là **tổng yêu cầu toàn nguồn**.
3. **Tỷ trọng kênh trong những yêu cầu thành công:** A = 50/120 ≈ 41,67%; B = 70/120 ≈ 58,33%. Mẫu số là **tổng yêu cầu thành công**.

Ba tỷ lệ này trả lời ba câu hỏi khác nhau. Trong pandas:

- **pd.crosstab(..., normalize="index")** là tỷ lệ **trong từng hàng**, khi hàng đại diện cho kênh.
- **normalize="columns"** là tỷ lệ **trong từng cột**, khi cột đại diện cho trạng thái kết quả.
- **normalize="all"** là tỷ lệ trên **toàn bộ bảng**.

**Không chuyển đổi giữa các mẫu số mà giữ nguyên cách gọi “tỷ lệ chuyển đổi”.**

### 4.2. Chênh lệch điểm phần trăm và chênh lệch tương đối

Kênh A 50%, B 70%:

- Chênh lệch tuyệt đối: **70% − 50% = +20 điểm phần trăm (pp)**.
- Chênh lệch tương đối theo A: **(70% − 50%) / 50% = +40%**.

“Cao hơn 20 điểm phần trăm” không đồng nghĩa “cao hơn 20%”. Cần nêu mẫu số tham chiếu của thay đổi tương đối, nhất là khi trình bày với người ra quyết định.

## 5. Tách theo phân khúc: kết quả có thể đảo chiều

Ta bổ sung biến thứ ba: **phân khúc khách tại lúc tạo yêu cầu**, gồm khách **Mới** và **Quay lại**. Đây là bộ số giả định tự chứa:

| Phân khúc khách | Kênh | Mẫu số | Xác nhận đúng hạn | Tỷ lệ |
| --- | --- | ---: | ---: | ---: |
| Mới | A | 80 | 32 | **40%** |
| Mới | B | 20 | 6 | **30%** |
| Quay lại | A | 20 | 18 | **90%** |
| Quay lại | B | 80 | 64 | **80%** |
| **Tổng kênh A** | **A** | **100** | **50** | **50%** |
| **Tổng kênh B** | **B** | **100** | **70** | **70%** |

Kiểm tra số học:

- A: **80 + 20 = 100** yêu cầu, **32 + 18 = 50** thành công → **50%**.
- B: **20 + 80 = 100** yêu cầu, **6 + 64 = 70** thành công → **70%**.
- Khách mới: **100** yêu cầu, **38** thành công → **38%**.
- Khách quay lại: **100** yêu cầu, **82** thành công → **82%**.
- Toàn bộ: **200** yêu cầu, **120** thành công → **60%**.

Nhưng nhìn **trong từng phân khúc**:

- **Khách mới:** A **40%**, B **30%** → A cao hơn B **10 điểm phần trăm**.
- **Khách quay lại:** A **90%**, B **80%** → A cao hơn B **10 điểm phần trăm**.

Kết luận toàn bộ **B > A** nhưng trong cả hai nhóm **A > B**. Đây là ví dụ về **nghịch lý Simpson** (*Simpson's paradox*): quan hệ tổng hợp có thể đảo chiều sau khi phân tầng theo một biến liên quan tới cơ cấu quan sát.

### 5.1. Nguyên nhân số học: cơ cấu khách khác nhau

Kênh A có **80% khách mới** và **20% khách quay lại**. Kênh B có **20% khách mới** và **80% khách quay lại**. Trong dữ liệu giả định, nhóm quay lại vốn có tỷ lệ đúng hạn cao hơn nhiều.

Viết tỷ lệ toàn kênh như trung bình có trọng số:

\[
p_A = 0{,}80\times0{,}40 + 0{,}20\times0{,}90 = 0{,}50,
\]

\[
p_B = 0{,}20\times0{,}30 + 0{,}80\times0{,}80 = 0{,}70.
\]

Vì **trọng số phân khúc khác nhau**, quan hệ ở mức tổng bị chi phối mạnh bởi cơ cấu khách. Điều này không có nghĩa tỷ lệ nhóm sai. Nó cho thấy hai cách so sánh đang mô tả **hai tập hợp khách hàng khác nhau**.

### 5.2. Chuẩn hóa cơ cấu để thấy điều gì?

Để mô tả hai kênh trên cùng **một cơ cấu phân khúc giả định**, chọn trọng số minh họa **50% khách mới, 50% khách quay lại** cho cả hai kênh:

\[
p_A^{std} = 0{,}50\times0{,}40 + 0{,}50\times0{,}90=0{,}65,
\]

\[
p_B^{std} = 0{,}50\times0{,}30 + 0{,}50\times0{,}80=0{,}55.
\]

Với cơ cấu tham chiếu chung này, tỷ lệ chuẩn hóa là **A 65%, B 55%**, khác chiều với tỷ lệ quan sát toàn kênh (A 50%, B 70%).

**Lưu ý:** Đây là chuẩn hóa mô tả theo trọng số đã nêu, **không tự động là tác động nhân quả của việc chuyển khách từ B sang A**. Muốn diễn giải như kết quả khi thay kênh, cần các giả định mạnh hơn về khả năng so sánh, yếu tố gây nhiễu, cách phân kênh, tính nhất quán và hành vi dưới can thiệp. Trong thực tế cũng phải xác định **trọng số tham chiếu nào phù hợp với quyết định**, thay vì tùy chọn 50/50 chỉ vì dễ tính.

## 6. Vì sao không phải lúc nào cũng nên “kiểm soát càng nhiều biến càng tốt”?

Việc chia nhóm giúp phát hiện khác biệt về thành phần quan sát, nhưng phân tầng thiếu căn cứ cũng có thể gây sai lệch.

Cần phân biệt:

- **Biến gây nhiễu tiềm năng:** Có quan hệ với cách được đưa vào kênh và với kết quả; phân tầng có thể hữu ích để so sánh công bằng hơn, nếu được đo đúng và có trước kết quả.
- **Biến trung gian:** Bị tác động bởi kênh rồi ảnh hưởng kết quả; phân tầng theo nó có thể bỏ mất một phần liên hệ mà câu hỏi muốn nghiên cứu.
- **Biến collider hoặc biến chọn mẫu:** Bị ảnh hưởng bởi các nguyên nhân khác; điều kiện hóa có thể **tạo ra liên hệ giả**.
- **Biến phân khúc mô tả:** Có thể hữu ích cho người ra quyết định nhưng không nhất thiết là yếu tố gây nhiễu phù hợp cho suy luận nhân quả.

Ví dụ, nếu phân khúc “khách quay lại” được tính **sau khi** người dùng hoàn thành yêu cầu đang xét, biến này có thể mang thông tin của kết quả; dùng nó để “điều chỉnh” sẽ không còn trả lời đúng câu hỏi về khác biệt kênh trước chuyển đổi.

Với EDA, nên ghi vì sao chọn từng phân khúc, xác nhận thời điểm đo và tránh lời khẳng định “đã kiểm soát đủ yếu tố gây nhiễu” chỉ vì đã có nhiều bảng nhóm.


## 7. Python pandas: dựng bảng hai biến và kiểm tra nghịch lý Simpson

Ví dụ dưới đây **tự chứa và chỉ dùng dữ liệu giả định**. Dữ liệu nguồn đã được tóm tắt ở mức **một dòng cho mỗi cặp phân khúc × kênh**. Mỗi dòng có số yêu cầu đủ điều kiện (n) và số xác nhận đúng hạn (success).

~~~python
import pandas as pd

cells = pd.DataFrame(
    [
        {"segment": "Mới",      "channel": "A", "n": 80, "success": 32},
        {"segment": "Mới",      "channel": "B", "n": 20, "success": 6},
        {"segment": "Quay lại", "channel": "A", "n": 20, "success": 18},
        {"segment": "Quay lại", "channel": "B", "n": 80, "success": 64},
    ]
)

# Các ràng buộc đầu vào của bảng đếm.
assert not cells[["segment", "channel"]].duplicated().any()
assert (cells["n"] > 0).all()
assert (
    (cells["success"] >= 0)
    & (cells["success"] <= cells["n"])
).all()

cells["rate_pct"] = 100 * cells["success"] / cells["n"]

# 1. Tỷ lệ theo kênh trên toàn bộ.
overall = (
    cells.groupby("channel", as_index=False)
    .agg(
        denominator=("n", "sum"),
        numerator=("success", "sum"),
    )
)
overall["rate_pct"] = (
    100 * overall["numerator"] / overall["denominator"]
)

# 2. Tỷ lệ trong từng phân khúc.
by_segment = cells[
    ["segment", "channel", "n", "success", "rate_pct"]
].copy()

# 3. Cơ cấu phân khúc bên trong mỗi kênh.
composition = cells.copy()
composition["channel_total"] = (
    composition.groupby("channel")["n"].transform("sum")
)
composition["segment_share_pct"] = (
    100 * composition["n"] / composition["channel_total"]
)

print("Toàn bộ theo kênh:")
print(overall.to_string(index=False))
print("\nTrong từng phân khúc:")
print(by_segment.to_string(index=False))
print("\nTỷ trọng phân khúc theo kênh:")
print(
    composition[
        ["segment", "channel", "segment_share_pct"]
    ].to_string(index=False)
)

# Kiểm tra các đại lượng có thể tính bằng tay.
assert overall["denominator"].sum() == 200
assert overall["numerator"].sum() == 120

rates_overall = overall.set_index("channel")["rate_pct"]
assert rates_overall["A"] == 50
assert rates_overall["B"] == 70

rates_by_segment = cells.set_index(
    ["segment", "channel"]
)["rate_pct"]
assert rates_by_segment["Mới", "A"] == 40
assert rates_by_segment["Mới", "B"] == 30
assert rates_by_segment["Quay lại", "A"] == 90
assert rates_by_segment["Quay lại", "B"] == 80
~~~

### 7.1. Đọc các đầu ra để trả lời đúng câu hỏi

**Bảng overall** trả lời: “Trong tất cả yêu cầu của từng kênh, tỷ lệ xác nhận là bao nhiêu?”. Nó cho **A 50%, B 70%**.

**Bảng by_segment** trả lời: “Trong cùng một loại khách, tỷ lệ của các kênh khác nhau như thế nào?”. Nó cho **A cao hơn B 10 điểm phần trăm trong cả hai phân khúc**.

**Bảng composition** trả lời: “Khách mới/quay lại chiếm bao nhiêu phần trăm trong mỗi kênh?”. Nó cho **A: 80% mới, 20% quay lại** và **B: 20% mới, 80% quay lại**.

Cả ba đầu ra cần được xem **cùng nhau**. Nếu chỉ báo bảng overall, người đọc dễ nhầm khác biệt cấu thành với hiệu quả tương đối của kênh.

### 7.2. Chuẩn hóa cơ cấu phân khúc bằng cùng một bộ trọng số

Dùng trọng số tham chiếu giả định 50% khách mới và 50% khách quay lại. Tổng trọng số phải bằng 1 và **mỗi kênh phải có dữ liệu tại tất cả phân khúc được chuẩn hóa**.

~~~python
weights = {"Mới": 0.5, "Quay lại": 0.5}

assert abs(sum(weights.values()) - 1.0) < 1e-12
assert set(cells["segment"]) == set(weights)
assert (
    cells.groupby("channel")["segment"].nunique()
    == len(weights)
).all()

standardized_data = cells.assign(
    weight=cells["segment"].map(weights),
    rate=cells["success"] / cells["n"],
)
standardized_data["contribution"] = (
    standardized_data["weight"] * standardized_data["rate"]
)
standardized = (
    standardized_data.groupby("channel", as_index=False)
    .agg(standardized_rate=("contribution", "sum"))
)
standardized["standardized_pct"] = (
    100 * standardized["standardized_rate"]
)

print(
    standardized[
        ["channel", "standardized_pct"]
    ].to_string(index=False)
)

std = standardized.set_index("channel")["standardized_pct"]
assert abs(std["A"] - 65.0) < 1e-10
assert abs(std["B"] - 55.0) < 1e-10
~~~

Kết quả **65% so với 55%** chỉ có ý nghĩa với **cơ cấu 50/50 đã chọn**, không thay thế các tỷ lệ thực tế 50% và 70%. Trong trường hợp phân khúc không có dữ liệu ở một kênh, không được gán tỷ lệ 0 một cách tùy tiện để vẫn tính chuẩn hóa. Cần đánh giá độ bao phủ và khả năng so sánh, hoặc nêu rằng không thể tính đáng tin với các nhóm đó.

### 7.3. Dựng dữ liệu từng yêu cầu để minh họa bảng chéo

Khi nguồn gốc thực là một dòng mỗi request_id, pandas có thể dùng **crosstab** trực tiếp. Đoạn sau tạo ra đúng **200 yêu cầu giả định** từ bảng đếm phía trên; thứ tự và ID chỉ phục vụ học tập, **không mô phỏng thời gian hay phân phối đặc trưng thực tế**.

~~~python
parts = []
for row in cells.itertuples(index=False):
    count_success = int(row.success)
    count_fail = int(row.n - row.success)
    part = pd.DataFrame({
        "segment": [row.segment] * int(row.n),
        "channel": [row.channel] * int(row.n),
        "confirmed_24h": (
            [1] * count_success + [0] * count_fail
        ),
    })
    parts.append(part)

requests = pd.concat(parts, ignore_index=True)
requests.insert(
    0, "request_id",
    ["req_" + str(i + 1) for i in range(len(requests))]
)
assert len(requests) == 200
assert requests["request_id"].is_unique

counts = pd.crosstab(
    requests["channel"], requests["confirmed_24h"]
)
within_channel = pd.crosstab(
    requests["channel"],
    requests["confirmed_24h"],
    normalize="index",
) * 100

print(counts)
print(within_channel.round(2))
~~~

Vì cột confirmed_24h nhận giá trị 1 khi thành công và 0 khi không đúng hạn, **ô ở cột 1 của within_channel** là tỷ lệ thành công trong kênh. Không dùng cột này để khẳng định mỗi người dùng có một xác suất thành công độc lập: trong thực tế một khách có thể tạo nhiều yêu cầu, khiến các quan sát có tương quan.

## 8. Trực quan hóa quan hệ tổng thể và trong từng nhóm

Một cặp biểu đồ riêng biệt thường dễ đọc hơn một biểu đồ quá nhiều màu:

1. **Biểu đồ tổng:** Hai cột A 50% và B 70%, có nhãn mẫu số 100 mỗi kênh.
2. **Biểu đồ trong phân khúc:** Với khách mới, A 40% và B 30%; với khách quay lại, A 90% và B 80%. Mỗi cột cũng cần kèm mẫu số tương ứng.

Dùng matplotlib kết hợp pandas:

~~~python
import matplotlib.pyplot as plt

# 1. Tỷ lệ tổng thể theo kênh.
fig, ax = plt.subplots(figsize=(6, 4))
ax.bar(overall["channel"], overall["rate_pct"])
ax.set_ylim(0, 100)
ax.set_ylabel("Tỷ lệ xác nhận đúng hạn (%)")
ax.set_xlabel("Kênh")
ax.set_title("Tỷ lệ toàn bộ theo kênh")
for i, r in overall.reset_index(drop=True).iterrows():
    ax.text(
        i, float(r["rate_pct"]) + 2,
        "n=" + str(int(r["denominator"])),
        ha="center"
    )
plt.tight_layout()
plt.show()

# 2. Tỷ lệ theo từng phân khúc.
matrix = cells.pivot(
    index="segment", columns="channel", values="rate_pct"
)
ax = matrix.plot(kind="bar", figsize=(7, 4), rot=0)
ax.set_ylim(0, 100)
ax.set_ylabel("Tỷ lệ xác nhận đúng hạn (%)")
ax.set_xlabel("Loại khách hàng")
ax.set_title("So sánh các kênh trong từng phân khúc")
ax.legend(title="Kênh")
plt.tight_layout()
plt.show()

# Mẫu số cho từng ô vẫn phải đi kèm biểu đồ.
print(
    cells[["segment", "channel", "n", "success", "rate_pct"]]
)
~~~

Không nên chỉ đưa biểu đồ thứ hai rồi bỏ qua **cơ cấu kênh**. Một báo cáo chất lượng có thể đặt kề bảng tỷ trọng phân khúc để người đọc thấy vì sao hai biểu đồ cho thứ tự khác nhau.

### 8.1. Quy tắc hình ảnh tránh gây hiểu lầm

- Với **biểu đồ cột biểu diễn tỷ lệ**, nên bắt đầu trục tung từ 0, đặc biệt khi so sánh độ dài cột; ở đây trục đi tới 100%.
- Ghi **mẫu số n** vì cùng tỷ lệ nhưng n=5 và n=5.000 có ý nghĩa bất định khác nhau.
- Không dùng 3D, hiệu ứng phối cảnh, hoặc trục rút ngắn khiến chênh lệch trông lớn hơn thực tế.
- Ghi rõ **đơn vị %, điểm phần trăm**; không gọi 20 pp là “20% cải thiện”.
- Giữ **cùng định nghĩa KPI và thang đo** giữa các nhóm và kỳ.
- Nếu quá nhiều phân khúc, cân nhắc bảng xếp hạng hoặc small multiples, không nhồi nhét những cột rất khó đọc.

Các biểu đồ ở trên là **mã minh họa**; nội dung bài chưa thực thi mã, nên người học cần chạy trên môi trường phù hợp để tạo hình thực tế.

## 9. Định tính × định lượng: so sánh phân phối, không chỉ trung bình

Chuyển sang câu hỏi: “Giá trị đơn thuê có khác giữa hai phân khúc khách không?”. Khi X là **loại khách**, Y là **giá trị đơn thuê**, cách đo thường không phải tỷ lệ chuyển đổi mà là **phân phối của một biến số theo nhóm**.

Các thống kê nên tính:

- **Số đơn và số khách:** Một khách có nhiều đơn có thể làm nhóm bị chi phối bởi khách hoạt động mạnh.
- **Trung bình:** Hữu ích để đánh giá giá trị kỳ vọng trong quần thể đã định nghĩa nhưng bị ảnh hưởng bởi giao dịch lớn bất thường.
- **Trung vị:** Giá trị ở giữa phân phối, giúp mô tả một giao dịch điển hình.
- **Phân vị 25%/75% và IQR:** Mô tả độ rộng phần trung tâm.
- **Tỷ lệ giá trị 0/âm/thiếu:** Quan trọng khi có hoàn tiền, khoản ghi giảm hoặc khách không phát sinh đơn.
- **Phân phối theo thời điểm:** Mức giá hoặc cơ cấu sản phẩm thay đổi theo mùa có thể ảnh hưởng chênh lệch.

Dữ liệu giả định độc lập với các bảng A/B phía trên:

| Phân khúc | Giá trị đơn (nghìn VND) |
| --- | --- |
| Mới | 200, 220, 240, 260, 280 |
| Quay lại | 210, 230, 250, 270, 1040 |

Tính tay:

- Khách mới: trung bình **240 nghìn**, trung vị **240 nghìn**.
- Khách quay lại: tổng 2.000 nghìn / 5 = **400 nghìn**, trung vị **250 nghìn**.
- Một đơn 1.040 nghìn khiến trung bình nhóm quay lại cao hơn rất nhiều, trong khi trung vị chỉ cao hơn **10 nghìn**.

Không kết luận “mọi khách quay lại chi tiêu nhiều hơn” từ so sánh trung bình. Nhóm có thể có **đuôi phải dài** hoặc vài giao dịch lớn; điều đó chính là một phát hiện cần giải thích.

~~~python
import pandas as pd
import matplotlib.pyplot as plt

orders = pd.DataFrame({
    "segment": ["Mới"] * 5 + ["Quay lại"] * 5,
    "value_thousand_vnd": [
        200, 220, 240, 260, 280,
        210, 230, 250, 270, 1040
    ],
})

stats = (
    orders.groupby("segment")["value_thousand_vnd"]
    .agg(["count", "mean", "median", "min", "max"])
)
print(stats)

ax = orders.boxplot(
    column="value_thousand_vnd", by="segment"
)
ax.set_ylabel("Giá trị đơn (nghìn VND)")
ax.set_xlabel("Loại khách")
plt.suptitle("")
plt.title("Phân phối giá trị đơn theo phân khúc")
plt.show()
~~~

Nếu dùng boxplot, cần hiểu các “whiskers” do quy tắc phần mềm quy định, thường liên quan IQR; các điểm nằm ngoài không đương nhiên là dữ liệu sai. Một đơn lớn có thể là giao dịch hợp lệ. Phải đối soát nghiệp vụ trước khi loại ngoại lệ.

## 10. Định lượng × định lượng: scatter và hệ số tương quan

Ví dụ X là **số lần xem chi tiết tài sản**, Y là **giá trị giao dịch**. Một scatter plot cho biết liệu các điểm có xu hướng tăng, giảm, tạo cụm, hình chữ U hoặc các nhánh theo phân khúc không.

Dữ liệu giả định độc lập:

| Người dùng | Số lượt xem | Giá trị giao dịch (nghìn VND) |
| --- | ---: | ---: |
| U1 | 1 | 200 |
| U2 | 2 | 190 |
| U3 | 2 | 310 |
| U4 | 3 | 260 |
| U5 | 4 | 350 |
| U6 | 6 | 420 |
| U7 | 8 | 370 |
| U8 | 12 | 500 |
| U9 | 14 | 450 |
| U10 | 18 | 2000 |

Giá trị ở U10 rất cao, có thể kéo cả hệ số Pearson lẫn đường hồi quy tuyến tính. Không được tự bỏ U10 nếu đây là giao dịch thật, nhưng nên làm **phân tích độ nhạy** có/không có điểm này và báo lý do rõ ràng.

~~~python
import pandas as pd
import matplotlib.pyplot as plt

views_and_value = pd.DataFrame({
    "views": [1, 2, 2, 3, 4, 6, 8, 12, 14, 18],
    "value_thousand_vnd": [
        200, 190, 310, 260, 350,
        420, 370, 500, 450, 2000
    ],
})

pearson_all = views_and_value["views"].corr(
    views_and_value["value_thousand_vnd"], method="pearson"
)
spearman_all = views_and_value["views"].corr(
    views_and_value["value_thousand_vnd"], method="spearman"
)
without_extreme = views_and_value.loc[
    views_and_value["value_thousand_vnd"] < 1000
]
pearson_without = without_extreme["views"].corr(
    without_extreme["value_thousand_vnd"], method="pearson"
)

print("Pearson toàn bộ:", pearson_all)
print("Spearman toàn bộ:", spearman_all)
print("Pearson không gồm điểm >1000:", pearson_without)

fig, ax = plt.subplots(figsize=(6, 4))
ax.scatter(
    views_and_value["views"],
    views_and_value["value_thousand_vnd"]
)
ax.set_xlabel("Số lượt xem chi tiết")
ax.set_ylabel("Giá trị giao dịch (nghìn VND)")
ax.set_title("Quan hệ lượt xem và giá trị giao dịch")
plt.tight_layout()
plt.show()
~~~

Ở đây điều kiện nhỏ hơn 1.000 chỉ được dùng như **kiểm tra độ nhạy giả định**, không phải quy tắc tự động xóa dữ liệu. Trong báo cáo thật, cần lưu cả số liệu toàn bộ, cơ sở xác nhận ngoại lệ và kết quả theo kịch bản.

### 10.1. Diễn giải r và rho đúng cách

- Tương quan **không có đơn vị**, nhận giá trị từ −1 đến +1 khi được xác định.
- Pearson gần +1 cho biết quan hệ **tuyến tính dương mạnh**, không có nghĩa tăng X một đơn vị làm Y tăng một đơn vị.
- Spearman được tính trên **thứ hạng**, hữu ích cho xu hướng đơn điệu; nó không phát hiện tất cả quan hệ phi tuyến.
- Tương quan gần 0 không loại trừ quan hệ hình chữ U hay các cụm có xu hướng trái chiều.
- Không tính hoặc không diễn giải tương quan khi không đủ cặp quan sát hợp lệ, không có biến thiên hoặc loại bỏ quá nhiều điểm thiếu mà không báo.

Quan trọng hơn: **số lượt xem có thể vừa là hệ quả của ý định mua vừa liên quan giá trị giao dịch**; không thể kết luận làm tăng lượt xem sẽ tự động làm tăng tiền thanh toán.

## 11. Định lượng × nhị phân: tỷ lệ theo dải giá trị và thời gian

Giả sử X là **thời gian phản hồi của nhà cung cấp**, Y là **yêu cầu có được xác nhận trong 24 giờ hay không**. Một cách khám phá đơn giản là chia X thành các dải có ý nghĩa nghiệp vụ, rồi tính tỷ lệ Y=1 trong mỗi dải.

| Dải thời gian phản hồi | Số yêu cầu | Xác nhận trong 24 giờ | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Dưới 10 phút | 50 | 40 | 80% |
| Từ 10 đến dưới 60 phút | 60 | 39 | 65% |
| Từ 60 phút trở lên | 40 | 18 | 45% |

*Đây là ví dụ độc lập khác, không cộng vào bảng A/B.*

Nhìn trên toàn bộ, tỷ lệ có xu hướng giảm khi thời gian phản hồi dài hơn. Tuy nhiên, nhiều lý do có thể cùng tạo ra quan hệ đó: yêu cầu khó xử lý có thể vừa làm nhà cung cấp phản hồi chậm vừa khó xác nhận; hoặc trạng thái “thời gian phản hồi” chỉ được đo cho các trường hợp có phản hồi.

### 11.1. Vấn đề định nghĩa và nguy cơ rò rỉ thông tin

Đặc biệt lưu ý **khi nào X được biết**:

- Nếu X là thời gian phản hồi **sau khi yêu cầu được tạo**, X có thể nằm trên đường dẫn từ hành động đến kết quả. Không dùng nó như đặc tính **có sẵn tại thời điểm tạo yêu cầu** trong một mô hình dự báo vận hành thời điểm đó.
- Nếu những yêu cầu không được phản hồi có X=NULL và bị loại khỏi phân tích, tỷ lệ chỉ còn trên các trường hợp có phản hồi, có thể gây **thiên lệch chọn mẫu**.
- Nếu X được tính từ sự kiện xảy ra **sau thời hạn 24 giờ**, nó không phù hợp để giải thích kết quả đã phải xảy ra trước đó mà không có ghi chú về trình tự thời gian.

### 11.2. Phân dải không phải bước trung tính

Kết quả có thể thay đổi khi chọn 10 phút hay 15 phút làm điểm cắt. Nên:

1. Dùng ngưỡng có ý nghĩa nghiệp vụ hoặc được định trước nếu có.
2. Vẽ phân bố X và số quan sát từng dải.
3. Thử độ nhạy quanh các ngưỡng chính, ghi là phân tích khám phá.
4. Nếu dữ liệu đủ, xem thêm đường xu hướng mượt hoặc mô hình thích hợp thay vì suy ra một bước nhảy thật tại mỗi ranh giới dải.

Một đường tỷ lệ theo dải không tự xác định **mức thời gian tối ưu để can thiệp**. Quyết định cần cân nhắc chi phí vận hành, lựa chọn đối chứng và cách đo kết quả sau thay đổi.


## 12. Quan hệ thay đổi theo thời gian và cohort

Trong thực tế, nhiều mối liên hệ hai biến thay đổi theo **tuần, tháng, cohort đăng ký, chiến dịch hay phiên bản sản phẩm**. Nếu gộp toàn kỳ mà không xem cấu trúc thời gian, nhà phân tích có thể nhìn thấy một quan hệ chỉ do:

- Tỷ trọng kênh A/B thay đổi giữa các tuần.
- Một nhóm khách mới có nhiều yêu cầu chưa đủ 24 giờ quan sát.
- Nguồn event hoặc trạng thái xác nhận bị trễ nạp trong vài ngày gần nhất.
- Một chiến dịch hoặc chương trình ưu đãi chỉ chạy tại một khu vực trong một phần thời gian.
- Định nghĩa phân khúc hoặc tracking thay đổi giữa hai kỳ.

Một bảng EDA hai biến nên được mở rộng khi cần thành **kênh × tuần × phân khúc**, nhưng chỉ sau khi kiểm tra rằng số quan sát trong mỗi ô vẫn đủ để mô tả có ý nghĩa.

### 12.1. Cohort phải có cùng cửa sổ kết quả

Ví dụ, để đo tỷ lệ xác nhận **trong 24 giờ**:

- Yêu cầu tạo lúc 10:00 ngày thứ Hai chỉ đủ quan sát sau 10:00 ngày thứ Ba.
- Nếu dữ liệu được chốt 12:00 ngày thứ Ba, yêu cầu tạo lúc 15:00 ngày thứ Hai **chưa đủ 24 giờ**.
- Không nên coi yêu cầu chưa trưởng thành là “không xác nhận”, dù nó chưa có sự kiện xác nhận tại thời điểm báo cáo.
- Nếu dữ liệu xác nhận có thể nạp muộn, đủ 24 giờ theo đồng hồ **chưa chắc đã đủ dữ liệu theo pipeline**.

Nếu nhóm A có tỷ trọng cohort mới cao hơn B, việc thiếu độ trưởng thành có thể tự tạo ra khoảng cách tỷ lệ giả. Cần đảm bảo **cùng thời gian cơ hội xuất hiện kết quả** và chính sách chốt dữ liệu.

### 12.2. Nhãn phân khúc cần có mốc hiệu lực

Khách được xem là “quay lại” **tại thời điểm tạo yêu cầu** khi trước thời điểm đó đã có lịch sử đủ tiêu chuẩn. Không nên gán lại lịch sử bằng nhãn của ngày chạy báo cáo.

Tương tự, nếu phân tích doanh thu theo mức hội viên, cần dùng hạng hội viên có hiệu lực tại thời điểm giao dịch, không dùng hạng mới nhất sau khi khách được nâng cấp từ chính những giao dịch đó.

### 12.3. Trực quan hóa theo thời gian

Khi có đủ dữ liệu, nên xem:

1. Tỷ lệ theo kênh **qua từng tuần**, kèm mẫu số.
2. Tỷ lệ kênh **trong từng phân khúc qua từng tuần**.
3. Tỷ trọng cấu thành của các phân khúc trong mỗi kênh theo tuần.
4. Số lượng ngoại lệ, dữ liệu đến muộn hoặc thời điểm thay đổi tracking.

Một tổng hợp toàn kỳ có thể che xu hướng đảo chiều: chẳng hạn kênh A tốt hơn trong tuần đầu nhưng kém trong tuần sau, trong khi kênh B chủ yếu có lưu lượng ở tuần cao điểm. Khi đó, không nên rút ra một kết luận chung nếu chưa giải thích cơ cấu theo thời gian.

## 13. Quan hệ trong phân khúc: tương tác, độ lớn và tính ổn định

Xem mỗi phân khúc không chỉ để tìm “nhóm nào thắng”, mà để trả lời **quan hệ X–Y có phụ thuộc vào bối cảnh Z không**. Trong thống kê, đây liên quan đến **effect modification hoặc interaction** theo nghĩa mô tả/mô hình hóa; nó chưa tự chứng minh tác động nhân quả.

Với ví dụ kênh A/B:

| Phân khúc | Tỷ lệ A | Tỷ lệ B | Chênh A − B |
| --- | ---: | ---: | ---: |
| Mới | 40% | 30% | **+10 pp** |
| Quay lại | 90% | 80% | **+10 pp** |

Trong thước đo **điểm phần trăm**, chênh lệch quan sát ở hai phân khúc bằng nhau. Nhưng tỷ số tỷ lệ là:

- Khách mới: 40% / 30% ≈ **1,33**.
- Khách quay lại: 90% / 80% = **1,125**.

Do đó, “không có tương tác” hay “có tương tác” có thể phụ thuộc **thang đo** được chọn (chênh lệch tuyệt đối hay tương đối). EDA nên thể hiện thang đo cùng lý do chọn. Chênh lệch điểm phần trăm thường dễ gắn với số trường hợp tăng/giảm; tỷ số tương đối có thể phù hợp mục tiêu khác.

### 13.1. Đừng nhầm sự thay đổi do quy mô nhóm

Một phân khúc 5 yêu cầu có tỷ lệ 100% chưa chắc “tốt hơn” một phân khúc 5.000 yêu cầu đạt 95% với bằng chứng thuyết phục. Tỷ lệ nhỏ mẫu dễ dao động mạnh theo một vài kết quả.

Khi làm bảng tương tác, cần hiện **cả n và tỷ lệ** trong từng ô, không chỉ biểu đồ nhiều màu. Có thể đặt ngưỡng báo cáo nội bộ để cảnh báo nhóm quá nhỏ, nhưng không có một ngưỡng phổ quát đảm bảo mọi kết luận.

### 13.2. Khi X và Y đều là số

Với quan hệ số–số, hãy vẽ scatter và **phân màu hoặc chia facet** theo nhóm, đồng thời xem:

- Hướng và mức phân tán trong từng nhóm.
- Kết quả tổng thể có xuất hiện do **các tâm cụm** nằm ở vị trí khác nhau không.
- Mỗi nhóm có đủ phạm vi giá trị X để so sánh với nhau không.
- Có nhóm chứa hầu hết ngoại lệ hoặc điểm có giá trị lớn bất thường không.

Nếu nhóm A chỉ có giá trị X từ 1–3, nhóm B chỉ có X từ 10–15, việc so sánh hai đường hồi quy trên toàn phạm vi 1–15 đòi hỏi **ngoại suy**; EDA cần đánh dấu vùng dữ liệu thật sự có quan sát chứ không kéo đường xu hướng vượt xa quan sát.

## 14. Chất lượng dữ liệu có thể làm quan hệ hai biến bị méo

Một mối liên hệ quan sát được không thể được đánh giá tách khỏi chất lượng dữ liệu. Trong EDA, cần kiểm tra **dữ liệu thiếu hoặc lỗi có tập trung ở một giá trị X, một giá trị Y hay một phân khúc** không.

| Vấn đề | Tác động có thể tạo ra | Kiểm tra tối thiểu |
| --- | --- | --- |
| **Trùng request_id** | Nhân số yêu cầu của một kênh hoặc nhóm, làm lệch KPI | Đếm ID trùng theo kênh, trạng thái và phân khúc |
| **Thiếu kết quả Y** | Gán nhầm thành thất bại hoặc loại nhóm có xác suất thiếu cao | Báo tỷ lệ Y chưa rõ theo X và theo phân khúc |
| **Thiếu biến X/nhãn nhóm** | Một số người bị bỏ khỏi so sánh | Giữ nhóm chưa rõ hoặc giải thích phạm vi bị loại |
| **Timestamp sai** | Cohort và nhãn “mới/quay lại” sai thời điểm | Đối chiếu event time, timezone, độ trễ |
| **Join fanout** | Một yêu cầu có nhiều log, được đếm nhiều lần | Kiểm tra grain trước và sau JOIN |
| **Ngoại lệ của Y** | Trung bình, hồi quy, Pearson bị kéo mạnh | So sánh trung vị, phân vị, nguồn gốc ngoại lệ |
| **Thiếu coverage khác nhau theo thiết bị** | Một nhóm có vẻ chuyển đổi thấp chỉ do mất log | Đối chiếu nguồn server/trạng thái nghiệp vụ |
| **Sai đơn vị** | Giá trị tiền hoặc thời lượng khác nhau nhiều bậc | Chuẩn hóa tiền tệ, giây/phút, kiểu số |
| **Phân khúc có nguồn gốc sau kết quả** | Có thể gây rò rỉ thông tin hoặc thiên lệch | Xác nhận thời điểm hiệu lực của thuộc tính |
| **Loại dữ liệu sau chuyển đổi** | Giữ lại chủ yếu người đã thành công | Kiểm tra điều kiện lọc có độc lập với Y không |

### 14.1. Thiếu dữ liệu không phải lúc nào cũng là số 0

Trong KPI đúng hạn, một yêu cầu không có timestamp xác nhận có thể là:

- Chắc chắn không xác nhận đúng hạn, theo nguồn nghiệp vụ đã hoàn chỉnh.
- Chưa đủ thời gian theo dõi.
- Sự kiện xác nhận bị mất hoặc đến muộn.
- ID không nối được sang bảng xác nhận.
- Kết quả chưa được kiểm chứng.

Nếu nhóm A có nhiều ID không nối được hơn B và tất cả bị gán thành thất bại, bảng chéo có thể tạo chênh lệch không phản ánh hành vi. Cần tách **không thành công được xác minh** khỏi **không biết kết quả** và nêu độ bao phủ.

### 14.2. Một bảng kiểm nhanh bằng pandas

Giả sử DataFrame có một dòng mỗi yêu cầu, cột channel, segment, confirmed_24h, với giá trị thiếu biểu thị kết quả chưa xác minh:

~~~python
# requests_raw: một dòng mỗi request_id,
# confirmed_24h có thể là 1, 0 hoặc NA.
required = [
    "request_id", "channel", "segment", "confirmed_24h"
]
if not set(required).issubset(requests_raw.columns):
    raise ValueError("Thiếu cột cần thiết cho EDA")

if requests_raw["request_id"].isna().any():
    raise ValueError("Thiếu request_id")

duplicated = requests_raw["request_id"].duplicated().sum()
unknown_outcome = requests_raw["confirmed_24h"].isna().sum()

missing_by_segment = (
    requests_raw.assign(
        outcome_unknown=requests_raw["confirmed_24h"].isna()
    )
    .groupby(["channel", "segment"], dropna=False)
    .agg(
        n=("request_id", "size"),
        unknown=("outcome_unknown", "sum"),
    )
    .reset_index()
)
missing_by_segment["unknown_pct"] = (
    100 * missing_by_segment["unknown"]
    / missing_by_segment["n"]
)

print("ID trùng:", int(duplicated))
print("Kết quả chưa rõ:", int(unknown_outcome))
print(missing_by_segment.to_string(index=False))
~~~

Đây là **mẫu kiểm tra cho dữ liệu thực**, không áp vào bảng giả định 200 yêu cầu nếu chưa tạo biến requests_raw; nó không tự xác định nguyên nhân dữ liệu thiếu. Tỷ lệ thiếu theo nhóm giúp quyết định nên đối soát nguồn hay tính giới hạn độ nhạy trước khi khẳng định hiệu quả kênh.

### 14.3. Tránh sai lệch do JOIN

Một bảng giao dịch chứa một dòng mỗi request_id, bảng sự kiện có nhiều event cùng request_id. Nếu JOIN hai bảng rồi tính COUNT(*) làm mẫu số, yêu cầu có nhiều sự kiện bị nhân lên. Nếu lượng event khác giữa các kênh, tỷ lệ hoặc phân phối theo nhóm có thể bị lệch.

Cách khắc phục là xác định grain rồi **tổng hợp sự kiện về đúng một dòng trên mỗi request_id** khi chỉ cần cờ có sự kiện, hoặc đếm distinct request_id với logic tử số/mẫu số được kiểm chứng. COUNT(DISTINCT) không tự sửa mọi lỗi JOIN, nhất là khi một yêu cầu bị gắn nhiều phân khúc hoặc được cộng giá trị tiền nhiều lần.

## 15. Độ bất định, kiểm định và nguy cơ thử quá nhiều giả thuyết

EDA giúp **nêu giả thuyết**, không phải cỗ máy “tìm kết quả có ý nghĩa thống kê”. Khi thử hàng chục biến và cách cắt nhóm, một số chênh lệch lớn có thể xuất hiện do ngẫu nhiên, chọn mẫu hoặc sai lệch thu thập.

### 15.1. Tại sao cỡ mẫu làm thay đổi độ chắc chắn?

Với một tỷ lệ quan sát \(\hat p\) trên n quan sát độc lập và có mô hình Bernoulli phù hợp, công thức sai số chuẩn gần đúng thường là:

\[
SE(\hat p)\approx
\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

Đây chỉ là **minh họa nguyên tắc**, không phải công thức phù hợp cho mọi nguồn dữ liệu:

- Một người tạo nhiều yêu cầu ⇒ các dòng có thể **không độc lập**.
- Có lấy mẫu theo cụm/khu vực hoặc trọng số ⇒ sai số chuẩn cần xem thiết kế mẫu.
- n quá nhỏ hoặc tỷ lệ sát 0/1 ⇒ xấp xỉ chuẩn đơn giản có thể không phù hợp.
- Dữ liệu bị chọn có hệ thống ⇒ khoảng tin cậy lấy mẫu không tự sửa thiên lệch.
- Kết quả là toàn bộ quần thể của kỳ đã chốt ⇒ cần nêu rõ nguồn bất định đang muốn mô tả (kỳ tương lai, dữ liệu đo lường hay lấy mẫu).

Vì vậy, trong EDA nên báo **n, tử số, mẫu số, tỷ lệ và giới hạn**. Khi thật sự cần suy luận, chọn phương pháp tương ứng với thiết kế và đơn vị độc lập, không chỉ thêm một con số p-value.

### 15.2. Khác biệt mô tả không tự động là nhân quả

Ngay cả khi kênh A có tỷ lệ cao hơn trong từng phân khúc, khách vào A và B có thể khác ở các biến chưa đo: chất lượng sản phẩm, giá, thời điểm nhận yêu cầu, khu vực, loại tài sản, mức ưu đãi, lịch sử quan hệ hoặc nhu cầu thực.

Để trả lời **“Nếu chuyển khách từ B sang A, tỷ lệ xác nhận có tăng không?”**, cần thiết kế nghiên cứu phù hợp: thử nghiệm ngẫu nhiên nếu khả thi và hợp lệ, hoặc mô hình/thiết kế quan sát có giả định được kiểm tra. EDA cung cấp cơ sở xây giả thuyết và chọn biến kiểm tra, không thay thế bước nhận diện tác động.

### 15.3. Hạn chế chọn kết quả đẹp sau khi đã xem dữ liệu

Nếu nhà phân tích đã thử 30 phân khúc và chỉ báo hai phân khúc có chênh lệch lớn nhất, người đọc cần biết kết quả được **chọn sau khi nhìn dữ liệu**. Nên lưu nhật ký khám phá: mục tiêu, biến thử, quy tắc loại trừ, số nhóm và lựa chọn báo cáo. Với câu hỏi được nâng thành giả thuyết chính thức, cân nhắc dữ liệu kiểm tra mới hoặc kế hoạch phân tích định trước.

**Không nên dùng ý nghĩa thống kê thay cho ý nghĩa kinh doanh.** Một thay đổi rất nhỏ có thể có p-value thấp ở mẫu cực lớn nhưng không đáng thay đổi sản phẩm; ngược lại, một chênh lệch quan trọng về vận hành có thể cần thêm dữ liệu trước khi quyết định.
 
## 16. Cách thực hiện tương tự bằng R

Nếu dự án làm việc bằng R, có thể dùng **data.frame**, **aggregate()** và phép tính theo nhóm. Ví dụ sau tái hiện chính bộ số giả định 200 yêu cầu:

~~~r
cells <- data.frame(
  segment = c("Mới", "Mới", "Quay lại", "Quay lại"),
  channel = c("A", "B", "A", "B"),
  n = c(80L, 20L, 20L, 80L),
  success = c(32L, 6L, 18L, 64L)
)

stopifnot(
  all(cells$n > 0),
  all(cells$success >= 0),
  all(cells$success <= cells$n)
)

cells$rate <- cells$success / cells$n

overall <- aggregate(
  cbind(n, success) ~ channel,
  data = cells,
  FUN = sum
)
overall$rate_pct <- 100 * overall$success / overall$n
print(overall)

# Cùng trọng số 50/50 ở cả hai kênh.
reference_weights <- c("Mới" = 0.5, "Quay lại" = 0.5)
stopifnot(
  abs(sum(reference_weights) - 1) < 1e-12,
  setequal(cells$segment, names(reference_weights))
)

cells$weighted_rate <- (
  cells$rate * unname(reference_weights[cells$segment])
)
std <- aggregate(
  weighted_rate ~ channel,
  data = cells,
  FUN = sum
)
std$standardized_pct <- 100 * std$weighted_rate
print(std)

stopifnot(
  overall$rate_pct[overall$channel == "A"] == 50,
  overall$rate_pct[overall$channel == "B"] == 70,
  abs(std$standardized_pct[std$channel == "A"] - 65) < 1e-10,
  abs(std$standardized_pct[std$channel == "B"] - 55) < 1e-10
)
~~~

Cần nhớ **R hay Python không quyết định mẫu số giúp người phân tích**. Cả hai có thể tính một quan hệ sai nếu nguồn không đúng grain, thiếu dữ liệu, phân khúc gán sai thời điểm hoặc trọng số chuẩn hóa không phù hợp câu hỏi.

Nếu có nhiều phân khúc, hãy giữ bảng số lượng/tỷ lệ và kiểm tra tổng; không để công cụ vẽ đồ thị tự động loại nhóm NA mà không báo.


## 17. Quy trình EDA hai biến và phân khúc có thể lặp lại

Một quy trình thường có tám bước. Nó giúp tránh việc mở notebook, thử nhiều biểu đồ rồi chỉ giữ hình phù hợp với cảm nhận ban đầu.

### Bước 1 — Xác định quyết định cần hỗ trợ

Ví dụ: “Có nên tăng ngân sách cho kênh B vì tỷ lệ xác nhận toàn kênh đang cao hơn A không?”. Chuyển thành câu hỏi EDA: “Chênh lệch tỷ lệ quan sát giữa A/B có tồn tại **trong những nhóm khách có đặc tính tương đối giống nhau** không, và phần nào đến từ khác biệt cơ cấu?”.

Nêu trước ngưỡng hành động nếu có; EDA chưa tự quyết định ngân sách.

### Bước 2 — Khóa đơn vị và định nghĩa hai biến

Xác nhận **request_id** là grain, kênh đo lúc tạo yêu cầu, thành công trong không quá 24 giờ và chỉ xét cohort đủ thời gian quan sát.

Với doanh thu hoặc điểm hài lòng, cần quy tắc đo tương ứng: tiền tệ, hoàn tiền, người được mời khảo sát, mức độ không phản hồi.

### Bước 3 — Lập danh sách phân khúc có lý do

Ví dụ loại khách tại lúc tạo, khu vực, thiết bị hoặc cohort. Không chọn vô hạn nhóm chỉ vì hệ thống có nhiều cột. Ưu tiên biến có liên quan rõ tới câu hỏi, được đo trước kết quả và có khả năng giải thích cơ cấu hoặc khác biệt.

### Bước 4 — Hồ sơ chất lượng và độ bao phủ

Kiểm tra ID duy nhất, tỷ lệ kết quả chưa rõ, nhãn thiếu, độ trễ nguồn và phân bố n theo các nhóm. Khi phát hiện một nhóm bị thiếu dữ liệu rõ rệt, ghi tác động có thể xảy ra trước khi so sánh tỷ lệ.

### Bước 5 — Tính quan hệ tổng thể với mẫu số rõ

Xuất bảng số lượng, tử số, mẫu số, tỷ lệ và chênh lệch điểm phần trăm. Với hai biến số, xem phân phối, scatter, quan hệ phi tuyến và mức độ ảnh hưởng của ngoại lệ.

### Bước 6 — Xem từng phân khúc và tỷ trọng cấu thành

Ít nhất so sánh hai thứ:

- **Trong mỗi phân khúc:** A so với B khác thế nào, số quan sát bao nhiêu?
- **Trong mỗi kênh:** Phân khúc mới/quay lại chiếm tỷ trọng bao nhiêu?

Nếu kết luận tổng và trong nhóm khác nhau, kiểm tra khả năng có nghịch lý Simpson hoặc thay đổi cơ cấu.

### Bước 7 — Phân tích độ nhạy và giới hạn

Thử các định nghĩa hợp lý về kỳ đo, ngoại lệ, nhóm thiếu hoặc cách chia phân khúc. Nếu dùng chuẩn hóa, nêu **quần thể tham chiếu** và kiểm tra có đủ dữ liệu ở các nhóm tương ứng không. Không coi kịch bản là dữ liệu quan sát mới.

### Bước 8 — Chuyển phát hiện thành quyết định kiểm chứng

Viết một câu kết quả, một câu giải thích khả dĩ, một câu giới hạn và một hành động tiếp theo. Ví dụ: “Cần kiểm tra cơ cấu khách và thiết kế đo ảnh hưởng của kênh trước khi chuyển ngân sách”; không quyết định chỉ dựa trên một tỷ lệ tổng hợp.

### Kết quả bàn giao tối thiểu

| Tài sản | Thành phần nên có |
| --- | --- |
| Metric contract | Đơn vị, nguồn, tử số/mẫu số, cửa sổ và thời điểm chốt |
| Bảng tổng thể | n, tử số, mẫu số, tỷ lệ/chỉ số và đơn vị |
| Bảng phân khúc | N trong từng ô, quan hệ trong nhóm và tỷ trọng cấu thành |
| Biểu đồ | Trục, chú thích, nhóm, kỳ, đối chiếu số học |
| Kiểm tra chất lượng | Thiếu, trùng, ngoại lệ, độ trưởng thành và ảnh hưởng đến KPI |
| Độ nhạy | Kịch bản đã thử, trọng số và giả định |
| Diễn giải | Phát hiện, khả năng giải thích, giới hạn nhân quả |
| Khuyến nghị | Câu hỏi kiểm định tiếp theo và điều kiện sử dụng kết quả |

## 18. Viết kết luận EDA cho người ra quyết định

Một kết luận chỉ viết “kênh B có conversion rate 70%” là **đúng nhưng chưa đủ**. Nó dễ gây hiểu nhầm nếu người nhận không biết phân khúc khách hàng khác nhau.

Với số liệu 200 yêu cầu giả định ở phần 5, một đoạn báo cáo thích hợp là:

> Trong quần thể được quan sát, kênh B có tỷ lệ xác nhận 24 giờ cao hơn A (**70% so với 50%, chênh 20 điểm phần trăm**). Tuy nhiên, khi tách theo loại khách tại lúc tạo yêu cầu, **A cao hơn B 10 điểm phần trăm trong cả nhóm khách mới và khách quay lại**. Kênh A có 80% yêu cầu từ khách mới, còn kênh B chỉ 20%; cơ cấu này giải thích được sự đảo chiều mô tả. Nếu chuẩn hóa hai kênh về cùng cơ cấu 50% mới–50% quay lại, tỷ lệ theo kịch bản là A 65%, B 55%. Do dữ liệu chỉ là quan sát, **chưa đủ căn cứ khẳng định chuyển lưu lượng từ B sang A sẽ làm tăng tỷ lệ xác nhận**. Đề xuất đối chiếu thêm khu vực, kỳ, loại tài sản và cân nhắc thiết kế kiểm định có cơ sở trước khi thay ngân sách.

Đoạn này phân biệt:

- **Số thực đo trong ví dụ:** A 50%, B 70%; số liệu theo nhóm.
- **Đặc điểm cấu thành:** tỷ trọng khách mới/quay lại theo kênh.
- **Kịch bản chuẩn hóa:** 65% và 55% với trọng số tham chiếu **do người phân tích chọn để minh họa**.
- **Điều chưa biết:** tác động nhân quả của kênh khi đổi phân bổ lưu lượng.

Không nên rút gọn câu kết luận thành “A chắc chắn tốt hơn B” vì mức so sánh phụ thuộc quyết định cần hỗ trợ. Nếu doanh nghiệp hỏi **tỷ lệ chuyển đổi hiện có của lưu lượng thật**, kết quả tổng thể 50% và 70% vẫn có giá trị mô tả. Nếu hỏi **so sánh kênh trên cơ cấu khách tương đương**, cần xét kết quả theo phân khúc hoặc chuẩn hóa. Nếu hỏi **tác động chuyển lưu lượng**, cần bằng chứng mạnh hơn EDA.

### 18.1. Cách ghi mức độ chắc chắn

Có thể dùng các mức diễn đạt:

| Mức bằng chứng | Cách diễn đạt phù hợp |
| --- | --- |
| Phát hiện mô tả trên dữ liệu đủ điều kiện | “Quan sát thấy”, “trong cohort này”, “tỷ lệ của nhóm...” |
| Mẫu hình cần kiểm chứng | “Gợi ý giả thuyết rằng”, “có thể liên quan đến”, “cần đối soát” |
| Phân tích độ nhạy | “Trong kịch bản trọng số 50/50”, “nếu giả định...” |
| Cơ chế chưa xác định | “Chưa thể kết luận nguyên nhân” |
| Kiểm định được thiết kế phù hợp | Nêu thiết kế, ước lượng, bất định, giả định và phạm vi suy rộng |

Một lời khuyên EDA có căn cứ đôi khi là **chưa thay đổi chính sách**, mà là xác minh nguyên nhân sai lệch cơ cấu hoặc làm thử nghiệm nhỏ trước.

## 19. Bài tập: phát hiện đảo chiều giữa tổng thể và phân khúc

*Tình huống sau độc lập với bộ dữ liệu 200 yêu cầu đã dùng phía trên; không cộng hai bộ số.*

Một nền tảng cho thuê muốn so sánh hai kênh **X** và **Y** theo tỷ lệ xác nhận trong 24 giờ. Mọi dòng đã được đối soát, có một request_id duy nhất, không phải test, đã đủ thời gian theo dõi. Nhóm **Mới** và **Quay lại** được gắn tại lúc tạo yêu cầu.

| Phân khúc | Kênh | Yêu cầu hợp lệ | Xác nhận đúng hạn |
| --- | --- | ---: | ---: |
| Mới | X | 60 | 27 |
| Mới | Y | 15 | 6 |
| Quay lại | X | 15 | 12 |
| Quay lại | Y | 60 | 45 |

**Yêu cầu:**

1. Tính tỷ lệ xác nhận của kênh X và Y **trên toàn bộ**.
2. Tính tỷ lệ X, Y **trong từng phân khúc** và chênh lệch X − Y theo điểm phần trăm.
3. Tính tỷ trọng khách mới/quay lại **trong từng kênh**. Vì sao cần bảng này?
4. Kết luận “kênh Y tốt hơn X” trên bảng tổng có còn đúng theo tỷ lệ quan sát trong từng phân khúc không? Gọi tên hiện tượng.
5. Chuẩn hóa tỷ lệ kênh X và Y về cơ cấu tham chiếu **50% khách mới, 50% khách quay lại**. Kết quả là gì?
6. Tính số yêu cầu và số xác nhận toàn nguồn. Đối chiếu các tổng để phát hiện lỗi cộng.
7. Đề xuất một biểu đồ tổng và một biểu đồ phân khúc, nêu rõ nơi hiển thị mẫu số.
8. Viết **một câu kết luận mô tả** và **một câu giới hạn** để trình bày với trưởng bộ phận Kinh doanh.
9. Nếu phát hiện kết quả xác nhận bị thiếu chủ yếu ở kênh X, cần kiểm tra điều gì trước khi xếp hạng kênh?
10. Trong bài toán khác, X là số lượt xem chi tiết và Y là doanh thu trên mỗi khách. Nên dùng loại biểu đồ và thước đo mô tả nào trước khi kết luận về mối liên hệ?

### Gợi ý tự đối chiếu

**1. Tỷ lệ toàn kênh.**

- X: mẫu số **60 + 15 = 75**, tử số **27 + 12 = 39** ⇒ **39/75 = 52%**.
- Y: mẫu số **15 + 60 = 75**, tử số **6 + 45 = 51** ⇒ **51/75 = 68%**.
- Nhìn toàn bộ, **Y cao hơn X 16 điểm phần trăm**.

**2. Trong từng phân khúc.**

- Khách mới: X **27/60 = 45%**; Y **6/15 = 40%** ⇒ X cao hơn **5 pp**.
- Khách quay lại: X **12/15 = 80%**; Y **45/60 = 75%** ⇒ X cao hơn **5 pp**.

**3. Cơ cấu.** Kênh X có **60/75 = 80% khách mới** và 20% quay lại; kênh Y có **15/75 = 20% khách mới** và 80% quay lại. Nhóm quay lại có tỷ lệ đúng hạn cao hơn, nên cơ cấu kênh góp phần tạo chênh lệch tổng.

**4. Đảo chiều.** **Y > X** trên tỷ lệ tổng nhưng **X > Y** trong cả hai phân khúc. Đây là một trường hợp minh họa **nghịch lý Simpson**; không phải bằng chứng có kênh nào gây ra chuyển đổi tốt hơn.

**5. Chuẩn hóa 50/50.**

\[
p_X^{std}=0{,}5\times45\%+0{,}5\times80\%=62{,}5\%,
\]

\[
p_Y^{std}=0{,}5\times40\%+0{,}5\times75\%=57{,}5\%.
\]

Kết quả trong kịch bản cơ cấu chung: **X 62,5%, Y 57,5%**.

**6. Tổng.** N = **60 + 15 + 15 + 60 = 150** yêu cầu; thành công = **27 + 6 + 12 + 45 = 90**, tỷ lệ toàn nguồn **90/150 = 60%**. Khách mới có **33/75 = 44%**; khách quay lại **57/75 = 76%**.

**7. Biểu đồ.** Biểu đồ cột tổng thể hiển thị 52% và 68% cùng n=75 mỗi kênh. Biểu đồ cột nhóm theo phân khúc hiển thị 45%/40% và 80%/75%, với n từng ô 60/15 và 15/60; nên kèm bảng cơ cấu.

**8. Báo cáo.** “Ở dữ liệu này, tỷ lệ xác nhận quan sát của Y cao hơn X 16 điểm phần trăm, nhưng X cao hơn Y 5 điểm phần trăm trong từng phân khúc mới/quay lại.” “Cơ cấu phân khúc khác nhau và các yếu tố chưa đo khiến chúng ta **chưa đủ căn cứ suy luận tác động nhân quả** của việc đổi kênh.”

**9. Thiếu dữ liệu.** Kiểm tra tỷ lệ và nguyên nhân thiếu theo kênh/nhóm, lịch sử trạng thái server, ID nối, dữ liệu đến muộn, độ trưởng thành của cohort; không tự coi mọi kết quả thiếu là thất bại hoặc xóa chúng mà không đánh giá tác động.

**10. Hai biến số.** Bắt đầu bằng **scatter plot**, phân bố, số quan sát, ngoại lệ và có thể tính **Pearson/Spearman** nếu phù hợp; tách theo nhóm hoặc cohort khi có lý do. Không suy rằng lượt xem gây ra doanh thu chỉ từ tương quan.

## 20. Checklist trước khi kết luận về quan hệ hai biến

- [ ] Câu hỏi kinh doanh và quyết định cần hỗ trợ đã rõ.
- [ ] Xác định đúng **đơn vị quan sát**, tránh nhầm người với yêu cầu hoặc giao dịch.
- [ ] X, Y có định nghĩa, đơn vị, thời điểm và nguồn được kiểm chứng.
- [ ] Tử số, mẫu số, điều kiện đủ tư cách và cửa sổ quan sát được ghi rõ nếu dùng tỷ lệ.
- [ ] Đã chọn phương pháp đúng với kiểu biến, không dùng Pearson cho mọi câu hỏi.
- [ ] Đã xem số lượng, phân phối, giá trị thiếu và ngoại lệ trước khi diễn giải quan hệ.
- [ ] Với hai biến định tính, có bảng chéo và biết tỷ lệ theo hàng/cột/toàn bảng khác nhau.
- [ ] Với hai biến số, xem scatter, độ tuyến tính, điểm có ảnh hưởng mạnh và các cụm.
- [ ] Với định tính–định lượng, xem cả trung bình, trung vị và phân phối khi cần.
- [ ] Đã kiểm tra **quan hệ toàn bộ** và **quan hệ trong từng phân khúc liên quan**.
- [ ] Có kiểm tra tỷ trọng cấu thành của các phân khúc trong từng nhóm X.
- [ ] Có xem khả năng nghịch lý Simpson khi chiều hoặc độ lớn quan hệ thay đổi.
- [ ] Phân khúc được gắn đúng **thời điểm**, không dùng thông tin sau kết quả sai mục đích.
- [ ] Có kiểm tra nhóm ít quan sát, không chỉ đọc tỷ lệ làm tròn.
- [ ] Không bỏ qua nhóm thiếu hoặc ID không nối được mà không báo mức ảnh hưởng.
- [ ] Có kiểm tra trùng khóa, JOIN fanout, sai timestamp, sai đơn vị và độ trễ nguồn.
- [ ] Nếu chuẩn hóa, ghi rõ **trọng số tham chiếu** và phạm vi nhóm có dữ liệu.
- [ ] Nếu chia bin hoặc loại ngoại lệ, ghi tiêu chí và phân tích độ nhạy hợp lý.
- [ ] Nếu thử nhiều nhóm/giả thuyết, ghi rõ phát hiện còn mang tính **khám phá**.
- [ ] Không dùng quan hệ quan sát để khẳng định quan hệ nhân quả hoặc dự báo chắc chắn.
- [ ] Bảng, biểu đồ, số liệu trong diễn giải và các mẫu số đã được đối chiếu.
- [ ] Báo cáo kết quả mô tả, giả thuyết, giới hạn và bước kiểm định tiếp theo.
- [ ] Chỉ dùng dữ liệu và đầu ra trong phạm vi quyền truy cập, công bố được cho phép.

**Ghi nhớ:** Khám phá quan hệ hai biến là bước **đọc đúng quan hệ giữa X và Y trong một quần thể được định nghĩa rõ**. Khám phá trong từng phân khúc giúp phát hiện **mẫu hình bị che khuất, khác biệt cơ cấu và tình huống đảo chiều như nghịch lý Simpson**. Luôn xem số lượng, mẫu số, thời điểm, chất lượng nguồn và giới hạn suy luận trước khi biến một biểu đồ hoặc một hệ số tương quan thành khuyến nghị kinh doanh.
