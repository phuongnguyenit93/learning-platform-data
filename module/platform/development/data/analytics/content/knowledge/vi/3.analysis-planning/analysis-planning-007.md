# Dự kiến phân tích theo phân khúc và kiểm soát so sánh nhiều lần

> **Chương:** Kế hoạch phân tích  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đề xuất khuyến nghị có căn cứ.

## 1. Vì sao phân khúc và so sánh nhiều lần phải được lập kế hoạch trước?

Một kết quả trung bình có thể che giấu khác biệt đáng kể giữa nhóm khách hàng, vùng địa lý, thiết bị hoặc thời điểm. Tuy nhiên, nếu thử đủ nhiều nhóm và chỉ báo cáo nhóm có kết quả đẹp nhất, nhóm phân tích dễ kết luận sai rằng đã tìm thấy tác động thực sự.

Ví dụ, một chiến dịch có thể làm tỷ lệ thuê lại tăng 3 điểm phần trăm trên toàn bộ khách hàng. Nhóm kinh doanh muốn biết có nên triển khai riêng cho khách từ kênh tự nhiên (organic) hay kênh trả phí (paid). Đó là câu hỏi có ích, nhưng cần phân biệt:

- **Hiệu quả chung:** chiến dịch tác động thế nào trên toàn bộ đối tượng đủ điều kiện?
- **Kết quả trong từng phân khúc:** mức chênh lệch nhóm được can thiệp và đối chứng là bao nhiêu trong từng nhóm?
- **Khác biệt về tác động giữa các phân khúc:** tác động ở organic có thực sự khác tác động ở paid không?
- **Tín hiệu khám phá:** nhóm nào có vẻ đáng nghiên cứu thêm, dù chưa có bằng chứng xác nhận?

Lập kế hoạch trước giúp xác định **phân khúc nào được kiểm tra**, **giả thuyết nào là chính**, **những phép thử nào thuộc cùng một họ so sánh**, và **cách giữ tỷ lệ kết luận dương tính giả trong mức chấp nhận**. Kết quả sau đó có thể dùng để ra quyết định mà không tự thay luật khi đã nhìn thấy dữ liệu.

~~~mermaid
flowchart TD
    Q["Quyết định kinh doanh"] --> P["Định trước KPI và quần thể"]
    P --> S["Chọn ít phân khúc có cơ sở"]
    S --> H["Định nghĩa giả thuyết hiệu ứng và tương tác"]
    H --> M["Lập họ kiểm định và kiểm soát nhiều lần"]
    M --> D["Kiểm tra dữ liệu, cỡ mẫu và độ tin cậy"]
    D --> A["Phân tích theo kế hoạch"]
    A --> R["Báo cáo đầy đủ hiệu ứng, khoảng tin cậy"]
    R --> K["Khuyến nghị và xác nhận ở vòng kế tiếp"]
~~~

## 2. Phân khúc trả lời câu hỏi gì?

**Phân khúc (segmentation)** là chia quần thể thành các nhóm có ý nghĩa kinh doanh dựa trên đặc điểm được định nghĩa rõ. Mục tiêu có thể là mô tả hành vi, phát hiện rủi ro, cải thiện dự báo hoặc xem **tác động can thiệp có khác nhau giữa các nhóm**.

| Mục tiêu | Câu hỏi kinh doanh | Phân tích phù hợp |
| --- | --- | --- |
| Mô tả quy mô | Khách theo từng kênh mang lại bao nhiêu lượt thuê? | Đếm, tỷ lệ và trọng số từng phân khúc |
| So sánh mức nền | Khách organic vốn thuê lại nhiều hơn paid không? | So tỷ lệ chưa can thiệp; chú ý yếu tố nhiễu |
| Dự báo | Dấu hiệu nào dự báo nguy cơ không thuê lại? | Mô hình dự báo và kiểm tra ngoài mẫu |
| Đánh giá tác động | Chiến dịch có hiệu quả khác nhau theo kênh không? | A/B và **kiểm định tương tác**; kiểm soát nhiều phép thử |
| Cá nhân hóa hành động | Nên ưu tiên gửi lời nhắc cho nhóm nào? | Tác động tăng thêm, chi phí, rủi ro và khả năng triển khai |

**Khác nhau về mức nền không có nghĩa khác nhau về tác động.** Một nhóm có tỷ lệ thuê lại tự nhiên thấp vẫn có thể hưởng lợi từ lời nhắc nhiều hơn hoặc ít hơn nhóm khác. Muốn ra quyết định điều chỉnh can thiệp theo phân khúc, phải xét **hiệu quả tăng thêm so với đối chứng trong từng nhóm**, sau đó kiểm tra sự khác biệt giữa những hiệu quả ấy.

### Định nghĩa phân khúc tốt

Một phân khúc sử dụng để đánh giá hiệu quả cần thỏa những yêu cầu sau:

1. **Có lý do trước phân tích:** xuất phát từ giả thuyết sản phẩm, hành vi hay vận hành, không chỉ vì nhóm này cho kết quả tốt trong biểu đồ.
2. **Xác định bằng dữ liệu trước can thiệp:** ví dụ kênh thu hút khi đăng ký, vùng cư trú tại thời điểm phân nhóm; tránh phân nhóm theo hành vi xảy ra sau chiến dịch.
3. **Đo được ổn định:** có danh mục rõ, xử lý giá trị thiếu, biết người dùng thuộc nhóm nào và vào thời điểm nào.
4. **Có khả năng hành động:** đội ngũ thực sự có thể làm chính sách khác nhau theo phân khúc mà không gây rủi ro vượt trội.
5. **Đủ cỡ mẫu:** từng nhóm có đủ quan sát và sự kiện để ước lượng tác động với độ chính xác thích hợp.
6. **Định rõ quan hệ giữa các nhóm:** cùng một biến kênh có thể tạo ra hai nhóm loại trừ nhau; kênh và khu vực là hai chiều chồng lấn, cần tránh diễn giải như các mẫu độc lập.

