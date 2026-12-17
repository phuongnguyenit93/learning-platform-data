# Đánh giá độ nhạy của kết luận khi thay đổi giả định và quy tắc loại mẫu

Một kiểm định giả thuyết có thể cho kết quả “có ý nghĩa thống kê” khi dùng một tập dữ liệu, nhưng chuyển thành “chưa đủ bằng chứng” sau khi loại một số tài khoản thử nghiệm, thay đổi cách xử lý dữ liệu thiếu hoặc điều chỉnh mô hình. Vấn đề cần giải quyết trong **DATA_ANALYTICS** không chỉ là tìm một p-value, mà còn là trả lời: **“Kết luận có đáng tin dưới những cách xử lý dữ liệu hợp lý khác hay chỉ phụ thuộc một lựa chọn mong manh?”**

Bài thuộc chương **Kiểm định nâng cao** hướng dẫn **sensitivity analysis** (phân tích độ nhạy) và **robustness checks** (kiểm tra độ vững) khi thay đổi **giả định** và **quy tắc loại mẫu**. Ta sẽ bắt đầu bằng một **câu hỏi kinh doanh** và một phân tích chính đã định trước, sau đó kiểm tra từng thay đổi trong tập đơn vị, cách ghi nhận kết quả, cửa sổ đo, giả định mô hình và thiết kế kiểm định. Cách làm này phục vụ mục tiêu chuyển câu hỏi kinh doanh thành kế hoạch phân tích bằng Python/R, kiểm định giả thuyết và đưa ra khuyến nghị có căn cứ; **nó không phải thủ thuật để chọn một kết quả có p-value nhỏ nhất**.

Toàn bộ ví dụ sử dụng **nền tảng cho thuê giả định** với một thử nghiệm A/B giao diện gửi yêu cầu liên hệ. Các mã người dùng, tỷ lệ, tài khoản QA và trạng thái log là **dữ liệu học tập được tạo ra**; không phản ánh hệ thống hay thử nghiệm thật của bất kỳ doanh nghiệp nào.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **kiểm tra độ nhạy** với **thay đổi tùy tiện giả thuyết** hoặc **chọn kết quả đẹp** (*p-hacking*).
2. Chốt một **estimand** (đại lượng cần ước lượng), quần thể, grain, cửa sổ outcome, tập phân nhóm và quy tắc loại mẫu trước khi tính.
3. Phân loại quy tắc **loại trước can thiệp**, **loại sau can thiệp**, **thiếu outcome**, **không tuân thủ assignment** và **trùng ID**; hiểu tại sao các loại này không tương đương.
4. Tính độ thay đổi của **hiệu số tỷ lệ, khoảng tin cậy, p-value, cỡ mẫu và tỷ lệ bị loại** theo từng kịch bản.
5. Xây **giới hạn thấp–cao** khi outcome nhị phân bị thiếu, tìm **tipping point** — số thay đổi tối thiểu ở những outcome chưa biết khiến quyết định kiểm định đảo chiều.
6. Phân tích dị biệt theo thị trường mà không nhầm “một nhóm p nhỏ, nhóm kia p lớn” với **kiểm định tương tác**.
7. Tránh điều chỉnh sai cho biến xảy ra **sau khi phân nhóm**, tránh phân tích chỉ người hoàn thành khi cơ chế thiếu có thể liên quan đến can thiệp.
8. Dùng mã **Python/pandas/SciPy** và **R** tự chứa để tạo bảng độ nhạy, đối soát số người và ghi lại các quyết định phân tích.
9. Viết kết luận công bố được, nêu rõ **phân tích chính**, phương án thay thế, giả định, những gì chưa biết và tác động đến quyết định kinh doanh.

## 2. Trước hết phải xác định “kết luận về điều gì?”

Câu hỏi kinh doanh xuyên suốt:

> “Giao diện gửi yêu cầu liên hệ mới có làm tăng tỷ lệ người dùng gửi **ít nhất một** yêu cầu liên hệ hợp lệ trong **7 ngày** so với giao diện hiện tại không?”

Hợp đồng phân tích chính **được chốt trước khi xem kết quả**:

| Thành phần | Quy tắc giả định |
| --- | --- |
| Đơn vị phân ngẫu nhiên | **Người dùng**, `user_id` duy nhất |
| Nhóm | `C` = giao diện cũ; `T` = giao diện mới |
| Dân số phân tích chính | **Tất cả người được phân nhóm đủ điều kiện đã xác định trước khi can thiệp** |
| Cửa sổ outcome | 7 ngày từ lần đầu người đó đủ điều kiện tiếp xúc phiên bản được gán |
| Outcome | `converted_7d=1` nếu có ít nhất một yêu cầu liên hệ hợp lệ; nếu đã quan sát đủ và không có thì bằng `0` |
| Estimand vận hành | **Chênh lệch tuyệt đối** giữa tỷ lệ chuyển đổi T và C, đơn vị **điểm phần trăm** |
| Phân tích chính | **Intention-to-treat (ITT)** theo nhóm được gán; không đổi nhóm theo hành vi thực tế |
| Giả thuyết | `H_0:p_T-p_C=0`; `H_1:p_T-p_C\ne0` |
| Kiểm định | z-test hai tỷ lệ độc lập, **hai phía**, `\alpha=0,05` |
| Biểu diễn độ bất định | Hiệu số tỷ lệ và khoảng tin cậy hai phía; ghi rõ phương pháp |
| Chất lượng dữ liệu | Trùng ID, thiếu outcome, thời điểm theo dõi, cờ tài khoản QA và log assignment được đối soát riêng |

Để giúp học cách kiểm chứng, bộ dữ liệu chính trước tiên giả định **đầy đủ outcome cho tất cả 2.000 người**; sau đó bài mới tạo ra các **kịch bản thiếu dữ liệu giả định**. Hai trạng thái dữ liệu này **không được trộn làm một báo cáo**.

Trong một thử nghiệm ngẫu nhiên hóa hợp lệ, chênh lệch tỷ lệ ITT là ước lượng tác động trung bình của **việc được phân giao diện** trên dân số được phân nhóm, với các giả định như tính nhất quán của can thiệp, không can thiệp chéo đáng kể và đo outcome đúng. Nếu thay đối tượng bằng “chỉ người đã dùng tính năng”, ta **không còn tự động ước lượng cùng hiệu ứng ITT**.

### 2.1. Grain không chỉ là chi tiết kỹ thuật

Một người có thể có nhiều phiên, nhiều nhấp chuột và nhiều yêu cầu liên hệ. Nếu `assignment` ở grain **người** nhưng bảng sự kiện ở grain **nhấp chuột**, không được đếm mỗi nhấp chuột thành một quan sát độc lập. Cần tổng hợp về **một dòng `user_id`**, lấy cờ “có ít nhất một liên hệ hợp lệ trong cửa sổ” và giữ cả người không chuyển đổi sau khi đã quan sát đủ.

Nếu giao diện được ngẫu nhiên hóa **theo tòa nhà/nhóm**, phải dùng phương pháp phù hợp với cụm khi tính bất định. Số hàng sau `JOIN` không phải cỡ mẫu độc lập.

## 3. Phân biệt ba loại thay đổi cần đánh giá

Không phải mọi bảng “chạy lại kiểm định” đều là robustness check hợp lệ của cùng một đại lượng.

| Loại thay đổi | Ví dụ | Có giữ cùng estimand không? | Cách báo cáo |
| --- | --- | --- | --- |
| **Phương pháp ước lượng/kiểm định** | z-test so với score test, khoảng Wald so với Newcombe | **Thường có**, nếu target và dữ liệu giữ nguyên | Kiểm tra độ vững phương pháp |
| **Giả định về giá trị chưa biết** | Những người thiếu log có thể đã chuyển đổi hay chưa | **Nhắm cùng target**, nhưng cần giả định nhận dạng | Độ nhạy thiếu dữ liệu; nêu kịch bản |
| **Lỗi dữ liệu đã được xác minh** | Xóa các bản ghi `user_id` trùng do ETL | **Có thể có**, nếu sửa lỗi để khôi phục đúng dân số | Sửa chất lượng dữ liệu, đối soát |
| **Thay điều kiện đủ tiêu chuẩn trước can thiệp** | Chỉ tài khoản khách thật, loại tài khoản QA đã định danh từ trước | **Thường đổi dân số đích**, dù hợp lệ nếu mục tiêu đổi rõ | Phân tích dân số phụ hoặc sửa tiêu chí eligibility đã đăng ký |
| **Chỉ giữ người hành động sau assignment** | Loại người không nhấp nút, chỉ người đã dùng tính năng | **Thường đổi estimand và phá so sánh ngẫu nhiên** | Phân tích mô tả phụ, không gọi là ITT vững |
| **Thay outcome/cửa sổ** | Chuyển đổi 24 giờ thay vì 7 ngày | **Đổi biến kết quả** | Secondary metric/độ nhạy định nghĩa outcome, không thay primary âm thầm |
| **Thay ngưỡng kiểm định** | Chuyển `\alpha` từ 5% sang 10% sau khi thấy `p` | Không đổi hiệu ứng, nhưng **đổi quy tắc quyết định** | Nêu rõ đây là lựa chọn chính sách, không được truy hồi để “đạt ý nghĩa” |
| **Xem nhiều phân nhóm rồi chọn nhóm tốt nhất** | Chỉ công bố thị trường có p nhỏ | Thay phạm vi kết luận; tăng multiplicity | Phân tích khám phá, hiệu chỉnh/kiểm chứng độc lập |

**Phân tích độ nhạy có trách nhiệm giữ rõ phiên bản của mỗi câu hỏi.** Nếu một quy tắc mới làm đổi dân số hoặc outcome, sự khác biệt giữa kết quả **không chỉ phản ánh độ vững của một phép kiểm định** mà còn phản ánh **một câu hỏi khác**.

## 4. Dữ liệu giả định đầy đủ trước khi thử kịch bản

Có **1.000 người được phân vào C** và **1.000 người vào T**, chia đều giữa hai thị trường giả định `urban` và `rural`. Mỗi người có một outcome nhị phân đã hoàn tất cửa sổ 7 ngày.

| Thị trường | Nhóm | Người được phân | Chuyển đổi | Không chuyển đổi | Tỷ lệ chuyển đổi |
| --- | --- | ---: | ---: | ---: | ---: |
| urban | C | 500 | 60 | 440 | 12,0% |
| urban | T | 500 | 85 | 415 | 17,0% |
| rural | C | 500 | 40 | 460 | 8,0% |
| rural | T | 500 | 45 | 455 | 9,0% |
| **Tổng** | **C** | **1.000** | **100** | **900** | **10,0%** |
| **Tổng** | **T** | **1.000** | **130** | **870** | **13,0%** |

