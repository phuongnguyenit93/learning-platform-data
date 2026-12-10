# Producer acknowledgment và mức bảo đảm dữ liệu được chấp nhận

Khi producer gửi một message, việc API trả về thành công chưa tự động có nghĩa message đã được lưu bền vững, đã được sao chép sang replica hoặc đã được consumer xử lý. Ý nghĩa của acknowledgment (ACK) phụ thuộc vào broker, cấu hình producer, replication policy, persistence mode và thời điểm broker phát ACK. Nếu không xác định rõ ranh giới này, hệ thống có thể báo thành công rồi mất message khi broker crash hoặc failover; ngược lại, producer có thể retry sau timeout và tạo message trùng dù broker đã nhận message trước đó.

Kiểm thử độ tin cậy cần xác minh chính xác **producer ACK chứng minh điều gì**. Bài test phải phân biệt send completion, broker acceptance, durable persistence, replication/quorum và consumer processing. Từ đó, nhóm mới có thể đánh giá durability contract, RPO, retry/idempotency, SLI/SLO và hành vi phục hồi khi broker hoặc network gặp lỗi.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, trong phạm vi queue và xử lý sự kiện. Nội dung tập trung vào mức bảo đảm dữ liệu được chấp nhận, fault injection quanh thời điểm ACK, đối chiếu message sau failover và bằng chứng cho thấy message đã được chấp nhận theo contract.

## 1. ACK là một ranh giới hợp đồng

Producer thường thực hiện các bước: tạo message, gửi qua client/broker protocol, broker xác thực và nhận request, append message vào log/queue, có thể replicate hoặc persist, rồi trả ACK. Consumer xử lý message ở một giai đoạn riêng.

Một ACK có thể chỉ xác nhận một trong các mức sau, tùy semantics của broker:

1. **Client send completion:** client đã ghi dữ liệu vào socket/buffer; chưa có bằng chứng broker nhận.
2. **Broker received/accepted:** broker đã nhận và chấp nhận request theo protocol.
3. **Leader/primary append:** node nhận message đã append vào log hoặc queue nội bộ.
4. **Replicated/quorum accepted:** số replica hoặc quorum cần thiết đã xác nhận theo policy.
5. **Durable persistence:** dữ liệu đã đạt durability boundary mà broker cam kết, ví dụ flush/persist theo cấu hình.
6. **Consumer processed:** consumer đã xử lý nghiệp vụ và ghi side effect.
7. **Consumer acknowledged:** consumer đã ACK/commit offset sau xử lý theo protocol.

Các mức trên không đồng nghĩa với nhau. Producer ACK thường không chứng minh consumer đã xử lý. Consumer ACK cũng không nhất thiết chứng minh side effect bên ngoài đã commit nếu ứng dụng ACK sai thứ tự.

| Sự kiện | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| Producer API trả future thành công | Producer nhận kết quả thành công theo client/broker contract | Consumer đã xử lý; dữ liệu đã được backup hoặc replicate theo mọi failure domain |
| Broker trả ACK | Message đạt mức acceptance được cấu hình | Mức durability cụ thể nếu chưa đọc semantics của ACK mode |
| Quorum/replica ACK | Các replica/quorum cần thiết xác nhận theo protocol | Mọi replica đều có message hoặc dữ liệu đã được archive/backup |
| Consumer ACK/offset commit | Broker ghi nhận tiến độ consumer theo semantics của protocol | Side effect nghiệp vụ chắc chắn exactly-once nếu không có transaction/idempotency phù hợp |
| Business transaction committed | Side effect nghiệp vụ đã commit theo nguồn chuẩn | Các projection/cache khác đã hội tụ nếu xử lý bất đồng bộ |

Một reliability test cần xác định rõ ACK được dùng làm điểm cam kết nào trong hợp đồng với producer và caller.

## 2. Định nghĩa durability contract trước khi test

Trước khi chọn ACK mode, hãy viết durability contract dưới dạng có thể kiểm chứng:

- Producer được phép coi message là accepted ở thời điểm nào?
- ACK yêu cầu broker node nào hoặc bao nhiêu replica xác nhận?
- Broker có cần ghi xuống storage bền vững trước khi ACK không?
- Replication là synchronous, asynchronous hay quorum-based?
- Khi replica không đủ khỏe, producer bị từ chối, chờ hay vẫn được ACK?
- Sau leader failover, message đã ACK có phải xuất hiện trên leader mới không?
- Message có thể bị mất trong failure domain nào mà contract vẫn cho phép?
- Producer timeout có thể xảy ra sau khi broker đã append/commit không?
- Consumer processing/ACK có nằm trong cùng transaction với side effect nghiệp vụ không?
- Retention, replication và backup có thời hạn/phạm vi nào?

