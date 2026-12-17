# Đề xuất triển khai, thử lại hoặc dừng dựa trên toàn bộ bằng chứng

> **Chương:** Đọc kết quả A/B test  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Câu hỏi cuối của A/B test không phải “p-value có nhỏ hơn 0,05 không?”

Sau một A/B test giao diện xác nhận thuê, nhóm sản phẩm có thể nhận được một bảng cho thấy tỷ lệ hoàn tất của B cao hơn A và p-value nhỏ. Tuy nhiên, trong cùng kỳ, B cũng có thể làm tăng **đơn bị hủy**, **liên hệ hỗ trợ** hoặc **lỗi thanh toán**. Một quyết định chỉ dựa trên p-value của KPI chính có thể gây thiệt hại ròng.

Bài này trả lời một câu hỏi hành động:

> **Trước toàn bộ dữ liệu và các giới hạn hiện có, nên triển khai B, thiết kế thử nghiệm lại, hay dừng phiên bản B hiện tại?**

Ba hành động cần được hiểu chính xác:

- **Triển khai có kiểm soát:** có đủ căn cứ kỹ thuật, thống kê và kinh doanh để mở rộng B **theo từng giai đoạn**, với giám sát và khả năng rollback.
- **Thử lại / thu thập bằng chứng mới:** kết quả hiện tại chưa phân biệt được lợi ích đáng kể với hiệu ứng quá nhỏ hoặc tác hại; nhưng giá trị của thông tin bổ sung có thể cao hơn chi phí thử thêm.
- **Dừng phiên bản B hiện tại:** có vấn đề chất lượng, rủi ro vận hành hoặc bằng chứng về thiệt hại/giá trị ròng không đạt yêu cầu, khiến **không nên tiếp tục rollout nguyên trạng**.

Ngoài ba lựa chọn trên, báo cáo có thể cần trạng thái **“tạm giữ kết luận — dữ liệu chưa hợp lệ”**. Đây là một trạng thái **QA**, không được biến thành “B không hiệu quả” hoặc “cần chạy thêm đến khi p nhỏ”.

**Điểm cốt lõi:** chất lượng dữ liệu, đại lượng nhân quả, độ bất định, KPI bảo vệ, hiệu quả kinh tế, khả năng tổng quát hóa và khả năng đảo ngược đều ảnh hưởng đến khuyến nghị.

**Mọi con số, chi phí và tình huống trong bài là dữ liệu học tập giả định**, không phải kết quả A/B test của doanh nghiệp thực.

### Sau bài học, người học có thể

1. Tập hợp một **evidence pack** từ dữ liệu A/B đã chốt thay vì chọn từng chỉ số thuận lợi.
2. Đánh giá điều kiện có thể **diễn giải nhân quả** và tính hợp lệ của phân tích ITT.
3. Tính tỷ lệ, chênh lệch tuyệt đối, p-value, khoảng tin cậy và **độ bất định của KPI bảo vệ**.
4. Phân biệt **có bằng chứng khác biệt** với **đủ lớn để triển khai** và **đủ an toàn**.
5. Lập mô hình lợi ích ròng đơn giản, kiểm tra giả định và kịch bản bất lợi.
6. Đưa ra đề xuất **triển khai / thử lại / dừng** cùng điều kiện kích hoạt và người chịu trách nhiệm.
7. Trình bày các tình huống giả định độc lập mà không ghép nhầm mẫu số, KPI hoặc phép kiểm định.
8. Tái lập phép tính qua mã Python/R và viết một **decision memo** có thể kiểm toán.

## 2. Xác định quyết định và estimand trước khi đọc bảng kết quả

Giả sử A là giao diện xác nhận thuê hiện tại, B là giao diện mới. User đủ điều kiện được phân bổ ngẫu nhiên **50/50** vào A/B, một lần theo ID ổn định.

**Câu hỏi nhân quả chính:**

> Nếu một người dùng đủ điều kiện được **phân bổ B thay vì A**, xác suất có ít nhất một đơn thuê hoàn tất hợp lệ trong **14 ngày sau phân bổ** thay đổi bao nhiêu?

Đặt:

- \(Z_i=1\) nếu user \(i\) được **phân bổ B**; \(Z_i=0\) nếu phân bổ A.
- \(Y_i(z)\in\{0,1\}\) là outcome tiềm năng theo việc phân bổ \(z\).
- \(p_B=E[Y(1)]\), \(p_A=E[Y(0)]\) trong quần thể đủ điều kiện.
- \(\Delta_C=p_B-p_A\): chênh lệch **tỷ lệ hoàn tất**, đơn vị **điểm phần trăm (pp)** khi nhân 100.
- \(\Delta_K\): chênh lệch **tỷ lệ user có ít nhất một đơn hủy**, B−A.
- \(\Delta_H\): chênh lệch **tỷ lệ user cần hỗ trợ ít nhất một lần**, B−A.

**Estimand chính là ITT** (*intention-to-treat*): tác động của việc **được phân bổ B**, không phải chỉ tác động lên người đã mở trang B.

Với mỗi outcome, **mẫu số là toàn bộ user được random hóa hợp lệ ở nhánh tương ứng**, sau khi bảo đảm cửa sổ dữ liệu chín và điều kiện eligibility được xác định trước treatment.

Một user có ba đơn COMPLETED vẫn chỉ có `completed_14d=1`. Một user không mở B vẫn ở nhánh B trong phân tích ITT. Nếu loại những người không tương tác sau random, tính so sánh do ngẫu nhiên hóa có thể bị phá vỡ.

## 3. Hợp đồng phân tích và các ngưỡng quyết định minh họa

Bài dùng **ba tình huống độc lập** ký hiệu **S, R, L**. Chúng **không phải ba phân khúc hay ba lần nhìn** của cùng một thử nghiệm; **không cộng dồn mẫu** giữa chúng.

Để thấy rõ logic lựa chọn, giả sử mỗi tình huống có protocol tương tự:

| Hạng mục | Quy tắc minh họa đã chốt trước khi mở kết quả |
| --- | --- |
| Assignment | A/B **1:1**, user-level, sticky qua phiên và thiết bị |
| Quần thể | User đủ điều kiện theo tiêu chí xác định **trước random** |
| Phân tích chính | **ITT** theo assignment đầu hợp lệ |
| KPI chính | `completed_14d` — user có ≥1 COMPLETED hợp lệ trong 14 ngày |
| KPI bảo vệ 1 | `cancelled_user_14d` — user có ≥1 đơn hủy trong 14 ngày |
| KPI bảo vệ 2 | `support_user_14d` — user có ≥1 liên hệ hỗ trợ trong 14 ngày |
| Maturity | Tất cả user đủ 14 ngày; event nguồn hoàn chỉnh tại snapshot |
| Giả thuyết chính | \(H_0:\Delta_C=0\), \(H_1:\Delta_C\ne0\) |
| Thủ tục chính | Kiểm định z hai tỷ lệ hai phía, **\(\alpha=0{,}05\)**; báo **CI Newcombe score 95%** cho \(\Delta_C\) |
| Mức hiệu quả cần cân nhắc | **+1,5 pp** là ngưỡng hiệu quả tối thiểu theo chính sách ra quyết định giả định; **khác MDE dùng tính cỡ mẫu** |
| Giới hạn tổn hại từng guardrail | Mức tăng tối đa chấp nhận được **+1 pp** cho \(\Delta_K\) và \(\Delta_H\) |
| Bảo đảm guardrails | Mỗi guardrail có **cận trên một phía 97,5%** theo công thức Wald xấp xỉ; hai cận dùng **Bonferroni** cho mục tiêu đồng thời 95% nếu điều kiện kỹ thuật đúng |
| Quy tắc rollout minh họa | QA đạt; KPI chính có bằng chứng tích cực và CI dưới **>+1,5 pp**; cận trên từng guardrail **<+1 pp**; lợi ích ròng kỳ vọng dương; có cơ chế triển khai từng bước |
| Quy tắc thử lại | Bằng chứng chưa kết luận, **không có tổn hại rõ ràng khiến phải dừng ngay**, thông tin mới có giá trị, thiết kế thử lại khả thi |
| Quy tắc dừng phiên bản | Tác hại vận hành nghiêm trọng, guardrail bất lợi hoặc lợi ích ròng không chấp nhận được theo thẩm quyền quyết định |
| Trạng thái đặc biệt | **HOLD / INVALID:** SRM, dữ liệu hoặc randomization chưa đủ tin cậy; **không** kết luận thắng/thua |

Các con số \(\alpha\), +1,5 pp và +1 pp là **giả định hướng dẫn** để học cách gắn thống kê với quyết định. Trong doanh nghiệp thật, ngưỡng phải dựa trên **chi phí sai lầm, tác động người dùng, khả năng rollback và cơ chế phê duyệt**, không được chọn lại sau khi đã xem kết quả.

**Giới hạn của quy tắc này:** bài chỉ minh họa một KPI chính và hai guardrails đã nêu. Nếu còn guardrail bắt buộc hoặc nhiều KPI xác nhận khác, phải cập nhật họ kiểm định, tiêu chí an toàn và cách ra quyết định từ trước.

## 4. Một bảng tổng hợp cho cả ba tình huống độc lập

Mỗi tình huống tự đứng riêng, cùng đơn vị **user đã phân bổ hợp lệ**, với toàn bộ outcome 14 ngày đã hoàn chỉnh **theo giả định dữ liệu học tập**.

| Tình huống | Nhánh | User ITT | Completed ≥1 | Cancelled ≥1 | Support ≥1 |
| --- | --- | ---: | ---: | ---: | ---: |
| **S — kết quả chính tốt, guardrails xấu** | A | **3.500** | **700** | **210** | **350** |
| S | B | **3.500** | **805** | **280** | **420** |
| **R — còn bất định lớn** | A | **800** | **160** | **48** | **80** |
| R | B | **800** | **174** | **48** | **80** |
| **L — ứng viên mở rộng có kiểm soát** | A | **5.000** | **1.000** | **300** | **500** |
| L | B | **5.000** | **1.200** | **295** | **490** |

Mỗi cột đếm **số user có ít nhất một loại sự kiện**, nên **các nhóm completed/cancelled/support có thể chồng lấn user**; không cộng ba tử số để suy ra “số user có vấn đề”. Các phép tính tỷ lệ chỉ so cùng KPI giữa A và B.

Các tình huống là **ba thử nghiệm giả định độc lập** để minh họa **ba kiểu quyết định**. Không suy luận A/B case L là kết quả của việc tiếp tục case R hoặc đã sửa case S; khi muốn mô tả một chuỗi thử nghiệm thật phải có giao thức và dữ liệu riêng.

## 5. Evidence pack: những gì bắt buộc phải xem cùng nhau

Một gói bằng chứng dùng để quyết định nên có đủ các lớp sau:

