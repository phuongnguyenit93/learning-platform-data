# Chế độ chỉ đọc hoặc tạm hoãn thao tác có tác dụng phụ

Khi một dependency quan trọng suy giảm, hệ thống không nhất thiết phải ngừng toàn bộ chức năng. Một cửa hàng trực tuyến có thể vẫn cho người dùng xem catalog và lịch sử đơn hàng khi payment provider gặp sự cố. Tuy nhiên, hệ thống cần ngăn việc tạo thanh toán hoặc xác nhận đơn hàng sai trạng thái. Một dịch vụ dữ liệu có thể tiếp tục phục vụ truy vấn khi database chính không nhận ghi, nhưng phải nói rõ dữ liệu có thể cũ đến mức nào.

Hai cơ chế thường dùng để duy trì chức năng an toàn là **chế độ chỉ đọc (read-only mode)** và **tạm hoãn thao tác có tác dụng phụ (deferred side-effecting operations)**. Read-only mode giới hạn hệ thống ở các thao tác không làm thay đổi trạng thái nghiệp vụ. Deferred operation tiếp nhận yêu cầu theo một hợp đồng rõ ràng, lưu bền vững và xử lý sau khi điều kiện phụ thuộc cho phép. Hai cơ chế có thể kết hợp, nhưng không được biến một yêu cầu đang chờ thành kết quả đã hoàn tất.

Trong module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, đây là một cách graceful degradation để giữ các hành trình thiết yếu trong giới hạn SLI/SLO khi dependency lỗi hoặc quá tải. Bài học này trình bày cách phân loại thao tác, thiết kế trạng thái pending, bảo đảm idempotency và thứ tự xử lý, rồi kiểm chứng phục hồi cùng bằng chứng dữ liệu.

## 1. Khi nào cần read-only mode hoặc deferred operation

Một hệ thống thường có nhiều chức năng với mức phụ thuộc khác nhau. Khi một thành phần gặp sự cố, việc tắt toàn bộ dịch vụ có thể gây gián đoạn không cần thiết. Nhưng tiếp tục mọi thao tác như bình thường có thể tạo dữ liệu sai, giao dịch trùng hoặc trạng thái không thể đối soát.

Read-only mode phù hợp khi:

- Đường đọc vẫn an toàn và có thể phục vụ từ nguồn dữ liệu còn khỏe hoặc cache có giới hạn freshness.
- Đường ghi phụ thuộc vào database, quorum, payment provider hoặc dịch vụ khác đang không đáp ứng yêu cầu.
- Hệ thống cần ngăn thay đổi trạng thái trong thời gian bảo trì, phục hồi hoặc điều tra consistency.
- Có thể thông báo rõ chức năng nào vẫn hoạt động và dữ liệu đọc có thể cũ đến mức nào.

Deferred operation phù hợp khi:

- Yêu cầu có thể được chấp nhận mà chưa cần thực hiện ngay.
- Hệ thống có nơi lưu yêu cầu bền vững và có thể tra cứu trạng thái sau đó.
- Tác vụ có thể được xử lý lại an toàn nhờ idempotency, deduplication và quy tắc thứ tự.
- Người dùng hoặc caller hiểu rằng yêu cầu đang chờ, chưa phải kết quả nghiệp vụ cuối cùng.
- Có giới hạn tuổi, dung lượng, quyền ưu tiên và chính sách hết hạn cho hàng đợi.

Không phải mọi thao tác đều có thể trì hoãn. Một thao tác cần xác nhận tức thời, phụ thuộc vào trạng thái hiện tại hoặc có thời hạn nghiệp vụ rất ngắn có thể phải bị từ chối rõ ràng. Không nên nhận yêu cầu nếu hệ thống không thể lưu bền vững hoặc không có cách bảo đảm xử lý đúng sau phục hồi.

## 2. Phân loại thao tác theo tác dụng và rủi ro

Tên HTTP method không đủ để xác định một thao tác có an toàn hay không. Một `GET` có thể vô tình cập nhật last-seen, tạo audit record hoặc kích hoạt một hành động. Ngược lại, một lệnh POST có thể chỉ tạo một yêu cầu xử lý bất đồng bộ. Hãy phân loại theo tác dụng nghiệp vụ và hợp đồng thực tế.

