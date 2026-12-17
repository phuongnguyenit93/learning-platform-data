# Tránh gán nhãn cố định hoặc suy diễn quá mức từ kết quả phân cụm

Một nhóm phân tích của nền tảng cho thuê thiết bị chạy thuật toán K-means trên số lượt tìm kiếm, số lần lưu listing, số booking và thời gian kể từ lần tương tác gần nhất. Thuật toán trả ba nhóm, được máy đánh số `0`, `1`, `2`. Người trình bày lập tức đổi thành “người săn giá rẻ”, “khách trung thành” và “khách sắp bỏ đi”, rồi đề nghị giảm giá riêng cho nhóm số 2.

**Cả ba tên đó đều vượt quá những gì thuật toán đã chứng minh.** K-means chỉ chia những **điểm dữ liệu đã được định nghĩa và chuẩn hóa** thành các nhóm có khoảng cách đến tâm cụm tương đối gần nhau. Nó không quan sát trực tiếp **động cơ, lòng trung thành, sự hài lòng, độ nhạy giá, tính cách** hay nguyên nhân không giao dịch. Số `2` cũng không có thứ bậc: sau một lần chạy lại, cùng một nhóm có thể mang số `0`.

Bài **“Tránh gán nhãn cố định hoặc suy diễn quá mức từ kết quả phân cụm”** thuộc chương **Phân khúc dữ liệu**, học phần **DATA_ANALYTICS**. Học phần hướng tới chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Trong bài, chúng ta học cách **mô tả cụm một cách có giới hạn, kiểm sự ổn định và ích lợi thực tế, quản trị phiên bản phân khúc**, thay vì coi cluster label là sự thật bất biến về khách hàng.

**Tất cả tên, ID, sản phẩm, số liệu và ví dụ trong bài đều giả định, phục vụ học tập; không phải dữ liệu, nhãn phân khúc hoặc quyết định kinh doanh thực tế của Rental App.** Ví dụ chính sử dụng **120 tài khoản mô phỏng** với bốn thuộc tính hành vi và một mô hình K-means chạy được trên pandas/scikit-learn. Không có kết quả model cụ thể nào được giả vờ là đã chạy trước; đoạn code in số cụm, tâm cụm và chỉ số khi người học thực thi.

**Thông điệp cốt lõi:** một cụm là **một mô tả có điều kiện của dữ liệu, feature space, khoảng thời gian, phép chuẩn hóa, thuật toán và phiên bản**; không phải chẩn đoán về con người, phân khúc vĩnh viễn hay bằng chứng tác động nhân quả.

## 1. Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Phân biệt **phân cụm không giám sát** với **phân loại có nhãn**, quy tắc kinh doanh và phân đoạn được kiểm chứng.
2. Giải thích cluster ID chỉ là **mã định danh tùy ý**, không phản ánh cấp bậc, giá trị khách hoặc thứ tự tự nhiên.
3. Viết mô tả **quan sát được, có nguồn và thời gian** thay cho suy đoán tính cách/động cơ.
4. Thiết kế feature window, unit identity, cohort eligibility và normalization nhất quán.
5. Nêu ảnh hưởng của **thang đo, tương quan giữa feature, trọng số, outliers và missing data** tới khoảng cách.
6. Dùng K-means và so lựa chọn `k`, đọc **silhouette/Davies–Bouldin** đúng giới hạn.
7. Kiểm **seed sensitivity, resampling stability, perturbation và temporal drift** mà không tin một chỉ số duy nhất.
8. Dùng **Adjusted Rand Index (ARI)** để so hai phân hoạch không phụ thuộc số cluster ID.
9. Đọc khoảng cách tới tâm cụm và cảnh báo người **gần ranh giới**, thay vì ép mọi người thuộc một “tính cách” chắc chắn.
10. Phân biệt **GMM responsibility** với xác suất “đúng persona” và hiểu nhiễu/outlier theo DBSCAN.
11. Tách mô tả dùng trong fit khỏi **external validation** và kết quả tương lai, tránh target leakage.
12. Thực hiện profiling bằng n, median, IQR và baseline toàn quần thể thay vì nhìn một trung bình.
13. Giám sát cluster ở các snapshot, đóng băng preprocessing/model khi so thời gian và tránh **label switching**.
14. Đặt giới hạn diễn giải cho **causality, fairness, privacy, representativeness** và small segments.
15. Viết một **cluster profile card**, dashboard spec và memo không gán nhãn cố định.
16. Quyết định khi nào **không nên triển khai clustering**, hoặc nên dùng quy tắc ngắn gọn dễ giải thích hơn.

## 2. Phân cụm trả lời điều gì, không trả lời điều gì?

Trong học không giám sát, ta có ma trận đặc trưng:

\[
X=\{x_1,\ldots,x_n\},\qquad x_i\in\mathbb R^p.
\]

Thuật toán cố tìm cấu trúc, chẳng hạn nhóm các điểm theo **mức tương đồng trong không gian đặc trưng đã chọn**. Với K-means:

\[
\min_{C_1,\dots,C_k,\mu_1,\dots,\mu_k}
\sum_{j=1}^{k}\sum_{i\in C_j}
\lVert x_i-\mu_j\rVert_2^2.
\]

Cụm `C_j` được xác định bởi **feature và khoảng cách**; nó không có câu chuyện kinh doanh sẵn trong công thức.

| Mô hình/hoạt động | Đầu vào chính | Kết quả | Không thể tự khẳng định |
|---|---|---|---|
| **K-means** | Feature số + khoảng cách Euclidean | ID cụm, tâm cụm, khoảng cách | “Nhóm 2 trung thành”, “nhóm 0 nhạy giá” |
| **Hierarchical clustering** | Feature + metric/linkage | Cây phân cấp/phân hoạch | Nhánh cây là tổ chức xã hội có thật |
| **DBSCAN** | Feature + metric/eps/min_samples | Nhóm vùng mật độ và noise | Điểm noise là gian lận hoặc user xấu |
| **Gaussian Mixture** | Feature + giả định mixture | Thành phần và responsibility | Responsibility là xác suất đúng kiểu người |
| **Business rule segmentation** | Quy tắc do nghiệp vụ định nghĩa | Nhóm minh bạch theo điều kiện | Quy tắc có giá trị dự báo/nhân quả nếu chưa kiểm |
| **Supervised classification** | Feature + nhãn mục tiêu đáng tin | Dự đoán nhãn | Mọi nhãn huấn luyện phản ánh sự thật bất biến |

**Tính chất “data-driven” không tự đồng nghĩa “khách quan”**: ai chọn biến, thời gian, tiêu chí loại trừ, thuật toán, số cụm, cách đặt tên và quyết định áp dụng đều đưa vào các giả định của con người.

### 2.1. Ví dụ một số nhãn rất dễ bị hiểu sai

| Đặc điểm đo được | Tên **không nên** tự gán | Tên mô tả tạm thời chặt chẽ hơn |
|---|---|---|
| Nhiều tìm kiếm, ít booking trong 30/90 ngày | “Người không nghiêm túc” | “Tìm kiếm nhiều, ít booking được ghi nhận trong kỳ” |
| Có vài booking gần đây | “Khách trung thành” | “Số booking quan sát cao hơn median của cohort” |
| Không có tìm kiếm/lưu listing 30 ngày | “Sắp churn chắc chắn” | “Ít tương tác được ghi nhận trong cửa sổ 30 ngày” |
| Nhiều lần lưu listing | “Người nhạy giá” | “Tần suất lưu listing cao theo event contract” |
| Cách xa các tâm cụm | “Khách bất thường/gian lận” | “Điểm xa tâm theo metric đã chọn, cần kiểm dữ liệu” |

Nhãn tốt mô tả **hành vi quan sát được, cửa sổ thời gian và mức tương đối**, không suy đoán về phẩm chất, động cơ, thu nhập hoặc bệnh lý.

### 2.2. Đổi số cụm là bình thường, không phải người thay tính cách

Cùng dữ liệu có thể được phân thành:

- `k=2`: nhóm hoạt động tương đối nhiều/ít.
- `k=3`: phân biệt thêm nhóm có booking nổi bật.
- `k=5`: tách nhỏ một số vùng của feature space.

Kết quả nào “tốt” phải xét **mục tiêu phân tích**, độ ổn định, khả năng giải thích, quy mô nhóm, chi phí vận hành và giá trị quyết định. Không có định luật “khách luôn có ba persona” vì một thuật toán từng trả ba cụm.

## 3. Cluster ID không có thứ tự hay ý nghĩa nội tại

Giả sử cùng một phân hoạch gồm ba tập:

\[
C_A=\{U01,U02,U03\},\quad
C_B=\{U04,U05,U06\},\quad
C_C=\{U07,U08,U09\}.
\]

Một lần chạy mã thành `0→A,1→B,2→C`; lần khác có thể là `2→A,0→B,1→C`. Không có thay đổi nào về **ai ở chung nhóm**, chỉ đổi **mã nhãn**.

Hệ quả:

1. `cluster_02 > cluster_01` **không có nghĩa** “mức độ giá trị cao hơn”.
2. `cluster_01` không đồng nghĩa “persona 1” của một lần train trước.
3. Nếu lưu ID vào CRM, khi model được refit phải có **mapping/version**; đừng ghi đè ID cũ và giả như nghĩa ổn định.
4. Khi so phân hoạch, dùng **metric bất biến với hoán vị nhãn** như Adjusted Rand Index thay vì so tỷ lệ `old_label == new_label` trực tiếp.
5. Nếu có split/merge thật khi đổi `k`, không có phép đổi nhãn 1–1 nào “cứu” tính đồng nhất.

### 3.1. ARI và ý nghĩa đúng

**Adjusted Rand Index (ARI)** đo mức nhất quán của hai **phân hoạch trên cùng tập đối tượng**, điều chỉnh mức trùng kỳ vọng do ngẫu nhiên:

- `ARI=1`: hai phân hoạch giống nhau **bất kể ID nhãn**.
- `ARI≈0`: mức tương đồng không vượt đáng kể mức ngẫu nhiên theo định nghĩa chỉ số.
- `ARI<0`: có thể xảy ra khi mức tương đồng còn thấp hơn cơ sở ngẫu nhiên.

ARI **không** kiểm một cụm có tên đúng, có giá trị kinh doanh hay có ý nghĩa đạo đức. Nó cũng không tự chứng minh rằng việc re-fit trên dữ liệu thời gian khác là hợp lệ.

## 4. Ranh giới cụm là sản phẩm của phép đo

### 4.1. Một ví dụ hình học nhỏ, tách biệt bộ 120 user

Để thấy sự tùy ý của ranh giới, xét sáu điểm mô phỏng trên hai trục *tìm kiếm* và *booking*. Bảng này là **minh họa hình học riêng**, không được cộng vào 120 user của bài thực hành.

| User | Số tìm kiếm | Số booking |
|---|---:|---:|
| U01 | 2 | 0 |
| U02 | 3 | 0 |
| U03 | 4 | 1 |
| U04 | 8 | 2 |
| U05 | 9 | 3 |
| U06 | 10 | 2 |

Nếu **ta giả định trước** phân hoạch `A={U01,U02,U03}`, `B={U04,U05,U06}`, tâm trung bình trong **thang đo gốc** là:

\[
\mu_A=(3,1/3),\qquad \mu_B=(9,7/3).
\]

Khoảng cách Euclidean của U03 tới tâm A:

\[
d(U03,A)=\sqrt{(4-3)^2+(1-1/3)^2}
=\sqrt{13/9}\approx1.202.
\]

Khoảng cách tới B:

\[
d(U03,B)=\sqrt{(4-9)^2+(1-7/3)^2}
=\sqrt{241/9}\approx5.175.
\]

**Bảng không phải kết quả fit K-means đã xác minh**; mục đích chỉ minh họa một phân hoạch và cách đo khoảng cách. Khi đổi đơn vị booking thành giá trị tiền, chuẩn hóa biến, thêm feature hoặc tăng số cụm, ranh giới có thể khác. Không gọi khoảng cách nhỏ là bằng chứng U03 **mang tính cách** giống U01.

