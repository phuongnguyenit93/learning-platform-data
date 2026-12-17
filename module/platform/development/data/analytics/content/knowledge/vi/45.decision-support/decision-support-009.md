# Xác định quyết định có thể đảo ngược và nhu cầu thử nghiệm nhỏ

Một đội sản phẩm cân nhắc **đưa nút “Liên hệ” lên vị trí nổi bật hơn** trong trang thông tin chỗ ở. Kỹ sư nói “chỉ cần tắt feature flag là quay lại giao diện cũ”, nên đây có vẻ là quyết định dễ đảo ngược. Nhưng sau khi người dùng đã nhìn thấy nút mới, đã liên hệ hoặc đã tạo yêu cầu hỗ trợ, ta **không thể xóa tác động họ đã trải qua** chỉ bằng một lần tắt flag. Nếu thử nghiệm chỉ trên 1.000 người, kết quả có thể giúp kiểm tra tracking và rủi ro vận hành, nhưng chưa chắc đủ để chứng minh hiệu quả tăng 2 điểm phần trăm.

Bài thuộc chương **Hỗ trợ quyết định** của dịch vụ **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để đánh giá kết quả, kiểm tra giả định, phân tích thử nghiệm, kịch bản và bất định; từ đó đưa ra **khuyến nghị có căn cứ, tương xứng mức độ có thể đảo ngược của quyết định**.

**Mục tiêu:** biết **khi nào có thể thử nhỏ rồi học nhanh**, khi nào cần thiết kế thử nghiệm đủ lực, khi nào chỉ nên thẩm định trước triển khai, và khi nào một hành động **không được phép “thử”** dù công nghệ cho phép rollback.

Toàn bộ sản phẩm, hành động, chi phí, bảng số liệu, thời điểm và kết quả trong bài là **tình huống tổng hợp để học tập**, không phải dữ liệu hoặc chính sách của doanh nghiệp thật. Các tình huống phụ sẽ được đánh dấu riêng; **không cộng** chúng vào mẫu thử nghiệm chính.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Viết một **decision statement** rõ hành động, lựa chọn thay thế, người quyết định và hạn chót.
2. Phân biệt **khả năng đảo ngược về kỹ thuật** với **khả năng hoàn tác tác động tới người dùng, tài chính, pháp lý và dữ liệu**.
3. Lập **reversibility assessment** theo thời gian rollback, chi phí khôi phục, phạm vi ảnh hưởng và hậu quả tồn dư.
4. Nhận diện “**cửa hai chiều**” có thể học bằng thử nghiệm nhỏ và “**cửa một chiều**” cần thẩm định sâu hơn.
5. Phân biệt **prototype, smoke test, A/A, canary, pilot và randomized A/B test** theo mục tiêu chứng cứ.
6. Chốt **estimand, unit of randomization, target population, primary metric, guardrails và time horizon** trước khi thử.
7. Tính và diễn giải **risk difference**, khoảng tin cậy xấp xỉ và sai số do mẫu nhỏ.
8. Biết vì sao **không phát hiện sự cố trong pilot nhỏ không chứng minh an toàn**.
9. Ước lượng **cỡ mẫu/power** khi muốn phát hiện hiệu ứng nhỏ, tránh biến pilot kỹ thuật thành tuyên bố về tác động.
10. Tính **ngưỡng hòa vốn** khi lợi ích và chi phí phụ thuộc hai outcome.
11. Sử dụng **scenario analysis, sensitivity analysis và value of information (VOI)** để cân nhắc có đáng thử hay không.
12. Thiết kế **stop/rollback rule** cho vấn đề an toàn và **analysis checkpoint** cho kết luận thống kê.
13. Nhận diện **SRM, attrition, logging lag, interference, repeated exposure và peeking**.
14. Tạo bảng phân tích ví dụ bằng **Python/pandas/NumPy/SciPy**, base R và SQL minh họa.
15. Đề xuất **go / expand cautiously / iterate / stop / escalate** gắn với chứng cứ và độ đảo ngược.
16. Trình bày một **decision memo** có trách nhiệm, người chịu trách nhiệm, deadline, hậu quả còn lại và giới hạn suy luận.

## 2. “Quyết định” là một hành động, không phải một biểu đồ

Một câu như “Conversion ở giao diện B có vẻ cao hơn” là **nhận xét dữ liệu**. Quyết định thực tế phải nêu **làm gì, cho ai, ở quy mô nào, khi nào, có thể rút lui không**.

Ví dụ decision statement:

> “Có nên mở rộng giao diện B từ pilot lên tất cả người dùng đủ điều kiện trong 4 tuần tới, hay giữ A để chỉnh thông điệp nút trước khi thử tiếp?”

| Thành phần | Quy định minh họa |
| --- | --- |
| **Decision owner** | Người chịu trách nhiệm sản phẩm, có quyền phê duyệt |
| **Alternatives** | Giữ A / thử B quy mô nhỏ / chỉnh B rồi thử lại / mở rộng B có điều kiện |
| **Target population** | Người dùng đủ điều kiện xem trang chi tiết chỗ ở |
| **Decision horizon** | 4 tuần vận hành, xem lại sau mỗi checkpoint được xác định |
| **Primary benefit** | Thêm người dùng có **liên hệ đủ điều kiện** trong 7 ngày |
| **Primary harm** | Tăng người dùng phải liên hệ hỗ trợ và các lỗi hệ thống |
| **Safety constraints** | Không vi phạm quyền riêng tư, không đánh lừa người dùng, không tạo giao dịch sai |
| **Reversal route** | Tắt feature flag, xác minh UI A phục hồi; hỗ trợ sự cố tồn dư |
| **Knowledge gap** | UI B có giúp ích thật và hậu quả hỗ trợ có chấp nhận được không? |

Người phân tích không thay decision owner: nhiệm vụ của **DATA_ANALYTICS** là chỉ ra **điều gì đã quan sát, điều gì chưa biết, hậu quả nếu sai và lựa chọn học thêm hợp lý**.

## 3. Quyết định có thể đảo ngược không phải thuộc tính nhị phân

Từ “reversible” thường gộp ít nhất **sáu chiều** khác nhau:

| Chiều | Câu hỏi cần trả lời | Nếu không đáp ứng |
| --- | --- | --- |
| **Technical rollback** | Có tắt flag/khôi phục bản cũ trong thời gian mục tiêu không? | Rollback có thể gây downtime hoặc lỗi |
| **Data reversibility** | Có khôi phục dữ liệu bị sửa/xóa không, có backup được phép dùng không? | Thay đổi dữ liệu có thể vĩnh viễn |
| **User experience** | Người đã nhận thông báo/đã đưa ra quyết định có được “hoàn tác” không? | Trải nghiệm và mất niềm tin còn tồn tại |
| **Financial/contractual** | Có hoàn tiền, sửa phí hoặc tháo hợp đồng hợp lệ không? | Chi phí bồi hoàn/nghĩa vụ kéo dài |
| **Legal/ethical** | Thử nhỏ có hợp pháp, có chấp thuận, không gây thiệt hại khó sửa không? | Không được dùng pilot để né ràng buộc |
| **Operational recoverability** | Có owner, playbook, giám sát, nguồn lực phục hồi không? | Có nút tắt nhưng không khôi phục kịp |

Một thay đổi **reversible về mã nguồn** có thể **partly irreversible về tác động**. Ví dụ gửi nhầm push notification có thể dừng những lần gửi tiếp theo, nhưng **không thể thu hồi tin đã hiện trên điện thoại**; nếu nội dung vi phạm hoặc lộ thông tin, hậu quả không giảm tương ứng với thời gian tắt flag.

### 3.1. Định nghĩa thao tác được

Trước một pilot, viết:

- **Time to stop new exposure:** mục tiêu, người kích hoạt, dự phòng khi flag system không hoạt động.
- **Time to restore previous behavior:** kiểm tra UI, API, cache, cấu hình và dữ liệu sau rollback.
- **Residual harm:** điều gì còn lại sau rollback và ai chịu trách nhiệm xử lý.
- **Blast radius:** tối đa bao nhiêu người/đơn/tài nguyên có thể bị ảnh hưởng trước khi dừng.
- **Cost of reversal:** giờ kỹ thuật, hỗ trợ, bồi hoàn, ảnh hưởng uy tín và nghĩa vụ còn lại.
- **Uncertainty of rollback:** đã thực hành trong môi trường phù hợp chưa, hay chỉ “tin là sẽ tắt được”?

**Không** đánh dấu “reversible=yes” chỉ vì có một công tắc feature flag. Phải thử và ghi **đường quay về trạng thái an toàn**.

## 4. “Cửa hai chiều” và “cửa một chiều” trong phân tích quyết định

Ẩn dụ hữu ích:

- **Cửa hai chiều:** có thể thử một phiên bản, quan sát đủ nhanh, dừng và sửa với hậu quả tồn dư nhỏ. Ví dụ **đổi vị trí một thành phần giao diện** trên phân khúc hẹp, có flag và đo được outcome.
- **Cửa một chiều:** một khi đi qua, phục hồi nguyên trạng rất khó/đắt hoặc không thể. Ví dụ **cam kết điều khoản tài chính dài hạn**, công bố dữ liệu nhạy cảm, xóa dữ liệu không có phương án backup hợp lệ.

Ẩn dụ này **không phải miễn trừ đánh giá rủi ro**. Một thay đổi giao diện dễ tắt vẫn có thể xâm phạm quyền riêng tư hoặc khiến người dùng thao tác nhầm; một quyết định đắt để đảo ngược có thể được triển khai từng bước nếu có **biện pháp giảm phạm vi và cơ chế thoát hợp pháp**.

### 4.1. Ma trận các loại quyết định

| Quyết định giả định | Đảo ngược kỹ thuật | Tác động tồn dư | Cách học phù hợp |
| --- | --- | --- | --- |
| Thay vị trí nút Liên hệ sau feature flag | **Tương đối cao** nếu đã kiểm thử | Người dùng từng thấy UI B vẫn chịu ảnh hưởng | Canary nhỏ → A/B có kiểm soát |
| Đổi câu mô tả trong màn hình thông tin | **Cao**, nếu không phải cam kết pháp lý | Nội dung đã đọc vẫn để lại kỳ vọng | User research/smoke test, rồi rollout nhỏ |
| Gửi push nhắc lịch cho 10% người dùng | Dừng **lần gửi mới** được | Tin đã gửi không thể thu hồi | Consent, preflight, frequency cap; pilot kỹ thuật cẩn thận |
| Thay mức phí trong hợp đồng đã ký | **Thấp** với nghĩa vụ phát sinh | Hoàn tiền/pháp lý/niềm tin | Legal/finance review, mô phỏng trước |
| Xóa dữ liệu nguồn không thể phục hồi | **Thấp/không** | Mất khả năng audit, tuân thủ | Retention governance/backup hợp lệ; không “thử xóa” |
| Thu thập dữ liệu nhạy cảm mới | Công tắc có thể tắt | Dữ liệu đã thu và quyền của người dùng tồn dư | Privacy review trước; không dùng A/B để bỏ qua consent |

Quyết định “có đáng thử nhỏ không?” xuất phát từ **rủi ro của hành động, mức bất định, chi phí thử và giá trị thông tin**, chứ không xuất phát đơn giản từ việc tính năng có vài dòng code.

## 5. Bốn câu hỏi phân loại trước khi xin triển khai

1. **Nếu sai, hậu quả là gì?** Tổn hại người dùng, dữ liệu, sự tin cậy, tài chính và khả năng phục hồi.
2. **Có thể giới hạn hậu quả trước khi biết mình sai không?** Feature flag, caps, phân khúc, consent, canary và emergency stop.
3. **Một phép thử nhỏ có học được điều cần biết không?** Tracking, lỗi hiếm, hành vi 7 ngày, tác động nhỏ, dị biệt theo segment.
4. **Chi phí chờ hoặc chi phí thử có đáng so với giá trị thông tin không?** Không phải mọi bất định đều cần A/B test.

Một **small test** phù hợp nếu **học được điều quan trọng với chi phí và mức rủi ro được chấp nhận**. Nếu quyết định hoàn toàn có thể đảo ngược với chi phí thấp và tác động không đáng kể, đôi khi **triển khai có giám sát và sửa nhanh** là hợp lý hơn một nghiên cứu dài. Ngược lại, rủi ro pháp lý/an toàn cao **không** được hợp thức hóa chỉ bằng việc thử trên ít người.

### 5.1. Checklist hard constraints trước score ROI

Nếu một lựa chọn **không đáp ứng giới hạn bắt buộc**, không được dùng ROI kỳ vọng cao để bù trừ:

- Quyền riêng tư, đồng ý và mục đích sử dụng dữ liệu.
- Sự an toàn của người dùng và khả năng tiếp cận.
- Tính chính xác giao dịch, nghĩa vụ hợp đồng và quy định hiện hành.
- Quy tắc phân bổ công bằng, tránh rủi ro cho nhóm dễ tổn thương.
- Khả năng rollback thực tế, người có quyền dừng, giám sát.
- Điều kiện đo lường đủ minh bạch để phân biệt lỗi hệ thống với outcome business.

**Hard constraint** khác **guardrail tối ưu hóa**: không có “lợi ích chuyển đổi +3%” nào cho phép bỏ qua sự cố lộ dữ liệu.

## 6. Câu hỏi tốt cho một pilot nhỏ

Một pilot thường trả lời tốt:

- Feature flag có hoạt động và **rollback được trong thời gian mục tiêu** không?
- Tracking assignment/exposure/outcome có đúng không?
- Có lỗi nghiêm trọng, mất dữ liệu, tăng hỗ trợ quá mức hay phản hồi trực tiếp bất lợi không?
- Người dùng có **hiểu giao diện** và luồng cơ bản có vận hành không?
- Có đủ traffic/retention để tổ chức một thử nghiệm lớn hơn không?

Một pilot nhỏ thường **không trả lời tốt**:

- “Chắc chắn có cải thiện **+2 điểm phần trăm**” nếu quá ít quan sát.
- “Không có nguy cơ hiếm **0,1%**” khi chỉ có vài trăm người.
- “Có tác động dài hạn về retention/giá trị khách hàng” nếu chỉ quan sát 1–7 ngày.
- “Tác động đồng đều mọi phân khúc” nếu mỗi phân khúc có vài chục người.
- “Không có thiệt hại không quan sát” nếu chưa kiểm tra missing/coverage.

**Kết luận trọng tâm:** một pilot là **thử nghiệm học tập có câu hỏi cụ thể**. Không được biến mọi quan sát thuận lợi trong pilot thành chứng cứ khẳng định product-market impact.

## 7. Tình huống xuyên suốt: thay vị trí nút “Liên hệ”

Một nền tảng chỗ ở giả định có hai giao diện:

- **A (control):** nút “Liên hệ” ở vị trí hiện tại.
- **B (treatment):** nút “Liên hệ” được đưa lên đầu thẻ thông tin; thông tin và điều kiện liên hệ không thay đổi.

Ý định là giúp người dùng đủ điều kiện **tìm thấy cách liên hệ dễ hơn**. Nhưng B cũng có thể khiến họ **liên hệ khi chưa hiểu thông tin**, tăng yêu cầu hỗ trợ. Việc đổi vị trí nút có thể **tắt bằng flag**, nhưng **các liên hệ/ticket đã tạo không tự biến mất**.

### 7.1. Metric contract

| Thành phần | Quy ước cố định |
| --- | --- |
| **Unit randomization** | Người dùng đủ điều kiện, gắn variant ổn định theo `user_id` |
| **Denominator** | Mọi người dùng **được phân nhóm** A hoặc B, mỗi người **một lần** |
| **Primary outcome** | Có **ít nhất một liên hệ đủ điều kiện trong 7 ngày** sau assignment |
| **Guardrail 1** | Có **ít nhất một yêu cầu hỗ trợ trong 7 ngày** |
| **Guardrail 2** | Lỗi kỹ thuật nặng, giao dịch sai, vi phạm quyền riêng tư — cần dừng ngay |
| **Observation window** | `[assigned_at, assigned_at + 7 ngày)` theo event time |
| **As-of** | Sau khi mọi người dùng hoàn tất cửa sổ 7 ngày và event lag đã được xử lý |
| **Primary estimand** | `\Delta_Q=p_{Q,B}-p_{Q,A}`, chênh lệch xác suất tạo liên hệ đủ điều kiện |
| **Guardrail estimand** | `\Delta_S=p_{S,B}-p_{S,A}`, chênh lệch xác suất cần hỗ trợ |
| **Assignment policy** | A/B ngẫu nhiên đúng 50/50 trong population đủ điều kiện |
| **Primary analysis** | **Intention-to-treat (ITT)**, hai nhóm độc lập |

Một **qualified contact** phải được định nghĩa ở **cấp người dùng**, sau bước lọc spam/bot/bản ghi sai theo quy tắc đã chốt. Một người bấm nút 10 lần vẫn chỉ có **outcome=1** nếu có ít nhất một liên hệ đủ điều kiện. Không được đổi primary metric từ qualified contacts sang **button clicks** chỉ vì click cải thiện rõ hơn.

### 7.2. Maturity và ranh giới ngày

