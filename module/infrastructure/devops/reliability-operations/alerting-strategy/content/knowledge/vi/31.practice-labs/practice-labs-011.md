# Lab: Kiểm thử mất đường gửi bằng tín hiệu kiểm tra độc lập

## 1. Mục tiêu thực hành

Một alert có thể được đánh giá thành công nhưng không tới người trực vì route sai, notifier bị lỗi, provider timeout, credential hết hạn hoặc thiết bị nhận không truy cập được. Nếu mọi cảnh báo kiểm tra sức khỏe của pipeline đều đi qua chính pipeline đó, khi đường gửi hỏng hệ thống có thể im lặng hoàn toàn. Lab này xây một tín hiệu canary đi qua đường cảnh báo chính và một watchdog nằm ngoài failure domain đó để phát hiện khi receipt không đến đúng hạn.

Sau lab, người học có thể:

- Vẽ và xác định các failure domain trên đường gửi alert.
- Tạo một canary có lịch gửi đều đặn qua collection, evaluation, routing và delivery.
- Ghi nhận receipt tại điểm nhận và xác minh ACK theo một deadline rõ ràng.
- Dùng watchdog độc lập để phát hiện canary bị mất.
- Phân biệt lỗi nguồn canary, lỗi pipeline và lỗi kênh cảnh báo độc lập.
- Mô phỏng mất đường gửi trong môi trường thử nghiệm, thu thập bằng chứng và khôi phục an toàn.

**Thời lượng gợi ý:** 90–150 phút. **Môi trường:** staging hoặc sandbox có receiver dành riêng cho kiểm thử. Không chủ động chặn provider, revoke credential hay làm gián đoạn kênh page production trong bài thực hành này.

## 2. Bối cảnh và kiến trúc lab

Giả sử service `checkout` dùng Prometheus để thu thập metric, rule evaluator tạo alert, Alertmanager định tuyến và một paging provider chuyển thông báo tới người trực. Ta thêm một canary riêng cho alert pipeline:

```mermaid
flowchart LR
    subgraph Main["Đường cảnh báo chính cần kiểm thử"]
      A[Canary exporter] --> B[Prometheus scrape]
      B --> C[TSDB]
      C --> D[Rule evaluator]
      D --> E[Alertmanager route]
      E --> F[Notifier]
      F --> G[Test receiver / paging provider]
      G --> H[Receipt endpoint]
    end
    subgraph Independent["Đường kiểm tra độc lập"]
      I[Canary source heartbeat] --> J[External watchdog]
      H --> J
      J --> K[Out-of-band alert channel]
      K --> L[Secondary responder]
    end
```

Canary exporter phát heartbeat theo lịch và được thu thập bằng pipeline cần kiểm thử. Alert rule phát cảnh báo canary khi heartbeat còn mới; Alertmanager gửi định kỳ tới test receiver. Receiver ghi receipt bền vững và gửi xác nhận tới watchdog. Watchdog kiểm tra hai điều kiện độc lập: nguồn canary còn sống và receipt từ đường cảnh báo chính còn mới. Khi nguồn còn sống nhưng receipt biến mất, watchdog kết luận có khả năng đường chính bị gián đoạn và phát cảnh báo qua kênh ngoài.

Watchdog không được chạy trên cùng Prometheus, evaluator, Alertmanager, notifier hoặc provider đang được kiểm thử. Nếu nó dùng cùng các thành phần đó để phát cảnh báo lỗi, lỗi chung có thể làm cả tín hiệu kiểm tra lẫn cảnh báo kiểm tra biến mất.

## 3. Phân biệt ba loại probe

Lab dùng ba phép kiểm tra có phạm vi khác nhau:

| Probe | Đường đi | Phần được kiểm tra |
|---|---|---|
| End-to-end canary | Exporter → scrape → storage → evaluation → routing → notifier → receiver | Toàn bộ đường chính từ thu thập tới điểm nhận |
| Direct delivery probe | Synthetic sender → notifier/contact point → receiver | Khoanh vùng chặng định tuyến/gửi, bỏ qua collection và rule evaluation |
| Independent watchdog | Nguồn canary + receipt → hệ thống ngoài → kênh ngoài | Phát hiện canary hoặc receipt bị mất và báo lỗi qua failure domain khác |

