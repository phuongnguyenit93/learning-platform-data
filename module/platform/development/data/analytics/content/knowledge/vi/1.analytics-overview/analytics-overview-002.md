# Các dạng phân tích mô tả, chẩn đoán, dự báo và hỗ trợ quyết định

Trong **DATA_ANALYTICS**, phân tích dữ liệu bắt đầu từ một câu hỏi kinh doanh, sau đó chuyển thành kế hoạch thu thập, khám phá, kiểm định và diễn giải dữ liệu để đưa ra khuyến nghị có căn cứ. Python hoặc R giúp thực hiện các bước tính toán; điều quan trọng hơn là chọn đúng **loại câu hỏi**, **mức độ bằng chứng** và **quyết định** mà kết quả cần hỗ trợ.

Bốn dạng phân tích thường gặp là **mô tả (descriptive)**, **chẩn đoán (diagnostic)**, **dự báo (predictive)** và **hỗ trợ quyết định / đề xuất hành động (prescriptive)**. Chúng bổ sung cho nhau nhưng không nhất thiết phải thực hiện theo một thứ tự cứng nhắc.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt bốn dạng phân tích theo câu hỏi kinh doanh, phương pháp và đầu ra.
2. Tính đúng một chỉ số kinh doanh, phân rã biến động theo nhóm và tránh kết luận nhân quả vội vàng.
3. Xây dựng dự báo cơ sở và nhận diện giả định, độ bất định, nguy cơ rò rỉ dữ liệu.
4. Chuyển kết quả phân tích thành lựa chọn hành động có mục tiêu, chi phí, ràng buộc và cách đo tác động.

## 1. Bốn dạng phân tích trả lời bốn câu hỏi khác nhau

| Dạng phân tích | Câu hỏi cốt lõi | Kỹ thuật thường dùng | Đầu ra điển hình |
| --- | --- | --- | --- |
| **Mô tả** | Điều gì đã xảy ra? Xảy ra ở đâu, khi nào, với nhóm nào? | Tổng hợp KPI, thống kê mô tả, EDA, biểu đồ xu hướng, phân khúc, cohort | Báo cáo hiện trạng, dashboard, bảng so sánh |
| **Chẩn đoán** | Điều gì liên quan đến biến động? Có bằng chứng nào giải thích nguyên nhân? | Phân rã chỉ số, so sánh nhóm, phân tích phễu, kiểm định giả thuyết, thiết kế thí nghiệm | Giả thuyết được ưu tiên và mức độ bằng chứng |
| **Dự báo** | Điều gì có thể xảy ra trong tương lai hoặc với một quan sát mới? | Hồi quy, phân loại, mô hình chuỗi thời gian, dự báo theo kịch bản | Giá trị dự đoán, xác suất, khoảng dự báo và sai số |
| **Hỗ trợ quyết định** | Nên chọn hành động nào để đạt mục tiêu trong các ràng buộc? | Phân tích kịch bản, tối ưu hóa, thử nghiệm A/B, ước lượng tác động và chi phí–lợi ích | Phương án, điều kiện triển khai, tiêu chí dừng/tiếp tục |

**Phân biệt quan trọng:** dự báo cho biết một kết quả *có khả năng* xảy ra; hỗ trợ quyết định cần đánh giá kết quả *nếu thực hiện một hành động*. Hai câu hỏi này khác nhau vì dự đoán tốt không tự động chứng minh một biện pháp sẽ tạo ra thay đổi.

## 2. Tình huống xuyên suốt: tỷ lệ đặt chỗ giảm

Giả sử một nền tảng đặt thuê ghi nhận tỷ lệ phiên truy cập có đặt chỗ thành công giảm từ tháng 6 sang tháng 7. Nhóm kinh doanh muốn biết nguyên nhân và nên cải thiện điểm nào.

Để ví dụ có thể tính toán rõ ràng, ta **giả định**:

- Mỗi phiên đủ điều kiện được gán đúng một tháng và một kênh thu hút: **Organic** (tự nhiên) hoặc **Paid** (trả phí).
- Một phiên được xem là **chuyển đổi** khi có ít nhất một đặt chỗ hoàn tất; mỗi phiên chỉ được đếm một lần trong tử số.
- Dữ liệu đã loại phiên bot, phiên không đủ điều kiện và đơn bị hủy theo quy tắc đo lường thống nhất; các con số dưới đây chỉ là **dữ liệu minh họa**, không phải số liệu của một doanh nghiệp thực tế.

**Chỉ số chính:**

\[
\text{Tỷ lệ chuyển đổi phiên} =
\frac{\text{Số phiên có đặt chỗ hoàn tất}}{\text{Tổng số phiên đủ điều kiện}}\times 100\%.
\]

| Tháng | Kênh | Phiên đủ điều kiện | Phiên chuyển đổi | Tỷ lệ chuyển đổi |
| --- | --- | ---: | ---: | ---: |
| 06/2026 | Organic | 6.000 | 420 | 7,0% |
| 06/2026 | Paid | 4.000 | 80 | 2,0% |
| **06/2026** | **Tổng** | **10.000** | **500** | **5,0%** |
| 07/2026 | Organic | 4.800 | 336 | 7,0% |
| 07/2026 | Paid | 7.200 | 144 | 2,0% |
| **07/2026** | **Tổng** | **12.000** | **480** | **4,0%** |

Dữ liệu ở **mức tổng hợp tháng × kênh**. Với dữ liệu thực, cần giữ bản ghi ở mức phiên hoặc người dùng để làm sạch, phân tích luồng hành vi và thiết kế kiểm định phù hợp.

## 3. Phân tích mô tả: chuyện gì đã xảy ra?

Từ bảng trên, phân tích mô tả xác nhận:

- Số phiên tăng từ 10.000 lên 12.000, tức **+20%**.
- Số phiên chuyển đổi giảm từ 500 còn 480, tức **−4%**.
- Tỷ lệ chuyển đổi giảm từ 5,0% xuống 4,0%: **−1,0 điểm phần trăm**, tương đương **−20% theo tỷ lệ tương đối**.
- Tỷ trọng phiên Paid tăng từ 40% lên 60%.

Điểm dễ nhầm là **điểm phần trăm** khác **phần trăm thay đổi**: từ 5% xuống 4% là giảm 1 điểm phần trăm, hoặc giảm 20% so với mức 5% ban đầu.

Khi tính tỷ lệ toàn nền tảng, phải dùng **tổng tử số chia tổng mẫu số**. Lấy trung bình cộng hai tỷ lệ kênh (7% và 2%) sẽ sai khi quy mô hai kênh khác nhau.

Trong dự án thực tế, đầu ra mô tả nên có thời gian quan sát, đơn vị đo, nguồn dữ liệu, định nghĩa KPI, biểu đồ xu hướng và phân đoạn theo kênh, thiết bị, khu vực, khách mới/cũ. Trước khi kết luận, kiểm tra sự thay đổi tracking, dữ liệu trễ, số bản ghi trùng và mẫu số có bị thay đổi hay không.

**Giới hạn:** mô tả xác nhận biến động, nhưng không cho biết vì sao biến động xảy ra.

## 4. Phân tích chẩn đoán: điều gì giải thích biến động?

Tỷ lệ chuyển đổi của **từng kênh không đổi** giữa hai tháng: Organic vẫn 7% và Paid vẫn 2%. Thứ thay đổi là **cơ cấu lưu lượng**.

Tỷ lệ chung là trung bình có trọng số theo tỷ trọng phiên:

\[
r_{\text{chung}} = \sum_k w_k r_k,
\]

trong đó \(w_k\) là tỷ trọng phiên của kênh \(k\), còn \(r_k\) là tỷ lệ chuyển đổi của kênh đó.

- Tháng 6: \(0{,}60\times7\%+0{,}40\times2\%=5{,}0\%\).
- Tháng 7: \(0{,}40\times7\%+0{,}60\times2\%=4{,}0\%\).

