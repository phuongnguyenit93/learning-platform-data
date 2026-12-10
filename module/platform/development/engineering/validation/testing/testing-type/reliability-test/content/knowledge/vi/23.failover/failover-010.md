# Trở về cấu hình bình thường mà không tạo sự cố lần hai

Sau khi một hệ thống chuyển sang site, cluster hoặc node dự phòng, dịch vụ có thể đã phục hồi đối với người dùng nhưng vẫn chưa trở về trạng thái vận hành ổn định ban đầu. Database có thể đang chạy trên primary mới, replication về site cũ chưa bắt kịp, cache và queue còn backlog, cấu hình đã thay đổi trong lúc ứng cứu, hoặc routing vẫn trỏ một phần traffic tới môi trường cũ. Đưa hệ thống trở lại cấu hình bình thường là một thay đổi có rủi ro riêng: nếu chuyển vai trò hoặc traffic quá sớm, tổ chức có thể tạo ra lần gián đoạn thứ hai, mất dữ liệu mới phát sinh hoặc rơi vào split-brain.

Trong kiểm thử độ tin cậy, failover thành công mới chứng minh hệ thống có thể tiếp tục phục vụ sau khi thành phần chính gặp sự cố. Cần kiểm thử thêm quá trình phục hồi và failback: xác minh nguyên nhân ban đầu đã được xử lý, đồng bộ dữ liệu, fencing môi trường cũ, chuyển traffic theo từng bước, theo dõi SLI/SLO và giữ khả năng quay lại trạng thái an toàn. Có trường hợp lựa chọn tốt nhất là tiếp tục vận hành trên site dự phòng lâu hơn hoặc giữ site đó làm primary mới; “trở về bình thường” phải được định nghĩa theo trạng thái an toàn và mục tiêu nghiệp vụ, không chỉ theo vị trí hạ tầng ban đầu.

Bài học này trình bày cách lập kế hoạch trở về cấu hình bình thường sau failover, đặt các cổng xác minh trước khi chuyển vai trò, kiểm soát replication và traffic, kiểm thử lỗi ở từng giai đoạn, và thu thập bằng chứng phục hồi theo RTO/RPO. Mục tiêu là chứng minh hệ thống có thể hoàn tất failback có kiểm soát mà không làm phát sinh outage, split-brain, mất giao dịch hoặc sai lệch dữ liệu.

## 1. Phân biệt failover, failback và khôi phục vận hành

Các thuật ngữ cần được dùng chính xác vì chúng mô tả những hành động và rủi ro khác nhau:

- **Failover:** chuyển vai trò phục vụ từ thành phần/site đang lỗi sang thành phần/site dự phòng.
- **Failback:** chuyển vai trò hoặc traffic từ môi trường đang phục vụ sau failover trở về môi trường đã được phục hồi hoặc môi trường được chọn làm primary theo thiết kế.
- **Failback readiness:** trạng thái đã đáp ứng các điều kiện kỹ thuật và nghiệp vụ để có thể chuyển về.
- **Switchover:** chuyển vai trò có kế hoạch khi các thành phần vẫn hoạt động; thường có thời gian drain và đồng bộ được chuẩn bị trước.
- **Recovery:** khôi phục thành phần, dữ liệu, cấu hình và khả năng phục vụ về trạng thái được chấp nhận.
- **Normal operating mode:** trạng thái vận hành được định nghĩa bởi topology, vai trò, capacity, SLI/SLO và quy trình vận hành; không nhất thiết phải là site từng giữ vai trò primary trước sự cố.

Ví dụ, khi site A gặp lỗi và site B được promote, người dùng có thể đã truy cập bình thường qua B. Việc site A khởi động lại không có nghĩa A đã sẵn sàng nhận traffic hoặc trở lại primary. A có thể cần rebuild dữ liệu từ B, xác minh phiên bản schema, đồng bộ log và chạy kiểm tra độc lập trước khi được cân nhắc cho failback.

Một quy trình tốt tách hai quyết định:

1. **Khôi phục năng lực:** làm cho môi trường cũ an toàn, đồng bộ và có đủ capacity.
2. **Chuyển vai trò:** quyết định có chuyển traffic hoặc primary role về môi trường đó hay tiếp tục dùng môi trường hiện tại.

Không gộp hai quyết định thành một thao tác tự động chỉ dựa trên việc process hoặc health endpoint đã UP.

## 2. Định nghĩa trạng thái bình thường trước khi thử

Không thể xác nhận đã trở về bình thường nếu chưa định nghĩa trạng thái đích. Tài liệu vận hành cần mô tả ít nhất:

- Site/cluster nào đang giữ vai trò primary và secondary.
- Thành phần nào được phép nhận ghi.
- Replication direction và chế độ đồng bộ.
- Routing, DNS, load balancer và service discovery trỏ tới đâu.
- Phiên bản ứng dụng, schema, feature flag và cấu hình nào được chấp nhận.
- Cache, queue, scheduler và background worker nào đang hoạt động.
- Capacity dự phòng còn lại sau khi chuyển vai trò.
- SLI/SLO nào phải đạt trước, trong và sau failback.
- RTO/RPO áp dụng cho từng hành trình và miền dữ liệu.
- Điều kiện để dừng, hoãn hoặc hủy failback.

Một trạng thái đích có thể là:
- Site A trở lại primary, site B thành secondary.
- Site B tiếp tục primary, site A được rebuild thành secondary.
- Một vùng mới trở thành primary do site A không còn phù hợp.
- Một số workload chuyển về A, workload khác tiếp tục ở B theo mô hình phân vùng.

