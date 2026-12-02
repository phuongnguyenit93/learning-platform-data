# Tránh hạ cấp chỉ vì đã có biện pháp giảm thiểu tạm thời

Một incident có thể chuyển từ 40% request thất bại xuống 1% sau khi đội vận hành đổi tuyến lưu lượng, vô hiệu hóa một tính năng hoặc áp dụng rollback. Đó là tín hiệu **giảm thiểu có hiệu quả bước đầu**, không tự động chứng minh sự cố đã hết nghiêm trọng. Có thể một nhóm khách hàng vẫn bị chặn, dữ liệu đã bị ghi sai chưa được xử lý, hệ thống dự phòng sắp quá tải hoặc biện pháp tạm thời chỉ duy trì được trong vài giờ. Nếu Incident Commander (IC) hạ severity ngay khi thấy biểu đồ “xanh”, đội ứng cứu có nguy cơ rút nguồn lực quá sớm và để sự cố tái phát với hậu quả lớn hơn.

Bài này thuộc chương **Phân cấp và ưu tiên** của module **DEVOPS_INCIDENT_MANAGEMENT**, kết nối kỹ năng đánh giá tác động với Incident Command, điều tra và giảm thiểu, xác nhận khôi phục, truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cập nhật runbook và diễn tập ứng phó.

> **Nguyên tắc:** **Biện pháp đã triển khai ≠ tác động đã chấm dứt ≠ dữ liệu đã đúng ≠ đủ điều kiện đóng hoặc hạ mức.** Việc hạ severity, nếu chính sách cho phép, cần dựa trên bằng chứng tích cực về tác động người dùng, độ ổn định, rủi ro tồn dư và điều kiện phục hồi, có người chịu trách nhiệm phê duyệt.

Các mức `SEV1–SEV4` và `P0–P3` trong bài chỉ để **minh họa cách lập luận**, không phải ngưỡng chung. Một số tổ chức giữ nguyên nhãn severity đỉnh của incident suốt vòng đời và chỉ cập nhật `state` hay `current_impact`; tổ chức khác cho phép `current_severity` giảm khi đủ điều kiện. Phải tuân thủ chính sách của đơn vị, lưu lại **mức nghiêm trọng đỉnh** và toàn bộ quyết định.

## 1. Phân biệt rõ biện pháp tạm thời và phục hồi thực sự

### 1.1. Các mốc trong vòng đời incident không thể dùng thay nhau

| Khái niệm | Câu hỏi cần trả lời | Ví dụ | Điều **chưa được chứng minh** |
|---|---|---|---|
| **Containment — khống chế** | Đường gây tổn hại mới đã được chặn chưa? | Dừng job ghi sai, đóng quyền public, dừng rollout | Dữ liệu cũ đã sửa, người dùng đã phục hồi |
| **Mitigation — giảm thiểu** | Biện pháp đã làm giảm tác động đang diễn ra ra sao? | Chuyển traffic, bật cache dự phòng, giảm tải, rollback | Tất cả hành trình đã đúng và ổn định |
| **Recovery — khôi phục** | Dịch vụ và nghiệp vụ đã trở lại mức chấp nhận được với bằng chứng nào? | Thanh toán thành công, dữ liệu khớp, hàng đợi xử lý an toàn | Mọi vấn đề dài hạn đã được loại bỏ hoàn toàn |
| **Monitoring — theo dõi ổn định** | Điều kiện phục hồi có bền qua các chu kỳ/đỉnh tải liên quan không? | Theo dõi các nhóm từng bị lỗi, năng lực vùng dự phòng | Sự cố không thể tái diễn trong tương lai |
| **Resolution — kết thúc theo quy trình** | Đã đáp ứng điều kiện đóng, có quyết định xử lý hậu quả tồn dư? | IC xác nhận checklist, giao remediation có owner | Căn nguyên đã được sửa nếu chính sách cho phép đóng trước đó |

Một rollback có thể vừa là **containment** (ngăn code mới tạo lỗi) vừa là **mitigation** (giảm timeout), nhưng chưa phải **recovery về dữ liệu** nếu đã có giao dịch sai trong thời gian code lỗi hoạt động.

### 1.2. Thao tác kỹ thuật thành công chưa chắc có hiệu quả nghiệp vụ

Tách tối thiểu ba loại bằng chứng:

1. **Action completed:** hệ thống điều khiển xác nhận lệnh đã được thực hiện, chẳng hạn `rollout paused`.
2. **Technical signal improved:** chỉ số của service thay đổi theo hướng tốt hơn, chẳng hạn `5xx` giảm.
3. **User and business outcome restored:** người dùng có thể hoàn thành hành trình đúng và kịp thời; không có hậu quả dữ liệu chưa đánh giá.

Nếu chỉ có bằng chứng (1), chưa nên tuyên bố “đã giảm thiểu thành công”. Nếu mới có (1) và (2), nên ghi “đã triển khai biện pháp và quan sát tín hiệu kỹ thuật cải thiện, **đang xác minh tác động người dùng**”.

Một cuộc gọi API trả `202 Accepted` nhưng hàng đợi bị tắc là ví dụ điển hình: API nhận request thành công, song người dùng vẫn không nhận được kết quả cuối.

### 1.3. Severity, priority và trạng thái phải được quản lý riêng

- **Severity (SEV):** mức nghiêm trọng của hậu quả incident theo chính sách, xét phạm vi, thời lượng, hành trình, dữ liệu, nghĩa vụ và mức đảo ngược.
- **Priority (P):** hành động nào cấp bách nhất tại thời điểm này, dựa vào hậu quả nếu trì hoãn.
- **State:** vòng đời như investigating, mitigating, monitoring hoặc resolved.
- **Confidence:** độ tin cậy của đánh giá tác động/phục hồi.
- **Peak severity:** mức severity cao nhất đã được ghi nhận trong lịch sử incident.

Một incident có thể vẫn giữ `SEV1` trong lúc chuyển sang `monitoring`, và công việc điều tra căn nguyên có priority thấp hơn thao tác ngăn mất dữ liệu trước đó. Không tự động đổi `SEV1 → SEV3` chỉ vì `state=mitigating`.

## 2. Vì sao biện pháp giảm thiểu tạm thời dễ tạo cảm giác an toàn giả?

### 2.1. Các “tín hiệu xanh” chưa đủ

