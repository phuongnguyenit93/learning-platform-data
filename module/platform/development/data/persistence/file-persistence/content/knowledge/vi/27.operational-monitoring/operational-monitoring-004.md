# Theo dõi số bản ghi chưa được đồng bộ theo chính sách

## 1. Vì sao cần theo dõi backlog đồng bộ?

File store có thể ghi dữ liệu bền vững trên máy cục bộ nhưng vẫn cần đồng bộ tới một hoặc nhiều đích: replica ở máy khác, kho backup, vùng lưu trữ dự phòng hoặc consumer xử lý tiếp. Khi một bản ghi đã commit local nhưng chưa được đích bắt buộc xác nhận, hệ thống có một khoản công việc đồng bộ đang chờ.

Nếu chỉ theo dõi trạng thái tiến trình đồng bộ đang chạy hay không, đội vận hành có thể bỏ lỡ tình huống worker vẫn sống nhưng backlog tăng liên tục. Nếu chỉ đếm tổng số record chưa đồng bộ, một backlog nhỏ nhưng đã chờ nhiều giờ có thể bị che khuất bởi hàng nghìn record mới chỉ chờ vài giây.

Theo dõi đúng cần trả lời:

- Có bao nhiêu bản ghi hiện phải đồng bộ theo policy?
- Bao nhiêu bản ghi đang chờ, đang gửi, retry, bị chặn hoặc đã quá hạn?
- Đích đồng bộ nào đang chậm?
- Bản ghi cũ nhất đã chờ bao lâu?
- Sequence nào đã được xác nhận liên tục và sequence nào còn thiếu?
- Tốc độ tạo backlog có cao hơn tốc độ xử lý không?
- Policy nào đang áp dụng và có ngoại lệ nào được phép?

Mục tiêu là phát hiện sớm việc vi phạm chính sách đồng bộ, xác định đúng phạm vi ảnh hưởng và có thể dự báo thời gian xử lý backlog.

## 2. Định nghĩa chính xác “chưa được đồng bộ”

Không phải mọi bản ghi chưa có bản sao ở mọi nơi đều là lỗi. Policy có thể yêu cầu đồng bộ tới một replica cụ thể, một quorum, một backup tier hoặc không cần đồng bộ ra ngoài.

Một record chỉ được xem là đã đồng bộ khi tất cả điều kiện bắt buộc trong policy của nó đã được đáp ứng và có acknowledgement hợp lệ từ đích tương ứng.

Cần phân biệt các mốc:

| Mốc | Ý nghĩa |
| --- | --- |
| LOCAL_COMMITTED | Dữ liệu đã được commit vào file store local theo durability protocol |
| LOCAL_FORCED | Nội dung file đã được force theo semantics của filesystem/provider |
| SENT | Worker đã gửi dữ liệu tới đích |
| REMOTE_RECEIVED | Đích đã nhận byte hoặc request |
| REMOTE_DURABLE | Đích xác nhận dữ liệu đã lưu bền vững theo hợp đồng |
| POLICY_SATISFIED | Đủ acknowledgement theo policy |
| BACKUP_VERIFIED | Bản backup đã được xác minh theo quy trình riêng |

Một lần gọi send thành công hoặc TCP write hoàn tất không có nghĩa dữ liệu đã bền vững ở đích. Tương tự, force local không chứng minh replica đã nhận record.

## 3. Phân biệt sync policy và sync status

Policy mô tả điều cần đạt; status mô tả trạng thái hiện tại của từng record đối với policy đó.

Ví dụ policy:

| Thuộc tính | Ví dụ |
| --- | --- |
| Policy ID | critical-records |
| Policy version | 4 |
| Required targets | replica-east, backup-tier-1 |
| Acknowledgement rule | Cả hai đích bắt buộc |
| Maximum lag | 60 giây |
| Retry policy | Exponential backoff, tối đa 10 lần trước khi chuyển sang cảnh báo |
| Retention | Giữ source đến khi backup được xác minh |

Một policy khác có thể chỉ yêu cầu một replica trong hai replica hoặc cho phép sync trễ 15 phút đối với dữ liệu ít quan trọng.

Không hardcode điều kiện “record đã sync” trong dashboard. Dashboard và worker phải dùng cùng policy version hoặc cùng một dịch vụ đánh giá policy để tránh hiển thị sai.

## 4. Xác định phạm vi áp dụng của policy

Policy có thể được gán theo:

- Store hoặc data class.
- Tenant.
- Loại record.
- Mức độ quan trọng.
- Generation hoặc segment.
- Đích đồng bộ.
- Môi trường triển khai.

Một record có thể cần đồng bộ tới nhiều đích với yêu cầu khác nhau. Vì vậy, trạng thái tổng hợp của record phải được tính từ từng target requirement.

Ví dụ:

| Record | Replica A | Replica B | Backup | Kết quả policy |
| --- | --- | --- | --- | --- |
| R-101 | Durable | Durable | Verified | SYNCED |
| R-102 | Durable | Pending | Pending | PENDING |
| R-103 | Durable | Failed | Verified | PENDING |
| R-104 | Durable | Not required | Not required | SYNCED |
| R-105 | Blocked | Pending | Pending | BLOCKED |

Không tính một record là synced chỉ vì một target đã xác nhận nếu policy yêu cầu nhiều target.

## 5. Mô hình trạng thái đồng bộ

Một mô hình trạng thái hữu ích:

| Trạng thái | Ý nghĩa |
| --- | --- |
| NOT_REQUIRED | Policy không yêu cầu đồng bộ tới target này |
| PENDING | Đang chờ worker xử lý |
| IN_FLIGHT | Đã được worker nhận để gửi |
| ACKNOWLEDGED | Target đã xác nhận theo hợp đồng |
| RETRY_WAIT | Lỗi tạm thời, đang chờ retry |
| BLOCKED | Lỗi cấu hình, quyền, dữ liệu hoặc policy cần can thiệp |
| SUPERSEDED | Bản ghi đã được thay thế bởi phiên bản mới theo policy |
| EXEMPT | Có ngoại lệ được phê duyệt và còn hiệu lực |

Trạng thái tổng hợp ở cấp record có thể là SYNCED, PENDING, OVERDUE, BLOCKED hoặc EXEMPT. Không nên gộp RETRY_WAIT và BLOCKED thành một nhóm vì hành động vận hành khác nhau.

EXEMPT phải có lý do, người phê duyệt, thời hạn và audit event. Không dùng trạng thái này để che backlog đang gặp lỗi.

## 6. Đếm backlog đúng cách

Một bộ đếm đơn giản:

- pending_records: số record phải sync nhưng chưa thỏa policy.
- in_flight_records: số record đang được xử lý.
- retry_wait_records: số record đang chờ retry.
- blocked_records: số record cần can thiệp.
- overdue_records: số record đã vượt deadline.
- synced_records: số record đã thỏa policy trong cửa sổ đo.

Cần quy định rõ in-flight có được tính vào pending total hay không. Một cách trình bày dễ hiểu là:

- backlog_total = PENDING + IN_FLIGHT + RETRY_WAIT + BLOCKED, nếu các trạng thái này đều còn nghĩa vụ sync.
- backlog_ready = PENDING + RETRY_WAIT đã tới thời điểm retry.
- backlog_blocked = BLOCKED.
- backlog_overdue = mọi record chưa thỏa policy và đã quá deadline.

Không cộng các nhóm chồng lấn như overdue vào backlog_total lần thứ hai. Định nghĩa metric phải được ghi trong dashboard và alert rule.

## 7. Không chỉ theo dõi count

Count cho biết số lượng nhưng không cho biết độ nghiêm trọng. Một record critical chờ 20 phút có thể quan trọng hơn 50.000 record low-priority mới phát sinh.

Các chiều đo nên có:

- Backlog count.
- Backlog bytes.
- Tuổi record cũ nhất.
- Tuổi backlog theo percentile.
- Số record quá deadline.
- Sequence lag.
- Thời gian từ local commit tới remote durable acknowledgement.
- Tốc độ phát sinh và tốc độ xử lý.
- Số retry và blocked theo reason code.

Không lấy trung bình tuổi record làm chỉ số duy nhất. Một số lượng nhỏ record rất cũ có thể biến mất trong average. Dùng oldest age và percentile như p50/p95/p99.

## 8. Dùng sequence và watermark để xác định tiến độ

Với append-only log, mỗi record có sequence tăng đơn điệu. Mỗi target có thể báo sequence đã xác nhận.

Tuy nhiên, sequence lớn nhất đã ack không đồng nghĩa mọi sequence nhỏ hơn đều đã đồng bộ. Ví dụ target đã nhận 100, 101 và 103 nhưng thiếu 102. Watermark an toàn thường là sequence liên tục lớn nhất đã xác nhận, tức 101.

