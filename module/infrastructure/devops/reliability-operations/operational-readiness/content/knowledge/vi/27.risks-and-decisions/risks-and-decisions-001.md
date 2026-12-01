# Phân loại điểm chưa đạt theo tác động và khả năng xảy ra

Trong quá trình đánh giá mức sẵn sàng vận hành, nhóm thường phát hiện những điểm chưa đạt: một alert chưa route tới on-call, backup chưa được restore thử, quota của nhà cung cấp chưa rõ, một dependency chưa có phương án dự phòng hoặc một test quan trọng chưa thể chạy. Các phát hiện này không có cùng mức độ nguy hiểm. Một thiếu sót nhỏ có thể có workaround rõ ràng; một thiếu sót khác có xác suất thấp nhưng nếu xảy ra sẽ làm mất dữ liệu hoặc ngừng luồng kinh doanh cốt lõi.

Để quyết định đúng, cần phân loại từng điểm chưa đạt dựa trên **tác động nếu xảy ra và khả năng xảy ra trong một khoảng thời gian xác định**. Việc phân loại phải xem xét phạm vi ảnh hưởng, tốc độ lan rộng, khả năng phát hiện, hiệu quả của kiểm soát hiện có, mức độ bất định và khả năng phục hồi. Điểm số hỗ trợ so sánh và ưu tiên; nó không thay thế đánh giá chuyên môn hoặc quyền quyết định của người chịu trách nhiệm.

Trong Operational Readiness Review (ORR), kết quả phân loại giúp xác định phát hiện nào là blocker, phát hiện nào cần khắc phục trước production, phát hiện nào có thể được giảm thiểu hoặc chấp nhận có thời hạn. Mỗi quyết định phải có bằng chứng, owner, thời hạn và điều kiện xem xét lại.

## 1. Phân biệt điểm chưa đạt, vấn đề hiện hữu và rủi ro

Trước khi chấm điểm, cần xác định đúng bản chất của phát hiện:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Gap / điểm chưa đạt | Yêu cầu hoặc kiểm soát chưa được đáp ứng đầy đủ | Chưa có bằng chứng diễn tập restore |
| Nonconformity | Thực tế không đáp ứng một yêu cầu hoặc tiêu chí đã xác định | On-call roster không có backup như policy yêu cầu |
| Issue / sự cố hiện hữu | Một vấn đề đã xảy ra hoặc đang gây tác động | Alert P1 không gọi được người trực |
| Risk / rủi ro | Khả năng một sự kiện trong tương lai gây hậu quả | Sự cố P1 tiếp theo có thể không được acknowledge đúng hạn |
| Assumption / giả định | Điều được xem là đúng nhưng chưa có bằng chứng đủ mạnh | Provider sẽ duy trì quota hiện tại trong mùa cao điểm |
| Limitation / giới hạn | Điều kiện làm giảm khả năng kiểm chứng hoặc kiểm soát | Chỉ thử restore trên dataset nhỏ |

Một issue hiện hữu cần được xử lý ngay theo incident hoặc defect process. Đồng thời, issue có thể cho thấy một risk rộng hơn. Ví dụ, một lần page thất bại là issue; khả năng mọi P1 ngoài giờ đều không được gọi đúng người là risk cần đánh giá.

Không gán xác suất cho một sự cố đã xảy ra như thể nó chỉ có thể xảy ra trong tương lai. Ghi nhận issue và đánh giá riêng nguy cơ tái diễn, lan rộng hoặc gây hậu quả tiếp theo.

## 2. Viết phát hiện thành một mô tả rủi ro rõ ràng

Một risk statement nên nêu nguyên nhân, sự kiện có thể xảy ra và hậu quả:

**Do [nguyên nhân/điều kiện], có thể xảy ra [sự kiện], dẫn đến [hậu quả].**

Ví dụ:

- Do backup chưa từng được restore thử, có thể không khôi phục được database trong RTO, dẫn đến gián đoạn xử lý đơn hàng vượt cam kết.
- Do quota provider được chia sẻ với batch job, có thể luồng thanh toán bị throttling vào giờ cao điểm, dẫn đến giao dịch thất bại.
- Do alert không có tuyến backup, có thể sự cố P1 không được acknowledge khi primary on-call không phản hồi, dẫn đến thời gian khôi phục kéo dài.

Tránh mô tả quá chung như “có rủi ro về database” hoặc “monitoring chưa tốt”. Mô tả tốt phải giúp người review hiểu điều gì có thể xảy ra, với điều kiện nào và ai bị ảnh hưởng.

## 3. Xác định phạm vi và đối tượng chịu tác động

