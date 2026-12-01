# Xử lý thông báo lỗi thời khi hệ thống hoạt động trở lại

Trong DEVOPS_ALERTING_STRATEGY, cảnh báo phải giúp người trực hiểu trạng thái hiện tại của dịch vụ và chọn hành động phù hợp. Tuy nhiên, một thông báo có thể nằm trong hàng đợi, bị retry qua nhiều lớp hoặc chậm ở nhà cung cấp notification. Khi dịch vụ đã phục hồi, thông báo firing cũ vẫn có thể tới điện thoại hoặc kênh chat, khiến người trực điều tra một sự cố không còn tồn tại. Trường hợp ngược lại cũng nguy hiểm: một thông báo resolved cũ tới sau một lần lỗi mới có thể làm incident đang hoạt động bị đóng nhầm.

Xử lý thông báo lỗi thời là kiểm soát tính mới của sự kiện trong toàn bộ đường truyền cảnh báo. Hệ thống cần biết sự kiện mô tả trạng thái nào, được quan sát lúc nào, có còn đúng với trạng thái nguồn hay không và có bị một chuyển trạng thái mới hơn thay thế hay chưa. Mục tiêu là ngăn page sai thời điểm, đồng thời giữ lại tín hiệu thực sự còn cần hành động và bằng chứng phục vụ kiểm toán.

## 1. Phân biệt alert đang hoạt động, notification đang chờ và notification lỗi thời

Một alert và một notification là hai đối tượng khác nhau:

- **Alert state** mô tả điều kiện giám sát đang pending, firing hoặc resolved tại nguồn.
- **Notification event** là bản tin được tạo ra để chuyển trạng thái hoặc thông tin alert tới một kênh nhận.
- **Delivery attempt** là một lần thử gửi notification tới chat, email, paging hoặc webhook.
- **Incident** là hồ sơ điều phối công việc xử lý; nó có thể liên kết nhiều alert và nhiều notification.

Một alert có thể đã resolved ở Prometheus hoặc Grafana nhưng notification firing của nó vẫn còn nằm trong queue của gateway. Ngược lại, notification có thể đã được gửi thành công nhưng phản hồi từ nhà cung cấp bị mất, khiến hệ thống retry và gửi lặp. Vì vậy, không được xem trạng thái của hàng đợi hoặc kết quả HTTP đơn lẻ là trạng thái hiện tại của dịch vụ.

| Khái niệm | Ý nghĩa | Cách xử lý |
|---|---|---|
| Alert đang firing | Điều kiện tại nguồn hiện vẫn thỏa hoặc chưa được xác nhận kết thúc | Kiểm tra tác động, route và gửi theo mức độ. |
| Notification đang chờ | Sự kiện chưa được chuyển tới kênh nhận | Theo dõi tuổi hàng đợi, retry và freshness trước khi gửi. |
| Notification lỗi thời | Sự kiện không còn phản ánh trạng thái hiện tại hoặc đã bị sự kiện mới hơn thay thế | Revalidate, suppress hoặc chuyển thành bản cập nhật trạng thái phù hợp. |
| Notification trùng lặp | Cùng một chuyển trạng thái được giao nhiều lần | Deduplicate theo fingerprint và event identity. |
| Notification đến sai thứ tự | Sự kiện cũ tới sau sự kiện mới hơn | So sánh version/thứ tự chuyển trạng thái; không ghi đè trạng thái mới. |
| Alert resolved | Nguồn đã xác nhận điều kiện không còn đúng | Cập nhật cùng alert/incident đang mở và gửi resolved nếu policy yêu cầu. |

Thông báo cũ không đồng nghĩa alert sai. Ví dụ một cảnh báo database bắt đầu từ 10:00, được phát lúc 10:01 nhưng chỉ tới người trực lúc 10:08. Nếu database vẫn quá tải lúc 10:08, thông báo vẫn có giá trị. Chỉ dựa vào tuổi sự kiện để loại bỏ sẽ làm mất cảnh báo còn hành động được.

## 2. Xác định tính mới của sự kiện