Giả định assignment diễn ra **01–07/10/2026**, kết quả của mỗi người được theo dõi trong đúng **7 ngày**. Phân tích thực hiện khi các cửa sổ đã đủ và nguồn chốt **15/10/2026** (hoặc muộn hơn nếu còn ingest lag), không so người vừa nhận treatment hôm qua với người control đã được quan sát cả tuần.

**Không tự loại** những người không thấy màn hình mới sau assignment khỏi mẫu ITT: họ vẫn thuộc nhóm được phân bổ, và việc không thấy màn hình có thể liên quan đến hành vi/hệ thống sau assignment.

## 8. Bộ số liệu pilot tổng hợp: 500 người mỗi nhóm

Sau khi dữ liệu đủ cửa sổ 7 ngày, bộ pilot giả định có:

| Nhóm | Assigned users | Có ≥1 qualified contact | Có ≥1 support contact |
| --- | ---: | ---: | ---: |
| **A** | **500** | **50** | **15** |
| **B** | **500** | **60** | **24** |
| **Tổng** | **1.000** | **110** | **39** |

**Hai cột outcome có thể chồng lấn người dùng**: một người vừa liên hệ đủ điều kiện vừa hỏi hỗ trợ. Vì vậy `110+39` **không** phải số người dùng duy nhất có bất kỳ outcome; không cộng hai tập để suy số người duy nhất. Các số là **distinct assigned users with outcome**, không phải tổng sự kiện click/ticket.

### 8.1. Các tỷ lệ có cùng mẫu số ITT

\[
\begin{aligned}
\widehat p_{Q,A}&=\frac{50}{500}=\boxed{10\%},\\
\widehat p_{Q,B}&=\frac{60}{500}=\boxed{12\%},\\
\widehat\Delta_Q&=0{,}12-0{,}10
=\boxed{+0{,}02=+2\text{ điểm phần trăm}}.
\end{aligned}
\]

Guardrail:

\[
\begin{aligned}
\widehat p_{S,A}&=\frac{15}{500}=\boxed{3\%},\\
\widehat p_{S,B}&=\frac{24}{500}=\boxed{4{,}8\%},\\
\widehat\Delta_S&=0{,}048-0{,}03
=\boxed{+0{,}018=+1{,}8\text{ điểm phần trăm}}.
\end{aligned}
\]

**Không viết “B tăng 2%” một cách mơ hồ**: +2 **điểm phần trăm** từ 10% lên 12% tương ứng **+20% tương đối** so 10%. Support contact từ 3% lên 4,8% là **+1,8 điểm phần trăm**, tương ứng **+60% tương đối** so 3%.

### 8.2. Đây là các outcome được tạo để tính, không phải bằng chứng tác động thật

Số người A/B và số thành công được đặt **theo kịch bản**, không sinh ra từ một sản phẩm đang chạy. Nếu code sau này mô phỏng phân nhóm ngẫu nhiên để tạo bảng, nó **chỉ tái hiện ước lượng thống kê có điều kiện**, không chứng minh randomization, không tạo ra potential outcomes và không biến ví dụ thành causal experiment thực tế.

## 9. Điều gì làm một thử nghiệm thực sự nhỏ?

“Nhỏ” có nhiều nghĩa khác nhau:

- **Nhỏ về phạm vi:** chỉ 1% người đủ điều kiện, ít phân khúc, ít điểm chạm.
- **Nhỏ về thời gian:** chạy 1–2 ngày, có thể chưa đủ outcome maturation.
- **Nhỏ về chi phí:** ít công kỹ thuật, hỗ trợ và chi phí cơ hội.
- **Nhỏ về rủi ro:** giới hạn hậu quả tối đa và có lối thoát thực tế.
- **Nhỏ về thống kê:** ít đơn vị randomization, khoảng bất định rộng.

**Không đồng nhất chúng.** Một canary 1% người dùng toàn cầu vẫn có thể ảnh hưởng hàng chục nghìn người; một pilot 1.000 người có thể quá nhỏ để phát hiện hiệu ứng +2pp, nhưng quá lớn nếu mỗi phơi nhiễm có thể làm lộ dữ liệu nhạy cảm.

### 9.1. Minimum viable *learning*, không chỉ minimum viable *traffic*

Một pilot đáng làm phải nêu **tín hiệu đủ để cập nhật quyết định**, ví dụ:

| Câu hỏi | Chứng cứ cần | Có thể học từ pilot nhỏ? |
| --- | --- | --- |
| Có thể rollback UI trong thời gian mục tiêu? | Dry-run/canary + audit log | **Thường có** |
| Tracking exposure/qualified contact đúng? | Schema, event QA, A/A, đối soát nguồn | **Có thể** |
| Có lỗi nặng dễ thấy? | Logs, ticket triage, crash guardrail | **Có thể**, nhưng không chứng minh không có lỗi hiếm |
| B làm conversion tăng đúng +2pp? | Cỡ mẫu/power, CI, randomization | **Thường chưa** với 500/nhóm |
| B an toàn với rủi ro 0,1%? | Thiết kế safety phù hợp với rare event | **Không** với chỉ 500 phơi nhiễm |
| Tác động retention 90 ngày? | Cửa sổ chín muồi, follow-up dài | **Không** với 7 ngày |

## 10. Ghi lại **giả thuyết có thể bị bác bỏ** trước thử nghiệm

Một giả thuyết yếu là “B trông tốt hơn”. Một kế hoạch có thể kiểm chứng:

- **H1 (benefit):** B làm tăng xác suất có qualified contact trong 7 ngày; theo A/B hai phía kiểm tra null `\Delta_Q=0` và báo CI.
- **H2 (cost):** B có thể tăng support contact; đo `\Delta_S` và cost-per-user để cân nhắc.
- **H3 (technical):** B có thể tắt ở mức người dùng mới trong mục tiêu **15 phút** khi incident xảy ra; kiểm tra dry-run và giám sát.
- **H4 (data quality):** assignment/metric logging đúng ID, không SRM đáng kể, coverage đủ 7 ngày.

Quy tắc mô phỏng trước:

1. **Data correctness/privacy incident:** dừng ngay/rollback, bất kể p-value.
2. **Pilot guardrail operational pause:** tỷ lệ người B có support contact đạt **≥5%** tại checkpoint **n_B=500** → tạm ngưng mở rộng và điều tra; đây là **ngưỡng quản lý rủi ro đã chốt**, không phải test thống kê chứng minh B gây tăng hỗ trợ.
3. **Business scale-up:** không mở 100% chỉ vì point estimate `\widehat\Delta_Q>0`; cần đủ precision cho lợi ích/hại, xác minh attribution, trade-off và quyết định có trách nhiệm.

Ở bộ số liệu, `24/500=4,8\%<5\%`: **không kích hoạt pause theo ngưỡng số học** nhưng sát giới hạn; điều đó **không chứng minh support an toàn**. Có thể cần điều tra thủ công support tickets nếu loại sự cố quan trọng dù tỷ lệ tổng chưa chạm 5%.

## 11. ITT: phân tích theo phân nhóm ban đầu, không chọn người đã click

Trong thử nghiệm ngẫu nhiên, **intention-to-treat (ITT)** giữ tất cả những người **đã được gán** vào mẫu số, kể cả người không xem giao diện mới hoặc không bấm nút. Lý do: mức độ “đã xem/đã bấm” là hành vi **sau phân nhóm** và có thể bị tác động bởi treatment.

Với nhóm B:

\[
\widehat p_{Q,B}=\frac{
\#\{\text{người assigned B có qualified contact trong 7 ngày}\}
}{
\#\{\text{người assigned B đủ điều kiện}\}
}
=\frac{60}{500}=12\%.
\]

Nếu chỉ giữ “người B đã click” rồi tính tỷ lệ contact, mẫu số sẽ khác và có thể làm **selection bias**. ITT trả lời tác động của chính **chính sách gán B** trong population được randomize, không nhất thiết tác động của một lần exposure hoàn chỉnh.

### 11.1. Khi nào phân tích người thực sự tiếp xúc có ích?

Exposure-based analysis có thể hữu ích để **kiểm tra funnel và UX**, nhưng không tự là causal effect vì treatment ảnh hưởng exposure. Nếu cần causal effect trên nhóm compliers, phải nêu **thiết kế nhận dạng bổ sung**, ví dụ instrumental variables với giả định riêng; không lấy `contact/clickers` làm ước lượng ITT. Báo **assigned, exposed, converted** ở các tầng riêng và ghi rõ mẫu số.

### 11.2. Đơn vị không được tự thay đổi

Phân nhóm ở cấp người dùng, metric tính ở cấp người dùng. Nếu một người truy cập 12 lần, họ vẫn là **một unit assigned**; lấy 12 sessions vào denominator trong khi outcome là người tạo contact sẽ làm sai ước lượng. Nếu quyết định triển khai ở cấp đội/văn phòng, phải randomize/phân tích đúng **cấp cluster**, không tạo độc lập giả từ hàng nghìn events.

## 12. Chênh lệch tỷ lệ và khoảng tin cậy trong pilot

Với hai nhóm độc lập và tỷ lệ ước lượng `\hat p_A,\hat p_B`, sai số chuẩn **Wald độc lập** xấp xỉ:

\[
\boxed{
SE(\widehat\Delta)
=\sqrt{
\frac{\widehat p_A(1-\widehat p_A)}{n_A}
+\frac{\widehat p_B(1-\widehat p_B)}{n_B}
}.
}
\]

Đối với qualified contacts:

\[
\begin{aligned}
SE_Q
&=\sqrt{\frac{0{,}10(0{,}90)}{500}
+\frac{0{,}12(0{,}88)}{500}}\\
&=\sqrt{0{,}0003912}
\approx\boxed{0{,}01978}.
\end{aligned}
\]

Một 95% **Wald CI minh họa**:

\[
\begin{aligned}
\widehat\Delta_Q\pm1{,}96SE_Q
&\approx0{,}02\pm0{,}03877\\
&=\boxed{[-0{,}0188;\ +0{,}0588]}.
\end{aligned}
\]

Diễn đạt **−1,88 tới +5,88 điểm phần trăm** (làm tròn). CI chứa 0, nên 500/người mỗi nhóm **không đủ bằng chứng theo tiêu chuẩn hai phía 5% để khẳng định B làm tăng qualified contacts**. Không được viết “cải thiện chắc chắn 2 điểm phần trăm” chỉ vì point estimate dương.

### 12.1. Khoảng bất định của support guardrail

Tương tự:

\[
\begin{aligned}
SE_S
&=\sqrt{\frac{0{,}03(0{,}97)}{500}
+\frac{0{,}048(0{,}952)}{500}}\\
&=\sqrt{0{,}000149592}
\approx0{,}01223.
\end{aligned}
\]

\[
\boxed{
\mathrm{CI}_{S,95\%}^{Wald}
\approx0{,}018\pm1{,}96(0{,}01223)
\approx[-0{,}0060;\ +0{,}0420].
}
\]

Tức dữ liệu tương thích theo **xấp xỉ** với support B giảm khoảng **0,60pp** hoặc tăng tới khoảng **4,20pp**, cùng nhiều giá trị giữa hai mức. Do đó guardrail point estimate sát 5% **không** chứng minh độ an toàn. Với những tình huống safety-critical, Wald CI có thể chưa đủ, cần thiết kế chuyên biệt.

### 12.2. Hạn chế của Wald ở mẫu nhỏ

Khoảng Wald dễ tính nhưng có thể **coverage kém** với sự kiện hiếm, tỷ lệ gần 0/1 hoặc cỡ mẫu nhỏ. Với quyết định thực, nên cân nhắc **score-based/Newcombe interval, Bayesian interval có prior minh bạch, exact/permutation theo randomization hoặc mô hình phù hợp**, kèm kiểm chứng assumptions. Không chọn CI cho ra kết quả “có ý nghĩa” hơn; nêu rõ method. Hai CI riêng cho primary và guardrail **không** tự là một khoảng tin cậy đồng thời 95% cho lợi ích ròng.

## 13. Tại sao n=500/nhóm khó phát hiện +2pp?

Đặt `p_A=0{,}10` và giả thuyết `p_B=0{,}12`. Với phân bổ cân bằng, alpha hai phía 5% và power mong muốn 80%, công thức xấp xỉ normal cho **mỗi nhóm** là:

\[
n\approx
\frac{
\left[
z_{1-\alpha/2}
\sqrt{2\bar p(1-\bar p)}
+z_{1-\beta}
\sqrt{p_A(1-p_A)+p_B(1-p_B)}
\right]^2
}{
(p_B-p_A)^2
},
\]

với `\bar p=(0{,}10+0{,}12)/2=0{,}11`, `z_{0{,}975}\approx1{,}96` và `z_{0{,}80}\approx0{,}84`.

Thay số:

\[
n\approx
\frac{
\left[
1{,}96\sqrt{2(0{,}11)(0{,}89)}
+0{,}84\sqrt{0{,}10(0{,}90)+0{,}12(0{,}88)}
\right]^2
}{0{,}02^2}
\approx\boxed{3.800\text{–}3.900\text{ người/nhóm}}.
\]

Do đó n=500/nhóm **thấp hơn đáng kể** cỡ mẫu xấp xỉ cần để có power 80% cho hiệu +2pp. Đây là **planning formula**, không phải phân tích power hậu nghiệm từ kết quả pilot và không bảo đảm kết quả ở mọi phân phối.

### 13.1. Nhỏ về rollout không đồng nghĩa đủ power

Nếu mục tiêu pilot là **kiểm tra rollback/tracking/guardrails thường gặp**, 500/nhóm có thể hợp lý theo chi phí và rủi ro chấp nhận được. Nếu mục tiêu là **quyết định đầu tư dựa trên +2pp**, phải tiếp tục thu thập evidence tới cỡ mẫu hợp lý hoặc chấp nhận kết luận chưa chắc chắn.

Không được tiếp tục thu thập theo kiểu **“mỗi ngày xem p, khi p<0,05 thì dừng”** mà không thiết kế kiểm định tuần tự; việc nhìn liên tục và dừng tùy kết quả có thể làm tăng false positive rate.

## 14. Không gặp sự cố hiếm không có nghĩa an toàn

**Ví dụ phụ độc lập**: một loại lỗi nghiêm trọng có xác suất thật `p=0{,}001=0{,}1\%` trên **mỗi người dùng độc lập được tiếp xúc**. Nếu B chỉ có `n=500` người:

\[
P(\text{phát hiện ít nhất một lỗi})
=1-(1-p)^n
=1-0{,}999^{500}
\approx\boxed{39{,}4\%}.
\]

Ngược lại có khoảng **60,6% khả năng không thấy lỗi nào** dù rủi ro thật tồn tại ở mức 0,1%/người. Không được báo “0 incidents trong pilot ⇒ zero risk”.

### 14.1. Cận trên gần đúng khi quan sát 0 sự kiện

Giả sử **500 quan sát Bernoulli độc lập, cùng xác suất và coverage đầy đủ**; nếu có **0 lỗi**, cận trên một phía 95% cho p được tính bằng:

\[
0{,}05=(1-p_{\mathrm{upper}})^{500},
\]

\[
\boxed{
p_{\mathrm{upper}}=1-0{,}05^{1/500}
\approx0{,}00597=0{,}597\%.
}
\]

Quy tắc gần đúng **“3/n”** cho `n=500` là **0,6%**, cao hơn ngưỡng mục tiêu 0,1%. Giả định sự kiện độc lập/đều xác suất có thể không đúng với lỗi cluster theo phiên bản thiết bị hoặc địa bàn, và **logging missing** có thể che lỗi hoàn toàn.

**Kết luận:** pilot nhỏ là công cụ **phát hiện vấn đề phổ biến**, không phải bằng chứng phủ định rủi ro hiếm. Với an toàn, riêng cỡ mẫu chưa đủ: cần đánh giá cơ chế rủi ro, kiểm thử kỹ thuật, giới hạn exposure và phản ứng sự cố.

## 15. Prototype, smoke test, A/A, canary, pilot và A/B giải quyết câu hỏi khác nhau

| Phương pháp | Câu hỏi phù hợp | Điều **không** được suy |
| --- | --- | --- |
| **Prototype/usability test** | Người dùng hiểu nút, ngôn ngữ, luồng thao tác không? | Không ước lượng chắc chắn delta conversion production |
| **Smoke test** | Người dùng có bấm vào một lựa chọn/quan tâm không? | Click không tự bằng qualified contact |
| **A/A** | Randomization, assignment ID, logging, SRM, metric plumbing có ổn không? | A/A đạt không chứng minh hiệu quả B |
| **Canary** | B chạy ổn với blast radius giới hạn? Rollback được không? | Không tự là A/B causal estimate |
| **Pilot** | Một số tín hiệu UX/operational xuất hiện không? | Không tự đủ power cho hiệu nhỏ/rare events |
| **Randomized A/B test** | Hiệu chính sách B so A trên outcome đã chốt? | Không tự hợp lệ nếu interference/attrition/logging sai |
| **Shadow mode** | Pipeline/model B có cho output đúng không, khi chưa tác động người dùng? | Không đo hành vi thay đổi do UI B được hiển thị |

### 15.1. Mục tiêu quyết định quy định công cụ

