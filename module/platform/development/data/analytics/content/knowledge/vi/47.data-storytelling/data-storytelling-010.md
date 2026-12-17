# Điều chỉnh nội dung cho lãnh đạo, nhóm nghiệp vụ và người làm kỹ thuật

Một nhóm phân tích hoàn thành thử nghiệm hiển thị **tổng chi phí thuê sớm hơn trong hành trình đặt thuê**. Kết quả có nhiều lớp: tỷ lệ khách hoàn tất booking tăng, nhưng số khách có booking bị hủy cũng tăng. Nếu chỉ gửi bảng 20 cột cho lãnh đạo, họ có thể không biết nên quyết định gì. Nếu chỉ gửi một câu “thử nghiệm thành công” cho nhóm vận hành, họ có thể rollout mà không chuẩn bị hỗ trợ khách. Nếu lược bỏ cách randomize, cửa sổ outcome và quy tắc loại trừ cho nhóm kỹ thuật, người đọc không thể tái tạo kết quả.

**Kể chuyện bằng dữ liệu** là cách biến bằng chứng thành một lập luận có cấu trúc để người nghe hiểu vấn đề, đánh giá độ tin cậy và chọn hành động phù hợp. Cùng một bộ dữ liệu có thể cần ba cách trình bày:
- **Lãnh đạo:** Quyết định nào cần đưa ra, lợi ích/rủi ro lớn nhất là gì, cần phê duyệt điều gì?
- **Nhóm nghiệp vụ:** Khách hàng, quy trình và thị trường nào bị ảnh hưởng, ai cần làm gì tiếp theo?
- **Người làm kỹ thuật:** Dữ liệu, metric, giả định, phương pháp, uncertainty và giới hạn tái lập là gì?

Điều chỉnh nội dung không có nghĩa là thay đổi sự thật để làm vừa lòng từng nhóm. **Bằng chứng, mẫu số, cửa sổ đo, độ bất định và giới hạn kết luận phải nhất quán**; thay đổi là mức chi tiết, thứ tự thông tin, thuật ngữ và hành động mà người nghe cần.

Bài **“Điều chỉnh nội dung cho lãnh đạo, nhóm nghiệp vụ và người làm kỹ thuật”** thuộc chương **Kể chuyện bằng dữ liệu** của module **DATA_ANALYTICS**. Module giúp chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Bài tập trung vào việc chọn thông điệp, bằng chứng và hình thức trình bày đúng với **quyết định của người nhận**, đồng thời giữ nguyên tính trung thực của phân tích.

> **Nguyên tắc:** Bắt đầu bằng quyết định người nghe cần đưa ra; chọn bằng chứng đủ để họ đánh giá quyết định đó; đưa phương pháp và chi tiết bổ sung tới đúng nơi người cần kiểm tra có thể tìm thấy.

*Toàn bộ tổ chức, sản phẩm, thị trường, ngày tháng, số liệu, kết quả thử nghiệm và ngưỡng ra quyết định trong bài đều là **tình huống giả định phục vụ học tập**, không phải kết quả thực tế của một nền tảng. Không cộng các bộ dữ liệu được đánh dấu độc lập.*

## Mục tiêu học tập

Sau bài, người học có thể:

1. Xác định **audience, decision, context, evidence và desired action** trước khi viết báo cáo.
2. Phân biệt nhu cầu thông tin của **lãnh đạo, nhóm nghiệp vụ và người làm kỹ thuật** mà không tạo ba phiên bản sự thật.
3. Viết thông điệp chính thành một câu có **đối tượng, kết quả, phạm vi và giới hạn**.
4. Xây dựng câu chuyện theo trình tự **bối cảnh → vấn đề → cách kiểm tra → kết quả → ý nghĩa → khuyến nghị**.
5. Chọn headline có ý nghĩa, dùng chart phù hợp và đặt caveat gần kết luận quan trọng.
6. Phân biệt **percentage point, relative lift, absolute count, rate và uncertainty**.
7. Trình bày kết quả thử nghiệm có primary metric, guardrails, sample, cửa sổ outcome và điều kiện maturity.
8. Điều chỉnh độ sâu kỹ thuật: từ một câu executive summary đến metric contract, SQL lineage và code tái lập.
9. Chuyển phát hiện thành hành động có **owner, deadline, success measure và rollback condition**.
10. Phát hiện các cách kể chuyện gây hiểu lầm: cherry-picking, trục biểu đồ gây phóng đại, bỏ denominator, causal overclaim và jargon.
11. Dùng Python hoặc R để kiểm tra lại phép tính trước khi xuất bản.
12. Tạo một bộ deliverable nhất quán gồm executive brief, business action plan và technical appendix.
13. Tự đánh giá một câu chuyện dữ liệu theo tính chính xác, liên quan, dễ hiểu, công bằng và khả năng hành động.

## 1. Bắt đầu từ người nghe và quyết định, không bắt đầu từ biểu đồ

Một bộ phân tích có thể có hàng chục kết quả. Câu chuyện tốt không phải là đọc hết các kết quả theo thứ tự notebook. Nó chọn **những bằng chứng cần thiết để giải quyết một câu hỏi**.

Trước khi mở PowerPoint, dashboard hoặc viết email, trả lời năm câu:

1. **Ai sẽ đọc/nghe?** Người chịu trách nhiệm ngân sách, người quản lý quy trình, analyst hay engineer?
2. **Họ đang quyết định điều gì?** Rollout, dừng, điều tra, phân bổ nguồn lực, sửa dữ liệu hay tiếp tục thử nghiệm?
3. **Họ đã biết gì?** Context, mục tiêu, thuật ngữ, ràng buộc và các quyết định trước đó.
4. **Bằng chứng nào đủ để quyết định?** Kết quả chính, guardrails, uncertainty, phạm vi và giới hạn.
5. **Sau khi đọc, họ cần làm gì?** Phê duyệt, giao owner, kiểm tra, chờ thêm dữ liệu hay không hành động?

### 1.1. Một câu hỏi kinh doanh có thể tạo ba câu hỏi trình bày

Câu hỏi gốc:

**“Có nên triển khai việc hiển thị tổng chi phí thuê sớm hơn trong hành trình đặt thuê không?”**

| Audience | Câu hỏi họ thực sự cần trả lời |
| --- | --- |
| **Lãnh đạo** | Thay đổi có tạo giá trị đủ lớn không? Rủi ro nào có thể làm mất lợi ích? Quyết định hôm nay là gì? |
| **Nhóm nghiệp vụ** | Nhóm khách nào thay đổi hành vi? Quy trình giá, tư vấn, hỗ trợ và xử lý hủy cần điều chỉnh thế nào? |
| **Người làm kỹ thuật** | Randomization, metric, event tracking, maturity, phân tích ITT và kiểm tra guardrails có hợp lệ không? |

Cả ba câu hỏi đều thuộc cùng một nghiên cứu. Một người lãnh đạo không cần đọc schema event trước khi hiểu quyết định; một analyst không thể kiểm tra kết quả chỉ từ câu “booking tăng tốt”.

### 1.2. Phân biệt người nhận báo cáo với người dùng cuối

Có khi người nhận là lãnh đạo nhưng hành động được thực hiện bởi operations. Có khi người nghe là engineer nhưng kết quả sẽ được dùng trong quyết định tài chính. Vì vậy, ghi riêng:

- **Primary audience:** Ai cần hiểu thông điệp chính?
- **Decision owner:** Ai có quyền chọn hành động?
- **Implementer:** Ai thực hiện?
- **Reviewer:** Ai kiểm tra tính đúng, rủi ro, quyền dữ liệu?
- **Affected users:** Ai chịu tác động của hành động?

Không mặc định người có chức danh cao nhất là người cần tất cả chi tiết.

### 1.3. Mức chi tiết nên theo rủi ro của quyết định

Một quyết định có tác động lớn, khó đảo ngược hoặc ảnh hưởng khách hàng cần:
- Bằng chứng mạnh hơn.
- Caveat nổi bật hơn.
- Methodology và audit trail dễ truy cập hơn.
- Guardrails và rollback rõ hơn.

Một quyết định nhỏ, có thể thử nghiệm và đảo ngược có thể dùng brief ngắn hơn, nhưng không được bỏ thông tin trọng yếu.

## 2. Audience map: cùng sự thật, khác nhu cầu

Bảng sau là điểm bắt đầu để điều chỉnh nội dung.

| Thành phần | Lãnh đạo | Nhóm nghiệp vụ | Người làm kỹ thuật |
| --- | --- | --- | --- |
| **Mối quan tâm** | Giá trị, rủi ro, ưu tiên | Quy trình, khách, phân khúc, owner | Định nghĩa, nguồn, phương pháp, tái lập |
| **Câu hỏi chính** | “Ta quyết định gì?” | “Tôi cần làm gì?” | “Kết quả được tạo ra như thế nào?” |
| **Thông tin mở đầu** | Kết luận và quyết định cần phê duyệt | Vấn đề và tác động lên hoạt động | Mục tiêu, estimand, thiết kế và data scope |
| **Chỉ số** | 1–3 KPI, magnitude, guardrails | KPI theo quy trình/segment | Numerator, denominator, grain, CI, diagnostics |
| **Biểu đồ** | Ít, có headline rõ | Funnel, timeline, segment | Distribution, diagnostic, sensitivity, tables |
| **Thuật ngữ** | Ngôn ngữ kinh doanh | Từ ngữ vận hành quen thuộc | Thuật ngữ thống kê/kỹ thuật chính xác |
| **Caveat** | Rủi ro có thể đổi quyết định | Điều kiện xử lý và nhóm chưa áp dụng | Assumptions, bias, missingness, limitations |
| **Hành động** | Phê duyệt/ưu tiên/điều kiện rollout | Owner, checklist, lịch triển khai | Fix, validate, monitor, reproduce |
| **Phụ lục** | Một trang nếu cần | Playbook và FAQ | SQL, code, schema, experiment protocol |

### 2.1. Lãnh đạo cần câu trả lời trước, phương pháp sau

Lãnh đạo thường cần biết:
- Kết quả chính theo đơn vị dễ so sánh.
- Giá trị kỳ vọng hoặc quy mô cơ hội, với assumptions.
- Rủi ro lớn nhất và mức độ bất định.
- Quyết định cụ thể đang được đề nghị.
- Điều kiện nào khiến khuyến nghị thay đổi.

Không nên mở đầu bằng lịch sử 14 lần chạy ETL, 30 features và 8 trang confusion matrix. Tuy nhiên, nếu kết quả không chắc chắn, caveat đó phải nằm ngay cạnh headline chứ không bị giấu ở cuối.

### 2.2. Nhóm nghiệp vụ cần nối số liệu với hành động

Operations, Sales, Support, Marketing hoặc Product cần:
- Nhóm khách và quy trình liên quan.
- Điểm chạm trước/sau thay đổi.
- Số lượng trường hợp và mức ảnh hưởng.
- Việc nào cần làm ngay, việc nào cần xác minh.
- Ai sở hữu bước tiếp theo, deadline và tiêu chí hoàn tất.

Không chỉ nói “cancellation tăng”. Cần nói nhóm nào, quy trình nào cần kiểm tra, dữ liệu nào cần đối soát và không nên tự suy đoán nguyên nhân.

### 2.3. Người làm kỹ thuật cần khả năng kiểm tra độc lập

Analyst, data engineer, statistician hoặc ML engineer cần:
- Population, randomization unit, inclusion/exclusion.
- Metric contract, source lineage, as-of, maturity.
- Phương pháp tính, assumptions, code/version.
- Sample size, uncertainty, missingness.
- Data quality, SRM, contamination, leakage.
- Reproducibility và cách kết quả thay đổi trong sensitivity analysis.

Không biến technical appendix thành nơi chứa mọi thứ không muốn giải thích. Phải làm rõ chi tiết nào **có thể đổi kết luận**.

## 3. Case xuyên suốt: thử nghiệm hiển thị tổng chi phí sớm

*Đây là A/B test giả định trên một ứng dụng cho thuê. Tất cả kết quả dưới đây được dựng để thực hành cách trình bày. Chúng không đại diện một nghiên cứu đã triển khai.*

### 3.1. Bối cảnh và giả thuyết

Một số khách cho biết họ chỉ nhìn thấy tổng chi phí sau khi đã chọn ngày và đi sâu vào bước đặt thuê. Nhóm sản phẩm giả thuyết rằng **hiển thị tổng chi phí ước tính sớm hơn** có thể giúp khách đưa ra quyết định rõ ràng và tăng số booking hoàn tất.

Nhưng có một rủi ro: thông tin phí sớm có thể khiến khách bỏ đi sớm hơn, hoặc làm tăng booking không phù hợp rồi sau đó hủy. Vì vậy, không thể đánh giá thay đổi chỉ bằng số lượt nhấn nút hoặc request đầu tiên.

**Giả thuyết chính:** Hiển thị tổng chi phí sớm làm tăng tỷ lệ người dùng đủ điều kiện hoàn tất ít nhất một booking trong vòng bảy ngày kể từ lúc được phân nhóm.