Đối soát: `100+130=230` người chuyển đổi; `900+870=1.770` không chuyển đổi; tổng `2.000` người. `urban` và `rural` là **hai nhóm loại trừ nhau** trong dữ liệu đồ chơi này; mỗi người chỉ có một thị trường **được xác định trước** can thiệp.

### 4.1. Kịch bản cờ tài khoản thử nghiệm từ trước

Giả sử hệ thống có cờ `qa_test_preassigned` nhận diện tài khoản nội bộ/QA **đã xác định trước khi phân ngẫu nhiên**. Cơ cấu giả định:

| Thị trường | Nhóm | QA có cờ | Trong QA: chuyển đổi | Không phải QA | Trong không QA: chuyển đổi |
| --- | --- | ---: | ---: | ---: | ---: |
| urban | C | 25 | 3 | 475 | 57 |
| urban | T | 25 | 18 | 475 | 67 |
| rural | C | 25 | 0 | 475 | 40 |
| rural | T | 25 | 0 | 475 | 45 |
| **Tổng** | **C** | **50** | **3** | **950** | **97** |
| **Tổng** | **T** | **50** | **18** | **950** | **112** |

Cờ QA có **50 người mỗi nhóm**, nhưng các outcome trong nhóm QA khác nhau mạnh. Điều đó giúp minh họa rằng **tiêu chí eligibility** có thể làm kết quả đổi đáng kể dù số người loại tương đối nhỏ. Đây **không phải bằng chứng** một nhóm người thật có hành vi như thế.

**Phải phân biệt:** nếu quy tắc loại tài khoản QA **đã nằm trong tiêu chí đủ điều kiện trước thử nghiệm**, phân tích chính nên thực hiện đúng tiêu chí đó. Nếu chỉ sau khi thấy nhóm T có nhiều chuyển đổi trong QA mới quyết định loại QA, cách chọn hậu nghiệm có nguy cơ **làm méo kết luận và gia tăng lựa chọn phân tích**. Cần công bố cả phân tích đã đăng ký và phân tích dân số phụ, không viết lại lịch sử.

## 5. Phân tích chính: hiệu số +3 điểm phần trăm, p-value gần ngưỡng

Với dữ liệu đầy đủ ở mục 4:

\[
\widehat p_C=\frac{100}{1000}=0{,}10,\qquad
\widehat p_T=\frac{130}{1000}=0{,}13.
\]

Hiệu ứng tuyệt đối quan sát:

\[
\widehat\Delta=\widehat p_T-\widehat p_C
=0{,}03=\textbf{+3{,}00 điểm phần trăm}.
\]

Hiệu ứng tương đối so với Control là `0,03/0,10=30\%`; **30% tương đối khác 3 điểm phần trăm**. Báo cáo nên ghi rõ loại hiệu ứng nào đang dùng.

### 5.1. Kiểm định z hai tỷ lệ

Với `H_0:p_T=p_C`, tỷ lệ gộp dưới giả thuyết không:

\[
\widehat p_{\mathrm{pool}}
=\frac{100+130}{1000+1000}
=\frac{230}{2000}=0{,}115.
\]

Sai số chuẩn kiểm định:

\[
SE_0=\sqrt{
\widehat p_{\mathrm{pool}}(1-\widehat p_{\mathrm{pool}})
\left(\frac{1}{n_C}+\frac{1}{n_T}\right)
}
\approx0{,}01427.
\]

Thống kê `z≈0,03/0,01427≈2,10`. Với kiểm định hai phía dùng xấp xỉ chuẩn:

\[
p_{\mathrm{two\;sided}}\approx0{,}0355.
\]

Ở mức `\alpha=0,05`, quy tắc phân tích chính **bác bỏ `H_0`** theo mô hình đã giả định.

### 5.2. Độ bất định của hiệu số

Khoảng tin cậy **Wald gần đúng** dùng sai số chuẩn **không gộp**:

\[
SE_{\widehat\Delta}=
\sqrt{\frac{0{,}10(1-0{,}10)}{1000}
+\frac{0{,}13(1-0{,}13)}{1000}}
\approx0{,}01425.
\]

\[
\mathrm{CI}_{95\%}^{\mathrm{Wald}}
\approx0{,}03\pm1{,}96\times0{,}01425
\approx[0{,}0021;\ 0{,}0579].
\]

Đổi thành **điểm phần trăm**, khoảng gần đúng **+0,21 đến +5,79 điểm phần trăm**. Cận dưới chỉ hơi cao hơn 0: đây là một ví dụ **kết quả ở sát ranh giới** mà các giả định và quy tắc dữ liệu đáng được kiểm tra nghiêm túc.

**Không diễn giải p-value 0,0355 là xác suất giả thuyết không đúng.** Cũng không diễn giải khoảng trên như một lời bảo đảm rằng hiệu ứng triển khai trong tương lai sẽ nằm trong đúng khoảng ấy. Các đại lượng phụ thuộc thiết kế, mô hình và dữ liệu quan sát.

### 5.3. Vì sao không nên chỉ ghi “SIGNIFICANT”?

Nếu dashboard chỉ hiển thị màu xanh khi `p<0,05`, một thay đổi nhỏ từ `p=0,049` sang `p=0,051` sẽ trông như đảo chiều hoàn toàn, trong khi **ước lượng hiệu ứng và độ bất định có thể gần như không đổi**. Phân tích độ nhạy nên ghi cả:

- **Hướng và độ lớn** của hiệu ứng.
- **Khoảng tin cậy** và mức bao gồm giá trị 0 hay ngưỡng lợi ích kinh doanh.
- **Cỡ mẫu được giữ/loại**, lý do loại và sự cân đối hai nhóm.
- **Giả định thay thế** và mức độ hợp lý của nó.
- Kết quả kiểm định và **mức độ phụ thuộc** vào ngưỡng ý nghĩa.

## 6. Những giả định phải kiểm tra trước khi “chạy độ nhạy”

Một mô hình thống kê có thể tính đúng trên **bảng sai grain** hoặc **kết quả chưa hoàn chỉnh**. Trước khi thay đổi phép kiểm định:

| Nhóm giả định | Câu hỏi kiểm tra | Bằng chứng nên lưu |
| --- | --- | --- |
| **Ngẫu nhiên hóa** | `user_id` được gán C/T thế nào? Có ai ở cả hai nhóm? | Assignment log, timestamp, rule |
| **Eligibility** | Cờ người nội bộ/bot được xác định **trước hay sau** giao diện mới? | Tiêu chí và thời điểm tạo cờ |
| **Grain** | Một người xuất hiện mấy dòng sau nối event? | Khóa duy nhất, phép đối soát |
| **Đo outcome** | Có đầy đủ 7 ngày quan sát, event đến muộn, lỗi tracking? | Watermark, trạng thái `pending/unknown/complete` |
| **Missingness** | Ai bị thiếu và vì sao? Khác nhau giữa C/T không? | Tỷ lệ thiếu theo nhóm và thị trường |
| **Sự phụ thuộc** | Có nhiều người cùng hộ/tòa, đơn vị ngẫu nhiên khác đơn vị phân tích? | Cluster ID, design metadata |
| **Biến điều chỉnh** | Biến đã đo **trước assignment** hay do treatment ảnh hưởng? | Sơ đồ thời gian và định nghĩa |
| **Kiểm định** | Một hay hai phía? Fixed-horizon hay xem lặp? Nhiều hypothesis? | Kế hoạch phân tích |
| **Mục tiêu quyết định** | Chỉ cần khác 0 hay cần cải thiện tối thiểu +2 điểm %? | MDE, guardrails, lợi ích và chi phí |

**Không nên xem robustness check là cách sửa một thử nghiệm đã hỏng randomization.** Nếu identity, log hoặc cơ chế phân nhóm bị lỗi nghiêm trọng, cần điều tra, sửa dữ liệu hoặc giới hạn kết luận; việc nhiều mô hình cùng p nhỏ **không tạo lại được thiết kế ngẫu nhiên đã mất**.

## 7. Thử loại tài khoản QA: kết luận thống kê có thể thay đổi

Từ bảng mục 4.1, nếu loại đúng **50 người có cờ QA ở mỗi nhóm** theo tiêu chí độc lập với outcome và đã xác nhận **trước khi can thiệp**:

| Nhóm | Người sau loại | Chuyển đổi sau loại | Tỷ lệ |
| --- | ---: | ---: | ---: |
| C | 950 | 97 | **10,21%** |
| T | 950 | 112 | **11,79%** |

Hiệu số:

\[
\widehat\Delta_{\mathrm{nonQA}}
=\frac{112}{950}-\frac{97}{950}
=\frac{15}{950}
\approx\textbf{+1{,}58 điểm phần trăm}.
\]

Áp dụng cùng phép z-test hai phía trên nhóm không QA cho `p≈0,27`, nên **không bác bỏ `H_0`** ở mức 5%.

So với phân tích trên toàn bộ 2.000 người:

| Phạm vi | Tỷ lệ C | Tỷ lệ T | Hiệu số T−C | p-value gần đúng | Quyết định tại 5% |
| --- | ---: | ---: | ---: | ---: | --- |
| **Tất cả người được gán** | 10,00% | 13,00% | **+3,00 đ.%** | **0,0355** | Bác bỏ `H_0` |
| **Chỉ người không QA** | 10,21% | 11,79% | **+1,58 đ.%** | **0,27** | Không bác bỏ `H_0` |

**Đây là phát hiện cần báo rõ, nhưng không được gọi đơn giản “kết quả gốc sai”.** Hai dòng ước lượng trên **hai dân số khác nhau**. Nếu khách hàng thật là đối tượng mục tiêu, loại QA đã được xác định trước có thể là điều kiện cần để tính đúng estimand. Ngược lại, nếu phân tích ITT đã đăng ký bao gồm mọi người được gán, kết quả loại QA là **phân tích bổ sung**; không được lặng lẽ thay nó thành phân tích chính vì p-value thuận hoặc nghịch một kỳ vọng nào đó.

### 7.1. Tách hai thành phần của thay đổi

Khi loại 100 người, ta vừa:

1. **Đổi mẫu và quần thể được mô tả**: từ tất cả người đã gán sang người không QA.
2. **Đổi cỡ mẫu và thành phần outcome**: T mất 18 lượt chuyển đổi trong QA, C mất 3.

Vì vậy không thể chỉ nói “p-value lớn hơn do mất 100 người”. Hiệu số cũng giảm từ **+3,00 xuống +1,58 điểm phần trăm**, cho thấy **cơ cấu dữ liệu bị loại** quan trọng hơn việc giảm n đơn thuần.

