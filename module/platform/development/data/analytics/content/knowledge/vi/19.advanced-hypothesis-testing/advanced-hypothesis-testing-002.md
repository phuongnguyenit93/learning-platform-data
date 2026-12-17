# Xác định cặp nhóm cần so sánh sau khi kiểm định tổng thể

Trong **DATA_ANALYTICS**, kết quả “kiểm định có ý nghĩa thống kê” hiếm khi là điểm kết thúc. Người làm phân tích thường cần trả lời câu hỏi cụ thể hơn: **nhóm nào khác nhóm nào, khác theo chiều nào, chênh lệch lớn bao nhiêu và có đủ giá trị để thay đổi cách vận hành không?**

Khi so sánh từ **ba nhóm trở lên**, một phép **kiểm định tổng thể (omnibus test)** như ANOVA có thể cho thấy các nhóm không cùng một tham số trung tâm, nhưng **không tự chỉ ra cặp nhóm nào khác nhau**. Nếu lập tức kiểm định từng cặp ở mức 5% mà không xác định trước phạm vi so sánh và cách kiểm soát nhiều phép thử, người phân tích có thể đưa ra kết luận quá tự tin.

Bài thuộc chương **Kiểm định nâng cao** hướng dẫn một quy trình thống nhất:

**Câu hỏi kinh doanh → định nghĩa nhóm và đại lượng đích → kiểm định tổng thể → chọn các cặp cần so sánh → hiệu chỉnh đa kiểm định → đọc chênh lệch và khoảng tin cậy → so với ngưỡng giá trị nghiệp vụ → báo giới hạn.**

Nội dung phục vụ phạm vi **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo; từ đó đưa ra khuyến nghị có căn cứ.

**Lưu ý:** toàn bộ quy trình A–D, số liệu thời gian xử lý và ngưỡng hiệu quả trong bài là **dữ liệu minh họa giả định**, không phải kết quả của doanh nghiệp thật. Mã Python chỉ là nội dung bài thực hành, **không được chạy trong lượt viết tài liệu này**; bước kiểm tra chuyên môn thuộc giai đoạn riêng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **kiểm định tổng thể** với **kiểm định/ước lượng theo từng cặp** và **tương phản được định trước (planned contrast)**.
2. Xác định một **family các giả thuyết** phù hợp với câu hỏi cần ra quyết định, thay vì thử mọi cặp rồi chỉ báo cặp đẹp.
3. Biết khi nào ưu tiên **Tukey HSD**, **Dunnett**, **Holm/Bonferroni**, **Games–Howell**, hoặc một phương pháp sau kiểm định phi tham số.
4. Diễn giải **p-value đã hiệu chỉnh**, **khoảng tin cậy đồng thời** và **chênh lệch theo đơn vị gốc**.
5. Hiểu sự khác biệt giữa **kiểm soát FWER** và **kiểm soát FDR**, cũng như tình huống dùng từng loại.
6. Kiểm tra giả định về **độc lập, phân phối, phương sai, độ lớn mẫu** trước khi chọn phép hậu kiểm.
7. Đối soát một ví dụ bốn nhóm bằng **pandas, SciPy và statsmodels** với sáu cặp so sánh.
8. Phân biệt **không bác bỏ giả thuyết bằng nhau** với **đã chứng minh hai nhóm tương đương**.
9. Kết nối kết quả hậu kiểm với **ngưỡng cải thiện vận hành** và những điều kiện cần trước quyết định.

## 2. Câu hỏi kinh doanh và thiết kế dữ liệu

Giả sử một đơn vị vận hành muốn đánh giá **thời gian xử lý một yêu cầu đặt thuê** khi áp dụng bốn quy trình giả định: **A, B, C, D**.

Câu hỏi gồm hai tầng:

- **Tầng tổng thể:** thời gian xử lý trung bình của bốn quy trình có bằng nhau không?
- **Tầng quyết định:** nếu có khác biệt, **cặp quy trình nào cần ưu tiên so sánh**, quy trình nào có thể nhanh hơn quy trình nào và **mức cải thiện có vượt 3 phút/yêu cầu** hay chưa?

### 2.1. Hợp đồng dữ liệu

| Thành phần | Quy định trong ví dụ |
| --- | --- |
| **Đơn vị quan sát** | Một yêu cầu được xử lý hoàn tất theo đúng một quy trình |
| **Khóa** | `request_id` duy nhất trong dữ liệu |
| **Nhóm** | `process ∈ {A,B,C,D}` |
| **Outcome** | `minutes` = số phút từ khi bắt đầu xử lý đến khi hoàn tất, không âm |
| **Chiều tốt** | Thời gian **thấp hơn** là tốt hơn, nếu chất lượng và các guardrail không giảm |
| **Số quan sát** | **8 yêu cầu mỗi nhóm**, tổng 32 |
| **Giả định thiết kế** | Các yêu cầu độc lập ở cấp đơn vị phân tích, được phân bổ và đo theo cùng quy tắc |
| **Mức kiểm định minh họa** | `α = 0,05` cho một family so sánh đã xác định |
| **Ngưỡng giá trị nghiệp vụ** | Cải thiện **ít nhất 3 phút/yêu cầu** là đáng xem xét triển khai |
| **Giới hạn** | Không có chi phí, tỷ lệ lỗi, hài lòng khách hoặc cường độ công việc thực tế |

Để dùng phép so sánh độc lập như trong bài, giả định không có nhiều yêu cầu cùng thuộc một **khách/nhân viên/cụm** gây phụ thuộc đáng kể chưa được mô hình hóa. Nếu phân bổ theo nhân viên nhưng lại kiểm định ở cấp yêu cầu như các quan sát độc lập, sai số chuẩn có thể nhỏ giả tạo.

**Đừng lọc chỉ các yêu cầu hoàn tất rồi suy ra hiệu quả toàn hệ thống** nếu quy trình này có tỷ lệ không hoàn tất khác quy trình kia. Trong ví dụ, mọi yêu cầu được giả định hoàn tất; trong công việc thật phải đo thêm tỷ lệ thất bại và thời gian bị kiểm duyệt (*censoring*).

### 2.2. Bộ dữ liệu mẫu tự chứa

Dữ liệu dưới đây có đơn vị **phút**, được tạo đơn giản có chủ đích để người học tự kiểm tra phép tính.

| Yêu cầu thứ | Quy trình A | Quy trình B | Quy trình C | Quy trình D |
| --- | ---: | ---: | ---: | ---: |
| 1 | 18 | 19 | 23 | 24 |
| 2 | 20 | 21 | 25 | 26 |
| 3 | 21 | 22 | 26 | 27 |
| 4 | 19 | 20 | 24 | 25 |
| 5 | 22 | 23 | 27 | 28 |
| 6 | 20 | 21 | 25 | 26 |
| 7 | 19 | 20 | 24 | 25 |
| 8 | 21 | 22 | 26 | 27 |
| **Trung bình** | **20,0** | **21,0** | **25,0** | **26,0** |
| **Cỡ mẫu** | **8** | **8** | **8** | **8** |

Trong bốn nhóm, độ lệch chuẩn mẫu đều bằng:

\[
s_g=\sqrt{\frac{12}{7}}\approx1{,}309\text{ phút}.
\]

Các phân phối được xây dựng giống nhau về **hình dạng và độ biến thiên**, chỉ dịch chuyển mức trung bình. Đây là trường hợp thuận lợi cho ANOVA chuẩn và Tukey, **không phải bằng chứng rằng dữ liệu thực luôn thỏa giả định**.

### 2.3. Đọc mô tả trước khi kiểm định

Theo trung bình mẫu:

\[
\bar x_A=20,\quad
\bar x_B=21,\quad
\bar x_C=25,\quad
\bar x_D=26.
\]

Các chênh lệch mẫu theo chiều **nhóm đứng sau trừ nhóm đứng trước**:

| Cặp | Chênh lệch trung bình (phút) | Diễn giải mô tả |
| --- | ---: | --- |
| A–B | \(21-20=+1\) | B chậm hơn A 1 phút trong mẫu |
| A–C | \(25-20=+5\) | C chậm hơn A 5 phút trong mẫu |
| A–D | \(26-20=+6\) | D chậm hơn A 6 phút trong mẫu |
| B–C | \(25-21=+4\) | C chậm hơn B 4 phút trong mẫu |
| B–D | \(26-21=+5\) | D chậm hơn B 5 phút trong mẫu |
| C–D | \(26-25=+1\) | D chậm hơn C 1 phút trong mẫu |

**Đây mới là chênh lệch quan sát**, chưa kèm độ bất định hay kiểm soát việc xem nhiều cặp. Không được nhìn bảng rồi tuyên bố mọi cặp đều có khác biệt trong tổng thể.

## 3. Kiểm định tổng thể trả lời điều gì?

### 3.1. Giả thuyết của ANOVA một yếu tố

Gọi \(\mu_A,\mu_B,\mu_C,\mu_D\) là trung bình thời gian của bốn tổng thể nhóm theo phạm vi đã định nghĩa.