**Giả thuyết guardrail:** Thay đổi không làm tăng quá mức tỷ lệ người dùng được phân nhóm có booking bị hủy trong cửa sổ theo dõi.

### 3.2. Thiết kế thử nghiệm giả định

- **Thời gian phân nhóm:** 05/10–18/10/2026.
- **Đơn vị randomization:** Người dùng đủ điều kiện, mỗi user chỉ vào một arm.
- **Control:** Giao diện hiện tại; tổng chi phí xuất hiện ở bước hiện hành.
- **Treatment:** Tổng chi phí ước tính được hiển thị sớm hơn.
- **Số user được phân nhóm:** 5.000 control và 5.000 treatment.
- **Primary outcome:** Người dùng có ít nhất một booking completed trong bảy ngày kể từ assignment.
- **Guardrail outcome:** Người dùng có ít nhất một booking bị hủy trong vòng bảy ngày sau booking, tính trên toàn bộ user được phân nhóm; đây là chỉ số theo assigned-user denominator.
- **As-of:** 05/11/2026 09:00 +07, sau khi outcome window cuối cùng và độ trễ chốt nguồn 72 giờ đã qua.
- **Phương pháp chính:** Intention-to-treat (ITT), phân tích theo nhóm được phân ngẫu nhiên.

Tình huống giả định không có sample ratio mismatch nghiêm trọng, assignment logs hợp lệ, outcome sources đã mature và không có thay đổi metric definition giữa hai arm. Những điều kiện này là **giả định của bài tập**, không được mặc định trong một thử nghiệm thật.

### 3.3. Bảng kết quả được dùng chung cho mọi audience

| Chỉ số | Control | Treatment |
| --- | ---: | ---: |
| Users được phân nhóm | **5.000** | **5.000** |
| Users hoàn tất ≥1 booking trong 7 ngày | **500** | **575** |
| Booking conversion theo assigned users | **10,00%** | **11,50%** |
| Users có ≥1 booking bị hủy theo guardrail window | **40** | **63** |
| Cancellation-affected users / assigned users | **0,80%** | **1,26%** |

**Primary effect:**

\[
\Delta_{\mathrm{booking}}
=11,50\%-10,00\%
=\boxed{+1,50\text{ điểm phần trăm}}.
\]

**Relative lift:**

\[
Lift_{\mathrm{relative}}
=\frac{11,50\%-10,00\%}{10,00\%}
=\boxed{+15\%}.
\]

**Số booking users tăng thêm quan sát được:**

\[
575-500=\boxed{75\text{ người}}.
\]

75 là chênh lệch count quan sát giữa hai arm có cùng 5.000 người; không được gọi “75 booking tăng thêm do treatment” nếu bỏ qua design/uncertainty hoặc đổi denominator.

**Guardrail difference:**

\[
1,26\%-0,80\%
=\boxed{+0,46\text{ điểm phần trăm}}.
\]

Guardrail tăng là tín hiệu cần điều tra. Không được giấu nó chỉ vì primary metric tốt hơn.

### 3.4. Độ bất định của primary metric

Dùng xấp xỉ standard error cho hiệu hai tỷ lệ độc lập:

\[
SE(\hat p_T-\hat p_C)
=
\sqrt{
\frac{\hat p_T(1-\hat p_T)}{n_T}
+
\frac{\hat p_C(1-\hat p_C)}{n_C}
}.
\]

Với \(\hat p_T=0,115\), \(\hat p_C=0,10\), \(n_T=n_C=5000\):

\[
SE\approx0,006193
=\boxed{0,619\text{ điểm phần trăm}}.
\]

Khoảng tin cậy 95% theo xấp xỉ Wald:

\[
0,015\pm1,96(0,006193)
\approx[0,00286;\ 0,02714].
\]

Tương đương **+0,29 đến +2,71 điểm phần trăm**. Với các giả định và phương pháp xấp xỉ này, khoảng không chứa 0; đây là bằng chứng thống kê cho khác biệt primary outcome trong thử nghiệm giả định. Cách tính CI khác (score/Newcombe, logistic regression có covariates) có thể cho kết quả hơi khác; kỹ thuật phải ghi phương pháp được dùng thực tế.

### 3.5. Độ bất định của guardrail

Guardrail:
- Control: \(40/5000=0,80\%\).
- Treatment: \(63/5000=1,26\%\).
- Difference: **+0,46 điểm phần trăm**.

SE xấp xỉ:

\[
SE_{cancel}
=
\sqrt{
\frac{0,008(1-0,008)}{5000}
+
\frac{0,0126(1-0,0126)}{5000}
}
\approx0,002019.
\]

Khoảng tin cậy 95% xấp xỉ:

\[
0,0046\pm1,96(0,002019)
\approx[0,00064;\ 0,00856].
\]

Tức **+0,06 đến +0,86 điểm phần trăm**. Trong fixture, đây là tín hiệu tăng cancellation-affected users trên assigned-user denominator. Cần xác minh policy/metric và nguyên nhân; không được chỉ nhìn tỷ lệ cancellation **trong nhóm đã booking** vì đó là nhóm được xác định sau randomization, có thể tạo selection bias.

Giả sử trước thử nghiệm, nhóm đã định nghĩa guardrail tolerance là mức tăng không quá **+0,30 điểm phần trăm**. Kết quả +0,46 vượt tolerance giả định. Đây là lý do không đề nghị rollout rộng ngay dù primary metric cải thiện.

### 3.6. Điều gì đã biết, điều gì chưa biết?

**Đã biết trong case giả định:**
- Primary booking rate cao hơn 1,50 điểm phần trăm ở treatment.
- Relative lift là 15% so baseline control.
- Guardrail cancellation-affected users/assigned users cao hơn 0,46 điểm phần trăm.
- Hai khoảng tin cậy xấp xỉ cho hai outcome được trình bày.

**Chưa biết chỉ từ bảng:**
- Vì sao cancellation tăng (phí thực tế, inventory, kỳ vọng, hành vi thị trường hay một nguyên nhân khác).
- Treatment có tạo thêm contribution margin sau refund/cancel/support cost hay không.
- Hiệu ứng có giữ ở mọi market/device/customer segment hay không.
- Tác động dài hạn lên retention, trust và repeat booking.
- Tỷ lệ hủy tăng có thể khắc phục bằng thay đổi nội dung/giải thích hay không.

**Khuyến nghị sơ bộ:** Không rollout toàn bộ ngay. Kiểm tra cancellation reasons và các bước sau khi hiển thị phí, xác minh economics/guardrails, sau đó thiết kế vòng thử nghiệm tiếp theo nếu có phương án giảm hủy. Kết quả primary tích cực là lý do tiếp tục điều tra; guardrail vượt tolerance là điều kiện phải xử lý trước khi mở rộng.

## 4. Tạo một evidence base dùng chung trước khi viết ba phiên bản

Trước khi rút gọn cho bất kỳ audience nào, tạo một **bảng sự thật chuẩn**. Mỗi phiên bản có thể đổi thứ tự và độ sâu, nhưng không được thay đổi định nghĩa hoặc làm mất caveat trọng yếu.

### 4.1. Evidence ledger

| Trường | Case thử nghiệm |
| --- | --- |
| Business question | Có nên triển khai hiển thị tổng chi phí sớm hơn? |
| Population | Users đủ điều kiện được randomize 05–18/10/2026 |
| Randomization unit | Unique eligible user |
| Arms | Control 5.000; Treatment 5.000 |
| Primary outcome | ≥1 completed booking trong 7 ngày từ assignment |
| Primary denominator | Tất cả users được phân nhóm trong arm (ITT) |
| Primary effect | +1,50 điểm phần trăm |
| Relative lift | +15% so control |
| Primary 95% CI | +0,29 đến +2,71 pp (Wald approximation) |
| Guardrail | User có ≥1 booking bị hủy trong 7 ngày sau booking / assigned users |
| Guardrail effect | +0,46 pp |
| Guardrail 95% CI | +0,06 đến +0,86 pp (Wald approximation) |
| Hypothetical tolerance | Không quá +0,30 pp cancellation-affected users |
| As-of | 05/11/2026 09:00 +07 |
| Analysis | ITT; hai tỷ lệ độc lập, CI Wald minh họa |
| Decision | Chưa rollout rộng; điều tra và thử nghiệm tiếp |
| Limitations | Một thử nghiệm giả định; chưa chứng minh dài hạn hay economics |

### 4.2. Metric contract không được rút gọn sai

**Booking conversion theo assigned users:**

\[
\frac{\text{Số unique assigned users có ≥1 booking completed trong 7 ngày}}
{\text{Tổng unique eligible users được assigned trong arm}}.
\]

Trong case này, “completed booking” nghĩa là **đơn đặt thuê đã được xác nhận thành công**, không phải thời gian lưu trú đã kết thúc. Guardrail theo dõi sự kiện hủy sau khi booking được xác nhận.

Không phải:
- Bookings / sessions.
- Bookings / requests.
- Số booking records / số người.
- Booking completion theo ngày hoàn tất / request tạo cùng ngày.
- Conversion chỉ trong số người đã xem panel.

**Cancellation-affected users theo assigned users:**

\[
\frac{\text{Unique assigned users có ≥1 booking bị hủy trong cửa sổ guardrail}}
{\text{Tổng unique assigned users trong arm}}.
\]

Đây là guardrail ITT theo assigned-user denominator. Nếu muốn báo tỷ lệ cancellation **trong booked users**, phải đặt tên riêng và giải thích đây là metric conditional trên post-randomization group, không dùng nó như so sánh causal chính giữa hai arm.

### 4.3. Một câu không được biến đổi khi rút gọn

Câu chuẩn:

**“Trong thử nghiệm giả định với 10.000 users được phân nhóm, hiển thị tổng chi phí sớm hơn làm booking conversion trong 7 ngày tăng 1,50 điểm phần trăm (+15% tương đối so control; 95% CI xấp xỉ +0,29 đến +2,71 pp), đồng thời cancellation-affected users/assigned users tăng 0,46 điểm phần trăm (95% CI xấp xỉ +0,06 đến +0,86 pp), vượt tolerance giả định +0,30 pp; vì vậy chưa rollout rộng và cần điều tra guardrail.”**

Có thể rút ngắn câu theo audience, nhưng không được:
- Xóa phần guardrail làm thay đổi quyết định.
- Đổi +1,50 pp thành “tăng 1,50% tương đối”.
- Bỏ mẫu số hoặc cửa sổ 7 ngày.
- Nói kết quả là hiệu quả dài hạn.
- Gọi cancellation tăng là do treatment nếu chưa có phân tích nguyên nhân; chỉ nói effect theo randomization trên guardrail đã định nghĩa.


## 5. Cấu trúc câu chuyện: dẫn người nghe từ câu hỏi đến hành động

Một cấu trúc dễ dùng là **Context → Tension → Evidence → Meaning → Decision**. Có thể diễn đạt bằng tiếng Việt:

1. **Bối cảnh:** Ta đang giải quyết vấn đề nào, cho ai, trong hoàn cảnh nào?
2. **Điểm căng:** Điều gì chưa rõ hoặc có rủi ro nếu quyết định sai?
3. **Bằng chứng:** Dữ liệu nào trả lời câu hỏi, đo trong phạm vi nào?
4. **Ý nghĩa:** Kết quả thay đổi hiểu biết hoặc lựa chọn ra sao?
5. **Hành động:** Cần quyết định gì, ai làm, khi nào và theo điều kiện nào?

### 5.1. Viết headline như một kết luận có bằng chứng

Headline yếu:
- “Kết quả A/B test tháng 10”.
- “Booking conversion”.
- “Phân tích trải nghiệm giá”.

Headline mạnh hơn:
- **“Hiển thị tổng phí sớm hơn tăng booking 1,50 pp, nhưng cancellation guardrail vượt ngưỡng — chưa rollout rộng.”**

Headline mạnh có:
- Đối tượng/tác động cụ thể.
- Kết quả định lượng.
- Điều kiện quan trọng ảnh hưởng quyết định.
- Hàm ý hành động.

Nếu headline quá dài, có thể tách thành **title + subtitle**, nhưng caveat phải nằm trên cùng màn hình.

### 5.2. Tạo một câu “so what?”

Sau mỗi biểu đồ, hãy viết một câu trả lời: **“Vậy điều này có ý nghĩa gì cho quyết định?”**

Ví dụ:
- Biểu đồ: booking conversion 10,0% →11,5%.
- So what: “Primary outcome tăng có ý nghĩa trong thử nghiệm, nhưng guardrail cancellation cũng tăng vượt tolerance giả định; chưa đủ điều kiện rollout rộng.”

Nếu không viết được câu “so what?”, có thể biểu đồ chưa liên quan quyết định, hoặc người phân tích chưa hiểu dữ liệu đủ sâu.

### 5.3. Giữ logic câu chuyện theo thứ tự người nghe cần