### 7.2. Tài khoản QA phải được xác định độc lập với kết quả

Một quy tắc “loại người có conversion cao bất thường” được đặt sau khi thấy outcome **không tương đương** với cờ QA đã biết trước can thiệp. Quy tắc hậu nghiệm có thể chọn lọc theo chính đại lượng đang kiểm định và làm mất tính ngẫu nhiên của so sánh.

Ngay cả với cờ QA hợp lệ, cần báo **số người và số outcome bị loại ở mỗi nhóm**, **mốc tạo cờ**, **vì sao QA nằm trong tập ban đầu**, và phiên bản quần thể mà kết luận cuối hướng đến.

## 8. Không loại theo biến bị tác động bởi treatment

Một cám dỗ thường gặp là chỉ giữ người:

- Mở ứng dụng ít nhất hai phiên sau khi được gán.
- Nhấp nút liên hệ ít nhất một lần.
- Truy cập đủ 7 ngày.
- “Thực sự thấy giao diện mới” theo log exposure không đầy đủ.

Các hành vi này có thể **bị chính giao diện mới tác động**. Lọc theo chúng sau randomization có thể khiến nhóm C và T không còn so sánh được như trong thiết kế ban đầu, dù từng dòng vẫn hợp lệ.

### 8.1. Sơ đồ nguyên nhân đơn giản

~~~mermaid
flowchart LR
    A["Assignment T/C"] --> E["Số phiên / nhấp / exposure"]
    A --> Y["Conversion 7 ngày"]
    U["Mức quan tâm, thói quen (không đo hết)"] --> E
    U --> Y
    E --> Y
    S["Chỉ giữ người có E cao"] --> E
~~~

**Lọc theo `E`**, một biến xảy ra sau assignment, có thể gây **selection bias**; trong các cấu trúc nhân quả có biến không quan sát, việc điều kiện hóa trên biến hậu can thiệp còn có thể tạo đường liên hệ giả (*collider bias*). Không tự diễn giải chênh lệch ở tập lọc như **tác động nhân quả ITT**.

### 8.2. Per-protocol và as-treated không chỉ là “lọc sạch dữ liệu”

- **ITT:** phân tích theo **nhóm được phân**, giữ nguyên định nghĩa dân số.
- **Per-protocol:** chỉ người tuân thủ quy trình định nghĩa trước; có thể trả lời câu hỏi khác và chịu chọn lọc sau ngẫu nhiên.
- **As-treated:** phân theo giao diện thực sự dùng, có thể phá cân bằng do người tự chọn hoặc lỗi exposure.
- **Causal per-protocol effect:** để ước lượng có cơ sở thường cần thêm giả định và phương pháp nhân quả phù hợp, chứ không chỉ lọc `WHERE used_feature=1`.

Khi cần báo hoạt động sử dụng tính năng, hãy đặt nó là **secondary/exploratory** và nêu vấn đề lựa chọn; không thay thế ITT đã chốt.

## 9. Thiếu outcome: “không quan sát được” không phải “không chuyển đổi”

Để đánh giá độ nhạy missingness, tạo **một kịch bản chẩn đoán riêng** trên cùng 1.000 người mỗi nhóm:

- Có **40 người C** và **60 người T** bị mất kết quả theo dõi vì giả sử pipeline log không đầy đủ.
- Trong những người **còn thấy outcome**, C có **100 chuyển đổi**, T có **130 chuyển đổi**.
- Với những người mất log, nhà phân tích **không biết** họ chuyển đổi hay không, dù dữ liệu đồ chơi có thể được sinh với một “sự thật ngầm” để đối chiếu.
- Số **người được phân nhóm** vẫn là **1.000 mỗi nhóm**; **không** biến 40/60 người thiếu outcome thành 40/60 người không đủ điều kiện thử nghiệm.

| Nhóm | Được gán | Outcome quan sát được | Chuyển đổi quan sát được | Outcome không biết |
| --- | ---: | ---: | ---: | ---: |
| C | **1.000** | **960** | **100** | **40** |
| T | **1.000** | **940** | **130** | **60** |

### 9.1. Nếu chỉ phân tích complete-outcome cases

Tỷ lệ trong **những người có outcome**:

\[
\frac{100}{960}\approx10{,}42\%,
\quad
\frac{130}{940}\approx13{,}83\%.
\]

Hiệu số quan sát:

\[
\widehat\Delta_{\mathrm{observed\ cases}}
\approx\textbf{+3{,}41 điểm phần trăm}.
\]

**Không được coi +3,41 điểm phần trăm là ước lượng ITT không thiên lệch** nếu người mất log khác người có log về outcome tiềm ẩn. Nhóm T còn thiếu outcome nhiều hơn C (6% so với 4%), nên việc chỉ dùng complete cases cần được giải thích và kiểm tra, không tự coi là một sửa lỗi vô hại.

### 9.2. Nếu tự điền toàn bộ thiếu thành 0

Khi đó C là `100/1000=10\%` và T là `130/1000=13\%`, tức quay về **+3 điểm phần trăm**. Nhưng **kết quả trùng giá trị phân tích đầy đủ của dữ liệu đồ chơi không chứng minh phương pháp đúng**: trong thực tế, thiếu outcome có thể đã là một chuyển đổi chưa được log. Điền 0 ngầm giả định **mọi trường hợp thiếu không chuyển đổi**; phải chứng minh bằng hệ thống đo lường hoặc trình bày nó là một **kịch bản giả định**, không dùng mặc định làm dữ liệu thật.

## 10. Giới hạn tốt nhất–xấu nhất cho outcome nhị phân

Nếu chỉ biết `converted_7d` của người thiếu là **0 hoặc 1**, không cần giả định missing ngẫu nhiên để có **giới hạn logic** cho chênh lệch tỷ lệ trên **toàn bộ người đã gán**.

Gọi:

- `x_C` = số chuyển đổi **chưa biết** trong 40 người C thiếu outcome; `0\le x_C\le40`.
- `x_T` = số chuyển đổi **chưa biết** trong 60 người T thiếu outcome; `0\le x_T\le60`.

Chênh lệch thật của **đúng 2.000 người được gán** trong kịch bản ấy là:

\[
\Delta(x_C,x_T)
=\frac{130+x_T}{1000}-\frac{100+x_C}{1000}
=\frac{30+x_T-x_C}{1000}.
\]

### 10.1. Biên thấp nhất

Giả sử cực đoan bất lợi cho T: **toàn bộ 40 người C thiếu đều chuyển đổi**, **toàn bộ 60 người T thiếu đều không chuyển đổi**:

\[
\Delta_{\min}
=\frac{130}{1000}-\frac{140}{1000}
=\textbf{-1{,}00 điểm phần trăm}.
\]

### 10.2. Biên cao nhất

Giả sử ngược lại: **C thiếu đều không chuyển đổi**, **T thiếu đều chuyển đổi**:

\[
\Delta_{\max}
=\frac{190}{1000}-\frac{100}{1000}
=\textbf{+9{,}00 điểm phần trăm}.
\]

Vì vậy, **giới hạn logic của hiệu số trong nhóm đã gán** là:

\[
\boxed{\Delta\in[-1{,}00;\ +9{,}00]\ \text{điểm phần trăm}.}
\]

**Đây không phải khoảng tin cậy 95%.** Nó chỉ bao phủ các **kịch bản giá trị chưa biết** ở đúng tập người được gán trong tình huống giả định, không bao gồm ngẫu nhiên lấy mẫu, độ bất định suy rộng tới người dùng tương lai, hiệu ứng cụm hay sai lệch khác. Nếu giả định về missingness mạnh hơn và có cơ sở, có thể thu hẹp kịch bản, nhưng phải nói rõ giả định.

### 10.3. Biên rộng nói điều gì?

Giới hạn bao gồm cả **hiệu số âm**, cho thấy chỉ dựa vào số outcome quan sát và miền 0–1, **chưa thể khẳng định ngay cả dấu của hiệu số trong tập đã gán**. Phân tích độ nhạy minh bạch nên công bố điều này thay vì che số người bị mất log.

## 11. Tipping point: thay đổi nhỏ nào khiến quyết định đảo chiều?

Một **tipping-point analysis** tìm giá trị còn thiếu (hoặc mức vi phạm giả định) cần có để **đổi kết luận**. Phải xác định rõ “đổi” là:

1. **Đổi dấu hiệu ứng** (T không còn có tỷ lệ cao hơn C).
2. **Đổi quyết định bác bỏ `H_0` tại ngưỡng `\alpha`**.
3. **Đổi quyết định kinh doanh** dựa trên mức lợi ích tối thiểu và guardrails.

Ba tiêu chuẩn không giống nhau.

### 11.1. Khi nào chênh lệch từ dương thành không dương?

Từ công thức:

\[
\Delta(x_C,x_T)\le0
\quad\Longleftrightarrow\quad
x_C\ge30+x_T.
\]

Nếu giả sử **không một người T thiếu outcome nào chuyển đổi** (`x_T=0`), cần ít nhất **30/40 người C thiếu** chuyển đổi để chênh lệch trên tập đã gán bằng 0. Đây là một **điều kiện số học**, không phải ước lượng xác suất kịch bản ấy xảy ra.

### 11.2. Khi nào p-value vượt 0,05?

Do phân tích chính có p-value gần **0,0355**, một thay đổi nhỏ trong số chuyển đổi có thể làm ranh giới ý nghĩa đảo chiều **dù hiệu số vẫn dương**.

Ví dụ kịch bản:

- Trong 40 người C thiếu outcome, **2 người** thật sự chuyển đổi: `x_C=2`.
- Trong 60 người T thiếu outcome, **0 người** chuyển đổi: `x_T=0`.

Khi đó:

\[
\widehat p_C=\frac{102}{1000}=10{,}2\%,\quad
\widehat p_T=\frac{130}{1000}=13{,}0\%.
\]

\[
\widehat\Delta=+2{,}8\ \text{điểm phần trăm}.
\]

Với **cùng z-test hai phía không hiệu chỉnh**, p-value **xấp xỉ 0,051**, vừa vượt ngưỡng 0,05. Như vậy kết quả có thể **không còn bác bỏ `H_0`** mà **hướng ước lượng vẫn tích cực**.

**Đừng tự tuyên bố xC=2, xT=0 là kịch bản thực tế.** Đây chỉ là điểm nhạy của quyết định **dưới một kết hợp giả định**. Trong thực tế phải điều tra pipeline, đo event bị trễ, nguồn phụ và khả năng outcome chưa biết thay đổi theo nhóm.