Kiểm định ANOVA một yếu tố:

\[
H_0:\mu_A=\mu_B=\mu_C=\mu_D.
\]

Đối thuyết:

\[
H_1:\text{Có ít nhất một trung bình nhóm khác trung bình nhóm khác.}
\]

**Bác bỏ \(H_0\) không đồng nghĩa mọi cặp khác nhau**. Kết quả chỉ cho biết mô hình “tất cả trung bình bằng nhau” không phù hợp với dữ liệu ở mức ý nghĩa đã chọn và giả định của phép kiểm định.

### 3.2. Phân rã biến thiên trong ví dụ

Với \(k=4\) nhóm, tổng \(N=32\), trung bình chung:

\[
\bar x=\frac{20+21+25+26}{4}
=\boxed{23\text{ phút}}.
\]

Tổng bình phương **giữa nhóm**:

\[
SS_B
=\sum_{g}n_g(\bar x_g-\bar x)^2
=8(9+4+4+9)
=\boxed{208}.
\]

Tổng bình phương **trong nhóm**:

\[
SS_W=\sum_g\sum_{i\in g}(x_i-\bar x_g)^2
=4\times12
=\boxed{48}.
\]

Bậc tự do:

\[
df_B=k-1=3,\qquad df_W=N-k=28.
\]

Phương sai trung bình:

\[
MS_B=\frac{208}{3}\approx69{,}333,\qquad
MS_W=\frac{48}{28}\approx1{,}714.
\]

Thống kê F:

\[
\boxed{
F=\frac{MS_B}{MS_W}
=\frac{208/3}{48/28}
\approx40{,}44
}.
\]

Với bậc tự do \((3,28)\), đây là một giá trị F lớn và **p-value nhỏ hơn 0,001** theo ANOVA một yếu tố chuẩn. Như vậy, trong mô hình minh họa **có bằng chứng chống lại giả thuyết cả bốn trung bình bằng nhau**.

### 3.3. Điều kiểm định tổng thể chưa trả lời

ANOVA **chưa** trả lời:

- A có khác B không?
- A có khác C không?
- B có nhanh hơn D đủ **3 phút** không?
- Có nên chuyển toàn bộ quy trình sang A không?
- Kết quả có giữ được khi áp dụng cho khách, địa điểm hoặc ca làm việc khác không?

Để trả lời các câu đó cần **tương phản theo cặp**, khoảng tin cậy, kiểm soát nhiều so sánh và bằng chứng nghiệp vụ riêng.

**Một chi tiết quan trọng:** việc kiểm định tổng thể không có ý nghĩa ở mức 5% **không tự chứng minh mọi cặp bằng nhau**. Các tương phản đã được định trước vẫn có thể được đánh giá bằng thủ tục điều chỉnh sai lầm phù hợp, ngay cả khi kiểm định omnibus không bác bỏ \(H_0\). Không coi “phải có ANOVA p < 0,05 mới được xét bất kỳ tương phản nào” là định luật thống kê; đó có thể là một **quy tắc gatekeeping** nếu được thiết kế và công bố đúng.

## 4. Sau omnibus: phải chọn family các cặp theo câu hỏi

Với \(k\) nhóm, số cặp khác nhau khi xét **tất cả cặp** là:

\[
m=\binom{k}{2}
=\frac{k(k-1)}{2}.
\]

Với bốn nhóm:

\[
m=\frac{4\times3}{2}
=\boxed{6\text{ cặp}}.
\]

Danh sách đủ sáu cặp: **A–B, A–C, A–D, B–C, B–D, C–D**.

Nhưng **không phải bài toán nào cũng cần cả sáu cặp**.

### 4.1. Ba mục đích phân tích khác nhau

| Câu hỏi kinh doanh | Family nên được chốt trước | Phương pháp cân nhắc |
| --- | --- | --- |
| “Tất cả quy trình khác nhau thế nào?” | **6 cặp** A–B, A–C, A–D, B–C, B–D, C–D | Tukey HSD/Tukey–Kramer nếu giả định ANOVA phù hợp |
| “Ba quy trình mới B/C/D có khác **quy trình chuẩn A** không?” | **3 cặp** A–B, A–C, A–D | Dunnett khi các điều kiện phù hợp, hoặc Holm trên 3 phép so sánh |
| “Hai hướng thiết kế A/B khác C/D thế nào?” | Một **tương phản đã định trước**, ví dụ trung bình A+B trừ C+D, với trọng số và đơn vị rõ | Linear contrast từ mô hình và phương sai thích hợp |
| “Tôi thấy C và D cao nên chỉ so C với A” **sau khi nhìn dữ liệu** | Cần xem **cả tập lựa chọn đã được dò** | Kiểm soát multiplicity/selection, không mặc nhiên coi là một kiểm định đơn |

**Family** là tập các giả thuyết được xem như một hệ thống quyết định. Nó cần xuất phát từ **các lựa chọn mà người phân tích có thể đưa vào kết luận**, không chỉ từ những so sánh cuối cùng được đưa lên slide.

### 4.2. Planned contrasts khác post-hoc comparisons

- **Planned contrast:** định nghĩa trước khi quan sát outcome, ví dụ “C so với A” do yêu cầu nghiệp vụ. Đó có thể là giả thuyết trọng tâm; cần kiểm soát lỗi theo **kế hoạch kiểm định tổng thể**, nhưng không bắt buộc thử mọi cặp.
- **Post-hoc all-pairs:** sau khi nghiên cứu bốn nhóm, muốn biết **tất cả sáu cặp**. Phải kiểm soát số kiểm định trong family.
- **Exploratory comparisons:** nhìn phân phối rồi tìm cặp nổi bật để tạo giả thuyết. Có giá trị khám phá, nhưng không được “rửa” kết quả thành bằng chứng khẳng định như thể cặp đã được chốt trước.

**Ví dụ xấu:** xem trung bình A=20, B=21, C=25, D=26, sau đó nói “tôi chỉ quan tâm A và D” vì chênh 6 lớn nhất, chạy một t-test không hiệu chỉnh và bỏ qua năm cặp đã được xem. Cách làm này có thể đánh giá thấp rủi ro phát hiện tình cờ.

### 4.3. Chọn theo tác động cần quyết định

Nếu nhóm vận hành chỉ có quyền chọn **một quy trình chuẩn** cho giai đoạn tiếp theo, nên lập trước một bản đồ quyết định:

1. **Đối tượng áp dụng:** yêu cầu cùng loại, cùng ca, cùng mức độ phức tạp.
2. **KPI chính:** thời gian hoàn tất, càng thấp càng tốt.
3. **Cặp cần biết:** so mọi phương án với A? Hay so **mọi cặp** vì còn có thể chọn B/C/D?
4. **Lỗi cần hạn chế:** nguy cơ công bố một cặp khác biệt giả (*FWER*) hay kiểm soát tỷ lệ phát hiện giả trong một danh sách rất lớn (*FDR*)?
5. **Giá trị thực tế:** cải thiện tối thiểu **3 phút/yêu cầu**, kèm guardrail chất lượng.
6. **Quy tắc xử lý nhiều kiểm định:** Tukey, Dunnett, Holm hoặc phương pháp khác tương ứng với mục tiêu và giả định.
7. **Mốc kết luận:** không chỉ cặp có p nhỏ mà phải có **chênh, CI, đơn vị, hướng và tính áp dụng**.

Cách thiết kế đó giảm nguy cơ chọn phương pháp dựa trên việc phương pháp nào tạo ra nhiều dấu sao hơn.

## 5. Vì sao phải hiệu chỉnh nhiều phép so sánh?

Giả sử kiểm tra sáu cặp, mỗi cặp có mức sai lầm loại I danh nghĩa \(\alpha=0{,}05\). Nếu mỗi phép độc lập và tất cả giả thuyết null đều đúng, xác suất **ít nhất một phát hiện giả** là:

\[
1-(1-\alpha)^6
=1-0{,}95^6
\approx\boxed{26{,}5\%}.
\]

**Lưu ý:** các so sánh theo cặp như A–B và A–C dùng chung A, nên **không độc lập**. Con số 26,5% chỉ là **minh họa trong trường hợp các phép thử độc lập**, không phải xác suất sai chính xác của sáu t-test trong ví dụ. Điều quan trọng là **nhiều phép thử có thể làm xác suất có kết luận sai tăng lên** nếu không kiểm soát.

### 5.1. FWER: xác suất có ít nhất một phát hiện giả

**Family-wise error rate (FWER)** là xác suất **bác bỏ ít nhất một giả thuyết null thật** trong family.

Các cách thường gặp:

- **Bonferroni:** kiểm định từng p ở ngưỡng \(\alpha/m\), ví dụ với sáu cặp là \(0{,}05/6\approx0{,}00833\). Đơn giản, kiểm soát FWER dưới các phụ thuộc tùy ý khi p-value từng phép hợp lệ; thường bảo thủ.
- **Holm (step-down):** sắp p từ nhỏ đến lớn, lần lượt dùng ngưỡng \(\alpha/(m-j+1)\). Kiểm soát FWER mạnh trong điều kiện p-value từng phép hợp lệ, không cần giả định độc lập; thường hiệu quả hơn Bonferroni.
- **Tukey HSD:** dành cho **tất cả cặp trung bình** trong ANOVA có các giả định thích hợp. Tận dụng phân phối studentized range để đưa ra p-value điều chỉnh và khoảng tin cậy đồng thời.
- **Dunnett:** tối ưu cho **nhiều nhóm so với một control chung** trong điều kiện phù hợp; có thể mạnh hơn việc xét tất cả cặp không cần thiết.

Không nhất thiết dùng Bonferroni rồi tiếp tục nhân thêm một lần nữa với p-value **đã được Tukey điều chỉnh**. Cần xác định rõ output đã điều chỉnh mức nào.

### 5.2. FDR: kỳ vọng tỷ lệ phát hiện giả trong các kết quả được gọi là có ý nghĩa

**False discovery rate (FDR)** là kỳ vọng tỷ lệ phát hiện giả **trong tập các phát hiện được công bố**, với quy ước phù hợp khi không có phát hiện. **Benjamini–Hochberg (BH)** là một thủ tục thường dùng để kiểm soát FDR dưới các điều kiện về tính hợp lệ của p-value và phụ thuộc.

| Nhu cầu | Thước đo sai lầm ưu tiên |
| --- | --- |
| Chọn quy trình vận hành quan trọng, một kết luận sai gây chi phí lớn | Thường ưu tiên **FWER** |
| Khám phá hàng trăm phân khúc để sinh giả thuyết nghiên cứu tiếp | Có thể cân nhắc **FDR**, ghi rõ giới hạn |
| Chỉ so ba phương án mới với một chuẩn A đã định trước | **Dunnett** hoặc Holm cho family ba cặp |
| So mọi cặp của bốn nhóm độc lập, phương sai tương tự | **Tukey HSD** cho family sáu cặp |

Kiểm soát FDR **không đồng nghĩa** xác suất một kết luận cụ thể là sai bằng 5%. Và FDR không phải lựa chọn mặc định cho quyết định có rủi ro lớn nếu mục tiêu thực là **không công bố một cặp khác biệt giả nào**.

### 5.3. P-value đã hiệu chỉnh và CI đồng thời

Để báo kết quả nhất quán, nên ưu tiên:

- **Chênh trung bình theo đơn vị gốc** cho từng cặp.
- **CI đồng thời** với family đã xác định, ví dụ CI Tukey cho cả sáu cặp.
- **P-value đã hiệu chỉnh** theo cùng thủ tục.
- **Ngưỡng nghiệp vụ** nếu cần lựa chọn vận hành.

Một cặp có CI đồng thời **không chứa 0** được gọi là có bằng chứng về khác biệt trung bình theo family/giả định đó. Nhưng cặp có chênh +4 phút và CI [+2,2; +5,8] **chưa đủ bằng chứng cho chênh tối thiểu +3 phút** theo quy tắc dựa trên cận dưới >3, dù khác biệt so với 0 có ý nghĩa.

## 6. Chọn phương pháp hậu kiểm theo giả định của kiểm định tổng thể

Phương pháp hậu kiểm phải phù hợp với **câu hỏi, mô hình tổng thể và thiết kế dữ liệu**, không chỉ phụ thuộc việc p-value omnibus nhỏ.

### 6.1. Bản đồ lựa chọn

| Đặc điểm dữ liệu và mục tiêu | Omnibus phù hợp để cân nhắc | So sánh tiếp theo |
| --- | --- | --- |
| Nhóm độc lập, outcome liên tục, phương sai tương đối đồng nhất, muốn **mọi cặp trung bình** | One-way ANOVA | **Tukey HSD**; cỡ nhóm khác nhau dùng phiên bản Tukey–Kramer theo phần mềm |
| Nhóm độc lập, phương sai không đồng nhất, cỡ mẫu có thể khác | **Welch ANOVA** | **Games–Howell** hoặc các phép **Welch t theo cặp + Holm** nếu phù hợp |
| Nhóm độc lập, nhiều phương án chỉ so một control | ANOVA/Welch theo thiết kế | **Dunnett** khi phù hợp; hoặc các phép so control với hiệu chỉnh |
| Biến thứ bậc hoặc phân phối đặc biệt, quan tâm khác biệt phân phối/rank | Kruskal–Wallis | **Dunn** với điều chỉnh nhiều so sánh; xem ties và cách diễn giải |
| Cùng người/đơn vị trải qua nhiều điều kiện | Repeated-measures ANOVA, Friedman hoặc mixed model | **Tương phản ghép cặp** và điều chỉnh theo thiết kế |
| Có cụm, nhân viên, địa điểm, thời gian hoặc covariate | Mô hình hỗn hợp, GEE, hồi quy phù hợp | **Estimated marginal means/contrasts** với phương sai thích hợp và multiplicity |

Đây là bản đồ định hướng, không thay thế kiểm tra dữ liệu và giả định cụ thể. Ví dụ, chỉ vì Levene có p >0,05 **không chứng minh** phương sai bằng nhau; việc chọn Tukey vẫn cần xem kích thước mẫu, đồ thị, mức chênh phương sai và mục tiêu suy luận.

### 6.2. Tukey HSD

Khi ANOVA một yếu tố có giả định phù hợp và muốn **tất cả cặp trung bình**, Tukey sử dụng phân phối **studentized range** để kiểm soát FWER của family các cặp.

Với bốn nhóm có **cỡ mẫu bằng nhau** \(n=8\), phương sai sai số gộp \(MSE\), nửa độ rộng CI đồng thời theo Tukey có dạng:

\[
h=q_{1-\alpha;k,df_W}\sqrt{\frac{MSE}{n}}.
\]

Ở ví dụ:

\[
\sqrt{\frac{MSE}{n}}
=\sqrt{\frac{48/28}{8}}
\approx0{,}463\text{ phút}.
\]

Với \(k=4\), \(df_W=28\), \(\alpha=0{,}05\), giá trị studentized range tới hạn khoảng **3,86**; do đó:

\[
h\approx3{,}86\times0{,}463
\approx\boxed{1{,}79\text{ phút}}.
\]

Vì vậy mỗi CI cho chênh trung bình cặp có dạng gần đúng:

\[
(\bar x_{\text{nhóm 2}}-\bar x_{\text{nhóm 1}})
\pm1{,}79.
\]

Khi cỡ nhóm khác nhau, công thức dạng **Tukey–Kramer** sử dụng \(MSE\), \(n_i\) và \(n_j\) của từng cặp; không dùng mù quáng công thức bằng mẫu.

### 6.3. Welch và Games–Howell

Nếu nhóm có **phương sai khác nhau**, nhất là khi cỡ mẫu không cân bằng:

- Kiểm định tổng thể bằng **Welch ANOVA** (hoặc mô hình phù hợp với thiết kế).
- Hậu kiểm theo cặp bằng **Games–Howell**, với sai số chuẩn và bậc tự do phụ thuộc từng cặp, hoặc dùng **Welch t-test theo từng cặp rồi Holm** trên family đã chốt.
- Không gọi Welch+Holm là **Games–Howell**: đó là **hai thủ tục khác nhau**, dù đều nhằm xử lý phương sai không đồng nhất.

Tương tự, không cứ nhận p-value nhỏ từ ANOVA chuẩn rồi bỏ qua bằng chứng phương sai không đồng nhất; hậu kiểm cần phù hợp với mục tiêu và giả định tổng thể.

### 6.4. Kruskal–Wallis rồi hậu kiểm gì?

**Kruskal–Wallis** trên các nhóm độc lập kiểm tra một giả thuyết về **phân phối/rank**; diễn giải như kiểm định **trung vị** chỉ hợp lý dưới điều kiện về hình dạng/phân bố nhóm. Khi bác bỏ null, một lựa chọn hậu kiểm là **Dunn test** trên các cặp với hiệu chỉnh Holm/Bonferroni hoặc phương pháp tương ứng, có kiểm soát ties.

Không tự gọi Tukey HSD trên các số hạng rank rồi diễn giải như CI chênh **trung bình thời gian**. Nếu nghiệp vụ cần chênh phút/yêu cầu, nên ưu tiên mô hình/ước lượng cho chính thước đo phút, cân nhắc robust/permutation/bootstrapping đúng thiết kế và tác động của chuyển đổi thang đo.

### 6.5. Độc lập là giả định cốt lõi

Nếu 32 yêu cầu trong bảng đến từ chỉ **4 nhân viên**, mỗi người xử lý nhiều yêu cầu, quan sát có thể **phụ thuộc trong nhân viên**. Nếu bốn quy trình được áp dụng ở các khung giờ khác nhau, yếu tố thời gian/độ khó cũng gây nhiễu.

Trong trường hợp ấy, không giải quyết bằng cách chọn Tukey hay Holm khác đi mà vẫn giả vờ 32 quan sát độc lập. Cần xác định lại **đơn vị ngẫu nhiên hóa/độc lập**, có thể dùng mô hình phân cấp, phương sai theo cụm hoặc thiết kế block/paired phù hợp, trước khi phân tích các cặp.

