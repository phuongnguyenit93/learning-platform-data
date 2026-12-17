# Ước lượng design effect và sai số chuẩn có xét phân tầng, cụm và trọng số của khảo sát

## 1. Vì sao cùng một tỷ lệ 50% có thể có hai khoảng tin cậy rất khác nhau?

Trong **DATA_ANALYTICS**, khảo sát thường hỗ trợ những quyết định như đánh giá cảm nhận người dùng về trải nghiệm đặt thuê, đo mức độ hài lòng, so sánh phân khúc và theo dõi thay đổi sau một sáng kiến sản phẩm. Một bảng dữ liệu có thể cho thấy **50% người được hỏi hài lòng**. Nhưng trước khi báo sai số chuẩn (standard error – SE) hay khoảng tin cậy 95%, analyst cần hỏi: **12 người được chọn độc lập ngẫu nhiên, hay đến từ vài địa bàn được chọn theo cụm và có xác suất được lấy mẫu khác nhau?**

Giả sử 12 người đến từ **6 cụm khảo sát**, mỗi cụm có hai người. Nếu người trong cùng cụm có trải nghiệm giống nhau, 12 dòng không mang nhiều thông tin độc lập như 12 lần chọn người rời rạc. Nếu một địa bàn được lấy mẫu với xác suất thấp hơn, người ở đó có thể mang **trọng số khảo sát** cao hơn. Nếu khung lấy mẫu được chia thành **tầng**, biến động phải được tính trong từng tầng theo thiết kế chọn mẫu.

Do đó:

- **Ước lượng điểm** cần sử dụng trọng số phù hợp với mục tiêu suy rộng.
- **Sai số chuẩn** phải phản ánh phân tầng, cụm, trọng số, các giai đoạn chọn mẫu và thông tin tổng thể đã biết khi có.
- **Design effect (DEFF)** cho biết phương sai dưới thiết kế thực tế lớn hoặc nhỏ hơn phương sai dưới **một thiết kế tham chiếu được xác định rõ**, thường là chọn mẫu ngẫu nhiên đơn giản (SRS).
- **Khoảng tin cậy** còn chịu tác động của số đơn vị chọn mẫu độc lập và **bậc tự do thiết kế**, không chỉ số người trả lời.

Mục tiêu bài học là đi từ câu hỏi kinh doanh tới một ước lượng có thể kiểm chứng, tính tay trên dữ liệu nhỏ, rồi dùng **R với gói survey** hoặc **Python cho một công thức minh họa có phạm vi hạn chế**. Đây là bài học về **ước lượng và khoảng tin cậy có xét thiết kế khảo sát**, không phải bài kiểm định tác động nhân quả.

Sau bài học, bạn sẽ có khả năng:

1. Phân biệt tầng, cụm/PSU, người trả lời, trọng số và miền phân tích.
2. Tính tỷ lệ có trọng số và giải thích vì sao nó khác tỷ lệ đếm dòng.
3. Tính sai số chuẩn tuyến tính hóa theo cụm và tầng cho một ví dụ một giai đoạn.
4. Định nghĩa và diễn giải DEFF, hệ số phóng đại SE và **cỡ mẫu hiệu dụng**.
5. Báo khoảng tin cậy với bậc tự do, nhận diện giới hạn ở mẫu ít PSU.
6. Xác định khi nào công thức minh họa không đủ cho thiết kế nhiều giai đoạn, PPS, FPC, hiệu chỉnh trọng số và dữ liệu thiếu.

## 2. Hợp đồng ước lượng: đang đo cái gì và cho ai?

Ví dụ giả định xuyên suốt: một nền tảng đặt thuê muốn ước lượng **tỷ lệ người dùng hài lòng với quá trình tìm và đặt thuê**, trong một khung khảo sát đã xác định. Người dùng được chọn từ hai khu vực khảo sát (tầng), thông qua các địa bàn/điểm khảo sát (cụm).

| Thành phần | Quy ước trong ví dụ |
| --- | --- |
| Quần thể mục tiêu | Người thuộc khung khảo sát hợp lệ của chiến dịch tại thời điểm chốt |
| Biến kết quả | satisfied = 1 nếu chọn mức đã được định nghĩa là hài lòng; ngược lại 0 |
| Đơn vị được hỏi | Một người trả lời; một dòng/respondent_id |
| Tầng lấy mẫu | Bắc và Nam |
| Cụm chọn mẫu sơ cấp – **PSU** | Mỗi địa bàn B1–B3 hoặc N1–N3 |
| Thiết kế minh họa | Chọn PSU trong từng tầng; điều tra hai người thuộc mỗi PSU mẫu |
| Trọng số mở rộng | Bắc: 2/người; Nam: 4/người, được coi là trọng số thiết kế đã cung cấp |
| Đối tượng đủ điều kiện | 12 người có phản hồi 0/1 hợp lệ; không có missing trong ví dụ tính tay |
| Phạm vi suy luận | **Khung khảo sát** với giả định chọn mẫu xác suất được thực hiện đúng, không tự suy rộng sang mọi người dùng |
| Kiểu phương sai minh họa | Tuyến tính hóa Taylor, PSU chọn mẫu độc lập giữa tầng, xấp xỉ **with-replacement ở cấp PSU**, chưa dùng FPC |

Trong dữ liệu thực, phải lưu **ngày khảo sát, khung chọn mẫu, tỷ lệ phản hồi, thời điểm chốt, phiên bản bảng trọng số và nguồn điều chỉnh**. Dữ liệu về người dùng chỉ được dùng theo phạm vi quyền truy cập và bảo vệ quyền riêng tư phù hợp.

**Điểm dễ nhầm:** “Bắc/Nam” ở đây là **tầng của thiết kế chọn mẫu**, không chỉ là một cột region để chia biểu đồ. Nếu nhóm vận hành chỉ phân tích theo kênh App/Web nhưng trước đó mẫu được chọn theo địa bàn, channel là **miền phân tích**, không tự trở thành một tầng thiết kế mới.

## 3. Phân biệt phân tầng, cụm, trọng số và người trả lời

| Khái niệm | Định nghĩa thao tác | Tác động đến ước lượng |
| --- | --- | --- |
| **Stratum – tầng** | Khung mẫu được tách trước khi chọn mẫu thành nhóm không chồng lấn; PSU được chọn bên trong từng tầng | Phương sai phải tính biến động **trong từng tầng**, rồi tổng hợp |
| **PSU – đơn vị chọn mẫu sơ cấp** | Đơn vị được chọn ở giai đoạn đầu, như địa bàn hoặc cửa hàng | Người trong cùng PSU có thể tương quan; số PSU ảnh hưởng trực tiếp SE và bậc tự do |
| **SSU / người trả lời** | Đơn vị ở giai đoạn tiếp theo hoặc người cuối cùng được phỏng vấn | Không tự xem mọi người là PSU độc lập |
| **Design weight** | Thông thường bằng nghịch đảo xác suất được chọn của đơn vị, trước các điều chỉnh được quy định | Đóng góp của người có xác suất chọn khác nhau không nhất thiết bằng nhau |
| **Nonresponse/calibration weight** | Trọng số được điều chỉnh theo không phản hồi và thông tin tổng thể tin cậy | Có thể thay ước lượng điểm và phương sai; cần biết phương pháp điều chỉnh |
| **Domain/subpopulation** | Nhóm cần báo riêng, chẳng hạn người dùng App | Khi tính SE của miền vẫn phải tôn trọng thiết kế chọn mẫu ban đầu |
| **FPC** | Finite population correction – thông tin tổng số đơn vị ở từng giai đoạn khi lấy mẫu không hoàn lại | Có thể làm giảm phương sai khi chọn phần lớn khung mẫu |

