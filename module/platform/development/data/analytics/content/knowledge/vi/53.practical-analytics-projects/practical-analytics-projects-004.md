# Ước lượng và kiểm định khác biệt giữa hai nhóm có kiểm tra giả định

Một nhóm vận hành muốn biết liệu quy trình mới có giúp khách hàng nhận được cuộc liên hệ đầu tiên nhanh hơn quy trình hiện tại hay không. Chỉ nhìn thấy thời gian trung bình của nhóm mới thấp hơn chưa đủ để kết luận: hai nhóm có thể khác nhau từ trước, số quan sát ít, dữ liệu có ngoại lệ hoặc độ bất định lớn. Một dự án phân tích tốt cần **xác định hiệu ứng muốn ước lượng, kiểm tra thiết kế và dữ liệu, chọn phương pháp phù hợp, trình bày khoảng tin cậy và đưa ra khuyến nghị có điều kiện**.

Đây là bài thực hành của chương **Dự án thực hành**, thuộc dịch vụ **DATA_ANALYTICS**: chuyển một câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu và kiểm định giả thuyết, sau đó diễn giải kết quả để hỗ trợ quyết định.

**Lưu ý dữ liệu:** Toàn bộ tên nhóm, mã yêu cầu, số liệu, thời gian, kết quả kiểm định và tình huống kinh doanh dưới đây là **dữ liệu tổng hợp hư cấu phục vụ học tập**, không phải số liệu thực tế của bất kỳ doanh nghiệp nào. Các đoạn SQL, Python và R là ví dụ người học có thể chạy trong môi trường phù hợp; bài không tự chạy mã.

## 1. Mục tiêu học tập và sản phẩm cuối

Sau khi thực hành, bạn có thể:

1. Chuyển câu hỏi “hai nhóm có khác nhau không?” thành một **estimand** có hướng và đơn vị rõ ràng.
2. Xác định đơn vị phân tích, population, mẫu số, thời điểm quan sát và nhóm so sánh.
3. Phân biệt hai nhóm độc lập với dữ liệu ghép cặp/trước–sau.
4. Chọn kiểm định phù hợp cho outcome liên tục hoặc nhị phân.
5. Kiểm tra giả định: độc lập, cơ chế gán nhóm, phân phối, ngoại lệ, phương sai và dữ liệu thiếu.
6. Tính chênh lệch trung bình, sai số chuẩn, Welch t-statistic, bậc tự do và khoảng tin cậy 95%.
7. Tách **kích thước hiệu ứng**, **độ bất định**, **p-value** và **ý nghĩa kinh doanh**.
8. Thực hiện kiểm tra độ nhạy và tránh thay đổi phương pháp sau khi nhìn thấy p-value.
9. Viết phân tích tái lập bằng Python, R và SQL với dữ liệu tổng hợp.
10. Tạo decision memo nêu kết quả, điều kiện áp dụng và bước tiếp theo.

Sản phẩm cuối dự án gồm **analysis plan**, bảng kiểm tra chất lượng, bảng mô tả hai nhóm, kết quả ước lượng/khoảng tin cậy, bảng kiểm tra giả định, sensitivity analysis và khuyến nghị có owner.

## 2. Bối cảnh và câu hỏi kinh doanh

Giả sử một nền tảng cung cấp dịch vụ hỗ trợ cho yêu cầu đặt chỗ thử nghiệm hai quy trình liên hệ khách hàng:

- **Nhóm C (control):** xử lý yêu cầu theo quy trình hiện tại.
- **Nhóm T (treatment):** xử lý theo quy trình mới, có bước phân loại ưu tiên tự động.
- **Outcome chính:** số phút từ lúc yêu cầu được tạo hợp lệ đến khi có **lần liên hệ đầu tiên**, tính cho từng yêu cầu.
- **Hướng tốt hơn:** số phút **thấp hơn**.
- **Phạm vi giả định:** tất cả yêu cầu hoàn chỉnh, mỗi người chỉ có một yêu cầu, ngẫu nhiên hóa độc lập ở cấp yêu cầu/người, đo trong cùng cửa sổ nghiệp vụ.

Câu hỏi phân tích:

> Quy trình mới có làm giảm **thời gian liên hệ đầu tiên trung bình** so với quy trình hiện tại trong population yêu cầu đủ điều kiện hay không? Nếu có dấu hiệu giảm, mức giảm ước lượng và độ bất định lớn đến đâu?

### 2.1. Câu hỏi chưa đủ rõ

“Treatment tốt hơn control không?” chưa nói:

- Tốt hơn theo **metric** nào?
- Đo theo user, ticket hay interaction?
- Giảm thời gian trung bình, trung vị hay tỷ lệ đạt SLA?
- So sánh nhóm gán ngẫu nhiên hay nhóm tự chọn?
- Kỳ quan sát, timezone và quy tắc dữ liệu thiếu?
- Cần mức cải thiện bao nhiêu để đáng triển khai?

Không nên chọn metric và cách phân tích sau khi nhìn kết quả, vì điều đó tạo thêm cơ hội tìm thấy một so sánh có vẻ thuận lợi một cách ngẫu nhiên.

## 3. Estimand: đại lượng cần ước lượng

Gọi \(Y_C\) là thời gian liên hệ đầu tiên của một đơn vị dưới quy trình C và \(Y_T\) là thời gian dưới quy trình T.

Đại lượng chính là **chênh lệch kỳ vọng trung bình treatment trừ control**:

\[
\Delta=\mu_T-\mu_C
\]

Trong đó:

- \(\mu_T\): thời gian trung bình ở population T.
- \(\mu_C\): thời gian trung bình ở population C.
- \(\Delta\): hiệu ứng đo bằng **phút**; \(\Delta<0\) nghĩa treatment nhanh hơn.

Ước lượng từ mẫu:

\[
\widehat{\Delta}=\overline{Y}_T-\overline{Y}_C
\]

Không nhầm \(\widehat{\Delta}\) với hiệu ứng chắc chắn ở population. Một mẫu ngẫu nhiên khác có thể cho giá trị khác.

### 3.1. Statistical estimand và causal estimand

Nếu nhóm được gán ngẫu nhiên, thực hiện đúng assignment, không có interference đáng kể và outcome/eligibility được đo như nhau, chênh lệch mean theo nhóm có thể ước lượng **intention-to-treat (ITT) effect** của việc *được gán* quy trình mới.

Nếu nhóm không ngẫu nhiên — chẳng hạn ticket khó tự được chuyển sang treatment — chênh lệch mean chỉ là liên hệ quan sát, **không tự chứng minh nguyên nhân**. Khi đó cần thiết kế causal inference, kiểm soát confounding và diễn giải giới hạn.

### 3.2. Ngưỡng có ý nghĩa thực tiễn

Trước khi phân tích, nhóm vận hành đặt ví dụ một **minimum practically important improvement** là giảm trung bình ít nhất **3 phút**. Đây là ngưỡng quyết định giả định, không phải ngưỡng thống kê phổ quát.

- \(\Delta\le -3\) phút: điểm ước lượng đạt mục tiêu giảm ≥3 phút.
- \(-3<\Delta<0\): có thể cải thiện nhưng chưa đạt mục tiêu điểm.
- \(\Delta\ge0\): điểm ước lượng không cho thấy cải thiện.

Một điểm ước lượng vượt ngưỡng **không đủ** để xác nhận hiệu ứng thật chắc chắn vượt ngưỡng; cần đọc khoảng tin cậy so với mốc \(-3\) phút và kiểm tra rủi ro của quyết định.

## 4. Dữ liệu tổng hợp chính: 24 yêu cầu độc lập

Giả sử mỗi nhóm có đúng 12 yêu cầu đã được quan sát đầy đủ. Bảng dưới là **toàn bộ dữ liệu thực hành**, không phải trích mẫu từ dữ liệu thật.

| Thứ tự | Mã control | C: phút | Mã treatment | T: phút |
| ---: | --- | ---: | --- | ---: |
| 1 | C01 | 18 | T01 | 16 |
| 2 | C02 | 20 | T02 | 17 |
| 3 | C03 | 21 | T03 | 18 |
| 4 | C04 | 22 | T04 | 19 |
| 5 | C05 | 24 | T05 | 20 |
| 6 | C06 | 25 | T06 | 21 |
| 7 | C07 | 26 | T07 | 22 |
| 8 | C08 | 27 | T08 | 23 |
| 9 | C09 | 28 | T09 | 24 |
| 10 | C10 | 30 | T10 | 25 |
| 11 | C11 | 31 | T11 | 26 |
| 12 | C12 | 32 | T12 | 27 |

**Quan trọng:** hai cột đặt cạnh nhau **chỉ để tiết kiệm diện tích trình bày**. C01 và T01 không tạo thành một cặp quan sát trước–sau, không thuộc cùng một người và không có quan hệ matched-pair. Phương pháp chính là **hai mẫu độc lập**.

### 4.1. Data dictionary

| Trường | Kiểu | Ý nghĩa | Quality rule |
| --- | --- | --- | --- |
| `request_id` | String | ID yêu cầu giả định | Duy nhất |
| `variant` | Category | `control` hoặc `treatment` | Không NULL, đúng nhãn |
| `first_contact_minutes` | Numeric | Phút đến liên hệ đầu tiên | Không âm, hữu hạn |
| `is_eligible` | Boolean | Có thuộc population đã định nghĩa | Rõ rule, không dùng outcome để lọc |
| `assigned_at` | Timestamp | Thời điểm gán nhóm | Nằm trong thời gian thử nghiệm |
| `observed_until` | Timestamp | Thời điểm đủ thời gian quan sát | Đủ outcome window, không censoring ngoài dự kiến |

Trong bảng 24 dòng, ba trường thiết yếu là `request_id`, `variant`, `first_contact_minutes`. Các metadata khác được xem là đã thỏa điều kiện theo giả định. Khi áp dụng vào production, không được bỏ qua chúng.

### 4.2. Giới hạn minh họa

Mẫu chỉ 12 đơn vị mỗi nhóm nên:

- Kiểm tra phân phối bằng mắt và thống kê mẫu có độ bất định đáng kể.
- Không có cơ sở khẳng định phương pháp đúng cho mọi trường hợp dữ liệu lệch nặng.
- Kết quả nếu có vẻ “significant” vẫn cần cân nhắc rủi ro triển khai và tái lập.
- Đây là thiết kế minh họa, không phải căn cứ để ra quyết định kinh doanh thật.

## 5. Kế hoạch phân tích trước khi xem kết quả

Một analysis plan ngắn có thể ghi:

1. **Primary metric:** mean `first_contact_minutes` trong 24 giờ đầu theo ticket đủ điều kiện.
2. **Primary contrast:** treatment trừ control, đơn vị phút.
3. **Population:** yêu cầu hợp lệ được randomized trong thời gian thử nghiệm; mỗi người/ticket xuất hiện một lần.
4. **Primary analysis:** Welch two-sample t-test và 95% confidence interval cho chênh lệch mean.
5. **Significance level:** hai phía \(\alpha=0.05\); ưu tiên báo khoảng tin cậy, không chỉ kết luận dựa trên p-value.
6. **Assumptions:** independence, randomization integrity, valid outcome measurement, no differential missingness, finite variance, phân phối không có outlier cực đoan.
7. **Diagnostics:** missingness, sample counts, mean/median/SD, histogram/boxplot/QQ plot, outlier review, variance ratio.
8. **Sensitivity:** robust/permutation hoặc bootstrap theo đơn vị randomization; giữ nguyên estimand khi so sánh.
9. **Business threshold:** cải thiện ít nhất 3 phút theo điểm ước lượng; xem 95% CI và guardrails.
10. **Reporting:** n, mean/SD, difference, CI, p, assumptions, limitations và recommendation.

Đăng ký trước các lựa chọn quan trọng giúp giảm lựa chọn hậu nghiệm. Trong bài thực hành có thể thử thêm phương pháp minh họa, nhưng phải đánh dấu **exploratory** nếu không nằm trong plan ban đầu.

## 6. Bước kiểm tra dữ liệu trước khi kiểm định

Kiểm tra dữ liệu theo thứ tự:

1. **Schema:** mã, nhóm, outcome và timestamp có đúng kiểu?
2. **Completeness:** bao nhiêu row thiếu outcome? Có bị censoring hay mất log?
3. **Unique analysis unit:** ID có lặp? Một khách hàng có nhiều ticket?
4. **Assignment:** control/treatment có nhãn hợp lệ? Có crossover không?
5. **Eligibility:** điều kiện lọc có được xác định trước và áp dụng như nhau?
6. **Range:** giá trị âm, vô cực hoặc timestamp đảo chiều?
7. **Window:** cùng thời gian quan sát? Ticket đến cuối kỳ có đủ 24 giờ?
8. **Measurement:** thay đổi định nghĩa “first contact” giữa hai nhóm không?
9. **External events:** có outage, staffing khác nhau, ưu tiên vùng khác nhau?
10. **Privacy:** không cần và không xuất PII thật trong notebook/lời giải.

Với bộ dữ liệu tổng hợp:

| Check | Kết quả |
| --- | --- |
| Tổng số ticket | 24 |
| Control/Treatment | 12 / 12 |
| Thiếu outcome | 0 |
| Trùng request ID | 0 |
| Giá trị âm | 0 |
| Khoảng quan sát | Control: 18–32 phút; Treatment: 16–27 phút |
| Independent units | Giả định đúng theo thiết kế minh họa |

Không được dùng việc dữ liệu “trông sạch” để tự suy ra assignment đúng ngẫu nhiên hoặc không có confounding. Những điều này cần được xác nhận từ thiết kế và log triển khai.

## 7. Khám phá dữ liệu: mô tả trước khi suy luận

Các thống kê mẫu tính từ bảng 24 ticket:

| Thống kê | Control | Treatment |
| --- | ---: | ---: |
| \(n\) | 12 | 12 |
| Tổng thời gian (phút) | 304 | 258 |
| Mean (phút) | 25,333 | 21,500 |
| Median (phút) | 25,5 | 21,5 |
| Sample variance (phút²) | 20,242 | 13,000 |
| Sample SD (phút) | 4,499 | 3,606 |
| Min–max (phút) | 18–32 | 16–27 |

Điểm ước lượng chênh lệch mean:

\[
\widehat{\Delta}
=\frac{258}{12}-\frac{304}{12}
=21.5-25.333\ldots
=\boxed{-3.833\text{ phút}}
\]

Điều này có nghĩa trong mẫu tổng hợp, treatment nhanh hơn control **khoảng 3,83 phút trung bình**. Nó không chứng minh hiệu ứng population chắc chắn âm.

### 7.1. Công thức mean và sample variance

Với nhóm \(g\), kích thước \(n_g\):

\[
\overline{Y}_g=\frac{1}{n_g}\sum_{i=1}^{n_g}Y_{ig}
\]

\[
s_g^2=\frac{1}{n_g-1}
\sum_{i=1}^{n_g}(Y_{ig}-\overline{Y}_g)^2
\]

Sử dụng \(n_g-1\) cho **sample variance**, không phải \(n_g\). Standard deviation \(s_g=\sqrt{s_g^2}\).

### 7.2. Mean khác median

Với control đã sắp theo thứ tự, hai quan sát giữa là 25 và 26:

\[
\operatorname{Median}_C=\frac{25+26}{2}=25.5
\]

Treatment có hai giá trị giữa là 21 và 22:

\[
\operatorname{Median}_T=\frac{21+22}{2}=21.5
\]

Median difference của hai nhóm bằng \(-4\) phút. Nhưng **difference of medians** không phải luôn là **median of pairwise differences**, và không phải estimand mean chính đã đăng ký. Nếu chuyển từ mean sang median sau khi nhìn dữ liệu phải giải thích đây là một phân tích khác.

### 7.3. Đồ thị cần xem

- Histogram hoặc density theo nhóm: quan sát độ lệch, đa đỉnh và khoảng giá trị.
- Boxplot kèm jittered points: thấy toàn bộ 24 quan sát và ngoại lệ.
- QQ plots so với phân phối chuẩn: hỗ trợ đánh giá hình dạng phần đuôi.
- Biểu đồ missingness theo variant, ngày, agent và khu vực.

Không dùng riêng một biểu đồ hoặc Shapiro p-value để “chứng minh dữ liệu chuẩn”. Dữ liệu nhỏ có ít power để phát hiện lệch chuẩn, trong khi dữ liệu rất lớn có thể cho p-value nhỏ vì lệch không đáng kể về thực tiễn.

## 8. Chọn bài kiểm định từ thiết kế và estimand

| Câu hỏi / cấu trúc | Phương pháp thường cân nhắc | Estimand hoặc kiểm tra |
| --- | --- | --- |
| Mean, hai nhóm độc lập, outcome liên tục | **Welch two-sample t** | Difference in means |
| Mean, giả định equal variance thực sự phù hợp | Student pooled t | Difference in means |
| Mean, paired trước–sau / matched | Paired t trên differences | Mean paired difference |
| Phân phối lệch/outliers rõ | Robust mean / trimmed mean / permutation | Định nghĩa estimand lại cho rõ |
| Thứ hạng/phân phối, hai nhóm độc lập | Mann–Whitney U | Khác biệt thứ hạng/phân phối; không mặc định là median difference |
| Tỷ lệ nhị phân hai nhóm | Difference in proportions; CI/test phù hợp | Risk difference, risk ratio |
| Dữ liệu đếm exposure khác nhau | Poisson/negative binomial với offset | Rate ratio hoặc rate difference |
| Time-to-event có censoring | Survival analysis | Survival difference/hazard-based contrast |
| Clustered users/agents/sites | Cluster-aware SE/analysis | Effect với clustering |

**Chọn dựa trên dữ liệu và câu hỏi, không dựa vào p-value nào nhỏ hơn.** Mann–Whitney không phải thay thế mặc định cho Welch mỗi khi Shapiro test không đạt, bởi hai kiểm định có giả thuyết và mục tiêu khác nhau.

## 9. Kiểm tra giả định theo thứ tự rủi ro

Đừng bắt đầu bằng câu “dữ liệu có phân phối chuẩn không?”. Cần kiểm tra trước các giả định thiết kế mà kiểm định thống kê không thể sửa bằng một thao tác chọn hàm.

| Giả định / điều kiện | Vì sao quan trọng | Cách kiểm tra | Nếu không đạt |
| --- | --- | --- | --- |
| **Đúng đơn vị ngẫu nhiên hóa** | Quyết định tính độc lập và SE | Assignment logs, ID mapping | Phân tích theo đúng unit/cluster |
| **Hai nhóm độc lập** | Welch SE dùng tổng hai variance components | Không shared users, repeat tickets, common agents gây phụ thuộc? | Paired/cluster-aware model |
| **Randomization integrity** | Diễn giải nhân quả/ITT | Allocation audit, sample ratio, temporal patterns | Điều tra trước khi xem p |
| **Cùng metric/outcome window** | So sánh cùng đại lượng | Instrumentation/data dictionary | Chuẩn hóa measurement |
| **Không có missingness lệch nhóm** | Complete-case có thể tạo bias | Missingness rates, lý do thiếu, thời gian follow-up | Sensitivity, missing-data strategy |
| **Outcome hợp lệ** | Tránh số âm, unit sai, censoring | Range, logs, timestamp arithmetic | Sửa nguồn theo rule; không winsorize tùy tiện |
| **Variance hữu hạn** | Mean/SE và t approximation | Tail/outlier inspection | Robust estimand/sensitivity |
| **Xấp xỉ phân phối mean** | Mẫu nhỏ có thể lệch nhiều | Histograms, QQ, skewness, domain knowledge | Xem robust/permutation và hạn chế suy luận |
| **Không interference lớn** | ITT của một user có thể bị ảnh hưởng bởi nhóm khác | Staffing/queue shared resources | Thiết kế cluster/điều chỉnh inference |

### 9.1. Độc lập quan trọng hơn hình dạng phân phối

Nếu 24 quan sát thực tế là 24 tickets của **4 khách hàng**, việc coi 24 dòng độc lập thường làm SE quá nhỏ. Số dòng không phải lúc nào cũng bằng effective sample size. Tương tự, nhiều tickets cùng nhân viên/ca trực có thể tạo tương quan cụm.

Khi randomization ở cấp nhân viên hoặc chi nhánh, cần phân tích theo cụm hoặc dùng standard errors phù hợp; không áp dụng Welch như thể từng ticket là một phép gán độc lập.

### 9.2. Không chỉ nhìn p-value của Shapiro

Shapiro–Wilk có thể dùng như một chẩn đoán bổ sung. Nhưng:

- \(p>0.05\) không chứng minh dữ liệu normal.
- \(p<0.05\) không tự động làm Welch vô giá trị trong mẫu đủ lớn.
- Khi \(n=12\) mỗi nhóm, ưu tiên nhìn QQ plot, ngoại lệ và cơ chế sinh dữ liệu.
- Phân phối **outcome cá nhân** và phân phối **sample mean** là hai khái niệm khác.

Với hai mẫu độc lập đến từ phân phối chuẩn và có phương sai population bằng nhau, **Student pooled t** có phân phối t chính xác dưới giả thuyết không. **Welch t** dùng xấp xỉ bậc tự do Satterthwaite khi phương sai không bị buộc bằng nhau; kết quả được xem là xấp xỉ, kể cả khi outcome có phân phối chuẩn. Trong nhiều trường hợp Welch chịu đựng được một số sai lệch khỏi chuẩn, nhưng không phải mọi dạng heavy tail, censoring hoặc dependence.

### 9.3. Không cần phương sai bằng nhau để dùng Welch

Student pooled t-test giả định hai population có phương sai như nhau. Welch t-test **không yêu cầu** giả định đó và thường là lựa chọn mặc định hợp lý cho hai mean độc lập. Không bắt buộc chạy F-test hay Levene rồi mới quyết định dùng Welch hay Student theo p-value của pretest.

Trong mẫu chính:

\[
\frac{s_C^2}{s_T^2}=\frac{20.2424}{13}\approx1.557
\]

