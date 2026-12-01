# Theo dõi hệ quả ngoài dự kiến sau mỗi hành động giảm thiểu

Trong một sự cố, một biện pháp giảm thiểu có thể làm **triệu chứng trước mắt tốt lên nhưng chuyển thiệt hại sang nơi khác**. Chuyển traffic khỏi region lỗi có thể làm region dự phòng quá tải; tăng replica giúp ứng dụng bớt chờ nhưng làm cạn connection của database; tạm dừng consumer bảo vệ DB nhưng khiến message hết hạn; tắt một tính năng phụ có thể vô tình bỏ cả sự kiện dùng để đối soát. Những hệ quả này đôi khi chỉ lộ ra **sau vài phút, vài giờ hoặc khi tải người dùng đổi hình dạng**.

Do đó, theo dõi sau hành động không đơn thuần là nhìn một biểu đồ xanh hơn. Đó là quy trình kiểm tra có hệ thống: **thay đổi đã thực sự có hiệu lực chưa, tác động mong đợi đã xảy ra chưa, tác động bậc hai nào đang xuất hiện, dữ liệu có còn đúng, và có nên tiếp tục hay dừng ngay?**

Bài học thuộc chương **Giảm thiểu tác động** của module `DEVOPS_INCIDENT_MANAGEMENT`. Năng lực này gắn trực tiếp với phát hiện và phân cấp sự cố, điều phối *Incident Command*, điều tra, áp dụng giảm thiểu và xác nhận khôi phục; kết quả quan sát còn là căn cứ cho truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Mục tiêu học tập**

1. Phân biệt hiệu quả mong đợi, hệ quả ngoài dự kiến, tác dụng phụ chấp nhận được và tác động phải dừng ngay.
2. Thiết kế bộ quan sát sau thay đổi theo từng lớp: cấu hình, hành vi, người dùng, phụ thuộc, dữ liệu và tác động trễ.
3. Nhận diện việc **dịch chuyển điểm nghẽn** sang vùng, tenant, dịch vụ hoặc hàng đợi khác.
4. Dùng mốc thay đổi, baseline, cửa sổ theo dõi, so sánh nhóm và dấu vết để đánh giá giả thuyết mà không ngộ nhận tương quan là nguyên nhân.
5. Đặt quy tắc tiếp tục, giữ nguyên, điều chỉnh, dừng hoặc hoàn nguyên an toàn dưới điều phối Incident Command.
6. Lập nhật ký bằng chứng, truyền thông phần suy giảm còn tồn và biến các bài học thành kiểm thử cùng runbook.

## 1. Thế nào là “hệ quả ngoài dự kiến”?

Một **hành động giảm thiểu** (*mitigation action*) là thay đổi có chủ đích nhằm hạ tác động của một sự cố, chẳng hạn chuyển lưu lượng, tắt feature flag, giảm concurrency, điều chỉnh retry hoặc cô lập một cụm lỗi. **Hệ quả ngoài dự kiến** (*unintended consequence*) là tác động chưa được dự đoán đầy đủ hoặc chưa được chấp nhận khi ra quyết định, xuất hiện do thay đổi đó hoặc do cách nó tương tác với trạng thái hiện tại.

Cần phân biệt:

| Loại kết quả | Ý nghĩa | Ví dụ |
|---|---|---|
| **Hiệu quả mong đợi** | Đúng điều thay đổi được thiết kế để tạo ra | Tắt Recommendation làm số lời gọi đến service gợi ý giảm |
| **Suy giảm đã chấp nhận** | Chức năng bị giảm theo kế hoạch và đã truyền thông | Người dùng không thấy gợi ý sản phẩm trong vài giờ |
| **Hệ quả ngoài dự kiến có thể xử lý** | Tác dụng phụ mới xuất hiện, chưa vượt giới hạn an toàn | Cache tại region nhận traffic có miss cao hơn dự kiến |
| **Hệ quả nghiêm trọng** | Tác động lan rộng, phá dữ liệu, quyền truy cập hoặc luồng chính | Region đích làm checkout lỗi; giao dịch bị xử lý trùng |
| **Hậu quả tồn dư** | Công việc còn phải xử lý sau khi luồng chính ổn định | Backlog, session chưa chuyển, báo cáo cập nhật chậm |

Không phải mọi tác dụng phụ đều buộc rollback. Ví dụ, sau khi giảm concurrency của worker, queue age tăng nhẹ nhưng vẫn dưới deadline có thể là **đánh đổi đã được chấp nhận**. Ngược lại, một tỷ lệ giao dịch trùng rất thấp có thể là **tín hiệu dừng khẩn cấp** nếu liên quan thu tiền hoặc tạo đơn không thể hoàn tác.

### Câu hỏi phải lặp lại sau mỗi thay đổi

> **Chúng ta đã giảm tổn hại cho toàn bộ hệ thống và người dùng, hay chỉ làm một biểu đồ cục bộ trông tốt hơn?**

Một dịch vụ có thể “khỏe” vì không còn được gửi request; một queue có thể “trống” vì message đã hết hạn; một endpoint có thể có ít 5xx vì gateway từ chối phần lớn yêu cầu trước khi chúng tới endpoint đó. **Kết quả cục bộ và kết quả nghiệp vụ tổng thể không luôn cùng hướng.**

## 2. Hệ quả bậc hai thường lan truyền như thế nào?

Phần lớn tác động ngoài dự kiến đi qua **tài nguyên dùng chung, thay đổi phân phối tải, trạng thái tồn dư hoặc sự khác nhau về thời điểm đo**.

```mermaid
flowchart TD
    A["Sự cố ban đầu"] --> B["Hành động giảm thiểu"]
    B --> C["Tác động mong đợi tại nguồn lỗi"]
    B --> D["Lưu lượng / công việc / trạng thái bị dịch chuyển"]
    D --> E["Hạ nguồn hoặc vùng khác tăng tải"]
    D --> F["Queue, session, dữ liệu chờ được xử lý"]
    E --> G["Lỗi thứ cấp: quota, latency, retry, cache miss"]
    F --> H["Hệ quả trễ: TTL, backlog, lệch dữ liệu, giao dịch chưa rõ"]
    C --> I["Dashboard cục bộ có vẻ hồi phục"]
    G --> J["Người dùng khác bị ảnh hưởng"]
    H --> J
    I -. "Dễ dẫn tới kết luận sớm" .-> K["Tuyên bố khôi phục thiếu bằng chứng"]
    J --> L["Giám sát xuyên tầng và đánh giá lại"]
```

### Những kênh lan truyền phổ biến

1. **Dịch chuyển tải:** traffic từ cluster A sang B, job từ worker group này sang group khác, retry chuyển sang một endpoint mới.
2. **Khuếch đại tài nguyên:** thêm pod làm tăng connection DB, thêm consumer tăng QPS tới dịch vụ ngoài, khởi động hàng loạt gây *cold-cache thundering herd*.
3. **Chậm tích lũy:** pause job làm backlog tăng, replication lag kéo dài, queue chạm retention hoặc deadline nghiệp vụ.
4. **Thay đổi tính đúng đắn:** retry thao tác chưa rõ trạng thái, chạy job trùng sau lease timeout, route sang dữ liệu chưa đồng bộ.
5. **Thay đổi phạm vi người dùng:** một tenant khỏe trước đây nay bị rate limit, một vùng khác chậm do nhận failover, mobile client giữ kết nối cũ.
6. **Mất tín hiệu quan sát:** tắt một pipeline tưởng như tùy chọn nhưng đồng thời làm mất audit event, metric hoặc dữ liệu phục vụ đối soát.

**Hệ quả bậc hai** đôi khi nghiêm trọng hơn sự cố ban đầu. Mục tiêu của ứng cứu là giảm **tổng thiệt hại và rủi ro**, không chuyển lỗi sang đội hoặc nhóm khách hàng khác rồi coi là thành công.

## 3. Chuẩn bị một “hợp đồng quan sát” cho mỗi hành động