**Lưu ý dữ liệu hậu can thiệp:** “Người đã mở thông báo” không phải phân khúc nền hợp lệ để so sánh tác động của chính thông báo. Mở thông báo xảy ra sau phân nhóm và có thể chịu ảnh hưởng của chiến dịch hoặc mức quan tâm sẵn có. Lọc chỉ người mở sẽ làm mất tính so sánh do ngẫu nhiên hóa. Nếu muốn phân tích mức độ nhận thông báo, cần thiết kế và ước lượng riêng.

## 3. Ví dụ xuyên suốt: lời nhắc thuê lại trên nền tảng cho thuê

Một nền tảng muốn đánh giá có nên **gửi lời nhắc thuê lại sau khi khách hoàn tất lượt thuê đầu tiên**. Những dữ liệu dưới đây **hoàn toàn giả định**, được dùng nhất quán trong bài học.

- **Đối tượng:** người dùng vừa hoàn tất lần thuê đầu và đáp ứng tiêu chí nhận thử nghiệm.
- **Đơn vị phân nhóm:** một người dùng; chia ngẫu nhiên 50/50 thành A (đối chứng, không nhận lời nhắc của thử nghiệm) và B (được phân để gửi lời nhắc).
- **Chỉ số chính:** Repeat30, bằng tỷ lệ người đủ điều kiện có ít nhất một giao dịch thuê tiếp theo hoàn tất trong 30 ngày.
- **Cửa sổ theo dõi:** mọi người trong bảng đã đủ 30 ngày quan sát; đơn hủy không tính; một người thuê nhiều lần vẫn chỉ tính một lần.
- **Phân khúc dự kiến trước thử nghiệm:** kênh thu hút ban đầu, gồm organic và paid.
- **Đại lượng nhân quả quan tâm:** chênh lệch tỷ lệ Repeat30 giữa nhóm được phân B và A theo **intention-to-treat (ITT)**.

| Kênh thu hút ban đầu | A: người đủ điều kiện | A: thuê lại | A: Repeat30 | B: người đủ điều kiện | B: thuê lại | B: Repeat30 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Organic | 3.000 | 700 | 23,33% | 3.000 | 780 | 26,00% |
| Paid | 3.000 | 500 | 16,67% | 3.000 | 630 | 21,00% |
| **Tổng** | **6.000** | **1.200** | **20,00%** | **6.000** | **1.410** | **23,50%** |

Bảng chỉ minh họa phép tính sau khi kết thúc một thử nghiệm giả định. **Trong thực tế, kế hoạch phân khúc, giả thuyết và cách kiểm soát nhiều lần phải được chốt trước khi xem các số liệu kết quả này.**

Chênh lệch tỷ lệ trong toàn mẫu:

\[
\widehat\Delta_{\mathrm{all}}
= \frac{1.410}{6.000}-\frac{1.200}{6.000}
=23{,}5\%-20\%=+3{,}5\ \text{điểm phần trăm}.
\]

Chênh lệch theo phân khúc:

\[
\begin{aligned}
\widehat\Delta_{\mathrm{organic}}
&=\frac{780}{3.000}-\frac{700}{3.000}
=+2{,}67\ \text{điểm phần trăm},\\
\widehat\Delta_{\mathrm{paid}}
&=\frac{630}{3.000}-\frac{500}{3.000}
=+4{,}33\ \text{điểm phần trăm}.
\end{aligned}
\]

Tuy paid có chênh lệch ước lượng lớn hơn, **chưa thể kết luận hiệu quả ở paid thực sự cao hơn organic**. Phải xem sự khác biệt giữa hai hiệu ứng ước lượng có vượt quá biến động lấy mẫu và các sai số thiết kế hay không.

## 4. Đăng ký trước câu hỏi, phân khúc và quy tắc phân tích

Kế hoạch phân tích có thể được lưu thành tài liệu có phiên bản, timestamp và người duyệt **trước thời điểm mở kết quả theo nhánh**. Việc này thường được gọi là *pre-specification* hoặc *pre-registration*. Không nhất thiết dùng hệ thống nghiên cứu học thuật; điều quan trọng là bản ghi khó bị sửa âm thầm sau khi thấy kết quả.

### Những mục cần chốt

| Mục | Ví dụ quy tắc phải ghi |
| --- | --- |
| Quyết định | Mở rộng chiến dịch cho toàn bộ nhóm, chỉ một kênh, thử tiếp hay dừng |
| Đối tượng | Người hoàn tất lần thuê đầu; user_id duy nhất; thuộc cohort được định nghĩa trước |
| Nhóm thí nghiệm | A đối chứng và B được phân để gửi; phân nhóm cấp user_id |
| KPI chính | Repeat30 tính trên tất cả người được phân nhóm đủ điều kiện (ITT) |
| Phân khúc xác nhận | Kênh thu hút **trước** phân nhóm: organic, paid; quy tắc xử lý kênh không xác định |
| Giả thuyết chính | Hiệu ứng của B so với A trên toàn bộ quần thể |
| Giả thuyết phân khúc | **Hiệu ứng B−A ở paid khác hiệu ứng B−A ở organic** |
| Phân tích khám phá | Các phân khúc khác nếu có, gắn nhãn rõ là khám phá |
| Mức sai lầm chấp nhận | Ví dụ FWER 5% cho họ khẳng định; FDR 5% cho họ khám phá |
| Phương pháp | Kiểm định tương tác, ước lượng khoảng tin cậy, Holm/BH khi tương ứng |
| Cỡ mẫu và thời gian | Baseline dự kiến, hiệu ứng tối thiểu đáng quan tâm, power, độ trễ 30 ngày |
| Chất lượng dữ liệu | Kiểm tra phân nhóm, bản ghi trùng, dữ liệu muộn và sự kiện không hợp lệ |
| Chỉ số bảo vệ | Khiếu nại, bỏ nhận thông báo, hủy thuê, lợi nhuận sau chi phí |
| Quy tắc ra quyết định | Ngưỡng lợi ích ròng, mức rủi ro, trường hợp thiếu bằng chứng |

