# Imputation bằng thống kê, mô hình và chỉ báo dữ liệu thiếu

## Mục tiêu học tập

Trong dữ liệu thực tế, một số trường có thể không được ghi nhận: khách hàng bỏ trống độ tuổi, cảm biến mất tín hiệu trong một khoảng thời gian, hồ sơ thiếu thu nhập hoặc một phép đo chưa được thực hiện. Nếu bỏ toàn bộ các dòng thiếu, tập dữ liệu có thể nhỏ đi và mất những nhóm quan trọng. Nếu điền giá trị tùy tiện, mô hình có thể học sai quan hệ giữa các biến. **Imputation (bù/ước lượng giá trị thiếu)** là quá trình thay thế giá trị chưa quan sát bằng một giá trị hoặc phân phối ước lượng dựa trên dữ liệu và giả định đã nêu.

Sau bài học, bạn có thể:

1. Phân biệt các cơ chế thiếu dữ liệu **MCAR, MAR và MNAR**, đồng thời hiểu vì sao cơ chế thiếu ảnh hưởng đến lựa chọn imputation.
2. Áp dụng các cách bù bằng **mean, median, mode, hằng số hoặc thống kê theo nhóm** và giải thích giới hạn của từng cách.
3. Mô tả các phương pháp dựa trên mô hình như **KNN imputation, hồi quy/iterative imputation và multiple imputation**.
4. Dùng **missingness indicator (chỉ báo thiếu)** để giữ lại thông tin về việc một giá trị không được quan sát.
5. Đặt bước imputation trong pipeline để tránh **data leakage**, đặc biệt khi chia train/validation/test hoặc đánh giá theo thời gian.
6. Đánh giá chất lượng bù dữ liệu bằng kiểm tra giá trị được bù, phân phối, quan hệ giữa biến và hiệu năng mô hình downstream.

Bài thuộc chương **Tiền xử lý dữ liệu** của module **AI_MACHINE_LEARNING**. Imputation là một phần của chuẩn bị dữ liệu trước khi xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển. Chất lượng của bước này ảnh hưởng tới phân tích sai số và khả năng khái quát hóa; vì thế cần xem xét cả giả định thống kê lẫn quy trình triển khai.

## 1. Dữ liệu thiếu là gì và vì sao không thể điền tùy tiện?

Giả sử một tập dữ liệu khách hàng có các cột:

| ID | Tuổi | Thu nhập/tháng (triệu đồng) | Kênh đăng ký |
| --- | ---: | ---: | --- |
| KH01 | 24 | 12 | Web |
| KH02 | — | 18 | Ứng dụng |
| KH03 | 42 | — | Web |
| KH04 | 35 | 25 | — |
| KH05 | — | — | Ứng dụng |

Dấu — biểu thị giá trị không quan sát được. Nó **không đồng nghĩa** với số 0, “không có”, hoặc một giá trị trung bình. Chẳng hạn, thu nhập bị bỏ trống không có nghĩa là thu nhập bằng 0; tuổi không được khai báo không có nghĩa người đó không có tuổi.

Các nguyên nhân thiếu có thể rất khác nhau:

- Người dùng không muốn cung cấp thông tin nhạy cảm.
- Thiết bị hoặc kết nối bị gián đoạn.
- Một trường chỉ được thu thập trong một quy trình nhất định.
- Nhân viên bỏ sót thao tác nhập liệu.
- Giá trị không áp dụng cho trường hợp đó (ví dụ thời điểm kết thúc chưa xảy ra).
- Hệ thống cũ không lưu trường này trước một mốc thời gian.

**Không phải mọi giá trị trống đều nên được impute.** Nếu một trường “ngày kết thúc hợp đồng” trống vì hợp đồng vẫn đang hiệu lực, đó có thể là trạng thái có ý nghĩa nghiệp vụ. Điền ngày kết thúc giả tạo sẽ làm sai thông tin. Cần phân biệt:

1. **Thiếu thật sự:** đáng lẽ phải có giá trị nhưng không quan sát được.
2. **Không áp dụng:** trường không có ý nghĩa đối với bản ghi đó.
3. **Chưa xảy ra/chưa đến thời điểm:** thông tin sẽ chỉ xuất hiện trong tương lai.
4. **Lỗi mã hóa:** giá trị đặc biệt như -1, 999, chuỗi rỗng hoặc N/A đang bị hiểu nhầm là số hợp lệ.

Trước khi bù, cần chuẩn hóa các mã thiếu, kiểm tra đơn vị, thời điểm ghi nhận và quy tắc nghiệp vụ. Nếu không, thuật toán có thể coi mã 999 là một phép đo thật và bỏ qua vấn đề.

### Ký hiệu chỉ báo thiếu

Với biến X_j, đặt:

\[
R_j=
\begin{cases}
1,&\text{nếu }X_j\text{ bị thiếu},\\
0,&\text{nếu }X_j\text{ được quan sát}.
\end{cases}
\]

R_j là **missingness indicator**. Nó mô tả việc có quan sát được giá trị hay không, chứ không phải giá trị thật của X_j. Ta sẽ dùng ký hiệu này để mô tả cơ chế thiếu và xây dựng đặc trưng trong mô hình.

## 2. Ba cơ chế thiếu dữ liệu: MCAR, MAR và MNAR

Cách dữ liệu bị thiếu ảnh hưởng đến khả năng suy luận từ phần còn quan sát được. Ba thuật ngữ phổ biến là:

### 2.1. MCAR — Missing Completely At Random

Thiếu hoàn toàn ngẫu nhiên: xác suất thiếu **không phụ thuộc** vào cả giá trị đã quan sát lẫn giá trị đang thiếu.

\[
P(R\mid X_{\mathrm{obs}},X_{\mathrm{mis}})=P(R).
\]

Ví dụ minh họa: một số bản ghi cảm biến bị mất do lỗi truyền gói tin ngẫu nhiên, và lỗi này không liên quan tới nhiệt độ, tải máy hay trạng thái thiết bị.

Nếu giả định MCAR hợp lý, các bản ghi đầy đủ thường là một mẫu ít thiên lệch hơn của quần thể so với hai cơ chế còn lại, nhưng việc bỏ dòng vẫn làm giảm kích thước mẫu và độ chính xác thống kê. MCAR là giả định mạnh; không thể kết luận dữ liệu MCAR chỉ vì không tìm được tương quan giữa chỉ báo thiếu và vài biến đã quan sát.

