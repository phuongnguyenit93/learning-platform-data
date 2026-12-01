# Lưu hồ sơ, bằng chứng và liên kết đến công việc khắc phục

Sau khi sự cố được giảm thiểu và người dùng bắt đầu phục hồi, nhóm ứng trực thường chuyển sang những nhiệm vụ khác. Nếu kiến thức về sự cố chỉ còn trong vài đường dẫn dashboard có cửa sổ mặc định “15 phút gần nhất”, một thread chat bị trôi, hoặc ticket ghi “đã rollback”, vài tuần sau rất khó trả lời: **Sự cố thực sự ảnh hưởng ai? Điều gì đã được chứng minh, điều gì chỉ là giả thuyết? Tại sao đội chọn phương án ấy? Có những biện pháp tạm nào vẫn đang bật? Ai phải xử lý phần rủi ro chưa hết, và khi nào được xác nhận hoàn tất?**

**Lưu hồ sơ, bằng chứng và liên kết đến công việc khắc phục** là việc tạo một bộ dữ kiện **có thể truy vết, bảo vệ và tái sử dụng** từ toàn bộ vòng đời incident: mốc tác động, cảnh báo, quyết định Incident Command, thay đổi hệ thống, chỉ số người dùng, hậu quả dữ liệu, truyền thông, điều kiện đóng và các đầu việc tiếp theo. Hồ sơ tốt không nhằm chứng minh một cá nhân đã “làm đúng mọi bước”; nó giúp những người không trực tiếp tham gia sự cố có thể **kiểm tra kết luận, tiếp tục trách nhiệm và học tập không đổ lỗi** mà không cần dựa vào trí nhớ ca trực.

Bài học thuộc chương **Đóng sự cố** của module `DEVOPS_INCIDENT_MANAGEMENT`, với phạm vi phát triển năng lực phát hiện và phân cấp sự cố, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Tại đây, trọng tâm là **chất lượng và vòng đời của hồ sơ**, khác với việc chỉ “đánh dấu ticket Closed”.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt *incident record*, bằng chứng gốc, bản trích xuất/phân tích, nhật ký quyết định, postmortem, follow-up tracker và tài liệu runbook.
2. Thiết kế một hồ sơ sự cố có **ID ổn định, timeline rõ nguồn, phạm vi tác động, trạng thái phục hồi, rủi ro tồn, vai trò phê duyệt và liên kết bằng chứng**.
3. Lưu metric, log, trace, audit, dữ liệu đối soát và bằng chứng truyền thông sao cho **thời gian, query, phạm vi, phiên bản, độ chắc chắn và giới hạn đo** có thể kiểm tra lại.
4. Gắn các hành động giảm thiểu, bản sửa, rủi ro và công việc cải tiến vào **mạng liên kết hai chiều** có owner và tiêu chí nghiệm thu.
5. Áp dụng nguyên tắc **phân quyền, tối thiểu hóa dữ liệu, lưu giữ theo chính sách, kiểm tra toàn vẹn và xử lý legal hold khi áp dụng**.
6. Xác minh trước closure rằng không có bằng chứng hoặc nghĩa vụ trọng yếu bị bỏ sót; biết cách cập nhật hồ sơ khi phát hiện dữ kiện muộn.

## 1. Hồ sơ sự cố phải trả lời được những câu hỏi nào?

Một incident record có ích cho ít nhất bốn nhóm người đọc:

- **Ca trực kế tiếp:** Hệ thống đang chạy cấu hình nào? Có cách nào nhận biết tái phát? Phần nào chưa được gỡ?
- **Owner kỹ thuật và dữ liệu:** Có đủ bằng chứng để sửa lỗi, đối soát giao dịch và kiểm chứng nghiệm thu không?
- **Product, Support, Leadership và các bên liên quan:** Ai đã bị ảnh hưởng, trong bao lâu, mức độ nào, và những nghĩa vụ nào còn mở?
- **Nhóm postmortem, kiểm toán hoặc quản trị rủi ro khi phù hợp:** Quyết định nào đã được đưa ra với dữ kiện nào tại thời điểm đó? Có đường truy vết từ phát hiện đến cải tiến không?

Hồ sơ cần chứng minh được **quá trình và kết quả**, không chỉ lưu một danh sách lệnh đã chạy.

| Câu hỏi | Nếu chỉ có chat/ticket tóm tắt | Bằng chứng nên giữ |
|---|---|---|
| Người dùng bắt đầu bị ảnh hưởng khi nào? | “Khoảng 9 giờ” không rõ timezone/độ chính xác | SLI/query, time range, bucket, source và khoảng onset |
| Đội phát hiện và tuyên bố sự cố khi nào? | Dựa vào trí nhớ | Alert event, incident creation, SEV/IC decision |
| Hành động nào có hiệu lực? | “Rollback thành công” từ controller | Change audit + revision + traffic/worker behavior |
| Người dùng thật sự phục hồi lúc nào? | HTTP 5xx giảm tại service bị rút tải | Valid completion trên nhu cầu gốc, theo region/tenant |
| Dữ liệu có bị thiếu hoặc trùng không? | “Không thấy lỗi trong log” | Đối soát ledger, pending, duplicate/missing và phạm vi nguồn |
| Tại sao chọn workaround thay vì sửa ngay? | Không có lý do hoặc context | Decision log: giả thuyết, rủi ro, trade-off, approver |
| Rủi ro nào vẫn còn? | “Follow up later” | Risk register, mitigation active, owner, guardrail và deadline |
| Công việc dài hạn đã thực sự hoàn tất chưa? | PR merged, ticket Done | Fix/version, deployment scope, nghiệm thu, SLI/test evidence |
| Khách hàng đã được thông báo chưa? | “Comms sent” | Published message, thời gian, cohort, coverage và ngoại lệ |

**Chất lượng hồ sơ được đo bằng khả năng trả lời những câu hỏi có ý nghĩa**, không bằng số lượng ảnh chụp màn hình hoặc độ dài biên bản.

## 2. Phân biệt các loại tài liệu và tránh tạo nhiều “nguồn sự thật”

### 2.1. Những thành phần chính

| Thành phần | Vai trò | Nơi quản lý điển hình |
|---|---|---|
| **Incident record** | Chỉ mục trung tâm: ID, trạng thái, timeline, tác động, owner, quyết định, liên kết | Incident management system |
| **Evidence manifest** | Danh mục bằng chứng: ID, nguồn, định dạng, thời gian, phạm vi, phân loại bảo mật, vị trí | Kho tài liệu/bằng chứng có kiểm soát |
| **Raw/primary evidence** | Telemetry, audit events, ledger records, nhà cung cấp, message lịch sử | Hệ nguồn được bảo vệ hoặc kho lưu trữ được phép |
| **Derived evidence** | Export truy vấn, biểu đồ cố định, ảnh chụp, bảng đối soát, số tổng hợp | Đối tượng có version liên kết manifest |
| **Decision/action log** | Giả thuyết, ai phê duyệt, lúc nào, vì sao và hậu quả quan sát | Incident record hoặc nhật ký có audit |
| **Communication record** | Nội dung và mốc phát hành, nhóm nhận, mức độ phân phối | Status page, Support/Comms và liên kết audit |
| **Fix/mitigation/risk register** | Thay đổi đã/chưa xác minh, workaround còn active, residual risk | Tracker/runbook liên kết |
| **Postmortem** | Phân tích điều kiện hệ thống và bài học không đổ lỗi | Tài liệu review có liên kết sự cố |
| **Action item / change ticket** | Outcome, DRI, hạn, dependencies, nghiệm thu | Issue/change management system |

Hồ sơ incident là **trang chỉ mục và lịch sử quyết định**, không cần sao chép mọi byte của các hệ thống khác vào đó. Bằng chứng nhạy cảm phải được lưu trong **hệ nguồn hoặc kho có phân quyền**, chỉ ghi metadata và liên kết có kiểm soát tại incident record.

### 2.2. Chọn nơi nào là nguồn cập nhật chính

Ví dụ, một bản sửa có trạng thái thực trong deployment/change tracker. Incident record ghi **“FIX-12 — trạng thái tại closure: đang kiểm chứng staging; xem change ticket …”**. Sau closure, bản sửa được deploy production và nghiệm thu; **change ticket** là nơi cập nhật tiến độ sống, còn incident record giữ **snapshot lúc chốt** và liên kết đến trạng thái mới.

Không nên cập nhật thủ công cùng một trạng thái ở năm bảng riêng rồi chờ các bảng tự đồng bộ. Hãy quy định:

- **Incident record:** các sự kiện và quyết định *as-of* lúc ứng cứu/closure.
- **Evidence repository:** bytes bằng chứng, quyền truy cập, version, thời gian và chính sách lưu.
- **Issue/change tracker:** trạng thái hiện tại của công việc khắc phục.
- **Runbook:** quy trình vận hành đã được review, **không** phải bản sao cuộc trò chuyện trong sự cố.
- **Postmortem:** suy luận, bài học, kiểm chứng giả thuyết và quyết định cải tiến.

## 3. Bộ khung hồ sơ tối thiểu trước khi đóng

Một record tự chứa phải đủ để người đọc hiểu **điều gì đã xảy ra** ngay cả khi họ chưa thể truy cập một số hệ thống nguồn.

| Nhóm trường | Nội dung tối thiểu | Lưu ý |
|---|---|---|
| **Định danh** | Incident ID ổn định, tiêu đề, dịch vụ, môi trường, SEV theo policy | Không lấy tên channel làm ID duy nhất |
| **Phạm vi** | Hành trình, endpoint, region, tenant/cohort, phụ thuộc, loại ảnh hưởng | Mô tả vùng chưa đo được |
| **Mốc thời gian** | Onset, detect, declare, mitigation applied/effective, recovered, closed | Timestamp có timezone và độ chắc chắn |
| **Tác động đo được** | Failed/completed/pending/rejected, latency, backlog, mất/trùng nếu có | Đơn vị, mẫu số, cửa sổ và snapshot |
| **Diễn biến** | Quan sát, giả thuyết, quyết định, thay đổi và kết quả | Tách FACT/HYPOTHESIS/DECISION |
| **Phương án giảm thiểu** | Những thao tác, revision/config, tác động phụ và rollback | Lệnh được chấp nhận chưa phải hành vi đã đổi |
| **Khôi phục** | SLI và guardrail dùng để xác nhận luồng chính/dữ liệu | Bao gồm tài nguyên hạ nguồn và các nhóm bị ảnh hưởng |
| **Phần còn tồn** | Workaround, pending giao dịch, queue/DLQ, DR gap, lỗi chưa sửa | Owner, deadline, monitor, điều kiện escalation |
| **Truyền thông** | Public/internal/support/vendor messages liên quan, lúc gửi và bằng chứng | Không suy sent = delivered/acknowledged |
| **Bằng chứng** | Evidence IDs, links, query/time range, phân loại bảo mật và owner | Không nhúng secrets vào incident |
| **Công việc khắc phục** | Link FIX/MIT/RISK/ACT, DRI, ưu tiên, acceptance và dependency | Theo dõi sống ở tracker |
| **Quyết định closure** | Gate nào đạt/chưa đạt, ngoại lệ được chấp thuận, thẩm quyền, thời điểm | Closure không đồng nghĩa fix triệt để |
| **Kiểm soát hồ sơ** | Version, `as_of`, người chuẩn bị/phê duyệt, quy tắc sửa đổi | Giữ lịch sử thay vì sửa âm thầm |

