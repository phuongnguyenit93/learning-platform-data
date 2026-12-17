# Chọn kiểm định phi tham số theo đại lượng muốn so sánh

Trong **Data Analytics**, những dữ liệu như thời gian xử lý yêu cầu, số tiền một đơn hàng, số lần sử dụng tính năng và điểm đánh giá thường **lệch, có nhiều giá trị trùng, nhiều số 0 hoặc chứa một vài giá trị rất lớn**. Khi gặp dữ liệu như vậy, nhà phân tích dễ quyết định “không chuẩn thì dùng Mann–Whitney”. Nhưng cách chọn chỉ dựa trên hình dạng histogram là chưa đủ: **mỗi kiểm định trả lời một loại giả thuyết khác nhau**.

Ví dụ, một thay đổi quy trình hỗ trợ có thể làm **trung vị thời gian xử lý giảm 4,5 phút**, trong khi kiểm định Mann–Whitney đo một đặc điểm khác: **xu hướng thứ tự của thời gian giữa hai nhóm**. Nếu phân phối thay đổi cả độ phân tán hoặc hình dạng, không thể mặc nhiên diễn giải p-value của Mann–Whitney thành bằng chứng rằng **hai trung vị khác nhau**. Nếu mỗi đội vận hành được đo **trước–sau**, lại cần phương pháp giữ nguyên **cặp đối chiếu**, thay vì xem hai cột là hai mẫu độc lập.

Bài thuộc chương **Kiểm định nâng cao** này hướng dẫn chọn kiểm định phi tham số theo **đại lượng muốn so sánh (*estimand*)**, **thiết kế lấy mẫu**, **giả thuyết không**, và **kiểu dữ liệu**. Các ví dụ tự chứa bằng Python, NumPy, pandas và SciPy giúp biến câu hỏi kinh doanh thành phân tích có thể kiểm tra, đồng thời phân biệt **độ lớn tác động**, **bất định** và **kết luận nhân quả**.

> **Dữ liệu học tập:** mọi thời gian và tình huống trong bài đều là **giả định**, đơn vị thời gian là **phút**. Các ví dụ độc lập (A/B, cặp trước–sau, nhiều nhóm) không được cộng dữ liệu với nhau. Mã Python được cung cấp để người học tự chạy; kết quả p-value có thể phụ thuộc phương pháp xấp xỉ, xử lý ties và phiên bản thư viện, nên luôn phải ghi rõ lựa chọn khi báo cáo.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt câu hỏi về **trung bình**, **trung vị**, **trung vị sai khác theo cặp**, **xác suất ưu thế thứ tự**, **phân phối nói chung** và **tỷ lệ**.
2. Chọn phương pháp thích hợp cho **hai nhóm độc lập**, **hai lần đo ghép cặp**, **nhiều nhóm độc lập** hoặc **nhiều điều kiện lặp trên cùng đơn vị**.
3. Giải thích đúng giới hạn của **Mann–Whitney U**, **Wilcoxon signed-rank**, **sign test**, **Kruskal–Wallis**, **Friedman**, **Kolmogorov–Smirnov** và **permutation test**.
4. Tính một **độ lớn tác động có đơn vị nghiệp vụ** cùng một thước đo **ưu thế thứ tự**, không chỉ báo p-value.
5. Xây dựng **khoảng bất định** cho đại lượng phù hợp bằng bootstrap có tôn trọng cấu trúc mẫu và hiểu giới hạn cỡ mẫu nhỏ.
6. Kiểm tra dữ liệu thiếu, ties, ngoại lệ, nhóm phụ thuộc, kiểm định nhiều lần và điều kiện hoán vị trước khi suy luận.

## 2. Bước đầu tiên: xác định *estimand* chứ không chọn tên phép kiểm định

Một quyết định thống kê nên bắt đầu từ câu hỏi **“chúng ta muốn ước lượng sự khác biệt nào?”**. Có ít nhất sáu mục tiêu thường gặp:

| Mục tiêu kinh doanh | Đại lượng chính | Một cách đo/kiểm tra phù hợp | Điều dễ nhầm |
| --- | --- | --- | --- |
| “Thời gian xử lý **trung bình** giảm bao nhiêu phút?” | \(E[T]-E[C]\) | Welch t-test; bootstrap CI hoặc phương pháp hoán vị được thiết kế phù hợp | Phi tham số không đồng nghĩa bỏ qua **trung bình**. |
| “Thời gian xử lý **trung vị** giảm bao nhiêu?” | \(\operatorname{median}(T)-\operatorname{median}(C)\) | Ước lượng chênh trung vị + CI phù hợp, quantile regression nếu cần điều chỉnh | Mann–Whitney không tự là kiểm định chênh trung vị. |
| “Một yêu cầu ngẫu nhiên ở phương án nào **có xu hướng lâu hơn**?” | \(P(C>T)+\tfrac12P(C=T)\) | Mann–Whitney U và hiệu ứng *probability of superiority*; cân nhắc Brunner–Munzel khi phân phối khác độ phân tán | Thước đo thứ tự **không có đơn vị phút**. |
| “**Toàn bộ phân phối** có khác nhau?” | Khác biệt giữa các hàm phân phối | Two-sample KS cho mẫu độc lập liên tục, hoặc phương pháp phân phối có giả định phù hợp | Bác bỏ đồng nhất phân phối không chỉ rõ **trung vị** thay đổi. |
| “Cùng một đội, thời gian **sau–trước** đi theo hướng nào?” | Dấu/trung vị của \(D_i=T_{i,\mathrm{sau}}-T_{i,\mathrm{trước}}\) | Sign test; Wilcoxon signed-rank nếu giả định đối xứng của \(D\) phù hợp | Không được bỏ cặp và dùng Mann–Whitney độc lập. |
| “Tỷ lệ chuyển đổi Có/Không của hai nhóm khác nhau?” | Risk difference, risk ratio hoặc odds ratio | Kiểm định tỷ lệ, Fisher exact hoặc chi-square phù hợp | Dữ liệu nhị phân không cần ép qua kiểm định thứ hạng liên tục. |

**Phi tham số không có nghĩa là “không có giả định”.** Một phương pháp có thể không giả định phân phối chuẩn cho từng quan sát, nhưng vẫn cần **độc lập giữa các đơn vị**, **quy tắc lấy mẫu hợp lệ**, **khả năng hoán đổi dưới giả thuyết không**, hoặc **đối xứng** trong những trường hợp cụ thể.

### 2.1. Phân biệt thống kê mô tả và phép kiểm định

- **Ước lượng điểm:** ví dụ trung vị mới thấp hơn cũ **4,5 phút**.
- **Độ lớn tác động:** chênh trung vị bằng phút, hoặc mức ưu thế thứ tự không có đơn vị.
- **Khoảng tin cậy:** mức bất định của **chính đại lượng mục tiêu**, tính theo một quy trình cụ thể.
- **Giả thuyết không \(H_0\):** phải diễn đạt đúng cho kiểm định đã chọn, không tự ghi “hai trung vị bằng nhau” cho mọi phép kiểm định phi tham số.
- **p-value:** nếu \(H_0\) và các điều kiện mô hình đúng, xác suất thu được một thống kê ít nhất cực đoan như quan sát theo quy tắc kiểm định. Nó không phải xác suất \(H_0\) đúng hoặc xác suất tác động đủ lớn.

Tác động **−4,5 phút** và p-value của kiểm định thứ hạng mô tả hai khía cạnh khác nhau. Không dùng p-value để thay đơn vị nghiệp vụ.

## 3. Tình huống A/B: hai nhóm yêu cầu xử lý độc lập

Giả sử một trung tâm hỗ trợ thử hai phiên bản quy trình xử lý yêu cầu:

- **Cũ (C):** 10 yêu cầu được phân bổ vào quy trình cũ.
- **Mới (T):** 10 yêu cầu được phân bổ vào quy trình mới.
- Mỗi yêu cầu xuất hiện **một lần** và thời gian được tính từ khi đủ điều kiện xử lý đến lúc hoàn thành, theo **cùng định nghĩa**.
- Trong ví dụ, việc phân bổ được giả định **ngẫu nhiên**, các yêu cầu độc lập, cùng kỳ, không có trùng lặp người/nhóm vận hành cần xử lý theo cụm và mọi yêu cầu đều đã hoàn tất.

| STT | Cũ C (phút) | Mới T (phút) |
| ---: | ---: | ---: |
| 1 | 10 | 8 |
| 2 | 12 | 9 |
| 3 | 14 | 10 |
| 4 | 15 | 11 |
| 5 | 16 | 12 |
| 6 | 18 | 13 |
| 7 | 20 | 14 |
| 8 | 22 | 15 |
| 9 | 24 | 16 |
| 10 | **50** | 18 |

**Lưu ý:** các hàng chỉ sắp dữ liệu cho dễ đọc. **Hàng số 1 của nhóm C không phải một cặp với hàng số 1 nhóm T**. Đây là **hai mẫu độc lập**, không phải 10 cặp trước–sau.

Tóm tắt:

| Thống kê | Cũ C | Mới T | Mới − cũ |
| --- | ---: | ---: | ---: |
| Số yêu cầu | 10 | 10 | — |
| Tổng thời gian | 201 | 126 | −75 |
| **Mean** | **20,1** | **12,6** | **−7,5 phút** |
| **Median** | **17,0** | **12,5** | **−4,5 phút** |
| Giá trị lớn nhất | **50** | **18** | — |

Yêu cầu mất **50 phút** ở quy trình cũ là **một quan sát giả định hợp lệ**. Không tự loại nó chỉ vì “ngoại lai”; trước hết phải kiểm tra loại yêu cầu, sự cố, cách ghi thời gian và quy tắc chốt. Trong dữ liệu thực, việc chỉ giữ **yêu cầu đã hoàn tất** có thể gây thiên lệch nếu nhóm mới/cũ có nhiều yêu cầu còn đang chờ; khi có **censoring**, cần xem phương pháp phân tích thời gian đến sự kiện thay vì coi các trường hợp chưa xong là mất dữ liệu ngẫu nhiên.

### 3.1. Câu hỏi phải được chốt trước

Nếu nhóm vận hành quan tâm **trải nghiệm yêu cầu điển hình**, có thể xác định trước **chênh trung vị thời gian** là chỉ số chính. Nếu quan tâm **tổng công sức vận hành**, trung bình thời gian có thể liên quan hơn. Nếu quan tâm **khả năng một yêu cầu ở quy trình mới nhanh hơn một yêu cầu ở quy trình cũ**, hãy dùng xác suất ưu thế thứ tự.

Ba câu hỏi không phải ba cách nói cho cùng một *estimand*. Hãy chọn theo quyết định kinh doanh, không chọn phép kiểm định vì phương pháp nào cho p-value nhỏ nhất.

## 4. Mann–Whitney U: so xu hướng thứ tự ở hai nhóm độc lập

Kiểm định Mann–Whitney U, còn gọi là **Wilcoxon rank-sum** theo cách xây dựng tương ứng, dùng thứ hạng của các quan sát giữa **hai nhóm độc lập**. Dưới giả thuyết không rằng **hai phân phối giống nhau** (với các điều kiện lấy mẫu phù hợp), nhãn nhóm có thể được xem là hoán đổi theo quy tắc kiểm định.

Một thước đo hiệu ứng liên quan trực tiếp là:

\[
\theta=P(C>T)+\frac12P(C=T),
\]

trong đó thời gian **càng thấp càng tốt**; vì vậy \(\theta>0,5\) có nghĩa quan sát từ quy trình **cũ** có xu hướng **lâu hơn** quan sát từ quy trình **mới**. Một cặp bằng nhau được tính **nửa điểm**, không bị coi là cũ thắng hoặc mới thắng hoàn toàn.

### 4.1. Đếm từng cặp để hiểu U

Giữa 10 yêu cầu cũ và 10 yêu cầu mới có **100 cặp so sánh chéo nhóm**. Theo bảng mẫu:

- Có **76 cặp** mà thời gian cũ **lớn hơn** thời gian mới.
- Có **6 cặp** bằng nhau (ties).
- Có **18 cặp** mà thời gian cũ **nhỏ hơn** thời gian mới.

Kiểm tra \(76+6+18=100\). Thống kê U cho nhóm cũ là:

\[
U_C=76+\frac12(6)=\boxed{79}.
\]

Ước lượng xác suất ưu thế thứ tự:

\[
\widehat\theta=\frac{U_C}{10\times10}
=\frac{79}{100}=\boxed{0,79}.
\]

Diễn giải: khi lấy một yêu cầu ngẫu nhiên từ mỗi nhóm theo các phân phối đại diện, **mức ưu thế thứ tự có tính nửa điểm cho ties** ước lượng là **79% theo hướng cũ lâu hơn mới**. Đây **không phải** xác suất **một yêu cầu cụ thể giảm thời gian nhờ đổi quy trình**, vì không quan sát được cùng yêu cầu dưới cả hai điều kiện.

Một thước đo tương đương về hướng là **Cliff's delta**:

\[
\widehat\delta
=P(C>T)-P(C<T)
=\frac{76-18}{100}
=\boxed{0,58}
=2\widehat\theta-1.
\]

Cliff's delta nằm trong khoảng \([-1,1]\), không có đơn vị phút. Với định nghĩa C so T ở đây, **giá trị dương** ủng hộ hướng **cũ lâu hơn mới**. Nếu đảo thứ tự nhóm, dấu delta đảo.

### 4.2. Điều Mann–Whitney không tự chứng minh

**Không được kết luận đơn giản “Mann–Whitney kiểm định hai trung vị”.** Lý do:

1. Kiểm định dựa trên **thứ hạng/phân phối**, không chỉ hai trung vị.
2. Nếu một nhóm có phân phối rộng hơn hoặc hình dạng khác, hai trung vị **có thể giống nhau** mà thứ hạng tổng thể vẫn khác, hoặc một loại khác biệt phân phối vẫn cần được xem xét.
3. Diễn giải như một **dịch chuyển vị trí** hoặc chênh lệch trung vị thường cần giả định **hình dạng/độ phân tán tương tự** giữa hai nhóm.
4. Đối với mục tiêu thuần túy \(\theta=P(C>T)+0,5P(C=T)\) khi phân phối có phương sai/hình dạng khác mạnh, có thể cân nhắc **Brunner–Munzel** cùng ước lượng và CI phù hợp thay cho việc diễn giải quá mức Mann–Whitney.

Kiểm định hai phía hỏi liệu dữ liệu không phù hợp với giả thuyết không về phân phối/nhãn hoán đổi theo thiết kế, **không chỉ ra nguyên nhân**. Nếu giả thuyết “quy trình mới nhanh hơn” đã chốt trước và điều kiện kiểm định đáp ứng, có thể dùng một phía có hướng phù hợp; **không chuyển sang kiểm định một phía sau khi nhìn thấy số liệu**.

### 4.3. Ties và kích thước mẫu

Trong mẫu có **6 cặp bằng nhau**, việc tính p-value cần xử lý **ties**. Với SciPy, lựa chọn `method="asymptotic"` dùng xấp xỉ có hiệu chỉnh ties; một phép tính exact tiêu chuẩn không có hiệu chỉnh ties có thể không phù hợp để diễn giải p-value của bộ dữ liệu này. Mẫu chỉ có **10 yêu cầu/nhóm**, nên không nên xem một p-value đơn lẻ là bằng chứng tác động ổn định hoặc đủ lớn về nghiệp vụ.