Durability contract phải nêu failure domain: process crash, node loss, disk loss, rack/zone loss, network partition hay region loss. Một message được replicate trong cùng node hoặc cùng failure domain không tự bảo vệ trước việc mất cả domain đó.

Không dùng từ “durable” nếu chưa nêu durable tới đâu, theo cấu hình nào và trước loại lỗi nào. Nếu broker chỉ cam kết nhận vào memory hoặc local log chưa flush, không diễn giải ACK thành cam kết chống mất điện hay mất storage.

## 3. Các mức ACK và ví dụ cấu hình

Nhiều broker cung cấp các chế độ ACK theo mức xác nhận khác nhau. Tên và semantics không giống nhau giữa các sản phẩm; cần đọc đúng tài liệu/version đang triển khai.

Một mô hình khái niệm thường gặp:

| Mức | Ý nghĩa minh họa | Trade-off |
|---|---|---|
| No acknowledgment | Producer không chờ broker ACK | Latency thấp, nhưng producer không biết broker đã nhận hay chưa |
| Leader/local acknowledgment | Node leader/primary xác nhận append | Nhanh hơn quorum nhưng có thể mất khi leader fail trước replication |
| All/quorum acknowledgment | Đợi tập replica/quorum theo policy xác nhận | Durability mạnh hơn theo failure model, nhưng có thể tăng latency hoặc từ chối khi replica thiếu |
| Durable/persistent confirm | ACK chỉ sau persistence boundary theo broker contract | Bảo vệ theo semantics storage, nhưng vẫn phụ thuộc cấu hình và failure domain |

Đây là các nhóm khái niệm, không phải mapping cấu hình thống nhất. Ví dụ một broker có thể dùng `acks=0`, `acks=1`, `acks=all` và kết hợp `min.insync.replicas`; broker khác có publisher confirm, durable queue, persistent message hoặc quorum queue. Những khái niệm này có semantics riêng, không nên suy ra tương đương chỉ từ tên.

### 3.1. Ví dụ mô hình leader và replica

Giả sử một partition có leader L và hai replica R1, R2. Producer gửi message M:

- Với ACK chỉ từ leader, producer có thể nhận ACK sau khi L append M. Nếu L mất trước khi M được replicate, leader mới có thể không có M.
- Với ACK yêu cầu quorum, producer chỉ nhận ACK khi đủ số replica theo policy đã xác nhận. Khả năng mất M khi failover phụ thuộc quorum, replication protocol và failure domain.
- Nếu ACK xảy ra sau local persistence nhưng replication chưa hoàn tất, message có thể chống process restart ở L nhưng vẫn có rủi ro khi mất cả node/storage đó.

Sơ đồ khái niệm:

```text
Producer
   |
   | publish M
   v
Leader L ---- replicate M ----> Replica R1
   |                            Replica R2
   |
   +---- ACK theo policy ------> Producer

Consumer đọc M sau đó, xử lý side effect,
rồi mới ACK/commit tiến độ consumer.
```

Điểm cần kiểm tra là ACK được phát ở đâu trong flow thực tế và những node nào đã xác nhận tại thời điểm đó.

## 4. ACK không đồng nghĩa consumer đã xử lý

Producer ACK trả lời câu hỏi về việc broker chấp nhận message. Consumer xử lý ở phía sau:

1. Broker cung cấp message cho consumer.
2. Consumer deserialize/validate.
3. Consumer thực hiện side effect hoặc ghi trạng thái nghiệp vụ.
4. Consumer commit offset hoặc ACK message.

Nếu consumer ACK trước khi side effect commit, process crash sau ACK có thể làm message không được giao lại dù nghiệp vụ chưa hoàn tất. Nếu consumer commit side effect trước rồi crash trước ACK, message có thể được giao lại và side effect có thể lặp.

Để đạt hành vi phù hợp, cần phối hợp transaction, idempotency, inbox/outbox hoặc deduplication theo semantics của hệ thống. Producer ACK không giải quyết các vấn đề ở consumer.