Tác động không chỉ là số lượng server hoặc component. Cần xem xét:

- Dịch vụ, chức năng và business workflow bị ảnh hưởng.
- Khách hàng, tenant, người dùng hoặc khu vực địa lý.
- Dữ liệu, giao dịch, tài sản hoặc thông tin nhạy cảm.
- Dependency và service downstream.
- Nghĩa vụ hợp đồng, SLA/SLO và yêu cầu pháp lý.
- Nhóm vận hành, support desk và nhà cung cấp.
- Khả năng lan từ một thành phần sang toàn hệ thống.
- Thời điểm xảy ra, ví dụ giờ cao điểm hoặc kỳ chốt sổ.

Một lỗi chỉ ảnh hưởng một tenant vẫn có thể có tác động nghiêm trọng nếu tenant đó xử lý giao dịch quan trọng. Ngược lại, một cảnh báo dashboard bị sai có thể ảnh hưởng nhiều người xem nhưng không trực tiếp làm gián đoạn dịch vụ.

Phải phân biệt phạm vi đã biết với phạm vi chưa xác định. Nếu chưa thể xác định blast radius, ghi rõ mức độ bất định và tránh chấm tác động thấp chỉ vì chưa có bằng chứng về phạm vi rộng.

## 4. Đánh giá tác động theo nhiều chiều

Impact là hậu quả nếu risk xảy ra. Nên đánh giá nhiều chiều thay vì chỉ dùng một thước đo như downtime.

| Chiều tác động | Câu hỏi đánh giá |
|---|---|
| Availability | Dịch vụ hoặc chức năng ngừng hoạt động bao lâu và ở phạm vi nào? |
| Data integrity | Có mất, trùng, sai lệch hoặc không thể đối soát dữ liệu không? |
| Confidentiality/security | Có lộ dữ liệu, mất quyền kiểm soát hoặc truy cập trái phép không? |
| Financial | Có mất doanh thu, phát sinh chi phí hoặc giao dịch sai không? |
| Customer/business | Khách hàng có thể tiếp tục công việc hay có workaround không? |
| Compliance/legal | Có vi phạm nghĩa vụ hợp đồng, quy định hoặc thời hạn báo cáo không? |
| Safety | Có nguy cơ ảnh hưởng con người hoặc tài sản không? |
| Reputation | Có thể làm suy giảm niềm tin hoặc gây ảnh hưởng công khai không? |
| Recovery | Có thể phục hồi trong RTO/RPO và nguồn lực hiện có không? |
| Operational load | Đội vận hành có đủ năng lực xử lý và duy trì workaround không? |

Chọn mức impact theo chiều nghiêm trọng nhất có cơ sở, hoặc theo quy tắc tổng hợp đã được tổ chức phê duyệt. Không lấy trung bình các chiều để làm nhẹ một hậu quả nghiêm trọng như mất dữ liệu hoặc vi phạm an toàn.

## 5. Xác định thang mức tác động

Một thang năm mức có thể được dùng làm điểm khởi đầu:

| Mức | Tên | Mô tả tham khảo |
|---|---|---|
| 1 | Không đáng kể | Ảnh hưởng rất nhỏ, không làm gián đoạn workflow quan trọng, có thể xử lý trong hoạt động thường nhật |
| 2 | Thấp | Ảnh hưởng giới hạn, workaround rõ, không vi phạm cam kết quan trọng |
| 3 | Trung bình | Một chức năng hoặc nhóm người dùng bị suy giảm; cần phối hợp xử lý và có thể ảnh hưởng SLO |
| 4 | Cao | Nhiều khách hàng hoặc luồng quan trọng bị ảnh hưởng; có nguy cơ vi phạm SLA/RTO hoặc mất dữ liệu có thể phục hồi |
| 5 | Nghiêm trọng | Dịch vụ cốt lõi ngừng diện rộng, mất dữ liệu không thể khôi phục, ảnh hưởng an toàn hoặc vi phạm nghiêm trọng |

Các ngưỡng thời gian, số khách hàng và giá trị tài chính cần được định nghĩa theo từng tổ chức và service tier. Không sử dụng mô tả chung này như một policy bắt buộc cho mọi hệ thống.

Nếu một risk có thể gây tác động mức 5 dù xác suất thấp, cần giữ mức impact cao. Xác suất thấp không làm thay đổi mức độ hậu quả nếu sự kiện thực sự xảy ra.

## 6. Đánh giá khả năng xảy ra trong một khoảng thời gian

Likelihood là khả năng risk xảy ra trong một khoảng thời gian hoặc điều kiện xác định. Không nên chấm “có thể” mà không nêu thời hạn.