Mỗi sự kiện nên mang đủ thông tin để xác định danh tính, thời gian và thứ tự tương đối của trạng thái. Một hợp đồng nội bộ có thể gồm:

| Trường | Mục đích |
|---|---|
| source và source_instance | Xác định hệ thống và workspace/cluster phát sự kiện. |
| fingerprint | Định danh ổn định cho một alert trong một phạm vi. |
| status | Trạng thái như firing hoặc resolved. |
| starts_at | Thời điểm điều kiện bắt đầu tại nguồn. |
| ends_at | Thời điểm kết thúc nếu nguồn cung cấp; diễn giải theo hợp đồng của nguồn. |
| observed_at | Thời điểm nguồn hoặc adapter xác nhận trạng thái này. |
| received_at | Thời điểm gateway nhận payload. |
| event_id | Định danh duy nhất của một sự kiện/chuyển trạng thái nếu nguồn cung cấp. |
| sequence hoặc generation | Số thứ tự tăng dần theo fingerprint nếu nguồn hoặc gateway hỗ trợ. |
| schema_version | Phiên bản cấu trúc dữ liệu. |

Không phải giao thức nào cũng có event_id hoặc sequence. Nếu thiếu, gateway có thể tạo ID tiếp nhận để deduplicate request, nhưng ID đó không tự chứng minh thứ tự sự kiện tại nguồn. Cần giữ các timestamp nguồn, nhận biết độ lệch đồng hồ và dùng truy vấn trạng thái hiện tại khi có thể.

### 2.1. Không nhầm starts_at, ends_at và received_at

- starts_at cho biết điều kiện bắt đầu khi nào; một alert kéo dài có thể có starts_at cũ nhưng vẫn đang firing.
- ends_at thể hiện thời điểm kết thúc theo hợp đồng của nguồn. Với một số payload, giá trị này có thể là thời điểm dự kiến hết hiệu lực hoặc giá trị mặc định khi alert còn firing; không được mặc định coi mọi ends_at khác rỗng là resolved.
- received_at do gateway ghi lại, giúp đo độ trễ vận chuyển và tuổi hàng đợi.
- observed_at hoặc event timestamp cho biết nguồn đã quan sát/chuyển trạng thái lúc nào. Nếu nguồn không cung cấp, ghi rõ đây là thời điểm adapter quan sát, không giả làm timestamp gốc.

Chuẩn hóa timestamp về UTC khi lưu và so sánh. Ghi nhận clock skew giữa nguồn, gateway và worker. Không dùng thời gian nhận làm thứ tự duy nhất: một sự kiện cũ có thể được retry và nhận sau một sự kiện mới.

### 2.2. Tuổi sự kiện và độ trễ giao nhận

Có thể tính các khoảng thời gian:

\[
Age_{queue}=t_{now}-t_{received}
\]

\[
DeliveryLatency=t_{delivered}-t_{observed}
\]

\[
EventAge=t_{now}-t_{observed}
\]

Các giá trị này giúp phát hiện queue bị nghẽn hoặc nhà cung cấp gửi chậm. Chúng không đủ để kết luận alert đã hết hiệu lực. Tuổi sự kiện chỉ là một điều kiện để yêu cầu xác minh trạng thái hiện tại, đặc biệt khi alert đã vượt ngưỡng freshness được đặt cho loại notification đó.

## 3. Thiết kế freshness policy và TTL theo mức độ

Freshness policy xác định sự kiện cần được gửi ngay, cần xác minh lại trước khi gửi hay đã hết hạn cho mục đích page. TTL (time to live) là giới hạn thời gian một sự kiện có thể chờ trong pipeline trước khi bị loại khỏi đường gửi thông thường. TTL nên được xác định theo mục đích và mức độ cảnh báo, không dùng một giá trị chung cho mọi nguồn.