### 4.2. Scaling là một lựa chọn nghiệp vụ

Giả sử hai feature:

- `booking_count_90d`: khoảng 0–5.
- `spend_vnd_90d`: khoảng 0–20.000.000.

Nếu áp Euclidean trực tiếp, biến tiền có độ lớn số học áp đảo booking count. K-means có thể gần như đang phân nhóm theo **đơn vị VND**.

Các lựa chọn:

- `StandardScaler`: đưa về trung bình 0, độ lệch chuẩn 1 trong tập fit.
- `RobustScaler`: dùng median/IQR, có thể bớt nhạy với outliers.
- `log1p`: nén các biến đếm lệch phải, chỉ áp cho biến không âm.
- Feature weighting: tăng/giảm tầm quan trọng của biến theo mục đích, phải được công bố.
- Loại hoặc gộp biến quá tương quan, tránh **đếm cùng một khía cạnh nhiều lần**.

**Cách chuẩn hóa có thể làm đổi cụm**, không chỉ làm đồ thị đẹp hơn. Phải fit scaler trên **tập dữ liệu được phép dùng tại thời điểm thiết kế**, lưu lại scaler và transform cho dữ liệu sau bằng **cùng tham số**.

### 4.3. Khoảng cách khác nhau, khái niệm “giống nhau” khác nhau

| Độ đo/kỹ thuật | Khi nào hữu ích | Cảnh báo |
|---|---|---|
| Euclidean | Feature số liên tục, đã scale thích hợp | Nhạy với thang đo và outlier |
| Manhattan | Tổng sai khác tuyệt đối | Vẫn phụ thuộc scale và feature weighting |
| Cosine | Vector hành vi mà hướng tương đối quan trọng | Có thể bỏ qua magnitude, không mặc định hợp lý với recency |
| Gower hoặc mixed-type distance | Có cả số và danh mục | Cần kiểm cách mã hóa và trọng số từng loại |
| Latent representation | Dữ liệu hành vi nhiều chiều, sparse | Embedding khó giải thích, có thể mang bias |
| PCA | Nén các chiều tuyến tính, hỗ trợ chẩn đoán | Chỉ giữ biến thiên theo thiết kế, không đồng nghĩa ý nghĩa nghiệp vụ |
| UMAP/t-SNE | **Trực quan khám phá** cấu trúc | Khoảng cách và “đảo” trên ảnh 2D không chứng minh có các persona thật |

## 5. Thiết kế tập người và cửa sổ hành vi

### 5.1. Chốt một hàng trên mỗi đơn vị

Trong bài thực hành chính:

- **Grain:** một `user_id` duy nhất tại snapshot.
- **As-of:** cuối **30/11/2026**, giờ Việt Nam.
- **Population:** tài khoản production đủ điều kiện, không bot/internal; giả định có lịch sử đo đủ.
- **Feature window:** số tìm kiếm và số lần lưu listing trong **30 ngày trước snapshot**, booking trong **90 ngày**.
- **Recency:** số ngày kể từ lần **tìm kiếm hoặc lưu listing gần nhất**, chặn ở mức 90 ngày.
- **Quyền dữ liệu:** chỉ dùng thông tin có chính sách cho phép; dữ liệu mô phỏng không chứa PII.
- **Số lượng:** **120 tài khoản** được sinh bằng mã cố định.

**Số liệu hoạt động không mô tả động cơ.** Một khách không thuê 90 ngày có thể đang chờ tới mùa cần dùng thiết bị, đã chuyển sang hình thức thuê dài hạn, hoặc gặp vấn đề tracking; không mặc định “bỏ đi”.

### 5.2. Bốn feature đầu vào cụ thể

| Feature | Định nghĩa giả định | Những gì không suy ra được |
|---|---|---|
| `searches_30d` | Số logical `rental_search_submitted` trong 30 ngày | Chưa biết muốn thuê ngay, nhạy giá hay không |
| `saves_30d` | Số lần `rental_listing_saved` hợp lệ trong 30 ngày | Không đồng nghĩa thích tiết kiệm |
| `bookings_90d` | Số booking ID được xác nhận trong 90 ngày | Không tự chứng minh loyalty hoặc lifetime value |
| `recency_search_save_days` | Ngày từ lần search/save gần nhất, tối đa 90 | Không chứng minh churn nếu thiếu log hoặc nhu cầu chu kỳ |

Các biến khác đáng thử về mặt phân tích nhưng phải có lý do:

- Độ dài lịch sử tài khoản, **để đảm bảo exposure window tương đương**.
- Danh mục sản phẩm và vùng hoạt động nếu dữ liệu hợp lệ.
- Số lỗi checkout có thể là chỉ báo **friction**, không phải phẩm chất khách.
- Tần suất có hoạt động theo tuần, khả năng biến mất rồi quay lại.
- Kênh tuyển người, nhưng phải cân nhắc có nên **dùng để tạo cụm** hay chỉ dùng để **đánh giá sự khác biệt sau phân cụm**.

### 5.3. Không dùng feature tương lai hoặc outcome để “khám phá đúng”

Nếu mục đích là phân nhóm vào **30/11** để lên kế hoạch chăm sóc tháng 12, không được dùng:

- Booking được xác nhận **trong tháng 12**.
- Churn status cập nhật từ tháng 12 rồi gắn vào feature 30/11.
- Last activity tính tới 31/12.
- Giá thuê hoặc điều kiện sản phẩm chỉ có sau snapshot.

Đây là **target leakage/time travel**. Đôi khi dùng outcome tương lai để **đánh giá khả năng dự báo** của segment sau khi đã khóa model, nhưng không được dùng nó để fit hoặc sửa tên cụm rồi tuyên bố đã dự báo thành công một cách độc lập.

## 6. Missing data, người mới và cơ hội quan sát khác nhau

Một khách mới đăng ký 3 ngày có **0 booking_90d** không đồng nghĩa khách đã có tài khoản 2 năm nhưng **không thuê 90 ngày**. Cùng một số 0 mang lượng cơ hội quan sát khác nhau.

Trước khi cluster phải xác định:

1. **Eligibility:** account có tối thiểu 90 ngày có thể quan sát cho `bookings_90d`?
2. **Zero:** hệ thống xác nhận không có event, hay chưa có dữ liệu?
3. **Missing:** không có ID do chưa đăng nhập, mất SDK, offline hoặc consent?
4. **Censoring:** log chưa đủ ngày do ingestion lag?
5. **Rate denominator:** nếu chuẩn hóa theo ngày được quan sát, ngày đó có thật sự có tracking đầy đủ?
6. **Seasonality:** 30 ngày cuối tháng 11 so với tháng 12 có sự khác nhu cầu thuê không?

Ví dụ sau **giả định mọi user có ít nhất 120 ngày account age và nguồn ghi nhận đủ cửa sổ**. Khi triển khai thật, không tự điền 0 cho missing do pipeline hỏng. Có thể dùng **nhóm “không đủ dữ liệu để phân cụm”** với chính sách chăm sóc riêng; đây không phải một “persona” thấp giá trị.

### 6.1. Biến cấu trúc missing không thể dùng mean imputation tùy tiện

Với recency, người chưa từng search/save trong 90 ngày có thể:

- Đặt recency **capped at 90** và thêm cờ **no observed activity**, nếu đó là định nghĩa đã duyệt.
- Dùng một giá trị missing và thuật toán xử lý missing thích hợp.
- Loại khỏi bài toán phân nhóm này và phân tích nhóm chưa có dữ liệu riêng.

Điền median vào mọi missing sẽ làm những user **không có thông tin** trông giống khách trung bình có dữ liệu; nguy cơ ngụy tạo khoảng cách. Khi đổi imputation/eligibility, phải ghi **cluster model version** mới.

## 7. Ba tầng nhãn: ID thuật toán, mô tả thống kê và quyết định vận hành

Một cách quản trị minh bạch:

| Tầng | Ví dụ | Ai chịu trách nhiệm? |
|---|---|---|
| **Mã kỹ thuật** | `model_v1/cluster_02` | Data scientist/analytics engineering |
| **Mô tả quan sát được** | “Median tìm kiếm 30 ngày cao; median booking 90 ngày thấp so với toàn tập” | Analytics + business owner kiểm số liệu |
| **Giả thuyết cần kiểm** | “Có thể nhiều người đang so sánh lựa chọn” | Product research/experimentation |
| **Hành động được kiểm chứng** | “Thử hướng dẫn tìm lại listing đã xem, đo booking và complaint” | Product owner, privacy review, A/B |

Không nhảy thẳng từ **cluster_02** tới **“khách thiếu quyết đoán, gửi voucher 20%”**. Cụm không chứng minh họ có nhu cầu giảm giá, càng không chứng minh voucher giúp tăng booking đủ bù chi phí.

### 7.1. Viết tên mô tả tốt

Một nhãn hiển thị cho analyst có thể là:

> “Nhóm có tìm kiếm và lưu listing **cao hơn median của quần thể trong snapshot tháng 11**, trong khi booking 90 ngày **không nổi bật**; tên mô tả tạm thời, cần kiểm dữ liệu khi cập nhật model.”

Tránh biến nó thành thuộc tính dài hạn trên hồ sơ như “người đắn đo”, “người ít giá trị”, “khách trung thành bẩm sinh”. **Tên cụm nên mang hạn sử dụng, nguồn và version**, không gắn tính cách lên cá nhân.

### 7.2. Khi không nên đặt tên nào cả

Nếu:

- Hai cụm có phân phối feature chồng lấn mạnh.
- ARI/stability thấp khi thay seed, sample hoặc window.
- Các profile không khác có ý nghĩa thực tế.
- Kết quả quá nhạy với một outlier.
- Không có kế hoạch quyết định rõ ràng.

Hãy giữ **`cluster_00`** và bảng mô tả n/median/IQR, hoặc **không triển khai cluster**. Việc đặt tên “cho dễ nhớ” không phải lý do đủ để dựng một taxonomy cố định.

## 8. Kiểm độ phù hợp của mục đích phân cụm

Trước khi chạy, tự hỏi:

| Mục tiêu | Phân cụm có thể giúp? | Khi nào nên chọn cách khác? |
|---|---|---|
| Khám phá kiểu hình hành vi từ nhiều biến | Có, nếu model/feature ổn định | Nếu chỉ cần bảng tần suất và phân vị |
| Quyết định hiển thị hướng dẫn cho khách mới | Có thể dùng như nguồn giả thuyết | Nếu chỉ cần rule “chưa hoàn thành bước X” |
| Dự báo churn | Chỉ là một cách tạo feature | Nếu có outcome chuẩn, cân nhắc supervised model |
| Chứng minh discount làm khách thuê lại | **Không** | Randomized A/B hoặc causal design |
| Phát hiện gian lận | **Không đủ** từ cluster outlier | Quy trình chuyên biệt, đánh giá false positives |
| “Tìm 5 kiểu người bất biến” | **Không có bảo đảm** | Nghiên cứu định tính + validated taxonomy |
| Tính toán phân khúc marketing có governance | Có, sau kiểm bias/stability | Khi feature/identity/consent chưa tin cậy |

**Quyết định không phân cụm** có thể là lựa chọn phân tích trưởng thành. Nếu một rule đơn giản, minh bạch và đủ giá trị (ví dụ “chưa có booking sau 90 ngày quan sát”), nó có thể dễ kiểm toán hơn một phân hoạch phức tạp không ổn định.

## 9. Quy trình làm việc có kiểm soát

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh và quần thể"] --> B["Feature contract + cutoff + privacy"]
    B --> C["Dữ liệu snapshot đã QA, user-grain"]
    C --> D["Missing/outliers, transformations/scaling"]
    D --> E["So k, thuật toán, seed/feature sensitivity"]
    E --> F["Cluster assignment + boundary/uncertainty"]
    F --> G["Profile bằng n, median, IQR và baseline"]
    G --> H["Stability trên resample/time snapshots"]
    H --> I{"Ổn định, hữu ích,\nkhông gắn stereotype?"}
    I -->|Không| J["Giữ mã kỹ thuật / sửa bài toán / không triển khai"]
    I -->|Có| K["Profile card, model version, action hypothesis"]
    K --> L["A/B / external validation / drift & fairness monitoring"]