Không coi vị trí vật lý ban đầu là yêu cầu bắt buộc nếu topology hiện tại đã thay đổi hoặc site đó không còn đáp ứng mục tiêu. Tiêu chí là trạng thái được phê duyệt, nhất quán dữ liệu và khả năng phục vụ ổn định.

## 3. Bất biến phải giữ trong toàn bộ quá trình

Trước khi thiết kế kịch bản, xác định các bất biến không được vi phạm:

1. Chỉ có một writer hợp lệ cho mỗi miền dữ liệu single-primary.
2. Mọi transaction đã được xác nhận tuân theo durability và RPO đã cam kết.
3. Không ghi đồng thời lên hai bản sao nếu hệ thống không có cơ chế multi-writer được thiết kế.
4. Không chuyển traffic tới instance chưa đạt readiness và kiểm tra nghiệp vụ.
5. Không xóa hoặc ghi đè dữ liệu mới hơn bằng bản sao cũ.
6. Mỗi thao tác ghi có thể được truy vết và đối soát.
7. Request đang chạy được drain hoặc retry an toàn.
8. Queue và scheduler không xử lý cùng một công việc theo cách tạo side effect trùng.
9. Có tiêu chí abort và đường quay lại trạng thái an toàn.
10. Bằng chứng đủ để xác định ai chuyển vai trò, khi nào, dựa trên điều kiện nào.

Với hệ thống active-active, bất biến cần mô tả theo partition, ownership, conflict resolution hoặc consensus. Không áp dụng quy tắc single-primary một cách máy móc nếu kiến trúc cho phép nhiều writer, nhưng phải chỉ ra cơ chế giải quyết xung đột và cách kiểm thử nó.

## 4. Vì sao failback có thể gây sự cố lần hai

Failback thường diễn ra sau khi hệ thống đã chịu một sự cố. Lúc này có thể còn nhiều điều kiện bất thường:

- Site cũ vừa khởi động lại và chưa được kiểm chứng dưới tải.
- Replication lag còn lớn hoặc log cần đồng bộ chưa hoàn tất.
- Site mới đang giữ các giao dịch phát sinh trong thời gian failover.
- Cấu hình hai site đã lệch do thay đổi khẩn cấp.
- DNS, connection pool hoặc cache client còn giữ endpoint cũ.
- Message backlog và scheduled job chưa được drain.
- Certificate, secret, quota hoặc firewall rule khác nhau.
- Database version hoặc schema migration không tương thích ngược.
- Capacity ở site dự phòng giảm vì một phần tài nguyên đã được dùng để phục hồi site cũ.
- Nguyên nhân sự cố ban đầu chưa được xác định hoặc vẫn còn tồn tại.

Nếu chuyển primary trước khi đồng bộ dữ liệu, có thể mất các giao dịch chỉ tồn tại ở site đang phục vụ. Nếu bật lại writer cũ trước khi fencing writer mới, có thể tạo split-brain. Nếu đổi routing toàn bộ cùng lúc, một nhóm client có thể tiếp tục ghi vào site cũ trong khi nhóm khác ghi vào site mới.

Do đó, failback cần được coi là một change có blast radius cao, có preflight, approval theo quy trình tổ chức, quan sát trực tiếp và điểm dừng rõ ràng.

## 5. Chọn chiến lược: failback hay tiếp tục trên site dự phòng

Không phải mọi failover đều cần failback ngay. Cần đánh giá chi phí và rủi ro của từng lựa chọn.

| Chiến lược | Khi phù hợp | Rủi ro/công việc cần kiểm soát |
|---|---|---|
| Failback về site ban đầu | Nguyên nhân đã được xử lý, site đạt capacity và dữ liệu đồng bộ | Chuyển vai trò, replication đảo chiều, routing và cache |
| Giữ site dự phòng làm primary | Site hiện tại ổn định, failback có rủi ro hoặc chưa cần thiết | Cần rebuild site cũ làm secondary và cập nhật tài liệu |
| Chuyển sang site thứ ba | Hai site hiện tại không còn đáp ứng mục tiêu | Migration, routing, replication và thay đổi topology |
| Chuyển từng workload | Kiến trúc hỗ trợ phân vùng và có thể kiểm soát độc lập | Phụ thuộc chéo, dữ liệu dùng chung và thứ tự chuyển |

Quyết định cần xét:
- SLI/SLO hiện tại có đạt ổn định không?
- Nguyên nhân gốc đã được xử lý và xác minh chưa?
- Site cũ có đủ capacity và dependency không?
- Replication có thể đạt RPO yêu cầu không?
- Có cửa sổ bảo trì và nhân lực giám sát không?
- Thời gian failback có tạo rủi ro lớn hơn việc giữ trạng thái hiện tại không?
- Việc giữ site dự phòng làm primary có ảnh hưởng compliance, latency hoặc chi phí không?

Kịch bản kiểm thử nên bao gồm cả trường hợp quyết định **không failback**. Một quy trình an toàn phải có quyền hoãn chuyển vai trò khi điều kiện chưa đạt.

## 6. State machine cho quy trình trở về bình thường

Một state machine giúp ngăn bỏ qua bước và làm rõ hành động hợp lệ ở mỗi giai đoạn.

~~~text
SECONDARY_SERVING
        |
        v
INCIDENT_CONTAINED
        |
        v
ORIGINAL_SITE_RECOVERED
        |
        v
TARGET_HEALTH_VALIDATED
        |
        v
REPLICATION_REBUILD
        |
        v
REPLICATION_CAUGHT_UP
        |
        v
FAILBACK_READY
        |
        v