| Nhóm thao tác | Ví dụ | Hành vi khi degraded |
|---|---|---|
| Đọc không thay đổi trạng thái nghiệp vụ | Xem catalog, đọc hồ sơ, tra cứu trạng thái | Có thể tiếp tục nếu nguồn đọc đáp ứng freshness và quyền truy cập |
| Đọc có tác dụng phụ kỹ thuật | Cập nhật last-access, ghi audit, tạo cache entry | Đánh giá riêng; tắt/hoãn phần ghi nếu nó phụ thuộc vào thành phần đang lỗi |
| Ghi có thể trì hoãn | Gửi yêu cầu hỗ trợ, tạo tác vụ nền, yêu cầu cập nhật có thể xử lý sau | Chỉ nhận khi lưu bền vững, có ID và trạng thái pending rõ ràng |
| Ghi cần kết quả tức thời | Thu tiền, giữ hàng có thời hạn, chuyển tiền, cấp quyền ngay | Từ chối hoặc trả trạng thái chưa xác định theo hợp đồng; không giả vờ thành công |
| Thao tác không thể lặp an toàn | Gửi thông báo không có dedup key, phát lệnh vật lý một lần | Không tự retry/defer nếu chưa có cơ chế chống tác dụng lặp |
| Thao tác quản trị/khẩn cấp | Thu hồi quyền, khóa tài khoản, dừng giao dịch | Cần policy riêng; không tự động khóa mọi lệnh chỉ vì read-only mode |

Với từng thao tác, ghi rõ: trạng thái nào bị thay đổi, dependency nào cần thiết, có thể trì hoãn bao lâu, có thể hủy không, có yêu cầu thứ tự không và ai được phép thực hiện. Đặc biệt phân biệt “yêu cầu đã được tiếp nhận” với “tác dụng nghiệp vụ đã xảy ra”.

## 3. Thiết kế read-only mode như một trạng thái có kiểm soát

Read-only mode nên là trạng thái rõ ràng của dịch vụ hoặc capability, không phải một biến cờ rải rác trong nhiều nhánh code. Một mô hình đơn giản:

```mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> ReadOnly: dependency/write path degraded
    ReadOnly --> RecoveryCheck: dependency reports healthy
    RecoveryCheck --> ReadOnly: validation fails
    RecoveryCheck --> Normal: write path and invariants verified
    Normal --> Maintenance: planned operation
    Maintenance --> RecoveryCheck: maintenance complete
```

Các trạng thái cần được định nghĩa:

- **Normal:** thao tác đọc và ghi được phép theo policy bình thường.
- **ReadOnly:** chỉ các capability đọc được cho phép; mọi đường ghi phải bị chặn ở nơi có thẩm quyền.
- **RecoveryCheck:** dependency đã có tín hiệu khỏe nhưng hệ thống vẫn kiểm tra quorum, replication, queue, quyền ghi và consistency.
- **Maintenance:** trạng thái bảo trì có chủ đích; phạm vi và thời gian dự kiến được công bố.

Không nên chuyển về Normal chỉ vì health endpoint trả OK. RecoveryCheck cần xác minh dependency có thể chịu tải, dữ liệu đủ mới, replica đã hội tụ và đường ghi an toàn. Nếu kiểm tra thất bại, quay lại ReadOnly và giữ bằng chứng.

### Đặt enforcement ở nơi có thẩm quyền

Ẩn nút “Save” trên giao diện không bảo đảm hệ thống read-only. Caller khác vẫn có thể gọi API trực tiếp, worker có thể tiếp tục xử lý message hoặc một service nội bộ có thể ghi qua đường khác.

Enforcement cần được áp dụng ở lớp có thẩm quyền đối với trạng thái: API/service policy, command handler, transaction boundary, database permission hoặc workflow engine phù hợp. Có thể dùng nhiều lớp để phòng thủ, nhưng phải có một nguồn policy nhất quán. Mọi đường ghi cần kiểm tra trạng thái degraded ngay trước khi commit để tránh race giữa lúc nhận request và lúc trạng thái chuyển sang ReadOnly.

Nếu read-only mode được kích hoạt do một dependency cụ thể, nên giới hạn theo capability. Ví dụ payment đang lỗi không nhất thiết phải tắt chức năng đọc catalog. Ngược lại, nếu database chính mất quorum, nhiều chức năng ghi có thể cùng bị chặn. Phạm vi mode cần phản ánh dependency graph và blast radius thực tế.

