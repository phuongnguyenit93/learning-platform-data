# Xác minh đầy đủ tiêu chí đóng sự cố

Một dịch vụ có thể ngừng báo lỗi sau khi rollback, failover hoặc giảm tải, nhưng **điều đó chưa đủ để đóng sự cố**. Một nhóm người dùng có thể vẫn bị ảnh hưởng bởi session cũ; giao dịch timeout có thể đã được thu tiền nhưng chưa cập nhật trạng thái; queue có thể còn hàng nghìn công việc sắp hết hạn; hoặc một feature flag tạm thời vẫn tắt chức năng mà người dùng cần. Đóng sự cố quá sớm khiến các hậu quả này mất người chịu trách nhiệm, làm sai lệch thời điểm phục hồi và khiến đội hỗ trợ thông báo không chính xác.

**Xác minh đầy đủ tiêu chí đóng sự cố** là hoạt động thu thập bằng chứng, đối chiếu từng điều kiện kết thúc theo quy trình của tổ chức, xác định rủi ro còn tồn và giao trách nhiệm trước khi Incident Commander (IC) hoặc vai trò được ủy quyền ra quyết định chuyển sự cố ra khỏi trạng thái ứng cứu chủ động. Đóng sự cố là **một quyết định vận hành có căn cứ**, không phải thao tác thay đổi trạng thái ticket cho gọn hàng đợi.

Trong chương **Đóng sự cố** của module `DEVOPS_INCIDENT_MANAGEMENT`, kỹ năng này nối tiếp phát hiện, phân cấp ảnh hưởng, điều tra và giảm thiểu, tổ chức Incident Command, truyền thông khẩn cấp và xác nhận khôi phục. Một hồ sơ đóng sự cố chất lượng cũng tạo đầu vào đáng tin cậy cho postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Mục tiêu học tập**

Sau bài học, người học có thể:

1. Phân biệt *mitigated*, *core service recovered*, *fully restored*, *resolved* và *closed* theo ý nghĩa vận hành; biết các tên trạng thái cụ thể phụ thuộc quy trình từng tổ chức.
2. Lập ma trận tiêu chí đóng sự cố với bằng chứng cho tác động người dùng, dữ liệu, các tác vụ tồn, phụ thuộc, khả năng quan sát và truyền thông.
3. Chọn cửa sổ xác minh, phân đoạn lưu lượng và cách tính SLI thích hợp, tránh kết luận sai từ dashboard xanh hoặc mẫu quá nhỏ.
4. Quyết định khi nào chưa được đóng, khi nào có thể đóng kèm rủi ro còn lại đã chấp nhận và owner rõ ràng.
5. Điều phối xác nhận với IC, technical lead, owner dữ liệu/nghiệp vụ, Communications và hỗ trợ khách hàng.
6. Hoàn thiện nhật ký, mốc thời gian, quyết định, follow-up và thông báo kết thúc chính xác, có thể truy vết.

## 1. Đóng sự cố khác gì việc dịch vụ trông đã khỏe?

Trong suốt vòng đời ứng cứu, các trạng thái có thể đi qua những mốc sau. **Đây là mô hình khái niệm**, không phải sơ đồ trạng thái bắt buộc của mọi công cụ quản lý sự cố.

| Mốc | Ý nghĩa | Bằng chứng chính | Điều chưa được khẳng định |
|---|---|---|---|
| **Đang ứng cứu (active incident)** | Tác động đáng kể đang diễn ra hoặc chưa được kiểm soát | SLI người dùng lỗi, an toàn dữ liệu chưa rõ, phương án còn được thử | Chưa có khả năng kết thúc |
| **Đã giảm thiểu (mitigated)** | Tác động hiện tại được hạ xuống mức chấp nhận tạm thời bằng workaround | Luồng chính cải thiện, lỗi lan truyền được chặn | Mọi chức năng đã trở lại và backlog đã giải quyết |
| **Khôi phục luồng chính (core recovered)** | Người dùng có thể thực hiện các hành trình quan trọng đúng và đủ an toàn | Thành công đầu cuối, latency, tính đúng đắn, đủ capacity | Chức năng phụ và công việc tồn đã hoàn tất |
| **Khôi phục đầy đủ (fully restored)** | Các chức năng và dữ liệu trong phạm vi dịch vụ được đưa về mức phục vụ đã xác định | Không còn suy giảm vượt cam kết, nợ xử lý đã kiểm soát | Root cause đã được sửa triệt để |
| **Đã giải quyết/đóng (resolved/closed)** | Theo chính sách tổ chức, ứng cứu chủ động kết thúc, bằng chứng và trách nhiệm chuyển giao đã hoàn tất | Checklist closure, IC xác nhận, thông báo và hồ sơ | Không còn bất kỳ công việc cải tiến nào |
| **Sửa lỗi lâu dài được kiểm chứng** | Root cause hoặc điều kiện tái diễn đã được xử lý và kiểm chứng | Fix/test/rollout, monitoring, action item đạt nghiệm thu | Không có sự cố tương tự nào sẽ xảy ra nữa |

**Đóng sự cố không nhất thiết phải đợi hoàn thành mọi action item dài hạn** như tái thiết kế kiến trúc, bổ sung load test hoặc hoàn tất postmortem theo lịch. Tuy nhiên, các việc còn lại phải được phân loại, có owner, hạn và kênh theo dõi. Ngược lại, không được đóng chỉ vì đã tạo ticket cho một nguy cơ **vẫn đang làm dữ liệu sai hoặc làm người dùng không thể hoàn tất luồng quan trọng**.

### Phân biệt bốn loại kết quả sau giảm thiểu

1. **Đã khắc phục triệu chứng:** 5xx giảm hoặc CPU hạ; chưa chứng minh kết quả người dùng.
2. **Đã khôi phục người dùng:** hành trình nghiệp vụ được xác minh đúng; có thể còn phần tính năng phụ suy giảm.
3. **Đã xác minh hậu quả tồn dư:** giao dịch không rõ trạng thái được đối soát, việc chờ được xử lý hoặc chuyển giao an toàn, dữ liệu đạt tiêu chí.
4. **Đã đủ điều kiện đóng theo quy trình:** có thẩm quyền xác nhận, truyền thông, timeline và follow-up đã ghi.

Trong tình huống rủi ro dữ liệu lớn, thứ tự có thể không tuyến tính: dịch vụ có thể phải tạm dừng ghi sau khi tưởng đã phục hồi. Khi bằng chứng mới xuất hiện, **quay lại trạng thái ứng cứu** là hành động đúng, không phải thất bại về mặt quy trình.

## 2. Tiêu chí đóng sự cố phải dựa trên người dùng và mức rủi ro

Không tồn tại một con số như “5 phút không có alert” hoặc “mọi pod Ready” dùng được cho tất cả dịch vụ. Sự cố mất mạng ngắn, dữ liệu tài chính sai, email chậm và replication lag có các cơ chế rủi ro rất khác nhau.

Một bộ tiêu chí đủ mạnh thường cần xem xét **bảy cửa xác minh (closure gates)**:

| Gate | Câu hỏi bắt buộc | Bằng chứng ví dụ |
|---|---|---|
| **G1 — Tác động người dùng** | Các hành trình cốt lõi có hoàn tất đúng trên phạm vi bị ảnh hưởng? | SLI thành công, latency, request bị từ chối/pending, kiểm tra end-to-end |
| **G2 — Ổn định kỹ thuật** | Không còn dấu hiệu lỗi hoặc quá tải sắp tái diễn? | Error/latency theo hop, retry, queue, saturation, health theo region |
| **G3 — Dữ liệu và an toàn** | Không còn nguy cơ ghi sai, mất/trùng giao dịch, phân quyền lỗi chưa được kiểm soát? | Reconciliation, idempotency, replication/writer status, kiểm toán |
| **G4 — Công việc tồn và suy giảm** | Queue, workaround, tính năng tắt và nghĩa vụ bị hoãn đã xử lý hoặc có đường chuyển giao an toàn? | Backlog age, DLQ, SLA, owner, hạn và kế hoạch resume |
| **G5 — Khả năng phát hiện tái phát** | Cảnh báo, dashboard và người trực có thể phát hiện tác động quay lại? | Monitoring hoạt động, alert route, runbook/handoff, cửa sổ watch |
| **G6 — Truyền thông và xác nhận liên quan** | Khách hàng, hỗ trợ, các bên cần biết đã nhận trạng thái đúng? | Thông báo phục hồi, cập nhật status page, các xác nhận cần thiết |
| **G7 — Hồ sơ và chuyển giao** | Timeline, SEV, phạm vi, quyết định, bằng chứng, rủi ro và follow-up đã được ghi? | Incident record, IC approval, ticket owner, postmortem plan |

