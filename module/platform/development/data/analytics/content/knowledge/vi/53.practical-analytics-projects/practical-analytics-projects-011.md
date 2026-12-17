# Phân khúc khách hàng bằng quy tắc và thuật toán phân cụm

Không phải khách hàng nào cũng có cùng nhu cầu, tần suất mua hoặc mức độ gắn bó. Nếu gửi cùng một thông điệp, ưu đãi và nhịp chăm sóc cho tất cả, doanh nghiệp có thể tốn chi phí cho người vốn đã mua thường xuyên, bỏ lỡ khách hàng có dấu hiệu rời bỏ hoặc làm phiền người không còn quan tâm.

Phân khúc khách hàng giúp gom những khách hàng có hành vi tương tự để thiết kế cách chăm sóc và đo lường phù hợp. Có thể bắt đầu bằng các quy tắc nghiệp vụ dễ giải thích, chẳng hạn nhóm mua thường xuyên, nhóm mới mua lần đầu hoặc nhóm lâu chưa quay lại. Khi dữ liệu có nhiều chiều và pattern khó mô tả bằng vài ngưỡng, thuật toán phân cụm có thể giúp khám phá cấu trúc tự nhiên hơn.

Bài thực hành này xây dựng hai cách phân khúc từ dữ liệu RFM (Recency, Frequency, Monetary), so sánh ưu/nhược điểm, kiểm tra chất lượng nhóm và chuyển kết quả thành hành động có thể đo lường. Quy tắc và thuật toán đều cần được kiểm tra theo mục tiêu kinh doanh, tính ổn định, khả năng hành động và rủi ro sử dụng dữ liệu.

Bài **“Phân khúc khách hàng bằng quy tắc và thuật toán phân cụm”** thuộc chương **Dự án thực hành**, module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Tên khách hàng, dữ liệu RFM, ngưỡng, phân khúc và kết quả trong bài đều là dữ liệu tổng hợp giả định để học tập.** Đơn vị tiền tệ minh họa là VND; không đại diện cho khách hàng hoặc doanh nghiệp thật. Mã Python và SQL là ví dụ hướng dẫn, chưa được thực thi trong lượt soạn bài. Phân khúc mô tả hành vi trong một khoảng thời gian, không phải nhãn cố định về con người và không tự chứng minh nguyên nhân mua hàng.

## 1. Mục tiêu dự án

Sau khi hoàn thành, người học có thể:

1. Chuyển câu hỏi kinh doanh thành mục tiêu phân khúc và quyết định cần hỗ trợ.
2. Xác định đơn vị phân tích, cửa sổ quan sát, thời điểm chốt dữ liệu và metric contract.
3. Tính RFM ở grain khách hàng, tránh đếm dòng giao dịch thay cho đơn hàng.
4. Xây dựng phân khúc theo quy tắc với ngưỡng, thứ tự ưu tiên và điều kiện rõ ràng.
5. Sử dụng K-means để khám phá nhóm khách hàng theo đặc trưng hành vi.
6. Chuẩn hóa và biến đổi feature trước khi phân cụm.
7. Chọn số cụm bằng nhiều tiêu chí thay vì chỉ nhìn một điểm số.
8. Diễn giải cluster dựa trên profile, không gán ý nghĩa cho cluster ID.
9. So sánh phân khúc quy tắc và phân khúc thuật toán theo khả năng giải thích, ổn định và hành động.
10. Đánh giá nhóm bằng chỉ số kỹ thuật và chỉ số kinh doanh.
11. Kiểm tra độ ổn định theo thời gian, độ phủ và sự dịch chuyển giữa các nhóm.
12. Thiết kế hành động phù hợp, có KPI và thử nghiệm đo incremental impact.
13. Nhận diện leakage, bias, proxy nhạy cảm và rủi ro quyền riêng tư.
14. Bàn giao quy trình phân khúc có thể tái lập và vận hành định kỳ.

## 2. Câu hỏi kinh doanh và phạm vi dự án

Giả sử nhóm CRM muốn trả lời:

> Có thể chia khách hàng thành những nhóm hành vi nào để ưu tiên giữ chân, kích hoạt mua lần hai và tái tương tác? Nhóm nào cần thông điệp hoặc nhịp chăm sóc khác nhau, và làm sao biết hành động đó tạo thêm giá trị?

Phân khúc chỉ có ích khi gắn với quyết định cụ thể. Trước khi chọn thuật toán, cần thống nhất:

| Thành phần | Quyết định trong bài tập |
| --- | --- |
| Đơn vị phân tích | Một khách hàng |
| Thời điểm chốt | 30/11/2026, theo ngày địa phương Việt Nam |
| Cửa sổ RFM | 365 ngày, từ 01/12/2025 đến hết 30/11/2026 |
| Recency | Số ngày từ lần mua hoàn tất gần nhất đến ngày chốt |
| Frequency | Số đơn hàng hoàn tất duy nhất trong cửa sổ |
| Monetary | Doanh thu thuần của các đơn hàng trong cửa sổ |
| Tenure | Số ngày từ lần mua hoàn tất đầu tiên trong lịch sử đến ngày chốt |
| Nhóm quy tắc | Champions, Loyal, New/recent low-frequency, At-risk, Dormant, Developing |
| Thuật toán minh họa | K-means trên feature RFM đã biến đổi và chuẩn hóa |
| Mục đích | Mô tả hành vi và hỗ trợ ưu tiên chăm sóc |
| Đánh giá tác động | Thử nghiệm hoặc thiết kế phù hợp sau khi xác định nhóm |

### 2.1. Chốt định nghĩa trước khi tính

- Chỉ tính đơn hàng đã hoàn tất theo trạng thái canonical.
- Một order_id chỉ được tính một lần, dù có nhiều dòng sản phẩm.
- Monetary dùng doanh thu thuần theo cùng chính sách giảm giá, hoàn tiền và điều chỉnh.
- Giao dịch bị hủy hoặc chưa hoàn tất không đóng góp Frequency.
- Dùng cùng tiền tệ và chính sách quy đổi giữa khách hàng.
- Khách hàng không có đơn trong cửa sổ không có RFM hợp lệ theo định nghĩa này; cần được xử lý thành nhóm chưa mua/không hoạt động riêng, không tự gán Recency bằng một số tùy ý.
- Dùng dữ liệu có sẵn tại thời điểm chốt, không dùng hành vi tương lai để tạo nhóm trong quá khứ.

Nếu doanh nghiệp có chu kỳ mua dài hơn một năm, cửa sổ 365 ngày có thể không phù hợp. Cửa sổ cần dựa trên chu kỳ mua, lead time, mùa vụ và mục đích quyết định.

## 3. RFM và các đặc trưng bổ sung

RFM là cách tóm tắt hành vi mua hàng bằng ba chiều:

| Feature | Định nghĩa | Cách diễn giải |
| --- | --- | --- |
| **Recency (R)** | Số ngày từ lần mua gần nhất đến ngày chốt | Thấp thường nghĩa là mới mua gần đây |
| **Frequency (F)** | Số đơn hàng duy nhất trong cửa sổ | Cao thường thể hiện mua lặp lại thường xuyên |
| **Monetary (M)** | Tổng doanh thu thuần trong cửa sổ | Cao thể hiện đóng góp doanh thu lớn trong kỳ |

Trong ví dụ, thêm **Tenure** (thời gian từ lần mua đầu tiên) để phân biệt khách hàng mới với khách hàng cũ vừa có một giao dịch gần đây. RFM cơ bản không thể xác định chính xác khách hàng mới nếu không biết lịch sử mua đầu tiên.

Có thể bổ sung các feature khác khi chúng trả lời câu hỏi cụ thể:

- Số ngày hoạt động hoặc số tháng có giao dịch.
- Số danh mục sản phẩm đã mua.
- Tỷ lệ đơn có dùng khuyến mãi.
- Giá trị đơn hàng trung bình.
- Tỷ lệ hủy/hoàn tiền.
- Tỷ lệ mua lại trong các cohort trước.

Không thêm feature chỉ vì dữ liệu đang có sẵn. Mỗi feature phải có định nghĩa, thời điểm có thể quan sát, lý do nghiệp vụ và đánh giá rủi ro. Không dùng outcome xảy ra sau thời điểm phân khúc để dự đoán hoặc phân loại khách hàng ở thời điểm trước đó.

### 3.1. Monetary không đồng nghĩa lợi nhuận hoặc giá trị vòng đời

Tổng doanh thu thuần trong 365 ngày không phải lợi nhuận, contribution margin hay Customer Lifetime Value (CLV). Một khách hàng có Monetary cao vẫn có thể có chi phí phục vụ, hoàn tiền hoặc chiết khấu cao. Khi ưu tiên nguồn lực, cần xem thêm margin, cost-to-serve và retention thay vì dùng doanh thu làm tiêu chí duy nhất.

## 4. Bộ dữ liệu RFM tổng hợp

Giả sử ngày chốt là 30/11/2026 và các feature đã được tính từ cửa sổ quan sát theo metric contract. Bảng sau có 12 khách hàng giả định:

| Customer | Recency (ngày) | Frequency (đơn) | Monetary (VND) | Tenure (ngày) |
| --- | ---: | ---: | ---: | ---: |
| C001 | 5 | 12 | 2.400.000 | 300 |
| C002 | 12 | 9 | 1.800.000 | 200 |
| C003 | 25 | 6 | 1.100.000 | 180 |
| C004 | 40 | 5 | 900.000 | 250 |
| C005 | 18 | 2 | 250.000 | 20 |
| C006 | 8 | 1 | 120.000 | 8 |
| C007 | 110 | 7 | 1.300.000 | 320 |
| C008 | 150 | 4 | 800.000 | 400 |
| C009 | 75 | 3 | 400.000 | 220 |
| C010 | 55 | 2 | 180.000 | 100 |
| C011 | 200 | 1 | 80.000 | 300 |
| C012 | 95 | 2 | 220.000 | 140 |

Bảng đã ở grain một dòng/khách hàng. Trong dự án thực tế, cần tạo bảng RFM từ giao dịch và kiểm tra số khách hàng, độ phủ đơn hàng, missing, duplicate và tổng Monetary với nguồn tài chính.

## 5. Cách 1 — Phân khúc bằng quy tắc nghiệp vụ

Phân khúc quy tắc dùng điều kiện do nhóm kinh doanh và phân tích thống nhất. Ưu điểm là dễ giải thích, dễ triển khai trong SQL/CRM và dễ kiểm tra một khách hàng thuộc nhóm nào. Nhược điểm là ngưỡng có thể tùy ý, khó phản ánh pattern phức tạp và cần bảo trì khi hành vi thay đổi.

### 5.1. Định nghĩa sáu nhóm

Dùng ngưỡng minh họa sau, theo thứ tự ưu tiên từ trên xuống:

| Ưu tiên | Segment | Quy tắc | Mục đích mô tả |
| ---: | --- | --- | --- |
| 1 | **Champions** | R ≤ 30, F ≥ 8, M ≥ 1.000.000 | Mua gần đây, thường xuyên và giá trị cao |
| 2 | **Loyal** | R ≤ 60, F ≥ 5 | Có hành vi mua lặp lại gần đây |
| 3 | **New / recent low-frequency** | Tenure ≤ 30, F ≤ 2 | Mới bắt đầu mua, chưa có nhiều đơn |
| 4 | **At-risk** | R > 90, F ≥ 4 | Từng mua nhiều lần nhưng đã lâu chưa quay lại |
| 5 | **Dormant** | R > 90, F ≤ 3 | Ít giao dịch và đã lâu không mua |
| 6 | **Developing** | Các trường hợp còn lại | Hành vi chưa thuộc nhóm ưu tiên trên |

Các quy tắc có thể chồng lấn. Ví dụ một khách hàng Champions cũng thỏa điều kiện Loyal. Vì vậy, thứ tự ưu tiên phải được ghi rõ và áp dụng nhất quán. Ngưỡng ở đây chỉ là ví dụ; cần kiểm tra phân phối dữ liệu, chu kỳ mua và khả năng phục vụ trước khi dùng thật.

### 5.2. Gán nhóm cho bộ dữ liệu

| Segment | Customer IDs | Số khách hàng |
| --- | --- | ---: |
| Champions | C001, C002 | 2 |
| Loyal | C003, C004 | 2 |
| New / recent low-frequency | C005, C006 | 2 |
| At-risk | C007, C008 | 2 |
| Developing | C009, C010 | 2 |
| Dormant | C011, C012 | 2 |
| **Tổng** |  | **12** |

Tên nhóm là nhãn mô tả theo quy tắc, không phải đánh giá phẩm chất hay dự đoán chắc chắn về hành vi tương lai.

### 5.3. Khi nào quy tắc phù hợp?

- Khi tổ chức đã có định nghĩa nghiệp vụ cần tuân thủ.
- Khi cần giải thích cho CRM/Operations vì sao một khách hàng được đưa vào nhóm.
- Khi dữ liệu còn nhỏ hoặc không đủ ổn định để huấn luyện thuật toán.
- Khi hành động phụ thuộc vào ngưỡng rõ ràng, chẳng hạn nhắc chăm sóc sau 90 ngày.
- Khi cần baseline để so sánh với mô hình phân cụm.

Không nên liên tục chỉnh ngưỡng để làm số lượng khách hàng ở nhóm mục tiêu tăng lên hoặc để kết quả chiến dịch trông tốt hơn. Thay đổi ngưỡng cần có lý do, phiên bản và đánh giá tác động đến lịch sử nhóm.