### 2.2. MAR — Missing At Random

Thiếu ngẫu nhiên có điều kiện: sau khi đã biết những biến **đang quan sát**, xác suất thiếu không còn phụ thuộc vào giá trị của chính biến đang thiếu.

\[
P(R\mid X_{\mathrm{obs}},X_{\mathrm{mis}})
=P(R\mid X_{\mathrm{obs}}).
\]

Ví dụ: nhóm khách hàng đăng ký bằng điện thoại thường bỏ trống thu nhập nhiều hơn nhóm đăng ký tại quầy; nhưng sau khi đã biết kênh đăng ký và các đặc trưng quan sát khác, việc thiếu thu nhập không còn phụ thuộc vào chính mức thu nhập chưa biết.

MAR không có nghĩa việc thiếu “ngẫu nhiên tuyệt đối”. Cơ chế thiếu có thể phụ thuộc vào biến quan sát được; ta cần đưa các biến giải thích việc thiếu vào mô hình imputation nếu phù hợp.

### 2.3. MNAR — Missing Not At Random

Thiếu không ngẫu nhiên: ngay cả sau khi đã điều kiện hóa trên những biến quan sát được, xác suất thiếu vẫn phụ thuộc vào giá trị chưa quan sát hoặc một yếu tố chưa đo được liên quan đến nó.

\[
P(R\mid X_{\mathrm{obs}},X_{\mathrm{mis}})
\text{ vẫn phụ thuộc vào }X_{\mathrm{mis}}.
\]

Ví dụ: người có thu nhập rất cao có xu hướng không khai báo thu nhập vì lý do riêng tư, kể cả khi đã biết tuổi, nghề nghiệp và kênh đăng ký. Thu nhập chưa quan sát vẫn liên quan tới khả năng bị thiếu.

MNAR khó xử lý nhất vì cơ chế thiếu có một phần phụ thuộc vào chính thông tin ta không nhìn thấy. Chỉ dùng các giá trị đã quan sát thường không đủ để xác định duy nhất phân phối của phần bị thiếu; cần giả định bổ sung, dữ liệu phụ, nghiên cứu xác minh hoặc phân tích độ nhạy.

### So sánh ba cơ chế

| Cơ chế | Phụ thuộc vào giá trị quan sát? | Phụ thuộc vào giá trị chưa quan sát? | Hướng xử lý thường gặp |
| --- | --- | --- | --- |
| MCAR | Không | Không | Có thể dùng complete-case hoặc imputation đơn giản trong một số mục tiêu; vẫn đánh giá mất thông tin |
| MAR | Có thể có | Không, sau khi điều kiện hóa phù hợp | Imputation có điều kiện, hồi quy, MICE hoặc mô hình xác suất có các biến giải thích thiếu |
| MNAR | Có thể có | Có | Mô hình hóa cơ chế thiếu, dùng thông tin phụ và phân tích độ nhạy; không có một phép bù đơn giản bảo đảm khử thiên lệch |

**Lưu ý quan trọng:** chỉ từ dữ liệu đã quan sát, nói chung không thể kiểm định chắc chắn MCAR, MAR hay MNAR. Ta có thể kiểm tra mối liên hệ giữa R_j với các biến quan sát để phát hiện dấu hiệu, nhưng không nhìn thấy trực tiếp giá trị đã thiếu để chứng minh MAR hay bác bỏ MNAR. Cơ chế thiếu cần được đánh giá bằng kiến thức thu thập dữ liệu và giả định chuyên môn.

## 3. Imputation bằng thống kê đơn giản

Các phương pháp thống kê thay giá trị thiếu bằng một đại lượng tóm tắt từ phần dữ liệu quan sát. Chúng dễ triển khai và là **baseline** hữu ích, nhưng có thể làm thay đổi phương sai, phân phối và mối quan hệ giữa các biến.

### 3.1. Mean imputation — bù bằng trung bình

Với biến số X, tập giá trị quan sát O gồm các dòng có R=0, tính:

\[
\boxed{
\widehat\mu=\frac{1}{|O|}\sum_{x_i\in O}x_i.
}
\]

Mỗi ô thiếu của X được thay bằng μ ước lượng.

**Phù hợp khi:** biến số có phân phối tương đối đối xứng, ít ngoại lệ và mean có ý nghĩa với mục tiêu phân tích. Nó thường được dùng làm baseline trong pipeline dự đoán đơn giản.

**Hạn chế:**

- Nhạy với ngoại lệ (outlier): một giá trị rất lớn có thể kéo trung bình lên.
- Tạo nhiều giá trị giống nhau tại trung tâm, thường làm giảm phương sai của biến sau bù.
- Làm yếu quan hệ tương quan giữa biến được bù và các biến khác.
- Không thể hiện bất định: các giá trị được bù đều bị coi như đã biết chính xác.

### 3.2. Median imputation — bù bằng trung vị

Trung vị là giá trị ở giữa sau khi sắp xếp các giá trị quan sát. Với số lượng chẵn, thường lấy trung bình của hai giá trị ở giữa:

\[
\boxed{\widehat m=\operatorname{median}(O).}
\]

Median ít bị ảnh hưởng bởi ngoại lệ hơn mean và thường hợp lý với dữ liệu lệch phải như thu nhập, thời gian chờ hoặc số tiền giao dịch. Tuy vậy, nó vẫn tạo một cụm giá trị trùng nhau, làm giảm độ phân tán và không tự bảo toàn quan hệ với các biến khác.

### 3.3. Mode imputation — bù bằng giá trị xuất hiện nhiều nhất

Với biến phân loại C, dùng:

\[
\boxed{
\widehat c=\operatorname*{arg\,max}_{c}N(C=c).
}
\]

Ví dụ, nếu kênh đăng ký quan sát có 55% Web, 35% Ứng dụng và 10% Quầy, mode là Web. Cách này đơn giản nhưng có thể làm lớp phổ biến tăng thêm một cách giả tạo và khiến tỷ lệ lớp bị méo.