~~~

Trong quy trình này, **“đánh giá và quyết định” đến sau độ tin cậy của dữ liệu**, không để một biểu đồ t-SNE nhiều màu trở thành toàn bộ căn cứ.

## 10. Chuẩn bị thực hành: 120 tài khoản mô phỏng

Bộ code ở các mục sau tạo đúng **120 user ID**, dùng NumPy random generator với seed cố định để **tái lập cấu trúc đầu vào**, chứ không cung cấp “nhãn thật” của khách hàng.

Ba bộ tham số phát sinh **40 người mỗi bộ** nhằm tạo một số vùng hoạt động có thể khác nhau. **Không lưu mã của bộ tham số đó làm ground-truth persona** và không dùng nó trong feature matrix. Số cụm model trả về có thể khác khi đổi số K, phép đo hoặc seed.

| Bộ sinh dữ liệu (để tạo ví dụ) | Trung bình Poisson tìm kiếm 30d | Trung bình lần lưu 30d | Trung bình booking 90d |
|---|---:|---:|---:|
| Tình huống phát sinh A | 10 | 4,0 | 0,3 |
| Tình huống phát sinh B | 5 | 1,6 | 2,4 |
| Tình huống phát sinh C | 1,2 | 0,3 | 0,2 |

**Đây là tham số mô phỏng, không phải mô tả khách hàng thật**. Việc chủ ý tạo ba chế độ không chứng minh sản phẩm tự nhiên có ba persona. Phần sau chọn `k=3` để dạy kỹ thuật, đồng thời kiểm `k=2..6`; nếu dữ liệu thực chỉ có phổ liên tục, một phân hoạch K-means vẫn sẽ chia thành vài cụm dù không có ranh giới tự nhiên.

Feature `recency_search_save_days` trong mô phỏng được dựng **phù hợp với việc có hay không có search/save trong 30 ngày**: nếu có ít nhất một event thì 0–29 ngày; nếu không có thì 30–90 ngày. Recency là **ngày từ lần search/save**, không phải từ booking nên vẫn hợp lý nếu bookings_90d dương và searches_30d/saves_30d đều bằng 0.

**Lưu ý thực hành:** khi chạy nhiều đoạn mã, chạy các mục code **theo thứ tự** trong cùng notebook để các biến `df`, `FEATURES`, `X_scaled`, `model`, `labels` được tạo đúng. Không cần file đầu vào nào khác.

## 11. Sinh bảng 120 user bằng Python

Dữ liệu sinh này không chứa tiền, địa chỉ, tên khách, số điện thoại hay bất kỳ biến nhạy cảm nào. Mọi user có ít nhất **120 ngày tuổi tài khoản** để bốn cửa sổ 30/90 ngày có cơ hội được quan sát đầy đủ trong giả định học tập.

~~~python
import numpy as np
import pandas as pd

rng = np.random.default_rng(2026)

records = []
next_user_id = 1

# Mỗi tuple là ba trung bình Poisson:
# searches_30d, saves_30d, bookings_90d.
generator_settings = [
    (10.0, 4.0, 0.3),
    (5.0, 1.6, 2.4),
    (1.2, 0.3, 0.2),
]

for mean_search, mean_save, mean_booking in generator_settings:
    for _ in range(40):
        searches = int(rng.poisson(mean_search))
        saves = int(rng.poisson(mean_save))
        bookings = int(rng.poisson(mean_booking))

        # Recency là lần search/save gần nhất:
        # có sự kiện 30d => recency thuộc [0,29];
        # không có => thuộc [30,90].
        if searches + saves > 0:
            recency = int(rng.integers(0, 30))
        else:
            recency = int(rng.integers(30, 91))

        records.append({
            "user_id": f"u_{next_user_id:03d}",
            "searches_30d": searches,
            "saves_30d": saves,
            "bookings_90d": bookings,
            "recency_search_save_days": recency,
            "account_age_days": int(
                rng.integers(120, 361)
            ),
            "channel_at_signup": rng.choice(
                ["organic", "paid"],
                p=[0.55, 0.45],
            ),
        })
        next_user_id += 1

df = (
    pd.DataFrame(records)
    .sample(frac=1, random_state=7)
    .reset_index(drop=True)
)

FEATURES = [
    "searches_30d",
    "saves_30d",
    "bookings_90d",
    "recency_search_save_days",
]

assert len(df) == 120
assert df["user_id"].is_unique
assert df[FEATURES].notna().all().all()
assert (df[FEATURES] >= 0).all().all()
assert df["account_age_days"].min() >= 120
assert (df.loc[
    df["searches_30d"] + df["saves_30d"] > 0,
    "recency_search_save_days",
] < 30).all()

print(df.head(12).to_string(index=False))
~~~

**Điểm cần quan sát:** bảng chứa một user mỗi hàng; `channel_at_signup` và `account_age_days` chỉ dùng để kiểm population và profile sau này, **không nằm trong FEATURES**. Ba bộ tham số phát sinh đầu vào chỉ là thiết kế thí nghiệm giảng dạy, **không có một nhãn truth nào được gán cho 120 user**.

### 11.1. Tự kiểm dữ liệu trước khi fit

~~~python
print(df[FEATURES].describe().T)

print(
    df[FEATURES].corr(method="spearman")
)

print(
    df["channel_at_signup"].value_counts(
        dropna=False
    )
)

assert df["recency_search_save_days"].between(
    0, 90
).all()

# Mỗi account có đủ 90 ngày lịch sử theo
# GIẢ ĐỊNH mô phỏng, không phải kiểm data completeness thật.
assert (df["account_age_days"] >= 90).all()
~~~

**Với dữ liệu sản phẩm thật**, phải kiểm số ngày tracking thực sự có mặt, lỗi ID, missing của từng feature, biến có quá nhiều giá trị 0, outliers và cơ hội quan sát. `account_age_days >= 90` chỉ kiểm điều kiện **tuổi tài khoản**, không chứng minh logs đầy đủ hay mọi người có cùng khả năng dùng tính năng lưu listing.

## 12. Feature transformations và thang đo

K-means dùng khoảng cách Euclidean. Vì các feature đếm thường lệch phải, ví dụ áp `log1p` rồi `StandardScaler`:

~~~python
from sklearn.preprocessing import StandardScaler

X_logged = np.log1p(
    df[FEATURES].astype(float)
)

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X_logged)

assert X_scaled.shape == (120, 4)
assert np.isfinite(X_scaled).all()

# Lưu hai object khi triển khai:
# - thứ tự FEATURES, phép log1p
# - scaler đã fit (mean_, scale_)
print(
    "Mean of transformed features:",
    np.round(X_scaled.mean(axis=0), 5),
)
~~~

Giải thích:

- `log1p(x)=log(1+x)` áp được cho cả count 0.
- `StandardScaler` chuẩn hóa **trong tập fit**, không tự mang ý nghĩa thực tế cho khoảng cách một đơn vị.
- `bookings_90d` có cửa sổ 90 ngày, các biến tìm kiếm/lưu có cửa sổ 30 ngày; chúng đo **những khía cạnh khác nhau** và có thể cần cân nhắc trọng số.
- `recency_search_save_days` cao nghĩa thời gian lâu không hoạt động theo đúng event definition; không tự là “rủi ro churn thật”.
- Mô hình K-means được fit trên **dữ liệu đã transform**, tâm cụm trong không gian đó không thể đọc trực tiếp thành “5 lần booking” hoặc “12 ngày recency”.

### 12.1. Không tự xem StandardScaler là “công bằng giữa features”

Nếu `searches_30d` và `saves_30d` cùng biểu diễn mức chủ động trong ứng dụng và tương quan cao, cả hai có thể **gấp đôi sức nặng của activity** so với một feature booking. Mỗi feature có variance bằng 1 **không bảo đảm mỗi khía cạnh nghiệp vụ đóng góp bằng nhau**.

Một bài kiểm độ nhạy nên:

1. Chạy với cả bốn biến.
2. Chạy không có `saves_30d` hoặc thay bằng một composite đã định nghĩa.
3. So ARI/kích thước/profile của các phân hoạch.
4. Ghi rõ nếu tên cụm thay đổi khi đổi feature.
5. Xem liệu phân đoạn còn phục vụ quyết định sản phẩm.

### 12.2. Không fit preprocessing trên tương lai khi đánh giá theo thời gian

Nếu model được thiết kế cuối tháng 11 rồi kiểm retention tháng 12:

- **Fit scaler trên snapshot train hợp lệ**.
- **Transform snapshot đánh giá** bằng scaler đã fit.
- Nếu re-fit scaler bằng thông tin tháng 12 trước khi đo hiệu quả forecast, có thể vô tình dùng thông tin tương lai trong tiền xử lý hoặc làm ranh giới dịch chuyển.
- Trong production, đóng gói `FEATURES + transformations + scaler + model + version`; không chỉ lưu vector labels.

## 13. So số cụm: silhouette chỉ là một dấu hiệu

Trước khi gán tên kinh doanh, cần xem bài toán có cấu trúc đủ rõ không.

~~~python
from sklearn.cluster import KMeans
from sklearn.metrics import (
    silhouette_score,
    davies_bouldin_score,
)

candidates = []

for k in range(2, 7):
    fitted = KMeans(
        n_clusters=k,
        random_state=17,
        n_init=20,
        max_iter=300,
    )
    candidate_labels = fitted.fit_predict(X_scaled)
    sizes = pd.Series(
        candidate_labels
    ).value_counts()

    candidates.append({
        "k": k,
        "silhouette": float(
            silhouette_score(X_scaled, candidate_labels)
        ),
        "davies_bouldin": float(
            davies_bouldin_score(
                X_scaled, candidate_labels
            )
        ),
        "min_cluster_n": int(sizes.min()),
        "max_cluster_n": int(sizes.max()),
        "inertia": float(fitted.inertia_),
    })

comparison = pd.DataFrame(candidates)

print(
    comparison.sort_values(
        "silhouette", ascending=False
    ).to_string(index=False)
)
~~~

**Cách đọc đúng:**

- Silhouette đo mức một điểm **gần điểm cùng cụm so với cụm gần nhất khác**, dựa trên metric đã chọn. Cao hơn thường tốt hơn về **độ tách trên feature space**, không bảo đảm ý nghĩa nghiệp vụ.
- Davies–Bouldin thấp hơn thường thể hiện cụm gọn/tách tốt hơn theo công thức chỉ số, nhưng cũng **phụ thuộc hình học và metric**.
- Inertia giảm khi tăng số `k` trong K-means; chỉ nhìn inertia giảm không đủ để chọn `k`.
- Một giải pháp có silhouette cao nhưng tách **một nhóm 2 người cực trị** chưa chắc hữu ích cho chiến dịch.
- Các chỉ số nội bộ **không đánh giá động cơ người dùng, khả năng dự báo outcome, tính công bằng hay tác động can thiệp**.
- Không buộc kết quả phải đúng ba “loại khách” từ thiết kế bộ mô phỏng; nếu model gợi chọn 2 hoặc 4 cần xem lý do.

Ở phần tiếp theo, `k=3` là **lựa chọn minh họa để học**, không phải khẳng định ba cụm tối ưu. **Không bịa ra giá trị silhouette/DB index cụ thể** khi chưa thực thi code.

## 14. Fit K-means và giữ nhãn kỹ thuật

~~~python
chosen_k = 3

model = KMeans(
    n_clusters=chosen_k,
    random_state=17,
    n_init=20,
    max_iter=300,
)

labels = model.fit_predict(X_scaled)

df["segment_id"] = [
    f"model_v1/cluster_{int(v):02d}"
    for v in labels
]

assert len(labels) == len(df)
assert len(set(labels)) == chosen_k
assert df["segment_id"].nunique() == chosen_k

print(
    df["segment_id"].value_counts(
        dropna=False
    ).sort_index()
)

print(
    "Centroid positions (transformed units):",
    model.cluster_centers_,
)
~~~

