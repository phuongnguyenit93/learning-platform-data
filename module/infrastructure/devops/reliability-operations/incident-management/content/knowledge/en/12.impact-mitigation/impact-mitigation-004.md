# Cô lập thành phần lỗi và giới hạn phạm vi ảnh hưởng

Khi một thành phần của hệ thống gặp lỗi, mục tiêu ứng cứu không chỉ là làm thành phần đó hoạt động trở lại mà còn phải **ngăn lỗi lan sang những phần còn khỏe**. Một dịch vụ gợi ý sản phẩm ngừng đáp ứng không nên khiến thanh toán ngừng hoạt động; một hàng đợi chứa thông điệp lỗi không nên làm toàn bộ worker không xử lý được; một vùng hạ tầng bất ổn không nên kéo sập các vùng còn lại.

Trong chương **Giảm thiểu tác động** của module `DEVOPS_INCIDENT_MANAGEMENT`, kỹ năng cô lập là một phần của chu trình từ phát hiện, đánh giá mức độ nghiêm trọng và Incident Command đến giảm thiểu, xác nhận khôi phục, truyền thông, điều tra và cải tiến runbook. Đội ứng trực cần hành động trong lúc nguyên nhân gốc có thể chưa được làm rõ. **Cô lập đúng giúp giới hạn thiệt hại; cô lập sai có thể đẩy sự cố sang nơi khác hoặc làm mất dữ liệu.**

Sau bài học, người học có thể:

1. Giải thích *blast radius*, *failure domain*, cô lập, suy giảm có kiểm soát và khôi phục.
2. Xác định ranh giới lỗi dựa trên luồng yêu cầu, phụ thuộc, tài nguyên dùng chung và trạng thái dữ liệu.
3. Chọn biện pháp phù hợp: tách lưu lượng, loại instance khỏi tuyến, bulkhead, circuit breaker, rate limit, tạm dừng consumer, cô lập vùng hoặc tenant.
4. Chuẩn bị ngưỡng an toàn, kế hoạch quay lui, điều kiện xác minh và truyền thông trong Incident Command.
5. Mở lại đường xử lý từng bước sau khi đã khống chế sự cố, đồng thời theo dõi rủi ro tái phát.

## 1. Ba khái niệm cốt lõi

### Blast radius — phạm vi chịu ảnh hưởng

*Blast radius* là tập người dùng, giao dịch, chức năng, dịch vụ hoặc vùng hệ thống chịu hậu quả trực tiếp hay gián tiếp từ một sự cố. Trong vận hành, không nên đo nó bằng một con số đơn giản duy nhất: **5% người dùng bị thanh toán trùng** có thể nghiêm trọng hơn **50% người dùng không thấy ảnh minh họa**.

Ví dụ, một lỗi trong dịch vụ đề xuất sản phẩm có thể lan theo chuỗi:

```mermaid
flowchart LR
    A["Recommendation API chậm"] --> B["Request chờ và retry"]
    B --> C["Cạn connection/thread pool dùng chung"]
    C --> D["Product API chậm"]
    C --> E["Checkout API chậm"]
    D --> F["Người dùng không xem được sản phẩm"]
    E --> G["Người dùng không hoàn tất thanh toán"]
```

Thành phần lỗi ban đầu chỉ là recommendation; **phạm vi ảnh hưởng thực tế** lại bao gồm cả product và checkout vì có tài nguyên dùng chung. Nếu chỉ restart recommendation mà không giải quyết các request chờ và vòng retry, lỗi có thể nhanh chóng quay lại.

### Failure domain — ranh giới mà lỗi có thể lan truyền

*Failure domain* là một phần hệ thống có khả năng cùng thất bại do chia sẻ phụ thuộc hoặc tài nguyên. Nó có thể là:

- Một instance/pod dùng cùng process và bộ nhớ.
- Một nhóm worker dùng chung connection pool hoặc hàng đợi.
- Một tenant có dữ liệu hoặc workload bất thường.
- Một shard/partition, node database hoặc cụm cache.
- Một availability zone, region hoặc nhà cung cấp hạ tầng.
- Nhiều dịch vụ dùng cùng DNS, cơ sở dữ liệu, giới hạn API hoặc hệ thống xác thực.

**Đặt tên thành phần theo sơ đồ kiến trúc không đủ để xác định failure domain.** Hai microservice triển khai độc lập vẫn có thể cùng hỏng nếu dùng một database đang quá tải. Ngược lại, cùng một dịch vụ có thể được chia thành nhiều *cell* để lỗi của một nhóm người dùng không lan sang nhóm khác.

### Containment, degraded service và recovery

| Trạng thái | Ý nghĩa | Bằng chứng điển hình |
|---|---|---|
| **Containment — đã khoanh vùng** | Đường lan truyền lỗi được chặn hoặc thu hẹp; thành phần lỗi có thể vẫn hỏng | Lời gọi sang phụ thuộc lỗi giảm, tài nguyên dùng chung ổn định, nhóm không bị ảnh hưởng tiếp tục phục vụ |
| **Degraded service — dịch vụ suy giảm có chủ đích** | Một chức năng bị tắt/giới hạn để bảo vệ chức năng ưu tiên cao hơn | Gợi ý bị tắt nhưng đặt hàng hoạt động; báo cáo chạy chậm nhưng giao dịch chính ổn định |
| **Recovery — khôi phục** | Dịch vụ và dữ liệu trở về trạng thái chấp nhận được theo mục tiêu vận hành | Luồng chính thành công, tồn đọng được xử lý hoặc có kế hoạch kiểm soát, metric ổn định |
| **Permanent fix — sửa lỗi lâu dài** | Cơ chế lỗi và yếu tố góp phần đã được xử lý/kiểm soát, thay đổi đã kiểm chứng | Bản sửa qua thử nghiệm, rollout, quan sát; biện pháp tình thế được gỡ khi an toàn |

