# Viết đề xuất một trang nêu phát hiện, giới hạn và người chịu trách nhiệm

Một phân tích có thể đúng về mặt thống kê nhưng vẫn không giúp tổ chức ra quyết định nếu báo cáo không nói rõ cần quyết định điều gì, phát hiện nào đáng tin, điều gì chưa biết và ai sẽ thực hiện bước tiếp theo. Người quản lý thường không cần đọc toàn bộ notebook trước cuộc họp; họ cần một bản đề xuất ngắn, có bằng chứng, giới hạn và trách nhiệm rõ ràng.

Đề xuất một trang (one-page proposal hoặc decision memo) là bản tóm tắt có cấu trúc để người có thẩm quyền quyết định một hành động cụ thể. Tài liệu phải giúp người đọc hiểu câu hỏi, bằng chứng chính, mức độ chắc chắn, rủi ro, lựa chọn được đề xuất và người chịu trách nhiệm. Các bảng dữ liệu, truy vấn, phương pháp và kiểm tra chi tiết được giữ trong phần phụ lục hoặc liên kết bằng chứng.

Bài thực hành này hướng dẫn chuyển một kết quả phân tích thành đề xuất một trang, dùng ví dụ thử nghiệm giả định để minh họa cách viết phát hiện, khoảng bất định, giới hạn và điều kiện triển khai. Trọng tâm là tính trung thực và khả năng hành động: mỗi khẳng định phải truy về bằng chứng, mỗi rủi ro quan trọng phải có cách xử lý, và mỗi đầu việc phải có người chịu trách nhiệm cùng thời hạn.

Bài **“Viết đề xuất một trang nêu phát hiện, giới hạn và người chịu trách nhiệm”** thuộc chương **Dự án tổng hợp Data Analyst**, module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Dữ liệu thử nghiệm và vai trò trong ví dụ đều là giả định để học tập.** Ví dụ minh họa thử nghiệm ngẫu nhiên ở cấp người dùng; không đại diện cho kết quả hay chính sách của doanh nghiệp thật. Các con số được dùng để thực hành cách diễn giải ước lượng và giới hạn. Mã Python/SQL là ví dụ hướng dẫn, chưa được thực thi trong lượt soạn bài.

## 1. Mục tiêu capstone

Sau bài, người học có thể:

1. Chuyển câu hỏi kinh doanh thành một quyết định cụ thể cần người có thẩm quyền phê duyệt.
2. Viết phát hiện định lượng với metric, baseline, mẫu số, thời gian và nguồn dữ liệu rõ.
3. Phân biệt mức thay đổi tuyệt đối, thay đổi tương đối và tác động kỳ vọng.
4. Trình bày khoảng tin cậy và độ bất định mà không phóng đại ý nghĩa.
5. Phân biệt bằng chứng thử nghiệm, quan sát và giả thuyết giải thích.
6. Nêu giới hạn liên quan đến mẫu, thiết kế, đo lường, thời gian và khả năng khái quát.
7. Chuyển phát hiện thành hành động, lựa chọn thay thế và điều kiện dừng/mở rộng.
8. Giao trách nhiệm cho vai trò cụ thể, có một người accountable cho mỗi đầu việc.
9. Phân biệt người thực hiện, người phê duyệt, người được tham vấn và người cần được thông báo.
10. Thiết kế KPI, guardrail, mốc kiểm tra và thời hạn.
11. Lập evidence register để người đọc truy vết khẳng định về nguồn dữ liệu.
12. Viết bản đề xuất một trang và phụ lục kỹ thuật ngắn gọn.
13. Review tính rõ ràng, khả thi, quyền riêng tư và rủi ro trước khi trình.
14. Bàn giao quyết định cùng log thực hiện để đánh giá sau triển khai.

## 2. Bắt đầu từ quyết định, không bắt đầu từ biểu đồ

Một đề xuất tốt trả lời câu hỏi: **“Người đọc cần quyết định điều gì sau khi đọc trang này?”**

Ví dụ câu hỏi quá rộng:

> Kết quả thử nghiệm tính năng nhắc thanh toán như thế nào?

Câu hỏi phục vụ quyết định rõ hơn:

> Có nên triển khai tính năng nhắc thanh toán cho thêm 25% người dùng đủ điều kiện trong hai tuần tới, với điều kiện tỷ lệ hủy và chi phí hỗ trợ không vượt ngưỡng đã thống nhất?

Câu hỏi thứ hai cho biết:

- Quyết định: mở rộng theo giai đoạn hay giữ nguyên.
- Đối tượng: người dùng đủ điều kiện.
- Quy mô: thêm 25% traffic.
- Thời gian: hai tuần.
- Điều kiện: guardrail hủy và hỗ trợ.
- Người có thẩm quyền: Product Manager hoặc decision owner được chỉ định.

Nếu chưa biết ai có quyền quyết định, phải ghi rõ cần xác nhận decision owner. Analyst không tự nhận quyền phê duyệt thay cho người phụ trách sản phẩm hoặc kinh doanh.

### 2.1. Viết decision statement

Một câu hỏi quyết định tốt thường có cấu trúc:

**Có nên [hành động] cho [đối tượng/phạm vi] trong [thời hạn], nếu [điều kiện thành công và guardrail]?**

Ví dụ:

- Có nên tăng ngân sách kênh A trong tháng tới nếu CAC gia tăng vẫn thấp hơn contribution margin?
- Có nên đưa nhóm At-risk vào chiến dịch winback nếu incremental reactivation dương và tỷ lệ opt-out không tăng quá ngưỡng?
- Có nên triển khai dashboard mới cho toàn bộ đội vận hành sau khi đối soát số liệu đạt yêu cầu?

## 3. Cấu trúc của một đề xuất một trang

Một trang không có nghĩa là bỏ mất giới hạn. Nó có nghĩa là ưu tiên thông tin cần để quyết định và đẩy chi tiết kỹ thuật sang phụ lục có thể truy cập.

