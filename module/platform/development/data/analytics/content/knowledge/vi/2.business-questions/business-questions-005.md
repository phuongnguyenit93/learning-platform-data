# Tách triệu chứng kinh doanh khỏi nguyên nhân được giả định

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện **triệu chứng kinh doanh** (điều đang xảy ra) và phân biệt nó với **nguyên nhân được giả định** (lời giải thích chưa được kiểm chứng).
2. Viết lại một yêu cầu mang sẵn kết luận thành câu hỏi phân tích trung lập, đo lường được và phục vụ quyết định.
3. Lập các giả thuyết cạnh tranh, xác định bằng chứng cần thu thập và lựa chọn phương pháp kiểm tra phù hợp.
4. Phân biệt mô tả, mối liên hệ thống kê và bằng chứng nhân quả trước khi đề xuất hành động.

Trong module **DATA_ANALYTICS**, công việc bắt đầu từ việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Python hoặc R có thể giúp khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo. Tuy nhiên, nếu câu hỏi ban đầu đã mặc định một nguyên nhân chưa được xác nhận, phân tích rất dễ trở thành quá trình tìm số liệu để củng cố niềm tin có sẵn. Bài học thuộc phần **Câu hỏi kinh doanh** tập trung sửa sai lệch này ngay từ đầu.

## 1. Triệu chứng, giả thuyết nguyên nhân và nguyên nhân đã được kiểm chứng

Hãy xem yêu cầu thường gặp:

> “Tỷ lệ đăng ký đang giảm vì biểu mẫu đăng ký quá dài. Hãy chứng minh điều đó để nhóm sản phẩm rút gọn biểu mẫu.”

Câu trên chứa **hai mệnh đề khác nhau**:

- “Tỷ lệ đăng ký đang giảm” là một **triệu chứng cần xác nhận** bằng chỉ số, phạm vi thời gian và mẫu số.
- “Vì biểu mẫu đăng ký quá dài” là **giả thuyết giải thích**; chưa có đủ bằng chứng để xem đây là nguyên nhân thực sự.

Việc “rút gọn biểu mẫu” lại là **hành động đề xuất**, có chi phí và rủi ro riêng. Nếu gộp cả ba thành một yêu cầu, nhóm phân tích có thể bỏ qua nguyên nhân khác như thay đổi nguồn truy cập, người dùng mới khác người dùng cũ, lỗi ghi nhận sự kiện hoặc chương trình khuyến mãi kết thúc.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Triệu chứng** | Chỉ số hoặc kết quả kinh doanh nào đang thay đổi? | Tỷ lệ đăng ký trên lượt truy cập giảm từ 10% xuống 7,5%. |
| **Giả thuyết nguyên nhân** | Cơ chế nào *có thể* tạo ra thay đổi đó? | Biểu mẫu chậm hơn khiến khách bỏ đăng ký; hoặc tỷ trọng truy cập chất lượng thấp tăng. |
| **Bằng chứng kiểm tra** | Quan sát hay phép thử nào giúp phân biệt các giả thuyết? | So sánh theo kênh, thiết bị, bước trong phễu; kiểm tra log; thử nghiệm thay đổi biểu mẫu. |
| **Kết luận có giới hạn** | Bằng chứng hỗ trợ hoặc bác bỏ điều gì, còn bất định nào? | Chênh lệch tổng thể trùng với thay đổi tỷ trọng kênh; chưa có bằng chứng biểu mẫu gây giảm. |
| **Hành động** | Cần làm gì tiếp và sẽ đánh giá bằng cách nào? | Kiểm tra hiệu quả từng kênh và chất lượng tracking trước khi quyết định sửa giao diện. |