### 3.4. Bù bằng hằng số hoặc một nhóm riêng

Có thể điền một giá trị hằng như 0, -1 hoặc chuỗi "Không rõ" khi:

- Giá trị đó được quy định rõ là mã biểu diễn thiếu, không nhầm với giá trị hợp lệ.
- Mô hình và bước mã hóa tiếp theo hiểu được ý nghĩa của mã đó.
- Nhóm thiếu tự nó có ý nghĩa hoặc việc thiếu là một tín hiệu cần giữ lại.

Với biến phân loại, tạo lớp **“Không rõ”** có thể tốt hơn điền mode nếu trạng thái thiếu mang thông tin. Với biến số, điền 0 mà không thêm chỉ báo có thể khiến mô hình hiểu rằng giá trị thật bằng 0; chỉ làm khi có lý do nghiệp vụ và cách mã hóa được nêu rõ.

### 3.5. Bù theo nhóm (group-wise imputation)

Thay vì dùng một thống kê chung, có thể bù theo nhóm quan sát được:

\[
\widehat x_i=\operatorname{median}
\{x_j:\,G_j=G_i,\ R_j=0\},
\]

trong đó G có thể là khu vực, loại sản phẩm, kênh đăng ký hoặc nhóm thiết bị.

Ví dụ: mức tiêu thụ điện trung vị của thiết bị loại A là 12 đơn vị, loại B là 25 đơn vị. Dùng trung vị chung cho cả hai loại có thể làm lệch cả hai nhóm; dùng trung vị theo loại có thể phản ánh khác biệt cơ bản tốt hơn.

Tuy nhiên:

- Nhóm cần đủ số quan sát để ước lượng ổn định.
- Nhóm hiếm hoặc chưa từng xuất hiện ở train cần có **fallback** (trung vị toàn cục, nhóm cha hoặc giá trị được quy định).
- Không được tạo nhóm từ thông tin chỉ có sau thời điểm dự đoán.
- Nếu thiếu dữ liệu tập trung ở một nhóm, thống kê trong nhóm vẫn có thể thiên lệch.

### Ví dụ tính tay: mean và median khác nhau thế nào?

Giả sử thời gian xử lý (phút) được quan sát là:

\[
[12,\ 15,\ \text{thiếu},\ 18,\ \text{thiếu},\ 100].
\]

Các giá trị đã quan sát: [12,15,18,100].

\[
\text{Mean}=\frac{12+15+18+100}{4}=36{,}25.
\]

\[
\text{Median}=\frac{15+18}{2}=16{,}5.
\]

Sau bù:

| Phương pháp | Dãy sau bù |
| --- | --- |
| Mean | [12; 15; 36,25; 18; 36,25; 100] |
| Median | [12; 15; 16,5; 18; 16,5; 100] |

Ngoại lệ 100 kéo mean lên cao; median phản ánh trung tâm của phần lớn quan sát tốt hơn trong ví dụ này. Nhưng cả hai cách đều **không biết hai giá trị thật bị thiếu**, và đều làm dữ liệu sau bù có những giá trị lặp lại.

## 4. Giữ lại thông tin bằng missingness indicator

Đôi khi việc một trường **bị bỏ trống** tự nó có giá trị dự báo. Ví dụ, khách hàng không khai báo thu nhập có thể có hành vi khác nhóm sẵn sàng cung cấp thông tin. Nếu chỉ điền median, mô hình không còn biết bản ghi đó từng thiếu.

Ta giữ một cột chỉ báo:

\[
R_X=
\begin{cases}
1,&X\text{ bị thiếu},\\
0,&X\text{ quan sát được}.
\end{cases}
\]

Sau đó:

1. Bù giá trị cho X để thuật toán downstream có thể xử lý.
2. Giữ R_X làm đặc trưng bổ sung.
3. Để mô hình tự học xem trạng thái thiếu có liên quan đến đầu ra hay không.

### Ví dụ

| Hồ sơ | Thu nhập quan sát | Thu nhập sau median imputation | R_income |
| --- | ---: | ---: | ---: |
| KH01 | 12 | 12 | 0 |
| KH02 | Thiếu | 20 | 1 |
| KH03 | 18 | 18 | 0 |
| KH04 | 22 | 22 | 0 |
| KH05 | Thiếu | 20 | 1 |

Nếu chỉ đưa cột thu nhập sau bù vào mô hình, KH02, KH05 và một khách hàng có thu nhập thật bằng 20 sẽ có cùng giá trị ở cột đó. Chỉ báo giúp phân biệt hai tình huống.

**Không phải lúc nào missingness indicator cũng hữu ích.** Nếu thiếu xảy ra hoàn toàn ngẫu nhiên, chỉ báo có thể không thêm tín hiệu dự đoán. Nếu cơ chế thu thập dữ liệu thay đổi, mô hình có thể học một tương quan thiếu tạm thời rồi mất hiệu lực. Chỉ báo cũng có thể mang thông tin nhạy cảm hoặc đại diện cho nhóm được phục vụ không công bằng; cần kiểm tra chính sách và hiệu năng theo nhóm.

### Cách kết hợp với imputation

| Loại biến | Cách bù thường dùng | Chỉ báo thiếu |
| --- | --- | --- |
| Số liên tục | Median/mean, mô hình có điều kiện | 0/1 cho mỗi cột thiếu |
| Phân loại | Mode hoặc lớp "Không rõ" | Có thể thêm 0/1 nếu việc thiếu có ý nghĩa riêng |
| Thời gian | Quy tắc theo miền, forward fill trong một số chuỗi | Cần chỉ báo khoảng thời gian không có phép đo |
| Trường không áp dụng | Mã trạng thái riêng hoặc giữ thiếu có chủ đích | Phân biệt “không áp dụng” với “đáng lẽ có nhưng bị thiếu” |

Nếu dùng thư viện, cần biết chỉ báo được tạo cho **những cột có thiếu ở tập fit** hay cho tất cả cột. Chẳng hạn, SimpleImputer với add_indicator=True của scikit-learn mặc định tạo chỉ báo cho các đặc trưng đã có giá trị thiếu khi fit; nếu một cột chỉ bắt đầu thiếu ở dữ liệu mới, chỉ báo cho cột đó có thể không được thêm. Khi cần một bộ cột chỉ báo cố định, phải thiết kế rõ bằng MissingIndicator với features="all" hoặc bước tạo đặc trưng riêng.