| Tín hiệu sau mitigation | Cách hiểu quá sớm | Điều cần kiểm tra thêm |
|---|---|---|
| `5xx` giảm gần 0 | “Không còn người dùng lỗi” | Lưu lượng có giảm/mất đo, hành trình end-to-end và timeout tại client không? |
| Pod/VM healthy | “Dịch vụ đã phục hồi” | Chức năng nghiệp vụ và dữ liệu có đúng, queue có xử lý không? |
| Rollback xong | “Code xấu không còn gây hậu quả” | Có ghi sai dữ liệu trước đó, schema có tương thích, retry có gây trùng? |
| Failover sang vùng B | “Toàn bộ vùng A dùng được lại” | Người dùng A thực tế có truy cập được, vùng B đủ capacity, dữ liệu đã đồng bộ? |
| Bật cache dự phòng | “Hành trình đã bình thường” | Dữ liệu cache có quá cũ, quyền truy cập và kết quả có đúng? |
| Giới hạn lưu lượng thành công | “Nhu cầu đã được xử lý” | Người bị rate limit/load shedding có bị chặn tác vụ trọng yếu? |
| Không còn support ticket mới | “Tác động đã hết” | Có người dùng không thể gửi phản ánh, mẫu support có đại diện không? |
| Không thấy giao dịch sai mới | “Không còn hậu quả dữ liệu” | Đã đối soát toàn bộ cửa sổ lỗi, hệ thống phụ thuộc và bản ghi tồn dư chưa? |

**Không có số liệu** phải được ghi là `unknown`, không điền `0`. Một error rate bằng 0 khi request count cũng bằng 0 là **không có mẫu để kết luận**, chứ không phải 100% thành công.

### 2.2. Traffic bị bỏ qua có thể biến mất khỏi mẫu số

Giả sử trước failover có **10.000 lượt checkout đủ điều kiện**, trong đó **3.000 lượt thất bại** do hệ thống: tỷ lệ lỗi `3.000/10.000 = 30%`.

Sau failover, backend ghi nhận **8.000 lượt thử**, với **7.920 lượt thành công**: tỷ lệ thành công trong tập quan sát là `7.920/8.000 = 99%`. Tuy nhiên, 2.000 lượt so với mốc tải tham khảo trước đó không còn xuất hiện trong telemetry backend. **Không được suy ra** 2.000 lượt đều thất bại, cũng không thể khẳng định người dùng của chúng đã phục hồi; nhu cầu có thể đổi theo thời gian hoặc request bị chặn trước backend.

Nhóm ứng cứu cần đối chiếu **edge logs, synthetic, RUM, sự kiện giao dịch, lưu lượng nền cùng giờ và các vùng**. Nếu không đủ bằng chứng, báo:

> “Trong 8.000 lượt checkout quan sát được sau failover, 99% thành công. Mức bao phủ traffic so với trước sự cố chưa được xác minh; chưa thể kết luận toàn bộ người dùng đã phục hồi.”

### 2.3. Mitigation thường chuyển hình thức tổn hại

Một số ví dụ:

- Chuyển từ **API lỗi** sang **xử lý chậm** do queue tích tụ.
- Chuyển từ **outage** sang **kết quả sai hoặc cũ** khi dùng cache dự phòng.
- Chuyển từ **lỗi diện rộng** sang **outage toàn phần cho nhóm bị loại khỏi route**.
- Chuyển từ **đường ghi sai đang hoạt động** sang **dữ liệu tồn dư sai** sau khi dừng job.
- Chuyển từ **link công khai** sang **đã thu hồi link**, nhưng chưa biết dữ liệu đã bị sao chép chưa.
- Chuyển từ **hạ tầng chính quá tải** sang **vùng dự phòng cạn năng lực**, sắp tái phát.

Do đó, mỗi biện pháp phải được đánh giá trên **điều kiện thành công đầy đủ của hành trình người dùng**: khả dụng, đúng hạn và đúng dữ liệu.

## 3. Phân loại những biện pháp dễ bị nhầm với phục hồi

### 3.1. Chuyển vùng và sử dụng hạ tầng dự phòng

Failover có thể khôi phục sớm availability nhưng tạo thêm rủi ro: replica chậm, khả năng tải thấp, thiếu khóa phiên, phân tách ghi hoặc hệ thống bên thứ ba chưa hỗ trợ vùng mới.

Cần kiểm tra:

1. **Định tuyến:** traffic thực tế từ các vùng/tenant cũ đã tới đích mới; không có nhóm bị bỏ lại ở DNS/CDN/edge.
2. **Công suất dự phòng:** tài nguyên, pool kết nối, quota, network và dependency còn đủ margin cho traffic thực và đỉnh dự kiến.
3. **Dữ liệu:** mốc đồng bộ, RPO thực tế, transaction consistency, idempotency và nguy cơ split-brain.
4. **End-to-end:** hành trình thật ở vùng bị lỗi đáp ứng chất lượng, không chỉ health check vùng mới.
5. **Tính bền:** có cơ chế tự quay về vùng lỗi, TTL hoặc đường phụ thuộc nào khiến mitigation hết hiệu lực không?

**Kết luận phù hợp:** “Đã chuyển traffic và ghi nhận checkout phục hồi trên nhóm được kiểm chứng; tiếp tục SEV theo chính sách cho đến khi xác nhận capacity, giao dịch và vùng chưa quan sát.”

### 3.2. Rollback code hoặc vô hiệu feature flag

Rollback chặn phiên bản gây lỗi mới, nhưng không tự:

- Hoàn tác dữ liệu đã ghi;
- Khôi phục schema/định dạng không tương thích;
- Hủy job đã được lên lịch hoặc message trong queue;
- Sửa cache/projection đã chứa kết quả lỗi;
- Bảo đảm client cũ hoặc canary không còn dùng code lỗi;
- Hoàn trả hành trình mà người dùng đã bỏ lỡ vì deadline.

Sau rollback phải kiểm tra **version đang thực sự phục vụ**, trạng thái feature flag, luồng dữ liệu và số giao dịch đã xảy ra trong cửa sổ lỗi. Nếu dùng cơ chế rollback tự động, đảm bảo kết quả vẫn được xác minh độc lập.

### 3.3. Rate limiting, load shedding và degraded mode

Giới hạn traffic có thể cứu hệ thống cốt lõi khỏi sập, nhưng những request bị từ chối **vẫn là tác động người dùng**. Nếu tắt xuất báo cáo, tìm kiếm, upload hoặc cả thanh toán để giữ trang chủ khỏe, phải đo riêng các hành trình bị tắt.

| Điều thay đổi | Vì sao chưa thể hạ SEV | Cần chứng minh |
|---|---|---|
| Chặn một nhóm tenant ít lưu lượng | Nhóm đó có thể không còn dùng được hành trình thiết yếu | Tỷ lệ lỗi **trong nhóm**, nghĩa vụ và workaround |
| Trả dữ liệu cache thay dữ liệu trực tiếp | Dữ liệu có thể stale/sai, mất quyền cập nhật | Freshness, tính đúng đắn, phạm vi thao tác vẫn hỗ trợ |
| Giới hạn số giao dịch/phút | Deadline nghiệp vụ có thể không đạt | Throughput end-to-end, backlog age, số giao dịch hoàn tất đúng hạn |
| Tạm ngưng tính năng phụ | Hậu quả có thể đã nhỏ hơn nếu tính năng không trọng yếu | Điều kiện SLO/contract, tác động nhóm và xác nhận người dùng |
| Trả trạng thái “đang xử lý” | Chưa chứng minh công việc hoàn tất | Kết quả cuối, timeout nghiệp vụ, retry/idempotency |

