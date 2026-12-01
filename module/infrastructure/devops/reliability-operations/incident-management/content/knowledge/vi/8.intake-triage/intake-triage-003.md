# Đánh giá nhanh ảnh hưởng tới người dùng và nghiệp vụ

Khi một cảnh báo xuất hiện hoặc khách hàng báo rằng “dịch vụ không dùng được”, đội trực cần trả lời rất nhanh hai câu hỏi: **người dùng đang không làm được việc gì, và điều đó gây hậu quả gì cho hoạt động kinh doanh?** Một API có thể trả HTTP 200 nhưng đơn hàng không được tạo; một dashboard có thể xanh vì hệ thống đã từ chối phần lớn traffic; một lỗi chỉ ảnh hưởng 2% request toàn cầu nhưng lại chặn gần như toàn bộ khách hàng của một tenant quan trọng. Nếu chỉ nhìn số pod, CPU hoặc tỷ lệ lỗi trung bình, đội có thể phân cấp sai, chọn sai người ứng cứu và đưa ra thông báo không chính xác.

**Đánh giá nhanh ảnh hưởng tới người dùng và nghiệp vụ** là kỹ năng biến tín hiệu ban đầu thành một bức tranh tác động đủ tin cậy để **triage, xác định phạm vi, chọn mức ưu tiên, huy động đúng vai trò và cập nhật thông tin**. Đánh giá nhanh không có nghĩa phải biết chính xác mọi con số ngay lập tức. Nó đòi hỏi phân biệt điều đã xác minh, điều đang ước tính, điều chưa biết và hành động cần làm trong khi tiếp tục thu thập bằng chứng.

Bài học thuộc chương **Tiếp nhận và đánh giá** của module `DEVOPS_INCIDENT_MANAGEMENT`. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp mức ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Nội dung này tập trung vào **đánh giá impact trong giai đoạn intake/triage**, không thay thế điều tra nguyên nhân sâu hay quyết định closure.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển phản ánh/cảnh báo kỹ thuật thành mô tả **hành trình người dùng và kết quả nghiệp vụ bị ảnh hưởng**.
2. Ước lượng phạm vi theo chức năng, nhóm người dùng, tenant, region, client, thời lượng và tần suất mà không đánh đồng request với người dùng.
3. Phân biệt lỗi kỹ thuật, suy giảm trải nghiệm, giao dịch thất bại, giao dịch chưa rõ trạng thái và vi phạm tính đúng đắn dữ liệu.
4. Dùng số liệu có mẫu số, cửa sổ thời gian, phân đoạn và độ tin cậy để tránh trung bình che khuất nhóm bị ảnh hưởng.
5. Nhận diện tác động dây chuyền qua dependency, backlog, capacity, security, privacy và nghĩa vụ kinh doanh.
6. Ghi nhận impact snapshot có nguồn, timestamp, confidence, unknowns và lần cập nhật tiếp theo.
7. Cung cấp thông tin cần thiết để IC/incident manager đánh giá SEV theo policy, huy động owner và truyền thông chính xác.

## 1. Bắt đầu từ việc người dùng cần hoàn thành

Một sự cố dịch vụ không được định nghĩa đầy đủ bằng tên microservice hoặc mã lỗi. Người dùng không quan tâm trực tiếp pod nào restart; họ cần đăng nhập, tìm kiếm, thanh toán, đặt hàng, nhận báo cáo hoặc truy cập dữ liệu đúng lúc.

Hãy bắt đầu bằng **user journey**:

| Hành trình | Kết quả người dùng mong đợi | Dấu hiệu impact có ý nghĩa |
|---|---|---|
| Đăng nhập | Xác thực thành công và nhận phiên hợp lệ | Không đăng nhập được, vòng lặp xác thực, session bị thu hồi |
| Tìm kiếm | Nhận kết quả phù hợp trong thời gian chấp nhận được | Không có kết quả, kết quả cũ, độ trễ quá cao |
| Checkout/đặt hàng | Đơn được tạo đúng một lần và có trạng thái rõ | Timeout, đơn trùng, không biết đơn đã tạo hay chưa |
| Thanh toán | Giao dịch được xử lý chính xác và đối soát được | Decline sai, capture trùng, pending/unknown kéo dài |
| Báo cáo | Dữ liệu đúng và có sẵn đúng hạn | Báo cáo chậm, thiếu hàng, dữ liệu stale hoặc sai |
| Upload/tải tệp | Tệp được lưu/đọc toàn vẹn | Upload lỗi, tệp hỏng, quyền truy cập sai |
| API tích hợp | Đối tác nhận response đúng contract | Timeout, schema sai, retry storm, callback thất lạc |
| Quản trị/quyền truy cập | Người đúng quyền thực hiện được thao tác | Bị khóa nhầm hoặc người không có quyền truy cập được |

**Một request thành công không đồng nghĩa một hành trình thành công.** Ví dụ, API trả 200 nhưng payload chứa trạng thái pending vô thời hạn; giao diện hiển thị “thành công” trong khi ledger chưa ghi nhận; hoặc backend trả kết quả từ cache cũ. Đánh giá phải đi theo kết quả nghiệp vụ mà người dùng thực sự nhận được.

### 1.1. Viết impact statement trong một câu

Một mô tả tốt thường có cấu trúc:

> Từ **[mốc/khoảng thời gian]**, **[nhóm người dùng/phạm vi]** gặp **[triệu chứng trên hành trình]**, làm **[kết quả nghiệp vụ bị ảnh hưởng]**, hiện **[trạng thái/biện pháp đã biết]**; **[điểm chưa rõ]** đang được xác minh.

Ví dụ:

> Từ khoảng 09:02 UTC, một phần yêu cầu checkout tại region A bị timeout; người dùng có thể không biết đơn đã được tạo hay chưa và một số payment operations đang ở trạng thái pending. Đội đã rollback phiên bản mới; số giao dịch cuối cùng và ảnh hưởng tới session dài vẫn đang được đối soát.

Đây là mô tả **có phạm vi và độ chắc chắn**, không vội kết luận root cause hay tuyên bố “không mất dữ liệu”.

## 2. Tách ảnh hưởng người dùng và ảnh hưởng nghiệp vụ

Hai lớp này liên quan nhưng không đồng nhất.

### 2.1. Ảnh hưởng người dùng (user impact)

Tập trung vào:

- Người dùng có thể bắt đầu hoặc hoàn thành hành trình không?
- Có phải thử lại, chờ lâu, liên hệ hỗ trợ hoặc thực hiện thao tác thủ công không?
- Kết quả có đúng, đầy đủ, nhất quán và dễ hiểu không?
- Tác động ảnh hưởng tất cả hay một phân khúc cụ thể?
- Người dùng có nguy cơ mất dữ liệu, thao tác lặp hoặc bị lộ thông tin không?
- Có nhóm người dùng cần hỗ trợ đặc biệt do thời hạn, accessibility hoặc bối cảnh sử dụng không?

### 2.2. Ảnh hưởng nghiệp vụ (business impact)

Tập trung vào:

- Giao dịch, đơn hàng, thanh toán, hóa đơn hoặc quyền lợi có bị thất bại, trùng, thiếu hay chậm không?
- Doanh thu, khả năng xử lý đơn, SLA, hợp đồng hoặc nghĩa vụ báo cáo có bị tác động không?
- Nhân viên vận hành phải xử lý thủ công bao nhiêu trường hợp, backlog tăng ra sao?
- Đối tác/vendor có nhận dữ liệu sai hoặc không nhận được callback không?
- Tính đúng đắn, khả năng đối soát, audit và báo cáo quản trị có bị ảnh hưởng không?
- Rủi ro pháp lý, bảo mật, quyền riêng tư hoặc an toàn có được kích hoạt không?

### 2.3. Ma trận user impact × business impact