## 4. Đọc dữ liệu khi nguồn chính suy giảm

Read-only không đồng nghĩa mọi kết quả đọc đều đúng hoặc mới. Nếu đọc từ replica, cache hoặc snapshot, hệ thống phải định nghĩa giới hạn freshness và consistency.

Trước khi tiếp tục phục vụ read, cần biết:

- Nguồn đọc có còn khả dụng và có đủ dữ liệu cho hành trình đó không?
- Replica lag hoặc cache age đang ở mức nào?
- Hành trình có yêu cầu read-after-write hoặc linearizable read không?
- Dữ liệu stale có thể gây quyết định nghiệp vụ sai không?
- Có thể gắn timestamp/version vào kết quả để caller biết độ mới không?
- Khi vượt freshness threshold, nên trả lỗi tạm thời hay trả dữ liệu kèm nhãn stale theo hợp đồng?

Ví dụ, catalog có thể chấp nhận dữ liệu cũ vài phút, nhưng số dư tài khoản hoặc trạng thái thanh toán có thể không được phép trả từ replica lag mà không báo rõ. Việc chọn fallback cần dựa trên ý nghĩa nghiệp vụ, không chỉ dựa vào việc endpoint đọc còn trả lời.

Không dùng cache stale cho thao tác kiểm tra quyền, số dư hoặc tồn kho nếu độ cũ có thể tạo ra hành vi không an toàn. Có thể tiếp tục một số truy vấn thông tin nhưng phải phân biệt “dữ liệu hiện tại đã xác minh” với “ảnh chụp gần nhất”.

## 5. Deferred operation: tiếp nhận mà chưa thực thi

Deferred operation tách thời điểm caller gửi yêu cầu khỏi thời điểm hệ thống thực hiện tác dụng nghiệp vụ. Khi chấp nhận yêu cầu, hệ thống cần lưu một bản ghi bền vững đủ để xử lý sau này.

Một deferred command thường cần:

- `operation_id`: định danh ổn định để caller tra cứu.
- `idempotency_key`: khóa chống tạo tác dụng trùng khi caller gửi lại.
- `operation_type` và payload đã được xác thực/chuẩn hóa.
- Chủ thể yêu cầu, tenant, phạm vi quyền và correlation ID.
- `created_at`, `expires_at` hoặc deadline nghiệp vụ.
- Trạng thái hiện tại và lịch sử chuyển trạng thái.
- Số lần thử, thời điểm thử gần nhất và thông tin lỗi có thể công khai an toàn.
- Điều kiện xử lý, thứ tự hoặc dependency giữa các thao tác.

Chỉ trả lời đã tiếp nhận sau khi yêu cầu được lưu bền vững theo mức durability đã cam kết. Nếu queue hoặc outbox không ghi được, phải trả lỗi phù hợp; không trả pending giả khi yêu cầu có thể bị mất.

Trạng thái có thể gồm:

| Trạng thái | Ý nghĩa |
|---|---|
| `PENDING` | Đã lưu bền vững, đang chờ điều kiện xử lý |
| `PROCESSING` | Worker đã nhận và đang thực hiện |
| `SUCCEEDED` | Tác dụng nghiệp vụ đã hoàn tất và được xác minh |
| `RETRY_WAIT` | Lần thử chưa thành công, đang chờ retry theo policy |
| `FAILED` | Không thể hoàn tất theo policy; cần thông báo hoặc xử lý tiếp |
| `EXPIRED` | Đã quá hạn, không được thực hiện nữa |
| `CANCELLED` | Đã hủy hợp lệ trước khi tác dụng không thể đảo ngược xảy ra |
| `REQUIRES_REVIEW` | Cần đối soát hoặc quyết định thủ công vì kết quả không rõ |

Không dùng `SUCCEEDED` khi chỉ mới ghi được command vào queue. Nếu API trả HTTP 202, response nên kèm operation ID và đường dẫn tra cứu trạng thái; caller phải hiểu rằng đây là accepted/pending chứ chưa phải completed.

## 6. Idempotency, deduplication và xử lý kết quả không rõ

Một worker có thể thực hiện tác vụ nhưng mất kết nối trước khi ghi nhận kết quả. Queue sẽ phát lại message; worker khác có thể nhận lại cùng operation. Đây là tình huống bình thường trong hệ thống phân tán.