Cần phân biệt:

- max_acknowledged_sequence: sequence lớn nhất đã thấy acknowledgement.
- contiguous_ack_watermark: sequence liên tục lớn nhất mà mọi record trước nó đã được xác nhận hoặc được policy miễn hợp lệ.
- source_committed_sequence: sequence commit local mới nhất.
- sequence_gap_count: số khoảng trống chưa được giải quyết.

Sequence lag có thể tính gần đúng bằng source_committed_sequence trừ contiguous_ack_watermark, nhưng cần lưu ý record exempt, partition riêng và sequence reset theo generation.

Với nhiều partition, mỗi partition có watermark riêng. Không lấy max sequence giữa các partition rồi coi là tiến độ chung.

## 9. Watermark phải gắn với generation và target

Một watermark chỉ có ý nghĩa khi biết nó thuộc về store, generation, partition và target nào.

Ví dụ metadata:

~~~json
{
  "storeId": "orders-main",
  "generationId": "gen-000042",
  "targetId": "replica-east",
  "partitionId": 3,
  "contiguousAckSequence": 918200,
  "maxAcknowledgedSequence": 918273,
  "updatedAt": "2026-12-09T04:30:00Z"
}
~~~

Khi generation mới được publish hoặc sequence được reset, không được so sánh watermark cũ trực tiếp với sequence mới. Cần mapping/checkpoint chuyển tiếp rõ ràng.

Watermark phải được lưu bền vững hoặc có thể tái tạo từ acknowledgement journal. Nếu chỉ giữ trong heap, process restart có thể làm mất tiến độ hoặc tạo số liệu sai.

## 10. Theo dõi tuổi bản ghi và deadline

Mỗi record đủ điều kiện sync cần có mốc thời gian đáng tin cậy:

- committedAt: thời điểm record commit local.
- eligibleAt: thời điểm policy bắt đầu yêu cầu sync.
- deadlineAt: thời hạn phải thỏa policy.
- lastAttemptAt: lần gửi gần nhất.
- acknowledgedAt: thời điểm target xác nhận.
- nextRetryAt: thời điểm retry tiếp theo.

Nếu policy cho phép trì hoãn 5 phút sau commit, tuổi vi phạm phải tính từ eligibleAt hoặc deadlineAt theo đúng contract, không mặc định từ createdAt.

Ví dụ:

- committedAt = 10:00:00.
- eligibleAt = 10:05:00.
- deadlineAt = 10:06:00.
- remote durable ack = 10:07:30.

Độ trễ từ commit là 7 phút 30 giây; độ trễ sau deadline là 1 phút 30 giây. Hai chỉ số trả lời hai câu hỏi khác nhau.

Dùng Instant/UTC và đồng hồ đồng bộ. Với đo thời lượng trong process, dùng monotonic clock để tránh thay đổi giờ hệ thống làm duration âm hoặc nhảy vọt.

## 11. Lưu sync state theo từng target

Một record có thể có nhiều đích và mỗi đích tiến triển khác nhau. Không nên chỉ lưu một boolean synced ở record header nếu policy phức tạp.

Một bảng/ledger sync state có thể có:

| Field | Ý nghĩa |
| --- | --- |
| recordId | Định danh record |
| generationId | Generation chứa record |
| targetId | Đích đồng bộ |
| policyId/policyVersion | Policy đang áp dụng |
| state | PENDING, IN_FLIGHT, ACKNOWLEDGED... |
| attemptCount | Số lần gửi |
| lastAttemptAt | Lần thử gần nhất |
| nextRetryAt | Lần retry tiếp theo |
| acknowledgedSequence | Sequence target đã xác nhận |
| acknowledgedAt | Thời điểm xác nhận |
| lastErrorCode | Mã lỗi gần nhất |

Với volume lớn, có thể lưu trạng thái theo batch/segment và dùng watermark thay vì một row cho mỗi record. Tuy nhiên, vẫn cần cách truy ra record hoặc range gây ra gap.

## 12. Không cập nhật synced trước khi có acknowledgement hợp lệ

Thứ tự xử lý an toàn:

1. Chọn record đủ điều kiện.
2. Ghi nhận attempt/in-flight bền vững.
3. Gửi dữ liệu với idempotency key.
4. Target xác nhận durable theo contract.
5. Ghi acknowledgement vào journal/ledger local.
6. Cập nhật watermark liên tục khi không còn gap.
7. Chỉ sau đó mới đánh dấu policy satisfied.