| | Business impact thấp/chưa thấy | Business impact đáng kể |
|---|---|---|
| **User impact thấp/chưa thấy** | Theo dõi metric, kiểm tra near miss và rủi ro tiềm ẩn | Có thể là lỗi hậu trường: dữ liệu đối soát, SLA batch, chi phí hoặc nghĩa vụ vận hành |
| **User impact đáng kể** | Trải nghiệm xấu, chậm hoặc khó sử dụng nhưng chưa thấy tổn thất nghiệp vụ trực tiếp | Tác động kép: giao dịch, doanh thu, quyền lợi, dữ liệu hoặc nghĩa vụ khách hàng |

Không suy rằng ô “user impact thấp” luôn là sự cố nhẹ. Một lỗi phân quyền có thể chưa được người dùng báo cáo nhưng rủi ro rất cao; một batch hóa đơn lỗi có thể chưa xuất hiện trên giao diện nhưng gây hậu quả nghiệp vụ đáng kể.

## 3. Sáu chiều đánh giá nhanh

Để triage nhất quán, hãy xem ít nhất sáu chiều:

1. **Breadth — độ rộng:** bao nhiêu user, tenant, region, client, chức năng hoặc operation?
2. **Depth — mức độ:** người dùng bị chậm, bị chặn, nhận kết quả sai, mất dữ liệu hay chịu rủi ro bảo mật?
3. **Duration — thời lượng:** bắt đầu khi nào, kéo dài bao lâu, đang tiếp diễn hay đã hết?
4. **Frequency — tần suất:** tất cả thao tác, một phần, ngắt quãng, chỉ peak hoặc chỉ một lần?
5. **Criticality — tính trọng yếu:** hành trình cốt lõi hay tính năng phụ; có deadline, tiền, dữ liệu hoặc an toàn?
6. **Recoverability — khả năng khôi phục:** có workaround an toàn, có thể retry, cần đối soát hay cần can thiệp chuyên môn?

Một impact assessment nhanh có thể ghi:

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| Breadth | Ai và bao nhiêu bị ảnh hưởng? | 3/20 tenant trong region A; chưa rõ client không tới edge |
| Depth | Không làm được gì? | Checkout timeout, trạng thái payment unknown |
| Duration | Từ lúc nào tới hiện tại? | Onset ước tính 09:02–09:04 UTC, vẫn tiếp diễn |
| Frequency | Mức độ lặp? | 18% logical operations trong cửa sổ 5 phút |
| Criticality | Kết quả nào có giá trị/nhạy cảm? | Tạo đơn và capture payment |
| Recoverability | Có workaround nào? | Rollback giúp request mới; session cũ còn cần drain |

**Không cộng sáu chiều thành một điểm số giả chính xác** nếu tổ chức chưa có mô hình scoring được phê duyệt. Chúng là các góc nhìn để ra quyết định có căn cứ và nêu rõ điều chưa biết.

## 4. Xác định phạm vi: người dùng, tenant, region và hành trình

### 4.1. Không nhầm request với người dùng

Một người dùng có thể gửi nhiều request; một request có thể là retry của thao tác trước; một operation có thể đi qua nhiều service. Vì vậy:

- **Requests/attempts:** số lần gọi hệ thống.
- **Logical operations:** thao tác nghiệp vụ gốc sau khi loại trừ retry/duplicate theo định nghĩa đáng tin.
- **Sessions:** phiên hoạt động, không nhất thiết là người dùng duy nhất.
- **Accounts/users:** người dùng/tài khoản duy nhất theo nguồn identity đáng tin.
- **Tenants/customers:** đơn vị khách hàng hoặc tổ chức sử dụng dịch vụ.
- **Transactions/orders:** thực thể nghiệp vụ, cần quy tắc nhận diện và đối soát riêng.

Ví dụ 3.000 HTTP attempts có thể đến từ 1.000 logical checkout operations do mỗi thao tác thử lại ba lần. Không được báo “3.000 người dùng bị ảnh hưởng”. Nếu không có định danh người dùng duy nhất đáng tin, hãy báo **operation/request counts**, ghi rõ không thể suy ra số user.

### 4.2. Phân đoạn theo chiều có ý nghĩa

- **Service/component:** API, database, worker, auth, search, payment.
- **Region/zone:** vùng địa lý, availability zone hoặc cluster.
- **Tenant/cohort:** nhóm khách hàng, gói dịch vụ, loại hợp đồng.
- **Client/platform:** web, mobile, app version, browser, SDK.
- **Journey/operation:** đăng nhập, tìm kiếm, checkout, báo cáo, upload.
- **Dependency:** nhà cung cấp thanh toán, DNS, identity provider, queue, network.
- **Time:** phút, giờ, peak/off-peak, batch window.

Không cần phân đoạn mọi chiều ngay từ đầu. Chọn những chiều có thể thay đổi quyết định ưu tiên hoặc biện pháp giảm thiểu. Một bảng theo tenant có thể quan trọng hơn trung bình toàn vùng nếu một khách hàng bị chặn hoàn toàn.

### 4.3. Xác định nhóm bị ảnh hưởng và nhóm chưa đo

Một impact statement tốt ghi cả:

- **Known affected:** phạm vi đã có bằng chứng.
- **Known unaffected:** phạm vi đã được kiểm tra và chưa thấy impact trong cửa sổ cụ thể.
- **Unknown/unobserved:** nhóm chưa được telemetry bao phủ, không có quyền truy cập dữ liệu hoặc nguồn chưa đến.

Không diễn đạt “chỉ tenant A bị ảnh hưởng” khi thực tế chỉ mới kiểm tra tenant A. Hãy viết “đã xác nhận tenant A; các tenant khác đang được kiểm tra”.

## 5. Đo tác động bằng mẫu số đúng

### 5.1. Tỷ lệ lỗi cần mẫu số có ý nghĩa

Giả sử trong 5 phút:

- 1.000 logical checkout operations được khởi tạo.
- 180 thất bại cuối cùng.
- 70 đang pending/unknown.
- 750 hoàn tất đúng.

Tỷ lệ failed definitive là \(180/1.000 = 18\%\) nếu mẫu số là toàn bộ operations được khởi tạo; pending vẫn cần được trình bày riêng. Không được loại 70 pending để tạo tỷ lệ \(180/930\) mà không giải thích định nghĩa. Cũng không gộp retry attempts vào mẫu số nếu mục tiêu là đo thao tác nghiệp vụ.

### 5.2. Luôn hiển thị numerator, denominator và cửa sổ

Một chỉ số có ích:

> 180/1.000 logical checkout operations thất bại cuối cùng trong cửa sổ 09:10–09:15 UTC, region A, production; 70/1.000 đang pending/unknown tại snapshot 09:15.

Một chỉ số kém:

> Checkout lỗi 18%.

Câu thứ hai không cho biết đơn vị, phạm vi, thời gian, nguồn hoặc pending có được tính không.

### 5.3. So sánh với baseline

Tỷ lệ lỗi 2% có thể là bất thường lớn nếu baseline 0,02%; một lỗi 10% ở endpoint nội bộ ít dùng có thể ít tác động hơn. So sánh:

- Cùng ngày/giờ hoặc cùng pattern tải nếu có tính mùa vụ.
- Cùng region, tenant class, client version và operation.
- Cùng định nghĩa metric và sampling.
- Baseline gần đây và ngưỡng SLO/business objective đã được phê duyệt.

Không lấy baseline thấp để bỏ qua một tác động nhỏ nhưng có hậu quả dữ liệu hoặc bảo mật.

### 5.4. Ví dụ phép tính có giới hạn

Nếu 24 trong 300 logical operations thất bại trong một cửa sổ:

\[
\text{Failure rate} = \frac{24}{300}\times100\% = 8\%.
\]

Nếu 12 operations khác đang pending, báo cáo thêm **pending = 12**, không giả định chúng sẽ thành công hoặc thất bại. Nếu 300 là mẫu lấy từ traffic được admission sau load shedding, không đại diện toàn bộ nhu cầu; phải nêu giới hạn và xem số bị reject ở edge.

## 6. Phân biệt trạng thái operation: completed, failed, pending và rejected

Trong các hành trình có side effect như payment, order, booking, provisioning, không được gom mọi timeout thành “thất bại”.

