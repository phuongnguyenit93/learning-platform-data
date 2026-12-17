# Chọn lộ trình báo cáo với SQL và bảng tính hoặc phân tích sâu bằng Python hay R

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt nhu cầu **mô tả và theo dõi chỉ số** với nhu cầu **kiểm định, giải thích, phân khúc hoặc dự báo**.
2. Chọn lộ trình phù hợp giữa **SQL + bảng tính**, **SQL + Python** và **SQL + R**, dựa trên câu hỏi kinh doanh, dữ liệu, rủi ro và cách sử dụng kết quả.
3. Xây dựng kế hoạch phân tích gồm chỉ số, nguồn dữ liệu, phương pháp, kiểm tra chất lượng, sản phẩm bàn giao và tiêu chí ra quyết định.
4. Biết khi nào cần chuyển từ báo cáo trực quan sang phân tích thống kê, đồng thời tránh suy luận nhân quả từ dữ liệu quan sát.

## 1. Bắt đầu từ quyết định kinh doanh, không bắt đầu từ công cụ

Trong **DATA_ANALYTICS**, nhiệm vụ của người phân tích là **chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu**. SQL, bảng tính, Python và R đều là phương tiện. Công cụ phù hợp là công cụ giúp đưa ra câu trả lời đủ chính xác, có thể kiểm chứng và kịp thời cho quyết định cần làm.

Ví dụ, một nền tảng cho thuê muốn biết:

- **“Mỗi tuần có bao nhiêu lượt đặt chỗ hoàn tất?”** → cần tổng hợp chỉ số đã định nghĩa rõ, thường bắt đầu bằng SQL và trình bày bằng bảng tính hoặc công cụ BI.
- **“Tỷ lệ hủy tăng ở khu vực nào, kênh nào?”** → cần phân rã, so sánh các nhóm và kiểm tra chất lượng dữ liệu; SQL có thể xử lý phần lớn bước đầu, Python/R hữu ích khi cần phân tích sâu hơn.
- **“Thay đổi giao diện có làm tăng tỷ lệ đặt chỗ không?”** → cần thiết kế và phân tích thử nghiệm, ước lượng độ bất định, thường dùng Python hoặc R sau bước trích xuất dữ liệu bằng SQL.
- **“Tháng tới nhu cầu đặt chỗ có thể là bao nhiêu?”** → cần dự báo, đánh giá sai số trên dữ liệu chưa dùng để huấn luyện và nêu giả định; Python hoặc R thường phù hợp.

Một câu hỏi có thể đi qua **nhiều công cụ liên tiếp**. SQL không chỉ dành cho phân tích đơn giản, và Python/R cũng có thể tạo báo cáo định kỳ. Sự khác biệt nằm ở **phương pháp và mức độ kiểm chứng cần thiết**, không phải thứ bậc của ngôn ngữ.

## 2. Bảng chọn lộ trình

| Tình huống | Lộ trình khởi đầu | Vì sao phù hợp | Khi cần mở rộng |
| --- | --- | --- | --- |
| Tổng hợp KPI theo ngày/tuần, đối chiếu mục tiêu, bảng điều hành | **SQL → bảng tính/BI** | SQL lọc, nối bảng, tính chỉ số trên nguồn dữ liệu tập trung; bảng tính thuận tiện cho biểu đồ và trao đổi | Tự động hóa lịch chạy, kiểm thử định nghĩa KPI, đưa lên dashboard nếu báo cáo lặp lại |
| Truy tìm biến động theo sản phẩm, kênh, khu vực, nhóm khách | **SQL → bảng tính**, hoặc **SQL → Python/R** | Trước hết cần xác định biến động nằm ở đâu; sau đó mới quyết định có cần mô hình hay kiểm định | Dùng Python/R khi có nhiều phân nhóm, cần mô hình hóa yếu tố liên quan hoặc quy trình tái lập |
| Kiểm định giả thuyết, A/B test, ước lượng khoảng tin cậy | **SQL → Python/R** | Cần xác định đơn vị quan sát, thiết kế kiểm định, độ lớn hiệu ứng và độ bất định | Bổ sung kiểm tra phân bổ, phân tích độ nhạy và các chỉ số an toàn |
| Phân khúc khách hàng theo hành vi, phát hiện nhóm tiềm năng | **SQL → Python/R → báo cáo** | Cần chuẩn hóa đặc trưng, thử phương pháp phân nhóm, đánh giá độ ổn định và khả năng sử dụng | Triển khai quy tắc phân khúc có giám sát chất lượng |
| Dự báo nhu cầu, giá trị hoặc tỷ lệ theo thời gian | **SQL → Python/R → báo cáo** | Cần chia dữ liệu theo thời gian, so sánh với mô hình cơ sở, kiểm tra sai số | Theo dõi sai số sau triển khai và cập nhật mô hình khi hành vi thay đổi |

