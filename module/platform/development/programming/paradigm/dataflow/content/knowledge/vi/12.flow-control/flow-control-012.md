# Chọn chính sách khi tải vượt khả năng xử lý lâu dài

Trong **dataflow programming**, các nút của pipeline nhận, biến đổi và chuyển dữ liệu theo các cạnh của đồ thị. Khi nguồn phát nhanh hơn tốc độ xử lý của downstream, dữ liệu chờ bắt đầu tích lũy. Nếu chênh lệch chỉ xảy ra trong một burst ngắn, queue có thể hấp thụ rồi được làm rỗng. Nhưng nếu tải đầu vào vượt khả năng xử lý trong thời gian dài, queue sẽ tăng liên tục, latency vượt giới hạn, bộ nhớ hoặc storage cạn dần và sự cố có thể lan sang các dịch vụ khác.

Lúc đó hệ thống cần một **chính sách quá tải (overload policy)**: giảm tốc nguồn, giới hạn công việc được nhận, từ chối yêu cầu, loại bỏ dữ liệu theo quy tắc, giảm chất lượng dịch vụ, bổ sung năng lực xử lý hoặc lưu backlog sang một hệ thống bền vững. Không có một lựa chọn phù hợp cho mọi loại dữ liệu; quyết định phải dựa trên ý nghĩa của dữ liệu, yêu cầu không mất dữ liệu, ngân sách latency và giới hạn tài nguyên.

Bài này trình bày cách nhận biết quá tải kéo dài, phân biệt các chính sách điều tiết, chọn hành vi phù hợp với semantics của dữ liệu và triển khai admission control trong Java.

## 1. Khi nào tải đã vượt năng lực xử lý?

Ký hiệu:

- \(\lambda\): tốc độ yêu cầu hoặc sự kiện đến (arrival rate), đơn vị phần tử/giây.
- \(\mu\): năng lực phục vụ bền vững của hệ thống, đơn vị phần tử/giây.
- \(Q(t)\): số phần tử đang chờ tại thời điểm \(t\).
- \(K\): capacity tối đa của queue nếu queue có giới hạn.

Trong mô hình đơn giản, nếu mỗi khoảng thời gian có \(A\) phần tử đến và hệ thống xử lý được \(S\) phần tử:

\[
Q(t+\Delta t)\approx
\max(0,\ Q(t)+A-S).
\]

Với tốc độ trung bình:

\[
\frac{dQ}{dt}\approx\lambda-\mu.
\]

Nếu \(\lambda>\mu\) trong thời gian đủ dài, backlog tăng. Queue lớn chỉ làm hệ thống chịu được lâu hơn; nó không biến năng lực phục vụ thành lớn hơn.

### 1.1. Mức sử dụng năng lực

Với mô hình một server đơn giản, có thể dùng:

\[
\rho=\frac{\lambda}{\mu}.
\]

- \(\rho<1\): năng lực phục vụ trung bình lớn hơn tốc độ đến; hệ thống có cơ hội xử lý hết backlog nếu tải ổn định và các giả thiết của mô hình phù hợp.
- \(\rho=1\): hệ thống không có phần năng lực dư để hấp thụ biến động; một burst nhỏ cũng có thể tạo queue kéo dài.
- \(\rho>1\): backlog tăng trung bình nếu không có điều tiết hoặc loại bớt công việc.

Với nhiều worker, \(\mu\) phải là **năng lực tổng đo được** của cả stage trong điều kiện vận hành thực tế. Không nên luôn lấy số worker nhân với tốc độ của một worker: lock, CPU, database, connection pool, network hoặc hot key có thể làm tổng năng lực thấp hơn nhiều.

Ngay cả khi \(\rho\) thấp hơn 1, latency vẫn có thể tăng mạnh khi tải tiến gần năng lực tối đa, đặc biệt khi thời gian xử lý biến động hoặc có request rất chậm. Vì vậy cần chừa headroom, thay vì vận hành liên tục ở mức gần 100%.

### 1.2. Burst hay overload kéo dài?