Các trường có thể được chia thành nhiều tab hay tài liệu, nhưng nên có một **chỉ mục gốc** liên kết chúng và định nghĩa dữ liệu rõ ràng.

## 4. Nguyên tắc bằng chứng: provenance quan trọng hơn hình thức đẹp

**Provenance** là thông tin về nguồn gốc, cách thu thập, biến đổi và người xử lý bằng chứng. Một biểu đồ PNG không có metric name, time range hoặc đơn vị có thể trông thuyết phục nhưng gần như vô ích cho đối chiếu.

### 4.1. Năm câu hỏi cho mỗi bằng chứng

1. **Đến từ đâu?** Hệ thống, service, metric/query, bảng dữ liệu, audit log, provider case nào?
2. **Đang nói về khi nào?** Event time, ingestion time, khoảng quan sát, thời điểm export và timezone?
3. **Bao phủ cái gì?** Production/staging, region, revision, endpoint, tenant, cohort, sampling?
4. **Đã xử lý ra sao?** Filter, nhóm, khử retry, loại bỏ PII, join, sampling, reconciliation, script version?
5. **Bằng chứng hỗ trợ kết luận nào — và không hỗ trợ điều gì?** Ví dụ giảm 5xx ở upstream không chứng minh checkout thành công khi breaker đang OPEN.

### 4.2. Ví dụ metadata của một bằng chứng

| Trường | Giá trị minh họa |
|---|---|
| Evidence ID | `EVD-EDGE-014` |
| Nguồn | Edge gateway metric store; logical checkout operations |
| Mục đích | Xác minh tỷ lệ valid checkout completion |
| Time range UTC | `2026-11-20T09:00:00Z` đến `2026-11-20T09:35:00Z` |
| Query/version | Saved query `checkout-impact-v3`; định nghĩa completion từ ledger |
| Labels/scope | Production, region A, checkout, client types đã đo |
| Kết quả | Completed/failed/pending theo operation ID, có snapshot as-of |
| Sampling | Không lấy mẫu nếu là ledger; nếu metric sample cần ghi tỷ lệ |
| Thu thập lúc | `2026-11-20T10:10:00Z` |
| Bảo mật | Internal restricted; không công khai IDs giao dịch |
| Liên kết | Link tới query cố định hoặc artifact snapshot được quản lý |
| Giới hạn | Không bao phủ thao tác người dùng không tới edge |

**ID và giá trị chỉ minh họa.** Không tạo tên query tưởng tượng trong hồ sơ thật để lấp chỗ trống; metadata phải phản ánh nguồn đã thực sự sử dụng.

### 4.3. Tách FACT, HYPOTHESIS và DECISION

| Loại | Mệnh đề minh họa | Bằng chứng cần giữ |
|---|---|---|
| **FACT** | 09:06 UTC, alert checkout completion firing | Alert event và rule revision |
| **FACT** | 09:13 UTC, rollback command được controller chấp nhận | Change audit |
| **FACT với giới hạn** | 09:18–09:19 UTC, request mới hầu như không còn tới v2 | Routing telemetry; session dài chưa bao phủ |
| **HYPOTHESIS** | Retry v2 có thể khuếch đại độ trễ Inventory | Traces và các giả thuyết đối lập cần kiểm tra |
| **DECISION** | IC phê duyệt rollback thay vì scale database | Decision log, giả định, trade-off và approver |
| **OUTCOME** | Checkout completions phục hồi trong cửa sổ 09:24–09:26 UTC | User SLI, sample/denominator và data guardrails |

Không đưa giả thuyết chưa kiểm chứng vào ô “Root cause confirmed” chỉ vì biểu đồ bắt đầu xanh sau khi thực hiện biện pháp. Postmortem có thể sửa/thu hẹp giả thuyết bằng chứng mới; decision log nên vẫn cho thấy đội **đã biết gì ở thời điểm quyết định**.

## 5. Chốt dòng thời gian có thể tái dựng

### 5.1. Mốc nào phải có?

Thông thường:

- **Impact onset:** thời điểm sớm nhất có bằng chứng người dùng/dữ liệu bắt đầu chịu tác động.
- **Detection:** khi hệ thống hoặc con người phát hiện tín hiệu.
- **Declared/escalated:** lúc SEV và Incident Command được kích hoạt.
- **Mitigation proposed/approved:** thời điểm giả thuyết, quyết định và thẩm quyền.
- **Change applied:** lệnh/chính sách được hệ thống quản lý chấp nhận.
- **Change effective:** hành vi thực tế của request/job/route thay đổi.
- **User recovery verified:** khi hành trình người dùng đạt tiêu chí trong cửa sổ phù hợp.
- **Residual impact resolved/transferred:** hậu quả tồn được xử lý hoặc có bàn giao an toàn theo policy.
- **Closure approved:** người có thẩm quyền xác nhận đóng ứng cứu.

Các mốc này **không phải luôn bằng nhau**. Ví dụ rollback được phê duyệt lúc 09:12, controller nhận lúc 09:13, traffic chuyển thực lúc 09:18 nhưng checkout chỉ đạt điều kiện phục hồi lúc 09:24. Lấy 09:13 làm thời điểm recovery sẽ làm sai báo cáo tác động.

### 5.2. Timestamp và độ chính xác

Ưu tiên ISO 8601 có timezone, ví dụ `2026-11-20T09:24:00Z`. Phân biệt:

| Loại timestamp | Phản ánh điều gì | Lỗi thường gặp |
|---|---|---|
| **Event time** | Sự kiện xảy ra tại nguồn | Clock skew, timestamp do client không đáng tin |
| **Ingestion time** | Collector/broker nhận được event | Buffer/delay dẫn tới kết luận onset muộn |
| **Observed time** | Người/on-call thấy hoặc ghi lại tín hiệu | Không bằng lúc người dùng chịu ảnh hưởng |
| **Decision time** | IC phê duyệt phương án | Không chứng minh đã triển khai |
| **Effective time** | Config/traffic/job thực sự đổi | Có thể khác giữa region/instance |
| **Export/snapshot time** | Lúc tạo bản lưu hoặc chạy truy vấn | Dữ liệu có thể đến muộn, kết quả thay đổi sau đó |

Nếu chỉ có metric bucket một phút hoặc năm phút, ghi **khoảng ước tính** chứ không tạo chính xác giả tới giây. Với clock skew, dùng request ID, trace, queue offset và quan hệ sự kiện khi nguồn timestamp không đủ đáng tin; nêu giới hạn thay vì âm thầm sắp lại thứ tự.

### 5.3. Lưu lý do thay đổi và điều kiện dừng

Decision log nên chứa:

> “09:12 UTC — IC cho rollback checkout v2 sau khi traces cho thấy retry tăng và valid checkout completion giảm. Scale DB không được chọn ở thời điểm đó vì connection gần giới hạn và có nguy cơ tăng áp lực. Dự kiến request mới rời v2; guardrails: không gây duplicate order/payment, DB pool không xấu hơn, checkout completion trên yêu cầu gốc phải cải thiện. Nếu không cải thiện sau cửa sổ đủ mẫu hoặc có sai lệch dữ liệu, dừng mở rộng và đánh giá phương án khác.”

Giữ cả **kết quả quan sát sau hành động**, không chỉ mục tiêu dự kiến. Lập luận có thể không hoàn hảo; postmortem không đổ lỗi quan tâm thông tin và điều kiện đã tạo ra quyết định, không tìm người để quy trách nhiệm.

## 6. Lưu bằng chứng SLI, metric và dashboard để dùng được về sau

### 6.1. Tại sao link dashboard động không đủ?

Đường dẫn tới trang “Last 15m” sẽ hiển thị số liệu hoàn toàn khác vài ngày sau. Dashboard có thể thay query, metric retention hết hạn, label mới, hoặc người được mời xem không đủ quyền. Một bằng chứng tốt nên có:

1. **Metric/query nguyên bản hoặc saved-query version**.
2. **Khoảng thời gian tuyệt đối** và timezone.
3. **Phạm vi** (prod, region, service, revision, tenant class) và loại trừ.
4. **Cửa sổ aggregation, sampling và đơn vị**.
5. **Ảnh/charts hoặc dữ liệu đã export** nếu được phép theo retention.
6. **Cách tính numerator/denominator**, đặc biệt với business outcome.
7. **Giới hạn độ tin cậy**, như log drop hoặc client không tới edge.
8. **Quyền truy cập và vị trí lưu có thể khôi phục sau retention nguồn**.

### 6.2. Phân biệt request gốc và attempts

Giả sử service nhận 1.200 *logical checkout operations*, nhưng do retry ghi 3.100 HTTP calls. Không được báo “3.100 người dùng bị ảnh hưởng”. Nếu 200 operations thất bại cuối cùng, tỷ lệ thất bại trong tập quan sát là \(200/1.200 \approx 16{,}7\%\), **không phải** \(200/3.100\).

Nếu có 40 operations pending tại snapshot, cần tách **completed, failed, pending và rejected**; không tính tất cả pending là thất bại vĩnh viễn hoặc xoá khỏi mẫu số. Sau khi callback tới muộn, lưu **snapshot mới** và liên kết bản cũ để có thể giải thích số liệu thay đổi.

### 6.3. Trước/sau phải có cùng định nghĩa

Một biểu đồ đẹp hơn sau load shedding có thể do request bị từ chối trước khi vào application. Nếu trước mitigation tính trên toàn bộ yêu cầu còn sau mitigation chỉ tính trên request được admission, tỷ lệ thành công sẽ tăng **do mẫu số thay đổi**. Chụp cả:

- Original operations tại edge/client khi đo đáng tin.
- Admitted/rejected/pending.
- Valid business completions.
- Backend attempts, retries, breaker rejects và fallback outcomes.
- Phạm vi vùng/tenant/client, tải và chu kỳ thời gian.