Một degraded mode đã được thiết kế, kiểm chứng và được phép theo chính sách **có thể** hỗ trợ đánh giá lại mức tác động. Điều kiện là hậu quả thực sự giảm đến ngưỡng phù hợp, chứ không chỉ dashboard ghi ít lỗi hơn.

### 3.4. Bypass bên thứ ba hoặc thao tác thủ công

Dùng cổng thanh toán phụ, xuất báo cáo thủ công hoặc chạy job bù trừ có thể giúp đáp ứng nhu cầu khẩn. Nhưng các đường này thường có:

- Sản lượng giới hạn và phụ thuộc người vận hành;
- Khác biệt định dạng/điều kiện nghiệp vụ;
- Nguy cơ mất audit trail, idempotency hoặc kiểm soát quyền;
- Rủi ro xử lý trùng khi đường chính hoạt động lại;
- Chi phí phối hợp khách hàng và thời hạn sử dụng.

Nếu workaround đòi người dùng thao tác nhiều bước không khả thi hoặc không hợp lệ về bảo mật, không mô tả là “đã khôi phục đầy đủ”. Cần ghi **ai đã được phục vụ**, **ai vẫn bị chặn**, **đã xác nhận kết quả nào**, **đến khi nào workaround còn hiệu lực**.

## 4. Những điều kiện bắt buộc xem xét trước khi hạ severity

### 4.1. Năm cổng kiểm chứng phục hồi

Một checklist có thể dùng năm nhóm điều kiện. Mỗi điều kiện ghi `PASS / FAIL / UNKNOWN / NOT_APPLICABLE` kèm nguồn, timestamp và owner; `UNKNOWN` không được coi là `PASS`.

| Cổng | Câu hỏi cốt lõi | Bằng chứng |
|---|---|---|
| **G1 — Tác động người dùng** | Các nhóm bị ảnh hưởng đã thật sự hoàn thành hành trình trong ngưỡng chấp nhận? | Journey SLI, synthetic đa vùng, RUM, business event |
| **G2 — Tính đúng đắn và hậu quả tồn dư** | Không còn lỗi dữ liệu mới; giao dịch trong cửa sổ sự cố đã đối soát hoặc có quyết định xử lý tồn dư được phép? | Transaction IDs, invariants, reconciliation, chủ dữ liệu |
| **G3 — Độ ổn định của mitigation** | Biện pháp có tiếp tục hoạt động qua tải thích hợp, retry, queue, thời gian và chuyển giao ca trực? | Capacity, backlog, dependency, health và kết quả theo dõi |
| **G4 — Phạm vi quan sát và ngoại lệ** | Những tenant/vùng/kênh từng lỗi có đủ telemetry; không còn nhóm ẩn bị chặn? | Dashboard phân tổ, edge, synthetic, kiểm tra freshness |
| **G5 — Quy trình và thẩm quyền** | Người được ủy quyền đã đối chiếu chính sách severity; việc còn mở, truyền thông và mốc xem lại đã rõ? | Decision log, runbook, sign-off và handoff |

**Tùy tổ chức, không phải mọi cổng đều là điều kiện đóng incident theo nghĩa cứng.** Ví dụ một remediation dài hạn có thể được chuyển sang backlog có kiểm soát mà không giữ incident mãi mãi. Tuy nhiên phải **ghi phần tồn dư và quyết định phê duyệt**; không coi việc chuyển ticket là bằng chứng dữ liệu đã đúng.

### 4.2. Tiêu chí hạ mức phải dựa trên kết quả, không dựa trên hành động

| Chưa đủ | Có giá trị hơn |
|---|---|
| “Đã chuyển 80% traffic” | “Ở các nhóm từng bị lỗi, tỷ lệ hoàn thành hành trình đạt ngưỡng, lưu lượng được quan sát đầy đủ và không còn nhóm bị bỏ lại” |
| “Hệ thống chạy trên vùng dự phòng” | “Vùng dự phòng xử lý tải thực, có margin phù hợp và dữ liệu nhất quán qua cửa sổ theo dõi” |
| “Đã tắt feature lỗi” | “Không còn phát sinh dữ liệu sai, đã kiểm tra các bản ghi từ cửa sổ lỗi và rủi ro tồn dư được xử lý theo quy trình” |
| “Support không còn báo thêm” | “Synthetic/RUM và kết quả nghiệp vụ xác nhận nhóm khách hàng chịu ảnh hưởng đã dùng được” |
| “Rollback thành công, HTTP 200” | “Checkout, thanh toán và trạng thái đơn đúng; queue/backlog và retry không tạo tổn hại mới” |
| “Đã đóng public bucket” | “Đường truy cập ngoài quyền đã đóng và kết quả điều tra/phạm vi rủi ro được nhóm an ninh đánh giá theo policy” |

### 4.3. Phân biệt downgrade và chuyển trạng thái

Hai mô hình chính sách minh họa:

**Mô hình A — Giữ incident severity đỉnh:** Incident `SEV1` chuyển từ `mitigating` sang `monitoring` và `resolved`, nhưng nhãn sự cố vẫn `SEV1` cho báo cáo lịch sử. Tác động hiện tại có trường riêng, ví dụ `current_impact=reduced`.

**Mô hình B — Severity động:** Sau khi G1–G5 đạt theo policy, IC có thể chuyển `current_severity=SEV1` thành `SEV2/SEV3`, đồng thời giữ `peak_severity=SEV1` và lịch sử quyết định.

Không dùng mô hình B nếu tổ chức đang định nghĩa SEV là mức tác động đỉnh cố định; cũng không ép mô hình A vào hệ thống nơi người trực cần nhãn mức tác động hiện tại để điều phối. Trong cả hai mô hình, **“mitigation initiated” không phải bằng chứng đủ**.

### 4.4. Nguyên tắc bảo thủ nhưng không giữ mức cao vô hạn

Tránh hạ vội **không có nghĩa cứ giữ SEV cao mãi**, kể cả khi bằng chứng tốt đã chứng minh sự cố được khoanh vùng nhỏ và không còn hậu quả lớn. Việc giữ mức quá cao có thể làm tốn nguồn lực, lệch truyền thông và gây mệt mỏi.

Quyết định hợp lý là:

- **Giữ mức** khi chưa đủ chứng cứ về phục hồi hoặc còn nguy cơ đáng kể.
- **Nâng mức** nếu mitigation thất bại/lan rộng, phát hiện lỗi dữ liệu mới hoặc hậu quả tăng.
- **Hạ mức hoặc chuyển monitoring** khi đủ bằng chứng phù hợp chính sách, có người duyệt và không làm mất lịch sử.
- **Đóng theo runbook** khi tiêu chí resolution được đáp ứng và việc còn mở đã được xử lý hoặc bàn giao có kiểm soát.

## 5. Kiểm tra tính bền của giải pháp tạm thời

### 5.1. Mitigation có thể hết hiệu lực

Mỗi phương án tạm thời nên có một “hồ sơ rủi ro”:

1. **Thời điểm áp dụng và người thực hiện**.
2. **Điều kiện để tiếp tục có hiệu lực:** feature flag, quota, token, hạ tầng, sự đồng thuận đối tác, nhân sự trực.
3. **Mốc hết hiệu lực hoặc mốc rủi ro:** token hết hạn, cache TTL, lịch tự rollback, vùng B đạt ngưỡng tải, job scheduler chạy lại.
4. **Tham số chất lượng đang bị đánh đổi:** độ trễ, tính mới của dữ liệu, thông lượng, chức năng bị tắt, chi phí.
5. **Trigger khôi phục/tái escalation:** backlog tăng, lỗi xuất hiện ở nhóm mới, stale data quá ngưỡng, failover tự quay lại.
6. **Phương án thay thế:** làm gì nếu workaround thất bại; ai có quyền thay đổi, có rollback an toàn không?

Khi biện pháp chỉ còn vài phút hiệu lực và chưa có kế hoạch tiếp theo, không nên coi tác động đã được giải quyết bền vững dù hệ thống hiện xanh.

### 5.2. Ví dụ năng lực dự phòng

Một hệ thống bình thường có lưu lượng cao điểm **12.000 request/phút**. Vùng chính bị lỗi; vùng dự phòng xử lý tốt ở mức **7.000 request/phút**, nhưng chỉ có năng lực vận hành đã kiểm chứng đến **8.000 request/phút** trước khi độ trễ tăng mạnh. Trong 10 phút sau chuyển vùng, traffic mới ở mức 6.500 request/phút và `5xx` rất thấp.

Điều này chứng minh **mitigation đang hiệu quả ở tải hiện tại**, chưa chứng minh vùng dự phòng chịu được 12.000 request/phút. Capacity gap tiềm năng là `12.000 - 8.000 = 4.000 request/phút` so với mức cao điểm tham khảo. Tuy nhiên, không coi gap đó là số request chắc chắn sẽ lỗi; có thể có cache, autoscaling hoặc thay đổi hành vi tải.

Quyết định: giữ đánh giá thận trọng theo hậu quả và mốc cao điểm, kiểm tra khả năng mở rộng, giảm tải có kiểm soát và kế hoạch khôi phục hạ tầng chính. Nếu hạ severity, cần chứng cứ rằng **nhóm người dùng bị ảnh hưởng thực tế đã phục hồi** và nguy cơ tái phát được quản lý theo chính sách.

### 5.3. Đề phòng độ trễ tích lũy và lỗi chậm phát hiện

Sau mitigation, một số tác động chỉ lộ ra theo thời gian:

- Queue tiếp tục tích lũy, dù ingress API trả thành công.
- Khách hàng đến giờ nộp báo cáo mới phát hiện file chưa được giao.
- Batch đối soát chạy cuối ngày mới phát hiện số tiền hoặc tồn kho sai.
- Cache hết TTL mới làm lộ một dependency chưa được sửa.
- Chuyển ca trực làm mất thao tác thủ công duy trì workaround.
- Đối tác bên thứ ba đưa traffic trở lại đường cũ vì cấu hình TTL.

Không thể kết luận ổn định từ một vài phút đo trong lúc tải thấp. Khoảng theo dõi phải do runbook quyết định theo **chu kỳ tải, nghiệp vụ, cửa sổ dữ liệu và điều kiện tái phát**.

## 6. Cấu trúc ra quyết định của Incident Commander

### 6.1. Vòng quyết định sau mỗi thao tác mitigation

```mermaid
flowchart TD
    A["Biện pháp mitigation đã thực hiện"] --> B["Kiểm tra action success và tác động end-to-end"]
    B --> C{"Còn người dùng, tenant hoặc hành trình bị chặn?"}
    C -->|"Có"| D["Giữ/nâng mức theo hậu quả; tiếp tục giảm thiểu"]
    C -->|"Chưa biết"| E["Giữ mức tạm thời; bổ sung quan sát và owner"]
    C -->|"Không thấy, đã xác minh"| F["Kiểm tra correctness, backlog, dữ liệu và bảo mật"]
    F --> G{"Có hậu quả tồn dư hoặc bất định trọng yếu?"}
    G -->|"Có/chưa rõ"| E
    G -->|"Không, theo policy"| H["Kiểm tra độ bền mitigation và trigger tái phát"]
    H --> I{"Đủ cửa sổ theo dõi và điều kiện hạ mức?"}
    I -->|"Chưa"| E
    I -->|"Đủ"| J["IC hoặc người được ủy quyền quyết định state/SEV"]
    J --> K["Lưu peak severity, bằng chứng, truyền thông và next review"]
    D --> B
    E --> B
```

Sơ đồ là công cụ thảo luận, không thay chính sách của đơn vị. Với bảo mật, an toàn và dữ liệu nhạy cảm, quy trình riêng có thể chỉ định người phê duyệt hoặc điều kiện containment/recovery khác.

### 6.2. Quyết định “giữ nguyên” cũng cần ghi lý do

Một quyết định đúng có thể là **`NO_CHANGE`**:

> “10:24 ICT — Giữ SEV2. Rollback đã áp dụng, `5xx` giảm trên backend, nhưng synthetic ở tenant A vẫn thất bại, queue thanh toán còn backlog và chưa hoàn tất đối soát 90 giao dịch pending. Chưa đủ bằng chứng khôi phục; IC yêu cầu xác minh lại sau khi đội payment có kết quả đối soát.”

Nếu không ghi lý do giữ mức, người nhận ca có thể nhìn biểu đồ xanh rồi hạ mức theo trực giác.

### 6.3. Phân công vai trò