Trước khi thay đổi, IC và technical lead nên thống nhất một bản ghi ngắn gồm:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Giả thuyết** | Biện pháp đang cắt đường lỗi nào? | Chuyển request mới khỏi revision có lỗi 5xx |
| **Phạm vi** | Resource, region, tenant, API, revision nào bị đổi? | Checkout `v2` ở production region A |
| **Tác động mong đợi** | Điều gì phải cải thiện? | Checkout completion tăng, 5xx của yêu cầu gốc giảm |
| **Hệ quả dự báo** | Tải/trạng thái sẽ đi đâu? | Revision `v1` nhận thêm request; DB connection có thể tăng |
| **Guardrails** | Điều nào không được xấu đi? | Tính đúng đắn giá/đơn, DB writer, vùng B khỏe |
| **Cửa sổ theo dõi** | Khi nào có thể kết luận? | Sau propagation, có đủ request và một chu kỳ tải đại diện |
| **Điều kiện dừng** | Tín hiệu nào buộc ngừng mở rộng/đổi cách? | Đích quá tải, giao dịch trùng, luồng chính không cải thiện |
| **Đường an toàn tiếp theo** | Giữ, quay lui, cô lập hoặc roll forward? | Giữ traffic ở đích an toàn; nếu không, giảm tải/rollback theo runbook |
| **Owner** | Ai quan sát, ai quyết định, ai thông báo? | On-call đo, IC chốt, Comms thông báo |

Không cần làm hồ sơ dài trong SEV cao, nhưng **phải ghi điều gì được coi là thành công và điều gì tuyệt đối không được phép xảy ra**. Nếu chưa có metric đủ cho một guardrail trọng yếu, hãy coi đây là **lỗ hổng quan sát**, không mặc định rằng rủi ro bằng 0.

### Ví dụ hợp đồng ngắn

> **Thao tác:** Giảm concurrency của report workers để bảo vệ database đang phục vụ checkout.
>
> **Kỳ vọng:** Report query QPS và DB connection giảm; tỷ lệ checkout hoàn tất hợp lệ cải thiện.
>
> **Theo dõi bậc hai:** Queue depth/oldest age, report SLA, DLQ, retry, tình trạng các job đang xử lý và tác động lên tenant khác.
>
> **Dừng/đổi hướng:** Nếu checkout không cải thiện sau cửa sổ đủ mẫu, hoặc backlog gần giới hạn lưu giữ/vi phạm cam kết, phải đánh giá lại; không xóa job để làm backlog nhỏ.
>
> **Phục hồi:** Mở lại worker theo bậc khi DB có headroom, giữ idempotency và đối soát công việc tồn.

## 4. Theo dõi sáu lớp bằng chứng sau thay đổi

Không có một metric “tác dụng phụ” chung. Cần quan sát đồng thời các lớp từ thao tác đến kết quả nghiệp vụ.

### 4.1. Lớp điều khiển: thay đổi đã được ghi nhận chưa?

Kiểm tra configuration revision, feature flag value, intended routing weight, desired replicas, consumer pause state hoặc quota mới. Ghi **timestamp** và actor vào incident log.

Lỗi thường gặp: API quản trị trả “success” nhưng hệ thống phục vụ vẫn dùng cấu hình cũ vì cache, policy precedence, nhiều controller tranh trạng thái hoặc quá trình rollout chưa hoàn tất.

### 4.2. Lớp hành vi: thay đổi có thực sự tác động lên traffic/job?

Đo:

- Request/connection **thực tế** đến từng revision, zone, region, target group.
- Số job mới, dequeue rate, consumer concurrency, in-flight và worker vẫn hoạt động.
- Attempts/original request, breaker rejects, rate-limit responses và fallback usage.
- Số replica **Ready và Serving**, không chỉ desired count.

Nếu đặt routing weight về 0 nhưng các kết nối WebSocket còn phục vụ ở vùng lỗi, cần theo dõi **phần tồn dư**; không lấy intended weight làm bằng chứng rằng tất cả traffic đã chuyển.

### 4.3. Lớp nghiệp vụ: người dùng còn đạt mục tiêu không?

Chỉ số nên gắn với **hành trình người dùng chính**:

- Tỷ lệ đặt hàng hợp lệ được hoàn tất trên số hành động đặt hàng gốc.
- Tỷ lệ thanh toán có trạng thái đúng và không bị thu tiền trùng.
- Tỷ lệ truy vấn được phục vụ với dữ liệu đủ mới theo hợp đồng.
- End-to-end latency, pending, từ chối có chủ đích, thời gian chờ và lỗi.
- Phạm vi vùng, tenant, loại client bị ảnh hưởng.

**HTTP 200 không luôn là thành công nghiệp vụ**. Một API có thể trả 202 hoặc 200 trong khi tác vụ mới được nhận, chưa hoàn tất; ngược lại, phản hồi 503 có chủ đích có thể đúng hơn việc xác nhận giao dịch sai khi không đủ dữ liệu.

### 4.4. Lớp phụ thuộc: áp lực có bị đẩy sang nơi khác?

Giám sát **database writer, read replica, cache, queue broker, object storage, search, identity provider, API bên ngoài và quota dùng chung**:

- Connection saturation, transaction lock wait, CPU/IOPS, p95/p99.
- Request/second, 429/503, retry rate, connection pool wait.
- Cache hit/miss và fan-out khi traffic chuyển vùng.
- Network egress, cross-zone traffic, giới hạn NAT/IP và TLS handshakes.
- Độ ổn định của các dịch vụ **không nằm trong phạm vi thay đổi** nhưng dùng chung tài nguyên.

Nếu sau khi thêm pod, app p95 giảm nhưng DB connection tăng tới vùng nguy hiểm, đó là tín hiệu hành động có thể đang **đổi điểm nghẽn**.

### 4.5. Lớp dữ liệu: có điều gì đúng về HTTP nhưng sai về trạng thái?

Theo dõi:

- Bản ghi trùng/thiếu, transaction ID, idempotency key và kết quả thao tác bên ngoài.
- Giao dịch timeout nhưng chưa rõ đã commit hay chưa.
- Replication lag, writer ownership, nguy cơ split-brain.
- Message ACK/lease, DLQ, job replay và dữ liệu chưa đối soát.
- Độ mới cache, read-after-write, dữ liệu phân quyền hoặc audit log bắt buộc.

**Không chờ tỷ lệ lỗi đạt ngưỡng cao** khi có dấu hiệu sai lệch dữ liệu nghiêm trọng. Với tiền, bảo mật, quyền truy cập hoặc xóa dữ liệu, một bằng chứng đáng tin về vi phạm bất biến có thể đủ để dừng ngay và gọi owner chịu trách nhiệm.

### 4.6. Lớp tác động trễ: hậu quả nào chưa đến ngay?

Một số tín hiệu thường chỉ xuất hiện khi:

- Queue tuổi tăng đến retention hoặc deadline.
- Batch bị tạm dừng tới kỳ tiếp theo.
- Cache hết TTL và các pod mới phải tải đồng loạt.
- Session dài reconnect sau một lần traffic shift.
- Autoscaler quyết định lại hoặc scale down rồi tạo *flapping*.
- Replica dữ liệu tụt xa, ảnh hưởng tới failover và kết quả truy vấn.
- Sự kiện khách hàng tới muộn làm thay đổi trạng thái đơn/đối soát.

**Đặt mốc đánh giá tiếp theo cho từng hậu quả có độ trễ**, không chỉ một lần kiểm tra ngay sau lệnh.

## 5. Chọn các cửa sổ quan sát phù hợp

Một hành động có thể có hiệu lực ở nhiều tốc độ khác nhau. Đừng tự đặt “5 phút xanh là hết sự cố” cho mọi thay đổi.