**G1–G3 thường là những điều kiện cứng về dịch vụ, dữ liệu và an toàn.** Với G4–G7, tổ chức có thể cho phép đóng khi một số công việc dài hạn còn mở nếu đã có sự chấp thuận phù hợp và một đường quản lý hậu quả rõ ràng. Không dùng việc hoàn thiện giấy tờ để hợp thức hóa tình trạng dữ liệu nguy hiểm chưa được giải quyết.

## 3. G1 — Xác minh hành trình người dùng thực sự phục hồi

### 3.1. Đo bằng kết quả nghiệp vụ, không chỉ HTTP

Các chỉ số như CPU, container readiness và HTTP 5xx giúp chẩn đoán, nhưng **không thay thế kết quả người dùng**. Một request trả HTTP 200 vẫn có thể chứa trạng thái “đơn đang chờ” hoặc dữ liệu sai; HTTP 202 thường chỉ nói yêu cầu được nhận để xử lý sau; 429/503 có thể là từ chối có chủ đích trong một chế độ giảm tải.

Với hệ thống thương mại điện tử, cần nhìn ít nhất các hành trình: xem sản phẩm đúng giá, xác minh tồn kho, tạo đơn hợp lệ, nhận kết quả thanh toán và tra cứu trạng thái đơn. Với SaaS phân tích, xuất báo cáo có thể là luồng cốt lõi; với dịch vụ xác thực, kiểm tra quyền và đăng nhập lại là bắt buộc. **Chọn hành trình theo cam kết sản phẩm, không theo cảm nhận rằng tính năng nào “phụ” đối với kỹ sư.**

### 3.2. Mẫu số cần đại diện cho nhu cầu người dùng

Giả sử sau rate limiting, application nhận 700/1.000 request checkout gốc và xử lý thành công 690. Tỷ lệ thành công *trên yêu cầu được nhận* khoảng 98,6%, nhưng *trên nhu cầu gốc* là 69%; 300 người dùng còn bị từ chối. Không thể chỉ dùng metric từ application để tuyên bố checkout đã phục hồi.

Nên phân biệt:

- **Original user attempts:** số hành động người dùng bắt đầu, khi có thể đo đáng tin.
- **Backend attempts:** số lời gọi sau fan-out/retry; có thể nhiều hơn nhu cầu thật.
- **Admitted / rejected:** yêu cầu được nhận và bị rate limit/load shed.
- **Completed correctly / pending / failed:** kết quả nghiệp vụ cuối.
- **Unknown:** trường hợp đã gửi tác dụng phụ nhưng chưa biết kết quả.

Nếu không thể đo trực tiếp mẫu số ở edge hoặc client, ghi rõ phạm vi đo và nguồn sai lệch thay vì coi dữ liệu backend là toàn bộ nhu cầu.

### 3.3. Đọc theo phân đoạn bị ảnh hưởng

Dashboard tổng thể có thể xanh trong khi 1% traffic của một tenant chiến lược hoặc region xa vẫn lỗi. Kiểm tra tối thiểu các lát cắt liên quan sự cố:

- Vùng, cụm, AZ, tuyến mạng và phiên bản deploy đã bị ảnh hưởng.
- Các endpoint/hành trình quan trọng và loại client có retry khác nhau.
- Tenant/nhóm khách hàng, khi chính sách bảo mật và hệ thống đo cho phép.
- Phần traffic đã chuyển khỏi phiên bản lỗi và phần kết nối dài còn tồn.
- Chức năng đang dùng fallback hoặc chế độ suy giảm có chủ đích.

**Không kết luận dựa trên nhóm không còn traffic.** Ví dụ, 5xx của region A giảm về 0 sau failover có thể đơn giản vì mọi request mới đã đi tới B; phải đo nơi nhận mới và tình trạng người dùng đang giữ kết nối cũ.

### 3.4. Cửa sổ xác minh cần đủ đại diện

“Không thấy lỗi” trên 10 request lúc nửa đêm có độ tin cậy khác hẳn 10.000 request qua một chu kỳ cao điểm. Không có một thời lượng cố định áp dụng cho mọi dịch vụ. Technical lead cần xem:

1. Đã có **đủ lượng mẫu và loại request** đại diện cho tác động ban đầu chưa?
2. Đã qua thời gian lan truyền routing/config và cold-start chưa?
3. Lỗi có chu kỳ theo batch, cron, autoscaler, cache TTL, session expiry hoặc peak traffic không?
4. Các tín hiệu có bị trễ, sampling hoặc mất dữ liệu sau sự cố không?
5. Có còn request được thực hiện từ phiên bản/vùng cũ không?

Khi traffic thấp, có thể bổ sung **synthetic checks** và kiểm tra nghiệp vụ có kiểm soát, nhưng không coi synthetic pass là bằng chứng tuyệt đối cho mọi luồng người dùng. Nếu cần chờ một chu kỳ hiếm gặp, tổ chức có thể chuyển trách nhiệm giám sát hậu sự cố sang một owner rõ thay vì giả định đã kiểm thử đầy đủ; điều này phải phù hợp mức rủi ro và quy trình.

## 4. G2 — Xác minh hệ thống ổn định, không chỉ tạm ngừng báo lỗi

Một dịch vụ phục hồi trong vài phút rồi lỗi lại khi backlog được giải phóng chưa đáp ứng mục tiêu ổn định. Sau khi giảm tác động, quan sát **tài nguyên đang thực sự bị nghẽn** cùng các tín hiệu dẫn tới tái diễn.

| Lớp | Chỉ số nên xem | Điều kiện chưa đủ để đóng |
|---|---|---|
| **Ứng dụng** | p95/p99 theo operation, throughput hữu ích, in-flight, error causes | Latency giảm do request timeout/từ chối bị loại khỏi mẫu |
| **Resilience** | Retry amplification, circuit-breaker rejects, rate-limit/shedding, timeout theo hop | Upstream 5xx thấp vì breaker đang chặn mọi request |
| **Database/cache** | Connection pool, lock waits, IOPS, read/write pressure, cache miss | Thêm replica app khiến database gần trần |
| **Queue/worker** | Enqueue/dequeue, backlog age, DLQ, consumer lag, task completion | Queue giảm vì drop hoặc TTL, không phải job đã hoàn tất |
| **Hạ tầng** | Ready **và Serving** replicas, node capacity, quota, storage, network | Controller báo scale thành công nhưng pods Pending hoặc cache lạnh |
| **Phụ thuộc bên ngoài** | Vendor API quota/latency, 429/503, lỗi callback, webhook lag | Vendor còn chập chờn và retry tiếp tục tăng |
| **Đa vùng** | Phân phối tải, region headroom, session, replication, traffic còn sót | Region đích quá tải hoặc nguồn lỗi vẫn giữ nhiều kết nối |

### Tránh nhầm “workaround đang bảo vệ” với “nguyên nhân đã hết”

Nếu circuit breaker đang Open hoặc feature flag vẫn OFF, tài nguyên hạ nguồn có thể trông khỏe vì **không có yêu cầu mới**. Có thể đóng theo chính sách nếu dịch vụ còn suy giảm được chấp nhận, có owner và giới hạn rõ ràng; tuy nhiên không nên ghi “phụ thuộc đã được sửa” khi chưa kiểm chứng.

### Kiểm tra khả năng duy trì trạng thái sau bàn giao

Một đội ca trực có thể đã theo dõi thủ công mỗi vài phút; khi đóng, việc theo dõi này dừng lại. Trước khi kết thúc Incident Command, cần xác nhận alert route, dashboard, quyền on-call và điều kiện tái mở sự cố **đủ để phát hiện lỗi nếu tái diễn**. Không đóng sự cố bằng cách tắt cảnh báo gây phiền mà chưa tạo tín hiệu thay thế phù hợp.