Không bắt buộc kể theo thứ tự đã phân tích:
- Người làm kỹ thuật có thể cần thiết kế và metric definition trước kết quả.
- Lãnh đạo thường cần kết quả/đề nghị trước, rồi xem bằng chứng và rủi ro.
- Operations cần biết phần nào ảnh hưởng quy trình của họ, sau đó mới xem phân tích.

Tuy vậy, **không được giấu methodology hoặc caveat quan trọng**. Chỉ chuyển chúng tới phần phù hợp trong tài liệu, có đường dẫn và xuất hiện ngay khi chúng ảnh hưởng quyết định.

### 5.4. Mỗi slide chỉ nên có một thông điệp chính

Một slide có thể có nhiều điểm dữ liệu nhưng chỉ nên có một câu headline. Ví dụ:
- Slide 1: “Booking tăng nhưng cancellation guardrail vượt tolerance”.
- Slide 2: “Primary conversion tăng 1,50 pp, CI xấp xỉ +0,29 đến +2,71 pp”.
- Slide 3: “Cancellation-affected users tăng 0,46 pp, CI xấp xỉ +0,06 đến +0,86 pp”.
- Slide 4: “Cần điều tra lý do hủy trước khi mở rộng”.

Không ép ba luận điểm không liên quan vào một slide chỉ để giảm số trang.

### 5.5. Dùng SCQA và nguyên tắc kim tự tháp

**SCQA** giúp sắp xếp một câu chuyện:
- **Situation:** Bối cảnh đã biết là gì?
- **Complication:** Điều gì làm quyết định trở nên khó hoặc có rủi ro?
- **Question:** Câu hỏi cần giải quyết là gì?
- **Answer:** Kết luận và hành động dựa trên bằng chứng là gì?

Áp dụng vào case:

| Thành phần | Nội dung |
| --- | --- |
| Situation | Khách nhìn thấy tổng chi phí ở một bước tương đối muộn trong hành trình đặt thuê. |
| Complication | Nhóm sản phẩm muốn tăng booking nhưng thay đổi có thể làm thay đổi chất lượng booking/hủy. |
| Question | Có nên hiển thị tổng phí sớm hơn và rollout rộng không? |
| Answer | Booking tăng +1,50 pp, nhưng cancellation guardrail tăng +0,46 pp và vượt tolerance giả định; chưa rollout rộng. |

**Nguyên tắc kim tự tháp:** Đưa câu trả lời lên đầu, sau đó chia bằng chứng thành vài nhánh không chồng lấn và bao phủ câu hỏi. Với case này, ba nhánh là **primary outcome**, **guardrail**, và **điều kiện/next step**. Các chi tiết về source, estimator và code nằm dưới nhánh phù hợp. Nếu người nghe hỏi “vì sao chưa rollout?”, họ có thể theo một đường thẳng từ guardrail tới tolerance, thay vì phải tự ghép 10 slide.

## 6. Phiên bản cho lãnh đạo: quyết định, giá trị và rủi ro

Lãnh đạo cần một câu trả lời nhanh nhưng không phải câu trả lời đơn giản hóa quá mức. Một executive brief có thể gồm **decision request, result, business implication, risk, next step**.

### 6.1. Executive summary một đoạn

**Phiên bản phù hợp với case giả định:**

> **Đề nghị chưa rollout rộng tính năng hiển thị tổng chi phí sớm hơn.** Trong thử nghiệm với 10.000 users, booking conversion trong 7 ngày tăng từ **10,0% lên 11,5%** (+1,50 điểm phần trăm; +15% tương đối so control; 95% CI xấp xỉ +0,29 đến +2,71 pp). Tuy nhiên, tỷ lệ users có ít nhất một booking bị hủy trên toàn bộ users được phân nhóm cũng tăng từ **0,80% lên 1,26%** (+0,46 pp), vượt tolerance giả định +0,30 pp. Kết quả cho thấy thay đổi có tiềm năng tăng booking nhưng còn rủi ro về chất lượng booking; cần phân tích lý do hủy, xác minh economics và thử nghiệm vòng tiếp theo trước khi mở rộng.

Đoạn này không nói “thử nghiệm thất bại” hoặc “thử nghiệm thành công hoàn toàn”. Nó đưa ra **đề nghị phù hợp với cả primary và guardrail**.

### 6.2. Một slide mở đầu cho lãnh đạo

~~~text
DECISION: DO NOT ROLL OUT BROADLY YET

Showing total rental cost earlier:
  Booking conversion: 10.0% -> 11.5%
  +1.50 percentage points (+15% relative)
  95% CI: +0.29 to +2.71 pp

  Cancellation-affected users / assigned:
  0.80% -> 1.26%
  +0.46 percentage points
  95% CI: +0.06 to +0.86 pp

Why it matters:
  Primary metric improved, but the pre-agreed
  cancellation guardrail (+0.30 pp tolerance) was exceeded.

Decision requested:
  Fund one focused investigation/iteration cycle.
  Return with cancellation reasons, unit economics,
  and a revised experiment plan.
~~~

Một slide như vậy không cần hiển thị từng SQL join. Nhưng phải có link hoặc appendix để reviewer có thể kiểm tra.

### 6.3. Cách nói về business value mà không bịa doanh thu

Nếu lãnh đạo hỏi “+75 users booking tương ứng bao nhiêu tiền?”, không được nhân số booking với một giá trung bình tùy ý rồi gọi là revenue uplift.

Cần biết:
- Giá trị booking thực nhận và thời điểm ghi nhận.
- Contribution margin sau chi phí nền tảng, incentives, payment fees.
- Refund/cancellation và khoản thu không hoàn lại.
- Booking nhiều lần của một user.
- Attribution window và các nguồn doanh thu.
- Incrementality so control, không chỉ treatment count.

Nếu chưa có những số đó, câu trả lời đúng là: **“Thử nghiệm cho thấy primary booking outcome tăng; chưa đủ dữ liệu để định lượng incremental margin sau cancellation/refund. Đó là bước phân tích tiếp theo.”**

### 6.4. Ba loại quyết định có thể đề xuất

| Quyết định | Khi phù hợp | Câu nói |
| --- | --- | --- |
| **Rollout** | Primary có lợi, guardrails trong tolerance, economics rõ, data đủ | “Mở rộng theo market/rollout plan đã thống nhất.” |
| **Iterate / retest** | Có tín hiệu tích cực nhưng một guardrail cần giải thích | “Giữ nguyên phạm vi pilot, điều tra và thử phiên bản cải tiến.” |
| **Stop** | Primary không có lợi hoặc rủi ro vượt ngưỡng không thể giảm | “Dừng phiên bản hiện tại; ghi lại bằng chứng và lý do.” |

Không chọn nhãn theo cảm giác. Cần định nghĩa **decision criteria trước khi xem kết quả** để tránh hindsight bias.

### 6.5. Khi lãnh đạo chỉ có 60 giây

Một talk track 60 giây:

1. “Câu hỏi là liệu hiển thị tổng chi phí sớm có tăng booking.”
2. “Trong thử nghiệm 10.000 users, conversion tăng 1,50 điểm phần trăm.”
3. “Nhưng cancellation-affected users cũng tăng 0,46 điểm phần trăm, vượt tolerance 0,30.”
4. “Vì vậy chúng tôi chưa đề nghị rollout rộng.”
5. “Chúng tôi đề nghị điều tra lý do hủy, xác minh contribution margin và quay lại với một vòng thử nghiệm có điều chỉnh.”

Nếu bị hỏi về phương pháp, chuyển tới một slide thiết kế/appendix; không cố nhét tất cả phương pháp vào 60 giây.

## 7. Phiên bản cho nhóm nghiệp vụ: quy trình, phân khúc và owner

Nhóm nghiệp vụ cần biến kết quả thành cách làm. Cùng dữ liệu trên, câu chuyện cần trả lời:
- Khách nhìn thấy thông tin nào sớm hơn?
- Bước nào trong hành trình thay đổi?
- Hủy xảy ra ở đâu và vì lý do gì?
- Nhóm nào cần hỗ trợ?
- Ai xác minh, ai điều chỉnh, ai theo dõi?

### 7.1. Bản tóm tắt cho Product, Support và Operations

**Thông điệp chính:** “Hiển thị tổng chi phí sớm giúp tăng tỷ lệ booking hoàn tất trong thử nghiệm, nhưng tỷ lệ users có booking bị hủy cũng tăng; cần tìm nguyên nhân trước khi rollout.”

| Nhóm | Việc cần kiểm tra | Bằng chứng cần thu | Owner gợi ý |
| --- | --- | --- | --- |
| **Product UX** | Người dùng hiểu phí trước khi tiếp tục chưa? | Usability sessions, fee disclosure events, feedback | Product/UX |
| **Pricing/Finance** | Tổng phí có đúng với giá cuối cùng không? | Fee components, displayed vs charged amount | Pricing/Finance |
| **Operations** | Hủy do khách đổi ý, lịch hay host? | Cancellation reason codes, timeline | Operations |
| **Customer Support** | Có tăng liên hệ hỏi phí/hủy không? | Contact rate, ticket themes, resolution time | Support |
| **Data/Analytics** | Events có đủ và nhất quán giữa arm? | Assignment, exposure, booking/cancel lineage | Analytics/Data Engineering |
| **Experimentation** | Vòng test tiếp theo cần tiêu chí nào? | Primary, guardrails, power, pre-registration | Experiment owner |

Đây là **owner gợi ý theo chức năng**, không phải người cụ thể đã được chỉ định.

### 7.2. Tạo action plan có owner và thời hạn

| Hành động | Deliverable | Owner role | Mốc giả định | Điều kiện hoàn tất |
| --- | --- | --- | --- | --- |
| Phân loại lý do hủy | Bảng reason × arm × stage | Operations Analytics | 5 ngày làm việc | Mapping rõ, missing reason được báo |
| Đối chiếu hiển thị và số tiền cuối | Audit fee components | Pricing + Finance | 5 ngày | Không còn mismatch chưa giải thích |
| Review hành trình sau hiển thị phí | Funnel/qualitative review | Product UX | 1 tuần | Xác định friction và đề xuất |
| Kiểm tra source/assignment | Experiment QA report | Data Engineering | 3 ngày | SRM, dedup, maturity, lineage pass |
| Đề xuất vòng test mới | Experiment protocol | Experiment owner | Sau các audit | Hypothesis, primary, guardrail, stop rule khóa trước |

Các mốc là **lịch minh họa**; người sở hữu dự án phải xác nhận trước khi trở thành cam kết. Không viết “sẽ xong thứ Sáu” nếu chưa có owner đồng ý.

### 7.3. Chia sẻ kết quả theo nhóm khách nhưng tránh suy diễn

Nếu có phân tích segment, chỉ nêu khi:
- Segment được định nghĩa trước hoặc có ghi rõ exploratory.
- Có đủ sample và uncertainty.
- Không cherry-pick segment có kết quả đẹp.
- So sánh nhiều nhóm có xử lý multiple testing hoặc ghi rõ exploratory.
- Không phân nhóm bằng hành vi phát sinh sau treatment khi muốn ước lượng causal heterogeneity.

Ví dụ câu đúng:
- “Hiệu ứng theo market chưa được xác định đủ chính xác; cần thêm dữ liệu.”
- “Nhóm new users có point estimate khác returning users, nhưng khoảng tin cậy rộng; đây là giả thuyết cho vòng test sau.”

Câu sai:
- “Khách mới chắc chắn thích tính năng.”
- “Người hủy là người không hiểu giá.”
- “Nhóm A không có lợi nên nên loại khỏi sản phẩm” khi sample nhỏ và phân tích hậu nghiệm.

### 7.4. Dashboard nghiệp vụ cần cho thấy quy trình nào thay đổi

Một dashboard dành cho Operations có thể tập trung:
- Users assigned → eligible booking → completed booking.
- Cancellation-affected users theo assigned denominator.
- Cancellation stage/reason, với coverage của reason codes.
- Support contacts theo chủ đề phí.
- Displayed fee vs final fee mismatch.
- Data maturity và status của các outcome.

Không dùng dashboard để tự động gán lỗi cho Support hoặc host khi metric chỉ phản ánh số lượng ticket.

### 7.5. Cách trình bày khi chưa biết nguyên nhân

**Đúng:** “Cancellation guardrail tăng; hiện chưa có phân tích reason-code đủ để xác định nguyên nhân. Operations sẽ đối soát reason, thời điểm hủy và fee display trước khi đề xuất thay đổi quy trình.”

**Sai:** “Khách hủy vì phí hiển thị sớm khiến họ khó chịu.”

Một câu chuyện nghiệp vụ có trách nhiệm phân biệt **quan sát**, **giả thuyết**, **việc cần xác minh** và **kết luận**.

## 8. Phiên bản cho người làm kỹ thuật: thiết kế, metric, giả định và tái lập

Người làm kỹ thuật cần đủ thông tin để kiểm tra:
- Đối tượng randomize có đúng không?
- Có sample ratio mismatch hoặc contamination không?
- Metric có đúng grain và cửa sổ?
- Outcomes có mature?
- Estimator và CI là gì?
- Guardrail có cùng assigned-user denominator?
- Có leakage, missingness hoặc post-treatment selection không?