Ví dụ thang năm mức:

| Mức | Tên | Mô tả tham khảo |
|---|---|---|
| 1 | Hiếm | Chỉ xảy ra trong điều kiện đặc biệt; chưa có dấu hiệu gần đây và kiểm soát đã được chứng minh |
| 2 | Ít khả năng | Có thể xảy ra nhưng không thường xuyên; cần nhiều điều kiện cùng xuất hiện |
| 3 | Có thể | Có tiền lệ hoặc điều kiện kích hoạt có thể xuất hiện trong hoạt động bình thường |
| 4 | Khả năng cao | Đã có dấu hiệu lặp lại, kiểm soát yếu hoặc điều kiện kích hoạt thường xuyên |
| 5 | Gần như chắc chắn | Điều kiện kích hoạt xuất hiện thường xuyên hoặc sự kiện đã lặp lại nhiều lần trong time horizon đánh giá |

Thang này phải gắn với time horizon, ví dụ trong 12 tháng tới hoặc trong một chu kỳ vận hành. Với release readiness, có thể đánh giá khả năng xảy ra trong giai đoạn rollout và thời gian vận hành ban đầu.

Không coi “chưa từng xảy ra” là bằng chứng đủ để chấm Hiếm. Có thể tổ chức chưa từng quan sát vì monitoring yếu, thời gian hoạt động ngắn hoặc điều kiện chưa từng được kiểm thử.

## 7. Dùng bằng chứng để ước lượng likelihood

Các nguồn bằng chứng có thể gồm:

- Incident và problem history.
- Alert, metric, log và trace.
- Tần suất lỗi của dependency/provider.
- Kết quả load, resilience, failover và restore test.
- Tốc độ tiêu thụ quota hoặc capacity.
- Tỷ lệ thao tác thủ công sai.
- Kết quả audit và access review.
- Change failure rate và rollback history.
- Số lần vi phạm SLO hoặc error budget.
- Điều kiện môi trường, mùa vụ và business calendar.

Ghi rõ khoảng thời gian dữ liệu, độ đầy đủ và nguồn. Nếu log chỉ được lưu 7 ngày, không nên kết luận không có incident trong cả năm.

Với hệ thống mới chưa có lịch sử, dùng threat/failure analysis, dữ liệu từ dependency tương tự, test có kiểm soát và đánh giá chuyên gia. Đánh dấu mức tin cậy thấp nếu ước lượng dựa nhiều vào giả định.

## 8. Phân biệt likelihood với detectability và tốc độ lan rộng

Likelihood trả lời sự kiện có thể xảy ra đến đâu. Detectability trả lời nhóm có phát hiện kịp thời không. Velocity mô tả tốc độ tác động lan rộng hoặc trở nên nghiêm trọng.

Ba yếu tố có liên quan nhưng không nên gộp thành một khái niệm:

- Một lỗi có xác suất thấp nhưng khó phát hiện có thể tồn tại lâu trước khi gây hậu quả.
- Một lỗi dễ xảy ra nhưng được phát hiện và tự phục hồi nhanh có thể có residual impact thấp hơn.
- Một lỗi có thể lan rộng trong vài giây cần containment nhanh hơn một lỗi tăng dần trong nhiều ngày.

Nếu dùng detectability hoặc velocity để điều chỉnh priority, hãy ghi riêng các điểm và quy tắc tổng hợp. Không âm thầm tăng likelihood chỉ vì hậu quả khó phát hiện.

## 9. Phân biệt rủi ro vốn có và rủi ro còn lại

Đánh giá nên xem xét kiểm soát hiện có:

- **Inherent risk:** mức rủi ro trước khi tính tới các kiểm soát.
- **Control effectiveness:** mức độ kiểm soát có thể ngăn, phát hiện hoặc giảm tác động.
- **Residual risk:** mức rủi ro còn lại sau khi tính tới kiểm soát đang hoạt động và có bằng chứng.

Ví dụ, một database có nguy cơ mất dữ liệu do lỗi storage. Replication và backup có thể giảm khả năng mất dữ liệu lâu dài; nhưng nếu backup chưa từng restore thử, không thể coi kiểm soát đã chứng minh hiệu quả đầy đủ.

Không giảm điểm residual risk chỉ vì một control được ghi trong tài liệu. Cần bằng chứng rằng control được triển khai đúng, có owner, được giám sát và đã kiểm thử trong điều kiện phù hợp.

## 10. Đánh giá chất lượng của kiểm soát

Với từng control, xem xét:

- Thiết kế có xử lý đúng failure mode không?
- Control có được triển khai ở mọi phạm vi cần thiết không?
- Có thể bị bypass hoặc vô hiệu hóa không?
- Có log/metric để chứng minh hoạt động không?
- Có người nhận cảnh báo khi control thất bại không?
- Đã được test trong môi trường và điều kiện đại diện chưa?
- Có phụ thuộc vào cùng failure domain với thành phần cần bảo vệ không?
- Có lịch review, bảo trì và owner không?

Có thể phân loại control là Effective, Partially effective, Ineffective hoặc Not verified. Nếu chưa xác minh, không coi là Effective.

Một control có thể giảm likelihood nhưng không giảm impact. Ví dụ, backup có thể tăng khả năng phục hồi sau data corruption nhưng không ngăn corruption xảy ra. Phân tích phải chỉ rõ control tác động vào phần nào của risk.

## 11. Ma trận impact và likelihood

Ma trận 5x5 giúp nhóm sắp xếp rủi ro theo hai chiều. Một cách tính đơn giản là nhân điểm impact với likelihood:

\[
Risk\ Score = Impact \times Likelihood
\]

Ví dụ phân vùng:

| Điểm | Nhóm tham khảo |
|---:|---|
| 1–4 | Thấp |
| 5–9 | Trung bình |
| 10–16 | Cao |
| 17–25 | Nghiêm trọng |

Ngưỡng trên chỉ là ví dụ. Tổ chức cần phê duyệt thang điểm, vùng màu, quy tắc override và mức risk appetite. Không dùng phép nhân như xác suất thống kê chính xác; đây là công cụ xếp hạng định tính.

### Ma trận tham khảo

| Likelihood ↓ / Impact → | 1 Không đáng kể | 2 Thấp | 3 Trung bình | 4 Cao | 5 Nghiêm trọng |
|---|---:|---:|---:|---:|---:|
| 5 Gần như chắc chắn | 5 | 10 | 15 | 20 | 25 |
| 4 Khả năng cao | 4 | 8 | 12 | 16 | 20 |
| 3 Có thể | 3 | 6 | 9 | 12 | 15 |
| 2 Ít khả năng | 2 | 4 | 6 | 8 | 10 |
| 1 Hiếm | 1 | 2 | 3 | 4 | 5 |

Ma trận không được dùng để hạ thấp các rủi ro có hậu quả không thể chấp nhận. Ví dụ, một risk impact mức 5 có thể cần escalation bắt buộc ngay cả khi likelihood mức 1.

## 12. Quy tắc override và điều kiện không chấp nhận

Một số phát hiện cần được xử lý theo ngưỡng bắt buộc, không phụ thuộc tổng điểm:

- Vi phạm pháp lý hoặc hợp đồng trọng yếu.
- Nguy cơ gây hại tới con người hoặc tài sản.
- Mất dữ liệu quan trọng không có phương án phục hồi được chứng minh.
- Quyền truy cập production không được kiểm soát.
- Không có khả năng phát hiện hoặc ứng phó với sự cố critical.
- Không đáp ứng điều kiện bắt buộc của service tier hoặc khách hàng.
- Không có owner chịu trách nhiệm cho dịch vụ hoặc rủi ro trọng yếu.

Quy tắc override cần được ghi trong policy. Khi áp dụng, nêu rõ tiêu chí nào bị kích hoạt và người có thẩm quyền quyết định.

Không dùng điểm trung bình để bù trừ một failure nghiêm trọng bằng nhiều tiêu chí ít quan trọng đã đạt.

## 13. Ưu tiên xử lý khi có nhiều điểm chưa đạt

Khi có nhiều findings, ưu tiên dựa trên:

- Residual risk và mức vượt risk appetite.
- Tác động tới workflow critical và khách hàng.
- Thời gian còn lại trước production hoặc sự kiện kinh doanh.
- Tốc độ risk có thể trở thành incident.
- Khả năng phát hiện và containment.
- Dependency chung khiến nhiều findings có thể xảy ra cùng lúc.
- Chi phí và thời gian xử lý.
- Mức độ chắc chắn của bằng chứng.

Một finding có điểm trung bình nhưng là prerequisite cho nhiều thành phần khác có thể cần xử lý trước. Ví dụ, thiếu quyền break-glass có thể làm mọi kế hoạch DR khác không thể thực hiện.

Nên phân biệt priority của action với risk rating. Risk rating mô tả mức rủi ro; priority mô tả thứ tự thực hiện công việc. Một risk cao có thể cần action khẩn cấp, nhưng action có thể phải chia thành containment trước và permanent fix sau.

## 14. Các lựa chọn xử lý rủi ro

Sau khi đánh giá, tổ chức có thể chọn một hoặc kết hợp nhiều cách:

