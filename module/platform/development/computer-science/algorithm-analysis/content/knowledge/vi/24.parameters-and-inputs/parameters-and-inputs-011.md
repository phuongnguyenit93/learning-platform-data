# Phân tích làm trơn theo mức nhiễu của dữ liệu

Phân tích trường hợp xấu nhất đánh giá thuật toán trên đầu vào khó nhất, còn phân tích trung bình cần một phân phối đầu vào được giả định trước. Phân tích làm trơn (smoothed analysis) kết hợp hai góc nhìn: một đối thủ được chọn đầu vào gốc tùy ý, sau đó đầu vào được nhiễu ngẫu nhiên ở một mức xác định; ta đo thời gian kỳ vọng theo nhiễu và lấy trường hợp xấu nhất theo đầu vào gốc.

Mức nhiễu là tham số quan trọng. Nhiễu rất nhỏ giữ đầu vào gần trường hợp xấu nhất; nhiễu lớn hơn có thể làm các cấu hình suy biến hoặc gần suy biến trở nên ít có khả năng xuất hiện. Vì vậy, độ phức tạp làm trơn được xem như một hàm theo kích thước đầu vào và cường độ nhiễu, thay vì chỉ một con số tiệm cận duy nhất.

Bài học xây dựng mô hình toán học cho mức nhiễu, phân biệt phân tích làm trơn với worst-case và average-case, minh họa cách tính xác suất vùng đầu vào xấu, và trình bày quy trình chứng minh cùng các lưu ý khi chọn phân phối nhiễu.

## 1. Ba cách nhìn về hiệu năng

### 1.1. Phân tích trường hợp xấu nhất

Với thuật toán A và tập đầu vào kích thước n, thời gian trường hợp xấu nhất là:

~~~text
T_worst(n) = sup_{x in I_n} T_A(x)
~~~

Trong đó I_n là tập đầu vào hợp lệ kích thước n. Cách phân tích này bảo đảm cho mọi đầu vào, nhưng đôi khi bị chi phối bởi những cấu hình rất đặc biệt.

### 1.2. Phân tích trung bình

Nếu có phân phối D_n trên đầu vào, thời gian trung bình là:

~~~text
T_avg(n) = E_{x ~ D_n}[T_A(x)]
~~~

Kết quả phụ thuộc vào D_n. Nếu phân phối không phản ánh dữ liệu thực tế, kết luận trung bình có thể ít hữu ích; một đối thủ có thể chọn đầu vào nằm ngoài vùng phổ biến của D_n.

### 1.3. Phân tích làm trơn

Phân tích làm trơn bắt đầu từ đầu vào gốc x do đối thủ chọn. Sau đó ta thêm nhiễu ngẫu nhiên và tính thời gian kỳ vọng. Cuối cùng lấy supremum theo mọi đầu vào gốc:

~~~text
T_sm(n, sigma) = sup_{x in I_n} E_{eta ~ D_sigma}[T_A(x + eta)]
~~~

Đầu vào gốc vẫn có thể là trường hợp xấu nhất. Điều ngẫu nhiên nằm ở phép nhiễu eta, không phải ở giả định rằng đối thủ tự chọn x theo một phân phối thuận lợi.

## 2. Mức nhiễu sigma và mô hình perturbation

Giả sử đầu vào là vector x trong R^d. Một cách tham số hóa phổ biến là:

~~~text
X_sigma = x + sigma * Z
~~~

Trong đó Z là vector nhiễu có phân phối đã chọn, còn sigma >= 0 điều khiển cường độ nhiễu. Nếu mỗi tọa độ Z_i có độ lệch chuẩn 1, sigma là độ lệch chuẩn của nhiễu theo từng tọa độ.

Ví dụ:

- **Nhiễu Gaussian:** Z_i độc lập theo phân phối chuẩn N(0,1). Khi đó mỗi tọa độ được nhiễu với độ lệch chuẩn sigma.
- **Nhiễu đều bị chặn:** Z_i độc lập và đều trên [-1,1], nên độ lệch tối đa của tọa độ là sigma.
- **Nhiễu theo tỷ lệ:** độ lệch được nhân thêm theo độ lớn hoặc đơn vị của tọa độ, phù hợp khi các thành phần có thang đo khác nhau.

Không có một định nghĩa sigma dùng chung cho mọi bài toán. Khi báo cáo kết quả, phải nêu rõ phân phối, đơn vị, hiệp phương sai giữa các tọa độ và sigma là độ lệch chuẩn, bán kính hay tham số tỷ lệ.

### 2.1. Độ phức tạp làm trơn là hàm của sigma

Với quy ước X_sigma = x + sigma Z:

- Khi sigma = 0, không có nhiễu và biểu thức trở về thời gian trường hợp xấu nhất, nếu thuật toán và miền đầu vào được định nghĩa nhất quán.
- Khi sigma tăng, phân phối đầu vào quanh mỗi tâm x rộng hơn; các cấu hình gần suy biến có thể ít chi phối kỳ vọng hơn.
- Với sigma rất lớn, đầu vào có thể rời xa miền hoặc thang đo có ý nghĩa. Khi đó cần xác định rõ cách xử lý tính hợp lệ và không nên diễn giải kết quả như một mô hình dữ liệu thực tế nếu chưa có cơ sở.

Không được mặc định T_sm(n, sigma) luôn giảm đơn điệu theo sigma. Điều đó còn phụ thuộc vào thuật toán, hình học của vùng đầu vào tốn kém và họ phân phối nhiễu. Muốn khẳng định đơn điệu phải chứng minh riêng.

### 2.2. Nhiễu cộng và nhiễu nhân

Nhiễu cộng có dạng x + sigma Z. Nhiễu nhân có thể có dạng x_i(1 + sigma Z_i), hoặc một phép biến đổi tương đương theo mô hình dữ liệu. Nhiễu cộng phù hợp với đại lượng có đơn vị tuyệt đối; nhiễu nhân thường phù hợp khi sai lệch tương đối mới có ý nghĩa.

Nếu tọa độ có đơn vị khác nhau, dùng cùng một sigma tuyệt đối cho mọi tọa độ có thể làm mô hình mất ý nghĩa. Cần chuẩn hóa dữ liệu hoặc định nghĩa ma trận tỷ lệ nhiễu.

## 3. Ví dụ minh họa: thuật toán nhạy với một vùng suy biến

Xét một thuật toán đồ chơi nhận đầu vào vô hướng y. Thời gian chạy được mô hình hóa đơn giản:

~~~text
T_A(y) = n^2, nếu |y| <= tau
T_A(y) = 1,   nếu |y| > tau
~~~

Vùng |y| <= tau là vùng suy biến khiến thuật toán làm nhiều việc; bên ngoài vùng này, thuật toán chạy nhanh. Đây chỉ là ví dụ toán học để minh họa phép tính, không phải mô tả một thuật toán thực tế cụ thể.

Giả sử đầu vào gốc x do đối thủ chọn, sau đó thêm nhiễu đều eta phân phối Uniform[-sigma, sigma], với sigma > 0. Xác suất đầu vào sau nhiễu rơi vào vùng chậm là:

~~~text
P(|x + eta| <= tau)
  = length([-tau, tau] intersect [x-sigma, x+sigma]) / (2 sigma)
~~~

Đối thủ chọn x để tối đa hóa độ dài giao. Giá trị lớn nhất bằng 2 min(tau, sigma), đạt được khi hai khoảng được căn giữa. Vì vậy:

~~~text
sup_x P(|x + eta| <= tau) = min(1, tau/sigma)
~~~

Thời gian kỳ vọng làm trơn là:

~~~text
T_sm(n, sigma) = 1 + (n^2 - 1) * min(1, tau/sigma)
~~~