Phân tầng và chọn mẫu theo cụm có thể đồng thời xuất hiện. Ví dụ khảo sát trước hết chia cả nước thành các tầng, chọn một số địa bàn trong từng tầng, rồi tiếp cận hộ hoặc người trong các địa bàn ấy. **Chia tầng không xóa bỏ tương quan nội cụm**.

### Tác động có xu hướng nhưng không phải định luật bất biến

- **Phân tầng** thường cải thiện độ chính xác nếu các tầng được thiết kế hợp lý và tương đối đồng nhất theo kết quả; kết quả còn phụ thuộc phân bổ mẫu.
- **Cụm** thường làm SE lớn hơn nếu người trong cụm có kết quả gần giống nhau; với số người/cụm và cấu trúc đặc biệt, hiệu ứng có thể khác.
- **Trọng số không đều** có thể giảm hiệu quả do vài người chi phối ước lượng, nhưng cũng cần thiết để giảm sai lệch do xác suất chọn mẫu không bằng nhau.

Không nên cộng hoặc nhân máy móc một “hệ số phân tầng”, một “hệ số cụm” và một “hệ số trọng số” để có DEFF tổng. Chúng **tương tác**, và tác động phải được đánh giá theo thiết kế và biến kết quả cụ thể.

## 4. Dữ liệu giả định: hai tầng, mỗi tầng ba PSU

Đây là bộ dữ liệu **hoàn toàn giả định**. Có 6 PSU được chọn, **2 người mỗi PSU**, tổng 12 người. Trong từng tầng, hai người ở mỗi PSU có cùng trọng số, nhưng trọng số giữa hai tầng khác nhau.

| Tầng | PSU | Người trả lời | Satisfied của hai người | Trọng số mỗi người | Số người |
| --- | --- | --- | --- | ---: | ---: |
| Bắc | **B1** | R01, R02 | **1, 1** | **2** | 2 |
| Bắc | **B2** | R03, R04 | **1, 0** | **2** | 2 |
| Bắc | **B3** | R05, R06 | **0, 0** | **2** | 2 |
| Nam | **N1** | R07, R08 | **1, 1** | **4** | 2 |
| Nam | **N2** | R09, R10 | **1, 0** | **4** | 2 |
| Nam | **N3** | R11, R12 | **0, 0** | **4** | 2 |

Tóm tắt những gì biết chắc trong ví dụ:

- **n = 12 người**, **6 PSU**, **2 tầng**, **3 PSU/tầng**.
- Tỷ lệ hài lòng **thô theo người** = 6/12 = **50%**.
- Bắc có 3/6 người hài lòng, Nam có 3/6 người hài lòng.
- Tổng trọng số của Bắc = \(6\times2=12\); Nam = \(6\times4=24\).
- Không có ID trùng, dữ liệu thiếu hoặc mẫu con phát sinh từ thao tác lọc.
- Mỗi PSU có hai người nhưng **hai người không phải hai PSU khác nhau**.

Đây là bộ dữ liệu có cấu trúc tương quan nội cụm rõ: cụm B1 và N1 toàn 1; B3 và N3 toàn 0. Vì vậy, coi 12 người như 12 lựa chọn độc lập sẽ có nguy cơ **đánh giá thấp độ bất định**.

**Giới hạn ví dụ:** ta không có thông tin cỡ khung PSU, xác suất chọn từng giai đoạn hoặc hệ thống điều chỉnh không phản hồi chi tiết; vì thế mô hình phương sai sau đây **không dùng FPC** và chỉ là công thức minh họa cho thiết kế đã nêu. Với khảo sát thật, phải lấy metadata thiết kế từ đơn vị phụ trách lấy mẫu.

## 5. Ước lượng điểm: tỷ lệ có trọng số là một tỷ số

Gọi \(y_i\in\{0,1\}\) là chỉ báo hài lòng, \(w_i>0\) là trọng số của người \(i\). Ước lượng tỷ lệ người dùng hài lòng theo trọng số:

\[
\widehat p_w =
\frac{\sum_{i\in s}w_i y_i}{\sum_{i\in s}w_i}.
\]

Đối với bảng ví dụ:

| Tầng | Số người | Người hài lòng | Tổng trọng số | Tổng trọng số của người hài lòng | Tỷ lệ có trọng số |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bắc | 6 | 3 | **12** | **6** | 6/12 = **50%** |
| Nam | 6 | 3 | **24** | **12** | 12/24 = **50%** |
| **Tổng** | **12** | **6** | **36** | **18** | **18/36 = 50%** |

Trong ví dụ này **tỷ lệ thô và tỷ lệ có trọng số tình cờ bằng nhau**, vì tỷ lệ trong cả hai tầng đều bằng 50%. Điều đó **không có nghĩa trọng số là vô dụng**: chúng thay đổi mức đóng góp của mỗi tầng vào tổng và có mặt trong cách ước lượng sai số chuẩn.

Một ví dụ độ nhạy **độc lập**, không cộng vào bộ 12 người: vẫn 6 người/tầng với trọng số Bắc = 2 và Nam = 4, nhưng giả sử Bắc có **2/6** người hài lòng và Nam có **4/6** người hài lòng. Khi đó:

\[
\widehat p_{\mathrm{thô}}=\frac{2+4}{12}=50\%,
\qquad
\widehat p_w=\frac{2\times2+4\times4}{6\times2+6\times4}
=\frac{20}{36}\approx55{,}56\%.
\]

Đây là minh họa cho **tác động của trọng số lên ước lượng điểm**; không sử dụng 55,56% trong những phép tính SE của bộ ví dụ chính.

### Trọng số không phải “số người thật” theo nghĩa đen

Tổng trọng số là **36** trong ví dụ. Khi weight được định nghĩa là trọng số mở rộng từ xác suất chọn, tổng ấy có thể biểu diễn quy mô ước lượng của khung liên quan. Nếu weight chỉ được **chuẩn hóa cho tổng bằng n**, hoặc được hiệu chỉnh bằng một thủ tục khác, tổng weight không nhất thiết bằng số người trong quần thể. Bởi vậy phải hỏi **nguồn và ý nghĩa của weight**, không tự gọi sum(weight) là dân số.

## 6. Tại sao SE thông thường có thể sai khi có cụm?

Nếu 12 người được chọn theo **SRS** và độc lập theo thiết kế, một xấp xỉ phổ biến cho phương sai của tỷ lệ nhị phân là:

\[
\widehat{\mathrm{Var}}_{\mathrm{SRS,large\ sample}}
(\widehat p)\approx\frac{\widehat p(1-\widehat p)}{n}.
\]

Thay \(\widehat p=0{,}5,n=12\), ta có:

\[
\widehat{\mathrm{SE}}_{\mathrm{SRS,large\ sample}}
\approx\sqrt{\frac{0{,}5\times0{,}5}{12}}
\approx0{,}1443,
\]

tức khoảng **14,43 điểm phần trăm**. Đây là **xấp xỉ Bernoulli thường thấy**, không phải SE thiết kế của khảo sát hiện tại.

Nếu dùng phương sai mẫu với mẫu số \(n-1\) để tạo tham chiếu **SRS có hoàn lại (SRSWR)**:

\[
s_y^2=\frac{\sum_{i=1}^{n}(y_i-\bar y)^2}{n-1}
=\frac{3}{11},
\]

\[
\widehat{\mathrm{Var}}_{\mathrm{SRSWR}}
=\frac{s_y^2}{n}=\frac{3}{132}=\frac1{44}
\approx0{,}02273,
\qquad
\widehat{\mathrm{SE}}_{\mathrm{SRSWR}}\approx0{,}15076.
\]

Hai số 14,43 và 15,08 điểm phần trăm khác nhau do **quy ước xấp xỉ và hiệu chỉnh mẫu nhỏ**; không nên dùng lẫn mà không ghi công thức tham chiếu.

**Lỗi chính:** cả hai con số SRS đều **bỏ qua cấu trúc 6 cụm và 2 tầng** trong ví dụ. Ta cần ước lượng phương sai từ biến động của các **PSU trong mỗi tầng**, chứ không chỉ từ các dòng người trả lời.

## 7. Tuyến tính hóa Taylor: công thức SE có xét tầng và cụm

Với ước lượng tỷ số \(\widehat p_w=T_y/T_w\), trong đó:

\[
T_y=\sum_i w_i y_i,\qquad T_w=\sum_i w_i,
\]

đặt **tổng phần dư có trọng số theo PSU**:

\[
u_{hj}=\sum_{i\in PSU(h,j)}w_i(y_i-\widehat p_w),
\]

với \(h\) là tầng và \(j=1,\ldots,m_h\) là PSU mẫu trong tầng \(h\). Đặt:

\[
\bar u_h=\frac1{m_h}\sum_{j=1}^{m_h}u_{hj}.
\]

Với **xấp xỉ PSU chọn có hoàn lại/ultimate-cluster**, không có FPC và các PSU được chọn độc lập trong mỗi tầng, phương sai tuyến tính hóa có thể viết:

\[
\widehat{\mathrm{Var}}_{\mathrm{design}}(\widehat p_w)
=
\frac{1}{T_w^2}
\sum_h
\frac{m_h}{m_h-1}
\sum_{j=1}^{m_h}(u_{hj}-\bar u_h)^2.
\]

Sau đó:

\[
\widehat{\mathrm{SE}}_{\mathrm{design}}(\widehat p_w)
=\sqrt{\widehat{\mathrm{Var}}_{\mathrm{design}}(\widehat p_w)}.
\]

**Ý nghĩa từng thành phần:**

1. **Trọng số** xuất hiện trong \(u_{hj}\) và tổng \(T_w\).
2. **Cụm/PSU** quyết định gom đóng góp của nhiều người vào một đơn vị phương sai.
3. **Tầng** quyết định tâm \(\bar u_h\) và biến động được tính riêng trong mỗi tầng.
4. Hệ số \(m_h/(m_h-1)\) điều chỉnh cho số **PSU mẫu trong tầng**.
5. Nếu thiết kế có **nhiều giai đoạn, lấy mẫu PPS, khung hữu hạn với FPC, hoặc trọng số đã calibration**, công thức và cách triển khai có thể cần bổ sung thành phần tương ứng; không coi biểu thức này là công thức phổ quát cho mọi khảo sát.

Đây là một **xấp xỉ tuyến tính hóa cho ước lượng tỷ số**, không phải công thức SE của 12 quan sát độc lập.

## 8. Tính tay SE thiết kế trên bộ 12 người

Từ mục 5, \(\widehat p_w=0{,}5\) và \(T_w=36\). Mỗi người có đóng góp \(w_i(y_i-0{,}5)\). Gộp theo PSU:

| Tầng | PSU | Y của hai người | Trọng số mỗi người | \(u_{hj}=\sum_iw_i(y_i-0,5)\) |
| --- | --- | --- | ---: | ---: |
| Bắc | B1 | 1, 1 | 2 | **+2** |
| Bắc | B2 | 1, 0 | 2 | **0** |
| Bắc | B3 | 0, 0 | 2 | **−2** |
| Nam | N1 | 1, 1 | 4 | **+4** |
| Nam | N2 | 1, 0 | 4 | **0** |
| Nam | N3 | 0, 0 | 4 | **−4** |

Trong mỗi tầng, \(\bar u_h=0\) và \(m_h=3\).

**Đóng góp phương sai của Bắc:**

\[
\frac{3}{3-1}(2^2+0^2+(-2)^2)
=\frac32\times8=\mathbf{12}.
\]

**Đóng góp phương sai của Nam:**

\[
\frac{3}{3-1}(4^2+0^2+(-4)^2)
=\frac32\times32=\mathbf{48}.
\]

Tổng là \(12+48=60\). Vậy:

\[
\widehat{\mathrm{Var}}_{\mathrm{design}}(\widehat p_w)
=\frac{60}{36^2}
=\frac{5}{108}
\approx0{,}046296,
\]

\[
\boxed{\widehat{\mathrm{SE}}_{\mathrm{design}}
=\sqrt{\frac5{108}}\approx0{,}21517
=21{,}52\ \text{điểm phần trăm}.}
\]

Trong cùng bộ dữ liệu, SE thiết kế **21,52 điểm phần trăm** lớn hơn SE SRSWR tham chiếu **15,08 điểm phần trăm**. Việc lấy mẫu theo địa bàn khiến thông tin ít hơn so với giả định 12 quan sát độc lập cùng cỡ mẫu.

**Đây là kết quả của ví dụ đã công bố giả định.** Không áp dụng kết quả 21,52 điểm phần trăm cho mọi khảo sát có sáu cụm; SE thực tế còn phụ thuộc kết quả giữa các PSU, số PSU/tầng, trọng số, cách chọn mẫu và FPC.

## 9. Design effect (DEFF) và hệ số phóng đại sai số chuẩn

**Design effect** được định nghĩa dưới một tham chiếu cụ thể:

\[
\mathrm{DEFF}
=\frac{\widehat{\mathrm{Var}}_{\mathrm{thiết\ kế\ thực}}}
{\widehat{\mathrm{Var}}_{\mathrm{SRS,\ tham\ chiếu}}}.
\]

DEFF **không tự có giá trị duy nhất** nếu không ghi rõ phương sai SRS nào được dùng: SRS có/không hoàn lại, với hay không dùng FPC, cỡ mẫu tham chiếu nào, và phần mềm định nghĩa ra sao.

Nếu trong ví dụ ta **tự chọn** tham chiếu SRSWR dựa trên phương sai mẫu của 12 biến nhị phân \(s_y^2/n=1/44\):

\[
\mathrm{DEFF}_{\mathrm{minh\ họa}}
=\frac{5/108}{1/44}
=\frac{55}{27}
\approx\mathbf{2{,}04}.
\]

Hệ số phóng đại **SE** so với SRSWR tham chiếu là:

\[
\sqrt{\mathrm{DEFF}}\approx\sqrt{2{,}04}
\approx\mathbf{1{,}43}.
\]

Trong bối cảnh tham chiếu vừa chọn, **SE lớn khoảng 1,43 lần**, còn **phương sai lớn khoảng 2,04 lần**. Không nói “sai số lớn hơn 2,04 lần” nếu ý đang chỉ **SE**: DEFF là tỷ số **phương sai**, không phải tỷ số SE.

**Ghi chú về phần mềm:** một gói khảo sát có thể báo DEFF theo một ước lượng SRS khác, đặc biệt giữa chế độ SRSWR, SRSWOR hoặc có hiệu chỉnh trọng số. Đừng ép kết quả phần mềm khớp con số 2,04 nếu **công thức tham chiếu khác**. Cần đọc định nghĩa phương sai đối chứng của phần mềm và ghi tên tùy chọn đã dùng.