Direct delivery probe không thay thế end-to-end canary. Nếu direct probe thành công nhưng end-to-end receipt mất, hãy tập trung vào collection, storage, query, evaluator hoặc route. Nếu cả hai mất, nghi ngờ notifier/provider/receiver hoặc dependency dùng chung. Watchdog là cơ chế phát hiện; bản thân nó không tự xác định chính xác chặng hỏng.

## 4. Điều kiện an toàn trước khi bắt đầu

Trước khi tạo lỗi có kiểm soát, xác nhận:

- Có staging/sandbox và test receiver riêng; test message không được page nhầm người trực production.
- Có người sở hữu lab, người quan sát và người có quyền dừng thử nghiệm.
- Đã xác định endpoint, account, namespace, route và credential chỉ dành cho test.
- Có baseline bình thường của canary và watchdog ít nhất 5–10 phút.
- Có kênh liên lạc ngoài đường chính để dừng lab nếu có ảnh hưởng ngoài dự kiến.
- Có cách khôi phục cấu hình, rule, route, network policy và credential test.
- Không sử dụng customer data, secret thật hoặc payload chứa token.
- Đã thông báo cho đội liên quan nếu test có thể tạo notification hoặc log sự kiện.

**Stop condition:** dừng ngay nếu notification test đi tới người nhận production ngoài kế hoạch, có dấu hiệu ảnh hưởng traffic người dùng, backlog tăng ngoài giới hạn lab, credential thật bị thay đổi hoặc watchdog không thể phát cảnh báo qua kênh độc lập.

## 5. Chuẩn bị các thành phần và dữ liệu

Tạo các thành phần sau trong môi trường thử nghiệm:

| Thành phần | Cấu hình tối thiểu | Owner trong lab |
|---|---|---|
| Canary exporter | Phát heartbeat timestamp/sequence mỗi 30 giây | Observability lab owner |
| Prometheus | Scrape exporter mỗi 15 giây; lưu metric canary | Metrics owner |
| Alert rule | Đánh giá heartbeat freshness | Rule/evaluation owner |
| Alertmanager | Route alert canary tới test receiver, repeat interval phù hợp | Routing owner |
| Test receiver | Nhận firing notification, ghi receipt có thời gian | Delivery test owner |
| Independent watchdog | Theo dõi source heartbeat và receipt age | Monitoring owner |
| Out-of-band channel | Kênh độc lập để báo mất receipt | Secondary responder |

Đặt một `pipeline_id` ổn định như `primary-staging`. Không đưa mỗi lần chạy vào label metric vì sẽ tạo cardinality cao; `run_id` duy nhất có thể nằm trong payload/annotation/receipt. Đồng bộ đồng hồ các thành phần bằng NTP hoặc dịch vụ time sync và ghi nhận timezone UTC.

## 6. Thiết kế heartbeat và receipt

Canary exporter có thể phát hai metric:

```text
alert_pipeline_canary_heartbeat 1
alert_pipeline_canary_last_emit_timestamp_seconds 1796126400
```

Các label nên ổn định và ít cardinality, ví dụ `pipeline`, `environment` và `service`. Timestamp phải là Unix time theo giây. Không dùng token, email cá nhân, request ID hoặc secret làm label.

Mỗi lần receiver nhận notification ở trạng thái `firing`, nó ghi một receipt gồm:

```json
{
  "pipeline_id": "primary-staging",
  "alert_name": "AlertPipelineCanary",
  "state": "firing",
  "received_at": "2026-12-01T10:00:30Z",
  "provider_message_id": "test-message-reference",
  "run_id": "lab-run-20261201-01"
}
```

Ví dụ trên là payload minh họa; không ghi credential hoặc dữ liệu người dùng. Receiver chỉ xác nhận receipt sau khi đã ghi bền vững. HTTP 2xx từ adapter chỉ được xem là bằng chứng receiver chấp nhận request theo hợp đồng; receipt được lưu và quan sát độc lập mới xác nhận message tới điểm nhận của lab.