**Bốn câu hỏi chốt trước khi chọn công cụ:**

1. **Quyết định nào sẽ thay đổi?** Ví dụ: phân bổ ngân sách tiếp thị, sửa quy trình đặt chỗ hay giữ nguyên giao diện.
2. **Cần mô tả điều đã xảy ra, giải thích mối liên hệ, kiểm định tác động hay dự báo?** Mỗi loại câu hỏi đòi hỏi bằng chứng khác nhau.
3. **Dữ liệu ở đâu và mức độ tin cậy ra sao?** Dữ liệu giao dịch trong kho dữ liệu khác với tệp xuất thủ công; đơn vị dữ liệu theo *booking* khác theo *người dùng*.
4. **Kết quả được dùng một lần hay lặp lại?** Phân tích một lần có thể cần ít hạ tầng; báo cáo tuần phải ổn định, có người chịu trách nhiệm và khả năng chạy lại.

> Quy tắc thực dụng: dùng **SQL để tạo tập dữ liệu và chỉ số có định nghĩa nhất quán**; dùng **bảng tính để kiểm tra, diễn giải và chia sẻ những bảng tổng hợp vừa sức**; dùng **Python/R khi cần xử lý tái lập, thống kê, mô hình hóa hoặc dự báo**. Đây là điểm khởi đầu, không phải giới hạn cứng.

## 3. Định nghĩa bài toán trước khi mở SQL hoặc notebook

Giả sử nhóm vận hành đặt câu hỏi: **“Tỷ lệ hủy đặt chỗ tháng 10 tăng hay giảm, và tăng ở đâu?”** Nếu chưa định nghĩa phép đo, hai người có thể cho hai kết quả đúng theo hai cách tính khác nhau.

Một bản mô tả phân tích tối thiểu cần có:

| Thành phần | Ví dụ xác định rõ |
| --- | --- |
| Mục tiêu quyết định | Xem có cần ưu tiên cải thiện quy trình tại các kênh có tỷ lệ hủy cao không |
| Đơn vị quan sát | Một `booking_id` duy nhất, không phải từng sự kiện cập nhật trạng thái |
| Khoảng thời gian | Các booking **được tạo** từ 01/10 đến hết 31/10/2026, theo múi giờ nghiệp vụ đã thống nhất |
| Tử số | Số booking hiện có trạng thái `cancelled` |
| Mẫu số | Số booking đã có kết cục `completed` **hoặc** `cancelled` |
| Chỉ số | `cancellation_rate = cancelled / (completed + cancelled)`; tỷ lệ 0–1 hoặc biểu diễn phần trăm |
| Phân nhóm | Tuần tạo booking, kênh đặt chỗ, khu vực |
| Điều kiện so sánh | Các nhóm phải có cửa sổ theo dõi tương đương; tách các booking vẫn `pending` |
| Sản phẩm bàn giao | Bảng xu hướng, giải thích nguyên nhân khả dĩ, đề xuất kiểm tra tiếp |

Định nghĩa trên đo **tỷ lệ hủy trong những booking đã có kết cục**, không phải tỷ lệ hủy trên *mọi booking được tạo*. Nếu nghiệp vụ muốn chỉ số thứ hai, phải đổi mẫu số và diễn giải lại. Booking tạo cuối tháng cũng có thể chưa kịp hoàn tất hoặc hủy, gây sai lệch khi so với booking cũ. Cần quy định **ngày chốt dữ liệu** và thời gian đủ chín của mỗi nhóm (ví dụ, chỉ so sánh các lứa booking đã qua 30 ngày), tùy chu kỳ thực tế.

Trước khi phân tích, cần kiểm tra ít nhất: `booking_id` có trùng không, trạng thái có hợp lệ không, số tiền có thiếu hoặc âm bất thường không, timestamp và múi giờ có thống nhất không, dữ liệu có cập nhật muộn không. Không nên dùng thông tin định danh cá nhân nếu câu hỏi chỉ cần số tổng hợp.