### 11.3. Kết luận gần ngưỡng khác kết luận vững

Nếu một quyết định thực tế rất quan trọng, việc **chỉ cần hai outcome chưa biết trong C** để vượt ranh giới `p=0,05` là dấu hiệu cần ưu tiên **độ đầy đủ log và đánh giá sai số**. Nhưng không được viết “vì p-value mong manh nên chắc chắn hiệu ứng không có”. Kết luận đúng là **bằng chứng kiểm định phụ thuộc vào những giả định còn chưa được xác minh**.

## 12. Độ nhạy theo quy tắc loại mẫu: kiểm tra gì?

Trước khi loại một người dùng, phân nhóm lý do:

| Lý do | Có thể loại khỏi phân tích nào? | Kiểm tra bắt buộc |
| --- | --- | --- |
| **Không thuộc tổng thể mục tiêu từ trước** | Có thể loại theo rule eligibility pre-treatment | Rule đã chốt khi nào? Số người theo C/T? |
| **Tài khoản QA/bot xác định trước** | Phân tích dân số khách thật, nếu định nghĩa hợp lý | Nguồn cờ, thời điểm, tránh dùng outcome để gắn cờ |
| **User trùng do ETL** | Sửa về đúng grain người | Có phải bản ghi trùng thật hay hai người khác? |
| **Nhóm được gán không xác định** | Cần điều tra assignment, có thể cách ly dữ liệu không cứu được | Vì sao mất group? Có liên quan kết quả? |
| **Không thấy event conversion** | **Không tự loại**, nếu người đã hoàn tất cửa sổ và log đầy đủ thì outcome là 0 | Phân biệt không có event với không có log |
| **Cửa sổ 7 ngày chưa hoàn tất** | Pending theo thiết kế; chưa được gọi complete outcome | Ngày bắt đầu, as-of, watermark |
| **Thiếu outcome do lỗi logging** | Không tự coi là không đủ eligibility; làm missingness analysis | Cơ chế thiếu, độ lệch C/T, biên |
| **Không sử dụng tính năng/không tuân thủ** | Phân tích phụ với mục tiêu riêng, không thay ITT | Biến hậu can thiệp? Selection/collider bias? |
| **“Outlier” về số phiên sau can thiệp** | Không tự loại khỏi ITT nhị phân theo người | Outlier có thật? Outcome/eligibility có đổi không? |
| **Nhóm kết quả ngược kỳ vọng** | **Không được loại chỉ vì kết quả** | Nguy cơ outcome-dependent selection |

Đối với mỗi rule, ghi **mã rule**, thời điểm xác định, số người bị loại theo nhóm, số outcome bị loại, ảnh hưởng lên chênh lệch, và kết luận **ước lượng còn cùng estimand hay không**.

### 12.1. Cờ nguồn có thể thay đổi theo thời gian

Nếu tài khoản được đánh dấu bot **sau khi tương tác với giao diện mới**, đó có thể là biến **hậu can thiệp**, không phải eligibility thật sự trước can thiệp. Cần lưu cờ **as-of thời điểm assignment**, nếu có. Không áp dụng nhãn bot “hiện tại” cho lịch sử thử nghiệm mà không kiểm tra quy trình gắn nhãn.

### 12.2. Kiểm thử độ chọn lọc của rule

Một bảng ngoại lệ nên có:

- `n_assigned_C/T` trước loại.
- `n_excluded_C/T` theo từng lý do.
- `n_converted_excluded_C/T` nếu outcome hợp lệ đã biết.
- `n_retained_C/T` và `n_converted_retained_C/T`.
- Tỷ lệ bị loại theo thị trường, thiết bị, phiên bản bảng ghi.

Nếu Treatment bị loại nhiều hơn Control một cách đáng kể, cần xem rule có chịu ảnh hưởng của Treatment không; **không mặc định mọi khác biệt là do ngẫu nhiên**.

## 13. Phân tích theo thị trường: đừng nhầm p-value của hai nhóm con

Từ dữ liệu đủ ở mục 4:

| Thị trường | Control | Treatment | Chênh lệch T−C |
| --- | --- | --- | --- |
| **urban** | `60/500=12\%` | `85/500=17\%` | **+5 điểm phần trăm** |
| **rural** | `40/500=8\%` | `45/500=9\%` | **+1 điểm phần trăm** |
| **Gộp** | `100/1000=10\%` | `130/1000=13\%` | **+3 điểm phần trăm** |

Nếu chạy riêng kiểm định hai tỷ lệ cho mỗi thị trường, urban cho p-value khoảng **0,025**, rural khoảng **0,57** theo mô hình z-test gần đúng.

**Không được kết luận “hiệu ứng ở urban khác hẳn rural” chỉ vì urban p nhỏ hơn 0,05 còn rural p lớn hơn 0,05.** Câu hỏi về **sự khác biệt giữa hai hiệu ứng** cần một phép kiểm định **tương tác (interaction)**:

\[
H_0^{\mathrm{interaction}}:
(p_{T,u}-p_{C,u})-(p_{T,r}-p_{C,r})=0.
\]

Trong bộ dữ liệu:

\[
\widehat\Delta_u-\widehat\Delta_r
=0{,}05-0{,}01
=0{,}04=\textbf{4 điểm phần trăm}.
\]

Một xấp xỉ đơn giản cho **hiệu hai hiệu số** ở hai phân khúc độc lập:

\[
\widehat{SE}_{\mathrm{interaction}}
=\sqrt{
\frac{0{,}12(0{,}88)}{500}
+\frac{0{,}17(0{,}83)}{500}
+\frac{0{,}08(0{,}92)}{500}
+\frac{0{,}09(0{,}91)}{500}
}
\approx0{,}0284.
\]

`z≈0,04/0,0284≈1,41`, p-value hai phía khoảng **0,16**. Vì thế **chưa đủ bằng chứng để khẳng định hiệu ứng khác nhau theo thị trường** trong mô hình kiểm tra này, dù ước lượng điểm khác nhau.

### 13.1. Chọn nhóm sau khi nhìn dữ liệu

Nếu người phân tích thử 40 cách chia nhóm theo thị trường, thiết bị, độ tuổi, nguồn traffic rồi chỉ chọn nhóm có p nhỏ nhất, xác suất phát hiện một kết quả “đẹp” do dao động tăng lên. Cần:

- Định nghĩa trước **subgroup trọng yếu** và giả thuyết tương tác nếu mục tiêu là xác nhận.
- Ghi số phép thử đã xem, điều chỉnh khi cần.
- Phân biệt **exploratory** với **confirmatory**.
- Ưu tiên xác nhận kết luận phân nhóm trên dữ liệu/thử nghiệm mới nếu có thể.

**Bảng phân khúc vẫn hữu ích để hiểu rủi ro và định hướng nghiên cứu tiếp**, nhưng không thay bằng chứng nhân quả có kiểm soát của tương tác.

## 14. Thay mô hình thống kê: giữ đúng thang đo cần quyết định

Một robustness check có thể so các cách ước lượng phù hợp:

1. **Hiệu số tỷ lệ thô T−C** ở grain người (đơn vị **điểm phần trăm**).
2. **Mô hình tuyến tính xác suất (LPM)** với sai số chuẩn phù hợp; hệ số Treatment gần với risk difference dưới những điều kiện nhất định.
3. **Logistic regression** điều chỉnh biến nền đo **trước randomization**; hệ số Treatment thường là **log odds ratio**, không phải trực tiếp hiệu số tỷ lệ.
4. **Standardized marginal risk difference** từ mô hình logistic: dự đoán xác suất nếu cùng tập người được gán T và C, lấy trung bình chênh lệch — gần hơn với thang quyết định **điểm phần trăm**.
5. Các **phương pháp khoảng tin cậy cho hai tỷ lệ** khác nhau (ví dụ Newcombe/Wilson so với Wald) để xem độ nhạy phương pháp tính bất định.

### 14.1. Không so trực tiếp hệ số odds ratio với điểm phần trăm

Ví dụ, odds ratio **1,3** không phải “chuyển đổi tăng 30 điểm phần trăm” và cũng không luôn là “tỷ lệ tăng 30%”. Mối liên hệ odds và xác suất phi tuyến; kể cả khi mô hình logistic điều chỉnh hợp lý, hệ số logistic và hiệu số tỷ lệ thô có thể khác **thang đo/estimand**.

Khi so nhiều mô hình, nên quy đổi kết quả về **cùng thang** (như hiệu số xác suất đã chuẩn hóa) và ghi rõ **quần thể chuẩn hóa**.

### 14.2. Không điều chỉnh cho mediator hậu can thiệp

Giả sử giao diện mới làm người dùng tạo thêm phiên, rồi phiên làm tăng xác suất gửi yêu cầu. Nếu điều chỉnh `number_of_sessions_after_assignment` trong mô hình để “kiểm soát tương đồng”, ta có thể **chặn một phần đường tác động** muốn đo hoặc tạo thiên lệch. Chỉ số phiên sau assignment **không phải covariate baseline vô hại**.

Chọn covariate như thị trường, thiết bị **đã đo trước assignment** dựa trên lý do nghiệp vụ và mục tiêu phương sai; tránh chọn covariate chỉ vì nó làm Treatment p nhỏ.

## 15. Khi nào gọi là “vững” và khi nào chỉ “cùng dấu”?

Một kết luận có thể được đánh giá theo **nhiều tầng**, không chỉ nhãn significant:

| Cấp đánh giá | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Vững về hướng** | Hiệu ứng ước lượng còn dương trong các kịch bản hợp lý? | Base +3,00; non-QA +1,58; cả hai dương |
| **Vững về độ lớn** | Hiệu ứng còn vượt **mức lợi ích tối thiểu**? | Nếu cần +2 đ.%, non-QA +1,58 không đạt mức điểm |
| **Vững về bất định** | Khoảng tin cậy còn loại trừ 0 hoặc rủi ro đáng lo? | Base sát 0; non-QA bao gồm 0 |
| **Vững về dữ liệu thiếu** | Kịch bản missing hợp lý có thể đổi dấu/kết luận? | Biên −1 đến +9 đ.% rất rộng |
| **Vững về thiết kế** | Rule loại có giữ randomization và đúng estimand? | Chỉ giữ người sau khi nhấp là không an toàn cho ITT |
| **Vững về quyết định** | Đã xét guardrails, chi phí, quyền lợi người dùng và nhiều kịch bản? | Có thể quyết định đo thêm thay vì triển khai toàn bộ |

**“Cùng dấu” không đồng nghĩa “chắc chắn tồn tại hiệu ứng”**. Base và non-QA cùng có ước lượng dương, nhưng kiểm định non-QA chưa đủ bằng chứng. Ngược lại, việc p-value đổi phía ngưỡng không đồng nghĩa hiệu ứng **thực** đổi dấu.

