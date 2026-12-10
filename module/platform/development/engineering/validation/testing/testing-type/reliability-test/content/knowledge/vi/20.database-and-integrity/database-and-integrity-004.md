# Replica lag, đọc dữ liệu cũ và điều kiện nhất quán

Trong kiến trúc database có primary và read replica, một transaction có thể đã commit trên primary nhưng replica vẫn chưa áp dụng thay đổi. Nếu ứng dụng chuyển truy vấn đọc sang replica quá sớm, người dùng có thể nhìn thấy dữ liệu cũ, trạng thái vừa cập nhật biến mất hoặc hai màn hình hiển thị các phiên bản khác nhau. Đây là replica lag và stale read. Nó có thể xảy ra trong điều kiện bình thường khi replication bất đồng bộ, và thường tăng mạnh khi database quá tải, mạng chậm, transaction dài hoặc replica đang phục hồi.

Kiểm thử độ tin cậy phải xác định ứng dụng cần mức nhất quán nào cho từng hành trình, đo độ trễ truyền và áp dụng replication, rồi xác minh cách định tuyến đọc khi replica chưa bắt kịp. Một hệ thống có thể chấp nhận eventual consistency cho dashboard, nhưng vẫn cần read-your-writes cho trang xác nhận đơn hàng hoặc monotonic reads cho một phiên người dùng. Không có một chính sách đọc duy nhất phù hợp với mọi dữ liệu.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, trong phạm vi database và toàn vẹn dữ liệu. Nội dung tập trung vào replica lag, đọc dữ liệu cũ, điều kiện nhất quán, fault injection, failover, reconciliation và bằng chứng SLI/SLO, RTO/RPO.

## 1. Mô hình primary và read replica

Trong mô hình primary-replica, ghi thường được gửi tới primary. Các thay đổi được ghi vào log hoặc replication stream, sau đó chuyển tới một hay nhiều replica để áp dụng. Ứng dụng có thể gửi một số truy vấn đọc tới replica nhằm phân tải hoặc đặt gần người dùng hơn.

```text
                    write transaction
Application ------------------------------> Primary
     |                                         |
     |                                         | commit + replication log
     |                                         v
     |                                    Replication stream
     |                                         |
     |                           +-------------+-------------+
     |                           |                           |
     |                           v                           v
     |                       Replica A                    Replica B
     |                           ^                           ^
     +---- read routing ---------+---------------------------+
```

Sơ đồ chỉ mô tả mô hình khái niệm. Một hệ thống thực tế có thể dùng physical replication, logical replication, change data capture, multi-primary hoặc distributed consensus. Mỗi kiểu có commit point, ordering, conflict resolution và consistency guarantee khác nhau.

Với asynchronous replication, primary có thể xác nhận transaction trước khi replica nhận hoặc áp dụng log. Vì vậy primary đã commit không có nghĩa mọi replica đã nhìn thấy dữ liệu mới. Với synchronous replication, primary có thể chờ một hoặc nhiều replica xác nhận ở một mốc nhất định; mốc đó có thể là nhận log, ghi bền vững log hoặc áp dụng log, tùy database và cấu hình.

## 2. Phân biệt replication receipt, persistence và apply

Từ “replica đã nhận dữ liệu” có thể chỉ nhiều mốc khác nhau:

1. **Generated:** primary tạo log record cho transaction.
2. **Sent:** log được gửi qua replication channel.
3. **Received:** replica nhận log bytes.
4. **Persisted/flushed:** replica ghi log theo durability semantics của database/storage.
5. **Applied/replayed:** replica áp dụng log vào data state.
6. **Visible:** truy vấn trên replica có thể nhìn thấy transaction theo isolation/snapshot semantics.

Các mốc này không đồng nhất. Replica có thể đã persist WAL nhưng query vẫn chưa thấy thay đổi vì replay chưa chạy tới vị trí đó. Một query đang giữ snapshot cũ cũng có thể chưa thấy dữ liệu dù replica đã apply transaction.

Khi đọc cấu hình synchronous replication, phải xác định ACK chờ tới mốc nào. “Synchronous” không mặc nhiên có nghĩa mọi truy vấn trên standby đều thấy commit ngay lập tức. Cần dùng semantics chính xác của database/version và cấu hình.

## 3. Replica lag có nhiều dạng

Không nên đo replica lag bằng một con số duy nhất nếu chưa xác định nó đại diện cho giai đoạn nào.