| Loại thông báo | Chính sách freshness gợi ý | Khi quá hạn |
|---|---|---|
| Page critical về ảnh hưởng người dùng | Ưu tiên giao ngay; nếu chậm phải kiểm tra trạng thái nguồn và trạng thái incident | Revalidate nhanh; nếu vẫn firing thì page với nhãn thông tin trễ, nếu đã resolved thì cập nhật thay vì page cũ. |
| Cảnh báo warning cần xử lý trong ca | Có cửa sổ freshness ngắn theo SLA nội bộ | Chuyển thành digest/ticket cập nhật hoặc suppress nếu đã phục hồi. |
| Thông tin và digest | Có thể gom theo chu kỳ và TTL dài hơn | Loại bỏ mục đã hết giá trị hoặc đưa vào báo cáo lịch sử. |
| Sự kiện resolved | Cần được xử lý để đóng trạng thái đúng; không loại bỏ chỉ vì đã cũ | Reconcile với trạng thái mới nhất; không để resolved cũ đóng một firing mới hơn. |
| Sự kiện kiểm toán | Lưu theo retention riêng | Không gửi page; lưu lịch sử với trạng thái và thời gian chính xác. |

Ví dụ, một hệ thống có thể đặt freshness target cho page ở mức vài chục giây và cho digest ở mức vài giờ. Đây chỉ là giá trị minh họa. Hãy chọn dựa trên SLO giao nhận, mức độ khẩn cấp, thời gian xử lý queue và cam kết của nhà cung cấp.

**TTL của notification không phải TTL của alert.** Alert đang firing có thể kéo dài nhiều giờ và vẫn cần nhắc lại theo repeat policy. Notification event là một bản chuyển trạng thái cụ thể, có thể hết hạn trong queue; trạng thái alert cần được lưu và cập nhật riêng. Không xóa alert state chỉ vì một delivery attempt đã quá hạn.

## 4. Revalidate trước khi gửi sự kiện đã chậm

Khi một notification vượt freshness target, gateway nên kiểm tra xem điều kiện nguồn còn đúng hay không. Nguồn xác thực có thể là API trạng thái của Alertmanager, Grafana Alerting hoặc một state store được cập nhật theo các chuyển trạng thái đã xác thực. Chọn cách kiểm tra phù hợp với kiến trúc và quyền truy cập.

Quy trình revalidation:

1. Tìm alert state theo source, source_instance và fingerprint.
2. Đọc trạng thái mới nhất, thời điểm quan sát và version/sequence nếu có.
3. Nếu trạng thái hiện tại vẫn firing và không có chuyển trạng thái mới hơn, tiếp tục gửi; thông báo phải nêu rõ thời gian bắt đầu và độ trễ giao nhận.
4. Nếu trạng thái đã resolved, suppress notification firing cũ và cập nhật incident/notification hiện có bằng thông tin phục hồi.
5. Nếu đã có firing mới hơn hoặc một incident mới cùng fingerprint nhưng khác generation, không gửi sự kiện cũ như trạng thái hiện tại.
6. Nếu không thể xác minh nguồn, áp dụng chính sách degraded mode: giữ sự kiện critical trong hàng đợi ưu tiên hoặc chuyển sang người trực với nhãn “không xác minh được trạng thái”; không âm thầm bỏ.

Không thực hiện truy vấn metric tức thời một cách máy móc để xác minh mọi alert. Một truy vấn có thể trả về no data do scrape lỗi, hoặc giá trị đã phục hồi trong khi alert vẫn còn trong keep_firing_for. Hãy kiểm tra trạng thái alert có thẩm quyền và hiểu quy tắc đánh giá tại nguồn. Nếu chỉ có metric, dùng thêm trạng thái telemetry và phân biệt zero với missing data.

### 4.1. Kết quả xác minh

| Kết quả | Hành động với notification cũ |
|---|---|
| Vẫn firing | Gửi theo priority; đính kèm thời gian phát hiện, thời gian gửi và nhãn giao trễ. |
| Đã resolved | Không page bằng nội dung firing cũ; cập nhật incident và gửi resolved nếu cần. |
| Có generation firing mới | Bỏ bản cũ khỏi đường gửi; giữ generation mới làm trạng thái hiện tại. |
| Nguồn không truy cập được | Retry revalidation có giới hạn; giữ critical ở luồng ưu tiên và báo lỗi pipeline. |
| Trạng thái không xác định hoặc dữ liệu mâu thuẫn | Đưa vào quarantine/triage; không tự kết luận recovered. |