| Lớp bằng chứng | Nội dung | Vì sao cần |
| --- | --- | --- |
| **Tính hợp lệ thiết kế** | Randomization unit, assignment logs, sample ratio, contamination, trùng user | Không có so sánh đáng tin nếu phân bổ lỗi |
| **Eligibility và ITT** | Tiêu chí trước random, số user từng nhánh, loại trừ có lý do | Tránh chọn lọc hậu treatment |
| **Độ hoàn chỉnh outcome** | Window 14 ngày, data-as-of, watermark, log trễ, tình trạng missing | Vắng event không tự bằng outcome 0 |
| **KPI chính** | \(n_A,x_A,n_B,x_B\), \(\hat\Delta_C\), CI, p, chiều hiệu ứng | Đo lợi ích mục tiêu và bất định |
| **Guardrails** | Hủy, hỗ trợ, lỗi thanh toán, sự cố; hiệu ứng và cận bất định | Lợi ích có thể đi kèm tổn hại |
| **Giá trị kinh doanh** | Đóng góp biên, chi phí, quy mô người chịu tác động | p nhỏ không đồng nghĩa lợi nhuận |
| **Phân tích nhạy cảm** | Khác biệt theo cohort, dữ liệu thiếu, trọng số, model | Đánh giá độ bền của kết luận |
| **Bội số/nhìn nhiều lần** | Số KPI, phân khúc, thời điểm nhìn và method | Tránh p-hacking và lỗi loại I bị phóng đại |
| **Khả năng triển khai** | Sự cố, tải hệ thống, rollback, tác động nhóm dễ tổn thương | Một tác động dương không đủ cho go-live |
| **Phạm vi suy rộng** | Thời kỳ, vùng, loại tài sản, traffic rollout | Không tự áp kết quả test nhỏ lên mọi thị trường |

**Thiếu một lớp quan trọng không nhất thiết nghĩa B tệ**. Có thể nghĩa **chưa được phép kết luận**, cần làm rõ trước khi ra quyết định.

## 6. Cửa kiểm tra số 1: dữ liệu có đáng tin để phân tích không?

Trước khi nhìn `lift`, thực hiện **data quality gate**.

### 6.1. Assignment và SRM

Với random 1:1, số user được phân bổ A/B dự kiến xấp xỉ nhau. Cả ba ví dụ đều có `n_A=n_B` nên **không có dấu hiệu SRM theo tổng số**; nhưng điều này **không chứng minh** routing và assignment luôn đúng.

Cần kiểm tra:

- Một user có nhiều assignment hoặc xuất hiện cả A/B không?
- Sticky assignment có giữ nguyên trên nhiều thiết bị không?
- Có loại user sau assignment khác nhau giữa hai nhánh không?
- Lỗi tracking có làm assignment B biến mất nhiều hơn A không?
- Kiểm tra SRM dùng **tỷ lệ cấu hình thực tế**, không mặc định 50/50 nếu hệ thống khác.

Có thể dùng **chi-square SRM** trên counts và ngưỡng cảnh báo vận hành đã chốt (chẳng hạn `p_SRM<0,001`), nhưng **p lớn không chứng minh** việc random hóa đúng về mọi mặt.

### 6.2. Outcome maturity và mẫu số

Với từng người:

\[
\mathrm{window}_i=[t_{assign,i},t_{assign,i}+14\times24\text{ giờ}).
\]

- **Đủ cửa sổ + nguồn hoàn chỉnh + không có COMPLETED:** outcome 0.
- **Chưa đủ cửa sổ:** outcome **chưa trưởng thành**, không phải 0.
- **Nguồn còn backlog:** outcome **chưa xác minh**, không phải 0.
- **Event trùng:** khử trùng event, **không nhân tử số**.
- **Không có order:** giữ user trong mẫu số ITT.

**Nếu nguồn chưa hoàn chỉnh, kết luận tốt nhất là HOLD**, không phải kéo dài thử nghiệm cho đến khi B đạt ngưỡng thống kê.

### 6.3. Một flow table không thể bỏ qua

~~~text
Eligible trước random
    ↓
Assigned A/B hợp lệ, unique user
    ↓
Maturity đầy đủ 14 ngày và nguồn hoàn chỉnh?
    ├── Không → DATA HOLD / điều tra
    └── Có  → Outcome completed/cancel/support user-level
                ↓
               So n, x, tỷ lệ, guardrails, missingness
                ↓
               Phân tích theo protocol đã chốt
~~~

Phải lưu **số user loại vì không đủ điều kiện trước random**, số assignment lỗi, số chưa maturity, số missing outcome và lý do **theo nhánh**. Không xóa người B không mở giao diện hoặc người A không hoàn tất để “cân” kết quả.

## 7. Cửa kiểm tra số 2: KPI chính của tình huống S có cải thiện không?

Đối với **case S**:

| Nhánh | Completed | Mẫu số ITT | Tỷ lệ |
| --- | ---: | ---: | ---: |
| A | 700 | 3.500 | **20%** |
| B | 805 | 3.500 | **23%** |

Hiệu ứng mẫu:

\[
\hat p_A=\frac{700}{3500}=0{,}20,\qquad
\hat p_B=\frac{805}{3500}=0{,}23,
\]

\[
\boxed{\hat\Delta_C=0{,}23-0{,}20=+0{,}03=+3\ \text{pp}.}
\]

**Tăng tương đối** so với tỷ lệ A:

\[
\frac{0{,}23-0{,}20}{0{,}20}=\boxed{15\%}.
\]

**Không gọi +3 pp là “tăng 3% tương đối”**; hai thang đo khác nhau.

Với \(H_0:p_A=p_B\) và kiểm định hai tỷ lệ pooled hai phía:

\[
\hat p_{pool}=\frac{700+805}{3500+3500}
=\frac{1505}{7000}
=0{,}215,
\]

\[
SE_0=\sqrt{0{,}215(1-0{,}215)
\left(\frac{1}{3500}+\frac{1}{3500}\right)}
\approx0{,}00982.
\]

\[
Z=\frac{0{,}03}{0{,}00982}\approx\boxed{3{,}055},
\]

\[
\boxed{p_{\text{hai phía}}\approx0{,}0023}.
\]

Ở \(\alpha=0{,}05\) đã chốt, đây là **bằng chứng bác bỏ giả thuyết hai tỷ lệ bằng nhau** theo các điều kiện của kiểm định.

### Khoảng tin cậy và mức lợi ích

Khoảng **Newcombe score 95%** minh họa cho \(\Delta_C\):

\[
\boxed{CI_{95\%}(\Delta_C)\approx[+1{,}07,\ +4{,}93]\ \text{pp}.}
\]

Kết quả:

- Khoảng không chứa 0; cùng hướng với kiểm định chính trong case này.
- **Ngưỡng thực hành +1,5 pp** lại **nằm trong khoảng**, vì cận dưới khoảng **+1,07 pp**.
- Do đó **chưa đủ căn cứ từ khoảng này để khẳng định hiệu ứng thật vượt +1,5 pp** theo quy tắc rollout đã định trước.
- Ngay cả khi vượt ngưỡng, vẫn phải kiểm tra **guardrails** và lợi ích kinh tế.

**P-value nhỏ không phải xác suất B thành công là 99,77%**, và CI không thể được diễn giải như posterior probability 95% của tham số trong khoảng theo nghĩa frequentist.

## 8. Cửa kiểm tra số 3: KPI bảo vệ có xuất hiện tổn hại không?

Hai guardrails của **case S**:

| KPI user-level | A | B | Chênh B−A |
| --- | ---: | ---: | ---: |
| Có ≥1 đơn hủy trong 14 ngày | 210/3500 = **6%** | 280/3500 = **8%** | **+2 pp** |
| Có ≥1 liên hệ hỗ trợ trong 14 ngày | 350/3500 = **10%** | 420/3500 = **12%** | **+2 pp** |

Nếu dùng **Wald CI hai phía 95% để mô tả độ bất định**, với hai tỷ lệ độc lập:

\[
SE(\hat\Delta)
=\sqrt{\frac{\hat p_A(1-\hat p_A)}{n_A}
+\frac{\hat p_B(1-\hat p_B)}{n_B}},
\]

thì:

- **Hủy:** \(SE_K=\sqrt{(0{,}06\cdot0{,}94+0{,}08\cdot0{,}92)/3500}\approx0{,}00609\); CI khoảng **[+0,81; +3,19] pp**.
- **Hỗ trợ:** \(SE_H=\sqrt{(0{,}10\cdot0{,}90+0{,}12\cdot0{,}88)/3500}\approx0{,}00748\); CI khoảng **[+0,53; +3,47] pp**.

**Cả hai ước lượng quan sát đều bất lợi** và khoảng minh họa không chứa 0.

Tuy nhiên, **ngưỡng bảo vệ** được chốt là **tăng không quá +1 pp**, nên phải đánh giá đúng **biên +1 pp**, không chỉ hỏi guardrail có khác 0 hay không.

### Cận trên một phía có kiểm soát hai guardrail

Với **hai** guardrail, chia mức lỗi tổng 5% theo Bonferroni: mỗi phép đánh giá an toàn có **\(\alpha_i=0{,}025\)** một phía.

Cận trên Wald một phía với \(z_{0{,}975}\approx1{,}96\):

\[
\boxed{
U_g=\hat\Delta_g+1{,}96\,SE(\hat\Delta_g).
}
\]

- **Case S — hủy:** \(U_K\approx+3{,}19\) pp.
- **Case S — hỗ trợ:** \(U_H\approx+3{,}47\) pp.

**Cả hai đều không đạt điều kiện \(U_g<+1\) pp**. Đây là một thất bại rõ của **cổng chứng nhận an toàn theo protocol giả định**, dù KPI chính có p nhỏ.

**Không diễn giải rằng ta đã chứng minh xác suất tổn hại vượt +1 pp bằng 95%**: đó là cách diễn giải không đúng frequentist. Cũng không thể từ việc cận trên lớn hơn +1 suy luận chắc chắn hiệu ứng thật lớn hơn +1. Ta chỉ nói **chưa loại trừ tổn hại vượt biên chấp nhận được** bằng thủ tục đã chốt.

### Vì sao không dùng “guardrail p>0,05 = an toàn”?

Một kiểm định bằng nhau không bác bỏ **không chứng minh** B không làm tăng lỗi quá ngưỡng. Nếu cần **chứng nhận không thua kém** trên KPI bảo vệ, phải đặt giả thuyết về **biên tổn hại** và tính cận một phía/kiểm định non-inferiority phù hợp. Cần ghi rõ thiết kế, sai số, số phép kiểm định và ngưỡng từ trước.

## 9. Cửa kiểm tra số 4: lợi ích kinh doanh ròng

Một cải thiện hoàn tất có thể **không có lợi** nếu kéo theo nhiều đơn hủy và nhiều yêu cầu hỗ trợ.

Giả sử doanh nghiệp thống nhất mô hình **đóng góp biên đơn giản cho 10.000 user mới đủ điều kiện** trong một đợt triển khai tiếp theo:

| Tham số giả định | Đơn vị | Giá trị |
| --- | --- | ---: |
| \(N\) | User dự kiến của đợt rollout | **10.000 user** |
| \(M_C\) | Lợi nhuận đóng góp tăng thêm trên một user completed tăng thêm | **80.000 VND/user** |
| \(L_K\) | Chi phí biên của một user có hủy tăng thêm | **100.000 VND/user** |
| \(L_H\) | Chi phí biên của một user cần hỗ trợ tăng thêm | **20.000 VND/user** |
| \(C_{\mathrm{rollout}}\) | Chi phí cố định để triển khai/giám sát | **2.000.000 VND** |

