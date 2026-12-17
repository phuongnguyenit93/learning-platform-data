# Đánh giá silhouette, độ ổn định và khả năng diễn giải

## Mục tiêu học tập

Trong chương **Phân khúc dữ liệu** của module **DATA_ANALYTICS**, một thuật toán clustering có thể chia người dùng thành những nhóm trông rất rõ trên biểu đồ. Tuy nhiên, **cụm tách biệt trong không gian số** chưa chắc là **phân khúc ổn định, đáng tin và hữu ích trong kinh doanh**. Chọn số cụm chỉ vì một điểm silhouette cao có thể dẫn đến việc bỏ qua phân khúc nhỏ nhưng quan trọng, chia người dùng theo nhiễu đo lường, hoặc tạo các nhãn mà đội vận hành không biết dùng thế nào.

Một bản đánh giá phân khúc cần trả lời **ba câu hỏi khác nhau**:

1. **Tách biệt:** các điểm trong một nhóm có gần nhau và xa nhóm khác không? → Silhouette và chẩn đoán khoảng cách.
2. **Ổn định:** nếu dữ liệu thay đổi hợp lý, mô hình/chỉ định cụm có thay đổi mạnh không? → Nhiều seed, bootstrap/subsampling, nhiễu đầu vào, thay đổi kỳ thời gian.
3. **Có thể diễn giải và hành động:** nhóm khác nhau về hành vi gì, định nghĩa có ổn định và không lộ thông tin tương lai, có đủ lớn và rõ để phục vụ quyết định không? → Hồ sơ nhóm, kích thước, chất lượng dữ liệu, mục tiêu nghiệp vụ và đánh giá hiệu quả hành động.

Hoàn thành bài này, bạn sẽ:

- Tính và giải thích **silhouette của một điểm và toàn bộ mẫu**, biết khi nào điểm số không xác định hoặc dễ đánh lừa.
- Phân biệt **khoảng cách, chuẩn hóa, trọng số biến, thuật toán và số cụm k** với chất lượng phân khúc.
- Hiểu vì sao nhãn cụm **0, 1, 2 không có danh tính ổn định** và không so nhãn bằng tỷ lệ khớp trực tiếp.
- Dùng **Adjusted Rand Index (ARI)** so hai phép phân cụm trên **cùng tập người dùng** mà không cần ánh xạ tên nhãn.
- Đánh giá **ổn định do ngẫu nhiên khởi tạo**, **do thay mẫu**, **do nhiễu đặc trưng**, và **theo thời gian**; không đánh đồng chúng.
- Tạo **hồ sơ cụm** ở đơn vị VND, số booking và ngày; phát hiện cụm chỉ do outlier, feature leakage hoặc lỗi tracking.
- Lựa chọn k có lý do bằng **nhiều tiêu chí** thay vì tối ưu duy nhất một biểu đồ.
- Dùng **Python/scikit-learn và base R** để tạo bộ dữ liệu giả lập, chạy K-means, phân tích silhouette, bootstrap stability, lập profile và kiểm tra dữ liệu.
- Chuyển kết quả thành **khuyến nghị kinh doanh có căn cứ**, nhưng không tự coi chênh lệch quan sát giữa cụm là quan hệ nhân quả.

> **Toàn bộ user ID, dữ liệu khách hàng, đặc trưng và ví dụ kinh doanh đều giả lập.** Đây là một bài thực hành kỹ thuật và lập luận, không phải phân tích dữ liệu nội bộ thực tế. Các nhãn nhóm mô phỏng chỉ là công cụ để dạy cách kiểm tra; không tồn tại “nhãn sự thật” chung cho clustering trong phần lớn dữ liệu doanh nghiệp.

## 1. Câu hỏi kinh doanh và giới hạn của clustering

Giả sử một nền tảng cho thuê muốn:

> “Phân nhóm những khách đã đặt thuê trong 90 ngày gần đây để chọn chiến lược hỗ trợ và gợi ý sản phẩm phù hợp; làm sao biết các nhóm là đáng tin?”

Ba hướng hành động giả định:

- Nhóm đặt hàng thưa, lâu chưa đặt: có thể kiểm tra trở ngại quay lại.
- Nhóm đặt đều: có thể cải thiện trải nghiệm đặt lại.
- Nhóm đặt thường xuyên với giá trị booking cao: có thể xem xét công cụ quản lý nhiều booking.

Điều hấp dẫn là huấn luyện K-means, chọn k theo điểm cao nhất, rồi đặt tên ba nhóm. Nhưng trước khi gửi thông điệp tiếp thị hoặc phân bổ chi phí, cần hỏi:

- **Khách hàng** ở đây là user_id hay account_id? Một người có thể thuộc nhiều account.
- Ba đặc trưng có được đo trên **cùng cửa sổ 90 ngày kết thúc trước t0** không?
- Mỗi booking có một **booking_id duy nhất**, đã loại hủy, retry và test traffic đúng cách chưa?
- Khách mới chỉ có vài ngày quan sát có được so với khách đủ 90 ngày không?
- Nhóm có giữ nguyên khi thay sample/seed hay khi bước sang tháng mới?
- Các nhóm có mô tả được bằng **giá trị thật với đơn vị rõ** và phân biệt được về nhu cầu không?
- Định hướng can thiệp có **quyền sử dụng dữ liệu, fairness và kiểm chứng tác động** không?

**Clustering là phép tìm cấu trúc không giám sát**, không tự chứng minh rằng những nhóm tìm được là “phân khúc thị trường tự nhiên”, rằng mỗi khách chỉ có một nhu cầu, hay rằng một chính sách dành riêng cho một nhóm sẽ hiệu quả.

### 1.1. Đơn vị và dữ liệu đầu vào

Trong toàn bộ ví dụ chính:

- **Đơn vị quan sát:** một **user_id đã xác thực**, không phải event, thiết bị hay booking.
- **Ngày chốt đặc trưng:** **30/11/2026 00:00 UTC**.
- **Cửa sổ 90 ngày:** từ **01/09/2026 00:00 UTC**, **bao gồm**, tới trước **30/11/2026 00:00 UTC**, **không bao gồm**.
- **Population của mô phỏng:** 30 user có ít nhất một booking đủ điều kiện trong cửa sổ; **không đại diện cho người chưa đặt booking hoặc khách mới chưa đủ quan sát**.
- **orders_90d:** số booking hoàn tất duy nhất trong 90 ngày, **booking**, không phải lượt event.
- **avg_booking_value_m_vnd:** giá trị trung bình trên mỗi booking, đơn vị **triệu VND/booking**.
- **recency_days:** số **ngày tròn** từ booking gần nhất tới ngày chốt; càng thấp nghĩa là gần đây hơn.
- **Kết quả tương lai** như booking 30 ngày kế tiếp **không có trong đặc trưng** và không được đưa vào lúc chia nhóm.

Ngày và giá trị đều giả lập để tập trung vào phương pháp. Nếu nghiệp vụ muốn phân nhóm **account**, cần tổng hợp các đặc trưng ở cấp account và điều chỉnh toàn bộ giải thích, không chỉ đổi tên user_id.

### 1.2. Tại sao không học cụm trực tiếp từ event log?

Một người đặt 15 booking sẽ có nhiều event hơn một người đặt một lần; nếu mỗi **event** là một dòng đưa vào K-means, người đầu tiên được nhân trọng số lên nhiều lần.

Trước hết cần một **feature table tại cấp user**:

| user_id | orders_90d | avg_booking_value_m_vnd | recency_days |
| --- | ---: | ---: | ---: |
| U01 | 1 | 0,8 | 72 |
| U02 | 2 | 0,9 | 65 |
| ... | ... | ... | ... |
| U11 | 4 | 1,6 | 32 |
| ... | ... | ... | ... |
| U21 | 10 | 2,9 | 12 |
| ... | ... | ... | ... |
| U30 | 13 | 3,7 | 6 |

Tất cả đặc trưng phải được tính từ **thông tin có tại thời điểm chốt**. Nếu tính recency bằng booking gần nhất trong cả dữ liệu tương lai, mô hình có **look-ahead leakage** và không thể triển khai tại t0.

## 2. Silhouette đo điều gì?

### 2.1. Khoảng cách trong và ngoài cụm

Với người dùng \(i\), giả sử có ít nhất **hai cụm khác nhau**, định nghĩa:

- \(a(i)\): khoảng cách trung bình từ \(i\) tới **những điểm khác trong cùng cụm**.
- \(b(i)\): **nhỏ nhất** trong các khoảng cách trung bình từ \(i\) tới toàn bộ các điểm của **từng cụm khác**.

Khi \(i\) không phải thành viên duy nhất của cụm, silhouette là:

\[
\boxed{
s(i)=\frac{b(i)-a(i)}{\max\{a(i),b(i)\}}.
}
\]

Dạng tương đương:

\[
s(i)=
\begin{cases}
1-a(i)/b(i), & a(i)<b(i),\\
0, & a(i)=b(i),\\
b(i)/a(i)-1, & a(i)>b(i).
\end{cases}
\]

Trong cách tính thông dụng, \(s(i)\in[-1,1]\).

- **Gần +1:** điểm gần các thành viên cùng cụm hơn nhiều so với cụm cạnh tranh.
- **Gần 0:** ở ranh giới; hai cụm có mức gần tương tự.
- **Âm:** điểm trung bình gần một cụm khác hơn chính cụm được gán; **có thể** là gán nhầm, điểm biên hoặc cấu trúc dữ liệu không hợp mô hình.

**Ngoại lệ:** nếu cụm có đúng một điểm, silhouette điểm đó thường được **đặt bằng 0 theo quy ước tính toán**, không phải bằng chứng điểm biên thật. Với một cụm duy nhất, silhouette **không xác định** vì không tồn tại cụm khác để tính \(b(i)\). Với mỗi điểm là một cụm, không có cặp cùng cụm phù hợp; các hàm tiêu chuẩn không chấp nhận trường hợp này.

### 2.2. Mean silhouette

\[
\boxed{
\overline{s}=\frac1n\sum_{i=1}^{n}s(i).
}
\]

Đây là trung bình theo **điểm/khách hàng**; cụm nhiều người có ảnh hưởng nhiều hơn trong mean.

**Không nên chỉ nhìn \(\overline s\)**: một cụm nhỏ nhưng rủi ro cao có thể có silhouette thấp hoặc âm, trong khi cụm rất lớn tốt làm trung bình trông đẹp.

Cần xem đồng thời:

- Mean/median silhouette toàn mẫu.
- Phân phối silhouette **theo cụm**.
- **Tỷ lệ điểm có silhouette âm**.
- Số thành viên **từng cụm**, cụm singleton hoặc quá nhỏ.
- Đồ thị silhouette sorted within cluster.
- Khác biệt khi chuẩn hóa biến, đổi metric khoảng cách hoặc làm sạch outlier.

### 2.3. Ví dụ tính tay hoàn toàn có thể kiểm tra

Ví dụ **riêng biệt**, không gộp vào 30 user sau: bốn điểm trên trục số:

\[
A=\{0,2\},\qquad B=\{8,10\}.
\]

Dùng khoảng cách Euclidean trong 1 chiều (trị tuyệt đối).