Nếu câu hỏi là “nút có gây hiểu nhầm?”, một số buổi **usability research** có thể cung cấp bằng chứng định tính nhanh hơn một A/B test thiếu power. Nếu câu hỏi là “có +2pp qualified contact với rủi ro support chấp nhận được?”, cần **randomized test và phân tích đúng mẫu số**. Nếu câu hỏi là “có gây crash?”, canary và logs kỹ thuật có thể phù hợp hơn việc chờ p-value của business metric.

## 16. Thiết kế rollout theo từng cổng rủi ro

Một lộ trình minh họa:

| Giai đoạn | Phạm vi | Điều kiện qua cổng | Ai quyết |
| --- | --- | --- | --- |
| **0. Preflight** | Nội bộ, staging, người kiểm tra | Consent/privacy, metric schema, rollback rehearsal | Tech/privacy/product owners |
| **1. A/A và instrumentation** | Traffic eligible nhỏ, hai nhóm nhìn A | Không SRM đáng kể, không mất log bất thường, funnel khớp | Experiment/data owner |
| **2. Canary B** | 1–2% traffic đã chốt theo mức rủi ro | Không lỗi an toàn, UI đúng, flag stop hoạt động | On-call/product |
| **3. Pilot A/B** | 500 A + 500 B theo kịch bản | Đủ cửa sổ 7 ngày, triage support và QA | Decision owner + analyst |
| **4. Powered A/B** | Đủ mẫu để kiểm tra +2pp nếu an toàn/hợp lý | Primary + guardrail analysis, pre-specified rules | Decision committee |
| **5. Conditional rollout** | 10%→25%→50%→100% nếu được phê duyệt | Theo dõi drift, segment harms, support/capacity | Product/on-call |
| **6. Post-launch review** | Đúng cửa sổ dài hạn | Outcome, chi phí phục hồi, retention, chất lượng | Decision owner |

Đây là **một kế hoạch ví dụ**, không phải khuyến cáo mặc định phải qua đủ sáu mức hay phải mở rộng theo các tỷ lệ đó. Mức rollout và cổng an toàn phụ thuộc **risk classification, eligibility, sample size, khả năng phản ứng và nghĩa vụ bảo vệ người dùng**.

### 16.1. Cổng phải có chủ sở hữu và khả năng *không qua*

Không được viết “triển khai tới 100% nếu trông ổn”. Mỗi cổng cần:

- **Who:** ai nhận cảnh báo, ai có quyền stop/rollback khi owner chính vắng.
- **When:** thời điểm và độ trễ dữ liệu, kể cả ngoài giờ làm việc.
- **Evidence:** report nào, điều kiện completeness nào, phiếu sign-off nào.
- **Decision:** go/hold/reverse/continue learning, có lưu lý do.
- **Fallback:** kịch bản nếu flag service, logging hoặc hệ thống monitor bị lỗi.

## 17. Thiết kế rollback contract thật cụ thể

Với thay đổi nút giao diện B:

| Thành phần | Ví dụ điều khoản trước pilot |
| --- | --- |
| **Stop new exposure** | Feature flag B→OFF, mục tiêu trong **15 phút** sau quyết định |
| **Verify restore** | Kiểm tra người dùng mới nhận UI A trên client/API, kể cả cache |
| **Known residual effects** | Người dùng từng thấy B hoặc gửi liên hệ vẫn còn dấu vết/công việc phát sinh |
| **Data ownership** | Event logs/assignment phải được giữ đúng theo retention/privacy policy |
| **Rollback dry-run** | Đã thử thao tác trên staging/canary trước khi cho người dùng ngoài hệ thống |
| **Emergency authority** | On-call có quyền dừng B khi vi phạm điều kiện safety |
| **Incident follow-up** | Xử lý ticket phát sinh, kiểm tra sai lệch dữ liệu và thông báo nếu cần |
| **Audit record** | Ai bật/tắt, timestamp, phạm vi, lý do, ảnh hưởng |

**Mục tiêu 15 phút chỉ là tiêu chuẩn giả định cần kiểm tra**; chưa có số đo dry-run thì không tuyên bố đã có khả năng khôi phục trong 15 phút. Nếu UI cũ không hoạt động khi tắt flag vì schema mới đã thay, đây không còn là quyết định dễ đảo ngược ở cấp vận hành.

### 17.1. Rollback không được xóa dấu vết thử nghiệm

Khi dừng B, vẫn phải duy trì record assignment/outcome/incident theo retention và access đúng chính sách để:

- Biết ai đã tiếp xúc và có cần hỗ trợ tiếp không.
- Không nhầm số liệu sau rollback vào cohort B.
- Đánh giá root cause mà không sửa lịch sử theo kết quả mong muốn.
- Phục vụ audit/điều tra hợp lệ.

Không giữ dữ liệu nhạy cảm vượt mục đích/chính sách chỉ vì “muốn phân tích thêm”.

## 18. Early-stop cho harm khác early-win cho benefit

Hai nguyên tắc phải tách:

1. **Safety stop bất cứ lúc nào** khi có bằng chứng thực chất về lỗi nghiêm trọng: lộ thông tin, giao dịch sai, không thể hoàn tác hành vi gây hại. Không đợi tới 500 người hay p<0,05 mới bảo vệ người dùng.
2. **Statistical inference cho benefit** có checkpoint và quy tắc trước: không peeking đến khi thấy ý nghĩa thống kê rồi tự dừng, trừ khi thiết kế sử dụng **group sequential/alpha spending/always-valid inference** phù hợp.

Một guardrail “B support rate ≥5% tại nB=500” là **risk management rule** được định nghĩa cho checkpoint cụ thể, **không** phải kết luận thống kê B kém hơn A với false positive rate 5%. Nếu liên tục xem tỷ lệ này và dừng khi vượt 5% ở bất kỳ n nhỏ nào, quyết định vận hành vẫn có thể hợp lệ nếu ngưỡng được thiết kế như safety policy, nhưng không được quảng bá đó là một phép kiểm định có alpha đã kiểm soát.

### 18.1. Khác biệt between-day và within-day

Một sự cố thanh toán trong 15 phút có thể đòi stop ngay dù số người ít. Một biến động support từ 3% lên 5% trong 100 người đầu có thể do noise và cần **triage, tách mức độ sự cố, coverage**, không nhất thiết tự đóng hết nếu policy cho phép. Decision owner phải chọn **risk tolerance** trước khi trial, ghi rõ đâu là **hard harm trigger**, đâu là **soft investigation trigger**.

## 19. A/A, SRM và chất lượng ngẫu nhiên hóa

Trong A/B 50/50, ta quan sát đúng **500 A/500 B** theo kịch bản. Đây là **counts phù hợp tỷ lệ kỳ vọng**, nhưng không tự chứng minh phân bổ không lỗi. Nếu thực tế 420/580, cần điều tra **sample ratio mismatch (SRM)**, eligibility, identity, log duplication, drift trong assignment, bot filters hoặc cookie policy.

Một A/A test giúp kiểm tra:

- Randomization theo **stable user ID** và sticky assignment.
- Cohort entry không khác nhau do treatment thay đổi điều kiện đủ.
- Phân bổ không lệch có hệ thống theo vùng, thiết bị, campaign.
- Logging event/metric ở A/A tương đương, không có missing group-specific.
- Guardrail có khả năng đo cho cả hai nhóm.

### 19.1. Ví dụ kiểm tra số đếm A/B

Với n=1.000 và phân bổ 50/50, một **chi-square goodness-of-fit** trên 500/500 có statistic 0. Nhưng statistic 0 chỉ xác nhận **tỷ lệ đếm cuối cùng**, không bảo đảm identity, timing hoặc covariates được cân bằng. Trong production, nếu có SRM rõ, nên **dừng diễn giải business result**, tìm nguyên nhân trước khi tin p-value outcome.

### 19.2. Không tùy tiện loại người sau assignment

Nếu treatment B gây crash khiến 30 người không hoàn tất event logging, rồi analytics bỏ 30 người ấy khỏi denominator B, ước lượng sẽ **biến sai lệch của treatment thành hiệu quả ảo**. Cần audit **assignment log không phụ thuộc treatment**, theo dõi missing outcomes, khác biệt data coverage, và sensitivity cho attrition.

## 20. Khi nào không cần thử nghiệm nhỏ?

Không có quy tắc “mọi quyết định đều cần A/B”. Một vài trường hợp:

| Tình huống | Vì sao không nhất thiết A/B nhỏ | Hành động hợp lý |
| --- | --- | --- |
| Sửa lỗi tính tổng sai đã xác nhận theo spec | Không có trade-off hợp lệ về việc cố ý để phép tính sai | Unit/integration/regression tests và rollout an toàn |
| Thay màu một icon nhỏ, rollback tức thì, hầu như không rủi ro | Experiment overhead có thể lớn hơn value of learning | Design review, triển khai có monitor |
| Thay hợp đồng có nghĩa vụ pháp lý | Pilot trên vài khách không hợp thức hóa điều khoản sai | Legal/finance sign-off, sensitivity modeling |
| Xóa dữ liệu nhạy cảm trái retention policy | Không thể coi vi phạm policy là nhánh thử nghiệm | Governance và kiểm chứng tuân thủ |
| Ra mắt tính năng đã được cam kết theo chuẩn accessibility | Không nên thử “bỏ qua khả năng tiếp cận” | Conformance testing và user research phù hợp |
| Test nhỏ không đủ power nhưng quyết định có hạn chót sát | Pilot có thể không giảm bất định kịp | Scenario/VOI, giới hạn rollout, chấp nhận hoặc hoãn |

**Giá trị của thông tin phải vượt chi phí thử**, bao gồm cả **thời gian chậm ra quyết định** và chi phí gây hại do phơi nhiễm. Một quyết định có rủi ro thấp đôi khi nên **act–measure–adjust**; một quyết định có rủi ro cao đôi khi cần **design review/safety test**, không chờ bằng chứng tác động conversion.

## 21. Chuyển hai outcome thành giá trị kỳ vọng, không chọn metric thắng đẹp nhất

Trong kịch bản giả định, để định lượng trade-off, một đơn vị ra quyết định đặt:

- **N = 10.000 người đủ điều kiện/tuần** nếu B được mở rộng toàn bộ.
- Mỗi **qualified-contact user tăng thêm** đóng góp **20.000 VND** sau các chi phí trực tiếp đã có trong định nghĩa này, giả định không tính trùng doanh thu tiếp theo.
- Mỗi **support-contact user tăng thêm** tạo chi phí phục vụ trung bình **15.000 VND**. Đây là chi phí **trên mỗi người dùng có ít nhất một yêu cầu hỗ trợ**, tương ứng đúng outcome nhị phân, không phải trên mỗi ticket nếu một người gửi nhiều tickets.
- **Chi phí triển khai/chuẩn bị rollback cố định 2.000.000 VND** cho một cửa sổ quyết định **4 tuần**, chỉ tính **một lần**.

Các khoản này là **assumptions có chủ đích**, không phải giá thị trường hay ước lượng đã kiểm chứng. Chúng giúp người học thực hành tính **net contribution under assumptions**, không biến mỗi qualified contact thành doanh thu chắc chắn.

### 21.1. Giá trị theo ước lượng pilot ở quy mô giả định

Giá trị ròng biến đổi **mỗi người đủ điều kiện**:

\[
g=v_Q\Delta_Q-c_S\Delta_S
=20.000(0{,}02)-15.000(0{,}018)
=\boxed{130\text{ VND/người}}.
\]

Nếu hiệu ứng từ pilot **thực sự ổn định** khi mở rộng:

\[
\begin{aligned}
\text{Qualified contacts tăng/tuần}
&=10.000(0{,}02)=\boxed{200},\\
\text{Support users tăng/tuần}
&=10.000(0{,}018)=\boxed{180},\\
\text{Gross incremental contribution}
&=200(20.000)=\boxed{4.000.000\text{ VND}},\\
\text{Incremental support cost}
&=180(15.000)=\boxed{2.700.000\text{ VND}},\\
\text{Net trước chi phí cố định}
&=\boxed{1.300.000\text{ VND/tuần}}.
\end{aligned}
\]

Trong 4 tuần:

\[
\boxed{
4(1.300.000)-2.000.000
=3.200.000\text{ VND}.
}
\]

**Đây là projection từ point estimates với giả định ngoại suy**, không phải expected profit đã được xác minh. Cỡ mẫu pilot nhỏ, CI rộng và người dùng ban đầu có thể khác population đầy đủ; nếu conversion/contact quality thay đổi, số 3,2 triệu có thể sai mạnh, kể cả về dấu.

### 21.2. Không quên chi phí ẩn và thời điểm nhận lợi ích

Các thành phần có thể thiếu: giao dịch không thật sự qualified, hỗ trợ nhiều lượt/ticket, hoàn tiền, mất niềm tin, lỗi vận hành, chi phí opportunity, chi phí giữ log/triage, discounting khi lợi ích đến muộn và cannibalization của luồng liên hệ khác. Nếu các thành phần quan trọng chưa có, báo **“partial contribution model”** chứ không gọi lợi nhuận ròng toàn doanh nghiệp.

## 22. Ngưỡng hòa vốn giúp biến dữ liệu thành tiêu chí quyết định

Cho `H=4` tuần và chi phí cố định `C=2.000.000` VND, giá trị theo hai chênh lệch xác suất:

\[
\boxed{
V(H)=HN(v_Q\Delta_Q-c_S\Delta_S)-C.
}
\]

Điều kiện `V(H)>0`:

\[
\Delta_Q>
\frac{c_S}{v_Q}\Delta_S
+\frac{C}{HNv_Q}.
\]

Thay số:

\[
\begin{aligned}
\Delta_Q&>0{,}75(0{,}018)
+\frac{2.000.000}{4(10.000)(20.000)}\\
&=0{,}0135+0{,}0025\\
&=\boxed{0{,}0160=1{,}60\text{ điểm phần trăm}}.
\end{aligned}
\]

Nếu **support effect thật bằng +1,8pp** và các assumption tài chính đúng, primary effect cần **trên +1,60pp** mới cho giá trị dương sau chi phí cố định 4 tuần. Point estimate **+2pp** chỉ hơn ngưỡng **0,40pp**, trong khi CI primary trải từ **âm tới dương**. Vì vậy kết luận không thể là “đã chứng minh nên mở rộng”.

### 22.1. Break-even không phải “p-value đạt yêu cầu”

Hai tiêu chí khác nhau:

- **Statistical evidence:** mức độ dữ liệu hỗ trợ một khác biệt quan sát theo mô hình và thiết kế.
- **Business decision rule:** lợi ích có đủ lớn sau chi phí/rủi ro/giới hạn bắt buộc để hành động không?

Một hiệu **được ước lượng rất chính xác nhưng nhỏ hơn ngưỡng hòa vốn** có thể không đáng triển khai. Một hiệu có point estimate cao nhưng **CI rất rộng** có thể nên thử tiếp nếu thử thêm an toàn và giá trị thông tin đủ lớn.

## 23. Sensitivity analysis: không dùng một kịch bản thuận lợi duy nhất

Giữ N=10.000/tuần, vQ=20.000 VND và cS=15.000 VND. Thay các **giả định về hiệu thật**:

| Kịch bản `\Delta_Q` | `\Delta_S` | Lợi ích contact/tuần | Chi phí support/tuần | Net biến đổi/tuần |
| --- | --- | ---: | ---: | ---: |
| **0pp** | **+1,8pp** | **0 VND** | **2,7 triệu** | **−2,7 triệu VND** |
| **+1pp** | **+1,8pp** | **2,0 triệu** | **2,7 triệu** | **−0,7 triệu VND** |
| **+2pp** | **+1,8pp** | **4,0 triệu** | **2,7 triệu** | **+1,3 triệu VND** |
| **+3pp** | **+1,8pp** | **6,0 triệu** | **2,7 triệu** | **+3,3 triệu VND** |
| **+2pp** | **0pp** | **4,0 triệu** | **0** | **+4,0 triệu VND** |
| **+2pp** | **+3pp** | **4,0 triệu** | **4,5 triệu** | **−0,5 triệu VND** |

**Bảng là scenario grid, không phải confidence interval.** Các hàng thể hiện giả định riêng về hai causal/risk differences và chưa cộng chi phí cố định 2 triệu; để tính giá trị 4 tuần, lấy **4×net/tuần−2 triệu**. Không coi một kịch bản giả định là dự báo đã được chứng minh.

### 23.1. Tác động không được chọn độc lập tùy tiện khi ước lượng rủi ro

Trong dữ liệu thật, `\Delta_Q` và `\Delta_S` có thể **tương quan**: người liên hệ nhiều hơn cũng dễ liên hệ hỗ trợ hơn. Nếu muốn tính **probability of negative profit** cần joint uncertainty model/paired bootstrap theo người dùng hoặc mô hình phù hợp, không ghép hai cận CI riêng rồi tuyên bố đó là “95% CI lợi nhuận” một cách máy móc.

## 24. Giá trị thông tin: thử nghiệm đáng làm nếu có thể thay đổi hành động

**Value of information (VOI)** trả lời: “Nếu học thêm, khả năng chọn đúng hành động cải thiện giá trị kỳ vọng đến đâu?” Nó không bằng “lượng thông tin thống kê” thuần túy hay số lượng event trong bảng.

Tối thiểu phải có:

1. **Decision options:** làm gì sau khi nhận tín hiệu? Launch, không launch, hay chỉnh rồi thử tiếp?
2. **Uncertain states:** thế giới có lợi hay có hại, với mức độ tin tưởng hiện tại?
3. **Payoffs/losses:** giá trị tương đối của từng hành động trong từng trạng thái.
4. **Quality of test signal:** khi nào test báo tốt/sai, bao lâu có kết quả?
5. **Cost of testing:** tiền, thời gian, cơ hội, risk exposure và giá trị không thể hoàn tác.

**Không thể có VOI có ý nghĩa nếu một kết quả thử không làm thay đổi bất kỳ quyết định nào.** Khi decision owner đã bị buộc phải triển khai bất kể dữ liệu, test không còn phục vụ decision support theo đúng nghĩa, trừ khi nó giúp giới hạn rủi ro/thiết kế rollout.

### 24.1. EVPI và EVSI

- **EVPI** (*expected value of perfect information*): giá trị tối đa khi biết chắc trạng thái bất định trước khi chọn hành động.
- **EVSI** (*expected value of sample information*): giá trị của **tín hiệu thử nghiệm không hoàn hảo**, trước khi trừ chi phí test.

Về khái niệm:

\[
\boxed{
\mathrm{EVPI}
=E[\max_a U(a,\theta)]
-\max_a E[U(a,\theta)].
}
\]

\[
\boxed{
\mathrm{EVSI}
=E_{signal}\left[\max_a E[U(a,\theta)\mid signal]\right]
-\max_a E[U(a,\theta)].
}
\]

Trong một bài toán quyết định thông thường với cùng utility/không xét chi phí thử, `0\le EVSI\le EVPI`. **Test không đáng làm theo tiêu chí giá trị tiền thuần** nếu `EVSI` không vượt tổng **chi phí thực hiện + tổn thất do chậm + risk exposure**; riêng hard constraints có thể loại bỏ lựa chọn từ trước.

## 25. Ví dụ VOI độc lập: thử nghiệm nhỏ có khi không đáng tiền

**Ví dụ phụ độc lập, tuyệt đối không gộp với pilot A/B 500/500 ở trên.** Một quyết định launch có hai trạng thái:

- `H`: launch có lợi, `P(H)=0{,}6`.
- `L`: launch có hại, `P(L)=0{,}4`.

Giá trị (triệu VND, cùng horizon, đã trừ các chi phí kinh doanh trong trạng thái):

| Action | Nếu H | Nếu L |
| --- | ---: | ---: |
| **Launch** | **+12** | **−8** |
| **Không launch** | **0** | **0** |

Không có thông tin bổ sung, kỳ vọng nếu launch:

\[
E[U(\text{launch})]
=0{,}6(12)+0{,}4(-8)
=7{,}2-3{,}2
=\boxed{4{,}0\text{ triệu VND}}.
\]

Không launch có EV=0, nên **launch** có EV lớn hơn nếu chỉ dùng các assumption này và không có hard constraint.

### 25.1. Nếu có thông tin hoàn hảo

Khi biết chắc H thì launch; khi biết L thì không launch:

\[
E[\max_a U(a,\theta)]
=0{,}6(12)+0{,}4(0)
=\boxed{7{,}2\text{ triệu VND}}.
\]

\[
\boxed{\mathrm{EVPI}=7{,}2-4{,}0=3{,}2\text{ triệu VND}.}
\]

Như vậy **không phép thử thông tin nào** dưới cùng utility có thể tạo giá trị thông tin **trước chi phí vượt 3,2 triệu** trong mô hình này.

### 25.2. Giả định test chỉ cho tín hiệu tốt/xấu không hoàn hảo

Giả sử một pilot có hai tín hiệu `+` và `−`:

\[
P(+\mid H)=0{,}75,\qquad
P(+\mid L)=0{,}25.
\]

Nó nhận diện trạng thái H bằng signal+ với tỷ lệ 75% và phát **false positive signal+** ở trạng thái L với tỷ lệ 25%. **Đây là giả định về đặc tính test**, không được suy từ pilot 500/500 ở ví dụ chính.

Xác suất signal:

\[
\begin{aligned}
P(+)&=0{,}6(0{,}75)+0{,}4(0{,}25)\\
&=0{,}45+0{,}10=\boxed{0{,}55},\\
P(-)&=\boxed{0{,}45}.
\end{aligned}
\]

Bayes cho posterior:

\[
P(H\mid+)
=\frac{0{,}6(0{,}75)}{0{,}55}
=\frac{0{,}45}{0{,}55}
=\boxed{\frac9{11}\approx81{,}82\%},
\]

\[
P(H\mid-)
=\frac{0{,}6(0{,}25)}{0{,}45}
=\frac{0{,}15}{0{,}45}
=\boxed{\frac13\approx33{,}33\%}.
\]

Nếu signal **+**, launch có EV:

\[
\frac9{11}(12)+\frac2{11}(-8)
=\frac{92}{11}
\approx\boxed{8{,}36\text{ triệu VND}}.
\]

Nếu signal **−**, launch có EV:

\[
\frac13(12)+\frac23(-8)
=4-\frac{16}{3}
=\boxed{-\frac43\approx-1{,}33\text{ triệu VND}},
\]

nên chọn **không launch** khi tín hiệu âm.

### 25.3. EVSI và chi phí thử

Giá trị kỳ vọng của **policy biết tín hiệu trước khi quyết định**:

\[
0{,}55\left(\frac{92}{11}\right)+0{,}45(0)
=\boxed{4{,}6\text{ triệu VND}}.
\]

\[
\boxed{\mathrm{EVSI}=4{,}6-4{,}0=0{,}6\text{ triệu VND}.}
\]

Nếu pilot tốn **1,0 triệu VND** và chưa xét chi phí cơ hội/rủi ro khác:

\[
\mathrm{Net\ incremental\ test\ value}
=0{,}6-1{,}0
=\boxed{-0{,}4\text{ triệu VND}}.
\]

Vậy **pilot giả định này không đáng tiền** chỉ theo mô hình EVSI/cost, dù EVPI cao hơn. Nếu một phương pháp học khác có cùng chất lượng tín hiệu nhưng tổng chi phí chỉ **0,3 triệu**, net incremental value `0{,}6-0{,}3=\boxed{+0{,}3}` triệu; khi đó **có thể đáng thử** nếu không có hard harm/độ trễ quan trọng.

### 25.4. Ý nghĩa và giới hạn của VOI

Các priors 0,6/0,4, payoffs +12/−8 và đặc tính tín hiệu 75%/25% là **giả định**. Thay đổi chúng có thể đảo kết luận. Trong bài toán thật, cần lấy nguồn hợp lý (pilot cũ, expert elicitation có tài liệu, mô hình kinh tế), phân tích độ nhạy và rủi ro. EVSI không tự bao gồm hậu quả đạo đức/pháp lý không thể quy đổi thành tiền; **hard constraints vẫn ưu tiên**.

## 26. VOI phụ thuộc thời gian và khả năng đảo ngược

Một thử nghiệm có thể tạo EVSI dương **trước chi phí** nhưng vẫn không đáng thực hiện nếu:

- Chờ kết quả 3 tháng khiến mất cơ hội mà thị trường không còn giữ nguyên.
- Kết quả chỉ học được sau khi người dùng đã chịu hậu quả không thể bù.
- Thử nghiệm làm rò rỉ dữ liệu hoặc tạo nghĩa vụ hợp đồng khó khôi phục.
- Không có quyền dừng/thay đổi hành động dù tín hiệu bất lợi.
- Outcome hiếm nên test nhỏ hầu như không thay đổi posterior/decision.

Ngược lại, một **cửa hai chiều** có stop nhanh có thể cho phép *learn while doing*: triển khai có giới hạn, thu thập dữ liệu đủ nhanh, thay đổi chính sách theo checkpoint. Nhưng một quyết định sau khi “đã dùng B” vẫn tạo **exposure effects tồn dư**; không phải phép thử miễn chi phí.

### 26.1. Expected regret như một cách nói khác

**Regret** của một quyết định là chênh giữa giá trị hành động tối ưu nếu biết trạng thái và giá trị hành động đã chọn. Trong ví dụ VOI, nếu launch khi L, regret là **8 triệu**; nếu không launch khi H, regret là **12 triệu**. EVPI=3,2 triệu chính là **expected regret tránh được tối đa** nhờ thông tin hoàn hảo so với hành động có EV tốt nhất hiện tại. Điều này không có nghĩa có thể mua thông tin hoàn hảo với 3,2 triệu.

## 27. Điểm dừng của một pilot phải bám vào loại bằng chứng

Trước pilot, viết ra **decision rule mapping**:

| Bằng chứng | Tình huống | Hành động hợp lý |
| --- | --- | --- |
| Vi phạm privacy/safety hoặc giao dịch sai | Bất kể số lượng, p-value | **STOP/rollback, điều tra, khắc phục** |
| Assignment/metric logging không tin cậy | SRM, dữ liệu thiếu theo nhóm | **HOLD kết luận**, sửa instrumentation |
| Rollback dry-run thất bại | Không trở lại UI A trong mục tiêu | **Không mở rộng**, sửa cơ chế phục hồi |
| UX người dùng không hiểu nút | Interview/usability quan sát có bằng chứng | **ITERATE** thông điệp/giao diện |
| Pilot benefit point dương nhưng CI rộng | +2pp, CI từ âm tới dương | **Không khẳng định** lợi ích; thiết kế thêm |
| Support rate gần hard threshold | 4,8% tại n=500, đối chứng 3% | **Triage**, xét hậu quả, không coi “đạt” như an toàn |
| Đã đủ power, benefit hữu ích, guardrail đạt, constraints thỏa | Nghiên cứu đã định trước | **Cân nhắc staged rollout** |
| VOI của thử nhỏ nhỏ hơn chi phí | Ví dụ phụ EVSI 0,6m < cost1m | **Không chạy pilot đó** nếu không có lợi ích khác |

**Đừng biến ma trận thành máy tự phê duyệt.** Thông tin từ trial có thể giúp thay đổi quyết định, nhưng người phụ trách cần cân nhắc severity, tác động nhóm nhỏ, trách nhiệm pháp lý và giả định chưa quan sát.

## 28. Câu hỏi “có thể đảo ngược” theo từng lớp thời gian

Có ít nhất bốn mốc:

1. **Trước bật B:** có thể dừng hoàn toàn, tác động tới người dùng gần như chưa có.
2. **Trong lúc B bật:** có thể dừng phơi nhiễm mới nhưng phải xử lý những hành động đã phát sinh.
3. **Sau rollback:** khôi phục UI A, nhưng data/contract/ticket và hành vi sau exposure vẫn còn.
4. **Sau khi scale lớn:** số người đã chịu tác động lớn hơn, chi phí bồi hoàn và uy tín tăng, rollback dễ biến thành một dự án riêng.

Phần “reversibility” cần được viết thành **mốc phục hồi và trách nhiệm tồn dư**. Đừng đo bằng một câu “flag off trong 15 phút” nếu hành động B có thể gây **sai giá, sai thông tin hoặc sai quyền truy cập** trong 15 phút đó.

### 28.1. Công thức blast radius sơ bộ

Nếu B được bật cho tỷ lệ `f` trong `N` người dùng đủ điều kiện mỗi ngày, tối đa số người có thể tiếp xúc trong `d` ngày xấp xỉ:

\[
\boxed{E_{\mathrm{exposed}}\approx fNd,}
\]

trong điều kiện các người dùng duy nhất mỗi ngày không lặp nhiều và traffic tương đối ổn định. Với `N=10.000` người/tuần, `f=10\%`, một tuần có thể có khoảng **1.000 người được phân B** — bằng kích thước cả pilot 500/500 chỉ ở một nhóm? Không: pilot có **500 người B**, còn con số 1.000 ở đây là **ước lượng exposure B cho một tuần 10% traffic** nếu triển khai 10% trên 10.000 unique eligible users. Hai mẫu số khác và không được trộn.

Nếu người dùng quay lại nhiều ngày, phải dùng **unique assigned users** thay vì nhân thêm ngày để tránh phóng đại blast radius; nếu vấn đề là **số lần bị hiển thị thông báo**, lại cần một thước đo exposure events khác.

## 29. Giới hạn của quyết định dựa trên một trung bình toàn mẫu

Giả sử toàn bộ pilot có +2pp qualified contact, nhưng:

- Một phân khúc có người dùng lần đầu khó hiểu giao diện.
- Người sử dụng công nghệ hỗ trợ/trình đọc màn hình không truy cập được nút.
- Một khu vực gặp lỗi phân quyền hiếm.
- Một phiên bản app cũ nhận cấu hình không tương thích.

Aggregate delta **có thể che harms ở nhóm nhỏ**. Nhưng đừng giải quyết bằng việc tìm p<0,05 trong hàng trăm subgroup sau khi xem test. Cần:

1. **Pre-specify critical slices** theo rủi ro/khả năng tiếp cận.
2. Có guardrail an toàn cho nhóm cần bảo vệ.
3. Phân biệt kiểm tra **interaction** với nhìn hai p-values subgroup.
4. Báo **sample size/support, uncertainty và missing data** theo slice.
5. Nếu cần, thiết kế thử nghiệm phân tầng hoặc quota đủ quan sát theo nhóm.

Khi số lượng rất nhỏ, **không phát hiện hại** không bằng **không có hại**; phê duyệt safety có thể cần bằng chứng kỹ thuật, accessibility testing và review riêng, không chờ thống kê subgroup.

## 30. Tổng hợp khuyến nghị tạm thời từ pilot giả định

Với dữ liệu 500/500:

- Primary ITT tăng **+2pp** từ 10% lên 12%, nhưng CI Wald 95% minh họa khoảng **−1,88pp đến +5,88pp**: kết luận **chưa đủ chắc chắn về mức lợi ích**.
- Support contact tăng **+1,8pp** từ 3% lên 4,8%; ở checkpoint quy tắc ≥5% tuyệt đối **chưa kích hoạt pause**, nhưng support harm có thể đáng kể và khoảng bất định rộng.
- Point-projection giá trị ròng 4 tuần là **+3,2 triệu VND** dưới giả định đã nêu, nhưng **cận dưới hiệu chính và các kịch bản bất lợi** có thể làm giá trị âm.
- Dễ rollback giao diện **không** hoàn tác các liên hệ/tickets đã tạo hoặc các tác động tới người dùng.
- Pilot có thể hỗ trợ **instrumentation/safety triage**, không đủ để chứng minh hiệu nhỏ hoặc loại trừ rare harms.

**Khuyến nghị có điều kiện trong kịch bản:** **không mở B lên 100% chỉ từ pilot này**. Trước tiên xác minh dữ liệu ITT, kiểm tra từng loại support contact và khả năng rollback; có thể chỉnh mức rõ ràng của nút và chuẩn bị một randomized experiment đủ precision với checkpoint/guardrails, **chỉ khi** các hard constraints và risk budget cho phép. Nếu phát hiện harm nghiêm trọng, dừng ngay; nếu VOI của test tiếp theo thấp hơn chi phí hoặc không còn quyết định có thể thay đổi, không nên test chỉ vì muốn thêm dashboard.

## 31. Python/pandas: dựng bảng người dùng tổng hợp theo unit ITT

Ví dụ sau tạo **1.000 bản ghi giả lập** để người học thực hành data grain, phân nhóm A/B, outcome 7 ngày và kiểm tra sample size. **Các số outcome được đặt trước theo kịch bản** (50/60 qualified, 15/24 support), không được sinh từ một cơ chế causal/potential outcomes thật.

~~~python
import numpy as np
import pandas as pd
from scipy import stats

SEED = 2026
rng = np.random.default_rng(SEED)
N_PER_ARM = 500
TOTAL_USERS = 2*N_PER_ARM

users = pd.DataFrame({
    "user_id": np.arange(1, TOTAL_USERS+1),
    # Ngẫu nhiên thứ tự nhãn, nhưng cân bằng đúng 500/500.
    "variant": rng.permutation(
        np.repeat(["A", "B"], N_PER_ARM)
    ),
    "assigned_at": (
        pd.Timestamp(
            "2026-10-01", tz="Asia/Ho_Chi_Minh"
        )
        + pd.to_timedelta(
            rng.integers(0, 7, size=TOTAL_USERS),
            unit="D"
        )
    ),
    "eligible": True,
    "source_complete_7d": True,
})
users["qualified_contact_7d"] = 0
users["support_contact_7d"] = 0

# Đặt số người có outcome theo BẢNG GIẢ ĐỊNH, có thể overlap.
for arm, count_q, count_support in [
    ("A", 50, 15),
    ("B", 60, 24),
]:
    arm_indices = users.index[
        users["variant"].eq(arm)
    ].to_numpy()
    q_indices = rng.choice(
        arm_indices, size=count_q, replace=False
    )
    s_indices = rng.choice(
        arm_indices, size=count_support, replace=False
    )
    users.loc[q_indices, "qualified_contact_7d"] = 1
    users.loc[s_indices, "support_contact_7d"] = 1

assert users["user_id"].is_unique
assert users["eligible"].all()
assert users["source_complete_7d"].all()
assert set(users["variant"]) == {"A", "B"}
assert users["variant"].value_counts().to_dict() == {
    "A": 500, "B": 500
}