**`model_v1/cluster_00` không phải loại người số 0.** Thứ tự ID được K-means quyết định, và `cluster_02` không có nghĩa nhóm thứ ba về “giá trị” hay “ưu tiên”.

### 14.1. Vì sao không gắn tên ngay sau fit?

Không nên làm:

~~~python
# SAI VỀ DIỄN GIẢI: chưa có căn cứ
# df["persona"] = df["segment_id"].map({
#     "model_v1/cluster_00": "người săn giá rẻ",
#     "model_v1/cluster_01": "khách trung thành",
#     "model_v1/cluster_02": "khách sắp rời bỏ",
# })
~~~

Đây là cách đặt tên không suy ra từ bốn feature. Để nói “nhạy giá”, cần đo tín hiệu liên quan **độ co giãn theo giá hoặc phản ứng giá** bằng thiết kế phù hợp; để gọi “trung thành”, cần định nghĩa **repeat behavior nhiều kỳ** và so với giá trị có ý nghĩa; để gọi “sắp rời bỏ”, cần **outcome theo dõi tương lai và đánh giá dự báo**, không chỉ dùng recency.

## 15. Profile từng cụm bằng n, median và IQR

K-means tối ưu **tâm trung bình trong không gian đã transform**, nhưng profile dùng cho business nên quay lại **đơn vị gốc** và cho biết phân phối, không chỉ một trung bình.

~~~python
def q25(s):
    return s.quantile(.25)


def q75(s):
    return s.quantile(.75)


profile = (
    df.groupby("segment_id")
    .agg(
        n=("user_id", "nunique"),
        searches_median=("searches_30d", "median"),
        searches_q25=("searches_30d", q25),
        searches_q75=("searches_30d", q75),
        saves_median=("saves_30d", "median"),
        saves_q25=("saves_30d", q25),
        saves_q75=("saves_30d", q75),
        bookings_median=("bookings_90d", "median"),
        bookings_q25=("bookings_90d", q25),
        bookings_q75=("bookings_90d", q75),
        recency_median=(
            "recency_search_save_days", "median"
        ),
        recency_q25=(
            "recency_search_save_days", q25
        ),
        recency_q75=(
            "recency_search_save_days", q75
        ),
    )
    .sort_index()
)

assert int(profile["n"].sum()) == 120
assert (profile["n"] > 0).all()

print("Overall baseline medians:")
print(df[FEATURES].median())

print("Profiles:")
print(profile.to_string())
~~~

**Các bước đọc profile:**

1. Kiểm **n cụm** và tỷ trọng % trên 120.
2. So median của từng feature với **median toàn cohort**, dùng đúng đơn vị.
3. Xem IQR: nếu hai cụm có khoảng tứ phân vị chồng lấn mạnh, tên “khác hẳn” có thể sai.
4. Xem giá trị cực trị và nhiều điểm có khoảng cách lớn tới tâm.
5. Không chỉ dựa vào một vài feature mà bỏ những feature mâu thuẫn mô tả.
6. Kiểm lần nữa điều kiện quality/eligibility theo từng cụm.
7. Tránh xếp cụm theo một “điểm tốt/xấu” tự chế khi không có hàm mục tiêu đã duyệt.

### 15.1. Câu mô tả cụm đạt yêu cầu

> “Trong snapshot dữ liệu mô phỏng 30/11/2026, cụm kỹ thuật `model_v1/cluster_XX` có n khách; median tìm kiếm 30 ngày là S, median booking 90 ngày là B, median recency là R. So với toàn cohort, S cao hơn/thấp hơn bao nhiêu. Đây là nhóm hành vi theo bốn feature được lựa chọn, không chứng minh động cơ giá hay mức độ trung thành.”

Ở đây **S, B, R và n phải điền từ output thực**. Không tự viết sẵn “cluster 0 = S cao” nếu chưa kiểm label mapping, vì nhãn số có thể hoán vị.

## 16. Khoảng cách tới tâm: ranh giới và độ bất định mô tả

Một K-means luôn gán mỗi quan sát cho **một tâm gần nhất** khi dùng `predict`, kể cả khi hai tâm gần như cách đều. Điều này là **hard assignment do thuật toán**, không bảo đảm “thuộc về persona A 100%”.

Một proxy dễ kiểm:

\[
q_i=
\frac{d_{(1),i}}{d_{(2),i}},
\]

với \(d_{(1)}\le d_{(2)}\) là khoảng cách tới tâm gần nhất và gần thứ hai. Nếu **q gần 1**, người ấy gần ranh giới giữa hai tâm theo khoảng cách được chọn. Nếu q nhỏ, điểm gần tâm gần nhất hơn rõ.

**q không phải xác suất phân cụm sai.** Không biến `q=0.9` thành “90% user không chắc chắn”.

~~~python
distances = model.transform(X_scaled)

ordered_distances = np.sort(
    distances, axis=1
)

df["nearest_distance"] = ordered_distances[:, 0]
df["next_distance"] = ordered_distances[:, 1]
df["boundary_ratio"] = (
    ordered_distances[:, 0]
    / (ordered_distances[:, 1] + 1e-12)
)

assert distances.shape == (120, chosen_k)
assert df["boundary_ratio"].between(0, 1).all()

# Chỉ lấy 10% giá trị tỷ lệ lớn nhất như một
# ưu tiên kiểm tra tương đối, KHÔNG là ngưỡng tự nhiên.
threshold = df["boundary_ratio"].quantile(.90)

df["boundary_review"] = (
    df["boundary_ratio"] >= threshold
)

print(
    df.sort_values(
        "boundary_ratio", ascending=False
    )[[
        "user_id",
        "segment_id",
        "boundary_ratio",
        "nearest_distance",
        "next_distance",
    ]].head(12).to_string(index=False)
)
~~~

Trong production:

- Ghi **mức gần ranh giới** riêng với cluster ID.
- Cân nhắc trải nghiệm không phụ thuộc một hard label đối với người nằm sát ranh giới.
- Tránh đưa ra quyết định ảnh hưởng lớn chỉ vì `cluster_02`.
- Nếu người dùng thay đổi nhẹ, có thể vượt biên giới; điều đó **không chứng minh thay tính cách**.

### 16.1. Một tỷ lệ khó chịu: nhãn cứng nhưng profile chồng lấn

Giả sử một người ở ngay đường phân chia hai nhóm sau khi chuẩn hóa. K-means buộc chọn một ID; trong dashboard, hai người rất gần nhau có thể ở **hai nhãn khác nhau**. Nếu marketing cấp quyền lợi mạnh cho một nhãn và từ chối nhãn kia, ta đang tạo một ranh giới quyết định **sắc nét hơn dữ liệu cho phép**. Cần xem **fairness, business rules, canary/holdout và fallback** cho trường hợp bất định.

## 17. So kết quả giữa random seeds mà không nhầm label switching

### 17.1. ARI bất biến trước hoán vị ID

~~~python
from sklearn.metrics import adjusted_rand_score

ref = np.array([0, 0, 1, 1, 2, 2])
swapped = np.array([2, 2, 0, 0, 1, 1])

assert np.isclose(
    adjusted_rand_score(ref, swapped), 1.0
)
assert not np.array_equal(ref, swapped)
~~~

Hai phân hoạch **giống hệt nhau** dù không có ID ở vị trí nào bằng ID cũ. Vì thế chỉ số “% user giữ nguyên cluster_id” khi refit mà chưa căn nhãn là **sai cách đo ổn định**.

### 17.2. Kiểm random seeds trên cùng feature space

~~~python
seed_rows = []

for seed in [5, 11, 23, 47, 73]:
    other = KMeans(
        n_clusters=chosen_k,
        random_state=seed,
        n_init=20,
    ).fit_predict(X_scaled)

    seed_rows.append({
        "seed": seed,
        "ari_to_reference": adjusted_rand_score(
            labels, other
        ),
        "n_clusters": len(set(other)),
    })

seed_stability = pd.DataFrame(seed_rows)

print(
    seed_stability.to_string(index=False)
)
~~~

**Khi ARI cao:** chỉ biết thuật toán cho phân hoạch khá giống trên **cùng tập dữ liệu, cùng features, cùng k** với seed khác. Chưa chứng minh mô hình **ổn định theo thời gian**, có thể ngoại suy cho khách mới, có giá trị kinh doanh hoặc không chịu bias.

**Khi ARI thấp:** có thể do K-means rơi vào các local optimum khác nhau hoặc ranh giới không rõ; điều tra khởi tạo, n_init, độ chồng lấn, outlier, metric và số cụm. Không “chọn seed ra profile đẹp” mà bỏ qua sự bất ổn.

## 18. Resampling stability: kiểm khi thành phần mẫu thay đổi

Một phân hoạch có thể nhìn ổn định theo seed, nhưng nếu bỏ 10% user hoặc lấy bootstrap, tâm cụm có thể dịch chuyển. Cần thử lại **cả preprocessing và model** khi kiểm sample sensitivity.

~~~python
bootstrap_rng = np.random.default_rng(909)
boot_rows = []

for replicate in range(20):
    sampled_idx = bootstrap_rng.choice(
        len(df), size=len(df), replace=True
    )
    sampled = df.iloc[sampled_idx]

    # Fit lại preprocessing CHỈ trong bootstrap sample.
    b_scaler = StandardScaler()
    b_X = b_scaler.fit_transform(
        np.log1p(sampled[FEATURES].astype(float))
    )

    b_model = KMeans(
        n_clusters=chosen_k,
        random_state=17 + replicate,
        n_init=20,
    )
    b_model.fit(b_X)

    # Đánh giá trên CÙNG 120 đối tượng gốc,
    # để ARI có cùng đơn vị so sánh.
    full_with_boot_scaler = b_scaler.transform(
        np.log1p(df[FEATURES].astype(float))
    )
    b_labels_on_full = b_model.predict(
        full_with_boot_scaler
    )

    boot_rows.append({
        "replicate": replicate,
        "ari_to_reference": adjusted_rand_score(
            labels, b_labels_on_full
        ),
    })

bootstrap_stability = pd.DataFrame(boot_rows)

print(
    bootstrap_stability[
        "ari_to_reference"
    ].describe()
)
~~~

**Diễn giải đúng:** đây là **proxy sensitivity** của pipeline khi mẫu được lấy lại có hoàn lại. Việc đánh giá trên tập gốc và so với reference model cùng tập khiến kết quả **không phải đánh giá độc lập ngoài mẫu**. Bootstrap có thể nhạy với phân bố, số bản ghi trùng và thuật toán fit. Không nhận ARI trung bình là “xác suất cluster đúng”.

Để đánh giá khả năng mở rộng, cần thêm:

- Sample mới **ngoài thời gian huấn luyện**.
- Cohort theo địa lý/kênh/platform khác.
- Kiểm drift feature và tốc độ đổi label.
- Đánh giá giá trị hành động bằng holdout hoặc thử nghiệm.
- Chính sách xử lý user không đủ coverage.

## 19. Một outlier có thể đổi ranh giới của rất nhiều người

K-means tối ưu bình phương khoảng cách nên những điểm cực trị có thể kéo tâm mạnh, dù `log1p` đã nén phần nào. Ta thử một trường hợp giả định **chỉ để kiểm độ nhạy**, không phải sửa source.

~~~python
perturbed = df.copy(deep=True)

target_user = df.loc[0, "user_id"]

perturbed.loc[
    perturbed["user_id"].eq(target_user),
    "searches_30d",
] = 500

perturbed_X = StandardScaler().fit_transform(
    np.log1p(perturbed[FEATURES].astype(float))
)

perturbed_labels = KMeans(
    n_clusters=chosen_k,
    random_state=17,
    n_init=20,
).fit_predict(perturbed_X)

not_target = ~df["user_id"].eq(
    target_user
).to_numpy()

ari_other_119 = adjusted_rand_score(
    labels[not_target],
    perturbed_labels[not_target],
)

print(
    "ARI among other 119 after one extreme point:",
    ari_other_119,
)
~~~