| Khối | Nội dung cần trả lời | Độ dài gợi ý |
| --- | --- | ---: |
| Tiêu đề và quyết định | Cần phê duyệt điều gì? | 1–2 dòng |
| Khuyến nghị | Đề xuất làm gì và vì sao? | 2–3 câu |
| Phát hiện chính | Metric, effect size, baseline, mẫu số, thời gian | 3–5 dòng |
| Bằng chứng | Thiết kế, khoảng tin cậy, nguồn hoặc link phụ lục | 2–3 dòng |
| Giới hạn/rủi ro | Điều gì chưa biết, có thể làm kết luận yếu đi? | 3–5 bullet ngắn |
| Hành động và owner | Ai làm gì, đến khi nào, ai phê duyệt? | Bảng ngắn |
| Điều kiện quyết định | KPI, guardrail, mốc dừng/mở rộng | 2–4 dòng |

Nếu cần nhiều hơn một trang để giải thích phương pháp, giữ phần đó trong appendix. Không thu nhỏ chữ đến mức khó đọc hoặc loại bỏ mẫu số và giới hạn chỉ để ép tài liệu vừa trang.

### 3.1. Thứ tự đọc

Người đọc thường cần biết kết luận và yêu cầu quyết định trước, sau đó mới xem bằng chứng và giới hạn. Có thể sắp xếp:

1. Quyết định cần đưa ra.
2. Khuyến nghị.
3. Hai hoặc ba phát hiện quan trọng nhất.
4. Giới hạn có thể ảnh hưởng quyết định.
5. Owner, thời hạn và điều kiện theo dõi.
6. Nguồn bằng chứng/appendix.

Không mở đầu bằng lịch sử dự án dài, danh sách thư viện Python hoặc mô tả từng bước làm sạch dữ liệu nếu chúng không ảnh hưởng đến quyết định.

## 4. Ví dụ dữ liệu tổng hợp cho đề xuất

Giả sử nhóm sản phẩm thử nghiệm một lời nhắc trong quy trình thanh toán. Người dùng đủ điều kiện được phân ngẫu nhiên theo user_id vào control hoặc treatment. Primary metric là tỷ lệ người dùng có ít nhất một booking hoàn tất trong vòng 7 ngày kể từ khi được phân nhóm.

| Chỉ số | Control | Treatment |
| --- | ---: | ---: |
| Người dùng được phân nhóm | 10.000 | 10.000 |
| Người dùng có booking hoàn tất trong 7 ngày | 2.000 | 2.120 |
| Conversion | 20,0% | 21,2% |
| Người dùng có hủy trong 14 ngày | 200 | 220 |
| Cancellation rate | 2,0% | 2,2% |

Từ số liệu:

- Chênh lệch conversion tuyệt đối: \(21,2\%-20,0\%=+1,2\) điểm phần trăm (pp).
- Lift tương đối: \((21,2\%/20,0\%-1)\times100=+6\%\).
- Với 10.000 người dùng treatment, ước lượng điểm tương đương khoảng120 booking hoàn tất tăng thêm so với mức conversion control.
- Khoảng tin cậy 95% xấp xỉ theo Wald cho chênh lệch hai tỷ lệ là **+0,08 đến +2,32 pp**.
- Cancellation rate có chênh lệch điểm ước lượng \(2,2\%-2,0\%=+0,2\) pp. Đây là tín hiệu cần theo dõi; không được tuyên bố guardrail “an toàn” chỉ từ điểm ước lượng này nếu chưa tính độ bất định và ngưỡng chấp nhận.

Khoảng tin cậy ở đây dùng xấp xỉ chuẩn cho hai tỷ lệ độc lập. Khi phân tích thật, cần xác nhận randomization unit, denominator, maturity, sample ratio mismatch, multiple testing, clustering và phương pháp CI phù hợp. Ví dụ giả định không cung cấp doanh thu, margin hoặc chi phí của mỗi booking; vì vậy không thể suy ra lợi nhuận gia tăng.

### 4.1. Những giả định cần nêu cùng kết quả

- Assignment thực sự ngẫu nhiên ở cấp user_id.
- Mỗi người dùng chỉ thuộc một variant trong thử nghiệm.
- Primary outcome được đo nhất quán và đủ 7 ngày trưởng thành.
- Guardrail cancellation được đo đủ 14 ngày.
- Không có lỗi tracking khác nhau giữa hai variant.
- Không có thay đổi sản phẩm/marketing lớn chỉ tác động đến một nhóm.
- Người dùng không bị lẫn variant do thiết bị hoặc tài khoản trùng.
- Kế hoạch thử nghiệm và primary metric đã được chốt trước khi xem kết quả.

Nếu một giả định quan trọng không được kiểm tra, phải ghi rõ thay vì trình bày kết quả như bằng chứng chắc chắn.

## 5. Mẫu đề xuất một trang hoàn chỉnh

Ví dụ dưới đây là phần memo có thể trình cho decision owner. Các vai trò và thời hạn tương đối đều giả định.

---

### ĐỀ XUẤT QUYẾT ĐỊNH — TRIỂN KHAI THEO GIAI ĐOẠN LỜI NHẮC THANH TOÁN

**Người quyết định:** Product Manager  
**Ngày:** 15/12/2026  
**Quyết định cần có:** Phê duyệt rollout thêm 25% người dùng đủ điều kiện trong 2 tuần, kèm theo dõi guardrail.

**Khuyến nghị**

Phê duyệt rollout có điều kiện ở mức 25% traffic đủ điều kiện. Kết quả thử nghiệm cho thấy conversion 7 ngày tăng 1,2 pp; khoảng tin cậy 95% xấp xỉ từ 0,08 đến 2,32 pp. Tiếp tục mở rộng chỉ khi cancellation, support contact và contribution margin nằm trong ngưỡng được Product, Operations và Finance xác nhận trước rollout.

**Phát hiện chính**

- Control: 2.000/10.000 người dùng chuyển đổi (20,0%).
- Treatment: 2.120/10.000 (21,2%).
- Chênh lệch tuyệt đối: +1,2 pp; lift tương đối: +6%.
- Điểm ước lượng tương đương khoảng120 booking hoàn tất tăng thêm trên 10.000 người dùng.
- Cancellation 14 ngày: 2,0% control và2,2% treatment (+0,2 pp); cần theo dõi thêm.