## 5. G3 — Xác minh tính đúng đắn dữ liệu và an toàn

**Đây là nhóm điều kiện không thể bù bằng dashboard latency xanh.** Một tỷ lệ lỗi HTTP thấp không thể hợp thức hóa việc thu tiền trùng, mất đơn hàng, cấp sai quyền hoặc hai database writer cùng ghi.

### 5.1. Phân loại rủi ro dữ liệu sau sự cố

| Rủi ro | Tại sao hay xuất hiện trong ứng cứu? | Cách xác minh phù hợp |
|---|---|---|
| **Tác dụng phụ trùng** | Client timeout rồi retry thao tác tạo đơn/thu tiền | Idempotency records, unique business keys, tra cứu vendor và đối soát |
| **Tác vụ bị thiếu** | Worker ACK sớm, queue hết TTL, pipeline tạm dừng sai | So khớp accepted–completed–failed, DLQ, kiểm tra sự kiện nguồn |
| **Trạng thái chưa rõ** | Thao tác bên ngoài thành công nhưng response/webhook chậm | Status lookup theo transaction ID, đối soát khi webhook đến |
| **Dữ liệu cũ** | Failover sang replica lag, cache snapshot quá hạn | Freshness, replication lag, read-after-write theo cam kết |
| **Ghi không nhất quán** | Failover writer không có fencing hoặc schema không tương thích | Writer ownership, log/quorum, kiểm tra dữ liệu và version |
| **Lỗi quyền truy cập** | Bật fallback/bypass để cứu dịch vụ | Kiểm tra xác thực, phân quyền, audit records và phân tách tenant |
| **Mất khả năng khôi phục** | Pause backup/CDC/cleanup quá lâu | RPO/RTO, backup status, log retention, nguy cơ đầy storage |

### 5.2. Tạm ổn định khác với đã đối soát đầy đủ

Sau một outage Payment Gateway, người dùng có thể lại thanh toán được, nhưng hàng trăm giao dịch trước đó vẫn có trạng thái **unknown**. Không được đơn giản đổi toàn bộ chúng thành “thất bại” hoặc thử thu tiền lại. Cần:

1. Tổng hợp ID giao dịch có trạng thái chưa rõ từ nguồn đáng tin.
2. Đối chiếu với nhà cung cấp, event/webhook và sổ trạng thái nội bộ.
3. Phân loại thành công, thất bại thật, cần điều tra hoặc hành động bù.
4. Bảo đảm thao tác retry hoặc bù trừ có cơ chế idempotency/duyệt theo nghiệp vụ.
5. Ghi số lượng và owner của những ngoại lệ còn mở, cùng hạn giải quyết.

Nếu rủi ro đang **tiếp tục tạo thanh toán trùng hoặc gây sai lệch mới**, chưa thể chỉ chuyển thành backlog hành chính để đóng. Nếu chỉ còn một tập ngoại lệ đã được cách ly an toàn, có thể cần quy trình chấp thuận chuyển giao riêng; quyết định phụ thuộc chính sách và mức rủi ro của tổ chức.

### 5.3. “Không quan sát lỗi” khác “đã chứng minh không có lỗi”

Kết quả “0 duplicate được phát hiện” có giới hạn bởi độ đầy đủ của log, mẫu và độ trễ webhook. Hãy ghi rõ **nguồn đối soát, phạm vi, thời điểm cắt dữ liệu và phần chưa thể xác minh**. Với dữ liệu nhạy cảm, các giao dịch cụ thể nên được xử lý trong công cụ có phân quyền; incident record chỉ lưu tổng hợp, liên kết bảo mật và quyết định cần thiết.

### 5.4. Hệ thống stateful cần xác nhận riêng

Sau failover database, không thể chỉ kiểm tra HTTP 200:

- Còn đúng **một writer** được phép ghi và có bằng chứng fencing/ownership?
- Replica lag, RPO và các ghi đã được ACK trước outage đã được đánh giá?
- Schema/code đang phục vụ tương thích với trạng thái dữ liệu mới?
- Có backlog replication hoặc CDC ảnh hưởng đến DR không?
- Kế hoạch failback có an toàn hay cần giữ vùng mới làm primary?

Không đảo DNS hoặc revert writer khi chưa xác nhận tính nhất quán. **Đóng sự cố không đòi hỏi failback ngay**, nếu vùng đang phục vụ đã an toàn và việc failback được quản lý như thay đổi riêng; nhưng phải ghi rủi ro, owner và điều kiện thực hiện.

## 6. G4 — Xác minh hậu quả tồn dư, công việc bị hoãn và workaround

Một hệ thống có thể phục vụ request mới bình thường trong khi **nợ công việc từ thời gian sự cố** vẫn đang lớn lên. Khi đóng sự cố, phải biết việc đã nhận còn nằm ở đâu, hạn cuối nào sắp tới và ai quản lý phần bị trì hoãn.

### Danh mục cần kiểm kê

- Queue còn message pending, in-flight hoặc nằm trong DLQ; tuổi message lâu nhất và retention/TTL.
- Batch, scheduled jobs hoặc missed runs; có nguy cơ chạy bù đồng loạt khi resume không?
- Email, thông báo, báo cáo, điểm thưởng, hóa đơn và đồng bộ đã được tiếp nhận nhưng chưa hoàn tất.
- Feature flag đang OFF, rate limit đang siết, circuit breaker cưỡng bức hoặc lưu lượng đang được chuyển khỏi vùng cũ.
- Session/connection còn gắn vào revision cũ, cache chưa ấm hoặc dữ liệu replica còn trễ.
- Giao dịch trạng thái chưa rõ, bản ghi cần sửa/bù hoặc phản hồi khách hàng còn pending.
- Thay đổi tạm thời đối với quota, autoscaler, retry, timeout, backup/CDC/replication.

### Tính khả năng xử lý backlog bằng công suất ròng

Với queue có backlog \(B\), tốc độ nhận mới \(\lambda\) và tốc độ hoàn tất an toàn \(\mu\), nếu \(\mu > \lambda\), thời gian xử lý riêng backlog theo mô hình đơn giản:

\[
T_{\mathrm{drain}}\approx\frac{B}{\mu-\lambda}.
\]

Ví dụ giả định: queue còn 90.000 job, producer tiếp tục tạo 150 job/giây và worker xử lý an toàn 300 job/giây. Công suất ròng là 150 job/giây; thời gian tiêu hết số job tồn xấp xỉ 600 giây, **chưa tính retry, job nặng, lỗi, thời gian cao điểm và quota**. Nếu \(\mu\leq\lambda\), backlog không giảm trong điều kiện giả định ấy.

Để xác minh closure, không chỉ hỏi “queue depth đã thấp chưa”, mà còn:

- Oldest message age có thấp hơn hạn lưu giữ và cam kết nghiệp vụ không?
- Job được hoàn tất **đúng tác dụng** hay chỉ bị ACK/drop/đưa vào DLQ?
- Còn event nguồn bền vững và cơ chế replay/idempotency không?
- Tốc độ drain có làm gián đoạn luồng chính đang hồi phục không?
- Có owner, deadline, dashboard và điều kiện escalation cho phần tồn không?

### Có được đóng khi còn backlog?

**Có thể**, theo chính sách tổ chức, nếu phần còn lại được phân loại đúng, không còn gây sự cố đang diễn ra, nằm trong giới hạn an toàn/cam kết, có owner và cơ chế theo dõi đủ mạnh. **Không nên** đóng khi tuổi queue sắp vượt TTL, message bị mất hoặc quyền lợi khách hàng đang tiếp tục bị vi phạm mà chưa có biện pháp bảo vệ.

“Chuyển sang ticket” không tự biến hậu quả thành an toàn. Ticket phải có **kết quả mong đợi, thời hạn, điều kiện cảnh báo và người được giao có khả năng thực hiện**.

## 7. G5 — Xác nhận khả năng phát hiện tái phát và bàn giao theo dõi

Sau khi giảm thiểu, đội ứng trực thường vẫn quan sát bằng kênh chat và dashboard tạm. Trước closure cần xác nhận:

1. **Cảnh báo hợp lệ đã hoạt động:** alert không bị mute vô thời hạn, threshold phù hợp, có đường nhận ngoài giờ.
2. **SLI người dùng còn được đo:** metric không mất khi tắt một pipeline phụ hoặc chuyển lưu lượng.
3. **Phụ thuộc yếu còn được theo dõi:** retry, breaker rejects, DB pool, vendor errors, queue age và data reconciliation.
4. **Có chế độ watch rõ ràng:** các mốc kiểm tra sau đóng, owner và tiêu chí mở lại/escalation nếu rủi ro chưa hết hoàn toàn.
5. **Có đường ứng phó khi tái phát:** phiên bản, feature flag, routing, rollback/failback và runbook đang dùng được.

Một dịch vụ có thể báo hết alert vì **mọi request đã bị từ chối ở gateway** hoặc vì collector metric ngừng chạy. Vì thế, phải xác minh **tín hiệu giám sát còn đáng tin**, không coi sự im lặng của hệ thống cảnh báo là chứng nhận.

### Watch period và reopen policy

Nhiều tổ chức có khoảng theo dõi tăng cường trước hoặc sau closure. **Không tự áp dụng một chuẩn thời gian chung** như “30 phút” cho mọi lỗi; thời lượng phải đủ để thấy chu kỳ lỗi có liên quan. Nếu phát hiện lỗi tái phát, quyết định *reopen incident* hay tạo incident mới và liên kết hồ sơ theo quy trình nội bộ. Điều quan trọng là **điều phối chủ động được kích hoạt trở lại**, không tranh luận nhãn ticket khi người dùng đang bị ảnh hưởng.

## 8. G6 — Truyền thông và xác nhận với các bên liên quan

Khôi phục kỹ thuật và **kết thúc trải nghiệm sự cố của khách hàng** không luôn trùng nhau. Nếu dịch vụ phục hồi nhưng hỗ trợ khách hàng vẫn gửi thông báo “đang lỗi”, hoặc status page báo “Resolved” khi một tính năng vẫn mất, người dùng sẽ không biết trạng thái thật.

### Tối thiểu cần thống nhất

| Bên liên quan | Thông tin cần cung cấp | Lưu ý |
|---|---|---|
| **Người dùng/khách hàng** | Chức năng nào hoạt động trở lại, chức năng nào còn chậm/hạn chế, họ cần làm gì | Không tuyên bố “hoàn toàn bình thường” khi còn suy giảm đáng kể |
| **Customer Support** | Nhóm khách hàng bị ảnh hưởng, cách tra cứu giao dịch chưa rõ, FAQ và kênh escalation | Tránh yêu cầu người dùng retry lệnh thanh toán mù quáng |
| **Engineering/on-call** | Trạng thái hệ thống, workaround, metric watch, owner và điều kiện tái phát | Bàn giao trước khi giải tán Incident Command |
| **Product/Business** | Tác động lên doanh thu, điểm thưởng, báo cáo, SLA và cam kết phải hoàn tất | Phân biệt tác vụ đã tiếp nhận với tác vụ thật sự hoàn tất |
| **Security/Compliance/Data** | Sai lệch dữ liệu, khả năng lộ quyền, nghĩa vụ thông báo và đối soát | Quy trình chuyên biệt có thể yêu cầu duyệt riêng |
| **Leadership/đơn vị phụ thuộc** | Phạm vi, thời điểm phục hồi, rủi ro còn tồn, kế hoạch phòng ngừa | Không thay kết quả chưa kiểm chứng bằng ETA lạc quan |

Không phải mọi sự cố cần chữ ký của từng bộ phận. Chỉ lấy **xác nhận đúng vai trò theo chính sách và mức nghiêm trọng**, nhưng nếu một chuyên gia sở hữu dữ liệu phát hiện chưa an toàn, không thể bỏ qua ý kiến đó chỉ vì dashboard app đã xanh.

### Mẫu thông báo kết thúc ra bên ngoài

> “Chức năng đặt hàng và thanh toán đã được xác minh hoạt động ổn định trở lại trong phạm vi giám sát hiện tại. Một số báo cáo phát sinh trong thời gian gián đoạn có thể cập nhật chậm; chúng tôi đang tiếp tục xử lý và theo dõi các trường hợp tồn. Khách hàng có giao dịch chưa rõ kết quả vui lòng kiểm tra trạng thái qua kênh hỗ trợ chính thức trước khi gửi lại yêu cầu.”

Chỉ dùng những khẳng định mà đội đã xác minh; phần “đang tiếp tục xử lý” phải có owner và kế hoạch thật. Không cam kết thời điểm hoàn tất cụ thể nếu chưa có cơ sở. Khi toàn bộ chức năng đã phục hồi và không còn tác động tồn dư liên quan, có thể dùng thông điệp ngắn hơn.

## 9. G7 — Hồ sơ, timeline, quyết định và công việc tiếp theo

Incident record hoàn chỉnh không phải bài viết kể lại để tìm người sai. Nó là **bằng chứng có thể kiểm tra** cho mức độ sự cố, quá trình giảm thiểu, thời điểm khôi phục và các nghĩa vụ còn lại.

### Các trường nên có trong hồ sơ

| Nội dung | Cần ghi |
|---|---|
| **ID và phạm vi** | Incident ID, dịch vụ, môi trường, region/tenant/endpoint, SEV đã áp dụng |
| **Mốc thời gian** | Bắt đầu tác động, phát hiện, tuyên bố sự cố, giảm thiểu, khôi phục, closure; timestamp có timezone |
| **Tác động thực tế** | Hành trình bị ảnh hưởng, lượng người dùng/request, thời gian, mức suy giảm đã xác minh |
| **Giả thuyết và can thiệp** | Thay đổi nào, lúc nào, người thao tác, lý do, hiệu quả và tác dụng phụ |
| **Bằng chứng khôi phục** | Dashboard/query, SLI trước–sau, trace, kiểm tra chức năng và đối soát dữ liệu |
| **Rủi ro và ngoại lệ** | Workaround còn bật, backlog, giao dịch chưa rõ, điều không thể xác minh |
| **Quyết định** | IC hoặc người được ủy quyền xác nhận điều kiện nào đạt, ngoại lệ nào được chấp thuận |
| **Truyền thông** | Bản cập nhật cuối, status page/hỗ trợ khách hàng, liên kết thông báo |
| **Follow-up** | Action item, owner, ưu tiên, hạn và tiêu chí nghiệm thu |
| **Đánh giá sau sự cố** | Mốc postmortem/review nếu thuộc diện yêu cầu; liên kết hồ sơ |

**Không sửa timeline để khiến MTTR hay số liệu báo cáo trông tốt hơn.** Thời điểm phục hồi người dùng, thời điểm root cause được sửa và thời điểm đóng điều phối có thể khác nhau; giữ dấu thời gian riêng để phản ánh thực tế. Nếu một mốc chỉ được suy ra từ metric, ghi rõ đó là **ước tính từ bằng chứng**, không trình bày thành sự kiện đã quan sát trực tiếp.

### Postmortem có phải hoàn tất trước closure?

Phụ thuộc chính sách. Với nhiều tổ chức, có thể **đóng ứng cứu sau khi ổn định** và lên lịch postmortem sau, thay vì giữ incident “active” chờ bài phân tích hoàn thiện. Điều kiện là hồ sơ đủ để tái dựng quyết định và postmortem có owner, thời hạn, phạm vi, người tham gia thích hợp. Cách viết phải **không đổ lỗi** và hướng vào điều kiện hệ thống, công cụ, tín hiệu và quy trình.

## 10. Điều phối trách nhiệm trong Incident Command

Trong một sự cố lớn, vai trò có thể được tách rõ:

| Vai trò | Trách nhiệm đối với closure | Không nên mặc định |
|---|---|---|
| **Incident Commander** | Tổng hợp bằng chứng, kiểm tra gate, chốt hoặc ủy quyền quyết định đóng theo policy, xác nhận rủi ro tồn dư đã giao | IC tự làm mọi phép đo và đối soát dữ liệu |
| **Technical Lead/On-call** | Chứng minh dịch vụ ổn định, change có hiệu lực, dashboard/trace đủ, có đường xử lý tái phát | “Pod Ready” đồng nghĩa phục hồi |
| **Data/Domain Owner** | Xác minh bất biến dữ liệu, giao dịch, replication, bù trừ và điều kiện an toàn còn lại | Error rate thấp chứng minh không mất dữ liệu |
| **Operations/SRE** | Kiểm tra capacity, cảnh báo, queue, khả năng trực tiếp ứng cứu và bàn giao | Có thể tắt alert mà không thay thế |
| **Communications Lead** | Thông báo phục hồi, tác động còn lại, cập nhật status page và phối hợp hỗ trợ | Có thể công bố “resolved” trước khi IC xác minh |
| **Scribe/Incident Recorder** | Hoàn thiện timeline, nguồn bằng chứng và quyết định, bảo đảm link truy vết | Tự quyết định trạng thái kỹ thuật |
| **Business/Product/Support** | Đánh giá cam kết dịch vụ, quyền lợi khách hàng, công việc tồn và nhu cầu hỗ trợ | Một workaround ảnh hưởng khách hàng không cần owner |

Trong đội nhỏ, một người có thể kiêm nhiều vai trò nhưng vẫn cần **rõ ai cung cấp bằng chứng và ai có quyền chấp thuận closure**. Với rủi ro pháp lý, an ninh, thanh toán hoặc dữ liệu, quy trình chuyên môn có thể yêu cầu thêm đánh giá và phê duyệt.

### Khi có bất đồng về việc đóng

Ví dụ IC thấy SLI trở lại bình thường, nhưng Data Owner chưa có kết quả đối soát giao dịch. Không nên biểu quyết theo số người ủng hộ đóng. Hãy hỏi: **bất biến nào chưa có bằng chứng, nó có thể tiếp tục gây hại không, cần kiểm tra gì, có phương án cách ly an toàn và owner không?**

Nếu rủi ro chưa được chứng minh kiểm soát, giữ hoạt động điều phối phù hợp hoặc escalations theo policy. Nếu chỉ còn việc hậu kiểm được cách ly, có thể chuyển sang luồng xử lý riêng với phê duyệt rõ ràng. Ghi lý do chấp nhận hoặc từ chối closure trong hồ sơ.

## 11. Quy trình xác minh và quyết định đóng sự cố

```mermaid
flowchart TD
    A["Giảm thiểu tác động đã có bằng chứng"] --> B["IC chốt phạm vi và closure gates cần kiểm"]
    B --> C["Technical Lead xác minh user SLI và ổn định"]
    C --> D["Data/Domain Owner xác minh dữ liệu và an toàn"]
    D --> E["Kiểm kê backlog, workaround, phụ thuộc và rủi ro tồn"]
    E --> F["Xác nhận monitoring, handoff, thông báo và hồ sơ"]
    F --> G{"Có gate bắt buộc chưa đạt hoặc hại đang diễn ra?"}
    G -->|Có| H["Giữ ứng cứu, ngăn hại, tiếp tục điều tra"]
    H --> C
    G -->|Không| I{"Rủi ro còn tồn có owner, hạn và cơ chế theo dõi hợp lệ?"}
    I -->|Không| J["Giao owner, lập plan, kiểm tra lại"]
    J --> E
    I -->|Có| K["IC hoặc người có thẩm quyền xác nhận closure"]
    K --> L["Cập nhật trạng thái, thông báo, bàn giao"]
    L --> M["Theo dõi tái phát, postmortem và action items"]
```

### Bước 1 — Khóa phạm vi cần xác minh

IC xác định sự cố ban đầu ảnh hưởng những dịch vụ, customer journeys, vùng, tenant và loại dữ liệu nào. Một sự cố đa vùng cần bằng chứng trên **cả vùng lỗi và vùng nhận chuyển tải**; một lỗi thanh toán cần tính cả giao dịch được gửi trước lúc rollback nhưng callback tới sau.

Không mở rộng closure thành việc kiểm tra tất cả hệ thống trong công ty, nhưng cũng không giới hạn vào dashboard của một service nếu blast radius đã vượt ra ngoài service đó.

### Bước 2 — Chọn chuẩn và cửa sổ xác minh

Sử dụng SLO/SLA, invariant dữ liệu và ngưỡng capacity **đã được tổ chức chấp nhận**. Chọn cửa sổ dựa trên chu kỳ tải, session, cache, queue, data replication và thời gian phát hiện của monitoring; ghi lý do nếu chưa đủ mẫu, đặc biệt với đêm/giờ thấp điểm.

Mục tiêu là có **bằng chứng đủ đại diện**, không nhất thiết đợi mọi metric bằng 0 hoặc “100% yêu cầu thành công”. Một phần lỗi nền có thể tồn tại trong dịch vụ khỏe; cần phân biệt mức nền với triệu chứng sự cố.

### Bước 3 — Thu bằng chứng theo từng gate

Phân công owner kiểm tra G1–G7, đặt liên kết tới dashboard/query, kiểm thử chức năng, đối soát và nhật ký. Mỗi gate có thể ghi:

- **PASS:** đủ bằng chứng theo tiêu chí.
- **FAIL:** không đạt tiêu chí hoặc phát hiện tác động tiếp diễn.
- **UNKNOWN:** thiếu bằng chứng đáng tin hoặc chưa qua cửa sổ cần thiết.
- **ACCEPTED RESIDUAL:** phần còn tồn đã được phê duyệt chuyển giao an toàn theo chính sách; không dùng nhãn này để bỏ qua gate cứng.

Đừng đổi `UNKNOWN` thành `PASS` chỉ vì đội đã xem dashboard mà không thấy lỗi. Nếu thiếu một tín hiệu cốt lõi, cần bổ sung đo, thử nghiệm có kiểm soát hoặc giữ trạng thái chưa xác minh.

### Bước 4 — Đánh giá rủi ro tồn và điều kiện chuyển giao

Với mỗi vấn đề chưa đóng hoàn toàn, ghi **ảnh hưởng, mức khẩn cấp, owner, deadline, giới hạn an toàn, cách theo dõi, điều kiện escalation và đường phục hồi**. Chẳng hạn Recommendation đang OFF: có thể chấp nhận tạm nếu luồng cốt lõi vẫn đúng, người dùng được thông báo và có người chịu trách nhiệm kiểm thử bật lại. Nhưng nếu fallback tắt cả xác thực, phải ưu tiên ngăn hại chứ không đánh dấu accepted.

### Bước 5 — Ra quyết định closure và công bố

IC hoặc người được quy trình chỉ định xem bảng gate và ghi quyết định: thời điểm, mức tin cậy của bằng chứng, ngoại lệ đã được chấp nhận, owner chuyển giao và thông điệp công bố. Chỉ cập nhật trạng thái ticket/status page **sau khi mức độ phục hồi tương ứng được xác minh**.

### Bước 6 — Theo dõi sau đóng và postmortem

Khi closure hoàn tất, monitoring/automation/watch và owner của follow-up phải còn hiệu lực. Nếu sự cố tái phát, kích hoạt lại ứng cứu theo chính sách reopen/new incident. Postmortem không đổ lỗi dùng timeline và bằng chứng để cải tiến phương án phát hiện, điều phối, runbook, kiểm thử và phân bổ nguồn lực.

## 12. Ví dụ xuyên suốt: checkout phục hồi nhưng queue điểm thưởng còn chờ

**Bối cảnh giả định:** Một nền tảng bán hàng bị timeout checkout trong giờ khuyến mãi. Nhóm ứng cứu rollback một bản triển khai có lỗi và giảm concurrency của worker điểm thưởng để bảo vệ database. Sau đó checkout ổn định, nhưng một phần sự kiện điểm thưởng vẫn chờ xử lý và một số thanh toán có callback đến muộn.

Các mốc/số liệu sau chỉ dùng làm **ví dụ học tập**, không phải ngưỡng closure chuẩn.