**Khoanh vùng thành công không đồng nghĩa toàn bộ sự cố đã kết thúc.** Có thể ngăn một vùng lỗi làm hỏng vùng khác nhưng người dùng ở vùng đó vẫn chịu gián đoạn; cần công bố tác động còn lại và tiếp tục khôi phục.

## 2. Tìm ranh giới cô lập bằng bản đồ tác động và phụ thuộc

Trước khi thay đổi routing hoặc tắt thành phần, cần trả lời:

1. **Ai đang bị ảnh hưởng?** Tenant, vùng, chức năng, phiên bản client, endpoint, loại công việc nền nào có lỗi?
2. **Thành phần nào phát lỗi đầu tiên, thành phần nào chỉ là nạn nhân?** Xem log, trace, các metric độ trễ, tỉ lệ lỗi, saturation và thời điểm thay đổi.
3. **Những gì được dùng chung?** CPU, RAM, thread pool, connection pool, queue, network, cache, database, token API, quota và khu vực hạ tầng.
4. **Lỗi truyền qua cơ chế nào?** Chờ đồng bộ, retry không giới hạn, queue backlog, deadlock, resource exhaustion, dữ liệu lỗi, cache poisoning, traffic failover.
5. **Đường cắt an toàn nằm ở đâu?** Có thể bỏ qua tính năng tùy chọn, dừng xử lý một loại tác vụ, từ chối sớm ở ingress hoặc chuyển một tenant mà không phá trạng thái không?

Một bảng nhanh trong incident channel giúp thống nhất giả thuyết:

| Phần hệ thống | Tình trạng | Phụ thuộc liên quan | Dấu hiệu | Có thể cô lập? |
|---|---|---|---|---|
| Recommendation | Timeout cao | Cache và downstream model API | 40% request vượt ngưỡng độ trễ | Có thể ngừng gọi nếu chỉ là chức năng phụ |
| Product | p95 tăng | Recommendation đồng bộ | Request chờ nhiều, backlog tăng | Có thể cho phép fallback không gợi ý |
| Checkout | Lỗi kết nối tăng | Dùng chung pool với Product | Pool cạn, giao dịch thất bại | Phải bảo vệ bằng tài nguyên độc lập hoặc giới hạn tải |
| Database | CPU và kết nối gần trần | Nhiều service dùng chung | Query chậm, mở connection tăng | Không tùy tiện chuyển/khởi động lại khi chưa đánh giá toàn bộ người dùng |

Các số liệu trong bảng chỉ để minh họa. **Xác định nguyên nhân cần bằng chứng**; việc Recommendation và Checkout chậm cùng lúc chưa đủ chứng minh đường truyền lỗi nếu chưa kiểm tra phụ thuộc hoặc tài nguyên chung.

### Đo phạm vi bằng các lát cắt có ý nghĩa

Chỉ số toàn cục thường che khuất nhóm bị ảnh hưởng nghiêm trọng. Nên chia theo **region, availability zone, tenant, API, phiên bản triển khai và loại giao dịch**; đồng thời giữ mức cardinality hợp lý để tránh làm nghẽn chính hệ thống quan sát. Đối với mỗi lát cắt, quan tâm cả:

- **Tác động người dùng:** tỉ lệ hoàn tất giao dịch, lỗi, độ trễ, số phiên bị ảnh hưởng.
- **Ranh giới tài nguyên:** mức dùng pool, queue depth/age, số yêu cầu đang xử lý, tỷ lệ retry và lỗi của downstream.
- **Tính đúng đắn:** giao dịch ghi trùng, thiếu, thay đổi thứ tự, trạng thái chưa rõ.
- **Độ lan rộng:** số cell/tenant/vùng mới xuất hiện lỗi theo thời gian.

Trong sự cố đang phát triển, IC cần cập nhật nhận định *blast radius* khi bằng chứng mới xuất hiện. Không nên giữ mức tác động ban đầu nếu lỗi đã lan sang luồng quan trọng hơn.

## 3. Những biện pháp cô lập phổ biến

| Kỹ thuật | Cắt đường lan truyền nào? | Khi phù hợp | Rủi ro và điều kiện cần |
|---|---|---|---|
| **Loại endpoint lỗi khỏi load balancer / traffic drain** | Ngừng đưa request mới vào instance lỗi | Một nhóm instance không khỏe, bản phát hành lỗi khu trú | Kiểm tra sức chứa nhóm còn lại, session, request đang xử lý, readiness và khả năng drain |
| **Feature flag / kill switch** | Không gọi nhánh tính năng gây hại | Tính năng tùy chọn có đường OFF đã kiểm thử | Frontend OFF chưa chắc backend/job đã dừng; dữ liệu sinh trước đó không tự hoàn tác |
| **Circuit breaker** | Ngừng gọi phụ thuộc đang thất bại liên tục | Đồng bộ phụ thuộc có lỗi/timeout, hỗ trợ fallback an toàn | Cần ngưỡng, thời gian mở, thử hồi phục và tránh bật/tắt dao động |
| **Timeout, retry budget, backpressure** | Tránh request mắc kẹt hoặc retry làm tải tăng cấp số | Độ trễ downstream và số request chờ tăng | Timeout quá ngắn tạo lỗi giả; retry thao tác ghi có thể trùng nếu thiếu idempotency |
| **Bulkhead / pool và quota riêng** | Không cho một chức năng hoặc tenant ăn hết tài nguyên chung | Tranh chấp connection/thread/concurrency | Phải xác định tổng quota phù hợp và nguy cơ nghẽn phần dùng chung |
| **Rate limit / load shedding** | Từ chối sớm yêu cầu vượt năng lực hệ thống | Tải đột biến hoặc phụ thuộc không chịu nổi | Có thể từ chối người dùng hợp lệ; client retry có thể làm nặng hơn |
| **Pause consumer / cô lập partition** | Dừng tác vụ gây lỗi hoặc dữ liệu đầu vào độc hại | Poison message, một loại job, một queue quá tải | Backlog tăng, TTL hết hạn, nguy cơ mất/nhân đôi tác vụ khi chạy lại |
| **Cell/tenant/shard isolation** | Giữ lỗi khu trú trong một nhóm dữ liệu và tài nguyên | Kiến trúc có phân vùng thực và kiểm soát routing | Tài nguyên dùng chung, ánh xạ tenant và cân bằng tải có thể phá ranh giới |
| **Zone/region failover** | Tránh hạ tầng không khả dụng | Vùng dự phòng có sức chứa và trạng thái dữ liệu đã xác minh | Replication lag, split-brain, session, DNS và tăng tải vùng nhận |