### 15.1. Mức lợi ích kinh doanh tối thiểu

Giả sử sản phẩm cần tăng **ít nhất +2 điểm phần trăm** để bù chi phí thay đổi. Đây là **ngưỡng ra quyết định minh họa**, không phải MDE mặc định:

- Base có ước lượng điểm **+3,00 đ.%**, nhưng khoảng 95% còn chứa các hiệu ứng **nhỏ hơn +2 đ.%**.
- Non-QA có ước lượng điểm **+1,58 đ.%**, thấp hơn mức +2 đ.%.
- Kịch bản missing có biên rất rộng, chưa loại trừ khả năng hiệu ứng âm.

Vì vậy không nên viết “đã chứng minh hiệu ứng kinh doanh ít nhất 2 đ.%” chỉ từ base p-value dưới 0,05. Muốn khẳng định vượt ngưỡng **+2 đ.%** cần một **kiểm định ngưỡng hoặc khoảng tin cậy đủ chặt** cho câu hỏi ấy.

## 16. Thay giả định không đồng nghĩa thay tùy tiện mức ý nghĩa

Trong kiểm định hai phía, `\alpha=0,05` đã được chốt trước. Nếu thay bằng `0,10`, một số phương án có thể từ “không bác bỏ” thành “bác bỏ”. Nhưng đó là **đổi xác suất chấp nhận sai lầm loại I trong quy tắc quyết định**, không phải bằng chứng dữ liệu mạnh hơn.

Nếu muốn báo độ nhạy ngưỡng:

| `\alpha` | Ý nghĩa quy tắc | Cách sử dụng |
| --- | --- | --- |
| **0,01** | Kiểm soát Type I khắt khe hơn trong phép kiểm định danh nghĩa | Cần kế hoạch và power thích hợp |
| **0,05** | Ngưỡng chính của bài | Dùng cho quyết định đã đăng ký |
| **0,10** | Dễ bác bỏ hơn, Type I danh nghĩa cao hơn | Chỉ trình bày minh họa độ nhạy, **không thay kết luận chính hậu nghiệm** |

**Không “tối ưu p-value” bằng cách chạy nhiều biến thể đến khi có một p dưới ngưỡng.** Nếu nhiều phương án được lựa chọn sau khi nhìn dữ liệu, phải ghi chúng là **phân tích khám phá** và lưu lịch sử lựa chọn.

## 17. Khi nào cần điều chỉnh cho nhiều kịch bản?

Làm **10 kiểm tra độ nhạy định trước** không nhất thiết giống chạy **10 giả thuyết khẳng định độc lập**:

- Nếu có **một phép kiểm định chính** và các phân tích bổ sung dùng để kiểm tra độ vững, cần báo đầy đủ, **không thay p của phân tích chính bằng p thấp nhất** trong các phương án.
- Nếu muốn tuyên bố **bất kỳ** một trong 10 phân khúc/outcome là một khám phá được xác nhận, vấn đề **multiple testing** quan trọng; cần quy tắc kiểm soát FWER/FDR thích hợp hoặc xác nhận trên dữ liệu độc lập.
- Nếu chọn ngưỡng loại mẫu/mô hình sau khi xem kết quả và chỉ giữ kết quả vừa ý, rủi ro **selective inference** tăng lên dù bảng cuối trông như “một kiểm định”.

**Báo cáo specification curve/multiverse:** liệt kê các quy tắc đã xác định là hợp lý từ góc nghiệp vụ và thống kê, tính **mọi phương án** thay vì chỉ một phương án đẹp. Với các phương án đổi estimand, **phân nhóm chú thích riêng**; không cộng tất cả như thể cùng một phép đo.

## 18. Python/pandas/SciPy: tạo dữ liệu và tính bảng độ nhạy

Đoạn mã sau **tự chứa**, tạo đúng dữ liệu 2.000 người theo các ô đã cho, rồi lần lượt tính:

- **Phân tích chính đủ dữ liệu**.
- **Phân tích phụ không QA**.
- **Kịch bản log thiếu** có 40 người C, 60 người T chưa biết outcome.
- **Biên thấp–cao** và **tipping point** với outcome nhị phân.
- **Chênh lệch theo thị trường** và kiểm tra tương tác gần đúng.

Đoạn mã dùng Python với `pandas`, `NumPy` và `SciPy`. **Không cần database hay dữ liệu bên ngoài**. Để kiểm toán rõ, các outcome được tạo theo số lượng trong từng ô; **đây không phải mô phỏng randomization của một thử nghiệm thật**. Tính toán kiểm định giả định **nhóm người độc lập và assignment hợp lệ như hợp đồng**.

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm

ALPHA = 0.05

# 1. Tạo 4 ô group x market, mỗi ô 25 QA + 475 không QA.
# Trước khi tạo outcome, khai báo toàn bộ cấu trúc, nhãn và số chuyển đổi.
cells = [
    # group, market, qa_n, qa_success, regular_n, regular_success
    ("C", "urban", 25,  3, 475, 57),
    ("T", "urban", 25, 18, 475, 67),
    ("C", "rural", 25,  0, 475, 40),
    ("T", "rural", 25,  0, 475, 45),
]

records = []
for group, market, qa_n, qa_success, regular_n, regular_success in cells:
    for is_qa, n, successes in [
        (True, qa_n, qa_success),
        (False, regular_n, regular_success),
    ]:
        kind = "qa" if is_qa else "regular"
        for i in range(1, n + 1):
            records.append((
                f"{group}_{market}_{kind}_{i:03d}",
                group, market, is_qa, int(i <= successes)
            ))

df = pd.DataFrame(records, columns=[
    "user_id", "group", "market",
    "qa_test_preassigned", "converted_7d"
])

assert len(df) == 2000
assert df["user_id"].is_unique
assert set(df["group"]) == {"C", "T"}
assert df.groupby("group").size().to_dict() == {"C": 1000, "T": 1000}
assert df.groupby("group")["converted_7d"].sum().to_dict() == {
    "C": 100, "T": 130
}
assert df.groupby("group")["qa_test_preassigned"].sum().to_dict() == {
    "C": 50, "T": 50
}

# 2. Cùng một z-test hai phía và khoảng Wald cho HIỆU SỐ tỷ lệ.
def two_proportion_summary(data, outcome="converted_7d"):
    groups = data.groupby("group", observed=True).agg(
        n=("user_id", "size"),
        x=(outcome, "sum")
    )
    if set(groups.index) != {"C", "T"}:
        raise ValueError("Cần đủ hai nhóm C và T")
    nc, nt = int(groups.loc["C", "n"]), int(groups.loc["T", "n"])
    xc, xt = float(groups.loc["C", "x"]), float(groups.loc["T", "x"])
    pc, pt = xc / nc, xt / nt
    diff = pt - pc
    pooled = (xc + xt) / (nc + nt)
    se0 = np.sqrt(pooled * (1 - pooled) * (1/nc + 1/nt))
    if se0 <= 0:
        raise ValueError("SE0 bằng 0: không dùng z-test này")
    z = diff / se0
    pvalue = float(2 * norm.sf(abs(z)))
    se_unpooled = np.sqrt(
        pc * (1 - pc) / nc + pt * (1 - pt) / nt
    )
    margin = norm.ppf(1 - ALPHA/2) * se_unpooled
    return {
        "n_C": nc, "x_C": int(xc),
        "n_T": nt, "x_T": int(xt),
        "p_C": pc, "p_T": pt,
        "diff_pp": 100 * diff,
        "p_value": pvalue,
        "ci_low_pp": 100 * (diff - margin),
        "ci_high_pp": 100 * (diff + margin),
        "reject_at_5pct": bool(pvalue <= ALPHA)
    }

main = two_proportion_summary(df)
non_qa = two_proportion_summary(df.loc[~df["qa_test_preassigned"]])

assert np.isclose(main["diff_pp"], 3.0)
assert 0.03 < main["p_value"] < 0.04
assert non_qa["n_C"] == non_qa["n_T"] == 950
assert non_qa["x_C"] == 97 and non_qa["x_T"] == 112
assert np.isclose(non_qa["diff_pp"], 100 * (15 / 950))
assert 0.25 < non_qa["p_value"] < 0.30

table = pd.DataFrame([
    {"scenario": "Primary: all assigned", **main},
    {"scenario": "Non-QA population", **non_qa}
])
print("SENSITIVITY: ĐỔI DÂN SỐ ĐÍCH")
print(table.to_string(index=False))

# 3. Kịch bản độc lập về log thiếu; KHÔNG kết hợp lọc non-QA.
# Chọn những ID cuối mỗi group làm ví dụ outage của logging.
# Trong DỮ LIỆU GIẢ ĐỊNH các ID này có y=0, nhưng người phân
# tích giả định chỉ nhìn snapshot sẽ KHÔNG BIẾT giá trị thật.
snapshot = df.copy()
snapshot["outcome_unknown"] = False
for group, count in [("C", 40), ("T", 60)]:
    idx = snapshot.index[snapshot["group"].eq(group)][-count:]
    snapshot.loc[idx, "outcome_unknown"] = True

snapshot["observed_y"] = snapshot["converted_7d"].astype(float)
snapshot.loc[snapshot["outcome_unknown"], "observed_y"] = np.nan
observability = snapshot.groupby("group").agg(
    n_assigned=("user_id", "size"),
    n_observed=("observed_y", "count"),
    successes_observed=("observed_y", "sum"),
    n_unknown=("outcome_unknown", "sum")
)
assert observability.loc["C", "n_observed"] == 960
assert observability.loc["T", "n_observed"] == 940
assert observability.loc["C", "successes_observed"] == 100
assert observability.loc["T", "successes_observed"] == 130

# Complete-case outcome rate: mô tả người có quan sát,
# KHÔNG tự khẳng định đó là ITT cho tất cả người được gán.
pc_obs = 100 / 960
pt_obs = 130 / 940
print("\nCOMPLETE-OUTCOME difference (pp):",
      100 * (pt_obs - pc_obs))

# 4. Biên logic của hiệu số trên 2.000 người được gán.
xc_seen, xt_seen = 100, 130
missing_c, missing_t = 40, 60
NC = NT = 1000
lower = xt_seen / NT - (xc_seen + missing_c) / NC
upper = (xt_seen + missing_t) / NT - xc_seen / NC
assert np.isclose(lower, -0.01)
assert np.isclose(upper, 0.09)
print("Missing-outcome bounds (pp):", (100*lower, 100*upper))