**Mục tiêu không phải ép ARI xuống một số cụ thể.** Đầu ra khi chạy cho biết liệu cách nhóm 119 user còn lại có nhạy với một giá trị cực trị không. Thử thêm winsorization có căn cứ, RobustScaler, thay k, thuật toán khác và kiểm integrity nguồn. **Không tự xóa user thật chỉ vì họ xa tâm**, nhất là khi outlier có thể là hành vi giá trị cao hoặc một lỗi tracking cần sửa.

## 20. Phân cụm xác suất và “noise” không giải quyết tự động vấn đề tên nhãn

### 20.1. Gaussian Mixture: responsibilities có điều kiện mô hình

Với GaussianMixture, output `predict_proba` cho responsibility theo **mô hình mixture Gaussian đã fit**. Nó hữu ích để thấy mức phân công mơ hồ, nhưng **không là xác suất một người thuộc loại tính cách thực sự**.

~~~python
from sklearn.mixture import GaussianMixture

gmm = GaussianMixture(
    n_components=3,
    covariance_type="full",
    reg_covar=1e-5,
    random_state=17,
    n_init=5,
)

gmm.fit(X_scaled)

responsibilities = gmm.predict_proba(
    X_scaled
)

assert responsibilities.shape == (120, 3)
assert np.allclose(
    responsibilities.sum(axis=1), 1.0
)

max_responsibility = (
    responsibilities.max(axis=1)
)

print(
    pd.Series(
        max_responsibility,
        name="max_model_responsibility",
    ).describe()
)
~~~

**Không so trực tiếp “GMM component 0” với “K-means cluster 0”** như cùng một thực thể. Cần đối chiếu phân hoạch/profile vì số ID của hai thuật toán đều tùy ý. Responsibilities cũng phụ thuộc assumptions về phân phối và số components; mô hình sai vẫn có thể đưa xác suất rất gần 1.

### 20.2. DBSCAN: noise label không phải “khách bất thường nguy hiểm”

~~~python
from sklearn.cluster import DBSCAN

density_labels = DBSCAN(
    eps=0.9,
    min_samples=5,
).fit_predict(X_scaled)

print(
    "DBSCAN label counts:",
    pd.Series(density_labels).value_counts()
)
~~~

Trong DBSCAN, nhãn `-1` nghĩa **điểm không được gán cho cụm mật độ** dưới eps/min_samples/metric đang chọn. Không gọi chúng là gian lận, spam hoặc “khách đáng nghi”. Có thể không có cụm nào hoặc nhiều điểm noise nếu eps không phù hợp; cần hiệu chỉnh theo mục đích và phân bố, không mong một số “loại khách” cố định.

### 20.3. Vì sao hai thuật toán khác nhau có thể đều hợp lệ?

K-means ưu tiên cụm quanh các tâm, DBSCAN tìm vùng mật độ, GaussianMixture giả định mixture Gaussian. Nếu dữ liệu là **phổ liên tục** hoặc có cấu trúc mật độ không tròn, mỗi thuật toán kể một câu chuyện khác. Chọn thuật toán theo **câu hỏi và cấu trúc dữ liệu**, không theo câu chuyện marketing nghe hấp dẫn.

## 21. Trực quan 2D: dùng để nhìn, không dùng để chứng minh persona

~~~python
import matplotlib.pyplot as plt
from sklearn.decomposition import PCA

projection = PCA(
    n_components=2,
    random_state=17,
).fit_transform(X_scaled)

fig, ax = plt.subplots(figsize=(8, 5))

ax.scatter(
    projection[:, 0],
    projection[:, 1],
    c=labels,
    alpha=0.75,
    s=24,
)

ax.set_xlabel("PCA component 1")
ax.set_ylabel("PCA component 2")
ax.set_title(
    "Cluster IDs trong hình chiếu PCA — mô phỏng"
)

plt.tight_layout()
plt.show()
~~~

**Cảnh báo khi đọc:** PCA chỉ hiển thị hai trục biểu diễn phần biến thiên nhất định của **bốn chiều đã scale**. Hai điểm gần nhau trong hình 2D không nhất thiết gần ở đủ bốn chiều; “các đảo màu” không tự chứng minh tính cách tách biệt. Với UMAP/t-SNE, khoảng cách toàn cục và hình dạng đảo còn có thêm các giả định của phép chiếu.

Đặt cạnh hình **bảng feature profile, n, IQR, độ ổn định và ngữ nghĩa feature** thay vì dùng ảnh PCA làm bằng chứng duy nhất.

## 22. External validation: dùng outcome độc lập theo thời gian

Nếu mục tiêu business là hiểu nhóm có sự khác biệt về booking sau snapshot, cần kiểm trên dữ liệu **không dùng để fit hoặc chọn tên cluster**.

Ví dụ thiết kế:

1. **Fit** model v1 trên feature snapshot **30/11/2026**, cắt mọi feature trước hoặc tại as-of.
2. **Freeze** preprocessing/labels/model trước khi xem tháng 12.
3. Truy xuất outcome **booking confirmed trong tháng 12** từ nguồn server được kiểm, hoặc retention có định nghĩa được duyệt.
4. Join outcome theo `user_id`, không dùng thứ hạng/kết quả tương lai để đổi nhóm của người trong snapshot 30/11.
5. Báo `n` từng cluster, numerator/denominator, CI và mức missing/censoring; kiểm overlap về cơ hội nhận booking.
6. Kiểm theo tuần/cohort/platform, giá/nguồn acquisition, mùa vụ và logging.
7. **Phân biệt phân nhóm hữu ích để dự báo** với **tác động của hành động**; chênh outcome không chứng minh membership gây booking.

### 22.1. Một bảng đánh giá chỉ được điền khi có outcome thật

| Mã cluster v1 | Số user tại as-of | Outcome tháng sau | Điểm cần kiểm |
|---|---:|---|---|
| `model_v1/cluster_00` | Từ code profile | Từ dữ liệu hậu snapshot | Cohort maturity, sample, source |
| `model_v1/cluster_01` | Từ code profile | Từ dữ liệu hậu snapshot | Chênh channel/platform |
| `model_v1/cluster_02` | Từ code profile | Từ dữ liệu hậu snapshot | CI, count nhỏ, drift |

**Không điền outcome giả** rồi nói đó là bằng chứng validate hành vi sản phẩm. Khi chưa có hậu kiểm tháng 12 hoặc snapshot chưa trưởng thành, ghi **“chưa đủ dữ liệu”**.

### 22.2. Không tái huấn luyện bằng outcome rồi gọi là unsupervised validation

Nếu chọn k, feature weights, mapping nhãn hay model vì thấy cluster nào có retention tương lai tốt nhất **trên chính dữ liệu tháng 12**, rồi báo độ phân biệt outcome tháng 12 là validation độc lập, đó là **data snooping/selection bias**. Cần **holdout mới sau lựa chọn** hoặc cross-validation có cấu trúc thời gian phù hợp.

## 23. Thay đổi theo thời gian: khách đổi hành vi không có nghĩa đổi bản sắc

Khi chạy clustering trên snapshot tháng 11 và tháng 12, có **hai loại chuyển động khác nhau**:

1. **Người thay đổi feature:** tìm kiếm nhiều hơn, có booking mới, thời gian recency thay đổi. Với model **đóng băng**, cluster assignment có thể đổi.
2. **Mô hình thay đổi:** scaler/tâm cụm/k/feature/window được re-fit. Ngay cả user có feature y hệt có thể bị đổi nhãn vì ranh giới đổi.

Nếu muốn đo **hành vi user thay đổi**, nên giữ mô hình v1 cố định khi so tháng 11 và tháng 12, và ghi rõ schema/features/horizon tương đương.

### 23.1. Minh họa re-score trên model v1 đã đóng băng

~~~python
later = df.copy(deep=True)

# Minh họa: một user tìm kiếm thêm trong snapshot sau.
# Đây không phải một bản snapshot tháng 12 đầy đủ.
example_user_id = df.loc[0, "user_id"]

later.loc[
    later["user_id"].eq(example_user_id),
    "searches_30d",
] += 8

later.loc[
    later["user_id"].eq(example_user_id),
    "recency_search_save_days",
] = 2

later_X = scaler.transform(
    np.log1p(later[FEATURES].astype(float))
)

later_labels = model.predict(later_X)

changed = (
    pd.DataFrame({
        "user_id": df["user_id"],
        "before_cluster": labels,
        "after_cluster": later_labels,
    })
)

changed["moved_cluster"] = (
    changed["before_cluster"]
    != changed["after_cluster"]
)

print(
    changed.loc[
        changed["user_id"].eq(example_user_id)
    ].to_string(index=False)
)
~~~

Ví dụ chỉ biến đổi **một vài feature của một người**, không phải mô phỏng đầy đủ xu hướng toàn hệ thống, nên không dùng để suy distribution drift thực tế. Nếu label đổi, chỉ nói **vị trí trong không gian feature** đã đổi; nếu không đổi, cũng không chứng minh hành vi không đổi.

### 23.2. Khi bắt buộc phải refit: cần mapping và versioning

Nếu refit mỗi quý:

- Lưu model v1 và v2, data cutoff, feature definitions, training sample và preprocessing.
- Đối chiếu cùng một tập user có dữ liệu hợp lệ bằng ARI và overlap table.
- Có thể **căn nhãn bằng maximum overlap** để hỗ trợ đọc migration, nhưng không ép các cụm khác bản chất phải thành “cùng persona”.
- Nếu `k` khác nhau, có split/merge; trình bày **transition matrix** và lý do, không đặt lại ID cũ một cách âm thầm.
- Giữ khả năng tái lập kết quả từng kỳ và hệ thống downstream biết **model_version** đi kèm segment_id.

### 23.3. Công thức ma trận chuyển cụm

Với user có trong hai snapshot và cùng định nghĩa identity:

\[
T_{ab}=
\#\{i:\ \mathrm{cluster}_{t}(i)=a,\
\mathrm{cluster}_{t+1}(i)=b\}.
\]

Ma trận `T` không tự tách được **hành vi thay đổi** khỏi **model ranh giới thay đổi** nếu cả hai cùng thay. Muốn biết đóng góp, tính transition theo **frozen model** rồi so riêng re-fit model.

## 24. Quản trị phiên bản nhãn và quyết định

Một label được đưa vào dashboard/CRM không chỉ là số nguyên.

**Đề xuất schema minh họa:**

~~~yaml
segment_assignment:
  user_id: "u_023"
  segment_id: "model_v1/cluster_01"
  model_version: "v1"
  feature_snapshot_as_of: "2026-11-30"
  timezone: "Asia/Ho_Chi_Minh"
  distance_proxy: 0.84
  assignment_source: "kmeans_v1"
  business_description_version: "draft_01"
  expires_at: "2027-01-01"
~~~

Đây là **mẫu metadata minh họa**, không phải file cần ghi hoặc schema thực đang chạy. `distance_proxy` không phải xác suất thật; trong sản phẩm có thể lưu trạng thái review/thông tin chất lượng thay vì một proxy đơn giản. Hạn dùng `expires_at` cần theo chính sách sản phẩm, không có giá trị tự nhiên cố định.

### 24.1. Cluster profile card

Mỗi cụm trước khi được dùng cho quyết định cần một **phiếu mô tả**:

| Trường | Nội dung cần có |
|---|---|
| ID và version | `model_v1/cluster_XX` |
| Snapshot | As-of, timezone, cửa sổ hành vi, ngày dữ liệu hoàn thiện |
| Quần thể | Cách chọn user, loại trừ, coverage và identity |
| n và tỷ trọng | Người duy nhất, % trên population |
| Feature profile | Median, IQR, cực trị, so với baseline |
| Ambiguity | Boundary distance, overlapping distributions |
| Stability | ARI seed/resampling/cohort và phạm vi đánh giá |
| External outcomes | Có/không, time-window, không dùng fit |
| Các giả thuyết | Nhu cầu/UX có thể giải thích, **chưa chứng minh** |
| Không được suy ra | Loyalty, price sensitivity, fraud, churn chắc chắn |
| Hành động thử nghiệm | Câu hỏi A/B cụ thể, guardrails và owner |
| Quản trị | Quyền truy cập, độ nhạy dữ liệu, expiry/refit policy |