| Tình huống | Dấu hiệu | Cách tiếp cận |
| --- | --- | --- |
| Burst ngắn | Queue tăng rồi giảm khi tải trở về bình thường | Bounded queue đủ lớn để hấp thụ burst, nếu latency cho phép |
| Tải tăng theo giờ cao điểm | Có chu kỳ dự đoán được | Capacity planning, autoscaling có giới hạn, quota theo thời gian |
| Quá tải kéo dài | Arrival rate cao hơn service rate lâu dài, queue không giảm | Admission control, giảm tải, scale nếu còn năng lực, hoặc từ chối |
| Downstream gặp sự cố | Service rate giảm đột ngột, timeout và retry tăng | Circuit breaker, giới hạn in-flight, fail fast hoặc durable buffer |
| Một nhóm dữ liệu quá nóng | Một key/tenant/partition chiếm phần lớn tài nguyên | Quota, fairness, partition lại hoặc xử lý hot key |

Phân biệt các tình huống này trước khi chọn chính sách. Tăng queue capacity có thể phù hợp cho burst, nhưng không giải quyết overload kéo dài hay downstream đang lỗi.

## 2. Các mục tiêu cần ưu tiên khi quá tải

Một chính sách tốt phải làm rõ mục tiêu nào quan trọng nhất:

1. **Không mất dữ liệu:** mọi sự kiện phải được xử lý hoặc lưu bền để xử lý sau.
2. **Giới hạn latency:** dữ liệu quá cũ có thể không còn giá trị, dù vẫn xử lý được.
3. **Bảo vệ dịch vụ downstream:** không gửi nhiều request hơn khả năng DB, API hoặc hệ thống thanh toán.
4. **Giữ công bằng:** một tenant hoặc nguồn không chiếm toàn bộ worker và queue.
5. **Duy trì chức năng cốt lõi:** có thể giảm tính năng phụ để giữ luồng nghiệp vụ chính.
6. **Phản hồi nhanh khi không thể nhận việc:** caller biết nên thử lại, giảm tốc hoặc chuyển sang quy trình khác.

Các mục tiêu có thể xung đột. Ví dụ, giữ mọi sự kiện trong RAM giúp không từ chối ngay nhưng có thể làm heap cạn và ảnh hưởng tất cả request. Từ chối sớm có thể làm một số request thất bại, nhưng giữ cho hệ thống còn khả năng phục vụ phần việc được chấp nhận.

## 3. Bản đồ các chính sách quá tải

Các chính sách thường được phối hợp theo nhiều lớp:

```mermaid
flowchart TD
    I["Incoming work"] --> A["Admission control"]
    A -->|"Được nhận"| Q["Bounded queue / in-flight limit"]
    A -->|"Không đủ capacity"| R["Reject / defer / shed"]
    Q --> C["Consumer workers"]
    C --> D["Downstream service"]
    D -->|"Chậm hoặc lỗi"| B["Backpressure / circuit breaker"]
    B --> Q
    B --> U["Giảm tốc upstream"]
    R --> X["Retry có giới hạn / durable store / fallback"]
```

| Chính sách | Hành vi chính | Mục tiêu |
| --- | --- | --- |
| Backpressure | Yêu cầu upstream giảm hoặc tạm dừng phát | Không đẩy dữ liệu nhanh hơn khả năng tiêu thụ |
| Admission control | Chỉ nhận công việc khi còn quota/capacity | Ngăn quá tải đi sâu vào pipeline |
| Bounded queue | Giới hạn backlog đang chờ | Đặt trần bộ nhớ và thời gian chờ |
| Reject / fail fast | Từ chối công việc mới khi quá tải | Bảo vệ phần việc đã nhận và trả tín hiệu rõ |
| Rate limiting | Giới hạn tốc độ theo thời gian | Bảo vệ API, tenant hoặc tài nguyên dùng chung |
| Load shedding | Loại bỏ công việc được phép bỏ | Duy trì chất lượng cho phần quan trọng |
| Graceful degradation | Tắt hoặc giảm tính năng phụ | Giữ chức năng cốt lõi |
| Autoscaling | Bổ sung worker/instance | Tăng năng lực khi bottleneck có thể mở rộng |
| Durable spill / deferred work | Lưu backlog sang storage/broker | Trì hoãn xử lý mà vẫn giữ dữ liệu |
| Circuit breaker | Tạm ngừng gọi downstream đang lỗi | Tránh khuếch đại sự cố |

**Không phải mọi chính sách đều thay thế nhau.** Ví dụ, autoscaling có thể đi cùng bounded queue; backpressure có thể đi cùng rate limiting; durable queue vẫn cần admission control và giới hạn retention.

## 4. Backpressure: truyền áp lực ngược về nguồn

Backpressure cho phép downstream báo rằng nó không thể nhận thêm dữ liệu ở tốc độ hiện tại. Upstream giảm tốc, tạm dừng hoặc chỉ phát khi có demand.