| Giai đoạn | Điều phải xác minh | Ví dụ |
|---|---|---|
| **Ngay khi thao tác** | Có thay đổi ngoài ý muốn rõ rệt hoặc bất biến dữ liệu bị phá? | Giao dịch trùng, tất cả request bị từ chối, sai quyền |
| **Sau propagation** | Rule/config đã tới nơi xử lý và hành vi thay đổi? | Traffic thật tới revision lỗi giảm, worker không nhận job mới |
| **Sau đủ mẫu nghiệp vụ** | Người dùng có được phục vụ tốt hơn với phân phối tải tương đương? | Tỉ lệ hoàn tất checkout và p95 trên request gốc |
| **Sau một chu kỳ tải** | Có bão hòa, retry, cold cache hoặc autoscaling trễ? | Region nhận failover tăng DB pool khi tải cao điểm |
| **Trong suốt thời gian workaround** | Backlog, retention, RPO, deadline, hợp đồng có còn an toàn? | Oldest queue age, replication lag, job sắp quá hạn |
| **Khi gỡ biện pháp** | Có tái phát hoặc tải dồn khi hệ thống phục hồi đầy đủ? | Nới quota, đóng breaker, resume consumer, bật flag |

Các mốc trên là **loại giai đoạn**, không phải thời lượng chuẩn. Đội ứng trực phải chọn thời gian và lượng mẫu dựa trên SLO, chu kỳ lỗi, thời gian lan truyền, hành vi cache/queue và hậu quả nghiệp vụ.

### Hysteresis và tín hiệu tức thời

Khi giảm tải để cứu một phụ thuộc, điều kiện **gỡ hạn chế** có thể cần bằng chứng khỏe lâu hơn điều kiện kích hoạt để tránh dao động. Nhưng nếu hành động vừa làm ghi trùng tiền hoặc lộ dữ liệu, không chờ một cửa sổ trung bình cho “đủ mẫu”: phải thực hiện phương án ngăn hại đã phê duyệt ngay.

## 6. Ma trận hệ quả cần kiểm tra theo hành động

| Hành động giảm thiểu | Hệ quả ngoài dự kiến dễ gặp | Chỉ số bổ sung sau thay đổi | Phản ứng khi vượt guardrail |
|---|---|---|---|
| **Tắt feature flag** | Nhánh phụ thật ra còn dùng cho kiểm tra bắt buộc; worker vẫn gọi backend; mất sự kiện đối soát | Hoàn tất giao dịch, request backend thực, event rate/audit completeness | Ngăn bỏ qua kiểm tra cốt lõi; giữ/đổi phương án theo tính an toàn |
| **Rollback revision** | Code cũ không hiểu schema mới, session không tương thích, job nền vẫn chạy code lỗi | Schema/serialization errors, DB reads/writes, background job versions | Dừng rollback/mở rộng, đánh giá compatibility và dữ liệu |
| **Chuyển traffic** | Vùng đích quá tải, cold cache, client cũ bám nguồn, tăng egress/cross-region | Request theo nguồn/đích, DB/cache, long-lived connections, latency theo region | Dừng tăng trọng số, giới hạn tải, kiểm tra đường quay lui an toàn |
| **Failover writer/database** | Split-brain, replica chưa kịp đồng bộ, mất ghi đã ACK, sai thứ tự | Writer fencing, replication lag, transaction reconciliation | Chặn ghi nguy hiểm, tham vấn owner dữ liệu; không đảo DNS mù quáng |
| **Rate limiting / shedding** | Chặn quá nhiều người dùng hợp lệ; retry storm; công bằng tenant suy giảm | Tỷ lệ bị từ chối, business completion trên nhu cầu gốc, retry per tenant | Điều chỉnh phạm vi/quota hoặc giữ bảo vệ với thông báo rõ |
| **Tạm dừng consumer/job** | Queue hết TTL, job quá hạn, lease/ACK làm xử lý trùng | Queue oldest age/depth, DLQ, pending/duplicate jobs, SLA | Đánh giá producer/backpressure, ưu tiên job, resume có kiểm soát |
| **Điều chỉnh timeout/retry** | False timeouts, attempts tăng, thao tác bên ngoài bị lặp | Attempts/original, in-flight, timed-out-but-completed, idempotency conflicts | Dừng retry nguy hiểm; đối soát, giới hạn nguồn tạo tải |
| **Bật circuit breaker** | Một dependency khỏe bị chặn nhầm; fallback trả dữ liệu sai; đóng lại gây dồn tải | Breaker rejects, half-open probes, business success, fallback correctness | Đánh giá scope/threshold; không dùng fallback không an toàn |
| **Scale replicas/worker** | DB connections/quota tăng, cold start, lock contention, consumer vượt partition hữu ích | Ready/Serving, downstream QPS/429, pool, cache miss, completion rate | Dừng scale, giảm concurrency/drain an toàn, cô lập bottleneck |
| **Giảm chức năng có kiểm soát** | Người dùng tưởng tác vụ đã xong, dữ liệu cache cũ, quyền lợi cập nhật chậm | Pending/accepted/completed, freshness, queue và số người dùng bị tác động | Sửa thông điệp/hợp đồng, không giả báo thành công, xử lý tồn |

Bảng là danh sách **dấu hiệu cần tìm**, không có nghĩa mọi hành động đều gây tất cả hậu quả trên. Chọn một **bộ guardrail nhỏ nhưng thiết yếu** để theo dõi nhanh trong sự cố, đồng thời có người sở hữu các tín hiệu dài hạn.

## 7. Tránh bẫy đo lường và kết luận nhân quả quá sớm

### 7.1. Không nhầm tỷ lệ đẹp hơn với nhiều người dùng thành công hơn

Ví dụ minh họa:

- Trước khi giới hạn tải: có 10.000 yêu cầu đặt hàng gốc; 8.000 đơn hợp lệ hoàn tất.
- Sau giới hạn: vẫn có 10.000 yêu cầu gốc; 3.000 bị chặn tại ingress; 6.900 trong 7.000 yêu cầu được nhận hoàn tất.

Tỷ lệ thành công **trong nhóm được nhận** đã tăng từ 80% lên khoảng 98,6%, nhưng tỷ lệ hoàn tất **trên nhu cầu gốc** giảm từ 80% xuống 69%. Nếu đội chỉ nhìn metric của ứng dụng phía sau ingress, họ có thể tuyên bố “giảm thiểu thành công” trong khi tổng tác động người dùng xấu hơn.

Không phải mọi 429/503 đều đồng nghĩa quyết định sai: giảm tải có thể ngăn tình trạng ghi trùng hoặc sập toàn hệ thống. Nhưng phải ghi **đúng mức suy giảm và tổng nhu cầu chưa được phục vụ**, không che bỏ nó khỏi chỉ số phục hồi.

### 7.2. Ghi mốc thay đổi và yếu tố nhiễu

Khi đo “trước và sau”, ghi:

- Thời điểm IC phê duyệt, thời điểm lưu cấu hình và thời điểm hành vi thực sự thay đổi.
- Những thay đổi khác diễn ra cùng lúc: rollout, autoscaler, batch kết thúc, vendor phục hồi, nhóm người dùng rời hệ thống.
- Mức tải gốc, tỷ lệ retry, loại request, vùng và tenant.
- Chỉ số SLI/guardrail ở một hoặc nhiều cửa sổ trước và sau với cách tính nhất quán.
- Dữ kiện thiếu, trễ hoặc có nguồn không đáng tin.

Nếu sau khi tắt tính năng phụ, p95 giảm đúng lúc traffic cao điểm tự kết thúc, **chưa thể khẳng định tác động chỉ do feature flag**. Có thể kết luận “kết quả phù hợp giả thuyết” nhưng vẫn cần thêm trace, số lời gọi thực và kiểm tra hậu quả.

### 7.3. So sánh nhóm có thể giúp, nhưng không tuyệt đối

Nếu thay đổi chỉ áp dụng cho một phần traffic, có thể so sánh nhóm **được thay đổi** với nhóm không chịu thay đổi để phát hiện suy giảm. Tuy nhiên, các nhóm có thể khác về tải, chức năng, tenant hoặc phụ thuộc dùng chung; sự cố hạ nguồn có thể tác động cả hai. Không dùng đối chứng như bằng chứng nhân quả tuyệt đối khi tính tương đương không được chứng minh.

### 7.4. Theo dõi lỗi do chính thao tác tạo ra