**Điều kiện mô hình:** ba khoản là những **đóng góp/chi phí biên không bị ghi nhận trùng trong kế toán**. Vì một user có thể vừa completed vừa cancelled/supported, cần kiểm tra tránh cộng/trừ cùng một chi phí hai lần trong dự án thật.

Với các hiệu ứng **B−A**, giá trị tăng thêm kỳ vọng cho cohort mục tiêu, nếu tác động có thể suy rộng và đơn vị tiền tệ hợp lệ:

\[
\boxed{
V(\Delta_C,\Delta_K,\Delta_H)
=N(M_C\Delta_C-L_K\Delta_K-L_H\Delta_H)
-C_{\mathrm{rollout}}.
}
\]

Case S có:

\[
\Delta_C=+0{,}03,\quad
\Delta_K=+0{,}02,\quad
\Delta_H=+0{,}02.
\]

Số user thay đổi dự kiến:

- **300** user completed tăng thêm.
- **200** user có hủy tăng thêm.
- **200** user cần hỗ trợ tăng thêm.

Tác động ước tính:

\[
\begin{aligned}
V_S
&=300(80.000)-200(100.000)-200(20.000)-2.000.000\\
&=24.000.000-20.000.000-4.000.000-2.000.000\\
&=\boxed{-2.000.000\ \text{VND}}.
\end{aligned}
\]

**Kết quả âm là một tính toán kịch bản giả định**, không phải chứng minh lợi nhuận tương lai chắc chắn âm. Các hiệu ứng là ước lượng có bất định, chi phí và cơ cấu người dùng tương lai có thể thay đổi.

Với case S, **cả cổng hiệu quả kinh doanh, cổng guardrail và cận dưới tác động chính đều chưa đạt** tiêu chuẩn rollout của protocol minh họa.

## 10. Phân tích độ nhạy: khi nào +3 pp chưa đủ?

Một bản phân tích tốt không dừng ở **một phép nhân kỳ vọng**. Cần hỏi quyết định đổi như thế nào khi giả định kinh doanh hoặc hiệu ứng đổi.

Giữ chi phí biên \(M_C=80.000\), \(L_K=100.000\), \(L_H=20.000\), chi phí cố định 2 triệu VND và số user 10.000.

| Giả định hiệu ứng \((\Delta_C,\Delta_K,\Delta_H)\) | Diễn giải | Giá trị ròng \(V\) |
| --- | --- | ---: |
| **(+3 pp, +2 pp, +2 pp)** | Điểm ước lượng case S | **−2.000.000 VND** |
| **(+3 pp, +0 pp, +0 pp)** | Không phát sinh guardrail | **+22.000.000 VND** |
| **(+1,5 pp, +2 pp, +2 pp)** | Hoàn tất chỉ tăng nửa mức điểm | **−14.000.000 VND** |
| **(+4 pp, +2 pp, +2 pp)** | Hoàn tất tăng mạnh hơn | **+6.000.000 VND** |
| **(+3 pp, +1 pp, +1 pp)** | Giảm được một phần tổn hại | **+10.000.000 VND** |

Ví dụ hàng (+1,5 pp, +2 pp, +2 pp):

\[
150(80.000)-200(100.000)-200(20.000)-2.000.000
=12.000.000-20.000.000-4.000.000-2.000.000
=-14.000.000.
\]

**Những hàng này không phải kết quả quan sát khác nhau**, mà là các **kịch bản phản thực để thử độ nhạy**. Không chọn một hàng thuận lợi nhất rồi gọi đó là dự báo chắc chắn.

### Không cộng ba cận CI đơn lẻ để tự tuyên bố “95% downside”

Các hiệu ứng completed, canceled và support thường **tương quan** vì đo trên cùng user. Nếu muốn khoảng bất định cho \(V\):

- Có thể dùng bootstrap ở **đúng cấp randomization** (user nếu giả định độc lập user phù hợp) và tái tính cả ba hiệu ứng **cùng một lần resample**.
- Hoặc dùng mô hình chung/covariance theo thiết kế.
- Nếu random theo cụm, cần bootstrap hoặc phương pháp theo **cụm**, không tự resample user độc lập.
- Nếu đã chọn kết quả sau nhiều phân tích hoặc có sequential stopping, phải xét phương pháp phù hợp.

Một **CI riêng cho từng KPI** không tự đưa ra CI đồng thời hay phân phối xác suất hậu nghiệm cho tổng lợi ích.

## 11. Quy tắc quyết định: một cổng không đạt cũng có thể chặn rollout

Một quy trình minh họa:

~~~mermaid
flowchart TD
    A["A/B test kết thúc theo protocol"] --> B{"Randomization, ITT, nguồn và maturity hợp lệ?"}
    B -->|Không| Q["HOLD: QA và điều tra; không kết luận hiệu quả"]
    B -->|Có| C{"Có sự cố an toàn nghiêm trọng?"}
    C -->|Có| S["STOP/ROLLBACK bản B theo runbook"]
    C -->|Không| D{"Guardrails vượt rủi ro chấp nhận hoặc net value âm rõ?"}
    D -->|Có| S2["DỪNG B hiện tại; tìm nguyên nhân và thiết kế lại"]
    D -->|Chưa kết luận| R["THỬ LẠI nếu thông tin bổ sung đáng giá"]
    D -->|Không| E{"Bằng chứng hiệu quả và cận dưới vượt ngưỡng?"}
    E -->|Không| R
    E -->|Có| F{"Lợi ích ròng, phạm vi áp dụng, rollback đạt?"}
    F -->|Có| G["TRIỂN KHAI TỪNG GIAI ĐOẠN + giám sát"]
    F -->|Không| R2["HOLD hoặc tái thiết kế quyết định"]
~~~

**Sơ đồ là khung quản trị, không là thuật toán thống kê phổ quát.** Việc an toàn nghiêm trọng cần ưu tiên theo quy trình vận hành, không chờ đủ mẫu để kiểm định.

Một cổng “không đạt” có thể có hai nghĩa khác nhau:

1. **Có bằng chứng rủi ro/thiệt hại khó chấp nhận:** không nên tiếp tục B nguyên trạng.
2. **Chưa đủ bằng chứng để chứng nhận rủi ro nhỏ:** cân nhắc thêm dữ liệu hoặc thiết kế đo an toàn tốt hơn.

Không đánh đồng **“chưa chứng minh an toàn”** với **“đã chứng minh có hại hơn biên +1 pp”**. Nhưng chính sách rollout có thể yêu cầu **bằng chứng an toàn**, nên chưa đạt vẫn đủ để **không cho rollout**.

## 12. Kết luận case S: dừng phiên bản hiện tại dù KPI chính tốt

Case S:

- KPI chính tăng **+3 pp**, p hai phía khoảng **0,0023**.
- CI Newcombe 95% khoảng **[+1,07; +4,93] pp**, chưa có cận dưới vượt +1,5 pp.
- **Hủy** và **hỗ trợ** cùng tăng **+2 pp**, cận trên vượt biên rủi ro +1 pp.
- Mô hình giá trị ròng tại 10.000 user cho **−2 triệu VND** theo giả định.
- Chưa có bằng chứng người dùng/hệ thống được bảo vệ theo chính sách phê duyệt.

**Khuyến nghị tình huống S:**

> **Không rollout B hiện tại. Dừng/rollback bản B theo quy trình được duyệt nếu đang được bật, điều tra nguyên nhân hủy và liên hệ hỗ trợ, thiết kế bản sửa và kiểm chứng bằng một thí nghiệm mới.** Không dùng p của KPI hoàn tất để vượt qua guardrail hoặc biến B thành sản phẩm chính.

### “Dừng” có phải xóa bỏ ý tưởng giao diện mới mãi mãi?

**Không.** Ở đây “dừng” là **không tiếp tục phiên bản/thiết kế B nguyên trạng**. Sau khi xác định nguyên nhân và thay đổi sản phẩm, nhóm có thể đề xuất **B2** với một protocol khác, eligibility/cửa sổ/outcome và ngưỡng an toàn được chốt trước.

Nếu có một sự cố bảo mật hoặc giao dịch sai tiền nghiêm trọng, runbook an toàn có thể yêu cầu **dừng ngay**, kể cả trước ngày dừng thí nghiệm. Đừng cố duy trì exposure gây hại để “giữ thí nghiệm có power”.

## 13. Case R: hiệu ứng có vẻ dương nhưng dữ liệu chưa phân biệt được

Case **R** là một **thí nghiệm giả định độc lập**, không phải tập con hoặc phần mở rộng của S.

| Chỉ số | A | B | Chênh B−A |
| --- | ---: | ---: | ---: |
| Completed | **160/800 = 20%** | **174/800 = 21,75%** | **+1,75 pp** |
| Cancelled | **48/800 = 6%** | **48/800 = 6%** | **0 pp** |
| Support | **80/800 = 10%** | **80/800 = 10%** | **0 pp** |

Kiểm định hai tỷ lệ pooled cho KPI chính:

\[
\hat p_{pool}=\frac{160+174}{1600}=0{,}20875,
\]

\[
SE_0
=\sqrt{0{,}20875(1-0{,}20875)
\left(\frac1{800}+\frac1{800}\right)}
\approx0{,}02032,
\]

\[
Z\approx\frac{0{,}0175}{0{,}02032}\approx0{,}86,
\qquad p_{\mathrm{hai\ phía}}\approx0{,}39.
\]

Một **CI Wald hai phía 95%** để minh họa độ rộng cho \(\Delta_C\):

\[
\boxed{CI_{95\%}^{Wald}\approx[-2{,}23;\ +5{,}73]\ \text{pp}.}
\]

Nếu protocol yêu cầu Newcombe CI cho kết luận chính, cần dùng **Newcombe** trong báo cáo cuối. Wald ở đây chỉ làm rõ rằng dữ liệu còn tương thích với cả **hại và lợi khá lớn**.

**Diễn giải:**

- Không bác bỏ \(H_0:\Delta_C=0\) ở \(\alpha=0,05\) **không chứng minh** B và A bằng nhau.
- Ước lượng +1,75 pp có bất định lớn.
- Guardrails có chênh lệch điểm **0 pp** nhưng n=800/nhánh vẫn quá ít để **chứng nhận** chúng tăng dưới +1 pp theo cận trên một phía đã chốt.
- Nếu thiết kế ban đầu kỳ vọng traffic cao hơn, cần báo **thiếu precision/power** và nguyên nhân.

Không nên dừng mọi nghiên cứu chỉ vì p=0,39; cũng không được chạy thêm mãi trên cùng dữ liệu đến khi p<0,05.

## 14. Khi nào “thử lại” là đề xuất có căn cứ?

**Thử lại** hợp lý khi hội đủ điều kiện:

1. Có **câu hỏi kinh doanh quan trọng** mà dữ liệu hiện tại chưa giải quyết được.
2. Không có **sự cố hoặc tổn hại cấp thiết** khiến việc phơi nhiễm tiếp là không chấp nhận được.
3. Bất định hiện tại đủ lớn để **thông tin mới có thể thay đổi quyết định**.
4. Có khả năng thiết kế một lần thử **hợp lệ hơn**: đủ traffic, đúng randomization unit, đúng cửa sổ, đo guardrails đầy đủ.
5. Chi phí thử thêm, thời gian ra quyết định và cơ hội kinh doanh **được cân nhắc**.
6. Có một **pre-analysis plan mới** với tiêu chí dừng, cỡ mẫu, KPI và phương pháp, không kéo dài tùy hứng do p đang gần ngưỡng.

Với case R, có thể đề nghị:

> “Chưa rollout. Chạy **một thí nghiệm xác nhận mới** được tính cỡ mẫu lại cho ngưỡng lợi ích +1,5 pp hoặc MDE có căn cứ, đủ power cho KPI chính **và đủ độ chính xác cho guardrails**. Giữ nguyên định nghĩa ITT và cửa sổ 14 ngày. Không coi việc thêm ngày theo p-value của test hiện tại là một fixed-horizon test đã đăng ký.”

Nếu kế hoạch từ trước **đã có quy tắc tăng mẫu không dựa outcome**, hoặc **group sequential/alpha-spending** hợp lệ, có thể tiếp tục theo chính thiết kế đó. Câu “thử lại” trong bài **không thay thế** phân tích tuần tự cho một test đã dừng theo dữ liệu.

### Khi nào không nên thử lại?

Nếu giá trị thông tin thêm thấp, tác hại đã rõ, thị trường thay đổi khiến B không còn phù hợp, hoặc chi phí thử mới lớn hơn lợi ích kỳ vọng, **dừng ý tưởng** có thể hợp lý hơn. “P không nhỏ nên chạy lại” không phải nguyên tắc tốt.

## 15. Case L: một tình huống độc lập đủ điều kiện cân nhắc rollout

Case **L** là một **thí nghiệm giả định khác**, không cộng số liệu với S hoặc R:

| KPI | A | B | Chênh B−A |
| --- | ---: | ---: | ---: |
| Completed | **1.000/5.000 = 20%** | **1.200/5.000 = 24%** | **+4 pp** |
| Cancelled | **300/5.000 = 6%** | **295/5.000 = 5,9%** | **−0,1 pp** |
| Support | **500/5.000 = 10%** | **490/5.000 = 9,8%** | **−0,2 pp** |

KPI chính:

\[
\hat\Delta_C=+0{,}04=+4\ \text{pp}.
\]

Pooled z hai phía:

\[
\hat p_{pool}=\frac{2200}{10000}=0{,}22,\quad
SE_0=\sqrt{0{,}22\cdot0{,}78\cdot(2/5000)}
\approx0{,}00828,
\]

\[
Z\approx4{,}83,\qquad
\boxed{p_{\mathrm{hai\ phía}}<0{,}00001}.
\]

CI Newcombe 95% của \(\Delta_C\) xấp xỉ **[+2,38; +5,62] pp**; cận dưới **vượt +1,5 pp** theo protocol giả định.

Đối với guardrails, dùng cận trên Wald một phía 97,5% mỗi chỉ số:

- **Hủy** \(\hat\Delta_K=-0{,}1\) pp, \(SE_K\approx0{,}473\) pp, \(U_K\approx-0{,}1+1{,}96(0{,}473)=\boxed{+0{,}83\ \mathrm{pp}}\).
- **Hỗ trợ** \(\hat\Delta_H=-0{,}2\) pp, \(SE_H\approx0{,}597\) pp, \(U_H\approx-0{,}2+1{,}96(0{,}597)=\boxed{+0{,}97\ \mathrm{pp}}\).

Cả hai cận trên đều **dưới +1 pp** theo phép tính xấp xỉ, nên **đạt cổng guardrail** của ví dụ, nếu dữ liệu, mô hình, kiểm định và điều kiện độc lập hợp lệ. Khoảng của hỗ trợ **rất sát biên**, nên khi triển khai cần theo dõi đặc biệt.

**Cẩn trọng:** dùng hai cận trên một phía 97,5% là cách chia \(\alpha=0,05\) theo Bonferroni cho hai guardrails, không phải mặc định dùng 95% một phía cho từng chỉ số rồi tuyên bố cả bộ an toàn 95%.

## 16. Tính lợi ích ròng của case L, rồi mới xét triển khai

Dùng **cùng hợp đồng chi phí giả định** của mục 9, nhưng áp lên một **cohort rollout mới 10.000 user** độc lập với mẫu thí nghiệm L.

Case L:

\[
\Delta_C=+0{,}04,\quad
\Delta_K=-0{,}001,\quad
\Delta_H=-0{,}002.
\]

Kỳ vọng thay đổi ở 10.000 user:

- **+400** user hoàn tất tăng thêm.
- **−10** user có hủy (ít hơn A).
- **−20** user cần hỗ trợ (ít hơn A).

Lợi ích ròng theo giả định:

\[
\begin{aligned}
V_L
&=400(80.000)
-(-10)(100.000)
-(-20)(20.000)
-2.000.000\\
&=32.000.000+1.000.000+400.000-2.000.000\\
&=\boxed{+31.400.000\ \text{VND}}.
\end{aligned}
\]

**Khuyến nghị case L:** nếu QA/thiết kế đạt, không có sự cố nghiêm trọng khác, kết quả phù hợp với quần thể rollout và doanh nghiệp phê duyệt các giả định chi phí, **cân nhắc triển khai B theo từng giai đoạn có giám sát**, không bật toàn bộ ngay không có rollback.

Lý do không “rollout toàn bộ ngay”:

- Tác động có thể khác khi traffic tăng, thời gian khác hoặc nguồn cung chịu tải.
- Kết quả dựa trên một quần thể thí nghiệm; cần kiểm tra external validity.
- Cận guardrail hỗ trợ gần +1 pp, có thể dễ thay đổi theo cohort.
- Lợi ích biên 80.000 VND và chi phí dự kiến chỉ là giả định.

### Một điều kiện quan trọng

Cần đảm bảo việc roll out từ 50% sang 100% **không làm thay đổi cơ chế tác động** vì nguồn cung tài sản hữu hạn, quá tải hỗ trợ, giới thiệu người khác hoặc tác động cân bằng thị trường. Nếu có spillover/scale effects, thí nghiệm user-level có thể không dự báo chính xác hiệu ứng ở quy mô toàn bộ.

## 17. Bảng so sánh ba quyết định: cùng logic, khác bằng chứng

| Hạng mục | **S — dừng B hiện tại** | **R — thử lại** | **L — triển khai từng bước** |
| --- | --- | --- | --- |
| User/nhánh | 3.500 | 800 | 5.000 |
| Chênh completed B−A | **+3 pp** | **+1,75 pp** | **+4 pp** |
| P hai phía KPI chính | **≈0,0023** | **≈0,39** | **<0,00001** |
| Cận dưới CI chính vượt +1,5 pp? | **Chưa** | **Không** | **Có** |
| Chênh canceled | **+2 pp** | **0 pp** | **−0,1 pp** |
| Chênh support | **+2 pp** | **0 pp** | **−0,2 pp** |
| Cổng guardrails +1 pp | **Không đạt** | **Chưa chứng nhận an toàn** | **Đạt theo thủ tục minh họa** |
| Giá trị ròng điểm, N=10.000 | **−2 triệu VND** | **Không dùng để quyết định khi còn bất định lớn** | **+31,4 triệu VND** |
| Khuyến nghị | **Dừng/thiết kế lại B hiện tại** | **Thí nghiệm xác nhận mới nếu đáng giá** | **Rollout có kiểm soát, giám sát** |

**Đây không phải phép so sánh “test nào tốt hơn” giữa ba nghiên cứu có thể ghép**. Mỗi cột là **một ca độc lập với dữ liệu riêng** để minh họa quyết định.

Quy tắc “p<0,05 → triển khai” sẽ **chọn sai case S**. Quy tắc “p>0,05 → B chắc chắn không tốt” sẽ **đọc sai case R**. Quy tắc “lợi ích điểm dương → rollout hết” sẽ **bỏ qua điều kiện an toàn và tác động khi mở rộng**.

## 18. Giá trị thực hành và ý nghĩa thống kê không phải một

Một hiệu ứng có thể:

- **Nhỏ nhưng p rất nhỏ** nếu cỡ mẫu rất lớn.
- **Lớn nhưng CI rất rộng** nếu mẫu nhỏ hoặc biến thiên lớn.
- **Đáng kể theo KPI chính nhưng gây tổn hại** ở KPI bảo vệ.
- **Đúng trong mẫu thử** nhưng không đủ giá trị cho nhóm khách được triển khai.
- **Tăng tỷ lệ completed** nhưng giảm lợi nhuận vì chi phí/đơn.

Bởi vậy nên báo đồng thời:

\[
\text{ước lượng điểm}+\text{bất định}+\text{ngưỡng giá trị}
+\text{rủi ro}+\text{khả năng chuyển sang môi trường thật}.
\]

Nếu quan tâm “B đem lại ít nhất +1,5 pp”, kiểm định \(H_0:\Delta=0\) **không trả lời trực tiếp** câu hỏi ấy. Một cận dưới CI vượt +1,5 pp có thể là bằng chứng phù hợp với chính sách đã chốt, nhưng cần nêu rõ loại CI, mức bao phủ và mục tiêu quyết định.

**MDE** dùng để **tính cỡ mẫu** không tự là biên hiệu quả cần vượt trong quyết định. Hai ngưỡng có thể cùng giá trị nếu có lý do, nhưng phải được xác định riêng về **chức năng**.

## 19. Không bác bỏ H0 không có nghĩa B vô hiệu hoặc A và B tương đương

Case R có p khoảng 0,39. Câu đúng:

> “Với dữ liệu và kiểm định đã chốt, chưa có bằng chứng đủ mạnh để bác bỏ giả thuyết chênh lệch bằng 0 ở mức 5%. Khoảng bất định còn rộng nên cả hiệu ứng bất lợi và hiệu ứng có giá trị đều vẫn phù hợp dữ liệu.”

Các câu sai:

- “B **không có tác động**.”
- “Đã chứng minh **A = B**.”
- “B **an toàn** vì guardrail cũng có p>0,05.”
- “Chỉ cần chạy thêm đến khi p<0,05.”

Muốn kết luận **tương đương** cần thiết kế equivalence với hai biên âm/dương và kiểm định/phương pháp khoảng phù hợp. Muốn chứng minh **không thua kém trên KPI bảo vệ** cần ngưỡng tổn hại và phép kiểm định một phía hoặc khoảng một phía tương ứng.

Trong quyết định, **không đủ bằng chứng để rollout** có thể dẫn đến **thử lại, giữ nguyên A hoặc dừng ý tưởng**, tùy giá trị thông tin và chi phí, chứ không nhất thiết “B kém”.

## 20. Sai lệch protocol, peeking và nhiều thử nghiệm

Khi đọc kết quả, phải biết **bằng chứng được tạo ra như thế nào**.

### 20.1. Dừng theo p-value

Nếu lịch ban đầu là 14 ngày nhưng nhóm dừng vào ngày 5 khi p<0,05, p-value fixed-horizon cuối không còn nguyên bảo đảm thống kê đã công bố.