| Treatment | Ý nghĩa | Ví dụ |
|---|---|---|
| Avoid | Thay đổi kế hoạch để loại bỏ hoạt động tạo risk | Không bật chức năng chưa có kiểm soát dữ liệu |
| Mitigate / Reduce | Giảm likelihood hoặc impact | Thêm alert, rate limit, backup hoặc failover |
| Transfer / Share | Chuyển hoặc chia sẻ một phần hậu quả theo hợp đồng/bảo hiểm | Hợp đồng support với provider |
| Accept | Chấp nhận residual risk trong giới hạn thẩm quyền | Chấp nhận một chức năng phụ chưa tối ưu trong thời hạn |
| Defer | Hoãn hoạt động hoặc quyết định tới khi có thêm bằng chứng | Chưa rollout region mới trước khi test quota |

Transfer không loại bỏ trách nhiệm vận hành. Thuê provider hoặc mua bảo hiểm không làm biến mất tác động tới khách hàng hay nghĩa vụ của service owner.

Acceptance phải có lý do và thời hạn. Defer phải có điều kiện để ra quyết định lại, không để phát hiện treo vô hạn.

## 15. Lập kế hoạch xử lý có thể kiểm chứng

Một remediation plan nên nêu:

- Risk/finding ID.
- Treatment được chọn.
- Hành động cụ thể và phạm vi.
- Owner và người hỗ trợ.
- Priority và deadline.
- Dependency và prerequisite.
- Expected risk reduction.
- Acceptance criteria.
- Bằng chứng cần cung cấp.
- Kế hoạch kiểm thử lại.
- Residual risk dự kiến sau khi hoàn thành.

Ví dụ:

| Finding | Hành động | Bằng chứng đóng |
|---|---|---|
| Backup chưa restore thử | Thực hiện restore rehearsal với dataset đại diện | Restore report, integrity check và RTO/RPO đo được |
| Alert P1 thiếu backup route | Cấu hình escalation tới backup on-call | Page test được acknowledge bởi primary/backup |
| Quota provider chưa rõ | Xác nhận quota scope/reset và thử throttling | Provider confirmation, test 429 và dashboard |
| Không có rollback boundary cho migration | Rehearse migration và xác định điểm không thể rollback | Migration plan, decision gate và recovery test |

Không đóng finding chỉ vì action đã được giao hoặc code đã merge. Cần xác minh acceptance criteria và cập nhật residual risk bằng bằng chứng mới.

## 16. Chấp nhận rủi ro có điều kiện

Risk acceptance là quyết định có chủ ý của người có thẩm quyền rằng residual risk được phép tồn tại trong phạm vi và thời gian xác định.

Một acceptance record cần:

- Risk ID và mô tả.
- Impact, likelihood, rating và mức tin cậy.
- Control hiện có và residual risk.
- Lý do chưa xử lý trước production.
- Workaround/mitigation và giới hạn của chúng.
- Người chịu trách nhiệm risk (risk owner).
- Người chấp nhận có thẩm quyền.
- Phạm vi service, tenant, region hoặc release.
- Ngày bắt đầu, ngày hết hạn và review date.
- Trigger khiến acceptance mất hiệu lực.
- Kế hoạch xử lý lâu dài và ngân sách/nguồn lực nếu có.

Acceptance không được ngầm hiểu là phê duyệt vĩnh viễn. Khi hết hạn, thay đổi kiến trúc, tăng tải hoặc xảy ra incident liên quan, phải đánh giá lại.

## 17. Phân biệt risk owner và action owner

Hai vai trò này có thể khác nhau:

- **Risk owner:** chịu trách nhiệm theo dõi risk, lựa chọn treatment và bảo đảm risk nằm trong tolerance.
- **Action owner:** thực hiện công việc cụ thể để xử lý hoặc giảm risk.

Ví dụ, Service Owner có thể là risk owner của nguy cơ không đạt RTO; Platform Team là action owner triển khai backup/restore automation. Service Owner vẫn chịu trách nhiệm xác nhận residual risk sau khi action hoàn tất.

Không chuyển toàn bộ trách nhiệm risk sang nhóm kỹ thuật chỉ vì nhóm đó đang triển khai biện pháp.

## 18. Escalation theo mức rủi ro

Risk cần được escalation khi:

- Rating vượt ngưỡng được phép.
- Impact có thể vượt risk appetite.
- Không có owner hoặc owner không có thẩm quyền xử lý.
- Deadline remediation bị trễ.
- Residual risk tăng do thay đổi tải, kiến trúc hoặc dependency.
- Có incident hoặc near miss cho thấy likelihood cao hơn dự kiến.
- Bằng chứng mới làm thay đổi đánh giá.
- Risk liên quan nhiều service hoặc nhiều đơn vị.