**Triệu chứng không tự chỉ ra nguyên nhân.** “Doanh thu giảm”, “tỷ lệ hủy tăng”, “khách ít quay lại” và “chi phí thu hút khách tăng” đều có thể do nhiều cơ chế khác nhau. Ngay cả khi nguyên nhân được người có kinh nghiệm đề xuất rất hợp lý, nó vẫn là **giả thuyết** cho đến khi có bằng chứng phù hợp.

Một cách đặt câu hỏi tốt hơn là:

> “Tỷ lệ đăng ký giảm bao nhiêu, ở nhóm nào và từ thời điểm nào? Sự thay đổi có liên quan đến cơ cấu nguồn truy cập, hành trình đăng ký, yếu tố mùa vụ hoặc chất lượng dữ liệu không? Cần bằng chứng gì trước khi quyết định sửa biểu mẫu?”

## 2. Chốt định nghĩa của triệu chứng trước khi tìm nguyên nhân

Một phát biểu như “khách hàng giảm” chưa đủ rõ để phân tích. Cần biến nó thành một **định nghĩa đo lường** có thể lặp lại.

| Thành phần cần làm rõ | Câu hỏi gợi ý |
| --- | --- |
| **Chỉ số** | Đang nói đến số khách, số đơn, tỷ lệ chuyển đổi, doanh thu hay giá trị trên mỗi khách? |
| **Tử số và mẫu số** | “Tỷ lệ đăng ký” lấy số lượt hoàn tất đăng ký chia cho số phiên, số người dùng hay số người bắt đầu biểu mẫu? |
| **Đơn vị phân tích** | Một dòng dữ liệu tương ứng với sự kiện, phiên truy cập, người dùng hay tài khoản? |
| **Mốc so sánh** | So với kỳ trước, cùng kỳ, mục tiêu, nhóm đối chứng hay một mốc lịch sử? |
| **Phạm vi** | Quốc gia, kênh, sản phẩm, thiết bị, phân khúc và nhóm khách hàng nào? |
| **Thời điểm** | Sự thay đổi bắt đầu khi nào? Có trùng chiến dịch, bản phát hành hoặc thay đổi tracking không? |
| **Tác động kinh doanh** | Mức giảm ảnh hưởng bao nhiêu đơn hàng, doanh thu, lợi nhuận hay trải nghiệm khách? |

Ví dụ, “số đăng ký giảm 25%” và “tỷ lệ đăng ký giảm 25% tương đối” là hai triệu chứng khác nhau nếu lượng truy cập cũng biến động. So sánh **tỷ lệ** mà không kiểm tra **tử số, mẫu số và cơ cấu nhóm** có thể dẫn đến sai hướng điều tra.

Với dữ liệu sự kiện, phải kiểm tra định nghĩa “đăng ký thành công”, việc ghi nhận trùng, thiếu sự kiện trên một nền tảng, bot, múi giờ, độ trễ đồng bộ và thay đổi phiên bản SDK. Một sự cố tracking có thể khiến số liệu *trông như* giảm dù hành vi thực tế không thay đổi tương ứng.

## 3. Ví dụ: tỷ lệ đăng ký giảm có phải do biểu mẫu?

Giả sử một dịch vụ trực tuyến nhận được phản ánh: “Tuần B chuyển đổi thấp hơn tuần A vì giao diện biểu mẫu mới khó dùng hơn”.

Nhóm phân tích có dữ liệu **giả định phục vụ học tập** sau, trong hai tuần liên tiếp, với cùng cách định nghĩa lượt truy cập hợp lệ và đăng ký hoàn tất. Mỗi lượt được gán vào đúng một kênh; số đăng ký là tập con của lượt truy cập. Đây không phải số liệu doanh nghiệp thực tế.

| Tuần | Nguồn truy cập | Lượt truy cập hợp lệ | Đăng ký thành công | Tỷ lệ đăng ký |
| --- | --- | ---: | ---: | ---: |
| A | Tìm kiếm tự nhiên | 1.000 | 150 | 15,0% |
| A | Quảng cáo trả phí | 1.000 | 50 | 5,0% |
| **A – tổng** | | **2.000** | **200** | **10,0%** |
| B | Tìm kiếm tự nhiên | 500 | 75 | 15,0% |
| B | Quảng cáo trả phí | 1.500 | 75 | 5,0% |
| **B – tổng** | | **2.000** | **150** | **7,5%** |