Dòng “**không được suy ra**” không phải trang trí; nó giúp người đọc không biến mô tả thống kê thành phán xét cá nhân.

## 25. Khi nhóm được mô tả đúng nhưng cá nhân vẫn có thể khác

Một profile có median tìm kiếm cao **không có nghĩa mọi user trong cụm tìm kiếm cao**. Có thể:

- Median cao nhưng IQR rất rộng.
- Một số người chỉ tạo một sự kiện và nằm gần ranh giới.
- Một người dùng thiết bị khác khiến feature được ghi nhận không đầy đủ.
- Một nhóm bao gồm cả khách mới và khách lâu năm dù đã đặt ngưỡng account age.
- Một người có nhiều booking vì quản lý thuê cho cả nhóm, không phải “sử dụng nhiều cho cá nhân”.

**Đây là vấn đề suy diễn từ nhóm sang cá nhân (ecological fallacy)**: thuộc tính thống kê của một nhóm không mô tả chắc chắn từng thành viên. Kể cả khi một outcome tương lai có tỷ lệ cao hơn ở một cụm, điều đó cũng không có nghĩa mọi thành viên cụm đó chắc chắn sẽ có outcome.

### 25.1. Không gọi cụm là “bản sắc”

Ví dụ các phát biểu nên tránh:

- “Người này là một khách trung thành kiểu 1.”
- “Khách số 2 sẽ bỏ đi.”
- “Người thuộc cluster 0 chắc chắn nhạy giá.”
- “Cluster 1 là nhóm dễ bị thuyết phục nên có thể gửi nhiều push.”
- “Cluster noise là hành vi đáng nghi.”

Phiên bản thận trọng:

- “Ở **snapshot này**, user được mô hình v1 gán vào vùng feature có median booking cao hơn baseline.”
- “Tỷ lệ hoạt động 30 ngày sau của **nhóm đó** cần được xác minh trên cohort mới; không là dự báo chắc chắn cho từng user.”
- “Một số người gần ranh giới, nên assignment có thể đổi nếu số lần tìm kiếm thay đổi nhẹ.”
- “Có thể thử một cách điều hướng phù hợp nhưng không ép và không làm giảm quyền lợi của người dùng chỉ vì ID cụm.”

### 25.2. Không dùng cùng mô hình để vừa khám phá vừa “chứng minh” ý nghĩa

Nếu người phân tích:

1. Fit cụm bằng `searches_30d`, `saves_30d`.
2. Thấy cụm A có nhiều search/save.
3. Công bố “phát hiện có các nhóm khác nhau về search/save”.

Đó là **đọc lại chính các feature đã dùng để tối ưu**, không phải **external validation độc lập**. Điều này vẫn hữu ích để hiểu model, nhưng không nên trình bày là phát hiện dự báo hoặc bằng chứng kinh doanh mới.

Một phát hiện vượt ra ngoài feature fit cần chỉ số độc lập **không lộ vào quá trình chọn feature/k**, đo đúng thời gian và có holdout/replication nếu cần suy luận.

## 26. Quyền riêng tư, fairness và nguy cơ nhãn gây hại

### 26.1. Nhóm hành vi có thể mang proxy của những thuộc tính không được phép dùng

Ngay cả khi không đưa các trường nhạy cảm vào model, các biến như:

- Khu vực địa lý.
- Thiết bị/phiên bản app.
- Thời điểm truy cập.
- Giá trị giao dịch.
- Loại sản phẩm hoặc khả năng thanh toán.

có thể tương quan với **điều kiện kinh tế, khả năng tiếp cận công nghệ hoặc những thuộc tính được bảo vệ**. Một mô hình chỉ dùng hành vi vẫn có thể tạo ra hiệu ứng bất lợi khi gắn với chính sách vận hành.

Cần xem:

- Người dùng ở nhóm nào **không có cơ hội ghi nhận event** do lỗi mạng/phiên bản app?
- Có nhóm nào bị **giảm quyền truy cập hoặc tăng giá** chỉ vì cluster?
- Những quy tắc marketing có làm người dùng bị spam, xâm phạm riêng tư hoặc cảm thấy bị theo dõi?
- Có khác biệt chất lượng dịch vụ/booking/supply theo vùng hoặc device?
- Một label “giá trị thấp” có làm đội hỗ trợ ưu tiên bỏ qua người cần hỗ trợ?
- Việc clustering nhằm mục đích này có **căn cứ pháp lý, consent và data minimization** phù hợp không?

**Phân cụm không tự là quyết định công bằng.** Cần đánh giá cả **đầu vào, kết quả phân nhóm, hành động downstream và tác động thực tế**.

### 26.2. Những hành động không nên giao cho cluster ID làm trọng tài duy nhất

- Từ chối quyền thuê, điều kiện thanh toán hoặc hỗ trợ quan trọng.
- Gán mức giá bất lợi không có căn cứ hợp lệ.
- Nghi ngờ gian lận chỉ vì điểm xa tâm.
- Phân loại tính cách/tình trạng sức khỏe, nhu cầu tài chính hay khả năng chi trả từ vài event.
- Gửi thông điệp mang định kiến như “Bạn là khách kém trung thành”.

Trong các tình huống có hệ quả đáng kể, cần rule/policy hợp pháp, giải thích được, kiểm định độc lập và con người giám sát theo yêu cầu nghiệp vụ. **Không lấy tên persona do analyst bịa ra làm dữ kiện để hạn chế người dùng**.

### 26.3. Bảo mật và giới hạn sử dụng

- Chỉ lưu những feature đủ cần thiết cho mục đích đã được duyệt.
- Không thêm email, số điện thoại, địa chỉ nhà hoặc payment tokens vào bảng clustering nếu không cần.
- Quản lý retention period, deletion requests, access controls, audit logs.
- Không xuất hàng loạt raw user ID vào slide; trình bày **n và thống kê tổng hợp**, tuân theo ngưỡng bảo mật khi nhóm quá nhỏ.
- ID được hash vẫn có thể là dữ liệu cá nhân nếu có thể liên kết lại.
- Khi dữ liệu cá nhân bị xóa, xử lý các assignment/cache downstream theo policy.

## 27. Từ phân cụm tới khuyến nghị có thể kiểm chứng

Một lỗi logic quan trọng: “Nhóm A có số booking thấp, vậy gửi coupon cho A sẽ tăng booking.” **Không có phép suy nhân quả đó** từ clustering.

Clustering giúp **xác định tập người theo hành vi đã đo**; tác động của một hành động vẫn cần thiết kế kiểm chứng.

### 27.1. Câu hỏi hợp lệ cho thử nghiệm

Giả thuyết sản phẩm: “Với nhóm khách có nhiều tìm kiếm nhưng ít booking được ghi nhận, một hướng dẫn tìm lại các listing phù hợp giúp tăng tỷ lệ bắt đầu checkout mà không tăng phàn nàn.”

Một A/B test minh họa:

1. **Eligibility:** được xác định theo một **snapshot trước randomization**; dùng model/feature version đóng băng.
2. **Randomization unit:** `user_id`, variant cố định.
3. **Treatment:** gợi ý điều hướng hữu ích, không ép, không tùy tiện giảm quyền lợi.
4. **Control:** trải nghiệm hiện tại.
5. **Primary metric:** tỷ lệ bắt đầu checkout trong horizon được chốt, đếm unique eligible users.
6. **Secondary outcomes:** booking confirmed, time-to-booking, return engagement.
7. **Guardrails:** error rate, complaint, unsubscribe, trải nghiệm, chi phí và privacy.
8. **MDE/power/alpha:** chốt trước, bảo đảm đủ người trong nhóm; có kế hoạch khi n nhỏ.
9. **Analysis:** **intention-to-treat (ITT)** theo assignment, không chọn chỉ những user tương tác với gợi ý.
10. **Multiplicities:** nếu kiểm nhiều cụm/subgroup/outcomes, quản trị số phép thử.

Thí nghiệm có thể hỗ trợ kết luận về **tác động của gợi ý trong quần thể đã randomize**. Nó **không chứng minh cluster là một kiểu người vĩnh viễn**, và không cho phép suy rộng tới những người ngoài eligibility.

### 27.2. Subgroup effect cần một phép kiểm riêng

Giả sử tính hiệu ứng trong từng cụm:

\[
\widehat{\Delta}_c=
\widehat P(Y=1\mid Z=1,C=c)
-\widehat P(Y=1\mid Z=0,C=c),
\]

với `Z` là assignment treatment và `C` là cụm đo **trước randomization**.

Nếu thấy hiệu ứng +3 pp trong cụm A, +1 pp trong cụm B, không có nghĩa **tác động khác biệt giữa A và B đã được chứng minh**. Cần ước lượng/kiểm **interaction hoặc difference-in-effects**, xem CI, cỡ mẫu và multiplicity. Không so “p-value của A nhỏ, p-value của B lớn” rồi kết luận hai hiệu ứng khác nhau.

### 27.3. Tránh segmentation bằng biến hậu treatment

Nếu làm lại clustering **sau treatment** bằng những feature mà treatment đã tác động, rồi so retention của “cùng cluster_id” giữa variants, sẽ gặp **post-treatment selection**: hai nhóm có thể không còn cùng composition do can thiệp.

Đối với primary ITT và subgroup đã lên kế hoạch, **khóa segment tại baseline trước randomization**. Phân tích cluster migration sau treatment có thể là secondary diagnostic, nhưng không thay được primary causal estimand.

## 28. Triển khai phân khúc: chính sách cho nhóm thiếu dữ liệu và đổi hành vi

Một hệ thống phân đoạn thực tế cần giải quyết bốn trường hợp:

| Trường hợp | Không nên làm | Chính sách rõ ràng hơn |
|---|---|---|
| User không đủ 90 ngày lịch sử | Ép vào “khách ít giá trị” | Gắn `insufficient_history`, mô hình/rule riêng nếu có căn cứ |
| User thiếu dữ liệu do SDK hoặc consent | Điền 0 rồi xếp “inactive” | Đánh dấu **unknown/missing**, xử lý theo policy |
| User sát ranh giới | Tuyên bố nhãn chắc chắn | Giữ boundary proxy và phương án fallback an toàn |
| User đổi cluster theo snapshot | Suy đổi tính cách | Ghi **behavioral state transition** và model_version |

### 28.1. Các tầng vận hành nên tách biệt

**Tầng quan sát:** các feature được tạo đúng window và identity.

**Tầng mô hình:** cluster ID kỹ thuật, preprocessing version, distance/ambiguity và timestamp.

**Tầng diễn giải:** profile card đã được review, hạn chế không được suy ra.

**Tầng quyết định:** eligibility cho hành động đã phê duyệt, kiểm tra fairness/privacy và guardrails.

**Tầng đánh giá:** A/B hoặc external validation phù hợp với business decision.

Giữ tách tầng giúp thay model mà không vô tình thay chính sách người dùng; cũng giúp kiểm toán trường hợp khi quyết định downstream bị sai.

### 28.2. Khi một người chuyển nhóm

Không viết “hôm nay là khách trung thành, tháng sau là khách sắp bỏ đi” chỉ vì một ID đổi. Cần biết:

- Feature nào thật sự thay đổi?
- Cửa sổ 30/90 ngày có dịch chuyển qua mùa vụ hoặc booking đặc biệt không?
- Scaler và tâm cụm còn là bản cũ hay đã refit?
- Số lần di chuyển có tập trung ở người boundary không?
- Có mất event trong kỳ sau?
- Assignment đã được so trên **cùng user identity** chưa?
- Tần suất làm mới model có phù hợp nhịp sản phẩm không?

Một biến state ngắn hạn có thể thay đổi mà không nói gì về **bản sắc** hay khả năng lâu dài của người dùng.

## 29. Dashboard mô tả cụm không biến thành bảng xếp hạng con người

### 29.1. Cấu trúc dashboard đề xuất