Ví dụ khi bật breaker, số upstream 5xx giảm về gần 0 vì breaker **không còn gửi request**. Phải quan sát cả:

- Số request gốc tới ứng dụng.
- Số request bị breaker từ chối trước khi gọi upstream.
- Số request dùng fallback và kết quả fallback có đúng không.
- Số hành trình nghiệp vụ thật sự được hoàn tất.

Tương tự, khi pause queue, dequeue errors giảm vì không có công việc được xử lý; điều đó không chứng minh queue an toàn hoặc đã xử lý hết yêu cầu.

## 8. Quy trình giám sát sau mỗi thay đổi trong Incident Command

```mermaid
flowchart TD
    A["IC xác nhận biện pháp, giả thuyết và guardrails"] --> B["Đánh dấu baseline, phạm vi, owner và mốc thời gian"]
    B --> C["Thực hiện thay đổi có kiểm soát"]
    C --> D["Xác minh config đã có hiệu lực và hành vi thực tế đã đổi"]
    D --> E["Đo SLI người dùng, phụ thuộc, dữ liệu và tác động trễ"]
    E --> F{"Vi phạm guardrail an toàn?"}
    F -->|Có| G["Ngừng mở rộng, chặn hại ngay, escalation"]
    F -->|Không| H{"Tác động tổng thể cải thiện đủ bằng chứng?"}
    H -->|Chưa rõ| I["Giữ phạm vi, bổ sung quan sát trong cửa sổ phù hợp"]
    I --> E
    H -->|Không| J["Dừng/đổi giả thuyết, xem hoàn nguyên có an toàn"]
    H -->|Có| K["Ghi nhận mitigated, rủi ro còn tồn, tiếp tục theo dõi"]
    G --> L["Quyết định an toàn mới / rollback / roll forward"]
    J --> L
    K --> M["Sửa nguyên nhân, khôi phục dần và đối soát"]
    L --> E
    M --> N["Cập nhật truyền thông, runbook và postmortem"]
```

### Bước 1 — Chỉ định người theo dõi độc lập với người thao tác nếu có thể

**Incident Commander** chốt mục tiêu, phạm vi, điểm đánh giá và quyền dừng. **Technical lead** chịu trách nhiệm thao tác và giải thích kỹ thuật. **Người theo dõi metric/guardrail** (có thể là một on-call khác) quan sát tác động lên người dùng và hạ nguồn; khi nguồn lực ít, một người có thể kiêm nhưng vẫn cần checklist rõ. **Communications lead** cập nhật mức phục vụ và tác động tồn dư.

Trong sự cố lớn, việc tách người thay đổi khỏi người đọc dashboard giúp giảm thiên lệch “mình vừa sửa thì chắc phải tốt lên”. Không cần tạo vai trò hình thức cho mỗi sự cố nhỏ, nhưng cần xác định rõ **ai có quyền phát tín hiệu dừng**.

### Bước 2 — Lấy baseline trước thay đổi

Chụp hoặc ghi số liệu:

- SLI hành trình người dùng và phạm vi ảnh hưởng.
- Traffic gốc, attempts, timeout, saturation và các resource đang nghẽn.
- Chỉ số nhóm/vùng sẽ nhận tải, kể cả service dùng chung.
- Trạng thái queue/data, giao dịch chưa rõ và các cảnh báo an toàn.
- Cấu hình cũ và trạng thái các controller tự động.

Baseline không phải chỉ một snapshot CPU. Dùng khoảng quan sát đủ đại diện và ghi rõ độ không chắc chắn khi hệ thống đang thay đổi nhanh.

### Bước 3 — Thực hiện một bước có thể kiểm chứng

Khi rủi ro cho phép, thao tác theo **phạm vi nhỏ nhất đủ tác dụng** để quan sát phản ứng: giảm tỷ trọng revision lỗi, hạ concurrency một loại job, tăng vài replica đã đủ headroom, hoặc tắt một nhánh tùy chọn đã thử nghiệm.

Không phải lúc nào cũng nên canary chậm: nếu một luồng đang ghi sai tiền hoặc làm mất dữ liệu, phải **ngăn nguồn gây hại ngay** theo quy trình an toàn. Nhưng dù thao tác khẩn cấp, vẫn cần ghi ai làm gì, lúc nào, và dấu hiệu nào phải quan sát sau đó.

### Bước 4 — Xác minh **cấu hình → hành vi → kết quả**

1. **Cấu hình:** công cụ điều khiển đã nhận trạng thái mới?
2. **Hành vi:** route, lời gọi, số job, concurrency hoặc số replica thực tế đã thay đổi?
3. **Kết quả người dùng:** các hành trình chính có cải thiện với mẫu số đúng?
4. **Tác dụng phụ:** hạ nguồn, tenant/vùng khác, dữ liệu, backlog và bảo mật có bị ảnh hưởng?
5. **Tác động trễ:** có cần theo dõi qua chu kỳ tiếp theo hoặc đặt một mốc kiểm tra lại?

Nếu chỉ bước 1 thành công, chưa đủ cơ sở báo đã giảm tác động. Nếu 1–3 đạt nhưng bước 4 xuất hiện giao dịch trùng, không thể “bù” bằng p95 đẹp.

### Bước 5 — Quyết định tiếp tục, giữ, dừng hoặc đổi phương án

Các lựa chọn không chỉ có “tiếp tục” và “rollback”:

- **Tiếp tục mở rộng:** khi outcome cải thiện, guardrail còn trong giới hạn và đủ năng lực cho bước sau.
- **Giữ nguyên:** khi tác dụng đã tốt nhưng cần thêm thời gian/mẫu hoặc đang có backlog chờ xử lý.
- **Dừng thao tác:** khi giả thuyết chưa đạt, hạ nguồn quá tải hoặc tín hiệu quan sát thiếu.
- **Hoàn nguyên có điều kiện:** khi trạng thái trước còn an toàn và việc đảo ngược không làm mất dữ liệu hoặc tái tạo sự cố.
- **Roll forward/cô lập khác:** khi không thể quay lại an toàn, cần sửa/cắt nguồn lỗi bằng một thay đổi khác có kiểm chứng.
- **Chặn hại khẩn cấp:** khi có bằng chứng vi phạm bất biến dữ liệu, an toàn hoặc quyền truy cập.

Không thực hiện rollback mù quáng chỉ vì stop condition đã kích hoạt: nếu region A đã mất mạng hoặc region B đã trở thành writer, việc quay routing về A có thể nguy hiểm hơn trạng thái hiện tại.

### Bước 6 — Ghi nhận, cập nhật và bàn giao

Sau mỗi thay đổi, scribe hoặc người được phân công ghi: **giả thuyết, cấu hình trước/sau, timestamp, kết quả thực, tác động phụ, quyết định tiếp theo, người chịu trách nhiệm và mốc kiểm tra lại**. Communications lead thông báo trạng thái thực tế theo hành trình người dùng, không chỉ kể tên lệnh quản trị đã chạy.

## 9. Tình huống 1: chuyển traffic xong, region đích trở thành điểm nghẽn

**Bối cảnh giả định:** Region A phục vụ 30% traffic, region B phục vụ 70%. Region A gặp lỗi mạng khiến request timeout; IC quyết định chuyển traffic mới sang B. B còn xanh ở thời điểm trước khi chuyển. Tuy nhiên, B đang dùng khoảng 65% công suất an toàn cho phần 70% traffic của nó.

Nếu chi phí xử lý tương đối tuyến tính và tính chất request không đổi, sau khi B nhận toàn bộ traffic:

\[
U_{B,\mathrm{new}} \approx 65\% \times \frac{100\%}{70\%} \approx 92{,}9\%.
\]

Đây chỉ là **ước lượng minh họa**; tải thật có thể cao hơn do cache lạnh, retry và kết nối TLS đồng loạt, hoặc thấp hơn do lưu lượng thay đổi. Con số 92,9% không bảo đảm B sẽ sập, nhưng chỉ ra **headroom rất nhỏ** và cần kiểm tra trước khi tiếp tục.