| Vai trò | Trách nhiệm trong quyết định hạ mức |
|---|---|
| **IC** | Duy trì severity/state, yêu cầu bằng chứng, quyết định hoặc xin phê duyệt đúng thẩm quyền, thông báo và mốc xét lại |
| **Technical lead/on-call** | Chứng minh mitigation thực sự đã thực thi, đánh giá rủi ro và khả năng duy trì |
| **Impact/observability owner** | Xác minh journey SLI, các vùng/tenant, sample coverage, freshness và lỗi đo bị che |
| **Data/business owner** | Kiểm tra kết quả nghiệp vụ, dữ liệu, deadline, giao dịch pending/trùng và điều kiện chấp nhận |
| **Security/privacy owner** | Kiểm tra rủi ro lộ dữ liệu, quyền truy cập, audit và quyết định theo quy trình chuyên biệt |
| **Comms/scribe** | Lưu timeline, nêu tác động còn lại và mốc tiếp theo, giữ thống nhất giữa kênh |

Một người có thể kiêm nhiều vai trò trong incident nhỏ, nhưng phải phân biệt **ai đánh giá** và **ai phê duyệt**. Không hạ mức chỉ vì nhóm kỹ thuật muốn rút ca hoặc áp lực báo cáo “đã khôi phục”.

### 6.4. Thời điểm review phải dựa trên risk window

Không áp “sau 15 phút xanh thì hạ” như quy tắc chung. Cần xác định:

- Có batch quan trọng sắp chạy không?
- Đỉnh tải dự kiến khi nào?
- Retry/backlog có thể gây kết quả sai sau bao lâu?
- Token/cache/route tạm thời hết hạn lúc nào?
- Một khách hàng quan trọng có thời hạn nộp báo cáo hoặc thanh toán trong cửa sổ sự cố không?

Nếu cửa sổ rủi ro chưa qua, có thể chuyển sang monitoring có người phụ trách nhưng **không mặc định đủ bằng chứng để hạ severity**.

## 7. Bảy tình huống vận hành để luyện quyết định

### Tình huống A — Rollback thành công nhưng dữ liệu thanh toán tồn đọng

**Ban đầu:** 40% checkout attempts thất bại; nhóm trực phân loại incident theo chính sách ở mức nghiêm trọng.

**Mitigation:** Rollback ứng dụng đưa HTTP 5xx xuống gần baseline trong 5 phút.

**Bằng chứng còn thiếu:** Có 320 đơn `pending`, một số request timeout sau khi cổng thanh toán đã nhận; chưa biết có thu tiền hai lần hay không.

**Quyết định:** Không hạ severity chỉ dựa vào `5xx`. IC giao đội payment/Order đối soát ID, kiểm tra idempotency và tách số giao dịch sai đã xác nhận với số nghi ngờ.

**Tiêu chí tiếp:** Checkout end-to-end thành công ở các nhóm từng lỗi, không có lỗi mới; 320 giao dịch được đối soát hoặc có phương án xử lý tồn dư được phê duyệt; theo dõi tái phát.

### Tình huống B — Failover sang vùng dự phòng, hết lỗi nhưng thiếu capacity

**Ban đầu:** Vùng A không phục vụ đăng nhập; người dùng bị chặn trong 12 phút.

**Mitigation:** Chuyển sang vùng B và synthetic đăng nhập thành công. B hiện dùng 88% công suất đã kiểm chứng trong giờ thường, gần đến giờ cao điểm.

**Rủi ro tồn dư:** Vùng B có thể quá tải; replication trạng thái phiên chưa được xác nhận đầy đủ; một số tenant vẫn dùng DNS cũ.

**Quyết định:** Giữ mức/monitoring theo policy cho đến khi xác minh toàn bộ nhóm, tải dự kiến và nhất quán dữ liệu. Không ghi “đã phục hồi toàn cầu” từ vài synthetic.

**Tiêu chí tiếp:** Kiểm tra đường truy cập của tenant vùng A, đủ capacity margin, độ trễ/end-to-end và kế hoạch duy trì hoặc quay lại vùng chính an toàn.

### Tình huống C — Load shedding giúp 95% traffic sống, 5% khách hàng vẫn bị chặn

**Ban đầu:** Quá tải khiến nhiều API thất bại.

**Mitigation:** Rate limit traffic từ một nhóm tenant để hệ thống cốt lõi hồi phục; global success rate tăng lên 99%.

**Tác động còn lại:** Nhóm bị rate limit chứa một đối tác không thể hoàn tất tác vụ quan trọng trước hạn.

**Quyết định:** Không hạ mức từ chỉ số global; báo riêng tỷ lệ thất bại trong nhóm, nghĩa vụ và khả năng có workaround an toàn. Mitigation hiệu quả **cho đa số**, nhưng incident **chưa khôi phục cho mọi nhóm quan trọng**.

**Tiêu chí tiếp:** Đối tác có thể hoàn thành trước hạn hoặc chủ nghiệp vụ phê duyệt phương án thay thế; kiểm tra năng lực tăng lại traffic.

### Tình huống D — Cache dự phòng trả dữ liệu cũ

**Ban đầu:** Database catalog không phục vụ được request; trang mua hàng lỗi.

**Mitigation:** Bật cache, trang trả HTTP 200 và thời gian phản hồi cải thiện.

**Tác động còn lại:** Dữ liệu tồn kho quá cũ dẫn đến một số đơn không thể giao hoặc giá không còn đúng trong ngưỡng nghiệp vụ.

**Quyết định:** Không coi HTTP 200 là recovery nếu kết quả sai. Giữ/nâng severity dựa vào hậu quả correctness, kiểm tra freshness, phạm vi đơn bị ảnh hưởng và cách vô hiệu cache sai.

**Tiêu chí tiếp:** Dữ liệu đáp ứng bất biến, các đơn trong cửa sổ sai được kiểm tra và hệ thống nguồn/đường ghi phục hồi.

### Tình huống E — Thu hồi quyền truy cập sai nhưng nguy cơ lộ chưa được đánh giá

**Ban đầu:** Một tệp nhạy cảm có thể đọc ngoài quyền trong 25 phút; chưa rõ có ai truy cập.

**Mitigation:** Đội an ninh đóng quyền public và kiểm tra đường truy cập mới đã bị chặn.

**Tác động tồn dư:** Một phần audit thiếu và chưa xác minh tệp có bản sao ở CDN/đối tác hay không.

**Quyết định:** Thu hồi quyền chứng minh containment; **chưa chứng minh không có phơi nhiễm trong quá khứ**. Incident an ninh tiếp tục theo quy trình chuyên trách; không tự hạ vì đường public đã đóng.

**Tiêu chí tiếp:** Chủ an ninh đánh giá khả năng/phạm vi truy cập, log coverage, nghĩa vụ xử lý và quyết định trạng thái/hậu quả còn mở theo policy.

### Tình huống F — Workaround thủ công hoạt động nhưng không đủ công suất

**Ban đầu:** Job gửi báo cáo đối tác tự động ngừng hoạt động. Đến cuối ngày phải gửi 900 bộ báo cáo.

**Mitigation:** Kỹ thuật tạo script xuất thủ công; có thể xử lý 50 bộ/giờ, còn 4 giờ trước hạn.