Các kỹ thuật này có thể phối hợp. Ví dụ dùng circuit breaker để giảm lời gọi tới phụ thuộc lỗi, đồng thời giới hạn concurrency để không làm cạn tài nguyên còn lại. Nhưng nhiều thay đổi cùng lúc khiến khó kết luận biện pháp nào có hiệu quả; cần **điều phối và ghi mốc thời gian**.

## 4. Cô lập bằng timeout, circuit breaker và bulkhead

### Timeout: giải phóng tài nguyên đang chờ

Khi gọi một phụ thuộc, yêu cầu cần **giới hạn thời gian chờ** phù hợp với ngân sách độ trễ của luồng người dùng. Nếu các yêu cầu chờ vô thời hạn, thread, connection hoặc slot xử lý có thể bị giữ lại ngay cả khi máy chủ chính không lỗi.

Giới hạn thời gian cần xét:

- **Connect timeout:** thời gian thiết lập kết nối.
- **Request/response timeout:** thời gian chờ kết quả; hiểu rõ timeout của cả client, proxy và server.
- **End-to-end deadline:** tổng ngân sách còn lại qua nhiều hop, thay vì mỗi hop tự chờ tối đa một khoảng dài.

Hết thời gian ở client **không bảo đảm** tác vụ phía server đã bị hủy. Với giao dịch có tác dụng phụ, cần cơ chế truy vấn trạng thái, idempotency và xử lý các kết quả không xác định trước khi retry.

### Circuit breaker: ngừng gọi một đường đang hỏng

Một *circuit breaker* có các trạng thái khái niệm:

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Lỗi/timeout vượt ngưỡng trong cửa sổ quan sát
    Open --> HalfOpen: Hết thời gian chờ thăm dò
    HalfOpen --> Closed: Thử giới hạn thành công và ổn định
    HalfOpen --> Open: Thử thất bại
```

- **Closed:** cho phép lời gọi bình thường, đo tỷ lệ lỗi và độ trễ.
- **Open:** từ chối/đi fallback sớm, tránh làm phụ thuộc quá tải và giải phóng slot chờ.
- **Half-open:** gửi số ít yêu cầu thăm dò có giới hạn để kiểm tra phục hồi.

Ngưỡng mở nên dựa trên lượng mẫu phù hợp và tính chất lỗi; không cấu hình kiểu “một request lỗi thì cắt toàn bộ” nếu điều đó gây dao động. Khi phụ thuộc khỏe lại, tăng lưu lượng từ từ để tránh dồn tải đột biến.

### Bulkhead: giới hạn tài nguyên bị một đường lỗi chiếm

*Bulkhead* mượn ý tưởng các khoang kín trên tàu: nước vào một khoang không làm chìm toàn bộ. Trong dịch vụ, đó có thể là pool riêng, giới hạn số request đồng thời, hàng đợi tách biệt hoặc quota theo tenant/tính năng.

Ví dụ giả định: một API sản phẩm có tổng 100 slot xử lý; nếu toàn bộ cùng dùng chung, 100 lời gọi recommendation bị treo sẽ chặn luôn checkout. Tách ngân sách, chẳng hạn tối đa 15 slot cho recommendation và dành phần còn lại cho đường cốt lõi, có thể giới hạn mức lan truyền. **Các con số chỉ minh họa**: phải kiểm thử theo năng lực thật của process, database và downstream; “dành” slot ứng dụng cũng không đủ nếu cả hai vẫn dùng chung pool database đã cạn.

### Mã giả kết hợp các lớp bảo vệ

Đoạn dưới mô tả nguyên tắc cho một **tính năng chỉ đọc, không thiết yếu**. `try_acquire`, `breaker` và `metrics` là các thành phần giả định; đây không phải mã dùng trực tiếp cho hệ thống sản xuất.

```python
async def product_response(request):
    product = await catalog.get(request.product_id)
    recommendations = []

    # Nhánh tùy chọn không được tiêu hết thời gian hoặc concurrency.
    if feature_flag("recommendations_enabled") and breaker.allows_request():
        slot = await recommendation_budget.try_acquire(timeout_ms=5)
        if slot is not None:
            try:
                recommendations = await recommender.get(
                    product.id,
                    timeout_ms=100,  # Ví dụ; cần phù hợp latency budget thật.
                )
                breaker.record_success()
            except (TimeoutError, RecommendationUnavailable):
                breaker.record_failure()
                metrics.increment("recommendation_fallback")
            finally:
                slot.release()
        else:
            metrics.increment("recommendation_bulkhead_rejected")

    # Product vẫn trả về, kể cả khi gợi ý không khả dụng.
    return {"product": product, "recommendations": recommendations}