summary = (
    users.groupby("variant")
    .agg(
        assigned_users=("user_id", "nunique"),
        qualified_users=("qualified_contact_7d", "sum"),
        support_users=("support_contact_7d", "sum"),
    )
    .sort_index()
)
assert summary.loc["A"].tolist() == [500, 50, 15]
assert summary.loc["B"].tolist() == [500, 60, 24]
print(summary)
~~~

**Quan trọng:** biến `source_complete_7d=True` được **đặt như giả định** của dataset tổng hợp, không phải kết quả audit. Trong dữ liệu thật, field này cần được xác minh từ `assigned_at`, event-time watermark, backfill, nguồn outcome và thời gian trễ của log; nếu không đủ, không được tuyên bố outcome complete.

### 31.1. Phân bổ giả lập và ngẫu nhiên hóa thực tế

Trong code, `rng.permutation` tạo nhãn A/B xáo trộn cân bằng. Điều đó giúp kiểm tra ví dụ tính toán, **không thay thế** một thực nghiệm thật có service assignment, stable ID, eligibility, exposure và kiểm soát interference. Việc code tự chọn chính xác 50/60 thành công sau khi gán nhóm là **cách dựng bảng synthetic counts**, không mô phỏng một effect thật đã được nhận dạng nhân quả.

### 31.2. Dữ liệu thiếu không được ép 0

Nếu người B không có event qualified-contact vì logging bị mất, `0` sẽ bị hiểu nhầm là “không chuyển đổi”. Trong sản phẩm thực, cần phân biệt **verified no outcome** với **unknown because missing source**. Một cách tiếp cận là giữ `NA`/status `UNKNOWN_COVERAGE` và chặn phân tích cho tới khi có chính sách attrition/missingness minh bạch.

## 32. Python: effect size, CI và cỡ mẫu kế hoạch

Từ các counts nguyên, tính tỷ lệ/SE/CI bằng một hàm rõ thứ tự **B−A**:

~~~python
def wald_risk_difference(
    successes_b, total_b,
    successes_a, total_a,
    z_crit=1.96
):
    if total_a <= 0 or total_b <= 0:
        raise ValueError("Sample size phải dương.")
    if not (0 <= successes_a <= total_a):
        raise ValueError("A successes không hợp lệ.")
    if not (0 <= successes_b <= total_b):
        raise ValueError("B successes không hợp lệ.")
    p_a = successes_a/total_a
    p_b = successes_b/total_b
    delta = p_b-p_a
    se = np.sqrt(
        p_a*(1-p_a)/total_a
        + p_b*(1-p_b)/total_b
    )
    return {
        "p_A": float(p_a), "p_B": float(p_b),
        "delta_B_minus_A": float(delta),
        "SE_Wald": float(se),
        "CI_low": float(delta-z_crit*se),
        "CI_high": float(delta+z_crit*se),
    }

primary = wald_risk_difference(
    successes_b=60, total_b=500,
    successes_a=50, total_a=500
)
support = wald_risk_difference(
    successes_b=24, total_b=500,
    successes_a=15, total_a=500
)

assert np.isclose(primary["p_A"], .10)
assert np.isclose(primary["p_B"], .12)
assert np.isclose(primary["delta_B_minus_A"], .02)
assert np.isclose(primary["SE_Wald"], np.sqrt(.0003912))
assert -.019 < primary["CI_low"] < -.018
assert .058 < primary["CI_high"] < .059

assert np.isclose(support["delta_B_minus_A"], .018)
assert np.isclose(support["SE_Wald"], np.sqrt(.000149592))
assert -.007 < support["CI_low"] < -.005
assert .041 < support["CI_high"] < .043

print("Primary qualified contacts:", primary)
print("Support guardrail:", support)
~~~

### 32.1. Ước lượng cỡ mẫu cho +2pp bằng SciPy

~~~python
p_a_plan = .10
p_b_plan = .12
p_bar = (p_a_plan+p_b_plan)/2
effect_plan = p_b_plan-p_a_plan
alpha = .05
power_target = .80

z_alpha = stats.norm.ppf(1-alpha/2)
z_power = stats.norm.ppf(power_target)
numerator = (
    z_alpha*np.sqrt(2*p_bar*(1-p_bar))
    +z_power*np.sqrt(
        p_a_plan*(1-p_a_plan)
        +p_b_plan*(1-p_b_plan)
    )
)**2
n_plan = numerator/effect_plan**2
n_per_group_rounded = int(np.ceil(n_plan))

assert 3800 < n_plan < 3900
print("Approximate n/group for +2pp:", n_plan)
print("Rounded up n/group:", n_per_group_rounded)
~~~

**Hàm planning là xấp xỉ chuẩn**, có thể khác các phần mềm power chính xác hơn do correction/method. Nếu phân bổ không 50/50, user clustering, eligibility leakage hoặc phải hiệu chỉnh multiple comparisons, cần thiết kế lại. Không lấy n=500 rồi nói “power 80%” chỉ vì sample đủ đẹp để hiển thị dashboard.

### 32.2. Sự cố hiếm

~~~python
p_rare = .001
treated_n = 500
prob_observe_at_least_one = 1-(1-p_rare)**treated_n
upper_95_if_zero = 1-.05**(1/treated_n)

assert .39 < prob_observe_at_least_one < .40
assert .0059 < upper_95_if_zero < .0061
print("P(at least one rare event):",
      prob_observe_at_least_one)
print("One-sided 95% bound if zero observed:",
      upper_95_if_zero)
~~~

Không kết luận safety của một sản phẩm chỉ từ công thức Bernoulli nếu rủi ro có **clustering, under-reporting hoặc severity cao**.

## 33. Python: tính hòa vốn, kịch bản và value of information

### 33.1. Business contribution model trên hai delta

~~~python
weekly_eligible = 10_000
value_per_qualified_user = 20_000     # VND
cost_per_support_user = 15_000        # VND
horizon_weeks = 4
one_time_cost = 2_000_000            # VND

delta_q = primary["delta_B_minus_A"]
delta_s = support["delta_B_minus_A"]

weekly_benefit = (
    weekly_eligible*delta_q*value_per_qualified_user
)
weekly_support_cost = (
    weekly_eligible*delta_s*cost_per_support_user
)
weekly_net = weekly_benefit-weekly_support_cost
four_week_value = horizon_weeks*weekly_net-one_time_cost

required_delta_q = (
    (cost_per_support_user/value_per_qualified_user)*delta_s
    +one_time_cost/(
        horizon_weeks*weekly_eligible*value_per_qualified_user
    )
)

assert np.isclose(weekly_benefit, 4_000_000)
assert np.isclose(weekly_support_cost, 2_700_000)
assert np.isclose(weekly_net, 1_300_000)
assert np.isclose(four_week_value, 3_200_000)
assert np.isclose(required_delta_q, .016)

print({
    "weekly_net_VND": weekly_net,
    "four_week_value_VND": four_week_value,
    "break_even_delta_qualified": required_delta_q,
})
~~~

### 33.2. Scenario grid và sensitivity

~~~python
scenarios = pd.DataFrame([
    {"delta_Q": .00, "delta_S": .018},
    {"delta_Q": .01, "delta_S": .018},
    {"delta_Q": .02, "delta_S": .018},
    {"delta_Q": .03, "delta_S": .018},
    {"delta_Q": .02, "delta_S": .000},
    {"delta_Q": .02, "delta_S": .030},
])
scenarios["weekly_net_VND"] = weekly_eligible*(
    scenarios["delta_Q"]*value_per_qualified_user
    -scenarios["delta_S"]*cost_per_support_user
)
scenarios["four_week_net_VND"] = (
    horizon_weeks*scenarios["weekly_net_VND"]
    -one_time_cost
)

assert scenarios["weekly_net_VND"].tolist() == [
    -2_700_000, -700_000, 1_300_000,
    3_300_000, 4_000_000, -500_000
]
print(scenarios)
~~~

Sự thay đổi **dấu** giữa các kịch bản là lý do phải trình bày uncertainty và constraints thay vì chốt bằng một point estimate. Không coi các kịch bản này là các observation độc lập để tính p-value.

### 33.3. Ví dụ VOI riêng biệt (đơn vị triệu VND)

~~~python
# Đây là bài toán phụ, KHÔNG nối với dữ liệu pilot 500/500.
prior_H = .6
prior_L = 1-prior_H
payoff_launch_H = 12.0
payoff_launch_L = -8.0
payoff_no_launch = 0.0

ev_launch_before = (
    prior_H*payoff_launch_H
    +prior_L*payoff_launch_L
)
best_without_info = max(ev_launch_before, payoff_no_launch)
perfect_info_value = (
    prior_H*max(payoff_launch_H, payoff_no_launch)
    +prior_L*max(payoff_launch_L, payoff_no_launch)
)
evpi = perfect_info_value-best_without_info

p_plus_given_H = .75
p_plus_given_L = .25
p_plus = (
    prior_H*p_plus_given_H
    +prior_L*p_plus_given_L
)
p_minus = 1-p_plus
post_H_plus = prior_H*p_plus_given_H/p_plus
post_H_minus = prior_H*(1-p_plus_given_H)/p_minus

ev_launch_plus = (
    post_H_plus*payoff_launch_H
    +(1-post_H_plus)*payoff_launch_L
)
ev_launch_minus = (
    post_H_minus*payoff_launch_H
    +(1-post_H_minus)*payoff_launch_L
)
ev_with_sample_info = (
    p_plus*max(ev_launch_plus, payoff_no_launch)
    +p_minus*max(ev_launch_minus, payoff_no_launch)
)
evsi = ev_with_sample_info-best_without_info
test_cost_million = 1.0
net_incremental_test_value = evsi-test_cost_million

assert np.isclose(ev_launch_before, 4.0)
assert np.isclose(evpi, 3.2)
assert np.isclose(p_plus, .55)
assert np.isclose(post_H_plus, 9/11)
assert np.isclose(post_H_minus, 1/3)
assert np.isclose(ev_launch_plus, 92/11)
assert np.isclose(ev_launch_minus, -4/3)
assert np.isclose(ev_with_sample_info, 4.6)
assert np.isclose(evsi, .6)
assert np.isclose(net_incremental_test_value, -.4)
print({
    "EVPI_million": evpi,
    "EVSI_million": evsi,
    "test_cost_million": test_cost_million,
    "incremental_after_cost_million": net_incremental_test_value,
})
~~~

Trong thực tế, prior và payoffs cần một **nguồn có thể kiểm tra**, không tự đặt cho vừa khớp kết quả mong muốn. Phân tích độ nhạy cho prior/likelihood/cost là phần thiết yếu của decision memo.

## 34. Base R: đối chiếu số liệu pilot và ngưỡng kinh tế

Đoạn base R không cần thư viện ngoài và sử dụng **aggregate ITT counts** giống kịch bản:

~~~r
pilot <- data.frame(
  variant = c("A", "B"),
  assigned = c(500, 500),
  qualified = c(50, 60),
  support = c(15, 24)
)
stopifnot(
  sum(pilot$assigned)==1000,
  sum(pilot$qualified)==110,
  sum(pilot$support)==39
)

diff_wald <- function(success_A, n_A, success_B, n_B) {
  p_A <- success_A/n_A
  p_B <- success_B/n_B
  delta <- p_B-p_A
  se <- sqrt(p_A*(1-p_A)/n_A+p_B*(1-p_B)/n_B)
  c(p_A=p_A, p_B=p_B, delta=delta, se=se,
    low=delta-1.96*se, high=delta+1.96*se)
}
q <- diff_wald(50, 500, 60, 500)
s <- diff_wald(15, 500, 24, 500)

stopifnot(
  abs(q["delta"]-.02)<1e-12,
  abs(q["se"]-sqrt(.0003912))<1e-12,
  q["low"]<0, q["high"]>0,
  abs(s["delta"]-.018)<1e-12,
  abs(s["se"]-sqrt(.000149592))<1e-12
)

weekly_N <- 10000
value_q <- 20000
cost_s <- 15000
weeks <- 4
fixed_cost <- 2000000
net_week <- weekly_N*(q["delta"]*value_q-s["delta"]*cost_s)
projected_4w <- weeks*net_week-fixed_cost
break_even_q <- (cost_s/value_q)*s["delta"]+
  fixed_cost/(weeks*weekly_N*value_q)
stopifnot(
  abs(net_week-1300000)<1e-6,
  abs(projected_4w-3200000)<1e-6,
  abs(break_even_q-.016)<1e-12
)

cat("Primary Wald difference/CI:", q, "\n")
cat("Support Wald difference/CI:", s, "\n")
cat("Scenario projected net VND:", projected_4w, "\n")
cat("Break-even primary delta:", break_even_q, "\n")
~~~

**Không** chạy Welch t-test trên hai hàng aggregate như thể đó là hai quan sát độc lập. Outcome ở đây là **nhị phân cấp người dùng** và bảng aggregate cung cấp successes/trials; tính risk difference và uncertainty tương ứng, với giả định independent Bernoulli/assignment thích hợp.

## 35. PostgreSQL: phép tính self-contained từ bảng aggregate

Đoạn SQL sau là **minh họa PostgreSQL** có thể chạy không cần bảng ngoài; nó tính rate, chênh lệch và projection theo đúng các **giả định synthetic**:

~~~sql
WITH arm_totals(
  variant, assigned_users,
  qualified_users, support_users
) AS (
  VALUES
    ('A', 500, 50, 15),
    ('B', 500, 60, 24)
),
arm_rates AS (
  SELECT
    variant,
    assigned_users,
    qualified_users,
    support_users,
    qualified_users::numeric / NULLIF(assigned_users,0)
      AS p_qualified,
    support_users::numeric / NULLIF(assigned_users,0)
      AS p_support
  FROM arm_totals
),
deltas AS (
  SELECT
    b.p_qualified-a.p_qualified AS delta_q,
    b.p_support-a.p_support AS delta_s,
    a.assigned_users AS n_A,
    b.assigned_users AS n_B
  FROM arm_rates AS a
  CROSS JOIN arm_rates AS b
  WHERE a.variant='A' AND b.variant='B'
)
SELECT
  delta_q, delta_s, n_A, n_B,
  10000*(delta_q*20000-delta_s*15000)
    AS net_VND_per_week,
  4*10000*(delta_q*20000-delta_s*15000)
      -2000000 AS projected_4week_net_VND,
  (15000::numeric/20000)*delta_s
      +2000000::numeric/(4*10000*20000)
    AS min_delta_q_break_even
FROM deltas;
~~~

Đầu ra kỳ vọng: `delta_q=0,02`, `delta_s=0,018`, `net_VND_per_week=1.300.000`, `projected_4week_net_VND=3.200.000` và `min_delta_q_break_even=0,016`. Đây là **kịch bản theo point estimate**, không phải bằng chứng causal lift/ROI của hệ thống thật.

### 35.1. SQL sketch cho ITT trên assignment và event logs thực

**Mẫu cấu trúc giả định**, chỉ có thể chạy khi tồn tại schema tương ứng:

~~~sql
-- experiment_assignments:
-- (experiment_id, user_id, variant, assigned_at, eligible)
-- qualified_contact_events:
-- (user_id, occurred_at, is_qualified)
-- support_contact_events:
-- (user_id, occurred_at)
-- Yêu cầu: assignment đã được audit UNIQUE(user_id, experiment_id),
-- không tự DISTINCT ON để che những conflicting assignments.
WITH eligible_assignments AS (
  SELECT user_id, variant, assigned_at
  FROM experiment_assignments
  WHERE experiment_id = 'ui_contact_position_2026_10'
    AND eligible = TRUE
    AND variant IN ('A','B')
    -- Chỉ lấy users đủ 7-day outcome window và source watermark.
    AND assigned_at < TIMESTAMPTZ '2026-10-08 00:00:00+07'
),
user_outcomes AS (
  SELECT
    a.user_id, a.variant,
    EXISTS (
      SELECT 1 FROM qualified_contact_events q
      WHERE q.user_id=a.user_id
        AND q.is_qualified=TRUE
        AND q.occurred_at>=a.assigned_at
        AND q.occurred_at<a.assigned_at+INTERVAL '7 days'
    ) AS qualified_7d,
    EXISTS (
      SELECT 1 FROM support_contact_events s
      WHERE s.user_id=a.user_id
        AND s.occurred_at>=a.assigned_at
        AND s.occurred_at<a.assigned_at+INTERVAL '7 days'
    ) AS support_7d
  FROM eligible_assignments a
)
SELECT
  variant,
  COUNT(*) AS assigned_users,
  COUNT(*) FILTER (WHERE qualified_7d) AS qualified_users,
  COUNT(*) FILTER (WHERE support_7d) AS support_users
FROM user_outcomes
GROUP BY variant
ORDER BY variant;
~~~

**Giới hạn quan trọng của sketch:** trước khi chạy phải kiểm tra **thật** uniqueness trong assignment table, eligibility từ thời điểm trước treatment, chính sách “source complete” và watermark sau 7 ngày, timezone, bot/spam rules, sự kiện muộn, cross-device identity và liên kết user. Câu `EXISTS` ngăn đếm trùng events cho outcome nhị phân, **nhưng không tự sửa missing events hoặc assignment duplication**. Việc lọc theo ngày cũng phải nhất quán với thời gian nhập dữ liệu thực.

## 36. Data QA trước khi đọc CI hay viết decision memo