# 5. Tipping point theo giả định số conversion trong phần thiếu.
def scenario_from_unknown(x_c_unknown, x_t_unknown):
    if not (0 <= x_c_unknown <= missing_c):
        raise ValueError("Số chuyển đổi C thiếu ngoài miền")
    if not (0 <= x_t_unknown <= missing_t):
        raise ValueError("Số chuyển đổi T thiếu ngoài miền")
    hypothetical = pd.DataFrame([
        {"group": "C", "user_id": f"C{i}", "y": int(i < xc_seen + x_c_unknown)}
        for i in range(NC)
    ] + [
        {"group": "T", "user_id": f"T{i}", "y": int(i < xt_seen + x_t_unknown)}
        for i in range(NT)
    ])
    return two_proportion_summary(hypothetical, outcome="y")

at_zero_assumption = scenario_from_unknown(0, 0)
at_tipping = scenario_from_unknown(2, 0)
assert at_zero_assumption["reject_at_5pct"]
assert np.isclose(at_tipping["diff_pp"], 2.8)
assert not at_tipping["reject_at_5pct"]
print("\nTIPPING POINT")
print(pd.DataFrame([
    {"unknown_C": 0, "unknown_T": 0, **at_zero_assumption},
    {"unknown_C": 2, "unknown_T": 0, **at_tipping}
])[["unknown_C", "unknown_T", "diff_pp", "p_value",
    "reject_at_5pct"]].to_string(index=False))

# 6. Thị trường là baseline pre-treatment.
market_rows = []
for market, part in df.groupby("market"):
    summary = two_proportion_summary(part)
    market_rows.append({"market": market, **summary})
market_table = pd.DataFrame(market_rows)
print("\nSUBGROUP (khám phá/định trước tùy analysis plan)")
print(market_table.to_string(index=False))

urban = market_table.set_index("market").loc["urban"]
rural = market_table.set_index("market").loc["rural"]
interaction_pp = urban["diff_pp"] - rural["diff_pp"]

# Chênh hai risk differences độc lập; SE xấp xỉ không gộp.
se_interaction = np.sqrt(
    .12*.88/500 + .17*.83/500 +
    .08*.92/500 + .09*.91/500
)
interaction_p = float(
    2*norm.sf(abs((interaction_pp/100)/se_interaction))
)
assert np.isclose(interaction_pp, 4.0)
assert 0.14 < interaction_p < 0.18
print("Interaction difference (pp):", interaction_pp)
print("Approx interaction p-value:", interaction_p)
~~~

### 18.1. Các con số nào được “ấn định” trong ví dụ?

Các số `100/1000`, `130/1000`, `97/950`, `112/950`, 40 và 60 outcome không quan sát là **dữ kiện cố ý đặt**. Chúng không được sinh ngẫu nhiên để đại diện cho phân phối ngoài đời. Bộ sinh dữ liệu xếp các chuyển đổi theo chỉ số trong mỗi ô để dễ kiểm tra, **không mô phỏng quá trình random assignment thực tế**.

Ở đoạn missingness, ta chọn các ID cuối mỗi nhóm để giả lập một đợt mất log. Trong dữ liệu tổng hợp, các ID này tình cờ đều không chuyển đổi do cách sắp đặt, nhưng **khi chấm một snapshot thiếu log, nhà phân tích không được dùng “sự thật ẩn” để tự điền 0**. Chính vì thế code giữ biến `observed_y` bằng `NaN` và tính **biên theo số chưa biết**.

### 18.2. Vì sao hàm kiểm định phải đi cùng hàm đối soát?

`two_proportion_summary` nhận một dòng mỗi người, đếm trực tiếp `n` và `x`, rồi tính:

- `diff_pp` để báo hiệu ứng **điểm phần trăm**.
- `p_value` theo **pooled z-test** hai phía.
- Khoảng **Wald không gộp** để minh họa bất định.
- Quy tắc quyết định tại `\alpha=0,05`, **không chỉ trả nhãn quyết định**.

Tuy nhiên, hàm này **không tự xác minh outcome thật đã đầy đủ**, không cứu việc người bị lọc vì hành vi sau can thiệp, và không phù hợp nếu dữ liệu phân ngẫu nhiên theo cụm. Trước khi gọi hàm trên dữ liệu thật, cần kiểm tra những tiền đề ở mục 6.

## 19. R: lập bảng độ nhạy từ số đếm đã xác minh

Nếu nhóm phân tích dùng **R**, có thể tái tạo hai kịch bản đầu tiên bằng **base R** từ bảng tổng hợp thay vì lưu dữ liệu cá nhân. Đoạn mã độc lập dưới đây dùng **z-test hai tỷ lệ không hiệu chỉnh liên tục**, giữ đúng thứ tự C rồi T:

~~~r
# Hai kịch bản là hai dân số được báo riêng, không gộp.
scenarios <- data.frame(
  scenario = c("Primary all assigned", "Non-QA population"),
  n_C = c(1000L, 950L),
  x_C = c(100L, 97L),
  n_T = c(1000L, 950L),
  x_T = c(130L, 112L)
)

two_rate_summary <- function(n_c, x_c, n_t, x_t, alpha = 0.05) {
  stopifnot(
    n_c > 0, n_t > 0,
    0 <= x_c, x_c <= n_c,
    0 <= x_t, x_t <= n_t
  )
  pc <- x_c / n_c
  pt <- x_t / n_t
  diff <- pt - pc
  pooled <- (x_c + x_t) / (n_c + n_t)
  se0 <- sqrt(pooled * (1 - pooled) * (1/n_c + 1/n_t))
  if (se0 <= 0) stop("SE0 = 0: khong dung z-test nay")
  z <- diff / se0
  pvalue <- 2 * pnorm(abs(z), lower.tail = FALSE)
  se1 <- sqrt(pc * (1-pc)/n_c + pt * (1-pt)/n_t)
  margin <- qnorm(1-alpha/2) * se1
  c(
    p_C = pc, p_T = pt,
    diff_pp = 100*diff,
    p_value = pvalue,
    ci_low_pp = 100*(diff-margin),
    ci_high_pp = 100*(diff+margin),
    reject_at_5pct = as.numeric(pvalue <= alpha)
  )
}

res <- do.call(rbind, lapply(seq_len(nrow(scenarios)), function(i) {
  r <- scenarios[i, ]
  two_rate_summary(r$n_C, r$x_C, r$n_T, r$x_T)
}))
result <- cbind(scenarios["scenario"], as.data.frame(res))
print(result)

stopifnot(
  isTRUE(all.equal(result$diff_pp[1], 3)),
  isTRUE(all.equal(result$diff_pp[2], 100*15/950)),
  result$p_value[1] > 0.03,
  result$p_value[1] < 0.04,
  result$p_value[2] > 0.25,
  result$p_value[2] < 0.30
)

# Kịch bản thiếu outcome: 40 C và 60 T không có kết quả.
# Đếm từ số outcome đã BIẾT; không tự coi missing là conversion 0.
nc <- nt <- 1000L
seen_c <- 100L
seen_t <- 130L
missing_c <- 40L
missing_t <- 60L

lower_pp <- 100*(seen_t/nt - (seen_c+missing_c)/nc)
upper_pp <- 100*((seen_t+missing_t)/nt - seen_c/nc)
stopifnot(
  isTRUE(all.equal(lower_pp, -1)),
  isTRUE(all.equal(upper_pp, 9))
)
print(c(lower_bound_pp = lower_pp, upper_bound_pp = upper_pp))

# Tipping point: nếu 2/40 người C chưa biết đã chuyển đổi,
# còn T chưa biết đều không, hiệu số còn +2,8 pp.
tipping <- two_rate_summary(1000, 102, 1000, 130)
print(tipping)
stopifnot(
  isTRUE(all.equal(unname(tipping["diff_pp"]), 2.8)),
  tipping["p_value"] > 0.05
)

# Kiểm chứng chéo kiểm định Pearson hai tỷ lệ không continuity correction:
crosscheck <- prop.test(
  x = c(100, 130),
  n = c(1000, 1000),
  alternative = "two.sided",
  correct = FALSE
)
print(crosscheck$p.value)
~~~

**Lưu ý:** `prop.test()` của R dùng quy ước kiểm định/khoảng tin cậy riêng; không mặc định khoảng từ `prop.test` trùng với khoảng Wald được tự tính. Khi đối chiếu Python/R, cần thống nhất **phương pháp, cách hiệu chỉnh liên tục, giả thuyết, hướng kiểm định, xử lý missing và dữ liệu đầu vào**.

## 20. SQL: kiểm tra rule loại và duy trì grain một người

Khi cần gắn cờ loại mẫu trong kho dữ liệu, cách an toàn là **báo cả dòng được giữ và bị loại**, sau đó tổng hợp theo lý do. Đoạn SQL sau là **mẫu áp dụng cho bảng giả định `experiment_users`**; bảng này không được tạo trong bài, nên đoạn SQL **cần môi trường dữ liệu tương ứng**:

~~~sql
-- MẪU CHO BẢNG experiment_users CÓ 1 DÒNG / user_id.
-- Cột minh họa: user_id, assigned_group, market,
-- qa_test_preassigned, converted_7d, outcome_complete.
WITH eligible AS (
    SELECT
      user_id,
      assigned_group,
      market,
      qa_test_preassigned,
      converted_7d,
      outcome_complete,
      CASE
        WHEN qa_test_preassigned THEN 'EXCLUDE_QA'
        ELSE 'RETAIN_NON_QA'
      END AS eligibility_bucket
    FROM experiment_users
    WHERE assigned_group IN ('C', 'T')
),
quality_summary AS (
    SELECT
      eligibility_bucket,
      assigned_group,
      COUNT(*) AS n_users,
      COUNT(*) FILTER (WHERE outcome_complete) AS n_complete,
      COUNT(*) FILTER (WHERE NOT outcome_complete) AS n_incomplete,
      SUM(
        CASE WHEN outcome_complete AND converted_7d = 1
             THEN 1 ELSE 0 END
      ) AS n_known_converted
    FROM eligible
    GROUP BY eligibility_bucket, assigned_group
)
SELECT *
FROM quality_summary
ORDER BY eligibility_bucket, assigned_group;
~~~

**Đối soát trước khi ước lượng**:

- `COUNT(*) = COUNT(DISTINCT user_id)` nếu grain thật là một người.
- Mỗi người được gán **đúng một** nhóm C/T.
- `n_complete+n_incomplete=n_users` khi `outcome_complete` được chuẩn hóa thành boolean không NULL.
- Tổng các bucket `EXCLUDE_QA` và `RETAIN_NON_QA` theo nhóm bằng toàn bộ assigned.
- `n_known_converted \le n_complete` trong mọi bucket.
- Không dùng `SUM(COALESCE(converted_7d,0))` như là số chuyển đổi **thật** trong nhóm missing.