Định nghĩa **nhóm không xác định** phải được chốt từ đầu. Không nên xóa người có kênh không xác định sau khi thấy họ làm kết quả kém hấp dẫn. Có thể giữ họ trong phân tích tổng và định trước cách xử lý trong phân tích kênh; nếu quá nhiều giá trị thiếu, cần báo giới hạn ngoại suy.

### Phân loại mức độ cam kết

- **Chính (primary/confirmatory):** một hoặc một số giả thuyết dùng để đưa ra khẳng định đã được xác nhận theo thiết kế. Mức alpha và phương pháp kiểm soát nhiều lần phải xác định trước.
- **Phụ, có kế hoạch (secondary):** cung cấp góc nhìn bổ sung; nếu sẽ dùng để khẳng định, vẫn cần đưa vào chiến lược kiểm soát sai lầm phù hợp.
- **Khám phá (exploratory):** phát hiện cơ hội nghiên cứu tiếp. Có thể xếp hạng phân khúc và kiểm soát FDR, nhưng không được đổi nhãn thành giả thuyết đã định trước.

Không được quyết định “đây là phân khúc chính” *sau khi* nhìn thấy phân khúc nào có giá trị p thấp nhất.

## 5. Giả thuyết đúng: khác biệt trong hiệu ứng, không phải “nhóm này có ý nghĩa”

Đặt \(Y\) là chỉ báo thuê lại trong 30 ngày, \(T\) là nhánh được phân (0=A; 1=B), và \(S\) là phân khúc kênh thu hút trước can thiệp. Với dữ liệu ngẫu nhiên hóa, ta có thể định nghĩa hiệu ứng trong mỗi phân khúc:

\[
\Delta_s = E[Y(1)-Y(0)\mid S=s].
\]

**Giả thuyết về khác biệt tác động** (effect heterogeneity) giữa paid và organic là:

\[
H_0:\Delta_{\mathrm{paid}}-\Delta_{\mathrm{organic}}=0,
\qquad
H_1:\Delta_{\mathrm{paid}}-\Delta_{\mathrm{organic}}\ne 0.
\]

Số liệu giả định cho:

\[
\widehat\Delta_{\mathrm{paid}}
-\widehat\Delta_{\mathrm{organic}}
=4{,}33-2{,}67
\approx +1{,}67\ \text{điểm phần trăm}.
\]

Đây là **chênh lệch giữa hai chênh lệch**. Với các mẫu độc lập đúng như bảng và ước lượng tỷ lệ thông thường, độ lệch chuẩn xấp xỉ của chênh lệch này khoảng **1,50 điểm phần trăm**, tạo khoảng tin cậy 95% xấp xỉ **−1,27 đến +4,61 điểm phần trăm**. Khoảng này bao gồm 0, nên dữ liệu minh họa **chưa đủ để xác nhận tác động khác nhau giữa hai kênh** ở mức 5% theo phép xấp xỉ này.

Để thấy vì sao, đặt \(\hat p_{s,t}=x_{s,t}/n_{s,t}\). Dưới giả định các nhóm người dùng độc lập, sai số chuẩn cho hiệu ứng trong kênh \(s\) có thể xấp xỉ bằng:

\[
SE(\widehat\Delta_s)
=\sqrt{
\frac{\hat p_{s,1}(1-\hat p_{s,1})}{n_{s,1}}
+
\frac{\hat p_{s,0}(1-\hat p_{s,0})}{n_{s,0}}
}.
\]

Với hai phân khúc loại trừ nhau và mẫu độc lập, sai số chuẩn của chênh lệch hiệu ứng là căn bậc hai của **tổng hai phương sai**. Nếu người dùng xuất hiện nhiều lần, nhóm chồng lấn hoặc đơn vị phân nhóm là cửa hàng/cụm, phải dùng phương sai và mô hình phù hợp với sự phụ thuộc; không áp công thức đơn giản một cách máy móc.

### Vì sao không được so hai giá trị p riêng rẽ?

Câu “paid có p nhỏ hơn 0,05, còn organic có p lớn hơn 0,05, nên paid hiệu quả hơn organic” là **sai về logic kiểm định**. Hai kết luận “một nhóm khác 0” và “nhóm kia chưa đủ bằng chứng khác 0” **không kiểm định** giả thuyết hiệu ứng của hai nhóm khác nhau.

Cách đúng là kiểm định trực tiếp **tương tác giữa nhánh can thiệp và phân khúc**, hoặc một phép kiểm định tương đương cho chênh lệch \(\Delta_{\mathrm{paid}}-\Delta_{\mathrm{organic}}\).

Với hai phân khúc, trên thang **chênh lệch xác suất** có thể dùng mô hình tuyến tính cho kết quả nhị phân với sai số chuẩn robust:

\[
E[Y\mid T,S]
=\beta_0+\beta_1T+\beta_2S+\beta_3(T\times S),
\]