## 6. Cách 2 — Phân khúc bằng thuật toán phân cụm

Clustering là phương pháp học không giám sát: thuật toán tìm nhóm quan sát có đặc trưng tương tự mà không cần nhãn segment được cung cấp trước. Kết quả phụ thuộc feature, phép biến đổi, khoảng cách, thuật toán và tham số.

### 6.1. K-means hoạt động như thế nào?

K-means chia dữ liệu thành \(k\) cụm. Mỗi cụm có một centroid (tâm cụm). Thuật toán lặp việc gán mỗi khách hàng vào centroid gần nhất và cập nhật centroid để giảm tổng bình phương khoảng cách trong cụm:

\[
WCSS=\sum_{j=1}^{k}\sum_{i\in C_j}
\left\|x_i-\mu_j\right\|^2
\]

Trong đó \(C_j\) là cụm thứ \(j\), \(x_i\) là vector feature của khách hàng và \(\mu_j\) là centroid.

K-means thường dễ dùng và hiệu quả với dữ liệu số đã chuẩn hóa, nhưng có các giới hạn:

- Cần chọn trước số cụm \(k\).
- Nhạy với scale và outlier.
- Phù hợp hơn với cụm tương đối gọn, gần dạng cầu trong không gian feature.
- Kết quả có thể thay đổi theo điểm khởi tạo.
- Cluster ID như0,1,2 chỉ là mã kỹ thuật, không có thứ bậc hay ý nghĩa kinh doanh cố định.

### 6.2. Một số thuật toán khác

| Phương pháp | Điểm mạnh | Giới hạn/cần cân nhắc |
| --- | --- | --- |
| **K-means** | Nhanh, dễ triển khai, centroid dễ profile | Cần chọn k, nhạy scale/outlier |
| **Hierarchical clustering** | Xem được cấu trúc lồng nhau qua dendrogram | Chọn điểm cắt; dự đoán khách hàng mới cần quy tắc bổ sung |
| **DBSCAN** | Có thể tìm vùng mật độ và điểm nhiễu, không cần k cố định | Nhạy tham số epsilon/min_samples; khó khi mật độ thay đổi |
| **Gaussian Mixture Model** | Cho xác suất thuộc từng cụm, mô hình hóa cụm có hình dạng khác nhau | Giả định phân phối, dễ nhạy với khởi tạo và số thành phần |

Không có thuật toán tốt nhất trong mọi dữ liệu. Chọn theo kích thước dữ liệu, hình dạng cụm, khả năng vận hành và mục tiêu sử dụng.

### 6.3. So sánh rule-based và clustering

| Tiêu chí | Quy tắc nghiệp vụ | Thuật toán phân cụm |
| --- | --- | --- |
| Đầu vào | Ngưỡng và điều kiện do con người định nghĩa | Feature và lựa chọn thuật toán/tham số |
| Giải thích một khách hàng | Có thể truy ra điều kiện đã khớp | Cần profile cụm và giải thích theo khoảng cách/đặc trưng |
| Khám phá pattern mới | Hạn chế nếu rule chưa mô tả pattern | Có thể phát hiện nhóm chưa được định nghĩa trước |
| Độ ổn định | Thường dễ giữ ổn định nếu ngưỡng cố định | Có thể đổi theo mẫu, seed, scaling và lần fit |
| Vận hành | Dễ triển khai trong SQL hoặc CRM | Cần lưu model, scaler, feature schema và quy trình gán nhãn |
| Rủi ro chính | Ngưỡng tùy ý, nhóm chồng lấn, quy tắc lỗi thời | Scale/outlier, chọn k, cluster khó giải thích |

Hai cách có thể bổ trợ nhau: dùng clustering để khám phá profile, sau đó cùng business owner thiết kế quy tắc đơn giản và kiểm chứng quy tắc trên snapshot mới. Không chuyển kết quả cluster thành rule production chỉ vì tên nhóm nghe hợp lý.

## 7. Chuẩn bị feature trước khi phân cụm

### 7.1. Làm sạch và kiểm tra grain

Trước khi fit model:

- Một dòng là một customer_id tại một thời điểm chốt.
- Không có customer_id rỗng hoặc duplicate trong snapshot.
- R, F, M và Tenure có định nghĩa thống nhất.
- Recency, Frequency không âm.
- Monetary không bị thiếu hoặc âm ngoài quy tắc đã xác nhận.
- Các khách hàng chưa từng mua được phân tích riêng, không ép vào RFM.
- Loại feature định danh như customer_id khỏi ma trận đầu vào.

Nếu Monetary âm do refund hoặc adjustment, không tự cộng hằng số để làm dữ liệu dương mà không giải thích. Hãy xác minh metric contract; có thể tách nhóm adjustment hoặc chọn phép biến đổi hỗ trợ số âm như asinh nếu có lý do và được review.

### 7.2. Biến đổi phân phối lệch

Frequency và Monetary thường lệch phải: phần lớn khách hàng có giá trị vừa/thấp, một số ít rất cao. K-means dùng khoảng cách Euclidean nên các giá trị cực lớn có thể chi phối kết quả.

Có thể thử log1p cho feature không âm:

\[
x'=\log(1+x)
\]

log1p giảm ảnh hưởng của đuôi dài, nhưng không loại bỏ nhu cầu kiểm tra outlier. Nếu dùng winsorization/capping, phải xác định ngưỡng và lưu số quan sát bị ảnh hưởng.

### 7.3. Chuẩn hóa thang đo

Recency tính bằng ngày, Frequency tính bằng đơn hàng, Monetary tính bằng VND. Nếu dùng trực tiếp, Monetary có thang số lớn hơn và có thể chi phối khoảng cách.

Chuẩn hóa z-score:

\[
z=\frac{x-\bar{x}}{s}
\]

hoặc dùng RobustScaler dựa trên median và interquartile range khi dữ liệu có outlier. Chỉ fit scaler trên tập huấn luyện; dùng chính scaler đó để biến đổi các snapshot mới. Không fit lại scaler trên từng batch rồi so cluster ID như thể cùng một hệ tọa độ.

### 7.4. Tránh leakage

Feature chỉ được tính từ dữ liệu có sẵn tại thời điểm chốt. Không đưa vào:

- Doanh thu phát sinh sau ngày chốt.
- Trạng thái churn được xác định trong tương lai.
- Số lần mua trong một cửa sổ vượt quá thời điểm phân khúc.
- Nhãn chiến dịch hoặc kết quả can thiệp sắp được đánh giá.
- Biến được tạo từ chính outcome mà nhóm muốn dự đoán.

Nếu phân khúc được dùng để chọn đối tượng cho chiến dịch tháng12, feature phải kết thúc trước thời điểm chọn đối tượng. Điều này giúp tránh việc thuật toán “biết trước” kết quả.