Kết quả chỉ khẳng định được trong **phạm vi và cửa sổ đã ghi**. Không suy từ một canary nhỏ rằng toàn bộ hệ thống đã phục hồi.

### 6.4. Ví dụ truy vấn minh họa

Đoạn PromQL chỉ minh họa ý tưởng lưu truy vấn; tên metric và labels phải dựa vào hệ thống thực, không sao chép chạy vào production mà chưa kiểm tra semantics:

```promql
# Ví dụ: đếm kết quả nghiệp vụ trên tập operation gốc.
# Chỉ đúng nếu mỗi operation_id có đúng một kết quả cuối ở nguồn metric.
sum(increase(checkout_logical_operations_total{
  environment="production",
  region="region-a",
  final_result="completed"
}[5m]))

# Ví dụ: tổng yêu cầu bị từ chối tại edge, cần ghép cùng nhu cầu gốc.
sum(increase(edge_original_requests_total{
  environment="production",
  region="region-a",
  outcome="rejected"
}[5m]))
```

**Cảnh báo về số đếm:** nếu service chỉ emit counter khi xử lý xong, những pending/unknown không có trong mẫu số. Nếu một logical operation có thể phát nhiều event final do retry/replay, counter ở ví dụ cũng không tự khử trùng lặp. Muốn xác nhận kết quả thanh toán, nguồn dữ liệu nghiệp vụ/ledger và idempotency đáng tin hơn tổng raw HTTP status.

## 7. Lưu log, trace, audit và các bằng chứng khác

### 7.1. Logs

Nên giữ **query, time range, service/version, severity, sampling, số dòng, đường dẫn export** nếu policy cho phép, thay vì copy hàng nghìn dòng nguyên bản vào incident record. Đặc biệt:

- Log có thể bị rơi khi collector quá tải; ghi khoảng thiếu.
- Request ID/trace ID giúp liên kết một thao tác qua nhiều tầng, nhưng không biến chúng thành user ID duy nhất.
- Log level thay đổi trong incident có thể làm mức độ chi tiết trước/sau khác nhau.
- Một exception giảm sau khi breaker Open **không** chứng minh user journey tốt lên.

### 7.2. Distributed traces

Gắn trace IDs **có phân quyền**, sampling policy, service graph và mốc có ý nghĩa. Một sampled trace có thể minh họa đường timeout nhưng **không** chứng minh toàn bộ request đều cùng nguyên nhân. Với trace chứa headers/token, phải redaction hoặc hạn chế truy cập trước khi chia sẻ.

### 7.3. Deployment và cấu hình

Lưu:

- Commit/image digest hoặc revision bất biến, môi trường và thời điểm deploy.
- Config/feature flag/routing values trước–sau, scope và người phê duyệt.
- Bằng chứng desired state **và actual serving behavior**.
- Các controller có thể tự revert hoặc ghi đè cấu hình.
- Đường quay lui và yếu tố stateful đã thay đổi không đảo được.

Không chỉ lưu tên tag có thể bị ghi đè như `latest` rồi giả định sau này sẽ chỉ đúng artifact.

### 7.4. Queue và công việc bất đồng bộ

Chụp accepted/enqueued/completed/failed/pending, oldest message age, DLQ, retention/TTL, số retry, ACK/lease và trạng thái drain. **Queue depth bằng 0 không chứng minh tất cả job đã hoàn tất**; message có thể đã hết TTL, chuyển DLQ, ACK quá sớm hoặc bị drop.

### 7.5. Dữ liệu nghiệp vụ và hệ thống ngoài

Với thanh toán, hóa đơn, phân quyền, tồn kho và dữ liệu người dùng:

- Dùng transaction ID/idempotency key trong **nguồn có phân quyền**.
- Ghi thời gian đối soát, hệ nguồn, cách phân loại pending/unknown, duplicate/missing và người xác minh.
- Lưu kết quả tổng hợp/an toàn trong incident record, link chi tiết tới nơi phù hợp.
- Phân biệt response timeout với giao dịch thật sự thất bại; response có thể mất dù side effect đã commit.
- Ghi vendor case/response revision, webhook event time so với delivery time.

Không chạy lại lệnh thanh toán hoặc sửa dữ liệu chỉ để tạo “bằng chứng đẹp”. **Bảo vệ hệ thống và quyền lợi người dùng luôn cao hơn sự hoàn hảo của hồ sơ**.

### 7.6. Truyền thông và quyết định điều phối

Lưu bản cuối hoặc tham chiếu version của status page, thông báo Customer Support, leadership update và vendor case. Với cuộc họp/bridge thoại, người được giao scribe nên ghi **quyết định, lúc nào, ai có thẩm quyền, giả thuyết và hành động tiếp**, không cần ghi âm mọi cuộc nói chuyện nếu không có cơ sở pháp lý hoặc policy cho phép.

## 8. Vòng đời bằng chứng từ lúc phát hiện tới lưu trữ

```mermaid
flowchart TD
    A["Nguồn: metrics, logs, traces, audit, ledger, chat"] --> B["Thu thập trong phạm vi được phép"]
    B --> C["Ghi provenance: nguồn, thời gian, scope, query, collector"]
    C --> D["Phân loại độ nhạy và kiểm tra dữ liệu nhạy cảm"]
    D --> E["Lưu bản gốc/nguồn đáng tin trong kho được bảo vệ"]
    E --> F["Tạo bản dẫn xuất/ảnh/report nếu cần"]
    F --> G["Gắn Evidence ID, version, checksum khi phù hợp"]
    G --> H["Liên kết incident, quyết định, kết luận và action items"]
    H --> I["Kiểm tra quyền, retention, link và độ đầy đủ trước closure"]
    I --> J["Postmortem, audit, nghiệm thu fix và học tập"]
    J --> K["Giữ/xóa theo retention hoặc legal hold hợp lệ"]
```

### 8.1. Thu thập kịp thời nhưng không phá tình trạng vận hành

Trong SEV cao, ưu tiên **ngăn hại và phục hồi**; khi có thể, chỉ định scribe/evidence owner thu mốc và dấu vết tối thiểu. Không làm chậm một thao tác containment dữ liệu nghiêm trọng để chụp màn hình. Tuy nhiên, log retention ngắn, in-memory counters, vùng đang mất mạng hay config dễ thay đổi có thể khiến bằng chứng biến mất sau vài phút. Khi phù hợp và an toàn, lưu **snapshot có metadata** ngay trong ứng cứu.

### 8.2. Bằng chứng gốc và bản đã xử lý

Nếu một log chứa token:

- **Bản gốc** nếu phải giữ theo policy được lưu trong kho có quyền chặt chẽ, tránh nhân bản.
- **Bản redacted** dùng cho postmortem rộng hơn; ghi phương pháp redaction và liên kết nguồn.
- **Bản tổng hợp** dùng cho thông báo hoặc báo cáo quản trị.

Không sửa bản gốc trực tiếp rồi tuyên bố đó là dữ liệu raw. Mỗi bản dẫn xuất nên có `derived_from` và mô tả phép biến đổi, để người có quyền có thể hiểu sự khác nhau.

### 8.3. Kiểm soát truy cập theo mục đích

Không phải ai tham dự incident cũng cần quyền xem ledger giao dịch, dữ liệu cá nhân hoặc dấu vết bảo mật. Quy tắc cơ bản:

1. Phân loại dữ liệu theo chính sách.
2. Giới hạn quyền đọc/ghi theo vai trò và nhu cầu thực.
3. Dùng kho được phê duyệt, mã hóa và audit truy cập nếu policy yêu cầu.
4. Chỉ chia sẻ liên kết vào đối tượng có quyền; **link không phải giấy phép để bỏ qua authorization**.
5. Gỡ token, cookie, mật khẩu, dữ liệu thẻ hoặc thông tin cá nhân khỏi bản tóm tắt chung.
6. Khi có đối tác/vender, dùng kênh trao đổi được phép, không gửi toàn bộ log production tùy tiện.

## 9. Bảo đảm tính toàn vẹn mà không tuyên bố quá mức

**Checksum/hash** có ích để nhận biết một file lưu trữ có thay đổi ngoài dự kiến, nhưng **hash một mình không chứng minh file đúng nguồn, không bị giả mạo trước khi hash, hay được lưu trong kho bất biến**. Nếu bằng chứng dùng cho kiểm toán, tranh chấp hoặc sự kiện an ninh, phải theo quy trình chuyên môn về chứng cứ, quyền, log truy cập và bảo quản.

### 9.1. Lưu metadata toàn vẹn ở mức hợp lý

| Trường | Mục đích | Giới hạn |
|---|---|---|
| `artifact_id` | ID ổn định của bằng chứng | Không dựa hoàn toàn tên file người dùng đặt |
| `source_system` | Gốc thu thập | Cần xác nhận collector thực sự đọc đúng hệ |
| `collected_at` | Lúc tạo snapshot | Không phải lúc incident diễn ra |
| `content_sha256` | Kiểm tra file bytes có đổi | Không xác thực nguồn nếu không có cơ chế bổ sung |
| `storage_uri` | Nơi lưu được quản lý | Đường dẫn có thể chuyển; nên có ID ổn định hoặc redirect |
| `classification` | Phân loại độ nhạy | Không thay thế ACL thực tế |
| `derived_from` | Liên kết bản xử lý với bằng chứng gốc | Cần ghi cả script/query/version |
| `access_policy` | Ai được xem/duyệt | Phải được thực thi ở storage |
| `retention_policy` | Quy tắc giữ/xóa/đánh giá | Không tự đặt thời hạn theo phỏng đoán |
| `legal_hold` | Yêu cầu giữ theo quy trình khi áp dụng | Không tự kích hoạt/hủy vì tiện lợi |

### 9.2. Ví dụ pseudocode kiểm tra checksum

Đoạn Python sau là **mã minh họa**. Không chạy trên dữ liệu thật trong bài học và không tự động xuất bí mật ra nơi khác:

```python
import hashlib
from pathlib import Path

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_artifact(path: Path, expected_sha256: str) -> bool:
    actual = sha256_file(path)
    return actual.lower() == expected_sha256.lower()


# Chỉ dùng với artifact mà chính sách cho phép truy cập.
# Không suy ra nguồn gốc hay sự thật của log chỉ từ phép so hash.
```

Với hệ thống lưu trữ có versioning, object lock, retention và audit, phải dựa vào **cấu hình được tổ chức phê duyệt**; một tệp có checksum không đương nhiên đáp ứng yêu cầu pháp lý. Nếu evidence chứa dữ liệu nhạy cảm, cả bản checksum/manifest cũng cần bảo vệ phù hợp vì tên file, IDs hoặc metadata có thể tiết lộ thông tin.