| Trạng thái | Ý nghĩa | Câu hỏi cần xác minh |
|---|---|---|
| **Completed** | Kết quả nghiệp vụ đã được ghi nhận đúng | Có bằng chứng ledger/record cuối không? |
| **Failed definitive** | Hệ thống xác nhận thao tác không được thực hiện | Có chắc side effect chưa commit ở downstream? |
| **Pending/unknown** | Chưa biết kết quả cuối hoặc còn xử lý bất đồng bộ | Callback, reconciliation, queue và timeout policy ra sao? |
| **Rejected** | Yêu cầu bị từ chối trước hoặc trong admission/control | Người dùng có thấy thông báo rõ và có cách xử lý không? |
| **Duplicate** | Cùng logical operation có nhiều side effect ngoài mong muốn | Idempotency và deduplication có hiệu lực không? |
| **Compensated/refunded** | Hậu quả đã được xử lý bằng hành động bù | Bằng chứng và thời điểm bù đã được ghi chưa? |

**Timeout không chứng minh giao dịch thất bại.** Server có thể đã commit nhưng response bị mất; retry thiếu idempotency có thể tạo giao dịch trùng. Trong lúc triage, hướng dẫn an toàn thường là **không yêu cầu người dùng retry mù quáng** với giao dịch chưa rõ trạng thái; cần tra cứu theo quy trình domain.

### 6.1. Ví dụ payment

Một request thanh toán timeout sau 8 giây. Có ba khả năng:

1. Payment provider chưa nhận giao dịch.
2. Provider nhận nhưng chưa xử lý xong.
3. Provider đã capture nhưng response không quay về ứng dụng.

Ba trạng thái có hành động khác nhau. Đánh giá impact phải ghi **unknown/pending** cho tới khi ledger/provider xác minh, thay vì cộng toàn bộ vào failed hoặc completed.

### 6.2. Ví dụ asynchronous job

Queue depth giảm về 0 chưa chắc công việc hoàn tất:

- Job có thể được ACK quá sớm.
- Message có thể hết TTL.
- Job lỗi bị chuyển vào DLQ.
- Worker có thể bỏ qua một số partition.
- Accepted và completed có thể đo từ hai hệ khác nhau.

Hãy so sánh accepted, enqueued, started, completed, failed, DLQ, oldest age và retention theo cùng scope.

## 7. Tính trọng yếu của hành trình và hậu quả nghiệp vụ

Không phải mọi chức năng có cùng mức độ quan trọng. Hãy xem:

### 7.1. Tính cốt lõi và khả năng thay thế

- **Critical path:** đăng nhập, thanh toán, tạo đơn, xác nhận quyền, truy cập dữ liệu cốt lõi.
- **Important supporting path:** tìm kiếm, báo cáo, thông báo, đồng bộ.
- **Optional/degraded path:** gợi ý, cá nhân hóa, tính năng phụ có fallback an toàn.

Một chức năng phụ có thể trở nên trọng yếu nếu nó là đường duy nhất để hoàn tất nghĩa vụ hoặc có nhóm khách hàng phụ thuộc đặc biệt. Không gán mức cố định chỉ theo tên tính năng.

### 7.2. Tác động theo thời hạn

Một báo cáo chậm 20 phút có thể ít ảnh hưởng nếu không có deadline; nhưng báo cáo regulatory hoặc batch thanh toán tới hạn có thể gây hậu quả lớn. Hãy hỏi:

- Có deadline/cutoff nào đang đến gần?
- Tác động có thể được xử lý sau hay mất cơ hội vĩnh viễn?
- Có thể phục hồi dữ liệu hoặc chạy lại an toàn không?
- Có nghĩa vụ hợp đồng/SLA hoặc quyền lợi khách hàng nào liên quan?
- Có backlog tích lũy làm ảnh hưởng kéo dài sau khi API đã khỏe không?

### 7.3. Tác động tài chính và vận hành

Không cần đưa ra ước tính doanh thu thiếu căn cứ trong phút đầu. Có thể bắt đầu bằng:

- Số logical orders/transactions có trạng thái bị ảnh hưởng.
- Tỷ lệ hoàn tất đúng và thời gian chậm.
- Số case Support tăng thêm.
- Backlog và tuổi backlog.
- Nhóm khách hàng/đối tác bị ảnh hưởng.
- Nguồn lực xử lý thủ công cần thiết.

Nếu cần quy đổi sang tiền, chỉ dùng dữ liệu Finance/Business được phép và ghi phương pháp, khoảng ước tính cùng độ tin cậy. **Không nhân số lỗi HTTP với giá trị đơn hàng trung bình rồi gọi đó là doanh thu mất.**

## 8. Đánh giá phạm vi và mức độ qua nhiều nguồn tín hiệu

Không có một nguồn duy nhất phản ánh đầy đủ impact. Triage nên kết hợp:

| Nguồn | Điều có thể cho biết | Giới hạn |
|---|---|---|
| **Business SLI/ledger** | Logical operations hoàn tất, giao dịch, đơn hàng, dữ liệu | Có thể đến muộn; cần quyền và định nghĩa domain |
| **Edge/API metrics** | Request, status, latency, region, route | Không thấy client không tới edge; retry làm phình số |
| **Distributed traces** | Đường đi qua dependency, timeout và saturation | Sampling; một trace không đại diện toàn bộ |
| **Logs/events** | Lỗi, correlation IDs, trạng thái xử lý | Drop, retention, sampling, dữ liệu nhạy cảm |
| **Synthetic monitoring** | Hành trình kiểm tra chủ động | Không đại diện mọi tenant/device/region |
| **RUM/client telemetry** | Trải nghiệm browser/mobile, lỗi giao diện | Consent, sampling, offline và phiên bản cũ |
| **Customer Support** | Phản ánh thực tế, cohort và hậu quả | Thiên lệch theo người có liên hệ; trùng case |
| **Partner/vendor status** | Dependency, callback, quota và sự cố ngoài | Có thể cập nhật trễ hoặc scope không khớp |
| **Queue/worker telemetry** | Backlog, oldest age, DLQ, throughput | Depth thấp không chứng minh job đã hoàn tất |
| **Change/audit history** | Deployment, flag, routing, access changes | Tương quan thời gian không chứng minh nguyên nhân |

### 8.1. Tam giác hóa (triangulation)

Ví dụ, alert báo Checkout 5xx tăng, Support báo khách hàng không thấy đơn, ledger cho thấy operations pending tăng. Ba nguồn độc lập cùng củng cố giả thuyết **hành trình checkout bị ảnh hưởng**. Nhưng nếu chỉ có CPU cao và pod restart, chưa đủ kết luận người dùng không thể đặt hàng.

Hãy ghi:

- Nguồn nào hỗ trợ kết luận?
- Nguồn nào mâu thuẫn?
- Nguồn nào chưa quan sát được?
- Có thể dùng một nguồn độc lập để xác minh không?

### 8.2. Độ tin cậy của đánh giá

Có thể dùng nhãn nội bộ đơn giản:

- **High confidence:** có business evidence trực tiếp, scope và time range rõ, nguồn độc lập phù hợp.
- **Medium confidence:** có metric/trace và phản ánh hỗ trợ, nhưng mẫu số hoặc cohort chưa đầy đủ.
- **Low confidence:** chủ yếu từ một alert, vài báo cáo rời rạc hoặc nguồn bị sampling.
- **Unknown:** chưa đủ bằng chứng để kết luận.

Đây là nhãn mô tả, không phải xác suất thống kê. Đừng gán 95% confidence nếu không có phương pháp định lượng.

## 9. Blast radius: đánh giá cả chiều rộng và chiều sâu

**Blast radius** là phạm vi hệ thống/người dùng chịu ảnh hưởng do một lỗi hoặc sự kiện. Một sự cố có thể có:

- **Rộng nhưng nông:** nhiều người gặp chậm nhẹ, vẫn hoàn thành.
- **Hẹp nhưng sâu:** một tenant bị chặn hoàn toàn hoặc một giao dịch quan trọng bị sai.
- **Rộng và sâu:** hành trình cốt lõi ngừng trên nhiều vùng.
- **Ẩn nhưng nguy hiểm:** dữ liệu/quyền truy cập sai mà người dùng chưa báo.

### 9.1. Ma trận breadth × depth

| | Depth thấp: chậm/suy giảm nhẹ | Depth cao: bị chặn/sai/mất dữ liệu |
|---|---|---|
| **Breadth hẹp** | Một cohort nhỏ có latency cao | Một tenant bị mất quyền truy cập hoặc giao dịch sai |
| **Breadth rộng** | Nhiều người gặp chậm, workaround có thể có | Hành trình cốt lõi gián đoạn diện rộng, data/security risk |

Không để tác động hẹp tự động bị xem nhẹ. Với B2B, một tenant nhỏ có thể là khách hàng có hợp đồng/critical workflow; với dữ liệu, một record sai cũng có thể ảnh hưởng quyền lợi hoặc quyết định.

### 9.2. Xác định blast radius theo dependency

Vẽ đường đi:

```mermaid
flowchart LR
    U["Người dùng / client"] --> E["Edge / API gateway"]
    E --> C["Checkout service"]
    C --> I["Inventory"]
    C --> P["Payment provider"]
    C --> D["Order database"]
    C --> Q["Event queue"]
    Q --> R["Reporting worker"]
    C --> N["Notification"]
```

Nếu Inventory chậm, Checkout có thể timeout; nếu queue bị backlog, báo cáo và thông báo chậm; nếu Payment provider đã commit nhưng callback bị mất, UI có thể hiển thị pending. **Impact cần theo từng hành trình và side effect**, không chỉ service phát alert đầu tiên.

### 9.3. Dependency không đồng nghĩa mọi downstream cùng bị ảnh hưởng

Xác minh từng nhánh:

- Có fallback/cache không?
- Dependency có phải critical path hay optional?
- Request có được fail fast hay treo đến timeout?
- Có circuit breaker, queue buffering hoặc idempotency?
- Có tenant/region sử dụng dependency khác?
- Có backlog hoặc side effect xảy ra sau khi request trả response?

Đừng tuyên bố toàn bộ platform bị ảnh hưởng chỉ vì một dependency đỏ; cũng đừng kết luận chỉ một service bị ảnh hưởng khi các downstream đang mất dữ liệu.

## 10. Đánh giá tác động theo thời gian

### 10.1. Mốc thời gian ban đầu

Ghi riêng:

- **Impact onset:** thời điểm/khoảng bắt đầu có bằng chứng người dùng bị ảnh hưởng.
- **Detection:** lúc alert hoặc người báo phát hiện.
- **Declaration:** lúc incident được tuyên bố/phân cấp.
- **Mitigation applied/effective:** lệnh được chấp nhận và lúc hành vi thực sự đổi.
- **Recovery verified:** lúc user/business outcome đạt tiêu chí.
- **Current as-of:** thời điểm snapshot impact được chốt.

Onset thường là **ước tính**, không phải timestamp chính xác. Metric bucket 5 phút không chứng minh lỗi bắt đầu đúng giây đầu tiên của bucket.

### 10.2. Duration và recurrence

Một tác động ngắt quãng cần ghi các khoảng:

| Khoảng | Trạng thái | Ghi chú |
|---|---|---|
| 09:02–09:18 UTC | Suy giảm nghiêm trọng | Checkout timeout tăng |
| 09:18–09:26 UTC | Đang phục hồi | Traffic chuyển về revision ổn định |
| 09:26–10:05 UTC | Luồng chính phục hồi, dữ liệu pending còn đối soát | Không gọi là fully resolved nếu còn nghĩa vụ |

Không gộp toàn bộ khoảng thành “63 phút outage” nếu định nghĩa nội bộ tách thời gian mất dịch vụ và thời gian xử lý hậu quả. Cũng không tách thành nhiều episode khi cùng tác động chưa thực sự kết thúc.

### 10.3. Current impact và historical impact

Impact assessment nên ghi cả:

- **Hiện tại:** đang bị ảnh hưởng, đã giảm, đang ổn định hay đã phục hồi?
- **Tổng lịch sử:** số operations/users/tenants trong toàn cửa sổ đã xác minh.
- **Hậu quả còn tồn:** pending, backlog, data reconciliation, customer support và nghĩa vụ.
- **Điều kiện chưa quan sát:** peak, batch, client offline, region khác.

Một hệ thống xanh lúc 10:00 không xóa 30 phút gián đoạn trước đó.

## 11. Rủi ro đặc biệt cần nhận diện ngay

Một số loại impact có thể nghiêm trọng ngay cả khi phạm vi request nhỏ:

### 11.1. Data integrity và giao dịch

- Ghi trùng đơn/giao dịch.
- Ghi thiếu hoặc mất event.
- Trạng thái pending không có đường đối soát.
- Đọc dữ liệu stale gây quyết định sai.
- Hai writer hoặc conflict replication.
- Job đã ACK nhưng chưa hoàn tất.

**Hành động triage:** gọi Data/DB/Payment owner, bảo toàn evidence, kiểm tra idempotency/ledger/replication và tránh hướng dẫn retry mù quáng.

### 11.2. Security và privacy

- Người dùng không có quyền có thể xem dữ liệu.
- Token/session bị lộ hoặc bị sử dụng sai.
- Access control bị vô hiệu.
- Audit/monitor bị tắt hoặc không đáng tin.
- Dữ liệu nhạy cảm xuất hiện ở log hoặc kênh thông báo.

**Hành động triage:** kích hoạt quy trình Security/Privacy theo policy, giới hạn phân phối bằng chứng, không chờ xác định đầy đủ số lượng user mới escalate.

### 11.3. Safety, availability và DR

- Không còn vùng dự phòng an toàn.
- Failover có nguy cơ split-brain.
- Backup/restore không đáp ứng mục tiêu phục hồi.
- Hệ thống điều khiển hoặc thiết bị vật lý có thể tạo tác động an toàn.

**Hành động triage:** đưa đúng chuyên gia vào điều phối, bảo vệ trạng thái dữ liệu và kiểm tra điều kiện failover/rollback trước thao tác tiếp.

### 11.4. Financial, contractual và regulatory impact

- Thanh toán/hoàn tiền sai.
- SLA hoặc cutoff bị vi phạm.
- Báo cáo/hoá đơn/quyền lợi không đúng.
- Đối tác không nhận callback hoặc nhận dữ liệu không hợp lệ.
- Nghĩa vụ thông báo theo hợp đồng hoặc quy định chuyên ngành.

Không tự tính tiền thiệt hại hay thời hạn pháp lý khi chưa có nguồn và thẩm quyền. Ghi trigger, phạm vi cần xác minh và owner chuyên môn.

## 12. Đánh giá mức độ ưu tiên và cung cấp đầu vào cho SEV

Impact assessment **cung cấp bằng chứng để phân cấp**, nhưng không tự tạo một SEV phổ quát. Mỗi tổ chức định nghĩa thang SEV, quyền quyết định, trigger bắt buộc và ngưỡng riêng.

### 12.1. Những câu hỏi hỗ trợ phân cấp

1. Hành trình nào bị ảnh hưởng và có phải critical path?
2. Có bao nhiêu người dùng/tenant/region đã xác nhận, và phần nào chưa đo?
3. Mức depth: chậm, bị chặn, kết quả sai, mất dữ liệu hay rủi ro bảo mật?
4. Tác động kéo dài, tái diễn hay đang lan rộng?
5. Có workaround an toàn và có thể thực hiện cho mọi nhóm không?
6. Có nghĩa vụ tài chính, hợp đồng, SLA hoặc pháp lý không?
7. Có near miss hoặc rủi ro hậu quả cao dù impact hiện tại nhỏ không?
8. Có cần Incident Command và phối hợp nhiều team ngay không?

### 12.2. Ma trận gợi ý ưu tiên (không thay SEV policy)