### 3.1. Quan sát đúng triệu chứng

Tỷ lệ đăng ký chung của tuần A là:

\[
\frac{200}{2.000} \times 100\% = 10\%.
\]

Tỷ lệ của tuần B là:

\[
\frac{150}{2.000} \times 100\% = 7{,}5\%.
\]

Như vậy, tỷ lệ chung giảm **2,5 điểm phần trăm**, tương ứng **25% tương đối** so với mức 10% ban đầu. Số đăng ký cũng giảm từ 200 xuống 150, tức giảm 50 đăng ký khi tổng lượt truy cập vẫn là 2.000.

Đây là triệu chứng đã xác định được trong **bộ số liệu minh họa**. Nhưng hai kênh đều giữ nguyên tỷ lệ đăng ký riêng: 15% ở tìm kiếm tự nhiên và 5% ở quảng cáo trả phí.

### 3.2. Kiểm tra một lời giải thích cạnh tranh

Cơ cấu truy cập thay đổi:

- Tuần A: 50% lượt truy cập từ tìm kiếm tự nhiên, 50% từ quảng cáo.
- Tuần B: 25% từ tìm kiếm tự nhiên, 75% từ quảng cáo.

Tỷ lệ chung là **trung bình có trọng số theo số lượt truy cập**, không phải một tỷ lệ độc lập với cấu phần:

\[
\begin{aligned}
\text{Tuần A}&=0{,}50\times15\%+0{,}50\times5\%=10\%,\\
\text{Tuần B}&=0{,}25\times15\%+0{,}75\times5\%=7{,}5\%.
\end{aligned}
\]

Nếu giữ **tỷ trọng kênh của tuần A** và áp **tỷ lệ theo kênh của tuần B**, kết quả chuẩn hóa vẫn là 10%. Trong bộ số liệu được thiết kế đơn giản này, toàn bộ chênh lệch tỷ lệ tổng hợp có thể được **giải thích bằng phép tính cơ cấu kênh** mà không cần giả định tỷ lệ từng kênh xấu đi.

Đây là ví dụ về **hiệu ứng thay đổi cơ cấu (mix effect)**: chỉ số chung giảm dù chỉ số ở từng nhóm không giảm. Nó chưa chứng minh điều gì khiến cơ cấu kênh thay đổi; cũng chưa xác nhận biểu mẫu không có vấn đề nào khác. Nếu dữ liệu là một mẫu của quá trình ngẫu nhiên, tỷ lệ quan sát bằng nhau giữa hai tuần không đồng nghĩa tỷ lệ thực trong quần thể chắc chắn bằng nhau.

Điều cần tránh là kết luận “biểu mẫu gây giảm chuyển đổi” chỉ từ chỉ số chung. Quyết định “cắt quảng cáo trả phí” cũng chưa đủ căn cứ nếu chưa biết chi phí thu hút một đăng ký hợp lệ, chất lượng khách, giá trị vòng đời và lợi nhuận theo kênh.

### 3.3. Phép tính minh họa bằng Python

Đoạn mã dưới đây kiểm tra lại phép tổng hợp và chuẩn hóa tỷ trọng. Có thể triển khai cùng logic bằng R; ở đây sử dụng pandas để tập trung vào tư duy phân tích.

~~~python
import pandas as pd

df = pd.DataFrame([
    {"tuan": "A", "kenh": "organic", "truy_cap": 1000, "dang_ky": 150},
    {"tuan": "A", "kenh": "paid",    "truy_cap": 1000, "dang_ky": 50},
    {"tuan": "B", "kenh": "organic", "truy_cap": 500,  "dang_ky": 75},
    {"tuan": "B", "kenh": "paid",    "truy_cap": 1500, "dang_ky": 75},
])