Trong Reactive Streams, subscriber gọi `Subscription.request(n)` để thể hiện nhu cầu nhận tối đa \(n\) phần tử tiếp theo. Publisher tuân thủ giao thức không phát vượt quá demand còn lại.

```mermaid
flowchart LR
    P["Publisher / Upstream"] -->|"onNext"| O["Operator"]
    O --> S["Subscriber / Downstream"]
    S -. "request(n)" .-> O
    O -. "demand propagation" .-> P
```

Backpressure phù hợp khi upstream có thể điều tiết, ví dụ:

- Consumer đọc từ broker có thể giảm số message lấy mỗi lần.
- Một pipeline reactive có thể yêu cầu thêm phần tử khi đã xử lý xong phần trước.
- Producer nội bộ có thể chờ semaphore hoặc tín hiệu capacity.
- Một API hỗ trợ cursor/page có thể chỉ lấy trang kế tiếp khi trang hiện tại được xử lý.

Backpressure **không phải lúc nào cũng truyền được đến nguồn ngoài**. Nếu nguồn là webhook hoặc thiết bị liên tục gửi dữ liệu, hệ thống có thể không có quyền yêu cầu nguồn dừng. Khi đó cần buffer có giới hạn, reject, durable storage hoặc chính sách shedding theo hợp đồng.

## 5. Admission control: quyết định trước khi nhận công việc

Admission control kiểm tra capacity trước khi tạo hoặc đưa công việc vào pipeline. Thay vì để request đi qua nhiều bước rồi mới thất bại vì hết tài nguyên, hệ thống có thể từ chối sớm.

Các giới hạn thường dùng:

- **Concurrency limit:** tối đa bao nhiêu tác vụ đang chạy hoặc đang in-flight.
- **Queue capacity:** tối đa bao nhiêu tác vụ được chờ.
- **Rate quota:** tối đa bao nhiêu yêu cầu trong một khoảng thời gian.
- **Per-tenant quota:** mỗi tenant được sử dụng bao nhiêu worker, queue hoặc request.
- **Resource budget:** giới hạn dựa trên memory, CPU, connection hoặc chi phí ước lượng.

Ví dụ, dịch vụ xử lý ảnh có tối đa 8 tác vụ đang chạy và 100 tác vụ chờ. Request thứ 109 không nên tiếp tục giữ thêm payload lớn trong heap nếu hệ thống không còn capacity. Có thể trả `503 Service Unavailable`, kèm `Retry-After` nếu dự kiến sẽ có capacity sau đó.

### Chọn nơi kiểm tra admission

Kiểm tra càng sớm càng tránh lãng phí công việc, nhưng quota cần phản ánh đúng tài nguyên mà request sẽ tiêu thụ. Một request có thể cần 1 đơn vị CPU nhưng 10 connection DB; chỉ giới hạn tổng request có thể không bảo vệ được DB.

Với pipeline nhiều stage, có thể cần quota riêng cho từng stage:

```text
Ingress limit
  -> Parse concurrency
  -> Enrichment API quota
  -> Database write concurrency
  -> Sink queue capacity
```

Một request đã qua ingress vẫn có thể bị từ chối ở stage downstream nếu tài nguyên stage đó cạn. Cần quy định cách hoàn trả quota, hủy phần việc đã tạo và phản hồi caller.

## 6. Reject và fail fast

Reject là lựa chọn phù hợp khi hệ thống không thể nhận thêm công việc trong giới hạn latency hoặc tài nguyên. Fail fast giúp tránh giữ request trong queue quá lâu rồi trả kết quả lỗi muộn.

Trong HTTP API:

| Mã phản hồi | Cách dùng thường gặp |
| --- | --- |
| `429 Too Many Requests` | Caller vượt quota/rate limit |
| `503 Service Unavailable` | Dịch vụ tạm thời không đủ capacity hoặc dependency không sẵn sàng |
| `Retry-After` | Gợi ý thời điểm caller nên thử lại, khi có thể ước lượng |

Caller cần phân biệt lỗi có thể retry với lỗi nghiệp vụ không thể retry. Không nên tự động retry vô hạn khi nhận 429/503; retry phải có backoff, jitter, giới hạn số lần và tôn trọng `Retry-After`.

Reject sớm chỉ có ích nếu caller có thể xử lý kết quả: giảm tốc, hiển thị trạng thái, xếp lịch thử lại hoặc gửi công việc sang một quy trình bền vững. Nếu caller bỏ qua phản hồi và gửi lại liên tục, tải có thể còn tăng hơn.