## 10. Chính sách lưu giữ, xóa và ngoại lệ

### 10.1. Không có một thời hạn lưu giữ dùng được cho mọi incident

Tùy tính chất hồ sơ, chính sách nội bộ, hợp đồng, loại dữ liệu và yêu cầu pháp lý áp dụng, thời gian lưu có thể khác nhau. Bài học này **không đề ra một con số ngày/tháng/năm bắt buộc**. Thay vào đó, cần xác định:

- **Loại dữ liệu:** incident summary, raw logs, payment ledger, security artifacts, chat, support records, dashboards.
- **Mục đích giữ:** học tập, vận hành, chứng minh nghĩa vụ, tranh chấp hoặc điều tra chuyên biệt.
- **Nơi lưu:** hệ nguồn, kho bằng chứng, tracker, backup và các bản sao dẫn xuất.
- **Người quản lý retention:** owner của từng hệ thống, Security/Privacy/Legal khi liên quan.
- **Phương thức kết thúc:** xóa hoặc ẩn theo quyền và chính sách; không giữ dữ liệu nhạy cảm mãi vì “biết đâu cần”.
- **Ngoại lệ:** legal hold hoặc yêu cầu bảo quản hợp lệ theo thẩm quyền.

### 10.2. Ma trận retention theo loại đối tượng

| Loại | Điều cần giữ để tái dựng | Rủi ro nếu thiếu/chưa phân loại |
|---|---|---|
| Incident summary/timeline | ID, mốc, nguồn, version, quyết định, ảnh hưởng | Không đo được tác động/MTTR, không truy vết kết luận |
| Dashboard/query snapshot | Query, time range, labels, data/export được phép | Link động mất nghĩa sau retention nguồn |
| Raw application logs | Bản cần thiết theo scope và retention, nếu hợp lệ | Lộ token/PII nếu nhân bản quá rộng |
| Data/payment evidence | Ledger và reconciliation theo quyền, kết quả tổng hợp | Sai kết luận về giao dịch và nghĩa vụ |
| Security investigation | Theo luồng chuyên biệt, chain-of-custody khi bắt buộc | Lộ thông tin hoặc mất tính toàn vẹn chứng cứ |
| Change/config audit | Revision, người thao tác, thời điểm, quyết định | Không phân biệt đã deploy với có hiệu lực |
| Customer communication | Message version, thời gian, kênh, coverage | Không xác định ai đã được thông báo |
| Fix/mitigation/risk tracker | Lịch sử status, DRI, approval, DoD, link evidence | Workaround bị quên, risk accepted thiếu cơ sở |

**Nếu có yêu cầu giữ bắt buộc, không xóa “đúng hạn tự động” mà bỏ qua legal hold hợp lệ.** Ngược lại, legal hold phải được xử lý bởi người có thẩm quyền và có phạm vi; đội on-call không tự kéo dài lưu giữ dữ liệu nhạy cảm vô thời hạn.

### 10.3. Đường dẫn có thể tồn tại khi dữ liệu gốc đã hết retention

Một dashboard link không đồng nghĩa bằng chứng còn truy cập được. Trước closure, cần quyết định **có phải xuất một snapshot được phép** hay không; nếu có, lưu ở kho thích hợp và liên kết thay vì để đồ thị biến mất sau vài ngày. Nếu chính sách không cho export raw data, lưu **mô tả truy vấn/kết quả tổng hợp đã được duyệt** và ghi giới hạn tái dựng.

## 11. Thiết kế liên kết Incident → Bằng chứng → Quyết định → Khắc phục

Một hệ thống hồ sơ tốt trả lời không chỉ *“có ticket nào?”*, mà còn **ticket đó xử lý vấn đề nào, dựa trên bằng chứng nào, bằng cách nào được nghiệm thu**.

```mermaid
flowchart LR
    I["INC-2406: Incident record"] --> T["Timeline & impact snapshot"]
    I --> E["Evidence manifest"]
    I --> D["Decision log"]
    I --> C["Communication records"]
    E --> E1["EVD-01: edge SLI"]
    E --> E2["EVD-02: routing audit"]
    E --> E3["EVD-03: payment reconciliation"]
    D --> M["MIT-01: rollback & worker limit"]
    I --> R["RISK-01: backlog/duplicate risk"]
    I --> P["PM-01: blameless postmortem"]
    P --> F["FIX-01: retry budget"]
    P --> A["ACT-02: alert completion"]
    P --> B["ACT-03: drill failover"]
    M --> R
    F -. "Validation" .-> E1
    R -. "Evidence & owner" .-> E3
    A -. "Why needed" .-> E1
```

### 11.1. Định nghĩa quan hệ, không chỉ dán URL

| Từ | Tới | Quan hệ được ghi | Lợi ích |
|---|---|---|---|
| Incident | Evidence | `supported_by` | Kết luận về tác động có nguồn |
| Incident | Decision | `had_decision` | Truy vết vì sao chọn biện pháp |
| Decision | Change/Mitigation | `executed_as` | Thao tác nào hiện thực quyết định |
| Mitigation | Risk | `controls` hoặc `introduces` | Biết workaround đang bảo vệ hay tạo rủi ro |
| Finding | Fix ticket | `addressed_by` | Bản sửa xử lý cơ chế nào |
| Fix ticket | Test/deployment evidence | `validated_by` | “Done” gắn với kết quả thực |
| Risk | Owner/monitor | `owned_by` / `detected_by` | Không bỏ rơi residual |
| Incident | Postmortem | `reviewed_in` | Nối sự kiện với bài học |
| Action item | Runbook | `updates` | Xác nhận cải tiến vận hành đã đưa vào sử dụng |
| Communication | Incident snapshot | `derived_from` | Không thông báo khác một sự thật đã chốt |

Tên quan hệ chỉ **minh họa**; hệ thống issue tracker có thể dùng `relates to`, `blocks`, `is caused by` hoặc custom link. Điều cốt lõi là người đọc hiểu **ý nghĩa liên kết**, không chỉ thấy một URL rời rạc.

### 11.2. Giữ liên kết hai chiều với nơi quản lý sống

Từ incident record, người đọc mở được FIX-01. Từ FIX-01, người xử lý mở ngược về incident, bằng chứng và acceptance. Cách này:

- Tránh ticket bị tách khỏi lý do nó được tạo.
- Giúp QA/reviewer biết điều gì phải kiểm chứng.
- Giúp Incident Commander nhìn còn những risk/MIT nào chưa có owner.
- Giúp postmortem đánh giá hiệu quả của action items.
- Hạn chế tạo trùng ticket cho một finding.

Nếu công cụ chỉ hỗ trợ một chiều, ghi link ngược bằng trường chuẩn của tracker hoặc phần mô tả có cấu trúc. Không phụ thuộc vào việc người đọc phải dò tên ticket bằng search tự do.

### 11.3. Tách trạng thái tại closure khỏi trạng thái hiện tại

Ví dụ:

> “Tại snapshot closure `2026-11-20T10:15Z`: FIX-01 đang ở trạng thái `staging verified, prod rollout pending`. Xem change ticket cho trạng thái hiện tại.”

Một tuần sau fix có thể đã vào production. **Không sửa ngầm bản closure như thể fix đã được triển khai ngay ngày xảy ra sự cố**. Giữ snapshot lịch sử và cập nhật tracker sống; có thể thêm amendment nhắc mốc mới.

## 12. Workaround, residual risk và action items phải được liên kết đúng

Một lỗi phổ biến là chỉ liên kết bản sửa code, nhưng không ghi **những điều hệ thống vẫn làm khác bình thường**.

### 12.1. Workaround register

| MIT | Trạng thái tại closure | Bằng chứng & tác dụng phụ | Điều kiện gỡ | Owner |
|---|---|---|---|---|
| MIT-01: Recommendation flag OFF | Active; thực tế đã ngừng gọi nhánh gợi ý | Valid checkout tốt hơn; thiếu gợi ý đã được chấp nhận tạm | Dependency khỏe, canary ON, retry/latency guardrails | Product API Owner |
| MIT-02: report concurrency giảm | Active; DB QPS giảm | Checkout được bảo vệ; report queue tích job | DB headroom, oldest age/TTL an toàn, staged resume | Reporting Owner |
| MIT-03: traffic shift region | Đang nhận traffic ở đích dự phòng | Người dùng phục hồi; vùng đích có ít headroom hơn | Failback phù hợp dữ liệu, writer ownership, capacity | Traffic/Data Owner |

Không tự gỡ flag hoặc nới limit chỉ vì fix ticket chuyển sang Done. Điều kiện gỡ phải có **bằng chứng production, phương án dừng và người có quyền thực hiện**.

### 12.2. Residual-risk register

Một rủi ro nên có **scenario – trigger – impact – current control – monitor – owner – review/acceptance authority**.

Ví dụ:

> **RISK-REPORT-01:** Nếu producer tiếp tục tạo báo cáo nhanh hơn khả năng xử lý trong lúc worker bị giới hạn, oldest message age có thể vượt deadline/retention, gây mất hoặc chậm quyền lợi đã hứa. MIT-02 đang bảo vệ DB; Reporting Owner theo dõi queue age, DLQ, accepted/completed. Escalate trước ngưỡng hại; quyết định chấp thuận/giới hạn phải theo policy.

Không đánh dấu `risk accepted` chỉ vì kỹ sư thấy “rủi ro thấp”. Phải có người có thẩm quyền và **giới hạn, thời hạn cùng điều kiện kích hoạt đánh giá lại**. Với thu tiền trùng, lộ dữ liệu, sai phân quyền hoặc split-brain, hại đang tiếp diễn **không** thể hợp thức hóa bằng một ticket follow-up.

### 12.3. Tiêu chí nghiệm thu các công việc khắc phục

| Loại công việc | Một đầu ra đo được | Bằng chứng nghiệm thu |
|---|---|---|
| Fix retry budget | Không khuếch đại attempts vượt ngân sách dưới failure injection | Test kết hợp canary, original operations, downstream SLI |
| Đối soát payment | Pending/unknown được phân loại, không tạo duplicate mới | Ledger và vendor reconciliation trong phạm vi |
| Drain report backlog | Accepted jobs được completed/failed hợp lệ hoặc xử lý ngoại lệ | Job ledger, oldest age, DLQ, deadlines |
| Gỡ feature flag | Chức năng trở lại mà không phá luồng chính | Staged enable, business SLI, data guardrails |
| Cập nhật cảnh báo | Phát hiện sớm sai lệch outcome với ít false alarms chấp nhận được | Rule, test firing/notification route, runbook |
| Diễn tập failover | Đạt mục tiêu phục hồi và không vi phạm bất biến dữ liệu | Exercise log, timelines, rollback và findings |
| Postmortem | Phân tích không đổ lỗi, cải tiến có owner và DoD | Review record, action tracker và follow-up |