Vì tỷ lệ trong mỗi kênh giữ nguyên, **toàn bộ mức giảm 1 điểm phần trăm trong dữ liệu minh họa được giải thích về mặt số học bởi thay đổi tỷ trọng kênh**. Đây là ví dụ về **hiệu ứng cơ cấu nhóm (mix effect)**: chỉ số tổng thể xấu đi dù chỉ số trong từng nhóm không xấu đi.

Tuy nhiên, phân rã này **chưa chứng minh quan hệ nhân quả** rằng chiến dịch Paid hoặc một quyết định marketing gây giảm chuyển đổi. Kênh có thể phản ánh khác biệt về ý định người dùng, mùa vụ, phương pháp gán nguồn hoặc yếu tố khác.

Một quy trình chẩn đoán đáng tin cậy gồm:

1. **Xác nhận chỉ số:** cùng định nghĩa phiên, chuyển đổi, cửa sổ ghi nhận và múi giờ ở hai giai đoạn.
2. **Phân rã:** so sánh tỷ trọng nhóm và kết quả trong nhóm; kiểm tra phễu từ xem trang → tìm kiếm → xem chi tiết → đặt chỗ.
3. **Đặt giả thuyết cạnh tranh:** thay đổi nguồn traffic; thay đổi thiết bị; thời gian tải; giá; nguồn cung; sự cố thanh toán; chậm ghi nhận đơn.
4. **Tìm bằng chứng:** phân tích theo cohort, biến kiểm soát, nhật ký thay đổi sản phẩm, kiểm định thống kê khi giả định phù hợp.
5. **Xác định giới hạn kết luận:** tương quan và phân rã chỉ số thường chỉ đủ để khoanh vùng; muốn khẳng định tác động của một thay đổi, ưu tiên thí nghiệm ngẫu nhiên hoặc thiết kế nhân quả có giả định được kiểm tra.

Một khác biệt thấy trên dashboard có thể chỉ là dao động ngẫu nhiên. Cần xét cỡ mẫu, độ lớn hiệu ứng, khoảng tin cậy và việc đã kiểm tra nhiều nhóm cùng lúc. Nếu một người có nhiều phiên, các phiên không nhất thiết độc lập; lựa chọn đơn vị thống kê và phương pháp kiểm định phải phản ánh điều đó.

## 5. Phân tích dự báo: điều gì có thể xảy ra?

Giả sử kế hoạch tháng tới dự kiến **15.000 phiên**, trong đó Organic chiếm **40%** và Paid chiếm **60%**. Nếu tỷ lệ chuyển đổi trong từng kênh giữ như tháng 7, dự báo cơ sở theo kịch bản là:

\[
\begin{aligned}
\widehat{C}
&= (15\,000\times0{,}40\times0{,}07)
 +(15\,000\times0{,}60\times0{,}02)\\
&= 420 + 180 = \mathbf{600\text{ phiên chuyển đổi}}.
\end{aligned}
\]

Tỷ lệ dự báo là \(\frac{600}{15\,000} = 4{,}0\%\). Con số **600** là kết quả của **kịch bản có điều kiện**, chưa phải dự báo đáng tin cậy nếu không kiểm chứng giả định về lưu lượng, cơ cấu và xác suất chuyển đổi.

Đối với dữ liệu thực, chọn phương pháp theo bài toán:

| Bài toán | Ví dụ mô hình | Cách đánh giá thích hợp |
| --- | --- | --- |
| Dự báo nhu cầu theo ngày/tuần | Seasonal naïve, hồi quy với lịch, mô hình chuỗi thời gian | Chia tập theo thời gian; MAE, WAPE và sai số theo mùa |
| Dự đoán người dùng có chuyển đổi | Logistic regression, cây quyết định, mô hình tăng cường | Tập kiểm tra ngoài mẫu; precision/recall, PR-AUC, độ hiệu chuẩn xác suất |
| Dự đoán giá trị đơn hoặc doanh thu | Hồi quy với biến kinh doanh hợp lệ | MAE/RMSE; phân tích sai số theo phân khúc |