### Hợp đồng quan sát

| Mốc | Dấu hiệu cần nhìn | Cách hiểu |
|---|---|---|
| Trước chuyển | SLI người dùng ở A/B, RPS, CPU, DB, cache hit, writer ownership | Biết phạm vi lỗi và năng lực đích |
| Ngay sau rule mới | Trọng số định tuyến, số request thật sang A/B, kết nối lâu sống ở A | Cấu hình 100% tới B không chứng minh 100% traffic đã chuyển |
| Sau propagation | Checkout completion theo vùng, latency B, 429/503, DB pool/connection | Có phục hồi người dùng hay dời lỗi tới B? |
| Sau một chu kỳ tải | Cold cache, retries, cross-region network, autoscaler lag, queue age | Phát hiện tác động trễ và quota ẩn |
| Khi A hồi phục | Dữ liệu/schema, session và capacity A/B, phương án failback | Không tự đảo routing khi chưa an toàn |

### Diễn biến minh họa

| Thời điểm | Quan sát | Quyết định |
|---|---|---|
| 08:10 | A có 5xx cao; B ổn định | IC cho phép chuyển theo runbook đã kiểm tra dữ liệu |
| 08:13 | Traffic B tăng, error rate A giảm | **Chưa đủ kết luận**; cần outcome đầu cuối |
| 08:16 | B tăng cache miss, DB connections tiến gần trần | Hệ quả ngoài dự kiến bắt đầu xuất hiện |
| 08:18 | Checkout p95 toàn hệ thống tăng dù 5xx A đã giảm | Dừng tăng tải phụ, đánh giá headroom và retry |
| 08:22 | Tắt nhánh gợi ý, giới hạn tải không thiết yếu; checkout completion cải thiện | Có bằng chứng giảm tác động nhưng chức năng còn suy giảm |
| Sau ổn định | A phục hồi nhưng dữ liệu/đường mạng cần kiểm chứng | Chưa failback ngay; theo quy trình an toàn |

**Bài học:** không lấy tỷ lệ lỗi tại **nguồn đã bị rút traffic** làm kết luận chính. Đo cả nơi nhận và kết quả đầu cuối. Nếu region B đang quá tải, hành động tiếp theo có thể là load shedding có chủ đích hoặc giảm chức năng, không nhất thiết phải chuyển toàn bộ traffic trở lại A đang lỗi.

## 10. Tình huống 2: scale replicas làm cạn database connections

**Bối cảnh giả định:** API xử lý đơn đang timeout. Đội tăng từ 12 lên 24 pod vì app có hàng đợi. Mỗi pod có connection pool tối đa 25 connection; database cũng phục vụ các service khác.

Trần cấu hình pool của API có thể tăng từ \(12\times25=300\) lên \(24\times25=600\) connection, **nếu mỗi pod có thể mở toàn bộ pool**. Điều này không nghĩa ngay lập tức có 600 connection thực, nhưng là một **nguy cơ capacity** cần giám sát.

| Tín hiệu | Trước scale | Sau scale | Diễn giải cần kiểm tra |
|---|---|---|---|
| Pod Ready | 12 | 24 | Capacity app có thể đã tăng, nhưng chưa biết Serving |
| App queue wait | Cao | Giảm | Triệu chứng tầng app được cải thiện |
| DB active connections | Gần giới hạn | Tăng mạnh | Tải bị dồn xuống DB |
| DB lock wait | Tăng | Tăng thêm | Bottleneck thực có thể là DB |
| Valid orders completed | Thấp | Không cải thiện | **Không đạt mục tiêu nghiệp vụ** |

Kết quả này yêu cầu **dừng mở rộng**, kiểm tra connection budget toàn cụm, retry/fan-out, truy vấn và lock. Không giảm pod bằng cách terminate đột ngột nếu chúng đang xử lý giao dịch; có thể giới hạn concurrency, drain hoặc giảm traffic trước khi điều chỉnh replica.

**Điểm học:** resource được scale tăng chưa chắc làm **thông lượng hữu ích** tăng. Tác động ngoài dự kiến nằm ở downstream, cần được theo dõi như một điều kiện dừng ngay từ trước thay đổi.

## 11. Tình huống 3: pause consumer bảo vệ DB nhưng queue sắp quá hạn

**Bối cảnh giả định:** Report workers tranh database với checkout. IC giảm concurrency consumer và tạm dừng vài batch không khẩn cấp. Checkout nhanh chóng phục hồi, nhưng producer vẫn tạo report jobs.

Giả sử producer tạo trung bình 250 job/giây, consumer giảm xuống 50 job/giây trong 15 phút. Theo mô hình đơn giản, lượng tồn tăng khoảng:

\[
\Delta B = (250-50)\times(15\times60)=180.000\ \text{job}.
\]

Nếu sau khi phục hồi, tốc độ xử lý an toàn là 500 job/giây và producer vẫn tạo 250 job/giây, công suất ròng để dọn backlog là 250 job/giây; thời gian xử lý hết **riêng 180.000 job tăng thêm** lý thuyết là \(180.000/250=720\) giây. **Ước lượng này không bao gồm** retry, poison jobs, thay đổi chi phí xử lý và tải biến động.

Những hệ quả phải giám sát:

- **Oldest message age**, không chỉ queue length.
- Retention/TTL và hạn cam kết hoàn tất báo cáo.
- DLQ, số lần redelivery, ACK và lease/visibility timeout.
- Số job đã được nhận nhưng chưa hoàn tất, khả năng tra cứu trạng thái.
- Mức database load khi mở consumer trở lại.

**Điều kiện dừng hoặc đánh giá lại:** backlog dự kiến không thể hoàn tất trước hạn; queue gần mức lưu giữ; xuất hiện job trùng/thiếu; hoặc customer entitlement bị ảnh hưởng. Khi đó cần phối hợp owner nghiệp vụ, có thể giảm producer, ưu tiên job có deadline hoặc xử lý trong quota riêng. Không xóa queue hay ACK sớm để báo số tồn giảm.

Đây là ví dụ **mitigation cục bộ thành công nhưng chưa hoàn tất trách nhiệm phục hồi**: checkout tốt hơn, báo cáo vẫn là hậu quả tồn dư phải có owner và mốc đánh giá.

## 12. Tình huống 4: điều chỉnh retry làm bớt 5xx nhưng tăng trạng thái chưa rõ

Một Payment API timeout khi gọi nhà cung cấp bên ngoài. Đội tăng số attempts để “cứu tỷ lệ thành công”. Sau thay đổi, tỷ lệ HTTP 5xx giảm nhưng xuất hiện nhiều giao dịch có **trạng thái không xác định** và dấu hiệu lệnh thu tiền có thể bị gửi nhiều lần.

**Không** kết luận “retry đã sửa lỗi” dựa trên 5xx. Phải quan sát:

1. Request gốc so với attempts thực tế.
2. Mỗi attempt có **idempotency key** không đổi theo giao dịch hay không.
3. Trạng thái ghi ở nhà cung cấp và trạng thái nội bộ có khớp không.
4. Khả năng client đã timeout trong khi server vẫn hoàn tất tác dụng phụ.
5. Số giao dịch phải đối soát, duplicate charges hoặc refunds cần xử lý.

Nếu có bằng chứng về nguy cơ thu tiền trùng, **ngăn retry mù quáng ngay** và áp dụng quy trình đối soát/giới hạn giao dịch phù hợp, dù error rate cục bộ tạm xấu đi. Không dùng p95 thấp để “bù” cho sai lệch dữ liệu.

### Một hệ quả khác: breaker giúp upstream “xanh” nhưng chặn người dùng

Khi breaker Open, request có thể bị từ chối ngay trước upstream. Lỗi upstream giảm vì upstream không còn nhận traffic, trong khi tỷ lệ người dùng hoàn tất giao dịch giảm. Dashboard phải tách **upstream errors** khỏi **breaker rejections** và đo outcome trên nhu cầu gốc. Đây là trường hợp hệ quả ngoài dự kiến do **cách đo**, không nhất thiết do cấu hình breaker sai.