**PR merged, deploy succeeded hoặc tài liệu được tạo không tự động là acceptance.** Gắn ticket tới evidence và reviewer có thẩm quyền để chứng minh kết quả trong phạm vi đã định.

## 13. Quy trình bàn giao hồ sơ trong Incident Command

```mermaid
flowchart TD
    A["IC xác minh core recovery và safety gates"] --> B["Scribe gom timeline, decisions và source links"]
    B --> C["Technical/Data owners đối chiếu SLI, data và mitigation"]
    C --> D["Evidence owner phân loại, lưu snapshot và access"]
    D --> E["Tạo/đối chiếu FIX, MIT, RISK, ACT và postmortem links"]
    E --> F{"Mỗi residual có DRI, DoD, hạn, monitor và escalation?"}
    F -->|Không| G["Bổ sung owner/plan hoặc giữ ứng cứu khi còn hại"]
    G --> E
    F -->|Có| H["Kiểm lại link, phiên bản, retention, quyền truy cập"]
    H --> I{"Closure gates và phê duyệt đủ?"}
    I -->|Không| J["Ghi blocker, tiếp tục xác minh"]
    J --> C
    I -->|Có| K["IC chốt snapshot và giao hồ sơ cho chủ sở hữu thường trực"]
    K --> L["Postmortem, fix validation và các amendments về sau"]
```

### Vai trò trong quá trình chốt

| Vai trò | Những việc cần làm | Điều không nên giả định |
|---|---|---|
| **Incident Commander** | Phê duyệt closure snapshot/gates theo policy, xác nhận rủi ro còn tồn có đường xử lý | IC tự xác minh mọi ledger/trace |
| **Scribe/Incident Recorder** | Xây timeline, decision log, ID, liên kết, version và danh mục bằng chứng | Người ghi chép tự có quyền quyết định dữ liệu đúng |
| **Technical Lead/On-call** | Bằng chứng cấu hình, deployment, runtime behavior, SLI và rollback | Một lệnh chạy thành công nghĩa người dùng phục hồi |
| **Data/Domain Owner** | Đối soát, xác nhận tính đúng đắn, stateful/writer và dữ liệu đến muộn | HTTP 200 là bằng chứng thanh toán đã đúng |
| **Security/Privacy/Legal nếu liên quan** | Phân loại, quyền, retention/hold, thông báo chuyên biệt | Mọi thành viên incident được đọc raw evidence |
| **Communications Lead** | Lưu bản thông báo, mốc và coverage theo kênh, không nói quá dữ kiện | `Sent` đồng nghĩa `Delivered` |
| **Follow-up DRI** | Nhận việc, DoD, rủi ro, mốc, quyền truy cập bằng chứng | Được gán tên là đã nhận trách nhiệm |
| **Postmortem facilitator** | Dùng nguồn đã chốt, ghi hypothesis vs fact và action items | Kết luận nguyên nhân chỉ từ thời điểm deploy |

Trong đội nhỏ, một người có thể kiêm vai trò nhưng phải **rõ ai cung cấp bằng chứng, ai review và ai phê duyệt quyết định**.

### Handoff hai chiều

Người nhận công việc/hồ sơ nên xác nhận:

1. Có thể mở incident record và các bằng chứng cần thiết trong quyền của mình.
2. Hiểu trạng thái hiện tại, các giới hạn của kết luận và những nguồn còn thiếu.
3. Biết workaround nào chưa được gỡ, alert nào phải xem và điều kiện khi nào escalate.
4. Có DRI, deadline/review và acceptance criteria cho việc được giao.
5. Biết cách bổ sung bằng chứng/cập nhật ticket mà vẫn giữ snapshot closure nguyên vẹn.

Một câu “đã gửi link trong chat” không chứng minh người trực đã nhận đủ quyền hoặc đã chấp thuận công việc.

## 14. Tình huống xuyên suốt: checkout timeout, rollback và giao dịch chưa rõ

**Tình huống giả định:** Checkout v2 được phát hành trong region A. Khi Inventory trả chậm, retry tăng, database connection bị bão hòa. IC cho rollback về v1 và giới hạn report worker. Checkout chính phục hồi; nhưng một số payment callbacks đến muộn, report queue vẫn tích job, Recommendation flag còn OFF và fix retry dài hạn chưa production.

Số liệu chỉ **minh họa phương pháp ghi hồ sơ**, không là threshold cho production.

### 14.1. Timeline và nguồn

| Mốc UTC | Diễn biến | Evidence ID | Confidence |
|---|---|---|---|
| 09:00:20 | Rollout v2 hoàn tất trên control plane | EVD-DEPLOY-01 | Confirmed cho lệnh deploy |
| 09:02–09:04 | Checkout errors tăng, onset ước tính trong khoảng | EVD-EDGE-01 | Estimated từ bucket và trace |
| 09:06:10 | Cảnh báo completion rate kích hoạt | EVD-ALERT-01 | Confirmed |
| 09:09:00 | IC tuyên bố incident, phân SEV | EVD-INCLOG-01 | Confirmed |
| 09:12:30 | IC duyệt rollback v2 và giới hạn worker | EVD-DEC-01 | Confirmed |
| 09:13:10 | Controller nhận rollback | EVD-CHANGE-01 | Confirmed; chưa phải phục hồi |
| 09:18–09:19 | Request mới rời v2 trong phạm vi giám sát | EVD-ROUTE-01 | Confirmed với giới hạn connection cũ |
| 09:24–09:26 | Checkout valid completions đạt điều kiện recovery | EVD-USER-01 | Theo cửa sổ SLI và cohort |
| 10:05 | Đối soát payment operations trong tập đã xác định | EVD-PAY-01 | Theo ledger/vendor snapshot |
| 10:20 | IC xem điều kiện closure và rủi ro còn lại | EVD-CLOSE-01 | Quyết định chờ phê duyệt cuối nếu còn blocker |

Không suy tự động “v2 gây lỗi” chỉ vì release gần mốc onset; giả thuyết retry cần trace, thử nghiệm và các bằng chứng đối lập. **Bằng chứng audit xác nhận deploy** khác với **bằng chứng nghiệp vụ xác nhận tác động**.

### 14.2. Lưu hai snapshot kết quả để không xóa lịch sử

Giả sử cohort xác định được 2.400 logical checkout operations gốc, đã khử retries. Tại snapshot phục hồi 09:24:

| Kết quả | Số logical operations |
|---|---:|
| Completed correctly | 1.590 |
| Failed definitively | 510 |
| Pending/unknown | 300 |
| **Tổng cohort** | **2.400** |

Tại snapshot đối soát 10:05, trong 300 pending có 280 completed, 20 failed:

| Kết quả | Số logical operations |
|---|---:|
| Completed correctly | 1.870 |
| Failed definitively | 530 |
| Pending/unknown | 0 |
| **Tổng cohort không đổi** | **2.400** |

Hồ sơ phải giữ cả **snapshot 09:24** và **snapshot 10:05**, kèm `as_of`, query/ledger, logic phân loại, quyền xem và người đối soát. Không xóa nhóm 300 pending khỏi lịch sử như thể mọi thao tác đều có kết quả ngay. Trong 280 completed muộn, một số người vẫn đã chịu **tác động độ trễ** theo cam kết; không suy rằng họ “không bị ảnh hưởng”.

Đặc biệt, 2.400 logical operations **không phải 2.400 khách hàng duy nhất** và không bao gồm những thao tác không tới được edge nếu nguồn dữ liệu không quan sát. Lưu giới hạn ấy cùng số liệu.

### 14.3. Các bằng chứng cần giữ

| ID | Nội dung | Phân loại và nơi lưu phù hợp | Liên kết |
|---|---|---|---|
| EVD-EDGE-01 | Query edge SLI, bucket/region và onset ước tính | Internal metrics export | Timeline và impact |
| EVD-ROUTE-01 | Traffic thực tới v1/v2 sau rollback | Ops restricted nếu có topology nội bộ | Decision MIT-ROLLBACK |
| EVD-USER-01 | Valid completions trên operation gốc | Business SLI có kiểm soát | Recovery gate |
| EVD-PAY-01 | Payment ledger/vendor reconciliation theo ID riêng | Data/Payment restricted | RISK-PAY, PAY-01 |
| EVD-QUEUE-01 | Accepted/completed, oldest age, DLQ của report | Internal Ops | MIT-WORKER, REP-02 |
| EVD-COMMS-01 | Status page và Support macro đã phát hành | Tùy public/internal | Communication gate |
| EVD-CHANGE-01 | Revision/flag/worker change audit | Internal Ops | Fix/Mitigation |
| EVD-CLOSE-01 | IC closure decision/ngoại lệ, version hồ sơ | Incident record có phân quyền | Tất cả closure gates |

Không để chi tiết giao dịch nhạy cảm ở EVD-PAY-01 bị copy trực tiếp vào bảng incident chia sẻ rộng. **Chỉ lưu tổng hợp và link nguồn có phân quyền**.

### 14.4. Follow-up liên kết từ hồ sơ

| Ticket | Vấn đề/đầu ra | DRI | DoD/bằng chứng cần có | Liên kết quan hệ |
|---|---|---|---|---|
| FIX-RETRY-01 | Retry budget/deadline được kiểm chứng production | Checkout Owner | Failure injection, canary, valid SLI và data guardrails | Addresses hypothesis/mitigation risk |
| PAY-RECON-02 | Xử lý các payment exceptions | Payment Owner | Vendor/ledger match, idempotency và xử lý ngoại lệ | Resolves RISK-PAY, EVD-PAY-01 |
| REP-DRAIN-03 | Job đã nhận hoàn tất hoặc có phương án hợp lệ | Reporting Owner | Accepted–completed–DLQ, oldest age và SLA | Removes MIT-WORKER safely |
| OBS-ALERT-04 | Alert phát hiện retry amplification | Observability Owner | Test alert tới đúng on-call, query và runbook link | Prevents late detection |
| RUNBOOK-05 | Quy trình rollback và validation đủ guardrail | SRE Operations Owner | Peer review và diễn tập có ghi kết quả | Updates incident response guide |
| POST-06 | Postmortem không đổ lỗi | Facilitator | Timeline/evidence, findings, actions có DRI | Reviews incident |

Không chuyển `FIX-RETRY-01` sang Done chỉ vì PR đã merged nếu chưa có bằng chứng production. Không gỡ MIT-WORKER đồng loạt nếu DB không đủ headroom. Không đánh dấu PAY-RECON-02 an toàn nếu vẫn có tác dụng tài chính chưa rõ và chưa được kiểm soát.