Để tránh tác dụng lặp:

- Dùng idempotency key ổn định cho cùng một ý định nghiệp vụ.
- Lưu kết quả xử lý cùng khóa trong transaction hoặc cơ chế đảm bảo tương đương.
- Khi nhận lại command đã hoàn tất, trả kết quả cũ thay vì thực hiện tác dụng lần nữa.
- Dùng unique constraint hoặc deduplication store cho operation ID/event ID.
- Định nghĩa thời gian lưu khóa đủ dài so với retry window và thời gian xử lý trễ.
- Với external provider, truyền idempotency key nếu API hỗ trợ và có quy trình truy vấn trạng thái khi response không rõ.

Idempotency không tự làm một thao tác bất kỳ trở nên an toàn. Cần xác định phạm vi khóa, cách xử lý payload khác nhau cùng một key, thời gian giữ khóa và transaction boundary. Nếu provider bên ngoài không hỗ trợ idempotency và response bị mất sau khi gửi lệnh, hệ thống có thể phải chuyển sang `REQUIRES_REVIEW` để đối soát trước khi gửi lại.

## 7. Thứ tự, hạn dùng và chính sách hàng đợi

Không phải mọi deferred operation đều có thể xử lý theo thứ tự bất kỳ. Ví dụ, “hủy đơn” không nên chạy trước “tạo đơn” nếu hai command thuộc cùng một aggregate và hủy phụ thuộc vào trạng thái đơn đã tạo. Một yêu cầu chuyển trạng thái có thể cần sequence hoặc optimistic concurrency check.

Các policy cần xác định:

- **Ordering:** FIFO toàn cục, theo tenant, theo entity/aggregate hay không yêu cầu thứ tự?
- **Expiration:** command hết hạn có bị bỏ qua, chuyển EXPIRED hay yêu cầu người dùng gửi lại?
- **Retry:** lỗi tạm thời nào được retry, backoff/jitter ra sao và tối đa bao nhiêu lần?
- **Dead-letter:** command không thể xử lý được chuyển đến đâu, ai chịu trách nhiệm và cách replay?
- **Capacity:** giới hạn queue theo số lượng, dung lượng, tenant và tuổi backlog.
- **Priority:** thao tác khẩn cấp có được ưu tiên mà không gây starvation cho nhóm khác không?
- **Cancellation:** caller có thể hủy đến mốc nào; hủy sau khi external side effect đã xảy ra có cần compensating action không?
- **Authorization:** quyền được kiểm tra lúc tiếp nhận và có cần kiểm tra lại lúc thực thi không?

Quyền truy cập có thể thay đổi trong thời gian command chờ. Vì vậy, cần xác định policy: quyền được snapshot lúc nhận, hay phải được kiểm tra lại khi thực hiện. Với hành động nhạy cảm, thường cần xác minh lại danh tính, quyền, trạng thái tài khoản và điều kiện nghiệp vụ trước khi commit.

## 8. API contract và thông báo cho caller

Caller cần biết chính xác hệ thống đang ở chế độ nào và điều gì đã xảy ra với yêu cầu. Một hợp đồng API có thể dùng:

- Read-only endpoint tiếp tục trả kết quả theo freshness policy.
- Command không được phép thực hiện trả lỗi rõ ràng như service unavailable hoặc conflict theo hợp đồng.
- Command được nhận vào hàng đợi trả `202 Accepted`, `operation_id`, trạng thái `PENDING` và URL tra cứu trạng thái.
- API trạng thái trả `PENDING`, `PROCESSING`, `SUCCEEDED`, `FAILED`, `EXPIRED` hoặc `REQUIRES_REVIEW` cùng timestamp.
- Response có thể kèm `Retry-After` khi caller cần chờ trước khi thử lại.

Ví dụ response minh họa:

```json
{
  "operation_id": "op-8f21",
  "status": "PENDING",
  "accepted_at": "2026-12-10T04:15:00Z",
  "expires_at": "2026-12-10T04:45:00Z",
  "status_url": "/operations/op-8f21",
  "message": "Yêu cầu đã được lưu và sẽ xử lý khi dịch vụ phụ thuộc sẵn sàng."
}
```