**Đánh giá:** Công suất theo giả định tối đa `50 × 4 = 200 bộ`, chưa đủ cho **900 bộ** nếu toàn bộ chưa được xử lý và không có kênh bổ sung. Workaround có hiệu quả cục bộ nhưng không đáp ứng yêu cầu tổng thể.

**Quyết định:** Không hạ severity vì đã có script. IC cần chủ nghiệp vụ xác nhận bao nhiêu báo cáo thực sự đến hạn, có ưu tiên/hạn khác nhau không, các kênh thay thế và biện pháp khôi phục nhanh hơn.

**Tiêu chí tiếp:** Số báo cáo thực sự được bên nhận xác nhận trước hạn, tính đầy đủ/đúng dữ liệu và kế hoạch xử lý các bộ tồn.

### Tình huống G — Biện pháp tạm thời đủ tốt, có bằng chứng hỗ trợ hạ tác động

**Ban đầu:** Một service đề xuất bị gián đoạn 20 phút, người dùng vẫn mua hàng được nhưng trang gợi ý trống.

**Mitigation:** Bật đường gợi ý tĩnh đã được thiết kế sẵn. Synthetic nhiều kênh và RUM xác nhận người dùng vẫn điều hướng, tìm sản phẩm và hoàn tất mua hàng. Business owner xác nhận gợi ý tĩnh đáp ứng chất lượng tạm chấp nhận, không có dữ liệu nhạy cảm hoặc giao dịch sai; fallback đủ capacity cho tải dự kiến.

**Đánh giá:** Đây là trường hợp **có thể xem xét hạ tác động hiện tại hoặc chuyển monitoring** theo chính sách, vì có bằng chứng về hậu quả đã giảm và tính bền, không chỉ vì bật fallback.

**Quyết định:** IC ghi bằng chứng, phần suy giảm vẫn tồn tại, mức đỉnh lịch sử và kế hoạch sửa căn nguyên. Nếu tổ chức giữ incident severity cố định, đổi state/current impact thay vì đổi nhãn `SEV`.

Ví dụ G giúp tránh thái cực “tuyệt đối không bao giờ hạ severity khi dùng workaround”. Điều đúng là **không hạ chỉ vì đã triển khai biện pháp tạm thời**.

## 8. Timeline minh họa của một incident

Giả sử chính sách minh họa cho phép theo dõi severity hiện tại và mức đỉnh:

| Thời điểm ICT | Quan sát và quyết định | Trạng thái/điều cần làm |
|---|---|---|
| **10:02** | 3.600/12.000 lượt checkout thất bại trong 10 phút (30%); IC khai báo `SEV1` giả định theo policy | Investigating; ưu tiên khống chế |
| **10:10** | Rollback triển khai thành công; backend `5xx` giảm mạnh | **Giữ SEV1**; chưa có xác nhận từ hành trình người dùng |
| **10:18** | Checkout synthetic cải thiện, nhưng 250 giao dịch pending và telemetry mobile trễ | **Giữ SEV1**; chủ payment đối soát, đội mobile khôi phục quan sát |
| **10:35** | Các nhóm bị ảnh hưởng hoàn thành checkout; backlog giảm còn 30 giao dịch chưa đối soát | Tiếp tục đánh giá hậu quả, owner xử lý phần tồn |
| **10:50** | 30 giao dịch đã đối soát hoặc có quyết định xử lý được phê duyệt; hệ thống ổn định qua cửa sổ theo dõi áp dụng | IC xem xét chuyển monitoring/hạ current impact **nếu policy cho phép**, giữ peak SEV1 |
| **11:20** | Đủ điều kiện khôi phục và chuyển giao việc sửa căn nguyên | Resolved theo runbook; lập postmortem |

Các con số và thời điểm là giả định. Chúng **không định nghĩa** số phút tối thiểu trước khi hạ mức. Điều quan trọng là **loại bằng chứng** có tại từng mốc: 10:10 chỉ có action success và metric kỹ thuật; 10:50 có thêm kết quả nghiệp vụ và kiểm tra tồn dư.

**Không sửa lại severity đỉnh trong lịch sử**, ngay cả khi current impact đã giảm. Một sự cố SEV1 trong quá khứ vẫn có giá trị cho thống kê, học tập và báo cáo.

## 9. Mẫu runbook để ngăn hạ mức quá sớm

### 9.1. Các trường cần có sau mitigation

Mẫu YAML chỉ phục vụ đào tạo, không phải policy tự động hoặc cấu hình production:

```yaml
incident_id: INC-MITIGATION-GATE-EXAMPLE
service: checkout
state: mitigating

classification:
  severity_current: SEV1
  severity_peak: SEV1
  severity_confidence: medium
  policy_mode: "dynamic-current-and-peak"

mitigation:
  action: "Rollback release và chuyển một phần traffic"
  started_at: "10:07 ICT"
  completed_at: "10:10 ICT"
  action_verified: true
  technical_metrics_improved: true
  user_outcome_restored: false
  expires_or_risk_window: "Đánh giá tại đỉnh tải kế tiếp"
  capacity_margin_verified: false

recovery_gates:
  user_journey:
    status: partial
    evidence: "Synthetic web PASS, mobile chưa đủ mẫu"
  correctness:
    status: unknown
    evidence: "Còn 250 giao dịch pending cần đối soát"
  stability:
    status: pending
    evidence: "Chưa qua cửa sổ theo dõi của runbook"
  affected_groups:
    status: partial
    evidence: "Tenant vùng Đông chưa đủ telemetry"
  authorized_review:
    status: pending
    owner: "incident-commander"

severity_decision:
  type: no_change
  reason: "Chưa đủ bằng chứng phục hồi nghiệp vụ và dữ liệu"
  decided_by: "incident-commander"
  decision_at: "10:18 ICT"
  next_review: "Sau khi đối soát và kiểm tra mobile"
```

Giá trị `user_outcome_restored: false` ở đây biểu thị **chưa xác minh đạt điều kiện**, không nhất thiết khẳng định mọi người dùng còn thất bại. Một hệ thống ghi chép tốt có thể sử dụng `unknown` để tránh hiểu sai; mục tiêu là không đổi `unknown` thành `pass`.

### 9.2. Mã giả cổng quyết định

```text
mitigation = verify_action_and_observed_effect()
impact = measure_affected_user_journeys_and_groups()
data = verify_correctness_and_residual_work()
stability = assess_capacity_expiry_backlog_and_recurrence()
coverage = verify_telemetry_completeness()

if mitigation.action_only or any_critical_evidence_unknown:
    keep_provisional_incident_level_as_policy_requires()
    assign_owner_and_next_review()
else if confirmed_impact_worsens_or_mitigation_fails:
    escalate_and_reassess_severity()
else if impact.restored and data.acceptable and
        stability.acceptable and coverage.sufficient:
    request_authorized_state_or_severity_review()
    preserve_peak_severity_and_full_timeline()
else:
    maintain_appropriate_incident_response_and_monitor()

communicate_confirmed_effects_remaining_risks_and_next_step()
```