| Dạng lag | Ý nghĩa | Bằng chứng |
|---|---|---|
| Transport/receive lag | Log chưa được chuyển hoặc replica chưa nhận đủ | Primary log position so với received position |
| Persist/flush lag | Log đã tới replica nhưng chưa đạt persistence point | Received position so với flushed/persisted position |
| Apply/replay lag | Log đã được nhận/ghi nhưng chưa được áp dụng | Persisted position so với applied/replayed position |
| Visibility lag | Dữ liệu đã apply nhưng query vẫn thấy snapshot/cache cũ | Transaction visibility, snapshot age và cache behavior |
| Routing lag | Read router vẫn gửi request tới replica không phù hợp | Endpoint chọn, replica state và request trace |
| Recovery lag | Replica đang catch up sau restart/failover | Replication backlog, replay rate và remaining distance |

Một metric “replication lag seconds” có thể hữu ích nhưng không đủ. Nếu timestamp trên primary và replica lệch clock, phép trừ timestamp có thể sai. Ưu tiên sequence/LSN/GTID/offset hoặc replication position theo semantics của engine; nếu dùng wall clock, ghi rõ clock synchronization và sai số.

## 4. Nguyên nhân replica lag

Replica có thể chậm hơn primary do:

- **Network:** latency, packet loss, bandwidth limit hoặc connection reset.
- **Replica CPU:** apply thread thiếu CPU, contention hoặc query workload cạnh tranh.
- **Replica storage:** write latency cao, IOPS/throughput không đủ hoặc volume throttling.
- **Primary burst:** write rate tăng đột biến vượt replication capacity.
- **Long-running transaction:** transaction dài hoặc snapshot cũ có thể giữ log/ảnh hưởng cleanup và apply tùy engine.
- **Hot partition/key:** một vùng dữ liệu hoặc partition nhận quá nhiều thay đổi.
- **DDL/schema change:** migration hoặc thay đổi schema làm apply chậm hay bị chặn.
- **Replica query load:** truy vấn analytics nặng cạnh tranh CPU, memory và I/O với replication apply.
- **Replication slot/log retention:** replica ngừng theo kịp khiến log tích lũy, storage tăng và có nguy cơ chạm giới hạn.
- **Restart/recovery:** replica cần khởi động, scan hoặc replay log trước khi bắt kịp.
- **Filtering/CDC transformation:** pipeline chuyển đổi hoặc lọc event có thể thêm backlog và lỗi poison record.

Phải đo cả tốc độ phát sinh log và tốc độ apply. Nếu apply throughput thấp hơn write generation rate trong thời gian dài, lag sẽ tăng liên tục dù replica vẫn báo healthy.

## 5. Định nghĩa điều kiện nhất quán theo hành trình

“Dữ liệu mới nhất” không phải lúc nào cũng là yêu cầu đúng. Trước khi định tuyến đọc, cần xác định consistency contract cho từng hành trình.

| Guarantee | Ý nghĩa | Ví dụ hành trình |
|---|---|---|
| Eventual consistency | Replica có thể trả dữ liệu cũ trong một khoảng thời gian, rồi hội tụ nếu hệ thống ổn định | Dashboard tổng hợp, số liệu phân tích |
| Read-your-writes | Một client/session đọc lại thấy các write trước đó của chính nó | Người dùng vừa cập nhật hồ sơ rồi mở lại trang |
| Monotonic reads | Trong một session, phiên bản đọc không lùi về trạng thái cũ hơn đã thấy | Người dùng chuyển giữa các màn hình của cùng hồ sơ |
| Monotonic writes | Các write của một client được áp dụng theo thứ tự yêu cầu | Cập nhật liên tiếp một aggregate |
| Causal consistency | Nếu thao tác B phụ thuộc kết quả A, người đọc B cũng phải thấy A trước hoặc cùng B | Tạo đơn rồi đọc trạng thái đơn và reservation |
| Linearizability | Mỗi thao tác có thể được xem như xảy ra tại một điểm duy nhất giữa invocation và response, tôn trọng real-time order | Kiểm tra quyền hoặc trạng thái cần quyết định tức thời |
| Serializable transactions | Kết quả các transaction tương đương một thứ tự tuần tự hợp lệ | Nhiều transaction ghi dữ liệu liên quan |

Linearizability và serializability là các thuộc tính khác nhau. Linearizability mô tả tính nhất quán của thao tác đồng thời theo thời gian thực; serializability mô tả khả năng tương đương một thứ tự tuần tự của các transaction. Một database có serializable transaction isolation không tự động làm mọi read replica trở thành linearizable.

