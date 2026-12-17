# Welch t-test khi không giả định phương sai bằng nhau

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phát biểu đúng **giả thuyết không** và **giả thuyết đối** khi so sánh **trung bình quần thể của hai nhóm độc lập**.
2. Giải thích vì sao **Welch t-test** không yêu cầu giả định phương sai của hai quần thể bằng nhau; phân biệt nó với **Student t-test hai mẫu dùng phương sai gộp** và với **paired t-test**.
3. Tính chênh lệch trung bình, sai số chuẩn Welch, thống kê \(t\), **bậc tự do Welch–Satterthwaite**, p-value hai phía và khoảng tin cậy cho chênh lệch.
4. Sử dụng **Python/SciPy** hoặc **R** để chạy kiểm định, kiểm tra quy tắc chia nhóm, dữ liệu thiếu, ngoại lệ và đơn vị quan sát.
5. Diễn giải p-value, khoảng tin cậy, kích thước hiệu ứng và ý nghĩa kinh doanh; không nhầm **không bác bỏ \(H_0\)** với **chứng minh hai nhóm bằng nhau**.
6. Nhận diện những tình huống cần phương pháp khác: cặp trước–sau, nhiều lượt của cùng người, nhóm nhỏ lệch mạnh, biến tỷ lệ, nhiều phép kiểm định hoặc dữ liệu phân cụm.

Trong module **DATA_ANALYTICS**, nhà phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng **Python hoặc R** để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Trong chương **Kiểm định giả thuyết cơ bản**, Welch t-test giúp kiểm tra chênh lệch **mean** giữa hai nhóm độc lập mà không cần ép hai nhóm có cùng phương sai. Dù tính đúng t và p-value, ta vẫn phải xem thiết kế lấy mẫu, chất lượng dữ liệu và ý nghĩa nghiệp vụ trước khi ra quyết định.

**Trọng tâm:** Welch t-test so sánh trung bình **của hai quần thể**, chứ không kiểm tra xem hai bảng dữ liệu có cùng phân phối, cùng phương sai hay cùng median. Một kết quả có ý nghĩa thống kê cũng **không tự chứng minh nguyên nhân** tạo ra chênh lệch.

## 1. Câu hỏi kinh doanh và đối tượng cần kiểm định

Giả sử nhóm vận hành muốn trả lời:

> “Mean thời gian xử lý một yêu cầu hỗ trợ trên kênh web có khác mean trên kênh app không?”

Ta cần xác định trước:

| Thành phần | Quy ước minh họa |
| --- | --- |
| **Đơn vị quan sát (grain)** | Một ticket hỗ trợ đã hoàn tất; mỗi ticket được tính một lần. |
| **Biến định lượng** | processing_minutes: thời gian xử lý tính bằng phút. |
| **Biến phân nhóm** | channel: web hoặc app, mỗi ticket thuộc đúng một kênh. |
| **Tham số quần thể** | \(\mu_{\mathrm{web}}\) và \(\mu_{\mathrm{app}}\), là mean của các quần thể ticket tương ứng. |
| **Estimand** | \(\Delta=\mu_{\mathrm{web}}-\mu_{\mathrm{app}}\), đơn vị **phút**. |
| **Câu hỏi thống kê** | Có bằng chứng rằng \(\Delta\ne 0\) hay chưa? |
| **Mức ý nghĩa** | \(\alpha=0{,}05\), chọn trước khi xem kết quả. |
| **Thiết kế** | Hai nhóm ticket được giả định độc lập để minh họa công thức. |

**Dấu của \(\Delta\):** nếu \(\Delta>0\), mean thời gian xử lý web **lớn hơn** app; nếu \(\Delta<0\), web **nhỏ hơn** app. Với chỉ số **thời gian**, số lớn hơn thường đồng nghĩa thời gian chờ **lâu hơn**, không phải “hiệu quả tốt hơn”.

### 1.1. Câu hỏi về mean khác câu hỏi về median hoặc SLA

Welch t-test trả lời câu hỏi về **chênh lệch mean**. Nếu doanh nghiệp muốn biết:

- **Median thời gian xử lý** có khác nhau không: cần ước lượng/kiểm định nhắm tới median hoặc phân vị, không lấy kết luận Welch làm kết luận trực tiếp về median.
- **Tỷ lệ ticket hoàn tất trong 15 phút** có khác nhau không: đây là chỉ số **tỷ lệ nhị phân**, nên cân nhắc phương pháp dành cho tỷ lệ, mô hình logistic hoặc thiết kế phù hợp.
- **Phân vị 95% thời gian xử lý** có cải thiện không: cần phân tích **đuôi phân phối**, không phải chỉ kiểm tra mean.
- **Cùng một khách được đo trước và sau một thay đổi**: có **ghép cặp** và phải giữ mối liên hệ trong cặp.

Chọn Welch vì **câu hỏi là mean của hai nhóm độc lập**, không chỉ vì trên dữ liệu có hai cột số.

## 2. Dữ liệu thực hành: web và app có phương sai rất khác nhau

Đây là **dữ liệu giả định để học**, không phải số liệu của bất kỳ dịch vụ thật nào. Mỗi dòng là một ticket, không có ticket trùng, và các giá trị là phút dương. Hai nhóm được trình bày riêng:

| Ticket web | Phút | Ticket app | Phút |
| --- | ---: | --- | ---: |
| W01 | 15 | A01 | 5 |
| W02 | 16 | A02 | 6 |
| W03 | 16 | A03 | 7 |
| W04 | 17 | A04 | 8 |
| W05 | 17 | A05 | 9 |
| W06 | 18 | A06 | 10 |
| W07 | 18 | A07 | 11 |
| W08 | 19 | A08 | 12 |
| — | — | A09 | 13 |
| — | — | A10 | 23 |

Sắp xếp dữ liệu theo nhóm:

- **Web, \(n_w=8\):** 15, 16, 16, 17, 17, 18, 18, 19.
- **App, \(n_a=10\):** 5, 6, 7, 8, 9, 10, 11, 12, 13, 23.

### 2.1. Số nền cần đối soát

| Thống kê | Web | App |
| --- | ---: | ---: |
| Số ticket \(n\) | **8** | **10** |
| Tổng phút | **136** | **104** |
| Mean mẫu | **17,0 phút** | **10,4 phút** |
| Median mẫu | **17,0 phút** | **9,5 phút** |
| Phương sai mẫu \(s^2\), mẫu số \(n-1\) | **12/7 ≈ 1,7143 phút²** | **236,4/9 ≈ 26,2667 phút²** |
| Độ lệch chuẩn mẫu \(s\) | **≈ 1,3093 phút** | **≈ 5,1251 phút** |

Các tổng được tính trực tiếp:

\[
\bar{x}_{w}=\frac{136}{8}=17,\qquad
\bar{x}_{a}=\frac{104}{10}=10{,}4.
\]

\[
\widehat{\Delta}=\bar{x}_{w}-\bar{x}_{a}
=17-10{,}4=\boxed{6{,}6\ \text{phút}}.
\]

Web có mean cao hơn app **6,6 phút trong mẫu**, nhưng chênh lệch mẫu tự nó chưa nói rõ **độ bất định của ước lượng mean quần thể**.

### 2.2. Vì sao dữ liệu này minh họa Welch?

Các giá trị web tập trung từ 15 đến 19 phút, trong khi app trải từ 5 đến 23 phút. Phương sai app lớn hơn web:

\[
\frac{s_a^2}{s_w^2}
=\frac{26{,}2667}{1{,}7143}
\approx15{,}32.
\]

**Tỷ số phương sai mẫu ≈ 15,32** chỉ là dấu hiệu hai nhóm có độ phân tán quan sát khác nhau; nó **không chứng minh chắc chắn phương sai quần thể khác nhau** với cỡ mẫu nhỏ. Welch được chọn từ đầu vì chúng ta **không muốn giả định bằng nhau**, không phải vì phải qua một vòng kiểm định phương sai rồi mới được phép dùng Welch.

