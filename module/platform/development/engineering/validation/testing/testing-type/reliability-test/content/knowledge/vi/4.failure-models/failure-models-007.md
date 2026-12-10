# Phân biệt sự cố được phát hiện với sự cố âm thầm

Một dịch vụ có thể ngừng trả lời và lập tức tạo cảnh báo, nhưng cũng có thể tiếp tục trả HTTP 200 trong khi bỏ sót một phần dữ liệu, trả kết quả cũ hoặc ghi nhận sai trạng thái nghiệp vụ. Trường hợp thứ hai nguy hiểm vì hệ thống trông vẫn khỏe: request hoàn tất, log không có exception và dashboard khả dụng không đổi, trong khi người dùng đã nhận kết quả sai.

Trong kiểm thử độ tin cậy, cần phân biệt **sự cố được phát hiện** với **sự cố âm thầm** để đánh giá cả khả năng vận hành lẫn tính đúng đắn của dịch vụ. Phạm vi module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` bao gồm SLI/SLO, chạy dài hạn, fault injection, failover, lỗi dependency, quá tải, tính nhất quán dữ liệu và bằng chứng phục hồi theo RTO/RPO. Bài học này tập trung vào cách nhận biết tín hiệu, tìm khoảng trống phát hiện và thiết kế phép thử chứng minh hệ thống không che giấu sai lệch.

## 1. Sự cố được phát hiện và sự cố âm thầm

**Sự cố được phát hiện (detected failure)** là failure đã tạo ra tín hiệu mà hệ thống quan sát hoặc quy trình vận hành có thể nhận biết. Ví dụ: request trả 5xx, timeout vượt ngưỡng, tiến trình dừng, queue tăng bất thường hoặc health check thất bại. Tín hiệu có thể là log, metric, trace, sự kiện nền tảng hoặc cảnh báo do người dùng báo về.

**Sự cố âm thầm (silent failure)** là failure xảy ra nhưng không được cơ chế phát hiện hiện tại nhận diện kịp thời. Dịch vụ có thể vẫn phản hồi và các chỉ số tổng thể có vẻ bình thường. Ví dụ:

- API trả 200 nhưng một phần bản ghi bị bỏ khỏi kết quả.
- Một consumer xác nhận message đã xử lý dù thay đổi chưa được lưu bền vững.
- Replica hoặc cache trả dữ liệu cũ mà không có chỉ báo độ mới.
- Một phép chuyển đổi đơn vị hoặc ánh xạ trường dữ liệu sai nhưng vẫn tạo payload hợp lệ.
- Một sự kiện bị mất giữa hai hệ thống mà không có exception hoặc cảnh báo về khoảng trống sequence.
- Báo cáo chạy thành công nhưng bỏ sót một nhóm tenant hoặc một phân vùng dữ liệu.

Sự khác biệt nằm ở khả năng nhận biết, không chỉ ở mức độ nghiêm trọng. Một lỗi âm thầm có thể gây thiệt hại lớn hơn một lỗi hiển thị rõ ràng vì nó tiếp tục tồn tại và lan sang các hệ thống phụ thuộc. Ngược lại, một lỗi được phát hiện sớm có thể được cô lập trước khi tạo tác động đáng kể.

| Khía cạnh | Sự cố được phát hiện | Sự cố âm thầm |
|---|---|---|
| Biểu hiện | Có tín hiệu bất thường rõ ràng như timeout, 5xx, process down | Có thể trả kết quả hợp lệ về giao thức nhưng sai về nội dung hoặc nghiệp vụ |
| Quan sát | Log, metric, trace hoặc health check thường cho thấy bất thường | Tín hiệu hiện có có thể không thay đổi hoặc không đủ nhạy |
| Phát hiện | Alert hoặc người vận hành nhận biết trong thời gian xác định | Có thể chỉ được phát hiện qua đối soát, khiếu nại hoặc kiểm tra độc lập |
| Rủi ro | Dịch vụ ngừng hoặc suy giảm nhìn thấy được | Sai lệch tích lũy, lan truyền và khó xác định thời điểm bắt đầu |
| Bằng chứng cần có | Thời điểm phát hiện, phạm vi, thời gian gián đoạn và phục hồi | Invariant, đối chiếu nguồn chuẩn, sequence, checksum, freshness và audit trail |

Không phải mọi bất thường không có cảnh báo đều là silent failure. Có thể chưa có failure, hoặc phép đo chưa được thiết kế để quan sát hành vi đó. Vì vậy, phải xác định hợp đồng đúng của dịch vụ trước khi kết luận một kết quả là sai.

## 2. Vì sao failure có thể không tạo ra tín hiệu

Một failure có thể âm thầm khi tín hiệu quan sát chỉ phản ánh hoạt động kỹ thuật, trong khi hợp đồng của dịch vụ bao gồm kết quả nghiệp vụ và dữ liệu. Một endpoint trả 200 chứng minh tầng HTTP đã trả lời; nó không chứng minh đơn hàng được tạo đúng, dữ liệu đầy đủ hoặc thay đổi đã tồn tại sau failover.

Các khoảng trống thường gặp:

- **Chỉ đo liveness:** tiến trình còn sống nhưng không hoàn thành công việc đúng. Liveness không thay thế readiness hoặc kiểm tra hành trình đầu cuối.
- **Chỉ đo mã phản hồi:** response thành công nhưng kết quả sai, thiếu hoặc cũ.
- **Không kiểm tra tính đầy đủ:** hệ thống đếm số request nhưng không biết một event hoặc bản ghi bị mất trên đường truyền.
- **Không kiểm tra tính nhất quán:** mỗi thành phần đều khỏe riêng lẻ nhưng dữ liệu giữa chúng không khớp.
- **Thiếu đối chiếu độc lập:** chính thành phần tạo dữ liệu cũng tự báo rằng dữ liệu đúng, không có nguồn khác xác minh.
- **Sampling hoặc tổng hợp quá mạnh:** tín hiệu hiếm, lỗi tập trung vào một tenant hoặc một phân vùng bị chìm trong số liệu chung.
- **Giám sát bị lỗi cùng hệ thống:** pipeline metrics, log hoặc alert ngừng thu thập nên dashboard không cập nhật, nhưng trạng thái cũ vẫn trông bình thường.
- **Ngưỡng cảnh báo không phù hợp:** cảnh báo chỉ kích hoạt khi tỷ lệ lỗi hoặc độ trễ vượt ngưỡng, trong khi dữ liệu sai không được đo.

Một điểm cần kiểm tra là **monitoring blind spot**: vùng hành vi mà hệ thống giám sát không quan sát được. Ví dụ, nếu chỉ thu metric tại gateway, nhóm có thể thấy request đã hoàn tất mà không biết consumer phía sau đã ghi dữ liệu thành công hay chưa.

## 3. Lần theo chuỗi từ fault đến tác động chưa được nhận biết

Failure âm thầm vẫn có nguyên nhân, trạng thái sai lệch và tác động. Khác biệt là bước phát hiện bị thiếu hoặc đến muộn.

```mermaid
flowchart TD
    F[Fault: lỗi mã, cấu hình, mạng hoặc dữ liệu] --> E[Error: trạng thái nội bộ sai lệch]
    E --> S[Failure: vi phạm hợp đồng dịch vụ]
    S --> U[Ảnh hưởng người dùng hoặc dữ liệu]
    S --> D{Có detector phù hợp?}
    D -->|Có| A[Metric, log, trace hoặc đối soát phát hiện]
    A --> R[Cảnh báo, cô lập và xử lý]
    D -->|Không| H[Failure âm thầm tiếp tục tồn tại]
    H --> L[Phát hiện muộn qua đối soát hoặc phản ánh]
    L --> R