- Phải báo **sai lệch protocol**.
- Không xóa lịch sử các lần nhìn.
- Nếu cần giám sát/ra quyết định liên tục, dùng **group sequential, alpha spending, always-valid p/e-values** hoặc thiết kế phù hợp **từ trước**.
- Một sự cố an toàn có thể yêu cầu dừng ngay, nhưng dữ liệu hậu dừng không tự trở thành một thử nghiệm hiệu quả đã được hoàn tất hợp lệ.

### 20.2. Nhiều KPI và nhiều phân khúc

Nếu thử 10 KPI xác nhận và 20 phân khúc rồi chỉ báo các p nhỏ nhất, tăng nguy cơ **false discoveries**. Cần:

- Định nghĩa **family of hypotheses**.
- Chọn thủ tục kiểm soát **FWER** (ví dụ Holm) hoặc **FDR** (ví dụ BH) phù hợp mục đích.
- Không chọn thủ tục sau dữ liệu chỉ vì cho nhiều phát hiện hơn.
- Phân biệt **confirmatory** với **exploratory**.
- Khi hỏi hiệu ứng khác nhau giữa hai phân khúc, kiểm tra **interaction**, không kết luận vì một phân khúc p nhỏ và nhóm khác p lớn.

### 20.3. Nhiều phiên bản sản phẩm

Nếu liên tiếp thử B1, B2, B3 rồi công bố riêng lần có p nhỏ, cần báo lịch sử và mục tiêu quyết định. Một thử nghiệm **xác nhận độc lập trên phiên bản mới** có thể tạo bằng chứng mới; không tự gộp các p-value như thể cùng một can thiệp và đã chốt kế hoạch từ đầu.

## 21. Phân khúc, external validity và hệ quả khi mở rộng traffic

Một hiệu ứng A/B tổng thể là trung bình trên **cơ cấu user của kỳ thử nghiệm**. Khi rollout sang quần thể khác:

- Tỷ trọng khách mới/cũ có thể thay đổi.
- Khách từ kênh quảng cáo khác có baseline khác.
- Thiết bị, app version, giá thuê và loại tài sản khác.
- Nguồn cung mùa cao điểm có thể hạn chế hoàn tất.
- Đội hỗ trợ/tài chính bị quá tải ở quy mô lớn.
- Hiệu ứng có thể thay đổi theo việc nhiều người **cùng nhận B**.

Do đó, ngay cả case L có bằng chứng tốt vẫn cần:

1. Kiểm tra xem **target population** của rollout có trùng/tương tự quần thể thí nghiệm không.
2. Báo ảnh hưởng theo các phân khúc **được xác định trước**, kèm n và CI.
3. Tránh quyết định “B chỉ cho nhóm X” dựa trên **p đơn lẻ** của nhóm X; cần estimand CATE/tương tác và kiểm soát nhiều phép.
4. Nếu có khác biệt cơ cấu, cân nhắc reweight/transportability theo giả định và dữ liệu nền.
5. Triển khai theo giai đoạn để đo drift, guardrails và khả năng đảo ngược.

**Staged rollout không phải một lần nhìn p tùy tiện nữa.** Nó là chương trình vận hành và học tiếp, cần chính sách kiểm soát rủi ro/đo lường riêng.

## 22. Triển khai từng giai đoạn và quyền dừng/rollback

Một kế hoạch rollout minh họa **chỉ dành cho case L sau khi qua mọi cổng**:

| Giai đoạn | Phạm vi minh họa | Điều kiện lên bước kế tiếp |
| --- | --- | --- |
| Kiểm thử kỹ thuật | Nội bộ/staging, không tính là hiệu ứng user thật | Feature flag, thanh toán, logging và rollback hoạt động |
| **G1** | **10% traffic mục tiêu** | Không có sự cố P1; hệ thống ổn định; guardrails vận hành theo runbook |
| **G2** | **25% traffic** | Hoàn thành cửa sổ theo dõi đã định cho KPI quan trọng; không có cảnh báo không giải quyết được |
| **G3** | **50% traffic** | Sức tải, chi phí, các nhóm khách và guardrails không xuống cấp |
| **G4** | **100%** nếu được duyệt | Có sign-off, đủ năng lực hỗ trợ, cơ chế giám sát/rollback |

**Các mức 10/25/50/100% là ví dụ**, không phải tỷ lệ chuẩn áp dụng cho mọi sản phẩm.

Nếu KPI đo trong 14 ngày, việc chuyển từ 10% lên 25% trước khi cohort G1 đủ 14 ngày có thể khiến tổ chức **chưa có bằng chứng outcome trưởng thành** cho giai đoạn G1. Cần ghi rõ **điều kiện vận hành nhanh** và **điều kiện bằng chứng 14 ngày**; không dùng tỷ lệ completed dở dang để “xác nhận” an toàn.

Một **runbook rollout** nên có:

- Owner phê duyệt, người trực sự cố và quyền rollback.
- Phần trăm traffic, danh sách thị trường, đối tượng bị loại.
- Danh sách event phải có, SLA dữ liệu.
- Ngưỡng sự cố thanh toán, hủy, hỗ trợ.
- Lịch kiểm tra outcome matured, cohort control giữ lại nếu cần.
- Quy trình trở về A, bảo toàn đơn đang xử lý và theo dõi sau rollback.
- Tiêu chí chuyển giai đoạn và cách ghi deviation.

**Không dùng staged rollout để thay thế A/B** nếu câu hỏi là tác động nhân quả nhưng không còn một nhóm đối chứng phù hợp; cần thiết kế holdout/phase-in có kiểm soát nếu muốn tiếp tục đo hiệu quả.

## 23. Mô hình quyết định phải có phân tích giá trị thông tin

Đề xuất “thử lại” có chi phí. Về nguyên tắc, hãy xét:

\[
\mathrm{EVSI}
=E[\text{giá trị quyết định tối ưu sau thông tin mới}]
-\text{giá trị quyết định tối ưu với thông tin hiện có},
\]

gọi là **expected value of sample information**. Khi trừ chi phí thực nghiệm và trì hoãn:

\[
\mathrm{NetVOI}=\mathrm{EVSI}
-C_{\mathrm{new\ test}}-C_{\mathrm{delay}}.
\]

**Không có con số EVSI thực trong bộ ví dụ**, vì muốn tính cần một mô hình xác suất về hiệu ứng và lợi ích, các trạng thái quyết định, rủi ro và dữ liệu mới dự kiến. Không được lấy \(1-p\) hoặc độ rộng CI nhân tiền rồi gọi đó là EVSI.

### Câu hỏi thực hành trước khi xin thử lại

- Quyết định hôm nay là **giữ A hay triển khai B**?
- Chi phí triển khai sai là bao nhiêu? Chi phí bỏ lỡ B tốt là bao nhiêu?
- Tăng mẫu sẽ giúp phân biệt **hai lựa chọn** đáng kể hơn không?
- Chi phí, thời gian, seasonality và rủi ro cho người tham gia là gì?
- Có thể **sửa một lỗi thiết kế** quan trọng thay vì chỉ tăng số user không?
- Chương trình mới có phải **một thí nghiệm mới** hay tiếp diễn hợp lệ theo design đã chốt?

**Nhiều dữ liệu hơn không phải luôn tốt hơn.** Nếu một guardrail có hại nghiêm trọng, việc tiếp tục phơi nhiễm để “thu thêm bằng chứng” có thể là sai quyết định vận hành.

## 24. Nếu dữ liệu hỏng: tạm giữ kết luận thay vì “thử lại để lấy p đẹp”

Giả sử giữa trial xảy ra lỗi:

- 8% assignment của B không ghi được.
- User B không mở giao diện bị loại khỏi mẫu số.
- Event COMPLETED của B chậm đồng bộ hơn A.
- Tỷ lệ gán B thực không đúng cấu hình.
- Hai nhánh cùng xuất hiện ở một user vì sticky thất bại.

Kết quả có thể lệch hoặc không còn đáng tin theo estimand ban đầu. Nên:

1. **Dừng công bố kết luận hiệu quả**; không gọi B thắng hoặc thua.
2. Xác minh nguồn, mốc thời gian và phạm vi lỗi.
3. Tính số user bị ảnh hưởng theo nhánh, theo kỳ và theo đặc điểm nền.
4. Xem liệu có **phục hồi đúng snapshot/hợp đồng dữ liệu** mà không chọn lọc theo outcome không.
5. Nếu integrity randomization không thể phục hồi, **hủy tư cách confirmatory** của bản test và báo nguyên nhân.
6. Thiết kế trial mới sau khi sửa hệ thống nếu câu hỏi còn giá trị.

**Không âm thầm bỏ những dòng gây lỗi**, chạy lại p và báo “đã sửa”. Một phép kiểm định có công thức đúng nhưng khung mẫu sai vẫn có thể đưa ra kết luận sai.

## 25. Python: tái lập cả ba ca và áp cổng quyết định

Mã sau **tự chứa**, dùng NumPy/SciPy và đúng bảng tại mục 4; không cần file bên ngoài. Kết quả là **phép tính minh họa dưới giả định user độc lập**, không phải phân tích log production.

~~~python
import numpy as np
from scipy.stats import norm, chisquare

CASES = {
    "S": {
        "A": {"n": 3500, "completed": 700, "cancelled": 210, "support": 350},
        "B": {"n": 3500, "completed": 805, "cancelled": 280, "support": 420},
    },
    "R": {
        "A": {"n": 800, "completed": 160, "cancelled": 48, "support": 80},
        "B": {"n": 800, "completed": 174, "cancelled": 48, "support": 80},
    },
    "L": {
        "A": {"n": 5000, "completed": 1000, "cancelled": 300, "support": 500},
        "B": {"n": 5000, "completed": 1200, "cancelled": 295, "support": 490},
    },
}

ALPHA_MAIN = 0.05
BUSINESS_MIN_EFFECT = 0.015
MAX_GUARDRAIL_HARM = 0.01
GUARDRAILS = ("cancelled", "support")
Z_GUARD = norm.ppf(0.975)  # 2 cận trên 97.5% một phía, Bonferroni

def rate(arm, metric):
    return arm[metric] / arm["n"]

def wilson_interval(x, n, alpha=0.05):
    p = x / n
    z = norm.ppf(1 - alpha / 2)
    d = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / d
    radius = (
        z * np.sqrt(
            p * (1 - p) / n + z**2 / (4 * n**2)
        ) / d
    )
    return center - radius, center + radius

def newcombe_diff_interval(a, b):
    pa = rate(a, "completed")
    pb = rate(b, "completed")
    la, ua = wilson_interval(a["completed"], a["n"])
    lb, ub = wilson_interval(b["completed"], b["n"])
    delta = pb - pa
    lower = delta - np.sqrt((pb - lb)**2 + (ua - pa)**2)
    upper = delta + np.sqrt((ub - pb)**2 + (pa - la)**2)
    return float(lower), float(upper)

def ztest_two_proportions(a, b, metric="completed"):
    na, nb = a["n"], b["n"]
    xa, xb = a[metric], b[metric]
    pooled = (xa + xb) / (na + nb)
    se_null = np.sqrt(
        pooled * (1 - pooled) * (1 / na + 1 / nb)
    )
    if se_null == 0:
        raise ValueError("Không áp dụng pooled z khi SE0=0")
    z = (xb / nb - xa / na) / se_null
    return float(z), float(2 * norm.sf(abs(z)))