Nếu đánh dấu synced ngay sau khi gửi, crash hoặc network timeout có thể làm record chưa được lưu ở target nhưng dashboard vẫn báo hoàn tất.

Nếu target đã durable nhưng acknowledgement bị mất, retry có thể gửi lại. Target cần hỗ trợ idempotency hoặc deduplication theo record ID, generation và sequence.

## 13. Nguồn dữ liệu cho monitoring

Monitoring cần lấy trạng thái từ nguồn có thẩm quyền:

- Commit log hoặc manifest cho source sequence.
- Sync journal/outbox cho record đủ điều kiện.
- Acknowledgement ledger cho trạng thái target.
- Policy registry cho deadline và target bắt buộc.
- Lease/worker registry cho in-flight và retry.
- Reconciliation scan để phát hiện ledger lệch với file thực tế.

Không dùng log text làm nguồn sự thật duy nhất. Log có thể mất, bị rotate hoặc không phản ánh trạng thái commit.

Nếu sync journal là append-only, mỗi event nên có record ID, generation, target, policy version, event type và sequence. Event replay phải có thể dựng lại trạng thái hiện hành.

## 14. Dùng outbox hoặc sync journal để tránh mất nghĩa vụ

Một lỗi phổ biến là commit record vào file store rồi mới thêm một task vào queue trong bộ nhớ. Nếu process crash giữa hai bước, dữ liệu đã commit nhưng nghĩa vụ sync bị mất.

Có thể ghi record và sync intent trong cùng commit protocol:

~~~text
Append record
     |
     v
Append sync-intent event
     |
     v
Force log / commit batch
     |
     v
Publish committed sequence
     |
     v
Worker đọc sync journal
     |
     v
Send -> durable ack -> append ack event
~~~

Nếu record và intent nằm ở hai file, cần protocol đảm bảo recovery có thể phát hiện và tái tạo intent bị thiếu. Không giả định hai file được ghi nguyên tử cùng lúc.

Outbox có thể chứa nhiều event cho cùng một record nếu record cần sync tới nhiều target. Mỗi event cần idempotency key ổn định.

## 15. Đo tốc độ tạo và xử lý backlog

Backlog giảm chỉ khi tốc độ hoàn tất lớn hơn tốc độ tạo nghĩa vụ sync.

Theo dõi trong cùng cửa sổ thời gian:

- eligible_records_rate: record mới trở thành eligible mỗi giây.
- acked_records_rate: record được xác nhận mỗi giây.
- backlog_growth_rate: eligible rate trừ ack rate, có điều chỉnh retry/exception.
- bytes_ingress_rate và bytes_sync_rate.
- estimated_drain_seconds: backlog còn lại chia cho throughput xử lý ròng.

Nếu eligible rate liên tục lớn hơn ack rate, backlog sẽ tăng dù worker không báo lỗi. Nếu drain time lớn hơn deadline còn lại, cần tăng capacity hoặc giảm nguồn phát sinh.

Ước lượng drain time chỉ có ý nghĩa khi throughput đủ ổn định. Khi có blocked record hoặc nhiều target với tốc độ khác nhau, phải tính riêng từng nhóm.

## 16. Phân nhóm theo target, partition và mức ưu tiên

Một tổng số toàn store không giúp tìm bottleneck. Nên phân nhóm bằng các dimension có giới hạn:

| Dimension | Câu hỏi vận hành |
| --- | --- |
| targetId | Replica/backup/consumer nào chậm? |
| partitionId | Partition nào bị nghẽn hoặc có gap? |
| policyId | Policy nào bị vi phạm? |
| priority | Record critical có đang bị trì hoãn? |
| dataClass | Loại dữ liệu nào tăng backlog? |
| region | Vùng nào có độ trễ cao? |

Tránh dùng record ID, user ID hoặc path làm metric label vì cardinality sẽ tăng theo dữ liệu và làm monitoring backend quá tải. Những định danh cụ thể nên nằm trong log có kiểm soát hoặc trace exemplar.

## 17. Retry, backoff và poison record

Retry cần phân biệt lỗi tạm thời và lỗi không thể tự hồi phục:

| Lỗi | Hành vi |
| --- | --- |
| Timeout/network reset | Retry với exponential backoff và jitter |
| Target rate limit | Tôn trọng retry-after và giới hạn concurrency |
| Target unavailable | Retry, cảnh báo theo lag/deadline |
| Authentication expired | Refresh credential theo policy |
| Access denied | BLOCKED và cảnh báo cần can thiệp |
| Format không hỗ trợ | BLOCKED hoặc quarantine |
| Checksum mismatch | Không gửi lại vô hạn; điều tra integrity |
| Payload vượt giới hạn | Quarantine hoặc xử lý theo policy |

Một record lỗi lặp lại có thể chặn watermark liên tục dù các record sau đã được ack. Cần hiển thị oldest blocked record, reason code và sequence gap.

Không bỏ qua poison record chỉ để tăng watermark. Nếu policy cho phép skip, phải có exemption/tombstone được audit và watermark phải thể hiện rõ sequence đó đã được miễn theo policy.

## 18. Thay đổi policy phải có version và hiệu lực rõ

Policy có thể thay đổi khi thêm target, thay deadline hoặc thay quorum. Một thay đổi policy có thể khiến backlog tăng đột ngột dù dữ liệu không thay đổi.

Mỗi policy nên có:

- policyId và policyVersion.
- effectiveFrom/effectiveUntil.
- selector xác định record áp dụng.
- target requirements.
- deadline và retry rule.
- exemption rule.
- migration rule cho record đã commit trước thời điểm policy đổi.

Khi policy mới có hiệu lực, cần xác định có áp dụng hồi tố cho record cũ không. Nếu có, monitoring phải phân biệt backlog mới phát sinh do policy change với backlog do worker chậm.

Không ghi đè policy cũ mà mất lịch sử. Lưu version để giải thích vì sao một record tại thời điểm trước đây được coi là compliant.

## 19. Ví dụ Java mô hình hóa policy và sync state

Ví dụ Java 17 dùng record để thể hiện policy và trạng thái từng target:

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

enum SyncState {
    NOT_REQUIRED,
    PENDING,
    IN_FLIGHT,
    ACKNOWLEDGED,
    RETRY_WAIT,
    BLOCKED,
    SUPERSEDED,
    EXEMPT
}

record SyncPolicy(
        String policyId,
        int version,
        Set<String> requiredTargets,
        long maxLagSeconds) {
    SyncPolicy {
        Objects.requireNonNull(policyId, "policyId");
        requiredTargets = Set.copyOf(requiredTargets);
        if (policyId.isBlank() || version <= 0 || maxLagSeconds < 0) {
            throw new IllegalArgumentException("Policy không hợp lệ");
        }
    }
}

record TargetSyncStatus(
        String targetId,
        SyncState state,
        int attempts,
        String generationId,
        int policyVersion,
        long recordSequence,
        long acknowledgedSequence,
        Instant acknowledgedAt,
        String lastErrorCode) {
    TargetSyncStatus {
        Objects.requireNonNull(targetId, "targetId");
        Objects.requireNonNull(state, "state");
        Objects.requireNonNull(generationId, "generationId");
        if (targetId.isBlank() || generationId.isBlank()
                || attempts < 0 || recordSequence < 0
                || acknowledgedSequence < 0) {
            throw new IllegalArgumentException("Sync status không hợp lệ");
        }
        if (state == SyncState.ACKNOWLEDGED && acknowledgedAt == null) {
            throw new IllegalArgumentException("ACK cần acknowledgedAt");
        }
    }
}

final class SyncPolicyEvaluator {
    static boolean isSatisfied(
            SyncPolicy policy,
            String expectedGeneration,
            long recordSequence,
            Set<TargetSyncStatus> statuses) {

        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(expectedGeneration, "expectedGeneration");
        Objects.requireNonNull(statuses, "statuses");
        if (expectedGeneration.isBlank() || recordSequence < 0) {
            throw new IllegalArgumentException("Record identity không hợp lệ");
        }

        for (String requiredTarget : policy.requiredTargets()) {
            boolean acknowledged = statuses.stream().anyMatch(status ->
                    status.targetId().equals(requiredTarget)
                            && status.state() == SyncState.ACKNOWLEDGED
                            && status.generationId().equals(expectedGeneration)
                            && status.policyVersion() == policy.version()
                            && status.recordSequence() == recordSequence
                            && status.acknowledgedSequence() >= recordSequence
                            && status.acknowledgedAt() != null);
            if (!acknowledged) {
                return false;
            }
        }
        return true;
    }