Nếu bảng sự kiện có nhiều dòng cho một người, phải tổng hợp về `user_id` trước khi nối assignment; việc dùng `DISTINCT` hậu JOIN có thể giúp đếm số người nhưng **không tự sửa tổng tiền, thời gian hay quan hệ khóa sai**.

## 21. Bảng báo cáo độ nhạy mẫu

Một báo cáo tốt luôn có **phân tích chính ở đầu**, sau đó mới tới các cách xử lý thay thế và nhãn về estimand:

| Phân tích | Đơn vị/dân số | C / T (chuyển đổi/người) | Hiệu số T−C | p-value | Đọc kết quả |
| --- | --- | --- | ---: | ---: | --- |
| **Primary, outcome đầy đủ** | Tất cả người được gán, n=2.000 | 100/1.000; 130/1.000 | **+3,00 đ.%** | **≈0,0355** | Bác bỏ ở 5%; hiệu ứng sát ngưỡng |
| **Non-QA** | Người không QA, n=1.900 | 97/950; 112/950 | **+1,58 đ.%** | **≈0,27** | Dân số khác; không bác bỏ |
| **Observed-outcome only** | Chỉ người có outcome, n=1.900 | 100/960; 130/940 | **+3,41 đ.%** | **Không dùng làm kết luận ITT mặc định** | Có thể thiên lệch do thiếu outcome |
| **Missing: giả định xC=2, xT=0** | Tất cả 2.000 người được gán, với giả định outcome chưa biết | 102/1.000; 130/1.000 | **+2,80 đ.%** | **≈0,051** | Không bác bỏ ở 5% trong kịch bản |
| **Missing: biên không giả định** | Tất cả 2.000 người, outcome nhị phân chưa biết | C: 100–140; T: 130–190 | **−1,00 đến +9,00 đ.%** | Không áp một p-value duy nhất | Không khẳng định chắc dấu |
| **urban** | 1.000 người thị trường urban | 60/500; 85/500 | **+5,00 đ.%** | **≈0,025** | Phân nhóm, cần lưu mục tiêu |
| **rural** | 1.000 người thị trường rural | 40/500; 45/500 | **+1,00 đ.%** | **≈0,57** | Không chứng minh hiệu ứng khác urban |

**Các dòng “missing” là kịch bản thay thế trên tập 2.000 người**, không đồng thời là outcome hoàn chỉnh của phân tích primary. Bảng phục vụ học cách thay đổi giả định; **không cộng các dòng thành một tập mẫu lớn**, cũng không chọn dòng có p-value nhỏ nhất làm kết luận chung.

### 21.1. Thêm cột phân biệt mục tiêu phân tích

Trong dashboard thực, nên có thêm:

| Trường | Ý nghĩa |
| --- | --- |
| `analysis_id` | Mã phiên bản quy tắc duy nhất |
| `analysis_role` | PRIMARY / PRESPECIFIED_SENSITIVITY / EXPLORATORY |
| `estimand_id` | Đại lượng muốn ước lượng, dân số đích và outcome |
| `inclusion_rule` | Điều kiện giữ/loại, thời điểm tồn tại của biến |
| `missingness_assumption` | MAR/MNAR, complete-case, worst/best case, tipping parameters |
| `n_C, n_T` | Mẫu số người hợp lệ theo nhóm |
| `excluded_C, excluded_T` | Số bị loại với lý do |
| `missing_C, missing_T` | Outcome không biết, không âm thầm chuyển 0 |
| `effect, ci_low, ci_high` | Ước lượng và bất định trên cùng thang |
| `test_method, p_value, alpha` | Phép kiểm định và quy tắc quyết định |
| `data_as_of, code_version` | Khả năng tái lập kết quả |

Không nên chỉ lưu một cột `significant`. Đó là kết luận rời rạc bị mất phần lớn thông tin về độ lớn, bất định và tính hợp lệ của đối tượng phân tích.

## 22. Cách chuyển bảng độ nhạy thành quyết định kinh doanh

Giả sử nhóm sản phẩm đề xuất triển khai khi có **lợi ích ít nhất +2 điểm phần trăm** và không làm xấu các guardrails. Từ kết quả minh họa:

1. Phân tích primary có **ước lượng dương +3 điểm phần trăm** và p-value nhỏ hơn 0,05, nhưng cận dưới gần **+0,21 điểm phần trăm** — **chưa chứng minh** vượt +2 điểm phần trăm.
2. Dân số non-QA có hiệu số **+1,58 điểm phần trăm** và khoảng bất định còn rộng; nếu non-QA là khách hàng mục tiêu, **cần ưu tiên đúng estimand khách thật**.
3. Chỉ có 40/60 người thiếu outcome đã tạo **biên −1 đến +9 điểm phần trăm**; độ đầy đủ log là một rủi ro phải giải quyết.
4. Urban có hiệu số lớn hơn rural, nhưng **chưa có bằng chứng đủ về tương tác** theo kiểm định minh họa; không nên vội kết luận chỉ urban hưởng lợi.
5. Nếu guardrails về chất lượng yêu cầu liên hệ, spam hoặc khiếu nại chưa được kiểm tra, không thể nói thay đổi “an toàn” chỉ nhờ conversion tăng.

Một quyết định có cơ sở có thể là **điều tra và khắc phục lỗi log, xác định dân số mục tiêu đúng, chạy bổ sung dữ liệu/trial theo kế hoạch, và đánh giá hiệu ứng cùng guardrails** trước khi mở rộng. Đây chỉ là **hướng ra quyết định theo dữ liệu giả định**, không phải khuyến nghị triển khai sản phẩm thực tế.

### 22.1. Viết kết luận phân biệt bốn lớp thông tin

**Quan sát:** “Trong toàn bộ 2.000 người, chênh lệch chuyển đổi là +3 điểm phần trăm.”

**Phân tích thống kê:** “Kiểm định z hai phía p≈0,0355; khoảng Wald gần đúng 95% từ +0,21 đến +5,79 điểm phần trăm.”

**Độ nhạy:** “Khi xét dân số non-QA, ước lượng chỉ còn +1,58 điểm phần trăm; dưới kịch bản outcome thiếu, quyết định ở ngưỡng 5% có thể đổi.”

**Giới hạn và hành động:** “Không thể quy các thay đổi p-value thành bằng chứng nguyên nhân khi rule đổi dân số; cần làm rõ eligibility và chất lượng log, đồng thời xét guardrails trước quyết định.”

## 23. Bài tập vận dụng

Tất cả câu hỏi dùng **chính dữ liệu giả định mục 4–11**; các kịch bản thiếu outcome và loại QA được xem **riêng**. Hãy giải trước khi mở phần tự đối chiếu.

### Bài 1 — Định nghĩa estimand

Viết đơn vị phân ngẫu nhiên, đơn vị phân tích, outcome và estimand cho ITT. Nếu thay từ “mọi người được gán” thành “chỉ người có ít nhất hai phiên sau assignment”, vì sao không còn chắc chắn ước lượng cùng hiệu ứng?

### Bài 2 — Kiểm định chính

Với `100/1000` ở C và `130/1000` ở T, tính chênh lệch theo **điểm phần trăm** và **tăng tương đối**. Tính tỷ lệ gộp `\hat p_{\mathrm{pool}}`, sai số chuẩn kiểm định và `z` gần đúng. Kết quả có bác bỏ `H_0` ở `\alpha=0,05` không?

### Bài 3 — Loại tài khoản QA

Sau loại QA, C còn `97/950` và T còn `112/950`. Tính hai tỷ lệ, chênh lệch và giải thích ít nhất **hai lý do** khiến kết quả khác phân tích ban đầu. Đây có phải bằng chứng bản thân kiểm định ban đầu **tính sai công thức** không?

### Bài 4 — Complete-case khi outcome thiếu

Một snapshot có `100` chuyển đổi trong `960` người C có outcome và `130` chuyển đổi trong `940` người T có outcome. Tính chênh lệch observed cases. Vì sao không được gọi đó là ITT không thiên lệch nếu chưa có giả định/kiểm tra về missingness?

### Bài 5 — Giới hạn outcome thiếu

C có 40 người thiếu outcome, T có 60 người thiếu. Số chuyển đổi đã biết là 100 và 130. Hãy tính **biên thấp nhất và cao nhất** của chênh lệch trên 1.000 người mỗi nhóm. Tại sao đây **không phải** khoảng tin cậy 95%?

### Bài 6 — Tipping point của dấu và ý nghĩa thống kê

Từ `\Delta(x_C,x_T)=(30+x_T-x_C)/1000`:

1. Nếu `x_T=0`, cần ít nhất bao nhiêu người C thiếu thật sự chuyển đổi để chênh lệch **không dương**?
2. Nếu `x_C=2` và `x_T=0`, hiệu số là bao nhiêu điểm phần trăm? Theo z-test cùng loại, tại sao quyết định ở 5% có thể đổi dù hiệu số vẫn dương?

### Bài 7 — Thị trường và tương tác

Urban chênh +5 điểm phần trăm, rural chênh +1 điểm phần trăm. Hãy viết `H_0` của **tương tác**, tính hiệu giữa hai chênh lệch và giải thích vì sao `p_{\mathrm{urban}}<0,05` trong khi `p_{\mathrm{rural}}>0,05` **không tự chứng minh** hiệu ứng giữa hai thị trường khác nhau.

### Bài 8 — Loại sau can thiệp

Một người phân tích chỉ giữ người có `sessions_after_assignment>=2` để “công bằng”. Biến này có thể chịu tác động của giao diện không? Việc lọc có thể gây loại thiên lệch gì? Nếu muốn đo ITT, nên phân tích theo nhóm nào?

### Bài 9 — So mô hình

Một báo cáo trình bày chênh lệch risk difference **+3 điểm phần trăm**, còn báo cáo khác trình bày odds ratio từ logistic regression là **1,35**. Có thể kết luận hai kết quả “mâu thuẫn” chỉ vì 3 và 1,35 khác nhau không? Cần chuẩn hóa thang/estimand thế nào để so?

### Bài 10 — Mức lợi ích kinh doanh

Sản phẩm yêu cầu **tăng ít nhất +2 điểm phần trăm** mới đáng triển khai. Dữ liệu chính cho +3 điểm phần trăm, CI gần đúng **+0,21 đến +5,79 điểm phần trăm**. Có đủ để khẳng định tác động thật **vượt +2 điểm phần trăm** ở cùng tiêu chuẩn bất định không? Nếu non-QA chỉ +1,58 điểm phần trăm, điều đó ảnh hưởng quyết định thế nào?