### 14.5. Hai cách kết thúc có thể đúng theo policy

- **Policy yêu cầu fully restored:** giữ incident chưa đóng cho đến khi những chức năng trong phạm vi bắt buộc trở lại và rủi ro/dữ liệu đạt điều kiện.
- **Policy cho phép closure với residual đã chấp thuận:** kết thúc ứng cứu chủ động khi luồng chính và tính đúng đắn đã an toàn, phần còn lại có owner, giới hạn, alert, deadline và phê duyệt cần thiết.

Dù chọn cách nào, **bằng chứng và ownership không được biến mất khi đổi nhãn trạng thái**. Kết quả closure phải nêu rõ gate đạt, gate chưa đạt, ngoại lệ và người có thẩm quyền.

## 15. Mẫu cấu trúc thư mục và nguyên tắc đặt tên

Đây là **mô hình khái niệm**, không yêu cầu tạo folder thật trong hệ thống đang học. Trong sản phẩm cụ thể, dùng kho đã được tổ chức phê duyệt, không tùy tiện sao chép evidence nhạy cảm:

```text
INC-EXAMPLE-2406/
  incident-summary-v1.md
  timeline-and-decisions-v1.md
  evidence-manifest-v1.yml
  communication-index-v1.md
  postmortem-link.txt
  follow-up-index-v1.md
  approved-exports/
    EVD-EDGE-01-summary.csv
    EVD-ROUTE-01-summary.json
  restricted-references/
    EVD-PAY-01-pointer.txt
```

Không coi đường dẫn file là phương thức bảo mật: **quyền truy cập được thực thi ở storage**, và `restricted-references` chỉ chứa reference an toàn tới kho chuyên biệt, không chứa dữ liệu thanh toán raw. Nếu hệ thống dùng issue tracker/wiki/object storage với ID bất biến, có thể không cần cấu trúc thư mục như trên. Mục tiêu là **định danh, tính tìm được và kiểm soát vòng đời**.

### Quy tắc đặt tên hữu ích

- Incident ID ổn định, không lệ thuộc ngày đổi tên.
- Evidence ID là duy nhất **trong phạm vi hồ sơ**, gắn mục đích rõ.
- File export có version và loại dữ liệu, tránh `final-final-2.csv`.
- Query/dashboard link dùng **time range tuyệt đối**.
- Ghi timezone, as-of snapshot, revision của schema/query ở metadata.
- Không đưa tên khách hàng, email, token hoặc transaction ID vào filename công khai.
- Link ổn định hoặc có owner theo dõi khi hệ thống đổi URL/migrate.

## 16. Mẫu evidence manifest và hồ sơ closure

YAML dưới đây là **mẫu ghi metadata minh họa, không phải cấu hình production hoặc công cụ chạy tự động**. Các trường cần ánh xạ sang chính sách và hệ thống quản lý tài liệu thực; các URL là tham chiếu mô tả, không phải đường dẫn thật.

```yaml
incident:
  id: "INC-EXAMPLE-2406"
  module: "DEVOPS_INCIDENT_MANAGEMENT"
  chapter: "Đóng sự cố"
  topic: "Lưu hồ sơ, bằng chứng và liên kết đến công việc khắc phục"
  service: "checkout-platform"
  environment: "production"
  severity: "Theo bảng SEV của tổ chức"
  record_version: 1
  as_of: "2026-11-20T10:20:00Z"
  timezone: "UTC"
  status: "CLOSURE_REVIEW_PENDING_APPROVAL"
  incident_commander: "IC theo ca"
  scribe: "Incident recorder"
  evidence_owner: "SRE/Observability được chỉ định"
  classification: "INTERNAL"

scope:
  affected_journeys:
    - "Checkout"
    - "Payment status của một tập operation được xác định"
  affected_regions:
    - "Region A"
  suspected_segments:
    - "Client giữ session v2 sau rollback"
    - "Requests không tới được edge: chưa đo"
  known_limitations:
    - "Không suy operations thành users duy nhất"
    - "Dữ liệu client-side không bao phủ toàn bộ người dùng"

timeline:
  impact_onset:
    estimate_from: "2026-11-20T09:02:00Z"
    estimate_to: "2026-11-20T09:04:00Z"
    evidence: ["EVD-EDGE-01"]
    confidence: "ESTIMATED"
  detected_at: "2026-11-20T09:06:10Z"
  declared_at: "2026-11-20T09:09:00Z"
  mitigation_applied_at: "2026-11-20T09:13:10Z"
  mitigation_effective_window: "2026-11-20T09:18:00Z..09:19:00Z"
  core_recovered_window: "2026-11-20T09:24:00Z..09:26:00Z"
  closure_decision_at: "PENDING"

impact_snapshots:
  - as_of: "2026-11-20T09:24:00Z"
    cohort: "2.400 original logical checkout operations"
    completed_correctly: 1590
    failed_definitively: 510
    pending_unknown: 300
    evidence: ["EVD-USER-01"]
  - as_of: "2026-11-20T10:05:00Z"
    cohort: "Cùng tập 2.400 operations"
    completed_correctly: 1870
    failed_definitively: 530
    pending_unknown: 0
    evidence: ["EVD-PAY-01"]

evidence_manifest:
  - id: "EVD-EDGE-01"
    type: "METRIC_QUERY_AND_SNAPSHOT"
    supports: ["IMPACT_ONSET", "SCOPE"]
    source_system: "Edge gateway / metrics"
    query_reference: "Tên saved query/version thực tế khi có"
    time_range_utc: "2026-11-20T09:00:00Z..09:35:00Z"
    environment: "production"
    scope: "Region A / Checkout"
    collected_at: "Timestamp lấy snapshot"
    classification: "INTERNAL"
    storage_reference: "Link artifact do kho được duyệt cấp"
    content_sha256: "Điền checksum khi thực sự tính"
    limitations:
      - "Không bao phủ client request không đến edge"

  - id: "EVD-CHANGE-01"
    type: "DEPLOYMENT_AUDIT"
    supports: ["MITIGATION_APPLIED"]
    source_system: "Deployment/Change controller"
    revision: "Build digest/config revision thực tế"
    observed_at: "2026-11-20T09:13:10Z"
    classification: "RESTRICTED_OPS"
    storage_reference: "Audit link có phân quyền"
    limitations:
      - "Controller accepted chưa chứng minh route effective"

  - id: "EVD-USER-01"
    type: "BUSINESS_OUTCOME"
    supports: ["CORE_RECOVERY"]
    source_system: "Logical operation ledger + user SLI"
    method: "Khử retry bằng operation key theo hợp đồng"
    snapshot_as_of: "2026-11-20T09:24:00Z"
    classification: "RESTRICTED_BUSINESS"
    storage_reference: "Summary trong kho được duyệt"
    limitations:
      - "Pending được đối soát ở snapshot sau"

  - id: "EVD-PAY-01"
    type: "RECONCILIATION"
    supports: ["DATA_SAFETY", "PENDING_RESOLUTION"]
    source_system: "Payment ledger và provider status"
    snapshot_as_of: "2026-11-20T10:05:00Z"
    classification: "RESTRICTED_PAYMENT"
    storage_reference: "Reference tới hệ Data/Payment có quyền"
    limitations:
      - "Phạm vi đối soát theo cohort đã xác định"

  - id: "EVD-CLOSE-01"
    type: "INCIDENT_DECISION"
    supports: ["CLOSURE_GATE"]
    source_system: "Incident record"
    status: "PENDING_APPROVAL"
    classification: "INTERNAL"
    storage_reference: "Decision log link"

decision_log:
  - id: "DEC-01"
    decision: "Rollback checkout v2, giảm concurrency report"
    decided_at: "2026-11-20T09:12:30Z"
    authorized_by: "Incident Commander"
    rationale: "Giảm retry và bảo vệ DB trong khi điều tra"
    evidence_seen: ["EVD-EDGE-01"]
    executed_as: ["MIT-ROLLBACK", "MIT-REPORT"]
    validation_evidence: ["EVD-CHANGE-01", "EVD-USER-01"]

active_mitigations:
  - id: "MIT-REPORT"
    state_at_closure: "ACTIVE"
    impact: "Báo cáo có thể chậm"
    owner: "Reporting Owner phải xác nhận"
    evidence: ["EVD-USER-01"]
    review_at: "Mốc được owner và IC thống nhất"
    restoration: "Nới worker theo bậc khi DB headroom an toàn"
    related_risks: ["RISK-BACKLOG-01"]

residual_risks:
  - id: "RISK-BACKLOG-01"
    scenario: "Backlog report vượt deadline/retention"
    impact: "Báo cáo chậm hoặc thiếu"
    controls: ["MIT-REPORT", "Queue oldest-age alert"]
    monitoring: "Oldest age, DLQ, accepted-completed ledger"
    owner: "Reporting Owner"
    acceptance_status: "PENDING_AUTHORIZED_REVIEW"
    escalation: "Nếu có nguy cơ vi phạm SLA/retention"

follow_up_links:
  - ticket_id: "FIX-RETRY-01"
    relationship: "ADDRESSES_FAILURE_MECHANISM"
    accountable_owner: "Checkout Owner"
    expected_outcome: "Fix retry verified in production"
    acceptance: "Failure test, canary, business SLI, data guardrails"
    source_evidence: ["EVD-EDGE-01", "EVD-USER-01"]
    status_at_closure: "VALIDATED_PREPROD_ONLY"
    tracker_reference: "Link ticket thật"
  - ticket_id: "PAY-RECON-02"
    relationship: "RESOLVES_DATA_EXCEPTIONS"
    accountable_owner: "Payment Owner"
    expected_outcome: "Đối soát transaction trong phạm vi"
    acceptance: "Vendor/ledger match, audit và xử lý ngoại lệ"
    source_evidence: ["EVD-PAY-01"]
    tracker_reference: "Link ticket thật"
  - ticket_id: "REP-DRAIN-03"
    relationship: "REMOVES_MITIGATION_SAFELY"
    accountable_owner: "Reporting Owner"
    expected_outcome: "Report backlog được xử lý và hạn chế được gỡ"
    acceptance: "Accepted-completed, DLQ, DB headroom và SLI"
    linked_mitigation: "MIT-REPORT"
    tracker_reference: "Link ticket thật"

communications:
  public_status: "Link thông báo với time/version thật"
  support_handoff: "Link macro/FAQ với người nhận"
  oncall_handoff: "Link runbook và acknowledgment"
  message_as_of: "Timestamp của factsheet"
  delivery_exceptions: "Ghi ngoại lệ có owner khi áp dụng"

security_and_retention:
  repository: "Kho bằng chứng được tổ chức phê duyệt"
  access_rule: "Least privilege, phân loại theo evidence"
  retention_reference: "Policy ID do Data/Security/Legal xác nhận"
  raw_logs_contain_secrets: "Phải kiểm tra và giới hạn quyền"
  legal_hold: "Theo quyết định được ủy quyền nếu áp dụng"
  deletion_or_archive: "Theo retention và quy trình chuyên môn"

closure:
  required_gates:
    - "Core user recovery và data safety có evidence"
    - "Mitigations/rủi ro tồn có owner và guardrails"
    - "Evidence manifest, links, quyền truy cập đủ"
    - "Thông báo và handoff theo policy"
    - "Follow-up tickets có DRI, DoD, review/escalation"
  decision: "PENDING_AUTHORIZED_APPROVAL"
  decided_by: "IC hoặc vai trò được ủy quyền"
  decided_at: "Timestamp khi được phê duyệt thật"
  record_version: 1
  amendment_policy: "Version mới, delta, nguồn, approver và thời gian"
  postmortem: "Link review và owner/follow-up"
```