**Giới hạn và rủi ro**

- CI conversion còn rộng; mức cải thiện thật có thể nhỏ hơn nhiều so với điểm ước lượng.
- Cancellation có điểm ước lượng tăng; chưa đủ cơ sở kết luận guardrail không bị ảnh hưởng.
- Chưa có contribution margin và chi phí hỗ trợ để kết luận lợi ích tài chính ròng.
- Kết quả chỉ áp dụng cho nhóm người dùng đủ điều kiện và giai đoạn thử nghiệm.
- Các giả định về randomization, tracking và outcome maturity phải được Analytics xác nhận trong readout.

**Hành động và trách nhiệm**

| Đầu việc | Người thực hiện | Người chịu trách nhiệm cuối | Hạn |
| --- | --- | --- | --- |
| Xác nhận metric, CI và experiment QA | Data Analyst | Analytics Lead | Trước rollout |
| Bật rollout 25% và kill switch | Engineer | Product Manager | Ngày 0 |
| Theo dõi cancellation/support | Operations Analyst | Operations Lead | Hàng ngày |
| Tính contribution margin | Finance Analyst | Finance Lead | Trước quyết định mở rộng |
| Quyết định mở rộng/dừng | Product Manager | Product Director | Ngày 14 |

**Điều kiện mở rộng**

Chỉ mở rộng sau ngày14 nếu conversion vẫn đạt ngưỡng tối thiểu đã đăng ký, cancellation không vượt control quá0,5 pp, support contact không tăng quá ngưỡng vận hành và Finance xác nhận contribution margin gia tăng dương. Nếu vượt guardrail, dừng rollout và điều tra. Các ngưỡng này là ví dụ; decision owner phải phê duyệt trước khi bắt đầu.

**Nguồn:** Experiment readout EXP-CHECKOUT-2026-04, snapshot đã khóa; bảng tính kết quả và query version được lưu trong hồ sơ dự án.

---

Mẫu trên tách phát hiện, khuyến nghị, giới hạn và người chịu trách nhiệm. Nó không nói “tính năng chắc chắn làm tăng lợi nhuận” vì chưa có dữ liệu margin. Nó cũng không đẩy trách nhiệm sang “team” chung chung: từng đầu việc có người thực hiện, người chịu trách nhiệm cuối và thời hạn.

## 6. Viết phát hiện sao cho có thể kiểm tra

Một phát hiện định lượng nên chứa đủ sáu thành phần:

1. **Metric:** đang đo điều gì?
2. **Population:** đo trên ai hoặc đơn vị nào?
3. **Window:** trong khoảng thời gian nào?
4. **Baseline:** so với nhóm hoặc kỳ nào?
5. **Effect size:** chênh lệch tuyệt đối và tương đối nếu hữu ích.
6. **Uncertainty:** khoảng tin cậy, khoảng dự báo hoặc giới hạn định lượng.

Ví dụ yếu:

> Conversion tăng tốt sau khi ra mắt tính năng.

Ví dụ tốt hơn:

> Trong thử nghiệm ngẫu nhiên ở cấp người dùng, conversion booking hoàn tất trong 7 ngày là21,2% ở treatment (2.120/10.000) và20,0% ở control (2.000/10.000), chênh lệch +1,2 pp; CI 95% xấp xỉ +0,08 đến +2,32 pp.

Câu thứ hai cho phép người đọc kiểm tra metric, mẫu số, cửa sổ, baseline và độ bất định.

### 6.1. Phân biệt điểm phần trăm và phần trăm thay đổi

Từ20,0% lên21,2%:

- Chênh lệch tuyệt đối là+1,2 điểm phần trăm.
- Lift tương đối là+6%.

Không viết “tăng1,2%” nếu ý là tăng1,2 điểm phần trăm. Cách viết mơ hồ có thể làm người đọc hiểu mức thay đổi tương đối nhỏ hơn nhiều.

### 6.2. Không chỉ báo cáo p-value

P-value không nói xác suất giả thuyết không đúng, không đo quy mô tác động và không cho biết tác động có đáng giá về kinh doanh hay không. Nếu báo p-value, hãy đi kèm effect size, CI, sample size, metric và thiết kế.

Một kết quả có p nhỏ nhưng hiệu ứng rất nhỏ có thể không đáng triển khai. Một kết quả có CI rộng có thể chưa đủ thông tin để quyết định, ngay cả khi điểm ước lượng trông hấp dẫn.

## 7. Viết giới hạn có ích cho quyết định

Giới hạn không phải câu miễn trừ chung chung kiểu “dữ liệu có thể chưa đầy đủ”. Hãy chỉ rõ điều gì chưa biết, vì sao quan trọng và quyết định bị ảnh hưởng thế nào.

| Nhóm giới hạn | Câu hỏi cần trả lời | Cách viết cụ thể |
| --- | --- | --- |
| Population | Kết quả áp dụng cho ai? | Chỉ người dùng đủ điều kiện trong thị trường thử nghiệm |
| Measurement | Metric có thể bị ghi thiếu hoặc trùng không? | Booking hoàn tất được deduplicate theo booking_id |
| Design | Có randomization/đối chứng phù hợp không? | Randomize user_id; đã kiểm tra assignment uniqueness |
| Uncertainty | Hiệu ứng có thể nhỏ/lớn đến đâu? | CI 95% khoảng +0,08 đến +2,32 pp |
| Time | Cửa sổ có đủ trưởng thành không? | Conversion đủ7 ngày; cancellation đủ14 ngày |
| External validity | Có thể áp dụng cho kênh/nhóm khác không? | Chưa kiểm tra người dùng không thuộc eligibility |
| Economics | Tác động có tạo lợi nhuận không? | Chưa có margin và chi phí hỗ trợ |
| Operations | Có năng lực triển khai không? | Cần xác nhận tải support và kill switch |
| Governance | Có rủi ro privacy/consent không? | Chỉ gửi cho nhóm có consent phù hợp |

### 7.1. Phân biệt limitation, risk và assumption