## 7. Kết quả hậu kiểm của ví dụ: sáu cặp nhưng không phải cặp nào cũng khác

Trong bộ dữ liệu đồng phương sai được xây dựng, dùng **Tukey HSD hai phía với FWER 5%** cho sáu cặp.

Các CI dưới đây được **làm tròn**, lấy nửa độ rộng khoảng **1,79 phút**; mã ở phần 9 sẽ tính kết quả bằng thư viện thay vì dựa vào số làm tròn.

| Cặp | Chênh nhóm 2 − nhóm 1 (phút) | CI đồng thời 95% xấp xỉ (phút) | CI loại 0? |
| --- | ---: | --- | --- |
| **A–B** | **+1** | **[−0,79; +2,79]** | **Không** |
| **A–C** | **+5** | **[+3,21; +6,79]** | **Có** |
| **A–D** | **+6** | **[+4,21; +7,79]** | **Có** |
| **B–C** | **+4** | **[+2,21; +5,79]** | **Có** |
| **B–D** | **+5** | **[+3,21; +6,79]** | **Có** |
| **C–D** | **+1** | **[−0,79; +2,79]** | **Không** |

Tại sao kết luận tổng thể “các trung bình không bằng nhau” không biến thành **sáu cặp đều khác**?

- **A–B:** chênh mẫu +1 phút nhỏ so với biên sai số đồng thời; **chưa đủ bằng chứng về khác biệt trung bình**.
- **C–D:** tương tự +1 phút, **chưa đủ bằng chứng về khác biệt**.
- **Bốn cặp chéo** giữa nhóm nhanh A/B và nhóm chậm C/D: chênh từ +4 đến +6 phút, CI không chứa 0 nên có bằng chứng về chênh trung bình theo thủ tục Tukey ở mức đã đặt.

**Không bác bỏ A–B/C–D không chứng minh hai quy trình tương đương hoặc có thể hoán đổi.** Muốn chứng minh khác biệt đủ nhỏ theo một biên tương đương nghiệp vụ cần **equivalence testing**, ví dụ TOST với biên tương đương đã định trước và phương sai đúng thiết kế.

### 7.1. Định nghĩa chiều chênh trước khi nói “nhanh hơn”

Các cặp trong bảng dùng **nhóm 2 trừ nhóm 1**:

\[
\Delta_{B-A}=\mu_B-\mu_A.
\]

Dấu **dương** nghĩa là **nhóm 2 mất nhiều phút hơn** nhóm 1, nên nhóm 1 nhanh hơn. Ví dụ A–C:

\[
\widehat\Delta_{C-A}=25-20=+5.
\]

Diễn giải: A nhanh hơn C **5 phút/yêu cầu trong mẫu**. Theo CI đồng thời xấp xỉ, khác biệt trung bình **C chậm hơn A** nằm trong khoảng **3,21–6,79 phút**, trong điều kiện của mô hình.

Đừng chỉ ghi “A vs C = +5” nếu không nói **lấy C trừ A hay A trừ C**, bởi dấu sẽ đổi ý nghĩa.

### 7.2. Ghép ý nghĩa thống kê với ngưỡng 3 phút

Giả sử nhóm vận hành yêu cầu **cải thiện ít nhất 3 phút/yêu cầu** mới đủ giá trị xem xét chuyển quy trình, và chọn quy tắc bảo thủ:

> Với một cặp có hướng “nhóm 1 nhanh hơn nhóm 2”, chỉ coi bằng chứng **vượt ngưỡng 3 phút** nếu **cận dưới của CI đồng thời** cho \(\mu_2-\mu_1\) **lớn hơn 3**.

| Cặp | Chênh mẫu | Khác 0 theo Tukey? | Cận dưới CI > 3 phút? |
| --- | ---: | --- | --- |
| A–B | +1 | Không | **Không** |
| A–C | +5 | Có | **Có** |
| A–D | +6 | Có | **Có** |
| B–C | +4 | Có | **Không** |
| B–D | +5 | Có | **Có** |
| C–D | +1 | Không | **Không** |

**Trường hợp B–C rất quan trọng:** chênh trung bình mẫu **4 phút**, và CI đồng thời **loại 0**; nhưng cận dưới khoảng **+2,21 phút** chưa vượt 3, nên **chưa đủ bằng chứng để bảo đảm tiêu chí cải thiện tối thiểu 3 phút theo quy tắc này**.

**“Chưa đủ bằng chứng vượt ngưỡng” không phải “hiệu quả chắc chắn dưới 3 phút”**, cũng không phải kết luận B và C tương đương. Nếu ngưỡng là điều kiện triển khai, cần cân nhắc thêm dữ liệu, chi phí chuyển đổi hoặc một quy tắc ra quyết định có xét tổn thất/rủi ro.

### 7.3. Lựa chọn quy trình có thêm guardrail

Với dữ liệu đơn giản này, A có trung bình thấp nhất nhưng **chưa có đủ bằng chứng tách A khỏi B** theo Tukey. Nếu A tốn nhiều nguồn lực hơn B, nhóm vận hành có thể cần so **chi phí mỗi yêu cầu, tỷ lệ lỗi, thời gian chờ khách, tỷ lệ hoàn tất và năng lực mở rộng**, thay vì chỉ chọn A vì thấp hơn B một phút trong mẫu.

Không thể kết luận toàn bộ hoạt động sẽ tiết kiệm đúng 5–6 phút/yêu cầu khi chuyển từ C/D sang A nếu dữ liệu không đại diện đúng loại yêu cầu, ca làm việc và tải hệ thống tương lai. **Chênh lệch mẫu khác tác động triển khai ở tổng thể**.

## 8. Viết quy trình quyết định trước khi xem p-value

Một bảng quyết định hữu ích cho bài toán bốn quy trình:

| Bước | Quyết định phải được ghi |
| --- | --- |
| **1. Estimand** | Chênh lệch **trung bình phút/yêu cầu hoàn tất** giữa các quy trình trong đối tượng nào? |
| **2. Family** | Tất cả sáu cặp hay ba cặp so với chuẩn A? |
| **3. Chiều so sánh** | Nhóm 2 − nhóm 1, càng dương nghĩa nhóm 1 càng nhanh |
| **4. Omnibus** | ANOVA một yếu tố độc lập, Welch, Kruskal, repeated measures hay mô hình khác? |
| **5. Hậu kiểm** | Tukey, Dunnett, Games–Howell, Holm cho cặp Welch, Dunn hay contrast model |
| **6. Multiplicity** | Kiểm soát FWER 5% hay mục tiêu FDR có lý do |
| **7. Thước đo** | Chênh phút, CI đồng thời, p-value điều chỉnh; thêm effect size khi có ích |
| **8. Ngưỡng vận hành** | Cải thiện tối thiểu 3 phút và các guardrail khác |
| **9. Quy tắc quyết định** | Chẳng hạn cận dưới CI đồng thời **>3 phút** |
| **10. Giới hạn** | Tính đại diện, tính độc lập, phân phối/variance, bias, chi phí và khả năng suy rộng |

**Ghi chú:** Nếu muốn đánh giá **từng cặp so với 0** và đồng thời **từng cặp so với 3 phút**, cần chốt gia đình giả thuyết và quy tắc sử dụng CI cho mục tiêu quyết định; không tùy ý nhìn nhiều ngưỡng rồi chỉ báo ngưỡng có lợi.

## 9. Thực hành Python: từ ANOVA đến các cặp có điều chỉnh

Đoạn mã dưới đây tạo dữ liệu nội bộ, không tải file và không cần API. Người học có thể chạy tuần tự trong notebook với **pandas**, **NumPy**, **SciPy** và **statsmodels** đã được cài trong môi trường phù hợp. Nội dung mã chỉ để học; **không chạy Python/QA trong bước biên soạn này**.

### Ô 1 — Khởi tạo dữ liệu, bảo vệ grain

~~~python
import numpy as np
import pandas as pd

values = {
    "A": [18, 20, 21, 19, 22, 20, 19, 21],
    "B": [19, 21, 22, 20, 23, 21, 20, 22],
    "C": [23, 25, 26, 24, 27, 25, 24, 26],
    "D": [24, 26, 27, 25, 28, 26, 25, 27],
}

df = pd.DataFrame([
    {
        "request_id": f"{group}{idx:02d}",
        "process": group,
        "minutes": float(value),
    }
    for group, observations in values.items()
    for idx, value in enumerate(observations, start=1)
])

groups = ["A", "B", "C", "D"]

assert df.shape == (32, 3)
assert df["request_id"].is_unique
assert df["process"].isin(groups).all()
assert not df.isna().any().any()
assert np.isfinite(df["minutes"].to_numpy()).all()
assert df["minutes"].ge(0).all()
assert df.groupby("process").size().to_dict() == {
    "A": 8, "B": 8, "C": 8, "D": 8,
}

print(df.head(10).to_string(index=False))
~~~