| Tín hiệu | Mức chú ý triage | Hành động thường cần |
|---|---|---|
| Critical journey không hoàn thành trên diện rộng | Rất cao | Gọi IC/on-call, đo impact và huy động owner |
| Một tenant bị chặn hoàn toàn hoặc có hợp đồng trọng yếu | Cao, tùy policy | Phân đoạn tenant, account/business owner, xác minh workaround |
| Giao dịch/data integrity không rõ hoặc có duplicate | Rất cao | Payment/Data owner và containment an toàn |
| Nghi ngờ unauthorized access/PII | Rất cao theo security policy | Kích hoạt Security/Privacy process ngay |
| Nhiều request chậm nhưng business outcome bình thường | Cần đánh giá | Kiểm tra latency/SLO và trải nghiệm thực tế |
| Feature phụ bị tắt có fallback được chấp thuận | Tùy phạm vi | Ghi degraded state và owner theo dõi |
| Alert nội bộ, chưa thấy user/business impact | Theo dõi/xác minh | Kiểm tra near miss, trend và blast radius |
| Tác động nhỏ nhưng lặp lại, tăng dần | Nâng chú ý theo pattern | Correlate incidents, trend review và owner |

### 12.3. Khi chưa đủ dữ liệu, dùng provisional assessment

Một cách ghi hữu ích:

> **Provisional impact:** High concern / scope unknown. Checkout completion giảm rõ ở region A trong 5 phút gần nhất; Support có 4 báo cáo về đơn không rõ trạng thái; ledger chưa xác nhận số payment pending. Không có bằng chứng hiện tại về region B. Payment Owner đang đối soát. Đề nghị IC đánh giá SEV theo policy và cập nhật sau 10 phút hoặc khi có kết quả ledger, tùy điều kiện nào đến trước.

Con số “10 phút” ở đây là lịch cập nhật ví dụ của một đội, không phải SLA chung. Điều quan trọng là **đặt next update có người phụ trách**, không để impact snapshot cũ tồn tại vô thời hạn.

## 13. Quy trình đánh giá nhanh trong intake/triage

```mermaid
flowchart TD
    A["Nhận alert / customer report / operator signal"] --> B["Xác định service, journey và thời điểm"]
    B --> C["Kiểm tra user outcome và business consequence"]
    C --> D["Phân đoạn region, tenant, client, operation"]
    D --> E["Đo numerator, denominator, pending và baseline"]
    E --> F["Đối chiếu business SLI, edge, support, data và dependency"]
    F --> G["Đánh dấu confirmed / estimated / unknown"]
    G --> H{"Có rủi ro dữ liệu, security, safety hoặc hại đang diễn ra?"}
    H -->|Có| I["Escalate domain owner / IC ngay"]
    H -->|Chưa rõ| J["Giữ guardrail và xác minh khẩn cấp"]
    H -->|Không| K["Tiếp tục đánh giá breadth, depth, duration"]
    I --> L["Tạo impact statement + provisional scope"]
    J --> L
    K --> L
    L --> M["Cung cấp SEV inputs cho IC theo policy"]
    M --> N["Chốt owner, mitigation focus và next update"]
    N --> O["Cập nhật impact snapshot khi evidence mới đến"]
```

### Bước 1 — Xác định service và hành trình

Đừng bắt đầu bằng “CPU 95%”. Hỏi **người dùng đang làm gì và kết quả nào không đạt**. Ghi service/component và journey; xác định production hay môi trường khác, thời điểm đầu tiên có tín hiệu.

### Bước 2 — Xác minh user outcome

Kiểm tra business SLI hoặc một synthetic journey đại diện; đối chiếu phản ánh Support và các lỗi ở edge/client. Nếu chỉ có tín hiệu kỹ thuật, ghi rõ chưa xác nhận user impact.

### Bước 3 — Phân đoạn scope

Xem region, tenant/cohort, client version, operation và dependency. Không cần truy vấn tất cả chiều; ưu tiên chiều có thể thay đổi SEV, owner hoặc mitigation.

### Bước 4 — Đo có mẫu số

Ghi numerator, denominator, time range, unit, sampling, baseline và pending/unknown. Nếu không biết số user duy nhất, đừng suy ra từ request.

### Bước 5 — Tìm tác động nghiệp vụ và rủi ro đặc biệt

Kiểm tra giao dịch, dữ liệu, backlog, deadline, security, privacy, contract và DR. Một rủi ro hậu quả cao có thể cần escalation ngay cả khi user count thấp.

### Bước 6 — Đánh dấu độ tin cậy và điều chưa biết

Tách fact, estimate, hypothesis và unknown. Không chờ đủ mọi thứ mới gọi IC nếu có dấu hiệu impact nghiêm trọng.

### Bước 7 — Ghi impact statement và next update

Ghi scope hiện tại, nguồn, người xác minh, biện pháp đang hoạt động và mốc cập nhật tiếp theo. Cập nhật khi có bằng chứng mới, không âm thầm ghi đè snapshot cũ.

## 14. Tổ chức phối hợp Incident Command

Đánh giá impact là đầu vào quan trọng cho Incident Commander (IC). Người thu thập impact không tự động có quyền declare/close hoặc thay đổi SEV nếu policy không giao quyền đó.

| Vai trò | Phần đóng góp trong impact assessment |
|---|---|
| **Incident Commander** | Chốt mức ưu tiên/SEV theo policy, huy động người, quyết định cadence cập nhật |
| **Technical Lead** | Giải thích component, dependency, change và giới hạn kỹ thuật |
| **Impact/Business Lead** | Xác định journey, cohort, business outcome và nghĩa vụ |
| **Data/Payment Owner** | Xác minh ledger, pending, duplicate, correctness |
| **SRE/Observability** | Cung cấp metric/query, baseline, alert và telemetry gaps |
| **Customer Support/Comms** | Thu phản ánh, nhóm người dùng, case trùng và hướng dẫn an toàn |
| **Security/Privacy/Legal** | Kích hoạt quy trình chuyên môn khi trigger xuất hiện |
| **Scribe** | Ghi timestamp, impact snapshot, nguồn, confidence, quyết định và next update |

### 14.1. Tách quan sát và diễn giải

Ví dụ:

- **FACT:** 180/1.000 logical checkout operations failed definitive trong cửa sổ 5 phút ở region A.
- **FACT:** 70/1.000 pending/unknown tại snapshot.
- **OBSERVATION:** Support nhận phản ánh đơn không xuất hiện trên trang lịch sử.
- **HYPOTHESIS:** Timeout giữa Checkout và Payment có thể làm response bị mất sau commit.
- **UNKNOWN:** Chưa đối soát đủ provider callbacks.
- **ACTION:** Payment Owner kiểm tra ledger/provider; không hướng dẫn retry mù.

Đừng ghi “Payment provider làm mất giao dịch” nếu chưa có bằng chứng. Triage không phải buổi tìm thủ phạm.

### 14.2. Cadence cập nhật

Chọn chu kỳ cập nhật theo mức nghiêm trọng, tốc độ thay đổi và nhu cầu stakeholder. Mỗi lần update nên có:

- Timestamp/as-of và người cập nhật.
- Điều gì thay đổi từ snapshot trước.
- User/business impact hiện tại và lịch sử.
- Điều đã xác minh, estimate và unknown.
- Mitigation đang hoạt động, tác dụng phụ.
- Quyết định/owner và thời điểm cập nhật tiếp.

Không cập nhật mỗi phút nếu không có thông tin mới; nhưng cũng không để stakeholder ra quyết định bằng dữ liệu đã lỗi thời.

## 15. Truyền thông ban đầu dựa trên impact

Thông báo đầu tiên không cần biết root cause. Nó cần **đúng hành trình, phạm vi đã biết, trạng thái và hành động người dùng**.

### 15.1. Mẫu nội bộ