| Thứ tự | Failure window | Rủi ro |
|---|---|---|
| ACK consumer trước side effect | Consumer crash sau ACK | Mất xử lý dù message không còn được giao lại |
| Side effect trước ACK | Consumer crash sau commit trước ACK | Redelivery và side effect trùng |
| Transactional side effect + offset | Cùng commit boundary được hỗ trợ | Có thể giảm cửa sổ không nhất quán theo transaction contract |
| Idempotent side effect | Redelivery dùng cùng operation identity | Retry an toàn nếu deduplication bền vững và đúng scope |

Khi báo cáo producer acknowledgment, vẫn cần nêu ranh giới consumer để tránh kết luận quá phạm vi.

## 5. Timeout sau publish tạo kết quả không rõ

Một tình huống quan trọng: producer gửi message, broker append và phát ACK nhưng response bị mất trên network. Producer timeout và không biết message đã được chấp nhận hay chưa.

Các trạng thái có thể có:

- Broker chưa nhận request.
- Broker nhận nhưng chưa append.
- Broker append nhưng chưa đạt ACK policy.
- Broker đạt ACK policy và đã chấp nhận message, nhưng response bị mất.
- Producer nhận ACK nhưng process crash trước khi lưu kết quả local.

Vì vậy, timeout không chứng minh publish thất bại. Retry với message ID mới có thể tạo duplicate. Producer cần stable event ID/operation ID hoặc idempotent producer mechanism theo semantics broker; consumer cũng cần deduplicate khi nghiệp vụ yêu cầu.

Phân loại kết quả:

| Producer outcome | Ý nghĩa | Hành động kiểm chứng |
|---|---|---|
| ACK received | Client nhận xác nhận | Tra cứu message ID/partition/sequence nếu cần đối chiếu |
| Explicit rejection | Broker từ chối theo policy | Xác định lỗi có thể retry hay cần sửa request/config |
| Timeout/connection reset | Kết quả không rõ | Tra cứu message ID hoặc retry an toàn theo idempotency contract |
| Client process crash | Có thể chưa lưu được ACK/result | Đối chiếu broker log và producer outbox/ledger |
| Retry accepted | Có thể là lần gửi lại cùng logical event | Kiểm tra duplicate detection và logical event count |

## 6. Idempotent producer và transaction

Một số broker hỗ trợ idempotent producer để deduplicate retry của cùng producer session/identity dựa trên sequence hoặc protocol metadata. Cơ chế này giúp xử lý duplicate do retry ở phạm vi mà broker cam kết, nhưng không tự động bảo đảm một business event chỉ được tạo một lần qua mọi process restart, producer identity thay đổi hoặc nhiều producer độc lập.

Một số hệ thống hỗ trợ transaction để nhóm nhiều publish hoặc phối hợp publish với offset commit. Transaction semantics cũng phụ thuộc broker, client và external system; không mặc định transaction của broker bao trùm database hoặc API bên ngoài.

Với nghiệp vụ quan trọng, cân nhắc:

- Stable business event ID được tạo trước lần publish đầu tiên.
- Transactional outbox để commit business state và event intent cùng transaction trong database.
- Relay publisher gửi outbox record và ghi trạng thái publish.
- Idempotent producer để giảm duplicate do retry trong protocol scope.
- Consumer inbox/deduplication theo event ID.
- Reconciliation để tìm outbox chưa publish, event thiếu hoặc side effect trùng.

Không dùng producer sequence làm business idempotency key nếu sequence có thể reset hoặc thay đổi khi producer identity/session thay đổi.

## 7. Persistence và replication: ACK bảo đảm tới đâu?

Durability có nhiều lớp:

- **Application buffer:** message còn ở memory của producer/client.
- **Network accepted:** broker nhận bytes qua network stack.
- **Broker memory/log buffer:** broker đã xử lý nhưng dữ liệu có thể chưa đạt persistence boundary.
- **Local log persistence:** dữ liệu được ghi theo semantics storage của broker.
- **Replica replication:** các replica đã nhận message theo replication protocol.
- **Quorum commit:** message đạt commit point theo quorum/leader epoch policy.
- **Cross-zone/region copy:** dữ liệu được sao chép qua failure domain xa hơn nếu kiến trúc hỗ trợ.
- **Backup/archive:** bản sao phục vụ phục hồi dài hạn theo lịch và retention riêng.