Nếu dữ liệu thật có bản ghi chưa hoàn tất, cần tách **tỷ lệ hoàn tất**, censoring và định nghĩa outcome trước khi vứt bỏ dòng. Một yêu cầu bị lặp sau JOIN không được tạo thành hai quan sát độc lập.

### Ô 2 — Tóm tắt trung bình và độ biến thiên

~~~python
summary = (
    df.groupby("process")
    .agg(
        n=("minutes", "size"),
        mean_minutes=("minutes", "mean"),
        sd_minutes=("minutes", "std"),
        median_minutes=("minutes", "median"),
        min_minutes=("minutes", "min"),
        max_minutes=("minutes", "max"),
    )
    .reindex(groups)
)

print(summary.round(3))

assert summary["n"].tolist() == [8, 8, 8, 8]
np.testing.assert_allclose(
    summary["mean_minutes"].to_numpy(),
    [20.0, 21.0, 25.0, 26.0]
)
np.testing.assert_allclose(
    summary["sd_minutes"].to_numpy(),
    [np.sqrt(12 / 7)] * 4
)
assert np.isclose(df["minutes"].mean(), 23.0)
~~~

Độ lệch chuẩn của `pandas.std()` trong nhóm dùng mẫu số \(n-1\) mặc định, nên ở dữ liệu này \(s^2=12/7\). Dùng một quy tắc nhất quán để đối soát thay vì trộn **population variance** và **sample variance**.

### Ô 3 — Tính ANOVA và đối soát công thức bằng tay

~~~python
from scipy import stats

samples = [
    df.loc[df["process"].eq(g), "minutes"].to_numpy()
    for g in groups
]

anova_result = stats.f_oneway(*samples)

n_total = len(df)
k_groups = len(groups)
grand_mean = float(df["minutes"].mean())

ss_between = sum(
    len(arr) * (float(arr.mean()) - grand_mean)**2
    for arr in samples
)
ss_within = sum(
    float(np.square(arr - arr.mean()).sum())
    for arr in samples
)

df_between = k_groups - 1
df_within = n_total - k_groups
mse = ss_within / df_within
manual_f = (ss_between / df_between) / mse

assert np.isclose(ss_between, 208.0)
assert np.isclose(ss_within, 48.0)
assert (df_between, df_within) == (3, 28)
assert np.isclose(mse, 48 / 28)
assert np.isclose(manual_f, 40.4444444444)
assert np.isclose(anova_result.statistic, manual_f)
assert anova_result.pvalue < 0.001

print(
    f"ANOVA F({df_between},{df_within}) = "
    f"{anova_result.statistic:.3f}"
)
print(f"p-value = {anova_result.pvalue:.3g}")
~~~

**Kết luận phù hợp:** bác bỏ giả thuyết tất cả trung bình bằng nhau trong mô hình ANOVA. **Không** kết luận mọi cặp khác nhau. Mã đối soát giúp phát hiện lỗi tổng hợp/cỡ mẫu trước bước hậu kiểm.

### Ô 4 — Nhìn giả định, không chỉ nhìn p-value của Levene

~~~python
levene_result = stats.levene(
    *samples, center="median"
)

print(f"Levene p-value: {levene_result.pvalue:.4g}")

# Đối soát phương sai mẫu trong dữ liệu minh họa.
np.testing.assert_allclose(
    [arr.var(ddof=1) for arr in samples],
    [12 / 7] * 4,
)
~~~

Trong ví dụ các độ lệch và phương sai nhóm được tạo giống nhau. Trong dữ liệu thật nên kiểm tra **đồ thị phân phối/phần dư**, hiện tượng ngoại lệ, kích thước nhóm và sự phụ thuộc, không dùng duy nhất p-value Levene để “chứng minh” phương sai đồng nhất. Kiểm định chuẩn tính chỉ phù hợp với câu hỏi về **phần dư** trong mô hình và có thể ít nhạy khi n=8.

### Ô 5 — Tạo danh sách đủ sáu cặp

~~~python
from itertools import combinations

all_pairs = list(combinations(groups, 2))

assert all_pairs == [
    ("A", "B"),
    ("A", "C"),
    ("A", "D"),
    ("B", "C"),
    ("B", "D"),
    ("C", "D"),
]
assert len(all_pairs) == len(groups) * (len(groups) - 1) // 2

pair_effects = pd.DataFrame([
    {
        "group1": group1,
        "group2": group2,
        "difference_group2_minus_group1": (
            summary.loc[group2, "mean_minutes"]
            - summary.loc[group1, "mean_minutes"]
        ),
    }
    for group1, group2 in all_pairs
])

np.testing.assert_allclose(
    pair_effects["difference_group2_minus_group1"],
    [1, 5, 6, 4, 5, 1]
)
print(pair_effects.to_string(index=False))
~~~

Danh sách này được lập **đầy đủ theo family bốn nhóm**, không chỉ chọn cặp có chênh lớn nhất rồi gọi đó là kiểm định đã được định trước.

### Ô 6 — Tukey HSD cho toàn bộ family sáu cặp

~~~python
from statsmodels.stats.multicomp import pairwise_tukeyhsd

tukey = pairwise_tukeyhsd(
    endog=df["minutes"].to_numpy(),
    groups=df["process"].to_numpy(),
    alpha=0.05,
)

print(tukey.summary())

# statsmodels sắp xếp groupsunique và kết quả cho từng tổ hợp cặp.
tukey_labels = [
    f"{a}-{b}"
    for a, b in combinations(
        tukey.groupsunique.tolist(), 2
    )
]

tukey_report = pd.DataFrame({
    "pair": tukey_labels,
    "diff_group2_minus_group1": tukey.meandiffs,
    "ci_low": tukey.confint[:, 0],
    "ci_high": tukey.confint[:, 1],
    "p_adjusted_tukey": tukey.pvalues,
    "reject_equal_means": tukey.reject,
})

print(tukey_report.round(4).to_string(index=False))

assert tukey_labels == [
    "A-B", "A-C", "A-D", "B-C", "B-D", "C-D"
]
np.testing.assert_allclose(
    tukey_report["diff_group2_minus_group1"],
    [1, 5, 6, 4, 5, 1]
)
assert tukey_report["reject_equal_means"].tolist() == [
    False, True, True, True, True, False
]
assert np.all(
    tukey_report["ci_low"] <=
    tukey_report["diff_group2_minus_group1"]
)
assert np.all(
    tukey_report["diff_group2_minus_group1"] <=
    tukey_report["ci_high"]
)
~~~

**Tukey HSD đã xử lý multiplicity** trong phạm vi family so sánh của nó. Không lấy `p_adjusted_tukey` rồi tiếp tục nhân 6 như một quy tắc bắt buộc. Kết luận “bốn cặp chéo khác trung bình” chỉ đúng **theo điều kiện dữ liệu minh họa và giả định dùng Tukey**.

### Ô 7 — Tách ý nghĩa thống kê và ngưỡng nghiệp vụ

~~~python
min_valuable_improvement_minutes = 3.0

tukey_report["different_from_zero"] = (
    tukey_report["reject_equal_means"]
)

# Trong ví dụ, mọi chênh đều dương theo chiều group2 - group1.
# Cần CI lower > +3 để khẳng định group1 nhanh hơn group2
# ít nhất 3 phút theo quy tắc CI đồng thời được chọn.
tukey_report["evidence_above_business_threshold"] = (
    tukey_report["ci_low"] >
    min_valuable_improvement_minutes
)

print(
    tukey_report[[
        "pair", "diff_group2_minus_group1",
        "ci_low", "ci_high",
        "different_from_zero",
        "evidence_above_business_threshold",
    ]].round(3).to_string(index=False)
)

assert tukey_report.loc[
    tukey_report["different_from_zero"], "pair"
].tolist() == ["A-C", "A-D", "B-C", "B-D"]

assert tukey_report.loc[
    tukey_report["evidence_above_business_threshold"],
    "pair"
].tolist() == ["A-C", "A-D", "B-D"]

# B-C có chênh >3 nhưng lower CI chưa vượt 3.
row_bc = tukey_report.loc[
    tukey_report["pair"].eq("B-C")
].iloc[0]
assert row_bc["diff_group2_minus_group1"] == 4
assert row_bc["ci_low"] < 3
assert bool(row_bc["different_from_zero"])
assert not bool(row_bc["evidence_above_business_threshold"])
~~~

Nếu chọn ngưỡng “ít nhất 3” theo định nghĩa khác (ví dụ **cận dưới ≥3**), cần ghi rõ quy tắc toán học. Trong dữ liệu này không có cận đúng 3, nên kết luận không đổi; nhưng ở ứng dụng thực tế, các trường hợp biên có thể ảnh hưởng quyết định.

### Ô 8 — Holm trên các Welch t-test theo cặp

Nếu cần minh họa một hướng xử lý khi phương sai khác nhau, có thể chạy **Welch t-test độc lập cho từng cặp** rồi điều chỉnh **Holm** trên đúng family sáu cặp. Đây **không phải** Games–Howell, và không thay cho việc kiểm tra thiết kế độc lập.

