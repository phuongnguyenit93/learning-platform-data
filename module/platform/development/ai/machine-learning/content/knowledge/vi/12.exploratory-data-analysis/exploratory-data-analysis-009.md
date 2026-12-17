# Kiểm tra thay đổi phân phối giữa tập train, validation và test

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao cần so sánh phân phối dữ liệu giữa **train, validation và test** trước khi huấn luyện, chọn mô hình và báo cáo kết quả.
2. Kiểm tra sự khác biệt về kích thước mẫu, kiểu dữ liệu, miền giá trị, trung bình/độ phân tán, tỷ lệ danh mục, nhãn mục tiêu và tỷ lệ thiếu.
3. Dùng thống kê mô tả, kích thước ảnh hưởng, kiểm định phù hợp và chỉ số như **Standardized Mean Difference (SMD), KS statistic, Wasserstein distance, Chi-square và Population Stability Index (PSI)** để tìm tín hiệu thay đổi phân phối.
4. Phân biệt biến động ngẫu nhiên do lấy mẫu với **distribution shift**, đồng thời không nhầm p-value nhỏ với mức độ ảnh hưởng lớn.
5. Chọn cách chia dữ liệu phù hợp theo thời gian, người học hoặc nhóm; phát hiện rò rỉ dữ liệu và tránh vô tình làm nhiễm test trong quá trình khám phá.
6. Xác định bước tiếp theo khi phát hiện khác biệt: kiểm tra nguồn dữ liệu, định nghĩa nhãn, thiết kế split, pipeline tiền xử lý và khả năng khái quát hóa.

Bài thuộc chương **Khám phá dữ liệu** của module **AI_MACHINE_LEARNING**. Trong quy trình chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình cổ điển, EDA giúp xác định dữ liệu đánh giá có phản ánh tình huống triển khai hay không. Một mô hình có metric tốt trên test chỉ có ý nghĩa khi **cách tạo test và phân phối của nó phù hợp với câu hỏi cần trả lời**.

## 1. Vì sao phải kiểm tra phân phối giữa các tập?

Thông thường ta chia dữ liệu thành:

- **Train:** dùng để fit tham số mô hình và các bước tiền xử lý được học từ dữ liệu.
- **Validation:** dùng để chọn mô hình, siêu tham số, ngưỡng hoặc quyết định thiết kế.
- **Test:** dùng ở giai đoạn cuối để ước lượng chất lượng trên dữ liệu chưa dùng để lựa chọn mô hình.

Nếu ba tập được tạo từ cùng một quần thể theo cách lấy mẫu phù hợp, các phân phối của chúng thường **tương tự về mặt thống kê**, nhưng không nhất thiết giống hệt nhau. Sai khác nhỏ là bình thường do biến động lấy mẫu. Sai khác lớn hoặc có cấu trúc có thể chỉ ra:

1. Cách chia dữ liệu không phản ánh cách hệ thống hoạt động ngoài thực tế.
2. Có thay đổi theo thời gian, kênh, nhóm người dùng hoặc nguồn thu thập.
3. Một tập bị lọc, làm sạch hoặc biến đổi khác các tập còn lại.
4. Có trùng lặp, rò rỉ hoặc dữ liệu tương lai lọt vào train.
5. Tập validation/test không đại diện cho quần thể mà mô hình sẽ phục vụ.

Ví dụ, mô hình dự báo khả năng hoàn thành khóa học được huấn luyện chủ yếu trên người học dùng máy tính. Nhưng test có nhiều người học bằng điện thoại và ít hoạt động hơn. Nếu metric giảm, có thể mô hình không khái quát tốt với nhóm mới; cũng có thể pipeline thu thập dữ liệu trên điện thoại ghi nhận phiên học khác cách desktop. **So sánh phân phối là bước phát hiện dấu hiệu**, chưa tự xác định nguyên nhân.

## 2. Xác định đối tượng và phân phối cần so sánh

Trước khi chạy thống kê, cần trả lời các câu hỏi:

| Câu hỏi | Ví dụ |
|---|---|
| Một dòng đại diện cho gì? | Một người học tại một mốc dự đoán, không phải một sự kiện đăng nhập |
| Quần thể mục tiêu là ai? | Người đăng ký trong tháng 10 |
| Mốc dự đoán là khi nào? | Cuối ngày thứ 7 sau đăng ký |
| Đặc trưng nào được phép dùng? | Thông tin có sẵn tại mốc dự đoán |
| Nhãn là gì? | Có hoàn thành khóa trong 60 ngày tiếp theo hay không |
| Tập test đại diện cho đâu? | Cohort người đăng ký ở tháng sau hoặc nhóm người học chưa thấy |
| Có nhóm nào xuất hiện nhiều lần? | Một người học có thể có nhiều khóa hoặc nhiều mốc dự đoán |

Ký hiệu \(P_{\mathrm{train}}(X,Y)\), \(P_{\mathrm{val}}(X,Y)\), \(P_{\mathrm{test}}(X,Y)\) lần lượt là phân phối kết hợp của đặc trưng \(X\) và nhãn \(Y\) trong các tập.

Khi khám phá, ta thường xem nhiều thành phần:

- **Phân phối đầu vào:** \(P(X)\), bao gồm từng đặc trưng và mối liên hệ giữa các đặc trưng.
- **Phân phối nhãn:** \(P(Y)\), tỷ lệ lớp hoặc phân phối giá trị mục tiêu.
- **Quan hệ đầu vào–nhãn:** \(P(Y\mid X)\), mối quan hệ mà mô hình cần học.
- **Phân phối thiếu dữ liệu:** xác suất một trường bị thiếu, \(P(M_j=1)\), và quan hệ giữa thiếu dữ liệu với nhóm/nhãn.