Giá trị app **23 phút** cũng là một quan sát tương đối cao. Trong thực hành cần xác minh đó là ticket hợp lệ hay lỗi đo, không tự loại vì “trông khác biệt”.

## 3. Phát biểu giả thuyết H0 và H1

Đối với câu hỏi **“có khác nhau hay không?”**, dùng kiểm định **hai phía**:

\[
\boxed{H_0:\mu_{\mathrm{web}}-\mu_{\mathrm{app}}=0}
\]

\[
\boxed{H_1:\mu_{\mathrm{web}}-\mu_{\mathrm{app}}\ne0}.
\]

Trong đó:

- \(H_0\) (*null hypothesis*) mô tả **không có chênh lệch mean quần thể**.
- \(H_1\) (*alternative hypothesis*) cho phép chênh lệch **theo cả hai hướng**.
- \(\mu_w\), \(\mu_a\) là **tham số quần thể**, không phải mean mẫu 17 và 10,4.
- \(\alpha=0{,}05\) là ngưỡng quy tắc ra quyết định thống kê được **ấn định trước**.

### 3.1. Một phía chỉ khi hướng nghiên cứu đã được xác định trước

Nếu giả thuyết nghiệp vụ là **“web chậm hơn app”**, có thể đặt:

\[
H_0:\mu_w-\mu_a\le 0,
\qquad
H_1:\mu_w-\mu_a>0.
\]

Hoặc nếu muốn thử “web nhanh hơn app”:

\[
H_0:\mu_w-\mu_a\ge0,\qquad
H_1:\mu_w-\mu_a<0.
\]

**Không chuyển từ hai phía sang một phía sau khi thấy dữ liệu** chỉ để giảm p-value. Hướng, mức ý nghĩa và kế hoạch phân tích phải được xác định trước khi xem kết quả hoặc được báo rõ là khám phá hậu nghiệm.

### 3.2. Cách hiểu mức ý nghĩa

Nếu dùng một quy trình kiểm định hợp lệ với mức \(\alpha=5\%\), khi \(H_0\) thực sự đúng, xác suất quy trình **bác bỏ nhầm** \(H_0\) qua những lần lấy mẫu lặp lại được kiểm soát ở mức danh nghĩa khoảng 5% theo giả định mô hình.

**Sai lầm loại I:** bác bỏ \(H_0\) dù \(H_0\) đúng.

**Sai lầm loại II:** không bác bỏ \(H_0\) khi có chênh lệch thực sự cần phát hiện. Xác suất phát hiện chênh lệch ở một kịch bản cụ thể là **power = 1 − \(\beta\)**.

Alpha **không** phải “5% xác suất \(H_0\) đúng”, và một p-value **không** cho biết xác suất trực tiếp của \(H_0\).

## 4. Công thức Welch t-test

Welch t-test so sánh mean hai nhóm **độc lập** khi **không ép phương sai quần thể bằng nhau**. Với mean mẫu \(\bar{x}_1,\bar{x}_2\), phương sai mẫu \(s_1^2,s_2^2\) và cỡ mẫu \(n_1,n_2\):

### 4.1. Sai số chuẩn của chênh lệch

Gọi:

\[
v_1=\frac{s_1^2}{n_1},\qquad
v_2=\frac{s_2^2}{n_2}.
\]

Sai số chuẩn ước lượng cho chênh lệch mean là:

\[
\boxed{
SE_{\mathrm{Welch}}=
\sqrt{\frac{s_1^2}{n_1}+\frac{s_2^2}{n_2}}
=\sqrt{v_1+v_2}.
}
\]

**Vì sao cộng hai phương sai?** Khi hai mean mẫu độc lập, phương sai của hiệu bằng tổng phương sai của từng mean. Không có hạng hiệp phương sai giữa hai nhóm như trong dữ liệu **ghép cặp**.

### 4.2. Thống kê kiểm định

Với giả thuyết không chênh lệch bằng 0:

\[
\boxed{
t_{\mathrm{Welch}}=
\frac{(\bar{x}_1-\bar{x}_2)-0}
{\sqrt{s_1^2/n_1+s_2^2/n_2}}.
}
\]

Nếu \(t\) dương trong định nghĩa **web − app**, chênh lệch quan sát cùng chiều với web mean lớn hơn app. Với kiểm định hai phía, độ lớn \(|t|\) mới quyết định mức cực đoan của thống kê.

### 4.3. Bậc tự do Welch–Satterthwaite

Khác Student t-test phương sai gộp có bậc tự do \(n_1+n_2-2\), Welch dùng xấp xỉ:

\[
\boxed{
\nu =
\frac{
\left(s_1^2/n_1+s_2^2/n_2\right)^2
}{
\dfrac{(s_1^2/n_1)^2}{n_1-1}
+
\dfrac{(s_2^2/n_2)^2}{n_2-1}
}.
}
\]

**Bậc tự do \(\nu\) thường không phải số nguyên.** Đây là kết quả bình thường của xấp xỉ Welch–Satterthwaite, không phải lỗi tính toán.

Với mẫu độc lập từ hai phân phối chuẩn có thể khác phương sai, Welch t-test dùng **xấp xỉ phân phối t với bậc tự do \(\nu\)**; không nên hiểu mọi tình huống có phương sai khác nhau đều cho phân phối t **chính xác** bất kể cỡ mẫu, hình dạng hay sự phụ thuộc.

### 4.4. P-value và khoảng tin cậy

Với kiểm định hai phía:

\[
\boxed{
p=2P(T_{\nu}\ge|t_{\mathrm{quan\ sát}}|)
}
\]

trong đó \(T_{\nu}\) có phân phối t Student với \(\nu\) bậc tự do theo xấp xỉ Welch.

Khoảng tin cậy hai phía mức \(100(1-\alpha)\%\) cho \(\Delta=\mu_1-\mu_2\):

\[
\boxed{
CI_{\Delta}=
\left[
\widehat{\Delta}-t_{1-\alpha/2,\nu}SE,\quad
\widehat{\Delta}+t_{1-\alpha/2,\nu}SE
\right].
}
\]

Với CI 95%, dùng \(t_{0{,}975,\nu}\), không tự thay bằng 1,96 khi cỡ mẫu nhỏ: **phân phối t** có đuôi dày hơn chuẩn, nhất là khi \(\nu\) thấp.

**Quan hệ với kiểm định:** Khi dùng cùng Welch t-test **hai phía** và CI Welch 95% theo cùng mô hình, khoảng **không chứa 0** tương ứng với bác bỏ \(H_0:\Delta=0\) ở mức 5%. Đây không phải phép kiểm định **tương đương** giữa hai nhóm.

## 5. Tính tay từng bước trên dữ liệu web và app

### 5.1. Tính phương sai mẫu đúng mẫu số n − 1

Với web, mean 17 phút, các độ lệch:

\[
-2,-1,-1,0,0,1,1,2.
\]

Tổng bình phương độ lệch:

\[
(-2)^2+(-1)^2+(-1)^2+0+0+1^2+1^2+2^2=12.
\]

Phương sai mẫu:

\[
s_w^2=\frac{12}{8-1}=\frac{12}{7}\approx1{,}714286.
\]

Với app, mean 10,4 phút; tổng bình phương giá trị là:

\[
\sum_{i=1}^{10}x_{a,i}^2=1318.
\]

Suy ra tổng bình phương độ lệch:

\[
1318-10(10{,}4)^2=236{,}4.
\]

Phương sai mẫu app:

\[
s_a^2=\frac{236{,}4}{10-1}
=\frac{236{,}4}{9}\approx26{,}266667.
\]

**Lưu ý:** Đây là **sample variance** với mẫu số \(n-1\). NumPy mặc định trong **np.var** dùng mẫu số \(n\), nên cần **ddof=1** khi tự tái hiện công thức Welch.

### 5.2. Sai số chuẩn

\[
v_w=\frac{1{,}714286}{8}\approx0{,}214286.
\]

\[
v_a=\frac{26{,}266667}{10}\approx2{,}626667.
\]