Một service có thể dùng read replica cho truy vấn không nhạy freshness, nhưng buộc read từ primary hoặc dùng cơ chế read-your-writes cho hành trình vừa ghi. Contract phải mô tả rõ dữ liệu nào, trong session nào, trong thời hạn nào và sau loại lỗi nào.

## 6. Read-your-writes và session consistency

Khi người dùng ghi thành công rồi đọc ngay, read replica chưa apply transaction có thể trả về giá trị cũ. Có một số cách xử lý:

- **Read from primary:** định tuyến các lần đọc sau write tới primary trong một khoảng thời gian hoặc cho operation đó.
- **Session stickiness:** giữ session trên primary hoặc replica đã bắt kịp.
- **Commit token/position:** trả về LSN/GTID/sequence của write; lần đọc chỉ dùng replica khi replica đã apply tới vị trí đó.
- **Wait-for-replica:** chờ replica đạt vị trí cần thiết trong deadline; nếu timeout, fallback hoặc trả trạng thái phù hợp.
- **Version check:** response chứa version; client không chấp nhận version thấp hơn version đã quan sát.

Read-your-writes cần áp dụng xuyên suốt cả cache và API gateway. Nếu request đầu đọc primary nhưng response bị cache cũ ghi đè, contract vẫn bị vi phạm.

Không dùng sleep cố định như `wait 500 ms` để bảo đảm consistency. Lag thay đổi theo tải và failure mode; một thời gian chờ cố định có thể vừa lãng phí latency vừa không đủ khi lag lớn. Dùng replication position hoặc version predicate nếu database hỗ trợ.

## 7. Monotonic reads và causal reads

Monotonic reads ngăn một session nhìn thấy phiên bản mới rồi lại nhìn thấy phiên bản cũ hơn. Ví dụ một người dùng đọc hồ sơ version 12 ở replica A, sau đó request tiếp theo được gửi tới replica B mới chỉ apply tới version 10. Kết quả thứ hai làm UI “quay ngược thời gian”.

Các biện pháp:

- Giữ session trên cùng replica nếu replica không bị stale hơn theo contract.
- Truyền minimum version/commit token từ lần đọc trước.
- Chỉ route tới replica có applied position đủ mới.
- Fallback primary khi không có replica đáp ứng.
- Không để cache trả phiên bản thấp hơn version đã ghi nhận trong session.

Causal reads cần bảo đảm quan hệ nhân quả. Nếu người dùng tạo một đơn rồi đọc reservation của đơn đó, query phải thấy write trước có quan hệ nhân quả. Một token có thể mang commit position hoặc version dependency; request sau chờ replica áp dụng tới vị trí đó hoặc đọc primary.

## 8. Read routing theo độ trễ và mức nhất quán

Read router cần xem cả freshness và capacity. Chọn replica gần nhất hoặc có latency thấp nhất có thể làm stale read nếu replica đó lag nhiều.

Một policy định tuyến có thể dùng:

1. Xác định consistency requirement của request.
2. Nếu cần linearizable/strong read theo contract, dùng primary hoặc endpoint có guarantee tương đương.
3. Nếu cần read-your-writes, kiểm tra commit token/version.
4. Nếu chấp nhận eventual consistency, chọn replica có lag dưới freshness budget.
5. Nếu không replica nào đạt điều kiện, fallback primary, chờ trong deadline hoặc trả trạng thái retryable theo contract.
6. Ghi lại endpoint, applied position và routing reason để có thể điều tra.

Không route sang replica chỉ vì health check thành công. Readiness của replica cần xét trạng thái replication, apply progress, query capacity và role hiện tại.

## 9. Freshness budget và stale-read window

Mỗi hành trình eventual consistency nên có freshness budget. Ví dụ một dashboard có thể chấp nhận dữ liệu chậm vài giây; màn hình trạng thái thanh toán có thể yêu cầu read-your-writes hoặc primary read.

Freshness budget cần định nghĩa:

- Điểm bắt đầu: write commit, event publish hay source update.
- Điểm kết thúc: replica apply, query visibility hay client nhận response.
- Đơn vị: thời gian, sequence distance hoặc version distance.
- Population: tất cả replica, replica được route hay một nhóm region.
- Phân vị cần đạt: p95/p99 hoặc tỷ lệ request trong budget.
- Hành vi khi vượt budget: fallback, chờ, trả stale có gắn nhãn hay từ chối.

Không dùng trung bình để che tail lag. Một replica lag vài phút có thể ảnh hưởng một tỷ lệ nhỏ request nhưng gây lỗi nghiệp vụ nghiêm trọng. Theo dõi max và tail percentile cùng số replica vượt ngưỡng.