với \(S=1\) cho paid, \(S=0\) cho organic. Khi mô hình và phương sai phù hợp, \(\beta_3\) đo khác biệt tác động trên **thang điểm xác suất**. Nếu dùng logistic regression, hệ số tương tác nằm trên **thang log-odds**, không đồng nghĩa trực tiếp với chênh lệch điểm phần trăm; cần chuyển sang xác suất dự đoán nếu muốn báo cáo tác động theo tỷ lệ.

### Với hơn hai phân khúc

Nếu phân khúc có \(k>2\) mức, có thể bắt đầu bằng **kiểm định tương tác chung** xem tất cả hiệu ứng phân khúc có bằng nhau hay không. Nếu mục tiêu là khẳng định những cặp cụ thể khác nhau, phải định nghĩa trước các cặp và điều chỉnh cho các phép so sánh đó. Một kiểm định chung có ý nghĩa **không có nghĩa mọi cặp đều khác nhau**.

## 6. Vì sao so sánh nhiều lần tăng nguy cơ dương tính giả?

Giả sử kiểm tra 20 giả thuyết không có tác động thật, mỗi phép thử dùng ngưỡng \(\alpha=0{,}05\) và các phép thử độc lập. Xác suất có ít nhất một kết quả dương tính giả là:

\[
P(\text{ít nhất một dương tính giả})
=1-(1-0{,}05)^{20}
\approx 64{,}2\%.
\]

Công thức trên **chỉ đúng khi các kiểm định độc lập** và các giả thuyết không đều đúng. Trong thực tế, phân khúc chồng lấn làm các kiểm định tương quan; xác suất cụ thể sẽ khác. Tuy vậy, ví dụ cho thấy vì sao càng tìm nhiều “nhóm thắng” thì càng có khả năng xuất hiện tín hiệu tình cờ.

**Các nguồn tạo nhiều phép so sánh thường gặp:**

- Cùng một KPI nhưng xem hiệu ứng trong 10 phân khúc rồi chọn vài nhóm có p nhỏ.
- So nhiều cặp giữa các mức kênh/địa bàn/thiết bị.
- Thử nhiều KPI, nhiều định nghĩa cửa sổ 7/14/30 ngày hoặc nhiều cách lọc.
- Xem kết quả hằng ngày rồi dừng ngay khi đạt p dưới 0,05.
- Thử nhiều mô hình và chỉ báo cáo mô hình cho tín hiệu mạnh nhất.

Những lựa chọn này tạo ra nhiều cơ hội tuyên bố “thành công”. Việc chỉ giữ các phép thử đẹp nhất trong báo cáo không làm nguy cơ sai lầm biến mất.

### Gia đình kiểm định (family) là gì?

Một **họ kiểm định** là tập giả thuyết liên quan đến cùng một mục đích kết luận hoặc quyết định mà kế hoạch cần kiểm soát sai lầm chung. Ví dụ:

- Một giả thuyết chính về hiệu ứng trung bình trên toàn bộ người dùng.
- Một họ **xác nhận** gồm ba kiểm định tương tác phân khúc dùng để quyết định có cá nhân hóa chính sách hay không.
- Một họ **khám phá** gồm các phân khúc bổ sung chỉ dùng để đề xuất vòng nghiên cứu tiếp theo.

Không nên chia tùy tiện một nhóm 20 phép thử thành 20 “họ độc lập” chỉ để mỗi phép được dùng alpha 0,05. Ranh giới họ phải đi từ **mục tiêu khẳng định và cấu trúc kế hoạch**, rồi được đăng ký trước.

## 7. Hai tiêu chí kiểm soát sai lầm: FWER và FDR

### FWER — Family-Wise Error Rate

FWER là xác suất **có ít nhất một kết luận bác bỏ H0 sai** trong một họ kiểm định. Phù hợp khi kết luận dương tính giả có chi phí lớn hoặc khi từng phát hiện sẽ được dùng để khẳng định và thay đổi chính sách.

**Bonferroni:** Với \(m\) giả thuyết thuộc cùng một họ, kiểm định từng giả thuyết ở mức:

\[
\alpha_{\mathrm{each}} = \frac{\alpha}{m}.
\]

Nếu \(\alpha=0{,}05\) và có 5 phép thử, mỗi phép cần \(p\le 0{,}01\) (quy ước biên cần nhất quán). Bonferroni kiểm soát FWER mà không cần giả thiết các phép thử độc lập, nhưng có thể bảo thủ.

**Holm (Holm–Bonferroni):** Sắp xếp các giá trị p tăng dần \(p_{(1)}\le\dots\le p_{(m)}\). Lần lượt so:

\[
p_{(i)} \le \frac{\alpha}{m-i+1}.
\]

Bắt đầu từ p nhỏ nhất; **gặp phép thử không đạt thì dừng bác bỏ các giả thuyết còn lại**. Holm cũng kiểm soát FWER với giá trị p hợp lệ dưới sự phụ thuộc bất kỳ và thường có công suất không kém Bonferroni.

### FDR — False Discovery Rate

FDR là kỳ vọng của **tỷ lệ phát hiện sai trong số các giả thuyết bị bác bỏ**, quy ước tỷ lệ bằng 0 khi không có phát hiện nào:

\[
\operatorname{FDR}
=E\!\left[\frac{V}{\max(R,1)}\right],
\]

trong đó \(V\) là số bác bỏ sai và \(R\) là tổng số bác bỏ.

FDR phù hợp khi mục tiêu là **sàng lọc nhiều tín hiệu để thử tiếp**, chấp nhận rằng một phần các tín hiệu được chọn có thể là sai. FDR 5% **không** có nghĩa từng phát hiện có xác suất đúng 95%, cũng không hứa rằng đúng 5% của một báo cáo cụ thể là sai.