Không tính notification `resolved` là heartbeat thành công. Khi exporter mất hoặc metric stale, alert có thể resolve; receipt `resolved` cần được ghi nhận để điều tra nhưng không được làm mới thời điểm receipt của trạng thái `firing`.

## 7. Cấu hình alert rule canary

Ví dụ rule Prometheus phát cảnh báo khi heartbeat mới hơn 90 giây:

```yaml
groups:
  - name: alert-pipeline-canary
    interval: 30s
    rules:
      - alert: AlertPipelineCanary
        expr: |
          time() - alert_pipeline_canary_last_emit_timestamp_seconds < 90
        for: 0m
        labels:
          severity: info
          signal_type: canary
          pipeline: primary-staging
          environment: staging
          team: observability
        annotations:
          summary: "Canary kiểm tra đường cảnh báo staging"
          description: "Heartbeat gần nhất tại Unix timestamp {{ $value }}; xác nhận receipt tại test receiver."
          runbook_url: "https://runbooks.example/alert-pipeline-canary"
```

Tên metric, label và rule group phải khớp exporter thực tế. Biểu thức chỉ cho biết heartbeat còn mới tại thời điểm query. Nếu series biến mất hoàn toàn, phép so sánh không trả series; cần thêm rule riêng cho missing series hoặc inventory check. Có thể dùng `absent()` cho một series kỳ vọng, nhưng phải kiểm tra hành vi khi target discovery bị thay đổi.

Để receiver nhận receipt định kỳ khi alert vẫn firing, cấu hình route test riêng với `repeat_interval` phù hợp, ví dụ 1 phút trong lab. Kiểm tra semantics group timing của Alertmanager phiên bản đang chạy. Không sửa repeat interval của route production chỉ để chạy bài thực hành.

## 8. Cấu hình route và test receiver

Tạo route chỉ match `pipeline="primary-staging"` hoặc nhãn canary tương đương. Route này dùng cùng Alertmanager/notifier và cùng logic route mà lab muốn kiểm tra, nhưng receiver đích là endpoint test có thể quan sát receipt. Giữ `group_by` ổn định để alert canary không tạo một nhóm mới mỗi chu kỳ.

Các điểm cần xác minh:

- Alert có match route test dự kiến hay rơi vào default receiver?
- `group_wait`, `group_interval` và `repeat_interval` có cho phép receipt đến trong deadline không?
- Inhibition hoặc silence có vô tình chặn canary không?
- Receiver có phân biệt `firing` và `resolved` không?
- Receiver có ghi `received_at`, trạng thái và message ID trước khi trả success không?
- Có giới hạn rate và TTL cho receipt để tránh dữ liệu cũ được dùng lại không?

Không tạo silence rộng để giảm nhiễu trong lúc lab. Nếu cần loại canary khỏi kênh vận hành, route nó vào test receiver riêng thay vì tắt alert pipeline.

## 9. Thiết lập independent watchdog

Watchdog chạy trên một nền tảng ngoài đường chính, ví dụ một scheduled worker ở account/region riêng hoặc một dịch vụ synthetic monitoring độc lập. Nó kiểm tra:

1. `source_last_seen`: thời điểm watchdog gần nhất nhận heartbeat trực tiếp từ canary source qua một đường quan sát độc lập.
2. `receipt_last_seen`: thời điểm gần nhất test receiver ghi nhận notification `firing` từ đường chính.
3. `watchdog_last_run`: thời điểm watchdog thực hiện lần kiểm tra gần nhất.
4. `out_of_band_delivery`: kết quả gửi cảnh báo watchdog tới secondary destination.

Ví dụ policy:

| Điều kiện | Kết luận | Hành động |
|---|---|---|
| Source heartbeat mới, receipt mới | Đường chính đang hoạt động | Không phát cảnh báo lỗi |
| Source heartbeat mới, receipt quá hạn | Có khả năng mất đường chính | Phát page qua kênh ngoài |
| Source heartbeat quá hạn | Canary source/đường độc lập bị lỗi | Báo monitoring owner; trạng thái kiểm thử không xác định |
| Watchdog không chạy hoặc không gửi được | Cơ chế kiểm tra độc lập có vấn đề | Dùng watchdog thứ hai hoặc kiểm tra thủ công theo lịch |
| Receipt mới nhưng direct probe thất bại | Đường chính vẫn có canary, một phần delivery path có thể lỗi | Điều tra theo phạm vi probe và endpoint |