Khi sigma <= tau, nhiễu vẫn nằm trong vùng chậm nếu tâm được chọn tại x = 0, nên kỳ vọng vẫn là n^2. Khi sigma > tau, xác suất rơi vào vùng chậm giảm theo tau/sigma. Ví dụ cho thấy mức nhiễu có thể quyết định xác suất gặp cấu hình xấu và do đó ảnh hưởng trực tiếp đến kỳ vọng thời gian.

Nếu sigma = 0, không có perturbation; đối thủ chọn x = 0 và thời gian trường hợp xấu nhất là n^2.

## 4. Kỹ thuật chứng minh cận làm trơn

Một chứng minh thường xác định tập đầu vào xấu B, nơi thuật toán có thể chạy chậm. Sau đó ta chặn xác suất đầu vào sau nhiễu rơi vào B, đồng đều theo tâm x do đối thủ chọn.

Giả sử thời gian chạy không vượt T_fast bên ngoài B và không vượt T_slow bên trong B, với T_slow >= T_fast. Khi đó:

~~~text
E[T_A(x + eta)]
  <= T_fast + (T_slow - T_fast) * P(x + eta in B)
~~~

Do đó:

~~~text
T_sm(n, sigma)
  <= T_fast + (T_slow - T_fast)
     * sup_x P(x + eta in B)
~~~

Nếu xác suất vùng xấu đủ nhỏ theo sigma, ta thu được cận làm trơn tốt dù thời gian xấu nhất có thể lớn.

### 4.1. Dùng chặn mật độ

Giả sử eta có mật độ xác suất p_eta và p_eta(z) <= M_sigma với mọi z. Nếu vùng xấu B có thể tích hữu hạn, thì với mọi tâm x:

~~~text
P(x + eta in B) <= M_sigma * volume(B)
~~~

Vì vậy:

~~~text
sup_x P(x + eta in B) <= min(1, M_sigma * volume(B))
~~~

Với nhiễu Gaussian đẳng hướng trong R^d có độ lệch chuẩn sigma, mật độ cực đại là (2 pi sigma^2)^(-d/2). Với nhiễu đều trên một hộp có cạnh dài 2 sigma, mật độ bên trong hộp là (2 sigma)^(-d). Các công thức này có ích khi vùng xấu có thể tích nhỏ so với vùng nhiễu.

### 4.2. Dùng chống tập trung cho điều kiện gần suy biến

Nhiều thuật toán chạy chậm khi một biểu thức gần bằng 0, hai giá trị gần trùng nhau hoặc một ma trận gần suy biến. Nếu biểu thức đó sau nhiễu có phân phối với mật độ bị chặn, ta có thể chặn xác suất nằm trong một khoảng rất hẹp.

Ví dụ, nếu Z có phân phối chuẩn chuẩn hóa trong R^d và a là vector khác 0, thì a dot (x + sigma Z) là biến chuẩn có độ lệch chuẩn sigma times ||a||. Vì mật độ chuẩn một chiều không vượt 1/(sqrt(2 pi) sigma ||a||), ta có:

~~~text
P(|a dot (x + sigma Z) - b| <= epsilon)
  <= 2 epsilon / (sqrt(2 pi) sigma ||a||)
~~~

Cận này đúng với mọi tâm x và mọi b. Nó cho thấy xác suất một biểu thức tuyến tính rơi rất gần ngưỡng giảm khi sigma tăng hoặc khi khoảng epsilon thu hẹp.

### 4.3. Nhiều điều kiện xấu

Nếu thuật toán chậm khi ít nhất một trong các sự kiện xấu B_1, ..., B_k xảy ra, ta có thể dùng union bound:

~~~text
P(B_1 or ... or B_k) <= sum_j P(B_j)
~~~

Không cần các sự kiện xấu độc lập. Tuy nhiên, từng xác suất phải được chặn đồng đều theo đầu vào gốc x. Nếu số sự kiện k tăng theo n, phải giữ hệ số k trong cận cuối cùng.

## 5. Đọc cận theo cả n và sigma

Một kết quả làm trơn thường có dạng:

~~~text
T_sm(n, sigma) <= poly(n, 1/sigma)
~~~