Thông điệp phải phản ánh trạng thái thực tế. Không hiển thị “Đã thanh toán”, “Đã đặt hàng” hoặc “Đã cập nhật” nếu chỉ mới lưu command. Caller cũng không nên tự retry một command mới với idempotency key khác khi chưa tra cứu operation cũ.

## 9. Phục hồi và replay có kiểm soát

Khi dependency trở lại, không nên giải phóng toàn bộ deferred queue cùng lúc. Replay có thể tạo tải đột biến, làm dependency vừa phục hồi lại quá tải và kích hoạt một chu kỳ suy giảm mới.

Một quy trình phục hồi có kiểm soát:

1. Xác minh dependency khỏe qua nhiều tín hiệu, không chỉ một health check.
2. Kiểm tra quorum, replication lag, schema/version và quyền truy cập.
3. Giữ read-only/degraded mode cho đến khi đường ghi an toàn.
4. Chạy một lượng nhỏ command thử nghiệm hoặc canary để xác minh.
5. Mở replay theo batch/rate limit, theo dõi error rate, latency, queue age và tài nguyên.
6. Dùng idempotency/deduplication khi xử lý lại; giữ ordering theo aggregate.
7. Tăng tốc độ replay dần nếu dependency ổn định và capacity còn headroom.
8. Đối soát kết quả, xử lý dead-letter/REQUIRES_REVIEW và thông báo trạng thái cuối.
9. Chuyển về Normal khi SLI/SLO, queue, dữ liệu và invariant đạt điều kiện.

Nếu dependency lại suy giảm, dừng hoặc giảm replay theo policy, đưa capability về trạng thái degraded và giữ nguyên các operation chưa xử lý. Không xóa queue để làm dashboard trông sạch hơn.

## 10. SLI/SLO cho read-only và deferred operations

Khi hệ thống chuyển sang degraded mode, một SLO tổng hợp duy nhất có thể che giấu việc chức năng đọc vẫn tốt nhưng command bị treo lâu. Nên đo theo capability và trạng thái.

| Nhóm | Chỉ số gợi ý | Câu hỏi |
|---|---|---|
| Read path | Read success rate, p95/p99, cache/replica age | Chức năng đọc còn đáp ứng và dữ liệu đủ mới không? |
| Write protection | Số write bị chặn, policy enforcement failures | Có đường ghi nào lọt qua read-only mode không? |
| Acceptance | Accepted command count, durable enqueue success rate | Yêu cầu pending có được lưu bền vững không? |
| Queue health | Queue depth, oldest operation age, enqueue/dequeue rate | Backlog có tăng không và có quá hạn không? |
| Processing | Completion rate, retry count, failure rate, processing latency | Command có hoàn tất đúng và có kiểm soát không? |
| Correctness | Duplicate side effects, reconciliation mismatch, expired command executed | Có tác dụng lặp hoặc thao tác quá hạn không? |
| Recovery | Time to read restore, write restore, queue drain và data reconciliation | Hệ thống phục hồi từng capability trong bao lâu? |

Định nghĩa SLI rõ về mẫu số và cửa sổ. Ví dụ durable enqueue success rate chỉ tính những command hợp lệ đã được hệ thống chấp nhận; không gộp request bị từ chối do validation. Queue age nên đo tuổi của operation cũ nhất và phân vị, không chỉ queue depth. Một queue nhỏ vẫn có thể chứa một yêu cầu quan trọng đã chờ quá lâu.

Không đặt SLO “100% deferred operations eventually succeed” nếu có thể hết hạn, bị hủy hoặc không còn hợp lệ. Hãy đo completion theo nhóm trạng thái và phân biệt failure do dependency, hết hạn nghiệp vụ, từ chối quyền và lỗi dữ liệu.

## 11. Thiết kế reliability test cho read-only và deferred mode

Một test có thể bắt đầu từ giả thuyết: “Khi payment dependency không sẵn sàng, hệ thống vẫn phục vụ đọc catalog trong SLO; command thanh toán không được thực hiện; các yêu cầu được nhận vào durable queue có trạng thái PENDING; khi dependency hồi phục, replay không tạo thanh toán trùng và hoàn tất trong giới hạn đã định.”

Các bước thực hiện:

1. **Chọn hành trình:** xác định capability đọc, capability ghi và dependency liên quan.
2. **Ghi baseline:** đo read/write SLI, queue, latency, transaction count và trạng thái dữ liệu.
3. **Tiêm fault:** làm dependency không sẵn sàng hoặc mất quorum theo kịch bản có kiểm soát.
4. **Kiểm tra read-only:** gọi API trực tiếp và qua các caller khác; xác minh mọi đường ghi bị chặn đúng policy.
5. **Kiểm tra deferred:** gửi command hợp lệ; xác minh durable enqueue, operation ID, PENDING và status query.
6. **Kiểm tra giới hạn:** queue đầy, command hết hạn, quyền bị thu hồi, payload không hợp lệ và caller gửi lại cùng idempotency key.
7. **Phục hồi:** đưa dependency trở lại; kiểm tra RecoveryCheck, canary, replay rate và queue drain.
8. **Đối soát:** xác minh tác dụng nghiệp vụ đúng một lần, thứ tự hợp lệ, không thực thi command hết hạn và dữ liệu nhất quán.
9. **Kết luận:** so sánh SLI/SLO, RTO/RPO và invariant với tiêu chí đã định.

Các kịch bản quan trọng:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Dependency ghi bị mất nhưng read replica còn khỏe | Read tiếp tục trong freshness limit; write bị chặn hoặc defer đúng policy |
| Queue không ghi bền vững được | Không trả accepted/pending giả; caller nhận lỗi rõ |
| Caller gửi lại cùng idempotency key | Chỉ một operation được tạo; response tham chiếu cùng operation ID |
| Worker chết sau khi external side effect đã xảy ra | Replay không tạo tác dụng thứ hai; đối soát được trạng thái |
| Dependency hồi phục nhưng queue backlog lớn | Replay có rate limit; read/write SLI không bị queue làm suy giảm thêm |
| Command hết hạn trong thời gian chờ | Chuyển EXPIRED; không thực hiện side effect sau deadline |
| Quyền người dùng bị thu hồi khi command đang pending | Policy revalidation được áp dụng trước khi thực thi |
| Một aggregate có nhiều command phụ thuộc thứ tự | Command được xử lý theo sequence; không đảo thứ tự nghiệp vụ |

## 12. Ví dụ thực hành: payment provider suy giảm

Giả sử cửa hàng trực tuyến dùng payment provider để thu tiền. Khi provider timeout, catalog và lịch sử đơn hàng vẫn đọc được, nhưng thao tác thanh toán không thể xác nhận kết quả tức thời.

**Chế độ degraded:**

- Cho phép đọc catalog và lịch sử đơn hàng từ nguồn đáp ứng freshness policy.
- Chặn thao tác ghi không an toàn hoặc không có idempotency.
- Nếu nghiệp vụ cho phép, tiếp nhận yêu cầu thanh toán dưới dạng pending chỉ sau khi lưu command bền vững và trả operation ID.
- Không tạo trạng thái `PAID` hoặc `ORDER_CONFIRMED` khi provider chưa xác nhận.
- Cung cấp endpoint tra cứu trạng thái và thông báo rõ yêu cầu đang chờ xử lý.

**Khi provider phục hồi:**

- Xác minh endpoint, credentials, quota và khả năng xử lý trước khi mở replay.
- Replay theo rate limit, giữ idempotency key và kiểm tra trạng thái giao dịch trước khi gửi lại nếu kết quả trước đó không rõ.
- Đối soát operation nội bộ với provider transaction ID.
- Chỉ chuyển operation sang `SUCCEEDED` khi có bằng chứng thanh toán đã hoàn tất theo hợp đồng.
- Đánh dấu `FAILED`, `EXPIRED` hoặc `REQUIRES_REVIEW` khi không thể hoàn tất an toàn.

Nếu caller thấy timeout nhưng provider đã thu tiền, gửi lại với một key mới có thể tạo giao dịch thứ hai. Trong trường hợp này, cần tra cứu provider hoặc đối soát trước khi retry. Việc trả pending chỉ an toàn khi hệ thống có cách giữ và theo dõi trạng thái đó.

## 13. Mẫu policy và workflow

Mẫu YAML dưới đây minh họa policy theo capability. Các giá trị cần được điều chỉnh theo hợp đồng nghiệp vụ và kiến trúc thực tế.