## 10. Transaction snapshot và cache cũng có thể làm dữ liệu cũ

Không phải mọi stale read đều do replication. Một transaction có thể đang giữ snapshot cũ theo isolation level; ORM/session cache có thể trả object đã load trước đó; application cache/CDN có thể chưa invalidation; read router có thể dùng endpoint cũ.

Khi điều tra, phân biệt:

- Replica chưa nhận/apply transaction.
- Query đang dùng snapshot được tạo trước commit.
- Cache key/version chưa được invalidate.
- Read routing tới node/region khác.
- Read-after-write request chạy trên connection/session cũ.
- Transaction isolation cho phép non-repeatable/old snapshot theo semantics.

Để xác minh, ghi transaction ID/snapshot metadata nếu có, endpoint thực tế, cache status, commit token, applied position và query timestamp. Chỉ tăng replication capacity sẽ không sửa stale snapshot hoặc cache invalidation bug.

## 11. Failover và consistency sau promotion

Khi primary mất, hệ thống có thể promote một replica thành primary. Nếu replica được chọn chưa nhận hoặc apply toàn bộ write đã ACK trên primary cũ, failover có thể làm mất transaction hoặc tạo một nhánh dữ liệu khác.

Các bước cần xác minh:

- Replica được chọn có phải candidate hợp lệ theo policy không?
- Applied/persisted position của candidate so với commit position cuối cùng?
- Có write đã ACK nhưng chưa replicate tới candidate không?
- Primary cũ có bị fencing để không tiếp tục nhận write không?
- DNS/service discovery/connection pool có chuyển sang primary mới đúng không?
- Read router có loại replica cũ hoặc node chưa đồng bộ không?
- Sau promotion, replica khác có theo đúng lineage/leader epoch mới không?
- Transaction in-flight/unknown được phân loại và reconciliation ra sao?

Không chỉ kiểm tra database endpoint trả connection sau failover. Cần đối chiếu dữ liệu đã commit, xác minh không split-brain và kiểm tra read/write path theo consistency contract.

## 12. Quorum và giới hạn của phép tính majority

Trong một số hệ thống replication dùng quorum, read quorum và write quorum có thể được thiết kế để giao nhau. Với mô hình đơn giản có (N) replica, read quorum (R), write quorum (W), điều kiện (R + W > N) tạo giao nhau về số lượng replica.

Tuy nhiên, công thức này không đủ để chứng minh consistency cho mọi database. Cần xét:

- Protocol commit và leader/term/epoch.
- Replica có được phép trả read từ dữ liệu chưa commit không.
- Transaction có nhiều key/partition hay không.
- Conflict resolution và concurrent write.
- Replica membership thay đổi thế nào khi node lỗi.
- Read có đi qua cache hoặc replica ngoài quorum không.
- Durability semantics của ACK và persistence.

Đừng áp dụng phép tính quorum của một key-value store cho database khác chỉ vì chúng đều có primary và replica. Dùng tài liệu của engine và fault test trên topology thực tế.

## 13. Đo replica lag bằng sequence/position

Đo lường tốt nên ghi các vị trí replication tại cùng một thời điểm:

- Primary generated/committed position.
- Replica received position.
- Replica flushed/persisted position.
- Replica applied/replayed position.
- Position/version được query thực tế nhìn thấy nếu có thể đo.

Khoảng cách sequence có thể đo số byte/log record/transaction chưa apply, nhưng không trực tiếp bằng thời gian nếu write rate thay đổi. Một lag 100 MB có thể tương đương vài giây lúc tải thấp hoặc nhiều phút lúc tải cao.

Ví dụ truy vấn PostgreSQL mang tính chẩn đoán, cần chạy theo quyền và phiên bản phù hợp:

```sql
-- Trên primary: vị trí WAL hiện tại
SELECT pg_current_wal_lsn();

-- Trên standby: vị trí WAL đã replay
SELECT pg_last_wal_replay_lsn(),
       pg_last_xact_replay_timestamp();
```

Timestamp replay có thể cũ khi primary không có transaction mới; nó không phải lúc nào cũng là “độ trễ hiện tại”. So sánh LSN và xem trạng thái replication theo phiên bản PostgreSQL sẽ đáng tin cậy hơn. Các lệnh này chỉ là ví dụ PostgreSQL; database khác có công cụ/position riêng như GTID, log sequence, replication offset hoặc apply watermark.

## 14. Workload và các pha kiểm thử

Để kiểm tra replica lag dưới tải, giữ workload ghi/đọc có thể tái tạo và ghi nhận operation ID/version.