Hai sample variances không bằng nhau, nhưng riêng tỷ số này không xác nhận population variances khác nhau. Dùng Welch theo analysis plan ngay từ đầu tránh thay mô hình theo một kiểm định phụ.

### 9.4. Outlier là dữ liệu hay lỗi đo?

Nếu có một ticket 180 phút trong khi đa số 15–35 phút:

1. Kiểm tra timestamp, timezone, unit và sự kiện log.
2. Xác định nó là trường hợp hợp lệ (ví dụ xử lý chậm thật) hay lỗi dữ liệu.
3. Nếu hợp lệ, không xóa chỉ vì làm p-value đổi.
4. Xem metric mean có còn đúng với câu hỏi kinh doanh không.
5. Chạy phân tích độ nhạy đã định nghĩa và báo cả kết quả.

Không loại quan sát “bất thường” bằng ngưỡng z-score mà không có data-quality rule và bằng chứng nghiệp vụ.

## 10. Ước lượng chênh lệch mean bằng Welch

Với \(n_T,n_C\) độc lập, sample variances \(s_T^2,s_C^2\), sai số chuẩn ước lượng difference in means:

\[
SE(\widehat{\Delta})=
\sqrt{\frac{s_T^2}{n_T}+\frac{s_C^2}{n_C}}
\]

Thế dữ liệu tổng hợp:

\[
SE=\sqrt{\frac{13}{12}+\frac{20.242424}{12}}
\approx\boxed{1.6644\text{ phút}}
\]

### 10.1. Welch t-statistic

Kiểm định giả thuyết \(H_0:\Delta=0\):

\[
t=
\frac{\widehat{\Delta}-0}
{SE(\widehat{\Delta})}
=\frac{-3.8333}{1.6644}
\approx\boxed{-2.303}
\]

### 10.2. Bậc tự do Welch–Satterthwaite

Đặt \(a=s_T^2/n_T\), \(b=s_C^2/n_C\). Degrees of freedom:

\[
\nu=
\frac{(a+b)^2}
{\frac{a^2}{n_T-1}+\frac{b^2}{n_C-1}}
\]

Trong trường hợp này \(a=13/12\), \(b\approx20.242424/12\), nên:

\[
\nu\approx\boxed{21.003}
\]

Không tự làm tròn \(\nu\) trước khi phần mềm tính p-value. Con số \(\nu\) có thể không nguyên.

### 10.3. Khoảng tin cậy 95%

Với quantile \(t_{0.975,\nu}\):

\[
CI_{95\%}=
\widehat{\Delta}\ \pm\
t_{0.975,\nu}\times SE
\]

Vì \(t_{0.975,21.003}\approx2.080\):

\[
-3.8333\ \pm\ 2.080\times1.6644
\]

\[
\boxed{CI_{95\%}\approx[-7.30,\,-0.37]\text{ phút}}
\]

Khoảng này theo thứ tự **treatment trừ control**; hai đầu đều âm nên cho thấy bằng chứng một mức giảm mean dưới các giả định.

### 10.4. P-value hai phía

Với \(t\approx-2.303\) và \(\nu\approx21.003\), p-value hai phía:

\[
p=2P(T_{\nu}\ge|t|)\approx\boxed{0.0316}
\]

Ở mức ý nghĩa hai phía 5%, p nhỏ hơn 0,05. Ta **bác bỏ giả thuyết không có khác biệt mean** dưới mô hình kiểm định đã chọn. Không được diễn giải “xác suất giả thuyết không đúng là 96,84%” hoặc “xác suất treatment tốt hơn là 96,84%”. P-value là xác suất về dữ liệu/độ cực đoan giả định \(H_0\), không phải xác suất một giả thuyết đúng.

### 10.5. Bảng kết quả chính

| Chỉ số | Giá trị minh họa |
| --- | ---: |
| \(n_C,n_T\) | 12, 12 |
| Mean C | 25,333 phút |
| Mean T | 21,500 phút |
| \(\widehat{\Delta}=T-C\) | **−3,833 phút** |
| \(SE\) | 1,664 phút |
| Welch t | −2,303 |
| Welch df | 21,003 |
| p-value hai phía | ≈0,0316 |
| 95% CI cho T−C | **[−7,30; −0,37] phút** |
| Relative change của sample means | ≈−15,13% |

Relative change \((21.5-25.3333)/25.3333\approx-15.13\%\) là **mô tả điểm**, không cùng đơn vị với CI tính bằng phút. Muốn CI cho relative effect cần phương pháp riêng; không lấy hai đầu CI phút chia máy móc mà không đánh giá bất định của baseline.

## 11. Đọc kết quả đúng: thống kê khác quyết định kinh doanh

Có hai ngưỡng khác nhau:

- **Null threshold:** \(\Delta=0\), hỏi có bằng chứng khác biệt mean không?
- **Business threshold:** \(\Delta=-3\) phút, hỏi có bằng chứng mức cải thiện **ít nhất** 3 phút không?

Point estimate \(-3.83\) phút vượt ngưỡng kinh doanh. Tuy nhiên khoảng tin cậy 95% \([-7.30;-0.37]\) bao gồm cả các hiệu ứng **chưa đạt 3 phút**, chẳng hạn \(-1\) phút. Vì thế:

1. Có bằng chứng mean treatment khác mean control theo kiểm định hai phía đã định nghĩa.
2. Điểm ước lượng cho thấy treatment nhanh hơn trung bình 3,83 phút.
3. **Chưa có bằng chứng đủ mạnh rằng mức cải thiện chắc chắn đạt 3 phút**.
4. Trước rollout quy mô lớn nên xem guardrails, chi phí và cân nhắc mẫu lớn hơn/replication.

Nếu mục tiêu ra quyết định là chứng minh \(\Delta<-3\), phải đặt một phép kiểm định hoặc confidence bound tương ứng **trước khi nhìn kết quả**. Một kiểm định \(H_0:\Delta=0\) với p nhỏ không tự động chứng minh được mốc \(-3\).

### 11.1. Khoảng tin cậy có nghĩa gì?

Trong diễn giải frequentist, nếu lặp lại quy trình lấy mẫu và tạo CI bằng cùng phương pháp dưới các giả định, khoảng 95% các CI như thế sẽ bao chứa tham số thật. Không nên nói “xác suất 95% tham số cố định nằm trong khoảng CI đã quan sát” theo cách hiểu frequentist.

### 11.2. “Không significant” không phải “hai nhóm tương đương”

Nếu CI chứa 0, ta chưa có bằng chứng đủ để loại 0 theo mức alpha đã định, không có nghĩa hai nhóm chắc chắn tương đương. Để khẳng định tương đương cần **equivalence margin** và thiết kế kiểm định tương đương (ví dụ TOST), chứ không chỉ p-value lớn.

### 11.3. Ý nghĩa vận hành

Giảm 3,83 phút có thể quan trọng với SLA, trải nghiệm hoặc năng suất. Nhưng cần đo tác động đi kèm: tỷ lệ liên hệ thành công, chi phí đội vận hành, chất lượng tư vấn, khiếu nại và mức công bằng giữa các vùng/ca trực. Một quy trình nhanh hơn nhưng tỷ lệ liên hệ sai khách hàng cao hơn có thể không đáng triển khai.

## 12. Chọn giả thuyết một phía hay hai phía

Ở dự án này dùng **hai phía**:

\[
H_0:\Delta=0,\qquad H_1:\Delta\ne0
\]

Một kiểm định một phía có thể đặt:

\[
H_0:\Delta\ge0,\qquad H_1:\Delta<0
\]

Nhưng lựa chọn phải có lý do **trước khi xem kết quả**, nhất là nếu chiều xấu đi cũng rất quan trọng. Không đổi từ hai phía sang một phía chỉ vì p hai phía hơi lớn hơn 0,05.

Kiểm định business threshold \(-3\) phút là câu hỏi khác:

\[
H_0:\Delta\ge-3,\qquad H_1:\Delta<-3
\]

Trong mẫu chính, statistic tại mốc \(-3\):

\[
t_{-3}=
\frac{-3.8333-(-3)}{1.6644}
\approx-0.501
\]

Điều đó chưa hỗ trợ kết luận mạnh về việc vượt ngưỡng −3 phút. Khuyến nghị không lẫn nó với kiểm định khác biệt so với 0.

## 13. Tại sao không dùng Student pooled t làm mặc định?

Student two-sample pooled t-test dùng common variance:

\[
s_p^2=
\frac{(n_T-1)s_T^2+(n_C-1)s_C^2}
{n_T+n_C-2}
\]

và \(SE_p=s_p\sqrt{1/n_T+1/n_C}\).

Trong ví dụ hai nhóm cùng \(n=12\), pooled và Welch standard errors bằng nhau về mặt số học, vì trọng số mẫu cân bằng; nhưng df/phạm vi giả định khác. Khi số quan sát **không cân bằng** và variance khác nhau, pooled t có thể cho sai số chuẩn và mức lỗi loại I không phù hợp.

**Nguyên tắc:** nếu không có lý do vững để giả định equal population variances, Welch là lựa chọn hợp lý cho mean difference giữa hai nhóm độc lập. Không chuyển sang Student chỉ vì một pretest phương sai không có ý nghĩa.

### 13.1. Standardized effect size

Đôi khi muốn so sánh mức chênh giữa các thang đo, có thể báo Cohen's \(d\) với pooled SD, kèm chú thích và small-sample correction như Hedges' \(g\). Nhưng với outcome kinh doanh đo bằng phút, \(-3.83\) phút và CI thường trực tiếp hữu ích hơn. Standardized effect size không thay thế ngưỡng quyết định và có thể khó hiểu đối với stakeholder.

## 14. Paired data: trường hợp khác với mẫu chính

Nếu 12 khách hàng được đo cả *trước* và *sau* thay đổi, các giá trị thuộc cùng khách hàng sẽ có quan hệ ghép cặp. Phân tích đúng có thể dựa vào hiệu số từng cặp:

\[
D_i=Y_{i,\mathrm{sau}}-Y_{i,\mathrm{trước}}
\]

\[
t_{\mathrm{paired}}=
\frac{\overline{D}}{s_D/\sqrt{n}}
\]

Paired t-test giả định các **pairwise differences** độc lập giữa các cặp và đủ phù hợp với mô hình suy luận; không yêu cầu \(Y_{\mathrm{trước}}\) và \(Y_{\mathrm{sau}}\) độc lập với nhau. Nếu các cặp có confounding theo thời gian, paired difference vẫn không tự chứng minh tác động nhân quả.

**Không được** lấy 12 dòng T01–T12 ghép với C01–C12 của bộ dữ liệu chính và chạy paired t-test. Thứ tự dòng trong bảng không tạo quan hệ ghép cặp.

### 14.1. Ví dụ ghép cặp độc lập

Một tình huống minh họa khác: 5 nhân viên được đo cùng một bài thao tác trước và sau huấn luyện, cặp khác biệt (sau−trước) tính bằng phút là:

\[
[-2,\,-1,\,-3,\,0,\,-2]
\]