- **Limitation:** giới hạn hiện có của dữ liệu hoặc phương pháp. Ví dụ thử nghiệm chỉ chạy trong một thị trường.
- **Risk:** điều có thể gây hậu quả khi hành động. Ví dụ cancellation tăng khi rollout rộng.
- **Assumption:** điều đang tạm giả định để phân tích hoặc đề xuất có thể thực hiện. Ví dụ assignment không bị contamination.

Không trộn ba loại này. Mỗi loại có cách xử lý khác nhau: limitation có thể cần nghiên cứu bổ sung; risk cần guardrail và phương án ứng phó; assumption cần kiểm tra hoặc nêu điều kiện hiệu lực.

### 7.2. Ưu tiên giới hạn quan trọng

Một trang chỉ nên giữ các giới hạn có thể thay đổi quyết định. Có thể phân loại:

- **Critical:** nếu không đúng, khuyến nghị có thể đảo chiều hoặc không hợp lệ.
- **Material:** làm thay đổi quy mô/độ chắc chắn nhưng chưa chắc đảo chiều.
- **Minor:** cần ghi trong appendix nhưng không ảnh hưởng đáng kể đến quyết định hiện tại.

Ví dụ, lỗi randomization hoặc denominator sai là critical. Chưa có margin là material nếu quyết định liên quan lợi nhuận. Màu sắc biểu đồ không phải limitation của kết luận.

## 8. Chuyển phát hiện thành khuyến nghị

Khuyến nghị phải nói rõ hành động, đối tượng, lý do, điều kiện và kết quả mong đợi. Một cấu trúc hữu ích:

**Đề xuất [hành động] cho [phạm vi] trong [thời gian], dựa trên [bằng chứng]; theo dõi [KPI/guardrail], và dừng hoặc mở rộng nếu [ngưỡng].**

Ví dụ:

> Đề xuất rollout 25% người dùng đủ điều kiện trong hai tuần, dựa trên conversion tăng1,2 pp trong thử nghiệm. Theo dõi cancellation, support contact và contribution margin; dừng nếu cancellation tăng hơn0,5 pp so với control hoặc margin gia tăng không dương.

### 8.1. So sánh các lựa chọn

Không phải lúc nào đề xuất cũng chỉ có “làm” hoặc “không làm”. Có thể trình bày ba phương án:

| Lựa chọn | Khi phù hợp | Trade-off |
| --- | --- | --- |
| Triển khai toàn bộ | Bằng chứng mạnh, guardrails đạt, năng lực vận hành sẵn sàng | Rủi ro mở rộng nhanh nếu giả định sai |
| Rollout theo giai đoạn | Có tín hiệu tích cực nhưng còn bất định hoặc cần kiểm tra vận hành | Chậm hơn nhưng tạo cơ hội giám sát |
| Chưa triển khai | Bằng chứng chưa đủ, guardrail xấu hoặc chi phí chưa rõ | Trì hoãn lợi ích tiềm năng, cần kế hoạch học thêm |

Nêu phương án khuyến nghị và lý do không chọn các phương án còn lại. Không trình bày lựa chọn thay thế như một danh sách hình thức; mỗi lựa chọn cần điều kiện thực tế.

### 8.2. Đặt ngưỡng trước khi hành động

Ngưỡng thành công/dừng cần được thống nhất trước rollout, không chọn sau khi xem dashboard. Ngưỡng nên có:

- Primary metric và mức tối thiểu đáng quan tâm về kinh doanh.
- Guardrail và biên không chấp nhận.
- Cỡ mẫu hoặc thời gian tối thiểu.
- Outcome maturity và lịch kiểm tra.
- Quyền kích hoạt kill switch.
- Quy tắc xử lý dữ liệu thiếu hoặc sự cố tracking.

Nếu phải thay ngưỡng trong quá trình triển khai, lưu lý do, thời điểm và người phê duyệt; đánh dấu phần đánh giá sau thay đổi là exploratory khi phù hợp.

## 9. Giao trách nhiệm: owner phải cụ thể

Một câu như “Analytics và Product sẽ theo dõi” không đủ để bảo đảm công việc được hoàn thành. Mỗi đầu việc cần một người chịu trách nhiệm cuối, một người/nhóm thực hiện, mốc thời gian và bằng chứng hoàn tất.

### 9.1. Phân biệt các vai trò

- **Responsible (R):** người trực tiếp thực hiện công việc.
- **Accountable (A):** người chịu trách nhiệm cuối về kết quả và phê duyệt đầu ra.
- **Consulted (C):** người cung cấp ý kiến hai chiều trước khi hoàn tất.
- **Informed (I):** người cần được cập nhật.

Mỗi deliverable nên có đúng một A. Có thể có nhiều R, C hoặc I. Nếu nhiều người cùng được ghi là A, khi có sự cố rất khó xác định ai có quyền quyết định cuối.

### 9.2. Bảng trách nhiệm mẫu

| Deliverable | Responsible | Accountable | Consulted | Deadline/evidence |
| --- | --- | --- | --- | --- |
| Kiểm tra metric và experiment QA | Data Analyst | Analytics Lead | Product, Engineering | Trước rollout; readout đã ký |
| Phát hành và kill switch | Engineer | Product Manager | Analytics, Operations | Ngày0; release log |
| Theo dõi cancellation/support | Operations Analyst | Operations Lead | Data, Support | Hàng ngày; guardrail report |
| Tính contribution margin | Finance Analyst | Finance Lead | Product, Data | Trước quyết định mở rộng; unit economics |
| Quyết định mở rộng/dừng | Product Manager | Product Director | Analytics, Finance, Operations | Ngày14; decision log |

Tên vai trò chỉ là ví dụ. Trong đề xuất thật, thay bằng tên người hoặc chức danh có thẩm quyền đã được xác nhận. Không tự gán một cá nhân khi chưa biết cơ cấu tổ chức.

### 9.3. Owner cần có phạm vi và quyền hạn

Một owner rõ ràng có thể trả lời:

- Tôi phải giao sản phẩm gì?
- Tiêu chí hoàn thành là gì?
- Hạn cuối khi nào?
- Tôi có quyền quyết định hay chỉ đề xuất?
- Nếu blocker xảy ra, escalation đến ai?
- Ai chấp nhận đầu ra?