Không phải broker nào cũng có các lớp tách biệt theo đúng thứ tự này. Một số protocol gộp local append và persistence; một số broker dùng quorum log; một số hệ thống dùng replication bất đồng bộ. Phải map các khái niệm vào implementation thực tế.

ACK chỉ chứng minh điều mà protocol định nghĩa. Nếu muốn bảo đảm message tồn tại sau node loss, cần test node loss sau ACK. Nếu muốn bảo đảm sau zone loss, cần test failure domain đó và xác minh replica placement. Nếu muốn bảo đảm phục hồi từ backup, cần test restore riêng; ACK không chứng minh backup đã chạy.

## 8. Thứ tự và sequence để đối chiếu

Để chứng minh message được chấp nhận, lưu định danh và sequence có thể truy vết:

- `test_run_id`: lần diễn tập.
- `logical_event_id`: định danh event nghiệp vụ.
- `producer_id`/producer identity: định danh producer session theo protocol.
- `message_id`: định danh message trong test harness hoặc broker.
- `topic`/queue và partition/shard.
- `partition_offset` hoặc sequence number nếu broker cung cấp.
- `correlation_id`/trace ID.
- `ack_mode` và policy revision.
- `ack_received_at`, ACK result và error/timeout.
- Consumer group, offset/ACK state và processing result.

Timestamp đơn lẻ không đủ để xác định thứ tự trong hệ thống phân tán nếu clock lệch. Dùng offset/sequence/leader epoch làm thứ tự cục bộ theo semantics broker; ghi clock source để liên kết timeline.

## 9. Thiết kế fault injection quanh thời điểm ACK

Các fault quan trọng nằm ở những cửa sổ rất ngắn giữa send, append, replicate, persist và ACK. Kịch bản cần chỉ rõ điểm fault và bằng chứng xác minh.

| Failure window | Fault | Câu hỏi cần kiểm chứng |
|---|---|---|
| Trước broker nhận | Chặn kết nối hoặc dừng producer trước send | Producer có báo failure/timeout đúng không? |
| Sau broker nhận, trước append | Restart/kill broker theo test plan | Message có bị từ chối hoặc retry an toàn không? |
| Sau leader append, trước replication | Dừng leader hoặc cô lập replication path | ACK đã phát chưa; message có còn sau election không? |
| Sau quorum/persistence, trước response | Drop ACK response hoặc reset network | Producer có xử lý unknown outcome và retry an toàn không? |
| Sau producer nhận ACK | Kill producer trước khi cập nhật local state | Outbox/ledger có cho phép xác định event đã publish không? |
| Trong leader failover | Leader mất sau ACK theo policy | Leader mới có message đã ACK theo durability contract không? |
| Replica thiếu/quorum mất | Tạo replica unavailable trong môi trường test | Broker có từ chối hoặc chờ khi không đủ durability condition không? |
| Consumer chưa xử lý | Dừng consumer sau producer ACK | Message có còn trong retention và được giao lại không? |

Không thể chỉ dùng log “publish success” ở producer làm bằng chứng message đã durable. Cần đối chiếu broker state, replica/offset hoặc nguồn độc lập sau khi fault kết thúc.

## 10. Workload liên tục và phân loại kết quả producer

Workload cần chạy qua baseline, fault, failover và recovery. Với mỗi logical event, ghi outcome theo một trong các nhóm:

- ACK thành công.
- Rejected rõ ràng.
- Timeout/unknown.
- Retry scheduled.
- Retry ACK.
- Duplicate detected.
- Message được consumer đọc.
- Consumer side effect committed.
- Consumer ACK/offset committed.

Ghi cả offered event rate và accepted throughput. Khi broker chậm, producer client có thể buffer hoặc block; nếu chỉ đếm API call hoàn tất, báo cáo có thể nhầm message đang nằm trong local buffer là message đã được broker chấp nhận.

Các pha workload:

1. Baseline với ACK policy mục tiêu.
2. Tăng tải tới mức dự kiến.
3. Tiêm lỗi vào broker/network/replica.
4. Duy trì publish và ghi outcome từng event.
5. Khôi phục broker và quan sát retry/leader election.
6. Đối chiếu accepted set, broker log và consumer processing.
7. Giữ tải hậu phục hồi để phát hiện duplicate, loss hoặc latency kéo dài.

## 11. SLI/SLO cho producer acknowledgment

Một số SLI hữu ích:

| SLI | Định nghĩa gợi ý | Ý nghĩa |
|---|---|---|
| ACK success rate | Số logical publish nhận ACK đúng contract / số logical publish đủ điều kiện | Khả năng producer publish thành công |
| ACK latency | Thời gian từ send bắt đầu đến ACK nhận được | Chi phí của durability policy |
| Unknown outcome rate | Publish timeout/connection reset không xác định kết quả / tổng publish | Mức độ bất định phía producer |
| Rejection rate | Broker từ chối theo policy / tổng publish | Mức từ chối khi thiếu capacity/quorum |
| Retry amplification | Số publish attempt / logical event | Tải bổ sung do retry |
| Accepted-message survival | Message đã ACK còn tồn tại sau fault theo contract / tổng message đã ACK | Durability sau failure |
| Duplicate logical event rate | Logical event bị ghi nhận nhiều lần / tổng logical event | Hiệu quả idempotency/deduplication |
| Consumer completion latency | Thời gian từ accept đến side effect/consumer ACK | End-to-end event processing |

SLO phải xác định denominator, cửa sổ, ACK policy và failure domain. Ví dụ minh họa: 99,9% publish trong workload mục tiêu nhận ACK trong 200 ms theo quorum policy; 100% message đã ACK phải còn trong accepted set sau một node failover được định nghĩa; duplicate logical event bằng 0 sau deduplication. Giá trị thực tế cần được phê duyệt theo yêu cầu dịch vụ.

Không gộp ACK latency với consumer processing latency. Producer có thể nhận ACK nhanh trong khi consumer lag tăng. Cũng không chỉ đo ACK success rate: message ACK có thể mất sau failover nếu policy không đáp ứng durability contract.

## 12. Đánh giá RPO và recovery sau broker failure

RPO cần được xác định từ các logical event đã được ACK theo contract, không chỉ từ số message producer đã gửi.

Một quy trình đối chiếu:

1. Tạo event ledger ở phía test harness hoặc outbox với logical event ID.
2. Ghi ACK result, ACK policy, partition/sequence và thời điểm nhận ACK.
3. Gây broker/replica/network fault.
4. Sau failover, đọc accepted set từ broker mới theo đúng isolation/retention semantics.
5. So sánh từng event đã ACK với event còn tồn tại.
6. Tra cứu mọi timeout/unknown theo ID; không tính chúng như ACK hoặc rejection khi chưa có bằng chứng.
7. Kiểm tra duplicate logical event và thứ tự nếu contract yêu cầu.
8. Theo dõi consumer processing và business side effect sau khi backlog được drain.

Phân biệt:

- **Producer accepted-message loss:** message đã ACK nhưng không còn sau failure theo durability contract.
- **Unknown outcome:** producer không nhận được ACK; broker có thể đã nhận.
- **Consumer processing lag:** message còn trong broker nhưng chưa xử lý.
- **Consumer processing loss:** message bị ACK/offset commit trước side effect hoặc mất theo consumer contract.
- **Duplicate delivery:** message được giao nhiều lần; có thể hợp lệ theo at-least-once semantics nếu consumer idempotent.

RTO cũng cần định nghĩa rõ: thời gian broker chấp nhận publish trở lại, thời gian producer path đạt SLO, hay thời gian consumer backlog được xử lý hết. Đây là các mốc khác nhau.

## 13. Consumer offset và ACK ordering

Producer acknowledgment chỉ là nửa đầu của pipeline. Khi consumer nhận message, commit offset/ACK phải theo đúng thứ tự với side effect.

Với at-least-once processing, consumer thường commit tiến độ sau khi side effect bền vững. Crash giữa side effect và ACK có thể tạo redelivery, vì vậy side effect cần idempotent hoặc deduplicated.

Với at-most-once, ACK/offset có thể được commit trước xử lý; crash sau đó có thể làm mất xử lý. Không chọn semantics này cho dữ liệu cần bảo toàn nếu contract không cho phép mất.

Với transactional processing, broker có thể hỗ trợ commit output và offset cùng transaction trong phạm vi broker. Nếu side effect nằm trong database/API bên ngoài, cần outbox/inbox, transaction coordinator hoặc idempotency để mở rộng correctness boundary.

Test cần ghi:

- Consumer group và partition assignment.
- Current/committed offset hoặc ACK tag theo broker.
- Side effect commit ID.
- Redelivery count và duplicate detection.
- Dead-letter queue và retry topic.
- Thứ tự ACK so với database commit.
- Rebalance/restart event trong lúc xử lý.