Với điểm \(x=2\) trong A:

\[
a(2)=|2-0|=2,
\]

\[
b(2)=\frac{|2-8|+|2-10|}{2}
=\frac{6+8}{2}=7.
\]

\[
s(2)=\frac{7-2}{7}=\frac57\approx0{,}7143.
\]

Với \(x=0\):

\[
a(0)=2,\quad
b(0)=\frac{8+10}{2}=9,\quad
s(0)=\frac79\approx0{,}7778.
\]

Do đối xứng, \(s(8)=5/7\), \(s(10)=7/9\). Mean:

\[
\overline{s}
=\frac{2(5/7)+2(7/9)}4
=\boxed{\frac{47}{63}\approx0{,}7460}.
\]

Điểm số dương và khá cao là phù hợp với **hai nhóm cách nhau xa** trong ví dụ 1 chiều. Nó không tự chứng minh rằng các nhóm tương ứng hai nhóm khách hàng **có nhu cầu khác nhau về nghiệp vụ**.

### 2.4. Những điều mean silhouette KHÔNG chứng minh

Một điểm silhouette cao **không tự** chứng minh:

- Người dùng thuộc cụm đã được gán **đúng theo một ground truth**; thường không có ground truth.
- Cụm **ổn định khi lấy mẫu khác** hoặc tháng sau.
- Có **cách đặt tên rõ ràng** ở đơn vị nghiệp vụ.
- Nhóm tồn tại vì **nguyên nhân** mà analyst nghĩ tới.
- Phân khúc sẽ giúp cải thiện conversion, retention hoặc doanh thu khi được can thiệp.
- Người dùng **nên** nhận chính sách giá, tín dụng hoặc quyền khác nhau.
- Mô hình đạt yêu cầu riêng tư, fairness hoặc phân quyền.

Silhouette là thước đo **hình học trên dữ liệu và metric đã chọn**, không phải kết quả cuối của phân tích sản phẩm.

## 3. Khoảng cách và chuẩn hóa quyết định ý nghĩa của silhouette

### 3.1. Vì sao phải chuẩn hóa đơn vị?

Ví dụ ba đặc trưng:

| Feature | Phạm vi minh họa | Đơn vị |
| --- | --- | --- |
| orders_90d | 1–15 | booking trong 90 ngày |
| avg_booking_value_m_vnd | 0,8–3,9 | triệu VND/booking |
| recency_days | 4–78 | ngày |

Khi dùng Euclidean trên giá trị gốc, sự khác biệt **recency_days vài chục đơn vị** có thể lấn át khác biệt **avg_booking_value_m_vnd khoảng 1–3 đơn vị**. Đó là khác biệt **đơn vị đo**, không nhất thiết là biến recency quan trọng hơn.

Với StandardScaler:

\[
z_{ij}=\frac{x_{ij}-\mu_j}{\sigma_j},
\]

mỗi đặc trưng có trung bình 0 và độ lệch chuẩn xấp xỉ 1 trên **tập fit scaler**. Khi đó Euclidean trong không gian z-score cân bằng hơn về đơn vị.

**Tuy nhiên, z-score không làm các đặc trưng có cùng ý nghĩa kinh doanh.** Nếu một feature chứa nhiều outlier hoặc nhiều missing bị điền tùy tiện, StandardScaler vẫn có thể tạo khoảng cách sai.

### 3.2. Chuẩn hóa là một quyết định mô hình, không phải thao tác vô hại

- StandardScaler nhạy với outlier.
- RobustScaler (median/IQR) có thể phù hợp khi lệch mạnh; cần kiểm tra IQR gần 0.
- Log1p cho **biến không âm** rất lệch, như tổng booking hoặc chi tiêu, có thể giảm ảnh hưởng đuôi dài.
- Với biến categorical, Euclidean trên mã hóa thứ tự giả (`region_code=1,2,3`) tạo khoảng cách không có nghĩa.
- Với hỗn hợp numeric/categorical, cân nhắc **Gower distance + k-medoids/hierarchical** hoặc phương pháp được thiết kế cho mixed data; không mặc định K-means + Euclidean.
- Với dữ liệu nhiều biến tương quan mạnh, một chiều hành vi có thể bị **tính trọng số nhiều lần** qua các features na ná nhau.

### 3.3. Cửa sổ fit scaler và leakage

Nếu phân khúc tại **30/11/2026**, scaler phải được fit trên **dữ liệu được phép có tại ngày đó**, không fit một lần trên cả dữ liệu của tháng 12 rồi chấm lại quá khứ.

Khi triển khai:

1. Fit quy tắc làm sạch, biến đổi và scaler trên **training snapshot**.
2. Lưu scaler, danh sách feature, thứ tự cột và version.
3. Áp dụng đúng transform khi gán cụm cho user mới.
4. Theo dõi drift và định kỳ xem có cần **refit theo quy trình được chấp thuận**.

Silhouette của các cụm trên training snapshot **không phải** thước đo hiệu năng ngoài thời gian khi phân phối đã đổi.

## 4. Chọn k: đừng coi số cụm là tối ưu tuyệt đối

Với K-means, thường thử các giá trị \(k\) hợp lý, ví dụ **2–6** cho bài này.

Khi tăng \(k\):

- Within-cluster sum of squares (inertia) **thường không tăng** trong nghiệm tối ưu; chỉ số này thích thêm cụm, nên không dùng một mình.
- Mean silhouette **có thể tăng hoặc giảm**, không bắt buộc tối đa ở “k đúng”.
- Một phân khúc nhỏ có thể bị tách ra, có thể là insight hoặc chỉ outlier.
- Cụm quá nhỏ có thể không đủ dữ liệu để hành động/cá nhân hóa đáng tin.

### 4.1. Ma trận tiêu chí lựa chọn

| Tiêu chí | Câu hỏi phải trả lời | Dấu hiệu không đạt |
| --- | --- | --- |
| **Silhouette** | Các cụm có compact/separated trên metric đã định? | Mean thấp, nhiều điểm âm, cụm riêng yếu |
| **Ổn định** | Kết quả có thay đổi nhiều khi seed/sample/feature dao động hợp lý? | ARI thấp, cluster membership biến động |
| **Kích thước** | Nhóm đủ lớn để phân tích và vận hành? | Singleton, cụm chiếm 1–2% không có mục đích rõ |
| **Diễn giải** | Mỗi nhóm có profile khác biệt và câu mô tả kiểm chứng được? | Chỉ có tên “cluster 0/1/2” |
| **Hữu ích** | Có quyết định nào có thể được cải thiện từ nhóm này? | Mọi nhóm nhận cùng hành động |
| **Khả năng triển khai** | Biến đã có tại thời điểm quyết định, được phép dùng và ổn định? | Dùng outcome tương lai, nhiều biến thiếu |
| **Robustness theo thời gian** | Nhóm còn có ý nghĩa trong kỳ sau? | Profile đảo ngược do seasonality/schema |
| **Giám sát rủi ro** | Phân nhóm có tạo chênh lệch gây hại hoặc dùng proxy nhạy cảm? | Không có review fairness, quyền dữ liệu |

**Chọn k=3 chỉ vì dữ liệu giả lập đã có ba band là sai quy trình trên dữ liệu thật.** Trong bài này, ba band chỉ giúp tạo những hành vi khác nhau để người học thấy các phép kiểm tra; quyết định mô hình vẫn phải xem điểm silhouette, tính ổn định và khả năng diễn giải từ features.

### 4.2. Khi nào k=2 có silhouette cao hơn k=3 nhưng vẫn nên xem k=3?

- Hai cụm có thể tách biệt rõ: **ít đặt** vs **đặt nhiều**.
- Trong cụm “đặt nhiều” có hai kiểu **booking đều giá trị vừa** và **booking rất nhiều giá trị cao**.
- Tách k=3 có thể làm silhouette trung bình giảm một chút, nhưng tạo hai hành động kinh doanh khác nhau.

Điều này là **giả thuyết minh họa**, không khẳng định kết quả của mọi bộ dữ liệu. Cần kiểm tra liệu k=3 đủ **ổn định và diễn giải** không, rồi thử nghiệm hiệu quả hành động.

### 4.3. Silhouette có thiên hướng hình học

K-means phù hợp hơn với các cụm tương đối **gọn, dạng lồi/spherical theo Euclidean đã chuẩn hóa**. Với cụm dạng vòng, nhiều mật độ, chuỗi thời gian có pha khác nhau hoặc nhóm không lồi, silhouette Euclidean/K-means có thể tạo cách chia không đúng thực tế.

Nếu thuật toán phát hiện **noise label -1** (như DBSCAN), phải quy định rõ silhouette được tính **cùng hay không cùng các điểm noise**, vì coi tất cả noise là một cluster có thể không có ý nghĩa. Không so điểm của các cấu hình có **quy tắc loại noise khác nhau** mà không báo coverage.

## 5. Dữ liệu giả lập: 30 khách hàng, ba band mô phỏng

Bộ dữ liệu có **30 user_id U01–U30**, phân bố vào ba **band tạo dữ liệu** mỗi band 10 người. Trong thực tế **không có biến band biết trước**; clustering phải tự khám phá từ ba đặc trưng.

| Band tạo dữ liệu | Số user | Booking/90 ngày | Giá trị TB/booking | Recency |
| --- | ---: | --- | --- | --- |
| **Thưa / lâu chưa đặt** | 10 | 1–3 | 0,8–1,2 triệu VND | 57–78 ngày |
| **Đều / giá trị vừa** | 10 | 4–7 | 1,5–2,1 triệu VND | 18–34 ngày |
| **Thường xuyên / giá trị cao** | 10 | 10–15 | 2,9–3,9 triệu VND | 4–12 ngày |

Đây là những dải được cố ý tách rõ để người học dễ đối chiếu. **Dữ liệu thật có thể chồng lấp rất mạnh**, nhiều user có hành vi không nhất quán hoặc không phù hợp một nhóm nào.

### 5.1. Các giá trị bình quân của band **trước** khi clustering

Từ các giá trị mô phỏng (sẽ tạo bằng code ở mục 6):

| Band mô phỏng | Mean orders_90d | Mean avg_booking_value_m_vnd | Mean recency_days |
| --- | ---: | ---: | ---: |
| **Thưa** | **2,0 booking** | **0,98 triệu VND** | **66,0 ngày** |
| **Đều** | **5,5 booking** | **1,80 triệu VND** | **25,4 ngày** |
| **Thường xuyên** | **12,5 booking** | **3,44 triệu VND** | **7,6 ngày** |

**Không nhầm bảng này với profile K-means được tính ra.** Đây chỉ là kết quả tính từ **cách tạo dữ liệu giả lập**. Bảng profile cụm sau khi huấn luyện phải được tạo từ **nhãn mô hình thật sự trả về**; các cụm không được tự gọi là band tương ứng nếu chưa so.

### 5.2. Những feature không được đưa vào mô hình

- `user_id`: chỉ dùng để join và audit, **không mã hóa số thứ tự U01=1** để clustering.
- `scenario_band`: nhãn thiết kế dữ liệu giả lập; nếu đưa vào feature, mô hình “học” đáp án đã được cài trước.
- `bookings_next_30d`: outcome tương lai, không tồn tại tại t0.
- `treatment_arm`, `conversion_after_campaign`: có thể là biến hậu can thiệp hoặc leakage.
- Thông tin định danh hoặc proxy nhạy cảm không có mục đích xử lý hợp lệ.