## 8. Chọn số cụm và đánh giá chất lượng

Không chọn \(k\) chỉ vì biểu đồ elbow trông đẹp hoặc silhouette cao nhất. Cần kết hợp tiêu chí kỹ thuật với tính ổn định và khả năng hành động.

### 8.1. Elbow/inertia

Inertia (WCSS) giảm khi tăng số cụm. Tìm điểm mà việc tăng thêm cụm chỉ cải thiện rất ít. Điểm elbow đôi khi không rõ; không nên coi nó là đáp án khách quan duy nhất.

### 8.2. Silhouette score

Silhouette so sánh độ gần của một điểm với cụm của nó và độ xa với cụm gần nhất khác:

\[
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}
\]

- Gần +1: điểm thường phù hợp với cụm hiện tại và tách khỏi cụm khác.
- Gần0: điểm nằm gần ranh giới.
- Âm: có thể gần cụm khác hơn cụm được gán.

Silhouette nằm trong khoảng từ−1 đến+1. Silhouette trung bình cao hơn thường gợi ý cấu trúc tách biệt hơn, nhưng không chứng minh các cụm có ý nghĩa kinh doanh. Một cụm rất nhỏ cũng có thể làm score tổng thể trông tốt nhưng khó triển khai.

### 8.3. Các kiểm tra bổ sung

| Kiểm tra | Câu hỏi |
| --- | --- |
| Davies–Bouldin | Các cụm có compact và tách biệt tương đối không? Thấp hơn thường tốt hơn |
| Calinski–Harabasz | Mức phân tách giữa cụm so với độ phân tán trong cụm ra sao? Cao hơn thường tốt hơn |
| Kích thước cụm | Có cụm quá nhỏ để vận hành hoặc quá lớn để hữu ích không? |
| Stability | Thay đổi mẫu, seed hoặc thời điểm có làm nhóm đảo lộn không? |
| Profile | Median RFM và hành vi có khác nhau theo cách giải thích được không? |
| Actionability | Mỗi nhóm có hành động phù hợp và KPI đo lường được không? |
| Fairness/privacy | Feature hoặc kết quả có tạo phân biệt không phù hợp hay không? |

Nên kiểm tra độ ổn định bằng nhiều seed, bootstrap hoặc snapshot theo thời gian. Khi fit lại model, nhãn cluster có thể hoán đổi (cluster0 của lần này có thể tương ứng cluster2 lần sau); cần so profile hoặc dùng phương pháp matching trước khi đánh giá migration.

## 9. Python: tạo dữ liệu và phân khúc theo quy tắc

### Ô 1 — Tạo snapshot RFM tổng hợp

~~~python
import numpy as np
import pandas as pd

rfm = pd.DataFrame(
    [
        ("C001", 5, 12, 2400000, 300),
        ("C002", 12, 9, 1800000, 200),
        ("C003", 25, 6, 1100000, 180),
        ("C004", 40, 5, 900000, 250),
        ("C005", 18, 2, 250000, 20),
        ("C006", 8, 1, 120000, 8),
        ("C007", 110, 7, 1300000, 320),
        ("C008", 150, 4, 800000, 400),
        ("C009", 75, 3, 400000, 220),
        ("C010", 55, 2, 180000, 100),
        ("C011", 200, 1, 80000, 300),
        ("C012", 95, 2, 220000, 140),
    ],
    columns=[
        "customer_id",
        "recency_days",
        "frequency",
        "monetary_vnd",
        "tenure_days",
    ],
)

assert len(rfm) == 12
assert rfm["customer_id"].notna().all()
assert rfm["customer_id"].is_unique
assert rfm[
    ["recency_days", "frequency", "monetary_vnd", "tenure_days"]
].ge(0).all().all()
~~~

### Ô 2 — Áp dụng quy tắc có thứ tự ưu tiên

~~~python
conditions = [
    (
        rfm["recency_days"].le(30)
        & rfm["frequency"].ge(8)
        & rfm["monetary_vnd"].ge(1_000_000)
    ),
    (
        rfm["recency_days"].le(60)
        & rfm["frequency"].ge(5)
    ),
    (
        rfm["tenure_days"].le(30)
        & rfm["frequency"].le(2)
    ),
    (
        rfm["recency_days"].gt(90)
        & rfm["frequency"].ge(4)
    ),
    (
        rfm["recency_days"].gt(90)
        & rfm["frequency"].le(3)
    ),
]

choices = [
    "Champions",
    "Loyal",
    "New / recent low-frequency",
    "At-risk",
    "Dormant",
]

rfm["rule_segment"] = np.select(
    conditions,
    choices,
    default="Developing",
)

segment_counts = rfm["rule_segment"].value_counts()

assert len(segment_counts) == 6
assert segment_counts.eq(2).all()
~~~

np.select dùng điều kiện đầu tiên khớp. Vì vậy, khách hàng Champions được gán vào Champions trước khi xét điều kiện Loyal. Khi triển khai, lưu thứ tự ưu tiên cùng phiên bản quy tắc.

### Ô 3 — Kiểm tra kết quả từng khách hàng

~~~python
expected_segments = {
    "C001": "Champions",
    "C002": "Champions",
    "C003": "Loyal",
    "C004": "Loyal",
    "C005": "New / recent low-frequency",
    "C006": "New / recent low-frequency",
    "C007": "At-risk",
    "C008": "At-risk",
    "C009": "Developing",
    "C010": "Developing",
    "C011": "Dormant",
    "C012": "Dormant",
}

actual_segments = rfm.set_index("customer_id")[
    "rule_segment"
].to_dict()

assert actual_segments == expected_segments

rule_profile = (
    rfm.groupby("rule_segment")
    .agg(
        customers=("customer_id", "nunique"),
        median_recency=("recency_days", "median"),
        median_frequency=("frequency", "median"),
        median_monetary=("monetary_vnd", "median"),
    )
    .sort_values("customers", ascending=False)
)

print(rule_profile)
~~~

Kết quả kỳ vọng là sáu nhóm, mỗi nhóm hai khách hàng. Đây chỉ là fixture nhỏ để kiểm tra quy tắc; không dùng kích thước bằng nhau làm mục tiêu phân khúc production.

## 10. Python: phân cụm bằng K-means

### Ô 4 — Biến đổi và chuẩn hóa feature

~~~python
from sklearn.preprocessing import StandardScaler

cluster_features = pd.DataFrame(
    {
        "log_recency": np.log1p(rfm["recency_days"]),
        "log_frequency": np.log1p(rfm["frequency"]),
        "log_monetary": np.log1p(rfm["monetary_vnd"]),
    },
    index=rfm.index,
)

assert cluster_features.notna().all().all()
assert np.isfinite(cluster_features.to_numpy()).all()