Mã giả diễn giải nguyên tắc, **không thay tiêu chí chính sách hoặc thẩm quyền của IC**. Trong incident có rủi ro bảo mật, dữ liệu không thể đảo ngược hoặc an toàn, quyết định cần phối hợp quy trình chuyên biệt.

### 9.3. Mẫu nhật ký quyết định “không hạ”

> **Quyết định D-04 — 10:18 ICT — NO_CHANGE (SEV1)**
>
> **Bằng chứng mới:** Rollback thành công, `5xx` của backend giảm, web checkout synthetic PASS ở hai điểm.
>
> **Điều chưa đạt:** Mobile vùng Đông chưa đủ telemetry; 250 giao dịch pending chưa đối soát; vùng dự phòng chưa chứng minh capacity qua đỉnh tải.
>
> **Lý do:** Hiệu quả mitigation kỹ thuật đã thấy, nhưng chưa xác nhận phục hồi nghiệp vụ và khả năng duy trì; hạ mức lúc này sẽ không phản ánh nguy cơ và hậu quả còn tồn.
>
> **Owner:** Impact lead kiểm tra mobile; payment owner đối soát; capacity owner xác nhận dự phòng.
>
> **Xét lại:** Sau khi hoàn tất kiểm tra đã giao hoặc khi xuất hiện bằng chứng thay đổi mức.

Một bản ghi `NO_CHANGE` có giá trị ngang với bản ghi nâng/hạ: nó chứng minh IC **đã xem xét** dữ liệu mới và chọn giữ mức có lý do.

## 10. Truyền thông về giảm thiểu mà không tuyên bố phục hồi sớm

### 10.1. Dùng ngôn ngữ mô tả đúng mức chắc chắn

| Không nên viết | Nên viết |
|---|---|
| “Đã xử lý xong, severity giảm” khi vừa rollback | “Đã rollback và thấy tín hiệu kỹ thuật cải thiện; đang xác minh hành trình và hậu quả dữ liệu trước khi thay đổi phân cấp” |
| “Không còn khách hàng bị ảnh hưởng” vì global error rate giảm | “Tỷ lệ lỗi quan sát giảm; phạm vi người dùng/tenant đang kiểm tra, chưa loại trừ nhóm thiếu telemetry” |
| “Dữ liệu an toàn” vì đóng quyền truy cập | “Đường truy cập sai quyền đã đóng; đang đánh giá phạm vi phơi nhiễm trước đó theo quy trình bảo mật” |
| “Hệ thống hoạt động như bình thường” khi tắt nhiều tính năng | “Dịch vụ đã phục hồi một phần ở chế độ suy giảm; một số chức năng vẫn chưa khả dụng” |
| “Tạm thời có script là đủ” khi không đáp ứng tải | “Đã có kênh xử lý thủ công cho một phần khối lượng; đang xử lý giới hạn năng lực và công việc tồn” |

### 10.2. Mẫu thông báo nội bộ sau mitigation

> **10:21 ICT — Checkout: đã giảm thiểu một phần, đang xác minh**
>
> - **Biện pháp:** Rollback phiên bản phát hành hoàn tất lúc 10:10; backend `5xx` giảm.
> - **Đã xác nhận:** Synthetic web ở vùng Đông thành công; lỗi checkout mới đang giảm trong tập đo đủ điều kiện.
> - **Chưa xác nhận:** Mobile vùng Đông chưa có telemetry đầy đủ; 250 giao dịch pending đang đối soát; năng lực vùng dự phòng qua đỉnh tải chưa được thử.
> - **Severity:** Giữ SEV1 theo chính sách minh họa đến khi có bằng chứng phục hồi người dùng, dữ liệu và ổn định.
> - **Hành động:** On-call kiểm tra end-to-end; payment owner đối soát; capacity owner kiểm tra dự phòng.
> - **Mốc tiếp:** Sau các kết quả xác minh hoặc ngay khi xuất hiện dấu hiệu tái phát.

Thông báo ra bên ngoài phải được điều chỉnh cho người dùng: nói **chức năng nào đang phục hồi và chức năng nào còn bị ảnh hưởng**, không yêu cầu họ hiểu thang SEV nội bộ. Khi có rủi ro dữ liệu nhạy cảm, tiền hoặc nghĩa vụ hợp đồng, cần qua người phụ trách được ủy quyền trước khi công bố kết luận.

### 10.3. Khi có đủ căn cứ giảm tác động, cũng phải nói rõ phần còn lại

Thay vì “SEV1 đã biến mất”, hãy ghi:

> “Tác động của hành trình thanh toán đã giảm và được xác nhận bằng synthetic cùng dữ liệu nghiệp vụ trong các nhóm từng lỗi. Chúng tôi tiếp tục vận hành qua vùng dự phòng và theo dõi năng lực. Phân cấp/trạng thái được IC cập nhật theo policy; lịch sử severity đỉnh vẫn được giữ. Các đầu việc xử lý nguyên nhân gốc có owner riêng.”

**Không lấy hạ severity làm bằng chứng sự cố đã hoàn toàn giải quyết.** Có thể còn mitigation tạm thời hợp lệ và remediation dài hạn, miễn là trạng thái, rủi ro và trách nhiệm rõ ràng.

## 11. Handoff và giám sát khi mitigation kéo dài

### 11.1. Bàn giao qua ca trực

Một workaround kéo dài qua nhiều ca phải có:

- **Tình trạng hiện tại:** ảnh hưởng người dùng đã xác minh, phần suy giảm còn lại, severity/state/peak.
- **Cách workaround hoạt động:** tuyến traffic, feature flag, quota, script, lịch chạy, quyền và mối phụ thuộc.
- **Giới hạn hiệu lực:** TTL, thời điểm hết hạn, điều kiện tải, token, hành động thủ công cần duy trì.
- **Trigger tái escalation:** SLI theo vùng/tenant, queue age, dữ liệu sai mới, capacity giảm, đường truy cập sai quyền tái mở.
- **Biện pháp hồi phục:** điều kiện quay lại kiến trúc chuẩn, kiểm tra tính đúng đắn, phương án rollback.
- **Owner và mốc:** ai trực, ai có quyền thay đổi, khi nào review, kênh thông báo.
- **Hậu quả tồn dư:** bản ghi/giao dịch cần sửa, nghĩa vụ nghiệp vụ, đầu việc đối soát và liên hệ chủ dữ liệu.

Nếu một thao tác thủ công phải được lặp lại mỗi 30 phút và không có người nhận ca, đó là rủi ro **mất biện pháp mitigation**, phải được ghi rõ trước khi chuyển monitoring/hạ mức.