> **Impact update — [Incident ID] — as of [timestamp/timezone].** Hành trình [journey] đang suy giảm tại [scope]. Đã xác nhận [facts/numerator/denominator/time range]. Hậu quả nghiệp vụ có thể gồm [business outcomes]; [pending/unknown] chưa được đối soát. Nguồn: [metric/ledger/Support IDs]. Confidence: [high/medium/low]. Owner: [role]. Đang kiểm tra [unknowns]; cập nhật tiếp theo [time/trigger].

### 15.2. Mẫu khách hàng

> “Một phần người dùng hiện gặp khó khăn khi [hành trình]. Chúng tôi đang xác minh phạm vi và xử lý để khôi phục. Nếu kết quả thanh toán/đặt hàng của bạn chưa rõ, vui lòng kiểm tra trạng thái qua [kênh chính thức] trước khi thử lại. Chúng tôi sẽ cập nhật khi có thông tin đã xác minh.”

Chỉ thêm số lượng khách hàng hoặc vùng cụ thể khi có dữ liệu và được phép công bố. Không đưa nội bộ như topology, tên host, stack trace hay dữ liệu cá nhân ra kênh công khai.

### 15.3. Tránh ba kiểu thông báo sai

| Câu không an toàn | Vấn đề | Cách diễn đạt tốt hơn |
|---|---|---|
| “Tất cả người dùng đều bị lỗi.” | Chưa có scope | “Một phần yêu cầu tại region A đang bị ảnh hưởng; phạm vi tiếp tục được xác minh.” |
| “Không có dữ liệu nào bị mất.” | Ledger/reconciliation chưa xong | “Chúng tôi đang đối soát các thao tác có trạng thái chưa rõ.” |
| “Hãy thử thanh toán lại.” | Có thể đã commit, gây duplicate | “Vui lòng kiểm tra trạng thái qua kênh chính thức trước khi gửi lại.” |

## 16. Tình huống thực hành: checkout timeout

**Bối cảnh giả định:** Sau khi triển khai Checkout v2, Inventory phản hồi chậm. Retry tăng, DB connection pool bão hòa. Alert API timeout kích hoạt; Support nhận phản ánh đơn hàng không rõ trạng thái.

### 16.1. Snapshot impact ban đầu

| Dimension | Assessment |
|---|---|
| Service/journey | Checkout / tạo đơn và thanh toán |
| Onset | Ước tính 09:02–09:04 UTC |
| Scope đã xác nhận | Production, region A, một phần logical operations |
| User symptom | Timeout; trang lịch sử đơn có thể chưa cập nhật |
| Business outcome | Một số order/payment operations pending/unknown |
| Metrics | 180/1.000 failed definitive; 70/1.000 pending tại cửa sổ ví dụ |
| Regions khác | Chưa có bằng chứng impact, tiếp tục kiểm tra |
| Data safety | Chưa kết luận; Payment Owner đang đối soát |
| Mitigation | Rollback được đề xuất; chưa ghi là effective trước khi route đổi |
| Confidence | Medium cho scope; unknown cho kết quả payment cuối |

### 16.2. Các bước triage

1. IC được gọi theo policy vì critical journey và payment unknown.
2. Technical Lead kiểm tra deploy, Inventory latency, retry và DB saturation.
3. SRE đối chiếu edge, business completion và traffic theo region/tenant.
4. Payment Owner kiểm tra ledger/provider, xác định pending/duplicate.
5. Support được hướng dẫn không khuyên retry mù quáng.
6. Scribe ghi impact statement, evidence IDs và next update.

### 16.3. Những gì không nên kết luận vội

- Không nói 1.000 users bị ảnh hưởng nếu mẫu số là operations.
- Không gọi 70 pending là failed definitive.
- Không tuyên bố region B không bị ảnh hưởng nếu chưa có nguồn đo.
- Không kết luận release là root cause chỉ vì lỗi xuất hiện sau deploy.
- Không ghi recovery khi controller mới nhận lệnh rollback nhưng traffic chưa đổi.

## 17. Tình huống: tỷ lệ lỗi toàn cầu nhỏ nhưng một tenant bị chặn

Một dịch vụ B2B có 100 tenant. Tổng request toàn hệ thống chỉ 1% lỗi; tenant A có 70% thao tác bị từ chối do cấu hình quota sai. Tenant A có workflow cuối tháng cần hoàn tất trong ngày.

Đánh giá cần nêu:

- **Breadth toàn hệ thống:** 1% request lỗi không thể đại diện phân bố.
- **Tenant impact:** 70% operations của tenant A bị ảnh hưởng.
- **Depth:** workflow gần như bị chặn.
- **Business criticality:** deadline cuối tháng, có thể ảnh hưởng hợp đồng.
- **Workaround:** cần xác minh có an toàn và đủ năng lực không.
- **Unknown:** tenant khác dùng chung policy/quota có bị ảnh hưởng tiềm ẩn?

Không dùng trung bình toàn cầu để hạ nhẹ impact. Phân đoạn theo tenant và hành trình cho IC bức tranh đúng hơn.

## 18. Tình huống: API 200 nhưng dữ liệu sai

Một API trả 200 với payload hợp lệ về schema, nhưng báo cáo hiển thị dữ liệu stale từ ngày hôm trước. Người dùng có thể đưa ra quyết định kinh doanh sai.

Impact assessment:

1. Xác định loại dữ liệu, cohort và thời điểm stale.
2. So sánh freshness/lineage với business requirement.
3. Xác định người dùng đã xem/tải báo cáo nào và có hành động tiếp theo không, trong phạm vi quyền.
4. Kiểm tra nguồn dữ liệu, batch lag, cache và watermark.
5. Đánh giá có cần ngừng phát hành báo cáo hoặc gắn nhãn dữ liệu tạm thời.
6. Escalate Data/Product/Business owner; ghi rõ độ tin cậy và phạm vi chưa biết.

**HTTP success không phải business success.** Correctness và freshness là một phần của impact.

## 19. Tình huống: dependency outage và tác động dây chuyền

Identity provider gặp lỗi. Người dùng mới không đăng nhập được, nhưng session hiện tại vẫn hoạt động. Một dashboard chỉ theo dõi request tổng hợp cho thấy 98% thành công.

Hãy phân đoạn:

- New login vs existing session.
- Web vs mobile/SDK.
- Region/tenant và identity provider route.
- Token refresh, logout, password reset và admin actions.
- Hành trình downstream cần authentication mới.

Mô tả impact có thể là:

> Người dùng có session còn hiệu lực vẫn tiếp tục sử dụng được; thao tác đăng nhập mới và refresh token bị suy giảm tại một số region. Tỷ lệ thành công tổng hợp 98% bị chi phối bởi session hiện có và không phản ánh nhóm login mới.

Đây là lý do cần phân đoạn journey, không chỉ báo tỷ lệ tổng.

## 20. Tình huống: báo cáo chậm nhưng không mất dữ liệu

Report worker giảm concurrency để bảo vệ database. Queue age tăng, nhưng accepted/completed ledger cho thấy tất cả job vẫn được lưu và xử lý sau đó.

Impact có thể:

- User impact: báo cáo cập nhật chậm.
- Business impact: một số nhóm chưa thể ra quyết định đúng hạn; có thể không ảnh hưởng nếu chưa tới deadline.
- Data correctness: chưa thấy mất job trong phạm vi đối soát.
- Residual risk: oldest age/TTL và capacity cần theo dõi.

Không tuyên bố “không có impact” chỉ vì không mất dữ liệu; cũng không gọi “mất dữ liệu” chỉ vì queue depth tăng.

## 21. Mẫu impact snapshot YAML

Mẫu sau là **khung ghi nhận minh họa**, không phải schema production. Mỗi trường cần được ánh xạ sang công cụ và định nghĩa metric thật; các số liệu chỉ ví dụ.