```

Đây chỉ là **mẫu tư duy**. Logic production phải xử lý cancellation, giới hạn request toàn tuyến, định nghĩa chính xác lỗi nào được fallback, số mẫu cho breaker, an toàn concurrency, tracing và hành vi khi flag service không khả dụng. **Không** áp dụng kiểu “nuốt lỗi và trả thành công” cho thanh toán, phân quyền hoặc một thao tác bắt buộc thành công mới được xác nhận với người dùng.

## 5. Cô lập ở tầng routing và hạ tầng

Khi một số instance hoặc một zone không khỏe, có thể tạm ngừng điều phối yêu cầu mới tới chúng. Tuy nhiên:

1. **Xác nhận lỗi có thật ở nhóm đích.** Nếu upstream shared database đang hỏng, chuyển toàn bộ lưu lượng sang instance khỏe về mặt HTTP có thể không khắc phục được gì.
2. **Kiểm tra sức chứa nơi nhận.** Một nhóm instance từng chịu 50% tải có thể không xử lý nổi 100% tải sau cô lập.
3. **Tách request mới khỏi request đang xử lý.** *Drain* cho phép các request hiện hữu hoàn thành khi có thể; với WebSocket, stream hoặc job dài, cần kế hoạch đóng/di chuyển có kiểm soát.
4. **Xét state/session và dữ liệu.** Sticky session, cache cục bộ, khóa phân tán hoặc ghi dữ liệu có thể ảnh hưởng tới việc chuyển đường.
5. **Theo dõi vòng lặp health check.** Probe quá nhạy có thể khiến instance bị đưa ra/vào tuyến liên tục, gây thêm tải khởi động.

### Cô lập theo cell, tenant và vùng

*Cell-based architecture* chia hệ thống thành các đơn vị tương đối độc lập, thường gồm tài nguyên, dữ liệu hoặc quota dành riêng cho một tập người dùng. Khi một cell hỏng, chỉ nhóm gắn với cell đó bị ảnh hưởng **nếu các phụ thuộc quan trọng thật sự được tách**.

```mermaid
flowchart TD
    U["Ingress / Traffic Router"] --> C1["Cell A: tenant nhóm A"]
    U --> C2["Cell B: tenant nhóm B"]
    U --> C3["Cell C: tenant nhóm C"]
    C1 --> D1[("DB / quota A")]
    C2 --> D2[("DB / quota B")]
    C3 --> D3[("DB / quota C")]
    X["Lỗi Cell B"] -.-> C2
```

Sơ đồ là kiến trúc lý tưởng hóa: nếu ba cell vẫn dùng chung một database ghi, một hệ thống cấu hình hoặc quota cloud nhỏ, lỗi tại tài nguyên chung vẫn có thể ảnh hưởng cả ba. Đội ứng trực cần hiểu **failure domain thực tế**, không suy rằng có ba deployment thì đã cô lập hoàn toàn.

Khi chuyển tenant hoặc vùng, phải xem xét **định tuyến ổn định, dữ liệu và tính nhất quán, quyền truy cập, năng lực đích và khả năng quay lui**. Đặc biệt với cơ sở dữ liệu có ghi, không tự chuyển sang một bản sao đọc hoặc cho hai nơi cùng ghi nếu chưa có thiết kế tránh *split-brain*. Quyết định failover cần theo runbook đã kiểm thử, chú ý mục tiêu RTO/RPO thực tế.

## 6. Cô lập trong hệ thống hàng đợi và xử lý bất đồng bộ

Một thông điệp lỗi (*poison message*) có thể khiến worker thất bại và retry liên tục, chiếm hết tài nguyên, làm các tác vụ hợp lệ không được xử lý. Cô lập ở hệ thống queue cần cân bằng **ngăn tác động lan rộng** với **bảo toàn công việc tồn**.

Các cách phổ biến:

- **Tạm dừng một consumer group hoặc một loại job:** khi lỗi gắn với nhánh xử lý cụ thể, giữ lại message để điều tra. Cần biết producer có tiếp tục đẩy vào queue không và tốc độ backlog đang tăng.
- **Giới hạn concurrency hoặc tốc độ tiêu thụ:** giảm tải lên database và API hạ nguồn mà không xóa công việc.
- **Chuyển thông điệp lỗi sang dead-letter queue/quarantine:** chỉ theo quy tắc retry và tiêu chí được kiểm chứng; giữ payload/metadata cần thiết, bảo vệ dữ liệu nhạy cảm và có đường replay an toàn.
- **Cô lập partition/shard gặp lỗi:** khả thi khi hệ thống bảo đảm partition khác tiếp tục hoạt động; vẫn phải đánh giá thứ tự và khóa phân vùng.
- **Áp dụng backpressure cho nguồn phát:** tránh queue đầy, hết hạn lưu giữ, tăng chi phí hoặc làm nghẽn consumer khác.

**Tuyệt đối không xem “clear queue” như thao tác giảm thiểu mặc định.** Nó có thể làm mất yêu cầu hợp lệ, làm hỏng thứ tự hoặc khiến các giao dịch chưa hoàn thành không thể đối soát. Khi replay, xác minh **idempotency, at-least-once delivery, thứ tự và trạng thái phụ thuộc**, vì xử lý lại có thể tạo tác dụng phụ trùng.

### Tín hiệu cần quan sát

| Chỉ số | Điều cần kết luận |
|---|---|
| Backlog depth và **tuổi message lâu nhất** | Công việc có đang tích tụ và sắp hết hạn không? |
| Tốc độ enqueue/dequeue | Hệ thống có thể tiêu backlog trước giới hạn lưu giữ/SLO không? |
| Retry rate, DLQ rate | Có vòng lặp lỗi hoặc poison message không? |
| Lỗi downstream và concurrency | Consumer có đang đẩy quá nhiều request vào thành phần yếu? |
| Tỉ lệ xử lý thành công và tính đúng đắn | Số tác vụ hoàn thành có đúng nghiệp vụ, không trùng/thiếu không? |

“Queue giảm” không luôn là dấu hiệu tốt: queue có thể giảm vì message bị xóa hoặc chuyển DLQ hàng loạt. Cần kiểm tra kết quả nghiệp vụ, số lượng được thừa nhận và khả năng replay.

## 7. Điều phối cô lập trong Incident Command

Một quy trình ứng cứu thực tế nên làm rõ người quyết định, phạm vi thay đổi, tác dụng phụ và bằng chứng cần kiểm tra.

```mermaid
flowchart TD
    A["Cảnh báo và xác minh tác động"] --> B["Phân nhóm lỗi, phác bản đồ phụ thuộc"]
    B --> C["Chọn điểm cô lập nhỏ nhất đủ hiệu quả"]
    C --> D{"Rủi ro dữ liệu và năng lực đích chấp nhận được?"}
    D -->|Chưa rõ / Không| E["Bổ sung kiểm tra, cô lập an toàn hơn hoặc escalation"]
    E --> C
    D -->|Có| F["IC chốt owner, phạm vi, ngưỡng dừng, cách quay lui"]
    F --> G["Thực hiện thay đổi có ghi nhật ký"]
    G --> H["Đo lỗi, tài nguyên, dữ liệu và vùng còn khỏe"]
    H --> I{"Lỗi đã được khoanh và không phát sinh hậu quả mới?"}
    I -->|Không| J["Dừng/hoàn tác khi an toàn, đổi phương án"]
    J --> C
    I -->|Có| K["Duy trì quan sát và cập nhật truyền thông"]
    K --> L["Khôi phục dần, kiểm tra backlog, sửa lỗi lâu dài"]