assert (df["truy_cap"] > 0).all()
assert (df["dang_ky"].between(0, df["truy_cap"])).all()
df["ty_le"] = df["dang_ky"] / df["truy_cap"]

tong_hop = df.groupby("tuan")[["truy_cap", "dang_ky"]].sum()
tong_hop["ty_le"] = tong_hop["dang_ky"] / tong_hop["truy_cap"]
print(tong_hop)  # A: 0.10, B: 0.075

a = df[df["tuan"] == "A"].set_index("kenh")
b = df[df["tuan"] == "B"].set_index("kenh")
assert set(a.index) == set(b.index)

trong_so_goc = a["truy_cap"] / a["truy_cap"].sum()
ty_le_b_chuan_hoa = (trong_so_goc * b["ty_le"]).sum()
print(f"Ty le B voi co cau kenh A: {ty_le_b_chuan_hoa:.1%}")  # 10.0%
~~~

Trên dữ liệu thật, cần xác minh hai tuần có cùng định nghĩa tracking, phân loại kênh và quy tắc khử trùng; chỉ sau đó kết quả mới có thể dùng để phân tích nguyên nhân.

## 4. Xây dựng các giả thuyết cạnh tranh

Thay vì hỏi “Tại sao biểu mẫu gây giảm đăng ký?”, hãy hỏi “**Những cơ chế nào có thể khiến chỉ số đăng ký giảm?**”. Sau đó tạo tập giả thuyết đủ rộng để không khóa tư duy vào một lời giải thích.

~~~text
Tỷ lệ đăng ký chung giảm
│
├─ A. Cơ cấu người truy cập thay đổi
│  └─ Tỷ trọng kênh, địa lý, thiết bị, khách mới/cũ khác trước
│
├─ B. Hành trình đăng ký thay đổi
│  └─ Tốc độ trang, lỗi kỹ thuật, bước điền biểu mẫu, xác thực
│
├─ C. Nhu cầu hoặc giá trị đề xuất thay đổi
│  └─ Nội dung quảng cáo, mức giá, ưu đãi, đối thủ, mùa vụ
│
└─ D. Cách đo lường thay đổi
   └─ Tracking thiếu, đổi định nghĩa, trùng sự kiện, sai phân loại
~~~

Các nhánh này là **khung điều tra**, không phải bốn nguyên nhân đã được xác nhận. Chúng cũng không nhất thiết loại trừ nhau: cùng lúc có thể xảy ra thay đổi kênh, lỗi giao diện và sai lệch đo lường.

| Giả thuyết | Điều có thể quan sát nếu giả thuyết đúng | Dữ liệu cần | Phép kiểm tra đầu tiên |
| --- | --- | --- | --- |
| **H1 — Cơ cấu kênh thay đổi** | Tỷ lệ tổng thể đổi theo tỷ trọng kênh, trong khi tỷ lệ từng kênh ít biến động. | Truy cập và đăng ký theo kênh, tuần, quy tắc gắn nguồn. | Phân khúc và chuẩn hóa cơ cấu theo kỳ gốc. |
| **H2 — Biểu mẫu gặp vấn đề** | Tỷ lệ bỏ dở tại bước cụ thể tăng sau bản cập nhật, tập trung ở nhóm bị ảnh hưởng. | Sự kiện từng bước, phiên bản giao diện, lỗi, độ trễ, thiết bị. | So sánh phễu theo phiên bản/thiết bị; kiểm tra log và tái hiện lỗi. |
| **H3 — Chất lượng khách hoặc thông điệp quảng cáo đổi** | Ý định đăng ký và hành vi trước biểu mẫu khác nhau theo chiến dịch. | Chiến dịch, nội dung quảng cáo, nguồn, khách mới/cũ, hành vi. | So sánh phân khúc tương đồng và thời điểm đổi chiến dịch. |
| **H4 — Tracking bị lỗi** | Số đăng ký ở hệ thống nghiệp vụ không khớp số sự kiện analytics, chênh lệch xuất hiện từ một bản phát hành. | Log máy chủ, cơ sở dữ liệu đăng ký, sự kiện analytics, lịch triển khai. | Đối soát theo ngày và kiểm tra tỷ lệ ghi nhận sự kiện. |