WRITE_FENCE_AND_DRAIN
        |
        v
ROLE_SWITCH
        |
        v
CONTROLLED_TRAFFIC_SHIFT
        |
        v
POST_SWITCH_VERIFY
        |
        v
NORMAL_STABLE
~~~

Mỗi trạng thái cần có:
- Điều kiện vào.
- Hành động được phép.
- Điều kiện thoát.
- Timeout hoặc deadline.
- Tín hiệu quan sát.
- Điều kiện abort.
- Người hoặc hệ thống có quyền chuyển trạng thái.
- Bằng chứng được lưu.

Nếu bất kỳ gate nào thất bại, quy trình chuyển sang trạng thái PAUSED, ABORTED hoặc trạng thái vận hành an toàn đã định. Không được tự động nhảy từ ORIGINAL_SITE_RECOVERED sang ROLE_SWITCH chỉ vì probe trả UP.

## 7. Preflight trước khi phục hồi site cũ

Trước khi cho site cũ tham gia topology, cần xác minh:

### Hạ tầng
- Compute, storage, network và power ổn định.
- Node, volume và filesystem không còn lỗi chưa xử lý.
- Firewall, route, DNS và load balancer đúng cấu hình.
- Đồng hồ hệ thống đồng bộ trong giới hạn.
- Capacity đủ cho workload dự kiến và recovery overhead.

### Ứng dụng
- Phiên bản binary và runtime tương thích.
- Cấu hình, secret và certificate đúng.
- Schema đã ở phiên bản được hỗ trợ.
- Feature flag và policy giống trạng thái đích.
- Background worker và scheduler chưa tạo side effect ngoài ý muốn.
- Health, readiness và synthetic transaction đạt.

### Dữ liệu
- Database có thể mở và kiểm tra integrity.
- Bản sao được nhận diện đúng vai trò.
- Không có writer cũ chưa bị fencing.
- Replication channel hoạt động.
- Log/sequence/watermark có thể so sánh.
- Snapshot hoặc backup dùng trong recovery có nguồn và thời điểm rõ.

### Vận hành
- Runbook failback đã được rà soát.
- Người chịu trách nhiệm và kênh liên lạc trực ca đã sẵn sàng.
- Kill switch và abort path đã được thử.
- Monitoring dashboard và alert đang hoạt động.
- Có đủ bằng chứng để so sánh trước/sau.

Preflight không chỉ là checklist tĩnh. Các kiểm tra quan trọng cần được thực thi và ghi kết quả gắn với change/run ID.

## 8. Xác định và xử lý nguyên nhân sự cố ban đầu

Không nên failback nếu nguyên nhân đã làm site cũ mất khả năng phục vụ vẫn còn. Ví dụ:
- Storage đầy hoặc lỗi filesystem chưa được khắc phục.
- Network partition chưa ổn định.
- Bug trong phiên bản ứng dụng vẫn còn trên site cũ.
- Quota hoặc rate limit tiếp tục gây lỗi.
- Certificate hết hạn chưa được thay.
- Replication configuration sai.
- Một dependency dùng chung vẫn đang suy giảm.

Cần ghi:
- Triệu chứng ban đầu.
- Root cause đã xác nhận hay giả thuyết còn mở.
- Thay đổi khắc phục.
- Bằng chứng thay đổi đã có hiệu lực.
- Thời gian quan sát ổn định.
- Kịch bản tái phát cần kiểm tra.

Nếu chưa thể xác định root cause, có thể phục hồi site cũ thành secondary ở trạng thái cách ly và tiếp tục điều tra. Không cần đưa nó trở lại luồng ghi để chứng minh rằng máy đã khởi động được.

## 9. Fencing writer cũ và ngăn split-brain

Split-brain xảy ra khi hai node/site cùng tin rằng mình có quyền primary và cùng nhận ghi. Đây là một trong những rủi ro nghiêm trọng nhất khi failback.

Trước khi chuyển quyền ghi:
- Xác định writer hiện tại và authority quản lý vai trò.
- Thu hồi hoặc vô hiệu hóa quyền ghi của writer cũ.
- Dừng hoặc fence node/site cũ nếu cần.
- Xác minh lease, epoch, term hoặc generation mới.
- Xác minh client và proxy không thể ghi vào writer đã bị fence.
- Chỉ cấp quyền cho writer mới sau khi authority xác nhận chuyển đổi.

Các cơ chế có thể dùng tùy kiến trúc:
- Quorum/consensus và leader election.
- Lease có fencing token tăng đơn điệu.
- Storage-level reservation hoặc fencing.
- Credential/role revocation.
- Network isolation có xác minh.
- Orchestrator duy nhất quản lý primary role.

Chỉ tắt process không luôn đủ. Process có thể tiếp tục chạy trên node bị partition, hoặc một client giữ connection cũ. Cần kiểm tra tại điểm nhận ghi rằng token/epoch hiện tại hợp lệ và writer cũ bị từ chối.

## 10. Đo replication lag và chọn watermark

Trước khi chuyển vai trò, site đích phải có đầy đủ dữ liệu cần thiết theo consistency contract. Với replication bất đồng bộ, site nhận có thể chậm hơn nguồn. Cần xác định lag bằng LSN, binlog position, transaction sequence, offset hoặc watermark tương ứng với nền tảng.

Các tín hiệu:
- Current source position.
- Replica received position.
- Replica applied position.
- Replication lag theo bytes và thời gian.
- Transaction đang in-flight.
- Long-running transaction.
- Replication slot/log retention.
- Error hoặc gap trong replication stream.
- Watermark cuối đã xác nhận.