Mean paired difference \(-8/5=-1.6\) phút. Phân tích cần kiểm tra việc mỗi giá trị trước/sau thuộc cùng một người, thời điểm đo, practice effects và độ tin cậy của differences. **Không cộng** 5 cặp này vào 24 ticket của ca chính.

## 15. Robustness: khi phân phối không như kỳ vọng

Kiểm tra robust được thiết kế để xem kết luận có quá phụ thuộc một vài lựa chọn hay không; **không phải cuộc thi chọn p-value nhỏ nhất**.

### 15.1. Dùng median và trimmed mean như mô tả phụ

Median C = 25,5 và median T = 21,5: chênh lệch median = −4 phút. Đây là kết quả mô tả phụ; nó cho thấy central tendency có hướng tương tự nhưng không biến CI/Welch về mean thành CI cho median.

Trimmed mean loại một tỷ lệ quan sát nhỏ nhất/lớn nhất theo quy tắc xác định trước để giảm ảnh hưởng outlier; kết quả ước lượng **trimmed mean difference**, không còn mean gốc. Nếu dùng Yuen test, phải giải thích estimand và tỷ lệ trim.

### 15.2. Permutation/randomization inference

Nếu việc gán C/T được randomize đúng, ta có thể hoán vị labels theo **randomization scheme** và tính phân phối thống kê dưới **sharp null**: assignment không làm thay đổi outcome của bất kỳ đơn vị nào. Randomization test giúp kiểm tra mức cực đoan của difference khi gán ngẫu nhiên, với những giả định riêng.

Không nên tuyên bố permutation test luôn khắc phục mọi vi phạm: nếu có dependence, interference, mẫu bị chọn sau assignment hoặc cơ chế hoán vị không khớp randomization, p-value có thể không hợp lệ.

### 15.3. Bootstrap confidence interval

Nonparametric bootstrap cho hai nhóm độc lập có thể resample **theo đơn vị quan sát độc lập trong từng nhóm** với replacement và tính lại difference of means. Nhưng với \(n=12\) mỗi nhóm, percentile bootstrap có thể thiếu ổn định, nhất là khi skew/outlier. Nếu dữ liệu cluster hoặc paired, resampling phải theo cluster/pair; không resample từng dòng độc lập.

### 15.4. Sensitivity khi missingness

Nếu treatment có nhiều ticket chưa liên hệ được, chỉ phân tích các ticket *đã có first contact* có thể làm treatment trông nhanh hơn một cách giả tạo. Cần:

- Xác định xử lý contact chưa xảy ra: time-to-event censoring, composite outcome hoặc một metric SLA nhị phân đã đăng ký.
- Đếm missing/censoring theo nhóm.
- Xem kết quả theo các giả định missingness khác nhau.
- Báo rõ population đã bị loại khỏi phân tích và rủi ro selection bias.

Không thay missing bằng 0 phút; đó là giá trị tốt nhất, có thể gây bias mạnh.

## 16. Lỗi phương pháp thường gặp khi so hai nhóm

| Sai lầm | Vì sao nguy hiểm | Biện pháp |
| --- | --- | --- |
| Thấy mean khác nhau và kết luận chắc chắn | Bỏ qua sampling uncertainty | CI và design review |
| Đổi hướng hiệu số giữa các bảng | Sai ý nghĩa dấu | Cố định T−C |
| Nhầm paired với independent vì bảng đứng cạnh | Sai SE/df | Kiểm tra paired IDs |
| Randomize ở cấp user nhưng phân tích session | Pseudoreplication | Aggregate/cluster đúng unit |
| Dùng pooled t khi variance và n khác nhau | Có thể sai type-I error | Welch |
| Chạy Shapiro rồi chọn test theo p | Data-dependent procedure | Pre-spec + diagnostics |
| Cho rằng Shapiro p>0,05 chứng minh normal | Không chứng minh giả định | QQ/shape/domain knowledge |
| Xóa outlier vì làm p lớn | Selection bias | Quality rule và sensitivity |
| Chỉ báo p-value | Thiếu effect magnitude | Difference và CI |
| Nói “p=0,03 nghĩa có 97% khả năng treatment tốt” | Sai diễn giải | Conditional-on-null interpretation |
| Nói “CI 95% nghĩa tham số có xác suất 95% trong khoảng” | Sai frequentist interpretation | Repeated sampling coverage |
| p>0,05 nên coi hai nhóm bằng nhau | Không chứng minh equivalence | Equivalence design |
| Dùng Mann–Whitney như median test mặc định | Khác estimand | Đọc giả thuyết test |
| Không kiểm tra missingness lệch nhóm | Bias | Missingness audit/sensitivity |
| Xem raw ticket count như sample size độc lập | Dính cụm | Cluster-aware inference |
| So after-only của nhóm tự chọn rồi kết luận nhân quả | Confounding | Design/adjustment |
| Dùng nhiều outcome rồi chọn outcome có p nhỏ nhất | Multiple testing | Pre-spec/adjustment |
| Đổi two-sided thành one-sided hậu nghiệm | Inflates false-positive risk | Khóa hướng trước |
| Đọc CI exclude 0 thành “chắc chắn vượt business threshold” | Hai threshold khác nhau | So CI với MPE |
| Không xem guardrails | Có thể cải thiện một metric nhưng hại metric khác | Decision framework |

## 17. Python: tái lập bảng thống kê và Welch test

Ví dụ sau dùng `pandas`, `numpy` và `scipy`. Tất cả giá trị được nhập lại **từ bảng 24 dòng trong mục 4**, không đọc dữ liệu ngoài và không dùng PII.

~~~python
import numpy as np
import pandas as pd
from scipy import stats

control = np.array(
    [18, 20, 21, 22, 24, 25, 26, 27, 28, 30, 31, 32],
    dtype=float,
)
treatment = np.array(
    [16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27],
    dtype=float,
)

df = pd.DataFrame({
    "request_id": [f"C{i:02d}" for i in range(1, 13)]
                + [f"T{i:02d}" for i in range(1, 13)],
    "variant": ["control"] * 12 + ["treatment"] * 12,
    "first_contact_minutes": np.r_[control, treatment],
})

assert len(df) == 24
assert df["request_id"].is_unique
assert set(df["variant"]) == {"control", "treatment"}
assert df["first_contact_minutes"].notna().all()
assert np.isfinite(df["first_contact_minutes"]).all()
assert (df["first_contact_minutes"] >= 0).all()

summary = (
    df.groupby("variant")["first_contact_minutes"]
    .agg(["count", "sum", "mean", "median", "std", "var", "min", "max"])
)
print(summary.round(4))

n_c, n_t = len(control), len(treatment)
mean_c, mean_t = control.mean(), treatment.mean()
var_c, var_t = control.var(ddof=1), treatment.var(ddof=1)

diff = mean_t - mean_c
se = np.sqrt(var_t / n_t + var_c / n_c)

a, b = var_t / n_t, var_c / n_c
df_welch = (a + b)**2 / (
    a**2 / (n_t - 1) + b**2 / (n_c - 1)
)
t_stat = diff / se

welch = stats.ttest_ind(
    treatment,
    control,
    equal_var=False,
    alternative="two-sided",
)
tcrit = stats.t.ppf(0.975, df_welch)
ci = (diff - tcrit * se, diff + tcrit * se)

print("Difference T-C:", round(diff, 4), "minutes")
print("SE:", round(se, 4))
print("Welch df:", round(df_welch, 4))
print("t:", round(t_stat, 4))
print("p(two-sided):", round(float(welch.pvalue), 5))
print("95% CI:", tuple(round(x, 4) for x in ci))

assert np.isclose(mean_c, 304 / 12)
assert np.isclose(mean_t, 258 / 12)
assert np.isclose(diff, -23 / 6)
assert np.isclose(var_c, 20.2424242424)
assert np.isclose(var_t, 13.0)
assert np.isclose(t_stat, welch.statistic)
~~~

Kết quả kỳ vọng (làm tròn):

| Giá trị | Kỳ vọng |
| --- | ---: |
| Mean C | 25,3333 |
| Mean T | 21,5000 |
| Difference T−C | −3,8333 |
| SE | 1,6644 |
| Welch df | 21,0031 |
| t | −2,3031 |
| p hai phía | 0,03159 |
| 95% CI | [−7,30; −0,37] |

Nếu `pvalue` gần 0,03159 và khoảng tin cậy khớp, đó là dấu hiệu code tái hiện được phép tính trong bài. Nhưng một chương trình chạy không lỗi **không chứng minh** thiết kế phân tích, nguồn dữ liệu hoặc estimand đúng.

### 17.1. Không chia số liệu theo vị trí dòng

Một sai sót thường thấy:

~~~python
# Chỉ có ý nghĩa nếu dữ liệu thực sự được sắp đúng,
# không nên áp dụng cho bảng sản xuất.
first_half = df.iloc[:12]
second_half = df.iloc[12:]
~~~

Thay vào đó lọc theo `variant` đã xác nhận, rồi kiểm tra count, uniqueness và allocation. Đừng giả định 12 dòng đầu luôn là control khi nguồn dữ liệu thay đổi thứ tự.

## 18. Python: đồ thị kiểm tra phân phối và ngoại lệ

Các đồ thị dùng để **chẩn đoán**, không dùng để tùy ý chọn kiểm định có kết quả “đẹp”.

~~~python
import matplotlib.pyplot as plt
from scipy import stats

plt.figure(figsize=(7, 4))
plt.hist(control, bins=np.arange(14, 36, 2), alpha=0.6, label="C")
plt.hist(treatment, bins=np.arange(14, 36, 2), alpha=0.6, label="T")
plt.xlabel("Time to first contact (minutes)")
plt.ylabel("Number of requests")
plt.legend()
plt.title("Synthetic first-contact time by group")
plt.show()

plt.figure(figsize=(6, 4))
plt.boxplot([control, treatment], tick_labels=["C", "T"])
plt.ylabel("Minutes")
plt.title("Distribution by assigned variant")
plt.show()

stats.probplot(control, dist="norm", plot=plt)
plt.title("Control QQ plot")
plt.show()

stats.probplot(treatment, dist="norm", plot=plt)
plt.title("Treatment QQ plot")
plt.show()
~~~

Tùy phiên bản Matplotlib, tham số `tick_labels` có thể được đặt tên `labels`. Cần cố định phiên bản dependencies và chú thích khi sử dụng. Trong dashboard/report, ưu tiên scatter/boxplot có thể thấy cả 24 điểm thay vì chỉ một đường trung bình.

### 18.1. Kiểm định chẩn đoán là thông tin bổ sung

~~~python
shapiro_c = stats.shapiro(control)
shapiro_t = stats.shapiro(treatment)
levene = stats.levene(control, treatment, center="median")

print("Shapiro C:", shapiro_c)
print("Shapiro T:", shapiro_t)
print("Levene:", levene)
~~~

Không diễn giải kết quả này như “chứng minh normality” hoặc “phải dùng pooled t nếu Levene p>0,05”. Phân tích chính vẫn là Welch theo plan. Ở mẫu nhỏ, hiểu cơ chế đo lường và tính độc lập có thể quan trọng hơn các pretests.

## 19. Python: bootstrap và permutation như phân tích độ nhạy