Nếu người thực hiện không có quyền phê duyệt, phải ghi riêng người accountable. Người viết phân tích không mặc định là người ra quyết định kinh doanh.

## 10. Evidence register: mỗi khẳng định có nguồn

Đề xuất ngắn không thể chứa toàn bộ truy vấn và kiểm tra. Nhưng mỗi phát hiện cần truy vết được đến bằng chứng cụ thể.

| Claim ID | Khẳng định trong memo | Evidence | Loại bằng chứng | Giới hạn |
| --- | --- | --- | --- | --- |
| F-01 | Conversion treatment21,2%, control20,0% | Experiment result table, user-level | Thử nghiệm ngẫu nhiên | Chỉ nhóm đủ điều kiện |
| F-02 | Difference +1,2 pp; CI 95% | Statistical readout | Ước lượng thống kê | Wald CI xấp xỉ |
| G-01 | Cancellation treatment2,2%, control2,0% | Matured 14-day outcome table | Guardrail mô tả | Cần CI/threshold review |
| A-01 | Rollout25% trong hai tuần | Decision memo | Khuyến nghị | Cần Product phê duyệt |
| L-01 | Chưa có margin | Finance data inventory | Khoảng trống dữ liệu | Không kết luận lợi nhuận |

Một evidence register tốt có thể lưu thêm:

- Query/notebook version hoặc commit.
- Dataset snapshot/as-of timestamp.
- Metric definition và denominator.
- Owner tạo bằng chứng.
- Ngày kiểm tra và người review.
- Trạng thái: draft, reviewed, approved.
- Link tới phụ lục hoặc dashboard nội bộ.

Không đưa dữ liệu cá nhân, email, số điện thoại hoặc thông tin nhạy cảm vào memo nếu người ra quyết định không cần. Dùng số tổng hợp và giới hạn quyền truy cập vào dữ liệu cấp cá nhân.

## 11. Python: tính effect size và khoảng tin cậy

Ví dụ dưới đây tính chênh lệch hai tỷ lệ độc lập bằng xấp xỉ chuẩn (Wald). Phương pháp chỉ phù hợp khi điều kiện xấp xỉ được đáp ứng; với mẫu nhỏ, tỷ lệ rất gần0/1 hoặc thiết kế phức tạp, chọn phương pháp CI phù hợp hơn.

### Ô 1 — Tính tỷ lệ, chênh lệch, lift và CI

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm

control_n = 10_000
control_converted = 2_000
treatment_n = 10_000
treatment_converted = 2_120

p_control = control_converted / control_n
p_treatment = treatment_converted / treatment_n

absolute_lift = p_treatment - p_control
relative_lift = absolute_lift / p_control

standard_error = np.sqrt(
    p_control * (1 - p_control) / control_n
    + p_treatment * (1 - p_treatment) / treatment_n
)

critical_value = norm.ppf(0.975)
ci_low = absolute_lift - critical_value * standard_error
ci_high = absolute_lift + critical_value * standard_error

z_stat = absolute_lift / standard_error
p_value = 2 * norm.sf(abs(z_stat))

result = pd.DataFrame(
    [{
        "control_rate": p_control,
        "treatment_rate": p_treatment,
        "absolute_lift_pp": absolute_lift * 100,
        "relative_lift_pct": relative_lift * 100,
        "ci_95_low_pp": ci_low * 100,
        "ci_95_high_pp": ci_high * 100,
        "p_value_wald": p_value,
        "estimated_extra_conversions": absolute_lift * treatment_n,
    }]
)

assert np.isclose(p_control, 0.20)
assert np.isclose(p_treatment, 0.212)
assert np.isclose(absolute_lift * 100, 1.2)
assert np.isclose(relative_lift * 100, 6.0)
assert np.isclose(
    absolute_lift * treatment_n,
    120,
)

print(result.round(4))
~~~

Kết quả kỳ vọng: control20,0%, treatment21,2%, chênh lệch+1,2 pp, lift tương đối+6%, CI 95% xấp xỉ[+0,08;+2,32] pp và p-value Wald hai phía khoảng0,036. Làm tròn khi trình bày; giữ giá trị đầy đủ trong bảng tính để đối soát.

### Ô 2 — Tính guardrail cancellation

~~~python
control_cancelled = 200
treatment_cancelled = 220

control_cancel_rate = control_cancelled / control_n
treatment_cancel_rate = treatment_cancelled / treatment_n
cancel_delta_pp = (
    treatment_cancel_rate - control_cancel_rate
) * 100

guardrail = pd.DataFrame(
    [{
        "control_cancel_rate_pct": control_cancel_rate * 100,
        "treatment_cancel_rate_pct": treatment_cancel_rate * 100,
        "delta_pp": cancel_delta_pp,
    }]
)

assert np.isclose(control_cancel_rate, 0.02)
assert np.isclose(treatment_cancel_rate, 0.022)
assert np.isclose(cancel_delta_pp, 0.2)

print(guardrail.round(3))
~~~

Đoạn mã chỉ tính chênh lệch điểm ước lượng. Trước khi tuyên bố guardrail đạt, cần tính CI hoặc kiểm tra theo biên non-inferiority/threshold đã được định nghĩa trước. Không lấy việc p-value không nhỏ hơn0,05 làm bằng chứng rằng hai nhóm tương đương.

### Ô 3 — Tạo bảng KPI cho memo

~~~python
memo_metrics = {
    "primary_metric": "Completed booking within 7 days",
    "control_rate": f"{p_control:.1%}",
    "treatment_rate": f"{p_treatment:.1%}",
    "absolute_lift": f"{absolute_lift * 100:.2f} pp",
    "relative_lift": f"{relative_lift:.1%}",
    "ci_95": f"[{ci_low * 100:.2f}, {ci_high * 100:.2f}] pp",
    "estimated_incremental": int(round(
        absolute_lift * treatment_n
    )),
    "cancellation_delta": f"{cancel_delta_pp:+.2f} pp",
}

assert memo_metrics["estimated_incremental"] == 120
assert memo_metrics["absolute_lift"] == "1.20 pp"

for key, value in memo_metrics.items():
    print(f"{key}: {value}")
~~~