    static boolean isOverdue(
            SyncPolicy policy,
            Instant eligibleAt,
            boolean policySatisfied,
            Instant now) {

        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(eligibleAt, "eligibleAt");
        Objects.requireNonNull(now, "now");
        if (policySatisfied) {
            return false;
        }
        return now.isAfter(eligibleAt.plusSeconds(policy.maxLagSeconds()));
    }
}
~~~

Ví dụ này đối chiếu ACK với đúng record sequence, generation và policy version; isOverdue dùng maxLagSeconds tính từ eligibleAt. Production vẫn phải xác minh ACK là durable acknowledgement theo hợp đồng đích và kiểm tra null/duplicate status theo schema thực tế. Ngoại lệ EXEMPT cần có bằng chứng phê duyệt riêng; không được tự suy ra từ việc thiếu target trong status set.

Với store lớn, không gọi stream trên toàn bộ status cho từng record trong vòng lặp nóng. Dùng index theo record/target hoặc aggregate state được cập nhật theo journal.

## 20. Tính deadline breach nhất quán

Một record được xem là overdue khi:

- Nó vẫn thuộc tập phải sync.
- Policy version áp dụng có deadline.
- Chưa thỏa acknowledgement rule.
- Thời điểm hiện tại đã qua deadlineAt.

Không đánh dấu overdue nếu record đã được exempt hợp lệ hoặc superseded theo policy. Không bỏ qua BLOCKED: record blocked vẫn có thể vi phạm deadline và cần được báo cáo riêng.

Nên có các metric:

- sync_overdue_records: số record chưa thỏa policy và đã quá deadline.
- sync_deadline_breaches_total: số lần chuyển từ compliant sang vi phạm.
- sync_oldest_pending_age_seconds: tuổi record pending lâu nhất.
- sync_oldest_blocked_age_seconds: tuổi record blocked lâu nhất.

Để tránh đếm breach lặp lại mỗi lần poll, dùng counter cho sự kiện chuyển trạng thái và gauge cho số record hiện đang vi phạm.

## 21. Reconciliation giữa file store và sync ledger

Monitoring không nên chỉ tin sync ledger. Ledger có thể bị thiếu event do crash, bug hoặc lỗi ghi.

Một reconciliation job định kỳ có thể:

1. Đọc manifest/commit log theo snapshot nhất quán.
2. Xác định record/range phải sync theo policy version.
3. Đọc sync journal và acknowledgement ledger.
4. Tìm record đã commit nhưng thiếu sync intent.
5. Tìm ACK có nhưng watermark chưa tiến lên.
6. Tìm record được đánh dấu synced nhưng target evidence không còn.
7. Tạo repair event hoặc cảnh báo theo policy.

Reconciliation không tự ý sửa dữ liệu live nếu chưa có repair protocol. Báo cáo cần ghi generation, sequence range và số lượng chênh lệch.

Với file store lớn, scan theo segment và checkpoint, giới hạn I/O, không giữ lock độc quyền toàn kho trong thời gian dài.

## 22. Thiết kế metrics có ý nghĩa

Một bộ metric tham khảo:

| Metric | Loại | Ý nghĩa |
| --- | --- | --- |
| sync_records_pending | Gauge | Số record đang chờ sync |
| sync_records_in_flight | Gauge | Số record đang gửi |
| sync_records_retry_wait | Gauge | Số record chờ retry |
| sync_records_blocked | Gauge | Số record cần can thiệp |
| sync_records_overdue | Gauge | Số record quá deadline |
| sync_backlog_bytes | Gauge | Dung lượng backlog |
| sync_oldest_pending_age_seconds | Gauge | Tuổi pending lớn nhất |
| sync_oldest_blocked_age_seconds | Gauge | Tuổi blocked lớn nhất |
| sync_eligible_total | Counter | Tổng record trở thành eligible |
| sync_acknowledged_total | Counter | Tổng record được ack hợp lệ |
| sync_attempts_total | Counter | Tổng số lần thử |
| sync_failures_total | Counter | Số lần lỗi theo reason class |
| sync_ack_latency_seconds | Histogram | Thời gian từ eligible tới durable ACK |
| sync_sequence_lag | Gauge | Source sequence trừ contiguous watermark |
| sync_reconciliation_mismatches | Gauge | Chênh lệch giữa store và ledger |

Tên metric là ví dụ. Cần chọn một convention thống nhất và định nghĩa đơn vị, reset behavior, labels và aggregation.