## 7. Rate limiting: giới hạn tốc độ thay vì chỉ giới hạn queue

Queue capacity giới hạn số công việc đang chờ; rate limiting giới hạn số công việc được nhận hoặc xử lý trong một đơn vị thời gian. Một queue có thể còn trống nhưng hệ thống vẫn cần rate limit để bảo vệ API ngoài có quota 500 request/giây.

### Token bucket

Token bucket duy trì một số token tối đa \(B\). Token được bổ sung theo tốc độ \(r\) token/giây. Mỗi request cần lấy token; nếu bucket không có token, request phải chờ hoặc bị từ chối.

```mermaid
flowchart LR
    R["Refill rate r"] --> B["Token bucket<br/>capacity B"]
    B -->|"còn token"| A["Admit request"]
    B -->|"hết token"| W["Wait / reject"]
```

Token bucket cho phép burst tối đa theo số token đã tích lũy, đồng thời giới hạn tốc độ trung bình trong thời gian dài. Nó phù hợp cho API quota, tenant limit hoặc bảo vệ dependency.

### Rate limit theo phạm vi

- **Global:** giới hạn tổng tốc độ của cả dịch vụ.
- **Per-user / per-tenant:** ngăn một người dùng chiếm toàn bộ capacity.
- **Per-route:** endpoint đắt tiền có quota riêng.
- **Per-dependency:** giới hạn số request gửi đến DB hoặc API cụ thể.

Rate limit phân tán cần chia sẻ hoặc phân phối quota giữa các instance. Nếu mỗi instance tự cho phép 500 request/giây và có 10 instance, tổng có thể đạt gần 5.000 request/giây; điều đó không phù hợp nếu quota của dependency chỉ là 500 request/giây.

## 8. Load shedding: bỏ phần việc có thể bỏ

Load shedding chủ động giảm tải bằng cách loại bỏ một phần công việc khi không thể xử lý tất cả. Đây là quyết định dựa trên **semantics của dữ liệu**, không phải thao tác kỹ thuật có thể áp dụng tùy tiện.

| Chính sách | Giữ lại | Có thể phù hợp với |
| --- | --- | --- |
| Drop newest | Dữ liệu đã chờ; bỏ phần mới đến | Một số luồng cập nhật có thể bỏ lần cập nhật mới |
| Drop oldest | Dữ liệu mới hơn; bỏ phần cũ đang chờ | Dashboard chỉ cần trạng thái mới nhất |
| Sampling | Một mẫu đại diện theo tỷ lệ/quy tắc | Telemetry hoặc analytics không yêu cầu mọi sự kiện |
| Coalescing | Gộp nhiều cập nhật thành trạng thái mới nhất | Cache refresh, trạng thái sensor |
| Priority shedding | Bỏ công việc ưu tiên thấp trước | Hệ thống có phân hạng SLA |
| Deadline shedding | Bỏ công việc đã quá hạn xử lý hữu ích | Kết quả có thời hạn giá trị ngắn |

Không nên drop sự kiện thanh toán, lệnh giao dịch, dữ liệu kiểm toán hoặc sự kiện cần đối soát chỉ để giảm queue. Với loại dữ liệu đó, ưu tiên backpressure, reject trước khi nhận, durable queue hoặc xử lý chậm có kiểm soát.

### Phân biệt loại bỏ với xử lý lỗi

Một bản ghi bị loại theo chính sách shedding không giống một bản ghi xử lý thất bại. Hãy ghi nhận:

- Số lượng bị loại và lý do.
- Loại dữ liệu hoặc tenant bị ảnh hưởng.
- Thời điểm và mức tải khi quyết định loại.
- Có thể replay hoặc khôi phục phần bị loại không.

Nếu không đo và lưu lý do, hệ thống có thể trông như đang ổn định trong khi âm thầm mất dữ liệu.

## 9. Graceful degradation: giữ chức năng quan trọng

Khi tải tăng, không phải mọi chức năng đều có giá trị ngang nhau. Graceful degradation giảm hoặc tắt chức năng phụ để giữ luồng nghiệp vụ chính.

Ví dụ trang đặt hàng có thể:

- Tạm bỏ gợi ý sản phẩm cá nhân hóa.
- Dùng cache cũ thay cho gọi recommendation service.
- Trì hoãn gửi email xác nhận nhưng vẫn ghi nhận đơn hàng.
- Giảm tần suất cập nhật dashboard.
- Tắt báo cáo phụ tốn CPU trong giờ cao điểm.