### 8.1. Technical summary mẫu

~~~text
Experiment: EARLY_TOTAL_PRICE_DISCLOSURE
Assignment window: 2026-10-05 .. 2026-10-18
Analysis as-of: 2026-11-05 09:00 +07 (72h source-finality lag passed)
Randomization unit: unique eligible user
Arms: Control n=5,000; Treatment n=5,000
Assignment: persistent, one arm per user

Primary:
  unique users with >=1 completed booking within
  7 days after assignment / assigned users
  Control 500/5000 = 10.00%
  Treatment 575/5000 = 11.50%
  ITT risk difference = +1.50 pp
  Wald 95% CI = [+0.29, +2.71] pp

Guardrail:
  unique assigned users with >=1 cancellation event
  within 7 days after booking / all assigned users
  Control 40/5000 = 0.80%
  Treatment 63/5000 = 1.26%
  ITT risk difference = +0.46 pp
  Wald 95% CI = [+0.06, +0.86] pp

Pre-agreed guardrail tolerance (illustrative): +0.30 pp
Decision: no broad rollout; investigate and retest.

Assumptions in this teaching fixture:
  - complete/final source labels as-of analysis snapshot
  - no material sample ratio mismatch
  - assignment and outcome linkage correct
  - no cross-arm contamination/interference
  - no metric-definition changes between arms
Limitations:
  - Wald CI is an approximation
  - one synthetic experiment, no long-term outcome
  - cancellation reasons/economics not yet analyzed
~~~

### 8.2. Technical appendix nên có những phần nào?

1. **Experiment protocol:** Hypothesis, randomization, unit, eligibility, assignment period.
2. **Metric contract:** Numerator, denominator, event windows, exclusions, unique IDs.
3. **Source lineage:** Tables/events, event-time vs ingestion-time, snapshot/as-of.
4. **Quality:** Completeness, dedup, assignment integrity, SRM, late events.
5. **Statistical method:** ITT, estimator, CI, hypothesis test, multiple testing.
6. **Guardrails:** Định nghĩa, tolerance và cách xử lý missing outcome.
7. **Sensitivity:** Alternative CI/estimator, segment robustness, source corrections.
8. **Reproducibility:** Code, version, random seed, data snapshot ID và environment.
9. **Privacy/access:** Phạm vi data được phép, aggregation và suppression.
10. **Decision log:** Tiêu chí rollout/iterate/stop đã thống nhất trước khi xem kết quả.

### 8.3. Những câu kỹ thuật có thể đổi kết luận

Các câu sau không phải chi tiết trang trí:
- “Primary analysis theo ITT” — tránh chỉ đánh giá người đã thấy treatment.
- “Unique users, không phải event count” — thay đổi denominator.
- “Outcome window 7 ngày và đã mature” — tránh censoring.
- “Cancellation guardrail tính trên toàn assigned users” — tránh conditioning trên nhóm booked.
- “95% CI dùng Wald approximation” — nêu giới hạn phương pháp.
- “Guardrail threshold +0,30 pp được khóa trước” — tránh đặt tiêu chí sau khi thấy số.
- “No material SRM” — hỗ trợ tính hợp lệ randomization.

Nếu một điều trong số này không đúng, cần cập nhật **kết quả và câu chuyện cho mọi audience**, không chỉ sửa appendix.


## 9. Dịch thuật ngữ thành ngôn ngữ phù hợp, nhưng không làm sai nghĩa

Một người làm phân tích thường hiểu các thuật ngữ như ITT, guardrail, risk difference, confidence interval, maturity và sample ratio mismatch. Người nghe khác có thể cần giải thích bằng câu đơn giản hơn.

| Thuật ngữ | Cách nói cho lãnh đạo | Cách nói cho nghiệp vụ | Cách nói kỹ thuật |
| --- | --- | --- | --- |
| **ITT** | Đánh giá theo nhóm được phân ngẫu nhiên | Tính tất cả người được xếp vào từng nhóm, kể cả người không dùng tính năng | Intention-to-treat estimand |
| **Primary metric** | Kết quả chính dùng ra quyết định | Chỉ số mục tiêu của thử nghiệm | Pre-specified primary endpoint |
| **Guardrail** | Chỉ số bảo vệ để tránh tác dụng phụ | Điều kiện không được xấu vượt mức cho phép | Pre-registered safety/non-inferiority boundary |
| **Risk difference** | Chênh lệch tuyệt đối giữa hai nhóm | Chênh bao nhiêu điểm phần trăm | Difference in proportions |
| **Relative lift** | Mức tăng tương đối so baseline | Tăng bao nhiêu % so với nhóm control | Relative risk / relative lift |
| **Confidence interval** | Khoảng giá trị phù hợp với dữ liệu và phương pháp | Mức độ bất định quanh ước lượng | CI with estimator and assumptions |
| **Maturity** | Kết quả đã có đủ thời gian chốt | Đã đợi hết cửa sổ booking/hủy và đối soát | Outcome-window completion + source finality |
| **SRM** | Hai nhóm có số lượng phân bổ bất thường không | Kiểm tra có ai bị vào nhầm/thiếu nhóm không | Sample ratio mismatch |
| **Contamination** | Hai nhóm có bị lẫn trải nghiệm không | Người control có thấy treatment không | Cross-arm exposure/interference |
| **Censoring** | Chưa quan sát đủ thời gian để biết kết quả | Một số người chưa hết thời gian theo dõi | Right-censoring / incomplete follow-up |

### 9.1. Giải thích confidence interval mà không nói sai

Cách nói phù hợp:

**“Với phương pháp xấp xỉ và giả định đã nêu, khoảng ước lượng 95% cho chênh lệch booking nằm khoảng +0,29 đến +2,71 điểm phần trăm.”**

Không nói:
- “Có 95% xác suất hiệu quả thật nằm trong khoảng này” như cách diễn giải frequentist chuẩn.
- “95% khách sẽ tăng booking”.
- “Chắc chắn tối thiểu tăng 0,29 điểm” mà bỏ qua assumptions và phương pháp.
- “CI không chứa 0 nghĩa là rollout chắc chắn có lợi”.

Với lãnh đạo, có thể thêm: **“Kết quả primary có bằng chứng tích cực; nhưng guardrail cũng xấu đi và vượt tolerance, nên chưa đủ điều kiện mở rộng.”**

### 9.2. Khi nào nên giữ nguyên thuật ngữ?

Giữ nguyên khi thuật ngữ là một phần của contract hoặc nếu dịch sẽ mất độ chính xác. Ví dụ:
- ITT có thể ghi “phân tích theo nhóm được phân ngẫu nhiên (ITT)” ở lần đầu.
- Guardrail có thể ghi “chỉ số bảo vệ (guardrail)”.
- Risk difference ghi “chênh lệch tuyệt đối (điểm phần trăm)”.
- As-of giữ nguyên trong appendix nếu đội dùng đây là trường dữ liệu chuẩn.

Sau lần giải thích đầu tiên, dùng một cách nhất quán. Không thay đổi giữa “conversion”, “tỷ lệ booking”, “tỷ lệ requests” nếu chúng không cùng metric.

### 9.3. Câu ngắn không phải câu mơ hồ

**Quá kỹ thuật:** “Treatment-induced differential post-randomization cancellation incidence has a positive ITT RD.”

**Rõ hơn:** “Nhóm được hiển thị tổng phí sớm có tỷ lệ người dùng bị hủy booking trên toàn bộ nhóm cao hơn 0,46 điểm phần trăm. Đây là guardrail cần xử lý trước khi rollout.”

Câu thứ hai dễ hiểu nhưng vẫn giữ đúng denominator và outcome.

## 10. Chọn biểu đồ theo câu chuyện và loại so sánh

Biểu đồ không tự kể chuyện. Nó hỗ trợ một thông điệp đã xác định.

### 10.1. Biểu đồ cho kết quả chính

Trong sản phẩm thật, một biểu đồ cột có thể so booking conversion giữa control và treatment. Ghi trực tiếp **10,0%** và **11,5%**, cùng khoảng tin cậy và n=5.000 mỗi nhóm.

~~~text
Booking conversion — 7 days after assignment

Control      10.0%  |██████████
Treatment    11.5%  |███████████▌

Difference: +1.50 pp
95% CI: +0.29 to +2.71 pp
n=5,000 per arm
~~~

Khi vẽ thực:
- Trục phần trăm có range rõ; nếu không bắt đầu từ 0 thì ghi và tránh phóng đại.
- Hiển thị CI của từng arm hoặc CI của **difference** (tùy câu hỏi).
- Không chỉ tô treatment màu nổi rồi giấu control.
- Nêu cửa sổ 7 ngày và ITT.
- Ghi ngày as-of/maturity nếu outcome có độ trễ.

### 10.2. Biểu đồ cho guardrail

~~~text
Cancellation-affected users / assigned users

Control       0.80%  |████████
Treatment     1.26%  |████████████▋

Difference: +0.46 pp
95% CI: +0.06 to +0.86 pp
Illustrative tolerance: +0.30 pp
~~~

Cần làm nổi bật:
- Guardrail tăng theo chiều xấu.
- Tolerance giả định +0,30 pp đã được xác định trước.
- CI cho thấy estimate có bất định.
- Cần điều tra trước khi mở rộng.

Không dùng trục cắt để làm +0,46 pp trông khổng lồ hoặc rất nhỏ. Trục phải phục vụ so sánh công bằng.

### 10.3. Khi nào dùng biểu đồ khác?

| Câu hỏi | Chart phù hợp | Lưu ý |
| --- | --- | --- |
| Hai arm khác nhau bao nhiêu? | Bar/point + CI hoặc forest plot | Difference và interval rõ |
| KPI biến động theo thời gian? | Line chart | Mark rollout, holiday, source gaps |
| Thành phần cancellation reasons? | Stacked bar hoặc horizontal bar | Nêu missing/unknown reasons |
| Phân bổ giá/fee? | Histogram/box/violin | Không chỉ dùng mean |
| Nhiều segment có effect khác nhau? | Forest plot | Hiển thị CI và sample size |
| Funnel thay đổi ở bước nào? | Funnel chart hoặc transition table | Denominator theo bước |
| Phương pháp và giả định? | Flowchart/diagram | Chỉ đưa chi tiết có ảnh hưởng kết luận |

### 10.4. Dùng màu và thứ tự thị giác có trách nhiệm

- Dùng một màu trung tính cho baseline, một màu nhấn cho treatment, màu cảnh báo cho guardrail.
- Không dùng màu đỏ/xanh như phán quyết tốt/xấu nếu outcome direction chưa rõ.
- Đảm bảo người mù màu vẫn đọc được qua nhãn, shape, pattern và text.
- Giữ cùng màu arm xuyên suốt deck.
- Không thay palette để mỗi slide khiến một nhóm trông nổi bật hơn.
- Không dùng biểu tượng cảm xúc hoặc hình trang trí làm thay bằng chứng.

### 10.5. Đặt caveat cạnh chart

Nếu chart hiển thị +1,50 pp, ngay dưới cần ghi:
- “Primary: completed booking trong 7 ngày sau assignment.”
- “ITT, n=5.000 mỗi arm.”
- “95% CI xấp xỉ +0,29 đến +2,71 pp.”
- “Guardrail cancellation tăng +0,46 pp; vượt tolerance giả định.”

Đừng để người xem phải lật tới slide 18 mới biết guardrail làm thay đổi quyết định.

## 11. Viết câu chuyện bằng headline, chart title và annotation

### 11.1. Chart title nên nói điều rút ra

Tiêu đề yếu:
- “Conversion Rate”.
- “Cancellation”.
- “A/B Test Results”.

Tiêu đề tốt:
- “Booking trong 7 ngày cao hơn 1,50 pp ở nhóm hiển thị phí sớm”.
- “Cancellation-affected users tăng 0,46 pp, vượt guardrail tolerance giả định”.
- “Primary outcome cải thiện nhưng chưa đủ điều kiện rollout rộng”.

Nếu chart có nhiều segment và headline chỉ đúng với một nhóm, phải nói rõ phạm vi.

### 11.2. Một annotation tốt làm rõ bối cảnh

Ví dụ:
- “Assignment 05–18/10; outcome 7 ngày; data final as-of 04/11.”
- “UI mới được bật ở treatment; không đổi logic giá backend trong thử nghiệm giả định.”
- “Guardrail threshold +0,30 pp được pre-specify.”
- “Các phân tích segment là exploratory, không dùng làm tiêu chí rollout.”

Annotation giúp người đọc hiểu các điểm thay đổi mà không phải đoán từ đường biểu đồ.

### 11.3. Không dùng visual hierarchy để che thông tin bất lợi

Một lỗi kể chuyện là:
- Primary lift dùng chart lớn và màu sáng.
- Guardrail xấu dùng chữ nhỏ ở footer.
- Confidence interval chỉ xuất hiện trong appendix.
- Tolerance bị lược bỏ.
- Headline vẫn ghi “Thử nghiệm thành công”.

Đó là **chọn lọc bằng chứng**. Nếu guardrail có thể thay đổi quyết định, nó phải được trình bày cùng tầng với primary outcome.