Hai kỹ thuật dưới đây minh họa cách kiểm tra độ phụ thuộc của kết quả. Chúng **không thay thế** kết quả chính và không tạo ra “phép thử tốt nhất” hậu nghiệm.

### 19.1. Bootstrap nhóm độc lập

~~~python
import numpy as np

rng = np.random.default_rng(20261215)
B = 20_000

boot_diff = np.empty(B, dtype=float)
for i in range(B):
    boot_t = rng.choice(treatment, size=len(treatment), replace=True)
    boot_c = rng.choice(control, size=len(control), replace=True)
    boot_diff[i] = boot_t.mean() - boot_c.mean()

boot_ci = np.quantile(boot_diff, [0.025, 0.975])
print("Bootstrap percentile CI:", boot_ci)
~~~

Khi \(n=12\), percentile CI có thể khác Welch CI và không chắc đạt nominal coverage. Nếu cần CI bootstrap chuyên sâu, phải cân nhắc phương pháp (percentile, BCa, studentized), tính chất dữ liệu và đơn vị resampling.

### 19.2. Permutation theo gán nhóm trong mẫu tổng hợp

~~~python
import numpy as np

rng = np.random.default_rng(20261215)
all_values = np.r_[control, treatment]
observed = treatment.mean() - control.mean()
B = 50_000
extreme = 0

for _ in range(B):
    idx = rng.permutation(len(all_values))
    pseudo_c = all_values[idx[:len(control)]]
    pseudo_t = all_values[idx[len(control):]]
    simulated = pseudo_t.mean() - pseudo_c.mean()
    if abs(simulated) >= abs(observed):
        extreme += 1

p_mc = (extreme + 1) / (B + 1)
print("Monte Carlo permutation p:", p_mc)
~~~

Phép hoán vị này minh họa trường hợp randomization hoàn toàn với 12/12 independent units và không có strata/cluster. Nếu assignment được block theo ca trực/vùng hoặc theo cụm, phải hoán vị **theo đúng cơ chế randomization**, không trộn nhãn toàn bộ. Monte Carlo p-value còn có sai số mô phỏng; không cần ép nó trùng Welch p-value.

## 20. R: kiểm định Welch và khoảng tin cậy

Base R có `t.test` với mặc định `var.equal = FALSE`, tức Welch t-test:

~~~r
control <- c(18,20,21,22,24,25,26,27,28,30,31,32)
treatment <- c(16,17,18,19,20,21,22,23,24,25,26,27)

stopifnot(length(control) == 12, length(treatment) == 12)
stopifnot(all(is.finite(c(control, treatment))))
stopifnot(all(c(control, treatment) >= 0))

summary_table <- data.frame(
  group = c("control", "treatment"),
  n = c(length(control), length(treatment)),
  mean = c(mean(control), mean(treatment)),
  median = c(median(control), median(treatment)),
  sd = c(sd(control), sd(treatment)),
  variance = c(var(control), var(treatment))
)
print(summary_table)

test <- t.test(
  x = treatment,
  y = control,
  alternative = "two.sided",
  conf.level = 0.95,
  var.equal = FALSE
)
print(test)

delta <- mean(treatment) - mean(control)
stopifnot(abs(delta - (-23 / 6)) < 1e-10)
stopifnot(abs(unname(test$estimate[1] - test$estimate[2])
              - delta) < 1e-10)
~~~

R đặt `x = treatment`, `y = control` để dấu trong output là **T−C** đúng như analysis plan. Nếu đảo x/y, dấu difference và CI sẽ đảo; p-value hai phía không đổi, nhưng diễn giải “treatment tốt hơn” có thể sai nếu quên thứ tự.

### 20.1. R: kiểm tra giả định bổ sung

~~~r
shapiro.test(control)
shapiro.test(treatment)
fligner.test(
  list(control, treatment)
)

boxplot(
  list(control = control, treatment = treatment),
  ylab = "First contact minutes",
  main = "Synthetic two-group data"
)
~~~

Shapiro hoặc Fligner không được dùng để lựa chọn bài kiểm định sau khi nhìn p-value. Chúng là diagnostics, không chứng minh tất cả giả định thiết kế.

## 21. SQL: chuẩn hóa và tổng hợp dữ liệu trước khi suy luận

Trong thực tế có thể dùng SQL ở warehouse để kiểm tra grain và chuẩn hóa dữ liệu trước khi đưa sang Python/R. Đây là ví dụ PostgreSQL với **dữ liệu tổng hợp giống mục 4**.

~~~sql
WITH requests(request_id, variant, first_contact_minutes) AS (
  VALUES
    ('C01', 'control', 18.0), ('C02', 'control', 20.0),
    ('C03', 'control', 21.0), ('C04', 'control', 22.0),
    ('C05', 'control', 24.0), ('C06', 'control', 25.0),
    ('C07', 'control', 26.0), ('C08', 'control', 27.0),
    ('C09', 'control', 28.0), ('C10', 'control', 30.0),
    ('C11', 'control', 31.0), ('C12', 'control', 32.0),
    ('T01', 'treatment', 16.0), ('T02', 'treatment', 17.0),
    ('T03', 'treatment', 18.0), ('T04', 'treatment', 19.0),
    ('T05', 'treatment', 20.0), ('T06', 'treatment', 21.0),
    ('T07', 'treatment', 22.0), ('T08', 'treatment', 23.0),
    ('T09', 'treatment', 24.0), ('T10', 'treatment', 25.0),
    ('T11', 'treatment', 26.0), ('T12', 'treatment', 27.0)
)
SELECT
  variant,
  COUNT(*) AS n,
  SUM(first_contact_minutes) AS sum_minutes,
  AVG(first_contact_minutes) AS mean_minutes,
  VAR_SAMP(first_contact_minutes) AS sample_variance,
  STDDEV_SAMP(first_contact_minutes) AS sample_sd,
  MIN(first_contact_minutes) AS min_minutes,
  MAX(first_contact_minutes) AS max_minutes,
  COUNT(DISTINCT request_id) AS unique_requests
FROM requests
GROUP BY variant
ORDER BY variant;
~~~

Kết quả kỳ vọng:

| Variant | n | Sum | Mean | Variance | SD | Unique requests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| control | 12 | 304 | 25,333 | 20,242 | 4,499 | 12 |
| treatment | 12 | 258 | 21,500 | 13,000 | 3,606 | 12 |

### 21.1. Không suy luận độ độc lập từ COUNT DISTINCT

`COUNT(DISTINCT request_id)=COUNT(*)` chỉ xác nhận không lặp ID trong bảng được truy vấn. Nó **không xác nhận** mỗi customer có một ticket, assignment độc lập, không có shared agent hoặc interference. Cần kiểm tra thêm metadata từ thiết kế; không lộ PII trong output phân tích.

### 21.2. SQL không tự giải quyết censoring

Trong source thật, nếu một ticket chưa có first-contact event, `MIN(contact_at)` có thể NULL. Không được âm thầm loại ticket rồi phân tích complete cases mà không đánh giá missingness theo nhóm. Nếu mục tiêu là “thời gian đến event”, có thể phải dùng survival analysis hoặc metric SLA với cửa sổ đầy đủ; giữ đúng denominator và estimand.

## 22. Dự án phụ độc lập: kiểm định tỷ lệ chuyển đổi nhị phân

Không phải mọi kết quả của hai nhóm đều là số phút liên tục. Ví dụ minh họa **hoàn toàn độc lập** với 24 ticket ở mục 4:

| Nhóm | Eligible users | Converted users | Conversion rate |
| --- | ---: | ---: | ---: |
| Control | 400 | 32 | 8% |
| Treatment | 400 | 44 | 11% |

Estimand là **risk difference** hay chênh lệch tỷ lệ chuyển đổi:

\[
\Delta_p=p_T-p_C=0.11-0.08=0.03
\]

Nên diễn giải:

- **+3 điểm phần trăm** (*percentage points, pp*).
- **+37,5% tương đối** so với control: \((11\%-8\%)/8\%=37.5\%\).
- **12 converted users nhiều hơn** trong hai nhóm có cùng 400 eligible users.

Ba con số khác đơn vị; không gọi +3 pp là “tăng 3%”.

### 22.1. Khoảng tin cậy gần đúng cho risk difference

Với hai mẫu Bernoulli độc lập, sai số chuẩn plug-in:

\[
SE(\widehat{\Delta}_p)
=\sqrt{\frac{\widehat{p}_T(1-\widehat{p}_T)}{n_T}
+\frac{\widehat{p}_C(1-\widehat{p}_C)}{n_C}}
\]

Trong ví dụ:

\[
SE=\sqrt{\frac{0.11(0.89)}{400}
+\frac{0.08(0.92)}{400}}
\approx0.02071
\]

Wald 95% interval minh họa:

\[
0.03\pm1.96(0.02071)
\approx[-0.0106,\;0.0706]
\]

hay **[−1,06 pp; +7,06 pp]**. Khoảng chứa 0: chưa có bằng chứng đủ mạnh về khác biệt tỷ lệ theo CI gần đúng này, **không phải chứng minh hai nhóm tương đương**.

Wald CI có thể có coverage kém với tỷ lệ gần 0/1, mẫu nhỏ hoặc phân bổ không đều. Trong sản phẩm thực tế nên cân nhắc score/Newcombe interval, kiểm định cho tỷ lệ hoặc mô hình đã định trước thay vì mặc định dùng Wald.

### 22.2. Python cho ví dụ nhị phân

~~~python
import math

n_c, x_c = 400, 32
n_t, x_t = 400, 44
p_c, p_t = x_c / n_c, x_t / n_t

diff = p_t - p_c
se_wald = math.sqrt(
    p_t * (1 - p_t) / n_t
    + p_c * (1 - p_c) / n_c
)
ci = (diff - 1.96 * se_wald, diff + 1.96 * se_wald)

print("Control:", p_c * 100, "%")
print("Treatment:", p_t * 100, "%")
print("Difference pp:", diff * 100)
print("Relative change %:", (p_t / p_c - 1) * 100)
print("Approx Wald CI pp:", [x * 100 for x in ci])
~~~

Đây là một ví dụ **riêng về conversion**, không trộn số user 400/400 với thời gian liên hệ 12/12. Outcome, đơn vị, estimand và giả định phân phối khác nhau.

## 23. Nếu hai nhóm không phải do randomization

Giả sử quy trình T chỉ được dùng ở các chi nhánh ít khách, còn C ở chi nhánh nhiều khách. Chênh lệch thời gian liên hệ có thể do queue size, staffing, khu vực hoặc thời điểm chứ không hoàn toàn do quy trình.

Một báo cáo quan sát cần thêm:

- Data-generating process và lý do mỗi đơn vị vào C/T.
- Potential confounders được xác định **trước khi** phân tích.
- Comparability và overlap của các biến nền.
- Time trends, seasonality, outages và staffing differences.
- Sensitivity analysis cho confounding chưa quan sát.

Các công cụ có thể cân nhắc: regression adjustment với covariates pre-treatment, stratification, matching, propensity-based weighting, difference-in-differences khi đáp ứng giả định, hoặc thiết kế thử nghiệm tốt hơn. Không có công cụ nào tự loại bỏ confounding nếu chọn biến/thiết kế sai.