Điều kiện quan trọng là phải phân loại **core path** và **optional path** từ trước. Không nên tự ý bỏ bước kiểm tra tồn kho hoặc xác nhận thanh toán nếu đó là điều kiện bắt buộc của nghiệp vụ.

Một cách thiết kế là đặt timeout và fallback cho dependency phụ, đồng thời tách tài nguyên của nó khỏi luồng chính. Nếu mọi chức năng dùng chung một queue và thread pool, một dependency phụ chậm vẫn có thể làm nghẽn chức năng cốt lõi.

## 10. Autoscaling: tăng capacity khi có thể

Autoscaling bổ sung worker hoặc instance khi backlog, CPU, request rate hoặc độ trễ vượt ngưỡng. Nó phù hợp khi công việc có thể chia ngang và tài nguyên bổ sung thực sự làm tăng service rate.

Autoscaling không phải giải pháp tức thời:

- Khởi tạo instance mới mất thời gian.
- Dependency như DB hoặc API có thể là bottleneck và không scale cùng tốc độ.
- Một hot key hoặc bước tuần tự không thể tăng tốc chỉ bằng thêm worker.
- Scale quá nhanh có thể tạo thêm áp lực lên storage, network và downstream.
- Khi tải giảm, scale-in cần tránh hủy worker đang xử lý hoặc làm mất state.

Do đó, autoscaling nên đi cùng queue bounded, admission control và giới hạn tổng concurrency. Trong lúc instance mới khởi động, hệ thống vẫn cần chính sách bảo vệ.

## 11. Durable spill và xử lý trì hoãn

Nếu không thể xử lý ngay nhưng cũng không được mất dữ liệu, backlog có thể được chuyển sang broker hoặc storage bền vững:

```mermaid
flowchart LR
    P["Producer"] --> A["Admission"]
    A --> Q["In-memory bounded queue"]
    Q --> C["Workers"]
    Q -->|"quá tải tạm thời"| B["Durable broker"]
    B --> C
    C --> S["Sink"]
```

Durable spill giúp tách thời điểm nhận dữ liệu khỏi thời điểm xử lý. Nhưng storage cũng hữu hạn: cần quota, retention, disk monitoring, consumer lag và chính sách khi broker gần đầy.

Ngoài ra, xử lý trì hoãn làm tăng tuổi dữ liệu. Nếu một cảnh báo phải được phát trong 2 giây, lưu vào broker rồi xử lý sau 10 phút có thể không còn đáp ứng nghiệp vụ. Durable queue giữ dữ liệu, không giữ nguyên giá trị thời gian của dữ liệu.

Khi consumer restart hoặc mất ACK, message có thể được phát lại. Cần idempotency key, deduplication hoặc transaction phù hợp để tránh tác dụng phụ trùng.

## 12. Retry storm và circuit breaker

Một lỗi downstream có thể tạo vòng khuếch đại:

1. API chậm, request bắt đầu timeout.
2. Caller retry ngay.
3. Retry tạo thêm request trên chính dependency đang quá tải.
4. Latency tăng, nhiều request timeout hơn.
5. Số retry tiếp tục tăng và làm sự cố nặng hơn.

Để tránh retry storm:

- Exponential backoff: tăng khoảng chờ sau mỗi lần retry.
- Jitter: thêm ngẫu nhiên có giới hạn để client không retry đồng loạt.
- Retry budget: giới hạn tổng tỷ lệ hoặc số lần retry.
- Giới hạn concurrency: không cho request retry chiếm hết worker.
- Idempotency: bảo đảm retry không lặp tác dụng phụ ngoài ý muốn.
- Chỉ retry lỗi có khả năng phục hồi; không retry lỗi nghiệp vụ hoặc dữ liệu sai.

**Circuit breaker** tạm ngừng gọi dependency khi tỷ lệ lỗi hoặc timeout vượt ngưỡng, chuyển sang trạng thái half-open để thử lại sau khoảng thời gian. Nó giúp bảo vệ tài nguyên và cho dependency thời gian phục hồi. Circuit breaker không thay thế retry policy, timeout hoặc admission control; cần phối hợp cả ba.

## 13. Công bằng và ưu tiên khi nhiều nguồn cùng quá tải

Một queue FIFO chung có thể bị một tenant hoặc loại task chiếm phần lớn capacity. Khi đó các request quan trọng khác phải chờ dù chúng cần ít tài nguyên hơn.