\[
SE=\sqrt{0{,}214286+2{,}626667}
\approx\sqrt{2{,}840952}
\approx1{,}6855\ \text{phút}.
\]

### 5.3. Giá trị t

\[
t=\frac{17-10{,}4}{1{,}6855}
\approx\boxed{3{,}92}.
\]

### 5.4. Bậc tự do

\[
\nu\approx
\frac{(0{,}214286+2{,}626667)^2}
{(0{,}214286)^2/7+(2{,}626667)^2/9}
\approx\boxed{10{,}44}.
\]

Như vậy p-value hai phía được tính từ \(|t|\approx3{,}92\) trên phân phối \(t_{\nu\approx10,44}\). Kết quả **nhỏ hơn 0,01**; mã ở mục 7 in giá trị đầy đủ từ thư viện.

Khoảng tin cậy Welch 95% được dựng bằng **6,6 ± hệ số tới hạn \(t_{0,975;\nu}\) × 1,6855** phút. Vì khoảng tương ứng **không chứa 0**, dữ liệu ví dụ cho thấy bằng chứng thống kê về chênh lệch mean ở mức 5%, **nếu giả định áp dụng được**.

### 5.5. Diễn giải nghiệp vụ, không chỉ nhìn dấu sao

Điều có thể nói:

> “Trong bộ **18 ticket giả định** gồm 8 web và 10 app, mean thời gian xử lý web là **17,0 phút**, app là **10,4 phút**; chênh lệch **web − app = 6,6 phút**. Welch t-test hai phía, không giả định phương sai bằng nhau, cho p-value nhỏ hơn 0,01 và CI 95% của chênh lệch không chứa 0, theo giả định các ticket trong hai nhóm độc lập và phù hợp với xấp xỉ kiểm định.”

Điều **chưa** thể nói:

- “Kênh app **gây ra** việc xử lý nhanh hơn”, vì kênh có thể khác độ khó ticket, đội xử lý và loại khách.
- “Tất cả ticket app nhanh hơn ticket web”: app vẫn có ticket **23 phút**, chậm hơn nhiều ticket web.
- “Phương sai quần thể thật sự bằng tỷ số 15,32”: đó là tỷ số **mẫu**.
- “P-value nhỏ hơn 0,01 nghĩa là \(H_0\) có xác suất dưới 1%”: diễn giải này không đúng.
- “Đã chứng minh lợi ích kinh doanh”: còn phải xem tính đại diện, chi phí, SLA và độ ổn định theo thời gian.

## 6. Điều kiện và giả định quan trọng

Welch **giảm một giả định** so với Student pooled t-test — không cần phương sai hai quần thể bằng nhau — nhưng **không có nghĩa là không cần giả định nào**.

### 6.1. Hai nhóm phải độc lập theo đơn vị đo

Một thiết kế phù hợp có thể là hai tập ticket không chồng lắp, với cách lấy mẫu tạo các quan sát độc lập gần đúng trong mỗi nhóm. Nếu một ticket xuất hiện hai lần, hoặc nhiều ticket cùng một khách/nhân viên có phụ thuộc mạnh, việc coi toàn bộ dòng là độc lập có thể làm sai sai số chuẩn.

**Ví dụ sai grain:** bảng mỗi dòng là **một sự kiện cập nhật trạng thái** của ticket. Ticket W03 có 10 lần cập nhật sẽ được tính 10 lần nếu lấy trực tiếp mean hoặc t-test ở cấp sự kiện. Phải tổng hợp về **một dòng/ticket** nếu estimand là thời gian một ticket.

**Ví dụ phụ thuộc:** cùng một nhân viên xử lý nhiều ticket, nên có thể có tương quan trong nhóm nhân viên. Khi đó cân nhắc phân tích có **sai số chuẩn theo cụm**, mô hình đa cấp hoặc thiết kế phù hợp; đổi Student thành Welch **không tự xử lý phụ thuộc cụm**.

### 6.2. Biến số phải định lượng và cùng đơn vị

Thời gian xử lý đo bằng **phút** ở cả hai nhóm. Không so sánh web tính **phút** với app tính **giây** mà không chuẩn hóa.

Không dùng Welch trực tiếp cho **mã nhãn kênh**, **mức Likert đơn lẻ không giả định khoảng bằng nhau**, hoặc “tỷ lệ chuyển đổi” từ một bảng đã tổng hợp **một dòng mỗi ngày** mà không xét đúng đơn vị và mẫu số.

### 6.3. Xấp xỉ phân phối và hình dạng dữ liệu

Welch kiểm định mean dựa trên xấp xỉ **phân phối t của thống kê chuẩn hóa**. Với dữ liệu độc lập có phân phối gần chuẩn, phương pháp thường hợp lý ngay cả khi phương sai khác nhau. Khi cỡ mẫu lớn, điều kiện **giới hạn trung tâm** có thể giúp xấp xỉ mean tốt hơn nếu phương sai hữu hạn và không bị chi phối quá mức bởi đuôi phân phối.

Trong ví dụ:

- Web chỉ có **8 ticket**; app có **10**.
- App có một giá trị **23 phút** cao hơn hầu hết các giá trị còn lại.
- Mẫu nhỏ nên một quan sát có thể ảnh hưởng mạnh đến mean và độ lệch chuẩn.

Vì vậy bài dùng số liệu để minh họa **công thức**, không khẳng định kiểm định sẽ có độ bao phủ và Type I error hoàn hảo cho một quần thể bất kỳ. Nên xem hình dạng dữ liệu, điểm có ảnh hưởng, sai lệch đo lường và độ nhạy với phương pháp khác trước khi báo cáo thật.

### 6.4. Hai phương sai có thể khác, không nhất thiết biết trước khác bao nhiêu

Không có yêu cầu phải chứng minh phương sai quần thể khác nhau rồi mới dùng Welch. Welch là một lựa chọn phù hợp **ngay cả khi phương sai quần thể tình cờ bằng nhau**, nếu mục tiêu là kiểm tra chênh lệch mean hai nhóm độc lập và các giả định khác thỏa.

**Không nên mặc định quy trình:**

1. Chạy Levene/F-test để kiểm tra phương sai.
2. Nếu p-value phương sai nhỏ thì chuyển sang Welch.
3. Nếu p-value phương sai lớn thì dùng Student.

Quy tắc tiền kiểm định tùy dữ liệu có thể làm tính chất của quy trình kiểm định sau đó khó diễn giải; việc **không bác bỏ** giả thuyết phương sai bằng nhau **không chứng minh phương sai thật sự bằng nhau**. Có thể **chọn Welch từ trước** để tránh phụ thuộc vào quyết định nhị phân theo một kiểm định phụ.

## 7. Thực hành Python với SciPy: chạy và đối soát công thức

Đoạn mã dưới đây **tự tạo bộ dữ liệu giả định 18 ticket**, không đọc tệp ngoài. Cần có **NumPy, pandas và SciPy**. Chạy các khối theo thứ tự trong cùng Python notebook.

### 7.1. Tạo bảng và kiểm tra khóa

~~~python
import numpy as np
import pandas as pd
from scipy import stats

web_times = [15, 16, 16, 17, 17, 18, 18, 19]
app_times = [5, 6, 7, 8, 9, 10, 11, 12, 13, 23]

web_tickets = pd.DataFrame({
    "ticket_id": [f"W{i:02d}" for i in range(1, 9)],
    "channel": "web",
    "processing_minutes": web_times,
})
app_tickets = pd.DataFrame({
    "ticket_id": [f"A{i:02d}" for i in range(1, 11)],
    "channel": "app",
    "processing_minutes": app_times,
})

df = pd.concat([web_tickets, app_tickets], ignore_index=True)
assert len(df) == 18
assert df.columns.is_unique
assert df["ticket_id"].notna().all()
assert df["ticket_id"].is_unique
assert df[["channel", "processing_minutes"]].notna().all().all()
assert set(df["channel"]) == {"web", "app"}
assert pd.api.types.is_numeric_dtype(df["processing_minutes"])
assert df["processing_minutes"].ge(0).all()