### 11.2. Theo dõi những chỉ số phản ánh đúng tác động

Một dashboard sau mitigation nên có ít nhất:

| Nhóm | Theo dõi | Tại sao |
|---|---|---|
| **User journey** | Tỷ lệ hoàn thành, p95/p99, timeout, kết quả đúng | Đánh giá tác động thật thay vì chỉ máy chủ |
| **Affected slices** | Vùng, tenant, web/mobile, phiên bản, tuyến dự phòng | Tránh che lỗi tập trung |
| **Mitigation health** | Route/flag/worker/script có còn hiệu lực, TTL, lỗi của fallback | Phát hiện đường giảm thiểu sắp mất |
| **Capacity** | Load, queue age, saturation, quota ở hạ tầng dự phòng | Phát hiện giới hạn bền vững |
| **Data correctness** | Đối soát, giao dịch trùng/pending, bản ghi mất/sai, audit | Phát hiện hậu quả tồn dư hoặc mới |
| **Observability quality** | Freshness, sample volume, ingestion lag, coverage | Ngăn kết luận phục hồi vì “không có số liệu” |

Khi chọn metric, phải nêu **mẫu số, cửa sổ, nguồn và độ tin cậy**. Một tỷ lệ 100% thành công với 2 request không thể đại diện toàn bộ tenant có hàng nghìn người dùng.

## 12. Hậu kiểm không đổ lỗi và diễn tập

### 12.1. Câu hỏi postmortem

- Vì sao đội trực coi “đã rollback” hoặc “`5xx` giảm” là lý do đủ để hạ severity?
- Dashboard có tách **request-level** khỏi **user journey/business outcome** không?
- Có nhóm người dùng bị loại khỏi mẫu sau failover/load shedding mà không ai nhận ra không?
- Runbook có quy định **tiêu chí G1–G5**, độ bao phủ đo và người phê duyệt không?
- Đội đã đo độ bền của fallback, capacity ở giờ cao điểm và các mốc hết hiệu lực chưa?
- Hậu quả dữ liệu tồn dư có được xác định, đối soát và chuyển giao đúng quyền không?
- Việc hạ mức có làm mất nguồn lực cần thiết khiến incident tái phát không?
- Timeline có lưu **tác động hiện tại, severity đỉnh, quyết định giữ mức và phần chưa biết** không?
- Truyền thông có nói “đã khôi phục” trước khi được người dùng/nghiệp vụ xác nhận không?

Postmortem phải tìm **điều kiện tổ chức và kỹ thuật** khiến quyết định vội xuất hiện, không quy lỗi cho cá nhân. Cải tiến có owner và tiêu chí nghiệm thu: dashboard phân tổ, SLI nghiệp vụ, điều kiện downgrade, cảnh báo TTL/capacity, mẫu báo cáo mitigation, kiểm thử restore và diễn tập.

### 12.2. Bài tập tabletop có thể sử dụng

**Vòng 1 — Mitigation vừa triển khai:** Cung cấp màn hình báo rollback successful và `5xx` giảm, yêu cầu nhóm ra quyết định SEV/state ngay. Đánh giá những điều còn chưa biết.

**Vòng 2 — Phát hiện mất quan sát:** Cho biết 20% traffic không còn đến backend sau reroute. Nhóm cần phân biệt việc người dùng đã phục hồi với việc request mất khỏi mẫu.

**Vòng 3 — Hậu quả dữ liệu:** Xuất hiện 120 giao dịch pending; nhóm phải bố trí đối soát, chủ dữ liệu và truyền thông.

**Vòng 4 — Rủi ro fallback:** Vùng dự phòng gần đầy và sẽ gặp đỉnh tải; yêu cầu lập trigger tái escalation, owner, phương án chuyển tiếp.

**Vòng 5 — Có bằng chứng phục hồi:** Journey và dữ liệu đạt ngưỡng theo chính sách, capacity đủ qua cửa sổ cần kiểm tra. Nhóm thảo luận chuyển monitoring/hạ current impact và giữ peak severity.

Chấm kết quả theo **chứng cứ, khả năng phân biệt mitigation/recovery, độ an toàn của hành động, tốc độ xem lại và minh bạch truyền thông**, không theo áp lực phải chọn một nhãn SEV cụ thể.

## 13. Checklist trước khi hạ mức sau giảm thiểu

- [ ] Đã phân biệt **containment, mitigation, recovery, monitoring và resolution**.
- [ ] Có bằng chứng **biện pháp đã được triển khai** và **tác động người dùng thực sự đã giảm**; không dùng action success thay outcome.
- [ ] Đã kiểm tra **hành trình end-to-end**, không chỉ `5xx`, health check hoặc trạng thái pod.
- [ ] Đã phân tổ theo **vùng, tenant, nền tảng và nhóm chịu tác động mạnh nhất**.
- [ ] Đã xác minh **sample volume, telemetry freshness và khả năng mất quan sát** sau reroute/failover.
- [ ] Đã kiểm tra **tính đúng đắn dữ liệu, giao dịch pending/trùng, queue backlog và tác động downstream**.
- [ ] Biện pháp tạm thời có **owner, giới hạn năng lực, mốc hết hiệu lực và trigger tái escalation**.
- [ ] Có bằng chứng **ổn định đủ cửa sổ theo runbook**, không chỉ một lần synthetic thành công.
- [ ] Đã đánh giá **hậu quả khó đảo ngược, nghĩa vụ nghiệp vụ, an toàn và nguy cơ lộ thông tin** khi liên quan.
- [ ] **G1–G5** hoặc điều kiện tương đương của policy được kiểm chứng; `UNKNOWN` không bị coi là `PASS`.
- [ ] Có **người được ủy quyền quyết định** giữ/nâng/hạ SEV hoặc đổi trạng thái, ghi mức cũ/mới, lý do và thời điểm.
- [ ] **Peak severity và timeline** được giữ nguyên; phân biệt priority hành động và incident severity.
- [ ] Đã cập nhật **truyền thông, handoff, đầu việc tồn dư và mốc đánh giá tiếp theo**.

**Ghi nhớ:** Mitigation tốt là thành tựu quan trọng nhưng chưa phải giấy chứng nhận khôi phục. Chỉ xem xét hạ severity hoặc chuyển trạng thái khi có bằng chứng rằng **người dùng đã làm được việc cần làm, kết quả đúng, hậu quả tồn dư được xử lý thích hợp và biện pháp còn đủ bền cho cửa sổ vận hành liên quan**. Nếu vẫn còn điều chưa biết quan trọng, giữ quyết định thận trọng có giải trình, giao người xác minh và cập nhật lại ngay khi xuất hiện bằng chứng mới.