## 13. Bảo vệ dữ liệu và những bất biến không thể đánh đổi

Trong sự cố, một số tiêu chí phải được xem là **hard guardrails**:

- Không bỏ qua xác thực/ủy quyền hoặc rò rỉ dữ liệu giữa tenant.
- Không xác nhận thanh toán, tạo đơn, giao dịch tồn kho khi chưa có kết quả đáng tin.
- Không để hai writer không được phối hợp cùng ghi vào một tập dữ liệu trong lúc failover.
- Không xóa hay làm mất công việc đã được tiếp nhận theo nghĩa vụ mà không có phương án hợp lệ.
- Không tự khôi phục dữ liệu từ snapshot làm mất những ghi hợp lệ mới hơn mà chưa có kế hoạch phục hồi/đối soát.

Khi một bất biến không thể quan sát trực tiếp, có thể dùng **đối soát, truy vấn trạng thái, logs đáng tin, kiểm tra trên mẫu giao dịch và cảnh báo bất thường**. Tuy vậy, việc thiếu tín hiệu **không chứng minh không có lỗi**. Với tác động có thể không đảo ngược, IC nên chọn phương án bảo vệ an toàn hơn và mời owner dữ liệu/nghiệp vụ.

### Tại sao “rollback” không luôn chữa được tác dụng phụ?

Rollback code hoặc cấu hình chỉ thay đổi **hành vi tương lai**. Nó không tự xóa những giao dịch đã commit, external side effects, message đã ACK hoặc dữ liệu đã bị ghi sai. Nếu một tác động cần **compensating transaction** như hoàn tiền, phải có phê duyệt, bằng chứng, nhật ký và đối soát riêng.

Sau failover writer, đảo DNS về region cũ có thể dẫn đến đọc dữ liệu chưa đồng bộ hoặc split-brain; cần runbook failback chuyên biệt, fencing và xác nhận writer duy nhất. Vì vậy, **quy tắc dừng và hoàn nguyên phải phân biệt hành động đảo được với hành động trạng thái đã đổi không thể đảo đơn giản**.

## 14. Pseudocode: đánh giá thay đổi theo nhiều lớp guardrail

Đoạn Python sau minh họa cách **tổ chức logic ra quyết định**. Nó không phải hệ thống tự động rollback, không tích hợp SDK monitoring và không có ngưỡng production. Mọi số liệu được giả định đã thu thập cùng phạm vi, thời gian và mẫu so sánh phù hợp.

```python
from dataclasses import dataclass

@dataclass
class Observation:
    config_applied: bool
    enough_samples: bool
    original_requests: int
    valid_business_completions: int
    downstream_saturation: float
    duplicate_transactions: int
    oldest_queue_age_seconds: int
    telemetry_reliable: bool


def evaluate_mitigation(before: Observation, after: Observation, policy):
    # Bất biến dữ liệu được ưu tiên trước mọi chỉ số latency.
    if after.duplicate_transactions > 0:
        return "STOP_AND_PROTECT_DATA"

    if not after.telemetry_reliable:
        return "HOLD_AND_RESTORE_VISIBILITY"

    if not after.config_applied:
        return "VERIFY_PROPAGATION"

    if after.downstream_saturation >= policy.downstream_stop_level:
        return "STOP_AND_REASSESS_DOWNSTREAM"

    if after.oldest_queue_age_seconds >= policy.queue_age_stop_level:
        return "REASSESS_BACKLOG_AND_DEADLINE"

    if not after.enough_samples or after.original_requests == 0:
        return "HOLD_AND_COLLECT_EVIDENCE"

    if before.original_requests == 0:
        return "REASSESS_BASELINE"

    before_success = before.valid_business_completions / before.original_requests
    after_success = after.valid_business_completions / after.original_requests

    if after_success < before_success:
        return "STOP_AND_REASSESS_USER_IMPACT"

    return "CONTINUE_OBSERVING_AND_VALIDATE_OTHER_GUARDRAILS"
```

**Giới hạn của ví dụ:**

- `duplicate_transactions > 0` chỉ phù hợp như nguyên tắc minh họa nếu số đếm đó thực sự đại diện cho lỗi không thể chấp nhận; nhiều hệ thống cần xác định mẫu đối soát và phạm vi chính xác.
- So sánh `before_success` và `after_success` không đủ để chứng minh nhân quả khi traffic mix, số request hoặc chu kỳ tải thay đổi.
- Một mức saturation có thể cần quan sát qua cửa sổ, không phải một sample; riêng lỗi dữ liệu nghiêm trọng có thể cần phản ứng ngay.
- Telemetry có độ trễ, mất mẫu hoặc bất đồng bộ; không nên để một đoạn mã chung tự động rollback database, thanh toán hoặc failover.
- Kết quả là **gợi ý điều phối**, quyết định vẫn cần xét rủi ro nghiệp vụ, thông tin hiện có và runbook tổ chức.

## 15. Thiết kế dashboard theo thay đổi, không chỉ theo service

Dashboard ứng cứu nên giúp trả lời *“thay đổi X có tạo hiệu quả Y nhưng gây hệ quả Z hay không?”*.

### Một bố cục quan sát hữu ích

| Vùng dashboard | Mục đích | Gợi ý biểu đồ |
|---|---|---|
| **Change timeline** | Liên kết mốc hành động với thay đổi hệ thống | Annotation từ incident log, config revision, rollout events |
| **User outcomes** | Đo thành công tổng thể trên request gốc | Valid completions, failed/pending/rejected, p95/p99 |
| **Traffic distribution** | Xác minh tải di chuyển tới đâu | RPS theo region/revision/tenant, in-flight/sticky connections |
| **Downstream dependencies** | Phát hiện nghẽn chuyển vị trí | DB pool, query latency, API 429/503, cache miss, quota |
| **State and integrity** | Theo dõi giao dịch và dữ liệu | Replication lag, duplicate/missing, reconciliation backlog |
| **Async debt** | Theo dõi tác động trễ | Queue depth/oldest age, DLQ, worker lag, job deadlines |
| **Resilience mechanisms** | Xem chính cơ chế bảo vệ có gây tác dụng phụ? | Retry attempts, breaker rejects, shedding, fallback usage |

Không cần xây dashboard mới giữa SEV cao nếu tổ chức đã có nguồn quan sát tin cậy; có thể tổng hợp bằng liên kết trong incident channel. Nhưng **thiếu một nhóm metric thiết yếu** phải được ghi nhận làm rủi ro, không suy đoán rằng tác động phụ không xảy ra.

### Lưu ý về khả năng quan sát và chi phí

Tránh ghi nhãn metric bằng transaction ID hoặc user ID gây cardinality quá cao. Dữ liệu cá nhân và chi tiết thanh toán không được đưa vào log/incident công khai. Sử dụng tổng hợp theo loại lỗi, region/tenant class; khi phải đối soát giao dịch cụ thể, dùng kênh và công cụ có quyền phù hợp.

## 16. Mẫu runbook theo dõi hệ quả ngoài dự kiến

Đây là **mẫu ghi quyết định**, không phải cấu hình tự thực thi. Các threshold, thời điểm và owner phải được điền theo SLO, hệ thống và quy trình vận hành thực tế.