web = df.loc[
    df["channel"].eq("web"), "processing_minutes"
].to_numpy(dtype=float)
app = df.loc[
    df["channel"].eq("app"), "processing_minutes"
].to_numpy(dtype=float)

assert len(web) == 8 and len(app) == 10
assert web.sum() == 136
assert app.sum() == 104
print(df.sort_values(["channel", "ticket_id"]))
~~~

**Không gộp tình huống thực tế vô thức:** nếu ticket chưa hoàn tất bị thiếu processing_minutes, cần xác định **cơ chế thiếu hoặc kiểm duyệt thời gian**, chứ không tự điền bằng 0 hoặc loại không giải thích. Nếu nhiều ticket cùng khách/nhân viên, cần có các trường cluster tương ứng để kiểm tra tính độc lập.

### 7.2. Mô tả trước khi kiểm định

~~~python
summary = (
    df.groupby("channel")["processing_minutes"]
      .agg(["count", "mean", "median", "std", "var", "min", "max"])
)
print(summary)

assert np.isclose(web.mean(), 17.0)
assert np.isclose(app.mean(), 10.4)
assert np.isclose(np.var(web, ddof=1), 12 / 7)
assert np.isclose(np.var(app, ddof=1), 236.4 / 9)
assert np.isclose(np.median(web), 17)
assert np.isclose(np.median(app), 9.5)
~~~

Nhìn **n, mean, median, SD, min, max** của hai nhóm trước khi đi tới p-value. Với mẫu nhỏ, việc phát hiện một điểm sai đơn vị hoặc một nhóm bị lọc nhầm có thể quan trọng hơn mọi phép kiểm định sau đó.

### 7.3. Welch t-test trong SciPy

~~~python
# Quan trọng: equal_var=False mới yêu cầu Welch.
# Mặc định equal_var=True ở một số giao diện/phiên bản
# là Student t-test phương sai gộp.
test = stats.ttest_ind(
    web, app,
    equal_var=False,
    alternative="two-sided",
    nan_policy="raise",
)

print("Welch t:", test.statistic)
print("Welch two-sided p:", test.pvalue)

assert test.statistic > 0
assert test.pvalue < 0.01
~~~

**Tham số quan trọng nhất là equal_var=False.** Nếu quên, bạn có thể chạy **pooled Student t-test** thay vì Welch, nhận một sai số chuẩn và bậc tự do khác nhưng không phát hiện lỗi chỉ bằng nhìn dữ liệu đầu ra.

### 7.4. Tự tính bằng công thức để đối soát

~~~python
n_w, n_a = len(web), len(app)
mean_w, mean_a = web.mean(), app.mean()
var_w = web.var(ddof=1)
var_a = app.var(ddof=1)

delta_hat = mean_w - mean_a
v_w = var_w / n_w
v_a = var_a / n_a
se_welch = np.sqrt(v_w + v_a)
t_welch = delta_hat / se_welch
df_welch = (v_w + v_a) ** 2 / (
    v_w ** 2 / (n_w - 1)
    + v_a ** 2 / (n_a - 1)
)

# P-value của thống kê hai phía theo phân phối t.
p_manual = 2 * stats.t.sf(abs(t_welch), df=df_welch)

alpha = 0.05
t_critical = stats.t.ppf(1 - alpha / 2, df=df_welch)
ci_low = delta_hat - t_critical * se_welch
ci_high = delta_hat + t_critical * se_welch

assert np.isclose(delta_hat, 6.6)
assert np.isclose(se_welch, np.sqrt(2.840952380952381))
assert np.isclose(t_welch, test.statistic)
assert np.isclose(p_manual, test.pvalue)
assert 10 < df_welch < 11
assert 0 < ci_low < ci_high

print(f"Difference web - app = {delta_hat:.4f} phút")
print(f"Welch SE = {se_welch:.4f} phút")
print(f"Welch df = {df_welch:.4f}")
print(f"t = {t_welch:.4f}, p = {p_manual:.6f}")
print(f"Welch CI 95% = [{ci_low:.4f}, {ci_high:.4f}] phút")
~~~

Khoảng CI có đơn vị **phút**, cùng đơn vị với chênh lệch mean. Bậc tự do thường **khoảng 10,44**, khác \(8+10-2=16\) của Student pooled t-test.

**Lưu ý tái lập:** kết quả này là **kiểm định t không dùng mô phỏng ngẫu nhiên**; không cần seed. Nếu chuyển sang bootstrap/permutation bằng mô phỏng thì mới cần seed và số vòng B. SciPy có thể cung cấp một phương thức confidence_interval trong các phiên bản nhất định; tính trực tiếp từ công thức giúp minh bạch bậc tự do và định nghĩa khoảng đang dùng.

### 7.5. Hình hóa dữ liệu để phát hiện vấn đề

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots()
ax.boxplot([web, app])
ax.set_xticks([1, 2])
ax.set_xticklabels(["Web", "App"])
ax.set(
    title="Thời gian xử lý ticket theo kênh (giả định)",
    ylabel="Phút",
)
plt.show()
~~~

Việc đặt nhãn sau khi vẽ giúp ví dụ không phụ thuộc tên tham số **labels/tick_labels** thay đổi giữa các phiên bản Matplotlib. Một biểu đồ cũng có thể được dựng bằng scatter/strip plot để nhìn **18 điểm thật**, thay vì chỉ có boxplot.

Đừng dùng biểu đồ như bằng chứng rằng hai nhóm đạt **phân phối chuẩn**. Boxplot giúp thấy chênh lệch mức trung tâm, độ phân tán và điểm lớn; với mẫu ít nên xem cả giá trị gốc. Nếu môi trường không có Matplotlib hoặc khác API, phần kiểm định SciPy ở trên vẫn hoạt động độc lập.

## 8. Thực hành R: Welch là mặc định của t.test hai mẫu

R có hàm **t.test()** trong base R. Với hai vector độc lập, mặc định **var.equal=FALSE** thực hiện **Welch Two Sample t-test**. Nên ghi tham số ra rõ để người đọc không cần nhớ mặc định.

### 8.1. Dữ liệu và kiểm định

~~~r
web <- c(15, 16, 16, 17, 17, 18, 18, 19)
app <- c(5, 6, 7, 8, 9, 10, 11, 12, 13, 23)

stopifnot(
  length(web) == 8L,
  length(app) == 10L,
  sum(web) == 136,
  sum(app) == 104,
  isTRUE(all.equal(mean(web), 17)),
  isTRUE(all.equal(mean(app), 10.4))
)

welch_result <- t.test(
  x = web,
  y = app,
  alternative = "two.sided",
  mu = 0,
  paired = FALSE,
  var.equal = FALSE,
  conf.level = 0.95
)
print(welch_result)
~~~

Đầu ra của R cho biết:

- **Welch Two Sample t-test**.
- Thống kê t và bậc tự do xấp xỉ.
- **p-value hai phía**.
- **95 percent confidence interval** cho \(\mu_w-\mu_a\).
- Mean mẫu mỗi nhóm.

Nếu đổi **x=app, y=web**, t và CI đổi **dấu**, còn p-value hai phía **không đổi**. Hãy đặt quy ước thứ tự nhóm nhất quán trong báo cáo.

### 8.2. Tự tính công thức trong R

~~~r
n_w <- length(web)
n_a <- length(app)
v_w <- var(web) / n_w
v_a <- var(app) / n_a
delta_hat <- mean(web) - mean(app)
se_welch <- sqrt(v_w + v_a)
df_welch <- (v_w + v_a)^2 / (
  v_w^2 / (n_w - 1) + v_a^2 / (n_a - 1)
)
t_manual <- delta_hat / se_welch
p_manual <- 2 * pt(-abs(t_manual), df = df_welch)
critical <- qt(0.975, df = df_welch)
ci_manual <- delta_hat + c(-1, 1) * critical * se_welch