### 11.4. Kể chuyện bằng sự đối chiếu, không bằng hiệu ứng trang trí

Có thể đặt hai card cạnh nhau:
- **Booking conversion:** +1,50 pp.
- **Cancellation-affected users:** +0,46 pp.

Rồi đặt một câu giải thích:
**“Thay đổi làm nhiều người hoàn tất booking hơn, nhưng cũng làm tăng số người có booking bị hủy; cần hiểu chất lượng booking trước khi mở rộng.”**

Không cần hiệu ứng chuyển động hoặc 3D để tạo kịch tính. Độ rõ của bằng chứng tạo nên sức thuyết phục.

## 12. Viết cho nhiều kênh: slide, memo, dashboard và lời nói

Cùng một thông điệp có thể đi qua nhiều định dạng. Đừng copy nguyên văn một deck dài vào email hoặc dashboard.

### 12.1. Slide deck

Một deck lãnh đạo giả định có thể gồm:
1. **Decision:** Chưa rollout rộng.
2. **Primary:** Booking conversion tăng +1,50 pp.
3. **Guardrail:** Cancellation-affected users tăng +0,46 pp và vượt tolerance.
4. **What we know / don't know:** Lợi ích ngắn hạn, nguyên nhân hủy và economics chưa rõ.
5. **Next actions:** Audit, iteration, retest, decision date.
6. **Appendix:** Design, metric contracts, CI, data quality.

Một deck nghiệp vụ có thể thay slide 5 bằng owner/action matrix và flow của quy trình hỗ trợ. Deck kỹ thuật có thể đặt design/metric/methodology ngay từ đầu.

### 12.2. Memo

Memo nên có:
- **Subject/Title:** Kết quả và quyết định.
- **Decision requested:** Cần ai phê duyệt gì.
- **Key finding:** Một hoặc hai kết quả chính.
- **Evidence:** Counts, rates, CI và guardrail.
- **Implication:** Điều gì được phép kết luận.
- **Risks/limitations:** Những điều chưa biết.
- **Recommendation:** Hành động/owner/condition.
- **Appendix links:** Technical details.

### 12.3. Dashboard

Dashboard phục vụ câu hỏi lặp lại:
- Current status.
- Trend và comparison.
- Filter theo market/channel/segment.
- Definition/as-of/freshness.
- Link methodology và experiment protocol.
- Cảnh báo khi dữ liệu chưa mature.

Dashboard không thay thế một câu chuyện quyết định khi có một lần phân tích đặc biệt. Nếu có sự kiện quan trọng, cần một brief nói rõ **điều gì đã thay đổi và vì sao người xem nên hành động**.

### 12.4. Lời nói trong cuộc họp

Một talk track 90 giây:
- **10 giây:** Câu hỏi và decision.
- **20 giây:** Primary result.
- **20 giây:** Guardrail và risk.
- **20 giây:** Bằng chứng/uncertainty đủ để tin.
- **20 giây:** Khuyến nghị và owner.

Khi bị hỏi sâu, chuyển đến phụ lục; khi chưa biết, nói “chưa biết” và nêu cách kiểm tra. Không đoán để lấp khoảng lặng.

### 12.5. FAQ nên chuẩn bị trước

| Câu hỏi thường gặp | Câu trả lời nên chuẩn bị |
| --- | --- |
| Có bao nhiêu users trong mỗi nhóm? | 5.000/5.000 được randomize |
| Tăng 15% là gì? | Relative lift từ 10,0% lên 11,5%; chênh tuyệt đối 1,50 pp |
| Có chắc chắn tăng không? | Primary CI xấp xỉ +0,29 đến +2,71 pp theo Wald |
| Vì sao chưa rollout? | Cancellation guardrail +0,46 pp vượt tolerance giả định +0,30 |
| Có biết lý do hủy chưa? | Chưa trong fixture; cần reason analysis |
| Có tính doanh thu chưa? | Chưa; cần margin, refunds và cost |
| Có áp dụng cho mọi market không? | Chưa có bằng chứng segment đủ để khái quát |
| Kết quả đã mature chưa? | Giả định final as-of 04/11, sau outcome/finality window |

## 13. Khuyến nghị tốt phải có hành động, owner, điều kiện và tiêu chí dừng

Một báo cáo kết thúc bằng “cần theo dõi thêm” thường không giúp ai làm việc. Khuyến nghị nên có bốn thành phần:

1. **Action:** Làm gì cụ thể?
2. **Owner:** Vai trò nào chịu trách nhiệm?
3. **Evidence/condition:** Cần thấy gì trước khi tiếp tục?
4. **Stop/rollback:** Điều kiện nào khiến dừng hoặc quay lại?

### 13.1. Recommendation matrix cho case giả định

| Action | Owner role | Deliverable | Exit criteria |
| --- | --- | --- | --- |
| Phân tích cancellation reasons | Operations Analytics | Bảng reason × stage × arm; missingness | Reason coverage và source QA đạt ngưỡng định trước |
| Đối soát fee disclosure | Pricing + Finance | So sánh displayed vs final fee | Không còn mismatch trọng yếu chưa giải thích |
| Review UX sau khi thấy tổng phí | Product + UX Research | Qualitative evidence và đề xuất | Xác định điểm gây hiểu nhầm, có giải pháp test |
| Kiểm tra experiment data | Data Engineering + Experimentation | Assignment/metric/maturity QA | Không có issue làm invalid primary/guardrail |
| Thiết kế retest | Experiment owner | Protocol, sample size, thresholds | Primary và guardrails được khóa trước |
| Quyết định rollout | Product/Business decision owner | Decision memo | Guardrail trong tolerance, economics rõ, evidence đủ |

### 13.2. Decision gate phải được định trước

Ví dụ gate giả định:
- Primary outcome có lợi và uncertainty đáp ứng yêu cầu.
- Cancellation-affected users không tăng quá +0,30 pp.
- Không có lỗi fee display nghiêm trọng.
- Contribution margin sau cancellation/refund không xấu đi ngoài tolerance.
- Data quality, experiment assignment và metric definitions đều pass.
- Không có subgroup harm đáng kể đã được xác minh.

Nếu guardrail vượt tolerance, không rollout rộng. Có thể tiếp tục điều tra/iteration hoặc thiết kế thử nghiệm khác; **không đổi tolerance sau khi xem kết quả chỉ để hợp thức hóa rollout**.

### 13.3. Viết khuyến nghị có thể bị bác bỏ

**Yếu:** “Nên cải thiện UX và theo dõi conversion.”

**Tốt:** “Chưa rollout rộng. Trong một tuần, Operations Analytics phân loại lý do hủy và Pricing đối chiếu displayed fee với charged fee. Product/UX đề xuất phiên bản giải thích tổng phí rõ hơn. Experiment owner đăng ký trước primary booking outcome, cancellation guardrail và tolerance trước vòng test mới. Chỉ trình quyết định rollout khi cancellation guardrail nằm trong tolerance và economics đã được xác minh.”

Khuyến nghị tốt tạo ra một **đường kiểm chứng**; nếu bằng chứng không ủng hộ giả thuyết, nhóm biết cần dừng hoặc đổi hướng.

### 13.4. Đừng nhầm ý nghĩa thống kê với ý nghĩa kinh doanh

Primary CI không chứa 0 cho thấy bằng chứng khác biệt trong mô hình/giả định phân tích đã chọn. Nhưng quyết định vẫn cần:
- Magnitude đủ lớn không?
- Có guardrail vượt tolerance?
- Incremental margin sau cancel/refund là bao nhiêu?
- Hiệu ứng có bền vững qua mùa vụ/market?
- Có rủi ro fairness hoặc privacy?
- Chi phí rollout và hỗ trợ?
- Có khả năng đảo ngược?

**Statistical significance không phải giấy phép tự động rollout.** Ngược lại, một estimate chưa có significance cũng không tự chứng minh không có effect; cần xem CI, power và decision context.


## 14. SQL: tạo một bảng kết quả chuẩn trước khi viết câu chuyện

SQL có thể tính các tỷ lệ và chênh lệch từ bảng aggregate đã được QA. Storytelling không nên tính lại metric theo cách riêng cho từng slide; hãy dùng **một kết quả chuẩn** rồi tái sử dụng.

### 14.1. PostgreSQL tự chứa cho case thử nghiệm

~~~sql
-- Synthetic, aggregated experiment results.
-- No production table is read by this example.
WITH arms (
    arm,
    assigned_users,
    users_booked_7d,
    users_cancelled_7d
) AS (
    VALUES
      ('CONTROL',   5000, 500, 40),
      ('TREATMENT', 5000, 575, 63)
),
rates AS (
    SELECT
      arm,
      assigned_users,
      users_booked_7d,
      users_cancelled_7d,
      users_booked_7d::numeric
        / NULLIF(assigned_users,0) AS booking_rate,
      users_cancelled_7d::numeric
        / NULLIF(assigned_users,0) AS cancellation_user_rate
    FROM arms
),
wide AS (
    SELECT
      MAX(assigned_users)
        FILTER (WHERE arm='CONTROL') AS n_c,
      MAX(assigned_users)
        FILTER (WHERE arm='TREATMENT') AS n_t,
      MAX(booking_rate)
        FILTER (WHERE arm='CONTROL') AS p_c,
      MAX(booking_rate)
        FILTER (WHERE arm='TREATMENT') AS p_t,
      MAX(cancellation_user_rate)
        FILTER (WHERE arm='CONTROL') AS c_c,
      MAX(cancellation_user_rate)
        FILTER (WHERE arm='TREATMENT') AS c_t
    FROM rates
),
effects AS (
    SELECT *,
      p_t-p_c AS booking_rd,
      c_t-c_c AS cancellation_rd,
      SQRT(
        p_t*(1-p_t)/n_t + p_c*(1-p_c)/n_c
      ) AS booking_se,
      SQRT(
        c_t*(1-c_t)/n_t + c_c*(1-c_c)/n_c
      ) AS cancellation_se
    FROM wide
)
SELECT
  n_c,n_t,
  ROUND(100*p_c,2) AS control_booking_pct,
  ROUND(100*p_t,2) AS treatment_booking_pct,
  ROUND(100*booking_rd,2) AS booking_difference_pp,
  ROUND(100*(booking_rd/p_c),2) AS relative_lift_pct,
  ROUND(100*(booking_rd-1.96*booking_se),2)
    AS booking_ci_lower_pp,
  ROUND(100*(booking_rd+1.96*booking_se),2)
    AS booking_ci_upper_pp,
  ROUND(100*c_c,2) AS control_cancel_user_pct,
  ROUND(100*c_t,2) AS treatment_cancel_user_pct,
  ROUND(100*cancellation_rd,2) AS cancellation_difference_pp,
  ROUND(100*(cancellation_rd-1.96*cancellation_se),2)
    AS cancellation_ci_lower_pp,
  ROUND(100*(cancellation_rd+1.96*cancellation_se),2)
    AS cancellation_ci_upper_pp
FROM effects;
~~~

Kết quả làm tròn kỳ vọng:

| Output | Giá trị |
| --- | ---: |
| Control booking | **10,00%** |
| Treatment booking | **11,50%** |
| Booking difference | **+1,50 pp** |
| Relative lift | **+15,00%** |
| Booking CI | **[+0,29; +2,71] pp** |
| Control cancellation-affected | **0,80%** |
| Treatment cancellation-affected | **1,26%** |
| Cancellation difference | **+0,46 pp** |
| Cancellation CI | **[+0,06; +0,86] pp** |

**SQL này chỉ minh họa phép tính trên aggregate.** Trong production, phải xác minh unique assigned users, dedup, event linkage, window maturity, randomization integrity và outcome source completeness trước khi đưa counts vào CTE. Một query chạy thành công không chứng minh input đã hợp lệ.

### 14.2. Vì sao không JOIN raw booking và cancellation events để đếm users?

Một user có thể có nhiều booking và mỗi booking có nhiều event status. JOIN raw event tables có thể tạo fanout. Trước khi tổng hợp:
- Dedup canonical assignment theo user.
- Tạo outcome flags theo unique assigned user.
- Xác định booking completed trong 7 ngày sau assignment.
- Xác định user có ít nhất một cancellation theo guardrail window.
- Giữ cả user không có event, bằng denominator assignment.
- Kiểm tra event-time và finality.

Nếu lấy `COUNT(*)` sau một JOIN 1-to-many, count có thể là số event chứ không phải số user. Cần aggregate từng nguồn ở đúng grain trước khi JOIN; `COUNT(DISTINCT canonical_id)` chỉ hữu ích khi khóa canonical và điều kiện join được xác minh.

### 14.3. Đưa caveat vào data contract

Một record kết quả có thể gồm:
- experiment_id
- assignment_window
- analysis_as_of
- arm
- assigned_users
- primary_metric_id và definition_version
- primary_numerator, primary_denominator
- guardrail_metric_id, numerator, denominator
- estimate, ci_lower, ci_upper, method
- source_quality_status
- decision_status
- limitations