```yaml
incident_id: "INC-EXAMPLE-1012"
service: "checkout-platform"
phase: "impact_mitigation"
chapter: "Giảm thiểu tác động"
incident_commander: "IC ca trực"
technical_owner: "On-call Checkout"
monitoring_owner: "On-call SRE hoặc người được IC chỉ định"
communications_owner: "Communications lead"
data_owner: "Owner dữ liệu khi có tác động stateful"
action:
  kind: "Chuyển traffic khỏi revision lỗi"
  target: "checkout-v2 -> checkout-v1"
  scope: "Production, region được xác định"
  previous_state: "Ghi weights/revision trước thao tác"
  desired_state: "Chỉ route request mới tới revision an toàn"
  hypothesis: "Lỗi khu trú ở v2; chuyển về v1 giảm checkout 5xx"
  started_at: "Timestamp có timezone"
expected_effect:
  - "RPS thực tế tới v2 giảm sau propagation"
  - "Tỉ lệ checkout hoàn tất hợp lệ cải thiện"
  - "DB và latency của v1 giữ trong giới hạn"
foreseeable_side_effects:
  - "v1 nhận thêm tải, pool/cold-cache có thể tăng"
  - "Kết nối còn mở ở v2 chưa drain hết"
  - "Background jobs của v2 có thể vẫn chạy"
guardrails:
  business: "Valid completions / original checkout requests"
  user_impact: "Tỉ lệ lỗi, pending, rejected và p95/p99"
  capacity: "DB pool, lock wait, queue, quota và cold miss"
  integrity: "Không thiếu/trùng đơn; không sai giá hoặc quyền"
  scope: "Không tạo lỗi mới ở tenant/region khỏe"
  data: "Replication và writer ownership nếu liên quan"
observations:
  pre_change: "Lưu baseline và phiên bản dashboard/metric query"
  propagation: "Xác minh config -> route thực tế"
  after_change: "Theo dõi user, dependency, data, async debt"
  delayed_checks: "Cửa sổ theo chu kỳ tải, TTL/cache và backlog"
  next_review: "Mốc do IC chốt, cập nhật khi bàn giao ca"
stop_conditions:
  - "Phát hiện sai lệch dữ liệu hoặc giao dịch trùng"
  - "Tải của v1/DB/region đích vượt giới hạn an toàn"
  - "Checkout không cải thiện khi đã đủ mẫu"
  - "Mất telemetry cho guardrail quan trọng"
  - "Lỗi lan sang các nhóm trước đó khỏe"
decision_on_stop:
  - "Ngừng chuyển thêm và chặn nguồn gây hại khi cần"
  - "Xem rollback/traffic split có an toàn ở trạng thái hiện tại không"
  - "Nếu không đảo được, giữ bảo vệ và chuyển phương án khác"
  - "Escalate owner dữ liệu/nghiệp vụ với tác dụng khó đảo ngược"
evidence_log:
  - "Timestamp, người thao tác, config trước/sau"
  - "Metric/traces trước và sau theo cùng phạm vi"
  - "Giả thuyết, hậu quả quan sát và quyết định"
residual_impact:
  - "Lưu lượng v2 còn tồn do kết nối dài"
  - "Phần chức năng suy giảm và job đang xử lý"
restoration:
  - "Xác minh nguyên nhân và sửa"
  - "Đối soát pending/duplicate/missing transactions"
  - "Mở lại traffic hoặc failback theo bậc khi an toàn"
follow_up:
  - "Bổ sung metric và cảnh báo hệ quả bậc hai"
  - "Cập nhật runbook, diễn tập và postmortem không đổ lỗi"
```

Runbook production cần có liên kết tới dashboard, hệ thống log/trace, cấu hình thực, owner và cơ chế rollback cụ thể. Không đưa khóa truy cập hoặc dữ liệu cá nhân vào nhật ký.

## 17. Cách ghi nhật ký quyết định để tránh bỏ sót hệ quả

Một dòng nhật ký có thể gồm **mốc thời gian – thay đổi – kết quả mong đợi – quan sát mới – tác dụng phụ – quyết định**.

Ví dụ minh họa:

| Thời điểm | Thay đổi / quan sát | Quyết định |
|---|---|---|
| 09:15 | IC chốt giảm report concurrency; baseline checkout 5xx cao, DB connections gần trần | Thực hiện, theo dõi checkout và queue age |
| 09:18 | Report DB QPS giảm rõ; cấu hình đã có hiệu lực | Tiếp tục quan sát, chưa tuyên bố khôi phục |
| 09:22 | Checkout completion tăng, p95 giảm; queue backlog tăng | Báo core đang phục hồi, báo cáo suy giảm; đặt mốc review queue |
| 09:28 | Oldest queue age tới gần giới hạn SLA của một nhóm report | IC đánh giá ưu tiên job và capacity an toàn |
| 09:33 | Mở lại một phần consumer trong quota DB; checkout vẫn ổn định | Theo dõi đến khi backlog/commit được đối soát |

Thay vì ghi “Đã fix lúc 09:18”, nhật ký này phân biệt **config đã có hiệu lực**, **người dùng đã cải thiện**, và **hậu quả tồn dư cần tiếp tục xử lý**.

### Khi có nhiều hành động gần nhau

Nếu đội cùng lúc đổi routing, giảm retry, scale worker và tắt tính năng, rất khó quy từng cải thiện/tác dụng phụ cho một thay đổi cụ thể. Khi mức khẩn cấp cho phép, hãy **tách bước, đánh dấu rõ từng hành động và đo sau mỗi bước**. Nếu phải phối hợp nhiều bước khẩn cấp, ghi rõ chúng là **một gói thay đổi**, nêu hạn chế về khả năng suy nguyên nhân, và đừng đưa ra kết luận chắc chắn không có bằng chứng.

## 18. Truyền thông về tác dụng phụ và phần suy giảm còn tồn

Thông báo nên trình bày **tác động tới người dùng và mức độ xác nhận**, không chỉ thông tin kỹ thuật “đã chuyển traffic” hay “đã tăng pod”.

Thông báo khi vừa triển khai:

> “Đội ứng trực đã áp dụng một thay đổi giảm tải cho checkout. Chúng tôi đang kiểm tra tình trạng xử lý đơn hàng, hiệu năng của các dịch vụ phụ thuộc và các giao dịch đang chờ. Chưa xác nhận dịch vụ đã phục hồi; bản cập nhật tiếp theo theo mốc Incident Commander.”

Thông báo khi có hệ quả ngoài dự kiến:

> “Độ trễ của checkout đã cải thiện, nhưng hệ thống báo cáo đang có thời gian xử lý lâu hơn do giới hạn tài nguyên tạm thời. Đội đang theo dõi công việc tồn và thời hạn xử lý, đồng thời duy trì khả năng đặt hàng. Chúng tôi sẽ cập nhật khi chức năng báo cáo được khôi phục đầy đủ.”

Thông báo khi tác dụng phụ buộc đổi phương án:

> “Biện pháp chuyển tải ban đầu đã gây áp lực không mong muốn lên vùng nhận. Đội đã dừng mở rộng thay đổi, đang áp dụng giới hạn bảo vệ và kiểm tra phương án thay thế. Chưa có bằng chứng để tuyên bố khôi phục đầy đủ; thông tin tiếp theo sẽ cập nhật theo mốc của đội ứng trực.”

**Không suy đoán thời hạn khôi phục**, không nói kết quả đã được xác nhận khi còn thiếu metric trọng yếu. Với thanh toán hoặc đơn có trạng thái chưa rõ, hướng dẫn người dùng kiểm tra trạng thái qua kênh tin cậy thay vì bấm thử lại liên tục.

## 19. Đưa hệ quả ngoài dự kiến vào postmortem không đổ lỗi

Postmortem tốt không chỉ hỏi “đâu là root cause ban đầu?” mà còn hỏi:

1. **Biện pháp nào đã được thực hiện và vì sao nó hợp lý tại thời điểm đó?** Lúc ra quyết định có những bằng chứng nào?
2. **Hệ quả bậc hai xuất hiện ở đâu?** Vùng nhận tải, database, queue, tenant khác, dữ liệu, quy trình hỗ trợ?
3. **Tín hiệu nào cho phép phát hiện sớm, tín hiệu nào đã thiếu?** Dashboard có đo throughput hữu ích hay chỉ đo 5xx?
4. **Stop condition/guardrail đã được ghi trước chưa?** Nếu có thì nó có đủ nhạy, đúng phạm vi và có owner không?
5. **Mất bao lâu từ lúc tác dụng phụ xuất hiện đến lúc đội nhận biết và phản ứng?** Có độ trễ telemetry hoặc thông tin bàn giao nào không?
6. **Điều gì có thể cải thiện trước sự cố tiếp theo?** Quota, runbook, mô phỏng tải, hệ thống cảnh báo, kiến trúc, quy trình kiểm thử rollback?