scaler = StandardScaler()
X = scaler.fit_transform(cluster_features)

assert X.shape == (len(rfm), 3)
~~~

Ví dụ này dùng log1p cho cả ba feature không âm rồi chuẩn hóa. Trong dự án thật, cần xem phân phối và thử phương án phù hợp; không áp dụng một phép biến đổi máy móc cho mọi metric.

### Ô 5 — So sánh một số giá trị k

~~~python
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

candidate_scores = []

for k in range(2, min(6, len(rfm) - 1) + 1):
    model = KMeans(
        n_clusters=k,
        random_state=42,
        n_init=20,
    )
    labels = model.fit_predict(X)

    if len(np.unique(labels)) > 1:
        candidate_scores.append(
            {
                "k": k,
                "inertia": model.inertia_,
                "silhouette": silhouette_score(X, labels),
                "smallest_cluster": int(
                    pd.Series(labels).value_counts().min()
                ),
            }
        )

score_table = pd.DataFrame(candidate_scores).sort_values(
    "silhouette",
    ascending=False,
)

print(score_table)
~~~

Không lấy dòng có silhouette cao nhất làm đáp án tự động. So sánh cả inertia, kích thước cụm, profile, độ ổn định và khả năng thiết kế hành động. Với 12 khách hàng, các chỉ số chỉ có giá trị minh họa; production cần dữ liệu đủ lớn và đại diện.

### Ô 6 — Fit mô hình minh họa và tạo profile

~~~python
kmeans = KMeans(
    n_clusters=3,
    random_state=42,
    n_init=20,
)

rfm["cluster_id"] = kmeans.fit_predict(X)

cluster_profile = (
    rfm.groupby("cluster_id")
    .agg(
        customers=("customer_id", "nunique"),
        median_recency=("recency_days", "median"),
        median_frequency=("frequency", "median"),
        median_monetary=("monetary_vnd", "median"),
        median_tenure=("tenure_days", "median"),
    )
    .sort_values("customers", ascending=False)
)

assert rfm["cluster_id"].nunique() == 3
assert cluster_profile["customers"].sum() == len(rfm)

print(cluster_profile)
~~~

cluster_id chỉ là mã do thuật toán tạo. Hãy đọc profile để xác định cụm nào có Recency thấp, Frequency cao, Monetary cao hoặc có pattern khác. Không gán tên Champions/At-risk chỉ dựa trên số0,1,2; nhãn phải được review bởi người hiểu nghiệp vụ.

### Ô 7 — Đối chiếu quy tắc và cụm

~~~python
comparison = pd.crosstab(
    rfm["rule_segment"],
    rfm["cluster_id"],
    margins=True,
)

assert comparison.loc["All", "All"] == len(rfm)

print(comparison)
~~~

Bảng chéo cho biết hai phương pháp đồng ý hoặc chia tách khách hàng ở đâu. Không kỳ vọng chúng phải giống nhau: quy tắc phản ánh ngưỡng nghiệp vụ, còn clustering tối ưu cấu trúc khoảng cách theo feature đã chọn. Bất đồng là tín hiệu để xem lại feature, ngưỡng hoặc mục tiêu, không tự động chứng minh một phương pháp sai.

### Ô 8 — Gán khách hàng mới bằng pipeline đã fit

~~~python
new_snapshot = pd.DataFrame(
    [
        ("C013", 22, 3, 420000),
        ("C014", 130, 5, 760000),
    ],
    columns=[
        "customer_id",
        "recency_days",
        "frequency",
        "monetary_vnd",
    ],
)

new_features = pd.DataFrame(
    {
        "log_recency": np.log1p(new_snapshot["recency_days"]),
        "log_frequency": np.log1p(new_snapshot["frequency"]),
        "log_monetary": np.log1p(new_snapshot["monetary_vnd"]),
    },
    index=new_snapshot.index,
)

new_X = scaler.transform(new_features)
new_cluster_ids = kmeans.predict(new_X)

assert len(new_cluster_ids) == 2
~~~

Ở production, scaler và kmeans phải được lưu cùng phiên bản feature schema. Khi gán snapshot mới, dùng đúng scaler đã fit; không fit lại scaler trên dữ liệu mới rồi áp mô hình cũ. Nếu huấn luyện lại mô hình, cần so profile và ánh xạ cluster ID trước khi đo migration.

## 11. Tạo RFM từ dữ liệu giao dịch bằng SQL

Ví dụ dùng cú pháp PostgreSQL. Giả định bảng nguồn ở grain dòng đơn hàng, net_revenue_vnd đã áp dụng metric contract và order_status là trạng thái canonical. Mốc thời gian được lọc bằng timestamp UTC; ngày nghiệp vụ được quy đổi sang Asia/Ho_Chi_Minh trước khi tính số ngày.