stopifnot(
  isTRUE(all.equal(unname(welch_result$statistic), t_manual)),
  isTRUE(all.equal(unname(welch_result$parameter), df_welch)),
  isTRUE(all.equal(welch_result$p.value, p_manual)),
  isTRUE(all.equal(as.numeric(welch_result$conf.int), ci_manual))
)

print(c(
  delta_minutes = delta_hat,
  se_minutes = se_welch,
  df = df_welch,
  t = t_manual,
  p = p_manual
))
print(ci_manual)
~~~

**Khác Python:** hàm t.test() của base R đã mặc định **Welch** khi không bật var.equal. Ngược lại, trong SciPy cần **chủ động equal_var=False**. Khi cộng tác giữa Python/R, nên ghi rõ phương pháp trong tài liệu thay vì tin vào mặc định.

### 8.3. Dữ liệu dạng bảng trong R

~~~r
tickets <- data.frame(
  ticket_id = c(sprintf("W%02d", 1:8), sprintf("A%02d", 1:10)),
  channel = c(rep("web", 8), rep("app", 10)),
  processing_minutes = c(web, app),
  stringsAsFactors = FALSE
)

stopifnot(nrow(tickets) == 18L)
stopifnot(!anyDuplicated(tickets$ticket_id))
stopifnot(!anyNA(tickets))

# Cố định thứ tự mức nếu dùng công thức.
tickets$channel <- factor(
  tickets$channel, levels = c("web", "app")
)

welch_formula <- t.test(
  processing_minutes ~ channel,
  data = tickets,
  var.equal = FALSE,
  paired = FALSE,
  conf.level = 0.95
)
print(welch_formula)
~~~

Trong cú pháp công thức, **thứ tự levels của factor** quyết định hướng chênh lệch được in. Luôn kiểm tra đầu ra về mean nhóm trước khi diễn giải dấu.

## 9. Welch khác Student pooled t-test ở đâu?

### 9.1. Student t-test dùng phương sai gộp

Khi **giả định phương sai quần thể bằng nhau**, Student pooled two-sample t-test dùng:

\[
s_p^2=
\frac{(n_1-1)s_1^2+(n_2-1)s_2^2}
{n_1+n_2-2}.
\]

\[
SE_{\mathrm{pooled}}=
s_p\sqrt{\frac1{n_1}+\frac1{n_2}},
\qquad
df_{\mathrm{pooled}}=n_1+n_2-2.
\]

Với dữ liệu bài học:

\[
s_p^2=
\frac{7(12/7)+9(236{,}4/9)}{8+10-2}
=\frac{248{,}4}{16}
=15{,}525.
\]

Đây là một con số **gộp** phương sai cả hai nhóm dù chênh lệch mẫu quan sát lớn. Sử dụng nó có thể làm sai đặc tính kiểm định khi giả định bằng phương sai không phù hợp, nhất là **khi cỡ mẫu hai nhóm không bằng nhau**.

### 9.2. Bảng so sánh

| Thuộc tính | Welch two-sample t-test | Student pooled two-sample t-test |
| --- | --- | --- |
| Mục tiêu | Kiểm tra \(\mu_1-\mu_2\). | Cùng mục tiêu. |
| Hai nhóm | Độc lập. | Độc lập. |
| Phương sai quần thể | **Không cần giả định bằng nhau.** | **Giả định bằng nhau.** |
| Sai số chuẩn | \(\sqrt{s_1^2/n_1+s_2^2/n_2}\). | \(s_p\sqrt{1/n_1+1/n_2}\). |
| Bậc tự do | Welch–Satterthwaite, thường không nguyên. | \(n_1+n_2-2\). |
| Khi n khác nhau và phương sai khác nhau | Thường là lựa chọn mặc định hợp lý nếu các giả định khác đáp ứng. | Có thể cho sai lệch Type I error/độ bao phủ. |
| Khi phương sai quần thể thực sự bằng nhau | Vẫn có thể dùng; đôi khi kém hiệu quả hơn một chút. | Dùng được nếu giả định và thiết kế phù hợp. |

**Không có quy tắc “Welch luôn cho p lớn hơn Student”.** Hướng thay đổi SE/p-value phụ thuộc **phương sai, cỡ mẫu, bậc tự do và chênh lệch quan sát**. Với dữ liệu bài này, có thể tự tính cả hai để thấy sự khác biệt nhưng **không lựa phương pháp sau khi nhìn xem p nào nhỏ hơn**.

~~~python
# Chạy chỉ để so sánh thuật toán, không dùng để chọn p đẹp hơn.
pooled = stats.ttest_ind(
    web, app, equal_var=True, alternative="two-sided"
)
print("Student pooled t/p:", pooled.statistic, pooled.pvalue)
print("Welch t/p:", test.statistic, test.pvalue)
~~~

### 9.3. Welch không phải kiểm định phương sai

Welch t-test kiểm tra **mean**. Không được đọc kết quả của Welch như một kiểm định:

\[
H_0:\sigma_1^2=\sigma_2^2.
\]

Nếu câu hỏi thật sự là so sánh **độ biến thiên** giữa hai quần thể, đó là bài toán khác với thống kê, giả định và phép kiểm định riêng. Nếu một nhóm có mean bằng nhóm kia nhưng độ biến thiên khác, Welch có thể không bác bỏ \(H_0\) về mean — không có gì mâu thuẫn.

## 10. Ý nghĩa thống kê, độ lớn hiệu ứng và ý nghĩa kinh doanh

### 10.1. P-value trả lời điều gì?

Trong kiểm định hai phía, **p-value** là xác suất, **nếu \(H_0\) và các giả định của mô hình kiểm định đúng**, quan sát thống kê \(|t|\) **ít nhất cực đoan như giá trị đã thấy**.

P-value:

- **Không phải** xác suất \(H_0\) đúng.
- **Không phải** xác suất chênh lệch sẽ lặp lại ở thử nghiệm sau.
- **Không tự đo** độ lớn tác động kinh doanh.
- **Không quyết định** tính nhân quả.

Với \(\alpha=0,05\), nếu p-value nhỏ hơn 0,05 thì **bác bỏ giả thuyết mean bằng nhau theo kiểm định đã định trước**, không phải “chứng minh \(H_1\) chắc chắn đúng”.

### 10.2. CI cho chênh lệch giúp thấy quy mô và đơn vị

Ước lượng điểm là **6,6 phút**. CI Welch 95% cho một **dải giá trị khả dĩ** của chênh lệch mean quần thể theo mô hình và quy trình ước lượng.

Nếu khoảng chỉ gồm các giá trị dương, dữ liệu hỗ trợ **mean web lớn hơn app**. Nhưng giá trị kinh doanh còn phụ thuộc ngưỡng:

- Nếu một cải thiện **1 phút** đã có ý nghĩa vận hành, dải chênh lệch này có thể đáng quan tâm.
- Nếu cần ít nhất **10 phút** mới đủ bù chi phí chuyển kênh, chưa thể chỉ dựa vào p-value để kết luận đã đạt ngưỡng ấy.
- Khi chi phí có tính không đối xứng hoặc đơn hàng/ticket khó có rủi ro cao hơn, mean có thể không là KPI quyết định duy nhất.

Nên định nghĩa **ngưỡng ý nghĩa thực tiễn** (minimum practically important difference — MPID) trước phân tích, rồi đối chiếu cả **ước lượng điểm và CI**, không chỉ nhìn p.

### 10.3. Kích thước hiệu ứng có đơn vị và chuẩn hóa

**Chênh lệch mean thô** \(\widehat{\Delta}=6,6\) phút là một **effect-size estimate** dễ diễn giải trực tiếp, với điều kiện quần thể và đơn vị phù hợp.

Nếu cần so sánh hiệu ứng giữa các bài toán có đơn vị khác nhau, có thể xem **standardized mean difference**. Tuy nhiên, các cách chuẩn hóa bằng SD gộp, SD nhóm đối chứng hoặc một tham số khác cho **ý nghĩa khác nhau**, nhất là khi phương sai hai nhóm khác mạnh.