**Bằng chứng phản chứng** rất quan trọng. Nếu muốn kiểm tra H2, cần chủ động tìm nhóm *không chịu thay đổi biểu mẫu*, thời điểm *chưa triển khai* hoặc các bước phễu *không liên quan*. Nếu kết quả không đi theo dự đoán của H2, phải hạ mức tin cậy của giả thuyết thay vì chỉ tìm thêm ví dụ thuận chiều.

Trong thực tế có thể ưu tiên thứ tự kiểm tra bằng ba tiêu chí: **tác động kinh doanh dự kiến**, **khả năng phân biệt giả thuyết bằng dữ liệu hiện có** và **chi phí/thời gian kiểm tra**. Việc đối soát tracking và phân khúc thường rẻ hơn một đợt thay đổi sản phẩm lớn.

## 5. Phân biệt bằng chứng mô tả với bằng chứng nhân quả

Một khó khăn cốt lõi là quan sát “X xảy ra cùng Y” không đủ để kết luận “X gây ra Y”.

| Mức bằng chứng | Ví dụ phát biểu | Điều có thể kết luận |
| --- | --- | --- |
| **Mô tả** | Tỷ lệ đăng ký tuần B là 7,5%, thấp hơn tuần A 10%. | Chỉ số đo được đã thay đổi trong phạm vi dữ liệu. |
| **Liên hệ/đồng biến** | Nhóm gặp lỗi biểu mẫu có tỷ lệ đăng ký thấp hơn. | Hai hiện tượng liên quan; nguyên nhân và hướng tác động chưa được xác định. |
| **Cơ chế được củng cố** | Log xác nhận lỗi chặn nút gửi trên phiên bản cụ thể; khách không thể hoàn tất bước đó. | Có cơ chế kỹ thuật hợp lý và bằng chứng trực tiếp tại bước lỗi. Vẫn cần ước lượng ảnh hưởng lên chỉ số chung. |
| **Đánh giá tác động nhân quả** | Thử nghiệm ngẫu nhiên bản sửa so với bản cũ cho thấy chênh lệch chuyển đổi, phân tích cùng độ bất định. | Trong phạm vi thử nghiệm được thiết kế và thực hiện đúng, có bằng chứng về tác động của thay đổi. |

Ba lỗi suy luận cần cảnh giác:

1. **Nhầm thứ tự thời gian với nhân quả:** bản cập nhật xuất hiện trước đợt giảm chuyển đổi không có nghĩa bản cập nhật gây ra sự giảm đó.
2. **Bỏ qua yếu tố gây nhiễu:** người dùng của hai kênh có thể khác về nhu cầu; so sánh thô giữa hai nhóm dễ gán nhầm tác động cho giao diện.
3. **Chọn mẫu sau khi kết quả xảy ra:** chỉ phân tích những người đã bắt đầu biểu mẫu có thể bỏ qua thay đổi trước bước đó; chỉ nhìn khách còn hoạt động có thể gây sai lệch do loại người rời đi.

Không phải mọi câu hỏi đều cần thử nghiệm A/B. Nếu dữ liệu bị ghi nhận sai, ưu tiên sửa phép đo. Nếu một lỗi kỹ thuật có thể tái hiện rõ và gây chặn giao dịch, nhóm có thể cần khắc phục theo quy trình vận hành. Khi muốn ước lượng **mức cải thiện do một can thiệp** tạo ra, thử nghiệm ngẫu nhiên là lựa chọn mạnh khi khả thi và phù hợp đạo đức; nếu không, có thể dùng phương pháp quan sát như chuỗi thời gian gián đoạn hoặc chênh lệch trong chênh lệch, nhưng phải kiểm tra các giả định của từng phương pháp.