## 5. Imputation dựa trên mô hình

Các phương pháp mô hình hóa dùng thông tin từ những biến khác để dự đoán giá trị thiếu, thay vì điền cùng một thống kê cho tất cả bản ghi. Chúng có thể bảo toàn quan hệ tốt hơn khi mô hình phù hợp, nhưng cũng phức tạp, tốn tính toán và phụ thuộc giả định.

### 5.1. KNN imputation — dùng các láng giềng gần nhất

Ý tưởng: với một bản ghi bị thiếu biến X_j, tìm k bản ghi gần nhất có giá trị quan sát cho X_j, rồi lấy trung bình/trung vị (biến số) hoặc mode (biến phân loại nếu phương pháp hỗ trợ).

Một dạng trung bình có trọng số:

\[
\widehat x_{ij}
=\frac{\sum_{\ell\in N_k(i)}w_{i\ell}x_{\ell j}}
{\sum_{\ell\in N_k(i)}w_{i\ell}},
\]

trong đó N_k(i) là tập láng giềng được chọn và w_iℓ là trọng số theo khoảng cách. Nếu dùng trọng số nghịch đảo khoảng cách, cần xử lý riêng trường hợp khoảng cách bằng 0.

**Quy trình:**

1. Xác định các biến dùng để đo độ gần.
2. Chuẩn hóa thang đo nếu các biến có đơn vị khác nhau (ví dụ tuổi và thu nhập).
3. Chọn k và cách đo khoảng cách phù hợp.
4. Tìm láng giềng có giá trị ở biến cần bù.
5. Tổng hợp các giá trị của láng giềng để tạo giá trị ước lượng.

**Ưu điểm:** có thể khai thác cấu trúc cục bộ và mối liên hệ phi tuyến đơn giản mà mean/median toàn cục bỏ qua.

**Hạn chế:**

- Tốn thời gian và bộ nhớ khi tập dữ liệu lớn.
- Kết quả phụ thuộc k, chuẩn hóa và cách đo khoảng cách.
- Biến có thang đo lớn có thể chi phối khoảng cách nếu không chuẩn hóa.
- Trong không gian nhiều chiều, khái niệm “gần nhất” có thể kém hữu ích (curse of dimensionality).
- Nếu láng giềng cũng thiếu nhiều biến, tập dùng để tính khoảng cách thay đổi giữa các cặp; cần kiểm tra số chiều thực sự được so sánh.
- KNN imputation mặc định thường trả về một giá trị tổng hợp, không tự phản ánh đầy đủ bất định của giá trị chưa quan sát.

### 5.2. Regression imputation — bù bằng hồi quy

Giả sử biến X bị thiếu có liên hệ với các biến quan sát Z_1,...,Z_p. Ta huấn luyện mô hình:

\[
X=\beta_0+\beta_1Z_1+\cdots+\beta_pZ_p+\varepsilon
\]

trên những dòng có X được quan sát, rồi dự đoán X mũ cho các dòng thiếu.

**Ưu điểm:** sử dụng quan hệ có điều kiện giữa các biến; hữu ích khi biến thiếu có thể dự đoán từ đặc trưng khác.

**Hạn chế:** hồi quy dự đoán xác định có thể làm dữ liệu được bù quá gần đường hồi quy, giảm phương sai và làm tương quan trở nên mạnh giả tạo. Nếu mô hình quan hệ sai hoặc dữ liệu thiếu không thỏa giả định, ước lượng có thể thiên lệch. Với biến phân loại, cần mô hình phù hợp như logistic/multinomial hoặc phương pháp phân loại, không dùng hồi quy tuyến tính tùy tiện.

### 5.3. Iterative imputation / MICE

**Iterative imputation** lần lượt mô hình hóa mỗi biến có thiếu dựa trên những biến còn lại:

1. Khởi tạo các giá trị thiếu bằng thống kê đơn giản.
2. Chọn một biến có giá trị thiếu, dùng các biến còn lại làm đầu vào để dự đoán nó.
3. Cập nhật giá trị thiếu của biến đó.
4. Lần lượt lặp qua các biến có thiếu.
5. Lặp nhiều vòng cho đến số vòng đã đặt hoặc tiêu chí hội tụ.

**MICE (Multiple Imputation by Chained Equations)** là một họ phương pháp tạo **nhiều bộ dữ liệu đã bù** bằng cách lấy mẫu giá trị thiếu từ các mô hình có điều kiện, thay vì chỉ dùng một giá trị dự đoán xác định. Các bộ dữ liệu được phân tích riêng rồi kết hợp kết quả, nhằm phản ánh bất định do thiếu dữ liệu trong suy luận thống kê.

Phân biệt:

- **Single iterative imputation:** thường tạo một bộ dữ liệu đã bù; tiện cho pipeline dự đoán nhưng không tự phản ánh đầy đủ bất định.
- **Multiple imputation:** tạo m bộ dữ liệu đã bù có tính biến thiên; phân tích mỗi bộ và gộp ước lượng/phương sai theo quy tắc phù hợp.

Với một đại lượng cần ước lượng Q, nếu Q mũ_l là ước lượng ở bộ dữ liệu l và U_l là phương sai ước lượng trong bộ đó, quy tắc gộp kiểu Rubin là:

\[
\bar Q=\frac1m\sum_{l=1}^{m}\widehat Q_l,\qquad
\bar U=\frac1m\sum_{l=1}^{m}U_l,
\]

\[
B=\frac1{m-1}\sum_{l=1}^{m}(\widehat Q_l-\bar Q)^2,
\qquad
\boxed{T=\bar U+\left(1+\frac1m\right)B}.
\]

B thể hiện biến thiên giữa các bộ dữ liệu đã bù; T kết hợp bất định trong từng bộ và bất định do bù. Quy tắc này được dùng trong **suy luận thống kê** dưới những giả định của multiple imputation; không phải công thức chung để lấy trung bình các mô hình phân loại bất kỳ.

**Ưu điểm:** có thể phản ánh bất định tốt hơn single imputation và tận dụng quan hệ giữa nhiều biến.