Escalation path có thể gồm Service Owner, Engineering Manager, Security/Compliance, Business Owner, Risk Committee hoặc người phê duyệt release. Tên vai trò tùy cơ cấu tổ chức; trách nhiệm và thời hạn phản hồi cần rõ.

Risk nghiêm trọng không nên chờ tới buổi ORR định kỳ nếu cần hành động ngay. Có thể mở escalation khẩn cấp và cập nhật hồ sơ sau khi đã kiểm soát tác động.

## 19. Gắn risk với readiness decision

Risk rating hỗ trợ nhưng không tự động quyết định Go/No-go. Quyết định cần xét:

- Các yêu cầu bắt buộc có đạt không?
- Residual risk có nằm trong tolerance không?
- Có mitigation đủ hiệu quả và được kiểm thử không?
- Có thể phát hiện và containment nếu risk xảy ra không?
- Người chấp nhận có đủ thẩm quyền không?
- Acceptance có giới hạn phạm vi và thời gian không?
- Các điều kiện trước release có thể xác minh không?

Một cách phân loại quyết định tham khảo:

| Quyết định | Điều kiện |
|---|---|
| Go | Các gate bắt buộc đạt; residual risk trong tolerance và có owner |
| Conditional Go | Còn risk được chấp nhận đúng thẩm quyền, có mitigation, deadline và trigger rõ |
| Hold | Cần thêm bằng chứng hoặc hoàn tất action trước khi quyết định |
| No-go | Có blocker bắt buộc, risk vượt tolerance hoặc không có biện pháp an toàn |

Conditional Go không phải cách đổi tên cho No-go. Điều kiện phải cụ thể, đo được, có owner và không vi phạm một yêu cầu bắt buộc.

## 20. Quản lý risk register

Risk register là nguồn theo dõi tập trung các rủi ro và quyết định. Một bản ghi nên có:

| Trường | Nội dung |
|---|---|
| Risk ID | Định danh ổn định |
| Title/statement | Mô tả nguyên nhân, sự kiện và hậu quả |
| Service/scope | Service, region, tenant hoặc workflow |
| Category | Availability, data, security, dependency, capacity, operations... |
| Impact | Mức và chiều tác động |
| Likelihood | Mức, time horizon và cơ sở |
| Inherent rating | Đánh giá trước kiểm soát |
| Controls | Kiểm soát hiện có và evidence |
| Residual rating | Đánh giá sau kiểm soát |
| Confidence/uncertainty | Độ tin cậy và điều chưa biết |
| Treatment | Avoid, mitigate, transfer, accept hoặc defer |
| Risk owner | Người chịu trách nhiệm risk |
| Action owner | Người thực hiện từng action |
| Due/review/expiry | Các mốc thời gian |
| Status | Open, treating, accepted, monitoring, closed hoặc expired |
| Decision/evidence | Quyết định và liên kết bằng chứng |

Không xóa risk đã đóng nếu cần lịch sử. Chuyển trạng thái và ghi bằng chứng đóng để có thể truy vết thay đổi theo thời gian.

## 21. Theo dõi thay đổi của risk theo thời gian

Risk rating có thể thay đổi khi:

- Traffic hoặc số khách hàng tăng.
- SLO, RTO, RPO hoặc hợp đồng thay đổi.
- Provider giảm quota hoặc thay support tier.
- Thêm dependency hoặc region.
- Alert/backup/control bị lỗi.
- Có incident, near miss hoặc audit finding mới.
- Action remediation bị trễ hoặc không đạt.
- Một control hết hạn hoặc mất owner.

Nên xác định trigger review theo sự kiện và chu kỳ định kỳ. Risk được chấp nhận cần được xem lại trước expiry, không đợi tới lúc có incident.

Theo dõi trend giúp nhận ra risk đang tăng dù điểm rating hiện tại chưa vượt ngưỡng. Ví dụ, quota còn 40% nhưng tốc độ tiêu thụ tăng gấp ba có thể khiến quota cạn trước kỳ reset.

## 22. Ghi nhận uncertainty và chất lượng dữ liệu

Điểm số có thể tạo cảm giác chính xác hơn thực tế. Cần ghi mức tin cậy:

- **High confidence:** dữ liệu đầy đủ, kiểm soát đã được test và điều kiện tương đối ổn định.
- **Medium confidence:** có bằng chứng nhưng còn một số giả định hoặc phạm vi chưa bao phủ.
- **Low confidence:** dữ liệu thiếu, môi trường không đại diện hoặc kiểm soát chưa được xác minh.