Một số dạng thay đổi thường gặp:

| Dạng thay đổi | Biểu hiện | Ví dụ |
|---|---|---|
| **Covariate shift** | \(P(X)\) thay đổi, \(P(Y\mid X)\) giả định ổn định | Người học mới có mức hoạt động đầu kỳ thấp hơn |
| **Label shift / prior probability shift** | \(P(Y)\) thay đổi, \(P(X\mid Y)\) giả định ổn định | Tỷ lệ hoàn thành khóa giảm trong mùa thi |
| **Concept drift** | \(P(Y\mid X)\) thay đổi | Cùng mức hoạt động nhưng chính sách học mới làm xác suất hoàn thành khác trước |
| **Data/schema shift** | Cách ghi nhận, đơn vị hoặc định nghĩa trường thay đổi | Điểm quiz từ thang 0–10 chuyển sang 0–100 |

Đây là các giả định phân loại có điều kiện, không phải nhãn tự động gán từ một biểu đồ. Ví dụ, thấy \(P(X)\) khác không đủ để kết luận covariate shift theo nghĩa cần cho một phương pháp hiệu chỉnh; cần xem \(P(Y\mid X)\) và cơ chế sinh dữ liệu.

## 3. Bắt đầu bằng kiểm kê và kiểm tra schema

Trước khi so sánh histogram, xác nhận ba tập có cùng hợp đồng dữ liệu:

- Số dòng và số cột; định danh bản ghi có trùng giữa các tập không?
- Tên cột, kiểu dữ liệu, thứ tự và đơn vị có giống nhau không?
- Có cột chỉ xuất hiện trong một tập hoặc bị đổi tên không?
- Giá trị số có bị đọc thành chuỗi; ngày tháng có cùng múi giờ/định dạng?
- Các danh mục có cùng cách viết, mã hóa, chuẩn hóa chữ hoa/thường không?
- Nhãn có cùng quy tắc tạo, cùng cửa sổ thời gian và cùng ý nghĩa không?

| Kiểm tra | Dấu hiệu cần điều tra |
|---|---|
| Kích thước | Test quá nhỏ hoặc một nhóm bị thiếu hoàn toàn |
| Schema | Cột thiếu/thừa, dtype không tương thích |
| ID | Một người hoặc một sự kiện xuất hiện ở nhiều split trái với thiết kế |
| Miền số | Giá trị âm, ngoài giới hạn hoặc khác đơn vị |
| Danh mục | Category chỉ xuất hiện ở test hoặc mã giá trị đổi nghĩa |
| Timestamp | Ngày tương lai lọt vào đặc trưng hoặc train có dữ liệu sau test |
| Nhãn | Tỷ lệ lớp, định nghĩa positive class hoặc cách xử lý nhãn chưa xác minh khác nhau |

**Không nên bắt đầu bằng việc ép ba tập có cùng schema bằng cách tự động xóa cột khác biệt.** Cột chỉ có ở test có thể là bằng chứng của thay đổi hệ thống; cần hiểu nguyên nhân trước khi quyết định ánh xạ, bỏ hoặc chuyển đổi.

## 4. So sánh kích thước, giá trị thiếu và dữ liệu hợp lệ

### Kích thước và tỷ lệ bao phủ

Ghi nhận:

\[
n_{\mathrm{train}},\quad n_{\mathrm{val}},\quad n_{\mathrm{test}}
\]

và số lượng duy nhất của đơn vị phân tích. Nếu một người có 10 bản ghi, không thể xem đó là 10 người độc lập khi đánh giá theo người học.

### Giá trị thiếu

Với cột \(X_j\), tính:

\[
\operatorname{MissingRate}(X_j)
=\frac{\#\{i:X_{ij}\text{ bị thiếu}\}}{n}.
\]

Ví dụ:

| Cột | Train | Validation | Test | Nhận xét ban đầu |
|---|---:|---:|---:|---|
| Điểm quiz | 3% | 4% | 19% | Test có tỷ lệ thiếu cao, cần kiểm tra nguồn |
| Số phiên 7 ngày | 0% | 0% | 0% | Chưa thấy khác biệt về thiếu |
| Kênh đăng ký | 1% | 1% | 12% | Có thể khác cách ghi nhận hoặc coverage |

Tỷ lệ thiếu tổng thể có thể che giấu vấn đề: kiểm tra thêm missingness theo **nhãn, cohort, thiết bị, nhóm người học**. Nếu người ít hoạt động ít có log hơn, loại hết các dòng thiếu có thể vô tình loại chính nhóm khó dự báo.

### Giá trị ngoài miền và bản ghi bất thường

Với trường số, xem min, max, quantile và tỷ lệ giá trị ngoài miền nghiệp vụ. Với thời gian, kiểm tra ngày sớm nhất/muộn nhất, thứ tự sự kiện và mốc \(t_0\). Với category, xem tập danh mục và tần suất từng giá trị. Một giá trị mới không nhất thiết sai; nó có thể là một category mới hợp lệ do sản phẩm vừa phát hành.

## 5. So sánh biến số: trung tâm, độ phân tán và hình dạng

Với đặc trưng số, nên so sánh nhiều thống kê:

| Thống kê | Ý nghĩa | Điều có thể phát hiện |
|---|---|---|
| Mean | Trung bình | Dịch chuyển vị trí trung tâm |
| Median | Trung vị | Dịch chuyển trung tâm ít nhạy với ngoại lệ |
| Standard deviation | Độ lệch chuẩn | Độ phân tán thay đổi |
| Quantiles (p05, p25, p75, p95) | Các mốc phân vị | Thay đổi đuôi hoặc hình dạng |
| Min/max | Giá trị biên | Lỗi đơn vị, dữ liệu ngoài miền |
| Histogram/KDE/ECDF | Hình dạng phân phối | Đa đỉnh, lệch, đuôi hoặc nhóm mới |

Ví dụ, cùng trung bình 5 phiên/tuần nhưng train có phần lớn người học quanh 5, còn test gồm hai nhóm: nhiều người không hoạt động và nhiều người hoạt động rất cao. Chỉ so mean sẽ bỏ lỡ sự khác biệt này.

### Standardized Mean Difference (SMD)

Một cách so sánh chênh lệch trung bình theo đơn vị độ lệch chuẩn:

\[
\operatorname{SMD}
=\frac{\bar x_{\mathrm{test}}-\bar x_{\mathrm{train}}}
{\sqrt{(s^2_{\mathrm{test}}+s^2_{\mathrm{train}})/2}}.
\]

SMD gần 0 biểu thị hai trung bình gần nhau tương đối so với độ phân tán. Dấu cho biết hướng dịch chuyển. Có thể xem \(|\mathrm{SMD}|\) như kích thước ảnh hưởng mô tả; một số lĩnh vực dùng mốc tham khảo 0,1 hoặc 0,2, nhưng **không phải ngưỡng phổ quát**.

Nếu phương sai bằng 0 ở cả hai tập, mẫu số bằng 0 và SMD không xác định; cần báo cáo trường hợp hằng số riêng. SMD chỉ so trung bình, không kiểm tra mọi khác biệt về phân phối.

## 6. Kiểm định và khoảng cách phân phối cho biến số

### Kolmogorov–Smirnov (KS) hai mẫu

Với hai phân phối thực nghiệm \(F_n(x)\) và \(G_m(x)\):

\[
D_{KS}=\sup_x|F_n(x)-G_m(x)|.
\]

\(D_{KS}\) nằm trong \([0,1]\); càng lớn thì khoảng cách cực đại giữa hai ECDF càng rõ. Kiểm định KS hai mẫu thường dùng cho dữ liệu số liên tục và kiểm tra giả thuyết hai mẫu có cùng phân phối.

**Giới hạn:** ties nhiều, dữ liệu rời rạc, nhiều lần đo trên cùng người và việc kiểm tra hàng trăm cột có thể làm giả định/diễn giải p-value không phù hợp. KS cũng không cho biết nguyên nhân khác biệt.

### Wasserstein distance

Khoảng cách Wasserstein bậc 1 trong một chiều có trực giác là **lượng dịch chuyển trung bình** cần để biến một phân phối thành phân phối khác:

\[
W_1(P,Q)=\int_{-\infty}^{+\infty}|F_P(x)-F_Q(x)|\,dx.
\]

Đơn vị của nó cùng đơn vị với biến \(X\). Ví dụ, Wasserstein của số phiên học có đơn vị là phiên; vì vậy dễ liên hệ với mức dịch chuyển thực tế hơn một p-value. Tuy nhiên, khi so đặc trưng khác đơn vị, cần chuẩn hóa hoặc diễn giải từng cột riêng.

### Chọn thước đo nào?

| Mục đích | Công cụ | Điểm cần nhớ |
|---|---|---|
| So chênh lệch trung bình đã chuẩn hóa | SMD | Không phản ánh toàn bộ hình dạng |
| So khác biệt lớn nhất giữa hai ECDF | KS statistic | Phù hợp hơn với biến liên tục; chú ý ties |
| Đo mức dịch chuyển theo đơn vị biến | Wasserstein | Cần xem thang đo và ngoại lệ |
| Kiểm tra bằng biểu đồ | Histogram, KDE, ECDF, box/violin plot | Rất hữu ích để nhận diện hình dạng và nhóm phụ |

Không nên chọn một chỉ số duy nhất rồi kết luận toàn bộ phân phối giống/khác. Kết hợp **độ lớn ảnh hưởng, biểu đồ, kích thước mẫu và kiến thức nghiệp vụ**.

## 7. So sánh biến phân loại và nhãn

Với biến phân loại, lập bảng tỷ lệ từng category ở train và tập so sánh:

| Kênh | Train | Test | Chênh lệch điểm phần trăm |
|---|---:|---:|---:|
| Web | 50% | 35% | -15 |
| Mobile | 40% | 55% | +15 |
| Đối tác | 10% | 10% | 0 |

### Chi-square test

Kiểm định độc lập \(\chi^2\) có thể kiểm tra xem **tỷ lệ category có khác theo split** hay không. Kết quả phụ thuộc kích thước mẫu và tần suất kỳ vọng trong từng ô; khi tần suất kỳ vọng quá nhỏ, cần cân nhắc Fisher exact (bảng 2×2), gộp nhóm có cơ sở hoặc phương pháp phù hợp khác.

Một p-value nhỏ với hàng trăm nghìn mẫu có thể xuất hiện dù chênh lệch chỉ 0,5 điểm phần trăm. Do đó nên báo cáo thêm **Cramér's V** hoặc chênh lệch tỷ trọng:

\[
V=\sqrt{\frac{\chi^2}{n\cdot\min(r-1,c-1)}},
\]

với \(r,c\) là số hàng/cột của bảng chéo và \(n\) là tổng quan sát. \(V\) đo mức liên hệ trong bảng, không tự chỉ ra category nào gây khác biệt.

### So sánh nhãn mục tiêu

Với phân loại, xem:

- Tỷ lệ từng lớp và tỷ lệ nhãn thiếu.
- Ma trận nhầm lẫn khi có mô hình dự đoán trên tập phù hợp.
- Tỷ lệ lớp theo thời gian, nhóm và nguồn thu thập.
- Thứ tự lớp, mapping nhãn và định nghĩa positive class.

Nếu tỷ lệ lớp test khác train, có thể là **label shift**, nhưng cũng có thể do cách tạo nhãn, cohort hoặc selection bias khác nhau. Nếu test bị cố tình oversample lớp hiếm, không được dùng tỷ lệ lớp của test nhân tạo để báo cáo prevalence ngoài thực tế.

## 8. Population Stability Index (PSI)

**PSI** là chỉ số thường dùng để so tỷ trọng các bin của một biến giữa phân phối tham chiếu và phân phối hiện tại:

\[
\boxed{\operatorname{PSI}
=\sum_{i=1}^{K}(q_i-p_i)\ln\frac{q_i}{p_i}}
\]

trong đó \(p_i\) là tỷ trọng ở **reference** (thường là train hoặc giai đoạn chuẩn), \(q_i\) là tỷ trọng ở **current** (validation/test hoặc dữ liệu mới) trong bin \(i\).

### Cách tính

1. Chọn bin trên tập tham chiếu, chẳng hạn các khoảng phân vị của train.
2. Dùng **chính các biên bin đó** để chia cả reference và current.
3. Tính tỷ lệ mỗi bin.
4. Xử lý bin có tỷ lệ 0 bằng quy tắc smoothing đã ghi rõ.
5. Tính tổng theo công thức PSI.

Ví dụ, train chia số ngày không hoạt động thành 10 bin theo decile. Nếu test có tỷ lệ ở các bin lớn (nhiều ngày không hoạt động) cao hơn, PSI có thể tăng.

### Cách diễn giải thận trọng

Một số hệ thống dùng mốc tham khảo:

- PSI dưới 0,10: thay đổi nhỏ.
- Từ 0,10 đến dưới 0,25: thay đổi cần chú ý.
- Từ 0,25 trở lên: thay đổi lớn theo quy ước đó.

Đây **không phải các ngưỡng thống kê phổ quát** hay quy luật đảm bảo mô hình hỏng. Kết quả phụ thuộc số bin, cách chia, kích thước mẫu, smoothing và bản chất biến. Một biến có PSI cao chưa chắc làm metric giảm; nhiều biến PSI thấp cũng có thể cùng tạo ra thay đổi quan trọng ở tương tác giữa chúng.

### Cạm bẫy khi tính PSI

- Tính biên bin riêng cho train và test khiến hai tỷ lệ không còn so cùng vùng.
- Không nêu quy tắc smoothing nên PSI có thể vô hạn khi một bin rỗng.
- Dùng PSI của đặc trưng để kết luận trực tiếp chất lượng mô hình.
- Chọn bin sau khi nhìn test rồi lặp lại đến khi có kết quả mong muốn.
- Quên rằng category mới hoặc missing có thể cần bin riêng.

PSI là một **chỉ báo mô tả drift**, không phải kiểm định nguyên nhân hay thước đo tổng quát cho mọi loại dữ liệu.

## 9. Kiểm tra theo nhóm và tương tác

Phân phối biên của từng cột có thể giống nhau trong khi **mối quan hệ giữa các cột** thay đổi.

Ví dụ:

- Train có người dùng mobile chủ yếu ở nhóm mới bắt đầu, web chủ yếu ở nhóm nâng cao.
- Test có tỷ lệ mobile/web giống train, tỷ lệ trình độ giống train, nhưng **kết hợp** mobile × trình độ đã đổi.

So từng cột riêng sẽ bỏ qua thay đổi này. Có thể kiểm tra:

- Bảng chéo của các category quan trọng.
- Phân phối đặc trưng theo cohort, thiết bị, khóa học hoặc thời gian.
- Tương quan/covariance giữa biến số.
- Phân phối của các nhóm có ý nghĩa nghiệp vụ.
- Chất lượng mô hình theo từng nhóm khi nhãn đã có.

Không nên phân tổ quá nhỏ đến mức mỗi ô chỉ có vài mẫu. Báo cáo cả số lượng, tỷ lệ và khoảng bất định; không đưa ra kết luận mạnh cho một nhóm có kích thước quá thấp.

## 10. Phân biệt khác biệt do lấy mẫu với distribution shift thật

Ngay cả khi train, validation và test cùng được lấy ngẫu nhiên từ một quần thể, thống kê của chúng vẫn có thể khác do **sampling variability**.

Ví dụ, nếu tỷ lệ một lớp trong quần thể là 20%, một test gồm 50 mẫu có thể quan sát 16% hoặc 26% mà không nhất thiết có thay đổi thật. Khi test có 500.000 mẫu, cùng sai lệch vài điểm phần trăm có thể rất có ý nghĩa thống kê.

Nên kết hợp ba lớp bằng chứng:

1. **Mức độ ảnh hưởng:** SMD, chênh lệch tỷ trọng, Wasserstein, PSI hoặc effect size.
2. **Bất định thống kê:** khoảng tin cậy, bootstrap hoặc kiểm định phù hợp với cách lấy mẫu.
3. **Ý nghĩa nghiệp vụ:** chênh lệch đó có làm thay đổi hành động, chất lượng dự đoán hoặc chi phí lỗi không?

### Nhiều phép kiểm định và false discovery

Nếu kiểm tra 100 đặc trưng ở mức ý nghĩa 0,05, ngay cả khi không có khác biệt thật, trung bình vẫn có thể xuất hiện khoảng 5 kết quả dương tính giả theo giả định kiểm định độc lập. Khi kiểm tra nhiều cột, cân nhắc điều chỉnh như **Benjamini–Hochberg (FDR)** hoặc Bonferroni, đồng thời ưu tiên đặc trưng quan trọng đã xác định trước.

Không nên biến EDA thành một cuộc săn p-value. Biểu đồ, effect size và câu hỏi về cơ chế dữ liệu thường hữu ích hơn việc liệt kê hàng trăm p-value nhỏ.

## 11. Cách chia dữ liệu ảnh hưởng đến phân phối

### Random split

Phù hợp khi đơn vị quan sát độc lập tương đối và mục tiêu là dự đoán trên mẫu mới từ cùng một quần thể/phân phối. Với dữ liệu theo người học, phải cẩn thận nếu mỗi người có nhiều bản ghi.

### Stratified split

Giữ tỷ lệ lớp gần tương tự giữa các tập. Hữu ích khi phân loại có lớp hiếm, nhưng **không bảo đảm** mọi đặc trưng, tương tác, nhóm hay thời gian đều giống nhau. Stratification theo nhãn cũng không sửa selection bias của dữ liệu ban đầu.

### Group split

Chia theo người học, lớp học, thiết bị hoặc nhóm có phụ thuộc để ngăn bản ghi của cùng nhóm xuất hiện ở cả train và test khi mục tiêu là đánh giá trên nhóm chưa thấy.

### Temporal split

Train trên quá khứ, validation ở giai đoạn sau và test ở giai đoạn tương lai. Thích hợp khi triển khai sẽ dự đoán những sự kiện xảy ra sau thời điểm huấn luyện. Trong thiết kế này, phân phối khác nhau theo thời gian có thể là **tín hiệu drift cần đo**, không phải lỗi chia tập cần xóa.

| Chiến lược | Câu hỏi được mô phỏng | Rủi ro chính |
|---|---|---|
| Random | Mẫu mới từ cùng quần thể | Rò rỉ giữa bản ghi phụ thuộc |
| Stratified | Mẫu mới có tỷ lệ nhãn gần giống | Che mất label shift có thật nếu đó là mục tiêu đánh giá |
| Group | Người/nhóm chưa từng thấy | Nhóm nhỏ làm split mất cân bằng |
| Temporal | Tương lai so với quá khứ | Drift theo thời gian; nhãn đến trễ/censoring |

**Không nên ép phân phối train/validation/test bằng nhau** khi mục tiêu thật là đánh giá khả năng dự báo trong tương lai có thay đổi. Khi ấy, điều cần làm là hiểu và báo cáo thay đổi, không làm test giống train để có metric đẹp.

## 12. Rò rỉ dữ liệu và các sai lệch do tiền xử lý

Một số tình huống thường bị nhầm với distribution shift:

### Fit tiền xử lý trên toàn bộ dữ liệu

Nếu chuẩn hóa, điền thiếu, chọn đặc trưng hoặc mã hóa category bằng cách **fit trên cả train + validation + test**, thông tin từ các tập đánh giá đã ảnh hưởng đến quá trình huấn luyện. Đây là data leakage, dù không sử dụng trực tiếp nhãn test.

Quy tắc:

1. Chia dữ liệu trước.
2. Fit mọi bước tiền xử lý có trạng thái học được trên train.
3. Dùng đối tượng đã fit để transform validation/test.
4. Khi chọn xong cấu hình, đánh giá test cuối một lần theo quy trình đã định.

### Chia trước hay sau khi tạo đặc trưng?

Nếu tạo đặc trưng bằng tổng hợp lịch sử, cửa sổ tính phải kết thúc **không muộn hơn thời điểm dự đoán**. Một phép chia đúng vẫn có thể rò rỉ nếu đặc trưng được tính từ dữ liệu tương lai hoặc từ toàn bộ chuỗi của cùng một người.

### Mã hóa category khác nhau

Nếu tự one-hot encode train và test riêng, thứ tự/cột có thể khác nhau. Hãy dùng pipeline/encoder fit trên train và định nghĩa rõ xử lý category mới. Một category mới xuất hiện ở test có thể là drift thật; đừng xóa nó khỏi báo cáo chỉ để schema trông giống.

## 13. Quy trình EDA thực hành: từ câu hỏi đến kết luận

Một quy trình gọn có thể đi theo thứ tự:

1. **Chốt estimand:** mô hình sẽ dự đoán cho ai, tại thời điểm nào và trên quần thể nào?
2. **Kiểm tra split:** số dòng, ID trùng, schema, nguồn và khoảng thời gian.
3. **Kiểm tra thiếu/ngoài miền:** tỷ lệ missing, lỗi đơn vị, category mới và timestamp bất hợp lệ.
4. **So sánh univariate:** mean, median, quantile, histogram/ECDF; tỷ trọng category và nhãn.
5. **Đo effect size:** SMD, KS, Wasserstein, Cramér's V, PSI phù hợp loại biến.
6. **So sánh theo nhóm và tương tác:** cohort, kênh, thiết bị, thời gian, nhóm nhãn.
7. **Kiểm tra cơ chế:** khác biệt do lấy mẫu, rơi rụng, định nghĩa nhãn, logging hay thay đổi thực tế?
8. **Chọn hành động:** sửa lỗi dữ liệu, thiết kế lại split, lấy thêm mẫu, hiệu chỉnh trọng số, dùng test đại diện hoặc chấp nhận và mô tả shift.
9. **Lưu báo cáo:** nguồn dữ liệu, thời điểm, quy tắc split, metric, ngưỡng cảnh báo và giới hạn.

### Bảng kết luận EDA nên có

| Cột/nhóm | Khác biệt quan sát | Mức ảnh hưởng | Giả thuyết nguyên nhân | Cách xác minh | Quyết định |
|---|---|---|---|---|---|
| Số phiên 7 ngày | Test thấp hơn train | SMD âm lớn | Cohort mới ít hoạt động | So theo tháng/kênh | Giữ temporal test, phân tích metric theo nhóm |
| Kênh đăng ký | Mobile tăng | Chênh tỷ trọng rõ | Kênh thu hút mới | Kiểm tra log đăng ký | Thêm category hợp lệ, đánh giá riêng |
| Điểm quiz | Thiếu ở test nhiều hơn | Missing rate tăng | Hệ thống quiz mới chưa đồng bộ | Kiểm tra nguồn dữ liệu | Không xóa dòng; xử lý thiếu theo quy trình |
| Nhãn hoàn thành | Tỷ lệ giảm | Label shift tiềm năng | Cohort khác hoặc nhãn chưa đủ 60 ngày | Kiểm tra maturity của nhãn | Chờ đủ cửa sổ, xác minh định nghĩa |

Không ghi “có drift” như kết luận cuối nếu chưa nói **cột nào, thay đổi bao nhiêu, trên tập nào, vì sao đáng quan tâm và hành động nào được chọn**.

## 14. Mã Python: so sánh train với validation/test

Ví dụ sau dùng **NumPy, pandas và SciPy**. Dữ liệu được tạo tổng hợp để cố ý có thay đổi phân phối ở test; không phải dữ liệu người học thật. Mã minh họa:

- SMD, KS và Wasserstein cho biến số.
- PSI với biên bin xác định từ train.
- Missing rate.
- Tỷ trọng category, Chi-square và Cramér's V.
- Tỷ lệ nhãn mục tiêu.

~~~python
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency, ks_2samp, wasserstein_distance


def make_split(n, x_mean, mobile_probability, seed):
    rng = np.random.default_rng(seed)
    x = rng.normal(loc=x_mean, scale=1.0, size=n)
    channel = rng.choice(
        ["web", "mobile", "partner"],
        size=n,
        p=[1 - mobile_probability - 0.10, mobile_probability, 0.10],
    )
    logit = -0.5 + 0.8 * x + 0.5 * (channel == "mobile")
    probability = 1 / (1 + np.exp(-logit))
    y = rng.binomial(1, probability)
    frame = pd.DataFrame({
        "activity_score": x,
        "channel": channel,
        "completed": y,
    })
    # Cố ý tạo missingness khác nhau để kiểm tra quy trình.
    missing_rate = 0.03 if x_mean < 0.2 else 0.15
    missing_mask = rng.random(n) < missing_rate
    frame.loc[missing_mask, "activity_score"] = np.nan
    return frame


train = make_split(3000, x_mean=0.0, mobile_probability=0.40, seed=1)
validation = make_split(1000, x_mean=0.05, mobile_probability=0.42, seed=2)
test = make_split(1000, x_mean=0.50, mobile_probability=0.65, seed=3)


def smd(reference, current):
    a = reference.dropna().astype(float)
    b = current.dropna().astype(float)
    pooled = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
    if pooled == 0 or not np.isfinite(pooled):
        return np.nan
    return (b.mean() - a.mean()) / pooled


def psi_numeric(reference, current, bins=10, epsilon=1e-6):
    ref = reference.dropna().astype(float)
    cur = current.dropna().astype(float)
    if ref.empty or cur.empty:
        return np.nan
    # Biên bin lấy từ reference; giữ cùng biên cho current.
    inner = np.unique(
        ref.quantile(np.linspace(0, 1, bins + 1)[1:-1]).to_numpy()
    )
    edges = np.r_[-np.inf, inner, np.inf]
    ref_counts = pd.cut(ref, bins=edges, include_lowest=True).value_counts(
        sort=False
    )
    cur_counts = pd.cut(cur, bins=edges, include_lowest=True).value_counts(
        sort=False
    )
    p = ref_counts.to_numpy(dtype=float) / len(ref)
    q = cur_counts.to_numpy(dtype=float) / len(cur)
    p = np.clip(p, epsilon, None)
    q = np.clip(q, epsilon, None)
    p = p / p.sum()
    q = q / q.sum()
    return float(np.sum((q - p) * np.log(q / p)))


def numeric_report(reference, current, column):
    a = reference[column].dropna().astype(float)
    b = current[column].dropna().astype(float)
    return {
        "train_mean": a.mean(),
        "current_mean": b.mean(),
        "train_median": a.median(),
        "current_median": b.median(),
        "SMD": smd(reference[column], current[column]),
        "KS_statistic": ks_2samp(a, b).statistic,
        "KS_pvalue": ks_2samp(a, b).pvalue,
        "Wasserstein": wasserstein_distance(a, b),
        "PSI": psi_numeric(reference[column], current[column]),
        "train_missing": reference[column].isna().mean(),
        "current_missing": current[column].isna().mean(),
    }


def categorical_report(reference, current, column):
    # Giữ cả giá trị thiếu như một nhóm để không âm thầm bỏ chúng.
    a = reference[column].astype("string").fillna("<MISSING>")
    b = current[column].astype("string").fillna("<MISSING>")
    categories = sorted(set(a.unique()) | set(b.unique()))
    p = a.value_counts(normalize=True).reindex(categories, fill_value=0)
    q = b.value_counts(normalize=True).reindex(categories, fill_value=0)
    table = pd.crosstab(
        pd.Series(["train"] * len(a) + ["current"] * len(b), name="split"),
        pd.concat([a, b], ignore_index=True).rename("category"),
    ).reindex(columns=categories, fill_value=0)
    chi2, pvalue, _, _ = chi2_contingency(table, correction=False)
    n_total = table.to_numpy().sum()
    min_dimension = min(table.shape[0] - 1, table.shape[1] - 1)
    cramers_v = (
        np.sqrt(chi2 / (n_total * min_dimension))
        if min_dimension > 0 else np.nan
    )
    return {
        "train_share": p.to_dict(),
        "current_share": q.to_dict(),
        "max_abs_share_difference": float((q - p).abs().max()),
        "chi2_pvalue": float(pvalue),
        "cramers_v": float(cramers_v),
    }


for split_name, frame in [
    ("validation", validation),
    ("test", test),
]:
    print(f"\n=== TRAIN vs {split_name.upper()} ===")
    print("Numeric:", numeric_report(train, frame, "activity_score"))
    print("Categorical:", categorical_report(train, frame, "channel"))
    print(
        "Target rate:",
        train["completed"].mean(),
        frame["completed"].mean(),
    )
    print(
        "Target missing:",
        train["completed"].isna().mean(),
        frame["completed"].isna().mean(),
    )
~~~

### Đọc kết quả

- \`SMD\` âm nghĩa là trung bình ở tập current thấp hơn train; dương nghĩa là cao hơn.
- \`KS_statistic\` mô tả mức khác biệt cực đại giữa ECDF; p-value phụ thuộc cỡ mẫu và giả định độc lập.
- \`Wasserstein\` cùng đơn vị với \`activity_score\`.
- \`PSI\` sử dụng **biên bin của train**; missingness được báo riêng ở đây, không bị xem như một giá trị số hợp lệ.
- Với category, \`max_abs_share_difference\` chỉ ra độ lệch tỷ trọng lớn nhất; \`Cramér's V\` đo mức liên hệ tổng thể giữa split và category.
- Tỷ lệ nhãn được in riêng để không nhầm thay đổi \(P(X)\) với thay đổi \(P(Y)\).

Trong mã minh họa, dữ liệu được sinh độc lập nên các kiểm định hai mẫu có thể được diễn giải theo giả định đơn giản. Với dữ liệu thực có nhiều bản ghi cùng người học/lớp/khóa, không nên coi mọi dòng độc lập; cần thiết kế bootstrap/kiểm định theo **cluster** hoặc đơn vị lấy mẫu.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Train, validation và test phải có histogram giống hệt nhau.” | Nếu cùng quần thể, chỉ cần tương tự trong biến động lấy mẫu; nếu test đại diện tương lai, khác biệt có thể là điều cần đo. |
| “P-value nhỏ nghĩa là drift lớn.” | P-value phụ thuộc cỡ mẫu; phải xem effect size và ý nghĩa nghiệp vụ. |
| “PSI trên 0,25 chứng minh mô hình hỏng.” | Đây chỉ là ngưỡng kinh nghiệm của một số hệ thống; PSI là chỉ báo, không đo trực tiếp metric. |
| “Tỷ lệ lớp giống nhau thì dữ liệu không drift.” | \(P(X)\), tương tác và \(P(Y\mid X)\) vẫn có thể thay đổi. |
| “Stratified split giải quyết mọi khác biệt.” | Nó chủ yếu giữ tỷ lệ nhãn, không bảo đảm phân phối đặc trưng/nhóm/thời gian. |
| “Xóa missing ở test để so sánh công bằng.” | Việc xóa có thể tạo thêm selection bias; cần báo tỷ lệ thiếu và xử lý theo pipeline. |
| “Fit scaler trên toàn bộ dữ liệu giúp thống kê ổn định.” | Làm nhiễm validation/test; fit trên train, transform các tập còn lại. |
| “Category mới ở test chắc chắn là dữ liệu lỗi.” | Có thể là thay đổi thật của sản phẩm; kiểm tra nguồn và chính sách xử lý category mới. |
| “Random split luôn là cách đánh giá đúng.” | Với dữ liệu theo thời gian hoặc nhóm, random split có thể gây leakage và đánh giá sai mục tiêu triển khai. |
| “Mọi cột có p-value nhỏ đều phải xóa.” | Khác biệt có thể là hợp lệ và quan trọng; cần điều tra cơ chế và ảnh hưởng tới dự đoán. |
| “Không phát hiện khác biệt nghĩa là hai phân phối giống nhau.” | Kiểm định có thể thiếu power, nhóm hiếm hoặc biến chưa đo vẫn có thể khác. |
| “PSI/KS thay thế đánh giá mô hình.” | Drift và chất lượng dự báo là hai câu hỏi khác nhau; khi có nhãn cần đánh giá metric trên dữ liệu phù hợp. |

## 16. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Chọn thước đo

Bạn so sánh số phiên học/tuần giữa train và test. Mean test thấp hơn 1,2 phiên, độ lệch chuẩn gộp là 4 phiên.

1. Tính SMD theo quy ước test trừ train.
2. Nếu KS statistic là 0,08 nhưng p-value rất nhỏ trên 200.000 mẫu, bạn nên kết luận gì?
3. Cần xem thêm thống kê/biểu đồ nào?

### Bài 2 — Phân phối category

Tỷ lệ kênh đăng ký trong train là web 60%, mobile 30%, partner 10%; test là web 40%, mobile 50%, partner 10%.

1. Category nào tăng/giảm bao nhiêu điểm phần trăm?
2. Chênh lệch này có thể chỉ ra điều gì?
3. Nó có chứng minh mô hình kém đi không?

### Bài 3 — Chọn cách chia

Một người học có nhiều dòng, mỗi dòng là một lần đánh giá trong nhiều tuần. Mục tiêu là dự báo cho **người học mới ở tháng tới**. Hãy chọn cách chia và giải thích vì sao random row split có rủi ro.

### Bài 4 — PSI

PSI được tính trên 10 bin nhưng mỗi tập dùng quantile edges riêng. Sai sót nằm ở đâu? Làm sao sửa để so sánh đúng?

### Bài 5 — Phân biệt các dạng shift

Cho các tình huống:

1. Tỷ trọng người dùng mobile tăng, còn quan hệ giữa đặc trưng và nhãn giả định ổn định.
2. Tỷ lệ hoàn thành giảm, còn phân phối đặc trưng theo từng lớp giả định ổn định.
3. Cùng số phiên và điểm quiz nhưng quy trình học mới làm xác suất hoàn thành thay đổi.
4. Test có nhiều giá trị thiếu hơn vì hệ thống thu thập dữ liệu bị gián đoạn.

Hãy nêu dạng thay đổi phù hợp nhất và điều cần xác minh.

### Gợi ý đối chiếu

1. \(SMD=-1{,}2/4=-0{,}30\). KS statistic 0,08 là chênh lệch cực đại 8 điểm phần trăm giữa ECDF; p-value nhỏ cho biết bằng chứng thống kê dưới giả thuyết kiểm định, không tự chứng minh ảnh hưởng nghiệp vụ lớn. Xem median, quantiles, histogram/ECDF và Wasserstein.
2. Web giảm 20 điểm phần trăm; mobile tăng 20 điểm phần trăm; partner không đổi. Có thể có thay đổi kênh thu hút hoặc thành phần cohort. Chưa chứng minh mô hình kém; cần đo metric theo kênh và xác minh cách thu thập.
3. **Group split theo người học**, kết hợp **temporal split** nếu mục tiêu là người học mới trong tháng tới. Random row split có thể để tuần trước của một người ở train và tuần sau ở test, làm rò rỉ đặc điểm cá nhân.
4. Hai tập dùng biên khác nhau nên bin số 1 không đại diện cùng vùng giá trị; PSI không so tỷ trọng tương ứng. Học biên từ train/reference rồi áp dụng cùng biên cho test/current, ghi quy tắc missing và smoothing.
5. (1) Covariate shift tiềm năng, kiểm tra theo kênh và \(P(Y\mid X)\). (2) Label shift tiềm năng, kiểm tra định nghĩa nhãn và tỷ lệ lớp theo cohort. (3) Concept drift tiềm năng, kiểm tra thay đổi chính sách/quan hệ điều kiện. (4) Data/schema/observation shift; kiểm tra logging, tỷ lệ thiếu theo nguồn và tác động lên pipeline. Các nhãn này là giả thuyết cần xác minh, không thể kết luận chỉ từ mô tả.

## 17. Checklist trước khi chốt báo cáo EDA

| Hạng mục | Câu hỏi |
|---|---|
| Quần thể mục tiêu | Test đại diện cho đối tượng và thời điểm nào? |
| Đơn vị quan sát | Có bản ghi lặp theo người/nhóm làm sai giả định độc lập không? |
| Schema | Tên, kiểu, đơn vị, miền và mapping category có nhất quán không? |
| Thiếu dữ liệu | Tỷ lệ thiếu có khác theo split, nhóm và nhãn không? |
| Biến số | Mean, median, quantile, SMD, KS/Wasserstein và biểu đồ nói gì? |
| Biến phân loại | Tỷ trọng, category mới, Chi-square/effect size ra sao? |
| Nhãn | Tỷ lệ lớp, định nghĩa và độ trưởng thành nhãn có giống nhau không? |
| Thời gian | Có leakage hoặc thay đổi theo cohort không? |
| Tương tác | Phân phối kết hợp giữa những biến quan trọng có thay đổi không? |
| Ý nghĩa | Khác biệt có ảnh hưởng quyết định và chất lượng dự đoán không? |
| Hành động | Sửa nguồn, lấy thêm mẫu, hiệu chỉnh hay giữ split để phản ánh tương lai? |
| Tái lập | Có lưu ngày dữ liệu, cách chia, ngưỡng và mã phân tích không? |

**Ghi nhớ:** So sánh phân phối giữa train, validation và test không nhằm ép ba tập giống nhau. Mục đích là hiểu **chúng khác nhau ở đâu, vì sao khác và sự khác biệt đó ảnh hưởng câu hỏi dự báo như thế nào**. Kết hợp thống kê mô tả, effect size, kiểm định phù hợp, hiểu biết nghiệp vụ và thiết kế split đúng sẽ giúp phát hiện lỗi dữ liệu, leakage và drift trước khi tin vào metric của mô hình.