Không chỉ dựa vào metric lag trung bình. Cần xác định watermark của transaction cuối cùng đã được commit và được áp dụng ở site đích. Với hệ thống yêu cầu zero data loss, cần semantics đồng bộ hoặc cơ chế xác nhận commit phù hợp; không suy luận zero RPO từ biểu đồ lag đang bằng 0 trong một thời điểm.

Ví dụ kiểm tra:
1. Tạo các transaction thử có sequence tăng dần.
2. Ghi lại commit marker ở source.
3. Theo dõi received/applied position ở target.
4. Xác minh target đã áp dụng tới watermark yêu cầu.
5. Đối chiếu các bản ghi và quan hệ nghiệp vụ.
6. Lặp lại trong khi workload đại diện vẫn chạy.
7. Ghi thời điểm lag đạt ngưỡng và duy trì ổn định.

## 11. Chuyển hướng replication sau failover

Sau khi B được promote làm primary, hướng replication có thể đã đổi: A có thể cần trở thành replica của B. Không được đơn giản bật lại replication cũ nếu timeline hai bên đã phân nhánh.

Cần xác định:
- Site nào là nguồn authoritative hiện tại.
- Site cũ có dữ liệu diverged hay không.
- Có cần rebuild replica từ snapshot mới không.
- Log position nào là điểm bắt đầu an toàn.
- Có transaction nào chỉ tồn tại ở site cũ không.
- Cơ chế conflict resolution có được thiết kế không.
- Khi nào được phép bật reverse replication.

Trong nhiều kiến trúc single-primary, cách an toàn là loại bỏ hoặc cách ly bản sao cũ, sau đó seed/rebuild nó từ primary đang phục vụ và bắt đầu replication theo hướng mới. Không cố merge hai nhánh ghi nếu hệ thống không có semantics giải quyết conflict được kiểm chứng.

Kiểm thử cần chứng minh reverse replication không ghi đè dữ liệu mới, không bỏ sót transaction và có thể bắt kịp dưới workload thực tế.

## 12. Đối soát dữ liệu trước khi failback

Replication position đạt không nhất thiết chứng minh dữ liệu nghiệp vụ đúng. Cần đối soát theo miền dữ liệu:

- Số lượng bản ghi theo partition hoặc khoảng thời gian.
- Tổng tiền, số dư hoặc các invariant tài chính.
- Quan hệ khóa ngoại và tham chiếu.
- Trạng thái giao dịch cuối.
- Event/outbox/inbox đã commit.
- Queue offset và consumer checkpoint.
- Sequence/version theo aggregate.
- Bản ghi bị xóa, tombstone và soft-delete.
- Dữ liệu có TTL hoặc expiration.
- Dữ liệu được cập nhật ngoài database chính.

Đối soát nên có checksum, aggregate count, range query hoặc business invariant phù hợp. Một checksum toàn bảng có thể không thực tế với dữ liệu lớn; có thể dùng phân vùng, sample có chủ đích hoặc kiểm tra theo watermark, nhưng phải ghi rõ giới hạn.

Nếu phát hiện sai lệch:
1. Dừng gate failback.
2. Xác định nguồn authoritative.
3. Phân loại sai lệch là thiếu, thừa, trùng hay xung đột.
4. Đánh giá ảnh hưởng nghiệp vụ.
5. Thực hiện reconciliation theo runbook.
6. Chạy lại kiểm tra cho đến khi đạt.
7. Lưu bằng chứng trước/sau.

Không tự động ghi đè dữ liệu chỉ để làm hai bản sao giống nhau. Dữ liệu mới hơn hoặc giao dịch đã được xác nhận phải được bảo vệ theo consistency contract.

## 13. Drain write traffic và xử lý giao dịch đang chạy

Chuyển primary cần một ranh giới rõ giữa writer cũ và writer mới. Có thể dùng một giai đoạn ngừng nhận ghi mới, hoàn tất transaction đang chạy và xác nhận watermark cuối.

Quy trình khái niệm:
1. Đưa API hoặc database vào chế độ drain/freeze ghi theo chính sách.
2. Ngừng nhận command mới hoặc trả trạng thái retryable phù hợp.
3. Chờ transaction đang chạy hoàn tất trong deadline.
4. Xử lý transaction chưa rõ kết quả bằng idempotency key và reconciliation.
5. Ghi lại commit watermark cuối cùng.
6. Xác nhận replication target đã áp dụng tới watermark.
7. Fence writer cũ.
8. Chuyển quyền primary.
9. Mở ghi trên writer mới sau khi xác minh.

Nếu không thể dừng toàn bộ write traffic, cần một giao thức chuyển đổi không mất ghi, ví dụ write forwarding, proxy epoch hoặc cơ chế leader fencing được thiết kế. Không tự sáng tạo một cửa sổ dual-write tạm thời nếu hệ thống không hỗ trợ.

Client timeout trong lúc drain có thể không biết transaction đã commit chưa. API cần trả trạng thái rõ hoặc cung cấp cách tra cứu theo command/transaction ID.

## 14. Chuyển primary role theo một cổng có kiểm soát

Khi đã đạt readiness, replication catch-up, data reconciliation và fencing, mới thực hiện role switch. Các bước cụ thể tùy database, cluster manager hoặc nền tảng; runbook cần dùng thao tác được hỗ trợ và ghi lại kết quả.

Cần xác minh:
- Authority chỉ công nhận một primary.
- Writer mới có epoch/term mới.
- Writer cũ từ chối ghi.
- Replication direction đổi đúng.
- Connection pool và service discovery nhận role mới.
- Backup, CDC, monitoring và scheduled job theo primary mới.
- Consumer hoặc worker không dùng endpoint cũ.
- Các transaction sau switch ghi vào đúng nguồn.