Các cách điều phối:

| Cơ chế | Ý nghĩa |
| --- | --- |
| Per-tenant quota | Mỗi tenant có giới hạn in-flight hoặc queue riêng |
| Weighted fair queue | Chia năng lực theo trọng số |
| Priority queue | Xử lý việc ưu tiên cao trước |
| Reserved capacity | Giữ một phần worker/queue cho luồng cốt lõi |
| Deadline-aware scheduling | Ưu tiên công việc còn khả năng hoàn thành trước deadline |

Priority không nên tuyệt đối nếu có nguy cơ starvation. Có thể dùng aging để tăng ưu tiên theo thời gian chờ hoặc quota tối thiểu cho nhóm thấp hơn.

Nếu các task có chi phí rất khác nhau, đếm số request không phản ánh chính xác tài nguyên tiêu thụ. Một request tạo 1.000 child tasks có thể đắt hơn nhiều request chỉ làm một phép tra cứu. Có thể dùng weighted admission theo CPU estimate, kích thước payload, số child hoặc số connection dự kiến.

## 14. Ma trận chọn chính sách theo semantics dữ liệu

| Loại dữ liệu / nghiệp vụ | Chính sách thường phù hợp | Cần tránh |
| --- | --- | --- |
| Thanh toán, giao dịch, audit | Admission control, backpressure, durable queue, reject rõ ràng | Drop tùy tiện, retry không idempotent |
| Telemetry có thể lấy mẫu | Sampling, coalescing, bounded queue | Giữ backlog vô hạn cho dữ liệu đã quá cũ |
| Trạng thái mới nhất của sensor | Coalescing hoặc drop-oldest theo key | Xử lý mọi bản cập nhật cũ như nhau nếu không cần lịch sử |
| API công khai có quota | Rate limit, 429/503, Retry-After | Queue vô hạn và retry đồng loạt |
| Recommendation hoặc nội dung phụ | Graceful degradation, cache fallback | Để dependency phụ chiếm tài nguyên core path |
| Batch có thể chạy chậm | Durable queue, lịch xử lý, giới hạn concurrency | Giữ toàn bộ batch trong heap không giới hạn |
| Công việc có deadline ngắn | Admission control, deadline shedding, ưu tiên | Queue sâu khiến kết quả đến khi đã vô dụng |
| Nhiều tenant dùng chung | Per-tenant quota, weighted fairness, reserved capacity | Một tenant chiếm toàn bộ queue |

Đây là gợi ý khởi đầu, không phải quy tắc cứng. Quyết định cuối cùng phải theo hợp đồng dữ liệu, yêu cầu pháp lý/kiểm toán nếu có và mức chấp nhận mất hoặc trễ dữ liệu của nghiệp vụ.

## 15. Ví dụ Java: admission control với queue hữu hạn