Watchdog phải dùng thời gian receipt do receiver ghi, không dùng timestamp do sender tự khai báo làm bằng chứng giao hàng. Giới hạn quyền ghi receipt và xác thực nguồn để tránh một hệ thống khác giả mạo heartbeat.

## 10. Đặt deadline và ngưỡng phát hiện

Chọn chu kỳ canary, repeat interval và timeout dựa trên mục tiêu phát hiện. Ví dụ trong lab:

| Tham số | Giá trị minh họa | Ý nghĩa |
|---|---:|---|
| Canary exporter interval | 30 giây | Tạo heartbeat mới |
| Prometheus scrape interval | 15 giây | Thu thập heartbeat |
| Alert evaluation interval | 30 giây | Đánh giá freshness |
| Alertmanager repeat interval | 1 phút | Gửi receipt lặp khi canary firing |
| Watchdog poll interval | 15 giây | Kiểm tra source và receipt |
| Receipt timeout | 150 giây | Xác định receipt quá hạn |
| Out-of-band escalation | Trong 30 giây sau timeout | Báo đường gửi có thể bị mất |

Các con số là ví dụ cho staging. Deadline thực tế phải bao gồm scrape/evaluation delay, group wait, repeat interval, provider latency và jitter. Không đặt timeout nhỏ hơn chu kỳ gửi hợp lệ, nếu không watchdog sẽ báo giả. Với mục tiêu phát hiện trong 3 phút, có thể bắt đầu bằng receipt timeout 2–3 chu kỳ và đo p95/p99 thực tế trước khi chốt.

## 11. Baseline: xác minh đường bình thường trước khi gây lỗi

Chạy canary ít nhất 5–10 phút mà không fault injection. Ghi lại:

- Số lần source heartbeat được phát và được watchdog nhìn thấy.
- Số lần alert evaluation thành công.
- Thời điểm alert chuyển firing và thời điểm receiver ghi receipt.
- Độ trễ từ emit tới receipt: p50, p95 và max.
- Số lần retry, notification duplicate và provider error.
- Watchdog poll duration và out-of-band channel health.
- Số receipt `resolved` và cách chúng được phân loại.

Baseline chỉ đạt nếu receipt đều đặn, độ trễ nằm trong deadline, không có duplicate bất thường và watchdog không phát cảnh báo sai. Nếu đường chính chưa ổn định khi không có lỗi, chưa được tiếp tục fault injection.

## 12. Bài thử A — Mất collector hoặc scrape

**Mục đích:** kiểm tra watchdog nhận ra canary source vẫn phát heartbeat nhưng đường thu thập chính không chuyển dữ liệu tới evaluator.

**Thực hiện trong staging:**

1. Ghi nhận source heartbeat và receipt baseline.
2. Dùng test namespace để tạm dừng scrape target canary hoặc áp dụng network rule chỉ cho endpoint test.
3. Không dừng Prometheus production hoặc collector dùng chung.
4. Quan sát metric freshness, rule state và receipt age.
5. Xác nhận watchdog phát out-of-band alert khi receipt vượt timeout.
6. Khôi phục scrape và xác nhận receipt mới xuất hiện, watchdog resolve theo policy.

**Kỳ vọng:** source heartbeat vẫn mới; Prometheus không nhận sample mới; alert canary có thể resolve hoặc không được cập nhật; receipt firing ngừng; watchdog báo mất đường chính. Nếu source heartbeat cũng mất, bài test không chứng minh collector failure.

## 13. Bài thử B — Query/evaluation không chạy

**Mục đích:** kiểm tra trường hợp telemetry đã được thu thập nhưng rule không được đánh giá hoặc evaluator bị lỗi.

**Thực hiện trong staging:**