| Thời điểm | Quan sát | Trạng thái phù hợp |
|---|---|---|
| 13:05 | Checkout 5xx tăng, tạo đơn thất bại; mở Incident Command | Active incident |
| 13:12 | Rollback phiên bản lỗi, giảm tải worker điểm thưởng | Mitigation in progress |
| 13:17 | 5xx giảm nhưng một số client vẫn giữ kết nối cũ; database pool còn cao | Chưa đủ bằng chứng hồi phục |
| 13:25 | Valid checkout completion và p95 trở lại phạm vi chấp nhận, không còn retry storm | Core recovery có bằng chứng |
| 13:30 | Tìm thấy 8.000 sự kiện điểm thưởng chờ; queue bền vững, oldest age còn dưới hạn | Hậu quả tồn có thể quản lý, cần kế hoạch |
| 13:34 | Payment callbacks xác nhận một số giao dịch trước outage; còn 12 trạng thái chưa rõ | Data gate chưa PASS; cần đối soát |
| 13:50 | Các trạng thái thanh toán chưa rõ đã được phân loại và cách ly an toàn; không có dấu hiệu lệnh thu tiền trùng từ những nguồn đã kiểm tra | Có thể xem xét điều kiện dữ liệu nếu owner xác nhận |
| 14:00 | Điểm thưởng được xử lý trong quota DB, deadline dự kiến còn an toàn; owner, alert và thông báo đã ghi | Đủ cơ sở đề xuất closure **theo policy cho phép rủi ro tồn** |
| Sau closure | Worker tiếp tục giải phóng backlog, mở lại concurrency từ từ; postmortem diễn ra theo lịch | Follow-up có owner, không còn Incident Command active |

### Cách lập bảng gate cho tình huống

| Gate | Bằng chứng cần ghi | Đánh giá minh họa |
|---|---|---|
| G1 — Người dùng | Checkout completion đúng trên request gốc, p95 và lỗi theo region/client trong cửa sổ đại diện | PASS nếu đạt mục tiêu dịch vụ |
| G2 — Kỹ thuật | Database pool, retries, lỗi bản cũ, session còn tồn, capacity sau rollback | PASS khi không còn rủi ro tái diễn chưa kiểm soát |
| G3 — Dữ liệu | Đối soát 12 thanh toán chưa rõ, kiểm tra duplicate/missing, quyền lợi khách hàng | **BLOCK** cho tới khi có bằng chứng hoặc cách ly/phê duyệt thích hợp |
| G4 — Công việc tồn | 8.000 event được lưu bền vững, oldest age, khả năng drain và deadline | ACCEPTED RESIDUAL khi được owner/phê duyệt theo policy |
| G5 — Quan sát | Alert queue age, payment pending, checkout SLI có owner | PASS sau bàn giao |
| G6 — Truyền thông | Khách hàng biết điểm thưởng cập nhật chậm, hỗ trợ có hướng tra cứu | PASS sau cập nhật đúng sự thật |
| G7 — Hồ sơ | Timeline rollback, incident log, IC decision, action owner và postmortem plan | PASS sau hoàn tất |

### Hai cách đóng khác nhau nhưng đều có thể đúng theo chính sách

**Chính sách A — Yêu cầu fully restored:** tổ chức giữ sự cố ở trạng thái khôi phục/chưa đóng cho đến khi điểm thưởng được xử lý hết và tất cả chức năng trở lại. Đội cần tiếp tục theo dõi, tránh giữ vai trò ứng cứu nặng nếu không cần nhưng phải phản ánh trạng thái hệ thống.

**Chính sách B — Cho phép closure với accepted residual:** tổ chức đóng ứng cứu khi checkout/dữ liệu đã an toàn, backlog được quản lý trong deadline, owner và theo dõi rõ, đồng thời công bố phần suy giảm còn tồn. Điều này không có nghĩa báo cáo “mọi chức năng đã hoàn tất”.

Điều kiện chung của cả hai: **không bỏ qua dữ liệu sai hoặc rủi ro đang tiếp tục gây hại**. Sự khác biệt là ranh giới quản lý các việc tồn không còn khẩn cấp.

## 13. Tình huống khó: hệ thống xanh nhưng không được đóng

### 13.1. Circuit breaker Open làm upstream 5xx bằng 0

Breaker chặn 100% lời gọi Inventory; upstream không nhận request nên error rate về 0, nhưng checkout phải từ chối vì không xác minh được tồn kho.

**Kết luận:** G1 không đạt dù G2 trên dashboard upstream trông tốt. Cần khôi phục luồng cốt lõi hoặc có quyết định suy giảm đã được nghiệp vụ cho phép; không đóng bằng cách đổi tên lỗi thành “bảo vệ”.

### 13.2. Failover region thành công nhưng writer ownership không rõ

Khách hàng đã đọc dữ liệu từ region B được, nhưng region A có thể vẫn ghi; cơ chế fencing chưa xác minh.

**Kết luận:** G3 không đạt. Phải bảo vệ tính nhất quán, ngăn ghi không an toàn và theo runbook DR. Không để một đợt kiểm tra HTTP 200 vượt qua rủi ro split-brain.

### 13.3. Worker được resume nhưng nhiều message hết TTL

Queue depth giảm từ 50.000 xuống 0. Dashboard worker báo hoàn tất ít hơn số yêu cầu đã nhận; DLQ tăng và một phần message đã hết hạn.

**Kết luận:** G4 và có thể G3 chưa đạt. Cần đối soát accepted–completed–lost, xác định tác động nghiệp vụ và cách bù/replay; queue trống **không** chứng minh công việc xong.

### 13.4. Rollback code ổn nhưng phiên bản cũ không tương thích schema

Ứng dụng mới ghi dữ liệu theo schema mới trước khi rollback; code cũ đọc sai một số đơn nhưng chỉ lộ ra với request hiếm.

**Kết luận:** Không đủ kiểm chứng dựa trên smoke test ngắn. Cần kiểm tra tương thích dữ liệu, error theo loại payload và các luồng hiếm trước closure; nếu có sai lệch dữ liệu phải xử lý ngay.

### 13.5. Một nhóm khách hàng vẫn bị giới hạn quá mức

Toàn hệ thống có 99,9% request được phục vụ, nhưng một tenant dùng chung NAT chịu 60% HTTP 429 do policy giới hạn theo IP.

**Kết luận:** G1 theo phân đoạn chưa đạt. Điều chỉnh policy hoặc xác định suy giảm được chấp nhận theo cam kết và có truyền thông; không để trung bình toàn hệ thống che tác động tập trung.

## 14. Cách đánh giá tính đầy đủ của bằng chứng

Mỗi kết luận nên trả lời được **nguồn dữ liệu, thời gian quan sát, phạm vi và điều gì không thể suy ra**.

| Khẳng định | Bằng chứng tương ứng | Lỗ hổng thường gặp |
|---|---|---|
| “Traffic đã rời phiên bản lỗi” | RPS/in-flight thực tới revision, kết nối còn sống, direct routes | Chỉ nhìn routing weight, bỏ qua WebSocket/sticky session |
| “Checkout đã phục hồi” | Completed valid orders/original attempts, p95/p99, errors theo vùng | Chỉ đo 200 trên request được nhận |
| “Thanh toán không bị trùng” | Đối soát ID/idempotency và nhà cung cấp trong phạm vi xác định | Chỉ kiểm tra log ứng dụng khi webhook tới muộn |
| “Queue đã xử lý xong” | Accepted vs completed, DLQ, oldest age, số job bị thiếu/trùng | Chỉ nhìn queue depth |
| “Vùng mới đủ capacity” | Throughput, CPU/IOPS, DB, cache, quota theo peak, trend | Chỉ đo 5 phút lúc traffic thấp |
| “Cảnh báo đã bình thường” | Metric collector hoạt động, alert rules chưa mute, notification route | Không có alert vì telemetry ngừng |
| “Người dùng đã được thông báo” | Bản công bố cuối hoặc trạng thái hỗ trợ, thời điểm, phạm vi | Gửi nội bộ nhưng status page chưa đổi |

### Chất lượng cửa sổ thống kê

Không đặt điều kiện “p99 dưới X” khi cửa sổ chỉ có một số request rất nhỏ mà không nêu hạn chế. Có thể dùng các phép kiểm tra tổng hợp, synthetic, truy vấn trực tiếp theo giao dịch và quan sát qua một chu kỳ tải thích hợp. Với rủi ro khó quan sát ngay, kế hoạch watch sau closure phải có tiêu chí rõ để escalation hoặc tái mở.

### Liên kết bằng chứng phải có khả năng truy vết