Dashboard, memo và technical appendix nên dùng cùng aggregate/contract. Không để slide ghi 1,5 pp, dashboard ghi 15% và notebook ghi 75 users mà không nêu đó là ba cách biểu diễn cùng một kết quả.

## 15. Python: tái tạo kết quả và tạo thông điệp nhất quán

Đoạn Python dùng **pandas và thư viện chuẩn**. Dữ liệu được khai báo trực tiếp, không truy cập nguồn ngoài. Code kiểm tra số học và tạo một cấu trúc kết quả có thể dùng trong report.

~~~python
import math
import pandas as pd

arms = pd.DataFrame([
    {
        "arm": "CONTROL",
        "assigned_users": 5000,
        "users_booked_7d": 500,
        "users_cancelled_7d": 40,
    },
    {
        "arm": "TREATMENT",
        "assigned_users": 5000,
        "users_booked_7d": 575,
        "users_cancelled_7d": 63,
    },
])

assert arms["arm"].is_unique
assert (arms["assigned_users"] > 0).all()
assert (arms["users_booked_7d"] <= arms["assigned_users"]).all()
assert (arms["users_cancelled_7d"] <= arms["assigned_users"]).all()

arms["booking_rate"] = (
    arms["users_booked_7d"] / arms["assigned_users"]
)
arms["cancel_user_rate"] = (
    arms["users_cancelled_7d"] / arms["assigned_users"]
)

c = arms.set_index("arm").loc["CONTROL"]
t = arms.set_index("arm").loc["TREATMENT"]

def difference_and_wald_ci(p_control, p_treatment, n_control, n_treatment):
    diff = p_treatment - p_control
    se = math.sqrt(
        p_control * (1-p_control) / n_control
        + p_treatment * (1-p_treatment) / n_treatment
    )
    return {
        "difference": diff,
        "se": se,
        "ci_lower": diff - 1.96*se,
        "ci_upper": diff + 1.96*se,
    }

booking = difference_and_wald_ci(
    c["booking_rate"],
    t["booking_rate"],
    int(c["assigned_users"]),
    int(t["assigned_users"]),
)

cancellation = difference_and_wald_ci(
    c["cancel_user_rate"],
    t["cancel_user_rate"],
    int(c["assigned_users"]),
    int(t["assigned_users"]),
)

relative_lift = (
    booking["difference"] / c["booking_rate"]
)

# Arithmetic checks against the published case.
assert math.isclose(c["booking_rate"], 0.10)
assert math.isclose(t["booking_rate"], 0.115)
assert math.isclose(booking["difference"], 0.015)
assert math.isclose(relative_lift, 0.15)
assert math.isclose(booking["ci_lower"], 0.0028614, abs_tol=1e-6)
assert math.isclose(booking["ci_upper"], 0.0271386, abs_tol=1e-6)

assert math.isclose(c["cancel_user_rate"], 0.008)
assert math.isclose(t["cancel_user_rate"], 0.0126)
assert math.isclose(cancellation["difference"], 0.0046)
assert math.isclose(cancellation["ci_lower"], 0.000643, abs_tol=1e-6)
assert math.isclose(cancellation["ci_upper"], 0.008557, abs_tol=1e-6)

guardrail_tolerance = 0.003  # +0.30 percentage points
guardrail_exceeded = cancellation["difference"] > guardrail_tolerance

result = {
    "control_booking_rate_pct": 100*c["booking_rate"],
    "treatment_booking_rate_pct": 100*t["booking_rate"],
    "booking_difference_pp": 100*booking["difference"],
    "booking_relative_lift_pct": 100*relative_lift,
    "booking_ci_pp": (
        100*booking["ci_lower"],
        100*booking["ci_upper"],
    ),
    "cancellation_difference_pp": (
        100*cancellation["difference"]
    ),
    "cancellation_ci_pp": (
        100*cancellation["ci_lower"],
        100*cancellation["ci_upper"],
    ),
    "guardrail_tolerance_pp": 100*guardrail_tolerance,
    "guardrail_exceeded": guardrail_exceeded,
    "decision": "DO_NOT_ROLL_OUT_BROADLY" if guardrail_exceeded
               else "REVIEW_OTHER_GATES",
}

print(arms.to_string(index=False))
print(result)
~~~

### 15.1. Một câu narrative được tạo từ metric contract

Không nên để code tự sinh kết luận bằng cách ghép chuỗi thiếu ngữ cảnh. Người viết có thể dùng output làm input cho một câu đã được reviewer kiểm tra:

~~~text
Primary:
  Booking conversion increased by 1.50 percentage points
  (+15% relative to control), with a Wald 95% CI of
  approximately +0.29 to +2.71 pp.

Guardrail:
  Cancellation-affected users per assigned user increased
  by 0.46 pp (Wald 95% CI approximately +0.06 to +0.86 pp),
  exceeding the pre-agreed illustrative tolerance of +0.30 pp.

Recommendation:
  Do not roll out broadly yet; investigate cancellations
  and validate economics before a follow-up experiment.
~~~

### 15.2. Kiểm tra nội dung trước khi xuất bản

Python có thể xác minh:
- Control/Treatment n có đúng không?
- Numerator có vượt denominator không?
- CI có dùng cùng đơn vị với estimate không?
- Relative lift có chia đúng baseline control không?
- Guardrail có được tính trên đúng denominator không?
- Decision gate có phản ánh threshold đã khóa trước không?

Nhưng **code không thể thay reviewer xác nhận câu chuyện có gây hiểu lầm hay không**. Một đoạn text có thể đúng số học nhưng vẫn bỏ qua giới hạn quan trọng.

## 16. R base: tính lại các effect và khoảng tin cậy

Đoạn R dùng base R, không cần package ngoài. Nó tính cùng công thức Wald như Python để reviewer có một phép đối chiếu độc lập về cách triển khai.

~~~r
arms <- data.frame(
  arm=c("CONTROL","TREATMENT"),
  assigned_users=c(5000,5000),
  users_booked_7d=c(500,575),
  users_cancelled_7d=c(40,63),
  stringsAsFactors=FALSE
)

stopifnot(
  nrow(arms)==2L,
  length(unique(arms$arm))==2L,
  all(arms$assigned_users>0),
  all(arms$users_booked_7d<=arms$assigned_users),
  all(arms$users_cancelled_7d<=arms$assigned_users)
)

arms$booking_rate <- (
  arms$users_booked_7d / arms$assigned_users
)
arms$cancel_user_rate <- (
  arms$users_cancelled_7d / arms$assigned_users
)

control <- arms[arms$arm=="CONTROL",]
treatment <- arms[arms$arm=="TREATMENT",]

wald_difference <- function(p_c,p_t,n_c,n_t) {
  diff <- p_t-p_c
  se <- sqrt(
    p_c*(1-p_c)/n_c +
    p_t*(1-p_t)/n_t
  )
  c(
    difference=diff,
    se=se,
    lower=diff-1.96*se,
    upper=diff+1.96*se
  )
}

booking <- wald_difference(
  control$booking_rate,treatment$booking_rate,
  control$assigned_users,treatment$assigned_users
)
cancellation <- wald_difference(
  control$cancel_user_rate,treatment$cancel_user_rate,
  control$assigned_users,treatment$assigned_users
)

relative_lift <- booking["difference"]/control$booking_rate
tolerance <- 0.003
guardrail_exceeded <- cancellation["difference"]>tolerance

stopifnot(
  abs(control$booking_rate-0.10)<1e-9,
  abs(treatment$booking_rate-0.115)<1e-9,
  abs(booking["difference"]-0.015)<1e-9,
  abs(relative_lift-0.15)<1e-9,
  abs(cancellation["difference"]-0.0046)<1e-9,
  abs(booking["lower"]-0.0028614)<1e-6,
  abs(booking["upper"]-0.0271386)<1e-6,
  abs(cancellation["lower"]-0.000643)<1e-6,
  abs(cancellation["upper"]-0.008557)<1e-6,
  isTRUE(guardrail_exceeded)
)

cat("ARM SUMMARY\n")
print(arms)

cat("BOOKING EFFECT, percentage points\n")
print(100*booking[c("difference","lower","upper")])

cat("RELATIVE LIFT, percent\n")
print(100*relative_lift)

cat("CANCELLATION GUARDRAIL, percentage points\n")
print(100*cancellation[c("difference","lower","upper")])

cat("PRE-AGREED TOLERANCE, percentage points\n")
print(100*tolerance)

cat("DECISION\n")
if (guardrail_exceeded) {
  cat("DO NOT ROLL OUT BROADLY YET\n")
} else {
  cat("REVIEW OTHER ROLLOUT GATES\n")
}
~~~

### 16.1. Giới hạn của phép đối chiếu code

- R và Python dùng cùng một **Wald approximation**; hai kết quả khớp không chứng minh giả định thống kê là đúng.
- Với phân tích thật, cần xác minh randomization, cluster, repeated observations, stratification, covariate adjustment, missingness và estimator phù hợp.
- CI có thể khác nếu dùng score/Newcombe hoặc mô hình logistic; phải ghi đúng method đã dùng.
- Code dùng aggregate counts; không thay thế data lineage và source QA.
- Ngưỡng +0,30 pp trong ví dụ là **tolerance giả định đã pre-specify**, không phải ngưỡng mặc định cho mọi sản phẩm.


## 17. Cùng một bộ bằng chứng, ba cách kể hoàn chỉnh

Đây là phần quan trọng nhất: không viết ba phiên bản độc lập rồi để chúng dần khác nhau. Hãy tạo một **evidence ledger** duy nhất, sau đó thay đổi cách đặt vấn đề và độ sâu.

### 17.1. Câu chuyện cho lãnh đạo

**Headline:** “Booking tăng 1,50 pp, nhưng cancellation guardrail vượt ngưỡng — chưa rollout rộng.”

**Mở đầu:** “Thử nghiệm hiển thị tổng chi phí sớm hơn có tín hiệu tích cực ở booking, nhưng đồng thời tăng tỷ lệ người dùng có booking bị hủy. Chúng tôi đề nghị giữ nguyên phạm vi hiện tại, xác minh nguyên nhân hủy và kiểm tra economics trước khi mở rộng.”

**Bằng chứng cần giữ:** 10,0% →11,5% booking trong 7 ngày; +1,50 pp; +15% tương đối; CI xấp xỉ +0,29 đến +2,71 pp; cancellation-affected users 0,80% →1,26%, +0,46 pp; tolerance giả định +0,30 pp.

**Quyết định yêu cầu:** “Phê duyệt một chu kỳ điều tra và thiết kế thử nghiệm tiếp theo; chưa phê duyệt rollout rộng.”

Không cần mở đầu bằng SQL join, event names, tokenizer hoặc subgroup tables. Những chi tiết đó vẫn phải sẵn có nếu người nghe hỏi về độ tin cậy.

### 17.2. Câu chuyện cho nhóm nghiệp vụ

**Headline:** “Tính năng mới giúp nhiều khách hoàn tất booking hơn, nhưng cần xác minh các trường hợp hủy trước khi đưa vào vận hành rộng.”

“Trong thử nghiệm, booking conversion tăng 1,50 điểm phần trăm. Đồng thời, tỷ lệ users có ít nhất một booking bị hủy trên tổng người được phân nhóm tăng 0,46 điểm phần trăm. Chúng ta chưa biết hủy tăng do phí thực tế, inventory, kỳ vọng, quy trình hay một nguyên nhân khác.”

| Nhóm | Bằng chứng cần xem | Hành động |
| --- | --- | --- |
| Product UX | Người dùng hiểu fee breakdown? | Review hành trình và usability |
| Pricing/Finance | Displayed fee có khớp final fee? | Đối soát các thành phần giá |
| Operations | Cancellation reason/stage | Phân loại lý do và xác minh |
| Support | Contact themes và volume | Kiểm tra câu hỏi về giá/hủy |
| Analytics | Assignment, events, finality | QA source và báo cáo |
| Experimentation | Guardrail tolerance | Chuẩn bị retest |

Đây là owner gợi ý theo chức năng, không phải người cụ thể đã được chỉ định. Mỗi nhóm cần xác nhận deliverable, owner và mốc hoàn thành.

### 17.3. Câu chuyện cho người làm kỹ thuật

**Headline:** “ITT booking RD=+0,015 (Wald 95% CI [0,00286;0,02714]); cancellation-user RD=+0,0046 ([0,00064;0,00856]); pre-specified tolerance +0,003 bị vượt.”

Technical summary cần ghi:
- Unique eligible users randomize 1:1, n=5.000 mỗi arm.
- Primary: ≥1 completed booking trong 7 ngày sau assignment / tất cả assigned users.
- Guardrail: unique assigned users có ≥1 booking canceled trong 7 ngày sau booking / tất cả assigned users.
- Analysis as-of 05/11/2026 09:00 +07, sau 72 giờ source-finality lag.
- ITT, estimator, CI method, source maturity, assignment QA, SRM và contamination.
- Code/version, data snapshot, sensitivity và privacy/access controls.