### 23.1. Không conditioning lên post-treatment variables

Nếu quy trình T tác động đến staffing allocation hoặc số lần contact attempts, điều chỉnh những biến đó như confounder có thể làm sai estimand (post-treatment bias). Hãy dùng sơ đồ nhân quả hoặc knowledge nghiệp vụ để phân biệt:

- Biến có trước assignment.
- Mediator do treatment ảnh hưởng.
- Collider hoặc biến selection.
- Outcome/guardrail.

Không đưa mọi cột sẵn có vào regression rồi gọi đó là causal adjustment.

## 24. Kiểm tra SRM, contamination và attrition

### 24.1. Sample ratio mismatch (SRM)

Nếu thiết kế định chia 50/50 nhưng quan sát 900/1.100 hoặc 600/1.400 sau lọc eligibility, cần điều tra. SRM có thể do bug assignment, tracking, filter lệch nhóm, missingness hoặc thay đổi traffic. Một chi-square goodness-of-fit check có thể hỗ trợ đánh giá, nhưng điều tra cơ chế vẫn quan trọng.

Trong case chính có 12/12, **không đủ để chứng minh** randomization chính xác; với n nhỏ, SRM test có low power, và một tỷ lệ 50/50 có thể tình cờ xuất hiện dù có vấn đề assignment.

### 24.2. Contamination

Contamination xảy ra khi control cũng nhận được một phần quy trình mới, hoặc một user chuyển qua hai variants. Kiểm tra stable assignment IDs, exposure logs, crossovers và shared operational queues. Phân tích ITT giữ nhóm theo **assignment ban đầu**; as-treated/per-protocol có thể bị selection bias nếu dùng thay thế mà không có thiết kế riêng.

### 24.3. Attrition

Mất outcome theo nhóm khác nhau có thể làm mean sai. Không tự lọc tất cả các rows thiếu rồi giả định missing completely at random. Xác định:

- Số được randomized ở mỗi nhóm.
- Số eligible theo rule định nghĩa trước.
- Số có outcome đầy đủ.
- Lý do missing và khác biệt theo nhóm.
- Chiến lược phù hợp: follow-up thêm, survival/time-to-event, imputation có giả định hoặc bounds.

Tất cả phải được ghi trong sample-flow table để người đọc biết numerator và denominator cuối cùng.

## 25. Nhiều metric, nhiều subgroup và nguy cơ chọn kết quả đẹp

Trong dự án thực tế, nhóm có thể quan tâm đồng thời:

- Primary: mean first-contact minutes.
- Guardrail 1: contact success rate.
- Guardrail 2: complaint rate.
- Guardrail 3: operating cost.
- Exploratory: hiệu ứng theo khu vực/khung giờ.

Nếu thử 20 metrics và 10 subgroups rồi chọn một p-value nhỏ nhất, false-positive risk tăng. Cần đăng ký trước primary outcome và số phép kiểm định xác nhận; với nhiều hypotheses có thể dùng family-wise error control hoặc false discovery rate tùy mục tiêu.

Subgroup effects đặc biệt dễ nhiễu trong mẫu nhỏ. “Treatment có hiệu quả ở nhóm A nhưng không ở nhóm B” **không tự chứng minh** hiệu ứng giữa hai nhóm khác nhau; cần kiểm định **interaction/difference of effects** và có power phù hợp.

### 25.1. Đừng dùng guardrail như một p-hacking lối thoát

Một quy trình có thể nhanh hơn nhưng làm giảm tỷ lệ liên hệ thành công. Quyết định nên xét:

1. Primary outcome có hiệu ứng đủ đáng quan tâm không?
2. Guardrail có tín hiệu hại đáng kể hay rủi ro chưa đo đủ không?
3. Có vấn đề fairness/giảm chất lượng ở nhóm người dùng quan trọng không?
4. Chi phí vận hành, training và rủi ro rollout là bao nhiêu?
5. Có cần pilot mở rộng/replication trước khi triển khai toàn hệ thống không?

## 26. Tính cỡ mẫu và power trước khi chạy thử nghiệm

Một p-value nhỏ trong sample 24 không có nghĩa 12 ticket mỗi nhóm là kế hoạch đủ mạnh cho lần thử nghiệm sau.

Với outcome liên tục, thiết kế gần cân bằng, SD chung ước lượng \(\sigma\), mức hiệu ứng muốn phát hiện \(\delta\), công thức kế hoạch **gần đúng** cho n mỗi nhóm:

\[
n_{\mathrm{per\,arm}}\approx
\frac{2(z_{1-\alpha/2}+z_{1-\beta})^2\sigma^2}
{\delta^2}
\]

Ví dụ planning:

- Hai phía \(\alpha=0.05\), power 80% (\(1-\beta=0.8\)).
- \(z_{0.975}\approx1.96\), \(z_{0.8}\approx0.84\).
- Giả định SD \(\sigma=4.5\) phút.
- Mức giảm quan tâm \(\delta=3\) phút.

\[
n\approx
\frac{2(1.96+0.84)^2(4.5)^2}{3^2}
\approx35.28
\]

Làm tròn lên **khoảng 36 đơn vị độc lập mỗi nhóm** trong ví dụ lý tưởng.

Đây không phải cỡ mẫu cuối cùng: cần tính thêm attrition, multiple testing, clustering, non-normality, biến thiên SD theo population, allocation ratio và phương pháp inference. Nếu thử nghiệm randomize theo cụm, effective sample size nhỏ hơn tổng ticket trong cụm và cần design effect/ICC.

### 26.1. Power khác với độ chắc chắn hậu nghiệm

Power là tính chất thiết kế khi một hiệu ứng cụ thể tồn tại, không phải xác suất hiệu ứng thật trong mẫu hiện tại. Không dùng “observed power” dựa trên p-value đã thấy như bằng chứng độc lập.

### 26.2. Vì sao kế hoạch phân tích phải gắn với business threshold?

Nếu doanh nghiệp chỉ triển khai khi giảm được ít nhất 3 phút, sample size nên được lập cho câu hỏi có ý nghĩa đó, không chỉ cho việc phát hiện bất kỳ khác biệt rất nhỏ nào. Có thể cần thiết kế kiểm định superiority over a threshold, decision-theoretic framing hoặc precision-based sample planning.

## 27. Từ phân tích sang khuyến nghị

Từ case chính, một decision memo nên tách:

| Câu hỏi | Câu trả lời dựa trên ví dụ |
| --- | --- |
| Treatment có nhanh hơn trong mẫu? | Có, mean thấp hơn 3,83 phút |
| Có bằng chứng khác biệt so với 0? | Welch p hai phía ≈0,0316; CI không chứa 0 theo giả định |
| Có chắc đạt ngưỡng 3 phút? | Chưa; CI chứa mức giảm nhỏ hơn 3 phút |
| Mẫu đủ lớn để rollout? | Chưa thể kết luận từ 12 ticket/nhóm |
| Causal claim có hợp lý? | Chỉ khi randomization/instrumentation/independence đúng như giả định |
| Quyết định phù hợp? | Đề xuất pilot/mở rộng đánh giá, không tuyên bố hiệu quả chắc chắn |

### 27.1. Tác động số phút chờ không phải số giờ nhân viên tiết kiệm

Nếu giả định hiệu ứng \(-3.833\) phút áp dụng cho 10.000 ticket/tháng, ước tính điểm là:

\[
10{,}000\times3.833\approx38{,}330
\]

**phút chờ khách hàng được rút ngắn**, tương đương khoảng 639 giờ chờ cộng gộp trên 10.000 ticket. **Không phải 639 giờ công lao động được tiết kiệm.** Thời gian chờ từ tạo yêu cầu tới liên hệ đầu tiên có thể giảm mà tổng thời gian nhân viên làm việc không đổi hoặc tăng. Cần đo chi phí lao động bằng một metric phù hợp riêng.

### 27.2. Đề xuất bước tiếp theo

1. Audit assignment, identity grain và event logging.
2. Kiểm tra đầy đủ outcome window, censoring và missingness.
3. Chạy lại phân tích chính và diagnostics từ snapshot bất biến.
4. Định nghĩa rõ business threshold và guardrails.
5. Lập kế hoạch thí nghiệm đủ power/precision.
6. Nếu pilot an toàn, mở rộng kiểm soát theo từng giai đoạn.
7. Báo cáo định kỳ kết quả với CI, không chỉ chênh lệch mean.

## 28. Cấu trúc báo cáo dự án

Một bản báo cáo ngắn có thể theo thứ tự:

1. **Decision question:** quy trình T có giảm mean time-to-contact không?
2. **Population & design:** eligible requests, randomization unit, dates.
3. **Primary estimand:** \(\mu_T-\mu_C\), phút, thấp hơn tốt hơn.
4. **Data quality:** n, missingness, duplicates, valid ranges.
5. **Descriptives:** mean/SD/median/distribution theo nhóm.
6. **Assumption review:** independence, randomization, outliers, variance, missingness.
7. **Primary inference:** Welch result, CI, p hai phía.
8. **Sensitivity:** permutation/bootstrap/robust khác biệt estimand ghi rõ.
9. **Business interpretation:** ngưỡng 3 phút, guards, chi phí.
10. **Limitations & decision:** điều gì chưa biết, kế hoạch kiểm chứng.

### 28.1. Một câu báo cáo tốt

> Trong bộ dữ liệu tổng hợp 24 yêu cầu độc lập, thời gian liên hệ đầu tiên trung bình của treatment là 21,50 phút, thấp hơn control 25,33 phút (T−C = −3,83 phút; Welch 95% CI [−7,30; −0,37], p hai phía ≈0,0316). Kết quả tương thích với mức cải thiện mean trong điều kiện giả định về randomization/đo lường. Tuy nhiên, khoảng tin cậy chưa loại trừ mức cải thiện nhỏ hơn ngưỡng thực tiễn 3 phút; cần kiểm tra guardrails và xác minh bằng thử nghiệm lớn hơn trước khi rollout.

### 28.2. Một câu cần tránh

> Quy trình mới chắc chắn giúp tất cả khách hàng nhanh hơn 3,83 phút vì p-value bằng 0,0316.

Câu này sai vì hiệu ứng mean không đồng nghĩa mọi cá nhân đều cải thiện như nhau, p-value không cho biết xác suất giả thuyết đúng và điểm ước lượng không chắc chắn bằng hiệu ứng population.

## 29. Tái lập, bảo mật và bàn giao

Một dự án thực hành hoàn chỉnh nên có:

- Data dictionary và source snapshot/as-of.
- Query/filter/eligibility definition.
- Assignment/experiment configuration.
- Code/dependency versions và random seed cho phần mô phỏng.
- Analysis plan với estimand và primary/secondary outcomes.
- Diagnostic outputs và kiểm tra assumptions.
- Kết quả của script cho n, mean, SD, CI, p.
- Difference giữa primary và exploratory analyses.
- Lịch sử thay đổi, người review và decision owner.
- Privacy controls: chỉ dùng IDs giả hoặc pseudonymous, không export PII không cần.