## 6. Python: tạo dữ liệu hoàn chỉnh và kiểm tra đơn vị

Đoạn sau **tự chứa**, dùng pandas và NumPy. Tất cả giá trị cố định, không lấy từ hệ thống thật.

~~~python
import numpy as np
import pandas as pd

low_orders = [1, 2, 2, 3, 1, 2, 3, 2, 1, 3]
mid_orders = [4, 5, 6, 5, 7, 6, 4, 5, 7, 6]
high_orders = [10, 11, 12, 14, 13, 11, 12, 15, 14, 13]

low_aov = [0.8, 0.9, 1.0, 1.1, 0.9,
           1.0, 1.2, 1.0, 0.8, 1.1]
mid_aov = [1.6, 1.8, 1.9, 1.7, 2.0,
           1.8, 1.5, 1.9, 1.7, 2.1]
high_aov = [2.9, 3.1, 3.3, 3.6, 3.4,
            3.2, 3.8, 3.5, 3.9, 3.7]

low_recency = [72, 65, 59, 62, 75, 68, 57, 64, 78, 60]
mid_recency = [32, 24, 21, 27, 19, 30, 34, 23, 26, 18]
high_recency = [12, 8, 9, 6, 7, 11, 5, 8, 4, 6]

customers = pd.DataFrame({
    "user_id": [f"U{i:02d}" for i in range(1, 31)],
    "orders_90d": low_orders + mid_orders + high_orders,
    "avg_booking_value_m_vnd": low_aov + mid_aov + high_aov,
    "recency_days": low_recency + mid_recency + high_recency,
    # Chỉ phục vụ giảng dạy; KHÔNG được đưa vào features.
    "scenario_band": (
        ["thua"]*10 + ["deu"]*10 + ["thuong_xuyen"]*10
    ),
})

FEATURES = [
    "orders_90d",
    "avg_booking_value_m_vnd",
    "recency_days",
]

assert len(customers) == 30
assert customers["user_id"].is_unique
assert customers[FEATURES].notna().all().all()
assert (customers["orders_90d"] >= 1).all()
assert (customers["avg_booking_value_m_vnd"] > 0).all()
assert customers["recency_days"].between(0, 90).all()

known_band_profile = (
    customers.groupby("scenario_band")[FEATURES]
    .mean()
    .round(2)
)
print("Synthetic-design means, not learned clusters:")
print(known_band_profile)

assert np.isclose(
    known_band_profile.loc["thua", "orders_90d"], 2.0
)
assert np.isclose(
    known_band_profile.loc["deu", "orders_90d"], 5.5
)
assert np.isclose(
    known_band_profile.loc["thuong_xuyen", "orders_90d"], 12.5
)
assert np.isclose(
    known_band_profile.loc["thua", "recency_days"], 66.0
)
assert np.isclose(
    known_band_profile.loc["deu", "recency_days"], 25.4
)
assert np.isclose(
    known_band_profile.loc["thuong_xuyen", "recency_days"], 7.6
)
~~~

### 6.1. Không coi các band thiết kế là nhãn “ground truth”

Nếu clustering về ba nhóm giống những band này, điều đó không đặc biệt bất ngờ: dữ liệu được **chế tác để có ba dải rõ rệt**.

Trong dữ liệu thật, hai chuyên gia có thể phân nhóm khác nhau theo mục tiêu. Không sử dụng `scenario_band` để huấn luyện, chọn k hoặc tối ưu điểm silhouette. Nhãn này có thể dùng riêng trong **bài tập đánh giá liệu code có vận hành như dự định trên synthetic data**, nhưng không được coi là chuẩn để suy đoán khách hàng thật.

## 7. Python: chuẩn hóa, thử nhiều k và tính silhouette

### 7.1. Fit scaler tại ngày chốt

~~~python
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score, silhouette_samples

# Chỉ dùng ba features đã có tại thời điểm phân khúc.
X_raw = customers[FEATURES].astype(float)

scaler = StandardScaler()
X = scaler.fit_transform(X_raw)

assert X.shape == (30, 3)
assert np.isfinite(X).all()

print("Feature order:", FEATURES)
print("Scaler means:", scaler.mean_)
print("Scaler scale_:", scaler.scale_)
~~~

Một số lỗi thường thấy:

- Dùng `user_id` như feature thứ tư.
- Fit scaler trên dữ liệu tương lai.
- Thay thứ tự feature lúc predict mà không có schema/version.
- Chạy scaler riêng cho mỗi người dùng (mất nghĩa không gian chung).
- Bỏ qua outlier; để một cột có phân phối lệch nặng nhưng không kiểm tra.
- Dùng `orders_90d` tính cả booking chưa hoàn tất hoặc 2 event cho một booking.

### 7.2. Thử k từ 2 đến 6

~~~python
import numpy as np
import pandas as pd

from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

candidates = []

for k in range(2, 7):
    model = KMeans(
        n_clusters=k,
        n_init=30,
        random_state=2026,
    )
    labels = model.fit_predict(X)

    # Silhouette yêu cầu ít nhất 2 label và ít hơn n label.
    unique_labels = np.unique(labels)
    valid = 2 <= len(unique_labels) < len(X)

    mean_silhouette = (
        silhouette_score(X, labels, metric="euclidean")
        if valid else np.nan
    )

    sizes = pd.Series(labels).value_counts()

    candidates.append({
        "k": k,
        "mean_silhouette": mean_silhouette,
        "inertia": model.inertia_,
        "min_cluster_size": int(sizes.min()),
        "max_cluster_size": int(sizes.max()),
        "num_clusters_found": len(unique_labels),
    })

k_table = pd.DataFrame(candidates)
print(k_table.to_string(index=False))

assert k_table["k"].tolist() == [2, 3, 4, 5, 6]
assert k_table["num_clusters_found"].between(2, 6).all()
assert k_table["min_cluster_size"].ge(1).all()
~~~

**Không có một con số silhouette cố định nào “đảm bảo” clustering tốt**. Điểm số phụ thuộc dữ liệu, metric khoảng cách, density và hình dạng cụm. Thay vì tự tuyên bố một k tối ưu nếu chưa chạy mô hình, code in **bảng kết quả thực tế** để người học so tiêu chí.

### 7.3. Vì sao không bắt đầu từ k=1?

Silhouette cần **ít nhất hai cụm** để tính \(b(i)\), nên không xác định tại k=1. Nếu dữ liệu thật không có cấu trúc cụm đáng kể, lựa chọn **không phân khúc** vẫn có thể đúng về kinh doanh.

Không ép k≥2 chỉ vì hàm silhouette cần vậy. Trước khi phân khúc, nên xem **phân phối từng biến, correlation, missingness, natural threshold và baseline không phân nhóm**.

## 8. Python: đọc silhouette đến cấp từng người và từng cụm

Dưới đây minh họa k=3 như một **ứng viên đáng kiểm tra** vì mục tiêu kinh doanh muốn một số nhóm đủ ít để vận hành, chứ không vì đã chứng minh tối ưu.

~~~python
import numpy as np
import pandas as pd

from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score, silhouette_samples

k = 3

baseline_model = KMeans(
    n_clusters=k,
    random_state=2026,
    n_init=30,
)
baseline_labels = baseline_model.fit_predict(X)

customer_eval = customers.copy()
customer_eval["cluster"] = baseline_labels

sil = silhouette_samples(
    X, baseline_labels, metric="euclidean"
)
customer_eval["silhouette"] = sil

overall_sil = silhouette_score(X, baseline_labels)

per_cluster = (
    customer_eval.groupby("cluster")
    .agg(
        n_users=("user_id", "nunique"),
        silhouette_mean=("silhouette", "mean"),
        silhouette_median=("silhouette", "median"),
        silhouette_min=("silhouette", "min"),
        n_negative=("silhouette", lambda v: (v < 0).sum()),
    )
    .sort_index()
)

print("Overall mean silhouette:", overall_sil)
print(per_cluster.round(3))

assert len(customer_eval) == 30
assert customer_eval["cluster"].nunique() == k
assert np.isfinite(customer_eval["silhouette"]).all()
assert np.isclose(
    customer_eval["silhouette"].mean(), overall_sil
)

print(
    customer_eval.loc[
        customer_eval["silhouette"].nsmallest(5).index,
        ["user_id", "cluster", "silhouette"] + FEATURES
    ]
)
~~~

### 8.1. Đọc người có silhouette thấp

Nếu user có silhouette gần 0 hoặc âm:

1. Kiểm tra đặc trưng gốc của user; không xem riêng ba tọa độ z-score.
2. Xem khoảng cách tới các centroid và cụm gần thứ hai.
3. Xem người ấy có outlier, thiếu dữ liệu, booking bị trùng hay recency sai không.
4. Kiểm tra profile ở các kỳ khác; có phải đang ở **giai đoạn chuyển hành vi**?
5. Không tự “sửa” người ấy bằng cách ép sang cụm khác cho biểu đồ đẹp.

Một người có hành vi ở ranh giới có thể thuộc **hai nhu cầu** hoặc cần quy tắc gán **uncertain/needs review**. K-means vẫn gán mỗi điểm vào **một cụm**, nhưng quyết định vận hành không bắt buộc bỏ qua độ bất định.

### 8.2. Cụm quá nhỏ

Một mô hình k=6 có thể tạo nhóm 1–2 user với mean silhouette cao do một vài điểm cực đoan. Điều đó có thể:

- Phản ánh một segment quan trọng, hiếm nhưng thật.
- Phản ánh lỗi nguồn dữ liệu/outlier.
- Không đủ quy mô để đo tác động/chi phí triển khai.
- Dẫn tới nguy cơ suy ra danh tính nếu xuất profile cụm quá nhỏ.

Cần đặt **minimum segment size** dựa vào mục tiêu và yêu cầu bảo mật, chứ không chỉ một ngưỡng phổ quát. Khi n nhỏ như bài này, không dùng cụm để phân phối can thiệp thật.

## 9. Vì sao cụm ổn định không thể được định nghĩa bằng label 0/1/2?

K-means có thể trả:

~~~text
Lần 1: U01→0, U02→0, ..., U21→2, U22→2, ...
Lần 2: U01→5, U02→5, ..., U21→1, U22→1, ...
~~~

Nếu các thành viên cùng nhóm nhưng **tên label được hoán vị**, cấu trúc phân cụm **không đổi**.

Đếm:

\[
\frac{\#\{\text{user có label số bằng nhau}\}}{n}
\]

có thể bằng **0%** dù các tập nhóm giống hệt nhau. Vì thế **literal label accuracy** không phải thước đo ổn định phù hợp nếu chưa căn chỉnh nhãn.

### 9.1. Adjusted Rand Index (ARI)

ARI so **hai phân hoạch trên cùng một tập đối tượng**, dựa vào việc **cặp đối tượng có cùng cụm hay khác cụm** trong hai phép phân nhóm.

Tính chất:

- **ARI = 1** khi hai phân hoạch giống nhau **bất kể đổi tên nhãn**.
- **ARI ≈ 0** là mức gần kỳ vọng ngẫu nhiên theo mô hình hiệu chỉnh của ARI.
- ARI có thể **âm** nếu mức đồng thuận thấp hơn kỳ vọng đó.
- ARI **không** đòi hỏi k của hai phân hoạch phải bằng nhau, nhưng khi k thay đổi cần giải thích mục đích so.

ARI không nói cụm có **ý nghĩa kinh doanh** hay không; nó chỉ đo **tính giống nhau giữa hai cách phân hoạch**.

### 9.2. Ví dụ nhỏ về hoán vị nhãn

~~~python
from sklearn.metrics import adjusted_rand_score

partition_a = [0, 0, 0, 1, 1, 1]
partition_b = [9, 9, 9, 3, 3, 3]  # chỉ đổi tên
partition_c = [3, 3, 9, 3, 9, 9]  # thay thành viên

assert adjusted_rand_score(partition_a, partition_b) == 1.0

ari_changed = adjusted_rand_score(partition_a, partition_c)
print("ARI when membership changed:", ari_changed)

# Trong ví dụ này bảng đồng hiện 2-1 / 1-2 cho hai nhóm,
# ARI = -1/9 (gần -0.1111).
assert abs(ari_changed - (-1/9)) < 1e-12
~~~

**Lưu ý:** phải đảm bảo các vị trí trong hai vector label ứng với **cùng một user_id theo đúng thứ tự**. Nếu không align theo ID, ARI sẽ đo sai hoàn toàn.

## 10. Ba lớp ổn định cần kiểm tra riêng

“Cluster ổn định” là một phát biểu chưa đủ cụ thể. Ít nhất phải nói rõ **ổn định đối với loại thay đổi nào**.

### 10.1. Ổn định theo seed/khởi tạo

K-means tìm nghiệm tối ưu cục bộ. Thử nhiều `random_state` với cùng dữ liệu và n_init phù hợp có thể cho kết quả khác nhau, đặc biệt với clusters chồng lấp.

Kiểm tra:

- Tính ARI giữa các lần fit trên **cùng 30 user**.
- Inertia và silhouette biến động bao nhiêu?
- Cụm ít người có biến mất hoặc đổi profile không?

Nếu seed variation rất lớn, phân khúc chưa đáng tin ngay trên cùng snapshot.

### 10.2. Ổn định theo bootstrap/subsampling

Thay tập huấn luyện bằng các mẫu với replacement hoặc subset:

- Fit mô hình trên từng mẫu.
- Gán nhãn cho **một tập đánh giá chung theo cùng ID**.
- So ARI với baseline hoặc so giữa các lần fit.
- Báo phân phối ARI và **mức lệch về kích thước, profile từng cụm**.

**Cảnh báo quan trọng:** Nếu bootstrap trên cùng 30 user rồi predict lại đúng 30 user đó, ta kiểm tra **độ nhạy của phép học với mẫu huấn luyện**, **không phải hiệu quả ngoài mẫu**. Dữ liệu rõ ba dải có thể cho ARI rất cao vì được tạo cố ý.

### 10.3. Ổn định theo nhiễu/thay đổi dữ liệu đầu vào

Biến orders_90d có thể lệch vì:

- Một booking đến muộn hoặc hoàn/hủy.
- Một user có dữ liệu thiếu/identity bị tách.
- AOV bị thay đổi do tiền tệ/đơn vị.
- Recency khác một ngày do timezone.

Tạo kịch bản perturbation **hợp lý với chất lượng đo lường**, không thêm nhiễu tùy ý rất lớn rồi gọi đó là điều kiện thực tế. Kiểm tra tỷ lệ người chuyển nhóm, ARI và profile.

### 10.4. Ổn định theo thời gian

Đây là kiểm tra **khác** bootstrap:

- Chốt feature window cho **30/11**.
- Xây feature window mới cho **31/12** theo cùng quy tắc.
- Dùng mô hình cũ để assign hoặc refit mô hình mới theo một quy trình được nêu rõ.
- So trên **user IDs đủ điều kiện có mặt ở cả hai kỳ**; báo thêm user mới và user rời population.
- So nhãn bằng ARI hoặc bảng chuyển nhóm sau **căn chỉnh nhãn có quy tắc**.
- Kiểm tra **thay đổi thật của hành vi** và **mẫu dữ liệu thay đổi**; không quy mọi chuyển cụm thành lỗi.

**ARI theo thời gian thấp không mặc định xấu**: người dùng có thể thực sự đổi nhu cầu, mùa cao điểm có thể ảnh hưởng recency/frequency. Cần phân biệt **drift nghiệp vụ mong đợi** với **model instability**.

## 11. Python: kiểm tra seed stability

Đoạn này tiếp nối bảng `customers` và ma trận `X` của các mục trước.

~~~python
import numpy as np
import pandas as pd

from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score

seed_rows = []

for seed in range(20):
    model_seed = KMeans(
        n_clusters=3,
        n_init=10,
        random_state=seed,
    )
    labels_seed = model_seed.fit_predict(X)

    seed_rows.append({
        "seed": seed,
        "ari_to_baseline": adjusted_rand_score(
            baseline_labels, labels_seed
        ),
        "inertia": model_seed.inertia_,
    })

seed_stability = pd.DataFrame(seed_rows)
print(seed_stability.describe().round(4))

assert len(seed_stability) == 20
assert seed_stability["ari_to_baseline"].between(-1, 1).all()
~~~

**Cách đọc:** nếu ARI giữa các seed gần 1, thuật toán ít nhạy với **khởi tạo** trên snapshot này. Nhưng nếu mọi seed tìm được cùng một phân hoạch vô nghĩa (ví dụ tách theo lỗi đơn vị của recency), seed stability vẫn cao. Vì thế nó không thể thay thế **profile và kiểm tra dữ liệu**.

## 12. Python: bootstrap ARI với tập đánh giá chung

Thiết kế dưới đây:

1. Fit baseline k=3 trên `X` đã chuẩn hóa.
2. Bootstrap **30 dòng có replacement** trong mỗi lần lặp.
3. Fit K-means trên sample bootstrap.
4. **Predict cluster cho cùng 30 user gốc** bằng centroids mới.
5. Tính ARI trên **cùng thứ tự 30 user_id**, không căn tên nhãn theo số.
6. Tổng hợp median và phân vị của ARI qua các lần lấy mẫu.

~~~python
import numpy as np
import pandas as pd

from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score

rng = np.random.default_rng(2026)
bootstrap_aris = []
bootstrap_min_sizes = []

n = len(X)
n_rounds = 80

for b in range(n_rounds):
    idx = rng.choice(n, size=n, replace=True)

    fitted = KMeans(
        n_clusters=3,
        n_init=20,
        random_state=10000+b,
    ).fit(X[idx])

    # Các predicted_labels đều dành cho CÙNG 30 user gốc,
    # đúng thứ tự rows của X.
    predicted_labels = fitted.predict(X)

    bootstrap_aris.append(
        adjusted_rand_score(
            baseline_labels, predicted_labels
        )
    )

    boot_sizes = np.bincount(
        predicted_labels, minlength=3
    )
    bootstrap_min_sizes.append(int(boot_sizes.min()))

stability_summary = pd.DataFrame({
    "ari_to_baseline": bootstrap_aris,
    "min_cluster_size_on_reference": bootstrap_min_sizes,
})

print(
    stability_summary.describe(
        percentiles=[0.10, 0.50, 0.90]
    ).round(4)
)

assert len(stability_summary) == 80
assert stability_summary["ari_to_baseline"].between(-1, 1).all()

print(
    "ARI median:",
    np.median(bootstrap_aris),
    "ARI P10:",
    np.quantile(bootstrap_aris, 0.10),
)
~~~

### 12.1. Những gì bài bootstrap này **không** bảo đảm

- Không phải kiểm thử mô hình trên tập user tương lai độc lập.
- Không đo chính xác **confidence interval thống kê** cho một ARI dân số chưa xác định; các phân vị ở đây là **độ nhạy mô phỏng theo bootstrap design**.
- Scaler đã được **giữ cố định** ở `X` để cô lập độ nhạy của K-means khi thay sample. Nếu muốn kiểm tra **pipeline đầy đủ**, phải resample dữ liệu gốc, **refit scaler chỉ trên bootstrap training**, rồi transform tập tham chiếu với scaler tương ứng trước predict.
- Nếu một số bootstrap sample tình cờ không có đủ điểm phân biệt cho k cụm, cần **ghi nhận fit failure**, không im lặng bỏ kết quả xấu. Trong ví dụ ba band mỗi band 10/30, nguy cơ này nhỏ nhưng không bằng 0.
- Không nên chỉ báo một mean ARI; xem **P10, median, cụm nhỏ và profile**.

### 12.2. Vì sao không so ARI trên đúng sample bootstrap?

Bootstrap với replacement có những user lặp nhiều lần và user không được lấy. ARI của một lần trên 30 dòng bootstrap **không có cùng bộ user** với lần khác, nên không so trực tiếp hai vector theo vị trí.

Giải pháp ở đây là **predict cùng bộ 30 user tham chiếu**. Một thiết kế khác là so trên **giao các user xuất hiện** trong hai subsample có kích thước đủ lớn, nhưng phải cân nhắc bias do dùng chỉ intersection và báo coverage.

## 13. Độ ổn định theo thay đổi đặc trưng

Nhiều cluster trông ổn khi thay seed, nhưng đổi một lựa chọn tính feature đã thay hẳn nhãn.

### 13.1. Những lựa chọn cần stress test

- `orders_90d` vs `orders_60d`.
- Recency tính theo **booking completed** vs **booking created**.
- AOV tính trên **booking hợp lệ** vs thêm booking bị hủy.
- StandardScaler vs RobustScaler.
- Log-transform cho biến phân phối lệch.
- Bỏ một feature tương quan mạnh.
- Cho recency trọng số lớn hơn nếu business reason có cơ sở.
- Cách xử lý người chưa có booking (recency undefined): giữ **population tách riêng**, không gán tùy tiện 9999 rồi để mô hình coi đó là tín hiệu cực lớn.

**Không làm hàng trăm biến thể rồi báo biến thể có ARI/silhouette đẹp nhất như kết quả tiền xác định.** Phải giải thích phạm vi nhạy cảm và lý do chọn bộ đặc trưng.

### 13.2. Python: kiểm tra scaler sensitivity

~~~python
from sklearn.preprocessing import RobustScaler
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score

X_robust = RobustScaler().fit_transform(
    customers[FEATURES].astype(float)
)

robust_model = KMeans(
    n_clusters=3,
    n_init=30,
    random_state=2026,
)
robust_labels = robust_model.fit_predict(X_robust)

print(
    "ARI StandardScaler vs RobustScaler:",
    adjusted_rand_score(baseline_labels, robust_labels)
)
print(
    "Silhouette on robust-scaled space:",
    silhouette_score(X_robust, robust_labels)
)
~~~

**Chú ý khi so silhouette:** silhouette trên `X` và `X_robust` dùng **hai không gian khoảng cách khác nhau**. Chênh lệch không chỉ nói phân hoạch nào tốt hơn, mà còn phản ánh phép biến đổi đã đổi metric. Dùng **ARI trên cùng user** để xem membership thay đổi; xem profile nghiệp vụ và mục tiêu để đánh giá tác động.

### 13.3. Python: thêm nhiễu nhỏ theo đơn vị gốc

~~~python
import numpy as np

rng_noise = np.random.default_rng(2027)
noisy = customers[FEATURES].copy().astype(float)

# Chỉ minh họa một kịch bản perturbation,
# không khẳng định đây là phân phối lỗi thật.
noisy["avg_booking_value_m_vnd"] += rng_noise.normal(
    loc=0.0, scale=0.05, size=len(noisy)
)
noisy["recency_days"] += rng_noise.integers(
    -1, 2, size=len(noisy)
)

noisy["avg_booking_value_m_vnd"] = (
    noisy["avg_booking_value_m_vnd"].clip(lower=0.01)
)
noisy["recency_days"] = (
    noisy["recency_days"].clip(lower=0)
)

# Dùng scaler đã fit từ snapshot training.
X_noisy = scaler.transform(noisy[FEATURES])

# Không refit để đo độ nhạy của assignment
# với input thay đổi nhỏ.
new_assignments = baseline_model.predict(X_noisy)

from sklearn.metrics import adjusted_rand_score

print(
    "ARI under defined small input noise:",
    adjusted_rand_score(baseline_labels, new_assignments)
)
~~~

Nếu nhiều người đổi nhãn do recency lệch 1 ngày hoặc AOV lệch 0,05 triệu VND, đây là tín hiệu **ranh giới nhạy**, cần xem confidence/margin và yêu cầu tác nghiệp.

Nếu không ai đổi nhãn, điều đó chỉ cho thấy **độ bền trước kiểu nhiễu cụ thể đã chọn**, không chứng minh độ bền trước tất cả sai số hoặc thay đổi hành vi.

## 14. Đọc profile bằng đơn vị kinh doanh, không bằng centroid z-score

Một centroid chuẩn hóa \([-0{,}8,-0{,}5,+1{,}2]\) khó giải thích với người ra quyết định. Cần dịch về:

- Số booking/90 ngày.
- Giá trị trung bình/booking theo triệu VND.
- Số ngày từ booking gần nhất.
- Số user và tỷ trọng trong population.
- Phân phối trong cụm, không chỉ mean.
- Biến phụ trợ **không dùng fit** để kiểm tra giá trị kinh doanh/độ tin cậy, nhưng phải có tại đúng thời điểm và không được lấy hậu kết quả.

### 14.1. Python lập bảng profile sau huấn luyện

~~~python
import pandas as pd

profile = (
    customer_eval.groupby("cluster")
    .agg(
        n_users=("user_id", "nunique"),
        mean_orders=("orders_90d", "mean"),
        median_orders=("orders_90d", "median"),
        mean_booking_value_m_vnd=(
            "avg_booking_value_m_vnd", "mean"
        ),
        mean_recency_days=("recency_days", "mean"),
        median_recency_days=("recency_days", "median"),
        mean_silhouette=("silhouette", "mean"),
        min_silhouette=("silhouette", "min"),
    )
)

profile["share_users"] = (
    profile["n_users"] / profile["n_users"].sum()
)

# Cluster IDs là số kỹ thuật, không có tên cố định.
ordered_ids = (
    profile.sort_values("mean_orders").index.tolist()
)

name_by_cluster = {
    ordered_ids[0]: "Tan_suat_thap",
    ordered_ids[1]: "Tan_suat_trung_binh",
    ordered_ids[2]: "Tan_suat_cao",
}

customer_eval["segment_name"] = (
    customer_eval["cluster"].map(name_by_cluster)
)
profile["segment_name"] = profile.index.map(
    name_by_cluster
)

print(profile.sort_values("mean_orders").round(3))

assert profile["n_users"].sum() == 30
assert abs(profile["share_users"].sum() - 1.0) < 1e-12
assert customer_eval["segment_name"].notna().all()
~~~

Tên `Tan_suat_thap`, `Tan_suat_trung_binh`, `Tan_suat_cao` là **nhãn mô tả theo thứ tự mean orders**, không bảo đảm rằng các cụm khác nhau **chỉ** ở tần suất. Có thể đổi thành mô tả chi tiết hơn **sau khi xem cả AOV và recency**:

- “Đặt thưa, giá trị thấp, lần cuối xa”.
- “Đặt đều, giá trị vừa”.
- “Đặt nhiều, giá trị cao, gần đây”.

Những tên đó chỉ thích hợp khi **profile thực tế từ model** ủng hộ đủ ba tính chất. Đừng tự áp mô tả của band thiết kế lên cluster nếu kết quả fit khác.

### 14.2. Profile mean không đủ

Hai cụm có mean orders giống nhau vẫn có thể khác:

- Một cụm có hầu hết user đặt 6 lần.
- Một cụm gồm nửa user đặt 1 lần, nửa user đặt 11 lần.

Cùng mean \(\approx6\), nhưng phân phối và nhu cầu vận hành khác.

Nên xem **median, IQR/P10–P90, hình dạng phân phối, tỷ lệ outlier**, và bản ghi ở ranh giới. Đặc biệt với chi tiêu, mean có thể bị vài user cực lớn kéo lên.

### 14.3. Không chứng minh giá trị nhóm bằng cùng biến đã dùng tạo nhóm

Nếu clustering dùng `orders_90d`, rồi kết luận:

> “Nhóm orders cao có nhiều booking hơn nhóm orders thấp, nên segmentation mang lại giá trị.”

Đó là **hệ quả định nghĩa**. Việc cùng biến vừa tạo cụm vừa kiểm chứng sự khác biệt không phải **external validation**.

Một đánh giá sâu hơn cần:

- Outcome có **ý nghĩa nhưng không dùng để fit**, ví dụ churn/booking trong **30 ngày sau ngày chốt**.
- Đảm bảo outcome **chỉ được dùng sau khi mô hình và phân khúc đã được cố định**.
- Kiểm tra sample selection, cohort maturity và calendar effects.
- Nếu muốn biết **can thiệp theo nhóm có làm tăng kết quả**: cần A/B test hoặc thiết kế causal phù hợp.

Sự khác biệt outcome quan sát giữa nhóm không chứng minh **tác động nguyên nhân của tư cách thành viên nhóm**.

## 15. Từ profile tới khả năng hành động

### 15.1. Một phân khúc “có thể diễn giải” cần trả lời gì?

Một mô tả thực dụng cho mỗi nhóm gồm:

1. **Ai?** Định nghĩa đơn vị (user hay account), số người, tỷ trọng trong population.
2. **Khác gì?** Feature đặc trưng, có đơn vị và mức phân tán.
3. **Vì sao khác?** Giả thuyết về nhu cầu, **không khẳng định cơ chế nhân quả** từ clustering.
4. **Hành động khả thi?** Sản phẩm có thể thay đổi gì khác nhau theo nhu cầu?
5. **Đo giá trị bằng gì?** Outcome/guardrail phù hợp, t0 và đơn vị phân bổ.
6. **Có rủi ro gì?** Quyền xử lý, fairness, chi phí vận hành, lỗi nhầm nhóm và drift.

### 15.2. Bảng hành động minh họa

| Profile có thể quan sát | Giả thuyết cần kiểm tra | Can thiệp thử nghiệm có thể cân nhắc | Metric và guardrail |
| --- | --- | --- | --- |
| **Đặt ít, recency cao** | Có thể gặp trở ngại quay lại hoặc nhu cầu theo mùa | Đơn giản hóa tìm lại booking cũ, tùy chọn nhắc khi có nhu cầu | Booking sau khi đủ cơ hội, unsubscribe/complaint |
| **Đặt đều, giá trị vừa** | Có thể cần thao tác lặp dễ hơn | Gợi ý đặt lại, mẫu booking | Time-to-complete, booking success, lỗi |
| **Đặt nhiều, giá trị cao** | Có thể cần quản lý nhiều đơn | Dashboard quản lý nhiều booking | Thời gian thao tác, error rate, retention account |

Bảng này **không phải đề xuất tự động triển khai**. Phải kiểm tra nhu cầu thật, policy, quy mô đủ lớn và đo tác động. Không nên đưa ra giá hoặc quyền lợi bất lợi dựa chỉ vào cluster không giám sát.

### 15.3. Tiêu chí “đủ rõ để giao cho đội vận hành”

Có thể áp một rubric 0–2 điểm cho từng tiêu chí:

| Tiêu chí | 0 điểm | 1 điểm | 2 điểm |
| --- | --- | --- | --- |
| **Tên dễ hiểu** | Chỉ cluster ID | Có mô tả mơ hồ | Có đặc trưng và đơn vị rõ |
| **Khác biệt nghiệp vụ** | Không rõ | Có một khác biệt yếu | Có khác biệt nhất quán và hữu ích |
| **Độ ổn định** | Thường đổi nhóm khó giải thích | Trung bình, có ngoại lệ | Ổn theo perturbation liên quan |
| **Quy mô/coverage** | Quá ít hoặc thiếu dữ liệu | Vừa đủ một ứng dụng hạn chế | Đủ cho mục đích và giám sát |
| **Đường hành động** | Không có | Giả thuyết chung | Có action, owner và cách đánh giá |
| **Rủi ro/quyền dữ liệu** | Không được kiểm tra | Kiểm tra một phần | Có review phù hợp và guardrail |

Rubric chỉ là **công cụ thảo luận nội bộ**; không phải điểm chuẩn học thuật hoặc ngưỡng được chứng minh. Nên chốt rubric **trước khi so sánh các phương án**, giữ record người đánh giá và lý do.

## 16. Trực quan hóa: silhouette plot, profile và uncertainty

### 16.1. Biểu đồ silhouette per cluster

Một silhouette plot nên:

- Nhóm các thanh điểm số theo cluster, thường sắp xếp tăng dần trong từng cluster.
- Có đường dọc mean silhouette toàn mẫu.
- Hiển thị kích thước mỗi cluster.
- Nhìn thấy điểm âm và điểm gần 0.
- Dùng cùng chuẩn hóa/metric như khi chấm.

Không cắt phần **âm** ở trục ngang để mọi điểm trông tốt.

### 16.2. Python vẽ phân bố silhouette

~~~python
import matplotlib.pyplot as plt
import numpy as np

fig, ax = plt.subplots(figsize=(9, 5.2))

y_lower = 10
for cluster_id in sorted(np.unique(baseline_labels)):
    scores = np.sort(
        sil[baseline_labels == cluster_id]
    )

    n_cluster = len(scores)
    y_upper = y_lower + n_cluster

    ax.fill_betweenx(
        np.arange(y_lower, y_upper),
        0,
        scores,
        alpha=0.6,
    )

    ax.text(
        -0.15,
        y_lower + n_cluster/2,
        f"C{cluster_id} (n={n_cluster})",
        fontsize=9,
    )
    y_lower = y_upper + 10

ax.axvline(
    overall_sil, linestyle="--",
    label=f"Mean silhouette={overall_sil:.3f}",
)
ax.axvline(0, linewidth=1)

ax.set(
    title="Silhouette theo cụm — dữ liệu giả lập",
    xlabel="Silhouette của từng user",
    ylabel="Người dùng (sắp theo cụm)",
)
ax.set_xlim(-0.25, 1.0)
ax.set_yticks([])
ax.legend()
plt.tight_layout()
plt.show()
~~~

### 16.3. Profile chart có đơn vị

Nên đặt ba biểu đồ **riêng** hoặc small multiples có nhãn:

- X: cluster profile name.
- Y: mean/median orders, **booking/90 ngày**.
- Y khác: mean AOV, **triệu VND/booking**.
- Y khác: recency, **ngày** (thấp hơn nghĩa là gần đây hơn).

**Không đặt các đơn vị khác nhau trên một trục và gọi chiều cao bar là “mức tốt”.** Có thể dùng heatmap z-score để khám phá, nhưng luôn có một bảng giá trị gốc cho stakeholder.

### 16.4. Biểu đồ stability cần nêu phép perturbation

- Box/violin hoặc histogram của **bootstrap ARI** với n_rounds và cách lấy mẫu.
- Line plot ARI giữa các **tháng** với cùng population giao nhau và tỷ lệ overlap.
- Sankey/transition matrix nếu đã **căn chỉnh tên cụm có quy tắc**.
- Bảng thay đổi median và size từng cụm theo tháng.

Không gọi khoảng giữa P10–P90 bootstrap ARI là **“CI 80% cho segmentation accuracy”**. ARI không đo accuracy so với ground truth và bootstrap design ở đây chỉ kiểm tra sự nhạy.

## 17. R base: xây dữ liệu, K-means và silhouette

Ví dụ **base R** dưới đây độc lập với Python. Không dùng package ngoài cho silhouette để người học có thể đối chiếu công thức.

### 17.1. Dựng đúng 30 user

~~~r
low_orders <- c(1,2,2,3,1,2,3,2,1,3)
mid_orders <- c(4,5,6,5,7,6,4,5,7,6)
high_orders <- c(10,11,12,14,13,11,12,15,14,13)

low_aov <- c(.8,.9,1,1.1,.9,1,1.2,1,.8,1.1)
mid_aov <- c(1.6,1.8,1.9,1.7,2,1.8,1.5,1.9,1.7,2.1)
high_aov <- c(2.9,3.1,3.3,3.6,3.4,3.2,3.8,3.5,3.9,3.7)

low_recency <- c(72,65,59,62,75,68,57,64,78,60)
mid_recency <- c(32,24,21,27,19,30,34,23,26,18)
high_recency <- c(12,8,9,6,7,11,5,8,4,6)

customers <- data.frame(
  user_id=sprintf("U%02d", 1:30),
  orders_90d=c(low_orders,mid_orders,high_orders),
  avg_booking_value_m_vnd=c(low_aov,mid_aov,high_aov),
  recency_days=c(low_recency,mid_recency,high_recency),
  scenario_band=rep(c("thua","deu","thuong_xuyen"),each=10),
  stringsAsFactors=FALSE
)

features <- c(
  "orders_90d",
  "avg_booking_value_m_vnd",
  "recency_days"
)

stopifnot(
  nrow(customers)==30,
  !anyDuplicated(customers$user_id),
  !anyNA(customers[,features]),
  all(customers$orders_90d>=1),
  all(customers$recency_days>=0)
)

print(aggregate(
  customers[,features],
  list(scenario_band=customers$scenario_band),
  mean
))
~~~

### 17.2. K-means trên dữ liệu chuẩn hóa

~~~r
# stats::scale và stats::kmeans dùng trong base/recommended R.
z <- scale(customers[,features])

set.seed(2026)
fit <- kmeans(
  z,
  centers=3,
  nstart=30,
  iter.max=100
)

stopifnot(
  length(fit$cluster)==30,
  length(unique(fit$cluster))==3,
  sum(fit$size)==30
)

customers$cluster <- fit$cluster

print(fit$size)
print(aggregate(
  customers[,features],
  list(cluster=customers$cluster),
  mean
))
~~~

### 17.3. Tính silhouette thủ công theo công thức

~~~r
silhouette_manual <- function(x, labels) {
  x <- as.matrix(x)
  labels <- as.vector(labels)
  n <- nrow(x)
  groups <- unique(labels)

  if (length(groups)<2 || length(groups)>=n) {
    stop("Silhouette needs 2..n-1 clusters")
  }

  d <- as.matrix(dist(x, method="euclidean"))
  out <- numeric(n)

  for (i in seq_len(n)) {
    same <- which(labels==labels[i] & seq_len(n)!=i)

    # Theo quy ước: singleton cluster silhouette = 0.
    if (length(same)==0) {
      out[i] <- 0
      next
    }

    a <- mean(d[i,same])
    other_groups <- groups[groups!=labels[i]]

    b <- min(vapply(
      other_groups,
      function(g) mean(d[i,labels==g]),
      numeric(1)
    ))

    out[i] <- if (max(a,b)>0) {
      (b-a)/max(a,b)
    } else 0
  }

  out
}

sil <- silhouette_manual(z, fit$cluster)

stopifnot(
  length(sil)==30,
  all(is.finite(sil)),
  all(sil>=-1-1e-12),
  all(sil<=1+1e-12)
)

cat("Mean silhouette:", mean(sil), "\n")
print(tapply(sil, fit$cluster, mean))
print(tapply(sil<0, fit$cluster, sum))
~~~

Trong một pipeline lớn, nên dùng hàm silhouette từ thư viện đã được kiểm thử và quản lý dependency, thay vì tái viết thủ công. Đoạn R ở đây để **làm rõ công thức** và tạo cách đối chiếu với Python.

## 18. R base: tự tính ARI và bootstrap stability

### 18.1. Công thức Adjusted Rand Index

Với hai phân hoạch của cùng \(n\) user, lập bảng giao \(n_{ij}\) giữa cụm \(i\) của phép A và cụm \(j\) của phép B.

Đặt:

\[
A=\sum_{i,j}\binom{n_{ij}}2,\quad
R=\sum_i\binom{n_{i\cdot}}2,\quad
C=\sum_j\binom{n_{\cdot j}}2,\quad
N=\binom n2.
\]

Với \(N>0\), kỳ vọng theo mô hình hiệu chỉnh:

\[
E=\frac{RC}{N}.
\]

Khi mẫu số khác 0:

\[
\boxed{
ARI=\frac{A-E}{\frac12(R+C)-E}.
}
\]

### 18.2. Base R implementation

~~~r
comb2 <- function(x) {
  x*(x-1)/2
}

ari_manual <- function(label_a, label_b) {
  stopifnot(length(label_a)==length(label_b))
  n <- length(label_a)
  if (n<2) return(NA_real_)

  tab <- table(label_a, label_b)
  A <- sum(comb2(tab))
  R <- sum(comb2(rowSums(tab)))
  C <- sum(comb2(colSums(tab)))
  N <- comb2(n)

  expected <- R*C/N
  denom <- (R+C)/2 - expected

  if (abs(denom)<1e-12) return(NA_real_)
  (A-expected)/denom
}

a <- c(0,0,0,1,1,1)
b <- c(9,9,9,3,3,3)
c <- c(3,3,9,3,9,9)

stopifnot(
  isTRUE(all.equal(ari_manual(a,b),1.0)),
  isTRUE(all.equal(ari_manual(a,c),-1/9))
)

cat("ARI when labels merely permute:", ari_manual(a,b), "\n")
~~~

Khi mọi đối tượng nằm một cụm hoặc các phân hoạch suy biến, mẫu số điều chỉnh có thể bằng 0. Hàm đơn giản này trả **NA**, không cố gán một con số có vẻ hợp lệ; thư viện có thể có quy ước riêng. Với k=3 trong ví dụ, việc so ARI giữa các phân hoạch hợp lệ không gặp trường hợp ấy.

### 18.3. R bootstrap trên cùng tập tham chiếu

~~~r
assign_nearest_centroid <- function(x, centers) {
  x <- as.matrix(x)
  centers <- as.matrix(centers)

  squared_dist <- sapply(
    seq_len(nrow(centers)),
    function(j) {
      dif <- sweep(x, 2, centers[j,], "-")
      rowSums(dif*dif)
    }
  )

  # max.col trên -distance tương đương argmin distance.
  max.col(-squared_dist, ties.method="first")
}

set.seed(2027)

boot_ari <- numeric(60)

for (b in seq_along(boot_ari)) {
  idx <- sample.int(
    nrow(z), size=nrow(z), replace=TRUE
  )

  boot_fit <- kmeans(
    z[idx,,drop=FALSE],
    centers=3,
    nstart=20,
    iter.max=100
  )

  predicted <- assign_nearest_centroid(
    z, boot_fit$centers
  )

  # Cùng 30 user gốc, không cần căn tên label.
  boot_ari[b] <- ari_manual(
    fit$cluster, predicted
  )
}

cat("Bootstrap ARI median:", median(boot_ari), "\n")
cat("Bootstrap ARI P10/P90:",
    quantile(boot_ari,c(.10,.90)), "\n")

stopifnot(
  all(is.finite(boot_ari)),
  all(boot_ari<=1+1e-12),
  all(boot_ari>=-1-1e-12)
)
~~~

**Điểm cần nhớ:** R code đóng băng scaler trong `z` như ví dụ Python, do đó chỉ kiểm tra sensitivity của **bước fit K-means khi resample**, không phải robustness khi scaler cũng thay đổi. Nếu một bootstrap sample bị lỗi vì không có đủ điểm phân biệt, production code cần **try/catch + ghi failure rate**; tuyệt đối không báo chỉ những vòng thành công.

## 19. Đánh giá qua thời gian: ổn định theo tên nhóm khác biến động thật

Một kiểm tra cần cho triển khai thực tế:

| Thời kỳ | Snapshot features | Tập user đủ điều kiện | Mô hình/Scaler |
| --- | --- | --- | --- |
| **t0** | Dữ liệu 90 ngày đến 30/11 | P0 | Fit v1 |
| **t1** | Dữ liệu 90 ngày đến 31/12 | P1 | Dùng v1 predict hoặc refit v2 theo plan |
| **So sánh** | Cùng feature contract | \(P0\cap P1\) cho pairwise ARI | Cần định nghĩa alignment/transition |

### 19.1. Hai câu hỏi khác nhau

**Câu A — Assignment drift dưới model cố định:**

Giữ scaler/centroids v1, đưa feature tháng mới vào predict. Nếu user đổi nhóm, có thể do **hành vi đổi**, không nhất thiết do mô hình không ổn định.

**Câu B — Refit stability:**

Refit scaler + clustering v2 theo dữ liệu tháng mới, rồi so trên một **panel đủ điều kiện chung** với quy trình rõ. Nếu nhiều người đổi nhãn dù feature ít đổi, có thể do **model drift/instability**.

**Không trộn hai câu hỏi** rồi gọi chung “churn cụm”.

### 19.2. Tên nhãn thay đổi là vấn đề riêng

Nếu cụm 0 của v1 tương ứng cụm 2 của v2, ARI vẫn có thể 1. Khi báo transition matrix với nhãn nghiệp vụ, phải:

- Căn cụm theo **profile centroid ở cùng thang đo** hoặc overlap thành viên và một quy tắc được xác định trước.
- Ghi rõ nếu một cụm **tách thành hai** hoặc hai cụm **gộp lại**.
- Không ép 1:1 mapping nếu cấu trúc thực đã đổi.
- Không đổi tên “nhóm giá trị cao” chỉ dựa cluster_id số.

### 19.3. Không được chọn panel chỉ theo người “vẫn cùng cụm”

Nếu lấy những người không đổi nhóm rồi tính stability, ARI sẽ bị thổi lên do **lọc theo outcome cần đo**. Panel phải dựa trên **quy tắc eligibility/quyền xử lý định trước**. Người mới hoặc người rời population được báo ở chỉ số coverage/turnover riêng.

### 19.4. Không so hai mẫu có user_ids không align

ARI đòi hai label vectors đặt trên **cùng các thực thể**. Ví dụ:

~~~python
# Ví dụ interface cho một snapshot khác (chưa có dữ liệu thật):
# current_df và future_df phải có user_id unique,
# cùng feature schema, sau đó chỉ giữ giao user_id.
#
# common = (
#     current_df[["user_id", "cluster_v1"]]
#     .merge(
#         future_df[["user_id", "cluster_v2"]],
#         on="user_id",
#         validate="one_to_one",
#     )
# )
#
# score = adjusted_rand_score(
#     common["cluster_v1"],
#     common["cluster_v2"],
# )
#
# report: score, len(common), coverage of P0/P1,
# migration and feature drift separately.
~~~

**Không** lập một `future_df` giả với nhãn ngẫu nhiên rồi công bố ARI như đánh giá thời gian thực. Bài này chỉ có **một snapshot 30/11**, nên temporal stability là **kế hoạch kiểm tra**, chưa có số đo thực nghiệm.

## 20. Kiểm tra chất lượng, fairness và suy luận

### 20.1. Data QA trước clustering

| Kiểm tra | Tại sao quan trọng |
| --- | --- |
| **user_id duy nhất** | Một user nhiều dòng làm sai trọng số |
| **Cửa sổ 90 ngày đủ quan sát** | Khách mới 3 ngày không so trực tiếp khách đủ 90 ngày |
| **booking_id và trạng thái** | Retry làm phình frequency và value |
| **AOV đúng đơn vị** | VND vs triệu VND tạo khoảng cách sai |
| **recency_days hợp lệ** | Recency âm hoặc >90 với population active là dấu hiệu lỗi |
| **missingness** | Median imputation có thể tạo cụm “thiếu dữ liệu” |
| **outliers** | Một khách cực lớn chi phối centroid |
| **quy tắc user/account** | Một user nhiều account có profile khác account |
| **timezone/event_ts** | Recency sai ngày |
| **schema version** | Đổi event_name hoặc cách tính booking |
| **quyền/consent** | Không dùng dữ liệu không được phép |
| **population coverage** | 30 active users không đại diện toàn bộ registered users |
| **fairness/proxy variables** | Một nhóm có thể vô tình phân biệt đối xử qua proxy |

### 20.2. Cluster không phải ground truth

Không nên gọi một phân khúc “VIP” hay “rủi ro cao” chỉ vì profile orders/AOV/recency. Các nhãn mang hàm ý quyền lợi hoặc rủi ro cần **định nghĩa nghiệp vụ riêng, policy và kiểm chứng**.

### 20.3. Tách discovery khỏi confirmation

Có thể dùng clustering để phát hiện **giả thuyết**:

> “Nhóm có nhiều booking và recency thấp có thể thích công cụ quản lý nhiều booking.”

Muốn xác nhận:

1. Xác định outcome từ dữ liệu **ngoài thời kỳ fit**.
2. Kiểm tra độ ổn định và calibration trên snapshot mới.
3. Làm nghiên cứu định tính hoặc survey nếu phù hợp.
4. Nếu đề xuất can thiệp, dùng **A/B test** hoặc thiết kế causal, với đơn vị randomization đúng.
5. Bảo vệ guardrails về trải nghiệm, chi phí, fairness và quyền riêng tư.

**Khác biệt outcome quan sát giữa cụm** có thể do biến nền và selection, không phải do “thuộc cụm” gây ra kết quả.

### 20.4. Một cluster có silhouette thấp có thể có giá trị

Ví dụ, một nhóm nhỏ đặt nhiều booking nhưng AOV thấp có thể cần công cụ **tối ưu chi phí**. Nếu nó giao thoa nhiều với nhóm đặt đều, silhouette thấp nhưng **đường hành động rõ**. Không nhất thiết xóa nhóm này vì điểm silhouette xấu.

Đổi lại, việc nhóm có đường hành động hấp dẫn cũng không chứng minh nhóm đó tồn tại ổn định. Cần phối hợp **độ tách biệt, độ ổn định, khả năng diễn giải, hành động và rủi ro**.

## 21. Quy trình chọn và vận hành phân khúc đề xuất

### Bước 1 — Đặt câu hỏi và đơn vị quyết định

Ví dụ: “Ở cấp user, nên thử trải nghiệm nào khác nhau theo tần suất đặt thuê?” Không bắt đầu từ một tập feature sẵn có rồi tự tìm câu chuyện theo cụm.

### Bước 2 — Viết feature contract

- Cửa sổ, mốc t0, timezone.
- Booking đủ điều kiện và giá trị tiền tệ.
- Grain user/account.
- Missingness, khách mới, khách không có booking.
- Quyền thu thập/sử dụng.
- Owner và phiên bản feature.

### Bước 3 — Kiểm tra phân phối và baseline

Xem histogram, correlation, outlier, missing rate; thử baseline quy tắc đơn giản nếu dễ giải thích hơn clustering.

### Bước 4 — Huấn luyện vài phương án có lý do

Thử k phù hợp với năng lực vận hành, scaler và thuật toán phù hợp loại dữ liệu. **Giữ các biến đầu vào và ngày chốt thống nhất** khi so k.

### Bước 5 — Đọc silhouette chi tiết

Mean, per-cluster, negative fraction, sizes; kiểm tra các nhóm quá nhỏ và những user biên.

### Bước 6 — Stress test stability

- Multi-seed.
- Bootstrap/subsample.
- Nhiễu trong phạm vi lỗi hợp lý.
- Thử scaler/feature contract.
- Khi có snapshot tiếp theo: đánh giá temporal drift và transition.

### Bước 7 — Profile và diễn giải

Dùng giá trị gốc với đơn vị, median/phân vị, profile đủ mẫu; đặt tên cụm **sau** khi xem kết quả thật, không từ ID số.

### Bước 8 — Review actionability và rủi ro

Xác định owner, action, metric, chi phí, fairness/privacy. Nếu mọi nhóm nhận cùng một hành động, phân khúc có thể không đáng bảo trì.

### Bước 9 — Giữ version và giám sát

Lưu:

- Feature contract/version và cutoff.
- Scaler parameters, algorithm, hyperparameters, random seed.
- Snapshot training và population.
- Mapping tên nhóm theo phiên bản.
- Profile/sizes/silhouette/stability metrics.
- QA, coverage, drift và điều kiện refit.

### Bước 10 — Kiểm chứng tác động

Chỉ khi có định nghĩa can thiệp và thiết kế kiểm định hợp lệ mới kết luận cá nhân hóa theo phân khúc **gây cải thiện** outcome. Phân tích mô tả trước đó là **giả thuyết hỗ trợ quyết định**, không tự là chứng minh causal.

## 22. Bài tập thực hành

Sử dụng **bộ dữ liệu giả lập 30 user** ở mục 5–18, trừ khi bài ghi rõ một ví dụ riêng. Không cộng dữ liệu của ví dụ silhouette bốn điểm hoặc ví dụ ARI sáu điểm vào bảng 30 user.

### Bài 1 — Ba trụ cột

Giải thích sự khác nhau giữa silhouette, độ ổn định và khả năng diễn giải. Cho một ví dụ score silhouette cao nhưng không có hành động kinh doanh rõ.

### Bài 2 — Công thức silhouette

Với \(a(i)=2\), \(b(i)=7\), tính \(s(i)\). Nếu \(a(i)=8\), \(b(i)=5\), silhouette bằng bao nhiêu và gợi ý điều gì?

### Bài 3 — Bốn điểm một chiều

Với A={0,2}, B={8,10}, tính silhouette từng điểm và mean silhouette. Vì sao không thể suy ra các nhóm này có nhu cầu khác nhau?

### Bài 4 — Khi silhouette không xác định

Giải thích trường hợp k=1, k=n và singleton cluster. Vì sao silhouette=0 của singleton là quy ước tính toán?

### Bài 5 — Đơn vị feature

Ba đặc trưng orders_90d, AOV triệu VND và recency_days có đơn vị nào? Nếu AOV được lưu theo **VND** ở một kỳ và **triệu VND** ở kỳ khác, sai sót nào xảy ra khi fit Euclidean K-means?

### Bài 6 — Data grain

Nếu một khách U01 có 10 event trong khi U02 có 1 event, vì sao cluster trực tiếp trên event rows có thể làm sai phân khúc user? Nêu đúng cách tổng hợp.

### Bài 7 — Band thiết kế và cụm học được

Kể tên ba band mô phỏng, giá trị mean orders tương ứng. Có được dùng scenario_band như feature hoặc ground truth của khách hàng thật không?

### Bài 8 — Chọn k

Với k=2 có silhouette cao hơn k=3 một chút nhưng nhóm k=3 dễ giải thích hơn, đề xuất các tiêu chí cần xem trước khi chốt. Có nên chọn k=3 chỉ vì nghiệp vụ muốn ba tên segment không?

### Bài 9 — Mean silhouette che cụm nhỏ

Một mô hình có cụm 90% user silhouette 0,8 và cụm 10% user silhouette -0,2. Mean silhouette là bao nhiêu? Có nên xóa cụm nhỏ ngay không?

### Bài 10 — Hoán vị label

Hai phân hoạch trên cùng 6 user là [0,0,0,1,1,1] và [9,9,9,3,3,3]. Tính ARI và giải thích vì sao literal label accuracy có thể bằng 0.

### Bài 11 — Membership thay đổi

Với A=[0,0,0,1,1,1] và C=[3,3,9,3,9,9], sử dụng công thức ARI ở mục 18 để kiểm tra kết quả -1/9. Có được nói chỉ vì ARI âm nên dữ liệu phải có lỗi không?

### Bài 12 — Seed stability

Chạy Python mục 11. Nếu mọi seed cho ARI gần 1 nhưng clustering chia theo một cột sai đơn vị, kết luận đúng là gì?

### Bài 13 — Bootstrap stability

Chạy Python mục 12 và giải thích vì sao phải predict labels cho **cùng 30 user tham chiếu**. Median/P10 ARI cao chứng minh những gì, **không** chứng minh điều gì?

### Bài 14 — Scaler sensitivity

Chạy StandardScaler và RobustScaler như mục 13. Nếu ARI giữa hai bộ nhãn giảm, tại sao không được so trực tiếp hai mean silhouettes như thể cùng không gian khoảng cách?

### Bài 15 — Khi đổi tháng

Giả sử có snapshot 31/12 cùng feature contract. Phân biệt assignment drift dưới v1 và thay đổi do refit v2; cần báo coverage nào khi có khách mới và khách rời population?

### Bài 16 — Profile và đơn vị

Viết profile của một cluster giả lập có mean orders=5,5; AOV=1,8 triệu VND; recency=25,4 ngày. Đề xuất tên không phóng đại tính chất.

### Bài 17 — Outcome tương lai

Vì sao không được dùng bookings_next_30d để chia cluster tại 30/11, nhưng có thể dùng nó để **đánh giá bên ngoài** sau khi cố định phân khúc và tới đủ ngày quan sát?

### Bài 18 — K-means và dữ liệu mixed

Nếu thêm city categorical và account_type, vì sao không được gán city=1,2,3 rồi dùng Euclidean ngay? Đề xuất hai hướng xử lý có điều kiện.

### Bài 19 — Phân cụm trên dữ liệu chỉ có 30 user

Những kết luận nào quá mạnh khi nhìn silhouette cao và ARI bootstrap cao trong dữ liệu giả lập được thiết kế ba band? Cần thêm kiểm tra gì ở dữ liệu thật?

### Bài 20 — Actionability và rủi ro

Đề xuất một can thiệp thử nghiệm, primary outcome và hai guardrails cho nhóm “đặt nhiều/gần đây”. Vì sao chưa được nói can thiệp đó sẽ gây tăng booking?

### Bài 21 — Đọc profile theo thời gian

Một nhóm có cùng size và silhouette qua hai kỳ nhưng median recency tăng mạnh, AOV giảm. Có thể nói phân khúc ổn định về kinh doanh không? Nêu cách chẩn đoán.

### Bài 22 — Python end-to-end

Chạy các khối Python mục 6–14:

1. Kiểm tra 30 user, 3 features, không thiếu.
2. Thử k=2–6 và lưu silhouette, inertia, size.
3. Chọn k=3 làm candidate; tính silhouette per cluster.
4. Thực hiện 20 random seeds và 80 bootstrap rounds.
5. Tạo profile có tên mô tả.
6. Kiểm tra số điểm silhouette âm và tỷ trọng mỗi cụm.

Viết một đoạn kết luận giới hạn không vượt quá những gì mô phỏng cho biết.

### Bài 23 — R end-to-end

Chạy mục 17–18. Kiểm tra 30 user, thử K-means ba cụm, tính silhouette manual, ARI sáu điểm, bootstrap 60 rounds. Vì sao R và Python không bắt buộc cho **đúng từng cluster_id hay từng chuỗi ARI bootstrap**, dù cùng giả thuyết?

### Bài 24 — Báo cáo quyết định

Viết 6–8 câu cho lãnh đạo: có nên triển khai phân khúc mới vì silhouette nhìn cao? Phải nêu đủ tách biệt, ổn định, diễn giải, tính triển khai, fairness/privacy và kế hoạch đánh giá tác động.

### Gợi ý tự đối chiếu

1. **Bài 1:** Silhouette đo separation/compactness theo metric; stability đo sự nhạy khi seed/sample/features/time đổi; interpretability đo liệu profile có mô tả được và liên quan quyết định không. Có thể cluster theo một lỗi mã hóa rất rõ nhưng vô nghĩa kinh doanh.
2. **Bài 2:** Với a=2,b=7, \(s=5/7≈0,7143\). Với a=8,b=5, \(s=(5-8)/8=-3/8=-0,375\); điểm trung bình gần một cluster khác hơn.
3. **Bài 3:** \(s(0)=s(10)=7/9≈0,7778\); \(s(2)=s(8)=5/7≈0,7143\); mean \(47/63≈0,7460\). Nhóm số cách xa chỉ chứng minh hình học trong ví dụ.
4. **Bài 4:** k=1 thiếu other cluster; k=n thiếu within-cluster peers; singleton thường gán 0 theo quy ước, không tự phản ánh overlap.
5. **Bài 5:** booking/90 ngày, triệu VND/booking, ngày. Đổi đơn vị AOV 10^6 lần làm thang đo thay đổi nghiêm trọng; cần fix schema, unit trước scaler/model.
6. **Bài 6:** Event-level làm user nhiều event có trọng số nhiều hơn. Tổng hợp **một dòng/user_id**, dedup booking_id và tính feature cùng cửa sổ.
7. **Bài 7:** “Thưa” orders TB=2,0; “Đều”=5,5; “Thường xuyên”=12,5. Band thiết kế chỉ để tạo dữ liệu và hiểu quy tắc, không là nhãn sự thật ngoài đời.
8. **Bài 8:** So silhouette distribution, bootstrap ARI, size, profile, actionability, privacy, độ phức tạp; không áp k=3 chỉ vì muốn ba tên nếu dữ liệu không có cấu trúc phù hợp.
9. **Bài 9:** \(0,9(0,8)+0,1(-0,2)=0,70\). Cụm nhỏ có thể là ngoại lệ quan trọng, có thể là lỗi hoặc nhóm thật; kiểm tra data/profile/quyền xử lý trước.
10. **Bài 10:** **ARI=1**, vì cùng phân hoạch dù đổi nhãn. Literal label agreement theo số có thể =0 và không có ý nghĩa.
11. **Bài 11:** Bảng giao 2–1/1–2 có \(A=2,\ R=C=6,\ N=15,\ E=36/15=2,4\), ARI \(=(-0,4)/(3,6)=-1/9\). Giá trị âm nghĩa mức agreement kém hơn chance-adjusted reference, không chứng minh bug.
12. **Bài 12:** Seed stability cao chỉ nói **khởi tạo K-means ít ảnh hưởng** với snapshot/metric đã chọn. Cột sai đơn vị có thể tạo nhóm rất ổn nhưng không có nghĩa.
13. **Bài 13:** Hai bootstrap samples khác user/order/duplicates; predict trên cùng user để ARI có cơ sở so. ARI cao nói fit ít nhạy theo bootstrap design, không phải out-of-time accuracy hay giá trị kinh doanh.
14. **Bài 14:** StandardScaler và RobustScaler thay khoảng cách. So ARI để đo membership difference; xem profile, khả năng hành động, rủi ro và rationale cho scaler.
15. **Bài 15:** v1 predict dữ liệu tháng mới đo drift của assignment theo hành vi; refit v2 bổ sung biến thiên training/model. Báo \(|P0|,|P1|,|P0\cap P1|\) và tỷ lệ coverage, không chỉ ARI.
16. **Bài 16:** “Khách đặt đều, giá trị booking vừa và gần đây ở mức trung bình” với **5,5 booking/90 ngày**, **1,8 triệu VND/booking**, **25,4 ngày recency**; cần đối chiếu median/variance và profile model thật.
17. **Bài 17:** Dùng future outcome lúc fit là leakage. Sau khi khóa mô hình, có thể đánh giá trên outcome sau t0 với đủ follow-up và caveat selection; không gọi chênh lệch outcome là causal effect.
18. **Bài 18:** Category codes 1/2/3 không có độ lớn/khoảng cách thực. Có thể one-hot với weighting và sensitivity test, hoặc Gower + clustering phù hợp mixed-type; nhớ kiểm tra high-cardinality và category rarity.
19. **Bài 19:** Ba band được tạo rõ, n=30 nhỏ và không đại diện; silhouette/ARI cao không chứng minh phân khúc có thật hay áp dụng toàn khách. Cần independent snapshots, noise/outlier, sample drift, feature QA, user research, outcome và fairness.
20. **Bài 20:** Ví dụ thử dashboard quản lý nhiều booking; primary outcome có thể là **thời gian xử lý mỗi booking đủ điều kiện**, guardrails gồm **lỗi thao tác và khiếu nại**. Can thiệp chưa được thử nghiệm, nên chưa thể tuyên bố tác động.
21. **Bài 21:** Không: cùng membership/separation nhưng profile nghiệp vụ thay đổi mạnh. Cần xem unit/schema, seasonality, population, phân phối feature, recalibration và outcome; nêu cả identity stability và semantic stability.
22. **Bài 22:** Bảng có 30 user và ba feature; code in silhouette theo từng k, ARI seeds/bootstrap, per-cluster profile. Nhãn cụm có thể hoán vị; không phải ground truth. Kết luận chỉ về **cấu trúc trong mô phỏng** với scaler/metric đã chọn.
23. **Bài 23:** R và Python có thể có random initialization/sample khác, nhãn số khác, version thuật toán/tie resolution khác. Phải đối soát **counts, units, silhouette/ARI semantics**, không bắt từng cluster ID hoặc từng mẫu bootstrap bằng nhau.
24. **Bài 24:** Ví dụ: “Silhouette của phân khúc mới chỉ cho biết mức tách biệt theo thang đo đã chọn, không đủ để triển khai. Trước hết cần kiểm tra biến đầu vào, outlier, số cụm và silhouette âm theo cụm. Nhóm cần thử độ ổn định khi thay seed, sample và scaler, đồng thời đánh giá lại theo snapshot thời gian mới. Hồ sơ cụm phải được mô tả bằng số booking, triệu VND/booking và recency có đơn vị, có kích thước đủ và tên dễ hiểu. Mỗi nhóm chỉ nên nhận hành động khác nhau khi có giả thuyết nhu cầu, mục tiêu, owner và guardrails rõ ràng. Dữ liệu và quyết định phân khúc phải tuân privacy/fairness, tránh dùng proxy nhạy cảm hoặc outcome tương lai. Cuối cùng cần đánh giá độc lập và nếu muốn kết luận hiệu quả cá nhân hóa, thiết kế thử nghiệm phù hợp.”

## Kết luận

**Silhouette, độ ổn định và khả năng diễn giải là ba góc đánh giá bổ trợ, không thay thế nhau.** Silhouette nói về compactness/separation trong một không gian khoảng cách đã chọn; bootstrap/ARI và các stress tests giúp nhận ra nhãn phụ thuộc quá mạnh vào seed, sample hoặc dữ liệu; profile và actionability cho biết nhóm có mô tả đúng hành vi và phục vụ một quyết định hợp lệ hay không.

Trong bộ dữ liệu giả lập của DATA_ANALYTICS, 30 user được biểu diễn bằng **booking/90 ngày, giá trị booking trung bình theo triệu VND và recency theo ngày**. Bài thực hành Python và R hướng dẫn chuẩn hóa, thử k, tính silhouette từng người, so ARI khi đổi seed và bootstrap, xem profile theo đơn vị gốc và ghi rõ giới hạn. **Không chọn k chỉ vì điểm cao, không so label số như danh tính cụm ổn định, không sử dụng tương lai để tạo feature và không suy ra quan hệ nhân quả từ khác biệt giữa cụm.**

Một phân khúc chỉ đáng đưa vào quyết định khi **dữ liệu đúng grain, các nhóm đủ tách biệt cho mục tiêu, ổn định trước những thay đổi thực tế, có tên và hành động rõ ràng, tuân quyền dữ liệu và được kiểm chứng qua outcome phù hợp**. Đó là cách biến clustering từ một biểu đồ đẹp thành **khuyến nghị kinh doanh có căn cứ**.