**Benjamini–Hochberg (BH):** Với ngưỡng FDR mục tiêu \(q\), sắp xếp p tăng dần, tìm **chỉ số lớn nhất** \(k\) thỏa:

\[
p_{(k)}\le \frac{k}{m}q.
\]

Sau đó bác bỏ các giả thuyết ứng với \(p_{(1)},\dots,p_{(k)}\). BH có bảo đảm kiểm soát FDR trong những điều kiện phụ thuộc thích hợp, đặc biệt với kiểm định độc lập hoặc một số dạng phụ thuộc dương; **không mặc nhiên bảo đảm trong mọi cấu trúc phụ thuộc**. Với kiểm định phụ thuộc tùy ý, cần phương pháp hoặc mô hình phù hợp hơn (ví dụ điều chỉnh Benjamini–Yekutieli) và nêu rõ giả định.

| Tiêu chí | FWER (ví dụ Holm) | FDR (ví dụ BH) |
| --- | --- | --- |
| Mục tiêu | Hạn chế khả năng có bất kỳ dương tính giả nào trong họ | Kiểm soát tỷ lệ dương tính giả kỳ vọng trong các phát hiện |
| Mức bảo vệ | Chặt khi từng kết luận cần dùng để quyết định | Linh hoạt hơn để sàng lọc số lượng lớn |
| Trường hợp phù hợp | Các phân khúc sẽ được công bố là có tác động khác biệt | Khám phá nhiều nhóm để đề xuất giả thuyết vòng sau |
| Điều cần trình bày | Phương pháp, alpha cho họ, p điều chỉnh | Phương pháp, q cho họ, giả định phụ thuộc, p điều chỉnh |
| Điều không được suy ra | “Không đạt” không chứng minh không có tác động | Một phát hiện riêng lẻ không có xác suất sai bằng q |

## 8. Ví dụ tính điều chỉnh nhiều phép thử

Giả sử nhóm phân tích đã định nghĩa một **họ riêng gồm năm giả thuyết phân khúc** cần sàng lọc, và thu được các giá trị p hai phía dưới đây. Đây là **bài toán minh họa độc lập với bảng A/B ở mục 3**, không phải các giá trị p tính từ số liệu Repeat30 trước đó.

| Giả thuyết (sắp tăng theo p) | Giá trị p chưa điều chỉnh | Ngưỡng Holm theo thứ tự | Ngưỡng BH với q = 0,05 |
| --- | ---: | ---: | ---: |
| H1 | 0,004 | 0,0100 | 0,010 |
| H2 | 0,018 | 0,0125 | 0,020 |
| H3 | 0,031 | 0,0167 | 0,030 |
| H4 | 0,044 | 0,0250 | 0,040 |
| H5 | 0,200 | 0,0500 | 0,050 |

Nếu cứ so từng p với 0,05 mà không điều chỉnh, ta sẽ gọi **bốn** tín hiệu là có ý nghĩa.

**Theo Holm**, H1 đạt (0,004 ≤ 0,010), nhưng H2 không đạt (0,018 > 0,0125), nên dừng: **chỉ H1** được bác bỏ trong họ ở FWER 5%.

**Theo BH**, chỉ số lớn nhất thỏa ngưỡng là \(k=2\): \(p_{(2)}=0{,}018\le0{,}020\), còn các chỉ số lớn hơn không đạt. Vì vậy **H1 và H2** được chọn ở mục tiêu FDR 5%, dưới các giả định áp dụng BH.

Sự khác nhau phản ánh **mục đích bảo vệ khác nhau**, không có nghĩa một phương pháp luôn “đúng” còn phương pháp kia luôn “sai”. Nếu kết quả sẽ kích hoạt thay đổi chính sách tốn kém, cần chọn mức kiểm soát sai lầm tương xứng từ trước. Nếu chỉ chọn nhóm để chạy thí nghiệm xác nhận tiếp, FDR có thể hợp lý hơn.

### Python: tính p điều chỉnh có thể tái lập

Ví dụ dùng Python và thư viện statsmodels. Đoạn mã chỉ minh họa cách xử lý **một họ kiểm định đã xác định**; không thay thế việc chọn phân khúc đúng và kiểm tra giả định.

~~~python
import pandas as pd
from statsmodels.stats.multitest import multipletests

# Năm giả thuyết thuộc cùng một họ đã xác định trong kế hoạch.
p_values = pd.Series(
    {"H1": 0.004, "H2": 0.018, "H3": 0.031, "H4": 0.044, "H5": 0.200}
)

reject_holm, p_holm, _, _ = multipletests(
    p_values.to_numpy(), alpha=0.05, method="holm"
)
reject_bh, p_bh, _, _ = multipletests(
    p_values.to_numpy(), alpha=0.05, method="fdr_bh"
)

report = pd.DataFrame(
    {
        "p_raw": p_values,
        "p_holm_adjusted": p_holm,
        "reject_holm": reject_holm,
        "p_bh_adjusted": p_bh,
        "reject_bh": reject_bh,
    },
    index=p_values.index,
)
print(report.sort_values("p_raw"))

assert report["reject_holm"].sum() == 1
assert report["reject_bh"].sum() == 2
~~~

**Báo cáo nên lưu cả giá trị p thô, p điều chỉnh, tên phương pháp, alpha/q và tổng số giả thuyết của họ.** Chỉ ghi “significant” dễ khiến người đọc không biết đã kiểm tra bao nhiêu phương án.

## 9. Lập kế hoạch công suất kiểm định cho hiệu ứng phân khúc