```yaml
graceful_degradation:
  mode: read_only_with_deferred_commands
  trigger:
    dependency: payment-provider
    condition: unavailable_or_unhealthy
  capabilities:
    catalog_read:
      action: allow
      max_data_age: approved_freshness_limit
    order_history_read:
      action: allow
      consistency: approved_read_policy
    payment_command:
      action: defer
      durable_acceptance_required: true
      idempotency_required: true
      expires_after: approved_business_window
      status_states:
        - PENDING
        - PROCESSING
        - SUCCEEDED
        - FAILED
        - EXPIRED
        - REQUIRES_REVIEW
  replay:
    canary_required: true
    max_rate: approved_replay_rate
    preserve_order_by: order_id
    stop_on:
      - dependency_degraded
      - duplicate_side_effect_detected
      - reconciliation_mismatch
  recovery_exit:
    require_dependency_healthy: true
    require_queue_within_limit: true
    require_data_reconciliation: true
    require_sli_within_slo: true
```

## 14. Tiêu chí PASS, FAIL và INCONCLUSIVE

**PASS** khi:

- Read-only policy chặn mọi đường ghi thuộc phạm vi và cho phép các read capability đã được duyệt.
- Dữ liệu đọc nằm trong freshness/consistency limit đã định.
- Deferred command chỉ được xác nhận sau khi lưu bền vững; caller nhận trạng thái pending rõ ràng.
- Idempotency, ordering, expiration, authorization và retry policy hoạt động đúng.
- Khi dependency phục hồi, replay có giới hạn và không gây quá tải thứ cấp.
- Không có side effect trùng, mất hoặc thực thi sau khi hết hạn; reconciliation đạt.
- SLI/SLO và mục tiêu recovery đạt theo cửa sổ xác nhận.

**FAIL** khi có vi phạm được xác minh: write lọt qua read-only, pending bị báo thành công giả, command đã accepted bị mất, tác dụng nghiệp vụ trùng, command hết hạn vẫn chạy, quyền không được kiểm tra hoặc replay làm dependency suy giảm lại.

**INCONCLUSIVE** khi không xác minh được durable enqueue, thiếu nguồn chuẩn để đối soát external side effect, load/telemetry không hợp lệ hoặc môi trường không tái hiện đúng dependency fault; chưa có vi phạm bắt buộc khác được xác minh.

Một số metric tốt không bù được invariant dữ liệu bị vi phạm. Nếu một payment đã bị thu hai lần với bằng chứng đối soát, kết quả là FAIL dù read SLO vẫn đạt.

## 15. Những sai lầm thường gặp

- **Chỉ ẩn nút ghi trên UI.** API, worker hoặc service nội bộ vẫn có thể ghi qua đường khác.
- **Coi mọi read là an toàn.** Read có thể trả dữ liệu stale hoặc gây tác dụng phụ kỹ thuật.
- **Trả thành công khi mới enqueue.** Caller hiểu nhầm command đã hoàn tất và có thể thực hiện bước tiếp theo sai.
- **Nhận command khi queue không bền vững.** Yêu cầu có thể mất sau khi API đã trả accepted.
- **Retry với idempotency key mới.** Có thể tạo operation hoặc giao dịch trùng.
- **Replay toàn bộ backlog cùng lúc.** Dependency vừa phục hồi có thể bị quá tải lần nữa.
- **Không kiểm tra lại quyền và trạng thái nghiệp vụ.** Command có thể không còn hợp lệ khi được thực thi muộn.
- **Không đặt expiration.** Tác vụ cũ có thể thực hiện sau khi cơ hội hoặc điều kiện nghiệp vụ đã hết.
- **Bỏ qua ordering và deduplication.** Các command cùng entity có thể chạy sai thứ tự hoặc lặp tác dụng.
- **Thoát read-only chỉ dựa vào health check.** Đường ghi, replication và dữ liệu có thể chưa an toàn.

Read-only mode và deferred operation giúp hệ thống duy trì phần chức năng an toàn khi dependency suy giảm. Read-only bảo vệ trạng thái khỏi những thay đổi không thể xác minh; deferred operation giữ yêu cầu để xử lý sau nếu có durability, idempotency, expiration và trạng thái minh bạch. Khi phục hồi, hệ thống cần mở lại từng capability theo bằng chứng, replay có kiểm soát và đối soát tác dụng nghiệp vụ. Cách tiếp cận này giữ được trải nghiệm thiết yếu mà không đánh đổi tính đúng đắn dữ liệu hoặc tạo ra thành công giả.