```yaml
incident:
  id: "INC-EXAMPLE-TRIAGE-003"
  service: "checkout-platform"
  module: "DEVOPS_INCIDENT_MANAGEMENT"
  chapter: "Tiếp nhận và đánh giá"
  assessment_type: "INITIAL_USER_AND_BUSINESS_IMPACT"
  assessed_at: "2026-11-20T09:15:00Z"
  timezone: "UTC"
  severity:
    proposed: "Đánh giá theo severity policy của tổ chức"
    decided_by: "Incident Commander hoặc role được ủy quyền"
    decision_status: "PENDING"

impact_statement:
  journey: "Checkout / order creation"
  symptom: "Một phần logical operations timeout"
  business_consequence: "Order/payment state có thể pending"
  current_state: "ONGOING_UNDER_INVESTIGATION"
  confidence: "MEDIUM"
  next_update: "Theo cadence do IC xác nhận"

scope:
  environment: "production"
  regions:
    confirmed_affected:
      - "region-a"
    checked_no_impact:
      - "PENDING_VALIDATION"
    unknown:
      - "Client requests không tới edge"
  tenants:
    confirmed_affected:
      - "Cohort đã xác minh, không lưu tên khách hàng ở đây"
    unknown:
      - "Các tenant còn lại đang phân đoạn"
  clients:
    affected: "PENDING"
  journeys:
    - "checkout"
    - "payment status"

time:
  impact_onset:
    from: "2026-11-20T09:02:00Z"
    to: "2026-11-20T09:04:00Z"
    confidence: "ESTIMATED"
  detected_at: "2026-11-20T09:06:00Z"
  declared_at: "PENDING"
  snapshot_as_of: "2026-11-20T09:15:00Z"

measurements:
  unit: "logical checkout operations"
  window: "2026-11-20T09:10:00Z..09:15:00Z"
  numerator_failed_definitive: 180
  denominator_started: 1000
  pending_unknown: 70
  completed_correctly: 750
  baseline_reference: "Saved query/time range theo hệ thống thực"
  sampling: "Ghi sampling và giới hạn nếu có"
  limitations:
    - "Không tương đương số người dùng duy nhất"
    - "Chưa bao phủ request không đến edge"

business_impact:
  transactions_at_risk: "70 pending/unknown trong snapshot ví dụ"
  data_integrity: "Chưa kết luận; Payment Owner xác minh"
  deadlines_or_sla: "Đánh giá theo customer/business commitments"
  support_signals: "Link case tổng hợp có phân quyền"
  financial_estimate: "Chưa ước tính nếu chưa có nguồn được duyệt"

special_risks:
  security_privacy: "Chưa thấy trigger; tiếp tục đánh giá"
  data_loss_or_duplicate: "PENDING_DOMAIN_VALIDATION"
  safety_or_dr: "Theo service risk assessment"

evidence:
  - id: "EVD-EDGE-01"
    source: "Edge metrics"
    query: "Saved query revision"
    time_range: "Absolute UTC range"
    supports: "Request failures and region scope"
  - id: "EVD-BIZ-01"
    source: "Logical operation ledger"
    time_range: "Absolute UTC range"
    supports: "Completed/failed/pending outcome"
  - id: "EVD-SUPPORT-01"
    source: "Support case aggregate"
    supports: "Customer symptom pattern"

assessment:
  facts:
    - "180/1000 logical operations failed definitive in example window"
    - "70/1000 pending or unknown at snapshot"
  estimates:
    - "Impact onset estimated between 09:02 and 09:04 UTC"
  hypotheses:
    - "Retry amplification may be contributing"
  unknowns:
    - "Final payment state for pending operations"
    - "Long-lived sessions and clients not observed at edge"
  owners:
    technical: "Checkout Technical Lead"
    business: "Product/Business Owner"
    data: "Payment Owner"
    observability: "SRE/Observability Owner"
  next_update:
    at: "Mốc do IC quyết định"
    trigger: "Khi có ledger result hoặc scope change"

audit:
  prepared_by: "Người triage"
  reviewed_by: "IC/role theo policy"
  version: 1
  previous_snapshot: null
```

Giữ snapshot cũ khi impact thay đổi; tạo version mới với trường assessed_at, nguồn và lý do. Không ghi đè một con số lịch sử khi callback đến muộn hoặc cohort được xác định đầy đủ hơn.

## 22. Mã giả tính tỷ lệ và kiểm tra impact snapshot

Đoạn Python dưới đây minh họa phép tính đơn giản. Trong hệ thống thật cần xác định semantics, deduplication, time windows và nguồn dữ liệu; mã không tự truy cập dữ liệu hoặc quyết định SEV.

```python
def summarize_operations(started, completed, failed, pending, rejected=0):
    values = {
        "started": started,
        "completed": completed,
        "failed": failed,
        "pending": pending,
        "rejected": rejected,
    }

    if any(value < 0 for value in values.values()):
        raise ValueError("Counts must be non-negative")

    accounted = completed + failed + pending + rejected
    if accounted > started:
        raise ValueError("Outcomes exceed the original operation count")

    unclassified = started - accounted
    failure_rate = failed / started if started else None

    return {
        "started": started,
        "completed": completed,
        "failed_definitive": failed,
        "pending_unknown": pending,
        "rejected": rejected,
        "unclassified": unclassified,
        "failure_rate": failure_rate,
        "denominator_definition": "logical operations started",
    }


example = summarize_operations(
    started=1000,
    completed=750,
    failed=180,
    pending=70,
)
print(example)
```

**Giới hạn:** nếu một operation có nhiều event final hoặc source không bao phủ toàn bộ operations, tổng số không đáng tin. Nếu rejected xảy ra trước khi ghi nhận started, phải định nghĩa lại mẫu số. Không dùng hàm này trên HTTP attempts để suy ra người dùng.

## 23. Các lỗi thường gặp khi đánh giá impact

| Sai lầm | Vì sao sai | Cách cải thiện |
|---|---|---|
| Chỉ nhìn CPU/pod/HTTP 5xx | Không đo user journey và business outcome | Bắt đầu từ kết quả người dùng |
| Gọi request là user | Một user có nhiều request; retry làm phình số | Dùng logical operation/account theo nguồn |
| Báo phần trăm không có mẫu số | Không biết scope và ý nghĩa | Ghi numerator/denominator/time window |
| Dùng average toàn cầu | Che tenant/region bị ảnh hưởng sâu | Segment theo cohort, region, journey |
| Timeout = failed | Side effect có thể đã commit | Tách failed definitive/pending/unknown |
| Queue depth = 0 nghĩa hoàn tất | Có thể DLQ, TTL, ACK sai hoặc drop | Đối chiếu accepted/completed/DLQ/age |
| API 200 nghĩa nghiệp vụ thành công | Payload có thể stale hoặc sai | Dùng business invariants và ledger |
| Chưa có số chính xác thì không escalate | Trễ phản ứng với rủi ro nghiêm trọng | Provisional impact và next update |
| Tuyên bố nhóm khác không bị ảnh hưởng khi chưa đo | Biến unknown thành unaffected | Tách confirmed/unaffected/unknown |
| Lấy onset bằng timestamp alert | Alert có thể phát hiện muộn | Ước tính onset từ nguồn user outcome |
| Coi deployment trước lỗi là root cause | Tương quan thời gian không chứng minh nhân quả | Ghi hypothesis và evidence |
| Bỏ qua hậu quả tài chính/bảo mật | Request count thấp vẫn có thể rủi ro cao | Có trigger chuyên môn và escalation |
| Không cập nhật snapshot | Người ra quyết định dùng số cũ | Version hóa và ghi as-of |
| Hướng dẫn retry giao dịch chưa rõ | Có thể tạo duplicate | Tra cứu ledger/provider trước |
| Tính tiền thiệt hại bằng số lỗi × giá trung bình | Không phản ánh giao dịch, retry và hoàn tiền | Dùng Finance/Business method có nguồn |
| Chỉ tin synthetic | Không đại diện mọi client/tenant | Kết hợp RUM, business SLI, Support |

## 24. Bài tập tình huống

**Tình huống A — CPU cao, user impact chưa rõ.** Database CPU tăng 95% trong 4 phút; API latency tăng nhẹ, business completion chưa đổi, không có Support report.