Phân khúc càng nhỏ, khoảng tin cậy của tác động riêng càng rộng. Mẫu đủ để phát hiện **hiệu ứng chung** chưa chắc đủ để phát hiện **sự khác biệt giữa các hiệu ứng**.

Trong ví dụ, 12.000 người được chia thành 6.000 mỗi nhánh; khi tiếp tục chia theo kênh, mỗi ô chỉ còn 3.000 người. Sai số chuẩn của phép so sánh chênh lệch hiệu ứng sẽ lớn hơn sai số của một phép so sánh chung đơn giản.

Cần phân biệt hai mục tiêu tính cỡ mẫu:

1. **Power cho hiệu ứng chung:** có đủ khả năng phát hiện chênh lệch B−A ở toàn quần thể không?
2. **Power cho tương tác:** có đủ khả năng phát hiện \(\Delta_{\mathrm{paid}}-\Delta_{\mathrm{organic}}\) ở mức khác biệt đáng hành động không?

Nếu mục tiêu chính là cá nhân hóa theo phân khúc, tính cỡ mẫu cho tương tác cần đi vào thiết kế ngay từ đầu. Để lập cỡ mẫu hợp lý, cần xác định:

- Tỷ lệ nền dự kiến của từng phân khúc và mức tác động tối thiểu **đáng thay đổi quyết định**.
- Tỷ trọng và dự kiến số người thuộc từng phân khúc; điều kiện người dùng được phân ngẫu nhiên.
- Mức alpha sau kế hoạch kiểm soát nhiều phép thử, power mục tiêu và kỳ quan sát KPI.
- Có phải ngẫu nhiên theo cụm/cửa hàng hay có phụ thuộc giữa các quan sát không?
- Nguy cơ thiếu dữ liệu, giao dịch ghi muộn, tỷ lệ người dùng không thực sự nhận lời nhắc.
- Khả năng tăng mẫu, kéo dài thử nghiệm hoặc chỉ coi phân khúc là khám phá.

**Không dùng “phân khúc A có ý nghĩa, phân khúc B không” làm thay thế cho thiết kế công suất tương tác.** Khi độ chính xác chưa đủ, báo cáo “chưa đủ bằng chứng về khác biệt hiệu ứng” và khoảng tin cậy; tránh suy từ việc không bác bỏ H0 ra “hai nhóm có hiệu ứng giống nhau”.

## 10. Các lựa chọn khác trong kế hoạch phân tích

### Phân tích xác nhận theo thứ tự (gatekeeping)

Nếu có một giả thuyết hiệu ứng chung và một giả thuyết tương tác đã chọn trước, nhóm phân tích có thể dùng **kiểm định theo thứ tự cố định**: chỉ kiểm định tương tác ở mức 0,05 nếu hiệu ứng chung đạt mức 0,05. Một thủ tục thứ tự cố định được định trước và dùng giá trị p hợp lệ có thể kiểm soát FWER của chuỗi kiểm định, nhưng có nhược điểm: nếu hiệu ứng trung bình gần 0 vì các nhóm hưởng lợi trái chiều, cửa xác nhận tương tác có thể bị khóa. Vì vậy thứ tự phải phản ánh quyết định kinh doanh và giả thuyết, không chọn sau khi thấy p.

Nếu có nhiều kiểm định tương tác đều cần kết luận xác nhận, có thể dùng Holm trong một họ đã định nghĩa. Kế hoạch cần ghi cách xử lý đồng thời với giả thuyết chính, thay vì để mỗi báo cáo viên chọn một cách khác nhau.

### Phân khúc nhiều mức và phân khúc giao nhau

Với 4 vùng địa lý, có thể có \(4\times3/2=6\) cặp vùng; cộng thêm thiết bị, kênh và nhóm giá thì số phép so sánh tăng rất nhanh. Nên ưu tiên:

- Một **kiểm định tương tác chung** cho biến phân khúc nhiều mức trước khi xem từng cặp, nếu phù hợp với mục tiêu xác nhận.
- Một số **so sánh có kế hoạch** dựa trên giả thuyết thực sự có ý nghĩa vận hành.
- **Nhóm gộp được định nghĩa trước** khi các nhóm hiếm khiến kết quả quá nhiễu.
- Biến liên tục như giá trị thuê dự kiến nên được xem xét với tương tác trên thang liên tục, thay vì tùy tiện chia thành nhiều ngưỡng chỉ để tìm nơi có p nhỏ.

Người dùng có thể đồng thời là organic, ở một tỉnh và dùng Android. Những phân tích kênh, vùng, thiết bị dùng chung người dùng nên **không tự coi các kiểm định độc lập**; cần cân nhắc cấu trúc phụ thuộc khi chọn phương pháp điều chỉnh và ước lượng sai số.

### Phân khúc được tìm bằng thuật toán

Clustering, cây quyết định hoặc mô hình uplift có thể tạo phân khúc tiềm năng. Nhưng nếu vừa **tìm nhóm trên dữ liệu kết quả** vừa **kiểm định nhóm ấy trên chính dữ liệu đó** mà không điều chỉnh chọn lọc, kết quả sẽ lạc quan quá mức.

Một cách thực tế là dùng dữ liệu khám phá để đề xuất nhóm, rồi **khóa định nghĩa nhóm và kiểm tra trên mẫu giữ lại hoặc trên thí nghiệm mới**. Tách dữ liệu phải làm ở đơn vị phù hợp (ví dụ user_id), bảo đảm dữ liệu kiểm định chưa tác động đến lựa chọn phân khúc. Kết quả dự báo hay clustering không tự xác nhận tác động nhân quả.

### Phân tích lặp theo thời gian