Nếu analyst chỉnh sửa code để đổi từ Welch sang Mann–Whitney sau khi biết p-value, phải ghi lại và giải thích phân tích đó là exploratory. **Không** âm thầm thay phương pháp đã cam kết rồi xóa kết quả ban đầu.

## 30. Bài tập thực hành

**Quy ước:** Bài 1–12 và 21–25 tham chiếu bộ dữ liệu tổng hợp **24 ticket độc lập** tại mục 4 khi đề không nói khác. Các bài về dữ liệu ghép cặp, tỷ lệ nhị phân, SRM và clustering là **tình huống độc lập**; không cộng dữ liệu giữa các ca. Làm từng bài trước, sau đó mở phần lời giải.

### Bài 1 — Kiểm tra số lượng và đơn vị

Bộ dữ liệu chính có bao nhiêu ticket mỗi nhóm? Dấu âm của \(T-C\) mang ý nghĩa gì? Đơn vị hiệu ứng là gì?

### Bài 2 — Tính mean

Tính mean theo nhóm từ tổng số phút 304 và 258, mỗi nhóm 12 ticket. Tính \(T-C\).

### Bài 3 — Tính median

Dựa trên 12 giá trị mỗi nhóm đã sắp xếp trong bảng, tính median C, median T và difference of medians.

### Bài 4 — Tính sample variance

Cho tổng bình phương sai lệch quanh mean của C là \(222.6667\), của T là \(143\). Tính sample variances và sample SDs.

### Bài 5 — Sai số chuẩn Welch

Dùng \(s_C^2=20.242424\), \(s_T^2=13\) và \(n_C=n_T=12\). Tính SE của difference in means.

### Bài 6 — Degrees of freedom

Tính Welch–Satterthwaite df từ các giá trị bài 5. Vì sao df không nhất thiết là số nguyên?

### Bài 7 — T-statistic và p-value

Tính t-statistic cho \(H_0:\Delta=0\). Nếu kiểm định hai phía cho p≈0,0316, kết luận gì ở \(\alpha=0.05\)? Kết luận nào **không** được phép rút ra?

### Bài 8 — 95% confidence interval

Cho \(t_{0.975,21}\approx2.080\). Tính 95% CI của \(T-C\), dùng estimate và SE ở bài trước.

### Bài 9 — Ngưỡng quyết định

Business threshold là giảm **ít nhất 3 phút**. Point estimate và CI ở bài 8 có đủ để khẳng định đạt ngưỡng không? Vì sao?

### Bài 10 — So sánh với mốc −3

Tính \(t=(\widehat{\Delta}+3)/SE\). Chỉ số này trả lời câu hỏi khác gì so với kiểm định \(H_0:\Delta=0\)?

### Bài 11 — Relative change

Tính tỷ lệ thay đổi tương đối của **sample mean** T so với mean C. Vì sao không thể dùng kết quả này thay cho CI theo phút?

### Bài 12 — Hai nhóm độc lập hay paired?

Vì sao C01 và T01 không được coi là cặp để chạy paired t-test? Cần metadata nào để xác nhận dữ liệu paired?

### Bài 13 — Tình huống độc lập: unequal variance và n

Một dự án khác có \(n_C=10\), \(s_C=5\), \(n_T=20\), \(s_T=9\). Tính Welch SE. Vì sao pooled t mặc định dễ đáng lo trong trường hợp này?

### Bài 14 — Tình huống độc lập: paired trước–sau

Năm cặp khác biệt sau−trước là \([-2,-1,-3,0,-2]\) phút. Tính mean paired difference. Bài toán này khác ca chính ở điểm nào?

### Bài 15 — Ngoại lệ

Trong một dataset khác xuất hiện ticket 180 phút khi phần lớn chỉ 15–35 phút. Nêu bốn bước xử lý trước khi kết luận loại bỏ.

### Bài 16 — Missing outcome

Một nhóm có hai ticket chưa liên hệ được sau khi cửa sổ đo kết thúc. Tại sao chỉ tính mean trên ticket đã được liên hệ có thể gây bias?

### Bài 17 — Tình huống độc lập: chuyển đổi nhị phân

Control 32/400 và treatment 44/400. Tính hai rates, risk difference theo pp, relative change và chênh lệch converted users.

### Bài 18 — Confidence interval cho tỷ lệ

Dùng cùng dữ kiện bài 17 và Wald SE \(0.02071\). Tính khoảng gần đúng 95% cho risk difference và diễn giải nếu chứa 0.

### Bài 19 — Tình huống độc lập: SRM

Thiết kế 50/50, nhưng assignment logs ghi 900 control và 1.100 treatment trên 2.000 users. Tính thống kê chi-square goodness-of-fit so với kỳ vọng 1.000/1.000. Nêu bước tiếp theo.

### Bài 20 — Tình huống độc lập: clustering

24 ticket thực tế thuộc bốn nhân viên, mỗi nhân viên xử lý sáu ticket. Vì sao không tự coi cả 24 ticket là 24 units độc lập khi đánh giá một can thiệp do nhân viên thực hiện?

### Bài 21 — Permutation test

Nếu assignment theo block ca trực, tại sao không thể hoán vị treatment/control labels tự do giữa mọi ticket? Điều kiện nào cần bảo toàn?

### Bài 22 — Multiple testing

Một nhóm thử 15 metrics và 8 subgroups rồi chọn một p-value nhỏ nhất để công bố. Rủi ro và phương án phân tích đúng hơn là gì?

### Bài 23 — Power planning

Với công thức mục 26, \(\sigma=4.5\), \(\delta=3\), \(z_{0.975}=1.96\), \(z_{0.8}=0.84\). Tính cỡ mẫu gần đúng mỗi arm; nêu ba lý do cần tăng/điều chỉnh.

### Bài 24 — Kiểm tra tính tái lập

Liệt kê ít nhất tám trường/evidence cần lưu để người khác chạy lại đúng phân tích chính và hiểu toàn bộ assumptions.

### Bài 25 — Decision memo

Viết **6–9 câu** gửi operational owner về case chính: n và mean hai nhóm, effect, CI, p-value, ngưỡng 3 phút, ít nhất hai hạn chế và hành động đề xuất. Không dùng cụm “chắc chắn” cho hiệu ứng population.

## 31. Lời giải và hướng tự đối chiếu

<details>
<summary>Mở đáp án đầy đủ 25 bài tập</summary>

**Bài 1:** C có 12 ticket, T có 12 ticket; tổng 24. \(T-C<0\) nghĩa treatment có thời gian liên hệ đầu tiên trung bình **thấp hơn** (nhanh hơn). Đơn vị hiệu ứng là **phút**, không phải phần trăm hay số ticket.

**Bài 2:** Mean C \(304/12=25.3333\) phút; mean T \(258/12=21.5\) phút. Difference \(21.5-25.3333=\boxed{-3.8333}\) phút. Không đảo dấu thành \(C-T\) nếu chưa đổi nhãn/diễn giải toàn bộ.

**Bài 3:** Median C = \((25+26)/2=25.5\) phút; median T = \((21+22)/2=21.5\) phút; difference of medians = \(-4\) phút. Đây không phải Welch difference of means, nên không dùng CI của mean để kết luận median.

**Bài 4:** Sample variance C \(222.6667/(12-1)\approx20.2424\) phút², sample SD \(\sqrt{20.2424}\approx4.4992\) phút. T: variance \(143/11=13\) phút², SD \(\sqrt{13}\approx3.6056\) phút. Mẫu số variance là \(n-1\), không phải 12.

**Bài 5:** \(SE=\sqrt{20.242424/12+13/12}=\sqrt{2.770202}\approx\boxed{1.6644}\) phút.

**Bài 6:** Đặt \(a=13/12\approx1.08333\), \(b=20.242424/12\approx1.68687\). \(\nu=(a+b)^2/[a^2/11+b^2/11]\approx\boxed{21.003}\). Welch df là xấp xỉ Satterthwaite dựa trên ước lượng phương sai nên không buộc nguyên.

**Bài 7:** \(t=-3.8333/1.6644\approx-2.303\). Với p hai phía ≈0,0316 và \(\alpha=0.05\), bác bỏ \(H_0:\Delta=0\) dưới mô hình đã định; có bằng chứng thống kê cho một difference of means. Không được kết luận xác suất treatment tốt bằng \(1-p\), mọi ticket đều nhanh hơn, hoặc hiệu ứng chắc chắn đạt ngưỡng 3 phút.

**Bài 8:** \(CI=-3.8333\pm2.080(1.6644)\approx\boxed{[-7.30,-0.37]}\) phút. Khoảng không chứa 0; cả hai đầu âm.

**Bài 9:** Point estimate −3.83 phút tương thích với mục tiêu giảm ≥3 phút, nhưng CI còn chứa \(-0.37\), \(-1\) và \(-2\) phút — các mức cải thiện nhỏ hơn 3 phút. Vì vậy **chưa đủ căn cứ** xác nhận đạt business threshold với độ tin cậy tương ứng. Cần precision cao hơn hoặc quyết định theo rủi ro/guardrails.

**Bài 10:** \(t_{-3}=(-3.8333+3)/1.6644\approx-0.501\). Nó hỏi về ngưỡng hiệu ứng \(-3\) phút, không phải 0; kết quả không đủ cực đoan để cho bằng chứng mạnh rằng \(\Delta<-3\).

**Bài 11:** Relative change \((21.5-25.3333)/25.3333\times100\%\approx-15.13\%\). Đây là điểm ước lượng tương đối; mẫu số control mean cũng được ước lượng có bất định. CI theo phút cho difference of means không phải CI cho tỷ số/relative effect.

**Bài 12:** C01 và T01 chỉ đứng cùng hàng do bố cục bảng; không có cùng identity, matching key hay thông tin trước–sau. Để paired, cần cùng người/ticket hoặc matched-set ID được thiết kế rõ, phép đo cả hai điều kiện hoặc cặp phù hợp và quy tắc xử lý cặp thiếu. Ca chính là two independent samples.

**Bài 13:** \(SE=\sqrt{5^2/10+9^2/20}=\sqrt{2.5+4.05}=\sqrt{6.55}\approx2.559\). Cỡ mẫu mất cân bằng và SD 5 so với 9; pooled t giả định common variance có thể cho SE không phù hợp. Welch không yêu cầu equal population variances.

**Bài 14:** \((-2-1-3+0-2)/5=-8/5=\boxed{-1.6}\) phút. Đây là năm differences trên cùng năm người/cặp; đơn vị phân tích là cặp và test mean of within-pair differences. Không dùng như hai mẫu độc lập.

**Bài 15:** (1) Xác minh timestamp, timezone, unit, pipeline logs. (2) Kiểm tra ticket có bị đo sai/censoring không. (3) Nếu hợp lệ, giữ trong primary analysis theo rule, không xóa vì p. (4) Làm sensitivity pre-specified (trimmed mean/robust model), trình bày ảnh hưởng lên estimate và CI.