Điều này nói thời gian kỳ vọng là đa thức theo kích thước đầu vào và nghịch đảo mức nhiễu. Nếu sigma được bảo đảm không nhỏ hơn một đa thức nghịch đảo theo n, tức sigma >= 1/poly(n), thì cận trên trở thành đa thức theo n.

Ngược lại, nếu sigma nhỏ theo hàm mũ, một cận đa thức theo 1/sigma có thể vẫn rất lớn theo n. Vì vậy không nên chỉ nói thuật toán có thời gian làm trơn đa thức mà bỏ qua miền giá trị của sigma.

Khi so sánh hai thuật toán hoặc hai kết quả, phải thống nhất:

- sigma là độ lệch chuẩn, phương sai, bán kính hay nghịch đảo cường độ nhiễu;
- nhiễu áp dụng cho từng tọa độ hay toàn bộ vector;
- số chiều d có phụ thuộc n hay không;
- cận là đa thức theo n, theo 1/sigma hay theo cả hai;
- kết quả có đồng đều với mọi tâm x hay chỉ đúng với một phân phối tâm cụ thể.

Trong không gian nhiều chiều, xác suất của vùng nhỏ có thể phụ thuộc mạnh vào d. Chẳng hạn mật độ Gaussian cực đại tỉ lệ sigma^(-d), nên một cận thể tích đơn giản có thể trở nên yếu khi d tăng.

## 6. Ứng dụng và ý nghĩa

Phân tích làm trơn hữu ích khi thuật toán có thời gian xấu trên các cấu hình chính xác hoặc gần suy biến, nhưng những cấu hình đó khó tồn tại sau một nhiễu nhỏ có phân phối hợp lý.

Các tình huống thường gặp:

- **Quy hoạch tuyến tính:** dữ liệu gần suy biến hoặc nhiều ràng buộc gần đồng thời có thể làm một số thuật toán simplex có hành vi xấu. Phân tích làm trơn nghiên cứu thời gian kỳ vọng sau nhiễu các hệ số theo một mô hình cụ thể.
- **Hình học tính toán:** các điểm gần thẳng hàng, gần đồng viên hoặc có nhiều khoảng cách gần bằng nhau có thể gây nhiều trường hợp hòa và nhánh xử lý đặc biệt.
- **Đại số số và điều kiện số:** nhiễu nhỏ có thể giúp nghiên cứu xác suất một ma trận hoặc biểu thức rơi gần vùng suy biến, dù kết quả còn phụ thuộc chuẩn và mô hình nhiễu.
- **Thuật toán dựa trên thứ tự hoặc khoảng cách:** perturbation có thể phá hòa và giảm tần suất các cấu hình có nhiều giá trị gần trùng.

Một ví dụ lịch sử nổi tiếng là phân tích làm trơn thuật toán simplex của Spielman và Teng. Kết quả của họ cho thấy, dưới mô hình nhiễu Gaussian và các giả định cụ thể về bài toán quy hoạch tuyến tính, thời gian kỳ vọng có thể được chặn bởi một đa thức theo kích thước và tham số nhiễu. Không nên diễn giải kết quả đó thành tuyên bố rằng mọi biến thể simplex hoặc mọi phân phối nhiễu đều chạy đa thức.

## 7. Quy trình thực hiện phân tích làm trơn