```

### Bước 1 — Đánh giá và phân cấp mức nghiêm trọng

Xác định ảnh hưởng hiện tại và xu hướng lan truyền: tỷ lệ giao dịch lỗi, số người dùng, nguy cơ sai dữ liệu, doanh thu hoặc nghĩa vụ vận hành, độ kéo dài. Dùng thang SEV của tổ chức. Nếu nghiêm trọng mà dữ kiện chưa đầy đủ, cần nêu giả thuyết và thời điểm xem xét lại thay vì trì hoãn mọi hành động.

### Bước 2 — Chọn một điểm cô lập có bằng chứng

Ưu tiên vị trí làm giảm đường lan truyền **mà không làm hại luồng cốt lõi**: ví dụ ngừng gọi dịch vụ phụ trước khi đề xuất chuyển cả vùng. Với thành phần có tác dụng phụ như thanh toán, việc chặn ghi có chủ đích có thể an toàn hơn phục vụ sai, nhưng phải phối hợp với nghiệp vụ và quy trình đối soát.

Đối với mỗi phương án, hỏi:

- Đường lỗi nào bị cắt và có còn đường khác gây tải không?
- Bao nhiêu người dùng/tenant bị ảnh hưởng **do chính thao tác cô lập**?
- Lưu lượng hoặc công việc được chuyển đi đâu? Nơi nhận có đủ tài nguyên không?
- Thay đổi có thể hoàn tác không? Hậu quả dữ liệu có đảo ngược được không?
- Mốc nào xác nhận thành công và ngưỡng nào buộc dừng?

### Bước 3 — Giao vai trò và ghi kế hoạch

**Incident Commander** giữ bức tranh tổng thể, quyết định ưu tiên, giải quyết xung đột và đặt mốc cập nhật. **Technical lead/on-call** xác nhận phụ thuộc, đánh giá khả năng đảo ngược và thực hiện thao tác. **Communications lead** thông báo chức năng/vùng đang suy giảm và cập nhật mức khôi phục. Khi có nguy cơ ghi sai hoặc mất dữ liệu, huy động người chịu trách nhiệm dữ liệu và nghiệp vụ; nếu liên quan sự cố an ninh, phối hợp nhóm bảo mật theo quy trình riêng.

Không để nhiều người tự thay đổi routing, replica, flag hoặc queue đồng thời nếu chưa có điều phối. Mỗi hành động cần ghi thời gian, owner, trạng thái ban đầu và kỳ vọng quan sát để có thể xác minh và hoàn tác.

### Bước 4 — Thực hiện có giới hạn và quan sát

Nếu có thể, bắt đầu bằng phạm vi nhỏ hoặc biện pháp rủi ro thấp, quan sát trước khi mở rộng. Tuy nhiên, khi dữ liệu đang bị phá hỏng, **ngăn nguồn gây hại ngay ở phạm vi đủ lớn** có thể cần thiết; canary nhỏ không thể bảo vệ những người dùng đang bị ghi sai.

Theo dõi cả:

1. **Đường bị chặn:** lượng gọi tới thành phần lỗi, connection chờ, retry, số job lỗi.
2. **Đường được bảo vệ:** giao dịch chính, độ trễ/tỉ lệ lỗi, tài nguyên dùng chung.
3. **Nơi nhận tải:** CPU, memory, DB connection, quota, hàng đợi, khả năng đáp ứng.
4. **Hậu quả tồn dư:** công việc chưa hoàn tất, dữ liệu sai/thiếu/trùng, session và request đang xử lý.

Nếu người dùng chính chưa phục hồi hoặc tải chuyển sang nơi khác gây lỗi mới, xem lại giả thuyết và chuyển phương án. **Giảm một metric không đủ nếu blast radius đã tăng.**

### Bước 5 — Bàn giao và phục hồi theo giai đoạn

Sau khi đã khoanh vùng, ghi rõ phần dịch vụ **vẫn** bị hạn chế. Khi thành phần lỗi phục hồi hoặc đã có bản sửa, tái kích hoạt theo bước nhỏ, kiểm tra tải và tính đúng đắn giữa các bước; chủ động xử lý backlog. Chỉ gỡ biện pháp cô lập khi nguy cơ tái phát được kiểm soát và các hệ thống hạ nguồn đủ sức chịu tải.

## 8. Tình huống xuyên suốt: recommendation làm nghẽn checkout

Giả sử hệ thống bán hàng có Product API, Checkout API và Recommendation API. Một bản phát hành mới làm Recommendation trả lời chậm. Product đợi Recommendation đồng bộ; Product và Checkout lại chia sẻ một pool kết nối đến cơ sở dữ liệu. Khi retry tăng, nhiều request chờ giữ kết nối quá lâu, Checkout bắt đầu trả 5xx.

Số liệu dưới đây **chỉ để học cách suy luận**, không phải ngưỡng vận hành mặc định.

| Mốc | Dữ kiện quan sát | Quyết định |
|---|---|---|
| 11:02 | Recommendation p95 ~6 giây; Product p95 ~4 giây; Checkout 5xx tăng lên 9% | IC mở sự cố, phân công kiểm tra trace và tài nguyên dùng chung |
| 11:06 | Trace cho thấy Product chờ Recommendation; pool DB gần giới hạn; retry đến Recommendation tăng | Giả thuyết lỗi lan từ chức năng phụ sang chức năng cốt lõi qua tài nguyên chung |
| 11:09 | Nhánh OFF của gợi ý đã được kiểm thử; đội kỹ thuật tắt feature flag để backend bỏ qua Recommendation | Cô lập nhanh đường gọi gây chờ; ghi trạng thái cũ và người thực hiện |
| 11:11 | Lưu lượng gọi Recommendation giảm mạnh, nhưng pool DB còn sát giới hạn vì request cũ chưa kết thúc | Tiếp tục theo dõi in-flight, giới hạn concurrency an toàn và kiểm tra timeout |
| 11:16 | Checkout 5xx giảm còn 0,4%; p95 gần mức nền; Product trả về không kèm gợi ý | Xác minh luồng cốt lõi đã phục hồi **có suy giảm tính năng phụ** |
| Sau ổn định | Đối soát đơn đang treo, số retry và trạng thái giao dịch; không có ghi trùng theo kết quả kiểm tra | Giảm nguy cơ còn sót, tiếp tục theo dõi qua ca trực |
| Sau điều tra | Nhóm sửa timeout, retry budget, pool isolation và bổ sung test tải; bật lại bằng canary | Xử lý cơ chế lan truyền và cải thiện runbook |

### Vì sao không chỉ tăng số instance?

Tăng Product/Checkout replica có thể khiến hệ thống mở **nhiều kết nối DB hơn**, trong khi lỗi lan truyền chưa được chặn. Nếu cùng dùng quota hoặc database đã cạn, thêm instance thậm chí làm nặng thêm tình hình. Cô lập **lời gọi không thiết yếu** và **ngân sách tài nguyên** xử lý trực tiếp cơ chế lan truyền hơn; vẫn cần đo trước/sau và tính đến tài nguyên hạ nguồn.

### Vì sao không chỉ khởi động lại Recommendation?

Restart có thể xóa một trạng thái treo nhưng không sửa timeout hoặc retry storm, và có thể làm mất dấu vết điều tra. Nếu yêu cầu mới lại đổ tới, hệ thống nhanh chóng quay về trạng thái quá tải. Trong một số trường hợp restart là biện pháp tạm thời hợp lý, nhưng không nên coi là đã cô lập nếu đường truyền lỗi vẫn mở.

### Kết quả còn lại cần công bố

Đội có thể báo “checkout đã hồi phục, tính năng gợi ý tạm thời bị vô hiệu hóa; tiếp tục kiểm tra giao dịch tồn và theo dõi độ ổn định”. Chưa nên nói “toàn bộ dịch vụ đã khắc phục triệt để” vì Recommendation vẫn hỏng và giới hạn tài nguyên còn là biện pháp tạm thời.

## 9. Tình huống đặc biệt: cô lập thành phần có dữ liệu trạng thái

Không thể bê nguyên cách cô lập dịch vụ stateless sang cơ sở dữ liệu hoặc hệ thống giao dịch.

### Database shard lỗi

Nếu một shard chứa giao dịch của một nhóm tenant bị lỗi, từ chối **có chủ đích** yêu cầu ghi vào shard đó có thể ngăn ghi sai. Tuy nhiên, chuyển tenant sang shard khác cần bảo đảm dữ liệu đã được sao chép đầy đủ, ánh xạ khóa định tuyến chính xác, tính nhất quán và **chỉ có một nguồn ghi được quyền hoạt động**. Không được chuyển dữ liệu/đổi ownership tùy tiện trong sự cố vì có nguy cơ split-brain hoặc mất ghi hợp lệ.

### Nhà cung cấp thanh toán bất ổn

Có thể tạm giới hạn các thao tác gọi nhà cung cấp đang lỗi, hoặc chuyển sang nhà cung cấp dự phòng **đã kiểm thử với trạng thái giao dịch**. Nhưng một timeout không chứng minh thanh toán thất bại: yêu cầu có thể đã được xử lý. Cần idempotency key, truy vấn trạng thái và đối soát trước khi thử lại hoặc failover; nếu không, cô lập một phụ thuộc có thể tạo **giao dịch trùng**.

### Một tenant phát lưu lượng bất thường

Áp dụng quota hoặc rate limit theo tenant có thể bảo vệ các tenant khác nếu chung pool. Tuy nhiên, cần đánh giá quota có thật sự cô lập downstream hay chỉ chuyển lỗi sang một tài nguyên chia sẻ khác. Tránh khóa nhầm toàn bộ khách hàng do chỉ số tổng hợp sai; cần có tiêu chí dừng và kênh truyền thông phù hợp.

## 10. Mẫu runbook cô lập thành phần lỗi

Đây là **bản ghi minh họa** cho người trực, không phải cấu hình tự thực thi. Thông số giới hạn thực tế cần dựa trên tải, năng lực và yêu cầu nghiệp vụ của hệ thống.

```yaml
incident_id: "INC-EXAMPLE-204"
service: "product-and-checkout"
action: "isolate_optional_dependency"
suspected_component: "recommendation-api"
observed_impact:
  - "Product p95 tăng và Checkout 5xx tăng"
  - "Pool DB dùng chung gần cạn, retry tăng"