| Kiểm tra | Nếu thất bại | Hành động |
| --- | --- | --- |
| **Stable user assignment** | Một người gán cả A và B | Dừng phân tích, điều tra dịch vụ phân bổ |
| **SRM** | Tỷ lệ A/B khác xa thiết kế | Kiểm tra identity/eligibility/assignment logging |
| **Cohort entry** | B thay điều kiện eligible sau treatment | Không đổi denominator theo hành vi hậu nghiệm |
| **Qualified contact definition** | Click bị tính như contact đủ điều kiện | Sửa metric contract, backfill đúng |
| **Support event type** | Ticket nội bộ/duplicate bị tính như người hỏi hỗ trợ | Dedup và lọc đúng scope |
| **7-day maturation** | Một số users chưa đủ follow-up | Chờ mature/ghi pending, không ép 0 |
| **Logging completeness** | B mất event nhiều hơn A | Đánh dấu unknown/attrition, không suy causal lift |
| **Timezone/event-time** | Nhầm ngày assignment và outcome | Chuẩn hóa instant, cửa sổ `[t,t+7d)` |
| **Interference** | Người A nhìn thấy UI B qua shared account | Phân tích contamination/cách randomize lại |
| **Guardrail safety** | Có lỗi giao dịch/privacy/accessibility | STOP, không tối ưu business p-value |
| **Rollback verification** | UI A không khôi phục trên client cũ/cache | HOLD rollout, sửa hạ tầng |
| **Cost assumptions** | Contribution/contact không đo hoặc support cost nhiều lượt | Report scenario, không gọi realized profit |
| **Multiple comparisons** | Chọn subgroup/p-value tốt nhất sau nhiều thử | Pre-register, adjustment và holdout |
| **Decision log** | Không ai ghi lý do/owner/rollback path | Không chuyển cổng khi governance thiếu |

### 36.1. Missing data có thể đảo dấu quyết định

**Ví dụ phụ độc lập:** giả sử còn **20 người B có outcome 7 ngày không biết** nhưng bị tính là 0, trong khi A đầy đủ. Nếu 20 người B bị bỏ khỏi denominator để tính tỷ lệ 60/480=12,5%, đó là **complete-case post-assignment selection**; nếu tính 60/500=12% với missing coi 0, có thể là **lower bound theo assumption cụ thể**, không tự là ITT estimate không sai lệch.

Phải xác định missing là **assignment log mất**, **outcome tracking mất**, **chưa đủ thời gian** hay **người dùng rời hệ thống**. Có thể làm sensitivity bounds, weighting hoặc thiết kế measurement bổ sung tùy cơ chế thiếu. Không dùng một cách `dropna()` chung để “làm sạch” rồi tiếp tục phân tích như thể không có vấn đề.

## 37. Uncertainty budget và risk budget phải đi cùng nhau

Một quyết định dưới bất định chịu **hai loại ngân sách**:

- **Uncertainty budget:** ta chấp nhận mức nào của sai số ước lượng trước khi hành động? CI rộng bao nhiêu, prior/assumptions đáng tin ra sao, có dữ liệu theo subgroup không?
- **Risk budget:** ta chấp nhận tối đa bao nhiêu người bị ảnh hưởng, mức thiệt hại nào, thời gian phản hồi bao lâu, và ai chịu trách nhiệm khi sai?

Với UI B, nếu việc đảo ngược nhanh và không vi phạm constraints, có thể chấp nhận **một pilot nhỏ không đủ power** để học instrumentation và rủi ro phổ biến. Nhưng nếu hành vi B gây hậu quả không thể thu hồi (ví dụ lộ dữ liệu), **risk budget gần như bằng 0** cho loại lỗi đó: không được “thử rồi xem” dựa trên CI conversion.

### 37.1. Ba dạng thận trọng khác nhau

1. **Risk aversion:** chọn phương án có payoff kỳ vọng thấp hơn chút nhưng giảm xác suất tổn thất lớn; phải nêu loss function/risk tolerance.
2. **Robust optimization:** tìm phương án chịu được một tập assumption/sensitivity hợp lý, không chỉ scenario trung bình.
3. **Precautionary constraint:** không chọn hành động không đáp ứng tiêu chuẩn bảo vệ bắt buộc, bất kể EV tiền dương.

Không dùng một nhãn “bảo thủ” để thay cho phân tích: hãy trình bày cụ thể **hậu quả nếu sai, xác suất chưa biết, khả năng phục hồi và ngưỡng chấp nhận**.

### 37.2. Khi nào giữ A cũng có chi phí?

Không triển khai B có thể làm bỏ lỡ liên hệ đủ điều kiện nếu B thực sự tốt. Đây là **opportunity cost**, một phần của regret. Nhưng “không đổi” thường mang **rủi ro thấp hơn với hệ thống đang chạy ổn**; cần so cùng horizon và metric. Nếu A cũng có vấn đề an toàn, lựa chọn giữ A không tự là “an toàn mặc định”. Decision set phải bao gồm **sửa A, rollback phiên bản trước hoặc dừng luồng** nếu phù hợp.

## 38. Pre-mortem: giả sử thử nghiệm thất bại, điều gì đã xảy ra?

Trước khi mở traffic, nhóm cùng viết một câu: **“Bốn tuần sau chúng ta phải rollback; vì sao?”**. Phương pháp này giúp tìm các điều kiện thất bại trước khi dữ liệu xảy ra.

| Failure mode giả định | Dấu hiệu sớm | Phòng ngừa | Ứng phó |
| --- | --- | --- | --- |
| Người dùng bấm liên hệ nhầm | Support tickets về “không rõ bước tiếp” | UX test, thông điệp rõ | Pause B, sửa nội dung |
| Event qualified contact bị log đôi | Contacts tăng, nguồn downstream không tăng | Dedup ID, metric reconciliation | HOLD inference, sửa log |
| Lỗi cache làm người B thấy UI A | Exposure assignment mismatch | Client/server flag QA | Fix gating, đo contamination |
| UI B che nút cho screen reader | Accessibility reports | Accessibility testing trước pilot | Immediate rollback |
| Một số người B không có follow-up 7d | Outcome lẻ/late, khác thời điểm | Maturity gate, watermark | Pending/unknown, không ép 0 |
| Support contact tăng khi B scale | Pilot quá nhỏ để thấy đúng mức | Guardrail/alert budget, staged rollout | Pause mở rộng, triage |
| Không rollback được trong 15 phút | Feature flag phụ thuộc config/cache | Rehearsal, fallback path | Escalate incident runbook |
| Phiên bản app cũ crash | Slice theo version quá nhỏ | Compatibility tests | Stop B trên version lỗi |
| Giá trị tài chính bị đánh giá quá cao | Contact không thành giao dịch chất lượng | Qualified definition/downstream audit | Sửa assumptions, memo lại |
| Học theo kết quả test liên tục | Thay threshold để “pass” | Pre-registration, audit log | Đánh giá lại trên holdout đúng |

### 38.1. Vì sao pre-mortem có ích cho “reversible”?

Nó buộc nhóm hỏi **hậu quả tồn dư** chứ không chỉ hỏi **có thể tắt code không**. Một feature đã tắt vẫn có ticket cần xử lý, người dùng bị nhầm, dữ liệu sai cần sửa, và chi phí xác minh trách nhiệm. Biện pháp kiểm soát cụ thể giúp biến nhãn “rủi ro thấp” thành **đường hành động kiểm chứng được**.

## 39. Một decision memo ngắn nhưng đủ trách nhiệm

Thay vì viết “B thắng A, p chưa có ý nghĩa” hoặc “chạy thử thêm”, một memo nên có:

| Trường | Nội dung minh họa |
| --- | --- |
| **Decision** | Có nên mở B lên 100% trong bốn tuần? |
| **Options** | Keep A / iterate B / pilot tiếp / powered A/B / staged rollout |
| **Reversibility** | Flag off mục tiêu 15 phút **chưa đồng nghĩa khôi phục user impact** |
| **Evidence** | ITT A/B n=500/500, Q=10%/12%, S=3%/4,8% |
| **Uncertainty** | CI Wald primary khoảng −1,88 tới +5,88pp; support −0,60 tới +4,20pp |
| **Economics** | Point projection +3,2m VND/4 tuần với assumptions đã nêu |
| **Constraints** | Privacy/transaction/accessibility không được vi phạm |
| **Risk** | Support tăng +1,8pp trong mẫu, gần soft checkpoint 5% của B |
| **Recommendation** | **Chưa mở 100%**; QA, triage, sửa B nếu cần, cân nhắc thử đủ mẫu |
| **Next evidence** | Maturity/coverage, kiểm tra nguyên nhân support, power/VOI plan |
| **Owners** | Product decision owner, analytics lead, on-call và QA/privacy owners |
| **Deadline & stop** | Mốc review đã thỏa thuận; stop ngay khi harm nghiêm trọng |

### 39.1. Mẫu memo dạng câu ngắn

> “Trong một pilot giả định 500 người/nhóm, B có tỷ lệ qualified contact 12% so với A 10%, còn support contact 4,8% so với 3%. Hiệu primary +2pp nhưng khoảng tin cậy Wald 95% từ khoảng −1,88 tới +5,88pp, nên chưa chứng minh mức cải thiện dương theo tiêu chuẩn đã chọn. Chi phí support cũng tăng về point estimate và khoảng bất định còn lớn. Mô hình tài chính cho +3,2 triệu VND trên bốn tuần **nếu** hiệu ứng và assumptions giữ nguyên khi scale, nhưng nhiều kịch bản hợp lý có giá trị âm. Dù có thể tắt feature flag, thao tác đã phát sinh và yêu cầu hỗ trợ không tự bị hoàn tác. Chúng tôi khuyến nghị **không mở 100% chỉ dựa trên pilot**, kiểm tra nguồn và các support tickets, xác minh rollback và cân nhắc thử nghiệm đủ precision hoặc chỉnh UX trước khi mở rộng. Quyết định cuối do owner có thẩm quyền đưa ra sau khi các hard constraints và risk budget được đáp ứng.”

Không cần đưa một rừng biểu đồ vào phần mở đầu memo. Gắn **bảng số có mẫu số, link lineage nếu có, assumptions và lựa chọn** mới giúp người chịu trách nhiệm hành động.

### 39.2. Nói về quyền quyết định, không chỉ thuật toán

Đối với quyết định có hậu quả lớn, analytics **không được tự động hóa phê duyệt** từ một “decision score” vô căn cứ. Mô hình có thể hỗ trợ dự đoán và mô phỏng, nhưng **người/phòng ban có thẩm quyền** phải chịu trách nhiệm đối với rollout, privacy, accessibility, financial commitment và hậu quả hồi phục.

## 40. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm tốt hơn |
| --- | --- | --- |
| “Có feature flag ⇒ hoàn toàn đảo ngược” | User impact/ticket đã phát sinh vẫn còn | Đánh giá residual effects và recovery |
| “Tắt B trong 15 phút là đã chứng minh” | Chưa có dry-run/verification | Rehearse và đo rollback |
| “Canary 1% ⇒ ít nguy hiểm” | 1% traffic lớn hoặc severity cao vẫn nguy hiểm | Tính blast radius, hard constraints |
| “Không lỗi hiếm ở 500 người ⇒ an toàn” | Xác suất không thấy lỗi rất cao | Rare-event risk bound và safety review |
| Dùng A/B để thử điều khoản trái nghĩa vụ | Không thể bù hard constraint bằng lift | Legal/privacy review trước |
| Không có owner có quyền stop | Thấy harm nhưng không ai quyết | On-call/authority rõ ràng |
| Chỉ định nghĩa cách bật mà không có cách tắt | Rollback trễ, hậu quả kéo dài | Recovery contract và fallback |
| Gọi pilot nhỏ là A/B đủ power | CI rộng/false negatives | Phân biệt learning goal và inference goal |
| Đổi metric từ contact sang click sau kết quả | Outcome switching/post-hoc selection | Chốt metric contract |
| Tính conversion trên clickers, không all assigned | Post-treatment selection | ITT primary |
| Đếm sessions thay users | Pseudoreplication | Unit randomization và denominator |
| Gán lại variant giữa phiên | Contamination/interference | Sticky assignment |
| Loại B bị crash khỏi denominator | Hides treatment harm | Coverage audit/missingness |
| Không theo dõi đủ 7 ngày | Right-censoring bias | Maturity gate/as-of |
| P-value nhỏ ⇒ ROI dương | Economic threshold có chi phí riêng | Break-even/scenario analysis |
| Point estimate +2pp ⇒ chắc chắn lift +2pp | CI từ âm tới dương | Effect+CI+uncertainty |
| +2pp bị gọi tăng 2% tương đối | Sai đơn vị | Viết +2pp; +20% relative |
| Cộng 110 qualified và 39 support thành unique users | Outcomes có thể overlap | Dedup theo mục đích |
| Dùng lợi ích/contact như doanh thu chắc chắn | Có thể không chuyển thành tiền | Ghi assumptions/downstream |
| Xem B support 4,8% <5% là “đã an toàn” | Chỉ soft checkpoint, bất định lớn | Triage và interval/severity |
| Dừng khi p<0,05 sau nhiều lần xem | Optional stopping | Pre-planned sequential method |
| Chỉ dừng harm khi p<0,05 | Safety decision chậm và sai mục đích | Hard harm stop bất kỳ lúc nào |
| Để sample ratio mismatch rồi tin kết quả | Randomization/eligibility không ổn | SRM investigation |
| Chọn subgroup có lift lớn nhất | Multiplicity/selection bias | Pre-specify/interactions |
| Dùng CI riêng như joint 95% CI profit | Chưa xử lý joint uncertainty | Joint bootstrap/model |
| Không kiểm tra dataset version | Replay không khớp | As-of/source version |
| VOI chỉ tính xác suất mà không có action/payout | Không đo giá trị quyết định | Decision table trước |
| EVSI dương ⇒ thử chắc đáng tiền | Chưa trừ cost/time/risk | EVSI−full test cost |
| EVPI coi là thông tin mua được | EVPI là upper bound lý tưởng | Phân biệt EVSI và thực tế |
| Dùng prior/payoff tự bịa như kết luận thật | VOI đảo chiều theo assumptions | Elicit/document/sensitivity |
| Trộn ví dụ VOI 20-câu với pilot 500/500 | Dữ liệu/estimand khác | Tách scenarios rõ |
| Rollout 100% để “có dữ liệu hơn” khi còn privacy harm | Không có safety gate | Stop/limit first |
| Đổi UI B khi chưa tính accessibility | Có thể gây hại phân khúc nhỏ | Pre-launch conformance |
| Viết “không có khác biệt” khi CI rộng | Insufficient precision ≠ equivalence | CI và equivalence design riêng |
| Không nhắc opportunity cost của trì hoãn | Chỉ nhìn lợi ích khi thắng | Payoff cùng horizon |
| Không lưu lý do quyết định | Khó audit, khó học từ thất bại | Decision log/owner/date |
| Kết luận causal từ bảng aggregate tự tạo | Synthetic counts không phải randomized evidence | Nêu rõ dữ liệu giả và điều kiện nhân quả |

## 41. Bảng đối soát số liệu và điều kiện suy luận

Các số dưới đây cho phép kiểm tra **bằng tay** khi đọc code. Kết quả chỉ đúng trong dữ liệu tổng hợp và theo giả định kèm theo:

| Đại lượng | Kết quả mong đợi | Điều kiện/nhắc nhở |
| --- | ---: | --- |
| Assigned A/B | **500/500** | 1.000 unique users |
| Qualified A/B | **50/60** | Binary 7d, theo ITT |
| Support A/B | **15/24** | Có thể overlap qualified |
| Tổng qualified/support | **110/39** | Không cộng thành unique users |
| Primary rate A/B | **10%/12%** | Same denominator |
| Primary delta B−A | **+2pp** | +20% tương đối từ baseline 10% |
| Support rate A/B | **3%/4,8%** | +60% tương đối từ 3% |
| Support delta B−A | **+1,8pp** | Close to 5% absolute pause checkpoint |
| Primary Wald SE | **√0,0003912≈0,01978** | Approximate two Bernoulli groups |
| Primary Wald CI 95% | **[−1,88pp;+5,88pp]** | Includes 0 |
| Support Wald SE | **√0,000149592≈0,01223** | Approximate |
| Support Wald CI 95% | **[−0,60pp;+4,20pp]** | Includes 0 |
| Pilot guardrail pause at nB500 | **B rate ≥5%** | B=4,8%: không kích hoạt |
| Planning n/nhóm cho +2pp | **≈3.800–3.900** | Alpha5%, power80%, normal approximation |
| Rare event p | **0,1%** | Ví dụ phụ độc lập |
| Detect ≥1 rare event trong 500 | **≈39,4%** | 500 independent exposures |
| Upper bound nếu 0/500 | **≈0,597%** | One-sided95%, independence/coverage |
| Weekly eligible at scale | **10.000** | Assumption, không là data pilot |
| Value/qualified user | **20.000 VND** | Assumption |
| Cost/support user | **15.000 VND** | Assumption |
| Primary increase at full scale | **200 users/tuần** | +2pp ×10.000 |
| Support increase at full scale | **180 users/tuần** | +1,8pp ×10.000 |
| Gross contribution/week | **4,0 triệu VND** | 200×20.000 |
| Incremental support cost/week | **2,7 triệu VND** | 180×15.000 |
| Variable net/week | **+1,3 triệu VND** | Under point effects |
| One-time cost/4w horizon | **2,0 triệu VND** | Trừ một lần |
| Four-week projection | **+3,2 triệu VND** | 4×1,3−2 |
| Break-even primary delta | **>1,60pp** | Giữ ΔS=+1,8pp và horizon4w |
| VOI prior H/L | **0,6 / 0,4** | Tình huống phụ khác |
| VOI payoff launch H/L | **+12 / −8 triệu** | Không trộn 3,2m projection |
| No-info best expected payoff | **+4,0 triệu** | Launch under assumed EV |
| EVPI | **+3,2 triệu** | Perfect information benchmark |
| P(test signal+) | **0,55** | Likelihood assumptions |
| P(H\|signal+) | **9/11≈81,82%** | Bayes |
| P(H\|signal−) | **1/3≈33,33%** | Bayes |
| EV with sample signal | **+4,6 triệu** | Launch if + only |
| EVSI | **+0,6 triệu** | Before test costs |
| Cost of proposed VOI test | **1,0 triệu** | Assumption |
| Net incremental test value | **−0,4 triệu** | Pilot not justified on this criterion |