**Các nguyên tắc cần giữ:**

- Dùng mô hình cơ sở đơn giản làm mốc trước khi xây mô hình phức tạp.
- Tách huấn luyện và kiểm tra theo **thời điểm dự báo**; tránh dùng dữ liệu tương lai hoặc thuộc tính chỉ biết sau khi đặt chỗ (**data leakage**).
- Đánh giá trên giai đoạn chưa nhìn thấy, có thể bằng **rolling backtest**; kiểm tra sai số riêng ở nhóm mới, mùa cao điểm, kênh nhỏ.
- Thể hiện **độ bất định** bằng khoảng dự báo/kịch bản thấp–cơ sở–cao khi có đủ dữ liệu; không ngụy tạo một khoảng tin cậy từ hai tháng minh họa.
- Theo dõi sai số sau triển khai vì hành vi khách hàng và điều kiện thị trường có thể thay đổi.

Dự báo trả lời **khả năng xảy ra** nếu các điều kiện đã nêu giữ đúng. Nó không tự trả lời nên thay đổi sản phẩm hay ngân sách như thế nào.

## 6. Phân tích hỗ trợ quyết định: nên làm gì?

Giả sử nhóm sản phẩm cân nhắc cải thiện quy trình đặt chỗ cho khách từ kênh Paid. Một **mục tiêu thử nghiệm, chưa được chứng minh** là nâng tỷ lệ chuyển đổi Paid từ 2,0% lên 2,5%.

Với kịch bản 15.000 phiên và 60% thuộc Paid:

\[
\Delta C = 15\,000\times0{,}60\times(0{,}025-0{,}020)
= \mathbf{45\text{ phiên chuyển đổi tăng thêm}}.
\]

Nếu mỗi phiên chuyển đổi tương ứng một đơn hoàn tất, giả sử **lợi nhuận đóng góp** là 120.000 đồng/đơn và **chi phí thay đổi** là 4.000.000 đồng/tháng, giá trị ròng minh họa:

\[
45\times120\,000-4\,000\,000=\mathbf{1\,400\,000\text{ đồng/tháng}}.
\]

Đây chỉ là **phép tính what-if**: mục tiêu tăng 0,5 điểm phần trăm và các khoản tiền đều là giả định. Không được trình bày 1,4 triệu đồng là lợi ích thực tế hay tác động nhân quả đã đo được.

Để chuyển thành quyết định có căn cứ:

1. **Đặt mục tiêu:** tối đa hóa lợi nhuận đóng góp tăng thêm, không chỉ tỷ lệ chuyển đổi; tính cả chi phí thu hút, hủy/hoàn, chi phí hỗ trợ.
2. **Xác định lựa chọn:** giữ nguyên, tối ưu trang đặt chỗ, điều chỉnh phân phối kênh hoặc thử ưu đãi; nêu chi phí, nguồn lực và rủi ro của mỗi phương án.
3. **Ước lượng phản thực:** cần biết kết quả **nếu triển khai so với nếu không triển khai**. Dự báo thông thường không thay thế ước lượng tác động.
4. **Thử nghiệm khi khả thi:** phân nhóm A/B ngẫu nhiên theo **người dùng** để hạn chế một người thấy nhiều phiên bản; định nghĩa metric chính là tỷ lệ người dùng đủ điều kiện có đặt chỗ trong cửa sổ đo, đặt trước thời gian thử và kích thước mẫu theo hiệu ứng tối thiểu cần phát hiện.
5. **Theo dõi chỉ số bảo vệ:** hủy đơn, phàn nàn, thời gian tải, mức giảm lợi nhuận, trải nghiệm người dùng; quyết định dựa trên hiệu ứng, khoảng tin cậy và khả năng vận hành.
6. **Triển khai và giám sát:** chỉ mở rộng khi có bằng chứng và điều kiện kinh tế phù hợp; tiếp tục đo để nhận diện tác động giảm dần hay tác dụng phụ.