Không coi lệnh promote thành công là bằng chứng toàn hệ thống đã chuyển vai trò. Cần xác minh qua đường ghi thực tế và đối chiếu dữ liệu sau switch.

## 15. Chuyển traffic theo từng bước

Sau role switch, traffic có thể được chuyển từng phần thay vì đổi tất cả trong một thời điểm, nếu kiến trúc hỗ trợ. Ví dụ:
- Chuyển một nhóm canary hoặc tenant thử nghiệm.
- Quan sát error rate, latency, data correctness và dependency.
- Tăng tỷ lệ traffic theo các bước đã định.
- Giữ khả năng dừng chuyển nếu có dấu hiệu xấu.
- Chuyển toàn bộ sau khi các gate đạt.

Bảng minh họa:

| Giai đoạn | Traffic tới target | Gate trước khi tăng |
|---|---:|---|
| Canary | 1% | Synthetic transaction và write/read consistency đạt |
| Small batch | 10% | Error rate, p99 và replication ổn định |
| Mid shift | 25–50% | Capacity, queue, cache và dependency đạt |
| Majority | 75–90% | SLI/SLO ổn định trong cửa sổ quan sát |
| Full | 100% | Data reconciliation và routing xác nhận |

Tỷ lệ và thời gian phải được chọn theo kiến trúc. Một database primary không thể luôn nhận 1% write traffic như load balancer stateless; với stateful service, có thể cần switch quyền ghi tại một ranh giới transaction rồi mới chuyển application traffic. Bảng chỉ minh họa traffic shifting cho thành phần có thể phân luồng an toàn.

DNS TTL không bảo đảm mọi client đổi endpoint đúng thời điểm. Connection pool, proxy cache và long-lived connection có thể giữ route cũ. Cần kiểm tra ở nhiều lớp: DNS resolver, service discovery, ingress, load balancer, application client và database connection.

## 16. Readiness, health và synthetic transaction sau switch

Sau khi site cũ phục hồi, readiness chỉ nên đạt khi các điều kiện nhận traffic an toàn được đáp ứng. Health endpoint có thể kiểm tra process và dependency, nhưng cần thêm synthetic transaction để xác minh đường nghiệp vụ.

Một bộ kiểm tra:
- Đọc một bản ghi thử có version đã biết.
- Ghi một giao dịch thử trong tenant/test namespace.
- Đọc lại từ endpoint được định tuyến.
- Xác minh transaction ID và version.
- Kiểm tra event/outbox được tạo nếu workflow yêu cầu.
- Xác minh consumer hoàn tất theo SLA.
- Xác minh không có ghi vào writer đã bị fence.
- Xác minh request mới không còn tới endpoint cũ.

Synthetic transaction phải có dữ liệu cô lập, idempotency key riêng và cleanup an toàn. Không dùng giao dịch thật hoặc tài khoản khách hàng trong test failback nếu không có phê duyệt và kiểm soát phù hợp.

## 17. Cache, session và connection sau chuyển đổi

Ngay cả khi database đã chuyển vai trò, các lớp giữ trạng thái có thể còn tham chiếu tới site cũ:

- Cache có dữ liệu stale hoặc invalidation chưa lan.
- Session store hoặc token chứa endpoint/region cũ.
- Connection pool giữ connection tới primary cũ.
- DNS cache và service discovery chưa cập nhật.
- HTTP keep-alive hoặc gRPC channel còn kết nối cũ.
- Client SDK có retry hoặc failover state được cache.
- Read replica routing chưa đổi.

Cần xác định cache nào có thể giữ, cache nào cần invalidate hoặc warm lại, và dữ liệu nào không được dùng nếu version/watermark cũ. Với connection pool, có thể cần đóng connection cũ theo cách drain an toàn và tạo connection mới sau khi role switch.

Kiểm thử phải quan sát request thực tế qua các lớp này. Không chỉ kiểm tra cấu hình DNS mới rồi giả định mọi client đã dùng endpoint mới.

## 18. Queue, scheduler và công việc nền

Failover có thể làm thay đổi ownership của consumer, scheduler hoặc background worker. Khi failback:
- Chỉ một worker hợp lệ được xử lý job single-owner.
- Message đang in-flight được ACK, retry hoặc trả lại theo semantics.
- Offset/checkpoint được tiếp tục từ vị trí đúng.
- Scheduled job không chạy trùng giữa hai site.
- Lease và fencing token ngăn worker cũ tiếp tục tác động.
- Backlog được drain theo capacity và không tạo burst.
- Dead-letter và poison event được giữ để xử lý có kiểm soát.

Ví dụ, hai scheduler cùng chạy job tính phí hàng ngày có thể tạo side effect trùng. Cần lease/leader ownership hoặc idempotency ở cấp job. Chỉ tắt scheduler ở một site mà không xác minh process đã dừng có thể chưa đủ.

Kiểm thử nên tạo job có run ID và business key riêng, failover/failback trong khi job đang chạy, rồi xác minh chỉ có một tác động cuối hoặc có cơ chế dedup đúng.

## 19. Cấu hình và schema drift giữa hai site

Trong thời gian ứng cứu, operator có thể thay đổi:
- Environment variable hoặc secret.
- Feature flag.
- Firewall và route.
- Resource limit và autoscaling.
- Database parameter.
- Schema migration.
- Certificate và key rotation.
- API quota hoặc credential.
- Consumer concurrency.
- Retry/timeout policy.