## 14. Ví dụ thực hành: broker leader mất sau khi producer nhận ACK

Một Order Service publish `OrderCreated` vào topic có replication. Producer dùng ACK policy yêu cầu nhiều replica xác nhận theo cấu hình đã duyệt. Sau khi nhận ACK, leader bị dừng và broker bầu leader mới.

**Giả thuyết:** mọi logical event đã nhận ACK theo quorum policy vẫn tồn tại trên leader mới; event có kết quả timeout được phân loại unknown và xử lý bằng stable event ID; consumer không tạo side effect trùng sau redelivery.

**Chuẩn bị:** ghi broker/client version, replication factor, min replica/quorum policy, persistence config, producer identity, idempotence/transaction settings, topic/partition và consumer offset policy. Tạo event ledger gồm logical event ID và payload checksum.

**Baseline:** publish workload ổn định; ghi offered rate, ACK latency, ACK success/rejection, replica lag, leader epoch và consumer lag.

**Fault:** sau khi một tập event nhận ACK, dừng hoặc cô lập leader theo fault plan. Ghi fault ID, thời điểm và bằng chứng leader change. Duy trì publish nếu test scope cho phép; ghi timeout/unknown và retry.

**Recovery:** chờ election/replication ổn định, kiểm tra leader mới và tiếp tục publish. Theo dõi ACK latency, rejection, retry amplification và backlog.

**Đối chiếu:** so sánh toàn bộ event đã ACK với accepted set sau failover; tra cứu unknown theo logical event ID; kiểm tra duplicate event, partition sequence và consumer side effect. Nếu event đã ACK mất theo contract, test FAIL dù producer sau đó publish thành công.

## 15. Mẫu kế hoạch kiểm thử ACK durability

```yaml
producer_ack_reliability_experiment:
  experiment_id: producer-ack-leader-failover-01
  scope:
    environment: isolated_test
    topic_or_queue: approved_test_destination
    failure_domain: broker_leader_node
  contract:
    ack_policy: approved_ack_mode
    durability_boundary: approved_replication_and_persistence_rule
    replication_policy: approved_quorum_or_replica_rule
    rto_target: approved_duration
    rpo_target: approved_loss_window
    invariants:
      - all_acknowledged_events_survive_defined_fault
      - no_duplicate_logical_business_event
      - consumer_side_effect_matches_event_ledger
  producer:
    client_version: pinned_version
    idempotence: approved_setting
    transaction_mode: approved_setting
    timeout_policy: approved_deadline
    retry_policy: bounded_with_stable_event_id
  workload:
    model: open_loop
    offered_event_rate: approved_rate
    payload_profile: approved_fixture
    duration_by_phase: approved_schedule
  fault:
    type: leader_crash_or_isolation
    fault_id: broker-leader-fault-01
    trigger: after_acknowledged_batch
    verification: broker_and_cluster_event_evidence
  measurements:
    - producer_ack_success_and_latency
    - explicit_rejection_and_unknown_outcome
    - retry_amplification
    - replica_lag_and_leader_epoch
    - acknowledged_event_survival
    - duplicate_and_missing_logical_event
    - consumer_lag_and_side_effect_completion
  acceptance:
    acknowledged_event_set_preserved: true
    rpo_within_target: true
    producer_path_restored_within_rto: true
    final_business_invariants_pass: true
  stop_conditions:
    - out_of_scope_broker_impact
    - irreversible_duplicate_side_effect
    - quorum_or_cluster_safety_threshold_exceeded
    - evidence_collection_failure
```

Các giá trị `approved_*` là placeholder cần thay bằng cấu hình và contract của môi trường test. Template không phải cấu hình production mặc định.

## 16. PASS, FAIL và INCONCLUSIVE

**PASS** khi:

- ACK semantics và durability boundary được xác định đúng theo broker/version/configuration.
- Fault được xác minh ở failure domain đã định.
- Workload đạt mục tiêu và các outcome ACK/rejection/unknown được ghi đầy đủ.
- Message đã ACK tồn tại sau fault theo durability contract.
- Unknown outcome được reconciliation bằng stable event ID; retry không tạo duplicate logical event ngoài contract.
- Consumer ACK/offset ordering bảo toàn side effect theo processing contract.
- SLI/SLO, RTO/RPO và invariant cuối cùng đạt.
- Artifact cho phép truy lại event ID, sequence, ACK policy, fault và kết quả sau failover.