Kiểm tra kết quả A/B mỗi ngày rồi dừng khi thấy p dưới 0,05 tạo thêm các cơ hội kết luận sai. Nếu cần xem giữa kỳ, dùng thiết kế tuần tự có kế hoạch: alpha-spending, group-sequential hoặc phương pháp always-valid thích hợp. **Điều chỉnh theo phân khúc không tự xử lý việc nhìn dữ liệu lặp lại theo thời gian**; hai nguồn sai lầm cần cùng được kiểm soát trong kế hoạch.

## 11. Quy trình kiểm tra dữ liệu trước khi phân tích phân khúc

Một kế hoạch thống kê đúng vẫn có thể cho kết quả sai vì dữ liệu không đúng đơn vị hoặc do phân nhóm bị lỗi.

| Kiểm tra | Cách thực hiện | Nếu không đạt |
| --- | --- | --- |
| Khóa đơn vị | Một dòng trên mỗi user_id được phân nhóm; loại trùng sự kiện có căn cứ | Dừng tổng hợp, sửa grain và join |
| Thời điểm phân khúc | Kênh phải được ghi trước assigned_at | Không dùng phân khúc xác định sau can thiệp |
| Độ trưởng thành cohort | Mỗi người có đủ 30 ngày và thời gian đồng bộ | Chỉ phân tích cohort đã chín |
| Phân bổ A/B | Kiểm tra số người và phân phối thuộc tính nền theo nhánh | Điều tra lỗi phân nhóm, SRM và tracking |
| KPI đúng định nghĩa | Chỉ có lượt thuê tiếp theo hoàn tất; không đếm giao dịch đầu | Sửa logic tính kết quả |
| Nhóm thiếu/hiếm | Báo tỷ lệ thiếu kênh, cỡ mẫu mỗi ô | Không xóa nhóm im lặng; theo quy tắc định trước |
| Tính chồng lấn | Biết các họ dùng cùng hay khác người dùng | Chọn điều chỉnh và phương sai phù hợp |
| Sai lệch mất dấu | Tỷ lệ không có dữ liệu theo nhánh/phân khúc | Kiểm tra nguy cơ thiên lệch và giới hạn suy luận |

**Sample ratio mismatch (SRM)** là việc số lượng phân nhóm A/B lệch bất thường so với tỷ lệ thiết kế mà không giải thích được bằng dao động ngẫu nhiên; đây là dấu hiệu cần điều tra, không phải chứng minh chắc chắn thử nghiệm sai. Kiểm tra SRM đặc biệt hữu ích trước khi kết luận tác động trong các phân khúc có kích thước nhỏ.

Khi làm việc với nhiều nhóm người dùng, cũng cần kiểm tra nguyên tắc quyền truy cập và không công bố số liệu có thể làm lộ danh tính từ ô quá nhỏ. Những nhóm hiếm nên được gộp hoặc ẩn trong báo cáo nếu cần theo chính sách dữ liệu, nhưng quy tắc phân tích vẫn phải được lưu để đảm bảo minh bạch.

## 12. Mẫu bảng báo cáo hiệu ứng phân khúc

Báo cáo nên đặt hiệu ứng và độ bất định ở vị trí chính, kèm quy tắc kiểm định và ý nghĩa ra quyết định.

| Phạm vi | A: Repeat30 | B: Repeat30 | B−A (điểm phần trăm) | Diễn giải đúng |
| --- | ---: | ---: | ---: | --- |
| Toàn mẫu | 20,00% | 23,50% | +3,50 | Ước lượng hiệu ứng chung nếu ngẫu nhiên hóa hợp lệ |
| Organic | 23,33% | 26,00% | +2,67 | Ước lượng hiệu ứng trong organic, còn bất định |
| Paid | 16,67% | 21,00% | +4,33 | Ước lượng hiệu ứng trong paid, còn bất định |
| Paid trừ organic | — | — | +1,67 | Chênh lệch giữa hai hiệu ứng; phải kiểm định tương tác |

Đây là **bảng mô tả ước lượng điểm** từ dữ liệu giả định. Một báo cáo hoàn chỉnh phải bổ sung:

1. **Khoảng tin cậy** cho hiệu ứng chung, từng phân khúc và chênh lệch tương tác trên thang phù hợp.
2. **Cỡ mẫu, số sự kiện và trạng thái chất lượng dữ liệu** của từng ô.
3. **Giá trị p hoặc thước đo bất định**, phương pháp phân tích, số phép thử trong họ, cách điều chỉnh và alpha/q.
4. **Trạng thái giả thuyết:** đăng ký trước, phụ có kế hoạch hay phát hiện khám phá.
5. **Giá trị kinh tế:** lợi nhuận đóng góp tăng thêm sau chi phí, quy mô người dùng hưởng lợi, rủi ro và chỉ số bảo vệ.
6. **Khả năng triển khai:** chi phí cá nhân hóa, độ ổn định phân khúc, độ trễ và nguy cơ nhóm bị phân loại sai.

Ngay cả khi kiểm định tương tác cho thấy sự khác biệt, vẫn cần cân nhắc lợi ích tăng thêm. **Nhóm có hiệu ứng lớn nhất theo điểm phần trăm** chưa chắc là nhóm tạo **lợi nhuận ròng cao nhất** hoặc đáng ưu tiên nhất.

### Cách viết khuyến nghị trong ví dụ

> Thử nghiệm giả định cho thấy Repeat30 của B cao hơn A 3,5 điểm phần trăm trong toàn mẫu. Hiệu ứng điểm ước lượng ở paid (+4,33 điểm phần trăm) lớn hơn organic (+2,67 điểm phần trăm), nhưng khoảng tin cậy của chênh lệch hiệu ứng bao gồm 0. Vì vậy, chưa nên tuyên bố paid hưởng lợi nhiều hơn organic. Có thể đánh giá triển khai chung dựa trên lợi ích ròng và chỉ số bảo vệ; nếu cá nhân hóa theo kênh mang ý nghĩa kinh doanh lớn, cần thiết kế thử nghiệm đủ công suất để kiểm định tương tác.