## 4. Lộ trình A: SQL và bảng tính để báo cáo, theo dõi KPI

### 4.1. SQL tạo bảng kết quả nhất quán

Giả sử bảng `bookings` lưu **mỗi booking đúng một dòng** với các cột `booking_id`, `booked_at`, `status`, `booking_value_vnd`. `booked_at` đã được chuẩn hóa về cùng múi giờ nghiệp vụ và `status` là trạng thái tại ngày chốt dữ liệu. Ví dụ sau dùng **PostgreSQL**; cú pháp thời gian và `FILTER` cần điều chỉnh ở hệ quản trị khác.

```sql
WITH weekly AS (
    SELECT
        DATE_TRUNC('week', booked_at)::date AS week_start,
        COUNT(*) FILTER (WHERE status = 'completed') AS completed,
        COUNT(*) FILTER (WHERE status = 'cancelled') AS cancelled,
        COALESCE(
            SUM(CASE
                    WHEN status = 'completed' THEN booking_value_vnd
                    ELSE 0
                END),
            0
        ) AS completed_gmv_vnd
    FROM bookings
    WHERE booked_at >= TIMESTAMP '2026-10-01 00:00:00'
      AND booked_at <  TIMESTAMP '2026-11-01 00:00:00'
    GROUP BY 1
)
SELECT
    week_start,
    completed,
    cancelled,
    ROUND(
        cancelled::numeric / NULLIF(completed + cancelled, 0),
        4
    ) AS cancellation_rate,
    completed_gmv_vnd
FROM weekly
ORDER BY week_start;
```

**Cách đọc kết quả:** `cancellation_rate = 0.1250` nghĩa là **12,50%** trong những booking đã có kết cục. `NULLIF` ngăn chia cho 0; tuần chưa có booking có kết cục sẽ cho tỷ lệ `NULL`, **không được tự đổi thành 0%**. `completed_gmv_vnd` là tổng giá trị đặt chỗ hoàn tất theo giả định ví dụ, **không mặc nhiên là doanh thu thuần** vì chưa trừ hoàn tiền, phí, hoa hồng hoặc các điều chỉnh kế toán.

Lưu ý rằng `DATE_TRUNC('week', ...)` theo PostgreSQL lấy đầu tuần là thứ Hai. Vì lọc trong tháng 10, tuần đầu/cuối ở đây có thể là **tuần không đủ bảy ngày**; không nên so sánh trực tiếp với tuần đủ ngày rồi kết luận tăng/giảm nếu chưa chuẩn hóa khoảng thời gian. Với một bảng ghi nhiều dòng lịch sử cho một booking, cần chọn bản ghi trạng thái hợp lệ tại ngày chốt trước khi dùng truy vấn trên.

### 4.2. Bảng tính phục vụ việc gì?

Xuất **bảng đã tổng hợp** từ SQL sang Excel hoặc Google Sheets để:

- Kiểm tra lại số tổng, tạo biểu đồ đường theo tuần, đánh dấu tuần lệch khỏi mục tiêu.
- Lập pivot theo kênh/khu vực từ một bảng SQL đã nhóm theo các chiều này.
- Ghi chú nguyên nhân có thể kiểm tra: chiến dịch, ngày lễ, thay đổi luồng đặt chỗ, sự cố thanh toán.
- Chia sẻ bản báo cáo ngắn với người quyết định, có đường dẫn đến truy vấn và ngày làm mới.

**Không lấy trung bình đơn giản của các tỷ lệ nhóm** nếu số booking khác nhau. Ví dụ minh họa:

| Tuần | Hoàn tất | Hủy | Tỷ lệ hủy |
| --- | ---: | ---: | ---: |
| A | 90 | 10 | 10% |
| B | 30 | 20 | 40% |
| **Gộp** | **120** | **30** | **20%** |

Tỷ lệ gộp đúng là `30 / (120 + 30) = 20%`, trong khi trung bình `10%` và `40%` là `25%` và không đại diện cho toàn bộ booking. Khi làm bảng tổng hợp hoặc pivot, hãy **cộng tử số, cộng mẫu số rồi chia**.