**Không tự lấy Cohen's d theo pooled SD rồi đồng nhất với Welch t-test.** Welch không giả định một SD quần thể chung; hãy nêu rõ mẫu số chuẩn hóa nếu dùng hiệu ứng chuẩn hóa. Với quyết định xử lý ticket, chênh lệch **phút** thường hữu ích hơn một con số d không có đơn vị.

### 10.4. Không bác bỏ H0 không có nghĩa hai nhóm tương đương

Nếu một ví dụ khác có p-value **0,18**, kết luận hợp lý là:

> “Dữ liệu chưa cung cấp đủ bằng chứng để bác bỏ giả thuyết mean bằng nhau ở mức 5%.”

Không được kết luận:

> “Hai mean đã được chứng minh bằng nhau” hoặc “không có khác biệt nào”.

Để kết luận **tương đương trong một biên chấp nhận được**, cần định nghĩa trước **biên tương đương** và dùng **equivalence testing** (ví dụ TOST) hoặc cách suy luận tương ứng. Để kết luận “không kém hơn” cần thiết kế **non-inferiority** với ngưỡng riêng.

## 11. Khi nào Welch không phải công cụ phù hợp?

### 11.1. Đo trước–sau trên cùng đơn vị: paired t-test

Nếu một ticket hoặc một nhân viên có hai phép đo **trước và sau** một can thiệp, hai giá trị trong cặp liên quan với nhau. Ước lượng mục tiêu thường là mean của **hiệu từng cặp**:

\[
d_i=x_{i,\mathrm{before}}-x_{i,\mathrm{after}}.
\]

Khi đó áp dụng **paired t-test cho dãy \(d_i\)** dưới điều kiện phù hợp, không dùng Welch độc lập giữa hai cột như thể mọi phép đo không liên quan.

~~~python
# Tình huống ĐỘC LẬP với 18 ticket web/app.
before = np.array([12, 11, 14, 13, 15, 12], dtype=float)
after  = np.array([10, 10, 11, 12, 13, 11], dtype=float)
differences = before - after

paired_result = stats.ttest_rel(
    before, after, alternative="two-sided"
)
assert np.isclose(differences.mean(), (2 + 1 + 3 + 1 + 2 + 1) / 6)
print("Mean before-after:", differences.mean())
print("Paired t-test p:", paired_result.pvalue)
~~~

Không cộng sáu cặp này vào bộ 18 ticket. Trong dữ liệu ghép cặp, cần kiểm tra **đơn vị cặp**, thứ tự đo và độc lập **giữa các cặp**, chứ không ép hai tập before/after có số quan sát i.i.d. độc lập.

### 11.2. Nhiều sự kiện trên một người hoặc một nhóm

Trong A/B testing, đơn vị ngẫu nhiên hóa có thể là **người dùng**, nhưng dữ liệu truy cập có **nhiều phiên trên mỗi người**. Nếu chạy Welch trực tiếp trên **mọi phiên** và coi các phiên là độc lập, sai số chuẩn có thể bị đánh giá thấp do phụ thuộc trong người dùng.

Các phương án theo thiết kế:

- Tổng hợp về **một giá trị trên mỗi người dùng** nếu estimand định nghĩa như vậy.
- Dùng phương pháp **cluster-robust** hoặc mô hình có cấu trúc phụ thuộc tương ứng.
- Khi có randomization theo cửa hàng/đội, phân tích theo **cụm ngẫu nhiên hóa**, không chỉ theo hàng dữ liệu.

**Kiểm định tốt không bù được sai đơn vị ngẫu nhiên hóa.**

### 11.3. Dữ liệu tỷ lệ hoặc đếm

Một tỷ lệ chuyển đổi ở cấp phiên có giá trị 0/1, nhưng KPI cần hiểu số cơ hội, số chuyển đổi, cấu trúc nhóm và thiết kế ngẫu nhiên hóa. Với tỷ lệ, cân nhắc **kiểm định hai tỷ lệ**, hồi quy logistic, phương pháp dựa trên ngẫu nhiên hóa hoặc mô hình phù hợp với phụ thuộc dữ liệu. Welch trên các giá trị nhị phân đôi khi vẫn có thể xem là kiểm định chênh lệch mean nhị phân, nhưng không tự là lựa chọn tốt nhất cho mọi tình huống, nhất là mẫu nhỏ/sự kiện hiếm.

Với số đơn trên mỗi người, biến đếm có thể lệch mạnh và nhiều số 0; cân nhắc kiểm tra phân phối, hồi quy Poisson/negative binomial hoặc phương pháp phù hợp khi giả định Welch t approximation không vững.

### 11.4. Dữ liệu rất lệch, đuôi nặng hoặc ngoại lệ

Welch **không hoàn toàn chống ngoại lệ**. Mean và phương sai mẫu đều nhạy với giá trị cực trị. Nếu app có một ticket 230 thay vì 23 phút vì lỗi đơn vị, kết quả có thể biến đổi rất mạnh.

Quy trình:

1. Kiểm tra đây là **bản ghi hợp lệ**, lỗi ghi nhận hay thuộc một quần thể khác.
2. Xem histogram/boxplot, min–max, median, các phân vị và các điểm có ảnh hưởng.
3. Thực hiện **phân tích độ nhạy minh bạch** với các quy tắc loại trừ **có căn cứ**, không xóa quan sát chỉ để đổi p-value.
4. Nếu mean vẫn là mục tiêu nhưng dữ liệu có đuôi nặng, cân nhắc **bootstrap phù hợp, phương pháp robust mean hoặc trimmed-mean test (Yuen)** tùy điều kiện.
5. Nếu câu hỏi là vị trí/phân phối khác mean, cân nhắc phương pháp nhắm đúng estimand; **Mann–Whitney U** không mặc nhiên là kiểm định “hai median bằng nhau” khi hình dạng phân phối khác nhau.

**Không chuyển sang Mann–Whitney chỉ vì kết quả kiểm tra chuẩn có p nhỏ** rồi diễn giải như một phép kiểm định mean. Hãy chọn thống kê bám sát câu hỏi và đặc điểm dữ liệu.

## 12. Thiết kế A/B và những bẫy thực hành

### 12.1. Ngẫu nhiên hóa và khả năng diễn giải nhân quả

Nếu web/app chỉ là **kênh tự chọn**, hai nhóm có thể khác nhau về nhân viên, cấp khách, độ khó ticket hoặc thời điểm tạo yêu cầu. Welch cho **chênh lệch mean có điều kiện theo tập dữ liệu**, không loại trừ nhiễu.

Nếu tổ chức thực hiện **thử nghiệm ngẫu nhiên hóa** một thay đổi quy trình, cần bảo đảm:

- Phân bổ ngẫu nhiên theo đúng **đơn vị thực nghiệm**.
- Không để người của nhóm A bị trộn xử lý vào B mà không ghi nhận.
- Cửa sổ đo, loại ticket và trạng thái hoàn tất được xác định trước.
- Không chọn/lọc các ticket **dựa trên kết quả sau can thiệp** làm đổi estimand ngoài ý muốn.
- Phân tích thống nhất với **thiết kế ngẫu nhiên hóa**, chứ không chỉ sao chép lệnh Welch.

Trong ngữ cảnh ngẫu nhiên hóa tốt và không có vi phạm quan trọng, chênh lệch mean có thể góp phần ước lượng tác động trung bình theo thiết kế; nhưng đó là sức mạnh của **thiết kế**, không phải tự thân tên kiểm định Welch.

### 12.2. Tự chọn thời điểm dừng gây sai lệch

Nếu mỗi ngày đều chạy t-test, và **dừng ngay khi p < 0,05** mà không có kế hoạch sequential phù hợp, xác suất báo hiệu nhầm qua nhiều lần nhìn dữ liệu có thể vượt mức 5%.

Các lựa chọn hợp lệ có thể là:

- Xác định trước **cỡ mẫu hoặc thời gian kết thúc**.
- Sử dụng thiết kế **group sequential** với ranh giới kiểm định thích hợp.
- Dùng quy trình theo dõi tuần tự kiểm soát lỗi được hoạch định.