Các pha nên có:

1. **Baseline:** replication khỏe, đo write rate, read latency, applied position và freshness.
2. **Ramp-up:** tăng write rate, transaction size hoặc concurrency theo bước.
3. **Fault onset:** gây network delay/loss, replica CPU/I/O pressure hoặc dừng apply theo kịch bản.
4. **Lag growth:** tiếp tục write và đo tốc độ phát sinh lag, stale-read rate và routing behavior.
5. **Fault removal:** phục hồi network/resource và xác minh replication tiếp tục.
6. **Catch-up:** đo apply throughput, remaining lag và thời điểm replica đạt freshness budget.
7. **Post-recovery:** tiếp tục workload để xác minh lag không tăng lại và session consistency được giữ.
8. **Reconciliation:** so sánh operation ledger, primary và replica sau khi đạt consistency predicate.

Với open-loop workload, ghi offered write/read rate và achieved throughput. Nếu generator tự giảm tốc khi database chậm, lag có thể trông nhỏ hơn do tải đầu vào đã giảm. Theo dõi cả load generator để bảo đảm nó không trở thành bottleneck.

## 15. Fault injection matrix

| Scenario | Fault được tạo trong môi trường test | Hành vi cần xác minh |
|---|---|---|
| Network latency | Thêm delay giữa primary và replica | Lag tăng có đo được; stale read bị chặn theo contract |
| Packet loss/disconnect | Gián đoạn replication channel | Replica chuyển trạng thái đúng; primary xử lý theo sync/async policy |
| Replica CPU saturation | Tăng tải query hoặc CPU cạnh tranh | Apply lag và query latency được quan sát; router không chọn replica quá stale |
| Replica storage throttling | Giới hạn I/O ở volume test | Persist/apply lag phân biệt được; backlog không bị che |
| Primary write burst | Tăng transaction rate/size | Capacity threshold, lag growth và admission/routing được đo |
| Long-running transaction | Giữ transaction/snapshot lâu theo plan | Ảnh hưởng tới apply/cleanup/retention được nhận diện |
| Replica restart | Restart một replica test | Catch-up, role và read eligibility đúng |
| Primary failover | Promote replica theo runbook | Acknowledged writes, fencing và read/write routing đúng |
| Replica rejoin | Đưa replica cũ trở lại | Replica phải bắt kịp lineage/epoch trước khi nhận read |
| Cache invalidation delay | Trì hoãn invalidation trong test | Stale cache được phân biệt với replica lag |

Không gây partition hoặc failover trên cluster production/shared nếu chưa có phạm vi và runbook được duyệt. Dùng topology test, dataset có thể tái tạo và fault injector có thể dừng.

## 16. Đọc cũ trong lúc lag: kiểm tra theo consistency contract

Một test cần ghi write marker duy nhất, sau đó thực hiện các kiểu đọc:

- Đọc primary ngay sau commit.
- Đọc từng replica ngay sau commit.
- Đọc cùng session qua nhiều replica.
- Đọc sau khi replica báo đã nhận log nhưng chưa apply.
- Đọc sau khi apply position vượt commit token.
- Đọc qua cache và qua API path thực tế.

Với mỗi lần đọc, lưu:

- `operation_id`/`write_id` và version mong đợi.
- Commit position/LSN/GTID nếu có.
- Replica ID, role, received/applied position.
- Transaction snapshot hoặc isolation level.
- Cache hit/miss và cache version.
- Kết quả query và thời gian.
- Routing decision và consistency mode.

Định nghĩa assertion theo contract:

- Read-your-writes: version trả về không thấp hơn version vừa commit.
- Monotonic reads: version trả về không giảm trong cùng session.
- Causal read: dependency version đã commit phải hiện diện trước khi đọc kết quả phụ thuộc.
- Eventual consistency: replica hội tụ trong freshness budget sau khi fault kết thúc và write rate ổn định.
- Strong read: kết quả tuân theo guarantee mà database endpoint/cơ chế read đã cam kết.

Không yêu cầu replica async phải trả dữ liệu mới ngay lập tức nếu contract cho phép eventual consistency. Khi đó test đánh giá giới hạn lag và hành vi ứng dụng trong stale window.

## 17. Read routing và fallback khi replica quá cũ

Khi replica vượt freshness budget, ứng dụng có thể:

- Route read nhạy freshness về primary.
- Chờ replica đạt minimum commit position trong một deadline.
- Chọn replica khác đã bắt kịp.
- Trả response stale có nhãn/version nếu business cho phép.
- Từ chối/retry request nếu không thể bảo đảm consistency.