failure_boundary:
  entrypoint: "Product API -> Recommendation API"
  shared_resources: "DB connection pool và request concurrency"
decision:
  owner: "Incident Commander"
  technical_owner: "On-call Product/Checkout"
  communications_owner: "Communications lead"
  rationale: "Bỏ lời gọi tùy chọn để bảo vệ checkout"
  scope: "Production - toàn bộ request Product"
  old_state: "Feature flag recommendation enabled"
  new_state: "Feature flag recommendation disabled"
prerequisites:
  - "Nhánh OFF đã được kiểm thử với ứng dụng hiện tại"
  - "Checkout không phụ thuộc dữ liệu gợi ý"
  - "Có thể quan sát lời gọi còn sót và trạng thái giao dịch"
expected_results:
  - "Request vào Recommendation giảm theo phạm vi flag"
  - "Pool DB và in-flight requests hạ xuống"
  - "Checkout 5xx/latency về mức chấp nhận"
stop_conditions:
  - "Checkout tiếp tục xấu đi hoặc dữ liệu sai"
  - "Tải chuyển sang database/region khác làm vượt giới hạn"
failure_response: "Dừng thay đổi bổ sung; đánh giá hoàn tác hoặc cô lập sâu hơn"
validation:
  - "So sánh metric theo endpoint, vùng, tenant"
  - "Kiểm tra end-to-end đặt hàng và thanh toán"
  - "Đối soát giao dịch chờ, trùng, thiếu"
  - "Quan sát độ ổn định và tải downstream"