Nếu site cũ được phục hồi từ snapshot cấu hình cũ, nó có thể thiếu những thay đổi cần thiết để tương thích với primary mới. Trước failback, so sánh cấu hình mong muốn với cấu hình thực tế và xác minh version.

Schema migration cần đặc biệt cẩn thận. Nếu ứng dụng mới đã thêm column hoặc thay semantics, site cũ không thể trở lại writer nếu binary/schema không tương thích. Dùng chiến lược expand/contract và kiểm tra tương thích trong giai đoạn rolling.

Lưu manifest cấu hình trước và sau failover, các thay đổi khẩn cấp và kết quả drift check. Không copy toàn bộ cấu hình từ site này sang site khác nếu có giá trị đặc thù môi trường như endpoint, secret hoặc identity.

## 20. Capacity và tải khi trở về

Site cũ có thể đã hoạt động trong chế độ bảo trì hoặc chỉ chạy một phần capacity. Trước khi chuyển traffic, xác minh:
- CPU, memory và storage headroom.
- Network bandwidth và connection capacity.
- Database connection pool, IOPS và replication overhead.
- Cache warm-up và hit ratio.
- Queue consumer throughput.
- Dependency quota và rate limit.
- Autoscaling behavior.
- Capacity của site còn lại sau khi vai trò đổi.

Khi traffic chuyển về, tải có thể tăng nhanh hơn khả năng scale. Một hệ thống vừa phục hồi có thể đồng thời chịu workload thật, replication catch-up, cache warm-up và backlog drain. Cần phân bổ capacity cho cả bốn hoạt động.

Thử load ramp theo các bước có ngưỡng dừng. Đo achieved throughput, p95/p99, error rate, resource saturation và backlog. Nếu site mới không đạt capacity, giữ traffic ở site đang phục vụ hoặc giảm tốc độ chuyển.

## 21. SLI/SLO, RTO và RPO cho failback

RTO/RPO thường được đo cho sự cố ban đầu, nhưng quá trình failback cũng cần mục tiêu thời gian và tính toàn vẹn riêng.

Định nghĩa:
- **Failback preparation time:** thời gian phục hồi site cũ tới trạng thái đủ điều kiện.
- **Replication catch-up time:** thời gian để target đạt watermark.
- **Write freeze duration:** thời gian nghiệp vụ bị hạn chế ghi.
- **Role switch duration:** thời gian chuyển primary authority.
- **Traffic convergence time:** thời gian client và routing dùng target mới.
- **Post-switch stabilization time:** thời gian để SLI/SLO ổn định.
- **Failback data loss:** số transaction đã xác nhận nhưng không tồn tại sau chuyển đổi; mục tiêu thường phải theo RPO được cam kết.

SLI/SLO nên đo:
- Tỷ lệ request thành công theo hành trình.
- p95/p99 latency.
- Tỷ lệ transaction commit và transaction unknown.
- Replication lag và oldest unapplied position.
- Tỷ lệ traffic tới từng site.
- Tỷ lệ request còn tới endpoint cũ.
- Queue lag và thời gian xử lý công việc cũ nhất.
- Data reconciliation mismatch.
- Error rate sau từng bước traffic shift.

Không tính thời gian failback bằng thời gian chạy lệnh promote. Hành trình chỉ hoàn tất khi routing, data, consumer và người dùng đều hoạt động đúng trong cửa sổ ổn định đã định.

## 22. Kịch bản kiểm thử failback có kiểm soát

Một kịch bản end-to-end có thể thực hiện theo các giai đoạn sau:

### Baseline và failover ban đầu
1. Ghi version, topology, role, replication position và SLI/SLO.
2. Tạo giao dịch có ID/sequence riêng.
3. Tiêm lỗi vào site primary theo kịch bản đã phê duyệt.
4. Thực hiện failover sang site dự phòng.
5. Xác minh writer cũ bị fence và site mới phục vụ.
6. Đo RTO/RPO và đối soát giao dịch.

### Phục hồi site cũ
1. Khắc phục nguyên nhân lỗi trong môi trường thử.
2. Khởi động site cũ ở chế độ không nhận ghi.
3. Kiểm tra hạ tầng, ứng dụng, schema và cấu hình.
4. Xác minh replication direction từ primary hiện tại sang site cũ.
5. Rebuild hoặc resync dữ liệu theo runbook.
6. Chờ watermark catch-up và chạy data reconciliation.
7. Kiểm tra capacity, readiness và synthetic transaction chỉ đọc.

### Chuẩn bị failback
1. Xác nhận root cause đã được xử lý.
2. Xác minh không còn writer cũ hoặc lease cũ.
3. Đánh giá RPO, transaction pending và queue.
4. Xác nhận traffic drain/freeze có thể thực hiện.
5. Kiểm tra abort path và trạng thái an toàn nếu dừng giữa chừng.
6. Đặt các ngưỡng SLI/SLO và người quyết định tiếp tục.

### Chuyển vai trò và traffic
1. Drain write traffic hoặc dùng cơ chế chuyển đổi được thiết kế.
2. Ghi watermark cuối và xác minh target đã áp dụng.
3. Fence writer hiện tại.
4. Chuyển primary authority và xác minh epoch/term.
5. Chuyển traffic theo các bước phù hợp.
6. Chạy synthetic transaction và kiểm tra write/read consistency.
7. Theo dõi SLI/SLO, replication, queue và capacity.

### Ổn định sau chuyển
1. Đối soát business state, event và consumer state.
2. Xác minh site còn lại đã trở thành secondary đúng.
3. Xác nhận backup, monitoring và scheduler theo topology mới.
4. Theo dõi qua cửa sổ ổn định.
5. Chỉ đóng change khi không có mismatch hoặc alert chưa giải quyết.