Bảng KPI này hỗ trợ soạn memo, nhưng người viết vẫn phải kiểm tra nhãn, mẫu số, outcome window và giới hạn. Không copy một con số vào trang đề xuất mà bỏ mất metric contract.

## 12. SQL: chuẩn bị bảng bằng chứng ở grain người dùng

Ví dụ PostgreSQL giả định mỗi user chỉ được phân vào một variant trong experiment. Bảng experiment_assignments có một dòng/user/experiment; bảng booking_events có các sự kiện booking canonical. Cần kiểm tra uniqueness trước khi dùng truy vấn.

### Ô 4 — Tạo kết quả user-level cho primary và guardrail

~~~sql
WITH eligible AS (
    SELECT
        user_id,
        variant,
        assigned_at
    FROM experiment_assignments
    WHERE experiment_id = 'EXP-CHECKOUT-2026-04'
      AND eligible_at_assignment = TRUE
      AND assigned_at < :as_of_timestamp - INTERVAL '14 days'
),
user_outcomes AS (
    SELECT
        e.user_id,
        e.variant,
        MAX(
            CASE
                WHEN b.status = 'completed'
                 AND b.created_at >= e.assigned_at
                 AND b.created_at < e.assigned_at + INTERVAL '7 days'
                THEN 1 ELSE 0
            END
        ) AS converted_7d,
        MAX(
            CASE
                WHEN b.cancelled_at >= e.assigned_at
                 AND b.cancelled_at < e.assigned_at + INTERVAL '14 days'
                THEN 1 ELSE 0
            END
        ) AS cancelled_14d
    FROM eligible e
    LEFT JOIN booking_events b
      ON b.user_id = e.user_id
     AND b.created_at >= e.assigned_at
     AND b.created_at < e.assigned_at + INTERVAL '14 days'
    GROUP BY e.user_id, e.variant
)
SELECT
    variant,
    COUNT(*) AS assigned_users,
    SUM(converted_7d) AS converted_users_7d,
    SUM(cancelled_14d) AS cancelled_users_14d,
    SUM(converted_7d)::numeric / NULLIF(COUNT(*), 0)
        AS conversion_rate_7d,
    SUM(cancelled_14d)::numeric / NULLIF(COUNT(*), 0)
        AS cancellation_rate_14d
FROM user_outcomes
GROUP BY variant
ORDER BY variant;
~~~

Truy vấn minh họa cách tạo outcome ở grain người dùng và yêu cầu đủ14 ngày maturity để báo cả primary lẫn guardrail. Trong hệ thống thật cần kiểm tra booking status history, hủy có thể đến sau booking, nhiều booking/user, timezone, event duplication và quy tắc attribution. Nếu bảng booking_events không lưu trạng thái hoàn tất/hủy đúng thời điểm, cần xây canonical outcome table trước.

### Ô 5 — Kiểm tra assignment uniqueness và sample ratio

~~~sql
SELECT
    experiment_id,
    user_id,
    COUNT(*) AS assignment_rows,
    COUNT(DISTINCT variant) AS variant_count
FROM experiment_assignments
WHERE experiment_id = 'EXP-CHECKOUT-2026-04'
GROUP BY experiment_id, user_id
HAVING COUNT(*) <> 1
    OR COUNT(DISTINCT variant) <> 1;
~~~

Kết quả truy vấn kiểm tra phải rỗng nếu giả định một assignment/user được đáp ứng. Ngoài ra, so sánh số lượng được phân nhóm với allocation ratio đã định trước; nếu sample ratio mismatch, dừng diễn giải cho đến khi tìm nguyên nhân. Không tự bỏ các assignment lỗi chỉ để làm kết quả đẹp hơn.

## 13. Review đề xuất trước khi gửi

Trước khi trình, thực hiện bốn lượt review:

### 13.1. Review dữ liệu và thống kê

- Metric có đúng định nghĩa và grain không?
- Numerator/denominator có khớp nguồn không?
- Kỳ dữ liệu đã đủ maturity chưa?
- CI và effect size có được tính đúng không?
- Có sample ratio mismatch, missingness hoặc contamination không?
- Có nhiều primary metrics hoặc phân tích subgroup sau khi xem kết quả không?
- Kết luận có vượt quá thiết kế không?

### 13.2. Review kinh doanh

- Khuyến nghị có giải quyết đúng quyết định không?
- Lợi ích kỳ vọng có so với chi phí và nguồn lực không?
- Có phương án nhỏ hơn hoặc reversibility không?
- Điều kiện thành công/dừng có đo được không?
- Ai có quyền quyết định và ai thực hiện?

### 13.3. Review rủi ro và quản trị

- Có dữ liệu cá nhân không cần thiết trong memo không?
- Đối tượng nhận đề xuất có quyền truy cập không?
- Có ảnh hưởng tới trải nghiệm, fairness hoặc consent không?
- Guardrail và escalation có owner không?
- Quyết định có được ghi lại cùng thời điểm và bằng chứng không?

### 13.4. Review biên tập

- Tiêu đề có nêu quyết định?
- Khuyến nghị có xuất hiện sớm?
- Mỗi con số có metric, kỳ và mẫu số?
- Giới hạn có cụ thể và liên quan?
- Mỗi đầu việc có một A, người R và deadline?
- Có từ ngữ tuyệt đối như “chắc chắn”, “đảm bảo”, “không có rủi ro” mà bằng chứng không hỗ trợ?

## 14. Theo dõi sau quyết định

Đề xuất không kết thúc khi được phê duyệt. Cần ghi lại quyết định thực tế và theo dõi xem giả định có đúng không.

| Mốc | Việc cần làm | Bằng chứng |
| --- | --- | --- |
| Trước rollout | Khóa metric, guardrail, owner, eligibility và kill switch | Approved plan |
| Ngày0 | Ghi release version và thời điểm bắt đầu | Release log |
| Hàng ngày | Theo dõi lỗi, cancellation, support và exposure | Monitoring log |
| Ngày7 | Kiểm tra sơ bộ dữ liệu đã trưởng thành đủ | Interim QA, không tùy tiện dừng vì p-value |
| Ngày14+ | Đánh giá outcome đủ cửa sổ và economics | Final readout |
| Sau quyết định | Ghi mở rộng/dừng/điều chỉnh và lý do | Decision log |