Ví dụ phản trực giác: chỉ cần **loại bớt 2.000 phiên Paid** ở tháng 7, tỷ lệ toàn nền tảng có thể tăng từ 4,0% lên \(\frac{440}{10\,000}=4{,}4\%\), nhưng số phiên chuyển đổi lại giảm từ 480 xuống 440. Vì thế, **nâng một tỷ lệ KPI chưa chắc là một quyết định kinh doanh tốt**.

Ở bài toán quyết định lớn hơn, có thể dùng tối ưu hóa để phân bổ ngân sách theo ràng buộc ngân sách, công suất cung ứng và mức rủi ro. Mô hình tối ưu chỉ đáng tin khi **giả định về hiệu quả của từng hành động** đã được kiểm chứng hoặc được đưa vào phân tích độ nhạy.

## 7. Thực hành bằng Python: từ bảng số liệu đến kịch bản

Đoạn mã dưới đây sử dụng **pandas** và tái tạo đúng phép tính từ bảng minh họa. Có thể thực hiện quy trình tương đương bằng R với dplyr.

~~~python
import pandas as pd

data = pd.DataFrame(
    [
        {"month": "2026-06", "channel": "Organic", "sessions": 6000, "converted": 420},
        {"month": "2026-06", "channel": "Paid",    "sessions": 4000, "converted": 80},
        {"month": "2026-07", "channel": "Organic", "sessions": 4800, "converted": 336},
        {"month": "2026-07", "channel": "Paid",    "sessions": 7200, "converted": 144},
    ]
)

# Mô tả: luôn lấy tổng tử số / tổng mẫu số.
monthly = data.groupby("month", as_index=False)[["sessions", "converted"]].sum()
monthly["conversion_rate"] = monthly["converted"] / monthly["sessions"]
print(monthly.to_string(index=False))

# Chẩn đoán: kiểm tra tỷ lệ trong từng kênh và tỷ trọng phiên.
detail = data.copy()
detail["channel_rate"] = detail["converted"] / detail["sessions"]
detail["channel_share"] = detail["sessions"] / detail.groupby("month")["sessions"].transform("sum")
print(detail[["month", "channel", "channel_rate", "channel_share"]].to_string(index=False))

# Dự báo theo kịch bản: 15.000 phiên, cơ cấu Organic 40%, Paid 60%.
july = detail.loc[detail["month"] == "2026-07"].set_index("channel")
sessions_next = pd.Series({"Organic": 6000, "Paid": 9000})
expected_conversions = (sessions_next * july["channel_rate"]).sum()
print(f"So phien chuyen doi theo kich ban: {expected_conversions:.0f}")

# Hỗ trợ quyết định: tác động giả định nếu Paid tăng từ 2% lên 2,5%.
paid_sessions = sessions_next["Paid"]
incremental = paid_sessions * (0.025 - 0.020)
net_value_vnd = incremental * 120_000 - 4_000_000
print(f"Tang them gia dinh: {incremental:.0f} phien")
print(f"Gia tri rong gia dinh: {net_value_vnd:,.0f} VND")
~~~

Kết quả cần đối chiếu: tháng 6 **5%**, tháng 7 **4%**; tỷ trọng Organic từ **60%** xuống **40%**; kịch bản tháng tới **600** phiên chuyển đổi; phương án giả định tạo thêm **45** phiên chuyển đổi và **1.400.000 đồng** giá trị ròng. Những con số cuối cùng **không** mang ý nghĩa dự báo đã được kiểm định hay lợi ích đã đo bằng A/B.

## 8. Chuyển câu hỏi kinh doanh thành kế hoạch phân tích

Trước khi mở notebook, nên viết một bản đặc tả ngắn:

| Thành phần | Câu hỏi cần chốt | Áp dụng cho ví dụ |
| --- | --- | --- |
| Quyết định cần hỗ trợ | Ai sẽ làm gì dựa trên kết quả? | Có nên thử thay đổi quy trình đặt chỗ của nhóm Paid? |
| Đơn vị phân tích | Một dòng dữ liệu là gì? | Phiên để mô tả; người dùng cho phân bổ A/B |
| KPI và mẫu số | Điều gì được tính là thành công? | Phiên có đặt chỗ / phiên đủ điều kiện; thí nghiệm dùng metric người dùng định trước |
| Chiều phân tích | So sánh những nhóm nào? | Tháng, kênh, thiết bị, khách mới/cũ |
| Dữ liệu và chất lượng | Sự kiện, thời gian, định danh có đáng tin không? | Kiểm tra sự kiện booking, bot, trùng, chậm ghi nhận |
| Phương pháp | Cần mô tả, giả thuyết, dự báo hay ước lượng tác động? | Phân rã cơ cấu → giả thuyết → A/B |
| Tiêu chí hành động | Khi nào thay đổi đáng để triển khai? | Lợi nhuận tăng có ý nghĩa thực tế, không vi phạm guardrail |

Trong thực hành khám phá dữ liệu (EDA), có thể dùng Python hoặc R để kiểm tra phân phối, giá trị thiếu, ngoại lệ và quan hệ giữa biến; đặt kiểm định giả thuyết phù hợp sau khi xác định đơn vị độc lập. Phân khúc giúp nhìn rõ khác biệt nhưng nên hạn chế kiểm tra tùy tiện quá nhiều nhóm rồi chỉ báo cáo kết quả thuận lợi. Khi dự báo, ghi rõ chân trời thời gian và cách đánh giá ngoài mẫu.

Bản giao kết quả cho người ra quyết định nên phân biệt ba tầng: **quan sát đã xác nhận**, **giải thích/ước lượng còn điều kiện**, **đề xuất hành động kèm cách kiểm chứng**. Nêu nguồn dữ liệu, ngày chốt dữ liệu, cỡ mẫu, giả định, độ bất định và trường hợp kết luận có thể sai. Chỉ sử dụng dữ liệu cá nhân cần thiết và tuân thủ chính sách quyền riêng tư của hệ thống.

## 9. Tự kiểm tra

**Câu 1.** “Tỷ lệ chuyển đổi tháng trước của từng kênh là bao nhiêu?” thuộc dạng nào? Còn “Tháng tới sẽ có bao nhiêu đơn nếu lượng phiên tăng?” thuộc dạng nào?

**Câu 2.** Trong ví dụ, nếu cả Organic và Paid giữ nguyên tỷ lệ chuyển đổi, vì sao tỷ lệ chung vẫn giảm? Có thể khẳng định rằng Paid *gây ra* toàn bộ vấn đề không?

**Câu 3.** Với 15.000 phiên, Organic chiếm 40%, Paid chiếm 60%; nếu Paid tăng từ 2% lên 2,5% và Organic giữ 7%, số phiên chuyển đổi kỳ vọng thay đổi bao nhiêu? Có đủ bằng chứng để triển khai ngay không?

**Gợi ý tự đối chiếu:** Câu 1: mô tả; dự báo. Câu 2: tỷ trọng Paid cao hơn kéo trung bình có trọng số xuống; chưa đủ bằng chứng nhân quả. Câu 3: tăng 45 phiên, tổng từ 600 lên 645 nếu các giả định đúng; cần ước lượng tác động bằng thí nghiệm hoặc thiết kế phù hợp và so sánh lợi ích với chi phí, rủi ro.

## Ghi nhớ

- **Mô tả** xác nhận hiện trạng và biến động; đảm bảo định nghĩa KPI và dữ liệu đúng trước.
- **Chẩn đoán** tìm cách giải thích biến động; phải tách **phân rã/tương quan** khỏi **bằng chứng nhân quả**.
- **Dự báo** ước lượng tương lai **có điều kiện**, cần đánh giá ngoài mẫu và thể hiện sự bất định.
- **Hỗ trợ quyết định** chọn hành động theo tác động kỳ vọng, chi phí, ràng buộc và cách kiểm chứng.

Một bài phân tích tốt kết thúc bằng **một quyết định có thể kiểm tra được**: ai hành động, dựa trên bằng chứng nào, chấp nhận rủi ro gì và đo hiệu quả ra sao.