Giá trị `PENDING` và các link mô tả trong mẫu **cố ý chưa được xác nhận**. Không đánh dấu hồ sơ thật là đã phê duyệt khi chỉ tạo YAML. Nếu tổ chức có schema chuẩn, dùng enum/field chính thức và bảo đảm tính nhất quán giữa evidence manifest và tracker.

## 17. Kiểm tra tính đầy đủ của hồ sơ bằng mã giả

Đoạn Python dưới đây **không** sửa file hoặc đóng incident; chỉ minh họa cách phát hiện thiếu metadata, liên kết hoặc ownership. Kiểm tra cấu trúc không thay thế review chuyên môn về tính đúng đắn.

```python
def review_archive(incident, evidence, followups):
    blockers = []
    warnings = []

    if not incident.get("id") or not incident.get("as_of"):
        blockers.append("Missing stable incident ID or as-of snapshot")

    if not incident.get("timeline"):
        blockers.append("Missing incident timeline")

    if not incident.get("user_recovery_evidence"):
        blockers.append("Missing evidence for user recovery")

    if not incident.get("data_safety_verified"):
        blockers.append("Data safety not verified")

    evidence_ids = set()
    for item in evidence:
        evidence_id = item.get("id")
        if not evidence_id or evidence_id in evidence_ids:
            blockers.append(f"Missing/duplicate evidence ID: {evidence_id}")
            continue
        evidence_ids.add(evidence_id)
        for field in ("source_system", "time_range", "classification",
                      "storage_reference", "owner"):
            if not item.get(field):
                warnings.append(f"{evidence_id}: missing {field}")

    for followup in followups:
        ticket = followup.get("ticket_id", "<unknown>")
        if not followup.get("accountable_owner"):
            blockers.append(f"{ticket}: no DRI")
        if not followup.get("owner_acknowledged"):
            blockers.append(f"{ticket}: DRI has not acknowledged handoff")
        if not followup.get("acceptance_criteria"):
            blockers.append(f"{ticket}: no acceptance criteria")
        for linked_id in followup.get("evidence_ids", []):
            if linked_id not in evidence_ids:
                blockers.append(f"{ticket}: broken evidence link {linked_id}")

    return {
        "ready_for_human_closure_review": len(blockers) == 0,
        "blockers": blockers,
        "warnings": warnings,
    }
```

**Các giới hạn cần hiểu:**

- Một link có chuỗi không rỗng vẫn có thể là URL hỏng, hết quyền hoặc trỏ tới dashboard sai khoảng thời gian.
- Checksum trùng không chứng minh nội dung thật, và bản export có thể chứa dữ liệu sai trước khi tạo hash.
- Trường `data_safety_verified=true` có thể do con người điền nhầm; cần bằng chứng và domain review.
- Một DRI có tên nhưng chưa có quyền truy cập hồ sơ hoặc không nhận việc thực chất vẫn là handoff thiếu.
- Code chỉ kiểm tra cấu trúc; **quyết định đóng phải được người có thẩm quyền xác nhận theo policy**.

## 18. Checklist lưu trữ và liên kết trước closure

### 18.1. Nhận diện và timeline

- [ ] Incident ID, service, environment, SEV, người chốt và thời điểm `as_of` đã ghi.
- [ ] Onset, detection, declare, change applied/effective, recovery và closure có định nghĩa rõ.
- [ ] Timestamp chuẩn timezone; event-time khác ingestion-time đã được làm rõ khi ảnh hưởng đến kết luận.
- [ ] Mốc ước tính có khoảng sai số hoặc confidence; không ngụy tạo độ chính xác.
- [ ] Facts, hypotheses và decisions được tách, có nguồn và thẩm quyền.
- [ ] Các sự kiện/triệu chứng mới xuất hiện trong ứng cứu không bị mất khỏi timeline.

### 18.2. Bằng chứng và chất lượng dữ liệu

- [ ] User journey SLI và tác động theo region/tenant/client được lưu với query, mẫu số và cửa sổ.
- [ ] Original logical operations được phân biệt với HTTP retry attempts.
- [ ] Completed/failed/pending/rejected và các snapshot đối soát có `as_of`.
- [ ] Logs/traces/audit có evidence IDs, scope, source và sampling/telemetry gaps.
- [ ] Hệ quả sau mitigation được ghi: downstream, queue oldest age, DLQ, dữ liệu và các nhóm ít traffic.
- [ ] Link dashboard có absolute time range; nếu nguồn sắp hết retention đã đánh giá snapshot được phép.
- [ ] Dữ liệu raw và derived được phân biệt, phép biến đổi/redaction có provenance.
- [ ] Không kết luận “không mất dữ liệu” chỉ từ việc chưa thấy error trong log.

### 18.3. Bảo mật, lưu giữ và toàn vẹn

- [ ] Bằng chứng nhạy cảm ở kho đúng quyền; incident record chỉ chứa metadata/links cần thiết.
- [ ] Không nhúng secret/token/PII/payment ID vào chat, filename hoặc tài liệu chung.
- [ ] Retention được gắn policy/owner; không tự đặt thời hạn hoặc giữ vô thời hạn.
- [ ] Nếu có yêu cầu legal hold, người có thẩm quyền đã quyết định và đường quản lý được ghi.
- [ ] Bằng chứng quan trọng có version/integrity metadata khi phù hợp; không hiểu hash là bằng chứng xác thực nguồn.
- [ ] Quyền truy cập người nhận sau handoff đã được kiểm tra, có kế hoạch nếu tài khoản nghỉ/chuyển đội.

### 18.4. Liên kết với công việc khắc phục

- [ ] Mỗi active mitigation còn lý do, giá trị hiện tại, owner, điều kiện gỡ và guardrail.
- [ ] Mỗi residual risk có scenario, tác động, monitor, owner, mức chấp nhận/hạn theo policy.
- [ ] Mỗi finding có FIX/ACT tương ứng hoặc lý do không tạo item, tránh action vô chủ.
- [ ] Fix tickets liên kết ngược incident và evidence, có DRI đã nhận việc, DoD và mốc review.
- [ ] Không đánh dấu Done chỉ vì code merged/deploy accepted mà chưa kiểm chứng outcome.
- [ ] Postmortem có đường tới timeline/evidence và action tracker; runbook/drill findings có owner.
- [ ] Vendor/support cases còn mở có internal DRI và thông tin tiếp nhận.

### 18.5. Bàn giao, quyết định và vòng đời

- [ ] Hồ sơ có version, người chuẩn bị/duyệt, lý do closure và các gate đạt/chưa đạt.
- [ ] Ca trực tiếp theo biết cách phát hiện và phản ứng khi sự cố tái phát.
- [ ] Những link bắt buộc mở được cho đúng người nhận, không chỉ cho tài khoản người tạo.
- [ ] Thông báo và status page cùng dùng dữ kiện đã được xác nhận.
- [ ] Có cơ chế amendment khi bằng chứng muộn thay đổi timeline, tác động hoặc rủi ro.
- [ ] Không có tác động dữ liệu/bảo mật đang diễn ra bị chuyển lén sang ticket thường.
- [ ] IC hoặc người được ủy quyền đã phê duyệt closure theo policy; hồ sơ archive không tự thay quyết định đó.

## 19. Khi link hỏng hoặc bằng chứng không thể giữ mãi

### 19.1. Link dashboard báo “Access denied”

**Không** tự đổi kho sang chế độ public. Kiểm tra ACL với owner, cung cấp quyền theo nguyên tắc least privilege cho reviewer phù hợp hoặc lưu **bản tổng hợp được duyệt** tại nơi người nhận có quyền. Trong incident record ghi link mới, thay đổi quyền và người xác minh; nếu bằng chứng chứa payment/PII, dùng luồng chuyên biệt.

### 19.2. Metrics đã hết retention

Nếu snapshot không được lưu và metrics đã bị xóa theo policy, **không tự tạo lại số liệu từ trí nhớ**. Có thể dùng nguồn độc lập còn tồn (ledger, alert log, support tickets), ghi rõ giới hạn dữ liệu và mức độ chắc chắn. Với lần sau, bổ sung bước lưu approved aggregate/time range khi incident vẫn đang diễn ra và trước thời điểm retention nguồn hết.

### 19.3. Ticket chuyển dự án hoặc repository bị đổi

Link đến issue có thể thay đổi khi migrate; ID ổn định và mapping/redirect được sở hữu bởi team quản trị công cụ. Khi liên kết hỏng, cập nhật reference **có audit và lý do**, giữ thông tin ticket gốc để truy vết. Không tạo ticket mới rồi bỏ ticket cũ mà không nối quan hệ.

### 19.4. Một ảnh chụp màn hình thiếu ngữ cảnh

Ảnh “CPU giảm về 20%” không cho biết host, region, thời điểm, workload hoặc user outcome. Nếu không tái dựng được query, ghi ảnh là **evidence có giới hạn** và không dùng nó đơn lẻ để chứng minh recovery. Bổ sung mốc từ alert/audit/SLI khi có thể.

### 19.5. Đã chia sẻ bản log chứa token

Không chỉ xóa vài dòng trong incident record rồi coi đã xử lý. Cần kích hoạt quy trình bảo vệ thông tin tương ứng: đánh giá phạm vi chia sẻ, hạn chế quyền, thu hồi/rotate secret khi phù hợp, xử lý bản sao và audit theo owner Security. Không công khai chi tiết token hay đường dẫn lộ trong postmortem rộng.

## 20. Postmortem không đổ lỗi dùng hồ sơ như thế nào?