## 5. Quản lý hàng đợi để ngăn gửi thông báo đã hết giá trị

Queue là nơi notification thường trở nên lỗi thời khi nguồn phát nhanh hơn khả năng gửi hoặc nhà cung cấp bị giới hạn. Mỗi message nên lưu fingerprint, trạng thái, observed_at, received_at, expires_at, số lần thử, priority và khóa version/generation nếu có.

### 5.1. Kiểm tra tuổi và hạn gửi

Worker kiểm tra expires_at trước khi thực hiện delivery. Nếu đã quá hạn, worker chuyển message sang bước revalidation hoặc trạng thái expired; không gửi thẳng tới người nhận. Với alert critical còn firing, revalidation có thể tạo một notification mới dựa trên trạng thái hiện tại thay vì gửi nguyên bản cũ.

Pseudo-code:

~~~text
process(message):
    if already_processed(message.event_id):
        acknowledge_queue_message()
        return

    state = load_latest_state(message.source, message.fingerprint)

    if message.is_older_than(state):
        record_as_superseded(message)
        acknowledge_queue_message()
        return

    if now() > message.expires_at:
        current = revalidate_source(message.fingerprint)
        if current == FIRING:
            deliver_current_state_with_delay_context(current)
        elif current == RESOLVED:
            reconcile_incident_as_resolved(current)
        else:
            move_to_bounded_review_queue(message)
        acknowledge_queue_message()
        return

    deliver_idempotently(message)
    acknowledge_queue_message()
~~~

Đây là logic minh họa, không phải chương trình có thể chạy trực tiếp. Hàm is_older_than phải dựa trên sequence/generation hoặc quy tắc thứ tự đã định nghĩa. So sánh timestamp đơn thuần cần tính tới clock skew và trường hợp nhiều nguồn không đồng bộ.

### 5.2. Ưu tiên và cô lập queue

- Tách queue theo mức độ hoặc ít nhất có priority lane để digest và thông tin không chặn page critical.
- Giới hạn số lần retry và dùng exponential backoff kèm jitter; không retry vô hạn một notification đã hết hạn.
- Dùng dead-letter queue cho payload sai schema hoặc lỗi không thể khắc phục tự động.
- Dùng queue compaction theo fingerprint nếu hệ thống hỗ trợ: khi có firing rồi resolved trước khi gửi, có thể giữ trạng thái mới nhất cho mục đích notification nhưng vẫn lưu lịch sử cả hai sự kiện.
- Giữ audit log riêng để compaction không xóa bằng chứng.
- Theo dõi oldest message age, queue depth, expired count, superseded count và revalidation failure.

Không gộp message chỉ vì chúng cùng service. Một alert critical về database và một alert critical về mất kết nối vùng có thể cần hành động độc lập. Khóa compaction phải theo phạm vi alert/incident và generation.

## 6. Xử lý firing và resolved đến sai thứ tự

Pipeline phân tán có thể nhận event theo thứ tự khác với thứ tự phát sinh. Ví dụ:

- Firing ở generation 7 được gửi lúc 10:00 nhưng bị retry lâu.
- Resolved ở generation 7 được gửi lúc 10:03 và đến gateway lúc 10:04.
- Firing của generation 8 bắt đầu lúc 10:05 và đến lúc 10:06.
- Bản retry firing cũ của generation 7 tới lúc 10:08.

Nếu worker chỉ cập nhật trạng thái theo thứ tự nhận, bản firing cũ ở 10:08 có thể làm incident mở lại sau khi generation 7 đã resolved và generation 8 đang là trạng thái hiện tại. Dùng state machine và thứ tự sự kiện để ngăn điều đó.

### 6.1. State machine theo fingerprint

Một mô hình đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> Firing: firing generation N
    Firing --> Resolved: resolved generation N
    Resolved --> Firing: firing generation N+1
    Firing --> Firing: cập nhật cùng generation
    Resolved --> Resolved: resolved lặp
~~~