Giữ thái độ **không đổ lỗi cá nhân**: nhiều quyết định được đưa ra với thông tin không đầy đủ và dưới áp lực thời gian. Mục tiêu là thiết kế hệ thống, công cụ và quy trình giúp **nhìn thấy hậu quả sớm hơn, giới hạn phạm vi hơn và phản ứng an toàn hơn**.

### Ví dụ action item có thể kiểm chứng

Thay vì “cẩn thận hơn khi failover”, viết:

> “Bổ sung dashboard hiển thị valid checkout completions theo request gốc, cache miss và DB connection cho cả region nguồn/đích. Trong diễn tập failover với 1 region giảm 50% năng lực, xác nhận guardrail cảnh báo trước khi region đích chạm ngưỡng saturation và runbook chỉ rõ điểm dừng cùng owner.”

Các mức tải, tỷ lệ phần trăm và ngưỡng phải được chọn từ SLO và capacity thực tế; ví dụ chỉ minh họa cách viết tiêu chí nghiệm thu.

## 20. Bài tập tình huống

**Tình huống A — Region nguồn xanh sau khi rút tải.** Region A có 5xx cao. Sau khi chuyển 100% trọng số sang B, dashboard A không còn 5xx. Tuy nhiên B tăng độ trễ, một số client vẫn giữ kết nối với A.

*Gợi ý:* Không kết luận khôi phục từ A. Kiểm tra request/connection thật tại A và B, completed transactions của người dùng, headroom B, cache/database và các kết nối tồn dư; quyết định dừng chuyển thêm hoặc giảm tải tại B nếu vượt guardrail.

**Tình huống B — Thêm replica, CPU giảm nhưng throughput không tăng.** API tăng từ 10 lên 25 pod. CPU mỗi pod giảm; DB connection và lock wait tăng; tỷ lệ hoàn tất checkout giữ nguyên.

*Gợi ý:* Đây là hệ quả khuếch đại điểm nghẽn downstream. Dừng scale, so sánh original request với attempts và connection budget; cân nhắc giới hạn concurrency, drain giảm replica có kiểm soát hoặc cô lập truy vấn.

**Tình huống C — Backlog trông đẹp sau pause.** Consumer báo cáo tạm dừng để cứu database. Vài giờ sau queue length giảm mạnh nhưng tỷ lệ report completed không tăng; DLQ tăng.

*Gợi ý:* Kiểm tra retention, redelivery, chính sách DLQ, ACK và số job thực sự hoàn tất. Queue giảm chưa chứng minh việc đã xử lý; phải đối soát yêu cầu đã nhận, deadline và tình trạng người dùng.

**Tình huống D — 5xx giảm sau khi bật breaker.** Upstream 5xx giảm 90%, nhưng breaker reject 60% request; tỉ lệ đặt hàng hợp lệ giảm.

*Gợi ý:* Đo trên request gốc và phân biệt breaker rejections với lỗi upstream. Nếu không có fallback đúng cho checkout, “cải thiện 5xx upstream” không phải giảm tác động cho người dùng; xem phạm vi breaker, capacity và đường cô lập.

**Tình huống E — Side effect dữ liệu xuất hiện muộn.** Trong đợt retry sau outage, nhiều lệnh tạo hóa đơn timeout rồi được thử lại. Một giờ sau, hệ thống đối soát phát hiện một số hóa đơn trùng.

*Gợi ý:* Đây là vi phạm guardrail dữ liệu cần được ưu tiên. Dừng retry nguy hiểm, tra cứu transaction/idempotency, giữ bằng chứng, mời owner nghiệp vụ và xây kế hoạch bù/đối soát. Rollback code không tự đảo các hóa đơn đã được phát hành.

**Tình huống F — Flag OFF nhưng sự kiện bắt buộc biến mất.** Tắt chức năng điểm thưởng để giảm tải; checkout hồi phục. Sau đó bộ phận nghiệp vụ phát hiện sự kiện dùng để tính quyền lợi bị ngừng xuất hoàn toàn.

*Gợi ý:* Phải phân biệt việc tạm dừng tính/hiển thị điểm thưởng với việc mất sự kiện nguồn. Nếu dữ liệu bắt buộc không được ghi bền vững, cần chặn đường nguy hiểm hoặc khôi phục pipeline thay thế, đối soát các giao dịch thiếu và xem lại ranh giới feature flag.

**Tình huống G — Nhiều thay đổi cùng lúc.** 14:00 đội giảm retry, 14:01 tăng pod, 14:02 dừng worker và 14:03 traffic tự giảm do hết đợt flash sale. Đến 14:05 tỷ lệ lỗi đã thấp.

*Gợi ý:* Không thể quy kết chắc chắn cho một hành động. Ghi timeline, đo hành vi thực của mỗi thay đổi và các yếu tố nhiễu, theo dõi kỳ tải tiếp theo; tránh khôi phục toàn bộ cấu hình đồng thời mà chưa biết bottleneck và guardrails.

## 21. Checklist dùng trong ca trực

**Trước hành động giảm thiểu**

- [ ] Ghi rõ giả thuyết, phạm vi, cấu hình cũ và kết quả mong đợi.
- [ ] Chọn SLI người dùng và metric phụ thuộc, không chỉ số liệu của thành phần bị lỗi.
- [ ] Xác định hệ quả dự báo: tải sẽ đi đâu, dữ liệu/job nào sẽ tồn đọng?
- [ ] Chốt guardrail về tính đúng đắn, bảo mật, capacity và nhóm khách hàng khác.
- [ ] Chọn cửa sổ quan sát, mốc review, người theo dõi và điều kiện dừng.
- [ ] Chuẩn bị phương án an toàn khi rollback không thể thực hiện ngay.

**Ngay sau thay đổi**

- [ ] Xác minh cấu hình được ghi nhận **và hành vi thực tế** đã thay đổi.
- [ ] Đo valid completions trên request gốc, p95/p99, từ chối, pending và retry.
- [ ] Kiểm tra tải ở region/cluster/DB/queue/API **nhận tác động**.
- [ ] Kiểm tra giao dịch trùng/thiếu, dữ liệu cũ, quyền truy cập và việc đang xử lý.
- [ ] Ghi timestamp, biểu đồ/traces và quyết định tiếp tục/dừng/giữ.

**Trong thời gian workaround và khi phục hồi**

- [ ] Theo dõi queue oldest age, TTL, DLQ, replication lag, connection tồn và các hậu quả trễ.
- [ ] So sánh theo region/tenant/client, không để trung bình toàn hệ thống che nhóm vẫn bị lỗi.
- [ ] Dừng/đổi hướng nếu hạ nguồn quá tải, luồng chính không cải thiện hoặc bất biến bị phá.
- [ ] Không hoàn nguyên mù quáng với stateful data hoặc giao dịch đã có tác dụng phụ.
- [ ] Cập nhật mức suy giảm còn tồn, owner, deadline và mốc truyền thông tiếp.
- [ ] Gỡ workaround có kiểm soát, đối soát công việc tồn, cập nhật postmortem/runbook/diễn tập.

## Ghi nhớ

**Hành động giảm thiểu chỉ được coi là hiệu quả khi nó giảm tác động cho người dùng mà không tạo hậu quả không chấp nhận được ở nơi khác.** Luôn quan sát chuỗi **cấu hình → hành vi thực → kết quả nghiệp vụ → phụ thuộc → dữ liệu → tác động trễ**. Một chỉ số cục bộ cải thiện có thể che việc điểm nghẽn đã chuyển vùng, queue sắp hết hạn hoặc dữ liệu đang bị ghi sai.

Trong Incident Command, hãy đánh dấu từng thay đổi, đo trên mẫu số đúng, chốt điều kiện dừng, giữ khả năng quan sát lâu đủ với loại lỗi và truyền thông rõ phần chức năng còn suy giảm. Sau sự cố, biến những hệ quả ngoài dự kiến thành cảnh báo, guardrail, bài kiểm thử và runbook tốt hơn thông qua postmortem không đổ lỗi và diễn tập ứng phó.