**Kết luận kỹ thuật:** Effect estimates theo fixture là dương; decision gate vẫn **no broad rollout** do guardrail vượt tolerance. Cần xác minh nguồn và lý do hủy trước khi retest.

### 17.4. So sánh ba phiên bản để phát hiện sai lệch

| Thành phần | Lãnh đạo | Nghiệp vụ | Kỹ thuật |
| --- | --- | --- | --- |
| Primary result | +1,50 pp | 10,0%→11,5% | RD=0,015 |
| Guardrail | +0,46 pp, vượt tolerance | 0,80%→1,26%; cần điều tra | RD=0,0046; CI [0,00064;0,00856] |
| Denominator | Assigned users | Tổng users mỗi arm | Unique eligible assigned users |
| Cửa sổ | 7 ngày | 7 ngày sau assignment | Timestamp/window contract |
| Uncertainty | CI ngắn gọn | Nêu mức chưa chắc | Estimator, SE, CI method |
| Action | Chưa rollout rộng | Audit cancellation/fee/process | Validate source, sensitivity, retest |
| Caveat | Chưa rõ economics | Chưa biết lý do hủy | Wald approximation, assumptions |

Nếu một phiên bản ghi guardrail “không thay đổi” trong khi phiên bản khác ghi +0,46 pp, đó là **mâu thuẫn nội dung cần sửa**, không phải điều chỉnh storytelling.

### 17.5. Bản nói miệng 30 giây, 60 giây và 2 phút

**30 giây:** “Hiển thị tổng phí sớm hơn làm booking conversion tăng 1,50 điểm phần trăm trong thử nghiệm. Nhưng cancellation-affected users cũng tăng 0,46 điểm, vượt ngưỡng giả định. Chúng tôi chưa đề nghị rollout rộng; cần kiểm tra lý do hủy và thử một phiên bản cải tiến.”

**60 giây:** “Chúng tôi thử hiển thị tổng chi phí sớm hơn với 5.000 users mỗi nhóm. Booking trong bảy ngày tăng từ 10,0% lên 11,5%, tức +1,50 điểm phần trăm và CI xấp xỉ +0,29 đến +2,71. Tuy nhiên, tỷ lệ users có ít nhất một booking bị hủy trên tổng nhóm tăng từ 0,80% lên 1,26%, cao hơn tolerance +0,30 đã giả định. Kết quả primary tích cực nhưng chất lượng booking cần xác minh. Đề nghị giữ phạm vi, đối soát fee và cancellation reasons, sau đó quyết định vòng thử nghiệm tiếp theo.”

**2 phút:** Bổ sung thiết kế ITT, maturity, source quality, economics còn thiếu, owner và điều kiện quyết định. Không đọc nguyên appendix.

## 18. Trung thực, công bằng và đạo đức trong kể chuyện dữ liệu

Storytelling có sức thuyết phục vì người nghe thường ghi nhớ một câu chuyện hơn một bảng số. Chính vì vậy, người phân tích phải tránh dùng cấu trúc câu chuyện để tạo niềm tin vượt quá bằng chứng.

### 18.1. Phân biệt fact, interpretation, hypothesis và recommendation

| Loại | Ví dụ | Cách ghi |
| --- | --- | --- |
| **Fact** | Booking conversion 10,0% và 11,5% | “Quan sát trong thử nghiệm...” |
| **Interpretation** | Chênh lệch +1,50 pp theo ITT | “Kết quả cho thấy...” |
| **Hypothesis** | Hủy tăng do khách hiểu rõ phí nhưng thấy không phù hợp | “Một giả thuyết cần kiểm tra...” |
| **Recommendation** | Chưa rollout rộng; audit reasons | “Đề nghị...” |

Không viết hypothesis như fact. Không dùng “vì vậy” để nối hai số liệu nếu mối quan hệ nhân quả chưa được xác lập.

### 18.2. Không cherry-pick chỉ số đẹp

Một câu chuyện phải nêu primary metric và guardrails quan trọng, ghi kết quả xấu có thể thay đổi quyết định, nêu sample/denominator, không chỉ chọn market/segment có uplift cao, phân biệt exploratory và pre-specified, báo missingness và data quality. Nếu nhiều outcome được thử, phải giải thích multiple comparisons hoặc xác định primary/secondary trước.

### 18.3. Tôn trọng người bị ảnh hưởng

- Không dùng ngôn từ quy kết như “khách không thông minh” hoặc “khách không chịu đọc”.
- Không biến một segment thành nhãn tính cách.
- Không tiết lộ text, ID, địa chỉ hoặc hành vi cá nhân khi không cần.
- Dùng aggregate, suppression và phân quyền.
- Phân biệt nhóm có dữ liệu với nhóm không được tracking/không phản hồi.
- Không suy đoán thuộc tính nhạy cảm từ hành vi hoặc lời viết.

Câu chuyện tốt giúp nhóm cải thiện hệ thống; không đổ trách nhiệm cho khách chỉ vì dashboard có một chỉ số xấu.

### 18.4. Nói rõ điều gì chưa biết

Một báo cáo có thể mạnh hơn khi nói: chưa đủ dữ liệu để ước lượng contribution margin; chưa xác định lý do cancellation; segment analysis là exploratory; chưa đánh giá retention dài hạn; CI dùng Wald approximation và cần kiểm tra phương pháp phù hợp trước khi dùng production.

### 18.5. Không biến ước lượng thành lời hứa

Tránh “tính năng này sẽ tăng 15% booking ở mọi thị trường”, “chắc chắn có thêm 75 khách”, “tác động dài hạn đã được chứng minh” hoặc “hoàn vốn trong tháng” khi chưa có bằng chứng. Dùng “relative lift quan sát trong thử nghiệm là 15%”, “chênh lệch count giữa hai arm là 75 users”, “chưa có bằng chứng dài hạn” và “cần economics sau cancellation/refund”.

### 18.6. Accessibility và ngôn ngữ

- Dùng cỡ chữ, độ tương phản và heading dễ đọc.
- Không dựa duy nhất vào màu để phân biệt control/treatment.
- Viết alternative text có ý nghĩa cho chart.
- Định dạng số và ngày nhất quán, ghi timezone.
- Giải thích acronym ở lần đầu.
- Tránh câu dài nhiều mệnh đề.
- Khi dịch, giữ nguyên định nghĩa metric, đơn vị và uncertainty; không đổi “percentage points” thành “percent”.

## 19. Những lỗi kể chuyện làm sai lệch kết luận

| Lỗi | Ví dụ | Hậu quả | Cách sửa |
| --- | --- | --- | --- |
| Bắt đầu bằng chart thay vì decision | 12 biểu đồ không có câu hỏi | Người nghe tự tìm thông điệp | Nêu quyết định trước |
| Headline chỉ là tên metric | “Conversion Rate” | Không biết takeaway | Headline kết luận có phạm vi |
| Chỉ kể primary | Bỏ cancellation guardrail | Quyết định rollout thiếu rủi ro | Đặt guardrail cùng tầng |
| Nhầm pp và % | “Tăng 1,5%” thay vì +1,5 pp | Sai magnitude | Nêu absolute và relative |
| Bỏ denominator | “575 bookings” | Không so được quy mô nhóm | Ghi 575/5.000 |
| Đổi grain | User conversion thành event rate | Sai đối tượng | Metric contract |
| Causal overclaim | “Hiển thị phí làm khách hủy” | Nói nguyên nhân chưa biết | Fact/hypothesis riêng |
| Giấu CI | Chỉ nêu point estimate | Certainty giả | Ghi CI và method |
| Chỉ nói p-value | “p<0,05 nên launch” | Bỏ magnitude/guardrails | Effect + uncertainty + decision |
| Cherry-pick segment | Chọn market có lift cao nhất | Overfit narrative | Pre-specify/label exploratory |
| Chart axis phóng đại | Trục 9,9–10,1% không cảnh báo | Phóng đại chênh | Range minh bạch |
| 3D/dual axis trang trí | Hai trục tạo tương quan giả | Sai liên hệ | Chart đơn giản |
| Jargon không giải thích | “ITT RD positive” | Nghiệp vụ không hiểu | Giải thích phổ thông |
| Quá đơn giản cho kỹ thuật | “Model tốt” | Không tái lập | Appendix đầy đủ |
| Bảng quá dài cho lãnh đạo | 40 metrics cùng cấp | Không ưu tiên | 1–3 KPI và drilldown |
| Recommendation chung chung | “Theo dõi thêm” | Không ai sở hữu | Owner/when/exit criteria |
| Không nêu as-of/maturity | Outcome chưa final | So sánh sai | Snapshot/finality |
| Đổi kết luận giữa deck và memo | Slide no-rollout, email rollout | Mất niềm tin | Evidence ledger duy nhất |
| Hứa ROI chưa đo | Nhân booking với GMV | Overstate value | Nêu economics còn thiếu |
| Đổ lỗi khách | “Khách không đọc phí” | Bias và hành động sai | Điều tra UX/process |
| Lộ dữ liệu nhạy cảm | Screenshot có customer IDs | Privacy exposure | Aggregate/redact |
| Quá chắc với n nhỏ | “Mọi nhóm đều tăng” | Khái quát sai | Sample/CI/caveat |
| Provisional như final | Số chưa mature | Kết luận sai | Source status/as-of |

### 19.1. Kiểm tra câu chuyện bằng “đọc ngược”

1. Recommendation có dựa trên một finding cụ thể không?
2. Finding có được hỗ trợ bởi chart/table?
3. Chart/table có đúng metric contract và denominator?
4. Metric có đúng population, window và as-of?
5. Nguồn có complete, mature và được phép dùng?
6. Phương pháp có hỗ trợ loại kết luận đang nêu?
7. Caveat có xuất hiện trước khi người nghe quyết định?

Nếu một mắt xích không vững, sửa câu chuyện trước khi phát hành.

## 20. Bài tập độc lập: kể một thử nghiệm cho ba nhóm người nhận

*Bộ dữ liệu này độc lập với thử nghiệm hiển thị tổng chi phí ở các phần trước. Không cộng các con số với case xuyên suốt.*

Một nhóm sản phẩm thử nghiệm **bộ lọc tiện ích nâng cao** trong ứng dụng cho thuê. Thời gian giả định 01–14/11/2026; outcomes đã mature và được chốt lúc 27/11/2026 09:00 +07. Randomization theo unique eligible user, hai nhóm có 2.000 users mỗi nhóm. Primary là tỷ lệ user có ít nhất một qualified request trong 7 ngày từ assignment. Guardrail là tỷ lệ assigned users có ít nhất một support contact liên quan đến thao tác lọc trong cùng cửa sổ.

| Metric | Control | Treatment |
| --- | ---: | ---: |
| Assigned users | **2.000** | **2.000** |
| Users tạo ≥1 qualified request | **260** | **300** |
| Users có ≥1 support contact liên quan filter | **70** | **90** |

Giả định phương pháp:
- ITT; denominator là tất cả assigned users.
- Wald CI 95% cho difference of two independent proportions.
- Primary/guardrail đã được xác định trước.
- Guardrail tolerance giả định là mức tăng không quá **+1,50 điểm phần trăm**.
- Không có thông tin về revenue, retention dài hạn hoặc lý do support contact.

**Câu hỏi:**

1. Tính primary rate cho control và treatment.
2. Tính risk difference theo điểm phần trăm.
3. Tính relative lift so control.
4. Tính standard error và 95% CI cho primary difference.
5. CI primary có chứa 0 không? Điều này cho phép nói gì và không cho phép nói gì?
6. Tính support-contact rate của mỗi arm.
7. Tính guardrail difference, SE và 95% CI.
8. Estimate guardrail có vượt tolerance +1,50 pp không? CI cho biết gì về độ bất định?
9. Có đủ căn cứ nói “tính năng chắc chắn tăng requests” không?
10. Đưa ra quyết định sơ bộ: rollout, iterate/retest hay stop? Giải thích.
11. Viết một headline và đoạn 3 câu cho lãnh đạo.
12. Viết action plan 3 dòng cho nghiệp vụ, có owner role và deliverable.
13. Viết technical note 5 dòng cho analyst/engineer, có estimand, denominator, CI và caveat.
14. Nêu hai thông tin còn thiếu cần kiểm tra trước rollout.
15. Nêu một câu không được dùng vì causal overclaim hoặc phóng đại độ chắc chắn.

**Bài tập thêm:** Từ câu thô “Treatment có 300/2.000 users tạo request, control có 260/2.000. Support contact cũng tăng. Chưa có revenue data”, hãy viết:
- Một câu cho lãnh đạo tập trung quyết định.
- Một câu cho nghiệp vụ tập trung quy trình và owner.
- Một câu cho kỹ thuật tập trung metric/uncertainty.

Cả ba câu phải giữ cùng số liệu và không khẳng định nguyên nhân support contact nếu chưa có reason analysis.


## 21. Lời giải bài tập và ba phiên bản thông điệp

### 21.1. Primary outcome

Control:

\[
p_C=\frac{260}{2000}
=\boxed{0,13=13\%}.
\]

Treatment:

\[
p_T=\frac{300}{2000}
=\boxed{0,15=15\%}.
\]