```

Ví dụ: một consumer nhận event `OrderPaid`, cập nhật trạng thái đơn hàng trong bộ nhớ rồi ACK message trước khi transaction commit. Tiến trình dừng ngay sau ACK. Broker không gửi lại message vì nó đã được xác nhận; consumer vẫn có thể được health check đánh giá là khỏe khi chạy lại. Nếu không có đối soát giữa sổ thanh toán và trạng thái đơn hàng, hệ thống có thể giữ đơn ở trạng thái chưa thanh toán trong thời gian dài.

Khi phân tích tình huống như vậy, cần xác định fault ban đầu, trạng thái sai lệch đầu tiên, nơi failure vi phạm hợp đồng, detector nào có thể nhận biết và khoảng thời gian từ khi xảy ra đến khi phát hiện. Khoảng thời gian này là **detection latency**. Với failure âm thầm, detection latency có thể dài hơn nhiều so với thời gian xử lý sự cố sau khi đã biết nguyên nhân.

## 4. Thiết kế nhiều lớp phát hiện

Không một detector nào phù hợp với mọi kiểu failure. Nên kết hợp các lớp quan sát độc lập để phát hiện cả tình trạng tiến trình, hành vi request và tính đúng đắn của dữ liệu.

| Lớp phát hiện | Kiểm tra điều gì | Ví dụ tín hiệu |
|---|---|---|
| Hạ tầng và tiến trình | Node, process, disk, network, tài nguyên có hoạt động không? | CPU, memory, disk usage, process health, node heartbeat |
| Service và dependency | Thành phần có nhận và xử lý request trong giới hạn không? | Availability, error rate, timeout, connection pool, dependency latency |
| Hành trình người dùng | Người dùng có hoàn tất thao tác đầu cuối không? | Synthetic transaction, tỷ lệ checkout hoàn tất, p95/p99 |
| Tính đúng đắn dữ liệu | Kết quả có thỏa invariant và quy tắc nghiệp vụ không? | Reconciliation, checksum, count, sum, uniqueness và state transition |
| Tính đầy đủ luồng sự kiện | Có event nào bị mất, trùng hoặc mắc kẹt không? | Sequence gap, consumer lag, dead-letter queue, watermark |
| Độ mới và khả năng hội tụ | Dữ liệu có cập nhật trong giới hạn không? | Replication lag, data age, thời gian read-after-write |
| Pipeline giám sát | Chính hệ thống quan sát có còn thu thập và cảnh báo không? | Heartbeat của collector, thời điểm metric cuối, kiểm tra đường gửi alert |

Các lớp cần bổ sung cho nhau. Health check cho biết một service có thể nhận traffic; synthetic transaction kiểm tra một hành trình đại diện; đối soát dữ liệu xác minh kết quả sau khi các thành phần hoàn thành xử lý. Một hệ thống đáng tin cậy cần cả tín hiệu nhanh để ứng phó và phép kiểm tra sâu để phát hiện sai lệch khó nhìn thấy.

### Chọn detector theo loại dữ liệu

- **Đếm và tổng hợp:** so sánh số lượng bản ghi, tổng tiền hoặc số event giữa nguồn và đích trong cùng phạm vi và cửa sổ. Chỉ so sánh count có thể bỏ sót trường hợp một bản ghi mất và một bản ghi trùng; cần kết hợp khóa định danh.
- **Checksum hoặc hash:** phát hiện nội dung thay đổi ngoài dự kiến khi hai phía phải có cùng dữ liệu. Cần chuẩn hóa thứ tự, encoding và trường được băm để tránh khác biệt giả.
- **Sequence number và watermark:** phát hiện khoảng trống hoặc độ trễ trong luồng event. Sequence cần có phạm vi rõ ràng theo partition hoặc producer; không suy luận mất event chỉ từ số thứ tự không liên tục nếu hệ thống cho phép cấp số không liên tục.
- **Invariant nghiệp vụ:** kiểm tra quan hệ phải luôn đúng, chẳng hạn tổng các dòng hàng bằng tổng đơn, một idempotency key chỉ tạo một giao dịch, hoặc trạng thái đơn phù hợp với trạng thái thanh toán.
- **Freshness check:** đo tuổi dữ liệu và thời điểm cập nhật cuối; xác định ngưỡng khác nhau cho từng loại dữ liệu.
- **Đối chiếu độc lập:** dùng nguồn chuẩn hoặc luồng kiểm toán riêng để so sánh. Nếu cả nguồn dữ liệu lẫn detector cùng dùng một logic sai, phép kiểm tra có thể lặp lại cùng sai lệch.

Đối soát không nhất thiết chạy đồng bộ trên từng request. Có thể chạy theo lô hoặc nền nếu độ trễ phát hiện cho phép. Với dữ liệu tài chính hoặc thao tác nhạy cảm, cần xác định cửa sổ đối soát và quy trình xử lý sai lệch phù hợp với rủi ro.

## 5. Phân biệt lỗi phát hiện, cảnh báo và xử lý

Phát hiện failure là bước đầu; một tín hiệu chỉ có giá trị vận hành khi được chuyển thành hành động phù hợp. Nên phân biệt:

1. **Signal:** metric, log, trace, event hoặc kết quả đối soát cho thấy bất thường.
2. **Detection rule:** điều kiện kết hợp tín hiệu, cửa sổ thời gian và ngưỡng để kết luận có vấn đề.
3. **Alert:** thông báo đến đúng người hoặc hệ thống có trách nhiệm, kèm mức độ và ngữ cảnh.
4. **Response:** cô lập, giảm tải, failover, rollback, khôi phục hoặc mở quy trình điều tra.
5. **Verification:** xác minh tác động đã dừng, dữ liệu đã được sửa hoặc đối soát, và SLI/SLO đã phục hồi.

Một detector có thể tạo false positive (báo lỗi khi hệ thống vẫn đáp ứng hợp đồng) hoặc false negative (bỏ sót failure). Ngưỡng quá nhạy gây alert fatigue và chuyển đổi dự phòng không cần thiết; ngưỡng quá lỏng khiến sự cố kéo dài. Cần đánh giá độ chính xác của detector bằng các tình huống thử có kết quả biết trước.

Đối với sự cố âm thầm, không nên chỉ đo thời gian từ lúc alert đến lúc đóng incident. Hãy ghi riêng thời điểm failure bắt đầu, thời điểm detector phát hiện, thời điểm người chịu trách nhiệm nhận biết, thời điểm tác động được cô lập và thời điểm dữ liệu được khôi phục. Điều đó giúp phân biệt detection latency với response và recovery time.

## 6. Chuyển failure âm thầm thành kịch bản kiểm thử

Kịch bản cần mô phỏng một vi phạm hợp đồng mà các tín hiệu thông thường có thể bỏ sót, rồi chứng minh detector độc lập nhận ra nó. Có thể làm theo trình tự:

1. **Chọn hành trình và hợp đồng:** xác định đầu vào hợp lệ, kết quả mong đợi, invariant, nguồn dữ liệu chuẩn, giới hạn freshness và SLO.
2. **Xác định điểm tiêm lỗi:** chọn nơi có thể tạo sai lệch an toàn trong môi trường thử nghiệm, như bỏ một event, làm trễ replica, trả cache cũ, cắt một trường dữ liệu hoặc làm gián đoạn ghi sau ACK.
3. **Nêu giả thuyết:** mô tả tín hiệu nào dự kiến vẫn bình thường, detector nào phải phát hiện, trong bao lâu và cảnh báo phải chứa thông tin gì.
4. **Ghi baseline:** lưu metric, log, trace, sequence, checksum, count và kết quả nghiệp vụ trước khi tiêm lỗi.
5. **Tiêm fault có kiểm soát:** chỉ thay đổi một điều kiện chính trong mỗi lượt đầu; giới hạn tenant, partition, lượng dữ liệu và thời gian thử.
6. **Kiểm tra phát hiện:** xác minh detector phát hiện đúng loại sai lệch, cảnh báo đến đúng nơi và có thể truy ngược đến request/event liên quan.
7. **Khôi phục và đối soát:** sửa hoặc phát lại dữ liệu theo chính sách, kiểm tra không tạo trùng, rồi xác minh invariant và SLI/SLO đã trở lại mục tiêu.

Ví dụ các tình huống:

| Fault được tiêm | Tín hiệu bề ngoài có thể vẫn bình thường | Detector cần kiểm tra |
|---|---|---|
| Bỏ một event trong một partition | API nhận event và consumer khác vẫn khỏe | Sequence gap, count reconciliation, consumer watermark |
| Trả cache cũ | HTTP 200 và latency thấp | Data age, version hoặc freshness SLI |
| ACK message trước commit | Broker lag thấp, consumer heartbeat bình thường | Đối soát event với trạng thái lưu bền vững |
| Cắt một trường trong payload | JSON vẫn parse được | Schema nghiệp vụ, completeness và invariant |
| Ghi sai tenant key | Request thành công, dữ liệu có cấu trúc hợp lệ | Tenant isolation test và đối soát quyền truy cập |
| Làm collector ngừng gửi metric | Dashboard giữ số liệu gần nhất | Collector heartbeat và stale-metric alert |

## 7. Ví dụ thực hành: event thanh toán bị mất sau khi ACK

Giả sử payment service phát event `PaymentConfirmed` cho order service. Order service nhận event, cập nhật trạng thái đơn rồi ACK broker. Một lỗi trong thứ tự xử lý khiến ACK được gửi trước khi transaction ghi bền vững hoàn tất. Nếu process dừng đúng thời điểm đó, broker không phát lại event trong khi trạng thái đơn vẫn chưa được cập nhật.

Nếu dashboard chỉ theo dõi process health, consumer lag và tỷ lệ HTTP 2xx, mọi chỉ số có thể trông bình thường. Để phát hiện, cần có đối soát giữa các giao dịch thanh toán đã xác nhận và trạng thái đơn hàng, dùng payment ID hoặc correlation ID làm khóa liên kết. Có thể bổ sung sequence/watermark để nhận biết event bị thiếu trong partition.

Kịch bản kiểm thử:

1. Tạo một tập đơn hàng thử nghiệm và lưu danh sách payment ID đã được xác nhận từ nguồn chuẩn.
2. Tiêm lỗi làm tiến trình dừng sau ACK nhưng trước khi commit trạng thái đơn. Giới hạn thử nghiệm trong tenant hoặc partition thử nghiệm.
3. Xác minh health check và consumer lag có thể vẫn xanh; detector đối soát phải phát hiện payment đã xác nhận nhưng order chưa chuyển trạng thái trong cửa sổ quy định.
4. Kiểm tra alert có chứa ID liên kết, thời điểm, partition và số lượng sai lệch để điều tra được.
5. Chạy quy trình phục hồi hoặc phát lại event an toàn. Xác minh idempotency ngăn cập nhật trùng và trạng thái đơn cuối cùng khớp với payment.
6. Đo detection latency, thời gian xử lý sai lệch, số bản ghi được khôi phục và xác nhận không có giao dịch bị mất hoặc trùng.

Tiêu chí pass không chỉ là detector phát cảnh báo. Detector phải phát hiện trong thời hạn đã định, cảnh báo phải đủ thông tin, quy trình phục hồi phải đưa dữ liệu về đúng trạng thái và các SLI liên quan phải trở lại mục tiêu.

## 8. Đưa khả năng phát hiện vào SLI/SLO và bằng chứng reliability

SLI/SLO không nên chỉ bao gồm khả dụng và latency. Với hành trình có dữ liệu hoặc xử lý bất đồng bộ, cần thêm chỉ số về tính đúng đắn, tính đầy đủ, độ mới và thời gian phát hiện sai lệch.

| Chỉ số | Định nghĩa cần làm rõ | Ý nghĩa kiểm thử |
|---|---|---|
| Detection latency | Thời gian từ khi failure bắt đầu đến khi detector ghi nhận | Kiểm tra lỗi âm thầm có được phát hiện đủ sớm không |
| Reconciliation mismatch rate | Tỷ lệ hoặc số bản ghi không khớp theo khóa và cửa sổ đối soát | Phát hiện thiếu, trùng hoặc sai trạng thái |
| Data freshness | Tuổi dữ liệu hoặc độ trễ cập nhật | Phát hiện cache/replica cũ |
| Event completeness | Số event mong đợi so với số event được xử lý theo partition | Phát hiện mất hoặc mắc kẹt event |
| Invariant violation count | Số lần vi phạm quy tắc nghiệp vụ | Đo lỗi mà mã phản hồi không thể hiện |
| Monitoring pipeline health | Thời điểm nhận metric/log cuối và heartbeat collector | Phát hiện khi chính detector mất khả năng quan sát |

Các chỉ số này cần cửa sổ, phạm vi, khóa đối chiếu và chính sách loại trừ rõ ràng. Không nên gộp tất cả sai lệch dữ liệu thành một tỷ lệ duy nhất nếu mức độ nghiêm trọng khác nhau. Một lỗi cách ly tenant hoặc mất giao dịch đã xác nhận có thể là điều kiện fail ngay cả khi tỷ lệ mismatch tổng thể rất nhỏ.

Khi kiểm thử failover và recovery, cần xác minh cả hệ thống nghiệp vụ lẫn pipeline quan sát. RTO được tính đến lúc hành trình quan trọng hoạt động trở lại theo SLO; RPO được xác minh bằng điểm dữ liệu nhất quán cuối cùng và các ghi nhận đã xác nhận. Nếu metrics ngừng cập nhật trong lúc failover, không thể coi dashboard trống là bằng chứng dịch vụ khỏe.

## 9. Mẫu mô tả detector và tiêu chí kiểm thử

Mẫu dưới đây giúp mô tả một detector cho sai lệch âm thầm. Thay các giá trị placeholder bằng ngưỡng do chủ dịch vụ thống nhất.

```yaml
silent_failure_check:
  journey: payment-to-order
  invariant:
    - every_confirmed_payment_has_matching_order_state
    - one_payment_id_maps_to_one_order_transition
  source_of_truth: payment-ledger
  comparison:
    join_key: payment_id
    expected_state: confirmed
    observed_state: order_status
  detection:
    method: scheduled_reconciliation
    interval: approved_interval
    max_detection_latency: approved_target
  alert:
    include:
      - payment_id
      - order_id
      - partition
      - first_seen_at
  recovery:
    method: idempotent_event_replay
    rto: approved_target
    rpo: approved_target
  evidence:
    - reconciliation_report
    - event_trace
    - durable_order_state