Không liên tục xem kết quả rồi dừng ngay khi p-value vừa nhỏ hơn0,05 nếu thiết kế không cho phép sequential monitoring. Nếu cần theo dõi tuần tự, hãy thiết kế phương pháp và stopping boundary trước.

### 14.1. Decision log tối thiểu

| Trường | Nội dung |
| --- | --- |
| Decision ID | Mã quyết định |
| Ngày/giờ | Thời điểm quyết định |
| Decision owner | Người có quyền phê duyệt |
| Option chosen | Mở rộng, rollout theo giai đoạn hay dừng |
| Evidence version | Readout/query/snapshot |
| Accepted limitations | Các giới hạn đã được chấp nhận |
| Conditions | Guardrails và điều kiện |
| Owners/deadlines | Người thực hiện và thời hạn |
| Review date | Ngày đánh giá lại |
| Outcome | Kết quả sau hành động |

Ghi lại cả trường hợp quyết định đi ngược khuyến nghị của analyst. Analyst cung cấp bằng chứng và giới hạn; decision owner chịu trách nhiệm về lựa chọn kinh doanh.

## 15. Những lỗi thường gặp khi viết đề xuất

| Lỗi | Vì sao gây hiểu nhầm | Cách sửa |
| --- | --- | --- |
| Chỉ ghi “tăng6%” | Không rõ relative hay percentage points | Ghi+1,2 pp và lift tương đối+6% |
| Không ghi mẫu số | Không thể đánh giá quy mô bằng chứng | Ghi2.120/10.000 và2.000/10.000 |
| Chỉ đưa p-value | Không cho biết quy mô và bất định | Báo effect size, CI, n và p nếu cần |
| Gọi quan sát là tác động | Thiết kế không hỗ trợ nhân quả | Dùng ngôn ngữ mô tả hoặc nêu giả định |
| Không ghi giới hạn | Người đọc có thể áp dụng quá phạm vi | Nêu population, maturity, economics |
| Owner là “team” | Không ai chịu trách nhiệm cuối | Ghi một A và deadline |
| Đề xuất không có điều kiện dừng | Rủi ro tăng mà không có kiểm soát | Định nghĩa guardrail và kill switch |
| Dùng số liệu không có nguồn | Không thể audit | Claim ID và evidence register |
| Quá nhiều chi tiết trên một trang | Quyết định chính bị chìm | Đưa kỹ thuật vào appendix |
| Dùng từ chắc chắn | Phóng đại bằng chứng | Nêu estimate và uncertainty |
| Không ghi quyết định thực tế | Không học được từ triển khai | Lưu decision log và review date |
| Đưa dữ liệu cá nhân vào rộng rãi | Tăng rủi ro privacy | Dùng tổng hợp và phân quyền |

## 16. Bài tập thực hành

**Bài 1 — Viết decision statement.** Chuyển câu “Tính năng nhắc thanh toán có tốt không?” thành một câu hỏi quyết định có hành động, đối tượng, thời gian và điều kiện.

**Bài 2 — Tính effect size.** Control có2.000/10.000 chuyển đổi, treatment có2.120/10.000. Tính conversion từng nhóm, chênh lệch pp và relative lift.

**Bài 3 — Diễn giải CI.** Khoảng tin cậy 95% cho chênh lệch conversion là[+0,08;+2,32] pp. Viết một câu giải thích đúng và một cách diễn giải sai cần tránh.

**Bài 4 — Viết phát hiện.** Tạo một câu phát hiện gồm metric, population, window, baseline, effect size và uncertainty từ ví dụ.

**Bài 5 — Viết giới hạn.** Nêu bốn giới hạn quan trọng của ví dụ có thể ảnh hưởng quyết định rollout.

**Bài 6 — Tạo khuyến nghị.** Viết một câu đề xuất rollout theo giai đoạn có KPI, guardrail, thời gian và điều kiện dừng.

**Bài 7 — Giao owner.** Với các đầu việc metric QA, release, cancellation monitoring, unit economics và quyết định rollout, xác định R, A và deadline. Mỗi đầu việc chỉ có một A.

**Bài 8 — Evidence register.** Tạo ba Claim ID cho conversion, cancellation và khuyến nghị; ghi nguồn, loại bằng chứng và giới hạn.

**Bài 9 — Phân biệt bằng chứng.** Nếu conversion tăng trong dữ liệu trước/sau nhưng không có control group, có được viết “tính năng làm tăng conversion” không? Hãy sửa câu.

**Bài 10 — Review guardrail.** Cancellation tăng từ2,0% lên2,2%. Vì sao không thể kết luận guardrail đạt chỉ vì chênh lệch nhỏ hơn0,5 pp?

**Bài 11 — One-page memo.** Viết memo tối đa một trang với decision request, recommendation, findings, limits, owners, deadlines và success/stop conditions.

**Bài 12 — Decision log.** Giả sử Product Manager quyết định chỉ rollout10% thay vì25%. Ghi các trường decision log và cách theo dõi kết quả.

## 17. Đáp án tự đối chiếu

1. **Bài 1:** Ví dụ: “Có nên rollout lời nhắc thanh toán cho thêm25% người dùng đủ điều kiện trong hai tuần tới, nếu conversion đạt ngưỡng đã định và cancellation/support không vượt guardrail?” Câu hỏi phải chỉ rõ người quyết định.

2. **Bài 2:** Control=20,0%; treatment=21,2%; absolute difference=+1,2 pp; relative lift=(21,2/20,0−1)=+6%.

3. **Bài 3:** Đúng: “Ước lượng chênh lệch là+1,2 pp; CI 95% xấp xỉ từ+0,08 đến+2,32 pp theo phương pháp đã chọn.” Sai: “Có95% xác suất treatment chắc chắn tốt hơn” hoặc “hiệu ứng thật nằm trong khoảng này với xác suất95%” theo cách diễn giải tần suất cổ điển.