Với A/B test, cần xác định trước đối tượng đủ điều kiện, đơn vị ngẫu nhiên hóa, chỉ số chính, chỉ số bảo vệ, mức tác động tối thiểu đáng quan tâm, cỡ mẫu và quy tắc dừng. Chỉ nhìn p-value sau khi liên tục kiểm tra giữa chừng có thể dẫn tới kết luận quá tự tin.

## 6. Chuyển một yêu cầu thiên lệch thành kế hoạch phân tích

Có thể áp dụng quy trình sáu bước sau cho các vấn đề như doanh thu giảm, churn tăng, chi phí quảng cáo tăng hoặc mức độ sử dụng sản phẩm đi xuống.

### Bước 1 — Tách điều quan sát được khỏi điều đang tin

Viết hai câu riêng:

- **Điều quan sát:** “Tỷ lệ đăng ký tuần B thấp hơn tuần A 2,5 điểm phần trăm trong dữ liệu đang dùng.”
- **Điều giả định:** “Biểu mẫu mới có thể khiến người dùng bỏ đăng ký nhiều hơn.”

Không sử dụng “do”, “vì”, “chắc chắn”, “đã chứng minh” trong phần triệu chứng nếu chưa có bằng chứng nhân quả.

### Bước 2 — Chuyển thành câu hỏi trung lập

Ví dụ: “Những yếu tố nào giải thích sự thay đổi tỷ lệ đăng ký giữa tuần A và B, mức đóng góp của từng yếu tố và bằng chứng nào cần có trước khi thay đổi sản phẩm?”

Câu hỏi này cho phép H2 đúng, sai hoặc chỉ đúng ở một phân khúc. Nó không mặc định câu trả lời.

### Bước 3 — Thiết kế phép đo và xác nhận độ tin cậy

Lập danh sách chỉ số, công thức, nguồn, đơn vị, thời gian và bộ lọc. Xác định các phép đối soát giữa nguồn analytics và hệ thống nghiệp vụ. Với funnel, quy định cách xử lý người dùng quay lại, phiên nhiều thiết bị, nhiều lần gửi biểu mẫu và những đơn hàng/đăng ký bị đảo trạng thái.

### Bước 4 — Phân rã và so sánh có cấu trúc

Quan sát cả tổng thể và các nhóm như kênh, thiết bị, khách mới/cũ, địa lý, bản phát hành, nhóm sản phẩm. Tách ảnh hưởng **quy mô** (số lượt truy cập), **cơ cấu** (tỷ trọng phân khúc) và **hiệu suất trong nhóm** (tỷ lệ đăng ký). Kiểm tra các khoảng thời gian trước và sau biến động để tránh chọn một mốc bất thường.

### Bước 5 — Đánh giá giả thuyết và độ bất định

Với từng giả thuyết, ghi rõ điều gì sẽ ủng hộ, điều gì sẽ bác bỏ, giả định nào còn chưa kiểm chứng và dữ liệu nào còn thiếu. Khi dùng mẫu để suy luận cho quần thể, có thể tính khoảng tin cậy hoặc thực hiện kiểm định phù hợp; ý nghĩa thống kê không thay thế ý nghĩa kinh doanh.

### Bước 6 — Đưa ra quyết định có điều kiện

Kết quả điều tra cần dẫn đến một trong các quyết định cụ thể: **triển khai**, **kiểm chứng thêm**, **theo dõi có mốc đánh giá**, hoặc **dừng giả thuyết**. Cần có người chịu trách nhiệm, KPI chính, chỉ số bảo vệ và điều kiện đánh giá lại.