~~~python
from statsmodels.stats.multitest import multipletests

welch_pairs = []
for group1, group2 in all_pairs:
    arr1 = df.loc[
        df["process"].eq(group1), "minutes"
    ].to_numpy()
    arr2 = df.loc[
        df["process"].eq(group2), "minutes"
    ].to_numpy()

    result = stats.ttest_ind(
        arr2, arr1, equal_var=False,
        alternative="two-sided",
    )
    welch_pairs.append({
        "pair": f"{group1}-{group2}",
        "difference_group2_minus_group1": (
            float(arr2.mean()) - float(arr1.mean())
        ),
        "p_raw_welch": float(result.pvalue),
    })

welch_pair_report = pd.DataFrame(welch_pairs)
reject_holm, p_holm, _, _ = multipletests(
    welch_pair_report["p_raw_welch"].to_numpy(),
    alpha=0.05,
    method="holm",
)
welch_pair_report["p_adjusted_holm"] = p_holm
welch_pair_report["reject_holm"] = reject_holm

print(welch_pair_report.round(5).to_string(index=False))

assert len(welch_pair_report) == 6
assert welch_pair_report["pair"].tolist() == tukey_labels
assert welch_pair_report["p_adjusted_holm"].between(
    0, 1
).all()
~~~

Ở ví dụ này, phương sai các nhóm giống nhau theo thiết kế nên **Tukey HSD vẫn là minh họa chính**. Nếu áp dụng Welch+Holm trên dữ liệu thật, nên báo sự phù hợp giữa **Welch ANOVA và các so sánh theo cặp**, đồng thời xây **CI thích hợp cho từng chênh lệch** với mức điều chỉnh đúng, thay vì chỉ đọc p-value và bỏ qua độ lớn hiệu ứng.

### Ô 9 — Nếu chỉ muốn so với A, chốt family ba cặp

Nếu ngay từ đầu câu hỏi là **“B, C, D khác chuẩn A hay không?”**, có thể giảm phạm vi từ sáu còn ba so sánh **A–B, A–C, A–D**, và dùng thủ tục phù hợp (Dunnett khi giả định hỗ trợ; hoặc Holm cho ba phép kiểm định).

~~~python
preplanned_vs_a = [("A", "B"), ("A", "C"), ("A", "D")]
p_values_vs_a = []

for control, candidate in preplanned_vs_a:
    a = df.loc[
        df["process"].eq(control), "minutes"
    ].to_numpy()
    b = df.loc[
        df["process"].eq(candidate), "minutes"
    ].to_numpy()

    # Welch hai phía làm minh họa cơ chế p-value từng cặp.
    p_values_vs_a.append(
        stats.ttest_ind(
            b, a, equal_var=False,
            alternative="two-sided",
        ).pvalue
    )

reject_vs_a, adjusted_vs_a, _, _ = multipletests(
    p_values_vs_a,
    alpha=0.05,
    method="holm",
)

planned_report = pd.DataFrame({
    "pair": ["A-B", "A-C", "A-D"],
    "p_adjusted_holm": adjusted_vs_a,
    "reject": reject_vs_a,
})

print(planned_report.round(5).to_string(index=False))
assert planned_report["pair"].tolist() == [
    "A-B", "A-C", "A-D"
]
~~~

**Điều kiện sống còn:** family ba cặp phải thực sự xuất phát từ câu hỏi nghiên cứu và được chốt **trước khi nhìn outcome**. Không được xem đủ sáu cặp rồi đổi tên ba cặp thuận lợi thành “preplanned” chỉ để giảm mức hiệu chỉnh.

### Ô 10 — Lập bản báo cáo có hướng, đơn vị và phương pháp

~~~python
handoff = tukey_report.copy()

handoff["contrast_direction"] = (
    "group2_minus_group1"
)
handoff["unit"] = "minutes_per_completed_request"
handoff["method"] = "Tukey_HSD_all_six_pairs"
handoff["alpha_family"] = 0.05
handoff["business_threshold_minutes"] = 3.0

required = [
    "pair", "contrast_direction",
    "diff_group2_minus_group1",
    "ci_low", "ci_high",
    "p_adjusted_tukey",
    "reject_equal_means",
    "evidence_above_business_threshold",
    "unit", "method", "alpha_family",
    "business_threshold_minutes",
]

assert all(col in handoff.columns for col in required)
assert handoff["pair"].is_unique
assert (handoff["ci_low"] <= handoff["ci_high"]).all()
assert len(handoff) == 6

print(handoff[required].round(4).to_string(index=False))
~~~

Khi bàn giao thực tế, cần có thêm **ngày chốt dữ liệu, truy vấn tính thời gian, xử lý yêu cầu chưa hoàn tất, phiên bản dữ liệu, randomization, kiểm tra độ khó, thiết kế theo cụm, kiểm định tổng thể, guardrail và chủ sở hữu quyết định**. Không lấy bảng p-value đã hiệu chỉnh làm bằng chứng duy nhất.

## 10. Khi nào không nên xét từng cặp sau omnibus?

Mặc dù chủ đề bài là “xác định cặp nhóm”, đôi khi **không nên** tiếp tục kiểm định theo mọi cặp.

### 10.1. Kiểm định tổng thể không đúng estimand

Nếu mục tiêu là **tỷ lệ booking được xử lý trong SLA**, outcome là cờ đúng hạn/không đúng hạn. ANOVA trên thời gian trung bình có thể bác bỏ mạnh nhưng **không trả lời** nhóm nào đạt SLA. Hãy xác định KPI chính trước, rồi dùng mô hình nhị phân hoặc so sánh tỷ lệ thích hợp.

### 10.2. Chỉ có một tương phản được định trước

Nếu nghiệp vụ chỉ cần “A so với D”, family hợp lệ theo kế hoạch có thể chỉ gồm một tương phản; không có lý do tự nhiên phải chạy sáu cặp để thử thêm. Tuy nhiên, phải ghi kế hoạch từ trước, tránh định nghĩa lại family sau khi đã xem kết quả.

### 10.3. Dữ liệu thiếu hoặc có sai lệch nền

Nếu thời gian D được đo ở giờ cao điểm còn A được đo vào giờ ít yêu cầu, khác biệt có thể phản ánh **khác tải**, không phải quy trình. Khi không có thiết kế phân bổ/điều chỉnh đáng tin, một p-value cực nhỏ vẫn không hỗ trợ khẳng định tác động của quy trình.

### 10.4. Nhiều phân khúc được đào sau khi thấy kết quả

Nếu chia thêm 20 khu vực × 5 loại yêu cầu × 4 ca làm việc rồi chọn cặp có p-value nhỏ nhất, số giả thuyết đã dò lớn hơn sáu cặp ban đầu. Cần phân biệt **khám phá để sinh giả thuyết** với **kiểm định khẳng định**, xét multiplicity theo toàn bộ quá trình, và dùng dữ liệu xác nhận mới khi phù hợp.

### 10.5. Không muốn “tìm khác biệt” mà muốn “chứng minh tương đương”

Nếu câu hỏi là “A và B có thể dùng thay thế nhau khi chênh dưới 2 phút?”, kết luận Tukey **không bác bỏ A–B** chưa trả lời được. Cần định nghĩa **biên tương đương** (ví dụ ±2 phút) và kiểm định/CI cho **equivalence** phù hợp. Tương tự, nếu chỉ muốn chứng minh A **không kém** B quá 2 phút, cần **non-inferiority** với chiều và biên đã chốt.

## 11. Từ kết quả hậu kiểm đến khuyến nghị kinh doanh

### 11.1. Tránh kết luận “A chắc chắn tốt nhất”

Trong ví dụ:

- **A và B:** trung bình mẫu A nhanh hơn 1 phút, nhưng **chưa đủ bằng chứng** chênh trung bình theo Tukey.
- **C và D:** cũng chưa đủ bằng chứng phân biệt.
- **A/B so với C/D:** có các cặp chênh tương đối lớn, thống kê cho tín hiệu khác biệt.
- **Ngưỡng 3 phút:** chỉ các cặp **A–C, A–D, B–D** có cận dưới CI đồng thời >3 trong ví dụ làm tròn.

Nhưng “có bằng chứng C chậm hơn A” vẫn chưa là “chuyển mọi yêu cầu từ C sang A sẽ tiết kiệm một lượng thời gian chắc chắn” nếu không biết chi phí, trường hợp phát sinh lỗi, nhân viên, tải hệ thống và khả năng triển khai.

### 11.2. Chuyển chênh phút thành hiệu quả nhưng không vượt dữ liệu

Nếu một cơ sở có **1.000 yêu cầu hoàn tất/tháng** và giả sử hoàn toàn có thể chuyển cùng loại yêu cầu từ C sang A, mức chênh điểm quan sát là:

\[
1000\times(25-20)
=\boxed{5.000\text{ phút/tháng}}
\approx83{,}33\text{ giờ/tháng}.
\]