1. **Chọn thuật toán và chi phí:** xác định đại lượng T_A cần đo, chẳng hạn số phép so sánh, số bước pivot hoặc thời gian chạy.
2. **Xác định không gian đầu vào:** nêu miền I_n, số chiều và các điều kiện hợp lệ.
3. **Chọn đầu vào gốc:** cho phép x là đầu vào bất kỳ trong I_n; đây là phần đối thủ kiểm soát.
4. **Định nghĩa perturbation:** mô tả eta, phân phối, độc lập hoặc tương quan giữa tọa độ và tham số sigma.
5. **Xử lý tính hợp lệ:** chứng minh x + eta vẫn là đầu vào hợp lệ hoặc định nghĩa phép chiếu/điều kiện hóa được dùng.
6. **Nhận diện vùng xấu:** xác định các điều kiện làm thuật toán chạy chậm, như khoảng cách nhỏ, định thức gần 0 hoặc số lần hòa lớn.
7. **Chặn xác suất:** dùng mật độ, chống tập trung, đuôi Gaussian hoặc union bound để chặn xác suất vùng xấu đồng đều theo x.
8. **Chặn thời gian có điều kiện:** kiểm soát thời gian trong vùng xấu; nếu thời gian không bị chặn đơn giản, cần phân tích đuôi hoặc kỳ vọng có điều kiện.
9. **Lấy supremum:** bảo đảm cận không phụ thuộc vào lựa chọn đầu vào gốc.
10. **Phát biểu kết quả:** ghi rõ hàm T_sm(n, sigma), mô hình nhiễu và miền sigma mà cận đúng.

Điểm khó nhất thường không phải tính kỳ vọng cuối cùng mà là chứng minh xác suất vùng xấu đủ nhỏ đồng đều với mọi tâm x.

## 8. Các lưu ý khi diễn giải kết quả

### 8.1. Nhiễu của mô hình không nhất thiết là ngẫu nhiên của thuật toán

Một thuật toán tất định vẫn có thể có thời gian làm trơn tốt: tính ngẫu nhiên nằm trong mô hình đầu vào sau perturbation. Ngược lại, thuật toán ngẫu nhiên có thể cần phân tích đồng thời hai nguồn ngẫu nhiên: nhiễu dữ liệu và lựa chọn nội bộ của thuật toán.

Nếu hệ thống thực tế chủ động thêm nhiễu trước khi chạy, chi phí tạo nhiễu, kiểm tra hợp lệ và chuyển đổi kết quả phải được tính vào thời gian triển khai. Trong mô hình phân tích làm trơn thuần túy, perturbation thường dùng để mô hình hóa bất định của dữ liệu chứ không mặc nhiên là một bước của thuật toán.

### 8.2. Miền đầu vào và tính hợp lệ

Phép cộng x + eta có thể tạo ra đầu vào không hợp lệ. Ví dụ, nhiễu tọa độ có thể làm vi phạm ràng buộc, nhiễu trọng số có thể làm một xác suất âm, hoặc nhiễu Gaussian có thể biến một dữ liệu nguyên thành số thực.

Khi đó cần định nghĩa rõ một trong các mô hình: chỉ nhiễu những tọa độ tự do; điều kiện hóa phân phối trên miền hợp lệ; chiếu đầu vào trở lại miền; hoặc dùng một phân phối nhiễu rời rạc phù hợp. Mỗi lựa chọn tạo ra một bài toán làm trơn khác nhau và có thể thay đổi cận xác suất.

### 8.3. Kỳ vọng không phải bảo đảm xác suất cao

Một cận tốt cho E[T_A(x + eta)] không tự động nói rằng thời gian chạy gần kỳ vọng với xác suất cao. Để có bảo đảm xác suất, cần thêm phân tích đuôi, chẳng hạn Markov nếu thời gian không âm, hoặc các cận tập trung phù hợp với cấu trúc nhiễu.

Nếu mục tiêu là chứng minh xác suất thuật toán vượt ngưỡng rất nhỏ, hãy phát biểu trực tiếp:

~~~text
sup_x P(T_A(x + eta) >= t) <= delta
~~~

Đây là một kết luận mạnh hơn hoặc khác với chỉ chặn supremum của kỳ vọng; không được thay thế hai phát biểu cho nhau.

### 8.4. Thang đo và cách chọn sigma

Mức nhiễu phải có ý nghĩa theo đơn vị của dữ liệu. Có thể chuẩn hóa tọa độ, dùng ma trận hiệp phương sai hoặc chọn nhiễu tương đối. Cần công bố rõ lựa chọn này để người khác tái lập và so sánh kết quả.