Mỗi fingerprint cần lưu generation hiện tại, status hiện tại, thời điểm chuyển trạng thái và nguồn xác thực. Chỉ nhận một chuyển trạng thái nếu nó thuộc generation hiện tại hoặc mới hơn theo quy tắc. Sự kiện cũ hơn được đánh dấu superseded; sự kiện lặp cùng ID được deduplicate.

Nếu nguồn không cung cấp generation, gateway có thể tạo một generation khi quan sát được chuyển trạng thái mới, nhưng cần đảm bảo mọi event retry được gắn với cùng event identity. Không tạo generation mới chỉ vì cùng một firing được gửi lại.

### 6.2. Không để resolved cũ đóng firing mới

Một resolved chỉ được đóng alert/incident mà nó đại diện. Nếu firing mới đã mở generation cao hơn, resolved của generation cũ phải được lưu lịch sử và không thay đổi trạng thái hiện tại. Tương tự, firing cũ tới muộn không được mở lại generation đã đóng.

Với incident liên kết nhiều alert, resolved của một alert chỉ gỡ alert đó khỏi incident. Chỉ đóng incident khi điều kiện đóng của incident được thỏa, chẳng hạn không còn alert quan trọng đang firing và người điều phối đã xác nhận phục hồi. Không tự đóng toàn bộ incident chỉ vì một alert nguồn gửi resolved.

## 7. Tương tác với Prometheus, Alertmanager và Grafana Alerting

### 7.1. Prometheus rule

Prometheus có thể dùng for để yêu cầu điều kiện duy trì trước khi alert firing. keep_firing_for (nếu phiên bản hỗ trợ) giữ alert firing thêm một khoảng sau khi điều kiện không còn đúng, giúp giảm flapping. Đây là chính sách trạng thái ở nguồn; nó không thay thế freshness control ở queue hoặc gateway.

Ví dụ:

~~~yaml
groups:
  - name: service-slo
    rules:
      - alert: CheckoutHighErrorRate
        expr: |
          sum by (service, cluster) (
            rate(http_requests_total{service="checkout",status=~"5.."}[5m])
          )
          /
          clamp_min(
            sum by (service, cluster) (
              rate(http_requests_total{service="checkout"}[5m])
            ),
            0.001
          ) > 0.02
        for: 5m
        keep_firing_for: 2m
        labels:
          severity: page
          team: commerce
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt ngưỡng"
          runbook_url: "https://runbooks.example.invalid/checkout/errors"
~~~

Ví dụ chỉ minh họa cú pháp và luồng trạng thái; cần xác nhận phiên bản Prometheus hỗ trợ keep_firing_for, tên metric, nhãn, ngưỡng và cửa sổ phù hợp. Không dùng keep_firing_for để che một lỗi kéo dài hoặc trì hoãn resolve quá lâu. Thời gian giữ phải phản ánh đặc tính nhiễu và thời gian cần xác nhận phục hồi.

### 7.2. Alertmanager webhook

Khi gateway cần cập nhật trạng thái incident, receiver webhook phải gửi cả sự kiện resolved:

~~~yaml
receivers:
  - name: alert-pipeline
    webhook_configs:
      - url: https://alerts-gateway.example.invalid/v1/alertmanager
        send_resolved: true
~~~

Địa chỉ là placeholder. Payload Alertmanager có thể chứa status ở cấp group và status riêng trong từng alert; gateway phải đọc đúng từng alert, fingerprint, startsAt, endsAt, labels và annotations. Không chỉ nhìn status của group rồi áp dụng cùng trạng thái cho tất cả alert trong group.

### 7.3. Grafana Alerting

Grafana Alerting có các trạng thái như Normal, Pending, Alerting và Recovering tùy loại rule/cấu hình và phiên bản. Notification policy, grouping và repeat interval quyết định cách gửi thông báo; contact point là đích gửi. Kiểm tra payload thực tế và semantics của integration đang dùng trước khi ánh xạ trạng thái sang schema nội bộ.

Một lần rule trở về Normal có thể tạo notification resolved theo cấu hình. Gateway phải giữ fingerprint và labels tương ứng để cập nhật đúng incident. Không giả định tên trạng thái hoặc trường payload của Grafana giống hoàn toàn Alertmanager.