### 41.1. Ba mức xác nhận khác nhau

**Mức 1 — tính đúng:** 60/500=12%, CI/VOI arithmetic khớp các công thức.

**Mức 2 — inference đúng:** randomization, ITT, outcomes, coverage, giả định independence và phương pháp CI được chứng minh phù hợp; sample đủ để kết luận hay chưa.

**Mức 3 — quyết định tốt:** hard constraints, người có thẩm quyền, khả năng phục hồi, chi phí/benefit thực, VOI và giới hạn rollout được cân nhắc; sự cố được xử lý.

Tính đúng **không** bảo đảm inference đúng; inference đúng **không tự** chứng minh một lựa chọn tốt nếu mất mát khi sai quá lớn. Vì vậy, ở giai đoạn soạn tài liệu này **chưa chạy vòng Content QA chuyên môn**; việc đó thuộc bước kiểm tra sau của quy trình tạo học liệu.

## 42. Bộ bài tập thực hành

Các bài **7–24** lấy số từ **pilot chính**: 500 người A, 500 B; qualified A=50/B=60; support A=15/B=24; observation window 7 ngày; 10.000 người đủ điều kiện/tuần nếu mở toàn bộ; value/qualified user=20.000 VND, cost/support user=15.000 VND, horizon 4 tuần và chi phí cố định 2 triệu. Bài **25–29** dùng **mô hình VOI độc lập**, không gộp với pilot A/B. Với câu tính toán CI, dùng **Wald 1,96** để đối soát số học, không coi đó là chuẩn mặc định cho nghiên cứu thật.

### Bài 1 — Thế nào là có thể đảo ngược?

Một UI có feature flag, tắt trong 15 phút nhưng một số người đã liên hệ nhầm. Hãy phân biệt **technical rollback** và **residual user impact**. Có nên ghi “fully reversible” không?

### Bài 2 — Sáu chiều đảo ngược

Liệt kê ít nhất bốn trong sáu chiều đánh giá reversibility và ví dụ tổn thất còn tồn tại dù code đã quay về cũ.

### Bài 3 — Chọn cách học cho hai quyết định

**Tình huống phụ:** (a) đổi vị trí icon không ảnh hưởng giao dịch, flag đã kiểm thử; (b) sửa điều khoản phí trong hợp đồng đã ký. Với mỗi tình huống, nên dùng rollout nhỏ, design review, legal review hay một thử nghiệm ngẫu nhiên? Vì sao?

### Bài 4 — Thông báo đã gửi

Một đội muốn thử push notification tới 1% người dùng và nói “có thể rollback bằng cách dừng campaign”. Điều gì không thể hoàn tác? Trước khi thử cần những gate nào?

### Bài 5 — Decision statement

Viết một decision statement gồm **alternatives, population, time horizon, owner, objective và cách dừng** cho việc mở rộng B.

### Bài 6 — Chọn câu hỏi pilot

Trong bốn câu: “Có thể rollback trong 15 phút?”, “Event tracking đúng?”, “B tăng đúng +2pp với power80%?”, “Không có lỗi hiếm 0,1%?” — câu nào pilot n=500/nhóm có thể hỗ trợ và câu nào cần bằng chứng khác?

### Bài 7 — Sample size và outcome

Tổng số người được randomize, qualified users và support users là bao nhiêu? Có thể cộng qualified+support thành số người duy nhất không?

### Bài 8 — Primary risk difference

Tính rate qualified A/B, hiệu B−A theo điểm phần trăm và tăng tương đối so A.

### Bài 9 — Guardrail difference

Tính support rates A/B, hiệu điểm phần trăm và tăng tương đối so A. Giải thích vì sao +60% tương đối không đồng nghĩa +60 điểm phần trăm.

### Bài 10 — ITT hay người đã click?

Nếu trong 500 người B chỉ có 200 người bấm nút mới, có được dùng `60/200=30\%` rồi so với `50/500=10\%` như primary causal effect không? Giải thích.

### Bài 11 — Sai số chuẩn qualified difference

Tính `SE_Q` theo hai tỷ lệ 0,10 và 0,12 với nA=nB=500.

### Bài 12 — Qualified CI 95%

Từ `\Delta_Q=0,02` và SE vừa tìm, tính Wald CI95% theo B−A và kết luận mức chắc chắn của hiệu +2pp.

### Bài 13 — Support CI 95%

Tính `SE_S` và Wald CI95% khi A=15/500, B=24/500. Có thể khẳng định B **không làm tăng** hỗ trợ không?

### Bài 14 — Pilot guardrail

Một quy tắc mô phỏng ghi “tạm dừng mở rộng nếu support rate tuyệt đối B **≥5% tại nB=500**”. Với 24 support users B, có kích hoạt không? Kết luận “không kích hoạt” có bằng chứng safety hoàn toàn không?

### Bài 15 — Cỡ mẫu phát hiện +2pp

Với alpha hai phía 5%, power80%, pA=10%, pB=12%, cỡ mẫu xấp xỉ cần ở mỗi nhóm là khoảng bao nhiêu? Vì sao pilot 500/nhóm không tương đương nghiên cứu đủ power?

### Bài 16 — Phát hiện sự cố hiếm

**Ví dụ phụ độc lập:** xác suất lỗi mỗi exposure `p=0,001`, có 500 exposure độc lập. Tính xác suất thấy ít nhất một lỗi và xác suất không thấy lỗi.

### Bài 17 — Zero incidents bound

Nếu quan sát **0 lỗi trên 500 exposure độc lập**, tính cận trên một phía 95% cho xác suất lỗi bằng `1-0,05^{1/500}`. Vì sao kết quả không đủ khẳng định xác suất lỗi dưới 0,1%?

### Bài 18 — SRM

**Ví dụ phụ độc lập:** A/B dự kiến 50/50 trên 1.000 người, nhưng quan sát 420/580. Tính expected counts, Pearson chi-square goodness-of-fit statistic và bước tiếp theo trước khi đọc outcome.

### Bài 19 — Optional stopping và safety

Phân biệt hành động **dừng vì lỗi privacy/giao dịch sai ngay lập tức** với **dừng để tuyên bố B thắng khi p<0,05 sau khi xem nhiều lần**. Vì sao hai trường hợp không nên dùng cùng quy tắc?

### Bài 20 — Giá trị theo point estimates

Nếu scale tới 10.000 người đủ điều kiện/tuần, ước lượng có bao nhiêu người qualified tăng, support tăng; tính gross incremental contribution, incremental support cost và net biến đổi/tuần.

### Bài 21 — Bốn tuần và chi phí cố định

Từ net biến đổi mỗi tuần, tính projected value 4 tuần sau chi phí cố định 2 triệu. Vì sao không nên gọi đó là lợi nhuận đã quan sát?

### Bài 22 — Ngưỡng hòa vốn

Giữ `\Delta_S=0,018`, tìm `\Delta_Q` tối thiểu để giá trị 4 tuần dương. Point estimate +2pp cao hơn ngưỡng bao nhiêu điểm phần trăm?

### Bài 23 — Scenario adverse

Nếu `\Delta_Q=+2pp` nhưng `\Delta_S=+3pp`, net biến đổi/tuần và projected value 4 tuần là bao nhiêu? Có còn dương không?

### Bài 24 — Missing outcomes

**Ví dụ phụ độc lập:** 20 người B có tracking outcome không rõ nhưng bị ghi 0. Tính tỉ lệ `60/500` nếu giữ ITT và `60/480` nếu bỏ 20 người; cách nào tự động đúng? Cần điều tra những cơ chế missing nào?

### Bài 25 — EV không có thông tin mới

**Tình huống VOI độc lập:** `P(H)=0,6`, `P(L)=0,4`, launch payoff +12 triệu khi H/−8 triệu khi L, không launch=0. Tính EV launch và chọn hành động có EV cao hơn **nếu chỉ dựa assumption này**.

### Bài 26 — EVPI

Trong tình huống VOI, tính expected value khi có thông tin hoàn hảo và EVPI.

### Bài 27 — Signal và Bayes

Test có `P(+|H)=0,75`, `P(+|L)=0,25`. Tính `P(+)`, `P(-)`, `P(H|+)` và `P(H|-)`.

### Bài 28 — EVSI

Từ posterior, tính EV của launch khi signal+ và signal−, chọn hành động sau mỗi signal. Suy ra EV with sample information và EVSI **trước chi phí**.

### Bài 29 — Có nên mua test đó?

Nếu test VOI tốn 1 triệu VND, net incremental test value bằng bao nhiêu? Nếu có một test khác chất lượng tín hiệu giả định y hệt nhưng tốn 0,3 triệu, kết luận theo tiêu chí EVSI-cost thay đổi thế nào? Tại sao vẫn phải kiểm tra hard constraints?

### Bài 30 — Decision memo

Viết **7–9 câu** gồm **decision/alternatives, reversibility, cohort/metric ITT, benefit+guardrail point estimates, CI, financial sensitivity, safety stop, evidence còn thiếu, và hành động đề xuất**. Không nói “pilot đã chứng minh hiệu quả” hay “tắt flag xong là không còn tác động”.

## 43. Đáp án và hướng tự đối chiếu

<details>
<summary>Mở lời giải đầy đủ 30 bài tập</summary>

**Bài 1:** Technical rollback là việc **ngừng phơi nhiễm mới và trả hành vi của hệ thống về phiên bản cũ**. Nhưng người đã nhìn thấy B, tạo liên hệ hoặc yêu cầu hỗ trợ vẫn có thể chịu tác động; đội hỗ trợ vẫn phải xử lý ticket. Do đó không ghi **fully reversible** khi chưa xét **residual user impact, chi phí bồi hoàn và khả năng restore**. Câu mô tả hợp lý là **“technically reversible with residual effects; recovery/rollback must be verified.”**

**Bài 2:** Có thể nêu sáu chiều: **technical rollback, data reversibility, user-experience impact, financial/contractual obligations, legal/ethical constraints, operational recoverability**. Ví dụ dù tắt UI B: (i) thông tin người dùng đã nhập không tự xóa; (ii) email/push đã gửi không thể thu hồi; (iii) một giao dịch sai vẫn cần sửa/bồi hoàn; (iv) ticket hỗ trợ vẫn tồn đọng; (v) uy tín có thể tổn hại. Cần viết **ai khắc phục** và **hậu quả có thể phục hồi bao nhiêu**.

**Bài 3:** (a) Đổi vị trí icon có flag và ít rủi ro có thể dùng **design/accessibility review**, prototype/usability, canary hoặc A/B nhỏ **nếu có bất định đáng học và risk budget cho phép**. (b) Thay điều khoản phí đã ký là quyết định **khó đảo ngược về hợp đồng**, cần **legal/finance review, impact analysis và stakeholder approval**, không được “thử trên vài khách” để né nghĩa vụ. Chọn phương pháp theo hậu quả, không chỉ chi phí code.

**Bài 4:** Có thể **dừng các push tương lai** nhưng không thu hồi nội dung đã hiện; người dùng đã phản ứng/nhận thông tin vẫn có thể chịu tác động. Cần kiểm tra **consent, notification policy, nội dung không gây hiểu nhầm/lộ dữ liệu, tần suất, cách hủy các lần gửi tiếp, dedup recipients, timezone, monitoring và on-call authority**. 1% có thể vẫn là nhiều người và không làm harm không hợp lệ trở nên hợp lệ.

**Bài 5:** Ví dụ: “Product owner cần quyết định trong 4 tuần tới **giữ UI A, chỉnh B hay mở rộng B có điều kiện** cho những người đủ điều kiện xem trang chỗ ở. Primary objective là tăng tỷ lệ **người có ít nhất một qualified contact trong 7 ngày**, guardrail là support contact và lỗi nghiêm trọng. Chỉ mở khi data quality/safety đạt và có bằng chứng phù hợp. On-call có quyền **tắt B** khi vi phạm safety, product owner phê duyệt bước scale.” Một decision statement đạt yêu cầu có **owner, alternatives, population, horizon, outcome và stop path**, không chỉ câu “nên chọn B?”.

**Bài 6:** Pilot 500/nhóm có thể giúp kiểm tra **rollback 15 phút** (qua rehearsal), **event tracking/QA** và rủi ro phổ biến nếu detector phù hợp. Nó **không đủ power** để khẳng định +2pp với alpha5%/power80% theo giả định, và không loại trừ rủi ro hiếm 0,1%. Cần **powered experiment**, rare-event bound, safety/technical review và dữ liệu theo cửa sổ đủ.

**Bài 7:** Assigned `500+500=\boxed{1.000}` người. Qualified `50+60=\boxed{110}`; support `15+24=\boxed{39}` distinct people per outcome. **Không** cộng 110+39 thành 149 unique persons vì hai tập outcome có thể overlap; cần bản ghi cấp user hoặc quy tắc inclusion–exclusion có overlap để tính số duy nhất.

**Bài 8:** `p_{Q,A}=50/500=\boxed{10\%}`, `p_{Q,B}=60/500=\boxed{12\%}`, `\Delta_Q=0{,}12-0{,}10=\boxed{+0{,}02=+2pp}`. Mức tăng tương đối `(12-10)/10=\boxed{20\%}`. Point estimate mô tả pilot, chưa chắc là tác động đúng +2pp ở population.

**Bài 9:** `p_{S,A}=15/500=\boxed{3\%}`, `p_{S,B}=24/500=\boxed{4{,}8\%}`. Hiệu `4{,}8-3=\boxed{+1{,}8pp}`, tăng tương đối `(4{,}8-3)/3=\boxed{60\%}` so baseline 3%. “+60% tương đối” là 1,8/3, **không** phải support rate tăng từ 3% lên 63%.

**Bài 10:** **Không.** 200 người đã click là tập được chọn **sau assignment**, có thể bị tác động bởi B; `60/200=30\%` không cùng denominator với control `50/500=10\%`. ITT primary là `60/500=12\%` so `50/500=10\%`, còn phân tích clickers thuộc mô tả funnel. Nếu muốn causal effect của exposure/compliance cần một chiến lược nhận dạng riêng và giả định phù hợp.

**Bài 11:** `SE_Q=\sqrt{0{,}10(0{,}90)/500+0{,}12(0{,}88)/500}=\sqrt{0{,}00018+0{,}0002112}=\sqrt{0{,}0003912}\approx\boxed{0{,}01978}`. Đơn vị là **chênh lệch xác suất**; đổi ra điểm phần trăm có SE≈**1,98pp**.

**Bài 12:** `\Delta_Q=0{,}02`. Margin `1{,}96(0{,}01978)\approx0{,}03877`. Wald CI `0{,}02\pm0{,}03877\approx\boxed{[-0{,}0188;+0{,}0588]}` = khoảng **−1,88pp tới +5,88pp**. CI chứa 0, do đó **chưa thể khẳng định benefit >0** theo cách dùng Wald interval hai phía 95%, dù point estimate +2pp.

**Bài 13:** `SE_S=\sqrt{0{,}03(0{,}97)/500+0{,}048(0{,}952)/500}=\sqrt{0{,}000149592}\approx\boxed{0{,}01223}`. Margin `1{,}96(0{,}01223)\approx0{,}02397`. CI `0{,}018\pm0{,}02397\approx\boxed{[-0{,}0060;+0{,}0420]}`, hay **−0,60pp tới +4,20pp**. **Không** thể khẳng định B không tăng support; upper value tương thích với tăng đáng kể theo xấp xỉ này.

**Bài 14:** Ở `n_B=500`, support B `24/500=4{,}8\%`; điều kiện tạm dừng `\ge5\%` tương đương từ **25 người** trở lên, nên 24 **chưa** kích hoạt theo rule số học. Nhưng rule là **soft operational pause at checkpoint**, không phải chứng minh an toàn: CI rộng, tickets có severity khác nhau và rare harms cần stop ngay nếu phát hiện.

**Bài 15:** Công thức xấp xỉ chuẩn với pA=0,10, pB=0,12, alpha hai phía 0,05, power0,8 cho `n\approx\boxed{3.800\text{–}3.900\text{ người/nhóm}}` trước buffer/method correction. `500/nhóm` nhỏ hơn khoảng **7,6–7,8 lần** cỡ mẫu kế hoạch, nên không nên dùng một khoảng CI rộng để nói đã chứng minh +2pp hoặc đã chứng minh B không hiệu quả.