def guardrail_upper_one_sided(a, b, metric):
    pa = rate(a, metric)
    pb = rate(b, metric)
    delta = pb - pa
    se = np.sqrt(
        pa * (1 - pa) / a["n"]
        + pb * (1 - pb) / b["n"]
    )
    return float(delta + Z_GUARD * se)

def expected_net_value(a, b, future_users=10_000):
    dc = rate(b, "completed") - rate(a, "completed")
    dk = rate(b, "cancelled") - rate(a, "cancelled")
    dh = rate(b, "support") - rate(a, "support")
    return (
        future_users * (80_000 * dc - 100_000 * dk - 20_000 * dh)
        - 2_000_000
    )

def analyze_case(case_id, arms):
    a, b = arms["A"], arms["B"]
    for arm in [a, b]:
        assert arm["n"] > 0
        assert all(
            0 <= arm[metric] <= arm["n"]
            for metric in ("completed", *GUARDRAILS)
        )

    # SRM: chỉ chẩn đoán tổng phân bổ, không chứng minh random đúng.
    expected = (a["n"] + b["n"]) / 2
    srm_p = chisquare(
        [a["n"], b["n"]], f_exp=[expected, expected]
    ).pvalue

    dc = rate(b, "completed") - rate(a, "completed")
    dk = rate(b, "cancelled") - rate(a, "cancelled")
    dh = rate(b, "support") - rate(a, "support")

    z, p_main = ztest_two_proportions(a, b)
    ci = newcombe_diff_interval(a, b)
    upper_guard = {
        metric: guardrail_upper_one_sided(a, b, metric)
        for metric in GUARDRAILS
    }
    safety_pass = all(
        upper_guard[g] < MAX_GUARDRAIL_HARM
        for g in GUARDRAILS
    )
    net = expected_net_value(a, b)

    # Decision gates của bài học; KHÔNG là chính sách sản phẩm phổ quát.
    integrity_pass = bool(srm_p >= 0.001)
    severe_business_harm = (
        (dk >= MAX_GUARDRAIL_HARM
         or dh >= MAX_GUARDRAIL_HARM)
        and net <= 0
    )
    efficacy_pass = (p_main < ALPHA_MAIN and ci[0] > BUSINESS_MIN_EFFECT)
    value_pass = net > 0

    if not integrity_pass:
        decision = "HOLD_DATA"
    elif severe_business_harm:
        decision = "STOP_CURRENT_B"
    elif safety_pass and efficacy_pass and value_pass:
        decision = "STAGED_ROLLOUT"
    else:
        decision = "RETEST_IF_VALUABLE"

    return {
        "case": case_id,
        "delta_completed_pp": round(100 * dc, 4),
        "delta_cancelled_pp": round(100 * dk, 4),
        "delta_support_pp": round(100 * dh, 4),
        "z_main": z,
        "p_main_two_sided": p_main,
        "newcombe_95_ci_pp": [100 * ci[0], 100 * ci[1]],
        "guardrail_upper_97_5_one_sided_pp": {
            g: 100 * upper_guard[g] for g in GUARDRAILS
        },
        "safety_pass": safety_pass,
        "expected_net_vnd": round(net),
        "srm_p": float(srm_p),
        "decision": decision,
    }

outputs = {
    key: analyze_case(key, arms)
    for key, arms in CASES.items()
}

assert outputs["S"]["decision"] == "STOP_CURRENT_B"
assert outputs["R"]["decision"] == "RETEST_IF_VALUABLE"
assert outputs["L"]["decision"] == "STAGED_ROLLOUT"

assert np.isclose(outputs["S"]["delta_completed_pp"], 3.0)
assert np.isclose(outputs["R"]["delta_completed_pp"], 1.75)
assert np.isclose(outputs["L"]["delta_completed_pp"], 4.0)

assert outputs["S"]["expected_net_vnd"] == -2_000_000
assert outputs["L"]["expected_net_vnd"] == 31_400_000

for case_id, row in outputs.items():
    print(case_id, row)
~~~

### Diễn giải rõ giới hạn đoạn code

- `integrity_pass` **chỉ kiểm SRM trên tổng counts** để minh họa; hệ thống thật cần nhiều kiểm tra dữ liệu, assignment và maturity khác.
- `severe_business_harm` là một **điều kiện quyết định giả định** trên quan sát và mô hình chi phí, không là một **kiểm định xác nhận** rằng rủi ro vượt biên 1 pp.
- Cận guardrail Wald có thể thiếu ổn định khi tỷ lệ rất nhỏ, n thấp hoặc dữ liệu phụ thuộc; khi cần chứng nhận an toàn hãy kiểm tra hiệu chuẩn và phương pháp đã đăng ký.
- `RETEST_IF_VALUABLE` là **đề xuất có điều kiện**: cần tính lợi ích của thông tin mới và xác nhận phê duyệt, không có nghĩa tự động chạy lại.
- Phải có **real-world QA + giám sát** trước khi áp dụng `STAGED_ROLLOUT`.

## 26. R: đối chiếu các tỷ lệ, kiểm định chính và guardrail upper bounds

Đoạn R độc lập với Python, dùng **base R** và ba tình huống riêng.

~~~r
cases <- data.frame(
  case_id = c("S", "R", "L"),
  n_A = c(3500L, 800L, 5000L),
  n_B = c(3500L, 800L, 5000L),
  complete_A = c(700L, 160L, 1000L),
  complete_B = c(805L, 174L, 1200L),
  cancel_A = c(210L, 48L, 300L),
  cancel_B = c(280L, 48L, 295L),
  support_A = c(350L, 80L, 500L),
  support_B = c(420L, 80L, 490L),
  stringsAsFactors = FALSE
)

wilson_ci <- function(x, n, alpha = 0.05) {
  p <- x / n
  z <- qnorm(1 - alpha / 2)
  d <- 1 + z^2 / n
  center <- (p + z^2 / (2 * n)) / d
  rad <- z * sqrt(
    p * (1 - p) / n + z^2 / (4 * n^2)
  ) / d
  c(lower = center - rad, upper = center + rad)
}

newcombe_ci <- function(xa, na, xb, nb) {
  pa <- xa / na
  pb <- xb / nb
  a_ci <- wilson_ci(xa, na)
  b_ci <- wilson_ci(xb, nb)
  la <- unname(a_ci["lower"])
  ua <- unname(a_ci["upper"])
  lb <- unname(b_ci["lower"])
  ub <- unname(b_ci["upper"])
  d <- pb - pa
  c(
    lower = d - sqrt(
      (pb - lb)^2 +
      (ua - pa)^2
    ),
    upper = d + sqrt(
      (ub - pb)^2 +
      (pa - la)^2
    )
  )
}

analyze_row <- function(i) {
  a <- cases[i, ]
  stopifnot(
    a$n_A > 0, a$n_B > 0,
    a$complete_A <= a$n_A, a$complete_B <= a$n_B,
    a$cancel_A <= a$n_A, a$cancel_B <= a$n_B,
    a$support_A <= a$n_A, a$support_B <= a$n_B
  )

  pa <- a$complete_A / a$n_A
  pb <- a$complete_B / a$n_B
  delta <- pb - pa
  pooled <- (a$complete_A + a$complete_B) / (a$n_A + a$n_B)
  se0 <- sqrt(pooled * (1 - pooled) * (1 / a$n_A + 1 / a$n_B))
  z <- delta / se0
  p_main <- 2 * pnorm(-abs(z))
  ci <- newcombe_ci(a$complete_A, a$n_A,
                    a$complete_B, a$n_B)

  d_cancel <- a$cancel_B / a$n_B - a$cancel_A / a$n_A
  d_support <- a$support_B / a$n_B - a$support_A / a$n_A

  upper_guard <- function(xa, xb) {
    pra <- xa / a$n_A
    prb <- xb / a$n_B
    se <- sqrt(
      pra * (1 - pra) / a$n_A
      + prb * (1 - prb) / a$n_B
    )
    prb - pra + qnorm(0.975) * se
  }

  upper_cancel <- upper_guard(a$cancel_A, a$cancel_B)
  upper_support <- upper_guard(a$support_A, a$support_B)
  safety_pass <- upper_cancel < 0.01 && upper_support < 0.01

  net <- 10000 * (
    80000 * delta -
    100000 * d_cancel -
    20000 * d_support
  ) - 2000000

  stop_current <- (
    (d_cancel >= 0.01 || d_support >= 0.01)
    && net <= 0
  )
  efficacy_pass <- p_main < 0.05 && ci["lower"] > 0.015

  decision <- if (stop_current) {
    "STOP_CURRENT_B"
  } else if (safety_pass && efficacy_pass && net > 0) {
    "STAGED_ROLLOUT"
  } else {
    "RETEST_IF_VALUABLE"
  }

  data.frame(
    case_id = a$case_id,
    delta_complete_pp = 100 * delta,
    delta_cancel_pp = 100 * d_cancel,
    delta_support_pp = 100 * d_support,
    p_main = p_main,
    ci_lower_pp = 100 * ci["lower"],
    ci_upper_pp = 100 * ci["upper"],
    upper_cancel_pp = 100 * upper_cancel,
    upper_support_pp = 100 * upper_support,
    net_vnd = net,
    decision = decision,
    row.names = NULL
  )
}

out <- do.call(rbind, lapply(seq_len(nrow(cases)), analyze_row))

stopifnot(
  identical(out$decision,
            c("STOP_CURRENT_B", "RETEST_IF_VALUABLE", "STAGED_ROLLOUT")),
  isTRUE(all.equal(out$delta_complete_pp, c(3, 1.75, 4))),
  isTRUE(all.equal(out$net_vnd[c(1, 3)], c(-2000000, 31400000)))
)

print(out)
~~~

**R và Python phải dùng cùng KPI, cùng dấu B−A, cùng cận một phía và cùng tập ITT.** Khác biệt nhỏ do làm tròn là bình thường; khác biệt lớn thường đến từ việc dùng nhầm hai phía/một phía, gộp mẫu sai hoặc đánh tráo mẫu số sự kiện với user.

Code R không tự kiểm tra SRM, latency nguồn và phân bổ. Trong dự án thực, những phép QA ấy là **cổng riêng** trước đoạn thống kê.

## 27. SQL: dữ liệu đầu vào phải giữ được cả người không hoàn tất

Với một thử nghiệm thật, bảng kết quả phải xuất phát từ **user được random hóa**, không xuất phát từ danh sách đơn đã hoàn tất.

Schema PostgreSQL **minh họa**:

- `experiment_assignments(experiment_id,user_id,variant,assigned_at,eligible_pre,is_test_pre)`.
- `rental_order_status_events(order_id,user_id,event_at,status,is_test)` — lịch sử các lần đơn chuyển trạng thái, với thời điểm sự kiện tương ứng.
- `support_events(user_id,contact_at,is_test)`.

Ví dụ dựng **một hàng/user assigned**, giữ người không có event:

~~~sql
-- SQL MINH HỌA, không giả định schema này đang tồn tại.
-- Chỉ dùng sau khi kiểm tra đủ 14 ngày maturity và watermark nguồn.
WITH frame AS (
    SELECT
        user_id,
        variant,
        assigned_at
    FROM experiment_assignments
    WHERE experiment_id = 'EXAMPLE_EXPERIMENT'
      AND eligible_pre = TRUE
      AND is_test_pre = FALSE
      AND variant IN ('A', 'B')
),
outcome AS (
    SELECT
        f.user_id,
        f.variant,
        CASE WHEN EXISTS (
            SELECT 1 FROM rental_order_status_events AS o
            WHERE o.user_id = f.user_id
              AND o.is_test = FALSE
              AND o.status = 'COMPLETED'
              AND o.event_at >= f.assigned_at
              AND o.event_at < f.assigned_at + INTERVAL '14 days'
        ) THEN 1 ELSE 0 END AS completed_14d,
        CASE WHEN EXISTS (
            SELECT 1 FROM rental_order_status_events AS o
            WHERE o.user_id = f.user_id
              AND o.is_test = FALSE
              AND o.status = 'CANCELLED'
              AND o.event_at >= f.assigned_at
              AND o.event_at < f.assigned_at + INTERVAL '14 days'
        ) THEN 1 ELSE 0 END AS cancelled_14d,
        CASE WHEN EXISTS (
            SELECT 1 FROM support_events AS s
            WHERE s.user_id = f.user_id
              AND s.is_test = FALSE
              AND s.contact_at >= f.assigned_at
              AND s.contact_at < f.assigned_at + INTERVAL '14 days'
        ) THEN 1 ELSE 0 END AS support_14d
    FROM frame AS f
)
SELECT
    variant,
    COUNT(*) AS assigned_n,
    SUM(completed_14d) AS completed_n,
    SUM(cancelled_14d) AS cancelled_n,
    SUM(support_14d) AS support_n
FROM outcome
GROUP BY variant
ORDER BY variant;
~~~

### Cần xác minh trước khi dùng mẫu SQL này

1. `frame` có **đúng một assignment hợp lệ/user/experiment**. SQL chưa khử trùng; nếu user có nhiều nhánh phải điều tra, không dùng `DISTINCT` để che lỗi.
2. `eligible_pre` và `is_test_pre` thật sự được xác định **trước phân bổ**.
3. `event_at` trong bảng sự kiện phải là **thời điểm chuyển trạng thái** thực sự sang COMPLETED/CANCELLED, không phải thời điểm cập nhật cuối của bản ghi đơn. Nếu chỉ có bảng trạng thái hiện tại mà không có lịch sử, phải xây đúng nguồn event trước khi đo cả hai KPI.
4. Có bản ghi `CANCELLED` ở thời điểm nào nếu đơn thay đổi trạng thái nhiều lần? Cần quy tắc event lịch sử, không suy đoán từ trạng thái hiện tại.
5. `support_events` phải có attribution tới user, thời gian, loại liên hệ hợp lệ.
6. Các nguồn phải hoàn chỉnh tới **cuối cửa sổ 14 ngày** của tất cả user được phân tích.
7. Không dùng `INNER JOIN` với đơn, vì sẽ mất người **không completed**.
8. Các outcome user-level có thể chồng lấn; không cộng tử số để suy ra số người duy nhất.
9. Các chỉ số kỹ thuật event-level nếu dùng để dừng vận hành phải được báo **khác KPI user-level**.
10. Dữ liệu thí nghiệm phải có `data_as_of`, metric version và cách xử lý late events rõ.

**SQL là khung xây bảng, không xác nhận protocol đã được tuân thủ.** Kết luận nhân quả đến từ randomization hợp lệ, ITT và các giả định đúng — không đến từ cú pháp truy vấn.

## 28. Một trang decision memo cho người phê duyệt

**Decision memo** nên ngắn, có số liệu và điều kiện hành động. Mẫu dưới đây trình bày **case S**, không dùng trực tiếp cho L/R.

### Mẫu minh họa

> **Experiment ID:** `EXAMPLE_S` (giả định)  
> **Đề xuất:** **Không triển khai B hiện tại; dừng/rollback nếu đang mở, điều tra guardrails và thiết kế B2.**  
> **Câu hỏi:** Phân bổ B thay A ảnh hưởng thế nào đến tỷ lệ user hoàn tất thuê trong 14 ngày?  
> **Đối tượng:** 3.500 user được phân bổ hợp lệ/nhánh; ITT, 14 ngày follow-up, snapshot đầy đủ theo giả định.  
> **Kết quả chính:** A **700/3500 = 20%**, B **805/3500 = 23%**, chênh **+3 pp**, p hai phía **≈0,0023**, Newcombe CI 95% **[+1,07; +4,93] pp**.  
> **Guardrails:** hủy **6% → 8%** (+2 pp); liên hệ hỗ trợ **10% → 12%** (+2 pp). Không đạt cổng cận trên một phía **dưới +1 pp** cho cả hai chỉ số.  
> **Giá trị kinh doanh giả định:** cho 10.000 user tương lai, mô hình margin/cost minh họa cho **−2 triệu VND** giá trị ròng điểm.  
> **Đánh giá:** KPI chính có tín hiệu tăng, nhưng cận dưới CI chưa vượt +1,5 pp và guardrails/giá trị ròng không đáp ứng quy tắc triển khai.  
> **Hành động:** giao Product/UX điều tra luồng hủy, Support kiểm tra lý do liên hệ, Engineering audit lỗi thanh toán, Data Analytics bảo toàn cohort và chuẩn bị protocol cho B2.  
> **Điều kiện xem xét lại:** bản sửa có mô tả thay đổi rõ, ngưỡng an toàn/hiệu quả đăng ký trước, thí nghiệm mới đủ power và guardrails đạt.  
> **Giới hạn:** số liệu và chi phí đều giả định; bản memo chưa thay thế báo cáo sự cố và phê duyệt vận hành thực.

### Các trường máy đọc hữu ích

~~~text
experiment_id, variant_version
protocol_version, analysis_version
decision_as_of, data_as_of
target_population, assignment_unit, analysis_unit
n_A, x_completed_A, x_cancelled_A, x_support_A
n_B, x_completed_B, x_cancelled_B, x_support_B
delta_completed_pp, delta_cancel_pp, delta_support_pp
primary_p_two_sided, primary_ci_method
primary_ci_lower_pp, primary_ci_upper_pp
guardrail_upper_method, guardrail_threshold_pp
guardrail_upper_cancel_pp, guardrail_upper_support_pp
srm_status, maturity_status, data_integrity_status
expected_net_vnd, sensitivity_assumptions
decision, decision_owner, decision_reason
rollout_or_retest_plan, monitoring_owner
deviations, unresolved_risks
~~~

**Không đặt trạng thái `WIN` chỉ vì `primary_p<0.05`.** Một trường quyết định phải có định nghĩa nghiệp vụ riêng.

## 29. Các sai lầm thường gặp trong bản đề xuất

| Kết luận vội vàng | Vì sao sai? | Cách viết/cách làm đúng |
| --- | --- | --- |
| “B có p<0,05 nên rollout” | Bỏ guardrails, độ lớn, QA và kinh tế | Áp cổng điều kiện trước rollout |
| “B có p>0,05 nên dừng vì vô dụng” | Không bác bỏ khác với chứng minh 0 | Xem CI, power, chi phí và VOI |
| “CI không chứa 0 nên vượt MDE” | MDE và ngưỡng lợi ích khác; CI có thể cắt qua ngưỡng | So cận CI với **ngưỡng kinh doanh đã chốt** |
| “Guardrail p>0,05 nên không hại” | Không đủ bằng chứng khác 0 không chứng minh an toàn | Dùng biên tổn hại/non-inferiority phù hợp |
| “Một KPI xấu nhưng net value dương vẫn rollout” | Có tác hại đạo đức/vận hành không được bù trừ bằng tiền | Có hard safety gates và quyền dừng |
| “Doanh thu tăng thì lợi nhuận tăng” | Bỏ qua margin, hủy, hỗ trợ và chi phí | Mô hình contribution net có nguồn |
| “Tăng 3% nghĩa là +3 pp” | Nhầm đơn vị | Báo tỷ lệ A/B, pp, % tương đối riêng |
| “Chỉ phân tích user đã thấy B” | Loại sau random gây selection bias | ITT theo assignment |
| “Không event nên luôn 0” | Event có thể chưa trưởng thành hoặc bị trễ | QA maturity và completeness |
| “SRM p lớn chứng minh random đúng” | Một kiểm định counts không audit mọi routing | Kiểm tra sticky, ID, log và targeting |
| “Có nhiều người dùng nên suy luận ở mọi mức đều đúng” | Có thể random theo cụm; phụ thuộc giữa người | Phương pháp suy luận theo cấp random |
| “Tăng sample đến khi p đạt” | Optional stopping không được thiết kế | Fixed horizon hoặc sequential protocol hợp lệ |
| “Lấy ba phân khúc có p nhỏ nhất” | Chọn lọc từ nhiều cơ hội báo cáo | Định nghĩa family/multiplicity |
| “Trial mới luôn cho thêm bằng chứng tốt” | Tốn tiền, thời gian, có rủi ro exposure | Ước lượng VOI và điều kiện thiết kế mới |
| “Rollout 10% đã có KPI 14d ngay ngày thứ hai” | Outcome chưa đủ 14 ngày | Phân biệt metric vận hành và outcome matured |
| “L vẫn nên rollout ngay 100%” | External validity/scale effects chưa kiểm tra | Staged rollout + holdout/monitor/rollback |
| “S phải bỏ ý tưởng vĩnh viễn” | Dừng phiên bản hiện tại khác với dừng nghiên cứu | Điều tra, sửa B2, test mới nếu đáng giá |
| “Dữ liệu hỏng nên báo B thua” | Thiếu căn cứ so sánh | HOLD, điều tra, không kết luận |
| “P-value là xác suất B thắng” | Đảo điều kiện xác suất | Diễn giải dưới H0, báo effect và CI |
| “Chi phí overlap cộng được tùy ý” | Double counting trong unit economics | Xác minh contribution marginal và giao nhau outcome |

## 30. Bài tập thực hành — đưa ra quyết định có điều kiện

### Đề bài

Dùng **ba tình huống S/R/L độc lập** ở mục 4, ngưỡng decision policy ở mục 3 và mô hình chi phí ở mục 9. Đừng cộng số liệu ba case để tạo một thử nghiệm mới.