**Hạn chế:** cần chọn mô hình điều kiện phù hợp, tốn tính toán, có thể khó hội tụ hoặc tạo giá trị phi thực tế nếu mô hình sai. MICE thường dựa trên giả định MAR có điều kiện trên các biến trong mô hình; nếu dữ liệu MNAR, kết quả vẫn cần giả định nhạy cảm hoặc mô hình MNAR riêng.

### 5.4. So sánh nhanh phương pháp

| Phương pháp | Thông tin sử dụng | Ưu điểm | Rủi ro chính |
| --- | --- | --- | --- |
| Mean | Một cột | Nhanh, dễ làm baseline | Nhạy ngoại lệ, giảm phương sai |
| Median | Một cột | Bền hơn với ngoại lệ | Bỏ qua quan hệ với biến khác |
| Mode | Một cột phân loại | Đơn giản | Tăng giả tạo lớp phổ biến |
| Theo nhóm | Một cột + biến nhóm | Giữ khác biệt nhóm | Nhóm nhỏ, thiếu nhóm mới |
| KNN | Các bản ghi tương tự | Tận dụng cấu trúc cục bộ | Khoảng cách, chiều cao, chi phí |
| Hồi quy | Quan hệ dự đoán giữa biến | Dùng thông tin có điều kiện | Mô hình sai, phương sai bị co |
| Iterative/MICE | Nhiều biến và mô hình điều kiện | Mô tả phụ thuộc phức tạp hơn | Tính toán, giả định và hội tụ |

Không có phương pháp tốt nhất cho mọi bộ dữ liệu. Mean/median có thể là baseline tốt và dễ kiểm soát; KNN hoặc iterative imputation có thể phù hợp khi quan hệ giữa biến đủ mạnh và được kiểm chứng. Với phân tích thống kê cần suy luận, multiple imputation thường đáng xem xét hơn việc điền một giá trị cố định rồi coi như quan sát thật.

## 6. Xử lý theo loại dữ liệu và cấu trúc thời gian

### 6.1. Biến số

- **Mean:** cân nhắc với phân phối tương đối đối xứng và ít ngoại lệ.
- **Median:** phù hợp hơn với dữ liệu lệch hoặc có ngoại lệ.
- **Theo nhóm:** dùng khi có khác biệt rõ giữa nhóm và đủ mẫu.
- **KNN/hồi quy/iterative:** khi biến khác cung cấp thông tin dự đoán và có thể xây dựng mô hình hợp lý.
- **Chỉ báo thiếu:** giữ thông tin về quá trình quan sát nếu phù hợp.

Không nên bù mọi cột số bằng mean chỉ vì kiểu dữ liệu là số. ID, mã bưu chính hoặc mã sản phẩm là biến định danh; trung bình của chúng không có ý nghĩa.

### 6.2. Biến phân loại

Có thể dùng mode hoặc lớp riêng "Không rõ" khi sự thiếu mang ý nghĩa. Với trường không áp dụng, nên dùng trạng thái riêng như "Không áp dụng" thay vì gộp vào "Không rõ". Nếu có quá nhiều lớp hiếm, cần kiểm tra cách mã hóa one-hot và ảnh hưởng của việc gộp lớp.

### 6.3. Dữ liệu thời gian

Trong chuỗi thời gian, thứ tự quan sát rất quan trọng:

- **Forward fill:** dùng giá trị quan sát gần nhất trong quá khứ; phù hợp khi trạng thái được giả định giữ nguyên đến lần đo sau.
- **Backward fill:** dùng giá trị ở tương lai gần nhất; có thể gây rò rỉ nếu tại thời điểm dự đoán tương lai chưa xảy ra.
- **Interpolation:** nội suy giữa hai mốc; phù hợp khi quá trình biến thiên tương đối trơn và cả hai đầu mốc được phép dùng. Nội suy hai phía thường không hợp lệ cho dự báo thời gian thực nếu điểm phía sau nằm trong tương lai.
- **Mô hình chuỗi:** dùng trạng thái, xu hướng, mùa vụ hoặc mô hình dự báo để ước lượng; cần tôn trọng mốc thời gian và dữ liệu sẵn có.

Ví dụ:

| Thời điểm | Nhiệt độ đo được |
| --- | ---: |
| 09:00 | 20 |
| 10:00 | Thiếu |
| 11:00 | 22 |

Nội suy tuyến tính cho 10:00 là 21. Nhưng nếu hệ thống phải phát cảnh báo ngay tại 10:00, nó **chưa biết** giá trị lúc 11:00; dùng 22 để nội suy là leakage. Khi ấy chỉ được dùng thông tin có trước hoặc tại 10:00, chẳng hạn forward fill 20 theo giả định trạng thái giữ ổn định, hoặc một mô hình dự báo đã huấn luyện.

## 7. Đặt imputation trong pipeline để tránh data leakage

Một lỗi nghiêm trọng là tính mean/median từ **toàn bộ dữ liệu trước khi chia train/test**. Khi ấy thống kê của tập test đã ảnh hưởng đến bước biến đổi dữ liệu dùng để huấn luyện, dù nhãn test không được dùng trực tiếp.

### Quy trình đúng

1. Xác định đơn vị chia dữ liệu và tách **train/validation/test** trước khi fit bộ bù.
2. Fit imputer trên **train** để học mean, median, mode, thống kê nhóm hoặc tham số mô hình.
3. Dùng đúng imputer đã fit để transform train, validation và test.
4. Với cross-validation, đặt imputer trong **Pipeline** để mỗi fold chỉ học thống kê từ phần train của fold đó.
5. Nếu dữ liệu theo thời gian hoặc theo người/thiết bị, dùng cách chia phù hợp (time split/group split), không trộn các bản ghi liên quan giữa train và test.

```mermaid
flowchart TD
    A["Dữ liệu thô"] --> B["Chia train / validation / test"]
    B --> C["Fit imputer chỉ trên train"]
    C --> D["Transform train"]
    C --> E["Transform validation bằng cùng imputer"]
    C --> F["Transform test bằng cùng imputer"]
    D --> G["Fit mô hình trên train đã xử lý"]
    E --> H["Chọn cấu hình trên validation"]
    G --> H
    H --> I["Đánh giá cuối trên test độc lập"]
    F --> I
```