### DEFF nhỏ hơn 1 có phải lỗi không?

**Không nhất thiết.** Một thiết kế phân tầng hiệu quả có thể cho phương sai thấp hơn SRS đối chứng, dẫn tới **DEFF nhỏ hơn 1**. Trường hợp DEFF lớn hơn 1 hay gặp khi cụm tương đồng hoặc trọng số rất không đều, nhưng không phải định luật cho mọi biến và mọi thiết kế.

DEFF là thuộc tính của **ước lượng cụ thể trên một thiết kế cụ thể**, không phải một hệ số bất biến gắn với file khảo sát. DEFF của tỷ lệ hài lòng có thể khác DEFF của giá trị chi tiêu trung bình hay một chênh lệch giữa nhóm.

## 10. Cỡ mẫu hiệu dụng: Kish khác cỡ mẫu suy từ DEFF

Một chỉ số thường dùng để mô tả **độ không đều của trọng số** là **Kish effective sample size**:

\[
n_{\mathrm{eff,Kish}}
=\frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

Trong ví dụ có 6 người có trọng số 2 và 6 người có trọng số 4:

\[
\sum_iw_i=36,\quad
\sum_iw_i^2=6\times2^2+6\times4^2=120,
\]

\[
n_{\mathrm{eff,Kish}}=\frac{36^2}{120}
=\boxed{10{,}8}.
\]

Tỷ số **weight-only DEFF theo Kish** thường viết:

\[
\mathrm{DEFF}_{w,\mathrm{Kish}}
\approx \frac{n}{n_{\mathrm{eff,Kish}}}
=\frac{12}{10{,}8}\approx1{,}11,
\]

hoặc trong các điều kiện đơn giản tương ứng với \(1+CV(w)^2\). Công thức Kish **chủ yếu phản ánh mức độ phân tán trọng số**, với các giả định xấp xỉ, **không mô tả đầy đủ phân tầng, tương quan trong PSU hoặc hệ quả calibration**.

Nếu quy ước dùng **DEFF minh họa = 2,04** ở mục 9, một cỡ mẫu hiệu dụng gắn với phương sai của tỷ lệ này là:

\[
n_{\mathrm{eff,DEFF}}=\frac{n}{\mathrm{DEFF}}
=\frac{12}{55/27}
=\frac{324}{55}
\approx\boxed{5{,}89}.
\]

Vì thế:

| Đại lượng | Giá trị trong ví dụ | Ý nghĩa |
| --- | ---: | --- |
| Số người trả lời | **12** | Số quan sát ở cấp người |
| Số PSU | **6** | Đơn vị chọn mẫu sơ cấp |
| Kish n hiệu dụng | **10,8** | Chỉ báo mất hiệu quả **do phân tán trọng số** theo cách xấp xỉ |
| n hiệu dụng theo DEFF tham chiếu | **≈5,89** | Quy đổi độ chính xác **của ước lượng tỷ lệ này** theo SRSWR đã chọn |

**Không dùng 10,8 thay cho 5,89 rồi tính CI như thể đã xét cụm.** Cũng không dùng bất kỳ n hiệu dụng nào thay thế hoàn toàn cấu trúc PSU/tầng khi tính bậc tự do, miền nhỏ hoặc kiểm định thiết kế phức tạp.

## 11. Khoảng tin cậy 95% và bậc tự do thiết kế

Một khoảng tin cậy theo xấp xỉ đối xứng có dạng:

\[
\widehat p_w
\pm q_{0{,}975}\,\widehat{\mathrm{SE}}_{\mathrm{design}},
\]

trong đó **phân phối của hệ số \(q\)** phải phù hợp với phương pháp, thiết kế và số bậc tự do. Nếu bỏ qua điều kiện thiết kế và dùng chuẩn lớn mẫu \(z_{0,975}\approx1,96\), khoảng minh họa là:

\[
0{,}5\pm1{,}96\times0{,}21517
\approx[0{,}0783;\,0{,}9217].
\]

Tức khoảng **7,83% đến 92,17%**, rất rộng. Đây **không phải** khoảng đã tính đến hiệu chỉnh t cho số PSU ít.

Với cách ước lượng dựa trên PSU của ví dụ, **bậc tự do thiết kế xấp xỉ**:

\[
df=\sum_h(m_h-1)
=(3-1)+(3-1)=\boxed4.
\]

Hệ số \(t_{0,975;\,4}\approx2,776\). Khoảng tuyến tính đối xứng dùng t sẽ là:

\[
0{,}5\pm2{,}776\times0{,}21517
\approx[-0{,}097;\,1{,}097].
\]

Đầu mút **âm hoặc lớn hơn 1** cho thấy một hạn chế của **Wald/t interval trực tiếp trên thang tỷ lệ** khi dữ liệu ít PSU và SE lớn. **Không được cắt cơ học đầu mút về 0 và 1 rồi gọi là một khoảng có tính chất phủ được bảo đảm.** Với tỷ lệ, nên cân nhắc khoảng trên thang biến đổi như **logit** hoặc phương pháp phù hợp với khảo sát; khi số PSU rất ít, bất kỳ phương pháp xấp xỉ nào cũng cần thận trọng.

### Hiểu đúng “khoảng tin cậy 95%”

Khoảng tin cậy là kết quả của một **thủ tục lặp lại cách chọn mẫu và ước lượng**. Nếu giả định thiết kế và cách tính đúng, một thủ tục được hiệu chỉnh tốt sẽ tạo các khoảng chứa tham số cố định trong khoảng 95% các lần lặp theo nghĩa tần suất dài hạn. Nó **không có nghĩa** sau khi quan sát dữ liệu rằng “tham số cố định có xác suất 95% nằm trong khoảng cụ thể này” theo cách diễn giải tần suất thông thường.

Độ phủ thực tế có thể kém mức danh nghĩa nếu: số PSU quá ít, trọng số quá chênh, chọn mẫu không đúng giả định, nhãn đo lường lỗi, nguồn bị thiếu hoặc dùng CI không phù hợp với ranh giới 0–1.

## 12. R với gói survey: khai báo đúng thiết kế, không chỉ truyền weights vào mean

Trong R, gói **survey** hỗ trợ khai báo thiết kế bằng **svydesign()**, ước lượng bằng **svymean()**, lấy SE bằng **SE()**, xem bậc tự do bằng **degf()**, và tính khoảng cho tỷ lệ bằng **svyciprop()**.

Khối mã sau **tự chứa dữ liệu** của mục 4. Nó dùng xấp xỉ PSU có hoàn lại (không khai báo FPC) và được viết để người học tự chạy khi đã có gói survey. **Bài học không chạy R để báo một kết quả thực nghiệm.**

~~~r
library(survey)

dat <- data.frame(
  respondent_id = sprintf("R%02d", 1:12),
  stratum = rep(c("Bac", "Nam"), each = 6),
  psu_id = rep(
    c("B1", "B2", "B3", "N1", "N2", "N3"),
    each = 2
  ),
  satisfied = c(
    1, 1, 1, 0, 0, 0,
    1, 1, 1, 0, 0, 0
  ),
  w = c(rep(2, 6), rep(4, 6))
)

# Gate 0: kiểm tra grain và metadata thiết kế.
stopifnot(
  nrow(dat) == 12L,
  !anyDuplicated(dat$respondent_id),
  all(dat$w > 0),
  all(dat$satisfied %in% c(0, 1)),
  length(unique(dat$stratum)) == 2L,
  nrow(unique(dat[c("stratum", "psu_id")])) == 6L
)

psu_counts <- with(
  unique(dat[c("stratum", "psu_id")]),
  table(stratum)
)
stopifnot(all(psu_counts >= 2L))

# Thiết kế đơn giai đoạn ở cấp PSU, phân tầng và có trọng số.
# Không có fpc: ước lượng phương sai xấp xỉ WR ở cấp PSU.
design <- svydesign(
  ids = ~psu_id,
  strata = ~stratum,
  weights = ~w,
  data = dat,
  nest = TRUE
)

# Ước lượng tỷ lệ satisfied=1; so DEFF với SRSWR.
est <- svymean(
  ~satisfied,
  design = design,
  deff = "replace"
)

p_hat <- as.numeric(coef(est)["satisfied"])
se_design <- as.numeric(SE(est)["satisfied"])
design_df <- degf(design)

stopifnot(
  isTRUE(all.equal(p_hat, 0.5)),
  abs(se_design - sqrt(60) / 36) < 1e-8,
  design_df == 4
)

print(est)
print(SE(est))
print(deff(est))
print(design_df)

# Khoảng Wald chuẩn minh họa (không hiệu chỉnh df).
ci_normal <- p_hat + c(-1, 1) *
  qnorm(0.975) * se_design

# Khoảng Wald t minh họa có xét bậc tự do thiết kế.
ci_t <- p_hat + c(-1, 1) *
  qt(0.975, df = design_df) * se_design

# Khoảng cho tỷ lệ trên thang biến đổi logit.
# Kết quả cụ thể do thư viện tính, không tự gán số giả.
ci_logit <- svyciprop(
  ~I(satisfied == 1),
  design = design,
  method = "logit",
  level = 0.95,
  df = design_df
)

print(ci_normal)
print(ci_t)
print(ci_logit)
~~~

**Những điều cần kiểm tra khi đọc kết quả:**

- \(\widehat p_w = 0,5\).
- **SE của tỷ lệ ≈ 0,21517** theo giả định thiết kế trong bài.
- **degf = 4**, không phải \(12-1=11\).
- Đường xuất khoảng **logit** có mục tiêu giữ biên phù hợp với tỷ lệ, nhưng **không tự giải quyết** vấn đề ít PSU hoặc sai lệch chọn mẫu.
- **DEFF trả về** phải được diễn giải theo **reference** mà gói survey sử dụng. Đừng đối chiếu máy móc với một phép chia dùng quy ước SRS khác.

**Quan trọng:** nest=TRUE yêu cầu mô hình hiểu PSU được lồng trong các tầng. Nếu mã PSU trùng nhau giữa các tầng, dùng lựa chọn này hoặc tạo ID duy nhất cho tổ hợp tầng×PSU; không tự cho rằng hai PSU tên “01” ở hai tầng là cùng một cụm.

## 13. Đối soát SE bằng phép tính PSU ngay trong R

Với bộ ví dụ **một giai đoạn, không FPC** và công thức Taylor ở mục 7, ta có thể tính tay bằng các phép tổng hợp R đơn giản để kiểm tra kết quả của gói khảo sát.

~~~r
# Tiếp nối dat và p_hat của khối code trên.
dat$weighted_residual <- dat$w * (dat$satisfied - p_hat)

psu_residual <- aggregate(
  weighted_residual ~ stratum + psu_id,
  data = dat,
  FUN = sum
)

psu_by_stratum <- split(
  psu_residual$weighted_residual,
  psu_residual$stratum
)

# m_h * var(u_hj) = m_h/(m_h-1) * sum((u_hj - mean(u_h))^2)
variance_numerator <- sum(vapply(
  psu_by_stratum,
  function(u) length(u) * var(u),
  numeric(1)
))

variance_manual <- variance_numerator / sum(dat$w)^2
se_manual <- sqrt(variance_manual)

stopifnot(
  variance_numerator == 60,
  isTRUE(all.equal(variance_manual, 5 / 108)),
  isTRUE(all.equal(se_manual, sqrt(60) / 36)),
  abs(se_manual - se_design) < 1e-8
)

print(psu_residual)
print(variance_manual)
print(se_manual)
~~~

**Ranh giới của phép tự kiểm:** công thức minh họa này không phải một thư viện variance estimator tổng quát. Nếu dữ liệu thật có **chọn mẫu không hoàn lại với FPC, PPS, giai đoạn chọn mẫu bổ sung, hiệu chỉnh calibration, trọng số lặp, hoặc phương sai theo thiết kế phức tạp**, hãy cấu hình đúng trong phần mềm khảo sát chuyên dụng; không sao chép thủ công công thức một giai đoạn rồi tuyên bố đã xử lý đủ.

## 14. Python: kiểm chứng công thức minh họa, không giả làm bộ giải khảo sát tổng quát

Python/pandas có thể kiểm tra các phép cộng, trọng số và phương sai Taylor **của chính thiết kế một giai đoạn nêu ở mục 7**. Trong môi trường thực, cần đánh giá thư viện chuyên dụng hoặc phương pháp replicate weights được đơn vị thiết kế khảo sát cung cấp, nếu khảo sát phức tạp hơn.

~~~python
import numpy as np
import pandas as pd

dat = pd.DataFrame({
    "respondent_id": [f"R{i:02d}" for i in range(1, 13)],
    "stratum": ["Bac"] * 6 + ["Nam"] * 6,
    "psu_id": [
        "B1", "B1", "B2", "B2", "B3", "B3",
        "N1", "N1", "N2", "N2", "N3", "N3",
    ],
    "satisfied": [1, 1, 1, 0, 0, 0] * 2,
    "w": [2] * 6 + [4] * 6,
})

assert len(dat) == 12
assert dat["respondent_id"].is_unique
assert dat["w"].gt(0).all()
assert dat["satisfied"].isin([0, 1]).all()
assert dat[["stratum", "psu_id"]].drop_duplicates().shape[0] == 6

# Ước lượng điểm theo trọng số.
W = dat["w"].sum()
p_hat = (dat["w"] * dat["satisfied"]).sum() / W
assert W == 36
assert np.isclose(p_hat, 0.5)

# Residual và tổng theo PSU trong từng tầng.
dat["wr"] = dat["w"] * (dat["satisfied"] - p_hat)
psu = (
    dat.groupby(["stratum", "psu_id"], as_index=False)
    .agg(u=("wr", "sum"))
)
assert psu["u"].tolist() == [2, 0, -2, 4, 0, -4]

def within_stratum_component(group):
    u = group["u"]
    m = len(u)
    if m < 2:
        raise ValueError("Tầng có ít hơn 2 PSU, cần chính sách riêng.")
    return m * u.var(ddof=1)

components = psu.groupby("stratum").apply(
    within_stratum_component
)
variance = components.sum() / W**2
se_design = np.sqrt(variance)
design_df = len(psu) - dat["stratum"].nunique()

assert np.isclose(components.loc["Bac"], 12)
assert np.isclose(components.loc["Nam"], 48)
assert np.isclose(variance, 5 / 108)
assert np.isclose(se_design, np.sqrt(60) / 36)
assert design_df == 4

# Các con số tham chiếu để không nhầm SE và DEFF.
var_srswr = dat["satisfied"].var(ddof=1) / len(dat)
deff_example = variance / var_srswr
kish_neff = W**2 / (dat["w"]**2).sum()

assert np.isclose(var_srswr, 1 / 44)
assert np.isclose(deff_example, 55 / 27)
assert np.isclose(kish_neff, 10.8)
print({
    "p_weighted": p_hat,
    "se_design": se_design,
    "df_design": design_df,
    "deff_vs_explicit_srswr": deff_example,
    "kish_neff_weight_only": kish_neff,
})
~~~

**Không diễn giải đoạn Python này là một cách tự động xử lý mọi loại khảo sát.** Nó chỉ khớp công thức đã nêu, với cấu trúc một giai đoạn, PSU phân tầng, không FPC và cách tính WR. Nếu có trọng số hiệu chỉnh hoặc mẫu chọn nhiều giai đoạn, cần sử dụng thiết kế thực tế và bộ ước lượng được xác nhận cho trường hợp đó.

## 15. Phân tích miền: lọc App/Web sau khi đã khai báo thiết kế

Một báo cáo kinh doanh thường cần tỷ lệ hài lòng theo **kênh, thiết bị, nhóm khách** hoặc trạng thái giao dịch. Đây là **domain analysis**: tập con của quần thể mục tiêu, không nhất thiết là tầng chọn mẫu.

Ví dụ giả sử bảng khảo sát thật có cột **channel**. Sau khi khai báo design với tầng, PSU và trọng số gốc:

~~~r
# Mã khái niệm để dùng khi dữ liệu thật có cột channel.
# Không chạy trực tiếp với bảng dat ở mục 12 vì bảng đó
# cố ý chỉ có stratum, psu_id, satisfied và w.

# by_channel <- svyby(
#   ~satisfied, ~channel,
#   design = design,
#   FUN = svymean,
#   vartype = c("se", "ci"),
#   na.rm = TRUE
# )
#
# app_domain <- subset(design, channel == "App")
# app_est <- svymean(~satisfied, app_domain, na.rm = TRUE)
~~~

**Tại sao không lọc DataFrame thô rồi tự coi đó là thiết kế mới?**

- Một PSU có thể không chứa người thuộc miền App; lọc trước khi khai báo có thể làm mất thông tin về việc nó vẫn nằm trong mẫu gốc.
- Một miền có rất ít PSU có đóng góp, khiến **SE và bậc tự do thấp**, thậm chí có tầng chỉ còn một PSU trong miền.
- Tỷ lệ của miền phải được ước lượng từ **trọng số và khung thiết kế ban đầu**, không tái định nghĩa tầng từ một biến phân tích chỉ để tạo nhiều nhóm.

Trong gói survey, dùng **subset(design, ...)** hoặc các hàm domain như **svyby()** để phần mềm xử lý cấu trúc thiết kế. Khi phân tích miền quá nhỏ hoặc có đơn vị chọn mẫu đơn lẻ, phải báo giới hạn và chính sách xử lý, không tự giả định có đủ độ chính xác.

### Cỡ mẫu nào cần đi cạnh tỷ lệ miền?

| Cỡ mẫu/coverage | Vì sao cần |
| --- | --- |
| Số người trả lời không trọng số | Cho thấy lượng phản hồi thực có |
| Số PSU có đóng góp và số tầng liên quan | Cho thấy khả năng ước lượng phương sai |
| Tổng trọng số hoặc quy mô mở rộng nếu có ý nghĩa | Giúp hiểu tỷ trọng quần thể mà miền đại diện |
| Số trả lời hợp lệ của từng mục | Mỗi biến có thể thiếu khác nhau |
| SE và khoảng tin cậy theo thiết kế | Không đồng nhất cỡ mẫu dòng với độ chính xác |

**Không cộng tỷ lệ hoặc SE của các miền** để ra tỷ lệ toàn bộ. Nếu cần tỷ lệ chung, phải tính trực tiếp trên thiết kế và đối tượng đủ điều kiện tương ứng.

## 16. Khi nào phải dùng FPC hoặc replicate weights?

### Finite population correction

Nếu chọn mẫu **không hoàn lại** từ một khung hữu hạn và lấy tỷ phần lớn, phương sai có thể nhỏ hơn xấp xỉ chọn có hoàn lại. Đối với SRSWOR đơn giản:

\[
\mathrm{Var}(\bar y) \approx
(1-f)\frac{S^2}{n},
\qquad f=\frac nN.
\]

Tuy nhiên, trong khảo sát **chọn PSU phân tầng nhiều giai đoạn**, FPC có thể cần **số PSU trong từng tầng** và các thông tin ở **giai đoạn chọn người bên trong PSU**. Không lấy số người trả lời chia tổng dân số rồi áp một hệ số \(1-f\) duy nhất lên SE khi cấu trúc chọn mẫu phức tạp.

Trong bài này không có FPC, nên SE 0,21517 phản ánh **xấp xỉ PSU chọn có hoàn lại**. Nếu có khung và xác suất chọn thực tế, phần mềm khảo sát phải được khai báo đúng theo thiết kế đó.

### Replicate weights: BRR, jackknife, bootstrap

Một số đơn vị khảo sát cung cấp **bộ trọng số lặp** để ước lượng phương sai, thay vì hoặc bên cạnh khai báo tuyến tính hóa trực tiếp. Khi ấy:

- Các replicate được tạo theo thiết kế và quy tắc đã xác định.
- Tính lại ước lượng từ mỗi bộ trọng số lặp.
- Phương sai được kết hợp theo hệ số và quy tắc của loại replicate.
- **Không tự tạo bootstrap từng người độc lập** nếu mẫu thật phân tầng và chọn theo cụm: điều đó có thể phá cấu trúc chọn mẫu.

Trong R có thể dùng thiết kế kiểu **svrepdesign** hoặc chuyển đổi thích hợp bằng **as.svrepdesign** khi đủ metadata. Cần biết loại replicate, scale/rscales, điều chỉnh nhỏ mẫu và xử lý calibration. Những thông số đó không có trong bộ ví dụ, nên bài không tự tạo một bộ replicate giả rồi coi là chuẩn chung.

### Trọng số sau hiệu chỉnh

Nếu đơn vị khảo sát đã hiệu chỉnh nonresponse, post-stratification hoặc calibration, analyst cần hỏi:

1. Trọng số là **nghịch đảo xác suất chọn**, trọng số sau điều chỉnh hay trọng số chuẩn hóa?
2. Có cần dùng **biến calibration và tổng tổng thể** trong thiết kế variance estimator?
3. Weight có phạm vi khác nhau theo người, hộ, sự kiện hoặc từng đợt khảo sát?
4. Có trimming trọng số cực lớn và tài liệu đánh đổi bias–variance không?

Không lấy một cột **business_weight** dùng phân bổ doanh thu rồi coi đó là khảo sát xác suất. Trọng số hợp lệ phải được gắn với **cơ chế chọn mẫu và mục tiêu ước lượng**.

## 17. Kiểm tra chất lượng trước khi tin khoảng tin cậy

Một bảng khảo sát có thể có code tính SE chính xác nhưng kết luận vẫn không đúng vì **dữ liệu đầu vào hoặc khung chọn mẫu sai**. Trước khi công bố, cần kiểm tra:

| Kiểm tra | Rủi ro nếu bỏ qua | Quyết định xử lý |
| --- | --- | --- |
| Một dòng đúng một người đủ điều kiện | Lặp người và làm cỡ mẫu giả | Khử trùng theo quy tắc khảo sát, không xóa tùy tiện |
| PSU/stratum không thiếu | Không thể tái lập phương sai thiết kế | Đối soát metadata; chặn SE nếu không thể khôi phục |
| Có ít nhất hai PSU mẫu/tầng cho công thức WR thường dùng | Singleton PSU làm phương sai trong tầng không tính trực tiếp | Dùng chính sách thiết kế rõ, báo hạn chế; không tự đổi PSU |
| Weight dương, hữu hạn, có định nghĩa | Một vài trọng số sai làm đổi ước lượng mạnh | Xác minh quy trình weighting |
| Kết quả 0/1 được định nghĩa và đủ quan sát | Nhãn chưa chốt làm bias ước lượng | Chỉ giữ kết quả hợp lệ hoặc công bố sơ bộ có chính sách |
| Missing outcome và nonresponse | Tỷ lệ người có dữ liệu khác quần thể mục tiêu | Báo coverage, đánh giá và điều chỉnh được biện hộ |
| Khung khảo sát và thời điểm | Thiếu nhóm người dùng ngoài khung | Ghi giới hạn suy rộng, không hứa 95% coverage cho sai lệch khung |
| Đơn vị chọn mẫu nhiều giai đoạn | Nhầm PSU với người và bỏ qua FPC | Dùng metadata chọn mẫu đầy đủ |
| Phân khúc nhỏ | SE có thể không ổn định; ít PSU | Công bố n, PSU, df và cảnh báo, cân nhắc gộp |
| Ước lượng cực gần 0 hoặc 1 | Wald CI không ổn định hoặc vượt biên | Dùng phương pháp cho tỷ lệ phù hợp |
| Nhiều lần khảo sát cùng người/cụm | Sai giả định độc lập nếu bỏ thời gian | Mô hình hóa thiết kế và phụ thuộc phù hợp |

**Một khoảng tin cậy 95% không bảo vệ khỏi nonresponse bias, sai khung, lỗi đo lường hoặc trọng số được tính sai.** CI mô tả độ bất định dưới mô hình thiết kế/ước lượng; sai lệch hệ thống cần đánh giá riêng.

## 18. Bảng công bố: đặt trọng số, n, PSU, SE và DEFF cạnh nhau

Một bảng báo cáo chỉ ghi **“50% ± 21,52%”** không đủ: người đọc không biết ± là SE hay biên CI, n là người hay cụm, trọng số có ý nghĩa gì, và khoảng được tính dưới tham chiếu nào.

### Mẫu báo cáo cho dữ liệu giả định

| Trường báo cáo | Giá trị |
| --- | --- |
| Outcome | Tỷ lệ hài lòng (satisfied = 1) |
| Phạm vi | Khung người dùng khảo sát giả định; hai tầng Bắc/Nam |
| Đơn vị quan sát | Một người/respondent_id |
| Số người có outcome hợp lệ | **12** |
| Thiết kế | **2 tầng, 6 PSU, 2 người/PSU**, trọng số 2 và 4 |
| Tổng trọng số | **36**, theo quy ước trọng số của ví dụ |
| Ước lượng tỷ lệ có trọng số | **50,00%** |
| SE có xét thiết kế | **21,52 điểm phần trăm** |
| Bậc tự do thiết kế | **4** |
| Tham chiếu để giải thích DEFF minh họa | SRSWR, phương sai mẫu \(s_y^2/n=1/44\) |
| DEFF theo tham chiếu nêu trên | **≈2,04** |
| Kish n hiệu dụng từ trọng số | **10,80** |
| Khoảng 95% | Cần ghi rõ **phương pháp**, ví dụ logit có xét df; không tự lấy ±SE làm 95% CI |
| Giới hạn | PSU ít, mô hình WR không FPC, chưa chứng minh nonresponse/coverage của quần thể thực |

### Cách viết một kết luận thận trọng

> “Trong mẫu khảo sát giả định gồm 12 người thuộc 6 PSU ở 2 tầng, tỷ lệ hài lòng có trọng số là **50%**. Sai số chuẩn tuyến tính hóa theo thiết kế phân tầng–cụm và trọng số là khoảng **21,5 điểm phần trăm**, lớn hơn tham chiếu SRSWR. Với chỉ bốn bậc tự do thiết kế, khoảng tin cậy sẽ rộng và cần được tính bằng phương pháp dành cho tỷ lệ; chưa thể đưa ra kết luận chính xác cao cho quần thể ngoài khung khảo sát.”

Không diễn giải thành “chính xác 50% người dùng toàn nền tảng hài lòng” hoặc “có 95% xác suất tham số ở trong khoảng”, vì cả phạm vi và cách hiểu confidence interval đều không cho phép khẳng định đó.

## 19. Các lỗi thường gặp khi tính design effect

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chỉ truyền weights vào weighted.mean rồi dùng SE nhị thức | Bỏ qua cụm và tầng | Khai báo thiết kế bằng PSU, strata, weight và FPC nếu có |
| Coi 12 người là 12 PSU | Đánh giá bậc tự do và SE sai | Dùng đúng đơn vị chọn mẫu sơ cấp |
| Đếm 6 PSU rồi dùng df = 5 dù có 2 tầng | Sai điều chỉnh mẫu nhỏ | Tham chiếu \(\sum_h(m_h-1)=4\) trong ví dụ |
| Cho rằng weight bằng nhau không cần thiết kế | Có thể vẫn tồn tại tương quan nội cụm | Thiết kế variance độc lập với việc point estimate có trọng số hay không |
| Chỉ dùng Kish n hiệu dụng 10,8 để báo CI | Kish không phản ánh đầy đủ cụm/tầng | Dùng SE thiết kế và df phù hợp |
| Gọi DEFF = 2,04 là “SE gấp 2,04” | Nhầm phương sai với SE | SE inflation là \(\sqrt{\mathrm{DEFF}}\) |
| So DEFF từ hai phần mềm không xét tham chiếu | SRSWR/SRSWOR, FPC, weight scaling khác | Báo công thức và reference |
| Lọc raw data thành App rồi tạo strata mới | Phá thông tin thiết kế của domain | Dùng domain/subset trên design gốc |
| Tầng chỉ còn một PSU nhưng im lặng bỏ qua | Phương sai không được xác định theo cách thông thường | Quy tắc singleton PSU phải được duyệt và báo |
| Dùng tỷ lệ có trọng số như bằng chứng không thiên lệch | Weight không sửa mọi sai lệch phản hồi/khung | Kiểm tra nonresponse, coverage, measurement |
| Tự cắt CI âm thành 0 mà không đổi phương pháp | Thuộc tính độ phủ không được bảo đảm | Dùng interval phù hợp miền 0–1 |
| Tạo bootstrap theo người trên dữ liệu cụm | Đánh mất phụ thuộc trong PSU | Replicate theo thiết kế hoặc dùng bộ replicate được cung cấp |
| Áp FPC tổng thể theo người cho nhiều giai đoạn | Phương sai sai do sai đơn vị lấy mẫu | Khai báo FPC đúng từng giai đoạn có thông tin |
| Coi DEFF duy nhất cho mọi KPI | Sai khi từng biến có phân bố PSU khác | Tính riêng cho mỗi ước lượng |

## 20. Bài tập thực hành độc lập

### Đề bài

Một khảo sát **giả định độc lập** với 12 người ở mục 4 có **2 tầng**, mỗi tầng chọn **2 PSU**, mỗi PSU có **2 người**, tất cả câu trả lời 0/1 đều có mặt:

| Tầng | PSU | Hai câu trả lời y | Trọng số mỗi người |
| --- | --- | --- | ---: |
| A | A1 | 1, 1 | 2 |
| A | A2 | 0, 0 | 2 |
| B | B1 | 1, 0 | 3 |
| B | B2 | 0, 0 | 3 |

Giả sử sử dụng cùng **phương sai tuyến tính hóa PSU with-replacement, không FPC** như bài chính. Hãy tự làm, không dùng đáp án trước:

1. Có bao nhiêu người, bao nhiêu PSU và bao nhiêu tầng? Bậc tự do thiết kế bằng bao nhiêu?
2. Tính tỷ lệ hài lòng **không trọng số** và **có trọng số**.
3. Với \(\widehat p_w\), tính \(u_{hj}=\sum_iw_i(y_i-\widehat p_w)\) cho bốn PSU.
4. Tính đóng góp phương sai của từng tầng và **SE thiết kế**. Tại sao SE không thể lấy trực tiếp từ 8 dòng độc lập?
5. Tính **Kish n hiệu dụng**. Nó có thay thế được SE đã xét cụm/tầng không?
6. Nếu phải công bố CI 95% cho một tỷ lệ trên [0,1] với rất ít PSU, cần nêu những cảnh báo nào?

### Tự đối chiếu

**Câu 1.** Có **8 người**, **4 PSU**, **2 tầng**; bậc tự do theo PSU/tầng là \((2-1)+(2-1)=\mathbf2\).

**Câu 2.** Có 3 người chọn 1, nên tỷ lệ thô **3/8 = 37,50%**. Tổng trọng số:

\[
T_w=4\times2+4\times3=20.
\]

Tổng trọng số của người hài lòng là \(2\times2+1\times3=7\), vì tầng A có hai người hài lòng và tầng B một người. Tỷ lệ có trọng số:

\[
\widehat p_w=\frac7{20}=\mathbf{35\%}.
\]

**Câu 3.** Với \(\widehat p_w=0{,}35\):

| PSU | Cách tính residual có trọng số | Kết quả |
| --- | --- | ---: |
| A1 | \(2[(1-0,35)+(1-0,35)]\) | **2,6** |
| A2 | \(2[(0-0,35)+(0-0,35)]\) | **−1,4** |
| B1 | \(3[(1-0,35)+(0-0,35)]\) | **0,9** |
| B2 | \(3[(0-0,35)+(0-0,35)]\) | **−2,1** |

**Câu 4.** Ở tầng A, trung bình hai residual là \((2,6-1,4)/2=0,6\), nên độ lệch là \(+2\) và \(−2\). Đóng góp theo công thức với \(m=2\) là:

\[
\frac2{2-1}(2^2+(-2)^2)=\mathbf{16}.
\]

Ở tầng B, trung bình là \((0,9-2,1)/2=-0,6\), độ lệch là \(+1,5\) và \(−1,5\). Đóng góp:

\[
\frac2{2-1}(1,5^2+(-1,5)^2)=\mathbf9.
\]

Do đó:

\[
\widehat{\mathrm{Var}}=\frac{16+9}{20^2}
=\frac{25}{400}=\mathbf{0,0625},
\quad
\widehat{\mathrm{SE}}=\sqrt{0,0625}=\mathbf{0,25}.
\]

Sai số chuẩn là **25 điểm phần trăm** cho tỷ lệ 35%; rất lớn do mẫu có chỉ hai PSU/tầng và biến động nội cụm cao. Không được coi tám người là tám PSU độc lập.

**Câu 5.** Tổng bình phương trọng số là \(4\times2^2+4\times3^2=16+36=52\). Kish n hiệu dụng:

\[
n_{\mathrm{eff,Kish}}=\frac{20^2}{52}
=\frac{100}{13}\approx\mathbf{7,69}.
\]

Giá trị 7,69 **chỉ phản ánh mức độ chênh trọng số theo xấp xỉ Kish**, không thay thế SE 0,25 đã xét cụm/tầng.

**Câu 6.** Với \(df=2\) và SE lớn, khoảng trực tiếp theo t rất rộng, có thể vượt khỏi [0,1]. Nên dùng cách ước lượng CI thích hợp cho tỷ lệ, xem xét độ tin cậy của xấp xỉ với ít PSU, báo rõ mẫu và thiết kế, đồng thời không suy ra độ chính xác cao hay tính đại diện nếu chưa kiểm tra khung và phản hồi.

## 21. Checklist trước khi bàn giao ước lượng khảo sát có xét thiết kế

- [ ] Đã nêu rõ **quần thể mục tiêu**, khung khảo sát, phạm vi, thời điểm chốt và outcome.
- [ ] Dữ liệu có đúng grain một người/đơn vị được hỏi; ID trùng và missing được đối soát.
- [ ] Đã phân biệt **tầng lấy mẫu** với **phân khúc phân tích**.
- [ ] Đã xác định **PSU, SSU nếu có, số PSU/tầng và bậc tự do thiết kế**.
- [ ] Trọng số có định nghĩa rõ, dương/hữu hạn và được lấy từ thiết kế chứ không suy từ cột kinh doanh tùy ý.
- [ ] Ước lượng điểm dùng công thức có trọng số phù hợp mục tiêu.
- [ ] Sai số chuẩn phản ánh **phân tầng, cụm, trọng số**, nhiều giai đoạn/FPC nếu thực tế có.
- [ ] Khi dùng linearization, đã hiểu giả định PSU with-replacement và điều kiện cần sửa công thức.
- [ ] Với miền nhỏ, đã dùng công cụ domain analysis phù hợp, không tái tạo thiết kế sai từ dữ liệu đã lọc.
- [ ] Không dùng SE SRS mặc định cho mẫu có cụm nếu nó bỏ qua thiết kế.
- [ ] DEFF có **tham chiếu SRSWR/SRSWOR** được ghi rõ; không nhầm DEFF với hệ số SE.
- [ ] Kish n hiệu dụng và n hiệu dụng từ DEFF được đặt tên riêng, không thay SE thiết kế.
- [ ] Khoảng tin cậy có mức 95%, phương pháp, df và giới hạn tỷ lệ 0–1 được xem xét.
- [ ] Tầng chỉ có một PSU hoặc số PSU ít có chính sách xử lý/cảnh báo, không che lỗi.
- [ ] Khung mẫu, nonresponse, missing, response bias và lỗi đo lường được đánh giá riêng với sampling SE.
- [ ] Có bảng báo cáo n người, n PSU, n tầng, trọng số, ước lượng, SE, CI và giới hạn.
- [ ] Tham số phần mềm như nest, weights, strata, fpc/replicates được lưu cùng code và version.
- [ ] Đã phân biệt ước lượng mô tả của khảo sát với **tác động nhân quả** của một chương trình.

**Ghi nhớ:** Ước lượng một tỷ lệ khảo sát không dừng ở phép chia số người hài lòng cho số người trả lời. **Trọng số** quyết định đóng góp vào ước lượng điểm; **PSU và tầng** quyết định cấu trúc phương sai; **design effect** so phương sai với một thiết kế tham chiếu rõ ràng; và **bậc tự do thiết kế** ảnh hưởng khoảng tin cậy, đặc biệt khi số cụm ít. Chỉ khi thông tin thiết kế, độ đầy đủ, mẫu số và giới hạn suy luận được công bố, kết quả khảo sát mới là cơ sở đáng tin cho phân tích và khuyến nghị kinh doanh.