1. Viết estimand ITT chính và phân biệt assignment với exposure.
2. Tại sao một user có hai đơn COMPLETED chỉ đóng góp 1 vào KPI chính?
3. Trong case S, tính completed rates, chênh pp và tăng tương đối B/A.
4. Tính pooled proportion và kiểm định z hai tỷ lệ hai phía của case S.
5. CI Newcombe của S khoảng [+1,07; +4,93] pp. Vì sao chưa chứng minh hiệu ứng thực vượt +1,5 pp theo rule?
6. Từ case S, tính tỷ lệ canceled và support ở A/B và chênh pp.
7. Tính \(SE\) Wald cho canceled của S và cận trên một phía 97,5%.
8. Tính cận trên Wald một phía 97,5% cho support của S. Hai guardrails có đạt +1 pp không?
9. Giải thích vì sao “cận trên >+1 pp” không đồng nghĩa “đã chứng minh hiệu ứng hại >+1 pp”.
10. Dùng \(N=10.000\), \(M_C=80.000\), \(L_K=100.000\), \(L_H=20.000\), rollout cost 2 triệu: tính lợi ích ròng điểm của S.
11. Nếu giữ \(\Delta_C=+3\) pp mà canceled/support đều không thay đổi, giá trị ròng sẽ là bao nhiêu? Vì sao đây là sensitivity scenario, không phải dữ liệu đo?
12. Với case R, tính chênh completed và giải thích vì sao p khoảng 0,39 **không chứng minh B vô hiệu**.
13. Guardrails của R có chênh lệch quan sát 0. Điều đó đã chứng nhận an toàn dưới biên +1 pp chưa? Vì sao?
14. Nêu tối thiểu bốn điều kiện để **thử lại** case R thay vì giữ A lâu dài hoặc bỏ ý tưởng.
15. Với case L, tính chênh completed, canceled và support.
16. Tại sao case L cần cả cận trên guardrails và điều kiện QA trước rollout dù p chính rất nhỏ?
17. Dùng cùng mô hình chi phí, tính lợi ích ròng case L cho 10.000 user.
18. So sánh ba quyết định S/R/L theo logic **không chỉ dựa p-value**.
19. Nếu B có SRM nghiêm trọng do mất assignment ở nhánh B, cần đưa ra trạng thái quyết định nào trước khi so KPI?
20. Vì sao không được loại user B không mở giao diện khi tính ITT?
21. Người dùng cuối cùng mới có 3 ngày theo dõi nhưng chưa completed. Có được gán outcome 0 không?
22. Khi rollout 10% lên 25%, vì sao phải xét cửa sổ hoàn tất 14 ngày?
23. Nếu có nhiều KPI xác nhận và 20 phân khúc, cần bổ sung phần nào trong kế hoạch phân tích?
24. Nếu điều kiện về giá trị ròng âm nhưng một KPI có p rất nhỏ, nên làm gì?
25. Viết **một decision memo 120–180 từ** cho case S hoặc R hoặc L; có số đếm, hiệu ứng, bất định, guardrails, kinh tế, quyết định, giới hạn và bước tiếp theo.

### Tự đối chiếu

1. \(\Delta_C=E[Y(1)-Y(0)]\) theo **assignment B vs A**, một user đủ điều kiện; exposure xảy ra sau assignment và không thay mẫu số ITT.
2. KPI là `completed_14d=1` nếu **ít nhất một** completed, không đếm số đơn.
3. S: A **700/3500=20%**, B **805/3500=23%**, chênh **+3 pp**, tăng tương đối **15%**.
4. \(p_{pool}=1505/7000=0,215\), \(SE_0\approx0,00982\), \(z\approx3,055\), p hai phía **≈0,0023**.
5. Vì cận dưới **+1,07 pp** thấp hơn **+1,5 pp**; dữ liệu vẫn phù hợp với mức lợi ích thấp hơn biên.
6. Hủy **6%→8%=+2 pp**; hỗ trợ **10%→12%=+2 pp**.
7. \(SE_K\approx0,00609\), \(U_K=0,02+1,96(0,00609)\approx0,0319\) = **+3,19 pp**.
8. \(SE_H\approx0,00748\), \(U_H\approx0,02+1,96(0,00748)=0,0347\) = **+3,47 pp**. **Không đạt** biên +1 pp ở cả hai.
9. Cận trên lớn biểu thị **chưa loại trừ tổn hại lớn** theo phép đánh giá đã chọn; không phải kiểm định xác nhận hiệu ứng thực chắc vượt +1 pp.
10. \(300\cdot80.000-200\cdot100.000-200\cdot20.000-2.000.000=\boxed{-2.000.000\ \mathrm{VND}}\).
11. \(300\cdot80.000-2.000.000=\boxed{+22.000.000\ \mathrm{VND}}\). Đây là **thử giả định**, không xuất hiện trong dữ liệu S đã cho.
12. R: 20%→21,75%, chênh **+1,75 pp**, p≈0,39, CI còn rộng (Wald minh họa **[−2,23; +5,73] pp**); không bác bỏ H0 không có nghĩa \(\Delta=0\).
13. **Chưa.** Với n=800/nhánh, cận trên một phía của từng guardrail còn vượt +1 pp dù hiệu ứng quan sát =0; cần thêm precision.
14. Cần câu hỏi quyết định quan trọng, không có tác hại cấp thiết, khả năng thông tin mới thay đổi quyết định, traffic/thiết kế đủ, chi phí thỏa đáng, **protocol mới** hoặc quy tắc tuần tự có sẵn hợp lệ.
15. L: completed **20%→24%=+4 pp**; hủy **6%→5,9%=−0,1 pp**; hỗ trợ **10%→9,8%=−0,2 pp**.
16. P chính không chứng nhận an toàn/khả năng suy rộng; cận guardrails và QA bảo vệ người dùng trước rollout.
17. \(400\cdot80.000+10\cdot100.000+20\cdot20.000-2.000.000=\boxed{+31.400.000\ \mathrm{VND}}\).
18. **S dừng B hiện tại** (guardrails và net xấu, CI chính chưa vượt biên); **R thử mới có điều kiện** (chưa đủ precision/safety); **L rollout từng bước** nếu QA, ngưỡng an toàn, giá trị và ngoại suy phù hợp.
19. **HOLD / INVALID**, điều tra randomization và assignment; không vội kết luận B thua/thắng.
20. Điều kiện exposure sau random có thể phụ thuộc treatment và intent; loại gây **selection bias**.
21. **Không**; outcome 14 ngày chưa mature, không phải không hoàn tất.
22. KPI 14 ngày chưa phản ánh đầy đủ cohort mới ở ngày thứ 2; cần maturation và quyết định chuyển giai đoạn đúng lịch.
23. Xác định primary family, bội số, exploratory/confirmatory, phương pháp tương tác/phân khúc và ngưỡng đã chốt.
24. Không rollout chỉ vì p; xác minh đơn vị đóng góp, guardrails, chi phí, rủi ro và có thể dừng/thiết kế lại.
25. Bản đạt phải ghi đúng case đã chọn, **không trộn ba case**, n/x A-B, pp và CI/p, guardrails, kinh tế, QA/assumptions, hành động, owner và bước theo dõi/xác nhận.

## 31. Checklist trước khi ký quyết định sau A/B test

~~~text
CÂU HỎI VÀ TẬP PHÂN TÍCH
[ ] Câu hỏi kinh doanh, ITT estimand và nhóm mục tiêu được chốt.
[ ] Assignment vs exposure vs redemption/interaction không bị đánh tráo.
[ ] Đơn vị random và grain KPI đúng (một user một outcome/KPI).
[ ] Không loại user vì hành vi sau random hoặc vì outcome không thuận lợi.
[ ] Tỷ lệ A/B, sample ratio và sticky assignment đã được audit.

CHẤT LƯỢNG VÀ THỜI GIAN
[ ] Mọi user có đủ 14 ngày follow-up.
[ ] Source watermark, late events và snapshot as_of đã xác minh.
[ ] Missing/immature tách khỏi outcome 0.
[ ] Event duplicate, order status, timezone và nguồn test được xử lý.
[ ] SRM, eligibility/exclusion và protocol deviation được báo đầy đủ.
[ ] Nếu dữ liệu hỏng, dùng trạng thái HOLD chứ không báo win/loss.

HIỆU ỨNG CHÍNH VÀ BẤT ĐỊNH
[ ] Báo n_A, x_A, n_B, x_B và rates trước lift.
[ ] Báo lift theo pp và % tương đối có mẫu số rõ.
[ ] Giả thuyết, chiều kiểm định, alpha và CI method nhất quán protocol.
[ ] P-value không bị diễn giải thành xác suất H0 đúng.
[ ] Kiểm tra cận hiệu ứng so với ngưỡng lợi ích kinh doanh đã chốt.
[ ] Không gọi không bác bỏ H0 là chứng minh A và B tương đương.
[ ] MDE tính cỡ mẫu không bị đánh đồng với ngưỡng hiệu quả xác nhận.

GUARDRAILS VÀ RỦI RO
[ ] Định nghĩa metric bảo vệ ở cấp user/đơn/event rõ ràng.
[ ] Báo điểm ước lượng, cận bất định, biên tổn hại và phương pháp.
[ ] Có kiểm soát bội số nếu cần bảo đảm đồng thời nhiều guardrails.
[ ] Không lấy p>0,05 trên guardrail làm bằng chứng không bị hại.
[ ] Có runbook và quyền dừng khi có sự cố nghiêm trọng.
[ ] Kiểm tra sự phụ thuộc giữa completed/cancel/support khi mô hình hóa net.

GIÁ TRỊ KINH DOANH VÀ SUY RỘNG
[ ] Giá trị tăng thêm và chi phí biên được kế toán xác nhận không trùng.
[ ] Có kịch bản sensitivity/chi phí thấp và cao, không chỉ net điểm.
[ ] Traffic rollout, seasonality và cơ cấu người dùng được đánh giá.
[ ] Có kế hoạch monitor, holdout, rollback và sign-off vận hành.
[ ] Không tự suy một hiệu ứng ngắn hạn thành lợi nhuận dài hạn chắc chắn.

QUYẾT ĐỊNH VÀ BÀN GIAO
[ ] Quyết định rõ: triển khai từng bước, thử lại có điều kiện, dừng B, hay HOLD.
[ ] Nêu bằng chứng ủng hộ, bằng chứng chống và giới hạn.
[ ] Nếu thử lại: nêu giá trị thông tin mới, protocol/cỡ mẫu, safety.
[ ] Nếu rollout: nêu giai đoạn, ngưỡng chuyển, owner và rollback.
[ ] Nếu dừng: phân biệt dừng phiên bản hiện tại với bỏ ý tưởng vĩnh viễn.
[ ] Mọi phân tích hậu kiểm, phân khúc, peeking và sửa protocol được gắn nhãn.
[ ] Có decision memo, người phê duyệt, data_as_of và code version.
~~~

**Ghi nhớ:** Một quyết định A/B test đáng tin là **kết luận từ toàn bộ bằng chứng**, không phải phần thưởng cho một p-value nhỏ. Case **S** có KPI chính tăng **+3 pp** nhưng guardrails xấu và giá trị ròng điểm âm nên **không triển khai B hiện tại**; case **R** có bất định lớn nên chỉ **thử lại khi thông tin mới đáng giá và an toàn**; case **L** có bằng chứng hiệu quả, cận guardrail theo biên và lợi ích ròng dương nên có thể **triển khai từng bước với giám sát**. Trước mọi quyết định, hãy giữ đúng **ITT, thời điểm chốt dữ liệu, hiệu ứng có dấu, CI, ngưỡng kinh doanh, guardrails và phạm vi suy rộng** — rồi ghi rõ **ai quyết định, tại sao và điều gì khiến quyết định phải được xem lại**.