4. **Bài 4:** “Trong thử nghiệm ngẫu nhiên ở cấp người dùng đủ điều kiện, conversion booking hoàn tất trong7 ngày là21,2% (2.120/10.000) ở treatment so với20,0% (2.000/10.000) ở control, chênh+1,2 pp; CI 95% xấp xỉ[+0,08;+2,32] pp.”

5. **Bài 5:** Chưa có margin/chi phí hỗ trợ; cancellation có điểm ước lượng tăng và cần CI; kết quả chỉ áp dụng cho population thử nghiệm; cần xác nhận randomization/tracking/maturity; thời gian quan sát ngắn có thể bỏ lỡ tác động dài hạn.

6. **Bài 6:** Ví dụ: “Rollout25% trong hai tuần; theo dõi conversion7 ngày, cancellation14 ngày, support contact và contribution margin. Dừng nếu cancellation vượt control hơn0,5 pp hoặc margin gia tăng không dương; chỉ mở rộng khi các guardrail đạt và Product/Finance ký xác nhận.”

7. **Bài 7:** Metric QA: R Data Analyst, A Analytics Lead. Release: R Engineer, A Product Manager. Cancellation monitoring: R Operations Analyst, A Operations Lead. Unit economics: R Finance Analyst, A Finance Lead. Quyết định rollout: R Product Manager, A Product Director. Mỗi hàng có một A; thời hạn được ghi theo lịch dự án.

8. **Bài 8:** F-01 conversion: experiment result table/user-level, bằng chứng thử nghiệm, giới hạn population và CI. G-01 cancellation: matured 14-day outcome table, guardrail, cần CI/threshold. A-01 rollout: decision memo, là khuyến nghị chứ không phải dữ liệu quan sát; cần Product phê duyệt.

9. **Bài 9:** Không. Dùng: “Conversion tăng sau khi triển khai trong giai đoạn quan sát; chưa thể tách tác động tính năng khỏi mùa vụ, traffic mix hoặc thay đổi đồng thời.” Cần control/causal design để kết luận nhân quả.

10. **Bài 10:** Điểm ước lượng chưa cho biết uncertainty và không chứng minh non-inferiority. Cần CI của chênh lệch, ngưỡng guardrail được đăng ký trước, sample maturity và cách xử lý multiple monitoring.

11. **Bài 11:** Memo cần có một decision request rõ, khuyến nghị, phát hiện có mẫu số và CI, giới hạn, bảng owner/R/A/deadline, guardrails và nguồn bằng chứng. Chi tiết phương pháp chuyển vào appendix.

12. **Bài 12:** Ghi decision owner, ngày, option chosen=rollout10%, lý do, evidence version, accepted limitations, guardrails, owner/deadlines, review date và outcome. Theo dõi10% theo cùng metric, maturity và control/holdout nếu thiết kế cho phép; không so đơn giản trước/sau rồi gán nhân quả.

## 18. Checklist trước khi trình và bàn giao

### Quyết định và phát hiện
- [ ] Tiêu đề và decision request nói rõ điều cần phê duyệt.
- [ ] Khuyến nghị xuất hiện sớm và có phạm vi/thời hạn.
- [ ] Mỗi phát hiện có metric, population, window, baseline và denominator.
- [ ] Phân biệt absolute pp với relative percent.
- [ ] Effect size và uncertainty được trình bày cùng nhau.
- [ ] Ngôn ngữ kết luận phù hợp với thiết kế bằng chứng.

### Giới hạn và rủi ro
- [ ] Giới hạn quan trọng được nêu cụ thể, gắn với quyết định.
- [ ] Assumption, limitation và risk được phân biệt.
- [ ] Guardrail, ngưỡng dừng và escalation được xác định.
- [ ] Chưa có dữ liệu thì nói rõ, không tự suy ra lợi nhuận hoặc tác động.
- [ ] Không đưa dữ liệu cá nhân không cần thiết vào memo.

### Owner và thực thi
- [ ] Mỗi deliverable có một người accountable duy nhất.
- [ ] Người thực hiện, người phê duyệt và người tham vấn được phân biệt.
- [ ] Deadline và tiêu chí hoàn thành có thể kiểm tra.
- [ ] Có decision owner và quyền kill switch/escalation.
- [ ] Có lịch review sau triển khai và decision log.

### Bằng chứng và trình bày
- [ ] Claim có Claim ID và nguồn truy vết.
- [ ] Query, notebook, snapshot và metric version được lưu.
- [ ] Dashboard/appendix hỗ trợ kiểm tra nhưng không làm mờ kết luận chính.
- [ ] Một trang dễ đọc, không nhồi chi tiết kỹ thuật.
- [ ] Reviewer dữ liệu, business và governance đã xem các phần liên quan.

## 19. Ghi nhớ

- Đề xuất một trang là công cụ hỗ trợ quyết định, không phải bản tóm tắt mọi thao tác phân tích.
- Bắt đầu bằng quyết định cần phê duyệt; sau đó trình bày khuyến nghị và bằng chứng.
- Phát hiện tốt có metric, population, window, baseline, denominator, effect size và uncertainty.
- Phân biệt điểm phần trăm với phần trăm thay đổi.
- Khoảng tin cậy và p-value không thay thế đánh giá giá trị kinh doanh.
- Giới hạn phải cụ thể, quan trọng và nói rõ ảnh hưởng đến quyết định.
- Khuyến nghị cần hành động, phạm vi, thời gian, KPI, guardrail và điều kiện dừng.
- Mỗi đầu việc có một accountable owner, người thực hiện và deadline.
- Claim cần evidence register; chi tiết kỹ thuật để trong appendix có thể truy vết.
- Analyst chịu trách nhiệm về tính trung thực của bằng chứng; decision owner chịu trách nhiệm về quyết định kinh doanh.
- Sau khi phê duyệt, ghi decision log và đánh giá kết quả so với điều kiện đã định.

Quy trình **“chốt quyết định → chọn phát hiện → lượng hóa hiệu ứng và bất định → nêu giới hạn → đề xuất hành động có điều kiện → gán owner và deadline → liên kết bằng chứng → ghi decision log”** giúp DATA_ANALYTICS chuyển phân tích thành quyết định rõ ràng, có thể thực hiện và có người chịu trách nhiệm.