**Đây chỉ là phép ngoại suy theo ước lượng điểm với giả định quy trình có tác động ổn định và không gây chuyển dịch khối lượng yêu cầu.** Không gọi ngay số này là giờ nhân sự **tiết kiệm thực tế**; cần xét mức sử dụng năng lực, thời gian chờ, chi phí chuyển đổi và điều kiện giao việc. Khoảng tin cậy và độ bất định kinh tế cũng phải đi theo nếu dùng để lập kế hoạch chính thức.

### 11.3. Một đoạn kết luận mẫu

> Trong bộ 32 yêu cầu giả định, bốn quy trình A–D có thời gian xử lý trung bình lần lượt **20, 21, 25 và 26 phút**. Kiểm định ANOVA một yếu tố cho **F(3,28)≈40,44; p<0,001**, cho thấy có bằng chứng khác biệt tổng thể theo các giả định của phép kiểm định. Hậu kiểm **Tukey HSD với family sáu cặp, FWER 5%** cho kết quả bốn cặp A–C, A–D, B–C và B–D có chênh trung bình khác 0, trong khi A–B và C–D chưa đủ bằng chứng. Với điều kiện nghiệp vụ cần cải thiện **trên 3 phút**, cận dưới CI đồng thời vượt ngưỡng chỉ ở **A–C, A–D và B–D**. Cần kiểm tra lại thiết kế phân bổ, độ đại diện của 32 yêu cầu, tỷ lệ hoàn tất và chi phí trước khi đề xuất triển khai một quy trình.

Đây là ví dụ **diễn giải một phép phân tích giả định**, không phải khẳng định quy trình A hay B nên được áp dụng ở hệ thống thật.

## 12. Những sai lầm cần tránh

| Sai lầm | Vì sao có vấn đề | Cách làm đúng |
| --- | --- | --- |
| “ANOVA p<0,05 nên **mọi** cặp đều khác” | Omnibus chỉ kiểm tra giả thuyết tổng thể | Hậu kiểm đúng cặp và multiplicity |
| Kiểm tra sáu cặp bằng t-test thô ở α=0,05 | Tăng nguy cơ phát hiện giả trong family | Tukey/Holm/Dunnett/GH theo mục tiêu và giả định |
| Chỉ báo cặp có p nhỏ sau khi nhìn mọi cặp | Selection bias và che số phép thử thực tế | Công bố family đầy đủ hoặc báo rõ tính khám phá |
| Suy từ **A–B không ý nghĩa** ra “A=B” | Không bác bỏ không chứng minh tương đương | Equivalence/non-inferiority nếu đó là câu hỏi |
| Nhầm dấu “B–A” thành “A–B” | Đảo chiều kết luận quy trình nào nhanh | Ghi hiệu số bằng công thức và đơn vị |
| Báo p-value không có chênh/CI | Không thấy độ lớn và độ chính xác | Chênh phút, CI, số mẫu, phương pháp |
| Khác 0 nên chắc chắn đủ 3 phút | Nhầm ý nghĩa thống kê với giá trị nghiệp vụ | Đối chiếu CI đồng thời với ngưỡng 3 |
| Dùng Tukey cho phương sai rất khác nhau mà không cân nhắc | Sai điều kiện phương pháp | Welch/Games–Howell hoặc mô hình phù hợp |
| Dùng Dunn/Kruskal để khẳng định “trung vị khác” trong mọi trường hợp | Diễn giải sai tham số được kiểm tra | Nêu giả định về hình dạng và đối tượng so sánh |
| Tính 32 yêu cầu độc lập dù chỉ vài nhân viên xử lý | SE có thể nhỏ giả | Mô hình theo cụm/paired/repeated |
| Tự đổi từ family sáu sang ba cặp sau khi xem outcome | Hiệu chỉnh không phản ánh các lựa chọn đã thử | Pre-register hoặc xử lý selection |
| Tính CI thường sau nhiều lần nhìn số và dừng | Mức bao phủ có thể không còn danh nghĩa | Thiết kế tuần tự/multiple looks hợp lệ |
| Xem CI như xác suất tham số nằm trong khoảng | Sai diễn giải CI tần suất | Nói về bao phủ dài hạn của thủ tục |
| Tưởng p đã hiệu chỉnh càng nhỏ thì lợi ích càng cao | p phụ thuộc n, biến thiên và giả định | Đo chênh, CI và giá trị kinh tế |
| Bỏ qua các yêu cầu không hoàn tất | Có thể thiên lệch khi quy trình ảnh hưởng tỷ lệ hoàn tất | KPI hoàn tất/SLA và xử lý censoring |

## 13. Liên hệ với các công việc DATA_ANALYTICS khác

### 13.1. Phân tích phân khúc

Khi muốn biết **khu vực nào khác nhau** hoặc **nhóm khách nào đáng đầu tư**, số cặp có thể tăng nhanh. Với 10 nhóm có \(10\times9/2=45\) cặp. Nếu 45 cặp chỉ nhằm tìm ý tưởng, có thể dùng FDR với điều kiện và trình bày rõ là khám phá. Nếu quyết định chính sách có tổn thất đáng kể, thường cần family/giả thuyết được chốt cùng kiểm soát sai lầm nghiêm ngặt hơn.

### 13.2. Thử nghiệm đa biến thể

Một thí nghiệm với A/B/C/D có thể dùng Dunnett nếu mục tiêu chính là **mỗi biến thể so với A**. Nếu mục tiêu là **chọn biến thể tối ưu từ mọi biến thể**, family all-pairs hoặc thủ tục chọn tốt nhất phù hợp có thể cần thiết. Không tự giả định một ANOVA có ý nghĩa là đủ để ra quyết định rollout.

### 13.3. Kiểm định giả thuyết và ước lượng

Một p-value đã hiệu chỉnh là thông tin về **bằng chứng chống null**, còn CI đồng thời cung cấp **phạm vi chênh lệch phù hợp với dữ liệu theo thủ tục**. Hai dạng thông tin nên được diễn giải nhất quán. Nên ưu tiên mức hiệu ứng và độ bất định khi đưa ra khuyến nghị.

### 13.4. Dự báo và đánh giá mô hình

Nếu so bốn mô hình dự báo trên **cùng kỳ/cùng bản ghi**, sai số của các mô hình được **ghép cặp theo thời gian hoặc trường hợp**, không độc lập theo nhóm. ANOVA một yếu tố độc lập và Tukey áp dụng máy móc trên từng lỗi dự báo có thể cho SE sai. Cần xem thiết kế paired, sự phụ thuộc chuỗi thời gian và phép kiểm định so mô hình phù hợp.

### 13.5. Phân tích dữ liệu bằng R

Trong R, tư duy tương đương:

- Mô hình ANOVA chuẩn có thể xây bằng `aov()`/`lm()` nếu giả định phù hợp.
- Hậu kiểm tất cả cặp có thể dùng `TukeyHSD()` cho trường hợp được hỗ trợ.
- Khi có covariate, dùng các **estimated marginal means/contrasts** từ mô hình phù hợp và áp dụng điều chỉnh multiplicity có chủ đích.
- Không chỉ chuyển tên hàm từ Python sang R; phải giữ đúng **estimand, dữ liệu, phương sai, family và chiều so sánh**.

## 14. Bài tập thực hành

**Bài 1 — Omnibus không chỉ cặp.** Với bốn trung bình A=20, B=21, C=25, D=26 phút, ANOVA cho p<0,001. Có được kết luận ngay cả sáu cặp khác biệt không? Viết lại đúng giả thuyết null và đối thuyết của ANOVA.

**Bài 2 — Số cặp.** Khi có bốn nhóm, liệt kê đủ sáu cặp. Nếu có sáu nhóm, có bao nhiêu cặp? Vì sao số cặp tăng nhanh làm multiplicity cần được chú ý?

**Bài 3 — Chọn family.** Trước khi thu thập outcome, nhóm vận hành chỉ quan tâm ba phương án B/C/D so với quy trình chuẩn A. Family phù hợp gồm các cặp nào? Nêu một cách điều chỉnh và phân biệt cách đó với khảo sát mọi cặp.

**Bài 4 — Tính ANOVA bằng tay.** Từ bảng tám yêu cầu/nhóm, tính grand mean, \(SS_B\), \(SS_W\), bậc tự do, \(MSE\) và \(F\). Kết quả có khớp \(F\approx40,44\) không?

**Bài 5 — Chênh và dấu.** Viết sáu chênh theo chiều **nhóm 2 − nhóm 1**. Với A–C=+5, quy trình nào nhanh hơn trong mẫu? Nếu báo ngược **A − C**, dấu đổi thế nào?

**Bài 6 — CI đồng thời.** Với nửa độ rộng Tukey khoảng 1,79 phút, lập CI cho cặp A–B, A–C, B–C, C–D. Cặp nào có CI không chứa 0? Không bác bỏ A–B có chứng minh hai nhóm tương đương không?

**Bài 7 — Ngưỡng vận hành.** Cặp B–C có chênh mẫu +4 phút và CI khoảng [+2,21; +5,79]. Nếu yêu cầu cận dưới CI **>3 phút** mới chấp nhận lợi ích, cặp này đạt chưa? Cặp A–C thì sao?