```

| Tiêu chí | Pass khi | Fail khi |
|---|---|---|
| Phát hiện | Sai lệch được phát hiện trong giới hạn detection latency | Sai lệch tồn tại quá lâu hoặc không được nhận ra |
| Định vị | Có thể truy ngược đến ID, partition, thời điểm và thành phần liên quan | Alert chung chung, không đủ dữ liệu điều tra |
| Độ chính xác | Detector phân biệt sai lệch thật với trạng thái nhất quán được cho phép | Báo động giả thường xuyên hoặc bỏ sót tình huống thử |
| Phục hồi | Dữ liệu được sửa/phát lại an toàn và invariant được khôi phục | Tạo trùng, mất thêm dữ liệu hoặc trạng thái vẫn sai |
| Quan sát | Pipeline metric/alert có heartbeat và phát hiện được khi chính nó ngừng hoạt động | Dashboard giữ số liệu cũ mà không cảnh báo |

## 10. Sai lầm thường gặp khi đánh giá sự cố âm thầm

- **Coi HTTP 200 là bằng chứng thành công đầy đủ.** Phải kiểm tra kết quả nghiệp vụ, dữ liệu và invariant.
- **Chỉ dựa vào log exception.** Silent failure thường không tạo exception; cần kiểm tra độc lập và đối soát.
- **Để thành phần tự xác nhận kết quả của chính nó.** Detector nên có nguồn hoặc phương pháp đối chiếu độc lập khi rủi ro yêu cầu.
- **Không kiểm tra monitoring pipeline.** Mất metric hoặc alert có thể khiến hệ thống trông khỏe do dashboard hiển thị dữ liệu cũ.
- **Chỉ đo thời gian phản hồi alert.** Cần đo từ lúc failure bắt đầu đến lúc được phát hiện, rồi mới đến thời gian xử lý và phục hồi.
- **Không xác minh sau sửa chữa.** Một alert được đóng không chứng minh dữ liệu đã đúng hoặc SLI/SLO đã trở lại.
- **Đối soát không có khóa hoặc phạm vi rõ ràng.** Count tổng có thể che một bản ghi mất và một bản ghi trùng; cần khóa định danh, partition và cửa sổ thời gian.

Sự cố được phát hiện và sự cố âm thầm đều cần được đưa vào failure model. Reliability testing phải chứng minh hệ thống nhận biết được cả lỗi làm dịch vụ ngừng phản hồi lẫn sai lệch vẫn tạo ra phản hồi có vẻ hợp lệ. Khi kết hợp health check, SLI/SLO, synthetic transaction, invariant, sequence, freshness và đối soát độc lập, nhóm có thể rút ngắn thời gian phát hiện, hạn chế sai lệch lan rộng và xác minh phục hồi bằng bằng chứng dữ liệu.