Postmortem là quá trình **diễn giải và học tập từ bằng chứng**, không phải một bản sao incident chat. Có ba câu hỏi quan trọng:

1. **Điều gì đã xảy ra?** Timeline/impact có nguồn, mốc và giới hạn được chốt.
2. **Vì sao hệ thống cho phép điều đó xảy ra và kéo dài?** Điều kiện kiến trúc, cảnh báo, capacity, retry, quy trình, phụ thuộc và quyết định dưới thông tin chưa đầy đủ.
3. **Ta sẽ thay đổi điều gì và xác minh ra sao?** Actions có DRI, deadline, DoD, bằng chứng và phương pháp kiểm thử.

### Phân biệt kết luận và giả thuyết

Ví dụ:

- **Fact:** Alert checkout completion kích hoạt 09:06; rollback có hiệu lực 09:18.
- **Observation:** Nhiều traces cho thấy Inventory timeout và Checkout retry.
- **Hypothesis:** Retry amplification góp phần gây nghẽn DB.
- **Validation needed:** Failure injection và so sánh retry policy trên cohort an toàn.
- **Action:** FIX-RETRY-01, nghiệm thu bằng SLI người dùng và dữ liệu.

Điều này tốt hơn câu “Developer X triển khai sai làm checkout sập” vì nó giúp đội sửa **điều kiện kỹ thuật và bảo vệ vận hành**, không quy kết cá nhân từ thông tin không đầy đủ.

### Phần học tập không kết thúc tại việc xuất bản

Một postmortem có thể được phê duyệt nhưng FIX hoặc RUNBOOK chưa được nghiệm thu. Theo dõi các action qua tracker, liên kết ngược về finding và evidence. Khi một lần diễn tập phát hiện runbook failover không có bước fencing, tạo action mới với owner và kiểm chứng, không chỉ ghi “cần chú ý hơn”.

## 21. Cập nhật có kiểm soát khi xuất hiện bằng chứng muộn

Một số dữ liệu có thể tới **sau closure**: payment webhook, phản hồi khách hàng, report job hết TTL, audit mới hoặc kết quả đối soát làm thay đổi số operation thất bại.

### Quy trình amendment

```mermaid
flowchart TD
    A["Bằng chứng mới xuất hiện"] --> B["Owner kiểm tra nguồn, thời gian, quyền và integrity"]
    B --> C{"Có hại đang diễn ra/tái phát?"}
    C -->|Có| D["Kích hoạt lại ứng cứu hoặc escalation theo policy"]
    C -->|Không| E["Xác định phần kết luận/scope cần thay đổi"]
    D --> F["Cập nhật incident state qua thẩm quyền"]
    E --> F
    F --> G["Tạo record version mới: delta, evidence ID, reason"]
    G --> H["Review bởi Technical/Data/Comms tùy ảnh hưởng"]
    H --> I{"Cần sửa thông báo hay ticket?"}
    I -->|Có| J["Cập nhật kênh liên quan, giữ link phiên bản cũ"]
    I -->|Không| K["Ghi lý do không cần cập nhật"]
    J --> L["Archive amendment và notify owners"]
    K --> L
```

**Không sửa âm thầm bản gốc** để làm như đội đã biết mọi dữ kiện từ đầu. Một `v2` hoặc amendment nên ghi:

- Ai phát hiện bằng chứng mới, lúc nào và từ nguồn nào?
- Điều gì thay đổi trong impact count, timeline, severity, customer notification hoặc residual risk?
- Phiên bản trước đã kết luận gì và vì sao hợp lý với dữ kiện lúc ấy?
- Ai phê duyệt bản sửa, kênh nào phải cập nhật, owner nào phải hành động?
- Có cần reopen incident hoặc tạo incident liên kết để xử lý hại đang diễn ra không?

Việc có một amendment không đồng nghĩa hồ sơ cũ “không đáng tin”; ngược lại, **lịch sử minh bạch làm cho quyết định và độ chắc chắn của từng thời điểm có thể kiểm chứng**.

## 22. Bài tập tình huống

**Tình huống A — Chỉ lưu link “Last 15m”.** Sau outage ba tuần, người viết postmortem mở dashboard đã gắn và chỉ thấy dữ liệu hôm nay. Không còn ảnh/snapshot, query đã đổi.

*Gợi ý:* Hồ sơ thiếu provenance và retention planning. Tìm nguồn audit/metric còn lưu đúng policy; không tự dựng số từ trí nhớ. Bổ sung cơ chế lưu time range tuyệt đối, query revision và approved export trong các sự cố sau.

**Tình huống B — Merge PR được đánh dấu “khắc phục hoàn tất”.** Fix retry đã được merge nhưng production vẫn chạy phiên bản rollback, feature flag còn OFF. Ticket `FIX-12` ghi Done.

*Gợi ý:* Bằng chứng chỉ hỗ trợ code ready/pre-prod validated, không phải production verified. Cập nhật DoD, liên kết deployment/canary evidence, giữ MIT và owner cho tới khi đủ điều kiện gỡ.

**Tình huống C — Log chứa secret.** On-call copy nguyên request headers vào postmortem chia sẻ toàn công ty để minh họa timeout.

*Gợi ý:* Đánh giá theo quy trình Security, hạn chế phân phối, xử lý secret khi phù hợp và tạo bản redacted có provenance. Không dựa vào việc xóa một tin nhắn để kết luận mọi bản sao đã an toàn.

**Tình huống D — Queue trống nhưng report thiếu.** Sau khi resume worker, queue depth về 0; Accepted ledger có 60.000 jobs, completed chỉ 57.500, DLQ tăng.

*Gợi ý:* Không ghi “all jobs completed”. Gắn evidence accepted–completed–DLQ, retention/TTL, tìm 2.500 job chênh lệch và giao owner đối soát. Tác động đang gây hại có thể là blocker closure.

**Tình huống E — Hai nguồn mâu thuẫn thời gian.** Audit rollback 09:13 UTC; chat có câu “đã rollback” lúc 09:11; route metric cho thấy traffic đổi 09:18.

*Gợi ý:* Ghi riêng decision/intent, controller applied và effective traffic; kiểm tra timezone và semantics. Không chọn một mốc duy nhất cho tất cả câu hỏi.

**Tình huống F — Payment pending được đối soát sau closure.** Bản closure có 100 pending; hai ngày sau vendor xác nhận 97 completed và 3 failed.

*Gợi ý:* Giữ snapshot closure, tạo amendment với `as_of` và nguồn vendor/ledger; cập nhật impact, Support/Customer nếu cần. Không âm thầm đổi bảng cũ để mất dấu việc người dùng đã chờ.

**Tình huống G — Reviewer không mở được evidence.** Ticket kiểm chứng fix trỏ tới kho restricted của người đã nghỉ; reviewer nhận 403.

*Gợi ý:* Kiểm tra access policy và chủ sở hữu kho, cấp quyền theo nhu cầu hoặc tạo approved summary; cập nhật link, owner và audit. Không đưa raw logs lên public để giải quyết 403.

**Tình huống H — Hash khớp nên tuyên bố log chắc chắn thật.** Một tệp log export có checksum SHA-256 hợp lệ với manifest; người viết kết luận nội dung không thể bị giả.

*Gợi ý:* Hash chỉ kiểm tra sự khác nhau của bytes từ lúc ghi giá trị hash, không tự chứng minh nguồn hoặc tính trung thực trước đó. Cần provenance, nguồn đáng tin, quyền truy cập, audit và chain-of-custody khi policy yêu cầu.

**Tình huống I — Residual risk không có owner.** Region B đang làm writer sau failover; region A chưa được đồng bộ. Incident record có link “DR follow-up” nhưng ticket chỉ gán cho team chung, không có mốc review.

*Gợi ý:* DRI cụ thể hoặc vai trò on-call đã acknowledge, điều kiện writer/fencing, DR readiness, escalation và hạn rõ. Không đảo route để “đóng ticket” nếu data safety chưa xác minh.

**Tình huống J — Rủi ro bảo mật bị chép sang kênh rộng.** Một postmortem public mô tả chi tiết endpoint lỗi xác thực và danh sách user IDs để chứng minh phạm vi.

*Gợi ý:* Tách bản kỹ thuật restricted khỏi phần tóm tắt an toàn, tổng hợp tác động và xem quy trình Security/Privacy/Legal về tiết lộ. Bằng chứng đầy đủ vẫn có thể tồn tại trong kho phân quyền mà không phát tán chi tiết ra ngoài.

**Tình huống K — Một finding có hai ticket trùng nhau.** Postmortem tạo ACT-11 sửa retry, tuần sau Checkout tạo FIX-22 có cùng scope/DoD nhưng không liên kết.

*Gợi ý:* Xác định nguồn tracker chuẩn, hợp nhất hoặc liên kết quan hệ, tránh hai DRI chờ nhau; giữ ID lịch sử và reference incident để audit. Một finding cần được theo dõi đến outcome kiểm chứng, không phải chỉ đến số lượng ticket.

**Tình huống L — Số tác động thay đổi sau khi sửa query.** Bản v1 báo 500 failed requests; bản query mới khử retry và chỉ còn 210 failed logical operations.

*Gợi ý:* Không âm thầm thay 500 thành 210. Hai số đo **đơn vị khác nhau**; thêm amendment về methodology, numerator/denominator, query version và phạm vi, giải thích vì sao so sánh trực tiếp không hợp lệ.

## Ghi nhớ

**Lưu hồ sơ tốt không phải “đẩy mọi thứ vào một folder”.** Đó là xây **một đường truy vết đáng tin** từ *điều đã xảy ra → bằng chứng và giới hạn → quyết định và tác động → khôi phục và rủi ro → người chịu trách nhiệm → kết quả sửa chữa được nghiệm thu*. Bằng chứng phải có nguồn, thời gian, phạm vi, phương pháp, quyền truy cập và vòng đời; những kết luận chưa đủ cơ sở được đánh dấu chưa chắc chắn chứ không bị biến thành fact.

Khi kết thúc Incident Command, hãy kiểm tra những link trọng yếu còn truy cập được cho **đúng người có quyền**, lưu snapshot hợp lệ trước khi nguồn hết retention, bảo vệ dữ liệu nhạy cảm, giữ timeline/closure version và nối từng mitigation, residual risk, fix, runbook, postmortem với **DRI và tiêu chí nghiệm thu**. Đóng ứng cứu không xóa trách nhiệm cải tiến; hồ sơ có thể kiểm chứng giúp tổ chức tiếp tục công việc, truyền thông chính xác và diễn tập an toàn — để bài học từ mỗi sự cố thực sự trở thành năng lực vận hành bền vững.