**Bài 16:** Những ticket chưa được liên hệ có thời gian chờ ít nhất lớn hơn cửa sổ quan sát; loại chúng có thể giữ lại các ticket nhanh nhất và đánh giá thời gian mean quá thấp. Nếu tình trạng này khác nhau giữa C/T, bias của difference có thể nghiêm trọng. Cần xem censoring, time-to-event analysis hoặc metric SLA với cửa sổ đầy đủ, không gán missing=0.

**Bài 17:** Control \(32/400=8\%\), treatment \(44/400=11\%\). Difference \(11-8=+3\) pp; relative change \(3/8\times100\%=+37.5\%\); count difference \(44-32=+12\) converted users. Chỉ vì count hơn 12 chưa đủ kết luận difference ở population.

**Bài 18:** \(0.03\pm1.96(0.02071)\approx[-0.0106,0.0706]\), tức **[−1,06 pp; +7,06 pp]**. Chứa 0 nên chưa đủ bằng chứng khác biệt theo Wald 95% CI; không chứng minh hai nhóm tương đương. Đây là khoảng Wald gần đúng, có giới hạn coverage.

**Bài 19:** Kỳ vọng hai nhóm bằng 1.000. Chi-square \((900-1000)^2/1000+(1100-1000)^2/1000=\boxed{20}\), df=1; dưới mô hình random 50/50 thông thường, chênh lệch lớn này rất hiếm. Cần audit allocation, filtering, instrumentation, exposure, missingness và thời gian trước khi diễn giải treatment effect; không tự sửa sample bằng cách bỏ bớt treatment rows.

**Bài 20:** Các ticket chung nhân viên có thể phụ thuộc do kỹ năng, tải queue, shift hoặc treatment assignment ở cấp nhân viên. Effective sample size có thể gần số clusters hơn số tickets, tùy thiết kế và ICC. Cần xem randomization unit, cluster ID và dùng cluster-aware inference; với chỉ 4 clusters, phương pháp thông thường có thể rất kém tin cậy, nên cân nhắc thiết kế thêm clusters.

**Bài 21:** Nếu assignment bị block theo ca trực, hoán vị labels giữa mọi ticket phá cơ chế randomization và phân phối null. Cần giữ nguyên tỷ lệ/điều kiện phân bổ **trong từng block**, và bảo toàn cluster/paired constraints khi chúng tồn tại.

**Bài 22:** Nguy cơ chọn giả dương do nhiều phép kiểm định và publication bias. Nên xác định primary outcome và subgroups trước, phân tách exploratory, dùng điều chỉnh multiple testing phù hợp (FWER/FDR tùy mục tiêu), và kiểm định interaction khi so sánh subgroup effects. Không chỉ báo p nhỏ nhất mà giấu các kết quả khác.

**Bài 23:** \(n\approx2(1.96+0.84)^2(4.5)^2/3^2\approx35.28\); làm tròn lên **36 units/arm** trong giả định lý tưởng. Cần điều chỉnh vì attrition, clustering/ICC, outcome skew, variance uncertainty, multiple testing, unequal allocation hoặc guardrails. Không xem n36 là công thức áp dụng trực tiếp cho production.

**Bài 24:** Có thể lưu: analysis plan, primary estimand, unit/eligibility rule, data dictionary, experiment assignment version, source snapshot/as-of, extraction SQL, code commit, dependency lock, random seed, timezone/window, missingness handling, diagnostic plots, CI/test configuration, raw-to-analysis lineage, data quality results, reviewer/decision owner và output manifest. Ít nhất tám thành phần, nhưng cần đủ để replay input và logic.

**Bài 25:** Ví dụ 8 câu: “Trong bộ dữ liệu tổng hợp, mỗi nhóm gồm 12 ticket độc lập được giả định randomized đúng quy trình. Thời gian liên hệ đầu tiên trung bình của control là 25,33 phút và treatment là 21,50 phút. Difference treatment−control là −3,83 phút, với Welch 95% CI [−7,30; −0,37] phút và p hai phía khoảng 0,0316. Điều này cung cấp bằng chứng khác biệt mean so với 0 trong điều kiện các giả định kiểm định phù hợp. Dù điểm ước lượng vượt mục tiêu giảm 3 phút, khoảng tin cậy vẫn bao gồm mức cải thiện nhỏ hơn 3 phút nên chưa thể khẳng định mục tiêu đã đạt chắc chắn. Mẫu chỉ 12 ticket mỗi nhóm và thiết kế ngẫu nhiên hóa mới được giả định, chưa kiểm chứng qua logs thật. Chúng tôi đề nghị audit assignment/measurement, đo guardrails và lập kế hoạch pilot có đủ power trước khi rollout. Mọi cập nhật sẽ báo cáo effect size, CI, sample flow và rủi ro vận hành cùng với p-value.”

</details>

## 32. Checklist trước khi nộp dự án phân tích hai nhóm

- [ ] Câu hỏi kinh doanh nói rõ quyết định cần hỗ trợ.
- [ ] Primary metric được mô tả bằng data dictionary.
- [ ] Estimand và chiều của hiệu số (T−C) được cố định.
- [ ] Mức cải thiện có ý nghĩa thực tiễn được xác định trước.
- [ ] Population và eligibility được định nghĩa trước khi xem outcome.
- [ ] Đơn vị phân tích khớp đơn vị randomization.
- [ ] Nếu paired/matched, đã có pair ID và design phù hợp.
- [ ] Nếu clustered, đã xác định cluster ID và inference phù hợp.
- [ ] Đã xác minh assignment log và sample ratio.
- [ ] Đã kiểm tra treatment contamination và crossovers.
- [ ] Không dùng post-treatment variables làm confounder tùy tiện.
- [ ] Tử số, mẫu số và outcome window nhất quán.
- [ ] Data snapshot/as-of và thời gian chạy được ghi lại.
- [ ] Có kiểm tra schema, duplicate IDs và missing values.
- [ ] Có kiểm tra giá trị âm/vô cực và unit conversion.
- [ ] Đã phân biệt dữ liệu thiếu với outcome hợp lệ bằng 0.
- [ ] Có đánh giá censoring/attrition theo variant.
- [ ] Không loại outliers chỉ vì chúng làm thay đổi p-value.
- [ ] Mỗi nhóm có n, mean, median, SD, min/max.
- [ ] Đồ thị cho thấy phân phối và từng quan sát khi mẫu nhỏ.
- [ ] Giả định độc lập được kiểm tra từ thiết kế, không chỉ từ thống kê.
- [ ] Phân phối/đuôi/outliers được chẩn đoán và thảo luận.
- [ ] Equal variance không bị giả định máy móc.
- [ ] Phương pháp suy luận khớp estimand.
- [ ] Welch t dùng cho mean hai nhóm độc lập khi phù hợp.
- [ ] Không dùng paired t chỉ vì hai cột đứng cạnh nhau.
- [ ] Không gọi Mann–Whitney là median test trong mọi bối cảnh.
- [ ] SE và df được tính đúng cho phương pháp.
- [ ] Chênh lệch được báo theo đơn vị kinh doanh.
- [ ] Confidence interval được báo với chiều dấu rõ ràng.
- [ ] P-value được diễn giải conditional-on-null.
- [ ] Không diễn giải p-value như xác suất hypothesis đúng.
- [ ] Không nhầm “p>0,05” với equivalence.
- [ ] So CI với business threshold, không chỉ với 0.
- [ ] Relative effect được tách khỏi absolute difference.
- [ ] Có size/scale để ước lượng tác động kinh doanh đúng đơn vị.
- [ ] Guardrail metrics và unintended harms được nêu.
- [ ] Primary vs exploratory analyses được ghi rõ.
- [ ] Multiple testing được quản lý nếu có nhiều hypotheses.
- [ ] Sensitivity methods và giả định đi kèm được ghi rõ.
- [ ] Bootstrap/permutation giữ đúng randomization/cluster unit.
- [ ] Có power/precision planning trước replication.
- [ ] Dữ liệu/hệ thống có quyền truy cập phù hợp, không lộ PII.
- [ ] SQL/Python/R code tái lập đúng từ source snapshot.
- [ ] Các phép tính mẫu đã được đối soát với số đếm/tổng.
- [ ] Reviewer/decision owner và hành động tiếp theo đã xác định.
- [ ] Báo cáo nêu rõ limitations và không hứa hẹn chắc chắn.

## 33. Kết luận: một kiểm định tốt bắt đầu từ thiết kế tốt

Một dự án hai nhóm có thể tóm tắt bằng chuỗi:

~~~mermaid
flowchart TD
  A[Câu hỏi và quyết định] --> B[Estimand, unit, metric]
  B --> C[Thiết kế và phân nhóm]
  C --> D[Data quality và assignment audit]
  D --> E{Giả định phù hợp?}
  E -- Có --> F[Ước lượng và CI / kiểm định]
  E -- Không --> G[Điều chỉnh design hoặc method]
  G --> D
  F --> H[Robustness và guardrails]
  H --> I[Decision memo và bước tiếp theo]
~~~

### 33.1. Ghi nhớ về ca dữ liệu tổng hợp

| Thành phần | Kết luận |
| --- | --- |
| Dữ liệu | 12 control, 12 treatment; độc lập theo giả định |
| Outcome | Thời gian liên hệ đầu tiên, phút; thấp hơn tốt hơn |
| Mean | C = 25,333; T = 21,500 |
| Estimand | Chênh lệch mean T−C |
| Point estimate | **−3,833 phút** |
| Primary method | Welch two-sample t-test, two-sided |
| Uncertainty | 95% CI **[−7,30; −0,37] phút** |
| Evidence | p≈0,0316 đối với \(H_0:\Delta=0\) |
| Business threshold | Giảm ít nhất 3 phút |
| Điều chưa chứng minh | Chưa đủ căn cứ khẳng định \(\Delta<-3\), mọi user đều cải thiện, hoặc hiệu ứng sẽ lặp lại |
| Hành động | Kiểm tra giả định thật, guardrails và lập kế hoạch pilot/replication |

### 33.2. Bốn nguyên tắc mang sang dự án thực tế

**1. Xác định câu hỏi và estimand trước khi chọn test.** Hai nhóm độc lập, paired, clustered, tỷ lệ nhị phân và thời gian có censoring không dùng cùng một phép kiểm định.

**2. Kiểm tra chất lượng và giả định theo thứ tự đúng.** Không có phép kiểm định nào sửa được assignment sai, dữ liệu thiếu lệch nhóm, pseudoreplication hoặc confounding chưa xử lý.

**3. Ưu tiên effect size và confidence interval.** P-value là một phần bằng chứng; magnitude, độ bất định và ngưỡng kinh doanh mới giúp người nhận ra quyết định.

**4. Báo cáo minh bạch và có thể tái lập.** Giữ data snapshot, code, đơn vị phân tích, kiểm tra giả định, sensitivity và giới hạn. Tách kết quả chính khỏi exploratory, không chọn mô hình chỉ vì p-value nhỏ hơn.

Với dịch vụ **DATA_ANALYTICS**, thành công của bài thực hành không phải chỉ là nhận được một con số “p<0,05”. Thành công là biết **chênh lệch nào đang được ước lượng, tại sao kết quả có thể tin cậy trong phạm vi nào, điều gì vẫn chưa biết và doanh nghiệp nên làm gì tiếp theo**.