## 5. Nếu cần “giảm bao nhiêu phút”, hãy ước lượng chênh trung vị trực tiếp

Từ dữ liệu ở mục 3:

\[
\widehat{\Delta}_{\mathrm{median}}
=\operatorname{median}(T)-\operatorname{median}(C)
=12{,}5-17=\boxed{-4{,}5\text{ phút}}.
\]

Đây là một **ước lượng trên thang nghiệp vụ**. Số âm có nghĩa **quy trình mới có trung vị ngắn hơn** trong mẫu đã quan sát.

Không thay **−4,5 phút** bằng \(\theta=0,79\): hai giá trị mô tả hai góc nhìn khác nhau. Một nhóm có thể thường nhanh hơn nhóm kia chỉ một chút, hoặc thỉnh thoảng nhanh hơn rất nhiều; ưu thế thứ tự không tự chuyển thành số phút tiết kiệm.

### 5.1. Khoảng tin cậy cho chênh trung vị

Một cách khám phá là **bootstrap độc lập theo nhóm**:

1. Giữ nguyên kích thước **10 cũ + 10 mới**.
2. Rút có hoàn lại **bên trong nhóm cũ** và **bên trong nhóm mới**.
3. Tính \(\operatorname{median}(T^*)-\operatorname{median}(C^*)\) cho mỗi lần lặp.
4. Xem phân phối bootstrap và chọn quy tắc dựng khoảng tin cậy phù hợp.

Với mẫu **nhỏ, nhiều giá trị lặp và phân phối rời rạc**, khoảng bootstrap percentile đơn giản **có thể không đạt độ bao phủ mong muốn**. Vì vậy mã ở phần sau **in ra một khoảng minh họa**, không khẳng định khoảng đó là chuẩn vàng cho mọi tình huống.

Nếu ước lượng trung vị theo các biến kiểm soát (loại ticket, kênh, đội, mức độ ưu tiên), có thể dùng **quantile regression** với định nghĩa estimand rõ. Nếu mục tiêu là **mức chênh có điều chỉnh**, không nên lấy chênh trung vị thô rồi gọi là tác động đã kiểm soát yếu tố gây nhiễu.

### 5.2. Muốn kiểm định trung vị bằng 0 có phương pháp nào?

Với **hai mẫu độc lập**, phương pháp phù hợp phụ thuộc giả định và định nghĩa **“hai trung vị bằng nhau”**. Có thể xem:

- Khoảng cho **chênh lệch trung vị** trực tiếp, kết hợp phương pháp suy luận có tính đến cỡ mẫu, ties và thiết kế.
- **Quantile regression** khi cần so trung vị có điều chỉnh và suy luận vững dưới điều kiện mô hình.
- **Mood's median test** cho một số bài toán so vị trí trung vị, nhưng thường mất thông tin so với phương pháp tận dụng thứ tự đầy đủ và có hạn chế về power.

Không được sử dụng **permutation test của chênh trung vị** rồi tuyên bố kiểm định đúng giả thuyết “hai trung vị bằng nhau” trong mọi trường hợp: **hoán đổi nhãn mẫu** thường dựa vào giả thuyết mạnh hơn rằng **hai phân phối giống nhau** hoặc vào cơ chế ngẫu nhiên hóa thích hợp. Nếu hai nhóm khác phương sai/hình dạng nhưng trung vị bằng nhau, quy tắc hoán vị thông thường có thể có hiệu lực không như mong đợi cho giả thuyết yếu hơn đó.

## 6. Hai lần đo ghép cặp: sign test hay Wilcoxon signed-rank?

Đây là **tình huống độc lập khác**: tám đội hỗ trợ được đo thời gian xử lý điển hình **trước** và **sau** một thay đổi. Mỗi dòng là **một đội**, không phải hai ticket ở cùng hàng ngẫu nhiên. Giả định các cặp đội độc lập với nhau, quy tắc đo trước/sau thống nhất, và mọi đội đều có hai kỳ quan sát.

| Đội | Trước (phút) | Sau (phút) | \(D=\mathrm{Sau}-\mathrm{Trước}\) |
| --- | ---: | ---: | ---: |
| 1 | 12 | 10 | **−2** |
| 2 | 15 | 14 | **−1** |
| 3 | 17 | 14 | **−3** |
| 4 | 18 | 16 | **−2** |
| 5 | 20 | 19 | **−1** |
| 6 | 22 | 20 | **−2** |
| 7 | 25 | 24 | **−1** |
| 8 | 27 | 26 | **−1** |

Các sai khác theo cặp là \([-2,-1,-3,-2,-1,-2,-1,-1]\), **đều âm**. Trung vị sai khác:

\[
\operatorname{median}(D)
=\boxed{-1{,}5\text{ phút}}.
\]

Chú ý: **trung vị các sai khác theo cặp** nói chung **không bằng** **trung vị sau trừ trung vị trước**. Ví dụ phụ với năm cặp `trước = [10,20,30,40,50]` và `sau = [11,21,40,30,49]`: trung vị sai khác `[+1,+1,+10,-10,-1]` là **+1**, nhưng trung vị sau (30) trừ trung vị trước (30) bằng **0**. Khi estimand là thay đổi điển hình **trong từng đơn vị**, phải tạo cột \(D_i\) trước rồi mới tính.

### 6.1. Sign test: kiểm tra hướng của các sai khác

Nếu mỗi sai khác không bằng 0 có dấu dương/âm theo một thử nghiệm Bernoulli độc lập dưới giả thuyết không:

\[
H_0:P(D<0)=P(D>0)=0{,}5.
\]

Khi phân phối sai khác **liên tục** và không có khối lượng tại 0, điều kiện này phù hợp với giả thuyết trung vị sai khác bằng 0. Với **8/8 sai khác âm**, p-value **hai phía exact** là:

\[
p=2\left(\frac12\right)^8
=\frac{2}{256}
=\boxed{0{,}0078125}.
\]

Sign test chỉ dùng **dấu** của sai khác, bỏ qua độ lớn; vì vậy ít nhạy với các giá trị cực lớn nhưng cũng có thể mất thông tin và giảm power. Nếu có \(D_i=0\), phải công bố quy tắc xử lý ties bằng 0; thường số cặp có sai khác khác 0 là mẫu số của phép thử, và diễn giải phải theo quy tắc đó.

### 6.2. Wilcoxon signed-rank: dùng cả thứ hạng độ lớn sai khác

Wilcoxon signed-rank lấy **giá trị tuyệt đối** của sai khác, xếp hạng và xem tổng thứ hạng mang dấu. Khi dùng để suy luận về **vị trí trung tâm** (đặc biệt pseudomedian hoặc tâm phân phối), cần điều kiện **phân phối sai khác đối xứng** quanh tâm giả định; nó **không phải một kiểm định trung vị ghép cặp hoàn toàn không điều kiện**.

Khác biệt then chốt:

| Khía cạnh | Sign test | Wilcoxon signed-rank |
| --- | --- | --- |
| Dùng thông tin | Dấu của sai khác | Dấu **và thứ hạng** \(|D_i|\) |
| Câu hỏi cốt lõi | Xác suất tăng/giảm có cân bằng? | Phân phối sai khác có tâm khác 0 dưới điều kiện phù hợp? |
| Giả định quan trọng | Các cặp độc lập; dấu dưới \(H_0\) cân bằng | Các cặp độc lập; **đối xứng sai khác** khi diễn giải như kiểm định vị trí |
| Giá trị bằng 0 | Cần quy tắc loại/giữ | Kết quả phụ thuộc `zero_method`, cách xếp hạng và ties |
| Giá trị cực lớn | Chỉ quan tâm dấu | Quan tâm thứ hạng độ lớn, không dùng trực tiếp khoảng cách |