Fallback cần có giới hạn để không làm primary quá tải. Nếu mọi read chuyển sang primary khi replica lag, primary có thể quá tải và làm write latency tăng, tạo thêm outage. Cần đo fallback rate, primary read headroom và admission control.

Một token-based policy có thể hoạt động như sau:

```text
write_result = commit_write()
required_position = write_result.commit_position

for replica in eligible_replicas:
    if replica.applied_position >= required_position:
        return read_from(replica)

if deadline_not_expired:
    wait_for_replica_progress()
else:
    return read_from_primary_or_apply_business_fallback()
```

Đây là pseudo-code. Position phải cùng hệ quy chiếu/lineage; không so sánh token giữa primary epoch hoặc cluster khác nhau nếu database không định nghĩa phép so sánh đó.

## 18. Data reconciliation sau catch-up và failover

Sau khi replica bắt kịp, cần đối chiếu dữ liệu. Chỉ thấy lag metric bằng zero chưa chứng minh mọi row/event đều đúng.

Các bước:

1. Chốt write set/operation ledger trong test window.
2. Chờ replication đạt position/predicate được định nghĩa.
3. So sánh số lượng và tập ID của record đã commit.
4. So sánh version/checksum hoặc hash theo partition/range nếu phù hợp.
5. Kiểm tra foreign key, uniqueness, aggregate invariant và quan hệ dữ liệu.
6. Tra cứu transaction unknown hoặc in-flight ở thời điểm failover.
7. Kiểm tra không có write bị mất hoặc apply hai lần.
8. Xác minh cache/read model được invalidation/rebuild.

Row count chỉ là kiểm tra sơ bộ: một record thiếu và một record trùng có thể giữ nguyên tổng số. Dùng key/ID và invariant nghiệp vụ. Với dữ liệu lớn, chia theo partition/range và dùng checksum có thể truy ngược mismatch.

## 19. SLI/SLO cho replica lag và stale reads

Các SLI nên phản ánh cả replication engine và hành trình người dùng:

| SLI | Cách đo | Ý nghĩa |
|---|---|---|
| Apply lag | Primary committed position so với replica applied position | Khoảng cách dữ liệu chưa nhìn thấy |
| Transport/persist lag | Generated/received/flushed position | Xác định tầng replication đang chậm |
| Freshness age | Tuổi dữ liệu mới nhất theo nguồn đo tin cậy | Độ mới của read replica |
| Stale-read rate | Số read vi phạm version/freshness contract / tổng read được kiểm tra | Tác động tới người dùng |
| Read-your-writes success | Session đọc thấy version vừa commit | Độ tin cậy sau write |
| Monotonic-read violation | Session nhận version thấp hơn version đã thấy | Phát hiện đọc lùi |
| Replica eligibility | Tỷ lệ thời gian replica đủ điều kiện nhận read | Chất lượng read capacity |
| Catch-up duration | Thời gian từ fault removal đến freshness predicate | Recovery time của replica |
| Reconciliation mismatch | Missing/duplicate/version/invariant mismatch | Tính đúng đắn sau hội tụ |

SLO cần nêu population, read class, freshness budget, percentile và failure window. Ví dụ minh họa: 99,9% truy vấn dashboard đọc dữ liệu không cũ hơn 5 giây; 100% read-your-writes của hành trình thanh toán thấy version vừa commit; replica được đưa lại vào read pool chỉ sau khi applied position đạt ngưỡng. Các con số thực tế phải dựa trên business contract và capacity.

Không đặt một SLO “replication lag dưới 1 giây” cho mọi hành trình nếu một số hành trình cần consistency mạnh hơn hoặc một số dashboard chấp nhận chậm hơn.

## 20. RTO và RPO trong replication

RPO cần được đo bằng write đã ACK nhưng không tồn tại sau failure/promotion. Với asynchronous replication, một số write đã commit trên primary có thể chưa đến replica được promote; mức mất dữ liệu phụ thuộc replication lag tại thời điểm failure và contract ACK.

RTO cần xác định end predicate:

- Primary mới được promote và nhận write.
- Read routing ổn định và không còn gọi node cũ.
- Replica đủ điều kiện được đưa lại vào read pool.
- Read-your-writes/monotonic reads đạt lại contract.
- Backlog và data reconciliation hoàn tất nếu business yêu cầu.

Ghi các mốc riêng: `time_to_detect`, `time_to_promote`, `time_to_write_ready`, `time_to_read_ready`, `time_to_freshness_restore` và `time_to_reconcile`. Process/endpoint healthy không tự động có nghĩa RTO đạt.