**Ví dụ rò rỉ:** tập train có thu nhập [10,20,30], tập test có [1000]. Nếu tính median trên cả bốn dòng, median là 25; nếu chỉ fit trên train, median là 20. Giá trị 1000 của test đã ảnh hưởng phép biến đổi khi tính median chung. Trong pipeline đúng, test chỉ được transform bằng median 20 đã học từ train.

### Mã Python với scikit-learn

Đoạn mã sau minh họa cách đặt imputer, chuẩn hóa và mã hóa phân loại trong pipeline. Giả sử dữ liệu đã được làm sạch tên cột và X, y là bảng đặc trưng cùng nhãn:

```python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


numeric_features = ["age", "monthly_income"]
categorical_features = ["signup_channel", "region"]

numeric_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(
        strategy="most_frequent",
        add_indicator=True,
    )),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer(transformers=[
    ("numeric", numeric_pipeline, numeric_features),
    ("categorical", categorical_pipeline, categorical_features),
])

model = Pipeline(steps=[
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# Tách dữ liệu trước khi fit mọi bước tiền xử lý.
X_train, X_test, y_train, y_test = train_test_split(
    X, y,
    test_size=0.2,
    random_state=42,
    stratify=y,
)

# Imputer, scaler và encoder chỉ fit trên train.
model.fit(X_train, y_train)
predictions = model.predict(X_test)
probabilities = model.predict_proba(X_test)
```

Khi đánh giá bằng cross-validation, truyền **toàn bộ pipeline** vào cross_validate/cross_val_score; không fit imputer một lần trên toàn bộ dữ liệu trước rồi mới chia fold. Với bài toán thời gian, thay train_test_split bằng cách chia theo thời gian; với nhiều dòng của cùng khách hàng/thiết bị, cân nhắc chia theo nhóm.

Trong ví dụ, add_indicator=True chỉ tạo chỉ báo cho những cột đã có thiếu khi pipeline fit. Nếu cần chỉ báo cho mọi cột ngay cả khi train không thiếu nhưng dữ liệu mới có thể thiếu, cần thiết kế riêng bước chỉ báo với tập cột cố định. Cũng cần kiểm tra phiên bản scikit-learn và kiểu dữ liệu đầu vào, vì một số tùy chọn/kiểu đầu ra có thể khác giữa phiên bản.

## 8. Đánh giá imputation như thế nào?

Không nên chỉ nhìn xem sau bù có còn giá trị thiếu không. Một tập dữ liệu không còn NaN vẫn có thể bị méo phân phối, mất quan hệ hoặc mang thiên lệch mới.

### 8.1. Đánh giá trực tiếp trên giá trị đã biết

Một cách thực nghiệm là:

1. Lấy một tập các giá trị **đã quan sát** làm giá trị tham chiếu.
2. Che một phần các giá trị này theo một cơ chế mô phỏng đã xác định.
3. Chạy imputation trên phần dữ liệu còn lại.
4. So sánh giá trị bù với giá trị thật đã che.

Với biến số:

\[
\mathrm{MAE}=\frac1n\sum_{i=1}^{n}|x_i-\widehat x_i|,
\qquad
\mathrm{RMSE}=\sqrt{\frac1n\sum_{i=1}^{n}(x_i-\widehat x_i)^2}.
\]

MAE dễ diễn giải theo đơn vị biến; RMSE phạt sai số lớn mạnh hơn. Với biến phân loại, có thể dùng accuracy hoặc macro-F1 trên các giá trị được che, đồng thời báo cáo theo lớp nếu mất cân bằng.

**Giới hạn:** che ngẫu nhiên các giá trị đang quan sát thường mô phỏng MCAR; nó không chứng minh imputation tốt dưới MAR/MNAR. Nếu thu nhập cao có xu hướng bị bỏ trống, việc ngẫu nhiên che các mức thu nhập quan sát được có thể không tái hiện đúng cơ chế thiếu thật. Cần thiết kế kịch bản mô phỏng bám theo cơ chế thu thập dữ liệu và phân tích độ nhạy.

### 8.2. Kiểm tra phân phối và quan hệ

So sánh trước/sau bù:

- Trung bình, trung vị, phương sai, phân vị và phạm vi giá trị.
- Phân phối theo nhóm, thời gian và nguồn dữ liệu.
- Tương quan hoặc quan hệ có điều kiện với các biến liên quan.
- Tỷ lệ giá trị ngoài miền hợp lệ, giá trị âm bất khả thi hoặc danh mục không được phép.
- Mức độ thay đổi của phân phối lớp và chỉ báo thiếu.

Không yêu cầu mọi thống kê phải giữ nguyên: imputation có thể thay đổi chúng. Mục tiêu là phát hiện biến đổi **không hợp lý** hoặc vượt mức chấp nhận của bài toán.

### 8.3. Đánh giá tác động lên mô hình downstream

So sánh các phương pháp trong cùng thiết kế chia dữ liệu:

| Phương pháp | Câu hỏi đánh giá |
| --- | --- |
| Bỏ dòng thiếu (baseline complete-case) | Mất bao nhiêu mẫu? Hiệu năng và thành phần nhóm thay đổi ra sao? |
| Mean/median/mode | Baseline đơn giản có đủ tốt và ổn định không? |
| Thống kê theo nhóm | Có cải thiện nhóm khác biệt mà không overfit nhóm nhỏ không? |
| KNN/iterative | Lợi ích dự đoán có đáng với thời gian, bộ nhớ và độ phức tạp? |
| Imputation + indicator | Chỉ báo thiếu có giúp dự đoán ngoài mẫu và có ổn định theo thời gian không? |
| Multiple imputation | Bất định ước lượng và kết luận thống kê thay đổi ra sao? |

Với phân loại, dùng các chỉ số đúng mục tiêu như precision, recall, F1, PR-AUC, log loss hoặc calibration. Với hồi quy, cân nhắc MAE/RMSE và sai số theo vùng giá trị. Luôn xem xét **hiệu năng theo nhóm**; một phương pháp có điểm tổng thể tốt có thể làm nhóm thường xuyên thiếu dữ liệu bị dự đoán kém hơn.