| Khối | Phải hiển thị | Vì sao |
|---|---|---|
| Quần thể | 120 user mô phỏng, as-of, eligibility, coverage | Biết mẫu số |
| Phiên bản | model v1, k=3, feature window, scaler | Không nhầm các lần chạy |
| Phân bổ | n và % cho từng `cluster_XX` | Thấy nhóm rất nhỏ/lệch |
| Profile | Median/IQR mỗi feature ở **đơn vị gốc** + median toàn cohort | Không nhìn mỗi tâm đã scale |
| Ambiguity | Boundary ratio phân phối theo cụm | Hard label không đồng nghĩa chắc chắn |
| Stability | Seed/bootstrap ARI, outlier sensitivity | Biết mô hình có phụ thuộc lựa chọn kỹ thuật |
| Time/drift | Feature distribution, frozen-model transitions | Phân biệt hành vi đổi vs model đổi |
| External check | Outcome chưa được dùng để fit, có mẫu số và horizon | Không dùng in-sample geometry làm validation duy nhất |
| Business use | Giả thuyết và thử nghiệm, không ghi causal uplift chưa có | Tránh hành động theo stereotype |
| Quality/privacy | Missing, SDK/identity coverage, minimum cell size | Giới hạn tin cậy và bảo mật |

### 29.2. Hình dễ đọc: boxplot một feature theo cluster

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9, 4.8))

df.boxplot(
    column="searches_30d",
    by="segment_id",
    ax=ax,
    rot=20,
)

ax.set_xlabel("Cluster ID kỹ thuật, model_v1")
ax.set_ylabel("Số tìm kiếm hợp lệ trong 30 ngày")
ax.set_title(
    "Phân phối tìm kiếm của các cụm, dữ liệu mô phỏng"
)

fig.suptitle("")
plt.tight_layout()
plt.show()
~~~

Boxplot cho thấy **median, spread, outliers** và mức chồng lấn giữa các cụm. Nó không chứng minh có “ba kiểu khách tìm kiếm” thật, vì feature tìm kiếm **đã được dùng để tạo cụm**.

### 29.3. Distribution theo kênh không dùng trong model fit

~~~python
channel_mix = pd.crosstab(
    df["segment_id"],
    df["channel_at_signup"],
    normalize="index",
)

print(channel_mix)
~~~

Vì `channel_at_signup` **không** vào FEATURES, bảng là một phép mô tả bên ngoài tập feature clustering. Nhưng cùng một thuộc tính có thể ảnh hưởng hành vi ghi nhận và quần thể; chênh mix **không chứng minh kênh gây ra cluster** hoặc cluster gây ra conversion. Tỷ lệ này cũng có nhiễu vì kênh được sinh ngẫu nhiên cho bài tập.

### 29.4. Không vẽ bảng điểm “khách tốt và khách xấu”

Một funnel hoặc bảng có thể sắp cụm theo median bookings, nhưng đừng tô nhãn “tốt/xấu”. Một người có ít booking do chỉ cần thuê một lần có thể **hài lòng hơn** người phải đặt nhiều lần vì lỗi quy trình. **Business value** cần được đo bằng outcome và mục tiêu đã định, không tự là “số booking càng lớn càng tốt trong mọi hoàn cảnh”.

## 30. Checklist quyết định: cluster có đủ điều kiện đem dùng?

Một quyết định công bố/triển khai nên qua từng câu hỏi:

| Câu hỏi kiểm tra | Nếu chưa đạt | Nếu đạt |
|---|---|---|
| Feature và population có hợp đồng đo ổn định? | Sửa tracking/eligibility | Tiếp |
| Dữ liệu có đủ lịch sử, ID và consent? | Ghi unknown hoặc loại có báo cáo | Tiếp |
| Scaling/k/algorithm được so có lý do? | Chạy sensitivity, không tự đặt tên | Tiếp |
| Profile có khác về điều có thể quan sát? | Không ép taxonomy | Tiếp |
| Clusters có ổn định seed/sample/time? | Chỉ dùng exploratory | Tiếp |
| Boundary và các cell n nhỏ được xử lý? | Tạo fallback, review | Tiếp |
| Tên mô tả không suy diễn tính cách? | Viết lại profile card | Tiếp |
| Có external validation phù hợp câu hỏi? | Gắn nhãn chưa kiểm chứng | Tiếp |
| Hành động downstream có privacy/fairness review? | Chưa triển khai | Tiếp |
| Có đo incremental value/guardrails? | Thử nghiệm trước | Mới cân nhắc rollout |

**Không cần đủ mọi thứ để trình bày một phân tích khám phá**, nhưng không được bỏ qua điều kiện quan trọng khi sử dụng cluster để **tác động trực tiếp đến quyền lợi hoặc trải nghiệm** của người dùng.

## 31. Những sai lầm thường gặp và cách sửa

| Sai lầm | Vì sao sai/rủi ro | Cách sửa |
|---|---|---|
| `cluster_02` được coi cao hơn `cluster_01` | ID không có thứ tự | Dùng mã kỹ thuật, profile bằng dữ liệu |
| Refit đổi ID rồi gọi khách “thay persona” | Label switching | ARI, overlap và version mapping |
| Đặt tên “nhạy giá” từ nhiều lần saved | Saved không đo độ nhạy giá | Tên mô tả thao tác, kiểm giá bằng thiết kế riêng |
| Đặt tên “khách trung thành” từ booking_90d cao | Chưa có định nghĩa loyalty dài hạn | Chỉ ghi observed booking frequency |
| Đặt tên “sắp churn” từ recency cao | Thiếu outcome, mùa vụ và tracking | Dùng supervised retention nếu có target |
| DBSCAN noise = fraud | Noise là ký hiệu mật độ | Điều tra dữ liệu, không gắn nhãn xấu |
| Silhouette cao = persona thật | Chỉ là hình học feature space | Stability, external outcomes, business value |
| Chọn k vì marketing muốn 4 personas | Số cụm áp đặt | So k, nghiệp vụ và ổn định |
| Chỉ nhìn tâm cụm ở đơn vị chuẩn hóa | Khó giải nghĩa và lẫn đơn vị | Median/IQR ở đơn vị gốc |
| Nhìn PCA/UMAP 2D rồi tin khoảng cách tuyệt đối | Projection có thể biến dạng | Đánh giá trong không gian gốc |
| Xem K-means distance như xác suất | Không có calibration | Gọi distance/boundary proxy |
| Xem GMM 0,8 như “80% đúng tính cách” | Model-based responsibility ≠ true type | Ghi điều kiện Gaussian mixture |
| Gán hard label cho người sát ranh giới rồi áp chính sách mạnh | Quyết định sắc hơn dữ liệu | Ambiguity + fallback + review |
| Bỏ missing hoặc điền median không suy nghĩ | Tạo người dùng giả trung bình | Missing/coverage contract |
| Coi account 2 ngày bằng account 2 năm | Window exposure khác | Eligibility và observation days |
| Điền 0 cho ngày mất log | Đánh giá activity thấp giả | Watermark và NA |
| Đếm raw events không dedupe retry | Làm phình số hành động | Event ID + semantic QA |
| Sử dụng cùng biến tương quan nhiều lần | Tăng trọng số ngoài ý muốn | Feature audit/ablation |
| Để VND và count thô cùng Euclidean | Scale tiền áp đảo | Scale có lý do và kiểm độ nhạy |
| Dùng future booking để chọn feature rồi gọi dự báo | Target leakage | Train cutoff + holdout mới |
| Tái fit scaler trên outcome period | Ranh giới thay và leakage | Freeze preprocessing khi re-score |
| So phần trăm ID giữ nguyên giữa hai model | Label hoán vị | ARI/cluster matching |
| Seed ổn định = nhóm chắc chắn tồn tại | Chỉ kiểm cùng dataset | Bootstrap, temporal, external |
| Bootstrap ARI cao = generalization | Không phải independent test | Cohort ngoài thời gian |
| Outlier làm thay nhiều nhãn rồi gọi nhóm “sai” | Chưa xem data source/metric | Integrity QA và robust sensitivity |
| Trung bình của cụm dùng để nói mọi thành viên | Ecological fallacy | Median/IQR, phân phối, cá nhân khác biệt |
| Mỗi lần đổi cụm coi là đổi tâm lý người | State của metric khác identity | Frozen-model transition và lịch sử |
| Feature importance mô hình dự báo là nhân quả | Prediction ≠ intervention | Causal estimand và thí nghiệm |
| Cluster có booking cao nên gửi discount chắc lời | Thiếu incremental impact và cost | A/B + unit economics/guardrails |
| Phân nhóm sau A/B rồi so treatment/control trong cụm | Post-treatment selection | Khóa subgroup trước randomization |
| Gán nhóm giá trị thấp để từ chối dịch vụ | Có thể sai/thiên lệch | Fairness/policy review, không làm trọng tài duy nhất |
| Public user IDs ở dashboard | Rủi ro privacy | Tổng hợp, bảo mật và minimum cell size |
| Không lưu model/feature version | Không tái lập được | Registry, as-of, changelog, owner |
| Đặt tên nhóm để hợp slide dù cluster chồng lấn | Câu chuyện vượt dữ liệu | Giữ mã và giải thích giới hạn |
| Không có business question nhưng vẫn bắt buộc phân cụm | Tạo complexity vô ích | So với rule/cohort descriptive baseline |

## 32. Bài tập thực hành

### Đề bài

Tất cả dữ kiện trong phần này là **mô phỏng**. Với câu hỏi tính toán, ghi rõ **đơn vị, tập đối tượng, feature space, thời gian hoặc công thức**. Những câu hỏi về output K-means thực tế **phải chạy đoạn code**; không tự chọn kết quả vì thấy tên cụm “hợp lý”.

1. K-means trả `labels=[2,2,0,0,1,1]`. Có thể khẳng định nhóm 2 “giá trị cao nhất” không? Vì sao?
2. Hai phân hoạch `[0,0,1,1,2,2]` và `[2,2,0,0,1,1]` có giống nhau không? ARI bằng bao nhiêu?
3. Viết một câu mô tả thận trọng thay cho tên “khách sắp bỏ đi”.
4. Vì sao “số lần lưu listing cao” chưa đủ để gọi “người nhạy giá”?
5. Phân biệt phân cụm, phân loại có nhãn và rule segmentation.
6. Trong bài toán chính, grain của bảng `df` là gì? Có bao nhiêu user?
7. Kể tên bốn feature dùng để fit và cửa sổ tương ứng.
8. Vì sao `channel_at_signup` không nằm trong FEATURES của mô phỏng? Có thể phân tích nó ở đâu?
9. Giải thích vì sao `account_age_days >= 120` chưa chứng minh đầy đủ source data.
10. User có 0 search và 0 saved trong 30 ngày có thể có bookings_90d dương không? Recency nên hiểu thế nào?
11. Trong ví dụ sáu điểm, tính centroid A và centroid B của phân hoạch được cho.
12. Tính khoảng cách Euclidean U03 tới centroid A và B trong ví dụ hình học.
13. Vì sao khoảng cách trên đơn vị VND có thể áp đảo booking count?
14. `log1p` giúp gì? Khi nào không được áp trực tiếp?
15. Tại sao hai biến searches và saves tương quan cao có thể làm nghiêng kết quả dù mỗi biến đã StandardScaler?
16. Hãy giải thích ý nghĩa và giới hạn của silhouette score.
17. Vì sao inertia giảm khi tăng k không tự chứng minh nên chọn k lớn?
18. Cần trình bày những gì trước khi đổi `cluster_00` thành tên mô tả có nghĩa?
19. Trong output profile, vì sao median và IQR nên đi cùng n?
20. Người sát ranh giới K-means có được xem “80% thuộc persona A” từ khoảng cách không?
21. Tỷ lệ `nearest_distance / next_distance` gần 1 gợi điều gì? Nó có phải xác suất model sai không?
22. Vì sao `ARI=1` khi chỉ hoán vị cluster IDs?
23. ARI ổn định khi thay seed có chứng minh retention khác giữa các cụm không?
24. Bootstrap stability proxy trong code so trên tập nào? Vì sao chưa là external validation?
25. Nếu chỉ một user tìm kiếm 500 lần và 119 user khác bị đổi nhãn nhiều, cần kiểm gì?
26. DBSCAN trả {-1} có nghĩa người dùng ấy gian lận không?
27. GMM responsibility 0,9 có chứng minh đúng “loại người” với xác suất 90% không?
28. Vì sao không được chọn tên cụm nhờ kết quả booking tháng 12 rồi gọi tháng 12 là holdout độc lập?
29. Phân biệt user đổi feature với model refit đổi ranh giới.
30. Nêu ba metadata tối thiểu để so cluster giữa hai quý.
31. Vì sao không nên điều kiện hóa phân khúc theo **biến hậu A/B treatment** khi phân tích ITT?
32. Đề xuất một A/B cho giả thuyết cải thiện checkout của nhóm nhiều search và ít booking; nêu primary/guardrails.
33. Nêu hai rủi ro fairness khi dùng cluster quyết định chính sách ưu đãi hoặc hỗ trợ.
34. Trong một dashboard cluster, nên có tối thiểu những biểu đồ/bảng nào ngoài hình PCA?
35. Khi nào một rule đơn giản sẽ phù hợp hơn K-means?
36. Viết một memo 6–8 câu cho stakeholder giải thích kết quả clustering với lời khuyên không gán nhãn cố định.