**FAIL** khi:

- Message đã ACK mất sau failure mà contract yêu cầu bảo toàn.
- ACK được phát trước durability boundary mà hệ thống tuyên bố.
- Retry tạo duplicate business side effect không được deduplicate.
- Broker không từ chối/chặn publish khi durability policy bắt buộc nhưng replica/quorum không đủ.
- Consumer ACK trước side effect khiến event bị mất theo contract.
- RPO/RTO hoặc SLO không đạt.

**INCONCLUSIVE** khi:

- Không xác minh được fault hoặc broker ACK semantics.
- Không có event ledger/sequence đủ để đối chiếu.
- Producer timeout không thể phân loại và không có cơ chế tra cứu message ID.
- Workload generator hoặc telemetry không đạt yêu cầu.
- Broker version/configuration thực tế khác manifest đến mức kết luận không hợp lệ.

Không kết luận PASS chỉ vì producer future hoàn tất hoặc broker trả ACK. Cần chứng minh ACK mang đúng semantics, message tồn tại sau failure và consumer/business state phù hợp với contract.

## 17. Điều kiện dừng và an toàn

Fault test broker có thể làm mất dữ liệu hoặc ảnh hưởng nhiều consumer. Trước khi chạy, giới hạn namespace/topic/queue, broker cluster test, producer identity, consumer group và dataset.

Stop condition có thể gồm:

- Fault lan ra broker hoặc tenant ngoài phạm vi.
- Quorum/replica health xuống dưới ngưỡng an toàn.
- Có dấu hiệu split-brain hoặc hai leader nhận write trái contract.
- Duplicate side effect không thể đảo ngược.
- Event đã ACK có dấu hiệu mất vượt giới hạn an toàn.
- Consumer lag/retention sắp vượt capacity.
- Artifact/ledger không còn được thu thập đáng tin cậy.
- Không thể loại bỏ fault hoặc phục hồi cluster theo runbook.

Khi dừng, ngắt fault theo runbook, giữ broker log/leader epoch/event ledger, xác định một cluster state hợp lệ và chạy reconciliation. Không xóa topic, reset offset hoặc bỏ replica chỉ để làm test xanh mà chưa xác định tác động dữ liệu.

## 18. Những sai lầm thường gặp

- **Coi producer API success là durable ACK.** Client có thể chỉ hoàn tất local send hoặc buffer.
- **Coi ACK từ leader là quorum commit.** Mức bảo đảm phụ thuộc policy thực tế.
- **Coi quorum ACK là backup.** Replication và backup bảo vệ failure domain khác nhau.
- **Coi producer ACK là consumer processed.** Consumer có thể chưa đọc message.
- **Retry timeout bằng message ID mới.** Broker có thể đã nhận bản đầu và tạo duplicate.
- **Chỉ đếm message gửi.** Không phân biệt ACK, rejection, unknown và accepted set.
- **Bỏ qua consumer ACK ordering.** Side effect có thể mất hoặc lặp sau crash.
- **Chỉ test broker restart bình thường.** Không thử failure window sau append/ACK hoặc replica/quorum loss.
- **Không ghi ACK policy/version.** Kết luận không thể tái lập.
- **Đếm tổng message thay vì đối chiếu event ID.** Một message mất và một message trùng có thể triệt tiêu về số lượng.
- **Đánh đồng broker recovery với pipeline recovery.** Consumer lag và business projection có thể chưa hội tụ.
- **Không ghi failure domain.** Kết luận từ node loss bị mở rộng thành zone/region durability.

Producer acknowledgment và mức bảo đảm dữ liệu được chấp nhận phải được hiểu theo đúng protocol và cấu hình của broker. Một ACK chỉ là bằng chứng cho ranh giới mà broker cam kết; nó không tự chứng minh consumer đã xử lý, side effect đã commit hay backup đã hoàn tất. Reliability test cần tạo fault quanh thời điểm append/replication/persistence/ACK, đối chiếu logical event ID và sequence sau failover, xử lý timeout như kết quả có thể chưa rõ, rồi xác minh consumer/business invariant. Khi ACK semantics, SLI/SLO, RTO/RPO và dữ liệu cuối cùng đều khớp contract, nhóm mới có thể kết luận mức bảo đảm dữ liệu được chấp nhận là đáng tin cậy.