~~~sql
WITH order_level AS (
    SELECT
        order_id,
        customer_id,
        MIN(order_completed_at) AS completed_at,
        SUM(net_revenue_vnd) AS net_revenue_vnd
    FROM canonical_order_lines
    WHERE order_status = 'completed'
      AND order_id IS NOT NULL
      AND customer_id IS NOT NULL
      AND order_completed_at IS NOT NULL
    GROUP BY order_id, customer_id
),
window_orders AS (
    SELECT *
    FROM order_level
    WHERE completed_at >= :window_start_utc
      AND completed_at < :as_of_exclusive_utc
),
rfm_window AS (
    SELECT
        customer_id,
        MAX(completed_at) AS last_order_at,
        COUNT(DISTINCT order_id) AS frequency,
        SUM(net_revenue_vnd) AS monetary_vnd
    FROM window_orders
    GROUP BY customer_id
),
first_purchase AS (
    SELECT
        customer_id,
        MIN(completed_at) AS first_order_at
    FROM order_level
    GROUP BY customer_id
)
SELECT
    r.customer_id,
    CAST(:as_of_date AS date)
      - (r.last_order_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS recency_days,
    r.frequency,
    r.monetary_vnd,
    CAST(:as_of_date AS date)
      - (f.first_order_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS tenure_days
FROM rfm_window r
JOIN first_purchase f
  ON r.customer_id = f.customer_id;
~~~

Cần xác nhận order_id duy nhất sau khi tổng hợp, customer_id không đổi giữa các dòng và trạng thái hoàn tất đúng với chính sách. Nếu một đơn có nhiều lần cập nhật hoặc hoàn tiền sau thời điểm hoàn tất, bảng canonical phải xử lý trạng thái cuối theo quy tắc được phê duyệt. Khách hàng không có đơn trong cửa sổ sẽ không xuất hiện ở rfm_window; nếu cần phân tích họ, tạo population riêng và định nghĩa cách đo phù hợp.

## 12. Diễn giải profile và đặt tên cụm

Sau khi chạy mô hình, không nên nhìn mỗi cluster ID hoặc silhouette. Hãy lập bảng profile có cả median và phân phối:

| Nội dung profile | Câu hỏi cần trả lời |
| --- | --- |
| Số khách hàng và tỷ trọng | Nhóm có đủ lớn để vận hành không? |
| Median/quantile RFM | Hành vi điển hình của nhóm là gì? |
| Phân phối trong nhóm | Có outlier làm median che mất khác biệt không? |
| Danh mục/sản phẩm phổ biến | Nhóm có nhu cầu sản phẩm khác nhau không? |
| Margin/cost-to-serve | Nhóm có giá trị kinh tế khác nhau không? |
| Retention tương lai | Nhóm có khả năng quay lại khác nhau không? |
| Kênh liên hệ hợp lệ | Có thể tiếp cận nhóm bằng kênh nào theo consent? |

Tên cụm nên ngắn, mô tả hành vi quan sát được và tránh phán xét. Ví dụ “mua gần đây, tần suất cao” rõ hơn “khách hàng tốt”; “lâu chưa mua, lịch sử mua lặp lại” rõ hơn “khách hàng xấu”.

Nếu một cụm có profile không rõ ràng hoặc thay đổi mạnh giữa các lần fit, có thể số cụm quá nhiều, feature chưa phù hợp hoặc dữ liệu không có cấu trúc tách biệt đủ rõ. Khi đó, dùng quy tắc nghiệp vụ đơn giản hơn có thể phù hợp.

## 13. Chuyển phân khúc thành hành động

Phân khúc không phải đích cuối. Mỗi nhóm cần một giả thuyết hành động, KPI và guardrail cụ thể.

| Nhóm quy tắc | Hành động có thể thử | KPI chính | Guardrail |
| --- | --- | --- | --- |
| Champions | Ưu tiên trải nghiệm, hỗ trợ phù hợp, chương trình giới thiệu | Retention, repeat revenue, referral | Margin, chi phí ưu đãi, khiếu nại |
| Loyal | Cross-sell hoặc gợi ý sản phẩm liên quan | Repeat purchase, category expansion | Unsubscribe, discount dependency |
| New / recent low-frequency | Hướng dẫn sử dụng, hỗ trợ hoàn tất lần mua thứ hai | Second-purchase rate, time to second order | Complaint, contact fatigue |
| At-risk | Thử thông điệp quay lại hoặc tìm nguyên nhân không mua | Reactivation, incremental margin | Opt-out, chi phí ưu đãi |
| Dormant | Chỉ tái tiếp cận khi có consent và giới hạn tần suất | Reactivation rate, net contribution | Spam complaint, unsubscribe |
| Developing | Nội dung phù hợp nhu cầu và quan sát hành vi tiếp theo | Frequency growth, retention | Cost-to-serve |

Không mặc định giảm giá là hành động tốt nhất cho Champions hoặc At-risk. Ưu đãi có thể trợ cấp cho hành vi vốn đã xảy ra, làm giảm margin hoặc tạo thói quen chỉ mua khi có khuyến mãi.

### 13.1. Đo tác động của hành động

Nếu muốn biết chiến dịch có tạo thêm mua hàng hay không, hãy randomize khách hàng đủ điều kiện vào treatment và holdout trong từng segment khi khả thi. Đo theo nhóm được phân bổ, thống nhất outcome window và báo cả incremental revenue/margin, retention, opt-out và complaint.

So sánh trước/sau trong cùng segment chỉ mô tả thay đổi theo thời gian. Nó không tự chứng minh chiến dịch gây ra thay đổi vì mùa vụ, giá, nguồn cung và các can thiệp khác có thể đồng thời xảy ra.

## 14. Đánh giá phân khúc: kỹ thuật và kinh doanh

### 14.1. Đánh giá kỹ thuật

- Silhouette hoặc các chỉ số nội bộ phù hợp.
- Phân phối kích thước cụm, không có cụm quá nhỏ ngoài chủ đích.
- Stability qua seed, bootstrap và các snapshot.
- Khoảng cách giữa profile cụm và khả năng diễn giải.
- Tỷ lệ khách hàng không gán được hoặc bị loại do dữ liệu thiếu.
- Drift của feature và tỷ lệ migration giữa kỳ.

### 14.2. Đánh giá kinh doanh

- Nhóm có khác biệt về hành vi đủ để dẫn đến hành động khác nhau không?
- Hành động có khả thi với nguồn lực CRM/Operations không?
- Lợi ích tăng thêm có lớn hơn chi phí phục vụ và ưu đãi không?
- Nhóm có phản hồi tốt hơn với một can thiệp cụ thể không?
- Tỷ lệ opt-out, khiếu nại hoặc trải nghiệm xấu có tăng không?
- Segment có ổn định đủ lâu để vận hành nhưng đủ nhạy để phản ánh thay đổi thật không?

Một mô hình có silhouette tốt nhưng không dẫn đến hành động khác biệt có thể không tạo giá trị. Ngược lại, rule-based segmentation đơn giản có thể tốt hơn nếu minh bạch, ổn định và gắn với quyết định thực tế.

## 15. Vận hành và giám sát theo thời gian

Phân khúc khách hàng là snapshot tại một thời điểm, không phải thuộc tính vĩnh viễn. Khách hàng có thể chuyển từ New sang Loyal, từ Champions sang At-risk hoặc quay lại sau một chiến dịch.

Một quy trình vận hành cần xác định:

1. Lịch tính lại: hàng tuần, hàng tháng hoặc theo chu kỳ mua.
2. As-of timestamp và cửa sổ dữ liệu.
3. Phiên bản quy tắc/model/scaler/feature schema.
4. Cách xử lý khách hàng mới, khách hàng không hoạt động và dữ liệu thiếu.
5. Ngưỡng cảnh báo khi kích thước hoặc profile segment thay đổi bất thường.
6. Cách so migration giữa hai snapshot.
7. Người phê duyệt thay đổi ngưỡng, feature hoặc model.
8. Thời gian lưu trữ và quyền truy cập dữ liệu theo chính sách.

Không fit lại mô hình mỗi lần chạy rồi coi cluster ID là cùng một nhãn. Nếu model thay đổi, cần so profile và ánh xạ nhãn trước khi kết luận khách hàng đã chuyển nhóm. Tách migration thực sự khỏi việc đổi hệ tọa độ do mô hình mới.

## 16. Quyền riêng tư, công bằng và giới hạn sử dụng

Phân khúc có thể tạo rủi ro nếu dùng dữ liệu nhạy cảm hoặc proxy của dữ liệu nhạy cảm, chẳng hạn khu vực, thiết bị hoặc hành vi có thể suy ra đặc điểm cá nhân. Trước khi sử dụng feature, cần xem mục đích, cơ sở xử lý, quyền truy cập và chính sách nội bộ.

Nguyên tắc thực hành:

- Chỉ dùng dữ liệu cần thiết cho mục tiêu đã xác định.
- Không đưa thông tin định danh trực tiếp vào clustering nếu không cần.
- Không dùng chủng tộc, tôn giáo, sức khỏe, đời sống riêng tư hoặc proxy nhạy cảm để tạo nhóm tiếp thị.
- Kiểm tra xem một nhóm có bị loại khỏi dịch vụ, ưu đãi hoặc hỗ trợ theo cách không công bằng không.
- Không dùng cluster làm quyết định tự động cho tín dụng, bảo hiểm, tuyển dụng hoặc quyền lợi thiết yếu.
- Giới hạn quyền xem bảng customer-level; báo cáo tổng hợp khi phù hợp.
- Có thời hạn lưu trữ, quy trình xóa và cơ chế opt-out/consent theo chính sách áp dụng.

Tên segment phải mô tả hành vi trong cửa sổ quan sát, không gắn nhãn đạo đức hoặc bản chất con người. Người thuộc nhóm Dormant không nhất thiết “không còn giá trị”; họ có thể chỉ đang ở ngoài chu kỳ mua quan sát.

## 17. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Chạy K-means trực tiếp trên RFM chưa scale | Monetary có thể chi phối khoảng cách | Biến đổi và chuẩn hóa feature |
| Chọn k chỉ theo silhouette cao nhất | Không phản ánh actionability hoặc stability | Kết hợp nhiều tiêu chí và review profile |
| Dùng customer_id làm feature | Mã định danh không phải hành vi | Loại identifier khỏi ma trận |
| Đếm dòng order item thay vì order | Frequency bị phóng đại | Count distinct order_id sau canonicalization |
| Dùng doanh thu lifetime cho một snapshot 365 ngày | Feature không cùng cửa sổ | Chốt thời điểm và lookback nhất quán |
| Gán Recency tùy ý cho người chưa từng mua | Tạo khoảng cách giả | Tách population chưa mua |
| Gọi mọi khách gần đây là New | Không biết lịch sử mua đầu tiên | Dùng tenure/first purchase date |
| Gán tên theo cluster ID | ID không có ý nghĩa cố định | Profile trước, đặt tên sau |
| Refit scaler trên batch mới | Hệ tọa độ thay đổi | Lưu và tái sử dụng scaler/model cùng version |
| Dùng outcome tương lai | Leakage | Tính feature theo as-of date |
| Chọn ngưỡng sau khi thấy KPI | Cherry-picking | Khóa rule và log version |
| Coi segment là nhân quả | Mô tả không chứng minh tác động | Dùng thử nghiệm/causal design |
| Chỉ đo doanh thu | Bỏ qua margin và cost-to-serve | Thêm contribution và guardrails |
| Dùng feature nhạy cảm hoặc proxy | Rủi ro công bằng và quyền riêng tư | Review feature và giới hạn mục đích |

## 18. Bài tập thực hành

**Bài 1 — Metric contract.** Viết định nghĩa Recency, Frequency, Monetary và Tenure cho một sản phẩm có chu kỳ mua hàng tháng. Chọn as-of date và lookback window; giải thích cách xử lý đơn hủy và hoàn tiền.

**Bài 2 — Gán rule segment.** Dùng bảng 12 khách hàng và thứ tự ưu tiên trong mục5 để xác định segment của C001–C012. Kiểm tra tổng số khách hàng giữa các nhóm.

**Bài 3 — Ngưỡng nghiệp vụ.** Nếu chu kỳ mua bình thường là90 ngày thay vì30 ngày, quy tắc At-risk nên được xem xét thế nào? Nêu dữ liệu cần dùng để hiệu chỉnh ngưỡng.

**Bài 4 — Feature engineering.** Vì sao cần log1p Frequency và Monetary trước K-means? Khi Monetary có giá trị âm do điều chỉnh hoàn tiền, cần xử lý gì?

**Bài 5 — Chuẩn hóa.** Giải thích vì sao Recency tính bằng ngày và Monetary tính bằng VND không nên đưa thẳng vào Euclidean distance. So sánh StandardScaler và RobustScaler.

**Bài 6 — Chọn k.** Silhouette của k=2 cao hơn k=3 nhưng k=3 tạo một nhóm nhỏ có hành động rõ. Bạn cần kiểm tra gì trước khi chọn mô hình?

**Bài 7 — Diễn giải cụm.** Sau khi fit K-means, cluster_id=0 có median R thấp, F cao, M cao. Có thể gọi ngay là Champions không? Cần thêm bằng chứng nào?

**Bài 8 — So sánh hai phương pháp.** Một khách hàng thuộc Loyal theo quy tắc nhưng nằm trong cụm có Recency cao và Monetary thấp. Đề xuất cách điều tra và quyết định segment vận hành.

**Bài 9 — Leakage.** Bạn dùng số đơn hàng trong tháng12 để tạo segment tại ngày30/11. Vì sao đây là leakage? Hãy nêu cách sửa.

**Bài 10 — Độ ổn định.** Sau khi refit K-means, nhiều khách hàng chuyển từ cluster0 sang cluster2. Làm sao phân biệt cluster ID bị hoán đổi với migration hành vi thật?

**Bài 11 — SQL grain.** Vì sao cần tổng hợp order lines về order trước khi tính Frequency? Viết các kiểm tra để phát hiện duplicate order_id hoặc customer_id rỗng.

**Bài 12 — Đo tác động.** Thiết kế thử nghiệm cho chiến dịch winback nhóm At-risk, gồm eligibility, randomization, primary metric, guardrail, outcome window và cách phân tích.

**Bài 13 — Công bằng và quyền riêng tư.** Đưa ra ba feature không nên dùng nếu không có cơ sở và review phù hợp. Nêu cách giảm rủi ro khi chia sẻ kết quả segment.

**Bài 14 — Vận hành.** Viết checklist cho một lần refresh phân khúc hàng tháng, gồm dữ liệu, model/rule version, migration, drift và phê duyệt.

## 19. Đáp án tự đối chiếu

1. **Bài 1:** R là số ngày từ đơn hoàn tất gần nhất đến as-of date; F là số order_id hoàn tất duy nhất trong lookback; M là tổng net revenue theo chính sách; Tenure là số ngày từ đơn đầu tiên trong lịch sử. Đơn hủy không tính F; refund/adjustment xử lý theo metric contract và thời điểm ghi nhận.

2. **Bài 2:** C001–C002 Champions; C003–C004 Loyal; C005–C006 New/recent low-frequency; C007–C008 At-risk; C009–C010 Developing; C011–C012 Dormant. Mỗi nhóm hai khách hàng, tổng12.

3. **Bài 3:** Ngưỡng At-risk phải phản ánh phân phối thời gian giữa hai lần mua, mùa vụ và chu kỳ sản phẩm. Xem repeat interval, cohort retention, survival/return curves và chi phí liên hệ. Không đổi từ30 lên90 ngày chỉ để tăng kích thước nhóm.

4. **Bài 4:** F/M thường lệch phải; log1p giảm ảnh hưởng đuôi dài để các khách hàng giá trị cực cao không chi phối khoảng cách. Nếu M âm, xác minh định nghĩa/refund; có thể tách adjustment hoặc dùng biến đổi hỗ trợ số âm như asinh sau review, không ép về0 tùy tiện.

5. **Bài 5:** Khoảng cách Euclidean nhạy với scale, Monetary VND có trị số lớn hơn nhiều nên áp đảo. StandardScaler dùng mean/std và nhạy outlier; RobustScaler dùng median/IQR, thường vững hơn khi có outlier.

6. **Bài 6:** Kiểm tra kích thước cụm, profile, stability qua seed/bootstrap/snapshot, khả năng hành động, độ phủ và chi phí vận hành. Silhouette không phải tiêu chí duy nhất; nhóm nhỏ chỉ hợp lý nếu đủ lớn để hành động và có lợi ích rõ.

7. **Bài 7:** Chưa thể gọi ngay Champions. Xem toàn bộ profile, phân phối RFM, kích thước cụm, ổn định theo thời gian, giá trị kinh tế và ngưỡng nghiệp vụ. Đặt tên sau khi reviewer xác nhận ý nghĩa.

8. **Bài 8:** Kiểm tra as-of date, feature window, rule priority, scaling, profile cụm và chất lượng dữ liệu. Nếu hai phương pháp phản ánh hai mục tiêu khác nhau, chọn phương pháp phù hợp với quyết định và ghi rõ khác biệt; có thể dùng clustering để khám phá, rule để vận hành sau khi xác nhận.

9. **Bài 9:** Dữ liệu tháng12 xảy ra sau ngày phân khúc nên chứa thông tin tương lai. Chỉ tính feature đến hết30/11, khóa snapshot và dùng outcome tháng12 để đánh giá sau đó, không dùng làm đầu vào.

10. **Bài 10:** So profile centroid/median trước và sau, matching cụm theo khoảng cách profile, kiểm tra scaler/model version và phân phối feature. Cluster ID có thể hoán đổi dù cấu trúc không đổi; chỉ gọi migration khi đã ánh xạ nhãn và có thay đổi hành vi.

11. **Bài 11:** Một order có nhiều dòng sản phẩm sẽ làm COUNT(*) phóng đại Frequency. Tổng hợp theo order_id/customer_id trước, kiểm tra mỗi order thuộc một customer, order_id unique ở order-level và customer_id không null.

12. **Bài 12:** Eligibility là khách At-risk theo rule đã khóa và có consent nhận liên hệ; randomize trong segment thành treatment/holdout; primary có thể là completed repeat order trong30 ngày; guardrails là opt-out, complaint, refund và incremental margin; phân tích theo nhóm được phân bổ (ITT), outcome window và maturity giống nhau.

13. **Bài 13:** Không dùng dữ liệu sức khỏe, tôn giáo, đời sống riêng tư hoặc proxy nhạy cảm như khu vực chi tiết nếu chưa được review và có cơ sở. Giảm rủi ro bằng feature tối thiểu, aggregate report, access control, retention policy và kiểm tra fairness.

14. **Bài 14:** Kiểm tra snapshot/as-of, completeness, duplicate, schema, RFM range, feature version, rule/model/scaler version, cluster profile, kích thước và migration, drift, quyền truy cập, consent, phê duyệt và log kết quả refresh.

## 20. Checklist bàn giao dự án

### Dữ liệu và metric contract
- [ ] Grain một dòng/khách hàng tại một as-of date.
- [ ] Recency, Frequency, Monetary và Tenure có định nghĩa.
- [ ] Lookback window, timezone và maturity được ghi.
- [ ] Đơn hủy, hoàn tiền, adjustment và currency có quy tắc.
- [ ] Khách chưa mua hoặc không có đơn trong cửa sổ được xử lý riêng.
- [ ] Không có duplicate customer_id hoặc feature tương lai.

### Phân khúc và đánh giá
- [ ] Rule có thứ tự ưu tiên và version.
- [ ] Feature đã kiểm tra phân phối, missing và outlier.
- [ ] Log/scale được fit trên tập huấn luyện.
- [ ] K được chọn bằng nhiều tiêu chí và review business.
- [ ] Cluster ID được profile trước khi đặt tên.
- [ ] Có đánh giá stability, kích thước cụm và migration.
- [ ] So sánh rule với clustering và giải thích khác biệt.
- [ ] Không cộng gộp hoặc diễn giải các nhóm như nhãn cố định.

### Hành động và quản trị
- [ ] Mỗi nhóm có hành động, KPI và guardrail.
- [ ] Incremental impact được kiểm chứng bằng thử nghiệm hoặc thiết kế phù hợp.
- [ ] Feature và cách dùng đã được review về privacy/fairness.
- [ ] Quyền truy cập và thời hạn lưu trữ được xác định.
- [ ] Có lịch refresh, monitoring drift và owner.
- [ ] Lưu code, schema, rule/model/scaler version và decision log.

## 21. Ghi nhớ

- Phân khúc bắt đầu từ quyết định kinh doanh, không bắt đầu từ việc chọn thuật toán.
- RFM tóm tắt độ gần đây, tần suất và giá trị mua; Tenure giúp phân biệt khách hàng mới.
- Rule-based dễ giải thích và vận hành; clustering giúp khám phá pattern nhưng phụ thuộc feature, scale và tham số.
- K-means cần chọn k, chuẩn hóa dữ liệu và kiểm tra outlier, stability, profile.
- Silhouette là chỉ số kỹ thuật, không chứng minh nhóm có giá trị kinh doanh.
- Cluster ID không có ý nghĩa cố định; profile trước, đặt tên sau.
- Feature phải có sẵn tại thời điểm phân khúc để tránh leakage.
- Nhóm khách hàng là snapshot hành vi, không phải thuộc tính bất biến của con người.
- Hành động theo segment cần KPI, guardrail và thử nghiệm để đo giá trị tăng thêm.
- Bảo vệ quyền riêng tư, công bằng và giới hạn mục đích sử dụng dữ liệu.

Quy trình **“chốt quyết định → xác định RFM và as-of date → tạo snapshot đúng grain → xây rule baseline → chuẩn hóa feature → thử clustering → đánh giá profile/stability/actionability → thiết kế hành động và holdout → giám sát drift”** giúp DATA_ANALYTICS biến dữ liệu khách hàng thành phân khúc có thể giải thích, vận hành và kiểm chứng.