**Không dùng Mann–Whitney** cho bảng ghép cặp này, vì mất liên kết giữa số trước và sau của **cùng đội**. Cũng không lấy mẫu số là số ticket nếu đơn vị đánh giá thực sự là đội vận hành.

### 6.3. Cẩn thận với thời gian và thay đổi ngoại lai

Một so sánh trước–sau có thể phản ánh mùa vụ, thay đổi nhân sự hoặc độ phức tạp ticket, không chỉ tác động của quy trình. P-value nhỏ từ sign test **không tự chứng minh tác động nhân quả**. Nếu dữ liệu là chuỗi tuần trong cùng đội, các kỳ có thể tự tương quan; cần thiết kế, nhóm đối chứng hoặc phương pháp chuỗi thời gian phù hợp trước khi khẳng định nguyên nhân.

## 7. Hơn hai nhóm độc lập: Kruskal–Wallis

Nếu có **ba phương án** được thử trên **ba tập ticket độc lập**, một lựa chọn dùng thứ hạng là **Kruskal–Wallis**. Phép kiểm định thường xét giả thuyết không rằng **các nhóm đến từ cùng một phân phối**, dưới các giả định độc lập và quy trình mẫu phù hợp.

Ví dụ riêng có ba nhóm:

| Nhóm | Thời gian (phút, 10 quan sát/nhóm) | Median |
| --- | --- | ---: |
| Cũ | 10, 12, 14, 15, 16, 18, 20, 22, 24, 50 | 17,0 |
| Mới | 8, 9, 10, 11, 12, 13, 14, 15, 16, 18 | 12,5 |
| Quy trình C | 9, 10, 11, 12, 12, 13, 14, 14, 15, 16 | 12,5 |

Kruskal–Wallis có thể phát hiện rằng **không phải cả ba phân phối đều giống nhau**, nhưng khi bác bỏ \(H_0\):

- **Không xác định ngay cặp nhóm nào khác nhau.**
- **Không tự chứng minh ba trung vị khác nhau**, nhất là khi các nhóm khác hình dạng hoặc độ phân tán.
- **Không nói tác động lớn bao nhiêu phút**.

Nếu cần so từng cặp, hãy xác định trước các cặp quan trọng và dùng kiểm định hậu nghiệm thích hợp như **Dunn** với hiệu chỉnh **Holm** hoặc phương pháp được thiết kế cho câu hỏi nghiên cứu. Việc chạy nhiều Mann–Whitney từng cặp rồi báo p-value chưa hiệu chỉnh dễ làm tăng tỷ lệ phát hiện giả.

Với dữ liệu có rất nhiều ties, cần xem cách phần mềm **hiệu chỉnh ties** và hiệu lực của xấp xỉ. Nếu mỗi nhóm chỉ có vài quan sát, một p-value xấp xỉ nhỏ không chứng minh nhóm đó ổn định qua thời gian.

## 8. Hơn hai điều kiện trên cùng đơn vị: Friedman

Nếu **cùng sáu đội** đều được đo dưới **ba giai đoạn/quy trình**, dữ liệu có cấu trúc **theo khối (*blocks*)**. **Friedman test** dùng thứ hạng **bên trong từng khối**:

| Đội | Trước | Phương án A | Phương án B |
| --- | ---: | ---: | ---: |
| 1 | 20 | 19 | 17 |
| 2 | 25 | 23 | 22 |
| 3 | 18 | 17 | 15 |
| 4 | 24 | 24 | 20 |
| 5 | 22 | 21 | 19 |
| 6 | 30 | 28 | 26 |

Ở đây **một đội là một block**, mỗi đội có đủ **ba điều kiện**. Friedman kiểm tra khác biệt về thứ hạng các điều kiện trong các khối; với dữ liệu có thứ tự thời gian, kết quả còn có thể bị **carryover, học hỏi, mùa vụ hoặc thay đổi vận hành** nếu thiết kế không kiểm soát.

Không thay Friedman bằng Kruskal–Wallis trên 18 số như thể 18 phép đo là độc lập. Nếu phép kiểm định tổng có tín hiệu khác biệt, bước so sánh cặp sau đó cần **giữ cấu trúc ghép cặp** và điều chỉnh **đa kiểm định**.

Khi số liệu có **thiếu một điều kiện tại một đội**, không tự điền 0 hay xóa một cách tùy tiện. Kiểm tra thiết kế và cơ chế thiếu, sau đó chọn phương pháp xử lý lặp đo/thiếu dữ liệu phù hợp thay vì ép dữ liệu vào hàm Friedman.

## 9. Nếu mục tiêu không phải vị trí: chọn họ kiểm định khác

Không phải mọi khác biệt phân phối đều là “trung bình hay trung vị”:

| Dữ liệu và estimand | Kiểm định/phương pháp có thể cân nhắc | Giới hạn cần nêu |
| --- | --- | --- |
| **Hai phân phối liên tục độc lập** có khác nhau ở đâu đó? | Two-sample Kolmogorov–Smirnov (*KS*). | Nhạy với cả vị trí, độ phân tán, hình dạng; giả định liên tục cho cách tính p thông thường. |
| **Hai phân phối rời rạc có nhiều ties** | Thống kê khoảng cách/phân phối với quy trình hoán vị thích hợp; phương pháp cho dữ liệu rời rạc. | Không tin mù quáng p-value KS dành cho dữ liệu liên tục khi có nhiều ties. |
| **Hai nhóm Có/Không với số sự kiện nhỏ** | **Fisher exact** cho bảng 2×2 phù hợp, hoặc kiểm định tỷ lệ/chi-square khi điều kiện thỏa. | Estimand là tỷ lệ, risk difference/RR/OR; không phải chênh trung vị. |
| **Điểm Likert 1–5** | Thống kê tỷ lệ theo mức; Mann–Whitney nếu mục tiêu thứ tự, mô hình ordinal nếu cần điều chỉnh. | Trung vị giống nhau không có nghĩa phân phối giống nhau; ties rất nhiều. |
| **Trung bình của KPI lệch** | Welch, bootstrap theo đơn vị độc lập, hoặc permutation được thiết kế đúng null/estimand. | Không bỏ trung bình nếu đó là KPI; kiểm tra phương sai khác nhau và cỡ mẫu. |
| **Tỷ lệ sống sót/thời gian đến sự kiện có censoring** | Phương pháp survival như Kaplan–Meier/log-rank hoặc mô hình phù hợp. | Không chỉ dùng thời gian của các trường hợp đã hoàn tất. |

**KS** kiểm tra khác biệt của **hàm phân phối tích lũy**; nó không đưa ra số phút tiết kiệm trực tiếp. **Fisher exact** thuộc phương pháp kiểm định cho bảng phân loại, không phải một phiên bản Mann–Whitney. Với số liệu phân loại có **đếm nhiều lần trên cùng người**, cần tính đến ghép cặp/cụm thay vì mặc định bảng độc lập.

## 10. Permutation test: linh hoạt về thống kê, không linh hoạt về giả định

Một **permutation test** có thể dùng thống kê do người phân tích lựa chọn, ví dụ:

\[
T_{\mathrm{obs}}=\overline X_{\mathrm{mới}}
-\overline X_{\mathrm{cũ}}
=12{,}6-20{,}1
=\boxed{-7{,}5\text{ phút}}.
\]