## 9. Những lỗi thường gặp

- **Nhầm phân tích làm trơn với phân tích trung bình.** Phân tích trung bình lấy kỳ vọng theo phân phối đầu vào; phân tích làm trơn lấy supremum theo tâm x rồi mới kỳ vọng theo nhiễu.
- **Quên supremum theo đầu vào gốc.** Chỉ tính kỳ vọng cho một tâm thuận lợi không chứng minh được cận làm trơn.
- **Không định nghĩa phân phối nhiễu.** Chỉ nói thêm nhiễu sigma mà không nêu Gaussian, đều, độc lập hay tương quan là chưa đủ.
- **Không nói sigma đo đại lượng gì.** Độ lệch chuẩn, phương sai, bán kính và nghịch đảo cường độ là các quy ước khác nhau.
- **Cho rằng thời gian làm trơn luôn giảm khi sigma tăng.** Tính đơn điệu cần được chứng minh cho thuật toán và họ phân phối cụ thể.
- **Bỏ qua số chiều.** Trong không gian nhiều chiều, mật độ cực đại và thể tích vùng xấu có thể phụ thuộc mạnh vào d.
- **Bỏ qua tính hợp lệ sau nhiễu.** Phải bảo đảm đầu vào perturbation vẫn thuộc miền mà thuật toán được định nghĩa.
- **Chỉ chặn xác suất vùng xấu mà không chặn thời gian trong vùng đó.** Nếu thời gian có thể rất lớn, cần kiểm soát đuôi hoặc kỳ vọng có điều kiện.
- **Đồng nhất kỳ vọng với xác suất cao.** Cận kỳ vọng không tự động là cận đuôi.
- **Quên chi phí tạo nhiễu trong triển khai thực tế.** Nếu hệ thống thực sự thêm nhiễu, chi phí đó có thể phải được tính.
- **Khẳng định mọi thuật toán thực tế đều có thời gian làm trơn đa thức.** Kết quả luôn phụ thuộc thuật toán, mô hình đầu vào và phân phối nhiễu cụ thể.

## 10. Câu hỏi tự kiểm tra

1. Vì sao phân tích làm trơn vẫn xét trường hợp xấu nhất theo đầu vào gốc?
2. Công thức T_sm(n, sigma) khác thời gian trung bình theo phân phối đầu vào ở điểm nào?
3. Trong mô hình x + sigma Z, sigma biểu diễn điều gì?
4. Vì sao phải công bố phân phối và tương quan của nhiễu?
5. Trong ví dụ vùng suy biến, xác suất rơi vào vùng chậm phụ thuộc tau và sigma như thế nào?
6. Vì sao phải chặn xác suất vùng xấu đồng đều theo tâm x?
7. Khi nào có thể dùng chặn mật độ để ước lượng xác suất vùng xấu?
8. Vì sao cận mật độ Gaussian có thể yếu khi số chiều tăng?
9. Tính tuyến tính của kỳ vọng và union bound có cần các sự kiện xấu độc lập không?
10. Vì sao cận kỳ vọng không bảo đảm thời gian gần kỳ vọng với xác suất cao?
11. Nếu perturbation tạo đầu vào không hợp lệ, cần sửa mô hình như thế nào?
12. Một cận đa thức theo n và 1/sigma có ý nghĩa gì khi sigma rất nhỏ?

Phân tích làm trơn đánh giá độ nhạy của thuật toán trước nhiễu dữ liệu bằng cách kết hợp đầu vào gốc xấu nhất với kỳ vọng theo một perturbation được mô tả rõ. Mức nhiễu sigma là tham số của kết quả: phải nêu phân phối, thang đo, miền hợp lệ và cách cận phụ thuộc vào sigma. Khi các điều kiện này được kiểm soát, phân tích làm trơn giúp giải thích vì sao một thuật toán có thể có trường hợp xấu nhất rất lớn nhưng vẫn hoạt động tốt trên dữ liệu chịu nhiễu nhỏ theo mô hình đã chọn.