## 9. Những trường hợp cần đặc biệt cẩn trọng

### 9.1. MNAR và phân tích độ nhạy

Nếu cơ chế thiếu phụ thuộc giá trị chưa quan sát, không có cách imputation từ dữ liệu quan sát đơn thuần nào bảo đảm khôi phục đúng phân phối thật. Một số hướng tiếp cận:

- Thu thập thêm thông tin phụ hoặc khảo sát một mẫu có quy trình theo dõi khác để hiểu nhóm không phản hồi.
- Đặt mô hình MNAR có tham số nhạy cảm (ví dụ giả định nhóm không khai báo có thu nhập trung bình cao hơn một lượng δ so với dự đoán MAR), rồi đánh giá kết luận thay đổi thế nào theo δ.
- Dùng mô hình selection/pattern-mixture khi có cơ sở và dữ liệu phù hợp.
- Báo rõ kết luận phụ thuộc giả định nào; không trình bày một giá trị bù như sự thật đã quan sát.

### 9.2. Thiếu có cấu trúc và “không áp dụng”

Ví dụ một bệnh nhân không được làm xét nghiệm vì bác sĩ xác định xét nghiệm không cần thiết. Đây có thể là **không áp dụng theo quy trình**, khác với xét nghiệm bị quên hoặc máy không đo được. Nếu gộp cả hai thành giá trị thiếu, mô hình imputation có thể trộn hai cơ chế khác nhau. Hãy cân nhắc thêm biến trạng thái như “không chỉ định”, “chưa thực hiện”, “lỗi thiết bị” nếu có căn cứ và được phép dùng.

### 9.3. Dữ liệu nhóm, dữ liệu thời gian và dữ liệu nhạy cảm

- Khi nhiều dòng thuộc cùng khách hàng hoặc thiết bị, thống kê imputation có thể học đặc trưng riêng của một nhóm; chia train/test cần tránh cùng một thực thể xuất hiện ở cả hai tập nếu mục tiêu là tổng quát hóa sang thực thể mới.
- Với chuỗi thời gian, không dùng giá trị tương lai trong bước bù cho một dự báo tại thời điểm quá khứ.
- Chỉ báo thiếu có thể tiết lộ hành vi không cung cấp dữ liệu, tình trạng sức khỏe hoặc hoàn cảnh nhạy cảm. Cần xem xét mục đích, quyền truy cập, tính công bằng và chính sách sử dụng.
- Nếu dữ liệu được cập nhật định kỳ, phải theo dõi tỷ lệ thiếu và phân phối chỉ báo theo phiên bản nguồn; thay đổi form nhập liệu có thể làm mô hình đổi hành vi.

## 10. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Điền 0 cho mọi ô thiếu | Nhầm thiếu với giá trị 0 thật | Dùng chiến lược có ý nghĩa và chỉ báo nếu phù hợp |
| Tính mean/median trên cả train và test | Data leakage | Fit imputer trên train/fold train, transform các tập còn lại |
| Bù mọi cột bằng mean | Nhạy ngoại lệ, bỏ qua dạng phân phối và nhóm | Chọn theo kiểu biến, phân phối và baseline |
| Chỉ đánh giá tỷ lệ ô trống sau bù | Không phát hiện méo phân phối hoặc sai số | Kiểm tra sai số mô phỏng, phân phối và hiệu năng downstream |
| Dùng KNN khi chưa chuẩn hóa | Biến thang đo lớn chi phối khoảng cách | Chuẩn hóa trong pipeline và kiểm tra metric |
| Dùng hồi quy dự đoán xác định rồi coi giá trị như quan sát thật | Làm giảm phương sai, quá tự tin | Xem xét stochastic/multiple imputation khi cần suy luận |
| Bỏ toàn bộ dòng thiếu | Mất dữ liệu và có thể thiên lệch | Đánh giá cơ chế thiếu và mục tiêu trước khi loại |
| Dùng backward fill cho dự báo thời gian thực | Nhìn thấy tương lai | Chỉ dùng thông tin có sẵn tại thời điểm dự đoán |
| Coi MNAR như MAR mà không phân tích | Có thể tạo ước lượng thiên lệch | Phân tích độ nhạy và thu thập bằng chứng bổ sung |
| Gộp “không áp dụng” với “không biết” | Mất ý nghĩa nghiệp vụ | Mã hóa trạng thái riêng |
| Bỏ chỉ báo thiếu dù thiếu có tín hiệu | Mất thông tin về quá trình quan sát | Thử indicator và đánh giá ngoài mẫu |
| Giữ indicator mà không theo dõi drift | Mô hình học tương quan tạm thời | Theo dõi tỷ lệ thiếu, calibration và hiệu năng theo thời gian |

## 11. Bài tập thực hành và tự đối chiếu

### Bài 1 — Chọn cách bù thống kê

Một cột thời gian xử lý (phút) có các giá trị quan sát:

\[
[8,\ 10,\ 11,\ 13,\ 90,\ \text{thiếu},\ \text{thiếu}].
\]

1. Tính mean và median từ các giá trị đã quan sát.
2. Nếu dùng mean và median, hai giá trị thiếu được điền thế nào?
3. Phương pháp nào ít bị ảnh hưởng bởi giá trị 90? Vì sao?
4. Nêu hai hạn chế của cả hai phương pháp.

### Bài 2 — Nhận diện cơ chế thiếu

Với mỗi tình huống, chọn MCAR, MAR hoặc MNAR **theo giả định được mô tả** và giải thích:

1. Cảm biến mất gói tin do lỗi truyền ngẫu nhiên, không liên quan tới trạng thái hay giá trị đo.
2. Người dùng trên ứng dụng di động thường bỏ trống nghề nghiệp hơn người đăng ký tại quầy; sau khi biết kênh và các biến quan sát, xác suất thiếu không phụ thuộc nghề nghiệp thật.
3. Người có thu nhập rất cao có xu hướng không khai báo vì mức thu nhập của chính họ, kể cả sau khi đã biết tuổi và nghề nghiệp.

### Bài 3 — Missingness indicator

Một mô hình dự đoán khả năng khách hàng gia hạn. Thu nhập được bù bằng median 20 triệu đồng. Hai khách hàng có thu nhập quan sát thật bằng 20 và một khách hàng bị thiếu thu nhập cũng được bù thành 20.