## 23. Kịch bản abort ở giữa failback

Phải kiểm thử không chỉ đường thành công mà cả trường hợp điều kiện xấu xuất hiện giữa chừng.

| Thời điểm phát hiện | Hành vi an toàn |
|---|---|
| Site cũ chưa đạt health | Giữ site đang phục vụ; không bắt đầu replication promotion |
| Replication lag tăng | Hoãn role switch, tiếp tục catch-up hoặc giữ hiện trạng |
| Data reconciliation mismatch | Dừng, xác định authoritative source và xử lý sai lệch |
| Writer cũ chưa bị fence | Không cấp quyền ghi cho writer mới |
| Traffic vẫn tới endpoint cũ | Không chuyển thêm traffic; sửa routing/connection drain |
| Synthetic write thất bại | Dừng rollout và giữ trạng thái phục vụ an toàn |
| p99/error rate vượt ngưỡng | Ngừng tăng traffic, chuyển về trạng thái đã xác minh |
| Queue backlog tăng nhanh | Giảm tốc độ chuyển hoặc consumer ramp-up |
| Telemetry mất | Dừng bước có blast radius lớn cho tới khi có bằng chứng |
| Operator mất quyền điều khiển | Giữ lease/lock an toàn; không cho worker khác tiếp quản mù quáng |

“Rollback” trong failback không phải lúc nào cũng là chuyển ngay về site cũ hoặc site trước đó. Nếu role switch đã xảy ra và có write mới, chuyển ngược lần nữa cũng là một failover mới với rủi ro riêng. Đường abort phải nêu rõ trạng thái authoritative hiện tại, writer nào được phép hoạt động và dữ liệu cần đồng bộ trước khi đổi hướng.

## 24. Ma trận fault injection trong quá trình failback

| Fault | Điểm thử | Kết quả mong đợi |
|---|---|---|
| Site cũ khởi động nhưng storage lỗi | Preflight | Không đạt readiness, không nhận traffic |
| Replication link gián đoạn | Catch-up | Không đánh dấu caught-up; giữ primary hiện tại |
| Replication lag tăng đột ngột | Trước role switch | Gate fail, không chuyển primary |
| Writer cũ còn quyền ghi | Fencing | Writer cũ bị từ chối trước khi writer mới nhận ghi |
| DNS/client cache giữ endpoint cũ | Traffic shift | Phát hiện request tới endpoint cũ và drain |
| Connection pool còn connection cũ | Post-switch | Connection cũ bị loại theo quy trình, không ghi nhầm |
| Crash relay/replication worker | Catch-up | Worker phục hồi từ checkpoint, không bỏ transaction |
| Consumer lag tăng | Post-switch | Backlog được giới hạn và drain có kiểm soát |
| Scheduler chạy ở hai site | Role transfer | Chỉ một owner thực hiện job hoặc side effect idempotent |
| Config drift | Preflight | Không đạt gate cho tới khi cấu hình tương thích |
| Capacity thấp | Traffic ramp | Dừng tăng traffic trước khi SLO vi phạm kéo dài |
| Mất telemetry | Bất kỳ gate nào | Không tiếp tục bước không thể xác minh |
| Operator abort | Giữa chuyển đổi | Giữ một writer authoritative và trạng thái có thể phục hồi |

Mỗi fault cần có selector, thời lượng, blast radius, người sở hữu, kill switch và điều kiện cleanup. Không tiêm fault đồng thời vào nhiều thành phần nếu mục tiêu của test là xác định nguyên nhân của một gate failback cụ thể.

## 25. Ví dụ: chuyển primary database từ site B về site A

Giả sử site A là primary ban đầu. Sau sự cố, B được promote và hiện đang nhận mọi write. A đã được phục hồi nhưng dữ liệu của A cũ hơn B.

Một quy trình minh họa:

1. Giữ B là primary và tiếp tục phục vụ.
2. Fence A để không thể nhận write.
3. Rebuild hoặc resync A từ B theo cơ chế database hỗ trợ.
4. Theo dõi replication position và chờ A áp dụng tới watermark.
5. Đối soát các bảng nghiệp vụ, sequence và transaction đã xác nhận.
6. Kiểm tra backup/restore, monitoring và capacity của A.
7. Chuẩn bị write drain hoặc cơ chế role switch không mất ghi.
8. Ngừng nhận write mới tại B theo cửa sổ đã định.
9. Chờ transaction đang chạy hoàn tất và ghi watermark cuối.
10. Xác minh A đã áp dụng watermark cuối.
11. Fence B và chuyển authority primary sang A.
12. Xác minh B không thể nhận write và A là writer duy nhất.
13. Cập nhật replication direction để B theo A.
14. Mở write trên A và chạy synthetic transaction.
15. Kiểm tra routing, connection pool và client traffic.
16. Theo dõi SLI/SLO, replication lag và queue qua cửa sổ ổn định.

Nếu bước 10 không đạt, không chuyển primary. Nếu sau bước 12 A không đạt synthetic write, cần dùng runbook xử lý trạng thái sau role switch; không tự động bật lại B làm writer nếu chưa xác minh quyền và dữ liệu.

Các bước thực tế phải phù hợp với database engine, replication mode và công cụ quản lý cluster. Ví dụ này mô tả logic kiểm soát, không phải lệnh thao tác trực tiếp cho một nền tảng cụ thể.

## 26. Bằng chứng và timeline cần lưu