*Gợi ý:* Ghi tín hiệu kỹ thuật và kiểm tra journey, trend, headroom, near miss. Chưa tuyên bố người dùng bị gián đoạn nếu chưa có bằng chứng; cũng không bỏ qua rủi ro capacity nếu có thể lan nhanh.

**Tình huống B — HTTP 200 nhưng thanh toán pending.** Payment API trả 200 cho 98% requests, nhưng ledger cho thấy một phần transaction không có trạng thái cuối.

*Gợi ý:* Business outcome và correctness quan trọng hơn status code. Tách completed/pending, gọi Payment Owner và không hướng dẫn retry mù quáng.

**Tình huống C — Một tenant bị ảnh hưởng sâu.** Toàn cầu 1% lỗi, tenant A có 70% operations bị reject và có deadline cuối ngày.

*Gợi ý:* Segment theo tenant, depth, deadline và workaround; không để global average che impact.

**Tình huống D — Retry làm số liệu tăng gấp ba.** 1.000 operations gốc tạo 3.000 HTTP attempts; 100 operations failed definitive.

*Gợi ý:* Báo 100/1.000 logical operations, không báo 100/3.000 hoặc 3.000 users. Ghi retry amplification như một chiều tác động kỹ thuật.

**Tình huống E — Region A đỏ, region B xanh.** Dashboard global 99,8% thành công nhưng region A chiếm một phần lớn khách hàng B2B bị chặn.

*Gợi ý:* Phân đoạn theo region và tenant, đo critical journey và hợp đồng. Global SLI không đủ đại diện.

**Tình huống F — Queue depth giảm về 0.** Worker đã ACK message, nhưng completed ledger thấp hơn accepted và DLQ tăng.

*Gợi ý:* Không kết luận công việc đã hoàn tất. Đối chiếu accepted, started, completed, failed, DLQ, TTL và oldest age.

**Tình huống G — Báo cáo stale.** API report trả 200 nhưng dữ liệu chậm 24 giờ, người dùng cần số liệu để chốt quyết định hôm nay.

*Gợi ý:* Impact là freshness/correctness và deadline, không phải availability. Xác định cohort đã xem dữ liệu và hướng dẫn phù hợp.

**Tình huống H — Identity provider lỗi.** Existing sessions hoạt động, new login thất bại; global request success vẫn 98%.

*Gợi ý:* Tách new login, refresh token và existing session; segment client/region/tenant.

**Tình huống I — Support report nhiều nhưng telemetry xanh.** 20 khách hàng báo không tạo được đơn, edge SLI không thấy lỗi.

*Gợi ý:* Tìm request không tới edge, client-side validation, browser/app version, tenant config và duplicate cases. Support là nguồn tín hiệu cần xác minh, không được bỏ qua vì dashboard xanh.

**Tình huống J — Một giao dịch nhỏ nhưng có rủi ro bảo mật.** Chỉ một tài khoản có dấu hiệu truy cập dữ liệu trái quyền.

*Gợi ý:* Kích hoạt Security/Privacy theo policy; không hạ ưu tiên chỉ vì số lượng nhỏ. Hạn chế chia sẻ raw evidence.

**Tình huống K — Payment provider timeout.** App ghi failed, provider có thể đã capture; chưa nhận callback.

*Gợi ý:* Ghi unknown/pending, tra cứu idempotency/ledger/provider và không retry mù. Đánh giá business exposure theo số operations và thời gian.

**Tình huống L — Feature phụ bị tắt có fallback.** Recommendation bị disable, checkout vẫn hoàn tất đúng, một số người dùng không thấy gợi ý.

*Gợi ý:* Ghi degraded feature và nhóm ảnh hưởng; xác minh fallback được phê duyệt, không tự coi là outage toàn checkout.

**Tình huống M — Near miss failover.** Fencing chặn được hai writer, không có user-facing error nhưng có một thao tác manual không an toàn.

*Gợi ý:* Đánh giá hậu quả tiềm tàng và trigger near miss. Có thể cần incident/review dù không có 5xx.

**Tình huống N — Onset chưa rõ.** Metric 5 phút đầu tiên đã xấu lúc 09:05; alert firing lúc 09:08; không có dữ liệu trước 09:00.

*Gợi ý:* Ghi onset “không muộn hơn 09:05 trong nguồn đo” hoặc khoảng ước tính có giới hạn; không khẳng định đúng 09:05.

**Tình huống O — Tác động ngắt quãng.** Checkout lỗi 5 phút, ổn 10 phút rồi lỗi lại khi batch inventory chạy.

*Gợi ý:* Ghi từng khoảng, mối liên hệ batch và current impact; xác minh có một episode hay nhiều episode theo policy, không chỉ lấy trung bình cả giờ.

## 25. Checklist impact assessment cho intake/triage

**Hành trình và kết quả**

- [ ] Đã xác định service, component, môi trường và user journey.
- [ ] Mô tả được người dùng không làm được gì hoặc nhận kết quả nào không đúng.
- [ ] Phân biệt availability, latency, correctness, freshness, privacy và usability.
- [ ] Phân biệt user impact với business impact; không bỏ qua hậu quả hậu trường.

**Phạm vi**

- [ ] Có scope theo region, tenant/cohort, client và operation khi cần.
- [ ] Phân biệt requests, attempts, logical operations, users, sessions, orders và transactions.
- [ ] Tách confirmed affected, checked no-impact và unknown/unobserved.
- [ ] Xem blast radius qua dependency và downstream side effects.

**Số liệu và độ tin cậy**

- [ ] Có numerator, denominator, unit, time range và timezone.
- [ ] Có baseline/threshold với định nghĩa metric nhất quán.
- [ ] Tách completed, failed definitive, pending/unknown, rejected và duplicate khi phù hợp.
- [ ] Ghi sampling, telemetry gaps, query/source và giới hạn.
- [ ] Tách facts, estimates, hypotheses và unknowns.
- [ ] Impact snapshot có as-of, version, owner và next update.

**Nghiệp vụ và rủi ro**

- [ ] Xem critical path, deadline, SLA/hợp đồng và workaround.
- [ ] Đánh giá data integrity, payment, queue/backlog, replication và DR.
- [ ] Xem security/privacy/safety trigger và gọi domain owner khi cần.
- [ ] Không hướng dẫn retry mù với thao tác có side effect chưa rõ trạng thái.
- [ ] Không tự ước lượng thiệt hại tài chính hoặc nghĩa vụ pháp lý thiếu nguồn.

**Điều phối và truyền thông**

- [ ] Cung cấp impact statement và provisional severity inputs cho IC theo policy.
- [ ] Đã chỉ định người xác minh từng unknown và thời điểm cập nhật tiếp.
- [ ] Các stakeholder nhận thông tin đúng phạm vi, độ chắc chắn và quyền truy cập.
- [ ] Nếu có hại đang diễn ra, escalation/containment được kích hoạt ngay.
- [ ] Khi có dữ kiện mới, tạo snapshot/version mới thay vì âm thầm ghi đè.

## Ghi nhớ

**Đánh giá nhanh ảnh hưởng không phải đếm lỗi kỹ thuật; đó là xác định người dùng đang mất kết quả nào, nghiệp vụ đang chịu hậu quả gì và bằng chứng hiện tại cho phép kết luận đến đâu.** Hãy bắt đầu từ journey, phân đoạn scope, dùng logical operations và mẫu số đúng, tách completed/failed/pending, kiểm tra correctness và các rủi ro dữ liệu/bảo mật, rồi ghi rõ confidence và unknowns.

Trong intake/triage, một impact statement có nguồn và mốc cập nhật tiếp theo giúp Incident Commander chọn mức ưu tiên, huy động đúng owner và truyền thông an toàn. **Không chờ số liệu hoàn hảo mới escalates khi có dấu hiệu hại nghiêm trọng; cũng không biến một alert thành kết luận người dùng bị ảnh hưởng khi chưa có bằng chứng.** Đánh giá được cập nhật theo dữ kiện mới sẽ tạo nền tảng cho điều tra, giảm thiểu, xác nhận khôi phục và postmortem không đổ lỗi.