Ví dụ Java 17 dưới đây giới hạn tổng số công việc **đang chạy cộng đang chờ** bằng một `Semaphore`, đồng thời dùng `ThreadPoolExecutor` với bounded queue. Nếu không còn permit, request bị từ chối ngay; nếu executor từ chối vì đã shutdown hoặc không thể nhận task, permit được trả lại.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class AdmissionControlDemo {
    private static final int CORE_WORKERS = 4;
    private static final int MAX_WORKERS = 8;
    private static final int QUEUE_CAPACITY = 100;
    private static final int MAX_IN_FLIGHT =
            MAX_WORKERS + QUEUE_CAPACITY;

    private static final Semaphore permits =
            new Semaphore(MAX_IN_FLIGHT);

    private static final AtomicInteger accepted =
            new AtomicInteger();
    private static final AtomicInteger rejected =
            new AtomicInteger();

    public static void main(String[] args) throws InterruptedException {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                CORE_WORKERS,
                MAX_WORKERS,
                30,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(QUEUE_CAPACITY),
                new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            for (int id = 0; id < 1_000; id++) {
                if (!permits.tryAcquire()) {
                    rejected.incrementAndGet();
                    continue; // Admission control: từ chối sớm.
                }

                try {
                    final int taskId = id;
                    executor.execute(() -> {
                        try {
                            process(taskId);
                        } finally {
                            permits.release();
                        }
                    });
                    accepted.incrementAndGet();
                } catch (RejectedExecutionException ex) {
                    permits.release();
                    rejected.incrementAndGet();
                }
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(1, TimeUnit.MINUTES)) {
                executor.shutdownNow();
            }
        }

        System.out.println("accepted=" + accepted.get());
        System.out.println("rejected=" + rejected.get());
    }

    private static void process(int taskId) {
        try {
            // Mô phỏng công việc chậm của downstream.
            Thread.sleep(50);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
}
```

Lưu thành `AdmissionControlDemo.java`, biên dịch và chạy trên JDK 17+:

```text
javac AdmissionControlDemo.java
java AdmissionControlDemo
```

### Phân tích ví dụ

- Executor có tối đa 8 worker và queue có capacity 100.
- Semaphore có 108 permit, giới hạn tổng số task đã nhận nhưng chưa hoàn tất.
- Khi không còn permit, chương trình từ chối task trước khi đưa thêm vào executor.
- Nếu executor từ chối task sau khi permit đã được lấy, nhánh `catch` trả permit lại.
- Task trả permit trong `finally`, kể cả khi xử lý bị interrupt.
- Số accepted/rejected thực tế có thể thay đổi theo tốc độ máy và lịch worker; điều cần bảo đảm là số task in-flight không vượt giới hạn admission.

Đây là ví dụ admission trong một JVM. Hệ thống nhiều instance cần quota phân tán hoặc chia ngân sách theo instance; semaphore cục bộ không tự giới hạn tổng tải toàn cụm. Nếu ứng dụng dùng event loop, không nên block event loop khi chờ permit; ví dụ này dùng `tryAcquire()` để quyết định ngay.

## 16. Theo dõi để biết khi nào cần chuyển chính sách

Các chỉ số quan trọng:

| Metric | Câu hỏi cần trả lời |
| --- | --- |
| Arrival rate và service rate | Tải đến có vượt năng lực bền vững không? |
| Queue depth và queue age | Backlog tăng bao nhiêu và phần tử cũ nhất đã chờ bao lâu? |
| In-flight requests | Có quá nhiều công việc đang chạy hoặc chờ downstream không? |
| Rejection rate | Admission control đang từ chối bao nhiêu công việc? |
| Timeout/retry rate | Downstream đang chậm hoặc retry đang khuếch đại tải? |
| p95/p99 latency | Người dùng có đang vượt SLA không? |
| CPU, heap, GC, thread count | Bottleneck nằm ở compute hay tài nguyên runtime? |
| DB/API pool utilization | Dependency nào đang đạt giới hạn? |
| Per-tenant queue/quota | Có nguồn nào chiếm dụng không công bằng? |
| Durable backlog/consumer lag | Tốc độ xử lý có bắt kịp dữ liệu đã lưu không? |

Nên cảnh báo theo xu hướng và kết hợp nhiều tín hiệu. Queue depth tăng cùng queue age và p99 latency là dấu hiệu mạnh hơn một lần queue utilization cao trong burst ngắn. Rejection tăng trong khi service rate giảm có thể cho thấy downstream đang gặp sự cố.

Không nên đặt threshold giống nhau cho mọi stage. Queue trước CPU-bound transform và queue trước database write có service rate, memory footprint và latency budget khác nhau.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ tăng queue capacity khi quá tải | Trì hoãn overload, latency và memory tiếp tục tăng | Xác định chênh lệch tốc độ và chọn admission/backpressure |
| Dùng unbounded queue để tránh reject | Heap có thể cạn, sự cố lan rộng | Đặt giới hạn và chính sách overflow |
| Retry ngay khi nhận 429/503 | Retry storm làm tải tăng thêm | Backoff, jitter, retry budget và Retry-After |
| Drop mọi loại dữ liệu như nhau | Mất giao dịch hoặc dữ liệu kiểm toán | Quy định semantics và mức quan trọng |
| Scale worker không xét bottleneck | DB/API bị quá tải hơn | Đo service rate theo từng stage và giới hạn downstream concurrency |
| Chỉ rate limit toàn cục | Một tenant có thể chiếm quota | Per-tenant quota và fairness |
| Block trong event loop | Toàn bộ event loop có thể ngừng xử lý | Dùng non-blocking admission hoặc worker riêng |
| Không đo dữ liệu bị shed/reject | Mất dữ liệu âm thầm, khó đối soát | Metric, log, reason code và audit |
| Coi durable queue là vô hạn | Disk/retention vẫn có thể đầy | Capacity planning và retention policy |

## 18. Bài tập áp dụng

### Bài 1 — Xác định overload

Một stage nhận trung bình 2.000 sự kiện/giây và xử lý được 1.600 sự kiện/giây. Queue rỗng lúc đầu. Sau 30 giây, backlog xấp xỉ bao nhiêu nếu tốc độ ổn định?

**Gợi ý:** Chênh lệch là 400 sự kiện/giây; backlog tăng khoảng \(400\times30=12.000\) sự kiện.

### Bài 2 — Chọn chính sách cho giao dịch

Một hệ thống nhận lệnh thanh toán. Downstream đang chậm và queue đã đầy. Có nên drop-oldest để tiếp tục nhận lệnh mới không?

**Gợi ý:** Không nên drop nếu lệnh phải được bảo toàn. Hãy reject rõ ràng trước khi nhận, backpressure nếu caller hỗ trợ, hoặc lưu bền theo hợp đồng; retry phải idempotent.

### Bài 3 — Chọn chính sách cho dashboard

Dashboard hiển thị nhiệt độ hiện tại của sensor; không cần lưu mọi lần cập nhật nếu đã có giá trị mới hơn.

**Gợi ý:** Có thể coalesce theo sensor hoặc drop dữ liệu cũ theo key, miễn quy tắc cập nhật mới nhất và khả năng quan sát dữ liệu bị bỏ được xác định.

### Bài 4 — Phân biệt queue và rate limit

Queue còn 70% capacity nhưng API ngoài chỉ cho phép 300 request/giây. Hệ thống đang phát 500 request/giây. Cần cơ chế nào?

**Gợi ý:** Rate limit theo dependency để giữ tốc độ không vượt quota; queue capacity riêng để giới hạn backlog. Chỉ nhìn queue còn chỗ là chưa đủ.

### Bài 5 — Retry storm

Một dịch vụ timeout và mỗi caller retry ngay tối đa 5 lần. Vì sao điều này có thể làm sự cố nghiêm trọng hơn?

**Gợi ý:** Mỗi request gốc có thể tạo nhiều attempt mới đúng lúc dependency yếu nhất. Dùng exponential backoff, jitter, retry budget, circuit breaker và giới hạn in-flight.

### Bài 6 — Autoscaling

Queue tăng nhanh, CPU chỉ 25%, database connection pool đã 100% sử dụng. Có nên tăng worker ngay?

**Gợi ý:** Không. Database là bottleneck; thêm worker có thể làm số request chờ DB tăng thêm. Cần giới hạn concurrency DB, tối ưu truy vấn, cache hoặc điều tiết nguồn.

## 19. Checklist xây dựng overload policy

Trước khi triển khai, hãy trả lời:

1. Năng lực xử lý bền vững của từng stage là bao nhiêu?
2. Burst lớn nhất và thời gian burst dự kiến là bao lâu?
3. Ngân sách latency và memory của queue là bao nhiêu?
4. Dữ liệu nào bắt buộc giữ, dữ liệu nào có thể coalesce/sample/drop?
5. Upstream có hỗ trợ backpressure hoặc pause không?
6. Admission control nằm ở đâu và giới hạn theo request, tenant hay resource?
7. Khi quá capacity, trả lỗi nào và caller sẽ làm gì tiếp?
8. Rate limit có bảo vệ từng dependency và quota toàn cụm không?
9. Retry có backoff, jitter, budget và idempotency không?
10. Có thể degrade tính năng phụ hoặc scale ngang không?
11. Durable backlog có quota, retention và consumer lag alert không?
12. Metric nào cho biết chính sách đang hoạt động và dữ liệu nào bị từ chối/loại?

## 20. Tổng kết

Khi tải vượt khả năng xử lý lâu dài, hệ thống không thể giải quyết bằng cách tiếp tục tích lũy dữ liệu trong queue. Cần quyết định **công việc nào được nhận, công việc nào phải chờ, công việc nào bị từ chối hoặc loại bỏ, và năng lực nào có thể được bổ sung**.

Hãy bắt đầu bằng cách đo arrival rate, service rate, queue age, latency và giới hạn dependency. Sau đó chọn chính sách theo semantics: backpressure và durable queue cho dữ liệu cần bảo toàn; reject/admission control cho request không thể chờ; sampling/coalescing cho dữ liệu có thể thay thế; graceful degradation cho chức năng phụ; autoscaling khi bottleneck có thể mở rộng. Kết hợp rate limit, retry budget, circuit breaker và fairness để tránh một sự cố cục bộ biến thành quá tải toàn hệ thống.

Một overload policy tốt làm cho hành vi của pipeline **có giới hạn, có thể dự đoán và có thể quan sát**, kể cả khi tải vượt xa mức bình thường.