Không coi một p-value 0,049 sau nhiều lần xem như kết quả thử nghiệm xác nhận 5% bình thường nếu chưa xét cơ chế dừng.

### 12.3. Kiểm định nhiều KPI hoặc nhiều phân đoạn

Nếu kiểm tra 20 KPI, 10 phân khúc và nhiều chiều thời gian, xác suất xuất hiện ít nhất một p-value nhỏ **ngẫu nhiên** tăng lên. Cần phân biệt:

- **KPI chính:** giả thuyết và \(\alpha\) đã đăng ký trước.
- **Phân tích phụ/khám phá:** kết quả để tạo giả thuyết, chưa xem như bằng chứng xác nhận độc lập.
- **Điều chỉnh kiểm định đa bội:** cân nhắc Holm, Bonferroni, Benjamini–Hochberg hoặc phương pháp phù hợp theo mục tiêu FWER/FDR và cấu trúc thử nghiệm.

Không chỉ chọn những nhóm có p nhỏ đưa vào báo cáo.

### 12.4. Sample ratio mismatch và dữ liệu chưa đầy đủ

Trong A/B, cần kiểm tra **cơ chế phân bổ** và số đối tượng thực tế vào từng nhóm, ví dụ liệu phân bổ 50/50 có lệch bất thường không. Việc hai nhóm có **n bằng nhau không phải điều kiện bắt buộc của Welch**, nhưng sự lệch phân bổ ngoài dự kiến có thể báo lỗi tracking/assignment.

Nếu thời gian xử lý chỉ được biết khi ticket đã hoàn tất, việc loại ticket chưa hoàn tất có thể tạo **survivorship bias**. Không mặc định toàn bộ ticket chưa hoàn tất có thời gian xử lý bằng 0 hoặc cứ loại mà không xem xét; với thời gian đến sự kiện bị kiểm duyệt, có thể cần mô hình **survival analysis**.

## 13. Những nhầm lẫn thường gặp và cách sửa

| Nhận định sai | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| “Welch là t-test kiểm tra phương sai.” | Mục tiêu là **chênh lệch mean**, không phải phương sai. | Viết rõ \(H_0:\mu_1-\mu_2=0\). |
| “Welch không cần bất kỳ giả định nào.” | Vẫn cần thiết kế độc lập, dữ liệu phù hợp và xấp xỉ kiểm định đủ tin cậy. | Xem grain, phân phối, phụ thuộc và chất lượng đo. |
| “Phải dùng F-test/Levene rồi mới được Welch.” | Tiền kiểm định không phải bước bắt buộc, có thể làm quy trình khó kiểm soát. | Chọn Welch từ trước khi không muốn giả định phương sai bằng. |
| “df phải bằng \(n_1+n_2-2\).” | Đó là bậc tự do **Student pooled**, không phải Welch. | Dùng Welch–Satterthwaite, có thể không nguyên. |
| “p = 0,01 nghĩa là 1% khả năng H0 đúng.” | P-value điều kiện trên H0, không là xác suất của H0. | Diễn giải theo sự cực đoan của thống kê dưới giả thuyết không. |
| “p > 0,05 chứng minh hai nhóm không khác.” | Không bác bỏ không phải bằng chứng tương đương. | Xem CI, power, biên equivalence hoặc non-inferiority. |
| “Mean khác biệt 6,6 phút thì mọi ticket khác 6,6 phút.” | Mean là tổng hợp; cá thể phân tán. | Xem phân vị, đồ thị và phân bố từng nhóm. |
| “App có p nhỏ nên app làm mọi ticket nhanh hơn.” | Kiểm định không tự loại nhiễu hay chứng minh nhân quả. | Xem thiết kế thử nghiệm và thành phần ticket. |
| “Đổi sang Welch là đã sửa quan sát trùng.” | Sai grain/khóa làm dữ liệu và SE sai ngay từ đầu. | Đối soát một dòng/ticket, cụm, kỳ và trạng thái. |
| “Cứ có hai nhóm 0/1 là chạy Welch.” | Estimand/tỷ lệ, sự kiện hiếm và đơn vị ngẫu nhiên hóa có thể đòi phương pháp khác. | Xác định KPI, mẫu số và thiết kế trước. |

## 14. Quy trình phân tích Welch t-test có thể tái sử dụng

Để biến câu hỏi kinh doanh thành kiểm định có thể kiểm toán:

1. **Nói rõ quyết định:** ví dụ có nên ưu tiên khảo sát quy trình xử lý ticket web hay không.
2. **Xác định tham số:** chênh lệch **mean quần thể** nào, trên nhóm ticket đủ điều kiện nào và trong kỳ nào.
3. **Chốt grain và độc lập:** một ticket hay một khách/nhân viên; có lặp, cặp hoặc cụm hay không.
4. **Kiểm tra chất lượng dữ liệu:** mã ticket duy nhất, thời lượng cùng đơn vị, trạng thái hoàn tất, null, duplicate, lỗi đo và ngày cắt dữ liệu.
5. **Định nghĩa giả thuyết và alpha trước:** hai phía hoặc một phía có căn cứ, ngưỡng ý nghĩa thực tiễn và KPI chính.
6. **Mô tả hai nhóm:** n, mean, median, SD, min/max, hình dạng, ngoại lệ và mức độ chênh phương sai.
7. **Chọn kiểm định:** Welch nếu so sánh mean hai nhóm **độc lập** và không giả định phương sai bằng nhau; phương pháp khác nếu dữ liệu không thỏa điều kiện.
8. **Tính t, df, p, CI:** có thể dùng SciPy/R, ưu tiên kiểm tra bằng công thức hoặc kết quả thư viện.
9. **Đối chiếu ý nghĩa kinh doanh:** CI theo đơn vị phút, rủi ro, chi phí và ngưỡng cải thiện cần thiết.
10. **Kiểm tra độ nhạy:** tác động của điểm lớn, phương pháp thay thế phù hợp, nguồn thiếu hoặc cụm.
11. **Báo cáo giới hạn:** quan sát hay ngẫu nhiên hóa, thiếu dữ liệu, nhiều lần kiểm định, mức suy luận có thể hỗ trợ.

### 14.1. Mẫu báo cáo ngắn gọn nhưng đủ căn cứ

> **Câu hỏi:** So sánh mean thời gian xử lý ticket web và app.
>
> **Dữ liệu:** 8 ticket web và 10 ticket app hợp lệ, giả định độc lập, đo theo phút.
>
> **Ước lượng:** Mean web = 17,0; mean app = 10,4; chênh lệch web − app = 6,6 phút.
>
> **Kiểm định:** Welch two-sample t-test hai phía, \(\alpha=0,05\), không giả định phương sai bằng nhau; \(t\approx3,92\), \(df\approx10,44\), p < 0,01. Báo CI 95% chính xác từ mã kiểm định.
>
> **Diễn giải:** Có bằng chứng về chênh lệch mean trong điều kiện kiểm định. Dữ liệu giả định nhỏ, app có một ticket 23 phút và chưa có phân bổ ngẫu nhiên hóa; không kết luận nguyên nhân do kênh.
>
> **Bước tiếp theo:** Xác minh độ khó ticket, nhân viên/cụm, độ đầy đủ thời gian xử lý và mức chênh lệch đủ ý nghĩa để đưa ra quyết định vận hành.

## 15. Bài tập thực hành

Các bài **A–C** sử dụng đúng bộ **8 web, 10 app** ở mục 2. Các bài **D–E** là tình huống **độc lập** với bộ 18 ticket; không cộng số liệu của các bài với nhau.

### Bài A — Đúng câu hỏi, đúng giả thuyết

1. Viết \(H_0\) và \(H_1\) hai phía cho câu hỏi mean thời gian xử lý web có khác app không.
2. Nếu định nghĩa \(\Delta=\mu_w-\mu_a\), dấu dương có ý nghĩa kinh doanh thế nào?
3. Từ bảng dữ liệu, tính số ticket, tổng phút, mean và median của hai nhóm.
4. Vì sao đây là bài toán của **mean** chứ không phải median hoặc tỷ lệ SLA?
5. Nếu một nhân viên xử lý nhiều ticket trong cả hai nhóm, cần kiểm tra thêm giả định nào?