## 21. Ví dụ thực hành: cập nhật trạng thái đơn hàng và đọc từ replica

Một Order Service cập nhật đơn từ `PENDING` sang `CONFIRMED` trên primary. Trang chi tiết đơn đọc từ read replica để giảm tải. Trong điều kiện bình thường, replica thường bắt kịp nhanh; khi replication lag tăng, người dùng có thể thấy `PENDING` sau khi API update đã trả thành công.

**Giả thuyết:** dashboard tổng hợp có thể dùng eventual consistency trong freshness budget; trang xác nhận đơn phải bảo đảm read-your-writes. Nếu replica chưa apply commit token, router chờ trong deadline hoặc fallback primary. Khi replica phục hồi, nó chỉ trở lại read pool sau khi đạt eligibility predicate.

**Chuẩn bị:** ghi database version, topology, replication mode, router policy, cache policy, isolation level, write rate và SLO. Mỗi lần cập nhật có `order_id`, `operation_id` và version tăng dần.

**Baseline:** chạy update/read xen kẽ; đo commit position, replica apply position, stale-read rate, p99 và fallback rate.

**Fault:** thêm network delay hoặc giới hạn I/O trên replica test. Tiếp tục write và read. Ghi các lần đọc từ từng replica, cache và primary.

**Quan sát:** read-your-writes có vi phạm không? Monotonic read có lùi version không? Router có gửi read nhạy freshness tới replica stale không? Fallback có làm primary quá tải không?

**Recovery:** loại bỏ fault, đo catch-up rate, chờ applied position vượt commit token, đưa replica trở lại pool theo policy. Duy trì workload để phát hiện lag tăng lại.

**Đối chiếu:** so sánh order ID/version/state trên primary và replica sau catch-up; kiểm tra không thiếu hoặc lặp update, cache được invalidation và business invariant đúng. PASS khi freshness/consistency contract và SLI/SLO/RTO/RPO đạt.

## 22. Mẫu kế hoạch kiểm thử replica lag

```yaml
replica_consistency_experiment:
  experiment_id: order-read-replica-lag-01
  scope:
    environment: isolated_test
    primary: approved_primary
    replicas: approved_replica_set
    read_router: approved_router
  contract:
    eventual_freshness_budget: approved_duration
    read_your_writes: required_for_order_confirmation
    monotonic_reads: required_within_session
    rto_target: approved_duration
    rpo_target: approved_loss_window
    invariants:
      - acknowledged_primary_write_survives_defined_failure
      - session_version_never_moves_backward
      - no_missing_or_duplicate_order_update
  workload:
    model: open_loop
    write_rate: approved_rate
    read_rate: approved_rate
    session_mix: approved_mix
    continue_during_recovery: true
  fault:
    type:
      - replication_network_delay
      - replica_io_pressure
    fault_id: replica-lag-01
    target: approved_test_replica_path
  measurements:
    - primary_committed_position
    - replica_received_flushed_applied_positions
    - apply_lag_and_freshness_age
    - stale_read_and_monotonic_violation_rate
    - read_router_decision_and_fallback_rate
    - primary_and_replica_read_latency
    - catch_up_duration
    - post_recovery_reconciliation_mismatch
  acceptance:
    read_consistency_contract_pass: true
    freshness_within_budget: true
    replica_eligible_only_after_catch_up: true
    rto_rpo_within_target: true
    final_data_invariants_pass: true
  stop_conditions:
    - out_of_scope_database_impact
    - primary_capacity_safety_threshold_exceeded
    - acknowledged_write_loss_detected
    - split_brain_or_unfenced_primary
    - evidence_collection_failure
```

Các giá trị `approved_*` là placeholder cần thay bằng topology, contract và ngưỡng thực tế. Template không phải cấu hình production mặc định.

## 23. PASS, FAIL và INCONCLUSIVE

**PASS** khi:

- Replication mode, ACK point và consistency contract được xác định theo đúng database/version/configuration.
- Fault được xác minh và workload đạt mục tiêu.
- Replica lag được đo ở các mốc nhận, persist, apply và visibility phù hợp.
- Read routing đáp ứng freshness/read-your-writes/monotonic/causal requirement của từng hành trình.
- Replica stale không được nhận read nhạy freshness ngoài contract.
- Primary fallback và wait policy không gây quá tải hoặc vượt deadline.
- Replica catch-up đạt freshness budget và chỉ được đánh dấu eligible sau predicate.
- Write đã ACK được bảo toàn theo failure contract; reconciliation không có mismatch ngoài ngưỡng.
- RTO/RPO, SLI/SLO và invariant cuối cùng đạt.