## 23. Tránh cardinality cao và lộ thông tin

Metric labels nên là các giá trị có tập hữu hạn:

- store.
- target.
- partition nếu số partition có giới hạn.
- policy class.
- priority.
- environment.

Không dùng record ID, tenant ID tự do, path, exception message hoặc payload làm label. Một vài hệ thống có tenant cố định có thể phân nhóm tenant ở dashboard riêng, nhưng cần giới hạn cardinality và kiểm soát quyền xem.

Chi tiết record bị lỗi nên được ghi vào structured log hoặc incident report với quyền truy cập phù hợp. Redact dữ liệu nhạy cảm và không log nội dung file.

## 24. Alert theo SLO và xu hướng, không chỉ theo một ngưỡng count

Một alert hữu ích kết hợp nhiều tín hiệu:

- Có record critical vượt deadline.
- Oldest pending age vượt ngưỡng.
- Overdue count tăng trong nhiều cửa sổ.
- Backlog growth rate dương kéo dài.
- Sequence watermark đứng yên.
- Retry hoặc blocked tăng đột biến.
- Reconciliation phát hiện intent bị thiếu.
- Estimated drain time vượt thời gian còn lại trước deadline.

Ví dụ phân cấp:

| Mức | Điều kiện minh họa | Hành động |
| --- | --- | --- |
| Info | Backlog tăng nhẹ nhưng oldest age thấp | Theo dõi throughput |
| Warning | Oldest age gần deadline hoặc drain time tăng | Kiểm tra target và worker |
| Critical | Record critical đã quá deadline hoặc watermark dừng lâu | Incident, xử lý ngay |
| Data integrity | Ledger không khớp commit log hoặc ACK sai generation | Dừng cleanup/retention liên quan và điều tra |

Ngưỡng cụ thể phải lấy từ policy và SLO thực tế. Không sao chép một con số chung cho mọi workload.

## 25. Dashboard cho người vận hành

Dashboard nên giúp trả lời nhanh:

1. Tổng backlog hiện tại là bao nhiêu?
2. Có bao nhiêu record overdue hoặc blocked?
3. Target nào chậm nhất?
4. Oldest pending record thuộc partition/policy nào?
5. Watermark có tiến triển không?
6. Throughput ack có vượt tốc độ eligible không?
7. Dự kiến mất bao lâu để drain backlog?
8. Có thay đổi policy gần đây không?

Một bố cục hợp lý:

- Hàng đầu: pending, overdue, blocked, backlog bytes.
- Biểu đồ thời gian: eligible rate, ack rate, backlog growth.
- Bảng target: watermark, sequence lag, ack latency, last successful ack.
- Bảng policy: deadline breaches theo policy class.
- Danh sách incident: oldest blocked/pending và reason code.

Dashboard tổng quan không nên hiển thị mọi record ID. Link drill-down có kiểm soát có thể mở log hoặc báo cáo chi tiết.

## 26. Chẩn đoán backlog tăng

Một số mẫu dấu hiệu:

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Pending tăng, ack rate bằng 0 | Worker dừng hoặc target unreachable | Worker heartbeat, network, target health |
| In-flight tăng mãi | Request treo hoặc timeout không được giải phóng | Request age, thread dump, timeout |
| Retry tăng theo chu kỳ | Rate limit hoặc target chập chờn | Retry-after, latency, error code |
| Một partition lag lớn | Hot partition hoặc sequence gap | Partition distribution, oldest record |
| Watermark đứng nhưng max ACK tăng | Có gap ở sequence cũ | Missing sequence và poison record |
| Blocked tăng sau deploy | Policy/credential/format thay đổi | Policy version, KMS/ACL, release |
| Backlog tăng sau policy rollout | Nhiều record mới trở thành eligible | Policy effective time và selector |
| ACK tăng nhưng pending không giảm | Ledger aggregation hoặc dedup bug | Record-level state và reconciliation |

Không chỉ tăng worker count khi backlog tăng. Nếu bottleneck là target rate limit, thêm worker có thể làm lỗi nặng hơn.

## 27. Kiểm thử monitoring và tính chính xác của số liệu

Monitoring cũng cần test:

- Record không thuộc policy không được tính vào backlog.
- Record eligible được tính đúng một lần.
- Ack một target không làm record synced nếu target khác còn bắt buộc.
- Ack out-of-order không làm contiguous watermark nhảy qua gap.
- Retry không tạo duplicate record hoặc tăng eligible count sai.
- Exempt và superseded được loại khỏi backlog theo đúng policy.
- Policy version mới áp dụng đúng thời điểm.
- Restart không làm mất backlog hoặc reset watermark.
- Ledger thiếu event được reconciliation phát hiện.
- Generation mới không dùng nhầm watermark generation cũ.
- Clock skew không làm tuổi record âm hoặc deadline sai.
- Cardinality metric không tăng theo record ID.

Test bằng fake clock cho deadline và integration test với file store/journal thật cho commit, restart và reconciliation.

## 28. Runbook khi backlog vượt chính sách

Một runbook có thể gồm:

1. Xác định store, target, partition và policy version bị ảnh hưởng.
2. Xem oldest pending/blocked record và sequence gap.
3. Xác minh source commit log và sync intent.
4. Kiểm tra target health, network, credentials và quota.
5. Kiểm tra worker throughput, concurrency và retry schedule.
6. Xác định poison record hoặc format không hỗ trợ.
7. Nếu tăng capacity, xác minh target có thể chịu tải.
8. Requeue hoặc repair bằng operation ID idempotent.
9. Chỉ exempt/skip khi policy cho phép và có phê duyệt.
10. Chạy reconciliation sau khi xử lý.
11. Xác minh contiguous watermark tiến lên và overdue giảm.
12. Ghi incident timeline, nguyên nhân và hành động phòng ngừa.

Không xóa sync journal hoặc reset watermark để làm dashboard về zero. Điều đó chỉ che giấu nghĩa vụ đồng bộ và có thể gây mất dữ liệu.

## 29. Kiểm soát retention và cleanup dựa trên sync state

Một file/segment có thể chưa được phép xóa dù local snapshot đã cũ. Nếu policy yêu cầu backup hoặc replica xác nhận trước khi cleanup, retention phải kiểm tra sync state.

Điều kiện có thể gồm:

- Mọi target bắt buộc đã durable ACK.
- Backup đã verified.
- Không còn reader pin hoặc recovery dependency.
- Generation mới đã publish.
- Retention window đã hết.
- Không có legal hold hoặc incident hold.

Không dùng maxAcknowledgedSequence thay cho contiguous watermark. Không xóa segment chỉ vì record mới hơn đã được sync nếu còn gap ở sequence cũ.

Cleanup nên dùng cùng policy version và cùng nguồn sync evidence với monitoring. Nếu dashboard báo synced nhưng cleanup dùng logic khác, hai hệ thống có thể đưa ra quyết định trái ngược.

## 30. Checklist trước khi đưa monitoring vào production

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Policy xác định target bắt buộc chưa? | Policy ID/version và target list |
| Định nghĩa durable ACK rõ chưa? | Hợp đồng với từng target |
| Local commit có tách khỏi remote sync không? | Các mốc trạng thái riêng |
| Có trạng thái theo từng target không? | Sync ledger/journal |
| Có đếm pending, retry, blocked và overdue không? | Metric definitions |
| Có oldest age và ack latency không? | Histogram/gauge |
| Watermark có contiguous semantics không? | Gap-aware calculation |
| Watermark gắn generation/partition/target không? | Metadata rõ |
| Policy change có version/effective time không? | Lịch sử policy |
| Retry và poison record có phân loại không? | Reason code và runbook |
| Có reconciliation với commit log không? | Job và mismatch report |
| Metrics có cardinality giới hạn không? | Label allowlist |
| Alert dựa trên SLO/deadline không? | Alert rule được kiểm chứng |
| Dashboard có phân tách target/partition không? | Dashboard drill-down |
| Cleanup kiểm tra sync evidence không? | Shared policy evaluation |
| Đã test restart, gap và out-of-order ACK chưa? | Integration test report |

Theo dõi số bản ghi chưa đồng bộ phải phản ánh nghĩa vụ thực tế trong policy, không chỉ đếm file hoặc request đang chờ. Khi mỗi record được gắn policy version, target requirement, sequence và deadline; acknowledgement chỉ được ghi sau khi đích xác nhận durable; watermark xử lý đúng gap; và reconciliation đối chiếu với commit log, hệ thống vận hành có thể phát hiện backlog tăng, xác định target gây chậm và bảo vệ dữ liệu trước khi retention hoặc cleanup tác động nhầm vào bản ghi chưa được đồng bộ.