Một mẫu báo cáo ngắn có thể dùng:

| Trường | Nội dung cần ghi |
| --- | --- |
| **Vấn đề** | Chỉ số gì thay đổi, bao nhiêu, ở đâu và từ khi nào? |
| **Dữ liệu đã xác minh** | Định nghĩa, nguồn, phạm vi, các đối soát quan trọng. |
| **Phát hiện** | Kết quả ở tổng thể và các phân khúc; phép so sánh liên quan. |
| **Giả thuyết** | Những cơ chế khả dĩ và bằng chứng ủng hộ/phản chứng. |
| **Mức chắc chắn** | Mô tả, liên hệ hay tác động nhân quả; các hạn chế còn lại. |
| **Khuyến nghị** | Hành động hoặc phép kiểm chứng tiếp theo, người phụ trách, thước đo thành công. |

## 7. Các dấu hiệu của một câu hỏi kinh doanh đang “gài” sẵn nguyên nhân

| Yêu cầu ban đầu | Vấn đề | Câu hỏi được viết lại |
| --- | --- | --- |
| “Hãy chứng minh doanh thu giảm do quảng cáo kém.” | Quy định sẵn kết luận trước khi phân tích. | “Doanh thu giảm do thay đổi lượng truy cập, chuyển đổi, giá trị đơn hay cơ cấu khách như thế nào?” |
| “Khách hủy dịch vụ vì giá tăng, cần giảm giá bao nhiêu?” | Gộp triệu chứng, giả thuyết và giải pháp. | “Tỷ lệ hủy thay đổi theo thời gian, nhóm giá và thời điểm gia hạn ra sao? Có bằng chứng giá gây hủy không?” |
| “Ứng dụng chậm nên người dùng không quay lại.” | Nhầm liên hệ hoặc một số phàn nàn thành nguyên nhân chính. | “Khả năng quay lại liên quan thế nào đến tốc độ, lỗi và những đặc điểm người dùng khác?” |
| “Chuyển đổi mobile giảm, hãy thiết kế lại màn hình.” | Chưa kiểm tra kênh, thiết bị, phễu hoặc tracking. | “Chuyển đổi mobile giảm ở bước nào, phiên bản nào và nhóm người dùng nào; cần can thiệp ở đâu?” |
| “Sau chiến dịch mới số đơn tăng, vậy chiến dịch thành công.” | Không có đối chứng hoặc phản thực. | “Số đơn tăng hơn mức kỳ vọng không chạy chiến dịch bao nhiêu, với chi phí và các yếu tố đồng thời nào?” |

Khi trao đổi với bên yêu cầu, không cần bác bỏ trực diện kinh nghiệm của họ. Có thể nói: **“Đó là một giả thuyết đáng kiểm tra. Để quyết định đúng, tôi sẽ tách phần đã quan sát khỏi phần cần chứng minh và kiểm tra thêm các giải thích khác.”** Cách này giữ được giá trị tri thức chuyên môn mà không biến nó thành kết luận chưa có bằng chứng.

## 8. Bài tập thực hành

Một dịch vụ theo mô hình thuê bao báo cáo tỷ lệ **hủy trong tháng** tăng và cho rằng “khách rời đi vì tăng giá”. Dữ liệu dưới đây là **giả định**, hai tháng sử dụng cùng định nghĩa khách đang hoạt động tại đầu tháng và khách hủy trong tháng:

| Tháng | Khách hoạt động đầu tháng | Khách hủy trong tháng | Ghi chú |
| --- | ---: | ---: | --- |
| Tháng 1 | 10.000 | 500 | Chưa có thay đổi giá công bố. |
| Tháng 2 | 8.000 | 560 | Có thông báo gói giá mới cho **khách đăng ký mới**; chưa rõ khách hiện tại có bị thay đổi điều kiện hay không. |

Hãy thực hiện:

1. Tính tỷ lệ hủy mỗi tháng và độ tăng theo **điểm phần trăm** và theo **phần trăm tương đối**.
2. Viết một câu **triệu chứng** chỉ chứa điều dữ liệu đã xác nhận; viết riêng câu **giả thuyết nguyên nhân**.
3. Nêu ít nhất ba giải thích cạnh tranh, trong đó có một khả năng liên quan đến cách đo hoặc cơ cấu nhóm.
4. Với giả thuyết “tăng giá gây hủy”, xác định dữ liệu tối thiểu cần có và một phép kiểm tra có khả năng bác bỏ nó.
5. Đề xuất quyết định tạm thời trước khi đủ bằng chứng, cùng KPI theo dõi và điều kiện đánh giá tiếp.

### Tự đối chiếu

<details>
<summary>Gợi ý lời giải và tiêu chí đánh giá</summary>

- Tháng 1: \(500/10.000=5\%\). Tháng 2: \(560/8.000=7\%\). Tỷ lệ hủy tăng **2 điểm phần trăm**, tương ứng **40% tương đối** so với 5%.
- **Triệu chứng:** “Tỷ lệ hủy theo số khách hoạt động đầu tháng tăng từ 5% lên 7% trong hai tháng được quan sát.” Chưa nói nguyên nhân.
- **Giả thuyết:** “Thay đổi giá có thể làm tăng tỷ lệ hủy ở những khách thực sự chịu ảnh hưởng điều kiện giá.”
- **Giả thuyết cạnh tranh:** dịch vụ gặp lỗi hoặc chất lượng giảm; nhu cầu theo mùa; cơ cấu khách mới/cũ hoặc thời gian sử dụng khác nhau; thay đổi định nghĩa khách hoạt động/hủy; một chiến dịch trước đó đưa vào nhóm khách có xu hướng hủy cao.
- **Kiểm tra giá:** cần dữ liệu mức giá **thực tế áp dụng cho từng khách**, ngày nhận thông báo, ngày gia hạn, ngày hủy, nhóm không đổi giá và các khác biệt nền. Nếu phần lớn khách hủy không thuộc nhóm chịu thay đổi giá, giả thuyết “tăng giá trực tiếp gây ra phần lớn số hủy” bị suy yếu. So sánh trước/sau giữa nhóm ảnh hưởng và nhóm không ảnh hưởng chỉ cho bằng chứng nhân quả nếu các giả định về khả năng so sánh được bảo vệ.
- **Quyết định tạm thời:** đối soát dữ liệu, xác định ai thực sự bị đổi giá, phân tích theo cohort và điều tra lý do hủy trước khi giảm giá đại trà. Theo dõi tỷ lệ hủy theo nhóm đủ điều kiện, số khách hủy, doanh thu ròng và khiếu nại; thống nhất mốc đánh giá sau khi có đủ dữ liệu.

Một lời giải tốt phải nêu rõ **thông tin nào đã biết** và **điều gì cần kiểm chứng**, thay vì chỉ đưa ra phép tính đúng.

</details>

## Ghi nhớ

**Triệu chứng mô tả thay đổi cần giải quyết; nguyên nhân được giả định giải thích vì sao thay đổi có thể xảy ra.** Hai phần phải được ghi riêng trong đầu bài phân tích.

Quy trình hữu ích là **định nghĩa chỉ số → xác minh dữ liệu → phân rã hiện tượng → đặt các giả thuyết cạnh tranh → tìm bằng chứng phản chứng → đánh giá mức chắc chắn → quyết định và đo kết quả**.

Chất lượng phân tích kinh doanh phụ thuộc vào khả năng **đặt câu hỏi đúng trước khi chọn công cụ**. Python, R, kiểm định thống kê hoặc thử nghiệm chỉ phát huy giá trị khi người phân tích không nhầm một lời giải thích hợp lý với nguyên nhân đã được chứng minh.