1. Xác nhận source heartbeat và metric trong TSDB vẫn cập nhật.
2. Dùng một rule group test riêng; mô phỏng query timeout hoặc tạm disable đúng group test.
3. Không sửa rule group chứa alert production.
4. Theo dõi evaluation error, last evaluation timestamp và receipt age.
5. Xác nhận watchdog báo khi không có receipt trong deadline.
6. Bỏ fault injection, reload rule hợp lệ và kiểm tra các chu kỳ evaluation liên tiếp.

**Kỳ vọng:** source và TSDB khỏe nhưng alert canary không tạo receipt mới. Direct delivery probe ở bài thử E có thể vẫn thành công, giúp khoanh vùng lỗi ở query/evaluation hoặc route phía trước notifier.

## 14. Bài thử C — Mất route hoặc notification policy

**Mục đích:** xác nhận alert đã firing nhưng không đi tới test receiver do route mismatch, silence hoặc inhibition.

**Thực hiện trong staging:**

1. Xác nhận alert state là firing và evaluation timestamp mới.
2. Thay đổi matcher của route test để alert không còn match, hoặc tạo silence giới hạn đúng fingerprint và TTL ngắn.
3. Ghi lại route match, silence/inhibition state và thời điểm thay đổi.
4. Xác nhận receipt không đến và watchdog phát cảnh báo ngoài.
5. Khôi phục matcher/policy, xóa silence test và kiểm tra receipt trở lại.

**Kỳ vọng:** query và evaluator vẫn hoạt động; alert firing tồn tại nhưng không có receipt tại receiver. Không tạo silence không có expiry và không dùng matcher có thể tác động alert production.

## 15. Bài thử D — Mất notifier/provider/destination

**Mục đích:** kiểm tra mất đường gửi sau khi route đã chọn receiver.

**Thực hiện trong staging:**

1. Giữ nguyên rule, evaluator và route test.
2. Chuyển test receiver sang endpoint blackhole trong sandbox hoặc áp dụng fault proxy cho riêng test destination.
3. Mô phỏng một lỗi mỗi lần: timeout, HTTP 5xx hoặc rate limit 429.
4. Theo dõi notification attempts, queue depth, retries, response code và receipt age.
5. Xác nhận watchdog gửi out-of-band alert qua provider/kênh độc lập.
6. Khôi phục endpoint, kiểm tra queue drain và dedupe để không gửi một loạt page trùng.

**Kỳ vọng:** alert state và route vẫn đúng; notifier có attempt/failure evidence; receiver không ghi receipt; watchdog báo mất đường gửi. HTTP 2xx chỉ là provider/endpoint acceptance theo hợp đồng, không thay thế receipt hoặc human ACK.

## 16. Bài thử E — Direct delivery probe để khoanh vùng

Tạo một synthetic sender riêng gửi một test notification tới cùng notifier/contact point và test receiver, bỏ qua metric collection và rule evaluation. Gắn `probe_type=direct-delivery` trong payload test, không dùng label cardinality cao trong metrics.

Đọc kết quả kết hợp:

| End-to-end canary | Direct delivery probe | Nhận định ban đầu |
|---|---|---|
| Thành công | Thành công | Đường chính và delivery path đang hoạt động |
| Thất bại | Thành công | Nghi collection, storage, query, evaluator hoặc routing |
| Thất bại | Thất bại | Nghi notifier, provider, receiver hoặc dependency dùng chung; cần xem thêm logs/metrics |
| Thành công | Thất bại | Probe trực tiếp có thể sai cấu hình hoặc một nhánh delivery riêng bị lỗi; không kết luận toàn pipeline mất |

Direct probe phải dùng test contact point và có rate limit. Nó chỉ khoanh vùng; không được gửi trực tiếp tới số điện thoại/email thật nếu chưa được phê duyệt.

## 17. Bài thử F — Làm hỏng kênh watchdog để kiểm tra tính độc lập

Đây là bài kiểm tra riêng và chỉ thực hiện nếu có một kênh watchdog thứ hai hoặc người giám sát thủ công.

1. Xác nhận watchdog primary đang nhận source heartbeat và receipt.
2. Trong sandbox, làm test endpoint của watchdog primary không truy cập được.
3. Xác nhận watchdog secondary hoặc quy trình giám sát thủ công phát hiện heartbeat watchdog bị mất.
4. Kiểm tra cảnh báo này đi qua một failure domain khác với kênh chính.
5. Khôi phục endpoint và xác nhận watchdog primary hoạt động lại.