Risk difference:

\[
RD=0,15-0,13
=\boxed{0,02=+2,00\text{ điểm phần trăm}}.
\]

Relative lift so control:

\[
Lift=\frac{0,15-0,13}{0,13}
\approx\boxed{15,38\%}.
\]

Hai cách diễn đạt khác nhau:
- Absolute: +2 điểm phần trăm.
- Relative: +15,38% so với baseline control.

Không thay “+2 pp” bằng “+2%” vì hai đại lượng không giống nhau.

### 21.2. Standard error và CI của primary

\[
SE
=
\sqrt{
\frac{0,15(0,85)}{2000}
+
\frac{0,13(0,87)}{2000}
}.
\]

\[
SE=\sqrt{0,0001203}
\approx\boxed{0,010968}
=\boxed{1,097\text{ điểm phần trăm}}.
\]

95% CI theo Wald:

\[
0,02\pm1,96(0,010968)
\approx[-0,00150;\ 0,04150].
\]

Tương đương:

\[
\boxed{[-0,15;\ +4,15]\text{ điểm phần trăm}}.
\]

Khoảng chứa 0. Với phương pháp xấp xỉ này, dữ liệu **chưa cung cấp bằng chứng đủ rõ rằng primary effect khác 0 ở mức 95% CI**. Không được nói tính năng chắc chắn tăng request. Điều đó cũng không chứng minh effect bằng 0; estimate là +2 pp nhưng uncertainty còn rộng.

### 21.3. Guardrail support contacts

Control:

\[
c_C=\frac{70}{2000}
=\boxed{3,50\%}.
\]

Treatment:

\[
c_T=\frac{90}{2000}
=\boxed{4,50\%}.
\]

Difference:

\[
RD_c=4,50\%-3,50\%
=\boxed{+1,00\text{ điểm phần trăm}}.
\]

SE:

\[
SE_c
=
\sqrt{
\frac{0,035(0,965)}{2000}
+
\frac{0,045(0,955)}{2000}
}
\approx\boxed{0,006195}
=\boxed{0,6195\text{ điểm phần trăm}}.
\]

95% CI:

\[
0,01\pm1,96(0,006195)
\approx[-0,00214;\ 0,02214].
\]

Tức:

\[
\boxed{[-0,21;\ +2,21]\text{ điểm phần trăm}}.
\]

### 21.4. Đọc guardrail đúng với tolerance

- Point estimate +1,00 pp **thấp hơn** tolerance giả định +1,50 pp.
- Nhưng CI mở rộng từ khoảng −0,21 tới +2,21 pp, tức vẫn có những giá trị hợp lý vượt +1,50 pp theo phép xấp xỉ.
- Do đó chưa thể khẳng định guardrail an toàn với mức chắc chắn mong muốn.
- Cần xác minh loại support contact, lý do, mức độ nghiêm trọng và chi phí xử lý.

Một rule rollout thận trọng có thể yêu cầu **upper confidence bound không vượt tolerance**, nếu đã được pre-specify. Với fixture này, điều kiện đó không đạt. Không tự tạo rule sau khi thấy số; bài chỉ giả định point tolerance +1,50 pp để luyện diễn giải.

### 21.5. Quyết định sơ bộ

**Chưa rollout rộng.** Primary estimate dương nhưng CI chứa 0; support contact estimate tăng 1,00 pp và CI còn cho phép mức tăng vượt tolerance. Không có revenue/retention data hoặc reason analysis. Có thể giữ pilot có kiểm soát, thu thập thêm sample, xác minh nguyên nhân support contact và kiểm tra usability trước một retest đã pre-register. Chưa đủ căn cứ để gọi tính năng thành công hoặc thất bại hoàn toàn.

### 21.6. Headline và đoạn 3 câu cho lãnh đạo

**Headline:** “Bộ lọc tiện ích có estimate booking request cao hơn 2 pp, nhưng CI còn chứa 0 và support contacts tăng.”

> “Trong thử nghiệm giả định với 2.000 users mỗi nhóm, tỷ lệ users tạo ít nhất một qualified request tăng từ **13% lên 15%** (+2,00 pp; +15,38% tương đối), nhưng 95% CI xấp xỉ **−0,15 đến +4,15 pp**. Support-contact rate tăng từ **3,50% lên 4,50%** (+1,00 pp), với CI xấp xỉ **−0,21 đến +2,21 pp**, nên chưa đủ chắc chắn để kết luận guardrail an toàn. Đề nghị giữ pilot có kiểm soát, phân tích reason codes/usability và thu thập đủ bằng chứng trước khi quyết định rollout.”

### 21.7. Action plan 3 dòng cho nhóm nghiệp vụ

| Owner role | Deliverable | Mục đích |
| --- | --- | --- |
| **Support Operations** | Phân loại support contacts theo reason, severity và bước hành trình | Xác định contact tăng vì câu hỏi nào |
| **Product UX** | Usability review với người dùng đủ điều kiện | Tìm điểm khó hiểu trong bộ lọc |
| **Experiment owner** | Retest protocol với primary/guardrail và sample size pre-specified | Kiểm chứng hiệu quả trước rollout |

Các owner role là gợi ý; người quản lý dự án phải xác nhận người chịu trách nhiệm và lịch.

### 21.8. Technical note 5 dòng

> “Thử nghiệm randomize unique eligible users, 2.000/arm, phân tích ITT theo assigned-user denominator. Primary outcome là ≥1 qualified request trong 7 ngày; RD treatment−control = +0,020, Wald 95% CI xấp xỉ [−0,00150; 0,04150]. Guardrail là ≥1 support contact liên quan filter trên assigned users; RD=+0,010, Wald 95% CI xấp xỉ [−0,00214; 0,02214]. Primary CI chứa 0 và guardrail upper bound vượt tolerance +0,015; cần reason analysis và sample maturity/QA review. Chưa có revenue/retention evidence; không kết luận causal mechanism từ contact reasons khi chưa xác minh.”

### 21.9. Hai thông tin còn thiếu

Ví dụ:
1. **Support-contact reason/severity:** contact tăng vì người dùng không hiểu bộ lọc, vì bug hay vì tìm được kết quả nhưng có câu hỏi khác?
2. **Business value:** request có chuyển thành booking và contribution margin không; có tăng cancellation hoặc support cost không?

Có thể cần thêm segment effects, data completeness, experiment QA, accessibility và user research.

### 21.10. Những câu không nên dùng

- “Bộ lọc chắc chắn tăng request 15%” — nhầm relative point estimate với kết luận chắc chắn; CI chứa 0.
- “Support tăng 1% nên không đáng kể” — +1 pp là magnitude cụ thể, chưa có đánh giá cost/severity.
- “Khách liên hệ Support vì tính năng khó dùng” — nguyên nhân chưa được phân loại.
- “Không có ý nghĩa thống kê nghĩa là không có tác động” — diễn giải sai CI.
- “Rollout ngay vì treatment có 300 users tạo request” — bỏ control comparison, uncertainty và guardrail.

### 21.11. Ba câu chuyển thể từ cùng một dữ kiện

**Lãnh đạo:** “Bộ lọc có estimate tăng request +2 pp, nhưng CI còn chứa 0 và support contacts tăng; chưa rollout rộng, cần thêm bằng chứng về hiệu quả và chi phí hỗ trợ.”

**Nghiệp vụ:** “Support Operations phân loại contact reasons, Product UX kiểm tra các bước lọc, còn Experiment owner giữ pilot và chuẩn bị retest; hiện chưa có bằng chứng xác nhận nguyên nhân contact tăng.”

**Kỹ thuật:** “ITT RD của qualified-request users là +0,020 (Wald 95% CI [−0,00150;0,04150]); support-contact RD +0,010 (CI [−0,00214;0,02214]); chưa đủ cơ sở xác nhận primary effect và guardrail tolerance.”

Cả ba câu giữ cùng con số, denominator và uncertainty, nhưng chọn hành động phù hợp với vai trò.

## 22. Checklist trước khi phát hành câu chuyện dữ liệu

### A. Audience và quyết định

- [ ] Xác định primary audience và decision owner.
- [ ] Ghi rõ quyết định người nghe cần đưa ra.
- [ ] Biết ai sẽ thực hiện hành động và ai bị ảnh hưởng.
- [ ] Nêu mục tiêu của brief/deck/dashboard.
- [ ] Chọn mức chi tiết phù hợp rủi ro và khả năng đảo ngược.
- [ ] Không giả định mọi người nghe đều có cùng nền tảng thống kê.
- [ ] Có đường dẫn tới methodology cho người cần kiểm tra sâu.

### B. Evidence và tính nhất quán

- [ ] Có evidence ledger duy nhất dùng cho mọi phiên bản.
- [ ] Metric có definition, grain, numerator, denominator, window.
- [ ] Có population, eligibility, exclusions và timezone.
- [ ] Có source as-of, maturity, data quality và version.
- [ ] Counts và rates khớp giữa slide, memo, dashboard và code.
- [ ] Phân biệt point estimate, percentage points và relative lift.
- [ ] Có sample size và CI/method khi cần.
- [ ] Primary và guardrails đều được nêu nếu có thể đổi quyết định.
- [ ] Không cherry-pick metric/segment thuận lợi.
- [ ] Ghi rõ exploratory hay pre-specified analysis.
- [ ] Không cộng các bộ dữ liệu độc lập.
- [ ] Đã đọc ngược từ recommendation về source.

### C. Story arc và ngôn ngữ

- [ ] Bối cảnh và tension được nêu ngắn gọn.
- [ ] Headline nói kết luận, không chỉ tên chart.
- [ ] Mỗi slide có một thông điệp chính.
- [ ] Có câu “so what?” sau chart quan trọng.
- [ ] Fact, interpretation, hypothesis và recommendation được tách.
- [ ] Giải thích jargon ở lần đầu.
- [ ] Câu ngắn, chủ động, không đổ lỗi.
- [ ] Không dùng certainty cao hơn bằng chứng.
- [ ] Không biến estimate thành lời hứa.
- [ ] Các phiên bản cho ba audience không mâu thuẫn.

### D. Chart và thiết kế

- [ ] Chart phù hợp câu hỏi so sánh/xu hướng/phân phối/cơ cấu.
- [ ] Axis, units, baseline và date window rõ.
- [ ] CI/uncertainty có vị trí dễ thấy.
- [ ] Guardrail không bị thu nhỏ hoặc giấu trong footer.
- [ ] Màu control/treatment nhất quán.
- [ ] Không dùng màu làm tín hiệu duy nhất.
- [ ] Không 3D/dual-axis/trục cắt gây hiểu nhầm.
- [ ] Có annotations về release, campaign hoặc source issue.
- [ ] Chart có alternative text/accessible labels.
- [ ] Caveat nằm cạnh kết luận bị ảnh hưởng.

### E. Khuyến nghị và vận hành

- [ ] Recommendation có action cụ thể.
- [ ] Có owner role/người chịu trách nhiệm.
- [ ] Có deliverable, deadline và exit criteria.
- [ ] Có decision gate và rollback condition.
- [ ] Economics/ROI được đo hoặc gắn nhãn assumption.
- [ ] Có next step nếu evidence chưa đủ.
- [ ] Không hứa ETA chưa được xác nhận.
- [ ] Có plan thông báo khi kết quả được restate.
- [ ] Hành động có guardrails và privacy controls.
- [ ] Có bản nói 30/60/120 giây nếu cần trình bày trực tiếp.

### F. Kỹ thuật và khả năng tái lập

- [ ] Randomization/assignment được kiểm tra khi là thử nghiệm.
- [ ] ITT/denominator đúng contract.
- [ ] Outcome đã mature và source QA pass.
- [ ] Có check SRM, contamination, missingness và leakage.
- [ ] Method/CI estimator được ghi rõ.
- [ ] Code/version/snapshot có thể tái lập.
- [ ] Sensitivity analysis được cung cấp nếu có thể đổi quyết định.
- [ ] Không gọi code chạy thành công là chứng nhận dữ liệu đúng.
- [ ] Technical appendix đủ để reviewer độc lập kiểm tra.
- [ ] Privacy, access và suppression được áp dụng.

### Ghi nhớ

**Lãnh đạo cần quyết định và rủi ro; nhóm nghiệp vụ cần quy trình, phân khúc và owner; người làm kỹ thuật cần định nghĩa, phương pháp và khả năng tái lập.** Ba nhóm có thể đọc ba phiên bản khác nhau của cùng một câu chuyện, nhưng evidence ledger, metric contract, con số, uncertainty và giới hạn kết luận phải giống nhau.

Trong **DATA_ANALYTICS**, một câu chuyện dữ liệu tốt đi từ **câu hỏi kinh doanh → bằng chứng có thể kiểm tra → ý nghĩa trong đúng phạm vi → khuyến nghị có điều kiện → hành động có owner**. Mục tiêu không phải làm cho một kết quả trông hấp dẫn hơn, mà giúp người nghe hiểu điều gì đã biết, điều gì còn chưa biết và quyết định tiếp theo nào có căn cứ.