Đính kèm link dashboard có time range, query/metric name, timestamp và phiên bản cấu hình. Một link “dashboard hiện tại” không cố định thời gian có thể không còn cho thấy lúc đó hệ thống đã ra sao. Với thông tin nhạy cảm, lưu bằng chứng trong kho có phân quyền và chỉ đưa tham chiếu vào incident record.

## 15. Mẫu tài liệu closure theo gate

Mẫu YAML là **khung ghi hồ sơ minh họa**, không phải cấu hình của một hệ thống incident management cụ thể. Các giá trị như threshold hoặc số giờ theo dõi cần được điền từ policy và dữ liệu thực.

```yaml
incident_id: "INC-EXAMPLE-2401"
service: "checkout-platform"
language: "vi"
phase: "closure-verification"
severity: "Theo thang SEV nội bộ"
incident_commander: "IC ca trực"
technical_owner: "On-call Checkout"
data_owner: "Owner Order/Payment"
communications_owner: "Communications lead"
scope:
  affected_journeys: ["Checkout", "Payment status", "Loyalty updates"]
  affected_regions: ["Region A"]
  affected_period: "Ghi start/end và timezone"
timeline:
  started: "Timestamp được xác minh hoặc ghi mức ước tính"
  detected: "Timestamp"
  declared: "Timestamp"
  mitigated: "Timestamp"
  core_recovered: "Timestamp"
  fully_restored: "Chỉ điền khi đã xác minh"
  closed: "Chỉ điền sau quyết định closure"
gates:
  user_journeys:
    status: "PASS"
    evidence: "Dashboard valid checkouts/original attempts, time range, region"
    observation_window: "Cửa sổ đủ đại diện theo SLO thực"
    owner: "Checkout on-call"
  technical_stability:
    status: "PASS"
    evidence: "5xx, latency, DB pool, retries, downstream headroom"
    owner: "SRE/on-call"
  data_and_safety:
    status: "PASS"
    evidence: "Reconciliation, pending transactions, idempotency verification"
    owner: "Order/Payment owner"
  backlog_and_workarounds:
    status: "ACCEPTED_RESIDUAL"
    evidence: "Queue bền vững, oldest age, drain capacity và deadline"
    owner: "Loyalty owner"
  monitoring_and_handoff:
    status: "PASS"
    evidence: "Alert route, dashboard, escalation, next review"
    owner: "On-call"
  communications:
    status: "PASS"
    evidence: "Public/internal update, Customer Support handoff"
    owner: "Communications lead"
  record_and_follow_up:
    status: "PASS"
    evidence: "Timeline, incident log, action items, postmortem plan"
    owner: "IC/scribe"
residual_risks:
  - description: "Điểm thưởng có thể cập nhật chậm"
    impact: "Ghi nhóm khách hàng và giới hạn chấp nhận"
    safety_boundary: "Event nguồn bền vững, không mất quyền lợi"
    owner: "Loyalty owner"
    due_at: "Hạn thực tế"
    detection: "Queue oldest age và DLQ alert"
    escalation: "Mốc hoặc threshold để tái kích hoạt điều phối"
closure_decision:
  authorized_by: "IC/người được ủy quyền theo policy"
  status: "PENDING_UNTIL_ALL_REQUIRED_GATES_VERIFIED"
  rationale: "Bằng chứng và ngoại lệ được chấp thuận"
  approved_at: "Timestamp sau khi xác nhận"
  communication: "Liên kết thông báo cuối"
post_incident:
  postmortem_owner: "Owner được phân công"
  review_due_at: "Theo policy của tổ chức"
  actions: "Liên kết ticket với owner/hạn/tiêu chí nghiệm thu"
```

Mẫu này dùng giá trị `PENDING_UNTIL_ALL_REQUIRED_GATES_VERIFIED` để nhấn mạnh **không điền “CLOSED” trước khi có người có thẩm quyền xác nhận**. Khi sử dụng thực tế, tránh trạng thái tự do gây nhầm với công cụ quản lý incident; dùng đúng enum/tên field và định nghĩa chính thức của tổ chức.

### Trạng thái ngoại lệ không phải giấy miễn kiểm tra

`ACCEPTED_RESIDUAL` chỉ phù hợp nếu tổ chức cho phép, rủi ro nằm trong giới hạn, owner và đường phát hiện đã rõ, và không có bất biến an toàn đang bị vi phạm. Nếu thiếu telemetry để biết job có bị mất hay không, nên đánh dấu `UNKNOWN` thay vì tự chuyển sang “residual được chấp nhận”.

## 16. Mẫu biên bản quyết định đóng sự cố

Một thông điệp nội bộ súc tích, có thể sử dụng như cấu trúc khi chốt Incident Command:

> **Incident:** INC-EXAMPLE-2401 — checkout timeout và báo cáo chậm.
>
> **Phạm vi:** Region A, checkout và pipeline điểm thưởng trong khoảng thời gian đã ghi.
>
> **Bằng chứng:** Checkout completion và latency đạt tiêu chí đã phê duyệt trong cửa sổ quan sát; database và retry ổn định; các giao dịch thanh toán chưa rõ đã được phân loại và đối soát; dashboard/cảnh báo đang hoạt động.
>
> **Còn tồn:** Điểm thưởng cập nhật chậm cho một nhóm sự kiện đã được lưu bền vững, dưới deadline; Loyalty owner chịu trách nhiệm xử lý và theo dõi queue age, DLQ.
>
> **Truyền thông:** Customer Support có hướng dẫn tra cứu; bản cập nhật tình trạng dịch vụ phản ánh đúng chức năng còn chậm.
>
> **Quyết định:** IC xác nhận các gate bắt buộc đạt, residual được chấp thuận theo policy, đóng giai đoạn ứng cứu chủ động; các action item và postmortem được giao owner/hạn. **Nếu queue vượt giới hạn, giao dịch sai hoặc checkout lỗi tái diễn, kích hoạt ứng cứu theo quy trình.**

Biên bản thực phải có timestamp, bằng chứng và danh tính vai trò được phép phê duyệt, không chỉ một câu “mọi thứ đã ổn”.

## 17. Những sai lầm phổ biến trong đóng sự cố

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| “Không còn 5xx là đóng.” | Breaker/rate limit có thể chặn người dùng hoặc kết quả trả sai | Đo hoàn tất hành trình nghiệp vụ, từ chối và pending |
| “Không còn alert là khỏe.” | Metric pipeline chết hoặc alert bị mute | Kiểm tra chính hệ thống quan sát, nguồn metric và alert routing |
| “Pod đều Ready nghĩa là phục hồi.” | Pod chưa phục vụ traffic hoặc downstream vẫn nghẽn | Kiểm tra Serving, completed requests và tài nguyên phụ thuộc |
| “Rollback rồi không cần kiểm dữ liệu.” | Giao dịch đã commit, schema mới hoặc job phiên bản cũ còn ảnh hưởng | Đối soát dữ liệu, tương thích schema và tác dụng phụ |
| “Queue rỗng là job đã xử lý xong.” | Job bị drop/hết TTL/chuyển DLQ | So khớp accepted–completed, DLQ và quyền lợi người dùng |
| “Hành trình chính phục hồi thì mọi chức năng đã trở lại.” | Điểm thưởng, báo cáo hoặc dữ liệu đọc còn chậm | Phân biệt core recovered và fully restored, thông báo chính xác |
| “Tạo follow-up ticket là đủ để đóng.” | Không ai theo dõi backlog hoặc rủi ro dữ liệu | Owner, deadline, khả năng phát hiện, điều kiện escalation và phê duyệt |
| “Phải sửa xong mọi root cause mới được đóng.” | Giữ Incident Command active quá lâu dù dịch vụ an toàn | Tách ứng cứu đã hoàn tất với action item dài hạn theo policy |
| “Chỉ cần xác minh ở region đang khỏe.” | Region/tenant lỗi ban đầu hoặc kết nối tồn dư bị bỏ sót | Kiểm tra đúng blast radius và nơi nhận traffic |
| “Nên đóng sớm cho đẹp MTTR.” | Báo cáo sai, tái phát bị coi là sự cố mới không liên kết | Ghi mốc tác động/mitigated/recovered/closed trung thực |
| “Đóng xong mọi người tự biết.” | Hỗ trợ và khách hàng thiếu thông tin; on-call mất context | Bản cập nhật cuối, handoff và liên kết hồ sơ |
| “0 giao dịch trùng trong log chứng minh không có trùng.” | Webhook/sự kiện ngoài hệ thống có thể tới muộn | Ghi phạm vi đối soát và độ tin cậy; follow-up nếu còn ngoại lệ |