Nếu số lượng dòng lớn, có dữ liệu nhạy cảm, nhiều phép nối hoặc cần cập nhật thường xuyên, hãy để phép tính tại kho dữ liệu và chỉ đưa **đầu ra phù hợp** sang bảng tính. Công thức thủ công và việc sao chép qua nhiều tệp làm tăng nguy cơ sai phiên bản.

### 4.3. Tiêu chuẩn hoàn thành một báo cáo mô tả

Báo cáo cần trả lời được: số liệu đo *cái gì*, trong *kỳ nào*, từ *nguồn nào*, mới đến *thời điểm nào*, so với *mốc nào* và có *giới hạn gì*. Biểu đồ cho thấy mối liên hệ hoặc biến động; riêng nó chưa chứng minh nguyên nhân.

## 5. Lộ trình B: Python hoặc R để kiểm định và phân tích sâu

Khi câu hỏi chuyển từ **“chỉ số thay đổi bao nhiêu?”** sang **“can thiệp có tạo ra thay đổi đáng tin cậy không?”**, phân tích cần thêm thiết kế, phương pháp thống kê và độ bất định.

### 5.1. Ví dụ: A/B test trên tỷ lệ đặt chỗ

Giả sử người dùng được phân ngẫu nhiên vào hai phiên bản trang đặt chỗ. Sau khi xác nhận mỗi người chỉ thuộc một nhóm và có cùng cửa sổ theo dõi, dữ liệu **giả lập để luyện tập** là:

| Nhóm | Người dùng được phân nhóm | Người dùng đặt chỗ thành công | Tỷ lệ chuyển đổi |
| --- | ---: | ---: | ---: |
| A — hiện tại | 1.000 | 80 | 8% |
| B — thay đổi | 1.000 | 100 | 10% |

**Chênh lệch quan sát:** nhóm B cao hơn A **2 điểm phần trăm** (10% − 8%). Đây không phải là tăng 2% tương đối; mức tăng tương đối so với A là `(10% − 8%) / 8% = 25%`.

Câu hỏi thống kê là liệu chênh lệch quan sát có phù hợp với biến động ngẫu nhiên khi hai nhóm thực sự có tỷ lệ bằng nhau hay không. Đặt:

- `H0`: xác suất chuyển đổi của A và B bằng nhau.
- `H1`: hai xác suất chuyển đổi khác nhau (kiểm định hai phía).
- Mức ý nghĩa tham khảo: `α = 0,05`, được chọn trước khi xem kết quả.

**Python** có thể tính kiểm định z cho hai tỷ lệ và khoảng tin cậy xấp xỉ cho `p_B − p_A`:

```python
from math import sqrt
from scipy.stats import norm

n_a, converted_a = 1000, 80
n_b, converted_b = 1000, 100

p_a = converted_a / n_a
p_b = converted_b / n_b
effect = p_b - p_a

# Độ lệch chuẩn dưới H0: hai tỷ lệ bằng nhau.
p_pool = (converted_a + converted_b) / (n_a + n_b)
se_null = sqrt(p_pool * (1 - p_pool) * (1 / n_a + 1 / n_b))
z = effect / se_null
p_value = 2 * norm.sf(abs(z))

# Khoảng tin cậy Wald xấp xỉ cho chênh lệch tuyệt đối.
se_effect = sqrt(p_a * (1 - p_a) / n_a + p_b * (1 - p_b) / n_b)
margin = norm.ppf(0.975) * se_effect
ci_low, ci_high = effect - margin, effect + margin

print(f"Chênh lệch: {effect * 100:.2f} điểm phần trăm")
print(f"p-value: {p_value:.3f}")
print(f"Khoảng tin cậy 95%: [{ci_low * 100:.2f}; {ci_high * 100:.2f}] điểm phần trăm")
```

Kết quả xấp xỉ: **+2,00 điểm phần trăm**, `p-value ≈ 0,118`, khoảng tin cậy 95% cho `p_B − p_A` khoảng **[−0,51; +4,51] điểm phần trăm**. Theo ngưỡng 0,05, chưa đủ bằng chứng để bác bỏ `H0`. Điều đó **không chứng minh A và B bằng nhau**; kết quả vẫn tương thích với nhiều mức tác động, kể cả một mức giảm nhỏ hoặc tăng đáng kể.

Người quen **R** có thể phân tích đúng ví dụ này mà không cần đổi mục tiêu hoặc ý nghĩa phép đo:

```r
n_a <- 1000; converted_a <- 80
n_b <- 1000; converted_b <- 100
p_a <- converted_a / n_a
p_b <- converted_b / n_b
effect <- p_b - p_a

p_pool <- (converted_a + converted_b) / (n_a + n_b)
se_null <- sqrt(p_pool * (1 - p_pool) * (1 / n_a + 1 / n_b))
z <- effect / se_null
p_value <- 2 * pnorm(-abs(z))

se_effect <- sqrt(p_a * (1 - p_a) / n_a + p_b * (1 - p_b) / n_b)
margin <- qnorm(0.975) * se_effect
ci <- c(effect - margin, effect + margin)

cat(sprintf("Chênh lệch: %.2f điểm phần trăm\n", effect * 100))
cat(sprintf("p-value: %.3f\n", p_value))
cat(sprintf("Khoảng tin cậy 95%%: [%.2f; %.2f] điểm phần trăm\n",
            ci[1] * 100, ci[2] * 100))
```

Các đoạn mã dùng kiểm định xấp xỉ với các giả định: đơn vị người dùng độc lập giữa hai nhóm, phân nhóm ngẫu nhiên hợp lệ, số lượt thành công không quá tổng số người và mỗi người chỉ được tính một lần. Khoảng tin cậy Wald mang tính giảng giải; với mẫu nhỏ hoặc tỷ lệ cực thấp, nên cân nhắc phương pháp khoảng tin cậy khác. Trong thực tế, trước khi chạy kiểm định cần kiểm tra tỷ lệ phân bổ nhóm, sự kiện chuyển đổi trùng, cửa sổ quan sát, thời điểm dừng thử nghiệm và những chỉ số an toàn đã đặt trước.

**Hành động hợp lý:** không tuyên bố B thắng chỉ vì tỷ lệ quan sát cao hơn. Báo cáo độ lớn hiệu ứng cùng khoảng tin cậy, tác động kinh doanh kỳ vọng, mức rủi ro chấp nhận được và đề xuất thử nghiệm tiếp hoặc thu thập thêm bằng chứng theo một thiết kế đã thống nhất.

### 5.2. Khi nào phân khúc và mô hình hóa hữu ích?

Ngoài thử nghiệm, Python/R hữu ích khi cần:

- **Khám phá dữ liệu (EDA):** phân phối thời gian đến lúc hủy, ngoại lệ giá trị booking, mối liên hệ giữa kênh và tỷ lệ hủy; cần nhìn cả số lượng lẫn tỷ lệ.
- **Kiểm định giả thuyết quan sát:** so sánh các nhóm khách hoặc thời kỳ, kèm yếu tố gây nhiễu, sai lệch chọn mẫu và giới hạn suy luận nhân quả.
- **Phân khúc:** xây đặc trưng từ tần suất, giá trị và thời gian tương tác; chuẩn hóa khi cần, đánh giá độ ổn định và tính khả dụng của nhóm.
- **Dự báo:** chọn chân trời dự báo, so sánh mô hình với cách dự báo cơ sở như “giữ nguyên giá trị tuần trước”, đánh giá trên các khoảng thời gian nằm sau dữ liệu huấn luyện.

Chẳng hạn, nếu muốn dự báo số booking tuần tới, chia tập huấn luyện và kiểm tra **theo thứ tự thời gian**; không xáo trộn ngẫu nhiên các tuần rồi để thông tin tương lai lọt vào huấn luyện. Báo cáo sai số MAE hoặc chỉ số thích hợp, kèm khoảng dự báo và giả định về mùa vụ, khuyến mãi, thay đổi sản phẩm. Một mô hình phức tạp chỉ có ý nghĩa khi cải thiện được kết quả trên dữ liệu chưa thấy và hỗ trợ một quyết định thực tế.

### 5.3. Chọn Python hay R

| Tiêu chí | Python thường tiện | R thường tiện |
| --- | --- | --- |
| Hệ sinh thái phổ biến | `pandas`, `scipy`, `statsmodels`, `scikit-learn` cho xử lý dữ liệu, thống kê và học máy | `dplyr`, `ggplot2`, các gói mô hình thống kê và chuỗi thời gian |
| Tích hợp vận hành | Dễ dùng chung mã với nhiều luồng dữ liệu và hệ thống ứng dụng viết bằng Python | Tốt cho phân tích thống kê chuyên sâu và trình bày nghiên cứu |
| Tài liệu tái lập | Notebook, script, báo cáo tạo bằng công cụ phù hợp | Script, Quarto/R Markdown và báo cáo động |
| Yếu tố quyết định | Kỹ năng đội ngũ, thư viện cần dùng, hạ tầng hiện có, khả năng chạy lại | Kỹ năng đội ngũ, thư viện cần dùng, hạ tầng hiện có, khả năng chạy lại |