**FAIL** khi:

- Read-your-writes hoặc monotonic reads bị vi phạm dù contract yêu cầu.
- Replica được route traffic khi chưa đạt eligibility/freshness predicate.
- Write đã ACK mất sau failover vượt RPO/contract.
- Lag tăng không giới hạn hoặc không catch up vì apply rate không vượt write rate.
- Fallback làm primary quá tải và gây cascade.
- Reconciliation phát hiện missing, duplicate hoặc version conflict ngoài contract.
- Split-brain hoặc stale primary tiếp tục nhận write.

**INCONCLUSIVE** khi:

- Không xác minh được fault hoặc replica role/position.
- Không có operation/version ledger để kiểm tra stale read.
- Clock skew hoặc thiếu telemetry khiến lag measurement không đáng tin cậy.
- Workload generator không đạt mục tiêu.
- Cache/snapshot behavior không được tách khỏi replication path.
- Không có nguồn chuẩn để reconciliation.

Không kết luận PASS chỉ vì replica báo healthy hoặc lag metric về zero. Cần kiểm tra consistency theo session/business contract và đối chiếu dữ liệu sau catch-up/failover.

## 24. Điều kiện dừng và an toàn

Chỉ chạy fault injection trên topology test hoặc phạm vi đã được phê duyệt. Stop condition nên gồm:

- Fault lan ra primary/replica hoặc tenant ngoài phạm vi.
- Primary read/write saturation vượt ngưỡng dừng.
- Replication log retention/storage sắp chạm giới hạn an toàn.
- Có dấu hiệu split-brain, hai primary hoặc leader epoch không rõ.
- Write đã ACK có dấu hiệu mất vượt giới hạn test.
- Replica không thể catch up trong thời gian tối đa đã định.
- Read router tiếp tục gửi traffic nhạy freshness tới replica stale.
- Không còn artifact/operation ledger để xác minh dữ liệu.

Khi dừng, loại bỏ fault theo runbook, bảo vệ primary và replication log, giữ lại position/role evidence, ngừng route replica không đủ điều kiện và thực hiện reconciliation. Không xóa replication slot/log hoặc promote node thủ công để làm metric xanh khi chưa xác định ảnh hưởng dữ liệu.

## 25. Những sai lầm thường gặp

- **Coi replica healthy là đã bắt kịp.** Health process không đo apply position hoặc freshness.
- **Chỉ đo lag bằng timestamp.** Clock skew và idle primary có thể làm số đo sai nghĩa.
- **Đồng nhất received với applied.** Replica có thể đã nhận log nhưng query chưa thấy dữ liệu.
- **Dùng sleep cố định sau write.** Lag thay đổi theo tải và không có bảo đảm.
- **Route mọi read sang replica khỏe.** Replica khỏe nhưng dữ liệu có thể cũ hơn contract.
- **Không có read-your-writes.** Người dùng thấy trạng thái vừa ghi biến mất.
- **Nhầm linearizability với serializability.** Hai guarantee giải quyết vấn đề khác nhau.
- **Áp dụng quorum formula máy móc.** Protocol và failure model quyết định semantics thực.
- **Bỏ qua cache và transaction snapshot.** Stale read có thể không xuất phát từ replication.
- **Fallback tất cả read về primary.** Có thể tạo overload khi lag tăng trên diện rộng.
- **Đưa replica trở lại pool ngay sau restart.** Replica có thể chưa catch up hoặc theo lineage cũ.
- **Chỉ so sánh row count.** Không phát hiện thiếu/trùng có cùng tổng số.
- **Coi zero lag là toàn vẹn dữ liệu.** Cần đối chiếu ID, version và invariant.

Replica lag và stale read là vấn đề về thời điểm dữ liệu được nhận, persist, apply và nhìn thấy qua từng đường đọc. Kiểm thử cần xác định consistency contract cho mỗi hành trình, đo replication position thay vì chỉ dựa vào một timestamp, và xác minh router xử lý đúng khi replica chưa bắt kịp. Khi fault kết thúc, replica chỉ nên nhận traffic phù hợp sau khi đạt freshness predicate; dữ liệu cần được đối chiếu theo operation ID, version và invariant. Chỉ khi read behavior, failover, SLI/SLO và RTO/RPO đều đáp ứng contract, nhóm mới có bằng chứng rằng hệ thống xử lý replica lag đáng tin cậy.