remaining_risk:
  - "Tính năng gợi ý vẫn không khả dụng"
  - "Request cũ và backlog có thể chưa xử lý hết"
review: "Theo mốc IC đặt và tại bàn giao ca trực"
long_term_follow_up:
  - "Timeout/circuit breaker và giới hạn retry"
  - "Tách pool và kiểm thử suy giảm phụ thuộc"
  - "Bổ sung diễn tập và cập nhật runbook"
```

Trong hệ thống thật, runbook cần chỉ đến dashboard, giao diện điều khiển flag/routing, quy trình rollback, quyền truy cập và người phê duyệt phù hợp. Không ghi thông tin xác thực hoặc token trực tiếp vào runbook.

## 11. Xác minh cô lập có thực sự giới hạn blast radius không?

Kiểm chứng theo **trước → trong → sau** với cùng cách phân nhóm; không chỉ nhìn một đồ thị tổng. Cần trả lời bốn nhóm câu hỏi:

| Nhóm | Bằng chứng cần có | Dấu hiệu cảnh báo |
|---|---|---|
| **Đường lỗi đã bị cắt?** | Request sang thành phần lỗi giảm; số request chờ/timeout giảm | Cấu hình đã đổi nhưng client cũ hoặc job nền vẫn gọi |
| **Phần khỏe còn khỏe?** | Lưu lượng giao dịch chính thành công, pool/CPU/queue bình thường | Failover hoặc load shedding làm vùng khác quá tải |
| **Người dùng được bảo vệ?** | Giảm số người dùng/tác vụ lỗi, chức năng cốt lõi hoạt động | Metric 5xx giảm nhưng giao dịch vẫn chờ hoặc bị từ chối |
| **Dữ liệu và công việc tồn an toàn?** | Đối soát đúng, queue có khả năng tiêu, không nhân đôi hoặc mất giao dịch | DLQ/queue tăng, bản ghi thiếu/trùng, retry chưa được xử lý |

Một cách ghi nhận tác động dễ hiểu là so sánh **số lượng nhóm người dùng còn bị lỗi sau cô lập** với trước đó; tuy nhiên, phải giữ nguyên mẫu đo, khoảng thời gian và chức năng được so sánh. Nếu chỉ loại yêu cầu lỗi khỏi thống kê, tỷ lệ thành công có thể đẹp hơn dù người dùng vẫn không dùng được dịch vụ.

### Điều kiện dừng và điều kiện quay lại

**Dừng thay đổi / đánh giá lại** khi mở rộng lỗi sang vùng mới, tải downstream vượt ngưỡng đã xác định, xuất hiện sai lệch dữ liệu, hoặc phương án không mang lại cải thiện quan sát được. Không tự động bật lại cấu hình cũ khi **chính cấu hình đó** có thể tiếp tục gây hại; chọn đường quay lui an toàn dựa trên tình trạng hiện tại.

**Chỉ tái mở đường đã cô lập** khi nguồn lỗi đã phục hồi hoặc có giải pháp bảo vệ đủ tin cậy, hạ nguồn còn capacity, dữ liệu và trạng thái đang xử lý được kiểm tra. Tăng dần traffic/concurrency/consumer, theo dõi các cửa sổ tải đại diện, giữ quyền dừng nhanh. Với lỗi xuất hiện khi đầy queue hoặc sau hàng giờ tích lũy, một vài phút xanh chưa đủ bằng chứng.

## 12. Sai lầm thường gặp

| Nhận định sai | Vì sao nguy hiểm | Cách làm phù hợp |
|---|---|---|
| “Một microservice lỗi sẽ không làm hỏng dịch vụ khác.” | Có thể chung DB, retry, network và quota. | Vẽ dependency/failure-domain thực, đo tài nguyên dùng chung. |
| “Loại pod lỗi là đủ.” | Nút còn lại quá tải; request đang xử lý bị cắt giữa chừng. | Kiểm tra năng lực, session, drain và tải hạ nguồn. |
| “Cứ failover sang vùng khỏe.” | Vùng đích có thể thiếu capacity hoặc dữ liệu chưa đồng bộ. | Kiểm tra replication, RPO/RTO, khả năng failback và quyền ghi. |
| “Tắt nhánh UI là đã cô lập.” | API và worker vẫn phát sinh lời gọi, ghi hoặc retry. | Đặt điểm chặn đúng đường server/giao dịch và xác minh hiệu lực. |
| “Queue rỗng nghĩa là xử lý xong.” | Có thể dữ liệu đã bị xóa, chuyển DLQ hoặc hết TTL. | Đối soát số lượng, trạng thái nghiệp vụ và khả năng replay. |
| “Timeout là hủy được giao dịch.” | Server có thể đã ghi thành công dù client hết giờ. | Truy vấn trạng thái, dùng idempotency và xử lý kết quả không xác định. |
| “Đã khoanh vùng thì không cần thông báo.” | Nhóm bị cô lập vẫn chịu lỗi/suy giảm. | Truyền thông phạm vi, mức độ khôi phục và mốc cập nhật. |
| “Biện pháp cô lập cứ giữ mãi.” | Gây nợ vận hành, giảm năng lực, che nguyên nhân gốc. | Giao owner, tiêu chí gỡ, sửa lỗi và diễn tập. |

## 13. Bài tập áp dụng

**Tình huống A — Lựa chọn ranh giới cô lập.** Dịch vụ upload có một worker đọc file định dạng cũ, lỗi lặp lại rồi retry liên tục. Các worker khác cùng tiêu thụ queue và dịch vụ báo cáo bị chậm do CPU tăng. Bạn sẽ restart toàn bộ cụm worker, xóa queue hay cô lập loại job lỗi?

*Gợi ý:* Nên ưu tiên nhận diện nhóm message/job gây lỗi, giới hạn retry và đưa vào quarantine/DLQ có khả năng replay theo cơ chế đã kiểm chứng; bảo toàn message hợp lệ. Kiểm tra mức chia sẻ CPU và giới hạn concurrency. Không xóa queue để làm giảm backlog giả tạo.

**Tình huống B — Chuyển tải có an toàn?** Region A chịu 60% lưu lượng, region B 40% và gần 75% mức sử dụng tài nguyên theo phép đo hiện tại. Region A bị lỗi cục bộ. Một thành viên đề nghị chuyển ngay toàn bộ tải sang B.

*Gợi ý:* B có thể không chịu được 100% lưu lượng; cần đánh giá capacity, phụ thuộc chung và dữ liệu trước failover. Có thể kết hợp load shedding cho chức năng ít quan trọng hoặc khôi phục/giảm tải A theo runbook. Không suy năng lực dự phòng chỉ từ tên “region B khỏe”.

**Tình huống C — Metrics xanh nhưng người dùng vẫn lỗi.** Đội trực bật circuit breaker ở Payment Gateway; 5xx trên service checkout giảm vì hệ thống trả trạng thái “đang xử lý”, nhưng khách hàng không biết đơn đã được thanh toán hay chưa.

*Gợi ý:* Cô lập đường lỗi mới chỉ làm giảm lỗi kỹ thuật. Cần xử lý trạng thái giao dịch không chắc chắn, idempotency, đối soát và thông báo rõ ràng; không báo “đã khôi phục thanh toán” nếu luồng nghiệp vụ chưa hoàn tất.

**Tình huống D — Một tenant làm nghẽn pool.** Tenant X chạy nhiều job báo cáo, ăn gần hết kết nối database chung; các tenant còn lại bắt đầu timeout. Bạn có thể đưa giới hạn số job đồng thời cho tenant X.

*Gợi ý:* Rate/concurrency limit theo tenant có thể khoanh lỗi, nhưng cần đo hiệu quả trên DB và đánh giá quota thật sự. Kiểm tra backlog và thời hạn dữ liệu tenant X. Nếu một nhóm tenant khác cũng dùng chung pool không có giới hạn, cần cải tiến bulkhead và phân bổ tài nguyên lâu dài.

## 14. Checklist ngắn cho ca trực

Trước khi cô lập:

- [ ] Xác định ảnh hưởng người dùng, tính đúng đắn dữ liệu và xu hướng lan rộng.
- [ ] Chỉ ra thành phần nghi lỗi, đường truyền tác động và tài nguyên dùng chung.
- [ ] Chọn điểm chặn có phạm vi rõ, đánh giá tải sẽ đi đâu và người dùng nào bị suy giảm.
- [ ] Xác minh thao tác có đường quay lui, rủi ro state/queue/schema và điều kiện an toàn.
- [ ] IC chỉ định người quyết định, người thực hiện, ngưỡng dừng và mốc truyền thông.

Sau khi cô lập:

- [ ] Ghi lệnh/quy tắc/flag, giá trị trước–sau, phạm vi, thời gian và owner.
- [ ] Đo đường lỗi đã ngừng, chức năng chính phục hồi, vùng/tenant khác không bị quá tải.
- [ ] Kiểm tra backlog, giao dịch chờ, thiếu, trùng và ảnh hưởng của việc giảm chức năng.
- [ ] Công bố trạng thái *containment* và phần tác động còn tồn; tiếp tục cập nhật.
- [ ] Mở công việc sửa nguyên nhân, theo dõi workaround và điều kiện khôi phục dần.

## Ghi nhớ

**Cô lập thành phần lỗi** là đặt ranh giới để một lỗi không cuốn theo toàn bộ hệ thống. Ranh giới có thể nằm ở lời gọi dịch vụ, giới hạn concurrency, hàng đợi, tenant, database shard hoặc vùng hạ tầng; nó chỉ hữu ích khi đã hiểu **đường lan truyền thực và tài nguyên dùng chung**. Một lần cô lập thành công cần được xác nhận bằng **giảm tác động người dùng, bảo vệ phần hệ thống khỏe, không gây mất/sai dữ liệu và theo dõi rủi ro còn lại**.

Trong Incident Command, hãy khoanh vùng an toàn, giao tiếp minh bạch, khôi phục theo giai đoạn và đưa những lỗ hổng về timeout, retry, bulkhead, ranh giới dữ liệu và runbook vào postmortem không đổ lỗi và diễn tập tiếp theo.