Không cần viết cả hai phiên bản trong dự án thật nếu một phiên bản đã được kiểm chứng và đội ngũ có thể bảo trì. Quan trọng hơn lựa chọn ngôn ngữ là **định nghĩa chỉ số, tính đúng của phương pháp, kiểm soát phiên bản và khả năng tái lập**.

## 6. Quy trình chung để chuyển câu hỏi thành kế hoạch phân tích

Một cách làm có thể áp dụng cho cả hai lộ trình:

1. **Diễn đạt quyết định:** “Nếu tỷ lệ hủy ở kênh X cao hơn ngưỡng đã thống nhất, nhóm vận hành sẽ kiểm tra bước thanh toán của kênh X”. Xác định người sử dụng và hạn quyết định.
2. **Đặt câu hỏi đo lường:** chỉ số chính, tử số, mẫu số, đơn vị quan sát, khung thời gian, nhóm so sánh và ngưỡng quan trọng về mặt kinh doanh.
3. **Khảo sát dữ liệu:** nguồn bảng, khóa nối, độ trễ cập nhật, trùng lặp, thiếu dữ liệu, quyền truy cập; ghi lại các giả định chưa kiểm chứng.
4. **Chọn phương pháp vừa đủ:** tổng hợp và biểu đồ cho báo cáo; kiểm định và khoảng tin cậy cho giả thuyết; đánh giá ngoài mẫu cho dự báo; đánh giá độ ổn định và ý nghĩa sử dụng cho phân khúc.
5. **Kiểm tra và phản biện:** đối chiếu số tổng với nguồn, kiểm tra trường hợp biên, xem số mẫu mỗi nhóm, phân tích độ nhạy với thay đổi định nghĩa, xét những cách giải thích khác.
6. **Truyền đạt và theo dõi:** trình bày phát hiện, mức độ chắc chắn, giới hạn, khuyến nghị có điều kiện, người phụ trách và chỉ số theo dõi sau quyết định.

Ví dụ một **kế hoạch phân tích ngắn** cho câu hỏi “vì sao tỷ lệ hủy tăng?” có thể ghi:

| Hạng mục | Nội dung dự kiến |
| --- | --- |
| Đầu ra | Biểu đồ tỷ lệ hủy theo tuần; bảng đóng góp theo kênh và khu vực; 3 giả thuyết ưu tiên kiểm tra |
| Trích xuất | SQL lấy số hủy và số booking có kết cục theo nhóm, cùng mẫu dữ liệu kiểm tra |
| Báo cáo ban đầu | Bảng tính hoặc dashboard; dùng tỷ lệ có trọng số và hiển thị quy mô mẫu |
| Phân tích mở rộng | Python/R để kiểm tra mức độ liên hệ sau khi xem xét thời gian, kênh, loại chỗ ở, khi dữ liệu đủ điều kiện |
| Quyết định | Ưu tiên điều tra điểm nghẽn hoặc thiết kế thử nghiệm can thiệp; chưa kết luận nguyên nhân chỉ từ tương quan |
| Ràng buộc | Khác biệt thời gian hoàn tất booking, dữ liệu cập nhật muộn, thay đổi cơ cấu khách giữa các tuần |

Lộ trình kết hợp thường là: **SQL → dữ liệu phân tích có kiểm soát → bảng tính/BI để xem xu hướng → Python/R khi có câu hỏi sâu → báo cáo quyết định**. Mỗi bước nên ghi định nghĩa biến, mã truy vấn hoặc notebook, thời điểm trích xuất và phiên bản dữ liệu để đồng nghiệp chạy lại được.