**Bài 8 — Phương sai khác nhau.** Nếu phương sai và cỡ mẫu nhóm rất khác, tại sao Tukey HSD chuẩn có thể không phù hợp? Nêu lựa chọn omnibus và hậu kiểm thay thế. Welch t theo cặp + Holm có phải cùng một thủ tục với Games–Howell không?

**Bài 9 — Kiểm soát FWER.** Với sáu p-value, ngưỡng Bonferroni cho family 5% là bao nhiêu? Vì sao không được diễn giải 26,5% như xác suất sai chính xác của sáu phép t dùng chung các nhóm?

**Bài 10 — Phụ thuộc.** Nếu mỗi nhân viên xử lý nhiều yêu cầu và quy trình được phân theo nhân viên, việc coi mọi yêu cầu độc lập có thể làm sai gì? Nêu một thiết kế/phương pháp thích hợp hơn.

**Bài 11 — Chọn phương pháp theo câu hỏi.** Với một outcome thứ bậc và nhiều nhóm độc lập, sau Kruskal–Wallis nên cân nhắc phép hậu kiểm nào? Có thể luôn gọi kết quả là chênh trung vị không? Khi nào nên dùng equivalence test?

**Bài 12 — Ghi chú cho quản lý.** Viết đoạn ngắn gồm kết quả omnibus, family sáu cặp, cặp khác biệt, cặp chưa đủ bằng chứng, ngưỡng 3 phút và giới hạn trước rollout. Không tuyên bố nhân quả khi chưa đủ điều kiện.

### Đáp án tự đối chiếu

1. **Bài 1:** **Không.** \(H_0:\mu_A=\mu_B=\mu_C=\mu_D\); đối thuyết có **ít nhất một** trung bình khác. Cần hậu kiểm cặp với kiểm soát multiplicity.
2. **Bài 2:** A–B, A–C, A–D, B–C, B–D, C–D. Với sáu nhóm: \(6\times5/2=\boxed{15}\) cặp.
3. **Bài 3:** Family trước nghiên cứu gồm **A–B, A–C, A–D**; cân nhắc **Dunnett** theo giả định, hoặc **Holm trên ba phép so sánh**. Khác với mọi cặp ở phạm vi câu hỏi/giả thuyết kiểm định.
4. **Bài 4:** Grand mean **23**; \(SS_B=208\), \(SS_W=48\); \(df_B=3\), \(df_W=28\); \(MSE=48/28\approx1,7143\); \(F\approx40,44\).
5. **Bài 5:** Theo chiều nhóm 2 − nhóm 1: **+1, +5, +6, +4, +5, +1** phút. C dương so với A nghĩa **C chậm hơn A 5 phút trong mẫu**; A − C = −5 phút.
6. **Bài 6:** A–B khoảng **[−0,79;2,79]**; A–C **[3,21;6,79]**; B–C **[2,21;5,79]**; C–D **[−0,79;2,79]**. A–C/B–C loại 0; A–B/C–D không. Không bác bỏ khác biệt **không** chứng minh tương đương.
7. **Bài 7:** **B–C chưa đạt** quy tắc cận dưới >3 vì cận dưới khoảng 2,21. **A–C đạt** vì cận dưới khoảng 3,21. Đều là kết luận trong phạm vi mô hình minh họa.
8. **Bài 8:** Dữ liệu phương sai không đồng nhất nên cân nhắc **Welch ANOVA**, sau đó **Games–Howell** hoặc **Welch từng cặp + Holm**. Hai hậu kiểm này khác thủ tục và cách tạo p/CI, không dùng tên thay nhau.
9. **Bài 9:** Bonferroni \(0,05/6\approx\boxed{0,00833}\). Con số 26,5% dựa vào phép tính **độc lập**; các so sánh chia sẻ nhóm nên thường phụ thuộc.
10. **Bài 10:** Sự phụ thuộc trong nhân viên có thể làm **SE quá nhỏ, CI quá hẹp và p-value quá lạc quan**. Cân nhắc randomize theo nhân viên/cluster, mô hình hỗn hợp hoặc sai số chuẩn theo cụm đúng thiết kế.
11. **Bài 11:** Có thể dùng **Dunn** với điều chỉnh nhiều so sánh và xử lý ties. Kết luận là theo phân phối/rank; không mặc định là chênh trung vị khi hình dạng nhóm khác nhau. Nếu cần chứng minh khác biệt **đủ nhỏ**, dùng phép **tương đương** với biên xác định trước.
12. **Bài 12:** Ví dụ: “ANOVA cho F(3,28)≈40,44 (p<0,001). Tukey trên family sáu cặp cho bằng chứng khác nhau ở A–C, A–D, B–C, B–D; chưa đủ bằng chứng ở A–B và C–D. Cận dưới CI vượt ngưỡng cải thiện 3 phút ở A–C, A–D và B–D. Kết luận này chỉ áp dụng dưới giả định thiết kế và đo lường; cần xem độ khó yêu cầu, phụ thuộc theo nhân viên, chi phí/guardrail và dữ liệu đại diện trước khi triển khai.”

## 15. Checklist trước khi gửi kết quả hậu kiểm

- [ ] Đã xác định **đơn vị quan sát, đối tượng suy luận, nhóm, kỳ đo, outcome và chiều tốt/xấu**.
- [ ] Đã kiểm tra **grain, khóa, dữ liệu thiếu, các yêu cầu chưa hoàn tất và đơn vị đo**.
- [ ] Có lý do cho **omnibus/mô hình** đã chọn, gồm giả định độc lập, phương sai và phân phối.
- [ ] Biết chính xác kiểm định tổng thể bác bỏ **giả thuyết nào**, không suy thành mọi cặp khác.
- [ ] Family so sánh được **định nghĩa trước** theo câu hỏi hoặc ghi rõ hậu nghiệm/khám phá.
- [ ] Số cặp được liệt kê và đối soát: với \(k\) nhóm, mọi cặp là \(k(k-1)/2\).
- [ ] Phương pháp hậu kiểm phù hợp với **câu hỏi và giả định**: Tukey, Dunnett, Welch/GH, Holm hoặc Dunn.
- [ ] Multiplicity được xử lý; không báo p thô như đã có kiểm soát FWER.
- [ ] Với mỗi cặp, báo **n mỗi nhóm, trung bình, chênh có dấu, đơn vị, CI và p đã hiệu chỉnh**.
- [ ] Không dùng “không ý nghĩa” làm bằng chứng nhóm bằng nhau hoặc tương đương.
- [ ] Nếu ngưỡng nghiệp vụ khác 0, so **CI/hiệu ứng** với ngưỡng thay vì chỉ đọc p-value.
- [ ] Không bỏ qua các cặp đã xét nhưng kết quả không thuận lợi.
- [ ] Nếu dùng nhiều thời điểm, nhiều phân khúc hoặc nhiều metric, xét **multiplicity** của toàn quy trình.
- [ ] Không gọi khác biệt giữa nhóm là **tác động nhân quả** nếu thiếu thiết kế và giả định nhận diện.
- [ ] Khuyến nghị kinh doanh có **guardrail, chi phí, tính đại diện và rủi ro triển khai**.

## Ghi nhớ

- **Omnibus ANOVA bác bỏ chỉ cho biết ít nhất một trung bình khác**, không tự chỉ ra cặp và không chứng minh mọi cặp khác.
- **Chọn family theo quyết định cần đưa ra**: tất cả cặp, so với control hay một tương phản định trước. Đừng chọn cặp thuận lợi sau khi nhìn kết quả rồi coi là đã chốt.
- **Hậu kiểm phải kiểm soát nhiều phép thử**. Tukey phù hợp với all-pairs trong ANOVA có giả định, Dunnett cho so control, Holm cho một family p-value hợp lệ, Games–Howell khi phương sai khác nhau.
- **P-value và CI phải đi kèm hiệu ứng theo đơn vị gốc**. Cặp khác 0 về thống kê chưa chắc vượt **ngưỡng giá trị nghiệp vụ**.
- **Không bác bỏ không có nghĩa tương đương**, và kiểm định tổng thể không có ý nghĩa không mặc nhiên vô hiệu hóa mọi tương phản đã định trước.
- **Kiểm tra grain, độc lập và độ bao phủ trước khi kiểm định**; tăng số phép thử hoặc đổi phương pháp không chữa được dữ liệu sai.
- **Kết luận thận trọng:** trong ví dụ A/B/C/D, bốn cặp chéo có bằng chứng khác trung bình; chỉ A–C, A–D, B–D vượt quy tắc cận dưới CI >3 phút.

Tư duy **“đặt đúng câu hỏi → chốt family so sánh → chọn hậu kiểm phù hợp → kiểm soát sai lầm → đọc chênh và CI → so với giá trị kinh doanh → nêu giới hạn”** giúp người làm DATA_ANALYTICS đi từ một kết quả kiểm định tổng thể tới các quyết định có thể kiểm chứng, thay vì chọn một vài dấu sao thống kê làm câu chuyện.