## 18. Bài tập tình huống

**Tình huống A — Dashboard xanh vì traffic bị chặn.** Circuit breaker cho Inventory mở trong 20 phút. Upstream error về 0, nhưng 65% checkout không thể kiểm tra tồn kho và bị từ chối. Một người đề xuất đóng do “dịch vụ inventory đã hết 5xx”.

*Gợi ý:* G1 chưa đạt; phải đo original checkout attempts, breaker rejections và valid completions. Không thể lấy giảm error ở upstream làm bằng chứng người dùng đã phục hồi.

**Tình huống B — Backlog còn nhưng deadline an toàn.** Báo cáo không khẩn cấp bị pause 15 phút để bảo vệ DB. Sau đó API chính ổn định; queue còn 40.000 job, bền vững, oldest age thấp hơn hạn, owner và alert đã có. Policy cho phép accepted residual.

*Gợi ý:* Có thể xem xét closure sau khi xác minh luồng chính, dữ liệu, dự báo drain, thông báo suy giảm và nhận chấp thuận theo policy. Không được viết “báo cáo đã hoàn tất” khi chưa hoàn tất.

**Tình huống C — Thanh toán chưa rõ.** Sau outage, checkout tiếp nhận request mới bình thường nhưng có 25 giao dịch cũ chưa biết nhà cung cấp đã thu tiền hay chưa. Chưa có ai sở hữu việc đối soát.

*Gợi ý:* G3 chưa đủ bằng chứng; không đóng dựa trên latency. Cần xác định rủi ro đang tiếp diễn, bảo vệ khỏi retry mù quáng, phân công đối soát và lấy quyết định an toàn có thẩm quyền.

**Tình huống D — Failover thành công nhưng replica lag.** Region B đã phục vụ tốt sau khi A mất mạng; monitoring cho thấy bản sao DR còn trễ và chưa thể dùng để failback. A đã trở lại.

*Gợi ý:* Không bắt buộc failback ngay để đóng nếu B đang phục vụ an toàn theo policy, có writer ownership rõ và DR risk đã chấp nhận/chuyển giao; nhưng nếu có nguy cơ split-brain hoặc mất dữ liệu chưa kiểm soát thì G3 thất bại. Cần runbook stateful riêng.

**Tình huống E — Lưu lượng thấp vào ban đêm.** Sau rollback lúc 02:00, chỉ 30 request hợp lệ xuất hiện và không có lỗi. Vấn đề ban đầu chỉ xảy ra khi batch chạy lúc 08:00.

*Gợi ý:* Cửa sổ đo chưa đại diện; xem thử nghiệm kiểm soát/batch, kiểm tra nguyên nhân và plan watch qua chu kỳ liên quan. Không kết luận “hết lỗi” chỉ từ sample ban đêm.

**Tình huống F — Monitoring bị mute.** Dịch vụ đã khôi phục nhưng một số alert bị silence trong khi ứng cứu; không rõ silence hết hạn lúc nào và kênh on-call mới có nhận thông báo không.

*Gợi ý:* G5 chưa đạt. Khôi phục hoặc thay thế alert, kiểm thử đường thông báo khi phù hợp và bàn giao trách nhiệm trước closure.

**Tình huống G — Postmortem chưa xong.** Toàn bộ gate kỹ thuật, dữ liệu, user và truyền thông đều PASS. Postmortem cho SEV cao được lên lịch hai ngày sau với owner rõ; policy cho phép closure trước postmortem.

*Gợi ý:* Có thể đóng giai đoạn ứng cứu sau phê duyệt; giữ owner/hạn cho postmortem và action item. Closure không đồng nghĩa mọi cải tiến đã hoàn tất.

**Tình huống H — Bản cập nhật public không khớp thực tế.** Status page ghi “Resolved”, nhưng Customer Support vẫn nhận cuộc gọi về điểm thưởng bị chậm và phần chức năng này chưa có owner.

*Gợi ý:* G4/G6/G7 chưa hoàn chỉnh. Điều chỉnh thông điệp cho chính xác, xác định nghĩa vụ và owner, kiểm tra mức tác động và trạng thái được phép theo policy; không cố giữ nhãn resolved chỉ vì đã công bố.

## 19. Checklist dùng trong ca trực trước khi đóng

**Người dùng và ổn định**

- [ ] Chức năng cốt lõi có kết quả nghiệp vụ đúng, không chỉ trả HTTP 200.
- [ ] SLI/SLO trong cửa sổ đủ đại diện; mẫu số tính cả reject, pending và retry khi phù hợp.
- [ ] Kiểm tra đúng region/tenant/client/revision bị ảnh hưởng và nơi nhận traffic chuyển.
- [ ] Downstream capacity, retry, circuit breaker, DB/queue và autoscaler không còn rủi ro mất ổn định chưa kiểm soát.
- [ ] Không nhầm giảm lỗi do ngừng nhận request với phục hồi thực.

**Dữ liệu và hậu quả tồn**

- [ ] Giao dịch chưa rõ được kiểm tra/đối soát, có bằng chứng về trùng/thiếu theo phạm vi.
- [ ] Xác thực/phân quyền, dữ liệu khách hàng, writer ownership, backup/replication đạt tiêu chí an toàn.
- [ ] Queue, DLQ, missed jobs, oldest age, TTL, deadline và trạng thái accepted/completed được kiểm kê.
- [ ] Feature flags, quota, rate limit, temporary routing, worker pauses và workaround được ghi nhận.
- [ ] Mọi việc chưa hoàn tất có owner, hạn, giới hạn an toàn, cơ chế giám sát và điều kiện escalation; rủi ro đã được phê duyệt khi policy yêu cầu.

**Điều phối, thông báo và hồ sơ**

- [ ] Alerting/telemetry hoạt động, watch period và cách tái mở/escalation rõ.
- [ ] Customer Support, các bên liên quan và status page nhận thông tin đúng mức phục hồi.
- [ ] Timeline gồm start/detect/declare/mitigate/recover/close và timezone; không chỉnh số liệu cho đẹp báo cáo.
- [ ] Các thay đổi và bằng chứng chính được liên kết, không để dữ liệu nhạy cảm trong nhật ký công khai.
- [ ] IC/người được ủy quyền đã xem gate FAIL/UNKNOWN/ACCEPTED RESIDUAL và chốt theo policy.
- [ ] Follow-up, postmortem không đổ lỗi, cải tiến runbook và diễn tập có owner/hạn phù hợp.
- [ ] Quyết định closure và thông điệp cuối đã được ghi; công việc chuyển giao không còn phụ thuộc vào một cuộc chat cá nhân.

## 20. Ghi nhớ

**Sự cố chỉ nên được đóng khi có bằng chứng rằng tác động đang diễn ra đã được kiểm soát ở mức cho phép, dữ liệu và an toàn được bảo vệ, các hậu quả còn tồn được quản lý minh bạch, và trách nhiệm đã được chuyển giao.** Không dùng một biểu đồ xanh, một lệnh rollback thành công hay một ticket follow-up không có owner để thay thế việc xác minh.

Một quy trình closure trưởng thành kết hợp **kết quả người dùng + ổn định kỹ thuật + tính đúng đắn dữ liệu + backlog/workaround + giám sát tái phát + truyền thông + hồ sơ quyết định**. Incident Commander tổng hợp bằng chứng và chấp thuận theo policy; technical/data/business owners xác nhận đúng phần mình sở hữu. Những rủi ro còn lại phải có giới hạn, người chịu trách nhiệm và tín hiệu escalation rõ ràng.

Sau closure, postmortem không đổ lỗi, hành động cải tiến và diễn tập vẫn tiếp tục. Đó là cách kết thúc sự cố một cách có trách nhiệm: **không kéo dài ứng cứu vô ích, nhưng cũng không bỏ lại người dùng, dữ liệu hoặc công việc chưa được bảo vệ**.