## 8. Runbook khi người trực nhận thông báo sau khi hệ thống đã phục hồi

1. **Xác định alert và thời điểm.** Ghi alert name, fingerprint, source, starts_at, observed_at, received_at, thời điểm notification tới kênh và incident liên quan.
2. **Kiểm tra trạng thái nguồn.** Xem alert còn firing không, có resolved mới hơn không, và telemetry có đang hoạt động bình thường không.
3. **Kiểm tra đường truyền.** Đối chiếu queue age, số lần retry, provider latency, rate limit, outage của gateway và dead-letter queue.
4. **Kiểm tra thứ tự event.** Xác định có firing/resolved đến ngược thứ tự, event duplicate hoặc generation mới hơn hay không.
5. **Cập nhật incident.** Nếu đã phục hồi, ghi nhận notification đến muộn, liên kết với resolved event và đóng theo quy trình incident; không thực hiện hành động phục hồi lần nữa.
6. **Nếu vẫn firing, xử lý như sự cố hiện tại.** Thông báo tới người trực kèm nhãn delivery delayed, tuổi sự kiện và trạng thái nguồn mới nhất.
7. **Sửa nguyên nhân pipeline.** Kiểm tra queue capacity, retry policy, provider limits, worker concurrency và freshness target.
8. **Xác nhận không còn message cũ.** Theo dõi queue và trạng thái incident tới khi các event pending được xử lý hoặc chuyển sang audit/DLQ đúng chính sách.

Người trực không nên chỉ dựa vào nội dung notification cũ để quyết định restart hoặc rollback. Mở dashboard và runbook, kiểm tra trạng thái mới nhất trước khi thực hiện hành động có tác động.

## 9. Đo lường thông báo lỗi thời

Theo dõi freshness như một SLI của alert pipeline:

| Chỉ số | Ý nghĩa |
|---|---|
| Notification age at delivery | Tuổi sự kiện khi tới kênh nhận. |
| Queue oldest age | Tuổi message lâu nhất đang chờ. |
| Expired notification count | Số notification vượt TTL. |
| Superseded event count | Số sự kiện cũ bị trạng thái mới hơn thay thế. |
| Stale firing suppressed | Số firing cũ bị suppress sau khi revalidate thấy đã resolved. |
| Revalidation success/failure | Khả năng kiểm tra trạng thái nguồn trước khi gửi. |
| Out-of-order event count | Số sự kiện tới không theo thứ tự trạng thái. |
| Duplicate event count | Số bản gửi lặp được deduplicate. |
| Late resolved count | Số resolved tới sau khi incident đã được cập nhật hoặc đóng. |
| Delivery latency p95/p99 | Độ trễ giao nhận ở các percentile cao. |

Phân đoạn theo source, severity, destination và loại notification. Tránh đưa fingerprint, request ID hoặc event ID làm nhãn metric vì sẽ tạo cardinality cao; lưu chúng trong log có cấu trúc hoặc trace.

Cảnh báo cho chính pipeline khi oldest message age vượt mục tiêu, expired count tăng đột biến, revalidation lỗi, out-of-order tăng hoặc notification critical bị trì hoãn. Cần có kênh giám sát độc lập để phát hiện khi alert pipeline không thể tự cảnh báo về lỗi của chính nó.

## 10. Kiểm thử tình huống phục hồi và gửi trễ

Kiểm thử end-to-end phải bao gồm cả tình huống hệ thống phục hồi trong lúc notification đang bị giữ hoặc retry.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Firing và resolved đều nằm trong queue trước khi worker chạy | Firing cũ được supersede hoặc revalidate; incident kết thúc đúng, không page lỗi thời. |
| Firing chậm nhưng nguồn vẫn firing | Gửi cảnh báo có thông tin độ trễ; không loại bỏ chỉ vì tuổi. |
| Resolved đến trước firing do retry | Firing cũ không mở lại trạng thái đã resolved. |
| Firing generation mới sau resolved cũ | Resolved cũ không đóng generation mới. |
| Cùng event được gửi lại nhiều lần | Deduplicate theo event identity/fingerprint và trạng thái. |
| Nguồn không truy cập được khi revalidate | Critical được giữ trong luồng ưu tiên hoặc chuyển triage; phát cảnh báo pipeline. |
| Telemetry mất dữ liệu sau phục hồi | Không coi no data là bằng chứng resolved. |
| Provider bị giới hạn hoặc outage | Queue và retry có giới hạn; freshness được đo và revalidate trước khi gửi. |
| Một alert trong group resolved, alert khác vẫn firing | Chỉ cập nhật alert đã resolved; giữ alert còn firing. |
| Clock skew giữa nguồn và gateway | Phát hiện lệch đồng hồ; không đảo thứ tự chỉ theo received_at. |
| Replay từ dead-letter queue | Idempotency ngăn tạo incident hoặc page trùng. |