Nếu không có watchdog thứ hai, không chủ động làm hỏng watchdog duy nhất. Ghi nhận đây là một single point of failure và tạo follow-up để thiết kế giám sát watchdog độc lập.

## 18. Bảng kết quả cần ghi cho từng bài thử

| Trường | Giá trị cần ghi |
|---|---|
| `test_id` | ID duy nhất của lần thử |
| `fault_injected_at` | Thời điểm tạo lỗi theo UTC |
| `fault_domain` | Collector, storage, evaluator, router, notifier, provider hoặc receiver |
| `source_last_seen` | Heartbeat nguồn gần nhất mà watchdog thấy |
| `last_evaluation_at` | Lần đánh giá gần nhất |
| `alert_state` | Normal, Pending, Firing, Resolved, Error hoặc No Data |
| `last_receipt_at` | Receipt firing gần nhất ở receiver |
| `watchdog_fired_at` | Thời điểm watchdog phát hiện mất receipt |
| `out_of_band_received_at` | Thời điểm kênh ngoài nhận cảnh báo |
| `restored_at` | Thời điểm khôi phục đường chính |
| `first_receipt_after_restore` | Receipt đầu tiên sau phục hồi |
| `duplicate_count` | Số notification/receipt trùng |
| `result` | PASS, FAIL hoặc INCONCLUSIVE |

Không dùng thời gian do máy phát lỗi tự khai làm `received_at`. Lấy timestamp từ watchdog/receiver và ghi nguồn đồng hồ để có thể tính độ trễ đáng tin cậy.

## 19. Tiêu chí PASS/FAIL

**PASS** khi tất cả điều kiện liên quan tới bài thử đều thỏa:

- Canary bình thường tạo receipt trong deadline đã công bố.
- Watchdog phân biệt được source heartbeat còn sống với receipt bị mất.
- Khi đường chính bị gián đoạn, watchdog phát cảnh báo qua kênh ngoài trong ngưỡng mục tiêu.
- Cảnh báo watchdog chỉ rõ pipeline, thời điểm receipt cuối, source heartbeat và failure domain nghi ngờ.
- Direct delivery probe và end-to-end canary cho kết quả đủ để khoanh vùng.
- Sau khôi phục, receipt trở lại và watchdog resolve đúng; không phát lặp vô hạn.
- Không có production receiver hoặc người dùng thật bị tác động ngoài phạm vi.

**FAIL** nếu receipt mất mà watchdog không báo; watchdog dùng chính đường gửi đang kiểm thử; source heartbeat mất nhưng bị kết luận nhầm là notifier failure; watchdog báo giả khi pipeline khỏe; hoặc cảnh báo ngoài không tới secondary destination.

**INCONCLUSIVE** nếu canary source, đồng hồ, watchdog hoặc kênh độc lập không đủ khỏe để xác định lỗi chính. Không ghi INCONCLUSIVE thành PASS.

## 20. Đo thời gian phát hiện và phục hồi

Các chỉ số tối thiểu:

\[
\text{Receipt latency} = t_{receipt} - t_{canary\_emit}
\]

\[
\text{Loss detection time} = t_{watchdog\_fired} - t_{last\_valid\_receipt}
\]

\[
\text{Recovery time} = t_{first\_receipt\_after\_restore} - t_{restore}
\]

Đo p50/p95/max receipt latency trong trạng thái bình thường, thời gian phát hiện mất receipt, thời gian out-of-band delivery và thời gian phục hồi. So sánh với mục tiêu vận hành đã định nghĩa. Một watchdog phát hiện nhanh nhưng không gửi được cảnh báo ngoài vẫn chưa đạt yêu cầu.

## 21. Khôi phục và đóng lab

Sau mỗi fault injection:

1. Gỡ network rule, proxy fault, silence hoặc route test đã thay đổi.
2. Bật lại scrape target, rule group và receiver endpoint.
3. Xác nhận query/evaluation thành công qua nhiều chu kỳ.
4. Xác nhận alert canary firing được route tới test receiver và receipt mới được lưu.
5. Kiểm tra queue/retry/DLQ đã drain hoặc được xử lý theo policy; không replay message cũ gây page trùng.
6. Xác nhận watchdog hết cảnh báo và không còn stale receipt được xem là mới.
7. Thu hồi test credential hoặc token tạm nếu có.
8. Xóa dữ liệu/test receiver theo retention đã thống nhất và lưu evidence cần thiết.
9. Khôi phục cấu hình baseline và ghi người xác nhận.

Không đóng lab chỉ vì endpoint trả 200. Cần có receipt mới từ end-to-end canary và xác nhận kênh watchdog vẫn độc lập, hoạt động.

## 22. Runbook khi watchdog báo mất receipt

Khi nhận cảnh báo `AlertPipelineCanaryReceiptMissing`:

1. Xem `pipeline_id`, `source_last_seen`, `last_receipt_at` và `watchdog_fired_at`.
2. Nếu source heartbeat stale, kiểm tra canary emitter và đường heartbeat độc lập trước.
3. Nếu source còn mới, kiểm tra scrape/ingest freshness.
4. Kiểm tra query/evaluation state, last evaluation và error/no-data.
5. Nếu alert firing, kiểm tra route match, group timing, inhibition và silence.
6. Kiểm tra notifier attempts, queue, retries, credential, DNS/TLS và provider response.
7. Kiểm tra receiver logs và durable receipt store.
8. Dùng direct delivery probe để xác định nhánh gửi có hoạt động không.
9. Duy trì cảnh báo qua out-of-band channel cho tới khi có receipt mới hợp lệ.
10. Sau phục hồi, kiểm tra receipt mới, ACK, duplicate và nguyên nhân gốc; ghi incident timeline.

Không tự động tắt cảnh báo watchdog sau một lần receipt đến muộn. Cần kiểm tra độ ổn định qua số chu kỳ liên tiếp đã quy định.

## 23. Báo cáo kết quả thực hành

```text
Lab ID / người thực hiện / người giám sát:
Environment / pipeline_id:
Sơ đồ đường chính và watchdog:
Failure domains chung đã loại trừ:
Canary interval / scrape interval / evaluation interval:
Repeat interval / receipt timeout / escalation deadline:
Out-of-band channel và secondary owner:
Baseline duration / receipt latency p50-p95-max:
Test case / fault domain:
Fault injected at / restored at:
Source heartbeat last seen:
Last valid receipt:
Watchdog fired at:
Out-of-band received at:
First receipt after restore:
Direct delivery probe result:
Duplicate/retry/queue observations:
PASS / FAIL / INCONCLUSIVE:
Evidence links / logs / timestamps:
Unexpected impact / stop condition:
Follow-up owner / due date:
Reviewer / sign-off:
```

## 24. Tự đánh giá sau lab

1. Nếu canary source vẫn phát heartbeat nhưng không có receipt, những failure domain nào cần kiểm tra trước?
2. Vì sao một heartbeat được tạo bởi chính evaluator không đủ độc lập để phát hiện evaluator chết?
3. HTTP 2xx từ provider chứng minh điều gì và không chứng minh điều gì?
4. Làm thế nào phân biệt canary source down với đường gửi chính down?
5. Vì sao receipt `resolved` không được làm mới heartbeat delivery của trạng thái `firing`?
6. Direct delivery probe thành công trong khi end-to-end canary thất bại gợi ý lỗi ở nhóm thành phần nào?
7. Những dependency nào có thể làm primary và out-of-band channel cùng thất bại?
8. Điều kiện nào khiến kết quả phải là INCONCLUSIVE thay vì PASS?

**Kết quả mong đợi:** người học chứng minh được đường gửi chính có thể được kiểm tra từ đầu tới điểm nhận, việc mất receipt được phát hiện bởi một watchdog độc lập, và cảnh báo về mất đường gửi có thể tới một kênh khác trong deadline đã định. Tín hiệu độc lập chỉ có giá trị khi nó có nguồn, đường quan sát, nơi lưu receipt và kênh báo lỗi không cùng phụ thuộc vào thành phần đang được kiểm thử.