### Bài B — Tính Welch bằng tay

Cho bộ dữ liệu chính:

1. Tính phương sai mẫu của web và app với mẫu số **n − 1**.
2. Tính \(v_w=s_w^2/n_w\), \(v_a=s_a^2/n_a\) và \(SE_{\mathrm{Welch}}\).
3. Tính thống kê \(t=(\bar{x}_w-\bar{x}_a)/SE\).
4. Tính \(\nu\) theo Welch–Satterthwaite; vì sao không phải 16?
5. Dùng SciPy hoặc R để in p-value hai phía và CI 95%; kiểm tra CI có chứa 0 không.

### Bài C — Phân biệt kiểm định và diễn giải

1. Nếu p < 0,05, chính xác có thể kết luận điều gì?
2. Tại sao p < 0,01 **không có nghĩa** xác suất \(H_0\) đúng nhỏ hơn 1%?
3. Nếu dữ liệu thu được từ khách **tự chọn kênh**, có thể nói kênh gây ra chênh lệch không?
4. Nếu KPI thật là **% ticket hoàn tất trong 15 phút**, vì sao Welch mean chưa trả lời đủ?
5. Vì sao không loại app ticket 23 phút chỉ vì nó làm SD lớn?

### Bài D — Tính từ thống kê tóm tắt (tình huống độc lập)

Hai nhóm độc lập có:

| Thống kê | Nhóm A | Nhóm B |
| --- | ---: | ---: |
| \(n\) | 12 | 8 |
| Mean | 14 | 10 |
| Phương sai mẫu \(s^2\) | 9 | 36 |

Hãy:

1. Tính ước lượng chênh lệch \(\widehat{\Delta}=\bar{x}_A-\bar{x}_B\).
2. Tính \(SE_{\mathrm{Welch}}\), t và bậc tự do gần đúng.
3. CI Welch hai phía 95% có chứa 0 không? Điều này **không** chứng minh điều gì?
4. Nếu bạn chỉ tính mean của từng nhóm, thông tin nào còn thiếu để đánh giá độ bất định?

### Bài E — Chọn đúng phương pháp

Xem bốn trường hợp:

1. So sánh mean số phút xử lý giữa **hai nhóm ticket độc lập**, độ phân tán khác nhau.
2. Đo thời gian xử lý **trước và sau trên đúng cùng sáu nhân viên**.
3. Mỗi người dùng có **nhiều phiên**, A/B ngẫu nhiên hóa theo người dùng.
4. So sánh tỷ lệ chuyển đổi trên một tập nhỏ với **rất ít chuyển đổi**.

Trong trường hợp nào có thể ưu tiên Welch trực tiếp? Trường hợp nào cần paired test, phương pháp cụm hoặc phương pháp dành cho tỷ lệ? Giải thích theo **estimand và đơn vị độc lập**, không chỉ theo việc có hai nhóm.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A:** \(H_0:\mu_w-\mu_a=0\), \(H_1:\mu_w-\mu_a\ne0\). Với \(\Delta=\mu_w-\mu_a\), dấu dương là **mean thời gian web dài hơn app**. Web n=8, tổng 136 phút, mean 17, median 17. App n=10, tổng 104 phút, mean 10,4, median 9,5. Câu hỏi ban đầu là **mean**, không phải median hoặc % dưới SLA. Nếu nhiều ticket cùng nhân viên, phải xét tương quan/cụm và rủi ro sai SE.

**Bài B:** \(s_w^2=12/7\approx1,7143\), \(s_a^2=236,4/9\approx26,2667\). \(v_w\approx0,214286\), \(v_a\approx2,626667\), \(SE\approx1,6855\). \(\widehat{\Delta}=6,6\); \(t\approx3,92\); Welch–Satterthwaite cho \(df\approx10,44\), không phải 16 của pooled Student. P-value hai phía **nhỏ hơn 0,01**, CI Welch 95% **không chứa 0**; lấy đầu mút cụ thể từ mã SciPy/R.

**Bài C:** Với p nhỏ hơn alpha của kiểm định đã xác định, có đủ bằng chứng thống kê để **bác bỏ H0 mean bằng nhau**, dưới các giả định. P-value là xác suất thấy thống kê cực đoan dưới H0, **không phải xác suất H0 đúng**. Hai kênh tự chọn có thể có nhiễu; chưa có bằng chứng nhân quả. SLA cần **tỷ lệ hoặc phân vị của ticket**, không phải CI cho mean. Ticket 23 phút có thể hợp lệ; chỉ xử lý ngoại lệ theo kiểm tra dữ liệu và quy tắc được nêu trước.

**Bài D:** \(\widehat{\Delta}=14-10=4\), \(SE=\sqrt{9/12+36/8}=\sqrt{5,25}\approx2,2913\). \(t=4/2,2913\approx1,7457\). Bậc tự do:

\[
\nu=\frac{(0{,}75+4{,}5)^2}
{0{,}75^2/11+4{,}5^2/7}
\approx9{,}36.
\]

Khoảng Welch 95% hai phía **chứa 0**; dữ liệu chưa cung cấp đủ bằng chứng ở mức 5% để bác bỏ mean bằng nhau. **Không chứng minh** hai mean thật sự bằng nhau hoặc tương đương thực tiễn. Nếu chỉ biết hai mean mà thiếu **n và phương sai**, không thể tính SE/df đáng tin cho Welch.

**Bài E:** (1) Hai nhóm độc lập, mục tiêu mean và không giả định phương sai bằng → **Welch** là lựa chọn phù hợp khi các điều kiện xấp xỉ thỏa. (2) Trước–sau cùng nhân viên → **paired t-test trên hiệu từng người** hoặc mô hình lặp phù hợp; không coi hai cột độc lập. (3) Randomization theo người dùng, nhiều phiên/người → phân tích ở cấp **người dùng** nếu estimand phù hợp hoặc dùng phương pháp **cluster-robust/mô hình cụm**; không coi mọi phiên là i.i.d. (4) Tỷ lệ với số sự kiện ít → dùng phương pháp dành cho **tỷ lệ nhị phân/sự kiện hiếm**, có xét thiết kế mẫu; Welch trên tỷ lệ/biến nhị phân không tự phù hợp.

</details>

## Ghi nhớ

- **Welch two-sample t-test** so sánh **mean của hai nhóm độc lập** mà không cần giả định phương sai quần thể bằng nhau.
- **SE Welch = \(\sqrt{s_1^2/n_1+s_2^2/n_2}\)**; bậc tự do dùng **Welch–Satterthwaite**, thường không nguyên.
- **SciPy:** dùng **equal_var=False**. **R:** t.test hai mẫu mặc định Welch khi **var.equal=FALSE**.
- **P-value** không phải xác suất \(H_0\) đúng; **CI 95% của chênh lệch mean** có đơn vị và giúp đánh giá quy mô/độ bất định.
- **Không bác bỏ \(H_0\) không chứng minh hai nhóm bằng nhau**. Muốn kết luận tương đương cần thiết kế và ngưỡng tương đương riêng.
- Welch không tự xử lý **dữ liệu ghép cặp, cụm, trùng ticket, thiếu dữ liệu, đuôi nặng, nhiều lần kiểm định hoặc quan hệ nhân quả**.
- Trước khi khuyến nghị kinh doanh, đối chiếu **estimand, grain, thiết kế, chênh lệch theo đơn vị thực, CI và giới hạn suy luận**.

Trước khi chạy Welch, hãy hỏi: **“Tôi có đang so sánh đúng mean của hai nhóm độc lập không, cách tính sai số chuẩn đã tôn trọng độ biến thiên riêng của từng nhóm chưa, và một kết quả p nhỏ có thực sự hỗ trợ quyết định kinh doanh này không?”**