Có thể dùng dữ liệu kiểm thử của Prometheus rule với promtool để xác nhận thời điểm pending, firing và resolved; sau đó kiểm tra receiver webhook và gateway bằng payload đã lưu. Môi trường thử phải kiểm chứng cả trạng thái rule lẫn hành vi delivery, vì test rule riêng không thể phát hiện lỗi queue hoặc thứ tự webhook.

## 11. Ví dụ: database phục hồi trước khi page được gửi

Lúc 09:00, cảnh báo database connection saturation chuyển sang firing. Alertmanager gửi webhook tới gateway nhưng worker đang bị giới hạn bởi nhà cung cấp paging. Message nằm trong queue tới 09:07. Trong lúc đó, đội database tăng capacity và trạng thái alert chuyển resolved lúc 09:04. Sự kiện resolved được gateway nhận lúc 09:05.

Khi worker xử lý message firing cũ lúc 09:07, nó tra cứu fingerprint và thấy trạng thái mới nhất là resolved. Gateway ghi nhận firing cũ là superseded, cập nhật incident đang mở với thời gian phục hồi 09:04 và không page nội dung lỗi thời. Nếu đội trực đã nhận một thông báo trước đó, gateway gửi cập nhật resolved theo policy. Queue vẫn lưu audit trail về thời điểm phát hiện, thời điểm nhận và lý do suppress.

Giả sử database lại bão hòa lúc 09:10. Đây là một generation mới. Alert mới được mở và page theo trạng thái mới; resolved của generation trước không được phép đóng incident mới. Cách xử lý này ngăn thông báo cũ làm nhiễu đội trực mà vẫn giữ được cảnh báo khi sự cố thực sự tái diễn.

## 12. Checklist thiết kế và vận hành

- [ ] Phân biệt alert state, notification event, delivery attempt và incident.
- [ ] Mỗi sự kiện có fingerprint ổn định và timestamp nguồn/nhận rõ ràng.
- [ ] Có event identity hoặc generation để deduplicate và xử lý sự kiện đến sai thứ tự.
- [ ] Freshness target và TTL được đặt theo severity, mục đích và SLO giao nhận.
- [ ] Notification quá hạn được revalidate; tuổi cao không tự động đồng nghĩa đã resolved.
- [ ] Firing còn đúng vẫn được gửi với thông tin delivery delayed.
- [ ] Resolved cập nhật đúng fingerprint/generation và không đóng một firing mới.
- [ ] Queue có priority, retry bounded, backoff, compaction phù hợp và DLQ.
- [ ] Audit trail vẫn giữ sự kiện bị expired hoặc superseded.
- [ ] No data, lỗi telemetry và trạng thái không xác định không bị diễn giải thành phục hồi.
- [ ] Có metric cho queue age, expired, superseded, revalidation và out-of-order.
- [ ] Đã kiểm thử recovery trong queue, event đảo thứ tự, duplicate, clock skew và provider outage.
- [ ] Runbook hướng dẫn người trực xác minh trạng thái hiện tại trước khi hành động.

Thông báo chỉ nên tới người trực khi nó còn phản ánh một trạng thái cần chú ý hoặc mang thông tin phục hồi cần thiết. Freshness policy, revalidation, state ordering và audit trail giúp pipeline xử lý đúng cả sự kiện đến trễ lẫn sự cố tái diễn, bảo vệ niềm tin của người trực vào cảnh báo.