Báo cáo failback phải cho phép tái dựng quyết định và trạng thái từng site.

Thông tin cần lưu:
- Run/change ID, owner và người phê duyệt theo quy trình.
- Topology, version và role trước/sau từng bước.
- Root cause và bằng chứng khắc phục.
- Health/readiness và synthetic transaction.
- Replication source/target, position, lag và watermark.
- Writer fencing, epoch/term/lease và quyền ghi.
- Transaction đang chạy, transaction unknown và reconciliation.
- Traffic percentage, endpoint và routing convergence.
- Connection pool, DNS và client cache behavior.
- Queue lag, consumer offset và scheduler ownership.
- SLI/SLO, RTO/RPO, error rate và latency.
- Fault requested/confirmed/removed.
- Abort decision, lý do và trạng thái sau abort.
- Data mismatch trước/sau và kết quả đối soát.
- Thời điểm đạt NORMAL_STABLE và cửa sổ quan sát.

Phân biệt các trạng thái:
- **Recovered:** site đã khởi động và qua kiểm tra nền tảng.
- **Synchronized:** dữ liệu đã bắt kịp watermark được yêu cầu.
- **Fenced:** writer cũ không còn khả năng ghi.
- **Promoted:** authority đã chuyển vai trò.
- **Routed:** traffic đã được điều hướng tới target.
- **Verified:** synthetic và nghiệp vụ đạt.
- **Stable:** SLI/SLO và dữ liệu duy trì ổn định trong cửa sổ quy định.

Không dùng một log “failback successful” để thay thế bằng chứng ở từng lớp.

## 27. Tiêu chí PASS, FAIL và INCONCLUSIVE

**PASS** khi:
- Nguyên nhân ban đầu đã được xử lý hoặc có quyết định giữ site hiện tại.
- Chỉ có một writer hợp lệ trong mô hình single-primary.
- Replication và data reconciliation đạt consistency contract.
- Traffic được chuyển theo đúng gate và không còn request ghi vào endpoint cũ ngoài chính sách.
- Không có giao dịch mất/trùng hoặc sai trạng thái ngoài RPO/semantics được cam kết.
- SLI/SLO phục hồi và duy trì qua cửa sổ ổn định.
- Queue, scheduler, cache và connection pool ở trạng thái phù hợp.
- Bằng chứng đầy đủ cho từng bước.

**FAIL** khi:
- Split-brain hoặc ghi vào writer đã bị fence.
- Data mismatch không giải thích được.
- Transaction đã xác nhận bị mất vượt RPO.
- SLI/SLO vi phạm do failback.
- Traffic chuyển tới site chưa sẵn sàng.
- Queue hoặc scheduler tạo side effect trùng.
- Abort path không giữ được một trạng thái authoritative.

**INCONCLUSIVE** khi:
- Telemetry thiếu hoặc timestamp không thể đối chiếu.
- Không xác định được watermark hoặc commit boundary.
- Load generator không tạo được workload đại diện.
- Không xác minh được traffic đã rời endpoint cũ.
- Có hoạt động ngoài kịch bản làm thay đổi topology hoặc dữ liệu.

**ABORTED** khi safety guard yêu cầu dừng. Ghi rõ bước dừng, writer authoritative hiện tại, traffic đang ở đâu, replication state và công việc cleanup còn lại.

## 28. Checklist trước khi tuyên bố đã trở về bình thường

- [ ] Trạng thái bình thường đích đã được định nghĩa và phê duyệt.
- [ ] Đã đánh giá failback so với giữ site dự phòng làm primary.
- [ ] Nguyên nhân sự cố ban đầu đã được xử lý hoặc có quyết định rõ.
- [ ] Site phục hồi đạt kiểm tra hạ tầng, ứng dụng và dependency.
- [ ] Cấu hình, secret, certificate và schema tương thích.
- [ ] Replication direction và authoritative source đã được xác nhận.
- [ ] Replication đã bắt kịp watermark yêu cầu.
- [ ] Data reconciliation không còn sai lệch chưa xử lý.
- [ ] Writer cũ đã được fence và chỉ có authority hợp lệ.
- [ ] Giao dịch in-flight và kết quả UNKNOWN đã được xử lý.
- [ ] Traffic drain và chuyển vai trò có gate, deadline và abort path.
- [ ] DNS, load balancer, service discovery và connection pool đã hội tụ.
- [ ] Cache, queue, consumer và scheduler ở trạng thái đúng.
- [ ] Capacity đủ cho traffic, replication và backlog drain.
- [ ] Synthetic transaction và write/read consistency đạt.
- [ ] SLI/SLO và RTO/RPO được đo từ góc nhìn người dùng.
- [ ] Không có request mới ghi vào endpoint cũ ngoài chính sách.
- [ ] Timeline, metric, log và bằng chứng role switch đã lưu.
- [ ] Hệ thống duy trì NORMAL_STABLE qua cửa sổ quan sát.

Failback an toàn là một quy trình chuyển trạng thái có điều kiện. Site cũ cần được phục hồi, đồng bộ và xác minh trước khi nhận vai trò; writer đang hoạt động phải được fence đúng lúc; traffic, connection, cache, queue và scheduler phải chuyển theo kế hoạch; dữ liệu và SLI/SLO phải được đối chiếu sau từng gate. Khi một điều kiện không đạt, giữ trạng thái phục vụ hiện tại hoặc dừng ở trạng thái an toàn là kết quả hợp lệ. Chỉ tuyên bố trở về bình thường khi authority, dữ liệu, routing và hành trình người dùng cùng ổn định, không chỉ vì thao tác chuyển đổi đã hoàn tất.