## 7. Những lỗi thường gặp khi chọn công cụ và diễn giải kết quả

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Vội dùng mô hình phức tạp trước khi xác định KPI | Tối ưu một con số không phục vụ quyết định | Viết mục tiêu và định nghĩa chỉ số trước |
| Xuất dữ liệu thô quá lớn sang bảng tính | Tính chậm, dễ lỗi, khó kiểm soát quyền truy cập | Tổng hợp/kiểm tra bằng SQL; xuất đúng độ chi tiết cần dùng |
| Cộng hoặc lấy trung bình tỷ lệ nhóm sai cách | Đánh giá sai xu hướng toàn hệ thống | Cộng tử số và mẫu số rồi tính lại tỷ lệ |
| So sánh tuần hoặc nhóm có độ trễ hoàn tất khác nhau | Nhầm chênh lệch thời gian quan sát thành hiệu quả | Cố định ngày chốt và cửa sổ theo dõi tương đương |
| Diễn giải tương quan là nguyên nhân | Đề xuất can thiệp thiếu căn cứ | Kiểm tra yếu tố gây nhiễu; ưu tiên thử nghiệm có thiết kế khi cần kết luận nhân quả |
| Chỉ nhìn `p-value` mà bỏ qua hiệu ứng và khoảng tin cậy | Quyết định sai về ý nghĩa kinh doanh hoặc mức bất định | Báo cáo chênh lệch, khoảng tin cậy, rủi ro và chỉ số an toàn |
| Huấn luyện và kiểm tra dự báo trên các tuần bị trộn lẫn | Sai số đánh giá quá lạc quan do rò rỉ tương lai | Chia dữ liệu theo thời gian, so với mô hình cơ sở |
| Notebook hoặc bảng tính phụ thuộc thao tác thủ công không ghi lại | Người khác khó tái hiện và kiểm toán | Lưu SQL/script, phiên bản dữ liệu, tham số và hướng dẫn chạy |

## 8. Tự luyện tập và đối chiếu

**Bài 1.** Trưởng bộ phận cần nhận mỗi sáng bảng số booking hoàn tất theo kênh trong ngày trước đó, kèm biểu đồ so với bảy ngày gần nhất. Chọn lộ trình nào? Hãy nêu chỉ số, nguồn và điều kiện vận hành tối thiểu.

**Bài 2.** Một chiến dịch ghi nhận tỷ lệ chuyển đổi nhóm B là 10% và nhóm A là 8% trên 1.000 người mỗi nhóm. Kết luận “B chắc chắn tốt hơn A” có hợp lệ không? Cần trình bày thêm đại lượng nào?

**Bài 3.** Nhóm kinh doanh muốn ước lượng nhu cầu thuê trong sáu tuần tới để phân bổ nhân sự. Chọn công cụ/phương pháp, cách tách tập dữ liệu và cách kiểm tra dự báo trước khi dùng.

**Gợi ý tự đối chiếu:**

- **Bài 1:** SQL tính booking hoàn tất từ nguồn tin cậy, bảng tính/BI hiển thị theo kênh và xu hướng; phải thống nhất múi giờ, độ trễ dữ liệu, định nghĩa `completed`, lịch làm mới và kiểm tra tổng.
- **Bài 2:** Chưa hợp lệ. Chênh lệch quan sát là +2 điểm phần trăm; với giả định và phép kiểm định ví dụ ở mục 5, `p ≈ 0,118`, khoảng tin cậy 95% xấp xỉ [−0,51; +4,51] điểm phần trăm. Cần xem cả thiết kế thử nghiệm, độ lớn tác động, khoảng tin cậy và ngưỡng có ý nghĩa kinh doanh.
- **Bài 3:** SQL xây dữ liệu lịch sử theo tuần; Python/R xây dự báo và đo sai số qua các giai đoạn kiểm tra nằm **sau** giai đoạn huấn luyện, đối chiếu với mô hình cơ sở. Trình bày cả sai số, khoảng dự báo, các biến động mùa vụ và giới hạn của dữ liệu.

## Kết luận

Lộ trình tốt bắt đầu từ **quyết định cần hỗ trợ và bằng chứng cần có**. SQL và bảng tính thường đáp ứng nhanh nhu cầu theo dõi, đối chiếu và giải thích chỉ số; Python hoặc R bổ sung công cụ để khám phá sâu, kiểm định giả thuyết, phân khúc và dự báo. Dù chọn cách nào, một phân tích chỉ có giá trị khi **chỉ số được định nghĩa rõ, dữ liệu được kiểm tra, kết luận tương xứng với bằng chứng và người dùng biết hành động tiếp theo**.