### Bài 11 — Nhiều phép thử

Một nhóm đã chạy 30 quy tắc loại mẫu khác nhau, chỉ công bố quy tắc có p-value nhỏ nhất. Hãy nêu ít nhất **ba nguy cơ** và cách báo cáo minh bạch thay thế, bao gồm phân biệt rule đổi dân số hay chỉ đổi cách tính.

### Bài 12 — Lập bảng và kết luận

Tạo bảng gồm ít nhất bốn hàng **primary**, **non-QA**, **complete-outcome** và **missing-bound** với: số người mỗi nhóm, số chuyển đổi biết được, chênh lệch, nhãn estimand và một câu giới hạn. Viết đoạn 4–6 câu trình bày một kết luận phù hợp cho người ra quyết định.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** Đơn vị phân nhóm và phân tích là **user_id**; outcome = có ít nhất một yêu cầu hợp lệ trong **7 ngày**; estimand ITT là hiệu số xác suất kết quả khi được gán T so với C trong dân số đã định trước. Lọc `sessions_after_assignment>=2` dùng biến có thể do treatment tác động và mức quan tâm tiềm ẩn ảnh hưởng, nên có thể tạo **selection bias**; kết quả không tự còn là ITT.

**Bài 2:** C `10\%`, T `13\%`; chênh **+3 điểm phần trăm**, tăng tương đối `3/10=30\%`. `\hat p_{\mathrm{pool}}=230/2000=0,115`, `SE_0≈0,01427`, `z≈2,10`, p≈**0,0355**, nên bác bỏ `H_0` theo kiểm định hai phía đã chốt ở mức 5%.

**Bài 3:** C `97/950≈10,21\%`, T `112/950≈11,79\%`, chênh **15/950 ≈ +1,58 điểm phần trăm**. Ta đổi **dân số đích** và loại các outcome khác nhau (C mất 3 chuyển đổi, T mất 18) trong khi n mỗi nhóm giảm 50. Không kết luận công thức kiểm định ban đầu sai; phải xem rule QA được định trước hay chọn hậu nghiệm và outcome của tài khoản QA có phù hợp mục tiêu không.

**Bài 4:** `100/960≈10,42\%`; `130/940≈13,83\%`; chênh **≈+3,41 điểm phần trăm**. Người thiếu log vẫn thuộc dân số được gán; nếu xác suất mất log liên quan group/outcome thì complete cases là nhóm được chọn lọc, không còn tự đại diện toàn bộ ITT.

**Bài 5:** Biên thấp: C có 140/1000, T có 130/1000 → **−1 điểm phần trăm**. Biên cao: C có 100/1000, T có 190/1000 → **+9 điểm phần trăm**. Đây là biên logic **do chưa biết outcome** trong mẫu người đã gán, không phản ánh phân phối lấy mẫu và không phải CI 95%.

**Bài 6:** (1) Khi `x_T=0`, điều kiện `x_C\ge30`, tức **ít nhất 30/40 người C thiếu** chuyển đổi để hiệu số không dương. (2) Với `x_C=2`, `x_T=0`, tỷ lệ C `102/1000=10,2\%`, T `130/1000=13\%`, chênh **+2,8 điểm phần trăm**. P-value z hai phía khoảng **0,051**, vừa vượt 0,05; quyết định đổi nhãn nhưng **hướng ước lượng vẫn dương**.

**Bài 7:** `H_0^{\mathrm{interaction}}:(p_{T,u}-p_{C,u})-(p_{T,r}-p_{C,r})=0`. Chênh của hai hiệu số là **4 điểm phần trăm**. Một kiểm định tương tác gần đúng cho p≈**0,16**; “một nhóm significant, nhóm kia không” không chứng minh giữa hai nhóm có khác biệt được hỗ trợ thống kê.

**Bài 8:** Số phiên sau assignment có thể do giao diện mới tác động, đồng thời liên quan mức quan tâm chưa đo. Lọc theo biến này có nguy cơ **selection/collider bias**, làm mất khả năng so sánh ngẫu nhiên. Đối với ITT, giữ người đã được phân nhóm theo **assignment ban đầu** và xử lý missing/pending theo kế hoạch riêng.

**Bài 9:** Không. Risk difference đo **điểm phần trăm**; odds ratio đo **tỷ số odds**, một thang phi tuyến. Cần thống nhất dân số, outcome, covariate pre-treatment và biểu diễn hiệu ứng về cùng thang, ví dụ **marginal standardized risk difference**, rồi mới đối chiếu.

**Bài 10:** **Chưa đủ**: CI bắt đầu từ **+0,21**, còn chứa các hiệu ứng nhỏ hơn **+2**. Non-QA **+1,58** là ước lượng điểm dưới ngưỡng lợi ích; nếu non-QA là khách thật, cần xem nó như estimand quan trọng, kiểm tra bất định và guardrails, không ra quyết định chỉ bằng p của phân tích base.

**Bài 11:** Nguy cơ **p-hacking/multiplicity**, sai estimand khi rule đổi dân số, loại mẫu dựa outcome/hậu can thiệp gây thiên lệch, mất khả năng tái lập và phóng đại hiệu ứng. Nên chốt primary, đăng ký các rule có cơ sở, chạy và công bố **toàn bộ bảng/specification curve**, tách các estimand khác nhau, lưu số bị loại và lý do; xác nhận kết quả khám phá nếu cần.

**Bài 12:** Ví dụ bảng: primary C100/1000, T130/1000 → **+3,00 đ.%**; non-QA C97/950, T112/950 → **+1,58 đ.%** (dân số khác); observed-only C100/960, T130/940 → **+3,41 đ.%** (không tự đại diện ITT); missing-bound C100–140/1000, T130–190/1000 → **−1 đến +9 đ.%** (không phải CI). Kết luận nên ghi **phân tích chính và CI**, giải thích thay đổi theo QA/missing, phân biệt đổi estimand với đổi giả định, chưa khẳng định lợi ích chắc chắn vượt ngưỡng kinh doanh và đề nghị kiểm tra eligibility/log trước quyết định.

</details>

## 24. Checklist trước khi công bố robustness/sensitivity analysis

- [ ] Đã định nghĩa **câu hỏi kinh doanh, estimand, grain, dân số, outcome và cửa sổ đo**.
- [ ] Có **primary analysis** được chốt trước, không chọn phương án có p-value đẹp nhất làm primary sau khi xem dữ liệu.
- [ ] `H_0`, `H_1`, `\alpha`, hướng kiểm định, MDE/lợi ích tối thiểu và đơn vị phân ngẫu nhiên được ghi rõ.
- [ ] Đã kiểm tra **randomization, SRM, assignment ID, event log, trùng ID, missing/pending** và outcome đủ cửa sổ.
- [ ] Mỗi **quy tắc loại mẫu** có mã rule, lý do nghiệp vụ và **thời điểm tạo cờ**.
- [ ] Phân biệt **loại trước can thiệp** với **loại theo hành vi/outcome sau can thiệp**.
- [ ] Không lọc người không chuyển đổi hoặc không dùng tính năng rồi gọi kết quả còn lại là ITT.
- [ ] Đã báo số **người, số chuyển đổi, số thiếu và số bị loại theo C/T** cho mỗi phương án.
- [ ] Không coi **outcome không log được** là 0 nếu chưa có bằng chứng về nguồn.
- [ ] Đã tính kịch bản thiếu dữ liệu có cơ sở hoặc ít nhất **biên logic**, ghi giả định của mỗi kịch bản.
- [ ] Nếu kết luận gần ranh `p=0,05`, đã xem **tipping point** và diễn giải bằng cả hiệu ứng, CI và ngưỡng kinh doanh.
- [ ] Phân biệt **đổi dân số/estimand** với **đổi phép kiểm định** cho cùng dân số.
- [ ] Khi dùng logistic, không so odds ratio trực tiếp với điểm phần trăm; đã quy đổi về thang phù hợp nếu muốn đối chiếu.
- [ ] Không điều chỉnh vô cớ cho biến hậu can thiệp hoặc biến chịu tác động của treatment.
- [ ] Khi phân tích subgroup, không lấy chênh p-values làm kiểm định tương tác; đã ghi kế hoạch multiplicity.
- [ ] Không chọn một trong nhiều rule/model sau khi đã xem kết quả mà không công bố lịch sử phân tích.
- [ ] Khoảng tin cậy và sai số chuẩn phù hợp **thiết kế người/cụm**, số lượng nhỏ và giả định phân phối.
- [ ] Có **bảng spec/robustness đầy đủ**, kèm analysis_id, data_as_of, code_version và giả định.
- [ ] Kết luận tách **quan sát, bất định, giới hạn, thay đổi câu hỏi và tác động đến quyết định**.
- [ ] Chưa gọi một kết quả là “an toàn để triển khai” khi guardrails, chi phí và phạm vi suy rộng chưa được xem.

## 25. Ghi nhớ

**Độ nhạy của kết luận** hỏi điều gì thay đổi khi ta điều chỉnh **giả định, quy tắc loại mẫu hoặc mô hình**. Phân tích tốt không cố chứng minh một kết quả “luôn đúng”, mà xác định **những điều kiện khiến kết quả giữ vững, suy yếu hoặc đổi ý nghĩa**.

Trong bộ dữ liệu giả định, phân tích đầy đủ của **2.000 người** cho **+3,00 điểm phần trăm** và p≈**0,0355**. Khi chỉ xét người **không QA**, chênh còn **+1,58 điểm phần trăm** và p≈**0,27**, nhưng đó cũng là **dân số đích khác**. Khi tạo kịch bản mất outcome ở 40 người C và 60 người T, giới hạn logic của hiệu số trên người được gán là **−1,00 đến +9,00 điểm phần trăm**; chỉ **hai outcome C chưa biết** được giả định chuyển đổi, với T thiếu đều không chuyển đổi, đã có thể đẩy p-value gần **0,051** dù hiệu số vẫn dương.

Vì vậy trong **DATA_ANALYTICS**, hãy luôn đi theo chuỗi: **chốt estimand → kiểm tra dữ liệu và thiết kế → tính primary → xác định biến thể có cơ sở → chạy toàn bộ và đối soát → phân biệt thay đổi estimand với bất định → báo độ lớn, CI, p-value và rủi ro → khuyến nghị phù hợp giới hạn**. Một kết luận đáng tin là kết luận **được định nghĩa rõ, kiểm tra nghiêm túc và trình bày trung thực**, chứ không phải kết luận có nhiều biến thể vừa chạm ngưỡng ý nghĩa thống kê.