Ý tưởng: nếu **nhãn hai nhóm có thể hoán đổi dưới \(H_0\)** theo thiết kế hoặc giả thuyết phù hợp, ta tráo ngẫu nhiên nhãn nhiều lần, tính lại \(T\), rồi xem thống kê thực tế cực đoan thế nào trong phân phối hoán vị.

Trong ví dụ, có 20 giá trị và chia thành hai nhóm 10,10. Hoán vị **nhãn nhóm giữa 20 yêu cầu độc lập**, không tráo giá trị thời gian trong cùng một yêu cầu. Nếu là **dữ liệu ghép cặp**, cách hoán vị phải **giữ cấu trúc cặp** (chẳng hạn đổi nhãn trong từng cặp dưới sharp null phù hợp), không gom toàn bộ quan sát rồi tráo tùy ý.

### 10.1. Chọn thống kê có nghĩa với mục tiêu

- Muốn kiểm tra thay đổi **mean**: dùng chênh trung bình.
- Muốn mô tả **median**: dùng chênh trung vị và suy luận phù hợp.
- Muốn thấy khác biệt **phân phối**: chọn thống kê khoảng cách phân phối.
- Muốn đo **xu hướng nhanh hơn**: dùng thống kê thứ hạng hoặc xác suất ưu thế.

**Cảnh báo:** permutation test dùng **chênh trung vị** với cách hoán đổi nhãn thông thường **không tự bảo đảm một phép kiểm định chỉ giả thuyết “trung vị bằng nhau”** nếu các phân phối khác phương sai/hình dạng. Tương tự, permutation test không studentize cho **chênh mean** có thể không giữ mức kiểm định như mong muốn dưới giả thuyết chỉ **mean bằng nhau** khi phương sai khác nhau và cỡ mẫu không cân đối. Có thể cần **Welch/studentized permutation** hoặc phương pháp robust phù hợp.

### 10.2. p-value hoán vị mô phỏng

Nếu lấy **B** hoán vị ngẫu nhiên, một cách ước lượng p-value hai phía tránh báo 0 khi số lần lặp hữu hạn là:

\[
\hat p=\frac{1+\#\{|T_b|\ge|T_{\mathrm{obs}}|\}}{B+1}.
\]

Con số **B lớn hơn** làm giảm sai số Monte Carlo của p-value mô phỏng, **không chữa được** giả định hoán vị không hợp lệ. Chỉ báo p-value mà không ghi thống kê, đơn vị và nhóm so sánh sẽ khó phục vụ quyết định kinh doanh.

## 11. Bootstrap và khoảng tin cậy phải đi cùng *estimand*

Một báo cáo đủ rõ nên có **ước lượng theo đơn vị nghiệp vụ + khoảng tin cậy + p-value của câu hỏi thích hợp** nếu cần kiểm định.

| Estimand chính | Ước lượng điểm từ ví dụ | Khoảng bất định phù hợp để xem xét |
| --- | --- | --- |
| Chênh **mean**, mới − cũ | **−7,5 phút** | Welch CI; hoặc bootstrap theo nhóm nếu giả định và quy trình thích hợp. |
| Chênh **median**, mới − cũ | **−4,5 phút** | Bootstrap hai nhóm riêng; CI lượng tử hoặc quantile regression phù hợp. |
| Ưu thế **cũ lâu hơn mới** | **0,79** có tính ties | CI cho probability of superiority, có xét ties và thiết kế. |
| Trung vị **sai khác sau−trước theo đội** | **−1,5 phút** | Khoảng cho sai khác theo cặp, bootstrap các cặp nếu điều kiện phù hợp. |

**Không dùng CI cho chênh mean để gắn nhãn CI cho chênh median**, và không báo khoảng của \(\theta\) bằng **phút**. Nếu quy trình bootstrap sai đơn vị độc lập — chẳng hạn rút riêng từng lần đo trước và sau của cùng đội — ước lượng bất định sẽ bỏ qua cấu trúc cặp.

### 11.1. Độ lớn tác động phải gắn với ngưỡng thực dụng

Giả sử nhóm vận hành đặt mục tiêu trước là **giảm ít nhất 3 phút ở trung vị** so với quy trình cũ. Kết quả điểm **−4,5 phút** đạt mục tiêu, nhưng chỉ có **10 yêu cầu mỗi nhóm**. Nếu khoảng tin cậy cho chênh trung vị vẫn chứa các mức như **−1 phút**, chưa thể kết luận dữ liệu đã xác nhận **mức cải thiện tối thiểu 3 phút** ở độ tin cậy đang xét.

Không thay ngưỡng **giảm 3 phút** bằng việc kiểm định **có khác 0 không**. Một tác động rất nhỏ vẫn có thể đáng kể thống kê ở mẫu lớn, còn tác động kinh doanh lớn có thể chưa đủ chính xác khi mẫu nhỏ.

### 11.2. Bootstrap không chữa thiên lệch chọn mẫu

Nếu chỉ đo ticket đã hoàn tất và bỏ ticket đang mở, bootstrap chính bảng đã lọc sẽ chỉ ước lượng biến động **trong tập ticket đã hoàn tất**, không sửa được **selection bias**. Nếu cùng khách tạo nhiều ticket, bootstrap từng ticket độc lập có thể cho CI quá hẹp; cần lấy mẫu lại theo **khách/đội/cụm** hoặc theo thiết kế phù hợp.

Trong mẫu 10 quan sát mỗi nhóm, khoảng percentile có thể rời rạc và kém ổn định; báo cáo nên ghi **mức độ thăm dò**, không suy kết luận quá chắc chắn.

## 12. Mã Python/SciPy: hai nhóm độc lập và hiệu ứng thứ tự

Ví dụ mã sau tự chứa dữ liệu từ mục 3. Cần **NumPy, pandas và SciPy**; không cần tải dữ liệu. Mỗi khối mã tiếp theo có thể chạy sau khối tạo biến nếu dùng chung phiên Python.

~~~python
import numpy as np
import pandas as pd
from scipy import stats

old = np.array([10, 12, 14, 15, 16, 18, 20, 22, 24, 50],
               dtype=float)
new = np.array([8, 9, 10, 11, 12, 13, 14, 15, 16, 18],
               dtype=float)

assert old.size == new.size == 10
assert np.isfinite(old).all() and np.isfinite(new).all()
assert np.all(old >= 0) and np.all(new >= 0)
assert np.isclose(old.sum(), 201)
assert np.isclose(new.sum(), 126)

mean_delta = new.mean() - old.mean()
median_delta = np.median(new) - np.median(old)

assert np.isclose(old.mean(), 20.1)
assert np.isclose(new.mean(), 12.6)
assert np.isclose(mean_delta, -7.5)
assert np.isclose(np.median(old), 17)
assert np.isclose(np.median(new), 12.5)
assert np.isclose(median_delta, -4.5)

# Mỗi phần tử là old_i - new_j (10 x 10 so sánh chéo).
pairwise = old[:, None] - new[None, :]
wins = int((pairwise > 0).sum())
ties = int((pairwise == 0).sum())
losses = int((pairwise < 0).sum())

theta = (wins + 0.5 * ties) / pairwise.size
cliffs_delta = (wins - losses) / pairwise.size

assert (wins, ties, losses) == (76, 6, 18)
assert np.isclose(theta, 0.79)
assert np.isclose(cliffs_delta, 0.58)

# So hai phân phối độc lập bằng rank; có ties nên ghi rõ method.
mw = stats.mannwhitneyu(
    old, new,
    alternative="two-sided",
    method="asymptotic",
)
assert np.isclose(mw.statistic, 79)

print("Mean delta (new-old):", mean_delta)
print("Median delta (new-old):", median_delta)
print("Probability superiority old>new, half ties:", theta)
print("Mann-Whitney U, p-value:", mw.statistic, mw.pvalue)
~~~

**Chú ý quan trọng:** p-value từ `mannwhitneyu()` kiểm tra giả thuyết phù hợp với phép kiểm định đã chọn, **không phải p-value của chênh trung vị −4,5 phút**. Khi diễn giải \(\theta\), cần báo rõ **định hướng cũ > mới**, và tính ties là **0,5**.

### 12.1. Bootstrap hai nhóm độc lập, giữ nguyên *n*

~~~python
rng = np.random.default_rng(2026)
B = 20_000

old_boot = old[
    rng.integers(0, old.size, size=(B, old.size))
]
new_boot = new[
    rng.integers(0, new.size, size=(B, new.size))
]

boot_median_delta = (
    np.median(new_boot, axis=1)
    - np.median(old_boot, axis=1)
)
ci_median = np.quantile(
    boot_median_delta, [0.025, 0.975]
)

boot_mean_delta = (
    new_boot.mean(axis=1) - old_boot.mean(axis=1)
)
ci_mean = np.quantile(boot_mean_delta, [0.025, 0.975])

assert boot_median_delta.shape == (B,)
assert boot_mean_delta.shape == (B,)
assert ci_median[0] <= ci_median[1]

print("Median delta point (phut):", median_delta)
print("Bootstrap percentile CI median (tham khao):", ci_median)
print("Mean delta point (phut):", mean_delta)
print("Bootstrap percentile CI mean (tham khao):", ci_mean)
~~~

Khoảng này chỉ là **bootstrap percentile tham khảo với n=10/nhóm**. Không đưa ra một số CI cố định trong phần lý thuyết vì kết quả mô phỏng phụ thuộc seed, cách lấy lại mẫu và phương pháp dựng khoảng; cũng không tuyên bố nó có độ bao phủ đúng 95% mà chưa thẩm định điều kiện.

### 12.2. Permutation test mô phỏng trên chênh *mean*

~~~python
# Dưới null phân phối giống nhau/nhãn có thể hoán đổi.
pooled = np.concatenate([old, new])
observed_stat = new.mean() - old.mean()

rng = np.random.default_rng(2027)
B_perm = 20_000
permuted_stats = np.empty(B_perm)

for b in range(B_perm):
    shuffled = rng.permutation(pooled)
    perm_old = shuffled[:old.size]
    perm_new = shuffled[old.size:]
    permuted_stats[b] = perm_new.mean() - perm_old.mean()

extreme = np.count_nonzero(
    np.abs(permuted_stats) >= abs(observed_stat)
)
p_perm = (1 + extreme) / (B_perm + 1)

assert 0 < p_perm <= 1
print("Observed mean delta:", observed_stat)
print("Permutation p-value two-sided:", p_perm)
~~~

Điều kiện **hoán đổi nhãn dưới null** phải đến từ thiết kế/giả thuyết thích hợp. Mã này không tự tạo CI cho chênh trung vị, và không phải phép kiểm định vạn năng cho “mean bằng nhau nhưng phân phối khác nhau”.

## 13. Mã Python: ghép cặp, nhiều nhóm và bảng nhị phân

### 13.1. Ghép cặp trước–sau

~~~python
import numpy as np
from scipy import stats

before = np.array([12, 15, 17, 18, 20, 22, 25, 27],
                  dtype=float)
after = np.array([10, 14, 14, 16, 19, 20, 24, 26],
                 dtype=float)
delta = after - before

assert len(delta) == 8
np.testing.assert_array_equal(
    delta, [-2, -1, -3, -2, -1, -2, -1, -1]
)
assert np.median(delta) == -1.5

nonzero = delta[delta != 0]
sign = stats.binomtest(
    k=int((nonzero < 0).sum()),
    n=len(nonzero),
    p=0.5,
    alternative="two-sided",
)
assert np.isclose(sign.pvalue, 0.0078125)

# Wilcoxon dùng thứ hạng độ lớn sai khác; ties cần diễn giải.
signed_rank = stats.wilcoxon(
    delta,
    alternative="two-sided",
    zero_method="wilcox",
    method="auto",
)
print("Paired median delta:", np.median(delta))
print("Sign test p-value:", sign.pvalue)
print("Wilcoxon signed-rank p-value:", signed_rank.pvalue)
~~~

Ở đây có nhiều sai khác \(|D|=1,2\), nên **ties trong độ lớn** cần được lưu ý khi đọc p-value của Wilcoxon. `method="auto"` giao lựa chọn cách tính cho phiên bản SciPy; không mặc định kết quả luôn là exact không điều kiện. **Không dùng số đội n=8 như 8.000 ticket độc lập** chỉ vì mỗi đội xử lý nhiều ticket.

### 13.2. Ba nhóm độc lập và ba điều kiện ghép khối

~~~python
third = np.array([9, 10, 11, 12, 12, 13, 14, 14, 15, 16],
                 dtype=float)
assert np.median(third) == 12.5

# Ba nhóm ticket ĐỘC LẬP:
kw = stats.kruskal(old, new, third)
print("Kruskal-Wallis H, p:", kw.statistic, kw.pvalue)

# Sáu đội đo đủ ba điều kiện: theo KHỐI, không độc lập giữa cột.
base = np.array([20, 25, 18, 24, 22, 30], dtype=float)
method_a = np.array([19, 23, 17, 24, 21, 28], dtype=float)
method_b = np.array([17, 22, 15, 20, 19, 26], dtype=float)

friedman = stats.friedmanchisquare(
    base, method_a, method_b
)
print("Friedman statistic, p:", friedman.statistic, friedman.pvalue)

# Tình huống PHÂN LOẠI ĐỘC LẬP, không cộng vào dữ liệu thời gian:
# control: 12 chuyển đổi / 100; treatment: 6 / 100.
binary = np.array([[12, 88], [6, 94]])
odds_ratio, fisher_p = stats.fisher_exact(
    binary, alternative="two-sided"
)
print("Fisher exact OR, p:", odds_ratio, fisher_p)
~~~

Kết quả Kruskal–Wallis **không tự chỉ ra nhóm nào khác**; kết quả Friedman **không tự chỉ ra cặp điều kiện nào khác**. Nếu dự định so từng cặp, phải kiểm soát số phép kiểm định và dùng đúng phép kiểm định **độc lập hoặc ghép cặp** ở bước hậu nghiệm.

### 13.3. Minh họa hiệu chỉnh Holm cho nhiều phép so

Một cách minh bạch khi có ba so sánh cặp **được quyết định trước** trong ví dụ độc lập là thu p-value rồi dùng phương pháp **Holm**. Đoạn mã dưới chỉ minh họa cơ chế điều chỉnh; với Kruskal–Wallis, quy trình hậu nghiệm **Dunn có điều chỉnh Holm** thường phù hợp hơn nếu cần suy luận trên cùng hệ thống thứ hạng tổng.

~~~python
from itertools import combinations

groups = {"old": old, "new": new, "third": third}
comparisons = []

for (name_a, arr_a), (name_b, arr_b) in combinations(
    groups.items(), 2
):
    result = stats.mannwhitneyu(
        arr_a, arr_b, alternative="two-sided",
        method="asymptotic"
    )
    comparisons.append((name_a, name_b, result.pvalue))

pvals = np.array([p for _, _, p in comparisons], dtype=float)
m = len(pvals)
ranked = np.argsort(pvals)
holm = np.empty(m, dtype=float)
running_max = 0.0

for order, idx in enumerate(ranked):
    candidate = min(1.0, (m - order) * pvals[idx])
    running_max = max(running_max, candidate)
    holm[idx] = running_max

for (a, b, raw_p), adj_p in zip(comparisons, holm):
    print(a, "vs", b, "raw p=", raw_p, "Holm=", adj_p)

assert len(comparisons) == 3
assert (holm >= pvals - 1e-12).all()
assert (holm <= 1).all()
~~~

Số phép thử phải xét toàn bộ **họ giả thuyết (*family*)** đã định nghĩa; không chỉ điều chỉnh trên những cặp đã có kết quả nhỏ sau khi xem số liệu. Hiệu chỉnh p-value **không thay thế** việc báo kích thước mẫu, độ lớn tác động và khoảng tin cậy.

## 14. Quy trình thực tế: từ câu hỏi đến phép kiểm định

Trước khi chạy một dòng `scipy.stats`, có thể theo các bước:

1. **Định nghĩa KPI:** “thời gian hoàn tất ticket” có tính cả ticket chưa hoàn tất không? Đơn vị phút, ngày, điểm đánh giá hay Có/Không?
2. **Chốt đơn vị phân tích:** ticket, khách, đội hay cửa hàng? Có nhiều dòng trên cùng đơn vị không?
3. **Chốt estimand:** mean, median, median paired difference, xác suất ưu thế, tỷ lệ hoặc khác biệt toàn phân phối?
4. **Chốt hướng:** cải thiện nghĩa là thời gian **giảm**, tỷ lệ chuyển đổi **tăng**, chi phí **giảm** hay phân phối thay đổi?
5. **Kiểm tra thiết kế:** độc lập, ghép cặp, lặp theo khối, phân tầng, cụm hoặc chuỗi thời gian? Có ngẫu nhiên hóa không?
6. **Khám phá dữ liệu:** số quan sát, missing, ties, ngoại lệ, skew, cỡ mẫu và sự cân đối giữa nhóm; bảo đảm không tự xóa sự kiện thật.
7. **Chọn kiểm định theo null và estimand:** đọc ý nghĩa chính thức của \(H_0\), điều kiện phương pháp và cách tính p-value.
8. **Báo độ lớn tác động và bất định:** ưu tiên giá trị **theo đơn vị nghiệp vụ**, thêm thước đo thứ hạng nếu liên quan.
9. **Kiểm tra độ nhạy:** ngoại lệ có thật, cách xử lý missing, nhiều kiểm định, cỡ mẫu hữu hiệu và giả định mô hình.
10. **Nêu giới hạn nhân quả:** kết quả so sánh khác biệt không tự xác định **nguyên nhân** nếu không có thiết kế và giả định nhân quả phù hợp.

### 14.1. Ma trận chọn nhanh

| Thiết kế | Hai điều kiện | Từ ba điều kiện trở lên |
| --- | --- | --- |
| **Các nhóm độc lập, muốn so thứ hạng/phân phối vị trí** | Mann–Whitney U; cân nhắc Brunner–Munzel cho mục tiêu ưu thế dưới phân phối khác hình dạng. | Kruskal–Wallis + hậu nghiệm có hiệu chỉnh nếu cần. |
| **Cùng đơn vị đo lặp lại / ghép cặp** | Sign test cho dấu; Wilcoxon signed-rank cho tâm sai khác khi đối xứng phù hợp. | Friedman với khối hoàn chỉnh và điều kiện thiết kế phù hợp. |
| **Muốn so mean** | Welch; bootstrap/permutation thích hợp dưới điều kiện liên quan. | Welch ANOVA hoặc phương pháp robust/hoán vị phù hợp với mean. |
| **Muốn so tỷ lệ phân loại** | Kiểm định tỷ lệ/Fisher/chi-square theo bảng và thiết kế. | Chi-square hoặc mô hình phân loại theo thiết kế; nếu lặp cặp có phương pháp khác. |
| **Có censoring thời gian đến sự kiện** | Phương pháp survival, không chỉ MW cho quan sát đã hoàn thành. | Phương pháp survival hoặc mô hình phân tầng/phụ thuộc tương ứng. |

Không dùng bảng này như “một hàm cho mọi dữ liệu” vì giả định chi tiết còn phụ thuộc **số nhóm, phân phối, thiết kế, cỡ mẫu và mục tiêu**.

## 15. Những sai lầm thường gặp

1. **“Dữ liệu không chuẩn thì bắt buộc dùng Mann–Whitney.”** Sai: điều quyết định là estimand, thiết kế và giả định; Welch vẫn có thể phù hợp với mean trên dữ liệu lệch có cỡ mẫu đủ.
2. **“Mann–Whitney luôn kiểm định hai median.”** Sai tổng quát, nhất là khi hình dạng/độ phân tán khác nhau.
3. **“Wilcoxon rank-sum và signed-rank là cùng một phép kiểm định.”** Không: rank-sum dành cho hai nhóm độc lập; signed-rank dành cho sai khác ghép cặp.
4. **“Tôi xếp hai mảng cạnh nhau nên đó là dữ liệu cặp.”** Không: cặp phải được xác định từ cùng đơn vị theo thiết kế, không bởi vị trí dòng.
5. **“Có p-value nhỏ thì tiết kiệm được nhiều phút.”** p-value không có đơn vị; cần báo chênh phút và CI.
6. **“Kiểm định nhiều nhóm có p nhỏ chứng minh mọi cặp khác.”** Không: Kruskal–Wallis/Friedman chỉ cho kết luận tổng quát; cần hậu nghiệm có kiểm soát.
7. **“Permutation không cần điều kiện gì.”** Sai: phải có **exchangeability dưới null** hoặc thiết kế ngẫu nhiên hóa phù hợp.
8. **“Bootstrap từng dòng luôn đúng.”** Sai khi cùng người/đội có nhiều dòng hoặc quan sát có phụ thuộc.
9. **“Giá trị bằng nhau cứ bỏ.”** Ties chứa thông tin và ảnh hưởng phương pháp, SE, p-value; chỉ xử lý theo quy tắc đã nêu.
10. **“Loại ticket mất 50 phút để phân phối đẹp hơn.”** Có thể che trường hợp kinh doanh thật; chỉ loại khi có bằng chứng và chính sách xử lý dữ liệu.
11. **“Trung vị sau trừ trung vị trước luôn bằng trung vị của sai khác.”** Không đúng nói chung cho cặp.
12. **“Trung vị khác là do tính năng.”** Kiểm định trên dữ liệu quan sát không chứng minh nhân quả nếu còn confounding, chọn mẫu, không phản hồi hoặc biến động thời gian.

## 16. Bài tập vận dụng

Sử dụng **đúng bộ dữ liệu cũ/mới ở mục 3** cho bài 1–6, bộ dữ liệu ghép cặp ở mục 6 cho bài 7–9, và các tình huống khác được nói rõ cho bài sau. Tách đề khỏi phần tự đối chiếu.

1. Xác định **đơn vị quan sát**, kiểu thiết kế và estimand nếu câu hỏi là “quy trình mới giảm **trung vị thời gian** bao nhiêu phút?”.
2. Tính **mean, median** của hai quy trình và chênh lệch **mới − cũ**. Hai chênh lệch có bằng nhau không? Vì sao?
3. Có bao nhiêu so sánh chéo nhóm; bao nhiêu cặp cũ lâu hơn, bằng nhau, cũ nhanh hơn? Tính \(U_C\), \(\widehat\theta\) và Cliff's delta theo hướng cũ so mới.
4. Nếu p-value Mann–Whitney hai phía nhỏ hơn 0,05, có được viết “chênh median khác 0 với p dưới 0,05” khi phân phối hai nhóm có hình dạng khác nhau không? Tại sao?
5. Nếu mục tiêu kinh doanh là **giảm ít nhất 3 phút trung vị**, ước lượng điểm **−4,5 phút** đã đủ để xác nhận chắc chắn đáp ứng mục tiêu chưa? Cần thông tin nào?
6. Vì sao không nên loại quan sát cũ **50 phút** chỉ để kiểm định có p-value nhỏ hơn? Nếu nhiều ticket chưa hoàn tất, cần nghĩ tới loại phân tích gì?
7. Trong tám cặp đội ở mục 6, tính các sai khác **sau − trước** và trung vị sai khác. Dữ liệu này nên phân tích bằng Mann–Whitney hay phương pháp cho cặp?
8. Với **8/8 sai khác âm**, hãy tính p-value **hai phía exact** của sign test dưới giả thuyết xác suất âm/dương là 1/2.
9. Giải thích tại sao Wilcoxon signed-rank cần xem xét **đối xứng phân phối sai khác** khi diễn giải kết quả như kiểm định vị trí trung tâm. Khác sign test ở chỗ nào?
10. Có **ba nhóm ticket độc lập**, mỗi nhóm có 10 quan sát. Nên xem kiểm định nào để hỏi “ba phân phối có giống nhau không”? Sau khi bác bỏ, có thể chỉ ra cặp khác nhau ngay không?
11. **Cùng sáu đội** được đo ở ba điều kiện. Vì sao Friedman hợp lý hơn Kruskal–Wallis? Nếu có dữ liệu của một đội thiếu một điều kiện, cần làm gì trước?
12. Một KPI là **Có/Không chuyển đổi**, nhóm C có 12/100 và nhóm T có 6/100. Vì sao dùng Fisher exact/kiểm định tỷ lệ thay vì Mann–Whitney chỉ vì số 0,1 không chuẩn?
13. Phân biệt **permutation test của chênh mean** và **bootstrap CI chênh median**: mỗi phép rút lại/hoán vị từ đâu và phục vụ câu hỏi nào?
14. Một người có 30 ticket, những người khác có một ticket. Vì sao số dòng không bằng số quan sát độc lập và điều đó ảnh hưởng thế nào đến p-value/CI?
15. Viết một đoạn tóm tắt tối đa bốn câu cho quản lý nêu **độ lớn chênh trung vị, ưu thế thứ tự, sự bất định và hạn chế suy luận** của dữ liệu A/B.

### Tự đối chiếu

1. Đơn vị là **yêu cầu hỗ trợ**; hai nhóm **độc lập** theo giả định. Estimand là \(\operatorname{median}(T)-\operatorname{median}(C)\), đơn vị **phút**.
2. Cũ **mean 20,1**, **median 17,0**; mới **mean 12,6**, **median 12,5**. Chênh mean **−7,5 phút**, chênh median **−4,5 phút**. Giá trị cũ **50 phút** kéo mean nhạy hơn median.
3. Có **100 cặp chéo nhóm**: cũ lâu hơn **76**, bằng nhau **6**, cũ nhanh hơn **18**. \(U_C=76+6/2=\mathbf{79}\), \(\widehat\theta=79/100=\mathbf{0,79}\); Cliff's delta \(=(76-18)/100=\mathbf{0,58}\).
4. **Không.** Mann–Whitney dựa trên thứ hạng và giả thuyết phân phối; muốn diễn giải thuần chênh median cần giả định/ phương pháp phù hợp với estimand, không suy trực tiếp từ p-value rank.
5. **Chưa.** Điểm −4,5 phút vượt mục tiêu giảm 3 phút, nhưng cần **CI của chênh median** và kiểm tra dữ liệu/thiết kế. Nếu khoảng còn chứa những mức cải thiện nhỏ hơn 3 phút, chưa xác nhận đủ mục tiêu theo tiêu chuẩn đó.
6. Không xóa một quan sát **hợp lệ** chỉ vì cực lớn: đó có thể là rủi ro kinh doanh thật và xóa sau khi xem số liệu gây thiên lệch. Nếu có ticket **chưa hoàn tất**, cần đánh giá **censoring** và phương pháp survival phù hợp.
7. Sai khác \([-2,-1,-3,-2,-1,-2,-1,-1]\), trung vị **−1,5 phút**. Đây là **cặp theo đội**, nên xem sign test hoặc Wilcoxon signed-rank với giả định phù hợp, không dùng Mann–Whitney độc lập.
8. \(p=2(1/2)^8=2/256=\mathbf{0,0078125}\), hai phía dưới giả thuyết dấu cân bằng và cặp độc lập.
9. Wilcoxon signed-rank dùng **dấu và thứ hạng độ lớn sai khác**, còn sign test chỉ dùng **dấu**. Diễn giải signed-rank như kiểm định vị trí cần xem **đối xứng**; nhiều ties hoặc zero cần quy tắc xử lý riêng.
10. Xem **Kruskal–Wallis**, với giả định các nhóm độc lập. Nếu bác bỏ giả thuyết không, cần **hậu nghiệm/cặp được xác định trước** có hiệu chỉnh đa kiểm định; không biết ngay cặp nào khác.
11. Vì ba lần đo trong mỗi đội **phụ thuộc theo block**; Friedman giữ cấu trúc đội. Nếu thiếu điều kiện cần kiểm tra cơ chế thiếu và chọn phương pháp hợp lệ, không tự điền 0 hoặc làm như ba mẫu độc lập.
12. Dữ liệu mục tiêu là **tỷ lệ/odds của biến nhị phân**; Fisher exact cho bảng 2×2 phù hợp, hoặc kiểm định tỷ lệ/chi-square theo giả định. Không chọn rank test chỉ vì nhị phân không có hình chuông.
13. **Permutation** hoán đổi nhãn dưới một \(H_0\) có exchangeability để kiểm tra thống kê (ví dụ mean delta); **bootstrap** rút có hoàn lại **trong từng nhóm** để ước lượng bất định của chênh median. Chúng không tự kiểm tra cùng một giả thuyết.
14. Ticket của cùng một người có thể **tương quan**; dùng từng ticket như đơn vị độc lập có thể làm **SE quá nhỏ** và CI quá hẹp. Cần thống nhất grain hoặc xử lý **cụm người dùng** trong suy luận.
15. Ví dụ: “Trong dữ liệu A/B giả định, trung vị thời gian xử lý của quy trình mới **12,5 phút** so với **17 phút** ở quy trình cũ, chênh **−4,5 phút**. Ưu thế thứ tự có tính nửa điểm khi hòa cho thấy **79%** theo hướng ticket cũ lâu hơn ticket mới. Vì mỗi nhóm chỉ có **10 yêu cầu** và phân phối có giá trị lớn/ties, cần khoảng tin cậy phù hợp cùng xác minh thiết kế trước khi kết luận mức giảm ổn định. Một p-value thứ hạng không tự chứng minh chênh trung vị hoặc nguyên nhân của thay đổi.”

## Ghi nhớ

**Chọn kiểm định phi tham số theo đại lượng muốn so sánh và cấu trúc lấy mẫu, không theo một nhãn “dữ liệu không chuẩn”.** Hai nhóm độc lập có thể cần Mann–Whitney cho **xu hướng thứ tự**, nhưng chênh trung vị phải được **ước lượng và suy luận riêng**; hai lần đo trên cùng đơn vị phải giữ **ghép cặp** khi chọn sign test/Wilcoxon signed-rank; nhiều nhóm độc lập dùng họ Kruskal–Wallis, còn nhiều điều kiện lặp theo khối cân nhắc Friedman. Permutation cần **exchangeability**, bootstrap cần **lấy lại mẫu đúng đơn vị độc lập**, và mọi p-value đều cần đi kèm **độ lớn tác động, khoảng bất định, kiểm tra chất lượng dữ liệu và giới hạn suy luận**. Đó là cách biến kết quả kiểm định thành khuyến nghị kinh doanh có căn cứ.