Với confidence thấp, không tự động tăng hoặc giảm likelihood. Ghi riêng phần chưa biết, dùng kịch bản thận trọng để lập kế hoạch nếu cần, bổ sung test/dữ liệu và giữ trạng thái chưa thể kết luận cho tới khi có cơ sở đánh giá.

Ghi rõ ai đánh giá, thời điểm, nguồn dữ liệu và giả định. Nếu nhiều chuyên gia đưa ra đánh giá khác nhau, lưu ý kiến bất đồng và cơ sở thay vì chỉ giữ một điểm trung bình.

## 23. Ví dụ phân loại các điểm chưa đạt

### Ví dụ A: Dashboard phụ thiếu một biểu đồ

- Impact: thấp, không ảnh hưởng phát hiện incident vì alert và metric chính vẫn hoạt động.
- Likelihood: thường xuyên thiếu biểu đồ trong một số lần xem.
- Treatment: sửa dashboard theo backlog; có thể không phải blocker nếu có cách xem metric thay thế.
- Decision: chấp nhận có thời hạn với owner và deadline.

### Ví dụ B: Backup chưa có bằng chứng restore

- Impact: nghiêm trọng nếu mất database và không đạt RTO/RPO.
- Likelihood: chưa rõ; chưa có bằng chứng corruption/restore failure nhưng cũng chưa kiểm chứng quy trình.
- Confidence: thấp do chưa diễn tập.
- Treatment: restore rehearsal với dữ liệu đại diện, kiểm tra integrity và đo RTO/RPO.
- Decision: thường là Hold/No-go cho dịch vụ có dữ liệu critical cho tới khi có bằng chứng hoặc risk acceptance cấp phù hợp.

### Ví dụ C: Provider quota dùng chung giữa batch và giao dịch

- Impact: cao nếu luồng giao dịch bị throttling.
- Likelihood: có thể/cao nếu batch chạy cùng giờ cao điểm.
- Controls: chưa có reservation hoặc distributed limiter.
- Treatment: tách quota pool nếu được, giảm batch, thêm limiter và cảnh báo usage.
- Decision: Conditional Go chỉ khi mitigation được kiểm thử và owner chấp nhận residual risk.

### Ví dụ D: Primary on-call không có backup

- Impact: cao hoặc nghiêm trọng với service 24x7.
- Likelihood: phụ thuộc lịch nghỉ, khả năng mất kết nối và tần suất page.
- Treatment: bổ sung backup rotation, kiểm thử paging và cập nhật escalation.
- Decision: không đạt yêu cầu coverage bắt buộc nếu không có phương án thay thế đã được duyệt.

Các ví dụ minh họa cách lập luận. Rating cuối cùng cần dựa trên service tier, dữ liệu thực tế và risk policy.

## 24. Ví dụ risk register

~~~yaml
risks:
  - id: RISK-OPS-021
    statement: "Do chưa restore thử, database có thể không phục hồi trong RTO, dẫn đến gián đoạn giao dịch."
    scope: "orders-production"
    category: data-recovery
    assessment:
      impact: 5
      likelihood: 3
      inherent_score: 15
      confidence: low
    controls:
      - name: daily-backup
        effectiveness: partially-verified
        evidence: "backup-job-report"
    residual:
      impact: 5
      likelihood: 3
      score: 15
    treatment: mitigate
    risk_owner: service-owner
    actions:
      - id: ACT-OPS-088
        owner: database-team
        due: "2026-12-10"
        acceptance: "Restore rehearsal meets approved RTO/RPO"
    decision:
      status: hold
      approver: service-readiness-owner
~~~

Đây là ví dụ cấu trúc, không phải schema bắt buộc. Các điểm số và tên owner là giả định minh họa; hồ sơ thực tế phải dùng ID, evidence reference và người có thẩm quyền thật.

## 25. Những lỗi thường gặp khi phân loại rủi ro

- **Chỉ chấm likelihood:** bỏ qua hậu quả nghiêm trọng nếu sự kiện xảy ra.
- **Chỉ chấm impact:** không phân biệt risk thường xuyên với risk rất hiếm.
- **Không nêu time horizon:** điểm likelihood không thể so sánh.
- **Dùng trung bình để che hậu quả nghiêm trọng:** một chiều impact mức 5 bị làm nhẹ.
- **Coi chưa từng xảy ra là Hiếm:** monitoring yếu có thể khiến sự kiện không được ghi nhận.
- **Giảm điểm vì có tài liệu:** control chưa triển khai hoặc chưa kiểm thử.
- **Nhầm issue với risk:** vấn đề đang xảy ra không được xử lý như incident.
- **Không ghi uncertainty:** điểm số có vẻ chắc chắn dù dữ liệu thiếu.
- **Không phân biệt risk owner và action owner:** không ai chịu trách nhiệm residual risk.
- **Chấp nhận vô thời hạn:** exception không có expiry hoặc trigger review.
- **Dùng risk score làm quyết định tự động:** bỏ qua policy, risk appetite và quyền phê duyệt.
- **Không cập nhật sau thay đổi:** rating cũ không còn phản ánh tải và dependency hiện tại.