## 33. Gợi ý tự đối chiếu và đáp án

1. **Không.** ID tùy ý, không có thứ bậc giá trị, và không có outcome/business value được xác minh.
2. **Cùng phân hoạch**, ARI bằng **1**, chỉ hoán vị nhãn 0/1/2.
3. Ví dụ: “Nhóm có ít search/save được ghi nhận trong 30 ngày cuối snapshot, cần kiểm coverage và hành vi trong kỳ khác”; không dự báo churn chắc chắn.
4. Saved phản ánh thao tác giữ tham chiếu sản phẩm, có thể vì nhu cầu mạnh, so sánh tính năng, dùng thiết bị khác; không đo đáp ứng thay đổi giá.
5. Clustering phân nhóm theo tương đồng không có target; supervised classification học nhãn đã có; rule dùng điều kiện do con người định nghĩa, dễ audit nhưng chưa tự chứng minh hiệu quả.
6. Một hàng/`user_id` tại một snapshot; **120 user**.
7. `searches_30d`, `saves_30d`, `bookings_90d`, `recency_search_save_days` capped 90.
8. Bài chọn chỉ feature hành vi để fit; channel dùng **profile/kiểm mix** sau fit, không có nghĩa channel không bao giờ được dùng trong segmentation khác.
9. Tuổi tài khoản đủ không chứng minh SDK/collector hoạt động, ID hợp lệ, quyền thu dữ liệu hay nguồn đủ các ngày.
10. **Có**: booking 90 ngày trước có thể nằm ngoài 30 ngày hiện tại; recency là thời gian từ **search/save gần nhất**, không phải booking.
11. \(\mu_A=(3,1/3)\), \(\mu_B=(9,7/3)\).
12. \(d(U03,A)=\sqrt{13/9}\approx1,202\); \(d(U03,B)=\sqrt{241/9}\approx5,175\) theo thang gốc của ví dụ, **không phải distance sau scaling**.
13. Vì giá trị tính theo VND có độ lớn hàng triệu, Euclidean bình phương sai khác lớn; biến booking vài đơn vị bị chìm.
14. Nén right-skewed counts và xử lý zero; không dùng `log1p` cho giá trị nhỏ hơn -1 hoặc dữ liệu mà phép biến đổi không giữ ý nghĩa hợp lý.
15. Hai biến cùng đại diện activity sẽ cùng kéo khoảng cách, làm activity có trọng số thực tế lớn hơn một khía cạnh khác.
16. Silhouette đo compactness/separation theo metric, không biết mục tiêu kinh doanh, động cơ người dùng hay hiệu quả can thiệp.
17. Thêm tâm thường làm tổng bình phương khoảng cách không tăng; nếu chỉ dựa inertia, dễ chọn quá nhiều cụm.
18. n, median/IQR, baseline, feature definitions, time window, stability, mức overlapping và giới hạn điều được suy ra; tên được review.
19. Median không phản ánh spread/ngoại lệ; n nhỏ có kết quả không ổn định. IQR cho thấy chồng lấn, n cho biết quy mô.
20. **Không.** K-means distance không được hiệu chuẩn thành xác suất.
21. Gần 1 nghĩa khoảng cách hai tâm gần nhau, có thể nằm gần ranh giới; đó **không phải** xác suất sai.
22. ARI so partition cặp đối tượng, bất biến khi đổi mã cluster.
23. **Không.** Seed stability chỉ kiểm thuật toán trên cùng tập/feature; chưa có outcome tương lai.
24. Fit lại trên bootstrap sample, predict lên **120 user gốc** để so ARI với reference; chưa có một cohort thời gian mới độc lập.
25. Kiểm event ID retry, bot, SDK, lỗi dữ liệu, ảnh hưởng log/scaling, robust scaler/feature clipping theo policy, ARI của 119 user còn lại và model khác.
26. **Không.** -1 là noise theo density threshold của DBSCAN; không phải fraud label.
27. **Không.** Đây là responsibility **có điều kiện Gaussian mixture đã fit**, không là chân lý về tính cách.
28. Vì chọn mô hình/tên dựa vào tháng 12 đã dùng thông tin evaluation; đó là data snooping, cần holdout mới.
29. Re-score bằng **model frozen** phản ánh biến feature theo quy tắc cố định; refit có thể đổi cluster dù cùng feature, gây label switching/boundary shift.
30. Ví dụ `model_version`, `feature_snapshot_as_of`, `FEATURES/transformations/scaler version`; cũng cần identity policy và mapping.
31. Treatment có thể làm thay đổi feature và membership; chọn cluster hậu treatment có thể phá randomization và gây selection bias.
32. Randomize eligible users có segment baseline đã khóa; thử hướng dẫn listing→checkout vs control. Primary: unique checkout starts/eligible users trong horizon. Guardrails: error rate, support ticket và booking quality; phân tích ITT, tránh p-hacking.
33. Device/khu vực có thể là proxy cho điều kiện kinh tế; user thiếu log có thể bị gán nhóm “giá trị thấp” rồi nhận hỗ trợ kém, gây bất lợi.
34. Ít nhất n/tỷ trọng, median/IQR feature, boundary distribution, seed/temporal stability, QA, outcome holdout (n/CI) và model-version metadata.
35. Khi câu hỏi có điều kiện rõ, cần giải thích/kiểm toán cao, feature ít hoặc clustering không ổn định/không cải thiện quyết định.
36. Ví dụ: “Chúng tôi tạo phân nhóm mô phỏng trên **120 tài khoản** bằng bốn feature hành vi tại snapshot **30/11/2026**, sau khi transform và chuẩn hóa. K-means với `k=3` tạo ba **cluster ID kỹ thuật**, không phải ba kiểu người cố định hay thứ bậc giá trị. Mỗi cụm cần được mô tả bằng n, median/IQR và baseline từ output code, không suy ra khách nhạy giá hay sắp churn chỉ từ hành vi. Kết quả có thể nhạy với seed, mẫu, thang đo và người ở gần ranh giới nên đã có kế hoạch kiểm độ ổn định. Chúng tôi chưa dùng outcome tháng 12 để chọn model hoặc đặt tên; cần holdout mới và nguồn dữ liệu đủ trưởng thành để kiểm giá trị dự báo. Một hành động như gợi ý xem lại listing phải được đánh giá bằng A/B đã khóa segment trước randomization, với primary và guardrails. Không nên đưa cluster ID thành thuộc tính vĩnh viễn hoặc dùng làm căn cứ duy nhất hạn chế quyền lợi người dùng.”

## 34. Checklist thực hành và công bố phân cụm có trách nhiệm

- [ ] Câu hỏi kinh doanh rõ; clustering thật sự cần hơn rule/cohort đơn giản.
- [ ] Population, snapshot, time zone và identity được chốt.
- [ ] Mỗi dòng tương ứng **một unit** (user, account hay session) đúng bài toán.
- [ ] Feature có meaning, event contract, đơn vị và horizon rõ.
- [ ] Người có lịch sử quan sát quá ngắn được xử lý riêng, không gọi “ít giá trị”.
- [ ] Missing do mất log/consent không được tự điền 0.
- [ ] Đã kiểm retries, bot/internal, SDK version và data completeness.
- [ ] Không đưa outcome tương lai vào feature hay quá trình chọn model.
- [ ] Transformation/scaling và feature weighting được công bố.
- [ ] Đã xem tương quan feature, duplicate signal và outliers.
- [ ] Đã so k, thuật toán và minimum segment size theo mục tiêu.
- [ ] Không coi silhouette/DB index cao là bằng chứng persona thật.
- [ ] Không lấy hình PCA/UMAP 2D làm bằng chứng duy nhất.
- [ ] Cluster ID không có thứ tự hay nghĩa tính cách.
- [ ] Profile gồm n, median, IQR và baseline ở đơn vị gốc.
- [ ] Đã xem phân phối chồng lấn và user gần ranh giới.
- [ ] Distance/boundary proxy không được gọi là xác suất chắc chắn.
- [ ] GMM responsibility không được gọi là xác suất đúng kiểu người thật.
- [ ] DBSCAN noise không bị coi là gian lận.
- [ ] Có ARI/permutation-invariant comparison khi kiểm seed/refit.
- [ ] Có resampling, feature ablation và outlier sensitivity.
- [ ] Có temporal holdout, cohort và drift checks khi có dữ liệu.
- [ ] Không dùng cùng outcome để chọn tên và làm validation độc lập.
- [ ] Khi refit, có model version, mapping, split/merge và transition policy.
- [ ] Không nhầm user đổi hành vi với scaler/centroid/ID đổi.
- [ ] Tên mô tả hạn chế ở **đặc điểm quan sát, thời gian, baseline**.
- [ ] Không suy tính cách, độ nhạy giá, lòng trung thành hoặc churn chắc chắn chỉ từ cụm.
- [ ] Không suy thuộc tính nhóm thành thuộc tính chắc chắn của cá nhân.
- [ ] Có phiếu cluster profile card, assumptions và mức độ tin cậy.
- [ ] Nhóm n nhỏ/thiếu dữ liệu có fallback và bảo vệ quyền riêng tư.
- [ ] Có privacy, fairness, consent, retention và access review.
- [ ] Không để cluster một mình quyết định giá, quyền lợi hoặc phán xét rủi ro.
- [ ] Hành động sản phẩm xuất phát từ **giả thuyết cụ thể**, không từ stereotype.
- [ ] Causal effect của hành động được kiểm riêng, ưu tiên randomization/ITT.
- [ ] Segment dùng trong subgroup A/B được khóa **trước treatment**.
- [ ] Không coi p-value từng subgroup khác nhau là bằng chứng interaction.
- [ ] Có guardrails, cost-benefit, customer experience và n đủ để đánh giá.
- [ ] Dashboard ghi rõ **mô phỏng**, model_version, as-of và cutoff.
- [ ] Báo cáo phân biệt **mô tả, dự báo, bằng chứng nhân quả và điều chưa biết**.

**Ghi nhớ:** phân cụm đưa ra một **phân hoạch có điều kiện** dựa trên những gì chúng ta chọn đo, khi nào đo và bằng thuật toán nào. Nhãn số tùy ý, ranh giới có thể mơ hồ, hành vi có thể đổi và profile nhóm không chứng minh động cơ của từng người. Để dùng kết quả có trách nhiệm, hãy giữ tên mô tả dựa trên dữ liệu, kiểm độ nhạy/stability, lưu phiên bản và xác nhận giá trị trên dữ liệu độc lập. Khi muốn tác động đến trải nghiệm hoặc kết quả kinh doanh, hãy kiểm **hành động cụ thể** bằng thiết kế phù hợp thay vì coi cluster ID là bằng chứng nhân quả. Đó là cách phân khúc dữ liệu phục vụ quyết định có căn cứ mà không gán nhãn cố định hoặc suy diễn quá mức.