Khuyến nghị này tách **bằng chứng về hiệu ứng chung** khỏi **bằng chứng về sự khác biệt giữa phân khúc**, đồng thời xác định dữ liệu nào còn thiếu cho quyết định tùy biến.

## 13. Bài tập tự luyện

### Đề bài

Một nhóm phân tích muốn kiểm tra hiệu quả của tính năng gợi ý thuê lại. Họ dự kiến phân ngẫu nhiên người dùng vào nhóm có hoặc không có tính năng và đã xác định một KPI chính Repeat30. Nhóm sản phẩm đề nghị xem thêm 5 phân khúc do giả thuyết hành vi khác nhau.

Giả sử sau phân tích khám phá, năm kiểm định cùng một họ trả về các giá trị p đã sắp thứ tự: **0,004; 0,018; 0,031; 0,044; 0,200**. Dùng ngưỡng 5%.

1. Vì sao cần ghi rõ **năm phân khúc và giả thuyết tương tác** trước khi mở kết quả?
2. Nếu dùng **Bonferroni** để kiểm soát FWER 5%, ngưỡng mỗi phép thử là bao nhiêu, có bao nhiêu giả thuyết được bác bỏ?
3. Nếu dùng **Holm**, phép thử nào được bác bỏ?
4. Nếu dùng **BH** để kiểm soát FDR 5% trong điều kiện áp dụng, có bao nhiêu tín hiệu được chọn?
5. Nếu giá trị p cho tác động trong paid nhỏ hơn 0,05 còn organic lớn hơn 0,05, có thể khẳng định hai kênh có tác động khác nhau không?
6. Nếu nhóm sản phẩm chỉ muốn chọn tín hiệu để chạy thí nghiệm tiếp, kết quả nên được trình bày là **khẳng định đã xác nhận** hay **giả thuyết khám phá**?

### Gợi ý tự đối chiếu

1. Đăng ký trước ngăn việc chỉ giữ nhóm đẹp và giúp xác định **họ kiểm định**, mức sai lầm chấp nhận, cỡ mẫu và cách diễn giải.
2. Bonferroni đặt \(\alpha/m=0{,}05/5=0{,}01\); **một** giả thuyết với p = 0,004 được bác bỏ.
3. Holm: 0,004 ≤ 0,010; tiếp theo 0,018 > 0,0125 nên dừng; **một** giả thuyết được bác bỏ.
4. BH: chỉ số lớn nhất thỏa \(p_{(k)} \le 0{,}05 k/5\) là \(k=2\); **hai** tín hiệu được chọn.
5. **Không.** Phải kiểm định trực tiếp sự khác biệt giữa hai hiệu ứng, tức **tương tác** hoặc phép kiểm định tương đương.
6. Nếu dùng kết quả để **đề xuất thử nghiệm tiếp**, báo cáo rõ là khám phá và xác nhận trên dữ liệu hoặc thí nghiệm mới. FDR không biến một phát hiện tìm được sau khi xem dữ liệu thành kết luận xác nhận.

## 14. Checklist lập kế hoạch phân khúc có thể tái sử dụng

~~~text
BỐI CẢNH
[ ] Quyết định kinh doanh và người ra quyết định được ghi rõ.
[ ] KPI chính, mẫu số, cửa sổ theo dõi và guardrails được chốt.

PHÂN KHÚC
[ ] Có lý do kinh doanh cho từng phân khúc.
[ ] Định nghĩa nhóm dựa trên thông tin trước can thiệp.
[ ] Xác định nhóm không rõ/thiếu và cách xử lý.
[ ] Biết nhóm loại trừ hay chồng lấn; có đủ cỡ mẫu mỗi ô.

GIẢ THUYẾT
[ ] Phân biệt hiệu ứng chung và hiệu ứng từng phân khúc.
[ ] Định trước kiểm định tương tác cho câu hỏi khác biệt tác động.
[ ] Tách giả thuyết xác nhận, thứ cấp và khám phá.

KIỂM SOÁT SAI LẦM
[ ] Xác định họ giả thuyết theo mục đích quyết định.
[ ] Chọn FWER/Holm/Bonferroni hoặc FDR/BH với giả định rõ.
[ ] Ghi mức alpha hoặc q, quy tắc dừng/xem giữa kỳ.
[ ] Cỡ mẫu và power phục vụ chính giả thuyết quan tâm.

DỮ LIỆU VÀ BÁO CÁO
[ ] Kiểm tra phân nhóm, trùng user_id, theo dõi đủ cửa sổ.
[ ] Báo cáo hiệu ứng, khoảng tin cậy, p thô và p điều chỉnh.
[ ] Ghi tên, số phép thử và trạng thái đăng ký trước/khám phá.
[ ] Cân nhắc lợi ích ròng, chi phí, guardrails và kế hoạch xác nhận.
~~~

**Ghi nhớ:** Phân tích theo phân khúc có giá trị nhất khi giúp chọn hành động khác nhau dựa trên **bằng chứng về sự khác biệt tác động**. Chọn phân khúc trước, kiểm định tương tác đúng giả thuyết, xác định họ so sánh và kiểm soát FWER/FDR phù hợp trước khi nhìn kết quả. Khi bằng chứng chưa đủ, hãy báo cáo độ bất định và dành kết luận mạnh cho vòng kiểm chứng tiếp theo.