**Bài 16:** `P(\ge1\text{ lỗi})=1-(1-0{,}001)^{500}=1-0{,}999^{500}\approx\boxed{39{,}4\%}`. Xác suất **không thấy lỗi nào** `0{,}999^{500}\approx\boxed{60{,}6\%}`. Hai con số giả định **độc lập và cùng p**. Nếu lỗi cluster theo device/version, xác suất có thể rất khác.

**Bài 17:** `p_{upper}=1-0{,}05^{1/500}\approx\boxed{0{,}00597=0{,}597\%}`, gần `3/500=0{,}6\%`. Với 0 lỗi trong 500 quan sát, cận trên này vẫn cao hơn **0,1%**, nên **không đủ** để bảo đảm mức rủi ro nhỏ hơn 0,1%. Ngoài sample size, còn phải xác nhận logging đầy đủ và giả định độc lập.

**Bài 18:** Expected A/B theo 50/50 trên 1.000 là **500/500**. Pearson chi-square:

\[
\chi^2=\frac{(420-500)^2}{500}+\frac{(580-500)^2}{500}
=\frac{6.400}{500}+\frac{6.400}{500}
=\boxed{25{,}6}.
\]

Đây là **chênh lệch tỷ lệ phân bổ lớn** theo thiết kế 50/50 thông thường; cần điều tra SRM, eligibility, user ID, exposure/group logging, duplicates và filtering **trước** khi tin outcome. Không tự điều chỉnh bảng conversion để che vấn đề hoặc suy nhân quả từ dữ liệu có assignment hỏng.

**Bài 19:** Với **privacy leak/giao dịch sai**, stop/rollback là **nghĩa vụ bảo vệ người dùng** theo quy tắc safety và có thể thực hiện ngay, bất kể sample và p. Với “B thắng” dựa trên p-value, liên tục xem rồi dừng ở lần đầu `p<0{,}05` có thể làm tăng xác suất false positive so với alpha kế hoạch; cần pre-specified analysis time hoặc sequential inference có kiểm soát. **Harm stop và benefit declaration có tiêu chí khác nhau**.

**Bài 20:** Người qualified tăng `10.000(0{,}02)=\boxed{200\text{ người/tuần}}`. Support users tăng `10.000(0{,}018)=\boxed{180\text{ người/tuần}}`. Gross contribution `200(20.000)=\boxed{4.000.000}` VND/tuần. Support cost `180(15.000)=\boxed{2.700.000}` VND/tuần. Net biến đổi `4.000.000-2.700.000=\boxed{+1.300.000}` VND/tuần theo point effects và assumptions.

**Bài 21:** 4-week projected value `4(1.300.000)-2.000.000=\boxed{+3.200.000\text{ VND}}`. Đây **không phải realized profit**: effects có CI rộng, full rollout khác population pilot, các khoản value/cost là giả định và một số hậu quả/cost khác chưa được mô hình hóa.

**Bài 22:** Điều kiện `4(10.000)(20.000\Delta_Q-15.000\cdot0{,}018)>2.000.000`. Suy ra `\Delta_Q>0{,}75(0{,}018)+2.000.000/[4(10.000)(20.000)] =0{,}0135+0{,}0025=\boxed{0{,}016=1{,}60pp}`. Point estimate +2pp cao hơn ngưỡng **0,40pp**. Chênh gần ngưỡng và CI rộng, nên chưa đủ căn cứ scale.

**Bài 23:** Nếu `\Delta_Q=0{,}02`, `\Delta_S=0{,}03`, qualified contribution vẫn 4 triệu/tuần, support cost `10.000(0{,}03)(15.000)=\boxed{4{,}5\text{ triệu}}`, net/tuần **−0,5 triệu VND**. Four-week projected `4(-0{,}5)-2=\boxed{-4{,}0\text{ triệu VND}}`. Decision đảo dấu chỉ do support difference đổi giả định; đó là sức mạnh của sensitivity analysis.

**Bài 24:** Nếu giữ tất cả 500 assigned B nhưng ghi unknown outcomes là zero, `60/500=\boxed{12\%}`; nếu bỏ 20 người unknown, `60/480=\boxed{12{,}5\%}`. **Không phương án nào tự động đúng**: một cách thiếu outcome được coi 0, cách kia chọn mẫu complete-case có thể bias. Phải phân biệt chưa mature 7 ngày, data ingest lag, thiếu event, identity mismatch, hệ thống B crash và attrition; xem lại ITT estimand, completeness và dùng sensitivity/thiết kế đo bổ sung.

**Bài 25:** `EV(\text{launch})=0{,}6(12)+0{,}4(-8)=7{,}2-3{,}2=\boxed{4{,}0\text{ triệu VND}}`; EV không launch=0. Theo **risk-neutral expected monetary value** và chỉ những giả định đã cho, action **launch** có EV cao hơn. Nếu có hard legal/safety constraints hoặc risk aversion khác, action có thể đổi.

**Bài 26:** Perfect info: khi H launch nhận +12, khi L không launch nhận 0 ⇒ expected perfect-information value `0{,}6(12)+0{,}4(0)=\boxed{7{,}2\text{ triệu}}`. EVPI `7{,}2-4{,}0=\boxed{3{,}2\text{ triệu VND}}`; đây là upper bound theoretical cho giá trị biết trạng thái hoàn hảo.

**Bài 27:** `P(+)=0{,}6(0{,}75)+0{,}4(0{,}25)=\boxed{0{,}55}`, `P(-)=\boxed{0{,}45}`. Bayes:

\[
P(H\mid+)=0{,}45/0{,}55=\boxed{9/11\approx81{,}82\%},
\]

\[
P(H\mid-)=0{,}15/0{,}45=\boxed{1/3\approx33{,}33\%}.
\]

Posterior **không** phải accuracy của một classifier nói chung, mà là xác suất trạng thái dưới **prior và signal likelihood assumptions** của bài toán VOI riêng.

**Bài 28:** Sau signal+, `EV(launch\mid+)=\frac9{11}(12)+\frac2{11}(-8)=\boxed{92/11\approx8{,}36}` triệu ⇒ chọn launch. Sau signal−, `EV(launch\mid-)=\frac13(12)+\frac23(-8)=\boxed{-4/3\approx-1{,}33}` triệu ⇒ không launch (EV 0). EV with information `0{,}55(92/11)+0{,}45(0)=\boxed{4{,}6}` triệu. EVSI `4{,}6-4{,}0=\boxed{0{,}6\text{ triệu}}` trước chi phí.

**Bài 29:** Test cost 1 triệu ⇒ incremental EVSI after test cost `0{,}6-1{,}0=\boxed{-0{,}4}` triệu, nên test **không đáng thực hiện theo tiêu chí tiền** trong mô hình. Nếu cost chỉ 0,3 triệu với cùng signal chất lượng, incremental `0{,}6-0{,}3=\boxed{+0{,}3}` triệu, có thể đáng học thêm. Vẫn phải kiểm tra **privacy, legality, user harm, thời gian chậm và tính hợp lý của priors/payoffs**; EV tiền dương không bù được hard constraints.

**Bài 30:** Ví dụ memo 8 câu: “Đội sản phẩm cần chọn **giữ A, chỉnh B hay mở B có điều kiện** cho người dùng đủ điều kiện trong bốn tuần tới, với quyết định cuối do product owner phê duyệt. UI B có thể tắt bằng feature flag sau khi đã thử rollback, nhưng liên hệ/ticket đã phát sinh **không thể hoàn tác hoàn toàn**. Pilot giả định gán **500 người A và 500 B**, dùng ITT và outcome qualified contact trong bảy ngày, quan sát **10% ở A và 12% ở B**. Guardrail có support contacts **3% ở A, 4,8% ở B**, tức tăng 1,8 điểm phần trăm trong mẫu. CI Wald 95% cho qualified difference khoảng **−1,88 tới +5,88pp**, nên chưa đủ precision để khẳng định B tạo lợi ích dương; support CI cũng rộng. Mô hình tài chính cho projection **+3,2 triệu VND/4 tuần** từ point effects nhưng rất nhạy với support cost và hiệu thật. Nếu phát hiện **privacy/transaction harm**, on-call phải dừng ngay, không chờ significance. Chúng tôi đề xuất **không mở 100% từ pilot này**, kiểm tra event logging/coverage, điều tra support cases, xác minh rollback và chỉ cân nhắc một experiment đủ power/VOI sau khi hard constraints được đáp ứng.”

</details>

## 44. Checklist trước khi thử nhỏ hoặc mở rộng

- [ ] Có **decision statement** nêu rõ hành động, lựa chọn thay thế, owner và hạn chót.
- [ ] Đã nêu **đối tượng bị ảnh hưởng** và horizon sau khi quyết định.
- [ ] Câu hỏi học tập liên quan trực tiếp đến lựa chọn; test có thể **thay đổi action**.
- [ ] Biết quyết định là **cửa hai chiều, một chiều hay chỉ một phần đảo ngược**.
- [ ] Technical rollback **đã được rehearsal**, không chỉ dự kiến.
- [ ] Có đo mục tiêu **time to stop new exposure** và **time to restore behavior**.
- [ ] Ghi **hậu quả tồn dư**: liên hệ, ticket, thông báo, dữ liệu, contract, niềm tin.
- [ ] Chi phí đảo ngược bao gồm hỗ trợ, khôi phục, sửa dữ liệu và bồi hoàn nếu cần.
- [ ] Có **owner/on-call có quyền stop** và backup nếu owner vắng.
- [ ] Có fallback khi flag service/monitoring không hoạt động.
- [ ] Có hard gates **privacy, accessibility, transaction correctness, legal/ethical constraints**.
- [ ] Không thử trên người dùng nếu hành động vi phạm điều kiện bắt buộc.
- [ ] Đã tính **blast radius** theo unique users và exposure events phù hợp.
- [ ] Giới hạn traffic/thời gian và có frequency cap khi hành động gửi thông báo.
- [ ] Đã phân biệt **prototype, smoke test, A/A, canary, pilot, A/B, shadow mode**.
- [ ] Biết pilot trả lời **câu hỏi vận hành** hay muốn suy inference về effect.
- [ ] Nếu cần phát hiện effect +2pp, có cỡ mẫu/power plan trước thử.
- [ ] Không tuyên bố rare harms không tồn tại chỉ vì pilot 0 incidents.
- [ ] Có mục tiêu phát hiện lỗi hiếm/severity khác với primary conversion.
- [ ] Có primary **estimand và metric contract** có mẫu số/đơn vị/outcome window rõ.
- [ ] Qualified contacts không bị thay bằng raw clicks sau khi nhìn kết quả.
- [ ] Unit randomization và unit analysis thống nhất; tránh pseudoreplication.
- [ ] Assignment stable theo user, có kiểm tra conflicting allocations.
- [ ] ITT giữ **all eligible assigned users**, không chọn chỉ clickers/exposed.
- [ ] Eligibility được xác định từ **trước treatment**, không lọc theo outcome.
- [ ] Có A/A/instrumentation checks khi hệ thống còn chưa đáng tin.
- [ ] Có SRM/covariate-balance audit, kiểm tra assignment log độc lập treatment.
- [ ] Có **event-time watermark**, xử lý lag/backfill và đủ 7-day maturity.
- [ ] Missing outcome ≠ verified zero; có policy pending/unknown.
- [ ] Guardrail có mức độ **hard harm vs soft threshold** được ghi rõ.
- [ ] Safety stop có thể kích hoạt bất kỳ lúc nào khi phát hiện harm nghiêm trọng.
- [ ] Business significance có analysis checkpoints, không peeking tùy ý.
- [ ] Nếu cần sequential monitoring, dùng phương pháp có điều kiện alpha rõ.
- [ ] Có CI/effect size cho primary và guardrails, không chỉ point/p-value.
- [ ] CI Wald được giới thiệu là xấp xỉ, không mặc định tối ưu ở mẫu nhỏ.
- [ ] Không kết luận equivalence khi CI rộng/chưa bác bỏ null.
- [ ] Có **minimum practically important difference** hoặc break-even threshold.
- [ ] Economics dùng đúng unit: **value per qualified user** và **cost per support user**.
- [ ] Hành động đã gồm fixed costs/horizon; không double count value.
- [ ] Có **scenario/sensitivity** cho nhiều mức effect và cost, kể cả giá trị âm.
- [ ] Không coi two separate CIs là joint 95% profit CI.
- [ ] Có xem tác động theo critical segments mà không p-hacking nhiều nhóm.
- [ ] Risk/VOI assumptions gồm prior, likelihood, payoff, action và test cost.
- [ ] Phân biệt **EVPI** (perfect info bound) và **EVSI** (sample info value).
- [ ] Nếu EVSI nhỏ hơn test cost/thời gian/risk, cân nhắc **không thử**.
- [ ] Có xác minh test signal sẽ đến **trước** khi quyết định phải đưa ra.
- [ ] Không dùng ROI point projection làm bảo đảm lợi nhuận khi scale.
- [ ] Có quyết định **go / pause / iterate / test further / stop** cho từng outcome.
- [ ] Có thực hiện **pre-mortem** và xác định root-cause/rollback playbook.
- [ ] Sự kiện sau rollback vẫn được xử lý theo trách nhiệm tồn dư.
- [ ] Có data/model/feature-flag versions và audit trail để replay.
- [ ] Decision memo có **limitations, consequences if wrong, next evidence và owners**.
- [ ] Không dùng pilot synthetic để khẳng định doanh nghiệp thật có causal lift.
- [ ] Không trộn kịch bản VOI phụ với mẫu pilot A/B chính.
- [ ] Có mốc post-launch review cho tác động dài hạn/retention/chất lượng.

## 45. Ghi nhớ

**Tính có thể đảo ngược của quyết định không chỉ đo bằng thời gian tắt feature flag.** Một giao diện có thể quay về A trong vài phút nhưng liên hệ đã gửi, ticket đã tạo, kỳ vọng của người dùng và chi phí bồi hoàn có thể còn tồn tại. Trước pilot cần xác định **cổng pháp lý/an toàn, blast radius, rollback contract, người có quyền dừng và hậu quả tồn dư**.

Một **thử nghiệm nhỏ** chỉ đáng thực hiện khi **rủi ro được giới hạn và bằng chứng thu được giúp thay đổi hành động**. Nếu mục tiêu là kiểm tra logging/rollback/UX, pilot nhỏ có thể hữu ích; nếu muốn khẳng định hiệu +2pp hoặc an toàn trước sự cố 0,1%, **500 người mỗi nhóm không tự đủ**.

### 45.1. Ba công thức cần nhớ

**Chênh lệch chính sách theo ITT:**

\[
\boxed{
\widehat\Delta_Q
=\frac{\#\text{qualified users B}}{\#\text{assigned B}}
-\frac{\#\text{qualified users A}}{\#\text{assigned A}}.
}
\]

**Giá trị ròng dự kiến theo kịch bản:**

\[
\boxed{
V(H)=HN(v_Q\Delta_Q-c_S\Delta_S)-C.
}
\]

**Giá trị thông tin thử nghiệm:**

\[
\boxed{
\mathrm{NetValueOfTest}
=\mathrm{EVSI}
-\mathrm{cost\ of\ test,\ delay,\ and\ risk}.
}
\]

Ở pilot tổng hợp:

- **A/B n=500/500**, primary 50/500=10% so 60/500=12% ⇒ **+2pp**.
- Support 15/500=3% so 24/500=4,8% ⇒ **+1,8pp**.
- Wald CI primary 95% minh họa **[−1,88pp; +5,88pp]**: chưa có ước lượng đủ chính xác để khẳng định lợi ích dương.
- Khi full scale 10.000 users/tuần với chi phí/giá trị đã giả định, projection **+1,3 triệu VND/tuần**, sau 4 tuần và 2 triệu chi phí cố định còn **+3,2 triệu**, nhưng có nhiều kịch bản **âm**.
- Break-even với support +1,8pp là **qualified effect >+1,60pp**, chỉ thấp hơn point estimate 0,40pp.
- Một lỗi thật có p=0,1% trên 500 exposures độc lập chỉ có **≈39,4%** khả năng được thấy ít nhất một lần; **zero observed không đồng nghĩa zero risk**.

Trong ví dụ VOI **hoàn toàn riêng biệt**, EVPI là **3,2 triệu**, EVSI **0,6 triệu**; pilot tốn **1,0 triệu** có incremental value **−0,4 triệu** theo giả định, nên **không phải thử nào cũng đáng làm**.

**Khuyến nghị học tập có thể hành động:** **định nghĩa quyết định → phân loại khả năng đảo ngược và constraints → chọn thí nghiệm đúng câu hỏi → đo đúng unit/estimand và guardrails → phân tích uncertainty và VOI → quyết định có người chịu trách nhiệm → rollback/giám sát hậu quả tồn dư**. Sự trưởng thành của **DATA_ANALYTICS** nằm ở việc biết **khi nào đủ bằng chứng để hành động, khi nào chỉ nên thử nhỏ, khi nào cần thử đủ mẫu và khi nào phải dừng**, thay vì cố tạo một con số thống kê để biện minh cho quyết định có sẵn.