## 26. Đưa phân loại risk vào Operational Readiness Review

ORR cần xác nhận các điểm chưa đạt đã được mô tả, đánh giá và quyết định theo đúng mức độ tác động.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Finding quality | Gap, issue, nonconformity và risk có được phân biệt không? | Finding register và risk statements |
| Impact | Ảnh hưởng tới khách hàng, dữ liệu, SLA, an toàn và business flow ra sao? | BIA, impact assessment và service tier |
| Likelihood | Có time horizon và bằng chứng lịch sử/test không? | Incident history, telemetry và test result |
| Controls | Control có hiệu quả và đã được xác minh chưa? | Control evidence, audit và exercise report |
| Residual risk | Risk sau kiểm soát có nằm trong tolerance không? | Risk matrix và residual assessment |
| Uncertainty | Assumption và phần chưa biết được công khai chưa? | Limitation/assumption register |
| Treatment | Có phương án tránh, giảm, chuyển hoặc chấp nhận không? | Remediation plan và mitigation evidence |
| Ownership | Risk owner và action owner có được chỉ định không? | RACI và action tracker |
| Acceptance | Người chấp nhận có thẩm quyền, phạm vi và expiry rõ không? | Risk acceptance record |
| Escalation | Risk vượt ngưỡng có được đưa tới đúng cấp không? | Escalation record và decision log |
| Readiness | Go/conditional/hold/no-go dựa trên gate nào? | ORR decision record |
| Review | Risk có trigger cập nhật và ngày xem xét lại không? | Risk register và review schedule |

Trước buổi review, Service Owner nên chuẩn bị finding register, impact/likelihood rationale, control evidence, residual risk, remediation plan, acceptance record và đề xuất quyết định. Các phát hiện có impact nghiêm trọng, confidence thấp hoặc liên quan yêu cầu bắt buộc cần được nêu rõ cho người ra quyết định.

Nếu chưa có đủ bằng chứng để ước lượng likelihood, không tự điền một điểm thấp. Ghi uncertainty, xác định dữ liệu/test cần bổ sung và quyết định có cần Hold hay escalation.

## 27. Checklist phân loại điểm chưa đạt

1. Phát hiện được phân biệt là gap, nonconformity, issue, risk, assumption hay limitation.
2. Risk statement nêu nguyên nhân, sự kiện và hậu quả.
3. Service, workflow, khách hàng, dữ liệu và dependency chịu tác động được xác định.
4. Impact được đánh giá theo availability, integrity, security, financial, compliance và operational dimensions.
5. Likelihood có time horizon rõ.
6. Likelihood dựa trên incident history, telemetry, test hoặc giả định được ghi nhận.
7. Detectability, velocity và blast radius được xem xét riêng.
8. Inherent risk và residual risk được phân biệt.
9. Control effectiveness có bằng chứng, không chỉ mô tả trên tài liệu.
10. Risk matrix, score bands và override rules theo policy đã duyệt.
11. Risk vượt appetite hoặc ngưỡng bắt buộc được escalation.
12. Treatment có mục tiêu, owner, deadline và acceptance criteria.
13. Risk owner và action owner được chỉ định riêng khi cần.
14. Risk acceptance có người đúng thẩm quyền, scope, expiry và review trigger.
15. Confidence, uncertainty và assumptions được công khai.
16. Go/conditional go/hold/no-go gắn với readiness gate và evidence.
17. Risk register giữ lịch sử và được cập nhật khi tải, kiến trúc hoặc dependency đổi.
18. Finding đóng chỉ khi có bằng chứng và residual risk được đánh giá lại.

Phân loại điểm chưa đạt theo tác động và khả năng xảy ra giúp nhóm tập trung xử lý những rủi ro có thể làm dịch vụ không đáp ứng cam kết vận hành. Khi đánh giá dựa trên phạm vi, dữ liệu, hiệu quả kiểm soát và mức độ bất định; đồng thời gắn mỗi quyết định với owner, thời hạn và bằng chứng, ORR có thể đưa ra quyết định triển khai rõ ràng và có trách nhiệm.