1. Nếu chỉ dùng cột thu nhập sau bù, mô hình phân biệt ba trường hợp này được không?
2. Đề xuất cột chỉ báo và nêu cách diễn giải.
3. Vì sao chỉ báo có thể mất tác dụng khi quy trình thu thập dữ liệu thay đổi?

### Bài 4 — Tránh leakage

Tập train có thu nhập [10,20,30], tập test có [1000].

1. Tính median train.
2. Tính median nếu gộp cả train và test.
3. Mô tả quy trình đúng để transform test.
4. Vì sao cross-validation cũng cần đặt imputer bên trong pipeline?

### Bài 5 — Chọn phương pháp theo mục tiêu

Chọn cách tiếp cận phù hợp và giải thích cho từng tình huống:

1. Một biến thu nhập lệch phải, có ngoại lệ lớn; cần baseline dự đoán.
2. Nhiều biến số liên quan, dữ liệu cỡ vừa, cần thử khai thác cấu trúc láng giềng.
3. Một nghiên cứu cần ước lượng hệ số hồi quy và phản ánh bất định do dữ liệu thiếu dưới giả định MAR.
4. Nhiệt độ cảm biến thiếu một mốc trong quá khứ; hệ thống dự báo trực tuyến chỉ được dùng dữ liệu đến thời điểm đó.
5. Một cột không áp dụng cho nhiều bản ghi theo quy trình nghiệp vụ.

### Bài 6 — Đánh giá imputation

Nhóm A chọn ngẫu nhiên 20% giá trị quan sát để che, bù lại bằng median và đạt MAE thấp. Nhóm kết luận median sẽ không thiên lệch cho toàn bộ dữ liệu thiếu trong triển khai.

1. Kết luận đó có vượt quá bằng chứng không?
2. Phép thử che ngẫu nhiên đang mô phỏng cơ chế thiếu nào gần nhất?
3. Cần thêm dữ liệu/kiểm tra gì nếu nghi ngờ MNAR?
4. Nêu ít nhất hai kiểm tra downstream ngoài MAE.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Tổng các giá trị quan sát là 132, có 5 giá trị nên mean = 132/5 = 26,4. Dãy đã sắp xếp [8,10,11,13,90], median là **11**. Mean impute điền 26,4; median impute điền 11. Median ít bị kéo bởi 90. Cả hai bỏ qua biến liên quan và làm giảm biến thiên khi nhiều giá trị được thay bằng một hằng số.

**Bài 2.** (1) MCAR theo giả định. (2) MAR vì việc thiếu phụ thuộc kênh đăng ký đã quan sát, không còn phụ thuộc nghề nghiệp sau khi điều kiện hóa theo các biến đã nêu. (3) MNAR vì xác suất thiếu vẫn phụ thuộc vào giá trị thu nhập chưa quan sát.

**Bài 3.** Không: cả ba cùng giá trị 20. Thêm R_income = 1 cho trường hợp thiếu và 0 cho trường hợp quan sát. Chỉ báo có thể mất ý nghĩa nếu biểu mẫu thay đổi hoặc nhóm khách hàng mới có hành vi khai báo khác; cần theo dõi phân phối và hiệu năng.

**Bài 4.** Median train là 20. Median gộp [10,20,30,1000] là (20+30)/2 = 25. Fit imputer bằng train để học 20, rồi transform test bằng chính giá trị 20 đó. Trong cross-validation, mỗi fold phải fit imputer trên phần train của fold, nếu không thống kê từ fold validation lọt vào tiền xử lý.

**Bài 5.** (1) Median baseline. (2) KNN imputation, chuẩn hóa và đánh giá k/khoảng cách. (3) Multiple imputation như MICE dưới giả định phù hợp, kết hợp ước lượng và phương sai. (4) Forward fill hoặc mô hình chỉ dùng dữ liệu quá khứ, kiểm tra tính hợp lý của giả định. (5) Mã hóa trạng thái “không áp dụng” riêng, không bù bằng một giá trị thu nhập/đại lượng giả.

**Bài 6.** Kết luận vượt quá bằng chứng. Che ngẫu nhiên gần với MCAR, không kiểm chứng MAR/MNAR. Cần tìm hiểu lý do thiếu, thu thập mẫu xác minh có cơ chế khác hoặc dữ liệu phụ, xây dựng phân tích độ nhạy MNAR. Kiểm tra thêm phân phối/tương quan sau bù, hiệu năng downstream, calibration, lỗi theo nhóm và độ ổn định theo thời gian.

</details>

## Tổng kết

- **Imputation** thay thế giá trị chưa quan sát bằng ước lượng, nhưng phải phân biệt thiếu thật sự, không áp dụng và trạng thái chưa xảy ra.
- **MCAR, MAR, MNAR** mô tả cơ chế thiếu; chúng quyết định mức độ đáng tin của các giả định dùng để bù và suy luận. MNAR thường cần thông tin hoặc phân tích độ nhạy bổ sung.
- **Mean, median, mode, hằng số và thống kê theo nhóm** là các baseline dễ hiểu; **KNN, hồi quy và iterative/MICE** có thể khai thác quan hệ giữa biến nhưng phức tạp và phụ thuộc mô hình.
- **Missingness indicator** giữ lại thông tin về việc một trường không được quan sát; nó cần được đánh giá về tính ổn định và tác động theo nhóm.
- Fit imputer **chỉ trên dữ liệu train của từng lần chia**, sau đó dùng cùng phép biến đổi cho validation/test. Đặt imputer trong pipeline giúp tránh leakage khi cross-validation.
- Đánh giá cần kết hợp **sai số bù, phân phối, quan hệ giữa biến, hiệu năng downstream và khả năng khái quát hóa**; một MAE thấp trên giá trị bị che ngẫu nhiên không chứng minh phương pháp phù hợp với cơ chế thiếu thật.

Imputation tốt không phải là làm cho bảng dữ liệu hết ô trống bằng mọi giá. Đó là lựa chọn có căn cứ về cơ chế thiếu, cách ước lượng, thông tin bất định và cách kiểm chứng để mô hình học từ dữ liệu đáng tin cậy hơn.
